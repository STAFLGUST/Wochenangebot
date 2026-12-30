# Modul Sicherheit (sicherheit.dashboard-stafl.de)

Stand 27.10.2026 · Auftrag des Inhabers vom 26.10.2026 („die Punkte als ein Modul im Dashboard, Aufbau überdenken,
Notfall-Knopf, der wirklich etwas bewirkt, als Berechtigung zuweisbar, Kachel unten rechts neben Verwaltung“) ·
Freigabe des Inhabers für eigene Adresse, eigenen Keycloak-Client und produktive Kachel mit dem Merge (26.10.2026).

## 1. Ausgangslage und Ziel

Bisher lagen die Sicherheitsfunktionen im Eingabebereich unter **Verwaltung → Sicherheit** und **Verwaltung → Schutz**: eine
lange Seite mit Lagebild, Konfigurationsprüfung, Diagnose, Dateiprüfung, Wartungsmodus, Modulverwaltung, Einstellungen,
Passwortbestätigung, Länderstatistik, Sitzungen, Sperren und Fehlversuchen – daneben die Schutzzentrale (Firewall, Live-Verkehr,
Sperrliste, Vorlagen). Betrieb (Wartung, Module, Systemzustand) und Sicherheit waren vermischt, und der Bereich war nur auf dem
gemeinsamen Eingabebereich erreichbar.

Ziel: ein eigenes Modul **Sicherheit** auf eigener Adresse mit klarer Gliederung, einem echten **Notfallmodus** und sauberer
Trennung zur Verwaltung. Die Dienste dahinter (Einstellungen, Firewall, Dateiprüfung, Sitzungen, Protokoll) bleiben im
Plattformkern – das Modul ist ihre Oberfläche. Es gibt **keine zweite Logik**: Der Notfallmodus nutzt die vorhandene
Wartungs-Entscheidungstabelle (GR-102/GR-107), die vorhandene Sitzungsverwaltung und die vorhandene Firewall-Vorlage.

## 2. Aufbau (Reiter)

Hauptansichten bleiben schlank (Lage, Listen, Zustände); Details, Bearbeiten und Bestätigungen öffnen sich in Dialogen
(auf dem Handy als Blatt von unten, Esc/Schließen, Fokus zurück auf den auslösenden Knopf, keine verschachtelten Dialoge).

| Reiter | Inhalt | Wer |
|---|---|---|
| **Lagebild** | Gesamtbewertung, Notfall-Zustand, Kennzahlen (Angriffe/Abweisungen 24 h, Fehlanmeldungen, gesperrte Adressen, Sitzungen, Zwei-Faktor, Dateiprüfung, Sicherung, Bereitstellung), Verlauf 14 Tage, auffällige Adressen, Konfigurationsprüfung (Server und Browser), letzte Ereignisse, **Wochenbericht** (Ansehen im Dialog) und **Bereitschaft** (letzter Probealarm, Leitfaden) | Administrator, `sicherheit.sehen` |
| **Abwehr** | Abwehrstufe mit Grund und Ende (Administrator: „Stufe setzen …“), Mengen je Gruppe gegen das Übliche, Vorfälle („Gesehen“/„Fehlalarm“), Zustand des Servers (Abschnitt 12), gelernte Merkmale, mehrfach gesperrte Adressen, Quellen (Abschnitt 10) | Administrator, `sicherheit.sehen` (nur lesen) |
| **Notfall** | Zustand, Wirkungen, Auslösen (mehrstufiger Dialog), **Probealarm**, Beenden (nur Administrator), **Leitfaden für den Ernstfall** (im Notfall abhakbar), letzte Notfälle, **Übungen** | `sicherheit.notfall`, Administrator; `sicherheit.sehen` Zustand, Leitfaden und Übungen lesen |
| **Firewall & Sperren** | Firewall-Einstellungen, Live-Verkehr, Sperrliste (sperren/freigeben im Dialog), IP-Sperren der Anmeldebremse, Länderstatistik | Administrator |
| **Anmeldung & Sitzungen** | aktive Sitzungen (beenden mit Rückfrage), gesperrte Zugänge, Fehlanmeldungen 7 Tage, Zugänge ohne Zwei-Faktor | Administrator |
| **Dateiprüfung** | letzter Lauf, Befunde (Details im Dialog), Komponenten, „Jetzt prüfen“ | Administrator |
| **Ereignisse** | Sicherheitsprotokoll mit Filter (Art, Zeitraum, Suche), Details im Dialog, CSV-Export | Administrator, `sicherheit.sehen` |
| **Einstellungen & Vorlagen** | Vorlagen Standard · Streng · **Notfall** (Vorschau der Änderungen im Dialog; „Notfall“ startet den Notfallmodus), Export/Import, Anmeldung und Passwörter, IP-Freigabe, Ländersperre (Schnellauswahl nach Kontinent und Gruppe – EU, EWR, DACH, Nachbarn, NATO, G7, BRICS – aus `laendergruppen.json`, Liste nach Kontinenten), Passwortbestätigung, Virenprüfung (Abschnitt 13) | Administrator |
| **Konten** | Privilegierte Konten (Administratoren und Inhaber sicherheitsrelevanter Rechte mit Zwei-Faktor/Passkey, letzter Anmeldung, Sitzungen, Sperre; Details im Dialog) und **ungenutzte Zugänge** (Zeitraum wählbar, Deaktivieren im Dialog) | Administrator |
| **System** | Betriebskarten (Notfallmodus, Datensicherung, Externe Kopie, Bereitstellung, Datenablage, Speicherplatz, E-Mail-Versand, Bestellwünsche, Kunden), **Wartungsmodus der Angebotsseite** und **Wartung des Eingabebereichs** (einschalten bzw. planen, ändern, beenden im Dialog), **Module und Freigaben** (Freigabe und Tester je Bereich im Dialog), **Diagnose** (nur lesend), Verlauf | Administrator |

Seit 27.10.2026 (Auftrag des Inhabers: „der Punkt System soll vollständig ins Modul Sicherheit übergehen“) hat die
**Verwaltung** keine eigene Ansicht System mehr; die alte Adresse `/admin/#sec` führt Administratoren zu Sicherheit → System,
der Wartungshinweis im Eingabebereich verweist mit „Verwalten“ dorthin. Die Ansicht „Schutz“ entfiel schon am 26.10.2026.
Benutzer, Rollen und Rechte bleiben in der Verwaltung.

