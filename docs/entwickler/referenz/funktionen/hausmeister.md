# Funktionen: Hausmeister (`hausmeister`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

5 Dateien, 79 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/aktionen/hausmeister.php`

_Aktionen: Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Oberfläche hausmeister.intern, Daten und Regeln in app/api/module/hausmeister/hausmeister.php)._

- `hm_antwort(a, me, was)` – Protokoll und Antwort nach einer Änderung

## `app/api/module/hausmeister/hausmeister.php`

_STAFL-Plattform · Modul Hausmeister (Auftrag des Inhabers 28.12.2026)_

**Laden und Schreiben**

- `hm_doc()` – Felder einer späteren Fassung bleiben beim Schreiben erhalten (GR-006)
- `hm_schreiben(d)`
- `hm_einstellungen()`
- `hm_stelle(liste, id)`

**Eingaben**

- `hm_text(v, max, name, pflicht)` – Mehrzeiliger Text: Zeilenumbrüche bleiben, Steuerzeichen nicht.
- `hm_zeilentext(v, max, name)`
- `hm_angaben(b)` – Angaben einer Aufgabe (einstellen und ändern)

**Wer darf was**

- `hm_darf(a, me, wer)`
- `hm_schritt_fehler(a, me, schritt)` – Warum ein Schritt gerade nicht geht: [Meldung, HTTP-Status] oder null
- `hm_moeglich(a, me)`
- `hm_aenderbar(a, me)` – Angaben ändern: wer sie eingestellt hat, solange niemand angefangen hat; mit „verwalten“, solange sie zu tun ist
- `hm_holen(d, me, id)` – Aufgabe nach Kennung; fremde Aufgaben ohne „bearbeiten“ gibt es für den Aufrufer nicht (404)

**Sichten**

- `hm_fotos(verlauf)`
- `hm_letzter(a, passt)` – Letzter Eintrag im Verlauf, der $passt erfüllt, oder null
- `hm_zeile(a, me)` – Zeile einer Liste: ohne Verlauf, mit letztem Text und den Fotos für vorher und nachher
- `hm_voll(a, me)`
- `hm_zu_tun(d)` – Zu tun: nach Eile, dann mit Termin zuerst, dann die ältesten
- `hm_erledigte(d, suche)` – Erledigte, die zuletzt erledigten zuerst; mit Suche nach der Suchregel der Plattform
- `hm_meine(d, me)` – Eigene Meldungen: Rückfragen zuerst, dann was zu tun ist (neueste oben), dann die zuletzt erledigten
- `hm_start(me)`

**Fotos**

- `hm_foto_hochladen(me, b)` – Einen Upload annehmen; er bleibt liegen, bis hm_fotos_uebernehmen() ihn braucht.
- `hm_fotos_uebernehmen(me, v)` – Hochgeladene Fotos in die Ablage übernehmen: [{gross, klein}] mit den Kennungen der Uploads → [Foto]
- `hm_fotos_entfernen(fotos)` – Nur für Fotos, deren Aufgabe oder Vermerk nicht gespeichert wurde

**Schreiben**

- `hm_eintrag(me, was, text, fotos, grund)` – Eintrag für den Verlauf; leere Angaben entfallen
- `hm_aendern(fotos, fn)` – Aufgaben unter der Sperre ändern: $fn(&$d) liefert die Aufgabe oder [Meldung, Status], wenn sich der Stand inzwischen geändert hat.
- `hm_einstellen(me, b)` – Neue Aufgabe. schluessel: Kennung des ausgefüllten Formulars – kommt sie ein zweites Mal (Netz abgebrochen, doppelt getippt), ist es dieselbe Aufgabe.
- `hm_schritt(me, b)` – Einen Schritt aus HM_SCHRITTE gehen
- `hm_angaben_aendern(me, b)` – Angaben ändern; im Verlauf steht, welche. r: Fassung, die der Nutzer vor sich hatte
- `hm_orte_speichern(b)` – Orte ersetzen: Reihenfolge wie eingegeben, jeder Name einmal.

**Bescheid geben**

- `hm_erreichbar(u)` – Aktive Mitarbeiter mit Anmeldung und gültiger E-Mail-Adresse
- `hm_nutzer(id)`
- `hm_hausmeister()` – Die Hausmeister: wer „bearbeiten“ ausdrücklich hat.
- `hm_bescheid(a, me)` – Bekommt der Einsteller eine E-Mail, wenn $me die Aufgabe erledigt?
- `hm_mail(an, me, a, ueberschrift, text)` – E-Mail nach der Antwort senden; der Aufrufer wartet nicht auf das Postfach.
- `hm_mail_neu(a, me)`
- `hm_mail_schritt(a, me, schritt)`

**Startseite des Dashboards („Heute für Sie“)**

- `hm_startseite(me)` – Hausmeister: eilige Aufgaben und solche mit nahem Termin · Einsteller: Rückfragen zu eigenen Aufgaben

## `app/module/hausmeister/fotos.js`

_STAFL-Plattform · Modul Hausmeister – Fotos auswählen, verkleinern und hochladen (Baustein für die Fenster „Aufgabe einstellen“ und „Vermerk“, genutzt von hausmeister.js)._

- `lesen(datei)`
- `jpeg(img, kante, guete)`
- `verkleinern(datei)`

## `app/module/hausmeister/hausmeister.js`

_STAFL-Plattform · Modul Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Auftrag des Inhabers 28.12.2026, Designvorschlag Variante A)._

**API**

- `api(action, body, query)`
- `toast(text)`
- `fehler(text)`
- `zeigeAnmeldung()`

**Bausteine**

- `wann(t)`

**Listen**

- `zeile(a)`
- `zuTunHTML()`
- `erledigtHTML()`
- `karte(a)`
- `zeichnen()`
- `erledigteLaden(weiter)` – Erledigte vom Server: neue Suche von vorn, sonst die nächsten anhängen
- `laden()`

**Eine Aufgabe**

- `eintragHTML(v, fotos)`
- `aufgabeZeichnen()`
- `aufgabeHolen(id)`
- `aufgabeOeffnen(id)`
- `gehen(id, schritt, mehr)` – Schritt gehen; danach steht der neue Stand im Fenster und in der Liste

**Formulare**

- `absenden(form, arbeit)` – Absenden mit gesperrtem Knopf und Meldung im Fenster; $arbeit wirft bei Fehlern
- `fotoSenden(blob)`
- `schrittFeld()`
- `schrittOeffnen(schritt, text)`
- `schrittSenden()`
- `meldenOrt()`
- `meldenOeffnen(a)` – Formular für eine neue Aufgabe (a = null) oder zum Ändern der Angaben einer bestehenden
- `meldenSenden()`

**Ereignisse**

- `route()`
- `klick(e)`

## `tests/e2e/test_hausmeister.py`

_Modul Hausmeister (app/module/hausmeister/, Oberfläche hausmeister.intern, Auftrag des Inhabers 28.12.2026)_

- `check(n, c, i)`

**Register**

**Mitarbeiter**

- `login(user)`

**Orte**

**Einstellen**

- `aufgabe(**mehr)`
- `neu(c, **mehr)`
- `foto(c, daten, groesse)`
- `paar(c)`
- `schritt(c, a, s, **mehr)`

**Fotos**

- `bild(c, a, f, klein, kopf)`

**Was jeder sieht**

**E-Mail bei „Sofort“**

- `mails(n)` – Die nächsten n E-Mails als (Empfänger, Betreff); danach ist der Postkorb leer

**Schritte**

**Wartung der Oberfläche (GR-107)**

**Oberfläche**

- `seite(user, ziel, handy, schema)`
- `ruhig(pg)` – Wartet, bis das Einblenden der Fenster fertig ist
