<?php
/*
 * API-Einstieg der STAFL-Plattform (/api/?action=…): prüft jede Anfrage (Herkunft, Host, Schreibschutz, Sperren,
 * Wartung, Modulzugang) und bindet die Aktionen aus aktionen/*.php ein. Ablauf: docs/entwickler/03-server.md.
 *
 * Wochenangebot – API
 *
 * Öffentlich:
 *   GET  ?action=offer            veröffentlichtes Angebot
 * Eingabebereich (Anmeldung nötig, Schreibzugriffe zusätzlich mit CSRF-Token):
 *   Rollen: viewer (nur ansehen) < editor (bearbeiten/veröffentlichen) < admin (+ Nutzer, Protokoll)
 *   GET  ?action=status           Anmeldestatus / Ersteinrichtung nötig?
 *   POST ?action=setup            ersten Administrator anlegen (nur solange es keinen Nutzer gibt)
 *   POST ?action=login | logout   Anmeldung mit Benutzername + Passwort
 *   GET  ?action=draft            Entwurf + veröffentlichter Stand
 *   POST ?action=save_draft       Entwurf speichern
 *   POST ?action=discard_draft    Entwurf verwerfen
 *   POST ?action=publish          Entwurf veröffentlichen (vorheriger Stand wird archiviert)
 *   GET  ?action=versions         frühere Veröffentlichungen
 *   GET  ?action=version&id=…     eine frühere Veröffentlichung
 *   POST ?action=change_password
 *   GET  ?action=history_list | history_data   Preisverlauf (Wochen-Stände)
 *   GET  ?action=history_prev&week=&year=      Preise der Vorwoche (jüngste gespeicherte Woche davor)
 *   POST ?action=history_import | history_delete
 *   GET  ?action=stock            Bestand (Mengen, MHD) – nur angemeldet, nie öffentlich
 *   POST ?action=stock_import     Bestandsliste übernehmen (Bearbeiter)
 *   GET  ?action=einkauf          Fehlmengen offener Bestellwünsche gegenüber dem Bestand (angemeldet; Kundennamen ab Bearbeiter)
 *   POST ?action=einkauf_melden   Einkauf per E-Mail benachrichtigen (Bearbeiter; Empfänger unter Benachrichtigungen)
 *   GET  ?action=master           Stammdaten je Artikelnummer (Bezeichnung, Fleischart, Herkunft, Zustand)
 *   POST ?action=master_save      Stammdaten speichern (Bearbeiter)
 *   GET  ?action=users | log      Nutzerliste / Protokoll (nur Administrator)
 *   GET  ?action=security_status  Sicherheitsübersicht (nur Administrator)
 *   POST ?action=security_diag | security_export   nur lesende Diagnosen; Sicherheitsprotokoll als CSV (Administrator)
 *   GET  ?action=security_integrity  letzte Dateiprüfung; POST {run:true} jetzt prüfen (Administrator)
 *   POST ?action=security_save | session_end | ip_unblock | user_unlock | geo_update
 *   GET  ?action=offers            Angebote (Standard + Kundenangebote), angemeldet
 *   POST ?action=offers_save       Angebote anlegen/umbenennen/Regel ändern (Bearbeiter), löschen (Administrator)
 *   GET  ?action=kunden            Kundenstammdaten (nur Administrator); POST kunde_save | kunde_delete
 *   POST ?action=kunden_import     Kundenstammdaten aus der Warenwirtschaft (CSV im Browser gelesen; pruefen = Vorschau)
 *   GET  ?action=import_arten · POST import_pruefen | import_uebernehmen   Importzentrale (Recht je Importart)
 *   GET  ?action=einzel_liste | einzel_detail | einzel_artikel   Einzelangebote je Kunde; POST einzel_save | einzel_status | einzel_loeschen | einzel_senden
 *   GET  ?action=kundengruppen     Kundengruppen (Stammdaten); POST kundengruppen_save (ganze Liste, Revision)
 *   GET  ?action=vkgruppen         VK-Gruppen (Stammdaten, Artikel über vkGruppe); POST vkgruppen_save
 *   GET  ?action=vertreter         Vertreter (Stammdaten, Kunden über vertreter/vertreter2); POST vertreter_save
 *   GET  ?action=kunde_status      Kunden-Anmeldung auf der Angebotsseite; POST kunde_login | kunde_logout | kunde_passwort
 *   POST ?action=kunde_token_check | kunde_token_set   Passwort über Link aus der E-Mail festlegen (Einladung/Zurücksetzen)
 *   GET  ?action=fw_status | fw_verkehr | fw_export   Schutzzentrale (Administrator); POST fw_save | fw_sperren | fw_freigeben | fw_feed_update | fw_vorlage | fw_import
 *   GET  ?action=waf_probe&p=…     Falle für Angriffswerkzeuge (Caddy leitet z. B. /wp-login.php hierher) → 404, Treffer zählen
 *   GET  ?action=mail_info         Kurzinfo E-Mail-Versand (eingerichtet, Angebotswoche) für Nutzer mit Kundenrechten
 *   GET  ?action=mail_status       E-Mail-Versand (nur Administrator); POST mail_save | mail_test | kunde_mail | kunden_rundmail | kunden_mail_vorschau
 *   POST ?action=kunde_bestellung  Bestellwunsch eines Kunden (Preise serverseitig aus dem Angebot) → E-Mail an uns (+ Kopie)
 *   POST ?action=bestell_settings_save   Bestellfunktion ein/aus, Kopie an Kunden (nur Administrator)
 *   POST ?action=fracht_save             Frachtfreigrenze, Frachtanteil je Staffel, Zusatz im Hinweis (nur Administrator)
 *   POST ?action=benachrichtigung_save | benachrichtigung_test   Benachrichtigungen an Mitarbeiter (nur Administrator)
 *   POST ?action=wartung_save      Wartungsmodus ein/aus (Administrator, mit Passwortbestätigung; Sicherheit → System)
 *   GET  ?action=kunde_merkliste   Merkliste des angemeldeten Kunden; POST kunde_merkliste_save (Kunden-CSRF)
 *   POST ?action=kunde_abmelden_info | kunde_abmelden   Abmeldelink aus der Angebotsmail (öffentlich, Code im Link)
 *   POST ?action=abmelden1&t=…     Ein-Klick-Abmeldung aus dem E-Mail-Programm (RFC 8058, Formular statt JSON)
 *   POST ?action=mail_konto_save   Postfach/Absender speichern (nur Administrator; Passwort verschlüsselt, nie zurückgegeben)
 *   POST ?action=login_2fa        zweiter Anmeldeschritt (Code aus der Authenticator-App)
 *   POST ?action=twofa_begin | twofa_enable | twofa_disable   eigene Zwei-Faktor-Anmeldung
 *   GET  ?action=passkey_list · POST passkey_begin | passkey_register | passkey_rename | passkey_delete   eigene Passkeys
 *   POST ?action=passkey_login_begin | passkey_login   Anmeldung mit Passkey (ohne Benutzername oder als zweiter Schritt)
 *   POST ?action=user_save | user_delete   (inkl. abweichender Rechte je Nutzer: grant/deny)
 *   GET  ?action=rechte · POST ?action=rechte_save   Rechte je Rolle (Administrator)
 *   GET  ?action=module_status   Module, Oberflächen, Freigabe, Wartung und Zugang (angemeldet; lib/module.php)
 *   POST ?action=modul_wartung_save   Wartung eines Bereichs starten/planen/beenden (Administrator, immer mit Bestätigung)
 *   HR (Oberfläche hr.intern): GET hr_start | hr_monat · POST hr_antrag | hr_antrag_zurueckziehen   eigener Urlaub (hr.antrag)
 *   GET hr_verwaltung · POST hr_entscheiden | hr_eintrag_save | hr_person_save | hr_einstellungen_save | hr_export | hr_import_*   Personalstelle (hr.verwalten)
 *
 * Alle Daten liegen als .php-Dateien mit Zugriffssperre im Datenordner –
 * sie lassen sich auch ohne .htaccess nicht direkt im Browser abrufen.
 */
