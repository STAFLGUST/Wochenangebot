<?php
declare(strict_types=1);
/* Container-Import · EUDR: Abgleich eines Farmers mit LandMark (Land indigener Völker und lokaler Gemeinschaften,
   landmarkmap.org, CC BY 4.0). Die Daten liegen nur lesend im Container (/var/www/karte/landmark.sqlite, erzeugt von
   deploy/karte/landmark.py, geladen mit deploy/landmark-laden.sh; Umgebungsvariable WA_LANDMARK für Tests) und werden nie
   ausgeliefert. Beim Abgleich geht nichts an fremde Dienste. Fehlt die Datei, sagt der Abgleich das – kein Vorschlag.

   Ergebnis ist nur ein Vorschlag für das Formular der Gegenprüfung (Portal „LandMark“), gespeichert wird nichts:
     befund       Überschneidung mit einer eingezeichneten Fläche (Ebene „iplc“) – auch wenn der Abgleich danach abbrach
     ohne_befund  keine Fläche und kein Ort ohne Umriss näher als LM_NAH_M (bei einem Punkt mit angegebener Fläche um deren
                  Radius mehr), beide Ebenen und das Land des Farmers geladen, Lage passt zum Land, Abgleich vollständig
     null         sonst (grund: grenzlage, keine_daten, lage, unvollstaendig, leer) – der Bearbeiter entscheidet selbst.
   Gerechnet wird in Metern um den Mittelpunkt der Farm (gleichabständig, für Entfernungen bis LM_UMKREIS_M genau genug).
   Ringe als flache Zahlenlisten [x0, y0, x1, y1, …]: große Einträge haben über 200 000 Punkte. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar
require_once __DIR__ . '/geometrie.php';

const LM_FORMAT = '1';
const LM_FAKTOR = 1000000;            // Koordinaten in der Datei: Grad × 1000000
const LM_NAH_M = 1000;                // näher als das: Grenzlage, kein Vorschlag „ohne Befund“
const LM_UMKREIS_M = 10000;           // so weit werden Flächen und Orte gezeigt
const LM_MAX_TREFFER = 8;
const LM_ALT_MONATE = 12;             // älter als das: Hinweis „neue Fassung laden“ (LandMark erscheint etwa jährlich)
const LM_MAX_SCHRITTE = 5000000;      // Rechenschritte je Abgleich (Punkte im Innen-Test, Streckenpaare) – sonst „unvollständig“
const LM_ISO3 = ['PY' => 'PRY', 'AR' => 'ARG', 'BR' => 'BRA', 'BO' => 'BOL', 'CO' => 'COL', 'EC' => 'ECU', 'PE' => 'PER', 'MX' => 'MEX',
    'UY' => 'URY', 'NZ' => 'NZL', 'BY' => 'BLR', 'KP' => 'PRK', 'MM' => 'MMR', 'RU' => 'RUS'];   // Länder von EUDR_LAENDER
const LM_WORTE = [
    'Indigenous' => 'indigen', 'Community' => 'Gemeinschaft',
    'Acknowledged by govt' => 'staatlich anerkannt', 'Not acknowledged by govt' => 'nicht staatlich anerkannt',
    'Documented' => 'dokumentiert', 'Not documented' => 'nicht dokumentiert',
    'Held or used with formal land claim submitted' => 'Landanspruch gestellt', 'Held or used under customary tenure' => 'Gewohnheitsrecht',
    'Unknown' => '', 'Indicative' => '',
];

function ci_landmark_pfad(): string
{
    $p = getenv('WA_LANDMARK');
    return is_string($p) && $p !== '' ? $p : '/var/www/karte/landmark.sqlite';
}
/* Verbindung (nur lesend) oder null, wenn die Datei fehlt oder ein unbekanntes Format hat */
function ci_landmark_db(): ?PDO
{
    static $db = false;
    if ($db !== false) return $db;
    $db = null;
    $pfad = ci_landmark_pfad();
    if (!is_file($pfad) || !is_readable($pfad)) return null;
    try {
        $p = new PDO('sqlite:' . $pfad, null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::SQLITE_ATTR_OPEN_FLAGS => PDO::SQLITE_OPEN_READONLY]);
        if ((string)$p->query("SELECT wert FROM info WHERE schluessel = 'format'")->fetchColumn() === LM_FORMAT) $db = $p;
    } catch (Throwable $e) {
        $db = null;
    }
    return $db;
}
/* Stand der Daten: ['version' => 'v202606', 'datenstand' => '06/2026', 'alt' => ci_landmark_alt, 'erzeugt', 'flaechen', 'punkte',
   'laender' => [ISO3…], 'ebenen' => ['indikativ', 'iplc']] oder null */
