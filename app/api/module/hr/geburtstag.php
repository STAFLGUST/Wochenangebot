<?php
declare(strict_types=1);
/* Modul HR · Geburtstage (Inhaber 10.12.2026): Geburtsdatum je Mitarbeiter (hr-personal „geburtsdatum“, JJJJ-MM-TT, optional,
   nur ergänzt – GR-006), Übersicht der nächsten Geburtstage (Reiter „Geburtstage“, hr.verwalten oder hr.uebersicht; das Alter nur
   für die Personalstelle) und zwei automatische E-Mails, eingeschaltet unter Verwaltung → Urlaub → E-Mails
   (hr-einstellungen „mail.geburtstag“):
   - Glückwunsch an den Mitarbeiter am Geburtstag: die Firma gratuliert und dankt für seine Leistung.
   - Erinnerung an alle anderen Mitarbeiter am Arbeitstag (Mo–Fr) vor dem Geburtstag: Geburtstage am Samstag, Sonntag und
     Montag kündigt sie schon am Freitag an. Nur Name, Abteilung und Tag – nie Jahrgang oder Alter.
   Entscheidungen des Inhabers (10.12.2026): alle Mitarbeiter mit Geburtsdatum werden angekündigt (keine Einzelzustimmung),
   Empfänger sind alle aktiven Mitarbeiter mit E-Mail-Adresse. Feiertage zählen hier als Arbeitstage.
   Versand im Dienst „postausgang“ (lib/postausgang.php, läuft alle paar Sekunden auch am Wochenende, nie im Webserver – keine
   Anfrage wartet auf den Versand): ab 6 Uhr, höchstens einmal je Stunde geprüft („geburtstagGeprueft“). Vermerkt wird erst nach
   dem Versand („geburtstagVersand“ je Person: Datum des gefeierten bzw. angekündigten Geburtstags); ging nichts raus (Postfach
   gestört, Notfallmodus), versucht es die nächste Stunde erneut, bis drei Tage nach dem Geburtstag. Der Dienst ist der einzige
   Absender, deshalb braucht der Versand keine Sperre. Steht HR in Wartung (oder der Notfallmodus), pausiert der Versand; danach
   holt der Dienst Fälliges nach (Glückwunsch bis drei Tage). Im Testmodus der HR-Mails gehen sie an die Testadresse und werden getrennt
   vermerkt – nach dem Abschalten bekommen die echten Empfänger sie trotzdem. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php bzw. api/postausgang.php nutzbar

const HR_GEBURTSTAG_AB_STUNDE = 6;
const HR_GEBURTSTAG_NACHTRAEGLICH = 3;   // Tage nach dem Geburtstag, in denen der Glückwunsch noch kommt

/* Gültiges Geburtsdatum (JJJJ-MM-TT, Jahrgang 1920 bis vor 14 Jahren) oder null */
function hr_geburtsdatum($v, ?string $heute = null): ?string
{
    if (!is_string($v) || !preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $v, $m) || !checkdate((int)$m[2], (int)$m[3], (int)$m[1])) return null;
    $heute = $heute ?? hr_heute();
    return (int)$m[1] >= 1920 && $v <= ((int)substr($heute, 0, 4) - 14) . substr($heute, 4) ? $v : null;
}

/* Geburtstag im Jahr $jahr (29.02. in Nicht-Schaltjahren: 28.02.) */
function hr_geburtstag_im_jahr(string $geb, int $jahr): string
{
    $md = substr($geb, 5);
    if ($md === '02-29' && !checkdate(2, 29, $jahr)) $md = '02-28';
    return sprintf('%04d-%s', $jahr, $md);
}

/* Tag der Erinnerung an die Kollegen: der letzte Arbeitstag (Mo–Fr) vor dem Geburtstag */
function hr_geburtstag_vorab_tag(string $geburtstag): string
{
    $t = hr_plus($geburtstag, -1);
    while (hr_wochentag($t) > 5) $t = hr_plus($t, -1);
    return $t;
}

/* Schalter speichern: beim Einschalten zählt der Tag („ab“) – davor nichts nachträglich */
function hr_geburtstag_schalter(array $alt, bool $an): array
{
    if (!$an) return ['an' => false];
    return ['an' => true, 'ab' => $alt['an'] && $alt['ab'] !== '' ? $alt['ab'] : hr_heute()];
}

/* Was ist heute fällig? Rein rechnerisch (Einheitentest tests/unit/hr_geburtstag.php).
   $personen: [['id', 'geburtsdatum'], …]; $versand: geburtstagVersand bzw. sein Testmodus-Teil; $ab: Tag des Einschaltens.
   Rückgabe: ['gruss' => [['id', 'tag', 'nachtraeglich'], …], 'vorab' => [['id', 'tag'], …]] */
