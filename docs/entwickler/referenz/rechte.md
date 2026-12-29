# Referenz: Rechte

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: PERMS in app/api/lib/rechte.php, regeln/module.toml, regeln/berechtigungen.toml. Die CI prüft, dass diese Datei zum Code passt. -->

Administratoren haben alle Rechte. Standard = Rechte der Standardrollen ohne gespeicherte Änderung; eigene Rollen starten leer. Erklärung: [04-anmeldung-rechte.md](../04-anmeldung-rechte.md).

## Modulzugang

Für jedes Modul mit Kachel entsteht `<modul>.zugang` (lib/rechte.php, `perms_katalog`): Kachel im Dashboard und Oberfläche des Moduls; Standard: beide Standardrollen. Ohne ihn läuft keine Aktion des Moduls – auf keinem Host (`modul_zugang_durchsetzen` prüft das Modul des Hosts und das der Aktion). Ein Fachrecht allein öffnet den Bereich also nicht; Ausnahme sind die im Aktionsregister mit `zugang_gemeinsam` vermerkten Aktionen des gemeinsamen Eingabebereichs.

| Recht | Modul |
| --- | --- |
| `angebot.zugang` | Angebot |
| `bestand.zugang` | Bestand |
| `leergut.zugang` | Leergut |
| `crm.zugang` | CRM |
| `rewe.zugang` | REWE |
| `qs.zugang` | Qualitätssicherung |
| `einkauf.zugang` | Einkauf |
| `containerimport.zugang` | Container-Import |
| `import.zugang` | Import |
| `hr.zugang` | HR |
| `marketing.zugang` | Marketing |
| `controlling.zugang` | Controlling |
| `hausmeister.zugang` | Hausmeister |
| `versand.zugang` | Versand |
| `lernen.zugang` | Lernen |
| `verwaltung.zugang` | Verwaltung |
| `sicherheit.zugang` | Sicherheit |

## Rechte innerhalb der Module

