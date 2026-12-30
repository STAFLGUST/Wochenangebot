# 3 · Server (PHP-API)

Dieses Kapitel erklärt, wie der Server eine Anfrage verarbeitet, wie eine Aktion aufgebaut ist und welche
Bausteine (Antworten, Speicherschicht, E-Mail, Protokoll, Schutz, Konfiguration) es dafür gibt. Welche Datei was enthält,
steht in [architektur.md](../architektur.md) und [referenz/dateien.md](referenz/dateien.md); jede Aktion mit Recht und
Datei in [referenz/api.md](referenz/api.md). Anmeldung, CSRF und Rechte vertieft
[Kapitel 4](04-anmeldung-rechte.md), die Speicher-Dokumente [Kapitel 5](05-daten.md).

Grundsätze: PHP 8.3, `declare(strict_types=1)`, kein Framework, kein Composer, kein Build-Schritt. Eine einzige
Einstiegsdatei `app/api/index.php`; alle Aktionen heißen `/api/?action=<name>`, Antworten sind JSON.

## 3.1 Ablauf einer Anfrage

`app/api/index.php` arbeitet die Schritte in genau dieser Reihenfolge ab. Jeder Schritt kann die Anfrage mit
`fail()`/`respond()` beenden (beide rufen `exit`).

1. **Grundeinstellungen:** `WA_API` definieren (Bibliotheken prüfen `defined('WA_API')`, sonst 404),
   `display_errors` aus, `X-Powered-By` entfernen, Zeitzone `Europe/Berlin` (gespeichert wird weiter in UTC über
   `now()`/`gmdate`).
2. **Konfiguration und Grunddateien:** `$CFG = require config.php`, dann `geo.php`, `ort.php`, `mail.php`;
   `$DATA` = `data_dir` aus der Konfiguration; danach `storage.php`, `orders.php`, `order_outbox.php`. Konstanten
   `CATEGORIES`, `CONDITIONS`, `PRICE_STATUS`.
3. **Kopfzeilen und Fehlerbehandlung:** `Content-Type: application/json`, `X-Content-Type-Options: nosniff`,
   `Referrer-Policy: same-origin`. Ein `set_exception_handler` ruft `store_rollback()`, schreibt die Meldung ins
   Server-Protokoll (`error_log`) und antwortet 500 mit „Interner Fehler auf dem Server.“ – nie mit Details.
4. **Bibliotheken** aus `lib/` in fester Reihenfolge: `kern`, `nutzer`, `rechte`, `sicherheit`, `sitzung`, `oidc`,
   `passkey`, `protokoll`, `angebote`, `kunden`, `kundenmail`, `fracht`, `einzelangebote`, `benachrichtigung`, `einkauf`,
   `diagnose`, `auswertung`, `preisverlauf`, `bestand`, `firewall`, `integritaet`, `geraete`, dann die erzeugten Listen
   `aktionen-liste.php` und `module-liste.php`, danach `module.php`, `herkunft.php`. Anschließend die Importverträge
   (`module/verwaltung/import.php`, `module/bestand/import.php`, `module/angebot/import.php`,
   `module/verwaltung/importzentrale.php`) und die Fachmodule (`module/hr/*.php`, `module/crm/crm.php`).
5. **Aktion bestimmen:** `$action = $_GET['action']`, `$AKTION = AKTIONEN[$action] ?? null`. Unbekannte Aktionen
   (`null`) gelten als nicht öffentlich und nicht schreibend und enden später mit 404.
6. **`herkunft_pruefen($AKTION, $method)`** (`lib/herkunft.php`, GR-109): `Sec-Fetch-Site` außer `same-origin`/`none`
   → 403; bei Methoden außer GET/HEAD muss ein mitgesendeter `Origin` genau `Schema://Host` sein. Ohne diese
   Kopfzeilen (App, Server-zu-Server) gilt der übrige Schutz. Ausnahme nur mit Registerfeld `fremde_herkunft`
   (heute `abmelden1`). Bewusst vor der Firewall: abgewiesene fremde Anfragen zählen nicht als Treffer.
7. **`host_pruefen($AKTION)`**: Nur auf Keycloak-Hosts (`WA_OIDC=1`) mit gesetztem `WA_OBERFLAECHE`. Aktionen einer
   Oberfläche mit eigener Seite (heute `hr.intern`, `crm.intern`) gibt es nur auf ihrem Host; dort sonst nur
   Plattform-Aktionen mit `wartung_frei`. Sonst 404.
8. **`fw_guard($action)`** (`lib/firewall.php`): gesperrte Adresse (Sperrliste, automatische Sperre, Bedrohungsliste)
   → 403 mit `Retry-After`, außer für interne/freigegebene Adressen und angemeldete Mitarbeiter; Angriffsmuster
   (`FW_MUSTER`, `FW_WERKZEUGE`) → 403 bzw. nur protokolliert. Registriert `fw_nachher` (Fehlerbremse, Live-Verkehr) als
   Shutdown-Funktion. Die Falle `waf_probe` wird hier nicht geprüft. Unbekannte Funktionsnamen aus der Köderliste
   (`abwehr_koeder`) zählen als Treffer und antworten wie jede unbekannte Aktion. Steht vor den
   folgenden Abweisungen, sonst ließen sich Funktionen ungebremst durchprobieren (Befund 26.12.2026).
9. **Schreibschutz:** Ist die Aktion schreibend (`schreibend = true`, oder `"post"` bei POST), muss die Methode POST
   sein (sonst 405) und `Content-Type` mit `application/json` beginnen (sonst 415).
10. **Stilllegung des alten Eingabebereichs:** Gilt `eigene_anmeldung_stillgelegt()` (Host ohne `WA_OIDC`, aber
   `WA_EIGENE_ANMELDUNG=aus`), beantwortet der Server alle nicht öffentlichen Aktionen außer `status` und `logout` mit
   410 und `code: "umgezogen"` plus `ziel` (neue Adresse aus `eingabe_adresse()`).
11. **`lokale_anmeldung`:** Aktionen mit eigenem Anmeldeverfahren (Passwort, zweiter Faktor, Passkey,
    Kunden-Anmeldung) sind auf Keycloak-Hosts gesperrt: 403 (GR-110).
12. **Öffentlich oder Eingabebereich:** `$isPublic` = Registerfeld `oeffentlich`, außer `offer` mit `draft`. Ruft
    eine angemeldete Mitarbeitersitzung ein nicht öffentliches Angebot ab (Kundenangebot oder Wochenangebot ohne
    `std_public()`), gilt die Anfrage als Eingabebereich.
13. **Ländersperre:** Mit `geoEnabled` und (`!$isPublic` oder `geoScope = all`) prüft `geo_blocked(client_ip(), $S)`;
    Treffer werden gezählt (`geo_count`) und mit 403 abgewiesen. Nie gesperrt: freigegebene Adressen (`adminIps`) und
    interne Adressen (privat/reserviert, z. B. Prüfabrufe der Anwendung). Öffentliche Adressen ohne erkennbares Land
    (`geo_land_unbekannt`) sperrt nur der Modus „nur ausgewählte Länder erlauben“ – gezählt als `??` (Entscheidung des
    Inhabers 03.11.2026); fehlt die Länderdatenbank, sperrt sie nichts.
14. **Kunden-Wartung:** Aktionen mit `kunden_wartung` antworten bei aktivem Dokument `wartung` ohne
    Mitarbeitersitzung 503 mit `wartung: true`, `error`, `until` und `Retry-After: 600` (GR-009).
15. **IP-Freigabe des Eingabebereichs:** Nicht öffentlich und `ipEnabled` mit Liste `adminIps`: andere Adressen → 403.
    Ausgenommen: der Notzugang (`notzugang_host()`) und `status` auf dem Host ohne Eingabebereich (Kundenseite). Diesen
    Status fragt die Gesundheitsprüfung nach jedem Release von der internen Adresse des Servers ab; er enthält dort nie
    Mitarbeiterdaten. Bis 28.12.2026 galt die Ausnahme nicht: mit eingeschalteter IP-Freigabe ging jedes Release zurück.
16. **`modul_durchsetzen($AKTION)`** (`lib/module.php`, GR-102/GR-107): Ist die Oberfläche der Aktion für diesen
    Nutzer nicht zugänglich, antwortet der Server 503 (Wartung, `bereich`, `until`, `Retry-After: 600`) oder 404
    („Dieser Bereich ist nicht verfügbar.“). Ausgenommen: öffentliche Aktionen und `wartung_frei`.
17. **`modul_zugang_durchsetzen($AKTION)`** (`lib/rechte.php`, GR-103): Ohne `<modul>.zugang` für das Modul des Hosts
    bzw. der Aktion → 403 mit `code: "kein_modulzugang"`. Ausgenommen: öffentlich, `wartung_frei`, Module `plattform`
    und `dashboard`, gemeinsamer Eingabebereich `angebot.eingabe` ohne eigenen Host.
