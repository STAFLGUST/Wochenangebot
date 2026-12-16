<?php
declare(strict_types=1);
/* Container-Import · EUDR: Abgleich eines Farmers mit LandMark (Land indigener Völker und lokaler Gemeinschaften,
   landmarkmap.org, CC BY 4.0). Die Daten liegen nur lesend im Container (/var/www/karte/landmark.sqlite, erzeugt von
   deploy/karte/landmark.py, geladen mit deploy/landmark-laden.sh; Umgebungsvariable WA_LANDMARK für Tests) und werden nie
   ausgeliefert. Beim Abgleich geht nichts an fremde Dienste. Fehlt die Datei, sagt der Abgleich das – kein Vorschlag.

   Ergebnis ist nur ein Vorschlag für das Formular der Gegenprüfung (Portal „LandMark“), gespeichert wird nichts:
     befund       Überschneidung mit einer eingezeichneten Fläche (Ebene „iplc“)
     ohne_befund  keine Fläche und kein Ort ohne Umriss näher als LM_NAH_M
     null         Grenzlage: Hinweisgebiet (Ebene „indikativ“, Grenzen ungefähr) überschneidet oder liegt nah, eine Fläche
                  oder ein Ort ohne Umriss liegt näher als LM_NAH_M, oder der Abgleich war zu aufwendig – der Bearbeiter
                  entscheidet selbst.
   Gerechnet wird in Metern um den Mittelpunkt der Farm (gleichabständig, für Entfernungen bis LM_UMKREIS_M genau genug). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar
require_once __DIR__ . '/geometrie.php';

const LM_FORMAT = '1';
const LM_FAKTOR = 1000000;            // Koordinaten in der Datei: Grad × 1000000
const LM_NAH_M = 1000;                // näher als das: Grenzlage, kein Vorschlag „ohne Befund“
const LM_UMKREIS_M = 10000;           // so weit werden Flächen und Orte gezeigt
const LM_MAX_TREFFER = 8;
const LM_MAX_VERGLEICHE = 600000;     // Streckenvergleiche je Abgleich – sonst „unvollständig“ statt beliebig langer Antwort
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
/* Stand der Daten: ['version' => 'v202606', 'datenstand' => '06/2026', 'erzeugt', 'flaechen', 'punkte'] oder null */
function ci_landmark_stand(): ?array
{
    $db = ci_landmark_db();
    if (!$db) return null;
    $i = [];
    foreach ($db->query('SELECT schluessel, wert FROM info') as $r) $i[(string)$r['schluessel']] = (string)$r['wert'];
    $v = $i['version'] ?? '';
    return ['version' => $v, 'datenstand' => preg_match('/^v(\d{4})(\d{2})$/', $v, $m) ? "$m[2]/$m[1]" : $v,
        'erzeugt' => $i['erzeugt'] ?? '', 'flaechen' => (int)($i['flaechen'] ?? 0), 'punkte' => (int)($i['punkte'] ?? 0)];
}

/* Ringe aus dem Format der Datei: Liste von Ringen [[x, y], …] in Grad × LM_FAKTOR */
function ci_landmark_ringe(string $blob): array
{
    $ringe = []; $o = 4;
    $n = unpack('V', $blob)[1];
    for ($r = 0; $r < $n; $r++) {
        $k = unpack('V', $blob, $o)[1]; $o += 4;
        $z = array_values(unpack('l*', substr($blob, $o, 8 * $k)));
        $o += 8 * $k;
        $ring = [];
        for ($i = 0; $i < 2 * $k; $i += 2) $ring[] = [$z[$i], $z[$i + 1]];
        $ringe[] = $ring;
    }
    return $ringe;
}
/* Liegt der Punkt innerhalb der Ringe (gerade/ungerade über alle Ringe: Löcher und Teilflächen zählen richtig)? */
function ci_lm_innen(array $p, array $ringe): bool
{
    $innen = false;
    foreach ($ringe as $ring) {
        for ($i = 0, $n = count($ring), $j = $n - 1; $i < $n; $j = $i++) {
            [$xi, $yi] = $ring[$i]; [$xj, $yj] = $ring[$j];
            if (($yi > $p[1]) !== ($yj > $p[1]) && $p[0] < ($xj - $xi) * ($p[1] - $yi) / ($yj - $yi) + $xi) $innen = !$innen;
        }
    }
    return $innen;
}
function ci_lm_punkt_strecke(array $p, array $a, array $b): float
{
    $dx = $b[0] - $a[0]; $dy = $b[1] - $a[1]; $l = $dx * $dx + $dy * $dy;
    $t = $l > 0 ? max(0.0, min(1.0, (($p[0] - $a[0]) * $dx + ($p[1] - $a[1]) * $dy) / $l)) : 0.0;
    return hypot($p[0] - $a[0] - $t * $dx, $p[1] - $a[1] - $t * $dy);
}
/* Strecken eines Rings: [a, b, minx, miny, maxx, maxy]; ein Punkt ergibt eine Strecke der Länge 0 */
function ci_lm_strecken(array $ring): array
{
    if (count($ring) === 1) return [[$ring[0], $ring[0], $ring[0][0], $ring[0][1], $ring[0][0], $ring[0][1]]];
    $s = [];
    for ($i = 0, $n = count($ring) - 1; $i < $n; $i++) {
        [$a, $b] = [$ring[$i], $ring[$i + 1]];
        $s[] = [$a, $b, min($a[0], $b[0]), min($a[1], $b[1]), max($a[0], $b[0]), max($a[1], $b[1])];
    }
    return $s;
}

