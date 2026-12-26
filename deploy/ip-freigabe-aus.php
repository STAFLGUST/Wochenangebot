<?php
/* Notfall: IP-Freigabe und Ländersperre ausschalten (Server-Werkzeug zu deploy/ip-freigabe-aus.sh). Auch mit SQLite, mit Vermerk
   im Protokoll. In Tests: DATA_DIR=<Testdaten> php deploy/ip-freigabe-aus.php */
require is_file(__DIR__ . '/../app/api/lib/serverwerkzeug.php') ? __DIR__ . '/../app/api/lib/serverwerkzeug.php' : '/var/www/html/api/lib/serverwerkzeug.php';
$aus = with_lock('sicherheit', function () {
    $s = store_read('sicherheit') ?? [];
    $aus = [];
    foreach (['ipEnabled', 'geoEnabled'] as $k) {
        if (!empty($s[$k])) $aus[] = ['k' => "sec|$k", 'code' => '', 'name' => 'Sicherheit', 'f' => SEC_FELD_LABEL[$k], 'from' => 'an', 'to' => 'aus'];
        $s[$k] = false;
    }
    store_write('sicherheit', $s);
    return $aus;
});
if ($aus) werkzeug_vermerk('security', 'Auf dem Server ausgeschaltet: ' . implode(', ', array_column($aus, 'f')), $aus);
echo "IP-Freigabe und Ländersperre ausgeschaltet.";
