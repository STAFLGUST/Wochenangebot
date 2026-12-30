#!/usr/bin/env bash
# Virenprüfung (GR-113) mit dem echten ClamAV – Einstellungen genau aus deploy/anmeldung/docker-compose.anmeldung.yml und
# deploy/virenpruefung/. Mit nachgebautem Scanner prüft tests/e2e/test_virenpruefung.py die Anwendung.
#
# Signaturen: aus dem Image clamav/clamav:<Fassung> (enthält sie). virensignaturen holt sie von einem Spiegel im Testnetz, nicht
# vom Server des Herstellers – der bittet darum, in automatischen Läufen nicht jedes Mal alles zu laden.
#
# Prüft: der Scanner wartet ohne Signaturen, ohne neu zu starten; virensignaturen lädt sie ohne Sonderrechte; danach nimmt der
# Scanner Dateien an; beide laufen ohne root und Sonderrechte mit nur lesbarem Dateisystem; der Scanner erreicht das Internet nicht
# und schreibt die Signaturen nie; Befehle zum Beenden sind aus; über die Bibliothek der Anwendung: Testvirus (auch im ZIP und
# hinter anderem Inhalt) erkannt, gewöhnliche Dateien ohne Fund, zu tief verschachtelte und zu große Dateien „unvollstaendig“, größte Datei rechtzeitig fertig.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
ANM="$REPO/deploy/anmeldung/docker-compose.anmeldung.yml"
BILD="$(sed -n 's/^ *image: *\(clamav\/clamav:[^ ]*\).*$/\1/p' "$ANM" | sort -u)"
MIT_SIGNATUREN="${BILD%%_base@*}"
PHP="$(sed -n 's/^ *image: *\(php:[^ ]*\).*$/\1/p' "$REPO/docker-compose.yml")"
CADDY="$(sed -n 's/^ *image: *\(caddy:[^ ]*\).*$/\1/p' "$REPO/docker-compose.yml")"
P="wa-viren-$$"
T="$(mktemp -d)"
PASS=0; FAIL=0; AUS=""
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; printf '%s\n' "$AUS" | tail -8 | sed 's/^/    /'; fi; }
dc() { docker compose --project-directory "$T" -p "$P" --env-file "$T/.env" -f "$REPO/docker-compose.yml" -f "$ANM" "$@"; }
aufraeumen() {
  docker rm -f "$P-spiegel" >/dev/null 2>&1 || true
  dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker volume rm "$P-spiegel" >/dev/null 2>&1 || true
  rm -rf "$T"
}
trap aufraeumen EXIT
ok "beide Dienste nutzen dasselbe Image" '[ "$(printf "%s\n" "$BILD" | wc -l)" = 1 ] && [ -n "$BILD" ]'

mkdir -p "$T/deploy/virenpruefung"
cp "$REPO/deploy/virenpruefung/clamd.conf" "$T/deploy/virenpruefung/"
sed 's|^DatabaseMirror .*|DatabaseMirror http://spiegel|' "$REPO/deploy/virenpruefung/freshclam.conf" > "$T/deploy/virenpruefung/freshclam.conf"
ok "Signaturen im Betrieb vom Hersteller" 'grep -qx "DatabaseMirror database.clamav.net" "$REPO/deploy/virenpruefung/freshclam.conf" && grep -qx "DatabaseMirror http://spiegel" "$T/deploy/virenpruefung/freshclam.conf"'
for v in STAFL_APP_VERSION OIDC_SECRET_DASHBOARD OIDC_SECRET_ANGEBOT OIDC_CRYPTO_DASHBOARD OIDC_CRYPTO_ANGEBOT KC_DB_PASSWORD; do echo "$v=nur-test"; done > "$T/.env"
printf "DOMAIN=angebot-stafl.de\nVIREN_CPUS=%s\n" "$(nproc)" >> "$T/.env"   # Docker lehnt mehr Kerne ab, als da sind

for b in "$BILD" "$MIT_SIGNATUREN" "$PHP" "$CADDY"; do docker image inspect "$b" >/dev/null 2>&1 || docker pull -q "$b" >/dev/null; done

# ---------- Ohne Signaturen ----------
dc up -d --no-deps virenscanner >/dev/null 2>&1
sleep 8
S="$(dc ps -q virenscanner)"
AUS="$(docker inspect "$S" --format '{{.State.Status}} {{.RestartCount}} {{.State.Health.Status}}')"
ok "ohne Signaturen wartet der Scanner, ohne neu zu starten" '[ "$AUS" = "running 0 starting" ]'