declare(strict_types=1);
const WA_API = true;
// Fehler nie im Browser anzeigen (nur ins Server-Protokoll) und die PHP-Version nicht verraten –
// unabhängig von der php.ini des Containers (das offizielle Image zeigt Fehler sonst an)
ini_set('display_errors', '0');
ini_set('display_startup_errors', '0');
ini_set('log_errors', '1');
header_remove('X-Powered-By');
// Datum und Uhrzeit (E-Mails, Ausdrucke, „gültig bis“, Wunschtermine) in deutscher Zeit – das PHP-Image rechnet sonst in UTC
// und zeigt nachts bzw. in Mails 1–2 Stunden falsch an. Gespeichert wird weiter in UTC (now(), gmdate).
date_default_timezone_set('Europe/Berlin');

require __DIR__ . '/lib/laden.php';   // Einstellungen, Speicherschicht und Funktionen der Fachbereiche ($CFG, $DATA)
abwehr_beginnen();   // jede abgewiesene oder auffällige Anfrage ins Sicherheitszentrum (lib/abwehr.php)

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: same-origin');

set_exception_handler(function (Throwable $e) {
    store_rollback();
    error_log('[wochenangebot] ' . $e->getMessage());
    abwehr_melden('fehler', get_class($e) . ' in ' . basename($e->getFile()) . ':' . $e->getLine());   // ohne Meldungstext (kann Daten enthalten)
    respond(['ok' => false, 'error' => 'Interner Fehler auf dem Server.'], 500);
});

