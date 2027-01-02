# 4 · Anmeldung, Sitzungen, Rechte

Dieses Kapitel erklärt, wie Mitarbeiter und Kunden angemeldet werden, wie eine Anfrage geprüft wird und wie Rechte
entstehen. Ziel: beim Erweitern keine Sicherheitslücke einbauen. Verbindlich sind `AGENTS.md` und
`regeln/katalog.toml` (GR-xxx); Entscheidungen und Begründungen stehen in
[ADR-003](../plattform/adr-003-domains-anmeldung.md), der Betrieb in
[inbetriebnahme-anmeldung.md](../plattform/inbetriebnahme-anmeldung.md), die Dateiübersicht in
[architektur.md](../architektur.md).

Grundsatz: **Keycloak sagt nur, wer jemand ist. Was er darf, prüft unser Server bei jeder Aktion** (GR-103, GR-110).

## 4.1 Hosts und Oberflächen

Alle Mitarbeiter-Hosts sind dieselbe PHP-Anwendung. Welcher Bereich ein Host ist, setzt der Webserver
(`deploy/anmeldung/apache-oidc.conf`, `SetEnv` je VirtualHost) – nie der Browser. PHP liest diese Werte nur über
`oidc_einstellung()` aus `$_SERVER`/`getenv` (Kopfzeilen landen in `HTTP_*` und werden nicht gelesen).

| Host | Inhalt | `WA_OBERFLAECHE` | Anmeldung |
| --- | --- | --- | --- |
| `angebot-stafl.de` | Kundenseite, Kundenportal; `/admin/` stillgelegt | – (kein `WA_OIDC`) | Kunden: eigene Anmeldung |
| `login.dashboard-stafl.de` | Keycloak; Caddy leitet nur `/realms/mitarbeiter/*` und `/resources/*` weiter, sonst 404 | – | – |
| `dashboard-stafl.de` | Mitarbeiter-Dashboard (`/` → `/dashboard/`), dazu das Modul Lernen unter `/module/lernen/` (`lernen.intern`, Registerfeld `host`) | `dashboard.start` | Keycloak-Client `dashboard` |
| `angebot.dashboard-stafl.de` | Eingabebereich (`/` → `/admin/`) | `angebot.eingabe` | Client `angebot` |
| `verwaltung.dashboard-stafl.de` | derselbe Eingabebereich, nur Verwaltung; `/import/` → Importzentrale | `verwaltung.verwaltung` | Client `verwaltung` |
| `bestand.dashboard-stafl.de` | derselbe Eingabebereich, nur Bestand | `bestand.intern` | Client `bestand` |
| `hr.dashboard-stafl.de` | eigene Seite `/module/hr/` (`/admin` → dorthin) | `hr.intern` | Client `hr` |
| `crm.dashboard-stafl.de` | eigene Seite `/module/crm/` (`/admin` → dorthin) | `crm.intern` | Client `crm` |
| `marketing.dashboard-stafl.de` | eigene Seite `/module/marketing/` (`/admin` → dorthin) | `marketing.intern` | Client `marketing` |
| `sicherheit.dashboard-stafl.de` | eigene Seite `/module/sicherheit/` (`/admin` → dorthin) | `sicherheit.intern` | Client `sicherheit` |
| `controlling.dashboard-stafl.de` | eigene Seite `/module/controlling/` (`/admin` → dorthin) | `controlling.intern` | Client `controlling` |
| `leergut.dashboard-stafl.de` | eigene Seite `/module/leergut/` (`/admin` → dorthin) | `leergut.intern` | Client `leergut` |
| `rewe.dashboard-stafl.de` | eigene Seite `/module/rewe/` (`/admin` → dorthin) | `rewe.intern` | Client `rewe` |
| `qs.dashboard-stafl.de` | eigene Seite `/module/qs/` (`/admin` → dorthin) | `qs.intern` | Client `qs` |
| `versand.dashboard-stafl.de` | eigene Seite `/module/versand/` (`/admin` → dorthin) | `versand.intern` | Client `versand` |
| `container-import.dashboard-stafl.de` | eigene Seite `/module/containerimport/` (`/admin` → dorthin); liefert als einziger Host die Herkunftskarte `/karte/herkunft.pmtiles` aus | `containerimport.intern` | Client `containerimport` |
| `hausmeister.dashboard-stafl.de` | eigene Seite `/module/hausmeister/` (`/admin` → dorthin) | `hausmeister.intern` | Client `hausmeister` |
| `einkauf.dashboard-stafl.de` | nur 503-Platzhalter in Caddy (GR-105) | – | – |

Jeder Mitarbeiter-VirtualHost setzt außerdem `WA_OIDC 1`, `WA_OIDC_ISSUER` (Realm `mitarbeiter`) und
`WA_OIDC_ACR mfa`. Caddy leitet die Mitarbeiter-Hosts an `app-mitarbeiter:80` – einen eigenen Container (ADR-007), der
als einziger die Anmelde-Geheimnisse und das Dienstkonto `konten` kennt. Dieses Ziel gibt es nur mit
`deploy/anmeldung/docker-compose.anmeldung.yml`. Fehlt die Ergänzung, antworten die Hosts mit 502 – nie mit der
Anwendung ohne Keycloak (`Caddyfile`).

`me.bereich` in der Antwort von `status` ist `WA_OBERFLAECHE`; `admin.js` blendet danach Ansichten ein und aus. Das ist
**nur Anzeige**. Gesperrt wird serverseitig (4.3, 4.4).

### Stilllegung des alten Eingabebereichs

Seit 23.10.2026 gilt in der Compose-Ergänzung `WA_EIGENE_ANMELDUNG=aus` (`lib/oidc.php`):

```php
function eigene_anmeldung_stillgelegt(): bool
{
    return !oidc_modus() && alter_zugang_aus();
}
```

Auf Hosts ohne `WA_OIDC` (also `angebot-stafl.de`) liefert `current_user()` dann immer `null`, und der API-Einstieg
(`app/api/index.php`) beantwortet jede nicht öffentliche Aktion außer `status` und `logout` mit 410
`code: umgezogen` und der neuen Adresse (`eingabe_adresse()`, nur `https://…`, Standard
`https://angebot.dashboard-stafl.de/admin/`). Kundenfunktionen sind öffentliche Aktionen und laufen weiter.

Notzugang bei gestörtem Keycloak (seit 04.11.2026 nur über einen SSH-Tunnel, ADR-007): `sh deploy/notzugang.sh
an|aus|status` im Installationsordner. Das Skript ändert nur die Zeile `WA_NOTZUGANG` in `.env` und erstellt
`app-mitarbeiter` neu. Der Notzugang ist ein eigener Apache-Host (Port 8090, `apache-oidc.conf`), den Docker nur auf
`127.0.0.1:8190` des Servers veröffentlicht; dort gilt mit `WA_NOTZUGANG=an` wieder die lokale Anmeldung (4.2).
`notzugang_host()` (`lib/oidc.php`) erkennt ihn (Webserver setzt `WA_NOTZUGANG_HOST`, direkte Anfrage von einer internen
Adresse ohne `X-Forwarded-For`); nur dort gilt die IP-Freigabe nicht (`index.php`). `alter_zugang_aus()` liest auf diesem
Host `WA_NOTZUGANG` (offen nur mit „an“), sonst wie bisher `WA_EIGENE_ANMELDUNG` – das steht in beiden Anwendungs-Containern
fest auf „aus“. Nur mit Freigabe des Inhabers (Server-Eingriff, `AGENTS.md`).

## 4.2 Mitarbeiteranmeldung

### Über Keycloak (Normalfall)

OpenID Connect spricht **nicht** unsere Anwendung, sondern das Apache-Modul mod_auth_openidc (ADR-003 §2): state,
nonce, PKCE (`OIDCPKCEMethod S256`), Code-Tausch, Token-Prüfung, eigene Sitzung je Host und Back-Channel-Logout. Token
bleiben auf dem Server (`OIDCPassAccessToken Off`, `OIDCPassRefreshToken Off`). Die Claims des ID-Tokens gibt das Modul
als Umgebungsvariablen weiter (`OIDCPassClaimsAs environment`, Präfix `OIDC_CLAIM_`, `REMOTE_USER` = `sub`).

Apache verlangt auf jedem Mitarbeiter-Host `Require valid-user`; unter `/api/` mit `OIDCUnAuthAction 401` statt
Weiterleitung. Ohne Anmeldung erreicht eine API-Anfrage PHP also gar nicht. Frei sind nur
`/dashboard/abgemeldet.html`, `/dashboard/dashboard.css` und `/assets/`.

### Prüfung vor der Anmeldeseite