18. **Aktionen ausführen** in einem `try`: zuerst `orders_action($action)` (Bestell-API), dann der Reihe nach die
    Dateien `aktionen/angebote.php`, `kundenportal`, `mail`, `kundenverwaltung`, `zugang`, `passkey`, `bestand`,
    `einkauf`, `verwaltung`, `entwurf`, `preisverlauf`, `auswertung`, `app`, `kundengruppen`, `einzelangebote`, `schutz`,
    `integritaet`, `module`, `importzentrale`, `hr`, `crm`. Die passende Aktion endet mit `respond()`/`fail()`.
19. **Keine Aktion passte:** `fail('Unbekannte Aktion.', 404)`.
20. **Fehlerbehandlung:** `InvalidArgumentException` → `store_rollback()` und 422 mit der Meldung der Ausnahme. Jede
    andere Ausnahme fängt der Handler aus Schritt 3 (500).

```mermaid
flowchart TD
  A[Anfrage /api/?action=…] --> B[Konfiguration, lib/, module/ laden]
  B --> C{herkunft_pruefen}
  C -- fremd --> X403[403]
  C --> D{host_pruefen}
  D -- falscher Host --> X404[404]
  D --> E{schreibend?}
  E -- nicht POST / kein JSON --> X405[405 / 415]
  E --> F{alter Eingabebereich stillgelegt?}
  F -- ja, nicht öffentlich --> X410[410 umgezogen]
  F --> G{lokale_anmeldung auf Keycloak-Host?}
  G -- ja --> X403b[403]
  G --> H[fw_guard: Sperrliste, Firewall]
  H --> I[Ländersperre, Kunden-Wartung, IP-Freigabe]
  I --> J[modul_durchsetzen: Freigabe, Wartung je Oberfläche]
  J --> K[modul_zugang_durchsetzen: modul.zugang]
  K --> L[orders_action, aktionen/*.php]
  L -- respond/fail --> OK[JSON-Antwort]
  L -- keine passende Aktion --> X404b[404 Unbekannte Aktion]
  L -- InvalidArgumentException --> X422[Rollback, 422]
  L -- andere Ausnahme --> X500[Rollback, 500]
```

Wichtig: Die Schritte 6–17 sind **Vorprüfungen**. Sie ersetzen nie die Rechteprüfung in der Aktion selbst
(GR-103) – auch nicht `modul_zugang_durchsetzen`.

## 3.2 Aufbau von `app/api/`

| Ort | Inhalt | Regel |
| --- | --- | --- |
| `index.php` | Einstieg, Prüfreihenfolge oben | koordinationspflichtig (API-Einstieg) |
| `lib/laden.php` | lädt Einstellungen, Speicherschicht und alle Funktionsdateien – für `index.php` und den Dienst `postausgang.php` | neue Funktionsdateien hier eintragen; koordinationspflichtig |
| `postausgang.php` | Dienst „postausgang“ (nur Kommandozeile, ADR-007): verschickt die Versandaufträge der Kundenseite | `fail()`/`respond()` werfen dort `WaAntwort` statt den Prozess zu beenden |
| `lib/*.php` | Bibliotheken nach Fachbereich: nur Funktionen und Konstanten, keine Ausgabe beim Einbinden | beginnen mit `if (!defined('WA_API')) { http_response_code(404); exit; }` |
| `aktionen/*.php` | Aktionen je Fachbereich: `switch ($action) { case '…': { … } }` bzw. `if ($action === '…')` | jede Aktion endet mit `respond()`/`fail()` |
| `module/<modul>/` | Fachcode der Module (z. B. `module/hr/urlaub.php`, `module/crm/crm.php`, Importverträge `module/<modul>/import.php`) | neuer Fachcode gehört hierher (`pfade_geplant` in `regeln/module.toml`), nicht in gemeinsame Dateien |
| `lib/aktionen-liste.php` | Konstante `AKTIONEN`, erzeugt aus `regeln/aktionen/*.toml` | **nie von Hand ändern**: `python3 werkzeuge/regeln.py erzeugen` |
| `lib/module-liste.php` | `MODULE`, `RECHTE_MODUL`, `MODUL_FREIGABE_ERLAUBT`, `MODUL_REGELN`, erzeugt aus `regeln/module.toml`, `regeln/wartung.toml` | **nie von Hand ändern**; bei Rebase-Konflikt neu erzeugen |
| `storage.php` | Speicherschicht (3.5) | koordinationspflichtig; Schutz über `SCRIPT_FILENAME`-Prüfung (auch von Wartungsskripten eingebunden, deshalb nicht `WA_API`) |
| `mail.php`, `geo.php`, `ort.php` | SMTP-Client, Länder- und Ortsdatenbank | Schutz über `SCRIPT_FILENAME`-Prüfung statt `WA_API` |
| `lib/abruf.php` | gemeinsame Helfer für Abrufe nach außen (3.8); `geo.php` lädt sie als erste, deshalb braucht kein Modul einen eigenen Einbindeweg | ebenso `SCRIPT_FILENAME`-Prüfung |
| `orders.php`, `order_outbox.php`, `config.php` | Bestell-API v1, Versandaufträge (3.9) und Einstellungen | ebenso `SCRIPT_FILENAME`-Prüfung |

Jede PHP-Datei in der Webwurzel trägt eine Selbstsperre: Bibliotheken unter `lib/` und `aktionen/` die `WA_API`-Zeile, die
eingebundenen Dateien daneben die Zeile
`if (realpath((string)($_SERVER['SCRIPT_FILENAME'] ?? '')) === __FILE__) { http_response_code(404); exit; }`.
Ein direkter Aufruf endet damit in 404 statt in einer leeren Antwort (22.11.2026 für `config.php`, `storage.php`,
`orders.php`, `order_outbox.php` nachgezogen).

