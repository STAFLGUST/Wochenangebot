#!/bin/sh
# Protokoll-Prüfung (Inhaber 30.11.2026): Ist das Protokoll der Plattform nachträglich geändert worden?
# Jeder Protokolleintrag trägt eine Prüfsumme über sich und seinen Vorgänger (app/api/lib/protokoll.php, „Verkettung“). Dieses
# Skript lässt die Kette aller aufbewahrten Monate prüfen (deploy/protokoll-pruefen.php im Container, der alle Daten sieht)
# und vergleicht sie mit dem Anker vom letzten Lauf: sicherungen/protokoll-anker.json – nur für root, für die Anwendung nicht
# erreichbar, und Teil der externen Kopie der Datensicherung (deploy/sicherung-extern.sh). Wer das Protokoll in der Anwendung
# ändert und die Kette neu berechnet, fällt beim nächsten Lauf auf; wer auch den Anker auf dem Server ändert, fällt gegen
# die externe Kopie auf (dort liegen die Anker der letzten Tage, Wochen und Monate).
#
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh               # prüfen (läuft täglich mit der Datensicherung)
#   sh /opt/wochenangebot/deploy/protokoll-pruefen.sh bestaetigen   # gesehene, erklärte Abweichung hinnehmen
#
# Ergebnis: Ausgabe hier, Modul Sicherheit → Konfigurationsprüfung („Protokoll-Prüfung“), bei Abweichung ein Eintrag im
# Protokoll und die Benachrichtigung „Sicherheitsereignisse“. Ende 0 = in Ordnung, 1 = Abweichung, 2 = nicht prüfbar.
# Ändert nichts am Protokoll selbst. Test: tests/deploy/test_protokoll_pruefen.sh.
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
# Der neue Stand kommt aus dem Container: nur ein einzeiliges JSON-Objekt mit den beiden bekannten Feldern übernehmen
case "$ZUSTAND" in
  '{"t":"'*'","anker":{'*'},"bestaetigt":{'*'}}') ;;
  *) echo "Protokoll-Prüfung nicht möglich (Dienst $DIENST nicht erreichbar oder unerwartete Antwort) – Anker unverändert" >&2; exit 2 ;;
esac
[ "$RC" = 0 ] || [ "$RC" = 1 ] || { echo "Protokoll-Prüfung nicht möglich (Ende $RC) – Anker unverändert" >&2; exit 2; }
TMP=$(mktemp "$ZIEL/.protokoll-anker.XXXXXX")
printf '%s\n' "$ZUSTAND" > "$TMP"
chmod 600 "$TMP"
mv -fT "$TMP" "$DATEI"
printf '%s\n' "$AUS" | sed 1d | tr -d '\000-\010\013-\037'   # Text aus dem Container: ohne Steuerzeichen ausgeben
exit "$RC"