## 3. Rechte

| Recht | Bedeutung | Standardrollen |
|---|---|---|
| `sicherheit.zugang` | Kachel und Modul öffnen (automatisch aus dem Register) | **keine** (Registerfeld `zugang_rollen = []`) |
| `sicherheit.sehen` | Lagebild, Ereignisse und Notfall-Zustand nur lesen | keine |
| `sicherheit.notfall` | Notfallmodus **auslösen** | keine |

Administratoren haben immer alle Rechte. Einstellungen, Firewall, Sitzungen, Sperren, Dateiprüfung und das **Beenden** des
Notfalls bleiben fest den Administratoren vorbehalten (GR-103, `PERMS_ADMIN_ONLY`). Wer `sicherheit.notfall` hat, bekommt
`sicherheit.zugang` automatisch als Voraussetzung. Begründung für „Beenden nur Administrator“: Ein Notfall soll von vielen
vertrauenswürdigen Personen schnell ausgelöst, aber nur nach Prüfung durch einen Administrator beendet werden – ein
übernommenes Konto mit diesem Recht kann den Notfall damit nicht aufheben.

## 4. Notfallmodus

Auslösen: Dialog in drei Schritten – (1) Wirkungen ansehen, (2) Grund, optionaler Kundenhinweis, Optionen und den Knopf
**1,5 Sekunden gedrückt halten** (Maus, Finger oder Leertaste; ein kurzer Klick löst nichts aus – Entscheidung des Inhabers
26.10.2026, ersetzt das Eintippen von `NOTFALL`; die Oberfläche sendet das Wort weiterhin mit, der Server prüft es wie bisher),
(3) Bestätigung durch erneute Anmeldung (Katalog `BESTAETIGUNG`, Schlüssel `notfall_ausloesen`, abschaltbar; Beenden
`notfall_beenden`, immer mit Bestätigung). Aktion `sicherheit_notfall_an` bzw. `sicherheit_notfall_aus`.

Wirkungen (alle serverseitig):

1. **Kunden** sehen auf angebot-stafl.de den Wartungshinweis (neutraler Text, kein Hinweis auf einen Sicherheitsvorfall);
   Kundenfunktionen antworten mit 503 – über `wartung()`, also genau wie beim Wartungsmodus (GR-009). Angemeldete Mitarbeiter
   ohne Administratorrolle kommen dort nicht mehr an der Wartung vorbei.
2. **Mitarbeiter ohne Administratorrolle** sind ausgesperrt: Jede sperrbare interne Oberfläche (Angebot, Bestand, Verwaltung,
   Import, HR, CRM, Marketing …) gilt als „in Wartung“; die Entscheidungstabelle (`regeln/wartung.toml`) antwortet mit 503,
   Administratoren arbeiten weiter (Regel 5). Nicht sperrbar bleiben Dashboard, zentrale Anmeldung und das Modul Sicherheit
   (dort sehen Inhaber von `sicherheit.notfall`/`sicherheit.sehen` den Zustand).
3. **Sitzungen**: alle Kundensitzungen und alle Mitarbeitersitzungen ohne Administratorrolle werden beendet; optional auch die
   anderer Administratoren (außer der eigenen) und – wenn die Kontenverwaltung der zentralen Anmeldung eingerichtet ist – die
   Keycloak-Sitzungen der betroffenen Konten. Hinweis: Auf Keycloak-Hosts entsteht nach erneuter Anmeldung wieder eine
   Sitzung; die Sperre selbst ist die 503-Antwort aus Punkt 2, nicht das Abmelden.
4. **E-Mail-Versand pausiert** (zentral in `mail_send_many`): Rundmails, Einzelangebote, Kunden-E-Mails, Bestellmails,
   Zugangsdaten. Ausnahme: Benachrichtigungen an die eingetragenen Empfänger (Sicherheitsereignisse). Fehlgeschlagene
   Bestellmails lassen sich danach wie gewohnt nachsenden.
5. **Firewall** auf Vorlage „Notfall“ (Sperre ab dem ersten Treffer für 7 Tage, Bedrohungsliste, Mitschnitt 60 Minuten,
   Zwei-Faktor für alle, kurze Sitzungen). Die vorherigen Einstellungen werden im Notfall-Dokument gesichert und beim Beenden
   wiederhergestellt (abwählbar: strenge Einstellungen behalten). Der Rückweg ist **feldbezogen** wie die auslösende Änderung:
   zurückgenommen werden nur die Felder der Vorlage „Notfall“ und nur, solange sie noch den vom Notfall geschriebenen Wert
   haben (`nachher` im Dokument). Was ein Administrator während des Vorfalls selbst eingestellt hat, bleibt stehen und steht
   als „beibehalten“ im Protokoll und in der Benachrichtigung. Nie zurückgeschrieben werden Adress- und Länderlisten und die
   Ausnahmeliste „nie sperren“ (`erlaubt`, `adminIps`, `ipEnabled`, `geo*` – gleiche Ausnahme wie `FW_NICHT_UEBERTRAGEN` und
   `fw_import`): eine wieder eingetragene Ausnahme umgeht sonst alle Schutzschichten, eine wieder eingeschaltete IP-Freigabe
   mit veralteter Liste sperrt alle Mitarbeiter aus (Befund 05.11.2026).
6. **Benachrichtigung** sofort (ohne Bündelpause) an die Empfänger der Sicherheitsereignisse und Eintrag im Protokoll
   (Vorgang `notfall`, auch im Sicherheitsprotokoll-Export).

Bewusst **nicht** betroffen: Datensicherung und andere Hintergrundläufe, Administratoren, Lesen der Daten. Importe und
Schreibaktionen pausieren über Punkt 2 (nur Administratoren können noch etwas ändern, z. B. Daten wiederherstellen).

Beenden: im Modul (Administrator, erneute Anmeldung) oder auf dem Server mit `sh deploy/notfall-aus.sh` – beide Wege rufen
dieselbe Funktion `notfall_ende()` auf und nehmen die Einstellungen der Vorlage feldbezogen zurück (für den Fall, dass die
strenge Firewall die eigene Adresse gesperrt hat). Danach Mitarbeiter wieder normal; eine vorher von Hand eingeschaltete
Wartung bleibt bestehen.

