# Bestand: Wochenpreise und erwartete Zugänge

## Datenquelle und Geschäftsregeln

- Dieselbe WinAB-Bestandsdatei liefert beide Mengenarten. Fachlich bestätigt am 19.10.2026:
  Status **eingelagert** = vorhandener Bestand; Status **erfasst** = Ware noch nicht angekommen.
  In der vorhandenen XLS-Testdatei steht der Status in J, Ankunft in M. Der Parser erkennt die
  Spalten wie bisher über Überschriften und Datenprofile; er verwirft unbekannte Statuswerte.
- Nur eingelagerte Partien bilden `articles`, verfügbare kg und MHD-Summen. Erwartete Lieferungen
  stehen einzeln in `incoming`: `code`, `name`, `lot`, `arrival` (ISO-Datum oder null), `kg`.
  Ihre Menge wird nicht in `articles` gespeichert. Die Anzeige „Gesamt verfügbar“ summiert ausschließlich für die Übersicht eingelagerte und erfasste Mengen. Einkauf, Sonderposten und öffentliche Angebote
  verwenden unverändert ausschließlich `articles`.
- Mehrere erfasste Zeilen bleiben mehrere Lieferungen, auch bei gleichem Datum/gleicher Partie.
  Fehlende Ankunft erscheint als „ETA unbekannt“. Ein überschrittenes ETA ist kein Beleg für
  Wareneingang: Erst ein neuer Import mit Status „eingelagert“ ändert den verfügbaren Bestand.
- Artikel mit ausschließlich erwarteten Zugängen erscheinen ebenfalls. Ohne eingelagerten
  Datensatz zeigt „Eingelagerter Bestand“ einen Strich. Die Gesamtsumme umfasst dann nur die vorhandenen Zugangsdatensätze.
  Bestandsdatum und Importzeit bleiben sichtbar; dies ist kein Live-Abgleich mit WinAB.
- „Aktuell“ ist die tatsächliche ISO-Kalenderwoche in Europe/Berlin. „Vorwoche“ ist genau sieben
  Tage davor, inklusive ISO-Jahreswechsel. Ein Entwurf für eine andere Woche zählt nicht.
- Quelle sind gespeicherte Standardpreise in `historie/YYYY-WW`. Fehlt eine Woche, kann ausschließlich
  eine Veröffentlichung derselben Woche aus `angebot`/`versionen` dienen (jüngste Veröffentlichung).
  Explizit gelöschte Historienwochen werden nicht wiederhergestellt. Lesen schreibt keine Historie.
- Preisangaben werden über normalisierte Artikelnummern zugeordnet. Unterschiedliche Preise oder
  Preisbasen unter derselben Nummer werden als „mehrere Preisangaben“ angezeigt, nicht willkürlich
  ausgewählt. Nur numerische Preise mit gleicher Preisbasis werden verglichen (Genauigkeit 4 Stellen).
  Die separate Preisänderungsspalte entfällt. Anfragepreise und fehlende Preise werden nicht als null Euro gewertet.
- Standardpreise sind keine Kunden-, Sonder- oder Einkaufspreise. Abweichende Preislabels werden
  angezeigt. Die Entwurfsangaben im Artikeldialog bleiben ausdrücklich als Entwurf gekennzeichnet.

## Darstellung

Die fette Kopfzeile folgt der Reihenfolge Artikelnummer, Bezeichnung, aktueller Preis,
Vorwochenpreis, eingelagerter Bestand, kürzestes MHD, kg am kürzesten MHD, erfasster Bestand,
Gesamt verfügbar, erwartete Zugänge. Fehlende Preise erscheinen als „—“.
Erfasster Bestand summiert die vorhandenen Zugangszeilen; ohne Zeilen sind 0 kg erfasst.
Unter der Menge steht die **nächste ETA** (frühestes Ankunftsdatum ab heute, Format TT.MM.JJ). Liegen alle Ankunftsdaten
in der Vergangenheit, erscheint das späteste – farbig markiert als überschritten (noch nicht eingelagert). Zeilen ohne Datum
zählen nicht. Im Fenster „Erwartete Zugänge“ stehen Marke und Partie fett und gut lesbar unter Menge und ETA.
Gesamt verfügbar ist die Summe beider Mengenarten, einschließlich noch nicht eingetroffener Ware.
Diese Anzeigen beschreiben ausschließlich den letzten Import, keine garantierte Lieferbarkeit.
Gruppen- und Gesamtsummen, Detaildialog, CSV und Druck verwenden dieselbe Berechnung.
Zugänge werden in der Übersicht nur
als Button mit Anzahl gezeigt. Er öffnet einen Dialog mit den einzelnen Mengen und ETAs;
Escape und Schließen schließen ihn. CSV und Druck enthalten weiterhin die Lieferdetails.

