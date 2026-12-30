# Sicherheitsarchitektur

Dieses Dokument zeigt die Bausteine der Sicherheit, die Grenzen zwischen ihnen und wie die Schutzschichten zusammenwirken.
Einzelheiten stehen in den verlinkten Kapiteln. Bei Widerspruch gelten Code, [`regeln/`](../../regeln/) und die Kapitel in
[`docs/entwickler/`](../entwickler/README.md).

## Überblick

```mermaid
flowchart TB
  K[Kunden] --> B
  M[Mitarbeiter] --> B
  B[bunny.net<br/>CDN, Firewall, DDoS-Abwehr]
  B -->|nur HTTPS, mit Schlüssel| N
  subgraph Server
    N[Netzsperre<br/>nur Adressen von bunny.net] --> C[Caddy<br/>TLS, Kopfzeilen, Verteilung nach Host]
    subgraph kunde [Netz kunde, ohne Internet]
      A[app<br/>Kundenseite]
    end
    subgraph intern [Netz intern]
      AM[app-mitarbeiter<br/>alle Mitarbeiter-Hosts]
      KC[Keycloak<br/>zentrale Anmeldung]
    end
    subgraph anmeldung [Netz anmeldung, ohne Internet]
      DB[(Datenbank von Keycloak)]
    end
    subgraph postnetz [Netz postausgang]
      P[postausgang<br/>E-Mail-Versand]
    end
    subgraph viren [Netz viren, ohne Internet]
      VS[virenscanner<br/>prüft hochgeladene Dateien]
    end
    C --> A
    C --> AM
    C --> KC
    AM --> KC
    AM --> VS
    KC --> DB
    A --> D1[(daten/)]
    AM --> D1
    AM --> D2[(daten-intern/)]
    P --> D1
    P --> D2
    S[Sicherung] --> D1
    S --> D2
  end
  AM --> F[Fremde Dienste<br/>TRACES, VISEC, Whisp, Hafenliste]
  P --> SMTP[Postfach]
  S -->|verschlüsselt| H[Hetzner Storage Box]
  G[GitHub<br/>freigegebener Release] -->|Server holt ab| Server
```

## Bausteine