Dokument `sicherheit-notfall` (Eigentümer `plattform`): `aktiv`, `seit`, `von`, `vonName`, `grund`, `kundentext`,
`optionen`, `wirkung` (Zahlen), `vorher` und `nachher` (je `sicherheit`, `firewall`), `verlauf` (letzte 20 Notfälle; die
Schnappschüsse bleiben am Eintrag gespeichert, `notfall_verlauf()` liefert sie nie aus).

## 5. Technik

- Register: Modul `sicherheit` (Kachel 81, Gruppe `verwaltung`, also unten rechts neben der Verwaltung), Oberfläche
  `sicherheit.intern` = `https://sicherheit.dashboard-stafl.de/module/sicherheit/`, fertig/produktiv, **nicht sperrbar**
  (die Sicherheitszentrale darf sich nie selbst aussperren).
- Aktionen auf `sicherheit.intern` (GR-109: nur auf diesem Host): die bisherigen `security_*`, `fw_*` (außer `waf_probe`),
  `geo_*`, `session_end`, `ip_unblock`, `user_unlock` (Code bleibt im Plattformkern, `regeln/aktionen/plattform.toml`) und die
  neuen `sicherheit_*` (`app/api/aktionen/sicherheit.php`, `regeln/aktionen/sicherheit.toml`). Seit 27.10.2026 ebenso die
  Aktionen des Reiters System: `betrieb_status` (mit schlanker Testerauswahl `nutzer`: Kennung, Name, Benutzername, aktiv),
  `security_diag`, `wartung_save`, `modul_wartung_save`, `modul_freigabe_save`, `modul_tester_save` – auf anderen
  Keycloak-Hosts (z. B. der Verwaltung) antworten sie mit 404. `module_status` bleibt Grundaktion auf jedem Host (Dashboard).
- Notfall-Dienst: `app/api/lib/notfall.php`; Haken in `wartung()` (lib/sicherheit.php), `modul_wartung_eintrag()`
  (lib/module.php), Kundenprüfung im API-Einstieg, `mail_send_many()` (lib/kundenmail.php).
- Oberfläche: `app/module/sicherheit/` (eigene Seite wie HR/CRM/Marketing, Hell/Dunkel am Konto, ohne Inline-Skripte).
- Inbetriebnahme: Caddy-Host, Apache-vhost mit `WA_OBERFLAECHE sicherheit.intern`, Keycloak-Client `sicherheit`
  (`konten.sh realm-aktualisieren`, Stand 9), Geheimnisse `OIDC_SECRET_SICHERHEIT`/`OIDC_CRYPTO_SICHERHEIT` über
  `einrichten.sh`. DNS-Eintrag `sicherheit` (CNAME) hat der Inhaber am 26.10.2026 angelegt.

## 6. Risiken und Alternativen

- **Selbstaussperrung**: Die Notfall-Firewall kann die eigene Adresse sperren. Gegenmittel: Büroadresse unter „nie sperren“,
  Server-Werkzeug `deploy/notfall-aus.sh` (stellt die Einstellungen wieder her), `deploy/ip-freigabe-aus.sh`.
- **Missbrauch des Knopfs** (Störung des Betriebs): nur mit eigenem Recht, Gedrückthalten, erneuter Anmeldung, Protokoll und
  sofortiger Benachrichtigung; Beenden nur durch Administratoren.
- **Alternative „Notfall = alle Abmelden“** verworfen: Auf Keycloak-Hosts meldet die zentrale Anmeldung sofort wieder an;
  wirksam ist nur die serverseitige Sperre je Oberfläche.
- **Alternative „eigene Sperrlogik je Modul“** verworfen: doppelte Logik; die Entscheidungstabelle gilt bereits überall.

## 7. Bereitschaft (Erweiterung, 26.10.2026)

Dienst `app/api/lib/bereitschaft.php` (Plattformkern), Dokument `sicherheit-bereitschaft` (Eigentümer `plattform`). Ziel: Der
Ernstfall soll geübt, beschrieben und überwacht sein – nicht erst im Notfall auffallen, dass niemand die Meldung bekommt.

**Leitfaden für den Ernstfall.** Schritte (Vorlage mit acht Schritten, u. a. Meldepflicht nach Art. 33 DSGVO binnen 72 Stunden
prüfen; bis zu 15 eigene) und Ansprechpartner (Aufgabe, Name, Telefon, E-Mail; bis zu 10) mit einem Hinweis. Pflegen nur
Administratoren (`sicherheit_leitfaden`, Protokoll „Notfall“); lesen alle mit Zugang zum Modul. Während eines Notfalls hakt ab,
wer „Notfall auslösen“ hat (`sicherheit_leitfaden_haken`: wer, wann); die Haken bleiben beim jeweiligen Notfall (Schlüssel
= Beginn) und erscheinen in dessen Verlauf. Im Notfall steht der Leitfaden mit Fortschrittsbalken direkt unter dem Kopf.

**Probealarm.** Übung ohne jede Wirkung (`sicherheit_probealarm`, Recht wie Auslösen; nicht während eines Notfalls; höchstens
einer je 5 Minuten): Bereitschaftsprüfung – Empfänger und Postfach für die Meldung, mindestens zwei Personen dürfen auslösen,
mindestens zwei Administratoren können beenden, Administratoren mit zweitem Faktor, Ansprechpartner im Leitfaden, eigene
Adresse vor der Notfall-Firewall geschützt („nie sperren“), Datensicherung aktuell, Keycloak-Sitzungen beendbar – und eine
Test-Meldung („PROBEALARM (Übung) – keine Wirkung“) an die Empfänger der Sicherheitsereignisse. Wer die Meldung sieht, bestätigt
im Modul (Band in allen Reitern, `sicherheit_probe_gesehen`, nicht für den eigenen Probealarm, 24 Stunden lang); die
Reaktionszeit wird vermerkt. Übersicht „Übungen“ mit Ergebnis, Zustellung und Bestätigungen.

