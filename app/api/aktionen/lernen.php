<?php
declare(strict_types=1);
/* Aktionen: Lernen – eigene Übungen mit Stand und Fortschritt der Mitarbeiter (Oberfläche lernen.intern, Daten und Regeln in
   app/api/module/lernen/lernen.php).
   Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

if (str_starts_with($action, 'lernen_')) header('Cache-Control: no-store');

switch ($action) {
    /* Eigene Übungen mit Stand und ob der Mitarbeiter den Fortschritt aller sehen darf */
    case 'lernen_start': {
        $me = require_perm('lernen.ueben');
        $x = ln_uebungen_fuer($me);
        respond(['ok' => true, 'module' => ln_module($x), 'uebungen' => (object)$x, 'stand' => (object)ln_abschluesse($x, (array)(ln_stand()['stand'][$me['id']] ?? [])),
                 'fortschritt' => may($me, 'lernen.fortschritt')]);
    }

    /* Eigene Übung geschafft: {id} */
    case 'lernen_geschafft': {
        $me = require_perm('lernen.ueben', true);
        $id = body()['id'] ?? null;
        respond(['ok' => true, 'stand' => ln_geschafft($me, is_string($id) ? $id : '')]);
    }

    /* Stand aller Mitarbeiter */
    case 'lernen_fortschritt': {
        require_perm('lernen.fortschritt');
        $x = ln_verzeichnis();
        respond(['ok' => true, 'module' => ln_module($x), 'uebungen' => (object)$x, 'mitarbeiter' => ln_fortschritt()]);
    }
}
