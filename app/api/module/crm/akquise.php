<?php
declare(strict_types=1);
/* CRM · Akquise (Inhaber 03.12.2026): Pool möglicher Kunden, aus dem sich Verkäufer Kontakte ziehen, sie bearbeiten und am
   Ende ins CRM übernehmen. Aktionen crm_akquise* in app/api/aktionen/crm.php, Oberfläche app/module/crm/akquise.js.

   Dokument crm-akquise: { liste: [Kontakt] } – ein Kontakt hat die Adressfelder eines Interessenten, dazu Website, Hinweis,
   Bereich (= Kategorie CRM_SEGMENTE), Liste (quelle) und den Stand:
     pool   noch niemandem zugeordnet (Import oder zurückgegeben)
     offen  von einem Mitarbeiter gezogen (von, vonName, vonVertreter, gezogen) – „Meine Akquise“
     kein   kein Interesse (grund) – bleibt beim Mitarbeiter, bis er zurück in den Pool geht
   Ein Kontakt hat von Anfang an einen Schlüssel wie ein Interessent („i…“). Gezogene Kontakte nutzen damit Kundenblatt
   (crm-kunden: Ansprechpartner, Interessen, Wiedervorlage) und Verlauf (crm-aktivitaeten) des CRM unverändert – die
   Schlüsselprüfungen in crm.php kennen sie (crm_interessent → akq_in_arbeit). „Ins CRM übernehmen“ legt den Interessenten mit
   demselben Schlüssel an und nimmt die Zeile hier heraus: Kundenblatt und Verlauf gehen mit, nichts wird kopiert. Solange ein
   Kontakt in der Akquise ist, steht er in keiner Liste des CRM (Kunden, Wiedervorlagen, Karte, Cockpit, Auswertung, CSV).
   Seit 04.12.2026 (Inhaber) ist die Akquise das Werkzeug der Geschäftsführung: Reiter und alle Aktionen nur mit crm.master
   (akq_master; schreiben dazu crm.bearbeiten). Sie gibt Kontakte an Verkäufer (akq_zuweisen): die werden sofort Interessenten
   des Vertreters mit Wiedervorlage heute und stehen in seinem Cockpit unter „Heute dran“ (Kennzeichen „Akquise“). Der Knopf
   „Interessent“ der Kundenliste legt mit „CRM bearbeiten“ einen Interessenten direkt im CRM an (akq_speichern mit „crm“).
   Zusammenfassen (Inhaber 03.12.2026): mehrere Kontakte des Pools, die zu einer Zentrale gehören, werden ein
   Kontakt – die übrigen stehen als „standorte“ an ihm (Firma, Anschrift, Telefon, E-Mail) und gelten weiter als bekannt. Kundenblatt und Verlauf
   eines gezogenen Kontakts folgen den Rechten des CRM wie bei jedem Kunden. Alle Schreibvorgänge unter der Sperre „crm-kunden“. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* shortcut: Pool und gezogene Kontakte stehen in einem Dokument, jeder Zugriff liest es ganz – gemessen mit 10 000 Kontakten
   (5,6 MB): einmal lesen 50 ms und 34 MB Spitze, lesen-ändern-schreiben 77 ms (Betrieb: memory_limit 128M); bei 20 000 schon
   68 MB. Eine Notiz oder Feldänderung an einem gezogenen Kontakt liest es einmal (akq_gezogen), der Start des CRM auch. Wird
   der Pool größer, gehört er in eine eigene Tabelle mit Index statt in ein Dokument. */
const AKQ_MAX = 10000;         // Kontakte in der Akquise (Pool und gezogen)
const AKQ_IMPORT_MAX = 5000;   // Zeilen je Import
const AKQ_ZIEHEN_MAX = 25;     // Kontakte, die jemand auf einmal zieht
const AKQ_POOL_ZEILEN = 50;    // Treffer, die die Poolsuche an den Browser gibt
const AKQ_VORSCHAU = 30;       // neue Zeilen, die die Vorschau des Imports zeigt
const AKQ_VORSCHAU_WEG = 300;  // übersprungene Zeilen (Dubletten, Kunden, ohne Firma), die sie zeigt
const AKQ_STAND_TEXT = ['pool' => 'zurück in den Pool', 'kein' => 'kein Interesse', 'offen' => 'wieder aufgenommen'];
const AKQ_ZUSATZ = ['website' => [160, 'Website'], 'hinweis' => [300, 'Hinweis']];   // Firmendaten über die Adresse eines Interessenten hinaus
const AKQ_STANDORTE_MAX = 200; // Standorte an einem zusammengefassten Kontakt
const AKQ_STANDORT_FELDER = ['firma', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'telefon', 'email', 'hinweis'];
/* Firmendaten eines Kontakts: Name => [Länge, Bezeichnung] */
function akq_felder(): array { return array_diff_key(CRM_INTERESSENT_FELDER, ['vertreter' => 0, 'vertreter2' => 0]) + AKQ_ZUSATZ; }

function akq_doc(): array
{
    $d = store_read('crm-akquise');
    return ['rev' => (int)($d['rev'] ?? 0), 'liste' => is_array($d['liste'] ?? null) ? array_values($d['liste']) : []];
}
function akq_schreiben(array $doc): void { unset($GLOBALS['akq_gezogen']); crm_schreiben('crm-akquise', $doc); }
function akq_find(array $doc, string $id): ?int
{
    foreach ($doc['liste'] as $i => $l) if ($l['id'] === $id) return $i;
    return null;
}
/* Gezogene Kontakte (Stand offen oder kein Interesse) nach Schlüssel – je Anfrage einmal gelesen: die Schlüsselprüfungen des
   CRM fragen für eine Notiz mehrfach, und das Dokument enthält auch den ganzen Pool. akq_schreiben vergisst das Gemerkte;
   in den Sperren liest dieses Modul immer neu (akq_doc). */
function akq_gezogen(): array
{
    return $GLOBALS['akq_gezogen'] ??= array_column(array_filter(akq_doc()['liste'], fn($l) => $l['stand'] !== 'pool'), null, 'id');
}
/* Gezogener Kontakt: für ihn gelten Kundenblatt und Verlauf des CRM – null für unbekannte Schlüssel und Kontakte im Pool */
function akq_in_arbeit(string $id): ?array { return akq_gezogen()[$id] ?? null; }
/* Die Akquise (Reiter, Pool, Ziehen, Zuweisen, Stand, Firmendaten, Import) nur mit crm.master (Inhaber 04.12.2026) */
function akq_master(array $me): void
{
    if (!may($me, 'crm.master')) fail('Die Akquise sieht nur, wer das Recht „CRM: Master-Cockpit“ hat.', 403);
}
/* Gibt es die Firma schon (akq_treffer gegen Kunden und Akquise)? Dann 409 mit code „doppelt“. Den Kunden nennt die Meldung
   (ihn sieht jeder im CRM), einen Kontakt der Akquise nicht */
function akq_doppelt(array $row, array $doc): void
{
    $kunde = akq_treffer($row, akq_kunden_index());
    $da = $kunde ? null : akq_treffer($row, akq_akquise_index($doc));
    $wo = $kunde ? 'als Kunden oder Interessenten im CRM: ' . $kunde['firma'] . ' (' . $kunde['grund'] . ')' : ($da ? 'in der Akquise (' . $da['grund'] . ')' : null);
    if ($wo !== null) respond(['ok' => false, 'code' => 'doppelt', 'error' => '„' . $row['firma'] . '“ gibt es schon ' . $wo . '.'], 409);
}
/* Wer darf Stand und Firmendaten eines gezogenen Kontakts ändern: wer ihn gezogen hat oder crm.master */
function akq_eigen(array $l, array $me): void
{
    if (($l['von'] ?? '') !== $me['id'] && !may($me, 'crm.master')) fail('Diesen Kontakt bearbeitet ' . (($l['vonName'] ?? '') ?: 'ein Kollege') . '.', 403);
}
/* Angaben am Kontakt, sobald ihn jemand zieht oder für sich anlegt (vonVertreter: sein Vertreter für die Übernahme ins CRM) */
function akq_gezogen_von(array $me): array
{
    return ['stand' => 'offen', 'von' => $me['id'], 'vonName' => $me['name'], 'vonVertreter' => (string)($me['vertreter'] ?? ''), 'gezogen' => now(), 'grund' => ''];
}

