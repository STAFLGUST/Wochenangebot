"""Startet für jede Testgruppe einen frischen PHP-Server mit Testdaten und führt die Ende-zu-Ende-Tests aus.

    python3 tests/run_e2e.py              # alle Gruppen (parallel, WA_JOBS Gruppen gleichzeitig)
    python3 tests/run_e2e.py users geo    # nur bestimmte
    WA_JOBS=1 python3 tests/run_e2e.py    # nacheinander (z. B. zur Fehlersuche)
    WA_TEIL=2/3 python3 tests/run_e2e.py  # nur Teil 2 von 3 (CI: Aufträge je Speicherart und Teil, siehe teile())

Jede gleichzeitig laufende Gruppe bekommt eigene Ports (Webserver, Hilfsserver, Test-Mailserver);
die Tests lesen sie aus WA_BASE, WA_AUX_PORT, WA_SMTP_PORT und WA_SMTP_PORT2.

Jede Gruppe läuft gegen eine eigene Kopie von app/ mit eigenem Datenordner (nie gegen echte Daten).
Exit-Code 0 nur, wenn alle Prüfungen aller Gruppen bestanden sind.
"""
import importlib.util, json, os, pathlib, queue, re, shutil, signal, socket, subprocess, sys, threading, time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
FIX = os.path.join(REPO, 'tests', 'fixtures')
WORK = os.path.join(REPO, 'tests', '.arbeit')
GUARD = "<?php http_response_code(404); exit; ?>\n"
# Bereitstellung wie beim Einspielen auf dem Server (Versionsnummern der Skripte/Stylesheets, Prüfliste der Dateiprüfung)
_spec = importlib.util.spec_from_file_location('bereitstellen', os.path.join(REPO, 'deploy', 'bereitstellen.py'))
BEREITSTELLEN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BEREITSTELLEN)
ADMIN_PW = 'Sicheres-Passwort-1'

# Gruppe → (Port, Testdaten, Administrator vorab anlegen)
SUITES = {
    'storage': (8790, 'data-seed', True),
    'wartung':    (8790, 'data-seed', True),
    'gemeinsam':  (8790, 'data-seed', True),
    'legal_pages': (8790, 'data-seed', True),
    'sys':        (8765, 'data-seed-clean', False),
    'frontend':   (8765, 'data-seed', False),
    'design':     (8765, 'data-seed', False),
    'hist':       (8780, 'data-seed', False),
    'users':      (8790, 'data-seed', True),
    'master':     (8790, 'data-seed', True),
    'stock':      (8790, 'data-seed', True),
    'stock_overview': (8790, 'data-seed', True),
    'editor_aux': (8790, 'data-seed', True),
    'admin_confirmation': (8790, 'data-seed', True),
    'admin_confirmation_ui': (8790, 'data-seed', True),
    'bestaetigung': (8790, 'data-seed', True),
    'auth_hardening': (8790, 'data-seed', True),
    'security':   (8790, 'data-seed', True),
    'geo':        (8790, 'data-seed', True),
    'geo_ip':     (8790, 'data-seed', True),
    'revert':     (8790, 'data-seed', True),
    'sidenav':    (8790, 'data-seed', True),
    'p0':         (8790, 'data-seed', True),
    'angebote':   (8790, 'data-seed', True),
    'kunden':     (8790, 'data-seed', True),
    'kunden_mail': (8790, 'data-seed', True, {
        'MAIL_SMTP_HOST': '127.0.0.1', 'MAIL_SMTP_PORT': '2526', 'MAIL_SMTP_SECURE': 'none', 'MAIL_SMTP_USER': 'portal@example.org',
        'MAIL_SMTP_PASS': 'Test-Postfach-1', 'MAIL_FROM': 'angebot@example.org', 'MAIL_FROM_NAME': 'Standard-Fleisch',
        'MAIL_REPLY_TO': 'verkauf@example.org', 'WA_URL': 'http://127.0.0.1:8790'}),
    'restposten': (8790, 'data-seed', True, {
        'MAIL_SMTP_HOST': '127.0.0.1', 'MAIL_SMTP_PORT': '2526', 'MAIL_SMTP_SECURE': 'none', 'MAIL_SMTP_USER': 'portal@example.org',
        'MAIL_SMTP_PASS': 'Test-Postfach-1', 'MAIL_FROM': 'angebot@example.org', 'MAIL_FROM_NAME': 'Standard-Fleisch',
        'MAIL_REPLY_TO': 'verkauf@example.org', 'WA_URL': 'http://127.0.0.1:8790'}),
    'bestellung': (8790, 'data-seed', True, {
        'MAIL_SMTP_HOST': '127.0.0.1', 'MAIL_SMTP_PORT': '2526', 'MAIL_SMTP_SECURE': 'none', 'MAIL_SMTP_USER': 'portal@example.org',
        'MAIL_SMTP_PASS': 'Test-Postfach-1', 'MAIL_FROM': 'angebot@example.org', 'MAIL_FROM_NAME': 'Standard-Fleisch',
        'MAIL_REPLY_TO': 'verkauf@example.org', 'WA_URL': 'http://127.0.0.1:8790'}),
}
SUITES['order_outbox_ui'] = SUITES['bestellung']
SUITES['testumgebung'] = (8790, 'data-seed', True, {'WA_TESTUMGEBUNG': '1', 'WA_URL': 'http://127.0.0.1:8790'})
SUITES['order_outbox'] = SUITES['bestellung']
SUITES['order_management'] = SUITES['bestellung']
SUITES['order_management_ui'] = SUITES['bestellung']
SUITES['bestellung_archiv'] = SUITES['bestellung']
SUITES['benachrichtigung'] = SUITES['bestellung']
SUITES['einkauf'] = SUITES['bestellung']
SUITES['sicherheit_it'] = SUITES['bestellung']
SUITES['versand'] = SUITES['kunden_mail']
SUITES['containerimport'] = (8790, 'data-seed', True)
SUITES['containerimport_schlachthof'] = SUITES['containerimport']
SUITES['containerimport_tracking'] = SUITES['containerimport']
SUITES['containerimport_dokumente'] = SUITES['containerimport']   # Dokumente je Container in der Dateiablage, GoBD (Inhaber 20.11.2026)
SUITES['containerimport_farmer'] = SUITES['containerimport']   # Farmer je Container: eigene Nummer, Nummern aus den Papieren, Gesamtprüfung (Inhaber 19.11.2026)
SUITES['containerimport_kalkulation'] = SUITES['containerimport']   # Kalkulation je Container: Fassungen, Festschreiben, Oberfläche (Inhaber 20.11.2026)
SUITES['containerimport_geodaten'] = SUITES['containerimport']   # Geodaten-Katalog GEOS-EUDR (Thünen-Institut): Ansicht, Verweise, Whisp-Zuordnung
SUITES['containerimport_hafen'] = (8790, 'data-seed', True, {   # nachgebaute Seite des Hafens auf dem Hilfsport; zwei Arbeiter: ein Abruf hängt, ein zweiter Aufruf läuft
    'WA_HAFEN_HH_URL': 'http://127.0.0.1:{AUX}/expected', 'PHP_CLI_SERVER_WORKERS': '2'})