Firewall-Sperren, Ländersperre und IP-Freigabe des Eingabebereichs gelten schon vor Keycloak: Caddy fragt vor jeder Seite
von `login.dashboard-stafl.de` die Anwendung (`forward_auth` im `Caddyfile`, Aktion `anmeldung_pruefen`). Die Anfrage geht
an einen eigenen Host der Anwendung (`login.dashboard-stafl.de` in `apache-oidc.conf`: `WA_OIDC=1`,
`WA_OBERFLAECHE=plattform.anmeldung`, ohne OIDC, dort nur `/api/index.php`). Der API-Einstieg prüft wie bei jeder
Mitarbeiter-Aktion (4.3, Schritt 5); die Aktion selbst bestätigt nur (`wartung_frei`, damit sich Administratoren auch in
einer Wartung anmelden können). Gesperrt → Caddy antwortet 403 mit Hinweis, Anwendung nicht erreichbar → 503 – Keycloak
bekommt die Anfrage dann nicht.

- Nicht geprüft: Dateien der Anmeldeseite (`/resources/`) und die Abrufe der Anwendung selbst (Metadaten, Schlüssel, Token,
  Benutzerinfo – vom Server, nicht vom Browser); die Liste steht im `Caddyfile` und in `tests/deploy/test_dashboard_domains.py`.
- An die Anwendung gehen weder Cookies noch `Authorization`, `Origin` oder `Sec-Fetch-*` des Browsers (`header_up`);
  Keycloak bekommt die ursprüngliche Anfrage unverändert.
- Anders als in der Anwendung gibt es vor Keycloak keine Ausnahme für angemeldete Mitarbeiter (`fw_mitarbeiter`): eine von
  der Firewall gesperrte Adresse erreicht die Anmeldung nicht. Büroadressen deshalb unter „Nie sperren“ eintragen.
- Ausgesperrt (IP-Freigabe, Ländersperre): `sh deploy/ip-freigabe-aus.sh` (Server).
- Tests: Gruppe `anmeldeseite` (Prüfungen im Einzelnen), `tests/oidc/` (Weg über Caddy und Keycloak),
  `deploy/anmeldung/pruefen.sh` (Host in Apache), `tests/deploy/test_dashboard_domains.py` (Caddy-Block).

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as Apache + mod_auth_openidc (z. B. crm.dashboard-stafl.de)
  participant K as Keycloak (login.dashboard-stafl.de)
  participant P as PHP (app/api)
  B->>A: GET /module/crm/ (ohne Sitzung)
  A->>B: 302 zu Keycloak (state, nonce, PKCE)
  B->>K: Anmeldung (nur beim ersten Host: Passwort, ggf. Einmalcode/Passkey)
  K->>B: 302 /oidc/callback?code=… (nur registrierte Adresse)
  B->>A: /oidc/callback
  A->>K: Code gegen Token (Server zu Server)
  A->>B: Cookie __Host-oidc_sitzung, zurück zur Seite
  B->>A: fetch /api/?action=status
  A->>P: Anfrage + OIDC_CLAIM_* + REMOTE_USER
  P->>P: oidc_identitaet → oidc_konto (oidcSub) → oidc_stufe_ok → sign_in
  P->>B: Cookie __Host-WA_ADMIN (CSRF, Sitzungsregister), csrf, user
```

In PHP (`lib/oidc.php`, aufgerufen aus `current_user()` in `lib/sitzung.php`):

1. **`oidc_identitaet()`** übernimmt die Identität nur, wenn `OIDC_CLAIM_iss` genau `WA_OIDC_ISSUER` ist und
   `REMOTE_USER` gleich `OIDC_CLAIM_sub`:

   ```php
   if ($sub === '' || $erwartet === '' || !hash_equals($erwartet, $iss)) return null;
   if ((string)($_SERVER['REMOTE_USER'] ?? '') !== $sub) return null;
   ```

2. **`oidc_konto()`** sucht das Mitarbeiterkonto (Dokument `nutzer`) über `oidcSub`. Gibt es keins, wird einmalig ein
   noch nicht verknüpftes Konto mit gleichem Benutzernamen (`preferred_username`, ohne Groß/Klein) verknüpft und
   `oidcSub` gespeichert (Protokoll `oidc_verknuepft`). Danach zählt nur `sub` – ein später gleich benannter
   Keycloak-Nutzer erhält kein bereits verknüpftes Konto. Ohne Konto oder bei gesperrtem Konto: **403** (nicht 401,
   sonst meldete sich der Browser endlos neu an). Rolle, Rechte und „aktiv“ werden bei jeder Anfrage frisch gelesen.
3. **Anmeldestärke** (`oidc_stufe_ok`): Ein zweiter Faktor ist Pflicht für Administratoren und für Konten mit
   `twofa_required()` (Sicherheitseinstellung `twofa` = `admins`/`all` oder Nutzerfeld `twofaPflicht`). Als Nachweis
   gilt `acr` = `WA_OIDC_ACR` (Standard `mfa`) **oder** `amr` enthält `otp`, `hwk` oder `swk`. Fehlt er, antwortet die
   Anwendung 403 `code: reauth_required` mit `anmelden` = `/oidc/callback?…auth_request_params=acr_values=mfa…`
   (zweite Stufe bei Keycloak). Schutz vor Schleifen: höchstens drei Anforderungen in zehn Minuten, danach Fehlermeldung.
4. **Hostsitzung:** Passt die PHP-Sitzung nicht mehr (anderer Nutzer, anderes `sub`, andere Keycloak-`sid`, geänderte
   Sitzungsversion `sv`, fehlt im Register), wird sie geleert und mit `sign_in()` neu vergeben. `authAt` und
   `adminConfirmedAt` sind dann der Anmeldezeitpunkt bei Keycloak (`auth_time`), nicht der Sitzungsbeginn hier.
   **CSRF-Token (seit 23.11.2026):** Fehlt bei sonst gleicher Anmeldung (Konto, `sub`, Keycloak-`sid`, `sv`) nur der
   Registereintrag – `sess_prune` räumt ihn nach `idleMinutes` ab, wenn ein offener Tab nur Hintergrundabfragen sendet,
   während der Mitarbeiter in einem anderen Modul arbeitet –, behält die neue Sitzung das bisherige Token; der Tab speichert
   weiter. Sitzungskennung und Registereintrag sind trotzdem neu. Ein neues Token gibt es bei jeder anderen Identität,
   neuer Keycloak-Sitzung (Ab- und Wiederanmelden), erhöhtem `sv` und nach Ablauf oder „Sitzung beenden“
   (`oidc_ende_zeit`). Ein falsches Token beantwortet `require_csrf()` mit 403 `code: csrf`. Geprüft in
   `tests/e2e/test_oidc_kern.py` (CLI mit Identität als Server-Umgebung).

Auf Keycloak-Hosts überspringt `require_auth()` die eigenen Prüfungen `mustChange` und „zweiter Faktor fehlt“ – das
erledigt Keycloak. `me_payload()` meldet dort `zentral: true`, `bereich`, `dashboard` und `modulzugang`.

**Erneute Anmeldung statt Passwortbestätigung:** Ist die Bestätigung abgelaufen, ruft `require_admin_confirmation()`
(und `confirm_password()`) auf Keycloak-Hosts `oidc_neu_anmelden()` auf: 403 `reauth_required` mit einer Adresse mit
`max_age=0`. Die Oberflächen (`admin.js`, `dashboard.js`, `hr.js`, `crm.js`) folgen nur Adressen, die mit `/oidc/`
beginnen, und hängen die aktuelle Seite als `target_link_uri` an; mod_auth_openidc erlaubt Rücksprünge nur auf die
eigenen Hosts (`OIDCRedirectURLsAllowed`). Nach der Rückkehr ist `auth_time` neuer als `authAt`; `oidc_nutzer()` setzt
damit `adminConfirmedAt` neu (Protokoll `reauth`). Im Eingabebereich (`admin.js`) laufen **schreibende** Anfragen über ein
eigenes Fenster: Rücksprungziel ist `admin/bestaetigt.html` (meldet „bestätigt“ und schließt sich), danach wiederholt
`api()` die Anfrage – der Server entscheidet erneut, ob bestätigt ist. Kommt keine Meldung an, genügt das Schließen des
Fensters (der Eingabebereich prüft alle 0,5 s, ob es noch offen ist). So gehen offene Dialoge (z. B. Kunde mit neuem
Passwort, Mitarbeiterkonto) nicht verloren; vorher wurde die Seite gewechselt und die Änderung nie ausgeführt.

**Abmelden:** Aktion `logout` verlangt bei bestehender Sitzung das CSRF-Token (ohne Sitzung geht sie immer), entfernt den Eintrag im Sitzungsregister, zerstört die PHP-Sitzung und liefert auf
Keycloak-Hosts `abmelden` = `/oidc/callback?logout=https://<host>/dashboard/abgemeldet.html`. Der Browser folgt; das
Modul beendet seine Sitzung und die Keycloak-Sitzung, Keycloak meldet alle anderen Clients per Back-Channel-Logout ab
(`backchannel.logout.url` je Client in `deploy/anmeldung/realm-mitarbeiter.json`). Sitzungsdauer im Modul: 4 Std.
Leerlauf, höchstens 10 Std. (`OIDCSessionInactivityTimeout 14400`, `OIDCSessionMaxDuration 36000`).

