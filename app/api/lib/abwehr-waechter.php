<?php
declare(strict_types=1);
/* Wächter der Abwehrzentrale (Plattformkern): bewertet die gesammelten Ereignisse (lib/abwehr.php) höchstens einmal je Minute –
   aufgerufen vom Dienst „postausgang“ (läuft rund um die Uhr) und von der Statusabfrage angemeldeter Mitarbeiter.

   - Übliches lernen: je Gruppe der Stundenwert, der in den letzten 14 Tagen zu 95 % nicht überschritten wurde. Eine Stunde
     mit dem Dreifachen davon (mindestens ABWEHR_MINDEST) wird gemeldet.
   - Abwehrstufe setzen: Angriffe oder Passwort-Raten aus mehreren Netzen → „erhöht“ bzw. „hoch“. Mengen allein heben sie nie –
     sonst hielte eine einzelne Adresse sie dauerhaft oben. Die Stufe verkürzt nur den Weg zur Sperre und verlängert Sperren
     (abwehr_verdacht, abwehr_sperrdauer, abwehr_fehlergrenze); sie sperrt weder Kunden noch Mitarbeiter aus und ändert keine
     gespeicherte Einstellung. Ohne neuen gleich schweren Anlass fällt sie nach ABWEHR_RUHE von selbst zurück – auch wenn der
     Wächter nicht läuft (abwehr_stufe). Von Hand gesetzt gilt sie bis zum Ablauf, der Wächter meldet dann nur.
   - Vorfälle festhalten und melden: jeder Anlass, ein Mitarbeiterkonto, das viele gesperrte Funktionen probiert, gehäufte
     interne Fehler, Anmeldung aus einem neuen Land. „Fehlalarm“ verdoppelt die Grenze dieses Anlasses für 30 Tage.
   - Ereignisse der Kundenseite können gefälscht sein (ADR-007): Aussagen über Mitarbeiterkonten stützen sich nur auf die der
     Mitarbeiterseite, und je Durchgang kommen höchstens ABWEHR_NEU_MAX neue Vorfälle ins Protokoll.

   Dokument „abwehr-lage“ (intern): stufe, seit, bis, hand, grund, von, geprueft, ueblich, faktor, vorfaelle, verlauf; daraus
   „abwehr-stufe“ {stufe, bis} für beide Seiten. Dokument „abwehr-konten“ (intern): je Mitarbeiter die Länder seiner Anmeldungen. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php bzw. api/postausgang.php nutzbar

const ABWEHR_RUHE = 3600;             // Sekunden ohne neuen Anlass, bis die Stufe zurückfällt
const ABWEHR_FENSTER = 900;           // Bewertet werden die letzten 15 Minuten
const ABWEHR_LERNTAGE = 14;
const ABWEHR_MINDEST = ['angriff' => 30, 'anmeldung' => 20, 'zugriff' => 60, 'anfrage' => 80];   // je Stunde, darunter nie auffällig
const ABWEHR_ANGREIFER = [5, 15];     // verschiedene angreifende Netze (/24, /48) in 15 Minuten → erhöht, hoch
const ABWEHR_RATER = [6, 15];         // Netze mit mindestens ABWEHR_RATER_AB fehlgeschlagenen Anmeldungen in 15 Minuten → erhöht, hoch
const ABWEHR_RATER_AB = 3;            // ein, zwei Vertipper zählen nicht
const ABWEHR_KONTO_AB = 8;            // verschiedene verweigerte Funktionen eines Mitarbeiters in 15 Minuten
const ABWEHR_FEHLER_AB = 10;          // interne Fehler in 15 Minuten
const ABWEHR_VORFAELLE_MAX = 60;
const ABWEHR_VORFALL_TAGE = 183;      // danach verfallen Vorfälle wie das Protokoll – sie nennen Adressen
const ABWEHR_NEU_MAX = 5;             // neue Vorfälle je Durchgang
const ABWEHR_VORFALL_WIEDER = 21600;  // derselbe Vorfall innerhalb von 6 Stunden wird fortgeschrieben, nicht neu gemeldet
const ABWEHR_FEHLALARM_TAGE = 30;     // so lange wirkt „Fehlalarm“ auf die Grenze der Gruppe
const ABWEHR_WER = ['username' => 'abwehr', 'name' => 'Abwehrzentrale', 'role' => 'system', 'ip' => ''];   // ohne Adresse: der Auslöser ist ein unbeteiligter Besucher

function abwehr_lage(): array
{
    $l = store_read('abwehr-lage') ?? [];
    if (!empty($l['vorfaelle'])) $l['vorfaelle'] = array_values(array_filter($l['vorfaelle'], fn($v) => (int)$v['t'] > time() - ABWEHR_VORFALL_TAGE * 86400));
    return $l;
}
/* Lage ändern (unter Sperre) und die Stufe für beide Seiten nachziehen */
function abwehr_lage_aendern(callable $fn)
{
    return with_lock('abwehr-lage', function () use ($fn) {
        $l = abwehr_lage();
        $vorher = $l;
        $r = $fn($l);
        if ($l !== $vorher) store_write('abwehr-lage', $l);
        $stufe = ['stufe' => (int)($l['stufe'] ?? 0), 'bis' => (int)($l['bis'] ?? 0)];
        if ($stufe != (store_read('abwehr-stufe') ?? ['stufe' => 0, 'bis' => 0])) with_lock('abwehr-stufe', fn() => store_write('abwehr-stufe', $stufe));
        abwehr_stufe(true);
        return $r;
    });
}