/* Wörter eines Firmennamens ohne Rechtsform und Satzzeichen, klein und ohne Umlaute wie die Adressen der Plattform (adressen_klein) */
function akq_worte(string $firma): array
{
    $f = preg_replace('/\b(gmbh|mbh|co|kg|ohg|ug|ag|eg|ek|gbr|ev)\b|\be\.\s?[kv]\./u', ' ', adressen_klein($firma)) ?? '';
    return preg_split('/[^\p{L}\p{N}]+/u', $f, -1, PREG_SPLIT_NO_EMPTY) ?: [];
}
/* Name zum Vergleichen: Firma ohne Rechtsform, Satzzeichen und Groß-/Kleinschreibung */
function akq_name(string $firma): string { return implode('', akq_worte($firma)); }
const AKQ_PLZ_LAND = '/^de?[\s-]*(?=\d{4,5}$)/i';   // Länderkennung vor einer deutschen PLZ: „D-20095“, „DE 20095“
/* PLZ zum Vergleichen: ohne Länderkennung, Leerzeichen und führende Nullen (Excel liest „01067“ als 1067) – leer, wenn keine Ziffer
   darin steht („k. A.“ ist keine PLZ, an der sich etwas wiedererkennen ließe) */
function akq_plz(string $plz): string
{
    $plz = ltrim(preg_replace(['/\s+/', AKQ_PLZ_LAND], '', $plz) ?? '', '0');
    return preg_match('/\d/', $plz) ? $plz : '';
}
/* Wörter eines Firmennamens, an denen sich ein ähnlicher Name erkennen lässt: ab 3 Zeichen („am“, „e“ zählen nicht), jedes einmal */
function akq_merkworte(string $firma): array
{
    return array_unique(array_filter(akq_worte($firma), fn($w) => mb_strlen($w) >= 3));
}
/* Telefonnummer zum Vergleichen: nur Ziffern, ohne +49/0049 und führende Nullen – leer unter 6 Ziffern. Eine andere
   Landesvorwahl bleibt am „+“ erkennbar („+43 1 …“ ist nicht „0431 …“) */
function akq_tel(string $t): string
{
    $t = preg_replace('/(?<!\d)(\+|00)\s*49/', '0', $t, 1) ?? '';
    $d = ltrim(preg_replace('/\D+/', '', $t) ?? '', '0');
    return strlen($d) < 6 ? '' : (preg_match('/(?<!\d)(\+|00)/', $t) ? '+' : '') . $d;
}
/* Straße zum Vergleichen (adressen_norm_strasse: „Hauptstraße 5“ = „Hauptstr. 5“; „5-7“ bleibt von „57“ verschieden) – leer ohne
   Hausnummer: die Straße allein sagt zu wenig */
function akq_strasse(string $s): string
{
    $s = adressen_norm_strasse(preg_replace('/(?<=\d)\s*-\s*(?=\d)/', 'bis', $s) ?? '');
    return preg_match('/\d/', $s) ? $s : '';
}
/* Index zum Wiedererkennen einer Adresse (akq_treffer): E-Mail-Adressen und Telefonnummern → Firma, dazu je Name und je PLZ die
   Adressen. $eng: gleiche E-Mail oder Telefonnummer zählt nur bei gleicher PLZ – für Kontakte der Akquise und die Zeilen einer
   Liste, wo Filialen eine Zentralnummer teilen und einzeln bleiben (zusammenfassen kann sie der Master, akq_zusammenfassen) */
function akq_index(bool $eng): array { return ['eng' => $eng, 'mail' => [], 'tel' => [], 'name' => [], 'plz' => []]; }
/* Schlüssel einer E-Mail-Adresse oder Telefonnummer im Index: im engen Index mit der PLZ – ohne PLZ zählt sie dort nicht (sonst
   fielen alle Filialen einer Liste ohne PLZ-Spalte zusammen). Leer heißt: nicht im Index */
function akq_schluessel(array $ix, string $wert, string $plz): string
{
    if ($wert === '' || !$ix['eng']) return $wert;
    return $plz === '' ? '' : $wert . '|' . $plz;
}
/* Eine Adresse in den Index: $c mit Firma, Anschrift, Telefon, E-Mail; $personen = weitere Ansprechpartner (Kundenblatt); $wer
   nennt akq_treffer als Firma. $nurName: nur der Name zählt (Kunden, die das CRM nicht zeigt) */
function akq_index_rein(array &$ix, array $c, string $wer, array $personen = [], bool $nurName = false): void
{
    $firma = trim((string)($c['firma'] ?? ''));
    $name = akq_name($firma); $plz = akq_plz((string)($c['plz'] ?? ''));
    if ($name !== '') $ix['name'][$name][] = ['plz' => $plz, 'ort' => adressen_klein(trim((string)($c['ort'] ?? ''))), 'firma' => $wer];
    if ($nurName || $firma === '') return;
    foreach ([$c, ...$personen] as $p) {
        if (!is_array($p)) continue;
        if (($k = akq_schluessel($ix, mb_strtolower(trim((string)($p['email'] ?? ''))), $plz)) !== '') $ix['mail'][$k] ??= $wer;
        foreach (['telefon', 'telefon2'] as $f) if (($k = akq_schluessel($ix, akq_tel((string)($p[$f] ?? '')), $plz)) !== '') $ix['tel'][$k] ??= $wer;
    }
    if ($plz !== '') $ix['plz'][$plz][] = ['worte' => akq_merkworte($firma), 'strasse' => akq_strasse((string)($c['strasse'] ?? '')), 'firma' => $wer];
}
/* Kunden der Verwaltung, Interessenten des CRM (mit den Ansprechpartnern im Kundenblatt) und die Standorte übernommener Kontakte.
   Kunden der Gruppen, die das CRM nicht zeigt (crm_gruppe_aus: Mitarbeiter, REWE), nur mit dem Namen und ohne ihn zu nennen –
   über Telefon oder E-Mail ließe sich sonst abfragen, wem sie gehören */
function akq_kunden_index(): array
{
    $ix = akq_index(false);
    $blaetter = crm_kunden_doc()['eintraege'];
    foreach (customers_load()['customers'] as $c) {
        if (!is_array($c)) continue;
        $aus = crm_gruppe_aus($c);
        akq_index_rein($ix, $c, $aus ? 'Kunde der Verwaltung, nicht im CRM' : trim((string)($c['firma'] ?? '')), (array)($blaetter[(string)($c['id'] ?? '')]['kontakte'] ?? []), $aus);
    }
    foreach (crm_interessenten_doc()['liste'] as $c) akq_index_rein($ix, $c, $c['firma'], (array)($blaetter[(string)$c['id']]['kontakte'] ?? []));
    foreach ($blaetter as $kb) foreach (akq_standorte($kb['akquise']['standorte'] ?? null) as $x) akq_index_rein($ix, $x, $x['firma']);
    return $ix;
}
/* Alle Kontakte der Akquise (Pool, gezogen, kein Interesse) samt ihren zusammengefassten Standorten */
function akq_akquise_index(array $doc): array
{
    $ix = akq_index(true);
    foreach ($doc['liste'] as $l) foreach ([$l, ...akq_standorte($l['standorte'] ?? null)] as $x) akq_index_rein($ix, $x, $x['firma']);
    return $ix;
}
/* Gibt es diese Adresse im Index schon (Inhaber 03.12.2026: Kunden gehören nicht in den Pool, Dubletten nicht in die Liste)? Antwort
   ['firma' => wer, 'grund' => woran erkannt] oder null. Erkannt wird an: gleicher E-Mail-Adresse · gleicher Telefonnummer (beides
   im engen Index nur bei gleicher PLZ) · gleichem Namen (akq_name) bei gleicher PLZ – fehlt eine PLZ, muss der Ort gleich sein ·
   bei gleicher PLZ an einem Namen, dessen Wörter (akq_merkworte, mindestens zwei) alle im anderen stehen („EDEKA Meyer“ = „EDEKA
   Meyer Frischemarkt“) – außer beide nennen verschiedene Straßen („5“ und „5a“ derselben Straße sind keine) –, oder an gleicher
   Straße mit Hausnummer und einem gemeinsamen Wort ab 4 Buchstaben */
