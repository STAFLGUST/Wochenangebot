<?php
declare(strict_types=1);
/* CRM · Vertrieb: Daten und Regeln des Moduls „crm“ (Oberfläche crm.intern, Aktionen in app/api/aktionen/crm.php)

   Kundenstammdaten (Nummer, Firma, Anschrift, Telefon, E-Mail, Vertreter, Gruppe, aktiv) gehören der Verwaltung
   (Entscheidung E-1) und werden hier nur über deren Funktionen gelesen (customers_load, vertreter_load,
   kundengruppen_load). Einzige Änderung: Vertreter 2 aus der Kundenliste – über kunde_vertreter2_setzen der Verwaltung
   (Recht kunden.bearbeiten, Inhaber 01.12.2026). Das CRM ergänzt je Kunde eigene Angaben:
     crm-kunden        Ansprechpartner, Segment, Status (Aktiv/Interessent/Inaktiv), Anruf-Rhythmus und -Status,
                       Potenzial, nächster Schritt, Wiedervorlage, Notiz – je Kunde (Schlüssel = Kunden-ID der Verwaltung)
                       bzw. Interessent. Ältere Einträge können noch „phase“ enthalten (entfallen 01.12.2026, bleibt
                       gespeichert und wird nicht mehr gezeigt, GR-006)
     crm-interessenten Interessenten, die (noch) keine Kunden der Verwaltung sind – mit eigenen Adressangaben
     crm-akquise       mögliche Kunden vor dem CRM (Pool, gezogen, kein Interesse – akquise.php); gezogene Kontakte nutzen
                       Kundenblatt und Verlauf schon mit ihrem künftigen Interessenten-Schlüssel
     crm-aktivitaeten  Verlauf: Telefonat, E-Mail, Besuch, Muster, Angebot, Bestellung, Notiz – mit Schnappschuss von
                       Firma und Kundennummer (GR-106: spätere Stammdatenänderungen ändern den Verlauf nicht)
   Alle Schreibvorgänge sperren „crm-kunden“ (eine Sperre für alle drei Dokumente, keine Verklemmung).
   Rechte (GR-103): crm.sehen, crm.bearbeiten, crm.exportieren, crm.mhd_ware, crm.master, crm.umsatz_euro, crm.umsatz_kg –
   geprüft in jeder Aktion (Cockpit und Umsätze: cockpit.php). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar
require_once __DIR__ . '/../../lib/adressen.php';   // Anschrift → Koordinate (Karte, Plattformkern)
require_once __DIR__ . '/cockpit.php';               // Mein Cockpit, Master-Cockpit, Zahlen im Kunden-Pop-up
require_once __DIR__ . '/einzelangebot.php';         // Einzelangebot beim Kunden (über die Funktionen des Angebots)
require_once __DIR__ . '/akquise.php';               // Akquise: Pool möglicher Kunden bis zur Übernahme ins CRM

const CRM_SEGMENTE = ['Fleischerei', 'Einzelhandel', 'Cash & Carry', 'Catering', 'Gastronomie', 'Großhandel', 'Industrie', 'Sonstige', 'Nicht zugeordnet'];
/* Status im CRM (Inhaber 01.12.2026, ersetzt die Phase): ohne Eintrag folgt er dem Aktiv-Stand der Verwaltung (WinAB-Import,
   Aktiv-Regel) bzw. des Interessenten – einmal im CRM gesetzt, gilt nur noch der gesetzte Wert */
const CRM_STATUS = ['Aktiv', 'Interessent', 'Inaktiv'];
const CRM_ANRUF = ['Offen', 'Erledigt', 'Nochmal'];
const CRM_ARTEN = ['Telefonat', 'E-Mail', 'Besuch', 'Muster/Probe', 'Angebot', 'Bestellung', 'Notiz'];
const CRM_TAGE = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag'];
const CRM_MAX_KONTAKTE = 12;
const CRM_MAX_INTERESSEN = 20;
/* Bausteine für „Interessiert sich für“ (Inhaber 03.12.2026): kein Artikel, sondern eine Kombination wie Rind · Südamerika · Kugel.
   Vorschläge – jedes andere Stichwort ist erlaubt und wird danach ebenfalls vorgeschlagen (crm_bausteine) */
const CRM_BAUSTEINE = ['Tierart' => ['Rind', 'Kalb', 'Schwein', 'Lamm', 'Geflügel', 'Wild'],
    'Herkunft' => ['Südamerika', 'Argentinien', 'Uruguay', 'Brasilien', 'Paraguay', 'Irland', 'Deutschland', 'USA', 'Australien', 'Neuseeland'],
    'Teilstück' => ['Filet', 'Roastbeef', 'Entrecôte', 'Hüfte', 'Kugel', 'Oberschale', 'Unterschale', 'Tafelspitz', 'Hochrippe', 'Brust', 'Nacken', 'Keule', 'Rücken'],
    'Zustand und Besonderes' => ['frisch', 'gefroren', 'Dry Aged', 'Bio', 'Halal']];
const CRM_MAX_INTERESSENTEN = 5000;
const CRM_MAX_EMPFAENGER = 5;   // „Angebot senden“: höchstens so viele Adressen auf einmal
const CRM_MAX_AKTIVITAETEN = 50000;   // darüber fallen die ältesten Einträge weg (bei ~20 am Tag nach etwa 7 Jahren)

/* Anruf-Rhythmen (Wiedervorlage „Wann“) wie in der bisherigen Vertriebsliste */
function crm_rhythmen(): array
{
    static $r = null;
    if ($r !== null) return $r;
    $r = [];
    foreach (CRM_TAGE as $t) $r[] = "$t - wöchentlich";
    foreach (CRM_TAGE as $t) $r[] = "$t - 14-tägig (gerade KW)";
    foreach (CRM_TAGE as $t) $r[] = "$t - 14-tägig (ungerade KW)";
    $r[] = 'Monatlich';
    return $r;
}

/* ---------- Laden und Schreiben ---------- */
function crm_kunden_doc(): array
{
    $d = store_read('crm-kunden');
    return ['rev' => (int)($d['rev'] ?? 0), 'eintraege' => is_array($d['eintraege'] ?? null) ? $d['eintraege'] : []];
}
function crm_interessenten_doc(): array
{
    $d = store_read('crm-interessenten');
    return ['rev' => (int)($d['rev'] ?? 0), 'liste' => is_array($d['liste'] ?? null) ? array_values($d['liste']) : []];
}
function crm_aktivitaeten_doc(): array
{
    $d = store_read('crm-aktivitaeten');
    return ['rev' => (int)($d['rev'] ?? 0), 'liste' => is_array($d['liste'] ?? null) ? array_values($d['liste']) : []];
}
function crm_schreiben(string $name, array $doc): void
{
    $doc['rev'] = (int)($doc['rev'] ?? 0) + 1;
    $doc['updatedAt'] = now();
    store_write($name, $doc);
}
function crm_id(string $praefix): string { return $praefix . bin2hex(random_bytes(6)); }

