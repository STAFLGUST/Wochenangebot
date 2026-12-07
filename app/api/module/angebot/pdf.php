<?php
declare(strict_types=1);
/* Angebot als PDF (Modul Angebot): ein Satz für das Einzelangebot (E-Mail-Anhang, Vorschau – lib/einzelangebote.php) und das
   Wochen- bzw. Kundenangebot eines Kunden (Inhaber 04.12.2026: „Angebot senden“ im CRM schickt das Wochenangebot als PDF statt
   als Link). Design wie die Druckliste der Angebotsseite: A4 quer, drei Spalten, Logo und Titel, Blöcke (Angebotsgruppen) mit
   Kopfzeile „€/kg“, Zebrastreifen, Bereiche als Balken, Seitenzahlen, am Seitenfuß die Fußzeile des Briefbogens (druck.php).

   Schnittstelle für andere Module (GR-101): angebot_pdf_kunde($c) – die Angebote eines Kunden als PDF-Anhänge. Inhalt nur aus
   offer_resolve() für genau die Angebote dieses Kunden (customer_offers): Artikelnummer, Bezeichnung, Preis bzw. „auf Anfrage“,
   Zusatzpreise und Sonderpreise – nie Mengen, Chargen, MHD, Bestand oder Einkaufspreise (GR-001, GR-008), nie Preise anderer
   Angebote (GR-002, GR-005). Ein Empfänger ohne Kundenzugang (['ohneZugang' => true] – im CRM Interessent oder Kontakt der
   Akquise) bekommt nur das öffentliche Wochenangebot, solange es öffentlich ist (std_public). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Satz eines Angebots-PDF. $a:
     titel     großer Titel auf Seite 1          unter   Zeile darunter (Kunde, Woche, Stand …)
     fuss      Zeile am Fuß jeder Seite          doktitel Titel des Dokuments (Eigenschaften der Datei)
     bloecke   [['titel' => Gruppe, 'bereich' => Bereich oder '', 'zeilen' => [Zeile]]]
               Zeile: ['code', 'name', 'sub' => [Texte unter der Bezeichnung], 'preis' => Text oder null,
                       'ohnePreis' => Text statt Preis (Vorgabe „auf Anfrage“), 'sonder' => Sonderpreis (rot)]
     schluss   [[Text, fett]] nach der letzten Zeile (Summe, Hinweise, Fracht)
     ziel      kurze Angebote nicht künstlich auf drei Spalten verteilen (Einzelangebot, Vorgabe an)
   Regeln: ein Block beginnt nur, wenn sein Kopf und die erste Zeile in die Spalte passen; passt ein Block, der höchstens eine
   Spalte hoch ist, nicht mehr in den Rest der Spalte, beginnt er in der nächsten. Längere Blöcke laufen über Spalten und Seiten
   weiter (Kopf mit „Forts.“). */
