#!/bin/sh
# LandMark-Daten für den Container-Import laden: Land indigener Völker und lokaler Gemeinschaften (landmarkmap.org,
# CC BY 4.0) für den Abgleich der Farmer im Reiter „Prüfung“. Umgewandelt auf dem eigenen Server – beim Abgleich geht kein
# Umriss an fremde Dienste. Nur mit Freigabe des Inhabers ausführen.
#
#   cd /opt/wochenangebot && sh deploy/landmark-laden.sh pruefen   # nur anzeigen: Stand und Größe der Pakete, freier Platz
#   cd /opt/wochenangebot && sh deploy/landmark-laden.sh probe     # nur das Umwandeln im Container mit Testdaten prüfen (ohne Download)
#   cd /opt/wochenangebot && sh deploy/landmark-laden.sh           # laden bzw. aktualisieren (Download rund 700 MB, Umwandeln wenige Minuten)
#   cd /opt/wochenangebot && sh deploy/landmark-laden.sh entfernen # Daten entfernen (der Abgleich zeigt wieder „nicht geladen“)
#
# Quellen: die Pakete „Indigenous Peoples' and Local Community Lands“ und „Indicative Areas“ von LandMark (Fassung im Namen,
# z. B. v202606). Eine neue Fassung: Adressen aus dem Formular auf landmarkmap.org (Data → Access data) als LANDMARK_QUELLEN
# übergeben (durch Leerzeichen getrennt). LandMark veröffentlicht keine Prüfsummen – geprüft wird die angekündigte Größe;
# beschädigte Pakete brechen beim Entpacken ab.
# Ablauf: Probe (tests/fixtures/karte/landmark-probe.zip im Container – scheitert das Werkzeug, bevor 700 MB geladen
# werden) → Pakete laden und Größe prüfen → im Container (python:3.12 mit unzip, pyshp fest über Prüfsumme,
# deploy/karte/landmark-requirements.txt) mit deploy/karte/landmark.py umwandeln → prüfen (Format, Anzahl) → neben der alten
# Datei austauschen. Ziel: daten-karte/landmark.sqlite (rund 150 MB, nicht in den Sicherungen – jederzeit neu ladbar), im
# Anwendungs-Container nur lesend unter /var/www/karte und nie ausgeliefert (Apache gibt dort nur die Kartendateien frei).
# Die Pakete werden danach gelöscht. Kein Neustart nötig.
set -eu
DOCKER=${DOCKER:-docker}
CURL=${CURL:-curl}
WERKZEUG=${LANDMARK_WERKZEUG:-python:3.12.16-bookworm@sha256:1881c05f01b230414fa4b1fc23f0ac4890a34d1ebdfddbf8e06324dc0bf02ff3}   # wie deploy/adressen-laden.sh; volles Image: bringt unzip mit (Deflate64)
QUELLEN=${LANDMARK_QUELLEN:-https://landmark.wridata.org/LandMark/CommunityLevelData/Indigenous_Comm_Lands/v202606/Indigenous_comm_lands_public_202606.zip https://landmark.wridata.org/LandMark/CommunityLevelData/Indicative/v202606/LandMark_Indicative_public_v202606.zip}
MIN_FLAECHEN=${LANDMARK_MIN:-10000}           # weniger = Pakete unvollständig (Stand 06/2026: rund 66 000 Flächen in den Herkunftsländern)
PFLICHT=${LANDMARK_LAENDER_PFLICHT:-PRY ARG BRA NZL}   # diese Länder müssen Daten haben (sonst fehlt ein Paket oder die Quelle ist eine andere)
PLATZ_GB=${LANDMARK_PLATZ_GB:-8}              # Pakete (0,7 GB) + entpackte Shapefiles (bis 4 GB) + neue und alte Zieldatei
MODUS=${1:-laden}
abbruch() { echo "Abbruch: $*" >&2; exit 1; }
# daten-karte ist im Lade-Container beschreibbar: ein dort untergeschobener Verweis darf root nie auf eine andere Datei
# des Servers umlenken (gleiche Regel wie in deploy/adressen-laden.sh).
echt() { [ -f "$1" ] && [ ! -L "$1" ] || abbruch "$1 ist kein echtes Ergebnis des Laufs (Verweis oder Sonderdatei) – verworfen."; }
vermerk_lesen() { [ -f "$1" ] && [ ! -L "$1" ] && cat "$1" 2>/dev/null || echo keiner; }
vermerken() {
  TMP=$(mktemp "$(pwd)/.stand.XXXXXX") || abbruch "Zwischendatei nicht anlegbar."
  printf '%s\n' "$2" > "$TMP" && chmod 644 "$TMP" && mv -fT "$TMP" "$1" || { rm -f "$TMP"; abbruch "Stand nicht vermerkt."; }
}
case "$MODUS" in laden|pruefen|probe|entfernen) ;; *) echo "Aufruf: sh deploy/landmark-laden.sh [pruefen|probe|laden|entfernen]" >&2; exit 2 ;; esac
[ -f .env ] && [ -f docker-compose.yml ] && [ -f deploy/karte/landmark.py ] || abbruch "Bitte im Installationsordner ausführen: cd /opt/wochenangebot"
ZIEL=daten-karte
aufraeumen() {
  rm -f "$ZIEL"/landmark-quelle-*.zip "$ZIEL/landmark.neu.sqlite" "$ZIEL/landmark.neu.sqlite.arbeit" "$ZIEL/landmark-probe.sqlite" "$ZIEL/landmark-probe.sqlite.arbeit"
  rm -rf "$ZIEL/landmark.neu.sqlite.entpackt" "$ZIEL/landmark-probe.sqlite.entpackt"
}