| Recht | Modul | Bereich | Art | Bezeichnung | Standard | setzt voraus |
| --- | --- | --- | --- | --- | --- | --- |
| `angebot.bearbeiten` | Angebot | Angebot | bearbeiten | Entwurf bearbeiten (Preise, Artikel, Preisimport, frühere Version laden) | Bearbeiter | – |
| `angebot.veroeffentlichen` | Versand | Versand | bearbeiten | Angebot veröffentlichen (Wochenangebot und alle Kundenangebote zusammen) | Bearbeiter | – |
| `angebote.verwalten` | Angebot | Angebot | bearbeiten | Kundenangebote anlegen und umbenennen | Bearbeiter | – |
| `angebote.loeschen` | Angebot | Angebot | bearbeiten | Kundenangebote löschen, Wochenangebot nur für Kunden sichtbar machen | – | `angebote.verwalten` |
| `angebot.winab_export` | Angebot | Angebot | bearbeiten | Wochenangebot als CSV für WinAB exportieren (Artikelnummer und Preis des veröffentlichten Angebots) | – | – |
| `preisverlauf.sehen` | Angebot | Preisverlauf | sehen | Preisverlauf ansehen | Nur ansehen, Bearbeiter | – |
| `preisverlauf.bearbeiten` | Angebot | Preisverlauf | bearbeiten | Alte Angebotslisten hochladen und löschen | Bearbeiter | `preisverlauf.sehen` |
| `bestand.sehen` | Bestand | Bestand | sehen | Bestand mit Mengen und MHD ansehen | Nur ansehen, Bearbeiter | – |
| `bestand.einkaufspreise` | Bestand | Bestand | sehen | Einkaufspreise (EK) der Partien im Bestand ansehen | Bearbeiter | `bestand.sehen` |
| `bestand.mhd_senden` | Bestand | Bestand | bearbeiten | MHD-Liste per E-Mail an den Verkauf senden | Bearbeiter | `bestand.sehen` |
| `bestand.importieren` | Bestand | Bestand | bearbeiten | Bestandsliste hochladen | Bearbeiter | `bestand.sehen` |
| `stammdaten.sehen` | Verwaltung | Stammdaten | sehen | Stammdaten ansehen | Nur ansehen, Bearbeiter | – |
| `stammdaten.bearbeiten` | Verwaltung | Stammdaten | bearbeiten | Stammdaten bearbeiten | Bearbeiter | `stammdaten.sehen` |
| `einkauf.sehen` | Einkauf | Einkauf | sehen | Einkauf (Fehlmengen) ansehen | Nur ansehen, Bearbeiter | – |
| `einkauf.melden` | Einkauf | Einkauf | bearbeiten | Einkauf per E-Mail benachrichtigen | Bearbeiter | `einkauf.sehen` |
| `hr.antrag` | HR | HR | bearbeiten | Eigenen Urlaub und Gleittage beantragen | Nur ansehen, Bearbeiter | – |
| `hr.verwalten` | HR | HR | bearbeiten | Personalstelle: Urlaubsverwaltung pflegen | – | – |
| `hr.genehmigen` | HR | HR | bearbeiten | Anträge genehmigen oder ablehnen | – | – |
| `hr.uebersicht` | HR | HR | sehen | Urlaubsübersicht aller Mitarbeiter ansehen (nur Zahlen) | – | – |
| `hr.kalender` | HR | HR | sehen | Urlaubskalender: Urlaub der Kollegen der eigenen Abteilung sehen (ohne Tage und Konten) | – | – |
| `crm.sehen` | CRM | CRM | sehen | CRM ansehen: Kunden mit Ansprechpartnern, Status, Wiedervorlagen, Aktivitäten, Auswertung | – | – |
| `crm.bearbeiten` | CRM | CRM | bearbeiten | CRM bearbeiten: Kundenblätter (auch Segment und Wann im Kunden-Dialog der Verwaltung), Ansprechpartner, Interessenten, Aktivitäten erfassen | – | `crm.sehen` |
| `crm.exportieren` | CRM | CRM | bearbeiten | CRM-Liste mit Kontaktdaten als CSV herunterladen | – | `crm.sehen` |
| `crm.mhd_ware` | CRM | CRM | sehen | MHD-Ware: Kachel im Cockpit – Kunden, die Artikel kurz vor Ablauf kaufen (Liefertage, letzter Kauf aus den Umsatzdaten – keine Preise) | – | `crm.sehen` |
| `crm.master` | CRM | CRM | sehen | CRM: Master-Cockpit – alle Vertreter im Vergleich, Umschalter zur Verkäufer-Ansicht jedes Vertreters (Geschäftsführung) | – | `crm.sehen` |
| `crm.umsatz_euro` | CRM | CRM | sehen | CRM: Umsätze in € im Cockpit und im Kunden-Pop-up sehen (aus den Umsatzdaten, ohne Einkaufswerte; wirkt nur mit „CRM ansehen“) | Nur ansehen, Bearbeiter | – |
| `crm.umsatz_kg` | CRM | CRM | sehen | CRM: Mengen in kg im Cockpit und im Kunden-Pop-up sehen (aus den Umsatzdaten; wirkt nur mit „CRM ansehen“) | Nur ansehen, Bearbeiter | – |
| `marketing.sehen` | Marketing | Marketing | sehen | Redaktionsplan ansehen: Beiträge, Kalender, Board, Kampagnen, CSV | – | – |
| `marketing.bearbeiten` | Marketing | Marketing | bearbeiten | Beiträge und Kampagnen anlegen und ändern, kommentieren, zur Freigabe geben | – | `marketing.sehen` |
| `marketing.freigeben` | Marketing | Marketing | bearbeiten | Beiträge freigeben (veröffentlichungsbereit) und zurückstufen | – | `marketing.bearbeiten` |
| `marketing.verwalten` | Marketing | Marketing | bearbeiten | Einstellungen: Marken, Kanäle, Formate, Content-Säulen; Beiträge löschen | – | `marketing.bearbeiten` |
| `bestellungen.sehen` | Angebot | Bestellungen | sehen | Bestellwünsche mit Kundendaten ansehen | Bearbeiter | – |
| `bestellungen.bearbeiten` | Angebot | Bestellungen | bearbeiten | Bestellwünsche bearbeiten (Status, Notiz, E-Mail erneut senden) | Bearbeiter | `bestellungen.sehen` |
| `kunden.sehen` | Verwaltung | Kunden | sehen | Kundenstammdaten ansehen | – | – |
| `einzelangebote.sehen` | Angebot | Kunden | sehen | Einzelangebote für Kunden ansehen | – | `kunden.sehen` |
| `einzelangebote.bearbeiten` | Angebot | Kunden | bearbeiten | Einzelangebote erstellen, im Portal freigeben und per E-Mail senden | – | `einzelangebote.sehen` |
| `kunden.bearbeiten` | Verwaltung | Kunden | bearbeiten | Kunden anlegen, ändern, löschen, Zugänge und Einladungen | – | `kunden.sehen` |
| `wochenangebot.senden` | Versand | Versand | bearbeiten | Wochenangebot per E-Mail an Kunden senden | – | – |
| `sonderposten.senden` | Versand | Versand | bearbeiten | Sonderposten per E-Mail an Kunden senden | – | – |
| `protokoll.sehen` | Verwaltung | Verwaltung | sehen | Protokoll ansehen | – | – |
| `sicherheit.sehen` | Sicherheit | Sicherheit | sehen | Lagebild, Sicherheitsereignisse und Notfall-Zustand ansehen (nur lesen, mit IP-Adressen und Benutzernamen) | – | `sicherheit.zugang` |
| `sicherheit.notfall` | Sicherheit | Sicherheit | bearbeiten | Notfallmodus auslösen (Kunden sehen Wartung, Mitarbeiter ohne Administratorrolle werden ausgesperrt); beenden nur Administratoren | – | `sicherheit.zugang` |
| `controlling.umsatz_sehen` | Controlling | Controlling | sehen | Umsatzstatistik ansehen: Monatsmeldung je Vertreter und Auswertung nach Kunde und Artikel (aus den importierten Umsatzdaten) | – | `controlling.zugang` |
| `controlling.umsatz_ek` | Controlling | Controlling | sehen | Umsatzauswertung: Einkaufswerte, Deckungsbeitrag und Spanne je Kunde, Artikel und Gruppe sehen (nur zusammen mit „Einkaufspreise (EK) … ansehen“, GR-008) | – | `controlling.umsatz_sehen` |
| `controlling.umsatz_importieren` | Controlling | Controlling | bearbeiten | Umsatzdaten der Warenwirtschaft importieren (Verwaltung → Import, Kundenumsatztabelle) | – | `controlling.umsatz_sehen` |
| `controlling.bestand_sehen` | Controlling | Controlling | sehen | Bestandsverlauf ansehen: Bestand in kg je Tag, Entwicklung, Reichweite und Umschlag je Artikel und Gruppe (aus den hochgeladenen Bestandslisten) | – | `controlling.zugang` |
| `controlling.bestand_ek` | Controlling | Controlling | sehen | Bestandsverlauf: Lagerwert zum Einkaufspreis sehen (nur zusammen mit „Einkaufspreise (EK) … ansehen“, GR-008) | – | `controlling.bestand_sehen` |
| `controlling.arbeitszeit_sehen` | Controlling | Controlling | sehen | Arbeitszeit ansehen: Soll, Ist und Saldo je Mitarbeiter und Abteilung, Stempelfehler (aus dem importierten Zeitbericht der Zeiterfassung, Personaldaten mit Namen) | – | `controlling.zugang` |
| `controlling.arbeitszeit_importieren` | Controlling | Controlling | bearbeiten | Zeitbericht der Zeiterfassung importieren (Verwaltung → Import) | – | `controlling.arbeitszeit_sehen` |
| `leergut.sehen` | Leergut | Leergut | sehen | Leergutkonten ansehen: Salden, Bewegungen, Abstimmungen mit Fristen, Dachser-Abschreibungen, Bilanz, CSV | – | – |
| `leergut.bearbeiten` | Leergut | Leergut | bearbeiten | Leergut buchen: Bewegungen buchen und stornieren, Auszüge erfassen und bestätigen/widersprechen, Abschreibungen und Inventur pflegen | – | `leergut.sehen` |
| `leergut.verwalten` | Leergut | Leergut | bearbeiten | Leergut verwalten: Partner und Lademittel mit Werten pflegen, Datenpaket übernehmen | – | `leergut.bearbeiten` |
| `containerimport.eudr_sehen` | Container-Import | Container-Import | sehen | EUDR ansehen: Sendungen, Herkunftsbetriebe mit Karte, Risikoprofil, Dateien prüfen, GeoJSON für TRACES – umfasst auch die Container-Dokumente und die Kalkulation je Container mit Einkaufs- und Verkaufspreisen, Margen, Rückvergütung und WKZ | – | – |
| `containerimport.eudr_bearbeiten` | Container-Import | Container-Import | bearbeiten | EUDR bearbeiten: Herkunftsbetriebe einlesen und pflegen, Sendungen anlegen, Gegenprüfungen eintragen, Risikobewertung abschließen | – | `containerimport.eudr_sehen` |
| `rewe.sehen` | REWE | REWE | sehen | REWE: eigene Liste und Akten der eigenen Märkte ansehen (Wochenverlauf, Notizen) | – | – |
| `rewe.bearbeiten` | REWE | REWE | bearbeiten | REWE: eigene Märkte abfragen (Bestellungen der Woche), Notizen, Wiedervorlagen, Kaufbereitschaft, Dauerauftrag, Ansprechpartner | – | `rewe.sehen` |
| `rewe.alle` | REWE | REWE | sehen | Alle REWE-Listen sehen (mit „bearbeiten“ auch für andere abfragen, z. B. Vertretung) | – | `rewe.sehen` |
| `rewe.verwalten` | REWE | REWE | bearbeiten | REWE verwalten: Märkte anlegen, Zuweisung und Lieferweg ab KW, Lieferwege und Artikel, Excel-Listen übernehmen | – | `rewe.bearbeiten`, `rewe.alle` |
| `rewe.exportieren` | REWE | REWE | bearbeiten | REWE-Wochenabschluss: Bestellungen aller Listen, Excel für WinAB, „in WinAB erfasst“ | – | `rewe.alle` |
| `qs.sehen` | Qualitätssicherung | Qualitätssicherung | sehen | QM-System ansehen: Dokumente mit Versionen, QM-Handbuch, Prüfplan mit Nachweisen, Maßnahmen, CSV | – | – |
| `qs.nachweis` | Qualitätssicherung | Qualitätssicherung | bearbeiten | Kontrollen durchführen: Nachweise für die eigenen (zugewiesenen) Prüfungen erfassen | – | `qs.sehen` |
| `qs.bearbeiten` | Qualitätssicherung | Qualitätssicherung | bearbeiten | QM-System bearbeiten: Dokumente anlegen und überarbeiten (Entwurf, zur Prüfung geben), Nachweise aller Prüfungen erfassen und stornieren, Maßnahmen erfassen | – | `qs.nachweis` |
| `qs.freigeben` | Qualitätssicherung | Qualitätssicherung | bearbeiten | QM-System prüfen und freigeben (QMB, Geschäftsführung): Dokumente prüfen, freigeben, einziehen, als überprüft vermerken (nie eigene Entwürfe prüfen), Handbuch und Prüfplan ändern, Maßnahmen als wirksam abschließen | – | `qs.bearbeiten` |
| `qs.verwalten` | Qualitätssicherung | Qualitätssicherung | bearbeiten | QM-System verwalten: Kapitel, Personen (Kürzel und Verknüpfung mit Mitarbeitern) und Einstellungen pflegen, Datenpaket übernehmen | – | `qs.bearbeiten` |
| `qs.verfahren_sehen` | Qualitätssicherung | Qualitätssicherung | sehen | Verfahrensdokumentation (GoBD) ansehen und exportieren | – | – |
| `qs.verfahren_bearbeiten` | Qualitätssicherung | Qualitätssicherung | bearbeiten | Verfahrensdokumentation (GoBD) pflegen: Abschnitte und IT-Systeme | – | – |
| `qs.verfahren_freigeben` | Qualitätssicherung | Qualitätssicherung | bearbeiten | Verfahrensdokumentation (GoBD) freigeben (Geschäftsführung) | – | – |
| `hausmeister.melden` | Hausmeister | Hausmeister | sehen | Aufgaben für den Hausmeister einstellen (mit Fotos) | – | – |
| `hausmeister.bearbeiten` | Hausmeister | Hausmeister | bearbeiten | Hausmeister: alle Aufgaben sehen und abarbeiten | – | – |
| `hausmeister.verwalten` | Hausmeister | Hausmeister | bearbeiten | Hausmeister verwalten: jede Aufgabe ändern oder zurückziehen, Orte pflegen | – | `hausmeister.bearbeiten` |
| `lernen.fortschritt` | Lernen | Lernen | sehen | Lernfortschritt aller Mitarbeiter ansehen | – | – |
| `auswertung.sehen` | Verwaltung | Verwaltung | sehen | Auswertung: Karte der Kunden-Anmeldungen ansehen | – | `kunden.sehen` |

## Nur Administratoren

- Nutzer und Rechte verwalten
- Sicherheit und Wartungsmodus
- E-Mail-Postfach, Signatur und Benachrichtigungen
- Module, Freigaben und Wartung je Modul (geplant)
