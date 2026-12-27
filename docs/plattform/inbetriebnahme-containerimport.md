# Inbetriebnahme: Modul „Container-Import“ (container-import.dashboard-stafl.de)

Stand 18.11.2026. Entscheidung des Inhabers: gleich produktiv, ohne vorherige Testfreigabe. Diese Anleitung enthält keine
Adressen des Servers und keine Zugangsdaten.

**Kennzeichnung:** *getestet* = so ausgeführt und geprüft (lokal bzw. in der CI). *Abgeleitet* = aus Doku und Skripten
hergeleitet, auf dem Server und bei bunny.net nicht ausgeführt.

## 1. Was sich mit dem Release ändert

- `https://container-import.dashboard-stafl.de/` zeigt statt des 503-Platzhalters das Modul (Reiter EUDR). Die Kachel
  und der Eintrag in der Seitenleiste werden zum Verweis.
- Den Modulzugang haben die Standardrollen. **Inhalte sieht nur, wer „EUDR ansehen“ hat**, speichern kann nur, wer
  „EUDR bearbeiten“ hat. Keine Rolle hat diese Rechte von sich aus – auch sie müssen vergeben werden (Schritt 5);
  Administratoren haben sie.
- Kein Datenformat ändert sich, keine Migration. Für alle anderen Adressen ändert sich nichts.

## 2. Anders als beim Versand: kein DNS-Schritt

Der DNS-Eintrag `container-import` besteht seit 25.10.2026 und zeigt auf die bunny-Zone `stafl-dashboard-2`
(`docs/bunny-cdn.md`). Die Adresse stand bisher als Platzhalter im `Caddyfile`; der Server hält dafür bereits ein
Zertifikat (*abgeleitet*: Caddy holt Zertifikate für jede Adresse seiner Einstellung, also auch für Platzhalter – auf dem
Server nicht nachgesehen). Der A-Eintrag-Umweg aus `inbetriebnahme-versand.md` entfällt deshalb. Prüfen lässt es sich vor
dem Release: `curl -sI https://container-import.dashboard-stafl.de/` muss ohne Zertifikatsfehler mit „503“ antworten.

## 3. Ablauf

| Nr. | Schritt | Wo | Stand |
|---|---|---|---|
| 1 | **Release freigeben** (`docs/release-freigabe.md`). Caddyfile und Compose-Datei sind geändert, die Container starten neu. Bis Schritt 2 erledigt ist, meldet nur die neue Adresse bei der Anmeldung einen Fehler; alle anderen Adressen arbeiten normal. | GitHub | Ablauf wie bei jedem Release; für diesen Stand nicht ausgeführt |
| 2 | **Anmeldung (Keycloak):** `cd /opt/wochenangebot && sh deploy/anmeldung/konten.sh realm-aktualisieren` – erwartet: „angelegt: Client containerimport“, „erzeugt: OIDC_SECRET_CONTAINERIMPORT in .env“, „erzeugt: OIDC_CRYPTO_CONTAINERIMPORT in .env“, am Ende „Realm aktuell (Stand 19 …)“. Danach `docker compose up -d app-mitarbeiter`. Geheimnisse werden nie angezeigt. | Server | getestet nur in der CI (Keycloak-Prüfung); auf dem Server nicht ausgeführt |
| 3 | **Adresse prüfen:** `https://container-import.dashboard-stafl.de/` öffnen → Anmeldung → Seite „Container-Import“ mit dem Reiter EUDR. | Browser | Seite getestet (Testgruppe `containerimport`); über bunny abgeleitet |
| 4 | **Straßen und Orte auf der Karte (bunny, freiwillig):** Zone `stafl-dashboard-2` → Caching → General → **„Optimize for large object delivery“ einschalten**. Satellitenbild, Wald 2020 und Waldverlust brauchen das nicht – sie kommen direkt von den drei Kartendiensten (Abschnitt 6). Ohne die Einstellung fehlt nur die Ebene „Straßen und Orte“ aus der Kartendatei des Servers (bunny gibt deren Abschnitts-Anfragen sonst nicht weiter, Befund 04.11.2026, `docs/bunny-cdn.md` Abschnitt 6). Die Einstellung gilt für alle Adressen dieser Zone, nicht nur für den Container-Import. | bunny.net | abgeleitet, nicht getestet (in `stafl-dashboard-1` seit 04.11.2026 so in Betrieb); am 18.11.2026 im Konto nachgesehen: aus |
| 5 | **Rechte vergeben:** Verwaltung → Rollen und Rechte (Bereich „Container-Import“) oder beim Mitarbeiter als Ausnahme „erlauben“: „EUDR ansehen“, „EUDR bearbeiten“. | Verwaltung | Rechte getestet (Testgruppe `containerimport`) |

Die Kartendatei selbst lädt `sh deploy/karte-laden.sh laden herkunft` (geladen am 18.11.2026, Zoomstufe 14).

## 4. Wenn etwas nicht klappt

| Zeichen | Ursache und Abhilfe |
|---|---|
| Schritt 2: „Abbruch“ oder kein „angelegt: Client containerimport“ | Ausgabe aufbewahren, nichts von Hand in Keycloak ändern. Der Befehl ist wiederholbar. |
| Schritt 3: Anmeldung meldet einen Fehler zum Client oder zur Rücksprungadresse | Schritt 2 fehlt oder `docker compose up -d app-mitarbeiter` wurde nicht ausgeführt. |
| Schritt 3: „502“ von bunny oder Zertifikatsfehler | Der Server hat für die Adresse doch kein gültiges Zertifikat. `docker compose logs --since 15m caddy \| grep -i container-import` ansehen; Vorgehen dann wie in `inbetriebnahme-versand.md`, Abschnitt 3 und 4. |
| Seite öffnet, zeigt aber „keine Berechtigung“ | „EUDR ansehen“ fehlt (Schritt 5). |
| Karte zeigt nur Länderumrisse | Die Kartendienste antworten nicht (Netz des Arbeitsplatzes, Dienst gestört) **und** die Kartendatei des Servers kommt nicht an. Browser-Konsole ansehen: eine Meldung zur Content-Security-Policy heißt, die Adresse fehlt im `Caddyfile` (Zuordnung `csp_karten`). |
| Karte mit Satellitenbild, aber ohne die Ebene „Straßen und Orte“ | Schritt 4 fehlt, oder die Kartendatei ist nicht geladen (`ls -l daten-karte/herkunft.pmtiles`). |
| In der Auswahl „Ebenen“ fehlt ein Eintrag | Dieser Dienst hat beim Öffnen der Karte nicht innerhalb von acht Sekunden geantwortet. Die Karte prüft beim nächsten Öffnen neu (Ansicht wechseln oder Seite neu laden). |
| Bildauswertung fehlt im Fenster „Betrieb“ | Walddienst oder Waldverlust nicht erreichbar (wie oben) oder der Betrieb ist nur ein Punkt. „Nicht möglich“ nennt den Grund. |

## 5. Rückfall

`sh /opt/wochenangebot/deploy/release-zurueck.sh` stellt den Stand vor dem Release wieder her; die Adresse ist dann wieder
Platzhalter. Stehen bleiben dürfen der Keycloak-Client `containerimport`, die neuen Zeilen in `.env` und die Einstellung bei
bunny. Erfasste Herkunftsbetriebe und Sendungen bleiben im Speicher; der alte Stand zeigt sie nicht an und ändert sie nicht.

## 6. Karte: Satellitenbild und Waldflächen (ab dem Release mit der Kartenerweiterung)

Entscheidung des Inhabers 18.11.2026: Satellitenbild und Waldflächen wie in Global Nature Watch und Whisp, Kartendaten direkt
im Browser. Dafür ist kein Schritt auf dem Server nötig – das Release genügt.

- **Was der Browser abruft:** Satellitenbild (EOX, Sentinel-2 cloudless 2016), Wald Ende 2020 (EU-Kommission/JRC),
  Waldverlust seit 2021 (Global Forest Watch). Nur auf `container-import.dashboard-stafl.de`; alle anderen Adressen der
  Plattform laden weiter nichts von fremden Servern (*getestet*: das echte `Caddyfile` mit Caddy 2.11.9 gestartet und die
  Kopfzeilen je Adresse abgerufen; in der CI prüft `tests/deploy/test_dashboard_domains.py` den Text).
- **Was die Dienste sehen:** die Adresse des Arbeitsplatzes, die Herkunft `container-import.dashboard-stafl.de` und den
  angesehenen Kartenausschnitt. Keine Anmeldedaten, keine Namen von Betrieben. Für das Verzeichnis der
  Verarbeitungstätigkeiten: drei weitere Empfänger technischer Verbindungsdaten der Mitarbeiter (EOX IT Services GmbH,
  Österreich; Europäische Kommission; World Resources Institute, USA).
- **Stand der Bilder:** Das Satellitenbild ist von 2016 – der einzige Jahrgang, den EOX Unternehmen ohne Entgelt überlässt.
  Aktuelle Jahrgänge (auch 2020 zum Vergleich) gibt es dort gegen Entgelt. Der Waldverlust reicht bis zum jüngsten Jahr,
  das der Dienst liefert (am 18.11.2026: 2025); die Karte findet es selbst.
- **Bildauswertung:** eine Schätzung, kein Nachweis. Sie trägt nichts ein und ändert kein Risikoprofil.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Karte zeigt dann wieder Herkunftskarte bzw. Umrisse.

## 7. Whisp automatisch abfragen (ab dem Release mit der Whisp-Abfrage)

Auftrag des Inhabers 19.11.2026. Im Fenster „Betrieb“ schickt der Knopf „In Whisp prüfen“ den Umriss an Whisp (FAO) und zeigt
das Ergebnis als Vorschlag für die Gegenprüfung. Ohne Schlüssel auf dem Server gibt es den Knopf nicht – das Release allein
ändert fachlich also nichts. Weil sich die Container-Beschreibung ändert, startet dieses Release aber alle Container neu
(`deploy/freigabe-einspielen.sh`: kurze Unterbrechung aller Adressen, auch der Kundenseite) – den Zeitpunkt entsprechend wählen.

**Einrichten (einmal, Serverkonsole, Ordner `/opt/wochenangebot`):**

1. Bei Whisp anmelden (`https://whisp.openforis.org/`), auf der Kontoseite den Schlüssel erzeugen. Er wird nur einmal
   vollständig gezeigt. Ein neu erzeugter Schlüssel macht den alten sofort ungültig.
2. In `.env` eine Zeile ergänzen: `WHISP_API_KEY=<Schlüssel>` (nie ins Repository, nie in einen Chat).
3. `docker compose up -d app-mitarbeiter`
4. Prüfen: Betrieb öffnen → „In Whisp prüfen“ → nach kurzer Zeit „Ergebnis von Whisp“.

**Jährlich:** Der Schlüssel gilt 365 Tage. Danach meldet der Knopf „Whisp lehnt den Zugangsschlüssel ab“ – Schritte 1 bis 3 wiederholen.

**Abschalten:** Zeile in `.env` leeren, Schritt 3. Der Knopf verschwindet.

- **Was an Whisp geht:** nur der Umriss der Fläche, ohne Namen und Kennung, mit dem Schlüssel des Kontos. Whisp wertet mit
  Google Earth Engine aus. Für das Verzeichnis der Verarbeitungstätigkeiten: FAO (Whisp) und Google als Empfänger der Umrisse
  von Lieferantenbetrieben. Jeder Versand steht im Aktivitätsprotokoll.
