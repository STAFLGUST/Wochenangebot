#!/bin/sh
# Integrationstest des Release-Modus (deploy/freigabe-einspielen.sh) – komplett lokal:
# eigenes Git-„origin“, GitHub-API-Ersatz, PHP-Testserver als Live-Seite, echte Datensicherung.
# Prüft: kein Release → nichts passiert; Release-Lauf ohne Freigabe des Inhabers → nichts eingespielt; freigegebener Commit geht live; defekter Release wird erkannt und
# automatisch zurückgesetzt (und nicht erneut versucht); Release ohne CI und Commit außerhalb von main werden nicht eingespielt;
# neuester Release-Lauf nach Startzeit (auch bei unsortierter Antwort), nie automatisch auf einen älteren Stand;
# Sicherung mit dem Skript und dem Werkzeug der Dateiablage des neuen Commits; Anwendungs-Image wird nur bei Änderungen unter deploy/image/ (und aktiver
# Ergänzungsdatei der Anmeldung) gebaut, ein Bau-Fehler verhindert das Einspielen, beim Rückfall gilt das alte Image;
# nach erfolgreichem Release nur hängende Images aufgeräumt (Fehler dabei unschädlich); manueller Notfall-Rückfall
# (deploy/release-zurueck.sh) mit Container-Neustart bei geänderter Konfiguration, gemerktem bzw. neu gebautem Image;
# Bereitstellung (deploy/bereitstellen.py): Versionsnummern und Prüfliste aus genau dem eingespielten Commit, auch nach
# Rückfall, neue Adresse bei geänderter Datei, fehlende Liste/Nummern nachgeholt, Übergang von und zu Ständen mit Liste;
# abgebrochene Läufe (Neustart, Docker-Fehler) holt der nächste nach, Release und Notfall-Rückfall laufen nie gleichzeitig;
# Container-Updates ohne Freigabe („automatik“): nur reine Digest-Wechsel mit vollständiger CI für genau diesen Inhalt;
# Anmeldung der Mitarbeiter (Keycloak): antwortet sie nach einem Release nicht mehr, geht es zurück; war sie schon vorher gestört, nicht.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d)
API_PORT=8796; WEB_PORT=8797
PASS=0; FAIL=0
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; fi; }
cleanup() { kill "$API_PID" "$WEB_PID" 2>/dev/null || true; rm -rf "$T"; }
trap cleanup EXIT

# Ursprung mit Stand A
mkdir -p "$T/src"
(cd "$REPO" && git ls-files -co --exclude-standard -z | xargs -0 tar cf - --no-recursion) | tar xf - -C "$T/src"
git -C "$T/src" init -q -b main && git -C "$T/src" -c user.name=t -c user.email=t@t add -A && git -C "$T/src" -c user.name=t -c user.email=t@t commit -qm A
git clone -q --bare "$T/src" "$T/origin.git"
git clone -q "$T/origin.git" "$T/basis"
B="$T/basis"
A_SHA=$(git -C "$B" rev-parse HEAD); export A_SHA   # in den Prüfausdrücken verwendet
commit() { # name datei befehl
  git -C "$T/src" pull -q "$T/origin.git" main
  sh -c "$3"
  git -C "$T/src" -c user.name=t -c user.email=t@t commit -qam "$1"
  git -C "$T/src" push -q "$T/origin.git" main
  git -C "$T/src" rev-parse HEAD
}
G_SHA=$(commit gut x "echo '<!-- gut -->' >> '$T/src/app/index.html'")
X_SHA=$(commit kaputt x "sed -i 's/^declare(strict_types=1);/declare(strict_types=1); kaputt(/' '$T/src/app/api/index.php'")
# Commit nur auf einem Nebenzweig
git -C "$T/src" checkout -q -b neben
echo '<!-- neben -->' >> "$T/src/app/index.html"; git -C "$T/src" -c user.name=t -c user.email=t@t commit -qam neben
git -C "$T/src" push -q "$T/origin.git" neben; N_SHA=$(git -C "$T/src" rev-parse HEAD); git -C "$T/src" checkout -q main

# Testdaten, Umgebung, Server
cp -r "$REPO/tests/fixtures/data-seed/." "$B/app/data/"
ln -s "$B/app/data" "$B/daten"
printf 'GITHUB_REPO=x/y\nGITHUB_TOKEN_LESEN=test-token\nDOMAIN=test.local\n' > "$B/.env"
echo '{}' > "$T/state.json"
# Docker-Ersatz: gibt Befehle aus; „build“ schlägt fehl, solange $T/bau-fehler existiert. Beide Ersatzbefehle beenden das
# aufrufende Skript hart (wie ein Stromausfall), wenn der Befehl der Zeile in $T/abbruch entspricht
cat > "$T/compose.sh" <<STUB
#!/bin/sh
echo "compose \$*\${STAFL_APP_VERSION:+ [STAFL_APP_VERSION=\$STAFL_APP_VERSION]}"
# beim Bau: aktiver Commit, ob app/ unverändert ist (wie im Commit oder wie bereitgestellt), und letzte Zeile des Bauplans
[ "\$1" = build ] && echo "bau-stand \$(git rev-parse HEAD) app-\$({ git diff --quiet HEAD -- app || python3 deploy/bereitstellen.py --pruefen >/dev/null; } && echo alt || echo neu) \$(tail -1 deploy/image/Dockerfile)"
if [ "\$1" = build ] && [ -f "$T/bau-fehler" ]; then echo "Bau fehlgeschlagen"; exit 1; fi
# „up“ scheitert einmal, solange $T/up-fehler-einmal existiert, bzw. immer, solange $T/up-fehler existiert
if [ "\$1" = up ] && [ -f "$T/up-fehler-einmal" ]; then rm -f "$T/up-fehler-einmal"; echo "Error response from daemon: port is already allocated"; exit 1; fi
if [ "\$1" = up ] && [ -f "$T/up-fehler" ]; then echo "Error response from daemon: port is already allocated"; exit 1; fi
if [ "\$*" = "\$(cat "$T/abbruch" 2>/dev/null)" ]; then rm -f "$T/abbruch"; exec 8>&-; kill -9 \$PPID; exit 1; fi
# Ersatz für Keycloak: Die Datei $T/kc steht für seine Antwort (KC_URL_TEST=file://…), $T/kc-nach-up legt sie nach dem Neustart an oder entfernt sie
if [ "\$1" = up ] && [ -f "$T/kc-nach-up" ]; then sh "$T/kc-nach-up" "\$(git rev-parse HEAD)"; fi
exit 0
STUB
# Docker-Ersatz: gibt Befehle aus; stafl-app:release-vorher fehlt (inspect und tag scheitern), solange $T/kein-vorher
# existiert („rmi“ legt es an, ein „tag“ auf release-vorher entfernt es), „tag“ allgemein, solange $T/tag-fehler existiert,
# „image prune“, solange $T/prune-fehler existiert
cat > "$T/docker.sh" <<STUB
#!/bin/sh
echo "docker \$*"
[ "\$*" != "rmi stafl-app:release-vorher" ] || touch "$T/kein-vorher"
[ "\$1 \$3" != "tag stafl-app:release-vorher" ] || [ -f "$T/tag-fehler" ] || rm -f "$T/kein-vorher"
if [ -f "$T/kein-vorher" ] && { [ "\$1 \$2" = "tag stafl-app:release-vorher" ] || [ "\$1 \$2 \$3" = "image inspect stafl-app:release-vorher" ]; }; then echo "Error: No such image"; exit 1; fi
if [ "\$1" = tag ] && [ -f "$T/tag-fehler" ]; then echo "Error: tag fehlgeschlagen"; exit 1; fi
if [ "\$1 \$2" = "image prune" ] && [ -f "$T/prune-fehler" ]; then echo "Cannot connect to the Docker daemon"; exit 1; fi
if [ "\$*" = "\$(cat "$T/abbruch" 2>/dev/null)" ]; then rm -f "$T/abbruch"; exec 8>&-; kill -9 \$PPID; exit 1; fi
exit 0
STUB
python3 "$REPO/tests/deploy/github_stub.py" $API_PORT "$T/state.json" & API_PID=$!
# Ohne Opcache: er sieht einen Codewechsel erst nach 2 s (opcache.revalidate_freq). Im Betrieb wartet die Prüfung deshalb 3 s,
# hier ist die Pause kürzer (WA_PAUSE) – ein defekter Stand gälte sonst als gesund
(cd "$B/app" && exec php -d opcache.enable=0 -S 127.0.0.1:$WEB_PORT >/dev/null 2>&1) & WEB_PID=$!
sleep 1
# Mitarbeiter-Hosts (nur mit COMPOSE_FILE der Anmeldung geprüft): dieselbe Testseite; MA_URL_TEST=… simuliert einen Ausfall
lauf() { WA_BASIS="$B" WA_API="${API_TEST:-http://127.0.0.1:$API_PORT}" WA_HEALTH_URL="http://127.0.0.1:$WEB_PORT" WA_HEALTH_HOST="test.local:80:127.0.0.1" \
         WA_HEALTH_MA_URL="${MA_URL_TEST:-http://127.0.0.1:$WEB_PORT}" WA_HEALTH_MA_HOST="test.local:80:127.0.0.1" WA_HEALTH_KC_URL="${KC_URL_TEST:-http://127.0.0.1:$WEB_PORT/}" \
         WA_PAUSE="${PAUSE_TEST:-0.2}" WA_COMPOSE="sh $T/compose.sh" WA_DOCKER="sh $T/docker.sh" sh "$B/deploy/${SKRIPT:-freigabe-einspielen.sh}" ${ARG_TEST:-} > "${AUS:-$T/out.txt}" 2>&1; rc=$?; [ -z "${DEBUG:-}" ] || { echo "--- rc=$rc"; cat "$T/out.txt"; }; return $rc; }
# manueller Notfall-Rückfall mit denselben Ersatzbefehlen
zurueck() { WA_COMPOSE="sh $T/compose.sh" WA_DOCKER="sh $T/docker.sh" sh "$B/deploy/release-zurueck.sh" > "$T/out.txt" 2>&1; rc=$?; [ -z "${DEBUG:-}" ] || { echo "--- rc=$rc"; cat "$T/out.txt"; }; return $rc; }
kopf() { git -C "$B" rev-parse HEAD; }
st() { python3 -c "import json,sys; t=open('$B/daten/deployment.php').read(); print(json.loads(t[t.index(chr(10))+1:]).get('$1'))"; }

lauf; ok "kein Release: nichts passiert" '[ "$(kopf)" = "$A_SHA" ]'

# Erfolgreicher Release-Lauf und grüne CI, aber keine gültige Freigabe: nichts einspielen, nicht dauerhaft sperren
ohne_freigabe() { # Beschreibung, freigaben
  printf '{"release":"%s","ci_ok":["%s"],"freigaben":%s}' "$G_SHA" "$G_SHA" "$2" > "$T/state.json"
  lauf || true
  ok "$1: nicht eingespielt" '[ "$(kopf)" = "$A_SHA" ] && [ "$(st ok)" = False ] && grep -q "ohne Freigabe von" "$T/out.txt" && [ ! -e "$B/.release-abgelehnt" ]'
}
ohne_freigabe "Release-Lauf ohne Freigabe" '[]'
ohne_freigabe "Freigabe durch ein anderes Konto" '[["fremd","approved","produktion"]]'
ohne_freigabe "abgelehnt statt freigegeben" '[["x","rejected","produktion"]]'
ohne_freigabe "Freigabe einer anderen Umgebung" '[["x","approved","updates"]]'
echo 'FREIGABE_KONTO=chef' >> "$B/.env"
ohne_freigabe "FREIGABE_KONTO gesetzt: Freigabe des Repository-Besitzers zählt nicht mehr" '[["x","approved","produktion"]]'
sed -i '/^FREIGABE_KONTO=/d' "$B/.env"
printf '{"release":"%s","ci_ok":["%s"],"freigaben_status":403}' "$G_SHA" "$G_SHA" > "$T/state.json"
lauf || true; ok "Freigaben nicht abrufbar: nicht eingespielt" '[ "$(kopf)" = "$A_SHA" ] && grep -q "GitHub-API nicht erreichbar" "$T/out.txt"'