**Wochenbericht.** Zusammenfassung der letzten 7 Tage (Konfigurationsprüfung, Anmeldungen und auffällige Adressen, Firewall,
Zugänge mit Änderungen und ungenutzten Zugängen, Notfälle und Probealarme, Dateiprüfung/Sicherung/Bereitstellung) per E-Mail an
die Empfänger der Sicherheitsereignisse (keine zweite Empfängerliste). Ansehen mit `sicherheit.sehen` (`sicherheit_bericht`,
derselbe Inhalt wie die E-Mail), sofort senden und einstellen (an/aus, Wochentag) nur Administratoren. **Automatischer Versand
ohne Zeitplan auf dem Server:** Die Statusabfrage angemeldeter Mitarbeiter (`status`) ruft `bericht_anstossen()` – ab 7 Uhr am
eingestellten Wochentag (oder später in der Woche) vermerkt der Server die Woche unter Sperre (genau ein Versand) und sendet nach
der Antwort. Der erste Aufruf nach dem Einspielen und das Wiedereinschalten vermerken nur die Woche – der erste Bericht kommt in
der folgenden Woche. Grenzen: Ist eine ganze Woche niemand angemeldet, entfällt der Bericht; Fehlanmeldungen bei Keycloak zählt
Keycloak selbst (im Bericht vermerkt).

**Tagesmeldung über automatische Sperren** (Dezember 2026). Seit die Fallen auf allen Hosts stehen, sperrt die Firewall täglich viele
Scanner; eine E-Mail je Sperre verdeckte die wichtigen. `sperrbericht_anstossen()` fasst sie zusammen: einmal am Tag ab 7 Uhr alle
Sperren bis Mitternacht mit Zahl, Gründen und den letzten zehn Adressen, an dieselben Empfänger. Ohne Sperre keine E-Mail. Den Anstoß
geben der Dienst `postausgang` (auch am Wochenende) und die Statusabfrage; gemerkt ist in `benachrichtigung-stand` unter `sperren.bis`,
bis wann gemeldet ist. Nach dem Einspielen setzt der erste Aufruf nur diesen Stand. Scheitert der Versand, steht das unter „Zuletzt
versendet“; die Tagesmeldung wird nicht wiederholt. Sofort gemeldet werden weiterhin Vorfälle, Änderungen und eine Sperre wegen
Ausprobierens von Zugängen an der zentralen Anmeldung (`melden` in `fw_auto_sperren`). Im Protokoll steht jede Meldung wie bisher.

**Ungenutzte Zugänge.** `sec_ungenutzt()` (lib/diagnose.php; eine Quelle für Konfigurationsprüfung, Reiter Konten und Bericht):
aktive Zugänge, deren letzte Anmeldung (ohne Anmeldung: Anlage) länger als 30/60/90/180/365 Tage zurückliegt, ohne laufende
Sitzung. Auf Keycloak-Hosts schreibt die Anwendung seit dieser Erweiterung die Anmeldezeit bei Keycloak in `lastLogin`
(`oidc_anmeldung_merken`); vorher fehlte sie dort. **Nach dem Einspielen** zeigen die ersten Tage daher auch Mitarbeiter, die
sich nur über Keycloak angemeldet haben und noch keine neue Sitzung hatten – vor dem Deaktivieren einige Tage abwarten.
Deaktivieren (`sicherheit_konto_deaktivieren`, Administrator mit derselben Bestätigung wie Verwaltung → Mitarbeiter,
`nutzer_deaktivieren()` in lib/nutzer.php): nicht der eigene, nicht der letzte Administrator; Sitzungen enden; Protokoll „user“
(meldet als Sicherheitsereignis); wieder aktivieren in der Verwaltung.

Rückfall: Die Vorversion ignoriert das Dokument `sicherheit-bereitschaft` und das Feld `lastLogin` wird nur weiter gefüllt.

## 8. Gestaltung „Leitstand“ (26.10.2026)

Entwurf des Inhabers (Zeichenfläche „Sicherheitszentrale – Design“), umgesetzt in `app/module/sicherheit/`. Dunkel ist das Modul
ein Leitstand (Graphit, Bordeaux- und Blaulicht, Zahlen in Geist Mono – Spaltenköpfe wie überall in Geist), hell dieselbe Gliederung – es folgt wie alle Module der
Hell/Dunkel-Wahl am Konto (Entscheidung des Inhabers). Kopf mit „· Leitstand“, Uhr und Lage-Pille. Lagebild oben: Sicherheitslage
als Ring in Abschnitten (in Ordnung, Hinweise, kritisch), **Abwehr der letzten 24 Stunden** (Angriffsmuster, abgewiesene Anfragen,
gesperrte Adressen, Verlauf je Stunde aus `fw_stunden()`), **Notfall-Konsole** (Auslösen, Probealarm, Leitfaden, letzte Übung).
Kennzahlen als Karten (Fehlanmeldungen mit Verlauf der letzten 7 Tage), Ereignisse als Zeitleiste. Notfall aktiv: roter Alarmkopf
mit pulsierendem Ring und laufender Zeit, Leitfaden direkt darunter mit hervorgehobenem nächsten Schritt („jetzt“), Wirkung als
Kennzahlen, Verlauf dieses Notfalls. Auf dem Handy sitzt „Notfall auslösen“ fest unten im Daumenbereich.

### System im Modul (27.10.2026)

Der Reiter System übernimmt die frühere Verwaltungsansicht vollständig und im selben Stil: Betriebskarten oben, darunter die
beiden Wartungen als Karten mit Zustand und Knöpfen, Module und Freigaben als Tabelle (auf dem Handy je Bereich ein Block),
Diagnose und Verlauf nebeneinander. Ändern geschieht immer im Dialog; auf Keycloak-Hosts führt die Bestätigung zur erneuten
Anmeldung, danach öffnet sich der Dialog mit den Eingaben wieder (Entwurf nur in `sessionStorage`, keine Geheimnisse).
Schutz vor Aussperrung: Die Sicherheitszentrale ist nicht sperrbar und ihre Freigabe nicht zur Laufzeit änderbar – die CI prüft
das jetzt für `sicherheit.intern` statt für die frühere, nie gebaute Oberfläche `verwaltung.system` (aus dem Register entfernt;
sie hatte keine gespeicherten Daten, da weder Freigabe noch Wartung noch Tester für sie möglich waren).

## 9. Folgearbeiten

Ereignisse von bunny.net (WAF, Shield) und Anmeldungen an der Serverkonsole ohne SSH. SSH, Netzsperre und Container: Abschnitt 12.

## 10. Abwehrzentrale (Dezember 2026)

Auftrag des Inhabers (26.12.2026): überall protokollieren, alles im Sicherheitszentrum zusammenführen, und das
Sicherheitszentrum soll daraus lernen. Code: `lib/abwehr.php` (sammeln, lernen, sperren) und `lib/abwehr-waechter.php`
(bewerten, Vorfälle, Abwehrstufe), Oberfläche `app/module/sicherheit/abwehr.js`.

