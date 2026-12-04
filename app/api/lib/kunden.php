<?php
declare(strict_types=1);
/* Kundenstammdaten und Kunden-Sitzung */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* ---------------- Kunden ----------------
   Kunden melden sich auf der Angebotsseite an (eigene Anmeldung, getrennt vom Eingabebereich) und sehen nur
   die Angebote, für die sie freigeschaltet sind. Kunden erhalten nie Zugriff auf Aktionen des Eingabebereichs:
   dort zählt nur die Mitarbeiter-Anmeldung ($_SESSION['uid']), Kunden haben $_SESSION['kid']. */
/* ---------------- Teilung des Kundendokuments (ADR-007 Stufe 2b, ab Trennstufe 2) ----------------
   kunden (gemeinsamer Ordner): je Kunde nur die Portalfelder (KUNDEN_FELDER_KUNDENSEITE, regeln/datenverantwortung.toml) – mehr
   braucht die Kundenseite nicht; kundenstamm (intern): alle übrigen Felder je Kennung (Anschrift, E-Mail, Telefon, Notiz,
   Vertreter, Daten der Warenwirtschaft …). customers_load() führt beide zusammen, soweit dieser Server sie sieht (Kundenseite:
   nur Portalfelder); customers_save() schreibt geteilt. Bis Trennstufe 2 steht alles wie bisher in kunden. Die Teilung beim
   Umstellen macht deploy/daten_trennen.py (kunden_teilen, gleiche Regeln). */
function kunden_geteilt(): bool { return store_stufe() >= 2; }
/* Gekürzte Adresse für die Kundenseite (Abmeldeseite, Quittung): erstes Zeichen, Punkte, Domain – wie email_maske() in Python */
function kunden_email_maske(string $e): string
{
    $e = trim($e);
    $at = strpos($e, '@');
    return $at === false || $at === 0 ? '' : mb_substr($e, 0, 1) . '•••' . substr($e, $at);
}
/* Adresse zur Anzeige auf der Kundenseite: gekürzt (die volle Adresse kennt ab Trennstufe 2 nur die Mitarbeiterseite) */
function kunden_email_anzeige(array $c): string
{
    return isset($c['email']) ? kunden_email_maske((string)$c['email']) : (string)($c['emailMaske'] ?? '');
}
function customers_load(): array
{
    $d = store_read('kunden');
    $d = is_array($d) && isset($d['customers']) ? $d : ['rev' => 0, 'customers' => [], 'updatedAt' => null];
    if (!kunden_geteilt()) return $d;
    $st = store_sichtbar('kundenstamm') ? store_read('kundenstamm') : null;   // Kundenseite: nur die Portalfelder
    $m = is_array($st['customers'] ?? null) ? $st['customers'] : [];
    foreach ($d['customers'] as $i => $c) {
        if (is_array($c) && is_array($m[$c['id'] ?? ''] ?? null)) $d['customers'][$i] = $c + $m[$c['id']];   // Portalfelder aus kunden
    }
    return $d;
}
/* Kundendokument speichern (innerhalb von with_lock('kunden')). Ab Trennstufe 2 geteilt: die Kundenseite (ohne internen Ordner)
   schreibt nur die Portalfelder – die übrigen Felder kennt sie nicht und lässt kundenstamm unberührt. */
function customers_save(array $d): void
{
    if (!kunden_geteilt()) { store_write('kunden', $d); return; }
    $felder = array_flip(KUNDEN_FELDER_KUNDENSEITE);
    $portal = []; $stamm = [];
    foreach ($d['customers'] as $c) {
        $p = array_intersect_key($c, $felder);
        $rest = array_diff_key($c, $felder);
        if (array_key_exists('email', $c)) $p['emailMaske'] = kunden_email_maske((string)$c['email']);
        unset($rest['id']);
        $portal[] = $p; $stamm[$c['id']] = $rest;
    }
    if (store_innen()) with_lock('kundenstamm', function () use ($stamm) { store_write('kundenstamm', ['customers' => (object)$stamm, 'updatedAt' => now()]); });
    store_write('kunden', ['customers' => $portal] + $d);
}
/* Freigeschaltete Angebote: direkt beim Kunden eingetragen (angebote) oder über seine Kundengruppe (Stammdaten → Angebote).
   Sonderangebote (Modul Angebot, module/angebot/sonderangebote.php) gelten nur über die Kundengruppe und nur während ihrer
   Gültigkeit – eine direkte Freischaltung (älterer Client) wirkt für sie nie. */