function ci_landmark_stand(): ?array
{
    $db = ci_landmark_db();
    if (!$db) return null;
    $i = [];
    foreach ($db->query('SELECT schluessel, wert FROM info') as $r) $i[(string)$r['schluessel']] = (string)$r['wert'];
    $v = $i['version'] ?? '';
    $liste = fn(string $k): array => array_values(array_filter(explode(',', $i[$k] ?? '')));
    return ['version' => $v, 'datenstand' => preg_match('/^v(\d{4})(\d{2})$/', $v, $m) ? "$m[2]/$m[1]" : $v, 'alt' => ci_landmark_alt($v),
        'erzeugt' => $i['erzeugt'] ?? '', 'flaechen' => (int)($i['flaechen'] ?? 0), 'punkte' => (int)($i['punkte'] ?? 0),
        'laender' => $liste('laender'), 'ebenen' => $liste('ebenen')];
}
/* Fassung „vJJJJMM“ mehr als LM_ALT_MONATE Monate vor $jetzt (Unix-Zeit, sonst heute)? Andere Namen gelten nie als alt. */
function ci_landmark_alt(string $version, ?int $jetzt = null): bool
{
    if (!preg_match('/^v(\d{4})(\d{2})$/', $version, $m)) return false;
    $jetzt ??= time();
    return (int)date('Y', $jetzt) * 12 + (int)date('n', $jetzt) - ((int)$m[1] * 12 + (int)$m[2]) > LM_ALT_MONATE;
}

/* Ringe aus dem Format der Datei als flache Listen in Metern um den Mittelpunkt ($x0/$y0 in Grad, $kx/$ky Meter je Grad) */
function ci_landmark_ringe(string $blob, float $x0, float $y0, float $kx, float $ky): array
{
    $ringe = []; $o = 4;
    $n = unpack('V', $blob)[1];
    for ($r = 0; $r < $n; $r++) {
        $k = unpack('V', $blob, $o)[1]; $o += 4;
        $z = unpack('l*', substr($blob, $o, 8 * $k)); $o += 8 * $k;   // Schlüssel ab 1
        $ring = [];
        for ($i = 1; $i < 2 * $k; $i += 2) { $ring[] = ($z[$i] / LM_FAKTOR - $x0) * $kx; $ring[] = ($z[$i + 1] / LM_FAKTOR - $y0) * $ky; }
        $ringe[] = $ring;
    }
    return $ringe;
}
/* Liegt der Punkt innerhalb der Ringe (gerade/ungerade über die Ringe EINER Fläche: Löcher zählen richtig)? Zählt die
   Punkte als Rechenschritte. */
function ci_lm_innen(float $px, float $py, array $ringe, int &$budget): bool
{
    $innen = false;
    foreach ($ringe as $r) {
        $n = count($r); $budget -= $n >> 1;
        for ($i = 0, $j = $n - 2; $i < $n; $j = $i, $i += 2) {
            $yi = $r[$i + 1]; $yj = $r[$j + 1];
            if (($yi > $py) !== ($yj > $py) && $px < ($r[$j] - $r[$i]) * ($py - $yi) / ($yj - $yi) + $r[$i]) $innen = !$innen;
        }
    }
    return $innen;
}
function ci_lm_punkt_strecke(float $px, float $py, float $ax, float $ay, float $bx, float $by): float
{
    $dx = $bx - $ax; $dy = $by - $ay; $l = $dx * $dx + $dy * $dy;
    $t = $l > 0 ? max(0.0, min(1.0, (($px - $ax) * $dx + ($py - $ay) * $dy) / $l)) : 0.0;
    return hypot($px - $ax - $t * $dx, $py - $ay - $t * $dy);
}
/* Strecken eines flachen Rings als [ax, ay, bx, by, minx, miny, maxx, maxy]; ein Punkt ergibt eine Strecke der Länge 0 */
function ci_lm_strecken(array $r): array
{
    $n = count($r);
    if ($n === 2) return [[$r[0], $r[1], $r[0], $r[1], $r[0], $r[1], $r[0], $r[1]]];
    $s = [];
    for ($i = 0; $i + 3 < $n; $i += 2) {
        [$ax, $ay, $bx, $by] = [$r[$i], $r[$i + 1], $r[$i + 2], $r[$i + 3]];
        $s[] = [$ax, $ay, $bx, $by, min($ax, $bx), min($ay, $by), max($ax, $bx), max($ay, $by)];
    }
    return $s;
}