function hr_geburtstag_faellig(array $personen, array $versand, string $heute, string $ab = ''): array
{
    $gruss = []; $vorab = [];
    $jahr = (int)substr($heute, 0, 4);
    foreach ($personen as $p) {
        $geb = $p['geburtsdatum'] ?? null;
        if (!is_string($geb) || $geb === '') continue;
        $v = $versand[$p['id']] ?? [];
        foreach ([$jahr - 1, $jahr, $jahr + 1] as $j) {
            $b = hr_geburtstag_im_jahr($geb, $j);
            $grussFaellig = $b >= $ab && $b <= $heute && $heute <= hr_plus($b, HR_GEBURTSTAG_NACHTRAEGLICH);
            $vorabFaellig = $heute < $b && hr_geburtstag_vorab_tag($b) <= $heute;
            if ($grussFaellig && ($v['gruss'] ?? '') < $b) $gruss[] = ['id' => $p['id'], 'tag' => $b, 'nachtraeglich' => $b < $heute];
            if ($vorabFaellig && ($v['vorab'] ?? '') < $b) $vorab[] = ['id' => $p['id'], 'tag' => $b];
        }
    }
    return ['gruss' => $gruss, 'vorab' => $vorab];
}

/* Mitarbeiter für Geburtstage: im Urlaubsplan und – mit Anmeldung – nicht gesperrt (ausgetretene Kollegen bekommen nichts) */
function hr_geburtstag_aktiv(array $p): bool { return $p['aktiv'] && empty($p['altbestand']) && (!$p['zugang'] || $p['kontoAktiv']); }
function hr_geburtstag_personen(): array
{
    return array_values(array_filter(hr_personal()['personen'], function ($p) { return hr_geburtstag_aktiv($p) && ($p['geburtsdatum'] ?? null) !== null; }));
}

/* Übersicht: nächste Geburtstage ab heute, sortiert. Ohne Geburtsdatum (nur Tag) – das Alter nur mit $alter (Personalstelle). */
function hr_geburtstage(bool $alter, ?string $heute = null): array
{
    $heute = $heute ?? hr_heute();
    $jahr = (int)substr($heute, 0, 4);
    $out = [];
    foreach (hr_geburtstag_personen() as $p) {
        $b = hr_geburtstag_im_jahr($p['geburtsdatum'], $jahr);
        if ($b < $heute) $b = hr_geburtstag_im_jahr($p['geburtsdatum'], $jahr + 1);
        $out[] = ['id' => $p['id'], 'name' => hr_name($p), 'abteilung' => $p['abteilung'], 'naechster' => $b, 'inTagen' => intdiv(hr_ts($b) - hr_ts($heute), 86400)]
            + ($alter ? ['alter' => (int)substr($b, 0, 4) - (int)substr($p['geburtsdatum'], 0, 4)] : []);
    }
    usort($out, function ($a, $b) { return [$a['naechster'], $a['name']] <=> [$b['naechster'], $b['name']]; });
    return $out;
}

/* „Samstag, 12.12.“ */
function hr_geburtstag_tag_text(string $d): string
{
    $wt = [1 => 'Montag', 2 => 'Dienstag', 3 => 'Mittwoch', 4 => 'Donnerstag', 5 => 'Freitag', 6 => 'Samstag', 7 => 'Sonntag'];
    return $wt[hr_wochentag($d)] . ', ' . substr(hr_de($d), 0, 6);
}

/* Absatz in der Mail (Text und HTML) */
function hr_geburtstag_absaetze(array $absaetze): array
{
    return [implode("\n\n", $absaetze), implode('', array_map(function ($s) { return '<p style="margin:0 0 14px;line-height:1.6;">' . mail_h($s) . '</p>'; }, $absaetze))];
}

/* Glückwunsch an das Geburtstagskind (Texte: Inhaber 10.12.2026 – persönlich, nicht nach Vorlage klingend; durchgehend Du, Inhaber 14.12.2026) */
function hr_geburtstag_gruss_inhalt(array $p, string $tag, bool $nachtraeglich): array
{
    global $CFG;
    $vor = hr_mail_vorname($p);
    $firma = (string)($CFG['company'] ?? '');
    if ($nachtraeglich) {
        $betreff = "Nachträglich alles Gute zum Geburtstag, $vor!";
        $kopf = "Nachträglich alles Gute, $vor!";
        $absaetze = ["Hallo $vor,", 'am ' . explode(',', hr_geburtstag_tag_text($tag))[0] . ' hattest du Geburtstag. Dazu gratulieren wir dir nachträglich ganz herzlich und hoffen, du hattest einen schönen Tag.',
                     'Vielen Dank für deine Leistung und deinen Einsatz im vergangenen Jahr. Das wissen wir sehr zu schätzen.',
                     'Für das neue Lebensjahr wünschen wir dir Gesundheit, Glück und viele gute Momente.'];
    } else {
        $betreff = "Alles Gute zum Geburtstag, $vor!";
        $kopf = "Herzlichen Glückwunsch, $vor!";
        $absaetze = ["Hallo $vor,", 'heute ist dein Geburtstag, und dazu gratulieren wir dir ganz herzlich!',
                     'Vielen Dank für deine Leistung und deinen Einsatz im vergangenen Jahr. Das wissen wir sehr zu schätzen.',
                     'Genieß deinen Tag und lass dich feiern. Für das neue Lebensjahr wünschen wir dir Gesundheit, Glück und viele gute Momente.'];
    }
    [$text, $html] = hr_geburtstag_absaetze($absaetze);
    return hr_mail_rahmen($betreff, $text, $html, $kopf, 'Personal', "Herzliche Grüße\nDein Team" . ($firma !== '' ? " von $firma" : ''), false, false);
}