**Ablauf und Beenden (seit 26.10.2026):** Ohne Vorkehrung entstünde die PHP-Sitzung eines Keycloak-Hosts beim nächsten
Aufruf neu, solange die Sitzung des Moduls gilt. Deshalb merkt sich der Server das Ende: Abmeldung nach Inaktivität
(Sicherheitseinstellung `idleMinutes`; Hintergrundabgleiche zählen nicht) in der geleerten PHP-Sitzung (`oidcEnde`,
`start_session`), „Sitzung beenden“ in Verwaltung → Sitzungen im Dokument `oidc-abmeldungen` – je Keycloak-Sitzung (`sid`,
am Registereintrag als `oidcSid` vermerkt) bzw. ohne bekannte `sid` oder bei „alle Sitzungen“ je Mitarbeiter (nie die eigene),
11 Stunden lang. `oidc_ende_zeit` verlangt dann eine erneute Anmeldung bei Keycloak (`reauth_required` mit `max_age=0`;
weiter erst mit `auth_time` nach dem Ende, Schleifenschutz 3 in 10 Minuten). Die Modul-Sitzung (4 Std. Leerlauf, wie
`ssoSessionIdleTimeout` laut `konten.sh realm-aktualisieren`) bleibt die äußere Grenze. Sofort überall aussperren: Konto
in der Anwendung sperren (`oidc_aktiv`) oder in Keycloak (`deploy/anmeldung/konten.sh sperren`).

**Abmelden, Notfall, Token-Endpunkt (seit 03.11.2026):** `logout` ruft auf Keycloak-Hosts nicht `current_user()` auf
(das antwortete bei abgelaufener, beendeter oder unvollständiger Sitzung mit `reauth_required`), sondern beendet die
eigene PHP-Sitzung (mit Sitzung nur mit CSRF-Token) und liefert immer `abmelden` (zentrale Abmeldung über das Modul).
Der Notfallmodus vermerkt alle betroffenen Mitarbeiter in `oidc-abmeldungen` (`oidc_abmeldung_merken`), auch ohne die
Option „Keycloak“. Kein Client des Realms erlaubt den Passwort-Grant (`directAccessGrantsEnabled=false`, auch die von
Keycloak selbst angelegten; Realm Stand 14). Die Kontokonsole `/realms/mitarbeiter/account` sperrt das Caddyfile (404).

**Leerlauf über alle Adressen (seit 04.11.2026):** „Abmelden nach Inaktivität“ gilt auf Keycloak-Hosts für die Anmeldung
bei Keycloak als Ganzes, nicht mehr je Adresse. `oidc_aktivitaet_merken` schreibt höchstens einmal je Minute die letzte
Aktivität je Keycloak-Sitzung (`sid`) ins Dokument `oidc-aktivitaet` (13 Stunden; Hintergrundabgleiche zählen nicht);
`oidc_leerlauf` setzt bei Überschreitung `oidcEnde` in der PHP-Sitzung – auch auf einer Adresse, die der Mitarbeiter danach
zum ersten Mal öffnet. Weiter wie bisher nur nach erneuter Anmeldung bei Keycloak (`max_age=0`); Aktivität nach dem Ablauf
(also nach einer erneuten Anmeldung) gilt dann auch auf den anderen Adressen. `start_session` prüft den Leerlauf je PHP-Sitzung
nur noch für Sitzungen ohne `oidcSub` (Notzugang, Testserver, Kunden).

**Gelöschte Mitarbeiter (seit 04.11.2026):** `user_delete` ruft `konten_entfernen` (lib/anmeldekonten.php): das Konto in
Keycloak wird mitgelöscht, die Kennung vorher im Dokument `oidc-geloescht` vermerkt. `oidc_konto` verknüpft eine vermerkte
Kennung nie mit einem neuen, gleich benannten Mitarbeiter; `konten_finden` meldet solche Konten als `geloescht`
(Zustand `altkonto`), „Konto anlegen“ ersetzt sie. Scheitert das Löschen, bekommt die Oberfläche einen Hinweis
(`hinweis`). Ältere Konten ohne Mitarbeiter: `deploy/anmeldung/konten.sh verwaist [--loeschen]`.

**Administratorkonten nur über die Serverkonsole (Realm Stand 16, ADR-007 Stufe 1b):** Der Client `konten` liest alle
Konten (`view-users`, seit Stand 20 auch die Anmeldeereignisse mit `view-events`), ändert und legt aber nur Konten der Gruppe `anwendungskonten` an (feingranulare Verwaltungsrechte
von Keycloak). `konten.sh gruppe-abgleichen` hält die Gruppe auf den Mitarbeitern ohne Administratorrolle (`role !==
'admin'`). In `lib/anmeldekonten.php`: `konten_pflicht_aenderbar` verweigert Änderungen an Administratorkonten selbst,
`konten_status` meldet `verwaltbar` (aus `access.manage` von Keycloak und der Rolle), `warnung` (Administrator noch in der
Gruppe) und `anlegbar`; `konten_anlegen` schickt `groups: ['/anwendungskonten']` nur, wenn es die Gruppe gibt
(`konten_gruppe_da`, Realm vor Stand 16: wie bisher). `konten_api` reicht 403 bei Änderungen an den Aufrufer weiter
(`konten_verboten` → Hinweis mit Konsolenbefehl). `lib/oidc.php`, `oidc_admin_konto_pruefen`: Administratoren werden nie
mit einem Konto der Gruppe verknüpft (erste Anmeldung: nur wenn feststeht, dass es nicht in der Gruppe ist) und bekommen mit
einem solchen Konto keine neue Sitzung (`konten_in_gruppe`). Der Notfallmodus zählt abgelehnte Abmeldungen von
Administratoren getrennt (`nurKonsole`). Tests mit echtem Keycloak: `tests/oidc/test_oidc.py` (Rechte des Clients,
Abgleich, Angriff über den Benutzernamen eines Administrators, Beförderung).

**Passwortregeln der zentralen Anmeldung (Realm Stand 15):** Quelle ist Sicherheit → Einstellungen (`pwMin`, `pwComplex`,
`lockAfter`, `lockMinutes`). Die Anwendung darf in Keycloak keine Realm-Einstellungen ändern; übernommen werden die Werte mit
`deploy/anmeldung/konten.sh richtlinien` (auch in `realm-aktualisieren`): `passwordPolicy` mit `length(max(12, pwMin))`,
bei „gemischt“ `upperCase(1) and lowerCase(1) and digits(1)`; `failureFactor = lockAfter`, Sperre `lockMinutes` je Konto.
`konten_min_laenge()` nutzt dieselbe Mindestlänge für Prüfung, Meldungen und erzeugte Startpasswörter.

### Lokale Anmeldung (nur Notzugang und Testserver)

Die eigenen Verfahren leben weiter, weil der Notzugang und die E2E-Tests sie brauchen:

| Verfahren | Ort |
| --- | --- |
| Benutzername + Passwort, Sperre nach Fehlversuchen, gleiche Laufzeit für unbekannte Namen | `aktionen/zugang.php` (`login`), `lib/nutzer.php` (`login_failure`, `ghost_lock`, `dummy_verify`, `anmeldung_angleichen`) |
| Bremse je Adresse (Dokument `logins`) | `lib/protokoll.php` (`attempts_check`, `attempts_record`): 5 Fehlversuche → 10 Min. Sperre; eine erfolgreiche Anmeldung nimmt nur die Fehlversuche **für denselben Namen** zurück (Feld `wer`, Prüfsummen der Namen), nicht die für andere Namen (sonst Passwort-Spraying mit eigenem Zugang); Fehlversuche verfallen eine Stunde nach dem letzten; Mitarbeiter und Kunden zählen getrennt (`$bereich`) |
| Zweiter Schritt TOTP / Wiederherstellungscodes | `login_2fa`, `twofa_begin|enable|disable`; `lib/sicherheit.php` (`totp_check`: jeder Code nur einmal) |
| Passkeys (eigene WebAuthn-Prüfung, ADR-003 Befund B-3) | `lib/passkey.php`, `aktionen/passkey.php`; Herkunft = aufgerufener Host (`passkey_origin`) |
| Vertraute Geräte | `lib/geraete.php`: Cookie `__Host-WA_GERAET`, gespeichert nur die Prüfsumme. Ein vertrautes Gerät umgeht **nur eine Sperre** durch fremde Fehlversuche – nie Passwort oder zweiten Faktor |
| Passwortbestätigung | Aktion `reauth` → `confirm_password()` (kontoweite Bremse: 5 Fehlversuche → 10 Min.) |