function akq_treffer(array $x, array $ix): ?array
{
    $treffer = fn(string $firma, string $grund) => ['firma' => $firma, 'grund' => $grund];
    $firma = (string)($x['firma'] ?? ''); $plz = akq_plz((string)($x['plz'] ?? ''));
    $mail = akq_schluessel($ix, mb_strtolower(trim((string)($x['email'] ?? ''))), $plz);
    if (isset($ix['mail'][$mail])) return $treffer($ix['mail'][$mail], 'gleiche E-Mail-Adresse');
    $tel = akq_schluessel($ix, akq_tel((string)($x['telefon'] ?? '')), $plz);
    if (isset($ix['tel'][$tel])) return $treffer($ix['tel'][$tel], 'gleiche Telefonnummer');
    $ort = adressen_klein(trim((string)($x['ort'] ?? '')));
    foreach ($ix['name'][akq_name($firma)] ?? [] as $k) {
        $ohnePlz = ($k['plz'] === '' || $plz === '') && $k['ort'] === $ort && ($ort !== '' || $k['plz'] === $plz);   // dann entscheidet der Ort
        if (($plz !== '' && $k['plz'] === $plz) || $ohnePlz) return $treffer($k['firma'], 'gleicher Name');
    }
    $worte = akq_merkworte($firma); $strasse = akq_strasse((string)($x['strasse'] ?? ''));
    $ohneNr = fn(string $s) => preg_replace('/\d.*$/', '', $s);
    foreach ($ix['plz'][$plz] ?? [] as $k) {
        $beide = array_intersect($worte, $k['worte']);
        $andereStrasse = $strasse !== '' && $k['strasse'] !== '' && $ohneNr($strasse) !== $ohneNr($k['strasse']);
        if (!$andereStrasse && count($beide) >= 2 && count($beide) === min(count($worte), count($k['worte']))) return $treffer($k['firma'], 'ähnlicher Name, gleiche PLZ');
        if ($strasse !== '' && $strasse === $k['strasse'] && array_filter($beide, fn($b) => mb_strlen($b) >= 4)) return $treffer($k['firma'], 'gleiche Anschrift');
    }
    return null;
}

/* Firmendaten prüfen wie die Adresse eines Interessenten (crm_interessent_pruefen, ohne Vertreter), dazu Website, Hinweis, Bereich */
function akq_pruefen(array $b, ?array $alt): array
{
    $row = array_intersect_key(crm_interessent_pruefen(['vertreter' => '', 'vertreter2' => ''] + $b, $alt), akq_felder());
    foreach (AKQ_ZUSATZ as $f => [$max, $was]) $row[$f] = crm_text($b[$f] ?? '', $max, $was);
    $row['bereich'] = crm_wahl($b['bereich'] ?? '', CRM_SEGMENTE, 'Bereich') ?: 'Nicht zugeordnet';
    return $row;
}

/* Verlauf je Schlüssel für die Liste: Zahl der Aktivitäten und ob eine davon ein „Angebot“ war – daraus die Stufe (akq_eintrag) */
function akq_verlauf(): array
{
    $v = [];
    foreach (crm_aktivitaeten_doc()['liste'] as $a) {
        if (($a['key'][0] ?? '') !== 'i') continue;
        $v[$a['key']] ??= ['n' => 0, 'angebot' => false];
        $v[$a['key']]['n']++;
        if ($a['art'] === 'Angebot') $v[$a['key']]['angebot'] = true;
    }
    return $v;
}
/* Standorte eines zusammengefassten Kontakts (akq_zusammenfassen) bzw. der Herkunft im Kundenblatt, beim Lesen und Schreiben:
   aus der gespeicherten Liste (oder Kontaktzeilen) je Standort die Felder AKQ_STANDORT_FELDER als Text */
function akq_standorte($liste): array
{
    $out = [];
    foreach (is_array($liste) ? $liste : [] as $s) {
        if (!is_array($s)) continue;
        $o = [];
        foreach (AKQ_STANDORT_FELDER as $f) $o[$f] = (string)($s[$f] ?? '');
        $out[] = $o;
    }
    return $out;
}
/* Ein Angebot ging per E-Mail an den Kontakt (Angebotslink oder Einzelangebot, „Angebot senden“): er steht ab jetzt in der Stufe
   „Angebot“ – auch ohne Vermerk im Verlauf. false, wenn der Schlüssel kein Kontakt in Arbeit ist */
function akq_angebot_vermerken(string $id): bool
{
    if (($id[0] ?? '') !== 'i') return false;   // Kunde der Verwaltung: die Akquise gar nicht erst lesen
    return with_lock('crm-kunden', function () use ($id) {
        $doc = akq_doc(); $i = akq_find($doc, $id);
        if ($i === null || $doc['liste'][$i]['stand'] === 'pool') return false;
        if (empty($doc['liste'][$i]['angebot'])) { $doc['liste'][$i]['angebot'] = now(); akq_schreiben($doc); }
        return true;
    });
}
/* Was vorher in der Akquise war (kein Interesse, zurück im Pool) für die Oberfläche – Tag in Ortszeit */
function akq_hist($hist): array
{
    return array_map(fn($h) => ['am' => ortstag((string)($h['am'] ?? '')), 'wer' => (string)($h['wer'] ?? ''), 'was' => (string)($h['was'] ?? '')], is_array($hist) ? array_values($hist) : []);
}
/* Ein Kontakt für die Oberfläche – die Zeile eines Interessenten (crm_zeile, art „akquise“), damit das Kunden-Pop-up ihn zeigt.
   Stufe: neu gezogen → in Kontakt (eine Aktivität) → Angebot gesendet (Aktivität „Angebot“) */
function akq_eintrag(array $l, array $blaetter, array $verlauf): array
{
    $v = $verlauf[$l['id']] ?? null;
    return crm_zeile($l, 'akquise', true, $blaetter, $v['n'] ?? 0) + ['website' => (string)($l['website'] ?? ''), 'hinweis' => (string)($l['hinweis'] ?? ''),
        'akquise' => ['stand' => $l['stand'], 'stufe' => !empty($l['angebot']) || !empty($v['angebot']) ? 'angebot' : ($v ? 'kontakt' : 'neu'), 'bereich' => (string)($l['bereich'] ?? ''), 'quelle' => (string)($l['quelle'] ?? ''),
                      'von' => (string)($l['von'] ?? ''), 'vonName' => (string)($l['vonName'] ?? ''), 'gezogenAm' => ortstag((string)($l['gezogen'] ?? '')), 'grund' => (string)($l['grund'] ?? ''),
                      'hist' => akq_hist(array_slice(is_array($l['hist'] ?? null) ? $l['hist'] : [], -3)), 'standorte' => akq_standorte($l['standorte'] ?? null)]];
}
/* Mehrere Kontakte für die Oberfläche – Kundenblätter und Verlauf dafür einmal gelesen */
function akq_eintraege(array $zeilen, ?array $blaetter = null): array
{
    $blaetter ??= crm_kunden_doc()['eintraege']; $verlauf = akq_verlauf();
    return array_map(fn($l) => akq_eintrag($l, $blaetter, $verlauf), array_values($zeilen));
}
/* Ein gezogener Kontakt als Eintrag (nach dem Speichern an die Oberfläche zurück) – null, wenn er nicht (mehr) in Arbeit ist */
function akq_eintrag_von(string $id): ?array
{
    $l = akq_in_arbeit($id);
    return $l ? akq_eintraege([$l])[0] : null;
}

