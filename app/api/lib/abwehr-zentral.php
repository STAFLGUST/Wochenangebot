<?php
declare(strict_types=1);
/* Zentrale Anmeldung (Keycloak) im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 11): Mitarbeiter
   geben ihr Passwort nur bei Keycloak ein, Fehlversuche kennt also nur Keycloak. Diese Datei holt dessen Ereignisse ab und
   trägt sie ins Protokoll (Fehlversuche, geänderte Passwörter und zweite Faktoren, Änderungen an Keycloak von Hand) und in die
   Abwehrzentrale ein (lib/abwehr.php). Wer von einer Adresse aus viele Namen oder Passwörter durchprobiert, wird gesperrt –
   Keycloak selbst sperrt nur je Konto. Es zählt nur, was über die Anmeldeseite kam (abwehr_zentral_fehlversuch): den
   Token-Endpunkt erreicht auch eine fremde Webseite im Browser ihrer Besucher und sperrte sie sonst bei uns aus.

   Auslöser: jede Seite der Anmeldung (Aktion anmeldung_pruefen, von Caddy vor Keycloak gefragt) und die Statusabfrage, höchstens
   alle ABWEHR_ZENTRAL_TAKT Sekunden und erst, wenn die Antwort gesendet ist (danach(), lib/kern.php). Zugang: Client „konten“ mit
   dem Leserecht view-events (konten.sh realm-aktualisieren, Stand 20); fehlt es, steht das unter „Was hier zusammenläuft“.
   Eingetippte Namen, die kein Mitarbeiterkonto sind, werden nicht gespeichert – dort landet auch einmal ein Passwort.

   Gelesen wird der Reihe nach, älteste zuerst, und jeder Abruf macht dort weiter, wo der letzte aufhörte. Eine Flut kann Fehlversuche
   deshalb nicht verdecken, nur verzögern (Vorfall „Rückstand“).

   Dokument „abwehr-zentral“ (intern): geprueft, fehler (aus, recht, verwaltung = nur deren Ereignisse), e und v (Lesestand der Ereignisse und der Verwaltung, abwehr_zentral_weiter),
   fenster (Anmeldungen und Fehlversuche der letzten ABWEHR_ZENTRAL_FENSTER Sekunden: [Zeit, Anschluss, Art, wer]), tag ([Tag,
   Fehlversuche im Protokoll]). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const ABWEHR_ZENTRAL_TAKT = 20;          // Sekunden zwischen zwei Abrufen
const ABWEHR_ZENTRAL_PAUSE = ['aus' => 60, 'recht' => 300];   // Sekunden nach einem Fehler: Keycloak nicht erreichbar, Recht fehlt
const ABWEHR_ZENTRAL_FENSTER = 600;      // Sekunden, in denen Fehlversuche einer Adresse zählen
const ABWEHR_ZENTRAL_NAMEN = 5;          // verschiedene unbekannte Namen von einer Adresse → Sperre
const ABWEHR_ZENTRAL_FEHLER = 20;        // Fehlversuche von einer Adresse → Sperre
const ABWEHR_ZENTRAL_MAX = 500;          // Ereignisse je Seite …
const ABWEHR_ZENTRAL_SEITEN = 10;        // … und Seiten je Abruf; mehr ist eine Flut, der Rest kommt beim nächsten dran
const ABWEHR_ZENTRAL_DAUER = 6;          // Sekunden, nach denen ein Abruf keine weitere Seite beginnt
const ABWEHR_ZENTRAL_DAVOR = 60000;      // ms, um die jeder Abruf zurückgreift: Ereignisse kommen nicht streng der Reihe nach in die Datenbank
const ABWEHR_ZENTRAL_MERKEN = 3000;      // Anmeldungen und Fehlversuche im Zeitraum, die gemerkt werden
const ABWEHR_ZENTRAL_ZURUECK = 30 * 86400;   // nach einer Pause so weit zurück, wie Keycloak Ereignisse aufbewahrt
const ABWEHR_ZENTRAL_EINZELN = 25;       // Fehlversuche je Abruf einzeln ins Protokoll, mehr zusammengefasst
const ABWEHR_ZENTRAL_TAG = 300;          // Einträge über Fehlversuche je Tag – sonst verdrängte eine Flut das Protokoll (PROTOKOLL_MAX)
const ABWEHR_ZENTRAL_OHNE = 'zentrale Anmeldung, nicht im Protokoll';   // Feld „q“ der Einträge in der Abwehrzentrale nach der Tagesgrenze
const ABWEHR_ZENTRAL_FEHLERTEXT = ['invalid_user_credentials' => 'Passwort oder Code falsch', 'user_not_found' => 'Benutzername unbekannt',
    'user_temporarily_disabled' => 'Konto nach Fehlversuchen gesperrt', 'user_disabled' => 'Konto deaktiviert'];
const ABWEHR_ZENTRAL_FAKTOR = ['password' => 'Passwort', 'otp' => 'Einmalcode', 'webauthn' => 'Passkey', 'webauthn-passwordless' => 'Passkey'];

function abwehr_zentral_abholen(): void
{
    if (!store_innen() || !konten_eingerichtet()) return;
    $stand = store_read('abwehr-zentral') ?? [];
    $jetzt = time();
    if (abs($jetzt - (int)($stand['geprueft'] ?? 0)) < (ABWEHR_ZENTRAL_PAUSE[$stand['fehler'] ?? ''] ?? 0)) return;
    if (abwehr_buendeln('zentral', ABWEHR_ZENTRAL_TAKT) === 0) return;
    $GLOBALS['KONTEN_FRIST'] = 3;
    $verwaltung = null; $ganzV = false;
    try {
        [$ereignisse, $ganz] = abwehr_zentral_lesen('events', abwehr_zentral_ab($stand['e'] ?? [], $jetzt), ['LOGIN', 'LOGIN_ERROR', 'UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL']);
        try { [$verwaltung, $ganzV] = abwehr_zentral_lesen('admin-events', abwehr_zentral_ab($stand['v'] ?? [], $jetzt)); }
        catch (KontenFehler $e) { error_log('[wochenangebot] abwehr-zentral: ' . $e->getMessage()); }   // die Fehlversuche zählen trotzdem
    } catch (KontenFehler $e) {
        with_lock('abwehr-zentral', fn() => store_write('abwehr-zentral', ['geprueft' => $jetzt, 'fehler' => $e->status === 503 ? 'recht' : 'aus'] + (store_read('abwehr-zentral') ?? [])));
        return;
    } finally { unset($GLOBALS['KONTEN_FRIST']); }

    // Unter der Sperre entscheiden, was neu ist – zwei gleichzeitige Abrufe tragen nichts doppelt ein
    [$neuE, $neuV] = with_lock('abwehr-zentral', function () use ($ereignisse, $verwaltung, $ganz, $ganzV, $jetzt) {
        $d = store_read('abwehr-zentral') ?? [];
        [$neuE, $e] = abwehr_zentral_weiter($d['e'] ?? [], $ereignisse, $ganz, $jetzt);
        [$neuV, $v] = $verwaltung === null ? [[], $d['v'] ?? []] : abwehr_zentral_weiter($d['v'] ?? [], $verwaltung, $ganzV, $jetzt);
        $fehler = $verwaltung === null ? 'verwaltung' : '';
        if ($neuE || $neuV || !$ganz || !empty($d['e']['voll']) || ($d['fehler'] ?? 'x') !== $fehler || abs($jetzt - (int)($d['geprueft'] ?? 0)) > 600)
            store_write('abwehr-zentral', ['e' => $e, 'v' => $v, 'geprueft' => $jetzt, 'fehler' => $fehler] + $d);
        return [$neuE, $neuV];
    });
    if (!$ganz) abwehr_vorfall_eintragen(['art' => 'zentral-rueckstand', 'stufe' => 1, 'titel' => 'Flut an der zentralen Anmeldung: Auswertung im Rückstand',
        'text' => 'Mehr Ereignisse, als ein Abruf liest. Sie werden der Reihe nach gelesen, Sperren kommen deshalb später als sonst. Einzelne Konten sperrt Keycloak weiter sofort.']);
    if ($neuE) abwehr_zentral_eintragen($neuE, $jetzt);
    if ($neuV) abwehr_zentral_verwaltung($neuV);
}
/* Lesestand eines Stroms: bis (so weit ist gelesen), gesehen (Kennungen ab der Stelle, auf die der nächste Abruf zurückgreift), voll (es
   war mehr da, als ein Abruf liest), genau (Ende des letzten vollen Abrufs). Nach einem vollen Abruf geht es beim letzten gelesenen
   Ereignis weiter, ohne Rückgriff: In einer Flut läse jeder Abruf sonst wieder dasselbe. */
