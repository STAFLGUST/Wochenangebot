<?php
declare(strict_types=1);
/* Einheitentest: Fälligkeit der Geburtstagsmails (app/api/module/hr/geburtstag.php, hr_geburtstag_faellig) ohne Server.
   Läuft aus tests/e2e/test_hr_geburtstag.py (Gruppe hr_geburtstag) und einzeln: php tests/unit/hr_geburtstag.php
   Geprüft: Erinnerung am Arbeitstag davor (Sa, So, Mo → Freitag; Di → Montag), Glückwunsch am Tag und bis drei Tage
   nachträglich, nie doppelt, nichts vor dem Einschalten, 29.02. in Nicht-Schaltjahren, Jahreswechsel, Geburtsdatum-Prüfung. */
define('WA_API', true);
require __DIR__ . '/../../app/api/module/hr/urlaub.php';   // bringt geburtstag.php und die Datumshelfer mit
$ok = 0; $fehl = 0;
function check(string $n, bool $c, $info = ''): void
{
    global $ok, $fehl;
    if ($c) $ok++; else $fehl++;
    echo ($c ? 'PASS ' : 'FAIL ') . $n . ($c || $info === '' ? '' : '  ' . json_encode($info, JSON_UNESCAPED_UNICODE)) . "\n";
}
$p = fn(string $id, string $geb) => ['id' => $id, 'geburtsdatum' => $geb];
$vorab = fn(array $f) => array_map(fn($x) => $x['id'] . ' ' . $x['tag'], $f['vorab']);
$gruss = fn(array $f) => array_map(fn($x) => $x['id'] . ' ' . $x['tag'] . ($x['nachtraeglich'] ? ' spät' : ''), $f['gruss']);

// 2026-12-11 ist ein Freitag
$leute = [$p('sa', '1990-12-12'), $p('so', '1985-12-13'), $p('mo', '1970-12-14'), $p('di', '1999-12-15'), $p('fr', '1980-12-11')];
$f = hr_geburtstag_faellig($leute, [], '2026-12-11');
check('Freitag: Erinnerung für Sa, So und Mo', $vorab($f) === ['sa 2026-12-12', 'so 2026-12-13', 'mo 2026-12-14'], $f);
check('Freitag: Glückwunsch nur für den heutigen', $gruss($f) === ['fr 2026-12-11'], $f);
check('Donnerstag: Erinnerung nur für Freitag', $vorab(hr_geburtstag_faellig($leute, [], '2026-12-10')) === ['fr 2026-12-11']);
check('Montag: Erinnerung für Dienstag', $vorab(hr_geburtstag_faellig($leute, [], '2026-12-14')) === ['di 2026-12-15']);
$v = ['sa' => ['vorab' => '2026-12-12'], 'so' => ['vorab' => '2026-12-13'], 'mo' => ['vorab' => '2026-12-14'], 'fr' => ['gruss' => '2026-12-11']];
check('schon verschickt: nichts doppelt', hr_geburtstag_faellig($leute, $v, '2026-12-11') === ['gruss' => [], 'vorab' => []]);
check('Samstag (Freitag verpasst): Erinnerung für So und Mo noch fällig', $vorab(hr_geburtstag_faellig($leute, [], '2026-12-12')) === ['so 2026-12-13', 'mo 2026-12-14']);
check('Montag ohne Anmeldung am Wochenende: Glückwunsch für Sa und So nachträglich', $gruss(hr_geburtstag_faellig($leute, [], '2026-12-14'))
      === ['sa 2026-12-12 spät', 'so 2026-12-13 spät', 'mo 2026-12-14', 'fr 2026-12-11 spät']);
check('nach drei Tagen kein Glückwunsch mehr', $gruss(hr_geburtstag_faellig([$p('a', '1990-12-01')], [], '2026-12-05')) === []);
check('Einschalten am 14.12.: Geburtstage davor nicht nachträglich', $gruss(hr_geburtstag_faellig($leute, [], '2026-12-14', '2026-12-14')) === ['mo 2026-12-14']);
check('Glückwunsch im Vorjahr verschickt zählt nicht', $gruss(hr_geburtstag_faellig([$p('fr', '1980-12-11')], ['fr' => ['gruss' => '2025-12-11']], '2026-12-11')) === ['fr 2026-12-11']);
check('29.02. im Nicht-Schaltjahr am 28.02.', $gruss(hr_geburtstag_faellig([$p('s', '2000-02-29')], [], '2027-02-28')) === ['s 2027-02-28']
      && $vorab(hr_geburtstag_faellig([$p('s', '2000-02-29')], [], '2027-02-26')) === ['s 2027-02-28']);
check('Jahreswechsel: Erinnerung am 31.12. für den 01.01.', $vorab(hr_geburtstag_faellig([$p('n', '1990-01-01')], [], '2026-12-31')) === ['n 2027-01-01']);
check('Jahreswechsel: Glückwunsch am 02.01. für den 31.12. nachträglich', $gruss(hr_geburtstag_faellig([$p('s', '1990-12-31')], [], '2027-01-02')) === ['s 2026-12-31 spät']);
check('ohne Geburtsdatum nichts', hr_geburtstag_faellig([['id' => 'x', 'geburtsdatum' => null]], [], '2026-12-11') === ['gruss' => [], 'vorab' => []]);
check('Geburtsdatum: gültig, nicht vor 1920, nicht jünger als 14, kein falscher Tag',
      hr_geburtsdatum('1990-05-17', '2026-12-10') === '1990-05-17' && hr_geburtsdatum('1919-12-31', '2026-12-10') === null
      && hr_geburtsdatum('2012-12-11', '2026-12-10') === null && hr_geburtsdatum('2012-12-10', '2026-12-10') === '2012-12-10'
      && hr_geburtsdatum('1990-02-30', '2026-12-10') === null && hr_geburtsdatum('17.05.1990', '2026-12-10') === null && hr_geburtsdatum(19900517) === null);
echo "$ok/" . ($ok + $fehl) . " passed\n";
exit($fehl ? 1 : 0);
