<?php
declare(strict_types=1);
/* Server im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 12): Der Server meldet alle fünf
   Minuten, was an ihm selbst geschieht (deploy/server-ereignisse.sh, dort steht die Form der Zeilen in server_ereignisse.py).
   Hier wird jede Zeile geprüft, in die Abwehrzentrale eingetragen (Gruppe „server“) und bewertet. Die Meldung kommt über die
   Standardeingabe der Kommandozeile; einen Weg über das Web gibt es nicht.

   Ins Protokoll kommt nur Seltenes, jeweils als Vorfall: SSH-Anmeldung aus einem neuen Netz, Absturz eines Containers, fast volle
   Platte, neue Warnung der Serverprüfung. Fehlversuche und verworfene Verbindungen kann jeder im Internet auslösen; sie werden
   nur gezählt, sperren niemanden und ändern die Abwehrstufe nicht.

   Dokument „server-lage“ (intern): t (letzte Meldung), quellen, platte, neustart, geprueft und warnungen (Serverprüfung), raten
   (Adressen der letzten SSH-Fehlversuche), ungueltig (verworfene Zeilen), gesehen {Netz oder Anlass: zuletzt}. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php bzw. lib/serverwerkzeug.php nutzbar

const SERVER_BEFEHL = 'sh /opt/wochenangebot/deploy/server-ereignisse.sh ';
const SERVER_STUMM = 1800;            // Sekunden ohne Meldung, bis die Quelle gelb wird
const SERVER_PLATTE = 10;             // Prozent frei, darunter ein Vorfall
const SERVER_BYTES_MAX = 65536;       // je Meldung
const SERVER_ZEILE_MAX = 1000;        // Bytes je Zeile
const SERVER_GESEHEN_MAX = 500;
/* Zeilen einer Meldung: Wort => [höchstens so oft, Form der Angaben]. Alles andere wird verworfen und gezählt. */
const SERVER_ZEILEN = [
    'quelle'     => [3, '/^(journal|docker|netzsperre) (ok|fehlt|an|beobachten|aus)$/D'],
    'ssh'        => [50, '/^(\d{1,10}) ([A-Za-z0-9_.?-]{1,32}) ([0-9a-f.:]{2,45}) ([a-z0-9\/-]{1,40}) (\d{1,6})$/D'],
    'sshfehler'  => [11, '/^(\d{1,6}) ([0-9a-f.:]{2,45}|-)$/D'],
    'sudofehler' => [1, '/^(\d{1,6})$/D'],
    'verworfen'  => [1, '/^(\d{1,12})$/D'],
    'container'  => [30, '/^([A-Za-z0-9_.?-]{1,60}) (\d{1,6}) (\d{1,3}|-) ([01])$/D'],
    'platte'     => [1, '/^(\d{1,2}|100) (\d{1,7})$/D'],
    'neustart'   => [1, '/^([01])$/D'],
    'pruefung'   => [1, '/^(\d{1,4})$/D'],
    'warnung'    => [20, '/^([^\p{C}\p{Zl}\p{Zp}]{1,200})$/Du'],
];

/* Meldung prüfen: {Wort: [Angaben je Zeile], ungueltig: Zahl der verworfenen Zeilen} oder null, wenn sie unvollständig ist */
function server_meldung_lesen(string $roh, int $jetzt): ?array
{
    $zeilen = explode("\n", rtrim($roh, "\n"));
    if (strlen($roh) > SERVER_BYTES_MAX || array_pop($zeilen) !== 'ende') return null;
    $m = array_fill_keys(array_keys(SERVER_ZEILEN), []) + ['ungueltig' => 0];
    foreach ($zeilen as $z) {
        [$wort, $rest] = explode(' ', $z, 2) + ['', ''];
        [$max, $form] = SERVER_ZEILEN[$wort] ?? [0, ''];
        $ok = strlen($z) <= SERVER_ZEILE_MAX && $max > count($m[$wort] ?? []) && preg_match($form, $rest, $w);
        if ($ok && $wort === 'ssh') $ok = filter_var($w[3], FILTER_VALIDATE_IP) && $w[1] > $jetzt - ABWEHR_TAGE * 86400 && $w[1] <= $jetzt + 120;
        if ($ok && $wort === 'sshfehler') $ok = $w[2] === '-' || filter_var($w[2], FILTER_VALIDATE_IP);
        if ($ok) $m[$wort][] = array_slice($w, 1); else $m['ungueltig']++;
    }
    return $m;
}