SUITES['containerimport_whisp'] = (8790, 'data-seed', True, {   # Abfrage von Whisp (nachgebauter Dienst auf dem Hilfsport, Testschlüssel)
    'WA_WHISP_URL': 'http://127.0.0.1:{AUX}/api', 'WHISP_API_KEY': 'nur-fuer-den-test'})
SUITES['containerimport_visec'] = (8790, 'data-seed', True, {   # Abfrage von VISEC Carne, Argentinien (nachgebauter Dienst auf dem Hilfsport, Testtoken)
    'WA_VISEC_URL': 'http://127.0.0.1:{AUX}/api/Visec', 'VISEC_API_TOKEN': 'nur-fuer-den-test-visec'})
# LandMark-Daten des Abgleichs (containerimport/landmark.php) aus erfundenen Testflächen, vor dem Lauf erzeugt (karte_test)
LANDMARK_TEST = os.path.join(WORK, 'landmark-test.sqlite')
SUITES['containerimport_landmark'] = (8790, 'data-seed', True, {'WA_LANDMARK': LANDMARK_TEST})   # Abgleich der Farmer mit LandMark (Inhaber 16.12.2026)
SUITES['containerimport_traces'] = (8790, 'data-seed', True, {   # Sorgfaltserklärung an TRACES (nachgebauter SOAP-Dienst auf dem Hilfsport, Testzugang)
    'WA_TRACES_URL': 'http://127.0.0.1:{AUX}/tracesnt/', 'TRACES_API_BENUTZER': 'stafl-test', 'TRACES_API_SCHLUESSEL': 'Gut-Passwort-2026',
    'TRACES_CLIENT_ID': 'eudr-test', 'WA_TRACES_ABSTAND': '2'})
SUITES['containerimport_auswertung'] = SUITES['containerimport']   # Auswertung je Lieferant, Schlachthof, Farmer; Partie im Bestand (Inhaber 16.12.2026)
SUITES['angebotsliste'] = (8790, 'data-seed', True)
SUITES['rechte'] = SUITES['kunden_mail']
SUITES['web_app'] = (8790, 'data-seed', True)
SUITES['kundengruppen'] = (8790, 'data-seed', True)
SUITES['einzelangebote'] = SUITES['bestellung']
SUITES['vkgruppen'] = (8790, 'data-seed', True)
SUITES['angebotskategorien'] = (8790, 'data-seed', True)   # Stammdaten Angebotskategorien und Aufbau des Angebots danach
SUITES['angebote_getrennt'] = (8790, 'data-seed', True)   # Angebot: jedes Angebot für sich – Preise, Bezeichnung und Angebotsgruppen nur im gewählten Angebot (Inhaber 19.11.2026)
SUITES['unterangebote'] = SUITES['bestellung']   # Angebot: Unterangebote – Artikel eines Basisangebots, jeder Preis plus Aufschlag (Inhaber 09.12.2026); Test-Mailserver für den Bestellwunsch
SUITES['aufbau'] = (8790, 'data-seed', True)   # Angebot: Knopf „Editor“, Reihenfolge der Bereiche und Gruppen (app/module/angebot/aufbau.js)
SUITES['druck'] = (8790, 'data-seed', True)   # Angebot: Druckfassung „Angebotsansicht“, Fußzeile des Briefbogens, Knopf „Drucken“ (app/assets/angebot-druck.js)
SUITES['sonderangebote'] = SUITES['bestellung']   # Angebot: Sonderangebote für Kundengruppen mit Gültigkeit (module/angebot/sonderangebote.php); Test-Mailserver für den Bestellwunsch
SUITES['angebot_design'] = (8790, 'data-seed', True)   # Angebot: Design je Angebot – Vorlagen, Raster und Abschnitte für Druck und Kundenseite (module/angebot/design.php)
SUITES['preisaenderung'] = SUITES['kunden_mail']   # Angebot „mit Preisänderung“ zur Vorwoche (module/angebot/vorwoche.php): Seite, Druck, Drucken-Menü, Versand; Test-Mailserver
SUITES['kundenimport'] = SUITES['bestellung']
SUITES['vertreter'] = SUITES['bestellung']
SUITES['lieferanten'] = SUITES['bestellung']   # Stammdaten Lieferanten und Versandarten, Versandart am Kunden
SUITES['abteilungen'] = (8790, 'data-seed', True)   # Stammdaten Abteilungen, Auswahl in den HR-Angaben der Mitarbeiter
SUITES['sicherheit_freigaben'] = SUITES['bestellung']
SUITES['schutz'] = SUITES['bestellung']
SUITES['nutzer_anlegen'] = SUITES['bestellung']
SUITES['mhd_mail'] = SUITES['bestellung']   # MHD-Liste an den Verkauf (Test-Mailserver)
SUITES['mail_intern'] = SUITES['bestellung']   # Postfach für interne E-Mails (zweiter Test-Mailserver)
# Postausgang von innen (ADR-007, lib/postausgang.php): Testserver = Kundenseite ohne Postfach; die Mitarbeiterseite startet der Test
# selbst (zweiter Server auf dem Hilfsport) und ruft den Dienst api/postausgang.php mit deren Zugangsdaten auf
SUITES['postausgang'] = (8790, 'data-seed', True, {'WA_POSTAUSGANG': 'warteschlange', 'WA_URL': 'http://127.0.0.1:8790'})
# Datentrennung (ADR-007 Stufe 2): Testserver = Kundenseite wie im Betrieb (ohne internen Ordner, Postausgang); die Mitarbeiterseite
# startet der Test selbst. Daten vorher mit deploy/daten_trennen.py getrennt (TRENNUNG)
SUITES['datentrennung'] = (8790, 'data-seed', True, {'WA_POSTAUSGANG': 'warteschlange', 'WA_URL': 'http://127.0.0.1:8790'})
TRENNUNG = {'datentrennung': 'kundenseite'}   # Gruppe → Rolle des Testservers
SUITES['fehlerpruefung'] = SUITES['bestellung']
SUITES['sicherheit_druck'] = SUITES['bestellung']
SUITES['integritaet'] = SUITES['bestellung']   # Dateiprüfung; Test-Mailserver für die Benachrichtigung
SUITES['geraete'] = SUITES['bestellung']   # vertraute Geräte
SUITES['bestand_pdf'] = (8790, 'data-seed', True)   # Bestand: Marke, MHD-Farben, PDF
SUITES['passwortpruefung'] = (8790, 'data-seed', True, {   # Datenleck-Prüfung (nachgebauter Dienst); Postfach für die Benachrichtigung über den Kundenvorgang
    'WA_PWNED_URL': 'http://127.0.0.1:{AUX}/range/%s',
    'MAIL_SMTP_HOST': '127.0.0.1', 'MAIL_SMTP_PORT': '2526', 'MAIL_SMTP_SECURE': 'none', 'MAIL_SMTP_USER': 'portal@example.org',
    'MAIL_SMTP_PASS': 'Test-Postfach-1', 'MAIL_FROM': 'angebot@example.org', 'MAIL_FROM_NAME': 'Standard-Fleisch',
    'MAIL_REPLY_TO': 'verkauf@example.org', 'WA_URL': 'http://127.0.0.1:8790'})
