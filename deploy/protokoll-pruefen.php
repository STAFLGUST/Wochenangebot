<?php
/* Protokoll-Prüfung, Teil im Container (Server-Werkzeug zu deploy/protokoll-pruefen.sh, Inhaber 30.11.2026).
   Dieser Teil liest nur aus bzw. trägt das Ergebnis ein – verglichen wird außerhalb des Containers
   (deploy/protokoll_pruefen.py, dort stehen die Regeln), gegen den Stand in sicherungen/, den die Anwendung nicht erreicht.

     php -- abdruck < dieses Skript
         gibt für jedes Monatsdokument des Protokolls (protokoll/JJJJ-MM, kundenprotokoll/JJJJ-MM) je Eintrag eine Zeile aus:
           K <höchstens Einträge> <höchstens Bytes> <Monate Aufbewahrung>     Grenzen aus lib/protokoll.php
           D <Dokument> <Einträge> <Bytes wie in protokoll_kuerzen>            dann je Eintrag in der Reihenfolge des Dokuments:
           E <Abdruck> <Zeit> <Art>     Abdruck = SHA-256 (128 Bit) über den ganzen Eintrag; Zeit = Sekunden seit 1970, 0 wenn
                                        sie nicht genau die Form von now() hat (strtotime läse auch „next month …“);
                                        Art = K Kundenanmeldung, P Kunden-Passwort, S sonst (Reihenfolge, in der das Kürzen
                                        verwirft, protokoll_verwerfen) oder V Größenvermerk (wird fortgeschrieben, ohne Abdruck)
           X <Dokument>                 nicht lesbar, kein Array oder zu groß (vor dem Lesen geprüft – ein übergroßes
                                        Dokument endete sonst im Speicherabbruch und die ganze Prüfung wäre blind)
           Z <Zahl>                     Dokumente künftiger Monate
           ENDE                         nur damit gilt die Ausgabe als vollständig
     php -- melden <ok|gekuerzt|abweichung|fehler> <Protokoll 0|1> <Text> < dieses Skript
         schreibt das Ergebnis ins Dokument „protokoll-pruefung“ (Modul Sicherheit → Konfigurationsprüfung,
         protokoll_pruefung_stand) und – wenn verlangt – als Vorgang protokoll_pruefung ins Protokoll (löst die
         Benachrichtigung „Sicherheitsereignisse“ aus).

   Der Abdruck geht über serialize(), nicht über JSON: das gelingt für jeden gelesenen Wert (auch INF aus „1e999“) und hängt
   nicht davon ab, wie das Dokument gespeichert ist. Ein Größenvermerk gilt nur in genau der Form, die protokoll_kuerzen()
   schreibt (der Test hält beide zusammen); alles andere ist ein gewöhnlicher Eintrag.
   In Tests: WA_APP_DIR=<Kopie von app/> php deploy/protokoll-pruefen.php abdruck */
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
const WA_API = true;
const WA_CLI = true;
ini_set('display_errors', '0');
date_default_timezone_set('Europe/Berlin');
$APP = getenv('WA_APP_DIR') ?: (is_file(__DIR__ . '/../app/api/lib/laden.php') ? __DIR__ . '/../app' : '/var/www/html');
require $APP . '/api/lib/laden.php';

const PP_MAX_EINTRAEGE = 60000;   // je Dokument (das Dreifache der Grenze des Protokolls): mehr wird nicht ausgegeben

/* Gespeicherte Größe über dem Vierfachen der Grenze des Protokolls? Ohne das Dokument zu lesen (beide Speicherarten). */
function pp_zu_gross(string $n): bool
{
    if (!store_sql($n)) return (int)@filesize(store_path($n)) > 4 * PROTOKOLL_BYTES_MAX;
    $q = store_db(store_bereich($n))->prepare('SELECT length(CAST(payload AS BLOB)) FROM documents WHERE name = ?');
    $q->execute([$n]);
    return (int)$q->fetchColumn() > 4 * PROTOKOLL_BYTES_MAX;
}

