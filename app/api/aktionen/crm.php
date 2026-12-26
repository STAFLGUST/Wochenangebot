<?php
declare(strict_types=1);
/* Aktionen: CRM · Vertrieb (Oberfläche crm.intern, Daten und Regeln in app/api/module/crm/crm.php)
   Rechte (GR-103): crm.sehen – Kunden, Kundenblätter, Wiedervorlagen, Auswertung, Karte ansehen (crm_karte);
                    crm.bearbeiten – Kundenblätter, Interessenten und Aktivitäten erfassen; Vertreter 2 eines Kunden der Verwaltung
                    zusätzlich mit kunden.bearbeiten (crm_vertreter2, über kunde_vertreter2_setzen der Verwaltung);
                    crm.exportieren – Liste als CSV herunterladen;
                    crm.mhd_ware – Kachel „MHD-Ware“ im Cockpit: Kunden mit den Artikeln kurz vor Ablauf, die sie kaufen
                    (crm_cockpit; Wiedervorlage dazu zusätzlich crm.bearbeiten);
                    crm.master – Master-Cockpit und Ansicht anderer Vertreter; crm.umsatz_euro / crm.umsatz_kg – Umsätze in € bzw.
                    Mengen in kg im Cockpit und im Kunden-Pop-up (module/crm/cockpit.php);
                    einzelangebote.sehen / .bearbeiten (wie im Eingabebereich) – Einzelangebote beim Kunden (module/crm/einzelangebot.php).
                    Akquise (crm_akquise*, module/crm/akquise.php): ansehen crm.sehen (eigene Kontakte, mit crm.master alle),
                    ziehen und bearbeiten crm.bearbeiten; Import einer Liste, Zusammenfassen und Löschen im Pool crm.bearbeiten
                    und crm.master.
   Kundenstammdaten liest das CRM nur (Eigentümer Verwaltung, E-1); geändert werden sie in der Verwaltung – einzige Ausnahme
   Vertreter 2 über die Schnittstelle der Verwaltung (Inhaber 01.12.2026).
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Schlüssel aus der Anfrage (Kunden-ID der Verwaltung oder Interessent „i…“) */
function crm_key_param($v): string
{
    $k = is_string($v) ? trim($v) : '';
    if (!preg_match('/^[A-Za-z0-9_-]{1,40}$/', $k) || !crm_schluessel_gueltig($k)) fail('Kunde nicht gefunden.', 404);
    return $k;
}
/* Ein Eintrag der Liste (nach dem Speichern an die Oberfläche zurück) – oder ein gezogener Kontakt der Akquise */
function crm_eintrag(string $key): ?array
{
    foreach (crm_liste() as $e) if ($e['key'] === $key) return $e;
    return akq_eintrag_von($key);
}
/* „Angebot senden“: den Versand als E-Mail-Aktivität im Verlauf vermerken – nur auf Wunsch ($verlauf) und mit „CRM bearbeiten“;
   genannt werden die zugestellten Adressen, nicht zugestellte gesondert, dazu die persönliche Nachricht. Ein Kontakt der Akquise
   wechselt immer in die Stufe „Angebot“ und kommt für die Oberfläche neu zurück (kunde) */
function crm_versand_vermerken(string $key, array $me, bool $verlauf, string $note, string $was, array $erg): array
{
    $akquise = akq_angebot_vermerken($key);
    if (!$verlauf || !may($me, 'crm.bearbeiten')) return $akquise ? ['kunde' => crm_eintrag($key)] : [];
    $wer = fn($x) => $x['name'] !== '' ? "{$x['name']} ({$x['email']})" : $x['email'];
    $ok = array_filter($erg, fn($x) => $x['ok']);
    $nicht = array_filter($erg, fn($x) => !$x['ok']);
    $note = trim($note);
    $text = "$was gesendet an " . implode(', ', array_map($wer, $ok)) . ($nicht ? ' · nicht zugestellt an ' . implode(', ', array_map($wer, $nicht)) : '')
          . ($note !== '' ? "\nNachricht: $note" : '');
    return ['aktivitaet' => crm_aktivitaet_aus(crm_aktivitaet_schreiben($key, 'E-Mail', mb_substr($text, 0, 2000), $me)), 'kunde' => crm_eintrag($key)];
}