/* Geprüfte Meldung eintragen. Die Lage kommt zuletzt: Bricht der Lauf vorher ab, meldet der Server dasselbe noch einmal, und
   abwehr_vorfall() führt den Vorfall fort, statt ihn doppelt ins Protokoll zu schreiben. */
function server_meldung_eintragen(array $m, int $jetzt): void
{
    $l = server_lage();
    $abwehr = abwehr_lage();
    $zeilen = $vorfaelle = $raten = [];
    $zeile = function (string $art, int $n, string $text = '', string $ip = '', ?int $t = null) use (&$zeilen, $jetzt) {
        if ($n > 0) $zeilen[] = ['a' => $art, 'ip' => $ip, 'q' => '', 'x' => $text, 'n' => min(1000000, $n), 'u' => '', 'ua' => '', 't' => $t ?? $jetzt];
    };
    foreach ($m['sshfehler'] as [$n, $ip]) if ($ip !== '-') $raten[$ip] = (int)$n;
    $zeile('ssh_fehler', (int)array_sum(array_column($m['sshfehler'], 0)));
    $zeile('sudo_fehler', (int)($m['sudofehler'][0][0] ?? 0));
    $zeile('netzsperre', (int)($m['verworfen'][0][0] ?? 0));
    foreach ($m['ssh'] as [$t, $wer, $ip, $wie, $n]) {
        $t = min((int)$t, $jetzt);
        $womit = ['publickey' => 'Schlüssel', 'password' => 'Passwort'][$wie] ?? $wie;
        $zeile('ssh', (int)$n, $wer . ' mit ' . $womit, $ip, $t);
        $netz = abwehr_netz(fw_key($ip));
        if (!server_neu($l, 'netz:' . $netz, 365, $jetzt)) continue;
        $vorher = $raten[$ip] ?? 0;
        $vorfaelle[] = ['art' => 'ssh:' . $netz, 'stufe' => $vorher ? 2 : 1, 'titel' => 'SSH-Anmeldung am Server aus einem neuen Netz', 'adr' => [$ip],
            'text' => '„' . $wer . '“ mit ' . $womit . ' von ' . $ip . ' am ' . date('d.m. \u\m H:i', $t) . ' Uhr' . ($vorher ? ', dazu ' . server_zahl($vorher, 'Fehlversuch', 'Fehlversuche') . ' von dort' : '')
                . '. Waren Sie das nicht, sofort den Notfall auslösen und den Server prüfen.'];
    }
    foreach ($m['container'] as [$name, $n, $code, $speicher]) {
        $was = array_filter([(int)$n ? server_zahl((int)$n, 'Neustart', 'Neustarts') : '', $code !== '-' ? 'Ausgangscode ' . $code : '', $speicher ? 'Speicher reichte nicht' : '']);
        $zeile('container', max(1, (int)$n), $name . ': ' . implode(', ', $was));
        $art = 'container:' . $name;
        if ($speicher || $n >= abwehr_faktor($abwehr, $art)) $vorfaelle[] = ['art' => $art, 'stufe' => $speicher || $n >= 3 ? 2 : 1, 'titel' => 'Container „' . $name . '“ abgestürzt', 'adr' => [],
            'text' => implode(', ', $was) . '. Ansehen auf dem Server: docker logs --tail 50 ' . $name];
    }
    $platte = $m['platte'] ? array_map('intval', $m['platte'][0]) : null;
    if ($platte && $platte[0] < SERVER_PLATTE / abwehr_faktor($abwehr, 'platte') && server_neu($l, 'platte', 1, $jetzt)) $vorfaelle[] = ['art' => 'platte', 'stufe' => 2,
        'titel' => 'Platte des Servers fast voll', 'adr' => [], 'text' => 'Noch ' . $platte[0] . ' % frei (' . $platte[1] . ' GB). Ist sie voll, wird nichts mehr gespeichert und nicht mehr gesichert. Übersicht auf dem Server: sh deploy/speicher.sh'];
    if ($m['pruefung']) {
        $l['geprueft'] = $jetzt; $l['warnungen'] = array_column($m['warnung'], 0);
        // Zahlen zählen nicht: „3 Updates warten“ ist morgen mit 4 keine neue Warnung
        $neu = array_values(array_filter($l['warnungen'], function ($w) use (&$l, $jetzt) { return server_neu($l, 'warnung:' . preg_replace('/\d+/', '#', $w), 30, $jetzt); }));
        if ($neu) $vorfaelle[] = ['art' => 'pruefung:' . substr(hash('sha256', implode("\n", $neu)), 0, 8), 'stufe' => 1, 'titel' => 'Serverprüfung: ' . server_zahl(count($neu), 'neue Warnung', 'neue Warnungen'), 'adr' => [],
            'text' => mb_substr(implode(' · ', $neu), 0, 600) . '. Alle Angaben auf dem Server: sh deploy/server-pruefen.sh'];
    }
    if ($zeilen) abwehr_schreiben($zeilen);
    foreach (array_slice($vorfaelle, 0, ABWEHR_NEU_MAX) as $x) abwehr_vorfall_eintragen($x);
    if (count($vorfaelle) > ABWEHR_NEU_MAX) abwehr_vorfall_eintragen(['art' => 'server-viele', 'stufe' => 2, 'titel' => 'Sehr viele Vorfälle am Server auf einmal', 'adr' => [],
        'text' => (count($vorfaelle) - ABWEHR_NEU_MAX) . ' weitere in derselben Meldung. Einzeln stehen sie unter „Ereignisse“, Art „Abwehr“.']);
    arsort($l['gesehen']);
    $l['gesehen'] = array_slice(array_filter($l['gesehen'], fn($t) => $t > $jetzt - 365 * 86400), 0, SERVER_GESEHEN_MAX, true);
    $l = ['t' => $jetzt, 'quellen' => array_column($m['quelle'], 1, 0), 'platte' => $platte, 'neustart' => ($m['neustart'][0][0] ?? '0') === '1', 'ungueltig' => $m['ungueltig']]
       + ($raten ? ['raten' => $raten] : []) + $l;
    with_lock('server-lage', fn() => store_write('server-lage', $l));
}
/* Zum ersten Mal gesehen – oder nach mehr als $tage Tagen wieder? Wer dauerhaft da ist, meldet sich so nur einmal. */
function server_neu(array &$l, string $was, int $tage, int $jetzt): bool
{
    $neu = ($l['gesehen'][$was] ?? 0) < $jetzt - $tage * 86400;
    $l['gesehen'][$was] = $jetzt;
    return $neu;
}
function server_lage(): array { return (store_read('server-lage') ?? []) + ['gesehen' => []]; }
function server_zahl(int $n, string $eins, string $viele): string { return number_format($n, 0, ',', '.') . ' ' . ($n === 1 ? $eins : $viele); }