function customer_offers_direct(array $c): array
{
    $known = array_diff(array_merge([OFFER_STD], offer_ids()), sonder_ids());
    return array_values(array_filter($c['angebote'] ?? [], function ($o) use ($known) { return in_array($o, $known, true); }));
}
/* Über die Kundengruppe: das Angebot, dem die Gruppe zugeordnet ist (Stammdaten → Angebote). Hat die Gruppe kein
   Angebot, gilt automatisch das Wochenangebot – aber nur, solange beim Kunden kein Angebot direkt freigeschaltet ist
   (Inhaber 04.12.2026: wer ein anderes Angebot anhakt und das Wochenangebot nicht, will es nicht; mit Haken sieht er beide).
   Kunden ohne Gruppe sehen nur ihre direkten Freischaltungen. Sonderangebote ändern daran nichts. */
function customer_offers_gruppe(array $c): array
{
    $g = (string)($c['gruppe'] ?? '');
    if ($g === '') return [];
    $out = [];
    foreach (offers_load()['offers'] as $o) if (!sonder_ist($o) && in_array($g, $o['gruppen'] ?? [], true)) $out[] = $o['id'];
    return $out ?: (customer_offers_direct($c) ? [] : [OFFER_STD]);
}
/* Wirksame Angebote: direkt + Kundengruppe + heute gültige, veröffentlichte Sonderangebote der Kundengruppe (sonder_fuer_kunde,
   Schnittstelle des Moduls Angebot – erweitert 13.11.2026). Reihenfolge wie in der Angebotsverwaltung. */
function customer_offers(array $c): array
{
    $all = array_unique(array_merge(customer_offers_direct($c), customer_offers_gruppe($c), sonder_fuer_kunde($c)));
    $order = array_merge([OFFER_STD], offer_ids());   // Reihenfolge wie in der Angebotsverwaltung
    return array_values(array_filter($order, function ($o) use ($all) { return in_array($o, $all, true); }));
}
/* Kunde für den Eingabebereich (ohne Passwort-Hash und Geräteschlüssel). $wawi: mit den Daten der Warenwirtschaft
   (Umsätze, Rohgewinne, Kreditlimit … – nur für Nutzer mit „Kunden bearbeiten“, Aktion kunden). */
function customer_public(array $c, bool $wawi = false): array
{
    $out = $c;
    if (!$wawi) unset($out['wawi']);
    $l = $c['login'] ?? null;
    $out['angebote'] = customer_offers($c);                 // wirksam (direkt + über Kundengruppe)
    $out['angeboteDirekt'] = customer_offers_direct($c);
    $out['angeboteGruppe'] = customer_offers_gruppe($c);
    $out['login'] = $l ? ['username' => $l['username'], 'active' => !empty($l['active']), 'mustChange' => !empty($l['mustChange']),
                          'lastLogin' => $l['lastLogin'] ?? null, 'pwSet' => $l['pwSet'] ?? null,
                          'lockedUntil' => (int)($l['lockedUntil'] ?? 0) > time() ? (int)$l['lockedUntil'] : 0,
                          'hasPassword' => !empty($l['hash']),
                          'geraete' => function_exists('geraete_public') ? geraete_public($l) : [],
                          'link' => !empty($l['token']) && (int)$l['token']['exp'] > time() ? ['p' => $l['token']['p'], 'exp' => (int)$l['token']['exp']] : null] : null;
    $out['mailAngebot'] = !array_key_exists('mailAngebot', $c) || !empty($c['mailAngebot']);
    return $out;
}
/* Schnappschuss des Kunden für einen Bestellwunsch (GR-106). Ab Trennstufe 2 kennt die Kundenseite Anschrift, E-Mail und Telefon
   nicht – der Postausgang ergänzt sie aus den internen Stammdaten (order_kunde_ergaenzen), bevor E-Mails entstehen. */
