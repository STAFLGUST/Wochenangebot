<?php
declare(strict_types=1);
/* Aktionen: Leergut · Leergutkonten und Abstimmung (Oberfläche leergut.intern, Daten und Regeln in
   app/api/module/leergut/leergut.php)
   Rechte (GR-103): leergut.sehen – Übersicht, Konten mit Bewegungen, Abstimmungen, Abschreibungen, Bilanz, CSV;
                    leergut.bearbeiten – Bewegungen buchen und stornieren, Auszüge erfassen und Status setzen,
                                         Abschreibungen und Inventur erfassen und ändern, Dachser-Liste einlesen;
                    leergut.verwalten – Partner und Lademittel (Werte) pflegen, Datenpaket übernehmen, Kontoauszug aus Excel einlesen.
   Gleichzeitiges Bearbeiten: Abstimmungen, Abschreibungen und Inventur tragen „rev“; ein veralteter Stand bekommt 409.
   Bewegungen werden nie geändert oder gelöscht, nur storniert (Status statt Löschen) – auch beim WinAB-Abgleich.
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Index eines Eintrags einer Liste oder 404 */
function lg_index(array $doc, $id, string $was): int
{
    $id = is_string($id) ? $id : '';
    foreach ($doc['liste'] as $i => $e) if (($e['id'] ?? '') === $id && $id !== '') return $i;
    fail("$was nicht gefunden.", 404);
    return -1;
}
/* Veralteter Stand eines Eintrags → 409 mit dem aktuellen Eintrag */
function lg_rev_pruefen(array $b, array $alt, string $was): void
{
    if (array_key_exists('rev', $b) && (int)$b['rev'] !== (int)($alt['rev'] ?? 0))
        respond(['ok' => false, 'code' => 'konflikt', 'error' => "$was wurde inzwischen von " . ($alt['geaendert']['von'] ?? 'jemand anderem') . ' geändert. Bitte neu laden.', 'eintrag' => $alt], 409);
}
function lg_partner_name(array $stamm, string $id): string
{
    foreach ($stamm['partner'] as $p) if ($p['id'] === $id) return (string)$p['name'];
    return $id;
}

/* CSV (UTF-8 mit BOM, für Excel) als Download senden und beenden */
function lg_csv_senden(string $csv, string $dateiname): void
{
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="' . $dateiname . '"');
    header('Cache-Control: private, no-store');
    header('X-Content-Type-Options: nosniff');
    echo $csv;
    exit;
}

