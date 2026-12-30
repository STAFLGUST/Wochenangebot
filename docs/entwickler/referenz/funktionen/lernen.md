# Funktionen: Lernen (`lernen`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

9 Dateien, 83 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/module/lernen/lernen.php`

_STAFL-Plattform · Modul Lernen (Auftrag des Inhabers 29.12.2026): geführte Übungen an den echten Seiten der Anwendungen mit erfundenen Daten (Oberfläche lernen.intern auf dem Host des Dashboards, Aktionen in …_

- `ln_verzeichnis()` – Liefert alle Übungen: Kennung => {modul, titel, ziel, minuten, rechte, nurAdmin, handy, pc, fassung}
- `ln_module(uebungen)` – Liefert Name und Symbol der Anwendungen, zu denen es Übungen gibt, in der Reihenfolge der Seitenleiste
- `ln_uebungen_fuer(u, rollen)` – Liefert die Übungen zu Anwendungen und Rechten, die der Mitarbeiter hat.
- `ln_stand()`
- `ln_abschluesse(uebungen, stand)` – Liefert je Übung, wann sie geschafft wurde und ob das noch der heutige Ablauf ist (null = noch nicht geschafft)
- `ln_geschafft(me, id)` – Vermerkt eine geschaffte Übung am eigenen Stand
- `ln_fortschritt()` – Liefert den Fortschritt aller Mitarbeiter mit Anmeldung, auch derer, die noch nichts geübt haben

## `app/module/lernen/lernen.js`

_STAFL-Plattform · Modul Lernen – Übersicht der Übungen, Ablauf einer Übung und Fortschritt der Mitarbeiter (Auftrag des Inhabers 29.12.2026)._

- `api(action, body)`
- `toast(text)`

**Bausteine**

**Meine Übungen**

- `uebungenZeigen()`
- `zeile(id)`
- `blickLaden(id)` – Kleiner Blick in die nächste Übung: das echte Fenster, verkleinert und ohne Bedienung – ein Bild würde veralten
- `fenster(id)`

**Fortschritt der Mitarbeiter**

- `fortschrittZeigen()`
- `teamZeichnen()`
- `personZeigen(id)`

**Ablauf einer Übung**

- `oeffnen(id)`
- `schliessen()`
- `geschafftMelden(id)`
- `naechster()`
- `knoepfe(s)`
- `ende()`
- `zeichnen()`
- `masse()` – Fenster: am PC in voller Breite oder als Handy, bei wenig Platz verkleinert; schmal füllt es den Bildschirm
- `licht()`
- `karteLegen()` – Die Karte liegt dort, wo das Ziel nicht ist

**Ereignisse**

- `zeigen()`

## `app/module/lernen/uebung.js`

_STAFL-Plattform · Modul Lernen – Übungsschicht: läuft im Fenster einer Übung vor den Skripten der echten Modulseite (fenster.js)._

- `speicher(start)`

**Zeit**

**Anfragen**

- `antwort(e)`
- `abgleich(alt, neu)`
- `gelesen(aktion, q)` – Lesen: die letzte Antwort zu genau dieser Adresse, die zum Stand passt – sonst irgendeine Antwort dieser Aktion
- `gesendet(aktion, body)`
- `bild(adresse)`

**Führung**

- `erledigt(n)`
- `abschliessen(n)`
- `hinholen(e)`
- `takt()`
- `vorfuehren()`

## `tests/e2e/test_lernen.py`

_Modul Lernen (app/module/lernen/, Oberfläche lernen.intern auf dem Host des Dashboards, Auftrag des Inhabers 29.12.2026_

- `check(n, c, i)`
- `dokument()`

**Register und Host**

**Mitarbeiter**

- `login(user)`

**Rechte**

**Abschluss**

**Fortschritt aller**

**Oberfläche**

- `seite(user, ziel, handy, schema, warte)`

## `tests/e2e/test_lernen_spielen.py`

_Modul Lernen: jede gespeicherte Übung auf der Lernseite durchspielen (GR-112), am PC von Hand und am Handy mit „Zeig es mir“._

- `mit_csp(route)`
- `teil(auftraege)` – Spielt mehrere Übungen in eigenen Browsern und liefert je Übung (Text, Fehler oder None).
- `noetig(u, browser, lauf)` – Am Handy nur, was es dort gibt; Safari am Mac nur, was es am iPhone nicht gibt.

## `tests/e2e/test_lernen_uebungen.py`

_Modul Lernen: jede Übung einmal auf der echten Anwendung (GR-112, Auftrag des Inhabers 29.12.2026_

- `check(n, c, i)`
- `ordner()`
- `sichern()`
- `zuruecksetzen()` – Stellt den Betrieb wieder her: Jede Übung beginnt mit denselben Daten.

## `tests/lernen/aufzeichnen.py`

_Spielt eine Übung auf der echten Anwendung durch und merkt sich alle Antworten des Servers (Gruppe lernen_uebungen)._

- `anmelden(kontext, basis, benutzer, passwort)`
- `aufzeichnen(browser, basis, u, passwort, versatz_ms, alt, fotos)` – Spielt die Übung u durch und liefert ihre Antworten. versatz_ms: Uhr des Testservers minus eigene Uhr · alt: gespeicherte Aufzeichnung; ihre Anfragen wartet …
- `weiter(route)`
- `beantworten(route)`
- `ruhe(seite, netz, still)` – Wartet, bis keine Anfrage mehr läuft und still Sekunden lang keine neue kam. netz: laufende Anfragen und Zeitpunkt der letzten Antwort.

**Vergleich**

- `form(x)` – Liefert den Aufbau eines Werts: Felder und Arten, ohne die Werte selbst.
- `vereinen(a, b)`
- `unterschied(a, b, wo)` – Liefert die erste Abweichung der Form a (heute) von b (Aufzeichnung) als Text oder None.
- `je_aktion(d)`
- `vergleichen(alt, neu)` – Liefert die erste Abweichung zwischen gespeicherter und frischer Aufzeichnung oder None.

## `tests/lernen/daten.py`

_Erfundener Betrieb für die Übungen des Moduls Lernen_

- `tag(plus)`
- `dokument(name)`
- `__init__()`
- `__call__(wer, aktion, daten)`
- `_ja(wer, aktion, code, r)`
- `anlegen()` – Legt den ganzen Betrieb auf einem frischen Testserver an.
- `mitarbeiter(b)`
- `kunden(b)`
- `angebot(b)` – Veröffentlicht Vorwoche und Woche, legt das Kundenangebot „Gastronomie Nord“ an und beginnt den Entwurf für die nächste Woche.
- `bestand(b, zufall)` – Lädt drei Bestandslisten hoch, die letzte von heute.
- `umsatz(b, zufall)` – Schreibt Umsätze seit Januar 2026 im Format des Imports (app/api/module/controlling).
- `crm(b)`
- `vorgaenge(b)` – Gibt zwei Kunden einen Zugang und lässt sie über das Portal bestellen.
- `hr(b)`
- `marketing(b)`
- `leergut(b)`
- `rewe(b)`
- `qs(b)`
- `container(b)`
- `hausmeister(b)`
- `foto(wer, name)`
- `neu(wer, titel, ort, eile, text, bild)`

## `tests/lernen/spielen.py`

_Spielt eine aufgezeichnete Übung auf der Seite des Moduls Lernen durch, wie ein Mitarbeiter (Gruppe lernen_spielen)._

- `spielen(seite, basis, u, von_hand, fotos, finger)` – Spielt die Übung u durch und liefert None oder den Fehler. von_hand: selbst klicken und tippen statt „Zeig es mir“ · finger: antippen statt klicken
- `anfrage(a)`
