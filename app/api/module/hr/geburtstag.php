<?php
declare(strict_types=1);
/* Modul HR · Geburtstage (Inhaber 10.12.2026): Geburtsdatum je Mitarbeiter (hr-personal „geburtsdatum“, JJJJ-MM-TT, optional,
   nur ergänzt – GR-006), Übersicht der nächsten Geburtstage (Reiter „Geburtstage“, hr.verwalten oder hr.uebersicht) und zwei
   automatische E-Mails, eingeschaltet unter Verwaltung → Urlaub → E-Mails (hr-einstellungen „mail.geburtstag.an“):
   - Glückwunsch an den Mitarbeiter am Geburtstag: die Firma gratuliert und dankt für seine Leistung. Fällt der Tag aufs
     Wochenende und meldet sich niemand an, kommt sie am ersten Tag danach (höchstens drei Tage später) als „nachträglich“.
   - Erinnerung an alle anderen Mitarbeiter am Arbeitstag (Mo–Fr) vor dem Geburtstag: Geburtstage am Samstag, Sonntag und
     Montag kündigt sie schon am Freitag an. Nur Name, Abteilung und Tag – nie Jahrgang oder Alter.
   Entscheidungen des Inhabers (10.12.2026): alle Mitarbeiter mit Geburtsdatum werden angekündigt (keine Einzelzustimmung),
   Empfänger sind alle aktiven Mitarbeiter mit E-Mail-Adresse. Feiertage zählen hier als Arbeitstage.
   Versand ohne Zeitplan auf dem Server: angestoßen von der Statusabfrage angemeldeter Mitarbeiter (aktionen/zugang.php) und
   von HR-Aufrufen, frühestens ab 6 Uhr, höchstens einmal je Stunde geprüft; was fällig ist, wird unter der Sperre
   „hr-einstellungen“ vermerkt (genau ein Versand, „geburtstagVersand“ je Person: Datum des zuletzt gefeierten bzw.
   angekündigten Geburtstags) und nach der Antwort versendet. Testmodus der HR-Mails gilt auch hier. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const HR_GEBURTSTAG_AB_STUNDE = 6;
const HR_GEBURTSTAG_NACHTRAEGLICH = 3;   // Tage nach dem Geburtstag, in denen der Glückwunsch noch kommt

/* Gültiges Geburtsdatum (JJJJ-MM-TT, Jahrgang 1920 bis vor 14 Jahren) oder null */
function hr_geburtsdatum($v, ?string $heute = null): ?string
{
    if (!is_string($v) || !preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $v, $m) || !checkdate((int)$m[2], (int)$m[3], (int)$m[1])) return null;
    $heute = $heute ?? date('Y-m-d');
    return (int)$m[1] >= 1920 && $v <= ((int)substr($heute, 0, 4) - 14) . substr($heute, 4) ? $v : null;
}

/* Geburtstag im Jahr $jahr (29.02. in Nicht-Schaltjahren: 28.02.) */
function hr_geburtstag_im_jahr(string $geb, int $jahr): string
{
    $md = substr($geb, 5);
    if ($md === '02-29' && !checkdate(2, 29, $jahr)) $md = '02-28';
    return sprintf('%04d-%s', $jahr, $md);
}
function hr_gb_ts(string $d): int { return (int)gmmktime(0, 0, 0, (int)substr($d, 5, 2), (int)substr($d, 8, 2), (int)substr($d, 0, 4)); }
function hr_gb_plus(string $d, int $n): string { return gmdate('Y-m-d', hr_gb_ts($d) + $n * 86400); }

/* Tag der Erinnerung an die Kollegen: der letzte Arbeitstag (Mo–Fr) vor dem Geburtstag */
function hr_geburtstag_vorab_tag(string $geburtstag): string
{
    $t = hr_gb_plus($geburtstag, -1);
    while ((int)gmdate('N', hr_gb_ts($t)) > 5) $t = hr_gb_plus($t, -1);
    return $t;
}