/* Aufruf vom Server (deploy/server-ereignisse.sh): „melden“ liest die Meldung von der Standardeingabe, „aus“ vergisst den Server.
   Ergebnis ist der Rückgabewert des Prozesses; nur bei 0 gilt die Meldung dort als angenommen. */
function server_werkzeug(string $modus): int
{
    if ($modus === 'melden') {
        $m = server_meldung_lesen((string)stream_get_contents(STDIN, SERVER_BYTES_MAX + 1), time());
        if (!$m) { echo 'Meldung unvollständig – nichts übernommen.'; return 1; }
        server_meldung_eintragen($m, time());
        echo 'Gemeldet.' . ($m['ungueltig'] ? ' Verworfen: ' . server_zahl($m['ungueltig'], 'Zeile', 'Zeilen') . '.' : '');
        return 0;
    }
    if ($modus !== 'aus') { echo 'Unbekannter Aufruf.'; return 2; }
    if (store_read('server-lage')) {
        with_lock('server-lage', fn() => store_delete('server-lage'));
        werkzeug_vermerk('security', 'Server-Ereignisse ausgeschaltet: Der Server meldet sich nicht mehr im Sicherheitszentrum');
    }
    echo 'Server-Ereignisse ausgeschaltet.';
    return 0;
}

/* Karte „Server“ im Reiter „Abwehr“: {stufe, wert, zeilen[{stufe, text}], befehl}. $stunden: Zähler aus abwehr_stunden() */
function server_karte(array $stunden): array
{
    $l = server_lage();
    if (empty($l['t'])) return ['stufe' => 'info', 'wert' => 'noch nicht eingerichtet', 'befehl' => SERVER_BEFEHL . 'einrichten',
        'zeilen' => [['stufe' => 'info', 'text' => 'SSH-Anmeldungen, Abstürze und Zustand des Servers fehlen hier noch. Einmal in der Serverkonsole ausführen:']]];
    $n = fn(string $art): int => (int)array_sum(array_map(fn($t, $x) => $t > time() - 86400 ? ($x[$art] ?? 0) : 0, array_keys($stunden), $stunden));
    $z = [];
    if ($l['t'] < time() - SERVER_STUMM) $z[] = ['warn', 'Keine Meldung seit ' . date('d.m., H:i', $l['t']) . ' Uhr. Die Angaben darunter sind so alt.'];
    if ($l['platte']) $z[] = [$l['platte'][0] < SERVER_PLATTE ? 'bad' : 'ok', 'Platte: ' . $l['platte'][0] . ' % frei (' . number_format($l['platte'][1], 0, ',', '.') . ' GB)'];
    if ($l['neustart']) $z[] = ['warn', 'Neustart nötig, sonst wirkt ein eingespieltes Update nicht'];
    foreach ($l['warnungen'] ?? [] as $w) $z[] = ['warn', $w];
    if (isset($l['geprueft'])) $z[] = ['ok', 'Serverprüfung am ' . date('d.m., H:i', $l['geprueft']) . ' Uhr' . ($l['warnungen'] ? '' : ': keine Warnung')];
    $z[] = ['ok', '24 Stunden: ' . server_zahl($n('ssh'), 'SSH-Anmeldung', 'SSH-Anmeldungen') . ', ' . server_zahl($n('ssh_fehler'), 'Fehlversuch', 'Fehlversuche')
        . ($n('ssh_fehler') && !empty($l['raten']) ? ' (zuletzt vor allem von ' . array_search(max($l['raten']), $l['raten'], true) . ')' : '')
        . ($n('sudo_fehler') ? ', ' . $n('sudo_fehler') . ' mit sudo' : '') . ($n('container') ? ', ' . server_zahl($n('container'), 'Absturz', 'Abstürze') : '')];
    if (($l['quellen']['netzsperre'] ?? 'aus') !== 'aus') $z[] = ['ok', 'Netzsperre: ' . server_zahl($n('netzsperre'), 'fremde Verbindung', 'fremde Verbindungen') . ($l['quellen']['netzsperre'] === 'an' ? ' verworfen' : ' gezählt, nicht verworfen')];
    $offen = array_filter(array_column($z, 0), fn($s) => $s !== 'ok');
    return ['stufe' => in_array('bad', $offen, true) ? 'bad' : ($offen ? 'warn' : 'ok'), 'wert' => $offen ? server_zahl(count($offen), 'Hinweis', 'Hinweise') : 'in Ordnung', 'befehl' => '',
            'zeilen' => array_map(fn($x) => ['stufe' => $x[0], 'text' => $x[1]], $z)];
}
/* Stand für „Was hier zusammenläuft“: [Stufe, Text, Zeit] – hier zählt nur, ob die Meldungen ankommen */
function server_quelle(): array
{
    $l = server_lage();
    if (empty($l['t'])) return ['info', 'noch nicht eingerichtet: ' . SERVER_BEFEHL . 'einrichten', null];
    if ($l['t'] < time() - SERVER_STUMM) return ['warn', 'stumm. Auf dem Server nachsehen: ' . SERVER_BEFEHL . 'status', $l['t']];
    $fehlt = array_keys(array_intersect_key(['journal' => 1, 'docker' => 1], array_filter($l['quellen'], fn($x) => $x === 'fehlt')));
    if ($fehlt) return ['warn', implode(' und ', array_map(fn($x) => ['journal' => 'Journal', 'docker' => 'Docker'][$x], $fehlt)) . ' auf dem Server nicht lesbar', $l['t']];
    if ($l['ungueltig']) return ['warn', server_zahl($l['ungueltig'], 'Zeile', 'Zeilen') . ' der letzten Meldung verworfen', $l['t']];
    return ['ok', 'meldet sich alle fünf Minuten', $l['t']];
}