printf '{"release":"%s","ci_ok":["%s"]}' "$G_SHA" "$G_SHA" > "$T/state.json"
lauf; ok "freigegebener Commit geht live" '[ "$(kopf)" = "$G_SHA" ] && [ "$(st ok)" = True ]'
ok "vorheriger Stand für den Notfall-Rückfall in .release-vorher (root, außerhalb von daten/)" '[ "$(cat "$B/.release-vorher")" = "$A_SHA" ] && [ "$(st vorher)" = "$A_SHA" ] && [ -z "$(ls -A "$B" | grep "^\.status\.")" ]'
ok "nach erfolgreichem Release: nur hängende Images aufgeräumt" 'grep -qx "docker image prune -f" "$T/out.txt" && ! grep -qE "^docker (system|volume|container)|prune .*(-a|--all|--volumes|--filter)" "$T/out.txt"'
ok "vor dem Release gesichert" '[ -n "$(ls "$B"/sicherungen/daten-*.tar.gz 2>/dev/null)" ]'
lauf; ok "erneuter Lauf: keine Änderung" '[ "$(kopf)" = "$G_SHA" ]'
# Bereitstellung: Versionsnummern und Prüfliste aus genau dem eingespielten Commit
LISTE="$B/app/api/lib/integritaet-liste.php"
vnr() { python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()[:10])" "$B/app/assets/$1"; }
seite() { curl -fsS "http://127.0.0.1:$WEB_PORT/$1"; }
ok "Release: Seiten mit Versionsnummer = Prüfsumme der ausgelieferten Datei (wie früher im Repository)" 'seite "" | grep -q "assets/frontend.js?v=$(vnr frontend.js)\"" \
  && seite admin/ | grep -q "assets/admin.js?v=$(vnr admin.js)\"" && ! git -C "$B" show HEAD:app/index.html | grep -q "?v="'
vnrp() { python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()[:10])" "$B/$1"; }
ok "Release: auch Modulseiten (eigene Skripte relativ zur Seite) und Dashboard (neben app/, mit in der Prüfliste)" \
  'seite module/qs/ | grep -q "src=\"qs.js?v=$(vnrp app/module/qs/qs.js)\"" && seite module/qs/ | grep -q "href=\"qs.css?v=$(vnrp app/module/qs/qs.css)\"" \
   && seite module/qs/ | grep -q "href=\"../../assets/app.css?v=$(vnr app.css)\"" \
   && grep -q "src=\"dashboard.js?v=$(vnrp dashboard/dashboard.js)\"" "$B/dashboard/index.html" \
   && grep -q "href=\"../assets/app.css?v=$(vnr app.css)\"" "$B/dashboard/index.html" \
   && ! git -C "$B" show HEAD:dashboard/index.html | grep -q "?v=" \
   && grep -q "'"'"'dashboard/index.html'"'"' => \[" "$LISTE" && grep -q "'"'"'dashboard/dashboard.js'"'"' => '"'"'" "$LISTE"'
ok "Release: Prüfliste aus genau diesem Commit, nicht im Repository" 'grep -q "aus Commit $G_SHA" "$LISTE" && head -1 "$LISTE" | grep -q "http_response_code(404)" \
  && [ -z "$(git -C "$B" status --porcelain -- app/api/lib)" ] && python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'


printf '{"release":"%s","ci_ok":["%s","%s"]}' "$X_SHA" "$G_SHA" "$X_SHA" > "$T/state.json"
lauf || true
ok "defekter Release: automatisch zurück auf Vorversion" '[ "$(kopf)" = "$G_SHA" ] && [ "$(st ok)" = False ] && grep -q "zurückgesetzt" "$B/daten/deployment.php"'
ok "defekter Release: nichts aufgeräumt" '! grep -q "image prune" "$T/out.txt"'
ok "Seite nach Rückfall erreichbar" 'curl -fsS "http://127.0.0.1:$WEB_PORT/api/?action=status" | grep -q "\"ok\":true"'
ok "Rückfall: Prüfliste und Versionsnummern wieder für die Vorversion" 'grep -q "aus Commit $G_SHA" "$LISTE" && python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null \
  && seite "" | grep -q "assets/frontend.js?v=$(vnr frontend.js)\""'
lauf || true; ok "defekter Release wird nicht erneut versucht" '[ "$(kopf)" = "$G_SHA" ] && [ "$(cat "$B/.release-abgelehnt")" = "$X_SHA" ]'
# Status nach dem automatischen Rückfall nennt den abgelehnten Release als „vorher“ – der Notfall-Rückfall darf nie dorthin, sondern
# auf den Stand vor dem letzten erfolgreichen Release (.release-vorher schreibt nur ein erfolgreicher Lauf)
ok "automatischer Rückfall: .release-vorher bleibt der Stand vor dem letzten erfolgreichen Release" '[ "$(cat "$B/.release-vorher")" = "$A_SHA" ] && [ "$(st vorher)" = "$X_SHA" ]'
zurueck || true
ok "Notfall-Rückfall nach automatischem Rückfall: auf den Stand vor dem letzten erfolgreichen Release, nie auf den abgelehnten" '[ "$(kopf)" = "$A_SHA" ] && grep -q "Zurückgesetzt auf" "$T/out.txt"'
# Die Sperre des neueren, abgelehnten Release bleibt: sonst spielte der nächste Lauf ihn wieder ein (Notfall-Rückfall still zurückgenommen)
ok "Notfall-Rückfall: Sperre des neueren, abgelehnten Release bleibt stehen" '[ "$(cat "$B/.release-abgelehnt")" = "$X_SHA" ]'
lauf || true
ok "… nächster Lauf nach dem Notfall-Rückfall: abgelehnter Release nicht erneut versucht (keine Sicherung, kein Codewechsel, keine Ausgabe)" '[ "$(kopf)" = "$A_SHA" ] && [ ! -s "$T/out.txt" ]'
git -C "$B" reset -q --hard "$G_SHA"   # Ausgangslage der folgenden Prüfungen unabhängig vom Ergebnis oben

rm -f "$B/.release-abgelehnt"
# daten/ ist im Container beschreibbar: dort angelegte Verweise dürfen den Status (root) nie auf andere Dateien umlenken
echo ORIGINAL > "$T/opfer"; chmod 600 "$T/opfer"; rm -f "$B/daten/deployment.php"
ln -s "$T/opfer" "$B/daten/deployment.php"; ln -s "$T/opfer2" "$B/daten/deployment.php.tmp"
printf '{"release":"%s","ci_ok":["%s"]}' "$X_SHA" "$G_SHA" > "$T/state.json"
lauf || true; ok "Release ohne erfolgreiche CI nicht eingespielt, aber nicht dauerhaft gesperrt (die Antwort kann leer gewesen sein)" '[ "$(kopf)" = "$G_SHA" ] \
  && grep -q "ohne erfolgreiche CI" "$T/out.txt" && [ "$(st ok)" = False ] && [ ! -e "$B/.release-abgelehnt" ]'
ok "nicht eingespielter Release: .release-vorher unverändert (nicht der aktive Stand)" '[ "$(cat "$B/.release-vorher")" = "$A_SHA" ]'
ok "Status folgt keinem Verweis in daten/ (Ziel unverändert, Verweis ersetzt)" '[ "$(cat "$T/opfer")" = ORIGINAL ] && [ "$(stat -c %a "$T/opfer")" = 600 ] && [ ! -e "$T/opfer2" ] \
  && [ ! -L "$B/daten/deployment.php" ] && grep -q "ohne erfolgreiche CI" "$B/daten/deployment.php"'
rm -f "$B/daten/deployment.php.tmp"

printf '{"release":"%s","ci_ok":["%s"]}' "$N_SHA" "$N_SHA" > "$T/state.json"
lauf || true; ok "Commit außerhalb von main abgelehnt" '[ "$(kopf)" = "$G_SHA" ] && grep -q "nicht auf main" "$T/out.txt"'

printf '{"release":"%s","release_branch":"neben","ci_ok":["%s"]}' "$N_SHA" "$N_SHA" > "$T/state.json"
lauf || true; ok "Release-Lauf von einem Nebenzweig ignoriert" '[ "$(kopf)" = "$G_SHA" ]'

# Wochenangebot nur für angemeldete Kunden (Angebots-API antwortet 401) – Release muss trotzdem durchgehen
H_SHA=$(commit repariert x "sed -i 's/ kaputt(//' '$T/src/app/api/index.php'")
printf '%s\n{"rev":1,"offers":[],"stdPublic":false}' '<?php http_response_code(404); exit; ?>' > "$B/daten/angebote.php"
ok "Testvoraussetzung: Angebot verlangt Anmeldung" '[ "$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$WEB_PORT/api/?action=offer")" = 401 ]'
printf '{"release":"%s","ci_ok":["%s"],"ci_leer":2}' "$H_SHA" "$H_SHA" > "$T/state.json"
lauf || true; ok "nicht öffentliches Wochenangebot, GitHub antwortet auf die CI-Abfrage zweimal leer: nachgefragt, Release geht live" '[ "$(kopf)" = "$H_SHA" ] && [ "$(st ok)" = True ]'
rm -f "$B/daten/angebote.php"

# Kein automatischer Rückschritt (Vorfall 03.11.2026: GitHub lieferte einen alten Release-Lauf zuerst, der Server ging zurück)
# Der Release tauscht zugleich die Skripte aus, die ihn gerade einspielen (400 Zeilen verschoben): der Lauf endet mit der alten Fassung
i=0; while [ $i -lt 400 ]; do echo "# verschoben $i"; i=$((i + 1)); done > "$T/zeilen"
verschieben="for f in freigabe-einspielen release-gemeinsam release-zurueck aktualisieren; do sed -i '1r $T/zeilen' '$T/src/deploy/'\$f.sh; done"
V_SHA=$(commit gut2 x "echo '<!-- gut2 -->' >> '$T/src/app/index.html'; $verschieben")
printf '{"laeufe":[{"sha":"%s","t":"2026-10-30T21:52:36Z"},{"sha":"%s","t":"2026-11-03T15:17:18Z"},{"sha":"%s","t":"2026-10-01T08:00:00Z"}],"ci_ok":["%s","%s","%s"]}' \
  "$G_SHA" "$V_SHA" "$A_SHA" "$G_SHA" "$V_SHA" "$A_SHA" > "$T/state.json"