/* ---------------- Aktionen ---------------- */

$action = (string)($_GET['action'] ?? '');
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
/* Eigenschaften der Aktion aus dem Register (regeln/aktionen/<modul>.toml → lib/aktionen-liste.php): Modul, Oberfläche,
   schreibend, öffentlich, pausiert im Wartungsmodus. Unbekannte Aktionen: nicht öffentlich, nicht schreibend → am Ende 404.
   Neue Aktionen nur dort eintragen und `python3 werkzeuge/regeln.py erzeugen` ausführen (die CI prüft das). */
$AKTION = AKTIONEN[$action] ?? null;
/* Nur Anfragen von der eigenen Seite (lib/herkunft.php, GR-109) – vor allen weiteren Prüfungen, Firewall und Anmeldung */
herkunft_pruefen($AKTION, $method);
/* Aktion nur auf ihrem Host (lib/herkunft.php, GR-109): Aktionen eigener Modulseiten (z. B. hr.intern) nur dort */
if ($action !== 'waf_probe') host_pruefen($AKTION);   // die Falle steht auf allen Hosts (Caddyfile, Abschnitt „falle“)
/* Schutz: Sperrliste, Firewall (Angriffsmuster), Fehlerbremse und Live-Verkehr (lib/firewall.php) – vor allen Abweisungen, die
   nichts über die Anfrage sagen (405, 410 …): sonst ließen sich Funktionen ungebremst durchprobieren */
fw_guard($action);
$schreibend = $AKTION !== null && ($AKTION['schreibend'] === true || ($AKTION['schreibend'] === 'post' && $method === 'POST'));
if ($schreibend) {
    if ($method !== 'POST') fail('Methode nicht erlaubt.', 405);
    if (stripos((string)($_SERVER['CONTENT_TYPE'] ?? ''), 'application/json') !== 0) fail('Ungültige Anfrage.', 415);
}

/* Alter Eingabebereich stillgelegt (lib/oidc.php): auf diesem Host nur noch Kundenseite und Kundenfunktionen; Status bleibt
   (Healthcheck, Hinweis mit neuer Adresse), Abmelden beendet eine alte Sitzung. Alle Mitarbeiteraktionen: 410 mit Ziel. */
if (eigene_anmeldung_stillgelegt() && !($AKTION !== null && $AKTION['oeffentlich']) && !in_array($action, ['status', 'logout'], true)) {
    respond(['ok' => false, 'code' => 'umgezogen', 'ziel' => eingabe_adresse(),
             'error' => 'Der Eingabebereich ist umgezogen – bitte über das Mitarbeiter-Dashboard anmelden: ' . eingabe_adresse()], 410);
}
/* Keycloak-Host (lib/oidc.php): eigene Anmeldeverfahren gibt es dort nicht (GR-110) – nur zentrale Anmeldung */
if ($AKTION !== null && $AKTION['lokale_anmeldung'] && oidc_modus()) fail('Die Anmeldung erfolgt zentral über die STAFL-Anmeldung.', 403);

/* Ländersperre (ganze Seite oder nur Eingabebereich) */
/* Öffentlicher Bereich = Angebotsseite inkl. Kunden-Anmeldung (Kundenangebote verlangen dort selbst eine Anmeldung) */
$isPublic = $AKTION !== null && $AKTION['oeffentlich'] && !($action === 'offer' && !empty($_GET['draft']));
// Mitarbeiter-Sitzung ruft ein nicht öffentliches Angebot ab (Kundenpreise, Einzelangebote): gelten IP-Freigabe und
// Ländersperre des Eingabebereichs – auch wenn die Aktion sonst zur öffentlichen Angebotsseite gehört
if ($isPublic && $action === 'offer') {
    $oidQ = (string)($_GET['angebot'] ?? OFFER_STD);
    if (($oidQ !== '' && $oidQ !== OFFER_STD) || !std_public()) { if (current_user()) $isPublic = false; }
}
$S = sec();
if (!empty($S['geoEnabled']) && (!$isPublic || $S['geoScope'] === 'all')) {
    $cc = geo_blocked(client_ip(), $S);
    if ($cc !== null) {
        geo_count($cc);
        abwehr_melden('land', $cc);
        fail('Der Zugriff aus Ihrem Land ist leider nicht möglich.', 403);
    }
}

