# Funktionen: Hausmeister (`hausmeister`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

5 Dateien, 95 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/aktionen/hausmeister.php`

_Aktionen: Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Oberfläche hausmeister.intern, Daten und Regeln in app/api/module/hausmeister/hausmeister.php)._

- `hm_antwort(a, neu, ich, was, mail)` – Antwort nach einer Änderung; Protokoll und E-Mail nur, wenn sie neu ist (nicht beim zweiten Absenden desselben Formulars)

## `app/api/module/hausmeister/hausmeister.php`

_STAFL-Plattform · Modul Hausmeister (Auftrag des Inhabers 28.12.2026)_

**Laden und Schreiben**

- `hm_doc()` – Felder einer späteren Fassung bleiben beim Schreiben erhalten (GR-006)
- `hm_schreiben(d)`
- `hm_einstellungen()`

**Eingaben**

- `hm_text(v, max, name, pflicht)` – Mehrzeiliger Text: Zeilenumbrüche bleiben, Steuerzeichen nicht.
- `hm_zeilentext(v, max, name)`
- `hm_angaben(b)` – Angaben einer Aufgabe (einstellen und ändern)

**Wer darf was**

- `hm_ich(me)` – Der angemeldete Mitarbeiter mit seinen Rechten im Modul – einmal je Anfrage ermittelt, „$ich“ in allen Funktionen unten
- `hm_ablehnen(meldung, status, code)` – Ablehnen, auch unter der Sperre: die Aktionsdatei macht daraus die Antwort. code: damit kann die Oberfläche etwas tun
- `hm_darf(a, ich, wer)`
- `hm_passt(a, schritt)` – Passt der Schritt zum Stand der Aufgabe?
- `hm_moeglich(a, ich)`
- `hm_aenderbar(a, ich)` – Angaben ändern: wer sie eingestellt hat, solange niemand angefangen hat; mit „verwalten“, solange sie zu tun ist
- `hm_stelle(d, ich, id)` – Stelle einer Aufgabe in der Liste; fremde Aufgaben ohne „bearbeiten“ gibt es für den Aufrufer nicht (404)
- `hm_holen(d, ich, id)`

**Sichten**

- `hm_fotos(verlauf)`
- `hm_letzter(a, passt)` – Letzter Eintrag im Verlauf, der $passt erfüllt, oder null
- `hm_zeile(a, ich)` – Zeile einer Liste: ohne Verlauf, mit letztem Text und den Fotos für vorher und nachher
- `hm_voll(a, ich)`
- `hm_zu_tun(d)` – Zu tun: nach Eile, dann mit Termin zuerst, dann die ältesten
- `hm_erledigte(d, suche)` – Erledigte, die zuletzt erledigten zuerst; mit Suche nach der Suchregel der Plattform
- `hm_meine(d, ich)` – Eigene Meldungen: Rückfragen zuerst, dann was zu tun ist (neueste oben), dann die zuletzt erledigten
- `hm_am_ort(d, ort)` – Was am selben Ort schon gemeldet ist, als Hinweis beim Einstellen – auch über fremde Aufgaben, deshalb nur Titel und Stand
- `hm_start(ich)`

**Fotos**

- `hm_foto_hochladen(ich, b)` – Einen Upload annehmen; er bleibt liegen, bis hm_fotos_uebernehmen() ihn braucht.
- `hm_fotos_uebernehmen(ich, v)` – Hochgeladene Fotos in die Ablage übernehmen: [{gross, klein}] mit den Kennungen der Uploads → [Foto].
- `hm_fotos_entfernen(fotos)` – Nur für Fotos, deren Änderung nicht gespeichert wurde

**Schreiben**

- `hm_schon(d, ich, schluessel)` – Aufgabe, an der $ich mit diesem Schlüssel schon etwas geändert hat, oder null
- `hm_aendern(ich, b, fn)` – Der einzige Weg, Aufgaben zu ändern.
- `hm_einstellen(ich, b)`
- `hm_schritt(ich, b)` – Einen Schritt aus HM_SCHRITTE gehen
- `hm_angaben_aendern(ich, b)` – Angaben ändern; im Verlauf steht, welche. r: Fassung, die der Nutzer vor sich hatte
- `hm_orte_speichern(b)` – Orte ersetzen: Reihenfolge wie eingegeben, jeder Name einmal.

**Bescheid geben**

- `hm_erreichbar(u)` – Aktive Mitarbeiter mit Anmeldung und gültiger E-Mail-Adresse
- `hm_nutzer(id)`
- `hm_hausmeister()` – Die Hausmeister: wer „bearbeiten“ ausdrücklich hat.
- `hm_bescheid(a, ich)` – Bekommt der Einsteller eine E-Mail, wenn $ich die Aufgabe erledigt?
- `hm_mail(an, ich, a, ueberschrift, text)` – E-Mail nach der Antwort senden; der Aufrufer wartet nicht auf das Postfach.
- `hm_mail_neu(a, ich)`
- `hm_mail_schritt(a, ich, schritt)`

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

- `api(action, body, query)` – Wirft bei jedem Fehler; der Fehler trägt status und code der Antwort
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

**Speichern**

- `vorgang(form, key, daten)`
- `speichern(dlg, action, daten, fotos)` – Der einzige Weg zu speichern: sperrt solange das Fenster (auch × und Escape), lädt auf dem Server fehlende Fotos einmal nach und frischt danach die Liste auf.
- `auffrischen()` – Jemand war schneller: neuen Stand holen, Eingaben behalten

**Eine Aufgabe**

- `eintragHTML(v)`
- `galerieHTML()`
- `fotoZeigen(i)`
- `aufgabeZeichnen(mitMeldung)`
- `aufgabeOeffnen(id)` – Aufgabe holen und zeigen; bis sie da ist, steht schon ihr Titel aus der Liste. false: nicht (mehr) gefragt
- `uebernehmen(r, text)` – Nach jedem gespeicherten Schritt: neuer Stand ins Fenster
- `anfangen()`
- `schnellSenden()`

**Formulare**

- `fotoSenden(blob)`
- `schrittFeld()`
- `schrittOeffnen(schritt)`
- `schrittSenden()`
- `meldenOrt()`
- `schonGemeldet()` – Hinweis gegen Doppelmeldungen: was am gewählten Ort schon gemeldet ist
- `meldenOeffnen(a)` – Formular für eine neue Aufgabe (a = null) oder zum Ändern der Angaben einer bestehenden
- `meldenSenden()`
- `orteOeffnen()`
- `orteSenden()`

**Adresse**

- `ebenen()` – Fenster, die laut Adresse offen sind, von unten nach oben
- `gehe(adresse)`
- `ersetze(adresse)`
- `zurueck()` – Oberstes Fenster schließen.
- `zurListe()`
- `zeigen()` – Bildschirm an die Adresse angleichen – solange gespeichert wird, erst danach (speichern)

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
- `weggeraeumt(route)`
- `verloren(route)` – die Antwort des Servers geht verloren – gespeichert ist aber schon: der zweite Versuch meldet nichts doppelt