/* Kleinster Abstand in Metern zwischen Farm und Eintrag (0 = Überschneidung oder enthalten), null = weiter als $grenze oder
   Rechenschritte aufgebraucht ($abbruch). $teile: Flächen der Farm (je Liste flacher Ringe, erster Ring = Umriss) – der
   Innen-Test läuft je Fläche, damit sich überlappende Teilflächen nicht gegenseitig aufheben. */
function ci_lm_abstand(array $teile, array $farmStrecken, array $rahmen, array $eintrag, bool $punkt, float $grenze, int &$budget, bool &$abbruch): ?float
{
    $farmPunkt = count($teile) === 1 && count($teile[0]) === 1 && count($teile[0][0]) === 2;
    if (!$punkt) foreach ($teile as $teil) {
        if ($budget < 0) { $abbruch = true; return null; }
        if (ci_lm_innen($teil[0][0], $teil[0][1], $eintrag, $budget)) return 0.0;
    }
    if (!$farmPunkt) foreach ($eintrag as $ring) foreach ($teile as $teil) {
        if ($budget < 0) { $abbruch = true; return null; }
        if (ci_lm_innen($ring[0], $ring[1], $teil, $budget)) return 0.0;
    }
    [$ix, $iy, $ax, $ay] = [$rahmen[0] - $grenze, $rahmen[1] - $grenze, $rahmen[2] + $grenze, $rahmen[3] + $grenze];
    $best = INF;
    foreach ($eintrag as $r) {
        $n = count($r);
        $budget -= $n >> 1;
        for ($i = 0; $i < $n; $i += 2) {
            $j = $n === 2 ? 0 : $i + 2;
            if ($n > 2 && $j + 1 >= $n) break;
            [$cx, $cy, $dx, $dy] = [$r[$i], $r[$i + 1], $r[$j], $r[$j + 1]];
            [$sx, $sy, $tx, $ty] = [min($cx, $dx), min($cy, $dy), max($cx, $dx), max($cy, $dy)];
            if ($tx < $ix || $sx > $ax || $ty < $iy || $sy > $ay) continue;   // Strecke weit weg von der Farm
            foreach ($farmStrecken as $f) {
                if (--$budget < 0) { $abbruch = true; return null; }
                if (max($sx - $f[6], $f[4] - $tx, $sy - $f[7], $f[5] - $ty) >= $best) continue;   // Rahmen weiter weg als das bisher Beste
                if (geo_schnitt([$f[0], $f[1]], [$f[2], $f[3]], [$cx, $cy], [$dx, $dy])) return 0.0;
                $best = min($best, ci_lm_punkt_strecke($f[0], $f[1], $cx, $cy, $dx, $dy), ci_lm_punkt_strecke($f[2], $f[3], $cx, $cy, $dx, $dy),
                    ci_lm_punkt_strecke($cx, $cy, $f[0], $f[1], $f[2], $f[3]), ci_lm_punkt_strecke($dx, $dy, $f[0], $f[1], $f[2], $f[3]));
            }
        }
    }
    if ($budget < 0) { $abbruch = true; return null; }
    return $best <= $grenze ? $best : null;
}

/* Beschreibung eines Eintrags auf Deutsch (Art, Anerkennung, Kategorie, Quelle) */
function ci_lm_beschreibung(array $e): string
{
    $w = fn(string $s): string => LM_WORTE[$s] ?? $s;
    $art = $e['ebene'] === 'indikativ' ? 'Hinweisgebiet' : ($e['identitaet'] === 'Community' ? 'Gemeinschaftsland' : 'indigenes Land');
    if ($e['art'] === 'punkt') $art .= ' (Ort ohne Umriss)';
    $teile = array_filter([$art, $w($e['anerkannt']), $w($e['doku']), $w($e['kategorie']), $e['quelle'] !== '' ? 'Quelle ' . $e['quelle'] : '']);
    return implode(', ', array_unique($teile));
}