SUITES['passkeys'] = (8790, 'data-seed', True)
SUITES['modul_wartung'] = (8790, 'data-seed', True)   # Wartung je Oberfläche (GR-107)
SUITES['module_status'] = (8790, 'data-seed', True)   # Modulzustand zur Laufzeit (GR-102)
SUITES['aktionsregister'] = (8790, 'data-seed', True)   # Register wirkt für jede Aktion (Schreibschutz, 404)
SUITES['protokoll'] = (8790, 'data-seed', True)   # Aufbewahrung des Aktivitätsprotokolls (6 Monate)
SUITES['herkunft'] = (8790, 'data-seed', True)   # Herkunftsprüfung im API-Einstieg (GR-109), fremde Seite auf AUX_PORT
SUITES['designs'] = (8790, 'data-seed', True)   # Designs je Nutzer (designs.css), braucht das Dashboard
SUITES['dashboard'] = (8790, 'data-seed', True)   # Mitarbeiter-Dashboard (dashboard/, liegt außerhalb von app/)
SUITES['oidc_kern'] = (8790, 'data-seed', True, {'WA_OIDC': '1', 'WA_OIDC_ISSUER': 'https://login.example/realms/mitarbeiter', 'WA_OBERFLAECHE': 'angebot.eingabe'})   # Keycloak-Host ohne Modul (GR-110, GR-109)
SUITES['oidc_dashboard'] = (8790, 'data-seed', True, {'WA_OIDC': '1', 'WA_OIDC_ISSUER': 'https://login.example/realms/mitarbeiter', 'WA_OBERFLAECHE': 'dashboard.start'})   # Dashboard-Host: nur Grundaktionen (GR-109)
SUITES['anmeldebremse'] = (8790, 'data-seed', True)   # Fehlversuchsbremse je Adresse, Abmelden mit CSRF, Bedrohungsliste ohne Nebenwirkung
SUITES['modulverwaltung'] = (8790, 'data-seed', True)   # Freigabe und Tester zur Laufzeit (Roadmap 5)
SUITES['sitzung_cookie'] = (8790, 'data-seed', True)   # __Host-Präfix des Sitzungs-Cookies über HTTPS (GR-108)
SUITES['auswertung'] =(8790, 'data-seed', True, {'WA_ORT_URL': 'http://127.0.0.1:{AUX}/dbip-city-lite-%s.csv.gz'})
SUITES['importzentrale'] = (8790, 'data-seed', True)   # Importzentrale (Verwaltung → Import, Roadmap 10b)
SUITES['hr'] = (8790, 'data-seed', True)   # HR · Urlaubsverwaltung (app/module/hr/, Oberfläche hr.intern)
SUITES['hr_uebersicht'] = (8790, 'data-seed', True)   # HR · Urlaubsübersicht aller Mitarbeiter (Recht hr.uebersicht)
SUITES['hr_geburtstag'] = (8790, 'data-seed', True)   # HR · Geburtstage: Übersicht und Geburtstagsmails (Versand im Dienst postausgang)
SUITES['rollen'] = (8790, 'data-seed', True)   # Rollen und Rechte, Modulzugang je Rolle (lib/rechte.php)
SUITES['rollen_host'] = (8790, 'data-seed', True, {'WA_OBERFLAECHE': 'bestand.intern'})   # Modulzugang je Host (wie bestand.dashboard-stafl.de)
SUITES['einheit'] = (8790, 'data-seed', True)   # einheitliches Erscheinungsbild aller Mitarbeiter-Oberflächen
SUITES['stilllegung'] = (8790, 'data-seed', True, {'WA_EIGENE_ANMELDUNG': 'aus'})   # alter Eingabebereich angebot-stafl.de/admin/ stillgelegt
# Host der Anmeldeseite in der Anwendung (wie login.dashboard-stafl.de in apache-oidc.conf): Prüfung vor Keycloak (Caddy forward_auth)
SUITES['anmeldeseite'] = (8790, 'data-seed', True, {'WA_OIDC': '1', 'WA_OIDC_ISSUER': 'https://login.example/realms/mitarbeiter', 'WA_OBERFLAECHE': 'plattform.anmeldung', 'WA_EIGENE_ANMELDUNG': 'aus'})
# Adressverzeichnis der CRM-Karte (lib/adressen.php) aus erfundenen Testadressen, vor dem Lauf erzeugt (karte_test)
ADRESSEN_TEST = os.path.join(WORK, 'adressen-test.sqlite')
SUITES['crm'] = (8790, 'data-seed', True, {'WA_ADRESSEN': ADRESSEN_TEST})   # CRM · Vertrieb (app/module/crm/, Oberfläche crm.intern)
SUITES['crm_akquise'] = (8790, 'data-seed', True)   # CRM · Akquise: Pool, ziehen, Interessen, Übernahme ins CRM, Import
SUITES['crm_akquise_angebot'] = SUITES['bestellung']   # CRM · Angebot an Interessenten und Kontakte der Akquise senden (Test-Mailserver)
SUITES['marketing'] = (8790, 'data-seed', True)   # Marketing · Redaktionsplan (app/module/marketing/, Oberfläche marketing.intern)
SUITES['controlling'] = (8790, 'data-seed', True)   # Controlling · Umsatzstatistik (app/module/controlling/, Oberfläche controlling.intern)
SUITES['controlling_umsatzdaten'] = (8790, 'data-seed', True)   # Controlling · Umsatzdaten der Warenwirtschaft: Import in Teilen, Umsatzauswertung
SUITES['leergut'] = (8790, 'data-seed', True)   # Leergut · Leergutkonten und Abstimmung (app/module/leergut/, Oberfläche leergut.intern)
SUITES['hausmeister'] = SUITES['bestellung']   # Hausmeister · Aufgaben mit Fotos (app/module/hausmeister/, Oberfläche hausmeister.intern); Test-Mailserver
SUITES['lernen'] = (8790, 'data-seed', True)   # Lernen (app/module/lernen/, Oberfläche lernen.intern auf dem Host des Dashboards): Rechte, Lernstand, Fortschritt, Oberfläche
SUITES['lernen_uebungen'] = SUITES['kunden_mail']   # Lernen: jede Übung auf der echten Anwendung, Vergleich mit der Aufzeichnung (GR-112); Uhr siehe UHR
SUITES['lernen_spielen'] = (8790, 'data-seed', True, {'PHP_CLI_SERVER_WORKERS': '3'})   # Lernen: jede Aufzeichnung auf der Lernseite, PC und Handy (GR-112); WA_BROWSER: auch Safari und Firefox
SUITES['fenster'] = SUITES['lernen_spielen']   # Fenster aller Seiten zeigen ihren Inhalt; WA_BROWSER: auch Safari und Firefox
SUITES['rewe'] = (8790, 'data-seed', True)   # REWE · Vordisposition Dry Aged (app/module/rewe/, Oberfläche rewe.intern)
SUITES['rewe_feiertag'] = SUITES['rewe']   # REWE: Bestellschluss an Feiertagen (Inhaber 29.12.2026), feste Uhr
SUITES['qs'] = (8790, 'data-seed', True)   # QM-System (app/module/qs/, Oberfläche qs.intern): Dokumentenlenkung, Handbuch, Prüfplan, Maßnahmen
SUITES['qs_ablage'] = (8790, 'data-seed', True)   # QM-System: Dokumentenablage (lib/dateiablage.php) mit Hochladen in Teilen, Download und ZIP-Export
SUITES['qs_eingang'] = (8790, 'data-seed', True)   # QM-System: Eingang (Dateien ohne Ziel) – zuordnen, löschen, Rechte, Grenzen
SUITES['qs_import'] = (8790, 'data-seed', True)   # QM-System: Ordner-Import (Plan, gebündeltes Eintragen, Bereiche) und Ordnerbaum
# Dateiablage: Dateiarten und Höchstgröße unter memory_limit 128M wie im Betrieb; zwei PHP-Prozesse, damit eine Anfrage während eines
# laufenden Downloads derselben Sitzung ankommt (Sitzungssperre)
SUITES['ablage_grenzen'] = (8790, 'data-seed', True, {'PHP_INI_SCAN_DIR': ':' + os.path.join(REPO, 'tests', 'fixtures', 'php'), 'PHP_CLI_SERVER_WORKERS': '2'})
SUITES['qs_vorlagen'] = (8790, 'data-seed', True)   # QM-System: Dokumente aus Word-/Excel-Vorlagen, Nummernstruktur, Lenkungsangaben bei der Freigabe
SUITES['qs_bericht'] = (8790, 'data-seed', True)   # QM-System: Audit-Bericht eines Zeitraums (Ansicht, Excel, Druck)
SUITES['qs_verfahren'] = (8790, 'data-seed', True)   # QM-System: Verfahrensdokumentation nach GoBD (Fassungen, Export für Prüfungen als PDF/ZIP)
SUITES['qs_organigramm'] = (8790, 'data-seed', True)   # QM-System: Organigramm im Entwurf zeichnen, Freigabe mit PDF-Fassung
SUITES['qs_kapitel15'] = (8790, 'data-seed', True)   # QM-System: Kapitel 1.5 „Mitarbeiter“ samt 1.5.x nur mit „bearbeiten“ (alle Lesewege)
SUITES['sicherheit_modul'] = SUITES['bestellung']   # Modul Sicherheit (app/module/sicherheit/, Oberfläche sicherheit.intern); Test-Mailserver
SUITES['notfall'] = SUITES['bestellung']   # Notfallmodus (lib/notfall.php): Kunden-Wartung, Aussperren, Sitzungen, Mailsperre, Firewall
SUITES['abwehr_zentral'] = (*SUITES['bestellung'][:3], {**SUITES['bestellung'][3],   # Ereignisse der zentralen Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php, nachgebautes Keycloak auf dem Hilfsport); Test-Mailserver
    'WA_KONTEN_URL': 'http://127.0.0.1:{AUX}', 'OIDC_SECRET_KONTEN': 'nur-fuer-den-test'})
