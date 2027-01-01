# Funktionen: Bestand (`bestand`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

11 Dateien, 109 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/lib/bestand-pdf.php`

_Bestand als PDF (Verwaltung → Bestand → „PDF“)_

- `stock_pdf_stufe(mhd)` – MHD-Stufe relativ zu heute (deutsche Zeit) – wie mhdClass() im Eingabebereich
- `stock_pdf(st, zeilen, zusatz, mhdListe)` – $zeilen: [['g' => Warengruppe] \| ['c' => Artikelnummer], …] in der Reihenfolge der Ansicht; $zusatz: Suche/MHD-Auswahl für den Titel; $mhdListe: Suche „MHD“ …
- `stock_pdf_name(st, art)`

## `app/api/lib/bestand.php`

_Bestandsliste und Stammdaten_

**Bestand**

- `stock_week_prices(today)` – Nur lesend: exakte ISO-Wochen, keine Entwurfspreise und kein Rückgriff auf ältere Wochen.
- `clean_date(v)`
- `clean_kg(v, where)`
- `clean_incoming(rows)`
- `clean_stock(b, allowEmpty, zugaenge)`
- `stock_ohne_ek(st)` – Einkaufspreise aus einem Bestand entfernen (für Nutzer ohne Recht „bestand.einkaufspreise“)
- `bestand_partien()` – Schnittstelle für andere Module (regeln/datenverantwortung.toml, Container-Import: Partie eines Containers im Bestand): jede Zeile der gespeicherten …
- `bestand_merkmale(s)`
- `bestand_bezeichnung(a)` – Bezeichnung mit Merkmalen in einer Zeile (Excel und Text der MHD-Mail; die CSV der Ansicht setzt sie genauso zusammen): „Lachs · Schwein · DE · frisch“
- `bestand_originalname(a)` – Originalbezeichnung eines Bestandsartikels (MHD-Liste, Auftrag des Inhabers 03.11.2026): Bezeichnung1 aus dem Artikelstammdaten-Import der Warenwirtschaft, …
- `bestand_mit_stammdaten(st)`

**Auszug für die Kundenseite (ADR-007 Stufe 2b)**

- `artikelauszug_erzeugen(bestand, stamm)`
- `artikelauszug_aktualisieren(immer)` – Auszug neu schreiben, wenn er nicht zum Stand von Bestand und Stammdaten passt (nur ab Trennstufe 2, nur mit Sicht auf die internen Daten).
- `artikelauszug()` – Kundenseite: Auszug lesen (null, wenn es noch keinen gibt)

**Stammdaten**

- `bestand_startseite(me)` – Startseite des Dashboards („Heute für Sie“, lib/startseite.php): Artikel der MHD-Liste (dieselbe Liste wie die Suche „MHD“ und die MHD-Mail, …
- `code_key(c)`
- `clean_master(list)`
- `angebotsnamen_clean(v, wo, known)` – Eigene Bezeichnungen je Angebot (Stammsatz und Artikel des Angebots): Angebots-ID → Text, höchstens OFFER_MAX Einträge.
- `angebotsnamen_text(v)` – Vergleichstext der Bezeichnungen je Angebot (Protokoll, Vorschau): „edeka: Rinderhüfte · bela: …“
- `master_changes(old, new)`

## `app/api/module/bestand/import.php`

_Importvertrag des Moduls Bestand – Schnittstelle zur Importzentrale (docs/plattform/schnittstellen/import.md)._

- `import_arten_bestand()`
- `bestand_speichern(date, source, articles, incoming, me)` – Bestand speichern und protokollieren (Aktion stock_import und Importzentrale)
- `bestand_import_pruefen(e)` – Gelesene Bestandsliste prüfen: Partien, erwartete Zugänge, Bestandsdatum (Pflicht in der Importzentrale)
- `bestand_import_vorschau(e, me)`
- `bestand_stand(st)` – Kennung des gespeicherten Bestands für die Übernahme (ändert sich mit jedem Speichern, auch innerhalb einer Sekunde)
- `bestand_import_uebernehmen(e, me)`

## `app/api/module/bestand/verlauf.php`

_Modul Bestand · Bestandsverlauf (Auftrag des Inhabers 02.11.2026): bei jedem Übernehmen der Bestandsliste (Bestand → Bestandsliste hochladen, Aktion stock_import, Importzentrale) wird ein Tagesstand gespeichert – je …_

- `bestand_verlauf_stand(articles, incoming)` – Tagesstand aus der übernommenen Bestandsliste: artikel[code] = [kg, zugang, ekWert, ekKg, partien], namen[code]
- `bestand_verlauf_summen(stand)` – Summen eines Tagesstands für das Verzeichnis
- `bestand_verlauf_schreiben(datum, articles, incoming, quelle, me)` – Tagesstand speichern (ersetzt einen früheren desselben Tags); ohne gültiges Datum: heute

**Schnittstelle für das Controlling (nur lesen; enthält Lagerwerte zum EK – der Aufrufer prüft die Rechte)**

- `bestand_verlauf_index()` – Verzeichnis: Datum => Summen (kg, zugang, ekWert, ekKg, artikel, partien) und Herkunft (quelle, um, von), aufsteigend
- `bestand_verlauf_tag(datum)` – Tagesstand eines Tags oder null: datum, quelle, um, von, felder, artikel[code] = [kg, zugang, ekWert, ekKg, partien], namen

## `app/assets/stock-core.js`

_Bestand – Einlesen der WinAB-Bestandsliste („Partieliste … verfügbar“) Liest die CSV-Ausgabe (Semikolon, Windows-1252 oder UTF-8; Spalten „Art._

**Warengruppen nach Artikelnummer**

- `warengruppe(code)`

**.xls (BIFF)**

- `u16(b, o)`
- `u32(b, o)`
- `f64(b, o)`
- `rk(v)`
- `cfbStream(b)` – OLE-/CFB-Container: Datenstrom „Workbook“ bzw. „Book“ herauslösen
- `biffSheets(b)` – BIFF-Datensätze in Tabellenraster umsetzen

**.csv (WinAB-Bestandsliste als CSV)**

- `csvRows(text)` – Zeilen und Zellen: Semikolon, Anführungszeichen (verdoppelt im Text), Zeilenende CRLF oder LF
- `csvZelle(v)`
- `readStockCsv(buffer)`
- `readStockWorkbook(buffer, fileName)` – Datei lesen: .csv nach Name oder Inhalt (Text mit Semikolon), sonst Excel (.xlsx, .xls)

**Bestandsliste auswerten**

- `toDate(v, allowSerial)`
- `toNum(v)`
- `parseSheet(grid)`
- `findDate(sheets, fileName)`
- `parseStockWorkbook(sheets, fileName)`
- `weekPriceMap(week)` – Mehrdeutige Artikelnummern nie mit einem zufällig gewählten Preis vergleichen.
- `priceComparison(current, previous)`

**Summenzeile der Bestandsliste**

- `bestandSummen(zeilen)` – Summen der gerade angezeigten Zeilen (Suche und Filter; Variante B, Wunsch Inhaber 11.11.2026).
- `summenZeileHTML(s, mitEk)` – Schlanke Textzeile zwischen Werkzeugleiste und Tabelle (Stile: app/module/bestand/bestandsliste.css): ganze kg und €, „Gesamt verfügbar“ vorn, dann …

## `app/module/bestand/bestandsliste.js`

_STAFL-Plattform · Bestand · Ansicht „Bestand“ im Eingabebereich (Bestandsliste) Liste mit Suche, Sortierung und Spaltenfiltern, Fenster „Filter“ und „VK-Gruppen“, Artikelkarte mit Partien und erwarteten Zugängen …_

- `offerPriceMap()` – Verkaufspreise der Angebotswoche (aktueller Entwurf) je Artikelnummer
- `stockItems()`
- `stockZeile(a, idx, m)` – Eine Zeile der Bestandsliste (auch für die Artikelkarte im Angebot): Preise, Angebot, Zugänge, Summen
- `naechsteEta(list)` – Nächste ETA der erfassten Zugänge: frühestes Ankunftsdatum ab heute; liegen alle in der Vergangenheit, das späteste (überfällig).
- `colCompare(a, b)`
- `stockResult(q)`

**Spaltenfilter (Trichter an jeder Überschrift; am Handy über den Knopf „Filter“)**

- `filterPasst(a)`
- `filterText(k)` – Kurztext eines Filters (Leiste, Druck, PDF)
- `filterLesen(k, host)` – Eingaben eines Filters → gespeicherter Filter (leer = kein Filter)
- `filterFelder(k)` – Eingabefelder eines Filters (Fenster am Kopf und Filterdialog am Handy)
- `stPopZeigen(k, btn)`
- `stPopPlatz(btn)` – Lage am Trichter der Spalte; nach dem Neuzeichnen (kürzere Liste, Seite rollt nach) neu ausrichten statt schließen
- `stPopZu(fokus)`
- `sfArtikelListe()`
- `openStockFilter()`

**Fenster „VK-Gruppen“: aktuelle Auswahl (Suche und Filter) je VK-Gruppe der Artikelstammdaten**

- `openStockVk()`
- `stockTableHTML(res)`
- `renderStockView()`
- `renderStockList()`
- `openStockIncoming(idx)`
- `lotTableHTML(lots, zugang, marke)` – zugang = erwartete Zugänge (Status „erfasst“): dieselbe Tabelle, Datumsspalte „ETA“ (auch am Handy sichtbar), fehlendes MHD als „—“ (meist noch nicht …
- `openStockItem(idx)`
- `zeigeStockKarte(a)` – Artikelkarte des Bestands – aus der Bestandsliste und aus dem Angebot (openBestandKarte)
- `openBestandKarte(it)` – Dieselbe Karte im Angebot (Wunsch Inhaber 06.11.2026): Klick auf den Bestand oder eine freie Fläche der Artikelzeile.
- `fillItemStock(it)` – Bestand im Artikel-Dialog des Angebots
- `stockAusDatei(file)` – Bestandsliste lesen (Leser des Moduls Bestand: stock-core.js) – hier und in der Importzentrale
- `stockImportFile(file)`
- `stockCSV()` – CSV (aktuelle Auswahl)
- `stockPDF(btn)` – PDF zum Weitergeben (Server, lib/bestand-pdf.php): nur Art.-Nr., Bezeichnung, eingelagerter Bestand, kürzestes MHD, Menge kürz.

**MHD-Liste an den Verkauf (Server: stock_mhd_senden, lib/bestand-mhd.php)**

- `mhdBild(list)` – Bild für die E-Mail: Schrift wie in der Anwendung (14 px), Spalten knapp, damit das Bild in der E-Mail in Originalgröße (Breite = Rückgabe „breite“, …
- `mhdAnVerkauf(btn)`
- `printStock()`

## `app/module/bestand/druck.js`

_STAFL-Plattform · Bestand · Druckfassung der Bestandsliste (Knopf „Drucken“, DIN A4 quer; Inhaber 26.11.2026)._

- `html(d)`
- `drucken(daten)`

## `tests/e2e/test_bestand_pdf.py`

_Bestand: Marke je Partie (Spalte E der WinAB-Liste, Überschrift „Marke“ eine Spalte rechts davon), dezente MHD-Farben (hell/dunkel) und PDF ohne Preise, erfassten Bestand, Gesamt verfügbar und erwartete Zugänge._

- `check(n, c, i)`

**synthetische WinAB-Bestandsliste**

- `pdf_text(raw)` – Text aus den (komprimierten) Seiteninhalten des PDF-Erzeugers: (…) Tj, WinAnsi
- `pdf_roh(c, data)` – stock_pdf als Bytes (Client.call liefert Text)

## `tests/e2e/test_stock.py`

_Summen exakt (Dezimal) und kaufmännisch gerundet wie die Anzeige – Gleitkomma-Summen kippen sonst bei ,xx5 je nach Datum_

- `check(n, c, i)`
- `login(pg, user, pw)`
- `unmarked_codes()` – Sortierung per Spaltenkopf
- `marked_first()`

**Bezeichnung aus den Artikelstammdaten, VK-Gruppen, Spaltenfilter**

**Druck: eigene Druckfassung (app/module/bestand/druck.js), abgeschottet von der Bildschirmliste (Inhaber 26.11.2026)**

**Fenster „Filter“: Artikel einzeln, Gruppen (VK-Gruppe der Stammdaten), Warengruppe (Auftrag Inhaber 25.11.2026)**

- `doc_(name)` – ── Bestandsverlauf: Tagesstand je Übernahme (Daten des Bestands, Auswertung später im Controlling) ──

## `tests/e2e/test_stock_overview.py`

_Exakte Wochenpreise, separate erfasste Zugänge, Validierung, Rechte und Anzeige; Summenzeile über der Liste._

> Testdaten: tests/fixtures/bestand/overview.json (Wochenpreise, Zugänge) und tests/fixtures/bestand/summen.json (Summenzeile: Partien mit und ohne EK-Preis, MHD abgelaufen / in 3 und 5 Tagen / ohne, Zugang mit und ohne EK, Artikel nur mit Zugang; Seitenuhr fest auf den 23.10.2026).

- `check(name, ok, info)`
- `row(code)`

**Summenzeile über der Liste (Variante B): Summen der angezeigten Zeilen, € nur mit Recht bestand.einkaufspreise**

- `erwartung(codes)` – Unabhängige Referenz in Dezimalzahlen: Summen der Zeilen (Artikelnummern) wie die Spalten der Liste.
- `ek_dazu(t, liste)`
- `soll(e, mit_ek)`
- `zeile(pg)`
- `anmelden(user, pw)`

## `tests/unit/stock_prices.php`

_Isolated calendar/history selection tests, no server or production storage._

- `store_read(name)`
- `store_names(prefix)`
- `store_write(name, data)`
- `with_lock(name, fn)`
- `now()`
- `check(name, ok)`