/* Abgleich einer Farm-Geometrie (normalisiert, WGS84). $land: Land des Farmers (Schlüssel von EUDR_LAENDER), $landName für
   den Text, $lageOk: liegt die Fläche im angegebenen Land (eudr_betrieb_sicht, Befund „lage“)? $flaecheHa: angegebene
   Fläche des Farmers; sie zählt nur bei einem Punkt – sein Betrieb reicht dann um den Radius dieser Fläche weiter. Liefert
   ['stand' => ci_landmark_stand() | null, 'treffer' => [[name, land, ebene, art, beschreibung, abstandM, lm]…],
    'vorschlag' => 'befund'|'ohne_befund'|null, 'grund' => null|grenzlage|keine_daten|lage|unvollstaendig|leer,
    'grundText', 'unvollstaendig' => bool, 'text' => Bemerkung für die Gegenprüfung, 'nahM', 'umkreisM'] */
function ci_landmark_abgleich(array $geometrie, string $land = '', string $landName = '', bool $lageOk = true, int $budget = LM_MAX_SCHRITTE, ?float $flaecheHa = null): array
{
    $stand = ci_landmark_stand();
    $punktHa = $geometrie['type'] === 'Point' ? (float)$flaecheHa : 0.0;
    $nahM = LM_NAH_M + (int)ceil(sqrt($punktHa * 10000 / M_PI));
    $leer = ['stand' => $stand, 'treffer' => [], 'vorschlag' => null, 'grund' => null, 'grundText' => '', 'unvollstaendig' => false, 'text' => '',
        'nahM' => $nahM, 'umkreisM' => LM_UMKREIS_M];
    if (!$stand) return $leer;
    $k = geo_kennzahlen($geometrie);
    [$x0, $y0] = $k['mitte'];
    $kx = 111320.0 * cos(deg2rad($y0)); $ky = 110574.0;
    $flach = fn(array $ring): array => array_merge(...array_map(fn($p) => [($p[0] - $x0) * $kx, ($p[1] - $y0) * $ky], $ring));
    $polygone = $geometrie['type'] === 'Point' ? [[[$geometrie['coordinates']]]] : geo_polygone($geometrie);
    $teile = [];
    foreach ($polygone as $poly) {
        $ringe = array_values(array_filter(array_map($flach, array_filter($poly, fn($r) => is_array($r) && $r !== []))));
        if ($ringe) $teile[] = $ringe;
    }
    if (!$teile) return ['grund' => 'leer', 'grundText' => 'Die Fläche hat keine Punkte.'] + $leer;
    $farmStrecken = array_merge(...array_map('ci_lm_strecken', array_merge(...$teile)));
    $xs = []; $ys = [];
    foreach ($teile as $t) foreach ($t as $r) for ($i = 0, $n = count($r); $i < $n; $i += 2) { $xs[] = $r[$i]; $ys[] = $r[$i + 1]; }
    $rahmen = [min($xs), min($ys), max($xs), max($ys)];
    $grad = fn(float $m, float $f): int => (int)round($m * LM_FAKTOR / $f);
    $st = ci_landmark_db()->prepare('SELECT ebene, art, land, name, identitaet, anerkannt, doku, kategorie, quelle, lm, ringe FROM flaechen
        WHERE minx <= :ax AND maxx >= :ix AND miny <= :ay AND maxy >= :iy');
    $st->execute([':ix' => (int)round($x0 * LM_FAKTOR) + $grad($rahmen[0] - LM_UMKREIS_M, $kx), ':ax' => (int)round($x0 * LM_FAKTOR) + $grad($rahmen[2] + LM_UMKREIS_M, $kx),
        ':iy' => (int)round($y0 * LM_FAKTOR) + $grad($rahmen[1] - LM_UMKREIS_M, $ky), ':ay' => (int)round($y0 * LM_FAKTOR) + $grad($rahmen[3] + LM_UMKREIS_M, $ky)]);
    $abbruch = false; $treffer = [];
    while (($e = $st->fetch(PDO::FETCH_ASSOC)) !== false) {
        $m = ci_lm_abstand($teile, $farmStrecken, $rahmen, ci_landmark_ringe($e['ringe'], $x0, $y0, $kx, $ky), $e['art'] === 'punkt', LM_UMKREIS_M, $budget, $abbruch);
        if ($abbruch) break;
        if ($m === null) continue;
        $treffer[] = ['name' => (string)$e['name'], 'land' => (string)$e['land'], 'ebene' => (string)$e['ebene'], 'art' => (string)$e['art'],
            'beschreibung' => ci_lm_beschreibung($e), 'abstandM' => (int)round($m), 'lm' => (string)$e['lm']];
    }
    $st->closeCursor();
    usort($treffer, fn($a, $b) => [$a['abstandM'], $a['name']] <=> [$b['abstandM'], $b['name']]);
    $befund = (bool)array_filter($treffer, fn($t) => $t['abstandM'] === 0 && $t['ebene'] === 'iplc' && $t['art'] === 'flaeche');
    $nah = $nahM > LM_UMKREIS_M || array_filter($treffer, fn($t) => $t['abstandM'] <= $nahM);   // weiter als der Umkreis wird nicht gesucht
    $geladen = in_array(LM_ISO3[$land] ?? '', $stand['laender'], true) && !array_diff(['iplc', 'indikativ'], $stand['ebenen']);
    $grund = match (true) {
        $befund => null,
        $abbruch => 'unvollstaendig',
        !$lageOk => 'lage',
        !$geladen => 'keine_daten',
        $nah => 'grenzlage',
        default => null,
    };
    $vorschlag = $befund ? 'befund' : ($grund === null ? 'ohne_befund' : null);
    $grundText = match ($grund) {
        'unvollstaendig' => 'Abgleich zu aufwendig, nicht vollständig – bitte in LandMark selbst ansehen.',
        'lage' => 'Die Fläche liegt nicht im angegebenen Land – zuerst die Lage prüfen.',
        'keine_daten' => 'Für ' . ($landName !== '' ? $landName : 'dieses Land') . ' liegen keine LandMark-Daten vor – das heißt nicht, dass dort keine Rechte bestehen.',
        'grenzlage' => 'Grenzlage (Hinweisgebiet, Ort ohne Umriss oder näher als ' . number_format($nahM / 1000, 1, ',', '.') . ' km'
            . ($nahM > LM_NAH_M ? '; der Farmer ist nur als Punkt mit ' . number_format($punktHa, 0, ',', '.') . ' ha erfasst' : '') . ') – bitte selbst beurteilen.',
        default => '',
    };
    return ['treffer' => array_slice($treffer, 0, LM_MAX_TREFFER), 'vorschlag' => $vorschlag, 'grund' => $grund, 'grundText' => $grundText,
        'unvollstaendig' => $abbruch, 'text' => ci_landmark_text($stand, $treffer, $vorschlag, $grundText, $nahM)] + $leer;
}

/* Bemerkung für die Gegenprüfung (höchstens 500 Zeichen, eudr_pruefung_pruefen); $nahM: näher als das ist Grenzlage */
function ci_landmark_text(array $stand, array $treffer, ?string $vorschlag, string $grundText, int $nahM): string
{
    $km = fn(int $m): string => number_format($m / 1000, 1, ',', '.') . ' km';
    $nenne = fn(array $t): string => $t['name'] . ' (' . $t['beschreibung'] . ')';
    $liste = fn(array $l, callable $f): string => implode('; ', array_map($f, array_slice($l, 0, 3))) . (count($l) > 3 ? ' und ' . (count($l) - 3) . ' weitere' : '');
    $kopf = 'Abgleich mit LandMark (landmarkmap.org, Datenstand ' . $stand['datenstand'] . '): ';
    $nah = array_values(array_filter($treffer, fn($t) => $t['abstandM'] <= $nahM));
    $text = match (true) {
        $vorschlag === 'befund' => 'Überschneidung mit ' . $liste(array_values(array_filter($nah, fn($t) => $t['abstandM'] === 0)), $nenne) . '.',
        $vorschlag === 'ohne_befund' => 'keine Fläche und kein Ort näher als ' . $km($nahM) . ($treffer ? '; nächste: ' . $nenne($treffer[0]) . ' in ' . $km($treffer[0]['abstandM']) : '') . '.',
        (bool)$nah => $grundText . ' ' . $liste($nah, fn($t) => $nenne($t) . ($t['abstandM'] === 0 ? ' überschneidet die Fläche' : ' in ' . $km($t['abstandM']))) . '.',
        default => $grundText,
    };
    $ganz = $kopf . $text;
    return mb_strlen($ganz) <= 500 ? $ganz : mb_substr($ganz, 0, 499) . '…';
}
