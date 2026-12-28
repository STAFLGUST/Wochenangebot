# Inbetriebnahme: Modul „Hausmeister“ (hausmeister.dashboard-stafl.de)

Stand 28.12.2026. Ablauf für den Tag, an dem der Release mit der Adresse des Moduls eingespielt wird. Diese Anleitung enthält
keine Adressen des Servers und keine Zugangsdaten (`<Server-IP>` ist ein Platzhalter).

**Kennzeichnung:** *getestet* = so ausgeführt und geprüft (lokal bzw. in der CI). *Abgeleitet* = aus Doku und Skripten
hergeleitet, für diese Adresse auf dem Server, bei Hostinger und bei bunny.net nicht ausgeführt.

## 1. Was sich mit dem Release ändert

- Neue Adresse `https://hausmeister.dashboard-stafl.de/` mit dem Modul „Hausmeister“, Eintrag in der Seitenleiste unter „Anwendungen“.
- Zugang hat zuerst **nur der Administrator**. Alle anderen bekommen ihn mit einem der drei Rechte (Abschnitt 4).
- Kein bestehendes Datenformat ändert sich, keine Migration. Für alle anderen Adressen ändert sich nichts; niemand muss mit
  dem Release sofort etwas tun. Hängt ein Schritt, fehlt nur das neue Modul.

## 2. Ablauf

Die Adresse ist neu, der Server braucht dafür ein eigenes Zertifikat. Warum das nicht über bunny.net geht, steht in
[inbetriebnahme-versand.md](inbetriebnahme-versand.md), Abschnitt 3.

| Nr. | Schritt | Wo | Stand |
|---|---|---|---|
| 1 | **bunny:** Zone `stafl-dashboard-2` → Hostnames → `hausmeister.dashboard-stafl.de` hinzufügen. **Vor** jedem DNS-Eintrag, der auf bunny zeigt – sonst könnte die Adresse dort ein fremdes Konto für sich eintragen. Die Zone ist damit voll (Abschnitt 3). | bunny.net | abgeleitet |
| 2 | **DNS:** Eintrag Typ **A**, Name `hausmeister`, Ziel `<Server-IP>`, TTL 300. Besteht schon der CNAME `hausmeister`, ihn vorher löschen (beides zugleich ist ungültig). Sonst nichts an der Zone ändern. Prüfen: `dig +short hausmeister.dashboard-stafl.de` zeigt die Server-Adresse. | Hostinger hPanel → DNS | abgeleitet |
| 3 | **Netzsperre auf „beobachten“**, falls sie „an“ ist – sonst erreicht Let's Encrypt den Server nicht: `cd /opt/wochenangebot && sh deploy/cdn-netzsperre.sh status`, bei „an“: `sh deploy/cdn-netzsperre.sh beobachten`. `CDN_PFLICHT=1` bleibt an. | Server | abgeleitet |
| 4 | **Release freigeben** (`docs/release-freigabe.md`). Caddyfile und Compose-Datei sind geändert, die Container starten einmal neu. | GitHub | Ablauf wie bei jedem Release; für diesen Stand nicht ausgeführt |
| 5 | **Zertifikat prüfen:** `docker compose logs --since 15m caddy \| grep -i hausmeister` → „certificate obtained successfully“. Kommt nach 5 Minuten nichts: Schritte 2 und 3 prüfen, dann `docker compose restart caddy`. | Server | abgeleitet (Caddyfile getestet: `caddy validate` in der CI) |
| 6 | **Anmeldung (Keycloak):** `sh deploy/anmeldung/konten.sh realm-aktualisieren` – erwartet: „angelegt: Client hausmeister“, „erzeugt: OIDC_SECRET_HAUSMEISTER in .env“, „erzeugt: OIDC_CRYPTO_HAUSMEISTER in .env“, am Ende „Realm aktuell (Stand 21 …)“. Danach `docker compose up -d app-mitarbeiter`. Geheimnisse werden nie angezeigt. | Server | getestet nur in der CI (Keycloak-Prüfung) |
| 7 | **DNS umstellen:** A-Eintrag `hausmeister` löschen und sofort als **CNAME** `hausmeister` → `stafl-dashboard-2.b-cdn.net` anlegen (TTL 300). | Hostinger hPanel → DNS | abgeleitet |
| 8 | **bunny:** `hausmeister.dashboard-stafl.de` → **„Activate SSL“**, danach **„Force SSL“**. | bunny.net | abgeleitet |
| 9 | **Prüfen:** `curl -sI https://hausmeister.dashboard-stafl.de/` → `server: BunnyCDN-…` und `stafl-cdn: erkannt`. Im Browser anmelden → Seite „Hausmeister“. Einmal vom Handy eine Aufgabe mit Foto einstellen und wieder zurückziehen. | Browser, Handy | Seite getestet (Testgruppe `hausmeister`), über bunny abgeleitet |
| 10 | **Netzsperre wieder „an“** (nur wenn sie vorher „an“ war): `sh deploy/cdn-netzsperre.sh an`. | Server | abgeleitet |
| 11 | **Orte eintragen** (Knopf „Orte“, ein Ort je Zeile) und **Rechte vergeben** (Abschnitt 4). | Modul, Verwaltung | getestet (Testgruppe `hausmeister`) |