- **Was zurückkommt:** Baumbestand Ende 2020, Störungen vor und nach 2020, Flächen je Datensatz, Risiko für Dauerkulturen,
  Ackerkulturen und Holz. **Für Rinder gibt Whisp noch kein eigenes Risiko aus** (Stand 19.11.2026, angekündigt).
- **Vorschlag der Seite:** „Befund“, wenn Whisp Baumbestand 2020 und eine Störung danach meldet (die Regel, die Whisp für
  Ackerkulturen nutzt). „Ohne Befund“ nur, wenn außerdem kein Datensatz eine Störung nach 2020 ab 0,5 ha zeigt – „ja“ heißt
  bei Whisp mehr als rund 10 % der Fläche, auf großen Betrieben sind das viele Hektar. In allen anderen Fällen macht die
  Seite keinen Vorschlag; das Feld „Ergebnis“ bleibt dann leer und muss gewählt werden. Störungen sind auch Brand und Ernte.
- **Nur Umrisse:** Für einen Betrieb mit nur einem Punkt gibt es den Knopf nicht (Whisp würde nur die Stelle auswerten).
- **Nichts wird von selbst eingetragen.** Erst „Gegenprüfung eintragen“ speichert.
- **Grenzen von Whisp** (am 19.11.2026 abgerufen): höchstens 100.000 ha je Fläche; die Auswertung dauert Sekunden bis Minuten.
- *Getestet* mit nachgebautem Dienst (Gruppe `containerimport_whisp`). *Am echten Dienst geprüft* nur ohne Schlüssel:
  Adressen, Antwortformat laut Beschreibung der Schnittstelle, Ablehnung ohne und mit falschem Schlüssel. **Der erste echte
  Abruf ist Schritt 4** – weicht das Ergebnis vom Erwarteten ab, bitte die Anzeige als Bildschirmfoto zurückmelden.

## 8. Container als Mittelpunkt (ab dem Release mit dem Umbau)

Entscheidung des Inhabers 19.11.2026: Im Mittelpunkt steht der Container, so wie eingekauft wird – ein Einkauf bei einem
Lieferanten mit genau einer Partienummer. Kein Schritt auf dem Server, keine Migration.

- **Begriffe:** „Sendung“ heißt jetzt „Container“, „Herkunftsbetrieb“ heißt „Farmer“. Bestehende Einträge bleiben erhalten.
- **Neue Angaben am Container:** Partienummer (Pflicht, je Container eindeutig), Aktennummer, Containernummer, Stand
  (gekauft, unterwegs, Dokumente da, angekommen). Die Auftragsnummer des Lieferanten ist keine Pflicht mehr.
- **Lieferant aus den Stammdaten:** Im Feld „Lieferant“ den Namen tippen und den Vorschlag anklicken. Die Vorschläge kommen
  aus Verwaltung → Lieferanten (Export der Warenwirtschaft). Steht der Lieferant dort noch nicht, bleibt der getippte Name
  als freier Text; die Liste zeigt dann „nicht mit den Stammdaten verknüpft“.
- **Einträge von vorher:** Sie haben noch keine Partienummer und heißen in der Liste nach ihrer Auftragsnummer. Beim nächsten
  Speichern verlangt die Seite die Partienummer; dabei auch den Lieferanten aus den Vorschlägen wählen. Archivieren geht auch
  ohne Partienummer. Ist die Bewertung schon abgeschlossen, lässt sich die Partienummer einmal nachtragen.
- **Partienummer nur einmal:** Verglichen wird ohne Rücksicht auf Groß- und Kleinschreibung, Leerzeichen und Striche
  („P-100“ und „p 100“ sind dieselbe Partie). Archivierte Container zählen mit.
- **Name des Lieferanten:** Er wird am Container mitgespeichert und bei jedem Speichern aus den Stammdaten aufgefrischt, bis
  die Bewertung abgeschlossen ist. Danach bleibt er, wie er war.
- **Wer die Vorschläge sieht:** Nur wer bearbeiten darf, bekommt die Liste der Lieferanten (Nummer und Name). Wer nur ansehen
  darf, sieht den Lieferanten am Container.
- **Nach dem Abschluss der Bewertung** lassen sich Stand, Container- und Aktennummer weiter pflegen – der Container reist
  weiter. Partienummer, Lieferant und die bewerteten Angaben bleiben, wie sie abgeschlossen wurden.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion liest die Container weiter (sie zeigt die
  neuen Felder nicht und nennt sie wieder „Sendung“). **Achtung:** Wer in der Vorversion einen Container speichert, dessen
  Bewertung noch offen ist, verliert dort Partienummer, Aktennummer, Stand und die Verknüpfung zum Lieferanten – die
  Vorversion schreibt nur Felder, die sie kennt. Nach einem Rückfall also offene Container nicht speichern, bis die neue
  Version wieder läuft. Abgeschlossene Container sind nicht betroffen. Ab dieser Version bleiben unbekannte Felder beim
  Speichern erhalten, sodass ein Rückfall von einem späteren Schritt auf diesen nichts mehr verliert.
- **Inzwischen umgesetzt:** Schlachthöfe unter dem Lieferanten (Abschnitt 9), Tracking der Container (Abschnitte 10 und 11),
  Farmer je Container (Abschnitt 12).
- **Inzwischen auch umgesetzt:** Verbindung zum Bestand über die Partienummer und Auswertung je Lieferant, Schlachthof
  und Farmer (Abschnitt 23).

## 9. Schlachthöfe unter dem Lieferanten (ab dem Release mit den Schlachthöfen)

Entscheidung des Inhabers 19.11.2026: Der Lieferant ist der Produzent, ihm gehören Schlachthöfe, an sie liefern die Farmer.
Kein Schritt auf dem Server, keine Migration, keine neuen Rechte.

- **Anlegen:** Ansicht „Schlachthöfe“ → „Neuer Schlachthof“: Name, Lieferant (Vorschlag der Stammdaten anklicken), Land, Ort,
  Zulassungsnummer. Der Name ist je Lieferant nur einmal vergeben.
- **Am Container:** Im Fenster „Container“ steht das Feld „Schlachthof“. Zur Wahl stehen nur die Schlachthöfe des gewählten
  Lieferanten. Wechselt der Lieferant, muss der Schlachthof neu gewählt werden.
- **Umbenennen:** Container mit offener Bewertung zeigen sofort den neuen Namen, abgeschlossene behalten den von damals.
- **Lieferant eines Schlachthofs:** Stehen schon Container daran und ist der Lieferant mit den Stammdaten verknüpft, lässt er
  sich nicht mehr wechseln. Für einen anderen Lieferanten einen eigenen Schlachthof anlegen. Solange der Lieferant freier
  Text ist, lässt er sich berichtigen oder mit den Stammdaten verknüpfen – die Container dieses Schlachthofs mit offener
  Bewertung bekommen den Lieferanten dann mit.
- **Archivieren statt löschen:** Ein archivierter Schlachthof bleibt an seinen Containern, lässt sich aber nicht neu wählen.
- **Container von vorher** haben keinen Schlachthof. Er lässt sich jederzeit eintragen, nach dem Abschluss der Bewertung einmal.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion zeigt die Schlachthöfe nicht, behält sie aber
  beim Speichern eines Containers (unbekannte Felder bleiben seit Abschnitt 8 erhalten). Das Dokument der Schlachthöfe bleibt
  unberührt liegen.

## 10. Reiter „Tracking“ (ab dem Release mit dem Tracking)

Auftrag des Inhabers 19.11.2026: sehen, wo ein Container ist und wann er ankommt, mit Schiffsname. Erste Stufe ohne fremde
Dienste. Kein Schritt auf dem Server, keine Migration, keine neuen Rechte (ansehen mit „EUDR ansehen“, speichern mit
„EUDR bearbeiten“).

- **Pflegen:** Reiter „Tracking“ → Container anklicken: Containernummer, Stand, Schiff, Reederei, Abgangs- und Zielhafen,
  geplante Abfahrt und Ankunft, Konnossement. Das geht auch, wenn die EUDR-Bewertung schon abgeschlossen ist.
- **Liste:** zeigt alle Container, die noch nicht angekommen sind, nach Ankunft sortiert – überfällige zuerst. „Angekommene
  anzeigen“ blendet die übrigen ein.
- **Sendungsverfolgung der Reederei:** Mit Containernummer und Reederei erscheint im Fenster ein Verweis. Er öffnet die Seite
  der Reederei in einem neuen Fenster und legt die Containernummer in die Zwischenablage. Die Adressen stehen in
  `app/api/module/containerimport/tracking.php` (`CI_REEDEREIEN`) und sind beim Bau nicht einzeln geprüft worden – stimmt
  eine nicht mehr, dort anpassen.
- **Was die Seite nicht tut:** Sie fragt weder Reederei noch Hafen ab. Ankunftszeiten ändern sich also nur, wenn jemand sie
  einträgt. Geplant: bestätigte Ankunft in Hamburg aus der öffentlichen Liste des Hafens (HVCC), später die lange Vorausschau
  über die HVCC-Schnittstelle oder einen Tracking-Dienst – jeweils erst nach Entscheidung des Inhabers.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion zeigt den Reiter nicht, behält die Angaben
  aber beim Speichern eines Containers.

## 11. Tracking: Ankunft in Hamburg aus der Liste des Hafens (ab dem Release mit der Hafenliste)

Zustimmung des Inhabers 19.11.2026. Kein Schritt auf dem Server, keine Einstellung, kein Schlüssel.

- **Was passiert:** Hat ein Container, der noch nicht angekommen ist, einen Schiffsnamen und als Zielhafen Hamburg, ruft der
  Server die öffentliche Seite `https://www.hafen-hamburg.de/en/all-vessels/expected-vessels/` ab – höchstens alle zwei
  Stunden, nach einem Fehlschlag frühestens nach 15 Minuten. Steht das Schiff dort, zeigt der Reiter „Tracking“ bestätigte
  Ankunft, Liegeplatz und Terminal neben der geplanten Ankunft.
- **Grenzen:** Gelesen werden die nächsten 24 Ankünfte (erste Seite der Liste) – ein Schiff erscheint also erst kurz vor der
  Ankunft, je nach Verkehr etwa einen Tag vorher. Zugeordnet wird über den Schiffsnamen – er muss stimmen – und nur bei
  Zielhafen Hamburg: Ein Container nach Rotterdam bekommt keine Hamburger Ankunft gezeigt, auch wenn sein Schiff Hamburg
  anläuft. Eine Meldung verschwindet zwölf Stunden nach der gemeldeten Ankunft. Aufgefrischt wird beim Öffnen der Seite, mit
  „Stand neu laden“, nach dem Speichern des Trackings und sonst frühestens alle 15 Minuten, sobald jemand in der Seite arbeitet –
  die Uhrzeit des Stands steht in der Hinweiszeile. Sie ist ein Hinweis: Stand und geplante
  Ankunft ändert weiter nur ein Mensch.
- **Was hinausgeht:** nur der Abruf der Seite vom Server. Keine Containernummer, kein Schiffsname, keine Angaben zu
  Mitarbeitern. Der Abruf nennt als Absender „STAFL-Plattform (Standard-Fleisch, Container-Import)“, damit der Hafen sieht,
  wer abruft.