lauf || true; ok "unsortierte Antwort: neuester Release-Lauf nach Startzeit geht live (nicht der erste Eintrag)" '[ "$(kopf)" = "$V_SHA" ] && [ "$(st ok)" = True ] && [ "$(st lauf)" = 11 ]'
ok "… auch wenn er die laufenden Skripte selbst austauscht: kein Vermerk übrig" 'grep -q "^# verschoben 399" "$B/deploy/freigabe-einspielen.sh" && grep -q "Release eingespielt" "$T/out.txt" && [ ! -e "$B/.release-laeuft" ]'
printf '{"laeufe":[{"sha":"%s","t":"2026-10-30T21:52:36Z"}],"ci_ok":["%s"]}' "$G_SHA" "$G_SHA" > "$T/state.json"
N0=$(ls "$B"/sicherungen/daten-*.tar.gz | wc -l)
lauf || true
ok "Release älter als der aktive Stand: nichts eingespielt, nicht gesichert, nicht gesperrt, Status unverändert" '[ "$(kopf)" = "$V_SHA" ] && grep -q "älter als der aktive Stand" "$T/out.txt" \
  && [ "$(ls "$B"/sicherungen/daten-*.tar.gz | wc -l)" = "$N0" ] && [ "$(cat "$B/.release-abgelehnt" 2>/dev/null)" != "$G_SHA" ] && [ "$(st ok)" = True ] && [ "$(st sha)" = "$V_SHA" ] \
  && ! grep -qE "^(compose|docker)" "$T/out.txt"'

# Wartungsmodus eingeschaltet (Angebots-API antwortet 503 mit wartung:true) – Release muss trotzdem durchgehen
W_SHA=$(commit gut3 x "echo '<!-- gut3 -->' >> '$T/src/app/index.html'")
printf '%s\n{"active":true,"message":"Test"}' '<?php http_response_code(404); exit; ?>' > "$B/daten/wartung.php"
ok "Testvoraussetzung: Wartungsmodus aktiv" '[ "$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$WEB_PORT/api/?action=offer")" = 503 ]'
printf '{"release":"%s","ci_ok":["%s"]}' "$W_SHA" "$W_SHA" > "$T/state.json"
lauf || true; ok "Wartungsmodus: Release geht live" '[ "$(kopf)" = "$W_SHA" ] && [ "$(st ok)" = True ]'
ok "nur Code geändert: Container werden nicht neu erstellt" '! grep -qE "^(compose|docker tag)" "$T/out.txt"'
rm -f "$B/daten/wartung.php"
# Aufräumen scheitert (z. B. Docker kurz nicht erreichbar): Release bleibt erfolgreich
touch "$T/prune-fehler"
RC=0; export RC   # in den Prüfausdrücken verwendet
U_SHA=$(commit gut4 x "echo '<!-- gut4 -->' >> '$T/src/app/index.html'")
printf '{"release":"%s","ci_ok":["%s"]}' "$U_SHA" "$U_SHA" > "$T/state.json"
RC=0; lauf || RC=$?
ok "Aufräumen fehlgeschlagen: Release bleibt erfolgreich" '[ "$RC" = 0 ] && [ "$(kopf)" = "$U_SHA" ] && [ "$(st ok)" = True ] \
  && grep -q "Aufräumen alter Images fehlgeschlagen" "$T/out.txt" && [ "$(cat "$B/.release-abgelehnt" 2>/dev/null)" != "$U_SHA" ]'
rm -f "$T/prune-fehler"
# Ergänzungsdatei der Anmeldung geändert (COMPOSE_FILE in .env): Container neu erstellen wie bei docker-compose.yml
C_SHA=$(commit ergaenzung x "echo '# geändert' >> '$T/src/deploy/anmeldung/docker-compose.anmeldung.yml'")
printf '{"release":"%s","ci_ok":["%s"]}' "$C_SHA" "$C_SHA" > "$T/state.json"
lauf || true; ok "Ergänzungsdatei der Anmeldung geändert: Container werden neu erstellt" '[ "$(kopf)" = "$C_SHA" ] && grep -q "^compose up -d --force-recreate" "$T/out.txt"'
# Apache-Konfiguration der Anmeldung geändert (einzeln eingebundene Datei): nur die App neu erstellen, sonst sähe sie die alte Fassung
O_SHA=$(commit apache-oidc x "echo '# geändert' >> '$T/src/deploy/anmeldung/apache-oidc.conf'")
printf '{"release":"%s","ci_ok":["%s"]}' "$O_SHA" "$O_SHA" > "$T/state.json"
lauf || true; ok "Apache-Konfiguration der Anmeldung geändert: nur die App neu erstellt" '[ "$(kopf)" = "$O_SHA" ] && grep -qx "compose up -d --force-recreate app" "$T/out.txt" && ! grep -qx "compose up -d --force-recreate" "$T/out.txt"'

# docker compose up scheitert beim Einspielen (Port belegt, Docker hängt): zurück auf die Vorversion statt Abbruch ohne Prüfung
touch "$T/up-fehler-einmal"
UP_SHA=$(commit compose-up-fehler x "echo '# up' >> '$T/src/docker-compose.yml'")
printf '{"release":"%s","ci_ok":["%s"]}' "$UP_SHA" "$UP_SHA" > "$T/state.json"
RC=0; lauf || RC=$?
ok "compose up scheitert: zurück auf die Vorversion, Status fehlgeschlagen, abgelehnt, .release-vorher unverändert" '[ "$RC" = 1 ] && [ "$(kopf)" = "$O_SHA" ] \
  && [ "$(st ok)" = False ] && [ "$(st sha)" = "$O_SHA" ] && grep -q "zurückgesetzt" "$B/daten/deployment.php" && [ "$(cat "$B/.release-abgelehnt")" = "$UP_SHA" ] \
  && grep -q "Einspielen fehlgeschlagen – zurück auf" "$T/out.txt" && [ "$(grep -c "^compose up -d --force-recreate$" "$T/out.txt")" = 2 ] && [ "$(cat "$B/.release-vorher")" = "$C_SHA" ]'
lauf || true
ok "… nächster Lauf: nicht schon live gemeldet, abgelehnter Stand nicht erneut versucht" '[ "$(kopf)" = "$O_SHA" ] && ! grep -q "^compose" "$T/out.txt"'
touch "$T/up-fehler"
UP2_SHA=$(commit compose-up-fehler-2 x "echo '# up 2' >> '$T/src/docker-compose.yml'")
printf '{"release":"%s","ci_ok":["%s"]}' "$UP2_SHA" "$UP2_SHA" > "$T/state.json"
RC=0; lauf || RC=$?
ok "compose up scheitert auch beim Rückfall: Status Sofort prüfen mit dem tatsächlichen Stand, abgelehnt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$O_SHA" ] \
  && [ "$(st ok)" = False ] && [ "$(st sha)" = "$O_SHA" ] && grep -q "Rückfall auf die Vorversion gescheitert" "$B/daten/deployment.php" \
  && [ "$(cat "$B/.release-abgelehnt")" = "$UP2_SHA" ] && [ "$(cat "$B/.release-vorher")" = "$C_SHA" ]'
rm -f "$T/up-fehler"
RC=0; API_TEST=http://127.0.0.1:9 lauf || RC=$?
ok "… nächster Lauf holt den Rückfall nach, auch ohne GitHub: Container neu, geprüft, Status und Sperre richtig" '[ "$RC" = 1 ] && [ "$(kopf)" = "$O_SHA" ] \
  && grep -qx "compose up -d --force-recreate" "$T/out.txt" && [ "$(st ok)" = False ] && [ "$(st sha)" = "$O_SHA" ] && grep -q "automatisch auf Vorversion zurückgesetzt" "$B/daten/deployment.php" \
  && [ "$(cat "$B/.release-abgelehnt")" = "$UP2_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
rm -f "$B/.release-abgelehnt"

# Lauf mitten im Wechsel abgebrochen (Neustart des Servers, Stromausfall): der nächste holt Container und Prüfung nach
AB_SHA=$(commit abbruch x "echo '# ab' >> '$T/src/docker-compose.yml'")
printf '{"release":"%s","ci_ok":["%s"]}' "$AB_SHA" "$AB_SHA" > "$T/state.json"
# Gegenstelle nimmt die Verbindung an und antwortet nie: der Abruf hat eine Frist
python3 -c "
import socket, sys
s = socket.create_server(('127.0.0.1', 0)); open(sys.argv[1], 'w').write(str(s.getsockname()[1])); s.settimeout(30)
offen = []
while True: offen.append(s.accept())" "$T/haenger-port" 2>/dev/null & HAENGER=$!
i=0; while [ ! -s "$T/haenger-port" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i + 1)); done
git -C "$B" remote set-url origin "http://127.0.0.1:$(cat "$T/haenger-port")/x.git"
RC=0; WA_FRIST=2 lauf || RC=$?
ok "Abruf hängt: Lauf endet nach der Frist, Release nicht gesperrt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$O_SHA" ] && grep -q "ohne Antwort" "$T/out.txt" && [ ! -e "$B/.release-abgelehnt" ]'
kill "$HAENGER" 2>/dev/null || true; git -C "$B" remote set-url origin "$T/origin.git"
echo "up -d --force-recreate" > "$T/abbruch"; RC=0; lauf || RC=$?
ok "Testvoraussetzung: Lauf beim Neuerstellen der Container hart beendet, neuer Stand schon aktiv, kein Status" '[ "$RC" = 137 ] && [ "$(kopf)" = "$AB_SHA" ] && [ "$(st sha)" != "$AB_SHA" ]'
touch "$B/.git/index.lock"   # bleibt nach einem Stromausfall während „git reset“ liegen
RC=0; API_TEST=http://127.0.0.1:9 lauf || RC=$?
ok "abgebrochenes Einspielen: nächster Lauf holt Container und Prüfung nach, auch ohne GitHub" '[ "$RC" = 0 ] && [ "$(kopf)" = "$AB_SHA" ] && grep -qx "compose up -d --force-recreate" "$T/out.txt" \
  && [ "$(st ok)" = True ] && [ "$(st sha)" = "$AB_SHA" ] && [ "$(cat "$B/.release-vorher")" = "$O_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
AD_SHA=$(commit abbruch-defekt x "echo '# ab 2' >> '$T/src/docker-compose.yml'; sed -i 's/^declare(strict_types=1);/declare(strict_types=1); kaputt(/' '$T/src/app/api/index.php'")
printf '{"release":"%s","ci_ok":["%s"]}' "$AD_SHA" "$AD_SHA" > "$T/state.json"
echo "up -d --force-recreate" > "$T/abbruch"; lauf || true
ok "Testvoraussetzung: defekter Release eingespielt und abgebrochen" '[ "$(kopf)" = "$AD_SHA" ] && [ "$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$WEB_PORT/api/?action=status")" = 500 ]'
RC=0; lauf || RC=$?
ok "abgebrochenes Einspielen eines defekten Release: nächster Lauf erkennt es und geht zurück" '[ "$RC" = 1 ] && [ "$(kopf)" = "$AB_SHA" ] && [ "$(st ok)" = False ] \
  && [ "$(cat "$B/.release-abgelehnt")" = "$AD_SHA" ] && [ "$(grep -cx "compose up -d --force-recreate" "$T/out.txt")" = 2 ] && [ "$(cat "$B/.release-vorher")" = "$O_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
# … bzw. der Inhaber nimmt es vorher selbst zurück: auf den Stand vor dem abgebrochenen, nicht zwei Stände (.release-vorher)
rm -f "$B/.release-abgelehnt"; echo "up -d --force-recreate" > "$T/abbruch"; lauf || true
RC=0; zurueck || RC=$?
ok "Notfall-Rückfall nach abgebrochenem Einspielen: auf den Stand davor, nicht den vorvorigen" '[ "$RC" = 0 ] && [ "$(kopf)" = "$AB_SHA" ] && grep -q "Zurückgesetzt auf" "$T/out.txt" \
  && grep -qx "compose up -d --force-recreate" "$T/out.txt" && [ "$(cat "$B/.release-abgelehnt")" = "$AD_SHA" ] && [ "$(st sha)" = "$AB_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
