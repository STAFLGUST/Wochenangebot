#!/bin/sh
# Test von deploy/landmark-laden.sh – mit Platzhaltern für docker und curl, in einem Wegwerf-Ordner (lädt nichts herunter).
# Der docker-Platzhalter baut die Datei aus den Testdaten (deploy/karte/landmark.py --json), wie es der Container aus den
# Paketen von LandMark täte.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
printf 'ZIP-TESTDATEN' > "$T/paket"
echo 'Tue, 30 Jun 2026 16:24:00 GMT' > "$T/stand"
cat > "$T/curl" <<STUB
#!/bin/sh
# Platzhalter: -I liefert Kopfzeilen (Stand, Größe des Testpakets), sonst das Testpaket; \$T/kurz liefert es unvollständig
echo "\$*" >> "$T/aufrufe"
[ -f "$T/ohne-netz" ] && exit 6
ziel=""; url=""; kopf=0
while [ \$# -gt 0 ]; do
  case "\$1" in -o) ziel=\$2; shift ;; -*I*) kopf=1 ;; http*) url=\$1 ;; esac; shift
done
if [ "\$kopf" = 1 ]; then
  if [ -f "$T/ohne-datum" ]; then printf 'HTTP/2 200\r\ncontent-length: %s\r\n\r\n' "\$(wc -c < "$T/paket")"
  else printf 'HTTP/2 200\r\nlast-modified: %s\r\ncontent-length: %s\r\n\r\n' "\$(cat "$T/stand")" "\$(wc -c < "$T/paket")"; fi
  exit 0
fi
[ -f "$T/download-fehler" ] && exit 22
if [ -f "$T/kurz" ]; then head -c 3 "$T/paket" > "\$ziel"; else cp "$T/paket" "\$ziel"; fi
STUB
cat > "$T/docker" <<STUB
#!/bin/sh
echo "\$*" >> "$T/aufrufe"
case "\$1" in
  info) [ -f "$T/ohne-docker" ] && exit 1; exit 0 ;;
  run) ;;
  *) echo "unerwartet: \$*" >&2; exit 9 ;;
esac
daten=\$(printf '%s\n' "\$@" | grep -m1 ':/daten\$' | cut -d: -f1)
probe=\$(printf '%s\n' "\$@" | grep -m1 ':/probe:ro\$' | cut -d: -f1)
# Angaben nach dem Skript (sh -c '…' sh ZIEL PAKET…): Ziel und Pakete im Container
phase=0; ziel=""; pakete=""
for a in "\$@"; do
  case \$phase in
    0) [ "\$a" = -c ] && phase=1 ;;
    1) phase=2 ;;
    2) phase=3 ;;
    3) ziel=\$a; phase=4 ;;
    4) pakete="\$pakete \$a" ;;
  esac