/* Übliche Stundenwerte je Gruppe: 95-%-Wert der vollen Stunden (Stunden ohne Ereignis zählen als 0) */
function abwehr_ueblich(array $stunden, int $jetzt): array
{
    $ende = intdiv($jetzt, 3600) * 3600;
    $erste = $stunden ? max((int)array_key_first($stunden), $ende - ABWEHR_LERNTAGE * 86400) : $ende;
    $out = [];
    foreach (array_keys(ABWEHR_MINDEST) as $g) {
        $w = [];
        for ($t = $erste; $t < $ende; $t += 3600) $w[] = abwehr_summe($stunden[$t] ?? [], $g);
        sort($w);
        $out[$g] = $w ? $w[(int)floor(0.95 * (count($w) - 1))] : 0;
    }
    return $out;
}
function abwehr_summe(array $arten, string $gruppe): int
{
    $n = 0;
    foreach ($arten as $a => $z) if ((ABWEHR_ARTEN[$a][1] ?? '') === $gruppe) $n += (int)$z;
    return $n;
}
/* Mengen je Art der gleitenden letzten 60 Minuten: laufende Stunde ganz, die vorige anteilig */
function abwehr_letzte_stunde(array $stunden, int $jetzt): array
{
    $h = intdiv($jetzt, 3600) * 3600;
    $out = $stunden[$h] ?? [];
    foreach ($stunden[$h - 3600] ?? [] as $a => $n) $out[$a] = (int)($out[$a] ?? 0) + (int)round($n * (1 - ($jetzt - $h) / 3600));
    return $out;
}
/* Grenze einer Gruppe je Stunde: das Dreifache des Üblichen, mindestens ABWEHR_MINDEST und höchstens das Zehnfache davon – wer
   langsam steigert, verschiebt das Übliche nicht beliebig. $faktor: gelernt aus Fehlalarmen. */
function abwehr_grenze(string $gruppe, int $ueblich, float $faktor = 1.0): int
{
    $min = ABWEHR_MINDEST[$gruppe];
    return (int)round(max($min, min(10 * $min, 3 * $ueblich)) * $faktor);
}

/* Anlässe aus den Ereignissen der letzten 15 Minuten und den Mengen der letzten 60 Minuten: [{art, stufe, titel, text, adr[]}];
   Stufe 0 = nur melden */
