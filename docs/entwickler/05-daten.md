# 5 · Daten und Speicher-Dokumente

Dieses Kapitel erklärt, wo die Daten liegen, wie die wichtigsten Dokumente aufgebaut sind und welche Regeln beim Ändern
eines Datenformats gelten. Die Funktionen der Speicherschicht beschreibt [Kapitel 3.5](03-server.md#35-speicherschicht-appapistoragephp);
die vollständige Liste aller Dokumente mit Eigentümer, Schutzstufe, Lesern und Schreibern steht in
[referenz/daten.md](referenz/daten.md) (erzeugt aus `regeln/datenverantwortung.toml`).

Alle Beispiele unten verwenden erfundene Testwerte. Echte Daten gehören nie ins Repository (GR-007); Testdaten nur aus
`tests/fixtures/`.

## 5.1 Speicherarten

Der Server kennt nur **Dokumente**: einen Namen und einen JSON-Wert. Wo sie liegen, entscheidet `store_mode()` einmal je
Anfrage:

| Speicherart | Erkennung | Ablage |
| --- | --- | --- |
| Dateien (Standard) | keine Datei `.sqlite-active` | je Dokument `daten/<name>.php` (im Container `/var/www/html/data`), Inhalt: Sperrzeile `<?php http_response_code(404); exit; ?>` + JSON; Unterordner für Namen mit `/` (z. B. `daten/protokoll/2026-01.php`) |
| SQLite | `daten/.sqlite-active` vorhanden | `daten/.sqlite/store.sqlite`, Tabelle `documents(name, payload, mtime)`, Schema `user_version = 1` |

Auch bei SQLite bleiben vier **Seitendateien** Dateien (`STORE_SIDECARS`, gleiche Liste `SIDECARS` in `deploy/datenbank.py`):
`mail-schluessel` (Schlüssel des Postfach-Passworts), `sicherung`, `sicherung-extern` und `deployment` (Statusdateien der Skripte). Außerhalb der Speicherschicht liegen die
Länder- und Ortsdatenbank (`geo/`) und die **Dateiablage** (`daten/dateien/`, `lib/dateiablage.php`): hochgeladene Dateien
der Module als `<bereich>/<xx>/<id>.bin` – in beiden Speicherarten im Dateisystem, nie als `*.php` (die Werkzeuge für
Sicherungsprüfung und Umschalten behandeln nur `*.php` als Dokumente); unvollständige Uploads unter `dateien/.teile/*.tmp`
(nicht gesichert, beim nächsten Upload nach 24 h entfernt). Platzreserve: ein Upload beginnt nur, wenn nach ihm und nach allem, was die
offenen Uploads noch schreiben werden (`groesse` − `empfangen` ihrer Metadaten), `ABLAGE_RESERVE` (5 GB) frei bleibt – geprüft und gebucht
beim ersten Teil unter einer Sperre auf den Ordner `.teile`; je Nutzer höchstens `ABLAGE_OFFEN_JE_NUTZER` (10) unvollständige Uploads, der
am längsten ruhende darüber wird verworfen (fertige, noch nicht übernommene Uploads zählen nicht). Die Metadaten (Name, Größe, SHA-256, wer, wann) stehen im Dokument des Moduls.

**Verweis auf eine Datei der Ablage** (Vertrag mit der Sicherung, `deploy/dateien_sichern.py`): ein Eintrag
`{"id": <Kennung>, "groesse": <Bytes>, "sha256": <64 Hex>}` an beliebiger Stelle eines Dokuments, so wie ihn
`ablage_teil`, `ablage_ablegen` und `ablage_kopieren` zurückgeben. Einzige Ausnahme ist die Rohfassung einer QS-Vorlage
`{"roh": <Kennung>, "sha256Roh": <64 Hex>}` ohne Größe (`module/qs/vorlagen.php`). Die Sicherung erkennt Verweise nur an
dieser Form; ein neues Modul, das Dateien anders referenziert, wird nicht gegen die Sicherung geprüft.

Die SQLite-Ablage übernimmt die Dokumente **unverändert** als JSON – es gibt keine Tabellen je Kunde oder Artikel. Für den
Code ist die Speicherart daher unsichtbar; jede Änderung muss in beiden Arten funktionieren (die E2E-Suite läuft in
beiden, lokal mit `WA_TEST_STORAGE=sqlite`).

**Umschalten** (nur Betreiber, im Wartungsfenster, mit Freigabe): `sh deploy/datenbank-umschalten.sh migrate` bzw.
`rollback`; prüfen mit `python3 deploy/datenbank.py check daten`. Ablauf, Grenzen und Rückfall:
[datenbank.md](../datenbank.md). Nie nur den Marker löschen oder alte Dateien über die Datenbank kopieren.

**Sicherung** (`deploy/sichern.sh`): täglich über einen eigenen systemd-Timer (`deploy/sicherung-einrichten.sh`; ohne
Timer ruft `aktualisieren.sh` sie höchstens einmal am Tag auf; sofort: `--jetzt`) unter `sicherungen/` im Projektordner,
nur für root lesbar; Aufbewahrung nach Zeit ([08-betrieb.md](08-betrieb.md#sicherung)). Jede Sicherung wird probeweise entpackt und geprüft; bei SQLite
über die Backup-API (konsistenter Schnappschuss). Nicht gesichert wird `mail-schluessel` – nach einer Wiederherstellung
auf neuem Server das Postfach-Passwort neu eingeben. Läuft Keycloak, wird dessen Datenbank zusätzlich gesichert. Status
im Dokument `sicherung` (Anzeige unter „Sicherheit“). Für die Dateiablage steht dort das Objekt
`"ablage": {"anzahl", "groesse", "neu", "staende", "belegt", "fehlend", "zustand"}` (Dateien und Bytes des neuesten Stands,
davon nur in ihm gespeicherte Bytes, Zahl der Stände, Bytes aller Stände, in der Ablage fehlende Dateien, `ok`/`warnung`/
`kritisch`) bzw. `null` ohne Werkzeug. `ok` mit nicht leerer `meldung` heißt: gesichert, aber mit Warnung; `zustand`
`kritisch`: gesichert, aber viele Dateien fehlen in der Ablage. Die Dateiablage steht nicht im Archiv, sondern je Lauf als Stand
`sicherungen/dateien/<Zeit>/` mit festen Verweisen auf den vorigen Stand (`deploy/dateien_sichern.py`); Prüfung, Platz und
Ausweg: [08-betrieb.md](08-betrieb.md#sicherung). Wiederherstellung: [`docs/datenbank.md`](../datenbank.md#sicherung-und-wiederherstellung).

## 5.2 Formate nur erweitern (GR-006)

> Code muss bestehende Daten weiter lesen können, damit ein Rückfall auf die Vorversion keine Daten beschädigt.
> Unverträgliche Änderungen brauchen eine eigene Migration mit Freigabe. (`regeln/katalog.toml`, GR-006)

Ein Release kann jederzeit auf die Vorversion zurückfallen (automatisch, wenn der Healthcheck scheitert). Dann liest
**alter Code neue Daten** und **neuer Code alte Daten**. Daraus folgen die Muster, die der Code durchgehend verwendet:

**1. Neue Felder sind optional und fehlen, solange sie leer sind.** `user_save` schreibt `vorname`, `nachname`,
`email`, `rollen`, `grant`, `deny`, `twofaPflicht` nur, wenn sie einen Wert haben; `clean_model` schreibt `nameRaw`,
`cell`, `variants`, `sale`, `namen`, `gruppen` nur bei Bedarf; `clean_master` ebenso `vkGruppe`, `gtin`, `nameWawi` und `namen`:

```php
if ($vk !== '') $e['vkGruppe'] = $vk;
if ($gtin !== '') $e['gtin'] = $gtin;
```

**2. Lesen mit Standardwert.** Fehlt ein Feld, gilt das bisherige Verhalten:

```php
// lib/nutzer.php – Mitarbeiter ohne Anmeldung; fehlt das Feld, hat der Mitarbeiter einen Zugang (ältere Daten)
function nutzer_hat_zugang(array $u): bool { return ($u['zugang'] ?? true) !== false; }
// lib/sicherheit.php – gespeicherte Einstellungen über die Standardwerte legen
if ($SEC === null) $SEC = array_merge(SEC_DEFAULTS, store_read('sicherheit') ?? []);
// lib/angebote.php – Wochenangebot öffentlich, solange nichts anderes gespeichert ist
function std_public(): bool { $d = offers_load(); return !array_key_exists('stdPublic', $d) || !empty($d['stdPublic']); }
```

Weitere Fälle: `mailAngebot` beim Kunden (fehlt = Wochenangebot per E-Mail an), `copy` in `order_settings()`,
`fw()` mit `FW_DEFAULTS`, `hr_person_norm` (Arbeitstage Mo–Fr, `aktiv` an), `crm_blatt` mit `crm_standard`.

**3. Fehlt ein Feld in der Anfrage, bleibt der gespeicherte Wert.** Eine ältere Oberfläche (Browser mit altem Skript
nach einem Release) darf keine neuen Felder löschen:

```php
// lib/sicherheit.php, sec_clean
'pwLeak' => array_key_exists('pwLeak', $b) ? !empty($b['pwLeak']) : !empty($old['pwLeak']),   // ältere Oberfläche ohne Feld: unverändert
```

Ebenso `bestaetigungAus` (Sicherheit), `twofaPflicht` und `grant`/`deny` (`user_save`), `gruppen` (`offers_save`).

**4. Alte Fassung bekommt nie mehr Rechte.** Mehrere Rollen je Mitarbeiter stehen in `role` (Hauptrolle, kennt jede
Fassung) plus optional `rollen`. Als Hauptrolle wählt `user_save` bevorzugt eine Standardrolle:

```php
// Hauptrolle bevorzugt eine Standardrolle: ältere Fassungen (Rückfall) kennen nur diese – nie mehr Rechte als hier
$std = array_values(array_intersect($liste, PERM_ROLES));
$role = $std[0] ?? $liste[0];
```

Das Dokument `rechte` merkt sich in `bekannt` den Rechtekatalog beim Speichern; später hinzugekommene Rechte erhalten die
Standardrollen mit ihrem Standardwert (`rights_roles`), Dokumente ohne `bekannt` gelten als Stand `PERMS`.

**5. Unbekannte Felder erhalten.** `hr_person_norm` hängt nicht erkannte Felder wieder an
(`+ array_diff_key($p, …)`), `crm_kunde_save` schreibt `array_merge($alt, $neu, …)`. So überlebt ein Feld einer neueren
Fassung das Speichern durch eine ältere.

> **Kundensatz:** `kunde_save` (`aktionen/kundenverwaltung.php`) baut den Kundensatz aus `CUSTOMER_FIELDS` neu auf und
> hängt danach alle übrigen Felder des alten Satzes wieder an (`$row += array_diff_key($old, …)`) – so bleiben z. B. die
> Daten der Warenwirtschaft (`wawi`) beim Speichern im Dialog erhalten. Felder aus `CUSTOMER_FIELDS`, die die Anfrage
> nicht enthält, bleiben unverändert.

**6. Typen stabil halten.** JSON-Schlüssel wie `"24"` kommen in PHP als Zahl an; `clean_variants` wandelt sie
zurück (`$oid = (string)$oid`), sonst gingen Kundenpreise älterer Angebote mit Zahlen-ID verloren.

**7. Altformate beim Lesen übernehmen.** `users_load()` übernimmt das frühere Dokument `admin` (ein Passwort) einmalig
unter Sperre als Nutzer „admin“ ins Dokument `nutzer` und löscht `admin`.

Hell/Dunkel: optionales Feld `theme` (`'light'` | `'dark'`; fehlt = wie das Gerät) am Mitarbeiter, gesetzt über die
Aktion `theme_save` (nur der eigene Datensatz), ausgeliefert im Status (`user.theme`); jede Seite übernimmt es mit
`STAFL_THEME.konto` (`app/assets/theme.js`), der Browser merkt es sich zusätzlich unter `wochenangebot.theme`.
Gesetzt wird es nur noch zusammen mit dem Design (Fenster „Design wählen“: „Standard“ = hell, „Nacht“ = dunkel).
Design des Kontos: optionales Feld `design` (eine Kennung aus `KONTO_DESIGNS`, `lib/sitzung.php`; fehlt = Standard bzw.
Nacht), Status `user.design`; ein unbekannter Wert gilt als Standard und bleibt gespeichert (Rückfall, GR-006).
Über dieselbe Aktion: `darstellung` (`'einfach'` | `'effekte'`; fehlt = automatisch) und `leiste` (`'fest'`; fehlt =
schmal, klappt bei Bedarf auf – Pin der Seitenleiste, `rahmen.js`, seit 10.11.2026). Alle drei Felder sind optional;
ältere Versionen ignorieren sie.

**Wann ist eine Migration nötig?** Wenn alter Code die neuen Daten nicht mehr richtig lesen kann: Feld umbenennen oder
Typ ändern, Bedeutung eines Werts ändern, Dokument aufteilen oder zusammenlegen, Pflichtfeld einführen. Dann gilt:

- eigener PR mit Abschnitt „Koordination“ (Speicherschicht ist koordinationspflichtig), Freigabe des Inhabers;
- Migrations- **und** Rückfallweg beschreiben und testen (Vorbild: `deploy/datenbank-umschalten.sh` mit `migrate` und
  `rollback`, Tests `tests/deploy/test_datenbank.py`);
- die Regel nennt als Tests die E2E-Gruppe `storage` und `tests/deploy/test_datenbank.py`.

Besser ist fast immer: neues optionales Feld ergänzen, altes weiter schreiben, bis kein unterstützter Stand es mehr braucht.

## 5.3 Dokumente im Einzelnen

Die Felder sind aus den Prüf- und Schreibfunktionen ermittelt; `?` = optional (fehlt, wenn leer).

### Plattformkern

**`nutzer`** (geheim, `lib/nutzer.php`): `{"users": [ … ]}`.

```json
{"users": [{
  "id": "u0123456789ab", "username": "max-muster", "name": "Max Muster", "vorname": "Max", "nachname": "Muster",
  "email": "max@example.invalid", "role": "editor", "rollen": ["r0a1b2c3d"], "active": true,
  "hash": "<password_hash>", "mustChange": false, "sv": 3,
  "created": "2026-01-05T08:00:00Z", "createdBy": "admin", "lastLogin": null, "changed": "2026-01-06T09:00:00Z",
  "grant": ["kunden.sehen"], "deny": ["bestand.einkaufspreise"], "twofaPflicht": true
}]}
```

| Feld | Bedeutung |
| --- | --- |
| `role` | Hauptrolle: `viewer`, `editor`, `admin` oder eigene Rolle `r<8 hex>` |
| `rollen?` | weitere Rollen (nie `admin`), Rechte addieren sich |
| `zugang?` | nur `false` = Mitarbeiter ohne Anmeldung (z. B. Lager, Zeiterfassung); dann immer `active: false` |
| `sv` | Sitzungsversion; Erhöhen beendet alle Sitzungen (Passwort, zweiter Faktor, Passkeys) |
| `grant?`, `deny?` | Rechte-Ausnahmen je Nutzer; `deny` hat Vorrang |
| `totp?`, `totpLast?`, `recovery?` | Authenticator-App (Geheimnis, letzter Zeitschritt, Hashes der Wiederherstellungscodes) |
| `passkeys?`, `geraete?` | Passkeys (WebAuthn), vertraute Geräte (`{h, name, seit, zuletzt, f}`, höchstens 10) |
| `failCount?`, `failAt?`, `lockedUntil?`, `lockTries?` | Fehlversuche und Sperre |
| `confirmFailures?`, `confirmSeen?`, `confirmUntil?` | Bremse der Passwortbestätigung |
| `mailInfo?` | letzte E-Mail mit Zugangsdaten `{t, to, by, ok, mitPasswort}` |
| `oidcSub?` | Verknüpfung mit Keycloak (unveränderliche Kennung `sub`) |
| `mustChange`, `mustChangeGrund?` | Passwortwechsel erzwungen |

Nie in Antworten: `hash`, `totp`, `recovery`, Passkey-Schlüssel. Nach außen geht nur `user_public()`.

**`rechte`**: Rechte der Standardrollen.
`{"roles": {"viewer": ["preisverlauf.sehen", …], "editor": [ … ]}, "bekannt": [ …Katalog… ], "updatedAt": "…", "updatedBy": "…"}`.
Ohne Dokument gelten die Standardwerte des Rechtekatalogs (`d` in `PERMS`, Modulzugang für beide Standardrollen). Rechte im Einzelnen: [referenz/rechte.md](referenz/rechte.md).

**`rollen`**: eigene Rollen und Namen der Standardrollen.

```json
{"eigene": {"r0a1b2c3d": {"name": "Vertrieb", "beschreibung": "…", "rechte": ["kunden.sehen", "crm.sehen"],
                          "erstellt": "…", "von": "…", "geaendert": "…", "geaendertVon": "…"}},
 "namen": {"viewer": "Lager", "editor": "Büro"}}
```

**`sitzungen`** (geheim): Sitzungsregister der Mitarbeiter, Schlüssel = Register-ID (24 Hex-Zeichen, in
`$_SESSION['sid']`). `{"<sid>": {"uid": "u…", "ip": "…", "ua": "…", "created": "…", "seen": 1767600000}}`. Veraltete
Einträge (älter als `idleMinutes`) entfernt `sess_prune`. Eine Sitzung gilt nur, solange sie hier steht – so können
Administratoren Sitzungen beenden. Kunden haben ein eigenes Register `kundensitzungen`.

**`sicherheit`**: Sicherheitseinstellungen, gelesen über `sec()` mit `SEC_DEFAULTS`: `twofa` (`off`, `admins`,
`all`), `pwMin`, `pwComplex`, `pwLeak`, `idleMinutes`, `ipEnabled`, `adminIps`, `lockAfter`, `lockMinutes`,
`geoEnabled`, `geoMode` (`block`/`allow`), `geoCountries`, `geoScope` (`admin`/`all`), `bestaetigungAus`,
`bestaetigungMinuten`, `virenPflicht` (Dateien nur nach der Virenprüfung speichern, GR-113). Geschrieben nur über `sec_clean` (schützt u. a. vor Selbstaussperrung).

**`module`**: Laufzeitzustand je Oberfläche (`lib/module.php`):

```json
{"wartung":  {"hr.intern": {"active": true, "grund": "Umbau", "message": "…", "until": "2026-01-05T18:00",
                            "ab": null, "since": "…", "by": "…", "changed": "…"}},
 "freigabe": {"rewe.intern": {"wert": "test", "grund": "…", "von": "…", "t": "…"}},
 "tester":   {"rewe.intern": ["u0123456789ab"]},
 "verlauf":  [{"t": "…", "wer": "…", "bereich": "hr.intern", "alt": "normal", "neu": "wartung", "grund": "…", "ab": null, "bis": "…"}]}
```

`freigabe` gilt nur innerhalb von `MODUL_FREIGABE_ERLAUBT` aus dem Register, sonst der Registerwert; `verlauf` hält die
letzten 100 Änderungen. Die Wartung der Kundenseite (`angebot.kunden`) steht weiter im Dokument **`wartung`**:
`{"active": true, "message": "…", "until": "…", "since": "…", "by": "…", "changed": "…"}`.

**`protokoll/<JJJJ-MM>`**: Liste der Einträge eines Monats (UTC), nur anhängen; Aufbau in
[Kapitel 3.7](03-server.md#37-protokoll-audit). Änderungen `d` haben die Form
`{"k": "<Schlüssel>", "code": "…", "name": "…", "f": "<Feld>", "from": "…", "to": "…"}`.
Das Modul Versand (seit 13.11.2026) hat keine eigenen Dokumente: sein Verlauf liest über `protokoll_monat()` die Vorgänge
`publish` und `mail` (Schlüssel `…|woche`, `…|restposten`) der letzten Monate (höchstens `PROTOKOLL_MONATE`) und gibt nur Zeitpunkt,
Mitarbeiter, Art und Anzahl aus – nie Firmen oder Adressen aus den Einzelheiten.

Weitere Dokumente des Kerns (Firewall, Mailversand, Benachrichtigungen, Integrität …): [referenz/daten.md](referenz/daten.md).

### Angebot

**`entwurf`** und **`angebot`**: das Datenmodell aus `clean_model()` (`lib/angebote.php`). Der Entwurf trägt zusätzlich
`savedAt`, `savedBy`, `rev`; das veröffentlichte Angebot `publishedAt` (streng steigend mit Millisekunden,
`JJJJ-MM-TTThh:mm:ss.mmmZ`; ältere Stände ohne Millisekunden bleiben gültig – verglichen wird nur auf Gleichheit).
`meta.week` ist eine ISO-Kalenderwoche: KW 53 nur in Jahren mit 53 Wochen (`kw_gueltig`); der Entwurf behält eine
ungültige Angabe, Veröffentlichen lehnt sie ab. Wechselt die KW im Editor über Silvester (53 → 1 oder zurück), geht das
Jahr mit. Liegt die Woche des Entwurfs vor der veröffentlichten, antwortet `versand_veroeffentlichen` mit 409
`woche_zurueck`; erst mit `frueher: true` (Knopf „Trotzdem veröffentlichen“) geht sie online. Jede Veröffentlichung legt das vorige Angebot
als `versionen/<JJJJMMTT-hhmmss>-<hex>` ab (höchstens `keep_versions`) und den Preisverlauf `historie/<id>`.
Der Preisverlauf führt **keine Kundenpreise** (`variants`) – nur Artikel, Gruppe, Kategorie und den Wochenpreis
(`history_from_model`, dieselbe Form wie `clean_history_items()` auf dem Importweg; GR-002). Gelesen wird er nur über
`history_week()`, das `variants` aus vor dem 15.11.2026 gespeicherten Wochen herausfiltert – alte Dateien bleiben
unverändert lesbar (GR-006), eine Migration gibt es nicht. Hat ein Administrator eine Woche aus dem Preisverlauf entfernt
(`historie_geloescht`), nimmt eine Veröffentlichung derselben KW sie nur wieder auf, wenn der Veröffentlichende
`preisverlauf.bearbeiten` hat. Die Entscheidung „entfernt“ liegt dafür ganz unter der Sperre von `historie_geloescht`:
`history_delete` löscht das Wochendokument **und** schreibt den Grabstein darin, und `history_backfill()` – das jede
lesende Preisverlauf-Aktion aufruft – liest vorhandene Wochen und Grabsteine unter derselben Sperre erneut, bevor es eine
Woche aus `versionen/*` nachträgt. Sonst legte eine gewöhnliche Leseanfrage eine gerade entfernte Woche wieder an
(Sicherheitsaudit run-3). Die Vorauswahl (`versionen/*`, `angebot` lesen) läuft weiter ohne Sperre, und ohne wirklichen
Nachtrag wird gar nicht gesperrt – im SQLite-Betrieb ist jede Sperre eine Schreibtransaktion des Bereichs.
Dazu die **Wochenablage** `angebot-woche/<JJJJ-WW>` (Inhaber 13.11.2026, „je KW dauerhaft“; `module/angebot/wochen.php`):
der neue Stand je KW, ersetzt den Stand derselben KW, ohne Grenze und ohne automatisches Löschen, intern (nie auf der
Kundenseite). Die Angebotsdefinitionen enthalten nie Kundengruppen (`gruppen`, `sonderGruppen`); bei Sonderangeboten `art`
und `gueltig`, damit frühere Wochen deren damalige Gültigkeit zeigen, bei Unterangeboten die veröffentlichte Regel (`unterangebotVeroeffentlicht`), damit sie
den damaligen Aufschlag zeigen; die damalige Basis gibt `angebot_woche_damals` als `basisDef` mit. Wird eine Version wegen `keep_versions` gelöscht, wird sie vorher abgelegt, falls ihre KW dort noch keinen
neueren Stand hat (`quelle: "version"`, `angebote: null` – Definitionen unbekannt). Ältere Fassungen ignorieren das Dokument.

```json
{"format": 1, "woche": "2026-43", "stand": "<publishedAt>", "abgelegt": "<Zeitpunkt>", "quelle": "veroeffentlichung|version",
 "angebote": [{"id": "edeka", "name": "Wochenangebot Edeka", "fallback": "standard|hidden", "art?": "sonder", "gueltig?": {…}}] | null,
 "modell": {…veröffentlichtes Angebot…}}
```

**Preisänderung zur Vorwoche** (seit 20.11.2026, `angebot_vorwoche_stempeln` in `module/angebot/vorwoche.php`): Jede
Veröffentlichung schreibt die Preise der KW davor als Schnappschuss ins veröffentlichte Angebot – die Kundenseite kann die
Wochenablage nach der Datentrennung nicht lesen. Zwei optionale Felder (ältere Fassungen ignorieren sie; ein Artikelfeld
verlässt `offer_resolve` wegen der Positivliste `ARTIKEL_FELDER_AUSGELIEFERT` auch dort nie; `clean_model` verwirft beide, sie
wandern also nicht in den Entwurf): `meta.vorwoche = {"kw": 43, "jahr": 2026, "angebote": ["edeka", …]}` (fehlt ohne
Vorwoche; `angebote` = die beim Stempeln aufgelösten Kundenangebote – ein später angelegtes hat keinen Vergleich, statt auf die
Preise des Wochenangebots zurückzufallen) und je Artikel `"vorwoche": {"std": 17.95 | null, "<Angebot>": 20.0 | null | false}` –
`std` gilt für jedes Angebot ohne eigenen Eintrag, ein Kundenangebot steht nur da, wo es abweicht; `null` = damals ohne Preis,
`false` bzw. fehlender Eintrag = damals nicht im Angebot (neu). Zuordnung zur Vorwoche über Art.-Nr., Bezeichnung und Gruppe
(Artikel-IDs aus dem Excel-Import sind Zellpositionen), vom genauesten zum gröbsten Schlüssel; ein Schlüssel zählt nur, wenn er
in Vorwoche und aktuellem Angebot je genau einmal vorkommt. Ausgeliefert wird nur `angebot_vorwoche()` =
`{kw, jahr, stufen, aenderungen: {Artikel-ID: {art: "neu"} | {art: "guenstiger"|"teurer", d, alt, p, stufe}}}` des angefragten
Angebots (GR-002); unveränderte Artikel fehlen. `d` und `alt` auf Cent wie angezeigt und bestellt (gespeichert sind bis zu 4
Nachkommastellen: 4,245 → 4,2549 ist keine Änderung, 4,254 → 4,256 ist ▲ 0,01). `p` = Veränderung in Prozent des Vorwochenpreises (1 Nachkommastelle, mit
Vorzeichen), `stufe` 1–3 für die Neigung des Pfeils (Darstellung „nur Pfeil“): unter 2 % → 1, ab 2 % → 2, ab 5 % → 3, gerechnet
am ungerundeten Wert (1,96 % ist Stufe 1, angezeigt als 2,0 %); die Grenzen stehen nur in `ANGEBOT_VORWOCHE_STUFEN` und gehen als `stufen` mit (Legende). Nichts davon wird
gespeichert – beides rechnet `angebot_vorwoche()` bei jeder Anfrage.
**Nicht verglichen** werden Zusatzpreise (nur der Hauptpreis), Artikel ohne Preis oder „auf Anfrage“ in einer der beiden Wochen
(auch der Wechsel von „auf Anfrage“ zu einem Preis bekommt keinen Hinweis) und Einzelangebote. Verglichen wird immer mit der
direkten Vorwoche: wurde sie ausgelassen (kein veröffentlichter Stand dieser KW), gibt es keinen Vergleich – auch nicht mit der
KW davor. Scheitert der Vergleich beim Veröffentlichen, wird ohne ihn veröffentlicht (Eintrag im PHP-Fehlerprotokoll).

```json
{"meta": {"week": 2, "year": 2026, "notice": "", "title?": "…", "source?": "…", "sheetName?": "…",
          "werbung?": {"std": {"titel": "Aktion der Woche", "text?": "…", "artikel": [{"id": "i1", "text?": "Top-Preis"}],
                               "weitere?": [{"titel": "Zweite Aktion", "artikel": [{"id": "i2"}]}]}}},
 "sections": ["Frischfleisch"],
 "groups": [{"id": "g1", "name": "Rind", "section": "Frischfleisch", "vk?": "1600"}],
 "items": [{
   "id": "i1", "code": "1001", "name": "Testartikel Rinderhüfte", "category": "Rind", "origin": "DE",
   "condition": "frisch", "groupId": "g1",
   "price": {"status": "value", "value": 12.5}, "altPrices": [],
   "variants": {"kunde-a": {"status": "value", "value": 11.9, "alt?": [{"status": "value", "value": 13.5, "label": "Flugware"}]}, "std": {"status": "hidden"}},
   "sale": {"value": 9.9, "offers": {"kunde-a": {"status": "none"}, "kunde-b": {"status": "mark"}}, "since": "…"},
   "stellen?": {"kunde-a": 2}
 }]}
```

| Feld | Werte |
| --- | --- |
| `category` | `CATEGORIES`: Rind, Kalb, Schwein, Lamm & Schaf, Geflügel, Knochen, Sonstiges (unbekannt → Sonstiges) |
| `condition` | `CONDITIONS`: frisch, gefroren, frisch-gefroren, dry-aged, unbekannt |
| `price`, `altPrices[]` | `{status: value|request|none, value?, raw?, label?}`, `value` 0 bis unter 100 000, 4 Nachkommastellen; höchstens 5 Zusatzpreise |
| `variants?` | Einträge je Angebots-ID: `{status: value|request|hidden, value?, carried?, alt?}`; unter `std` nur `{status: hidden}` = nicht im Wochenangebot; in Angeboten mit eigener Artikelliste macht ein Eintrag `value`/`request` den Artikel zum Teil des Angebots, in Angeboten, die dem Wochenangebot folgen, blendet `hidden` ihn aus; Schlüssel gelöschter Angebote fallen weg. `alt?` (seit 19.11.2026, jedes Angebot für sich): Zusatzpreise nur dieses Angebots, Aufbau und Grenzen wie `altPrices` (höchstens 5, `clean_price`), nur bei `value`/`request`; `offer_resolve` liefert sie im Kundenangebot als `altPrices` (die des Wochenangebots nie). Ein neuer Preis desselben Angebots (Zeile, Preisimport) behält sie; Bestellwünsche rechnen weiter nur mit `price` (GR-004). Rückfall: siehe unten |
| `sale?` | Empfehlung (bis 11/2026 „Sonderpreis“): Grundwert `value` (Empfehlungspreis = Sonderposten „solange der Vorrat reicht“) oder `mark: true` (ohne Preisänderung, nur hervorheben); je Angebot abweichend `{value}`, `{status: mark}` oder `{status: none}`. `offer_resolve` liefert mit Preis `sale: true` und `regular` (ohne Bestand ausgeblendet), ohne Preis `empfehlung: true` (Preis und Sichtbarkeit unverändert). Ältere Fassungen verwerfen Einträge ohne `value` |
| `cell?`, `nameRaw?` | Zelladresse und Originaltext der Excel-Datei (intern) |
| `namen?` | Eigene Bezeichnung je Kundenangebot: `{<Angebots-ID>: Text ≤ 200}`; fehlt ein Eintrag, gilt `name` (Basiswert, zugleich die Bezeichnung im Wochenangebot – unter `std` gibt es keinen Eintrag); leere Texte und Schlüssel gelöschter Angebote fallen weg (`angebotsnamen_clean`); `offer_resolve` setzt `name` des jeweiligen Angebots und entfernt das Feld; ältere Fassungen verwerfen das Feld (dann gilt überall wieder `name`) |
| `gruppen?` | Eigene Angebotsgruppe je Kundenangebot (Inhaber 17.11.2026): `{<Angebots-ID>: <Gruppen-ID>}`; fehlt ein Eintrag, gilt `groupId` (Basiswert, zugleich die Gruppe im Wochenangebot – unter `std` gibt es keinen Eintrag). Seit 19.11.2026 (jedes Angebot für sich) gehört jede Gruppe im Editor genau einem eigenständigen Angebot (Wochenangebot samt Angeboten, die ihm folgen, oder ein Angebot mit eigener Artikelliste): vor einer Änderung an einer Gruppe (Name, Bereich, `vk`, Reihenfolge) trennt `gruppenTrennen` (admin.js) gemeinsam genutzte Gruppen – das Wochenangebot bzw. das erste Angebot behält das Original, jedes andere bekommt eine Kopie (neue ID, gleiche Felder) direkt hinter dem Original in `groups`, seine Artikel zeigen über `gruppen` darauf. Kein neues Feld; ältere Fassungen sehen die Kopien als gewöhnliche Gruppen. `clean_model` behält nur Einträge bestehender Kundenangebote mit vorhandener Gruppe, die vom Basiswert abweichen; eine Gruppe, die nur so benutzt wird, bleibt beim Veröffentlichen im Modell. `offer_resolve` setzt `groupId` des jeweiligen Angebots, entfernt das Feld und liefert je Angebot nur Gruppen mit ausgelieferten Artikeln – das Wochenangebot bekommt keine leere Überschrift. Die Reihenfolge innerhalb der Gruppe ordnet `stellen` (unten). Nicht zu verwechseln mit `gruppen` (Kundengruppen) der Angebotsdefinition in `angebote`. Ältere Fassungen verwerfen das Feld (dann gilt überall wieder `groupId`) Rückfall auf eine Fassung vor dem 17.11.2026: `gruppen` wird verworfen, Kundenangebote zeigen dann wieder die Basisgruppen (umbenannte Kopien sind dort nicht sichtbar) – nichts wird beschädigt. |
| `meta.werbung?` | Werbung je Angebots-ID (`std` oder Kundenangebot): `titel` (≤ 80 Zeichen), `text?` (≤ 240), `artikel` = höchstens 12 Artikel-IDs in Reihenfolge mit `text?` (Hinweis, ≤ 40), `weitere?` = eine zweite Werbung im selben Aufbau (höchstens zwei je Angebot, `WERBUNG_BLOECKE`; ältere Fassungen lesen nur die erste); unbekannte Angebote/Artikel und doppelte fallen weg, leere Werbungen ebenso – die nächste rückt nach (`clean_werbung`), keine Übernahme durch Angebote, die dem Wochenangebot folgen; `offer_resolve` liefert nur den Eintrag des jeweiligen Angebots und nur ausgelieferte Artikel (`meta.werbung = {titel, text?, artikel, weitere?}`); ältere Fassungen verwerfen das Feld |
| `stellen?` | Reihenfolge der Artikel je Angebot (Inhaber 19.11.2026): `{<Angebots-ID>: Stelle}`, ganze Zahl 0 bis 999 999, nur für Angebote mit eigener Artikelliste (`fallback: hidden`, auch Sonderangebote) und nur, wenn der Artikel dort steht (`variants[oid]` nicht `hidden`) – alles andere verwirft `angebotsstellen_clean`. Im Angebot stehen Artikel mit Stelle nach ihr, solche ohne (z. B. vom Server aufgenommen: Preisimport, Kopie aus dem Wochenangebot) dahinter in ihrer gemeinsamen Reihenfolge; je Gruppe ordnet danach die Kundenseite. Eine Regel, zwei Umsetzungen: `OfferCore.angebotsFolge` (Editor) und `angebot_reihe` (Server). Der Editor gibt jedem Artikel eines solchen Angebots eine Stelle (`stellenErgaenzen` beim Laden der Angebote und in `changed()`, fehlende hinter den bisherigen – die Reihenfolge ändert sich dadurch nie); so hängt kein Kundenangebot an der Stelle in `items`, die nur das Wochenangebot und Angebote, die ihm folgen, ordnet (auch nicht beim Ordnen nach Angebotskategorien). Änderungsliste, Protokoll und Versand vergleichen nur die aufgelöste Reihenfolge, nie das Rohfeld. Das Wochenangebot und Angebote, die ihm folgen, haben keine Stellen |
| Gruppe `vk?` | VK-Gruppe (Stammdaten), aus der „Artikel hinzufügen“ die Angebotsgruppe wählt; `^[0-9A-Za-z._-]{1,10}$`, intern (`offer_resolve` entfernt sie); ältere Fassungen verwerfen das Feld |

**Rückfall auf eine Fassung vor `stellen` und `variants[].alt` (GR-006):** Ausgeliefert wird nichts davon – beide liegen am
Artikel und die Positivliste unten (auch die der Vorversion) liefert nur bekannte Artikelfelder aus. Die Vorversion verwirft beim
nächsten Speichern des Entwurfs beide Felder **endgültig** (`clean_model` baut Artikel und Angebotspreise Feld für Feld neu):
Kundenangebote zeigen dann die gemeinsame Reihenfolge und keine eigenen Zusatzpreise. Ein späteres Wiedereinspielen dieser
Fassung holt sie nicht zurück; die Reihenfolge der Kundenangebote und ihre Zusatzpreise müssen dann neu gepflegt werden. Sonst
wird nichts beschädigt; das veröffentlichte Angebot behält beide Felder bis zum nächsten Veröffentlichen.


Grenzen: höchstens 5000 Artikel und 1000 Gruppen; IDs `^[A-Za-z0-9_-]+$`; Artikelnummer `^[0-9A-Za-z./-]+$`.
`variants`, `sale`, `cell`, `namen`, `gruppen`, `stellen` und `meta.werbung` verlassen den Server nie roh – `offer_resolve()` löst sie je Angebot auf und entfernt sie
(GR-001, GR-002, GR-005). Für Artikel gilt eine Positivliste (`ARTIKEL_FELDER_AUSGELIEFERT` in `lib/angebote.php`): ausgeliefert werden nur
`id`, `code`, `name`, `nameRaw`, `category`, `origin`, `condition`, `groupId`, `price`, `altPrices` und die aufgelösten Kennzeichen `sale`,
`regular`, `empfehlung`. Ein neues Artikelfeld, das Kunden sehen sollen, muss dort eingetragen werden; alles andere – auch Felder, die erst
eine spätere Fassung speichert – bleibt auf dem Server (Rückfallschutz, GR-006).

**`angebote`**: Kundenangebote.
`{"rev": 4, "offers": [{"id": "kunde-a", "name": "Wochenangebot Kunde A", "fallback": "standard", "gruppen?": ["10"]}], "stdPublic": true, "geloescht?": ["alt-id"], "updatedAt": "…", "updatedBy": "…"}`.
`fallback`: `hidden` = eigene Artikelliste (nur Artikel mit eigenem Eintrag in `variants`, auch Sonderposten nur dann; Voreinstellung
für neue Angebote), `standard` = folgt dem Wochenangebot (bisher: alle Artikel des Wochenangebots, ohne eigenen Preis mit
dem Standardpreis). `gruppen`: Kundengruppen (Nummern aus `kundengruppen`; nicht zu verwechseln mit `items[].gruppen` am
Artikel des Angebotsmodells = eigene Angebotsgruppen je Kundenangebot),
deren Kunden das Angebot ohne eigene Freischaltung sehen (je Gruppe höchstens ein Angebot). Fehlt das Dokument, gelten
`OFFER_DEFAULTS`. Neue IDs dürfen nicht mit `e-` beginnen (Einzelangebote) und nicht nur aus Ziffern bestehen.
`geloescht`: IDs gelöschter Angebote – sie werden nie wieder vergeben (`offers_save` hängt bei einem neuen Angebot mit
gesperrter ID `-2`, `-3` … an), weil unter der alten ID noch Kundenpreise, Sonderpreise, eigene Bezeichnungen und Gruppen
(veröffentlichtes Angebot, Historie) und direkte Freischaltungen bei Kunden stehen können; gesperrt sind auch solche Reste aus der Zeit vor dem Feld
(`angebot_ids_mit_resten`). Fehlt `fallback` in einer Anfrage, bleibt die gespeicherte Einstellung (neue Angebote: `hidden`); Felder, die
`offers_save` nicht kennt, bleiben erhalten (GR-006). Ein weiterer Weg zu einem neuen Angebot ist `offer_kopieren`
(`module/angebot/kopieren.php`, gleiche ID-Regeln): neues Angebot ohne `gruppen` (Kundengruppen der Angebotsdefinition) mit dem `fallback` der Quelle, dazu im
Entwurf unter der neuen ID dieselben `variants` (mit Zusatzpreisen `alt`), `namen`, `gruppen` (eigene Angebotsgruppen der Artikel, `items[].gruppen`),
`stellen`, `sale.offers` und `meta.werbung` wie die Quelle (aus dem Wochenangebot: dessen `altPrices` als `alt` der Kopie, keine Stellen); das `design`
der Quelle kommt an die neue Definition.

**Design je Angebot** (seit 16.11.2026, `module/angebot/design.php`, GR-010). Drei Stellen:

- **Vorlagen** im internen Dokument `angebot-designs` (nur Mitarbeiterseite): `{"rev", "vorlagen": [{"id", "name", "raster":
  {"spalten": 1–4, "format": "quer" | "hoch"}, "abschnitte": [{"art": "gruppen", "titel", "spalten"?, "inhalt": [{"bereich":
  Name} | {"gruppe": Name}]} | {"art": "text", "titel", "text"}], "angelegt", "geaendert"?}]}`. Bereiche und Gruppen stehen mit
  Namen (höchstens 120 Zeichen), weil der Excel-Import die Gruppen-Kennungen je Woche neu vergibt. Im Hochformat höchstens 3
  Spalten (Raster und Abschnitt), je Vorlage bzw. Anpassung höchstens 32 KB. Abschnitte einer unbekannten Art (aus einer
  neueren Fassung) bleiben beim Speichern unverändert stehen und werden nie ausgeliefert.
- **Wahl** (gespeichert, noch nicht veröffentlicht): optional `design: {"vorlage": "<Kennung>" | "", "anpassung"?: {"raster"?:
  {"spalten"?, "format"?}, "abschnitte"?: […]}}` an der Definition eines Kunden- oder Sonderangebots, für das Wochenangebot als
  `stdDesign` im Dokument `angebote`, für Einzelangebote am Eintrag in `einzelangebote`. Gespeichert wird nur die Abweichung von
  der Vorlage. Eine Vorlage, die ein Angebot wählt, lässt sich nicht löschen.
- **Veröffentlicht** (Schnappschuss, GR-106): beim Veröffentlichen legt `angebot_veroeffentlichen` in das Modell (`angebot`,
  damit auch `versionen/*` und `angebot-woche/*`) `meta.design = {"<Angebots-ID>": {"raster", "abschnitte"}}` – nur Angebote mit
  Design, nur bekannte Arten, in Gruppen-Abschnitten nur Namen, die im Angebot vorkommen (ein Abschnitt, von dem nichts
  vorkommt, entfällt). Einzelangebote: `designFreigegeben: {"raster", "abschnitte"}` am Eintrag, gesetzt bei der Freigabe und
  beim Speichern eines freigegebenen Einzelangebots. Keine Vorlagen-Kennungen, keine Namen von Mitarbeitern.

Ausgeliefert wird nur der Schnappschuss: `offer_resolve` setzt `meta.design = {raster, abschnitte}` aus `meta.design[<ID>]`
des Modells, `einzel_model` aus `designFreigegeben`; die Vorschau im Eingabebereich (`offer&draft=1`, Einzelangebot als
Mitarbeiter) zeigt die gespeicherte Wahl. Ohne Feld gilt das bisherige Verhalten (Standard: drei Spalten quer, kein Abschnitt).
**Rückfall:** Die Vorversion übergeht `design`, `stdDesign`, `designFreigegeben` und `angebot-designs` (Daten bleiben, alle
Schreiber behalten unbekannte Felder) und zeigt alles im Standard. Sie reicht aber `meta.design` des veröffentlichten Modells
ungefiltert in der Antwort `offer` weiter – die Layouts aller Angebote (Abschnittsnamen und Texte, keine Preise) –, bis sie
selbst veröffentlicht (`clean_model` verwirft das Feld). Vor einem Rückfall daher alle Designs auf „Standard“ setzen und
veröffentlichen, oder danach einmal veröffentlichen.

**Sonderangebote** (seit 13.11.2026, `module/angebot/sonderangebote.php`) stehen als Einträge mit `art: "sonder"` in
derselben Liste: `{"id": "sonder-grillwoche", "name": "Grillwoche", "fallback": "hidden", "art": "sonder", "gueltig":
{"modus": "zeitraum", "von": "2026-11-16", "bis": "2026-11-21"} | {"modus": "kw", "jahr": 2026, "kw": 48}, "sonderGruppen":
["10"], "angelegt": {"t", "von"}, "geaendert?": {…}, "beendet?": {…}}`. Inhalte wie bei jedem Kundenangebot mit eigener
Artikelliste in `variants`/`namen`/`gruppen`/`sale.offers`/`meta.werbung` der Artikel unter ihrer ID (`items[].gruppen` =
eigene Angebotsgruppen). Die Kundengruppen stehen bewusst in
`sonderGruppen`, nicht in `gruppen` der Angebotsdefinition: keine 1:1-Regel (eine Gruppe hat ihr Wochen- bzw. Kundenangebot **und** gültige
Sonderangebote), und ältere Fassungen (Rückfall) zeigen ein Angebot ohne `gruppen` keinem Kunden. Sichtbar ist ein
Sonderangebot nur im Zeitraum (Tage eingeschlossen; KW = Montag bis Sonntag, Europe/Berlin), nicht vorzeitig beendet und
nur, wenn das veröffentlichte Angebot Artikel davon enthält (`sonder_sichtbar_je_gruppe`). `offers_save` legt Sonderangebote
nie an, ändert und löscht sie nicht (Zeilen mit ihrer ID werden übergangen, fehlende bleiben); neue Kundenangebote dürfen
nicht mit `sonder-` beginnen. Höchstens `SONDER_MAX` (500) Sonderangebote, sie zählen nicht zu `OFFER_MAX`; abgelaufene
bleiben gespeichert, gelöschte IDs kommen in `geloescht`.

**Unterangebote** (seit 09.12.2026, `module/angebot/unterangebot.php`) sind Kundenangebote mit `"unterangebot": {"basis":
"<Angebots-ID>", "aufschlag": <€/kg>}` (0–100, auf den Cent; eingestellt in Stammdaten → Angebote) und
`"unterangebotVeroeffentlicht": {…}` (gilt für die Kunden; `angebot_veroeffentlichen` übernimmt die eingestellte Regel, ohne
Entwurf genügt eine offene Regel zum Veröffentlichen; bis dahin eine Zeile „Unterangebot“ unter „Angebotspreise“ in
`angebot_aenderungen`); mit dem Veröffentlichen setzt `unterangebote_veroeffentlichen` `"fallback": "hidden"`, bis dahin bleibt
der alte Wert. Basis ist `std` oder ein Kundenangebot, das selbst kein Unter- oder
Sonderangebot ist. Sie haben keine eigenen Einträge in `items`: `offer_resolve` löst die Basis so auf, wie deren Kunden sie
sehen (ohne ihre Werbung und ohne Zelltexte `raw`), und erhöht jeden Preis mit Wert (Grundpreis, `altPrices`, Sonderposten, `regular`) um den
Aufschlag – unter Name und ID des Unterangebots. Den Entwurf löst `unterangebot_entwurf($def)` mit der eingestellten Regel
auf (Vorschau, Artikelzahl im Modul Versand). `offers_save`: `unterangebot: null` hebt es auf, ohne Angabe bleibt es (Übernahme
unbekannter Felder); abgelehnt werden eigene, fehlende oder verkettete Basis (eine Basis lässt sich deshalb nicht löschen,
auch nicht, solange sie nur noch in `unterangebotVeroeffentlicht` steht – erst veröffentlichen)
und ein Angebot mit eigenen Artikeln. Einträge, die doch unter der ID eines Unterangebots im Entwurf stehen (veraltetes
Fenster, Entwurf einer älteren Fassung), nimmt `unterangebote_bereinigen` beim Veröffentlichen heraus. Die geltende Regel steht in der Definition, nicht im veröffentlichten Angebot:
ältere Fassungen geben das Angebotsmodell fast ungefiltert an Kunden weiter, die Definitionen nie. Rückfall: ältere Fassungen
kennen die Felder nicht und sehen eine eigene Artikelliste ohne Einträge – das Unterangebot ist dort leer, nie mit den
Preisen der Basis; ihr `offers_save` behält die Felder.

Archiv der Bestellwünsche (seit 07.12.2026, `orders.php`): `order_archivieren()` verschiebt abgeschlossene Vorgänge aus
`bestellungen` (Kundenseite) nach `bestellungen-archiv/<Jahr der Nummer>` (Mitarbeiterseite) –
`{jahr, aufbewahrenBis, bestellungen: [Vorgang unverändert + archiviert, archiviertVon]}`. Zwei getrennt gespeicherte Schritte
(die Dokumente liegen in verschiedenen Bereichen, eine gemeinsame Sperre würde die Liste vor dem Archiv festschreiben): erst
das Archiv (vorhandener Vorgang wird durch die neuere Fassung ersetzt), dann aus der Liste nur, was dort noch in derselben
`revision` steht. Ein Abbruch dazwischen lässt einen Vorgang doppelt stehen, der nächste Lauf räumt ab. Fällig: abgeschlossen
(`ORDER_NEXT` ohne Folgezustand), keine E-Mail außer `sent` (`order_mail_offen`), älter als ein Tag (`order_replay`,
Tagesgrenze), automatisch 90 Tage nach der letzten Änderung. Die höchste Nummer (`order_nr_teile`, über alle Jahre) bleibt in
`bestellungen`, weil die Kundenseite – auch eine Vorversion – daraus die nächste Nummer zählt. Lesen: Aktionen `bestellungen`
und `bestellung` mit `&archiv=<Jahr>` (nur Mitarbeiter).

Bestellwünsche (`bestellungen`) und Einzelangebote (`einzelangebote`): [bestell-api-v1.md](../bestell-api-v1.md),
[architektur.md](../architektur.md). Positionen eines Einzelangebots haben seit 13.11.2026 optional `partie: {lot, mhd, kg}`
(angebotene Partie; Schnappschuss aus dem Bestand beim Zuordnen, GR-106; nie EK). Ältere Positionen ohne das Feld bleiben
gültig; eine Vorversion ignoriert es und verliert beim erneuten Speichern nur die Partie (GR-006).

### Verwaltung

**`kunden`**: `{"rev": 7, "customers": [ … ], "updatedAt": "…"}`.

```json
{"id": "k0123456789ab", "nr": "10001", "gruppe": "10", "vertreter": "3", "vertreter2": "", "versandart": "2",
 "firma": "Testfirma GmbH", "ansprechpartner": "Erika Beispiel", "strasse": "Musterweg 1", "plz": "20000",
 "ort": "Hamburg", "land": "Deutschland", "email": "einkauf@example.invalid", "telefon": "", "notiz": "",
 "angebote": ["std", "kunde-a"], "active": true, "mailAngebot": true, "created": "…", "changed": "…",
 "login": {"username": "testfirma", "hash": "<password_hash>", "active": true, "mustChange": false, "sv": 1,
           "created": "…", "lastLogin": null, "failCount": 0, "lockedUntil": 0}}
```

Weitere Felder: `weekly` (zuletzt gesendetes Wochenangebot), `mailLast` (letzte E-Mail `{typ, t, ok, to}`),
`abgemeldet`; im Zugang `login` u. a. `pwSet`, `mustChangeGrund`, `geraete` und `token` (Einmal-Link
`{h: SHA-256, exp, p: Zweck, t}`, nie der Link selbst). `login: null` = kein Portalzugang. Freigeschaltete Angebote
berechnet `customer_offers()` aus `angebote` (direkt) und der Kundengruppe.
`kunde_save` ändert nur, was die Anfrage enthält: fehlende Felder (auch `angebote`, `active`, `mailAngebot`) bleiben,
fehlendes `login` lässt den Zugang unverändert (entfernt wird er nur mit `login: null` oder `{remove: true}`), ein
leerer Text leert das Feld; Felder, die dieser Stand nicht kennt, bleiben erhalten (GR-006).

Aus dem Kundenimport (Kundendaten-Export der Warenwirtschaft, `kunden_import_lauf` in `module/verwaltung/import.php`):

```json
"wawi": {"alpha": "TESTFIRMA", "konto": "10001", "rgEmpf": "10002", "kondition": "1", "letzteRechnung": "2026-09-14",
         "letzterLieferschein": "2026-09-12", "angelegtAm": "2019-02-03", "angelegtUm": "09:05", "angelegtVon": "TST",
         "kreditlimit": 3000, "umsatzMonat": 1234.5, "rohgewinnMonat": -12.3, "umsatzJahr": 12345.67, "gln": "4000000000017",
         "rgSperre": false, "abgabeCitti": true, "dfb": false, "mailAB": "ab@example.invalid", "weitereEmails": "…",
         "name2": "- Fleischtheke -", "name3": "…", "winabAngebot": "ANGEBOT 1", "verband": "4", "steuernummer": "…",
         "hermesId": "0070000001", "hermesDeckung": 25000, "lademittelbestand": -12, "abPerMail": true,
         "partnerName": "…", "partner1": "…", "partner2": "…", "partnerAbteilung": "…", "partnerEmail": "…", "partnerTelefon": "…", "partnerTelefax": "…",
         "stand": "2026-10-28T12:00:00Z"},
"autoInaktiv": {"seit": "…", "grund": "keine Rechnung seit 18 Monaten (letzte 12.03.2024)"},
"aktivVonHand": "…",
"vertreter2VonHand": "…",
"vertreterRewe": "…"
```

- `wawi`: alle weiteren Spalten des Exports (Felder und Typen: `KUNDEN_WAWI_FELDER`; seit 06.11.2026 auch die Spalten des Exports
  „Kundenstammdaten komplett“, `lademittelbestand` als ganze Zahl = Zähler der Warenwirtschaft über alle Lademittel), nur nicht leere, gültige Werte;
  `stand` = letzte Änderung durch einen Import. Ein Import setzt bzw. leert nur die Felder, deren Spalte die Datei enthält
  (`wawiFelder`). Ausgeliefert nur an Nutzer mit `kunden.bearbeiten` (`customer_public($c, true)`), nie an CRM, Kunden,
  E-Mail-Antworten oder ins Protokoll (dort nur die Anzahl).
- `autoInaktiv`: vom Import deaktiviert (Aktiv-Regel: keine Rechnung, kein Lieferschein und keine Neuanlage in
  `KUNDEN_AKTIV_MONATE` = 18 Monaten, oder „*“ in der Warenwirtschaft; Stichtag `kunden_aktiv_stichtag()`: heute vor 18 Monaten,
  am Monatsende höchstens der letzte Tag des Zielmonats – 31.08.2026 → 28.02.2025). Nur so gekennzeichnete Kunden aktiviert ein
  späterer Import wieder. `kunde_save` entfernt das Kennzeichen, sobald der Kunde aktiv ist oder der Status von Hand
  geändert wird.
- `aktivVonHand`: von Hand wieder aktiviert (`kunde_save`, Wechsel inaktiv → aktiv); der Import deaktiviert den Kunden
  dann nicht erneut, bis er von Hand deaktiviert wird. Kunden mit aktivem Zugang und Anmeldung in den 18 Monaten
  bleiben ebenfalls aktiv.
- `vertreter2VonHand` (Inhaber 01.12.2026): Vertreter 2 von Hand geändert – in `kunde_save` oder in der Kundenliste des CRM
  (`kunde_vertreter2_setzen`, Recht `kunden.bearbeiten`). Der Import überschreibt Vertreter 2 dann nicht mehr; Vertreter 1
  und die übrigen Felder kommen weiter aus der Warenwirtschaft. Ein Zurücksetzen gibt es nicht (Kennzeichen bleibt).
- `vertreterRewe` (Inhaber 02.12.2026): REWE-Markt (Kundengruppe aus `KUNDENGRUPPEN_REWE`) – der Vertreter folgt der Zuordnung
  im Modul REWE (Vertreternummer des Mitarbeiters, der in der Abfragewoche zuständig ist; `kunden_vertreter_rewe_abgleichen`,
  aufgerufen beim Start des Moduls von `rw_vertreter_abgleich`). Der Import überschreibt den Vertreter dann nicht, `kunde_save`
  lehnt eine Änderung von Hand ab (422). Ist niemand zuständig oder hat der Mitarbeiter keine Vertreternummer, entfällt das
  Kennzeichen, und der nächste Import setzt den Vertreter wieder aus der Warenwirtschaft.

**`kundengruppen`**, **`vkgruppen`**, **`vertreter`**, **`versandarten`**, **`lieferanten`**, **`abteilungen`**: je Liste `{"rev": 2, "groups": [{"nr": "10", "name": "…", …}], "updatedAt": "…", "updatedBy": "…"}`;
Felder je Liste in `GRUPPEN_LISTEN` (`lib/kunden.php`): Kunden- und VK-Gruppen `name`, `klasse`, `kategorie`;
Vertreter `name`, `kurz`, `telefon`, `plz`, `ort`, `land`; Versandarten `name` (Text); Abteilungen `name` (bis 40 Zeichen,
eindeutig ohne Groß-/Kleinschreibung) und `frueher` (frühere Bezeichnungen, höchstens 10, nur vom Server beim Umbenennen
gepflegt – `abteilungen_pruefen`; HR liest die Liste über `abteilungen_liste`/`abteilung_nach_name`); Lieferanten `name` (Name1, darf fehlen), `kurz`,
`strasse`, `plz`, `ort`, `land`, `landIntrastat`, `telefon`, `gruppe`, `konto`, `kondition`, `vertreter`, `vertreterName`, `versandart`, `gln`,
`lademittelbestand`, `umsatzJahr`, `kwUmsatzLfdJahr`, `kwUmsatzVorjahr`, `angelegtAm` (Texte wie im Export; die drei Umsatzfelder gibt
`lieferanten` nur mit `stammdaten.bearbeiten` aus – `LIEFERANTEN_UMSATZ`). Nummer `^[0-9A-Za-z._-]{1,10}$`, höchstens 2000.
Gespeichert wird immer die ganze Liste (fehlende Nummern entfallen); je Eintrag bleiben nicht gesendete Felder und
unbekannte Felder der gespeicherten Fassung erhalten (`gruppen_clean` mit `$alt`), ebenso weitere Felder des Dokuments.

**`angebotskategorien`** (Verwaltung, seit 05.11.2026): `{"rev": 3, "kategorien": [{"id": "k1a2b3c4d5", "name": "Eigene Zerlegung, Marke \"Fleischmeister\"", "vk": ["1050", "1150"]}], "updatedAt": "…", "updatedBy": "…"}`.
Reihenfolge der Kategorien und darin der VK-Gruppen = Aufbau aller Angebote; jede VK-Gruppe höchstens einer Kategorie,
Bezeichnungen eindeutig, höchstens 100 Kategorien (`module/verwaltung/angebotskategorien.php`, `kategorien_clean`).
Lesen: Aktion `angebotskategorien` mit `stammdaten.sehen` oder `angebot.bearbeiten` (liefert dazu Nummer und Name der
VK-Gruppen), speichern: `angebotskategorien_save` mit `stammdaten.bearbeiten` und Revision. Der Editor ordnet den
Entwurf danach (`OfferCore.nachKategorien`: VK-Gruppe der Angebotsgruppe `groups[].vk`, sonst die häufigste ihrer
Artikel – einmal gemerkt; Abschnitt `section` = Kategorie; Gruppen ohne Kategorie am Ende ohne Abschnitt; Artikel in der
Reihenfolge ihrer Basisgruppen; ein Artikel mit eigener Gruppe je Angebot `gruppen`, der zwischen Artikeln anderer
Basisgruppen steht, bleibt hinter seinem Vorgänger). Leer =
Reihenfolge von Hand wie früher. Ohne Recht auf die Stammdaten kommen die VK-Gruppen der Artikel aus `angebot_artikel`; sind sie
gar nicht bekannt (Netzfehler), ordnet der Editor nicht (`nachKategorienOrdnen`), sonst fielen alle Gruppen aus ihrer Kategorie.

**`stammdaten`**: Artikelstammdaten aus `clean_master()`.
`{"rev": 12, "updatedAt": "…", "updatedBy": "…", "articles": [{"code": "1001", "name": "Testartikel Rinderhüfte", "category": "Rind", "origin": "DE", "condition": "frisch", "vkGruppe?": "200", "gtin?": "4000000000000", "nameWawi?": "Testartikel Hüfte, DE, frisch", "namen?": {"kunde-a": "Rinderhüfte Spezial"}}]}`.
Höchstens 20 000 Sätze, Artikelnummern eindeutig über `code_key()` (führende Nullen und Groß-/Kleinschreibung zählen
nicht), GTIN 8–14 Ziffern. `name` ist die Angebotsbezeichnung (Basiswert), `nameWawi` die Originalbezeichnung der
Warenwirtschaft (Bezeichnung1 des Artikelstammdaten-Imports, nur dort gesetzt; steht in der MHD-Liste), `namen` die eigene
Bezeichnung je Kundenangebot wie beim Artikel des Angebots (Vorgabe für künftige Wochen und neu aufgenommene Artikel).

### Bestand

**`bestand`** (vertraulich, nie öffentlich – GR-001, GR-008), geschrieben von `bestand_speichern()`:

```json
{"date": "2026-01-05", "source": "bestand-test.xlsx", "importedAt": "…", "importedBy": "…",
 "articles": [{"code": "1001", "name": "Testartikel", "kg": 120.5, "mhd": "2026-02-01", "mhdKg": 40.0,
               "lots": [{"lot": "P-1", "marke": "", "arrival": "2026-01-02", "mhd": "2026-02-01", "kolli": 4, "kg": 40.0, "ek": 8.25}]}],
 "incoming": [{"code": "1002", "name": "Testartikel 2", "lot": "", "marke": "", "arrival": "2026-01-09", "kg": 300.0,
               "mhd?": "2026-02-20", "kolli?": 12, "ek?": 7.9}]}
```

`ek` (Einkaufspreis €/kg) geht nur an Nutzer mit `bestand.einkaufspreise` (`stock_ohne_ek`). Nur Artikel mit Bestand
über 0 kg werden gespeichert. Erwartete Zugänge (Status „erfasst“) tragen seit 28.10.2026 wie die Partien MHD, Kolli und EK –
optional, nur wenn in der Liste vorhanden (ältere Stände ohne diese Felder bleiben gültig, GR-006). Wochenpreise und Zugänge: [bestand-wochenpreise.md](../bestand-wochenpreise.md).

### HR (`module/hr/urlaub.php`)

Mitarbeiter sind die Nutzer der Plattform (`users_load()`); HR speichert nur eigene Angaben.

- **`hr-personal`**: `{"rev": 3, "personen": [{"id": "u0123456789ab", "nutzer": "u0123456789ab", "vorname": "…", "nachname": "…", "abteilung": "Lager", "pos": 10, "arbeitstage": [1,2,3,4,5], "aktiv": true, "jahre": {"2026": {"anspruch": 30, "uebertrag": 2.5}}, "personalnummer": "", "verfall": true, "geaendert": "…"}]}`.
  Ohne gespeicherte Angaben gelten Standardwerte; Einträge ohne Mitarbeiter bleiben als Altbestand lesbar.
  `arbeitstageFrueher` (seit 26.12.2026, optional): `[{"bis": "2026-12-31", "tage": [1,2,3,4,5]}]`, aufsteigend – die Arbeitstage
  bis zu diesem Tag; danach gilt `arbeitstage` (`hr_arbeitstage`). So bleiben genommener Urlaub, Übertrag und Excel vergangener
  Zeiträume gleich, wenn jemand seine Arbeitstage wechselt. `mitarbeiter_hr_save` legt den Abschnitt an, wenn `arbeitstageAb`
  (erster Tag der neuen Arbeitstage) mitkommt; ohne Angabe gelten geänderte Arbeitstage wie früher auch rückwirkend. Dieselben
  Arbeitstage mit einem anderen `arbeitstageAb` berichtigen den Beginn. Die ersten Angaben eines Mitarbeiters gelten von Anfang an
  (`arbeitstageAb` zählt dann nicht); ist er nur angelegt (kein Anspruch), schlägt der Dialog den Jahresbeginn vor. Rückfall:
  die Vorversion kennt nur `arbeitstage` (die neuesten) und rechnet damit wieder alle Jahre; das Feld bleibt stehen.
  `verfall` (seit 03.11.2026, optional): `false` = der Resturlaub aus dem Vorjahr verfällt für diese Person nicht; fehlt
  das Feld oder ist es `true`, verfällt er am Verfallstag (`hr-einstellungen.uebertragBis`).
  `eintritt` (seit 11.11.2026, optional, `JJJJ-MM-TT` oder `null`): erster Arbeitstag. `jahre.*.anspruch` ist der volle
  Jahresurlaub laut Vertrag; vor dem Eintrittsjahr zählt kein Anspruch (und kein Betriebsurlaub vor dem Eintritt), im
  Eintrittsjahr 1/12 je vollem Monat ab dem Eintrittstag (§ 5 BUrlG, Bruchteile ab ½ auf volle Tage, sonst auf ½), bei
  Eintritt vor dem 01.07. mindestens der gesetzliche Mindesturlaub (4 Tage je Wochenarbeitstag, höchstens der volle Anspruch;
  `hr_anspruch_info`). Das Konto nennt `anspruchVoll` und `anteilig` (`monate`, `mindest`, `eintritt`). Gespeichert werden
  Daten ab 1970 bis heute + 3 Jahre (`hr_eintritt_datum`); `''`/`null` entfernt das Datum. Ohne Feld (Vorversion) gilt der
  volle Anspruch – die Vorversion ignoriert das Feld, keine Migration nötig.
  `geburtsdatum` (seit 10.12.2026, optional, `JJJJ-MM-TT` oder `null`, `module/hr/geburtstag.php`): Jahrgang ab 1920,
  mindestens 14 Jahre (`hr_geburtsdatum`); für den Reiter „Geburtstage“ und die Geburtstagsmails. Darf auch für sich selbst
  eingetragen werden (kein Einfluss aufs Urlaubskonto); das Protokoll nennt nur „Geburtsdatum geändert“, nie das Datum.
  Die Vorversion ignoriert das Feld.
  `vertretung` (seit 10.11.2026, optional, Personenkennung oder `null`): feste Vertretung – steht in jedem Antrag der Person
  fest und muss im Zeitraum da sein (`hr_feste_vertretung`; ist sie nicht mehr im Urlaubsplan, wählt die Person wieder selbst).
  `abteilungNr` (seit 10.11.2026, optional, Nummer in `abteilungen` oder `null`): Abteilung aus den Stammdaten; `abteilung`
  bleibt als Name gespeichert (Vorversion). Beim Lesen (`hr_personal` → `hr_abteilung_aufloesen`) gilt der Name aus den
  Stammdaten – über die Nummer, sonst über den Namen bzw. eine frühere Bezeichnung; ohne Treffer der gespeicherte Name.
- **`hr-abwesenheiten`**: `{"rev": 9, "eintraege": [{"id": "a0123456789ab", "person": "u…", "art": "U", "von": "2026-03-02", "bis": "2026-03-06", "status": "beantragt", "notiz": "", "vertretung": null, "quelle": "antrag", "erfasst": {"t": "…", "by": "…", "byId": "u…"}}]}`.
  `vertretung` (Person) ist bei Urlaubsanträgen Pflicht, solange `hr-einstellungen.planung.vertretungPflicht` nicht `false` ist. `art`: `U` Urlaub, `K` Krank, `G` Gleittag, `X` freier Tag, `F` unentschuldigt (seit 03.11.2026, nur Personalstelle; zählt nicht
  gegen den Urlaub, beim Eintragen E-Mail an den Mitarbeiter über `hr_fehlen_mail`). `status`: `beantragt`, `genehmigt`, `abgelehnt`,
  `zurueckgezogen`, `storniert` – Einträge werden nie gelöscht, nur der Status ändert sich (mit
  `entscheidung: {t, by, grund}`). `quelle`: `antrag`, `vorplanung` (seit 10.11.2026: mehrere Zeiträume auf einmal über
  `hr_vorplanung`, sonst wie `antrag`), `personalstelle`, `zeiterfassung`; optional `vertretung2` (zusätzliche Vertretung,
  seit 10.11.2026 – fehlt das Feld: keine), `geaendert`, `import` (seit 23.11.2026, nur bei `quelle: zeiterfassung`:
  `{person, von, bis}` des Imports, festgehalten beim ersten Ändern durch die Personalstelle – ein erneuter Import bucht diese
  Tage nicht wieder, sie erscheinen als „abweichend, nicht übernommen“; vorher geänderte Einträge haben das Feld nicht, dort
  zählt nur der aktuelle Zeitraum), `notizIntern` (seit 26.12.2026: Notiz der Personalstelle aus „Abwesenheit eintragen“; geht nur
  an `hr.verwalten`, nie an den Mitarbeiter – `notiz` ist seitdem nur die Notiz des Mitarbeiters an seinem Antrag und bleibt
  bei Änderungen der Personalstelle stehen. Fehlt das Feld, gilt `notiz` an Einträgen der Personalstelle und an von ihr
  geänderten Anträgen als intern (`hr_notizen`). Rückfall: die Vorversion zeigt `notizIntern` nirgends an und behält das Feld),
  `urlaubAbzug` (in der Zeiterfassung vom Urlaub abgezogene Krankheit – nur Hinweis für die Personalstelle; Krankheit
  zählt in `hr_konto` nie gegen den Urlaub, Inhaber 30.10.2026). Überschneidungen (`hr_kollision`) gelten nur zwischen aktiven
  Einträgen derselben Gruppe: Abwesenheiten (U/K/G/F) untereinander und freie Tage (X) untereinander – ein freier Tag in
  einer Urlaubswoche zählt dort nur nicht mit.
  `hr_verwaltung` liefert je Eintrag `stand` (`hr_stand`, Kennung des gespeicherten Eintrags); `hr_eintrag_save` lehnt mit einem
  veralteten `stand` ab (409, auch beim Stornieren) – ohne `stand` (ältere Oberflächen) wie bisher. Ebenso die E-Mail-Einstellungen:
  `mail.einstStand` beim Laden, `stand` in `hr_mail_save` (ohne die Vermerke der automatischen Versände).
  Zeilen im Kalender (`hr_monat`, Inhaber 11.11.2026): Mitarbeiter bekommen nur die Personen ihrer eigenen Abteilung
  (`hr_gleiche_abteilung`) und sich selbst – ohne eigene Person im Urlaubsplan keine, ohne Abteilung nur die eigene;
  `hr.verwalten` und `hr.uebersicht` bekommen alle (Antwortfeld `alleAbteilungen`). Die Vertretungsprüfung und andere
  serverseitige Prüfungen nutzen weiter alle Abwesenheiten – sie geben aber dieselbe Grenze heraus wie der Kalender:
  `hr_antrag_zeitraum` nennt die genauen Tage der gewählten Vertretung nur bei Kollegen der eigenen Abteilung bzw. mit
  `hr.verwalten`/`hr.uebersicht` (Parameter `$me`), sonst nur, dass sie „nicht verfügbar“ ist (Sicherheitsdurchsicht
  15.11.2026; gilt auch für die zusätzliche Vertretung, die Vorschau und die Vorplanung).
  **Auswahl der Vertretung (Entscheidung des Inhabers 22.11.2026, Sicherheitsaudit run-3):** frei wählbar ist nur, wen der
  Anfragende im Kalender ohnehin sähe – Kollegen der eigenen Abteilung, oder alle mit `hr.verwalten`/`hr.uebersicht`. Jede
  andere Person lehnt `hr_antrag_zeitraum` **vor** der Vertretungsprüfung mit derselben neutralen Meldung wie eine
  unbekannte Person ab („Bitte eine gültige Vertretung wählen.“, 422) und liefert kein Feld `vertretung`. Ein blosses
  Weglassen des Feldes `status` genügte nicht: schon die drei Textfassungen („nicht verfügbar“ / „arbeitet in dieser Zeit
  nicht an allen Tagen“ / „ist in dieser Zeit da“) unterscheiden dieselben Fälle, und bei einem Zeitraum von einem Tag ist
  die Verfügbarkeit genau die verborgene Tagesangabe. `hr_start` liefert die Liste `kollegen` nach derselben Regel, damit
  die Oberfläche nur anbietet, was der Server annimmt.
  **Für die Personalstelle wichtig:** `hr_gleiche_abteilung` ist false, sobald eine der beiden Personen keine Abteilung hat
  (auch bei zwei leeren). Mitarbeiter **ohne Abteilung** können damit gar keine Vertretung selbst wählen – für sie (und für
  jede abteilungsübergreifende Vertretung) trägt die Personalstelle die feste Vertretung in den Stammdaten ein
  (`hr-personal.vertretung`, Verwaltung → Mitarbeiter). Die feste Vertretung bleibt immer erlaubt, auch über die
  Abteilungsgrenze; nur eine frei gewählte **zusätzliche** Vertretung muss aus der eigenen Abteilung kommen.
  **Umgekehrt** (`hr_vertritt`, seit 26.12.2026): beantragt jemand Urlaub für Tage, an denen er selbst als Vertretung eingetragen
  ist, wird der Antrag angenommen; Genehmigende sehen es am Antrag (`vertritt` in `hr_offen`/`hr_verwaltung` – mit Namen nur, wen sie
  im Kalender oder unter „Gleichzeitig weg“ ohnehin sehen, sonst „eine Person aus einer anderen Abteilung“), die Jahresplanung
  meldet einen Konflikt `vertretung`. Die Art der Abwesenheit spielt keine Rolle und wird nie genannt.
  Sichtbarkeit im Kalender (`hr_monat` → `hr_zeile`, Antwortfeld `sicht`, seit 11.11.2026; `voll` bleibt für ältere Seiten):
  `voll` = Personalstelle (Art, offene Anträge mit „?“, freie Tage „x“; die eigene Zeile sieht jeder so), `kollege` = nur „A“
  (nur genehmigt, nie der Grund), `urlaub` = Recht `hr.kalender` (sensibel, einzeln vergeben), je Zeile nur für Kollegen der
  eigenen Abteilung (`hr_gleiche_abteilung`: `abteilungNr`, sonst Name ohne Groß-/Kleinschreibung; leer nie gleich; ohne
  eigene Person im Urlaubsplan oder ohne Abteilung bei niemandem): genehmigter Urlaub „U“ und Gleittag „U+“
  (`HR_KALENDER_ARTEN`: Art → Kürzel, seit 11.11.2026; in der Oberfläche CSS-Klasse `Uplus`), alles andere „A“ – nie offene Anträge, Notizen, Tage oder Konten. Andere Abteilungen sieht man wie
  `kollege`. Antwortfeld `sicht` = wirksame Sicht, `urlaubAbteilung` = Name der eigenen Abteilung (sonst `null`). Wer „U“
  von „A“ unterscheiden kann, kann Krankheitstage ableiten; deshalb kein Standardrecht.
- **`hr-einstellungen`**: `{"rev": 1, "sperren": [{"von": "…", "bis": "…", "text": "Inventur"}], "ferien": [ … ], "uebertragBis": "03-31", "antraege": true}` – `uebertragBis` (Verfallstag des Resturlaubs, Monat-Tag) ist optional; fehlt es, gilt der 31.03. `antraege` (Schalter „Urlaubsanträge über die Plattform“, Verwaltung → Urlaub, Aktion `hr_antraege_save`) ist optional; nur `false` schaltet Anträge aus, fehlt es, sind sie eingeschaltet. `rev` zählt jede Änderung. `revUrlaub` (seit 23.11.2026, fehlt: 0) zählt nur die Speicherungen des Formulars „Urlaub“ (`hr_einstellungen_save`); `hr_einstellungen_save` mit `rev` (Stand beim Laden = `revUrlaub`, in den Antworten als `einstRev`) lehnt einen veralteten Stand mit 409 ab – ohne `rev` (ältere Oberflächen) wie bisher. Schalter „Urlaubsanträge“ und E-Mail-Einstellungen ändern `revUrlaub` nicht und liefern kein `einstRev`: sonst übernähme die Seite mit ihrer Antwort auch eine fremde Speicherung des Formulars und überschriebe sie danach still.
  Geburtstagsmails (seit 10.12.2026, optional): `mail.geburtstag` `{"an": true, "ab": "JJJJ-MM-TT"}` (Schalter; `ab` = Tag des
  Einschaltens, davor nichts nachträglich), `geburtstagVersand` `{"<Person>": {"gruss": "JJJJ-MM-TT", "vorab": "JJJJ-MM-TT"}}`
  (zuletzt gefeierter bzw. angekündigter Geburtstag, vermerkt erst nach dem Versand), `geburtstagVersandTest` (dasselbe im Testmodus,
  damit die echten Empfänger sie danach trotzdem bekommen) und `geburtstagGeprueft` (`"JJJJ-MM-TT HH"`, höchstens eine Prüfung je
  Stunde). Verschickt im Dienst `postausgang` (`hr_geburtstag_anstossen`); steht `hr.intern` in Wartung oder gilt der Notfallmodus, pausiert der Versand. Rückfall: die Vorversion baut `mail` beim Speichern neu
  und lässt `geburtstag` weg – nach erneutem Einspielen sind die Geburtstagsmails dann aus. `hr_mail_save` ohne `geburtstag` lässt den Schalter unverändert (ältere Oberfläche).
  Seit 03.11.2026 zusätzlich optional: `regelSperren` (Sperren aus den Urlaubsregeln – Ostergeschäft: zwei Wochen vor
  Karfreitag, Weihnachtsgeschäft: 30.11. bis 23.12. (seit 11.11.2026; vorher ab dem Montag der letzten Novemberwoche), ohne
  Sonderregelung Dezember bis 24.12. –
  jedes Jahr berechnet, nicht gespeichert; nur `false` schaltet sie aus) und `regeln` (Text der Urlaubsregeln beim Urlaubsantrag; fehlt das Feld, gilt die Vorlage
  `HR_REGELN_STANDARD`, leer = keine Regeln; steht dort unverändert eine frühere Vorlage aus `HR_REGELN_FRUEHER`, gilt
  ebenfalls die aktuelle Vorlage – nur beim Lesen, gespeichert wird nichts). `sperren` enthält nur die eingetragenen Sperren.
  `verfallAb` (seit 03.11.2026, optional, Jahreszahl 2000–2100 oder `null`): Übergangsregel – Resturlaub verfällt erstmals am
  Verfallstag dieses Jahres; in den Jahren davor verfällt bei niemandem etwas (`hr_verfall_ab()`, `hr_konto`). Fehlt das Feld
  oder ist es `null`, verfällt Resturlaub jedes Jahr.
  `planung` (seit 03.11.2026, optional, `module/hr/planung.php`): Jahresplanung des nächsten Jahres –
  `{"start": "10-01", "stichtag": "01-31", "unverplantMax": 5, "vertretungPflicht": true, "einzeltageMax": 4, "abschluss": {"2027": {"t": "…", "by": "…", "byId": "u…"}}}`.
  Fehlende Felder gelten als Standard (Beginn 01.10., Stichtag 31.01. – seit 11.11.2026, vorher 31.12. bzw. 01.12.; ein
  gespeicherter Stichtag bleibt –, höchstens 5 Urlaubstage unverplant, Vertretung Pflicht, höchstens 4 einzelne Urlaubstage
  in der Vorplanung; `einzeltageMax` 0–50, 0 = keine Prüfung, seit 10.11.2026). `unverplantMax` (seit 11.11.2026, 0–50):
  Ziel je Mitarbeiter = Anspruch minus diese Tage (nie unter 0) – ersetzt den Anteil `prozent` (bis 11.11.2026, Standard 90 %);
  ein gespeichertes `prozent` bleibt stehen und gilt nur noch in der Vorversion. Liegt der Stichtag im Kalender vor dem
  Beginn, gilt er im geplanten Jahr selbst (`hr_planung_daten`: 01.10.2026 bis 31.01.2027 für 2027) und das laufende Jahr
  bleibt bis zum nächsten Beginn das Planungsjahr (`hr_planung_jahr`); sonst liegt der Stichtag wie bisher im Jahr davor.
  `abschluss` je Jahr setzt `hr_planung_abschluss` (Verwaltung → Urlaub speichert ihn nie mit).
  Vorplanung = Urlaub des Planungsjahres, erfasst bis zum Stichtag (`hr_vorplanung_eintrag`); Einzeltage berechnet
  `hr_einzeltage` (Blöcke über Wochenende, Feiertage, freie Tage, Gleittage, Schließtage und den Jahreswechsel hinweg).
  `amStueckMax` (seit 11.11.2026, optional, ganze Zahl 0–60, Standard 15, 0 = keine Prüfung): höchstens so viele Arbeitstage
  Urlaub am Stück je Antrag bzw. Vorplanung (`hr_am_stueck_block`) – Wochenenden, Feiertage, freie Tage, Schließtage und
  Gleittage verbinden, gezählt werden Arbeitstage mit Urlaub (Freitag plus ab Montag 15 Tage = 16); die Personalstelle trägt
  frei ein, die Jahresplanung zeigt längere Blöcke als Konflikt `dauer`.
  `schliesstage` (seit 10.11.2026, optional, nur `false` schaltet ab): Sonderregelung Dezember – 24.12. und 31.12. (ab 2026)
  Betrieb geschlossen, verpflichtender Betriebsurlaub: jedem Mitarbeiter im Urlaubsplan wird je ½ Tag angerechnet
  (`hr_betriebsurlaub`, gerechnet, nichts gespeichert; nicht bei K/F/X), Einträge zählen dort nicht (`hr_tag_wert` = 0), ein
  Antrag nur für diese Tage wird abgelehnt; kein „gleichzeitig weg“, Weihnachtssperre bis 23.12.
  `ueberziehenMax` (seit 10.11.2026, optional, 0–30 in halben Tagen, Standard 4): so viele Tage darf ein Urlaubsantrag bzw. eine
  Vorplanung über die verfügbaren Tage gehen – nur mit Bestätigung (`ueberziehen: true`), darüber immer abgelehnt.
  Verfügbar (`hr_konto`, Feld `verfuegbar`) ist, was über das ganze Jahr bleibt, wenn alle offenen Anträge genehmigt würden:
  Übertrag, der am Verfallstag verfällt, deckt nur Urlaub bis dahin (`verfuegbar_frist` = dafür noch frei), offene Anträge des
  Vorjahres mindern den Übertrag, und ein Antrag im Dezember zählt auch gegen den schon verplanten Urlaub des Folgejahres.
  Gleittage ebenso (`hr_gleit_konto`: derselbe Tag geht nicht im Dezember und im Januar). Dieselbe Zahl gilt in
  Antrag, Vorschau, Vorplanung (`hr_ueberzug`), für Genehmigende (`ueberzug` je Antrag) und in der Jahresplanung (Konflikt `rest`).
  `mailVerlauf` kennt dazu die Arten `planung` und `jahresuebersicht` (mit `jahr`); E-Mails an Vertretungen stehen nur im Protokoll.
  E-Mails der Urlaubsverwaltung (`module/hr/mail.php`, optional): `mail` = `{"monat": {"an": false, "stand": "2026-10"},
  "test": {"an": false, "adresse": ""}, "steuerberater": {"an": false, "adresse": "", "tag": 5, "stand": "2026-11"}}` –
  `stand` ist der zuletzt automatisch versendete Monat (Monatsübersicht: Vormonat; Steuerberater: Versandmonat);
  `mailVerlauf` = die letzten 40 Versände `[{t, art: monat|erinnerung|steuerberater|fehlen, wie: manuell|automatisch, gesendet,
  fehler, ohneAdresse, monat, name (nur `fehlen`: Mitarbeiter), test, by}]` (ohne Inhalte).
- **`hr-korrekturen`**: `{"rev": 2, "meldungen": [{"id": "k0123456789ab", "person": "u…", "von": "2026-09-09", "bis": "2026-09-11", "eintrag": "a…", "text": "…", "status": "offen", "erfasst": {"t": "…", "by": "…", "byId": "u…"}, "erledigt": {"t": "…", "by": "…", "byId": "u…", "antwort": "…"}}]}` –
  Korrekturmeldungen der Mitarbeiter („Korrektur melden“, Aktion `hr_korrektur`; `von`/`bis`/`eintrag` optional,
  höchstens 20 offene je Person). Die Personalstelle erledigt sie (`hr_korrektur_erledigt`, nie die eigene); Meldungen
  werden nie gelöscht. Sichtbar nur für die Person selbst und `hr.verwalten`; das Protokoll enthält den Text nicht.

### CRM (`module/crm/crm.php`)

Kundenstammdaten liest das CRM nur über Funktionen der Verwaltung; eigene Dokumente (alle unter der Sperre `crm-kunden`):

- **`crm-kunden`**: `{"rev": 5, "updatedAt": "…", "eintraege": {"k0123456789ab": {"segment": "Gastronomie", "status": "Interessent", "kontakte": [{"name": "…", "funktion": "…", "telefon": "…", "telefon2": "…", "email": "…"}], "anrufStatus": "Offen", "wiedervorlage": "2026-01-12", "geaendert": "…", "geaendertVon": "…"}}}`.
  Schlüssel = Kunden-ID der Verwaltung oder Interessenten-ID (`i…`). `crm_kunde_save` ändert nur die mitgeschickten
  Felder (`array_merge` mit dem gespeicherten Blatt); fehlende liefert beim Lesen `crm_standard()`. Alle Felder mit Prüfung: `crm_felder()`.
  `status` (Inhaber 01.12.2026, ersetzt `phase`): `Aktiv`, `Interessent` oder `Inaktiv`; ohne Eintrag gilt der Aktiv-Stand der
  Verwaltung (`active`, Aktiv-Regel des WinAB-Imports) bzw. des Interessenten (`aktiv`) – `crm_blatt()`. „Aktiv in der
  Wiedervorlage“ (`anrufAktiv`) folgt ohne Eintrag dem Status. „Erledigt“ (`anrufStatus`) gilt für den aktuellen Termin:
  `crm_kunde_save` speichert dazu den Tag (`anrufErledigtAm`, seit 26.12.2026), `crm_blatt()` liefert ab dem nächsten Termin laut
  `rhythmus1`/`rhythmus2` wieder `Offen` (`crm_erledigt_gilt`). Ohne festen Wochentag bleibt es erledigt; ohne Datum (ältere
  Einträge) gilt es mit Rhythmus als abgelaufen. `wiedervorlage` erinnert auch ohne `naechsterSchritt` („Heute dran“, Startseite).
  Ältere Einträge mit `phase` bleiben unverändert gespeichert
  (Rückfall auf die Vorversion), werden aber nicht mehr gezeigt. Die Liste (`crm_liste`) liefert dazu `aktiv` (= Status nicht
  Inaktiv) und `stammAktiv` (Aktiv-Stand laut Verwaltung). `kontakte[].telefon2`: zweite Nummer (seit 01.12.2026, fehlt bei älteren);
  die Oberfläche nennt die Felder „Telefon 1“ und „Telefon 2“ (seit 02.12.2026) und fragt Vorwahl und Rufnummer getrennt ab;
  eine geänderte Nummer wird als „Vorwahl Rufnummer“ gespeichert, eine unveränderte bleibt, wie sie war (auch ältere ohne
  Vorwahl). `kontakte[].notiz`: Notiz je Ansprechpartner (bis 300 Zeichen, seit
  02.12.2026, fehlt bei älteren; nicht im CSV-Export, nicht im Protokoll). Der erste Eintrag in
  `kontakte` ist der Hauptansprechpartner (Reihenfolge, kein eigenes Feld). Ob eine Nummer „Mobil“ heißt, entscheidet die Vorwahl
  (015x–017x); angezeigt wird sie einheitlich (`telAnzeige` in `crm.js`: Vorwahl, dann die Rufnummer in Viererblöcken von links,
  „0172 6301 560“), gespeichert bleibt die Eingabe. Steht mehr als eine
  Nummer in einem Feld (zweites „/“) oder beginnt sie nicht mit einer deutschen Vorwahl (+49, 0049, Text), zeigt die Oberfläche
  die Eingabe unverändert.
  Segment, Wann und Wann 2 pflegt auch der Kunden-Dialog der Verwaltung: Aktion `kunden` liefert mit „CRM ansehen“ `crm`
  (`crm_vertrieb_auswahl`: Auswahllisten und gesetzte Werte), `kunde_save` nimmt `crm` an (`crm_vertrieb_pruefen` vor dem
  Speichern der Stammdaten, Recht „CRM bearbeiten“; danach `crm_vertrieb_setzen`).
  Ansprechpartner ersetzt der Browser im Ganzen; er schickt dazu ihren Stand beim Öffnen als `vorher` mit (optional,
  nur erweitert; der Server prüft `vorher` für jedes mitgeschickte Feld) – weicht der gespeicherte Wert ab, antwortet der Server
  409 `konflikt` mit dem aktuellen Kunden. Der Browser zeigt dann die neuen Ansprechpartner (das Fenster „Ansprechpartner“ bleibt
  mit den Eingaben offen).
  Seit 03.12.2026 (Inhaber) zeigt das Kundenblatt `potenzialKg`, `preisKg`, `dbKg`, `bestellKg`, `naechsterSchritt` und `notiz`
  nicht mehr. Die Felder bleiben im Datenformat und in `crm_felder` (GR-006; ältere Fenster und der Rückfall speichern weiter),
  stehen im CSV-Export, `naechsterSchritt` setzt weiter die Notiz der Übersicht (`crm_aktivitaet`), `notiz` zeigt die Übersicht
  nur noch lesend als „Bedarf & Absprachen“.
  `website` (seit 04.12.2026, Inhaber; fehlt bei älteren Einträgen = leer): Website der Firma, im Kundenblatt unter „Kontakt“
  für Kunden und Interessenten, rechts in den Stammdaten als Link (ohne Schema mit `https://`). `crm_website` lässt nur eine
  Adresse ohne Leerzeichen mit Punkt im Namen zu, mit `http://`/`https://` oder ohne Schema (also nie `javascript:`), bis
  160 Zeichen; im Protokoll ohne Wert, im CSV-Export als letzte Spalte „Website“. Für Interessenten, die vor dem Feld aus der
  Akquise übernommen wurden (Blatt ohne den Schlüssel `website`), liefert `crm_liste` die Website aus `akquise.website`, bis im
  Kundenblatt eine eingetragen oder gelöscht wird; `akq_uebernehmen` schreibt sie seitdem gleich ins Feld.
- **`crm-interessenten`**: `{"rev": 2, "updatedAt": "…", "liste": [{"id": "i0123456789ab", "firma": "…", "ansprechpartner": "…", "strasse": "…", "plz": "…", "ort": "…", "land": "…", "telefon": "…", "email": "…", "vertreter": "", "vertreter2": "", "aktiv": true, "erstellt": "…", "erstelltVon": "…", "geaendert": "…", "geaendertVon": "…"}]}`.
  `crm_interessent_save` prüft mit `vorher` (Angaben beim Öffnen), ob inzwischen jemand anderes gespeichert hat: 409 mit den
  betroffenen Feldern und der neuen Fassung; ohne `vorher` wird nicht geprüft.
  Für aus der Akquise übernommene Interessenten steht die Herkunft im **Kundenblatt** (`crm-kunden[id].akquise`:
  `{"quelle": "Gastro Nord 12/2026", "gezogen": "…", "von": "Vera Vertrieb", "vonId": "u…", "uebernommen": "2026-12-03", "website": "…", "hinweis": "…", "hist": […]}`),
  nicht in der Zeile des Interessenten: `crm_kunde_save` ändert nur mitgeschickte Felder, auch in der Vorversion – ein Rückfall
  verliert so nichts (GR-006). Die Liste (`crm_liste`) liefert daraus `website`, `hinweis` und `herkunft` (mit `hist`, den früheren Runden in der Akquise).
  `akquise.zugewiesen` (seit 04.12.2026, nur bei „An Verkäufer geben“, `akq_zuweisen`; fehlt sonst): `{"an": "12", "von": "Mara Master",
  "vonId": "u…", "am": "…"}` – an welchen Vertreter, wer und wann. Dazu setzt die Zuweisung im Blatt – nur wenn noch keine
  Wiedervorlage steht – `wiedervorlage` auf heute und `naechsterSchritt` auf „Erstkontakt (Akquise)“ (ein vorhandener Schritt
  bleibt). `crm_liste` gibt `herkunft.zugewiesen` als `{"von", "am"}` (Tag) bzw. `null` aus; die Vorversion ignoriert das Feld.
  Der Knopf „Interessent“ der Kundenliste legt seit 04.12.2026 über `crm_akquise_save` mit `crm: true` an: Zeile in
  `crm-interessenten` (Vertreter wie gewählt) und Blatt mit `akquise` (`quelle` „Von Hand angelegt“, ohne `zugewiesen`).
- **`einzelangebote-intern`** (seit 03.12.2026, `lib/einzelangebote.php`, Eigentümer Angebot): `{"list": [Einzelangebot]}` –
  Einzelangebote für **Empfänger ohne Kundenzugang** (aus dem CRM: Interessenten und gezogene Kontakte der Akquise). Aufbau wie
  ein Eintrag in `einzelangebote`, dazu `"empfaenger": {"firma": "…", "ansprechpartner": "…", "plz": "…", "ort": "…"}`
  (Schnappschuss beim Speichern, GR-106; ohne Anschrift und E-Mail – die Adressen nennt das CRM beim Senden);
  `kid` ist der Schlüssel des Aufrufers (`i…`), kein Kunde der Stammdaten. Warum ein
  eigenes Dokument: `einzelangebote` geht als Kopie zur Kundenseite (ADR-007 Stufe 2c), die diese Angebote nie braucht –
  die Empfänger und der Versandverlauf (`gesendet` mit den Adressen) bleiben so intern. `einzel_load()` führt beide Listen
  zusammen, soweit der Server das interne Dokument sieht (wie `kunden`/`kundenstamm`); geschrieben wird **nur** über
  `einzel_save()` (unter `with_lock('einzelangebote')`), das die Liste wieder aufteilt – nie `store_write('einzelangebote', …)`
  mit der Liste aus `einzel_load()`. Der Nummernkreis `seq` steht weiter in `einzelangebote`. Solche Angebote lassen sich nicht
  im Portal freigeben und tragen keine Partien (422); gesendet werden sie nur aus dem CRM (`crm_einzel_senden` mit `an` –
  dort gilt „Kein Interesse heißt kein Angebot“), `einzel_senden` des Eingabebereichs antwortet 422. Der Empfänger bleibt fest (ein
  mitgeschickter Kunde zählt nicht): ein Angebot wechselt das Dokument nie – sonst gingen die Versandadressen in `gesendet`
  mit ins veröffentlichte Dokument. Rückfall auf die Vorversion: sie sieht diese
  Einzelangebote nicht (das Dokument bleibt unberührt liegen) und ändert nichts daran.
- **`crm-akquise`** (seit 03.12.2026, `module/crm/akquise.php`): `{"rev": 7, "updatedAt": "…", "liste": [{"id": "i0123456789ab", "firma": "…", "ansprechpartner": "…", "strasse": "…", "plz": "…", "ort": "…", "land": "…", "telefon": "…", "email": "…", "website": "…", "hinweis": "…", "bereich": "Gastronomie", "quelle": "Gastro Nord 12/2026", "stand": "offen", "von": "u…", "vonName": "Vera Vertrieb", "vonVertreter": "11", "gezogen": "…", "grund": "", "hist": [{"am": "…", "wer": "…", "was": "kein Interesse: fester Lieferant"}], "erstellt": "…", "erstelltVon": "…", "geaendert": "…", "geaendertVon": "…", "angebot": "…",
  "standorte": [{"firma": "…", "ansprechpartner": "…", "strasse": "…", "plz": "…", "ort": "…", "land": "…", "telefon": "…", "email": "…", "hinweis": "…"}]}]}`.
  `standorte` (optional, seit 03.12.2026): Kontakte des Pools, die `akq_zusammenfassen` in diesem Kontakt zusammengefasst hat
  (höchstens 200) – ihre eigenen Zeilen gibt es nicht mehr; für Suche und Doppelten-Erkennung zählen sie weiter. Bei der
  Übernahme ins CRM gehen sie in `crm-kunden[id].akquise.standorte`. Die Vorversion ignoriert das Feld und behält es beim
  Ändern einer Zeile (`array_merge`) – ihre Übernahme ins CRM nimmt es aber nicht mit, und ihr Import kennt die Standorte nicht.
  `angebot` (optional): Zeitpunkt des ersten Angebots per E-Mail aus „Angebot senden“ (`akq_angebot_vermerken`) – der Kontakt
  steht dann in der Stufe „Angebot gesendet“, auch ohne Notiz im Verlauf.
  Mögliche Kunden vor dem CRM. `stand`: `pool` (niemandem zugeordnet), `offen` (von einem Mitarbeiter gezogen), `kein` (kein
  Interesse, mit `grund`). `bereich` ist eine Kategorie aus `CRM_SEGMENTE`, `quelle` der Name der importierten Liste bzw. „Von
  Hand angelegt“, `hist` die letzten 20 Standwechsel. Ein Kontakt hat von Anfang an einen Schlüssel wie ein Interessent (`i…`):
  gezogene Kontakte nutzen damit `crm-kunden` (Ansprechpartner, Interessen, Wiedervorlage) und `crm-aktivitaeten` unverändert –
  `crm_schluessel_gueltig` kennt sie über `akq_in_arbeit`; für Kontakte im Pool antworten `crm_verlauf`, `crm_kunde_save` und
  `crm_aktivitaet` 404. „Ins CRM übernehmen“ (`akq_uebernehmen`) legt den Interessenten mit demselben Schlüssel an (Vertreter
  = `vonVertreter`, der Vertreter des Mitarbeiters beim Ziehen – das CRM liest dafür nie das Dokument `nutzer`), schreibt die
  Herkunft und, wenn noch keine Kategorie bzw. Website gesetzt ist, `bereich` als `segment` und die Website als `website` ins Kundenblatt und nimmt die Zeile aus
  `crm-akquise`. Kundenblatt und Verlauf gehen über den gleichen Schlüssel mit, nichts wird kopiert. Jeder der drei
  Schreibvorgänge ist für sich wiederholbar (in SQLite ohnehin eine Transaktion): nach einem Abbruch holt der zweite Versuch
  nach, was fehlt; bis dahin lehnt `crm_akquise_stand` den Kontakt mit 409 ab. Beim Anlegen von Hand antwortet der Server
  409 `doppelt`, wenn es die Firma schon gibt (`akq_treffer`: Kunde oder Interessent bzw. Kontakt der Akquise – gleicher Name + PLZ, gleiche E-Mail,
  gleiches Telefon, ähnlicher Name bei gleicher PLZ, gleiche Anschrift; nichts davon wird gespeichert, verglichen wird bei jeder Anfrage. Der Import
  prüft genauso, dazu gegen frühere Zeilen der Datei; gemessen mit 10 000 Kontakten und 5000 Zeilen: Index 17 MB, unter einer halben Sekunde);
  `trotzdem: true` legt sie dennoch an. Solange ein Kontakt in der Akquise ist, steht er in keiner Liste des CRM (`crm_liste`: Kunden, Wiedervorlagen,
  Karte, Cockpit, Auswertung, CSV, Startseite) und seine Notizen zählen dort nicht mit. Höchstens 10 000 Kontakte (`AKQ_MAX`,
  gemessen: 5,6 MB, einmal lesen 50 ms und 34 MB Speicher; die gezogenen Kontakte merkt sich `akq_gezogen` je Anfrage). Geht ein Kontakt zurück in den Pool oder auf „kein Interesse“, leert der Server
  `naechsterSchritt` und `wiedervorlage` im Kundenblatt; Verlauf, Ansprechpartner und Interessen bleiben für den Nächsten.
- **Feld `interessen` in `crm-kunden`** (seit 03.12.2026, für Kunden, Interessenten und Kontakte der Akquise): `[{"b": ["Rind", "Südamerika", "Kugel"], "t": "ca. 150 kg pro Woche"}]`
  – „Interessiert sich für“ ohne Artikel: je Eintrag bis zu 8 Bausteine (je 40 Zeichen) und ein freier Hinweis (160 Zeichen),
  höchstens 20 Einträge (`crm_interessen`). Vorschläge: `CRM_BAUSTEINE` (Tierart, Herkunft, Teilstück, Zustand und Besonderes)
  und unter „Weitere“ alles, was schon einmal eingetragen wurde (`crm_bausteine`, in `crm_start`). Der Browser schickt die
  ganze Liste mit `vorher` (409 bei gleichzeitigem Bearbeiten, wie bei den Ansprechpartnern). Nicht im CSV, nicht im Protokoll.
- **`crm-aktivitaeten`**: `{"rev": 40, "updatedAt": "…", "liste": [{"id": "a…", "key": "k…", "art": "Telefonat", "notiz": "…", "naechster": "…", "faellig": "…", "at": "…", "von": "…", "vonId": "u…", "firma": "Testfirma GmbH", "nr": "10001"}]}`.
  `firma` und `nr` sind Schnappschüsse (GR-106); höchstens 50 000 Einträge, die ältesten fallen weg. `crm_start` liefert daraus
  zusätzlich `heuteKontakt` (`{"k…": {"art": "Telefonat", "at": "…", "von": "…"}}`, ohne Notiztext): je Kunde die neueste Aktivität
  seit Mitternacht (Europe/Berlin) außer reinen Notizen – für „Heute schon Kontakt“ im Cockpit; nichts davon wird gespeichert.

### Marketing (`module/marketing/marketing.php`)

Eigene Dokumente, alle unter der Sperre `marketing-beitraege`:

- **`marketing-beitraege`**: `{"rev": 12, "updatedAt": "…", "liste": [{"id": "b0123456789ab", "titel": "…", "status": "freigabe", "prioritaet": "normal", "marke": "standard-fleisch", "kanaele": ["instagram"], "format": "reel", "saeule": "wissen", "kampagne": "k…", "verantwortlich": "u…", "verantwortlichSchnappschuss": "…", "drehtermin": "2026-11-02", "produktionBis": "2026-11-04", "veroeffentlichung": "2026-11-06T18:30", "hook": "…", "text": "…", "hashtags": "…", "cta": "…", "notizen": "…", "checkliste": [{"text": "…", "erledigt": false}], "links": [{"titel": "…", "url": "https://…"}], "ki": false, "freigabe": {"t": "…", "von": "…", "vonId": "u…"}, "veroeffentlicht": {"instagram": "https://…"}, "ergebnisse": {"instagram": {"reichweite": 1200, "interaktionen": 85, "aufrufe": null}}, "kommentare": [{"id": "c…", "t": "…", "von": "…", "vonId": "u…", "text": "…"}], "verlauf": [{"t": "…", "von": "…", "was": "…"}], "rev": 4, "erstellt": {…}, "geaendert": {"t": "…", "von": "…"}}]}`.
  `rev` je Beitrag schützt vor stillem Überschreiben (409 mit aktuellem Beitrag). Ein Kommentar erhöht `rev` ebenfalls; der offene
  Dialog zählt seine Basis nur um den eigenen Kommentar weiter (hat dazwischen jemand gespeichert, meldet das nächste Speichern 409). `marketing_beitrag_save` prüft und ändert nur
  mitgeschickte, geänderte Felder (`mkt_felder_pruefen`); fehlende ergänzt beim Lesen `mkt_beitrag_leer()`, unbekannte bleiben.
  In den Einstellungen entfernte Kanäle bleiben bei Beiträgen, die sie schon haben, wählbar – mit Link und Kennzahlen.
  Namen in `freigabe`, `kommentare`, `verlauf` und `verantwortlichSchnappschuss` sind Schnappschüsse (GR-106).
- **`marketing-kampagnen`**: `{"rev": 2, "liste": [{"id": "k…", "name": "…", "ziel": "…", "von": "…", "bis": "…", "marke": "", "farbe": "#c27a1a", "archiviert": false, "erstellt": {…}, "rev": 1, "geaendert": {"t": "…", "von": "…"}}]}`.
  `rev` und `geaendert` je Kampagne seit 26.12.2026 (fehlt: 0). Kampagnen und Einstellungen prüfen ein mitgeschicktes `rev` wie
  Beiträge: 409 mit der neuen Fassung, ohne `rev` keine Prüfung.
- **`marketing-einstellungen`**: `{"marken": [{"id": "standard-fleisch", "name": "…", "farbe": "#8c1d2c", "aktiv": true}], "kanaele": [{"id": "instagram", "name": "Instagram", "limit": 2200, "hashtags": 30, "aktiv": true}], "formate": […], "saeulen": […]}`.
  Ohne Dokument gelten die Grundwerte `mkt_grundwerte()`. Kennungen bleiben beim Umbenennen; neue entstehen aus dem Namen und
  belegen nie eine frühere Kennung (`mkt_liste_pruefen`).

### Controlling (`module/controlling/`)

Aufbau in Bereichen: gemeinsame Grundlage `controlling.php` (Liste `CONTROLLING_BEREICHE`, Monate, Zahlenprüfung), je Bereich
eine eigene Datei mit eigenem Dokument `controlling-<bereich>`, eigenen Rechten `controlling.<bereich>_sehen/_bearbeiten` und
Aktionen `controlling_<bereich>_…`. Geplant sind weitere Bereiche (OP-Konten, Liquidität); bestehende bleiben davon unberührt.

- **Monatsmeldung** (`umsatz.php`, Aktion `controlling_umsatz&jahr=JJJJ`): Kg, Umsatz und DB je Monat und Vertreter eines Jahres
  (Oberfläche dazu „DB-Anteil am Umsatz“ = DB ÷ gesamter Umsatz),
  gerechnet aus `controlling-umsatzdaten` (Hauptvertreter des Kunden nach heutigen Stammdaten, „ohne Vertreter“ = `_`); DB nur mit
  `controlling.umsatz_ek` und `bestand.einkaufspreise`. Die frühere Erfassung von Hand (Dokument `controlling-umsatz`, Aktion
  `controlling_umsatz_monat_save`, Recht `controlling.umsatz_bearbeiten`) gibt es seit 01.11.2026 nicht mehr; ein vorhandenes
  Dokument bleibt auf dem Server unberührt, wird aber nicht mehr gelesen.
- **`controlling-umsatzdaten`** (vertraulich, `umsatzdaten.php`): Verzeichnis der Umsatzdaten aus der Warenwirtschaft
  `{"rev": 3, "monate": {"2026-10": {"hash": "<SHA-256>", "zeilen": 7012, "pos": 5900, "umsatz": 41234567, "menge": 3456789, "posOhne": 1800,
  "kunden": 620, "artikel": 540, "ersterTag": 1, "letzterTag": 30}}, "kunden": ["…"], "artikel": ["…"], "importe": [{"t": "…", "vonName": "…",
  "quelle": "KundenUmsatz.csv", "zeitraum": ["2022-01-03", "2026-10-30"], "neu": 1, "geaendert": 1, "entfallen": 0, "unveraendert": 56}], "geaendert": {…}}`.
  Beträge in Cent, Mengen in Tausendstel; höchstens 50 Einträge im Importverlauf.
- **`controlling-umsatzdaten/<JJJJ-MM>`** (vertraulich): `{"monat": "2026-10", "hash": "…", "zeilen": [[Tag, "Kunde", "Artikel", Kolli, Menge,
  Umsatz, EK-Wert, Umsatz mit EK, Positionen, berechnet], …]}` – je Kunde, Artikel und Tag eine Zeile, getrennt nach berechnet (mit
  Gesamtbetrag) und ohne Berechnung (z. B. Leergut; zählt nicht zu Menge und Umsatz). „Umsatz mit EK“ und EK-Wert zählen nur
  Positionen mit EK-Preis über 0 (leer oder 0 = ohne Einkaufspreis, seit 10.11.2026; ältere Monate behalten ihre Werte bis zum
  nächsten Import dieses Monats). Sortiert nach Tag, Kunde, Artikel, berechnet;
  `hash` = SHA-256 von JSON der Zeilen (gleich im Browser), Grundlage des Vergleichs beim nächsten Import.
- **`controlling-umsatzteile/<Kennung>-<JJJJ-MM>`** (vertraulich): Zwischenablage eines Imports bis zur Übernahme (mit Mitarbeiter
  und Prüfsumme); gelöscht mit der Übernahme bzw. nach einem Tag – aufgeräumt wird zu Beginn jedes Hochladens (wie
  `ablage_teil`), nicht erst in einer gelungenen Übernahme. Begrenzt auf `UMSATZDATEN_TEILE_MAX` offene Teile (darüber 429)
  und `UMSATZDATEN_TEIL_BYTES` je Teil (darüber 413).
- **Import:** Der Zeitraum der Datei (erster bis letzter Tag) ersetzt die gespeicherten Umsätze dieses Zeitraums; Monate davor und
  danach bleiben, Randmonate behalten ihre Tage außerhalb. Ein Teil darf deshalb nur Tage im Zeitraum der Datei enthalten – sonst
  weist die Übernahme ihn mit 422 ab (die Tage würden sich zu den bleibenden addieren und den Monat bei jeder Übernahme wachsen
  lassen); zusammen mit den bleibenden Tagen gilt weiter `UMSATZDATEN_ZEILEN_MAX`. Die Übernahme schreibt erst die Monate, dann
  das Verzeichnis und löscht entfallene Monate zuletzt (`with_lock` ist im Dateispeicher keine Transaktion): ein Abbruch lässt
  höchstens einen Monat ohne Verzeichniseintrag zurück. **Dieselbe Reihenfolge gilt im Bereich Arbeitszeit**
  (`arbeitszeit_import_uebernehmen`): erst die Jahresdokumente, dann das Verzeichnis, leer gewordene Jahre zuletzt; dazu liest
  die Auswertung (`az_tage`) nur Jahre, die im Verzeichnis stehen – ein Jahresdokument ohne Verzeichniseintrag zählt nicht und
  wird vom nächsten Import des Zeitraums überschrieben. Widersprechen sich Verzeichnis und gespeicherter Monat trotzdem, gilt der
  Monat als „geändert“ statt „unverändert“ und der nächste Import schreibt ihn neu. Verglichen wird je Monat über `hash`, übertragen werden nur neue und
  geänderte Monate – dieselbe Datei erneut ändert nichts. Die Auswertung ordnet Vertreter, Kundengruppe, Artikelgruppe und Fleischart
  nach den heutigen Stammdaten zu (die Datei enthält keine Zuordnung); die Umsatzzeilen selbst bleiben unverändert.

### Leergut (`module/leergut/leergut.php`)

Vorzeichen überall: **+ der Partner schuldet uns, − wir schulden dem Partner**; eine Bewegung zählt Abgang positiv, Zugang negativ.
Mengen sind Zuordnungen Lademittel → ganze Stückzahl (`{"e2": 40, "h1": 2}`), Nullen werden nicht gespeichert.

- **`leergut-stamm`**: `{"rev": 3, "lademittel": [{"id": "e2", "name": "E2-Kiste", "wert": 5.5, "aktiv": true}],
  "partner": [{"id": "p…", "name": "…", "art": "spedition", "mandant": "standard", "kontoNr": "", "kundenNr": "", "fristTage": 14, "email": "",
  "ansprechpartner": "", "lieferanten": "", "notiz": "", "lademittel": ["e2", "h1"], "aktiv": true, "rev": 2, "erstellt": {…}, "geaendert": {…},
  "quelle": "import|winab"?}]}`. `kundenNr` = WinAB-Kundennummer (nur Ziffern, eindeutig; ohne Angabe beim Ändern bleibt sie), `quelle: "winab"` =
  beim WinAB-Import angelegt (Kunde „Firma (Kd.-Nr.)“, Lieferant siehe unten). `lieferantNr` = WinAB-Lieferantennummer
  (Lieferanten, Speditionen; nur Ziffern), `lieferantNrWeitere` = weitere Nummern desselben Kontos (Text, durch Komma/Leerzeichen getrennt,
  höchstens 50), `winabAb` = „WinAB-Belege ab“ (Datum, leer = alle), `wareneingangTausch` (bool, Standard aus: Wareneingänge zählen nur den Zugang).
  Eine Nummer darf an mehreren Konten stehen, wenn deren `winabAb` verschieden ist (Wechsel des Kontoinhabers); neue Lieferantenkonten heißen
  „Name1 (Nr.)“ aus den Lieferanten-Stammdaten der Verwaltung (sonst „Lieferant <Nr.> (WinAB)“). Lademittel tragen `winabNr` und `kurz` (WinAB-Stammdaten). `winab` (nach einer WinAB-Datei):
  `{"ersteLieferung": "…", "letzteLieferung": "…", "letzteRueckgabe": "…", "bis": "<Stand der Datei>"}` – laut WinAB, auch aus reinem Tausch
  (Belege ohne Wirkung auf den Saldo werden nicht gebucht); spätere Berichte führen es fort (erste = früheste, letzte = späteste Angabe).
  Ohne Dokument gelten die Grundwerte `lg_grund_lademittel()` (E2 5,50 €, H1 36,00 €, übrige ohne Wert). Lademittel werden nie
  entfernt, nur deaktiviert (sonst wären Buchungen nicht mehr lesbar); neue Kennungen entstehen aus dem Namen.
  `leergut_lademittel_save` prüft mit `vorher` (Lademittel beim Laden der Seite), ob inzwischen jemand anderes gespeichert hat
  (`lg_lademittel_fremd`): 409 mit den Namen und der neuen Fassung; ohne `vorher` keine Prüfung.
- **`leergut-bewegungen`** (Historie): `{"rev": 9, "liste": [{"id": "b…", "partner": "p…", "datum": "2026-10-26", "typ": "bewegung",
  "abgang": {"e2": 63}, "zugang": {}, "beleg": "", "text": "", "quelle": "hand|import|winab|konto", "erfasst": {"t": "…", "von": "…", "vonId": "u…"},
  "storno": null, "winab": {"kd": "9100001", "art": "Lieferschein", "beleg": "500001"} | {"lf": "2850008", "art": …, "beleg": …}?}]}`.
  `winab` (nur bei `quelle: "winab"`) ist der Schlüssel für den Abgleich mit der nächsten Datei (Kunde `kd` oder Lieferant `lf`). Nur anhängen; Stornieren setzt `storno: {t, von, vonId, grund}`, die Bewegung zählt dann nicht mehr.
- **`leergut-abstimmungen`** (Historie): `{"liste": [{"id": "a…", "partner": "p…", "stichtag": "…", "eingang": "…", "fristBis": "…",
  "saldo": {"e2": -15}, "status": "offen|bestaetigt|widersprochen|info", "quelle": "", "notiz": "", "eigen": {…}, "verlauf": [{t, von, was}],
  "rev": 2, "herkunft": "import|konto"?}]}`. `saldo` = Saldo laut Partner in unserem Vorzeichen; `eigen` = unser Saldo zum Stichtag beim
  Speichern (Schnappschuss, GR-106). Die Oberfläche bekommt zusätzlich `eigenJetzt`, `differenz`, `ampel` und `restTage` (berechnet).
  „Bestätigt“ im Konto ist unser Saldo bis zum Stichtag des letzten bestätigten Auszugs.
- **`leergut-abschreibungen`**: `{"liste": [{"id": "d…", "zugestellt": "…", "auftrag": "", "empfaenger": "…", "empfaengerNr": "", "ort": "",
  "sendung": "", "menge": {"e2": 5}, "grund": "", "status": "offen|widersprochen|berechnet|ausgeglichen|ignoriert", "rechnung": "",
  "notiz": "", "verlauf": […], "rev": 1, "quelle": "dachser"?}]}`. `quelle: "dachser"` = aus der Dachser-Liste (`leergut_dachser_import`,
  Recht `leergut.bearbeiten`, Text der Mail oder .eml in `text`, `vorschau: true` schreibt nichts); abgeglichen über `sendung`.
- **`leergut-inventur`**: `{"liste": [{"id": "i…", "stichtag": "…", "positionen": [{"name": "Lager (WinAB-Inventur)", "werte": {"e2": 2289}}],
  "notiz": "", "rev": 1}]}` – eigener Bestand für die Bilanz (letzte Inventur bis zum Stichtag).

Datenpaket (`leergut_import`, nur mit `leergut.verwalten`): `{"format": "stafl-leergut", "version": 1, "lademittel": […], "partner":
[{"schluessel": "…", "name": "…", …}], "bewegungen": [{"partner": "<schluessel>", …}], "abstimmungen": […], "abschreibungen": […],
"inventur": […]}` – geprüft mit denselben Regeln wie die Eingabemasken; mit Fehlern wird nichts übernommen, in ein Modul mit Daten
nur mit `ersetzen`. Echte Pakete liegen nie im Repository (GR-007); Beispiel: `tests/fixtures/leergut/datenpaket.json`.
Reihenfolge (`with_lock` ist im Dateispeicher keine Transaktion): zuerst eine Marke `uebernahme: {"t"}` am alten `leergut-stamm`, dann
die vier Listen, zuletzt der neue Stamm ohne Marke. Bleibt die Marke nach einem Abbruch stehen, meldet die Vorschau `abgebrochen: true`
(Hinweis in der Oberfläche); die Vorversion ignoriert das Feld.

Kontoauszug aus Excel (`leergut_konto_import`, nur mit `leergut.verwalten`, `vorschau: true` schreibt nichts): `{"partner": "<Partner-ID>", "datei": "…",
"bewegungen": [{"datum": "…", "zugang": {"e2": 11}, "abgang": {"e2": 5}}], "abstimmungen": [{"stichtag": "…", "saldo": {"e2": 200}}]}` – der Browser liest
die .xlsx (Blätter „Pro Tag“ und „Stand Monatsende“, bekommen = `zugang`, mitgegeben = `abgang`; Beschriftungen nur bei genau einem gleichnamigen aktiven
Lademittel, Monate ohne Jahr nur, wenn genau ein Jahr zu den Tagen passt), der Server prüft (`lg_konto_pruefen`) und gleicht ab (`lg_konto_abgleich`). Abgelehnt
(422) werden inaktive Konten. Die Antwort trägt immer `modus`: `ergaenzen` (Konto ohne WinAB-Nummer, wie unten) oder `vergleich` (Konto mit `kundenNr`, `lieferantNr`
oder `lieferantNrWeitere`, das WinAB bzw. die Dachser-Liste je Sendung füllt). Im Modus `vergleich` entsteht **nie eine Bewegung** (die Tageszahlen würden doppelt zählen und
eine Differenz zu DACHSER stillschweigend übernehmen; die Tagesklassen laufen dort gar nicht, `neueBewegungen` bleibt leer, `zahlen` für Tage 0): „Übernehmen“ legt nur die
neuen Monatsstände als Auszüge an (Klassen je Stichtag unverändert). Statt der Tagesklassen enthält die Antwort `tagesabgleich` (`lg_tagesabgleich`): für jeden Tag des
Zeitraums, den die Datei abdeckt (Beginn des Kontos zählt nicht), die Datei gegen alle nicht stornierten Buchungen des Kontos (jede Art und Quelle), je Lademittel
Abgang − Zugang. Der Zeitraum steht als `von` und `bis` in der Antwort und folgt aus Daten, die der Server schon hat: `von` ist der erste Tag der Datei, früher der Tag nach dem
frühesten Monatsstand; `bis` ist der letzte Tag der Datei, später der letzte Monatsstand, der nicht in der Zukunft liegt (ohne Monatsstände: erster und letzter Tag der Datei).
Unsere Buchungen am Rand, an denen die Datei nichts sagt, bleiben so als „nur bei uns“ sichtbar; Buchungen außerhalb des Zeitraums zählen nicht. Buchungen vom Typ `anfang` sind
keine Tagesbewegung und zählen nie. `zeilen` nennt nur Tage mit Unterschied: `{datum, datei, wir, diff, lauf}` mit `diff` = Datei − wir und `lauf` = laufende Summe von `diff` ab `von`;
dazu `summe` (Summe aller `diff`), `tageGleich`, `tageAbweichend` sowie `nurDatei` und `nurWir` (Teilmengen von `tageAbweichend`: Tage ohne Buchung bei uns bzw. nicht in der
Datei). Als CSV: `leergut_export` mit `liste: "tagesabgleich"` und denselben Eingaben wie die Vorschau (`partner`, `datei`, `bewegungen`, `abstimmungen` – der Zeitraum hängt von den
Monatsständen ab), nur mit `leergut.verwalten`, nur für Konten im Modus `vergleich` (sonst 422), rechnet mit `lg_konto_pruefen` und `lg_tagesabgleich` neu, schreibt nichts und steht im Protokoll; Spalten: Datum, je Lademittel laut Datei, bei uns, Differenz, laufend, letzte
Zeile Summe. Der Browser schickt beim Übernehmen den `modus` der Vorschau mit; hat sich der Modus des Kontos inzwischen geändert (WinAB-Nummer
eingetragen oder entfernt), antwortet der Server 409 und schreibt nichts, die Datei muss neu eingelesen werden. Der Beginn des Kontos ist der späteste Tag einer nicht stornierten Buchung vom Typ `anfang` oder mit `quelle: "import"` und der späteste Stichtag einer
bestätigten Abstimmung; bis dahin ist das Konto geführt. Je Tag der Datei gilt die erste passende Regel: bis zum Beginn `vorBeginn`; mit nicht stornierten
Buchungen des Kontos `gleich` (gleiche Summen je Lademittel) oder `abweichend` (nicht gebucht, beide Werte in der Antwort); nur mit stornierter Buchung der
Quelle `konto` `storniert` (bewusst, kommt nicht zurück); sonst `neu` (Bewegung mit `quelle: "konto"`). `andere` listet nicht gebuchte Fremdbuchungen nach dem Beginn
zwischen erstem und letztem Tag der Datei an Tagen, die nicht in der Datei stehen (mögliche Doppelte auf verschobenem Datum). Je Stichtag: nach heute `zukunft`;
Abstimmung des Kontos mit gleichem Stichtag `da` (gleicher Saldo) oder `abweichend` (unverändert); sonst `neu` (offen, `herkunft: "konto"`, `eigen` nach den neuen
Buchungen). Ein zweiter Lauf mit derselben Datei ändert nichts. Antwort: `zahlen` (`neu`, `gleich`, `abweichend`, `storniert`, `vorBeginn`, `abstimmungenNeu`,
`abstimmungenDa`, `abstimmungenAbweichend`, `abstimmungenZukunft`), `beginn`, `abweichend`, `storniert`, `andere`, `auszuege` (je Stichtag `art`, Saldo laut Datei und
im Modul) und `konto` (unser Saldo bis zum letzten vergangenen Stichtag der Datei vorher/nachher neben `auszug`, dem Stand laut Datei); Fehler je Zeile in `fehler`,
dann wird nichts gebucht. Grenzen (422): `LG_MAX_KONTO_ZEILEN` je Teil, `LG_MAX_BEWEGUNGEN`, `LG_MAX_ABSTIMMUNGEN`.

WinAB-Datei (`leergut_winab_import`, nur mit `leergut.verwalten`, `vorschau: true` schreibt nichts): `{"bericht": {"datei": "…", "von": "<Übernehmen ab>",
"bis": "<Stand>", "dateiVon": "<Beginn der Datei>"?, "lfVon": "<Lieferantenbelege ab>"?, "quelle": "csv"?}, "kunden": [{"nr": "9100001", "name": "…"?}],
"lieferanten": [{"nr": "2850008", "lieferscheine": 12}]?, "belege": [{"kd": "9100001" | "lf": "2850008",
"art": "Lieferschein|Gutschrift|Rechnung", "beleg": "500001", "datum": "…", "abgang": {"e2": 21}, "zugang": {"e2": 20}}],
"zuordnung": {"2850008": "<Partner-ID>|neu"}?}` – `kunden`/`lieferanten` nennen alle der Datei (je Kunde optional `ersteLieferung`,
`letzteLieferung`, `letzteRueckgabe` ab `dateiVon`). Ohne Name holt der Server die Firma aus dem Kundenstamm der Verwaltung (`customers_load`,
nur lesend). Lieferantenbelege werden nur bei Partnern mit `lieferantNr` gebucht; `zuordnung` setzt die Nummer an einem bestehenden Partner
(kein Kundenkonto, noch ohne Nummer) oder legt ein Konto an. Abgleich je Kunde bzw. Lieferant, Belegart und Belegnr. nur im Zeitraum und für die
Genannten; geänderte Belege werden storniert und neu gebucht, fehlende storniert (Grund „WinAB-Abgleich vom …“). Von Hand stornierte Belege (jeder andere Grund) bleiben storniert, auch mit geänderter
Menge: `zaehler.storniert`, Antwort `storniert` (je Beleg Konto, Datum, Beleg, Wirkung laut WinAB, stornierte Wirkung `gebucht`, Grund). Antwort zusätzlich
`lieferanten` (Nr., Name und Versandart aus den Lieferanten-Stammdaten, Belege mit Wirkung, Saldo ohne Konto, zugeordneter Partner, `vorschlag` =
Konto ohne Nummer mit passendem Namen) und `summeLieferanten`; `zaehler` nennt `tausch` (Wareneingänge mit nicht gezähltem Tausch) und `vorStart`
(Belege vor „WinAB-Belege ab“). `leergut_start` liefert dazu `versand` (Versandart je Partner) und `winabBestand` (je Partner `[[WinAB-Nr., Stück], …]` aus
`lademittelbestand` des Lieferanten- bzw. Kundenstamms – nur Anzeige, `lg_partner_stamm`). Beginn je Konto (`lg_winab_beginn`): `winabAb`, sonst Tag nach der letzten Buchung mit `quelle: "import"` (Excel-Liste, `lg_excel_index`), sonst `von`;
gebuchte WinAB-Belege davor werden storniert (`zaehler.vorBeginnStorniert`; bei `von` nur mit `bericht.aeltereStornieren`). Liegt `winabAb` vor dem Ende
der Excel-Liste, werden WinAB-Belege dort nur gebucht, wenn sie fehlen (`lg_excel_passt`: gleiche Wirkung ±3 Tage = schon da, gleicher Tag und Richtung
mit anderer Menge = abweichend, beides nicht gebucht; früher gebuchte storniert). `zaehler` dazu: `inExcel`, `abweichend`, `nurWinab`, `doppeltStorniert`; Antwort `abweichend`
(je Beleg Konto, Datum, Beleg, Wirkung laut WinAB und laut Excel, Excel-Beleg). `lfVon` (die Seite schickt `dateiVon`, also alle Lieferantenbelege der Datei) gilt für Lieferantenbelege; die Seite setzt es auf das früheste
`winabAb` der Konten. Wareneingang = Lieferschein eines Lieferanten: gebucht wird der Zugang, als Abgang nur `max(0, Abgang − Zugang)`
(außer `wareneingangTausch`). Zeilen mit Kunde sind Kundenbelege,
auch wenn WinAB dort zusätzlich eine Lieferantennummer nennt (die zählt dort nicht). Die Datei bleibt im Browser;
gespeichert werden nur die Buchungen.

### REWE (`module/rewe/rewe.php`, in Prüfung)

Kalenderwochen sind ISO-Wochen „JJJJ-WW“ und meinen die **Lieferwoche**. Ihr Bestellschluss ist früh am Freitag der Vorwoche. Ist der
Freitag in Hamburg gesetzlicher Feiertag, ist es der letzte Arbeitstag davor (`rw_schlusstag`, Feiertage aus `hr_feiertag` des Moduls HR).
Der Text `bestellschluss` je Lieferweg ist nur Anzeige und bleibt unverändert gespeichert. Mengen sind Zuordnungen Artikel → ganze Stückzahl
(`{"rb": 2, "fk": 1}`, 1 Stück = 1 Kolli). Alle Schreibvorgänge laufen unter der Sperre `rewe-maerkte`.

- **`rewe-stamm`**: `{"rev": 2, "lieferwege": [{"id": "l…|direkt", "name": "…", "art": "lager|direkt", "bestellschluss": "Freitag früh der Vorwoche",
  "aktiv": true}], "artikel": [{"id": "rb", "name": "Roastbeef Dry Aged", "einheit": "Stück", "nr": "<WinAB-Artikelnummer>", "aktiv": true,
  "extra"?: true, "extraHinweis"?: "…"}],
  "team": {"u…": {"alle": true, "export": false}}, "mitglieder": ["u…"], "ausgeblendet": ["u…"]}`. Ohne Dokument gelten Direktbelieferung
  und die Artikel Roastbeef, Filetkopf, Vac. Set. Lieferwege und Artikel werden nie entfernt, nur deaktiviert. `team` ist die Zuweisung
  im Modul („alle Listen“, „Wochenabschluss“) und wirkt zusätzlich zu den Rechten `rewe.alle` und `rewe.exportieren` – außer bei
  einem Verbot am Konto: `deny` auf `rewe.alle` sperrt beide Zuweisungen, `deny` auf `rewe.exportieren` den Wochenabschluss
  (`rw_alle()`, `rw_export()`; wie in `rechte.php` setzt der Wochenabschluss „alle Listen“ voraus). `rewe_team_save` prüft mit
  `vorher` (Häkchen beim Laden der Seite), ob inzwischen jemand anderes gespeichert hat: 409; ohne `vorher` keine Prüfung.
  **Extra-Artikel** (seit 12.11.2026, Inhaber: „bei jedem Roastbeef Dry Aged ist schon ein Filetkopf dabei“): `extra` und
  `extraHinweis` sind optional und stehen nur im Speicher, wenn sie in den Einstellungen gesetzt wurden. Fehlt `extra`, gilt es für den
  Filetkopf (Kennung `fk` oder Name „Filetkopf“) mit dem Hinweis „1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei“ – so auch
  für bestehende Daten (`rw_artikel_extra()`, `rw_artikel_hinweis()`). Ein Extra-Artikel heißt in allen Texten, Zusammenfassungen und im
  Excel „<Name> extra“ (`rw_artikel_anzeige()`; kein doppeltes „extra“), an der Mengeneingabe steht „zusätzlich – <Hinweis>“. Nur
  Beschriftung: die Mengen bleiben genau wie gespeichert, der enthaltene Filetkopf wird nirgends dazugerechnet. `rewe_start` und
  `rewe_stamm_save` liefern je Artikel zusätzlich `extra`, `extraHinweis` und `anzeige` aufgelöst (`rw_artikel_aus()`). Ältere
  Fassungen ignorieren die Felder (dann wieder „Filetkopf“ ohne Hinweis); ältere Oberflächen schicken sie nicht mit, gespeicherte Werte bleiben.
  `mitglieder` und `ausgeblendet` (seit 11.11.2026, fehlen = leere Listen) sind das Team der Zuweisung: wer im Team ist, entscheidet nur
  `rw_im_team()` – aktiv, mit Zugang, nicht in `ausgeblendet` und entweder „REWE ansehen“ über die Rollen oder in `mitglieder`
  (ausdrücklich ergänzt, mit Modulzugang `rewe.zugang`, ohne Verbot am Konto). Ergänzte sehen, fragen ab und pflegen ihre eigenen
  Märkte wie mit `rewe.sehen` + `rewe.bearbeiten` (`rw_sehen()`, `rw_bearbeiten()`; die Aktionen prüfen mit `rw_require_perm('rewe.sehen'|'rewe.bearbeiten')` statt `require_perm`).
  `rewe_team_ergaenzen` nimmt die ID aus `ausgeblendet` und – ohne Rollenrecht – in `mitglieder` auf; `rewe_team_entfernen`
  (nur ohne Märkte ab der Abfragewoche, sonst 422) nimmt sie aus `mitglieder` und `team` und setzt sie auf `ausgeblendet`.
  Rollenrechte, frühere Zuständigkeiten und Schnappschüsse bleiben. Die Vorversion ignoriert beide Felder (Ergänzte ohne Recht
  sehen dann nichts); Team speichern, Lieferwege/Artikel und das Datenpaket („ersetzen“) behalten sie.
- **`rewe-maerkte`**: `{"rev": 5, "liste": [{"id": "m…", "rev": 3, "kdNr": "<WinAB-Kd.-Nr.>", "reweNr": "", "name": "…", "strasse": "", "plz": "",
  "ort": "…", "region": "", "telefon": "", "kauf": "regelmaessig|gelegentlich|interessiert|kein_interesse|ruhend|ausgelistet",
  "zustaendig": [{"ab": "2026-01", "nutzer": "u…|"}], "lieferweg": [{"ab": "2026-01", "id": "l…"}], "dauer": {"rhythmus": 0-4|6|8,
  "mengen": {…}, "ab": "JJJJ-WW", "pauseBis": "", "pauseVon"?: "JJJJ-WW", "bis"?: "JJJJ-WW"}, "dauerGiltAb"?: "JJJJ-WW", "abfragetag": "mo…fr|", "ansprechpartner": [{"name": "…", "rolle": "", "telefon": "",
  "email": ""}], "hinweis": "", "erstellt": {…}, "geaendert": {…}}]}`. `zustaendig` und `lieferweg` sind „ab KW“-Historien (gilt der
  letzte Eintrag mit `ab` ≤ KW). Steht die Kd.-Nr. im Kundenstamm der Verwaltung, kommen Name, Anschrift und Telefon von dort.
  `hinweis` bis 4.000 Zeichen (seit 03.11.2026, vorher 1.000; mehrzeilig).
  **Telefon in der Marktzeile** (seit 12.11.2026, kein neues Speicherfeld): Die Antworten mit Märkten (`rw_markt_aus`, z. B.
  `rewe_woche`, `rewe_maerkte`, `rewe_markt`) enthalten zusätzlich `telefone` (`rw_telefone()`): zuerst die Nummern der Marktakte
  (`telefon` des Marktes, dann die der Ansprechpartner; mehrere in einem Feld getrennt mit „,“, „;“ oder „ / “), nur ohne solche
  die Nummer aus dem Kundenstamm der Verwaltung (nur lesend über `customers_load`, laut `regeln/datenverantwortung.toml` erlaubt);
  jede Nummer einmal. Ausgeliefert wie die übrigen Marktdaten nur an Mitarbeiter mit Zugriff auf den Markt. „Meine Woche“ zeigt die
  erste als `tel:`-Link und weitere als „+n“ (Link zur Marktakte); der Verlauf der Zeile zeigt drei Wochen zurück (`rewe_woche`
  liefert weiter acht, `RW_VERLAUF_WOCHEN`, für „letzte 8 Wochen: n× bestellt“).
  **Dauerauftrag** (`rw_dauer*`, Überarbeitung 12.11.2026): `rhythmus` = Abstand in Wochen (1–4, 6, 8; 0 = keiner), `ab` setzt den
  Takt (erste Lieferung), Pause von `pauseVon` bis einschließlich `pauseBis` (ohne `pauseVon` gilt sie sofort – so wie vorher),
  `bis` = läuft bis einschließlich dieser KW. `pauseVon` und `bis` stehen nur im Speicher, wenn sie gesetzt sind (GR-006); fehlen sie,
  liest der Code leere Werte. Die Oberfläche rechnet die Lieferwochen mit derselben Regel wie `rw_dauer_naechste`.
  `dauerGiltAb` (seit 27.12.2026, fehlt = keine Grenze) setzt der Server bei jeder Änderung von Dauerauftrag oder Kaufbereitschaft auf die
  Abfragewoche: Davor ist der geänderte Auftrag nicht fällig, er bestellt also nichts rückwirkend für die geschlossene Woche. Wählt jemand
  dabei eine frühere erste Lieferung (`ab`), gilt er ab dieser. Die Vorversion übergeht das Feld.
- **`rewe-wochen/<Jahr>`** (ein Dokument je ISO-Jahr): `{"rev": 9, "maerkte": {"m…": {"45": {"s": "bestellt|kein|ne|pause", "m": {"rb": 2},
  "ob": true?, "n": "<Notiz>"?, "lw": "l…", "zu": "u…", "zuName": "…", "q": "hand|dauer|excel", "r": 2, "t": "…", "von": "…", "vonId": "u…",
  "nachtrag": true?, "auto": true?}}}, "abschluss": {"45": {"exportiert": {"t", "von", "vonId", "zeilen", "stueck"}, "erfasst": {"t", "von", "vonId"}|null, "uebergeben"?: {"m…": {"rb": 3}}}}}`.
  `lw`, `zu` und `zuName` sind der Schnappschuss beim Antworten (GR-106); `r` schützt vor gleichzeitigem Überschreiben (409; Stand des
  Dokuments beim Schreiben, damit nach dem Zurücksetzen keine schon vergebene Zahl wiederkommt);
  `nachtrag` = nach dem Excel-Export geändert. `auto` (seit 12.11.2026, fehlt = nein): **zum Bestellschluss automatisch aus dem
  Dauerauftrag bestellt** (`rw_dauer_automatisch`, `q` = `dauer`, `von` = „automatisch (Dauerauftrag)“, Schnappschuss wie oben).
  Geschrieben wird beim Lesen der Woche bzw. des Wochenabschlusses nach dem Bestellschluss (KW ≤ `rw_kw_abschluss()`), vor jeder Änderung
  an Dauerauftrag, Kaufbereitschaft oder Zuständigkeit (`rw_dauer_festschreiben`) und spätestens
  beim Excel-Export – nur für die laufende und die vorige Abschlusswoche, nur solange die Woche noch nicht exportiert ist, nur für
  Märkte mit Kaufbereitschaft der Abfrage und nur ohne vorhandene Antwort (idempotent, nie über „Diese Woche anders“). Ältere
  Wochen bleiben, wie sie waren. In „Meine Woche“ zählt ein fälliger Dauerauftrag, der automatisch bestellt wird, als erledigt; nach
  einem vorgezogenen Excel wird nicht mehr automatisch bestellt (`dauerAuto` falsch, im Wochenabschluss `ohne`).
  **Nach dem Excel geändert:** Ändert sich eine Bestellung, wird `erfasst` wieder `null`. `uebergeben` merkt sich je geändertem Markt die
  Menge, die in WinAB steht (laut Excel bzw. beim Haken „in WinAB erfasst“). Ist der Markt dann nicht mehr bestellt (Kein Bedarf oder
  zurückgesetzt), nennt ihn der Wochenabschluss unter `abgesagt` mit dieser Menge und zählt ihn als Nachtrag, bis der Haken gesetzt ist –
  auch nach einem weiteren Excel, in dem der Markt ohne Vermerk fehlt (`rw_abgesagt`). Die Vorversion übergeht das Feld.
  Antwortschlüssel bleiben; `pause` heißt in der Oberfläche seit 12.11.2026 „Markt pausiert“.
- **`rewe-verlauf`**: `{"rev": 4, "liste": [{"id": "n…", "markt": "m…", "art": "notiz|telefonat|besuch|reklamation|ohne_berechnung|system",
  "text": "…", "wv": "JJJJ-MM-TT|", "erledigt": {"t", "von"}|null, "q": "hand|datenpaket", "t": "…", "von": "…", "vonId": "u…"}]}` – `system`
  schreibt nur der Server (Anlage, Kaufbereitschaft, Dauerauftrag, Zuweisung).

Datenpaket (`rewe_import`, nur mit `rewe.verwalten`, `vorschau: true` schreibt nichts): `{"format": "stafl-rewe", "version": 1,
"lieferwege": [{"id", "name", "art", "bestellschluss"?}], "artikel"?: […], "maerkte": [{"kdNr", "name", …, "zustaendig": [{"ab", "liste"}],
"lieferweg": [{"ab", "id"}], "wochen": {"JJJJ-WW": {"s", "m", "n"}}, "notizen": [{"art", "text"}]}]}` plus `zuordnung` (Listenname →
Nutzer-ID, nur Mitarbeiter im Team). Mit Fehlern wird nichts übernommen, in ein Modul mit Daten nur mit `ersetzen` (das Team mit
`team`, `mitglieder` und `ausgeblendet` bleibt). Nicht mehr enthaltene Jahre `rewe-wochen/<Jahr>` löscht die Übernahme erst nach
allen Schreibvorgängen (`with_lock` ist im Dateispeicher keine Transaktion). Echte Pakete liegen nie
im Repository (GR-007); Beispiel: `tests/fixtures/rewe/datenpaket.json`.

### Hausmeister (`module/hausmeister/hausmeister.php`, seit 28.12.2026)

Alle Schreibvorgänge an den Aufgaben laufen unter der Sperre `hausmeister-aufgaben`.

- **`hausmeister-aufgaben`**: `{"rev": 12, "naechste": 8, "liste": [{"id": "<16 Hex>", "nr": 7, "titel", "text", "ort", "eile": "sofort|woche|zeit",
  "termin": "JJJJ-MM-TT oder leer", "stand": "offen|arbeit|wartet|erledigt|zurueckgezogen", "grund": "material|firma|rueckfrage oder leer (nur bei
  „wartet“)", "von": {"id", "name"}, "t", "r": 1, "verlauf": [...]}]}`. `r` ist die Fassung der Angaben (nur
  „Ändern“ erhöht sie, veraltet → 409); für Schritte zählt der Stand der Aufgabe (`HM_SCHRITTE`, nicht mehr passend → 409).
  Höchstens 5.000 Aufgaben (`HM_MAX_AUFGABEN`, Messwert dort); vorher die erledigten je Jahr in ein eigenes Dokument auslagern.
- **`verlauf`**: `{"t", "vonId", "von", "was": "einstellen|aendern|<Schritt>", "schluessel": "<32 Hex>", "text"?, "grund"?, "fotos"?: [{"gross": {"id", "groesse", "sha256"},
  "klein": {…}}]}`. Er wird nur ergänzt; Name und Ort sind Schnappschüsse (GR-106). Wann und von wem erledigt wurde, steht nur hier
  (letzter Eintrag `erledigen`). `schluessel` kommt aus dem Formular: Kommt derselbe vom selben Nutzer noch einmal (Antwort verloren,
  doppelt getippt), ist die Änderung schon geschehen und wird nicht wiederholt (`hm_aendern`). `groesse` und `sha256` braucht die Sicherung, um die Dateien der Ablage zu erkennen.
- **`hausmeister-einstellungen`**: `{"rev": 2, "orte": ["Kühlhaus 1", …]}` – Auswahl beim Einstellen; Aufgaben behalten ihren Ort als Text.

Ein Foto wird sofort beim Auswählen hochgeladen (`hausmeister_foto_hochladen`, Bild und Vorschaubild einzeln) und bleibt als fertiger
Upload liegen, bis Einstellen oder ein Schritt ihn übernimmt; nicht gebrauchte räumt die Ablage nach 24 Stunden weg. Fehlt
einer, antwortet der Server mit `code: "fotos_fehlen"`, und das Gerät lädt die Fotos von selbst noch einmal hoch.

### Lernen (`module/lernen/lernen.php`)

- **`lernen-stand`**: `{"rev": 7, "stand": {"<Mitarbeiter-ID>": {"<Übung>": {"t": "<UTC>", "fassung": 1}}}}` – je Übung nur der letzte
  Abschluss. Versuche, Fehler und Dauer speichert die Plattform bewusst nicht. Ist `fassung` kleiner als die der Übung in
  `app/module/lernen/verzeichnis.json`, hat sich der Ablauf geändert, und der Abschluss zählt nicht mehr. Den Stand gelöschter Mitarbeiter
  entfernt der nächste Abschluss (`ln_geschafft`, Sperre `lernen-stand`).

Übungen und Aufzeichnungen sind keine Speicher-Dokumente, sondern Dateien des Repositorys (`tests/lernen/LIESMICH.md`).

### Qualitätssicherung · QM-System (`module/qs/qs.php`, produktiv seit 30.10.2026)

Löst die Excel „QM-System“ ab (Blätter Inhaltsverzeichnis, Managementsystem, Prüfungen). Alle Listen-Dokumente haben die Form
`{"rev": N, "liste": [...]}`; jeder Eintrag hat einen eigenen Stand `rev` (veralteter Stand → 409 `konflikt`). Alle Schreibvorgänge
laufen unter der Sperre `qs-dokumente`. Zuständig/Vertreter sind **Kürzel** (Schnappschuss, GR-106); Namen in `erstellt`, `geprueft`,
`freigegeben`, `verlauf` sind Schnappschüsse `{"t", "von", "vonId"}`.

- **`qs-stamm`**: `{"rev", "kapitel": [{"id": "1.4", "titel", "zustaendig", "vertreter", "aktiv", "bereich": true?}], "personen": [{"id": "<Kürzel>", "name",
  "funktion", "mitarbeiter": "<Nutzer-ID>|", "aktiv"}], "einstellungen": {"ueberpruefungMonate": 36}}`. Ein Mitarbeiter ist mit höchstens
  einem Kürzel verknüpft; verwendete Kapitel werden nur deaktiviert. `qs_start` nennt den Stand `rev`, die Seite schickt ihn beim Speichern
  mit (`qs_stamm_save`, veraltet → 409 `konflikt`; ohne `rev` keine Prüfung). Die Einstellungen behalten dann die eigenen Eingaben,
  übernehmen den neuen Stand daneben und nennen die fremden Änderungen; betraf die fremde Änderung einen anderen Teil, speichert die Seite von selbst erneut.
- **`qs-dokumente`**: `{"id": "d…", "rev", "kapitel", "art": "A|F|L|E|V|X|O", "nr": "1.4-F08", "titel", "ablage": "<Pfad>|https://…",
  "zustaendig", "vertreter", "notiz", "eingezogen": {"t", "von", "vonId", "grund"}|null, "ueberprueft": {"t", "von", "vonId", "notiz"}?,
  "versionen": [{"id": "v…", "nr": 3|null, "datum": "JJJJ-MM-TT|", "status": "entwurf|pruefung|geprueft|freigegeben|ersetzt|verworfen",
  "aenderungen", "grund", "erstellt", "bearbeiter": ["<Nutzer-ID>"], "geprueft", "freigegeben", "kuerzel": {"erstellt", "geprueft",
  "freigegeben"}|null, "lenkung": {"erstellt", "geprueft", "freigegeben"}?, "quelle": "hand|paket", "verlauf": […]}], "verlauf": […]}`.
  `lenkung` (optional, seit 11/2026) hält die Kürzel der Lenkungsangaben zum Freigabezeitpunkt fest; spätere Nachträge in die Version
  tragen sie ein (GR-106), ältere Versionen ohne das Feld rechnen wie bisher aus der Verknüpfung. Gelenkt sind A, F, L, E, V; Ordner (O) und externe
  Dokumente (X) haben keine Versionen. Die Versionsnummer entsteht erst bei der Freigabe (höchste + 1), `datum` = Freigabetag; die
  vorige gültige Version wird `ersetzt`. Wer in `bearbeiter` steht, prüft nicht (4-Augen-Prinzip, serverseitig). Die Antwort ergänzt
  `zustand` (`gueltig|entwurf|pruefung|ohne|eingezogen|register`) und `ueberpruefung` (`{"seit", "faelligAb", "faellig"}` – seit der
  letzten Freigabe bzw. `ueberprueft`, nach `ueberpruefungMonate`).
  **Dateien je Version** (optional, seit Bauabschnitt 2): `versionen[].dateien: [{"id": "<20 Hex>", "name", "art": "pdf|docx|…", "mime",
  "groesse", "sha256", "hochgeladen": {"t", "von", "vonId"}, "pfad"?, "nachgetragen": true?, "entfernt": {"t", "von", "vonId", "grund"}?}]`;
  ältere Ordner und externe Dokumente tragen dieselben Einträge am Dokument (`dateien`, ohne `pfad`) – neue Dateien dort stehen in
  `qs-ablage` (unten), die Leser führen beide zusammen (GR-006). Regeln der Ablage: Abschnitt „QM-System: Dokumentenablage“.
  **Vorlagen und Lenkungsangaben** (seit Bauabschnitt 3, `module/qs/vorlagen.php`; Grenzen je Office-Datei: 2000 ZIP-Einträge,
  30 MB entpackt und 20000 Textelemente je Textteil, geänderte Textteile zusammen höchstens 8 MB – darüber gilt die Datei als nicht lesbar): Datei-Einträge optional mit `platzhalter: ["version", …]`
  (bekannte, noch offene Platzhalter in Word/Excel), `vorlage: {"dokument", "nr", "version"}` (aus einer Vorlage erzeugt), `uebernommen: N`
  (Kopie aus Version N), `roh: "<id>"`, `sha256Roh` (Prüfsumme der Rohfassung) und `ausgefuellt: {"t", "felder"}` (bei der Freigabe bzw. beim Nachtragen ausgefüllte Fassung; `roh` ist
  die Rohfassung mit Platzhaltern, sie bleibt in der Ablage und wird bei „Dateien übernehmen“ kopiert). Vorlagen (Art V) werden nie ausgefüllt.
  **Nummernstruktur:** Arten A, F, L, E heißen `<Kapitel>-<Art><2–3 Ziffern>`; beim Anlegen und bei Änderung von Nummer, Kapitel oder Art
  prüft `qs_dokument_save` sie (leer = nächste freie, höchste vorhandene + 1 – auch eingezogene zählen); das Datenpaket prüft sie nicht.
  **Organigramm** (optional, Entscheidung des Inhabers 16.11.2026, `module/qs/organigramm.php`): eine Version trägt `organigramm: {"knoten":
  [{"id": "<a-z0-9, bis 24>", "titel", "personen": ["<Kürzel>"], "vertretung": "<Kürzel>|", "ueber": "<id>|", "art": "linie|stab", "hinweis"}],
  "namen": {"<Kürzel>": "<Name>"}?}`; ein Dokument ist ein Organigramm, sobald eine Version das Feld trägt. 1 bis 300 Stellen, je Stelle
  höchstens 10 Personen aus `qs-stamm`, kein Zyklus; eine Stabsstelle (`stab`) sitzt an einer Stelle und hat keine eigenen Unterstellen; die
  Reihenfolge der Liste ist die Reihenfolge unter einer Stelle. Ändern nur im offenen Entwurf (`qs_organigramm_save`, `qs.bearbeiten`; wer
  ändert, kommt in `bearbeiter`; eine leere Liste nimmt das Feld wieder aus dem Entwurf; optional `version` = Kennung des Entwurfs, passt sie
  nicht zum offenen Entwurf: 409 vor der Stand-Prüfung). `namen` (Schnappschuss, GR-106) entsteht beim Einreichen (fehlt er in Daten einer
  Vorversion der Anwendung, beim Prüfen), verschwindet beim Zurückgeben und gilt unverändert für die Freigabe; die Freigabe legt die PDF-Fassung als Datei mit
  `organigramm: true` ab. „Überarbeitung beginnen“ übernimmt `knoten` ohne `namen`, „Dateien übernehmen“ lässt die PDF aus.
- **`qs-ablage`** (seit 16.11.2026, Ordner-Import): `{"rev", "liste": [{"id", "name", "art", "mime", "groesse", "sha256", "hochgeladen",
  "ziel": "<Dokument-Kennung>|eingang", "pfad"?, "entfernt"?}], "verworfen": ["<sha256>", …]}` – alle Dateien der Ordner (O), externen
  Dokumente (X) und des Eingangs. `verworfen`: Prüfsummen endgültig im Eingang gelöschter Dateien (höchstens 20 000, die ältesten fallen
  weg). Geschrieben nur über `qs_ablage_schreiben()` (module/qs/ablage.php), das zugleich **`qs-ablage-zahlen`**
  `{"rev", "je": {"<ziel>": {"dateien", "bytes"}}}` neu zählt (nur aktive Dateien; `qs_start` liest nur diese Zahlen).
- **`qs-handbuch`**: `{"id": "h…", "rev", "kapitel", "pos", "nr": "2.0.14", "titel", "text", "verweise": ["1.3-L02 HACCP-Analyse"], "ifs",
  "zustaendig", "vertreter", "entfallen": {…}|null, "aenderungen": [{"datum", "was", "grund", "von"}]}`. Ein Abschnitt „Ziel“ steht in der
  Oberfläche als Einleitung des Kapitels.
- **`qs-pruefplan`**: `{"id": "p…", "rev", "kapitel", "titel", "beschreibung", "intervall": "arbeitstaeglich|taeglich|woechentlich|monatlich|
  quartal|halbjahr|jaehrlich|zweijaehrlich|dreijaehrlich|anlass", "start": "JJJJ-MM-TT|", "womit", "sollwert", "massnahme", "zustaendig",
  "vertreter", "ausfuehrende": ["<Nutzer-ID>"], "aktiv", "verlauf", "frueher"?: [{"intervall", "start", "bis": "JJJJ-MM-TT"}]}`.
  `frueher` (fehlt = Intervall nie geändert) hält je Intervallwechsel das bisherige Intervall mit seinem `start` und dem letzten Tag fest
  (`qs_intervall_wechsel`; am Tag der Anlage ohne Nachweis oder am Tag einer Änderung ist es eine Korrektur ohne Eintrag). Fälligkeit, Jahresplan und
  Audit-Bericht bewerten jeden Abschnitt mit seinem Intervall (`qs_intervall_abschnitte`), der Bericht zeigt je Intervall eine Zeile
  (`gilt`: „bis …“, „ab …“). Die Vorversion übergeht das Feld und rechnet alles mit dem heutigen Intervall. Die Antwort ergänzt `faellig`: Kalender-Intervalle (`art: kalender`)
  zählen jede vergangene Periode ohne Nachweis als versäumt (`versaeumt` neueste zuerst, `versaeumtAnzahl`, `quote` über 30 Tage / 12 Wochen /
  12 Monate, `offen` = laufende Periode ohne Nachweis); liegt `start` mehr als 1000 Perioden zurück, zählen nur die letzten 1000 und
  `versaeumtAb` nennt den ersten gezählten Tag (Oberfläche, Startseite und CSV: „versäumt seit …“), sonst ist es leer; arbeitstäglich = Mo–Fr ohne Hamburger Feiertage (`hr_feiertag`). Rollende Intervalle
  (`art: rollend`) rechnen ab dem letzten Nachweis, sonst ab `start`, sonst sofort fällig. `monate` = die letzten 6 Monate und der laufende
  (`{"m", "faellig", "erfuellt", "abweichung"}`).
- **`qs-nachweise`**: `{"id": "n…", "pruefung", "datum", "ergebnis": "io|abweichung", "bemerkung", "durch", "massnahme": "m…|", "erfasst",
  "storno": {"t", "von", "vonId", "grund"}|null}` – nie geändert oder gelöscht. Mit nur `qs.nachweis` nur für zugewiesene Prüfungen
  (`ausfuehrende` oder eigenes Kürzel als Zuständig/Vertreter) und nur eigene stornieren.
- **`qs-massnahmen`**: `{"id": "m…", "nr": "2026-001", "rev", "quelle": "intern|extern|kunde|behoerde|pruefung|reklamation|review|sonstige", "bezug", "kapitel",
  "anforderung", "bewertung": "|A|B|C|D|Major|KO", "anforderungText", "feststellung", "korrektur", "korrekturVerantwortlich",
  "korrekturFrist", "korrekturErledigt", "nachweisDoku", "ursache", "massnahme", "zustaendig", "frist", "erledigtAm",
  "status": "offen|in_arbeit|umgesetzt|wirksam|verworfen", "freigabeVon", "freigabeDatum", "freigabeNotiz",
  "wirksamkeit": {"t", "von", "vonId", "notiz"}|null, "pruefung": "p…|", "nachweisId": "n…|", "erfasst", "geaendert", "verlauf"}` – Aufbau
  des IFS-Maßnahmenplans; `wirksam`/`verworfen` nur mit `qs.freigeben` und Notiz.

Audit-Bericht (`qs_bericht`, `qs_bericht_excel`, GET `von`/`bis`, höchstens zwei Jahre, endet spätestens heute; `module/qs/bericht.php`)
liest nur: Kalender-Intervalle je Periode wie die Fälligkeit (gezählt im Monat des Periodenendes; eine Periode zählt, wenn sie zum
Stichtag `bis` vorbei ist oder schon einen Nachweis hat; Nachweise nach dem Stichtag zählen nicht), längere Intervalle als Fristenkette
(`eingehalten|verspaetet|ueberfaellig|offen|nie`), Abweichungen mit Maßnahme, Maßnahmen (bis zum Stichtag erfasst, im Zeitraum offen oder
abgeschlossen; Status Stand heute), Freigaben/Überprüfungen/Einziehungen und Handbuch-Änderungen im Zeitraum. „Ohne Änderung überprüft“
und Einziehungen kommen aus dem Dokument-`verlauf` (auch frühere und wieder aufgehobene; je Tag einmal), die Felder `ueberprueft` und
`eingezogen` (nur der letzte Stand) dienen als Rückfall. Excel ohne Formeln.

Verfahrensdokumentation nach GoBD (`module/qs/verfahren.php`, Aktionen `qs_verfahren*`, eigene sensible Rechte `qs.verfahren_sehen` →
`_bearbeiten` → `_freigeben`):

- **`qs-verfahren`**: `{"rev", "liste": [Dokumentation]}`, je Unternehmen eine: `{"id": "v…", "titel", "gesellschaft", "verantwortlich", "rev",
  "kopfRev", "abschnitte": [{"id": "a…", "teil": "allgemein|anwender|technik|betrieb|iks", "pos", "titel", "text", "hinweis", "systeme": ["s…"],
  "verweise": ["2.5-A01 Rechnungsbearbeitung"], "zustaendig", "fertig", "rev"}], "systeme": [{"id": "s…", "name",
  "art": "haupt|vor|neben|archiv", "zweck", "anbieter", "betrieb": "lokal|rz|cloud", "ort", "zustaendig", "sicherung", "schnittstellen", "seit",
  "bis", "rev"}], "fassungen": [{"nr", "datum", "gueltigAb", "grund", "freigegeben": {"t", "von", "vonId"}, "inhalt", "aenderungen": ["…"]}],
  "pruefungen": [{"datum", "fassung", "notiz", "t", "von", "vonId"}]}`.
- Der Arbeitsstand (Abschnitte, Systeme, Kopf) ist frei änderbar; **Fassungen sind unveränderliche Schnappschüsse** (GR-106): `inhalt` hält
  Kopf, die Teile mit Überschrift (`teile`, ältere Fassungen ohne: die heutigen), Abschnitte mit Nummer, IT-Systeme, die Namen zu den
  Kürzeln und zu jedem Verweis die an diesem Tag gültige Version des QM-Dokuments (`dok`, `nr`, `titel`, `version`, `datum`). Sie werden nie geändert oder gelöscht; eine Dokumentation mit Fassung lässt sich nicht löschen,
  ein IT-System aus einer Fassung nur „außer Betrieb“ setzen.
- Freigabe (`qs_verfahren_freigeben`, `grund`, `gueltigAb`): alle Abschnitte `fertig` mit Inhalt, „gültig ab“ nach dem „gültig ab“ der vorigen Fassung
  (derselbe Tag wird abgelehnt – sonst endete die vorige Fassung vor ihrem Beginn) und höchstens ein Jahr nach heute (Tippfehler im Jahr
  ließen sich nicht mehr korrigieren), kein Abschnitt ohne bekannten Teil, und
  es muss sich etwas geändert haben – `qs_vf_abweichung` vergleicht den Arbeitsstand mit der letzten Fassung (auch eine neue Version eines
  verknüpften QM-Dokuments zählt, ebenso ein Verweis, der bei der letzten Fassung noch kein Dokument traf und jetzt eines mit gültiger Version
  trifft: „jetzt verknüpft“) und liefert die Änderungsliste in Worten; sie wird als `aenderungen` gespeichert. Ohne Abweichung statt
  dessen `ohneAenderung: true` („ohne Änderung überprüft“, Frist 12 Monate).
- Antwort (`qs_vf_aus`): Fassungen ohne `inhalt`, dazu `gueltigBis`, `seitFassung` (Abweichung) und `ueberpruefung`; den Inhalt einer Fassung
  liefert nur der Export. Beide Lesewege schicken jede Fassung durch `qs_vf_fassung_sichtbar` (Audit run-3): ohne `qs.bearbeiten` fehlen
  QM-Dokumente geschützter Kapitel (1.5) in `inhalt.dokumente`, ihre Verweise zeigen nur den Text, und ihre Änderungszeilen („QM-Dokument
  <Nr> <Titel>: …“, zugeordnet über genau diesen Anfang aus `inhalt.dokumente`) entfallen. Gefiltert wird beim Lesen, gespeichert bleibt
  der volle Schnappschuss (GR-106) – das gilt so auch für ältere Fassungen.
- Export (`qs_verfahren_export`, GET `doku`; `module/qs/verfahren-export.php`, PDF über `lib/pdf.php`): `fassung=N` (0 = Arbeitsstand, auf jeder
  Seite als Entwurf gekennzeichnet) oder `von`/`bis` = Export für Prüfungen mit allen Fassungen, die im Zeitraum galten, und der Historie aller
  Fassungen; `dokumente=1` liefert ein ZIP mit den Dateien der verknüpften QM-Dokumente in der Version der jeweiligen Fassung – so,
  wie sie zum Zeitpunkt der Freigabe der Fassung an der Version hingen (`qs_vf_dateien_am`: später nachgetragene nicht, später entfernte schon).

Datenpaket (`qs_import`, mit `qs.verwalten`, `vorschau: true` schreibt nichts): `{"format": "stafl-qs", "version": 1, "kapitel", "personen",
"dokumente": [{… , "versionen": [{"nr", "datum", "aenderungen", "grund", "erstellt", "geprueft", "freigegeben"}]}], "handbuch", "pruefungen",
"massnahmen"}` – die höchste Version gilt, ältere sind `ersetzt`; Verknüpfungen mit Mitarbeitern und Zuweisungen enthält das Paket nicht.
Weil die höchste Version das Dokument **gültig** macht – derselbe Schritt wie „freigeben“ –, braucht ein Paket mit Versionen zusätzlich
`qs.freigeben` (sonst 403, auch in der Vorschau), und für diese Version gilt das 4-Augen-Prinzip: `erstellt` und `geprueft` dürfen nicht
dasselbe Kürzel nennen (Fehler je Eintrag in der Vorschau). Ältere Versionen bleiben Schnappschüsse, wie sie in der Excel stehen (GR-106).
Mit Fehlern wird nichts übernommen, in ein Modul mit Daten nur mit `ersetzen` (Einstellungen bleiben, Nachweise werden geleert); sobald in
der Dokumentenablage Dateien liegen, gar nicht mehr (409 – die Dateien gingen sonst verloren; die Vorschau nennt `dateien`). Echte Pakete
liegen nie im Repository (GR-007); Beispiel: `tests/fixtures/qs/datenpaket.json`.

#### QM-System: Dokumentenablage (Regeln, `module/qs/ablage.php`)

Die einzige Beschreibung der Regeln; Code-Kommentare verweisen hierher.

- **Wo die Metadaten stehen:** Dateien gelenkter Dokumente je Version in `qs-dokumente`; Dateien der Ordner, externen Dokumente und des
  Eingangs in `qs-ablage` (`ziel`); ältere `dateien` an Ordnern bleiben in `qs-dokumente` und werden mitgelesen. Die Dateien selbst liegen
  in der Dateiablage des Plattformkerns (`lib/dateiablage.php`, Bereich `qs`).
- **Stelle** (`qs_ablage_regel`): im Entwurf mit `qs.bearbeiten` – wer ablegt, zuordnet oder die Datei hochgeladen hat, kommt in
  `bearbeiter` (4-Augen-Prinzip); an freigegebenen und ersetzten Versionen nur nachtragen mit `qs.freigeben` (Lenkungsangaben gleich
  eingetragen), nie aus dem Eingang zuordnen; in Prüfung, verworfen oder eingezogen nichts. Grenzen: 1000 aktive Dateien je Version,
  10 000 je Ordner/externem Dokument, 20 000 im Eingang, 25 000 Einträge in `qs-ablage` (jeder Schreibvorgang schreibt das ganze Dokument;
  darüber wird `qs-ablage` geteilt, etwa je Kapitel).
- **Entfernen:** im Entwurf endgültig; an Versionen, Ordnern und externen Dokumenten nur `entfernt` vermerkt (Grund Pflicht). Im Eingang
  wird zugeordnet oder endgültig gelöscht; die Prüfsumme bleibt in `verworfen`, und nie wird eine Datei gelöscht, die `qs-dokumente` noch
  verwendet.
- **Sichtbarkeit:** Ordner, externe Dokumente und Versionen mit `qs.sehen`; der Eingang (Liste, Zahl, Download) nur mit `qs.bearbeiten` –
  dort liegen unsortierte, womöglich personenbezogene Unterlagen. Ebenso **alles** aus den Kapiteln in `QS_KAPITEL_BEARBEITER` samt
  Unterkapiteln (`qs.php`, heute 1.5 „Mitarbeiter“ und 1.5.x, Entscheidung des Inhabers 16.11.2026; Kennzeichen ist die Kapitel-Kennung,
  `qs_kapitel_geschuetzt`; dazu Ordnernamen mit dieser Nummer vorn, auch „1.5. …“ und „1.5_…“, `qs_name_geschuetzt`; der Ordner-Import lässt einen solchen obersten
  Ordner nie weg: Ordner-Dokumente und Einträge eines Bereichs
  mit solchem Titel, `qs_geschuetzt` – etwa „1.5 Mitarbeiter“ in Kapitel 90 einer zweiten Firma –, und Archivdateien, in deren `pfad` ein
  solcher Ordner steht, `qs_dateien_sichtbar` für Ordnerbaum, Ordner-ZIP, Ablage-Export und `qs_datei`): Dokumente, Dateien, Handbuch-Abschnitte, Prüfungen, Nachweise und Maßnahmen. Ausnahme: die
  eigene Prüfung (`qs_pruefung_meine`) mit ihren Nachweisen und die eigene Maßnahme (`qs_massnahme_meine`). Die eine Stelle für alle
  Lesewege ist `qs_sichtbar` (Liste und Suche, Zahlen, CSV, ZIP-Export, Audit-Bericht, Verfahrensdoku samt Export); `qs_dok_sichtbar` gibt
  für Dateien, Ordnerbaum, Ordner-ZIP und Organigramm-Vorschau 403. Das Protokoll nennt bei diesen Vorgängen nur die Kapitelnummer
  (`qs_protokoll_name`). Freigegebene Fassungen der Verfahrensdoku bleiben gespeichert vollständige Schnappschüsse (GR-106); ohne
  `qs.bearbeiten` liefern Oberfläche und Export sie ohne die Dokumente aus 1.5 (`qs_vf_fassung_sichtbar`, auch die Änderungszeilen).
  Verlaufstexte nennen Dateien aus solchen Unterordnern nur als „personenbezogene Datei“ (`qs_dok_dateien_sichtbar`); weil eine im Entwurf
  gelöschte Datei in keiner Liste mehr steht, merkt sich ihr Verlaufseintrag `datei` und `pfad` (optional, seit Audit run-3). Ältere
  Einträge ohne diese Felder bleiben, wie sie sind – eine Bereinigung wäre eine Datenmigration (Freigabe des Inhabers).
- **`pfad`** (`qs_pfad`): Unterordner relativ zum Ordner-Dokument (Archiv) bzw. zum gewählten Ordner (Eingang). `/`-getrennt, `\` teilt
  ebenfalls, Leerraum zusammengefasst, ohne Steuerzeichen und leere, `.`- und `..`-Teile, je Teil 120 Zeichen, höchstens 12 Teile und
  500 Byte (ganze Teile); leer = Feld fehlt. Nur Anzeige, Ordnerbaum und Suche, nie ein Pfad im Dateisystem; Zuordnen behält ihn.
- **Schreiben:** alles unter der Sperre `qs-dokumente`, ein Schreibvorgang je Dokument und Vorgang. Zuordnen an einen Ordner ändert nur
  `ziel`; in einen Entwurf wandert der Eintrag nach `qs-dokumente` (zuerst das Ziel, dann `qs-ablage`; steht er nach einem Abbruch schon im
  Entwurf, wird er nicht doppelt eingetragen, und Löschen im Entwurf entfernt die Datei nur, wenn sie nirgends mehr steht). Ein
  Verlaufseintrag je Vorgang; das Protokoll nennt Anzahlen, nie Datei- oder Ordnernamen. Das Datenpaket zählt `qs-ablage` selbst.
- **Ordner-Import** (nur der Server rechnet; Plan und Eintragen entscheiden jede Datei mit derselben Funktion `qs_import_datei`):
  1. Wurzel: Haben alle Pfade denselben ersten Ordner, der weder mit einer Kapitelnummer noch mit `_` beginnt noch `alt`/`alt_…` heißt
     noch wie ein Bereich, fällt er weg. Stehen darin Ordner mit Kapitelnummer, fragt die Vorschau ausdrücklich, wohin er gehört:
     Standard-Fleisch (dann fällt er weg), ein Bereich oder ein neuer Bereich (dann ist er selbst der oberste Ordner). Ohne Antwort sind
     diese Kapitelordner `offen`, und nichts startet (`offen` im Plan, `anlegen` → 422). Heißt er wie ein Bereich (Titel oder
     „Nr Titel“, auch mit `_` vorn), gilt dieser Bereich ohne Frage.
  2. Oberste Ordner: Die Wahl des Nutzers gilt immer. Ohne Wahl: ein Ordner, der genau wie ein Kapitel ohne `bereich` heißt (`<Nr>` oder
     `<Nr> <Titel>`, Groß-/Kleinschreibung und Trenner egal), ist dieses Kapitel (`genau`, Nummern und Archiv); ein anderer Ordner mit der
     Nummer (etwa „1.4 QS alt“, „1.4 Stand 2019“) ist ein Vorschlag nur für das Archiv des Kapitels – per Nummer ordnet er erst zu, wenn der
     Nutzer ihn ausdrücklich als „dieses Kapitel“ bestätigt; ein Ordner mit dem Namen eines Bereichs gehört zu diesem; sonst Eingang.
     Wählbar: Eingang, nicht übernehmen, ein Kapitel oder Bereich (Archiv), ein neuer Bereich (nur `qs.verwalten`; Kapitel mit
     `bereich: true` und Nummer 90 bis 99, damit eine ältere Fassung die Kapitelpflege weiter prüfen kann). Lose Dateien → Eingang.
  3. Gelenkte Dokumente per Nummer nur im Kapitelordner (`genau`): eine Datei direkt darin, deren Name ohne Endung mit der Nummer beginnt
     (Groß-/Kleinschreibung und führende Nullen egal) und deren Rest leer ist oder dem Titel entspricht (Trenner Leerzeichen, `_`, `-`);
     oder – nur wenn ganz oben in der Auswahl `Dokumentenliste.csv` liegt (eigener ZIP-Export) – eine Datei im Ordner exakt `Nr Titel`.
     Kapitel des Dokuments oder Anfang der Nummer = Kapitelordner. Dokumente in Bereichen zählen dabei nie, auch nicht über das
     Nummern-Präfix. Ziel: ein offener Entwurf geht vor (`dokument`), sonst die gültige Version (`nachtragen`, nur mit `qs.freigeben`);
     in Prüfung oder gesperrt → Eingang mit Grund.
  4. Freigaben je oberstem Ordner (`freigaben`): in gültige Versionen nur mit dem Häkchen `nachtragen` (Vorgabe aus), in Entwürfe mit
     `entwurf` (Vorgabe an; Entwürfe lassen sich löschen). Ohne Häkchen → Eingang („ohne Häkchen“). In der Vorschau abgewählte Dateien
     (`ohne`, „Ordnerpfad/Name“ wie gewählt) kommen ins Archiv. Der Plan nennt `kandidat` und `dok` je solcher Datei (Gruppen je Nummer).
  5. Archiv: ein Ordner-Dokument je Kapitel/Bereich und Unterordner der ersten Ebene; ein vorhandenes mit gleichem Titel (Groß-/Klein-
     schreibung und Leerraum egal) wird wiederverwendet. Dateien direkt im obersten Ordner → „Weitere Dateien“; tiefere Ebenen als `pfad`.
     Ist der oberste Ordner nicht genau das Kapitel bzw. der Bereich, steht sein Name vorn im `pfad` – so kommt kein Ordner auf einen
     anderen. `_alt`, `alt_…` usw. sind normale Unterordner, nie Fassungen. Eingezogener oder voller Ordner → Eingang.
  6. Übersprungen: Systemdateien (`.…`, `~$…`, `Thumbs.db`, `desktop.ini`, `.lnk`), ganz oben `Dokumentenliste.csv`/`Hinweise.txt`,
     im eigenen Export `_ältere Versionen`/`_Entwurf` im Ordner eines gelenkten Dokuments, nicht erlaubte Dateiart, leer, zu groß.
     Höchstens 30 000 Dateien je Lauf.
  7. Schon abgelegt: am Ziel gleicher `pfad`, Name und Größe, oder irgendwo der ganze Ordnerpfad mit Name und Größe (Eingang, auch nach dem
     Zuordnen). Beim Eintragen zusätzlich die Prüfsumme (gleich → `vorhanden`) und – nur für den Eingang – `verworfen` (früher gelöscht).
  8. Ablauf: Plan → anlegen (Bereiche und Ordner-Dokumente, alle Grenzen vor dem Schreiben geprüft; der Plan wird dabei nicht neu gerechnet)
     → Uploads mit `sammeln` und `herkunft` (nur der Ordnerpfad wie gewählt; fertige Uploads bleiben in der Dateiablage liegen) →
     `qs_import_eintragen` mit den Angaben wie beim Plan und dem erwarteten Status und der Version je Datei. Der Server entscheidet unter der
     Sperre neu; weicht das Ergebnis ab (Entwurf inzwischen freigegeben, Version ersetzt, Häkchen fehlt), kommt die Datei in den Eingang.
     Ein Bündel hat höchstens 100 Dateien und 40 MB Word/Excel-Nachträge (deren Lenkung läuft unter der Sperre), beides prüft der Server;
     die Grenze von 1 GB je Bündel hält nur der Browser ein. Word/Excel-Textteile über 8 MB oder mit mehr als 20 000 Textelementen liest das
     Modul nicht (`qs_xml_ersetzen`, vor dem Suchen gezählt – öffnende und schließende Tags einzeln, auch bei unausgeglichenem XML), ebenso
     nicht mehr als 8 MB geänderte Textteile je Datei zusammen (`qs_office_fuellen`): die Datei wird abgelegt, nur ohne Platzhalter und Lenkungsangaben. Was nicht
     abgelegt wird oder nach einem Abbruch nirgends gespeichert ist, entfernt das Ende der Anfrage (`qs_ablage_aufraeumen`, nach einem
     fatalen Fehler mitten in einer SQLite-Transaktion erst nach dem Zurücksetzen).
  9. Im Browser (`ordnerimport.js`): Pfade und Dateinamen zusammengesetzt (NFC, macOS liefert zerlegte Umlaute). Antwort zur Wurzel,
     Zuordnung und abgewählte Dateien merkt er sich je Fingerabdruck des gewählten Ordners (Name, Zahl der Dateien, Bytes) – ein anderer
     Ordner gleichen Namens bekommt keine Antwort vorab; die Häkchen nie.
- **Leser beider Ablageorte:** nur `qs_ablage_nach_ziel`, `qs_ordner_dateien`, `qs_ablage_belegt` und `qs_datei_suchen` lesen `dateien` an
  Ordnern und externen Dokumenten (`werkzeuge/qs_ablage_leser.py` prüft das in der Gruppe `qs_eingang`). Der Browser bekommt Zahlen
  (`ablageZahlen`) und Dateien (`qs_archiv`) vom Server.
- **Rückfall (GR-006):** Eine ältere Fassung kennt `qs-ablage` nicht – die Dateien sind dort unsichtbar, bleiben aber erhalten und sind nach
  der Rückkehr wieder da. Grenzen der älteren Fassung: „Datenpaket ersetzen“ zählt nur Dateien in `qs-dokumente` und kann Ordner-Dokumente
  ersetzen (die Archivdateien hängen dann an Kennungen, die es nicht mehr gibt); und sie erlaubt, ein Ordner-Dokument, dessen Dateien nur in
  `qs-ablage` liegen, zu einem gelenkten Dokument zu machen – danach zeigt der Ordnerbaum diese Dateien nicht mehr.

### Container-Import: Dokumente je Container (`module/containerimport/dokumente.php`, seit 20.11.2026)

- **`containerimport-dokumente`**: `{"rev", "updatedAt", "liste": [{"id", "sendung", "arten": ["<Art>", …], "name", "endung", "mime",
  "groesse", "sha256", "hochgeladen": {"t", "von", "vonId"}, "schnappschuss": {"partie", "akte", "container", "lieferant", "nummer"},
  "verlauf": [{"t", "von", "vonId", "was": "arten", "alt": […], "neu": […]}], "entfernt"?: {"t", "von", "vonId", "grund"}}],
  "checkliste": [{"sendung", "art", "noetig": true|false, "t", "von", "vonId"}]}`. Die Dateien liegen in der Dateiablage (Bereich
  `containerimport`); `id`, `groesse` und `sha256` sind der Verweis, den die Sicherung erkennt (`deploy/dateien_sichern.py`).
- **Arten:** Schlüssel aus `CI_DOKUMENTARTEN` (nie umbenennen, nur ergänzen), mindestens einer je Datei, gespeichert in der
  Reihenfolge dieser Liste; die erste bestimmt den Ordner im ZIP. Unbekannte Schlüssel einer späteren Version zeigt die Oberfläche
  mit ihrem Schlüssel. Der Vorschlag aus dem Dateinamen (`CI_DOK_VORSCHLAEGE`, JavaScript-Muster) wird nie gespeichert.
- **Nur anhängen:** Dateien werden nie gelöscht oder überschrieben; Arten ändern schreibt `verlauf`, Entfernen `entfernt` (Grund
  Pflicht), die Checkliste hängt Vermerke an – je Container und Art gilt der letzte. Felder einer späteren Version bleiben beim
  Schreiben erhalten (GR-006). Grenzen: 300 Dateien je Container, 20 000 im Dokument (jeder Schreibvorgang schreibt das ganze
  Dokument; darüber teilen, etwa je Jahr).
- **`containerimport-dokumente-zahlen`** (abgeleitet): `{"rev", "je": {"<sendung>": {"anzahl", "arten": {"<Art>": n},
  "nichtNoetig": ["<Art>"]}}}` – aktive Dateien je Container, eine Datei zählt bei jeder ihrer Arten. Geschrieben nur von
  `ci_dokumente_schreiben()` zusammen mit `containerimport-dokumente` (unter `EUDR_SPERRE`, Muster `qs-ablage-zahlen`); der Stand der
  Seite (`eudr_stand`) liest nur dieses Dokument. Fehlt es, zählt `ci_dokumente_zahlen_lesen()` aus dem Hauptdokument; das
  nächste Schreiben legt es wieder an.
- **Rückfall:** Eine ältere Fassung kennt die Dokumente nicht; Dateien und Metadaten bleiben unberührt. Das Dokument der Container
  (`containerimport-eudr-sendungen`) ändert sich durch Dokumente nicht.

### Container-Import: Befunde der Umrisse zwischengespeichert (`module/containerimport/eudr.php`, seit 22.11.2026)

- **Feld `geoBefunde` je Farmer** in `containerimport-eudr-betriebe` (additiv, GR-006):
  `{"fassung": <EUDR_BEFUNDE_FASSUNG>, "kennung": "<sha1 der Koordinaten>", "befunde": [{"stufe", "code", "text"}, …]}` – das
  Ergebnis von `geo_pruefen()` für genau diesen Umriss.
- **Warum:** `eudr_stand()` bildet `eudr_betrieb_sicht()` über alle gespeicherten Farmer ab und läuft in jeder Antwort des
  Moduls. Die Prüfung auf Selbstüberschneidung kostet je Umriss bis zu `GEO_MAX_VERGLEICHE` Kantenvergleiche (rund 0,15 s);
  bei `EUDR_MAX_PUNKTE` wären das bis zu 30 Umrisse je Antwort. Gerechnet wird deshalb beim Schreiben
  (`eudr_betriebe_schreiben`), gelesen über `eudr_geo_befunde()`.
- **Gilt nur passend:** andere `fassung` (die Prüfung liefert andere Befunde) oder andere `kennung` (die Geometrie wurde
  geändert) heißt neu rechnen; dasselbe bei fehlendem oder anders geschnittenem Feld. Ausgeliefert wird es nie – 
  `eudr_betrieb_sicht()` entfernt es und liefert die Befunde wie bisher unter `befunde`.
- **Rückfall:** Eine ältere Fassung kennt das Feld nicht, rechnet wie bisher und lässt es beim Schreiben unberührt
  (`+ ($alt ?? [])`-Muster bzw. unveränderte Felder). Ändert sich `geo_pruefen`, muss `EUDR_BEFUNDE_FASSUNG` hochgezählt werden.

### Container-Import: Gesamtgrenzen der Kalkulationen (`module/containerimport/kalkulation.php`, seit 22.11.2026)

- `containerimport-kalkulationen` wird bei jedem Zugriff ganz gelesen und ganz geschrieben. Die Grenzen je Eintrag (300
  Positionen, 12 Teile, 100 Fassungen) ergeben zusammen ein Vielfaches der Speichergrenze eines Prozesses (128 MB), deshalb
  zusätzlich **`CI_KALK_MAX_EINTRAEGE` = 400** und **`CI_KALK_MAX_POSITIONEN_GESAMT` = 9000** (Positionen aller Fassungen aller
  Einträge). Geprüft in `ci_kalk_speichern` **und** `ci_kalk_festschreiben` (das Festschreiben ergänzt das Ergebnis und
  vergrößert die Fassung noch einmal); darüber 422 statt eines Speicherabbruchs mit HTTP 500.
- **Gemessen** (Dateibetrieb, `memory_limit = 128M`): eine endgültige Fassung mit 300 Positionen ist 0,2 MiB JSON, der
  Spitzenbedarf einer Schreibaktion rund das Achtfache der Dokumentgröße; ab etwa 17 MiB Dokument bricht sie ab. 9000
  Positionen sind rund 6 MiB Dokument und 48 von 128 MiB Spitzenbedarf.
- **Antwort der Schreibaktionen** bildet die Übersicht aus dem schon gelesenen Dokument (`ci_kalk_uebersicht($doc)` innerhalb
  der Sperre), nicht aus einem zweiten vollständigen `store_read`: sonst brach der Vorgang erst **nach** `store_write` ab – die
  Fassung war gespeichert, der Nutzer sah 500, und jeder weitere Versuch vergrößerte das Dokument.
- **Aufräumweg:** `deploy/ci-kalkulationen-auslagern.php` (nur auf dem Server). Ohne Angaben zeigt es die Größe je Container;
  mit `--export <datei>` schreibt es das ganze Dokument als JSON und liest es zur Gegenprobe wieder ein; erst mit
  `--entfernen <sendung-id>[,…]` entfernt es diese Kalkulationen aus dem Dokument – nur, wenn sie noch genau so im Export stehen
  (eine seither gespeicherte Fassung bricht ohne Änderung ab; Exportdatei nur für den Besitzer lesbar). Ohne geprüften Export wird nichts entfernt –
  die Exportdatei ist das Archiv dieser Vorgänge (GoBD) und gehört in die Sicherung. Eine vorhandene Datei überschreibt das
  Skript nie, denn früher entfernte Fassungen stehen nur noch dort: Mit anderem Stand bricht es ab und verlangt einen neuen
  Dateinamen; alle Exportdateien aufheben. Die Anwendung selbst löscht nie eine Fassung.

### Container-Import: Umrisse abgeschlossener Bewertungen (`module/containerimport/eudr.php`, seit 23.11.2026)

- **Warum:** Jeder Abschluss kopierte die Farmer samt Umriss in `abschluss.betriebe` von `containerimport-eudr-sendungen`.
  Jede Aktion des Moduls liest dieses Dokument ganz. Ab rund 400 000 Punkten brach `store_read` mit einem Speicherfehler ab
  (HTTP 500 für Container-Import, Tracking, Dokumente und Kalkulation). Eine Gesamtgrenze (KERN-3, 100 000 Punkte) hätte
  nach rund 50 Abschlüssen jeden weiteren Abschluss verweigert; sie ist wieder entfernt.
- **`containerimport-eudr-schnappschuss/<Kennung>`** (je Abschluss ein Dokument, `eudr_schnappschuss_ablegen`):
  `{"sendung": "s…", "wer": {"t", "von"}, "betriebe": [<Sichten der Farmer samt "geometrie">]}`. Einmal geschrieben, nie
  geändert oder gelöscht (GoBD, GR-106); die Kennung `a…` ist neu je Abschluss. Höchstens `EUDR_MAX_PUNKTE` Punkte, weil die
  Farmer eines Containers eine Teilmenge aller Farmer sind (gemessen: 150 000 Punkte sind 3,4 MiB, Lesen und Export 48 von
  128 MiB vor der Prüfsumme über die gespeicherte Form; diese hält die Farmer beim Prüfen kurz ein zweites Mal im Speicher,
  bei Höchstgröße synthetisch gemessen rund 38 MiB mehr, geschätzt 86–90 von 128 MiB – Stand 23.11.2026).
- **Am Container** steht nur noch `abschluss.betriebe` gekürzt (`eudr_farmer_kurz`) und `abschluss.schnappschuss`
  = `{"id", "sha256"}`. `sha256` ist über `json_encode` der Farmer in ihrer gespeicherten Form gebildet (`eudr_schnappschuss_summe`: einmal durch
  `json_decode` und zurück – `-0.0` schreibt `json_encode` als `-0`, gelesen wird daraus `0`, etwa bei der Mitte einer Fläche am
  Äquator; für alle übrigen Werte dieselbe Summe wie zuvor).
  `eudr_schnappschuss_betriebe` liest die Umrisse und prüft dabei die Prüfsumme; fehlt das Dokument oder passt sie nicht,
  antworten Export und Karte mit 500 und einem Hinweis statt mit veränderten Umrissen.
- **Ältere Abschlüsse** (ohne `schnappschuss`) tragen die Umrisse weiter eingebettet und werden so gelesen (GR-006). Es gibt
  keine Migration; Wiederöffnen verschiebt einen Abschluss wie bisher nach `fruehere`, ein neuer Abschluss legt ein neues
  Dokument an. Frühere Abschlüsse verweisen weiter auf ihr Dokument (auch wenn `fruehere[*].betriebe` nach
  `EUDR_MAX_FRUEHERE` entfällt).
- **Gekürzt seit 26.12.2026:** Am Container bleibt je Farmer nur, was Liste, Druck, Gesamtprüfung und Auswertung lesen (Name,
  Nummern, Lage, Fläche, Bewertung, Ampel, Datum und Entwaldung des Berichts, Portal und Datum der Gegenprüfungen). Vorher
  standen dort auch Quelle, Befunde und zweimal alle Gegenprüfungen samt Bemerkung. Gemessen mit `memory_limit = 128M` und je
  14 Farmern: vorher 350 Abschlüsse 16,5 MiB Dokument und 118 MiB Spitze, bei 400 Speicherabbruch; jetzt 800 Abschlüsse 8,3 MiB
  und 114 MiB, bei 1.000 Speicherabbruch. Die Grenze ist also verschoben, nicht aufgehoben: Dafür müsste der Stand der Seite
  abgeschlossene Container ohne ihre Farmer liefern. Ältere Abschlüsse bleiben, wie sie sind (keine Migration).
- **Leser:** Der Stand der Seite (`eudr_sendung_sicht`) liefert die Farmer jedes Abschlusses ohne Umriss. Die Karte im Fenster
  „Container“ holt sie mit `containerimport_eudr_schnappschuss` (GET `sendung`, Recht „EUDR ansehen“), der Export für TRACES
  liest sie über `eudr_schnappschuss_betriebe` (ohne die aktuellen Farmer zu lesen). Druck, Liste und Gesamtprüfung brauchen
  keinen Umriss.
- **Gemessen** (`memory_limit = 128M`, alle Bibliotheken geladen, 100 Farmer zu 200 Punkten, je Container 10 Farmer):
  vorher bei 120 Abschlüssen 6,6 MiB Dokument, Stand 90 MiB Spitze und 7,4 MiB Antwort, bei 200 Abschlüssen Speicherabbruch;
  nachher bei 200 Abschlüssen 1,9 MiB Dokument, Stand und Abschluss 32 MiB Spitze, 2,9 MiB Antwort.
- **Rückfall auf eine Vorversion:** Daten werden nicht beschädigt – sie liest alle Container weiter und schreibt den Verweis
  beim Speichern unverändert zurück. Bei Abschlüssen ab diesem Stand sieht sie aber keine Umrisse: Ihre Karte im Fenster
  „Container“ bricht mit einem TypeError ab (Browser-Konsole), ihr Export liefert die Farmer mit `"geometry": null` – diese
  Datei nicht bei TRACES einreichen. Liste, Profil, Druck und Gesamtprüfung zeigt sie wie gewohnt. Nach der Rückkehr ist alles
  wieder da (geprüft mit dem Stand vor KERN-3b gegen Daten dieses Stands).
- **Sicherung:** Die Dokumente liegen im Dateibetrieb im Unterordner `containerimport-eudr-schnappschuss/` und kommen mit
  `deploy/sichern.sh` ins Archiv; im SQLite-Betrieb stehen sie in der Datenbank und damit im Abzug (`deploy/datenbank.py
  snapshot`). Beides am 23.11.2026 mit einem Wegwerf-Ordner geprüft.

## 5.4 Datenverantwortung (GR-101)

Jedes Dokument hat **genau einen Eigentümer** (ein Modul). Eingetragen in `regeln/datenverantwortung.toml`:

```toml
[[dokument]]
name = "stammdaten"
eigentuemer = "verwaltung"
leser = ["angebot", "bestand"]   # master_save (aktionen/bestand.php) speichert über stammdaten_speichern() der Verwaltung
schutz = "intern"
beschreibung = "Artikelstammdaten (Bezeichnung, Fleischart, Herkunft, Zustand, VK-Gruppe, GTIN)"
```

| Feld | Bedeutung |
| --- | --- |
| `eigentuemer` | Modul, das das Dokument schreibt und sein Format verantwortet |
| `leser` | Module, die es lesen dürfen (der Plattformkern darf für Betrieb, Sicherung, Diagnose alles lesen) |
| `schreiber` | Module, die es zusätzlich schreiben dürfen – nur über Funktionen des Eigentümers; Vermerk „Altbestand“ = heutige Querzugriffe, die beim Umzug in Module ersetzt werden |
| `schutz` | `oeffentlich` (gefiltert an Besucher), `intern` (Mitarbeiter), `vertraulich` (Preise, Kontaktdaten; nur mit Recht), `geheim` (Hashes, Schlüssel, Sitzungen; nie in Antworten oder Protokollen) |
| `historie` | wie frühere Stände gegen spätere Stammdatenänderungen geschützt sind (GR-106) |
| `art`, `pflege` | nur bei Stammdaten und Einstellungen: Art und der eine Weg im Menü, auf dem der Betrieb die Angabe ändert (GR-114, geprüft von `werkzeuge/struktur.py register`) |
| `dynamisch` | Name wird im Code berechnet und ist für die automatische Prüfung unsichtbar |

`werkzeuge/regeln.py` prüft in der CI die Aufrufe `store_read`/`store_write`/`store_delete`/`with_lock` im Code gegen
diese Tabelle. Was ein Modul besitzt und liest: `python3 werkzeuge/regeln.py modul <id>`.

**Schnittstellen statt Durchgriff.** Fremde Daten werden über Funktionen des Eigentümers gelesen oder geschrieben:

| Nutzer | Funktion des Eigentümers | Eigentümer |
| --- | --- | --- |
| CRM | `customers_load()`, `vertreter_load()`, `kundengruppen_load()`; Angebotsnamen über `customer_offers()`, `offer_def()` | Verwaltung, Angebot |
| HR | `users_load()`, `nutzer_hat_zugang()`, `mitarbeiter_ohne_zugang_anlegen()` | Plattformkern |
| Marketing | `users_load()`, `may()` (Verantwortliche = Mitarbeiter mit `marketing.bearbeiten`) | Plattformkern |
| Controlling | `vertreter_load()`, `gruppen_load()` (Kundengruppen, VK-Gruppen), `customers_load()` (Firma, Ort, Vertreter, Kundengruppe), Artikelstammdaten (Name, VK-Gruppe, Fleischart) – nur lesend für Umsatzstatistik und Umsatzauswertung | Verwaltung |
| Bestand (`master_save`) | `stammdaten_speichern()` (`module/verwaltung/import.php`) | Verwaltung |
| Container-Import | `bestand_partien()` (`lib/bestand.php`): Zeilen der Bestandsliste mit Partie, Menge, Kolli, MHD, Ankunft, Status – nie EK; Aufrufer prüft `bestand.sehen` | Bestand |
| Importzentrale | Importverträge `module/<modul>/import.php` der Eigentümer | jeweiliges Modul |

Regeln für eigene Änderungen:

- Neues Dokument → im selben PR in `regeln/datenverantwortung.toml` eintragen (die CI lehnt sonst ab) und
  `python3 werkzeuge/doku.py erzeugen` für [referenz/daten.md](referenz/daten.md).
- Neuer Querzugriff (neuer `leser`/`schreiber`) ist koordinationspflichtig: eigener PR mit Abschnitt „Koordination“.
- Ändert der Eigentümer eine Schnittstelle, nennt der PR alle Nutzer und erweitert nur (alte Aufrufe bleiben gültig).
- Historische Vorgänge (Bestellwünsche, CRM-Aktivitäten, Versionen, Preisverlauf) speichern Schnappschüsse; spätere
  Stammdatenänderungen dürfen sie nicht verändern (GR-106).

Stand: 2026-10-24