Alle diese Aktionen tragen im Aktionsregister `lokale_anmeldung = true` (`regeln/aktionen/plattform.toml`, für die
Kundenanmeldung `regeln/aktionen/angebot.toml`). Der Einstieg sperrt sie auf Keycloak-Hosts:

```php
if ($AKTION !== null && $AKTION['lokale_anmeldung'] && oidc_modus()) fail('Die Anmeldung erfolgt zentral über die STAFL-Anmeldung.', 403);
```

Neue Mitarbeiter-Oberflächen bauen **keine** eigene Anmeldung (GR-110). Wer ein neues Anmeldeverfahren für Kunden
braucht, setzt `lokale_anmeldung = true`.

## 4.3 Sitzungen und Prüfreihenfolge

### Cookies (GR-108)

| Cookie | Wofür | Gesetzt von |
| --- | --- | --- |
| `__Host-oidc_sitzung`, `__Host-oidc_state_*` | Sitzung bzw. Anmeldezustand von mod_auth_openidc, je Host | `apache-oidc.conf` |
| `__Host-WA_ADMIN` | PHP-Sitzung: Mitarbeiter (`uid`, `csrf`, `sid` …) und auf der Kundenseite Kunden (`kid`, `kcsrf`, `ksid` …) | `start_session()` |
| `__Host-WA_GERAET` | vertrautes Gerät (nur lokale Anmeldung) | `lib/geraete.php` |

`start_session()` setzt `Secure` (über HTTPS), `Path=/`, kein `Domain`, `HttpOnly`, `SameSite=Strict`,
`session.use_strict_mode`. Über einfaches HTTP (lokale Tests) fehlt das Präfix, weil Browser `__Host-` dort verwerfen.
Ein altes `WA_ADMIN` ohne Präfix wird über HTTPS nicht gelesen, sondern gelöscht. **Nie** ein Cookie mit
`Domain=dashboard-stafl.de` setzen. Eine Sitzung gilt nur über dieses Cookie; die Kopfzeilen der früheren App
(`X-WA-Client`, `X-WA-Sitzung`) haben seit 18.11.2026 keine Wirkung mehr.

**Keine Sitzung ohne vorgelegte Kennung (seit 15.11.2026).** `start_session()` legt für jede neue Kennung sofort eine
Sitzungsdatei an und schickt ein Cookie. Deshalb rufen `current_user()` (`lib/sitzung.php`), `current_customer()`
(`lib/kunden.php`), `fw_mitarbeiter()` (`lib/firewall.php`) und `druck_angemeldet()` (`module/angebot/druck.php`) es nur
auf, wenn `sitzung_vorhanden()` wahr ist: Es läuft schon eine Sitzung, oder der Aufrufer legt eine Kennung vor – im
Browser das Sitzungs-Cookie (auch das alte `WA_ADMIN` ohne Präfix, damit es weiter gelöscht wird). Vorher legte jede anonyme Anfrage an eine öffentliche Aktion (`kunde_status`, `offer`,
`kunde_merkliste`, `kunde_logout`) eine leere Sitzungsdatei an, die bis zum Ende der Leerlaufzeit liegen blieb.
Wer eine Sitzung **anlegen** will (`login`, `kunde_login`, `kunde_token_set`, Passkeys, OIDC), ruft `start_session()`
weiterhin unbedingt auf – für angemeldete Nutzer ändert sich nichts.

**Leer gebliebene Sitzungen werden wieder entfernt (seit 22.11.2026).** `sitzung_vorhanden()` sieht nur, *dass* ein
Cookie einen Wert hat, nicht ob es die Sitzung gibt. Mit einer frei erfundenen Kennung kam deshalb jede anonyme Anfrage
weiter zu `start_session()`; PHP verwarf die Kennung (`session.use_strict_mode`), legte aber unter einer neuen sofort
eine Datei an – eine Datei je Anfrage. `start_session()` merkt jetzt, wenn die vorgelegte Kennung nicht übernommen
wurde, und entfernt die Sitzung am Ende der Anfrage wieder, solange `$_SESSION` leer geblieben ist
(`register_shutdown_function` → `session_destroy`). Das deckt auch `kunde_login` und `kunde_token_set` ab, die
`start_session()` vor der Prüfung der Zugangsdaten aufrufen. Das `Set-Cookie` lässt sich nicht zurücknehmen
(`session_start()` hat die Kopfzeile schon gesendet, und `header_remove('Set-Cookie')` würde auch das Löschcookie für
das alte `WA_ADMIN` entfernen) – es bleibt wirkungslos stehen, weil es keine Sitzung benennt. Eine echte Anmeldung
schreibt `uid` bzw. `kid` in die Sitzung und behält sie. Geprüft in `tests/e2e/test_sitzung_cookie.py`.

### Sitzungsregister

`sign_in()` vergibt eine neue Sitzungskennung (`session_regenerate_id(true)`), ein neues CSRF-Token
(`bin2hex(random_bytes(32))`) und trägt die Sitzung in das Dokument `sitzungen` ein (`sess_register`, Kennung `sid`).
`current_user()` verlangt bei lokaler Anmeldung: Konto aktiv, `sv` des Kontos = `sv` der Sitzung, Eintrag im Register.
Daraus folgt:

- Passwortwechsel, Zurücksetzen des zweiten Faktors oder Sperren erhöhen `sv` → alle anderen Sitzungen enden.
- Zentrale Anmeldung: Setzt die Verwaltung ein Passwort oder entfernt sie den Einmalcode, enden alle Sitzungen der Person in der Anwendung
  und in Keycloak (`konten_abmelden`). Antwortet Keycloak nicht, verlangt die Anwendung trotzdem eine neue Anmeldung.
- Administratoren beenden Sitzungen über `session_end` (Registereintrag weg).
- Leerlauf: `idleMinutes` (Standard 480) in `start_session()` und `sess_prune()`. Hintergrundabfragen
  (`bg_request()`: `draft_ping`, `draft&bg=1`) zählen nicht als Aktivität. `start_session()` setzt
  `session.gc_maxlifetime` auf Leerlaufzeit + 10 Minuten (das Image hat keine php.ini; PHP räumte sonst nach 24 Minuten
  ohne Anfrage ab – betraf vor allem Kunden).

### Was der API-Einstieg vor jeder Aktion prüft

Reihenfolge in `app/api/index.php` (Eigenschaften der Aktion aus `lib/aktionen-liste.php`, erzeugt aus
`regeln/aktionen/*.toml`):

1. `herkunft_pruefen()` (`lib/herkunft.php`, GR-109): `Sec-Fetch-Site` muss fehlen, `same-origin` oder `none` sein –
   `same-site` (Nachbar-Subdomain) und `cross-site` → 403. Bei allem außer GET/HEAD muss ein mitgesendeter `Origin`
   genau `Schema://Host` sein. Ausnahme nur `fremde_herkunft` (heute `abmelden1`, RFC 8058). Abweisungen zählen nicht
   für die Firewall.
2. `host_pruefen()` (GR-109, nur auf Keycloak-Hosts): Aktionen einer Oberfläche mit eigener Seite (heute `hr.intern`,
   `crm.intern`, `marketing.intern`, `plattform.anmeldung`) gibt es nur auf ihrem Host; auf einem solchen Host gibt es sonst nur Plattform-Aktionen mit
   `wartung_frei` (Status, Abmelden, Modulübersicht). Sonst 404. Ebenso auf dem Dashboard-Host (`dashboard.start`,
   `host_nur_grundaktionen`): dort nur diese Grundaktionen. Nennt eine Oberfläche im Register einen `host`, gelten ihre Aktionen
   auf dessen Host statt auf einem eigenen (`oberflaeche_host`; heute `lernen.intern` auf `dashboard.start`). Angebot, Verwaltung und Bestand teilen sich die Aktionen von
   `angebot.eingabe`.
3. Schreibende Aktionen (`schreibend`): nur POST (405) mit `Content-Type: application/json` (415).
4. Stilllegung (410 `umgezogen`, 4.1) und Sperre `lokale_anmeldung` auf Keycloak-Hosts (403).
5. `fw_guard()` (Firewall), Ländersperre, Wartungsmodus der Kundenseite (`kunden_wartung`), IP-Freigabe des
   Eingabebereichs.
