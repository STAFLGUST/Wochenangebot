<?php
declare(strict_types=1);
/* Hilfsskript für tests/unit/test_landmark.py: Abgleich aus app/api/module/containerimport/landmark.php.
   Eingabe (JSON auf stdin): {"farmen": [{"g": GeoJSON-Geometrie in WGS84, "land": "PY", "name": "Paraguay", "lage": true, "budget": n, "flaeche": ha}, …]}
   (land, name, lage, budget, flaeche dürfen fehlen: Paraguay, Lage passt, volles Budget, keine Fläche angegeben).
   Ausgabe (JSON): {"stand": ci_landmark_stand(), "abgleich": [ci_landmark_abgleich(…) je Farm], "ms": [Laufzeit je Farm],
   "mb": [Speicherspitze in MB nach der Farm], "alt": [ci_landmark_alt(Fassung, Zeit) je Paar aus "alt": [[Fassung, "JJJJ-MM-TT"], …]]};
   LandMark-Daten über WA_LANDMARK. */
define('WA_API', true);
require __DIR__ . '/../../app/api/module/containerimport/landmark.php';
$in = json_decode((string)stream_get_contents(STDIN), true);
$out = ['stand' => ci_landmark_stand(), 'abgleich' => [], 'ms' => [], 'mb' => []];
foreach ($in['farmen'] ?? [] as $f) {
    $t = microtime(true);
    $out['abgleich'][] = ci_landmark_abgleich(geo_lesen($f['g'])['geometrie'], $f['land'] ?? 'PY', $f['name'] ?? 'Paraguay', $f['lage'] ?? true, $f['budget'] ?? LM_MAX_SCHRITTE, $f['flaeche'] ?? null);
    $out['ms'][] = (int)round((microtime(true) - $t) * 1000);
    $out['mb'][] = round(memory_get_peak_usage() / 1048576, 1);
}
$out['alt'] = array_map(fn($a) => ci_landmark_alt($a[0], strtotime($a[1] . 'T12:00:00Z')), $in['alt'] ?? []);
echo json_encode($out, JSON_UNESCAPED_UNICODE);
