#!/bin/sh
# Release-Modus: spielt nur einen von Hand freigegebenen Commit ein (GitHub-Workflow „Release“),
# prüft danach die Erreichbarkeit wie ein Besucher und kehrt bei Fehlern automatisch zur Vorversion zurück – auch wenn schon das
# Einspielen scheitert (z. B. docker compose up). Den Stand für den Notfall-Rückfall (.release-vorher) schreibt nur ein erfolgreicher Lauf.
# Die Freigabe fragt der Server selbst bei GitHub ab (Umgebung „produktion“, freigegeben vom Konto FREIGABE_KONTO).
# Maßgeblich ist der neueste erfolgreiche Release-Lauf (nach Startzeit); ein Stand, der älter ist als der aktive, wird nie
# automatisch eingespielt (zurück nur von Hand mit deploy/release-zurueck.sh).
# Bricht ein Lauf mitten im Wechsel ab (Neustart, Stromausfall), holt der nächste Einspielen und Prüfung bzw. den Rückfall nach
# (Vermerk .release-laeuft, release-gemeinsam.sh). Eine gemeinsame Sperre hält Notfall-Rückfall und Release auseinander.
# Mit „automatik“ (nur vom nächtlichen Lauf, deploy/server-updates.sh): Container-Updates ohne Freigabe (Entscheidung des Inhabers
# 28.12.2026). Ziel ist dann der neueste Stand von main – aber nur, wenn er sich vom aktiven Stand allein in den Digests
# festgelegter Images unterscheidet (deploy/nur_images.py) und die CI genau diesen Inhalt vollständig geprüft hat. Liegt auch nur
# eine Zeile Programmcode dazwischen, geschieht nichts. Ab der Sicherung derselbe Weg wie bei jedem Release, mit Rückfall.
# Wird von aktualisieren.sh aufgerufen, sobald der Release-Modus eingerichtet ist
# (deploy/release-modus-einrichten.sh). Ohne diese Einrichtung ändert sich nichts.
#
# Benötigt in .env (nur für root lesbar):
#   GITHUB_REPO=STAFLGUST/Wochenangebot
#   GITHUB_TOKEN_LESEN=…   fein granularer Token: nur dieses Repository, nur Lesen (Contents, Actions, Metadata)
# Optional:
#   FREIGABE_KONTO=…         GitHub-Konto, dessen Freigabe zählt; ohne Angabe der Besitzer aus GITHUB_REPO. Pflicht, sobald das
#                            Repository einer Organisation gehört (sie kann nicht freigeben)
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
# Mitarbeiter-Hosts („app-mitarbeiter“) getrennt aus demselben Image. Welche Container neu entstehen, entscheidet
# container_erneuern (release-gemeinsam.sh). Die Prüfung nach dem Einspielen fragt dann zusätzlich die Mitarbeiter-Hosts ab
# (dashboard-stafl.de/api/?action=status: ohne Anmeldung 401) – fällt ihr Container aus, geht es zurück. Ebenso, wenn die Anmeldung
# der Mitarbeiter (Keycloak) vor dem Wechsel antwortete und danach nicht mehr.
#
# Für Tests überschreibbar: WA_BASIS, WA_API (GitHub-API), WA_HEALTH_URL, WA_HEALTH_HOST, WA_HEALTH_MA_URL, WA_HEALTH_MA_HOST, WA_HEALTH_KC_URL,
# WA_COMPOSE, WA_DOCKER, WA_SICHERN, WA_PAUSE (alle Pausen), WA_FRIST (Abruf; Sekunden)
set -eu
BASIS=${WA_BASIS:-/opt/wochenangebot}
cd "$BASIS"
. deploy/release-gemeinsam.sh
sperren -n || { echo "Ein anderer Lauf wechselt gerade den Stand – nächster Versuch beim nächsten Lauf"; exit 0; }
REPO=${WA_REPO:-$(envwert GITHUB_REPO)}
TOKEN=$(envwert GITHUB_TOKEN_LESEN)
FREIGEBER=$(envwert FREIGABE_KONTO); FREIGEBER=${FREIGEBER:-${REPO%%/*}}; export FREIGEBER
API=${WA_API:-https://api.github.com}
DOMAIN=$(envwert DOMAIN)
HEALTH_URL=${WA_HEALTH_URL:-https://$DOMAIN}
HEALTH_HOST=${WA_HEALTH_HOST:-$DOMAIN:443:127.0.0.1}
HEALTH_MA_URL=${WA_HEALTH_MA_URL:-https://dashboard-stafl.de}       # Mitarbeiter-Hosts (nur mit Ergänzungsdatei der Anmeldung)
HEALTH_MA_HOST=${WA_HEALTH_MA_HOST:-dashboard-stafl.de:443:127.0.0.1}
# Keycloak direkt am Container (Port nur auf 127.0.0.1): über Caddy prüfte erst die IP-Freigabe, wer da fragt
HEALTH_KC_URL=${WA_HEALTH_KC_URL:-http://127.0.0.1:8180/realms/mitarbeiter/.well-known/openid-configuration}
# bunny vor dem Server (docs/bunny-cdn.md): Mit CDN_PFLICHT=1 nimmt Caddy auch Abrufe vom Server selbst nur mit dem Schlüssel an.
# Die Prüfung schickt ihn wie bunny mit – über die Konfiguration auf der Standardeingabe, nicht in der Prozessliste.
CDN_KEY=$(envwert CDN_SCHLUESSEL)
pruefabruf() { if [ -n "$CDN_KEY" ]; then printf 'header = "X-Stafl-Cdn: %s"\n' "$CDN_KEY" | curl -K - "$@"; else curl "$@"; fi; }
DOCKER=${WA_DOCKER:-docker}
APP_VERSION=$(envwert STAFL_APP_VERSION)
APP_BILD="stafl-app:${APP_VERSION:-lokal}"   # Name wie in der Ergänzungsdatei: stafl-app:${STAFL_APP_VERSION:-lokal}
BILD_NEU=stafl-app:release-neu
BILD_VORHER=stafl-app:release-vorher
SICHERN_NEU="$BASIS/deploy/.sichern-release.sh"
WERKZEUG_NEU="$BASIS/deploy/.dateien_sichern-release.py"
trap 'rm -f "$SICHERN_NEU" "$WERKZEUG_NEU"' EXIT
trap 'exit 1' HUP INT TERM
AUTOMATIK=0; [ "${1:-}" != automatik ] || AUTOMATIK=1
BAUEN=0
GRUND=""     # warum der Healthcheck scheiterte, soweit bekannt
HINWEIS=""   # Text am Status eines gelungenen Laufs, leer = vom Inhaber freigegeben
HC_URL=$(envwert HC_DEPLOY_URL)

[ -n "$REPO" ] && [ -n "$TOKEN" ] || { echo "Release-Modus: GITHUB_REPO oder GITHUB_TOKEN_LESEN fehlt in .env"; exit 1; }

api() { curl -fsS -m 20 -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28" "$API/repos/$REPO/$1"; }
melden() { [ -n "$HC_URL" ] || return 0; if [ "$1" = ok ]; then curl -fsS -m 10 --retry 3 "$HC_URL" >/dev/null 2>&1 || true; else curl -fsS -m 10 --retry 3 "$HC_URL/fail" >/dev/null 2>&1 || true; fi; }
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
anmeldung_antwortet() { # versuche: Anmeldung der Mitarbeiter (Keycloak), alle 3 s ein Versuch
  i=0
  while [ $i -lt "$1" ]; do
    curl -fsS -o /dev/null -m 5 "$HEALTH_KC_URL" 2>/dev/null && return 0
    i=$((i + 1)); pause 3
  done
  return 1
}
# 0 = die Anmeldung antwortete schon vor dem Wechsel nicht. Dann darf das Release nicht an ihr scheitern: es könnte die Reparatur sein.
# Sonst 1, auch beim Nachholen eines abgebrochenen Laufs (der Stand davor ist nicht mehr bekannt) und immer bei der Automatik
ANMELDUNG_VORHER=1
anmeldung_ok() { # Nach dem Wechsel muss die Anmeldung wieder antworten. Keycloak braucht nach einem Neustart bis zu einer Minute, gewartet wird rund drei
  anmeldung_aktiv || return 0
  anmeldung_antwortet 60 && return 0
  [ "$ANMELDUNG_VORHER" = 0 ] || return 1
  HINWEIS="Eingespielt. Die Anmeldung der Mitarbeiter (Keycloak) antwortet nicht, schon vor dem Release nicht. Sofort prüfen!"
  echo "$HINWEIS"
}
bereitstellen() { # Versionsnummern und Prüfliste aus dem aktiven Commit (Skript des aktiven Stands; ältere Stände bringen beides mit)
  [ -f deploy/bereitstellen.py ] || return 0
  python3 deploy/bereitstellen.py || echo "Hinweis: Bereitstellung (Versionsnummern/Prüfliste) unvollständig – nächster Versuch beim nächsten Lauf"
}
einspielen() { # sha vorher [zurueck]: Code wechseln; nur die betroffenen Container neu erstellen.
  # Aufgerufen nur unter if/||, dort wirkt set -e nicht: jeder wichtige Schritt meldet seinen Fehler selbst (return 1)
  if [ "$BAUEN" = 1 ] && [ "${3:-}" = zurueck ]; then
    $DOCKER tag "$BILD_VORHER" "$APP_BILD" || echo "Gemerktes Image $BILD_VORHER nicht gefunden – das Anwendungs-Image bleibt, wie es ist"
  elif [ "$BAUEN" = 1 ]; then
    $DOCKER tag "$BILD_NEU" "$APP_BILD" || return 1
  fi
  git reset -q --hard "$1" || return 1
  bereitstellen
  container_erneuern "$2" "$1" "$BAUEN"
}
# Wechsel auf $SHA bzw. zurück auf $AKTUELL, jeweils mit Prüfung und Status; beide beenden das Skript. Der Vermerk steht, bis der
# Wechsel abgeschlossen ist – bricht der Lauf ab, ruft der nächste dieselbe Funktion noch einmal auf.
vorwaerts() {
  vermerken "$AKTUELL" "$SHA" vor "$BAUEN" "$LAUF_ID"
  if einspielen "$SHA" "$AKTUELL"; then
    GRUND=""
    if gesund && { anmeldung_ok || { GRUND="Anmeldung der Mitarbeiter antwortet nicht"; false; }; }; then
      status true "$SHA" "$AKTUELL" "$LAUF_ID" "$HINWEIS"
      # Vorheriger Stand für den Notfall-Rückfall (release-zurueck.sh) nur in einer root-Datei außerhalb von daten/. Nur nach
      # erfolgreichem Release: ein gescheiterter oder abgelehnter Lauf ließe sonst den aktiven Stand als „vorher“ zurück, und der
      # Notfall-Rückfall fände den Stand davor nicht mehr
      printf '%s\n' "$AKTUELL" > .release-vorher.tmp && mv -f .release-vorher.tmp .release-vorher
      rm -f "$VERMERK"
      melden ok
      echo "Release eingespielt: $(git log -1 --format='%h %s')"
      # Aufräumen: nur hängende Images ohne Namen (z. B. das von release-vorher verdrängte); getaggte und laufende Images
      # sowie Volumes bleiben. Ein Fehler hier ändert nichts am erfolgreichen Release.
      $DOCKER image prune -f || echo "Hinweis: Aufräumen alter Images fehlgeschlagen – Release ist trotzdem eingespielt."
      exit 0
    fi
    echo "Healthcheck fehlgeschlagen${GRUND:+ ($GRUND)} – zurück auf $AKTUELL"
  else
    echo "Einspielen fehlgeschlagen – zurück auf $AKTUELL"
  fi
  rueckwaerts
}
rueckwaerts() {
  # Eine volle Platte darf den Rückfall nicht verhindern
  vermerken "$AKTUELL" "$SHA" zurueck "$BAUEN" "$LAUF_ID" || true
  nicht_erneut "$SHA" || true
  if ! einspielen "$AKTUELL" "$SHA" zurueck; then   # Vermerk bleibt: der nächste Lauf versucht den Rückfall erneut
    status false "$(git rev-parse HEAD)" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – Rückfall auf die Vorversion gescheitert (Ausgabe im Protokoll), nächster Versuch beim nächsten Lauf. Sofort prüfen!"
  else
    if ! gesund; then
      status false "$AKTUELL" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – Rückfall durchgeführt, Seite antwortet aber nicht. Sofort prüfen!"
    elif [ "$ANMELDUNG_VORHER" = 1 ] && ! anmeldung_ok; then
      status false "$AKTUELL" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft – Rückfall durchgeführt, die Anmeldung der Mitarbeiter (Keycloak) antwortet aber nicht. Sofort prüfen!"
    else
      status false "$AKTUELL" "$SHA" "$LAUF_ID" "Release $SHA fehlerhaft${GRUND:+ ($GRUND)} – automatisch auf Vorversion zurückgesetzt"
    fi
    # release-vorher ist jetzt das aktive Image, nicht das des Stands in .release-vorher: der Notfall-Rückfall baut dessen Image
    # sonst nicht neu, sondern taggte dieses für den alten Code
    [ "$BAUEN" = 0 ] || $DOCKER rmi "$BILD_VORHER" >/dev/null 2>&1 || true
    rm -f "$VERMERK"
  fi
  melden fail
  exit 1
}

# 0. Einen abgebrochenen Wechsel zuerst zu Ende bringen, unabhängig von GitHub – sonst bliebe ein ungeprüfter Stand live
if vermerk_lesen; then
  AKTUELL=$V_ALT; SHA=$V_NEU; BAUEN=$V_BILD; LAUF_ID=$V_LAUF
  if [ "$V_RICHTUNG" = zurueck ]; then echo "Abgebrochenen Rückfall auf $AKTUELL nachholen"; rueckwaerts; fi
  echo "Abgebrochenes Einspielen von $SHA nachholen"; vorwaerts
fi

ABGELEHNT="$BASIS/.release-abgelehnt"
json() { python3 -c "import json,sys; d=json.load(sys.stdin); $1" ; }
nicht_jetzt() { status false "$AKTUELL" "$AKTUELL" "$LAUF_ID" "$1"; melden fail; echo "$1"; exit 1; }
ablehnen() { echo "$SHA" > "$ABGELEHNT"; nicht_jetzt "$1"; }

# 1. Neuester erfolgreicher, von Hand gestarteter Release-Lauf auf main – selbst nach Startzeit ausgewählt (nicht der erste
#    Eintrag der Antwort: GitHub lieferte am 03.11.2026 einmalig einen vier Tage alten Lauf zuerst, der Server ging zurück)
ziel_freigabe() {
  LAUF=$(api "actions/workflows/release.yml/runs?branch=main&event=workflow_dispatch&status=success&per_page=20") || { echo "GitHub-API nicht erreichbar"; exit 1; }
  NEUESTER="l=[r for r in d.get('workflow_runs') or [] if r.get('path')=='.github/workflows/release.yml' and r.get('head_branch')=='main' and r.get('conclusion')=='success']; r=max(l, key=lambda r: (str(r.get('created_at') or ''), int(r.get('id') or 0))) if l else {}"
  SHA=$(printf '%s' "$LAUF" | json "$NEUESTER; print(r.get('head_sha',''))")
  LAUF_ID=$(printf '%s' "$LAUF" | json "$NEUESTER; print(r.get('id',''))")
  [ -n "$SHA" ] || exit 0                       # noch kein Release
  AKTUELL=$(git rev-parse HEAD)
  [ "$SHA" = "$AKTUELL" ] && exit 0             # schon live
  [ "$SHA" = "$(cat "$ABGELEHNT" 2>/dev/null)" ] && exit 0   # schon einmal abgelehnt/zurückgesetzt → nicht erneut versuchen
  # Nie automatisch zurück: Ein Release, der älter ist als der aktive Stand (Vorgänger von HEAD), kann nur eine veraltete oder
  # falsch sortierte Antwort von GitHub sein (Release-Läufe starten immer auf dem neuesten main). Zurück geht es nur von Hand
  # (deploy/release-zurueck.sh). Nichts ändern, nur im Protokoll vermerken.
  if git merge-base --is-ancestor "$SHA" "$AKTUELL" 2>/dev/null; then
    python3 deploy/nur_images.py "$SHA" "$AKTUELL" >/dev/null 2>&1 && exit 0   # seit dem Release nur Container-Updates der Automatik
    echo "Release $SHA ist älter als der aktive Stand $(git rev-parse --short HEAD) – nicht eingespielt (kein automatischer Rückschritt)"
    exit 0
  fi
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

  # 2a. Hat der Inhaber genau diesen Lauf freigegeben? Ohne Freigabe wird nichts eingespielt, auch nicht bei grüner CI. Nicht dauerhaft
  #     sperren: Fehlte nur die Antwort von GitHub, gelingt es beim nächsten Lauf
  FREIGABEN=$(api "actions/runs/$LAUF_ID/approvals") || { echo "GitHub-API nicht erreichbar"; exit 1; }
  printf '%s' "$FREIGABEN" | json "import os; sys.exit(not any(f.get('state')=='approved' and str((f.get('user') or {}).get('login') or '').lower()==os.environ['FREIGEBER'].lower() and any(u.get('name')=='produktion' for u in f.get('environments') or []) for f in d))" \
    || nicht_jetzt "Release $SHA ohne Freigabe von $FREIGEBER in der Umgebung produktion – nicht eingespielt"
}

# 1a. Ziel der Automatik: der neueste Stand von main, aber nur bei reinem Digest-Wechsel und mit vollständiger CI. Was nicht passt,
#     ist kein Fehler: Es wartet auf die Freigabe bzw. auf die nächste Nacht. Ein grüner Lauf allein genügt nicht, verlangt wird sein
#     Nachweis-Auftrag (wie .github/scripts/release-pruefen.sh): alles hier geprüft – der Name nennt dann den Inhalt (Git-Tree) – oder
#     die Prüfung genau dieses Inhalts aus dem Pull Request übernommen. Den Auftrag vergibt ci.yml im Stand von $SHA; die ist
#     dieselbe wie im aktiven, freigegebenen Stand, denn geändert sind nur Digests
ziel_automatik() {
  abholen
  AKTUELL=$(git rev-parse HEAD); SHA=$(git rev-parse origin/main); LAUF_ID=""
  [ "$SHA" != "$AKTUELL" ] || { echo "Container-Updates: nichts Neues"; exit 0; }
  [ "$SHA" != "$(cat "$ABGELEHNT" 2>/dev/null)" ] || { echo "Container-Updates: $(git rev-parse --short "$SHA") wurde schon einmal zurückgenommen – nicht erneut"; exit 0; }
  git merge-base --is-ancestor "$AKTUELL" "$SHA" || { echo "Container-Updates: aktiver Stand liegt nicht auf main – nichts eingespielt"; exit 0; }
  IMAGES=$(python3 deploy/nur_images.py "$AKTUELL" "$SHA") || { echo "Container-Updates: main wartet auf die Freigabe des Inhabers ($IMAGES)"; exit 0; }
  NACHWEIS="Vollständig geprüft (Stand $(git rev-parse "$SHA^{tree}"))"; export NACHWEIS
  LAEUFE=$(api "actions/workflows/ci.yml/runs?head_sha=$SHA&status=success&per_page=20" | json "print(*[r['id'] for r in d.get('workflow_runs') or [] if r.get('head_branch')=='main' and r.get('head_sha')=='$SHA' and r.get('conclusion')=='success'])") \
    || { echo "GitHub-API nicht erreichbar"; exit 1; }
  for id in $LAEUFE; do
    if api "actions/runs/$id/jobs?filter=latest&per_page=100" | json "import os; sys.exit(not any(j.get('name') in (os.environ['NACHWEIS'], 'Prüfung aus Pull Request übernommen') and j.get('conclusion')=='success' for j in d.get('jobs') or []))"; then
      echo "Container-Updates:"; echo "$IMAGES"
      HINWEIS="Container-Updates automatisch eingespielt"
      return 0
    fi
  done
  echo "Container-Updates: CI für $(git rev-parse --short "$SHA") noch nicht vollständig – nächster Versuch in der nächsten Nacht"; exit 0
}

if [ "$AUTOMATIK" = 1 ]; then ziel_automatik; else ziel_freigabe; fi

# 3. Commit holen und prüfen, dass er auf main liegt
abholen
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
if git diff --name-only "$AKTUELL" "$SHA" | grep -q '^deploy/image/' && anmeldung_aktiv; then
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

# 6. Einspielen, prüfen, bei Fehler zurück – auch wenn schon das Einspielen scheitert (z. B. compose up: Port belegt, Docker hängt).
#    Bisheriges Image für den Rückfall merken: vor dem Vermerk, eine Wiederholung merkte sich sonst schon das neue
[ "$BAUEN" = 0 ] || $DOCKER tag "$APP_BILD" "$BILD_VORHER" || true
if [ "$AUTOMATIK" = 0 ] && anmeldung_aktiv && ! anmeldung_antwortet 3; then
  ANMELDUNG_VORHER=0; echo "Hinweis: Die Anmeldung der Mitarbeiter (Keycloak) antwortet schon vor dem Release nicht – kein Grund für einen Rückfall"
fi
vorwaerts
