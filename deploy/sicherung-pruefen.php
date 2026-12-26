<?php
/* Prüft eine entpackte Datensicherung (Ersatz für sicherung-pruefen.py, falls kein Python vorhanden ist):
   jede Datendatei muss gültiges JSON enthalten. Gibt die Anzahl fehlerhafter Dateien aus. Wie dort werden
   Verweise nie geöffnet und Sonderdateien (z. B. eine FIFO) als fehlerhaft gezählt. */
$guard = "<?php http_response_code(404); exit; ?>\n";
$bad = is_file(($argv[1] ?? '.') . '/.sqlite-active') ? 1 : 0;
$it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($argv[1] ?? '.', FilesystemIterator::SKIP_DOTS));
foreach ($it as $f) {
    $p = (string)$f;
    if (substr($p, -4) !== '.php' || basename($p) === 'index.php') continue;
    if ($f->getType() !== 'file') { if (!$f->isLink()) $bad++; continue; }
    $t = (string)file_get_contents($p);
    if (strncmp($t, $guard, strlen($guard)) === 0) $t = substr($t, strlen($guard));
    json_decode($t);
    if (json_last_error() !== JSON_ERROR_NONE) $bad++;
}
echo $bad;
