# Sicherheitsanforderungen

Dieses Dokument legt fest, was die STAFL-Plattform bei der Sicherheit erfüllen muss. Jede Anforderung nennt ihren Nachweis.

| Dokument | Frage |
| --- | --- |
| **SECURITY-REQUIREMENTS.md** (dieses) | Was muss die Plattform erfüllen? |
| [THREAT-MODEL.md](THREAT-MODEL.md) | Wer greift an, was kann passieren, was bleibt als Risiko? |
| [SECURITY-ARCHITECTURE.md](SECURITY-ARCHITECTURE.md) | Welche Grenzen und Schutzschichten gibt es, wie greifen sie ineinander? |
| [SECURITY-CHECKLIST.md](SECURITY-CHECKLIST.md) | Was prüfe ich vor dem Merge, vor dem Start und regelmäßig? |

## Geltung

- Die Anforderungen gelten für die Kundenseite, alle Mitarbeiter-Hosts, die zentrale Anmeldung, den Postausgang, die
  Serverskripte und den Weg vom Pull Request bis zum Server.
- [`AGENTS.md`](../../AGENTS.md) und [`regeln/`](../../regeln/) gehen vor. Steht bei einer Anforderung eine Kennung `GR-…`,
  gilt der Wortlaut in [`regeln/katalog.toml`](../../regeln/katalog.toml).
