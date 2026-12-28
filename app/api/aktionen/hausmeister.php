<?php
declare(strict_types=1);
/* Aktionen: Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Oberfläche hausmeister.intern, Daten und Regeln in
   app/api/module/hausmeister/hausmeister.php).
   Rechte (GR-103): jede Aktion verlangt mindestens hausmeister.melden; die Liste der erledigten Aufgaben hausmeister.bearbeiten,
   die Orte hausmeister.verwalten. Was bei einer einzelnen Aufgabe erlaubt ist, entscheidet HM_SCHRITTE.
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Antwort nach einer Änderung; Protokoll und E-Mail nur, wenn sie neu ist (nicht beim zweiten Absenden desselben Formulars) */
function hm_antwort(array $a, bool $neu, array $ich, string $was, ?callable $mail = null): void
{
    if ($neu) {
        if ($mail) $mail();
        audit('hausmeister', 'Hausmeister: Aufgabe ' . $a['nr'] . ' „' . $a['titel'] . '“ (' . $a['ort'] . ') – ' . $was);
    }
    respond(['ok' => true, 'neu' => $neu, 'aufgabe' => hm_voll($a, $ich)]);
}

if (str_starts_with($action, 'hausmeister_')) { require_once __DIR__ . '/../lib/dateiablage.php'; header('Cache-Control: no-store'); }

try {
    switch ($action) {
        /* Alles für die Seite: Rechte, Auswahllisten, Aufgaben (zu tun nur mit „bearbeiten“) und eigene Meldungen */
        case 'hausmeister_start': {
            respond(['ok' => true] + hm_start(hm_ich(require_perm('hausmeister.melden'))));
        }

        /* Erledigte Aufgaben, neueste zuerst: ?q= Suche, ?ab= Beginn (je Aufruf HM_ERLEDIGT_SEITE) */
        case 'hausmeister_erledigt': {
            $ich = hm_ich(require_perm('hausmeister.bearbeiten'));
            $l = hm_erledigte(hm_doc(), is_string($_GET['q'] ?? null) ? mb_substr($_GET['q'], 0, 80) : '');
            $ab = max(0, (int)($_GET['ab'] ?? 0));
            respond(['ok' => true, 'anzahl' => count($l), 'aufgaben' => array_map(fn($a) => hm_zeile($a, $ich), array_slice($l, $ab, HM_ERLEDIGT_SEITE))]);
        }

        /* Beim Einstellen: was am gewählten Ort (?ort=) schon gemeldet ist */
        case 'hausmeister_am_ort': {
            require_perm('hausmeister.melden');
            respond(['ok' => true, 'aufgaben' => hm_am_ort(hm_doc(), is_string($_GET['ort'] ?? null) ? $_GET['ort'] : '')]);
        }

        /* Eine Aufgabe mit Verlauf */
        case 'hausmeister_aufgabe': {
            $ich = hm_ich(require_perm('hausmeister.melden'));
            respond(['ok' => true, 'aufgabe' => hm_voll(hm_holen(hm_doc(), $ich, $_GET['id'] ?? null), $ich)]);
        }

        /* Foto einer Aufgabe anzeigen: ?id=<Aufgabe>&foto=<Foto>[&klein=1] – wer die Aufgabe sieht, sieht ihre Fotos */
        case 'hausmeister_foto': {
            $ich = hm_ich(require_perm('hausmeister.melden'));
            if (session_status() === PHP_SESSION_ACTIVE) session_write_close();   // sonst lädt eine Liste ihre Bilder nacheinander
            foreach (hm_fotos(hm_holen(hm_doc(), $ich, $_GET['id'] ?? null)['verlauf']) as $f)
                if ($f['gross']['id'] === ($_GET['foto'] ?? null)) ablage_bild_senden(HM_BEREICH, $f[empty($_GET['klein']) ? 'gross' : 'klein']['id'], 'image/jpeg');
            fail('Foto nicht gefunden.', 404);
        }

        /* Foto hochladen (vom Gerät verkleinert); gehört erst mit dem Einstellen bzw. Vermerk zu einer Aufgabe */
        case 'hausmeister_foto_hochladen': {
            respond(['ok' => true] + hm_foto_hochladen(hm_ich(require_perm('hausmeister.melden', true)), body()));
        }

        /* Neue Aufgabe: {schluessel, titel, ort, eile, termin, text, fotos} – schluessel: siehe hm_aendern */
        case 'hausmeister_einstellen': {
            $ich = hm_ich(require_perm('hausmeister.melden', true));
            [$a, $neu] = hm_einstellen($ich, body());
            hm_antwort($a, $neu, $ich, 'eingestellt (' . HM_EILE[$a['eile']] . ')', fn() => hm_mail_neu($a, $ich));
        }

        /* Nächster Schritt einer Aufgabe: {schluessel, id, schritt, text?, grund?, fotos?} */
        case 'hausmeister_schritt': {
            $ich = hm_ich(require_perm('hausmeister.melden', true));
            $b = body();
            [$a, $neu] = hm_schritt($ich, $b);
            $was = ['vermerk' => 'Vermerk', 'oeffnen' => 'wieder geöffnet', 'antworten' => 'Rückfrage beantwortet'][$b['schritt']] ?? HM_STAND[$a['stand']] . ($a['grund'] === '' ? '' : ' (' . HM_GRUENDE[$a['grund']] . ')');
            hm_antwort($a, $neu, $ich, $was, fn() => hm_mail_schritt($a, $ich, $b['schritt']));
        }

        /* Angaben ändern: {schluessel, id, r, titel, ort, eile, termin, text} */
        case 'hausmeister_aendern': {
            $ich = hm_ich(require_perm('hausmeister.melden', true));
            [$a, $neu] = hm_angaben_aendern($ich, body());
            hm_antwort($a, $neu, $ich, 'Angaben geändert');
        }

        case 'hausmeister_orte_save': {
            require_perm('hausmeister.verwalten', true);
            $e = hm_orte_speichern(body());
            audit('hausmeister', 'Hausmeister: Orte gespeichert (' . count($e['orte']) . ')');
            respond(['ok' => true, 'orte' => $e['orte'], 'orteRev' => $e['rev']]);
        }
    }
} catch (WaAntwort $e) {
    respond($e->daten, $e->status);   // hm_ablehnen()
}