- **Nach dem Release einmal ansehen:** Container mit einem Schiff anlegen, das gerade auf der Seite des Hafens steht (Zielhafen
  Hamburg), Reiter „Tracking“ öffnen. Unter der Kopfzeile muss „Ankünfte in Hamburg laut Hafen Hamburg (HVCC), Stand …“ stehen
  und am Container die Meldung. Steht dort „ließ sich nicht lesen“ oder „nicht erreichbar“, bitte an Claude melden.
- **Abschalten:** nicht nötig – ohne passenden Container wird nichts abgerufen. Rückfall: `sh /opt/wochenangebot/deploy/release-zurueck.sh`
  (die Vorversion kennt die Meldungen nicht; das Dokument bleibt liegen).

## 12. Farmer je Container (ab dem Release mit den Farmer-Nummern)

Auftrag des Inhabers 19.11.2026: Schlachthöfe und Farmer nur einmal anlegen, je Container die Farmer der Sendung festhalten,
eine Gesamtprüfung je Container und eine Übersicht aller Farmer. Kein Schritt auf dem Server, keine Migration, keine neuen
Rechte.

- **Zwei Nummern je Farmer:** die eigene Farmer-Nummer (F-0001, F-0002 …, fortlaufend, nie wiederverwendet) und die Nummer aus
  den Papieren des Lieferanten (z. B. SIGOR-Nummer). Die Nummer aus den Papieren gibt es je Land nur einmal; „12.345“ und
  „12 345“ gelten als dieselbe, „-“ oder „.“ gelten als keine Nummer. Die eigene Nummer ergibt sich aus der Reihenfolge, in
  der die Farmer angelegt wurden, und wird nicht gespeichert – auch bestehende Farmer haben sie sofort. Stehen beim Einlesen
  zwei neue Farmer mit derselben Nummer aus den Papieren in einer Auswahl, meldet die Vorschau den zweiten als Fehler und
  übernimmt nur den ersten – ebenso bei einem bekannten Farmer, der eine Nummer mitbringt, die ein anderer Ort der Auswahl
  trägt, und bei zwei Orten, die auf denselben gespeicherten Farmer passen (gleiche Nummer oder gleicher Name und Umriss,
  auch über mehrere Dateien). Wiedererkannt wird ein
  gespeicherter Farmer an der Nummer aus den Papieren, sonst am Umriss mit gleichem Namen (Groß- und Kleinschreibung egal), sonst am Umriss
  allein (z. B. wenn der Lieferant einen Namen ändert; die Vorschau sagt dann, dass sich der Name ändert). Zwei Tierhalter auf demselben
  Land sind zwei Farmer: Haben beide eine Nummer aus den Papieren und unterscheiden sie sich, passen mehrere gespeicherte Farmer oder hat
  einer der beiden eine Nummer und einen anderen Namen, wird im Zweifel ein neuer Farmer angelegt und die Vorschau nennt die
  Farmer mit diesem Umriss. Entschieden wird über die ganze Auswahl: Jeder gespeicherte Farmer wird höchstens
  einmal zugeordnet, und einen Farmer, den ein Ort über Nummer oder Umriss mit Namen trifft, nimmt ihm kein anderer nur am
  Umriss weg. Zwei Flächen mit gleichem Umriss und verschiedenen Namen werden deshalb zwei Farmer, beim ersten wie bei
  jedem weiteren Einlesen; die Vorschau nennt dann „gleicher Umriss wie der gespeicherte Farmer …“. (Fix 21.12.2026: vorher
  scheiterte das Übernehmen in diesen Fällen mit „… wurde inzwischen von jemand anderem geändert“.)
- **Farmer einem Container zuordnen:** Fenster „Container“ → „Farmer-Nummern aus den Papieren einfügen“ (je Zeile eine
  Nummer, auch aus Excel kopiert) → „Nummern prüfen“ → Vorschau → „In den Container übernehmen“ → „Speichern“. Bekannte
  Farmer werden zugeordnet. Zu unbekannten Nummern steht am Container „Unterlagen fehlen“; sobald ein Farmer mit dieser
  Nummer angelegt wird (Bericht einlesen oder von Hand), wird er dem Container von selbst zugeordnet – nur bei offener
  Bewertung. Eine vermerkte Nummer entfernt man durch Abhaken und Speichern.
- **Gesamtprüfung:** In der Containerliste und im Fenster steht, wie viele Farmer in Ordnung sind und was fehlt (z. B.
  „1 von 14 in Ordnung · Unterlagen fehlen: 2 · Entwaldung kritisch: 1 · eigene Prüfung offen: 12“). Fehlende Unterlagen machen die Geolokalisierung im
  Risikoprofil kritisch – „Risiko vernachlässigbar“ geht dann nicht.
- **Übersicht der Farmer:** Ansicht „Farmer“ mit beiden Nummern, Ampel, Prüfstand und den Containern (Akte · Partie), dazu
  die Nummern ohne Unterlagen. Die Suche findet auch über die Nummern, die Akten- und Partienummer und den Lieferanten.
- **Akte und Partie vorn:** Listen und Überschriften nennen „Akte … · Partie …“. Beim neuen Container ist der zuletzt beim
  Lieferanten benutzte Schlachthof vorgeschlagen.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion liest alles weiter. Sie zeigt die eigenen
  Nummern und die vermerkten Nummern nicht; die eigene Nummer ist nicht gespeichert und nach der Rückkehr dieselbe (sie
  ergibt sich aus der Stelle des Farmers in der Liste). Vermerkte Nummern bleiben am Container. Während des Rückfalls
  Container mit „Unterlagen fehlen“ nicht abschließen: die Vorversion kennt den Vermerk nicht und hielte die Bewertung
  ohne ihn fest. In der Vorversion angelegte Farmer werden einem Container mit vermerkter Nummer erst zugeordnet, wenn
  dieser Container nach der Rückkehr das nächste Mal gespeichert wird.

## 13. Geodaten-Katalog GEOS-EUDR (ab dem Release mit dem Geodaten-Katalog)

Auftrag des Inhabers 20.11.2026: die offene Metadatenbank GEOS-EUDR des Thünen-Instituts einbauen
(`https://github.com/GEOS-EUDR-RepoHub/Metadatabase-Geodata-EUDR`). Kein Schritt auf dem Server, keine Migration, keine
neuen Rechte, kein Abruf fremder Server.

- **Was es ist:** ein Katalog veröffentlichter offener Geodatensätze zu Wald mit Hersteller, Walddefinition, ob diese zur
  Walddefinition der EUDR passt, Auflösung, Jahren, Methode, Validierung, Genauigkeit und bekannten Grenzen. Bisher ein
  Thema („Forest/Tree Cover“, Fassung v1.0, 22 Einträge FNF01 bis FNF22). Weitere Themen (Entwaldung, Degradation,
  Rohstoffe, regional, national) kündigt das Thünen-Institut an, Aktualisierung etwa vierteljährlich.
- **Wo:** Reiter EUDR → Ansicht „Geodaten-Katalog“ (Suche, je Eintrag aufklappbar). Unter der Karte, in der Bildauswertung
  und im Ergebnis von Whisp stehen kleine Verweise wie „FNF01“ (Wald 2020 der EU-Kommission, JRC) und „FNF17“ (Waldverlust,
  Hansen/Global Forest Watch); sie öffnen den Eintrag. Recht wie die übrige EUDR-Ansicht: „EUDR ansehen“ – das prüft die
  Aktion `containerimport_eudr_geodaten`. Die Datei selbst liegt im Webroot und ist wie `lib/druck-logo.jpg` auch ohne
  Anmeldung abrufbar (`/api/module/containerimport/geodatenkatalog.json`): öffentliche Metadaten unter MIT-Lizenz, nie
  Geschäftsdaten hineinschreiben. Sperren ließe sie sich nur über `app/.htaccess` (koordinationspflichtig, eigener PR).
- **Beleg in der Gegenprüfung:** Übernimmt man Bildauswertung oder Whisp in die Gegenprüfung, nennt die Bemerkung die
  Datengrundlage mit Katalog, Thema, Fassung und Kennung (z. B. „GEOS-EUDR-Katalog (Thünen-Institut)
  ForestCover_TreeExtent v1.0: FNF01, FNF17“). So belegt die Sorgfaltsprüfung, auf welchen Daten sie steht und wie genau
  diese sind. Die Bewertung und die Ampel ändern sich dadurch nicht.
- **Whisp:** Zugeordnet sind nur Felder, deren Produkt eindeutig im Katalog steht: `EUFO_2020` → FNF01, `ESA_TC_2020` →
  FNF03, `GFC_*` → FNF17, `ForTy_*` (Fassung 1) → FNF22. Whisp kann eine neuere Fassung nutzen als der Katalog beschreibt
  (Stand 11/2026: JRC GFC 2020 V4 statt v2/v3, Hansen v1.13 statt v1.11). Ohne Zuordnung: Global Forest Types (Whisp V2,
  Katalog nur v1), ESRI (Whisp 2024/2025, Katalog bis 2023), ForTy v2, TMF, RADD, GLAD.
- **Neue Fassung übernehmen** (ein Entwickler, als eigener Pull Request): die Quelle holen und das Werkzeug aufrufen. Es
  ruft selbst nichts aus dem Netz ab. Die Quelle schreibt den Dateinamen derzeit `…_GeosEDUR_…` (Tippfehler im Original,
  Stand v1.0); das Werkzeug nimmt beide Schreibweisen an.

  ```sh
  git clone --depth 1 https://github.com/GEOS-EUDR-RepoHub/Metadatabase-Geodata-EUDR /tmp/geos-eudr
  python3 werkzeuge/eudr_geodatenkatalog.py /tmp/geos-eudr/data/<Thema>_GeosEUDR_Thuenen_vX.Y.tsv \
    --commit "$(git -C /tmp/geos-eudr log -1 --format=%h)" --zitat "<Suggested Citation aus dem README>"
  cp /tmp/geos-eudr/LICENSE app/api/module/containerimport/geodatenkatalog-LIZENZ.txt
  ```

  Ein Thema wird ersetzt, andere bleiben. `--commit` ist immer Pflicht (Herkunft jeder Fassung). `--zitat` ist Pflicht für
  ein neues Thema und für jede neue Fassung; nur beim erneuten Einlesen derselben Fassung bleibt der bisherige
  Zitiervorschlag. Fehlt eines davon, bricht das Werkzeug mit einer Meldung ab. Das Werkzeug bricht ab, ohne etwas zu schreiben, wenn sich der Aufbau ändert (andere Spalten, neue
  Hauptversion v2.0, unbekannte Einstufung „EUDR forest definition conform?“, doppelte Kennung). Dann Werkzeug,
  Oberfläche und die Zuordnung zu Whisp anpassen. Danach prüfen: `python3 tests/unit/test_eudr_geodatenkatalog.py` und
  die Gruppe `containerimport_geodaten`. Beide prüfen an der echten Datei nur den Aufbau (keine feste Anzahl, keine
  Texte); die Oberfläche testet die Gruppe mit einem erfundenen Katalog. Ändern sich die Kennungen FNF01, FNF03, FNF17 oder
  FNF22, auch `KATALOG` in `eudr-whisp.js` und die Verweise in `containerimport.js` anpassen.
