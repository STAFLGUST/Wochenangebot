#!/bin/sh
# Protokoll-Prüfung (Inhaber 30.11.2026): Ist das Protokoll der Plattform nachträglich geändert worden?
# Jeder Protokolleintrag trägt eine Prüfsumme über sich und seinen Vorgänger (app/api/lib/protokoll.php, „Verkettung“). Dieses
# Skript lässt alle aufbewahrten Monate prüfen (deploy/protokoll-pruefen.php im Container, der alle Daten sieht – dort stehen
# die Regeln) und vergleicht sie mit dem Stand vom letzten Lauf: sicherungen/protokoll-anker.json – nur für root, für die
# Anwendung nicht erreichbar, und Teil der externen Kopie der Datensicherung (deploy/sicherung-extern.sh). Wer das Protokoll
# in der Anwendung ändert, fällt beim nächsten Lauf auf – auch wenn er die Prüfsummen neu berechnet; wer auch den Stand auf
# dem Server ändert, fällt gegen die externe Kopie auf (dort liegen die Stände der letzten Tage, Wochen und Monate).
#
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh               # prüfen (läuft täglich mit der Datensicherung)
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh bestaetigen   # gesehene, erklärte Abweichung hinnehmen
#
# Ergebnis: Ausgabe hier und in sicherungen/protokoll-pruefung.txt (nur root – die Anzeige in der Anwendung könnte ein
# Angreifer dort überschreiben); dazu Modul Sicherheit → Konfigurationsprüfung („Protokoll-Prüfung“), ein Eintrag im
# Protokoll und die Benachrichtigung „Sicherheitsereignisse“. Ende 0 = keine Abweichung (auch mit Hinweis auf entfernte
# Einträge wegen der Größe), 1 = Abweichung, 2 = nicht prüfbar. Ändert nichts am Protokoll selbst.
# Test: tests/deploy/test_protokoll_pruefen.sh.
set -eu
cd "$(dirname "$0")/.."
MODUS=${1:-pruefen}
case "$MODUS" in pruefen|bestaetigen) ;; *) echo "Aufruf: sh deploy/protokoll-pruefen.sh [pruefen|bestaetigen]" >&2; exit 2 ;; esac
ZIEL=sicherungen
DATEI="$ZIEL/protokoll-anker.json"
# Dienst mit Zugriff auf alle Daten: mit der Ergänzungsdatei der Anmeldung app-mitarbeiter, sonst app (wie notfall-aus.sh)
DIENST=app
if sed -n 's/^COMPOSE_FILE=//p' .env 2>/dev/null | grep -qF deploy/anmeldung/docker-compose.anmeldung.yml; then DIENST=app-mitarbeiter; fi
mkdir -p "$ZIEL"; chmod 700 "$ZIEL"
ALT=""
if [ -f "$DATEI" ] && [ ! -L "$DATEI" ]; then ALT=$(head -c 262144 "$DATEI"); fi
RC=0
AUS=$(${DOCKER:-docker} compose exec -T -u www-data "$DIENST" php -- "$MODUS" "$ALT" < deploy/protokoll-pruefen.php) || RC=$?
ZUSTAND=$(printf '%s\n' "$AUS" | sed -n '1s/^ZUSTAND //p')
TEXT=$(printf '%s\n' "$AUS" | sed 1d | tr -d '\000-\010\013-\037' | cut -c1-2000)   # Text aus dem Container: ohne Steuerzeichen
# Ergebnis für root festhalten (geht mit in die externe Kopie) – auch wenn nicht geprüft werden konnte
ergebnis() { printf '%s Ende %s\n%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" > "$ZIEL/.protokoll-pruefung.tmp" && chmod 600 "$ZIEL/.protokoll-pruefung.tmp" && mv -fT "$ZIEL/.protokoll-pruefung.tmp" "$ZIEL/protokoll-pruefung.txt"; }
# Der neue Stand kommt aus dem Container: nur ein einzeiliges JSON-Objekt in der bekannten Form und Größe übernehmen
GUT=0
case "$ZUSTAND" in '{"t":"'*'","dokumente":{'*'}}') [ "${#ZUSTAND}" -le 100000 ] && GUT=1 ;; esac
if [ "$GUT" = 0 ] || { [ "$RC" != 0 ] && [ "$RC" != 1 ]; }; then
  ergebnis 2 "nicht prüfbar (Dienst $DIENST nicht erreichbar oder unerwartete Antwort, Ende $RC) – Stand unverändert"
  echo "Protokoll-Prüfung nicht möglich (Dienst $DIENST nicht erreichbar oder unerwartete Antwort, Ende $RC) – Stand unverändert" >&2
  exit 2
fi
TMP=$(mktemp "$ZIEL/.protokoll-anker.XXXXXX")
printf '%s\n' "$ZUSTAND" > "$TMP"
chmod 600 "$TMP"
mv -fT "$TMP" "$DATEI"
ergebnis "$RC" "$TEXT"
printf '%s\n' "$TEXT"
exit "$RC"