6. `modul_durchsetzen()` (Freigabe/Wartung, 4.5) und `modul_zugang_durchsetzen()` (Modulzugang, 4.4).
7. Erst dann die Aktion – und **die Aktion selbst** prüft Anmeldung, CSRF und Recht.

Das Register ersetzt keine Rechteprüfung (`regeln/aktionen/LIESMICH.md`).

### CSRF

`require_auth(true)` (bzw. `require_perm($recht, true)`) vergleicht `X-CSRF-Token` mit `$_SESSION['csrf']` per
`hash_equals` → sonst 403 mit `code: csrf` (über `require_csrf()`). Das Token liefern `status`/`login` an die Oberfläche. Für Aktionen, die bewusst ohne
vollständige Anmeldeprüfung laufen (z. B. `twofa_begin`), gibt es `require_csrf()`; Kunden haben ein eigenes Token
(`require_customer_csrf()`, `kcsrf`). Jede schreibende Aktion prüft CSRF – die JSON-Pflicht im Einstieg allein genügt
nicht.

### Bestätigung vor sensiblen Aktionen

Katalog `BESTAETIGUNG` in `lib/sicherheit.php`: Schlüssel = Aktion, `[Bereich, Bezeichnung, fest]`. „Fest“ (Nutzer,
Rechte, Sitzungen, Sperren, Sicherheit, Postfach, Modulfreigabe/-wartung/-tester) ist immer Pflicht; die übrigen kann
ein Administrator abschalten (`bestaetigungAus`). Unbekannte Schlüssel verlangen immer eine Bestätigung. Gültigkeit:
`bestaetigung_sekunden()` (5, 15, 30 oder 60 Min., Standard 5).

```php
$me = require_admin_confirmation('rechte_save');                          // Administrator + Bestätigung
$me = require_perm_confirmed('kunden.bearbeiten', 'kunde_save');          // Recht + Bestätigung
```

Beide verlangen Anmeldung und CSRF und prüfen `adminConfirmedAt` gegen die Gültigkeit und die Sitzungsversion. Sonst
antworten sie 403 `confirmation_required` (lokal: Passwortdialog → Aktion `reauth`) bzw. auf Keycloak-Hosts – bei
beiden – 403 `reauth_required` mit der Adresse einer frischen Keycloak-Anmeldung (`anmelden`, `max_age=0`; 4.2). Der Test `bestaetigung` prüft, dass jede Stelle ihren
Katalogschlüssel nutzt; neue sensible Aktionen bekommen einen Eintrag in `BESTAETIGUNG`.

## 4.4 Rollen und Rechte

Alles in `lib/rechte.php`; Zuordnung Recht → Modul in `regeln/berechtigungen.toml`.

**Rollen**

- `admin`: fest, hat alle Rechte (`user_perms` liefert den ganzen Katalog) und als einzige die
  Administratoren vorbehaltenen Bereiche (`PERMS_ADMIN_ONLY`: Mitarbeiter und Rechte, Sicherheit und Wartungsmodus,
  E-Mail-Postfach/Signatur/Benachrichtigungen; dazu Modulfreigabe, -wartung und -tester). Diese Aktionen prüfen
  `require_auth(…, 'admin')` bzw. `require_admin_confirmation()`.
- `viewer`, `editor`: Standardrollen; Rechte im Dokument `rechte` (`roles`, `bekannt`), sonst die Standards aus `d`.
- Eigene Rollen `r<8 hex>` im Dokument `rollen` (`eigene`, `namen`), gepflegt über `rolle_save`/`rolle_loeschen`.
- Ein Mitarbeiter hat `role` und optional weitere `rollen`; die Rechte addieren sich (`user_rollen`). `admin` gibt es
  nur als Hauptrolle.
- **Schreiben des Dokuments `rechte`** (beide Wege: `rechte_save` und `rolle_save` für eine Standardrolle) läuft über
  `rechte_schreiben()` unter `with_lock('rechte')` – Lesen und Schreiben in einem Abschnitt, sonst verlöre ein
  gleichzeitiges Speichern eine Änderung (ein entzogenes Recht käme zurück). In `rolle_save` liegt diese Sperre immer
  innerhalb von `with_lock('rollen')`; die Reihenfolge ist überall gleich, damit sich nichts verklemmt. Dazu zählt
  `rechte_schreiben()` die Revision `rev` hoch: Die Oberfläche schickt die `rev` zurück, die die Aktion `rechte`
  geliefert hat, und ein Speichern auf veraltetem Lesestand wird mit 409 „Bitte neu laden“ abgelehnt (wie
  `gruppen_speichern`). Ohne `rev` in der Anfrage (ältere Oberfläche, Skripte) wird wie bisher gespeichert; `rev` ist ein
  neues optionales Feld (GR-006).
- **Zwei Administratoren, dieselbe Rolle:** Jede Rolle trägt in der Antwort von `rechte` einen `stand` (`rolle_stand()`: Name,
  Beschreibung, Rechte). Die Oberfläche schickt ihn mit `rolle_save` zurück; hat inzwischen jemand anders dieselbe Rolle
  geändert, antwortet der Server mit 409, die Seite lädt den neuen Stand und lässt die eigenen Änderungen stehen. Eine
  Änderung an einer anderen Rolle stört nicht. Ohne `stand` (ältere Oberfläche) wird wie bisher gespeichert.

**Wirksame Rechte** (`user_perms`): Rechte aller Rollen + `grant` → Voraussetzungen ergänzen (`rights_close`, Feld `r`:
wer bearbeiten darf, darf auch sehen) → `deny` abziehen → alles entfernen, dessen Voraussetzung jetzt fehlt.
`rights_clean` verwirft unbekannte Schlüssel. Für Administratoren gibt es kein `grant`/`deny`.

**Katalog** (`perms_katalog`): `PERMS` plus `<modul>.zugang` für jedes Modul mit Kachel im Modulregister (Standard:
beide Standardrollen). Neue Rechte, die nach dem letzten Speichern dazukamen, bekommen die Standardrollen mit ihrem
Standardwert (`bekannt`), damit z. B. ein neuer Modulzugang niemandem die Kacheln nimmt. Rechte mit `'e' => true`
(„Standard an auch in eigenen Rollen“, z. B. `crm.umsatz_euro`, `crm.umsatz_kg`) gelten zusätzlich in jeder eigenen Rolle,
bis ein Administrator sie gespeichert hat (`bekannt` der Rolle, `rolle_save`); neue eigene Rollen haben sie vorgewählt.

**Darstellung in Verwaltung → Rollen und Rechte** (nur Anzeige, nie Prüfung): `rights_catalog()` liefert je Recht
zusätzlich `stufe` (`zugang` | `ansehen` | `bearbeiten` | `voll` | `sensibel`), `sensibel` und `vorschau`. Die Stufe
ergibt sich aus der Art (`sehen` → Ansehen, `machen` → Bearbeiten), `PERMS_STUFE_VOLL` (freigeben, verwalten, löschen)
und `PERMS_SENSIBEL` (Einkaufswerte, Kontaktdaten-Export, Personaldaten, Kundenzugänge, Notfall – gehören zu keiner Stufe,
werden einzeln vergeben). `PERMS_VORSCHAU` ordnet einem Recht ein Vorschau-Bild zu (`app/assets/admin-rollen-vorschau.js`,
fest gezeichnete Beispieldaten). Die Oberfläche fasst damit je Modul zu „Kein Zugang · Ansehen · Bearbeiten · Voll“
zusammen (sonst „Angepasst“ bzw. „Nur Zugang“); gespeichert wird weiter nur die Liste der Rechte (`rolle_save`).

**Mitarbeiter „ohne Anmeldung“** (Feld `zugang` = `false`, z. B. nur für die Urlaubsverwaltung angelegt) können sich
nie anmelden: `nutzer_hat_zugang()` wird neben `active` auch in der eigenen Anmeldung (`login`) und bei Keycloak
(`oidc_aktiv`) geprüft, und das Serverwerkzeug `deploy/passwort-zuruecksetzen.php` lehnt solche Konten ab. Sonst entstünde
ein anmeldefähiges Konto, das Verwaltung, HR und QS weiter als „ohne Anmeldung“ zeigen und das die Kontenübersicht des
Moduls Sicherheit gar nicht auflistet. Eine Anmeldung richtet man in der Verwaltung ein.

