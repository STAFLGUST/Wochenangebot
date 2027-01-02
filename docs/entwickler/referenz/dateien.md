# Referenz: Dateien

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: versionierte Dateien, regeln/module.toml, Kopfkommentare. Die CI prüft, dass diese Datei zum Code passt. -->

Jede Code-Datei beginnt mit einem Kopfkommentar; dessen erste Aussage steht hier. Ausführlicher: [../architektur.md](../../architektur.md) und die Kapitel dieser Dokumentation.

## Wurzel

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `.env.example` | plattform | – |
| `.gitattributes` | plattform | – |
| `.gitignore` | plattform | – |
| `.gitleaks.toml` | plattform | Secret-Scan (gitleaks) |
| `AGENTS.md` | plattform | Arbeitsregeln für Entwickler und KI-Agenten |
| `CLAUDE.md` | plattform | Hinweis für Claude-Sitzungen |
| `Caddyfile` | plattform | Browser-Zwischenspeicher für alle Anwendungs-Hosts (import zwischenspeichern public\|private: public nur auf den öffentlichen Seiten, sonst nur im Browser des Nutzers, nie in fremden Zwischenspeichern). |
| `LIESMICH.md` | plattform | Wochenangebot – angebot-stafl.de |
| `docker-compose.yml` | plattform | Wochenangebot – Start: docker compose up -d |

## `.github/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `pull_request_template.md` | plattform | Was ändert sich (für Anwender) |