- **Lizenz und Zitat:** MIT, © 2026 Thünen-Institut, Juliana Freitas Beyer, Margret Köthke, Melvin Lippe. Der Lizenztext
  liegt neben dem Katalog (`app/api/module/containerimport/geodatenkatalog-LIZENZ.txt`), die Ansicht nennt Quelle, Urheber,
  Lizenz, Fassung und Zitiervorschlag: Freitas Beyer, J., Köthke, M., & Lippe, M. (2026). GEOS-EUDR: Dataset Catalog -
  Forest Metadata (Version 1.0). Zenodo. https://zenodo.org/records/20698510
- **Keine Geschäftsdaten:** der Katalog enthält nur öffentliche Metadaten über Datensätze, keine Angebote, Bestände,
  Lieferanten oder Flächen (GR-007 nicht berührt).
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion zeigt Ansicht und Verweise nicht; schon
  eingetragene Gegenprüfungen behalten ihre Bemerkung (reiner Text).

## 14. Dokumente je Container (ab dem Release mit den Container-Dokumenten)

Auftrag des Inhabers 20.11.2026: alle Unterlagen eines Containers am Container ablegen – mehrere Dateien, meist PDF, auch
Word, Excel und E-Mails –, mit Mini-Vorschau, GoBD-konform und richtig zugeordnet. Kein Schritt auf dem Server, keine
Migration, keine neuen Rechte. Die Dateien liegen in der Dateiablage der Plattform (Bereich `containerimport`) und kommen
mit jeder Sicherung mit.

- **Wo:** Fenster „Container“ → Bereich „Dokumente“ (unter den Stammdaten). Dateien hierher ziehen oder auswählen, mehrere auf
  einmal. Erlaubt sind PDF, Word (.doc, .docx), Excel (.xls, .xlsx, .xlsm, .xlsb), OpenDocument (.odt, .ods), E-Mails
  (.eml, .msg) und Bilder (.jpg, .jpeg, .png, z. B. ein Handyfoto eines Zertifikats); der Server prüft, dass der Inhalt zur
  Endung passt. In der Liste der Container steht je Container „7 Dokumente
  · 1 fehlt“.
- **Dokumentarten:** Kaufbestätigung, Proforma-Rechnung, Handelsrechnung, Packliste, Lot-Nummernliste / Rückverfolgbarkeit,
  Gesundheitszertifikat, Echtheitszertifikat (Hilton, Angus), Quotenzertifikat (Mercosur-Kontingent), Ursprungszeugnis, B/L
  (Konnossement), Salmonellen-Zertifikat, Halal-Zertifikat, EUDR-Dokument (Sorgfaltserklärung), Versicherungsanmeldung,
  Spedition / Buchungsbestätigung, Shipment details, Kalkulation, E-Mail / Schriftverkehr, Sonstiges. Eine Datei kann mehrere
  Arten tragen (Sammel-PDF des Lieferanten mit Rechnung, Packliste, Zertifikaten und B/L). Die Art schlägt der Dateiname vor
  (z. B. „proforma“, „invoice“, „bill of lading“, „DOCS_…“, „Kalkulation“, .eml; „Hilton“ oder „Angus“ nur, wenn sonst nichts
  passt) – nur ein Vorschlag, vor dem Hochladen änderbar.
  Ohne Vorschlag muss eine Art gewählt werden.
- **Checkliste:** Kaufbestätigung, Handelsrechnung, Packliste, Lot-Nummernliste, Gesundheitszertifikat, Echtheitszertifikat,
  Ursprungszeugnis, B/L, Versicherungsanmeldung, EUDR-Dokument und Kalkulation stehen je Container als „fehlt“ oder
  „vorhanden“. Was bei einem Container nicht gebraucht wird, lässt sich als „nicht nötig“ vermerken (und wieder aufheben).
- **Rechte:** Ansehen und Herunterladen (auch der Kalkulation) und das ZIP mit „EUDR ansehen“; Hochladen, Arten ändern,
  Entfernen und die Checkliste mit „EUDR bearbeiten“ (Entscheidung des Inhabers 20.11.2026: keine Sonderregel für die Kalkulation).
- **Nachreichen:** auch an abgeschlossenen und archivierten Containern – Unterlagen kommen oft später.
- **ZIP:** „ZIP herunterladen“ liefert alle Dateien des Containers im Originalformat, je Dokumentart ein Ordner (eine
  Sammel-PDF liegt im Ordner ihrer ersten Art), entfernte Dateien unter `_entfernt/`, dazu `index.csv` mit allen Angaben je
  Datei und `checkliste.csv` mit allen Vermerken der Checkliste (Art, nötig/nicht nötig, wer, wann).

### Verfahrensdokumentation (GoBD) – Dokumente je Container

Dieser Abschnitt beschreibt das technische Verfahren. Der Inhaber ergänzt die GoBD-Verfahrensdokumentation im QM-System
um diesen Abschnitt (Zuständigkeiten, Aufbewahrungsfristen, interne Kontrollen).

| Anforderung | Umsetzung |
|---|---|
| Unveränderbarkeit | Eine abgelegte Datei wird nie überschrieben oder geändert; jede Datei bekommt eine eigene Kennung (`ci_dokument_hochladen`, `lib/dateiablage.php`). Dieselbe Datei (gleiche Prüfsumme) kann am selben Container nicht ein zweites Mal liegen. |
| Nachweis der Unverändertheit | SHA-256 der Datei wird beim Hochladen auf dem Server berechnet und mit der Prüfsumme des Browsers verglichen; sie steht in den Metadaten und in `index.csv`. |
| Wer, wann | Name und Nutzerkennung, Zeitpunkt in UTC – beim Hochladen, Ändern der Arten, Entfernen und bei jedem Vermerk der Checkliste. |
| Zuordnung | Je Datei die Kennung des Containers und ein Schnappschuss von Partie, Akte, Containernummer, Lieferant und Auftragsnummer zum Zeitpunkt des Hochladens. Spätere Änderungen am Container ändern den Schnappschuss nicht (GR-106). |
| Änderungen | Arten ändern ist ein Vermerk im Verlauf der Datei (alt, neu, wer, wann); die Datei selbst bleibt. |
| Löschen | Gibt es nicht. „Entfernen“ ist ein Vermerk mit Pflicht-Grund; die Datei bleibt in der Ablage, abrufbar über „Entfernte anzeigen“ und im ZIP unter `_entfernt/`. Nichts wird automatisch gelöscht. |
| Protokoll | Hochladen, Arten ändern, Entfernen, Checkliste und ZIP-Export stehen zusätzlich im Aktivitätsprotokoll (ohne Dateinamen und Gründe – die stehen in den Metadaten, wie im QM-System). |
| Originalformat, Lesbarkeit | Dateien bleiben im Originalformat (keine Umwandlung). Herunterladen einzeln oder als ZIP mit `index.csv` und `checkliste.csv` (Datenträgerüberlassung bei einer Betriebsprüfung); lange Dateinamen werden im ZIP nur im Stamm gekürzt, die Endung bleibt. |
| Zugriff | Nur angemeldete Mitarbeiter mit Modulzugang und „EUDR ansehen“; Auslieferung nur über die Aktionen mit Rechteprüfung, nie als Datei des Webservers. |
| Sicherung | Die Dateien liegen unter `dateien/containerimport/` und kommen mit jeder Sicherung in einen eigenen Stand (`deploy/dateien_sichern.py`; die Metadaten verweisen mit Kennung, Größe und Prüfsumme darauf). |

- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion zeigt den Bereich „Dokumente“ nicht, ändert
  aber nichts daran: Metadaten und Dateien bleiben unberührt und sind nach der Rückkehr wieder da. Das Dokument der Container
  wird von den Dokumenten nicht verändert.

## 15. Kalkulation je Container (ab dem Release mit der Kalkulation)

Auftrag des Inhabers 20.11.2026: die bisherige Excel-Kalkulation (Hilton, Nicht-Hilton, anteilig Hilton, Ursprungsländer,
Zollsätze, Mercosur-Kontingent) im Tool nachbauen und prüfen. Kein Schritt auf dem Server, keine Migration, keine neuen
Rechte: ansehen und rechnen mit „EUDR ansehen“, speichern und festschreiben mit „EUDR bearbeiten“. Neues Dokument
`containerimport-kalkulationen` (wird beim ersten Speichern angelegt).

- **Bedienung:** Reiter „Kalkulation“ → Container anklicken. Oben der Kopf (Kurs USD je € – für den Zollwert gilt der
  Zollkurs, Art. 53 UZK; Datum der (erwarteten) Zollanmeldung – maßgeblich für Satz und Stichtag, Art. 85 UZK; Seefracht in USD oder €,
  Provision €/t mit Schalter „Einkaufsprovision“, Nachlauf €, Zuschlag €/kg, Zins und Zinstage, Zahlungskosten ‰ und fix,
  imaginärer Gewinn für den Versicherungswert; Zinstage nur ganz), dann die **Teile** (z. B. je Abnehmer: Versicherungssatz inkl. Krieg,
  Rückvergütung % vom VK, WKZ €) und die **Positionen** (Teil, Artikel, R/L, Zollregime, Ursprungsland, KN-Code, Kartons,
  Brutto, Netto, Preis in USD/kg oder €/kg, Imag. EK, VK). „Anteilig Hilton“: dieselbe Position kopieren und ein anderes
  Zollregime wählen. Das Ergebnis erscheint bei jeder Eingabe – gerechnet vom Server.
- **Formeln (in Worten):** Seefracht je kg = Seefracht in € ÷ Netto aller Positionen. Versicherungswert eines Teils =
  (Warenwert des Teils + Anteil des Teils an der Seefracht nach kg) × (1 + imaginärer Gewinn); Prämie = Versicherungswert ×
  Satz des Teils. Die Prämie verteilt sich **nach Wert** auf die Positionen (Prämie ist ein Prozentsatz vom Wert): Versicherung
  je kg einer Position = Prämie des Teils × (Warenwert + Frachtanteil der Position) ÷ (Warenwert + Frachtanteil des Teils) ÷
  Netto der Position, also (Preis + Fracht je kg) × (1 + imaginärer Gewinn) × Satz. Die Summe je Teil bleibt die Prämie; die
  bisherige Excel verteilte nach kg (teure Artikel bekommen jetzt mehr Versicherung, günstige weniger). Zollwert je kg = Preis in € + Fracht je kg + Versicherung je kg – die
  Provision nur, wenn sie keine Einkaufsprovision ist (Einkaufsprovisionen gehören nicht zum Zollwert, Art. 71 Abs. 1
  Buchst. a Ziff. i UZK). Zoll je kg = Zollwert × Wertzoll + spezifischer Zoll (€/100 kg ÷ 100). Einstand je kg = Preis +
  Fracht + Versicherung + Provision + Zoll + Nebenkosten; Nebenkosten je kg = (Nachlauf + Finanzierung + Zahlungskosten) ÷
  Netto aller Positionen + Zuschlag; Finanzierung = Warenwert × Zins × Tage ÷ 360; Zahlungskosten = Warenwert × ‰ + fix.
  Je Teil und gesamt: Ist (Einstand × kg), Soll (Imag. EK × kg), VK-Wert, Rohertrag = VK − Ist, Marge vom VK, Aufschlag auf
  das Ist (das, was die Excel „% Marge“ nannte), Rohertrag je kg, Rückvergütung, WKZ, Rohgewinn. Ohne VK bei einer Position
  steht „VK fehlt“ statt einer Marge. Gerundet wird nur in der Anzeige.