**Vertreter am Mitarbeiter** (Feld `vertreter`, `user_save`, Prüfung `nutzer_vertreter`): Nummer aus Stammdaten →
Vertreter. Das CRM zeigt damit „Mein Cockpit“ mit den Kunden dieses Vertreters (Vertreter oder Vertreter 2). Ohne das
Feld in der Anfrage (ältere Oberfläche) bleibt es unverändert; eine nicht mehr vorhandene Nummer bleibt speicherbar.

**Prüfen in einer Aktion**

```php
$me = require_perm('crm.sehen');                 // lesen
$me = require_perm('crm.bearbeiten', true);      // schreiben: zusätzlich CSRF
if (may($me, 'bestand.einkaufspreise')) { … }    // Teilinhalt nur mit Recht (z. B. EK, GR-008)
```

`require_auth($write, $role)` prüft eine Rollenstufe (`ROLES`: viewer 1, editor 2, admin 3; eigene Rollen zählen 1).
Für Fachrechte immer `require_perm` verwenden, nicht die Stufe – heute fragt nur noch `admin` die Stufe ab.

**Modulzugang:** `modul_zugang_durchsetzen()` im Einstieg prüft für jede nicht öffentliche Aktion **zwei** Module und
weist ohne `<modul>.zugang` mit 403 `kein_modulzugang` ab:

1. das Modul des **Hosts** (aus `WA_OBERFLAECHE`, sonst der Oberfläche der Aktion außer `angebot.eingabe`) – dann ist die
   ganze Oberfläche gesperrt (`seite: true`, die Oberfläche zeigt „Kein Zugang“ mit Rückweg zum Dashboard);
2. das Modul der **Aktion** selbst (Feld `modul` im Aktionsregister), dessen Daten sie liest und schreibt – dann ist nur
   diese Aktion gesperrt (`seite: false`, die Seite bleibt stehen und der Aufrufer zeigt den Fehler).

Ausgenommen: Aktionen der Module `plattform`/`dashboard` (kein Zugangsrecht), `oeffentlich`, `wartung_frei`.
Für den **Host** lässt `modul_host_frei()` auch den Zugang eines Teilmoduls gelten (`teil_von`, z. B. Import →
Verwaltung: die Kachel der Importzentrale liegt auf dem Verwaltungs-Host). Für das **Modul der Aktion** zählt
`modul_zugang_frei()`, und die Teilmodul-Beziehung wirkt dort **nur von oben nach unten**:

* der Zugang des **Obermoduls** gilt auch für seine Teilmodule – wer `verwaltung.zugang` hat, kommt an die Aktionen der
  Importzentrale (Modul `import`), ohne dass ihm jemand `import.zugang` einzeln geben muss;
* der Zugang eines **Teilmoduls** gilt **nie** für das Obermodul – `import.zugang` ohne `verwaltung.zugang` öffnet keine
  Verwaltungsaktion (Sicherheitsfund 22.11.2026: vorher maß das Tor auch das Modul der Aktion mit der laxen
  Host-Funktion, und `import.zugang` ersetzte den entzogenen `verwaltung.zugang` bei 16 modulfremden
  Verwaltungsaktionen, darunter `kunde_save`, `kunden_import` und `vertreter_save`; es blieb nur das Fachrecht).

So verliert keine Rolle etwas, in keiner Richtung; nachgezählt über alle Aktionen des Registers in
`tests/e2e/test_rollen.py` (beide Richtungen) und `tests/e2e/test_importzentrale.py`. Der
Modulzugang ersetzt keine Einzelrechte: ein Recht wie `kunden.sehen` kann in mehreren Modulen genutzt werden.

**Der Modulzugang ist eine Berechtigung, keine Anzeigeregel (seit 15.11.2026, Sicherheitsfund):** Vorher wurde nur der
Host gemessen. Weil der gemeinsame Eingabebereich Angebot, Bestand, Verwaltung, Einkauf und HR auf drei Hosts bündelt,
war ein entzogener Zugang dort wirkungslos: mit `hr.verwalten` ohne `hr.zugang` ließen sich Personaldaten über den
Angebots- oder Verwaltungs-Host lesen und schreiben, mit `bestand.sehen` ohne `bestand.zugang` Charge, Menge, MHD und
Einkaufspreise. Wer einen Bereich nicht betreten darf, bekommt seine Daten jetzt auf **keiner** Adresse mehr – wie es
`require_modulzugang()` und die Dashboard-Sonderregel (`herkunft.php`) schon vorsahen.

**Ausnahmen im Register (`zugang_gemeinsam = true`):** Ein paar Aktionen des gemeinsamen Eingabebereichs arbeiten
modulübergreifend; dort autorisiert allein das Fachrecht, geprüft bleibt der Modulzugang des Hosts. Heute: Stammdaten
(`master`, `master_save`, `vkgruppen`, `angebotskategorien`), Kunden und Kundengruppen (`kunden`, `kundengruppen`) für
den Angebotseditor sowie Angebotsliste, Kundenzugangs-Mail und Postfach-Kurzinfo (`offers`, `kunde_mail`, `mail_info`)
für die Kundenverwaltung und die Einkaufsansicht (`einkauf`, `einkauf_melden`), die noch im Angebotsbereich liegt.
Die Ausnahme für `kunde_mail` gilt der Kundenzugangs-Mail (Einladung, Passwortlink): der Zweig `type=angebot` baut
dieselbe Wochenangebots-Mail wie der Versand und ruft deshalb selbst `require_modulzugang('versand', true)` nach und
prüft die Empfänger mit `wochenmail_grund()` wie der Wochenversand (Befund 22.11.2026).
Die Liste steht als `ZUGANG_GEMEINSAM` in `werkzeuge/regeln.py` – die CI lehnt jeden weiteren Vermerk ab, Erweiterung nur
im Plattform-PR mit Begründung. Zusätzlich verlangen Aktionen, die Inhalte eines Moduls ausliefern und sonst nur die
Anmeldung prüfen würden, weiter `require_modulzugang()` (Entwurf `draft`, Versionen, Kundenangebote und Vorschau für
Mitarbeiter: `angebot.zugang`; Veröffentlichen und Senden: `versand.zugang`; Importzentrale: den Zugang des
**Eigentümers** der Importart, siehe 4.4 unten). Der Dashboard-Host nimmt keine Fachaktionen an (Schritt 2).

**Folge für die Rechtevergabe:** Standardrollen (`viewer`, `editor`) haben alle Modulzugänge – für sie ändert sich
nichts. Eine eigene Rolle, die ein Fachrecht ohne den Modulzugang seines Moduls hat (z. B. „Personalstelle“ mit
`hr.verwalten`, weil sensible Rechte einzeln angekreuzt werden), braucht den Zugang jetzt zusätzlich. Die Zugänge
stehen in der Rechteübersicht je Modul als „Modul … öffnen“.

**Importzentrale:** `import_vorbereiten()` prüft neben dem Fachrecht `require_modulzugang($a['eigentuemer'])` – die
Zentrale ruft die Vorschau- und Übernahmefunktionen fremder Module auf; der Eigentümer steht erst zur Laufzeit in der
Importart. `import_arten` zeigt nur Importarten, deren Eigentümer-Modul dem Nutzer offensteht. Ihre vier Aktionen
gehören seit dem 22.11.2026 dem Modul `import` (`regeln/aktionen/import.toml`, Kachel Verwaltung → Import): sie
verlangen `import.zugang` **oder** den Zugang des Obermoduls `verwaltung.zugang` (Teilmodul, siehe oben) – umgekehrt
öffnet `import.zugang` keine Verwaltungsaktion mehr.
**Preisverlauf und frühere Wochen (seit 15.11.2026):** Der Preisverlauf trägt keine Kundenpreise mehr – `history_data`
und `history_prev` (Recht `preisverlauf.sehen`) liefern sie nicht, und `history_from_model()` schreibt sie nicht in
`historie/*`. Nur die Vorwochenpreise je Kundenangebot gehen in `history_prev` zusätzlich mit `angebot.zugang` heraus
(GR-002). Frühere Wochen (`angebot_woche`) verlangen für die Quelle Preisverlauf `preisverlauf.sehen`, der Abgleich des
Entwurfs samt Anwesenheitsliste (`draft_ping`) `angebot.zugang`.
**Preisänderung zur Vorwoche (seit 20.11.2026):** `offer&vergleich=vorwoche` hat kein eigenes Recht, sondern dieselben
Prüfungen wie `offer` – öffentlich nur das Wochenangebot (dessen Änderungen, nie Kundenpreise), Kundenangebote nur für
angemeldete Kunden mit Freischaltung bzw. Mitarbeiter mit `angebot.zugang`, die Vorschau (`draft=1`) nur mit
`angebot.zugang`; Einzelangebote nie. Der Versandschalter `preis` braucht `wochenangebot.senden` wie der Versand selbst.
Die Übersicht der Änderungen nennt Kundenpreise: in der Vorschau (`versand_vorschau`) erscheint sie nur mit
`modul_zugang_frei($me, 'angebot')`, sonst kommt die Vorschau ohne Übersicht mit `hinweis` (die E-Mail an den Kunden enthält
sie trotzdem – er sieht nur sein eigenes Angebot).
**Angebot als PDF im CRM (Entscheidung des Inhabers 02.01.2027):** Das Wochen- oder Kundenangebot eines Kunden als PDF ansehen und senden
verlangt zusätzlich `angebot.zugang` (`crm_angebot_pdf_recht`). Ohne diesen Zugang bleibt der Link. Interessenten bekommen das öffentliche
Wochenangebot, dafür ist der Zugang nicht nötig.