/* Kleinster Abstand in Metern zwischen Farm und Eintrag (0 = Überschneidung oder enthalten), null = weiter als $grenze.
   $budget: verbleibende Streckenvergleiche; reicht es nicht, wird $abbruch gesetzt. */
function ci_lm_abstand(array $farm, array $farmStrecken, array $rahmen, array $eintrag, bool $punkt, float $grenze, int &$budget, bool &$abbruch): ?float
{
    $flaeche = !(count($farm) === 1 && count($farm[0]) === 1);   // Farm als Umriss (sonst ein Punkt)
    if (!$punkt) foreach ($farm as $ring) if (ci_lm_innen($ring[0], $eintrag)) return 0.0;
    if ($flaeche) foreach ($eintrag as $ring) if (ci_lm_innen($ring[0], $farm)) return 0.0;
    [$ix, $iy, $ax, $ay] = [$rahmen[0] - $grenze, $rahmen[1] - $grenze, $rahmen[2] + $grenze, $rahmen[3] + $grenze];
    $best = INF;
    foreach ($eintrag as $ring) {
        foreach (ci_lm_strecken($ring) as [$c, $d, $sx, $sy, $tx, $ty]) {
            if ($tx < $ix || $sx > $ax || $ty < $iy || $sy > $ay) continue;   // Strecke weit weg von der Farm
            foreach ($farmStrecken as [$a, $b, $fx, $fy, $gx, $gy]) {
                if (max($sx - $gx, $fx - $tx, $sy - $gy, $fy - $ty) >= $best) continue;   // Rahmen weiter weg als das bisher Beste
                if (--$budget < 0) { $abbruch = true; return null; }
                if (geo_schnitt($a, $b, $c, $d)) return 0.0;
                $best = min($best, ci_lm_punkt_strecke($a, $c, $d), ci_lm_punkt_strecke($b, $c, $d), ci_lm_punkt_strecke($c, $a, $b), ci_lm_punkt_strecke($d, $a, $b));
            }
        }
    }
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

/* Abgleich einer Farm-Geometrie (normalisiert, WGS84). Liefert
   ['stand' => ci_landmark_stand() | null, 'treffer' => [[name, land, ebene, art, beschreibung, abstandM, lm]…],
    'vorschlag' => 'befund'|'ohne_befund'|null, 'unvollstaendig' => bool, 'text' => Bemerkung für die Gegenprüfung,
    'nahM', 'umkreisM'] */
function ci_landmark_abgleich(array $geometrie): array
{
    $stand = ci_landmark_stand();
    $leer = ['stand' => $stand, 'treffer' => [], 'vorschlag' => null, 'unvollstaendig' => false, 'text' => '', 'nahM' => LM_NAH_M, 'umkreisM' => LM_UMKREIS_M];
    if (!$stand) return $leer;
    $k = geo_kennzahlen($geometrie);
    [$x0, $y0] = $k['mitte'];
    $kx = 111320.0 * cos(deg2rad($y0)); $ky = 110574.0;
    $meter = fn(array $p): array => [($p[0] / LM_FAKTOR - $x0) * $kx, ($p[1] / LM_FAKTOR - $y0) * $ky];
    $ringe = $geometrie['type'] === 'Point' ? [[$geometrie['coordinates']]] : array_merge(...geo_polygone($geometrie));
    $farm = array_map(fn($r) => array_map(fn($p) => [($p[0] - $x0) * $kx, ($p[1] - $y0) * $ky], $r), $ringe);
    $farmStrecken = array_merge(...array_map('ci_lm_strecken', $farm));
    $xs = array_merge(...array_map(fn($r) => array_column($r, 0), $farm)); $ys = array_merge(...array_map(fn($r) => array_column($r, 1), $farm));
    $rahmen = [min($xs), min($ys), max($xs), max($ys)];
    $grad = fn(float $m, float $f): int => (int)round($m * LM_FAKTOR / $f);
    $st = ci_landmark_db()->prepare('SELECT ebene, art, land, name, identitaet, anerkannt, doku, kategorie, quelle, lm, ringe FROM flaechen
        WHERE minx <= :ax AND maxx >= :ix AND miny <= :ay AND maxy >= :iy');
    $st->execute([':ix' => (int)round($x0 * LM_FAKTOR) + $grad($rahmen[0] - LM_UMKREIS_M, $kx), ':ax' => (int)round($x0 * LM_FAKTOR) + $grad($rahmen[2] + LM_UMKREIS_M, $kx),
        ':iy' => (int)round($y0 * LM_FAKTOR) + $grad($rahmen[1] - LM_UMKREIS_M, $ky), ':ay' => (int)round($y0 * LM_FAKTOR) + $grad($rahmen[3] + LM_UMKREIS_M, $ky)]);
    $budget = LM_MAX_VERGLEICHE; $abbruch = false; $treffer = [];
    while (($e = $st->fetch(PDO::FETCH_ASSOC)) !== false) {
        $eintrag = array_map(fn($r) => array_map($meter, $r), ci_landmark_ringe($e['ringe']));
        $m = ci_lm_abstand($farm, $farmStrecken, $rahmen, $eintrag, $e['art'] === 'punkt', LM_UMKREIS_M, $budget, $abbruch);
        if ($abbruch) break;
        if ($m === null) continue;
        $treffer[] = ['name' => (string)$e['name'], 'land' => (string)$e['land'], 'ebene' => (string)$e['ebene'], 'art' => (string)$e['art'],
            'beschreibung' => ci_lm_beschreibung($e), 'abstandM' => (int)round($m), 'lm' => (string)$e['lm']];
    }
    usort($treffer, fn($a, $b) => [$a['abstandM'], $a['name']] <=> [$b['abstandM'], $b['name']]);
    $befund = array_filter($treffer, fn($t) => $t['abstandM'] === 0 && $t['ebene'] === 'iplc' && $t['art'] === 'flaeche');
    $nah = array_filter($treffer, fn($t) => $t['abstandM'] <= LM_NAH_M);
    $vorschlag = $abbruch ? null : ($befund ? 'befund' : ($nah ? null : 'ohne_befund'));
    return ['treffer' => array_slice($treffer, 0, LM_MAX_TREFFER), 'vorschlag' => $vorschlag, 'unvollstaendig' => $abbruch,
        'text' => ci_landmark_text($stand, $treffer, $vorschlag, $abbruch)] + $leer;
}

/* Bemerkung für die Gegenprüfung (höchstens 500 Zeichen, eudr_pruefung_pruefen) */
function ci_landmark_text(array $stand, array $treffer, ?string $vorschlag, bool $abbruch): string
{
    $km = fn(int $m): string => number_format($m / 1000, 1, ',', '.') . ' km';
    $nenne = fn(array $t): string => $t['name'] . ' (' . $t['beschreibung'] . ')';
    $liste = fn(array $l, callable $f): string => implode('; ', array_map($f, array_slice($l, 0, 3))) . (count($l) > 3 ? ' und ' . (count($l) - 3) . ' weitere' : '');
    $kopf = 'Abgleich mit LandMark (landmarkmap.org, Datenstand ' . $stand['datenstand'] . '): ';
    $nah = array_values(array_filter($treffer, fn($t) => $t['abstandM'] <= LM_NAH_M));
    $text = match (true) {
        $abbruch => 'Abgleich zu aufwendig, nicht vollständig – bitte in LandMark selbst ansehen.',
        $vorschlag === 'befund' => 'Überschneidung mit ' . $liste(array_values(array_filter($nah, fn($t) => $t['abstandM'] === 0)), $nenne) . '.',
        $vorschlag === 'ohne_befund' => 'keine Fläche und kein Ort näher als ' . $km(LM_NAH_M) . ($treffer ? '; nächste: ' . $nenne($treffer[0]) . ' in ' . $km($treffer[0]['abstandM']) : '') . '.',
        default => 'Grenzlage – ' . $liste($nah, fn($t) => $nenne($t) . ($t['abstandM'] === 0 ? ' überschneidet die Fläche' : ' in ' . $km($t['abstandM']))) . '; Grenzen ungenau, selbst beurteilt.',
    };
    $ganz = $kopf . $text;
    return mb_strlen($ganz) <= 500 ? $ganz : mb_substr($ganz, 0, 499) . '…';
}
