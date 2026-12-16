<?php
declare(strict_types=1);
/* Aktionen: Modul Container-Import – Auswertung je Lieferant, Schlachthof und Farmer und Partie eines Containers im Bestand
   (Auftrag des Inhabers 16.12.2026; Funktionen in app/api/module/containerimport/auswertung.php). Eingebunden am Ende von
   aktionen/containerimport.php, dessen Helfer eudr_leser hier gilt. Beide Aktionen lesen nur.
   Rechte (GR-103): Modulzugang und „EUDR ansehen“; die Partie im Bestand zusätzlich Zugang zum Bereich Bestand und „Bestand
   ansehen“ (wie die Aktion stock des Bestands; das Fachrecht allein öffnet keinen Bereich – Daten des Moduls Bestand über
   dessen Schnittstelle, GR-101), nie Einkaufspreise (GR-008). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar
require_once __DIR__ . '/../module/containerimport/auswertung.php';

switch ($action) {
        /* Auswertung der Container (GET von, bis: Tag JJJJ-MM-TT oder leer; archiv=1 mit archivierten Containern) */
        case 'containerimport_auswertung': {
            eudr_leser();
            $von = eudr_datum($_GET['von'] ?? '', 'Zeitraum von');
            $bis = eudr_datum($_GET['bis'] ?? '', 'Zeitraum bis');
            if ($von !== '' && $bis !== '' && $bis < $von) fail('Zeitraum: „bis“ liegt vor „von“.', 422);
            header('Cache-Control: no-store');
            respond(['ok' => true, 'von' => $von, 'bis' => $bis] + ci_auswertung($von, $bis, ($_GET['archiv'] ?? '') === '1'));
        }

        /* Partie eines Containers (GET sendung) im Bestand: Treffer mit Artikel, Menge, Kolli, MHD, Ankunft – ohne Einkaufspreis */
        case 'containerimport_bestand': {
            $me = eudr_leser();
            require_perm('bestand.sehen');   // Bestandsdaten nur mit den Rechten des Bestands: Fachrecht und Zugang zum Bereich
            if (!modul_zugang_frei($me, 'bestand')) fail('Den Bestand sieht nur, wer Zugang zum Bereich „Bestand“ hat.', 403);
            header('Cache-Control: no-store');
            [, $s] = eudr_holen(eudr_sendungen(), $_GET['sendung'] ?? '');
            respond(['ok' => true] + ci_bestand_partie($s['partie']));
        }
}