# Liegengebliebener Vermerk, nachdem ein Skript eines älteren Stands (kennt ihn nicht) weitergearbeitet hat: ohne Wirkung
echo "$A_SHA $G_SHA zurueck 0 1" > "$B/.release-laeuft"; lauf || true
ok "Vermerk zu anderen Ständen: verworfen, nichts geändert" '[ "$(kopf)" = "$AB_SHA" ] && [ ! -e "$B/.release-laeuft" ] && ! grep -q "^compose" "$T/out.txt"'
echo "$O_SHA $AB_SHA zurueck 0 1" > "$B/.release-laeuft"; touch -d "+1 minute" "$B/.release-vorher"; lauf || true
ok "Vermerk älter als der letzte erfolgreiche Release: verworfen, kein Rückfall" '[ "$(kopf)" = "$AB_SHA" ] && [ ! -e "$B/.release-laeuft" ] && ! grep -q "^compose" "$T/out.txt"'
touch "$B/.release-vorher"
O_SHA=$(commit abbruch-repariert x "sed -i 's/ kaputt(//' '$T/src/app/api/index.php'")
printf '{"release":"%s","ci_ok":["%s"]}' "$O_SHA" "$O_SHA" > "$T/state.json"; lauf || true; C_SHA=$AB_SHA   # Ausgangslage der folgenden Prüfungen

# Sicherung vor dem Release mit dem Skript des NEUEN Commits (ein defektes altes Skript blockiert die Korrektur nicht)
ok "temporäres Sicherungsskript steht in .gitignore" 'git -C "$REPO" check-ignore -q deploy/.sichern-release.sh'
K_SHA=$(commit sichern-kaputt x "sed -i 's/^set -eu\$/set -eu; echo kaputt; exit 3/' '$T/src/deploy/sichern.sh'")
printf '{"release":"%s","ci_ok":["%s"]}' "$K_SHA" "$K_SHA" > "$T/state.json"
lauf || true
ok "neues Sicherungsskript defekt: nicht eingespielt" '[ "$(kopf)" = "$O_SHA" ] && [ "$(st ok)" = False ] && grep -q "Sicherung vor dem Release fehlgeschlagen" "$B/daten/deployment.php" && [ ! -e "$B/deploy/.sichern-release.sh" ]'
ok "Sicherung fehlgeschlagen: .release-vorher unverändert" '[ "$(cat "$B/.release-vorher")" = "$C_SHA" ]'
git -C "$B" reset -q --hard "$K_SHA"   # Lage wie im Betrieb: aktiver Stand mit defektem Sicherungsskript
ok "Testvoraussetzung: aktives Sicherungsskript defekt" '! sh "$B/deploy/sichern.sh" --jetzt >/dev/null 2>&1'
F_SHA=$(commit sichern-repariert x "sed -i 's/^set -eu; echo kaputt; exit 3\$/set -eu/' '$T/src/deploy/sichern.sh'")
anzahl() { find "$B/sicherungen" -maxdepth 1 -name 'daten-*.tar.gz' | wc -l; }
N0=0; export N0   # in den Prüfausdrücken verwendet
N0=$(anzahl)
printf '{"release":"%s","ci_ok":["%s"]}' "$F_SHA" "$F_SHA" > "$T/state.json"
lauf || true
ok "altes Sicherungsskript defekt, neues funktioniert: Release geht live" '[ "$(kopf)" = "$F_SHA" ] && [ "$(st ok)" = True ] && [ "$(anzahl)" -gt "$N0" ]'
ok "temporäres Sicherungsskript danach entfernt" '[ ! -e "$B/deploy/.sichern-release.sh" ]'
M_SHA=$(commit ohne-sichern x "git -C '$T/src' rm -q deploy/sichern.sh")
N0=$(anzahl)
printf '{"release":"%s","ci_ok":["%s"]}' "$M_SHA" "$M_SHA" > "$T/state.json"
lauf || true
ok "neuer Commit ohne Sicherungsskript: vorhandenes Skript sichert" '[ "$(kopf)" = "$M_SHA" ] && [ "$(st ok)" = True ] && [ "$(anzahl)" -gt "$N0" ]'
R_SHA=$(commit sichern-zurueck x "git -C '$T/src' checkout HEAD~1 -- deploy/sichern.sh")
N0=$(anzahl)
printf '{"release":"%s","ci_ok":["%s"]}' "$R_SHA" "$R_SHA" > "$T/state.json"
lauf || true
ok "aktiver Stand ohne Sicherungsskript: Skript des neuen Commits sichert" '[ "$(kopf)" = "$R_SHA" ] && [ "$(st ok)" = True ] && [ "$(anzahl)" -gt "$N0" ]'
# Werkzeug der Dateiablage ebenfalls aus dem neuen Commit (sonst wirkt eine Korrektur am Werkzeug erst ein Release später)
ok "temporäres Werkzeug der Dateiablage steht in .gitignore" 'git -C "$REPO" check-ignore -q deploy/.dateien_sichern-release.py'
KW_SHA=$(commit werkzeug-kaputt x "sed -i '1i import sys; sys.exit(\"kaputt\")' '$T/src/deploy/dateien_sichern.py'")
printf '{"release":"%s","ci_ok":["%s"]}' "$KW_SHA" "$KW_SHA" > "$T/state.json"
lauf || true
ok "neues Werkzeug der Dateiablage defekt: nicht eingespielt, temporäre Dateien entfernt" '[ "$(kopf)" = "$R_SHA" ] && [ "$(st ok)" = False ] \
  && grep -q "Sicherung vor dem Release fehlgeschlagen" "$B/daten/deployment.php" && [ ! -e "$B/deploy/.dateien_sichern-release.py" ] && [ ! -e "$B/deploy/.sichern-release.sh" ]'
git -C "$B" reset -q --hard "$KW_SHA"   # Lage wie im Betrieb: aktiver Stand mit defektem Werkzeug
FW_SHA=$(commit werkzeug-repariert x "sed -i '1d' '$T/src/deploy/dateien_sichern.py'")
N0=$(anzahl)
printf '{"release":"%s","ci_ok":["%s"]}' "$FW_SHA" "$FW_SHA" > "$T/state.json"
lauf || true
ok "altes Werkzeug defekt, neues funktioniert: Release sichert mit dem neuen und geht live" '[ "$(kopf)" = "$FW_SHA" ] && [ "$(st ok)" = True ] && [ "$(anzahl)" -gt "$N0" ] \
  && [ ! -e "$B/deploy/.dateien_sichern-release.py" ]'

# Anwendungs-Image (deploy/image): nur mit aktiver Ergänzungsdatei (COMPOSE_FILE in .env) bauen
I0_SHA=$(commit image-ohne-anmeldung x "echo '# Update 1' >> '$T/src/deploy/image/Dockerfile'")
printf '{"release":"%s","ci_ok":["%s"]}' "$I0_SHA" "$I0_SHA" > "$T/state.json"
lauf || true
ok "Image geändert ohne COMPOSE_FILE: kein Bau, keine neuen Container" '[ "$(kopf)" = "$I0_SHA" ] && [ "$(st ok)" = True ] && ! grep -qE "^(compose|docker tag)" "$T/out.txt"'
cp "$B/.env" "$T/env.ohne"
printf 'COMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' >> "$B/.env"
I_SHA=$(commit image x "echo '# Update 2' >> '$T/src/deploy/image/Dockerfile'")
printf '{"release":"%s","ci_ok":["%s"]}' "$I_SHA" "$I_SHA" > "$T/state.json"
lauf || true
ok "Image geändert mit COMPOSE_FILE: gebaut, umgetaggt, alle Container mit diesem Image neu erstellt (ADR-007, auch postausgang)" '[ "$(kopf)" = "$I_SHA" ] && [ "$(st ok)" = True ] \
  && grep -q "^compose build --pull app \[STAFL_APP_VERSION=release-neu\]" "$T/out.txt" \
  && grep -q "^docker tag stafl-app:lokal stafl-app:release-vorher" "$T/out.txt" && grep -q "^docker tag stafl-app:release-neu stafl-app:lokal" "$T/out.txt" \
  && grep -qx "compose up -d --force-recreate app app-mitarbeiter postausgang" "$T/out.txt"'
ok "Image mit dem neuen Bauplan gebaut, bevor der Code wechselt" 'grep -q "^bau-stand $I0_SHA app-alt # Update 2" "$T/out.txt"'
J_SHA=$(commit nur-code x "echo '<!-- j -->' >> '$T/src/app/index.html'")
printf '{"release":"%s","ci_ok":["%s"]}' "$J_SHA" "$J_SHA" > "$T/state.json"
lauf || true
ok "nur Code geändert mit COMPOSE_FILE: kein Bau, keine neuen Container" '[ "$(kopf)" = "$J_SHA" ] && [ "$(st ok)" = True ] && ! grep -qE "^(compose|docker tag)" "$T/out.txt"'
touch "$T/bau-fehler"
P_SHA=$(commit image-baufehler x "echo '# Update 3' >> '$T/src/deploy/image/Dockerfile'")
N0=$(anzahl)
printf '{"release":"%s","ci_ok":["%s"]}' "$P_SHA" "$P_SHA" > "$T/state.json"
lauf || true
ok "Image-Bau fehlgeschlagen: nicht eingespielt, Status ok:false" '[ "$(kopf)" = "$J_SHA" ] && [ "$(st ok)" = False ] && grep -q "nicht gebaut werden" "$B/daten/deployment.php" \
  && ! grep -qE "^(compose up|docker)" "$T/out.txt" && git -C "$B" diff --quiet HEAD -- deploy docker-compose.yml && [ "$(anzahl)" = "$N0" ]'
ok "Image-Bau fehlgeschlagen: nicht dauerhaft abgelehnt" '[ "$(cat "$B/.release-abgelehnt" 2>/dev/null)" != "$P_SHA" ]'
rm -f "$T/bau-fehler"
lauf || true
ok "nach Bau-Fehler: nächster Lauf spielt ein" '[ "$(kopf)" = "$P_SHA" ] && [ "$(st ok)" = True ] && grep -q "^docker tag stafl-app:release-neu stafl-app:lokal" "$T/out.txt"'
Q_SHA=$(commit image-defekt x "echo '# Update 4' >> '$T/src/deploy/image/Dockerfile'; sed -i 's/^declare(strict_types=1);/declare(strict_types=1); kaputt(/' '$T/src/app/api/index.php'")
printf '{"release":"%s","ci_ok":["%s"]}' "$Q_SHA" "$Q_SHA" > "$T/state.json"
lauf || true
ok "Image geändert, Release defekt: zurück, altes Image wieder aktiv" '[ "$(kopf)" = "$P_SHA" ] && [ "$(st ok)" = False ] && grep -q "zurückgesetzt" "$B/daten/deployment.php" \
  && grep -q "^docker tag stafl-app:release-vorher stafl-app:lokal" "$T/out.txt" && [ "$(grep -cx "compose up -d --force-recreate app app-mitarbeiter postausgang" "$T/out.txt")" = 2 ]'