/* Was ist heute fällig? Rein rechnerisch (Einheitentest tests/unit/hr_geburtstag.php).
   $personen: [['id', 'geburtsdatum'], …] (nur aktive Mitarbeiter); $versand: geburtstagVersand; $ab: Tag des Einschaltens
   (Glückwünsche nur für Geburtstage ab diesem Tag – Einschalten verschickt nichts nachträglich).
   Rückgabe: ['gruss' => [[id, geburtstag, nachträglich?], …], 'vorab' => [[id, geburtstag], …]] */
function hr_geburtstag_faellig(array $personen, array $versand, string $heute, string $ab = ''): array
{
    $gruss = []; $vorab = [];
    $jahr = (int)substr($heute, 0, 4);
    foreach ($personen as $p) {
        $geb = $p['geburtsdatum'] ?? null;
        if (!is_string($geb) || $geb === '') continue;
        $v = is_array($versand[$p['id']] ?? null) ? $versand[$p['id']] : [];
        foreach ([$jahr - 1, $jahr, $jahr + 1] as $j) {
            $b = hr_geburtstag_im_jahr($geb, $j);
            if ($b <= $heute && $heute <= hr_gb_plus($b, HR_GEBURTSTAG_NACHTRAEGLICH) && $b >= $ab && ($v['gruss'] ?? '') < $b) $gruss[] = [$p['id'], $b, $b < $heute];
            if ($heute < $b && hr_geburtstag_vorab_tag($b) <= $heute && ($v['vorab'] ?? '') < $b) $vorab[] = [$p['id'], $b];
        }
    }
    return ['gruss' => $gruss, 'vorab' => $vorab];
}

/* Aktive Mitarbeiter mit Geburtsdatum */
function hr_geburtstag_personen(): array
{
    return array_values(array_filter(hr_personal()['personen'], function ($p) {
        return $p['aktiv'] && empty($p['altbestand']) && ($p['geburtsdatum'] ?? null) !== null;
    }));
}

/* Übersicht: nächste Geburtstage ab heute, sortiert (Name, Abteilung, Geburtsdatum, nächster Geburtstag, Alter dann, Tage bis dahin) */
function hr_geburtstage(?string $heute = null): array
{
    $heute = $heute ?? date('Y-m-d');
    $jahr = (int)substr($heute, 0, 4);
    $out = [];
    foreach (hr_geburtstag_personen() as $p) {
        $b = hr_geburtstag_im_jahr($p['geburtsdatum'], $jahr);
        if ($b < $heute) $b = hr_geburtstag_im_jahr($p['geburtsdatum'], $jahr + 1);
        $out[] = ['id' => $p['id'], 'name' => hr_name($p), 'abteilung' => $p['abteilung'], 'geburtsdatum' => $p['geburtsdatum'], 'naechster' => $b,
                  'alter' => (int)substr($b, 0, 4) - (int)substr($p['geburtsdatum'], 0, 4), 'inTagen' => intdiv(hr_gb_ts($b) - hr_gb_ts($heute), 86400)];
    }
    usort($out, function ($a, $b) { return [$a['naechster'], $a['name']] <=> [$b['naechster'], $b['name']]; });
    return $out;
}

/* „Samstag, 12.12.“ */
function hr_geburtstag_tag_text(string $d): string
{
    $wt = [1 => 'Montag', 2 => 'Dienstag', 3 => 'Mittwoch', 4 => 'Donnerstag', 5 => 'Freitag', 6 => 'Samstag', 7 => 'Sonntag'];
    return $wt[(int)gmdate('N', hr_gb_ts($d))] . ', ' . substr($d, 8, 2) . '.' . substr($d, 5, 2) . '.';
}

/* Rahmen der Geburtstagsmails (wie die HR-Mails, Kopfband „Personal“) */
function hr_geburtstag_rahmen(string $betreff, string $text, string $html, string $ueberschrift): array
{
    global $CFG;
    $firma = (string)($CFG['company'] ?? '');
    $sig = 'Herzliche Grüße' . ($firma !== '' ? "\n$firma" : '');
    $fuss = 'Diese E-Mail kommt automatisch aus der Personalverwaltung der STAFL-Plattform.';
    return [$betreff, $text . "\n\n$sig\n\n-- \n$fuss\n", mail_layout_einladung($betreff, 'Personal', $ueberschrift, $html, $sig, $fuss)];
}