function abwehr_zentral_ab(array $s, int $jetzt): int
{
    $bis = (int)($s['bis'] ?? 0) ?: 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER);
    return max(empty($s['voll']) ? $bis - ABWEHR_ZENTRAL_DAVOR : $bis, (int)($s['genau'] ?? 0), 1000 * ($jetzt - ABWEHR_ZENTRAL_ZURUECK));
}
/* Gelesene Ereignisse (älteste zuerst) gegen den Lesestand halten: [neue Ereignisse, neuer Lesestand] */
function abwehr_zentral_weiter(array $s, array $gelesen, bool $ganz, int $jetzt): array
{
    $ab = abwehr_zentral_ab($s, $jetzt);
    $gesehen = (array)($s['gesehen'] ?? []);
    $neu = []; $letztes = 0;
    foreach ($gelesen as $x) {
        $letztes = $x['time'];
        if ($x['time'] < $ab || isset($gesehen[$x['id']])) continue;
        $neu[] = $x; $gesehen[$x['id']] = $x['time'];
    }
    $bis = $ganz ? max((int)($s['bis'] ?? 0), $letztes) : max($ab, $letztes);
    $s = ['bis' => $bis, 'voll' => !$ganz, 'genau' => $ganz ? (int)($s['genau'] ?? 0) : $bis];
    return [$neu, $s + ['gesehen' => array_filter($gesehen, fn($t) => $t >= ($ganz ? $bis - ABWEHR_ZENTRAL_DAVOR : $bis))]];
}
/* Ein Fehlversuch auf der Anmeldeseite. „code_id“ setzt Keycloak nur dort, nie am Token-Endpunkt; abgelaufene Seiten,
   Zurück-Knopf und unbekannte Clients sind keine Fehlversuche */