if [ "$MODUS" = entfernen ]; then
  aufraeumen
  rm -f "$ZIEL/landmark.sqlite" "$ZIEL/landmark-stand.txt"
  echo "entfernt:  LandMark-Daten (der Abgleich im Container-Import zeigt wieder: nicht geladen)"
  exit 0
fi

command -v python3 >/dev/null || abbruch "python3 fehlt auf dem Server."
$DOCKER info >/dev/null 2>&1 || abbruch "Docker ist nicht erreichbar (als root ausführen?)."
mkdir -p "$ZIEL"

# Umwandeln im Container: umwandeln <Ziel im Container> <Paket im Container>… – pyshp fest über Prüfsumme, ohne
# Abhängigkeiten; /daten = daten-karte, /probe = Testdaten (nur lesend)
umwandeln() {
  $DOCKER run --rm --network bridge -v "$(pwd)/$ZIEL:/daten" -v "$(pwd)/deploy/karte:/werkzeug:ro" -v "$(pwd)/tests/fixtures/karte:/probe:ro" \
    -e PIP_DISABLE_PIP_VERSION_CHECK=1 "$WERKZEUG" \
    sh -c 'pip install -q --no-cache-dir --root-user-action=ignore --no-deps --only-binary=:all: --require-hashes -r /werkzeug/landmark-requirements.txt && python3 -I /werkzeug/landmark.py "$@"' sh "$@"
}
# Zahl der Flächen einer erzeugten Datei, sonst -1: bekanntes Format, Zählung stimmt mit dem Vermerk überein, beide Ebenen
# (eingezeichnete Flächen und Hinweisgebiete) und die Pflichtländer haben Daten – fehlt ein Paket, schlüge der Abgleich sonst
# „ohne Befund“ vor, wo Daten fehlen. $2: Pflichtländer (leer bei der Probe)
anzahl_in() {
  python3 -I -c 'import sqlite3, sys
d = sqlite3.connect("file:" + sys.argv[1] + "?mode=ro", uri=True)
i = dict(d.execute("SELECT schluessel, wert FROM info"))
n = d.execute("SELECT count(*) FROM flaechen WHERE art = ?", ("flaeche",)).fetchone()[0]
voll = set(i.get("ebenen", "").split(",")) >= {"iplc", "indikativ"} and set(sys.argv[2].split()) <= set(i.get("laender", "").split(","))
print(n if i.get("format") == "1" and str(n) == i.get("flaechen") and voll else -1)' "$1" "$2" 2>/dev/null || echo -1
}
probe() {
  [ -f tests/fixtures/karte/landmark-probe.zip ] || abbruch "Testdaten für die Probe fehlen (tests/fixtures/karte/landmark-probe.zip)."
  rm -f "$ZIEL/landmark-probe.sqlite"
  umwandeln /daten/landmark-probe.sqlite /probe/landmark-probe.zip || { rm -rf "$ZIEL/landmark-probe.sqlite" "$ZIEL/landmark-probe.sqlite.entpackt"; abbruch "Probe fehlgeschlagen: Umwandeln im Container funktioniert nicht – nichts geladen, nichts geändert."; }
  echt "$ZIEL/landmark-probe.sqlite"
  n=$(anzahl_in "$ZIEL/landmark-probe.sqlite" PRY); rm -f "$ZIEL/landmark-probe.sqlite"
  [ "$n" -ge 1 ] || abbruch "Probe fehlgeschlagen: keine Testflächen umgewandelt – nichts geladen, nichts geändert."
  echo "Probe:     Umwandeln im Container funktioniert ($n Testflächen)"
}
if [ "$MODUS" = probe ]; then
  probe
  exit 0
fi