/* Glückwunsch an das Geburtstagskind */
function hr_geburtstag_gruss_inhalt(array $p, string $geburtstag, bool $nachtraeglich): array
{
    $vor = $p['vorname'] !== '' ? $p['vorname'] : hr_name($p);
    $betreff = ($nachtraeglich ? 'Nachträglich herzlichen Glückwunsch' : 'Herzlichen Glückwunsch') . ' zum Geburtstag, ' . $vor . '!';
    $s1 = 'im Namen der ganzen Firma gratulieren wir Ihnen ' . ($nachtraeglich ? 'nachträglich zu Ihrem Geburtstag am ' . substr($geburtstag, 8, 2) . '.' . substr($geburtstag, 5, 2) . '.' : 'herzlich zum Geburtstag') . '!';
    $s2 = 'Vielen Dank für Ihren Einsatz und Ihre Leistung – wir sind froh, Sie im Team zu haben.';
    $s3 = 'Wir wünschen Ihnen ' . ($nachtraeglich ? 'einen schönen Start in Ihr neues Lebensjahr' : 'einen wunderbaren Tag') . ', Gesundheit und alles Gute.';
    $text = "Hallo $vor,\n\n$s1\n\n$s2\n\n$s3";
    $html = '<p style="margin:0 0 12px;">Hallo ' . mail_h($vor) . ',</p><p style="margin:0 0 12px;">' . mail_h($s1) . '</p>'
        . '<p style="margin:0 0 12px;">' . mail_h($s2) . '</p><p style="margin:0;">' . mail_h($s3) . '</p>';
    return hr_geburtstag_rahmen($betreff, $text, $html, 'Alles Gute zum Geburtstag!');
}

/* Erinnerung an einen Kollegen: [[Person, Geburtstag], …] ohne ihn selbst */
function hr_geburtstag_vorab_inhalt(array $liste, string $heute): array
{
    $wann = function (string $b) use ($heute) { return $b === hr_gb_plus($heute, 1) ? 'morgen (' . hr_geburtstag_tag_text($b) . ')' : 'am ' . hr_geburtstag_tag_text($b); };
    if (count($liste) === 1) {
        [$p, $b] = $liste[0];
        $betreff = ($b === hr_gb_plus($heute, 1) ? 'Morgen' : 'Am ' . hr_geburtstag_tag_text($b)) . ' hat ' . hr_name($p) . ' Geburtstag';
    } else {
        $betreff = 'Geburtstage: ' . implode(', ', array_map(function ($x) { return hr_name($x[0]); }, $liste));
    }
    $zeilen = [];
    foreach ($liste as [$p, $b]) $zeilen[] = [hr_name($p), ucfirst($wann($b)), false, $p['abteilung']];
    $satz = count($liste) === 1 ? hr_name($liste[0][0]) . ' hat ' . $wann($liste[0][1]) . ' Geburtstag.' : 'Diese Kollegen haben bald Geburtstag:';
    $text = "Hallo,\n\nkurze Erinnerung: $satz\n" . (count($liste) > 1 ? hr_mail_tabelle_text($zeilen) : '') . "\nVielleicht möchten Sie gratulieren.";
    $html = '<p style="margin:0 0 6px;">Hallo,</p>' . hr_mail_box('Kurze Erinnerung: ' . $satz) . (count($liste) > 1 ? hr_mail_tabelle($zeilen) : '')
        . '<p style="margin:12px 0 0;">Vielleicht möchten Sie gratulieren.</p>';
    return hr_geburtstag_rahmen($betreff, $text, $html, count($liste) === 1 ? 'Geburtstag ' . $wann($liste[0][1]) : 'Geburtstage');
}

