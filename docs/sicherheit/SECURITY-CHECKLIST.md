# Sicherheits-Checkliste

Praktische Prüfungen vor dem Merge, vor dem Start und im laufenden Betrieb. Die Anforderungen dahinter stehen in
[SECURITY-REQUIREMENTS.md](SECURITY-REQUIREMENTS.md).

## So wird sie benutzt

- **Vorlage, kein Protokoll:** Haken und Ergebnisse gehören nicht in dieses öffentliche Repository. Abschnitt 1 kommt in den Pull
  Request, alles andere in die eigenen Unterlagen.
- **Serverbefehle** laufen in der Hostinger-Browserkonsole als root im Ordner `/opt/wochenangebot`. Die Befehle in Abschnitt 3
  ändern keine Einstellungen und keine Geschäftsdaten.
- **Weicht ein Ergebnis ab,** wird nicht gestartet, bis die Ursache klar ist. Änderungen am Server brauchen die Freigabe des
  Inhabers.

## 1. Jeder Pull Request

Ergänzt die Definition of Done in [`AGENTS.md`](../../AGENTS.md#definition-of-done-jeder-pull-request).

- [ ] Jede neue Aktion prüft in ihrer ersten Zeile Anmeldung und Recht, schreibende zusätzlich CSRF
      ([Checkliste 4.7](../entwickler/04-anmeldung-rechte.md#47-checkliste-neue-aktion-schreiben)).
- [ ] Tests decken ab: ohne Anmeldung (401), ohne Recht (403), ohne CSRF-Token (403), falscher Host.
- [ ] Die Antwort enthält nur Felder, die das Recht erlaubt. Einkaufspreise, Mengen, Chargen und MHD sind geprüft.
- [ ] Texte aus Eingaben, Importen und fremden Diensten sind vor der Ausgabe maskiert.
- [ ] Neue Uploads, Importe und Abrufe haben Grenzen für Größe, Anzahl und Zeit.
- [ ] Hochgeladene Dateien speichert nur `ablage_teil()`, dort läuft die Virenprüfung (GR-113).
- [ ] Neue Dokumente haben Eigentümer, Bereich und Schutzklasse in `regeln/datenverantwortung.toml`.
- [ ] Kein Geheimnis, keine echte Adresse, keine echten Daten im Diff, in Testdaten und auf Bildschirmfotos.
- [ ] Der PR-Text beschreibt keine Lücke, die auf dem Server noch offen ist.
- [ ] Betrifft die Änderung eine Grenze, eine Anforderung oder eine Bedrohung, sind die Dateien in `docs/sicherheit/` angepasst.

## 2. Neue Adresse oder neues Modul

- [ ] Das [Bedrohungsmodell](THREAT-MODEL.md#wann-das-modell-neu-geprüft-wird) ist für das Modul durchgegangen.
- [ ] Die Adresse zeigt den 503-Platzhalter, bis das Modul freigegeben ist.
- [ ] Der Host hat einen eigenen Client in Keycloak und eigene Werte `OIDC_SECRET_…` und `OIDC_CRYPTO_…` in `.env`.
- [ ] Der Modulzugang ist nur an Rollen vergeben, die ihn brauchen. Sensible Rechte haben keine Standardrolle.
- [ ] Die Adresse steht in der passenden Zone bei bunny.net, mit Zertifikat und erzwungenem HTTPS.
- [ ] Neue Empfänger personenbezogener Daten stehen im Verzeichnis der Verarbeitungstätigkeiten.

## 3. Vor dem Start

Einmal vollständig, bevor die Plattform für alle Mitarbeiter und Kunden freigegeben wird.

### 3.1 Konten bei den Anbietern

| Prüfen | Wo | Erwartet |
| --- | --- | --- |
| Zweiter Faktor | GitHub, Hostinger, bunny.net, Hetzner, Domain, Postfach | überall an, Wiederherstellungscodes sicher verwahrt |
| Passwörter | alle Anbieter | je Anbieter ein eigenes |
| Zugänge Dritter | Mitglieder, Schlüssel und Apps je Anbieter | nur, was noch gebraucht wird |
| Alte API-Schlüssel | bunny.net, Hostinger | zurückgesetzt oder gelöscht |

### 3.2 GitHub

| Prüfen | Wo | Erwartet |
| --- | --- | --- |
| Schutz von `main` | Settings → Rules | nur per Pull Request, kein Löschen, kein Force-Push |
| Pflicht-Prüfungen | ebenda | „Statische Prüfungen“, „Sicherheitsprüfungen“, „Anwendungs-Image prüfen“, „Sicherung und Release-Prozess“, „Ende-zu-Ende-Tests“, „Safari und Firefox“, „Anmeldung über Keycloak (nur CI)“ |
| Freigabe | Settings → Environments → `produktion` | Prüfer ist nur der Inhaber, nur Branch `main`, Umgehung durch Administratoren aus |
| Schlüssel der Updates | Settings → Environments → `updates` | nur Branch `main` |
| Secret-Scanning | Settings → Advanced Security | an, mit Schutz beim Push |

### 3.3 Server

| Prüfen | Befehl | Erwartet |
| --- | --- | --- |
| Grundhärtung | `sh deploy/server-pruefen.sh` | „0 Warnungen“ |
| Netzsperre | `sh deploy/cdn-netzsperre.sh status` | „Netzsperre: an“, Timer „active“ |
| Datentrennung | `sh deploy/daten-trennen.sh status` | erreichte Stufe gleich „Ziel dieses Stands“ |
| Schlüssel des Postfachs | `sh deploy/postfach-schluessel.sh status` | „in daten-geheim“ |
| Notzugang | `sh deploy/notzugang.sh status` | „geschlossen (Normalbetrieb)“ |
| Nächtliche Updates | `sh deploy/server-updates.sh status` | „eingerichtet“, kein Neustart nötig |
| Meldungen ins Sicherheitszentrum | `sh deploy/server-ereignisse.sh status` | „eingerichtet“, letzte Meldung unter 10 Minuten alt |
| Container | `docker compose ps` | alle „Up“, `postausgang`, `virenscanner` und `virensignaturen` „healthy“ |

### 3.4 Von außen

Von einem Rechner **außerhalb** des Servers, `<adresse>` nacheinander für jede Adresse:

| Prüfen | Befehl | Erwartet |
| --- | --- | --- |
| Weg über bunny.net | `curl -sI https://<adresse>/` | `server: BunnyCDN-…` und `stafl-cdn: erkannt` |
| Direkter Zugriff | `curl -sk -m 10 --resolve <adresse>:443:<Server-IP> https://<adresse>/` | keine Verbindung |
| Schnittstelle ohne Anmeldung | `curl -s -o /dev/null -w '%{http_code}' 'https://dashboard-stafl.de/api/?action=status'` | `401` |
| Verwaltung von Keycloak | `curl -s -o /dev/null -w '%{http_code}' https://login.dashboard-stafl.de/admin/` | `404`. Der Aufruf zählt als ein Treffer der Falle, deshalb nur einmal. |
| Datenordner | `curl -s -o /dev/null -w '%{http_code}' https://angebot-stafl.de/data/` | `404` |

Bei bunny.net dazu: Firewall-Regeln stehen in allen Zonen auf „Block“, die Ratenbegrenzungen auf „Rate Limit“
([bunny-cdn.md, 5](../bunny-cdn.md#5-bunny-shield-schutzschicht-bei-bunny)).

### 3.5 Anmeldung und Rechte

- [ ] Alle Administratoren haben einen zweiten Faktor. Über die Pflicht für alle anderen ist entschieden.
- [ ] Es gibt mindestens zwei Administratoren. Einer kann den Notfall beenden, wenn der andere ausfällt.
- [ ] Jede Rolle ist einmal mit einem Testkonto durchgesehen: Was sieht sie, was nicht?
- [ ] Ungenutzte und alte Zugänge sind gesperrt (Sicherheit → Konten).
- [ ] Ein Kundenkonto sieht nur seine Angebote und erreicht keine Mitarbeiter-Adresse.
- [ ] Ländersperre und IP-Freigabe entsprechen der Arbeitsweise. „IP-Freigabe an“ heißt: Zugang **nur** von den eingetragenen
      Adressen.

### 3.6 Sicherung

| Prüfen | Befehl | Erwartet |
| --- | --- | --- |
| Sicherung jetzt | `sh deploy/sichern.sh --jetzt` | endet ohne Fehler |
| Externe Kopie | `sh deploy/sicherung-extern.sh status` | Stand höchstens einen Tag alt |
| Rücksicherungsprobe | `sh deploy/sicherung-extern.sh pruefen` | „byteweise gleich mit dem lokalen Original“ |

- [ ] Automatische Snapshots sind bei Hetzner eingeschaltet, und mindestens einer ist da.
- [ ] Das Passwort der externen Kopie liegt außerhalb des Servers, und eine zweite Person kommt im Notfall daran.
- [ ] Eine vollständige Wiederherstellung auf einem **zweiten** Server ist einmal geübt
      ([Anleitung](../datenbank.md#sicherung-und-wiederherstellung)).

### 3.7 Überwachung und Notfall

- [ ] Verwaltung → E-Mail: „Sicherheitsereignisse“ ist eingeschaltet, die Empfänger stimmen.
- [ ] Sicherheit → Lagebild: Die Konfigurationsprüfung zeigt nichts Kritisches, jeder Hinweis ist angesehen.
- [ ] Sicherheit → Abwehr: Alle Quellen sind grün.
- [ ] Sicherheit → Dateiprüfung: „Jetzt prüfen“ endet ohne Befund.
- [ ] Sicherheit → System: „Virenprüfung testen“ zeigt drei grüne Zeilen.
- [ ] Sicherheit → Firewall: Die Büroadresse steht bei „Nie sperren“.
- [ ] Leitfaden: Ansprechpartner mit Telefonnummer sind eingetragen.
- [ ] Ein Probealarm ist ausgelöst, und eine zweite Person hat ihn bestätigt.

### 3.8 Recht und Datenschutz

- [ ] Verträge zur Auftragsverarbeitung bestehen mit Hostinger, bunny.net und Hetzner.
- [ ] Die Datenschutzerklärung nennt alle Empfänger, auch bunny.net.
- [ ] Die Hinweise für Mitarbeiter nennen Protokoll, Anmeldeland und verweigerte Funktionen.
- [ ] Die Löschfristen im Verzeichnis der Verarbeitungstätigkeiten passen zu SR-505 und zur externen Kopie.

## 4. Jedes Release

**Vor der Freigabe**

- [ ] Die CI ist grün, und der Release-Lauf zeigt den erwarteten Stand.
- [ ] Nötige Serverschritte und der Rückweg stehen im Pull Request.
- [ ] Ändern sich Container oder Anmeldung, liegt das Release außerhalb der Arbeitszeit.

**Danach**

- [ ] Der Status meldet Erfolg (Sicherheit → System → Bereitstellung).
- [ ] Einmal am Dashboard anmelden und etwas speichern.
- [ ] Die Kundenseite zeigt das Angebot, eine Kundenanmeldung klappt.
- [ ] Klappt etwas nicht: `sh deploy/release-zurueck.sh`. Dieser Befehl **ändert** den aktiven Stand, die Daten bleiben.

## 5. Regelmäßig

| Wann | Was |
| --- | --- |
| Jede Woche | Wochenbericht lesen: Vorfälle, Fehlanmeldungen, Sicherung, Dateiprüfung |
| Jeden Monat | Protokoll prüfen: `sh deploy/protokoll-pruefen.sh`, erwartet: keine Abweichung. Ungenutzte Zugänge sperren. |
| Jedes Vierteljahr | Abschnitte 3.2 bis 3.4 und 3.6 wiederholen. Probealarm auslösen. Rechte je Rolle durchsehen. |
| Jedes Jahr | [Bedrohungsmodell](THREAT-MODEL.md) und Restrisiken neu bewerten. Wiederherstellung üben. Schlüssel mit Ablaufdatum erneuern. |
| Wenn jemand geht | Konto am selben Tag sperren, Sitzungen beenden, gemeinsam genutzte Passwörter ändern |

## 6. Verdacht auf einen Angriff

1. **Notfall auslösen:** Sicherheit → Notfall. Lieber einmal zu früh.
2. **Anrufen, nicht mailen:** Geschäftsführung und IT-Dienstleister. Das Postfach könnte betroffen sein.
3. **Nichts löschen.** Zeitpunkte, Konten und Adressen notieren.
4. **Weiter nach dem Leitfaden** im Modul Sicherheit. Er enthält auch die Meldepflicht binnen 72 Stunden.
5. **Kein Zugang mehr zum Modul?** Serverkonsole: [Notfälle](../entwickler/08-betrieb.md#notfälle).

Ist ein Geheimnis sichtbar geworden, muss es sofort erneuert werden, auch wenn noch kein Missbrauch zu sehen ist.
