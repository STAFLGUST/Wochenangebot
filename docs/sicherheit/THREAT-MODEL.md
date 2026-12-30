# Bedrohungsmodell

Dieses Dokument beschreibt, wer die STAFL-Plattform angreifen kann, was dabei passieren kann und welches Risiko bleibt.
Die Gegenmaßnahmen stehen als Anforderung `SR-…` in [SECURITY-REQUIREMENTS.md](SECURITY-REQUIREMENTS.md), die Grenzen `G1` bis `G9`
in [SECURITY-ARCHITECTURE.md](SECURITY-ARCHITECTURE.md#grenzen).

> **Dieses Repository ist öffentlich lesbar.** Hier stehen deshalb nur Bedrohungen, Schutz und akzeptierte Restrisiken. Offene,
> nicht behobene Funde, Live-Einstellungen und Adressen gehören nie in diese Datei, in ein Issue oder in einen PR-Text. Sie gehen
> direkt an den Inhaber.

## Umfang

**Betrachtet werden** Kundenseite, Mitarbeiter-Hosts, zentrale Anmeldung, Postausgang, Server, Sicherungen und der Weg vom
Pull Request bis zum Server.

**Nicht betrachtet werden** die Rechner der Mitarbeiter, das Firmennetz, die Warenwirtschaft WinAB, die Websites auf anderen Servern
und die internen Systeme der Anbieter.

**Vorgehen:** Je Grenze fragt das Modell nach den sechs Arten von STRIDE:

- **S:** Identität vortäuschen
- **T:** Daten verändern
- **R:** Handlung abstreiten
- **I:** Daten ausspähen
- **D:** Dienst lahmlegen
- **E:** Rechte ausweiten

## Was wir schützen

| Nr. | Schutzgut | Schaden bei Verlust |
| --- | --- | --- |
| W1 | Zugänge: Passwort-Hashes, Sitzungen, Schlüssel, Geheimnisse der Anmeldung | Angreifer handelt als Mitarbeiter oder Administrator |
| W2 | Personaldaten: Abwesenheiten, Arbeitszeiten | Verletzung der Privatsphäre, Meldepflicht |
| W3 | Kundendaten und Kundenpreise | Meldepflicht, Vertrauensverlust, Wettbewerbsnachteil |
| W4 | Einkaufspreise, Kalkulationen, Umsätze, Bestand | Wettbewerbsnachteil |
| W5 | Richtige Angebote und Bestellwünsche | Falsche Preise, falsche Lieferungen |
| W6 | Nachweise: QM-Dokumente, EUDR-Unterlagen, Protokoll | Probleme bei Audit, Behörde oder Betriebsprüfung |
| W7 | Verfügbarkeit von Bestellung, Versand und Anmeldung | Umsatzausfall, Stillstand im Tagesgeschäft |
| W8 | Ruf der Firmenadresse beim E-Mail-Versand | Betrug im Namen der Firma, Mails landen im Spam |
| W9 | Auslieferungsweg: GitHub, Release, root auf dem Server | Angreifer kontrolliert die ganze Plattform |

Die Schutzklasse jedes einzelnen Dokuments steht in [`regeln/datenverantwortung.toml`](../../regeln/datenverantwortung.toml).

## Wer angreift

| Nr. | Angreifer | Mittel |
| --- | --- | --- |
| A1 | Automatischer Scanner | Sucht bekannte Lücken und offene Dateien, probiert Passwörter. Das ist der Alltag. |
| A2 | Gezielter Angreifer von außen | Phishing, gestohlene Passwörter, Lücken in Anwendung oder Anbieterkonto |
| A3 | Kunde mit Zugang | Eigener oder gestohlener Kundenzugang, veränderte Anfragen |
| A4 | Mitarbeiter mit Zugang | Neugier, Versehen, übernommenes Konto |
| A5 | Wer ein Anbieterkonto übernimmt | GitHub, Hostinger, bunny.net, Hetzner, Domain, Postfach |
| A6 | Lieferkette | Manipuliertes Container-Image, Bibliothek oder GitHub-Action |
| A7 | Fremde Inhalte | Präparierte Lieferantendatei, Importtabelle oder Antwort eines fremden Dienstes |
| A8 | Fremde Anweisungen an KI-Agenten | Text in Webseite, Datei, Mail oder Issue, der einen Agenten umlenken soll |

## Bedrohungen

„Rest“ ist das Risiko nach den Gegenmaßnahmen: gering, mittel oder hoch. Die Stufen sind Einschätzungen, keine Messungen.

### Zugang und Rechte

| Nr. | Bedrohung | Art | Wer → was | Gegenmaßnahmen | Rest |
| --- | --- | --- | --- | --- | --- |
| T01 | Jemand errät oder kauft das Passwort eines Mitarbeiters. | S | A1, A2 → W1 | SR-101 bis SR-104. Die Abwehrzentrale meldet neue Anmeldeländer und Anmeldungen nach vielen Fehlversuchen. | gering mit zweitem Faktor, sonst mittel |
| T02 | Jemand übernimmt einen Kundenzugang. | S | A2 → W3, W5 | SR-103, SR-104, SR-106. Der Zugang zeigt nur Daten dieses einen Kunden. | mittel |
| T03 | Ein Kunde liest Angebote oder Preise eines anderen. | I, E | A3 → W3 | SR-202 bis SR-204 | gering |
| T04 | Ein Mitarbeiter ruft Daten ohne Recht ab. | I, E | A4 → W2, W4 | SR-201, SR-205. Ein Konto, das viele gesperrte Funktionen probiert, wird gemeldet. | gering |
| T05 | Ein Angreifer nutzt eine laufende Administratorsitzung. | S, E | A2, A4 → alles | SR-105 bis SR-107. Das Passwort eines Administrators setzt nur die Serverkonsole. | mittel |
| T06 | Eine fremde Seite löst Aktionen im Browser eines Mitarbeiters aus. | S, T | A2 → W5 | SR-105, SR-301, SR-302 | gering |

### Anwendung und Daten

| Nr. | Bedrohung | Art | Wer → was | Gegenmaßnahmen | Rest |
| --- | --- | --- | --- | --- | --- |
| T07 | Ein Kunde schickt gefälschte Preise oder Mengen mit. | T | A3 → W5 | SR-303 | gering |
| T08 | Ein eingeschleustes Skript läuft im Browser eines Mitarbeiters. | T, E | A3, A7 → W1, W3 | SR-304, SR-305 | gering |
| T09 | Ein Angreifer führt Code auf der **Kundenseite** aus. | E | A1, A2 → W3, W7 | SR-503, SR-602, SR-603. Was er dann noch kann, steht in [ADR-007, „Wirkung“](../plattform/adr-007-kundencontainer.md#wirkung). | gering |
| T10 | Ein Angreifer führt Code auf der **Mitarbeiterseite** aus. | E | A2, A4 → W1 bis W6 | SR-101 (Anmeldung davor), SR-401, SR-602. Dieser Container hat alle internen Daten und einen Ausgang ins Internet. | mittel |
| T11 | Eine hochgeladene Datei enthält Schadcode. | T, E | A4, A7 → W6 | SR-401 bis SR-403, SR-406. Neue Schadsoftware erkennt der Scanner nicht immer, Dateien mit Kennwort kann er nicht lesen. Office-Dateien mit Makros sind erlaubt. | mittel |
| T12 | Ein fremder Dienst liefert falsche, halbe oder endlose Antworten. | T, D | A7 → W6, W7 | SR-404 | gering |
| T13 | Jemand verschickt über die Plattform E-Mails im Namen der Firma. | S | A2, A3 → W8 | SR-405. Mengengrenzen je Kunde und Tag. | gering |
| T14 | Jemand löscht oder verändert Spuren. | R | A2, A4 → W6 | SR-505, SR-703. Die externe Kopie enthält auch die Vergleichswerte. | gering |

### Betrieb und Auslieferung

| Nr. | Bedrohung | Art | Wer → was | Gegenmaßnahmen | Rest |
| --- | --- | --- | --- | --- | --- |
| T15 | Eine Flut von Anfragen legt Seiten oder Anmeldung lahm. | D | A1, A2 → W7 | SR-601 (bunny.net fängt Lastspitzen ab), SR-702. Grenzen für Rechenzeit und Speicher auf der Kundenseite. | mittel |
| T16 | Ein Angreifer umgeht bunny.net und spricht den Server direkt an. | S, D | A1, A2 → W7 | SR-601: Netzsperre und Schlüssel prüfen unabhängig voneinander. | gering |
| T17 | Schädlicher Code gelangt über GitHub auf den Server. | T | A5, A6 → W9 | SR-604. Das GitHub-Konto braucht einen zweiten Faktor. Der Hauptzweig ist geschützt. | mittel |
| T18 | Ein Herausgeber verteilt ein manipuliertes Image. | T | A6 → W9 | SR-605 bis SR-607 | mittel |
| T19 | Ein Anbieterkonto wird übernommen: DNS, bunny.net, Hostinger. | S, T, I | A5 → W9 | Zweiter Faktor und eigene Passwörter je Anbieter, siehe [Checkliste](SECURITY-CHECKLIST.md). Technisch verhindern lässt es sich hier nicht. | mittel |
| T20 | Ein Angreifer verschlüsselt den Server und löscht die Sicherungen. | T, D | A2, A5 → W7, W9 | SR-507. Snapshots bei Hetzner: Der Server kann sie nicht löschen, sie müssen dort eingeschaltet sein. | mittel |
| T21 | Ein Geheimnis steht im Repository, im Chat oder auf einem Bildschirmfoto. | I | A2, A4 → W1 | SR-502. Ein sichtbar gewordenes Geheimnis muss sofort erneuert werden. | mittel |
| T22 | Ein KI-Agent folgt einer untergeschobenen Anweisung. | T | A8 → W9 | SR-604: Kein Agent darf mergen oder freigeben. Fremde Texte sind Daten, keine Anweisungen. | mittel |
| T23 | Der Inhaber sperrt sich selbst aus. | D | Versehen → W7 | Notfallwerkzeuge in der Serverkonsole ([Notfälle](../entwickler/08-betrieb.md#notfälle)) | gering |

## Akzeptierte Restrisiken

Diese Risiken bestehen heute. Mit dem Merge dieser Datei nimmt der Inhaber sie an. „Neu bewerten“ nennt den Anlass, die
Entscheidung wieder aufzugreifen.

| Nr. | Restrisiko | Warum es bleibt | Neu bewerten |
| --- | --- | --- | --- |
| R1 | bunny.net entschlüsselt den gesamten Verkehr, auch die Anmeldung. | Schutz und Tempo für alle Adressen gehen nur so ([bunny-cdn.md](../bunny-cdn.md)). | Vorfall oder neuer Vertrag bei bunny.net |
| R2 | Kundenseite und Mitarbeiterseite teilen sich Server und Kernel. | Die Container sind gehärtet. Gegen eine Lücke im Kernel hilft nur ein eigener Server ([ADR-007](../plattform/adr-007-kundencontainer.md)). | Lücke im Kernel mit Ausbruch aus Containern |
| R3 | Neue Digests derselben Images gehen ohne Freigabe live. | Sicherheitsupdates kommen so binnen eines Tages an ([Betrieb](../entwickler/08-betrieb.md#images-aktualisieren)). | Vorfall bei einem Herausgeber |
| R4 | Wer root auf dem Server ist, kann alles, auch Meldungen abschalten und die externe Kopie löschen. | Das gilt für jeden Server. Dagegen stehen der von außen gesperrte SSH-Zugang und die Snapshots bei Hetzner. | Weitere Person mit Serverzugang |
| R5 | Eine übernommene Kundenseite kann Bestellwünsche im Namen von Kunden anlegen. | Die Kundenseite muss Bestellwünsche annehmen. Sie gehen nur an das Team und die hinterlegte Adresse des Kunden. | Automatische Verarbeitung ohne Blick eines Mitarbeiters |
| R6 | Eine Person merged und gibt frei. Ein Vier-Augen-Prinzip fehlt. | Es gibt nur einen Verantwortlichen. Die CI prüft jeden Stand vollständig. | Zweite verantwortliche Person |
| R7 | Stile dürfen inline sein (`style-src 'unsafe-inline'`). | Skripte sind davon nicht betroffen. Der Umbau aller Oberflächen ist aufwendig. | Größerer Umbau der Oberflächen |
| R8 | Mitarbeiter ohne Administratorrolle dürfen ohne zweiten Faktor arbeiten, solange er für sie nicht verlangt wird. | Entscheidung des Inhabers. Die Pflicht lässt sich je Konto und für alle einschalten. | Phishing-Vorfall oder neues Modul mit Daten der Klasse „vertraulich“ |

## Wann das Modell neu geprüft wird

- Es kommt eine neue Adresse, ein neues Modul oder eine neue Nutzergruppe dazu, zum Beispiel das QS-Portal.
- Die Plattform spricht mit einem neuen fremden Dienst oder nimmt eine neue Art von Datei an.
- Eine Aktion wird öffentlich, also ohne Anmeldung erreichbar.
- Es gab einen Sicherheitsvorfall oder einen Fund ab Stufe „mittel“.
- Sonst einmal im Jahr.

**Fragen für eine neue Funktion:** Wer darf sie aufrufen? Welche Schutzgüter berührt sie? Was passiert mit falschen, riesigen oder
doppelten Eingaben? Was sieht jemand ohne Recht? Was geschieht, wenn ein fremder Dienst ausfällt?
