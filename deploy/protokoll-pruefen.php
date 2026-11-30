<?php
/* Protokoll-Prüfung (Server-Werkzeug zu deploy/protokoll-pruefen.sh, Inhaber 30.11.2026): Ist das Protokoll seit dem letzten
   Lauf nachträglich geändert worden? Geprüft werden alle aufbewahrten Monatsdokumente (protokoll/JJJJ-MM und
   kundenprotokoll/JJJJ-MM) gegen den Stand, den der Server außerhalb der Anwendung aufbewahrt (sicherungen/protokoll-anker.json –
   für die Anwendung nicht erreichbar, Teil der externen Kopie der Datensicherung).

   Aufruf im Container, der alle Daten sieht:   php -- <pruefen|bestaetigen> '<bisheriger Stand als JSON oder leer>' < dieses Skript
   Ausgabe: erste Zeile „ZUSTAND <JSON>“ (neuer Stand für die Datei des Servers), danach der Befund in Klartext.
   Ende 0 = keine Abweichung (auch mit Hinweis), 1 = Abweichung.

   Grundsatz: Nichts, was im Dokument selbst steht, gilt als Beleg – wer die Daten schreiben kann, kann Prüfsummen neu berechnen
   und einen Größenvermerk fälschen. Maßgeblich ist allein der Vergleich mit dem Stand vom letzten Lauf:

   Abgeschlossene Monate ändern sich nie mehr (audit() schreibt nur in den laufenden Monat). Der Stand hält den Abdruck des
   ganzen Dokuments ({"zu": SHA-256}); jede Änderung, auch an Einträgen von vor der Verkettung, ist eine Abweichung.

   Der laufende Monat wächst, sein letzter Eintrag wird bis 30 Minuten lang zusammengefasst, und an der Größengrenze verwirft
   protokoll_kuerzen() Einträge. Der Stand hält deshalb ({"t","fn","fd","h","ht","n","l","weg","gross"}):
   – fn/fd: festgeschriebener Anfang (Zahl und Abdruck): Einträge von vor der Verkettung bzw. alles, was „bestaetigen“
     hingenommen hat. Er muss unverändert sein.
   – h/ht: Anker = jüngster fester Eintrag der Kette (älter als PP_FEST, gültige Prüfsumme, keiner von denen, die das Kürzen
     zuerst verwirft). Er muss noch da sein – sonst wurde die Kette neu berechnet. Hinnehmbar nur, wenn auch alles Ältere
     fort ist (das Kürzen verwirft ihn als Letzten).
   – n: Zahl der festen Einträge der Kette. Mehr als damals = eingeschoben; weniger = entfernt.
   – l: Zahl der Lücken (Eintrag hängt nicht an seinem Vorgänger). Neue Lücken darf es nur geben, wo Einträge fehlen –
     eine Lücke bei gleicher Zahl heißt: geändert und neu gesiegelt.
   – weg/gross: Stand des Größenvermerks und ob das Dokument an einer der Grenzen stand.
   Dazu ohne Stand prüfbar: jede Prüfsumme passt zum Inhalt; kein Eintrag ohne Prüfsumme hinter dem festgeschriebenen Anfang.

   Entfernte Einträge: Kürzen wegen der Größe ist vorgesehen, sieht von außen aber aus wie Löschen. Es ist deshalb nie „in
   Ordnung“: Hinweis (Warnung in der Konfigurationsprüfung, Benachrichtigung), wenn der Größenvermerk um mindestens so viel
   gewachsen ist und das Dokument jetzt oder beim letzten Lauf an einer Grenze stand – sonst Abweichung.

   Ein Dokument mit Abweichung behält seinen alten Stand: die Meldung bleibt, bis „bestaetigen“ sie hinnimmt (dann gilt alles
   Feste als gesehen und wird festgeschrieben). Das Ergebnis steht im Dokument „protokoll-pruefung“ (Modul Sicherheit →
   Konfigurationsprüfung) und – bei Abweichung, Hinweis und Bestätigung – im Protokoll (löst „Sicherheitsereignisse“ aus).
   Beides liegt in den Daten der Anwendung; maßgeblich ist die Ausgabe dieses Laufs, die das Hüllskript für root ablegt.
   In Tests: WA_APP_DIR=<Kopie von app/> php deploy/protokoll-pruefen.php pruefen '<Stand>' */
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
const WA_API = true;
const WA_CLI = true;
ini_set('display_errors', '0');
date_default_timezone_set('Europe/Berlin');
$APP = getenv('WA_APP_DIR') ?: (is_file(__DIR__ . '/../app/api/lib/laden.php') ? __DIR__ . '/../app' : '/var/www/html');
require $APP . '/api/lib/laden.php';