function pp_vermerk($e): bool
{
    if (!is_array($e) || array_keys($e) !== ['t', 'u', 'n', 'r', 'ip', 'a', 'weg', 's'] || $e['a'] !== 'protokoll_groesse') return false;
    if ($e['u'] !== 'system' || $e['n'] !== 'System' || $e['r'] !== '' || $e['ip'] !== '' || !is_int($e['weg']) || $e['weg'] < 1 || !is_string($e['s'])) return false;
    return (bool)preg_match('~^Protokoll: ' . $e['weg'] . ' ältere Einträge dieses Monats wegen der Größe entfernt \(höchstens \d+ Einträge und \d+ MiB\)$~Du', $e['s']);
}

$modus = (string)($argv[1] ?? '');
if ($modus === 'abdruck') {
    $jetzt = time();
    $grenze = protokoll_grenze($jetzt);
    $bis = gmdate('Y-m', $jetzt + 3600);
    echo 'K ', PROTOKOLL_EINTRAEGE_MAX, ' ', PROTOKOLL_BYTES_MAX, ' ', PROTOKOLL_MONATE, "\n";
    $kuenftig = 0;
    foreach (['protokoll', 'kundenprotokoll'] as $art) {
        $namen = store_names($art);
        sort($namen);
        foreach ($namen as $n) {
            if (!preg_match('~^' . $art . '/(\d{4}-\d{2})$~D', (string)$n, $m) || $m[1] < $grenze) continue;   // Abgelaufenes räumt audit() ab
            if ($m[1] > $bis) { $kuenftig++; continue; }
            try { $log = pp_zu_gross($n) ? null : store_read($n); } catch (Throwable $x) { $log = null; }
            if (!is_array($log) || !array_is_list($log) || count($log) > PP_MAX_EINTRAEGE) { echo "X $n\n"; continue; }
            $zeilen = '';
            foreach ($log as $e) {
                if (pp_vermerk($e)) { $zeilen .= "E - 0 V\n"; continue; }
                $t = is_array($e) && is_string($e['t'] ?? null) && preg_match('~^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$~D', $e['t']) ? (int)strtotime($e['t']) : 0;
                $a = is_array($e) ? ($e['a'] ?? '') : '';
                $zeilen .= 'E ' . substr(hash('sha256', serialize($e)), 0, 32) . ' ' . max(0, $t) . ' ' . ($a === 'kunde_login' ? 'K' : ($a === 'kunde_password' ? 'P' : 'S')) . "\n";
            }
            echo "D $n ", count($log), ' ', strlen((string)json_encode($log, JSON_PARTIAL_OUTPUT_ON_ERROR)), "\n", $zeilen;
        }
    }
    if ($kuenftig) echo "Z $kuenftig\n";
    echo "ENDE\n";
    exit(0);
}
if ($modus === 'melden') {
    $stufe = in_array($argv[2] ?? '', ['ok', 'gekuerzt', 'abweichung', 'fehler'], true) ? $argv[2] : 'fehler';
    $text = mb_substr((string)($argv[4] ?? ''), 0, 1500);
    try {
        store_write('protokoll-pruefung', ['t' => now(), 'stufe' => $stufe, 'text' => $text]);
        if (($argv[3] ?? '') === '1') audit('protokoll_pruefung', 'Protokoll-Prüfung: ' . $text, [], ['username' => 'system', 'name' => 'Protokoll-Prüfung (Server)', 'role' => '']);
    } catch (Throwable $x) { fwrite(STDERR, "Ergebnis ließ sich nicht eintragen\n"); exit(1); }
    exit(0);
}
fwrite(STDERR, "Aufruf: abdruck | melden <ok|gekuerzt|abweichung|fehler> <0|1> <Text>\n");
exit(2);