Aktionsdateien werden im globalen Gültigkeitsbereich eingebunden: `$action`, `$method`, `$CFG`, `$AKTION` stehen zur
Verfügung. Jede Aktion steht in `regeln/aktionen/<modul>.toml` (Felder: [regeln/aktionen/LIESMICH.md](../../regeln/aktionen/LIESMICH.md));
die CI lehnt nicht registrierte oder verwaiste Aktionen ab. Checkliste für eine neue Aktion:
[Kapitel 4.7](04-anmeldung-rechte.md#47-checkliste-neue-aktion-schreiben).

## 3.3 Muster einer Aktion

Beispiel `master_save` (Artikelstammdaten speichern) aus `aktionen/bestand.php` – die Aktion prüft Anmeldung, Recht
und CSRF, liest den Inhalt und übergibt an die Funktion des Daten-Eigentümers (Verwaltung, GR-101):

```php
case 'master_save': {
    $me = require_perm('stammdaten.bearbeiten', true);   // angemeldet + Recht + CSRF (true = schreibend)
    $b = body();                                          // JSON-Inhalt, höchstens 6 MB
    [$m, $d] = stammdaten_speichern($b['articles'] ?? null, (int)($b['rev'] ?? -1), $me);
    if ($d) audit('master', 'Stammdaten bearbeitet', array_slice($d, 0, 2000), null, true);
    respond(['ok' => true, 'rev' => $m['rev'], 'updatedAt' => $m['updatedAt']]);
}
```

Die Funktion des Eigentümers (`module/verwaltung/import.php`) prüft, sperrt, vergleicht die Revision und schreibt:

```php
function stammdaten_speichern($articles, int $rev, array $me): array
{
    $articles = clean_master($articles);                  // Prüfung: wirft InvalidArgumentException → 422
    return with_lock('stammdaten', function () use ($rev, $articles, $me) {
        $cur = store_read('stammdaten') ?: ['rev' => 0, 'articles' => []];
        if ($rev !== (int)$cur['rev']) fail('Die Stammdaten wurden inzwischen an anderer Stelle geändert. Bitte die Seite neu laden.', 409);
        $m = ['rev' => (int)$cur['rev'] + 1, 'updatedAt' => now(), 'updatedBy' => $me['name'], 'articles' => $articles];
        store_write('stammdaten', $m);
        return [$m, master_changes($cur['articles'], $articles)];
    });
}
```

Die Bausteine im Einzelnen:

| Baustein | Funktion | Hinweise |
| --- | --- | --- |
| Anmeldung | `require_auth(bool $write = false, string $role = 'viewer')` | 401 ohne Sitzung; setzt `Cache-Control: private, no-store`; mit `$write = true` Prüfung von `X-CSRF-Token` (403) |
| Recht | `require_perm('<modul>.<recht>', $write)`, `may($me, '…')` | 403 „Dafür fehlt Ihnen die Berechtigung …“ |
| Bestätigung | `require_admin_confirmation('<aktion>')`, `require_perm_confirmed('<recht>', '<aktion>')` | Schlüssel aus `BESTAETIGUNG` (`lib/sicherheit.php`); 403 `confirmation_required`, auf Keycloak-Hosts erneute Anmeldung (`reauth_required`) |
| Kunde | `current_customer()`, `require_customer_csrf()` | getrennt von Mitarbeitern (GR-003, GR-104) |
| Eingabe | `body()`, `s($v, $max, $allowEmpty)`, `clean_price()` und die `clean_*`-Funktionen der Fachbereiche | nie `$_POST`; ungültige Werte → `InvalidArgumentException` oder `fail(…, 422)` |
| Sperre | `with_lock('<dokument>', fn)` | um jedes Lesen-Ändern-Schreiben (3.5) |
| Speichern | `store_read`, `store_write` | nur eigene Dokumente oder erlaubte Querzugriffe (GR-101) |
| Konflikt | Revision `rev` vergleichen | 409 statt stillem Überschreiben |
| Protokoll | `audit($art, $text, $aenderungen, $wer, $zusammenfassen)` | 3.7 |
| Antwort | `respond([...])`, `fail($text, $status)` | 3.4 |

Lesende Aktionen setzen bei Bedarf `header('Cache-Control: no-store')`; `require_auth` setzt bereits
`private, no-store`.

## 3.4 Hilfsfunktionen, Antwortformat, Statuscodes

`lib/kern.php`:

| Funktion | Zweck |
| --- | --- |
| `respond(array $data, int $status = 200)` | `store_commit()`, Statuscode, JSON (`JSON_UNESCAPED_UNICODE`), `exit` |
| `fail(string $msg, int $status = 400)` | `respond(['ok' => false, 'error' => $msg], $status)` |
| `body()` | `php://input` lesen, über 6 MB → 413, kein JSON-Objekt → 400 „Ungültige Anfrage.“ |
| `s($v, int $max, bool $allowEmpty = true)` | Text, Zahl → bereinigter Text (Leerraum zusammengefasst, getrimmt, auf `$max` Zeichen gekürzt); anderes → `null`; leer und `$allowEmpty = false` → `null` |
| `clean_price($p, $where)` | Preis `{status: value|request|none, value?, raw?, label?}`; Fehler → `InvalidArgumentException` |
| `now()` | Zeitpunkt in UTC, `2026-01-05T08:00:00Z` |
| `utc_monat($versatz, $t)` | Monat `JJJJ-MM` in UTC (Monatsdateien des Protokolls) |
| `testumgebung()` | `WA_TESTUMGEBUNG === '1'` |

Wichtig: `respond()` **bestätigt** eine offene SQLite-Transaktion – auch bei `fail()`. Beabsichtigte Fehler dürfen
vorher geschriebene Zähler (z. B. Fehlversuche) behalten. Wer Änderungen verwerfen will, wirft eine Ausnahme statt
`fail()` aufzurufen (siehe 3.5).

**Antwortformat:** Erfolg `{"ok": true, …}`, Fehler `{"ok": false, "error": "Text für den Nutzer"}`. Einige Fehler
tragen zusätzlich `code` für die Oberfläche:

| `code` | Bedeutung |
| --- | --- |
| `confirmation_required` | Passwortbestätigung nötig (403) |
| `confirmation_invalid` | Passwort bei der Bestätigung falsch |
| `confirmation_locked` | zu viele falsche Bestätigungen (429, `Retry-After`) |
| `reauth_required` | Keycloak-Host: erneute Anmeldung bzw. zweiter Faktor nötig (403, Adresse in `anmelden`) |
| `kein_modulzugang` | kein `<modul>.zugang` (403, mit `modul`, `name`) |
| `umgezogen` | alter Eingabebereich stillgelegt (410, mit `ziel`) |
| `app_totp_required` | Anmeldung in der App ohne eingerichtete Authenticator-App (403) |

Weitere Kennzeichen: `wartung: true` (503), `conflict: true` (409 beim Entwurf, `draft_conflict`). Die Bestell-API
antwortet zusätzlich mit `apiVersion: 1`.

**Verwendete Statuscodes:**

| Status | Verwendung |
| --- | --- |
| 200 | Erfolg |
| 304 | `offer` (öffentliches Wochenangebot) mit passendem `If-None-Match`; die ETag gilt für die aufgelöste Antwort samt Bestand (ausverkaufte Sonderposten) und Frachthinweis |
| 400 | Standard von `fail()`, ungültiger Inhalt |
| 401 | nicht angemeldet („Bitte erneut anmelden.“) |
| 403 | fremde Herkunft, CSRF, fehlendes Recht, Sperren (IP, Land, Firewall), Bestätigung nötig |
| 404 | unbekannte Aktion, Aktion auf falschem Host, nicht freigegebene Oberfläche, Datensatz nicht gefunden |
| 405 / 415 | schreibende Aktion ohne POST / ohne JSON |
| 409 | Revision veraltet (gleichzeitige Änderung) |
| 410 | alter Eingabebereich stillgelegt |
| 413 | Inhalt über 6 MB |
| 422 | Eingabe ungültig (`InvalidArgumentException` oder `fail(…, 422)`) |
| 429 | zu viele Fehlversuche (Anmeldung, Bestätigung, Bestellwünsche je Tag) |
| 500 | unerwarteter Fehler (ohne Details) |
| 502 | externer Dienst gescheitert (E-Mail-Zustellung, Länder-/Orts-/Bedrohungsdaten laden) |
| 503 | Wartung (Kunden-Wartung, Wartung je Oberfläche) |

## 3.5 Speicherschicht (`app/api/storage.php`)

Alle Daten sind **Dokumente**: ein Name (z. B. `kunden`, `protokoll/2026-01`) und ein JSON-Wert (Array). Welche
Dokumente es gibt und wem sie gehören: [Kapitel 5](05-daten.md), [referenz/daten.md](referenz/daten.md).

| Funktion | Verhalten |
| --- | --- |
| `store_read(string $name)` | Dokument als Array oder `null`, wenn es fehlt |
| `store_read_gemerkt(string $name)` | wie `store_read`, aber einmal je Anfrage gelesen – nur für kleine, selten geänderte Dokumente, die Schleifen über alle Kunden mehrfach brauchen (heute `angebote` über `offers_load`). Innerhalb jeder Sperre immer frisch; `store_write`, `store_delete` und Beginn/Ende jeder Sperre vergessen das Gemerkte. Nie für Dokumente, die ein Ablauf erst liest und dann ohne Sperre schreibt |
| `store_write(string $name, array $data)` | ganzes Dokument ersetzen (`JSON_THROW_ON_ERROR`) |
| `store_delete(string $name)` | Dokument löschen |
| `store_mtime(string $name)` | Änderungszeit (Unix) oder `null` |
| `store_names(string $prefix)` | Namen unter `prefix/` (z. B. `store_names('versionen')`) |
| `with_lock(string $name, callable $fn)` | `$fn` unter exklusiver Sperre ausführen, Rückgabewert durchreichen |
| `store_commit()`, `store_rollback()` | offene SQLite-Transaktion abschließen bzw. verwerfen; `store_rollback` leert auch vorgemerkte Benachrichtigungen |
| `store_mode(string $bereich = 'haupt')` | `files` oder `sqlite` (einmal je Prozess und Bereich entschieden) |
| `store_bereich(string $name)`, `store_ordner(string $bereich)`, `store_getrennt()` | Speicherbereich eines Dokuments und sein Ordner (Datentrennung, unten) |
| `store_stats()` | Anzahl und Größe für die Übersicht |

Namen müssen `^[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*$` entsprechen, sonst `RuntimeException`.

**Dateien (Standard):** Jedes Dokument ist `$DATA/<name>.php` und beginnt mit der Sperrzeile
`<?php http_response_code(404); exit; ?>` (Konstante `GUARD`), dahinter JSON. Geschrieben wird in eine temporäre Datei
und dann per `rename` ersetzt (kein halb geschriebenes Dokument). Nicht lesbares JSON liefert `null`.

**SQLite:** Liegt die Datei `$DATA/.sqlite-active`, nutzt der Server `$DATA/.sqlite/store.sqlite`, Tabelle
`documents(name, payload, mtime)`, `PRAGMA user_version = 1`, `synchronous=FULL`, 10 Sekunden Wartezeit. Fehlt die
Datenbank oder stimmt das Schema nicht, bricht der Server ab – kein stiller Rückgriff auf Dateien. Umschalten,
Sicherung und Rückfall: [datenbank.md](../datenbank.md).

**Seitendateien:** `STORE_SIDECARS = ['mail-schluessel', 'sicherung', 'sicherung-extern', 'deployment']` bleiben auch bei SQLite Dateien
(Postfach-Schlüssel außerhalb der Sicherung, Statusdateien der Skripte).

**Zwei Bereiche (ADR-007 Stufe 2a):** Nach `deploy/daten-trennen.sh trennen` (Kennzeichen `$DATA/.daten-getrennt`) liegen
interne Dokumente im Ordner `WA_DATEN_INTERN` (Kennzeichen `.daten-intern`, eigene Sperren, im SQLite-Betrieb eigene
Datenbank, dazu die Dateiablage). `store_bereich($name)` entscheidet nach `regeln/datenverantwortung.toml` (Feld `bereich`,
erzeugt in `lib/datenbereiche-liste.php`): Dokumente der Kundenseite und Seitendateien bleiben in `$DATA` (`haupt`), alles
andere ist `intern`. Die Kundenseite hat kein `WA_DATEN_INTERN`: Lesen interner Dokumente liefert `null`, Schreiben wirft
`StoreKeinZugang`. Maßgeblich für einen Server mit `WA_DATEN_INTERN` ist die Stufe in `daten-intern/.daten-intern`: das
Kennzeichen in `$DATA` kann die Kundenseite beschreiben, weicht es ab (niedrigere Stufe, fehlt, andere Speicherart), bricht
`store_stufe()`/`store_mode()` ab statt still falsch zu lesen. Transaktionen gelten je Bereich (`$GLOBALS['store_tx']` ist eine Liste offener Bereiche; `store_commit()`
und `store_rollback()` ohne Angabe schließen alle). Ein neues Dokument, das die Kundenseite lesen oder schreiben muss, braucht
`bereich = "kundenseite"` – sonst sieht die Kundenseite es nach der Trennung nicht (die Gruppe `datentrennung` meldet das).

**Trennstufen (ADR-007 Stufe 2b):** Das Kennzeichen enthält die Stufe (`store_stufe()`: 0 nicht getrennt, 1 = Stufe 2a,
2 = Stufe 2b). Ein bestehendes Dokument, das künftig innen liegen soll, bekommt `bereich = "intern"` und `trennstufe = n` – bis
zur Stufe n bleibt es im gemeinsamen Ordner, umgezogen wird mit `daten-trennen.sh trennen` (dazu `TRENNSTUFE_MAX` in
`werkzeuge/regeln.py` und `ZIELSTUFE` in `deploy/daten_trennen.py` erhöhen, Umstellung dort ergänzen). Ob dieser Server ein
Dokument lesen kann: `store_sichtbar($name)` bzw. `store_innen()` (sieht er die internen Daten?). Die Kundenseite liest dann
statt des internen Dokuments einen Auszug (Beispiel: `artikelauszug` statt `bestand`/`stammdaten`, lib/bestand.php). Ab
Stufe 2 ist das Kundendokument geteilt: Kundendaten immer über `customers_load()`/`customers_save()` (nie
`store_write('kunden', …)` direkt) – die Funktionen führen `kunden` (Portalfelder, `felder_kundenseite`) und `kundenstamm`
zusammen bzw. teilen sie auf; die Kundenseite sieht und schreibt nur die Portalfelder.

**Veröffentlichte Dokumente (Trennstufe 3, ADR-007 Stufe 2c):** `bereich = "veroeffentlicht"` (mit `trennstufe = 3`) für
Dokumente, die nur die Mitarbeiterseite schreibt und die Kundenseite liest (Angebote, Einstellungen …). Der Code bleibt gleich
(`store_read`/`store_write`/`with_lock`): Die Speicherschicht schreibt innen und legt die Kopie im gemeinsamen Ordner ab
(`store_kopie`), die Kundenseite liest die Kopie und kann nicht schreiben (`StoreKeinZugang`). Ein Dokument, das die Kundenseite
selbst schreibt (Zähler, Sitzungen, Bestellwünsche …), darf nie `veroeffentlicht` sein – die Gruppe `datentrennung` zeigt das.
Der Postausgang vergleicht jede Kopie mit dem internen Stand (`store_kopien_abgleichen`), stellt eine abweichende wieder her und
meldet sie als Sicherheitsereignis. Maßgeblich ist allein der **Inhalt**: `store_kopie()` zieht die Kopie nach jedem eigenen
Schreibvorgang nach. Zeitstempel aus dem gemeinsamen Ordner taugen nicht als Unterscheidung – bis 22.11.2026 unterdrückte ein
`utime`-Aufruf der Kundenseite die Meldung (Sicherheitsaudit run-3). Eine gelöschte Kopie wird wiederhergestellt, aber nicht
gemeldet.

**Protokoll (Trennstufe 4, ADR-007 Stufe 2d):** Einträge immer über `audit()` schreiben und über `protokoll_monat($monat)` /
`protokoll_monate()` lesen – nie `store_read('protokoll/…')` direkt: Ab Stufe 4 liegt das Protokoll der Mitarbeiterseite innen, das
der Kundenseite in `kundenprotokoll/*`; die Funktionen führen beide zusammen.

**Je Seite (Trennstufe 5, ADR-007 Stufe 2e):** `bereich = "je_seite"` für Dokumente, die beide Seiten für sich schreiben (Zähler,
Anmeldeversuche, Live-Verkehr). Jede Seite liest und schreibt ihr eigenes; für Übersichten der Mitarbeiterseite beide lesen:
`store_aussen_lesen($name)` (Beispiele `fw_verkehr_alle()`, `logins_alle()`), ändern nur über `store_aussen_aendern($name, $fn)`.

**Sperren und Transaktionen:**

- Dateien: `with_lock` sperrt `$DATA/.<name>.lock` mit `flock(LOCK_EX)`. Verschachtelt derselbe Name → keine zweite
  Sperre. Verschiedene Namen sperren unabhängig.
- SQLite: Die äußerste `with_lock` startet `BEGIN IMMEDIATE`; verschachtelte Aufrufe (auch andere Namen) laufen in
  derselben Transaktion. Normales Ende → `COMMIT`, Ausnahme → `ROLLBACK` und Ausnahme weiterwerfen.
- Getrennte Daten (zwei Datenbanken): Eine innere Sperre in einem anderen Bereich und Schreiben in einen anderen Bereich
  ohne eigene Sperre (`store_beitreten`) bleiben offen, bis die **äußerste** Sperre endet; die schließt alle Bereiche
  gemeinsam ab bzw. setzt alle zurück – ein Vorgang bleibt also wie mit gemeinsamen Daten ganz oder gar nicht gespeichert.
  Scheitert eine innere Sperre, setzt sie nur ihren Bereich zurück. Kein Versand (SMTP) innerhalb einer Sperre.
- `fail()`/`respond()` innerhalb einer Sperre beenden die Anfrage mit `exit`; `respond()` ruft vorher `store_commit()`.
  Für „alles oder nichts“ daher prüfen, **bevor** geschrieben wird (wie `stammdaten_speichern`: erst
  `clean_master`, dann Revision, dann `store_write`).
- Zusätzlich hält jeder Prozess eine geteilte Sperre auf `$DATA/.storage.lock`; die Migration kann so die Speicherart
  nicht mitten in einer Anfrage wechseln.

Regeln für eigenen Code:

```php
// aktionen/entwurf.php (draft_ping): Lesen-Ändern-Schreiben unter der Sperre des Dokuments, Ergebnis zurückgeben
$pres = with_lock('anwesenheit', function () use ($me, $now) {
    $l = store_read('anwesenheit') ?? [];
    foreach ($l as $k => $v) if (!is_array($v) || (int)($v['at'] ?? 0) < $now - 90) unset($l[$k]);
    $l[$me['id']] = ['name' => $me['name'], 'role' => $me['role'], 'at' => $now];
    store_write('anwesenheit', $l);
    return $l;
});
```

- Nie außerhalb der Sperre lesen und darin schreiben.
- Ein Modul sperrt mehrere eigene Dokumente mit **einer** Sperre (CRM: `crm-kunden` für alle drei CRM-Dokumente).
- Neue Dokumente in `regeln/datenverantwortung.toml` eintragen; `werkzeuge/regeln.py` prüft die Aufrufe
  `store_read`/`store_write`/`store_delete`/`with_lock` gegen Eigentümer und erlaubte Querzugriffe (GR-101).

## 3.6 E-Mail

`app/api/mail.php` enthält einen eigenen SMTP-Client (Klasse `Smtp`, STARTTLS oder SSL, eine Verbindung für mehrere
Nachrichten), `mail_build` (Text/HTML, Anhänge als multipart/mixed; Anhänge mit `cid` als eingebettete Bilder in multipart/related, im HTML `src="cid:…"`), `mail_layout`, `mail_button`, `mail_h`; für Einladungen und Passwort-Links `mail_layout_einladung` (Kopfband, Überschrift, Schritte) mit `mail_button_gross` und `mail_feld` – dasselbe Aussehen hat die Keycloak-Vorlage `deploy/anmeldung/theme/stafl/email/html/executeActions.ftl`.

- **STARTTLS:** Nach der Antwort `220` auf `STARTTLS` darf im Klartext nichts mehr folgen. Hat der Mailserver (oder
  jemand im Netzpfad) weitere Bytes vorweggeschickt, bricht der Client die Verbindung mit einem Fehler ab – verwerfen
  genügte nicht, sonst ließen sich echte Antworten durch eingeschobene ersetzen. Der Fehlertext beginnt mit
  „Verschlüsselung – “ und gilt damit als „sicher nicht zugestellt“ (`POSTAUSGANG_SICHER_NICHT_ZUGESTELLT`), ein
  Wiederholen bleibt möglich.
- **Postfach:** `mail_cfg()` liefert die Einstellungen oder `null` (Versand nicht eingerichtet). Vorrang hat das im
  Eingabebereich gespeicherte Postfach (Dokument `mailkonto`, Passwort `passEnc` mit libsodium verschlüsselt,
  Schlüssel im Dokument `mail-schluessel`, nie in Sicherungen, nie in Antworten); sonst die Umgebungsvariablen
  `MAIL_*` (3.10). In der Testumgebung ohne beides: Pseudo-Postfach `testpostfach`.
- **Postausgang von innen (ADR-007, `lib/postausgang.php`):** Mit `WA_POSTAUSGANG=warteschlange` (nur die Kundenseite)
  verschickt eine Anfrage nichts: Bestellwunsch (`postausgang_ablegen('bestellung', …)` im selben Speichervorgang),
  Benachrichtigungen (`notify_flush`) und Abmeldehinweise (`abmelde_melden`) werden als Auftrag abgelegt; der Dienst
  `api/postausgang.php` verschickt sie (`postausgang_lauf`). Neue E-Mails, die eine Aktion der Kundenseite auslöst, müssen
  diesen Weg nehmen – nie `mail_send_many` direkt. `order_enabled()` prüft dort das Lebenszeichen des Dienstes statt des Postfachs.
  Das Lebenszeichen schreibt der Durchgang **vor** der Durchsicht aller Vorgänge, und die Durchsicht läuft zuletzt: bricht sie an der
  Speichergrenze ab (nicht abfangbar), bleibt das Portal bestellbereit, und der nächste Durchgang startet sie erst nach
  `POSTAUSGANG_DURCHSICHT` neu (Sicherheitsaudit run-4). Bis die Durchsicht durchgelaufen ist, steht `durchsichtLaeuft` im
  Dokument `postausgang-stand`; findet die nächste Durchsicht die Marke noch, meldet sie den Abbruch einmal als
  Sicherheitsereignis (offene Bestell-Mails gehen bis dahin nicht nach).
  Überlauf (`POSTAUSGANG_MAX` = 500, `postausgang_kuerzen()` beim Ablegen und beim erneuten Einplanen): verworfen wird
  nach Wiederherstellbarkeit (`POSTAUSGANG_RANG`) – zuerst Abmeldehinweise, dann Bestellwünsche (die findet die
  Durchsicht beim Vorgang wieder), zuletzt Benachrichtigungen, denn sie sind der einzige Meldeweg der Kundenseite für
  Sicherheitsereignisse (Befund 22.11.2026). Jeder Verlust steht im Server-Protokoll.
- **Schlüssel und Bindung:** Mit `WA_GEHEIM_DIR` liegt der Schlüssel in einem eigenen Ordner (nur Mitarbeiterseite und
  Postausgang). Solange er dort liegt, wird ein neu gespeichertes Passwort an Server, Port, Verschlüsselung und Benutzer
  gebunden (`passEnc` Format `v2:`, AEAD); `v1:` bleibt lesbar (`mail_decrypt($enc, $konto)`).
- **Zwei Postfächer (seit 29.10.2026):** `mail_cfg()` ist das Postfach für Kunden-E-Mails. Für E-Mails, die nur an
  Mitarbeiter gehen, gibt es optional ein eigenes Postfach (Dokument `mailkonto-intern`, z. B. `verwaltung@…`, gleiche
  Felder und Verschlüsselung). `mail_cfg_intern()` liefert es, ohne Eintrag das Kunden-Postfach; `require_mail(true)`
  entsprechend. **Intern** sind: Zugangsdaten an Mitarbeiter (`user_mail`), Benachrichtigungen (`notify_send`),
  Einkaufsbedarf, Bestellwünsche an das Team (`order_outbox`, Art `bestellung`), Abmelde-Hinweise, Notfall und
  Probealarm/Wochenbericht des Moduls Sicherheit sowie die E-Mails der zentralen Anmeldung (`konten.sh mail-einrichten`
  liest über `app-abfrage.php postfach` das interne Postfach). Alles an Kunden (Wochenangebot, Einladungen, Passwort-Links,
  Einzelangebote, Sonderposten, Bestellkopie) bleibt beim Kunden-Postfach. Neue Funktionen, die nur Mitarbeitern
  schreiben, nehmen `mail_cfg_intern()`.
- **Versand:** `mail_send_many($cfg, $jobs)` (`lib/kundenmail.php`) verschickt Aufträge `{to, name, subject, text,
  html, headers?, anhaenge?}` und liefert je Auftrag `{ok, error?}`. In der Testumgebung legt `testpost_ablegen` die
  Nachrichten nur im Dokument `testpostfach` ab (die letzten 100); `Smtp` verweigert dort den Aufbau.
- **Links** in E-Mails nur über `mail_base_url()` (`WA_URL` oder `https://` + `DOMAIN`), nie aus dem `Host` der Anfrage.
- **Versandprotokoll:** Dokument `mailversand` (die letzten 3000 Einträge).
- **Bestellwünsche:** dauerhafte Versandaufträge im Bestellwunsch selbst (`order_outbox.php`,
  [bestell-mailversand.md](../bestell-mailversand.md)).

**Benachrichtigungen an Mitarbeiter** (`lib/benachrichtigung.php`): Ereignisse in `NOTIFY_EVENTS` (`bestellung`,
`sicherheit`, `einkauf`, `abmeldung`), Empfänger im Dokument `benachrichtigungen`. `notify($ev, $titel, $fakten)` merkt
nur vor; `audit()` meldet über `NOTIFY_AUDIT` automatisch (`security`, `twofa`, `user`, `wartung`, `setup` →
`sicherheit`). Versendet wird **nach** der Antwort in `notify_flush` (Shutdown-Funktion), gebündelt mit Pause je
Ereignis (`benachrichtigung-stand`). Mit `'still' => true` in `$who` steht ein Vorgang nur im Protokoll: So meldet die Firewall
automatische Sperren gesammelt einmal am Tag (`sperrbericht_anstossen` in `lib/bereitschaft.php`). Bei offener Transaktion oder nach `store_rollback()` wird nichts gemeldet.

## 3.7 Protokoll (`audit`)

`audit(string $a, string $s, array $d = [], ?array $who = null, bool $merge = false)` (`lib/protokoll.php`) hängt einen
Eintrag an das Monatsdokument `protokoll/<JJJJ-MM>` (UTC) an:

```json
{"t": "2026-01-05T08:00:00Z", "u": "max-muster", "n": "Max Muster", "r": "editor", "ip": "…",
 "a": "master", "s": "Stammdaten bearbeitet",
 "d": [{"k": "s1001|origin", "code": "1001", "name": "Testartikel", "f": "Herkunft", "from": "DE", "to": "IE"}]}
```

- `$a` = Art des Vorgangs, z. B. `publish`, `draft`, `discard`, `offers`, `master`, `stock`, `history`, `customers`,
  `einzelangebot`, `bestellung`, `mail`, `einkauf`, `user`, `security`, `twofa`, `wartung`, `login`, `login_fail`,
  `logout`, `password`, `reauth`, `reauth_fail`, `setup`, `kunde_login`, `kunde_login_fail`, `kunde_password`,
  `kunde_abmeldung`, `import`, `hr`, `crm`, `modul_freigabe`, `modul_tester`, `oidc_*`, `protokoll_aufbewahrung`,
  `protokoll_groesse`.
- `$merge = true` fasst fortlaufende Vorgänge derselben Person und Art innerhalb von 30 Minuten zusammen
  (`changes_merge`).
- Kunden: IP nur bei fehlgeschlagener Anmeldung. Vorgänge mit Kundendaten (`LOG_KUNDENDATEN`) und Einträge der Rolle
  `kunde` sieht nur, wer `kunden.sehen` hat, Urlaubsvorgänge nur mit `hr.verwalten`. Maskiert wird an einer Stelle:
  `protokoll_maskieren($entries, $me)` in `lib/protokoll.php` – **jeder** Leser der Monatsdokumente ruft sie auf
  (Aktion `log`, `sec_ereignisse`, Lagebild und Export des Moduls Sicherheit, GR-103). Auch die Benachrichtigung aus dem
  Protokoll (`notify_from_audit`, `lib/benachrichtigung.php`) geht seit 15.11.2026 durch dieselbe Funktion – mit dem Leser
  ohne Rechte, weil Empfänger einer E-Mail keine geprüften Rechte haben. Vorher trug sie bei Kundenvorgängen die Kunden-IP
  und die Kennung des Zugangs nach außen, die der Eintrag selbst bewusst weglässt (Befund 15.11.2026). Ein neuer Leser muss das
  ebenfalls tun; ohne die Maskierung gäbe ein Recht wie `sicherheit.sehen` Kundenstammdaten, fremde Detaillisten und
  Postfachdaten heraus (Befund 05.11.2026). Verlauf und auffällige Adressen des Lagebilds bleiben unmaskiert: dort
  stehen nur Zahlen, Adressen und versuchte Benutzernamen – genau das, was das Recht `sicherheit.sehen` zusagt.
- Nie Passwörter, Codes, Tokens oder Notizinhalte ins Protokoll schreiben (das CRM protokolliert z. B. nur
  Kundennummer, Feld und Auswahlwerte).
- Fehler beim Protokollieren landen im Server-Protokoll; nur innerhalb einer SQLite-Transaktion wird die Ausnahme
  weitergeworfen.
- **Aufbewahrung:** laufender Monat plus `PROTOKOLL_MONATE` (6) Monate davor (`protokoll_grenze()`). `audit()` löscht
  ältere Monatsdokumente unter derselben Sperre (`protokoll_aufraeumen()`, beide Speicherarten) und vermerkt das als
  Vorgang `protokoll_aufbewahrung` (nur die Monate, keine Inhalte). Die Ansicht `log` bietet ältere Monate nie an
  (`protokoll_monate()`), auch nicht über `?month=`. Sicherungen enthalten ältere Stände, bis sie selbst ablaufen.
  Leser anderer Auswertungen (Fehlversuche der letzten 7 Tage, Diagnose) sind davon nicht betroffen.
- **Größe je Monat (Befund 22.11.2026):** `audit()` liest und schreibt das ganze Monatsdokument unter einer gemeinsamen
  Sperre – jeder Eintrag kostet also so viel, wie der Monat schon groß ist, und jenseits von etwa 18 MiB endet jeder
  `audit()`-Aufruf im Speicherabbruch (kein `Throwable`, der `catch` greift nicht). Deshalb ist das Monatsdokument ein
  Ringpuffer wie die übrigen wachsenden Dokumente (`FW_VERKEHR_MAX`, `mailversand`, `anmeldenamen`):
  `PROTOKOLL_EINTRAEGE_MAX` (20 000 Einträge) **und** `PROTOKOLL_BYTES_MAX` (4 MiB) je Monat – die Zahl der Einträge
  allein begrenzt die Größe nicht, weil ein Eintrag eine Änderungsliste führen darf. Ein einzelner Eintrag ist auf
  `PROTOKOLL_TEXT_MAX` (2000 Zeichen im Vorgangstext) und `PROTOKOLL_DETAILS_MAX` (2000 Änderungszeilen) begrenzt.
  Gekürzt wird in `protokoll_kuerzen()` von den ältesten Einträgen her; ein Vorgang `protokoll_groesse` nennt die Zahl
  der verworfenen Einträge und wird fortgeschrieben (ein Vermerk je Monat, sonst füllte er selbst das Dokument). Das
  Format bleibt eine Liste von Einträgen (GR-006): eine Vorversion liest gekürzte Dokumente unverändert weiter.
- **Protokoll-Prüfung – Änderungen am Protokoll fallen auf (Inhaber 30.11.2026):** `audit()` und das Format des Protokolls
  bleiben, wie sie sind. Eine Prüfsumme *im* Eintrag wäre kein Beleg – wer die Daten schreiben kann, kann sie neu berechnen
  (ebenso einen Größenvermerk fälschen). Deshalb liegt der Vergleichsstand **außerhalb der Anwendung**:
  `sicherungen/protokoll-anker.json` (nur root, kein Container erreicht den Ordner, Teil der externen Kopie der
  Datensicherung) hält je Monatsdokument den Abdruck **jedes einzelnen Eintrags** fest (SHA-256, 128 Bit; keine Inhalte).
  - Ablauf (`deploy/protokoll-pruefen.sh`, täglich mit `deploy/sichern.sh`): Der Container gibt nur die Abdrücke aus
    (`deploy/protokoll-pruefen.php abdruck`, über `protokoll/*` und `kundenprotokoll/*` aller aufbewahrten Monate);
    verglichen wird auf dem Server (`deploy/protokoll_pruefen.py`, dort stehen die Regeln); das Ergebnis trägt
    `protokoll-pruefen.php melden` in die Anwendung ein.
  - Regeln kurz: Was beim letzten Lauf da war, muss noch da sein, in derselben Reihenfolge, und davor darf nichts Neues
    stehen. Neue Einträge tragen eine Zeit zwischen dem letzten Lauf und jetzt, in genau der Form von `now()` (PHP läse
    sonst auch „next month …“ als Zeit). Abgeschlossene Monate ändern sich gar nicht mehr; ein Dokument darf nicht
    verschwinden und keines eines früheren oder künftigen Monats neu auftauchen; ein Dokument über dem Vierfachen der
    Größengrenze gilt ungelesen als Abweichung (sonst bräche PHP im Speicher ab und die ganze Prüfung wäre blind). Nicht
    festgehalten werden die Einträge der letzten Stunde am Ende eines laufenden Monats – `audit()` darf den letzten
    30 Minuten lang fortschreiben (`$merge`) oder wegnehmen (`array_pop`), dann ist der davor wieder der letzte – und der
    Größenvermerk `protokoll_groesse` (wird fortgeschrieben).
  - *Entfernte Einträge:* Kürzen an der Größengrenze (`protokoll_kuerzen()`) ist vorgesehen, sieht von außen aber aus wie
    Löschen. Als **Hinweis** („gekürzt“, nie „unverändert“) gilt nur, was das Kürzen wirklich verwirft – die ältesten
    Kundenanmeldungen, dann die ältesten Kunden-Passwörter, dann die ältesten übrigen (`protokoll_verwerfen()`) – in einem
    Dokument, das jetzt an der Grenze der Einträge oder mindestens halb an der Grenze der Bytes steht und einen
    Größenvermerk trägt. Jedes andere Fehlen ist eine
    Abweichung. Der Test hält Prüfung und `protokoll_kuerzen()` zusammen (echte Kürzung, `tests/deploy/test_protokoll_pruefen.sh`).
  - Ergebnis: Ausgabe des Laufs und `sicherungen/protokoll-pruefung.txt` (root, maßgeblich), Warnung im Status der
    Datensicherung (Abweichung oder nicht prüfbar), Dokument `protokoll-pruefung` → Konfigurationsprüfung im Modul
    Sicherheit (`protokoll_pruefung_stand()`: unverändert / gekürzt / Abweichung / nicht prüfbar / veraltet), bei
    Abweichung ein Vorgang `protokoll_pruefung` im Protokoll (in `SEC_LOG_TYPES`) mit der Benachrichtigung
    „Sicherheitsereignisse“. Eine Abweichung bleibt bei jedem Lauf gemeldet (der Stand des Dokuments bleibt stehen), bis
    `sh deploy/protokoll-pruefen.sh bestaetigen` den jetzigen Stand festhält. `bestaetigen` vergleicht vorher selbst noch
    einmal und nennt ungekürzt, was es hinnimmt (Ausgabe und `protokoll-pruefung.txt`) – auch das, was seit der letzten
    Meldung dazugekommen ist: vor dem Bestätigen lesen.
  - **Grenzen:** Was zwischen zwei Läufen geschrieben und wieder entfernt wird, sieht die Prüfung nicht, ebenso wenig
    erfundene neue Einträge mit jetziger Zeit, auch nicht Änderungen an Einträgen der letzten Stunde. Wer ein Dokument an
    die Größengrenze bringt, kann die ältesten Einträge verdrängen (nur Hinweis „gekürzt“). Wer root auf dem Server ist, kann auch den Stand dort ändern – das zeigt dann nur die externe Kopie.
    Werkzeuge, die das Protokoll bewusst umschreiben (Daten trennen bzw. zusammenführen, `deploy/daten_trennen.py`),
    lösen eine Abweichung aus: ansehen, dann `bestaetigen`.
  - **Rückfall auf eine Vorversion:** ohne Folgen – das Protokoll und sein Format sind unverändert, die Vorversion kennt
    die Prüfung nur nicht (die Dateien in `sicherungen/` bleiben liegen).

Fehlversuche bei der Anmeldung zählt `attempts_record()` im Dokument `logins` (Schlüssel: SHA-256 der IPv4-Adresse
bzw. des IPv6-/64-Netzes, `client_key`); Grenzen aus `config.php` (`max_attempts`, `lock_minutes`).

## 3.8 Sicherheitsfunktionen im Überblick

| Baustein | Ort | Kurz |
| --- | --- | --- |
| Herkunft, Host | `lib/herkunft.php` | GR-109, Schritte 6–7 |
| Firewall, Schutzzentrale | `lib/firewall.php`, `aktionen/schutz.php` | Sperrliste (`sperrliste`), Muster, Fehlerbremse (400/404/405/415 je Adresse in 5 Minuten, `fehlerLimit`), automatische Sperre, Bedrohungsliste Spamhaus DROP (`bedrohungsliste`), Live-Verkehr (`verkehr`, 500 Einträge), Falle `waf_probe` |
| Abwehrzentrale | `lib/abwehr.php`, `lib/abwehr-waechter.php` | Ereignisse aus jeder Antwort (`abwehr_nachher`, eigene Meldung mit `abwehr_melden($art, $text)`), lernende Sperren (`abwehr_verdacht`, `abwehr_sperrdauer`), Wächter mit Abwehrstufe und Vorfällen; Dokumente `abwehr/…`, `kundenabwehr/…`, `abwehr-gedaechtnis`, `abwehr-lage`, `abwehr-stufe`, `abwehr-konten` |
| Virenprüfung | `lib/virenpruefung.php` | `viren_pruefen()` in `ablage_teil` vor dem Speichern jeder hochgeladenen Datei (GR-113), Zustand `viren_stand()`, Überwachung `viren_ueberwachen()`; Adresse des Scanners in `WA_VIRENPRUEFUNG`, ohne sie keine Prüfung (Entwicklung, Tests) |
| Server im Sicherheitszentrum | `lib/server-lage.php` | Meldungen von `deploy/server-ereignisse.sh`, nur über die Kommandozeile; feste Form je Zeile (`SERVER_ZEILEN`), Bewertung in `server_meldung_eintragen`; Dokument `server-lage`, Arten der Gruppe „server“ in `ABWEHR_ARTEN` |
| Länder-, IP-Sperre | `lib/sicherheit.php`, `geo.php` | Einstellungen im Dokument `sicherheit` (`geoEnabled`, `geoMode` block/allow, `geoCountries`, `geoScope` admin/all, `ipEnabled`, `adminIps`); Länderdatenbank `geo/laender.dat.php` |
| Besucher-IP | `client_ip()` | `X-Forwarded-For` nur von vertrauten Proxys (`WA_TRUSTED_PROXIES`), letzter Eintrag; hinter bunny.net setzt Caddy dort die Besucher-IP von bunny ein – nur mit gültigem Schlüssel (Abschnitt `cdn`, `docs/bunny-cdn.md`) |
| Sitzung, CSRF, Bestätigung, Keycloak | `lib/sitzung.php`, `lib/oidc.php` | [Kapitel 4](04-anmeldung-rechte.md) |
| Dateiprüfung | `lib/integritaet.php` | Programmdateien gegen die beim Einspielen erzeugte Prüfliste |
| Diagnose | `lib/diagnose.php` | nur lesend, für Administratoren |
| Abruf fremder Dienste | `lib/abruf.php` | `abruf_http()`: eine Gesamtfrist über Verbinden, Kopfzeilen und Rumpf |

**Ausgehende Abrufe brauchen eine Gesamtfrist.** Das Feld `timeout` eines PHP-Stroms gilt nur je Schritt: eine Gegenstelle,
die alle paar Sekunden ein Byte sendet, hält `fopen`/`file_get_contents` beliebig lange offen, und mod_php bricht
blockierende Lesevorgänge nicht ab (`max_execution_time` greift dort nicht) – der Webserver-Prozess bleibt belegt. Im
Noch eins dazu: die Kopfzeilen liest `fopen` selbst, und eine Gegenstelle, die den Kopf Byte für Byte tröpfelt, hält es
beliebig lange fest (nachgestellt: 42 s trotz `timeout` 3). Wer den HTTP-Status braucht, POST sendet oder einer solchen
Gegenstelle begegnen kann, nimmt deshalb `abruf_http($url, $kopfzeilen, $frist, $maxByte, $methode, $inhalt)`
(`lib/abruf.php`): eigene Verbindung (`stream_socket_client` mit Teilfrist für den Aufbau, `tls://` mit Prüfung des
Zertifikats), eigene Anfrage, und alles Lesen durch `abruf_frist_strom` – dort hat jeder Lesevorgang nur die restliche
Gesamtfrist, eine stumme wie eine tröpfelnde Gegenstelle endet also mit ihr. Keine Weiterleitungen, keine Cookies, nur
die übergebenen Kopfzeilen; keine PHP-Erweiterung außer dem Kern (cURL ist im Image nicht installiert). Der Rumpf wird
bei angekündigter Länge genau so lang gelesen (so wartet der Abruf nicht auf das Ende einer offen gehaltenen
Verbindung), bei `Transfer-Encoding: chunked` Stück für Stück bis zum Schlussstück – fehlt es, war die Antwort halb.
Der Container-Import führt so beide Abrufe (Hafen Hamburg, Whisp). Rückgabe ist `['status', 'roh', 'fehler']` mit den Kennungen `''` (in Ordnung), `netz` (keine Antwort),
`halb` (Antwort brach ab oder Frist um) und `gross` (mehr als `$maxByte`); bei jedem Fehler ist `roh` leer, ein halber
Inhalt wird also nie ausgewertet – eine abgeschnittene Antwort kann nicht still zum neuen Stand werden. Die Vormerkung
eines laufenden Abrufs muss länger gelten als die Gesamtfrist (`CI_HAFEN_VERSUCH` > `CI_HAFEN_ZEITLIMIT`). Die übrigen
Abrufe (`lib/nutzer.php`, `lib/firewall.php`, `ort.php`, `geo.php`) holen große Dateien über Stromkontexte und
`abruf_frist_strom`/`abruf_text`; deren Frist liegt über dem Rumpf, nicht über der Kopfphase.

Sicherheitseinstellungen liest `sec()` einmal je Anfrage: `array_merge(SEC_DEFAULTS, store_read('sicherheit') ?? [])`.

**Einstellungen aus einer Datei übernehmen** (`fw_import`, Modul Sicherheit → Einstellungen → Import): Die Datei ist
unvertraut. Jeder übertragbare Wert wird vor dem Zusammenlegen gegen seinen Wertebereich geprüft (`SEC_IMPORT_WERTE`) und
die Datei bei einem unzulässigen Wert mit 422 abgewiesen – `sec_clean`/`fw_clean` würden ihn still auf den Standard
setzen, und der ist bei diesen Feldern (Zwei-Faktor-Pflicht, Passwortlänge, Sitzungsdauer, Kontosperre, Fehlerbremse)
die schwächste Stufe. Übernommene Änderungen stehen feldweise im Protokoll (`SEC_FELD_LABEL`, `FW_FELD_LABEL` – dieselben
Bezeichnungen wie bei `security_save`/`fw_save`), und der Importdialog zeigt vorher dieselbe Tabelle „jetzt/danach“ wie
der Vorlagendialog. Adress- und Länderlisten überträgt eine Datei nie – und ebenso nicht die abgeschaltete
Passwortbestätigung (`bestaetigungAus`, in `FW_NICHT_UEBERTRAGEN`, wirkt auf Export **und** Import): eine unvertraute
Datei darf keine Sicherheitskontrolle absenken, und der Importdialog zeigt dieses Feld ohnehin nicht an. Geändert wird
sie nur über `security_save`, das jede Aktion einzeln protokolliert. Beim Umzug auf einen anderen Server ist die Liste
dort von Hand zu setzen.

**Schutzzustand nur unter Sperre ändern:** Die Dokumente `sicherheit` und `firewall` werden an allen Schreibwegen
(`security_save`, `fw_save`, `fw_import`, `fw_vorlage_anwenden`, Rückweg des Notfalls) unter `with_lock` des jeweiligen
Dokuments gelesen **und** geschrieben; der Zwischenspeicher (`$SEC`, `$FWS`) wird dafür unter der Sperre geleert, damit
der Stand frisch ist. Werden beide geschrieben, immer in derselben Reihenfolge: erst `sicherheit`, dann `firewall`. Der
Abruf der Bedrohungsliste (`fw_feed_laden`, bis zu 2 × 30 s) liegt **vor** der Sperre (`fw_feed_vorladen`) und nie darin
– `with_lock` ist im SQLite-Betrieb eine bereichsweite Transaktion und würde andere Schreiber des Bereichs nach
`PRAGMA busy_timeout` abweisen. Offen bleibt das längere Fenster im Browser: die Oberfläche sendet beim Speichern den
beim Öffnen geladenen Gesamtstand ohne Versionskennung.

**Abrufe nach außen** (Länderdaten `geo.php`, Ortsdaten `ort.php`, Bedrohungsliste `lib/firewall.php`, Datenleck-Prüfung
`lib/nutzer.php`, Keycloak `lib/anmeldekonten.php`, Hafen Hamburg `module/containerimport/hafen.php`, Whisp
`module/containerimport/whisp.php`, VISEC `module/containerimport/visec.php`, TRACES `module/containerimport/traces.php`) halten einen gemeinsamen Standard – die Helfer dafür stehen in `lib/abruf.php`:

| Regel | Warum | Wie |
| --- | --- | --- |
| **Gesamtfrist** je Abruf | `timeout` im Stream-Kontext ist nur das Lesezeitlimit **je Lesevorgang**, und PHP zählt Wartezeit in Stream-Aufrufen nicht auf `max_execution_time`: eine tröpfelnde Gegenstelle (ein Byte je Sekunde) hält Arbeitsprozess und Sperre der Aktion beliebig lange fest – `set_time_limit` greift nicht | `abruf_frist_strom($strom, $ende, $max, 'Ortsdaten')` legt sich **unter** den Leser (`fgets`, `fgetcsv`, zlib-Filter) und bricht mit einer Ausnahme ab; für ganze Antworten `abruf_text($url, $ctx, $ende, $max)` statt `file_get_contents` (liefert bei Fristablauf `false`, nie einen abgeschnittenen Text); `abruf_http($url, $kopfzeilen, $frist, $maxByte, …)`, wenn die Frist auch den Verbindungsaufbau und die Kopfzeilen tragen muss |
| **Mengengrenze** | ein endloser Strom füllt sonst Speicher und Platte | zweites Argument von `abruf_frist_strom`/`abruf_text`; entpackte Ströme zusätzlich je Zeile (`ORT_MAX_ZEILEN`) |
| **Höchstens eine Weiterleitung** | `follow_location` ohne `max_redirects` folgt bis zu 20 Sprüngen | `'follow_location' => 1, 'max_redirects' => 1` (Keycloak und Hafen Hamburg: beides 0) |
| **Plausibel vollständig** | ein Abbruch sieht für `fgets`/`fgetcsv` wie das Dateiende aus; eine absolute Mindestzahl erkennt nur den völligen Ausfall, ein Rest von 3 Prozent würde die Sperrdatenbank still ersetzen | `abruf_vollstaendig($neu, $min, $alt)`: mindestens `$min` **und** mindestens die Hälfte des bisherigen Bestands (`geo_info()`, `ort_info()`, `fw_feed_info()`); sonst Ausnahme, und der alte Bestand bleibt aktiv. Die Hälfte, weil eine engere Schranke eine echte Schrumpfung der Quelle dauerhaft abweisen würde – Begründung im Kopf von `lib/abruf.php` |
| **Alle Quellen** | eine erreichbare von zwei genügte nicht: die Teilmenge einer Quelle wäre still der neue Stand | `fw_feed_laden` verlangt Antworten von allen `FW_FEED_QUELLEN` |

Nach einem abgewiesenen Abruf bleibt der bisherige Stand wirksam (Länderdatenbank, Ortsdaten, Bedrohungsliste); die Aktion
meldet den Fehlschlag (502) und gibt ihre Sperrdatei frei.

## 3.9 Bestell-API

- **Bestell-API v1** (`orders.php`, `order_outbox.php`): Aktionen `bestellungen`, `bestellung`, `bestellung_save`,
  `bestellung_mail_retry` (Mitarbeiter, Rechte `bestellungen.sehen`/`.bearbeiten`) und `kunde_bestellungen`,
  `kunde_bestellung_detail` (Kunde). `orders_action($action)` läuft vor den Aktionsdateien und endet selbst mit
  `respond()`/`fail()`. Den Bestellwunsch selbst (`kunde_bestellung`) nimmt `aktionen/kundenportal.php` an. Preise und
  Summen berechnet nur der Server aus dem veröffentlichten Angebot des Kunden (GR-004). Format:
  [bestell-api-v1.md](../bestell-api-v1.md).
- Die frühere **App-API** (Sitzung über `X-WA-Client`/`X-WA-Sitzung`, Aktion `app_info`) ist seit 18.11.2026 geschlossen;
  Sitzungen gelten nur über das Cookie. Geschichte: [app-grundlagen.md](../app-grundlagen.md).

## 3.10 Konfiguration

**`app/api/config.php`** (im Repository, ohne Geheimnisse): `company`, `data_dir` (`app/data`, im Container über
`daten/` eingebunden), `session_hours` (wird im Code derzeit nicht gelesen; die Abmeldung nach Inaktivität steuert
`idleMinutes` im Dokument `sicherheit`), `keep_versions` (60), `max_attempts` (5), `lock_minutes` (10).

**Umgebungsvariablen**, die der PHP-Code liest. `env_str()` (`mail.php`) liest `getenv`, dann `$_SERVER`;
`oidc_einstellung()` (`lib/oidc.php`) liest `$_SERVER`, dann `getenv` – nie Kopfzeilen (die heißen `HTTP_…`).

| Variable | Gelesen in | Bedeutung | Standard |
| --- | --- | --- | --- |
| `WA_TESTUMGEBUNG` | `lib/kern.php` | `1` = Testumgebung: E-Mails nur ins Testpostfach | aus |
| `WA_INSTALLED` | `lib/nutzer.php` | `1` = Ersteinrichtung im Browser (`setup`) gesperrt | nicht gesetzt |
| `WA_TRUSTED_PROXIES` | `lib/protokoll.php` | vertraute Proxys für `X-Forwarded-For`: Namen (DNS), IPs, CIDR, getrennt durch Komma/Leerzeichen | leer = jede private Adresse |
| `MAIL_SMTP_HOST` | `mail.php` | SMTP-Server (ohne ihn und `MAIL_FROM` kein Versand über Umgebung) | – |
| `MAIL_SMTP_PORT` | `mail.php` | Port | 465 bei `ssl`, sonst 587 |
| `MAIL_SMTP_SECURE` | `mail.php` | `starttls`, `ssl`, `none` (nur lokal/Tests) | `starttls` |
| `MAIL_SMTP_USER`, `MAIL_SMTP_PASS` | `mail.php` | Zugangsdaten des Postfachs | leer |
| `MAIL_FROM` | `mail.php` | Absenderadresse (muss gültig sein) | – |
| `MAIL_FROM_NAME` | `mail.php` | Absendername | `company` |
| `MAIL_REPLY_TO` | `mail.php` | Antwortadresse | leer |
| `MAIL_SMTP_CAFILE` | `mail.php` | eigene Zertifizierungsstelle (interne Server/Tests) | leer |
| `WA_URL` | `mail.php` | Basisadresse für Links in E-Mails | `https://` + `DOMAIN` |
| `DOMAIN` | `mail.php` | Domain, falls `WA_URL` fehlt | – |
| `WA_PWNED_URL` | `lib/nutzer.php` | nur Tests: Adresse der Datenleck-Prüfung | `PW_LEAK_URL` |
| `WA_ORT_URL` | `ort.php` | nur Tests: Quelle der Ortsdatenbank | `ORT_URL` |
| `WHISP_API_KEY` | `module/containerimport/whisp.php` | Zugangsschlüssel für Whisp (FAO); nur im Mitarbeiter-Container | leer = Abfrage aus |
| `WA_WHISP_URL` | `module/containerimport/whisp.php` | nur Tests: Adresse von Whisp | `WHISP_URL` |
| `VISEC_API_TOKEN` | `module/containerimport/visec.php` | Token für VISEC Carne (Argentinien); nur im Mitarbeiter-Container | leer = Abfrage aus |
| `WA_VISEC_URL` | `module/containerimport/visec.php` | nur Tests: Adresse von VISEC (der Testlauf setzt sie für jede Gruppe) | `CI_VISEC_URL` |
| `TRACES_API_BENUTZER`, `TRACES_API_SCHLUESSEL`, `TRACES_CLIENT_ID` | `module/containerimport/traces.php` | Zugang zur Operator-API von TRACES (Benutzername, Authentifizierungsschlüssel, WebServiceClientId); nur im Mitarbeiter-Container | leer = Übermittlung aus |
| `TRACES_URL` | `module/containerimport/traces.php` | Umgebung von TRACES: nur `https://acceptance.eudr.webcloud.ec.europa.eu/tracesnt/` (Test) oder `https://eudr.webcloud.ec.europa.eu/tracesnt/` (Produktion, nur auf Entscheidung des Inhabers); jede andere Adresse schaltet aus | leer = Testumgebung |
| `WA_TRACES_URL`, `WA_TRACES_ABSTAND` | `aktionen/containerimport_traces.php`, `module/containerimport/traces.php` | nur Tests: Adresse des nachgebauten Dienstes (nur `http://127.0.0.1…`, jede andere Adresse schaltet aus; `tests/run_e2e.py` setzt sie für jede Gruppe), Abstand der Statusabfragen in Sekunden | Adresse aus `TRACES_URL`, `CI_TRACES_ABSTAND` |
| `WA_HAFEN_HH_URL` | `module/containerimport/hafen.php` | nur Tests: Adresse der Liste von Hafen Hamburg (der Testlauf setzt sie für jede Gruppe) | `CI_HAFEN_HH_URL` |
| `WA_OIDC` | `lib/oidc.php` | `1` = Keycloak-Host (vom Webserver gesetzt) | aus |
| `WA_OIDC_ISSUER` | `lib/oidc.php` | erwarteter Aussteller (`iss`) | – (ohne Wert keine Identität) |
| `WA_OIDC_ACR` | `lib/oidc.php` | Anmeldestärke, die als zweiter Faktor zählt | `mfa` |
| `WA_OBERFLAECHE` | `lib/herkunft.php`, `lib/rechte.php`, `lib/sitzung.php` | Oberfläche dieses Hosts, z. B. `hr.intern` | leer |
| `WA_EIGENE_ANMELDUNG` | `lib/oidc.php` | `aus` = alter Eingabebereich stillgelegt | an |
| `WA_EINGABE_ADRESSE` | `lib/oidc.php` | neue Adresse des Eingabebereichs (nur `https://…`) | `https://angebot.dashboard-stafl.de/admin/` |
| `WA_DASHBOARD` | `lib/sitzung.php` | Rückweg zum Dashboard | `https://dashboard-stafl.de/` |

Vom Apache-Modul mod_auth_openidc gesetzt (nur auf Keycloak-Hosts, nie aus Kopfzeilen): `REMOTE_USER`,
`OIDC_CLAIM_sub`, `OIDC_CLAIM_iss`, `OIDC_CLAIM_preferred_username`, `OIDC_CLAIM_auth_time`, `OIDC_CLAIM_sid`,
`OIDC_CLAIM_acr`, `OIDC_CLAIM_amr`.

Gelesene Kopfzeilen (vom Browser bzw. Proxy, also nicht vertrauenswürdig ohne Prüfung): `Host`, `Origin`,
`Sec-Fetch-Site`, `X-CSRF-Token`, `X-Forwarded-For` (nur von vertrauten Proxys),
`X-Forwarded-Proto` (in `is_https()`), `If-None-Match`, `User-Agent`.

Geheimnisse gehören in `.env` auf dem Server, nie ins Repository (GR-007). Betrieb und Compose-Dateien:
[architektur.md](../architektur.md).

Stand: 2026-10-24
