#!/bin/sh
# Test der Notfallwerkzeuge (wartung-aus, ip-freigabe-aus, notfall-aus, passwort-zuruecksetzen): Sie laufen im Container, der alle
# Daten sieht – mit der Ergänzungsdatei der Anmeldung app-mitarbeiter (nach der Datentrennung, ADR-007 Stufe 2a, sieht die
# Kundenseite interne Daten wie Nutzer oder Modulstatus nicht mehr), sonst app. Platzhalter für docker, Wegwerf-Ordner. Danach mit
# echtem PHP: jeder Eingriff steht im Protokoll (passwort-zuruecksetzen: eigener Test, notfall-aus: E2E-Gruppe notfall).
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
AUS=""
export AUS
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
printf '#!/bin/sh\necho "docker $*" >> "%s/aufrufe"\ncat > /dev/null\n' "$T" > "$T/docker"; chmod +x "$T/docker"
export DOCKER="$T/docker"
mkdir -p "$T/i/deploy"
for w in wartung-aus ip-freigabe-aus notfall-aus passwort-zuruecksetzen; do cp "$REPO/deploy/$w.sh" "$REPO/deploy/$w.php" "$T/i/deploy/"; done
for ART in ohne mit; do
  if [ "$ART" = mit ]; then printf 'DOMAIN=x\nCOMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' > "$T/i/.env"; D=app-mitarbeiter
  else printf 'DOMAIN=x\n' > "$T/i/.env"; D=app; fi
  : > "$T/aufrufe"
  (cd "$T/i" && sh deploy/wartung-aus.sh && sh deploy/ip-freigabe-aus.sh && sh deploy/notfall-aus.sh --streng-behalten && sh deploy/passwort-zuruecksetzen.sh admin) >/dev/null
  AUS=$(cat "$T/aufrufe")
  export D
  ok "$ART Ergänzungsdatei: alle vier Werkzeuge im Dienst $D" '[ "$(grep -c "^docker compose exec -T -u www-data.* $D php" "$T/aufrufe")" = 4 ] && grep -q "NOTFALL_AUS=streng $D php" "$T/aufrufe" && [ "$(wc -l < "$T/aufrufe")" = 4 ]'
done
mkdir -p "$T/daten"
G='<?php http_response_code(404); exit; ?>'
printf '%s\n{"ipEnabled":true,"adminIps":["192.0.2.1"],"geoEnabled":false}' "$G" > "$T/daten/sicherheit.php"
printf '%s\n{"active":true}' "$G" > "$T/daten/wartung.php"
printf '%s\n{"wartung":{"hr.intern":{"active":true}}}' "$G" > "$T/daten/module.php"
werkzeug() { DATA_DIR="$T/daten" php "$REPO/deploy/$1.php" 2>&1; }
protokoll() { cat "$T"/daten/protokoll/*.php 2>/dev/null; }
AUS=$(werkzeug ip-freigabe-aus; echo; werkzeug wartung-aus; echo; protokoll)
ok "ip-freigabe-aus: ausgeschaltet, Eintrag nennt nur, was an war" 'grep -q "\"ipEnabled\":false" "$T/daten/sicherheit.php" && protokoll | grep -q "Auf dem Server ausgeschaltet: IP-Freigabe Eingabebereich\""'
ok "wartung-aus: beendet, Eintrag nennt die Bereiche" 'grep -q "\"active\":false" "$T/daten/wartung.php" && protokoll | grep -q "Wartung auf dem Server beendet: Angebot · [^,\"]*, HR"'
ok "Einträge nennen das Werkzeug" '[ "$(protokoll | grep -o "Notfallwerkzeug (Server)" | wc -l)" = 2 ]'
AUS=$(werkzeug ip-freigabe-aus; echo; werkzeug wartung-aus; echo; protokoll)
ok "zweiter Aufruf ohne Wirkung: kein weiterer Eintrag" '[ "$(protokoll | grep -o "Notfallwerkzeug (Server)" | wc -l)" = 2 ] && echo "$AUS" | grep -q "Keine Wartung aktiv"'
echo "Notfallwerkzeuge: $PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