function abwehr_zentral_fehlversuch(array $x): bool { return $x['typ'] === 'LOGIN_ERROR' && $x['seite'] && isset(ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']]); }

/* Ereignisse ab $ab (Millisekunden): [älteste zuerst und nur mit den Feldern, die gebraucht werden, alle gelesen?] */
function abwehr_zentral_lesen(string $pfad, int $ab, array $arten = []): array
{
    $j = []; $q = '&max=' . ABWEHR_ZENTRAL_MAX . '&direction=asc&dateFrom=' . $ab . implode('', array_map(fn($a) => '&type=' . $a, $arten));
    $ende = microtime(true) + ABWEHR_ZENTRAL_DAUER;
    for ($n = 0, $voll = true; $voll && $n < ABWEHR_ZENTRAL_SEITEN && ($n === 0 || microtime(true) < $ende); $n++) {
        try {
            [$st, $teil] = konten_api('GET', $pfad . '?first=' . $n * ABWEHR_ZENTRAL_MAX . $q);
            if ($st !== 200 || !is_array($teil)) throw new KontenFehler('Ereignisse der zentralen Anmeldung nicht lesbar (' . $st . ').', 502);
        } catch (KontenFehler $e) {
            if ($n === 0) throw $e;
            break;   // was schon gelesen ist, zählt; der nächste Abruf macht dahinter weiter
        }
        $j = array_merge($j, $teil); $voll = count($teil) >= ABWEHR_ZENTRAL_MAX;
    }
    $out = [];
    foreach ($j as $x) {
        if (!is_array($x) || !is_int($x['time'] ?? null) || $x['time'] < $ab) continue;
        $wer = (array)($x['authDetails'] ?? []); $id = substr((string)($x['id'] ?? $x['time']), 0, 13);   // Anfang der UUID genügt
        $out[$id] = ['id' => $id, 'time' => $x['time'], 'typ' => (string)($x['type'] ?? $x['operationType'] ?? ''), 'fehler' => (string)($x['error'] ?? ''), 'ip' => (string)($x['ipAddress'] ?? $wer['ipAddress'] ?? ''),
                  'uid' => (string)($x['userId'] ?? ''), 'seite' => isset($x['details']['code_id']), 'name' => strtolower((string)($x['details']['username'] ?? '')), 'faktor' => (string)($x['details']['credential_type'] ?? ''),
                  'was' => (string)($x['resourceType'] ?? ''), 'realm' => (string)($x['realmId'] ?? ''), 'vonRealm' => (string)($wer['realmId'] ?? '')];
    }
    usort($out, fn($a, $b) => $a['time'] <=> $b['time']);
    return [$out, !$voll];
}
/* Neue Ereignisse der Mitarbeiter: Protokoll und Abwehrzentrale, danach die Adressen bewerten, von denen sie kamen */
function abwehr_zentral_eintragen(array $neu, int $jetzt): void
{
    $konten = [];
    foreach (users_load() as $u) { $konten['n:' . strtolower((string)$u['username'])] = $u; if (($u['oidcSub'] ?? '') !== '') $konten['s:' . $u['oidcSub']] = $u; }
    $konto = fn(array $x) => $konten['s:' . $x['uid']] ?? $konten['n:' . $x['name']] ?? null;
    $versuche = $zeilen = $adressen = [];
    foreach ($neu as $x) {
        $u = $konto($x);
        $wer = ['username' => $u['username'] ?? '', 'name' => $u['name'] ?? '', 'role' => $u['role'] ?? '', 'ip' => $x['ip']] + ($u ? ['id' => $u['id']] : []);
        $t = intdiv($x['time'], 1000);   // Protokolleinträge tragen immer die Schreibzeit: ältere Ereignisse nennen ihre eigene
        $wann = $t < $jetzt - 120 ? ' (' . (date('Ymd', $t) === date('Ymd', $jetzt) ? '' : 'am ' . date('d.m.', $t) . ' ') . 'um ' . date('H:i', $t) . ' Uhr)' : '';
        if (in_array($x['typ'], ['UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL'], true)) {
            $f = ABWEHR_ZENTRAL_FAKTOR[$x['faktor']] ?? 'Anmeldeverfahren';
            audit($f === 'Passwort' ? 'password' : 'twofa', 'Zentrale Anmeldung: ' . $f . ($x['typ'] === 'REMOVE_CREDENTIAL' ? ' entfernt' : ($f === 'Passwort' ? ' selbst geändert' : ' eingerichtet')) . $wann, [], $wer);
        }
        $fehl = abwehr_zentral_fehlversuch($x);
        // Von unbekannten Namen bleiben nur 16 Bit eines Prüfwerts: genug, um verschiedene zu zählen, zu wenig, um einen zu erraten
        if ($x['ip'] !== '' && ($fehl || $x['typ'] === 'LOGIN')) {
            $zeilen[] = [$x['time'], fw_key($x['ip']), $fehl ? ($x['fehler'] === 'user_not_found' && !$u ? 'fremd' : 'fehl') : 'ok', $fehl ? substr(hash('sha256', $x['name']), 0, 4) : (string)($u['username'] ?? '')];
            $adressen[fw_key($x['ip'])] = $x['ip'];
        }
        if ($fehl) $versuche[] = ['wer' => $wer, 'text' => ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']], 'wann' => $wann, 't' => min($jetzt, $t), 'n' => 1];
    }
    $davor = $zeilen ? with_lock('abwehr-zentral', function () use ($zeilen) {
        $d = store_read('abwehr-zentral') ?? [];
        $davor = (array)($d['fenster'] ?? []);
        $f = array_merge($davor, $zeilen);
        $ab = max(array_column($f, 0)) - 1000 * ABWEHR_ZENTRAL_FENSTER;   // ab dem jüngsten gelesenen Ereignis, nicht ab jetzt: Bei einem Rückstand zählt, was damals zusammenlag
        store_write('abwehr-zentral', ['fenster' => array_slice(array_values(array_filter($f, fn($z) => $z[0] > $ab)), -ABWEHR_ZENTRAL_MERKEN)] + $d);
        return $davor;
    }) : [];
    if (count($versuche) > ABWEHR_ZENTRAL_EINZELN) {   // viele auf einmal: je Adresse, Konto und Grund eine Zeile, Mitarbeiterkonten zuerst
        $je = [];
        foreach ($versuche as $v) { $k = fw_key($v['wer']['ip']) . '|' . $v['wer']['username'] . '|' . $v['text']; $je[$k] = ['n' => ($je[$k]['n'] ?? 0) + 1] + $v; }
        $versuche = array_values($je);
        usort($versuche, fn($a, $b) => ($a['wer']['username'] === '') <=> ($b['wer']['username'] === ''));
    }
    if ($versuche) {
        $n = abwehr_zentral_protokoll($versuche);
        abwehr_schreiben(array_map(fn($v, $i) => ['a' => 'anmeldung', 'ip' => $v['wer']['ip'], 'q' => $i < $n ? 'zentrale Anmeldung' : ABWEHR_ZENTRAL_OHNE, 'x' => $v['text'], 'n' => $v['n'], 'u' => $v['wer']['username'], 'ua' => '', 't' => $v['t']], $versuche, array_keys($versuche)));
    }
    $je = [];
    foreach ([[$davor, false], [$zeilen, true]] as [$liste, $istNeu]) foreach ($liste as $z) if (isset($adressen[$z[1]])) $je[$z[1]][] = [$z[0], $z[2], $z[3], $istNeu];
    foreach ($je as $k => $z) abwehr_zentral_adresse($adressen[$k], $z, $jetzt);
}
/* Fehlversuche ins Protokoll, höchstens ABWEHR_ZENTRAL_TAG Einträge am Tag; gezählt und bewertet werden sie immer alle. Danach
   zeigt die Liste der Ereignisse, was in der Abwehrzentrale steht (sec_abwehr_zeilen). Liefert, wie viele der ersten einzeln dastehen. */
function abwehr_zentral_protokoll(array $versuche): int
{
    $einzeln = array_slice($versuche, 0, ABWEHR_ZENTRAL_EINZELN); $rest = array_slice($versuche, ABWEHR_ZENTRAL_EINZELN);
    [$schreiben, $voll] = with_lock('abwehr-zentral', function () use ($einzeln, $rest) {
        $d = store_read('abwehr-zentral') ?? []; $heute = date('Y-m-d');
        $bisher = ($d['tag'][0] ?? '') === $heute ? (int)$d['tag'][1] : 0;
        if ($bisher >= ABWEHR_ZENTRAL_TAG) return [false, false];
        $n = $bisher + count($einzeln) + ($rest ? 1 : 0);
        store_write('abwehr-zentral', ['tag' => [$heute, $n]] + $d);
        return [true, $n >= ABWEHR_ZENTRAL_TAG];
    });
    if (!$schreiben) return 0;
    foreach ($einzeln as $v) audit('login_fail', 'Zentrale Anmeldung fehlgeschlagen: ' . $v['text'] . ($v['n'] > 1 ? " ({$v['n']}-mal)" : '') . $v['wann'], [], $v['wer']);
    $adr = array_unique(array_map(fn($v) => fw_key($v['wer']['ip']), $rest));
    if ($rest) audit('login_fail', 'Zentrale Anmeldung: ' . array_sum(array_column($rest, 'n')) . ' weitere Fehlversuche von ' . count($adr) . (count($adr) === 1 ? ' Adresse' : ' Adressen'), [],
        ['username' => '', 'name' => '', 'role' => '', 'ip' => count($adr) === 1 ? $rest[0]['wer']['ip'] : '']);
    if ($voll) abwehr_vorfall_eintragen(['art' => 'zentral-flut', 'stufe' => 1, 'titel' => 'Sehr viele Fehlversuche an der zentralen Anmeldung',
        'text' => 'Heute schon ' . ABWEHR_ZENTRAL_TAG . ' Einträge im Protokoll. Weitere stehen bis Mitternacht nur unter „Ereignisse“, Art „Abwehr“, damit sie andere Einträge nicht verdrängen. Gesperrt wird weiter.']);
    return count($einzeln);
}
/* Eine Adresse (IPv6: das /64 des Anschlusses) bewerten, $zeilen: ihre Anmeldungen und Fehlversuche [Zeit, Art, wer, neu?]. Sperren, wenn
   sie binnen ABWEHR_ZENTRAL_FENSTER Sekunden Namen oder Passwörter durchprobiert; melden, wenn danach eine Anmeldung gelang. Mit einer
   erfolgreichen Anmeldung im selben Zeitraum gilt die doppelte Grenze – hinter einer Adresse kann ein ganzes Büro sitzen. Die Abwehrstufe
   zählt hier nicht: sie träfe Mitarbeiter, die sich vertippen. Nachgeholte Versuche, die über eine Stunde her sind, sperren niemanden mehr. */
function abwehr_zentral_adresse(string $ip, array $zeilen, int $jetzt): void
{
    usort($zeilen, fn($a, $b) => $a[0] <=> $b[0]);
    $dauer = 1000 * ABWEHR_ZENTRAL_FENSTER;
    $drinnen = array_column(array_filter($zeilen, fn($z) => $z[1] === 'ok'), 0);   // Zeiten der erfolgreichen Anmeldungen
    $fehler = $alt = 0; $fremd = []; $drin = null; $sperren = false;
    foreach ($zeilen as [$t, $art, $wer, $istNeu]) {
        for (; $zeilen[$alt][0] <= $t - $dauer; $alt++) {   // was mehr als zehn Minuten davor lag, zählt nicht mehr mit
            [, $a, $w] = $zeilen[$alt];
            if ($a !== 'ok') $fehler--;
            if ($a === 'fremd' && --$fremd[$w] === 0) unset($fremd[$w]);
        }
        if ($art === 'ok') { if ($istNeu && (!$drin || $fehler > $drin[1])) $drin = [$wer, $fehler]; continue; }
        $fehler++;
        if ($art === 'fremd') $fremd[$wer] = ($fremd[$wer] ?? 0) + 1;
        if ($sperren || !$istNeu || $t <= 1000 * ($jetzt - 3600) || (count($fremd) < ABWEHR_ZENTRAL_NAMEN && $fehler < ABWEHR_ZENTRAL_FEHLER)) continue;
        $mal = array_filter($drinnen, fn($o) => abs($o - $t) < $dauer) ? 2 : 1;
        $sperren = count($fremd) >= ABWEHR_ZENTRAL_NAMEN * $mal || $fehler >= ABWEHR_ZENTRAL_FEHLER * $mal;
    }
    if ($sperren) fw_auto_sperren($ip, 'Ausprobieren von Zugängen an der zentralen Anmeldung', ['merken' => true, 'melden' => true] + FW_FEST);
    if ($drin && $drin[0] !== '' && $drin[1] >= ABWEHR_ZENTRAL_FEHLER / 2)
        abwehr_vorfall_eintragen(['art' => 'erraten:' . $drin[0], 'stufe' => 1, 'titel' => 'Anmeldung nach vielen Fehlversuchen: „' . $drin[0] . '“',
            'text' => $drin[1] . ' Fehlversuche von derselben Adresse, danach erfolgreich angemeldet. Beim Mitarbeiter nachfragen; im Zweifel Sitzungen beenden und das Passwort neu setzen.', 'adr' => [fw_key($ip)]]);
}
/* Änderungen an Keycloak, die nicht über den Client der Anwendung liefen (Serverkonsole, Verwaltungskonto): je Abruf ein Eintrag */
function abwehr_zentral_verwaltung(array $neu): void
{
    $was = [];
    foreach ($neu as $x) if ($x['vonRealm'] !== $x['realm']) $was[$x['was'] ?: 'Sonstiges'] = ($was[$x['was'] ?: 'Sonstiges'] ?? 0) + 1;
    if (!$was) return;
    arsort($was);
    audit('security', 'Zentrale Anmeldung von Hand geändert (Serverkonsole): ' . implode(', ', array_map(fn($k, $n) => $k . ' ' . $n, array_keys($was), $was)), [],
        ['username' => 'keycloak', 'name' => 'Zentrale Anmeldung', 'role' => '', 'ip' => '']);
}
/* Stand für „Was hier zusammenläuft“: [Stufe, Text, Zeit] oder null ohne zentrale Anmeldung */
function abwehr_zentral_quelle(): ?array
{
    if (!konten_eingerichtet()) return null;
    $d = store_read('abwehr-zentral') ?? [];
    $t = (int)($d['geprueft'] ?? 0);
    if (($d['fehler'] ?? '') === 'recht') return ['bad', 'Leserecht fehlt. ' . KONTEN_EINRICHTEN, $t];
    if (($d['fehler'] ?? '') === 'verwaltung') return ['warn', 'Änderungen an Keycloak von Hand gerade nicht lesbar, Fehlversuche schon', $t];
    if (($d['fehler'] ?? '') !== '') return ['warn', 'gerade nicht erreichbar', $t];
    if (!empty($d['e']['voll'])) return ['warn', 'Flut: liest gerade die Ereignisse von ' . date('H:i', intdiv((int)$d['e']['bis'], 1000)) . ' Uhr', $t];
    return $t ? ['ok', 'Fehlversuche, Passwörter und zweite Faktoren werden übernommen', $t] : ['warn', 'noch kein Abruf', null];
}