# release-vorher hielt danach das Image von P (aktiv), nicht das von J (.release-vorher): der Notfall-Rückfall auf J baut J's Image
zurueck || true
ok "… Notfall-Rückfall danach: Image aus dem Bauplan des vorherigen Stands gebaut, nicht das aktive für dessen Code getaggt" '[ "$(kopf)" = "$J_SHA" ] \
  && grep -q "release-vorher fehlt" "$T/out.txt" && grep -qx "bau-stand $P_SHA app-alt # Update 2" "$T/out.txt" && ! grep -q "^docker tag" "$T/out.txt"'
git -C "$B" reset -q --hard "$P_SHA"   # Ausgangslage der folgenden Prüfungen
S_SHA=$(commit repariert2 x "sed -i 's/ kaputt(//' '$T/src/app/api/index.php'")
printf '{"release":"%s","ci_ok":["%s"]}' "$S_SHA" "$S_SHA" > "$T/state.json"
lauf || true
ok "reparierter Release mit Image geht live" '[ "$(kopf)" = "$S_SHA" ] && [ "$(st ok)" = True ]'
IA_SHA=$(commit image-abbruch x "echo '# Update 4b' >> '$T/src/deploy/image/Dockerfile'")
printf '{"release":"%s","ci_ok":["%s"]}' "$IA_SHA" "$IA_SHA" > "$T/state.json"
echo "tag stafl-app:release-neu stafl-app:lokal" > "$T/abbruch"; lauf || true
ok "Testvoraussetzung: beim Umtaggen abgebrochen, alter Code, altes Image gemerkt" '[ "$(kopf)" = "$S_SHA" ] && grep -q "^docker tag stafl-app:lokal stafl-app:release-vorher" "$T/out.txt" && [ -e "$B/.release-laeuft" ]'
lauf || true
ok "vor dem Codewechsel abgebrochen: nachgeholt, das gemerkte alte Image dabei nicht mit dem neuen überschrieben" '[ "$(kopf)" = "$IA_SHA" ] && [ "$(st ok)" = True ] \
  && grep -q "^docker tag stafl-app:release-neu stafl-app:lokal" "$T/out.txt" && ! grep -q "^docker tag stafl-app:lokal" "$T/out.txt" && [ "$(cat "$B/.release-vorher")" = "$S_SHA" ]'
# Zwei Anwendungs-Container (ADR-007): nur die Apache-Konfiguration der Anmeldung geändert → nur die Mitarbeiter-Hosts neu
OA_SHA=$(commit apache-oidc-2 x "echo '# geändert 2' >> '$T/src/deploy/anmeldung/apache-oidc.conf'")
printf '{"release":"%s","ci_ok":["%s"]}' "$OA_SHA" "$OA_SHA" > "$T/state.json"
lauf || true
ok "COMPOSE_FILE, Apache-Konfiguration der Anmeldung geändert: nur app-mitarbeiter neu erstellt" '[ "$(kopf)" = "$OA_SHA" ] && [ "$(st ok)" = True ] \
  && grep -qx "compose up -d --force-recreate app-mitarbeiter" "$T/out.txt" && ! grep -qE "^compose up -d --force-recreate( app)?$" "$T/out.txt"'
# Härtung der Kundenseite (kunde-php.ini, kunde-apache.conf, ebenfalls einzeln eingebunden): nur deren Container neu, sonst
# meldete das Release Erfolg und die Kundenseite liefe mit der alten Fassung weiter
KP_SHA=$(commit kunde-php x "echo '; geändert' >> '$T/src/deploy/anmeldung/kunde-php.ini'")
printf '{"release":"%s","ci_ok":["%s"]}' "$KP_SHA" "$KP_SHA" > "$T/state.json"
lauf || true
ok "Härtung der Kundenseite geändert (kunde-php.ini): nur app neu erstellt" '[ "$(kopf)" = "$KP_SHA" ] && [ "$(st ok)" = True ] && [ "$(grep "^compose up" "$T/out.txt")" = "compose up -d --force-recreate app" ]'
zurueck || true
ok "… ebenso beim Notfall-Rückfall" '[ "$(kopf)" = "$OA_SHA" ] && [ "$(grep "^compose up" "$T/out.txt")" = "compose up -d --force-recreate app" ]'
rm -f "$B/.release-abgelehnt"
OA_SHA=$(commit kunde-apache x "echo '# geändert' >> '$T/src/deploy/anmeldung/kunde-apache.conf'; echo '# geändert 3' >> '$T/src/deploy/anmeldung/apache-oidc.conf'")
printf '{"release":"%s","ci_ok":["%s"]}' "$OA_SHA" "$OA_SHA" > "$T/state.json"
lauf || true
ok "Apache-Konfiguration beider Seiten geändert (kunde-apache.conf, apache-oidc.conf): beide neu erstellt, sonst nichts" '[ "$(kopf)" = "$OA_SHA" ] \
  && [ "$(grep "^compose up" "$T/out.txt")" = "compose up -d --force-recreate app app-mitarbeiter" ]'
# Einstellungen der Virenprüfung (deploy/virenpruefung): die beiden Dienste lesen sie nur beim Start
OA_SHA=$(commit viren-conf x "mkdir -p '$T/src/deploy/virenpruefung'; echo '# geändert' >> '$T/src/deploy/virenpruefung/clamd.conf'")
printf '{"release":"%s","ci_ok":["%s"]}' "$OA_SHA" "$OA_SHA" > "$T/state.json"
lauf || true
ok "Einstellungen der Virenprüfung geändert: nur ihre beiden Dienste neu erstellt" '[ "$(kopf)" = "$OA_SHA" ] && [ "$(st ok)" = True ] \
  && [ "$(grep "^compose up" "$T/out.txt")" = "compose up -d --force-recreate virenscanner virensignaturen" ]'
# Mitarbeiter-Hosts antworten nach dem Einspielen nicht (eigener Container ausgefallen): zurück, obwohl die Kundenseite antwortet
MT_SHA=$(commit ma-tot x "echo '<!-- ma -->' >> '$T/src/app/index.html'")
printf '{"release":"%s","ci_ok":["%s"]}' "$MT_SHA" "$MT_SHA" > "$T/state.json"
MA_URL_TEST="http://127.0.0.1:9" lauf || true
ok "COMPOSE_FILE, Mitarbeiter-Hosts antworten nicht: Release zurückgesetzt und nicht erneut versucht" '[ "$(kopf)" = "$OA_SHA" ] && [ "$(st ok)" = False ] \
  && [ "$(cat "$B/.release-abgelehnt")" = "$MT_SHA" ] && grep -q "Healthcheck fehlgeschlagen" "$T/out.txt"'
lauf || true
ok "… danach mit erreichbaren Mitarbeiter-Hosts: abgelehnter Stand wird nicht erneut versucht" '[ "$(kopf)" = "$OA_SHA" ]'
E_SHA=$(commit image-und-ergaenzung x "echo '# Update 5' >> '$T/src/deploy/image/Dockerfile'; echo '# geändert 2' >> '$T/src/deploy/anmeldung/docker-compose.anmeldung.yml'")
printf '{"release":"%s","ci_ok":["%s"]}' "$E_SHA" "$E_SHA" > "$T/state.json"
lauf || true
ok "Image und Ergänzungsdatei geändert: gebaut, alle Container neu erstellt" '[ "$(kopf)" = "$E_SHA" ] && [ "$(st ok)" = True ] \
  && grep -q "^compose build --pull app" "$T/out.txt" && grep -qx "compose up -d --force-recreate" "$T/out.txt" && ! grep -qE "^compose up -d --force-recreate app" "$T/out.txt"'

# Manueller Notfall-Rückfall (deploy/release-zurueck.sh): Container und Image wie beim automatischen Rückfall
zurueck_lage() { # aktiv vorher: Lage wie nach einem erfolgreichen Release von <vorher> auf <aktiv>
  git -C "$B" reset -q --hard "$1"
  printf '%s\n{"ok":true,"sha":"%s","vorher":"%s"}' '<?php http_response_code(404); exit; ?>' "$1" "$2" > "$B/daten/deployment.php"
  printf '%s\n' "$2" > "$B/.release-vorher"
  rm -f "$B/.release-abgelehnt" "$B/.release-laeuft"
}
ZC_SHA=$(commit rueck-ergaenzung x "echo '# rueck' >> '$T/src/deploy/anmeldung/docker-compose.anmeldung.yml'")
ZI_SHA=$(commit rueck-image x "echo '# Rueck 1' >> '$T/src/deploy/image/Dockerfile'")
git -C "$B" fetch -q origin main
zurueck_lage "$ZC_SHA" "$E_SHA"; zurueck || true
ok "Notfall-Rückfall, Ergänzungsdatei unterscheidet sich: alle Container neu erstellt" '[ "$(kopf)" = "$E_SHA" ] && grep -qx "compose up -d --force-recreate" "$T/out.txt" \
  && ! grep -qE "^(docker|compose build)" "$T/out.txt" && [ "$(cat "$B/.release-abgelehnt")" = "$ZC_SHA" ]'
ok "Notfall-Rückfall: Status nennt den aktiven Stand" '[ "$(st ok)" = False ] && [ "$(st sha)" = "$E_SHA" ] && grep -q "Von Hand" "$B/daten/deployment.php"'
zurueck || true; ok "Notfall-Rückfall erneut: nichts mehr zu tun" '[ "$(kopf)" = "$E_SHA" ] && grep -q "bereits aktiv" "$T/out.txt"'
# docker compose up scheitert beim Notfall-Rückfall: nie als erledigt melden, erneuter Aufruf bzw. nächster Lauf vollendet ihn
zurueck_lage "$ZC_SHA" "$E_SHA"; touch "$T/up-fehler-einmal"; RC=0; zurueck || RC=$?
ok "Notfall-Rückfall, Container lassen sich nicht neu erstellen: Fehler und nächster Schritt genannt" '[ "$RC" = 1 ] && grep -q "NICHT FERTIG" "$T/out.txt" && ! grep -q "Zurückgesetzt auf" "$T/out.txt"'
RC=0; zurueck || RC=$?
ok "… erneuter Aufruf erstellt die Container neu" '[ "$RC" = 0 ] && [ "$(kopf)" = "$E_SHA" ] && grep -qx "compose up -d --force-recreate" "$T/out.txt" && grep -q "Zurückgesetzt auf" "$T/out.txt" \
  && [ "$(cat "$B/.release-abgelehnt")" = "$ZC_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
zurueck_lage "$ZC_SHA" "$E_SHA"; touch "$T/up-fehler-einmal" "$B/.release-modus"; zurueck || true
printf '#!/bin/sh\necho "$*" >> "%s/systemctl.txt"\n' "$T" > "$T/systemctl"; chmod +x "$T/systemctl"
printf '[Unit]\nDescription=x\n\n[Service]\nType=oneshot\nExecStart=/x\n' > "$T/wochenangebot-update.service"; export WA_UNITS="$T"
RC=0; PATH="$T:$PATH" SKRIPT=aktualisieren.sh lauf || RC=$?
ok "… oder der nächste Lauf des Timers (aktualisieren.sh)" '[ "$RC" = 1 ] && [ "$(kopf)" = "$E_SHA" ] && grep -qx "compose up -d --force-recreate" "$T/out.txt" \
  && [ "$(cat "$B/.release-abgelehnt")" = "$ZC_SHA" ] && [ ! -e "$B/.release-laeuft" ]'