# Stand jedes Pakets (Last-Modified) und Größe in Bytes, ohne es zu laden
STAND=""; GESAMT=0; GROESSEN=""; kopf=""
wert() { printf '%s\n' "$kopf" | tr -d '\r' | awk -F': ' -v k="$1" 'tolower($1) == k { v = $2 } END { print v }'; }
for q in $QUELLEN; do
  case "$q" in https://*.zip) ;; *) abbruch "Unerwartete Quelle ($q) – erwartet wird eine https-Adresse eines Zip-Pakets." ;; esac
  kopf=$($CURL -sSfIL --proto =https --proto-redir =https --max-time 60 "$q") || abbruch "Quelle nicht erreichbar ($q)."
  b=$(wert content-length | tr -cd '0-9'); b=${b:-0}
  [ "$b" -gt 0 ] || abbruch "Größe des Pakets unbekannt ($q) – ohne sie lässt sich der Download nicht prüfen."
  s=$(wert last-modified | tr -cd 'A-Za-z0-9 ,:+-' | cut -c1-64)   # steht später in einer Datei: nur harmlose Zeichen
  STAND="$STAND${STAND:+ | }$(basename "$q" | tr -cd 'A-Za-z0-9._-') ${s:-unbekannt}"
  GESAMT=$((GESAMT + b)); GROESSEN="$GROESSEN $b"
done
BISHER=$(vermerk_lesen "$ZIEL/landmark-stand.txt")
frei_gb=$(df -Pk "$ZIEL" | awk 'NR == 2 { printf "%d", $4 / 1048576 }')
echo "Quellen: $STAND, zusammen $((GESAMT / 1048576)) MB · freier Platz: ${frei_gb} GB"
echo "bisher:  $BISHER"

if [ "$MODUS" = pruefen ]; then
  [ "$frei_gb" -ge "$PLATZ_GB" ] && echo "Platz reicht (nötig mindestens ${PLATZ_GB} GB)." || echo "Zu wenig Platz: nötig mindestens ${PLATZ_GB} GB – zuerst: sh deploy/speicher.sh"
  echo "Nur geprüft – nichts geladen. Laden mit: sh deploy/landmark-laden.sh"
  exit 0
fi

case "$STAND" in *unbekannt*) ;;   # ohne Last-Modified lässt sich „unverändert“ nicht feststellen: neu laden
  *) [ "$STAND" != "$BISHER" ] || [ ! -s "$ZIEL/landmark.sqlite" ] || { echo "unverändert: LandMark-Daten sind schon auf diesem Stand"; exit 0; } ;;
esac
[ "$frei_gb" -ge "$PLATZ_GB" ] || abbruch "Zu wenig freier Platz (${frei_gb} GB, nötig mindestens ${PLATZ_GB} GB) – zuerst: sh deploy/speicher.sh"
trap aufraeumen EXIT
aufraeumen
probe

# 1. Pakete laden und über die angekündigte Größe prüfen
n=0; PAKETE=""
for q in $QUELLEN; do
  n=$((n + 1)); datei="$ZIEL/landmark-quelle-$n.zip"
  soll=$(echo $GROESSEN | cut -d' ' -f$n)
  echo "lade:      $q …"
  rm -f "$datei"   # curl -o folgt einem Verweis, und der Probelauf des Containers lief schon: Namen unmittelbar vorher freimachen
  [ ! -e "$datei" ] || abbruch "Zwischendatei eines Pakets nicht entfernbar – bitte daten-karte prüfen."
  $CURL -fSL --proto =https --proto-redir =https --retry 3 --max-time 3600 -o "$datei" "$q" || abbruch "Download fehlgeschlagen – die bisherigen Daten bleiben unverändert."
  echt "$datei"
  ist=$(wc -c < "$datei" | tr -cd '0-9')
  [ "$ist" = "$soll" ] || abbruch "Download unvollständig ($ist von $soll Bytes) – nichts geändert, bitte noch einmal starten."
  PAKETE="$PAKETE /daten/landmark-quelle-$n.zip"
done
echo "geprüft:   Größen stimmen"

# 2. Umwandeln im Container
echo "wandle um: LandMark → daten-karte/landmark.neu.sqlite …"
# shellcheck disable=SC2086 # Liste der Pakete bewusst getrennt
umwandeln /daten/landmark.neu.sqlite $PAKETE || abbruch "Umwandeln fehlgeschlagen – die bisherigen Daten bleiben unverändert."

# 3. Prüfen: echtes Ergebnis des Laufs, lesbar, bekanntes Format, plausible Anzahl
echt "$ZIEL/landmark.neu.sqlite"
anzahl=$(anzahl_in "$ZIEL/landmark.neu.sqlite" "$PFLICHT")
[ "$anzahl" -ge "$MIN_FLAECHEN" ] || abbruch "Neue Daten unvollständig oder nicht lesbar ($anzahl Flächen; nötig: beide Ebenen und Daten für $PFLICHT) – verworfen."
chmod 644 "$ZIEL/landmark.neu.sqlite"
mv -fT "$ZIEL/landmark.neu.sqlite" "$ZIEL/landmark.sqlite"   # im selben Ordner: sofortiger Austausch, -T ersetzt auch einen Verweis
vermerken "$ZIEL/landmark-stand.txt" "$STAND"
groesse_mb=$(( $(wc -c < "$ZIEL/landmark.sqlite") / 1048576 ))
echo "geladen:   LandMark $STAND, $anzahl Flächen, ${groesse_mb} MB – der Abgleich im Container-Import nutzt sie ab sofort."