## 3. bunny: Zone voll

Eine Zone fasst zehn Adressen, die eigene `b-cdn.net`-Adresse mitgezählt. Mit `hausmeister` ist `stafl-dashboard-2` nach den
DNS-Einträgen vom 28.12.2026 voll. Für das nächste Modul entweder die nicht mehr genutzte Adresse `test.dashboard-stafl.de` aus der
Zone nehmen (zuerst den DNS-Eintrag löschen, dann den Hostnamen) oder eine dritte Zone mit denselben Einstellungen anlegen
(`docs/bunny-cdn.md`, Abschnitt 1).

## 4. Rechte

Verwaltung → Mitarbeiter → Person → Ausnahme „erlauben“, oder für eine ganze Rolle unter Rollen und Rechte (Bereich
„Hausmeister“). Ein Häkchen genügt, die Rechte bringen den Zugang mit:

| Recht | Für wen | Kann |
|---|---|---|
| Aufgaben für den Hausmeister einstellen | alle, die etwas melden sollen | Aufgaben mit Fotos einstellen, eigene verfolgen, Rückfragen beantworten, wieder öffnen |
| Hausmeister: alle Aufgaben sehen und abarbeiten | Hausmeister, Vertretung | zusätzlich alle Aufgaben sehen, abarbeiten, Vermerke; bekommt bei „Sofort“ eine E-Mail |
| Hausmeister verwalten | z. B. Betriebsleitung | zusätzlich jede Aufgabe ändern oder zurückziehen, Orte pflegen; bekommt ebenfalls die E-Mail bei „Sofort“ |

E-Mails gehen über das interne Postfach (Verwaltung → E-Mail) und nur an Mitarbeiter mit eingetragener E-Mail-Adresse.
Administratoren haben alle Rechte, bekommen die E-Mail bei „Sofort“ aber nur, wenn ihnen das Recht ausdrücklich erlaubt ist.

## 5. Wenn etwas nicht klappt

| Zeichen | Ursache und Abhilfe |
|---|---|
| Schritt 9: „502“ von bunny | Der Server hat für die Adresse noch kein Zertifikat. A-Eintrag wieder setzen (Schritt 2), Schritt 5 abwarten, dann Schritt 7. |
| Schritt 9: Zertifikatsfehler im Browser | bunny-Zertifikat noch nicht fertig (Schritt 8), einige Minuten warten. |
| Anmeldung meldet einen Fehler zum Client | Schritt 6 fehlt oder `docker compose up -d app-mitarbeiter` wurde nicht ausgeführt. |
| Mitarbeiter sieht „Hausmeister“ nicht | Recht fehlt (Abschnitt 4) oder die Seite ist nicht neu geladen. |
| Keine E-Mail bei „Sofort“ | Internes Postfach nicht eingerichtet oder beim Hausmeister keine E-Mail-Adresse hinterlegt. |

## 6. Rückfall

`sh /opt/wochenangebot/deploy/release-zurueck.sh` stellt den Stand vor dem Release wieder her. Aufgaben und Fotos bleiben im Speicher,
der alte Stand zeigt sie nicht an und ändert sie nicht. Stehen bleiben dürfen der Keycloak-Client `hausmeister`, die neuen Zeilen in
`.env` und der Hostname bei bunny. Den DNS-Eintrag als CNAME auf bunny lassen oder löschen – nie als A-Eintrag auf den Server.
Netzsperre nach einem Abbruch wieder „an“ (wenn sie vorher „an“ war).