/* Reiter „Akquise“: die gezogenen Kontakte (eigene; mit crm.master alle), Größe des Pools und Übernahmen dieses Monats
   (die Herkunft steht im Kundenblatt des Interessenten, akq_uebernehmen) */
function akq_start(array $me): array
{
    $master = may($me, 'crm.master');
    $blaetter = crm_kunden_doc()['eintraege'];
    $liste = akq_doc()['liste'];
    $gezogen = array_filter($liste, fn($l) => $l['stand'] !== 'pool' && ($master || ($l['von'] ?? '') === $me['id']));
    $monat = date('Y-m'); $ueb = ['meine' => 0, 'alle' => 0];
    foreach ($blaetter as $e) {
        if (!str_starts_with((string)($e['akquise']['uebernommen'] ?? ''), $monat)) continue;
        $ueb['alle']++;
        if (($e['akquise']['vonId'] ?? '') === $me['id']) $ueb['meine']++;
    }
    return ['ok' => true, 'ich' => $me['id'], 'master' => $master, 'importieren' => $master && may($me, 'crm.bearbeiten'),
            'pool' => count(array_filter($liste, fn($l) => $l['stand'] === 'pool')), 'uebernommen' => $master ? $ueb : ['meine' => $ueb['meine']],
            'kontakte' => akq_eintraege($gezogen, $blaetter)];
}

/* Poolsuche nach der Suchregel der Plattform (such_passt) in Firma, Ort, PLZ, Ansprechpartner, Telefon, Hinweis – bei einem
   zusammengefassten Kontakt auch in seinen Standorten; dazu Bereich, PLZ-Anfang, Liste und „nur mit Telefon“. Mit „kunde“ (Pflege
   des Pools, nur crm.master – sonst 403): nur Kontakte, die schon Kunde oder Interessent sind (akq_kunden_index), je Zeile mit
   „kunde“ (Firma, Grund). Antwort: höchstens AKQ_POOL_ZEILEN Treffer, die Zahl aller Treffer, Treffer je
   Bereich (ohne den Bereichsfilter – für die Auswahl) und die Listen im Pool */
function akq_pool(array $q, array $me): array
{
    $suche = crm_text($q['q'] ?? '', 80, 'Suche');
    $bereich = crm_wahl($q['bereich'] ?? '', CRM_SEGMENTE, 'Bereich');
    $plz = is_string($q['plz'] ?? null) && preg_match('/^\d{1,5}$/', $q['plz']) ? $q['plz'] : '';
    $quelle = crm_text($q['quelle'] ?? '', 80, 'Liste');
    $tel = ($q['tel'] ?? false) === true;
    $treffer = []; $jeBereich = []; $quellen = []; $pool = 0;
    $ix = null;
    if (($q['kunde'] ?? false) === true) {   // nennt Kunden beim Namen: nur zur Pflege des Pools
        if (!may($me, 'crm.master')) fail('Den Pool pflegen darf nur, wer das Recht „CRM: Master-Cockpit“ hat.', 403);
        $ix = akq_kunden_index();
    }
    foreach (akq_doc()['liste'] as $l) {
        if ($l['stand'] !== 'pool') continue;
        $pool++;
        $qn = (string)($l['quelle'] ?? '');
        if ($qn !== '') $quellen[$qn] = ($quellen[$qn] ?? 0) + 1;
        if ($quelle !== '' && $qn !== $quelle) continue;
        $orte = akq_standorte($l['standorte'] ?? null);   // PLZ, Telefon und Suchtext gelten auch für die Standorte
        if ($plz !== '' && !array_filter([$l, ...$orte], fn($x) => str_starts_with((string)$x['plz'], $plz))) continue;
        if ($tel && !array_filter([$l, ...$orte], fn($x) => trim((string)$x['telefon']) !== '')) continue;
        $text = [$l['firma'], $l['ort'], $l['plz'], $l['ansprechpartner'], $l['telefon'], $l['hinweis'] ?? ''];
        foreach ($orte as $x) array_push($text, $x['firma'], $x['ort'], $x['plz'], $x['telefon']);
        if (!such_passt($suche, $text)) continue;
        $kunde = null;
        if ($ix) {   // erster Treffer am Kontakt oder an einem seiner Standorte
            foreach ([$l, ...$orte] as $x) if ($kunde = akq_treffer($x, $ix)) break;
            if (!$kunde) continue;
        }
        $b = (string)($l['bereich'] ?? 'Nicht zugeordnet');
        $jeBereich[$b] = ($jeBereich[$b] ?? 0) + 1;
        if ($bereich === '' || $b === $bereich) $treffer[] = $l + ['standorteZahl' => count($orte)] + ($kunde ? ['kunde' => $kunde] : []);
    }
    usort($treffer, fn($a, $b) => strnatcasecmp($a['firma'], $b['firma']) ?: strcmp($a['id'], $b['id']));
    ksort($quellen, SORT_NATURAL | SORT_FLAG_CASE);
    $zeilen = [];
    foreach (array_slice($treffer, 0, AKQ_POOL_ZEILEN) as $l) {
        $hist = akq_hist(array_slice(is_array($l['hist'] ?? null) ? $l['hist'] : [], -1));   // schon einmal in der Akquise gewesen
        $zeilen[] = ['id' => $l['id'], 'firma' => $l['firma'], 'plz' => $l['plz'], 'ort' => $l['ort'], 'telefon' => $l['telefon'], 'bereich' => (string)($l['bereich'] ?? ''),
                     'quelle' => (string)($l['quelle'] ?? ''), 'vorher' => $hist[0] ?? null, 'standorteZahl' => $l['standorteZahl']] + array_intersect_key($l, ['kunde' => 0]);
    }
    return ['ok' => true, 'pool' => $pool, 'treffer' => count($treffer), 'zeilen' => $zeilen, 'bereiche' => (object)$jeBereich, 'quellen' => (object)$quellen];
}

/* Gewählte Kontakte des Pools für Zusammenfassen und Löschen als Menge ihrer Schlüssel – 409, wenn einer nicht (mehr) im Pool
   ist (dann ändert sich nichts) */
function akq_im_pool(array $doc, $ids): array
{
    if (!is_array($ids) || !array_is_list($ids) || !$ids || count(array_filter($ids, 'is_string')) !== count($ids)) fail('Bitte mindestens einen Kontakt auswählen.', 422);
    if (count($ids) > AKQ_ZIEHEN_MAX) fail('Höchstens ' . AKQ_ZIEHEN_MAX . ' Kontakte auf einmal.', 422);
    $ids = array_flip($ids);
    $da = count(array_filter($doc['liste'], fn($l) => isset($ids[$l['id']]) && $l['stand'] === 'pool'));
    if ($da !== count($ids)) fail('Ein gewählter Kontakt ist nicht mehr im Pool – bitte die Liste neu laden.', 409);
    return $ids;
}
/* Kontakte des Pools zusammenfassen (crm.master, prüft die Aktion): $haupt bleibt als Kontakt, die übrigen aus $ids werden
   seine Standorte (mit ihren eigenen Standorten) und verschwinden aus dem Pool. Ein Kontakt, der schon in der Akquise war
   (hist), behält Kundenblatt und Verlauf unter seinem Schlüssel – er kann nur der Hauptkontakt sein. */