- „Muss“ ist Pflicht. Eine Abweichung braucht die Freigabe des Inhabers, siehe [Abweichungen](#abweichungen).

## Maßstab

- **OWASP ASVS 5.0.0** gibt die Gliederung vor. Die Spalte „ASVS“ nennt das Kapitel. Die Plattform ist **nicht** nach ASVS geprüft
  oder zertifiziert.
- **DSGVO:** Art. 25 (Schutz durch Technik), Art. 32 (Sicherheit der Verarbeitung), Art. 33 (Meldung binnen 72 Stunden).
- **GoBD:** Unterlagen mit Aufbewahrungspflicht bleiben unverändert und auffindbar.

## So liest man den Nachweis

Die Schreibweise ist dieselbe wie in `regeln/katalog.toml`:

- `e2e:<gruppe>`: Testgruppe aus [`tests/README.md`](../../tests/README.md), läuft in der CI
- `datei:<pfad>`: Testskript, läuft in der CI
- `ci:<name>`: Schritt in `.github/workflows/ci.yml`
- „Betrieb“: Die CI kann es nicht prüfen. Die Prüfung steht in der [Checkliste](SECURITY-CHECKLIST.md).

## 1. Anmeldung und Sitzungen

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-101 | Mitarbeiter melden sich nur über Keycloak an. Kein Modul baut eine eigene Anmeldung (GR-110). Ausgenommen ist nur der Notzugang (SR-609). | V6, V10 | `datei:tests/oidc/test_oidc.py`, `e2e:oidc_kern`, `e2e:stilllegung` |
| SR-102 | Administratoren und Konten mit gesetzter Pflicht brauchen einen zweiten Faktor. Der Server prüft das selbst und verlässt sich nicht auf die Oberfläche. | V6 | `datei:tests/oidc/test_oidc.py`, `e2e:users` |
| SR-103 | Passwörter haben bei Mitarbeitern mindestens 12 Zeichen, bei Kunden mindestens 10. Gespeichert wird nur ein Hash. | V6, V11 | `datei:tests/oidc/test_oidc.py`, `e2e:security`, `e2e:sys` |
| SR-104 | Fehlversuche werden je Adresse und je Konto gebremst. Die Antwort verrät nicht, ob es einen Namen gibt. | V6 | `e2e:anmeldebremse`, `e2e:sicherheit_freigaben`, `e2e:abwehr_zentral` |
| SR-105 | Jede Anwendung hat ihre eigene Sitzung. Cookies tragen `__Host-`, `Secure`, `HttpOnly` und `SameSite=Strict`, nie eine Domain (GR-108). | V7 | `e2e:sitzung_cookie`, `datei:tests/oidc/test_oidc.py` |
| SR-106 | Eine Sitzung endet bei Leerlauf, Passwortwechsel, Faktorwechsel und Sperre des Kontos. | V7 | `e2e:auth_hardening`, `e2e:oidc_kern`, `e2e:kunden` |
| SR-107 | Sensible Aktionen verlangen eine frische Bestätigung. Für Nutzer, Rechte, Sicherheit und Postfach lässt sie sich nicht abschalten. | V7, V8 | `e2e:bestaetigung` |

## 2. Rechte und Trennung der Nutzergruppen

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-201 | Jede Aktion prüft Anmeldung und Recht auf dem Server. Kacheln und ausgeblendete Knöpfe zählen nicht (GR-103). | V8 | `e2e:rechte`, `e2e:rollen`, `e2e:rollen_host` |
| SR-202 | Kunden und andere Externe erreichen nie Mitarbeiter-Oberflächen oder interne Aktionen (GR-003, GR-104). | V8 | `e2e:kunden`, `e2e:oidc_kern` |
| SR-203 | Ein Kunde sieht nur seine freigeschalteten Angebote und Preise. Das öffentliche Wochenangebot enthält nie Kundenpreise (GR-002, GR-005). | V8 | `e2e:angebote`, `e2e:sonderangebote`, `e2e:einzelangebote` |
| SR-204 | Mengen, Chargen, MHD und Einkaufspreise verlassen den internen Bereich nicht (GR-001 mit ihrer einen Ausnahme, GR-008). | V8, V14 | `e2e:frontend`, `e2e:stock`, `e2e:einzelangebote` |
| SR-205 | Ein Modul liest und schreibt fremde Daten nur, wenn `regeln/datenverantwortung.toml` das erlaubt (GR-101). | V8, V15 | `ci:Regelwerk und Modulgrenzen (werkzeuge/regeln.py)` |
| SR-206 | Eine neue Adresse liefert nur einen Platzhalter, bis ihr Modul freigegeben ist (GR-105). | V13 | `datei:tests/deploy/test_dashboard_domains.py` |

## 3. Schnittstelle und Browser

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-301 | Der Server nimmt Aktionen nur auf ihrem eigenen Host und von der eigenen Seite an. Es gibt keine CORS-Freigaben (GR-109). | V3, V4 | `e2e:herkunft`, `e2e:oidc_dashboard` |
| SR-302 | Schreibende Aktionen angemeldeter Nutzer gehen nur per `POST` mit JSON und CSRF-Token. | V3, V4 | `e2e:aktionsregister`, `datei:tests/oidc/test_oidc.py` |
| SR-303 | Preise, Summen, Rechte und fremde Kennungen aus dem Browser gelten nie. Der Server rechnet und prüft selbst (GR-004). | V2 | `e2e:bestellung`, `e2e:order_management` |
| SR-304 | Die Seiten führen nur eigene Skripte aus, keine Inline-Skripte (`script-src 'self'`). Fremde Seiten können sie nicht einbetten. | V3 | `datei:tests/deploy/test_dashboard_domains.py`, `e2e:security` |
| SR-305 | Texte aus Eingaben, Importen und fremden Diensten werden vor der Ausgabe maskiert. | V1 | Durchsicht im Pull Request |
| SR-306 | Fehlermeldungen nennen keine Pfade, Abfragen oder Geheimnisse. Einzelheiten stehen nur im Serverprotokoll. | V16 | Durchsicht im Pull Request; Fehlerbehandlung in `app/api/index.php` |

## 4. Dateien und fremde Dienste

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-401 | Uploads nehmen nur Dateiarten der Positivliste an. Endung und Dateikopf müssen zusammenpassen, ausführbare Arten sind auch in ZIP-Archiven gesperrt. | V5 | `e2e:ablage_grenzen`, `e2e:qs_ablage` |
| SR-402 | Uploads haben Grenzen für Größe, Anzahl und freien Speicherplatz. | V5 | `e2e:ablage_grenzen` |
| SR-403 | Hochgeladene Dateien liefert nur eine Aktion mit Rechteprüfung aus. Der Datenordner ist über das Web nicht erreichbar. | V5, V14 | `e2e:qs_ablage` |
| SR-404 | Jeder Abruf eines fremden Dienstes hat Gesamtfrist und Mengengrenze und folgt höchstens einer Weiterleitung. Eine abgeschnittene Antwort ersetzt nie den bisherigen Stand. | V4, V15 | `e2e:containerimport_hafen`, `e2e:containerimport_whisp`; Regeln in [03-server.md, 3.8](../entwickler/03-server.md#38-sicherheitsfunktionen-im-überblick) |
| SR-405 | E-Mails gehen nur an Empfänger, die der Server selbst bestimmt. Die Kundenseite kann nur Aufträge ablegen. | V2 | `e2e:postausgang`, `e2e:kunden_mail` |
| SR-406 | Jede hochgeladene Datei wird vor dem Speichern auf Schadsoftware geprüft (GR-113). Der Scanner hat weder Internet noch Zugriff auf die Daten. | V5 | `e2e:virenpruefung`, `datei:tests/deploy/test_virenpruefung.sh` |

## 5. Daten und Geheimnisse

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-501 | Der Verkehr läuft nur verschlüsselt. Alle Hosts senden HSTS für ein Jahr mit allen Subdomains. | V12 | `datei:tests/deploy/test_dashboard_domains.py` |
| SR-502 | Geheimnisse stehen nur auf dem Server, nie im Repository, in Antworten oder im Protokoll (GR-007). | V13, V14 | `ci:Secret-Scan über den gesamten Verlauf (gitleaks)`, `ci:Keine echten IP-Adressen im Repository (werkzeuge/ip_adressen.py)` |
| SR-503 | Der Container der Kundenseite sieht keine internen Dokumente und keine Anmelde-Geheimnisse. | V13, V14 | `e2e:datentrennung`, `datei:tests/deploy/test_daten_trennen.py` |
| SR-504 | Jedes Dokument hat eine Schutzklasse und einen Eigentümer. | V14 | `ci:Regelwerk und Modulgrenzen (werkzeuge/regeln.py)` |
| SR-505 | Das Protokoll umfasst den laufenden Monat und die sechs davor. Sicherheitsereignisse verfallen nach 30 Tagen, Vorfälle nach sechs Monaten. | V14, V16 | `e2e:protokoll`, `e2e:abwehr` |
| SR-506 | Abgeschlossene Vorgänge bleiben unverändert (GR-106). | V2 | `e2e:bestellung`, `e2e:hist` |
| SR-507 | Jeden Tag entsteht eine geprüfte Sicherung. Eine verschlüsselte Kopie liegt bei einem anderen Anbieter. | V14 | `datei:tests/deploy/test_sichern.sh`, `datei:tests/deploy/test_sicherung_extern.sh`, Betrieb |
| SR-508 | Tests und Testumgebungen nutzen nur erfundene Daten und eigene Schlüssel (GR-111). | V13 | `e2e:testumgebung` |

## 6. Server, Container und Auslieferung

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-601 | Der Server nimmt Web-Anfragen nur über bunny.net an. | V12, V13 | `datei:tests/deploy/test_cdn.py`, `datei:tests/deploy/test_cdn_netzsperre.py`, Betrieb |
| SR-602 | Die Anwendungs-Container laufen ohne root und ohne Linux-Sonderrechte. Ihr Dateisystem ist nur lesbar. | V13 | `datei:tests/deploy/test_kundencontainer.sh`, `datei:deploy/anmeldung/pruefen.sh` |
| SR-603 | Die Kundenseite hat keinen Ausgang ins Internet. Ausgenommen ist das Relais der Datenleck-Prüfung. | V13 | `datei:tests/deploy/test_kundencontainer.sh` |
| SR-604 | Live geht nur ein Commit von `main` mit vollständig grüner CI und Freigabe des Inhabers. Einzige Ausnahme sind neue Digests derselben Images. | V15 | `datei:tests/deploy/test_release_pruefen.sh`, `datei:tests/deploy/test_freigabe.sh`, `datei:tests/deploy/test_nur_images.py` |
| SR-605 | Fremde Images sind über Version und Digest festgelegt. | V15 | `datei:tests/deploy/test_images.py` |
| SR-606 | Kritische Lücken im Anwendungs-Image, für die es eine Korrektur gibt, halten die CI an. | V15 | `ci:Schwachstellen im Image (kritisch mit Korrektur blockiert, hoch als Bericht)` |
| SR-607 | Updates für Betriebssystem und Images kommen jede Nacht, immer erst nach einer Sicherung. | V15 | `datei:tests/deploy/test_server_updates.sh`, Betrieb |
| SR-608 | Serverskripte folgen keinen Verweisen in Ordnern, die ein Container beschreiben darf. | V5, V13 | `datei:tests/deploy/test_sichern.sh`, `datei:tests/deploy/test_daten_trennen.py` |
| SR-609 | Die Verwaltung von Keycloak und der Notzugang sind nur vom Server selbst erreichbar. | V13 | `datei:tests/deploy/test_notzugang.sh`, `datei:deploy/anmeldung/pruefen.sh` |

## 7. Überwachung und Notfall

| Nr. | Anforderung | ASVS | Nachweis |
| --- | --- | --- | --- |
| SR-701 | Der Server hält abgewiesene, auffällige und fehlgeschlagene Anfragen fest, ohne Passwörter und Inhalte. | V16 | `e2e:abwehr` |
| SR-702 | Angreifende Adressen werden von selbst und befristet gesperrt. Angemeldete Mitarbeiter bleiben ausgenommen. | V16 | `e2e:schutz`, `e2e:abwehr` |
| SR-703 | Nachträgliche Änderungen am Protokoll fallen auf. | V16 | `datei:tests/deploy/test_protokoll_pruefen.sh` |
| SR-704 | Der Notfallmodus sperrt Kunden und Mitarbeiter ohne Administratorrolle sofort aus. Beenden kann ihn nur ein Administrator. | V16 | `e2e:notfall` |
| SR-705 | Vorfälle erreichen eine Person: Warnung per E-Mail, Leitfaden und Probealarm sind eingerichtet. | V16 | `e2e:benachrichtigung`, `e2e:sicherheit_bereitschaft`, Betrieb |
| SR-706 | Bei einer Verletzung des Schutzes personenbezogener Daten wird die Meldepflicht binnen 72 Stunden geprüft (Art. 33 DSGVO). | – | Leitfaden im Modul Sicherheit |

## Stand der Umsetzung

Die Anforderungen sind umgesetzt, soweit der Nachweis es zeigt. Zwei Einschränkungen sind bekannt:

- **SR-301:** Angebot, Verwaltung und Bestand teilen sich noch die Aktionen des Eingabebereichs. Dort trennt der Modulzugang,
  nicht der Host ([04-anmeldung-rechte.md, 4.8](../entwickler/04-anmeldung-rechte.md#48-offene-punkte)).
- **SR-507:** Eine vollständige Wiederherstellung auf einem zweiten Server ist noch nicht geübt
  ([datenbank.md](../datenbank.md#sicherung-und-wiederherstellung)).

## Abweichungen

1. Der Pull Request nennt die Nummer der Anforderung, den Grund und die Dauer der Abweichung.
2. Der Inhaber entscheidet.
3. Stimmt er zu, kommt das Risiko in die [Liste der akzeptierten Restrisiken](THREAT-MODEL.md#akzeptierte-restrisiken).

## Pflege

- Eine Nummer wird nie neu vergeben. Entfällt eine Anforderung, bleibt die Nummer frei.
- Wer ein Verhalten ändert, das hier steht, ändert die Zeile im selben Pull Request.
- Wird eine Testgruppe umbenannt, muss der Nachweis mitziehen.