function angebot_pdf_satz(array $a): string
{
    require_once dirname(__DIR__, 2) . '/lib/pdf.php';
    require_once __DIR__ . '/druck.php';
    $pdf = new Pdf();
    $W = $pdf->w; $H = $pdf->h;
    $ML = 28.35; $MT = 25.5; $MB = 34; $GAP = 16; $K = 3;
    $colW = ($W - 2 * $ML - ($K - 1) * $GAP) / $K;
    $wCode = 38; $wPrice = 52; $wName = $colW - $wCode - $wPrice - 8;
    $LH = 10.4; $FS = 8.6;
    $KOPF = 18;      // Kopf eines Blocks (Titel, „€/kg“, Linie)
    $BEREICH = 17;   // Balken eines Bereichs
    $ABSTAND = 6;    // vor einem Block mitten in der Spalte
    // Text auf eine Breite kürzen (mit „…“) – lange Titel, Firmen oder Artikelnummern laufen sonst über Spalten und Seitenrand
    $fit = function (string $t, float $size, float $max, bool $bold = false): string {
        if (Pdf::width($t, $size, $bold) <= $max) return $t;
        while ($t !== '' && Pdf::width($t . '…', $size, $bold) > $max) $t = mb_substr($t, 0, -1);
        return rtrim($t) . '…';
    };

    // Bausteine: Zeilen je Block (Höhe gemessen), Abschlusstexte
    $bloecke = []; $total = 0; $bereichVor = '';
    foreach (array_values($a['bloecke']) as $bi => $b) {
        $zeilen = [];
        foreach (array_values($b['zeilen']) as $i => $p) {
            $lines = Pdf::wrap((string)$p['name'], $FS, $wName);
            $eigen = Pdf::width((string)$p['code'], $FS) > $wCode - 6;   // lange (freie) Artikelnummer: eigene Zeile über der Bezeichnung statt Überlappung
            $sub = [];
            foreach ($p['sub'] ?? [] as $s) foreach (Pdf::wrap((string)$s, 7.4, $colW - $wCode - 4) as $l) $sub[] = $l;
            $h = 4.6 + (count($lines) + ($eigen ? 1 : 0)) * $LH + count($sub) * 9;
            $zeilen[] = ['t' => 'row', 'p' => $p, 'lines' => $lines, 'sub' => $sub, 'h' => $h, 'z' => $i % 2 === 0, 'eigen' => $eigen, 'b' => $bi];
            $total += $h;
        }
        if (!$zeilen) continue;
        $bereich = trim((string)($b['bereich'] ?? ''));
        $bloecke[] = ['titel' => (string)$b['titel'], 'bereich' => $bereich !== '' && $bereich !== $bereichVor ? $bereich : '', 'zeilen' => $zeilen,
                      'h' => array_sum(array_column($zeilen, 'h'))];
        if ($bereich !== '') $bereichVor = $bereich;
    }
    $tailLines = [];
    foreach ($a['schluss'] ?? [] as [$t, $b]) foreach (Pdf::wrap((string)$t, 8, $colW, (bool)$b) as $l) $tailLines[] = [$l, (bool)$b];
    $tailH = 10 + count($tailLines) * 10.5;

    // Spalten füllen: Seite 1 mit Kopf
    $headH = 58;
    $top = fn(int $page) => $MT + ($page === 0 ? $headH : 0);
    $ziel = ($a['ziel'] ?? true) ? max(170, $total / $K + 30) : INF;
    // Fußzeile des Briefbogens wie im Druck der Angebotsseite: auf jeder Seite oder nur auf der letzten – der Platz dafür wird
    // freigehalten
    $fuss = druck_fuss();
    $fussH = druck_fuss_pdf_hoehe($fuss, $W - 2 * $ML);
    $setzen = function (int $seiten) use ($bloecke, $tailH, $K, $top, $H, $MB, $ziel, $fuss, $fussH, $KOPF, $BEREICH, $ABSTAND): array {
        $bottom = fn(int $page) => $H - $MB - ($fussH > 0 && ($fuss['modus'] === 'jede' || $page >= $seiten - 1) ? $fussH + 6 : 0);
        $pages = [[[]]]; $pg = 0; $col = 0; $y = $top(0);
        // Grenze der laufenden Spalte: auf Seite 1, solange es nur sie gibt, höchstens das Ziel (kurze Angebote nicht auf drei Spalten)
        $grenze = function () use (&$pages, &$pg, $bottom, $top, $ziel, $KOPF): float {
            return $pg === 0 && count($pages) === 1 ? min($bottom(0), $top(0) + $KOPF + $ziel) : $bottom($pg);
        };
        $neueSpalte = function () use (&$pages, &$pg, &$col, &$y, $K, $top) {
            $col++;
            if ($col >= $K) { $pages[] = [[]]; $pg++; $col = 0; } else $pages[$pg][$col] = [];
            $y = $top($pg);
        };
        $mitZeile = function () use (&$pages, &$pg, &$col): bool {
            foreach ($pages[$pg][$col] as $it) if ($it['t'] === 'row') return true;
            return false;
        };
        foreach ($bloecke as $bi => $b) {
            if ($pages[$pg][$col]) {   // Block beginnt mitten in einer Spalte
                $kopfH = $ABSTAND + $KOPF + ($b['bereich'] !== '' ? $BEREICH : 0);
                $spalte = $bottom($pg) - $top($pg);
                $ganz = $y + $kopfH + $b['h'] <= $grenze();
                $anfang = $y + $kopfH + $b['zeilen'][0]['h'] <= $grenze();
                if (!$anfang || (!$ganz && $kopfH - $ABSTAND + $b['h'] <= $spalte)) $neueSpalte();
                else $y += $ABSTAND;
            }
            if ($b['bereich'] !== '') { $pages[$pg][$col][] = ['t' => 'bereich', 'text' => $b['bereich'], 'y' => $y]; $y += $BEREICH; }
            $pages[$pg][$col][] = ['t' => 'kopf', 'b' => $bi, 'forts' => false, 'y' => $y]; $y += $KOPF;
            foreach ($b['zeilen'] as $r) {
                if ($mitZeile() && $y + $r['h'] > $grenze()) {
                    $neueSpalte();
                    $pages[$pg][$col][] = ['t' => 'kopf', 'b' => $bi, 'forts' => true, 'y' => $y]; $y += $KOPF;
                }
                $pages[$pg][$col][] = $r + ['y' => $y];
                $y += $r['h'];
            }
        }
        if ($y + $tailH > $bottom($pg)) { $neueSpalte(); $y += $KOPF; }
        $pages[$pg][$col][] = ['t' => 'tail', 'y' => $y + 8];
        return $pages;
    };
    // „nur letzte Seite“: welche Seite die letzte ist, steht erst nach dem Satz fest – Seitenzahl annehmen und prüfen.
    // Passt alles nur ohne Fußzeile auf eine Seite weniger, gilt der vorige Versuch (dessen letzte Seite hält den Platz frei).
    $pages = null;
    for ($n = 1; $n <= 200; $n++) {
        $versuch = $setzen($n);
        if (count($versuch) < $n && $pages !== null) break;
        $pages = $versuch;
        if (count($versuch) === $n) break;
    }

    $n = count($pages);
    foreach ($pages as $pi => $cols) {
        if ($pi > 0) $pdf->addPage();
        if ($pi === 0) {
            $lh = $pdf->jpeg(dirname(__DIR__, 2) . '/lib/druck-logo.jpg', $ML, $MT, 135);
            $tx = $ML + 135 + 16;
            $pdf->text($tx, $MT + 19, $fit((string)$a['titel'], 15, $W - $ML - $tx, true), 15, true);
            $pdf->text($tx, $MT + 34, $fit((string)$a['unter'], 8.6, $W - $ML - $tx), 8.6, false, '#555555');
            $pdf->line($ML, $MT + max($lh, 40) + 8, $W - $ML, $MT + max($lh, 40) + 8, 1.4, '#8c1d2c');
        }
        foreach ($cols as $ci => $items) {
            $x = $ML + $ci * ($colW + $GAP);
            foreach ($items as $it) {
                if ($it['t'] === 'tail') {
                    $ty = $it['y'];
                    foreach ($tailLines as [$l, $b]) { $ty += 10.5; $pdf->text($x + 3, $ty, $l, 8, $b, $b ? '#111111' : '#444444'); }
                    continue;
                }
                if ($it['t'] === 'bereich') {
                    $pdf->rect($x, $it['y'], $colW, 13, '#8c1d2c');
                    $pdf->text($x + 5, $it['y'] + 9.3, $fit($it['text'], 8.4, $colW - 10, true), 8.4, true, '#ffffff');
                    continue;
                }
                if ($it['t'] === 'kopf') {
                    $hy = $it['y'] + 11;
                    $f = $it['forts'] ? ' (Forts.)' : '';
                    $pdf->text($x + 3, $hy, $fit($bloecke[$it['b']]['titel'], 9.2, $colW - 60 - ($f !== '' ? Pdf::width($f, 9.2, true) : 0), true) . $f, 9.2, true);
                    $pdf->text($x + $colW - 4, $hy, '€/kg', 8, true, '#111111', 'r');
                    $pdf->line($x, $hy + 4.5, $x + $colW, $hy + 4.5, 1.1);
                    continue;
                }
                $p = $it['p']; $ry = $it['y'];
                if ($it['z']) $pdf->rect($x, $ry, $colW, $it['h'], '#f1f1ee');
                $by = $ry + 3 + $LH - 2.2;
                $code = (string)$p['code'];
                $pdf->text($x + 3, $by, $it['eigen'] ? $fit($code, $FS, $colW - $wPrice - 8) : $code, $FS);
                if ($it['eigen']) $by += $LH;
                foreach ($it['lines'] as $li => $l) $pdf->text($x + $wCode, $by + $li * $LH, $l, $FS);
                foreach ($it['sub'] as $si => $sl) $pdf->text($x + $wCode, $by + count($it['lines']) * $LH - 1 + $si * 9, $sl, 7.4, false, '#555555');
                if (($p['preis'] ?? null) !== null) $pdf->text($x + $colW - 4, $by, (string)$p['preis'], $FS + .2, true, !empty($p['sonder']) ? '#b42318' : '#111111', 'r');
                else $pdf->text($x + $colW - 4, $by, (string)($p['ohnePreis'] ?? 'auf Anfrage'), 7.4, false, '#666666', 'r');
            }
        }
        if ($fussH > 0 && ($fuss['modus'] === 'jede' || $pi === $n - 1)) druck_fuss_pdf($pdf, $fuss, $ML, $H - $MB - $fussH + 8, $W - 2 * $ML);
        $fy = $H - 16;
        $pdf->text($ML, $fy, $fit((string)$a['fuss'], 7, $W - 2 * $ML - 70), 7, false, '#777777');
        $pdf->text($W - $ML, $fy, 'Seite ' . ($pi + 1) . ' von ' . $n, 7, false, '#777777', 'r');
    }
    return $pdf->output((string)($a['doktitel'] ?? $a['titel']));
}

