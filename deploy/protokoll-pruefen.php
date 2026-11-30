<?php
/* Protokoll-Prüfung (Server-Werkzeug zu deploy/protokoll-pruefen.sh, Inhaber 30.11.2026): prüft die Verkettung aller
   aufbewahrten Monatsdokumente des Protokolls (protokoll/JJJJ-MM und kundenprotokoll/JJJJ-MM, lib/protokoll.php
   „Verkettung“) und vergleicht sie mit dem Stand, den der Server außerhalb der Anwendung aufbewahrt
   (sicherungen/protokoll-anker.json – für die Anwendung nicht erreichbar, Teil der externen Kopie der Datensicherung).

   Aufruf im Container, der alle Daten sieht:   php -- <pruefen|bestaetigen> '<bisheriger Stand als JSON oder leer>' < dieses Skript
   Ausgabe: erste Zeile „ZUSTAND <JSON>“ (neuer Stand für die Datei des Servers), danach der Befund in Klartext.
   Ende 0 = in Ordnung (auch mit Hinweisen), 1 = Abweichung.

   Stand: {"anker": {Dokument: Prüfsumme}, "bestaetigt": {Dokument: {"veraendert": n, "ohne": n, "luecken": n}}}
   – anker: jüngster Eintrag je Dokument, der sich nicht mehr ändert; er muss beim nächsten Lauf noch in der Kette stehen.
     Fehlt er, wurde die Kette davor neu berechnet (oder der Eintrag entfernt).
   – bestaetigt: Abweichungen, die der Inhaber gesehen und mit „bestaetigen“ hingenommen hat (z. B. nach einem Rückfall auf
     ein älteres Release, das Einträge ohne Prüfsumme schreibt). Gemeldet wird nur, was darüber hinausgeht.
   Ein Dokument mit Abweichung behält seinen alten Anker: die Meldung bleibt, bis sie bestätigt ist.

   Abweichung (Fehler): geänderter Eintrag, Eintrag ohne Prüfsumme mitten in der Kette, fehlende Einträge, fehlender Anker,
   fehlendes Monatsdokument. Hinweis: Lücken, die der Größenvermerk eines Dokuments an der Grenze erklärt (protokoll_kuerzen
   verwirft dann die ältesten Einträge – das ist vorgesehen und lässt sich von außen nicht von Löschen unterscheiden).
   Das Ergebnis steht im Dokument „protokoll-pruefung“ (Modul Sicherheit → Konfigurationsprüfung); eine Abweichung und eine
   Bestätigung stehen außerdem im Protokoll und lösen die Benachrichtigung „Sicherheitsereignisse“ aus.
   In Tests: WA_APP_DIR=<Kopie von app/> php deploy/protokoll-pruefen.php pruefen '<Stand>' */
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
const WA_API = true;
const WA_CLI = true;
ini_set('display_errors', '0');
date_default_timezone_set('Europe/Berlin');
$APP = getenv('WA_APP_DIR') ?: (is_file(__DIR__ . '/../app/api/lib/laden.php') ? __DIR__ . '/../app' : '/var/www/html');
require $APP . '/api/lib/laden.php';

$modus = (string)($argv[1] ?? 'pruefen');
if (!in_array($modus, ['pruefen', 'bestaetigen'], true)) { fwrite(STDERR, "Aufruf: pruefen|bestaetigen\n"); exit(2); }
$alt = json_decode((string)($argv[2] ?? ''), true);
$anker = is_array($alt['anker'] ?? null) ? $alt['anker'] : [];
$best = is_array($alt['bestaetigt'] ?? null) ? $alt['bestaetigt'] : [];
$erster = !is_array($alt);   // noch kein Stand auf dem Server: erster Lauf

$grenze = protokoll_grenze();
$namen = [];
foreach (['protokoll', 'kundenprotokoll'] as $art) foreach (store_names($art) as $n) if (preg_match('~^' . $art . '/(\d{4}-\d{2})$~D', (string)$n, $m) && $m[1] >= $grenze) $namen[] = (string)$n;
sort($namen);