ok "aktualisieren.sh trägt die Gesamtfrist in eine ältere Unit nach" '[ "$(sed -n "/^\[Service\]/,\$p" "$T/wochenangebot-update.service" | grep -cx "TimeoutStartSec=2h")" = 1 ] && grep -qx daemon-reload "$T/systemctl.txt"'
# Notfall-Rückfall, während ein Release noch geprüft wird: wartet dessen Ende ab
PA_SHA=$(commit parallel x "echo '<!-- parallel -->' >> '$T/src/app/index.html'")
printf '{"release":"%s","ci_ok":["%s"]}' "$PA_SHA" "$PA_SHA" > "$T/state.json"
im_test() { i=0; while [ "$(kopf)" != "$PA_SHA" ] && [ $i -lt 600 ]; do sleep 0.1; i=$((i + 1)); done; }   # Codewechsel des Laufs im Hintergrund abwarten
zurueck_lage "$E_SHA" "$OA_SHA"
AUS="$T/lauf.txt" PAUSE_TEST=0.5 MA_URL_TEST="http://127.0.0.1:9" lauf & LAUF=$!
im_test; RC=0; PATH="$T:$PATH" SKRIPT=aktualisieren.sh lauf || RC=$?
ok "Gesamtfrist nur einmal eingetragen" '[ "$(grep -c "^TimeoutStartSec=" "$T/wochenangebot-update.service")" = 1 ] && [ "$(grep -cx daemon-reload "$T/systemctl.txt")" = 1 ]'
ok "zweiter Lauf des Timers während eines Release: tut nichts" '[ "$RC" = 0 ] && grep -q "Ein anderer Lauf" "$T/out.txt"'
RC=0; zurueck || RC=$?; wait "$LAUF" || true
ok "Notfall-Rückfall, während ein Release geprüft und dann selbst zurückgenommen wird: kein zweiter Schritt zurück" '[ "$RC" = 1 ] && [ "$(kopf)" = "$E_SHA" ] \
  && grep -q "wird gerade eingespielt und geprüft" "$T/out.txt" && grep -q "nichts weiter geändert" "$T/out.txt" && [ "$(st sha)" = "$E_SHA" ] && [ "$(cat "$B/.release-vorher")" = "$OA_SHA" ]'
zurueck_lage "$E_SHA" "$OA_SHA"
AUS="$T/lauf.txt" PAUSE_TEST=1 lauf & LAUF=$!
im_test; RC=0; zurueck || RC=$?; wait "$LAUF" || true
ok "Notfall-Rückfall, während ein Release erfolgreich geprüft wird: genau ein Stand zurück, Status nennt ihn" '[ "$RC" = 0 ] && grep -q "Release eingespielt" "$T/lauf.txt" && [ "$(kopf)" = "$E_SHA" ] \
  && [ "$(cat "$B/.release-vorher")" = "$E_SHA" ] && [ "$(st sha)" = "$E_SHA" ] && [ "$(st ok)" = False ] && [ "$(cat "$B/.release-abgelehnt")" = "$PA_SHA" ]'
( cd "$B" && exec 8> .release-sperre && flock 8 && exec sleep 60 ) & HALTER=$!
i=0; while flock -n "$B/.release-sperre" true && [ $i -lt 100 ]; do sleep 0.1; i=$((i + 1)); done
zurueck_lage "$ZC_SHA" "$E_SHA"; RC=0; WA_WARTEN=1 zurueck || RC=$?
ok "Notfall-Rückfall, anderer Lauf wird nicht fertig: nichts geändert, Weg genannt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$ZC_SHA" ] && grep -q "systemctl stop wochenangebot-update.service" "$T/out.txt"'
kill "$HALTER"; wait "$HALTER" 2>/dev/null || true; rm -f "$B/.release-modus"
# Ziel des Notfall-Rückfalls nur aus .release-vorher – daten/deployment.php kann der Container ändern
zurueck_lage "$ZC_SHA" "$E_SHA"; printf '%s\n{"vorher":"%s"}' '<?php http_response_code(404); exit; ?>' "$X_SHA" > "$B/daten/deployment.php"; zurueck || true
ok "Notfall-Rückfall: Ziel aus .release-vorher, verändertes daten/deployment.php ohne Wirkung" '[ "$(kopf)" = "$E_SHA" ]'
zurueck_lage "$ZC_SHA" "$E_SHA"; rm -f "$B/.release-vorher"; printf '%s\n{"vorher":"%s"}' '<?php http_response_code(404); exit; ?>' "$N_SHA" > "$B/daten/deployment.php"; RC=0; zurueck || RC=$?
ok "Übergang ohne .release-vorher: Stand aus daten/deployment.php nur, wenn Vorgänger des aktiven Stands" '[ "$RC" != 0 ] && [ "$(kopf)" = "$ZC_SHA" ] && grep -q "kein Vorgänger" "$T/out.txt"'
zurueck_lage "$ZC_SHA" "$E_SHA"; rm -f "$B/.release-vorher"; zurueck || true
ok "Übergang ohne .release-vorher: Vorgänger aus daten/deployment.php mit Hinweis" '[ "$(kopf)" = "$E_SHA" ] && grep -q ".release-vorher fehlt" "$T/out.txt"'
rm -f "$T/kein-vorher"   # wie nach einem erfolgreichen Release: bisheriges Image gemerkt
zurueck_lage "$ZI_SHA" "$ZC_SHA"; zurueck || true
ok "Notfall-Rückfall, Image unterscheidet sich: gemerktes Image wieder aktiv, nur die Container mit diesem Image neu erstellt" '[ "$(kopf)" = "$ZC_SHA" ] \
  && grep -qx "docker tag stafl-app:release-vorher stafl-app:lokal" "$T/out.txt" && grep -qx "compose up -d --force-recreate app app-mitarbeiter postausgang" "$T/out.txt" \
  && ! grep -qx "compose up -d --force-recreate" "$T/out.txt" && ! grep -q "^compose build" "$T/out.txt" && ! grep -q "image prune" "$T/out.txt"'
touch "$T/tag-fehler"; rm -f "$T/kein-vorher"
zurueck_lage "$ZI_SHA" "$ZC_SHA"; RC=0; zurueck || RC=$?
ok "Notfall-Rückfall, gemerktes Image lässt sich nicht taggen: Abbruch ohne Codewechsel" '[ "$RC" != 0 ] && [ "$(kopf)" = "$ZI_SHA" ] \
  && grep -q "Rückfall abgebrochen" "$T/out.txt" && ! grep -qE "^compose (up|build)" "$T/out.txt" && git -C "$B" diff --quiet HEAD && [ ! -e "$B/.release-abgelehnt" ]'
rm -f "$T/tag-fehler"
touch "$T/kein-vorher"
zurueck_lage "$ZI_SHA" "$ZC_SHA"; zurueck || true
ok "Notfall-Rückfall, gemerktes Image fehlt: Meldung, Bau aus dem alten Bauplan vor dem Codewechsel" '[ "$(kopf)" = "$ZC_SHA" ] \
  && grep -q "release-vorher fehlt" "$T/out.txt" && grep -qx "compose build app" "$T/out.txt" && grep -qx "bau-stand $ZI_SHA app-alt # Update 5" "$T/out.txt" \
  && grep -qx "compose up -d --force-recreate app app-mitarbeiter postausgang" "$T/out.txt"'
touch "$T/bau-fehler"
zurueck_lage "$ZI_SHA" "$ZC_SHA"; RC=0; zurueck || RC=$?
ok "Notfall-Rückfall, Bau scheitert: Abbruch ohne Codewechsel" '[ "$RC" != 0 ] && [ "$(kopf)" = "$ZI_SHA" ] && grep -q "Rückfall abgebrochen" "$T/out.txt" \
  && ! grep -q "^compose up" "$T/out.txt" && git -C "$B" diff --quiet HEAD && [ ! -e "$B/.release-abgelehnt" ]'
rm -f "$T/bau-fehler" "$T/kein-vorher"
cp "$T/env.ohne" "$B/.env"
zurueck_lage "$ZI_SHA" "$ZC_SHA"; zurueck || true
ok "Notfall-Rückfall, Image unterscheidet sich ohne COMPOSE_FILE: weder Tag noch Bau noch neue Container" '[ "$(kopf)" = "$ZC_SHA" ] && ! grep -qE "^(compose|docker)" "$T/out.txt"'
# Trennstufe (ADR-007): Daten weiter getrennt, als der vorherige Stand kennt – dort bräche jeder Speicherzugriff ab
T4_SHA=$(commit trennstufe-4 x "sed -i 's/^const DATEN_TRENNSTUFE = [0-9]*;/const DATEN_TRENNSTUFE = 4;/' '$T/src/app/api/lib/datenbereiche-liste.php'")
T5_SHA=$(commit trennstufe-5 x "git -C '$T/src' checkout HEAD~1 -- app/api/lib/datenbereiche-liste.php")
git -C "$B" fetch -q origin main
mkdir -p "$B/daten-intern"; echo 5 > "$B/daten-intern/.daten-intern"; echo 5 > "$B/daten/.daten-getrennt"
zurueck_lage "$T5_SHA" "$T4_SHA"; RC=0; zurueck || RC=$?
ok "Notfall-Rückfall, Daten weiter getrennt als der vorherige Stand: Abbruch ohne Änderung, Weg genannt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$T5_SHA" ] \
  && grep -q "kennt nur Stufe 4" "$T/out.txt" && grep -q "daten-trennen.sh zusammenfuehren" "$T/out.txt" && [ ! -e "$B/.release-abgelehnt" ] \
  && ! grep -qE "^(compose|docker)" "$T/out.txt" && git -C "$B" diff --quiet HEAD'
rm "$B/daten/.daten-getrennt"   # Kennzeichen außen fehlt (daten/ ist im Container beschreibbar): maßgeblich bleibt das innere
zurueck_lage "$T5_SHA" "$T4_SHA"; RC=0; zurueck || RC=$?
ok "… auch wenn nur daten-intern das Kennzeichen trägt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$T5_SHA" ] && grep -q "Stufe 5" "$T/out.txt"'
# Unlesbares Kennzeichen: nie eine Stufe annehmen (bisher galt „1“ – Rückfall auf Stufe 4 erlaubt, obwohl die Daten Stufe 5 sind)
echo fünf > "$B/daten-intern/.daten-intern"
zurueck_lage "$T5_SHA" "$T4_SHA"; RC=0; zurueck || RC=$?
ok "Notfall-Rückfall, Kennzeichen der Trennung unlesbar: Abbruch ohne Änderung, Weg genannt" '[ "$RC" = 1 ] && [ "$(kopf)" = "$T5_SHA" ] \
  && grep -q "daten-intern/.daten-intern unlesbar" "$T/out.txt" && grep -q "daten-trennen.sh status" "$T/out.txt" && [ ! -e "$B/.release-abgelehnt" ] \
  && ! grep -qE "^(compose|docker)" "$T/out.txt" && git -C "$B" diff --quiet HEAD'
echo 4 > "$B/daten-intern/.daten-intern"; echo 4 > "$B/daten/.daten-getrennt"
zurueck_lage "$T5_SHA" "$T4_SHA"; zurueck || true
ok "Notfall-Rückfall, Daten auf der Stufe des vorherigen Stands: Rückfall wie bisher" '[ "$(kopf)" = "$T4_SHA" ] && grep -q "Zurückgesetzt auf" "$T/out.txt"'
rm -rf "$B/daten-intern" "$B/daten/.daten-getrennt"

