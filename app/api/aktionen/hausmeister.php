<?php
declare(strict_types=1);
/* Aktionen: Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Oberfläche hausmeister.intern, Daten und Regeln in
   app/api/module/hausmeister/hausmeister.php).
   Rechte (GR-103): jede Aktion verlangt mindestens hausmeister.melden; die Liste der erledigten Aufgaben hausmeister.bearbeiten,
   die Orte hausmeister.verwalten. Was bei einer einzelnen Aufgabe erlaubt ist, entscheidet HM_SCHRITTE.
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Protokoll und Antwort nach einer Änderung */
function hm_antwort(array $a, array $me, string $was): void
{
    audit('hausmeister', 'Hausmeister: Aufgabe ' . $a['nr'] . ' „' . $a['titel'] . '“ (' . $a['ort'] . ') – ' . $was);
    respond(['ok' => true, 'aufgabe' => hm_voll($a, $me)]);
}

if (str_starts_with($action, 'hausmeister_')) { require_once __DIR__ . '/../lib/dateiablage.php'; header('Cache-Control: no-store'); }

switch ($action) {
        /* Alles für die Seite: Rechte, Auswahllisten, Aufgaben (zu tun nur mit „bearbeiten“) und eigene Meldungen */
        case 'hausmeister_start': {
            $me = require_perm('hausmeister.melden');
            respond(['ok' => true] + hm_start($me));
        }

        /* Erledigte Aufgaben, neueste zuerst: ?q= Suche, ?ab= Beginn (je Aufruf HM_ERLEDIGT_SEITE) */
        case 'hausmeister_erledigt': {
            $me = require_perm('hausmeister.bearbeiten');
            $l = hm_erledigte(hm_doc(), is_string($_GET['q'] ?? null) ? mb_substr($_GET['q'], 0, 80) : '');
            $ab = max(0, (int)($_GET['ab'] ?? 0));
            respond(['ok' => true, 'anzahl' => count($l), 'aufgaben' => array_map(fn($a) => hm_zeile($a, $me), array_slice($l, $ab, HM_ERLEDIGT_SEITE))]);
        }

        /* Eine Aufgabe mit Verlauf */
        case 'hausmeister_aufgabe': {
            $me = require_perm('hausmeister.melden');
            respond(['ok' => true, 'aufgabe' => hm_voll(hm_holen(hm_doc(), $me, $_GET['id'] ?? null), $me)]);
        }

        /* Foto einer Aufgabe anzeigen: ?id=<Aufgabe>&foto=<Foto>[&klein=1] – wer die Aufgabe sieht, sieht ihre Fotos */
        case 'hausmeister_foto': {
            $me = require_perm('hausmeister.melden');
            foreach (hm_fotos(hm_holen(hm_doc(), $me, $_GET['id'] ?? null)['verlauf']) as $f)
                if ($f['gross']['id'] === ($_GET['foto'] ?? null)) ablage_bild_senden(HM_BEREICH, $f[empty($_GET['klein']) ? 'gross' : 'klein']['id'], 'image/jpeg');
            fail('Foto nicht gefunden.', 404);
        }

        /* Foto hochladen (vom Gerät verkleinert); gehört erst mit dem Einstellen bzw. Vermerk zu einer Aufgabe */
        case 'hausmeister_foto_hochladen': {
            $me = require_perm('hausmeister.melden', true);
            respond(['ok' => true] + hm_foto_hochladen($me, body()));
        }

        case 'hausmeister_einstellen': {
            $me = require_perm('hausmeister.melden', true);
            [$a, $neu] = hm_einstellen($me, body());
            if (!$neu) respond(['ok' => true, 'aufgabe' => hm_voll($a, $me)]);
            hm_mail_neu($a, $me);
            hm_antwort($a, $me, 'eingestellt (' . HM_EILE[$a['eile']] . ')');
        }

        /* Nächster Schritt einer Aufgabe: {id, schritt, text?, grund?, fotos?} */
        case 'hausmeister_schritt': {
            $me = require_perm('hausmeister.melden', true);
            $b = body();
            $a = hm_schritt($me, $b);
            hm_mail_schritt($a, $me, $b['schritt']);
            hm_antwort($a, $me, ['vermerk' => 'Vermerk', 'oeffnen' => 'wieder geöffnet', 'antworten' => 'Rückfrage beantwortet'][$b['schritt']] ?? HM_STAND[$a['stand']] . ($a['grund'] === '' ? '' : ' (' . HM_GRUENDE[$a['grund']] . ')'));
        }

        /* Angaben ändern: {id, r, titel, ort, eile, termin, text} */
        case 'hausmeister_aendern': {
            $me = require_perm('hausmeister.melden', true);
            hm_antwort(hm_angaben_aendern($me, body()), $me, 'Angaben geändert');
        }

        case 'hausmeister_orte_save': {
            require_perm('hausmeister.verwalten', true);
            $e = hm_orte_speichern(body());
            audit('hausmeister', 'Hausmeister: Orte gespeichert (' . count($e['orte']) . ')');
            respond(['ok' => true, 'orte' => $e['orte'], 'orteRev' => $e['rev']]);
        }
}