const KUNDE_SCHNAPPSCHUSS = ['firma', 'nr', 'ansprechpartner', 'strasse', 'plz', 'ort', 'email', 'telefon'];
function kunde_schnappschuss(array $c): array
{
    $s = array_intersect_key($c, array_flip(KUNDE_SCHNAPPSCHUSS));
    $s['username'] = (string)($c['login']['username'] ?? '');
    if (!isset($c['email']) && ($c['emailMaske'] ?? '') !== '') $s['emailMaske'] = (string)$c['emailMaske'];
    return $s;
}
function kunde_clear(): void { foreach (['kid', 'ksv', 'kseen', 'kcsrf', 'ksid'] as $k) unset($_SESSION[$k]); }
function ksess_prune(array $list): array
{
    $max = (int)sec()['idleMinutes'] * 60;
    foreach ($list as $k => $v) if ((int)($v['seen'] ?? 0) < time() - $max) unset($list[$k]);
    return $list;
}
function ksess_remove(callable $match): int
{
    return with_lock('kundensitzungen', function () use ($match) {
        $list = store_read('kundensitzungen') ?? [];
        $n = 0;
        foreach ($list as $k => $v) if ($match($k, $v)) { unset($list[$k]); $n++; }
        if ($n) store_write('kundensitzungen', $list);
        return $n;
    });
}
/* Angemeldeter Kunde – Stammdaten, Freigabe und Zugang werden bei jeder Anfrage frisch gelesen */
$KUNDE = null;
function current_customer(): ?array
{
    global $KUNDE;
    if ($KUNDE !== null) return $KUNDE ?: null;
    $KUNDE = false;
    if (!sitzung_vorhanden()) return null;   // ohne vorgelegte Kennung keine Sitzung beginnen (lib/sitzung.php)
    start_session();
    if (empty($_SESSION['kid'])) return null;
    if (time() - (int)($_SESSION['kseen'] ?? 0) > (int)sec()['idleMinutes'] * 60) { kunde_clear(); return null; }
    $c = null;
    foreach (customers_load()['customers'] as $x) if ($x['id'] === $_SESSION['kid']) { $c = $x; break; }
    $l = $c['login'] ?? null;
    if (!$c || empty($c['active']) || !$l || empty($l['active']) || (int)($l['sv'] ?? 0) !== (int)($_SESSION['ksv'] ?? -1)) { kunde_clear(); return null; }
    $sid = (string)($_SESSION['ksid'] ?? '');
    $reg = store_read('kundensitzungen') ?? [];
    if ($sid === '' || !isset($reg[$sid]) || $reg[$sid]['kid'] !== $c['id']) { kunde_clear(); return null; }
    if ((int)$reg[$sid]['seen'] < time() - 60) {
        with_lock('kundensitzungen', function () use ($sid) {
            $r = store_read('kundensitzungen') ?? [];
            if (isset($r[$sid])) { $r[$sid]['seen'] = time(); $r[$sid]['ip'] = client_ip(); store_write('kundensitzungen', ksess_prune($r)); }
        });
    }
    $_SESSION['kseen'] = time();
    return $KUNDE = $c;
}
function require_customer_csrf(): void
{
    $tok = $_SERVER['HTTP_X_CSRF_TOKEN'] ?? '';
    if (!is_string($tok) || !hash_equals((string)($_SESSION['kcsrf'] ?? ''), $tok)) fail('Sicherheitsprüfung fehlgeschlagen – bitte Seite neu laden.', 403);
}
function kunde_payload(array $c): array
{
    $names = [];
    foreach (customer_offers($c) as $id) {
        $d = offer_def($id);
        if (!$d) continue;
        $z = sonder_ist($d) ? sonder_zeitraum($d) : null;   // Sonderangebot: Kennzeichen und letzter Tag (Kundenseite, App)
        $names[] = ['id' => $id, 'name' => $d['name']] + ($z ? ['sonder' => true, 'gueltigBis' => $z['bis']] : []);
    }
    foreach (einzel_fuer_kunde($c) as $e) $names[] = ['id' => 'e-' . $e['id'], 'name' => einzel_titel($e), 'einzel' => true, 'gueltigBis' => $e['gueltigBis'] ?? null];
    return ['firma' => $c['firma'], 'ansprechpartner' => $c['ansprechpartner'] ?? '', 'username' => $c['login']['username'],
            'mustChange' => !empty($c['login']['mustChange']), 'mustChangeGrund' => !empty($c['login']['mustChange']) ? (string)($c['login']['mustChangeGrund'] ?? '') : '', 'angebote' => $names];
}
/* Kundengruppen der REWE-Märkte (Inhaber 02.12.2026): betreut das Modul REWE, nicht das CRM – eine Liste für alle Module */
const KUNDENGRUPPEN_REWE = ['80', '90', '91', '96', '97', '98', '99', '100', '101', '186'];
const CUSTOMER_FIELDS = ['nr' => 30, 'gruppe' => 10, 'vertreter' => 10, 'vertreter2' => 10, 'versandart' => 10, 'firma' => 120, 'ansprechpartner' => 120, 'strasse' => 120, 'plz' => 10, 'ort' => 80, 'land' => 60, 'email' => 160, 'telefon' => 40, 'notiz' => 500];
const CUSTOMER_LABELS = ['mailAngebot' => 'Wochenangebot per E-Mail', 'nr' => 'Kundennummer', 'gruppe' => 'Kundengruppe', 'vertreter' => 'Vertreter', 'vertreter2' => 'Vertreter 2', 'versandart' => 'Versandart', 'firma' => 'Firma', 'ansprechpartner' => 'Ansprechpartner', 'strasse' => 'Straße', 'plz' => 'PLZ', 'ort' => 'Ort',
                         'land' => 'Land', 'email' => 'E-Mail', 'telefon' => 'Telefon', 'notiz' => 'Notiz', 'angebote' => 'Angebote', 'active' => 'Kunde aktiv'];