**Abgeleitete Angaben hängen am selben Recht wie die Angabe selbst.** Unterdrückt eine Antwort eine Zahl, weil das Recht
fehlt, darf sie auch nicht als Summe, Zähler, Warnhinweis, Sortierung oder Fehlertext wieder auftauchen – wer die Anfrage
bestimmt, fragt sonst Zeile für Zeile ab, was die Antwort einzeln verweigert. Beispiele aus der Durchsicht vom
15.11.2026: die Importvorschau der Stammdatenlisten zählt entfallende Einträge mit zugeordneten Kunden nur noch mit
`kunden.sehen` (`gruppen_import_vorschau`, derselbe Schalter `$zaehlt` wie für die Zahl je Zeile); die
Vertretungsprüfung in HR nennt die genauen Abwesenheitstage nur im Rahmen der Abteilungsgrenze des Kalenders
(`hr_antrag_zeitraum`). Dasselbe Beispiel ein Schritt weiter (Audit run-3, Entscheidung des Inhabers 22.11.2026): auch
„verfügbar / nicht verfügbar“ ist eine abgeleitete Angabe – bei einem Zeitraum von einem Tag ist sie genau der verborgene
Abwesenheitstag. Deshalb reicht es nicht, das Feld `status` wegzulassen; die **Auswahl** ist begrenzt. Als Vertretung
nimmt der Server nur an, wen der Anfragende im Kalender ohnehin sähe (eigene Abteilung, `hr.verwalten` oder
`hr.uebersicht`) oder wen die Personalstelle fest hinterlegt hat – sonst 422 mit derselben Meldung wie bei einer
unbekannten Person. Merkregel: Wer eine Angabe nicht sehen darf, darf sie auch nicht abfragen – die Grenze gehört dorthin,
wo die Eingabe entsteht, nicht in den Antworttext.

**Versand (seit 13.11.2026):** Veröffentlichen und Senden liegen im Modul `versand` mit eigenem Modulzugang `versand.zugang`
(`zugang_rollen = []` – keine Standardrolle, nur Administratoren). Die bestehenden Rechte `angebot.veroeffentlichen`,
`wochenangebot.senden` und `sonderposten.senden` behalten ihre Schlüssel (gespeicherte Rollenrechte bleiben gültig), stehen im
Katalog aber beim Modul Versand und wirken **nur zusammen mit dem Zugang**. Auf dem Versand-Host setzt das
`modul_zugang_durchsetzen()` durch; die bisherigen Aktionen `publish`, `kunden_rundmail`, `restposten_info` und
`kunden_restposten` (Angebot-Host, für ältere offene Fenster und Tests) rufen zusätzlich `require_modulzugang('versand')` –
sonst ließe sich der Zugang über die Schnittstelle umgehen. `publish` verlangt seit 15.11.2026 wie
`versand_veroeffentlichen` die `revision` als Pflichtfeld und nimmt ein Modell im Anfragekörper nur von jemandem an, der
`angebot.bearbeiten` hat: der Inhalt (Preise, Kundenpreise, Bezeichnungen, Werbung und die Kalenderwoche – und mit ihr die
Schnappschüsse in Preisverlauf und Wochenablage) gehört zum Bearbeitungsrecht. Wer nur freigeben darf, veröffentlicht den
gespeicherten, geprüften Entwurf (`angebot_veroeffentlichen(null, $revision)`).

Ebenso die alte Vorschau `kunden_mail_vorschau` (seit
15.11.2026): für „woche“/„angebot“/„restposten“ den Modulzugang, für „restposten“ zusätzlich `sonderposten.senden`, weil
darin die Sonderpreise eines Kundenangebots stehen (GR-002, GR-005, Befund 15.11.2026). Vorschauen zeigen außerdem nie
einen wirksamen Code: der Kundensatz geht ohne Kennung in die Vorlage (`mail_vorschau_kunde()`, `lib/kundenmail.php`),
damit `abmelde_url()` den Platzhalter `BEISPIEL` einsetzt – wie `#zugang=BEISPIEL` bei Einladung und Passwort-Link.
Das gilt ebenso für `versand_vorschau` im Modul Versand (seit 22.11.2026; vorher stand dort der echte, unbefristete
Abmeldecode des Kunden im Vorschau-HTML). Jeder Abruf der Vorschau steht als Vorgang `mail` im Protokoll.

`angebot.veroeffentlichen` hat bewusst keine Voraussetzung `r`
auf den Zugang: `rights_close` würde ihn sonst jedem Bearbeiter mitgeben. Folge für die Vergabe: Bearbeiter haben
`angebot.veroeffentlichen` als Standard ihrer Rolle – wer ihnen `versand.zugang` gibt, gibt ihnen das Veröffentlichen; für
„nur ansehen“ das Recht in der Rolle abwählen oder bei der Person verbieten. Die Änderungsliste mit Preisen
(`versand_aenderungen`) verlangt zusätzlich `require_modulzugang('angebot')`, Empfänger und Vorschau das jeweilige Senden-Recht.

**Namensregel (GR-103):** Neue Rechte heißen `<modul>.<recht>` (z. B. `crm.exportieren`) und brauchen dann keinen
Eintrag in `berechtigungen.toml` (Zuordnung über das Präfix, `recht_modul`). Bestehende Schlüssel nie umbenennen – sie
stehen in gespeicherten Rollen und in `grant`/`deny`.

**Server vs. Oberfläche:** `me.perms`, `me.modulzugang`, `me.bereich`, Kachelstatus und ausgeblendete Knöpfe sind nur
Anzeige. Jede Aktion muss so geschrieben sein, als gäbe es die Oberfläche nicht (GR-103). Beispiel aus
`aktionen/angebote.php`: Einzelangebote sieht ein Mitarbeiter nur mit `require_modulzugang('angebot')` **und**
`require_perm('einzelangebote.sehen')`. Weil die Aktion `offer` öffentlich registriert ist, überspringt das zentrale Tor
sie ganz – jeder Mitarbeiterzweig einer öffentlichen Aktion muss den Modulzugang selbst nachholen (Sicherheitsfund
22.11.2026: der Zweig für Einzelangebote tat das nicht und gab Kundenpreis und Partie auch ohne `angebot.zugang` und
auch für Entwürfe heraus; der Zweig für Wochen- und Kundenangebote prüfte schon richtig).

## 4.5 Freigabe und Wartung je Oberfläche (GR-102, GR-107)

Die einzige Entscheidungstabelle steht in `regeln/wartung.toml` (Entwicklungsstand × Freigabe × Betrieb × Person,
erste passende Zeile gilt); `werkzeuge/regeln.py erzeugen` überträgt sie nach `lib/module-liste.php`, `lib/module.php`
wertet sie aus (`modul_entscheiden`, `modul_zustand`). `modul_durchsetzen()` im Einstieg weist Aktionen einer
gesperrten Oberfläche ab: Wartung → 503 mit `Retry-After` und `no-store`, sonst 404 („nicht verfügbar“ verrät nichts).
Ausgenommen sind `oeffentlich` und `wartung_frei` (Anmeldung, Abmelden, Status).
Die Wartung gilt zusätzlich (nur Wartung, 503) für die **Oberfläche des Hosts** (`WA_OBERFLAECHE`; Bestand und
Verwaltung haben keine eigenen Aktionen, ihre Hosts nutzen die des Eingabebereichs) und für **schreibende Aktionen
eines Fachmoduls**, die im Eingabebereich liegen, wenn die Oberfläche des Moduls (Kachel-Ziel) in Wartung ist (z. B.
HR-Einstellungen in der Verwaltung bei HR-Wartung; lesen bleibt) – `modul_wartung_weitere`.