$fehler = $hinweise = []; $neuAnker = $neuBest = []; $summe = ['dokumente' => 0, 'eintraege' => 0, 'verkettet' => 0];
foreach ($namen as $n) {
    $log = store_read($n);
    $r = protokoll_pruefen(is_array($log) ? $log : []);
    $summe['dokumente']++; $summe['eintraege'] += $r['eintraege']; $summe['verkettet'] += $r['verkettet'];
    $b = is_array($best[$n] ?? null) ? $best[$n] : [];
    $mehr = fn(string $k): int => max(0, $r[$k] - (int)($b[$k] ?? 0));
    $f = [];
    if ($mehr('veraendert')) $f[] = $mehr('veraendert') . ($mehr('veraendert') === 1 ? ' Eintrag' : ' Einträge') . ' nachträglich geändert';
    if ($mehr('ohne')) $f[] = $mehr('ohne') . ($mehr('ohne') === 1 ? ' Eintrag' : ' Einträge') . ' ohne Prüfsumme mitten in der Kette';
    $erklaert = $r['kuerzung'] && $r['luecken'] <= $r['gekuerzt'];
    if ($mehr('luecken')) {
        if ($erklaert) $hinweise[] = "$n: {$r['gekuerzt']} Einträge wegen der Größe entfernt ({$r['luecken']} Lücken in der Kette)";
        else $f[] = 'an ' . $mehr('luecken') . ($mehr('luecken') === 1 ? ' Stelle' : ' Stellen') . ' fehlen Einträge';
    }
    $a = (string)($anker[$n] ?? '');
    if ($a !== '' && !isset($r['marken'][$a])) {
        if ($r['kuerzung']) $hinweise[] = "$n: der verankerte Eintrag ist der Kürzung wegen der Größe zum Opfer gefallen – neu verankert";
        else $f[] = 'der verankerte Eintrag fehlt – die Kette wurde neu berechnet oder der Eintrag entfernt';
    }
    if ($f && $modus === 'pruefen') {
        $fehler[] = "$n: " . implode('; ', $f);
        if ($a !== '') $neuAnker[$n] = $a;                       // Meldung bleibt, bis sie bestätigt ist
        if ($b) $neuBest[$n] = $b;
        continue;
    }
    if ($r['anker'] !== '') $neuAnker[$n] = $r['anker']; elseif ($a !== '' && isset($r['marken'][$a])) $neuAnker[$n] = $a;
    $z = ['veraendert' => $r['veraendert'], 'ohne' => $r['ohne'], 'luecken' => $erklaert ? 0 : $r['luecken']];
    if ($modus !== 'bestaetigen') { if ($b) $neuBest[$n] = $b; }   // bestätigter Stand bleibt
    elseif (array_sum($z) > 0) $neuBest[$n] = $z;                     // jetzt bestätigt: was heute abweicht
}
// Verankerte Monatsdokumente, die es nicht mehr gibt: nur in Ordnung, wenn die Aufbewahrung sie entfernt hat
foreach ($anker as $n => $a) {
    if (in_array($n, $namen, true) || !preg_match('~^(?:kunden)?protokoll/(\d{4}-\d{2})$~D', (string)$n, $m) || $m[1] < $grenze) continue;
    if ($modus === 'pruefen') { $fehler[] = "$n: das Monatsdokument fehlt"; $neuAnker[$n] = $a; }
}

$ok = !$fehler;
if ($ok) $text = $summe['verkettet'] . ' von ' . $summe['eintraege'] . ' Einträgen in ' . $summe['dokumente'] . ($summe['dokumente'] === 1 ? ' Monat' : ' Monaten') . ' verkettet, keine Abweichung'
    . ($erster ? ' (erster Lauf: Anker gesetzt)' : '') . ($modus === 'bestaetigen' ? ' – Stand bestätigt' : '');
else $text = count($fehler) . (count($fehler) === 1 ? ' Monatsdokument' : ' Monatsdokumente') . ' mit Abweichung: ' . implode(' | ', $fehler);
$kuerzen = fn(array $l): array => array_slice(array_map(fn($s) => mb_substr((string)$s, 0, 300), $l), 0, 20);
store_write('protokoll-pruefung', ['t' => now(), 'ok' => $ok, 'text' => mb_substr($text, 0, 1000), 'fehler' => $kuerzen($fehler), 'hinweise' => $kuerzen($hinweise)] + $summe);
// Abweichung und Bestätigung gehören selbst ins Protokoll (und lösen die Benachrichtigung „Sicherheitsereignisse“ aus)
$wer = ['username' => 'system', 'name' => 'Protokoll-Prüfung (Server)', 'role' => ''];
if (!$ok) audit('protokoll_pruefung', 'Protokoll-Prüfung: ' . $text, [], $wer);
elseif ($modus === 'bestaetigen' && $neuBest) audit('protokoll_pruefung', 'Protokoll-Prüfung: Abweichungen auf dem Server bestätigt (' . implode(', ', array_keys($neuBest)) . ')', [], $wer);

echo 'ZUSTAND ', json_encode(['t' => now(), 'anker' => (object)$neuAnker, 'bestaetigt' => (object)$neuBest], JSON_UNESCAPED_SLASHES), "\n";
echo 'Protokoll-Prüfung: ', $text, "\n";
foreach ($hinweise as $h) echo 'Hinweis: ', $h, "\n";
if (!$ok) echo "Ansehen: Verwaltung → Protokoll. Ist die Abweichung erklärt: sh deploy/protokoll-pruefen.sh bestaetigen\n";
exit($ok ? 0 : 1);