const PP_FEST = 3600;   // Sekunden: so alt, und ein Eintrag ändert sich nicht mehr (zusammengefasst wird bis 1800 s) – mit Abstand

function pp_abdruck(array $eintraege): string { return hash('sha256', (string)json_encode(array_values($eintraege), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)); }
function pp_zeit(array $e): int { return (int)strtotime((string)($e['t'] ?? '')); }
function pp_anfang(array $E): int { $n = 0; while ($n < count($E) && !isset($E[$n]['h'])) $n++; return $n; }   // Einträge von vor der Verkettung
function pp_mz(int $n, string $ein, string $viele): string { return $n . ' ' . ($n === 1 ? $ein : $viele); }

/* Kette hinter dem festgeschriebenen Anfang: Zahlen für das Urteil. $seit = Zeit des letzten Laufs (0 = keiner) */
function pp_kette(array $E, int $fn, int $jetzt, int $seit): array
{
    $r = ['veraendert' => 0, 'ohne' => 0, 'luecken' => 0, 'fest' => 0, 'damals' => 0, 'h' => '', 'ht' => 0, 'marken' => []];
    $vor = null;
    foreach (array_slice($E, $fn) as $e) {
        if (!isset($e['h'])) { $r['ohne']++; continue; }
        $ok = hash_equals(protokoll_pruefsumme($e), (string)$e['h']);
        if (!$ok) $r['veraendert']++;
        $p = (string)($e['p'] ?? '');
        if ($vor === null ? ($fn === 0 && $p !== '') : $p !== (string)$vor['h']) $r['luecken']++;
        $vor = $e;
        if ($ok) $r['marken'][(string)$e['h']] = true;
        $t = pp_zeit($e);
        if ($t <= $jetzt - PP_FEST) {
            $r['fest']++;
            if ($ok && !in_array($e['a'] ?? '', ['kunde_login', 'kunde_password'], true)) { $r['h'] = (string)$e['h']; $r['ht'] = $t; }
        }
        if ($seit && $t <= $seit - PP_FEST) $r['damals']++;
    }
    return $r;
}