### Sammeln

Am Ende jeder Anfrage ordnet `abwehr_nachher()` die Antwort ein. Festgehalten wird jede abgewiesene, auffällige oder
fehlgeschlagene Anfrage beider Seiten; gewöhnliche Anfragen nicht. Die Arten stehen in `ABWEHR_ARTEN`: Angriffsmuster,
Angriffswerkzeug, Köder, Suche nach Schwachstellen, Sperre, Anfrage einer gesperrten Adresse, Ländersperre, Fehlanmeldung,
Anmeldebremse, nicht freigegebene Adresse, falscher Host, interne Funktion ohne Anmeldung, fehlende Berechtigung,
Seitenprüfung (CSRF), fremde Seite, ungültige Anfrage, interner Fehler.

- Gespeichert werden Zeit, Art, Adresse, Funktionsname, Programmkennung und bei Mitarbeitern das Konto. Nie gespeichert werden
  Parameter, Inhalte, Passwörter oder Tokens. Bei Vorgängen angemeldeter Kunden steht statt des Zugangs nur „kunde“, ohne
  Adresse; bei Angriffsmustern und ungültigen Anfragen steht die Adresse immer da.
- Ohne das Recht „Kunden ansehen“ bleiben Adresse und Programm bei Kundenvorgängen leer, wie im Protokoll.
- Je Tag ein Dokument mit Stundenzählern und höchstens 400 Einträgen. Ist die Liste voll, weichen zuerst Einträge aus Netzen mit
  mehr als 20, dann harmlose; die Zähler laufen weiter. Aufbewahrung 30 Tage.
- Eine Flut schreibt je Adresse und Art höchstens zehn einzelne Einträge in 20 Sekunden, der Rest wird zusammengefasst.
  Ungezählt bleibt nur ihr letzter Zeitraum. Ist die Datenbank belegt, wartet ein Ereignis höchstens 0,2 Sekunden.

### Lernen

| Was | Wirkung |
|---|---|
| Adresse war schon gesperrt (90 Tage) | Sperre nach drei Treffern; Dauer ×1, ×6, ×24, höchstens ein Tag |
| Drei gesperrte Adressen im selben Netz (/24, /56) in 24 Stunden | für die übrigen dort genügen drei Treffer |
| Programmkennung bei drei gesperrten Adressen | wer sie trägt, ist nach drei Treffern gesperrt |
| Erfundener Funktionsname bei drei gesperrten Adressen | wird zum Köder und zählt doppelt |

Ein Merkmal sperrt **nie allein**, und **weniger als drei Treffer** sperren nie (außer die Einstellung ist strenger). Der Grund:
Mailprogramme laden Bilder ohne Herkunftsangabe. Mit einer präparierten E-Mail ließe sich sonst ihr Empfänger aussperren. Aus
demselben Grund sperrt die Automatik höchstens einen Tag, und für angeklickte Links und Abrufe von Mailprogrammen (erkannt an ihrer
Kennung, `abwehr_mailprogramm()`) gelten immer nur die eingestellten Werte, auch in der Bremse für fehlerhafte Anfragen; gemerkt wird
davon nichts (`fw_opfer()`). Für Fallen gelten ebenfalls die
eingestellten Werte, aber Adresse und Programm merkt sich die Abwehr: Dort suchen Scanner nach Schwachstellen. Ein Mailprogramm mit
der Kennung eines gewöhnlichen Browsers lässt sich nicht erkennen; es trifft dann die gelernte Grenze.
Länger sperrt ein Administrator („Mehrfach gesperrt“ → „Sperren …“).

Gewöhnliche Browser, Mailprogramme und Suchmaschinen werden nicht gelernt, auch nicht, wenn jemand sie in das Gedächtnis schreibt.
„Nie sperren“, interne und freigegebene Adressen sowie angemeldete Mitarbeiter bleiben ausgenommen. Wer eine Sperre von Hand
aufhebt, löscht damit auch die Erinnerung an die Adresse und an ihre letzten Fehlversuche bei der zentralen Anmeldung. Ein abgelehntes Merkmal bleibt abgelehnt.

### Bewerten

Der Wächter läuft höchstens einmal je Minute im Dienst `postausgang` und zusätzlich mit der Statusabfrage. Die **Abwehrstufe**
steigt von selbst, wenn Angriffe aus mehreren Netzen kommen (IPv4 /24, IPv6 /48 – ein Anschluss zählt einmal):

| Stufe | Anlass (15 Minuten) | Wirkung |
|---|---|---|
| erhöht | 5 angreifende Netze oder 6 Netze mit je drei Fehlanmeldungen | Sperre nach drei Treffern, strengere Fehlerbremse |
| hoch | 15 Netze | dazu Sperren von mindestens sechs Stunden |

Nach einer Stunde ohne gleich schweren Anlass fällt sie zurück, auch wenn der Wächter steht. Sie ändert keine gespeicherte
Einstellung und sperrt weder Kunden noch Mitarbeiter aus. Von Hand gesetzt – auch auf „normal“ – gilt sie bis zum Ablauf; so lange
meldet der Wächter nur.

Nur gemeldet werden: ungewöhnliche Mengen (das Dreifache des Stundenwerts, der in 14 Tagen zu 95 % nicht überschritten wurde,
mindestens `ABWEHR_MINDEST`), ein Mitarbeiterkonto mit acht verschiedenen gesperrten Funktionen, Angriffsmuster aus dem eigenen
Netz, gehäufte interne Fehler, Anmeldung aus einem neuen Land. Mengen heben die Stufe nie: Sonst hielte eine einzelne Adresse sie
dauerhaft oben. Neue Vorfälle gehen ins Protokoll und damit in die Benachrichtigung „Sicherheitsereignisse“, höchstens fünf je
Durchgang. „Fehlalarm“ verdoppelt die Grenze dieses Anlasses für 30 Tage. Anlässe ohne Menge (neues
Anmeldeland, erratenes Passwort, neues SSH-Netz, neue Warnung der Serverprüfung) lernen daraus nichts.

### Vertrauen zwischen den Seiten