function akq_zusammenfassen($ids, $haupt, array $me): array
{
    $n = with_lock('crm-kunden', function () use ($ids, $haupt, $me) {
        $doc = akq_doc();
        $ids = akq_im_pool($doc, $ids);
        if (count($ids) < 2) fail('Bitte mindestens zwei Kontakte auswählen.', 422);
        if (!is_string($haupt) || !isset($ids[$haupt])) fail('Bitte den Hauptkontakt aus der Auswahl wählen.', 422);
        $h = akq_find($doc, $haupt);
        $orte = akq_standorte($doc['liste'][$h]['standorte'] ?? null);
        foreach ($doc['liste'] as $l) {
            if (!isset($ids[$l['id']]) || $l['id'] === $haupt) continue;
            if (!empty($l['hist'])) fail('„' . $l['firma'] . '“ war schon in der Akquise – seine Notizen bleiben nur, wenn er der Hauptkontakt ist.', 422);
            array_push($orte, $l, ...akq_standorte($l['standorte'] ?? null));
        }
        if (count($orte) > AKQ_STANDORTE_MAX) fail('Höchstens ' . AKQ_STANDORTE_MAX . ' Standorte an einem Kontakt.', 422);
        $doc['liste'][$h] = array_merge($doc['liste'][$h], ['standorte' => akq_standorte($orte), 'geaendert' => now(), 'geaendertVon' => $me['name']]);
        $doc['liste'] = array_values(array_filter($doc['liste'], fn($l) => !isset($ids[$l['id']]) || $l['id'] === $haupt));
        akq_schreiben($doc);
        return count($ids);
    });
    audit('crm', 'CRM: Akquise – ' . $n . ' Kontakte im Pool zu einem zusammengefasst (bleibt: ' . $haupt . ')');
    return ['ok' => true, 'zusammengefasst' => $n];
}
/* Kontakte aus dem Pool löschen (crm.master, prüft die Aktion) – mit Kundenblatt und Verlauf, falls sie schon in der Akquise
   waren; nicht umkehrbar (die Schlüssel stehen im Protokoll). Ein späterer Import derselben Liste legt sie wieder an.
   Kundenblatt und Verlauf zuerst, die Zeile zuletzt: nach einem Abbruch räumt ein zweiter Versuch den Rest auf. */
function akq_loeschen($ids): array
{
    $ids = with_lock('crm-kunden', function () use ($ids) {
        $doc = akq_doc();
        $ids = akq_im_pool($doc, $ids);
        $kb = crm_kunden_doc();
        if (array_intersect_key($kb['eintraege'], $ids)) { $kb['eintraege'] = array_diff_key($kb['eintraege'], $ids); crm_schreiben('crm-kunden', $kb); }
        $akt = crm_aktivitaeten_doc(); $bleibt = array_values(array_filter($akt['liste'], fn($a) => !isset($ids[$a['key'] ?? ''])));
        if (count($bleibt) !== count($akt['liste'])) { $akt['liste'] = $bleibt; crm_schreiben('crm-aktivitaeten', $akt); }
        $doc['liste'] = array_values(array_filter($doc['liste'], fn($l) => !isset($ids[$l['id']])));
        akq_schreiben($doc);
        return array_keys($ids);
    });
    $n = count($ids);
    audit('crm', 'CRM: Akquise – ' . $n . ($n === 1 ? ' Kontakt' : ' Kontakte') . ' aus dem Pool gelöscht (' . implode(', ', $ids) . ')');
    return ['ok' => true, 'geloescht' => $n];
}

/* Kontakte aus dem Pool ziehen: nur was noch im Pool ist – inzwischen von jemand anderem gezogene werden genannt, nicht
   gezogen. Was der Mitarbeiter selbst schon gezogen hat (zweiter Klick), zählt als gezogen. */
function akq_ziehen($ids, array $me): array
{
    if (!is_array($ids) || !array_is_list($ids) || !$ids) fail('Bitte mindestens einen Kontakt auswählen.', 422);
    if (count($ids) > AKQ_ZIEHEN_MAX) fail('Höchstens ' . AKQ_ZIEHEN_MAX . ' Kontakte auf einmal.', 422);
    $ids = array_flip(array_filter($ids, 'is_string'));
    [$meine, $weg, $neu] = with_lock('crm-kunden', function () use ($ids, $me) {
        $doc = akq_doc(); $meine = []; $weg = []; $neu = 0;
        foreach ($doc['liste'] as $i => $l) {
            if (!isset($ids[$l['id']])) continue;
            if ($l['stand'] === 'pool') { $l = $doc['liste'][$i] = array_merge($l, akq_gezogen_von($me)); $neu++; }
            if (($l['von'] ?? '') === $me['id']) $meine[] = $l; else $weg[] = $l['firma'];
        }
        if ($neu) akq_schreiben($doc);
        return [$meine, $weg, $neu];
    });
    if ($neu) audit('crm', 'CRM: Akquise – ' . $neu . ($neu === 1 ? ' Kontakt' : ' Kontakte') . ' aus dem Pool gezogen');
    return ['ok' => true, 'kontakte' => akq_eintraege($meine), 'vergeben' => $weg];
}

/* Kontakt anlegen (gehört gleich dem Anlegenden – oder mit „pool“ in den Pool) oder die Firmendaten eines gezogenen Kontakts
   ändern (wer ihn gezogen hat oder crm.master). Beim Anlegen: gibt es die Firma schon (akq_treffer gegen Kunden und Akquise), antwortet der Server 409
   mit code „doppelt“ – „trotzdem“ legt sie dennoch an.
   Mit „crm“ (Knopf „Interessent“ der Kundenliste, Inhaber 04.12.2026 – die Akquise sieht nur noch crm.master): der neue
   Kontakt kommt gleich als Interessent ins CRM, beim gewählten Vertreter (akq_ins_crm, ohne Wiedervorlage) – dafür genügt
   „CRM bearbeiten“; alles andere hier verlangt crm.master. */
