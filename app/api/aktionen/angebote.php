<?php
declare(strict_types=1);
/* Aktionen: Angebote (öffentlich und Eingabebereich)
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

switch ($action) {
        case 'offer': {
            header('Cache-Control: no-cache');
            $oid = (string)($_GET['angebot'] ?? OFFER_STD);
            if ($oid === '') $oid = OFFER_STD;
            if (!preg_match('/^[a-z0-9-]{1,40}$/', $oid)) fail('Unbekanntes Angebot.', 404);
            if (strncmp($oid, 'e-', 2) === 0) {   // Einzelangebot: nur der Kunde selbst (freigegeben, gültig) oder Mitarbeiter mit Recht
                $e = einzel_von_kennung($oid);
                $mitarbeiter = (bool)current_user();   // Mitarbeiter sehen das gespeicherte Design, Kunden das freigegebene (einzel_model)
                // Modulzugang hier nachholen: „offer“ ist öffentlich registriert, das zentrale Tor prüft ihn deshalb nie (GR-103, wie unten im Zweig Wochen-/Kundenangebot)
                if ($mitarbeiter) { require_modulzugang('angebot'); require_perm('einzelangebote.sehen'); if (!$e) fail('Unbekanntes Angebot.', 404); }
                elseif ($k = current_customer()) {
                    if (!empty($k['login']['mustChange'])) fail('Bitte zuerst ein eigenes Passwort festlegen.', 403);
                    if (!$e || $e['kid'] !== $k['id'] || !einzel_sichtbar($e)) fail('Dieses Angebot ist für Ihren Zugang nicht (mehr) verfügbar.', 403);
                } else fail('Bitte anmelden.', 401);
                header('Cache-Control: private, no-store');
                respond(['ok' => true, 'company' => $CFG['company'], 'offer' => einzel_model($e, $mitarbeiter), 'fracht' => fracht_public(true)]);
            }
            if ($oid !== OFFER_STD || !std_public()) {
                // Mitarbeiter mit Modulzugang Angebot sehen alle Angebote; Kunden nur freigeschaltete; sonst Anmeldung nötig
                if (current_user()) require_modulzugang('angebot');
                elseif ($k = current_customer()) {
                    if (!empty($k['login']['mustChange'])) fail('Bitte zuerst ein eigenes Passwort festlegen.', 403);
                    if (!in_array($oid, customer_offers($k), true)) fail('Dieses Angebot ist für Ihren Zugang nicht freigeschaltet.', 403);
                } else fail('Bitte anmelden.', 401);
                header('Cache-Control: private, no-store');
            }
            $def = offer_def($oid);
            if (!$def) fail('Unbekanntes Angebot.', 404);
            // optional ?vergleich=vorwoche: Änderungen zur Vorwoche dieses Angebots (module/angebot/vorwoche.php) – hinter denselben Prüfungen
            $vergleich = ($_GET['vergleich'] ?? '') === 'vorwoche';
            if (!empty($_GET['draft'])) {
                require_modulzugang('angebot');
                $d = store_read('entwurf') ?? store_read('angebot');
                if (!$d) fail('Kein Entwurf vorhanden.', 404);
                $def = unterangebot_entwurf($def);   // Unterangebot mit der eingestellten Regel – so sieht es nach dem Veröffentlichen aus
                $o = offer_resolve($d, $def);
                unset($o['meta']['design']);   // Vorschau: das gespeicherte Design, auch wenn es noch nicht veröffentlicht ist (module/angebot/design.php)
                // ein Unterangebot hat kein eigenes Design, es zeigt das der Basis
                if ($ds = design_fuer($o['groups'], (unterangebot_regel($def) ? $def['basisDef'] ?? [] : $def)['design'] ?? null)) $o['meta']['design'] = $ds;
                // Vorschau: Vergleich wie beim Veröffentlichen, live aus der Wochenablage (nur Mitarbeiter, Mitarbeiterseite)
                $vw = $vergleich ? ['vorwoche' => angebot_vorwoche(angebot_vorwoche_stempeln($d), $def, $o)] : [];
                respond(['ok' => true, 'company' => $CFG['company'], 'preview' => true, 'offer' => $o, 'fracht' => fracht_public(true)] + $vw);
            }
            $published = store_read('angebot');
            if ($published === null) fail('Es ist noch kein Angebot veröffentlicht.', 404);
            $offer = offer_resolve($published, $def);
            // Fußzeile im Druck: geschützte Bankangaben nur für angemeldete Nutzer (module/angebot/druck.php)
            require_once dirname(__DIR__) . '/module/angebot/druck.php';
            $angemeldet = druck_angemeldet();
            $fracht = fracht_public($angemeldet);
            $vw = $vergleich ? ['vorwoche' => angebot_vorwoche($published, $def, $offer)] : [];
            if ($oid === OFFER_STD && std_public()) {
                // ETag über die aufgelöste Antwort: ausverkaufte Sonderposten (Bestand) und Hinweis/Fracht gehören dazu
                $etag = '"' . hash('sha256', json_encode($offer) . json_encode($fracht) . ($vw ? json_encode($vw) : '') . ':std:3') . '"';
                header('ETag: ' . $etag);
                if ($angemeldet) header('Cache-Control: private, no-cache');   // Antwort mit Anmeldung nie in fremden Zwischenspeichern
                if (trim((string)($_SERVER['HTTP_IF_NONE_MATCH'] ?? '')) === $etag) { http_response_code(304); exit; }
            }
            respond(['ok' => true, 'company' => $CFG['company'], 'offer' => $offer, 'fracht' => $fracht] + $vw);
        }

        /* Artikel für „Artikel hinzufügen“ im Angebot: Stammdaten (VK-Gruppe), Wochenpreis, mit Recht „Bestand ansehen“
           auch Bestand, Partien und erwartete Ankünfte – dieselbe Quelle wie im Einzelangebot, ohne Einkaufspreise */
        case 'angebot_artikel': {
            $me = require_perm('angebot.bearbeiten');
            header('Cache-Control: no-store');
            respond(['ok' => true] + einzel_artikel(may($me, 'bestand.sehen'), false));
        }

        /* Liste der Kundenangebote (Name, Kennung, Rückfall – keine Preise): Angebot sowie Kundenverwaltung (Zuordnung). Ohne
           Modulzugang Angebot nur die Felder der Zuordnung – Basis und Aufschlag eines Unterangebots gehören zu den Preisen */
        case 'offers': {
            $me = require_auth();
            $mitPreisen = modul_zugang_frei($me, 'angebot');
            if (!$mitPreisen && !may($me, 'kunden.sehen')) fail('Dafür fehlt Ihnen die Berechtigung. Bitte an einen Administrator wenden.', 403);
            header('Cache-Control: no-store');
            $d = offers_load();
            if (!$mitPreisen) $d['offers'] = array_map(fn($o) => array_intersect_key($o, array_flip(['id', 'name', 'fallback', 'gruppen', 'art', 'gueltig'])), $d['offers']);
            respond(['ok' => true, 'rev' => $d['rev'], 'offers' => $d['offers'], 'std' => offer_def(OFFER_STD), 'stdPublic' => std_public()]);
        }

        /* Kundenangebote verwalten. Sonderangebote (art 'sonder') legt diese Aktion nie an, ändert und löscht sie nicht – dafür
           gibt es sonderangebot_save/_loeschen: Zeilen mit ihrer ID (ältere Fenster zeigen sie noch als Kundenangebote) werden
           übergangen, fehlende bleiben unverändert erhalten. */
        case 'offers_save': {
            $me = require_perm('angebote.verwalten', true);
            $b = body();
            $list = [];
            $names = [];
            $in = is_array($b['offers'] ?? null) ? $b['offers'] : [];
            $sonderIds = sonder_ids();
            if (count($in) > OFFER_MAX + SONDER_MAX) throw new InvalidArgumentException('Höchstens ' . OFFER_MAX . ' Kundenangebote.');
            foreach ($in as $o) {
                if (!is_array($o) || in_array((string)($o['id'] ?? ''), $sonderIds, true)) continue;
                $name = s($o['name'] ?? null, 80, false);
                if ($name === null || mb_strlen($name) < 2) throw new InvalidArgumentException('Jedes Angebot braucht einen Namen (mindestens 2 Zeichen).');
                $key = mb_strtolower($name);
                if (isset($names[$key]) || $key === 'wochenangebot') throw new InvalidArgumentException("Der Name „{$name}“ ist bereits vergeben.");
                $names[$key] = true;
                $id = (string)($o['id'] ?? '');
                if ($id === '' || $id === OFFER_STD || !preg_match('/^[a-z0-9-]{1,40}$/', $id)) throw new InvalidArgumentException('Ungültige Angebots-ID.');
                // „e-…“ ist Einzelangeboten vorbehalten; reine Zahlen werden in JSON zu Zahlenschlüsseln – beides nur für neue Angebote sperren
                if ((preg_match('/^e-/', $id) || ctype_digit($id)) && !in_array($id, offer_ids(), true)) throw new InvalidArgumentException("Die Angebots-ID „{$id}“ ist nicht erlaubt (beginnt mit „e-“ oder besteht nur aus Ziffern).");
                // „sonder-…“ ist Sonderangeboten vorbehalten (bestehende Kundenangebote mit dieser ID bleiben gültig)
                if (strncmp($id, SONDER_PRAEFIX, strlen(SONDER_PRAEFIX)) === 0 && !in_array($id, offer_ids(), true)) throw new InvalidArgumentException("Die Angebots-ID „{$id}“ ist Sonderangeboten vorbehalten.");
                // ohne Angabe bleibt die bisherige Einstellung (unten unter der Sperre), sonst hidden|standard
                $row = ['id' => $id, 'name' => $name];
                if (array_key_exists('fallback', $o)) $row['fallback'] = $o['fallback'] === 'hidden' ? 'hidden' : 'standard';
                if (array_key_exists('gruppen', $o)) $row['gruppen'] = offer_gruppen_clean($o['gruppen'], $name);
                // Unterangebot (module/angebot/unterangebot.php): {basis, aufschlag}, null hebt es auf; ohne Angabe bleibt es (unten)
                if (array_key_exists('unterangebot', $o)) $row['unterangebot'] = $o['unterangebot'] === null ? null : unterangebot_clean($o['unterangebot'], $name);
                $list[] = $row;
            }
            if (count($list) > OFFER_MAX) throw new InvalidArgumentException('Höchstens ' . OFFER_MAX . ' Kundenangebote.');
            if (count(array_unique(array_column($list, 'id'))) !== count($list)) throw new InvalidArgumentException('Angebots-IDs sind doppelt.');
            $res = with_lock('angebote', function () use ($b, $list, $me) {
                $cur = offers_load();
                if ((int)($b['rev'] ?? -1) !== (int)$cur['rev']) fail('Die Angebote wurden inzwischen an anderer Stelle geändert. Bitte die Seite neu laden.', 409);
                // Sonderangebote bleiben, wie sie sind (unter der Sperre erneut bestimmt); ihre Namen sind vergeben
                $sonder = array_values(array_filter($cur['offers'], 'sonder_ist'));
                $sonderIds = array_map('strval', array_column($sonder, 'id'));
                $list = array_values(array_filter($list, function ($o) use ($sonderIds) { return !in_array($o['id'], $sonderIds, true); }));
                $sonderNamen = array_map('mb_strtolower', array_column($sonder, 'name'));
                foreach ($list as $o) if (in_array(mb_strtolower($o['name']), $sonderNamen, true)) throw new InvalidArgumentException("Der Name „{$o['name']}“ ist bereits vergeben (Sonderangebot).");
                $old = []; foreach ($cur['offers'] as $o) if (!sonder_ist($o)) $old[$o['id']] = $o;
                // IDs gelöschter Angebote werden nie wieder vergeben: im veröffentlichten Angebot, in der Historie und bei
                // Kunden (direkte Freischaltung) können noch Preise, Sonderpreise und Freischaltungen unter der alten ID stehen.
                $gesperrt = array_values(array_filter(is_array($cur['geloescht'] ?? null) ? $cur['geloescht'] : [], 'is_string'));
                $gesperrt = array_values(array_unique(array_merge($gesperrt, angebot_ids_mit_resten(array_keys($old)))));   // Löschungen vor dieser Fassung
                $belegt = array_flip(array_merge(array_keys($old), array_column($list, 'id'), $gesperrt, $sonderIds));
                foreach ($list as $i => $o) {
                    if (isset($old[$o['id']]) || !in_array($o['id'], $gesperrt, true)) continue;
                    $basis = substr($o['id'], 0, 36); $k = 2;
                    while (isset($belegt["$basis-$k"])) $k++;
                    $list[$i]['id'] = "$basis-$k"; $belegt["$basis-$k"] = true;
                }
                foreach ($list as $i => $o) {
                    // ohne Angabe: bestehende Angebote behalten ihre Regel, neue haben eine eigene Artikelliste
                    if (!array_key_exists('fallback', $o)) $list[$i]['fallback'] = (isset($old[$o['id']]) ? ($old[$o['id']]['fallback'] ?? 'standard') : 'hidden') === 'hidden' ? 'hidden' : 'standard';
                    // Felder, die dieser Stand nicht kennt (neuere Fassung), bleiben erhalten (GR-006); gruppen regelt der Block unten
                    if (isset($old[$o['id']])) $list[$i] += array_diff_key($old[$o['id']], array_flip(['id', 'name', 'fallback', 'gruppen']));
                }
                $list = unterangebote_pruefen($list, $old);
                // Kundengruppen: ohne Angabe bleiben sie unverändert; neu zugeordnete Gruppen muss es geben
                $known = array_column(kundengruppen_load()['groups'], 'nr');
                $chk = function (array $neu, array $alt, string $name) use ($known) {
                    foreach (array_diff($neu, $alt) as $g) if (!in_array($g, $known, true)) throw new InvalidArgumentException("Die Kundengruppe $g gibt es nicht ($name). Bitte unter Stammdaten → Kundengruppen anlegen.");
                };
                foreach ($list as $i => $o) {
                    $alt = $old[$o['id']]['gruppen'] ?? [];
                    if (!array_key_exists('gruppen', $o)) { if ($alt) $list[$i]['gruppen'] = $alt; continue; }
                    $chk($o['gruppen'], $alt, $o['name']);
                    if (!$o['gruppen']) unset($list[$i]['gruppen']);
                }
                // Jede Kundengruppe gehört zu höchstens einem Angebot; Gruppen ohne Angebot bekommen das Wochenangebot
                $bei = [];
                foreach ($list as $o) foreach ($o['gruppen'] ?? [] as $g) {
                    if (isset($bei[$g])) throw new InvalidArgumentException("Die Kundengruppe $g ist bereits dem Angebot „{$bei[$g]}“ zugeordnet – jede Kundengruppe kann nur ein Angebot haben.");
                    $bei[$g] = $o['name'];
                }
                $stdAlt = $cur['stdGruppen'] ?? [];   // frühere Zuordnung zum Wochenangebot entfällt (gilt jetzt automatisch)
                $stdNeu = [];
                $new = []; foreach ($list as $o) $new[$o['id']] = $o;
                $removed = array_diff_key($old, $new);
                if ($removed) require_perm_confirmed('angebote.loeschen', 'angebote_loeschen');
                $d = [];
                $FB = ['standard' => 'folgt dem Wochenangebot', 'hidden' => 'eigene Artikelliste'];
                $namen = array_column($new, 'name', 'id');
                foreach ($new as $id => $o) {
                    $ua = unterangebot_regel($old[$id] ?? null, eingestellt: true); $un = unterangebot_regel($o, eingestellt: true);
                    if (!isset($old[$id])) { $d[] = ['k' => "o$id|+", 'code' => '', 'name' => $o['name'], 'f' => 'Neues Angebot', 'from' => '', 'to' => $un ? 'Unterangebot: ' . unterangebot_text($un, $namen) : 'Artikelliste: ' . $FB[$o['fallback']]]; continue; }
                    if ($ua != $un) $d[] = ['k' => "o$id|unter", 'code' => '', 'name' => $o['name'], 'f' => 'Preise (ab dem Veröffentlichen)', 'from' => unterangebot_text($ua, $namen), 'to' => unterangebot_text($un, $namen)];
                    if ($old[$id]['name'] !== $o['name']) $d[] = ['k' => "o$id|name", 'code' => '', 'name' => $o['name'], 'f' => 'Name', 'from' => $old[$id]['name'], 'to' => $o['name']];
                    if (($old[$id]['fallback'] ?? 'standard') !== $o['fallback']) $d[] = ['k' => "o$id|fb", 'code' => '', 'name' => $o['name'], 'f' => 'Artikelliste', 'from' => $FB[$old[$id]['fallback'] ?? 'standard'], 'to' => $FB[$o['fallback']]];
                }
                foreach ($new as $id => $o) if (($old[$id]['gruppen'] ?? []) !== ($o['gruppen'] ?? []) && (isset($old[$id]) || !empty($o['gruppen']))) $d[] = ['k' => "o$id|grp", 'code' => '', 'name' => $o['name'], 'f' => 'Kundengruppen', 'from' => implode(', ', $old[$id]['gruppen'] ?? []), 'to' => implode(', ', $o['gruppen'] ?? [])];
                if ($stdNeu !== $stdAlt) $d[] = ['k' => 'ostd|grp', 'code' => '', 'name' => 'Wochenangebot', 'f' => 'Kundengruppen', 'from' => implode(', ', $stdAlt), 'to' => 'alle ohne eigenes Angebot'];
                foreach ($removed as $id => $o) $d[] = ['k' => "o$id|-", 'code' => '', 'name' => $o['name'], 'f' => 'Angebot gelöscht', 'from' => $o['name'], 'to' => ''];
                $oldPub = !array_key_exists('stdPublic', $cur) || !empty($cur['stdPublic']);
                $pub = array_key_exists('stdPublic', $b) ? !empty($b['stdPublic']) : $oldPub;
                if ($pub !== $oldPub) {
                    require_perm_confirmed('angebote.loeschen', 'angebote_loeschen');
                    $d[] = ['k' => 'ostd|pub', 'code' => '', 'name' => 'Wochenangebot', 'f' => 'Öffentlich ohne Anmeldung', 'from' => $oldPub ? 'ja' : 'nein', 'to' => $pub ? 'ja' : 'nein'];
                }
                $geloescht = array_values(array_unique(array_merge($gesperrt, array_map('strval', array_keys($removed)))));
                $out = ['rev' => (int)$cur['rev'] + 1, 'updatedAt' => now(), 'updatedBy' => $me['name'], 'offers' => array_merge(array_values($new), $sonder), 'stdPublic' => $pub,
                        'geloescht' => array_slice($geloescht, -2000)]
                     // weitere Felder einer neueren Fassung bleiben (GR-006); stdGruppen entfällt bewusst (gilt automatisch)
                     + array_diff_key($cur, array_flip(['rev', 'updatedAt', 'updatedBy', 'offers', 'stdPublic', 'geloescht', 'stdGruppen']));
                store_write('angebote', $out);
                return [$out, $d];
            });
            [$out, $d] = $res;
            if ($d) audit('offers', 'Angebote geändert', $d);
            respond(['ok' => true, 'rev' => $out['rev'], 'offers' => $out['offers'], 'stdPublic' => $out['stdPublic']]);
        }

        /* Kundenangebot kopieren (Inhaber 13.11.2026): neues Angebot mit allem außer den Kunden, Kopie in den Entwurf –
           module/angebot/kopieren.php. Legt ein Angebot an (angebote.verwalten) und schreibt den Entwurf (angebot.bearbeiten). */
        case 'offer_kopieren': {
            $me = require_perm('angebote.verwalten', true);
            if (!may($me, 'angebot.bearbeiten')) fail('Dafür fehlt Ihnen die Berechtigung. Bitte an einen Administrator wenden.', 403);
            require_modulzugang('angebot', true);
            require_once dirname(__DIR__) . '/module/angebot/kopieren.php';
            respond(['ok' => true] + angebot_kopieren(body(), $me));
        }
        /* Design je Angebot (module/angebot/design.php): Vorlagen lesen mit Modulzugang Angebot (?angebot= dazu das Design dieses
           Angebots), Vorlagen anlegen, ändern und löschen mit angebote.verwalten, Design eines Angebots wählen mit angebot.bearbeiten
           bzw. bei Einzelangeboten („e-…“) mit einzelangebote.bearbeiten. Keine dieser Aktionen macht etwas für Kunden sichtbar:
           das geschieht nur beim Veröffentlichen (angebot.veroeffentlichen) bzw. bei der Freigabe eines Einzelangebots. */
        case 'angebot_designs': {
            $me = require_modulzugang('angebot');
            header('Cache-Control: no-store');
            respond(['ok' => true] + design_liste($me, (string)($_GET['angebot'] ?? '')));
        }
        case 'angebot_design_speichern': {
            $me = require_perm('angebote.verwalten', true);
            respond(['ok' => true] + design_vorlage_speichern($me, body()));
        }
        case 'angebot_design_loeschen': {
            $me = require_perm('angebote.verwalten', true);
            respond(['ok' => true] + design_vorlage_loeschen($me, body()));
        }
        case 'angebot_design_setzen': {
            $b = body();
            $oid = is_string($b['angebot'] ?? null) ? $b['angebot'] : '';
            if (!preg_match('/^[a-z0-9-]{1,40}$/', $oid)) fail('Unbekanntes Angebot.', 404);
            $me = require_perm(strncmp($oid, 'e-', 2) === 0 ? 'einzelangebote.bearbeiten' : 'angebot.bearbeiten', true);
            respond(['ok' => true] + design_setzen($me, $oid, $b['design'] ?? null, array_key_exists('vorher', $b) ? $b['vorher'] : false));
        }
        /* Sonderangebote (module/angebot/sonderangebote.php): Liste für den Reiter „Sonderangebote“ – mit Modulzugang Angebot
           (wie der Editor); Namen der Kundengruppen nur mit Stammdaten-, Kunden- oder Verwaltungsrecht, Kundenzahl nur mit kunden.sehen */
        case 'sonderangebote': {
            $me = require_modulzugang('angebot');
            header('Cache-Control: no-store');
            respond(['ok' => true] + sonder_liste($me));
        }
        /* Anlegen, ändern, vorzeitig beenden oder fortsetzen: {rev, id?, name, gruppen, gueltig, beendet?} */
        case 'sonderangebot_save': {
            $me = require_perm('angebote.verwalten', true);
            require_modulzugang('angebot', true);
            [$out, $row, $neu] = sonder_speichern($me, body());
            respond(['ok' => true, 'rev' => $out['rev'], 'offers' => $out['offers'], 'id' => $row['id'], 'neu' => $neu, 'stdPublic' => std_public()]);
        }
        /* Löschen wie ein Kundenangebot: Recht „angebote.loeschen“ mit Bestätigung */
        case 'sonderangebot_loeschen': {
            require_perm('angebote.verwalten', true);
            require_modulzugang('angebot', true);
            $me = require_perm_confirmed('angebote.loeschen', 'angebote_loeschen');
            $out = sonder_loeschen($me, body());
            respond(['ok' => true, 'rev' => $out['rev'], 'offers' => $out['offers'], 'stdPublic' => std_public()]);
        }
}
