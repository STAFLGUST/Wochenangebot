<?php
declare(strict_types=1);
/* Zentrale Anmeldung (Keycloak) im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 11): Mitarbeiter
   geben ihr Passwort nur bei Keycloak ein, Fehlversuche kennt also nur Keycloak. Diese Datei holt dessen Ereignisse ab und
   trägt sie ins Protokoll (Fehlversuche, geänderte Passwörter und zweite Faktoren, Änderungen an Keycloak von Hand) und in die
   Abwehrzentrale ein (lib/abwehr.php). Wer von einer Adresse aus viele Namen oder Passwörter durchprobiert, wird gesperrt –
   Keycloak selbst sperrt nur je Konto. Es zählt nur, was über die Anmeldeseite kam (abwehr_zentral_fehlversuch): den
   Token-Endpunkt erreicht auch eine fremde Webseite im Browser ihrer Besucher und sperrte sie sonst bei uns aus.

   Auslöser: jede Seite der Anmeldung (Aktion anmeldung_pruefen, von Caddy vor Keycloak gefragt) und die Statusabfrage, höchstens
   alle ABWEHR_ZENTRAL_TAKT Sekunden und erst, wenn die Antwort gesendet ist (danach(), lib/kern.php). Zugang: Client „konten“ mit dem Leserecht view-events (konten.sh realm-aktualisieren, Stand 20);
   fehlt es, steht das unter „Was hier zusammenläuft“. Eingetippte Namen, die kein Mitarbeiterkonto sind, werden nicht
   gespeichert – dort landet auch einmal ein Passwort.

   Dokument „abwehr-zentral“ (intern): bis (Zeit des letzten Ereignisses), gesehen (Kennungen der letzten Minute), geprueft, fehler,
   luecke (Zeit des letzten Abrufs, bei dem nicht alle Ereignisse gelesen wurden), tag ([Tag, Fehlversuche im Protokoll]). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const ABWEHR_ZENTRAL_TAKT = 20;          // Sekunden zwischen zwei Abrufen
const ABWEHR_ZENTRAL_PAUSE = 300;        // nach einem Fehler (Keycloak nicht erreichbar, Recht fehlt)
const ABWEHR_ZENTRAL_FENSTER = 600;      // Sekunden, in denen Fehlversuche einer Adresse zählen
const ABWEHR_ZENTRAL_NAMEN = 5;          // verschiedene unbekannte Namen von einer Adresse → Sperre
const ABWEHR_ZENTRAL_FEHLER = 20;        // Fehlversuche von einer Adresse → Sperre
const ABWEHR_ZENTRAL_MAX = 500;          // Ereignisse je Seite …
const ABWEHR_ZENTRAL_SEITEN = 5;         // … und Seiten je Abruf; mehr ist eine Flut und wird gemeldet
const ABWEHR_ZENTRAL_ZURUECK = 30 * 86400;   // nach einer Pause so weit zurück, wie Keycloak Ereignisse aufbewahrt
const ABWEHR_ZENTRAL_EINZELN = 25;       // Fehlversuche je Abruf einzeln ins Protokoll, mehr zusammengefasst
const ABWEHR_ZENTRAL_TAG = 300;          // Einträge über Fehlversuche je Tag – sonst verdrängte eine Flut das Protokoll (PROTOKOLL_MAX)
const ABWEHR_ZENTRAL_FEHLERTEXT = ['invalid_user_credentials' => 'Passwort oder Code falsch', 'user_not_found' => 'Benutzername unbekannt',
    'user_temporarily_disabled' => 'Konto nach Fehlversuchen gesperrt', 'user_disabled' => 'Konto deaktiviert'];
const ABWEHR_ZENTRAL_FAKTOR = ['password' => 'Passwort', 'otp' => 'Einmalcode', 'webauthn' => 'Passkey', 'webauthn-passwordless' => 'Passkey'];

function abwehr_zentral_abholen(): void
{
    if (!store_innen() || !konten_eingerichtet()) return;
    $stand = store_read('abwehr-zentral') ?? [];
    $jetzt = time();
    if (($stand['fehler'] ?? '') !== '' && (int)($stand['geprueft'] ?? 0) > $jetzt - ABWEHR_ZENTRAL_PAUSE) return;
    if (abwehr_buendeln('zentral', ABWEHR_ZENTRAL_TAKT) === 0) return;
    $GLOBALS['KONTEN_FRIST'] = 3;
    try {
        $bis = (int)($stand['bis'] ?? 0) ?: 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER);
        $ab = max(min($bis - 60000, 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER)), 1000 * ($jetzt - ABWEHR_ZENTRAL_ZURUECK));
        [$ereignisse, $ganz] = abwehr_zentral_lesen('events', $ab, ['LOGIN', 'LOGIN_ERROR', 'UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL']);
        [$verwaltung] = abwehr_zentral_lesen('admin-events', $ab);
    } catch (KontenFehler $e) {
        with_lock('abwehr-zentral', fn() => store_write('abwehr-zentral', ['geprueft' => $jetzt, 'fehler' => $e->status === 503 ? 'recht' : 'aus'] + (store_read('abwehr-zentral') ?? [])));
        return;
    } finally { unset($GLOBALS['KONTEN_FRIST']); }

    // Unter der Sperre entscheiden, was neu ist – zwei gleichzeitige Abrufe tragen nichts doppelt ein
    $neu = with_lock('abwehr-zentral', function () use ($ereignisse, $verwaltung, $ganz, $bis, $jetzt) {
        $d = store_read('abwehr-zentral') ?? [];
        $bis = max($bis, (int)($d['bis'] ?? 0));
        $gesehen = (array)($d['gesehen'] ?? []);
        $neu = ['e' => [], 'v' => []]; $letzte = $bis;
        foreach (['e' => $ereignisse, 'v' => $verwaltung] as $art => $liste) foreach ($liste as $x) {
            if ($x['time'] <= $bis - 60000 || isset($gesehen[$k = substr($x['id'], 0, 40)])) continue;
            $neu[$art][] = $x; $gesehen[$k] = $x['time']; $letzte = max($letzte, $x['time']);
        }
        $gesehen = array_filter($gesehen, fn($t) => $t > $letzte - 60000);
        if ($neu['e'] || $neu['v'] || !$ganz || ($d['fehler'] ?? 'x') !== '' || (int)($d['geprueft'] ?? 0) < $jetzt - 600)
            store_write('abwehr-zentral', ['bis' => $letzte, 'gesehen' => $gesehen, 'geprueft' => $jetzt, 'fehler' => ''] + ($ganz ? [] : ['luecke' => $jetzt]) + $d);
        return $neu;
    });
    if (!$ganz) abwehr_vorfall_eintragen(['art' => 'zentral-luecke', 'stufe' => 1, 'titel' => 'Flut an der zentralen Anmeldung: nicht alle Ereignisse gelesen',
        'text' => 'Mehr als ' . ABWEHR_ZENTRAL_SEITEN * ABWEHR_ZENTRAL_MAX . ' Ereignisse seit dem letzten Abruf. Einzelne Fehlversuche können hier fehlen; vollständig stehen sie in Keycloak (Ereignisse des Realms).']);
    if ($neu['e']) abwehr_zentral_eintragen($neu['e'], $ereignisse, $jetzt);
    if ($neu['v']) abwehr_zentral_verwaltung($neu['v']);
}
/* Ein Fehlversuch auf der Anmeldeseite. „code_id“ setzt Keycloak nur dort, nie am Token-Endpunkt; abgelaufene Seiten,
   Zurück-Knopf und unbekannte Clients sind keine Fehlversuche */