function akq_speichern(array $b, array $me): array
{
    $id = is_string($b['id'] ?? null) ? $b['id'] : '';
    $insPool = $id === '' && ($b['pool'] ?? false) === true;
    $insCrm = $id === '' && !$insPool && ($b['crm'] ?? false) === true;
    if (!$insCrm) akq_master($me);
    $vt = $insCrm ? crm_wahl($b['vertreter'] ?? '', array_column(crm_vertreter(), 'nr'), 'Vertreter') : '';
    if ($insCrm) {
        $res = with_lock('crm-kunden', function () use ($b, $vt, $me) {
            $row = akq_pruefen($b, null);
            if (($b['trotzdem'] ?? false) !== true) akq_doppelt($row, akq_doc());
            $row = ['id' => crm_id('i')] + $row + ['quelle' => 'Von Hand angelegt', 'hist' => [], 'erstellt' => now(), 'erstelltVon' => $me['name']] + akq_gezogen_von($me);
            akq_ins_crm([$row], $me, $vt, false);
            return $row['id'];
        });
        audit('crm', 'CRM: Interessent angelegt');
        return ['ok' => true, 'kunde' => crm_eintrag($res)];
    }
    $res = with_lock('crm-kunden', function () use ($b, $id, $insPool, $me) {
        $doc = akq_doc();
        $i = $id === '' ? null : akq_find($doc, $id);
        if ($id !== '' && $i === null) fail('Kontakt nicht gefunden.', 404);
        if ($i === null && count($doc['liste']) >= AKQ_MAX) fail('Zu viele Kontakte in der Akquise (höchstens ' . AKQ_MAX . ').', 422);
        $alt = $i === null ? null : $doc['liste'][$i];
        if ($alt !== null) { if ($alt['stand'] === 'pool') fail('Kontakt nicht gefunden.', 404); akq_eigen($alt, $me); }
        if ($fremd = crm_fremd_geaendert($b, $alt, akq_felder() + ['bereich' => [0, 'Bereich']])) return ['id' => $id, 'konflikt' => 'Der Kontakt ' . $fremd];
        $row = akq_pruefen($b, $alt);
        if ($alt === null) {
            if (($b['trotzdem'] ?? false) !== true) akq_doppelt($row, $doc);
            $row = ['id' => crm_id('i')] + $row + ['quelle' => 'Von Hand angelegt', 'hist' => [], 'erstellt' => now(), 'erstelltVon' => $me['name']]
                 + ($insPool ? ['stand' => 'pool', 'von' => '', 'vonName' => '', 'gezogen' => '', 'grund' => ''] : akq_gezogen_von($me));
            $doc['liste'][] = $row + ['geaendert' => now(), 'geaendertVon' => $me['name']];
        } else {
            $doc['liste'][$i] = array_merge($alt, $row, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
        }
        akq_schreiben($doc);
        return ['id' => $alt['id'] ?? $row['id'], 'neu' => $alt === null];
    });
    if (isset($res['konflikt'])) respond(['ok' => false, 'code' => 'konflikt', 'error' => $res['konflikt'], 'kontakt' => akq_eintrag_von($id)], 409);
    audit('crm', $res['neu'] ? 'CRM: Akquise – Kontakt angelegt' : 'CRM: Akquise – Firmendaten geändert');
    return ['ok' => true, 'kontakt' => akq_eintrag_von($res['id']), 'pool' => $insPool];
}

/* Ergebnis eines gezogenen Kontakts: „kein“ Interesse (mit Grund), zurück in den „pool“, oder wieder „offen“ (aufnehmen).
   Kundenblatt und Verlauf bleiben am Kontakt – wer ihn später wieder zieht, sieht, was war (hist); nur der nächste Schritt
   mit seiner Wiedervorlage entfällt, damit ein abgelegter Kontakt niemanden mehr erinnert. */
function akq_stand_setzen(array $b, array $me): array
{
    $id = is_string($b['id'] ?? null) ? $b['id'] : '';
    $stand = crm_wahl($b['stand'] ?? '', array_keys(AKQ_STAND_TEXT), 'Stand', false);
    $grund = $stand === 'kein' ? crm_text($b['grund'] ?? '', 160, 'Grund') : '';
    $neu = with_lock('crm-kunden', function () use ($id, $stand, $grund, $me) {
        $doc = akq_doc(); $i = akq_find($doc, $id);
        if ($i === null || $doc['liste'][$i]['stand'] === 'pool') fail('Kontakt nicht gefunden.', 404);
        $l = $doc['liste'][$i];
        akq_eigen($l, $me);
        if ($l['stand'] === $stand) return false;
        // eine Übernahme, die nach dem ersten Schreiben abbrach: der Kontakt ist schon Interessent und geht nicht zurück in den Pool
        if (in_array($id, array_column(crm_interessenten_doc()['liste'], 'id'), true)) fail('Der Kontakt steht schon im CRM – bitte „Ins CRM übernehmen“ wiederholen.', 409);
        $vorGrund = (string)($l['grund'] ?? '');
        $was = ($stand === 'pool' && $l['stand'] === 'kein' ? 'kein Interesse' . ($vorGrund !== '' ? " ($vorGrund)" : '') . ', ' : '') . AKQ_STAND_TEXT[$stand] . ($grund !== '' ? ": $grund" : '');
        $kb = crm_kunden_doc();
        if ($stand !== 'offen' && (($kb['eintraege'][$id]['naechsterSchritt'] ?? '') !== '' || ($kb['eintraege'][$id]['wiedervorlage'] ?? '') !== '')) {
            $kb['eintraege'][$id] = array_merge($kb['eintraege'][$id], ['naechsterSchritt' => '', 'wiedervorlage' => '']);
            crm_schreiben('crm-kunden', $kb);
        }
        $l['hist'] = array_slice([...(is_array($l['hist'] ?? null) ? $l['hist'] : []), ['am' => now(), 'wer' => $me['name'], 'was' => $was]], -20);
        $doc['liste'][$i] = array_merge($l, ['stand' => $stand, 'grund' => $grund, 'geaendert' => now(), 'geaendertVon' => $me['name']],
                                        $stand === 'pool' ? ['von' => '', 'vonName' => '', 'vonVertreter' => '', 'gezogen' => ''] : []);
        akq_schreiben($doc);
        return true;
    });
    if ($neu) audit('crm', 'CRM: Akquise – Kontakt: ' . AKQ_STAND_TEXT[$stand]);   // ohne den Grund (Freitext)
    return ['ok' => true, 'kontakt' => akq_eintrag_von($id)];
}

/* Kontakte der Akquise ins CRM – nur in der Sperre „crm-kunden“; die Zeilen nimmt der Aufrufer danach aus crm-akquise. Jeder
   Kontakt wird Interessent mit demselben Schlüssel – Kundenblatt, Interessen, Ansprechpartner und Verlauf bleiben damit.
   Vertreter: $vertreter, bei null der des Mitarbeiters, der den Kontakt gezogen hat (vonVertreter). Was der Interessent nicht
   kennt (Website, Hinweis, Liste, wer wann gezogen hat, frühere Runden), steht danach als „akquise“ in seinem Kundenblatt: dort
   behält es auch die Vorversion (crm_kunde_save ändert nur mitgeschickte Felder, GR-006). Der Bereich wird die Kategorie, die
   Website das Feld „Website“ des Kundenblatts, wenn dort noch nichts steht.
   $zuweisung (Inhaber 04.12.2026: der Geschäftsführer gibt Kontakte an einen Verkäufer): dazu, wer wann an wen gegeben hat
   (akquise.zugewiesen), und – steht noch keine Wiedervorlage – Wiedervorlage heute mit dem Schritt „Erstkontakt (Akquise)“: so
   steht der Kontakt im Cockpit des Verkäufers unter „Heute dran“. Zwei Schreibvorgänge, jeder für sich wiederholbar: nach einem
   Abbruch holt ein zweiter Versuch nach, was fehlt, und legt nichts doppelt an. */
const AKQ_ERSTKONTAKT = 'Erstkontakt (Akquise)';
function akq_ins_crm(array $zeilen, array $me, ?string $vertreter, bool $zuweisung): void
{
    $nrs = array_column(crm_vertreter(), 'nr');
    $int = crm_interessenten_doc(); $da = array_flip(array_column($int['liste'], 'id')); $neu = 0;
    foreach ($zeilen as $l) {
        if (isset($da[$l['id']])) continue;
        if (count($int['liste']) >= CRM_MAX_INTERESSENTEN) fail('Zu viele Interessenten (höchstens ' . CRM_MAX_INTERESSENTEN . ').', 422);
        $row = ['id' => $l['id']];
        foreach (CRM_INTERESSENT_FELDER as $f => $_) $row[$f] = (string)($l[$f] ?? '');
        $vt = $vertreter ?? (string)($l['vonVertreter'] ?? '');
        $row['vertreter'] = in_array($vt, $nrs, true) ? $vt : '';
        $int['liste'][] = $row + ['aktiv' => true, 'erstellt' => $l['erstellt'] ?? now(), 'erstelltVon' => $l['erstelltVon'] ?? $me['name'], 'geaendert' => now(), 'geaendertVon' => $me['name']];
        $neu++;
    }
    if ($neu) crm_schreiben('crm-interessenten', $int);
    $kb = crm_kunden_doc(); $schreiben = false;
    foreach ($zeilen as $l) {
        $id = $l['id']; $blatt = $kb['eintraege'][$id] ?? [];
        if (is_array($blatt['akquise'] ?? null)) continue;   // schon übernommen (zweiter Versuch)
        $akq = ['quelle' => (string)($l['quelle'] ?? ''), 'gezogen' => (string)($l['gezogen'] ?? ''), 'von' => (string)($l['vonName'] ?? ''), 'vonId' => (string)($l['von'] ?? ''),
                'uebernommen' => date('Y-m-d'), 'website' => (string)($l['website'] ?? ''), 'hinweis' => (string)($l['hinweis'] ?? ''), 'hist' => is_array($l['hist'] ?? null) ? $l['hist'] : [],
                'standorte' => akq_standorte($l['standorte'] ?? null)];
        $extra = [];
        if (empty($blatt['segment']) && ($l['bereich'] ?? '') !== '') $extra['segment'] = $l['bereich'];
        if (empty($blatt['website']) && ($l['website'] ?? '') !== '') $extra['website'] = (string)$l['website'];
        if ($zuweisung) {
            $akq['zugewiesen'] = ['an' => (string)$vertreter, 'von' => $me['name'], 'vonId' => $me['id'], 'am' => now()];
            if (($blatt['wiedervorlage'] ?? '') === '') $extra += ['wiedervorlage' => date('Y-m-d'), 'naechsterSchritt' => ($blatt['naechsterSchritt'] ?? '') !== '' ? $blatt['naechsterSchritt'] : AKQ_ERSTKONTAKT];
        }
        $kb['eintraege'][$id] = array_merge($blatt, $extra, ['akquise' => $akq, 'geaendert' => now(), 'geaendertVon' => $me['name']]);
        $schreiben = true;
    }
    if ($schreiben) crm_schreiben('crm-kunden', $kb);
}
/* Ins CRM übernehmen: der gezogene Kontakt wird Interessent des Vertreters, der ihn gezogen hat (akq_ins_crm) */
function akq_uebernehmen($id, array $me): string
{
    $id = is_string($id) ? $id : '';
    with_lock('crm-kunden', function () use ($id, $me) {
        $doc = akq_doc(); $i = akq_find($doc, $id);
        if ($i === null || $doc['liste'][$i]['stand'] !== 'offen') fail('Kontakt nicht gefunden.', 404);
        akq_eigen($doc['liste'][$i], $me);
        akq_ins_crm([$doc['liste'][$i]], $me, null, false);
        array_splice($doc['liste'], $i, 1);
        akq_schreiben($doc);
    });
    audit('crm', 'CRM: Akquise – Kontakt ins CRM übernommen (Interessent)');
    return $id;
}
/* An einen Verkäufer geben (Inhaber 04.12.2026; Recht crm.master, prüft die Aktion): gewählte Kontakte aus dem Pool oder der
   Akquise (gezogen, auch „kein Interesse“) werden sofort Interessenten des gewählten Vertreters mit Wiedervorlage heute
   (akq_ins_crm) – der Verkäufer sieht sie im Cockpit unter „Heute dran“ mit dem Kennzeichen „Akquise“. 409, wenn einer nicht
   mehr in der Akquise ist (dann ändert sich nichts). Antwort: die neuen Einträge der Kundenliste. */
function akq_zuweisen($ids, $vertreter, array $me): array
{
    if (!is_array($ids) || !array_is_list($ids) || !$ids || count(array_filter($ids, 'is_string')) !== count($ids)) fail('Bitte mindestens einen Kontakt auswählen.', 422);
    if (count($ids) > AKQ_ZIEHEN_MAX) fail('Höchstens ' . AKQ_ZIEHEN_MAX . ' Kontakte auf einmal.', 422);
    $vt = is_string($vertreter) ? trim($vertreter) : '';
    if (!in_array($vt, array_column(crm_vertreter(), 'nr'), true)) fail('Bitte den Verkäufer wählen, der die Kontakte bekommt.', 422);
    $ids = array_flip($ids);
    $keys = with_lock('crm-kunden', function () use ($ids, $vt, $me) {
        $doc = akq_doc();
        $zeilen = array_values(array_filter($doc['liste'], fn($l) => isset($ids[$l['id']])));
        if (count($zeilen) !== count($ids)) fail('Ein gewählter Kontakt ist nicht mehr in der Akquise – bitte die Liste neu laden.', 409);
        akq_ins_crm($zeilen, $me, $vt, true);
        $doc['liste'] = array_values(array_filter($doc['liste'], fn($l) => !isset($ids[$l['id']])));
        akq_schreiben($doc);
        return array_flip(array_column($zeilen, 'id'));
    });
    $n = count($keys);
    audit('crm', 'CRM: Akquise – ' . $n . ($n === 1 ? ' Kontakt' : ' Kontakte') . ' an Vertreter ' . $vt . ' gegeben (Interessent)');
    return ['ok' => true, 'kunden' => array_values(array_filter(crm_liste(), fn($e) => isset($keys[$e['key']])))];
}

/* ---------- Import einer Liste (Excel, erstes Tabellenblatt als Raster vom Browser) ----------
   Die Kopfzeile bestimmt die Spalten (Firma ist Pflicht): je Feld die erste Spalte, deren Überschrift passt; „Name“ oder
   „Kunde“ gilt nur als Firma, wenn es keine Spalte „Firma“ gibt. Übersprungen wird, was schon da ist: doppelt in der Datei,
   schon in der Akquise, schon Kunde oder Interessent, doppelt in der Datei (akq_treffer – die Vorschau nennt, wem die Zeile gleicht
   und woran erkannt). Vorschau und Übernahme rechnen gleich. */
const AKQ_SPALTEN = ['firma' => '/^(firma|firmenname|unternehmen|betrieb)/u', 'ansprechpartner' => '/^(ansprechpartner|kontakt|inhaber)/u',
    'strasse' => '/^(stra(ß|ss)e|str\.?$|adresse|anschrift)/u', 'plz' => '/^(plz|postleitzahl)$/u', 'ort' => '/^(ort|stadt)$/u', 'land' => '/^land$/u',
    'telefon' => '/^(telefon|tel\.?$|phone)/u', 'email' => '/^(e-?mail|mail)/u', 'website' => '/^(website|webseite|web$|homepage|internet|url)/u',
    'hinweis' => '/^(hinweis|notiz|bemerkung|info)/u', 'bereich' => '/^(bereich|kategorie|branche|segment)/u'];
const AKQ_SPALTEN_ERSATZ = ['firma' => '/^(name|kunde)$/u'];
/* Zelle als Text: gesäubert wie jede Eingabe des CRM (crm_text), Zeilenumbrüche und mehrfache Leerzeichen zu einem Leerzeichen */
function akq_zelle($v): string
{
    return is_scalar($v) ? trim(preg_replace('/\s+/u', ' ', crm_text(mb_substr((string)$v, 0, 400), 400, 'Zelle')) ?? '') : '';
}
/* Kopfzeile → Feld => Spaltennummer */
function akq_spalten(array $kopf): array
{
    $spalten = [];
    foreach ([AKQ_SPALTEN, AKQ_SPALTEN_ERSATZ] as $muster) {
        foreach ($kopf as $i => $zelle) {
            $k = mb_strtolower(akq_zelle($zelle));
            $k = preg_replace('/^(ansprechpartner|kontakt|inhaber)[\s:-]*(?=e-?mail|mail|tel|phone)/u', '', $k) ?? $k;   // „Kontakt-E-Mail“ ist die E-Mail, nicht der Name
            if ($k === '' || in_array($i, $spalten, true)) continue;
            foreach ($muster as $f => $m) if (!isset($spalten[$f]) && preg_match($m, $k)) { $spalten[$f] = $i; break; }
        }
    }
    return $spalten;
}
const AKQ_BEREICH_WORTE = ['Fleischerei' => 'fleischer|metzger|schlachter', 'Einzelhandel' => 'einzelhandel|supermarkt|lebensmittelhandel', 'Cash & Carry' => '\\bcash\\b|c ?[&+] ?c|abholmarkt',
    'Catering' => 'catering|kantine|gemeinschaftsverpflegung|grosskueche', 'Gastronomie' => 'gastro|restaurant|hotel|imbiss', 'Großhandel' => 'grosshandel|grosshaendler',
    'Industrie' => 'industrie|herstell|verarbeit', 'Sonstige' => 'sonstig'];
/* Bereich einer Zeile: der genaue Name, sonst der Bereich, dessen übliches Wort (AKQ_BEREICH_WORTE) in der Angabe zuerst vorkommt
   („Eventcatering; Gastronomie“ → Catering, „Metzgerei“ → Fleischerei); Großhandel geht vor („Gastro-Großhandel“) – '' wenn nichts passt */
function akq_bereich(string $angabe): string
{
    $klein = adressen_klein($angabe);
    $bereich = ''; $vorn = PHP_INT_MAX;
    foreach (CRM_SEGMENTE as $s) {
        if (adressen_klein($s) === $klein) return $s;
        if (!isset(AKQ_BEREICH_WORTE[$s]) || !preg_match('/' . AKQ_BEREICH_WORTE[$s] . '/', $klein, $m, PREG_OFFSET_CAPTURE)) continue;
        $pos = $s === 'Großhandel' ? -1 : $m[0][1];
        if ($pos < $vorn) [$bereich, $vorn] = [$s, $pos];
    }
    return $bereich;
}
/* Raster → Zeilen der Datei, noch ohne Abgleich: [Zeilennummer der Datei, Firmendaten, Bereich]; Leerzeilen entfallen.
   Excel liest Postleitzahlen als Zahl („1067“ ist in Deutschland 01067); eine ungültige E-Mail-Adresse wird geleert. */
function akq_import_zeilen(array $grid, array $spalten, string $standard): array
{
    $zeilen = [];
    foreach (array_slice($grid, 1) as $n => $z) {
        if (!is_array($z)) continue;
        $row = [];
        foreach (akq_felder() as $f => [$max]) $row[$f] = mb_substr(isset($spalten[$f]) ? akq_zelle($z[$spalten[$f]] ?? '') : '', 0, $max);
        if (implode('', $row) === '') continue;
        $row['plz'] = preg_replace(AKQ_PLZ_LAND, '', $row['plz']) ?? $row['plz'];
        if (preg_match('/^\d{4}$/', $row['plz']) && crm_land_de($row['land'])) $row['plz'] = '0' . $row['plz'];
        if ($row['email'] !== '' && filter_var($row['email'], FILTER_VALIDATE_EMAIL) === false) $row['email'] = '';
        $zeilen[] = [$n + 2, $row, (isset($spalten['bereich']) ? akq_bereich(akq_zelle($z[$spalten['bereich']] ?? '')) : '') ?: $standard];
    }
    return $zeilen;
}
function akq_import(array $b, array $me, bool $uebernehmen): array
{
    $grid = $b['grid'] ?? null;
    if (!is_array($grid) || !array_is_list($grid) || count($grid) < 2) fail('Die Datei enthält keine Zeilen unter der Kopfzeile.', 422);
    if (count($grid) > AKQ_IMPORT_MAX + 1) fail('Höchstens ' . AKQ_IMPORT_MAX . ' Zeilen je Import – bitte die Liste teilen.', 422);
    $quelle = crm_text($b['quelle'] ?? '', 80, 'Name der Liste');
    if ($quelle === '') fail('Bitte einen Namen für die Liste angeben (z. B. „Gastro Nord 12/2026“).', 422);
    $standard = crm_wahl($b['bereich'] ?? '', CRM_SEGMENTE, 'Bereich') ?: 'Nicht zugeordnet';
    $spalten = akq_spalten(is_array($grid[0]) ? $grid[0] : []);
    if (!isset($spalten['firma'])) fail('In der ersten Zeile fehlt die Spalte „Firma“. Erkannt werden: Firma, Straße, PLZ, Ort, Land, Telefon, E-Mail, Ansprechpartner, Bereich, Website, Hinweis.', 422);
    $zeilen = akq_import_zeilen($grid, $spalten, $standard);

    return with_lock('crm-kunden', function () use ($zeilen, $spalten, $quelle, $uebernehmen, $me) {
        $doc = akq_doc();
        $index = ['kunde' => akq_kunden_index(), 'vorhanden' => akq_akquise_index($doc), 'doppelt' => akq_index(true)];   // in dieser Reihenfolge geprüft
        $zahlen = ['neu' => 0, 'doppelt' => 0, 'vorhanden' => 0, 'kunde' => 0, 'fehler' => 0];
        $vorschau = []; $neu = [];
        foreach ($zeilen as [$nr, $row, $bereich]) {
            $art = 'fehler'; $gleich = null;
            if (mb_strlen($row['firma']) >= 2 && akq_name($row['firma']) !== '') {   // „GmbH“ allein ist keine Firma
                $art = 'neu';
                foreach ($index as $a => $ix) if ($gleich = akq_treffer($row, $ix)) { $art = $a; break; }
                // auch übersprungene Zeilen: steht derselbe Kunde zweimal in der Liste und wurde nur einmal erkannt, bleibt er trotzdem draußen
                akq_index_rein($index['doppelt'], $row, 'Zeile ' . $nr . ': ' . $row['firma']);
            }
            $zahlen[$art]++;
            // gezeigt werden alle übersprungenen Zeilen (bis AKQ_VORSCHAU_WEG) und die ersten neuen
            if ($art === 'neu' ? $zahlen['neu'] <= AKQ_VORSCHAU : array_sum($zahlen) - $zahlen['neu'] <= AKQ_VORSCHAU_WEG)
                $vorschau[] = ['zeile' => $nr, 'art' => $art, 'firma' => $row['firma'], 'ort' => trim($row['plz'] . ' ' . $row['ort'])] + ($gleich ? ['gleich' => $gleich] : []);
            if ($art === 'neu') $neu[] = ['id' => crm_id('i')] + $row + ['bereich' => $bereich, 'quelle' => $quelle, 'stand' => 'pool', 'von' => '', 'vonName' => '', 'gezogen' => '', 'grund' => '', 'hist' => [],
                                          'erstellt' => now(), 'erstelltVon' => $me['name'], 'geaendert' => now(), 'geaendertVon' => $me['name']];
        }
        if (count($doc['liste']) + count($neu) > AKQ_MAX) fail('Damit wären es mehr als ' . AKQ_MAX . ' Kontakte in der Akquise.', 422);
        if ($uebernehmen && $neu) {
            $doc['liste'] = array_merge($doc['liste'], $neu);
            akq_schreiben($doc);
            audit('crm', 'CRM: Akquise – Liste „' . $quelle . '“ importiert (' . plural_de(count($neu), 'neuer Kontakt', 'neue Kontakte') . ')');
        }
        return ['ok' => true, 'uebernommen' => $uebernehmen && (bool)$neu, 'zahlen' => $zahlen, 'zeilen' => $vorschau,
                'spalten' => array_map(fn($f) => akq_felder()[$f][1] ?? 'Bereich', array_keys($spalten))];   // erkannte Spalten mit ihrem Namen
    });
}