/* Vertreter 2 eines Kunden setzen – Schnittstelle der Verwaltung für die Kundenliste des CRM (Inhaber 01.12.2026). Das Recht
   „kunden.bearbeiten“ prüft der Aufrufer. Markiert den Wert als „von Hand“ (vertreter2VonHand): der WinAB-Import
   (module/verwaltung/import.php) überschreibt ihn dann nicht mehr – wie bei kunde_save. Leer = kein Vertreter 2.
   Gibt den gespeicherten Kunden zurück; ohne Änderung wird nichts geschrieben. */
function kunde_vertreter2_setzen(string $id, string $nr): array
{
    $nr = trim($nr);
    if ($nr !== '' && !in_array($nr, array_column(vertreter_load()['groups'], 'nr'), true))
        throw new InvalidArgumentException('Diesen Vertreter gibt es nicht. Vertreter werden in der Verwaltung unter Stammdaten → Vertreter gepflegt.');
    [$c, $alt] = with_lock('kunden', function () use ($id, $nr) {
        $d = customers_load();
        foreach ($d['customers'] as $i => $c) {
            if (($c['id'] ?? '') !== $id) continue;
            $alt = (string)($c['vertreter2'] ?? '');
            if ($alt === $nr) return [$c, $alt];
            $c['vertreter2'] = $nr; $c['vertreter2VonHand'] = now(); $c['changed'] = now();
            $d['customers'][$i] = $c;
            $d['rev'] = (int)$d['rev'] + 1;
            $d['updatedAt'] = now();
            customers_save($d);
            return [$c, $alt];
        }
        fail('Kunde nicht gefunden.', 404);
    });
    if ($alt !== $nr) audit('customers', "Kunde „{$c['firma']}“ bearbeitet (CRM)", [['k' => "c{$id}|vertreter2", 'code' => (string)($c['nr'] ?? ''),
        'name' => (string)$c['firma'], 'f' => CUSTOMER_LABELS['vertreter2'], 'from' => $alt, 'to' => $nr]]);
    return $c;
}

/* Vertreter der REWE-Märkte (Inhaber 02.12.2026: „Vertreter folgt der Zuordnung im REWE-Tool“) – Schnittstelle der Verwaltung für
   das Modul REWE. $soll: Kd.-Nr. (code_key) → Vertreternummer des Zuständigen. Nur Kunden der REWE-Gruppen (KUNDENGRUPPEN_REWE) und
   nur bekannte Vertreter; „vertreterRewe“ schützt den Wert vor dem WinAB-Import, ohne Soll entfällt es. Liefert die Zahl neuer Vertreter. */