function abwehr_anlaesse(array $ereignisse, array $jeStunde, array $lage): array
{
    $out = [];
    // Netz → [Zahl der Ereignisse, eine Adresse daraus]; ein Anschluss mit vielen IPv6-Adressen zählt einmal
    $netze = function (array $arten, int $ab) use ($ereignisse): array {
        $n = [];
        foreach ($ereignisse as $e) if ($e['ip'] !== '' && in_array($e['a'], $arten, true)) { $k = fw_key($e['ip']); $net = abwehr_netz($k); $n[$net] = [($n[$net][0] ?? 0) + $e['n'], $k]; }
        return array_column(array_filter($n, fn($x) => $x[0] >= $ab), 1);
    };
    foreach ([['angriff', $netze(array_keys(array_filter(ABWEHR_ARTEN, fn($x) => $x[1] === 'angriff')), 1), ABWEHR_ANGREIFER, 'Angriff von mehreren Seiten', ' verschiedene Netze haben in 15 Minuten nach Schwachstellen gesucht oder Angriffsmuster gesendet.'],
              ['anmeldung', $netze(['anmeldung', 'bremse'], ABWEHR_RATER_AB), ABWEHR_RATER, 'Verteiltes Ausprobieren von Passwörtern', ' verschiedene Netze mit je mindestens ' . ABWEHR_RATER_AB . ' fehlgeschlagenen Anmeldungen in 15 Minuten.']] as [$art, $adr, $grenzen, $titel, $text]) {
        $f = abwehr_faktor($lage, $art);
        if (count($adr) >= $grenzen[0] * $f) $out[] = ['art' => $art, 'stufe' => count($adr) >= $grenzen[1] * $f ? 2 : 1, 'titel' => $titel, 'text' => count($adr) . $text, 'adr' => array_slice($adr, 0, 5)];
    }
    foreach (ABWEHR_MINDEST as $g => $min) {
        $n = abwehr_summe($jeStunde, $g);
        $grenze = abwehr_grenze($g, (int)($lage['ueblich'][$g] ?? 0), abwehr_faktor($lage, $g));
        if ($n < $grenze || in_array($g, array_column($out, 'art'), true)) continue;
        $out[] = ['art' => $g, 'stufe' => 0, 'titel' => 'Ungewöhnlich viele Ereignisse: ' . ABWEHR_GRUPPEN[$g],
                  'text' => $n . ' in einer Stunde, üblich sind bis zu ' . (int)($lage['ueblich'][$g] ?? 0) . '.', 'adr' => []];
    }
    return $out;
}
function abwehr_faktor(array $lage, string $gruppe): float
{
    $f = $lage['faktor'][$gruppe] ?? null;
    return is_array($f) && (int)($f['bis'] ?? 0) > time() ? max(1.0, min(8.0, (float)($f['x'] ?? 1))) : 1.0;
}
/* Anlässe ohne Einfluss auf die Stufe: Mitarbeiterkonto probiert gesperrte Funktionen, gehäufte interne Fehler */
function abwehr_hinweise(array $ereignisse, array $lage): array
{
    $out = []; $konto = []; $fehler = []; $nFehler = 0; $eigene = []; $nEigene = 0;
    foreach ($ereignisse as $e) {
        if ($e['a'] === 'fehler') { $fehler[$e['q']] = true; $nFehler += $e['n']; }
        if ($e['seite'] !== 'mitarbeiter') continue;
        if ($e['gruppe'] === 'angriff' && $e['ip'] !== '' && fw_erlaubt($e['ip'])) { $eigene[$e['ip']] = $e['x']; $nEigene += $e['n']; }
        if ($e['a'] === 'recht' && $e['u'] !== '' && $e['u'] !== 'kunde' && $e['q'] !== '') $konto[$e['u']][$e['q']] = true;
    }
    foreach ($konto as $u => $q) if (count($q) >= ABWEHR_KONTO_AB * abwehr_faktor($lage, 'konto:' . $u)) $out[] = ['art' => 'konto:' . $u, 'stufe' => 0, 'titel' => 'Konto „' . $u . '“ probiert gesperrte Funktionen',
        'text' => count($q) . ' verschiedene Funktionen ohne Berechtigung in 15 Minuten. Bitte beim Mitarbeiter nachfragen – das Konto kann in fremder Hand sein.', 'adr' => []];
    if ($nEigene >= abwehr_faktor($lage, 'eigen')) $out[] = ['art' => 'eigen', 'stufe' => 0, 'titel' => 'Angriffsmuster aus dem eigenen Netz',
        'text' => 'Von einer Adresse, die nie gesperrt wird: ' . implode(', ', array_slice(array_unique($eigene), 0, 3)) . '. Rechner in diesem Netz auf Schadsoftware prüfen.', 'adr' => array_slice(array_keys($eigene), 0, 5)];
    if ($nFehler >= ABWEHR_FEHLER_AB * abwehr_faktor($lage, 'technik')) $out[] = ['art' => 'technik', 'stufe' => 0, 'titel' => 'Gehäufte interne Fehler',
        'text' => $nFehler . ' abgebrochene Anfragen in 15 Minuten: ' . implode(', ', array_slice(array_keys($fehler), 0, 4)) . '.', 'adr' => []];
    return $out;
}