/* Preis als Text für das PDF: Betrag, „auf Anfrage“ oder „–“ (ohne Preis) */
function angebot_pdf_preis(array $p): array
{
    $st = $p['status'] ?? '';
    if ($st === 'value') return ['preis' => de_num((float)$p['value']), 'kurz' => de_num((float)$p['value']) . ' €/kg'];
    return ['preis' => null, 'ohnePreis' => $st === 'request' ? 'auf Anfrage' : '–', 'kurz' => $st === 'request' ? 'auf Anfrage' : 'ohne Preis'];
}

/* Ein aufgelöstes Angebot (offer_resolve) als PDF: Gruppen in der Reihenfolge des Angebots, Artikel in ihrer Reihenfolge.
   $fuer: Firma des Empfängers (oder ''), $woche: mail_week() bzw. null, $stand: Zeitpunkt der Veröffentlichung */
function angebot_pdf_angebot(array $off, string $fuer, ?array $woche, ?string $stand): string
{
    global $CFG;
    $m = $off['meta'] ?? [];
    $name = (string)($m['offerName'] ?? 'Wochenangebot');
    $kw = !empty($m['week']) && !empty($m['year']) ? 'KW ' . (int)$m['week'] . '/' . (int)$m['year'] : '';
    $titel = !empty($m['sonder']) && trim((string)($m['title'] ?? '')) !== '' ? trim((string)$m['title']) : trim($name . ' ' . $kw);
    $woText = $woche && empty($m['sonder']) && (int)$woche['week'] === (int)($m['week'] ?? 0) ? 'Angebotswoche ' . $woche['from'] . '–' . $woche['to'] : '';
    $standText = $stand ? 'Stand ' . date('d.m.Y', strtotime($stand) ?: time()) : '';
    $unter = implode(' · ', array_filter([$fuer !== '' ? 'Angebot für ' . $fuer : '', $woText, $standText, 'Preise in € je kg']));
    $gruppen = [];
    foreach ($off['groups'] ?? [] as $g) $gruppen[$g['id']] = ['titel' => (string)$g['name'], 'bereich' => (string)($g['section'] ?? ''), 'zeilen' => []];
    foreach ($off['items'] ?? [] as $it) {
        if (!isset($gruppen[$it['groupId'] ?? ''])) continue;
        $pr = angebot_pdf_preis($it['price'] ?? []);
        $sub = [];
        $alt = is_array($it['altPrices'] ?? null) ? $it['altPrices'] : [];
        if ($alt || (($it['price']['label'] ?? '') !== '')) {   // Zusatzpreise (z. B. Flug/Schiff) wie im Druck der Angebotsseite
            $sub[] = implode(' · ', array_map(fn($x) => (($x['label'] ?? '') !== '' ? $x['label'] : 'Preis') . ': ' . angebot_pdf_preis($x)['kurz'], array_merge([$it['price']], $alt)));
        }
        if (!empty($it['sale'])) $sub[] = 'Sonderposten – solange der Vorrat reicht' . (isset($it['regular']) ? ' · statt ' . de_num((float)$it['regular']) . ' €/kg' : '');
        $gruppen[$it['groupId']]['zeilen'][] = ['code' => (string)($it['code'] ?? ''), 'name' => (string)$it['name'], 'sub' => $sub,
                                               'preis' => $pr['preis'], 'ohnePreis' => $pr['ohnePreis'] ?? null, 'sonder' => !empty($it['sale'])];
    }
    $schluss = [['Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.', false]];
    foreach (fracht_hinweis() as $l) $schluss[] = [$l, false];
    return angebot_pdf_satz(['titel' => $titel, 'unter' => $unter, 'bloecke' => array_values($gruppen), 'schluss' => $schluss, 'ziel' => false,
                             'fuss' => ($CFG['company'] ?? '') . ' · ' . $titel . ' · Preise in € je kg', 'doktitel' => $titel]);
}
/* Dateiname: Name des Angebots und Woche, nur Buchstaben, Ziffern, „-“ und „_“ */
function angebot_pdf_name(array $off): string
{
    $m = $off['meta'] ?? [];
    $t = (string)($m['offerName'] ?? 'Wochenangebot') . (!empty($m['week']) && !empty($m['year']) ? '_KW' . (int)$m['week'] . '_' . (int)$m['year'] : '');
    $t = strtr($t, ['ä' => 'ae', 'ö' => 'oe', 'ü' => 'ue', 'Ä' => 'Ae', 'Ö' => 'Oe', 'Ü' => 'Ue', 'ß' => 'ss', ' ' => '_']);
    $t = trim(preg_replace('/[^A-Za-z0-9_-]+/', '', $t) ?? '', '_-');
    return ($t !== '' ? mb_substr($t, 0, 80) : 'Angebot') . '.pdf';
}
/* Warum bekommt ein Kunde sein Angebot nicht als PDF? '' = er bekommt es. Wie wochenmail_grund, aber ohne Portalzugang: das
   PDF braucht keine Anmeldung. Wer sich vom Wochenangebot abgemeldet hat, bekommt es auch so nicht. */