/* Ein Monatsdokument gegen seinen Stand prüfen → [Fehler, Hinweise, neuer Stand oder null] */
function pp_dokument(array $log, ?array $s, int $jetzt, bool $zu, bool $bestaetigen): array
{
    $f = $h = [];
    if (isset($s['zu'])) {   // abgeschlossener Monat: nur noch der Abdruck des Ganzen
        if (!hash_equals((string)$s['zu'], pp_abdruck($log))) $f[] = 'abgeschlossener Monat nachträglich verändert';
        return [$f, $h, $f && !$bestaetigen ? $s : ['zu' => pp_abdruck($log)]];
    }
    $E = []; $weg = 0;
    foreach ($log as $e) {
        if (is_array($e) && ($e['a'] ?? '') === 'protokoll_groesse' && !isset($e['h'])) { $weg += max(0, (int)($e['weg'] ?? 0)); continue; }   // Größenvermerk: nicht Teil der Kette
        $E[] = is_array($e) ? $e : ['?' => $e];
    }
    $gross = count($log) >= PROTOKOLL_EINTRAEGE_MAX / 2 || strlen((string)json_encode($log)) >= PROTOKOLL_BYTES_MAX / 2;
    $erst = $s === null;
    $dweg = $erst ? $weg : $weg - (int)($s['weg'] ?? 0);
    $anfangGekuerzt = false;
    if ($erst) $fn = pp_anfang($E);
    else {
        $fn = max(0, (int)($s['fn'] ?? 0));
        if ($fn > count($E) || !hash_equals((string)($s['fd'] ?? ''), pp_abdruck(array_slice($E, 0, $fn)))) {
            // Einzeln prüfbar ist der festgeschriebene Anfang nicht (nur ein Abdruck): mit gewachsenem Größenvermerk Kürzung, sonst Abweichung
            if ($dweg > 0) $anfangGekuerzt = true; else $f[] = 'festgeschriebene Einträge am Anfang geändert, entfernt oder eingeschoben';
            $fn = pp_anfang($E);
        }
    }
    $k = pp_kette($E, $fn, $jetzt, $erst ? 0 : (int)($s['t'] ?? 0));
    if ($k['veraendert']) $f[] = pp_mz($k['veraendert'], 'Eintrag', 'Einträge') . ' nachträglich geändert (Prüfsumme passt nicht zum Inhalt)';
    if ($k['ohne']) $f[] = pp_mz($k['ohne'], 'Eintrag', 'Einträge') . ' ohne Prüfsumme mitten in der Kette';
    $entfernt = 0;
    if ($erst) {
        // erster Blick auf das Dokument: Lücken lassen sich mit nichts vergleichen
        if ($k['luecken']) { if ($weg > 0 && $gross) $h[] = pp_mz($k['luecken'], 'Lücke', 'Lücken') . ' in der Kette, laut Größenvermerk ' . $weg . ' Einträge wegen der Größe entfernt'; else $f[] = 'an ' . pp_mz($k['luecken'], 'Stelle', 'Stellen') . ' fehlen Einträge'; }
    } else {
        $entfernt = (int)($s['n'] ?? 0) - $k['damals'];
        $neu = max(0, $k['luecken'] - (int)($s['l'] ?? 0));
        if ($entfernt < 0 && !$anfangGekuerzt) $f[] = pp_mz(-$entfernt, 'Eintrag', 'Einträge') . ' nachträglich eingeschoben';
        if ($neu > max(0, $entfernt)) $f[] = 'Kette an ' . pp_mz($neu - max(0, $entfernt), 'Stelle', 'Stellen') . ' unterbrochen, ohne dass dort Einträge fehlen – geändert und neu gesiegelt';
        $a = (string)($s['h'] ?? '');
        if ($a !== '' && !isset($k['marken'][$a])) {
            $aelter = false;
            foreach ($E as $e) if (pp_zeit($e) < (int)($s['ht'] ?? 0)) { $aelter = true; break; }
            if ($aelter) $f[] = 'der verankerte Eintrag fehlt, ältere Einträge sind aber noch da – die Kette wurde neu berechnet';
            elseif ($entfernt <= 0) $f[] = 'der verankerte Eintrag fehlt';
        }
        if ($entfernt > 0 || $anfangGekuerzt) {
            $was = ($entfernt > 0 ? pp_mz($entfernt, 'Eintrag', 'Einträge') : 'Einträge am festgeschriebenen Anfang') . ' entfernt';
            if ($entfernt > $dweg) $f[] = $was . ($dweg > 0 ? ' (der Größenvermerk erklärt nur ' . $dweg . ')' : ' – kein Größenvermerk');
            elseif (!$gross && empty($s['gross'])) $f[] = $was . ', obwohl das Dokument weit unter der Größengrenze liegt';
            else $h[] = $was . ' – laut Größenvermerk wegen der Größe (von außen nicht von Löschen zu unterscheiden)';
        }
    }
    if ($f && !$bestaetigen) return [$f, $h, $s];                       // Meldung bleibt, bis sie bestätigt ist
    if ($zu) return [$f, $h, ['zu' => pp_abdruck($log)]];               // Monat abgeschlossen: ab jetzt als Ganzes
    if ($bestaetigen && $f) {                                           // hingenommen: alles Feste gilt als gesehen
        $fn = 0;
        while ($fn < count($E) && pp_zeit($E[$fn]) <= $jetzt - PP_FEST) $fn++;
        $k = pp_kette($E, $fn, $jetzt, 0);
    }
    return [$f, $h, ['t' => $jetzt, 'fn' => $fn, 'fd' => pp_abdruck(array_slice($E, 0, $fn)), 'h' => $k['h'], 'ht' => $k['ht'], 'n' => $k['fest'], 'l' => $k['luecken'], 'weg' => $weg, 'gross' => $gross]];
}