- **Person** (`modul_person`): Bei Testfreigabe gilt nur, wer in `tester` eingetragen ist; Administratoren werden
  nicht automatisch Tester. Sonst `administrator` oder `normal`. Administratoren erreichen produktive Oberflächen auch in
  Wartung (Regel 5), aber nie deaktivierte oder nicht freigegebene.
- Das Beenden einer Wartung macht nichts produktiv. Freigabe ändern (`modul_freigabe_save`, `modul_tester_save`,
  `modul_wartung_save`) nur Administratoren mit Bestätigung. Notfall: `deploy/wartung-aus.sh`.
- Der ältere Wartungsmodus der Kundenseite (Dokument `wartung`, `kunden_wartung`) pausiert nur Kundenfunktionen (GR-009).

Wichtig: `zugang = true` heißt nur „Oberfläche erreichbar“. Die Rechte prüft trotzdem jede Aktion.

## 4.6 Kunden (GR-003, GR-104)

Kunden sind eine eigene, externe Nutzergruppe (Dokument `kunden`, Zugang im Feld `login`). Sie melden sich nur auf
`angebot-stafl.de` an; auf Keycloak-Hosts sind `kunde_login`, `kunde_passwort`, `kunde_token_check` und
`kunde_token_set` als `lokale_anmeldung` gesperrt.

- **Anmeldung:** `kunde_login` (`aktionen/kundenportal.php`) mit Sperre nach Fehlversuchen, vertrauten Geräten und
  optionaler Datenleck-Prüfung; Passwort festlegen über Einmal-Link (`kunde_token_*`). Ungültige Links (auch Abmeldelinks)
  zählen im eigenen Bereich `kundelink` (`attempts_key`), nie im Kunden-Login. Beim Abmeldelink zählt seit 15.11.2026 auch
  der **gelungene** Wechsel (`kunde_abmelden`, `abmelden1`, nur wenn sich der Stand wirklich ändert): der Code gilt
  unbefristet, ohne Anmeldung und ohne CSRF-Prüfung – ohne diese Zählung wäre er ein unbegrenzt wiederholbarer
  Schreibzugriff auf das Kundendokument samt Protokolleintrag und Hinweis-E-Mail (Befund 15.11.2026). Es gilt dieselbe
  Grenze wie bei den Fehlversuchen (`max_attempts` je Stunde und Adresse, danach `lock_minutes` Sperre); die Hinweis-Mails
  begrenzt zusätzlich `POSTAUSGANG_HINWEIS_TAG` (10 je Kunde und Tag, geprüft in `abmelde_hinweis_senden()` – also auf
  beiden Versandwegen, mit und ohne Dienst „postausgang“). `kunde_save` verwirft einen offenen Link,
  wenn sich die E-Mail-Adresse ändert oder Kunde bzw. Zugang gesperrt wird.
- **Sitzung:** `kunde_sign_in()` (`lib/kundenmail.php`) vergibt eine neue Sitzungskennung und setzt nur Kundenschlüssel
  (`kid`, `ksv`, `kseen`, `kcsrf`, `ksid`) plus Eintrag im Register `kundensitzungen`. `current_customer()`
  (`lib/kunden.php`) liest Kunde und Zugang bei jeder Anfrage frisch und prüft aktiv, `sv`, Leerlauf und Register.
  Weil jede Kundenanfrage das ganze Register liest, ist es beim Eintragen begrenzt (`ksess_begrenzen`,
  `lib/kundenmail.php`): `KSESS_MAX_ZUGANG` = 10 Sitzungen je Kundenzugang (wie `GERAET_MAX`) und `KSESS_MAX` = 5000
  insgesamt (wie `ANMELDEORT_MAX`). Verdrängt wird die am längsten nicht benutzte Sitzung; sie ist danach abgemeldet.
  Die Grenze je Zugang ist die wichtige: ein Zugang verdrängt nur eigene Sitzungen und kann die Anfragen anderer
  Kunden nicht verlangsamen. `ksess_prune` (`lib/kunden.php`) entfernt zusätzlich alles, was länger als `idleMinutes`
  nicht benutzt wurde.
- **Trennung:** Mitarbeiteraktionen kennen nur `current_user()`/`require_auth()` (`$_SESSION['uid']`); ein Kunde hat
  nie `uid` und damit nie Zugriff auf Aktionen des Eingabebereichs oder auf Mitarbeiter-Hosts. Kundenaktionen prüfen
  `current_customer()` und `require_customer_csrf()`.
- **Freigeschaltete Angebote:** `customer_offers()` = direkt beim Kunden (`customer_offers_direct`, nur bekannte
  Angebote, nie Sonderangebote) + über die Kundengruppe (`customer_offers_gruppe`; ohne zugeordnetes Angebot das
  Wochenangebot – nur, wenn beim Kunden kein Angebot direkt freigeschaltet ist, Inhaber 04.12.2026) + heute gültige, veröffentlichte Sonderangebote der Kundengruppe (`sonder_fuer_kunde`, Modul Angebot). Die Aktion
  `offer` liefert ein nicht öffentliches Angebot nur, wenn es darin steht, und Einzelangebote nur dem eigenen Kunden
  (`$e['kid'] === $k['id']`). Preise löst nur der Server auf (`offer_resolve`, GR-002, GR-005); Bestellpreise rechnet
  nur der Server (GR-004).

## 4.7 Checkliste: neue Aktion schreiben

1. **Register:** Eintrag in `regeln/aktionen/<modul>.toml` mit der richtigen `oberflaeche`; `schreibend = true` für
   alles, was ändert. `oeffentlich`, `wartung_frei`, `fremde_herkunft` nur mit Begründung (letzteres nur über
   `FREMDE_HERKUNFT` in `werkzeuge/regeln.py`). Danach `python3 werkzeuge/regeln.py erzeugen`.
2. **Erste Zeile der Aktion** prüft Anmeldung und Recht: `require_perm('<modul>.<recht>', $schreibend)`. Kein
   `current_user()` mit eigener Logik, keine Prüfung über Rolle oder Kachel.
3. **Schreiben = CSRF:** zweiter Parameter `true`. Nie Daten per GET ändern.
4. **Sensibel?** (Versand an Kunden, Löschen, Zugänge, Sicherheit) → Eintrag in `BESTAETIGUNG` und
   `require_perm_confirmed()` bzw. `require_admin_confirmation()` mit diesem Schlüssel.
5. **Neues Recht** heißt `<modul>.<recht>`, steht in `PERMS` mit Standardrollen `d` und Voraussetzungen `r`
   (z. B. `bearbeiten` setzt `sehen` voraus). Nichts umbenennen.
6. **Antwort nur mit Nötigem:** keine Hashes, Token, Passwörter, Geheimnisse; Teilinhalte mit `may()` filtern (EK nur mit
   `bestand.einkaufspreise`). Daten nach Anmeldung kommen mit `Cache-Control: private, no-store` (setzt `require_auth`).
7. **Kundendaten** nur über `current_customer()` und `customer_offers()`; nie eine Mitarbeitersitzung voraussetzen,
   nie Mitarbeiterdaten an Kunden.
8. **Eigene Modulseite:** Aktionen gehören zur eigenen Oberfläche (z. B. `crm.intern`); `host_pruefen` sperrt sie dann
   auf anderen Hosts. Keine `Access-Control-Allow-*`-Kopfzeilen, keine eigene Anmeldung, keine eigenen Cookies.
9. **Fremde Daten** nur über Funktionen des Eigentümers lesen (GR-101, `regeln/datenverantwortung.toml`).
10. **Protokoll:** `audit()` ohne Passwörter und ohne unnötige personenbezogene Inhalte.
11. **Tests:** ohne Anmeldung (401), ohne Recht (403), ohne CSRF (403), fremder Host bzw. fremde Herkunft, Wartung
    der Oberfläche; passende Gruppen z. B. `rechte`, `rollen_host`, `herkunft`, `oidc_kern`, `bestaetigung`,
    `modul_wartung`, `kunden` (`tests/README.md`; Keycloak-Ablauf in `tests/oidc/`).

## 4.8 Offene Punkte

- GR-108, GR-109 und GR-110 stehen in `regeln/katalog.toml` noch auf `geplant`, obwohl Hosts, Keycloak und
  Aktion ↔ Host für HR und CRM produktiv sind; Angebot, Verwaltung und Bestand teilen sich weiter die Aktionen von
  `angebot.eingabe` (der Modulzugang wirkt dort seit 15.11.2026 über das Modul der Aktion, siehe 4.4 – elf Aktionen
  bleiben als `zugang_gemeinsam` ausgenommen). Eine echte Trennung braucht eigene Oberflächen je Modul im
  Aktionsregister und einen Eingabebereich, der auf jedem Host nur die Daten seines Moduls lädt.

Stand: 2026-11-15