**Druck** (Knopf „Drucken“, DIN A4 quer; neu gebaut am 26.11.2026 auf Wunsch des Inhabers): eine eigene Druckfassung in
`app/module/bestand/druck.js`. Sie bekommt von der Liste nur fertige Werte (Text für kg, €, Datum) und setzt Tabelle und
Stylesheet selbst; Markup und CSS der Bildschirmliste nutzt sie nicht. Änderungen an Liste, Filtern oder `admin.css`
verschieben den Druck deshalb nicht.
- Eine Zeile je Artikel, Merkmale klein unter der Bezeichnung, ETA unter „Erfasster Bestand“, erwartete Zugänge einzeilig
  je Lieferung (kg · ETA · Partie). Warengruppen mit Zwischensumme, die Gesamtsumme genau einmal am Ende.
- Oben nur die Überschrift (Datum, Suche, Filter) und darunter die Legende der MHD-Farben – keine Zeile mit Artikelzahl, Wochen
  oder Uhrzeit (Inhaber 27.11.2026; im PDF ebenso). Tabellenkopf auf jeder Seite, unten „intern – nicht zur Weitergabe“ und „Seite x von y“.
- Prüfung in `tests/e2e/test_stock.py` (Abschnitt „Druck“): keine Zahl ragt in die Nachbarspalte, Zugänge vollständig,
  Zeilenhöhe, Gesamtsumme einmal, kein Bildschirm-Markup, Seitenzahl (Testdaten: 342 Artikel auf höchstens 16 Seiten),
  Grenzwerte (lange Marke und Partie, mehrdeutiger Preis, Summen über 1 Mio. kg, ohne Preisrecht: keine Preisspalten).
  Wer den Druck ändert, ändert nur `druck.js` und diese Prüfungen.

## Bezeichnung aus den Stammdaten, Spaltenfilter, VK-Gruppen

- **Bezeichnung:** Angezeigt wird die Bezeichnung aus den Artikelstammdaten (Verwaltung → Artikelstammdaten), nicht der
  Name aus der WinAB-Liste. Das gilt für Liste, Artikel-Fenster, Druck, PDF und CSV. Die **MHD-Liste** (MHD-Mail: Bild,
  Excel, Text; CRM-Reiter „MHD-Ware“) zeigt dagegen die **Originalbezeichnung der Warenwirtschaft** (Auftrag des Inhabers
  03.11.2026): Bezeichnung1 aus dem Artikelstammdaten-Import (`nameWawi`), sonst den Namen der WinAB-Liste – nie die
  Angebotsbezeichnung; in der Antwort `nameOrig`, wenn sie von `name` abweicht.
  Ohne Stammdatensatz oder bei leerer Bezeichnung bleibt der Name der Liste. Der Server setzt die Bezeichnung beim Lesen
  ein (`bestand_mit_stammdaten()` in `lib/bestand.php`). Gespeichert bleibt der Bestand wie importiert. Der Name der Liste
  steht als `nameImport` in der Antwort, im Hinweis der Bezeichnung und in der Suche.
