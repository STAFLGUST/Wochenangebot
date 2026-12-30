# Übungen des Moduls Lernen

Eine Übung führt einen Mitarbeiter Schritt für Schritt durch eine Aufgabe, auf der echten Seite der Anwendung und mit
erfundenen Daten. Dieser Ordner enthält die Quellen. Regel: GR-112 in `regeln/katalog.toml`.

| Datei | Inhalt |
| --- | --- |
| `uebungen/<modul>.toml` | Übungen einer Anwendung: Texte, Schritte, nötige Rechte |
| `daten.py` | der erfundene Betrieb, in dem alle Übungen spielen (Dienstag, 13.04.2027) |
| `dateien/` | Dateien, die eine Übung hochlädt (Fotos, Bestandsliste) |
| `aufzeichnen.py` | spielt eine Übung auf der echten Anwendung durch und merkt sich die Antworten des Servers |
| `spielen.py` | spielt eine Aufzeichnung auf der Lernseite durch |

Erzeugt und nie von Hand geändert: `app/module/lernen/uebungen/<kennung>.json` und `app/module/lernen/verzeichnis.json`.

## Ich ändere eine Anwendung

1. Lies die Übungen deines Moduls in `uebungen/<modul>.toml`.
2. Passen Ablauf und Texte noch? Wenn nicht: Schritte und Texte anpassen.
3. Muss ein Mitarbeiter es jetzt anders machen, erhöhe `fassung` um 1. Ein älterer Abschluss heißt dann „Ablauf geändert“.
4. Zeichne neu auf und checke die geänderten Dateien ein:

   ```bash
   python3 werkzeuge/lernen.py aufzeichnen
   ```

   Das Werkzeug braucht das Programm `faketime` (Debian/Ubuntu: `apt-get install faketime`) und schreibt nur geänderte Übungen
   neu. Mit `--alle` schreibt es jede neu, zum Beispiel nach einer Änderung an `daten.py`.

Die CI merkt, wenn ein Schritt nicht mehr geht oder der Server andere Felder liefert. Einen Text, der nur nicht mehr stimmt,
merkt sie nicht. Deshalb ist Schritt 2 Aufgabe des Entwicklers.

## Ich schreibe eine neue Übung

Trage sie in `uebungen/<modul>.toml` ein und zeichne sie auf. Zum schnellen Ausprobieren, mit einem Bild je Schritt in
`tests/.ergebnisse/lernen/`:

```bash
WA_LERNEN_NUR="crm-" WA_LERNEN_SCHREIBEN=1 python3 tests/run_e2e.py lernen_uebungen
WA_LERNEN_NUR="crm-" WA_SHOTS="$PWD/tests/.ergebnisse" python3 tests/run_e2e.py lernen_spielen
```

| Feld der Übung | Bedeutung |
| --- | --- |
| `id` | Kennung, Kürzel des Moduls und Thema, zum Beispiel `crm-notiz`. Bleibt für immer, denn daran hängt der Lernstand. |
| `titel`, `ziel` | Name der Übung und ein Satz, was man danach kann |
| `minuten` | Dauer, gerundet |
| `rechte` | Rechte, die ein Mitarbeiter für diese Aufgabe braucht. Ohne sie sieht er die Übung nicht. |
| `nurAdmin` | `true`: nur für Administratoren |
| `fassung` | beginnt bei 1, steigt mit jeder Änderung des Ablaufs |
| `seite` | Seite ab dem Stamm, zum Beispiel `module/crm/`; Eingabebereich: `admin/` mit `bereich` |
| `bereich` | nur bei `admin/`: Oberfläche, wie sie sich dort zeigt, zum Beispiel `bestand.intern` |
| `wer` | Mitarbeiter aus `daten.py`, dessen Rolle man spielt |
| `handy` | `true`: Übung für das Handy, am Computer erscheint ein Handyrahmen |
| `pc` | `true`: Am Handy gibt es die Funktion nicht, die Übung startet dort nicht. |
| `datei` | Datei aus `dateien/`, die ein Schritt mit `art = "datei"` hochlädt |
| `merke` | zwei oder drei Sätze für das Ende |

| Feld eines Schritts | Bedeutung |
| --- | --- |
| `art` | `info` (nur lesen), `klick`, `text`, `datum`, `wahl` (Auswahlliste) oder `datei` |
| `ziel` | CSS-Selektor. Es zählt das erste sichtbare Element, am Computer und am Handy. |
| `wert` | Text, Datum (`JJJJ-MM-TT`) oder sichtbarer Eintrag der Auswahlliste |
| `genau` | `true`: Genau dieser Wert ist nötig. Ohne das Feld darf der Mitarbeiter eigenen Text schreiben. |
| `titel`, `text` | Anleitung neben dem Fenster |

**Selektoren:** Nimm `id` oder `data-…`, nie Kennungen, die der Server würfelt. Kunden haben feste Kennungen
(`k000000000005` ist das Steakhaus Rindwerk).

**Texte:** Schreibe kurz und in Alltagssprache. Der erste Schritt sagt, wer man ist und worum es geht. Knöpfe heißen im Text genau
wie auf der Seite.

## So bleibt eine Übung aktuell

- Das Fenster der Übung lädt die Seite, die Skripte und die Stylesheets der Anwendung, wie sie gerade ausgeliefert werden. Ein neues
  Aussehen steht deshalb sofort auch in der Übung.
- Die Gruppe `lernen_uebungen` spielt jede Übung auf der echten Anwendung durch und vergleicht die Form der Antworten mit der
  Aufzeichnung: dieselben Aktionen, dieselben Felder. Werte wie Kennungen und Uhrzeiten vergleicht sie nicht.
- Die Gruppe `lernen_spielen` spielt jede Aufzeichnung auf der Lernseite durch, am Computer und am Handy. Die CI wiederholt das in
  Safari (WebKit) und Firefox: `WA_BROWSER=webkit,firefox python3 tests/run_e2e.py lernen_spielen`.
- `python3 werkzeuge/regeln.py pruefen` verlangt für jede freigegebene Anwendung mindestens eine Übung und lehnt Aufzeichnungen ab, die
  nicht zu ihrer Quelle passen.