switch ($action) {
        /* Start: Stammdaten, Konten mit Salden, Abstimmungen mit Fristen, Abschreibungen, Inventur, eigene Rechte */
        case 'leergut_start': {
            $me = require_perm('leergut.sehen');
            header('Cache-Control: no-store');
            $heute = date('Y-m-d');
            $stamm = lg_stamm(); $bew = lg_doc('leergut-bewegungen')['liste']; $abst = lg_doc('leergut-abstimmungen')['liste'];
            $np = lg_nach_partner($bew);
            $lgStamm = lg_partner_stamm($stamm['partner']);
            respond(['ok' => true, 'heute' => $heute, 'name' => $me['name'],
                     'rechte' => ['bearbeiten' => may($me, 'leergut.bearbeiten'), 'verwalten' => may($me, 'leergut.verwalten')],
                     'mandanten' => LG_MANDANTEN, 'arten' => LG_ARTEN, 'typen' => LG_TYPEN, 'abstStatus' => LG_ABST_STATUS, 'abschrStatus' => LG_ABSCHR_STATUS,
                     'lademittel' => $stamm['lademittel'], 'partner' => $stamm['partner'], 'konten' => lg_konten($stamm, $bew, $abst, $heute),
                     'versand' => (object)$lgStamm[0],        // Versandart je Partner laut Lieferanten- bzw. Kundenstamm (nur Anzeige)
                     'winabBestand' => (object)$lgStamm[1],   // Lademittelbestand laut WinAB-Stammdaten je Partner: [[Nr., Stück], …] (nur Anzeige)
                     'abstimmungen' => array_map(function ($a) use ($np, $heute) { return lg_abstimmung_aus($a, $np, $heute); }, $abst),
                     'abschreibungen' => lg_doc('leergut-abschreibungen')['liste'], 'inventur' => lg_doc('leergut-inventur')['liste'],
                     'leer' => !$stamm['partner'] && !$bew]);
        }

        /* Konto eines Partners: alle Bewegungen (auch stornierte, nach Datum) und seine Abstimmungen */
        case 'leergut_konto': {
            require_perm('leergut.sehen');
            header('Cache-Control: no-store');
            $stamm = lg_stamm();
            $p = lg_partner_finden($stamm, $_GET['partner'] ?? '');
            $bew = lg_doc('leergut-bewegungen')['liste'];
            $eigene = array_values(array_filter($bew, function ($b) use ($p) { return $b['partner'] === $p['id']; }));
            usort($eigene, function ($a, $b) { return [$a['datum'], $a['erfasst']['t'] ?? ''] <=> [$b['datum'], $b['erfasst']['t'] ?? '']; });
            $np = lg_nach_partner($bew); $heute = date('Y-m-d');
            $abst = array_values(array_filter(lg_doc('leergut-abstimmungen')['liste'], function ($a) use ($p) { return $a['partner'] === $p['id']; }));
            usort($abst, function ($a, $b) { return strcmp($b['stichtag'], $a['stichtag']); });
            respond(['ok' => true, 'partner' => $p, 'bewegungen' => $eigene, 'abstimmungen' => array_map(function ($a) use ($np, $heute) { return lg_abstimmung_aus($a, $np, $heute); }, $abst)]);
        }

        /* Bilanz zum Stichtag: Salden aller Konten, eigener Bestand (Inventur), Summen und Wert */
        case 'leergut_bilanz': {
            require_perm('leergut.sehen');
            header('Cache-Control: no-store');
            $tag = lg_datum($_GET['stichtag'] ?? date('Y-m-d'), 'Stichtag');
            respond(['ok' => true, 'bilanz' => lg_bilanz($tag, lg_stamm(), lg_doc('leergut-bewegungen')['liste'], lg_doc('leergut-abstimmungen')['liste'], lg_doc('leergut-inventur')['liste'])]);
        }

        /* Bilanz zum Stichtag, „Leergut bei Kunden“ (Abholliste, liste = kunden) oder Tagesabgleich eines WinAB-Kontos (liste = tagesabgleich, braucht verwalten) als CSV (Excel), im Protokoll vermerkt */
        case 'leergut_export': {
            require_perm('leergut.sehen', true);
            $b = body();
            $stamm = lg_stamm();
            $liste = lg_wahl($b['liste'] ?? 'bilanz', ['bilanz', 'kunden', 'tagesabgleich'], 'Liste');
            if ($liste === 'tagesabgleich') {
                // gleiche Eingaben und gleiche Berechnung wie die Vorschau des Kontoauszugs; schreibt nichts
                require_perm('leergut.verwalten', true);
                $k = lg_konto_pruefen($b, $stamm);
                if ($k['fehler']) respond(['ok' => false, 'error' => 'Die Datei enthält Fehler.', 'fehler' => $k['fehler']], 422);
                if ($k['modus'] !== 'vergleich') fail('Der Tagesabgleich gilt nur für Konten mit WinAB-Nummer.', 422);
                $ta = lg_tagesabgleich($k, lg_nach_partner(lg_doc('leergut-bewegungen')['liste'])[(string)$k['partner']['id']] ?? []);
                audit('leergut', 'Leergut: Tagesabgleich ' . $k['partner']['name'] . ' als CSV heruntergeladen (' . $ta['tageAbweichend'] . ' abweichende Tage)');
                lg_csv_senden(lg_csv_tagesabgleich($ta, $stamm), 'Leergut-Tagesabgleich_' . date('Y-m-d') . '.csv');
            }
            if ($liste === 'kunden') {
                $heute = date('Y-m-d');
                $zeilen = lg_kunden_leergut($stamm, lg_doc('leergut-bewegungen')['liste'], $heute);
                audit('leergut', 'Leergut: Leergut bei Kunden als CSV heruntergeladen (' . plural_de(count($zeilen), 'Kunde', 'Kunden') . ')');
                lg_csv_senden(lg_csv_kunden($zeilen, $stamm), 'Leergut-Kunden_' . $heute . '.csv');
            }
            $tag = lg_datum($b['stichtag'] ?? date('Y-m-d'), 'Stichtag');
            $bil = lg_bilanz($tag, $stamm, lg_doc('leergut-bewegungen')['liste'], lg_doc('leergut-abstimmungen')['liste'], lg_doc('leergut-inventur')['liste']);
            audit('leergut', 'Leergut: Bilanz zum ' . $tag . ' als CSV heruntergeladen (' . plural_de(count($bil['zeilen']), 'Konto', 'Konten') . ')');
            lg_csv_senden(lg_csv_bilanz($bil, $stamm), 'Leergut-Bilanz_' . $tag . '.csv');
        }

        /* Bewegung buchen (immer neu; Ändern = stornieren und neu buchen) */
        case 'leergut_bewegung_save': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            [$row, $name] = with_lock('leergut-bewegungen', function () use ($b, $me) {
                $stamm = lg_stamm();
                $row = lg_bewegung_pruefen($b, $stamm);
                $doc = lg_doc('leergut-bewegungen');
                if (count($doc['liste']) >= LG_MAX_BEWEGUNGEN) fail('Zu viele Bewegungen.', 422);
                $row = ['id' => lg_id('b')] + $row + ['quelle' => 'hand', 'erfasst' => lg_wer($me), 'storno' => null];
                $doc['liste'][] = $row;
                lg_schreiben('leergut-bewegungen', $doc);
                return [$row, lg_partner_name($stamm, $row['partner'])];
            });
            audit('leergut', 'Leergut: Bewegung gebucht – ' . $name . ', ' . $row['datum'] . ' (' . (LG_TYPEN[$row['typ']] ?? $row['typ']) . ')');
            respond(['ok' => true, 'bewegung' => $row]);
        }

        /* Bewegung stornieren (bleibt sichtbar, zählt nicht mehr) */
        case 'leergut_bewegung_storno': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            $grund = lg_text($b['grund'] ?? '', 300, 'Grund');
            if ($grund === '') fail('Bitte einen Grund für das Stornieren angeben.', 422);
            [$row, $name] = with_lock('leergut-bewegungen', function () use ($b, $me, $grund) {
                $doc = lg_doc('leergut-bewegungen');
                $i = lg_index($doc, $b['id'] ?? '', 'Bewegung');
                if (!empty($doc['liste'][$i]['storno'])) fail('Diese Bewegung ist schon storniert.', 409);
                $doc['liste'][$i]['storno'] = lg_wer($me) + ['grund' => $grund];
                lg_schreiben('leergut-bewegungen', $doc);
                return [$doc['liste'][$i], lg_partner_name(lg_stamm(), $doc['liste'][$i]['partner'])];
            });
            audit('leergut', 'Leergut: Bewegung storniert – ' . $name . ', ' . $row['datum']);
            respond(['ok' => true, 'bewegung' => $row]);
        }

        /* Auszug eines Partners erfassen (ohne id) oder ändern (id + rev): Saldo laut Partner, Status, Frist */
        case 'leergut_abstimmung_save': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            [$a, $name] = with_lock('leergut-bewegungen', function () use ($b, $me) {
                $stamm = lg_stamm(); $doc = lg_doc('leergut-abstimmungen');
                $id = (string)($b['id'] ?? '');
                $alt = null; $i = null;
                if ($id !== '') { $i = lg_index($doc, $id, 'Abstimmung'); $alt = $doc['liste'][$i]; lg_rev_pruefen($b, $alt, 'Die Abstimmung'); }
                elseif (count($doc['liste']) >= LG_MAX_ABSTIMMUNGEN) fail('Zu viele Abstimmungen.', 422);
                $a = lg_abstimmung_pruefen($b, $alt, $stamm);
                $np = lg_nach_partner(lg_doc('leergut-bewegungen')['liste']);
                // Schnappschuss unseres Saldos (GR-106): nur beim Erfassen bzw. bei anderem Stichtag oder Partner neu, sonst bleibt der Stand der Erfassung
                if ($alt === null || !isset($alt['eigen']) || $alt['stichtag'] !== $a['stichtag'] || $alt['partner'] !== $a['partner'])
                    $a['eigen'] = lg_saldo_bis($np[$a['partner']] ?? [], $a['stichtag']);
                if ($alt === null) {
                    $a = ['id' => lg_id('a')] + $a + ['erfasst' => lg_wer($me), 'verlauf' => []];
                    lg_verlauf($a, $me, 'erfasst (' . LG_ABST_STATUS[$a['status']] . ')');
                } else {
                    if (($alt['status'] ?? 'offen') !== $a['status']) lg_verlauf($a, $me, 'Status: ' . (LG_ABST_STATUS[$alt['status'] ?? 'offen'] ?? '') . ' → ' . LG_ABST_STATUS[$a['status']]);
                    elseif (($alt['saldo'] ?? []) != $a['saldo'] || $alt['stichtag'] !== $a['stichtag']) lg_verlauf($a, $me, 'Saldo oder Stichtag geändert');
                }
                $a['rev'] = (int)($a['rev'] ?? 0) + 1;
                $a['geaendert'] = lg_wer($me);
                if ($i === null) $doc['liste'][] = $a; else $doc['liste'][$i] = $a;
                lg_schreiben('leergut-abstimmungen', $doc);
                return [lg_abstimmung_aus($a, $np, date('Y-m-d')), lg_partner_name($stamm, $a['partner'])];
            });
            audit('leergut', 'Leergut: Abstimmung ' . $name . ' zum ' . $a['stichtag'] . ' gespeichert (' . LG_ABST_STATUS[$a['status']] . ')');
            respond(['ok' => true, 'abstimmung' => $a]);
        }

        /* Dachser-Abschreibung erfassen oder ändern (Status, WinAB-Auftrag, Notiz) */
        case 'leergut_abschreibung_save': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            $d = with_lock('leergut-bewegungen', function () use ($b, $me) {
                $stamm = lg_stamm(); $doc = lg_doc('leergut-abschreibungen');
                $id = (string)($b['id'] ?? '');
                $alt = null; $i = null;
                if ($id !== '') { $i = lg_index($doc, $id, 'Abschreibung'); $alt = $doc['liste'][$i]; lg_rev_pruefen($b, $alt, 'Die Abschreibung'); }
                elseif (count($doc['liste']) >= LG_MAX_ABSCHREIBUNGEN) fail('Zu viele Abschreibungen.', 422);
                $d = lg_abschreibung_pruefen($b, $alt, $stamm);
                if ($alt === null) { $d = ['id' => lg_id('d')] + $d + ['erfasst' => lg_wer($me), 'verlauf' => []]; lg_verlauf($d, $me, 'erfasst'); }
                elseif (($alt['status'] ?? 'offen') !== $d['status']) lg_verlauf($d, $me, 'Status: ' . (LG_ABSCHR_STATUS[$alt['status'] ?? 'offen'] ?? '') . ' → ' . LG_ABSCHR_STATUS[$d['status']]);
                $d['rev'] = (int)($d['rev'] ?? 0) + 1;
                $d['geaendert'] = lg_wer($me);
                if ($i === null) $doc['liste'][] = $d; else $doc['liste'][$i] = $d;
                lg_schreiben('leergut-abschreibungen', $doc);
                return $d;
            });
            audit('leergut', 'Leergut: Abschreibung ' . $d['empfaenger'] . ' vom ' . $d['zugestellt'] . ' gespeichert (' . LG_ABSCHR_STATUS[$d['status']] . ')');
            respond(['ok' => true, 'abschreibung' => $d]);
        }

        /* Dachser-Liste „Unterkonto-Vorspediteur“ (Text der Mail oder .eml) einlesen: Vorschau schreibt nichts; übernommen
           werden neue Fälle und fehlende Lademittel offener Fälle, Abweichungen werden nur gemeldet (lg_dachser_abgleich) */
        case 'leergut_dachser_import': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            $text = is_string($b['text'] ?? null) ? $b['text'] : '';
            if (trim($text) === '') fail('Bitte den Text der Mail „Infos von Fa. DACHSER“ einfügen oder die Mail als Datei wählen.', 422);
            if (strlen($text) > LG_MAX_DACHSER_TEXT) fail('Der Text ist zu lang (höchstens 2 MB).', 422);
            $vorschau = !empty($b['vorschau']);
            $klar = lg_mail_text($text);
            $l = lg_dachser_lesen($klar, lg_stamm());
            if ($l['fehler']) {
                if ($vorschau) respond(['ok' => true, 'fehler' => $l['fehler']]);
                respond(['ok' => false, 'error' => 'Die Liste enthält unlesbare Zeilen – nichts übernommen.', 'fehler' => $l['fehler']], 422);
            }
            if (!$l['zeilen']) fail('Im Text steht keine Dachser-Liste mit Abschreibungen „lt. Empfänger“.', 422);
            $erg = with_lock('leergut-bewegungen', function () use ($l, $me, $vorschau) {
                $doc = lg_doc('leergut-abschreibungen');
                [$liste, $z, $abw, $summe, $doppelt] = lg_dachser_abgleich($l, $doc['liste'], $me);
                if (count($liste) > LG_MAX_ABSCHREIBUNGEN) fail('Zu viele Abschreibungen.', 422);
                if (!$vorschau && ($z['neu'] || $z['ergaenzt'])) { $doc['liste'] = $liste; lg_schreiben('leergut-abschreibungen', $doc); }
                return ['zahlen' => $z, 'abweichend' => $abw, 'summe' => $summe, 'doppelt' => $doppelt];
            });
            if (!$vorschau) {
                $z = $erg['zahlen'];
                audit('leergut', 'Leergut: Dachser-Liste' . ($l['per'] !== '' ? ' per ' . $l['per'] : '') . ' eingelesen – ' . $z['neu'] . ' neue Abschreibungen, '
                    . $z['ergaenzt'] . ' ergänzt, ' . $z['schon'] . ' schon erfasst, ' . $z['abweichend'] . ' abweichend');
            }
            respond(['ok' => true, 'fehler' => [], 'per' => $l['per'], 'konto' => $l['konto'], 'saldo' => $l['saldo'], 'unbekannt' => $l['unbekannt'],
                     'text' => $klar !== str_replace("\r\n", "\n", $text) ? $klar : null] + $erg);   // gespeicherte Mail: lesbarer Text für das Eingabefeld
        }

        /* Inventur (eigener Bestand zum Stichtag) erfassen oder ändern */
        case 'leergut_inventur_save': {
            $me = require_perm('leergut.bearbeiten', true);
            $b = body();
            $inv = with_lock('leergut-bewegungen', function () use ($b, $me) {
                $stamm = lg_stamm(); $doc = lg_doc('leergut-inventur');
                $id = (string)($b['id'] ?? '');
                $alt = null; $i = null;
                if ($id !== '') { $i = lg_index($doc, $id, 'Inventur'); $alt = $doc['liste'][$i]; lg_rev_pruefen($b, $alt, 'Die Inventur'); }
                elseif (count($doc['liste']) >= LG_MAX_INVENTUR) fail('Zu viele Inventuren.', 422);
                $inv = lg_inventur_pruefen($b, $alt, $stamm);
                if ($alt === null) $inv = ['id' => lg_id('i')] + $inv + ['erfasst' => lg_wer($me)];
                $inv['rev'] = (int)($inv['rev'] ?? 0) + 1;
                $inv['geaendert'] = lg_wer($me);
                if ($i === null) $doc['liste'][] = $inv; else $doc['liste'][$i] = $inv;
                lg_schreiben('leergut-inventur', $doc);
                return $inv;
            });
            audit('leergut', 'Leergut: Inventur zum ' . $inv['stichtag'] . ' gespeichert');
            respond(['ok' => true, 'inventur' => $inv]);
        }

        /* Partner anlegen (ohne id) oder ändern (id + rev); deaktivieren statt löschen */
        case 'leergut_partner_save': {
            $me = require_perm('leergut.verwalten', true);
            $b = body();
            $p = with_lock('leergut-bewegungen', function () use ($b, $me) {
                $stamm = lg_stamm();
                $id = (string)($b['id'] ?? ''); $i = null;
                if ($id !== '') {
                    foreach ($stamm['partner'] as $k => $x) if ($x['id'] === $id) $i = $k;
                    if ($i === null) fail('Partner nicht gefunden.', 404);
                    lg_rev_pruefen($b, $stamm['partner'][$i], 'Der Partner');
                } elseif (count($stamm['partner']) >= LG_MAX_PARTNER) fail('Zu viele Partner.', 422);
                $p = lg_partner_pruefen($b, $i !== null ? $stamm['partner'][$i] : null, $stamm);
                if ($i === null) $p = ['id' => lg_id('p')] + $p + ['erstellt' => lg_wer($me)];
                $p['rev'] = (int)($p['rev'] ?? 0) + 1;
                $p['geaendert'] = lg_wer($me);
                if ($i === null) $stamm['partner'][] = $p; else $stamm['partner'][$i] = $p;
                lg_schreiben('leergut-stamm', $stamm);
                return $p;
            });
            audit('leergut', 'Leergut: Partner „' . $p['name'] . '“ gespeichert' . (empty($p['aktiv']) ? ' (inaktiv)' : ''));
            respond(['ok' => true, 'partner' => $p]);
        }

        /* Lademittel und ihre Werte je Stück (Bewertung in der Bilanz) */
        case 'leergut_lademittel_save': {
            $me = require_perm('leergut.verwalten', true);
            $b = body();
            $lm = with_lock('leergut-bewegungen', function () use ($b) {
                $stamm = lg_stamm();
                if ($fremd = lg_lademittel_fremd($b['vorher'] ?? null, $stamm['lademittel']))
                    respond(['ok' => false, 'code' => 'konflikt', 'error' => 'Die Lademittel wurden inzwischen geändert (' . implode(', ', $fremd) . '). Bitte prüfen und erneut speichern.', 'lademittel' => $stamm['lademittel']], 409);
                $stamm['lademittel'] = lg_lademittel_pruefen($b['lademittel'] ?? null, $stamm['lademittel']);
                lg_schreiben('leergut-stamm', $stamm);
                return $stamm['lademittel'];
            });
            audit('leergut', 'Leergut: Lademittel und Werte gespeichert');
            respond(['ok' => true, 'lademittel' => $lm]);
        }

        /* WinAB-Bericht „Lademittelbewegungen Kunden“ abgleichen: vorschau (nichts gespeichert) oder übernehmen */
        case 'leergut_winab_import': {
            $me = require_perm('leergut.verwalten', true);
            $b = body();
            $vorschau = !empty($b['vorschau']);
            $erg = with_lock('leergut-bewegungen', function () use ($b, $me, $vorschau) {
                $stamm = lg_stamm();
                $w = lg_winab_pruefen($b, $stamm);
                if ($w['fehler']) return ['fehler' => $w['fehler']];
                $doc = lg_doc('leergut-bewegungen');
                [$stamm, $bew, $z, $neu, $summe, $lief] = lg_winab_abgleich($w, $stamm, $doc['liste'], $me);
                if (count($bew) > LG_MAX_BEWEGUNGEN) fail('Zu viele Bewegungen.', 422);
                if (!$vorschau) {
                    lg_schreiben('leergut-stamm', $stamm);
                    $doc['liste'] = $bew;
                    lg_schreiben('leergut-bewegungen', $doc);
                }
                return ['fehler' => [], 'zahlen' => $z, 'neueKunden' => array_slice($neu, 0, 50), 'summe' => $summe, 'bericht' => $w['bericht'],
                        'lieferanten' => array_slice($lief['liste'], 0, 200), 'lieferantenNeu' => $lief['neu'], 'summeLieferanten' => $lief['summe'],
                        'abweichend' => $lief['abweichend'],   // WinAB-Belege, die am selben Tag anders in der Excel-Liste stehen (nicht gebucht)
                        'storniert' => $lief['storniert']];    // von Hand stornierte WinAB-Belege (nicht wieder gebucht)
            });
            if ($erg['fehler']) {
                if ($vorschau) respond(['ok' => true, 'fehler' => $erg['fehler']]);
                respond(['ok' => false, 'error' => 'Der Bericht enthält Fehler – nichts übernommen.', 'fehler' => $erg['fehler']], 422);
            }
            if (!$vorschau) {
                $z = $erg['zahlen']; $ber = $erg['bericht'];
                audit('leergut', 'Leergut: WinAB-Lademittelbewegungen ' . $ber['von'] . ' bis ' . $ber['bis'] . ' abgeglichen – ' . $z['kunden'] . ($z['kunden'] === 1 ? ' neues Kundenkonto, ' : ' neue Kundenkonten, ')
                    . ($z['lieferantenNeu'] ? $z['lieferantenNeu'] . ($z['lieferantenNeu'] === 1 ? ' neues Lieferantenkonto, ' : ' neue Lieferantenkonten, ') : '') . $z['neu'] . ' neue Belege, ' . $z['geaendert'] . ' geändert, '
                    . $z['ausgeglichen'] . ' ausgeglichen' . ($z['ohneKonto'] ? ', ' . $z['ohneKonto'] . ' Lieferantenbelege ohne Konto' : '')
                    . ($z['inExcel'] + $z['abweichend'] ? ', ' . ($z['inExcel'] + $z['abweichend']) . ' schon in der Excel-Liste (' . $z['doppeltStorniert'] . ' doppelte storniert)' : ''));
            }
            respond(['ok' => true] + $erg);
        }

        /* Kontoauszug aus Excel (Browser liest die Datei): Konto ohne WinAB-Nummer – neue Tage und Monatsstände ergänzen; mit WinAB-Nummer –
           nur Monatsstände, Tage nur im Tagesabgleich (modus „vergleich“, nie eine Buchung); vorschau schreibt nichts */
        case 'leergut_konto_import': {
            $me = require_perm('leergut.verwalten', true);
            $b = body();
            $vorschau = !empty($b['vorschau']);
            $erg = with_lock('leergut-bewegungen', function () use ($b, $me, $vorschau) {
                $k = lg_konto_pruefen($b, lg_stamm());
                // die Vorschau zeigte einen anderen Modus (Konto inzwischen geändert): nichts buchen, was sie nicht gezeigt hat
                if (!$vorschau && isset($b['modus']) && $b['modus'] !== $k['modus']) fail('Das Konto wurde inzwischen geändert – bitte die Datei neu einlesen.', 409);
                if ($k['fehler']) return ['fehler' => $k['fehler']];
                $doc = lg_doc('leergut-bewegungen'); $abst = lg_doc('leergut-abstimmungen');
                $e = lg_konto_abgleich($k, $doc['liste'], $abst['liste'], $me);
                if (count($doc['liste']) + count($e['neueBewegungen']) > LG_MAX_BEWEGUNGEN) fail('Zu viele Bewegungen.', 422);
                if (count($abst['liste']) + count($e['neueAbstimmungen']) > LG_MAX_ABSTIMMUNGEN) fail('Zu viele Abstimmungen.', 422);
                if (!$vorschau) {
                    if ($e['neueBewegungen']) { $doc['liste'] = array_merge($doc['liste'], $e['neueBewegungen']); lg_schreiben('leergut-bewegungen', $doc); }
                    if ($e['neueAbstimmungen']) { $abst['liste'] = array_merge($abst['liste'], $e['neueAbstimmungen']); lg_schreiben('leergut-abstimmungen', $abst); }
                }
                return ['fehler' => []] + $e['antwort'];
            });
            if ($erg['fehler']) {
                if ($vorschau) respond(['ok' => true, 'fehler' => $erg['fehler']]);
                respond(['ok' => false, 'error' => 'Die Datei enthält Fehler – nichts übernommen.', 'fehler' => $erg['fehler']], 422);
            }
            if (!$vorschau) {
                $z = $erg['zahlen'];
                if ($erg['modus'] === 'vergleich') audit('leergut', 'Leergut: Kontoauszug (Excel) verglichen – ' . $erg['partner'] . ', ' . $z['abstimmungenNeu'] . ' neue Abstimmungen, '
                    . $erg['tagesabgleich']['tageAbweichend'] . ' abweichende Tage (keine Tagesbuchungen)');
                else audit('leergut', 'Leergut: Kontoauszug (Excel) abgeglichen – ' . $erg['partner'] . ', ' . $z['neu'] . ' neue Tage, ' . $z['gleich'] . ' schon gebucht, ' . $z['abweichend']
                    . ' abweichend (nicht gebucht), ' . $z['abstimmungenNeu'] . ' neue Abstimmungen');
            }
            respond(['ok' => true] + $erg);
        }

        /* Datenpaket prüfen (vorschau) und übernehmen – nur in ein leeres Modul oder mit „ersetzen“ */
        case 'leergut_import': {
            $me = require_perm('leergut.verwalten', true);
            $b = body();
            $erg = lg_paket_pruefen($b['paket'] ?? null, $me);
            $leer = lg_leer();
            if (!empty($b['vorschau'])) respond(['ok' => true, 'zahlen' => $erg['zahlen'], 'fehler' => $erg['fehler'], 'leer' => $leer,
                                                 'abgebrochen' => !empty(lg_stamm()['uebernahme'])]);
            if ($erg['fehler']) respond(['ok' => false, 'error' => 'Das Datenpaket enthält Fehler – nichts übernommen.', 'fehler' => $erg['fehler']], 422);
            with_lock('leergut-bewegungen', function () use ($erg, $b) {
                if (!lg_leer() && empty($b['ersetzen'])) fail('Im Modul sind schon Daten. Zum Ersetzen „Vorhandene Daten ersetzen“ wählen.', 409);
                // with_lock ist im Dateispeicher keine Transaktion: erst eine Marke am alten Stamm, dann die Listen, der neue
                // Stamm (ohne Marke) zuletzt. Bricht die Übernahme ab, bleibt die Marke stehen und die Vorschau meldet es.
                $alt = lg_stamm();
                lg_schreiben('leergut-stamm', ['uebernahme' => ['t' => now()]] + $alt);
                foreach (['bewegungen', 'abstimmungen', 'abschreibungen', 'inventur'] as $k) {
                    $alt = lg_doc('leergut-' . $k);
                    lg_schreiben('leergut-' . $k, ['rev' => $alt['rev'], 'liste' => $erg['docs'][$k]]);
                }
                $stamm = $erg['stamm']; $stamm['rev'] = lg_stamm()['rev'];
                lg_schreiben('leergut-stamm', $stamm);
            });
            $z = $erg['zahlen'];
            audit('leergut', 'Leergut: Datenpaket übernommen' . ($leer ? '' : ' (vorhandene Daten ersetzt)') . ' – ' . $z['partner'] . ' Partner, ' . $z['bewegungen'] . ' Bewegungen, '
                . $z['abstimmungen'] . ' Abstimmungen, ' . $z['abschreibungen'] . ' Abschreibungen, ' . $z['inventur'] . ' Inventuren');
            respond(['ok' => true, 'zahlen' => $z]);
        }
}
