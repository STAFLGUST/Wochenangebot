<?php
declare(strict_types=1);
/* Zentrale Anmeldung (Keycloak) im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 11): Mitarbeiter
   geben ihr Passwort nur bei Keycloak ein, Fehlversuche kennt also nur Keycloak. Diese Datei holt dessen Ereignisse ab und
   trägt sie ins Protokoll (Fehlversuche, geänderte Passwörter und zweite Faktoren, Änderungen an Keycloak von Hand) und in die
   Abwehrzentrale ein (lib/abwehr.php). Wer von einer Adresse aus viele Namen oder Passwörter durchprobiert, wird gesperrt –
   Keycloak selbst sperrt nur je Konto.

   Auslöser: jede Seite der Anmeldung (Aktion anmeldung_pruefen, von Caddy vor Keycloak gefragt) und die Statusabfrage, höchstens
   alle ABWEHR_ZENTRAL_TAKT Sekunden. Zugang: Client „konten“ mit dem Leserecht view-events (konten.sh realm-aktualisieren, Stand 20);
   fehlt es, steht das unter „Was hier zusammenläuft“. Eingetippte Namen, die kein Mitarbeiterkonto sind, werden nicht
   gespeichert – dort landet auch einmal ein Passwort.

   Dokument „abwehr-zentral“ (intern): bis (Zeit des letzten Ereignisses), gesehen (Kennungen der letzten Minute), geprueft, fehler. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const ABWEHR_ZENTRAL_TAKT = 20;          // Sekunden zwischen zwei Abrufen
const ABWEHR_ZENTRAL_PAUSE = 300;        // nach einem Fehler (Keycloak nicht erreichbar, Recht fehlt)
const ABWEHR_ZENTRAL_FENSTER = 600;      // Sekunden, in denen Fehlversuche einer Adresse zählen
const ABWEHR_ZENTRAL_NAMEN = 5;          // verschiedene unbekannte Namen von einer Adresse → Sperre
const ABWEHR_ZENTRAL_FEHLER = 20;        // Fehlversuche von einer Adresse → Sperre
const ABWEHR_ZENTRAL_MAX = 500;          // Ereignisse je Abruf
const ABWEHR_ZENTRAL_EINZELN = 25;       // Protokolleinträge je Abruf, weitere zusammengefasst
const ABWEHR_ZENTRAL_FEHLERTEXT = ['invalid_user_credentials' => 'Passwort oder Code falsch', 'user_not_found' => 'Benutzername unbekannt',
    'user_temporarily_disabled' => 'Konto nach Fehlversuchen gesperrt', 'user_disabled' => 'Konto deaktiviert', 'invalid_client_credentials' => 'Dienstkonto mit falschem Geheimnis'];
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
        $ab = max(min($bis - 60000, 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER)), 1000 * ($jetzt - 86400));
        $ereignisse = abwehr_zentral_lesen('events', $ab, ['LOGIN', 'LOGIN_ERROR', 'CLIENT_LOGIN_ERROR', 'UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL']);
        $verwaltung = abwehr_zentral_lesen('admin-events', $ab);
    } catch (KontenFehler $e) {
        with_lock('abwehr-zentral', fn() => store_write('abwehr-zentral', ['geprueft' => $jetzt, 'fehler' => $e->status === 503 ? 'recht' : 'aus'] + (store_read('abwehr-zentral') ?? [])));
        return;
    } finally { unset($GLOBALS['KONTEN_FRIST']); }

    // Unter der Sperre entscheiden, was neu ist – zwei gleichzeitige Abrufe tragen nichts doppelt ein
    $neu = with_lock('abwehr-zentral', function () use ($ereignisse, $verwaltung, $bis, $jetzt) {
        $d = store_read('abwehr-zentral') ?? [];
        $bis = max($bis, (int)($d['bis'] ?? 0));
        $gesehen = (array)($d['gesehen'] ?? []);
        $neu = ['e' => [], 'v' => []]; $letzte = $bis;
        foreach (['e' => $ereignisse, 'v' => $verwaltung] as $art => $liste) foreach ($liste as $x) {
            if ($x['time'] <= $bis - 60000 || isset($gesehen[$k = substr($x['id'], 0, 40)])) continue;
            $neu[$art][] = $x; $gesehen[$k] = $x['time']; $letzte = max($letzte, $x['time']);
        }
        $gesehen = array_filter($gesehen, fn($t) => $t > $letzte - 60000);
        if ($neu['e'] || $neu['v'] || ($d['fehler'] ?? 'x') !== '' || (int)($d['geprueft'] ?? 0) < $jetzt - 600)
            store_write('abwehr-zentral', ['bis' => $letzte, 'gesehen' => $gesehen, 'geprueft' => $jetzt, 'fehler' => '']);
        return $neu;
    });
    if ($neu['e']) abwehr_zentral_eintragen($neu['e'], $ereignisse, $jetzt);
    if ($neu['v']) abwehr_zentral_verwaltung($neu['v']);
}
/* Ereignisse ab $ab (Millisekunden), älteste zuerst; nur Felder, die gebraucht werden */
function abwehr_zentral_lesen(string $pfad, int $ab, array $arten = []): array
{
    $q = 'max=' . ABWEHR_ZENTRAL_MAX . '&dateFrom=' . $ab . implode('', array_map(fn($a) => '&type=' . $a, $arten));
    [$st, $j] = konten_api('GET', $pfad . '?' . $q);
    if ($st !== 200 || !is_array($j)) throw new KontenFehler('Ereignisse der zentralen Anmeldung nicht lesbar (' . $st . ').', 502);
    $out = [];
    foreach ($j as $x) {
        if (!is_array($x) || !is_int($x['time'] ?? null) || $x['time'] < $ab) continue;
        $wer = (array)($x['authDetails'] ?? []);
        $out[] = ['id' => (string)($x['id'] ?? $x['time']), 'time' => $x['time'], 'typ' => (string)($x['type'] ?? $x['operationType'] ?? ''), 'fehler' => (string)($x['error'] ?? ''), 'ip' => (string)($x['ipAddress'] ?? $wer['ipAddress'] ?? ''),
                  'uid' => (string)($x['userId'] ?? ''), 'name' => strtolower((string)($x['details']['username'] ?? '')), 'faktor' => (string)($x['details']['credential_type'] ?? ''),
                  'was' => (string)($x['resourceType'] ?? ''), 'realm' => (string)($x['realmId'] ?? ''), 'vonRealm' => (string)($wer['realmId'] ?? '')];
    }
    usort($out, fn($a, $b) => $a['time'] <=> $b['time']);
    return $out;
}
/* Neue Ereignisse der Mitarbeiter: Protokoll und Abwehrzentrale, danach Adressen bewerten ($fenster: alle geholten Ereignisse) */
function abwehr_zentral_eintragen(array $neu, array $fenster, int $jetzt): void
{
    $konten = [];
    foreach (users_load() as $u) { $konten['n:' . strtolower((string)$u['username'])] = $u; if (($u['oidcSub'] ?? '') !== '') $konten['s:' . $u['oidcSub']] = $u; }
    $konto = fn(array $x) => $konten['s:' . $x['uid']] ?? $konten['n:' . $x['name']] ?? null;
    $zeilen = []; $einzeln = 0; $rest = []; $adressen = [];
    foreach ($neu as $x) {
        $u = $konto($x);
        $wer = ['username' => $u['username'] ?? '', 'name' => $u['name'] ?? '', 'role' => $u['role'] ?? '', 'ip' => $x['ip']] + ($u ? ['id' => $u['id']] : []);
        $wann = intdiv($x['time'], 1000) < $jetzt - 120 ? ' (um ' . date('H:i', intdiv($x['time'], 1000)) . ' Uhr)' : '';   // Protokolleinträge tragen immer die Schreibzeit
        if (in_array($x['typ'], ['UPDATE_CREDENTIAL', 'REMOVE_CREDENTIAL'], true)) {
            $f = ABWEHR_ZENTRAL_FAKTOR[$x['faktor']] ?? 'Anmeldeverfahren';
            audit($f === 'Passwort' ? 'password' : 'twofa', 'Zentrale Anmeldung: ' . $f . ($x['typ'] === 'REMOVE_CREDENTIAL' ? ' entfernt' : ($f === 'Passwort' ? ' selbst geändert' : ' eingerichtet')) . $wann, [], $wer);
        }
        if (substr($x['typ'], -6) !== '_ERROR' || !isset(ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']])) continue;   // abgelaufene Seiten, Zurück-Knopf usw. sind keine Fehlversuche
        $text = ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']];
        $zeilen[] = ['a' => 'anmeldung', 'ip' => $x['ip'], 'q' => 'zentrale Anmeldung', 'x' => $text, 'n' => 1, 'u' => $wer['username'], 'ua' => '', 't' => min($jetzt, intdiv($x['time'], 1000))];
        if ($einzeln++ < ABWEHR_ZENTRAL_EINZELN) audit('login_fail', 'Zentrale Anmeldung fehlgeschlagen: ' . $text . $wann, [], $wer);
        else $rest[$x['ip']] = ($rest[$x['ip']] ?? 0) + 1;
        if ($x['ip'] !== '') $adressen[$x['ip']] = true;
    }
    if ($rest) audit('login_fail', 'Zentrale Anmeldung: ' . array_sum($rest) . ' weitere Fehlversuche von ' . count($rest) . (count($rest) === 1 ? ' Adresse' : ' Adressen'), [],
        ['username' => '', 'name' => '', 'role' => '', 'ip' => count($rest) === 1 ? (string)array_key_first($rest) : '']);
    if ($zeilen) abwehr_schreiben($zeilen);
    foreach (array_keys($adressen) as $ip) abwehr_zentral_adresse((string)$ip, $fenster, $konto, $jetzt);
}
/* Eine Adresse mit Fehlversuchen: sperren, wenn sie Namen oder Passwörter durchprobiert; melden, wenn danach eine Anmeldung gelang.
   Mit einer erfolgreichen Anmeldung im selben Zeitraum gilt die doppelte Grenze – hinter einer Adresse kann ein ganzes Büro sitzen. */
function abwehr_zentral_adresse(string $ip, array $fenster, callable $konto, int $jetzt): void
{
    $fehler = 0; $fremd = []; $drin = null;
    foreach ($fenster as $x) {
        if ($x['ip'] !== $ip || $x['time'] < 1000 * ($jetzt - ABWEHR_ZENTRAL_FENSTER)) continue;
        if ($x['typ'] === 'LOGIN') { $drin = $x + ['vorher' => $fehler]; continue; }
        if (!isset(ABWEHR_ZENTRAL_FEHLERTEXT[$x['fehler']])) continue;
        $fehler++;
        if ($x['fehler'] === 'user_not_found' && !$konto($x)) $fremd[$x['name']] = true;
    }
    $mal = ($drin ? 2 : 1) / (1 + (abwehr_lernt() ? abwehr_stufe() : 0));
    if (count($fremd) >= max(2, ABWEHR_ZENTRAL_NAMEN * $mal) || $fehler >= max(5, ABWEHR_ZENTRAL_FEHLER * $mal))
        fw_auto_sperren($ip, 'Ausprobieren von Zugängen an der zentralen Anmeldung', abwehr_verdacht($ip));
    if ($drin && $drin['vorher'] >= ABWEHR_ZENTRAL_FEHLER / 2 && ($u = $konto($drin)))
        abwehr_vorfall_eintragen(['art' => 'erraten:' . $u['username'], 'stufe' => 1, 'titel' => 'Anmeldung nach vielen Fehlversuchen: „' . $u['username'] . '“',
            'text' => $drin['vorher'] . ' Fehlversuche von derselben Adresse, danach erfolgreich angemeldet. Beim Mitarbeiter nachfragen; im Zweifel Sitzungen beenden und das Passwort neu setzen.', 'adr' => [fw_key($ip)]]);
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
    return $t ? ['ok', 'Fehlversuche, Passwörter und zweite Faktoren werden übernommen', $t] : ['warn', 'noch kein Abruf', null];
}