SUITES['abwehr'] = (8790, 'data-seed', True)   # Abwehrzentrale: Ereignisse sammeln, daraus lernen, Abwehrstufe (lib/abwehr.php, lib/abwehr-waechter.php)
SUITES['server_ereignisse'] = (8790, 'data-seed', True)   # Meldungen des Servers im Sicherheitszentrum (lib/server-lage.php); die Serverseite prüft tests/deploy/test_server_ereignisse.sh
SUITES['virenpruefung'] = (*SUITES['bestellung'][:3], {**SUITES['bestellung'][3], 'WA_VIRENPRUEFUNG': '127.0.0.1:{AUX}', 'PHP_CLI_SERVER_WORKERS': '4'})   # Virenprüfung hochgeladener Dateien (lib/virenpruefung.php, GR-113); nachgebauter Scanner, Test-Mailserver
SUITES['sicherheit_bereitschaft'] = SUITES['bestellung']   # Leitfaden, Probealarm, Wochenbericht, ungenutzte Zugänge (lib/bereitschaft.php); Test-Mailserver
# Gruppe → zusätzliche Umgebungsvariablen für den PHP-Server (4. Eintrag, optional)

# Laufzeit je Gruppe in Sekunden (Median aus 12 CI-Aufträgen vom 22.10.2026, beide Speicherarten, 4 Gruppen parallel).
# Nur für die Startreihenfolge (lange zuerst) und die Aufteilung auf CI-Aufträge (WA_TEIL) – nicht für das Ergebnis.
# Gruppen ohne Eintrag zählen mit GEWICHT_STANDARD; Werte bei Bedarf aus den Zeilen „[gruppe] … bestanden in N s“ erneuern.
GEWICHT_STANDARD = 15
GEWICHT = {
    'sicherheit_freigaben': 118, 'security': 60, 'users': 46, 'sys': 41, 'geraete': 40, 'angebote': 38,
    'passkeys': 28, 'kunden': 28, 'revert': 26, 'hist': 25, 'master': 25, 'sidenav': 24, 'gemeinsam': 22,
    'geo': 21, 'einzelangebote': 20, 'stock': 18, 'editor_aux': 18, 'bestellung': 18, 'frontend': 18,
    'vkgruppen': 16, 'restposten': 15, 'kunden_mail': 15, 'p0': 15, 'schutz': 15, 'rechte': 14,
    'fehlerpruefung': 14, 'kundengruppen': 13, 'importzentrale': 13, 'versand': 12, 'containerimport': 10, 'containerimport_whisp': 30, 'containerimport_visec': 20, 'containerimport_schlachthof': 20, 'containerimport_tracking': 20, 'containerimport_farmer': 20, 'containerimport_hafen': 20, 'containerimport_geodaten': 15, 'containerimport_dokumente': 25, 'containerimport_kalkulation': 20, 'containerimport_landmark': 15, 'containerimport_auswertung': 10, 'containerimport_traces': 18, 'preisaenderung': 20, 'kundenimport': 12,
    'sicherheit_druck': 11, 'angebotsliste': 11, 'stock_overview': 11, 'sicherheit_it': 10, 'auswertung': 9,
    'benachrichtigung': 9, 'vertreter': 9, 'admin_confirmation': 8, 'einkauf': 8, 'wartung': 7,
    'order_management_ui': 7, 'bestellung_archiv': 8, 'nutzer_anlegen': 7, 'mhd_mail': 6, 'mail_intern': 5, 'postausgang': 9, 'datentrennung': 6, 'auth_hardening': 7, 'web_app': 7, 'dashboard': 6, 'designs': 75,
    'passwortpruefung': 6, 'bestaetigung': 6, 'geo_ip': 6, 'integritaet': 6, 'sitzung_cookie': 6, 'design': 5,
    'testumgebung': 5, 'modul_wartung': 5, 'bestand_pdf': 5, 'modulverwaltung': 4, 'order_outbox_ui': 4,
    'admin_confirmation_ui': 4, 'herkunft': 4, 'legal_pages': 2, 'order_outbox': 1, 'order_management': 1,
    'module_status': 1, 'storage': 1, 'aktionsregister': 1, 'oidc_kern': 1, 'oidc_dashboard': 1, 'anmeldebremse': 2,
    'hr': 60,   # gemessen lokal (Oktober 2026), noch ohne CI-Median
    'hr_geburtstag': 25,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'hr_uebersicht': 15,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'stilllegung': 8,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'anmeldeseite': 5,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'crm': 45,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'crm_akquise': 30,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'crm_akquise_angebot': 20,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'sicherheit_modul': 40,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'notfall': 25,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'abwehr_zentral': 25,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'virenpruefung': 15,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'abwehr': 60,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'server_ereignisse': 20,   # gemessen lokal (Dezember 2026), noch ohne CI-Median
    'sicherheit_bereitschaft': 45,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'marketing': 45,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'controlling': 25,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'controlling_umsatzdaten': 45,   # geschätzt (November 2026), noch ohne CI-Median
    'leergut': 40,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'hausmeister': 30,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'lernen': 25, 'lernen_uebungen': 120, 'lernen_spielen': 75,   # gemessen in der CI (Dezember 2026)
    'fenster': 60,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'rewe': 40, 'rewe_feiertag': 8,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'qs': 35,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'qs_ablage': 25,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'qs_eingang': 30,   # geschätzt (November 2026), noch ohne CI-Median
    'qs_import': 40,   # geschätzt (November 2026), noch ohne CI-Median
    'ablage_grenzen': 15,   # geschätzt (November 2026, lokal 10 s), noch ohne CI-Median
    'qs_vorlagen': 25,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'qs_bericht': 20,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'qs_verfahren': 30,   # geschätzt (November 2026), noch ohne CI-Median
    'qs_organigramm': 28,   # gemessen lokal (November 2026): 26–29 s mit 2 parallelen Gruppen; noch ohne CI-Median
    'qs_kapitel15': 15,   # geschätzt (November 2026), noch ohne CI-Median
    'protokoll': 6,   # geschätzt (Oktober 2026), noch ohne CI-Median
    'angebotskategorien': 12,   # geschätzt (November 2026), noch ohne CI-Median
    'angebote_getrennt': 30,   # geschätzt (November 2026), noch ohne CI-Median
    'unterangebote': 30,   # geschätzt (Dezember 2026), noch ohne CI-Median
    'aufbau': 50,   # geschätzt (November 2026, mit Artikeln lokal 57 s), noch ohne CI-Median
    'druck': 45,   # geschätzt (November 2026), noch ohne CI-Median
    'sonderangebote': 45,   # geschätzt (November 2026), noch ohne CI-Median
    'angebot_design': 60,   # geschätzt (November 2026), noch ohne CI-Median
    'lieferanten': 12,   # geschätzt (November 2026), noch ohne CI-Median
    'abteilungen': 15,   # geschätzt (November 2026), noch ohne CI-Median
    'rollen': 20, 'rollen_host': 8, 'einheit': 90,   # geschätzt (Oktober 2026), noch ohne CI-Median
}