# ---------- Signaturen laden ----------
docker run --rm --user 0 -v "$P-spiegel:/z" --entrypoint sh "$MIT_SIGNATUREN" -c 'cp /var/lib/clamav/*.cvd /var/lib/clamav/*.sign /z/ && chmod a+r /z/*' >/dev/null
dc up --no-start --no-deps virensignaturen >/dev/null 2>&1   # legt das Netz an
docker run -d --name "$P-spiegel" --network "${P}_signaturen" --network-alias spiegel -v "$P-spiegel:/srv:ro" "$CADDY" caddy file-server --root /srv --listen :80 >/dev/null
dc up -d --no-deps virensignaturen >/dev/null 2>&1
F="$(dc ps -q virensignaturen)"
for _ in $(seq 60); do docker exec "$S" sh -c 'ls /var/lib/clamav/main.c?d /var/lib/clamav/daily.c?d' >/dev/null 2>&1 && break; sleep 2; done
AUS="$(docker logs "$F" 2>&1)"
ok "virensignaturen lädt alle Signaturen" 'docker exec "$S" sh -c "ls /var/lib/clamav/main.c?d /var/lib/clamav/daily.c?d /var/lib/clamav/bytecode.c?d" >/dev/null 2>&1'
for _ in $(seq 60); do docker exec "$S" sh -c 'echo PING | nc -w 5 127.0.0.1 3310' 2>/dev/null | grep -q PONG && break; sleep 2; done
AUS="$(docker logs "$S" 2>&1)"
ok "danach startet der Scanner von selbst" 'docker exec "$S" sh -c "echo PING | nc -w 5 127.0.0.1 3310" | grep -q PONG'
ok "die Einstellungen enthalten nichts, das clamd nicht kennt" '! printf "%s\n" "$AUS" | grep -qE "^(ERROR|WARNING)|[Dd]eprecated"'
sleep 3
AUS="$(docker inspect "$F" --format '{{.State.Status}} {{.RestartCount}}'; docker exec "$F" ps 2>&1; docker logs "$F" 2>&1 | tail -4)"
ok "virensignaturen sieht danach weiter regelmäßig nach" '[ "$(printf "%s\n" "$AUS" | head -1)" = "running 0" ] && printf "%s" "$AUS" | grep -q "freshclam --daemon"'

# ---------- Härtung ----------
for d in "$S" "$F"; do
  AUS="$(docker inspect "$d" --format '{{.Config.User}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CapDrop}} {{.HostConfig.CapAdd}} {{.HostConfig.SecurityOpt}} {{.HostConfig.PortBindings}} {{.HostConfig.Privileged}}'; docker exec "$d" sh -c 'grep -E "CapEff|NoNewPrivs" /proc/1/status; id -u; touch /probe; touch /tmp/a && echo tmp-schreibbar' 2>&1)"
  ok "$(docker inspect "$d" --format '{{index .Config.Labels "com.docker.compose.service"}}'): ohne root und Sonderrechte, nur lesbar, kein Port" \
    'printf "%s" "$AUS" | grep -q "^clamav true \[ALL\] \[\] \[no-new-privileges:true\] map\[\] false" && printf "%s" "$AUS" | grep -qE "CapEff:.0+$" && printf "%s" "$AUS" | grep -qE "NoNewPrivs:.1$" && printf "%s" "$AUS" | grep -q "^100$" && printf "%s" "$AUS" | grep -q "Read-only file system" && printf "%s" "$AUS" | grep -q tmp-schreibbar'
done
AUS="$(docker exec "$S" sh -c 'touch /var/lib/clamav/x; nc -w 4 1.1.1.1 443 </dev/null && echo OFFEN; nslookup database.clamav.net 2>&1 && echo NAME; true' 2>&1)"
ok "Scanner: Signaturen nur lesbar, kein Weg ins Internet" 'printf "%s" "$AUS" | grep -q "Read-only file system" && ! printf "%s" "$AUS" | grep -qE "OFFEN|^NAME"'
AUS="$(for b in nSHUTDOWN nRELOAD nSTATS; do docker exec "$S" sh -c "echo $b | nc -w 5 127.0.0.1 3310"; done)"
ok "Scanner lässt sich über das Netzwerk nicht beenden" '[ "$(printf "%s\n" "$AUS" | grep -c "COMMAND UNAVAILABLE")" = 3 ] && [ "$(docker inspect "$S" --format "{{.State.Status}}")" = running ]'

