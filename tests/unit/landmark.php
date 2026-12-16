<?php
declare(strict_types=1);
/* Hilfsskript für tests/unit/test_landmark.py: Abgleich aus app/api/module/containerimport/landmark.php.
   Eingabe (JSON auf stdin): {"farmen": [GeoJSON-Geometrie in WGS84, …]}
   Ausgabe (JSON): {"stand": ci_landmark_stand(), "abgleich": [ci_landmark_abgleich(…) je Farm], "ms": [Laufzeit je Farm]};
   LandMark-Daten über WA_LANDMARK. */
define('WA_API', true);
require __DIR__ . '/../../app/api/module/containerimport/landmark.php';
$in = json_decode((string)stream_get_contents(STDIN), true);
$out = ['stand' => ci_landmark_stand(), 'abgleich' => [], 'ms' => []];
foreach ($in['farmen'] ?? [] as $g) {
    $t = microtime(true);
    $out['abgleich'][] = ci_landmark_abgleich(geo_lesen($g)['geometrie']);
    $out['ms'][] = (int)round((microtime(true) - $t) * 1000);
}
echo json_encode($out, JSON_UNESCAPED_UNICODE);