# Bereitstellung: geänderte Datei → neue Adresse (Browser lädt sie sofort), nur aus Git-Objekten, Nachholen, Übergang
git -C "$B" reset -q --hard "$ZC_SHA"; python3 "$B/deploy/bereitstellen.py" >/dev/null
V0=$(vnr frontend.js); export V0   # in den Prüfausdrücken verwendet
JS_SHA=$(commit js-geaendert x "echo '/* neu */' >> '$T/src/app/assets/frontend.js'")
printf '{"release":"%s","ci_ok":["%s"]}' "$JS_SHA" "$JS_SHA" > "$T/state.json"
lauf || true
ok "Skript geändert: Seite verweist nach dem Release auf eine neue Adresse" '[ "$(kopf)" = "$JS_SHA" ] && [ "$(vnr frontend.js)" != "$V0" ] \
  && seite "" | grep -q "assets/frontend.js?v=$(vnr frontend.js)\"" && ! seite "" | grep -q "frontend.js?v=$V0"'
# Veränderungen im Arbeitsordner werden nie in die Liste übernommen und nicht überschrieben (Dateiprüfung meldet sie)
cp "$LISTE" "$T/liste.vorher"
echo "/* fremd */" >> "$B/app/assets/theme.js"; echo "<?php system(\$_GET['c']);" > "$B/app/api/hinten.php"
rm "$LISTE"; RC=0; python3 "$B/deploy/bereitstellen.py" > "$T/out.txt" 2>&1 || RC=$?
ok "Bereitstellung liest den Commit: veränderte/neue Dateien nicht in der Liste, nicht überschrieben" 'cmp -s "$LISTE" "$T/liste.vorher" && ! grep -q hinten.php "$LISTE" \
  && grep -q "fremd" "$B/app/assets/theme.js" && [ "$RC" = 1 ] && grep -q "assets/theme.js: weicht vom Commit ab" "$T/out.txt"'
ok "Prüfung erkennt die Veränderung" '! python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'
git -C "$B" checkout -q -- app/assets/theme.js; rm -f "$B/app/api/hinten.php"
# Fehlende Liste und Seiten ohne Nummern (z. B. erster Release noch mit dem alten Skript, „git reset“ von Hand) nachholen
git -C "$B" checkout -q -- app/index.html app/admin/index.html; rm "$LISTE"
ok "Testvoraussetzung: Liste fehlt, Seiten ohne Versionsnummern" '[ ! -e "$LISTE" ] && ! seite "" | grep -q "?v=" && ! python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'
python3 "$B/deploy/bereitstellen.py" > "$T/out.txt" 2>&1
ok "fehlende Liste und Nummern nachgeholt (identisch)" 'cmp -s "$LISTE" "$T/liste.vorher" && seite "" | grep -q "frontend.js?v=$(vnr frontend.js)\"" && grep -q "Bereitgestellt für" "$T/out.txt"'
python3 "$B/deploy/bereitstellen.py" > "$T/out.txt" 2>&1
ok "erneuter Aufruf ohne Abweichung: schreibt nichts, meldet nichts" '[ ! -s "$T/out.txt" ]'
# Verzeichnis-Verweis im eingespielten Stand: der Schreibpfad der Prüfliste entsteht lexikalisch und darf nie aus dem
# Programmordner herausführen (beide Schreibwege; wie tests/deploy/test_sichern.sh für die Dateien selbst)
mkdir -p "$T/opfer-ordner"; cp -r "$T/src/app" "$T/app-verweis"
rm -rf "$T/app-verweis/api/lib"; ln -s "$T/opfer-ordner" "$T/app-verweis/api/lib"
RC=0; python3 "$B/deploy/bereitstellen.py" --verzeichnis "$T/app-verweis" > "$T/out.txt" 2>&1 || RC=$?
ok "--verzeichnis mit Verzeichnis-Verweis: Abbruch, nichts außerhalb des Ordners geschrieben" '[ "$RC" != 0 ] && grep -q "liegt außerhalb" "$T/out.txt" \
  && [ -z "$(ls -A "$T/opfer-ordner")" ]'
rm "$T/app-verweis/api/lib"; cp -r "$T/src/app/api/lib" "$T/app-verweis/api/lib"
RC=0; python3 "$B/deploy/bereitstellen.py" --verzeichnis "$T/app-verweis" > "$T/out.txt" 2>&1 || RC=$?
ok "--verzeichnis ohne Verweis: Gegenprobe schreibt die Prüfliste wie bisher" '[ "$RC" = 0 ] && grep -q "Prüfliste" "$T/app-verweis/api/lib/integritaet-liste.php"'
rm -rf "$T/app-verweis"
mv "$B/app/api/lib" "$T/lib.weg"; ln -s "$T/opfer-ordner" "$B/app/api/lib"
RC=0; python3 "$B/deploy/bereitstellen.py" > "$T/out.txt" 2>&1 || RC=$?
ok "Server-Weg mit Verzeichnis-Verweis: Abbruch, nichts außerhalb von app/ geschrieben" '[ "$RC" != 0 ] && grep -q "liegt außerhalb" "$T/out.txt" \
  && [ -z "$(ls -A "$T/opfer-ordner")" ]'
rm "$B/app/api/lib"; mv "$T/lib.weg" "$B/app/api/lib"; rmdir "$T/opfer-ordner"
ok "Server-Weg danach wieder in Ordnung" 'python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'
# Dashboard neben app/: Abweichungen dort lassen Prüfliste und Seiten unter app/ unberührt
mv "$B/dashboard/index.html" "$T/dashboard-index.weg"; rm "$LISTE"; RC=0; python3 "$B/deploy/bereitstellen.py" > "$T/out.txt" 2>&1 || RC=$?
ok "Dashboard-Seite fehlt: Prüfliste trotzdem geschrieben, Abweichung gemeldet" '[ "$RC" = 1 ] && cmp -s "$LISTE" "$T/liste.vorher" && grep -q "dashboard/index.html: fehlt" "$T/out.txt"'
mv "$T/dashboard-index.weg" "$B/dashboard/index.html"
ok "Dashboard wieder vollständig: Prüfung ohne Abweichung" 'python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'
ok "aktualisieren.sh holt die Bereitstellung vor dem Release-Modus nach" 'awk "!b && /^ *python3 deploy.bereitstellen.py/{b=NR} /^ *exec sh deploy.freigabe-einspielen.sh/{f=NR} END{exit !(b && f && b < f)}" "$B/deploy/aktualisieren.sh"'
# Übergang: Stand mit Liste und Nummern im Repository (vor der Umstellung) ↔ Stand ohne
ALT_SHA=$(commit alt-mit-liste x "cd '$T/src' && python3 deploy/bereitstellen.py --verzeichnis app >/dev/null && git add -f app/api/lib/integritaet-liste.php")
NEU_SHA=$(commit neu-ohne-liste x "cd '$T/src' && git rm -q --cached app/api/lib/integritaet-liste.php && rm app/api/lib/integritaet-liste.php && python3 werkzeuge/asset_versionen.py --setzen >/dev/null && echo '<!-- neu -->' >> app/index.html")
printf '{"release":"%s","ci_ok":["%s"]}' "$ALT_SHA" "$ALT_SHA" > "$T/state.json"
lauf || true
ok "Stand mit eigener Liste: unverändert aus dem Commit, nichts erzeugt" '[ "$(kopf)" = "$ALT_SHA" ] && [ "$(st ok)" = True ] && git -C "$B" diff --quiet HEAD \
  && ! grep -q "aus Commit" "$LISTE" && python3 "$B/deploy/bereitstellen.py" --pruefen | grep -q "selbst mit"'
printf '{"release":"%s","ci_ok":["%s"]}' "$NEU_SHA" "$NEU_SHA" > "$T/state.json"
lauf || true
ok "danach Stand ohne Liste: Liste erzeugt, Nummern gesetzt" '[ "$(kopf)" = "$NEU_SHA" ] && [ "$(st ok)" = True ] && grep -q "aus Commit $NEU_SHA" "$LISTE" \
  && seite "" | grep -q "frontend.js?v=$(vnr frontend.js)\"" && python3 "$B/deploy/bereitstellen.py" --pruefen >/dev/null'
zurueck || true
ok "Notfall-Rückfall auf den Stand mit Liste: dessen Liste und Seiten wieder aktiv" '[ "$(kopf)" = "$ALT_SHA" ] && git -C "$B" diff --quiet HEAD && ! grep -q "aus Commit" "$LISTE" \
  && [ -z "$(git -C "$B" status --porcelain --ignored -- app/api/lib)" ]'
H_SHA=$ALT_SHA   # aktueller Stand für die folgenden Prüfungen

# ---------- Container-Updates ohne Freigabe (nächtlicher Lauf, deploy/server-updates.sh → freigabe-einspielen.sh automatik) ----------
digest() { grep -oE 'php:8\.3-apache@sha256:[0-9a-f]{64}' "$T/src/docker-compose.yml" | cut -d: -f3; }
neue_digests() { printf "cd '%s' && git grep -l %s | xargs sed -i s/%s/%s/g" "$T/src" "$(digest)" "$(digest)" "$1"; }   # wie werkzeuge/images_aktualisieren.py
stand_json() { printf '{"release":"%s","ci_ok":["%s","%s"],"auftraege":[["%s","%s"]]}' "$1" "$1" "$2" "$3" "$4" > "$T/state.json"; }
auto() { ARG_TEST=automatik lauf; }
letzte() { find "$B/sicherungen" -maxdepth 1 -name 'daten-*.tar.gz' | sort | tail -1; }   # Zahl bleibt gleich: 30 werden behalten
nachweis() { echo "Vollständig geprüft (Stand $(git -C "$T/src" rev-parse "$1^{tree}"))"; }
AB_SHA=$(commit automatik-basis x "echo '<!-- basis -->' >> '$T/src/app/index.html'")
printf 'COMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' >> "$B/.env"
stand_json "$AB_SHA" "$AB_SHA" - -; lauf || true
auto; ok "Automatik ohne neuen Stand: nichts zu tun" '[ "$(kopf)" = "$AB_SHA" ] && grep -q "nichts Neues" "$T/out.txt"'
AD_SHA=$(commit neue-digests x "$(neue_digests "$(printf 'd%.0s' $(seq 64))")")
stand_json "$AB_SHA" "$AD_SHA" "$(nachweis "$AD_SHA")" success; lauf
ok "neue Digests auf main ohne Freigabe: der normale Lauf spielt sie nicht ein" '[ "$(kopf)" = "$AB_SHA" ] && [ ! -s "$T/out.txt" ]'
T0=$(st t); export T0
stand_json "$AB_SHA" "$AB_SHA" "$(nachweis "$AD_SHA")" success; auto
ok "Automatik, CI noch nicht fertig: nichts eingespielt, kein Fehlerstatus" '[ "$(kopf)" = "$AB_SHA" ] && grep -q "noch nicht vollständig" "$T/out.txt" && [ "$(st t)" = "$T0" ] && [ "$(cat "$B/.release-abgelehnt" 2>/dev/null)" != "$AD_SHA" ]'
stand_json "$AB_SHA" "$AD_SHA" "Statische Prüfungen" success; auto
ok "Automatik, grüner CI-Lauf ohne Nachweis der vollständigen Prüfung: nichts eingespielt" '[ "$(kopf)" = "$AB_SHA" ] && grep -q "noch nicht vollständig" "$T/out.txt"'
stand_json "$AB_SHA" "$AD_SHA" "$(nachweis "$AB_SHA")" success; auto
ok "Automatik, Prüfung für einen anderen Inhalt: nichts eingespielt" '[ "$(kopf)" = "$AB_SHA" ]'
stand_json "$AB_SHA" "$AD_SHA" "$(nachweis "$AD_SHA")" failure; auto
ok "Automatik, Prüfung gescheitert: nichts eingespielt" '[ "$(kopf)" = "$AB_SHA" ]'
stand_json "$AB_SHA" "$AD_SHA" "$(nachweis "$AD_SHA")" success; LETZTE=$(letzte); export LETZTE; auto
ok "Automatik: geprüfte neue Digests gehen ohne Freigabe live, mit Sicherung, neuem Anwendungs-Image und neuen Containern" '[ "$(kopf)" = "$AD_SHA" ] && [ "$(st ok)" = True ] \
  && [ "$(letzte)" != "$LETZTE" ] && grep -q "^compose build --pull app" "$T/out.txt" && grep -qx "compose up -d --force-recreate" "$T/out.txt" && grep -q "^php:8.3-apache .* → dddddddddddd$" "$T/out.txt"'
