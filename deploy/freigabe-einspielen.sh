#!/bin/sh
# Release-Modus: spielt nur einen von Hand freigegebenen Commit ein (GitHub-Workflow „Release“),
# prüft danach die Erreichbarkeit wie ein Besucher und kehrt bei Fehlern automatisch zur Vorversion zurück – auch wenn schon das
# Einspielen scheitert (z. B. docker compose up). Den Stand für den Notfall-Rückfall (.release-vorher) schreibt nur ein erfolgreicher Lauf.
# Maßgeblich ist der neueste erfolgreiche Release-Lauf (nach Startzeit); ein Stand, der älter ist als der aktive, wird nie
# automatisch eingespielt (zurück nur von Hand mit deploy/release-zurueck.sh).
# Wird von aktualisieren.sh aufgerufen, sobald der Release-Modus eingerichtet ist
# (deploy/release-modus-einrichten.sh). Ohne diese Einrichtung ändert sich nichts.
#
# Benötigt in .env (nur für root lesbar):
#   GITHUB_REPO=STAFLGUST/Wochenangebot
#   GITHUB_TOKEN_LESEN=…   fein granularer Token: nur dieses Repository, nur Lesen (Contents, Actions, Metadata)
# Optional:
#   HC_DEPLOY_URL=https://…  Totmannschalter/Benachrichtigung (bei Fehler wird „/fail“ angehängt)
#
# Sicherung vor dem Einspielen mit dem Sicherungsskript des NEUEN Commits (ein Fehler im alten Skript blockiert sonst
# auch das Release mit der Korrektur). Es läuft als deploy/.sichern-release.sh, das Werkzeug der Dateiablage aus demselben
# Commit als deploy/.dateien_sichern-release.py (sichern.sh bevorzugt es); die übrigen Dateien in deploy/ (datenbank.py,
# sicherung-pruefen.*) sind noch im alten Stand.
# Anwendungs-Image (deploy/image): Ist die Ergänzungsdatei der Anmeldung über COMPOSE_FILE in .env aktiv und ändert das
# Release deploy/image/, wird das Image vorab als stafl-app:release-neu gebaut (Code bleibt bis dahin unverändert), erst
# beim Einspielen auf den aktiven Namen umgetaggt; das bisherige Image bleibt als stafl-app:release-vorher für den Rückfall
# (auch für den manuellen Notfall-Rückfall deploy/release-zurueck.sh; nach einem automatischen Rückfall ist es das aktive Image und
# wird verworfen – der Notfall-Rückfall baut dann aus dem Bauplan seines Stands). Nach erfolgreichem Healthcheck werden hängende
# Images ohne Namen entfernt (docker image prune -f).
# Bereitstellung (deploy/bereitstellen.py des eingespielten Stands): nach jedem Codewechsel setzt sie die Versionsnummern
# der Skripte/Stylesheets und erzeugt die Prüfliste der Dateiprüfung aus genau diesem Commit. Fehlt sie oder schlägt sie
# fehl, bleibt die Seite korrekt (Dateien ohne Nummer werden mit Rückfrage geladen); aktualisieren.sh holt sie nach.
#
# Zwei Anwendungs-Container (ADR-007): Mit aktiver Ergänzungsdatei der Anmeldung laufen die Kundenseite („app“) und die
# Mitarbeiter-Hosts („app-mitarbeiter“) getrennt aus demselben Image. Neues Image → beide neu erstellen; nur die Apache-
# Konfiguration der Anmeldung geändert → nur app-mitarbeiter. Die Prüfung nach dem Einspielen fragt dann zusätzlich die
# Mitarbeiter-Hosts ab (dashboard-stafl.de/api/?action=status: ohne Anmeldung 401) – fällt ihr Container aus, geht es zurück.
#
# Für Tests überschreibbar: WA_BASIS, WA_API (GitHub-API), WA_HEALTH_URL, WA_HEALTH_HOST, WA_HEALTH_MA_URL, WA_HEALTH_MA_HOST,
# WA_COMPOSE, WA_DOCKER, WA_SICHERN, WA_PAUSE (alle Pausen, Sekunden)
set -eu
BASIS=${WA_BASIS:-/opt/wochenangebot}
cd "$BASIS"
envwert() { sed -n "s/^$1=//p" "$BASIS/.env" 2>/dev/null | head -1 | tr -d '"'"'"' '; }
REPO=${WA_REPO:-$(envwert GITHUB_REPO)}
TOKEN=$(envwert GITHUB_TOKEN_LESEN)
API=${WA_API:-https://api.github.com}
DOMAIN=$(envwert DOMAIN)
HEALTH_URL=${WA_HEALTH_URL:-https://$DOMAIN}
HEALTH_HOST=${WA_HEALTH_HOST:-$DOMAIN:443:127.0.0.1}
HEALTH_MA_URL=${WA_HEALTH_MA_URL:-https://dashboard-stafl.de}       # Mitarbeiter-Hosts (nur mit Ergänzungsdatei der Anmeldung)
HEALTH_MA_HOST=${WA_HEALTH_MA_HOST:-dashboard-stafl.de:443:127.0.0.1}
# bunny vor dem Server (docs/bunny-cdn.md): Mit CDN_PFLICHT=1 nimmt Caddy auch Abrufe vom Server selbst nur mit dem Schlüssel an.
# Die Prüfung schickt ihn wie bunny mit – über die Konfiguration auf der Standardeingabe, nicht in der Prozessliste.
CDN_KEY=$(envwert CDN_SCHLUESSEL)
pruefabruf() { if [ -n "$CDN_KEY" ]; then printf 'header = "X-Stafl-Cdn: %s"\n' "$CDN_KEY" | curl -K - "$@"; else curl "$@"; fi; }
COMPOSE=${WA_COMPOSE:-docker compose}
DOCKER=${WA_DOCKER:-docker}
ANMELDUNG_COMPOSE=deploy/anmeldung/docker-compose.anmeldung.yml
APP_VERSION=$(envwert STAFL_APP_VERSION)
APP_BILD="stafl-app:${APP_VERSION:-lokal}"   # Name wie in der Ergänzungsdatei: stafl-app:${STAFL_APP_VERSION:-lokal}
BILD_NEU=stafl-app:release-neu
BILD_VORHER=stafl-app:release-vorher
SICHERN_NEU="$BASIS/deploy/.sichern-release.sh"
WERKZEUG_NEU="$BASIS/deploy/.dateien_sichern-release.py"
trap 'rm -f "$SICHERN_NEU" "$WERKZEUG_NEU"' EXIT
trap 'exit 1' HUP INT TERM
BAUEN=0
HC_URL=$(envwert HC_DEPLOY_URL)
STATUS="$BASIS/daten/deployment.php"
GUARD='<?php http_response_code(404); exit; ?>'

[ -n "$REPO" ] && [ -n "$TOKEN" ] || { echo "Release-Modus: GITHUB_REPO oder GITHUB_TOKEN_LESEN fehlt in .env"; exit 1; }

anmeldung_aktiv() { envwert COMPOSE_FILE | grep -qF "$ANMELDUNG_COMPOSE"; }
# Kennt der ausgecheckte Stand den eigenen Container der Mitarbeiter-Hosts (ADR-007)? Ältere Stände: ein Container „app“
mitarbeiter_container() { anmeldung_aktiv && grep -q '^  app-mitarbeiter:' "$ANMELDUNG_COMPOSE" 2>/dev/null; }

api() { curl -fsS -m 20 -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28" "$API/repos/$REPO/$1"; }
melden() { [ -n "$HC_URL" ] || return 0; if [ "$1" = ok ]; then curl -fsS -m 10 --retry 3 "$HC_URL" >/dev/null 2>&1 || true; else curl -fsS -m 10 --retry 3 "$HC_URL/fail" >/dev/null 2>&1 || true; fi; }
status() { # ok sha vorher lauf meldung
  # Vorheriger Stand für den Notfall-Rückfall (release-zurueck.sh) nur in einer root-Datei außerhalb von daten/:
  # daten/deployment.php kann der Container ändern und ist nur Anzeige. Nur nach erfolgreichem Release: ein gescheiterter oder
  # abgelehnter Lauf ließe sonst den aktiven Stand als „vorher“ zurück, und der Notfall-Rückfall fände den Stand davor nicht mehr
  if [ "$1" = true ]; then printf '%s\n' "$3" > "$BASIS/.release-vorher.tmp" && mv -f "$BASIS/.release-vorher.tmp" "$BASIS/.release-vorher"; fi
  # daten/ ist im Container beschreibbar: Datei außerhalb anlegen und nur per Umbenennen ersetzen (folgt keinem Verweis)
  ST_TMP=$(mktemp "$BASIS/.status.XXXXXX") || return 0
  printf '%s\n{"t":"%s","ok":%s,"sha":"%s","vorher":"%s","lauf":"%s","meldung":"%s"}' "$GUARD" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "$3" "$4" "$5" > "$ST_TMP"
  chown 33:33 "$ST_TMP" 2>/dev/null || true; chmod 644 "$ST_TMP"; mv -fT "$ST_TMP" "$STATUS" || rm -f "$ST_TMP"
}
angebot_ok() { # Angebots-API antwortet: öffentlich (200, ok:true), mit der Aufforderung zur Anmeldung, wenn das
  # Wochenangebot nur für Kunden sichtbar ist (401), oder mit dem Hinweis auf den Wartungsmodus (503, wartung:true)
  ANT=$(pruefabruf -sS -m 5 --resolve "$HEALTH_HOST" -w '\n%{http_code}' "$HEALTH_URL/api/?action=offer" 2>/dev/null) || return 1
  CODE=$(printf '%s' "$ANT" | tail -n 1)
  { [ "$CODE" = 200 ] && printf '%s' "$ANT" | grep -q '"ok":true'; } || { [ "$CODE" = 401 ] && printf '%s' "$ANT" | grep -q '"ok":false'; } \
    || { [ "$CODE" = 503 ] && printf '%s' "$ANT" | grep -q '"wartung":true'; }   # Wartungsmodus eingeschaltet
}
mitarbeiter_ok() { # Mitarbeiter-Hosts antworten über Caddy (nur mit Ergänzungsdatei der Anmeldung): Schnittstelle ohne
  # Anmeldung 401 (Keycloak-Host) – 502/503 oder keine Antwort heißt: Container der Mitarbeiter-Hosts nicht erreichbar
  anmeldung_aktiv || return 0
  MA_CODE=$(pruefabruf -sS -o /dev/null -m 5 --resolve "$HEALTH_MA_HOST" -w '%{http_code}' "$HEALTH_MA_URL/api/?action=status" 2>/dev/null) || return 1
  [ "$MA_CODE" = 401 ] || [ "$MA_CODE" = 200 ]
}
pause() { sleep "${WA_PAUSE:-$1}"; }   # Sekunden; WA_PAUSE nur im Test
gesund() { # Status-API, Angebot, Startseite und Eingabebereich wie ein Besucher über Caddy, dazu die Mitarbeiter-Hosts;
  # erst nach 3 s (Caches von PHP/Webserver), dann zwei erfolgreiche Prüfungen hintereinander, insgesamt bis zu 40 s
  pause 3
  i=0; gut=0
  while [ $i -lt 20 ]; do
    if pruefabruf -fsS -m 5 --resolve "$HEALTH_HOST" "$HEALTH_URL/api/?action=status" 2>/dev/null | grep -q '"ok":true' \
      && angebot_ok \
      && pruefabruf -fsS -m 5 --resolve "$HEALTH_HOST" "$HEALTH_URL/" 2>/dev/null | grep -q 'assets/frontend.js' \
      && pruefabruf -fsS -m 5 --resolve "$HEALTH_HOST" "$HEALTH_URL/admin/" 2>/dev/null | grep -q 'assets/admin.js' \
      && mitarbeiter_ok; then
      gut=$((gut + 1)); [ $gut -ge 2 ] && return 0
    else
      gut=0
    fi
    i=$((i + 1)); pause 2
  done
  return 1
}
bereitstellen() { # Versionsnummern und Prüfliste aus dem aktiven Commit (Skript des aktiven Stands; ältere Stände bringen beides mit)
  [ -f deploy/bereitstellen.py ] || return 0
  python3 deploy/bereitstellen.py || echo "Hinweis: Bereitstellung (Versionsnummern/Prüfliste) unvollständig – nächster Versuch beim nächsten Lauf"
}
einspielen() { # sha vorher [zurueck]: Code wechseln; Container nur neu erstellen, wenn sich Konfiguration oder Image ändern.
  # Aufgerufen nur unter if/||, dort wirkt set -e nicht: jeder wichtige Schritt meldet seinen Fehler selbst (return 1)
  if [ "$BAUEN" = 1 ] && [ "${3:-}" = zurueck ]; then
    $DOCKER tag "$BILD_VORHER" "$APP_BILD" || echo "Altes Image $BILD_VORHER nicht gefunden – App läuft mit dem neuen Image"
    # release-vorher ist jetzt das aktive Image, nicht das des Stands in .release-vorher: der Notfall-Rückfall baut dessen Image
    # sonst nicht neu, sondern taggte dieses für den alten Code
    $DOCKER rmi "$BILD_VORHER" >/dev/null 2>&1 || true
  elif [ "$BAUEN" = 1 ]; then
    $DOCKER tag "$APP_BILD" "$BILD_VORHER" || true   # für den Rückfall merken
    $DOCKER tag "$BILD_NEU" "$APP_BILD" || return 1
  fi
  git reset -q --hard "$1" || return 1
  bereitstellen
  # Container-Konfiguration: Caddyfile, docker-compose.yml und die Ergänzungsdatei der Anmeldung (COMPOSE_FILE in .env);
  # nur das Image geändert: nur die Anwendungs-Container neu erstellen (Keycloak und seine Datenbank laufen weiter)
  # Apache-Konfiguration der Anmeldung (als einzelne Datei eingebunden: nach dem Codewechsel sähe der Container sonst
  # weiter die alte Fassung) → nur den Container der Mitarbeiter-Hosts (bzw. bei älteren Ständen die App) neu erstellen
  if git diff --name-only "$2" "$1" | grep -qE '^(Caddyfile|docker-compose\.yml|deploy/anmeldung/docker-compose\.anmeldung\.yml)$'; then $COMPOSE up -d --force-recreate || return 1
  elif [ "$BAUEN" = 1 ]; then
    if mitarbeiter_container; then $COMPOSE up -d --force-recreate app app-mitarbeiter || return 1; else $COMPOSE up -d --force-recreate app || return 1; fi
  elif git diff --name-only "$2" "$1" | grep -qx 'deploy/anmeldung/apache-oidc\.conf'; then
    if mitarbeiter_container; then $COMPOSE up -d --force-recreate app-mitarbeiter || return 1; else $COMPOSE up -d --force-recreate app || return 1; fi
  fi
}

# 1. Neuester erfolgreicher, von Hand gestarteter Release-Lauf auf main – selbst nach Startzeit ausgewählt (nicht der erste
#    Eintrag der Antwort: GitHub lieferte am 03.11.2026 einmalig einen vier Tage alten Lauf zuerst, der Server ging zurück)
LAUF=$(api "actions/workflows/release.yml/runs?branch=main&event=workflow_dispatch&status=success&per_page=20") || { echo "GitHub-API nicht erreichbar"; exit 1; }
json() { python3 -c "import json,sys; d=json.load(sys.stdin); $1" ; }
NEUESTER="l=[r for r in d.get('workflow_runs') or [] if r.get('path')=='.github/workflows/release.yml' and r.get('head_branch')=='main' and r.get('conclusion')=='success']; r=max(l, key=lambda r: (str(r.get('created_at') or ''), int(r.get('id') or 0))) if l else {}"
SHA=$(printf '%s' "$LAUF" | json "$NEUESTER; print(r.get('head_sha',''))")
LAUF_ID=$(printf '%s' "$LAUF" | json "$NEUESTER; print(r.get('id',''))")
[ -n "$SHA" ] || exit 0                       # noch kein Release
AKTUELL=$(git rev-parse HEAD)
[ "$SHA" = "$AKTUELL" ] && exit 0             # schon live
ABGELEHNT="$BASIS/.release-abgelehnt"
[ "$SHA" = "$(cat "$ABGELEHNT" 2>/dev/null)" ] && exit 0   # schon einmal abgelehnt/zurückgesetzt → nicht erneut versuchen
# Nie automatisch zurück: Ein Release, der älter ist als der aktive Stand (Vorgänger von HEAD), kann nur eine veraltete oder
# falsch sortierte Antwort von GitHub sein (Release-Läufe starten immer auf dem neuesten main). Zurück geht es nur von Hand
# (deploy/release-zurueck.sh). Nichts ändern, nur im Protokoll vermerken.
if git merge-base --is-ancestor "$SHA" "$AKTUELL" 2>/dev/null; then
  echo "Release $SHA ist älter als der aktive Stand $(git rev-parse --short HEAD) – nicht eingespielt (kein automatischer Rückschritt)"
  exit 0
fi
nicht_jetzt() { status false "$AKTUELL" "$AKTUELL" "$LAUF_ID" "$1"; melden fail; echo "$1"; exit 1; }
ablehnen() { echo "$SHA" > "$ABGELEHNT"; nicht_jetzt "$1"; }
printf '%s' "$SHA" | grep -qE '^[0-9a-f]{40}$' || { echo "Ungültige Commit-Kennung"; exit 1; }

# 2. CI für genau diesen Commit erfolgreich? Die gefilterte Läufe-Suche der API liefert gelegentlich eine leere Liste für einen
#    vorhandenen Lauf (.github/scripts/ci_nachweis.py): bis zu zweimal nachfragen und das Release danach nie dauerhaft sperren
VERSUCH=1
while :; do
  CI=$(api "actions/workflows/ci.yml/runs?head_sha=$SHA&status=success&per_page=20") || { echo "GitHub-API nicht erreichbar"; exit 1; }
  N=$(printf '%s' "$CI" | json "print(sum(1 for r in d.get('workflow_runs', []) if r.get('head_branch')=='main' and r.get('conclusion')=='success'))")
  [ "$N" -lt 1 ] || break
  [ "$VERSUCH" -lt 3 ] || nicht_jetzt "Release $SHA ohne erfolgreiche CI – nicht eingespielt (nächster Versuch beim nächsten Lauf)"
  VERSUCH=$((VERSUCH + 1)); pause 5
done

# 3. Commit holen und prüfen, dass er auf main liegt
git fetch -q origin main
git cat-file -e "$SHA^{commit}" 2>/dev/null || ablehnen "Commit $SHA liegt nicht auf main – nicht eingespielt"
git merge-base --is-ancestor "$SHA" origin/main || ablehnen "Commit $SHA liegt nicht auf main – nicht eingespielt"
# SQLite aktiv, der Release kennt aber nur Dateien: vor Bau, Sicherung und Umtaggen ablehnen (beim Einspielen liefe sonst ein
# Rückfall mit einem release-vorher, das nie für diesen Versuch gemerkt wurde)
if [ -f daten/.sqlite-active ] && ! git cat-file -e "$SHA:app/api/storage.php" 2>/dev/null; then
  ablehnen "SQLite aktiv: Release $SHA kennt nur Dateispeicherung – nicht eingespielt (erst deploy/datenbank-umschalten.sh rollback)"
fi

# 4. Anwendungs-Image vorab bauen, wenn das Release deploy/image/ ändert und die App dieses Image nutzt (COMPOSE_FILE).
#    Nur Bauplan und Compose-Dateien des neuen Stands auschecken, bauen, sofort zurück: App-Code und laufende Container
#    bleiben unverändert. Fehlschlag → nicht eingespielt, nächster Versuch beim nächsten Lauf (noch keine Sicherung erstellt).
if git diff --name-only "$AKTUELL" "$SHA" | grep -q '^deploy/image/' && envwert COMPOSE_FILE | grep -qF "$ANMELDUNG_COMPOSE"; then
  BAUEN=1
  if rm -rf deploy/image && git checkout -q "$SHA" -- deploy/image docker-compose.yml "$ANMELDUNG_COMPOSE" && STAFL_APP_VERSION=release-neu $COMPOSE build --pull app; then
    git reset -q --hard "$AKTUELL"
  else
    git reset -q --hard "$AKTUELL"
    status false "$AKTUELL" "$AKTUELL" "$LAUF_ID" "Anwendungs-Image des Release konnte nicht gebaut werden – nicht eingespielt, bisheriger Stand bleibt aktiv (nächster Versuch beim nächsten Lauf)"
    melden fail; echo "Image-Bau fehlgeschlagen – Release nicht eingespielt"; exit 1
  fi
fi

# 5. Sicherung vor dem Einspielen mit dem Sicherungsskript des neuen Commits (fehlt es dort: vorhandenes Skript);
#    ohne Sicherung kein Release
if [ -n "${WA_SICHERN:-}" ]; then
  SICHERN=$WA_SICHERN
elif git show "$SHA:deploy/sichern.sh" > "$SICHERN_NEU" 2>/dev/null; then
  git show "$SHA:deploy/dateien_sichern.py" > "$WERKZEUG_NEU" 2>/dev/null || rm -f "$WERKZEUG_NEU"
  SICHERN="sh $SICHERN_NEU --jetzt"
else
  rm -f "$SICHERN_NEU"; SICHERN="sh deploy/sichern.sh --jetzt"
fi
$SICHERN >/dev/null || { status false "$AKTUELL" "$AKTUELL" "$LAUF_ID" "Sicherung vor dem Release fehlgeschlagen – nicht eingespielt (nächster Versuch beim nächsten Lauf)"; melden fail; echo "Sicherung fehlgeschlagen – Release nicht eingespielt"; exit 1; }

rm -f "$SICHERN_NEU" "$WERKZEUG_NEU"

# 6. Einspielen, prüfen, bei Fehler zurück – auch wenn schon das Einspielen scheitert (z. B. compose up: Port belegt, Docker hängt)
if einspielen "$SHA" "$AKTUELL"; then
  if gesund; then
    status true "$SHA" "$AKTUELL" "$LAUF_ID" ""
    melden ok
    echo "Release eingespielt: $(git log -1 --format='%h %s')"
    # Aufräumen: nur hängende Images ohne Namen (z. B. das von release-vorher verdrängte); getaggte und laufende Images
    # sowie Volumes bleiben. Ein Fehler hier ändert nichts am erfolgreichen Release.
    $DOCKER image prune -f || echo "Hinweis: Aufräumen alter Images fehlgeschlagen – Release ist trotzdem eingespielt."
    exit 0
  fi
  echo "Healthcheck fehlgeschlagen – zurück auf $AKTUELL"
else
  echo "Einspielen fehlgeschlagen – zurück auf $AKTUELL"
fi
echo "$SHA" > "$ABGELEHNT"
if ! einspielen "$AKTUELL" "$SHA" zurueck; then
  status false "$(git rev-parse HEAD)" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – Rückfall auf die Vorversion gescheitert (Ausgabe im Protokoll). Sofort prüfen!"
elif gesund; then
  status false "$AKTUELL" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – automatisch auf Vorversion zurückgesetzt"
else
  status false "$AKTUELL" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – Rückfall durchgeführt, Seite antwortet aber nicht. Sofort prüfen!"
fi
melden fail
exit 1