## `.github/scripts/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `apt_vorrat.py` | plattform | Paketvorrat für die CI: heruntergeladene Debian-Pakete (.deb) zwischen Läufen aufbewahren. |
| `ci_nachweis.py` | plattform | Nachweis „schon im Pull Request vollständig geprüft“ für einen Commit auf main (ci.yml, Auftrag „nachweis“). |
| `release-pruefen.sh` | plattform | Prüfungen des Release-Laufs (.github/workflows/release.yml). |
| `testumgebung.sh` | plattform | Testumgebung der CI einrichten (ci.yml |
| `updates-zusammenfuehren.sh` | plattform | Container-Updates ohne Klick (Entscheidung des Inhabers 28.12.2026): führt den täglichen Pull Request „Sicherheitsupdates“ selbst zusammen, sobald seine CI vollständig grün ist. |

## `.github/workflows/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `ci-nachweis.yml` | plattform | Trockenlauf des Nachweises „schon im Pull Request vollständig geprüft“ (ci.yml, Auftrag „nachweis“): zeigt für einen Commit auf main, ob die CI dort die schweren Aufträge überspringen würde und warum (nicht). |
| `ci.yml` | plattform | Automatische Prüfungen für jeden Pull Request und jeden Commit auf main. |
| `release.yml` | plattform | Produktive Freigabe. Nach jedem erfolgreichen CI-Lauf auf main startet die CI diesen Lauf automatisch; er wartet dann auf die Freigabe in der GitHub-Umgebung „produktion“ (E-Mail/App |
| `sicherheitsupdates.yml` | plattform | Tägliche Updates der Container-Images (PHP/Apache, Caddy, Keycloak, PostgreSQL, Hilfsimages). |
| `zwischenspeicher.yml` | plattform | Füllt den GitHub-Zwischenspeicher für die Testaufträge der CI (ci.yml |

## `app/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `.htaccess` | plattform | – |
| `index.html` | angebot | Seite „Wochenangebot“ |
| `sw.js` | angebot | Web-App (zum Home-Bildschirm hinzugefügt) |

## `app/admin/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `.htaccess` | angebot | – |
| `bestaetigt.html` | angebot | Rücksprung nach der erneuten Anmeldung im eigenen Fenster (admin.js: bestaetigenPerFenster): meldet dem Eingabebereich „bestätigt“ und schließt sich. |
| `index.html` | angebot | Anmeldung / Ersteinrichtung |

## `app/api/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `config.php` | plattform | Einstellungen für die Wochenangebots-API. |
| `geo.php` | plattform | Länderzuordnung von IP-Adressen (für Ländersperren) Datenquelle: ip-location-db „geo-whois-asn-country“ (CC0 / Public Domain) Binärformat laender.dat.php (beginnt mit einer PHP-Sperre, damit die Datei im Browser … |
| `index.php` | plattform | API-Einstieg der STAFL-Plattform (/api/?action=…): prüft jede Anfrage (Herkunft, Host, Schreibschutz, Sperren, Wartung, Modulzugang) und bindet die Aktionen aus aktionen/*.php ein. |
| `mail.php` | plattform | E-Mail-Versand über einen SMTP-Server (z. |
| `order_outbox.php` | angebot | Versandaufträge eines Bestellwunschs: je Empfänger ein Auftrag im selben Dokument (bestellungen) wie der Vorgang. |
| `orders.php` | angebot | Shared order operations for the website and future app clients. |
| `ort.php` | verwaltung | Ungefährer Ort (Stadt) einer IP-Adresse – für die Karte der Kunden-Anmeldungen (Auswertung) Datenquelle |
| `postausgang.php` | plattform | Dienst „postausgang“ (ADR-007, Postausgang von innen): ein Durchgang – fällige Versandaufträge der Kundenseite verschicken (lib/postausgang.php) und ein Lebenszeichen schreiben. |
| `storage.php` | plattform | Shared persistence for HTTP and maintenance tools. |

## `app/api/aktionen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `angebote.php` | angebot | Aktionen: Angebote (öffentlich und Eingabebereich) Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `anmeldekonten.php` | plattform | Aktionen: Konten der zentralen Anmeldung (Keycloak) aus Verwaltung → Mitarbeiter (nur Administratoren). anmeldekonto (lesen) |
| `auswertung.php` | verwaltung | Aktionen: Auswertung (Karte der Kunden-Anmeldungen) und Aktualisieren der Ortsdaten Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `bestand.php` | bestand | Aktionen: Bestand und Stammdaten Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `containerimport.php` | containerimport | Aktionen: Modul Container-Import – Container (im Code „sendung“) mit Lieferant, Partie-, Akten- und Containernummer und Stand; Reiter EUDR – Farmer (im Code „betrieb“) mit Geolokalisierung, Risikoprofil und … |
| `containerimport_auswertung.php` | containerimport | Aktionen: Modul Container-Import – Auswertung je Lieferant, Schlachthof und Farmer und Partie eines Containers im Bestand (Auftrag des Inhabers 16.12.2026; Funktionen in app/api/module/containerimport/auswertung.php). |
| `containerimport_kalkulation.php` | containerimport | Aktionen: Modul Container-Import – Kalkulation je Container (Auftrag des Inhabers 20.11.2026; Rechenkern und Fassungen in app/api/module/containerimport/kalkulation.php). |
| `containerimport_traces.php` | containerimport | Aktionen: Modul Container-Import – Sorgfaltserklärung eines Containers an TRACES übermitteln, ihren Stand abrufen und die Verbindung testen (Auftrag des Inhabers 16.12.2026; Aufbau und Versand in … |
| `controlling.php` | controlling | Aktionen: Controlling (Oberfläche controlling.intern, Fachlogik in app/api/module/controlling/) Rechte (GR-103): controlling.zugang – Modul öffnen (Register, standardmäßig niemand); controlling.umsatz_sehen – … |
| `crm.php` | crm | Aktionen: CRM · Vertrieb (Oberfläche crm.intern, Daten und Regeln in app/api/module/crm/crm.php) Rechte (GR-103): crm.sehen – Kunden, Kundenblätter, Wiedervorlagen, Auswertung, Karte ansehen (crm_karte); … |
| `einkauf.php` | einkauf | Aktionen: Einkauf (Fehlmengen aus offenen Bestellwünschen) Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `einzelangebote.php` | angebot | Aktionen: Einzelangebote (Angebot bearbeiten → Einzelangebote). |
| `entwurf.php` | angebot | Aktionen: Entwurf, gemeinsames Bearbeiten, Veröffentlichen, Versionen Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `hausmeister.php` | hausmeister | Aktionen: Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Oberfläche hausmeister.intern, Daten und Regeln in app/api/module/hausmeister/hausmeister.php). |
| `hr.php` | hr | Aktionen: HR · Urlaubsverwaltung (Oberfläche hr.intern, Logik in app/api/module/hr/) Rechte (GR-103): hr.antrag – eigener Urlaub und Gleittage, Anträge (nur wenn in Verwaltung → Urlaub eingeschaltet; Gleittage nur … |
| `importzentrale.php` | verwaltung | Aktionen: Importzentrale (Verwaltung → Import; Ablauf und Prüfungen: module/verwaltung/importzentrale.php) GET import_arten Importarten, für die der Nutzer Recht und Modulzugang des Eigentümers hat (Anzeige ist keine … |
| `integritaet.php` | plattform | Aktion: Dateiprüfung (lib/integritaet.php) – nur Administratoren. |
| `kundengruppen.php` | verwaltung | Aktionen: Listen der Stammdaten – Kundengruppen, VK-Gruppen, Vertreter, Versandarten, Lieferanten, Abteilungen (Beschreibung: lib/kunden.php) und Angebotskategorien (module/verwaltung/angebotskategorien.php). |
| `kundenportal.php` | angebot | Aktionen: Kunden auf der Angebotsseite |
| `kundenverwaltung.php` | verwaltung | Aktionen: Kundenstammdaten (Administrator) Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `leergut.php` | leergut | Aktionen: Leergut · Leergutkonten und Abstimmung (Oberfläche leergut.intern, Daten und Regeln in app/api/module/leergut/leergut.php) Rechte (GR-103): leergut.sehen – Übersicht, Konten mit Bewegungen, Abstimmungen, … |
| `lernen.php` | lernen | Aktionen: Lernen – eigene Übungen mit Stand und Fortschritt der Mitarbeiter (Oberfläche lernen.intern, Daten und Regeln in app/api/module/lernen/lernen.php). |
| `mail.php` | plattform | Aktionen: E-Mail-Versand (Administrator) Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `marketing.php` | marketing | Aktionen: Marketing · Redaktionsplan (Oberfläche marketing.intern, Daten und Regeln in app/api/module/marketing/marketing.php) Rechte (GR-103): marketing.sehen – Übersicht, Kalender, Board, Liste, Kampagnen ansehen, … |
| `module.php` | plattform | Modulübersicht (Plattformkern) |
| `passkey.php` | plattform | Aktionen: Passkeys (WebAuthn) – eigene Passkeys verwalten, Anmeldung mit Passkey Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `preisverlauf.php` | angebot | Aktionen: Preisverlauf Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |
| `qs.php` | qs | Aktionen: QM-System (Oberfläche qs.intern, Daten und Regeln in app/api/module/qs/qs.php) Rechte (GR-103): qs.sehen – Übersicht, Dokumente mit Versionen, Handbuch, Prüfplan mit Nachweisen, Maßnahmen, CSV, … |
| `rewe.php` | rewe | Aktionen: REWE · Vordisposition Dry Aged (Oberfläche rewe.intern, Daten und Regeln in app/api/module/rewe/rewe.php, Wochenabschluss und Excel in app/api/module/rewe/export.php) Rechte (GR-103): rewe.sehen – eigene … |
| `schutz.php` | plattform | Schutzzentrale (Verwaltung → Schutz, nur Administratoren) |
| `sicherheit.php` | sicherheit | Aktionen des Moduls Sicherheit (Oberfläche sicherheit.intern, sicherheit.dashboard-stafl.de; docs/plattform/modul-sicherheit.md) |
| `versand.php` | versand | Aktionen: Modul Versand – Wochenangebot und Kundenangebote veröffentlichen und per E-Mail an Kunden senden (Oberfläche versand.intern; Funktionen in app/api/module/versand/versand.php, Daten und Regeln beim Angebot: … |
| `verwaltung.php` | plattform | Aktionen: Sicherheit, Länder-/IP-Sperre, Sitzungen (Oberfläche Modul Sicherheit), Betriebszustand, Nutzer, Protokoll Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit … |
| `zugang.php` | plattform | Aktionen: Status, Wartungsmodus, Anmeldung, Zwei-Faktor, Passwort Wird von api/index.php im globalen Gültigkeitsbereich eingebunden; jede Aktion endet mit respond()/fail(). |

## `app/api/lib/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `abruf.php` | plattform | Abrufe nach außen: gemeinsamer Standard für jeden Abruf fremder Dienste (Länderdaten geo.php, Ortsdaten ort.php, Bedrohungsliste lib/firewall.php, Datenleck-Prüfung lib/nutzer.php, Hafen Hamburg und Whisp im Modul … |
| `abwehr-waechter.php` | plattform | Wächter der Abwehrzentrale (Plattformkern): bewertet die gesammelten Ereignisse (lib/abwehr.php) höchstens einmal je Minute – aufgerufen vom Dienst „postausgang“ (läuft rund um die Uhr) und von der Statusabfrage … |
| `abwehr-zentral.php` | plattform | Zentrale Anmeldung (Keycloak) im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 11) |
| `abwehr.php` | plattform | Abwehrzentrale (Plattformkern, Oberfläche |
| `adressen.php` | plattform | Adressen → Koordinaten auf dem eigenen Server (Plattformkern, genutzt von der CRM-Karte) Schlägt Straße + Hausnummer + PLZ/Ort in einem Adressverzeichnis aus OpenStreetMap nach (ODbL; erzeugt von … |
| `aktionen-liste.php` | plattform | ERZEUGT von `python3 werkzeuge/regeln.py erzeugen` aus regeln/aktionen/*.toml – nicht von Hand ändern. |
| `angebote.php` | angebot | Angebote, Kundenpreise, Sonderpreise, Datenmodell, gemeinsames Bearbeiten |
| `anmeldekonten.php` | plattform | Konten der zentralen Anmeldung (Keycloak, Realm „mitarbeiter“) aus der Verwaltung steuern – EIN Passwort für alles. |
| `auswertung.php` | verwaltung | Auswertung: Anmeldeorte der Kunden (ungefährer Ort aus der IP-Adresse, ort.php). |
| `benachrichtigung.php` | plattform | Benachrichtigungen an Mitarbeiter (E-Mail): welche Ereignisse an wen gehen, legt der Administrator fest. |
| `bereitschaft.php` | plattform | Bereitschaft für den Ernstfall (Oberfläche |
| `bestand-mhd.php` | plattform | Modul Bestand · MHD-Liste an den Verkauf: dieselbe Liste wie die Suche „MHD“ im Bestand (kürzestes MHD bis heute + 14 Tage, früheste zuerst), als Excel-Datei (ohne PHP-Erweiterung „zip“, unkomprimiertes ZIP) und … |
| `bestand-pdf.php` | bestand | Bestand als PDF (Verwaltung → Bestand → „PDF“) |
| `bestand.php` | bestand | Bestandsliste und Stammdaten |
| `dateiablage.php` | plattform | Dateiablage der Plattform (neben der Speicherschicht): hochgeladene Dateien eines Moduls (z. |
| `datenbereiche-liste.php` | plattform | ERZEUGT von `python3 werkzeuge/regeln.py erzeugen` aus regeln/datenverantwortung.toml (Feld bereich) – nicht von Hand ändern. |
| `diagnose.php` | plattform | Sicherheit für IT-Administratoren |
| `einkauf.php` | einkauf | Einkauf: Fehlmengen aus offenen Bestellwünschen gegenüber der zuletzt übernommenen Bestandsliste. |
| `einzelangebote.php` | angebot | Einzelangebote: ein Angebot für genau einen Kunden (Angebot bearbeiten → Einzelangebote). |
| `firewall.php` | plattform | Schutzzentrale: Firewall (Angriffsmuster), Sperrliste (von Hand, automatisch, Bedrohungsliste), Fallen für Angriffswerkzeuge, Fehlerbremse und Live-Verkehr. |
| `fracht.php` | angebot | Fracht: Mindestmenge für frachtfreie Lieferung, Frachtanteil je Staffel (unter X kg → Y € pro Sendung) und der Hinweis („Vermerk“) unter dem Angebot. |
| `geraete.php` | plattform | Vertraute Geräte: Nach einer erfolgreichen Anmeldung merkt sich der Browser eine zufällige Kennung (Cookie, nur für den Server lesbar); gespeichert wird beim Zugang nur deren Prüfsumme. |
| `herkunft.php` | plattform | Herkunftsprüfung im API-Einstieg (GR-109, ADR-003 §1) |
| `integritaet.php` | plattform | Dateiprüfung (wie ein Datei-Scanner gegen Schadcode): vergleicht die Programmdateien mit der Prüfliste der freigegebenen Fassung (integritaet-liste.php, beim Einspielen aus dem freigegebenen Commit erzeugt von … |
| `kern.php` | plattform | Antworten, Eingaben, Datenprüfung |
| `kunden.php` | verwaltung | Kundenstammdaten und Kunden-Sitzung |
| `kundenmail.php` | angebot | E-Mails an Kunden, Abmelden, Bestellwunsch-Vorlagen, Einmal-Links, Versand. |
| `laden.php` | plattform | Grundlagen laden: Einstellungen, Speicherschicht und alle Funktionen der Fachbereiche – gemeinsam für den API-Einstieg (api/index.php) und den Dienst „postausgang“ (api/postausgang.php, ADR-007). |
| `module-liste.php` | plattform | ERZEUGT von `python3 werkzeuge/regeln.py erzeugen` aus regeln/module.toml und regeln/wartung.toml – nicht von Hand ändern. |
| `module.php` | plattform | Modulzustand zur Laufzeit: wer darf welche Oberfläche nutzen (GR-102)? Grundlage ist ausschließlich die erzeugte Liste lib/module-liste.php (Modulregister regeln/module.toml und Entscheidungstabelle regeln/wartung.toml). |
| `notfall.php` | plattform | Notfallmodus (Oberfläche |
| `nutzer.php` | plattform | Mitarbeiter-Zugänge und Passwortregeln |
| `oidc.php` | plattform | Mitarbeiteranmeldung über Keycloak (ADR-003, GR-110) – Roadmap 7b, vorerst nur in CI und lokaler Testumgebung. |
| `passkey.php` | plattform | Passkeys (WebAuthn) für Mitarbeiter-Zugänge – ohne Fremdbibliothek. |
| `pdf-breiten.php` | plattform | Zeichenbreiten der PDF-Standardschriften Helvetica und Helvetica-Bold (WinAnsiEncoding, Byte 0–255, Tausendstel der Schriftgröße), aus den Adobe-Metriken. |
| `pdf.php` | plattform | Schlanker PDF-Erzeuger (ohne Fremdbibliothek) |
| `postausgang.php` | plattform | Postausgang von innen (ADR-007, Zielarchitektur Kundenseite Regel 4) |
| `preisverlauf.php` | angebot | Preisverlauf (Wochenstände) |
| `protokoll.php` | plattform | Protokoll, Änderungstexte, Anmeldeversuche |
| `rechte.php` | plattform | Nutzerrechte: was eine Rolle bzw. ein einzelner Nutzer im Eingabebereich sehen und tun darf. |
| `server-lage.php` | plattform | Server im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 12) |
| `serverwerkzeug.php` | plattform | Grundlage der Notfallwerkzeuge, die der Betreiber auf dem Server aufruft (deploy/passwort-zuruecksetzen.php, ip-freigabe-aus.php, wartung-aus.php, notfall-aus.php): lädt die Funktionen der Anwendung ohne Anfrage und … |
| `sicherheit.php` | plattform | Sicherheitseinstellungen, Länder-/IP-Sperre, Zwei-Faktor, Sitzungsregister, Wartungsmodus |
| `sitzung.php` | plattform | Mitarbeiter-Sitzung, Rollen, Passwortbestätigung, CSRF |
| `startseite.php` | plattform | Startseite des Dashboards (Gestaltung „C2“) |
| `virenpruefung.php` | plattform | Virenprüfung (Plattformkern, GR-113): prüft jede hochgeladene Datei mit ClamAV, bevor die Dateiablage sie speichert (Aufruf: ablage_teil in lib/dateiablage.php – der einzige Weg, auf dem Dateien von Nutzern in die … |
| `xlsx.php` | plattform | Excel-Dateien (Office Open XML) ohne PHP-Erweiterung „zip“ – das Produktions-Image hat sie nicht. |

## `app/api/module/angebot/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `design.php` | angebot | Angebot · Design je Angebot (Inhaber 16.11.2026) |
| `druck.php` | angebot | Druck der Angebote: Fußzeile des Briefbogens unter jedem gedruckten Angebot (Wunsch des Inhabers 13.11.2026). |
| `import.php` | angebot | Importvertrag des Moduls Angebot – Schnittstelle zur Importzentrale (docs/plattform/schnittstellen/import.md). - Preisverlauf: frühere Angebotslisten (.xlsx) als Wochen im Preisverlauf. |
| `kopieren.php` | angebot | Angebot · Kundenangebot kopieren (Entscheidung des Inhabers 13.11.2026): ein Angebot als neues Kundenangebot anlegen und dabei alles außer den Kunden mitnehmen – eigene Preise mit Zusatzpreisen (variants), eigene … |
| `pdf.php` | angebot | Angebot als PDF (Modul Angebot): ein Satz für das Einzelangebot (E-Mail-Anhang, Vorschau – lib/einzelangebote.php) und das Wochen- bzw. |
| `sonderangebote.php` | angebot | STAFL-Plattform · Angebot · Sonderangebote (Auftrag des Inhabers 13.11.2026): ein Angebot für ganze Kundengruppen mit Gültigkeit – Zeitraum (von–bis, beide Tage eingeschlossen) oder Kalenderwoche (Montag bis Sonntag … |
| `unterangebot.php` | angebot | STAFL-Plattform · Angebot · Unterangebote (Auftrag des Inhabers 09.12.2026): ein Kundenangebot, das dieselben Artikel wie ein anderes Angebot (das Basisangebot) zeigt – jeder Preis um einen festen Aufschlag in €/kg … |
| `vorwoche.php` | angebot | Angebot · Preisänderung zur Vorwoche (Inhaber 20.11.2026 |
| `winab-export.php` | angebot | Export des Wochenangebots für WinAB (Auftrag des Inhabers 05.11.2026) |
| `wochen.php` | angebot | Angebot · Frühere Wochen ansehen und Wochenablage (Wünsche des Inhabers 13.11.2026): das veröffentlichte Angebot einer Kalenderwoche – Wochenangebot oder ein Kundenangebot – nur für Mitarbeiter mit Modulzugang … |

## `app/api/module/bestand/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `import.php` | bestand | Importvertrag des Moduls Bestand – Schnittstelle zur Importzentrale (docs/plattform/schnittstellen/import.md). |
| `verlauf.php` | bestand | Modul Bestand · Bestandsverlauf (Auftrag des Inhabers 02.11.2026): bei jedem Übernehmen der Bestandsliste (Bestand → Bestandsliste hochladen, Aktion stock_import, Importzentrale) wird ein Tagesstand gespeichert – je … |

## `app/api/module/containerimport/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `auswertung.php` | containerimport | Container-Import · Auswertung je Lieferant, Schlachthof und Farmer und die Partie eines Containers im Bestand (Auftrag des Inhabers 16.12.2026: sehen, von welchem Lieferanten, Schlachthof und Farmer die Ware kommt … |
| `dokumente.php` | containerimport | STAFL-Plattform · Modul Container-Import – Dokumente je Container (Auftrag des Inhabers 20.11.2026: alle Unterlagen eines Containerordners – Kaufbestätigung, Rechnungen, Zertifikate, B/L, Versicherung, Spedition, … |
| `eudr.php` | containerimport | Container-Import: Container (ein Einkauf bei einem Lieferanten, eine Partienummer) mit ihren Farmern und der Prüfung nach der EUDR (Verordnung (EU) 2023/1115, entwaldungsfreie Lieferketten) |
| `farmer.php` | containerimport | STAFL-Plattform · Modul Container-Import – Farmer-Nummern am Container (Auftrag des Inhabers 19.11.2026). |
| `geometrie.php` | containerimport | Container-Import · Geometrie der Produktionsorte (EUDR): reine Rechenfunktionen ohne Speicherzugriff. |
| `hafen.php` | containerimport | STAFL-Plattform · Modul Container-Import – Tracking, zweite Stufe: bestätigte Ankunft in Hamburg aus der öffentlichen Liste „Expected vessels“ von Hafen Hamburg (Quelle dort |
| `kalkulation.php` | containerimport | STAFL-Plattform · Modul Container-Import – Kalkulation je Container (Auftrag des Inhabers 20.11.2026) |
| `landmark.php` | containerimport | Container-Import · EUDR |
| `schlachthoefe.php` | containerimport | STAFL-Plattform · Modul Container-Import – Schlachthöfe |
| `traces.php` | containerimport | Container-Import · EUDR |
| `tracking.php` | containerimport | STAFL-Plattform · Modul Container-Import – Tracking: wo ist der Container, wann kommt er an (Auftrag des Inhabers 19.11.2026: eigener Reiter neben EUDR; Schiffsname eintragen; wissen, wann der Container z. |
| `visec.php` | containerimport | Container-Import · EUDR |
| `whisp.php` | containerimport | Container-Import · EUDR |

## `app/api/module/controlling/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `arbeitszeit.php` | controlling | Controlling · Bereich Arbeitszeit (Auftrag des Inhabers 02.11.2026) |
| `bestand.php` | controlling | Controlling · Bereich Bestandsverlauf (Auftrag des Inhabers 02.11.2026) |
| `controlling.php` | controlling | Modul Controlling · gemeinsame Grundlage aller Bereiche (Umsatzstatistik; geplant |
| `import.php` | controlling | Importvertrag des Controllings – Schnittstelle zur Importzentrale (docs/plattform/schnittstellen/import.md). |
| `kundenbild.php` | controlling | Controlling · Kundenbild – Schnittstelle für das CRM (GR-101; Leser „crm“ in regeln/datenverantwortung.toml). |
| `umsatz.php` | controlling | Controlling · Bereich Umsatzstatistik, Reiter „Monatsmeldung“ |
| `umsatzauswertung.php` | controlling | Controlling · Umsatzauswertung aus den importierten Umsatzdaten (module/controlling/umsatzdaten.php). |
| `umsatzdaten.php` | controlling | Controlling · Umsatzdaten aus der Warenwirtschaft (Kundenumsatztabelle |

## `app/api/module/crm/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `akquise.php` | crm | CRM · Akquise (Inhaber 03.12.2026) |
| `cockpit.php` | crm | CRM · Mein Cockpit, Master-Cockpit und die Zahlen im Kunden-Pop-up – Reiter „Kennzahlen“ und Karte „Zuletzt gekauft“ der Übersicht (Auftrag des Inhabers 01.11.2026, Aufteilung 02.12.2026). |
| `crm.php` | crm | CRM · Vertrieb: Daten und Regeln des Moduls „crm“ (Oberfläche crm.intern, Aktionen in app/api/aktionen/crm.php) Kundenstammdaten (Nummer, Firma, Anschrift, Telefon, E-Mail, Vertreter, Gruppe, aktiv) gehören der … |
| `einzelangebot.php` | crm | CRM · Einzelangebot beim Kunden (Auftrag des Inhabers 01.11.2026): im Kunden-Pop-up Einzelangebote des Kunden ansehen, anlegen, bearbeiten, im Portal freigeben, als PDF ansehen und per E-Mail senden – wie in der … |

## `app/api/module/hausmeister/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `hausmeister.php` | hausmeister | STAFL-Plattform · Modul Hausmeister (Auftrag des Inhabers 28.12.2026) |

## `app/api/module/hr/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `export.php` | hr | Modul HR · Excel-Export für den Steuerberater: ein Blatt je Monat in Aufbau und Gestaltung der bisherigen Planungsdatei „Urlaub 2026“ (Legende, Monatstitel, Wochentage, Tageszahlen, Abteilungen senkrecht, Kürzel … |
| `geburtstag.php` | hr | Modul HR · Geburtstage (Inhaber 10.12.2026) |
| `import.php` | hr | Modul HR · Importe für die Importzentrale (Verwaltung → Import, docs/plattform/schnittstellen/import.md) |
| `mail.php` | hr | Modul HR · E-Mails der Urlaubsverwaltung (Inhaber 03.11.2026). |
| `planung.php` | hr | Modul HR · Jahresplanung des Urlaubs (Inhaber 03.11.2026, Vorplanung und Einzeltage 10.11.2026, Ziel in Tagen 11.11.2026). |
| `urlaub.php` | hr | Modul HR · Urlaubsverwaltung – Fachlogik (Daten, Feiertage, Urlaubskonto, Anträge, Korrekturmeldungen, Monatsplan). |
| `zeiterfassung.php` | hr | Modul HR · Import „Abwesenheiten aus der Zeiterfassung“ (Abwesenheitsbericht, .xlsx) – Importvorlage für die Urlaubstage (Entscheidung des Inhabers, 23.10.2026). |

## `app/api/module/leergut/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `leergut.php` | leergut | Leergut · Leergutkonten und Abstimmung |

## `app/api/module/lernen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `lernen.php` | lernen | STAFL-Plattform · Modul Lernen (Auftrag des Inhabers 29.12.2026): geführte Übungen an den echten Seiten der Anwendungen mit erfundenen Daten (Oberfläche lernen.intern auf dem Host des Dashboards, Aktionen in … |

## `app/api/module/marketing/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `marketing.php` | marketing | Marketing · Redaktionsplan |

## `app/api/module/qs/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `ablage.php` | qs | QM-System · Dokumentenablage |
| `bericht.php` | qs | QM-System · Audit-Bericht (Aktionen qs_bericht, qs_bericht_excel) |
| `organigramm.php` | qs | QM-System · Organigramm als gelenktes Dokument (Entscheidung des Inhabers 16.11.2026 „Im QM-System zeichnen“; nur bei Bedarf geladen von app/api/aktionen/qs.php). |
| `qs.php` | qs | Qualitätssicherung · QM-System (IFS Wholesale) |
| `verfahren-export.php` | qs | QM-System · Verfahrensdokumentation |
| `verfahren.php` | qs | QM-System · Verfahrensdokumentation nach GoBD (Reiter „Verfahrensdoku“ der Oberfläche qs.intern, Aktionen qs_verfahren* in app/api/aktionen/qs.php; wird nur von diesen Aktionen geladen). |
| `vorlagen.php` | qs | Qualitätssicherung · Vorlagen und Lenkungsangaben in Word- und Excel-Dateien (Bauabschnitt 3, nur bei Bedarf geladen von app/api/aktionen/qs.php). |

## `app/api/module/rewe/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `export.php` | rewe | REWE · Wochenabschluss und Excel für die Warenwirtschaft (Aktionen rewe_abschluss, rewe_export, rewe_erfasst). rw_abschluss: alle Bestellungen einer KW über alle Listen – Zeilen je Markt und Artikel, Summen je … |
| `rewe.php` | rewe | REWE · Vordisposition Dry Aged |

## `app/api/module/versand/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `versand.php` | versand | Modul Versand: Wochenangebot und Kundenangebote veröffentlichen und per E-Mail an Kunden senden (Oberfläche versand.intern, Seite app/module/versand/, Aktionen app/api/aktionen/versand.php; Auftrag des Inhabers … |

## `app/api/module/verwaltung/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `angebotskategorien.php` | verwaltung | Angebotskategorien (Stammdaten der Verwaltung, Wunsch des Inhabers vom 05.11.2026). |
| `import.php` | verwaltung | Importvertrag der Verwaltung – Schnittstelle zur Importzentrale (docs/plattform/schnittstellen/import.md). |
| `importzentrale.php` | verwaltung | Importzentrale (Verwaltung → Import, Roadmap 10b) – ein Ablauf für alle Importe |

## `app/assets/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `admin-artikelwahl.js` | angebot | Eingabebereich – Fenster „Artikel hinzufügen“ (gemeinsam für „Angebot bearbeiten“ und Einzelangebote) Links die VK-Gruppen (mit Anzahl), rechts die Artikel der gewählten Gruppe als Tabelle mit Häkchen, eingelagertem … |
| `admin-auswertung.js` | verwaltung | Wochenangebot – Eingabebereich, Auswertung Karte der Kunden-Anmeldungen: ungefährer Ort (aus der IP-Adresse) je Anmeldung, Liste, Filter nach Zeitraum und Kunde. |
| `admin-einzel.js` | angebot | Wochenangebot – Eingabebereich, Einzelangebote (Angebot je Kunde) Kunde über eine Suche wählen (Firma, Kundennummer, Ort, Ansprechpartner …). |
| `admin-import.css` | verwaltung | Eingabebereich – Importzentrale (Verwaltung → Import, admin-import.js) Nutzt die Farben und Bausteine von app.css/admin.css; hier nur die eigenen Teile. |
| `admin-import.js` | verwaltung | Wochenangebot – Eingabebereich, Importzentrale (Verwaltung → Import, Roadmap 10b) Ein Ablauf für alle Importe |
| `admin-rollen-vorschau.js` | plattform | Wochenangebot – Verwaltung → Rollen und Rechte |
| `admin-rollen.js` | plattform | Wochenangebot – Eingabebereich, Verwaltung → Rollen und Rechte (nur Administratoren) Eigene Rollen anlegen, umbenennen, kopieren und löschen; je Rolle und Modul eine Stufe (Kein Zugang · Ansehen · Bearbeiten · Voll), … |
| `admin-verwaltung.js` | verwaltung | Wochenangebot – Eingabebereich, Verwaltung Mitarbeiter, Bestellungen, Kunden, E-Mail, Protokoll. |
| `admin-werbung.js` | angebot | Eingabebereich – Fenster „Werbung schalten“ (Angebot bearbeiten, Knopf „Werbung“ in der Werkzeugleiste) Bis zu zwei Werbungen je Angebot (Reiter „Werbung 1“/„Werbung 2“, „Weitere Werbung“ legt die zweite an): je … |
| `admin.css` | plattform | Eingabebereich – ergänzt app.css |
| `admin.js` | angebot | Wochenangebot – Eingabebereich Bearbeitet einen Entwurf auf dem Server (automatisch gespeichert). |
| `angebot-druck.css` | angebot | Angebot · Druckfassung „Angebotsansicht“ (A4 quer, mit Design auch hoch) der Angebotsseite – gesetzt von assets/angebot-druck.js. |
| `angebot-druck.js` | angebot | Angebot · Satz der Druckfassung „Angebotsansicht“ (A4) für die Angebotsseite (frontend.js, Wunsch des Inhabers 13.11.2026). |
| `angebot-vorwoche.js` | angebot | Angebot · Preisänderung zur Vorwoche auf der Angebotsseite (frontend.js, Inhaber 20.11.2026): nur mit ?vergleich=vorwoche, =pfeil bzw. =aenderungen. |
| `app.css` | angebot | Designsystem „Klar“: neutrale Flächen, ein Akzent (Bordeaux), Geist / Geist Mono (lokal eingebunden, SIL Open Font License, assets/fonts/LICENSE-Geist.txt – keine Verbindung zu fremden Servern) |
| `bestaetigt.js` | angebot | Rücksprungseite der Bestätigung im eigenen Fenster (admin/bestaetigt.html): meldet dem Eingabebereich, dass die erneute Anmeldung bei der STAFL-Anmeldung abgeschlossen ist, und schließt das Fenster. |
| `designs.css` | plattform | STAFL-Plattform · Designs je Nutzer (Stufe 2 des Rahmens „C2“, Inhaber 07.12.2026) Jeder Mitarbeiter wählt sein Design am eigenen Konto (Fenster „Design wählen“ in der Seitenleiste, rahmen.js; gespeichert mit … |
| `detailkarte.js` | plattform | STAFL-Plattform – Detailkarte (Straßen, Gebäude, Ortsnamen) vom eigenen Server Gemeinsame Kartenkomponente für die CRM-Karte und die Auswertung der Verwaltung. |
| `format.js` | plattform | Zahlen, Beträge, Mengen, Prozente und Datum – EIN Format für alle Seiten der Plattform (Auftrag des Inhabers 02.11.2026 |
| `frontend.js` | angebot | Wochenangebot – öffentliches Frontend |
| `legal.css` | angebot | Gestaltung der Rechtsseiten (Kontakt, Impressum, Datenschutz): eigenes kleines Stylesheet ohne app.css. |
| `offer-core.js` | angebot | Wochenangebot – gemeinsamer Kern für Frontend und Eingabebereich - Excel-Leser (ohne externe Bibliothek; auch Dateien, die jedes Element mit Kürzel schreiben) - Parser der Angebotsliste → editierbares Datenmodell - … |
| `rahmen.css` | plattform | STAFL-Plattform · Gemeinsamer Rahmen (Gestaltung „C2“, Entwurf vom Inhaber freigegeben 06.11.2026) Feste Seitenleiste mit allen Anwendungen (rahmen.js zeichnet sie aus dem Modulregister), ruhige Flächen mit feinen … |
| `rahmen.js` | plattform | STAFL-Plattform · Gemeinsamer Rahmen |
| `stock-core.js` | bestand | Bestand – Einlesen der WinAB-Bestandsliste („Partieliste … verfügbar“) Liest die CSV-Ausgabe (Semikolon, Windows-1252 oder UTF-8; Spalten „Art. |
| `suche.js` | plattform | Textsuche – EINE Regel für alle Suchfelder der Plattform (Prüfung der Suchfunktionen, Auftrag des Inhabers 10.11.2026). |
| `theme.js` | plattform | Erscheinungsbild vor dem ersten Zeichnen anwenden (Design, Hell/Dunkel, einfache Darstellung – ohne Inline-Skript, wegen Content-Security-Policy) und gemeinsames Verhalten aller Seiten |
| `webapp.js` | angebot | Web-App: Offline-Speicher (sw.js) anmelden und Hinweis „Als App auf den Home-Bildschirm“. |

## `app/assets/karte/schrift/Noto Sans Italic/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `0-255.pbf` | plattform | – |
| `1024-1279.pbf` | plattform | – |
| `256-511.pbf` | plattform | – |
| `512-767.pbf` | plattform | – |
| `768-1023.pbf` | plattform | – |
| `7680-7935.pbf` | plattform | – |
| `8192-8447.pbf` | plattform | – |
| `8448-8703.pbf` | plattform | – |

## `app/assets/karte/schrift/Noto Sans Medium/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `0-255.pbf` | plattform | – |
| `1024-1279.pbf` | plattform | – |
| `256-511.pbf` | plattform | – |
| `512-767.pbf` | plattform | – |
| `768-1023.pbf` | plattform | – |
| `7680-7935.pbf` | plattform | – |
| `8192-8447.pbf` | plattform | – |
| `8448-8703.pbf` | plattform | – |

## `app/assets/karte/schrift/Noto Sans Regular/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `0-255.pbf` | plattform | – |
| `1024-1279.pbf` | plattform | – |
| `256-511.pbf` | plattform | – |
| `512-767.pbf` | plattform | – |
| `768-1023.pbf` | plattform | – |
| `7680-7935.pbf` | plattform | – |
| `8192-8447.pbf` | plattform | – |
| `8448-8703.pbf` | plattform | – |

## `app/assets/karte/sprite/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `LICENSE-tangrams.md` | plattform | – |

## `app/data/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `.storage.lock` | plattform | – |
| `index.php` | plattform | Schutz des Datenordners: direkter Aufruf liefert 404 (Daten nur über api/storage.php). |

## `app/datenschutz/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | angebot | Seite „Datenschutz · Standard-Fleisch“ |

## `app/impressum/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | angebot | Seite „Impressum · Standard-Fleisch“ |

## `app/kontakt/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | angebot | Seite „Kontakt · Standard-Fleisch“ |

## `app/module/angebot/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `aufbau.css` | angebot | STAFL-Plattform · Angebot · Knopf „Editor“ in der Werkzeugleiste von „Angebot bearbeiten“ und Fenster „Aufbau des Angebots“ (app/module/angebot/aufbau.js): hellblau im Blauton des Kennzeichens „eigene“ (--c-frozen … |
| `aufbau.js` | angebot | STAFL-Plattform · Angebot · Fenster „Aufbau des Angebots“ (Knopf „Editor“ in der Werkzeugleiste von „Angebot bearbeiten“, Wunsch des Inhabers 11.11.2026, Artikel 12.11.2026). |
| `design.css` | angebot | STAFL-Plattform · Angebot · Knopf „Design“ und Fenster „Design“ (app/module/angebot/design.js): links Wahl bzw. |
| `design.js` | angebot | STAFL-Plattform · Angebot · Fenster „Design“ (Inhaber 16.11.2026) |
| `druck.css` | angebot | STAFL-Plattform · Angebot · Knopf „Drucken“ in der Kopfleiste von „Angebot bearbeiten“, unsichtbarer Rahmen für die Druckfassung und Fenster „Fußzeile im Druck“ (app/module/angebot/druck.js). |
| `druck.js` | angebot | STAFL-Plattform · Angebot · Drucken aus „Angebot bearbeiten“ und Einstellung „Fußzeile im Druck“ (Wunsch des Inhabers 13.11.2026). |
| `fruehere-wochen.css` | angebot | STAFL-Plattform · Angebot · Fenster „Frühere Wochen“ (app/module/angebot/fruehere-wochen.js) |
| `fruehere-wochen.js` | angebot | STAFL-Plattform · Angebot · Fenster „Frühere Wochen“ (Wunsch des Inhabers 13.11.2026): frühere Wochenangebote ansehen und die KW wechseln wie in der REWE-Liste – Pfeile ‹ ›, Titel „<Angebot> · KW 43/2026“, „Diese … |
| `kopieren.css` | angebot | STAFL-Plattform · Angebot · Fenster „Angebot kopieren“ (app/module/angebot/kopieren.js) |
| `kopieren.js` | angebot | STAFL-Plattform · Angebot · Fenster „Angebot kopieren“ (Entscheidung des Inhabers 13.11.2026). |
| `preisimport.css` | angebot | STAFL-Plattform · Angebot · Vorschau „Artikelpreise (CSV)“ in der Importzentrale (preisimport.js). |
| `preisimport.js` | angebot | STAFL-Plattform · Angebot · Darstellung der Vorschau „Artikelpreise (CSV)“ in der Importzentrale (Verwaltung → Import). |
| `preisverlauf.js` | angebot | STAFL-Plattform · Angebot · Ansicht „Preisverlauf“ im Eingabebereich Liste aller Artikel mit Verlauf über die gespeicherten Wochen, Fenster „Verlauf“ (Diagramm und Wochenwerte), Fenster „Daten“ (Wochen ansehen und … |
| `sonderangebote.css` | angebot | STAFL-Plattform · Angebot · Sonderangebote (app/module/angebot/sonderangebote.js) |
| `sonderangebote.js` | angebot | STAFL-Plattform · Angebot · Reiter „Sonderangebote“ im Eingabebereich (unter „Einzelangebote“, Auftrag des Inhabers 13.11.2026). |
| `winab-export.js` | angebot | STAFL-Plattform · Angebot · „Export für WinAB“ im Bereich Import (Auftrag des Inhabers 05.11.2026; seit 19.11.2026 dort statt in der Werkzeugleiste des Wochenangebots, Datei immer „ImportPreise.csv“). |

## `app/module/bestand/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `bestandsliste.css` | bestand | Bestand – Stile der Bestandsliste im Eingabebereich, die das Modul Bestand selbst pflegt (eingebunden in app/admin/index.html). |
| `bestandsliste.js` | bestand | STAFL-Plattform · Bestand · Ansicht „Bestand“ im Eingabebereich (Bestandsliste) Liste mit Suche, Sortierung und Spaltenfiltern, Fenster „Filter“ und „VK-Gruppen“, Artikelkarte mit Partien und erwarteten Zugängen … |
| `druck.js` | bestand | STAFL-Plattform · Bestand · Druckfassung der Bestandsliste (Knopf „Drucken“, DIN A4 quer; Inhaber 26.11.2026). |

## `app/module/containerimport/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `auswertung.js` | containerimport | STAFL-Plattform · Modul Container-Import – Ansicht „Auswertung“ und Bereich „Im Bestand“ im Fenster „Container“ (Auftrag des Inhabers 16.12.2026: je Lieferant, Schlachthof und Farmer sehen, woher die Ware kommt und … |
| `containerimport.css` | containerimport | STAFL-Plattform · Modul Container-Import (Reiter EUDR) – Gestaltung „C2“ Rahmen, Seitenleiste und alle Farben kommen aus ../../assets/rahmen.css (--r-*), Schrift und die Grundform der Fenster (dialog.modal, … |
| `containerimport.js` | containerimport | STAFL-Plattform · Modul Container-Import – Container (ein Einkauf bei einem Lieferanten, eine Partienummer) mit ihren Farmern; Reiter EUDR |
| `dokumente.css` | containerimport | STAFL-Plattform · Modul Container-Import – Bereich „Dokumente“ im Fenster eines Containers (dokumente.js) |
| `dokumente.js` | containerimport | STAFL-Plattform · Modul Container-Import – Bereich „Dokumente“ im Fenster eines Containers (Auftrag des Inhabers 20.11.2026): alle Unterlagen des Containerordners ablegen – PDF, Word, Excel (auch .xls), E-Mail (.eml, … |
| `eudr-alle.js` | containerimport | STAFL-Plattform · Modul Container-Import – Kasten „Alle Farmer auf einmal“ im Reiter „Prüfung“ eines Containers (Auftrag des Inhabers 16.12.2026: weniger Klicks in der Prüfung, Daten aktuell halten). |
| `eudr-auswertung.js` | containerimport | STAFL-Plattform · Container-Import · EUDR – Bildauswertung einer Fläche |
| `eudr-bericht.js` | containerimport | STAFL-Plattform · Container-Import · EUDR – Entwaldungsberichte der Lieferanten lesen (reine Funktionen, kein DOM). |
| `eudr-geodaten.js` | containerimport | STAFL-Plattform · Container-Import · EUDR – Geodaten-Katalog: die offene Metadatenbank GEOS-EUDR des Thünen-Instituts (MIT-Lizenz, https://github.com/GEOS-EUDR-RepoHub/Metadatabase-Geodata-EUDR) beschreibt … |
| `eudr-karte.js` | containerimport | STAFL-Plattform · Container-Import · EUDR – Karte der Herkunftsbetriebe. |
| `eudr-whisp.js` | containerimport | Container-Import · EUDR |
| `index.html` | containerimport | Reiter des Moduls: EUDR, Tracking und Kalkulation; weitere (Verzollung, Dokumente) folgen |
| `kalkulation.css` | containerimport | STAFL-Plattform · Modul Container-Import – Reiter „Kalkulation“ (kalkulation.js) |
| `kalkulation.js` | containerimport | STAFL-Plattform · Modul Container-Import – Reiter „Kalkulation“ (Auftrag des Inhabers 20.11.2026) |
| `schlachthoefe.js` | containerimport | STAFL-Plattform · Modul Container-Import – Schlachthöfe |
| `traces.js` | containerimport | STAFL-Plattform · Modul Container-Import – Sorgfaltserklärung an TRACES übermitteln (Auftrag des Inhabers 16.12.2026: nicht mehr von Hand in TRACES abtippen). |
| `tracking.js` | containerimport | STAFL-Plattform · Modul Container-Import – Reiter „Tracking“: wo ist der Container, wann kommt er an (Auftrag des Inhabers 19.11.2026). |
| `visec.js` | containerimport | STAFL-Plattform · Modul Container-Import – Bereich „Tiere laut VISEC“ im Fenster eines Containers aus Argentinien (Auftrag des Inhabers 24.11.2026: bei Lieferungen aus Argentinien die Daten von carne.visec.com.ar … |

## `app/module/controlling/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `arbeitszeit-import.js` | controlling | STAFL-Plattform · Controlling · Leser der Importart „zeitbericht“ (Verwaltung → Import, window.WA.importLeser). |
| `arbeitszeit.js` | controlling | STAFL-Plattform · Controlling · Bereich Arbeitszeit (Auftrag des Inhabers 02.11.2026) |
| `bestand.js` | controlling | STAFL-Plattform · Controlling · Bereich Bestandsverlauf (Designvorschlag 02.11.2026) |
| `controlling.css` | controlling | STAFL-Plattform · Controlling – Gestaltung „Liquid Glass“ wie Dashboard, HR, CRM und Marketing: warmer Grund mit drei weichen Farbflächen, Glasflächen, kein Rot im Hintergrund. |
| `controlling.js` | controlling | STAFL-Plattform · Controlling – Grundgerüst der Seite |
| `index.html` | controlling | Bereiche des Controllings: je Bereich ein Reiter und ein Inhalt (Skript des Bereichs, z. |
| `umsatz-auswertung.js` | controlling | STAFL-Plattform · Controlling · Umsatzstatistik, Reiter „Auswertung“ |
| `umsatz-details.js` | controlling | STAFL-Plattform · Controlling · Umsatzstatistik |
| `umsatz-import.js` | controlling | STAFL-Plattform · Controlling · Leser der Importart „umsatzdaten“ (Verwaltung → Import, window.WA.importLeser). |
| `umsatz.js` | controlling | STAFL-Plattform · Controlling · Bereich Umsatzstatistik, Reiter „Monatsmeldung“ |

## `app/module/crm/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `akquise.js` | crm | STAFL-Plattform · CRM · Akquise (Inhaber 03.12.2026) Reiter „Akquise“: mögliche Kunden gewinnen – aus dem Pool ziehen, bearbeiten, ins CRM übernehmen. |
| `cockpit.js` | crm | STAFL-Plattform · CRM · Cockpit (Auftrag des Inhabers 01.11.2026) |
| `crm.css` | crm | STAFL-Plattform · CRM · Vertrieb – Gestaltung wie Dashboard und HR („Liquid Glass“): heller Grund mit weichen Farbflächen, Glasflächen für Kopf, Karten und Tabellen. |
| `crm.js` | crm | STAFL-Plattform · CRM · Vertrieb Cockpit, Kunden, Wiedervorlagen (Anruf-Rhythmus), Karte und Auswertung – nach der Vertriebs-CRM-Musterdatei. |
| `einzelangebot.js` | crm | STAFL-Plattform · CRM · Einzelangebot beim Kunden (Kunden-Pop-up, Reiter „Angebote“; Auftrag des Inhabers 01.11.2026) Wie in der Angebotsübersicht des Eingabebereichs |
| `index.html` | crm | Reiter „Wiedervorlagen“ vorerst ausgeblendet (Inhaber 04.12.2026): fällige Wiedervorlagen stehen im Cockpit unter „Heute dran“ |
| `interessen.js` | crm | STAFL-Plattform · CRM · „Interessiert sich für“ (Inhaber 03.12.2026) Was einem Kunden, Interessenten oder Kontakt der Akquise wichtig ist – ohne Artikel: ein Interesse besteht aus Bausteinen (z. |
| `senden.js` | crm | STAFL-Plattform · CRM · Angebot senden (Kunden-Pop-up, Inhaber 02.12.2026) Karte „Angebote“ der Übersicht (Angebotslink des Kunden und gültige Einzelangebote, je „Senden“) und das Fenster „Angebot per E-Mail senden“ … |

## `app/module/hausmeister/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `fotos.js` | hausmeister | STAFL-Plattform · Modul Hausmeister – Fotos auswählen, verkleinern und hochladen (Baustein für die Fenster „Aufgabe einstellen“ und „Vermerk“, genutzt von hausmeister.js). |
| `hausmeister.css` | hausmeister | STAFL-Plattform · Modul Hausmeister – Gestaltung „C2“ (Designvorschlag vom Inhaber freigegeben 28.12.2026, Variante A „Liste“) Rahmen, Seitenleiste und alle Farben kommen aus ../../assets/rahmen.css (--r-*), Knöpfe … |
| `hausmeister.js` | hausmeister | STAFL-Plattform · Modul Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Auftrag des Inhabers 28.12.2026, Designvorschlag Variante A). |
| `index.html` | hausmeister | am Handy fest am unteren Rand (hausmeister.css) |

## `app/module/hr/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `hr.css` | hr | STAFL-Plattform · HR · Urlaub – Gestaltung wie das Dashboard („Liquid Glass“): heller Grund mit weichen Farbflächen, Glasflächen für Kopf und Karten. |
| `hr.js` | hr | STAFL-Plattform · HR · Urlaub Gleittage-Konto (02.11.2026) |
| `index.html` | hr | Mein Urlaub |
| `verwaltung-hr.css` | hr | STAFL-Plattform · HR im Eingabebereich der Verwaltung (Mitarbeiter-Dialog, Urlaubseinstellungen, Altbestand). |
| `verwaltung-hr.js` | hr | STAFL-Plattform · HR im Eingabebereich der Verwaltung - Verwaltung → Mitarbeiter |

## `app/module/leergut/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | leergut | Übersicht |
| `leergut.css` | leergut | STAFL-Plattform · Leergut – Gestaltung „Liquid Glass“ wie Dashboard, Controlling, HR, CRM und Marketing: warmer Grund mit drei weichen Farbflächen, Glasflächen, kein Rot im Hintergrund. |
| `leergut.js` | leergut | STAFL-Plattform · Leergut – Oberfläche der Leergutkonten |

## `app/module/lernen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `fenster.html` | lernen | Fenster einer Übung (fenster.js): lädt die echte Seite des Moduls und setzt uebung.js davor |
| `fenster.js` | lernen | STAFL-Plattform · Modul Lernen – Fenster einer Übung: lädt die Aufzeichnung (#<Übung>) und die echte Seite des Moduls und schreibt sie an ihre eigene Adresse in dieses Fenster, mit uebung.js als erstem Skript. |
| `index.html` | lernen | Ablauf einer Übung: links die Schritte, rechts die echte Anwendung (fenster.html); schmal liegt die Anleitung als Karte darüber |
| `lernen.css` | lernen | STAFL-Plattform · Modul Lernen – Übersicht, Ablauf einer Übung, Fortschritt der Mitarbeiter (Auftrag des Inhabers 29.12.2026) Rahmen, Seitenleiste und alle Farben kommen aus ../../assets/rahmen.css (--r-*), Knöpfe … |
| `lernen.js` | lernen | STAFL-Plattform · Modul Lernen – Übersicht der Übungen, Ablauf einer Übung und Fortschritt der Mitarbeiter (Auftrag des Inhabers 29.12.2026). |
| `uebung.js` | lernen | STAFL-Plattform · Modul Lernen – Übungsschicht: läuft im Fenster einer Übung vor den Skripten der echten Modulseite (fenster.js). |

## `app/module/marketing/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | marketing | Seite „STAFL-Plattform · Marketing · Redaktionsplan“ |
| `marketing.css` | marketing | STAFL-Plattform · Marketing · Redaktionsplan – Gestaltung wie Dashboard, HR und CRM („Liquid Glass“): heller Grund mit weichen Farbflächen, Glasflächen für Kopf, Karten, Kalender und Board. |
| `marketing.js` | marketing | STAFL-Plattform · Marketing · Redaktionsplan Social-Media-Inhalte planen, produzieren, freigeben und veröffentlichen |

## `app/module/qs/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `archiv.js` | qs | STAFL-Plattform · QM-System |
| `index.html` | qs | Übersicht |
| `ordnerimport.js` | qs | STAFL-Plattform · QM-System |
| `organigramm.css` | qs | STAFL-Plattform · QM-System – Organigramm (organigramm.js) |
| `organigramm.js` | qs | STAFL-Plattform · QM-System – Organigramm in einem gelenkten Dokument |
| `qs.css` | qs | STAFL-Plattform · QM-System – Gestaltung „Liquid Glass“ wie Dashboard, Leergut, Controlling, HR, CRM und Marketing: warmer Grund mit drei weichen Farbflächen, Glasflächen, kein Rot im Hintergrund. |
| `qs.js` | qs | STAFL-Plattform · Qualitätssicherung (QM-System) – Oberfläche nach dem Designvorschlag vom 30.10.2026. |
| `verfahren.js` | qs | STAFL-Plattform · Qualitätssicherung – Reiter „Verfahrensdoku“ |

## `app/module/rewe/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | rewe | Meine Woche |
| `rewe.css` | rewe | STAFL-Plattform · REWE – Gestaltung des Moduls. |
| `rewe.js` | rewe | STAFL-Plattform · REWE – Oberfläche der Vordisposition Dry Aged |

## `app/module/sicherheit/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `abwehr.js` | sicherheit | STAFL-Plattform · Sicherheit – Reiter „Abwehr“ (Abwehrzentrale, app/api/lib/abwehr.php und abwehr-waechter.php) |
| `index.html` | sicherheit | Seite „STAFL-Plattform · Sicherheit“ |
| `sicherheit.css` | sicherheit | STAFL-Plattform · Sicherheit – „Leitstand“ (Entwurf des Inhabers 26.10.2026): dunkel ein Leitstand mit Graphit-Grund, Bordeaux- und Blaulicht, hell dieselbe Gliederung auf warmem Grau; folgt der Hell/Dunkel-Wahl am … |
| `sicherheit.js` | sicherheit | STAFL-Plattform · Sicherheit (Modul sicherheit, Oberfläche sicherheit.intern; docs/plattform/modul-sicherheit.md) Reiter |

## `app/module/versand/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `index.html` | versand | Zwei Schritte: 1 Veröffentlichen · 2 An Kunden senden (versand.js zeichnet den Stand) |
| `versand.css` | versand | STAFL-Plattform · Modul Versand – Gestaltung „C2“ (Designvorschlag vom Inhaber gewählt 13.11.2026, Variante A) Rahmen, Seitenleiste und alle Farben kommen aus ../../assets/rahmen.css (--r-*), Schrift Geist und die … |
| `versand.js` | versand | STAFL-Plattform · Modul Versand – Wochenangebot und Kundenangebote veröffentlichen und per E-Mail an Kunden senden (Auftrag des Inhabers 13.11.2026; Gestaltung „C2“, Variante A: zwei Schritte oben, Angebote zur … |

## `app/module/verwaltung/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `angebotskategorien.css` | verwaltung | Verwaltung → Angebotskategorien (app/module/verwaltung/angebotskategorien.js) und Hinweise im Angebotseditor (Gruppen ohne Angebotskategorie, admin.js renderGroups). |
| `angebotskategorien.js` | verwaltung | Verwaltung → Angebotskategorien (Stammdaten, Inhaber 05.11.2026) Angebotskategorien sind die Abschnitte des Angebots (z. |
| `artikelstammdaten.js` | verwaltung | STAFL-Plattform · Verwaltung · Ansicht „Artikelstammdaten“ im Eingabebereich Stammdaten je Artikelnummer |

## `dashboard/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `abgemeldet.html` | dashboard | Seite „STAFL-Plattform · Abgemeldet“ |
| `dashboard.css` | dashboard | STAFL-Plattform · Dashboard (Startseite) – Gestaltung „C2“ (Entwurf vom Inhaber freigegeben 06.11.2026) Rahmen, Seitenleiste und alle Farben kommen aus ../assets/rahmen.css (--r-*), Schrift Geist aus ../assets/app.css. |
| `dashboard.js` | dashboard | STAFL-Plattform · Dashboard (Startseite, Gestaltung „C2“) Aufbau |
| `index.html` | dashboard | Seite „STAFL-Plattform · Dashboard“ |

## `deploy/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `adressen-laden.sh` | plattform | Adressverzeichnis für die CRM-Karte laden |
| `aktualisieren.sh` | plattform | Holt neue Versionen aus GitHub und spielt sie ein (läuft alle 2 Minuten per systemd-Timer). .env und daten/ werden nie verändert (außer der Statusdatei daten/sicherung.php der Datensicherung). |
| `altdateien.sh` | plattform | Alte Datendateien aufräumen |
| `bereitstellen.py` | plattform | Bereitstellung eines Stands |
| `cdn-netzsperre.sh` | plattform | Netzsperre am Server |
| `cdn_netzsperre.py` | plattform | Netzsperre am Server |
| `ci-kalkulationen-auslagern.php` | plattform | Container-Import: Kalkulationen auslagern, wenn das Dokument containerimport-kalkulationen seine Gesamtgrenze erreicht (CI_KALK_MAX_POSITIONEN_GESAMT in app/api/module/containerimport/kalkulation.php). |
| `dateien_sichern.py` | plattform | Inkrementelle Sicherung der Dateiablage (dateien/<bereich>/<xx>/<id>.bin, lib/dateiablage.php) für deploy/sichern.sh. |
| `daten-trennen.sh` | plattform | Daten trennen (ADR-007 Stufe 2): interne Dokumente (Personal, Nutzer, CRM, Controlling, QS, Dateiablage …) aus dem gemeinsamen Ordner daten/ in daten-intern/ verschieben, den nur die Mitarbeiterseite … |
| `daten_trennen.py` | plattform | Daten trennen (ADR-007 Stufe 2): interne Dokumente aus daten/ in daten-intern/ verschieben – bzw. zurückführen. |
| `datenbank-umschalten.sh` | plattform | Speicher umschalten: Dateien → SQLite (migrate) oder zurück (rollback), im Wartungsfenster durch den Betreiber. |
| `datenbank.py` | plattform | Offline migration/rollback and online SQLite backup. |
| `einrichten.sh` | plattform | Einmalig auf dem Server ausführen: richtet die automatische Aktualisierung ein. |
| `freigabe-einspielen.sh` | plattform | Release-Modus: spielt nur einen von Hand freigegebenen Commit ein (GitHub-Workflow „Release“), prüft danach die Erreichbarkeit wie ein Besucher und kehrt bei Fehlern automatisch zur Vorversion zurück – auch wenn … |
| `ip-freigabe-aus.php` | plattform | Notfall: IP-Freigabe und Ländersperre ausschalten (Server-Werkzeug zu deploy/ip-freigabe-aus.sh). |
| `ip-freigabe-aus.sh` | plattform | Notfall: IP-Freigabe und Ländersperre ausschalten (z. |
| `karte-laden.sh` | plattform | Detailkarte (Straßen, Gebäude, Ortsnamen) für CRM-Karte und Auswertung laden – OpenStreetMap-Daten als eine Datei auf dem eigenen Server (keine fremden Kartendienste beim Ansehen). |
| `landmark-laden.sh` | plattform | LandMark-Daten für den Container-Import laden |
| `notfall-aus.php` | plattform | Notfallmodus beenden (Server-Werkzeug zu deploy/notfall-aus.sh) – ohne Anmeldung, aber mit genau derselben Funktion wie die Oberfläche: notfall_ende() in app/api/lib/notfall.php (Zustand „aus“, Verlauf ergänzen und … |
| `notfall-aus.sh` | plattform | Notfallmodus beenden (Modul Sicherheit), wenn das in der Oberfläche nicht mehr geht – z. |
| `notzugang.sh` | plattform | Notzugang zum alten Eingabebereich (eigene Anmeldung mit den bisherigen Passwörtern) – nur wenn die zentrale Anmeldung (Keycloak) gestört ist. |
| `nur_images.py` | plattform | Unterscheiden sich zwei Commits nur in den Digests festgelegter Container-Images? Grundlage der automatischen Container-Updates (Entscheidung des Inhabers 28.12.2026) |
| `passwort-zuruecksetzen.php` | plattform | Wird von passwort-zuruecksetzen.sh im App-Container ausgeführt (nicht über das Web erreichbar). |
| `passwort-zuruecksetzen.sh` | plattform | Notfall: Passwort eines Nutzers zurücksetzen (z. |
| `postfach-schluessel.sh` | plattform | Schlüssel des im Eingabebereich hinterlegten Postfach-Passworts aus dem gemeinsamen Datenordner in den Ordner daten-geheim umziehen (ADR-007, Postausgang von innen). daten-geheim ist nur in app-mitarbeiter und im … |
| `protokoll-pruefen.php` | plattform | Protokoll-Prüfung, Teil im Container (Server-Werkzeug zu deploy/protokoll-pruefen.sh, Inhaber 30.11.2026). |
| `protokoll-pruefen.sh` | plattform | Protokoll-Prüfung (Inhaber 30.11.2026) |
| `protokoll_pruefen.py` | plattform | Protokoll-Prüfung, Teil auf dem Server (Inhaber 30.11.2026) – aufgerufen von deploy/protokoll-pruefen.sh. |
| `release-gemeinsam.sh` | plattform | Gemeinsames der Skripte, die den Stand wechseln (freigabe-einspielen.sh, release-zurueck.sh, aktualisieren.sh) |
| `release-modus-einrichten.sh` | plattform | Einmalig auf dem Server (als root) |
| `release-zurueck.sh` | plattform | Notfall: auf die Version vor dem letzten Release zurückgehen (Daten bleiben unverändert). sh /opt/wochenangebot/deploy/release-zurueck.sh Der zurückgenommene Stand wird nicht erneut automatisch eingespielt; ein neuer … |
| `server-ereignisse.sh` | plattform | Server-Ereignisse ins Sicherheitszentrum bringen (Inhaber 26.12.2026) |
| `server-pruefen.sh` | plattform | Grundhärtung des Servers prüfen – NUR LESEND: dieses Skript ändert nichts (keine Einstellung, kein Paket, kein Dienst). |
| `server-updates.sh` | plattform | Updates jede Nacht um 2 Uhr deutscher Zeit, davor eine Sicherung zu Hetzner (Aufträge des Inhabers 28.12.2026). |
| `server_ereignisse.py` | plattform | Server-Ereignisse sammeln, Teil auf dem Server – aufgerufen von deploy/server-ereignisse.sh (als root, im Installationsordner). python3 deploy/server_ereignisse.py STAND NEUER_STAND > Meldung Liest, was seit STAND (JSON |
| `sichern.sh` | plattform | Tägliche Datensicherung des Ordners daten/ (nach der Datentrennung, ADR-007 Stufe 2, zusätzlich daten-intern/ als intern-*.tar.gz). |
| `sicherung-einrichten.sh` | plattform | Einmalig auf dem Server (als root): eigene Zeitsteuerung für die Datensicherung einrichten. sh /opt/wochenangebot/deploy/sicherung-einrichten.sh Danach läuft die Sicherung täglich um 02:30 Uhr unabhängig von der … |
| `sicherung-extern.sh` | plattform | Externe Kopie der Datensicherung: der Ordner sicherungen/ (geprüfte Archive von deploy/sichern.sh, Keycloak-Abzüge, Stände der Dateiablage) verschlüsselt und inkrementell auf eine Hetzner Storage Box – mit restic … |
| `sicherung-pruefen.php` | plattform | Prüft eine entpackte Datensicherung (Ersatz für sicherung-pruefen.py, falls kein Python vorhanden ist): jede Datendatei muss gültiges JSON enthalten. |
| `sicherung-pruefen.py` | plattform | Prüft eine entpackte Datensicherung: jede Datendatei muss gültiges JSON enthalten. |
| `speicher.sh` | plattform | Speicherbelegung des Servers anzeigen und gefahrlos Aufräumbares entfernen (Docker-Zwischenspeicher, ungenutzte Images). cd /opt/wochenangebot && sh deploy/speicher.sh # nur anzeigen – ändert nichts cd … |
| `wartung-aus.php` | plattform | Notfall: alle Wartungen beenden – Angebotsseite (Dokument „wartung“) und alle Bereiche (Dokument „module“). |
| `wartung-aus.sh` | plattform | Notfall: alle Wartungen beenden (Angebotsseite und alle Bereiche), z. |

## `deploy/anmeldung/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `LIESMICH.md` | plattform | Zentrale Anmeldung – Betriebskonfiguration |
| `apache-oidc.conf` | plattform | STAFL-Plattform – Keycloak-Hosts im Anwendungs-Container (ADR-003). |
| `app-abfrage.php` | plattform | Wird von deploy/anmeldung/konten.sh im App-Container ausgeführt (über die Standardeingabe, nicht über das Web). php -- postfach → Zugangsdaten des Postfachs der Anwendung als JSON (Eingabebereich oder .env), nur für … |
| `docker-compose.anmeldung.yml` | plattform | STAFL-Plattform – zentrale Anmeldung im Betrieb (ADR-003, Roadmap |
| `einrichten.sh` | plattform | Zentrale Anmeldung – Schritt 2 der Inbetriebnahme (docs/plattform/inbetriebnahme-anmeldung.md) |
| `konten.sh` | plattform | Zentrale Anmeldung – Konten in Keycloak über die Serverkonsole verwalten (ohne Browser und ohne SSH-Tunnel). |
| `kunde-apache.conf` | plattform | Apache-Härtung der Kundenseite angebot-stafl.de (Container app, ADR-007 „Härtung des Kundencontainers“) – nur dort eingebunden (deploy/anmeldung/docker-compose.anmeldung.yml). |
| `kunde-php.ini` | plattform | – |
| `pruefen.sh` | plattform | Prüft die vorbereitete Betriebskonfiguration der zentralen Anmeldung (deploy/anmeldung) – lokal mit Docker und in der CI. |
| `ruecksicherung-probe.sh` | plattform | Rücksicherung der Keycloak-Datenbank üben – ohne Eingriff in den Betrieb (Schritt 7 der Inbetriebnahme). |

## `deploy/anmeldung/theme/stafl/email/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `theme.properties` | plattform | – |

## `deploy/anmeldung/theme/stafl/email/html/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `executeActions.ftl` | plattform | STAFL-Plattform: E-Mail „Konto aktualisieren“ (Einladung aus der Verwaltung bzw. konten.sh einladen, Link zum Passwort-Festlegen) im Stil der Plattform-Mails (app/api/mail.php: mail_layout_einladung). |
| `password-reset.ftl` | plattform | STAFL-Plattform: E-Mail „Passwort vergessen“ (Link von der Anmeldeseite, konten.sh passwort-vergessen an) im Stil der Plattform-Mails (wie executeActions.ftl). |

## `deploy/anmeldung/theme/stafl/email/messages/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `messages_de.properties` | plattform | – |

## `deploy/anmeldung/theme/stafl/email/text/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `executeActions.ftl` | plattform | STAFL-Plattform: Textfassung der E-Mail „Konto aktualisieren“ (zur HTML-Fassung html/executeActions.ftl) |
| `password-reset.ftl` | plattform | STAFL-Plattform: Textfassung der E-Mail „Passwort vergessen“ (zur HTML-Fassung html/password-reset.ftl) |

## `deploy/anmeldung/theme/stafl/login/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `login-config-totp.ftl` | plattform | template: login-config-totp.ftl |
| `login-otp.ftl` | plattform | template: login-otp.ftl |
| `theme.properties` | plattform | – |

## `deploy/anmeldung/theme/stafl/login/messages/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `messages_de.properties` | plattform | – |

## `deploy/anmeldung/theme/stafl/login/resources/css/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `stafl.css` | plattform | STAFL-Plattform · Anmeldeseite (Keycloak) – Gestaltung „C2“ wie Dashboard und Module (Entwurf freigegeben 06.11.2026, Anmeldeseite angepasst 10.11.2026): ruhiger Grund, eine weiße Karte mit feiner Linie und kaum … |

## `deploy/anmeldung/theme/stafl/login/resources/js/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `stafl-otp.js` | plattform | STAFL-Plattform – Einmalcode-Felder der Anmeldeseite (Felder mit data-stafl-otp |

## `deploy/image/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `Dockerfile` | plattform | STAFL-Plattform – Anwendungs-Image (Roadmap 7b-4, ADR-003) Grundlage für die spätere zentrale Anmeldung: das offizielle PHP-/Apache-Image plus das Apache-Modul mod_auth_openidc (OpenID-zertifiziert, aus den … |
| `pruefen.sh` | plattform | Prüft das Anwendungs-Image (deploy/image/Dockerfile) gegen das bisherige Grundimage – lokal mit Docker und in der CI. bash deploy/image/pruefen.sh # baut stafl-app:pruefung und vergleicht Erwartung: gleiche geladene … |

## `deploy/karte/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `adressen.py` | plattform | Adressverzeichnis für die CRM-Karte aus OpenStreetMap (ODbL) |
| `deutschland.geojson` | plattform | – |
| `herkunft.geojson` | plattform | – |
| `landmark.py` | plattform | LandMark-Daten (Land indigener Völker und lokaler Gemeinschaften, landmarkmap.org, CC BY 4.0) für den Abgleich der Farmer im Container-Import |

## `deploy/virenpruefung/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `clamd.conf` | plattform | Virenscanner clamd (Dienst „virenscanner“, deploy/anmeldung/docker-compose.anmeldung.yml). |
| `freshclam.conf` | plattform | Signaturen für den Virenscanner holen (Dienst „virensignaturen“, deploy/anmeldung/docker-compose.anmeldung.yml): alle zwei Stunden nachsehen. |

## `docs/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `app-grundlagen.md` | plattform | Grundlage für eine Kunden- und Mitarbeiter-App |
| `architektur.md` | plattform | Architektur – was liegt wo |
| `bestand-wochenpreise.md` | bestand | Bestand: Wochenpreise und erwartete Zugänge |
| `bestell-api-v1.md` | angebot | Bestell-API, Antwortformat 1 |
| `bestell-mailversand.md` | angebot | Versandaufträge für Bestellwünsche |
| `bunny-cdn.md` | plattform | bunny.net vor dem Server |
| `dashboard-dns.md` | plattform | STAFL-Dashboard: DNS und Caddy-Vorbereitung |
| `datenbank.md` | plattform | SQLite-Datenablage (Schema 1) |
| `rechtliche-seiten.md` | angebot | Kontakt, Impressum und Datenschutz |
| `release-freigabe.md` | plattform | Release freigeben |
| `sicherheitspruefung-2026-10-17.md` | plattform | Sicherheitsprüfung vom 17.10.2026 |

## `docs/entwickler/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `01-schnellstart.md` | plattform | 1 · Schnellstart |
| `02-architektur.md` | plattform | 2 · Architektur |
| `03-server.md` | plattform | 3 · Server (PHP-API) |
| `04-anmeldung-rechte.md` | plattform | 4 · Anmeldung, Sitzungen, Rechte |
| `05-daten.md` | plattform | 5 · Daten und Speicher-Dokumente |
| `06-oberflaechen.md` | plattform | 6 · Oberflächen (Browser) |
| `07-tests.md` | plattform | 7 · Tests |
| `08-betrieb.md` | plattform | 8 · CI, Release und Betrieb |
| `09-anleitungen.md` | plattform | 9 · Anleitungen |
| `10-konventionen.md` | plattform | 10 · Konventionen |
| `README.md` | plattform | Entwickler-Dokumentation der STAFL-Plattform |

## `docs/entwickler/referenz/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `api.md` | plattform | Referenz: API-Aktionen |
| `dateien.md` | plattform | Referenz: Dateien |
| `daten.md` | plattform | Referenz: Speicher-Dokumente |
| `module.md` | plattform | Referenz: Module und Oberflächen |
| `rechte.md` | plattform | Referenz: Rechte |

## `docs/entwickler/referenz/funktionen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `README.md` | plattform | Referenz: Funktionen je Modul |
| `angebot.md` | plattform | Funktionen: Angebot (`angebot`) |
| `bestand.md` | plattform | Funktionen: Bestand (`bestand`) |
| `containerimport.md` | plattform | Funktionen: Container-Import (`containerimport`) |
| `controlling.md` | plattform | Funktionen: Controlling (`controlling`) |
| `crm.md` | plattform | Funktionen: CRM (`crm`) |
| `dashboard.md` | plattform | Funktionen: Dashboard (`dashboard`) |
| `einkauf.md` | plattform | Funktionen: Einkauf (`einkauf`) |
| `hausmeister.md` | plattform | Funktionen: Hausmeister (`hausmeister`) |
| `hr.md` | plattform | Funktionen: HR (`hr`) |
| `leergut.md` | plattform | Funktionen: Leergut (`leergut`) |
| `lernen.md` | plattform | Funktionen: Lernen (`lernen`) |
| `marketing.md` | plattform | Funktionen: Marketing (`marketing`) |
| `plattform.md` | plattform | Funktionen: Plattformkern (`plattform`) |
| `qs.md` | plattform | Funktionen: Qualitätssicherung (`qs`) |
| `rewe.md` | plattform | Funktionen: REWE (`rewe`) |
| `sicherheit.md` | plattform | Funktionen: Sicherheit (`sicherheit`) |
| `versand.md` | plattform | Funktionen: Versand (`versand`) |
| `verwaltung.md` | plattform | Funktionen: Verwaltung (`verwaltung`) |

## `docs/plattform/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `README.md` | plattform | STAFL-Plattform – Überblick |
| `adr-003-domains-anmeldung.md` | plattform | ADR-003: Domainstruktur und Mitarbeiteranmeldung |
| `adr-007-kundencontainer.md` | plattform | ADR-007: Kundenseite in eigenem Container |
| `bestandsaufnahme.md` | plattform | Bestandsaufnahme (Phase 0) – Stand 21.10.2026 |
| `inbetriebnahme-anmeldung.md` | plattform | Inbetriebnahme der zentralen Anmeldung (Keycloak) – Ablaufplan |
| `inbetriebnahme-containerimport.md` | plattform | Inbetriebnahme: Modul „Container-Import“ (container-import.dashboard-stafl.de) |
| `inbetriebnahme-hausmeister.md` | hausmeister | Inbetriebnahme: Modul „Hausmeister“ (hausmeister.dashboard-stafl.de) |
| `inbetriebnahme-sicherung-extern.md` | plattform | Inbetriebnahme: Externe Kopie der Datensicherung (Hetzner Storage Box) |
| `inbetriebnahme-versand.md` | versand | Inbetriebnahme: Modul „Versand“ (versand.dashboard-stafl.de) |
| `modul-sicherheit.md` | sicherheit | Modul Sicherheit (sicherheit.dashboard-stafl.de) |
| `multi-agent.md` | plattform | Entwicklung mit mehreren KI-Agenten |
| `roadmap.md` | plattform | Roadmap – priorisierte Pull Requests |
| `zielarchitektur.md` | plattform | Zielarchitektur der STAFL-Plattform |

## `docs/plattform/schnittstellen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `import.md` | plattform | Schnittstelle: Importverträge und Importzentrale |

## `docs/sicherheit/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `SECURITY-ARCHITECTURE.md` | plattform | Sicherheitsarchitektur |
| `SECURITY-CHECKLIST.md` | plattform | Sicherheits-Checkliste |
| `SECURITY-REQUIREMENTS.md` | plattform | Sicherheitsanforderungen |
| `THREAT-MODEL.md` | plattform | Bedrohungsmodell |

## `regeln/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `berechtigungen.toml` | plattform | Zuordnung der Mitarbeiterrechte zu Modulen. |
| `datenverantwortung.toml` | plattform | Datenverantwortung: welchem Modul gehört welches Speicher-Dokument (app/api/storage.php)? Regel GR-101 |
| `katalog.toml` | plattform | Katalog der verbindlichen Geschäfts- und Architekturregeln. |
| `module.toml` | plattform | Modulregister der STAFL-Plattform – einzige Quelle für Module, Oberflächen, Zuständigkeiten und Code-Pfade. |
| `stammdaten.toml` | plattform | Ausnahmen zu GR-114: Werte, die bewusst im Code bleiben. |
| `wartung.toml` | plattform | Zustandsmodell je Oberfläche |

## `regeln/aktionen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `LIESMICH.md` | plattform | Aktionsregister |
| `angebot.toml` | angebot | Aktionen des Moduls „angebot“ |
| `bestand.toml` | bestand | Aktionen des Moduls „bestand“ |
| `containerimport.toml` | containerimport | Aktionen des Moduls „containerimport“ |
| `controlling.toml` | controlling | Aktionen des Moduls „controlling“: gemeinsamer Start und je Bereich eigene Aktionen controlling_<bereich>_… (heute Umsatzstatistik; geplant OP-Konten, Liquidität). |
| `crm.toml` | crm | Aktionen des Moduls „crm“ |
| `dashboard.toml` | dashboard | Aktionen des Moduls „dashboard“ |
| `einkauf.toml` | einkauf | Aktionen des Moduls „einkauf“ |
| `hausmeister.toml` | hausmeister | Aktionen des Moduls „hausmeister“ |
| `hr.toml` | hr | Aktionen des Moduls „hr“ |
| `import.toml` | verwaltung | Aktionen des Moduls „import“ (Importzentrale, Kachel Verwaltung → Import). |
| `leergut.toml` | leergut | Aktionen des Moduls „leergut“ |
| `lernen.toml` | lernen | Aktionen des Moduls „lernen“ |
| `marketing.toml` | marketing | Aktionen des Moduls „marketing“ |
| `plattform.toml` | plattform | Aktionen des Moduls „plattform“ |
| `qs.toml` | qs | Aktionen des Moduls „qs“ (QM-System nach IFS Wholesale): gelenkte Dokumente mit Versionen und Freigabe nach dem 4-Augen-Prinzip, QM-Handbuch (Abschnitte je Kapitel), Prüfplan mit Nachweisen und Fälligkeiten, … |
| `rewe.toml` | rewe | Aktionen des Moduls „rewe“ |
| `sicherheit.toml` | sicherheit | Aktionen des Moduls „sicherheit“ |
| `versand.toml` | versand | Aktionen des Moduls „versand“ |
| `verwaltung.toml` | verwaltung | Aktionen des Moduls „verwaltung“ |

## `tests/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `README.md` | plattform | Automatische Tests |
| `run_e2e.py` | plattform | Startet für jede Testgruppe einen frischen PHP-Server mit Testdaten und führt die Ende-zu-Ende-Tests aus. python3 tests/run_e2e.py # alle Gruppen (parallel, WA_JOBS Gruppen gleichzeitig) python3 tests/run_e2e.py … |

## `tests/deploy/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `github_stub.py` | plattform | Minimaler Ersatz für die GitHub-API im Deploy-Test: liefert Release- und CI-Läufe aus einer Zustandsdatei. |
| `test_adressen_laden.sh` | plattform | Test von deploy/adressen-laden.sh – mit Platzhaltern für docker und curl, in einem Wegwerf-Ordner (lädt nichts herunter). |
| `test_altdateien.sh` | plattform | Test von deploy/altdateien.sh (Altdateien nach der Umschaltung auf SQLite) – echtes deploy/datenbank.py in einem Wegwerf-Ordner mit synthetischen Datensätzen, Platzhalter nur für die Sicherung (keine echten Daten, … |
| `test_anmeldung_einrichten.sh` | plattform | Test von deploy/anmeldung/einrichten.sh (Schritt 2 der Inbetriebnahme) – in einem Wegwerf-Ordner, ohne Docker. |
| `test_cdn.py` | plattform | bunny.net vor dem Server (Caddyfile, Abschnitt „cdn“) mit echtem Caddy in der Fassung des Betriebs. |
| `test_cdn_netzsperre.py` | plattform | Netzsperre für bunny.net (deploy/cdn_netzsperre.py) |
| `test_cdn_netzsperre.sh` | plattform | Test von deploy/cdn-netzsperre.sh (Netzsperre für bunny.net) – mit Platzhaltern für nft, systemctl, ip, journalctl und curl, Liste aus Dateien mit Dokumentationsadressen (WA_TESTNETZE=1), in einem Wegwerf-Ordner. |
| `test_ci_auslagern.sh` | plattform | Test von deploy/ci-kalkulationen-auslagern.php (Kalkulationen des Container-Imports auslagern, GoBD) |
| `test_dashboard_domains.py` | plattform | Dashboard-Hosts: Modul-Hosts bleiben 503-Platzhalter bis zur Freigabe (GR-105); die Hosts der zentralen Anmeldung (ADR-003, Inbetriebnahme Schritt 6) führen nur zu Zielen, die es ausschließlich mit der … |
| `test_daten_trennen.py` | plattform | Test von deploy/daten_trennen.py (ADR-007 Stufe 2: interne Dokumente aus dem gemeinsamen Datenordner) – in Wegwerf-Ordnern, für Dateien und SQLite |
| `test_daten_trennen.sh` | plattform | Test von deploy/daten-trennen.sh (ADR-007 Stufe 2) – mit Platzhaltern für docker, sichern.sh und chown in einem Wegwerf-Ordner; die eigentliche Trennung macht das echte deploy/daten_trennen.py (eigene Tests: … |
| `test_datenbank.py` | plattform | Real PHP/SQLite, independent SQL inspection, migration failure and restore tests. |
| `test_datenbank_umschalten.sh` | plattform | Test von deploy/datenbank-umschalten.sh – Vorprüfung vor Sicherung und Stopp, mit Platzhaltern für docker, sichern.sh und datenbank.py in einem Wegwerf-Ordner (keine echten Daten, kein Container). |
| `test_fallen.py` | plattform | Falle für Angriffswerkzeuge (Caddyfile, Abschnitt „falle“) mit echtem Caddy in der Fassung des Betriebs und dem unveränderten Caddyfile (nur ohne Zertifikate, Ziele auf eine Nachbildung der Anwendung umgeleitet, die … |
| `test_freigabe.sh` | plattform | Integrationstest des Release-Modus (deploy/freigabe-einspielen.sh) – komplett lokal: eigenes Git-„origin“, GitHub-API-Ersatz, PHP-Testserver als Live-Seite, echte Datensicherung. |
| `test_images.py` | plattform | Container-Images fest über Digest (Sicherheitsdurchsicht 26.10.2026, Befund 12): jedes fremde Image in den Compose-Dateien und im Dockerfile ist mit @sha256 festgelegt – ein Release holt so nie unbemerkt eine andere … |
| `test_karte_laden.sh` | plattform | Test von deploy/karte-laden.sh – mit Platzhaltern für docker und curl, in einem Wegwerf-Ordner (lädt nichts herunter). |
| `test_konten_pruefen.sh` | plattform | Test von „konten.sh pruefen“ (Anmeldeprobleme erkennen) – mit Platzhalter für kcadm und einer lokalen Zeitquelle, ohne Docker. |
| `test_kundencontainer.sh` | plattform | Gehärteter Kundencontainer (ADR-007, „Härtung des Kundencontainers“) mit echtem Docker – Einstellungen genau aus docker-compose.yml und deploy/anmeldung/docker-compose.anmeldung.yml (Dienst app), Image … |
| `test_landmark_laden.sh` | plattform | Test von deploy/landmark-laden.sh – mit Platzhaltern für docker und curl, in einem Wegwerf-Ordner (lädt nichts herunter). |
| `test_notfallwerkzeuge.sh` | plattform | Test der Notfallwerkzeuge (wartung-aus, ip-freigabe-aus, notfall-aus, passwort-zuruecksetzen) |
| `test_notzugang.sh` | plattform | Test von deploy/notzugang.sh (Notzugang über einen SSH-Tunnel, ADR-007 Regel 6) – mit Platzhalter für docker compose, in einem Wegwerf-Ordner. |
| `test_nur_images.py` | plattform | Test von deploy/nur_images.py |
| `test_passwort_zuruecksetzen.sh` | plattform | Test von deploy/passwort-zuruecksetzen.php (läuft im App-Container, nicht über das Web erreichbar): neuen Administrator anlegen, Passwort eines vorhandenen Mitarbeiters zurücksetzen, Mitarbeiter „ohne Anmeldung“ … |
| `test_postfach_schluessel.sh` | plattform | Test von deploy/postfach-schluessel.sh (Schlüssel des Postfach-Passworts aus dem gemeinsamen Datenordner, ADR-007) – in einem Wegwerf-Ordner, ohne root (Besitzer wird nur versucht zu setzen) – und dass die Anwendung … |
| `test_protokoll_pruefen.sh` | plattform | Test der Protokoll-Prüfung (deploy/protokoll-pruefen.sh, deploy/protokoll-pruefen.php, deploy/protokoll_pruefen.py; Inhaber 30.11.2026) – mit echtem PHP und einer Kopie der Anwendung in einem Wegwerf-Ordner; der … |
| `test_release_pruefen.sh` | plattform | Test der Release-Prüfungen (.github/scripts/release-pruefen.sh) mit einem Platzhalter für gh |
| `test_server_ereignisse.sh` | plattform | Test der Server-Ereignisse (deploy/server-ereignisse.sh, deploy/server_ereignisse.py, app/api/lib/server-lage.php) – die ganze Kette vom Journal bis in die gespeicherten Daten |
| `test_server_pruefen.sh` | plattform | Test von deploy/server-pruefen.sh (Grundhärtung des Servers, nur lesend) – mit Platzhaltern für sshd, ss, apt, systemctl, passwd, nft, ufw, getent und docker in einem Wegwerf-Ordner. |
| `test_server_updates.sh` | plattform | Test von deploy/server-updates.sh (Updates jede Nacht um 2 Uhr, davor Sicherung zu Hetzner) in einem Wegwerf-Ordner |
| `test_sichern.sh` | plattform | Test der Datensicherung (deploy/sichern.sh) in einem Wegwerf-Ordner mit Testdaten. |
| `test_sicherung_extern.sh` | plattform | Test von deploy/sicherung-extern.sh (externe Kopie der Datensicherung) in einem Wegwerf-Ordner – mit echtem restic gegen ein lokales Repository (WA_SICHERUNG_EXTERN_REPO) und über den SFTP-Weg des Betriebs (Attrappe … |
| `test_speicher.sh` | plattform | Test von deploy/speicher.sh – mit Platzhalter für docker, in einem Wegwerf-Ordner. |
| `test_sqlite_http.sh` | plattform | Exercise real production PHP image and Apache, not the built-in test server. |
| `test_updates_zusammenfuehren.sh` | plattform | Test von .github/scripts/updates-zusammenfuehren.sh (Container-Updates ohne Klick): echtes Git mit eigenem „origin“, Ersatz für gh. |
| `test_virenpruefung.sh` | plattform | Virenprüfung (GR-113) mit dem echten ClamAV – Einstellungen genau aus deploy/anmeldung/docker-compose.anmeldung.yml und deploy/virenpruefung/. |
| `test_zwischenspeichern.py` | plattform | Browser-Zwischenspeicher (Caddyfile, Abschnitt „zwischenspeichern“) mit echtem Caddy in der Fassung des Betriebs. |

## `tests/e2e/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `angebot_hilfe.py` | plattform | Gemeinsame Hilfe der Tests für den Eingabebereich |
| `auth_helpers.py` | plattform | HTTP-Client und Zeitsteuerung ausschließlich für isolierte Testdaten/Sitzungen. |
| `containerimport_hilfe.py` | containerimport | Gemeinsame Hilfen für die Testgruppen des Moduls Container-Import (containerimport_*) |
| `druck_fingerabdruck.py` | plattform | Fingerabdruck des Angebotsdrucks (Inhaber 26.11.2026 |
| `kontrast.js` | plattform | Kontrastmessung für die Tests (Gruppe designs) |
| `kunden_hilfe.py` | plattform | HTTP-Client mit eigener Sitzung für API-Tests (IP über X-Forwarded-For, wie hinter dem eigenen Proxy). |
| `order_setup.py` | angebot | Gemeinsame Vorbereitung der Bestell-Testgruppen |
| `qs_hilfe.py` | plattform | Gemeinsame Hilfen der Tests zur Dokumentenablage des QM-Systems (test_qs_eingang.py, test_qs_import.py) |
| `smtp_test.py` | plattform | Kleiner Test-Mailserver für die Ende-zu-Ende-Tests (nimmt Nachrichten an und hält sie im Speicher). |
| `test_ablage_grenzen.py` | plattform | Dateiablage des Plattformkerns (app/api/lib/dateiablage.php) |
| `test_abteilungen.py` | verwaltung | Stammdaten → Abteilungen (Auftrag des Inhabers 10.11.2026) |
| `test_abwehr.py` | sicherheit | Abwehrzentrale (lib/abwehr.php, lib/abwehr-waechter.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §10) |
| `test_abwehr_zentral.py` | sicherheit | Zentrale Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php; docs/plattform/modul-sicherheit.md §11) gegen ein nachgebautes Keycloak auf AUX_PORT (Antworten in der Form von Keycloak 26.8.2) |
| `test_admin_confirmation.py` | plattform | Sensible Aktionen, kontoweite Bestätigungsbremse und Dateisperren über echte HTTP-Anfragen. |
| `test_admin_confirmation_ui.py` | plattform | Abgelaufene Admin-Freigabe im Browser |
| `test_aktionsregister.py` | plattform | Aktionsregister (regeln/aktionen/*.toml → app/api/lib/aktionen-liste.php) wirkt im API-Einstieg für jede Aktion. |
| `test_angebot_design.py` | angebot | Design je Angebot (Inhaber 16.11.2026, GR-010) |
| `test_angebote.py` | angebot | Mehrere Angebote: Kundenangebote mit eigenen Preisen, eigene Artikelliste je Angebot (Artikel hinzufügen wie im Einzelangebot, entfernen nur im gewählten Angebot, Umstellung „folgt dem Wochenangebot“ → eigene Liste), … |
| `test_angebote_getrennt.py` | angebot | Jedes Angebot für sich (Inhaber 19.11.2026, Schritt 1) |
| `test_angebotskategorien.py` | verwaltung | Angebotskategorien (Stammdaten der Verwaltung, Inhaber 05.11.2026) |
| `test_angebotsliste.py` | angebot | Angebotsliste (Standardansicht der Angebotsseite) |
| `test_anmeldebremse.py` | plattform | Fehlversuchsbremse je Adresse (lib/protokoll.php), Abmelden mit CSRF und Bedrohungsliste ohne Nebenwirkung beim Lesen. - Eine erfolgreiche Anmeldung nimmt nur die Fehlversuche für denselben Namen zurück (eigene … |
| `test_anmeldeseite.py` | plattform | Testgruppe anmeldeseite |
| `test_aufbau.py` | angebot | Aufbau des Angebots (Knopf „Editor“ in „Angebot bearbeiten“, Wunsch des Inhabers 11.11.2026, Artikel 12.11.2026) |
| `test_auswertung.py` | verwaltung | Auswertung: Karte der Kunden-Anmeldungen. |
| `test_auth_hardening.py` | plattform | Direkte HTTP-Regressionen |
| `test_benachrichtigung.py` | plattform | Benachrichtigungen an Mitarbeiter |
| `test_bestaetigung.py` | plattform | Sicherheit (Modul) → Einstellungen → Passwortbestätigung: je Aktion einstellbar, ob das Passwort verlangt wird; feste Aktionen (Zugänge, Rechte, Sicherheit, Postfach) immer mit Bestätigung; Gültigkeitsdauer … |
| `test_bestand_pdf.py` | bestand | Bestand: Marke je Partie (Spalte E der WinAB-Liste, Überschrift „Marke“ eine Spalte rechts davon), dezente MHD-Farben (hell/dunkel) und PDF ohne Preise, erfassten Bestand, Gesamt verfügbar und erwartete Zugänge. |
| `test_bestellung.py` | angebot | Bestellwunsch aus dem Portal |
| `test_bestellung_archiv.py` | plattform | Testgruppe bestellung_archiv |
| `test_containerimport.py` | containerimport | Modul Container-Import, Reiter EUDR (app/module/containerimport/, Oberfläche containerimport.intern, Auftrag des Inhabers 18.11.2026) |
| `test_containerimport_auswertung.py` | containerimport | Container-Import: Auswertung je Lieferant, Schlachthof und Farmer (Aktion containerimport_auswertung, app/api/module/containerimport/auswertung.php, Oberfläche app/module/containerimport/auswertung.js) und Partie … |
| `test_containerimport_dokumente.py` | containerimport | Container-Import: Dokumente je Container (app/api/module/containerimport/dokumente.php, Oberfläche dokumente.js; Auftrag des Inhabers 20.11.2026). |
| `test_containerimport_farmer.py` | containerimport | Container-Import: Farmer je Container (Auftrag des Inhabers 19.11.2026) – eigene fortlaufende Farmer-Nummer neben der Nummer aus den Papieren (Kennung), Farmer über die Nummern aus den Papieren einem Container … |
| `test_containerimport_geodaten.py` | containerimport | Container-Import · EUDR |
| `test_containerimport_hafen.py` | containerimport | Container-Import · Tracking: bestätigte Ankunft in Hamburg aus der öffentlichen Liste „Expected vessels“ von Hafen Hamburg (app/api/module/containerimport/hafen.php, Aktion containerimport_tracking_hafen, Anzeige in … |
| `test_containerimport_kalkulation.py` | containerimport | Container-Import: Kalkulation je Container (Aktionen containerimport_kalkulation_*, app/api/module/containerimport/kalkulation.php, Oberfläche app/module/containerimport/kalkulation.js). |
| `test_containerimport_landmark.py` | containerimport | Container-Import · EUDR |
| `test_containerimport_schlachthof.py` | containerimport | Container-Import: Schlachthöfe als Stammdaten unter dem Lieferanten (Aktion containerimport_schlachthof_save, app/api/module/containerimport/schlachthoefe.php, Oberfläche app/module/containerimport/schlachthoefe.js). |
| `test_containerimport_traces.py` | containerimport | Container-Import · EUDR |
| `test_containerimport_tracking.py` | containerimport | Container-Import: Reiter „Tracking“ (Aktion containerimport_tracking_save, app/api/module/containerimport/tracking.php, Oberfläche app/module/containerimport/tracking.js) – erste Stufe ohne fremde Dienste. |
| `test_containerimport_visec.py` | containerimport | Container-Import · EUDR (Argentinien) |
| `test_containerimport_whisp.py` | containerimport | Container-Import · EUDR |
| `test_controlling.py` | controlling | Controlling (Modul controlling, Oberfläche controlling.intern unter /module/controlling/) – Bereich Umsatzstatistik, Reiter Monatsmeldung |
| `test_controlling_umsatzdaten.py` | controlling | Controlling · Umsatzdaten der Warenwirtschaft |
| `test_crm.py` | crm | CRM · Vertrieb (Modul crm, Oberfläche crm.intern unter /module/crm/). |
| `test_crm_akquise.py` | crm | CRM · Akquise (Modul crm, Reiter „Akquise“ unter /module/crm/, Inhaber 03.12.2026). |
| `test_crm_akquise_angebot.py` | crm | CRM · Angebot an Interessenten und Kontakte der Akquise senden (Inhaber 03.12.2026). |
| `test_dashboard.py` | dashboard | Mitarbeiter-Dashboard (dashboard/, Roadmap PR 6) im gemeinsamen Rahmen „C2“ (app/assets/rahmen.css, rahmen.js) |
| `test_datentrennung.py` | plattform | Testgruppe datentrennung (ADR-007 Stufe 2): getrennte Daten wie im Betrieb. |
| `test_design.py` | angebot | Gestaltung der Angebotsseite („Klar“ mit dem Design „Liquid Glass“: schwebende Glas-Kopfzeile, Kapseln, Liste als Glaskarte): lokale Schriften (keine fremden Server), Kopf, Filterleiste mit Aufklappmenüs (Desktop) bzw. |
| `test_designs.py` | plattform | Testgruppe designs: Designs je Nutzer (Inhaber 07.12.2026) – Wahl am Konto (theme_save, Feld design), Fenster „Design wählen“ in der Seitenleiste, Wirkung auf Startseite und Modul (Farben, Schrift, Form), … |
| `test_druck.py` | angebot | Druck der Angebote (Wunsch des Inhabers 13.11.2026): die Druckfassung „Angebotsansicht“ (A4 quer) zeigt alles, was die Vorschau zeigt – fortlaufend und kompakt. |
| `test_editor_aux.py` | angebot | Testgruppe editor_aux |
| `test_einheit.py` | plattform | Einheitliches Erscheinungsbild aller Mitarbeiter-Oberflächen (Dashboard, Eingabebereich auf den Bereichs-Hosts Angebot, Verwaltung, Bestand, alle Modulseiten – HR, CRM, Controlling, Leergut, Marketing, QS, REWE, … |
| `test_einkauf.py` | einkauf | Einkauf: Fehlmengen aus offenen Bestellwünschen gegenüber dem Bestand, Rechte je Rolle (Ansehen für alle, Kundennamen und Melden ab Bearbeiter), E-Mail an die Empfänger „Einkaufsbedarf“, Status „gemeldet“, Oberfläche. |
| `test_einzelangebote.py` | angebot | Einzelangebote (Angebot bearbeiten → Einzelangebote) |
| `test_fehlerpruefung.py` | angebot | Regressionstests der Design- und Fehlerprüfung |
| `test_fenster.py` | plattform | Fenster (<dialog>) aller Seiten |
| `test_frontend.py` | angebot | search |
| `test_gemeinsam.py` | angebot | Mehrere Mitarbeiter bearbeiten den Entwurf gleichzeitig |
| `test_geo.py` | plattform | Testgruppe geo: Ländersperre im Modul Sicherheit (Einstellungen → Ländersperre, Dialog) – Länderliste nach Kontinenten, Schnellauswahl (Kontinente, EU, EWR, DACH, Nachbarn, NATO, G7, BRICS), Suche, … |
| `test_geo_ip.py` | plattform | Testgruppe geo_ip: IP-Suche der Ländersperre (Modul Sicherheit, Dialog Ländersperre) – IPv4/IPv6 einem Land zuordnen, Hinweise, nur für Administratoren. |
| `test_geraete.py` | plattform | Vertraute Geräte: Ein Browser, auf dem sich ein Zugang schon erfolgreich angemeldet hat, kommt auch während einer fremd ausgelösten Kontosperre mit dem richtigen Passwort durch (Mitarbeiter mit und ohne Zwei-Faktor, … |
| `test_hausmeister.py` | hausmeister | Modul Hausmeister (app/module/hausmeister/, Oberfläche hausmeister.intern, Auftrag des Inhabers 28.12.2026) |
| `test_herkunft.py` | plattform | Herkunftsprüfung im API-Einstieg (GR-109, lib/herkunft.php): nur Anfragen von der eigenen Seite. `Sec-Fetch-Site` same-site/cross-site → 403 (auch von Nachbar-Subdomains wie test.angebot-stafl.de); bei Anfragen außer … |
| `test_hist.py` | angebot | Testgruppe hist: Preisverlauf – Import alter Angebotslisten, Zeiträume, Datendialog; Frühere Wochen ansehen (KW wechseln, Angebot wählen, Quelle Wochenablage/Veröffentlichung/Version/Preisverlauf, Rechte); … |
| `test_hr.py` | hr | HR · Urlaubsverwaltung (Modul hr, Oberfläche hr.intern unter /module/hr/). |
| `test_hr_geburtstag.py` | hr | HR · Geburtstage (Inhaber 10.12.2026, app/api/module/hr/geburtstag.php). |
| `test_hr_uebersicht.py` | hr | HR · Urlaubsübersicht aller Mitarbeiter (Recht hr.uebersicht, Personalstelle hr.verwalten sieht sie auch). |
| `test_importzentrale.py` | verwaltung | Importzentrale (Verwaltung → Import, Roadmap 10b): eine Stelle für alle Importe mit einheitlichem Ablauf (Importart → Datei → Vorschau neu/geändert/entfällt/Fehler je Zeile → Übernahme → Ergebnis und Protokoll). |
| `test_integritaet.py` | plattform | Dateiprüfung (Sicherheit → Dateiprüfung) |
| `test_kunden.py` | verwaltung | Kunden: Stammdaten, Freischaltung von Angeboten, Kunden-Anmeldung auf der Angebotsseite. |
| `test_kunden_mail.py` | angebot | E-Mail an Kunden: Einladung mit Einmal-Link, Passwort-Link, Angebotslink, Wochenversand, Testmail. |
| `test_kundengruppen.py` | verwaltung | Stammdaten: Navigation (Artikel, Kunden, Kundengruppen), Kundengruppen per CSV (Windows-1252/UTF-8) importieren, bearbeiten, Rechte, Zuordnung im Kunden, Protokoll. |
| `test_kundenimport.py` | verwaltung | Stammdaten → Angebote mit Kundengruppen (Freischaltung über die Gruppe), Import der Kundenstammdaten aus der Warenwirtschaft (CSV, alle Spalten, Aktiv-Regel 18 Monate) und Passwort-Auswahl im Kunden-Dialog. |
| `test_leergut.py` | leergut | Leergut (Modul leergut, Oberfläche leergut.intern unter /module/leergut/) – Leergutkonten und Abstimmung. |
| `test_legal_pages.py` | angebot | Öffentlich erreichbar, Navigation ohne JavaScript und mobile Darstellung. |
| `test_lernen.py` | lernen | Modul Lernen (app/module/lernen/, Oberfläche lernen.intern auf dem Host des Dashboards, Auftrag des Inhabers 29.12.2026 |
| `test_lernen_spielen.py` | lernen | Modul Lernen: jede gespeicherte Übung auf der Lernseite durchspielen (GR-112), am PC von Hand und am Handy mit „Zeig es mir“. |
| `test_lernen_uebungen.py` | lernen | Modul Lernen: jede Übung einmal auf der echten Anwendung (GR-112, Auftrag des Inhabers 29.12.2026 |
| `test_lieferanten.py` | verwaltung | Stammdaten → Lieferanten und Versandarten (Wunsch des Inhabers 06.11.2026): vollständiger Lieferanten-Export der Warenwirtschaft (alle Spalten, Name darf fehlen, Umsätze nur für Bearbeiter), Versandarten (Nummer, … |
| `test_mail_intern.py` | plattform | Postfach für interne E-Mails (z. |
| `test_marketing.py` | marketing | Marketing · Redaktionsplan (Modul marketing, Oberfläche marketing.intern unter /module/marketing/). |
| `test_master.py` | verwaltung | Testgruppe master: Artikelstammdaten und Bezeichnungsregeln (Fleischart, Herkunft, Zustand, VK-Gruppe); nach 409 (Import, „Als Stammdaten speichern“) keine Erfolgsmeldung; Pop-up mit VK-Gruppe außerhalb der Liste … |
| `test_mhd_mail.py` | plattform | Bestand → „MHD an Verkauf“: die MHD-Liste (Suche „MHD“: kürzestes MHD bis heute + 14 Tage) per E-Mail an die Empfänger der Benachrichtigung „MHD-Liste an den Verkauf“ – Bild der Liste eingebettet (cid), Excel-Datei … |
| `test_modul_wartung.py` | plattform | Wartung je Oberfläche (GR-107) |
| `test_module_status.py` | plattform | Modulzustand zur Laufzeit (GR-102) |
| `test_modulverwaltung.py` | plattform | Modulverwaltung (Roadmap 5, GR-102) |
| `test_notfall.py` | sicherheit | Notfallmodus (Modul Sicherheit, lib/notfall.php, docs/plattform/modul-sicherheit.md). |
| `test_nutzer_anlegen.py` | plattform | Verwaltung → Nutzer anlegen |
| `test_oidc_dashboard.py` | plattform | Dashboard-Host (dashboard-stafl.de): nur Grundaktionen (lib/herkunft.php, host_nur_grundaktionen, GR-109). |
| `test_oidc_kern.py` | plattform | Zentrale Anmeldung – Verhalten der Anwendung ohne Keycloak (lib/oidc.php, GR-110). |
| `test_order_management.py` | angebot | Testgruppe order_management |
| `test_order_management_ui.py` | angebot | Artikelnummer als normale Tabellenzelle (Klasse „mono“ ist in app.css das runde Kategorie-Monogramm) |
| `test_order_outbox.py` | angebot | Testgruppe order_outbox: dauerhafte Versandaufträge für Bestellwunsch-Mails – Teilfehler, SMTP-Ausfall, Sperren, Neuversand. |
| `test_order_outbox_ui.py` | angebot | Testgruppe order_outbox_ui |
| `test_p0.py` | angebot | Testgruppe p0: Ersteinrichtung gesperrt (leeres System, WA_INSTALLED, kaputte Nutzerdatei – kein Übernehmen), CSV-Formel-Schutz im Protokoll, Sicherungs- und Bereitstellungsanzeige (Sicherheit → System) und … |
| `test_passkeys.py` | plattform | Passkeys (WebAuthn) für Mitarbeiter-Zugänge. |
| `test_passwortpruefung.py` | plattform | Datenleck-Prüfung der Passwörter („Pwned Passwords“, nachgebauter Dienst auf AUX_PORT): standardmäßig aus; eingeschaltet werden betroffene Passwörter beim Festlegen abgelehnt (Mitarbeiter, Kunden), bestehende bei der … |
| `test_postausgang.py` | plattform | Testgruppe postausgang |
| `test_preisaenderung.py` | angebot | Angebot „mit Preisänderung“ (Inhaber 20.11.2026): je Artikel die Veränderung zur Vorwoche (▼ günstiger, ▲ teurer, neu) als Zusatzfunktion – auf der Angebotsseite und im Druck nur mit ?vergleich=vorwoche bzw. … |
| `test_protokoll.py` | plattform | Aufbewahrung und Grenzen des Aktivitätsprotokolls (lib/protokoll.php, PROTOKOLL_MONATE = 6; Inhaber 25.10.2026). |
| `test_qs.py` | qs | Qualitätssicherung (Modul qs, Oberfläche qs.intern unter /module/qs/) – QM-System |
| `test_qs_ablage.py` | qs | Qualitätssicherung – Dokumentenablage (QM-System Bauabschnitt 2) |
| `test_qs_bericht.py` | qs | Qualitätssicherung – Audit-Bericht (app/api/module/qs/bericht.php, Aktionen qs_bericht und qs_bericht_excel, Reiter „Audit“). |
| `test_qs_eingang.py` | qs | QM-System – Eingang (Dateien ohne Ziel, Dokument qs-ablage mit ziel „eingang“, module/qs/ablage.php). |
| `test_qs_import.py` | qs | QM-System – Ordner-Import (qs_sammel_plan, qs_import_eintragen, module/qs/ablage.php) und Ordnerbaum (qs_archiv, qs_archiv_zip). |
| `test_qs_kapitel15.py` | qs | QM-System – Kapitel 1.5 „Mitarbeiter“ samt Unterkapiteln 1.5.x (personenbezogene Unterlagen, Entscheidung des Inhabers 16.11.2026): alles daraus sieht nur, wer „bearbeiten“ darf (qs_sichtbar, qs_dok_sichtbar in … |
| `test_qs_organigramm.py` | qs | Qualitätssicherung – Organigramm im QM-System (app/api/module/qs/organigramm.php, Aktionen qs_organigramm_save und qs_organigramm_vorschau, Oberfläche app/module/qs/organigramm.js). |
| `test_qs_verfahren.py` | qs | Qualitätssicherung – Verfahrensdokumentation nach GoBD (app/api/module/qs/verfahren.php und verfahren-export.php, Aktionen qs_verfahren*, Reiter „Verfahrensdoku“ in app/module/qs/verfahren.js). |
| `test_qs_vorlagen.py` | qs | Qualitätssicherung – Vorlagen und Nummernstruktur (QM-System Bauabschnitt 3, app/api/module/qs/vorlagen.php). |
| `test_rechte.py` | plattform | Nutzerrechte: Rechte je Rolle (einstellbar) und Ausnahmen je Nutzer (erlauben/verbieten). |
| `test_restposten.py` | angebot | Empfehlung (früher „Sonderpreis“): mit Preis Sonderposten (kurzes MHD, solange der Vorrat reicht), ohne Preis nur hervorgehoben; neu gesetzt nur im bearbeiteten Angebot. |
| `test_revert.py` | angebot | sauberer Ausgangspunkt: einmal veröffentlichen |
| `test_rewe.py` | rewe | REWE (Modul rewe, Oberfläche rewe.intern unter /module/rewe/) – Vordisposition Dry Aged für REWE-Märkte. |
| `test_rewe_feiertag.py` | rewe | REWE: Bestellschluss an Feiertagen (Inhaber 29.12.2026). |
| `test_rollen.py` | plattform | Rollen und Rechte: eigene Rollen (anlegen, umbenennen, kopieren, löschen), Modulzugang „<modul>.zugang“ je Rolle, mehrere Rollen je Mitarbeiter, Standardrollen unverändert, Durchsetzung auf dem Server (GR-103), … |
| `test_rollen_host.py` | plattform | Modulzugang je Host: der Testserver meldet sich wie bestand.dashboard-stafl.de (WA_OBERFLAECHE=bestand.intern). |
| `test_schutz.py` | plattform | Schutzzentrale (Verwaltung → Schutz) |
| `test_security.py` | plattform | Testgruppe security: Zwei-Faktor-Anmeldung, Wiederherstellungscodes, Sitzungen, IP-Freigabe und Content-Security-Policy. |
| `test_server_ereignisse.py` | sicherheit | Server im Sicherheitszentrum (lib/server-lage.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §12) |
| `test_sicherheit_bereitschaft.py` | sicherheit | Bereitschaft im Modul Sicherheit (lib/bereitschaft.php, docs/plattform/modul-sicherheit.md §8). |
| `test_sicherheit_druck.py` | plattform | Sicherheit, Druck und Formatierung |
| `test_sicherheit_freigaben.py` | plattform | Freigegebene Sicherheitsänderungen |
| `test_sicherheit_it.py` | plattform | Sicherheit für IT-Administratoren |
| `test_sicherheit_modul.py` | sicherheit | Modul Sicherheit (Oberfläche sicherheit.intern unter /module/sicherheit/, docs/plattform/modul-sicherheit.md). |
| `test_sidenav.py` | angebot | Testgruppe sidenav: Navigation des Eingabebereichs, Sichtbarkeit je Rolle, Kopfzeile ohne Überlappung und Darstellung je Bildschirmbreite. |
| `test_sitzung_cookie.py` | plattform | Sitzungs-Cookie mit Präfix __Host- über HTTPS (GR-108, ADR-003 Befund B-1). |
| `test_sonderangebote.py` | angebot | Sonderangebote (Angebot → Sonderangebote, module/angebot/sonderangebote.php) |
| `test_stilllegung.py` | plattform | Alter Eingabebereich stillgelegt (WA_EIGENE_ANMELDUNG=aus, lib/oidc.php): auf dem Host ohne zentrale Anmeldung (angebot-stafl.de) gibt es keine Mitarbeiteranmeldung und keine Mitarbeiteraktionen mehr; die Kundenseite … |
| `test_stock.py` | bestand | Summen exakt (Dezimal) und kaufmännisch gerundet wie die Anzeige – Gleitkomma-Summen kippen sonst bei ,xx5 je nach Datum |
| `test_stock_overview.py` | bestand | Exakte Wochenpreise, separate erfasste Zugänge, Validierung, Rechte und Anzeige; Summenzeile über der Liste. |
| `test_storage.py` | plattform | Publication persists consistently; injected storage failures never report success. |
| `test_sys.py` | angebot | Setup |
| `test_testumgebung.py` | plattform | Testumgebung (WA_TESTUMGEBUNG=1) |
| `test_unterangebote.py` | angebot | Unterangebote (Inhaber 09.12.2026, module/angebot/unterangebot.php): ein Kundenangebot mit den Artikeln eines anderen Angebots (Basis), jeder Preis plus Aufschlag in €/kg. |
| `test_users.py` | plattform | Testgruppe users: Mitarbeiterzugänge – Rollen, serverseitige Rechte, Protokoll, Sperren und Zwei-Faktor-Pflicht je Nutzer. |
| `test_versand.py` | versand | Modul Versand (app/module/versand/, Oberfläche versand.intern, Auftrag des Inhabers 13.11.2026) |
| `test_vertreter.py` | verwaltung | Stammdaten → Vertreter (Liste aus der Warenwirtschaft) und die Felder „Vertreter“ und „Vertreter 2“ in den Kunden |
| `test_virenpruefung.py` | sicherheit | Virenprüfung hochgeladener Dateien (GR-113, app/api/lib/virenpruefung.php). |
| `test_vkgruppen.py` | verwaltung | Stammdaten → VK-Gruppen und Import der Artikelstammdaten (CSV-Export der Warenwirtschaft) |
| `test_wartung.py` | angebot | Wartungsmodus und erweiterte Übersicht im Eingabebereich. |
| `test_web_app.py` | angebot | Web-App (zum Home-Bildschirm) |
| `testdaten.py` | plattform | Erwartungswerte aus den erfundenen Testdaten (tests/fixtures) – statt fest eingetragener Zahlen. |
| `umgebung.py` | plattform | Gemeinsame Pfade für die Ende-zu-Ende-Tests (gesetzt vom Testlauf tests/run_e2e.py). |
| `versand_hilfe.py` | plattform | Hilfe für Tests des Eingabebereichs: veröffentlichen, seit das Veröffentlichen im Modul Versand liegt (13.11.2026). |

## `tests/lernen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `LIESMICH.md` | lernen | Übungen des Moduls Lernen |
| `aufzeichnen.py` | lernen | Spielt eine Übung auf der echten Anwendung durch und merkt sich alle Antworten des Servers (Gruppe lernen_uebungen). |
| `daten.py` | lernen | Erfundener Betrieb für die Übungen des Moduls Lernen |
| `spielen.py` | lernen | Spielt eine aufgezeichnete Übung auf der Seite des Moduls Lernen durch, wie ein Mitarbeiter (Gruppe lernen_spielen). |

## `tests/lernen/uebungen/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `angebot.toml` | lernen | Übungen zum Modul Angebot (Felder: tests/lernen/LIESMICH.md) |
| `bestand.toml` | lernen | Übungen zum Modul Bestand (Felder: tests/lernen/LIESMICH.md) |
| `containerimport.toml` | lernen | Übungen zum Modul Container-Import (Felder: tests/lernen/LIESMICH.md) |
| `controlling.toml` | lernen | Übungen zum Modul Controlling (Felder: tests/lernen/LIESMICH.md) |
| `crm.toml` | lernen | Übungen zum Modul CRM (Felder: tests/lernen/LIESMICH.md) |
| `dashboard.toml` | lernen | Übungen zum Dashboard (Felder: tests/lernen/LIESMICH.md) |
| `hausmeister.toml` | lernen | Übungen zum Modul Hausmeister (Felder: tests/lernen/LIESMICH.md) |
| `hr.toml` | lernen | Übungen zum Modul HR (Felder: tests/lernen/LIESMICH.md) |
| `import.toml` | lernen | Übungen zum Modul Import (Felder: tests/lernen/LIESMICH.md) |
| `leergut.toml` | lernen | Übungen zum Modul Leergut (Felder: tests/lernen/LIESMICH.md) |
| `marketing.toml` | lernen | Übungen zum Modul Marketing (Felder: tests/lernen/LIESMICH.md) |
| `qs.toml` | lernen | Übungen zum Modul Qualitätssicherung (Felder: tests/lernen/LIESMICH.md) |
| `rewe.toml` | lernen | Übungen zum Modul REWE (Felder: tests/lernen/LIESMICH.md) |
| `sicherheit.toml` | lernen | Übungen zum Modul Sicherheit (Felder: tests/lernen/LIESMICH.md) |
| `versand.toml` | lernen | Übungen zum Modul Versand (Felder: tests/lernen/LIESMICH.md) |
| `verwaltung.toml` | lernen | Übungen zum Modul Verwaltung (Felder: tests/lernen/LIESMICH.md) |

## `tests/oidc/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `Caddyfile` | plattform | Testumgebung „Anmeldung über Keycloak“ (nur CI und lokal, GR-111) – bildet die Produktion nach |
| `LIESMICH.md` | plattform | Anmeldung über Keycloak – Testumgebung (Roadmap 7b) |
| `apache.conf` | plattform | Testumgebung „Anmeldung über Keycloak“ (Roadmap 7b, nur CI und lokal – GR-111). |
| `kcadm-stueckweise.sh` | plattform | Test: kcadm wie über „docker compose exec“ – die Ausgabe kommt in kleinen Stücken. |
| `postfach.py` | plattform | Kleiner Test-Mailserver für die Keycloak-Prüfungen (nimmt Nachrichten an, hält sie im Speicher). |
| `test_oidc.py` | plattform | Anmeldung über Keycloak (Roadmap 7b, ADR-003, GR-108/GR-110) – Prüfungen gegen die Testumgebung aus umgebung.sh. |
| `umgebung.sh` | plattform | Testumgebung „Anmeldung über Keycloak“ (Roadmap 7b, ADR-003) – nur CI und lokal, nie auf dem Server (GR-111). bash tests/oidc/umgebung.sh start # PostgreSQL, Keycloak (Realm „mitarbeiter“), Caddy (TLS), Apache + … |

## `tests/regeln/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `test_regeln.py` | plattform | Tests für werkzeuge/regeln.py: das echte Regelwerk ist stimmig, und typische Verstöße werden erkannt. |

## `tests/unit/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `adressen.php` | plattform | Hilfsskript für tests/unit/test_adressen.py |
| `bestand_parser.test.js` | bestand | Unit-Test: Der Bestands-Parser der App (stock-core.js) liefert für die Test-Bestandsliste exakt dieselben Summen wie die unabhängige Referenzauswertung (tests/fixtures/bestand/master_stock.json). |
| `ci_kalkulation.php` | containerimport | Hilfsskript für tests/unit/test_ci_kalkulation.py |
| `dateiablage.php` | plattform | Reine Funktionen und Tabellen der Dateiablage (app/api/lib/dateiablage.php) ohne Server |
| `dateiablage_zip.php` | plattform | Hilfsskript für tests/unit/test_dateiablage_zip.py zu app/api/lib/dateiablage.php. |
| `hr_geburtstag.php` | hr | Einheitentest: Fälligkeit der Geburtstagsmails (app/api/module/hr/geburtstag.php, hr_geburtstag_faellig) ohne Server. |
| `landmark.php` | plattform | Hilfsskript für tests/unit/test_landmark.py |
| `merge.test.js` | angebot | Unit-Test: Drei-Wege-Abgleich beim gemeinsamen Bearbeiten des Entwurfs (OfferCore.mergeModels) und Aufbau nach Angebotskategorien mit eigener Gruppe je Angebot (OfferCore.nachKategorien). |
| `rewe_bestellschluss.php` | rewe | Einheitentest: Bestellschluss der REWE-Wochenabfrage an Feiertagen (rw_schlusstag, rw_kw_abschluss, rw_schluss_text in app/api/module/rewe/rewe.php) ohne Server. |
| `speicher_gemerkt.php` | plattform | Gemerktes Lesen der Speicherschicht (store_read_gemerkt in app/api/storage.php), ohne Server, in der Speicherart des Datenordners (Dateien oder SQLite – tests/unit/test_speicher_gemerkt.py prüft beide): innerhalb … |
| `stock_prices.php` | bestand | Isolated calendar/history selection tests, no server or production storage. |
| `stock_prices.test.js` | bestand | Unit-Test: Preisvergleich, Wochenpreise und Summenzeile der Bestandsliste (StockCore aus app/assets/stock-core.js). |
| `test_adressen.py` | plattform | Adressverzeichnis der CRM-Karte |
| `test_apt_vorrat.py` | plattform | Paketvorrat der CI (.github/scripts/apt_vorrat.py) mit nachgebautem apt-cache. python3 tests/unit/test_apt_vorrat.py Prüft: nur Pakete mit passender SHA-256 aus der (signierten) Paketliste werden übernommen; … |
| `test_ci_kalkulation.py` | containerimport | Rechenkern der Kalkulation je Container (app/api/module/containerimport/kalkulation.php) gegen von Hand nachgerechnete Erwartungen – jede Formel einzeln, mit erfundenen Zahlen (GR-007). |
| `test_ci_nachweis.py` | plattform | Nachweis „schon im Pull Request vollständig geprüft“ (.github/scripts/ci_nachweis.py) mit nachgebauter GitHub-API. python3 tests/unit/test_ci_nachweis.py Prüft |
| `test_dateiablage_zip.py` | plattform | ZIP-Export der Dateiablage (app/api/lib/dateiablage.php, ablage_zip_senden) über die Grenzen des klassischen ZIP-Formats: kleines Archiv ohne Zip64-Felder; Versatz über 4 GB (18 Dateien zu 250 MB, als Lücken-Dateien … |
| `test_doku.py` | plattform | Werkzeug der Entwickler-Dokumentation (werkzeuge/doku.py) |
| `test_eudr_geodatenkatalog.py` | containerimport | Geodaten-Katalog des Container-Imports (werkzeuge/eudr_geodatenkatalog.py) – ohne Netz, mit einer kleinen erfundenen Tabelle im Aufbau der Metadatenbank GEOS-EUDR (tests/fixtures/containerimport/geodatenkatalog/). … |
| `test_images_aktualisieren.py` | plattform | Sicherheitsupdates der Container-Images (werkzeuge/images_aktualisieren.py) – ohne Netz, mit Digests aus einer Datei. python3 tests/unit/test_images_aktualisieren.py Prüft an einer Kopie der echten Dateien |
| `test_landmark.py` | plattform | LandMark-Abgleich im Container-Import |
| `test_run_e2e_teile.py` | plattform | Aufteilung der E2E-Testgruppen auf CI-Aufträge (tests/run_e2e.py |
| `test_speicher_gemerkt.py` | plattform | Gemerktes Lesen der Speicherschicht in beiden Speicherarten: tests/unit/speicher_gemerkt.php einmal mit Dateien und einmal mit SQLite (leerer Datenordner, mit deploy/datenbank.py migrate --offline umgestellt). |
| `test_struktur.py` | plattform | Tests für werkzeuge/struktur.py (GR-114). |

## `werkzeuge/`

| Datei | Modul | Inhalt |
| --- | --- | --- |
| `asset_versionen.py` | plattform | Einbindungen der Skripte und Stylesheets in den HTML-Seiten unter app/ und dashboard/ prüfen. |
| `doku.py` | plattform | Nachschlageteil der Entwickler-Dokumentation aus dem Code erzeugen und prüfen (nur Python-Standardbibliothek). python3 werkzeuge/doku.py erzeugen docs/entwickler/referenz/*.md neu schreiben python3 werkzeuge/doku.py … |
| `eudr_geodatenkatalog.py` | containerimport | Übernimmt eine Fassung der offenen Metadatenbank GEOS-EUDR (Thünen-Institut, MIT-Lizenz) in den Geodaten-Katalog des Container-Imports (app/api/module/containerimport/geodatenkatalog.json). |
| `images_aktualisieren.py` | plattform | Sicherheitsupdates der Container-Images: festgelegte Digests auf den neuesten Stand derselben Fassung bringen. |
| `integritaet.py` | plattform | Prüfliste der Dateiprüfung (app/api/lib/integritaet-liste.php): prüfen, dass sie NICHT im Repository steht. |
| `ip_adressen.py` | plattform | Echte öffentliche IPv4-Adressen im Repository finden (GR-007, AGENTS.md Regel 5). |
| `karte_auszug.py` | plattform | Kleiner Ausschnitt aus einer Protomaps-Basiskarte (PMTiles, OpenStreetMap-Daten, ODbL) – für Testdaten und lokale Vorschau der Detailkarte. |
| `karte_bauen.py` | verwaltung | Baut die Landkarte für die Auswertung (app/assets/karte.json) aus Natural Earth (gemeinfrei), weitergegeben als TopoJSON im npm-Paket „world-atlas“ (ISC). |
| `karte_stil.mjs` | plattform | – |
| `lernen.py` | plattform | Übungen des Moduls Lernen (GR-112): lesen, prüfen, neu aufzeichnen. python3 werkzeuge/lernen.py pruefen # Quellen, Rechte, Abdeckung und erzeugte Dateien (Teil von regeln.py pruefen) python3 werkzeuge/lernen.py … |
| `lokal.py` | plattform | Lokaler Entwicklungsserver mit Testdaten – wie ein Testserver der E2E-Suite, aber zum Ausprobieren im Browser. python3 werkzeuge/lokal.py http://127.0.0.1:8080 mit Testdaten (tests/fixtures/data-seed) python3 … |
| `nielsen_gebiete.py` | plattform | Nielsen-Gebiete für die CRM-Karte (app/module/crm/nielsen.json) aus den Bundesländern von Natural Earth erzeugen. |
| `qs_ablage_leser.py` | plattform | QM-System: „dateien“ an Ordnern und externen Dokumenten nur in den vier Lesern von app/api/module/qs/ablage.php lesen. |
| `realm_produktion.py` | plattform | Realm „mitarbeiter“ für den Betrieb aus dem geprüften Test-Realm erzeugen (eine Quelle, kein Auseinanderlaufen). python3 werkzeuge/realm_produktion.py # schreibt deploy/anmeldung/realm-mitarbeiter.json python3 … |
| `regeln.py` | plattform | Regelwerk der STAFL-Plattform prüfen und Änderungsfolgen ermitteln (nur Python-Standardbibliothek). python3 werkzeuge/regeln.py pruefen Alle Prüfungen (CI); Ausgang 1 bei Fehlern python3 werkzeuge/regeln.py betroffen … |
| `struktur.py` | plattform | Findet Werte im Code, die in Stammdaten oder zentrale Einstellungen gehören könnten. struktur.py suchen --ziel . |
| `testdaten_erzeugen.py` | plattform | Erzeugt Preise, Mengen und Termine der Testdaten unter tests/fixtures frei erfunden – ohne jeden Bezug zu echten Werten (GR-007). python3 werkzeuge/testdaten_erzeugen.py [--ordner tests/fixtures] Das Skript liest von … |