ok "Automatik: im Modul Sicherheit als automatisch erkennbar, Rückfallstand gemerkt" 'st meldung | grep -q "automatisch" && [ "$(cat "$B/.release-vorher")" = "$AB_SHA" ]'
lauf; ok "normaler Lauf danach: bleibt auf dem neuen Stand, ohne alle 2 Minuten etwas zu melden" '[ "$(kopf)" = "$AD_SHA" ] && [ ! -s "$T/out.txt" ]'
AC_SHA=$(commit code-und-mehr x "echo '<!-- Programmcode -->' >> '$T/src/app/index.html'")
stand_json "$AB_SHA" "$AC_SHA" "Prüfung aus Pull Request übernommen" success; auto
ok "Automatik, Programmcode auf main: nie ohne Freigabe, auch mit grüner CI" '[ "$(kopf)" = "$AD_SHA" ] && grep -q "wartet auf die Freigabe des Inhabers" "$T/out.txt"'
AE_SHA=$(commit digests-nach-code x "$(neue_digests "$(printf 'e%.0s' $(seq 64))")")
stand_json "$AB_SHA" "$AE_SHA" "$(nachweis "$AE_SHA")" success; auto
ok "Automatik, neue Digests hinter nicht freigegebenem Programmcode: nehmen ihn nicht mit" '[ "$(kopf)" = "$AD_SHA" ] && grep -q "wartet auf die Freigabe" "$T/out.txt"'
stand_json "$AE_SHA" "$AE_SHA" - -; lauf || true
ok "nach der Freigabe geht beides live, wieder als freigegeben" '[ "$(kopf)" = "$AE_SHA" ] && [ -z "$(st meldung)" ]'
AF_SHA=$(commit defekte-digests x "$(neue_digests "$(printf 'f%.0s' $(seq 64))")")
stand_json "$AE_SHA" "$AF_SHA" "Prüfung aus Pull Request übernommen" success; RC=0; KC_URL_TEST="http://127.0.0.1:9/" PAUSE_TEST=0.02 auto || RC=$?
ok "Automatik, Anmeldung antwortet danach nicht: zurück auf den alten Stand" '[ "$RC" = 1 ] && [ "$(kopf)" = "$AE_SHA" ] && [ "$(st ok)" = False ] && [ "$(cat "$B/.release-abgelehnt")" = "$AF_SHA" ]'
auto; ok "… und nicht jede Nacht erneut" '[ "$(kopf)" = "$AE_SHA" ] && grep -q "schon einmal zurückgenommen" "$T/out.txt"'
printf '#!/bin/sh\n[ "$1" = show ] && echo activating\nexit 0\n' > "$T/systemctl"
AG_SHA=$(commit waehrend-der-nacht x "echo '<!-- nacht -->' >> '$T/src/app/index.html'")
stand_json "$AG_SHA" "$AG_SHA" - -; touch "$B/.release-modus"; PATH="$T:$PATH" SKRIPT=aktualisieren.sh lauf
ok "Release während der nächtlichen Updates: wartet deren Ende ab" '[ "$(kopf)" = "$AE_SHA" ] && grep -q "Nächtliche Updates laufen" "$T/out.txt"'
printf '#!/bin/sh\n[ "$1" = show ] && echo inactive\nexit 0\n' > "$T/systemctl"
PATH="$T:$PATH" SKRIPT=aktualisieren.sh lauf || true
ok "… danach geht er live" '[ "$(kopf)" = "$AG_SHA" ]'

# ---------- Anmeldung der Mitarbeiter (Keycloak) nach einem freigegebenen Release ----------
# Der Ersatz „antwortet“, solange $T/kc existiert; kc-nach-up bestimmt, was nach dem Neustart der Container gilt ($1 = aktiver Commit)
kc_release() { KC_SHA=$(commit "$1" x "echo '# $1' >> '$T/src/deploy/anmeldung/docker-compose.anmeldung.yml'"); stand_json "$KC_SHA" "$KC_SHA" - -; RC=0; }
kc_lauf() { KC_URL_TEST="file://$T/kc" PAUSE_TEST="${KC_PAUSE:-0.02}" lauf || RC=$?; }
KA_SHA=$AG_SHA; export KA_SHA; touch "$T/kc"   # KA_SHA in den Prüfausdrücken verwendet
kc_release keycloak-startet-nicht; echo "[ \"\$1\" = $KC_SHA ] && rm -f '$T/kc' || touch '$T/kc'" > "$T/kc-nach-up"; kc_lauf
ok "Release, Keycloak startet danach nicht: zurück auf den alten Stand, Grund im Status, nicht erneut versucht" '[ "$RC" = 1 ] && [ "$(kopf)" = "$KA_SHA" ] && [ "$(st ok)" = False ] \
  && st meldung | grep -q "Anmeldung der Mitarbeiter antwortet nicht.*automatisch auf Vorversion zurückgesetzt" && [ "$(cat "$B/.release-abgelehnt")" = "$KC_SHA" ] && [ -e "$T/kc" ] && [ ! -e "$B/.release-laeuft" ]'
kc_release keycloak-bleibt-aus; echo "rm -f '$T/kc'" > "$T/kc-nach-up"; kc_lauf
ok "… antwortet sie auch nach dem Rückfall nicht: Status verlangt sofortige Prüfung" '[ "$RC" = 1 ] && [ "$(kopf)" = "$KA_SHA" ] && st meldung | grep -q "Anmeldung der Mitarbeiter (Keycloak) antwortet aber nicht. Sofort prüfen!"'
kc_release anmeldung-vorher-gestoert; kc_lauf
ok "Release, Anmeldung schon vorher gestört: bleibt live, Hinweis im Status, keine Sperre" '[ "$RC" = 0 ] && [ "$(kopf)" = "$KC_SHA" ] && [ "$(st ok)" = True ] \
  && st meldung | grep -q "schon vor dem Release nicht. Sofort prüfen!" && [ "$(cat "$B/.release-abgelehnt" 2>/dev/null)" != "$KC_SHA" ]'
kc_release repariert-die-anmeldung; echo "touch '$T/kc'" > "$T/kc-nach-up"; kc_lauf
ok "Release repariert die gestörte Anmeldung: live, ohne Hinweis" '[ "$RC" = 0 ] && [ "$(kopf)" = "$KC_SHA" ] && [ "$(st ok)" = True ] && [ -z "$(st meldung)" ]'
kc_release keycloak-startet-langsam; echo "rm -f '$T/kc'; (exec 8>&- >/dev/null 2>&1; sleep 2; touch '$T/kc') &" > "$T/kc-nach-up"; KC_PAUSE=0.2 kc_lauf
ok "Keycloak antwortet erst nach einer Weile: der Release wartet und bleibt live" '[ "$RC" = 0 ] && [ "$(kopf)" = "$KC_SHA" ] && [ "$(st ok)" = True ] && [ -z "$(st meldung)" ]'
KA_SHA=$KC_SHA; kc_release abbruch-dann-keycloak-aus; rm -f "$T/kc-nach-up"; echo "up -d --force-recreate" > "$T/abbruch"; kc_lauf
rm -f "$T/kc"; echo "[ \"\$1\" = $KC_SHA ] && rm -f '$T/kc' || touch '$T/kc'" > "$T/kc-nach-up"; RC=0; kc_lauf
ok "abgebrochener Release, beim Nachholen antwortet die Anmeldung nicht: zurück auf den alten Stand" '[ "$RC" = 1 ] && [ "$(kopf)" = "$KA_SHA" ] && [ "$(st ok)" = False ] && [ -e "$T/kc" ]'
cp "$T/env.ohne" "$B/.env"; rm -f "$T/kc" "$T/kc-nach-up"
kc_release ohne-zentrale-anmeldung; kc_lauf
ok "ohne Ergänzungsdatei der Anmeldung: Keycloak wird nicht geprüft" '[ "$RC" = 0 ] && [ "$(kopf)" = "$KC_SHA" ] && [ "$(st ok)" = True ] && [ -z "$(st meldung)" ]'
H_SHA=$KC_SHA

# Active SQLite must never be silently opened by an old file-only release.
# … der Release ändert zugleich das Image (COMPOSE_FILE aktiv): abgelehnt vor Bau, Sicherung und Umtaggen – sonst liefe der
# Rückfall mit einem release-vorher, das nie für diesen Versuch gemerkt wurde
L_SHA=$(commit ohne-sqlite x "rm '$T/src/app/api/storage.php'; echo '# Update L' >> '$T/src/deploy/image/Dockerfile'")
kill "$WEB_PID"; wait "$WEB_PID" 2>/dev/null || true
python3 "$B/deploy/datenbank.py" migrate "$B/daten" --offline >/dev/null
(cd "$B/app" && exec php -d opcache.enable=0 -S 127.0.0.1:$WEB_PORT >/dev/null 2>&1) & WEB_PID=$!
printf '{"release":"%s","ci_ok":["%s"]}' "$L_SHA" "$L_SHA" > "$T/state.json"
printf 'COMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' >> "$B/.env"; N0=$(anzahl)
lauf || true
ok "SQLite: inkompatiblen Release vor Codewechsel abweisen (Status fehlgeschlagen, nicht alle 2 Minuten erneut)" '[ "$(kopf)" = "$H_SHA" ] && grep -q "SQLite aktiv" "$T/out.txt" \
  && [ "$(st ok)" = False ] && [ "$(cat "$B/.release-abgelehnt")" = "$L_SHA" ]'
ok "SQLite: abgelehnt vor Image-Bau, Sicherung und Umtaggen (kein Rückfallweg)" '! grep -qE "^(compose|docker)" "$T/out.txt" && [ "$(anzahl)" = "$N0" ] \
  && ! grep -q "zurück auf" "$T/out.txt" && git -C "$B" diff --quiet HEAD -- deploy docker-compose.yml'
cp "$T/env.ohne" "$B/.env"
printf '%s\n{"vorher":"%s"}' '<?php http_response_code(404); exit; ?>' "$L_SHA" > "$B/daten/deployment.php"
printf '%s\n' "$L_SHA" > "$B/.release-vorher"; rm -f "$B/.release-abgelehnt"   # hier zählt nur die Sperre wegen SQLite
sh "$B/deploy/release-zurueck.sh" > "$T/out.txt" 2>&1 || true
ok "SQLite: auch manueller Code-Rückfall ist gesperrt" '[ "$(kopf)" = "$H_SHA" ] && grep -q "SQLite aktiv" "$T/out.txt"'

echo "$PASS/$((PASS + FAIL)) passed"
[ "$FAIL" -eq 0 ]