function kunden_vertreter_rewe_abgleichen(array $soll): int
{
    $bekannt = array_flip(array_map('strval', array_column(vertreter_load()['groups'], 'nr')));
    $rewe = array_flip(array_map('code_key', KUNDENGRUPPEN_REWE));
    $neu = function (array $c) use ($soll, $bekannt, $rewe): array {
        $nr = trim((string)($c['nr'] ?? ''));
        $vt = $nr !== '' && isset($rewe[code_key(trim((string)($c['gruppe'] ?? '')))]) ? (string)($soll[code_key($nr)] ?? '') : '';
        if ($vt !== '' && isset($bekannt[$vt])) { $c['vertreter'] = $vt; $c['vertreterRewe'] ??= now(); }
        else unset($c['vertreterRewe']);
        return $c;
    };
    // erst ohne Sperre vergleichen: das REWE-Tool prüft bei jedem Start und soll nicht auf einen laufenden Import warten
    $offen = false;
    foreach (customers_load()['customers'] as $c) if ($neu($c) !== $c) { $offen = true; break; }
    if (!$offen) return 0;
    $aend = with_lock('kunden', function () use ($neu) {
        $d = customers_load(); $aend = []; $schreiben = false;
        foreach ($d['customers'] as $i => $c) {
            $x = $neu($c);
            if ($x === $c) continue;
            $alt = (string)($c['vertreter'] ?? '');
            if ($alt !== (string)($x['vertreter'] ?? '')) { $x['changed'] = now(); $aend[] = [$x, $alt]; }
            $d['customers'][$i] = $x; $schreiben = true;
        }
        if ($schreiben) { $d['rev'] = (int)$d['rev'] + 1; $d['updatedAt'] = now(); customers_save($d); }
        return $aend;
    });
    if ($aend) audit('customers', 'Vertreter aus der REWE-Zuordnung (' . count($aend) . (count($aend) === 1 ? ' Kunde)' : ' Kunden)'), array_map(function ($x) {
        [$c, $alt] = $x;
        return ['k' => "c{$c['id']}|vertreter", 'code' => (string)($c['nr'] ?? ''), 'name' => (string)$c['firma'], 'f' => CUSTOMER_LABELS['vertreter'], 'from' => $alt, 'to' => (string)$c['vertreter']];
    }, $aend));
    return count($aend);
}

/* ---------------- Listen der Stammdaten (Kundengruppen, VK-Gruppen, Vertreter, Versandarten, Lieferanten, Abteilungen) ----------------
   Dokument je Liste (Name wie die Liste): { rev, groups: [{ nr, name, …Felder der Liste }], updatedAt, updatedBy }.
   Kunden verweisen über „gruppe“ auf eine Kundengruppe, über „vertreter“/„vertreter2“ auf Vertreter und über „versandart“
   auf eine Versandart, Artikel (Stammdaten) über „vkGruppe“ auf eine VK-Gruppe, Lieferanten über „versandart“ auf eine
   Versandart. Lieferanten (Wunsch des Inhabers 06.11.2026): vollständiger Lieferanten-Export der Warenwirtschaft; „name“
   (Name1) darf fehlen – angezeigt wird dann der Kurzname (Alpha). Umsatzfelder liefert die Aktion „lieferanten“ nur an
   Nutzer mit „stammdaten.bearbeiten“ aus (LIEFERANTEN_UMSATZ). Abteilungen (Inhaber 10.11.2026): Nummer und Bezeichnung
   (eindeutig); die HR-Angaben der Mitarbeiter verweisen über „abteilungNr“ darauf (abteilungen_liste). Felder: Name => [Länge, Pflicht]. */