`kundenabwehr/<Tag>` und `abwehr-gedaechtnis` liegen im gemeinsamen Ordner; eine übernommene Kundenseite kann sie beliebig füllen
(ADR-007). Deshalb werden sie nur geprüft gelesen (`abwehr_tag_lesen`, `abwehr_gedaechtnis`: Typen, Längen, Mengen, Zeiten, 1 MB),
Aussagen über Mitarbeiterkonten stützen sich nur auf die Mitarbeiterseite, und das Lagebild mit dem Notfall läuft auch ohne den
Teil „Abwehr“ weiter. Umgekehrt erfährt die Kundenseite nur `abwehr-stufe` {stufe, bis}, nie Vorfälle, Konten oder Bewertungen.

### Ausschalten und Risiken

- Schalter „Lernende Abwehr“ in den Firewall-Einstellungen. Aus heißt: Es gelten nur die festen Werte; gesammelt wird weiter.
- **Geteilte Adressen** (Mobilfunk, Hotel): Nach einem echten Angriff von dort kann die nächste Sperre schon nach drei Treffern
  kommen und bis zu einem Tag dauern. Treffer entstehen nur durch Angriffsmuster, Köder, Fallen oder sehr viele fehlerhafte Anfragen, nicht
  durch gewöhnliche Nutzung. Abhilfe: freigeben oder „nie sperren“.
- **Personenbezug:** Zu jedem Mitarbeiter speichert `abwehr-konten` nur das Land und den Tag der letzten Anmeldung von dort
  (ein Jahr). Verweigerte Funktionen stehen 30 Tage mit dem Konto in der Liste. Der Zweck ist die Abwehr von Angriffen, nicht die
  Kontrolle von Verhalten oder Leistung. Vor der Freigabe prüfen, ob Datenschutzhinweise für Mitarbeiter und Betriebsrat (falls
  vorhanden) das abdecken.
- **Rückfall auf die Vorversion:** unbedenklich. Die neuen Dokumente bleiben liegen, das Feld `lernen` wird ignoriert.

## 11. Zentrale Anmeldung und Fallen (Dezember 2026)

**Fehlversuche bei Keycloak.** Mitarbeiter geben ihr Passwort nur bei Keycloak ein. Bis Dezember 2026 sah das Sicherheitszentrum
deshalb keinen einzigen Fehlversuch und konnte „0“ zeigen, während jemand Passwörter durchprobierte. `lib/abwehr-zentral.php` holt
die Ereignisse ab: vor jeder Seite der Anmeldung (Aktion `anmeldung_pruefen`, Caddy fragt sie ohnehin) und mit der Statusabfrage,
höchstens alle 20 Sekunden. Wer Passwörter probiert, löst den Abruf also selbst aus. Der Abruf läuft erst, wenn die Antwort vollständig
gesendet ist (`danach()` in `lib/kern.php`); ein langsames Keycloak hält die Anmeldeseite nicht auf.

- Ins Protokoll kommen Fehlversuche (`login_fail`), selbst geänderte Passwörter, eingerichtete und entfernte zweite Faktoren und je
  Abruf ein Eintrag über Änderungen an Keycloak, die nicht über die Anwendung liefen (Serverkonsole). Lagebild, Verlauf, auffällige
  Adressen, Wochenbericht und Benachrichtigung zählen sie damit ohne weitere Änderung mit.
- Eingetippte Namen, die kein Mitarbeiterkonto sind, werden **nie gespeichert** – dort landet auch einmal ein Passwort.
- Es zählen nur Versuche auf der Anmeldeseite (Keycloak nennt dann `code_id`). Den Token-Endpunkt erreicht auch eine fremde Webseite im
  Browser ihrer Besucher; zählte er mit, könnte sie diese bei uns aussperren.
- Gesperrt wird eine Adresse (IPv6: der Anschluss, /64) nach fünf unbekannten Namen oder 20 Fehlversuchen in zehn Minuten, immer mit der
  eingestellten Dauer. Gelang von dort im selben Zeitraum eine Anmeldung, gilt das Doppelte (Büro hinter einer Adresse). Die
  Abwehrstufe ändert daran nichts, sonst träfe sie Mitarbeiter, die sich vertippen. Keycloak selbst sperrt nur je Konto.
- Eine Flut verdrängt nichts: Ab 25 Fehlversuchen je Abruf steht je Adresse, Konto und Grund eine Zeile, Mitarbeiterkonten zuerst, und
  hinter der 25. Zeile nur noch eine Summe. Nach 300 Einträgen am Tag schreibt nur noch die Abwehrzentrale, ein Vorfall sagt das. Was
  nicht einzeln im Protokoll steht, steht mit Konto und Adresse unter „Ereignisse“, Art „Abwehr“.
- Eine Flut verdeckt nichts: Gelesen wird der Reihe nach, älteste zuerst, höchstens 5.000 Ereignisse je Abruf; der nächste macht dort
  weiter, auch wenn Keycloak unter Last mittendrin nicht mehr antwortet. Bis der Rückstand aufgeholt ist, ist die Quelle gelb und ein
  Vorfall sagt es. Sperren kommen so lange später. Bewertet wird immer, was damals binnen zehn Minuten zusammenlag.
- Für die Bewertung merkt sich `abwehr-zentral` die Anmeldungen und Fehlversuche der letzten zehn Minuten: Zeit, Anschluss, Art und bei
  Anmeldungen das Konto. Von unbekannten Namen bleiben 16 Bit eines Prüfwerts, genug zum Zählen, zu wenig zum Erraten.
- Nach einer Pause werden bis zu 30 Tage nachgetragen (so lange bewahrt Keycloak die Ereignisse auf), mit Datum und Uhrzeit des Versuchs.
- „Anmeldung nach vielen Fehlversuchen“ (zehn und mehr, danach erfolgreich) ist ein Vorfall: Passwort möglicherweise erraten.
- Fällt Keycloak aus, bleibt die Anmeldeseite davon unberührt; der nächste Abruf folgt nach einer Minute
  (fehlt das Leserecht: nach fünf).
- Meldungen der Abwehrzentrale nennen Adressen und Schwachstellen. Wer nur „Protokoll ansehen“ darf, sieht sie als „Meldung der
  Abwehrzentrale“; der Wortlaut braucht „Sicherheit ansehen“. Die E-Mail „Sicherheitsereignisse“ nennt ihn immer: Ihre Empfänger
  bestimmt ein Administrator.

Nicht gesammelt werden Anfragen ohne Anmeldung an `/api/` der Mitarbeiter-Adressen: Apache weist sie schon vor der Anwendung mit 401 ab.