/* Wartungsmodus: Angebotsseite und Kundenfunktionen pausieren; Mitarbeiter arbeiten normal weiter – im Notfallmodus nur noch
   Administratoren (lib/notfall.php). Abmelden vom Wochenangebot und Kunden-Abmelden bleiben immer möglich. */
if ($AKTION !== null && $AKTION['kunden_wartung'] && ($W = wartung()) && !kunden_wartung_ausnahme(current_user())) {
    header('Retry-After: 600');
    respond(['ok' => false, 'wartung' => true, 'error' => $W['message'], 'until' => $W['until']], 503);
}

/* IP-Freigabe für den Eingabebereich (die öffentliche Angebotsseite bleibt frei). Ausnahme: der Notzugang über den SSH-Tunnel
   (lib/oidc.php, notzugang_host) – dorthin kommt nur, wer sich am Server anmelden kann; die Besucheradresse ist dort die
   interne Adresse des Tunnels und stünde nie in der Liste. Ebenso der Status auf dem Host ohne Eingabebereich (Kundenseite): er
   antwortet dort immer ohne Anmeldung und ohne Mitarbeiterdaten, und die Gesundheitsprüfung nach jedem Release fragt ihn von der
   internen Adresse des Servers ab (deploy/freigabe-einspielen.sh) – mit 403 ginge jedes Release automatisch wieder zurück. */
if (!$isPublic && !notzugang_host() && !($action === 'status' && eigene_anmeldung_stillgelegt())) {
    if (!empty($S['ipEnabled']) && $S['adminIps'] && !ip_allowed(client_ip(), $S['adminIps'])) {
        abwehr_melden('ip');
        fail('Der Eingabebereich ist von dieser Internetadresse (' . client_ip() . ') aus nicht freigegeben.', 403);
    }
}

/* Wartung und Freigabe je Oberfläche (lib/module.php, GR-102/GR-107) – nach Länder- und IP-Sperre, vor der Aktion */
modul_durchsetzen($AKTION);
/* Modulzugang je Rolle (lib/rechte.php, GR-103): ohne „<modul>.zugang“ laufen auf dem Host des Moduls keine Aktionen */
modul_zugang_durchsetzen($AKTION);

try {
    orders_action($action);
    // Aktionen nach Fachbereichen (app/api/aktionen); keine passende Aktion → 404
    require __DIR__ . '/aktionen/angebote.php';
    require __DIR__ . '/aktionen/kundenportal.php';
    require __DIR__ . '/aktionen/mail.php';
    require __DIR__ . '/aktionen/kundenverwaltung.php';
    require __DIR__ . '/aktionen/zugang.php';
    require __DIR__ . '/aktionen/anmeldekonten.php';
    require __DIR__ . '/aktionen/passkey.php';
    require __DIR__ . '/aktionen/bestand.php';
    require __DIR__ . '/aktionen/einkauf.php';
    require __DIR__ . '/aktionen/verwaltung.php';
    require __DIR__ . '/aktionen/entwurf.php';
    require __DIR__ . '/aktionen/preisverlauf.php';
    require __DIR__ . '/aktionen/auswertung.php';
    require __DIR__ . '/aktionen/kundengruppen.php';
    require __DIR__ . '/aktionen/einzelangebote.php';
    require __DIR__ . '/aktionen/schutz.php';
    require __DIR__ . '/aktionen/integritaet.php';
    require __DIR__ . '/aktionen/sicherheit.php';   // Modul Sicherheit: Lagebild, Ereignisse, Konten, Notfallmodus
    require __DIR__ . '/aktionen/module.php';
    require __DIR__ . '/aktionen/importzentrale.php';
    require __DIR__ . '/aktionen/hr.php';
    require __DIR__ . '/aktionen/crm.php';
    require __DIR__ . '/aktionen/marketing.php';
    require __DIR__ . '/aktionen/controlling.php';
    require __DIR__ . '/aktionen/leergut.php';
    require __DIR__ . '/aktionen/rewe.php';
    require __DIR__ . '/aktionen/qs.php';
    require __DIR__ . '/aktionen/versand.php';   // Modul Versand: veröffentlichen und an Kunden senden
    require __DIR__ . '/aktionen/containerimport.php';   // Modul Container-Import: EUDR
    require __DIR__ . '/aktionen/hausmeister.php';   // Modul Hausmeister: Aufgaben mit Fotos
    require __DIR__ . '/aktionen/lernen.php';   // Modul Lernen: Übungen und Lernstand
    fail('Unbekannte Aktion.', 404);
} catch (InvalidArgumentException $e) {
    store_rollback();
    fail($e->getMessage(), 422);
}