/* Vorfall eintragen oder fortschreiben; true = neu (dann melden) */
function abwehr_vorfall(array &$lage, array $x, int $jetzt): bool
{
    $x += ['adr' => []];   // nicht jeder Anlass hat Adressen
    $l = (array)($lage['vorfaelle'] ?? []);
    foreach ($l as $i => $v) {
        if ($v['art'] !== $x['art'] || (int)$v['t'] < $jetzt - ABWEHR_VORFALL_WIEDER) continue;
        $schlimmer = $x['stufe'] > (int)$v['stufe'];
        $v = ['t' => $jetzt, 'n' => (int)$v['n'] + 1, 'text' => $x['text'], 'stufe' => max((int)$v['stufe'], $x['stufe']),
              'adr' => array_slice(array_values(array_unique([...$x['adr'], ...(array)$v['adr']])), 0, 10)] + ($schlimmer ? ['status' => 'neu'] : []) + $v;
        unset($l[$i]);
        $lage['vorfaelle'] = [$v, ...array_values($l)];
        return $schlimmer;
    }
    $lage['vorfaelle'] = array_slice([['id' => bin2hex(random_bytes(6)), 's' => $jetzt, 't' => $jetzt, 'n' => 1, 'status' => 'neu'] + $x, ...$l], 0, ABWEHR_VORFAELLE_MAX);
    return true;
}
function abwehr_vorfall_eintragen(array $x): void
{
    if (abwehr_lage_aendern(fn(array &$l) => abwehr_vorfall($l, $x, time()))) audit('security', 'Abwehr: ' . $x['titel'] . ' – ' . $x['text'], [], ABWEHR_WER);
}