**Einrichten (einmalig, Serverkonsole):** `sh deploy/anmeldung/konten.sh realm-aktualisieren` gibt dem Client `konten` das Leserecht
`view-events` (Stand 20). Vorher zeigt „Was hier zusammenläuft“ die Quelle „Zentrale Anmeldung“ rot; alles andere läuft weiter.

**Fallen auf allen Hosts.** Der Abschnitt `falle` im Caddyfile fängt auf der Angebotsseite, allen Dashboard-Adressen und dem Host der
Anmeldung typische Angriffspfade ab, dazu jede Adresse mit `.php`, `.asp`, `.jsp`, `.cgi`, `.sql`, `.bak` und ähnlichen Endungen
außerhalb von `/api/`, und auf dem Host der Anmeldung die nie erreichbare Verwaltung von Keycloak. Alle Hosts teilen sich die
Sperren: Wer auf einer Adresse auffällt, ist überall gesperrt. `tests/deploy/test_fallen.py` prüft mit echtem Caddy, dass keine der
wirklichen Dateien und Seiten in die Falle gerät. Weitere Anfragen einer schon gesperrten Adresse zählen als „Anfrage einer gesperrten
Adresse“, nicht als „Ungültige Anfrage“. Die Browserprüfung des Lagebilds fragt den Datenordner über `/data/.storage.lock` ab: Eine
Adresse mit `.php` liefe in die Falle und meldete den eigenen Rechner als Angreifer.

## 12. Server (Dezember 2026)

Auftrag des Inhabers (26.12.2026): Auch was am Server selbst geschieht, gehört ins Sicherheitszentrum. Der Server meldet sich alle
fünf Minuten; ohne Einrichtung ändert sich nichts, die Karte „Server“ zeigt dann nur den Befehl.

**Einrichten (einmalig, Serverkonsole, nur mit Freigabe des Inhabers):**

```
sh /opt/wochenangebot/deploy/server-ereignisse.sh einrichten   # einmal melden, dann alle 5 Minuten
sh /opt/wochenangebot/deploy/server-ereignisse.sh status       # Timer, letzter Lauf, wörtlich die letzte Meldung
sh /opt/wochenangebot/deploy/server-ereignisse.sh aus          # Timer und gespeicherte Angaben entfernen
```

### Was gemeldet wird

| Quelle | Angaben | Folge |
|---|---|---|
| Journal, SSH | erfolgreiche Anmeldungen: Zeit, Benutzer, Adresse, Verfahren | Ereignis; aus einem neuen Netz (/24, /48; ein Jahr nicht gesehen) ein Vorfall; nach zehn und mehr Fehlversuchen von dort am selben Tag immer, dann rot |
| Journal, SSH | gescheiterte: Zahl, dazu die zehn häufigsten Adressen | nur gezählt |
| Journal, sudo und su | gescheiterte: Zahl | nur gezählt |
| Netzsperre | Zahl der verworfenen Verbindungen aus dem Zähler der Regeln | nur gezählt; war sie an und ist weg, ein Vorfall |
| Docker | Container, die Docker selbst neu gestartet hat: Name, Zahl, Ausgangscode, Speichermangel | Vorfall; ab drei Neustarts in fünf Minuten oder bei Speichermangel rot |
| Platte | freier Platz des Datenordners | unter 10 % ein Vorfall |
| Serverprüfung | Warnungen von `server-pruefen.sh`, einmal am Tag ab 8 Uhr (auch wartende Sicherheitsupdates) | Vorfall nur für Warnungen, die 30 Tage lang nicht da waren |
| Neustart nötig | ja oder nein | gelb auf der Karte |

Jeder neue Vorfall steht auch im Protokoll und löst die Benachrichtigung „Sicherheitsereignisse“ aus. Was andauert, meldet sich nicht noch
einmal; die Karte bleibt gelb oder rot, bis es behoben ist. Nach über 30 Minuten ohne Meldung wird die Quelle „Server“ gelb.

**Was fehlt, steht da.** Karte und Quelle sagen nur „in Ordnung“, wenn alles angekommen ist. Gelb sind sie auch, wenn Journal oder Docker
nicht lesbar ist, der freie Platz fehlt, die Serverprüfung seit zwei Tagen nicht gelungen ist, das Journal im Rückstand liegt (mehr als
50.000 Einträge je Lauf) oder die Netzsperre verschwunden ist (sieben Tage lang; danach war es Absicht).

**E-Mail:** Benachrichtigt wird nur, wenn unter Verwaltung → E-Mail die „Sicherheitsereignisse“ eingeschaltet sind. Vor dem Einrichten
nachsehen.

### Was sich von außen auslösen lässt

Fehlversuche und verworfene Verbindungen kann jeder im Internet erzeugen. Sie erscheinen deshalb nur als Zahl je Lauf, in einer Zeile der
Ereignisliste, nie im Protokoll. Sie sperren niemanden und ändern die Abwehrstufe nicht. Der Benutzername eines Fehlversuchs wird nicht
gespeichert. Eine erfolgreiche Anmeldung zählt nur, wenn `sshd` selbst (root) sie ins Journal geschrieben hat.

### Weg der Daten

- `deploy/server_ereignisse.py` sammelt und liest dabei nur. Nie ausgegeben werden Befehlszeilen, Schlüssel und Umgebungsvariablen.
- Die Meldung geht über die Standardeingabe in den Container `app-mitarbeiter`. Der Container bekommt keinen Zugriff auf den Server, und
  über das Web ist nichts davon erreichbar. In `daten/` liegt keine Meldung: Dort könnte die Kundenseite sie fälschen. Stehen Angaben über
  den Server im Dokument der Kundenseite (`kundenabwehr/<Tag>`), gelten sie nicht.
- `lib/server-lage.php` prüft jede Zeile gegen eine feste Form. Unzulässige Zeilen werden verworfen und gezählt (Quelle gelb), eine
  unvollständige Meldung wird ganz abgelehnt.
- Der Server merkt sich seinen Stand erst, wenn die Anwendung angenommen hat. Nach einem Release schickt der nächste Lauf zuerst dieselbe
  Meldung noch einmal und holt dann den Rest nach. Jede Meldung trägt eine Kennung (`lauf`): Kam nur die Antwort nicht an, zählt nichts
  doppelt.
- Zeilen mit der Kennung `sudo` kann jedes Konto des Servers ins Journal schreiben. Der Sammler liest daraus nur kurze Zahlen, damit eine
  präparierte Zeile weder den Lauf aufhält noch die Summe verfälscht.