function abwehr_zentral_fehlversuch(array $x): bool { return $x['typ'] === 'LOGIN_ERROR' && $x['seite'] && isset(ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']]); }

/* Ereignisse ab $ab (Millisekunden): [älteste zuerst und nur mit den Feldern, die gebraucht werden, alle gelesen?] */
function abwehr_zentral_lesen(string $pfad, int $ab, array $arten = []): array
{
    $j = []; $q = '&max=' . ABWEHR_ZENTRAL_MAX . '&dateFrom=' . $ab . implode('', array_map(fn($a) => '&type=' . $a, $arten));
    for ($n = 0, $voll = true; $voll && $n < ABWEHR_ZENTRAL_SEITEN; $n++) {   // Keycloak liefert die neuesten zuerst
        [$st, $teil] = konten_api('GET', $pfad . '?first=' . $n * ABWEHR_ZENTRAL_MAX . $q);
        if ($st !== 200 || !is_array($teil)) throw new KontenFehler('Ereignisse der zentralen Anmeldung nicht lesbar (' . $st . ').', 502);
        $j = array_merge($j, $teil); $voll = count($teil) >= ABWEHR_ZENTRAL_MAX;
    }
    $out = [];
    foreach ($j as $x) {
        if (!is_array($x) || !is_int($x['time'] ?? null) || $x['time'] < $ab) continue;
        $wer = (array)($x['authDetails'] ?? []);
        $out[(string)($x['id'] ?? $x['time'])] = ['id' => (string)($x['id'] ?? $x['time']), 'time' => $x['time'], 'typ' => (string)($x['type'] ?? $x['operationType'] ?? ''), 'fehler' => (string)($x['error'] ?? ''), 'ip' => (string)($x['ipAddress'] ?? $wer['ipAddress'] ?? ''),
                  'uid' => (string)($x['userId'] ?? ''), 'seite' => isset($x['details']['code_id']), 'name' => strtolower((string)($x['details']['username'] ?? '')), 'faktor' => (string)($x['details']['credential_type'] ?? ''),
                  'was' => (string)($x['resourceType'] ?? ''), 'realm' => (string)($x['realmId'] ?? ''), 'vonRealm' => (string)($wer['realmId'] ?? '')];
    }
    usort($out, fn($a, $b) => $a['time'] <=> $b['time']);
    return [$out, !$voll];
}
/* Neue Ereignisse der Mitarbeiter: Protokoll und Abwehrzentrale, danach Adressen bewerten ($fenster: alle geholten Ereignisse) */
function abwehr_zentral_eintragen(array $neu, array $fenster, int $jetzt): void
{
    $konten = [];
    foreach (users_load() as $u) { $konten['n:' . strtolower((string)$u['username'])] = $u; if (($u['oidcSub'] ?? '') !== '') $konten['s:' . $u['oidcSub']] = $u; }
    $konto = fn(array $x) => $konten['s:' . $x['uid']] ?? $konten['n:' . $x['name']] ?? null;
    $versuche = [];
    foreach ($neu as $x) {
        $u = $konto($x);
        $wer = ['username' => $u['username'] ?? '', 'name' => $u['name'] ?? '', 'role' => $u['role'] ?? '', 'ip' => $x['ip']] + ($u ? ['id' => $u['id']] : []);
        $t = intdiv($x['time'], 1000);   // Protokolleinträge tragen immer die Schreibzeit: ältere Ereignisse nennen ihre eigene
        $wann = $t < $jetzt - 120 ? ' (' . (date('Ymd', $t) === date('Ymd', $jetzt) ? '' : 'am ' . date('d.m.', $t) . ' ') . 'um ' . date('H:i', $t) . ' Uhr)' : '';
        if (in_array($x['typ'], ['UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL'], true)) {
            $f = ABWEHR_ZENTRAL_FAKTOR[$x['faktor']] ?? 'Anmeldeverfahren';
            audit($f === 'Passwort' ? 'password' : 'twofa', 'Zentrale Anmeldung: ' . $f . ($x['typ'] === 'REMOVE_CREDENTIAL' ? ' entfernt' : ($f === 'Passwort' ? ' selbst geändert' : ' eingerichtet')) . $wann, [], $wer);
        }
        if (abwehr_zentral_fehlversuch($x)) $versuche[] = ['wer' => $wer, 'text' => ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']], 'wann' => $wann, 't' => min($jetzt, $t), 'n' => 1];
    }
    if (!$versuche) return;
    if (count($versuche) > ABWEHR_ZENTRAL_EINZELN) {   // viele auf einmal: je Adresse, Konto und Grund eine Zeile, Mitarbeiterkonten zuerst
        $je = [];
        foreach ($versuche as $v) { $k = fw_key($v['wer']['ip']) . '|' . $v['wer']['username'] . '|' . $v['text']; $je[$k] = ['n' => ($je[$k]['n'] ?? 0) + 1] + $v; }
        $versuche = array_values($je);
        usort($versuche, fn($a, $b) => ($a['wer']['username'] === '') <=> ($b['wer']['username'] === ''));
    }
    abwehr_schreiben(array_map(fn($v) => ['a' => 'anmeldung', 'ip' => $v['wer']['ip'], 'q' => 'zentrale Anmeldung', 'x' => $v['text'], 'n' => $v['n'], 'u' => $v['wer']['username'], 'ua' => '', 't' => $v['t']], $versuche));
    abwehr_zentral_protokoll($versuche);
    $adressen = array_filter(array_column(array_column($versuche, 'wer'), 'ip', 'ip'), 'strlen');
    foreach (array_combine(array_map('fw_key', $adressen), $adressen) as $ip) abwehr_zentral_adresse((string)$ip, $fenster, $konto, $jetzt);
}
/* Fehlversuche ins Protokoll, höchstens ABWEHR_ZENTRAL_TAG Einträge am Tag; gezählt und bewertet werden sie immer alle */
function abwehr_zentral_protokoll(array $versuche): void
{
    $einzeln = array_slice($versuche, 0, ABWEHR_ZENTRAL_EINZELN); $rest = array_slice($versuche, ABWEHR_ZENTRAL_EINZELN);
    $frei = with_lock('abwehr-zentral', function () use ($einzeln) {
        $d = store_read('abwehr-zentral') ?? []; $heute = gmdate('Y-m-d');
        $bisher = ($d['tag'][0] ?? '') === $heute ? (int)$d['tag'][1] : 0;
        if ($bisher <= ABWEHR_ZENTRAL_TAG) store_write('abwehr-zentral', ['tag' => [$heute, $bisher + count($einzeln) + 1]] + $d);
        return ABWEHR_ZENTRAL_TAG - $bisher;
    });
    if ($frei <= 0) return;
    foreach ($einzeln as $v) audit('login_fail', 'Zentrale Anmeldung fehlgeschlagen: ' . $v['text'] . ($v['n'] > 1 ? " ({$v['n']}-mal)" : '') . $v['wann'], [], $v['wer']);
    $adr = array_unique(array_map(fn($v) => fw_key($v['wer']['ip']), $rest));
    if ($rest) audit('login_fail', 'Zentrale Anmeldung: ' . array_sum(array_column($rest, 'n')) . ' weitere Fehlversuche von ' . count($adr) . (count($adr) === 1 ? ' Adresse' : ' Adressen'), [],
        ['username' => '', 'name' => '', 'role' => '', 'ip' => count($adr) === 1 ? $rest[0]['wer']['ip'] : '']);
    if ($frei <= count($einzeln) + 1) abwehr_vorfall_eintragen(['art' => 'zentral-flut', 'stufe' => 1, 'titel' => 'Sehr viele Fehlversuche an der zentralen Anmeldung',
        'text' => 'Heute schon ' . ABWEHR_ZENTRAL_TAG . ' Einträge im Protokoll. Weitere Fehlversuche zählt bis Mitternacht nur noch die Abwehrzentrale, damit sie andere Einträge nicht verdrängen.']);
}
/* Eine Adresse (IPv6: das /64 des Anschlusses) mit Fehlversuchen: sperren, wenn sie Namen oder Passwörter durchprobiert; melden, wenn
   danach eine Anmeldung gelang. Mit einer erfolgreichen Anmeldung im selben Zeitraum gilt die doppelte Grenze – hinter einer Adresse
   kann ein ganzes Büro sitzen. Die Abwehrstufe zählt hier nicht: sie träfe Mitarbeiter, die sich vertippen. */
function abwehr_zentral_adresse(string $ip, array $fenster, callable $konto, int $jetzt): void
{
    $fehler = 0; $fremd = []; $drin = null; $anschluss = fw_key($ip);
    foreach ($fenster as $x) {
        if (fw_key($x['ip']) !== $anschluss || $x['time'] < 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER)) continue;
        if ($x['typ'] === 'LOGIN') { $drin = $x + ['vorher' => $fehler]; continue; }
        if (!abwehr_zentral_fehlversuch($x)) continue;
        $fehler++;
        if ($x['fehler'] === 'user_not_found' && !$konto($x)) $fremd[$x['name']] = true;
    }
    $mal = $drin ? 2 : 1;
    if (count($fremd) >= ABWEHR_ZENTRAL_NAMEN * $mal || $fehler >= ABWEHR_ZENTRAL_FEHLER * $mal)
        fw_auto_sperren($ip, 'Ausprobieren von Zugängen an der zentralen Anmeldung', ['gruende' => [], 'n' => 0, 'fest' => true, 'merken' => true]);
    if ($drin && $drin['vorher'] >= ABWEHR_ZENTRAL_FEHLER / 2 && ($u = $konto($drin)))
        abwehr_vorfall_eintragen(['art' => 'erraten:' . $u['username'], 'stufe' => 1, 'titel' => 'Anmeldung nach vielen Fehlversuchen: „' . $u['username'] . '“',
            'text' => $drin['vorher'] . ' Fehlversuche von derselben Adresse, danach erfolgreich angemeldet. Beim Mitarbeiter nachfragen; im Zweifel Sitzungen beenden und das Passwort neu setzen.', 'adr' => [$anschluss]]);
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
    if (($d['fehler'] ?? '') !== '') return ['warn', 'gerade nicht erreichbar', $t];
    if ((int)($d['luecke'] ?? 0) > time() - 3600) return ['warn', 'Flut: nicht alle Ereignisse gelesen', $t];
    return $t ? ['ok', 'Fehlversuche, Passwörter und zweite Faktoren werden übernommen', $t] : ['warn', 'noch kein Abruf', null];
}