/* Ein Durchgang. Bewertet höchstens einmal je Minute; $immer für Tests und nach „Jetzt bewerten“. */
function abwehr_waechter(bool $immer = false): void
{
    if (!store_innen() || !abwehr_lernt()) return;   // Kundenseite sammelt nur
    if (!$immer && abwehr_buendeln('waechter', 60) === 0) return;
    $jetzt = time();
    $lage = abwehr_lage();
    $heute = abwehr_dokumente($jetzt - 3600);
    $ereignisse = abwehr_ereignisse($jetzt - ABWEHR_FENSTER, $heute);
    $h = intdiv($jetzt, 3600) * 3600;
    $jeStunde = abwehr_letzte_stunde(abwehr_stunden($jetzt - 3600, $heute), $jetzt);
    // Übliches einmal je Stunde neu lernen
    $ueblich = (int)($lage['gelernt'] ?? 0) < $h ? abwehr_ueblich(abwehr_stunden($jetzt - ABWEHR_LERNTAGE * 86400), $jetzt) : null;
    if ($ueblich !== null) $lage['ueblich'] = $ueblich;
    $anlaesse = abwehr_anlaesse($ereignisse, $jeStunde, $lage);
    $hinweise = abwehr_hinweise($ereignisse, $lage);
    $abgelaufen = (int)($lage['stufe'] ?? 0) > 0 && (int)($lage['bis'] ?? 0) <= $jetzt;
    if ($ueblich === null && !$anlaesse && !$hinweise && !$abgelaufen && (int)($lage['geprueft'] ?? 0) > $jetzt - 600) return;   // nichts Neues: kein Schreibvorgang

    $melden = abwehr_lage_aendern(function (array &$l) use ($jetzt, $h, $ueblich, $anlaesse, $hinweise) {
        $m = [];
        $l['geprueft'] = $jetzt;
        if ($ueblich !== null) { $l['ueblich'] = $ueblich; $l['gelernt'] = $h; }
        $alt = (int)($l['bis'] ?? 0) > $jetzt ? (int)($l['stufe'] ?? 0) : 0;
        $neu = $anlaesse ? max(array_column($anlaesse, 'stufe')) : 0;
        foreach ([...$anlaesse, ...$hinweise] as $x) if (count($m) < ABWEHR_NEU_MAX && abwehr_vorfall($l, $x, $jetzt)) $m[] = $x['titel'] . ' – ' . $x['text'];
        if ((int)($l['hand'] ?? 0) > $jetzt) return $m;   // von Hand gesetzt: bis zum Ablauf nicht anfassen
        if ($neu > 0 && $neu >= $alt) {
            if ($neu > $alt) {
                $grund = implode(' · ', array_column(array_filter($anlaesse, fn($x) => $x['stufe'] > 0), 'titel'));
                abwehr_stufe_setzen($l, $neu, $jetzt + ABWEHR_RUHE, $grund, 'automatisch', $jetzt);
                array_unshift($m, 'Abwehrstufe ' . ABWEHR_STUFEN[$neu] . ': Adressen werden schneller und länger gesperrt');
            } else $l['bis'] = max((int)$l['bis'], $jetzt + ABWEHR_RUHE);
        } elseif ($alt === 0 && (int)($l['stufe'] ?? 0) > 0) {
            abwehr_stufe_setzen($l, 0, 0, '', 'automatisch', $jetzt);
            $m[] = 'Abwehrstufe wieder normal';
        }
        return $m;
    });
    foreach ($melden as $text) audit('security', 'Abwehr: ' . $text, [], ABWEHR_WER);
}
/* Aus der Statusabfrage angemeldeter Mitarbeiter und vor jeder Seite der Anmeldung: Ereignisse der zentralen Anmeldung holen und
   bewerten – beides gebremst, für Installationen ohne den Dienst „postausgang“ zugleich der einzige Auslöser */
function abwehr_anstossen(): void
{
    try { if (empty($GLOBALS['store_tx'])) { abwehr_zentral_abholen(); abwehr_waechter(); viren_ueberwachen(); sperrbericht_anstossen(); } }
    catch (Throwable $e) { store_rollback(); error_log('[wochenangebot] abwehr: ' . $e->getMessage()); }
}
function abwehr_stufe_setzen(array &$l, int $stufe, int $bis, string $grund, string $von, int $jetzt): void
{
    $l['stufe'] = $stufe; $l['bis'] = $bis; $l['grund'] = $grund; $l['von'] = $von; $l['seit'] = $jetzt;
    $l['verlauf'] = array_slice([['t' => $jetzt, 'stufe' => $stufe, 'grund' => $grund, 'von' => $von], ...(array)($l['verlauf'] ?? [])], 0, 20);
}

/* ---------- Anmeldungen der Mitarbeiter: bekannte Länder ---------- */

/* Nach jeder neuen Sitzung (sign_in): Land merken; ein neues Land bei einem Konto mit bekanntem Verlauf melden. Gespeichert werden
   nur Land und Tag – keine Adressen, keine Uhrzeiten, kein Verlauf der einzelnen Anmeldungen. */