/* Anstoß (Statusabfrage, HR-Aufrufe): prüft höchstens einmal je Stunde, ab 6 Uhr, nur eingeschaltet und mit Postfach */
function hr_geburtstag_anstossen(): void
{
    try {
        if ((int)date('G') < HR_GEBURTSTAG_AB_STUNDE) return;
        $d = store_read('hr-einstellungen') ?? [];
        $an = is_array($d['mail']['geburtstag'] ?? null) && ($d['mail']['geburtstag']['an'] ?? false) === true;
        $stunde = date('Y-m-d H');
        if (!$an || ($d['geburtstagGeprueft'] ?? '') === $stunde) return;
        if (mail_cfg_intern() === null) return;   // ohne Postfach nichts vermerken
        require_once __DIR__ . '/urlaub.php';
        $heute = date('Y-m-d');
        $personen = hr_geburtstag_personen();
        $los = with_lock('hr-einstellungen', function () use ($personen, $heute, $stunde) {
            $d = store_read('hr-einstellungen') ?? [];
            if (($d['geburtstagGeprueft'] ?? '') === $stunde) return null;
            $v = is_array($d['geburtstagVersand'] ?? null) ? $d['geburtstagVersand'] : [];
            $f = hr_geburtstag_faellig($personen, $v, $heute, (string)($d['mail']['geburtstag']['ab'] ?? ''));
            foreach ($f['gruss'] as [$id, $b]) $v[$id] = array_merge(is_array($v[$id] ?? null) ? $v[$id] : [], ['gruss' => $b]);
            foreach ($f['vorab'] as [$id, $b]) $v[$id] = array_merge(is_array($v[$id] ?? null) ? $v[$id] : [], ['vorab' => $b]);
            $d['geburtstagVersand'] = $v;
            $d['geburtstagGeprueft'] = $stunde;
            store_write('hr-einstellungen', $d);
            return $f;
        });
        if (!$los || (!$los['gruss'] && !$los['vorab'])) return;
        register_shutdown_function(function () use ($los, $personen, $heute) {
            try {
                if (!empty($GLOBALS['store_tx'])) return;
                if (function_exists('fastcgi_finish_request')) fastcgi_finish_request();
                ignore_user_abort(true);
                @set_time_limit(180);
                hr_geburtstag_senden($los, $personen, $heute);
            } catch (Throwable $e) {
                error_log('[wochenangebot] HR-Geburtstagsmails: ' . $e->getMessage());
            }
        });
    } catch (Throwable $e) {
        error_log('[wochenangebot] HR-Geburtstage prüfen: ' . $e->getMessage());
    }
}

/* Versand der fälligen Mails (Testmodus: an die Testadresse) */
function hr_geburtstag_senden(array $f, array $personen, string $heute): array
{
    $m = hr_mail_einst();
    [$mit] = hr_mail_empfaenger();
    $adresse = []; foreach ($mit as [$p, $a]) $adresse[$p['id']] = $a;
    $nachId = []; foreach ($personen as $p) $nachId[$p['id']] = $p;
    $jobs = []; $namen = [];
    foreach ($f['gruss'] as [$id, $b, $spaet]) {
        if (!isset($nachId[$id], $adresse[$id])) continue;
        [$betreff, $text, $html] = hr_geburtstag_gruss_inhalt($nachId[$id], $b, $spaet);
        [$to, $name, $betreff] = hr_mail_ziel($m, $adresse[$id], hr_name($nachId[$id]), $betreff);
        $jobs[] = ['to' => $to, 'name' => $name, 'subject' => $betreff, 'text' => $text, 'html' => $html];
        $namen[] = hr_name($nachId[$id]);
    }
    $vorab = array_values(array_filter(array_map(function ($x) use ($nachId) { return isset($nachId[$x[0]]) ? [$nachId[$x[0]], $x[1]] : null; }, $f['vorab'])));
    usort($vorab, function ($a, $b) { return [$a[1], hr_name($a[0])] <=> [$b[1], hr_name($b[0])]; });
    if ($vorab) foreach ($mit as [$p, $an]) {
        $liste = array_values(array_filter($vorab, function ($x) use ($p) { return $x[0]['id'] !== $p['id']; }));
        if (!$liste) continue;
        [$betreff, $text, $html] = hr_geburtstag_vorab_inhalt($liste, $heute);
        [$to, $name, $betreff] = hr_mail_ziel($m, $an, hr_name($p), $betreff);
        $jobs[] = ['to' => $to, 'name' => $name, 'subject' => $betreff, 'text' => $text, 'html' => $html];
    }
    if (!$jobs) return [];
    return hr_mail_versenden($jobs, 'geburtstag', 'automatisch', null, ['name' => implode(', ', array_merge($namen, array_map(function ($x) { return hr_name($x[0]); }, $vorab))),
                                                                       'test' => $m['test']['an']]);
}