# ---------- Mit der Bibliothek der Anwendung ----------
cp -r "$REPO/tests/fixtures/data-seed" "$T/daten"; chmod -R a+rwX "$T/daten"
cat > "$T/probe.php" <<'PHP'
<?php
const WA_API = true; const WA_CLI = true;
$_SERVER['REMOTE_ADDR'] = '127.0.0.1';
require '/app/api/lib/laden.php';
$virus = 'X5O!P%@AP[4\PZX54(P^)7CC)7}$' . 'EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*';
/* ZIP ohne Kompression mit einem Eintrag */
$zip = function (string $name, string $inhalt): string {
    $kopf = pack('v', 20) . pack('vvvv', 0, 0, 0, 33) . pack('VVV', crc32($inhalt), strlen($inhalt), strlen($inhalt)) . pack('vv', strlen($name), 0);
    $lokal = "PK\x03\x04" . $kopf . $name . $inhalt;
    $verz = "PK\x01\x02" . pack('v', 20) . $kopf . pack('vvvVV', 0, 0, 0, 0, 0) . $name;
    return $lokal . $verz . "PK\x05\x06" . pack('vvvvVVv', 0, 0, 1, 1, strlen($verz), strlen($lokal), 0);
};
$tief = $zip('a.txt', 'innen'); for ($i = 0; $i < 30; $i++) $tief = $zip('i.zip', $tief);
$datei = function (string ...$teile) { $f = fopen('/tmp/probe.bin', 'w+b'); foreach ($teile as $t) fwrite($f, $t); rewind($f); return $f; };
$gross = random_bytes(1 << 20);
$viel = fn(int $mb) => array_map(fn($i) => substr($gross, $i) . substr($gross, 0, $i), range(1, $mb));
$out = ['stand' => viren_stand(), 'testvirus' => viren_testen(true), 'gewoehnlich' => viren_testen(false)];
$out['zip'] = viren_scannen($datei($zip('Rechnung.com', $virus)));
$out['zip-im-zip'] = viren_scannen($datei($zip('x.zip', $zip('Rechnung.com', $virus))));
$out['tief'] = viren_scannen($datei($tief));
$out['hinten'] = viren_scannen($datei($zip('Film.mp4', implode('', $viel(100))), '')) === ['sauber', ''] ? viren_scannen($datei("%PDF-1.4\n", ...[...$viel(3), $zip('z.com', $virus)])) : 'vorab falsch';
$t = microtime(true);
$out['groesste'] = viren_scannen($datei("\0\0\0\x18ftypmp42\0\0\0\0mp42isom", ...$viel(249)));
$out['sekunden'] = round(microtime(true) - $t, 1);
$out['zu-gross'] = viren_scannen($datei(...$viel(262)));
echo json_encode($out, JSON_UNESCAPED_UNICODE);
PHP
AUS="$(docker run --rm --network "${P}_viren" -e WA_VIRENPRUEFUNG=virenscanner:3310 -v "$REPO/app:/app:ro" -v "$T/daten:/app/data" -v "$T/probe.php:/probe.php:ro" "$PHP" php -d memory_limit=1G /probe.php 2>"$T/fehler.txt" || cat "$T/fehler.txt")"
wert() { printf '%s' "$AUS" | python3 -c 'import json, sys; d = json.load(sys.stdin); assert eval(sys.argv[1])' "$1" 2>/dev/null; }
ok "Zustand: Signaturen und ihr Datum lesbar" 'wert "d[\"stand\"][\"stufe\"] in (\"ok\", \"warn\") and \"Signaturen vom\" in d[\"stand\"][\"text\"]"'
ok "Testvirus erkannt, gewöhnliche Datei ohne Fund" 'wert "d[\"testvirus\"][0] == \"fund\" and \"icar\" in d[\"testvirus\"][1].lower() and d[\"gewoehnlich\"] == [\"sauber\", \"\"]"'
ok "Testvirus im ZIP und im ZIP im ZIP erkannt" 'wert "d[\"zip\"][0] == \"fund\" and d[\"zip-im-zip\"][0] == \"fund\""'
ok "Testvirus in einem Archiv hinter dem Inhalt einer Datei erkannt" 'wert "d[\"hinten\"][0] == \"fund\""'
ok "zu tief verschachtelt und zu groß: unvollständig statt ohne Fund" 'wert "d[\"tief\"][0] == \"unvollstaendig\" and d[\"zu-gross\"] == [\"unvollstaendig\", \"StreamMaxLength\"]"'
ok "größte erlaubte Datei (250 MB) rechtzeitig geprüft ($(printf '%s' "$AUS" | sed -n 's/.*"sekunden":\([0-9.]*\).*/\1/p') s)" 'wert "d[\"groesste\"] == [\"sauber\", \"\"] and d[\"sekunden\"] < 45"'

echo "$PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