function abwehr_anmeldung(array $u): void
{
    try {
        $cc = abwehr_lernt() ? (string)geo_country(client_ip()) : '';
        if ($cc === '' || ($u['id'] ?? '') === '') return;
        $tag = gmdate('Y-m-d');
        $uid = (string)$u['id'];
        $d = store_read('abwehr-konten') ?? [];
        if (($d[$uid][$cc] ?? '') === $tag) return;   // heute schon vermerkt
        $bisher = with_lock('abwehr-konten', function () use ($uid, $cc, $tag) {
            $d = store_read('abwehr-konten') ?? [];
            $grenze = gmdate('Y-m-d', time() - 365 * 86400);
            foreach ($d as $k => $l) { $d[$k] = array_filter((array)$l, fn($t) => $t >= $grenze); if (!$d[$k]) unset($d[$k]); }
            $bisher = array_keys($d[$uid] ?? []);
            $d[$uid][$cc] = $tag;
            store_write('abwehr-konten', $d);
            return $bisher;
        });
        if (!$bisher || in_array($cc, $bisher, true)) return;
        abwehr_vorfall_eintragen(['art' => 'land:' . $u['username'] . ':' . $cc, 'stufe' => 0, 'titel' => 'Anmeldung aus einem neuen Land: „' . $u['username'] . '“',
            'text' => 'Erstmals aus ' . $cc . ', bisher ' . implode(', ', $bisher) . '. Bitte beim Mitarbeiter nachfragen, wenn das unerwartet ist.', 'adr' => [client_ip()]]);
    } catch (Throwable $e) { error_log('[wochenangebot] abwehr-anmeldung: ' . $e->getMessage()); }
}

/* ---------- Übersicht und Bedienung (Modul Sicherheit; der Aufrufer prüft die Rechte) ---------- */

