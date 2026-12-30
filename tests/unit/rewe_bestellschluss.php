<?php
declare(strict_types=1);
/* Einheitentest: Bestellschluss der REWE-Wochenabfrage an Feiertagen (rw_schlusstag, rw_kw_abschluss, rw_schluss_text in
   app/api/module/rewe/rewe.php) ohne Server. Läuft aus tests/e2e/test_rewe_feiertag.py (Gruppe rewe_feiertag) und einzeln:
   php tests/unit/rewe_bestellschluss.php
   Geprüft: übliche Woche (Freitag), Neujahr, Karfreitag, 1. Mai und 3. Oktober am Freitag, zwei Feiertage hintereinander
   (Weihnachten 2025), Jahreswechsel und KW 53, Text des Lieferwegs; über acht Jahre an jedem Tag gegen eine unabhängige Regel. */
date_default_timezone_set('Europe/Berlin');
define('WA_API', true);
require __DIR__ . '/../../app/api/module/hr/urlaub.php';
require __DIR__ . '/../../app/api/module/rewe/rewe.php';
$ok = 0; $fehl = 0;
function check(string $n, bool $c, $info = ''): void
{
    global $ok, $fehl;
    if ($c) $ok++; else $fehl++;
    echo ($c ? 'PASS ' : 'FAIL ') . $n . ($c || $info === '' ? '' : '  ' . json_encode($info, JSON_UNESCAPED_UNICODE)) . "\n";
}
foreach ([['2026-52', '2026-12-18', 'übliche Woche: Freitag'], ['2027-01', '2026-12-31', 'Neujahr am Freitag: Donnerstag, 31.12.'],
          ['2026-53', '2026-12-24', '1. Weihnachtstag am Freitag: Donnerstag, 24.12.'], ['2026-01', '2025-12-24', 'Weihnachten 2025 (Do und Fr): Mittwoch, 24.12.'],
          ['2027-13', '2027-03-25', 'Karfreitag: Gründonnerstag'], ['2026-19', '2026-04-30', '1. Mai am Freitag: Donnerstag, 30.04.'],
          ['2025-41', '2025-10-02', '3. Oktober am Freitag: Donnerstag, 02.10.'], ['2027-02', '2027-01-08', 'Woche nach Neujahr: wieder Freitag']] as [$kw, $soll, $was]) {
    check("Schlusstag KW $kw – $was", rw_schlusstag($kw) === $soll, rw_schlusstag($kw));
}
foreach ([['2026-12-30', '2026-53', 'Mittwoch vor Neujahr: KW 1 noch offen'], ['2026-12-31', '2027-01', 'Donnerstag vor Neujahr: KW 1 geschlossen'],
          ['2027-01-01', '2027-01', 'Neujahr'], ['2027-01-07', '2027-01', 'Donnerstag danach: KW 2 noch offen'], ['2027-01-08', '2027-02', 'Freitag danach: KW 2 geschlossen'],
          ['2026-12-10', '2026-50', 'Donnerstag einer üblichen Woche'], ['2026-12-11', '2026-51', 'Freitag einer üblichen Woche'], ['2026-12-13', '2026-51', 'Sonntag einer üblichen Woche']] as [$tag, $soll, $was]) {
    check("Abschlusswoche am $tag – $was", rw_kw_abschluss($tag) === $soll, rw_kw_abschluss($tag));
}
// Jeden Tag gegen die Regel „späteste Lieferwoche, deren Schlusstag erreicht ist“; der Schlusstag ist immer ein Arbeitstag und höchstens Freitag
$falsch = []; $vorige = '';
for ($t = new DateTimeImmutable('2024-01-01'); $t < new DateTimeImmutable('2032-01-01'); $t = $t->modify('+1 day')) {
    $tag = $t->format('Y-m-d'); $soll = '';
    for ($i = -1; $i <= 3; $i++) { $kw = rw_kw_plus($t->format('o-W'), $i); if (rw_schlusstag($kw) <= $tag) $soll = $kw; }
    $ist = rw_kw_abschluss($tag); $schluss = rw_schlusstag($ist);
    if ($ist !== $soll || $ist < $vorige || hr_feiertag($schluss) !== null || hr_wochentag($schluss) > 5) $falsch[] = [$tag, $ist, $soll, $schluss];
    $vorige = $ist;
}
check('2024 bis 2031, jeder Tag: richtige Abschlusswoche, nie zurück, Schlusstag immer ein Arbeitstag', !$falsch, array_slice($falsch, 0, 5));
check('Text: übliche Woche unverändert', rw_schluss_text(RW_BESTELLSCHLUSS, '2027-02') === RW_BESTELLSCHLUSS);
check('Text: Feiertag nennt Grund, Tag und Datum', rw_schluss_text(RW_BESTELLSCHLUSS, '2027-01') === 'Freitag früh der Vorwoche, wegen Neujahr schon Donnerstag früh (31.12.)', rw_schluss_text(RW_BESTELLSCHLUSS, '2027-01'));
check('Text: Lieferweg mit eigenem Tag oder ohne Angabe bleibt', rw_schluss_text('Mittwoch 12 Uhr', '2027-01') === 'Mittwoch 12 Uhr' && rw_schluss_text('', '2027-01') === '');
echo "$ok/" . ($ok + $fehl) . " Prüfungen\n";
exit($fehl ? 1 : 0);
