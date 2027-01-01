# 6 · Oberflächen (Browser)

Wie der Frontend-Code aufgebaut ist und wie man eine neue Ansicht, einen Dialog oder eine Modulseite im gleichen Stil
baut. Alle Oberflächen sind reines HTML/CSS/JavaScript ohne Framework und ohne Build-Schritt: Was im Repository liegt,
lädt der Browser so.

Voraussetzungen und Abgrenzung:

- Dateiübersicht und Design-Zusammenfassung: [Architektur → Browser](../architektur.md#browser-appassets) und
  [Architektur → Dashboard](../architektur.md#dashboard-dashboard). Dieses Kapitel wiederholt sie nicht, sondern erklärt
  Abläufe und Muster.
- Arbeitsregeln, Sicherheitsgrenzen, Definition of Done: [AGENTS.md](../../AGENTS.md).
- Hosts, Anmeldung, Rechte und CSRF aus Serversicht: [Kapitel 4](04-anmeldung-rechte.md),
  [ADR-003](../plattform/adr-003-domains-anmeldung.md). Testen der Oberflächen: [Kapitel 7](07-tests.md).
- Zuständigkeit je Datei: `python3 werkzeuge/regeln.py modul <id>` (Feld `pfade` in `regeln/module.toml`).
  `app/assets/admin.js` gehört dem Modul `angebot` und ist laut Register ein „Hotspot“ – nur kleine, klar abgegrenzte
  Änderungen; `admin.css` und `theme.js` gehören dem Plattformkern.

## 6.1 Seiten, Dateien und Hosts

| Seite | HTML | Skripte (Ladereihenfolge) | Stylesheets |
| --- | --- | --- | --- |
| Kundenseite (Wochenangebot) | `app/index.html` | `theme.js` (im `<head>`), `offer-core.js`, `frontend.js`, `webapp.js` | `app.css` |
| Web-App | `app/manifest.json`, `app/sw.js` | `webapp.js` registriert `sw.js` (nur im sicheren Kontext) | – |
| Rechtsseiten | `app/kontakt/`, `app/impressum/`, `app/datenschutz/` (je `index.html`) | `/assets/theme.js` | `legal.css` (ohne `app.css`, Systemschrift) |
| Eingabebereich | `app/admin/index.html` | `theme.js`, dann am Ende: `offer-core.js`, `vendor/qrcode.js`, `stock-core.js`, `admin.js`, `admin-verwaltung.js`, `../module/angebot/preisverlauf.js`, `../module/bestand/bestandsliste.js`, `../module/verwaltung/artikelstammdaten.js`, `admin-rollen-vorschau.js`, `admin-rollen.js`, `admin-import.js`, `../module/hr/verwaltung-hr.js`, `admin-artikelwahl.js`, `admin-werbung.js`, `admin-einzel.js`, `admin-auswertung.js` | `app.css`, `admin.css`, `admin-import.css`, `../module/hr/verwaltung-hr.css`, `../module/bestand/bestandsliste.css` (Summenzeile der Bestandsliste: Gesamt verfügbar, eingelagert, unterwegs, MHD bis 4 Tage) |
| Dashboard | `dashboard/index.html`, `dashboard/abgemeldet.html` | `../assets/theme.js`, `../assets/format.js`, `../assets/rahmen.js`, `dashboard.js` | `../assets/app.css`, `../assets/rahmen.css`, `dashboard.css` |
| HR · Urlaub | `app/module/hr/index.html` | `../../assets/theme.js`, `hr.js` | `../../assets/app.css`, `hr.css` |
| CRM · Vertrieb | `app/module/crm/index.html` | `../../assets/theme.js`, `cockpit.js` (Mein Cockpit, Master-Cockpit mit der Kachel „MHD-Ware“; „Heute dran“ oben offen, darunter „Heute schon Kontakt“ aus `crm_start.heuteKontakt` – `crm.js` ergänzt es nach jeder neuen Aktivität außer Notizen –, Top-Kunden als `<details>` beim Öffnen zu, keine Karte „Signale“ in der Verkäufer-Ansicht (Inhaber 04.12.2026); unter „Heute dran“ zugewiesene Kontakte der Akquise (`herkunft.zugewiesen`, Interessent) mit der Marke „Akquise“ und die Bestellpausen als `<details class="crm-ck-pausen">`, beim Öffnen zu, auf/zu bleibt beim Neuzeichnen (Inhaber 04.12.2026); erste Ansicht immer eine Verkäufer-Ansicht, der zuletzt gewählte Vertreter in `localStorage`; Kennzahlen-Leiste als `<details>`, beim Öffnen zu; die Auswahl „Mit Signal“ der Kundenliste lädt `crm.js` unabhängig davon über `crm_signale` nach; im Kunden-Pop-up Reiter „Kennzahlen“ und die Karte „Zuletzt gekauft“ der Übersicht, `window.STAFL_CRM_COCKPIT.umsatz`, von `crm.js` aufgerufen – die Übersicht selbst mit „Neue Notiz“, Verlauf, nächstem Schritt und Ansprechpartnern sowie die Kopfknöpfe „Anrufen“ und „E-Mail“ baut `crm.js`; `uebersichtNeu` hält die Karten nach Änderungen im Kundenblatt aktuell, eine angefangene Notiz bleibt beim Neuzeichnen stehen), `einzelangebot.js` (Reiter „Angebote“ im Kunden-Pop-up: Einzelangebote des Kunden, `window.STAFL_CRM_EINZEL`, von `crm.js` aufgerufen), `senden.js` (Karte „Angebote“ der Übersicht und Fenster „Angebot senden“ `#dlg-senden` – auch für „Per E-Mail senden“ im Reiter „Angebote“; Aktionen `crm_angebot_senden`/`crm_einzel_senden` mit `an`, Bestätigung mit Fortsetzen nach Keycloak, `window.STAFL_CRM_SENDEN`; das Wochenangebot geht vorgewählt als PDF im Anhang (Formwahl `#senden-format-w` PDF/Link, „PDF ansehen“ `#senden-pdf` → `crm_angebot_pdf`, Aktion mit `format`; seit 04.12.2026); für Interessenten und Kontakte der Akquise steht oben das öffentliche Wochenangebot (PDF oder Link zur öffentlichen Angebotsseite) – nur wenn `wochenangebotOeffentlich` aus `crm_start` –, der Knopf „Angebot senden“ in der Leiste der Akquise öffnet es mit `data-senden="link"`), `../../assets/offer-core.js` (nur der Excel-Leser für den Import der Akquise), `interessen.js` (Karte „Interessiert sich für“ der Übersicht und Fenster `#dlg-interesse`: Bausteine statt Artikel, Tippen mit Vorschlägen nach der Suchregel der Plattform; speichert das Feld `interessen` über `crm_kunde_save` mit `vorher`; `window.STAFL_CRM_INTERESSEN`), `akquise.js` (Reiter „Akquise“ – seit 04.12.2026 nur mit `crm.master`: `crm.js` setzt den Reiterknopf sonst auf `hidden` und ruft `STAFL_CRM_AKQUISE.start` nicht auf; Liste nach Dringlichkeit, Fenster „Aus dem Pool“ `#dlg-akq-pool` mit Suche auf dem Server und „An Verkäufer geben“ (`#akq-pool-vertreter`, `#akq-pool-zuweisen` → `crm_akquise_zuweisen`), „Neu anlegen“/„Firmendaten bearbeiten“ `#dlg-akq-kontakt` – dasselbe Fenster öffnen der Knopf „Interessent“ der Kundenliste und `#kunden/neu` als „Neuer Interessent“ mit Hinweis `#aq-kunden-hinweis` und Vertreter `#aq-vertreter` (`window.STAFL_CRM_AKQUISE.neu`; speichert mit `crm: true` direkt als Interessent und öffnet ihn im Kunden-Pop-up, Inhaber 04.12.2026), Import `#dlg-akq-import`; ein gezogener Kontakt öffnet sich im Kunden-Pop-up von `crm.js` als `art: "akquise"` – `akquise.js` liefert die Leiste über der Übersicht mit „Ins CRM übernehmen“, „Kein Interesse“, „Zurück in den Pool“ und „An Verkäufer geben“ (`#akq-an`); die Kontakte liegen in der Datenhaltung von `crm.js`, `ersetze()` nimmt sie nicht in die Kundenliste auf; `window.STAFL_CRM_AKQUISE`), `crm.js` (Reiter, Kundenliste, Kunden-Pop-up; der Reiter „Wiedervorlagen“ ist seit 04.12.2026 per `hidden` ausgeblendet, `#wiedervorlagen` öffnet das Cockpit; `amOrt()` hält beim Neuzeichnen nach dem Pop-up die Scrollstelle der Liste – Tabelle am Desktop, Seite am Handy – und gibt dem Knopf der Zeile den Fokus zurück) | `../../assets/app.css`, `crm.css` |
| Marketing · Redaktionsplan | `app/module/marketing/index.html` | `../../assets/theme.js`, `marketing.js` | `../../assets/app.css`, `marketing.css` |
| Controlling | `app/module/controlling/index.html` | `../../assets/theme.js`, `controlling.js` (Grundgerüst), je Bereich ein Skript (`umsatz.js`), das sich mit `STAFL_CONTROLLING.bereich(id, { anzeigen })` anmeldet; Reiter Auswertung der Umsatzstatistik: `umsatz-auswertung.js` (`STAFL_CONTROLLING.umsatzAuswertung`, Formate `STAFL_CONTROLLING.umsatzFormat`), Pop-ups der Auswertung `umsatz-details.js` (`STAFL_CONTROLLING.umsatzDetails`, natives `<dialog>`, am Handy von unten). Leser der Importart `umsatzdaten` für die Importzentrale: `umsatz-import.js`, geladen vom Eingabebereich (`app/admin/index.html`) | `../../assets/app.css`, `controlling.css` |
| Leergut | `app/module/leergut/index.html` | `../../assets/theme.js`, `../../assets/stock-core.js` (WinAB-Bericht .XLS lesen; die .CSV liest `leergut.js` selbst), `leergut.js` | `../../assets/app.css`, `leergut.css` |
| REWE · Vordisposition | `app/module/rewe/index.html` | `../../assets/theme.js`, `rewe.js` | `../../assets/app.css`, `rewe.css` (Gestaltung wie Leergut, Präfix `rw-`) |
| Qualitätssicherung · QM-System | `app/module/qs/index.html` | `../../assets/theme.js`, `qs.js`, `archiv.js` (Ordnerbaum und Eingang), `ordnerimport.js` (Ordner-Import), `verfahren.js` (Reiter „Verfahrensdoku“, nutzt `window.STAFL_QS` aus `qs.js`), `organigramm.js` (Organigramm im Dokument, ebenso über `window.STAFL_QS`; ungespeicherte Zeichnung je Person und Entwurf in `sessionStorage` `stafl-qs-organigramm:<Nutzer>:<Dokument>:<Version>` – nur im Tab, gelöscht nach dem Speichern oder Verwerfen) | `../../assets/app.css`, `qs.css`, `organigramm.css` (Gestaltung „Liquid Glass“ nach dem Designvorschlag, Präfix `qm-`; Dokument-Seitenleiste unter 1100 px als Blatt von unten, Prüfplan unter 760 px als Liste). In „Dokumente“ (nur mit „bearbeiten“) öffnet der Knopf „Eingang“ (mit Zahl, gelb, sobald Dateien darin liegen) einen Dialog: hochladen ohne Ziel, Liste erst beim Öffnen (`qs_eingang`, höchstens 500 Zeilen angezeigt, Suche über Name und Ordnerpfad, Ordner-Filter), Mehrfachauswahl, zuordnen, löschen; „Ordner importieren“ zeigt Vorschau (Frage, wohin der gewählte Ordner gehört, Zuordnung und Freigaben je oberstem Ordner, Dateien je Nummer gruppiert und einzeln abwählbar), Fortschritt und Bericht (Regeln und Ziele nur vom Server, `qs_sammel_plan`, `qs_import_eintragen`). Ordner und externe Dokumente zeigen in der Seitenleiste den Ordnerbaum (`qs_archiv` beim Öffnen, `<details>` erst beim Aufklappen gefüllt, Suche höchstens 500 Zeilen, ZIP je Unterordner); Herunterladen immer über direkte Links |
| Versand | `app/module/versand/index.html` | `../../assets/theme.js`, `versand.js` | `../../assets/app.css`, `versand.css` (Gestaltung „C2“ im gemeinsamen Rahmen, Präfix `vs-`) |
| Hausmeister | `app/module/hausmeister/index.html` | `../../assets/theme.js`, `fotos.js` (Fotos aufnehmen oder wählen, auf dem Gerät verkleinern, hochladen: `window.STAFL_HM_FOTOS(ort, { max, senden })` → `leeren()`, `fertig()`), `hausmeister.js` (Listen, Aufgabe, Formulare) | `../../assets/app.css`, `hausmeister.css` (Gestaltung „C2“ im gemeinsamen Rahmen, Präfix `hm-`) |
| Lernen | `app/module/lernen/index.html`; Fenster einer Übung: `fenster.html` | `../../assets/theme.js`, `lernen.js` (Übersicht, Ablauf, Fortschritt der Mitarbeiter); im Fenster `fenster.js` und `uebung.js` | `../../assets/app.css`, `lernen.css` (Gestaltung „C2“ im gemeinsamen Rahmen, Präfix `ln-`) |

Jede dieser Seiten (außer Web-App und Rechtsseiten) lädt im `<head>` nach `theme.js` zusätzlich `format.js` (Zahlen und
Einheiten, `window.STAFL_FORMAT`) und `suche.js` (Suchregel aller Suchfelder, `window.STAFL_SUCHE`,
[10 Konventionen](10-konventionen.md#suche)).

Alle Pfade sind relativ zur Seite (Rechtsseiten: absolut ab `/`). Damit funktionieren dieselben Dateien auf dem
Testserver (`tests/run_e2e.py`) und auf jedem Produktions-Host.

**Welche Seite auf welchem Host** (Quelle: `Caddyfile`, `deploy/anmeldung/apache-oidc.conf`):

| Host | Inhalt | Bemerkung |
| --- | --- | --- |
| `angebot-stafl.de` (`{$DOMAIN}`) | Kundenseite, Rechtsseiten, `/api/`; `/admin/` = alter Eingabebereich | Mit `WA_EIGENE_ANMELDUNG=aus` (Standard in `docker-compose.anmeldung.yml`) meldet `status` das Feld `umgezogen`, die Seite leitet weiter; übrige Aktionen 410 ([4.1](04-anmeldung-rechte.md#stilllegung-des-alten-eingabebereichs)) |
| `dashboard-stafl.de` | `/` → `/dashboard/` | `WA_OBERFLAECHE=dashboard.start` |
| `angebot.dashboard-stafl.de` | `/` → `/admin/` | Eingabebereich, Bereich `angebot.eingabe` |
| `verwaltung.dashboard-stafl.de` | `/` → `/admin/`, `/import/` → `/admin/?ansicht=importe&nur=import` | Bereich `verwaltung.verwaltung` (bzw. `verwaltung.import`) |
| `bestand.dashboard-stafl.de` | `/` → `/admin/` | Bereich `bestand.intern` |
| `hr.dashboard-stafl.de` | `/` und `/admin/…` → `/module/hr/` | nur Aktionen von `hr.intern` (GR-109) |
| `crm.dashboard-stafl.de` | `/` und `/admin/…` → `/module/crm/` | nur Aktionen von `crm.intern` (GR-109) |

Alle `*.dashboard-stafl.de`-Hosts sind dieselbe Anwendung im Container `app-mitarbeiter` (Caddy → `app-mitarbeiter`, getrennt
von der Kundenseite, ADR-007) mit je eigenem Keycloak-Client
und eigener Sitzung. Apache setzt je Host `WA_OBERFLAECHE`; daraus macht der Server `me.bereich`
(`app/api/lib/sitzung.php`).

**Das Dashboard liegt außerhalb von `app/`.** Der Container bindet `./dashboard` nur über die Ergänzungsdatei
`deploy/anmeldung/docker-compose.anmeldung.yml` nach `/var/www/dashboard` ein; `apache-oidc.conf` macht es mit
`Alias /dashboard /var/www/dashboard` **nur auf den Keycloak-Hosts** erreichbar. Unter `angebot-stafl.de` gibt es kein
Dashboard. `abgemeldet.html`, `dashboard.css` und `/assets/` sind ohne Anmeldung abrufbar (Abmeldeseite). Im Testlauf
blendet `tests/run_e2e.py` den Ordner nur für die Gruppen mit Eintrag in `ZUSATZ` unter `/dashboard/` ein.
`deploy/bereitstellen.py` versieht auch die Dashboard-Seiten mit Versionsnummern (wie die Seiten unter `app/`) und
nimmt die Dateien des Dashboards unter `dashboard/<pfad>` in die Prüfliste der Dateiprüfung auf – was ausgeliefert
wird, wird auch verglichen. Im Testlauf blendet `run_e2e.py` den Ordner vor dem Bereitstellen ein, damit dieselben
Einträge entstehen. Einbindungen deshalb immer ohne `?v=` und relativ zur Seite bzw. ab `/` schreiben.

## 6.2 Eingabebereich (`app/admin/`)

Eine Seite für vier Bereiche: Angebot, Verwaltung, Import und Bestand. Welche Ansichten erscheinen, hängt vom Host
(`me.bereich`) und von den Rechten ab. `admin.js` ist eine einzige IIFE; alles Gemeinsame exportiert sie über
`window.WA`, die Teilskripte hängen sich daran.

### Startablauf

```mermaid
flowchart TD
  A["boot()"] --> B["api('status')"]
  B -->|"s.umgezogen"| U["zeigeUmgezogen(ziel)"]
  B -->|"setupRequired"| S["showAuth('setup')"]
  B -->|"nicht angemeldet"| L["showAuth('login')"]
  L --> AL["login → afterLogin()"]
  AL -->|"mustChange / needTwofa"| PW["showAuth('newpw' / 'twofa')"]
  AL --> FL["finishLogin()"]
  PW --> FL
  B -->|"angemeldet: csrf, me = s.user"| CHK{"me.mustChange?<br>me.needTwofa?"}
  CHK -->|"mustChange"| L
  CHK -->|"needTwofa"| PW
  CHK -->|"nein"| OE
  FL --> OE["openEditor()"]
  OE -->|"me.modulzugang === false"| KZ["zeigeKeinZugang()"]
  OE --> W["refreshWartung() – status, Wartungsbanner"]
  OE --> D["api('draft') → model, published, base"]
  D --> R["applyRole() – Tabs nach viewAllowed()"]
  R --> O["loadOffers(), renderAll(), loadAux()"]
  O --> V["startAnsicht() → setView()"]
  V --> SY["startSync() – alle 8 s draft_ping"]
```

- `boot()` (Ende von `admin.js`) fängt jeden Fehler ab und ersetzt die Seite durch „Eingabebereich nicht erreichbar“.
- `status` liefert u. a. `loggedIn`, `csrf`, `user`, `company`, `testumgebung` (setzt `body.is-test`),
  `setupRequired`/`setupLocked` und `umgezogen`.
- `applyRole()` blendet Tabs, Trennüberschriften (`#side-stamm`, `#side-admin`)
  und den Dashboard-Knopf `#btn-dashboard` (nur `me.zentral`, Adresse aus `me.dashboard`, nur `https:`) ein und aus und
  setzt die Klassen `ro`, `is-admin`, `bereich-verwaltung`, `bereich-bestand`, `bereich-import` am `<body>`.
- Startansicht: `?ansicht=<id>` oder `#<id>` (`startAnsicht()`), nur wenn `viewAllowed()` zustimmt; `hashchange`
  schaltet später ebenfalls um.

### Globaler Namensraum `window.WA`

`admin.js` setzt am Ende (gekürzt):

```js
window.WA = {
  importLeser: IMPORT_LESER,
  $, $$, api, esc, icon, toast, confirmBox, gesperrt, dateTime, timeOnly, plural, fold, fmtNum, fmtInt, csvCell, ROLE_LABEL, offerName, offerShort,
  loadOffers, pendingCount, setView, renderWartungBanner, wartungBis, OSTD, may,
  store, priceShort, wkLong, dmy, apiPdf,
  get me() { return me; }, get offers() { return offers; }, get stdPublic() { return stdPublic; },
  get ansicht() { return currentView; },
  /* … Getter/Setter für wartungSt, wartungEingabe … */
  views: {},
};
```

Zustand gibt es nur über Getter (`W.me`, `W.offers`) – nie eine Kopie halten, sonst ist sie nach einer neuen Anmeldung
veraltet. Teilskripte folgen alle demselben Muster:

```js
(function () {
  'use strict';
  const W = window.WA;
  const { $, api, esc, icon, toast, confirmBox } = W;
  /* … */
  W.views.beispiel = laden;        // Ansicht „beispiel“ (eigene Datei admin-beispiel.js)
})();
```

Weitere Anknüpfungspunkte: `W.preisverlauf` (`module/angebot/preisverlauf.js`: `verwerfen()` nach einer Veröffentlichung,
`imArtikel(it)` für das Artikel-Fenster), `W.lager` (`admin.js`: Bestandsdaten und ihre Schreibweisen), `W.bestand`
(`module/bestand/bestandsliste.js`: `karte(it)`, `imArtikel(it)`, `hochladen(datei)`; `druck` aus `module/bestand/druck.js`), `W.stammdaten`
(`module/verwaltung/artikelstammdaten.js`: `laden()`, `geladen()`, `artikel(nr)`, `vkName(nr)`, `anpassen()`,
`ausArtikel(it)`; `entwurf` aus `admin.js` mit dem Angebotsentwurf für den Abgleich), `W.importLeser.<art>` (Leser für die Importzentrale, z. B. `zeiterfassung` in
`verwaltung-hr.js`), `W.importExporte` (Exporte in der Gruppe „Export“ der Importzentrale, z. B. `winab-export.js`),
`W.importSichtbar` (`admin-import.js`), `W.hr` (`verwaltung-hr.js`, von
`admin-verwaltung.js` genutzt), `W.csvZeilen`/`W.csvText` (`admin-verwaltung.js`).

**Achtung Reihenfolge:** `admin-verwaltung.js` **ersetzt** `W.views` (`W.views = { users: …, orders: …, … }`), alle
späteren Skripte **ergänzen** einzelne Schlüssel. Ein neues Teilskript muss deshalb nach `admin-verwaltung.js`
eingebunden werden und darf `W.views` nur ergänzen. `setView` ruft Ansichten nur auf, wenn sie existieren
(`if (v === 'x' && window.WA.views.x) …`).

### Ansichten, Rechte und Bereiche

| Name | Ort | Zweck |
| --- | --- | --- |
| `VIEWS` | `admin.js`, vor `setView` | alle Ansichten in Tab-Reihenfolge; zu jedem Eintrag gehören `#vt-<id>` und `#view-<id>` |
| `ADMIN_VIEWS` | ebenda | nur Administratoren (`mail`, `users`, `rollen`, `sec`, `schutz`) |
| `VIEW_PERM` | `admin.js`, Abschnitt „Anmeldung“ | Ansicht → Recht, das sie sichtbar macht (`''` bzw. ohne Eintrag: Sonderregel oder alle) |
| `BEREICH_VIEWS` | ebenda | je `me.bereich` die erlaubten Ansichten; ohne Bereich (alter Zugang) alle |
| `BEREICH_KOPF` | ebenda | Überschrift statt „Eingabebereich“; schaltet `body.bereich-verwaltung` (keine Angebotsaktionen im Kopf) |

```js
const BEREICH_VIEWS = {
  'verwaltung.verwaltung': ['master', 'vkgruppen', 'kategorien', 'kunden', 'gruppen', 'vertreter', 'versandarten', 'lieferanten', 'abteilungen', 'importe', 'auswertung', 'mail', 'users', 'rollen', 'urlaub', 'log'],
  'angebot.eingabe': ['orders', 'edit', 'einzel', 'hist', 'einkauf', 'angebote'],
  'bestand.intern': ['stock'],
  'verwaltung.import': ['importe'],
};
```

`bereich()` macht aus `verwaltung.verwaltung` den Bereich `verwaltung.import`, wenn die Adresse `?nur=import` trägt
oder die Rolle nur `import.zugang` (ohne `verwaltung.zugang`) hat – die Adresse kann den Bereich nur einschränken.
`viewAllowed(v)` prüft in dieser Reihenfolge: Bereich → Administrator-Ansichten (`can('admin')`) → Sonderfälle
(`users` und `urlaub`: `hr.verwalten` **und** `hr.zugang` – HR-Aktionen verlangen seit 15.11.2026 beides, auf jedem Host;
`gruppen`/`vertreter`/`versandarten`: `stammdaten.sehen` oder `kunden.sehen`; `importe`: `W.importSichtbar()`) → `VIEW_PERM`.

- `can(role)` vergleicht die Rolle (`viewer` < `editor` < `admin`), `may(perm)` ein Einzelrecht (Administrator: alle).
- **Beides ist nur Anzeige.** Die verbindliche Prüfung macht der Server bei jeder Aktion (GR-103, `require_perm`,
  Modulzugang des Hosts und der Aktion). Eine neue Ansicht ohne serverseitige Rechteprüfung ihrer Aktionen ist ein
  Fehler, auch wenn der Tab ausgeblendet ist.
- Antwortet eine Aktion mit 403 `kein_modulzugang`, zeigt `api()` den Hinweis „Kein Zugang“ nur, wenn `seite` nicht
  `false` ist (ganze Oberfläche gesperrt). Bei `seite: false` ist nur diese Aktion eines fremden Moduls gesperrt – die
  Seite bleibt stehen, der Aufrufer behandelt den Fehler (04-anmeldung-rechte.md, 4.4).

### `api()` – die Hilfsfunktion für alle Aufrufe

`api(action, { body, query, confirmationRetry })` in `admin.js`: GET ohne `body`, sonst POST mit JSON; immer
`X-CSRF-Token`, `credentials: 'same-origin'`, `cache: 'no-store'`. Gibt bei Erfolg die JSON-Antwort zurück (`ok: true`),
sonst wirft sie einen `Error` mit `status`. Zentral behandelt werden:

| Antwort | Verhalten |
| --- | --- |
| 401 (außer bei Anmeldeaktionen) | `showAuth('expired')` – Anmeldemaske als Überlagerung, Entwurf bleibt erhalten |
| 403 `kein_modulzugang` | `zeigeKeinZugang(name)` – Seite wird verdeckt, nicht ersetzt |
| 410 `umgezogen` | `zeigeUmgezogen(ziel)` – Hinweis, nach 1,5 s Weiterleitung |
| 503 mit `wartung` und `bereich` | `showEingabeWartung()` – Wartungsseite für Nicht-Administratoren |
| 403 `reauth_required` mit `anmelden` (`/oidc/…`) | **schreibende Anfrage** (mit `body`): Dialog `#dlg-reauth-kc` „Kurz bestätigen“, Anmeldung bei Keycloak in einem **eigenen Fenster** (`bestaetigenPerFenster`), Rücksprung auf `admin/bestaetigt.html` meldet sich per BroadcastChannel/postMessage/`storage` (nur gleicher Ursprung) – ersatzweise genügt, dass sich das Fenster schließt –, danach dieselbe Anfrage noch einmal (höchstens drei Runden) – offene Dialoge und Eingaben bleiben erhalten. Blockiertes Fenster: „Hier anmelden“ wie bisher. **Sonst** (Seitenaufbau, Abfragen): ungespeicherten Entwurf sichern, erneute Anmeldung bei Keycloak im selben Fenster, zurück auf dieselbe Adresse |
| 403 `confirmation_required` | Dialog `#dlg-reauth` (Passwort), danach **ein** automatischer Wiederholungsversuch |
| sonst nicht `ok` | `Error(data.error)` bzw. „Serverfehler (…)“ |

Eigener Code fängt also nur fachliche Fehler (`catch (e) { toast(e.message) }`); Sitzung, Wartung und Bestätigungen
nicht selbst behandeln. Ausnahme: Datei-Downloads (z. B. PDF) laufen mit eigenem `fetch` und dem CSRF-Kopf.

### Hintergrundabgleich und gemeinsames Bearbeiten

`startSync()` ruft alle 8 s (und beim Zurückkehren in den Tab) `draft_ping` auf: Liste der anderen Bearbeiter
(„Auch hier: …“ in `#save-state`), Revision der Angebote (`offersRev`) und des Entwurfs. Hat jemand anderes
gespeichert, holt `pullRemote()` den Entwurf (`draft&bg=1`) und führt ihn mit `OfferCore.mergeModels(base, model, theirs)`
je Feld zusammen; Konflikte meldet ein Toast („Ihre Eingabe gilt“). Neu gezeichnet wird erst, wenn keine Eingabe
läuft und kein Dialog offen ist (`editingNow()`); betroffene Zeilen blinken (`.remote-hit`). Speichern geschieht
automatisch 700 ms nach einer Änderung (`changed()` → `saveNow()`). Für Tests: siehe
[AGENTS.md → Schnell arbeiten](../../AGENTS.md#schnell-arbeiten-ohne-qualität-zu-verlieren) – der Abgleich kann jederzeit
die Anmeldemaske zeigen.

### Angebote im Editor: eigene Artikelliste je Angebot

Alle Angebote teilen sich die Artikel eines Entwurfs; welche ein Angebot enthält, sagt `inOffer(it, angebot)` (dieselbe
Regel wie `offer_resolve` auf dem Server): Wochenangebot = alle ohne `variants.std` „hidden“, eigene Artikelliste
(`fallback: 'hidden'`) = nur mit eigenem Eintrag, „folgt dem Wochenangebot“ (`standard`) = alle außer dort ausgeblendet.
Geändert wird die Zugehörigkeit nur über `aufnehmen()`, `nurIn()` (neuer Artikel nur in diesem Angebot) und
`entfernen()` (löscht den Artikel, wenn er in keinem Angebot mehr steht) – so beeinflussen sich die Angebote nie.
„Artikel hinzufügen“ nutzt das gemeinsame Fenster `admin-artikelwahl.js` (`WA.artikelwahl.oeffnen(cfg)`, auch für
Einzelangebote) mit Daten aus `angebot_artikel` (Recht `angebot.bearbeiten`, Bestand nur mit `bestand.sehen`);
die Zielgruppe bestimmt `zielGruppe()` aus der VK-Gruppe. Einen Excel-Import im Editor gibt es seit 04.11.2026 nicht mehr;
Artikelpreise kommen über die Importzentrale (Importart `angebot_preise`, Server `module/angebot/import.php`); ihre
Vorschau zeigt die eigene Darstellung `app/module/angebot/preisimport.js` (bisher → neu je Angebot, „Bitte prüfen“ ab
10 %, Kundengruppen ohne Angebot einzeln anhaken – Option `gruppen`), Vertrag in `docs/plattform/schnittstellen/import.md`.

### Sonderangebote

Reiter „Sonderangebote“ (`#vt-sonder`, `#view-sonder`, direkt unter „Einzelangebote“; Skript und Stile
`app/module/angebot/sonderangebote.js`/`.css`, meldet sich als `WA.views.sonder`). Karten nach Stand (läuft, geplant,
abgelaufen/beendet zugeklappt), Fenster `#dlg-sonder` mit Name, Kippschalter Zeitraum ↔ Kalenderwoche (`role="switch"`,
beim Umschalten wird die KW des Beginns bzw. Montag–Sonntag der KW übernommen) und Kundengruppen. Den Stand zeigt der
Browser nur an; ob ein Kunde etwas sieht, entscheidet der Server. Die Artikel bearbeitet der gewohnte Editor: `admin.js`
führt Sonderangebote in `offers` (Angebotsleiste: eigener Abschnitt ohne abgelaufene, Kopf mit Gültigkeit und Knopf
„Gültigkeit und Gruppen“), lässt sie aber aus Stammdaten → Angebote und aus `WA.offers` (Freischaltung beim Kunden) weg.
Schnittstelle `WA.angebot.sonder` (`uebernehmen`, `oeffnen`, `bearbeiten`, `stand`, `text`). „Aus anderem Angebot“
(`openCopy`) zeigt die Artikel des Quellangebots zum Anhaken (für Sonderangebote zunächst keiner, sonst alle); gerundet
wird nur mit Auf-/Abschlag, bei 0 % kommen die Preise unverändert (auch mit 4 Nachkommastellen).

### Unterangebote

Stammdaten → Angebote, Spalte „Artikelliste“ (`ofArtZelle`, Auswahl `data-of="fallback"`): neben „Eigene Artikelliste“ und
„Folgt dem Wochenangebot“ je möglichem Basisangebot (Wochenangebot und gespeicherte Kundenangebote ohne eigene Basis, die
eingestellte immer) „Unterangebot von …“ (Wert `basis:<ID>`), darunter das Feld „Aufschlag“ in €/kg; gesendet als
`unterangebot: {basis, aufschlag} | null`. Für ein Angebot mit eigenen Artikeln ist die Wahl gesperrt (der Server lehnt es
auch ab). Fehlt der Aufschlag oder ist er ungültig, lehnt der Server ab und das Fenster zeigt seine Meldung; „Verwerfen“
stellt auch Basis und Aufschlag wieder her. Ist eine eingestellte Regel noch nicht veröffentlicht, weist die Meldung nach
dem Speichern darauf hin, dass Unterangebote erst nach dem Veröffentlichen gelten. Ist das Wochenangebot öffentlich und Basis eines Unterangebots, steht
ein Hinweis da: Kunden sehen dann ohne Anmeldung auch die Wochenpreise. Kein „Kopieren“, Artikelzahl der Basis. Im Editor
(`admin.js`) sind Unterangebote nicht wählbar (`waehlbar`, gespeicherte Wahl fällt aufs Wochenangebot): die Angebotsleiste
zeigt sie im Abschnitt „Unterangebote“ mit Aufschlag und Basis, ein Klick öffnet die Vorschau, deren Preise der Server
rechnet. Auch „Aus anderem Angebot“ und „Bezeichnung je Angebot“ lassen sie weg – sie haben keine eigenen Einträge.

### Export für WinAB

Zwei Einträge „Export für WinAB“ im Bereich Import (Verwaltung → Import, Gruppe „Export“; bis 19.11.2026 ein Knopf in der
Werkzeugleiste des Angebots): „Entwurf (KW n/JJJJ)“ und „Veröffentlicht (KW n/JJJJ)“. `app/module/angebot/winab-export.js`
meldet sie in `W.importExporte.winab_entwurf` und `W.importExporte.winab` an (Woche aus `W.angebot.winab.wochen()`, `admin.js`), die
Importzentrale (`admin-import.js`) zeigt die Zeilen nur mit dem Recht `angebot.winab_export` und dem Modulzugang
`angebot.zugang` – auch wenn der Nutzer sonst nichts importieren darf (`W.importSichtbar`) – und ruft beim Klick `start()` auf.
Vor dem Export des Entwurfs speichert `W.angebot.winab.gespeichert()` (`admin.js`) sicher: wartet auf ein laufendes Speichern,
wirft bei Scheitern (dann keine Datei) und liefert die Revision; der Server antwortet mit 409, wenn der Entwurf inzwischen
eine andere Revision hat (geändert, verworfen, veröffentlicht).

Die Datei erzeugt der Server (Aktion `angebot_winab_export`, POST mit CSRF, `module/angebot/winab-export.php`): ohne Angabe
aus dem **veröffentlichten** Wochenangebot, mit `{entwurf: true, revision?}` aus dem **gespeicherten Entwurf** (ohne offenen Entwurf
ebenfalls aus dem veröffentlichten). Beides läuft über `offer_resolve()` – also mit Sonderpreisen und ohne ausgeblendete oder
ausverkaufte Artikel. Antwort: `{datei, csv, anzahl, doppelt, ohnePreis, ohneNummer, woche, entwurf, veroeffentlicht}` – `entwurf` und `woche` sagen, was
wirklich in der Datei steht; der Browser speichert `csv` unter `datei`, immer `ImportPreise.csv` (Auftrag des Inhabers
19.11.2026, ohne Woche). Je Artikelnummer (`code_key`) eine Zeile mit dem höchsten Preis aus Preis und Zusatzpreisen; Format
`Artikelnummer;Preis` mit Kopfzeile, Dezimalkomma, CRLF, ohne BOM. Jeder Export steht im Protokoll (Bereich „Angebote“).

### Werbung schalten

Knopf „Werbung“ in der Werkzeugleiste (Zahl = beworbene Artikel des gewählten Angebots): `openWerbung()` (`admin.js`)
übergibt die Artikel des Angebots an das Fenster `admin-werbung.js` (`WA.werbung.oeffnen(cfg)`: bis zu zwei Werbungen –
„Weitere Werbung“ legt die zweite an, Reiter `.wb-tab` wechseln, „Werbung 2 entfernen“ nimmt eine heraus, eine zweite ohne
Artikel lässt sich nicht übernehmen –, je Werbung Überschrift, Werbetext, bis zu 12 Artikel mit Reihenfolge und Hinweis;
Leser nur ansehen). „Artikel auswählen …“ öffnet über den Rückruf
`auswaehlen` die gemeinsame Artikelauswahl (`werbungAuswahl()`: `WA.artikelwahl.oeffnen` mit Filter „nur in diesem
Angebot“, alle Gruppen, Bestand ohne Filter, beworbene vorausgewählt, höchstens 12; Artikel außerhalb des Angebots
nimmt `artikelAufnehmen()` – dieselbe Funktion wie „Artikel hinzufügen“ – mit Preis auf; Positionen ohne Artikelnummer
erscheinen mit eigenem Schlüssel ohne Nummer). Die Artikelauswahl kennt dafür `preis.fest(a)` (Preis als Text statt
Eingabefeld) und `a.nr` (angezeigte Nummer); `spannen()` passt die colspan der Gruppen-/Detailzeilen an die sichtbaren
Spalten an (Handy). Gespeichert wird in `model.meta.werbung[<Angebot>]` (zweite Werbung in `weitere`; Hilfen `werbBloecke()`/`werbEintrag()`)
(Entwurf, sichtbar nach dem Veröffentlichen im Modul Versand; Rücknahme je Angebot in der Liste der Änderungen, siehe „Unveröffentlichte Änderungen“). `werbungBereinigen()` nimmt
bei jeder Änderung Artikel heraus, die nicht mehr im Angebot stehen; `mergeModels` gleicht die Werbung je Angebot ab. Beworbene Zeilen
tragen `tr.e-werb` und das Kennzeichen „Werbung“. Auf der Angebotsseite (`frontend.js`, `werbungHTML()`) steht oben ein
eigener Abschnitt im Aufbau der Liste (`.werb-sec`: Band `.werb-st` in der Akzentfarbe mit Überschrift und Text, darunter
die Artikel mit `plBlockHTML(…, 'werb')` als normale Zeilen in den Spalten der Liste; Bestell- und Kachelansicht: in eigener
Karte; nur ohne Suche/Filter in „Alle Artikel“). Eine zweite Werbung steht in `.werb-duo` rechts neben der ersten (je die
Hälfte der Spalten der Liste; bei nur einer Spalte `.werb-stapel` untereinander). Beworbene Zeilen/Kacheln der Liste und
Empfehlungen ohne Preisänderung (`it.empfehlung`) tragen `.werb-an` (dezent hinterlegt) und den Hinweis (sonst
„Empfehlung“) als Kennzeichen.

### Aufbau des Angebots (Knopf „Editor“)

Hellblauer Knopf „Editor“ (`#btn-aufbau`) rechts neben „Werbung“ (Wunsch des Inhabers 11.11.2026, Artikel 12.11.2026):
sichtbar nur mit `angebot.bearbeiten` (`aufbauKnopf()` aus `renderWerbungBtn()`, `admin.js`); Farben `--abf*` in
`app/module/angebot/aufbau.css` aus dem Blauton von `--c-frozen` (Kennzeichen „eigene“), hell und dunkel. Das Fenster
`#dlg-aufbau` baut `app/module/angebot/aufbau.js` aus `WA.angebot.aufbau.daten()`: Gruppen des gewählten Angebots
(`sichtbareGruppen()`) mit ihren Artikeln dieses Angebots (`inOffer`, Bezeichnung `nameIn`); aufeinanderfolgende Gruppen mit
gleichem `section` bilden einen Block (wie die Überschriften im Editor), Gruppen ohne Bereich den Block „ohne Bereich“.
Ein Klick auf die Gruppe (`[data-ab="g-auf"]`, `aria-expanded`) klappt ihre Artikel auf, „Alle Artikel zeigen“ alle.
Pfeile verschieben Blöcke, Gruppen im Block und Artikel in der Gruppe; Ziehen am Griff (Pointer Events über `window`, Maus
und Touch, `touch-action: none`, Rollen am Rand) auch Gruppen in einen anderen Block – sie bekommen dessen Bereich („Bereich
neu“) – und Artikel in eine andere Gruppe: auf eine aufgeklappte an die Stelle, auf eine zugeklappte (`.abf-ziel`) ans Ende.
Für Handy und Tastatur verschiebt die Auswahl „In Gruppe …“ (`[data-zu]`) einen Artikel ans Ende der gewählten Gruppe
(„verschoben“, Meldung unten links). Leere Blöcke fallen weg, gleiche Nachbarn werden zusammengefasst. Mit Änderungen setzt
das Fenster `data-geaendert` (erstes Escape warnt, `theme.js`).

Woher Gruppe und Reihenfolge eines Artikels kommen: aus dem Entwurf selbst – `it.groupId` und die Stelle in `model.items`
(je Gruppe zählt nur die Reihenfolge, `OfferCore.enrichOffer`), in Angeboten mit eigener Artikelliste `it.stellen`, nicht
aus den Stammdaten.

Jedes Angebot für sich (Inhaber 19.11.2026, Schritt 1): Bezeichnung, Gruppe und Gruppen (Name, Bereich, VK-Gruppe,
Reihenfolge) ändern sich nur im gewählten Angebot. „Familie“ (`familie(oid)`): das Wochenangebot mit den Angeboten, die ihm
folgen, oder ein Angebot mit eigener Artikelliste. Im gewählten Angebot setzen die Wege des Editors Bezeichnung und Gruppe
eines Artikels über `setzeJeAngebot(it, oid, 'name'|'gruppe', wert)` (Artikelfenster, Basisfeld der Zeile, `artikelOrdnen`
für das Fenster „Editor“, `inEigeneGruppen` beim Hinzufügen): im Kundenangebot mit Artikel auch anderswo (`eigenerWert`) der
eigene Wert, sonst der Basiswert – vorher halten Angebote mit eigener Artikelliste ihren bisherigen Wert fest. Ausdrückliche
Felder eines Angebots (Zeile `oname`, Artikelfenster mit `data-on`, feste Gruppe beim Hinzufügen) setzen direkt über
`setzeName`/`setzeGruppe`. Vor einer Änderung an einer Gruppe trennt `gruppenTrennen(nur, oid)`: ein Kundenangebot bekommt
eine eigene Kopie direkt hinter dem Original (andere Angebote bleiben unberührt), ändert das Wochenangebot, bekommt jede andere
Familie ihre Kopie – im selben Rückgängig-Schritt. Rückgabe: `Map(alte → neue Gruppe)` des Angebots, um Kennungen aus der
Oberfläche (Gruppenkarte `data-gid`, Fenster „Editor“) umzurechnen.
Das Fenster „Editor“ tauscht nur die Plätze der eigenen Gruppen in `model.groups` (andere bleiben stehen); „Aufbau
zurücknehmen“ nutzt weiter `gruppenOrdnen` und ist global. Beim Verschieben eines Artikels wird nicht getrennt – nur seine
Gruppe im Angebot ändert sich. Das Artikelfenster eines Kundenangebots zeigt oben Gruppe und Bezeichnung dieses Angebots
(Auswahl `gruppenDes(oid)`), darunter die weiteren Kundenangebote, keine Felder des Wochenpreises, aber die Zusatzpreise dieses
Angebots (`zusatzpreise(it, oid)` = `variants[oid].alt`, Wochenangebot `it.altPrices`, schreiben über `zusatzpreiseSetzen`;
ein neuer Preis in der Zeile behält sie, `aufnehmen`). Weitere Wege nur im gewählten Angebot (Schritt 2): „Duplizieren“ legt die
Kopie im Kundenangebot nur dort an (`nurIn`, mit dessen Bezeichnung, Gruppe und Preis), im Wochenangebot nicht in Angeboten mit
eigener Artikelliste; „Bearbeitung zurücknehmen“ wirkt auf das Angebot, in dem die Änderung liegt, nicht auf das gewählte: die
Zeile „Bearbeitet“ hat je betroffenem Angebot einen Knopf (`bearbeitetIn(o, it)`, Kennung `<Artikel>|<Angebot>`) –
Wochenangebot = Stammfelder und Basiswerte (`revertChange('changed', 'id|std')`, festgehaltene Werte gleich dem Basiswert fallen
weg), Kundenangebot = Bezeichnung und Gruppe, die es veröffentlicht zeigte; Angebotspreis und Empfehlung haben eigene Zeilen
(die Zeile „Empfehlung“ nimmt wie bisher die ganze Empfehlung des Artikels zurück, so wie sie dort steht);
„Empfehlung entfernen“ setzt `sale.offers[oid] = {status: none}` (ohne Empfehlung in allen Angeboten fällt `sale` weg), ein
geänderter Empfehlungspreis oben ändert ein anderes Angebot auf „wie oben“ nicht, wenn dessen Zeile unberührt blieb (es
bekommt seinen bisherigen Wert als eigenen); „Stammdaten anwenden“ überschreibt keine eigene Bezeichnung eines Angebots
(reine Funktion `namenNachStamm(it, e, name, ausdruecklich)`: nur Basiswert und Angebote ohne eigene; im Stammdaten-Fenster
ausdrücklich geänderte gelten).

Ausnahme, Angebotsgruppe je Angebot (Inhaber 17.11.2026, Muster wie die Bezeichnung je Angebot): `it.gruppen[<Kundenangebot>]`
stellt einen Artikel nur in diesem Angebot unter eine andere Gruppe – gewählt im Artikelfenster unter „Bezeichnung und Gruppe
je Angebot“ (`[name=ogroup]`, erste Auswahl „wie Basiswert“; im Kundenangebot selbst oben „Angebotsgruppe in …“). `gruppeIn(it, oid)` liefert die Gruppe im Angebot (eigene, sonst
`groupId`); danach richten sich im Editor eines Kundenangebots die sichtbaren Gruppen, die Zeilen je Gruppe, „Gruppe aus diesem
Angebot entfernen“, „Nach oben/unten“, die Liste „Aus anderem Angebot übernehmen“, die Werbung und dieses Fenster (Kennzeichen
„nur hier“). Regel im Code: im Kontext eines Angebots immer `gruppeIn(it, oid)`; `it.groupId` nur für den Basiswert
(Wochenangebot, Stammdaten-Vorschläge, Zurücknehmen, Export, Kategorien).

Reihenfolge der Artikel je Angebot (Inhaber 19.11.2026, Schritt 2): Ein Angebot mit eigener Artikelliste ordnet seine Artikel
nach `it.stellen[oid]` (Datenformat in [05-daten.md](05-daten.md)); das Wochenangebot und Angebote, die ihm folgen, ordnet die
Stelle in `model.items`. Eine Regel: `OfferCore.angebotsFolge(items, groups, oid, gruppe)` (offer-core.js, Gruppe, dann Stelle
des Angebots, sonst gemeinsame Stelle), auf dem Server `angebot_reihe`. Lesen immer über `inReihenfolge(items, oid)` bzw.
`folge(oid)` – Zeilen je Gruppe, Artikelfenster, Fenster „Editor“, Werbung, „Aus anderem Angebot übernehmen“, `aufbauGeaendert`.
Invariante: Jeder Artikel eines Angebots mit eigener Artikelliste hat eine Stelle – `stellenErgaenzen()` gibt fehlenden eine
hinter den bisherigen (in der bisherigen Reihenfolge, ändert also nichts Sichtbares) und entfernt ungültige; es läuft beim Laden
der Angebote (`loadOffers`, auch für einen Entwurf ohne Stellen), nach „Entwurf verwerfen“ und am Anfang von `changed()` vor
`nachKategorienOrdnen` – beim Laden und beim Abgleich (`pullOnce`) ebenso auf dem Stand des Servers (`base`, `theirs`), damit
der Abgleich keinen Entwurf nur wegen ergänzter Stellen speichert. Damit ändert kein Umordnen von `model.items` (Wochenangebot, Angebotskategorien, Abgleich) ein
Kundenangebot. Schreiben: im Angebot mit eigener Artikelliste nur `it.stellen` – „Nach oben/unten“ und Fenster „Editor“
(`stellenSetzen(oid, liste)`, `artikelOrdnen(ziel, oid)`), andere Gruppe im Artikelfenster und Duplizieren (`einreihen`: ans Ende
der Gruppe bzw. hinter das Original); im Wochenangebot direkt `model.items`. Ein Angebot, das dem Wochenangebot folgt, ordnet
weiter mit ihm. `aufbauGeaendert()` und `angebot_aufbau_geaendert()` (Server, gleiche Regel) vergleichen die aufgelöste
Reihenfolge je Angebot – Wochenangebot, jedes Angebot mit eigenen Gruppen und jedes mit Stellen; in einem Angebot mit eigener
Artikelliste nur Artikel, die in beiden Ständen dort stehen. Das erstmalige Ergänzen der Stellen zählt deshalb nie als Änderung.
Umordnen innerhalb einer eigenen Gruppe zählt als Aufbau-Änderung, auch wenn das Wochenangebot gleich bleibt; Artikel, deren
eigene Gruppe selbst geändert ist, zählen dort als „Bearbeitet“ (im Versand beim betroffenen Angebot) und nicht doppelt als
Aufbau. „Aufbau zurücknehmen“ (`revertChange('aufbau')`) stellt dazu die veröffentlichte Reihenfolge auch über Gruppen hinweg
wieder her, dazu die veröffentlichten Stellen (gilt für alle Angebote).
Mit Angebotskategorien sortiert `OfferCore.nachKategorien` nach der Basisgruppe; ein Artikel mit `gruppen`, der zwischen
Artikeln anderer Basisgruppen steht, bleibt dabei hinter seinem Vorgänger (sonst spränge er nach jedem `changed()` zurück) –
am Anfang seiner Basisgruppe wandert er wie bisher mit dieser. `OfferCore.mergeModels` gleicht `gruppen`,
`namen` und `stellen` je Angebot ab (wie `variants`) und behält eine gleichzeitig gelöschte Gruppe, die ein Artikel nur über `gruppen`
benutzt. `gruppenBereinigen()` (in `changed()`) entfernt Einträge, die dem Basiswert gleichen oder deren Gruppe fehlt;
eine Gruppe wird nicht gelöscht, solange ein Angebot sie benutzt (`gruppenVon`). Aufgelöst wird nur auf dem Server (`offer_resolve`).
In den Artikelstammdaten gibt es das Feld nicht – sie kennen die Gruppen des Entwurfs nicht.

„Übernehmen“ ruft `WA.angebot.aufbau.uebernehmen(neu, stand)` (`aufbauUebernehmen()`, `neu` = `[{id, bereich, artikel}]`):
eigene Speicherungen abwarten, `draft_ping`, bei neuer Revision `pullRemote()`; weichen danach Reihenfolge/Bereiche der
Gruppen oder die Artikel je Gruppe vom Stand beim Öffnen ab (`stand`), wird nichts übernommen (`{konflikt, grund, wer,
daten}` – das Fenster zeigt den neuen Stand). Sonst ordnet `gruppenOrdnen(anker, reihe)` `model.groups` neu – Gruppen, die
im gewählten Angebot nicht vorkommen, bleiben hinter ihrer Vorgängergruppe –, `artikelOrdnen(ziel, oid)` setzt `groupId` der
Artikel des Angebots – bei Artikeln mit eigener Gruppe in diesem Angebot nur `gruppen[oid]` – und ihre Reihenfolge (Artikel anderer Angebote bleiben in ihrer Basisgruppe hinter dem letzten Artikel davor, dessen
Basisgruppe das ist und bleibt – ein Artikel, der nur in diesem Angebot dort steht, zieht sie nicht mit, sonst änderte sich
das Wochenangebot; nur die Plätze der betroffenen Gruppen in `model.items` ändern sich), dazu `section`, Rückgängig, `saveNote = {type: 'aufbau'}`
(Protokoll „Aufbau des Angebots geändert …“ mit Zahl der Gruppen mit neuem Bereich und der Artikel mit neuer Gruppe in
`save_draft`) und sofortiges Speichern (`saveNow()`). Kein eigener Speicherweg, kein neues Datenfeld. Wirkung überall, wo
`model.groups`/`model.items` die Reihenfolge bestimmen (`OfferCore.enrichOffer`: Angebotsseite, Liste, Tabelle, Druck/PDF,
Vorschau; `offer_resolve`; App). `aufbauSperre()`: Kundenangebot „folgt dem Wochenangebot“ nur ansehen; mit aktiven
Angebotskategorien sind Bereiche und Gruppen fest (die Stammdaten ordnen), Artikel bleiben änderbar.
`aufbauGeaendert()` vergleicht Reihenfolge und Bereiche der gemeinsamen Gruppen und Gruppe/Reihenfolge der gemeinsamen
Artikel mit der veröffentlichten Fassung: zählt in der Statuszeile als eine Änderung, Abschnitt „Aufbau“ in der Liste der
Änderungen mit Rücknahme (`revertChange('aufbau')`). Tests: Gruppe `aufbau`.

### Design je Angebot

Wunsch des Inhabers 16.11.2026: je Angebot ein eigener Aufbau für Druck/PDF und Kundenseite – Spaltenzahl (1–4), Hoch- oder
Querformat, Reihenfolge und Anordnung der Bereiche und Gruppen in Abschnitten, freie Text-Abschnitte. Knopf „Design“
(`#btn-design`, Werkzeugleiste von „Angebot bearbeiten“, sichtbar wie „Editor“ nur mit `angebot.bearbeiten`) und im
Einzelangebot (`#ez-design`, gespeicherte Einzelangebote, `einzelangebote.bearbeiten`). Das Fenster `#dlg-design` baut
`app/module/angebot/design.js` (Stile `design.css`): Reiter „Dieses Angebot“ (Standard oder Vorlage, „Anpassen“, „Auf Vorlage
zurücksetzen“, „Speichern“ → `angebot_design_setzen`) und „Vorlagen“ (Liste mit Nutzung; neu, bearbeiten/umbenennen,
kopieren, löschen → `angebot_design_speichern`/`angebot_design_loeschen`, nur mit `angebote.verwalten`). Vorlage und Anpassung
führt nur der Server zusammen: das Fenster übernimmt `wirksam` aus `angebot_designs` bzw. `angebot_design_setzen`. Bearbeitet werden Format,
Spalten (im Hochformat 1–3; beim Wechsel ins Hochformat werden 4 Spalten zu 3) und Abschnitte (↑/↓, entfernen; Gruppen-Abschnitt
mit Überschrift, Spalten und Bereichen/Gruppen des Angebots aus `WA.angebot.design.namen()` – leer = alle übrigen Gruppen;
Text-Abschnitt mit Überschrift und Text; ein Abschnitt einer neueren Fassung steht nur da und bleibt beim Speichern erhalten). Rechts die Vorschau:
die Angebotsseite im Rahmen (`WA.angebot.design.adresse(oid)` + `&designvorschau=druck|web`); das Fenster schickt das
ungespeicherte Design per `postMessage {wa: 'design', design, ansicht}`, die Seite zeigt Druckseiten (`html.druckansicht`,
verkleinert) oder die Kundenansicht und meldet Spalten, Format und Seitenzahl. Die Vorschau zeigt den Entwurf (`offer&draft=1`,
darüber das ungespeicherte Design). Gespeichert ist nicht veröffentlicht (Inhaber 16.11.2026): Kunden sehen das Design erst
nach „Veröffentlichen“ im Modul Versand – das Fenster zeigt dann `#ds-offen` („noch nicht veröffentlicht“, aus `offen` der
Server-Antwort), die Liste „Veröffentlichen“ eine Zeile der Art `design` je Angebot; Einzelangebote wirken mit der Freigabe bzw.
beim Speichern des freigegebenen Einzelangebots. Ist nur ein Design offen (kein Entwurf), veröffentlicht der Versand den
bisherigen Stand mit dem neuen Design. Auf der Angebotsseite ordnet `plAbschnitte()` die Gruppen den Abschnitten zu – dieselbe Regel für
Bildschirm (`renderListe`, je Abschnitt höchstens so viele Spalten wie die Breite erlaubt, 390 px einspaltig) und Druck
(`buildPrintListe`). Tests: Gruppe `angebot_design`.

### Angebot kopieren

Entscheidung des Inhabers 13.11.2026: ein Kundenangebot (oder das Wochenangebot) als neues Kundenangebot kopieren und dann
verändern. Knopf „Kopieren“ im Kopf des gewählten Angebots (`renderOfferHead`, `[data-ob="kopieren"]`) und je Zeile unter
Stammdaten → Angebote (`kopierKnopf()`, `[data-ofa="kopieren"]`, nur gespeicherte Angebote; mit ungespeicherten Änderungen
dort erst speichern). Sichtbar nur mit `angebote.verwalten` und ohne Nur-Ansicht (`darfKopieren()`); der Server verlangt
zusätzlich `angebot.bearbeiten` und den Modulzugang Angebot. Das Fenster `#dlg-angebot-kopieren` baut
`app/module/angebot/kopieren.js` aus `WA.angebot.kopie.daten(oid)` (Name, Artikelzahl, eigene Bezeichnungen, Werbung,
vergebene Namen): Name vorbelegt mit „Kopie von …“ (vergeben → „(2)“, „(3)“ …), Zeile „Wird mitkopiert / Nicht mitkopiert“
und der Hinweis, dass Kunden die Kopie erst mit zugeordneten Kundengruppen und nach dem Veröffentlichen sehen.

„Kopieren“ ruft `WA.angebot.kopie.ausfuehren(oid, name)` (`kopieAusfuehren()` in `admin.js`): eigene Eingaben speichern,
`offer_kopieren` mit `rev` (Angebotsliste) und `revision` (Entwurf); bei 409 Angebote und Entwurf neu holen (`loadOffers`,
`pullRemote`) und einmal wiederholen. Danach übernimmt der Editor die Angebotsliste aus der Antwort, holt den Entwurf
(`pullRemote`), wechselt nach „Angebot bearbeiten“ und wählt das neue Angebot (`setOffer`). Die Arbeit macht der Server
(`app/api/module/angebot/kopieren.php`): unter der neuen ID dieselben `variants`, `namen`, `gruppen` (hier: eigene
Angebotsgruppen der Artikel, `items[].gruppen`), `sale.offers` und dieselbe Werbung wie die Quelle, gleiche Regel `fallback`,
dasselbe Design, keine Kundengruppen (`angebote[].gruppen` der Angebotsdefinition – gleicher Feldname, andere Sache) – die Kopie wird damit genau wie die
Quelle aufgelöst (`offer_resolve`). Quelle Wochenangebot: eigene Artikelliste, der Wochenpreis wird eigener Preis (ohne Preis
„auf Anfrage“). Kein neues Datenfeld. Tests: Gruppe `angebote` (`kopieren_pruefen`).

### Frühere Wochen

Wunsch des Inhabers 13.11.2026: frühere Wochenangebote ansehen und die KW wechseln wie in der REWE-Liste – nur Mitarbeiter
mit Modulzugang Angebot, nur lesend. Einstieg: Menü ⋯ → „Frühere Wochen“ (`[data-act="wochen"]`, sichtbar nur mit
`angebot.zugang`; ein- und ausgeblendet beim Öffnen des Menüs wie „Fußzeile im Druck“) oder die Adresse
`…/admin/#woche/JJJJ-WW` (öffnet das Fenster, sobald der Eingabebereich angemeldet zu sehen ist). Das Fenster
`#dlg-wochen` (`app/module/angebot/fruehere-wochen.js` + `.css`, Klassen `pv`/`pv-*` des Fensters „Vorschau“ für Größe und
Ladeanzeige) zeigt oben ‹ Titel › (`<Angebot> · KW 43/2026`, darunter Zeitraum, Quelle und Stand, Artikelzahl), „Diese
Woche“ und die Auswahl des Angebots (gemerkt in `localStorage`, ohne Speicher Wochenangebot). Jede Woche fragt
`angebot_woche` (Kopf, Hinweise, vorige/nächste gespeicherte Woche) und lädt dann die Angebotsseite im Rahmen mit
`?vorschau=1&eingebettet=1&woche=JJJJ-WW[&angebot=…]` – `frontend.js` holt in diesem Fall `angebot_woche` statt
`offer&draft=1`, sonst bleibt die Seite unverändert. Quelle je KW: Wochenablage `angebot-woche/<JJJJ-WW>` (mit den
damaligen Angebotsdefinitionen), aktuelles Angebot oder `versionen/*` – der späteste Stand (`angebot_woche_modell`) –,
sonst der Preisverlauf, und den nur mit dessen eigenem Recht (`preisverlauf_lesbar`: `preisverlauf.sehen` oder
`angebot.bearbeiten`, dieselbe Schranke wie `history_prev`). Ohne dieses Recht gilt eine nur im Preisverlauf vorhandene
Woche als Woche ohne Daten und steht auch nicht in der Wochenliste (`vorige`/`naechste`/`erste`). Aus dem Preisverlauf
kommen keine Kundenpreise: Kundenangebote zeigen dann den Wochenpreis, Angebote mit eigener Artikelliste bleiben leer.
Ohne gespeicherten Stand: Fläche „Für KW … ist kein Angebot gespeichert“ mit Sprung zur letzten gespeicherten Woche; gab es
das gewählte Kundenangebot in der Woche nicht (`fehlt`): „… gab es in KW … noch nicht“. Hinweisleiste: nur Preisstand
(Preisverlauf, ohne Werbung, Bereiche, eigene Bezeichnungen, Empfehlungen) bzw. bei Kundenangeboten ohne gespeicherte
Definition (`einstellung: heute`) „Artikel nach der heutigen Einstellung“. Die Adresse
folgt der KW (`history.replaceState`), Schließen entfernt `#woche/…`. Server: `app/api/module/angebot/wochen.php`.
Tests: Gruppe `hist` (`fruehere_wochen_pruefen`).

### Empfehlung (früher „Sonderpreis“)

Etikett in der Preiszelle (`saleBtnHTML`/`saleTagHTML`) und Leiste „Kurzes MHD“ öffnen `openSale()` (`#dlg-sale`):
Empfehlungspreis optional (leer = `mark: true`, nur hervorheben), je Angebot „wie oben“, „eigener Preis“, „ohne
Preisänderung“ (`{status: 'mark'}`) oder „keine Empfehlung“ (`{status: 'none'}`). Neu gesetzt steht nur das gewählte
Angebot auf „wie oben“, alle anderen auf „keine Empfehlung“; `empfehlungNichtUebernehmen()` setzt ein Angebot, in das der
Artikel später kommt („Artikel hinzufügen“, „Aus anderem Angebot“), ebenfalls auf „keine“ – auf dem Server ebenso der
Artikelpreise-Import (`angebot_preise_uebernehmen`) für Artikel, die bisher nicht im Kundenangebot standen. Auswertung je Angebot:
`C.empfehlungFor(it, oid)` (`offer-core.js`; `null` oder `{preis}`), Server `empfehlung_fuer()`.

### Angebotsauswahl in der Seitenleiste

`offerBarPlatzieren()` hängt `#offer-bar` ab 901 px (`matchMedia`) in die `.side-nav` unter die Bereiche, schmaler zurück
in `.ed-layout` (Auswahl über dem Angebot); `body.ob-links` steuert das Layout, `body.in-other` blendet die Liste in
anderen Bereichen aus. Inhalt und Ereignisse bleiben dieselben (`renderOfferBar`).

### Unveröffentlichte Änderungen, Verweis zum Versand

Veröffentlicht und gesendet wird seit 13.11.2026 im Modul Versand (`app/module/versand/`, Abschnitt 6.4) – im Eingabebereich
gibt es die Knöpfe `#btn-publish` und `#btn-send`, den Hinweis `#send-hint` und die Fenster `#dlg-rund`/`#dlg-rest` nicht mehr;
an der Stelle der Knöpfe steht `#btn-drucken` (`app/module/angebot/druck.js`). Geblieben ist die Statuszeile `#save-state`:
`offenHTML()` zeigt „n Änderungen nicht veröffentlicht“ (`#offen-zahl`, Zählung `pendingCount()`, Aufstellung aus
`renderChanges()` als `title`) und – nur mit `versand.zugang` – den Verweis `a.zum-versand` (`zumVersand()`; unter
`*.dashboard-stafl.de` die Adresse des Versand-Hosts, sonst `../module/versand/`). Derselbe Verweis steht im Fuß der Vorschau
(`#pv-versand`), „Sonderposten senden“ im Kopf eines Angebots und „Wochenangebot versenden“ unter Verwaltung → Kunden sind
ebenfalls nur noch Verweise. Solange ein Preis nicht lesbar ist (`invalid`), hält der Verweis mit einem Toast an: Im
gespeicherten Entwurf steht dann noch der bisherige Preis, und der Versand veröffentlicht den gespeicherten Entwurf.
Ein offener Eingabebereich übernimmt eine Veröffentlichung über den Abgleich (`pullOnce`: `published` neu, Preisverlauf
`hist` verworfen, sobald sich `publishedAt` ändert).

Die frühere Liste der Änderungen mit „Rückgängig“ je Zeile (`openPublish()`, `revertChange()`, Fenster `#dlg-publish` –
ohne „Jetzt veröffentlichen“) ist weiter vorhanden, aber über `AENDERUNGSLISTE_IM_ANGEBOT = false` ausgeschaltet
(Entscheidung des Inhabers 13.11.2026 offen). Eingeschaltet wird die Zahl zum Knopf `#offen-liste`. Die Testgruppen `revert`,
`angebote`, `aufbau` und `sys` schalten den Schalter in ihrer App-Kopie ein (`LISTE_IM_ANGEBOT` in `tests/run_e2e.py`) und
halten die Liste damit lauffähig; den ausgelieferten Stand prüft die Gruppe `versand`.

### Vorschau

`openVorschau(angebot)` (`admin.js`) zeigt in `#dlg-vorschau` die Angebotsseite als iframe derselben Adresse
(`index.html?vorschau=1&eingebettet=1[&angebot=…]`, erlaubt durch `frame-ancestors 'self'`). `frontend.js` blendet im
eingebetteten Modus (`EINGEBETTET`) den eigenen Vorschau-Hinweis aus. Vor dem Laden wird ein ungespeicherter Entwurf
gespeichert (die Seite liest `offer&draft=1`); beim Schließen wird die Seite im iframe entladen.

### Leistung des Angebotseditors

Der Editor hat bei ~280 Artikeln rund 12 000 Elemente. Deshalb zeichnet `renderGroups()` (ganzer Editor per
`innerHTML`) nur, wenn sich Gruppen oder Artikel ändern; häufige Bedienschritte ändern nur, was sich wirklich ändert:

- **Suche und „Nur Änderungen“:** `filterAnwenden()` setzt `hidden-row` an Zeilen und `hidden` an Gruppen
  (gleiche Regel `matchesFilter` wie `renderGroups`), `bereicheZeigen()` blendet Bereichsüberschriften ohne sichtbare
  Gruppe aus.
- **Wechsel des Angebots (Liste links):** `setOffer()` zeichnet die Gruppen neu, weil jedes Angebot eine eigene Artikelliste hat
  (`inOffer()`); gezeichnet werden nur Artikel und Gruppen des gewählten Angebots.
- **Zurück in den Editor:** `loadAux()` frischt Vorwoche und Bestand nur auf, wenn sie sich seit dem letzten Zeichnen
  geändert haben (`auxStand`). Die Spalte „Vorwoche“ kommt aus `history_prev`: Wochenpreis aus dem Preisverlauf, der
  Preis je Kundenangebot aus dem vollständigen Wochenstand (`angebot_woche_modell`: Wochenablage, aktuelles Angebot,
  `versionen/*`) und nur mit `angebot.zugang`; ist dieser Stand nicht mehr vorhanden, zeigt die Spalte den Wochenpreis.
- **CSS:** `#groups > .gcard { content-visibility: auto; contain-intrinsic-size: auto 640px }` – Gruppen außerhalb des
  Bildschirms werden nicht gestylt, gesetzt und gezeichnet (beim Drucken aus).

Gezeichnet wird nach einer Eingabe über `nachKlick()`: Klickt jemand nach dem Tippen direkt auf einen Knopf, löst das Drücken der
Maustaste erst `change` aus – würde der Knopf da schon ersetzt, ginge der Klick verloren. `changed()` und `renderRemote()` zeichnen
deshalb erst nach dem Loslassen, Fokus und Schreibmarke bleiben (`mitFokus`). Eine Auswahlliste klappte beim Ersetzen wieder zu:
Dort wartet das Zeichnen bis zur Auswahl, zum Verlassen oder zum nächsten Klick. Bei der Tabulatortaste bekommt erst das nächste Feld
den Fokus, dann wird gezeichnet.

Neue Funktionen im Editor halten das bei: Ausgabe einer Zeile nur über `rowHTML`/`stdCellHTML`/`variantCellHTML`, damit
Teilaktualisierungen dasselbe Ergebnis liefern wie ein Neuzeichnen. Messen mit Playwright: Zeit vom Klick bis zwei
`requestAnimationFrame` später, Aufteilung über CDP `Performance.getMetrics`.

### Dialoge, Bestätigung, Toast

- Alle Fenster sind native `<dialog class="modal">` (breit: `modal wide`) **in `admin/index.html`**, Inhalt als
  `<div class="dlg">` bzw. `<form class="dlg">` mit `.dlg-head`, `.dlg-body`, `.dlg-foot` (Formen in `app.css`).
  Geöffnet mit `showModal()`.
- **Regel für alle Seiten (Inhaber, 02.11.2026):** Ein Klick neben ein Fenster schließt es **nie** – geschlossen wird mit
  Escape, dem Schließen-Knopf (`data-close`) oder den Knöpfen des Fensters. Das setzt `theme.js` für jede Seite zentral durch
  (Erfassungsphase am `window`, auch für später erzeugte Fenster); Seiten schreiben dafür keinen eigenen Code. Geprüft von der
  Testgruppe `einheit` für jedes `<dialog>` jeder Seite (Klick daneben, Escape). Rückfragen nie mit `confirm()`/`alert()`
  des Browsers, sondern im eigenen Fenster (Eingabebereich `confirmBox`, Kundenseite `frage()`, Module ihr `frage()`).
- **Einheitliche Bedienung (Durchsicht 03.11.2026), gilt für alle Seiten und Module:**
  - Jedes Fenster hat oben rechts ein × mit `aria-label` „…schließen“ (Testgruppe `einheit` prüft jedes fest im HTML
    stehende Fenster). Ausnahmen: reine Rückfragen (`dlg-frage`, `dlg-confirm`: nur Abbrechen/Ja) und Pflichtfenster mit
    `data-pflicht` (Passwort über den Link aus der E-Mail).
  - Knopfreihe: Nebenaktionen links, „Abbrechen“/„Schließen“, die Hauptaktion (`btn primary`) ganz rechts. „Schließen“ ist
    nie ein Hauptknopf. Die Knopfreihe am Ende eines Formularfensters bleibt beim Scrollen sichtbar (`position: sticky`).
  - Hauptknopf überall in der Akzentfarbe des Rahmens (`rahmen.css`: `body.r .btn.primary` mit `--r-akzent`, hell
    Bordeaux, dunkel `#b23a4b` mit weißer Schrift – wie Container-Import und Versand); Initialen im Kopf immer auf Bordeaux.
  - Tabellen erscheinen am Handy als Karten, jeder Wert mit seinem Spaltenkopf (`data-label`). Im Sicherheitszentrum setzt
    `tabellenBeschriften()` Klasse und Kopf für alle Tabellen in `.sic-tabrahmen`; die übrigen Module schreiben sie selbst.
  - Am Handy (≤ 560 px) öffnen Fenster als Blatt von unten (volle Breite, oben 20 px gerundet; große Fenster ganz).
  - **Eine Form je Baustein auf allen Seiten im Rahmen** (Durchsicht 23.11.2026, Gruppe `einheit` misst jede Modulseite in
    jedem Reiter, PC 1440 und Handy 390 mit Finger): Fenster 16 px rund mit Linie `--r-linie-2` und Schatten
    `--r-schatten-menue`, Hintergrund nur abgedunkelt (`--r-schleier`, eine Regel `body.r dialog::backdrop` in `rahmen.css`,
    keine Unschärfe); Kreuz 36 px, 9 px rund, ohne Füllung (`rahmen.css`, erkannt an `aria-label` „…schließen“);
    Reiterleiste als Kapsel mit Spur `--r-neutral-bg`, Reiter 36 px, 14 px/600, gewählt `--r-flaeche`; Tabellenköpfe 11 px/600
    in Großbuchstaben, `--r-leise` auf `--r-flaeche-2` (am Handy ebenso die Beschriftungen der Karten-Tabellen,
    `td[data-label]::before`); Kennzahl-Kacheln 16 px rund, Beschriftung 13 px/500 in normaler Schreibweise (`--r-leise`);
    Knöpfe als Kapsel; Verweise mit Text in `--r-akzent-text` (nie Browser-Blau); Überschriften und Texte nie in der
    Modulfarbe (nur Symbole). Module setzen diese Werte in ihren eigenen Regeln bzw. im Abschnitt „Rahmen „C2““ ihres Stylesheets.
  - Folgenreiche Schritte (Löschen, Zurückziehen, Verwerfen) fragen im eigenen Fenster nach; der Fokus liegt auf „Abbrechen“,
    Escape heißt „nein“.
  - Aufklappmenüs aus `<details>` bekommen `data-menue`: `theme.js` schließt sie mit Escape (Fokus zurück auf den Titel)
    und bei einem Klick außerhalb und hält die aufgeklappte Liste ganz im Bild. Menüs aus Knöpfen bleiben ebenfalls im
    Bild (Kundenseite: `menuImBild`); `aria-expanded` folgt dem Zustand.
  - Knöpfe überall als Kapsel (`border-radius: 999px`); Fokus nach dem Öffnen im Fenster, auch wenn der Inhalt erst
    nachgeladen wird (theme.js).
  - Gekürzte Texte (`text-overflow: ellipsis`) tragen den vollen Text im `title`; Platzhalter langer Felder enden mit „…“
    (`app.css`, gilt für alle Seiten).
  - Einzahl/Mehrzahl immer passend („1 Markt“, „3 Märkte“).
  - Einheiten behalten ihre Schreibweise auch in groß geschriebenen Beschriftungen: `Preis <span class="einh">€/kg</span>`
    (`app.css`, geprüft in `einheit`).
  - Einspaltige Raster in Fenstern mit `minmax(0, 1fr)` statt `1fr` – sonst macht ein langer Eintrag einer Auswahl das
    Fenster am Handy breiter als den Bildschirm (`einheit` probiert es in jedem Fenster aus).
  - Karten und Marken über Schriftfarbe oder Fläche zurücknehmen statt über `opacity` – sonst fällt die Schrift unter 4,5:1.
- Eine Schleife in `admin.js` verdrahtet beim Laden **jeden** `<dialog>` der Seite: Escape oder ein Element mit
  `data-close` schließt, nicht während `data-busy` (Speichern läuft). **Auf allen Seiten** (theme.js) schützt jedes Fenster
  getippte Eingaben in einem `<form>` (ohne Formular: Textfelder und Felder mit `data-mit-warnung`) vor einem versehentlichen
  Escape: das erste Escape zeigt den gemeinsamen Hinweis `#stafl-hinweis` „Die Eingaben sind noch nicht gespeichert – erneut
  Escape verwirft sie.“, erst das zweite schließt. Der Schutz endet beim Schließen, beim Zurücksetzen des Formulars, wenn
  die getippten Felder durch neuen Inhalt ersetzt sind, oder wenn die Seite nach erfolgreichem Speichern
  `STAFL_FENSTER.gespeichert(dialog)` aufruft (Fenster, die danach offen bleiben) – Abschicken allein zählt nicht. Neue
  Fehlermeldungen (`role="alert"`) im Fenster scrollt theme.js ins Bild.
  Ausgenommen: Anmelde-/Passwortformulare, Suchfelder (`type=search`) und alles mit `data-ohne-warnung` (Fenster, die jede
  Änderung sofort speichern wie „Artikel bearbeiten“, oder mit eigener Rückfrage wie das CRM-Kundenfenster). „Abbrechen“ und Kreuz
  schließen sofort (bewusste Entscheidung). Nach dem Speichern `delete d.dataset.geaendert` setzen. Dialoge, die ein Skript erst später erzeugt, erhalten die Verdrahtung
  nicht – deshalb neue Dialoge als leeres Gerüst ins HTML schreiben.
- `confirmBox(title, html, okLabel, danger)` → `Promise<boolean>` über `#dlg-confirm`. Der Text wird als HTML
  eingesetzt: Werte vorher mit `esc()` maskieren.
- **Nach einem `await` gilt der alte Stand nicht mehr** (Befund 26.12.2026): Solange eine Rückfrage oder ein Fenster offen ist,
  kann der Abgleich (`pullOnce`) `model` ersetzen, die Angebotsliste neu laden oder das gewählte Angebot verschwinden. Danach
  deshalb Artikel, Gruppen und Listeneinträge über ihre ID neu holen (`iById`, `gById`), nie `indexOf` eines vorher gemerkten
  Objekts oder einen gemerkten Zeilenindex benutzen. Ist das gewählte Angebot weg, schließt `loadOffers()` offene Fenster und
  meldet es, damit nichts im Wochenangebot landet. Fenster, die einen ganzen Eintrag zurückschreiben, merken sich den Stand (bzw.
  die Revision) beim Öffnen und zeigen bei Abweichung die neue Fassung (`saleAktuell`, `openWerbung`, `sonderangebote.js`).
- `gesperrt(host, fn)` sperrt eine Ansicht (`inert`), solange `fn` auf den Server wartet: Die Antwort zeichnet sie neu, ein Klick
  träfe bis dahin eine alte Zeile und eine Eingabe ginge still verloren (Angebote verwalten, Angebotskategorien, Einzelangebot).
- `toast(msg, ms = 3200)` → `#toast` (`role="status"`, `aria-live="polite"`). Jeder Toast einer Seite (`[role=status]`
  mit Klasse `toast` bzw. `…-toast`) liegt als Popover in der obersten Ebene; `theme.js` holt ihn beim Öffnen eines Fensters
  erneut nach oben, damit er nicht hinter dem abgedunkelten Hintergrund verschwindet (Prüfung in `einheit`). Neue Toasts
  deshalb mit `role="status"` und einer Klasse auf `-toast`, unsichtbar über `opacity: 0; pointer-events: none`.
- In einem Fenster ohne feste Höhe bekommt der Bereich zum Scrollen `flex: 1 1 auto; min-height: 0`, nie `flex: 1`. Safari rechnet
  `flex: 1` dort als Höhe 0, und das Fenster fällt zusammen. Die Testgruppe `fenster` prüft das auch in Safari und Firefox.
- `aria-labelledby` jedes Dialogs zeigt auf die `<h2>` im Kopf.

### Seitenleiste

`<nav class="side-nav">` mit `.view-tabs.side-tabs` (`role="tablist"`, `aria-orientation="vertical"`); jeder Tab ist
ein `<button role="tab" id="vt-<id>" aria-controls="view-<id>">` mit Symbol und Text (Zusätze für breite Bildschirme in
`<span class="m-hide">`). Gruppen trennen `.side-sep` (`#side-stamm`, `#side-admin`). `setView` setzt
`aria-selected` und `hidden` und hält den aktiven Eintrag mit `navSichtbar()` sichtbar – am Computer scrollt die
Leiste senkrecht, schmal ist sie eine waagerechte Spur. Mit `body.bereich-import` entfällt die Seitenleiste ganz.

## 6.3 Kundenseite (`app/index.html`, `frontend.js`)

- **Laden:** `boot()` → `kundeStart()` (`kunde_status`: Kunde, CSRF, Wartung, `staff`, Bestellfunktion) → `loadData()`
  (`offer`, optional `&angebot=<id>`, Vorschau `?vorschau` mit `&draft=1`). `OfferCore.enrichOffer` und `prepare()`
  bereiten die Daten auf; danach `renderStatic()`, `bind()`, `render()`. Zum Schluss setzt die Seite
  `document.documentElement.dataset.bereit = '1'` – darauf warten die Tests.
- **Darstellung:** Angebotsansicht (Aufbau wie die gedruckte Liste) und Bestellansicht (Tabelle mit Mengen), Umschalter
  `#modebar`; Schnellauswahl `#quicknav`, Filter `#filters`, Suche, Zustand in der Adresse (Abschnitt „URL-Zustand“).
- **Kunden-Login:** `kundeApi()` (eigene, schlanke Hilfsfunktion mit `KCSRF`), Dialoge `#dlg-kunde-login`,
  `#dlg-kunde-pw`, `#dlg-kunde-link` (Passwort per E-Mail-Link). Kundenangebote (`?angebot=…`) nur nach Anmeldung –
  ohne Anmeldung antwortet der Server 401 und die Seite öffnet die Anmeldung.
- **Merkliste:** `localStorage` `wochenangebot.merkliste`; angemeldete Kunden zusätzlich am Konto
  (`kunde_merkliste`, `kunde_merkliste_save`). Die Schlüssel kommen aus `offer-core.js`.
- **Bestellwunsch:** Mengen je Kunde und Angebot im Browser, Leiste `#orderbar`, Dialog `#dlg-order`, Senden mit
  `kunde_bestellung` und `requestId` (Wiederholung ohne Doppelbestellung). Angezeigte Summen sind „ca.“ – Preise und
  Summen rechnet nur der Server (GR-004). „Meine Bestellwünsche“: `#dlg-customer-orders`.
- **Druck/PDF:** `openPrint()` → `#dlg-print` (Umfang: alles, gefiltert, Merkliste) → Inhalt in `#print-root`. `?drucken=1`
  öffnet den Dialog sofort (aus den Einzelangeboten), `?drucken=liste` druckt ohne Auswahl die Angebotsansicht (Knopf
  „Drucken“ im Eingabebereich, `app/module/angebot/druck.js`); der Parameter wird danach entfernt. Strg+P ohne Dialog
  druckt ebenfalls die Angebotsansicht (`beforeprint`).
  - **Angebotsansicht, A4 quer** (Vorgabe; Wochenangebot, Kundenangebote, Einzelangebote – ein Weg; mit Design auch A4 hoch
    192 × 280 mm und 1–4 Spalten je Abschnitt, siehe „Design je Angebot“): `buildPrintListe()`
    übergibt fertige HTML-Bausteine (Kopf, Werbung, Balken je Bereich, Block je Gruppe) an `AngebotDruck.liste()` in
    `assets/angebot-druck.js`; Regeln in `assets/angebot-druck.css`. Der Satz misst die Bausteine unsichtbar in
    Druckgröße und verteilt sie rechnerisch auf Seiten fester Höhe (`.pl-page`, 279 × 193 mm):
    ohne Design drei Spalten (mit Design `cfg.raster` und je Bereich `k`/`ab`: Bereiche verschiedener Abschnitte nie in
    einer Zeile, feste Blöcke `fest` – Text-Abschnitte und Überschriften – über die ganze Breite, eine Abschnittsüberschrift endet
    nie eine Seite, im Hochformat höchstens drei Spalten); ein Block wird nie geteilt; jede Seite nimmt so viele Blöcke auf wie möglich; ein Bereich beginnt
    auf der laufenden Seite, sobald sein Balken und ein ganzer Block Platz haben, und wird nur zwischen Blöcken umbrochen
    (Balken auf der nächsten Seite mit „Forts.“); kleine Bereiche stehen nebeneinander. Folgen mehr als drei kleine
    Bereiche mit Namen (höchstens zwei Blöcke, `STAPEL_BLOECKE`), dürfen sie als Stapel stehen (`.al-band.al-stapel`): jeder
    einspaltig, in Angebotsreihenfolge von oben nach unten auf die drei Spalten verteilt – so füllen kurze Bereiche die
    Lücke unter ihrem Vorgänger. Heißt die einzige Gruppe eines Bereichs wie der Bereich (`kopfImBalken`) und steht er
    ungeteilt in einer Spalte, entfällt ihr Kopf; „€/kg“ steht dann im Balken (`.al-st-eh`). Am Bildschirm bleibt der Kopf. Ausnahmen: eine Gruppe, die allein
    höher ist als eine Seite, und ein einzelner Block (Einzelangebot ab 9 Positionen, sortierte Liste ohne Gruppen) werden
    in gleich hohe Teile zerlegt (Gruppenkopf mit „Forts.“). Ein Bereich ohne Namen trägt eine Linie statt des Balkens.
  - **Druck bleibt gleich – Fingerabdruck** (Inhaber 26.11.2026, `tests/e2e/druck_fingerabdruck.py`): Die Tests `druck`,
    `angebot_design` und `preisaenderung` halten für alle Druckarten aus den Testdaten Lage und Größe jedes Bausteins (Seite, Kopf, Balken,
    Block, Gruppe, Zeile, Spalten der ersten Zeile je Block; Hochformat: Gruppen, Zeilen, Tabellenzeilen; Fuß) und die
    Stile jeder Bausteinart (Schrift, Farben, Rahmen, Abstände) fest und vergleichen sie mit den Referenzen
    `tests/fixtures/angebote/druck-fingerabdruck.json` (Wochenangebot, Fußzeile auf jeder Seite, ungegliedert, Hochformat
    „Kompakt“ und „Tabelle“, Entwurf mit 14 Bereichen, Einzelangebote mit 8, 46 und 190 Positionen) und
    `…/druck-fingerabdruck-design.json` (Design „Gastro“ A4 hoch, „Export“ A4 quer mit vier Spalten, ohne Design) und
    `…/druck-fingerabdruck-preisaenderung.json` (Test `preisaenderung`: mit Vorwoche ▼/▲, nur Pfeil, „Nur Änderungen“);
    Toleranz 0,6 px. Ziffern im Kopf und Seitentext (Datum, Angebotsnummer) zählen nicht mit, unsichtbare Rahmen gelten als
    „kein Rahmen“. Ändert eine Bildschirmregel den Druck mit, schlägt die CI an und nennt den Baustein („Stil gruppe.al-gt
    paddingTop: 0px → 2px“). Lage und Größe gelten für die Chromium-Fassung der Referenz (Playwright aus
    `tests/requirements.txt`, wie die CI); mit einer anderen Fassung prüft der Test nur Kennzahlen und Stile und meldet die
    Lage als Hinweis. Gewollte Änderung am Druck nur mit Freigabe des Inhabers (er geht an Kunden):
    `WA_DRUCK_REFERENZ=neu python3 tests/run_e2e.py druck angebot_design preisaenderung` und die geänderte Referenz im PR begründen; in der
    CI wird nie eine Referenz geschrieben. Wird Playwright erhöht, die Referenzen im selben PR neu schreiben.
  - **Druck getrennt vom Bildschirm** (26.11.2026): Alle Regeln des Angebotsdrucks stehen in `assets/angebot-druck.css`.
    Die 150 Regeln, die bis dahin aus `app.css` in den Druck wirkten (gemessen in allen Druckarten, beim Messen und im Druck,
    dazu in den Zuständen dunkel/hell/einfach/Besteller/Designvorschau und mit seltenen Bausteinen wie Partie und Suchtreffer),
    stehen dort eingefroren mit dem Zusatz `:where(#print-root, #print-root *)` – gleiche Reihenfolge, Umgebung (`@media`) und
    Gewichtung; in `app.css` tragen dieselben Selektoren `:where(:not(#print-root, #print-root *))`. Variablen (`--accent`,
    `--font` …) und geerbte Grundwerte (Schrift, Größe, Zeilenhöhe, Farbe …) stehen fest an `#print-root`. Folge: Änderungen
    an der Angebotsansicht am Bildschirm erreichen den Druck nicht. **Neue Regeln in `app.css`** für Elemente, die auch im
    Druck vorkommen (`.al-…`, `.c-…`, `.p-…`), bekommen deshalb `:where(:not(#print-root, #print-root *))` an den letzten
    Teil des Selektors (vor `::before`/`::after`); soll der Druck sich mit ändern, gehört die Regel in `angebot-druck.css`.
    Wächter im Fingerabdruck: „Druck getrennt vom Bildschirm“ (keine Regel eines anderen Stylesheets trifft ein Element in
    `#print-root`, je Selektor, unabhängig vom Medium, in allen `ZUSTAENDE` und mit der `PROBE` seltener Druckbausteine –
    neue seltene Bausteine dort ergänzen) und „Störversuch“ (fremde Farben, Schrift, Größen und Abstände an
    `:root`/`body` ändern den Druck nicht; geprüft wird das Restyling des gesetzten Drucks, nicht ein neuer Satz). Auf
    Seitenebene: `html, body` ohne Rand im Druck (`angebot-druck.css`), die Schrift der Hochformat-Fußzeile kommt von
    `#print-root` (`frontend.js`).
  - **Dichte:** drei Stufen (`STUFEN`: normal 8,3 pt, kompakt 7,9 pt, eng 7,5 pt; Zeilenhöhe und Abstände je Stufe als
    Variablen `--zeile`, `--ab-…` an `.pl-doc` in `angebot-druck.css` – nur dort). Der Satz rechnet alle Stufen und nimmt
    die größte Schrift, mit der es nicht mehr Seiten werden als mit der kleinsten. `?stufe=normal|kompakt|eng` legt die
    Stufe zum Vergleich fest. Am Satz stehen `data-stufe`, `data-seiten`, je Seite `data-fuell` (genutzte Höhe in %).
    Grautöne des Drucks (`--aus` Balken, `--zebra` Streifen) sind so kräftig, dass sie auch auf Bürodruckern sichtbar
    bleiben (Streifen höchstens 236 je Farbkanal, Balken dunkler; Test `druck`).
  - **Kopf:** jede Seite mit Logo (Folgeseiten kleiner), Überschrift und „Seite x von y“; darunter nur beim Druck einer
    Auswahl bzw. eines Einzelangebots diese Angabe – Angebotswoche, Stand und „Preise in € je kg“ stehen nicht im Kopf.
    `doPrint()` druckt erst, wenn Logo und Siegel geladen sind (`bilderBereit`, höchstens 3 s).
  - **Werbung:** in einer Spalte (zwei Werbungen nebeneinander, schmale Ansicht) sitzt der Balken direkt auf den Zeilen
    wie der Kopf einer Artikelgruppe – „€/kg“ im Balken, keine leere Tabellenkopfzeile (`.werb-ein`, auch am Bildschirm).
  - **Fußzeile:** Hinweis (Mengen, Fracht) und Fußzeile des Briefbogens (`fracht.fuss` aus `module/angebot/druck.php`) am
    Fuß der letzten Seite (Vorgabe) oder jeder Seite (Einstellung „Fußzeile im Druck“, zum Vergleich `?fuss=jede|letzte`).
    Aufbau: Siegel links, Textspalten gleich breit und oben bündig, darunter die Registerzeilen kleiner und grau; „ * “
    erscheint als „ · “, ohne Leerzeichen vor Doppelpunkt und in Klammern (nur Anzeige, `ordnen()` bzw.
    `druck_fuss_ordnen()` – gespeicherte Texte bleiben). Dasselbe im PDF des Einzelangebots (`druck_fuss_pdf`).
  - **Vorsicht beim Ändern:** die Satzfläche wird per `transform` verkleinert; `.pl-page` braucht `contain: size`, sonst
    verschiebt der Seitenumbruch von Chromium Blöcke aus dem unteren Teil der Seite aufs nächste Blatt, wo sie fehlen – am
    Bildschirm sieht man das nicht. `tests/e2e/test_druck.py` liest deshalb den Text aus dem gedruckten PDF.
  - **Hochformat** („Kompakt“, „Tabelle“): Regeln in `app.css`, Fußzeile einmal am Ende (`AngebotDruck.fussHTML`).
- **Preisänderung zur Vorwoche** (Inhaber 20.11.2026, Zusatzfunktion – ohne Parameter alles wie bisher): `?vergleich=vorwoche`
  lädt `offer` mit `vergleich=vorwoche` (Antwort `vorwoche = {kw, jahr, stufen, aenderungen: {Artikel-ID: {art, d?, alt?, p?, stufe?}}}`,
  nur geänderte und neue Artikel – die Regel rechnet nur der Server, `module/angebot/vorwoche.php`), `?vergleich=pfeil` lädt
  dasselbe, zeigt aber statt „▼ 2,00“ nur einen Pfeil (Inline-SVG, `currentColor`, je `stufe` 30°/60°/90° gegen die Waagerechte
  geneigt, teurer nach oben; Prozent nur im `title`/`sr-only`; Legende „↑ teurer ↓ günstiger · steiler = stärker (ab 2 % /
  ab 5 %)“ mit den Grenzen aus `stufen`), `?vergleich=aenderungen` zeigt
  dieselbe Ansicht nur mit diesen Artikeln („Nur Änderungen“; ohne Vorwoche bzw. ohne Änderung ein Hinweis statt des ganzen
  Angebots). Das ist ein Anzeigefilter (`DATA.sicht` in `frontend.js`: Liste, Druck, CSV); Bestellwunsch und Merkliste rechnen
  mit dem ganzen Angebot (`DATA.items`). `assets/angebot-vorwoche.js` (`window.Vorwoche`) schlägt nur nach: `Vorwoche.html(it)` ist der Hinweis
  „▼ 2,00“ / „▲ 1,00“ / „neu“, `Vorwoche.legende()` die Legende (in der Merkliste ohne „Nur
  Änderungen“, dort stehen alle gemerkten Artikel) – beide `''` ohne Vergleich (Farben `--vw-g`/`--vw-t`/`--vw-n`
  in `app.css`, hell und dunkel; im Druck die hellen Werte an `.pl-doc`). Der Hinweis steht immer am Ende der Namenszelle;
  Angebotsansicht: per CSS rechts in der Bezeichnung (Name einzeilig abgeschnitten); Karten und Tabelle (auch Bestellansicht):
  Pille unter dem Preis (`priceHTML`), Legende über der Liste. Druck: Hinweis absolut am Ende der Bezeichnung in der Höhe ihrer
  letzten Zeile, ~75 % der Zeilenschrift, nur Text (ein Verlauf in der Zeilenfarbe blendet ein überdecktes Namensende aus) – er
  nimmt keinen Platz, Messung, Seiten und Zeilenhöhen bleiben dieselben (Test `preisaenderung`); im Druck keine Legende
  (Inhaber 20.11.2026), die Kopfzeile bleibt wie ohne Vergleich. Im Eingabebereich druckt „Drucken“ wie bisher; der Pfeil daneben
  (`#btn-drucken-zusatz`, Menü `#menu-drucken`) druckt mit `vergleich=vorwoche`, `pfeil` („… (nur Pfeil)“) bzw. `aenderungen`. Im Versand (Wochenangebot)
  schaltet der Zusatz „Preisänderung zur Vorwoche zeigen“ (Vergleichswoche `woche.vorwoche` aus `versand_empfaenger`) die Links,
  die Übersicht in der E-Mail und den Link „Nur Änderungen“; die Auswahl „Darstellung: Betrag | Nur Pfeil“ setzt
  `preis.darstellung` (Server: nur `betrag`/`pfeil`, `mail_preis_wahl`) – „Nur Pfeil“ ändert nur die Links (`vergleich=pfeil`),
  Übersicht und „Nur Änderungen“ bleiben mit Beträgen – nur für diesen
  Versand, beim Öffnen immer aus.
- **Wartung:** Kunden und Besucher sehen nur `renderWartung()`; angemeldete Mitarbeiter (`staff`) sehen das Angebot mit
  Banner (GR-009).
- **Web-App:** `sw.js` speichert nur Startseite, `/assets/`, `manifest.json` und das öffentliche Wochenangebot, immer
  zuerst Netz; offline trägt die Antwort `X-WA-Offline`, die Seite zeigt „Preise ohne Gewähr“. Abfrageparameter liest der
  Service Worker wie der Server: bei mehrfachem Parameter gilt der **letzte** Wert (`searchParams.getAll(k).pop()` statt
  `get(k)`, PHP `$_GET`) – sonst stufte er `?action=offer&angebot=std&angebot=k-meier` anders ein als die API.
- **Nie ausgeliefert** (Server, nicht Oberfläche): Mengen, Chargen, MHD, Einkaufspreise (GR-001, GR-008), Kundenpreise im
  öffentlichen Angebot (GR-002). Die Oberfläche darf solche Felder auch nicht „vorsorglich“ anfordern. Einzige Ausnahme
  (GR-001 Version 2, Inhaber 13.11.2026): im eigenen, freigegebenen Einzelangebot liefert `einzel_model` je ausdrücklich
  angebotener Partie `it.partie = {lot, mhd, kg}` (Schnappschuss, `kg` = angebotene Menge); `frontend.js` zeigt sie als
  „Charge · MHD · Menge“ unter der Bezeichnung (`partieHTML`: Angebotsansicht und Druck, Bestellansicht, Karten, Details,
  Hochformat-Druck, CSV-Spalten) – nie EK oder weitere Partien.

## 6.4 Dashboard und Modulseiten (HR, CRM)

Alle drei Seiten haben denselben Aufbau – eine eigenständige IIFE ohne `window.WA`:

1. **Rahmen und Kopf:** alle Seiten im gemeinsamen Rahmen „C2“ (Seitenleiste links, siehe
   [6.5 Rahmen „C2“](#rahmen-c2-seitenleiste)). Dashboard: Seitenkopf mit Begrüßung. HR und CRM (wie alle Modulseiten):
   Kopf `hr-kopf` bzw. `crm-kopf` mit „Start“, Modulname und Knöpfen der Seite; Logo und
   Nutzer-Chip stehen noch im HTML, werden im Rahmen aber ausgeblendet (Name und Abmelden in der Seitenleiste).
2. **Eigene `api()`**, die nicht wirft, sondern `{ status, data, json }` liefert:
   ```js
   async function api(action, body, query = '') {
     const res = await fetch(API + '?action=' + action + query, {
       method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
       headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf } : {}, body: body ? JSON.stringify(body) : undefined,
     });
     let data = null;
     try { data = await res.json(); } catch { /* keine JSON-Antwort */ }
     return { status: res.status, data: data || {}, json: data !== null };
   }
   ```
3. **Status-Abruf** in `laden()`: 401 ohne JSON = zentrale Sitzung abgelaufen (Webserver) → Anmeldehinweis, „Anmelden“
   lädt die Seite neu; 403 `reauth_required` mit `/oidc/…` → `location.assign(anmelden + Rückkehradresse)`; 403 mit
   `error` → Hinweis (Keycloak-Konto ohne aktives Mitarbeiterkonto); dann `csrf` übernehmen, Nutzer-Chip füllen und die
   Startaktion des Moduls rufen (`module_status`, `hr_start` über `ladeStart()`, `crm_start`). Das CRM übersetzt
   404/503/403 der Startaktion in eigene Hinweise („noch nicht freigegeben“, Wartung, fehlendes Recht).
4. **Reiter** über `location.hash` (`#kalender`, `#cockpit` …), nur wenn der Knopf existiert und sichtbar ist.
5. **Zurück zur Startseite:** gemeinsamer Knopf `.stafl-zurueck` (`app.css`) links im Kopf – `#btn-dashboard` im
   Eingabebereich, `#hr-zurueck`, `#crm-zurueck` auf den Modulseiten, im Versand und Container-Import vom Rahmen (`../../dashboard/`, auf `*.dashboard-stafl.de`
   `https://dashboard-stafl.de/`). Pfeil `#i-back` + „Start“ (seit 06.11.2026, wie der Eintrag der Seitenleiste), 36 px, rund; ≤ 560 px oder mit Klasse `kompakt` nur
   der Pfeil – auf jedem Host des Eingabebereichs gleich (seit 22.11.2026 auch auf dem Angebots-Host mit Beschriftung).

Kacheln und Seitenleiste des Dashboards kommen ausschließlich aus `module_status` (Modulregister), Ziele über
`STAFL_RAHMEN.ziel()` (`rahmen.js`, für die Tests weiter als `window.STAFL_KACHEL_ZIEL`); Stand und Klebeband „Bald“
sind nur Anzeige (GR-102, GR-103).

**Startseite des Dashboards** (`dashboard.js`): parallel zu `module_status` holt sie `start_heute` (nur Dashboard-Host,
GR-109) und zeichnet daraus Favoriten (bis dahin Platzhalter, kein Springen von der Standardauswahl), „Heute für Sie“,
Schnellaktionen, „Zuletzt bearbeitet“, die Unterzeile und die Zahlen der Seitenleiste (`STAFL_RAHMEN.zahlen`). Antwort:
`punkte` (je `modul`, `art` = `ueberfaellig` | `heute` | `demnaechst`, `titel`, `detail`, `datum`, `ziel` = Reiter des
Moduls, `anzahl`), `zahlen` je Modul (`offen`, `ueberfaellig`), `gesamt`, `aktionen`, `zuletzt`, `favoriten` (`null` =
Standard), `fehler` (Module, deren Punkte gerade nicht abrufbar waren). „Zuletzt bearbeitet“ zeigt nur Protokollzeilen
des eigenen Kontos, erkannt an der Nutzer-ID (Feld `uid`, schreibt `audit()` seit 15.11.2026): Benutzernamen werden nach
dem Löschen eines Mitarbeiters wieder vergeben, seine Protokollzeilen bleiben bis zum Ablauf der Aufbewahrung stehen.
Ältere Zeilen ohne `uid` zeigt die Startseite deshalb nicht. **Neues Modul anschließen:** im eigenen Code eine
Funktion `<präfix>_startseite(array $me): array` mit eigener Rechteprüfung (`may`) und in `STARTSEITE_ANBIETER`
(`app/api/lib/startseite.php`) eintragen; Tage und Gruppe über `startseite_tage()`/`startseite_art()`. Nur Texte liefern,
die der Mitarbeiter im Modul ohnehin sieht – Personal- und Gesundheitsdaten höchstens als Anzahl (Beispiel `hr_startseite`).

**Dashboard als Startseite in Firefox** (Inhaber 11.11.2026, `startseiteFragen()` in `dashboard.js`, Dialog `#db-sp` in
`index.html`): einmal nach der Anmeldung, nur in Firefox am Computer (Erkennung über den User-Agent). Eine Webseite darf die
Startseite nicht selbst setzen; das Fenster hat deshalb einen Knopf: „Adresse kopieren“ (Zwischenablage, sonst markiert),
danach eine Zeile, wo sie in Firefox hingehört, und der Knopf heißt „Fertig“. Gemerkt nur im Browser (`localStorage`
„stafl.startseite“: `{erledigt}` oder `{spaeter: Zeitstempel}`; Kreuz/Esc = 7 Tage); ohne Speicher fragt die Seite nicht. Kein Serverzugriff.
Favoriten speichert `start_favoriten_save {favoriten: [Modul-IDs] | null}` (höchstens acht, nur Module mit Kachel).
Schnellaktionen (`STARTSEITE_AKTIONEN`) führen auf `#<reiter>` oder `#<reiter>/neu`; wer „Anlegen“ anbietet, wertet im Modul
beim Start den zweiten Teil aus, öffnet nur mit passendem Recht das vorhandene Fenster und lässt die Adresse von seiner
Reiterwahl auf `#<reiter>` kürzen (Beispiele: CRM `#kunden/neu`, Marketing `#kalender/neu`). Eigene Anbieter haben heute
Angebot (`angebot_startseite`, Bestellwünsche), Bestand (`bestand_startseite`, MHD-Liste), HR, QS, Leergut, REWE, Marketing, CRM, Hausmeister und
Versand (`versand_startseite`: unveröffentlichte Änderungen, noch nicht versendetes Wochenangebot – nur für den, der es erledigen darf).

**Hausmeister** (`app/module/hausmeister/hausmeister.js`, seit 28.12.2026): Reiter „Zu tun“, „Erledigt“ (beide nur mit
`hausmeister.bearbeiten`) und „Meine Meldungen“. Was auf dem Bildschirm steht, sagt die Adresse (`zeigen()`): `#zutun`, `#erledigt`,
`#meine`, darüber `/neu` (Formular) und `/orte`; `#aufgabe/<Kennung>` (so verweisen E-Mails und Startseite), darüber `/<Schritt>` und
`/aendern`. Jedes Fenster ist ein Eintrag im Verlauf des Browsers – „Zurück“ am Handy schließt nur das oberste. „Zu tun“ ist eine
Liste, die sich nach der Breite ihres Platzes richtet: breit eine Tabelle mit Spalten, schmal Karten unter „Sofort“, „Diese Woche“,
„Wenn Zeit ist“. Knöpfe einer Aufgabe kommen aus `moeglich` und `aenderbar` der Antwort – Regeln stehen nur auf dem Server.
Gespeichert wird nur über `speichern()` (sperrt das Fenster, holt nach 409 den neuen Stand, lädt weggeräumte Fotos nach). Ein
Formular ist ein Vorgang (`vorgang()`): Es behält Eingaben, Fotos und Schlüssel, bis es gespeichert ist. Fotoknöpfe: mit dem Finger
„Foto aufnehmen“ (Kamera) und „Aus der Galerie“, mit der Maus nur „Fotos auswählen“.

**Lernen** (`app/module/lernen/`): Die Adresse sagt, was zu sehen ist: `#` (eigene Übungen), `#fortschritt`, `#uebung-<Kennung>`.
Eine Übung besteht aus zwei Seiten, die nur über `postMessage` sprechen:

- `lernen.js` zeigt links die Schritte und rechts das Fenster. Schmal liegt die Anleitung als Karte über dem Fenster, immer dort,
  wo das Ziel nicht ist. Der Lichtkegel (`#ln-licht`) hebt das Ziel hervor.
- `fenster.js` lädt die Aufzeichnung und die echte Seite der Anwendung und schreibt sie mit `uebung.js` als erstem Skript in das
  Fenster. `uebung.js` beantwortet jede Anfrage aus der Aufzeichnung, stellt die Uhr auf deren Tag und gibt der Seite einen leeren
  Browser-Speicher. An den Server geht nichts. Eigene Texte setzt es in alle späteren Antworten ein.

Während der Führung wirkt nur ein Klick auf das Ziel. „Zeig es mir“ führt den Schritt vor. Nach dem Ende ist die Seite frei, aber
Verweise führen nicht hinaus, und Speichern geht nicht. Übungen schreiben und neu aufzeichnen: `tests/lernen/LIESMICH.md`.
Tests: Gruppen `lernen`, `lernen_uebungen`, `lernen_spielen`.

**Versand** (`app/module/versand/versand.js`, seit 13.11.2026): eine Seite ohne Reiter. `laden()` holt `versand_start` (nur Zahlen
und Namen) und zeichnet zwei Schritte – `#vs-s1` „Veröffentlichen“ (`#vs-pub`) und `#vs-s2` „An Kunden senden“ (`#vs-send`) –,
die Liste „Angebote dieser Woche“ (`#vs-angebote`, je Angebot Änderungen, Kunden, letzter Versand, „Sonderposten“, Vorschau und
Drucken über die Angebotsseite des Angebot-Hosts in neuem Tab) und den Verlauf (`versand_verlauf`). Fenster: `#dlg-pub`
(Liste aus `versand_aenderungen` nach Art und mit Filter je Angebot; `#pub-jetzt` schickt die Revision der gezeigten Liste –
bei 409 wird die Liste neu geladen und erst dann erneut bestätigt), `#dlg-fertig` („KW … ist online“, mit Senden-Recht
„Senden …“) und `#dlg-send` (Wochenangebot oder Sonderposten eines Angebots: Empfänger mit Filter, Zusatztext, Vorschau der
E-Mail, Versand in Teilen zu zehn mit Ergebnis je Zeile). Bestätigung beim Senden wie überall: unter der zentralen Anmeldung
`reauth_required` (Rücksprung, Auswahl in `sessionStorage`), sonst Passwortfeld im Fenster (`confirmation_required`).
Knöpfe ohne Recht sind gesperrt und sagen im `title`, was fehlt – Anzeige, nie Prüfung (GR-103). Tests: Gruppe `versand`.

**Hell/Dunkel:** `app/assets/theme.js` setzt vor dem ersten Zeichnen `data-theme` aus `localStorage`
`wochenangebot.theme` (ohne Inline-Skript). Weil jeder Host eigenen Browser-Speicher hat (GR-108), steht die Wahl am
**Konto**: `window.STAFL_THEME = { konto(user, csrf, api), design(id), … }`. Jede Seite ruft nach dem Status
`STAFL_THEME.konto(st.data.user, csrf, API)` (Eingabebereich am Anfang von `openEditor`) – das übernimmt `user.theme`
(`'light'` | `'dark'` | `''` = wie das Gerät) und `user.design`. Gewechselt wird nur im Fenster „Design wählen“
(`STAFL_THEME.design`, Aktion `theme_save`); **keine Seite hat einen eigenen Hell/Dunkel-Knopf und kein Skript außer
`theme.js` setzt `data-theme`** (Inhaber 07.12.2026, geprüft von der Testgruppe `designs`). Seiten für Kunden tragen
`<html data-theme="light">` fest im HTML: Dort gibt es nur das Standard-Design, `theme.js` übernimmt dann weder die
gespeicherte Wahl noch ein Design aus dem Browser.

**Gemeinsame Bausteine** (alle in `app.css`, geprüft von der Testgruppe `einheit`):

- Logo im dunklen Design: eine Regel für jedes `img[src*="logo-standard-fleisch"]` (`filter: brightness(0) invert(1)`,
  keine helle Fläche); Rechtsseiten (`.legal-logo`) immer weiß auf dem dunklen Kopf; Anmeldeseite (Keycloak-Design)
  ebenso; Druck bleibt farbig. Auf Modulseiten am Handy (≤ 480 px) nur das Bildzeichen.
- `.stafl-streifen` für waagerecht scrollende Leisten (Seitenleiste schmal, `#quicknav`, HR-/CRM-Reiter): `theme.js`
  setzt `mehr-l`/`mehr-r` beim Scrollen, `app.css` blendet den Rand weich aus (ohne Animation).

## 6.5 Gestaltung

### Stylesheets und Zuständigkeit

| Datei | Gilt für | Inhalt |
| --- | --- | --- |
| `app/assets/app.css` | alle Seiten außer Rechtsseiten | Schriften (`@font-face` Geist, Geist Mono), Design-Tokens, Grundbausteine (`.btn`, `.fld`, Menü, `dialog.modal`, `.dlg-*`, `.sr-only`, Fokus), Kundenseite „Klar“ mit dem Abschnitt „Liquid Glass“ am Ende (nur `@media screen`, alles unter `body.kseite` – nur `app/index.html` trägt die Klasse), Druck der Angebotsseite (`#print-root`) |
| `app/assets/admin.css` | nur Eingabebereich | ergänzt `app.css`; Abschnitt „Liquid Glass“ am Ende, nur `@media screen`, alles unter `body.adm`; Druck der geöffneten Ansicht/des offenen Fensters |
| `app/assets/admin-import.css` | Eingabebereich | nur die Importzentrale |
| `app/module/hr/verwaltung-hr.css` | Eingabebereich | HR-Teile der Verwaltung (Farben aus `admin.css`) |
| `app/assets/rahmen.css` | Seiten im Rahmen „C2“ (bisher Dashboard und Abmeldeseite) | Farben `--r-*` auf `:root` (hell, dunkel), Seitenleiste, Kopfzeile am Handy, Bausteine `.r-seite`, `.r-seitenkopf`, `.r-rund`, `.r-karte` |
| `dashboard/dashboard.css` | Dashboard, Abmeldeseite | nur Startseite: Anmeldehinweis, Begrüßung, kompakte Kacheln; Farben aus `rahmen.css` |
| `app/module/hr/hr.css`, `app/module/crm/crm.css` | Modulseiten | eigene Tokens `--hr-*` bzw. `--crm-*` (CRM mit den Grundwerten von HR) |
| `app/assets/legal.css` | Rechtsseiten | eigenständig, ohne `app.css`; die Seiten sind fest hell (`data-theme="light"`) |

Darstellungskorrekturen der Kundenseite am Ende von `app.css` greifen nur unter `body:not(.adm):not(.db)` – neue Seiten
mit eigener `body`-Klasse prüfen, ob sie davon betroffen sind (HR/CRM tragen `body.hr`/`body.crm`).

### Design-Tokens, hell und dunkel

Farben stehen als Variablen auf `:root` (`--bg`, `--surface`, `--line`, `--text`, `--text-2`, `--muted`, `--accent`
Bordeaux `#8c1d2c`, `--focus`, Fleischarten `--cat-*`, Zustände `--c-*`, Radien `--r-sm`/`--r`/`--r-lg`) bzw. auf der
Body-Klasse der Seite. Dunkel wird **immer doppelt** definiert und nur für den Bildschirm:

```css
@media screen and (prefers-color-scheme: dark) { :root:not([data-theme="light"]) body.hr { --hr-bg: #121011; /* … */ } }
@media screen { :root[data-theme="dark"] body.hr { --hr-bg: #121011; /* … */ } }
```

Damit folgt die Seite dem Gerät, bis jemand umschaltet; der Druck bleibt hell. Neue Farben nie direkt in Regeln
schreiben, sondern als Token mit hellem und dunklem Wert.

### Rahmen „C2“ (Seitenleiste)

Gestaltung aller Mitarbeiterseiten (Entwurf vom Inhaber freigegeben 06.11.2026): Dashboard, Abmeldeseite, Eingabebereich und
alle Modulseiten (HR, CRM, Leergut, REWE, Qualitätssicherung, Marketing, Controlling, Sicherheit) – Aufbau, Reiter und Abläufe
der Module unverändert. Feste Seitenleiste mit allen Anwendungen, ruhige Flächen mit feinen Linien, wenig Schatten, kein
Glas; Modulfarben nur an den Symbolen.

- **`app/assets/rahmen.js`** (`window.STAFL_RAHMEN`): `zeichnen({ module, aktiv, nutzer, start, csrf, abmelden })`
  baut die Leiste aus der Liste von `module_status` – Start, „Anwendungen“, „In Entwicklung“ (nicht freigegeben, ohne
  Verweis, Klebeband „Bald“), „Verwaltung & Daten“ (`dashboard_gruppe`), unten Name, Rolle (`rollenName`) und Abmelden.
  Module mit `kachel.recht === false` fehlen. Die Seite lädt `status` und `module_status` selbst und übergibt die
  Daten (keine doppelte Abfrage). Weitere Funktionen: `ziel()` (Ziel eines Eintrags, wie bisher `kachelZiel`),
  `sichtbar()`, `art()` (`frei`/`aus`/`bald`), `initialen()`, `symbol()` (Symbole je Registersymbol), `entfernen()`,
  `zahlen({modul: {offen, ueberfaellig}})` (Zahl am Eintrag, rot bei Überfälligem, auch in `aria-label`; schmale Leiste:
  Punkt am Symbol), `suche([{titel, href, symbol, gruppe}])` (weitere Ziele der Suche) und `sucheOeffnen()`.
- **Suche:** Feld `#r-suche` oben in der Leiste öffnet den Dialog `#r-palette` (`<dialog>` mit `showModal`, Eingabe als
  `combobox` mit `aria-activedescendant`, Treffer als `listbox`; ↑ ↓ Enter; Escape oder Kreuz schließen, ein Klick daneben
  nicht – wie alle Fenster der Plattform); Strg K bzw. ⌘ K von
  jeder Seite mit Leiste. Ziele: freie Anwendungen der Leiste plus `suche()`; Umlaute und ß werden beim Vergleich
  vereinheitlicht. Nur Sprünge – Rechte prüft das Ziel.
- **Aufbau einer Seite:** `<body class="… r">`, darin `<div class="r-app"><nav class="r-leiste" id="r-leiste"
  aria-label="Hauptnavigation" hidden></nav><div class="r-inhalt">…</div></div>`; Inhalt in `.r-seite` (Startseite max.
  1120 px mittig; Modulseiten mit `data-rahmen` volle Breite mit 24 px Rand wie die übrigen Module), Kopf als
  `.r-seitenkopf` mit `h1`, `.r-unterzeile` und `.r-aktionen` (runde Knöpfe `.r-rund`); auf Modulseiten Name 22 px (Handy
  18 px) in einer Zeile mit „Start“ und dem Stand daneben.
- **Modulseiten ohne eigenes Skript:** `<body class="<präfix> r" data-rahmen="<modul-id>">` – `rahmen.js` holt dann `status`
  und `module_status` selbst (beide auf jedem Modul-Host erlaubt, GR-109: `wartung_frei` des Plattformkerns), zeichnet die
  Leiste mit dem eigenen Modul als aktiv, Start = `user.dashboard` (nur `https:`) bzw. `/dashboard/` außerhalb von
  `dashboard-stafl.de`, Abmelden wie auf dem Dashboard (danach lädt die Seite neu). Ohne Anmeldung oder bei einem Fehler
  bleibt die Seite ohne Leiste. Eingabebereich: `data-rahmen="auto"` (Modul des Hosts aus `user.bereich`, z. B.
  `bestand.intern` → Bestand) und `data-rahmen-nach="#screen-editor"` (erst zeichnen, wenn der Editor
  sichtbar ist – Anmeldung ohne Neuladen; die Leiste liegt in `#screen-editor`, damit Anmelde- und Wartungsseite ohne Rahmen
  bleiben).
- **Anpassung je Modul** im eigenen Stylesheet (Abschnitt „Rahmen „C2““ am Ende von `hr.css`, `crm.css`, …, `admin.css`):
  Glas-Werte des Moduls (`--hr-glass`, `--lg-card` …) auf die `--r-*` des Rahmens, `:root body.<präfix>.r` (Gewichtung über
  den dunklen Angaben), Farbflächen und Unschärfe aus, Kopf flach (Logo und Nutzer stehen in der Leiste; „Start“,
  Modulname und Knöpfe der Seite bleiben). QS-Druck: `.r-app` wie zuvor `.qm-seite` freigeben. Eingabebereich ohne Glas:
  Scrollbereiche (`.gcard`, `.st-card` …) bekommen `position: relative`, sonst ragten unsichtbare Beschriftungen
  (`.sr-only`) über den Rand (früher bildete `backdrop-filter` diesen Bezugsrahmen).
- **Breite der Leiste** (10.11.2026, auf jeder Seite gleich, ab 901 px): schmal (Spalte `--r-breite` 60 px, nur Symbole,
  Namen als `aria-label`/Tooltip). Mauszeiger (150 ms verzögert) oder Tastaturfokus (`:focus-visible`) setzen `r-auf` an
  `.r-app`: die Leiste wird 208 px (`--r-breite-offen`) breit und liegt über dem Inhalt (Spalte bleibt 60 px, nichts
  springt); Verlassen (300 ms), Escape oder Fokus außerhalb klappen sie ein. Der Pin `#r-pin` (`aria-pressed`) setzt
  `r-fest`: Spalte 208 px, Inhalt rückt daneben. Gespeichert am Konto (`leiste: 'fest' | ''`, Aktion `theme_save`, im
  Status `user.leiste`), damit die Wahl auf jedem Host gilt (eigener Browserspeicher je Subdomain, GR-108); ohne `csrf`
  gilt sie nur auf der Seite. Im Menü am Handy entfällt der Pin. `schmal`/`data-rahmen-schmal` sind seitdem ohne
  Wirkung (werden übergangen).
- **„Start“** (gemeinsamer Knopf `.stafl-zurueck`, Beschriftung „Start“) bleibt im Kopf jeder Modulseite; im Rahmen ruhig mit
  feiner Linie (36 px). Seiten mit dem Seitenkopf `.r-seitenkopf` (Versand, Container-Import) setzen ihn nicht selbst:
  `rahmen.js` (`startKnopf`) stellt ihn vor den Titel und das Symbol der Anwendung (Registersymbol, Farbe über
  `data-symbol`) vor den Namen; Ziel wie der Eintrag „Start“ der Leiste (nicht auf der Startseite). Die Gruppe `einheit`
  vergleicht Lage von „Start“ und Größe des Namens auf allen Modulseiten. Seiten mit eigenem Kopf (`<header>` mit „Start“ und
  Modulname) geben dem Symbol `data-symbol="<Registersymbol>"` (Farbe wie in Seitenleiste und Kachel); Kopfhöhe (40 px) und
  Abstand zur Reiterleiste setzt `rahmen.css`, die Module geben der Leiste keinen eigenen Abstand nach oben.
- **Unter 900 px** setzt `rahmen.js` eine Kopfzeile mit Menüknopf (`#r-menue`, `aria-expanded`) vor den Inhalt; die
  Leiste wird zum Menü (unsichtbar und nicht per Tab erreichbar, solange zu). Escape, Klick daneben oder Tab aus dem
  Menü schließt es; bewegt wird sie nur beim Öffnen/Schließen (`r-bewegung`), nicht beim Wechsel der Fensterbreite.
- **Farben** nur als `--r-*` auf `:root` (Grund, Leiste, Flächen, Text, Linien, Akzent, Zustände, Klebeband, Modulfarben
  `--r-m-<symbol>`), hell und dunkel doppelt definiert wie oben. Diese Werte sind die Grundlage der Designs je Nutzer.
- **Designs je Nutzer** (Stufe 2, Inhaber 07.12.2026): `app/assets/designs.css`, auf jeder Seite mit dem Rahmen als
  **letztes** Stylesheet eingebunden. Zehn Designs: „Standard“ (hell) und „Nacht“ (dunkel) sind der bisherige Stand ohne
  eigenes Attribut; Kontor, Cyber, Düster, Hamburg, Hafen, Kreidetafel, Reconquista und Kontrast setzen
  `<html data-design="…">` und dazu `data-theme` passend zu ihrer Helligkeit (`theme.js`, vor dem ersten Zeichnen aus
  `localStorage` `stafl.design`, nach der Anmeldung vom Konto: `STAFL_THEME.konto`). Gewählt wird im Fenster „Design
  wählen“ (eigene Zeile über dem Fuß der breiten Seitenleiste, `rahmen.js`: `designFenster`), gespeichert mit `theme_save {design,
  theme}` am eigenen Konto. Hell und Dunkel gibt es nur als „Standard“ bzw. „Nacht“ – ohne eigenen Knopf.
  **Hintergrund je Design** (Inhaber 08.12.2026, `designs.css` Abschnitt 4): das Hintergrundbild des `body`, meist fest am
  Bildschirm, hinter allen Flächen – Verläufe (Cyber: Raster mit Lichtschein, Düster: Lichtschein, Kontor: Zeilenlinien, die
  mit dem Inhalt mitlaufen, dazu eine doppelte rote Randlinie am linken Rand der Inhaltsspalte) oder eine eigene
  Strichzeichnung aus `app/assets/designs/*.svg` (Hafen, Hamburg, Reconquista, Kreidetafel); Standard, Nacht und Kontrast
  ohne. In der „Einfachen Darstellung“ bleiben Zeichnungen, Raster und Linien, die weichen Lichtscheine entfallen (keine
  weichen Farbflächen für Remote-Desktop). Text auf dem Seitengrund läuft beim Scrollen über das Motiv, deshalb ist es
  blass: `kontrast.js` misst jeden Text auch gegen die Verläufe des `body` und die gefüllten Flächen der Zeichnung; die
  dünnen Striche begrenzt der Test so, dass der Nebentext (`--r-leise`) auch genau auf einem Strich bei 4,5:1 bleibt,
  selbst über Füllung oder Lichtschein (bewusste Grenzen: farbige Kleinschrift auf einem Strich und die Punkte, an denen
  sich zwei Striche kreuzen, können darunter liegen). In Reconquista sind Mauer und
  Pergament heller als der Grund, dunkle Schrift gewinnt darüber. Eine Zeichnung enthält weder Skript noch fremde
  Adressen und sitzt unten rechts; die Fußzeile einer Seite bekommt dort einen Hof in der Farbe des Grunds. Ein Modul,
  das dem `body` einen eigenen Hintergrund gibt, verliert ihn in Designs mit Motiv – der Test prüft das Motiv auf jeder
  Seite mit dem Rahmen.
  **Lesbarkeit ist geprüft:** Die Testgruppe `designs` misst auf jeder Seite, in jedem Reiter und in jedem Design die
  Schriftfarbe gegen die Fläche dahinter (`tests/e2e/kontrast.js`, mindestens 4,5:1, große Schrift 3:1; auch Feldwerte und
  Platzhalter, auf Verläufen die ungünstigste Farbe, auf dem Seitengrund auch gegen das Motiv des Designs). Neue Farben eines Moduls müssen in hell und dunkel und auf getönten
  Flächen (Kontor, Reconquista) bestehen: Statusfarben als Schrift brauchen Reserve (auf Weiß rund 6:1 statt knapp 4,5:1),
  und weiße Schrift auf einer Farbe, die im Dunkeln hell wird, fällt durch (dann die Kartenfarbe als Schriftfarbe nehmen).
  Platzhalter setzt `app.css` für alle Felder aus der Schriftfarbe des Felds – Module brauchen keine eigene Regel.
  Ein Design ändert drei Dinge, nie Aufbau oder Abläufe:
  1. **Farben**: die `--r-*`; daraus leitet `designs.css` die Grundfarben aus `app.css` (`--bg`, `--text`, `--accent` …)
     und Akzent, Nebentext und Fokus der Module ab (`--crm-akzent`, `--qm-accent` …). Ein Modul braucht dafür keine
     eigene Regel – neue Modulfarben (`--<modul>-akzent`, `-accent`, `-muted`, `-fokus`, `-focus`) in die Ableitung
     aufnehmen (die Testgruppe `designs` meldet fehlende). Weiße Schrift auf einer Akzentfläche: Fläche `--d-akz-weiss`
     bzw. Schrift `--accent-ink` – in dunklen Designs ist der Akzent hell. Zustandsfarben (grün/gelb/rot) kommen
     weiter aus hell bzw. dunkel.
  2. **Schrift**: `--font` (Fließtext) und `--d-kopf` (h1–h3). Dateien in `app/assets/fonts/` (Herkunft und Prüfsummen:
     `HERKUNFT-Designschriften.toml`, Lizenz OFL: `LICENSE-Designschriften.txt`), nie von fremden Servern.
  3. **Form**: nur an gemeinsamen Bausteinen (`.btn`, `.r-karte`, Kacheln der Startseite, `dialog.modal`, Felder).
     `clip-path` nie an Behältern mit Menüs (schneidet sie ab) und nie bei Tastaturfokus.
  Alles steht in `@media screen` – der **Druck bleibt in jedem Design gleich**. Kundenseite und Anmeldeseite laden die
  Datei nicht. Neues Design: Kennung in `theme.js` (`STAFL_DESIGNS`) und `lib/sitzung.php` (`KONTO_DESIGNS`), Farbblock
  in `designs.css` mit beiden Selektoren (Seite und Vorschau) – die Testgruppe `designs` prüft die Übereinstimmung.
- **Feldfarben** (Inhaber 04.12.2026): Hellgrün heißt „hier kann man etwas ändern“ – Eingabefelder, Auswahllisten,
  Textbereiche und Auswahl-Aufklapper in `--r-feld` mit Rand `--r-feld-rand`, im Fokus `--r-feld-rand-aktiv` und
  `--r-feld-fokus`; Häkchen, Auswahlkreise und Schalter „an“ in `--r-feld-akzent` (Grün des Logos `#005221`). Suchfelder
  sind hellgold (`--r-suche`, `--r-suche-rand`, `--r-suche-fokus`; Gold `#aaa274` aufgehellt). Rot (`--r-akzent`) bleibt
  den Hauptknöpfen und Warnungen vorbehalten. Gesperrte und nur lesbare Felder bleiben neutral (`--r-flaeche-2`),
  aufgeklappte Listen (`option`) weiß, Statusfelder behalten ihre Statusfarbe. `rahmen.css` enthält Grundregeln mit
  Gewicht 0 (`:where(body.r) …`) und den Feld-Fokus; Module setzen dieselben Werte in ihren eigenen Feldregeln. Nur am
  Bildschirm (Druck neutral); die Kundenseite (ohne Rahmen) ist nicht betroffen – gemeinsame Regeln in `app.css` nutzen
  die Werte nur mit Rückfallwert (`var(--r-feld, var(--surface))`). Die Anmeldeseite (Keycloak,
  `deploy/anmeldung/theme/stafl/login/resources/css/stafl.css`) übernimmt `--r-feld*` mit denselben Werten (hell und
  dunkel, geprüft von `tests/oidc/test_oidc.py`): Eingabefelder hellgrün, Häkchen und gewählte Kachel grün, „Anmelden“
  bleibt Bordeaux, Fehler rot, das nur lesbare Benutzerfeld neutral.

### „Liquid Glass“

Bis 06.11.2026 nutzten die Mitarbeiterseiten (Eingabebereich, HR, CRM und die übrigen Modulseiten) dieses Muster; im Rahmen „C2“
überschreibt der Abschnitt am Ende jedes Stylesheets die Glas-Werte (siehe oben). Die Regeln bleiben für Seiten ohne Rahmen
(Kundenseite, Anmeldemaske) und als Rückfall erhalten: ruhiger warmer Grund, drei weiche
Farbflächen fest dahinter (`body.adm::before` bzw. `.hr-bg`/`.crm-bg`), Glasflächen mit
`backdrop-filter: blur(…) saturate(…)` und einem deckenden Ersatzwert:

```css
.hr-glas { background: var(--hr-glass); /* … */ backdrop-filter: blur(28px) saturate(180%); }
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) { .hr-glas { background: var(--hr-deckend); } }
@media (prefers-reduced-transparency: reduce) { .hr-glas { background: var(--hr-deckend); backdrop-filter: none; } .hr-bg { display: none; } }
```

Die Angebotsseite (`app/index.html`, `body.kseite`) nutzt dasselbe Muster im Abschnitt „Liquid Glass“ am Ende von
`app.css` (Inhalt und Aufbau wie im Design „Klar“): Tokens `--glas-kopf`, `--glas`, `--glas-leicht`, `--glas-karte`,
`--glas-stark`, `--glas-fenster`, `--aus`, `--feld`, `--zebra`, `--regel`; Grund über `body.kseite::before` mit den Farbflächen des Dashboards (Blaugrau, Bernstein, Salbei – kein Rot); Kopfzeile als
schwebende Kapsel (`.topbar` mit `top: 10px` – klebende Tabellenköpfe daher `--header-h + 18px`), Umschalter als Segment
in einer Glaskapsel, Fleischarten/Filter/Sortierung als Kapseln, Angebotsliste `.al` als Glaskarte (30 px) mit abgerundeten
Zeilen ohne Spaltenlinien, Fenster und Menüs als Glasfenster. Andere Seiten mit `app.css` (Eingabebereich, Dashboard,
Module) tragen die Klasse nicht und bleiben unverändert. Einzelheiten zum Eingabebereich (im Rahmen „C2“: Karten, Leisten und
Fenster 16 px, Hauptknöpfe flach, Fenster ohne Unschärfe; klebende Leisten deckend): [Architektur → Browser](../architektur.md#browser-appassets).

### Symbole

Jede Seite enthält am Ende von `<body>` ein eigenes SVG-Sprite (`<svg width="0" height="0" style="position:absolute"
aria-hidden="true">` mit `<symbol id="i-…" viewBox="0 0 24 24">`). Verwendet wird es über `icon()`:

```js
const icon = (n, cls = '') => `<svg class="i ${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
```

Ein neues Symbol muss **in jeder Seite** ergänzt werden, die es nutzt – es gibt keine gemeinsame Sprite-Datei. Symbole
sind Linien (`stroke: currentColor`), Füllung nur ausdrücklich (`<g fill="currentColor">`). Das Dashboard bildet
Registersymbole (`icon` in `regeln/module.toml`) über `ICON` in `dashboard.js` auf eigene Symbole ab; unbekannte werden
`grid`.

### Schrift, Breakpoints, Barrierefreiheit

- Schrift Geist / Geist Mono lokal aus `app/assets/fonts/` (`--font`, `--mono`); keine fremden Server.
- Mobil wird mit **390 px** geprüft (Definition of Done), Dashboard und Kundenseite zusätzlich bis 360 px. Häufigste
  Grenzen in den Stylesheets: 560, 640 und 860 px (die Suche der Kundenseite steht bis 1240 px in einer eigenen Zeile); im
  Eingabebereich zusätzlich 900 px (Fingerbedienung, `pointer: coarse`: Bedienelemente ≥ 36 px) und 1600 px (Kopfzeile). Bei Fingerbedienung gilt überall (`app.css`):
  Kästchen `.check`/`.opt` 20 px in einer mindestens 36 px hohen Zeile. Nie waagerechtes Scrollen der Seite – breite
  Tabellen scrollen in ihrer Karte; Auswahlfelder, deren Text sonst abgeschnitten würde, bekommen auf schmalen
  Bildschirmen eine eigene Zeile (Sortierung der Kundenseite ≤ 480 px).
- **Die Schrift der Seitenleiste gehört dem Rahmen** (Vorgabe des Inhabers 16. und 19.11.2026: hell immer schwarz): Die
  Körperklasse eines Moduls (`body.ci`, `body.qm` …) umschließt auch die Seitenleiste und die Suche. Eine Linkfarbe für das
  ganze Modul (`.modul a { color: … }`) färbt deshalb deren Einträge mit. Linkfarben eines Moduls gelten nur im eigenen
  Inhalt (z. B. `.ci-main a`, `.ci dialog.modal a`). Zusätzlich setzt `rahmen.css` die Farbe der Einträge und der Treffer
  der Suche mit `!important` (`.r-leiste a.r-eintrag`, `.r-palette a.r-palette-treffer`) – ohne es gewinnt jede
  Modulregel mit genug Selektoren. Die Gruppen `qs` und `containerimport` prüfen die Farbe der Einträge und der Treffer.
- **Fingerbedienung auf allen Seiten im Rahmen** (`rahmen.css`, Prüfung am Handy 10.11.2026): Eingabefelder, Auswahlen
  und Textfelder haben bei `pointer: coarse` mindestens 16 px Schrift (sonst zoomt iOS beim Antippen hinein; Kundenseite
  ebenso in `app.css`), `.btn.sm` ist 36 px hoch. Module ergänzen eigene kleine Knöpfe (Chips, Segmente, Sortierköpfe,
  Namen-Links, Telefonnummern, `summary`) in ihrem Stylesheet auf ≥ 32–36 px, Kästchen auf 20 px; kleine Verweise in einer
  Zeile bekommen Polster nach außen (`padding-block: var(--r-tipp-polster)` mit gleich großem negativem Rand – die Zeile bleibt
  gleich hoch). Die Gruppe `einheit` misst Tippflächen (≥ 32 px) und Kästchen (≥ 20 px) in jedem Reiter. Kennzahlen-Beschriftungen am Handy ≥ 11 px,
  Fußnoten ≥ 11,5 px. In Karten-Tabellen (`tr` als Raster) laufen Hinweiszeilen mit `colspan` über die ganze Breite
  (`td[colspan] { grid-column: 1 / -1 }`).
  Texte nennen keine Richtung („links“, „rechts“), die am Handy nicht stimmt – stattdessen „aus der Liste“.
- Kontrast ≥ 4,5:1 hell und dunkel (u. a. Gruppen `design`, `sidenav`, `dashboard` messen das).
- Fokus: `:focus-visible { outline: none; box-shadow: var(--focus); }` aus `app.css`; Modulseiten mit eigenem
  `--…-fokus`. Fokus nie ersatzlos entfernen.
- `aria`: Symbole `aria-hidden="true"`, reine Symbolknöpfe mit `aria-label` (und `title`), Tabs mit `role="tab"`,
  `aria-selected`, `aria-controls`; Statusmeldungen `role="status"`/`aria-live`, Fehler `role="alert"`; versteckte
  Beschriftungen mit `.sr-only`. Kundenseite mit Sprunglink `.skip`.
- `prefers-reduced-motion`: keine Übergänge (Dashboard); `prefers-reduced-transparency`: deckend (siehe oben).

### Content-Security-Policy und Einbindung

Caddy setzt auf allen Hosts `script-src 'self'` (ohne `'unsafe-inline'`), `connect-src 'self'`, `font-src 'self' data:`,
`img-src 'self' data: blob:`; Stile dürfen inline sein (`style-src 'self' 'unsafe-inline'`). Daraus folgt:

- **Keine Inline-Skripte**, keine `onclick="…"`-Attribute, kein `javascript:`-Link. Ereignisse mit `addEventListener`,
  bevorzugt als Delegation über `data-*` (`data-act`, `data-close`, `data-v`).
- Keine Skripte, Schriften oder Daten von fremden Servern; Bibliotheken liegen unter `app/assets/vendor/`.
- **Herkunftsanker jeder Fremddatei:** `app/assets/vendor/HERKUNFT.toml` nennt je Datei Name, Fassung, Bezugsquelle (Adresse des
  offiziellen Pakets) und `sha256`. Die Dateiprüfung (Sicherheit → Dateiprüfung, Abschnitt Komponenten) nimmt Name und Fassung von
  dort – das frühere Fassungsmuster im Dateikopf ist nur noch Rückfall für Dateien ohne Eintrag und riet für pdf.js „2.0“ aus dem
  Lizenztext. `python3 werkzeuge/regeln.py pruefen` verlangt für jede Datei unter `app/assets/vendor/` einen Eintrag und vergleicht
  die Prüfsumme. Neue Bibliothek: Datei ablegen, Eintrag ergänzen (`sha256sum`). Offen bleibt `sha256_quelle` – den Abgleich gegen
  das veröffentlichte Paket trägt der Inhaber nach (braucht Netzzugang).
- **Einzige Ausnahme: Kartenbilder im Container-Import** (Entscheidung des Inhabers 18.11.2026). Nur für
  `container-import.dashboard-stafl.de` ergänzt das `Caddyfile` über die Zuordnung `csp_karten` drei Adressen in `img-src`
  und `connect-src` (nie in `script-src`): `tiles.maps.eox.at` (Satellitenbild), `ies-ows.jrc.ec.europa.eu` (Wald 2020 der
  EU-Kommission), `tiles.globalforestwatch.org` (Waldverlust). `app/module/containerimport/eudr-karte.js` übergibt sie der
  Detailkarte als `raster: [{ id, kacheln, maxzoom, deckkraft, quelle, sichtbar }]`; `karte.zeige(id, an)` schaltet Ebenen,
  `'grund'` die Linien und Beschriftungen der Kartendatei. Vor dem Zeichnen prüft die Seite jeden Dienst einzeln
  (`pruefeDienste`, acht Sekunden Frist, alle zugleich): die Karte zeigt die Ebenen, deren Dienst antwortet; ein Ausfall
  wird nicht gemerkt, die nächste Karte prüft neu. Auf Hosts ohne die Freigabe bleibt es bei der Karte ohne Bilder.
  Karten, deren Element nicht mehr auf der Seite ist, baut `zeichnen()` ab (der Browser hält nur rund 16 WebGL-Karten). Abrufe gehen ohne Cookies und ohne
  Referer hinaus; die Dienste sehen die Adresse des Betrachters, die Herkunft `container-import.dashboard-stafl.de` und den
  Kartenausschnitt. Neue Adresse: in `eudr-karte.js` und im `Caddyfile` eintragen – `tests/deploy/test_dashboard_domains.py`
  prüft, dass beide übereinstimmen und kein anderer Host fremde Adressen zulässt. Tests rufen die Dienste nie ab
  (`tests/e2e/test_containerimport.py`, `kartendienste()`); Ansicht mit echten Diensten von Hand:
  `WA_KARTE_ECHT=1 python3 tests/run_e2e.py containerimport` (Bildschirmfotos `containerimport-karte-echt-*.png`).
  **Bildauswertung** (`eudr-auswertung.js`, `EUDR_KARTE.auswerten(geometrie)`): zählt Wald 2020 und Waldverlust seit 2021
  in einer Fläche auf dem Raster der Zoomstufe 12 (512 Punkte je Kachel), je Zeile mit der wahren Punktfläche gewichtet.
  Braucht nur den Walddienst und den Waldverlust, nicht das Satellitenbild. „Übernehmen“ schlägt ab 0,5 ha Verlust auf Wald
  von 2020 „Befund“ vor und füllt nur dann das Feld „Baumverlust“ – der Server wertet dort jede Zahl über 0 als kritisch.
  Der Test prüft mit bekannten Mustern und gegen die Flächenrechnung des Servers; der Lauf mit `WA_KARTE_ECHT=1` schreibt
  zusätzlich das Ergebnis einer Probefläche ins Protokoll (zum Nachrechnen bei geänderten Diensten).
  **Container und Farmer** (Entscheidung des Inhabers 19.11.2026): die Seite sagt „Container“ und „Farmer“, Code, Aktionen
  und Daten sagen weiter `sendung` und `betrieb` (bestehende Daten, GR-006) – beim Lesen des Codes also übersetzen. Der
  Container trägt Partie-, Akten- und Containernummer, Stand und Lieferant. Den Lieferanten wählt man über ein Feld mit
  Vorschlagsliste (`feld(…, { liste })`, `lieferantText`, `lieferantWahl`): nur ein genau gewählter Vorschlag verknüpft mit
  den Stammdaten (`lieferantNr`), alles andere bleibt freier Text. Der Server frischt den Namen bei jedem Speichern vor dem
  Abschluss aus den Stammdaten auf (`eudr_lieferant`). Die Stammdaten kommen nur mit `containerimport_start` (nicht in
  jeder Antwort). Was nach dem Abschluss der Bewertung änderbar bleibt, steht an einer Stelle: `eudr_sendung_laufend`.
  Einträgen von vorher fehlende Felder ergänzt `eudr_sendungen()` beim Lesen (`EUDR_SENDUNG_VORGABEN`). Felder in Fenstern
  haben keine Kennung (`id`) – mehrere Fenster haben Felder gleichen Namens; ansprechen über `#dlg-… [name=…]`.
  **Schlachthöfe** (Stammdaten unter dem Lieferanten, Entscheidung des Inhabers 19.11.2026): eigene Dateien
  `schlachthoefe.js` und `app/api/module/containerimport/schlachthoefe.php`, damit `containerimport.js` und `eudr.php` nicht
  weiter wachsen. Weitere Dateien des Moduls nutzen die Brücke `window.STAFL_CI` (wie `STAFL_QS`): `containerimport.js` lädt
  zuerst und stellt Hilfen und Zustand bereit, die Datei trägt ihre Ansicht in `STAFL_CI.sichten` ein und hängt ihre eigenen
  Ereignisse an; gestartet wird erst mit `DOMContentLoaded`. Neue Ansichten folgen diesem Muster. Speichern geht
  über `api()` der Brücke: Bis zur Antwort sind die Felder des offenen Fensters gesperrt (`inert`), denn danach baut es sich neu auf;
  Abfragen im Hintergrund geben `sperre = false` mit. Die Regel „gleicher
  Lieferant“ (Nummer der Stammdaten, sonst Name) steht als Schlüssel auf dem Server (`ci_lieferant_schluessel`) und zum
  Filtern der Auswahl in `containerimport.js` (`lieferantSchluessel`) – beide zusammen ändern. Den Namen des Schlachthofs
  löst `eudr_sendung_sicht` für Container mit offener Bewertung beim Lesen auf; festgeschrieben wird er beim Abschluss
  (GR-106). Was sich nach dem Abschluss noch einmal nachtragen lässt, steht in `eudr_sendung_nachtrag`.
  **Farmer je Container** (Auftrag des Inhabers 19.11.2026): Der Server gibt jedem Farmer die eigene Nummer `farmerNr`
  (F-0001, Stelle in der Liste, nicht gespeichert) und jedem Container `farmerPruefung` (gesamt, in Ordnung, ohne Unterlagen,
  je Thema der Bewertung die Zahl der Farmer je Stufe `kritisch`/`offen`, Ampel) und `offeneNummern` (Nummern aus den Papieren
  ohne Farmer); `containerimport_start` liefert zusätzlich `offeneNummern` aller Container für die Gesamtübersicht (ohne
  Nummern, zu denen es inzwischen einen Farmer gibt). Serverseitig steht das alles in
  `app/api/module/containerimport/farmer.php`. Im Fenster „Container“ zeichnet `farmerListe` die
  zugeordneten Farmer und vermerkten Nummern als Kontrollkästchen (`betriebe`, `offeneNummern`); „Nummern prüfen“ fragt
  `containerimport_eudr_nummern` (speichert nichts, Regel `ci_nummern_aufloesen`), „Übernehmen“ ändert nur das Fenster,
  gespeichert wird mit dem Container – der Server löst die Nummern dabei erneut auf. Überschriften und Listen nennen den
  Container über `titel(s)` („Akte … · Partie …“, Teile aus `titelTeile(s)`, Brücke `STAFL_CI.titel`); `s.name` bleibt die Partienummer (Dateiname
  des Exports, Protokoll).
  **Reiter „Tracking“** (Auftrag des Inhabers 19.11.2026): `tracking.js` und `app/api/module/containerimport/tracking.php`.
  Die Reiter stehen in `index.html` (`data-reiter`), ihre Inhalte in Bereichen (`data-bereich`); `containerimport.js` schaltet
  in `zeichnen()` um und ruft die Zeichenfunktion des gewählten Reiters aus `REITER` (EUDR: `eudrZeichnen`; weitere tragen
  sich über `STAFL_CI.reiter` ein) – gezeichnet wird nur der sichtbare Bereich. Suchfelder kommen aus `suchfeld(…,
  schluessel, id)`; ein Hörer für alle merkt den Text in `S.suche[schluessel]` und behält den Fokus. Stand und
  Containernummer prüft für alle Schreiber `ci_reise`. Die Angaben des Trackings sind Felder am Container (`CI_TRACKING_VORGABEN`); gespeichert wird
  über `containerimport_tracking_save`, das nur diese Felder, den Stand und die Containernummer anfasst – auch nach dem
  Abschluss der Bewertung. Die Reedereien mit ihren Verweisen stehen an einer Stelle (`CI_REEDEREIEN`). Erste Stufe: die
  Seite ruft keinen fremden Dienst ab; der Verweis ist ein gewöhnlicher Link in ein neues Fenster.
  **Ankunft in Hamburg** (zweite Stufe des Trackings, Zustimmung des Inhabers 19.11.2026): `hafen.php` ruft die öffentliche
  Liste „Expected vessels“ von Hafen Hamburg ab (nur der Server, nie der Browser; höchstens alle zwei Stunden und nur bei
  Bedarf), liest je Schiff Ankunft, Liegeplatz und Terminal (`ci_hafen_hh_lesen`: Überschrift `<h3>Datum | Liegeplatz,
  Terminal</h3>` und `<h2>Name</h2>`) und legt sie mit Abrufzeit in `containerimport-hafenmeldungen` ab. Abgerufenes steht
  nie in den Feldern des Containers: `ci_hafen_sicht` stellt es beim Lesen über den Schiffsnamen dazu (`hafen` im Stand) –
  nur Containern mit Zielhafen Hamburg (`ci_hafen_hh_betrifft`), und nur bis zwölf Stunden nach der gemeldeten Ankunft.
  `tracking.js` bittet beim ersten Zeichnen, nach „Stand neu laden“, nach dem Speichern des Trackings und sonst frühestens
  alle 15 Minuten im Hintergrund um Auffrischen; `containerimport_tracking_hafen` liefert
  dafür nur die Meldungen, nie den ganzen Stand. Der Abruf läuft nie unter der Speichersperre (`ci_hafen_auffrischen`:
  prüfen und vormerken unter Sperre, abrufen ohne, Ergebnis unter Sperre ablegen) – im SQLite-Speicher stünde sonst jedes
  Speichern, solange der Hafen langsam antwortet. Die Vormerkung steht im eigenen Feld `versuch`: Ein Abruf, der mitten drin
  abbricht (Neustart), gilt nach zwei Minuten als gescheitert, die Frist zählt nur ab einem beendeten Abruf. Vollständig ist
  eine Antwort erst mit der angekündigten Länge (`Content-Length`). Ändert die Seite des Hafens ihren Aufbau, meldet die Oberfläche „ließ sich
  nicht lesen“ – dann `ci_hafen_hh_lesen` und die Vorlage `tests/fixtures/containerimport/hafen-hamburg.html` anpassen.
  In Tests zeigt `WA_HAFEN_HH_URL` auf einen Nachbau (Gruppe `containerimport_hafen`) und in allen anderen Gruppen auf einen
  geschlossenen Port (`tests/run_e2e.py`) – kein Test ruft den echten Hafen ab. Eine zweite Quelle (z. B. Rotterdam)
  bekommt eigene Funktionen `ci_hafen_<kürzel>_…` (Adresse, Lesen, Abrufen, Betrifft); Frist und Sperrablauf sind schon
  unabhängig von Hamburg, Dokument und Sicht tragen heute genau eine Quelle. Neu zeichnen nach einer Antwort im Hintergrund
  immer über `fokusBehalten` aus der Brücke `window.STAFL_CI` (Fokus geht an das Element mit derselben `id` zurück).
  **Dokumente je Container** (Auftrag des Inhabers 20.11.2026): `dokumente.js` und `dokumente.css`, Server
  `app/api/module/containerimport/dokumente.php` (Regeln und GoBD: Kapitel Daten, Inbetriebnahme Abschnitt 14). Eingehängt über
  zwei Haken der Brücke (Listen, jede Datei hängt ihre Funktion mit `push` an): `STAFL_CI.haken.zeile` (Zähler in der Liste der Container) und `STAFL_CI.haken.fenster` (füllt
  `#sendung-dokumente` im Fenster „Container“, lädt die Dateien mit `containerimport_dokumente`). Der Bereich liegt im Formular
  des Containers: keine Felder mit `name`, nur Knöpfe vom Typ `button`, die Eingabetaste im Feld „Grund“ wird abgefangen.
  Hochladen in Teilen zu 2 MB nacheinander mit Fortschritt über `STAFL_CI.teileHochladen(action, datei, felder, beiTeil, sperre)`
  (dieselbe Schleife wie die Originale im QM-System; beendete Sitzung → Anmeldung); die Prüfsumme rechnet der Browser vorher
  (`STAFL_CI.hex`; Doppelte erkennt er schon vor dem Hochladen, der Server ein zweites Mal). Mini-Vorschau: erste Seite einer PDF
  mit pdf.js (`STAFL_CI.pdfjs()`) bzw. ein Bild (.jpg, .png) verkleinert über eine Blob-Adresse, nur für sichtbare Kacheln
  (`IntersectionObserver`) und nacheinander, aus dem Inhalt der Aktion `containerimport_dokument`; gezeichnete Miniaturen
  bleiben für die Sitzung im Speicher. Eigene Daten nur im Zustand `D` von `dokumente.js` (S.d bleibt der Stand der Seite);
  jede Antwort läuft durch `nachAktion` (Liste und Bereich neu zeichnen). Die Zuordnungstabelle des Vorschlags prüft die
  Gruppe `containerimport_dokumente` in Python gegen die Regeln aus `containerimport_start`.
  **Whisp-Abfrage** (Knopf „In Whisp prüfen“ im Fenster „Farmer“): Anders als die Karte ruft hier der **Server** den
  fremden Dienst ab (`app/api/module/containerimport/whisp.php`, Aktion `containerimport_eudr_whisp`) – der Schlüssel
  `WHISP_API_KEY` darf nie in den Browser. Hinaus geht nur der Umriss; die Seite fragt alle drei Sekunden nach, bis Whisp
  fertig ist. `eudr-whisp.js` (`EUDR_WHISP.deuten`) macht aus den Eigenschaften einen Vorschlag; `vorschlagNehmen` in
  `containerimport.js` füllt das Formular – für Bildauswertung und Whisp gleich. Gespeichert wird nichts. Für Rinder gibt
  Whisp noch kein eigenes Risiko aus; kommt die Spalte `risk_cattle`, hat sie in `deuten` schon Vorrang. `deuten` ist
  vorsichtig: „ohne Befund“ nur ohne merkliche Störung nach 2020, bei unerwartetem Format kein Vorschlag – dann wird die
  Auswahl „Ergebnis“ leer und `pruefungEintragen` verlangt eine Wahl. Die Vorgangsnummer geht per POST statt in die Adresse
  (mit ihr lässt sich das Ergebnis bei Whisp ohne Anmeldung abrufen); deshalb der Schalter `sperre` in `api()`. Tests: Gruppe
  `containerimport_whisp` mit nachgebautem Dienst; gegen das echte Whisp lässt sich nur mit Schlüssel prüfen.
  **VISEC Carne** (Argentinien, Bereich „Tiere laut VISEC“ im Fenster „Container“): `visec.js` hängt sich an den Haken
  `fenster` (wie `dokumente.js`: die Haken sind Listen, jede Datei hängt ihre Funktion an) und zeichnet in `#sendung-visec`.
  Das Feld `visecDte` liegt im Formular des Containers und wird mit ihm gespeichert (fehlt es, sendet `api()` es nicht, und
  der Server behält die gespeicherten Nummern). Die Einstufung je DTE (`stand`: nie, fehler, kritisch, offen, ok) liefert
  der Server; `visec.js` übersetzt sie nur in Marken.
  „Speichern und bei VISEC abfragen“ nutzt `sendungSpeichern` und `sendungOeffnen` der Brücke: erst speichern, dann
  `containerimport_visec_abfragen`, dann das Fenster neu öffnen (Profil mit dem Kriterium). Der Server ruft VISEC ab
  (`app/api/module/containerimport/visec.php`), der Token `VISEC_API_TOKEN` kommt nie in den Browser; die Antworten liegen
  je Container und DTE im Dokument `containerimport-visec` und stehen als `visec` am Container im Stand. Tests: Gruppe
  `containerimport_visec` mit nachgebautem Dienst.
  **Alle Farmer auf einmal** (Reiter „Prüfung“, Auftrag des Inhabers 16.12.2026): `eudr-alle.js` hängt sich an den Haken
  `pruefung` (`gpZeigen` ruft ihn beim Zeigen des Reiters, nach jeder Prüfung und beim Wechsel des Farmers) und zeichnet in
  `#sendung-alle`. LandMark läuft von selbst für Farmer mit `bewertung.landrechte === 'offen'`, Whisp nur auf Knopfdruck
  (`STAFL_CI.whispAbfragen` und `whispDeuten` – dieselben Funktionen wie „In Whisp prüfen“), wenige
  Anfragen zugleich (`GLEICHZEITIG`: LandMark 1, Whisp 2; Abbruch bei 429/503 von `containerimport_eudr_whisp`). Ergebnisse liegen nur im Browser (`lauf`, je Container) und gelten nur für die `flaecheKennung`, an der
  sie entstanden sind. „Alle eindeutigen Vorschläge übernehmen“ schickt sie nach Bestätigung als `liste` an
  `containerimport_eudr_gegenpruefung` (je Aufruf höchstens 200, alle oder keine, jede mit `flaeche`; 409, wenn ein Umriss inzwischen ein anderer ist).
  **Gültigkeit** entscheidet nur der Server: `eudr_pruefungen` vermerkt je Entwarnung `ungueltig` ('alt' = älter als
  `EUDR_PRUEFUNG_MONATE`, 'flaeche' = anderer Umriss als beim Eintragen; ein Befund – `eudr_pruefung_befund` – nie),
  `eudr_pruefungen_aktuell` nimmt je Portal die jüngste und nur, wenn sie gilt, und daraus rechnet `eudr_betrieb_bewertung`. Die Oberfläche liest `bewertung` und `pruefungenAktuell`, nie selbst das Datum.
  Den Datenstand von LandMark meldet `ci_landmark_stand()['alt']` (älter als `LM_ALT_MONATE`); die Seite zeigt dann
  `landmarkAltHtml`. Tests: Gruppen `containerimport_landmark` (Gültigkeit, Sammeleintrag, Kasten, alter Datenstand) und
  `containerimport_whisp` (Whisp für alle, Übernahme), Unit-Test `tests/unit/test_landmark.py` (`ci_landmark_alt`).
  **Sorgfaltserklärung an TRACES** (Auftrag des Inhabers 16.12.2026, Bereich unter den Feldern der Sorgfaltserklärung im
  Reiter „Daten“): `traces.js` hängt sich an den Haken `fenster` und zeichnet in `#sendung-traces` (Platzhalter in
  `containerimport.js`). Den Stand der Einrichtung (`eingerichtet`, `umgebung`, `echo`, Auswahl `hs` der Zolltarifnummern)
  liefert `containerimport_start` als `traces`; die Auswahl hängt `containerimport.js` als `<datalist id="ci-hs">` an das Feld
  „Zolltarifnummer“. Übermitteln speichert zuerst (`sendungSpeichern`), dann `containerimport_traces_einreichen` – gesendet
  wird der gespeicherte Stand; steht im Feld „Referenznummer“ schon eine Nummer von Hand, weist die Bestätigung darauf hin
  und bietet kein Übermitteln an. „Status bei TRACES abrufen“ öffnet das Fenster nicht neu (andere Eingaben bleiben): `zeigen`
  zeichnet nur den Bereich und setzt – nur in der Produktion – die Nummern in die Felder `d_referenz`, `d_verifikation` (Feld
  `ddsVerifikation` des Containers) und `d_datum`, die danach gesperrt sind (`nummerVonTraces` der Brücke, wie
  `ci_traces_nummer_vergeben` auf dem Server). Nummern der Testumgebung stehen nur im Bereich, als Test gekennzeichnet. Ein
  Vorgang der Testumgebung blockiert die Produktion nicht, einer der Produktion jede Umgebung; ein Vorgang der anderen Umgebung hat keinen Knopf „Status abrufen“. Alles, was hinausgeht, baut der Server
  (`app/api/module/containerimport/traces.php`, Aktionen in `app/api/aktionen/containerimport_traces.php`); Zugangsdaten
  kommen nie in den Browser. Tests: Gruppe `containerimport_traces` mit nachgebautem SOAP-Dienst.
  **Reiter „Kalkulation“** (Auftrag des Inhabers 20.11.2026): `kalkulation.js`/`kalkulation.css`, Aktionen in eigener Datei
  `app/api/aktionen/containerimport_kalkulation.php` (eingebunden am Ende von `aktionen/containerimport.php`), Regeln in
  `app/api/module/containerimport/kalkulation.php`. Gerechnet wird nur auf dem Server: `ci_kalkulation_rechnen(eingabe, saetze)`
  ist eine reine Funktion ohne Speicher (Unit-Test `tests/unit/test_ci_kalkulation.py` über `tests/unit/ci_kalkulation.php`),
  zerlegt in benannte Schritte (Sätze anwenden, prüfen, Kosten, Position, Auswertung; Zollformel nur in `ci_kalk_zoll_kg`,
  Drittlandssatz nur über `ci_kalk_drittland_satz`). Unmögliche Kombinationen (Hilton/Mercosur-Kontingent für ein anderes
  Land, Mercosur-Kontingent vor dem Start, „EU-Ursprung“ für ein Nicht-EU-Land) sind Fehler, keine Warnung;
  die Seite schickt bei jeder Eingabe die Felder an `containerimport_kalkulation_rechnen` (speichert nichts) und zeigt die
  Antwort. Grenze ist `ci_kalkulation_eingabe`: unlesbare Werte → 422; Unvollständiges (Kurs, Gewicht, KN-Code, Vermerk)
  bleibt speicherbar und erscheint als Prüfhinweis der Stufe `fehler` – dann liefert das Ergebnis keine Zahlen
  (`vollstaendig: false`) und lässt sich nicht festschreiben. Hinweise haben immer die Form `{stufe, text, pos}`. Zahlen
  nimmt der Server auch als deutschen Text („1.234,5“, gemeinsame Lese-Hilfe `zahl_text_de` in `lib/kern.php`); ein einzelner Punkt vor drei
  Ziffern, der über die Grenze des Feldes führt („9.875“ als Preis), wird mit eigener Meldung abgelehnt. Zinstage nur ganz.
  Beim Überschreiben eines Satzes heißt ein leeres Feld „Vorgabe“. Die Seite zeigt getippten Text unverändert (`zt` wandelt
  nur echte Zahlen); was sie zeigt, entscheidet `ansicht()` ('neu' | 'entwurf' | 'endgueltig' | 'aelter'). Zollsätze nur in `CI_KALK_SAETZE` (Quelle,
  gültig ab), Zollregime in `CI_KALK_REGIME`, KN-Codes mit Drittlandszoll in `CI_KALK_KN` – Schlüssel nie umbenennen
  (gespeichert, GR-006). Fassungen: `ci_kalk_speichern` (Entwurf ändern; nach „endgültig“ nur neue Fassung mit Grund),
  `ci_kalk_festschreiben` (speichert die geprüfte Eingabe und `ergebnis` mit den wirksamen Sätzen in `ergebnis.saetze` an der
  Fassung, unter `endgueltig` nur wer/wann und den Container, GR-106), `ci_kalk_sicht` (Entwurf frisch gerechnet, endgültige
  Fassung nie neu gerechnet). Druck: ein eigener Block `<div class="kk-druck">` in `#ci-druck` mit benannter Seite
  `@page kalkulation` (A4 quer), bei `beforeprint` im Reiter frisch erzeugt und nach `afterprint` geleert – der EUDR-Druck
  ersetzt den Inhalt und bleibt hochkant. `#ci-druck` braucht im Druck `body.ci > #ci-druck.ci-druck` mit `!important`,
  weil `app.css` beim Drucken alles außer `#print-root` ausblendet. CSV baut der Browser aus der vom Server geprüften Eingabe
  und dem Ergebnis (Semikolon, Dezimalkomma ohne Tausenderpunkt, BOM, erste Zeile mit Stand und „mit ungespeicherten
  Änderungen“, Texte gegen Formeln geschützt wie in `controlling/umsatz-auswertung.js`); Datei über `STAFL_CI.herunterladen`.
  **Geodaten-Katalog** (Auftrag des Inhabers 20.11.2026): `eudr-geodaten.js` trägt die Ansicht `geodaten` über die Brücke
  ein und liest den Katalog einmal je Seite über `containerimport_eudr_geodaten` (nur lesen, Recht „EUDR ansehen“). Die
  Daten liegen als `app/api/module/containerimport/geodatenkatalog.json` neben dem Lizenztext (im Webroot, also auch ohne
  Anmeldung abrufbar – nur öffentliche Metadaten hineinschreiben); geschrieben wird die Datei
  nur von `werkzeuge/eudr_geodatenkatalog.py` (Spaltenprüfung, Abbruch bei neuem Aufbau). Verweise baut
  `EUDR_GEODATEN.verweis('FNF01')` (Knopf mit `data-geodaten`, ein Hörer öffnet `#dlg-geodaten`, auch über dem Fenster
  „Farmer“); `EUDR_GEODATEN.beleg(ids)` liefert Katalog, Thema, Fassung und Kennungen für die Bemerkung der Gegenprüfung.
  Whisp-Felder ordnet die Tabelle `KATALOG` in `eudr-whisp.js` zu (`EUDR_WHISP.katalog`, nur eindeutige Produkte);
  `deuten(…, quellen)` hängt den Beleg immer vollständig an und kürzt davor (höchstens 500 Zeichen). Alle Katalogtexte
  sind Fremddaten: maskieren, Verweise nur mit `http(s)`, `rel="noopener noreferrer"`. Tests: Gruppe
  `containerimport_geodaten` (Oberfläche mit erfundenem Katalog `tests/fixtures/containerimport/geodatenkatalog/katalog-test.json`,
  an der echten Datei nur der Aufbau), Unit-Test `tests/unit/test_eudr_geodatenkatalog.py`.
  **Auswertung und Partie im Bestand** (Auftrag des Inhabers 16.12.2026): `auswertung.js` (nicht verwechseln mit der
  Bildauswertung `eudr-auswertung.js`) trägt die Ansicht `auswertung` über die Brücke ein (Chip in `eudrZeichnen`) und hängt
  sich an den Haken `fenster` (Bereich `#sendung-bestand` am Ende von `#st-daten`). Gerechnet wird nur auf dem Server
  (`app/api/module/containerimport/auswertung.php`: `ci_auswertung` aus `eudr_sendung_sicht`/`eudr_sendung_betriebe`, also
  mit dem Schnappschuss abgeschlossener Container); die Seite holt neu bei anderem Filter und sobald `S.d` ein neuer Stand ist
  (Vergleich der Objekte). Klick auf Lieferant/Schlachthof setzt `S.suche.sendungen` und zeichnet über `STAFL_CI.reiter` neu,
  Farmer öffnen über `data-betrieb` (Hörer in `containerimport.js`; der eigene Hörer übergeht Klicks darin). Die Partie im
  Bestand liest der Server über `bestand_partien()` des Moduls Bestand (GR-101) und prüft `bestand.sehen`; 403 zeigt die Seite
  als Hinweis. Tests: Gruppe `containerimport_auswertung`.
- **Zweite Kartendatei „herkunft“** (Südamerika und Neuseeland, `/karte/herkunft.pmtiles`; Laden und Auslieferung: Kapitel Betrieb):
  `STAFLKarte.verfuegbar('herkunft')` und `erstellen(el, { karte: 'herkunft', … })`; Punkte können eine eigene Farbe tragen
  (`farbe: '#rrggbb'`). Genutzt vom Container-Import (`app/module/containerimport/eudr-karte.js`), der ohne die Datei selbst
  als SVG zeichnet. Den Alias der Datei hat nur der Host des Container-Imports (`deploy/anmeldung/apache-oidc.conf`).
- **PDF im Browser lesen:** pdf.js (Mozilla, Apache-2.0, Fassung für ältere Browser) unter `vendor/pdfjs/` – als ES-Modul
  mit Endung `.js`, erst bei Bedarf geladen (`import()`), Worker vom eigenen Host (`GlobalWorkerOptions.workerSrc`),
  `isEvalSupported: false` (passt zu `script-src 'self'`). Bisher nur im Container-Import: Entwaldungsberichte der
  Lieferanten werden im Browser gelesen (`app/module/containerimport/eudr-bericht.js`); das Original geht beim Übernehmen über
  `containerimport_eudr_original` in den Eingang des QM-Systems (Schnittstelle `qs_eingang_hochladen`, Ordner „EUDR/<Lieferant>“).
- **Karten:** `app/assets/detailkarte.js` (`window.STAFLKarte`) – `verfuegbar()` prüft WebGL und `/karte/karte.pmtiles`
  (Range-Anfrage, 206 mit Kopf „PMTiles“), `erstellen(element, { punkte, farbe, beiKlick, beiBewegung, beiLeerklick })` lädt
  MapLibre als ES-Modul (`vendor/maplibre/maplibre-gl.js`, Worker per `setWorkerUrl` vom eigenen Host – passt zu
  `script-src 'self'`, kein `blob:`), pmtiles, Stil und Schriften aus `app/assets/karte/`. Punkte `{ id, lon, lat, n, aus }`
  werden zusammengefasst; Hinweisfelder zeichnet die Seite selbst (Position über `position(lon, lat)`). Gibt es keine
  Kartendatei (E2E mit `php -S`: kein HTTP-Range) oder kein WebGL, bleibt die eigene SVG-Zeichnung. Der Zustand hängt für
  Tests am Element (`element.staflKarte`, `data-karte="laedt"|"bereit"`). Tests warten mit
  `wait_for_selector('#km-detail[data-karte="bereit"]')`, nicht mit `wait_for_function`: die Content-Security-Policy erlaubt
  kein `eval`, mit dem Playwright Bedingungen wiederholt prüft (nur der erste Versuch läuft über die Entwicklerschnittstelle).
  Stil neu erzeugen: `node werkzeuge/karte_stil.mjs <@protomaps/basemaps>`.
  Lage der Kunden in der CRM-Karte: `crm_karte` liefert je Kunde bzw. Interessent `[Breite, Länge, 'h'|'s']` aus dem
  Adressverzeichnis (`lib/adressen.php`); Kunden an derselben Lage bilden einen Punkt (`id` „a<Breite>,<Länge>“), ohne Eintrag
  gilt der PLZ-Mittelpunkt (`plz.json`). Der Hinweis `#km-fuss` nennt die Genauigkeit.
  Nielsen-Gebiete: `nielsen.json` (8 Flächen mit `beschriftung` und `rahmen`), Zuordnung `gebietVon(lon, lat)` im Browser;
  Detailkarte zeigt sie mit `setzeGebiete(sammlung)` (Flächen unter den Beschriftungen der Grundkarte), die eigene Zeichnung als
  SVG-Pfade (`#km-flaechen`). Kartensuche `#km-suche` mit Trefferliste `#km-treffer` (Pfeiltasten, Enter, Escape).
- `fetch` nur zur eigenen `api/` desselben Hosts (GR-109).
- Skripte und Stylesheets **ohne** `?v=` einbinden. Die Nummern setzt der Server beim Einspielen
  (`deploy/bereitstellen.py`); `python3 werkzeuge/asset_versionen.py` prüft Einbindungen, `--zeigen` zeigt das Ergebnis.
- HTML aus Daten immer mit `esc()` bauen (Template-Strings + `innerHTML`); Adressen vom Server vor Verwendung prüfen
  (Muster in `applyRole`: nur `https://…`).

## 6.6 Rezept: neue Ansicht im Eingabebereich

Beispiel: Ansicht `lager` im Bereich Verwaltung, sichtbar mit Recht `lager.sehen`.

1. **Zuständigkeit klären:** `python3 werkzeuge/regeln.py modul <id>`. Neuer Code gehört in ein **eigenes Teilskript**
   des Fachmoduls (bei Modulen mit eigener Seite unter `app/module/<id>/`, Vorbild `verwaltung-hr.js`) – in `admin.js` und
   `admin/index.html` nur die wenigen Zeilen aus Schritt 2–4.
2. **HTML** (`app/admin/index.html`): Tab in die passende Gruppe der Seitenleiste und Container zu den übrigen:
   ```html
   <button role="tab" type="button" id="vt-lager" aria-selected="false" aria-controls="view-lager" hidden><svg class="i" aria-hidden="true"><use href="#i-box"/></svg><span>Lager</span></button>
   …
   <div id="view-lager" hidden></div>
   ```
   Neue Dialoge als Gerüst (`<dialog class="modal" id="dlg-lager" aria-labelledby="lg-title"><div class="dlg" id="lager-body"></div></dialog>`),
   fehlende Symbole ins Sprite, das Skript nach `admin-verwaltung.js` einbinden (ohne `?v=`).
3. **`admin.js`:**
   - `'lager'` in `VIEWS` aufnehmen (Position = Reihenfolge der Tabs; `applyRole` und `setView` erwarten zu jedem
     Eintrag `#vt-lager` **und** `#view-lager`, sonst bricht der Start ab);
   - `VIEW_PERM.lager = 'lager.sehen'` (oder Sonderfall in `viewAllowed`);
   - in `BEREICH_VIEWS['verwaltung.verwaltung']` eintragen – ohne Eintrag erscheint die Ansicht auf keinem Bereichs-Host;
   - gehört sie zur Gruppe „Verwaltung“/„Stammdaten“, in die Liste für `#side-admin` bzw. `#side-stamm` in `applyRole`;
   - in `setView` den Aufruf ergänzen: `if (v === 'lager' && window.WA.views.lager) window.WA.views.lager();`
4. **Teilskript** (`…/admin-lager.js` o. ä.):
   ```js
   (function () {
     'use strict';
     const W = window.WA;
     if (!W) return;
     const { $, api, esc, icon, toast, confirmBox, may } = W;
     async function render() {
       const host = $('#view-lager');
       try {
         const d = await api('lager_liste');
         host.innerHTML = `…${esc(d.titel)}…`;
       } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
     }
     W.views.lager = render;
   })();
   ```
   Schreibende Knöpfe mit `may('lager.bearbeiten')` ausblenden – die Aktion prüft das Recht trotzdem selbst.
   Die neue Datei braucht einen Kopfkommentar, dessen erster Satz sagt, was sie tut (`python3 werkzeuge/doku.py pruefen`);
   danach `python3 werkzeuge/doku.py erzeugen`.
5. **Server und Register** (im selben PR, sonst lehnt die CI ab): Aktionen in `regeln/aktionen/<modul>.toml` und
   `python3 werkzeuge/regeln.py erzeugen`; neues Recht in `regeln/berechtigungen.toml` (Name `<modul>.<recht>`); neue
   Dateien und Testgruppen in `regeln/module.toml`. Änderungen an Rechten sind koordinationspflichtig
   ([multi-agent.md](../plattform/multi-agent.md)).
6. **Tests:** E2E-Gruppe des Moduls um die Ansicht ergänzen (sichtbar/unsichtbar je Rolle und je Bereichs-Host, Aktion
   ohne Recht → 403, 1280 px und 390 px, keine `pageerror`); Vorbild `tests/e2e/test_sidenav.py`
   (`a.on('pageerror', …)`), Muster in [7.3](07-tests.md#73-einen-neuen-test-schreiben). `tests/README.md` nennt neue Gruppen. Danach
   `python3 werkzeuge/regeln.py betroffen --basis origin/main` und die genannten Gruppen in beiden Speicherarten.

### Kurz: neue Modulseite nach dem Muster HR/CRM

1. Modul in `regeln/module.toml` (Oberfläche `intern`, `pfade` u. a. `app/module/<id>/**`, Testgruppe); Aktionen in
   `regeln/aktionen/<id>.toml` mit dieser Oberfläche.
2. `app/module/<id>/index.html`, `<id>.js`, `<id>.css`: `theme.js` im `<head>`, dann `../../assets/app.css` und das eigene
   Stylesheet; `<body class="<id>">`, Hintergrund `<div class="<id>-bg">`, Glas-Kopf, Hinweisbox „Bitte anmelden“,
   Fehlerzeile `role="alert"`, App-Bereich `hidden`, eigenes Sprite, `<script src="<id>.js">` am Ende.
3. `<id>.js` als IIFE mit eigener `api()` und `laden()` wie in 6.4 (Status-Abruf, `reauth_required`, Startaktion),
   Rückweg zum Dashboard wie HR/CRM.
4. `<id>.css` mit eigenen Tokens `--<id>-*` (hell, `prefers-color-scheme`, `data-theme`), Glas mit deckendem Ersatz,
   Prüfung bei 390 px.
5. Eigener Host (Apache-Host mit `WA_OBERFLAECHE=<id>.intern` in `deploy/anmeldung/apache-oidc.conf`, Keycloak-Client,
   Caddy, DNS) ist Betrieb, koordinationspflichtig und braucht die Freigabe des Inhabers; bis dahin bleibt die Adresse
   503-Platzhalter (GR-105). Register, Kachel und Freigabestufen: [09 → Ein neues Modul](09-anleitungen.md#ein-neues-modul-mit-kachel).

Stand: 2026-10-24