| Baustein | Aufgabe für die Sicherheit | Mehr |
| --- | --- | --- |
| bunny.net | Nimmt alle Anfragen an, filtert Angriffsmuster und fängt Lastspitzen ab | [bunny-cdn.md](../bunny-cdn.md) |
| Hostinger-Firewall und Netzsperre | Lassen nur Verbindungen von bunny.net auf Port 443 durch | [bunny-cdn.md, 7](../bunny-cdn.md#7-hostinger-firewall-und-netzsperre-am-server) |
| Caddy | Prüft den Schlüssel von bunny.net, setzt Sicherheits-Kopfzeilen, stellt Fallen, verteilt nach Host | [`Caddyfile`](../../Caddyfile) |
| `app` | Kundenseite. Kennt keine internen Daten und keine Geheimnisse der Anmeldung | [ADR-007](../plattform/adr-007-kundencontainer.md) |
| `app-mitarbeiter` | Alle Mitarbeiter-Hosts. Apache lässt nur angemeldete Personen zur Anwendung | [Kapitel 4](../entwickler/04-anmeldung-rechte.md) |
| Keycloak | Prüft Passwort und zweiten Faktor. Vergibt **keine** Rechte in der Plattform | [ADR-003](../plattform/adr-003-domains-anmeldung.md) |
| API-Einstieg | Prüft jede Anfrage in fester Reihenfolge, bevor eine Aktion läuft | [Kapitel 3.1](../entwickler/03-server.md#31-ablauf-einer-anfrage) |
| `postausgang` | Verschickt E-Mails und bestimmt die Empfänger selbst | [ADR-007](../plattform/adr-007-kundencontainer.md) |
| `virenscanner`, `virensignaturen` | Prüfen jede hochgeladene Datei vor dem Speichern bzw. holen die Signaturen dafür | [modul-sicherheit.md, 13](../plattform/modul-sicherheit.md#13-virenprüfung-dezember-2026) |
| Modul Sicherheit | Lagebild, Abwehrzentrale, Firewall, Notfallmodus, Einstellungen | [modul-sicherheit.md](../plattform/modul-sicherheit.md) |
| CI und Release | Prüfen jeden Stand und lassen nur freigegebene Commits auf den Server | [release-freigabe.md](../release-freigabe.md) |

## Grenzen

An jeder Grenze wechselt das Vertrauen. Was von der weniger vertrauten Seite kommt, prüft die andere Seite selbst.

| Nr. | Grenze | Kontrolle | Regel |
| --- | --- | --- | --- |
| G1 | Internet → bunny.net | Firewall und DDoS-Abwehr von bunny.net | Alles von außen ist unvertraut. |
| G2 | bunny.net → Server | Netzsperre nach Adresse, dazu ein geheimer Schlüssel je Anfrage | Die Besucheradresse gilt nur mit gültigem Schlüssel. |
| G3 | Caddy → Container | Feste Zuordnung Host → Container. Datenordner und Verwaltung von Keycloak sind nicht erreichbar. | Ein unbekannter Host führt nirgendwohin. |
| G4 | Browser → Aktion | Vorprüfungen im API-Einstieg, dann Anmeldung, CSRF und Recht in der Aktion selbst | Der Browser zeigt nur an. Der Server entscheidet. |
| G5 | Kundenseite ↔ Mitarbeiterseite | Eigene Container, Netze, Datenordner und Geheimnisse | Was die Kundenseite schreibt, ist für die Mitarbeiterseite unvertraut. |
| G6 | Anwendung → Keycloak | Eigener Client je Host. Das Dienstkonto ändert nur Konten ohne Administratorrolle. | Ein erbeutetes Geheimnis macht niemanden zum Administrator. |
| G7 | Anwendung → fremde Dienste | Gesamtfrist, Mengengrenze, Prüfung der Antwort | Eine Antwort von außen ist eine Eingabe. |
| G8 | GitHub → Server | Der Server holt selbst ab, mit einem Token, das nur lesen darf | GitHub hat keinen Zugang zum Server. |
| G9 | Server → externe Sicherung | Verschlüsselung vor der Übertragung, eigenes Unterkonto | Der Anbieter sieht keine Inhalte. |

## Weg einer Anfrage

**Besucher der Kundenseite:** bunny.net → Netzsperre → Caddy → `app` → Vorprüfungen → Aktion. Die Aktion prüft bei Bedarf die
Kundenanmeldung und liefert nur freigeschaltete Angebote.

**Mitarbeiter:**

1. bunny.net, Netzsperre und Caddy prüfen wie oben.
2. Vor der Anmeldeseite fragt Caddy die Anwendung: Ist die Adresse gesperrt, das Land ausgeschlossen, die IP freigegeben?
3. Keycloak prüft Passwort und zweiten Faktor.
4. Apache (`mod_auth_openidc`) prüft die Antwort von Keycloak und legt eine Sitzung nur für diesen Host an.
5. Der API-Einstieg prüft Herkunft, Host, Firewall, Land, IP-Freigabe, Wartung und Modulzugang.
6. Die Aktion prüft Anmeldung, CSRF-Token und Recht. Bei sensiblen Aktionen verlangt sie eine frische Bestätigung.
7. Der Server liefert nur Felder aus, die das Recht erlaubt.

Die vollständige Reihenfolge steht in [Kapitel 3.1](../entwickler/03-server.md#31-ablauf-einer-anfrage).

## Wenn eine Schicht versagt

Keine Kontrolle steht allein. Die Tabelle zeigt, was danach noch hält.

| Versagt | Hält noch |
| --- | --- |
| bunny.net wird umgangen | Netzsperre und Schlüsselprüfung in Caddy, unabhängig voneinander |
| Firewall-Muster erkennen einen Angriff nicht | Prüfung der Eingaben, Rechteprüfung, Härtung der Container |
| Passwort eines Mitarbeiters ist bekannt | Zweiter Faktor, Ländersperre, Bestätigung bei sensiblen Aktionen, Meldung ungewöhnlicher Anmeldungen |
| Eine Oberfläche zeigt einen Knopf zu viel | Rechteprüfung in der Aktion |
| Ein Skript wird in eine Seite eingeschleust | Browser führt es wegen der CSP nicht aus. Cookies sind für Skripte unsichtbar. |
| Kundenseite ist übernommen | Keine internen Daten, keine Geheimnisse, kein Internet. Der Postausgang prüft jeden Auftrag. |
| Dienstkonto von Keycloak ist erbeutet | Administratorkonten bleiben unerreichbar. |
| Ein Release ist fehlerhaft | Gesundheitsprüfung und automatischer Rückfall, davor eine Sicherung |
| Server ist verloren | Verschlüsselte Kopie bei Hetzner mit eigenen Snapshots |

## Verhalten bei einer Störung

Manche Kontrollen sperren bei einer Störung alles, andere lassen bewusst durch. Wer eine davon ändert, muss diese Wahl kennen.

| Störung | Verhalten | Grund |
| --- | --- | --- |
| Keycloak antwortet nicht | **sperrt:** keine neue Anmeldung, nie die Anwendung ohne Anmeldung | Zugang geht vor Verfügbarkeit. Ausweg ist der Notzugang über den Server. |
| Anwendung antwortet Caddy vor der Anmeldeseite nicht | **sperrt:** 503 | Ohne Prüfung keine Anmeldeseite |
| Kennzeichen der Datentrennung fehlt oder passt nicht | **sperrt:** Die Mitarbeiterseite bricht ab | Nie still aus dem falschen Ordner lesen |
| Sicherung scheitert vor Release oder Updates | **sperrt:** kein Release, keine Updates | Ohne Sicherung kein Rückweg |
| Schlüssel von bunny.net fehlt in `.env` | **lässt durch:** Caddy prüft nicht mehr | Ein Tippfehler soll nicht alle Seiten abschalten. Die Netzsperre wirkt weiter. |
| Länderdatenbank fehlt | **lässt durch:** keine Ländersperre | Sonst wären alle ausgesperrt |
| Virenscanner antwortet nicht | **sperrt:** kein Hochladen, bis er antwortet oder ein Administrator die Pflicht abschaltet | Eine ungeprüfte Datei darf nicht unbemerkt in die Ablage |
| Datenleck-Prüfung oder Bedrohungsliste nicht erreichbar | **lässt durch:** Prüfung entfällt bzw. alter Stand gilt | Ein fremder Dienst darf die Anmeldung nicht anhalten |

## Daten und Geheimnisse

**Daten** liegen nach ihrem Bereich getrennt. Bereich, Eigentümer und Schutzklasse jedes Dokuments stehen in
[`regeln/datenverantwortung.toml`](../../regeln/datenverantwortung.toml).

| Ort | Inhalt | Wer liest |
| --- | --- | --- |
| `daten/` | Was die Kundenseite braucht, dazu Kopien veröffentlichter Angebote und Einstellungen. Maßgeblich ist der Stand in `daten-intern/`. | alle Anwendungs-Container |
| `daten-intern/` | Personal, Kundenstamm, Bestand, Rechte, Protokoll, hochgeladene Dokumente | `app-mitarbeiter`, `postausgang` |
| `daten-geheim/` | Schlüssel für das Postfach-Passwort | `app-mitarbeiter`, `postausgang` |
| `.env` | Geheimnisse der Anmeldung, Token, Schlüssel von bunny.net | root, Docker beim Start |
| `sicherungen/` | Geprüfte Sicherungen | root |

**Geheimnisse:**

- Passwörter speichert die Anwendung nur als Hash. Das Postfach-Passwort ist verschlüsselt und an Server und Benutzer gebunden.
- Jeder Host hat ein eigenes Geheimnis für die Anmeldung.
- Der Schlüssel des Postfachs und der Tresor von Keycloak sind nicht in den Sicherungen. Nach einer Wiederherstellung müssen sie neu
  gesetzt werden.

Alle Orte mit Einzelheiten: [08-betrieb.md, 8.4](../entwickler/08-betrieb.md#84-server-aufbau).

## Erkennen und reagieren

1. **Sammeln:** Die Anwendung hält jede abgewiesene Anfrage fest. Keycloak liefert Fehlversuche, der Server seine Ereignisse.
2. **Bewerten:** Die Abwehrzentrale sperrt Adressen befristet und hebt bei Angriffen aus vielen Netzen die Abwehrstufe.
3. **Melden:** Neue Vorfälle stehen im Protokoll und gehen als E-Mail an die eingetragenen Empfänger.
4. **Reagieren:** Der Notfallmodus sperrt Kunden und Mitarbeiter ohne Administratorrolle aus. Der Leitfaden führt durch die Schritte.
5. **Zurück:** Beenden kann den Notfall nur ein Administrator, notfalls in der Serverkonsole.

Mehr dazu: [modul-sicherheit.md](../plattform/modul-sicherheit.md) und [Notfälle](../entwickler/08-betrieb.md#notfälle).

## Grundsätze für Änderungen

- Eine neue Kontrolle ergänzt die vorhandenen. Sie ersetzt keine, solange der Nachweis fehlt.
- Neue Dokumente sind intern, außer die Kundenseite braucht sie nachweislich.
- Neue Hosts brauchen `import cdn` im `Caddyfile`, einen eigenen Client in Keycloak und zuerst den Platzhalter.
- Ein neuer fremder Dienst nutzt die Helfer in `app/api/lib/abruf.php`.
- Wer eine Grenze oder das Verhalten bei einer Störung ändert, ändert dieses Dokument im selben Pull Request.