/* ---------- Stammdaten der Verwaltung (nur lesend, Schnittstelle des Eigentümers) ---------- */
function crm_vertreter(): array
{
    $out = [];
    foreach (vertreter_load()['groups'] as $v) $out[] = ['nr' => (string)$v['nr'], 'name' => (string)$v['name'], 'kurz' => (string)($v['kurz'] ?? '')];
    return $out;
}
/* Kundengruppen, die das CRM nicht zeigt (Inhaber 02.12.2026): 201 Mitarbeiter (kein Vertrieb) und die REWE-Gruppen der Verwaltung
   (KUNDENGRUPPEN_REWE – die Märkte betreut das Modul REWE); verglichen ohne führende Nullen wie die Kundennummern */
const CRM_GRUPPEN_AUS = ['201'];
function crm_gruppe_aus(array $c): bool
{
    static $aus = null;
    $aus ??= array_flip(array_map('code_key', [...CRM_GRUPPEN_AUS, ...KUNDENGRUPPEN_REWE]));
    return isset($aus[code_key(trim((string)($c['gruppe'] ?? '')))]);
}
/* Kunden der Verwaltung im CRM: Kunden-ID → Kunde, ohne die Gruppen aus CRM_GRUPPEN_AUS (überall im CRM: Liste, Cockpit,
   Karte, Wiedervorlagen, CSV, Pop-up, Speichern) */
function crm_stammkunden(): array
{
    $out = [];
    foreach (customers_load()['customers'] as $c) if (is_array($c) && isset($c['id']) && !crm_gruppe_aus($c)) $out[(string)$c['id']] = $c;
    return $out;
}
/* Kundennummern (code_key) der ausgeblendeten Gruppen: ihre Umsätze zählen auch in den Summen des Master-Cockpits nicht */
function crm_nr_aus(): array
{
    $out = [];
    foreach (customers_load()['customers'] as $c) {
        $nr = is_array($c) ? trim((string)($c['nr'] ?? '')) : '';
        if ($nr !== '' && crm_gruppe_aus($c)) $out[code_key($nr)] = true;
    }
    return $out;
}
/* Interessent des CRM oder gezogener Kontakt der Akquise (Schlüssel „i…“, akquise.php) – null, wenn es ihn nicht gibt */
function crm_interessent(string $key): ?array
{
    foreach (crm_interessenten_doc()['liste'] as $i) if ($i['id'] === $key) return $i;
    return akq_in_arbeit($key);
}
/* Ist der Schlüssel ein Kunde der Verwaltung, ein Interessent des CRM oder ein gezogener Kontakt der Akquise? */
function crm_schluessel_gueltig(string $key): bool
{
    if ($key === '' || strlen($key) > 40) return false;
    return $key[0] === 'i' ? crm_interessent($key) !== null : isset(crm_stammkunden()[$key]);
}
function crm_firma_nr(string $key): array
{
    if ($key !== '' && $key[0] === 'i') return [(string)(crm_interessent($key)['firma'] ?? ''), ''];
    $c = crm_stammkunden()[$key] ?? null;
    return $c ? [(string)($c['firma'] ?? ''), (string)($c['nr'] ?? '')] : ['', ''];
}

/* Aktiv-Stand eines Kunden laut Verwaltung bzw. eines Interessenten – Grundlage des Status, solange im CRM keiner gesetzt ist
   (Kontakte der Akquise haben kein „aktiv“ und gelten als aktiv) */
function crm_ist_aktiv(string $key): bool
{
    if ($key !== '' && $key[0] === 'i') { $i = crm_interessent($key); return $i !== null && ($i['aktiv'] ?? true); }
    return !empty((crm_stammkunden()[$key] ?? [])['active']);
}

/* ---------- Prüfen der Eingaben ---------- */
function crm_datum($v, string $was): string
{
    $v = is_string($v) ? trim($v) : '';
    if ($v === '') return '';
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $v) || !checkdate((int)substr($v, 5, 2), (int)substr($v, 8, 2), (int)substr($v, 0, 4))) throw new InvalidArgumentException("$was: bitte ein gültiges Datum angeben.");
    if ($v < '2000' || $v >= '2100') throw new InvalidArgumentException("$was: bitte das Jahr vierstellig angeben (2000 bis 2099).");
    return $v;
}
/* Zahl ab 0 oder null (leer). Deutsche Schreibweise über zahl_text_de (gemeinsame Lesehilfe, lib/kern.php): „1.500“ = 1500,
   „1.234,5“ = 1234,5. Bei Preisen ($menge = false) gilt ein Punkt ohne Komma als Dezimalzeichen („4.50“, „4.500“ = 4,50 €). */