/* Quellen des Sicherheitszentrums: was liefert, zuletzt wann, und was fehlt */
function abwehr_quellen(array $dokumente): array
{
    $z = ['mitarbeiter' => [0, 0], 'kunden' => [0, 0]];
    foreach ($dokumente as $dok) {
        [$seite, , $d] = $dok;
        foreach ($d['liste'] as $e) if (ABWEHR_ARTEN[$e['a']][1] !== 'server') $z[$seite][0] = max($z[$seite][0], $e['t']);
        foreach (abwehr_stunden(time() - 86400, [$dok]) as $arten) $z[$seite][1] += array_sum($arten) - abwehr_summe($arten, 'server');
    }
    $q = [];
    $add = function (string $name, string $stufe, string $text, $t = null) use (&$q) { $q[] = ['name' => $name, 'stufe' => $stufe, 'text' => $text, 't' => $t ? gmdate('Y-m-d\TH:i:s\Z', (int)$t) : null]; };
    $n = fn(int $x) => $x === 1 ? '1 Ereignis in 24 Stunden' : number_format($x, 0, ',', '.') . ' Ereignisse in 24 Stunden';
    $add('Mitarbeiterseite', 'ok', $n($z['mitarbeiter'][1]), $z['mitarbeiter'][0]);
    // Im Internet probiert immer jemand etwas aus: Ein ganzer Tag ohne Ereignis heißt eher, dass nichts ankommt
    if (store_getrennt()) $add('Kundenseite', $z['kunden'][0] > time() - 86400 ? 'ok' : 'warn', $z['kunden'][0] > time() - 86400 ? $n($z['kunden'][1]) : 'seit über 24 Stunden kein Ereignis', $z['kunden'][0]);
    if ($k = abwehr_zentral_quelle()) $add('Zentrale Anmeldung', ...$k);
    $add('Server', ...server_quelle());
    $w = (int)(abwehr_lage()['geprueft'] ?? 0);
    $add('Wächter', !abwehr_lernt() ? 'warn' : ($w > time() - 1800 ? 'ok' : 'warn'), !abwehr_lernt() ? 'ausgeschaltet' : ($w ? ($w > time() - 1800 ? 'bewertet laufend' : 'seit über 30 Minuten still – Dienst „postausgang“ prüfen') : 'noch kein Durchgang'), $w);
    $i = integritaet_stand(false)['result'];
    $krit = (int)($i['counts']['critical'] ?? 0);
    $add('Dateiprüfung', !$i ? 'warn' : ($krit ? 'bad' : 'ok'), !$i ? 'noch keine Prüfung' : ($krit ? $krit . ' kritisch' : 'unauffällig'), $i ? strtotime((string)$i['ranAt']) : null);
    $p = protokoll_pruefung_stand();
    $add('Protokoll-Prüfung', testumgebung() ? 'info' : $p['stufe'], $p['wert'], strtotime((string)((store_read('protokoll-pruefung') ?? [])['t'] ?? '')) ?: null);
    return $q;
}
function abwehr_uebersicht(array $me): array
{
    $kundenSehen = may($me, 'kunden.sehen');
    $dok = abwehr_dokumente(time() - 7 * 86400);
    $stunden = abwehr_stunden(time() - 7 * 86400, $dok);
    $L = abwehr_lage();
    $stufe = abwehr_stufe();
    $letzte = abwehr_letzte_stunde($stunden, time());
    $je = [];
    foreach (ABWEHR_GRUPPEN as $g => $label) {
        $h24 = 0; $t7 = 0;
        foreach ($stunden as $t => $arten) { $n = abwehr_summe($arten, $g); $t7 += $n; if ($t > time() - 86400) $h24 += $n; }
        $je[] = ['key' => $g, 'label' => $label, 'h1' => abwehr_summe($letzte, $g), 'h24' => $h24, 't7' => $t7, 'ueblich' => (int)($L['ueblich'][$g] ?? 0),
                 'grenze' => isset(ABWEHR_MINDEST[$g]) ? abwehr_grenze($g, (int)($L['ueblich'][$g] ?? 0), abwehr_faktor($L, $g)) : null];
    }
    $G = abwehr_gedaechtnis();
    $merkmale = [];
    foreach (['ua' => 'Programm', 'akt' => 'Funktionsname'] as $art => $name) foreach ($G[$art] as $w => $m) {
        $merkmale[] = ['art' => $art, 'name' => $name, 'wert' => (string)$w, 'adressen' => count($m['adr']), 'zustand' => $m['z'], 'wirkt' => abwehr_merkmal_wirkt($m), 'zuletzt' => $m['t']];
    }
    usort($merkmale, fn($a, $b) => [$b['wirkt'], $b['adressen'], $b['zuletzt']] <=> [$a['wirkt'], $a['adressen'], $a['zuletzt']]);
    $wieder = array_filter($G['adr'], fn($a) => (int)$a['n'] > 1);
    uasort($wieder, fn($a, $b) => [(int)$b['n'], (int)$b['t']] <=> [(int)$a['n'], (int)$a['t']]);
    $taeter = [];
    foreach (array_slice($wieder, 0, 12, true) as $k => $a) $taeter[] = ['ip' => (string)$k, 'n' => (int)$a['n'], 'zuletzt' => (int)$a['t'], 'grund' => (string)$a['g'], 'cc' => geo_country(explode('/', (string)$k)[0])];
    return ['lernt' => abwehr_lernt(), 'stufe' => $stufe, 'stufeName' => ABWEHR_STUFEN[$stufe], 'seit' => $stufe ? (int)($L['seit'] ?? 0) : null, 'bis' => $stufe ? (int)$L['bis'] : null,
            'hand' => abwehr_lernt() && (int)($L['hand'] ?? 0) > time() ? (int)$L['hand'] : null,
            'grund' => $stufe ? (string)($L['grund'] ?? '') : '', 'von' => $stufe ? (string)($L['von'] ?? '') : '', 'gruppen' => $je, 'server' => server_karte($stunden),
            // Fehlanmeldungen können von Kunden stammen: deren Adressen nur mit dem Recht „Kunden ansehen“ (wie im Protokoll)
            'vorfaelle' => array_map(fn($v) => ($v['art'] === 'anmeldung' && !$kundenSehen ? ['adr' => []] : []) + $v + ['lernt' => abwehr_art_lernt($v['art'])], array_slice((array)($L['vorfaelle'] ?? []), 0, 30)), 'verlauf' => (array)($L['verlauf'] ?? []),
            'merkmale' => array_slice($merkmale, 0, 60), 'merkmaleGesamt' => count($merkmale), 'merkmalAb' => ABWEHR_MERKMAL_AB,
            'adressenGemerkt' => count($G['adr']), 'wiederholung' => $taeter, 'quellen' => abwehr_quellen($dok), 'tage' => ABWEHR_TAGE];
}
/* Lernt dieser Anlass aus „Fehlalarm“? Nur wo eine Menge gegen eine Grenze steht (abwehr_faktor). Ein neues Anmeldeland oder ein
   erratenes Passwort hat keine Menge, die sich verdoppeln ließe – die Seite verspricht es dort auch nicht. */