function angebot_pdf_grund(array $c): string
{
    if (!empty($c['ohneZugang'])) return std_public() ? '' : 'Das Wochenangebot ist nicht öffentlich – ohne Kundenzugang gibt es kein Angebot zum Senden';
    if (empty($c['active'])) return 'Kunde inaktiv';
    if (!customer_offers($c)) return 'kein Angebot freigeschaltet';
    if (array_key_exists('mailAngebot', $c) && empty($c['mailAngebot'])) return !empty($c['abgemeldet']) ? 'hat sich vom Wochenangebot abgemeldet' : 'Wochenangebot per E-Mail nicht gewünscht';
    return '';
}
/* Schnittstelle: die Angebote eines Kunden als PDF-Anhänge [['name', 'type', 'data', 'titel']] – je freigeschaltetem Angebot
   eines (customer_offers, aufgelöst mit offer_resolve); ohne Kundenzugang nur das öffentliche Wochenangebot. Leere Angebote
   (z. B. alle Artikel ausgeblendet) fehlen. 409 ohne veröffentlichtes Angebot, 422 mit Grund (angebot_pdf_grund). */
function angebot_pdf_kunde(array $c): array
{
    $g = angebot_pdf_grund($c);
    if ($g !== '') fail(!empty($c['ohneZugang']) ? "$g." : "Für „{$c['firma']}“ ist das nicht möglich: $g.", 422);
    $pub = store_read('angebot');
    if (!$pub) fail('Es ist noch kein Angebot veröffentlicht.', 409);
    $ids = !empty($c['ohneZugang']) ? [OFFER_STD] : customer_offers($c);
    $woche = mail_week();
    $fuer = (string)($c['firma'] ?? '');
    $out = [];
    foreach ($ids as $id) {
        $def = offer_def($id);
        if (!$def) continue;
        $off = offer_resolve($pub, $def);
        if (!$off['items']) continue;
        $titel = trim((string)($off['meta']['offerName'] ?? 'Wochenangebot'));
        $out[] = ['name' => angebot_pdf_name($off), 'type' => 'application/pdf', 'data' => angebot_pdf_angebot($off, $fuer, $woche, $pub['publishedAt'] ?? null), 'titel' => $titel];
    }
    if (!$out) fail('Im veröffentlichten Angebot steht für diesen Kunden kein Artikel.', 422);
    // gleiche Dateinamen (zwei Angebote mit gleichem Namen) unterscheidbar machen
    $namen = [];
    foreach ($out as $i => $x) { $n = $x['name']; $k = 2; while (isset($namen[$n])) $n = preg_replace('/\.pdf$/', '', $x['name']) . '_' . $k++ . '.pdf'; $namen[$n] = true; $out[$i]['name'] = $n; }
    return $out;
}