- **Merkmale** (Entscheidung Inhaber 30.10.2026): Fleischart, Herkunft und Zustand aus dem Stammsatz, damit kurze Namen wie
  „Nacken schier“ oder „Lachs“ eindeutig sind – z. B. „Schwein · DE · frisch“. „Sonstiges“, „nicht angegeben“ und eine
  leere Herkunft entfallen; ohne Stammsatz gibt es keine Merkmale. In der Liste (auch Druck und Handy) stehen sie als
  zweite, graue Zeile unter der Bezeichnung, im Fenster „VK-Gruppen“ dahinter, im Artikel-Fenster unter dem Titel; im PDF
  und im Bild der MHD-Mail grau hinter der Bezeichnung; in CSV, Excel und Text der MHD-Mail als „Lachs · Schwein · DE ·
  frisch“. Suche und Filter „Art. Bezeichnung“ finden auch die Merkmale. Der Server bildet sie an einer Stelle
  (`bestand_merkmale()` in `lib/bestand.php`); gespeichert wird nichts davon.
- **Spaltenfilter:** Jede Überschrift hat einen Trichter. Er öffnet ein Fenster zum Sortieren (auf- oder absteigend)
  und zum Filtern:
  - Art.-Nr. und Bezeichnung: enthält (mehrere Wörter = alle).
  - Preise: mit oder ohne Preis, Bereich in €.
  - Mengen: Bereich in kg.
  - Kürz. MHD: Stufen wie die Legende, „später“, „ohne MHD“ und ein Zeitraum.
  - Erwartete Zugänge: mit oder ohne.

  Filter verschiedener Spalten gelten zusammen (UND) und zusätzlich zur Suche. Die aktiven Filter stehen als Leiste über
  der Tabelle; jeder einzeln oder alle lassen sich entfernen. Sie gelten für Summen, Druck (Überschrift „Filter: …“),
  PDF, CSV und „VK-Gruppen“, nur für diese Sitzung. Am Handy sind die Überschriften ausgeblendet; der Knopf „Filter“
  zeigt alle Filter in einem Fenster (am Desktop ebenso).
- **Fenster „Filter“** (Knopf „Filter“, Auftrag Inhaber 25.11.2026): oben drei Filter, die es nur hier gibt:
  - Artikel: Suche nach Art.-Nr. oder Bezeichnung grenzt eine Liste zum Ankreuzen ein (gewählte stehen oben). Gewählte
    Artikel bleiben gewählt, wenn die Suche sie ausblendet; „Alle Treffer wählen“ und „Auswahl leeren“. Die Textfilter
    „Art.-Nr.“ und „Art. Bezeichnung“ bleiben am Spaltenkopf.
  - Gruppen: VK-Gruppen der Artikelstammdaten (dieselben wie im Fenster „VK-Gruppen“) mit Artikelzahl, dazu „ohne Gruppe“.
    Mehrere Gruppen = eine davon (ODER). Die Gruppensuche blendet nur Gruppen aus.
  - Warengruppe: aus der Artikelnummer (wie die Zwischenüberschriften der Liste). Zustand „frisch“ oder „gefroren“ und die
    Fleischart (Rindfleisch, Kalbfleisch …). Warengruppen ohne Zustand (Wurstwaren, Weitere Artikel) fallen bei
    „frisch“/„gefroren“ heraus.

  Darunter MHD, Mengen, Erwartete Zugänge und Preise wie am Spaltenkopf. Kein Angebot nötig: die Gruppen hängen an den
  Stammdaten, nicht an einem Angebot.
- **VK-Gruppen:** Der Knopf „VK-Gruppen“ öffnet ein Fenster mit der aktuellen Auswahl je VK-Gruppe der Artikelstammdaten.
  - Je Gruppe stehen die Summen von eingelagertem Bestand, Kg kürz. MHD, erfasstem Bestand und Gesamt verfügbar sowie
    das früheste MHD (farbig wie in der Liste).
  - Die Gruppen sind aufklappbar und zeigen dann ihre Artikel. Artikel ohne Gruppe stehen unter „Ohne VK-Gruppe“, ganz unten.
  - Reihenfolge: VK-Gruppe (Nummer), Gesamt verfügbar, eingelagerter Bestand oder Kg kürz. MHD.
  - Die VK-Gruppe und die Namen der verwendeten Gruppen liefert `GET stock` (`vk` je Artikel, `vkgruppen`). Das Recht
    „Stammdaten ansehen“ ist dafür nicht nötig; der Bestand liest Stammdaten und VK-Gruppen nur (`regeln/datenverantwortung.toml`).