function abwehr_art_lernt(string $art): bool
{
    return isset(ABWEHR_MINDEST[$art]) || in_array($art, ['angriff', 'anmeldung', 'eigen', 'technik', 'platte'], true) || preg_match('/^(konto|container):/', $art) === 1;
}
/* Vorfall bewerten (Administrator): gesehen oder Fehlalarm – ein Fehlalarm verdoppelt die Grenze dieses Anlasses für 30 Tage (abwehr_art_lernt) */
function abwehr_vorfall_bewerten(array $me, string $id, string $status): void
{
    if (!in_array($status, ['gesehen', 'fehlalarm'], true)) fail('Unbekannte Bewertung.', 422);
    $v = abwehr_lage_aendern(function (array &$l) use ($me, $id, $status) {
        foreach ((array)($l['vorfaelle'] ?? []) as $i => $v) {
            if ($v['id'] !== $id) continue;
            if ($status === 'fehlalarm' && $v['status'] !== 'fehlalarm' && abwehr_art_lernt($v['art'])) {
                $l['faktor'] = array_filter((array)($l['faktor'] ?? []), fn($f) => (int)($f['bis'] ?? 0) > time());
                $l['faktor'][$v['art']] = ['x' => min(8, 2 * abwehr_faktor($l, $v['art'])), 'bis' => time() + ABWEHR_FEHLALARM_TAGE * 86400];
            }
            $l['vorfaelle'][$i] = ['status' => $status, 'wer' => (string)$me['name'], 'wann' => time()] + $v;
            return $v;
        }
        return null;
    });
    if (!$v) fail('Diesen Vorfall gibt es nicht mehr.', 404);
    audit('security', 'Abwehr: Vorfall „' . $v['titel'] . '“ als ' . ($status === 'gesehen' ? 'gesehen' : 'Fehlalarm') . ' bewertet');
}
/* Gelerntes Merkmal bestätigen (fest), ablehnen (aus) oder wieder selbst lernen lassen (auto) */
function abwehr_merkmal_setzen(string $art, string $wert, string $zustand): void
{
    $was = ['ua' => 'Programm', 'akt' => 'Funktionsname'][$art] ?? null;
    if ($was === null || !in_array($zustand, ['fest', 'aus', 'auto'], true)) fail('Ungültige Angabe.', 422);
    $da = with_lock('abwehr-gedaechtnis', function () use ($art, $wert, $zustand) {
        $G = abwehr_gedaechtnis();
        if (!isset($G[$art][$wert])) return false;
        $G[$art][$wert]['z'] = $zustand;
        store_write('abwehr-gedaechtnis', $G);
        return true;
    });
    if (!$da) fail('Dieses Merkmal gibt es nicht mehr.', 404);
    audit('security', 'Abwehr: ' . $was . ' „' . $wert . '“ ' . ['fest' => 'als Angriffsmerkmal bestätigt', 'aus' => 'abgelehnt – zählt nicht mehr', 'auto' => 'lernt wieder selbst'][$zustand]);
}
/* Abwehrstufe von Hand (Administrator): für eine Stunde bis einen Tag festhalten – auch „normal“; so lange meldet der Wächter nur */
function abwehr_stufe_von_hand(array $me, int $stufe, int $stunden): void
{
    if (!isset(ABWEHR_STUFEN[$stufe]) || !in_array($stunden, [1, 4, 12, 24], true)) fail('Ungültige Angabe.', 422);
    if (!abwehr_lernt()) fail('Die lernende Abwehr ist ausgeschaltet (Firewall-Einstellungen).', 409);
    abwehr_lage_aendern(function (array &$l) use ($me, $stufe, $stunden) {
        abwehr_stufe_setzen($l, $stufe, time() + $stunden * 3600, 'von Hand gesetzt', (string)$me['name'], time());
        $l['hand'] = time() + $stunden * 3600;
    });
    audit('security', 'Abwehrstufe von Hand auf „' . ABWEHR_STUFEN[$stufe] . '“ gesetzt (' . ($stunden === 1 ? '1 Stunde' : $stunden . ' Stunden') . ')');
}
