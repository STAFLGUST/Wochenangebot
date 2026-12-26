<?php
/* Notfallmodus beenden (Server-Werkzeug zu deploy/notfall-aus.sh) – ohne Anmeldung, aber mit genau derselben Funktion wie die
   Oberfläche: notfall_ende() in app/api/lib/notfall.php (Zustand „aus“, Verlauf ergänzen und den Rückweg feldbezogen gehen –
   nur Felder der Vorlage „Notfall“, die noch den vom Notfall geschriebenen Wert haben; außer NOTFALL_AUS=streng). Dazu hier der
   Vermerk im Protokoll und im Wartungsverlauf. Auch mit SQLite. In Tests: DATA_DIR=<Testdaten> php deploy/notfall-aus.php */
require is_file(__DIR__ . '/../app/api/lib/serverwerkzeug.php') ? __DIR__ . '/../app/api/lib/serverwerkzeug.php' : '/var/www/html/api/lib/serverwerkzeug.php';
if (!is_array(store_read('sicherheit-notfall') ?? null)) { echo 'Der Notfallmodus ist nicht aktiv.'; exit(0); }
$streng = getenv('NOTFALL_AUS') === 'streng';
$e = notfall_ende('Notfallwerkzeug (Server)', !$streng);
if ($e === null) { echo 'Der Notfallmodus ist nicht aktiv.'; exit(0); }
$r = (string)$e['einstellungen'];
$jetzt = (string)($e['eintrag']['bis'] ?? now());
with_lock('module', function () use ($jetzt) {
    $d = store_read('module') ?? [];
    $v = is_array($d['verlauf'] ?? null) ? $d['verlauf'] : [];
    array_unshift($v, ['t' => $jetzt, 'wer' => 'Notfallwerkzeug (Server)', 'bereich' => 'alle', 'alt' => 'wartung', 'neu' => 'normal', 'grund' => 'Notfallmodus beendet (Server)', 'ab' => null, 'bis' => null]);
    $d['verlauf'] = array_slice($v, 0, 100);
    if (!is_array($d['wartung'] ?? null)) $d['wartung'] = [];
    store_write('module', $d);
});
werkzeug_vermerk('notfall', 'Notfallmodus auf dem Server beendet',   // zurückgenommene Felder einzeln (wie in der Oberfläche)
    array_merge([['k' => 'notfall|fw', 'code' => '', 'name' => 'Notfallmodus', 'f' => 'Einstellungen', 'from' => '', 'to' => $r]], (array)($e['felder'] ?? [])));
echo 'Notfallmodus beendet. Sicherheits- und Firewall-Einstellungen: ' . $r . '.';