## Summenzeile über der Liste (seit 11.11.2026)

Wunsch des Inhabers („Gesamtbestand in kg und EUR, aber nicht zu groß“, gewählt: Variante B): eine schlanke Textzeile
zwischen Werkzeugleiste und Tabelle, ohne Karte und Rahmen, 13 px, Ziffern gleich breit, darf umbrechen (am Handy
untereinander):

`Gesamt verfügbar … kg · … € EK | eingelagert … kg · … €  unterwegs … kg · … €  MHD bis 4 Tage … kg · … €   folgt Suche und Filter`

- **Was summiert wird:** genau die gerade angezeigten Artikelzeilen (Suche, auch die MHD-Abfrage, und Spaltenfilter; das
  Fenster „VK-Gruppen“ zeigt dieselbe Auswahl). Warengruppen-Köpfe und -Summen zählen nicht mit. Ohne Treffer keine Zeile.
  - **Gesamt verfügbar** = Summe der Spalte „Gesamt verfügbar“ (eingelagert + erfasst), kg fett in Bordeaux.
  - **eingelagert** = Summe „Eingelagerter Bestand“.
  - **unterwegs** = Summe „Erfasster Bestand“ (Status „erfasst“ in WinAB: Ware noch nicht eingetroffen). Entscheidung
    Inhaber 11.11.2026: „erfasst ist unterwegs“ – die Summenzeile heißt deshalb „unterwegs“, der Hinweis an der Zahl
    nennt den Status („Ware unterwegs (in WinAB erfasst, noch nicht eingetroffen)“). Die Tabellenspalte „Erfasster
    Bestand“, Druck, PDF und CSV bleiben unverändert; im Code bleibt der Schlüssel `erfasst`.
  - **MHD bis 4 Tage** = Summe „Menge kürz. MHD“ der Zeilen, deren kürzestes MHD abgelaufen ist oder in höchstens 4 Tagen
    erreicht wird – dieselbe Abgrenzung wie die Markierungen „abgelaufen“ und „heute – 4 Tage“, in deren Rot.
    Weitere Partien eines Artikels mit späterem MHD (auch innerhalb der 4 Tage) zählen wie in der Spalte nicht mit.
- **Euro = Einkaufswert der Partien (EK-Preis × Menge)**, nur mit dem Recht `bestand.einkaufspreise` (GR-008). Ohne das
  Recht zeigt die Zeile nur kg – kein €, kein „EK“; der Server liefert solchen Nutzern ohnehin keine EK-Preise
  (`stock_ohne_ek`). Grundlage sind `lots[].ek` (eingelagert, bei „MHD bis 4 Tage“ nur die Partien mit dem kürzesten MHD)
  und `incoming[].ek` (unterwegs, wenn die Bestandsliste beim Zugang einen EK-Preis hat). Partien ohne EK-Preis (oder 0)
  zählen bei kg mit, beim € nicht; dann nennt der Hinweis am €-Wert den Anteil („Einkaufswert der Partien mit EK-Preis
  (94 % der Menge)“, abgerundet, gepunktet unterstrichen). Hat kein Teil der Menge einen EK-Preis, steht „– €“.
- **Gerundet** auf ganze kg und € (die Tabelle zeigt weiter zwei Nachkommastellen); Mengen werden in ganzen Gramm summiert
  wie die Summen der Tabelle.
- **Code:** Berechnung und Markup an einer Stelle in `app/assets/stock-core.js` (`StockCore.bestandSummen`,
  `StockCore.summenZeileHTML`), Stile in `app/module/bestand/bestandsliste.css`; `bestandsliste.js` ruft beides nur in
  `renderStockList` auf. Drucken, PDF und CSV bleiben unverändert (sie haben eigene Gesamtsummen; PDF und CSV enthalten
  bewusst keine Einkaufswerte).