- Fehlt ein Werkzeug, läuft der Rest weiter und die Quelle wird gelb. Ausgangscode und Speichermangel stehen nur in den letzten 256
  Ereignissen von Docker; bei sehr vielen Ereignissen steht der Neustart ohne diese Angaben da.

### Gespeicherte Daten und Datenschutz

- `server-lage` (intern): letzter Zustand und die Netze, aus denen sich Administratoren per SSH angemeldet haben, je mit letztem Tag, ein
  Jahr; dazu einen Tag lang die Adressen mit Fehlversuchen. Ereignisse mit Benutzer und voller Adresse stehen 30 Tage in `abwehr/<Tag>`,
  Vorfälle sechs Monate, dort und im Protokoll. `aus` löscht `server-lage`; Ereignisse und Vorfälle verfallen zu diesen Fristen.
- Betroffen sind nur Personen mit Zugang zum Server. Der Zweck ist die Abwehr von Angriffen. Hat jemand außer dem Inhaber Zugang, gehört
  ein Satz dazu in die Datenschutzhinweise für Mitarbeiter.
- Auf dem Server liegen in `/var/lib/wochenangebot-ereignisse/` (nur root) der Zeiger des Journals, Zählerstände und die letzte Meldung.
- **Rückfall auf die Vorversion:** unbedenklich. Der Timer setzt ohne das Skript still aus. Die Vorversion kennt die neuen Arten
  nicht: In der Ereignisliste des laufenden Tages fallen die Einträge des Servers heraus, Vorfälle und Protokoll bleiben.

### Grenzen

Wer root auf dem Server ist, kann die Meldungen abschalten oder fälschen. Die Karte zeigt dann „keine Meldung“, der Eintrag der ersten
Anmeldung bleibt im Protokoll. Anmeldungen an der Konsole des Anbieters laufen nur dann über SSH, wenn der Anbieter das so gebaut hat.

## 13. Virenprüfung (Dezember 2026)

Auftrag des Inhabers (30.12.2026): ClamAV einbauen. Jede hochgeladene Datei wird geprüft, bevor die Plattform sie speichert (GR-113). Das
betrifft das QM-System, den Container-Import und die Fotos im Hausmeister. Code: `lib/virenpruefung.php`, aufgerufen an einer einzigen
Stelle in `ablage_teil()` (`lib/dateiablage.php`).

### Ergebnis je Datei

| Der Scanner meldet | Folge für den Nutzer | Folge im Sicherheitszentrum |
|---|---|---|
| ohne Fund | Datei gespeichert | keine |
| Schadsoftware | Datei abgelehnt, Meldung mit dem Namen der Schadsoftware | Vorfall mit Datei, Anwendung und Person; E-Mail „Sicherheitsereignisse“; Zahl „Schadsoftware“ im Reiter Abwehr |
| nicht vollständig prüfbar (zu tief verschachtelt, zu viel Inhalt, länger als 45 Sekunden) | Datei abgelehnt mit dem Hinweis, das Archiv zu entpacken | Eintrag im Protokoll |
| keine Antwort | Datei abgelehnt, später erneut versuchen | Vorfall, wenn die Störung eine halbe Stunde dauert |

- Ein Fund sperrt weder die Adresse noch das Konto. Meist hat der Mitarbeiter nur einen verseuchten Anhang weitergegeben.
- Derselbe Versuch mit derselben Datei zählt den Vorfall weiter und schickt keine zweite E-Mail.
- Dateiname und Person stehen im Vorfall, weil der Administrator sonst nicht nachfragen kann.

### Störung

Dauert eine Störung länger, nimmt ein Administrator unter **Einstellungen & Vorlagen → Virenprüfung** den Haken „Dateien nur nach der
Virenprüfung speichern“ heraus. Dateien werden dann während der Störung ungeprüft gespeichert, jede mit einem Eintrag im Protokoll. Antwortet
der Scanner, prüft er weiter und lehnt Funde ab. Nach der Störung den Haken wieder setzen.

**Prüfen:** System → „Virenprüfung testen“. Der Test schickt die Testdatei EICAR, die jeder Virenscanner erkennt und die nichts tut.

Die Überwachung (`viren_ueberwachen`) schaut höchstens alle zehn Minuten nach, solange Mitarbeiter angemeldet sind. Sie meldet auch
Signaturen, die älter als vier Tage sind.

### Dienste auf dem Server

| Dienst | Aufgabe | Netz |
|---|---|---|
| `virenscanner` | `clamd` nimmt Dateien an und antwortet mit dem Ergebnis | nur mit `app-mitarbeiter`, kein Internet |
| `virensignaturen` | `freshclam` holt alle zwei Stunden neue Signaturen | nur Internet, sieht keine Datei |

Der Scanner öffnet fremde Dateien und ist deshalb selbst ein Angriffsziel. Er läuft ohne root und ohne Sonderrechte, sein Dateisystem ist nur
lesbar, und er sieht weder den Datenordner noch Geheimnisse. Die Anwendung schickt ihm die Datei über das Netzwerk. Einstellungen:
`deploy/virenpruefung/`.

- **Speicher:** rund 1 GB für die Signaturen, beim Wechsel kurz das Doppelte. Grenze 5 GB (`VIREN_SPEICHER` in `.env`), 3 Kerne (`VIREN_CPUS`).
- **Dauer:** gewöhnliche Dateien unter einer Sekunde, ein Video mit 250 MB rund 25 Sekunden (gemessen auf 2 Kernen).
- **Erster Start:** Der Scanner wartet, bis die Signaturen da sind (rund 110 MB). Solange lässt sich nichts hochladen.

### Grenzen

- Mit Kennwort geschützte Dateien kann der Scanner nicht lesen. Sie gelten als ohne Fund.
- Geprüft wird beim Hochladen. Dateien, die vorher schon in der Ablage lagen, sind nicht geprüft.
- ClamAV erkennt nicht jede Schadsoftware. Der Virenschutz auf den Rechnern bleibt nötig.
- Andere Wege speichern keine Dateien: Importe liest der Browser und schickt nur die Werte.

**Rückfall auf die Vorversion:** unbedenklich, keine Datenänderung. Beide Dienste laufen dann ungenutzt weiter; `docker compose up -d
--remove-orphans` entfernt sie.