function crm_zahl($v, string $was, bool $menge = false): ?float
{
    if ($v === null || $v === '') return null;
    if (is_string($v)) $v = !$menge && strpos($v, ',') === false ? trim($v) : zahl_text_de($v);
    if (!is_numeric($v)) throw new InvalidArgumentException("$was: bitte eine Zahl angeben.");
    $n = round((float)$v, 2);
    if ($n < 0 || $n > 10000000) throw new InvalidArgumentException("$was: Wert außerhalb des erlaubten Bereichs.");
    return $n;
}
function crm_wahl($v, array $erlaubt, string $was, bool $leer = true): string
{
    $v = is_string($v) ? trim($v) : '';
    if ($v === '' && $leer) return '';
    if (!in_array($v, $erlaubt, true)) throw new InvalidArgumentException("$was: ungültige Auswahl.");
    return $v;
}
function crm_text($v, int $max, string $was): string
{
    if ($v !== null && !is_string($v) && !is_numeric($v)) throw new InvalidArgumentException("$was: ungültiger Wert.");
    $t = trim(preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', str_replace("\r", '', (string)$v)) ?? '');   // erst Steuerzeichen, dann Leerraum
    if (mb_strlen($t) > $max) throw new InvalidArgumentException("$was: höchstens $max Zeichen.");
    return $t;
}
function crm_email($v, string $was): string
{
    $t = crm_text($v, 160, $was);
    if ($t !== '' && filter_var($t, FILTER_VALIDATE_EMAIL) === false) throw new InvalidArgumentException("$was: die E-Mail-Adresse ist ungültig.");
    return $t;
}
function crm_kontakte($v): array
{
    if (!is_array($v)) throw new InvalidArgumentException('Ansprechpartner: ungültige Angaben.');
    if (count($v) > CRM_MAX_KONTAKTE) throw new InvalidArgumentException('Höchstens ' . CRM_MAX_KONTAKTE . ' Ansprechpartner je Kunde.');
    $out = [];
    foreach (array_values($v) as $i => $k) {
        if (!is_array($k)) throw new InvalidArgumentException('Ansprechpartner: ungültige Angaben.');
        $n = $i + 1;
        $row = ['name' => crm_text($k['name'] ?? '', 80, "Ansprechpartner $n"), 'funktion' => crm_text($k['funktion'] ?? '', 60, "Funktion $n"),
                'telefon' => crm_text($k['telefon'] ?? '', 40, "Telefon 1 (Ansprechpartner $n)"), 'telefon2' => crm_text($k['telefon2'] ?? '', 40, "Telefon 2 (Ansprechpartner $n)"),
                'email' => crm_email($k['email'] ?? '', "E-Mail $n"), 'notiz' => crm_text($k['notiz'] ?? '', 300, "Notiz zu Ansprechpartner $n")];   // Notiz je Ansprechpartner (Inhaber 02.12.2026)
        if (implode('', $row) === '') continue;   // leere Zeile weglassen
        $out[] = $row;
    }
    return $out;
}
/* „Interessiert sich für“: je Eintrag Bausteine (b, z. B. Rind, Südamerika, Kugel) und ein freier Hinweis (t: Menge, Rhythmus) */
function crm_interessen($v): array
{
    if (!is_array($v)) throw new InvalidArgumentException('Interessen: ungültige Angaben.');
    if (count($v) > CRM_MAX_INTERESSEN) throw new InvalidArgumentException('Höchstens ' . CRM_MAX_INTERESSEN . ' Interessen je Kunde.');
    $out = [];
    foreach (array_values($v) as $x) {
        if (!is_array($x) || !is_array($x['b'] ?? [])) throw new InvalidArgumentException('Interessen: ungültige Angaben.');
        $b = [];
        foreach (array_values($x['b'] ?? []) as $w) { $w = crm_text($w, 40, 'Baustein'); if ($w !== '' && !in_array($w, $b, true)) $b[] = $w; }
        if (count($b) > 8) throw new InvalidArgumentException('Höchstens 8 Bausteine je Interesse.');
        $t = crm_text($x['t'] ?? '', 160, 'Hinweis zum Interesse');
        if ($b || $t !== '') $out[] = ['b' => $b, 't' => $t];
    }
    return $out;
}
/* Vorschläge für die Bausteine: die feste Grundliste und unter „Weitere“ alles, was schon einmal eingetragen wurde */
function crm_bausteine(): array
{
    $fest = array_flip(array_map('mb_strtolower', array_merge(...array_values(CRM_BAUSTEINE))));
    $weitere = [];
    foreach (crm_kunden_doc()['eintraege'] as $e) {
        foreach (is_array($e['interessen'] ?? null) ? $e['interessen'] : [] as $x) {
            foreach (is_array($x['b'] ?? null) ? $x['b'] : [] as $w) if (is_string($w) && !isset($fest[mb_strtolower($w)])) $weitere[mb_strtolower($w)] = $w;
        }
    }
    ksort($weitere, SORT_NATURAL);
    return CRM_BAUSTEINE + ($weitere ? ['Weitere' => array_slice(array_values($weitere), 0, 200)] : []);
}

/* Website im Kundenblatt: eine Adresse wie www.firma.de oder https://firma.de/shop – ohne Leerzeichen, mit Punkt im Namen, nur
   http(s). Die Oberfläche verlinkt sie (ohne Schema mit https://), daher keine anderen Schemata wie javascript: */
function crm_website($v): string
{
    $t = crm_text($v, 160, 'Website');
    if ($t !== '' && !preg_match('~^(https?://)?[^\s/?#:@]+\.[^\s/?#:@]{2,}(:\d{1,5})?([/?#]\S*)?$~iu', $t))
        throw new InvalidArgumentException('Website: bitte eine Adresse wie www.firma.de angeben.');
    return $t;
}

/* Felder eines Kundenblatts: Name => [Bezeichnung, Prüfung, im Protokoll mit Wert] */
function crm_felder(): array
{
    return [
        'segment' => ['Kategorie', function ($v) { return crm_wahl($v, CRM_SEGMENTE, 'Kategorie'); }, true],   // Feld heißt weiter segment (GR-006), angezeigt „Kategorie“ (Inhaber 02.12.2026)
        'status' => ['Status', function ($v) { return crm_wahl($v, CRM_STATUS, 'Status', false); }, true],
        'kontakte' => ['Ansprechpartner', 'crm_kontakte', false],
        'interessen' => ['Interessen', 'crm_interessen', false],
        'rhythmus1' => ['Wann', function ($v) { return crm_wahl($v, crm_rhythmen(), 'Wann'); }, true],
        'rhythmus2' => ['Wann 2', function ($v) { return crm_wahl($v, crm_rhythmen(), 'Wann 2'); }, true],
        'anrufStatus' => ['Erledigt', function ($v) { return crm_wahl($v, CRM_ANRUF, 'Erledigt-Status', false); }, true],
        'anrufAktiv' => ['Aktiv in der Wiedervorlage', function ($v) { if (!is_bool($v)) throw new InvalidArgumentException('Aktiv: ungültiger Wert.'); return $v; }, true],
        'potenzialKg' => ['Potenzial kg', function ($v) { return crm_zahl($v, 'Potenzial kg', true); }, true],
        'preisKg' => ['Nettoverkaufspreis €/kg', function ($v) { return crm_zahl($v, 'Nettoverkaufspreis'); }, true],
        'dbKg' => ['DB €/kg', function ($v) { return crm_zahl($v, 'DB €/kg'); }, true],
        'bestellKg' => ['Ø Bestellmenge kg', function ($v) { return crm_zahl($v, 'Ø Bestellmenge', true); }, true],
        'letzterAuftrag' => ['Letzter Auftrag', function ($v) { return crm_datum($v, 'Letzter Auftrag'); }, true],
        'letzterKontakt' => ['Letzter Kontakt', function ($v) { return crm_datum($v, 'Letzter Kontakt'); }, true],
        'naechsterSchritt' => ['Nächster Schritt', function ($v) { return crm_text($v, 160, 'Nächster Schritt'); }, false],
        'wiedervorlage' => ['Wiedervorlage am', function ($v) { return crm_datum($v, 'Wiedervorlage'); }, true],
        'praeferenz' => ['Kontaktpräferenz', function ($v) { return crm_text($v, 120, 'Kontaktpräferenz'); }, false],
        'website' => ['Website', 'crm_website', false],   // Inhaber 04.12.2026: Website auch bei Kunden der Verwaltung und Interessenten
        'notiz' => ['Gesprächsnotiz / Bedarf', function ($v) { return crm_text($v, 2000, 'Notiz'); }, false],
    ];
}
/* Standardwerte eines Kundenblatts (nichts gespeichert = Standard); „Aktiv in der Wiedervorlage“ folgt dem Status */
function crm_standard(string $status): array
{
    return ['segment' => 'Nicht zugeordnet', 'status' => $status, 'kontakte' => [], 'interessen' => [], 'rhythmus1' => '', 'rhythmus2' => '',
            'anrufStatus' => 'Offen', 'anrufAktiv' => $status !== 'Inaktiv', 'potenzialKg' => null, 'preisKg' => null, 'dbKg' => null, 'bestellKg' => null,
            'letzterAuftrag' => '', 'letzterKontakt' => '', 'naechsterSchritt' => '', 'wiedervorlage' => '', 'praeferenz' => '', 'notiz' => '', 'website' => ''];
}
/* Erster Termin eines Anruf-Rhythmus nach dem Tag $tag (JJJJ-MM-TT), Regel wie naechsterAnruf() in crm.js; null ohne festen
   Wochentag (kein Rhythmus, „Monatlich“) */
function crm_termin_nach(string $rhythmus, string $tag): ?string
{
    foreach (CRM_TAGE as $i => $name) {
        if (!str_starts_with($rhythmus, $name)) continue;
        $d = new DateTimeImmutable($tag . ' 12:00');
        $d = $d->modify('+' . (($i + 7 - (int)$d->format('N')) % 7 + 1) . ' days');
        $rest = str_contains($rhythmus, 'ungerade') ? 1 : (str_contains($rhythmus, 'gerade') ? 0 : null);
        while ($rest !== null && (int)$d->format('W') % 2 !== $rest) $d = $d->modify('+7 days');
        return $d->format('Y-m-d');
    }
    return null;
}
/* „Erledigt“ gilt für den aktuellen Termin, also bis zum nächsten laut Wann/Wann 2; ohne festen Wochentag unbegrenzt. Ohne Datum
   (vor dem 26.12.2026 gespeichert) gilt es mit Rhythmus als abgelaufen – sonst fehlte der Kunde für immer unter „Heute dran“. */
function crm_erledigt_gilt(array $e): bool
{
    $am = is_string($e['anrufErledigtAm'] ?? null) && preg_match('/^\d{4}-\d{2}-\d{2}$/', $e['anrufErledigtAm']) ? $e['anrufErledigtAm'] : '2000-01-01';
    foreach (['rhythmus1', 'rhythmus2'] as $f) {
        $t = crm_termin_nach((string)($e[$f] ?? ''), $am);
        if ($t !== null && $t <= date('Y-m-d')) return false;
    }
    return true;
}
/* Gespeichertes Kundenblatt auf bekannte Felder beschränken (ältere/neuere Fassungen bleiben lesbar, GR-006).
   $aktiv: Aktiv-Stand laut Verwaltung bzw. Interessent – bestimmt den Status, solange im CRM keiner gesetzt ist */
function crm_blatt(?array $e, bool $interessent, bool $aktiv): array
{
    $gesetzt = is_array($e) && in_array($e['status'] ?? null, CRM_STATUS, true);
    $out = crm_standard($gesetzt ? $e['status'] : (!$aktiv ? 'Inaktiv' : ($interessent ? 'Interessent' : 'Aktiv')));
    foreach ($out as $k => $_) if (is_array($e) && array_key_exists($k, $e) && $k !== 'status') $out[$k] = $e[$k];
    foreach (['kontakte', 'interessen'] as $liste) if (!is_array($out[$liste])) $out[$liste] = [];
    if ($out['anrufStatus'] === 'Erledigt' && !crm_erledigt_gilt($e)) $out['anrufStatus'] = 'Offen';
    $out['geaendert'] = is_array($e) ? ($e['geaendert'] ?? null) : null;
    $out['geaendertVon'] = is_array($e) ? (string)($e['geaendertVon'] ?? '') : '';
    return $out;
}

/* ---------- Interessenten ---------- */
/* Postleitzahl: nur bei Änderung geprüft (ältere Einträge bleiben speicherbar); Deutschland (Land leer oder „Deutschland“/„DE“)
   fünfstellig, sonst Ziffern/Buchstaben/Leerzeichen/Bindestrich mit mindestens einer Ziffer (z. B. „1010“, „SW1A 1AA“) */
/* Anschrift in Deutschland: Land leer oder eine der üblichen Schreibweisen (PLZ-Prüfung, Karte, Import der Akquise) */
function crm_land_de(string $land): bool { return in_array(mb_strtolower(trim($land)), ['', 'd', 'de', 'deu', 'deutschland', 'germany'], true); }
function crm_plz_pruefen(string $plz, string $land, string $alt): void
{
    if ($plz === '' || $plz === $alt) return;
    $de = crm_land_de($land);
    if ($de ? !preg_match('/^\d{5}$/', $plz) : !preg_match('/^(?=.*\d)[A-Za-z0-9 \-]{3,10}$/', $plz))
        throw new InvalidArgumentException($de ? 'PLZ: bitte fünf Ziffern angeben.' : 'PLZ: bitte eine gültige Postleitzahl angeben.');
}
const CRM_INTERESSENT_FELDER = ['firma' => [120, 'Firma'], 'ansprechpartner' => [120, 'Ansprechpartner'], 'strasse' => [120, 'Straße'], 'plz' => [10, 'PLZ'],
    'ort' => [80, 'Ort'], 'land' => [60, 'Land'], 'telefon' => [40, 'Telefon'], 'email' => [160, 'E-Mail'], 'vertreter' => [10, 'Vertreter'], 'vertreter2' => [10, 'Vertreter 2']];
/* Hat inzwischen jemand anderes gespeichert? „vorher“ = Angaben der Seite beim Öffnen (ältere Oberflächen schicken es nicht).
   $felder: Name => [Länge, Bezeichnung]. Liefert den Rest des Satzes der Meldung, '' = keine fremde Änderung */
function crm_fremd_geaendert(array $b, ?array $alt, array $felder): string
{
    $fremd = [];
    foreach ($alt && is_array($b['vorher'] ?? null) ? $felder : [] as $f => [, $was])
        if (array_key_exists($f, $b['vorher']) && $b['vorher'][$f] !== (string)($alt[$f] ?? '')) $fremd[] = $was;
    return $fremd ? 'wurde inzwischen von ' . (($alt['geaendertVon'] ?? '') ?: 'jemand anderem') . ' geändert (' . implode(', ', $fremd) . '). Bitte prüfen und erneut speichern.' : '';
}
function crm_interessent_pruefen(array $b, ?array $alt): array
{
    $row = [];
    foreach (CRM_INTERESSENT_FELDER as $f => [$max, $was]) $row[$f] = $f === 'email' ? crm_email($b[$f] ?? '', $was) : crm_text($b[$f] ?? '', $max, $was);
    if (mb_strlen($row['firma']) < 2) throw new InvalidArgumentException('Bitte den Namen der Firma angeben.');
    $vt = array_column(crm_vertreter(), 'nr');
    foreach (['vertreter', 'vertreter2'] as $f) if ($row[$f] !== '' && $row[$f] !== (string)($alt[$f] ?? '') && !in_array($row[$f], $vt, true)) throw new InvalidArgumentException('Diesen Vertreter gibt es nicht. Vertreter werden in der Verwaltung unter Stammdaten → Vertreter gepflegt.');
    crm_plz_pruefen($row['plz'], $row['land'], (string)($alt['plz'] ?? ''));
    // Aktiv-Stand: Grundlage des Status, solange keiner gesetzt ist; die Oberfläche schickt ihn nicht mehr (Status im Kundenblatt)
    $row['aktiv'] = array_key_exists('aktiv', $b) ? !empty($b['aktiv']) : ($alt === null || !empty($alt['aktiv']));
    return $row;
}

/* ---------- Liste für die Oberfläche ---------- */
/* Eintrag ohne Stammdaten der Verwaltung – Interessent oder Kontakt der Akquise (akquise.php): eine Form für die Oberfläche */
function crm_zeile(array $i, string $art, bool $aktiv, array $blaetter, int $aktivitaeten): array
{
    $blatt = crm_blatt($blaetter[$i['id']] ?? null, true, $aktiv);
    $row = ['key' => $i['id'], 'art' => $art, 'nr' => '', 'gruppe' => '', 'gruppeNr' => '', 'aktiv' => $blatt['status'] !== 'Inaktiv', 'stammAktiv' => $aktiv, 'angebote' => []];
    foreach (CRM_INTERESSENT_FELDER as $f => $_) $row[$f] = (string)($i[$f] ?? '');
    return $row + ['crm' => $blatt, 'aktivitaeten' => $aktivitaeten];
}
/* Kunden der Verwaltung und Interessenten mit Kundenblatt; Angebote nur als Namen (Schnittstelle des Angebots).
   aktiv = Status nicht „Inaktiv“ (Karte, Wiedervorlage, Auswertung); stammAktiv = Aktiv-Stand laut Verwaltung bzw. Interessent */
function crm_liste(): array
{
    $blaetter = crm_kunden_doc()['eintraege'];
    $zahl = [];
    foreach (crm_aktivitaeten_doc()['liste'] as $a) $zahl[$a['key']] = ($zahl[$a['key']] ?? 0) + 1;
    $gruppen = [];
    foreach (kundengruppen_load()['groups'] as $g) $gruppen[(string)$g['nr']] = (string)$g['name'];
    $angebotName = [];
    $out = [];
    foreach (crm_stammkunden() as $id => $c) {
        $stamm = !empty($c['active']);
        $blatt = crm_blatt($blaetter[$id] ?? null, false, $stamm);
        $namen = [];
        foreach (customer_offers($c) as $oid) {
            if (!array_key_exists($oid, $angebotName)) { $d = offer_def($oid); $angebotName[$oid] = $d ? (string)$d['name'] : ''; }
            if ($angebotName[$oid] !== '') $namen[] = $angebotName[$oid];
        }
        $out[] = ['key' => $id, 'art' => 'kunde', 'nr' => (string)($c['nr'] ?? ''), 'firma' => (string)($c['firma'] ?? ''), 'ansprechpartner' => (string)($c['ansprechpartner'] ?? ''),
                  'strasse' => (string)($c['strasse'] ?? ''), 'plz' => (string)($c['plz'] ?? ''), 'ort' => (string)($c['ort'] ?? ''), 'land' => (string)($c['land'] ?? ''),
                  'telefon' => (string)($c['telefon'] ?? ''), 'email' => (string)($c['email'] ?? ''), 'vertreter' => (string)($c['vertreter'] ?? ''),
                  'vertreter2' => (string)($c['vertreter2'] ?? ''), 'gruppe' => $gruppen[(string)($c['gruppe'] ?? '')] ?? '', 'gruppeNr' => (string)($c['gruppe'] ?? ''), 'aktiv' => $blatt['status'] !== 'Inaktiv',
                  'stammAktiv' => $stamm, 'angebote' => $namen, 'crm' => $blatt, 'aktivitaeten' => $zahl[$id] ?? 0];
    }
    foreach (crm_interessenten_doc()['liste'] as $i) {
        $row = crm_zeile($i, 'interessent', !empty($i['aktiv']), $blaetter, $zahl[$i['id']] ?? 0);
        $a = $blaetter[$i['id']]['akquise'] ?? null;
        if (is_array($a)) {   // aus der Akquise übernommen (akq_uebernehmen): Website, Hinweis und Herkunft stehen im Kundenblatt
            // zugewiesen: von der Geschäftsführung an einen Verkäufer gegeben (akq_zuweisen, Inhaber 04.12.2026) – wer und wann
            $zu = is_array($a['zugewiesen'] ?? null) ? ['von' => (string)($a['zugewiesen']['von'] ?? ''), 'am' => ortstag((string)($a['zugewiesen']['am'] ?? ''))] : null;
            $row += ['website' => (string)($a['website'] ?? ''), 'hinweis' => (string)($a['hinweis'] ?? ''),
                     'herkunft' => ['quelle' => (string)($a['quelle'] ?? ''), 'uebernommen' => (string)($a['uebernommen'] ?? ''), 'hist' => akq_hist($a['hist'] ?? []), 'standorte' => akq_standorte($a['standorte'] ?? null), 'zugewiesen' => $zu]];
            // vor dem Feld „Website“ übernommen: die Website der Akquise gilt, bis im Kundenblatt eine eingetragen (oder gelöscht) wird
            if (!array_key_exists('website', $blaetter[$i['id']]) && is_string($a['website'] ?? null)) $row['crm']['website'] = $a['website'];
        }
        $out[] = $row;
    }
    usort($out, function ($a, $b) { return strnatcasecmp($a['firma'], $b['firma']) ?: strcmp($a['key'], $b['key']); });
    return $out;
}

/* ---------- Schnittstelle für den Kunden-Dialog der Verwaltung (Inhaber 01.12.2026) ----------
   Segment, Wann und Wann 2 lassen sich auch unter Verwaltung → Kunden pflegen. Gespeichert bleibt alles im Kundenblatt des CRM
   (crm-kunden, eine Stelle); die Verwaltung liest und schreibt nur über diese Funktionen. Ansehen mit crm.sehen, ändern mit
   crm.bearbeiten (zusätzlich zum Recht der Verwaltung). */
const CRM_STAMM_FELDER = ['segment', 'rhythmus1', 'rhythmus2'];
function crm_vertrieb_auswahl(array $me): ?array
{
    if (!may($me, 'crm.sehen')) return null;
    $werte = [];
    foreach (crm_kunden_doc()['eintraege'] as $id => $e) {
        if (!is_array($e) || str_starts_with((string)$id, 'i')) continue;   // Interessenten kennt die Verwaltung nicht
        $w = array_intersect_key($e, array_flip(CRM_STAMM_FELDER));
        if ($w) $werte[(string)$id] = $w;
    }
    return ['bearbeiten' => may($me, 'crm.bearbeiten'), 'segmente' => CRM_SEGMENTE, 'standard' => crm_standard('Aktiv')['segment'], 'rhythmen' => crm_rhythmen(), 'werte' => (object)$werte];
}
/* Eingaben prüfen (vor dem Speichern der Stammdaten, damit nichts halb gespeichert wird) – null = nichts zu ändern */
function crm_vertrieb_pruefen($felder, array $me): ?array
{
    if ($felder === null || $felder === []) return null;
    if (!is_array($felder)) fail('Segment und Wann: ungültige Angaben.', 422);
    if (!may($me, 'crm.bearbeiten')) fail('Für Segment und Wann fehlt Ihnen die Berechtigung „CRM bearbeiten“.', 403);
    $F = crm_felder(); $neu = [];
    foreach ($felder as $f => $v) {
        if (!in_array($f, CRM_STAMM_FELDER, true)) fail('Unbekanntes Feld: ' . substr((string)$f, 0, 40), 422);
        $neu[$f] = ($F[$f][1])($v);
    }
    return $neu;
}
/* Geprüfte Felder ins Kundenblatt schreiben – wie crm_kunde_save (nur geänderte Felder, Protokoll ohne Inhalte außer Auswahl) */
function crm_vertrieb_setzen(string $id, array $neu, array $me): void
{
    [, $nr] = crm_firma_nr($id);
    $aktiv = crm_ist_aktiv($id);
    with_lock('crm-kunden', function () use ($id, $neu, $nr, $aktiv, $me) {
        $doc = crm_kunden_doc();
        $alt = $doc['eintraege'][$id] ?? [];
        $d = crm_protokoll_aenderungen($id, $nr, crm_blatt($alt, false, $aktiv), $neu);
        if (!$d) return;
        $doc['eintraege'][$id] = array_merge($alt, $neu, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
        crm_schreiben('crm-kunden', $doc);
        audit('crm', 'CRM: Kundenblätter bearbeitet (Verwaltung)', $d, null, true);
    });
}

/* Status eines Kunden der Verwaltung (Cockpit: „aktive Kunden“ = Status Aktiv) */
function crm_kunde_status(string $id, array $c, array $blaetter): string
{
    return crm_blatt($blaetter[$id] ?? null, false, !empty($c['active']))['status'];
}

/* Startseite des Dashboards („Heute für Sie“, lib/startseite.php): Wiedervorlagen der eigenen Kunden und Interessenten (wie
   „Mein Cockpit“: Vertreter oder Vertreter 2 = Vertreter des Mitarbeiters), mit nächstem Schritt, wenn einer eingetragen ist – überfällig, heute oder in
   höchstens drei Tagen. Ohne Vertreternummer am Konto keine Punkte. */
function crm_startseite(array $me): array
{
    $v = (string)($me['vertreter'] ?? '');
    if (!may($me, 'crm.sehen') || $v === '') return [];
    $heute = date('Y-m-d'); $out = [];
    foreach (crm_liste() as $k) {
        if (($k['vertreter'] ?? '') !== $v && ($k['vertreter2'] ?? '') !== $v) continue;
        $c = $k['crm'];
        if ((string)$c['wiedervorlage'] === '') continue;
        $art = startseite_art(startseite_tage((string)$c['wiedervorlage'], $heute));
        if ($art === '') continue;
        $out[] = ['art' => $art, 'titel' => 'Wiedervorlage: ' . ($k['firma'] !== '' ? $k['firma'] : 'ohne Namen'),
                  'detail' => mb_strimwidth((string)$c['naechsterSchritt'], 0, 90, '…'), 'datum' => (string)$c['wiedervorlage'], 'ziel' => 'wiedervorlagen'];
    }
    return $out;
}

/* Karte: Koordinaten der Anschriften aus dem Adressverzeichnis des Servers (lib/adressen.php) – je Kunde bzw. Interessent
   [Breite, Länge, 'h' | 's'] (Hausnummer bzw. Straße). Ohne Treffer, ohne Straße, im Ausland oder ohne Verzeichnis fehlt der
   Eintrag – die Karte nimmt dann wie bisher den Mittelpunkt der Postleitzahl. Nichts wird gespeichert. */
function crm_karte_punkte(): array
{
    if (!adressen_db()) return [];
    $alle = [];
    foreach (crm_stammkunden() as $id => $c) $alle[(string)$id] = $c;
    foreach (crm_interessenten_doc()['liste'] as $i) $alle[(string)$i['id']] = $i;
    $out = [];
    foreach ($alle as $key => $e) {
        if (!crm_land_de((string)($e['land'] ?? ''))) continue;
        $strasse = trim((string)($e['strasse'] ?? ''));
        if ($strasse === '') continue;
        $p = adressen_punkt($strasse, (string)($e['plz'] ?? ''), (string)($e['ort'] ?? ''));
        if ($p) $out[(string)$key] = [round($p['lat'], 5), round($p['lon'], 5), $p['genau'] === 'haus' ? 'h' : 's'];
    }
    return $out;
}

/* Empfänger für „Angebot senden“ (Inhaber 02.12.2026): nur Adressen dieses Kunden – die allgemeine Adresse der Stammdaten
   (Anrede wie bisher mit dem Ansprechpartner der Stammdaten) und die Ansprechpartner des Kundenblatts mit E-Mail (Anrede mit
   ihrem Namen); gleiche Adresse einmal, die erste gewinnt. $an: gewählte Adressen aus dem Browser – jede muss eine dieser
   Adressen sein (sonst 422), Name und Schreibweise kommen immer vom Server. Ergebnis: [['email', 'name'], …] */
function crm_empfaenger(array $c, $an): array
{
    if (!is_array($an) || !$an) fail('Bitte mindestens einen Empfänger wählen.', 422);
    if (count($an) > CRM_MAX_EMPFAENGER) fail('Höchstens ' . CRM_MAX_EMPFAENGER . ' Empfänger auf einmal.', 422);
    $bekannt = [];
    $kontakte = crm_kunden_doc()['eintraege'][(string)$c['id']]['kontakte'] ?? [];
    foreach ([['email' => $c['email'] ?? '', 'name' => $c['ansprechpartner'] ?? ''], ...(is_array($kontakte) ? $kontakte : [])] as $p) {
        $m = trim((string)($p['email'] ?? ''));
        if ($m !== '' && !isset($bekannt[mb_strtolower($m)])) $bekannt[mb_strtolower($m)] = ['email' => $m, 'name' => trim((string)($p['name'] ?? ''))];
    }
    $out = [];
    foreach ($an as $x) {
        $k = is_string($x) ? mb_strtolower(trim($x)) : '';
        if (!isset($bekannt[$k])) fail('Diese Adresse gehört nicht zu diesem Kunden – bitte im Kundenblatt als Ansprechpartner eintragen.', 422);
        $out[$k] = $bekannt[$k];
    }
    return array_values($out);
}

/* Aktivität in den Verlauf (Schnappschuss von Firma und Kundennummer, GR-106): setzt „Letzter Kontakt“, bei einer Bestellung
   auch „Letzter Auftrag“, und bei Angabe den nächsten Schritt mit Wiedervorlage. Prüfung der Eingaben beim Aufrufer. */
function crm_aktivitaet_schreiben(string $key, string $art, string $notiz, array $me, string $naechster = '', string $faellig = ''): array
{
    [$firma, $nr] = crm_firma_nr($key);
    $heute = date('Y-m-d');
    return with_lock('crm-kunden', function () use ($key, $art, $notiz, $naechster, $faellig, $firma, $nr, $me, $heute) {
        $akt = crm_aktivitaeten_doc();
        $e = ['id' => crm_id('a'), 'key' => $key, 'art' => $art, 'notiz' => $notiz, 'naechster' => $naechster, 'faellig' => $faellig,
              'at' => now(), 'von' => $me['name'], 'vonId' => $me['id'], 'firma' => $firma, 'nr' => $nr];   // Schnappschuss (GR-106)
        $akt['liste'][] = $e;
        if (count($akt['liste']) > CRM_MAX_AKTIVITAETEN) $akt['liste'] = array_slice($akt['liste'], -CRM_MAX_AKTIVITAETEN);
        crm_schreiben('crm-aktivitaeten', $akt);
        $doc = crm_kunden_doc();
        $blatt = $doc['eintraege'][$key] ?? [];
        $blatt['letzterKontakt'] = $heute;
        if ($art === 'Bestellung') $blatt['letzterAuftrag'] = $heute;
        if ($naechster !== '') { $blatt['naechsterSchritt'] = $naechster; $blatt['wiedervorlage'] = $faellig; }
        $doc['eintraege'][$key] = array_merge($blatt, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
        crm_schreiben('crm-kunden', $doc);
        return $e;
    });
}

/* Aktivität für die Oberfläche (ohne interne Kennungen der Person) */
function crm_aktivitaet_aus(array $a): array
{
    return ['id' => $a['id'], 'key' => $a['key'], 'art' => $a['art'], 'notiz' => (string)($a['notiz'] ?? ''), 'naechster' => (string)($a['naechster'] ?? ''),
            'faellig' => (string)($a['faellig'] ?? ''), 'at' => $a['at'], 'von' => (string)($a['von'] ?? ''), 'firma' => (string)($a['firma'] ?? ''), 'nr' => (string)($a['nr'] ?? '')];
}

/* Protokolleintrag (GR-106 unberührt): ohne Kontaktdaten und Notizen – nur Kundennummer, Feld und bei Auswahlfeldern der Wert */
function crm_protokoll_aenderungen(string $key, string $nr, array $alt, array $neu): array
{
    $d = [];
    $txt = function ($v) { return is_bool($v) ? ($v ? 'ja' : 'nein') : (is_array($v) ? (string)count($v) : (string)($v ?? '')); };
    foreach (crm_felder() as $f => [$label, , $mitWert]) {
        if (!array_key_exists($f, $neu)) continue;
        $a = $alt[$f] ?? null; $b = $neu[$f];
        if (json_encode($a) === json_encode($b)) continue;
        $d[] = ['k' => "crm:$key|$f", 'code' => $nr !== '' ? $nr : 'Interessent', 'name' => '', 'f' => $label,
                'from' => $mitWert ? $txt($a) : '', 'to' => $mitWert ? $txt($b) : 'geändert'];
    }
    return $d;
}

/* CSV (Semikolon, UTF-8 mit BOM – öffnet in Excel direkt richtig) */
function crm_csv(array $liste, array $vertreter): string
{
    $vn = []; foreach ($vertreter as $v) $vn[$v['nr']] = $v['name'];
    $kopf = ['Art', 'Kundennummer', 'Firma', 'Status', 'Vertreter', 'Vertreter 2', 'Kundengruppe', 'Kategorie', 'Straße', 'PLZ', 'Ort', 'Land', 'Telefon', 'E-Mail',
             'Ansprechpartner', 'Weitere Ansprechpartner', 'Wann', 'Wann 2', 'Erledigt', 'Nächster Schritt', 'Wiedervorlage', 'Letzter Kontakt', 'Letzter Auftrag',
             'Potenzial kg', 'Netto €/kg', 'DB €/kg', 'Ø Bestellmenge kg', 'Kontaktpräferenz', 'Notiz', 'Website'];   // neue Spalten nur hinten anfügen
    $zelle = function ($v) {
        $s = is_float($v) ? str_replace('.', ',', (string)$v) : (string)$v;
        if ($s !== '' && strpbrk($s[0], "=+-@\t\r") !== false) $s = "'" . $s;   // keine Formeln in Excel (CSV-Injection), auch nach Tabulator
        return '"' . str_replace('"', '""', str_replace(["\r", "\n"], ' ', $s)) . '"';
    };
    $zeilen = [implode(';', array_map($zelle, $kopf))];
    foreach ($liste as $k) {
        $c = $k['crm'];
        $weitere = implode(' | ', array_map(function ($p) { return trim(implode(', ', array_filter([$p['name'] ?? '', $p['funktion'] ?? '', $p['telefon'] ?? '', $p['telefon2'] ?? '', $p['email'] ?? '']))); }, $c['kontakte']));
        $zeilen[] = implode(';', array_map($zelle, [$k['art'] === 'kunde' ? 'Kunde' : 'Interessent', $k['nr'], $k['firma'], $c['status'],
            $vn[$k['vertreter']] ?? $k['vertreter'], $vn[$k['vertreter2']] ?? $k['vertreter2'], $k['gruppe'], $c['segment'], $k['strasse'], $k['plz'], $k['ort'],
            $k['land'], $k['telefon'], $k['email'], $k['ansprechpartner'], $weitere, $c['rhythmus1'], $c['rhythmus2'], $c['anrufStatus'], $c['naechsterSchritt'],
            $c['wiedervorlage'], $c['letzterKontakt'], $c['letzterAuftrag'], $c['potenzialKg'] ?? '', $c['preisKg'] ?? '', $c['dbKg'] ?? '', $c['bestellKg'] ?? '',
            $c['praeferenz'], $c['notiz'], $c['website']]));
    }
    return "\xEF\xBB\xBF" . implode("\r\n", $zeilen) . "\r\n";
}

/* ---------- MHD-Ware: Artikel kurz vor Ablauf und ihre Käufer (Recht crm.mhd_ware; seit 01.12.2026 als Kachel im Cockpit,
   module/crm/cockpit.php crm_cockpit_mhd – der eigene Reiter entfällt, Inhaber 01.12.2026) ----------
   MHD-Liste über die Schnittstelle des Bestands (mhd_liste_ohne_preise: Artikel, MHD, Stufe, kg – keine Preise), Käufer über
   die Schnittstelle des Controllings (umsatzdaten_kaeufer: Menge, Liefertage, letzter Kauf – keine Beträge); beide nur lesend
   (regeln/datenverantwortung.toml). Zuordnung zum Kundenblatt über die Kundennummer der Verwaltung. */
const CRM_MHD_MONATE = 3;         // Käufe der letzten 3 Monate zählen (Inhaber 01.11.2026)
const CRM_MHD_MAX_KUNDEN = 300;   // Wiedervorlage für höchstens so viele Kunden auf einmal

/* Zeitraum „letzte n Monate“ bis heute (einschließlich): Beginn am Tag nach dem gleichen Tag n Monate früher – am Monatsende
   ohne Überlauf (31.05. → ab 01.03., nicht ab 04.03.) */
function crm_mhd_zeitraum(int $monate, string $heute): array
{
    $h = new DateTimeImmutable($heute . 'T12:00:00');
    $m = $h->modify('first day of this month')->modify("-$monate months");
    $start = $m->setDate((int)$m->format('Y'), (int)$m->format('m'), min((int)$h->format('d'), (int)$m->format('t')));
    return [$start->modify('+1 day')->format('Y-m-d'), $h->format('Y-m-d')];
}
function crm_mhd_liste(): array
{
    require_once __DIR__ . '/../../lib/bestand-mhd.php';
    return mhd_liste_ohne_preise();
}
function crm_artikel_code($v): string
{
    $c = is_string($v) ? trim($v) : '';
    if (!preg_match('#^[0-9A-Za-z._/-]{1,20}$#', $c)) fail('Bitte einen gültigen Artikel wählen.', 422);
    return $c;
}
/* Artikel mit MHD-Angaben (aus der MHD-Liste) bzw. Name aus den Umsatzdaten */
function crm_mhd_artikel(string $code, array $liste): array
{
    foreach ($liste['zeilen'] as $a) if (code_key($a['code']) === code_key($code)) return ['nr' => $a['code'], 'name' => $a['name'], 'mhd' => $a['mhd'], 'stufe' => $a['stufe'], 'mhdKg' => $a['mhdKg'], 'kg' => $a['kg']];
    $namen = umsatzdaten_artikelliste();
    $name = null;
    foreach ($namen as $nr => $n) if (code_key((string)$nr) === code_key($code)) { $name = $n; break; }
    return ['nr' => $code, 'name' => $name ?? 'Artikel ' . $code, 'mhd' => null, 'stufe' => '', 'mhdKg' => null, 'kg' => null];
}
/* Alle gültigen Schlüssel (Kunden der Verwaltung und Interessenten) mit [Firma, Kundennummer, aktiv] – einmal gelesen statt
   je Schlüssel (crm_firma_nr/crm_ist_aktiv lesen bei jedem Aufruf neu). Bewusst ohne Kontakte der Akquise: die
   MHD-Wiedervorlage gilt nur für Kunden und Interessenten. */
function crm_schluessel_menge(): array
{
    $o = [];
    foreach (crm_stammkunden() as $id => $c) $o[(string)$id] = [(string)($c['firma'] ?? ''), (string)($c['nr'] ?? ''), !empty($c['active'])];
    foreach (crm_interessenten_doc()['liste'] as $i) $o[(string)$i['id']] = [(string)($i['firma'] ?? ''), '', !empty($i['aktiv'])];
    return $o;
}
/* Text des nächsten Schritts für die Wiedervorlage („MHD-Ware anbieten: Rinderhüfte (40100), MHD 06.11.“) */
function crm_mhd_schritt(array $a): string
{
    return 'MHD-Ware anbieten: ' . $a['name'] . ' (' . $a['nr'] . ')' . ($a['mhd'] ? ', MHD ' . substr($a['mhd'], 8, 2) . '.' . substr($a['mhd'], 5, 2) . '.' : '');
}
