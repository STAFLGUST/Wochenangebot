# Funktionen: Sicherheit (`sicherheit`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

10 Dateien, 160 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/aktionen/sicherheit.php`

_Aktionen des Moduls Sicherheit (Oberfläche sicherheit.intern, sicherheit.dashboard-stafl.de; docs/plattform/modul-sicherheit.md)_

- `sicherheit_rechte(u)` – Rechte im Modul für die Oberfläche (Anzeige; geprüft wird je Aktion)

## `app/module/sicherheit/abwehr.js`

_STAFL-Plattform · Sicherheit – Reiter „Abwehr“ (Abwehrzentrale, app/api/lib/abwehr.php und abwehr-waechter.php)_

- `stufeHtml()`
- `zeichnen()`
- `laden()`
- `stufeDialog()`
- `merkmalDialog(m)`

## `app/module/sicherheit/sicherheit.js`

_STAFL-Plattform · Sicherheit (Modul sicherheit, Oberfläche sicherheit.intern; docs/plattform/modul-sicherheit.md) Reiter_

**Schnittstelle**

- `api(action, {…})`
- `aufruf(action, opts, merken)` – Aufruf mit Bestätigung: Passwort im Dialog (Testserver, alter Eingabebereich) bzw. erneute Anmeldung bei Keycloak. merken: Entwurf, der nach dem Rücksprung …

**Hinweise, Dialog**

- `toast(text, fehler)`
- `dialog(html, {…})` – Dialog öffnen bzw. Inhalt ersetzen (nächster Schritt); Fokus auf das erste Eingabefeld bzw. den Hauptknopf
- `dialogZu()`
- `lauf(b, fn)` – Knopf während eines Vorgangs sperren; Fehler im Dialog bzw. als Hinweis zeigen
- `frage(titel, text, ja, gefahr)` – Rückfrage im Dialog (ersetzt dessen Inhalt; kein zweiter Dialog)
- `passwortBestaetigen()` – Passwortbestätigung (Testserver/alter Eingabebereich) im selben Dialog: Ist ein Formular offen, legt sich der Schritt darüber und das Formular bleibt mit …
- `herunterladen(name, inhalt, typ)`

**Rahmen: Anmeldung, Fehler, Reiter, Notfallband**

- `zeigeAnmeldung()`
- `fehler(t)`
- `zeigeTab(t)`
- `notfallBand()`
- `probeBand()` – Offener Probealarm (Übung): Band in allen Reitern, bis man ihn als „gesehen“ bestätigt
- `lageLaden()`

**gemeinsame Bausteine**

- `tabellenBeschriften()` – Handy: Tabellen erscheinen als Karten (sicherheit.css, .karten) – jede Zelle trägt dafür ihren Spaltenkopf
- `sicherungKarte(b, ziel)`
- `bereitstellungKarte(r, ziel)`
- `verlaufSvg(tl)`
- `evDialog(e)`

**Lagebild**

- `lageTab()`
- `berichtBlock()` – Wochenbericht: Versand, Empfänger, letzter Versand; Ansehen im Dialog (wie die E-Mail)
- `bereitBlock()` – Bereitschaft: letzter Probealarm, Leitfaden und Ansprechpartner
- `berichtDialog()`
- `gesamt()`
- `abwehrHtml(L, K)` – Abwehr der letzten 24 Stunden: Angriffsmuster, abgewiesene Anfragen, gesperrte Adressen und Verlauf je Stunde
- `konsoleHtml()` – Notfall-Konsole im Lagebild: Zustand, Auslösen (Recht), Probealarm, Leitfaden, letzte Übung
- `browserPruefungen()` – Prüfungen aus Sicht des Browsers: Sicherheits-Header, gesperrte Ordner, Uhrzeit
- `cfKnopf()` – Konfigurationsprüfung: standardmäßig nur Hinweise und Kritisches, „Alle anzeigen“ blendet die erfüllten Prüfungen ein
- `topIpDialog(x)`

**Notfall**

- `notfallTab()`
- `laufzeit(seit)` – Laufzeit des Notfalls (Std:Min:Sek), jede Sekunde neu – nur solange der Reiter Notfall sichtbar ist
- `laufzeitStarten()`

**Leitfaden für den Ernstfall (im Notfall abhakbar)**

- `leitfadenHtml()`
- `leitfadenNeu(fokus)`
- `leitfadenDialog()`

**Probealarm (Übung ohne Wirkung)**

- `probenHtml()`
- `probeDialog()`
- `probeErgebnis(p, neu)`
- `dauerText(a, b)`
- `notfallVerlaufDialog(v)`
- `notfallAuslosen(entwurf)` – Auslösen in Schritten: 1 Wirkung → 2 Grund, Optionen, Bestätigungswort → 3 Bestätigung (Passwort bzw. erneute Anmeldung)
- `haltenStart(k)`
- `haltenStopp()`
- `entwurfFortsetzen()`
- `notfallBeenden()`

**Firewall & Sperren**

- `fwLaden(mitSec)`
- `firewallTab()`
- `fwZeichnen()`
- `fwLive()`
- `fwUebernehmen(r)`
- `fwSperrDialog(ip, grund)`
- `fwEinstellungen()`

**Anmeldung & Sitzungen**

- `sitzungenTab()`

**Dateiprüfung**

- `dateiTab(lauf_)`
- `befundDialog(x)`

**Ereignisse**

- `ereignisseTab()`
- `exportDialog()`

**Einstellungen & Vorlagen**

- `einstellungenTab()`
- `einstZeichnen()`
- `berichtEinstellen()`
- `vorschauTabelle(zeilen)` – Vergleichstabelle „jetzt/danach“ – für Vorlagen und für den Import aus einer Datei
- `vorlageDialog(k)`
- `importDialog()`
- `secSpeichern(aenderung, text)` – Speichern der Einstellungen: immer vollständig (security_save erwartet alle Felder)
- `anmeldungDialog()`
- `virenDialog()`
- `ipDialog()`
- `geoDialog()` – Ländersperre mit Auswahl: Schnellauswahl nach Kontinent und Gruppe (ein Klick wählt alle, ein zweiter keines), Liste nach Kontinenten gegliedert, Suche nach …
- `geoListe()`
- `geoAuffrischen()`
- `bstDialog()`

**Konten: privilegierte und ungenutzte**

- `kontenTab()`
- `ungenutztHtml(U)`
- `deaktDialog(k)`
- `kontoDialog(k)`

**System: Betrieb, Wartung, Module und Freigaben, Diagnose (nur Administratoren)**

- `systemTab()`
- `systemKarten(d)`
- `systemWartung(d)`
- `syBereiche()`
- `systemModule()`
- `systemVerlauf(d)`
- `systemZeichnen()`
- `systemEntwurf()` – Entwurf nach der erneuten Anmeldung (Keycloak) wieder öffnen – mit Hinweis, dass nur noch gespeichert werden muss
- `sySpeichern(action, body, entwurf, text)`
- `kundenDialog(modus, werte, hinweis)` – Wartungsmodus der Angebotsseite (wartung_save): an, Hinweis ändern, aus
- `eingabeDialog(modus, werte, hinweis)` – Wartung des Eingabebereichs (modul_wartung_save, immer mit Bestätigung): starten bzw. planen, ändern, beenden
- `modulDialog(ziel, werte, hinweis)` – Freigabe und Tester eines Bereichs (modul_freigabe_save, modul_tester_save – getrennt gespeichert, je mit Bestätigung)
- `diagnose(k, knopf)`

**Start**

- `start()`

## `tests/e2e/test_abwehr.py`

_Abwehrzentrale (lib/abwehr.php, lib/abwehr-waechter.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §10)_

- `check(n, c, i)`
- `doc(name)`
- `roh(ip, query, ua, data, kopf)`
- `heute()`
- `tag()`
- `ereignisse(art, ip)`
- `gibt(art, ip, timeout)` – Das Ereignis entsteht erst nach der Antwort – darauf warten
- `abgelaufen(ip)` – Automatische Sperre als abgelaufen speichern (statt eine Stunde zu warten)
- `sperren(ip, ua, n, query)`
- `minuten(ip)`
- `lage_schreiben(lage)` – Lage samt der daraus abgeleiteten Stufe, wie abwehr_lage_aendern()
- `bewerten()` – Wächter sofort noch einmal laufen lassen (sonst höchstens einmal je Minute): Merker im Zwischenspeicher verwerfen

**Rechte**

**Sammeln**

**Flut: gebündelt, Angriffe bleiben stehen**

- `viele(art, ip)`

**Lernen: Wiederholungstäter**

**Lernen: Netz**

**Lernen: Programmkennung**

**Köder**

**Ausnahmen gelten immer**

**Wächter: Stufe**

**Wächter: Übliches und Fehlalarm**

**Hinweise auf Konten**

**Stufe von Hand, Ausschalten**

**Eine einzelne Adresse kann die Abwehr nicht umlenken**

**Gefälschte Einträge der Kundenseite**

- `protokoll_zahl()`

## `tests/e2e/test_abwehr_zentral.py`

_Zentrale Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php; docs/plattform/modul-sicherheit.md §11) gegen ein nachgebautes Keycloak auf AUX_PORT (Antworten in der Form von Keycloak 26.8.2)_

- `check(n, c, i)`
- `doc(name)`
- `antwort(st, j)`
- `do_POST()`
- `do_GET()`
- `log_message(*a)`
- `ereignis(typ, ip, name, fehler, vor, seite, **d)` – seite: über die Anmeldeseite (Keycloak nennt dann „code_id“), sonst über den Token-Endpunkt
- `abholen()` – Die Bremse (höchstens alle 20 Sekunden) verwerfen und die Prüfung vor der Anmeldeseite auslösen, wie Caddy es tut
- `protokoll()`

## `tests/e2e/test_notfall.py`

_Notfallmodus (Modul Sicherheit, lib/notfall.php, docs/plattform/modul-sicherheit.md)._

- `check(n, c, i)`
- `totp(secret)`
- `doc(name)`

## `tests/e2e/test_server_ereignisse.py`

_Server im Sicherheitszentrum (lib/server-lage.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §12)_

- `check(n, c, i)`
- `werkzeug(modus, eingabe)`
- `melden(*zeilen)`
- `doc(name)`
- `abwehr()`
- `karte()`
- `quelle(name)`
- `protokoll()`
- `liste(art)`
- `ereignisse()`

**Ohne Einrichtung**

**Gewöhnliche Meldung**

**Fluten**

**Container, Platte, Serverprüfung**

**Erraten, Uhr**

**Lücken**

**Erfundenes und Beschädigtes**

**Stumm, belegte Datenbank, ausschalten**

- `seite(w, h, dunkel)`
- `bild(a, name)`

## `tests/e2e/test_sicherheit_bereitschaft.py`

_Bereitschaft im Modul Sicherheit (lib/bereitschaft.php, docs/plattform/modul-sicherheit.md §8)._

- `check(n, c, i)`
- `doc(name)`
- `berlin()`
- `woche()`
- `ab7()` – Automatischer Wochenbericht frühestens ab 7 Uhr (Ortszeit des Servers).
- `sicherung_melden(**felder)` – ── Probealarm ──
- `anmelden(user, pw, ip, breite, thema, hoehe, hash_)`
- `tab(pg, t)`
- `dialog_zu(pg)`
- `breit_ok(pg)`

## `tests/e2e/test_sicherheit_modul.py`

_Modul Sicherheit (Oberfläche sicherheit.intern unter /module/sicherheit/, docs/plattform/modul-sicherheit.md)._

- `check(n, c, i)`
- `doc(name)`
- `anmelden(user, pw, ip, breite, thema, hoehe, ziel)`
- `tab(pg, t)`
- `dialog_zu(pg)`
- `halten(pg)` – Notfall auslösen: Knopf gedrückt halten, bis der Dialog „Notfallmodus ist aktiv“ zeigt (1,5 s), dann loslassen

## `tests/e2e/test_virenpruefung.py`

_Virenprüfung hochgeladener Dateien (GR-113, app/api/lib/virenpruefung.php)._

- `__init__()`
- `an()`
- `aus()`
- `_annehmen(sock)`
- `_antworten(c)`
- `pdf(text, groesse)`
- `senden(cli, aktion, name, inhalt, teil, **mehr)` – Datei in Teilen hochladen wie die Oberfläche → (Status, letzte Antwort)
- `vorfaelle(art)`

**Ohne Fund: gespeichert, der Scanner hat genau diese Datei gesehen**

**Fund: überall abgelehnt, nichts bleibt liegen**

**Meldung im Sicherheitszentrum und per E-Mail**

**Nicht vollständig prüfbar**

**Lange Prüfung hält niemanden auf**

**Scanner gestört: nichts wird ungeprüft gespeichert**

**Pflicht abschalten: nur Administrator, nur für den Ausfall**

**Diagnose und Überwachung**

- `ueberwachen(adresse)` – Ein Durchgang der Überwachung wie nach der Statusabfrage, ohne die Bremse von zehn Minuten

**Oberfläche**

- `oeffnen(user, pw, ziel, bereit, vp, schema)`
