#!/bin/sh
# Protokoll-Prüfung (Inhaber 30.11.2026): Ist das Protokoll der Plattform nachträglich geändert worden?
# Der Server hält außerhalb der Anwendung den Abdruck jedes einzelnen Protokolleintrags fest – sicherungen/protokoll-anker.json,
# nur für root, von keinem Container erreichbar und Teil der externen Kopie der Datensicherung (deploy/sicherung-extern.sh) – und
# vergleicht bei jedem Lauf Eintrag für Eintrag: Der Container gibt nur die Abdrücke aus (deploy/protokoll-pruefen.php), verglichen
# wird hier auf dem Server (deploy/protokoll_pruefen.py – dort stehen die Regeln und die Grenzen der Aussage). Wer das Protokoll
# in den Daten ändert, fällt beim nächsten Lauf auf; wer auch den Stand auf dem Server ändert, fällt gegen die externe Kopie auf
# (dort liegen die Stände der letzten Tage, Wochen und Monate). Am Protokoll selbst und an seinem Format ändert sich nichts.
#
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh               # prüfen (läuft täglich mit der Datensicherung)
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh bestaetigen   # gesehene, erklärte Abweichung hinnehmen: jetzigen Stand festhalten
#
# Ergebnis: Ausgabe hier und sicherungen/protokoll-pruefung.txt (nur root – maßgeblich); dazu Modul Sicherheit →
# Konfigurationsprüfung („Protokoll-Prüfung“), bei Abweichung ein Eintrag im Protokoll mit der Benachrichtigung
# „Sicherheitsereignisse“ und eine Warnung im Status der Datensicherung. Ende 0 = keine Abweichung (auch mit Hinweis auf
# Einträge, die wegen der Größe entfernt wurden), 1 = Abweichung, 2 = nicht prüfbar (Stand bleibt).
# Test: tests/deploy/test_protokoll_pruefen.sh.
set -eu
cd "$(dirname "$0")/.."
MODUS=${1:-pruefen}
case "$MODUS" in pruefen|bestaetigen) ;; *) echo "Aufruf: sh deploy/protokoll-pruefen.sh [pruefen|bestaetigen]" >&2; exit 2 ;; esac
ZIEL=sicherungen
# Dienst mit Zugriff auf alle Daten: mit der Ergänzungsdatei der Anmeldung app-mitarbeiter, sonst app (wie notfall-aus.sh)
DIENST=app
if sed -n 's/^COMPOSE_FILE=//p' .env 2>/dev/null | grep -qF deploy/anmeldung/docker-compose.anmeldung.yml; then DIENST=app-mitarbeiter; fi
im_dienst() { ${DOCKER:-docker} compose exec -T -u www-data "$DIENST" php -- "$@" < deploy/protokoll-pruefen.php; }
ERG="$ZIEL/protokoll-pruefung.txt"
# eigene Störungen sind „nicht prüfbar“ (Ende 2), nie „Abweichung“ (Ende 1)
mkdir -p "$ZIEL" && chmod 700 "$ZIEL" || { echo "Protokoll-Prüfung: Ordner $ZIEL nicht nutzbar" >&2; exit 2; }
TMP=$(mktemp "$ZIEL/.protokoll-abdruck.XXXXXX") || exit 2
nicht() { printf '%s fehler 0\n%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" > "$ERG" 2>/dev/null && chmod 600 "$ERG" || true; }
trap 'rm -f "$TMP"' EXIT
# abgebrochen (z. B. nach zwei Minuten durch sichern.sh): die Ergebnisdatei darf nicht das alte „ok“ zeigen
trap 'nicht "nicht prüfbar: Lauf abgebrochen – Stand unverändert"; exit 2' HUP INT TERM
# Abdrücke holen – ohne vollständige Ausgabe (letzte Zeile ENDE) gilt nichts als geprüft
im_dienst abdruck > "$TMP" 2>/dev/null || : > "$TMP"
RC=0
AUS=$(python3 deploy/protokoll_pruefen.py "$MODUS" "$ZIEL" < "$TMP") || RC=$?
KOPF=$(printf '%s\n' "$AUS" | sed -n 1p); TEXT=$(printf '%s\n' "$AUS" | sed -n 2p)
case "$RC:$KOPF" in
  0:'ok '[01]|0:'gekuerzt '[01]|1:'abweichung 1'|2:'fehler 0') ;;
  *) RC=2; KOPF='fehler 0'; TEXT='nicht prüfbar: Vergleich abgebrochen (deploy/protokoll_pruefen.py)'; AUS=""; nicht "$TEXT" ;;
esac
# Ergebnis in die Anwendung (Anzeige, bei Abweichung Protokoll und Benachrichtigung) – ein Fehler dabei ändert das Ergebnis nicht
# shellcheck disable=SC2086
im_dienst melden $KOPF "$TEXT" >/dev/null 2>&1 || true
printf '%s\n' "$TEXT"
printf '%s\n' "$AUS" | sed -n '3,$p'   # bei „bestaetigen“: ungekürzt, was hingenommen wurde
exit "$RC"