- **Rückfall:** reine Anzeige, keine Daten- oder Schnittstellenänderung – die Vorversion einspielen genügt.

## Schnittstelle und Rechte

`GET stock` bleibt nur mit `bestand.sehen` verfügbar. Das zusätzliche Antwortfeld `prices` enthält
`allowed`, `current`, `previous`; je Woche `week`, `year`, `available`, `source`, `origin`, `items`.
Jeder Preiseintrag enthält ausschließlich `code` und `price`, niemals Kundenpreisvarianten.
Ohne `preisverlauf.sehen` kommt nur `prices: {allowed: false}`; die Oberfläche zeigt fehlende Berechtigung.

`GET stock` und die Antwort von `POST stock_import` enthalten je Artikel und Zugang die Bezeichnung aus den Stammdaten
(`name`), bei Abweichung `nameImport` und `nameOrig` (Originalbezeichnung für die MHD-Liste), dazu `vk` und `merkmale` (nur wenn bekannt), außerdem `vkgruppen` (Nummer → Name). `POST stock_pdf` nimmt optional `filter`
(Text der aktiven Spaltenfilter für die Überschrift, höchstens 160 Zeichen).

`POST stock_import` behält `bestand.importieren`, POST/JSON und CSRF-Prüfung. Optionales `incoming`
ist eine Liste mit höchstens 20.000 Lieferungen. Artikelnummer, positive endliche kg-Menge (max.
10.000.000, drei Nachkommastellen), Datum 2000–2100 und Textlängen werden serverseitig validiert.
Ungültige Lieferungen verwerfen den gesamten Import. Reine Zugangsdateien sind erlaubt.

## Migration, Bereitstellung und Rückfall

Keine SQL-Schemamigration: Die vorhandene Speicherschicht speichert dasselbe erweiterte
Bestandsdokument in Dateien oder SQLite. Alte Dokumente ohne `incoming` bleiben lesbar und zeigen
„keine Zugangsdaten“. **Die Bestandsdatei nach Freigabe erneut hochladen**, um bisher verworfene
erfasste Zeilen zu übernehmen; sie können nicht aus alten Bestandsdokumenten rekonstruiert werden.

Ein neuer Import ersetzt wie bisher den gesamten Bestand einschließlich der Zugangsliste.
Alte Clients ohne `incoming` setzen die Liste leer. Ein Rückfall auf die Vorversion ignoriert das
neue Feld beim Lesen; ein Import mit der Vorversion entfernt es wieder. Danach erneut importieren.
Kein automatischer Wareneingang, keine Reservierung, keine Produktionsmigration oder Bereitstellung
durch diesen PR. Merge/Release nur über den bestehenden Freigabeprozess.

## Prüfung

`stock` prüft den echten XLS-Import und unveränderte eingelagerte Summen. `stock_overview` prüft
Wochenpreise, fehlende Historie, getrennte Mengen und Gesamtsummen, mehrere Lieferungen, unbekannte ETA, reine Zugänge, Validierung,
Rechte, keine öffentliche Auslieferung, CSV, Druck und Desktop/Mobil in hell/dunkel, dazu die Summenzeile
(`fixtures/bestand/summen.json`: Summen, Suche/Filter, € nur mit EK-Recht, 390 px).
Unit-Tests prüfen außerdem J/M-Zuordnung, Kalendergrenzen, Historienlücken, mehrdeutige Preise und die Summenzeile.

## EK-Preis je Partie

Die Bestandsliste liefert je eingelagerter Partie den Einkaufspreis (Spalte „EKPreis“ bzw. „Preis“, € je kg). Er wird je
Partie als `ek` gespeichert (Erweiterung, ältere Stände haben ihn nicht). `?action=stock` liefert `ek` nur mit dem Recht
`bestand.einkaufspreise` (Standard: Bearbeiter; Administratoren immer) – sonst entfernt `stock_ohne_ek()` den Wert vor der
Antwort. Auf der öffentlichen Seite erscheint er nie.