def gewicht(name):
    return GEWICHT.get(name, GEWICHT_STANDARD)


def teil_lesen(text):
    """„k/n“ (1 ≤ k ≤ n) → (k, n); sonst ValueError. Leer → None (alle Gruppen)."""
    if not text:
        return None
    m = re.fullmatch(r'\s*(\d+)\s*/\s*(\d+)\s*', text)
    if not m or not 1 <= int(m.group(1)) <= int(m.group(2)):
        raise ValueError(f'WA_TEIL muss „k/n“ mit 1 ≤ k ≤ n sein, nicht „{text}“')
    return int(m.group(1)), int(m.group(2))


def teile(namen, n):
    """Verteilt die Gruppen auf n Teile mit möglichst gleicher Laufzeit (längste zuerst in den leichtesten Teil).
    Deterministisch und unabhängig von der Reihenfolge der Eingabe; jede Gruppe landet in genau einem Teil."""
    last = [0] * n
    ergebnis = [[] for _ in range(n)]
    for name in sorted(set(namen), key=lambda g: (-gewicht(g), g)):
        i = min(range(n), key=lambda t: (last[t], t))
        ergebnis[i].append(name)
        last[i] += gewicht(name)
    return ergebnis


def wait_port(port, up=True, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            ok = s.connect_ex(('127.0.0.1', port)) == 0
        if ok == up:
            return True
        time.sleep(0.1)
    return False


def admin_file(data):
    h = subprocess.run(['php', '-r', f'echo password_hash("{ADMIN_PW}", PASSWORD_DEFAULT);'], capture_output=True, text=True, check=True).stdout
    with open(os.path.join(data, 'admin.php'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(GUARD + json.dumps({'hash': h, 'created': '2026-10-01T00:00:00Z'}))


def sqlite_test_seed(data):
    """Windows-only fresh test fixture; production migration still runs on Linux/CI.

    No live data, locks or migration tooling are changed. Read the schema constant without
    importing the Linux deployment module (fcntl is unavailable on Windows).
    """
    import ast
    import sqlite3
    from pathlib import Path
    root = Path(data).resolve()
    if root.parent.parent != Path(WORK).resolve() or root.name != 'data':
        raise ValueError('SQLite seed must stay inside a fresh test app')
    source = Path(REPO, 'deploy', 'datenbank.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    schema = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SCHEMA' for t in n.targets))
    (root / '.sqlite').mkdir()
    with sqlite3.connect(root / '.sqlite/store.sqlite') as db:
        db.executescript(schema)
        for p in root.rglob('*.php'):
            if p.name == 'index.php':
                continue
            raw = p.read_text(encoding='utf-8')
            if not raw.startswith(GUARD):
                raise ValueError('Test fixture missing file guard')
            value = json.loads(raw[len(GUARD):])
            db.execute('INSERT INTO documents VALUES(?,?,?)', (p.relative_to(root).with_suffix('').as_posix(), json.dumps(value), int(p.stat().st_mtime)))
    (root / '.sqlite-active').write_text('1\n', encoding='utf-8')


SLOTS = queue.Queue()
PRINT = threading.Lock()


def ports(slot):
    """Webserver, Hilfsserver, Test-Mailserver 1 und 2 eines Arbeitsplatzes."""
    b = int(os.environ.get("WA_PORT_BASE", "9100")) + slot * 10   # WA_PORT_BASE: getrennte Ports für parallele Läufe
    return b, b + 1, b + 2, b + 3


def run(name):
    slot = SLOTS.get()
    try:
        return run_in(name, slot)
    except Exception as e:   # z. B. Zeitüberschreitung: als Fehlschlag melden, Lauf fortsetzen
        with PRINT: print(f'[{name}] Abbruch: {e!r}  ← FEHLGESCHLAGEN', flush=True)
        return name, 0, 1, False
    finally:
        SLOTS.put(slot)


# Noch nicht produktiv ausgelieferte Oberflächen (nicht in app/): nur in der jeweiligen Testgruppe unter dem Testserver
ZUSATZ = {'dashboard': [('dashboard', 'dashboard')], 'designs': [('dashboard', 'dashboard')], 'einheit': [('dashboard', 'dashboard')], 'rollen': [('dashboard', 'dashboard')],
          'sicherheit_modul': [('dashboard', 'dashboard')], 'lernen': [('dashboard', 'dashboard')], 'lernen_uebungen': [('dashboard', 'dashboard')], 'lernen_spielen': [('dashboard', 'dashboard')], 'fenster': [('dashboard', 'dashboard')], 'integritaet': [('dashboard', 'dashboard')]}   # integritaet: Dashboard in der Prüfliste

# Gruppen mit fester Uhr des PHP-Servers (Programm faketime): Die Übungen des Moduls Lernen nennen feste Tage; sie sollen an jedem
# Tag dasselbe zeigen, auch über Jahreswechsel, Feiertage und Urlaubssperren hinweg. Ein Dienstag ohne Feiertag und ohne Jahresplanung des Urlaubs.
# rewe_feiertag: Mittwoch vor einem Freitag, der ein Feiertag ist.
UHR = {'lernen_uebungen': '2027-04-13 08:00:00', 'rewe_feiertag': '2026-12-30 08:00:00'}

# Testzustand des Modulregisters für einzelne Gruppen: um Testfreigabe und Produktivfreigabe der Modulverwaltung zu
# prüfen, braucht die Gruppe ein Modul „in Prüfung“ ohne Freigabe und ein fertiges, nicht freigegebenes Modul. Dafür stellt sie
# in ihrer App-Kopie REWE zurück auf „in Prüfung“ (produktiv seit 30.10.2026) und Einkauf auf „fertig“. Als nur geplantes Modul
# (keine Testfreigabe möglich) dient ihr der Container-Import – produktiv seit 18.11.2026, deshalb hier zurück auf „geplant“.
# Nur die Kopie im Testordner.
REGISTER_TEST = {'modulverwaltung': [("'rewe' => [", 'in_pruefung', 'keine'), ("'einkauf' => [", 'fertig'), ("'containerimport' => [", 'geplant', 'keine')]}


# Liste der unveröffentlichten Änderungen mit „Rückgängig“ im Eingabebereich: seit 13.11.2026 ausgeschaltet (Veröffentlichen liegt im
# Modul Versand, Schalter AENDERUNGSLISTE_IM_ANGEBOT in app/assets/admin.js), aber weiter vorhanden. Diese Gruppen prüfen die
# Liste und das Zurücknehmen und schalten sie dafür in ihrer App-Kopie ein – so bleibt der Schalter benutzbar. Nur die Kopie im
# Testordner; den ausgelieferten Stand (ohne Liste) prüft die Gruppe „versand“.
LISTE_IM_ANGEBOT = {'revert', 'angebote', 'aufbau', 'sys', 'angebote_getrennt'}
LISTE_AUS, LISTE_AN = 'const AENDERUNGSLISTE_IM_ANGEBOT = false;', 'const AENDERUNGSLISTE_IM_ANGEBOT = true;'


def liste_im_angebot_einschalten(app):
    pfad = os.path.join(app, 'assets', 'admin.js')
    with open(pfad, encoding='utf-8') as f:
        text = f.read()
    assert text.count(LISTE_AUS) == 1, 'Schalter AENDERUNGSLISTE_IM_ANGEBOT nicht gefunden'
    with open(pfad, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text.replace(LISTE_AUS, LISTE_AN))


def register_anpassen(app, aenderungen):
    pfad = os.path.join(app, 'api', 'lib', 'module-liste.php')
    with open(pfad, encoding='utf-8') as f:
        zeilen = f.read().split('\n')
    for anfang, stand, *freigabe in aenderungen:
        i = next(n for n, z in enumerate(zeilen) if z.strip().startswith(anfang))
        alt = re.search(r"'entwicklung' => '(\w+)'", zeilen[i]).group(1)
        assert alt in ('geplant', stand) or freigabe, (anfang, alt)
        zeilen[i] = zeilen[i].replace(f"'entwicklung' => '{alt}'", f"'entwicklung' => '{stand}'", 1)
        if freigabe:   # Freigabe zurücknehmen (z. B. produktives Modul als „in Prüfung“ ohne Freigabe)
            zeilen[i] = re.sub(r"'freigabe' => '\w+'", f"'freigabe' => '{freigabe[0]}'", zeilen[i], count=1)
    with open(pfad, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(zeilen))


def run_in(name, slot):
    _, seed, admin, *extra = SUITES[name]
    port, aux, smtp1, smtp2 = ports(slot)
    base = f'http://127.0.0.1:{port}'
    php_env = {k: v for k, v in os.environ.items() if not k.startswith('MAIL_') and k not in ('WA_URL', 'DOMAIN')}
    php_env['WA_HAFEN_HH_URL'] = 'http://127.0.0.1:9/kein-abruf-in-tests'   # keine Gruppe ruft je den echten Hafen ab (Container-Import, hafen.php); geschlossener Port
    php_env['WA_VISEC_URL'] = 'http://127.0.0.1:9/kein-abruf-in-tests'      # ebenso nie das echte VISEC, auch mit einem Token in der Umgebung (visec.php)
    php_env['WA_TRACES_URL'] = 'http://127.0.0.1:9/kein-abruf-in-tests'     # ebenso nie das echte TRACES (traces.php); containerimport_traces setzt den Nachbau
    php_env.update(extra[0] if extra else {})
    if 'MAIL_SMTP_PORT' in php_env: php_env['MAIL_SMTP_PORT'] = str(smtp1)
    if 'WA_URL' in php_env: php_env['WA_URL'] = base
    for k in list(php_env):   # Platzhalter {AUX} (nachgebaute externe Dienste) in allen Angaben
        if isinstance(php_env[k], str) and '{AUX}' in php_env[k]: php_env[k] = php_env[k].replace('{AUX}', str(aux))
    lines = []
    say = lines.append
    app = os.path.join(WORK, f'app-{name}')
    shutil.rmtree(app, ignore_errors=True)
    shutil.copytree(os.path.join(REPO, 'app'), app)
    if name in LISTE_IM_ANGEBOT:   # vor dem Bereitstellen, damit Versionsnummer und Prüfliste zur geänderten Datei passen
        liste_im_angebot_einschalten(app)
    for quelle, ziel in ZUSATZ.get(name, ()):   # Oberflächen außerhalb der Dokumentwurzel nur für ihre Gruppe einblenden
        shutil.copytree(os.path.join(REPO, quelle), os.path.join(app, ziel))
    # wie der Server: ?v=… setzen, Prüfliste erzeugen – nach dem Einblenden, damit das Dashboard mit darin steht
    BEREITSTELLEN.verzeichnis(pathlib.Path(app))
    if name in REGISTER_TEST:
        register_anpassen(app, REGISTER_TEST[name])
    data = os.path.join(app, 'data')
    shutil.rmtree(data)
    shutil.copytree(os.path.join(FIX, seed), data)
    if admin:
        admin_file(data)
    if os.environ.get('WA_TEST_STORAGE') == 'sqlite':
        if os.name == 'nt':
            sqlite_test_seed(data)
        else:
            subprocess.run([sys.executable, os.path.join(REPO, 'deploy/datenbank.py'), 'migrate', data, '--offline'], check=True, capture_output=True)
    # Getrennte Daten (ADR-007 Stufe 2): Gruppe datentrennung immer, alle anderen mit WA_TEST_TRENNUNG=1 – mit dem echten
    # Werkzeug deploy/daten_trennen.py; der Testserver ist dann die Mitarbeiterseite (WA_DATEN_INTERN). Standard ist die höchste
    # Trennstufe; WA_TEST_TRENNSTUFE=n prüft eine frühere (z. B. 1 = Stand nach dem Einspielen, vor dem Serverschritt).
    intern = os.path.join(WORK, f'intern-{name}')
    shutil.rmtree(intern, ignore_errors=True)
    if name in TRENNUNG or os.environ.get('WA_TEST_TRENNUNG') == '1':
        stufe = ['--stufe', os.environ['WA_TEST_TRENNSTUFE']] if os.environ.get('WA_TEST_TRENNSTUFE') and name not in TRENNUNG else []
        subprocess.run([sys.executable, os.path.join(REPO, 'deploy/daten_trennen.py'), 'trennen', data, intern, '--offline'] + stufe, check=True, capture_output=True)
        php_env['WA_SPUR_INTERN'] = '1'   # Zugriffe der Kundenseite auf interne Dokumente ins Serverprotokoll (app/api/storage.php)
        if TRENNUNG.get(name) != 'kundenseite':
            php_env['WA_DATEN_INTERN'] = intern
    if not wait_port(port, up=False, timeout=5):
        with PRINT: print(f'[{name}] Port {port} ist belegt')
        return name, 0, 1, False
    sessions = os.path.join(WORK, f'sessions-{name}')
    shutil.rmtree(sessions, ignore_errors=True)
    os.makedirs(sessions)
    log = open(os.path.join(WORK, f'php-{name}.log'), 'w')
    uhr = ['env', 'TZ=Europe/Berlin', 'faketime', '-f', '@' + UHR[name]] if name in UHR else []
    if uhr and not shutil.which('faketime'):
        raise RuntimeError('Programm „faketime“ fehlt (Debian/Ubuntu: apt-get install faketime)')
    srv = subprocess.Popen(uhr + ['php', '-d', 'session.save_path=' + sessions, '-S', f'127.0.0.1:{port}'], cwd=app, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=php_env)
    try:
        wait_port(port)
        env = {**os.environ, 'TZ': 'Europe/Berlin', 'UDATA': data, 'UINTERN': intern, 'WA_WORK': WORK, 'WA_SESSION_DIR': sessions,   # Tests rechnen wie der Server in deutscher Zeit
               **({'WA_DATEN_INTERN': php_env['WA_DATEN_INTERN']} if 'WA_DATEN_INTERN' in php_env else {}),   # Server-Werkzeuge der Tests wie der Server
               'WA_HAFEN_HH_URL': php_env['WA_HAFEN_HH_URL'],   # auch Zweitserver, die ein Test selbst startet, rufen den echten Hafen nie ab
               'WA_TRACES_URL': php_env['WA_TRACES_URL'],       # ebenso nie das echte TRACES (containerimport_traces: der Nachbau)
               'WA_BASE': base, 'WA_AUX_PORT': str(aux), 'WA_SMTP_PORT': str(smtp1), 'WA_SMTP_PORT2': str(smtp2)}
        t0 = time.time()
        p = subprocess.run([sys.executable, os.path.join(REPO, 'tests', 'e2e', f'test_{name}.py')], cwd=os.path.join(REPO, 'tests', 'e2e'),
                           env=env, capture_output=True, text=True, timeout=900)
        out = p.stdout + p.stderr
        m = re.findall(r'(\d+)/(\d+) passed', out)
        ok_n, total = (int(m[-1][0]), int(m[-1][1])) if m else (0, 0)
        good = p.returncode == 0 and total > 0 and ok_n == total
        for line in out.splitlines():
            if line.startswith('FAIL') or 'Traceback' in line or 'Error' in line[:40]:
                say(f'[{name}] {line[:300]}')
        say(f'[{name}] {ok_n}/{total} bestanden in {time.time() - t0:.0f} s' + ('' if good else '  ← FEHLGESCHLAGEN'))
        with open(os.path.join(WORK, f'test-{name}.log'), 'w') as fh: fh.write(out)   # volle Ausgabe (CI-Artefakt)
        if not good:
            say(out[-2500:] if not m else '\n'.join(l for l in out.splitlines()[-30:] if not l.startswith('PASS')))
        with PRINT: print('\n'.join(lines), flush=True)
        return name, ok_n, total, good
    finally:
        if os.name == 'nt':
            srv.terminate()
        else:
            os.killpg(srv.pid, signal.SIGTERM)
        srv.wait(timeout=10)
        wait_port(port, up=False)


def karte_test():
    """Adressverzeichnis und LandMark-Daten der Tests aus tests/fixtures/karte (deploy/karte/adressen.py und landmark.py mit
    --json, ohne pyosmium und pyshp)."""
    subprocess.run([sys.executable, os.path.join(REPO, 'deploy', 'karte', 'adressen.py'), '--json',
                    os.path.join(FIX, 'karte', 'adressen.json'), ADRESSEN_TEST], check=True, capture_output=True)
    subprocess.run([sys.executable, os.path.join(REPO, 'deploy', 'karte', 'landmark.py'), '--json',
                    LANDMARK_TEST, os.path.join(FIX, 'karte', 'landmark.geojson')], check=True, capture_output=True)


def main():
    try:
        teil = teil_lesen(os.environ.get('WA_TEIL', ''))
    except ValueError as e:
        sys.exit(str(e))
    names = sys.argv[1:] or list(SUITES)
    if teil:
        names = [n for n in names if n in teile(names, teil[1])[teil[0] - 1]]
        print(f'Teil {teil[0]}/{teil[1]}: {len(names)} Gruppen ({sum(gewicht(n) for n in names)} s geschätzt): {" ".join(names)}')
    unknown = [n for n in names if n not in SUITES]
    if unknown: sys.exit('Unbekannte Testgruppe: ' + ', '.join(unknown))
    if not names: sys.exit('Keine Testgruppe ausgewählt')
    os.makedirs(WORK, exist_ok=True)
    karte_test()
    jobs = max(1, min(int(os.environ.get('WA_JOBS') or min(4, max(2, os.cpu_count() or 2))), len(names)))
    for i in range(jobs): SLOTS.put(i)
    t0 = time.time()
    # Lange Gruppen zuerst (GEWICHT), damit am Ende nicht eine einzelne Gruppe allein läuft
    order = sorted(names, key=lambda n: -gewicht(n))
    res = {}
    def worker(items):
        while True:
            try: n = items.get_nowait()
            except queue.Empty: return
            res[n] = run(n)
    items = queue.Queue()
    for n in order: items.put(n)
    threads = [threading.Thread(target=worker, args=(items,)) for _ in range(jobs)]
    for t in threads: t.start()
    for t in threads: t.join()
    flaky = []
    retry = [n for n in names if not res[n][3]]
    # Einmalige Wiederholung fehlgeschlagener Gruppen allein (ohne Parallellast). Besteht sie dann, gilt sie als
    # wackelig: der Lauf bleibt grün, die Gruppe wird aber deutlich gemeldet (GitHub-Warnung) und muss stabilisiert werden.
    if retry and os.environ.get('WA_RETRY', '1') != '0' and len(retry) <= 3:
        print(f'\nWiederhole allein: {", ".join(retry)}')
        for n in retry:
            log = os.path.join(WORK, f'test-{n}.log')
            if os.path.isfile(log): shutil.copy(log, os.path.join(WORK, f'test-{n}-fehlversuch.log'))
            r = run(n)
            if r[3]:
                flaky.append(n); res[n] = r
    res = [res[n] for n in names]
    print(f'Laufzeit {time.time() - t0:.0f} s mit {jobs} parallelen Gruppen')
    for n in flaky:
        print(f'::warning::Testgruppe {n} erst bei Wiederholung bestanden (wackelig) – bitte stabilisieren, Ausgabe in tests/.arbeit/test-{n}.log')
    passed = sum(r[1] for r in res); total = sum(r[2] for r in res)
    bad = [r[0] for r in res if not r[3]]
    print(f'\nGesamt: {passed}/{total} Prüfungen bestanden' + (f' – fehlgeschlagen: {", ".join(bad)}' if bad else ''))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
