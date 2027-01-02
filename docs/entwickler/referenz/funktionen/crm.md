# Funktionen: CRM (`crm`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

14 Dateien, 347 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `app/api/aktionen/crm.php`

_Aktionen: CRM · Vertrieb (Oberfläche crm.intern, Daten und Regeln in app/api/module/crm/crm.php) Rechte (GR-103): crm.sehen – Kunden, Kundenblätter, Wiedervorlagen, Auswertung, Karte ansehen (crm_karte); …_

- `crm_key_param(v)` – Schlüssel aus der Anfrage (Kunden-ID der Verwaltung oder Interessent „i…“)
- `crm_eintrag(key)` – Ein Eintrag der Liste (nach dem Speichern an die Oberfläche zurück) – oder ein gezogener Kontakt der Akquise
- `crm_versand_vermerken(key, me, verlauf, note, was, erg)` – „Angebot senden“: den Versand als E-Mail-Aktivität im Verlauf vermerken – nur auf Wunsch ($verlauf) und mit „CRM bearbeiten“; genannt werden die zugestellten …

## `app/api/module/crm/akquise.php`

_CRM · Akquise (Inhaber 03.12.2026)_

- `akq_felder()` – Firmendaten eines Kontakts: Name => [Länge, Bezeichnung]
- `akq_doc()`
- `akq_schreiben(doc)`
- `akq_find(doc, id)`
- `akq_gezogen()` – Gezogene Kontakte (Stand offen oder kein Interesse) nach Schlüssel – je Anfrage einmal gelesen: die Schlüsselprüfungen des CRM fragen für eine Notiz …
- `akq_in_arbeit(id)` – Gezogener Kontakt: für ihn gelten Kundenblatt und Verlauf des CRM – null für unbekannte Schlüssel und Kontakte im Pool
- `akq_master(me)` – Die Akquise (Reiter, Pool, Ziehen, Zuweisen, Stand, Firmendaten, Import) nur mit crm.master (Inhaber 04.12.2026)
- `akq_doppelt(row, doc)` – Gibt es die Firma schon (akq_treffer gegen Kunden und Akquise)?
- `akq_eigen(l, me)` – Wer darf Stand und Firmendaten eines gezogenen Kontakts ändern: wer ihn gezogen hat oder crm.master
- `akq_gezogen_von(me)` – Angaben am Kontakt, sobald ihn jemand zieht oder für sich anlegt (vonVertreter: sein Vertreter für die Übernahme ins CRM)
- `akq_worte(firma)` – Wörter eines Firmennamens ohne Rechtsform und Satzzeichen, klein und ohne Umlaute wie die Adressen der Plattform (adressen_klein)
- `akq_name(firma)` – Name zum Vergleichen: Firma ohne Rechtsform, Satzzeichen und Groß-/Kleinschreibung
- `akq_plz(plz)` – PLZ zum Vergleichen: ohne Länderkennung, Leerzeichen und führende Nullen (Excel liest „01067“ als 1067) – leer, wenn keine Ziffer darin steht („k.
- `akq_merkworte(firma)` – Wörter eines Firmennamens, an denen sich ein ähnlicher Name erkennen lässt: ab 3 Zeichen („am“, „e“ zählen nicht), jedes einmal
- `akq_tel(t)` – Telefonnummer zum Vergleichen: nur Ziffern, ohne +49/0049 und führende Nullen – leer unter 6 Ziffern.
- `akq_strasse(s)` – Straße zum Vergleichen (adressen_norm_strasse: „Hauptstraße 5“ = „Hauptstr. 5“; „5-7“ bleibt von „57“ verschieden) – leer ohne Hausnummer: die Straße allein …
- `akq_index(eng)` – Index zum Wiedererkennen einer Adresse (akq_treffer): E-Mail-Adressen und Telefonnummern → Firma, dazu je Name und je PLZ die Adressen.
- `akq_schluessel(ix, wert, plz)` – Schlüssel einer E-Mail-Adresse oder Telefonnummer im Index: im engen Index mit der PLZ – ohne PLZ zählt sie dort nicht (sonst fielen alle Filialen einer …
- `akq_index_rein(ix, c, wer, personen, nurName)` – Eine Adresse in den Index: $c mit Firma, Anschrift, Telefon, E-Mail; $personen = weitere Ansprechpartner (Kundenblatt); $wer nennt akq_treffer als Firma.
- `akq_kunden_index()` – Kunden der Verwaltung, Interessenten des CRM (mit den Ansprechpartnern im Kundenblatt) und die Standorte übernommener Kontakte.
- `akq_akquise_index(doc)` – Alle Kontakte der Akquise (Pool, gezogen, kein Interesse) samt ihren zusammengefassten Standorten
- `akq_treffer(x, ix)` – Gibt es diese Adresse im Index schon (Inhaber 03.12.2026: Kunden gehören nicht in den Pool, Dubletten nicht in die Liste)?
- `akq_pruefen(b, alt)` – Firmendaten prüfen wie die Adresse eines Interessenten (crm_interessent_pruefen, ohne Vertreter), dazu Website, Hinweis, Bereich
- `akq_verlauf()` – Verlauf je Schlüssel für die Liste: Zahl der Aktivitäten und ob eine davon ein „Angebot“ war – daraus die Stufe (akq_eintrag)
- `akq_standorte(liste)` – Standorte eines zusammengefassten Kontakts (akq_zusammenfassen) bzw. der Herkunft im Kundenblatt, beim Lesen und Schreiben: aus der gespeicherten Liste (oder …
- `akq_angebot_vermerken(id)` – Ein Angebot ging per E-Mail an den Kontakt (Angebotslink oder Einzelangebot, „Angebot senden“): er steht ab jetzt in der Stufe „Angebot“ – auch ohne Vermerk …
- `akq_hist(hist)` – Was vorher in der Akquise war (kein Interesse, zurück im Pool) für die Oberfläche – Tag in Ortszeit
- `akq_eintrag(l, blaetter, verlauf)` – Ein Kontakt für die Oberfläche – die Zeile eines Interessenten (crm_zeile, art „akquise“), damit das Kunden-Pop-up ihn zeigt.
- `akq_eintraege(zeilen, blaetter)` – Mehrere Kontakte für die Oberfläche – Kundenblätter und Verlauf dafür einmal gelesen
- `akq_eintrag_von(id)` – Ein gezogener Kontakt als Eintrag (nach dem Speichern an die Oberfläche zurück) – null, wenn er nicht (mehr) in Arbeit ist
- `akq_start(me)` – Reiter „Akquise“: die gezogenen Kontakte (eigene; mit crm.master alle), Größe des Pools und Übernahmen dieses Monats (die Herkunft steht im Kundenblatt des …
- `akq_pool(q, me)` – Poolsuche nach der Suchregel der Plattform (such_passt) in Firma, Ort, PLZ, Ansprechpartner, Telefon, Hinweis – bei einem zusammengefassten Kontakt auch in …
- `akq_im_pool(doc, ids)` – Gewählte Kontakte des Pools für Zusammenfassen und Löschen als Menge ihrer Schlüssel – 409, wenn einer nicht (mehr) im Pool ist (dann ändert sich nichts)
- `akq_zusammenfassen(ids, haupt, me)` – Kontakte des Pools zusammenfassen (crm.master, prüft die Aktion): $haupt bleibt als Kontakt, die übrigen aus $ids werden seine Standorte (mit ihren eigenen …
- `akq_loeschen(ids)` – Kontakte aus dem Pool löschen (crm.master, prüft die Aktion) – mit Kundenblatt und Verlauf, falls sie schon in der Akquise waren; nicht umkehrbar (die …
- `akq_ziehen(ids, me)` – Kontakte aus dem Pool ziehen: nur was noch im Pool ist – inzwischen von jemand anderem gezogene werden genannt, nicht gezogen.
- `akq_speichern(b, me)` – Kontakt anlegen (gehört gleich dem Anlegenden – oder mit „pool“ in den Pool) oder die Firmendaten eines gezogenen Kontakts ändern (wer ihn gezogen hat oder …
- `akq_stand_setzen(b, me)` – Ergebnis eines gezogenen Kontakts: „kein“ Interesse (mit Grund), zurück in den „pool“, oder wieder „offen“ (aufnehmen).
- `akq_ins_crm(zeilen, me, vertreter, zuweisung)`
- `akq_uebernehmen(id, me)` – Ins CRM übernehmen: der gezogene Kontakt wird Interessent des Vertreters, der ihn gezogen hat (akq_ins_crm)
- `akq_zuweisen(ids, vertreter, me)` – An einen Verkäufer geben (Inhaber 04.12.2026; Recht crm.master, prüft die Aktion): gewählte Kontakte aus dem Pool oder der Akquise (gezogen, auch „kein …

**Import einer Liste (Excel, erstes Tabellenblatt als Raster vom Browser)**

- `akq_zelle(v)` – Zelle als Text: gesäubert wie jede Eingabe des CRM (crm_text), Zeilenumbrüche und mehrfache Leerzeichen zu einem Leerzeichen
- `akq_spalten(kopf)` – Kopfzeile → Feld => Spaltennummer
- `akq_bereich(angabe)` – Bereich einer Zeile: der genaue Name, sonst der Bereich, dessen übliches Wort (AKQ_BEREICH_WORTE) in der Angabe zuerst vorkommt („Eventcatering; Gastronomie“ …
- `akq_import_zeilen(grid, spalten, standard)` – Raster → Zeilen der Datei, noch ohne Abgleich: [Zeilennummer der Datei, Firmendaten, Bereich]; Leerzeilen entfallen.
- `akq_import(b, me, uebernehmen)`

## `app/api/module/crm/cockpit.php`

_CRM · Mein Cockpit, Master-Cockpit und die Zahlen im Kunden-Pop-up – Reiter „Kennzahlen“ und Karte „Zuletzt gekauft“ der Übersicht (Auftrag des Inhabers 01.11.2026, Aufteilung 02.12.2026)._

- `crm_kundenbild()` – Schnittstelle des Controllings laden (nur, wenn das CRM Zahlen braucht)
- `crm_zahlrechte(me)` – Welche Zahlen darf der Mitarbeiter sehen?
- `crm_um(w, r)` – [Umsatz, Menge] → nur die erlaubten Werte: umsatz (Cent), menge (Tausendstel kg)
- `crm_zahlen_filtern(x, r)` – Felder umsatz…/menge… (auch in Listen darin) ohne das jeweilige Recht entfernen
- `crm_cockpit_ansicht(me, wunsch)` – Ansicht: 'vertreter' (Nummer), 'master' (alle), 'ohne_vertreter' (Master: Kunden ohne Vertreter) oder 'ohne' (kein Vertreter zugeordnet, kein Master-Recht: …
- `crm_signal_kunden(me)` – Kunden mit Signal im eigenen Bereich – Auswahl „Mit Signal“ der Kundenliste, unabhängig von der Ansicht des Cockpits: der eigene Vertreter, mit crm.master …
- `crm_im_bereich(c, a)` – Gehört der Kunde der Verwaltung zur Ansicht?
- `crm_signal_gewicht(s, r)` – Reihenfolge der Signale je Art: wirtschaftlich größte zuerst – nach dem, was der Mitarbeiter sehen darf (€, sonst kg)
- `crm_cockpit(me, wunsch)` – Cockpit der Ansicht: Kennzahlen (Monat und Jahr bis zum Stand mit Vorjahr, 365 Tage), Signale, Top-Kunden und – im Master-Cockpit – die Vertreter im …
- `crm_cockpit_mhd(a, stamm)` – Kachel „MHD-Ware“ (Recht crm.mhd_ware, Inhaber 01.12.2026; ersetzt den Reiter): Kunden der Ansicht, die Artikel der MHD-Liste des Bestands in den letzten 3 …
- `crm_cockpit_vergleich(stamm, kb, r, blaetter)` – Master-Cockpit: je Vertreter (und „ohne Vertreter“) aktive Kunden (Status im CRM), Umsatz/Menge im Monat mit Vorjahr und in 365 Tagen, Signale
- `crm_kunde_umsatz(me, key)` – Kunden-Pop-up („Zuletzt gekauft“ in der Übersicht, Reiter „Kennzahlen“): Umsatz und Menge (365 Tage mit Vorjahr), Monate mit Vorjahr, letzter Kauf, Rhythmus, …

## `app/api/module/crm/crm.php`

_CRM · Vertrieb: Daten und Regeln des Moduls „crm“ (Oberfläche crm.intern, Aktionen in app/api/aktionen/crm.php) Kundenstammdaten (Nummer, Firma, Anschrift, Telefon, E-Mail, Vertreter, Gruppe, aktiv) gehören der …_

- `crm_rhythmen()` – Anruf-Rhythmen (Wiedervorlage „Wann“) wie in der bisherigen Vertriebsliste

**Laden und Schreiben**

- `crm_kunden_doc()`
- `crm_interessenten_doc()`
- `crm_aktivitaeten_doc()`
- `crm_schreiben(name, doc)`
- `crm_id(praefix)`

**Stammdaten der Verwaltung (nur lesend, Schnittstelle des Eigentümers)**

- `crm_vertreter()`
- `crm_gruppe_aus(c)`
- `crm_stammkunden()` – Kunden der Verwaltung im CRM: Kunden-ID → Kunde, ohne die Gruppen aus CRM_GRUPPEN_AUS (überall im CRM: Liste, Cockpit, Karte, Wiedervorlagen, CSV, Pop-up, …
- `crm_nr_aus()` – Kundennummern (code_key) der ausgeblendeten Gruppen: ihre Umsätze zählen auch in den Summen des Master-Cockpits nicht
- `crm_interessent(key)` – Interessent des CRM oder gezogener Kontakt der Akquise (Schlüssel „i…“, akquise.php) – null, wenn es ihn nicht gibt
- `crm_schluessel_gueltig(key)` – Ist der Schlüssel ein Kunde der Verwaltung, ein Interessent des CRM oder ein gezogener Kontakt der Akquise?
- `crm_firma_nr(key)`
- `crm_ist_aktiv(key)` – Aktiv-Stand eines Kunden laut Verwaltung bzw. eines Interessenten – Grundlage des Status, solange im CRM keiner gesetzt ist (Kontakte der Akquise haben kein …

**Prüfen der Eingaben**

- `crm_datum(v, was)`
- `crm_zahl(v, was, menge)` – Zahl ab 0 oder null (leer).
- `crm_wahl(v, erlaubt, was, leer)`
- `crm_text(v, max, was)`
- `crm_email(v, was)`
- `crm_kontakte(v)`
- `crm_interessen(v)` – „Interessiert sich für“: je Eintrag Bausteine (b, z. B. Rind, Südamerika, Kugel) und ein freier Hinweis (t: Menge, Rhythmus)
- `crm_bausteine()` – Vorschläge für die Bausteine: die feste Grundliste und unter „Weitere“ alles, was schon einmal eingetragen wurde
- `crm_website(v)` – Website im Kundenblatt: eine Adresse wie www.firma.de oder https://firma.de/shop – ohne Leerzeichen, mit Punkt im Namen, nur http(s).
- `crm_felder()` – Felder eines Kundenblatts: Name => [Bezeichnung, Prüfung, im Protokoll mit Wert]
- `crm_standard(status)` – Standardwerte eines Kundenblatts (nichts gespeichert = Standard); „Aktiv in der Wiedervorlage“ folgt dem Status
- `crm_termin_nach(rhythmus, tag)` – Erster Termin eines Anruf-Rhythmus nach dem Tag $tag (JJJJ-MM-TT), Regel wie naechsterAnruf() in crm.js; null ohne festen Wochentag (kein Rhythmus, „Monatlich“)
- `crm_erledigt_gilt(e)` – „Erledigt“ gilt für den aktuellen Termin, also bis zum nächsten laut Wann/Wann 2; ohne festen Wochentag unbegrenzt.
- `crm_blatt(e, interessent, aktiv)` – Gespeichertes Kundenblatt auf bekannte Felder beschränken (ältere/neuere Fassungen bleiben lesbar, GR-006).

**Interessenten**

- `crm_land_de(land)` – Anschrift in Deutschland: Land leer oder eine der üblichen Schreibweisen (PLZ-Prüfung, Karte, Import der Akquise)
- `crm_plz_pruefen(plz, land, alt)`
- `crm_fremd_geaendert(b, alt, felder)` – Hat inzwischen jemand anderes gespeichert?
- `crm_interessent_pruefen(b, alt)`

**Liste für die Oberfläche**

- `crm_zeile(i, art, aktiv, blaetter, aktivitaeten)` – Eintrag ohne Stammdaten der Verwaltung – Interessent oder Kontakt der Akquise (akquise.php): eine Form für die Oberfläche
- `crm_liste()` – Kunden der Verwaltung und Interessenten mit Kundenblatt; Angebote nur als Namen (Schnittstelle des Angebots). aktiv = Status nicht „Inaktiv“ (Karte, …

**Schnittstelle für den Kunden-Dialog der Verwaltung (Inhaber 01.12.2026)**

- `crm_vertrieb_auswahl(me)`
- `crm_vertrieb_pruefen(felder, me)` – Eingaben prüfen (vor dem Speichern der Stammdaten, damit nichts halb gespeichert wird) – null = nichts zu ändern
- `crm_vertrieb_setzen(id, neu, me)` – Geprüfte Felder ins Kundenblatt schreiben – wie crm_kunde_save (nur geänderte Felder, Protokoll ohne Inhalte außer Auswahl)
- `crm_kunde_status(id, c, blaetter)` – Status eines Kunden der Verwaltung (Cockpit: „aktive Kunden“ = Status Aktiv)
- `crm_startseite(me)` – Startseite des Dashboards („Heute für Sie“, lib/startseite.php): Wiedervorlagen der eigenen Kunden und Interessenten (wie „Mein Cockpit“: Vertreter oder …
- `crm_karte_punkte()` – Karte: Koordinaten der Anschriften aus dem Adressverzeichnis des Servers (lib/adressen.php) – je Kunde bzw. Interessent [Breite, Länge, 'h' \| 's'] …
- `crm_empfaenger(c, an)` – Empfänger für „Angebot senden“ (Inhaber 02.12.2026): nur Adressen dieses Kunden – die allgemeine Adresse der Stammdaten (Anrede wie bisher mit dem …
- `crm_aktivitaet_schreiben(key, art, notiz, me, naechster, faellig)` – Aktivität in den Verlauf (Schnappschuss von Firma und Kundennummer, GR-106): setzt „Letzter Kontakt“, bei einer Bestellung auch „Letzter Auftrag“, und bei …
- `crm_aktivitaet_aus(a)` – Aktivität für die Oberfläche (ohne interne Kennungen der Person)
- `crm_protokoll_aenderungen(key, nr, alt, neu)` – Protokolleintrag (GR-106 unberührt): ohne Kontaktdaten und Notizen – nur Kundennummer, Feld und bei Auswahlfeldern der Wert
- `crm_csv(liste, vertreter)` – CSV (Semikolon, UTF-8 mit BOM – öffnet in Excel direkt richtig)
- `crm_mhd_zeitraum(monate, heute)` – Zeitraum „letzte n Monate“ bis heute (einschließlich): Beginn am Tag nach dem gleichen Tag n Monate früher – am Monatsende ohne Überlauf (31.05. → ab 01.03., …
- `crm_mhd_liste()`
- `crm_artikel_code(v)`
- `crm_mhd_artikel(code, liste)` – Artikel mit MHD-Angaben (aus der MHD-Liste) bzw. Name aus den Umsatzdaten
- `crm_schluessel_menge()` – Alle gültigen Schlüssel (Kunden der Verwaltung und Interessenten) mit [Firma, Kundennummer, aktiv] – einmal gelesen statt je Schlüssel …
- `crm_mhd_schritt(a)` – Text des nächsten Schritts für die Wiedervorlage („MHD-Ware anbieten: Rinderhüfte (40100), MHD 06.11.“)

## `app/api/module/crm/einzelangebot.php`

_CRM · Einzelangebot beim Kunden (Auftrag des Inhabers 01.11.2026): im Kunden-Pop-up Einzelangebote des Kunden ansehen, anlegen, bearbeiten, im Portal freigeben, als PDF ansehen und per E-Mail senden – wie in der …_

- `crm_einzel_recht(art, write)` – Recht prüfen: einzelangebote.<sehen\|bearbeiten> und CRM ansehen
- `crm_angebot_fuer(key, schreibt)` – Empfänger eines Angebots zum Schlüssel (Einzelangebot und Angebotslink): der Kunde der Verwaltung – oder, ohne Kundenzugang (ohneZugang), ein Interessent …
- `crm_angebot_pdf_recht(me, c)` – Wochen- bzw. Kundenangebot als PDF (ansehen und senden): Es nennt die Preise des Kunden, darum nur mit Zugang zum Angebot (Inhaber 02.01.2027, GR-002).
- `crm_einzel_von(c, id)` – Einzelangebot dieses Kunden (sonst 404 – auch wenn es einem anderen Kunden gehört)
- `crm_einzel_artikel(me)` – Artikel für die Suche: Nummer, Name, Fleischart, Wochenpreis, im Angebot, Bestand (nur mit bestand.sehen) – ohne Partien und EK

## `app/module/crm/akquise.js`

_STAFL-Plattform · CRM · Akquise (Inhaber 03.12.2026) Reiter „Akquise“: mögliche Kunden gewinnen – aus dem Pool ziehen, bearbeiten, ins CRM übernehmen._

- `mit(CK)`
- `laden()`
- `veraltet()` – Der Server kennt den Kontakt nicht mehr (ein Kollege mit Master-Recht hat ihn zurückgelegt oder übernommen): neu laden
- `gruppeVon(k)` – Dringlichkeit eines offenen Kontakts: Wiedervorlage fällig oder noch nie angesprochen → heute
- `zahl()` – Zahl am Reiter: eigene Kontakte, die heute dran sind
- `suchText(k)`

**Reiter**

- `zeile(k)`
- `sicht()` – Was der Reiter zeigt: Kontakte der Ansicht (basis = offene der Ansicht für die Zahlen), gefiltert und nach Wiedervorlage geordnet
- `zeichne(host, CK)`

**Leiste über der Übersicht eines Kontakts (Kunden-Pop-up)**

- `leiste(k, CK)`
- `sicher(kn, frage, e)` – Zweiter Klick bestätigt (wie „Entfernen“ beim Ansprechpartner)
- `standSetzen(key, stand, grund)`
- `uebernehmen(key)`
- `zuweisen(ids, vt, ausLeiste)` – An Verkäufer geben: die Kontakte werden Interessenten des Vertreters (Antwort: ihre Einträge der Kundenliste) – aus dem Pool-Fenster (mehrere) oder aus der …

**Fenster „Aus dem Pool“ (zuweisen oder ziehen)**

- `poolMeldung(t)`
- `poolFuss()` – Fuß des Fensters nach der Auswahl: „Ziehen“ und – mit „Master-Cockpit“, wie der Import – die Pflege des Pools: ab einem gewählten Kontakt löschen, ab zwei …
- `poolPflegen(kn, aktion, e)` – Gewählte Kontakte zusammenfassen bzw. löschen – zweiter Klick bestätigt; danach die Liste neu
- `poolOeffnen()`
- `poolSuchen()`
- `poolZeichnen()`
- `ziehen(ids, oeffnen)`

**Fenster „Neuer Kontakt“ / „Firmendaten bearbeiten“**

- `kontaktDialog(k, ausKunden)`
- `doppeltZurueck()` – Hinweis „gibt es schon“ zurücknehmen (Fenster geöffnet, Firma oder PLZ geändert): der Server prüft beim Speichern neu
- `kontaktSpeichern()`

**Fenster „Liste in den Pool importieren“**

- `impMeldung(t, art)`
- `impZurueck()`
- `importDialog()`
- `dateiLesen(f)`
- `importieren()`

## `app/module/crm/cockpit.js`

_STAFL-Plattform · CRM · Cockpit (Auftrag des Inhabers 01.11.2026)_

**Zahlen (Umsatz in Cent, Menge in Tausendstel kg)**

**Bereich der Ansicht (für Wiedervorlagen und Aktivitäten aus crm_start)**

- `imBereich(k, d)`
- `heuteDran(liste, d)` – Heute dran: fällige Wiedervorlagen (überfällige zuerst), Interessenten aus der Akquise, Anrufe laut Rhythmus, Bestellpausen (Signal des Servers; die Kachel …
- `schonKontakt(bereich, dran)` – „Heute schon Kontakt“: alle Kunden der Ansicht mit Kontakt von heute, der jüngste zuerst – dazu der wichtigste Grund, aus dem sie heute noch dran sind (dran …

**Laden**

- `startWahl()` – Erste Ansicht: null = Standard des Servers (eigener Vertreter, sonst der erste); der gemerkte nur mit Master-Recht ohne eigenen Vertreter und nur, solange es …
- `laden(wahl)`
- `zeichne(host, c)`

**Bausteine**

- `kachel(titel, wert, sub, x, cls)`
- `pauseText(s)`
- `wenigerText(s)`
- `wegText(s)`
- `heuteZeile(h)`
- `kontaktZeile(x)` – Zeile unter „Heute schon Kontakt“: Grund (sonst „Kontakt“), Kunde, was heute war und von wem, rechts Haken mit Uhrzeit
- `signalZeile(s)`
- `balken(reihe)` – Zwölf Monatsbalken (Umsatz, sonst Menge); der laufende Monat (bis zum Stand) heller
- `aktivitaeten(liste, titel)`

**Kopf mit Umschalter (Master)**

- `kopf(d, n)`

**Cockpit zeichnen**

- `rendern()`
- `heuteKarte(heute, pausen, schon)` – Kachel „Heute dran“: oben, wer noch offen ist (Wiedervorlagen, Akquise, Anrufe), darunter die Gruppe „Bestellpausen“ (zugeklappt, bleibt beim Neuzeichnen …
- `mhdKarte(d)` – Kachel „MHD-Ware“: Kunden der Ansicht (dringendstes MHD zuerst, Reihenfolge vom Server) mit ihren Artikeln kurz vor Ablauf
- `mhdWiedervorlage(knopf)` – Wiedervorlage für heute: je Artikel des Kunden „MHD-Ware anbieten: …“ (Text und MHD bildet der Server)
- `wertEuro(s)` – Wirtschaftliches Gewicht eines Signals in Cent (Master: Sortierung „Auffällige Kunden“)
- `topKunden(d)`
- `vergleich(d)`

**Bedienung**

**Kunden-Pop-up: „Zuletzt gekauft“ (Übersicht) und Reiter „Kennzahlen“ – ein Abruf für beide**

- `umsatz(key, c, ziel)` – ziel.gekauft: leere Karte der Übersicht, ziel.kennzahlen: Reiter – beide füllt nur diese Datei (laden, Fehler, Zahlen)
- `umsatzZeichnen(ziel, u)`
- `gekauft(u)` – „Zuletzt gekauft“: letzter Kauf mit Rhythmus, das wichtigste Signal als eine Zeile, die letzten Liefertage mit ihren Artikeln (nur Namen – keine Beträge oder …
- `kennzahlen(host, u)` – Reiter „Kennzahlen“: Hinweise, Kacheln, Monatsbalken mit Vorjahr, Top-Artikel, „Auffällig bei Artikeln“
- `artikelTabelle(x, r)`
- `auffaellig(x)`

## `app/module/crm/crm.js`

_STAFL-Plattform · CRM · Vertrieb Cockpit, Kunden, Wiedervorlagen (Anruf-Rhythmus), Karte und Auswertung – nach der Vertriebs-CRM-Musterdatei._

- `api(action, body, query)`
- `toast(text, fehler)`

**Datum, Zahlen, Namen**

- `telTeile(n)` – Vorwahl und Rufnummer einer gespeicherten Nummer: die erste Zifferngruppe mit 0 vor einem Leerzeichen, „/“ oder „-“; die Rufnummer ohne Gliederung, eine …
- `telAnzeige(n)` – Telefonnummern überall gleich zeigen, gespeichert bleibt die Eingabe: Vorwahl, dann die Rufnummer in Viererblöcken von links – leichter ins Telefon …
- `kontaktListe(k)` – Ansprechpartner eines Kunden: die des Kundenblatts (i = Stelle; der erste ist der Hauptansprechpartner, haupt), danach Namen aus den Stammdaten bzw. der …
- `anrufNummern(k)` – Alle Nummern eines Kunden mit Inhaber: Zentrale, dann je Ansprechpartner (Hauptansprechpartner zuerst); gleiche Ziffern einmal, die erste gewinnt (Menü …
- `kontaktZelle(k)` – Spalte „Kontakt“ (Kundenliste, Wiedervorlagen): Zentrale, Hauptansprechpartner mit seinen eigenen Nummern, weitere als Hinweis – jede Nummer steht bei ihrem …
- `kw(d)` – Anruf-Rhythmus: in wie vielen Tagen ist der nächste Termin?
- `naechsterAnruf(r)`
- `terminPasst(k, w)` – Termin-Filter: „heute“ und „offen“ nach dem Anruf-Rhythmus, die übrigen nach dem Datum der Wiedervorlage

**Kopf, Anmeldung, Thema**

- `fehler(text)`
- `zeigeAnmeldung(ziel)`

**Reiter**

- `zeigeTab(tab)`
- `amOrt(neu)` – Neu zeichnen, ohne dass die Liste springt (Inhaber 04.12.2026): Bildlauf der Seite und der Tabellen im offenen Reiter bleibt – für alles, was die Liste …
- `zeichne()`

**Daten**

- `setzeDaten(d)`
- `ersetze(k)` – Eintrag nach dem Speichern ersetzen (Server liefert den ganzen Eintrag zurück)
- `speichereFelder(key, felder, vorher)` – vorher: Stand der Ansprechpartner beim Öffnen – der Server lehnt mit 409 ab, wenn jemand sie inzwischen geändert hat; die Basis steht dann auf seiner …

**Cockpit (cockpit.js): Mein Cockpit, Master-Cockpit**

- `kpi(titel, w, zusatz, cls)`
- `cockpit()`
- `akquise()` – Akquise (akquise.js): Pool möglicher Kunden, „Meine Akquise“, Übernahme ins CRM

**Kunden**

- `kundenListe()`
- `v2Zelle(k)`
- `wannZelle(k)` – Wann (Anruf-Rhythmus der Wiedervorlage) und darunter „Wiedervorlage 2“ (zweiter Rhythmus) – beide direkt in der Liste änderbar (Inhaber 02.12.2026)
- `suchText(k)` – Durchsuchbarer Text eines Kunden (Kundenliste und Kartensuche), zwischengespeichert bis zum nächsten Laden
- `kundenChips()` – Auswahl „Meine Kunden · Alle · Mit Signal“ – eigene Funktion, weil die Signale nach dem Start nachkommen (signaleLaden)
- `signaleLaden()` – Kunden mit Signal im eigenen Bereich (eigener Vertreter, mit Master-Recht sonst alle) – nach dem Start nachgeladen, damit die Liste nicht auf die Umsatzdaten …
- `kunden()`

**Wiedervorlagen (Anrufliste)**

- `wvReihenfolge()`
- `wvListe()`
- `wiedervorlagen(nurTabelle)`

**Karte (eigene Zeichnung, Web-Mercator wie die Auswertung der Verwaltung)**

- `ladeGeo()`
- `ladeAdressen()` – Genaue Lage der Anschriften (crm_karte: Adressverzeichnis auf dem Server, OpenStreetMap) – höchstens einmal pro Minute neu; fehlt das Verzeichnis oder …
- `kartenPlz(k)` – PLZ eines Kunden für die Karte: nur Deutschland (5-stellig; 4-stellig ohne Land = führende 0 fehlt)

**Nielsen-Gebiete (Bundesländer zusammengefasst, nielsen.json)**

- `imRing(lon, lat, ring)`
- `inFlaeche(lon, lat, g)`
- `gebietVon(lon, lat)` – Nielsen-Gebiet eines Punkts; knapp außerhalb der vereinfachten Grenzen (Küste, Grenzorte) das nächstgelegene
- `kundenLage(k, lagen)` – Lage eines Kunden: genaue Anschrift (Hausnummer bzw. Straße), sonst Mittelpunkt der PLZ, sonst null
- `kartenPunkte(lagen)` – Punkte der Karte: gleiche Lage = ein Punkt. id: „a<Breite>,<Länge>“ bzw. die PLZ; genau: 'haus' \| 'strasse' \| 'plz'. proGebiet zählt alle Kunden der Auswahl …
- `gebietsFlaechen(proGebiet)`
- `gebietsPfade(sammlung)` – Gebiete als SVG-Pfade der eigenen Zeichnung (gleiche Projektion wie die Punkte)
- `seitenVerhaeltnis(b)`
- `karte()`
- `detailkarteZeigen(punkte, kamera, flaechen)` – Detailkarte (Straßen, Gebäude) statt eigener Zeichnung, wenn die Kartendatei auf dem Server liegt und der Browser WebGL kann – sonst bleibt die Übersichtskarte.
- `kartenGenauigkeit(zahl, stand)` – Hinweis unter der Karte: wie genau die Punkte liegen
- `kartenPopZu()`
- `kartenAusschnitt()`
- `gebietZeigen(id)` – Ausschnitt eines Nielsen-Gebiets (Detailkarte bzw. eigene Zeichnung)
- `gebieteAktualisieren()` – Schalter „Gebiete zeigen“: Flächen neu, ohne die Karte neu aufzubauen

**Kundensuche auf der Karte**

- `suchTreffer(zeigen)`
- `zeigeKunde(key)` – Gefundenen Kunden zeigen: Filter so stellen, dass er sichtbar ist, hinzoomen, Infokarte öffnen
- `kartenZoom(f, cx, cy)`
- `kartenPos(ev)`
- `kartenPop(plz, kundeKey)`

**Auswertung**

- `auswertung()`

**Kundenblatt**

- `feld(label, name, k, typ, attr)`
- `auswahl(label, name, k, liste, leer)`
- `kontaktKarten(k)` – Ansprechpartner im Kundenblatt als Karten: nur was hinterlegt ist, Nummern mit Art und anklickbar; Namen aus den Stammdaten als eigene Karte (übernehmbar).
- `kopfMenue(cls, ico, titel, l)` – Knöpfe „Anrufen“ und „E-Mail“ im Kopf des Kunden-Pop-ups: ein Ziel direkt als Link, mehrere als Menü mit Namen. l: [{ href, wer, art, text, knopf }] – knopf …
- `mailAdressen(k)` – Adressen des Kunden: allgemeine Adresse der Stammdaten, dann jeder Ansprechpartner mit Adresse (Inhaber 02.12.2026); gleiche Adresse einmal, die erste …
- `stammdaten(k)`
- `kundenblattHtml(k)` – Reiter „Kundenblatt“ (Entwurf des Inhabers 03.12.2026): links Vertrieb in Gruppen und die Ansprechpartner, rechts die Stammdaten (aktiv/inaktiv laut …
- `kuReiter(k)`
- `kuTabZeigen(tab)`
- `oeffne(key, tab)`
- `kopfAktionen(k)`

**Übersicht im Kunden-Pop-up (Inhaber 02.12.2026: Gesprächsnotizen zuerst, Statistik im Reiter „Kennzahlen“)**

- `notizZurueck(w)`
- `uebersichtHtml(k)`
- `schnellWv()` – Wiedervorlage schnell: morgen, nächster Freitag (heute Freitag: in einer Woche), in 1 oder 2 Wochen – Datum steht am Knopf
- `notizForm(k)`
- `naechsterSchritt(k)`
- `ansprechpartner(k)` – Karte „Ansprechpartner“ – in der rechten Spalte immer zuoberst (Inhaber 03.12.2026); je Person die Nummern und darunter die E-Mail, bei der Zentrale die …
- `uebersichtNeu(k)` – Übersicht nach Änderungen im Kundenblatt: Karten aus k.crm neu – die angefangene Notiz bleibt stehen
- `kontakteNeuZeichnen(k)` – Nach dem Speichern von Ansprechpartnern: Karten, Menüs „Anrufen“ und „E-Mail“, Übersicht und die Liste dahinter neu zeigen

**Fenster „Ansprechpartner“ (anlegen, ändern, entfernen, Hauptansprechpartner)**

- `kontaktDialog(i, vorlage)`
- `ktMeldung(text)`
- `kontakteSpeichern(liste, vorher)` – Liste mit „vorher“ speichern, höchstens ein Aufruf zur Zeit
- `kontakteGespeichert(k, text)` – Nach dem Speichern: Karten neu, Fokus auf „+ Ansprechpartner“ – der Knopf, der das Fenster geöffnet hat, ist mit den Karten weg
- `speichereKontakt(entfernen)`
- `hauptKontakt(i)`
- `ladeVerlauf(key)`
- `verlaufZeigen(alle)` – Verlauf der Übersicht: die neuesten VERLAUF_ANFANG Einträge, „Ältere anzeigen“ zeigt alle
- `blattStatus(text, art)`
- `neueAktivitaet(a)` – Neue Aktivität in den Daten der Seite (Cockpit „letzte Aktivitäten“, Statistik)

**Interessent**

- `neuerInteressent()` – Knopf „Interessent“ und Schnellaktion „#kunden/neu“ (Inhaber 04.12.2026): Fenster „Neuer Interessent“ von akquise.js – der Interessent steht danach in der …
- `interessentDialog(k)`
- `speichereInteressent()`

**Klicks**

- `kuSchliessenOk()`
- `exportieren()`

**Start**

- `laden()`

## `app/module/crm/einzelangebot.js`

_STAFL-Plattform · CRM · Einzelangebot beim Kunden (Kunden-Pop-up, Reiter „Angebote“; Auftrag des Inhabers 01.11.2026) Wie in der Angebotsübersicht des Eingabebereichs_

- `zahl(v, art)` – Zahl aus deutscher Eingabe („12,50“, „1.234,5“; bei Mengen auch „1.200“ = 1200) – wie im Eingabebereich
- `statusPille(a)`
- `summen(pos)` – Summe der Positionen mit Menge und Preis (wie der Server: Cent je kg × kg)
- `api(...a)` – Antwort des Servers; null, wenn inzwischen ein anderer Kunde offen ist – sonst stünde das Angebot des einen beim anderen
- `vorgang(fn)` – Ein Vorgang zur Zeit, der Reiter ist solange gesperrt: ein Doppelklick auf „Speichern“ legte sonst zwei Angebote an, und Eingaben während des Speicherns …

**Laden**

- `liste()`
- `oeffnen(id)`
- `standMerken()` – „Per E-Mail senden“ schickt den Stand mit, der im Fenster steht – nicht den der Liste, den ein Kollege inzwischen überholt hat
- `artikelLaden()`

**Zeichnen**

- `zeichnen()`
- `listeHtml()`
- `positionZeile(p, i)`
- `editor()`
- `meldung(t, art)`
- `geaendert()`

**Artikelsuche**

- `suchTreffer()`
- `hinzufuegen(a)`

**Speichern, Status, Löschen, E-Mail**

- `speichern()`
- `nachLaden()`
- `status(s)`
- `loeschen()`

## `app/module/crm/interessen.js`

_STAFL-Plattform · CRM · „Interessiert sich für“ (Inhaber 03.12.2026) Was einem Kunden, Interessenten oder Kontakt der Akquise wichtig ist – ohne Artikel: ein Interesse besteht aus Bausteinen (z._

- `pillen(k, CK, n)` – Kurzform für Listen (Akquise): die ersten Interessen als Marken, der Rest als Zahl

**Karte der Übersicht**

- `karte(k, CK)`
- `karteNeu(k)`

**Fenster „Interesse eintragen“**

- `meldung(t)`
- `oeffnen(i)`
- `treffer(t)` – Vorschläge zur Eingabe: gleich geschriebene zuerst, dann Wortanfang, dann Wortmitte (Suchregel der Plattform)
- `vorschlag()`
- `zeichne()`
- `nimm(w)` – Baustein übernehmen – in der Schreibweise der Liste, wenn es ihn dort gibt; false, wenn er nicht passt (Interesse voll, zu lang)
- `teilen(letztesAuch)` – Eingabe am Komma teilen: jedes Stück wird ein Baustein.
- `eingabeLeeren()`
- `speichern(entfernen)`

## `app/module/crm/senden.js`

_STAFL-Plattform · CRM · Angebot senden (Kunden-Pop-up, Inhaber 02.12.2026) Karte „Angebote“ der Übersicht (Angebotslink des Kunden und gültige Einzelangebote, je „Senden“) und das Fenster „Angebot per E-Mail senden“ …_

- `linkZeile(k)`
- `zumSenden(k)` – Was sich senden lässt – Karte und Fenster zeigen dieselbe Liste: der Angebotslink zuoberst und die gültigen Einzelangebote (senden mit „Einzelangebote …

**Karte „Angebote“ der Übersicht**

- `inhalt(k)`
- `karteNeu()`
- `laden(key, neu)` – Einzelangebote laden – beim Öffnen eines anderen Kunden oder nach einem Versand ($neu)

**Fenster „Angebot per E-Mail senden“**

- `meldung(t, art)`
- `oeffnen(k, wahl, vorher)`
- `senden()`

## `tests/e2e/test_crm.py`

_CRM · Vertrieb (Modul crm, Oberfläche crm.intern unter /module/crm/)._

> Testdaten: Vertreter 11 Vera Vertrieb, 12 Tom Tour; Kundengruppe 5 Fleischereien Nord oh. Kondi. Kunden 900001 Musterfleischerei Nord (Hamburg, Kundenzugang, Angebot std), 900002 Beispiel Catering (Kiel, Vertreter 12 und 11), 900003 Probe Markt Ost (Dresden, PLZ ohne führende 0), 900004 Alpen Feinkost (Österreich, kein Kartenpunkt), 900005 Ruhender Handel (inaktiv), 900006 Test-Gastro Süd (ohne Vertreter). Nutzer: verena (sehen), bert (bearbeiten), xena (bearbeiten und exportieren), otto (ohne Recht), nora (sehen); für die MHD-Ware mia (sehen und MHD-Ware) und max (bearbeiten und MHD-Ware). MHD-Ware: Bestand relativ zu heute (700001 abgelaufen, 700002 in 3 Tagen, 700003 in 10 Tagen, 700004 in 30 Tagen = nicht in der Liste) und Umsatzzeilen ROH relativ zu heute (Käufe vor 10/40/70/120/200 Tagen für 3/6/12 Monate, Gutschrift, ohne Berechnung, Kunde 999999 ohne Stammsatz). Cockpit: Umsatzzeilen über zwei Jahre bis zum Stand (heute − 2), wöchentlich: 900001 kauft 40100 seit 70 Tagen nicht mehr, 900002 seit 35 Tagen nichts (Bestellpause), 900003 kauft −50 % zum Vorjahr, 900006 neu (vor 20 Tagen), 999999 ohne Stammsatz, Leergut; EK-Werte als Erkennungszahl (777777/888888). Nutzer vv (Vertreter 11), gf (Master), vk (nur kg), vn (ohne € und kg).

- `check(n, c, i)`
- `dokument(name)`
- `kunde(i, nr, firma, plz, ort, land, aktiv, vt, vt2, angebote, **extra)`
- `anmelden(user, pw, ip, breite, thema)`
- `kundenblatt_oeffnen(key)` – Kunden-Pop-up eines Kunden der Liste im Reiter „Kundenblatt“ öffnen
- `popup_schliessen()`
- `suche_eine(q, key)`
- `zelle()` – Spalte „Kontakt“: jede Nummer steht bei ihrem Besitzer (vorher zwei unabhängige Spalten, Firmennummer neben dem ersten Namen)
- `je_wert(sel, werte)`
- `rel_(iso)` – Abstand eines Datums zu heute wie relTag in crm.js („heute“, „in 3 Tagen“, „vor 5 Tagen“)
- `jahr_tippen(text_)`
- `halte_an(aktion)`
- `weiter(halten, aktion)`
- `vj(d_)`
- `summe(kunden, von, bis)`
- `kennzahlen_auf(pg)`
- `seite(user, pw, ip, breite, thema, kennzahlen, adresse)`
- `anruf_nach(rhythmus, am, **felder)`
- `cockpit(user, pw, ip, breite)`
- `neu_laden(pg)`

## `tests/e2e/test_crm_akquise.py`

_CRM · Akquise (Modul crm, Reiter „Akquise“ unter /module/crm/, Inhaber 03.12.2026)._

- `check(n, c, i)`
- `dokument(name)`
- `pool_roh(c, **q)`
- `pool(c, **q)` – ── Poolsuche ──
- `anmelden(user, pw, ip, breite, thema, warte)`
- `text(pg, sel)`
- `inhalt(pg, sel)`
- `marken(pg, sel)`
- `schliessen(pg, liste)`
- `zeilen(pg)`
- `breit(pg, sel)`
- `im_pool(firma, plz, ort, tel, **mehr)` – ── Pool pflegen (Inhaber 03.12.2026): Kontakte einer Zentrale zusammenfassen, Kontakte löschen – nur mit crm.master ──
- `mit_pause(route)` – Cockpit des Verkäufers: „Akquise“ unter „Heute dran“, Bestellpausen als eigene, zugeklappte Gruppe (Signal eingesetzt – die Regel der Bestellpause prüft …

## `tests/e2e/test_crm_akquise_angebot.py`

_CRM · Angebot an Interessenten und Kontakte der Akquise senden (Inhaber 03.12.2026)._

- `check(n, c, i)`
- `dokument(name)`
- `post(n0, n)`
- `inhalt(m)`
- `anmelden(user, pw, ip, breite)`
- `text(pg, sel)`
- `inhalt(pg, sel)`
- `breit(pg, sel)`