/* Erinnerung an einen Kollegen $an (Vorname): [[Person, Geburtstag], …] (ohne ihn selbst). Schlicht wie eine Nachricht unter Kollegen. */
function hr_geburtstag_vorab_inhalt(array $liste, string $heute, string $an = ''): array
{
    $morgen = hr_plus($heute, 1);
    $wann = function (string $b) use ($morgen) { return $b === $morgen ? 'morgen' : 'am ' . hr_geburtstag_tag_text($b); };
    $mitAbt = function (array $p) { return hr_name($p) . ($p['abteilung'] !== '' ? ' (' . $p['abteilung'] . ')' : ''); };
    $wochenende = (bool)array_filter($liste, function ($x) { return hr_wochentag($x[1]) > 5; });   // Geburtstag am Sa/So: nicht im Betrieb
    $schluss = $wochenende ? 'Wer mag, schickt am Wochenende eine kurze Nachricht oder gratuliert am Montag persönlich.' : 'Ein kurzer Glückwunsch freut bestimmt.';
    $hallo = $an !== '' ? "Hallo $an," : 'Hallo,';
    if (count($liste) === 1) {
        [$p, $b] = $liste[0];
        $betreff = ($b === $morgen ? 'Morgen' : 'Am ' . hr_geburtstag_tag_text($b)) . ' hat ' . hr_name($p) . ' Geburtstag';
        $kopf = hr_mail_vorname($p) . ' hat ' . $wann($b) . ' Geburtstag';
        [$text, $html] = hr_geburtstag_absaetze([$hallo, 'nur damit es niemand verpasst: ' . $mitAbt($p) . ' hat ' . $wann($b) . ' Geburtstag.', $schluss]);
    } else {
        $betreff = 'Geburtstage: ' . implode(' und ', array_map(function ($x) { return hr_name($x[0]); }, $liste));
        $kopf = 'Bald wird gefeiert';
        $zeilen = array_map(function ($x) use ($mitAbt) { return [hr_geburtstag_tag_text($x[1]), $mitAbt($x[0])]; }, $liste);
        [$t1, $h1] = hr_geburtstag_absaetze([$hallo, 'in den nächsten Tagen haben ' . ([2 => 'zwei', 3 => 'drei', 4 => 'vier'][count($liste)] ?? count($liste)) . ' Kollegen Geburtstag:']);
        [$t2, $h2] = hr_geburtstag_absaetze([$schluss]);
        $text = "$t1

" . implode("
", array_map(function ($z) { return "{$z[0]}: {$z[1]}"; }, $zeilen)) . "

$t2";
        $html = $h1 . '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 16px;border-collapse:collapse;">'
            . implode('', array_map(function ($z) { return '<tr><td style="padding:4px 18px 4px 0;color:#6b6259;white-space:nowrap;">' . mail_h($z[0]) . '</td><td style="padding:4px 0;font-weight:600;">' . mail_h($z[1]) . '</td></tr>'; }, $zeilen))
            . '</table>' . $h2;
    }
    return hr_mail_rahmen($betreff, $text, $html, $kopf, 'Personal', 'Viele Grüße');
}