switch ($action) {
        /* Start: Kunden der Verwaltung und Interessenten mit Kundenblatt, Vertreter, Auswahllisten, letzte Aktivitäten */
        case 'crm_start': {
            $me = require_perm('crm.sehen');
            header('Cache-Control: no-store');
            $kunden = crm_liste(); $bekannt = array_flip(array_column($kunden, 'key'));
            // zuletzt erfasst zuerst (auch bei gleicher Sekunde); ohne Aktivitäten ausgeblendeter Kunden (crm_gruppe_aus)
            $akt = array_values(array_filter(array_reverse(crm_aktivitaeten_doc()['liste']), fn($a) => isset($bekannt[$a['key'] ?? ''])));
            usort($akt, function ($a, $b) { return strcmp($b['at'], $a['at']); });
            $jeArt = array_fill_keys(CRM_ARTEN, 0); $tage30 = 0; $seit = gmdate('Y-m-d\TH:i:s\Z', time() - 30 * 86400);
            foreach ($akt as $a) { if (isset($jeArt[$a['art']])) $jeArt[$a['art']]++; if ($a['at'] >= $seit) $tage30++; }
            // „Heute schon Kontakt“ im Cockpit (Inhaber 04.12.2026): je Kunde der letzte Kontakt von heute (Ortszeit) – Art,
            // Zeitpunkt und wer, ohne den Text. Reine Notizen zählen nicht (auch nicht die der MHD-Wiedervorlage).
            // $akt ist absteigend sortiert, darum reicht der Lauf bis zur ersten älteren Aktivität.
            $heuteAb = gmdate('Y-m-d\TH:i:s\Z', (int)strtotime('today')); $heuteKontakt = [];
            foreach ($akt as $a) {
                if ($a['at'] < $heuteAb) break;
                if (($a['art'] ?? '') === 'Notiz') continue;
                $heuteKontakt[$a['key']] ??= ['art' => $a['art'], 'at' => $a['at'], 'von' => (string)($a['von'] ?? '')];
            }
            respond(['ok' => true, 'heute' => date('Y-m-d'), 'name' => $me['name'], 'ich' => (string)($me['vertreter'] ?? ''),
                     'rechte' => ['bearbeiten' => may($me, 'crm.bearbeiten'), 'exportieren' => may($me, 'crm.exportieren'), 'stammdaten' => may($me, 'kunden.bearbeiten')]
                                 + crm_zahlrechte($me) + ['einzel' => may($me, 'einzelangebote.sehen'), 'einzelBearbeiten' => may($me, 'einzelangebote.bearbeiten'),
                                    'angebotSenden' => may($me, 'wochenangebot.senden') && modul_zugang_frei($me, 'versand')],   // Angebotslink wie im Versand
                     'wochenangebotOeffentlich' => std_public(),   // nur dann lässt sich sein Link ohne Kundenzugang öffnen (Interessent, Akquise)
                     'kunden' => $kunden, 'vertreter' => crm_vertreter(), 'segmente' => CRM_SEGMENTE, 'status' => CRM_STATUS, 'anruf' => CRM_ANRUF,
                     'arten' => CRM_ARTEN, 'rhythmen' => crm_rhythmen(), 'bausteine' => crm_bausteine(), 'letzte' => array_map('crm_aktivitaet_aus', array_slice($akt, 0, 30)),
                     'heuteKontakt' => (object)$heuteKontakt,
                     'statistik' => ['gesamt' => count($akt), 'jeArt' => $jeArt, 'tage30' => $tage30]]);
        }

        /* Cockpit: Mein Cockpit (eigener Vertreter) bzw. mit crm.master das Master-Cockpit (?vertreter=alle) oder die Ansicht eines
           Vertreters (?vertreter=<Nummer>, „_“ = Kunden ohne Vertreter) – Zahlen nur mit crm.umsatz_euro bzw. crm.umsatz_kg */
        case 'crm_cockpit': {
            $me = require_perm('crm.sehen');
            header('Cache-Control: no-store');
            $w = $_GET['vertreter'] ?? null;
            if ($w !== null && (!is_string($w) || !preg_match('/^[0-9A-Za-z._-]{0,10}$/', $w))) fail('Ungültiger Vertreter.', 422);
            respond(crm_cockpit($me, $w));
        }

        /* Kundenliste, Auswahl „Mit Signal“: Kunden mit Signal im eigenen Bereich (nur Schlüssel) */
        case 'crm_signale': {
            $me = require_perm('crm.sehen');
            header('Cache-Control: no-store');
            respond(['ok' => true, 'keys' => crm_signal_kunden($me)]);
        }

        /* Kunden-Pop-up, Reiter „Kennzahlen“ und Karte „Zuletzt gekauft“: Umsätze, Signale und Artikel eines Kunden aus den Umsatzdaten (wie das Cockpit nach Rechten) */
        case 'crm_kunde_umsatz': {
            $me = require_perm('crm.sehen');
            header('Cache-Control: no-store');
            respond(crm_kunde_umsatz($me, crm_key_param($_GET['key'] ?? '')));
        }

        /* Einzelangebote eines Kunden (Kunden-Pop-up, Reiter „Angebote“) – Liste ohne Positionen, dazu E-Mail und Portalzugang des Kunden;
           ohneZugang: Interessent oder Kontakt der Akquise – nur per E-Mail, nie im Portal; ein abgelegter Kontakt („kein Interesse“)
           nur zum Ansehen */
        case 'crm_einzel_liste': {
            $me = crm_einzel_recht('sehen');
            header('Cache-Control: no-store');
            $c = crm_angebot_fuer($_GET['key'] ?? '');
            respond(['ok' => true, 'liste' => einzel_liste((string)$c['id']), 'email' => (string)($c['email'] ?? ''), 'portal' => !empty($c['login']['active']),
                     'ohneZugang' => !empty($c['ohneZugang']), 'bearbeiten' => may($me, 'einzelangebote.bearbeiten') && empty($c['abgelegt']), 'heute' => date('Y-m-d')]);
        }
        case 'crm_einzel_detail': {
            crm_einzel_recht('sehen');
            header('Cache-Control: no-store');
            $c = crm_angebot_fuer($_GET['key'] ?? '');
            respond(['ok' => true, 'angebot' => einzel_view(crm_einzel_von($c, $_GET['id'] ?? ''), einzel_kunden_map()), 'fracht' => fracht_hinweis()]);
        }
        case 'crm_einzel_pdf': {
            crm_einzel_recht('sehen');
            einzel_pdf_senden(crm_einzel_von(crm_angebot_fuer($_GET['key'] ?? ''), $_GET['id'] ?? ''));
        }
        case 'crm_einzel_artikel': {
            $me = crm_einzel_recht('bearbeiten');
            header('Cache-Control: no-store');
            respond(['ok' => true] + crm_einzel_artikel($me));
        }
        /* Anlegen oder ändern: der Kunde kommt aus dem Schlüssel (ein mitgeschickter Kunde wird ignoriert) */
        case 'crm_einzel_save': {
            $me = crm_einzel_recht('bearbeiten', true);
            $b = body();
            $c = crm_angebot_fuer($b['key'] ?? '', $me);
            if (is_string($b['id'] ?? null) && $b['id'] !== '') crm_einzel_von($c, $b['id']);
            respond(['ok' => true, 'angebot' => einzel_speichern(['kid' => (string)$c['id']] + $b, $me, empty($c['ohneZugang']) ? null : $c)]);
        }
        case 'crm_einzel_status': {
            $me = crm_einzel_recht('bearbeiten', true);
            $b = body();
            crm_einzel_von(crm_angebot_fuer($b['key'] ?? '', $me), $b['id'] ?? '');
            respond(['ok' => true, 'angebot' => einzel_status_setzen($b, $me)]);
        }
        case 'crm_einzel_loeschen': {
            $me = crm_einzel_recht('bearbeiten', true);
            $b = body();
            $e = crm_einzel_von(crm_angebot_fuer($b['key'] ?? '', $me), $b['id'] ?? '');
            einzel_entfernen($e['id']);
            respond(['ok' => true]);
        }
        /* Per E-Mail an gewählte Adressen dieses Kunden („an“, Fenster „Angebot senden“) – mit derselben Bestätigung wie im
           Eingabebereich (Schlüssel einzel_senden), auf Wunsch („verlauf“) im Verlauf vermerkt. Ohne „an“ an die Adresse der
           Stammdaten wie bis 02.12.2026 (ältere offene Fenster) */
        case 'crm_einzel_senden': {
            $me = require_perm_confirmed('einzelangebote.bearbeiten', 'einzel_senden');
            if (!may($me, 'crm.sehen')) fail('Dafür fehlt Ihnen die Berechtigung „CRM ansehen“.', 403);
            $b = body();
            $c = crm_angebot_fuer($b['key'] ?? '', $me);
            $e = crm_einzel_von($c, $b['id'] ?? '');
            $an = array_key_exists('an', $b) ? crm_empfaenger($c, $b['an']) : [];
            $cfg = require_mail();
            $erg = [];
            $v = einzel_mail(['kid' => (string)$c['id']] + $b, $me, $cfg, $an, $erg);   // kid: das Angebot gehört noch diesem Kunden
            respond(['ok' => true, 'angebot' => $v, 'ergebnisse' => $erg] + crm_versand_vermerken((string)$c['id'], $me, ($b['verlauf'] ?? false) === true,
                    mb_substr((string)($b['note'] ?? ''), 0, 1000), "Einzelangebot {$e['nr']}" . (($b['format'] ?? '') === 'pdf' ? ' als PDF' : ''), $erg));
        }
        /* Angebotslink an gewählte Adressen des Kunden („Angebot senden“, Inhaber 02.12.2026) – dieselbe E-Mail wie kunde_mail
           „angebot“; Rechte wie der Wochenversand (kunden_rundmail, versand_senden): wochenangebot.senden mit Zugang „Versand“,
           Bestätigung mit dem Schlüssel kunde_mail, dazu CRM ansehen. Bauen und senden: angebotslink_senden des Angebots.
           Interessenten und Kontakte der Akquise (Inhaber 03.12.2026) bekommen den Link zum öffentlichen Wochenangebot.
           format „pdf“ (Inhaber 04.12.2026, im Fenster vorgewählt): die Angebote des Kunden als PDF im Anhang statt des Links
           (angebot_pdf_mail des Angebots); ohne Angabe der Link wie bisher (ältere Fenster) */
        case 'crm_angebot_senden': {
            $me = require_perm_confirmed('wochenangebot.senden', 'kunde_mail');
            require_modulzugang('versand', true);
            if (!may($me, 'crm.sehen')) fail('Dafür fehlt Ihnen die Berechtigung „CRM ansehen“.', 403);
            $b = body();
            $format = $b['format'] ?? 'link';
            if (!in_array($format, ['link', 'pdf'], true)) fail('Unbekanntes Format.', 422);
            $c = crm_angebot_fuer($b['key'] ?? '', $me);
            $an = crm_empfaenger($c, $b['an'] ?? null);
            $cfg = require_mail();
            $note = mb_substr((string)($b['note'] ?? ''), 0, 1000);
            $erg = $format === 'pdf' ? angebot_pdf_mail($cfg, $c, $an, $note) : angebotslink_senden($cfg, $c, $an, $note);
            respond(['ok' => true, 'ergebnisse' => $erg] + crm_versand_vermerken((string)$c['id'], $me, ($b['verlauf'] ?? false) === true, $note,
                    $format === 'pdf' ? 'Wochenangebot als PDF' : (empty($c['ohneZugang']) ? 'Angebotslink' : 'Link zum Wochenangebot'), $erg));
        }
        /* Vorschau des PDF-Anhangs („PDF ansehen“ im Fenster „Angebot senden“): dieselben Rechte wie das Senden, ohne Bestätigung –
           es geht nichts hinaus. Gleicher Inhalt wie der Anhang (angebot_pdf_kunde), bei mehreren Angeboten das gewählte (nr, ab 0) */
        case 'crm_angebot_pdf': {
            $me = require_perm('wochenangebot.senden');
            require_modulzugang('versand');
            if (!may($me, 'crm.sehen')) fail('Dafür fehlt Ihnen die Berechtigung „CRM ansehen“.', 403);
            require_once dirname(__DIR__) . '/module/angebot/pdf.php';
            $c = crm_angebot_fuer($_GET['key'] ?? '');
            // anders als die Mail sieht die Vorschau der Mitarbeiter selbst – Kundenpreise nur mit Zugang zum Angebot (wie versand_vorschau, GR-002/GR-103)
            if (empty($c['ohneZugang']) && !modul_zugang_frei($me, 'angebot')) fail('Die Vorschau nennt Kundenpreise – dafür fehlt Ihnen der Zugang zum Bereich „Angebot“.', 403);
            $l = angebot_pdf_kunde($c);
            $x = $l[max(0, (int)($_GET['nr'] ?? 0))] ?? $l[0];
            header('Content-Type: application/pdf');
            header('Content-Disposition: inline; filename="' . $x['name'] . '"');
            header('Cache-Control: private, no-store');
            header('X-Content-Type-Options: nosniff');
            header('Content-Length: ' . strlen($x['data']));
            echo $x['data'];
            exit;
        }

        /* Karte: Koordinaten der Anschriften (Hausnummer bzw. Straße) aus dem Adressverzeichnis auf dem Server; ohne Eintrag
           zeigt die Karte den PLZ-Mittelpunkt. Stand: Anzahl und Datum des Verzeichnisses oder null (nicht geladen) */
        case 'crm_karte': {
            require_perm('crm.sehen');
            header('Cache-Control: no-store');
            respond(['ok' => true, 'stand' => adressen_stand(), 'punkte' => (object)crm_karte_punkte()]);
        }

        /* Verlauf eines Kunden (neueste zuerst) */
        case 'crm_verlauf': {
            require_perm('crm.sehen');
            header('Cache-Control: no-store');
            $key = crm_key_param($_GET['key'] ?? '');
            $liste = array_reverse(array_values(array_filter(crm_aktivitaeten_doc()['liste'], function ($a) use ($key) { return $a['key'] === $key; })));
            usort($liste, function ($a, $b) { return strcmp($b['at'], $a['at']); });
            respond(['ok' => true, 'key' => $key, 'aktivitaeten' => array_map('crm_aktivitaet_aus', $liste)]);
        }

        /* Kundenblatt ändern: nur die mitgeschickten Felder (gleichzeitiges Bearbeiten verschiedener Felder überschreibt nichts) */
        case 'crm_kunde_save': {
            $me = require_perm('crm.bearbeiten', true);
            $b = body();
            $key = crm_key_param($b['key'] ?? '');
            if (!is_array($b['felder'] ?? null) || !$b['felder']) fail('Keine Änderungen übermittelt.', 422);
            $F = crm_felder();
            $neu = [];
            foreach ($b['felder'] as $f => $v) {
                if (!isset($F[$f])) fail('Unbekanntes Feld: ' . substr((string)$f, 0, 40), 422);
                $neu[$f] = ($F[$f][1])($v);
            }
            // Listen und Freitext (Ansprechpartner, Notiz) schickt der Browser im Ganzen: mit „vorher“ (Stand beim Öffnen; ältere
            // Oberflächen ohne das Feld wie bisher) nur speichern, wenn niemand das Feld inzwischen geändert hat
            $vorher = is_array($b['vorher'] ?? null) ? array_intersect_key($b['vorher'], $neu) : [];
            [, $nr] = crm_firma_nr($key);
            $aktiv = crm_ist_aktiv($key);   // Vergleich mit dem angezeigten Standard (inaktive Kunden: „Aktiv in der Wiedervorlage“ = nein)
            $konflikt = with_lock('crm-kunden', function () use ($key, $neu, $me, $nr, $aktiv, $vorher, $F) {
                $doc = crm_kunden_doc();
                $alt = $doc['eintraege'][$key] ?? [];
                $blatt = crm_blatt($alt, $key[0] === 'i', $aktiv);
                foreach ($vorher as $f => $v) if ($v !== $blatt[$f]) return 'Das Feld „' . $F[$f][0] . '“ wurde inzwischen von ' . ($blatt['geaendertVon'] ?: 'jemand anderem') . ' geändert. Die neue Fassung ist geladen – bitte prüfen und erneut eintragen.';
                $d = crm_protokoll_aenderungen($key, $nr, $blatt, $neu);
                if (!$d) return null;
                if (($neu['anrufStatus'] ?? $blatt['anrufStatus']) !== $blatt['anrufStatus']) $neu['anrufErledigtAm'] = $neu['anrufStatus'] === 'Erledigt' ? date('Y-m-d') : '';
                $doc['eintraege'][$key] = array_merge($alt, $neu, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
                crm_schreiben('crm-kunden', $doc);
                audit('crm', 'CRM: Kundenblätter bearbeitet', $d, null, true);
                return null;
            });
            if ($konflikt !== null) respond(['ok' => false, 'code' => 'konflikt', 'error' => $konflikt, 'kunde' => crm_eintrag($key)], 409);
            respond(['ok' => true, 'kunde' => crm_eintrag($key)]);
        }

        /* Aktivität protokollieren; setzt „Letzter Kontakt“ und bei Angabe den nächsten Schritt mit Wiedervorlage */
        case 'crm_aktivitaet': {
            $me = require_perm('crm.bearbeiten', true);
            $b = body();
            $key = crm_key_param($b['key'] ?? '');
            $art = crm_wahl($b['art'] ?? '', CRM_ARTEN, 'Art', false);
            $notiz = crm_text($b['notiz'] ?? '', 2000, 'Notiz');   // Text der Aktivität („Neue Notiz“; bis 01.12.2026: 500 Zeichen)
            $naechster = crm_text($b['naechster'] ?? '', 160, 'Nächster Schritt');
            $faellig = crm_datum($b['faellig'] ?? '', 'Wiedervorlage');
            if ($notiz === '' && $naechster === '') fail('Bitte eine Notiz oder einen nächsten Schritt eintragen.', 422);
            if ($faellig !== '' && $naechster === '') fail('Für eine Wiedervorlage bitte den nächsten Schritt angeben.', 422);
            $a = crm_aktivitaet_schreiben($key, $art, $notiz, $me, $naechster, $faellig);
            respond(['ok' => true, 'aktivitaet' => crm_aktivitaet_aus($a), 'kunde' => crm_eintrag($key)]);
        }

        /* Interessent anlegen oder ändern (eigene Adressangaben; Kunden der Verwaltung ändert das CRM nie). „vorher“ = Angaben beim
           Öffnen: hat sie inzwischen jemand geändert, 409 mit der neuen Fassung (ohne „vorher“ wie bisher) */
        case 'crm_interessent_save': {
            $me = require_perm('crm.bearbeiten', true);
            $b = body();
            $id = is_string($b['id'] ?? null) ? $b['id'] : '';
            $res = with_lock('crm-kunden', function () use ($b, $id, $me) {
                $doc = crm_interessenten_doc();
                $idx = null;
                foreach ($doc['liste'] as $i => $x) if ($x['id'] === $id) $idx = $i;
                if ($id !== '' && $idx === null) fail('Interessent nicht gefunden.', 404);
                if ($idx === null && count($doc['liste']) >= CRM_MAX_INTERESSENTEN) fail('Zu viele Interessenten (höchstens ' . CRM_MAX_INTERESSENTEN . ').', 422);
                $alt = $idx !== null ? $doc['liste'][$idx] : null;
                $fremd = [];
                foreach ($alt && is_array($b['vorher'] ?? null) ? CRM_INTERESSENT_FELDER : [] as $f => [, $was])
                    if (array_key_exists($f, $b['vorher']) && $b['vorher'][$f] !== (string)($alt[$f] ?? '')) $fremd[] = $was;
                if ($fremd) return ['id' => $id, 'konflikt' => 'Die Adresse wurde inzwischen von ' . (($alt['geaendertVon'] ?? '') ?: 'jemand anderem') . ' geändert (' . implode(', ', $fremd) . '). Bitte prüfen und erneut speichern.'];
                $row = crm_interessent_pruefen($b, $alt);
                $row = ['id' => $alt['id'] ?? crm_id('i')] + $row + ['erstellt' => $alt['erstellt'] ?? now(), 'erstelltVon' => $alt['erstelltVon'] ?? $me['name'],
                        'geaendert' => now(), 'geaendertVon' => $me['name']];
                if ($idx === null) $doc['liste'][] = $row; else $doc['liste'][$idx] = $row;
                crm_schreiben('crm-interessenten', $doc);
                return ['id' => $row['id'], 'neu' => $idx === null];
            });
            if (isset($res['konflikt'])) respond(['ok' => false, 'code' => 'konflikt', 'error' => $res['konflikt'], 'kunde' => crm_eintrag($res['id'])], 409);
            audit('crm', $res['neu'] ? 'CRM: Interessent angelegt' : 'CRM: Interessent geändert');
            respond(['ok' => true, 'kunde' => crm_eintrag($res['id'])]);
        }

        /* Vertreter 2 aus der Kundenliste ändern: Interessenten im CRM, Kunden der Verwaltung über deren Schnittstelle
           (kunde_vertreter2_setzen: Recht kunden.bearbeiten, Import überschreibt den Wert danach nicht mehr) */
        case 'crm_vertreter2': {
            $me = require_perm('crm.bearbeiten', true);
            $b = body();
            $key = crm_key_param($b['key'] ?? '');
            $nr = crm_text($b['vertreter2'] ?? '', 10, 'Vertreter 2');
            if ($key[0] !== 'i') {
                if (!may($me, 'kunden.bearbeiten')) fail('Dafür fehlt Ihnen die Berechtigung „Kunden bearbeiten“ (Verwaltung).', 403);
                kunde_vertreter2_setzen($key, $nr);
                respond(['ok' => true, 'kunde' => crm_eintrag($key)]);
            }
            $alt = with_lock('crm-kunden', function () use ($key, $nr, $me) {
                $doc = crm_interessenten_doc();
                foreach ($doc['liste'] as $i => $x) {
                    if ($x['id'] !== $key) continue;
                    $vorher = (string)($x['vertreter2'] ?? '');
                    if ($vorher === $nr) return $vorher;
                    if ($nr !== '' && !in_array($nr, array_column(crm_vertreter(), 'nr'), true)) throw new InvalidArgumentException('Diesen Vertreter gibt es nicht. Vertreter werden in der Verwaltung unter Stammdaten → Vertreter gepflegt.');
                    $doc['liste'][$i] = array_merge($x, ['vertreter2' => $nr, 'geaendert' => now(), 'geaendertVon' => $me['name']]);
                    crm_schreiben('crm-interessenten', $doc);
                    return $vorher;
                }
                fail('Interessent nicht gefunden.', 404);
            });
            if ($alt !== $nr) audit('crm', 'CRM: Interessent geändert', [['k' => "crm:$key|vertreter2", 'code' => 'Interessent', 'name' => '', 'f' => 'Vertreter 2', 'from' => $alt, 'to' => $nr]]);
            respond(['ok' => true, 'kunde' => crm_eintrag($key)]);
        }

        /* MHD-Ware: Wiedervorlage für ausgewählte Käufer. Je Kunde eine Notiz „MHD-Ware anbieten: …“ im Verlauf (einmal je Artikel
           und MHD, Schnappschuss von Firma und Nummer, GR-106) und die Wiedervorlage am gewählten Tag (eine frühere bleibt).
           Der nächste Schritt wird nie gekürzt oder überschrieben: leer → der Hinweis; sonst wird der Hinweis nur vorangestellt,
           wenn beides zusammen in 160 Zeichen passt (sonst steht er nur im Verlauf). Artikelname und MHD nimmt der Server aus
           MHD-Liste bzw. Umsatzdaten, nie aus dem Browser. Protokoll wie beim Kundenblatt (Wiedervorlage mit altem Wert). */
        case 'crm_mhd_wiedervorlage': {
            $me = require_perm('crm.bearbeiten', true);
            if (!may($me, 'crm.mhd_ware')) fail('Dafür fehlt Ihnen die Berechtigung „CRM: MHD-Ware“.', 403);
            $b = body();
            $code = crm_artikel_code($b['artikel'] ?? '');
            $datum = crm_datum($b['datum'] ?? '', 'Wiedervorlage');
            if ($datum === '') $datum = date('Y-m-d');
            $roh = $b['kunden'] ?? null;
            if (!is_array($roh) || !array_is_list($roh) || !$roh) fail('Bitte mindestens einen Kunden auswählen.', 422);
            if (count($roh) > CRM_MHD_MAX_KUNDEN) fail('Höchstens ' . CRM_MHD_MAX_KUNDEN . ' Kunden auf einmal.', 422);
            $gueltig = crm_schluessel_menge();
            $keys = [];
            foreach ($roh as $k) {
                $k = is_string($k) ? trim($k) : '';
                if (!preg_match('/^[A-Za-z0-9_-]{1,40}$/', $k) || !isset($gueltig[$k])) fail('Kunde nicht gefunden.', 404);
                $keys[$k] = true;
            }
            $keys = array_keys($keys);
            $schritt = crm_mhd_schritt(crm_mhd_artikel($code, crm_mhd_liste()));
            [$n, $d] = with_lock('crm-kunden', function () use ($keys, $schritt, $datum, $me, $gueltig) {
                $doc = crm_kunden_doc();
                $akt = crm_aktivitaeten_doc();
                $notiert = [];
                foreach ($akt['liste'] as $a) if (($a['notiz'] ?? '') === $schritt) $notiert[$a['key']] = true;
                $d = [];
                foreach ($keys as $key) {
                    $alt = $doc['eintraege'][$key] ?? [];
                    $altSchritt = (string)($alt['naechsterSchritt'] ?? '');
                    $kombi = $schritt . ' · ' . $altSchritt;
                    $neuSchritt = $altSchritt === '' ? $schritt : (str_contains($altSchritt, $schritt) || mb_strlen($kombi) > 160 ? $altSchritt : $kombi);
                    $altWv = (string)($alt['wiedervorlage'] ?? '');
                    $neu = ['naechsterSchritt' => $neuSchritt, 'wiedervorlage' => $altWv !== '' && $altWv <= $datum ? $altWv : $datum];
                    [$firma, $nr, $istAktiv] = $gueltig[$key];
                    $d = array_merge($d, crm_protokoll_aenderungen($key, $nr, crm_blatt($alt, $key[0] === 'i', $istAktiv), $neu));
                    if ($neu['naechsterSchritt'] !== $altSchritt || $neu['wiedervorlage'] !== $altWv)
                        $doc['eintraege'][$key] = array_merge($alt, $neu, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
                    if (!isset($notiert[$key]))
                        $akt['liste'][] = ['id' => crm_id('a'), 'key' => $key, 'art' => 'Notiz', 'notiz' => $schritt, 'naechster' => '', 'faellig' => $neu['wiedervorlage'],
                                           'at' => now(), 'von' => $me['name'], 'vonId' => $me['id'], 'firma' => $firma, 'nr' => $nr];   // Schnappschuss (GR-106)
                }
                if (count($akt['liste']) > CRM_MAX_AKTIVITAETEN) $akt['liste'] = array_slice($akt['liste'], -CRM_MAX_AKTIVITAETEN);
                crm_schreiben('crm-aktivitaeten', $akt);
                crm_schreiben('crm-kunden', $doc);
                return [count($keys), $d];
            });
            audit('crm', 'CRM: Wiedervorlage für MHD-Ware (' . $n . ($n === 1 ? ' Kunde)' : ' Kunden)'), $d);   // eigener Eintrag mit den Änderungen (Wiedervorlage mit altem Wert)
            $set = array_flip($keys);
            respond(['ok' => true, 'anzahl' => $n, 'kunden' => array_values(array_filter(crm_liste(), function ($e) use ($set) { return isset($set[$e['key']]); }))]);
        }

        /* ---------- Akquise (module/crm/akquise.php): Pool möglicher Kunden bis zur Übernahme ins CRM ----------
           Seit 04.12.2026 (Inhaber) nur mit crm.master (akq_master) – außer „Neuer Interessent“ der Kundenliste (crm_akquise_save
           mit „crm“, prüft akq_speichern) */
        case 'crm_akquise': {
            $me = require_perm('crm.sehen');
            akq_master($me);
            header('Cache-Control: no-store');
            respond(akq_start($me));
        }
        /* Poolsuche – lesend, aber per POST: die Suchwörter (Firmen, Namen) stehen so nicht in der Adresse */
        case 'crm_akquise_pool': {
            $me = require_perm('crm.sehen', true);
            akq_master($me);
            header('Cache-Control: no-store');
            respond(akq_pool(body(), $me));
        }
        case 'crm_akquise_ziehen': {
            $me = require_perm('crm.bearbeiten', true);
            akq_master($me);
            respond(akq_ziehen(body()['ids'] ?? null, $me));
        }
        /* An einen Verkäufer geben (Inhaber 04.12.2026): die Kontakte werden Interessenten des Vertreters – Antwort: ihre Einträge */
        case 'crm_akquise_zuweisen': {
            $me = require_perm('crm.bearbeiten', true);
            akq_master($me);
            $b = body();
            respond(akq_zuweisen($b['ids'] ?? null, $b['vertreter'] ?? null, $me));
        }
        case 'crm_akquise_save': {
            $me = require_perm('crm.bearbeiten', true);
            respond(akq_speichern(body(), $me));
        }
        case 'crm_akquise_stand': {
            $me = require_perm('crm.bearbeiten', true);
            akq_master($me);
            respond(akq_stand_setzen(body(), $me));
        }
        /* Ins CRM übernehmen: der Kontakt wird Interessent – die Antwort ist sein Eintrag der Kundenliste */
        case 'crm_akquise_uebernehmen': {
            $me = require_perm('crm.bearbeiten', true);
            akq_master($me);
            respond(['ok' => true, 'kunde' => crm_eintrag(akq_uebernehmen(body()['id'] ?? '', $me))]);
        }
        /* Pool pflegen (Inhaber 03.12.2026): gewählte Kontakte zu einem zusammenfassen bzw. löschen – nur mit crm.master */
        case 'crm_akquise_zusammenfassen':
        case 'crm_akquise_loeschen': {
            $me = require_perm('crm.bearbeiten', true);
            if (!may($me, 'crm.master')) fail('Den Pool pflegen darf nur, wer das Recht „CRM: Master-Cockpit“ hat.', 403);
            $b = body();
            respond($action === 'crm_akquise_loeschen' ? akq_loeschen($b['ids'] ?? null) : akq_zusammenfassen($b['ids'] ?? null, $b['haupt'] ?? null, $me));
        }
        /* Liste importieren (Vorschau ohne „uebernehmen“): nur mit crm.master */
        case 'crm_akquise_import': {
            $me = require_perm('crm.bearbeiten', true);
            if (!may($me, 'crm.master')) fail('Listen importieren darf nur, wer das Recht „CRM: Master-Cockpit“ hat.', 403);
            $b = body();
            respond(akq_import($b, $me, ($b['uebernehmen'] ?? false) === true));
        }

        /* Liste als CSV (Excel) – nur mit eigenem Recht, im Protokoll vermerkt */
        case 'crm_export': {
            $me = require_perm('crm.exportieren', true);
            $liste = crm_liste();
            audit('crm', 'CRM: Liste als CSV heruntergeladen (' . count($liste) . ' Einträge)');
            $name = 'CRM_' . date('Y-m-d') . '.csv';
            header('Content-Type: text/csv; charset=utf-8');
            header('Content-Disposition: attachment; filename="' . $name . '"');
            header('Cache-Control: private, no-store');
            header('X-Content-Type-Options: nosniff');
            echo crm_csv($liste, crm_vertreter());
            exit;
        }
}