- **Sätze (Stand 20.11.2026, Vorgaben des Inhabers – vor Verwendung in TARIC prüfen):** Hilton-Kontingent 20 %; für Ursprung
  AR, BR, PY, UY ab 01.05.2026 0 % (vorläufige Anwendung des Interimsabkommens EU-Mercosur,
  https://commission.europa.eu/topics/trade/eu-mercosur-trade-agreement_en); Mercosur-Kontingent Rindfleisch 7,5 % (99.000 t
  Schlachtkörperäquivalent; Anrechnung Netto × 1,3 nur bei den KN-Codes ohne Knochen 0201 30 00 und 0202 30 90, sonst
  „nicht ermittelbar“ mit Hinweis; nur AR, BR, PY, UY); Drittlandszoll KN
  0201 30 00 (frisch/gekühlt, ohne Knochen) 12,8 % + 303,4 €/100 kg und KN 0202 30 90 (gefroren, ohne Knochen) 12,8 % +
  304,1 €/100 kg (VO (EWG) Nr. 2658/87); EU-Ursprung kein Zoll; „anderer Satz“ frei mit Pflicht-Vermerk. Die Sätze stehen nur in
  `app/api/module/containerimport/kalkulation.php` (`CI_KALK_SAETZE`); ändert sich einer, dort ändern – Entwürfe rechnen
  sofort mit dem neuen Satz, festgeschriebene Fassungen nicht. Je Kalkulation lässt sich ein Satz überschreiben, nur mit
  Vermerk; ein leeres Feld heißt „Vorgabe“ (z. B. nur den Wertzoll ändern), ein Vermerk ohne Werte überschreibt nichts.
- **Prüfhinweise:** **Fehler** (Kalkulation unvollständig, nicht festschreibbar): Hilton- oder Mercosur-Kontingent für ein
  Ursprungsland, für das es nicht gilt; Mercosur-Kontingent mit Datum vor dem 01.05.2026; „EU-Ursprung“ für ein Land außerhalb
  der EU; Drittlandszoll ohne passenden KN-Code; Kurs, Datum oder Gewicht fehlt. **Warnung/Hinweis:** EU-Land in einem
  anderen Zollregime; VK fehlt; Imag. EK weicht mehr als 10 % vom Einstand ab; überschriebener Satz. Zahlen: „0.500“ wird als
  0,5 gelesen; ein Punkt vor drei Ziffern, der über die Grenze des Feldes führt (z. B. Preis „9.875“), wird abgelehnt –
  bitte Komma als Dezimalzeichen verwenden. Grenzen: Kurs bis 10, Preis, Imag. EK und VK bis 1.000 je kg. Für Mercosur-Ursprung ohne Hilton zeigt die Seite den Zoll mit und ohne
  Mercosur-Kontingent nebeneinander.
- **Fassungen (GoBD):** Eine neue Kalkulation ist ein Entwurf („vorläufig“). „Endgültig festschreiben“ (nur ohne Fehler, mit
  Rückfrage) hält die geprüfte Eingabe, das Ergebnis mit den wirksamen Sätzen, Container, wer und wann fest – danach unveränderlich. Änderungen nur noch über
  „Neue Fassung anlegen“ mit Pflicht-Grund; alle Fassungen bleiben ansehbar, gelöscht wird nichts. Anlegen, neue Fassung
  und Festschreiben stehen im Aktivitätsprotokoll.
- **Drucken und CSV:** „Drucken“ gibt Kopf, Prüfhinweise und Ergebnis im A4-Querformat aus, „CSV“ eine Datei für Excel
  (Semikolon, Dezimalkomma; erste Zeile mit Fassung und Stand, auch „mit ungespeicherten Änderungen“). Ein Excel-Export ist nicht eingebaut (die vorhandenen Arbeitsmappen-Erzeuger gehören anderen
  Modulen).
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion zeigt den Reiter nicht und fasst das neue
  Dokument nicht an; nach der Rückkehr ist alles wieder da.

## 16. EUDR: Umrisse abgeschlossener Bewertungen in eigenen Dokumenten (ab dem Release mit KERN-3b)

Korrektur aus dem Nachtlauf 22./23.11.2026. Kein Schritt auf dem Server, keine Migration, keine neuen Rechte.

- **Was war falsch:** Jeder Abschluss einer EUDR-Bewertung kopierte die Umrisse aller Farmer ins Dokument der Container.
  Dieses Dokument liest jede Aktion des Moduls ganz. Ab rund 200 Abschlüssen (je 10 Farmer zu 200 Punkten) fiel das ganze
  Modul mit einem Speicherfehler aus (*getestet* mit erzeugten Daten).
- **Was jetzt gilt:** Die Umrisse eines Abschlusses liegen in einem eigenen Dokument
  `containerimport-eudr-schnappschuss/<Kennung>`, einmal geschrieben und nie geändert (GoBD, GR-106). Am Container stehen die
  Farmer ohne Umriss und ein Verweis mit SHA-256-Prüfsumme. Karte im Fenster „Container“ und „GeoJSON für TRACES“ lesen die
  Umrisse von dort und prüfen die Prüfsumme; passt sie nicht, verweigern sie mit einem Hinweis. Wiederöffnen löscht nichts:
  Der frühere Abschluss verweist weiter auf sein Dokument, ein neuer Abschluss legt ein neues an.
- **Bestehende Abschlüsse** behalten ihre eingebetteten Umrisse und werden genauso angezeigt und exportiert (*getestet*,
  Testgruppe `containerimport`). Sie werden nicht umgeschrieben.
- **Gemessen** (*getestet*, `memory_limit = 128M`): 200 Abschlüsse mit je 10 Farmern zu 200 Punkten brauchten vorher mehr
  als 128 MiB (Abbruch), jetzt 32 MiB; das Dokument der Container hat dann 1,9 statt 11,5 MiB. 61 Abschlüsse mit je
  4001 Punkten: 0,19 statt 5,7 MiB.
- **Sicherung:** Die neuen Dokumente kommen mit der täglichen Sicherung mit – im Dateibetrieb als Unterordner im Archiv, im
  SQLite-Betrieb in der Datenbank (*getestet* mit `deploy/sichern.sh` in einem Wegwerf-Ordner, beide Speicherarten).
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion liest alle Container weiter und beschädigt
  nichts. Bei Abschlüssen ab diesem Release sieht sie aber keine Umrisse: Die Karte im Fenster bricht ab (TypeError in der
  Browser-Konsole), „GeoJSON für TRACES“ liefert die Farmer mit `"geometry": null` – **diese Datei während des Rückfalls
  nicht bei TRACES einreichen**. Liste, Profil
  und Druck zeigt sie wie gewohnt. Nach der Rückkehr auf dieses Release ist alles wieder da (*getestet* mit dem Stand vor der
  Korrektur gegen Daten dieses Stands).

## 17. Argentinien: Tiere laut VISEC Carne (ab dem Release mit der VISEC-Abfrage)

Auftrag des Inhabers 24.11.2026: Bei Lieferungen aus Argentinien die Daten von VISEC Carne (`https://carne.visec.com.ar`)
abrufen. VISEC ist die Plattform der argentinischen Rindfleischkette zur EUDR. Jedes Tier (Caravana = Ohrmarke) wird dort gegen
Entwaldung nach dem 31.12.2020, Schutzgebiete und Legalität geprüft. VISEC zertifiziert nicht – das Ergebnis stützt die eigene
Prüfung. Ohne Token auf dem Server gibt es den Knopf nicht. Weil sich die Container-Beschreibung ändert, startet dieses
Release alle Container neu (kurze Unterbrechung aller Adressen, auch der Kundenseite).

**So arbeitet man damit:** Im Fenster eines gespeicherten Containers erscheint bei Herkunftsland Argentinien der Bereich „Tiere laut VISEC“.
Dort die DTE-Nummern aus den Papieren eintragen (Documento de Tránsito Electrónico, Transport der Tiere zum Schlachthof; eine
je Zeile). „Speichern und bei VISEC abfragen“ speichert den Container und holt je DTE Tropa, Daten und den Stand jedes Tiers.
Das Risikoprofil bekommt das Kriterium „Tiere laut VISEC (Argentinien)“:

| VISEC meldet | Kriterium |
| --- | --- |
| mindestens ein Tier ungültig | kritisch – „vernachlässigbar“ ist dann beim Abschluss nicht möglich |
| DTE noch nicht abgefragt, bei VISEC unbekannt oder ohne Tiere | offen |
| Tiere noch in Prüfung (wartet, in Validierung, Nummer bei SENASA unbekannt, von VISEC nicht erfasst) | offen |
| alle Tiere aller DTE gültig | in Ordnung, mit Zahl der Tiere und Datum der Abfrage |

Container ohne DTE-Nummern haben das Kriterium nicht; für sie ändert sich nichts. Nach dem Abschluss der Bewertung wird nicht
mehr abgefragt; der Abschluss hält das Kriterium und die Antworten von VISEC fest, wie sie in diesem Moment galten. Während
der Abfrage (bis rund 40 Sekunden) ist das Fenster gesperrt.

**Einrichten (einmal, Serverkonsole, Ordner `/opt/wochenangebot`):**

1. Bei VISEC anmelden → Profil („Tu información personal“) → „Token de acceso a la API“ → „Generar token“. Ein neu erzeugter
   Token ersetzt den alten.
2. In `.env` eine Zeile ergänzen: `VISEC_API_TOKEN=<Token>` (nie ins Repository, nie in einen Chat).
3. `docker compose up -d app-mitarbeiter`
4. Prüfen: einen Container aus Argentinien öffnen, eine DTE-Nummer aus den Papieren eintragen, „Speichern und bei VISEC
   abfragen“. Das ist der erste echte Abruf – weicht die Anzeige vom Erwarteten ab, bitte ein Bildschirmfoto zurückmelden.

**Token abgelaufen:** Die Abfrage meldet „VISEC lehnt den Zugangstoken ab“ – Schritte 1 bis 3 wiederholen. Wie lange ein
Token gilt, nennt VISEC nicht.

**Abschalten:** Zeile in `.env` leeren, Schritt 3. Der Knopf verschwindet; eingetragene Nummern, Ergebnisse und das
Kriterium bleiben.

- **Was an VISEC geht:** je DTE nur die Nummer, mit dem Token des Kontos. Keine Namen, keine Containernummer. Jede Abfrage
  steht im Aktivitätsprotokoll. Für das Verzeichnis der Verarbeitungstätigkeiten: VISEC Carne (Betreiber RDI 2K, Argentinien)
  als Empfänger von DTE-Nummern.
- **Schnittstelle** (Stand 24.11.2026, Beschreibung im Profil bei VISEC unter „Consultá la documentación de la API“): es gibt
  nur die Abfrage eines DTE und einer einzelnen Caravana. Die Liste „Mis embarques“ und der GeoJSON-Download der Flächen sind
  nur in der Weboberfläche von VISEC zu haben, nicht über die Schnittstelle.
- **Gespeichert** wird je Container und DTE die jüngste Antwort, verdichtet: Kopfdaten, Zahl der Tiere je Stand, höchstens
  100 Ohrmarken ungültiger bzw. noch offener Tiere und die Kennung der Anfrage bei VISEC (Dokument `containerimport-visec`,
  vertraulich). Die vollständige Liste der Ohrmarken bleibt bei VISEC. Ein Fehler von VISEC überschreibt nichts – auch kein
  anderer Fehlercode als „nicht gefunden“ (die Seite meldet ihn). Fragen zwei Bearbeiter gleichzeitig ab, gilt die zuletzt
  gestellte Abfrage.