/* Dienst postausgang: höchstens einmal je Stunde, ab 6 Uhr, nur eingeschaltet und mit Postfach */
function hr_geburtstag_anstossen(?DateTimeImmutable $jetzt = null): void
{
    $jetzt = $jetzt ?? new DateTimeImmutable('now');
    $stunde = $jetzt->format('Y-m-d H');
    // Vorprüfung ohne das übrige Modul (der Dienst ruft das alle paar Sekunden auf)
    $d = store_read('hr-einstellungen') ?? [];
    if (($d['mail']['geburtstag']['an'] ?? false) !== true || ($d['geburtstagGeprueft'] ?? '') === $stunde || (int)$jetzt->format('G') < HR_GEBURTSTAG_AB_STUNDE) return;
    require_once __DIR__ . '/urlaub.php';
    if (mail_cfg_intern() === null) return;   // ohne Postfach nichts vermerken – es geht los, sobald es eingerichtet ist
    if (modul_wartung('hr', 'intern')) return;   // HR in Wartung (auch Notfallmodus, GR-107): nichts senden, danach geht es weiter
    // Stundenmarke vor dem Versand: scheitert danach das Vermerken, wiederholt der Dienst nicht alle 5 s, sondern frühestens nächste Stunde
    hr_geburtstag_vermerken(function (array &$d) use ($stunde) { $d['geburtstagGeprueft'] = $stunde; });
    hr_geburtstag_lauf($jetzt->format('Y-m-d'));
}

/* Ein Durchgang: Fälliges senden, danach vermerken, was rausging (Rückgabe für den Test: gesendete Glückwünsche und Erinnerungen) */
function hr_geburtstag_lauf(string $heute): array
{
    $m = hr_mail_einst();
    $test = $m['test']['an'] && $m['test']['adresse'] !== '';
    $feld = $test ? 'geburtstagVersandTest' : 'geburtstagVersand';
    $personen = hr_geburtstag_personen();
    $f = hr_geburtstag_faellig($personen, (array)((store_read('hr-einstellungen') ?? [])[$feld] ?? []), $heute, $m['geburtstag']['ab']);
    if (!$f['gruss'] && !$f['vorab']) return ['gruss' => [], 'vorab' => []];
    $nachId = array_column($personen, null, 'id');
    $adresse = [];
    [$mit] = hr_mail_empfaenger();
    foreach ($mit as [$p, $a]) if (hr_geburtstag_aktiv($p)) $adresse[$p['id']] = [$p, $a];
    $job = function (array $p, string $an, array $inhalt) use ($m) {
        [$betreff, $text, $html] = $inhalt;
        [$to, $name, $betreff] = hr_mail_ziel($m, $an, hr_name($p), $betreff);
        return ['to' => $to, 'name' => $name, 'subject' => $betreff, 'text' => $text, 'html' => $html];
    };
    $erledigt = ['gruss' => [], 'vorab' => []];
    foreach ($f['gruss'] as $g) {
        if (!isset($adresse[$g['id']])) { $erledigt['gruss'][$g['id']] = $g['tag']; continue; }   // ohne Adresse: nichts zu senden
        $r = hr_mail_versenden([$job($nachId[$g['id']], $adresse[$g['id']][1], hr_geburtstag_gruss_inhalt($nachId[$g['id']], $g['tag'], $g['nachtraeglich']))],
                               'geburtstag', 'automatisch', null, ['name' => hr_name($nachId[$g['id']]), 'test' => $test]);
        if ($r['gesendet'] > 0) $erledigt['gruss'][$g['id']] = $g['tag'];
    }
    $vorab = array_map(function ($v) use ($nachId) { return [$nachId[$v['id']], $v['tag']]; }, $f['vorab']);
    usort($vorab, function ($a, $b) { return [$a[1], hr_name($a[0])] <=> [$b[1], hr_name($b[0])]; });
    $jobs = [];
    if ($vorab) foreach ($adresse as $id => [$p, $an]) {
        $liste = array_values(array_filter($vorab, function ($x) use ($id) { return $x[0]['id'] !== $id; }));
        if ($liste) $jobs[] = $job($p, $an, hr_geburtstag_vorab_inhalt($liste, $heute, hr_mail_vorname($p)));
    }
    // Teilweise zugestellt zählt als erledigt (sonst bekämen die anderen sie doppelt); ging gar nichts raus: nächste Stunde erneut
    $r = $jobs ? hr_mail_versenden($jobs, 'geburtstag', 'automatisch', null, ['name' => 'Erinnerung: ' . implode(', ', array_map(function ($x) { return hr_name($x[0]); }, $vorab)), 'test' => $test]) : null;
    if (!$jobs || $r['gesendet'] > 0) foreach ($f['vorab'] as $v) $erledigt['vorab'][$v['id']] = $v['tag'];
    hr_geburtstag_vermerken(function (array &$d) use ($feld, $erledigt) {
        $v = (array)($d[$feld] ?? []);
        foreach ($erledigt as $art => $tage) foreach ($tage as $id => $tag) $v[$id] = array_merge((array)($v[$id] ?? []), [$art => $tag]);
        $d[$feld] = $v;
    });
    return $erledigt;
}
function hr_geburtstag_vermerken(callable $f): void
{
    with_lock('hr-einstellungen', function () use ($f) {
        $d = store_read('hr-einstellungen') ?? [];
        $f($d);
        store_write('hr-einstellungen', $d);
    });
}