done
for p in \$pakete; do
  case "\$p" in
    /probe/*) [ -f "$T/probe-fehler" ] && { echo "pip: Prüfsumme passt nicht" >&2; exit 1; }
              [ -s "\$probe/\${p#/probe/}" ] || { echo "Testdaten fehlen" >&2; exit 1; } ;;
    /daten/*) [ -f "$T/umwandeln-fehler" ] && exit 1
              [ -s "\$daten/\${p#/daten/}" ] || { echo "Paket fehlt" >&2; exit 1; } ;;
  esac
done
[ -f "$T/verweis-ziel" ] && case "\$ziel" in /daten/landmark.neu.sqlite) ln -sfn "$T/opfer" "\$daten/landmark.neu.sqlite"; exit 0 ;; esac
# mit \$T/nur-iplc fehlt das Paket der Hinweisgebiete (Testdaten ohne layer = Indicative)
quelle="$REPO/tests/fixtures/karte/landmark.geojson"
if [ -f "$T/nur-iplc" ] && ! printf '%s' "\$pakete" | grep -q /probe/; then
  python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); d["features"] = [f for f in d["features"] if f["properties"].get("layer") != "Indicative"]; json.dump(d, open(sys.argv[2], "w"))' "\$quelle" "$T/nur-iplc.geojson"
  quelle="$T/nur-iplc.geojson"
fi
python3 "$REPO/deploy/karte/landmark.py" --json "\$daten/\${ziel#/daten/}" "\$quelle" 2>/dev/null
STUB
chmod +x "$T/docker" "$T/curl"
export DOCKER="$T/docker" CURL="$T/curl" LANDMARK_MIN=1 LANDMARK_PLATZ_GB=0 LANDMARK_LAENDER_PFLICHT=PRY AUS CODE
mkdir -p "$T/i/deploy/karte" "$T/i/tests/fixtures/karte" && cp "$REPO/deploy/karte/landmark.py" "$REPO/deploy/karte/landmark-requirements.txt" "$T/i/deploy/karte/" \
  && cp "$REPO/tests/fixtures/karte/landmark-probe.zip" "$T/i/tests/fixtures/karte/" && cd "$T/i" && touch .env docker-compose.yml

AUS=$(sh "$REPO/deploy/landmark-laden.sh" pruefen) && CODE=0 || CODE=$?
ok "prüfen: Stand und Größe beider Pakete, freier Platz – nichts geladen, kein Container" '[ $CODE = 0 ] && echo "$AUS" | grep -q "Indigenous_comm_lands_public_202606.zip Tue, 30 Jun 2026 16:24:00 GMT | LandMark_Indicative_public_v202606.zip" && ! grep -q "^run" "$T/aufrufe" && ! grep -q -- "-o " "$T/aufrufe" && [ ! -e daten-karte/landmark.sqlite ]'

: > "$T/aufrufe"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" probe) && CODE=0 || CODE=$?
ok "probe: Testpaket im Container umgewandelt, nichts geladen, nichts übrig" '[ $CODE = 0 ] && echo "$AUS" | grep -q "Probe:     Umwandeln im Container funktioniert (4 Testflächen)" && grep -q "/daten/landmark-probe.sqlite /probe/landmark-probe.zip" "$T/aufrufe" && ! grep -q -- "-o " "$T/aufrufe" && [ -z "$(ls -A daten-karte)" ]'

touch "$T/probe-fehler"; : > "$T/aufrufe"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "laden mit kaputtem Werkzeug: Abbruch nach der Probe, vor dem Download" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Probe fehlgeschlagen" && ! grep -q -- "-o " "$T/aufrufe" && [ -z "$(ls -A daten-karte)" ]'
rm -f "$T/probe-fehler"

: > "$T/aufrufe"
AUS=$(sh "$REPO/deploy/landmark-laden.sh") && CODE=0 || CODE=$?
ok "laden: Probe, beide Pakete geladen und geprüft, Daten an ihrem Platz, Stand vermerkt" '[ $CODE = 0 ] && echo "$AUS" | grep -q "Probe:" && echo "$AUS" | grep -q "Größen stimmen" && echo "$AUS" | grep -q "4 Flächen" \
  && [ -s daten-karte/landmark.sqlite ] && grep -q "LandMark_Indicative_public_v202606.zip Tue, 30 Jun 2026" daten-karte/landmark-stand.txt'
ok "laden: beide Pakete in einem Container-Lauf umgewandelt" 'grep -q "/daten/landmark.neu.sqlite /daten/landmark-quelle-1.zip /daten/landmark-quelle-2.zip" "$T/aufrufe"'
ok "laden: Pakete und Zwischenstände danach gelöscht" '[ -z "$(ls daten-karte | grep -v -e "^landmark.sqlite$" -e "^landmark-stand.txt$")" ]'
ok "laden: Datei für den Webserver lesbar (644)" '[ "$(stat -c %a daten-karte/landmark.sqlite)" = 644 ]'
ok "laden: Pakete nur über https, auch nach Weiterleitungen" 'grep -q -- "--proto =https --proto-redir =https --retry 3" "$T/aufrufe" && ! grep -- "-o daten-karte/landmark-quelle" "$T/aufrufe" | grep -v -q -- "--proto =https"'
ok "laden: volles Python-Image mit fester Fassung (bringt unzip mit), pyshp nur über Prüfsumme, ohne Abhängigkeiten" 'grep -q "python:3.12.16-bookworm@sha256:" "$T/aufrufe" && ! grep -q "slim" "$T/aufrufe" && grep -q -- "--require-hashes -r /werkzeug/landmark-requirements.txt" "$T/aufrufe" && grep -q -- "--no-deps --only-binary=:all:" "$T/aufrufe" && grep -q "deploy/karte:/werkzeug:ro" "$T/aufrufe"'

AUS=$(sh "$REPO/deploy/landmark-laden.sh") && CODE=0 || CODE=$?
ok "erneut laden: gleicher Stand – nichts zu tun" '[ $CODE = 0 ] && echo "$AUS" | grep -q "unverändert"'

alt=$(md5sum daten-karte/landmark.sqlite); export alt   # in den Prüfungen (eval) genutzt
echo 'Wed, 30 Jun 2027 16:24:00 GMT' > "$T/stand"
touch "$T/kurz"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Paket unvollständig: Abbruch, bisherige Daten unverändert, Pakete gelöscht" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Download unvollständig" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ] && ! ls daten-karte | grep -q quelle'
rm -f "$T/kurz"; touch "$T/umwandeln-fehler"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Umwandeln fehlgeschlagen: bisherige Daten bleiben" '[ $CODE = 1 ] && echo "$AUS" | grep -q "bisherigen Daten bleiben" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ] && [ ! -e daten-karte/landmark.neu.sqlite ]'
rm -f "$T/umwandeln-fehler"
AUS=$(LANDMARK_MIN=1000 sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "zu wenige Flächen: verworfen, bisherige Daten bleiben" '[ $CODE = 1 ] && echo "$AUS" | grep -q "unvollständig oder nicht lesbar" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ] && [ ! -e daten-karte/landmark.neu.sqlite ]'
touch "$T/nur-iplc"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Paket der Hinweisgebiete fehlt: verworfen, bisherige Daten bleiben" '[ $CODE = 1 ] && echo "$AUS" | grep -q "beide Ebenen" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ]'
rm -f "$T/nur-iplc"
AUS=$(LANDMARK_LAENDER_PFLICHT="PRY ARG" sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Pflichtland ohne Daten (Argentinien): verworfen, bisherige Daten bleiben" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Daten für PRY ARG" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ]'
touch "$T/download-fehler"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Download fehlgeschlagen: bisherige Daten bleiben" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Download fehlgeschlagen" && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ]'
rm -f "$T/download-fehler"
AUS=$(LANDMARK_PLATZ_GB=999999 sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "zu wenig Platz: Abbruch vor dem Laden" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Zu wenig freier Platz"'
AUS=$(LANDMARK_QUELLEN="http://beispiel.invalid/a.zip" sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Quelle ohne https: Abbruch" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Unerwartete Quelle"'
touch "$T/ohne-netz"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Quelle nicht erreichbar: klarer Abbruch" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Quelle nicht erreichbar"'
rm -f "$T/ohne-netz"; touch "$T/ohne-docker"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "ohne Docker: klarer Abbruch" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Docker ist nicht erreichbar"'
rm -f "$T/ohne-docker"

# daten-karte ist im Lade-Container beschreibbar: dort angelegte Verweise dürfen root nie umlenken
echo ORIGINAL > "$T/opfer"; chmod 600 "$T/opfer"; touch "$T/verweis-ziel"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" 2>&1) && CODE=0 || CODE=$?
ok "Verweis statt neuer Datei: Abbruch, fremde Datei unverändert" '[ $CODE = 1 ] && echo "$AUS" | grep -q "kein echtes Ergebnis" && [ "$(cat "$T/opfer")" = ORIGINAL ] && [ "$(stat -c %a "$T/opfer")" = 600 ] && [ "$(md5sum daten-karte/landmark.sqlite)" = "$alt" ]'
rm -f "$T/verweis-ziel"
AUS=$(sh "$REPO/deploy/landmark-laden.sh") && CODE=0 || CODE=$?
ok "neue Fassung: Daten ersetzt, neuer Stand vermerkt" '[ $CODE = 0 ] && grep -q "Wed, 30 Jun 2027" daten-karte/landmark-stand.txt'

touch "$T/ohne-datum"
AUS=$(sh "$REPO/deploy/landmark-laden.sh") && CODE=0 || CODE=$?
ok "ohne Last-Modified: immer neu geladen (nie unverändert)" '[ $CODE = 0 ] && echo "$AUS" | grep -q "geladen:" && grep -q "unbekannt" daten-karte/landmark-stand.txt'
AUS=$(sh "$REPO/deploy/landmark-laden.sh") && CODE=0 || CODE=$?
ok "ohne Last-Modified, zweiter Lauf: wieder geladen" '[ $CODE = 0 ] && ! echo "$AUS" | grep -q "unverändert"'
rm -f "$T/ohne-datum"
AUS=$(sh "$REPO/deploy/landmark-laden.sh" entfernen) && CODE=0 || CODE=$?
ok "entfernen: Daten und Stand weg" '[ $CODE = 0 ] && [ ! -e daten-karte/landmark.sqlite ] && [ ! -e daten-karte/landmark-stand.txt ]'
AUS=$(sh "$REPO/deploy/landmark-laden.sh" falsch 2>&1) && CODE=0 || CODE=$?
ok "unbekannter Aufruf: Hinweis zur Benutzung" '[ $CODE = 2 ] && echo "$AUS" | grep -q "Aufruf: sh deploy/landmark-laden.sh"'

echo "$PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