- **Grenzen:** höchstens 30 DTE je Container; je Abfrage 15 Sekunden Frist, alle zusammen höchstens 40 Sekunden. Reicht die
  Zeit nicht für alle, nennt die Seite die Zahl der übrigen („bitte später erneut abfragen“); der nächste Klick beginnt mit
  den nie abgefragten, danach kommen die ältesten Antworten. Scheitert VISEC an einer Nummer, werden die anderen trotzdem
  abgefragt. Scheitern alle, kommt nur die Meldung.
- *Getestet* mit nachgebautem Dienst (Gruppe `containerimport_visec`). Die Antwortfelder stammen aus der Beschreibung der
  Schnittstelle bei VISEC; **ein echter Abruf ist noch nicht geprüft** (Schritt 4).
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion liest alle Container weiter und behält die
  DTE-Nummern beim Speichern; sie zeigt Bereich und Kriterium nicht.

## 18. Landrechte: eigene Prüfung in LandMark (ab dem Release mit LandMark)

Auftrag des Inhabers 16.12.2026: [LandMark](https://landmarkmap.org/map) als eigenen Punkt in der EUDR-Prüfung.
LandMark (World Resources Institute u. a., CC BY 4.0) zeigt Land indigener Völker und lokaler Gemeinschaften.

- **Im Fenster „Farmer“** steht unter „Eigene Gegenprüfung: Entwaldung und Landrechte“ ein Verweis auf LandMark. Lage der
  Fläche dort ansehen (Ebenen „Indigenous Peoples’ and Local Community Lands“ und „Indicative Areas“) und das Ergebnis
  mit dem Portal „LandMark (Landrechte)“ eintragen: „ohne Befund“ = keine Überschneidung, „Befund“ = Überschneidung.
  Ein Feld „Baumverlust“ gibt es dafür nicht.
- **Neuer Punkt im Risikoprofil** „Indigenes und Gemeinschaftsland (eigene Prüfung in LandMark)“: offen, solange ein
  Farmer nicht in LandMark geprüft ist; kritisch bei einem Befund (jüngster Eintrag zählt); sonst in Ordnung. Ein
  LandMark-Eintrag zählt nie für die Gegenprüfung der Entwaldung und umgekehrt.
- **Folge ab dem Release:** Farmer ohne LandMark-Prüfung zeigen Gelb, Container mit offener Bewertung einen offenen Punkt
  mehr. Abgeschlossene Bewertungen bleiben unverändert (Schnappschuss, GR-106).
- **Nichts geht an LandMark:** Es gibt keinen Abruf vom Server und keine Kartenebene; LandMark öffnet der Bearbeiter selbst.
  Fehlen dort Daten, heißt das nicht, dass keine Rechte bestehen.
- **Rückweg:** Vorversion einspielen. Achtung: Die Vorversion kennt das Portal „landmark“ nicht – eingetragene
  LandMark-Prüfungen zählen dort als Gegenprüfung der Entwaldung, und das Fenster „Farmer“ kann sie nicht anzeigen.

## 19. Fenster „Container“ mit Reitern, Prüfung im Container, offene Punkte quittieren (ab dem Release mit den Reitern)

Auftrag des Inhabers 16.12.2026: Das Fenster „Container“ war zu lang; alle Prüfungen sollen direkt im Container laufen, und
offene Punkte sollen sich als Hinweis quittieren lassen.

- **Reiter** oben im Fenster: **Daten** (Container, Sorgfaltserklärung, Notiz) · **Farmer** (Gesamtprüfung, Farmer, Nummern,
  Karte) · **Prüfung** (Risikoprofil, Prüfung der Farmer, VISEC, Nachweise des Lieferanten) · **Dokumente**. Farmer und
  Prüfung tragen eine Ampel. Der gewählte Reiter bleibt beim nächsten Öffnen; ein neuer Container beginnt bei „Daten“.
  „Speichern“ speichert wie bisher alle Reiter zusammen.
- **Prüfung der Farmer im Container:** Im Reiter „Prüfung“ den Farmer wählen; darunter stehen Bildauswertung, Fläche als
  GeoJSON, Global Nature Watch, Whisp, LandMark, „In Whisp prüfen“, die bisherigen Einträge und das Formular – wie im
  Fenster „Farmer“, das die Prüfung weiter hat (für Farmer ohne Container). Eintragen lässt das Fenster offen; Profil und
  Ampeln werden neu gezeichnet, ungespeicherte Eingaben in den anderen Reitern bleiben.
- **Offene Punkte quittieren:** Bei jedem **offenen** Punkt des Risikoprofils „Mit Anmerkung quittieren …“ (mindestens
  5 Zeichen). Der Punkt zählt dann als Hinweis („quittiert“, mit Anmerkung, Datum und Bearbeiter), die Ampel wird grün.
  **Kritische Punkte lassen sich nicht quittieren.** Beim Abschluss mit „Risiko vernachlässigbar“ bleibt eine Begründung
  (mindestens 20 Zeichen) Pflicht, solange ein Punkt quittiert ist – wie bei offenen Punkten.
- **Wann eine Quittung gilt:** nur für die Lage, die der Bearbeiter gesehen hat. Hat sich der Punkt inzwischen geändert,
  lehnt der Server das Quittieren ab und die Seite lädt neu. Ändert sich die Lage später (anderer Text, andere Farmer des
  Punkts oder des Containers), gilt die Quittung nicht mehr: der Punkt ist wieder offen, die alte Quittung steht dabei – und
  sie lebt auch nicht wieder auf, wenn die Lage zurückkehrt (Speichern des Containers und jede Quittung markieren sie als
  ungültig). „Quittung aufheben“ macht den Punkt wieder offen. Quittungen stehen im Schnappschuss des Abschlusses und in der
  Druckfassung.
- **Konflikte:** Wer im offenen Fenster prüft oder quittiert, während jemand anderes den Container speichert, bekommt beim
  Speichern des Fensters wie bisher „inzwischen von jemand anderem geändert“ – die fremde Änderung wird nicht überschrieben.
  Enter in einem Feld der Gegenprüfung trägt die Prüfung ein (speichert nicht den Container bzw. Farmer).
- **Daten:** Container tragen neu `quittungen` (Liste: Kriterium, Anmerkung, Schlüssel der Lage, wann, von wem, ggf.
  `ungueltig`). Offene Punkte im Profil tragen ihren `schluessel`. Neue Aktion `containerimport_eudr_quittung` (EUDR
  bearbeiten, CSRF, nicht nach dem Abschluss; `schluessel` des gesehenen Punkts, sonst 409).
- **Rückweg:** Vorversion einspielen. Sie lässt `quittungen` unberührt (Speichern behält unbekannte Felder), zeigt sie aber
  nicht: quittierte Punkte sind dort wieder offen.

## 20. LandMark automatisch abgleichen (ab dem Release mit dem Abgleich)

Auftrag des Inhabers 16.12.2026 („geht das nicht automatisch?“): LandMark-Prüfung ohne Suchen auf der Karte.

- **Daten auf dem eigenen Server:** Die Pakete „Indigenous Peoples' and Local Community Lands“ und „Indicative Areas“ von
  LandMark (landmarkmap.org, Formular unter Data → Access data; Lizenz CC BY 4.0 laut Nutzungsbedingungen, CC BY-SA 4.0
  laut Download-Seite – beide erlauben die gewerbliche Nutzung mit Quellenangabe). `deploy/landmark-laden.sh` lädt sie,
  behält nur die Herkunftsländer (wie `EUDR_LAENDER` ohne die Länder mit hohem Risiko) und legt sie als
  `daten-karte/landmark.sqlite` ab (rund 150 MB, nicht in den Sicherungen, nie ausgeliefert). Beim Abgleich geht nichts
  an fremde Dienste. Stand 06/2026: Paraguay 866 Flächen und 183 Orte ohne Umriss, Argentinien 193 große Hinweisgebiete und
  1 873 Orte, Brasilien, Bolivien, Kolumbien, Ecuador, Peru, Mexiko, Neuseeland; Uruguay hat in LandMark keine Daten.
- **Einmalig auf dem Server** (nur mit Freigabe): `cd /opt/wochenangebot && sh deploy/landmark-laden.sh pruefen`, dann
  `sh deploy/landmark-laden.sh` (Probe im Container, Download rund 700 MB, Umwandeln wenige Minuten, mindestens 8 GB frei;
  verworfen wird ein Ergebnis ohne beide Ebenen oder ohne Daten für Paraguay, Argentinien, Brasilien und Neuseeland).
  Neue Fassung (etwa jährlich): Adressen aus dem Formular als `LANDMARK_QUELLEN="… …" sh deploy/landmark-laden.sh`.
- **Im Reiter „Prüfung“ und im Fenster „Farmer“** steht über den Portalen der Kasten „Abgleich mit LandMark“: Flächen und
  Orte im Umkreis von 10 km mit Abstand und Beschreibung (indigen/Gemeinschaft, staatlich anerkannt, dokumentiert,
  Kategorie, Quelle) und ein Vorschlag. „In die Gegenprüfung übernehmen“ füllt das Formular (Portal LandMark, Ergebnis,
  Bemerkung mit Datenstand) – eingetragen wird erst mit „Gegenprüfung eintragen“. Gespeichert wird beim Abgleich nichts.
- **Vorschlag** (bewusst vorsichtig): „Befund“ nur bei Überschneidung mit einer eingezeichneten Fläche; „ohne Befund“ nur,
  wenn keine Fläche und kein Ort näher als 1 km liegt, für das Land des Farmers Daten geladen sind (beide Pakete), die
  Fläche im angegebenen Land liegt und der Abgleich vollständig war. Sonst kein Vorschlag mit Grund – Grenzlage
  (Hinweisgebiet überschneidet oder liegt nah, Ort ohne Umriss oder Fläche näher als 1 km), keine Daten für das Land
  (Uruguay: LandMark hat dort keine Daten), Lage passt nicht zum Land, Abgleich zu aufwendig (sehr dichte Gebiete wie
  Neuseeland bei Farmen mit vielen Punkten; ein schon gefundener Befund bleibt). Ist ein Farmer nur als Punkt mit einer
  angegebenen Fläche erfasst, kommt der Radius dieser Fläche zu dem einen Kilometer hinzu (5.000 ha: rund 4 km): Wo genau der
  Betrieb liegt, sagt der Punkt nicht. Das Ergebnis bleibt dann leer, der Bearbeiter entscheidet. Hinweisgebiete betreffen vor allem Argentinien (oft Zehntausende Hektar groß).
- **Grenzen:** Fehlt eine Fläche in LandMark, heißt das nicht, dass keine Rechte bestehen. Datenstand nur so aktuell wie
  der letzte Lauf des Skripts. Flächen über die Datumsgrenze (Chatham-Inseln) werden nicht richtig geprüft.
- **Ohne geladene Daten** zeigt der Kasten „noch nicht geladen“; LandMark lässt sich wie bisher selbst öffnen.
- **Neue Aktion** `containerimport_eudr_landmark` (GET, „EUDR ansehen“). **Rückweg:** Vorversion einspielen (der Kasten
  fehlt dann); Daten entfernen mit `sh deploy/landmark-laden.sh entfernen`.

## 21. Alle Farmer auf einmal prüfen, Prüfungen aktuell halten (ab dem Release mit der Sammelprüfung)

Auftrag des Inhabers 16.12.2026 („bitte 2–5 umsetzen“, Punkte 2 und 3): weniger Klicks in der Prüfung, Daten aktuell halten.

- **Kasten „Alle Farmer auf einmal“** im Reiter „Prüfung“ (nur bei offener Bewertung), über der Prüfung des einzelnen
  Farmers: je Farmer eine Zeile mit Landrechte (LandMark) und Entwaldung (Whisp). Sobald der Reiter offen ist, gleicht der
  eigene Server jeden Farmer ohne gültige Prüfung der Landrechte mit LandMark ab (nichts geht hinaus, nichts wird gespeichert).
  **Whisp startet nur auf Knopfdruck** („Whisp für n Farmer starten“, nur mit „EUDR bearbeiten“ und eingerichtetem
  Schlüssel): dann gehen die Umrisse der Farmer ohne gültige Prüfung der Entwaldung (ohne Namen) an die FAO – je Farmer ein
  Vorgang wie bisher, höchstens zwei zugleich, jeder Versand im Protokoll. Farmer mit nur einem Punkt gehen nicht an Whisp.
  Drosselt Whisp oder lehnt es den Schlüssel ab, bricht der Lauf ab (die übrigen Umrisse gehen nicht hinaus); die Aktion
  `containerimport_eudr_whisp` meldet die Drosselung dafür neu mit 429 statt 502. LandMark prüft nacheinander (Last auf dem
  eigenen Server).
  Ein Klick auf den Namen wählt den Farmer für die einzelne Prüfung darunter.
- **„Alle eindeutigen Vorschläge übernehmen (n)“** zeigt erst die Liste der Einträge („Farmer · Quelle: Befund/ohne Befund“)
  und trägt sie nach „Jetzt eintragen“ mit heutigem Datum ein – in einem Schritt, alle oder keiner (ab 201 Einträgen in Schritten zu 200;
  scheitert einer, nennt die Meldung, wie viele schon eingetragen sind). Übernommen werden nur
  Vorschläge für Farmer ohne gültige Prüfung zum Thema; Grenzlagen, fehlende Daten und unklare Ergebnisse bleiben ohne
  Vorschlag und beim Bearbeiter (wie bisher nie still „ohne Befund“). Die Bemerkung ist der Text des Abgleichs bzw. von Whisp.
- **Gültigkeit einer Gegenprüfung:** Eine Entwarnung („ohne Befund“) zählt im Risikoprofil nur, solange sie **nicht älter
  als 12 Monate** ist und der **Umriss des Farmers seither nicht geändert** wurde. Danach steht sie weiter am Farmer (mit dem
  Vermerk „zählt nicht mehr: älter als 12 Monate“ bzw. „die Fläche wurde danach geändert“), der Punkt ist wieder offen und
  muss neu geprüft werden. **Ein Befund verfällt nie** – weder nach 12 Monaten noch mit einem neuen Umriss (sonst ließe sich
  ein roter Farmer durch Abwarten oder neues Einlesen grün bzw. quittierbar machen). Er bleibt, bis dasselbe Portal mit einer
  jüngeren Prüfung entwarnt; veraltet diese Entwarnung, ist der Punkt offen, der ältere Befund lebt nicht wieder auf.
  (Vorgabe zur Entscheidung des Inhabers: Soll ein Befund am alten Umriss nach einer Korrektur der Fläche wegfallen, ist das
  eine Zeile in `eudr_pruefungen`.) Prüfungen von vor diesem Release haben keine Kennung der Fläche und gelten für jeden
  Umriss, Entwarnungen aber ebenfalls nur 12 Monate. Abgeschlossene Bewertungen bleiben, wie sie waren (Schnappschuss).
- **Quittungen** gelten weiter nur für die Lage beim Quittieren: Wird ein Farmer durch Zeitablauf wieder offen, ändert sich
  die Lage des Punkts – die Quittung steht dann als frühere Quittung dabei, der Punkt ist neu zu quittieren.
- **Kennung der Fläche:** Jede neue Gegenprüfung speichert die Kennung des geprüften Umrisses (`flaeche`). Hat sich der
  Umriss zwischen Prüfen und Eintragen geändert, lehnt der Server ab („inzwischen geändert – bitte neu prüfen“) und die Seite
  lädt neu.
- **Datenstand von LandMark:** Sind die LandMark-Daten älter als ein Jahr (Fassung im Namen, z. B. v202606), zeigen der
  Kasten und der Abgleich am Farmer einen Hinweis: neue Fassung laden (Abschnitt 20, `LANDMARK_QUELLEN`). Die Diagnose des
  Plattformkerns zeigt den Datenstand bewusst nicht – sie hinge sonst von einem Fachmodul ab.
- **Daten:** Gegenprüfungen tragen neu `flaeche` (sha1 der Koordinaten). In der Sicht der Farmer neu `flaecheKennung` und je
  Gegenprüfung `ungueltig` ('', 'alt', 'flaeche') – berechnet, nie gespeichert. Die Aktion `containerimport_eudr_gegenpruefung`
  nimmt zusätzlich `liste` (bis 200 Einträge) und `flaeche`; ohne beides verhält sie sich wie bisher.
- **Rückweg:** Vorversion einspielen. Sie liest `flaeche` nicht (Speichern behält das Feld) und zählt dann wieder jede
  Gegenprüfung ohne Altersgrenze.

## 22. Sorgfaltserklärung an TRACES übermitteln (ab dem Release mit der TRACES-Anbindung)

Auftrag des Inhabers 16.12.2026: Die Sorgfaltserklärung (DDS) eines Containers soll direkt aus dem Dashboard an das
EU-Informationssystem TRACES gehen, statt sie dort von Hand abzutippen; Referenz- und Verifikationsnummer stehen danach am
Container (die Importabteilung braucht die Referenznummer für die Zollanmeldung). **Gebaut und getestet nur gegen die
Testumgebung von TRACES (Acceptance).** Produktion erst, wenn der Inhaber das ausdrücklich in `.env` umstellt. Ohne Zugangsdaten
auf dem Server gibt es den Knopf nicht; die Nummern lassen sich wie bisher von Hand eintragen. Weil sich die
Container-Beschreibung ändert (neue Umgebungsvariablen), startet dieses Release alle Container neu (kurze Unterbrechung).

**So arbeitet man damit:** Fenster „Container“ → Reiter „Daten“ → unter „Sorgfaltserklärung im EU-Informationssystem (TRACES)“
steht der Bereich „Übermittlung an TRACES“ mit der Umgebung (gelb „Testumgebung“, rot „Produktion“).

1. Bewertung mit „Risiko vernachlässigbar“ abschließen (vorher gibt es keinen Knopf). Zolltarifnummer (Auswahl der
   Rinder-Positionen, z. B. 0201 30) und „Menge netto (kg)“ müssen am Container stehen; fehlen sie, lassen sie sich nach dem
   Abschluss **einmal** nachtragen.
2. „An TRACES übermitteln (Testumgebung)“ → die Bestätigung nennt, was hinausgeht → „Jetzt übermitteln“. Der Container wird
   vorher gespeichert; während der Übermittlung (bis rund eine Minute) ist das Fenster gesperrt. Steht im Feld
   „Referenznummer“ schon eine Nummer **von Hand**, übermittelt der Server nicht (die Erklärung liegt dann schon bei TRACES);
   die Bestätigung weist darauf hin. Ist die Nummer falsch: erst löschen und speichern.
3. TRACES vergibt die Referenznummer erst nach seiner Prüfung – laut TRACES frühestens eine Stunde nach dem Übermitteln
   nachsehen. „Status bei TRACES abrufen“ holt Stand, Referenz- und Verifikationsnummer.
   - **Testumgebung:** die Nummern stehen nur im Bereich „Übermittlung an TRACES“, gekennzeichnet als „Nummern der
     Testumgebung (nicht für die Zollanmeldung)“. Sie kommen **nie** in die Felder der Sorgfaltserklärung und sperren nichts –
     dort bleibt, was die Importabteilung von Hand einträgt (Testphase parallel zum bisherigen Weg).
   - **Produktion:** die Nummern kommen in die Felder der Sorgfaltserklärung (Datum = Tag der Übermittlung in deutscher Zeit);
     danach lassen sich diese Felder nicht mehr von Hand ändern. Wird die Erklärung bei TRACES zurückgezogen, leert der
     Statusabruf die Felder; die zurückgezogene Nummer nimmt der Container dort nicht wieder an, eine andere schon.
4. Lehnt TRACES ab, steht der Grund am Container; dann kann eine neue Erklärung übermittelt werden (interne Referenz
   „Partie/2“ usw.), die abgelehnte bleibt unter „Frühere Übermittlungen“ sichtbar.

**Was übermittelt wird** (Schnittstelle V4, `EUDRDueDiligenceStatementServiceV4`, aufgebaut nach WSDL/XSD von TRACES und den
offiziellen Beispielen): Rolle OPERATOR, Tätigkeit IMPORT, interne Referenz = Partienummer, eine Ware mit Bezeichnung („Ware“,
höchstens 150 Zeichen), Nettomasse in kg und Zolltarifnummer, je Farmer des **Abschlusses** mit einreichbarer Fläche ein Erzeuger
(Land, Name des Erzeugers bzw. Farmers, Fläche als GeoJSON wie in der Datei „GeoJSON für TRACES“), Geolokalisierung
**vertraulich** (wird nicht an Abnehmer weitergegeben). Nicht übermittelt: Land der Tätigkeit und Eingangsland (laut XSD
freiwillig), Kommentar, gruppierte Erklärungen. Zolltarifnummern nur Rinder nach Anhang I der EUDR (0102, 0201, 0202,
0206 10/22/29, 1602 50; Häute und Leder seit der Delegierten VO (EU) 2026/2102 nicht mehr) – Liste `CI_TRACES_HS` in
`app/api/module/containerimport/traces.php`, vor Verwendung prüfen.

**Nie doppelt:** Der Server merkt sich die Übermittlung unter der Sperre der Container vor, sendet und trägt dann die Kennung
von TRACES ein – auch wenn sich der Container währenddessen geändert hat (die Kennung geht nie verloren). Jeder Versuch hat
eine eigene interne Referenz („Partie“, dann „Partie/2“, „Partie/3“ …). Lehnt TRACES mit Fehlern laut XSD ab (Meldung mit Feld
und Code von TRACES), bleibt am Container nichts hängen. Ist offen, ob die Erklärung angekommen ist (Abbruch, Zeitlimit,
verlorene Antwort, Fehler ohne Begründung wie „InternalSystemException“ oder Serverfehler 5xx), bleibt der Container gesperrt
(„Ausgang unklar“); „Status bei TRACES abrufen“ sucht dann über die interne Referenz: gefunden (nur, was TRACES nach dem Senden
angelegt hat und genau mit dieser internen Referenz; ein Datum ohne Zeitzone mit 14 Stunden Spielraum, damit die eigene
Erklärung nie übersehen wird) → eingetragen; nicht gefunden → „noch nicht gefunden“, **wieder frei erst 15 Minuten nach dem
Senden** (TRACES legt mitunter verspätet an). Ein Vorgang der **Produktion** sperrt den Container immer, auch wenn der Server
inzwischen auf die Testumgebung steht – so entsteht über Hin- und Herstellen nie eine zweite echte Erklärung. Den Stand fragt der Server höchstens einmal je Minute und Container ab, auch nach einem
fehlgeschlagenen Versuch (TRACES bittet, nicht in kurzer Folge nachzufragen).

**API-Zugang beantragen und einrichten (einmal; nur der Inhaber bzw. mit seiner Freigabe):**

1. In der **Testumgebung** von TRACES (https://acceptance.eudr.webcloud.ec.europa.eu/tracesnt/) anmelden – der Betreiber
   (Standard-Fleisch) muss dort angelegt und der Nutzer verknüpft sein (Testumgebung und Produktion sind getrennt).
2. Profil → „Edit Profile“: der Wert „username“ ist der **Benutzername**. Abschnitt „Web Services Access“ → „Active“ →
   „Authentication Key“ (40 Zeichen, 2 Jahre gültig, Verlängerung ab 180 Tage vor Ablauf) ist der **Schlüssel**; dort steht auch
   die **Client-ID** (WebServiceClientId). Fehlt der Abschnitt oder der Knopf: Zugang per E-Mail an SANTE-TRACES@ec.europa.eu
   beantragen (Betreff beginnt mit „EUDR API“, Entwurf im PR).
3. In `.env` auf dem Server ergänzen (nie ins Repository, nie in einen Chat):
   `TRACES_API_BENUTZER=…`, `TRACES_API_SCHLUESSEL=…`, `TRACES_CLIENT_ID=…`; `TRACES_URL` leer lassen (= Testumgebung).
4. `docker compose up -d app-mitarbeiter`
5. Prüfen: als Administrator einen Container öffnen → „Verbindung testen“ (Echo-Dienst, nur Testumgebung) muss „OK“ melden.
   Danach einen Test-Container übermitteln und nach einer Stunde den Stand abrufen. Das ist der erste echte Aufruf –
   weicht etwas ab, bitte Bildschirmfoto und Meldung zurückmelden.

**Produktion (nur auf ausdrückliche Entscheidung des Inhabers):** Zugang in der Produktion von TRACES genauso holen, in `.env`
die drei Werte der Produktion eintragen und `TRACES_URL=https://eudr.webcloud.ec.europa.eu/tracesnt/` setzen, Schritt 4. Die
Seite zeigt dann rot „Produktion“, der Verbindungstest entfällt (gibt es dort nicht). Andere Adressen als diese beiden schalten
die Übermittlung aus. Erklärungen aus der Testumgebung bleiben am Container mit ihrer Umgebung stehen (auch offene oder schon
verfügbare); sie blockieren nichts – der Container lässt sich in der Produktion übermitteln, der Testvorgang wandert unter
„Frühere Übermittlungen“. Ihr Stand lässt sich nach dem Umstellen nicht mehr abrufen (kein Knopf; der Server antwortet mit
einer klaren Meldung). Container mit einer von Hand eingetragenen Referenznummer bleiben gesperrt. Umgekehrt gilt das nicht:
Wird der Server von der Produktion zurück auf die Testumgebung gestellt, bleiben Container mit einer Erklärung der Produktion
gesperrt (Meldung: zur Klärung wieder auf die Produktion stellen). Wird eine Erklärung der Produktion in TRACES zurückgezogen,
storniert oder abgelehnt, nimmt „Status abrufen“ ihre Nummer aus den Feldern der Sorgfaltserklärung (am Vorgang bleibt sie
sichtbar); danach lässt sich der Container neu übermitteln.

**Abschalten:** die drei Werte in `.env` leeren, Schritt 4. Der Knopf verschwindet; Übermittlungen und Nummern bleiben.

- **Was an TRACES geht:** der Inhalt oben, Benutzername und Client-ID; der Schlüssel nie, nur sein Hash (WS-Security
  PasswordDigest mit Zeitstempel). Jede Übermittlung, ihr Ergebnis, jede Statusabfrage und jeder Verbindungstest steht im
  Aktivitätsprotokoll. Für das Verzeichnis der Verarbeitungstätigkeiten: EU-Kommission (TRACES) als Empfänger von Namen der
  Erzeuger und Flächen der Farmer.
- **Gespeichert** am Container (Dokument `containerimport-eudr-sendungen`, nur erweitert): `traces` (Umgebung, interne Referenz,
  Kennung, Stand, Referenz- und Verifikationsnummer, Hinweis und Ablehnungsgrund von TRACES, Mitteilung der Behörde, wer wann
  übermittelt und abgefragt hat, letzter Abfrageversuch, Zahl der Versuche, was gesendet wurde samt Kennung des Schnappschusses,
  frühere Übermittlungen) und `ddsVerifikation` (neben `dds`, damit die Vorversion sie beim Speichern behält; nur aus der
  Produktion). Neue Aktionen: `containerimport_traces_einreichen`, `containerimport_traces_status` („EUDR bearbeiten“,
  CSRF), `containerimport_traces_echo` (Administratoren).
- **Grenzen:** eine Ware je Erklärung (Nummer des Containers); höchstens 1 000 Erzeuger und 25 MB; Ändern oder Zurückziehen
  einer übermittelten Erklärung (72 Stunden) nur in TRACES selbst. Wird eine Bewertung nach der Übermittlung wieder geöffnet,
  bleibt die Erklärung bei TRACES unverändert.
- *Getestet* mit nachgebautem SOAP-Dienst (Gruppe `containerimport_traces`, das Umstellen auf die Produktion mit einem zweiten
  Server auf denselben Daten – gesendet wird auch dort nur an den Nachbau); die gesendete Erklärung wurde gegen die XSD von
  TRACES geprüft. **Ein echter Aufruf von TRACES ist noch nicht geprüft** (Schritt 5) – es fehlen die Zugangsdaten.
- **Rückfall:** `sh /opt/wochenangebot/deploy/release-zurueck.sh`. Die Vorversion liest alle Container weiter, behält `traces`
  und die Verifikationsnummer beim Speichern (unbekannte Felder bleiben), zeigt beides aber nicht; die von TRACES vergebene
  Referenznummer ist dort wieder von Hand änderbar.

## 23. Auswertung je Lieferant, Schlachthof und Farmer; Partie im Bestand (ab dem Release mit der Auswertung)

Auftrag des Inhabers 16.12.2026: sehen, von welchem Lieferanten, Schlachthof und Farmer die Ware kommt und wie sie bei der
EUDR-Prüfung abschneidet – Grundlage, Lieferanten nach ihrem Risiko zu steuern; dazu den Container über die Partienummer mit
dem Bestand verbinden. Kein Schritt auf dem Server, keine Migration, keine neuen Rechte, kein neues Dokument. Es wird nichts
gespeichert – beide Teile lesen nur.

- **Ansicht „Auswertung“** (Reiter EUDR, neben „Farmer“): umschaltbar je Lieferant, je Schlachthof, je Farmer, dazu der
  Zeitraum (alle, letzte 3 bzw. 12 Monate, dieses Jahr, Vorjahr) und wie überall „Archivierte anzeigen“. Je Zeile: Zahl der
  Container und ihr Zeitraum, Menge (Summe „Menge netto“, Container ohne Menge werden genannt), Bewertungen (nicht
  vernachlässigbar, vernachlässigbar, in Prüfung), die drei häufigsten offenen oder kritischen Punkte des Risikoprofils und
  die Farmer mit Befund. Die Ampel vorn: rot bei einer Bewertung „nicht vernachlässigbar“, einem Farmer mit Befund oder einem
  kritischen Punkt; gelb bei offenen Punkten oder Containern in Prüfung; sonst grün. Die riskantesten stehen oben.
- **Klick:** auf einen Lieferanten oder Schlachthof → Liste der Container mit seinem Namen als Suche; auf einen Farmer (Zeile
  oder Knopf bei „Farmer mit Befund“) → Fenster „Farmer“.
- **Welcher Tag zählt:** das Schlachtdatum („Schlachtung von“), ohne Schlachtdatum der Tag, an dem der Container angelegt
  wurde.
- **Schnappschuss (GR-106):** Abgeschlossene Container zählen mit dem Stand beim Abschluss – Risikoprofil, Farmer mit ihrer
  Bewertung von damals, Name des Schlachthofs. Bekommt ein Farmer später einen Befund, ändert das die abgeschlossenen
  Container nicht, nur offene. Name und Nummer eines Farmers in der Zeile sind die von heute (der Klick öffnet ihn).
- **Grenzen:** Ein Farmer trägt die Menge seiner ganzen Container (die Papiere nennen keine Menge je Farmer). „Farmer mit
  Befund“ heißt: mindestens ein Thema seiner Bewertung ist kritisch (rote Ampel – Entwaldung, eigene Gegenprüfung,
  Schutzgebiete, Legalität, Landrechte oder Geolokalisierung). Rechte: wie die übrige EUDR-Ansicht („EUDR ansehen“); die
  Ansicht zeigt nur, was diese Nutzer im Modul ohnehin sehen.
- **Partie im Bestand** (Fenster „Container“, Reiter „Daten“, unten „Im Bestand“): sucht die Partienummer des Containers in der
  zuletzt übernommenen Bestandsliste aus WinAB (Bestand → Bestandsliste hochladen) und zeigt jede passende Zeile – eingelagert
  oder erwartet (Status „erfasst“), Artikel, Menge, Kolli, MHD, Ankunft, Marke – mit dem Datum der Liste. Nie Einkaufspreise.
  Sehen darf das nur, wer zusätzlich Zugang zum Bereich „Bestand“ und „Bestand ansehen“ hat (wie im Bestand selbst: das
  Fachrecht allein öffnet keinen Bereich); alle anderen sehen dort nur einen Hinweis. Jeder Treffer nennt die Partie, wie
  sie in der Bestandsliste steht – verglichen wird ohne Groß-/Kleinschreibung, Leerzeichen, Punkte und Striche.
- **Wie sicher die Zuordnung ist:** Verglichen wird die Partienummer genau, nur ohne Rücksicht auf Groß- und Kleinschreibung,
  Leerzeichen, Punkte und Striche (wie beim Vergleich der Partienummern im Modul: „AW-1“ = „aw 1“, aber nicht „AW-10“ und
  nicht „0AW-1“). Die Seite zeigt alle Treffer, auch mehrere Artikel derselben Partie, und rechnet nichts um. Ob WinAB die
  Partienummer des Einkaufs so führt wie am Container eingetragen, ist nicht geprüft – **bitte an einem echten Container
  einmal vergleichen**. „Steht nicht in der Bestandsliste“ heißt: noch nicht erfasst, schon verkauft oder in WinAB anders
  geschrieben. Lagerorte kennt die Bestandsliste nicht.
- **Daten des Bestands (GR-101):** Der Container-Import liest den Bestand nur über die Funktion `bestand_partien()` des Moduls
  Bestand (Eintrag `containerimport` unter `leser` des Dokuments `bestand` in `regeln/datenverantwortung.toml`).
- **Neue Aktionen** `containerimport_auswertung` (GET `von`, `bis`, `archiv`; „EUDR ansehen“) und `containerimport_bestand`
  (GET `sendung`; „EUDR ansehen“, Zugang zum Bereich „Bestand“ und „Bestand ansehen“). *Getestet:* Gruppe `containerimport_auswertung` (beide Speicherarten).
- **Rückweg:** Vorversion einspielen (`sh /opt/wochenangebot/deploy/release-zurueck.sh`). Ansicht und Bereich fehlen dann;
  es gibt nichts zurückzunehmen, weil nichts gespeichert wurde.