$modus = (string)($argv[1] ?? 'pruefen');
if (!in_array($modus, ['pruefen', 'bestaetigen'], true)) { fwrite(STDERR, "Aufruf: pruefen|bestaetigen\n"); exit(2); }
$alt = json_decode((string)($argv[2] ?? ''), true);
$stand = is_array($alt['dokumente'] ?? null) ? $alt['dokumente'] : [];
$erster = !is_array($alt);   // noch kein Stand auf dem Server: erster Lauf
$jetzt = time();
$grenze = protokoll_grenze($jetzt);
$laufend = gmdate('Y-m', $jetzt - 3600);   // die erste Stunde eines Monats zählt noch zum alten (späte Einträge um Mitternacht)

$namen = [];
foreach (['protokoll', 'kundenprotokoll'] as $art) foreach (store_names($art) as $n) if (preg_match('~^' . $art . '/(\d{4}-\d{2})$~D', (string)$n, $m) && $m[1] >= $grenze) $namen[(string)$n] = $m[1];
ksort($namen);

$fehler = $hinweise = $neu = []; $zahl = ['dokumente' => 0, 'eintraege' => 0];
foreach ($namen as $n => $monat) {
    $log = store_read($n);
    $log = is_array($log) ? array_values($log) : [];
    $zahl['dokumente']++; $zahl['eintraege'] += count($log);
    [$f, $h, $s] = pp_dokument($log, is_array($stand[$n] ?? null) ? $stand[$n] : null, $jetzt, $monat < $laufend, $modus === 'bestaetigen');
    if ($f) $fehler[] = "$n: " . implode('; ', $f);
    foreach ($h as $x) $hinweise[] = "$n: $x";
    if ($s !== null) $neu[$n] = $s;
}
// Monatsdokumente aus dem Stand, die es nicht mehr gibt: nur in Ordnung, wenn die Aufbewahrung sie entfernt hat
foreach ($stand as $n => $s) {
    if (isset($namen[$n]) || !preg_match('~^(?:kunden)?protokoll/(\d{4}-\d{2})$~D', (string)$n, $m) || $m[1] < $grenze) continue;
    $fehler[] = "$n: das Monatsdokument fehlt";
    if ($modus === 'pruefen') $neu[$n] = $s;
}

$abweichung = (bool)$fehler;
$ok = !$abweichung || $modus === 'bestaetigen';
if ($abweichung) $text = pp_mz(count($fehler), 'Monatsdokument', 'Monatsdokumente') . ' mit Abweichung: ' . implode(' | ', $fehler) . ($modus === 'bestaetigen' ? ' – bestätigt und festgeschrieben' : '');
elseif ($hinweise) $text = 'Einträge wegen der Größe entfernt: ' . implode(' | ', $hinweise);
else $text = pp_mz($zahl['eintraege'], 'Eintrag', 'Einträge') . ' in ' . pp_mz($zahl['dokumente'], 'Monat', 'Monaten') . ' geprüft, keine Abweichung' . ($erster ? ' (erster Lauf: Stand festgehalten)' : '');
$kuerzen = fn(array $l): array => array_slice(array_map(fn($x) => mb_substr((string)$x, 0, 300), $l), 0, 20);
store_write('protokoll-pruefung', ['t' => now(), 'ok' => $ok, 'text' => mb_substr($text, 0, 1000), 'fehler' => $ok ? [] : $kuerzen($fehler), 'hinweise' => $kuerzen($hinweise)] + $zahl);
// Abweichung, Hinweis und Bestätigung gehören selbst ins Protokoll (und lösen die Benachrichtigung „Sicherheitsereignisse“ aus)
if ($abweichung || $hinweise) audit('protokoll_pruefung', 'Protokoll-Prüfung: ' . mb_substr($text, 0, 1500), [], ['username' => 'system', 'name' => 'Protokoll-Prüfung (Server)', 'role' => '']);

echo 'ZUSTAND ', json_encode(['t' => now(), 'dokumente' => (object)$neu], JSON_UNESCAPED_SLASHES), "\n";
echo 'Protokoll-Prüfung: ', $text, "\n";
if (!$ok) echo "Ansehen: Verwaltung → Protokoll, Vergleich mit der externen Kopie. Ist die Abweichung erklärt: sh deploy/protokoll-pruefen.sh bestaetigen\n";
exit($ok ? 0 : 1);