const GRUPPEN_MAX = 2000;
const GRUPPEN_FELDER = ['name' => [120, true], 'klasse' => [20, false], 'kategorie' => [20, false]];
const GRUPPEN_LISTEN = [
    'kundengruppen' => ['eine' => 'Kundengruppe', 'viele' => 'Kundengruppen', 'felder' => GRUPPEN_FELDER],
    'vkgruppen' => ['eine' => 'VK-Gruppe', 'viele' => 'VK-Gruppen', 'felder' => GRUPPEN_FELDER],
    'vertreter' => ['eine' => 'Vertreter', 'viele' => 'Vertreter', 'felder' => ['name' => [120, true], 'kurz' => [40, false], 'telefon' => [40, false], 'plz' => [10, false], 'ort' => [80, false], 'land' => [60, false]]],
    'versandarten' => ['eine' => 'Versandart', 'viele' => 'Versandarten', 'felder' => ['name' => [120, true]]],
    'abteilungen' => ['eine' => 'Abteilung', 'viele' => 'Abteilungen', 'felder' => ['name' => [40, true]]],
    'lieferanten' => ['eine' => 'Lieferant', 'viele' => 'Lieferanten', 'felder' => [
        'name' => [120, false], 'kurz' => [40, false], 'strasse' => [120, false], 'plz' => [10, false], 'ort' => [80, false], 'land' => [60, false],
        'landIntrastat' => [10, false], 'telefon' => [40, false], 'gruppe' => [10, false], 'konto' => [20, false], 'kondition' => [10, false],
        'vertreter' => [10, false], 'vertreterName' => [120, false], 'versandart' => [10, false], 'gln' => [20, false], 'lademittelbestand' => [20, false],
        'umsatzJahr' => [30, false], 'kwUmsatzLfdJahr' => [30, false], 'kwUmsatzVorjahr' => [30, false], 'angelegtAm' => [10, false]]],
];
const LIEFERANTEN_UMSATZ = ['umsatzJahr', 'kwUmsatzLfdJahr', 'kwUmsatzVorjahr'];
function gruppen_load(string $liste): array
{
    $d = store_read($liste);
    return ['rev' => (int)($d['rev'] ?? 0), 'groups' => is_array($d['groups'] ?? null) ? $d['groups'] : [], 'updatedAt' => $d['updatedAt'] ?? null, 'updatedBy' => (string)($d['updatedBy'] ?? '')];
}
/* $alt: gespeicherte Einträge nach Nummer – Felder, die ein Eintrag der Anfrage nicht enthält, und Felder, die dieser
   Stand nicht kennt (neuere Fassung), bleiben dann erhalten (GR-006). Ein absichtlich geleertes Feld kommt als "". */
function gruppen_clean(string $liste, $list, array $alt = []): array
{
    $L = GRUPPEN_LISTEN[$liste];
    if (!is_array($list)) throw new InvalidArgumentException("{$L['viele']} fehlen.");
    if (count($list) > GRUPPEN_MAX) throw new InvalidArgumentException("Zu viele {$L['viele']} (höchstens " . GRUPPEN_MAX . ').');
    $out = []; $seen = [];
    foreach ($list as $g) {
        if (!is_array($g)) continue;
        $nr = s($g['nr'] ?? null, 10, false);
        if ($nr === null || !preg_match('/^[0-9A-Za-z._-]{1,10}$/', $nr)) throw new InvalidArgumentException("Jede {$L['eine']} braucht eine Nummer (bis 10 Zeichen, Buchstaben/Ziffern).");
        $key = ctype_digit($nr) ? (ltrim($nr, '0') === '' ? '0' : ltrim($nr, '0')) : strtoupper($nr);
        if (isset($seen[$key])) throw new InvalidArgumentException("{$L['eine']} $nr kommt doppelt vor.");
        $seen[$key] = true;
        $row = ['nr' => $nr];
        $vorher = is_array($alt[$nr] ?? null) ? $alt[$nr] : [];
        foreach ($L['felder'] as $f => [$max, $pflicht]) {
            $v = array_key_exists($f, $g) || !array_key_exists($f, $vorher) ? (s($g[$f] ?? '', $max) ?? '') : (string)$vorher[$f];
            if ($pflicht && $v === '') throw new InvalidArgumentException("{$L['eine']} $nr: " . ($f === 'name' ? ($liste === 'vertreter' ? 'Name' : 'Bezeichnung') : $f) . ' fehlt.');
            $row[$f] = $v;
        }
        $out[] = $row + $vorher;
    }
    if ($liste === 'abteilungen') $out = abteilungen_pruefen($out, $alt);
    usort($out, function ($a, $b) { return strnatcasecmp($a['nr'], $b['nr']); });
    return $out;
}

/* Abteilungen: Bezeichnungen eindeutig (ohne Groß-/Kleinschreibung). Beim Umbenennen merkt sich der Eintrag die bisherige
   Bezeichnung in „frueher“ (höchstens 10, nur vom Server gepflegt) – HR-Angaben, die noch nur den Namen tragen (vor den
   Stammdaten gespeichert), finden ihre Abteilung so weiter (abteilung_nach_name). Trägt ein Eintrag eine frühere
   Bezeichnung eines anderen als Namen, gilt sie nur noch für ihn. */
function abteilungen_pruefen(array $out, array $alt): array
{
    $k = function (string $s): string { return mb_strtolower(trim($s)); };
    $namen = [];
    foreach ($out as $g) {
        if (isset($namen[$k($g['name'])])) throw new InvalidArgumentException("Die Abteilung „{$g['name']}“ gibt es doppelt.");
        $namen[$k($g['name'])] = true;
    }
    foreach ($out as &$g) {
        $fr = is_array($g['frueher'] ?? null) ? array_values(array_filter($g['frueher'], 'is_string')) : [];
        $vorher = $alt[$g['nr']]['name'] ?? null;
        if (is_string($vorher) && $k($vorher) !== $k($g['name'])) $fr[] = $vorher;
        $neu = [];
        foreach ($fr as $f) { $f = trim(mb_substr($f, 0, 40)); if ($f !== '' && !isset($namen[$k($f)])) { unset($neu[$k($f)]); $neu[$k($f)] = $f; } }
        if ($neu) $g['frueher'] = array_slice(array_values($neu), -10); else unset($g['frueher']);
    }
    unset($g);
    return $out;
}
function kundengruppen_load(): array { return gruppen_load('kundengruppen'); }
function kundengruppen_clean($list): array { return gruppen_clean('kundengruppen', $list); }
function vertreter_load(): array { return gruppen_load('vertreter'); }
/* Schnittstelle der Verwaltung für andere Module (Leergut, regeln/datenverantwortung.toml): nur Nummer, Name, Kurzname und
   Versandart der Lieferanten bzw. Nummer und Text der Versandarten – keine Umsätze, Konten oder Konditionen. */
function lieferanten_kurz(): array
{
    $out = [];
    foreach (gruppen_load('lieferanten')['groups'] as $g) if (is_array($g) && isset($g['nr']))
        $out[(string)$g['nr']] = ['nr' => (string)$g['nr'], 'name' => (string)($g['name'] ?? ''), 'kurz' => (string)($g['kurz'] ?? ''), 'versandart' => (string)($g['versandart'] ?? ''),
            'lademittelbestand' => (string)($g['lademittelbestand'] ?? '')];
    return $out;
}
function versandarten_namen(): array
{
    $out = [];
    foreach (gruppen_load('versandarten')['groups'] as $g) if (is_array($g) && isset($g['nr'])) $out[(string)$g['nr']] = (string)($g['name'] ?? '');
    return $out;
}
/* Schnittstelle der Verwaltung für die Personalverwaltung (HR, regeln/datenverantwortung.toml): Abteilungen in der
   Reihenfolge der Nummern mit Nummer, Bezeichnung und früheren Bezeichnungen */
function abteilungen_liste(): array
{
    $out = [];
    foreach (gruppen_load('abteilungen')['groups'] as $g) {
        if (!is_array($g) || !isset($g['nr']) || trim((string)($g['name'] ?? '')) === '') continue;
        $out[] = ['nr' => (string)$g['nr'], 'name' => (string)$g['name'],
                  'frueher' => is_array($g['frueher'] ?? null) ? array_values(array_filter($g['frueher'], function ($f) { return is_string($f) && $f !== ''; })) : []];
    }
    return $out;
}
/* Abteilung zu einer Bezeichnung (ohne Groß-/Kleinschreibung; aktuelle vor früheren Bezeichnungen) oder null */
function abteilung_nach_name(array $liste, string $name): ?array
{
    $k = mb_strtolower(trim($name));
    if ($k === '') return null;
    foreach ($liste as $a) if (mb_strtolower($a['name']) === $k) return $a;
    foreach ($liste as $a) foreach ($a['frueher'] as $f) if (mb_strtolower($f) === $k) return $a;
    return null;
}
