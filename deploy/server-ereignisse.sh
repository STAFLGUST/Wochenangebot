#!/bin/sh
# Server-Ereignisse ins Sicherheitszentrum bringen (Inhaber 26.12.2026): SSH-Anmeldungen, Fehlversuche mit SSH und sudo, verworfene
# Verbindungen der Netzsperre, Abstürze von Containern, Platz auf der Platte, nötiger Neustart, Warnungen von server-pruefen.sh.
# Als root auf dem Server (Hostinger-Browserkonsole):
#
#   sh /opt/wochenangebot/deploy/server-ereignisse.sh einrichten   # einmal melden, danach alle 5 Minuten (systemd-Timer)
#   sh /opt/wochenangebot/deploy/server-ereignisse.sh jetzt        # sofort melden (ruft auch der Timer auf)
#   sh /opt/wochenangebot/deploy/server-ereignisse.sh status       # Timer, letzter Lauf und wörtlich, was zuletzt gemeldet wurde
#   sh /opt/wochenangebot/deploy/server-ereignisse.sh aus          # Timer und gespeicherte Angaben entfernen
#
# Ändert am Server nichts als den eigenen Timer. Gesammelt wird hier (deploy/server_ereignisse.py), geprüft, bewertet und
# gespeichert in der Anwendung (app/api/lib/server-lage.php). Der Weg geht nur vom Server in den Container, über die
# Standardeingabe: Auf der Befehlszeile stünden die Adressen in den Ereignissen von Docker, und in daten/ könnte die Kundenseite
# sie fälschen. Doku: docs/plattform/modul-sicherheit.md, Abschnitt 12.
#
# Zustand in /var/lib/wochenangebot-ereignisse/ (nur root): stand.json (Zeiger des Journals, Zählerstände), meldung (zuletzt
# angenommen). Nicht in sicherungen/: Der Zeiger gilt nur für das Journal dieses Servers und gehört in keine Sicherung.
# Der neue Stand gilt erst, wenn die Anwendung die Meldung angenommen hat. Ist sie gerade nicht erreichbar (Release, Neustart),
# schickt der nächste Lauf zuerst dieselbe Meldung noch einmal und holt dann alles nach. Kam nur die Antwort nicht an, erkennt die
# Anwendung die Meldung wieder und zählt nichts doppelt. Test: tests/deploy/test_server_ereignisse.sh.
set -eu
umask 077
cd "$(dirname "$0")/.."
BASIS=$(pwd)
ZUSTAND=${WA_ZUSTAND:-/var/lib/wochenangebot-ereignisse}
SYSTEMCTL=${WA_SYSTEMCTL:-systemctl}
UNITS=${WA_UNITS:-/etc/systemd/system}
TIMER=wochenangebot-ereignisse
[ "$(id -u)" = 0 ] || [ -n "${WA_OHNE_ROOT:-}" ] || { echo "Abbruch: als root ausführen." >&2; exit 1; }
# Dienst mit Zugriff auf alle Daten: mit der Ergänzungsdatei der Anmeldung app-mitarbeiter, sonst app (wie protokoll-pruefen.sh)
DIENST=app
if sed -n 's/^COMPOSE_FILE=//p' .env 2>/dev/null | grep -qF deploy/anmeldung/docker-compose.anmeldung.yml; then DIENST=app-mitarbeiter; fi
# Setzt AUS auf die Antwort, höchstens 2000 Zeichen ohne Steuerzeichen: Aus einem übernommenen Container käme sonst beliebig viel
# in den Speicher und auf das Terminal von root. Ergebnis 0 nur, wenn die Anwendung bis zum Ende gelaufen ist.
# shellcheck disable=SC2016  # $argv ist PHP
im_dienst() { # melden|aus
  AUS=$({ timeout -k 5 60 "${DOCKER:-docker}" compose exec -T -u www-data "$DIENST" \
    php -r 'require (getenv("WA_APP_DIR") ?: "/var/www/html") . "/api/lib/serverwerkzeug.php"; exit(server_werkzeug($argv[1]));' -- "$1" 2>&1
    echo " Ende $?"; } | head -c 2000 | tr -d '\000-\011\013-\037\177')
  case "$AUS" in *' Ende 0') AUS=${AUS% Ende 0} ;; *) return 1 ;; esac
}

senden() {
  if ! im_dienst melden < "$ZUSTAND/meldung.neu"; then
    printf '%s\n' "Die Anwendung hat die Meldung nicht angenommen. Der nächste Lauf holt es nach." "$AUS" >&2; return 1
  fi
  mv -f "$ZUSTAND/stand.neu" "$ZUSTAND/stand.json"
  mv -f "$ZUSTAND/meldung.neu" "$ZUSTAND/meldung"
}

jetzt() {
  mkdir -p "$ZUSTAND" && chmod 700 "$ZUSTAND"
  exec 9>"$ZUSTAND/sperre"
  flock -n 9 || { echo "Ein anderer Lauf ist noch nicht fertig."; return 0; }
  # Vom letzten Lauf nicht bestätigt: dieselbe Meldung noch einmal. Abgelehnt oder über eine Stunde alt: neu sammeln
  if [ -f "$ZUSTAND/stand.neu" ] && [ "$(tail -n 1 "$ZUSTAND/meldung.neu" 2>/dev/null)" = ende ] && [ -n "$(find "$ZUSTAND/meldung.neu" -mmin -60)" ]; then
    senden || case "$AUS" in *unvollständig*) ;; *) return 1 ;; esac
  fi
  rm -f "$ZUSTAND/stand.neu"
  if ! timeout -k 5 200 python3 deploy/server_ereignisse.py "$ZUSTAND/stand.json" "$ZUSTAND/stand.neu" > "$ZUSTAND/meldung.neu"; then
    echo "Sammeln abgebrochen. Der nächste Lauf holt es nach." >&2; return 1
  fi
  senden || return 1
  echo "$AUS"
}

timer_einrichten() {
  cat > "$UNITS/$TIMER.service" <<UNIT
[Unit]
Description=Server-Ereignisse ins Sicherheitszentrum melden
After=docker.service

[Service]
Type=oneshot
# Nach einem Rückfall auf einen älteren Stand gibt es das Skript nicht: dann still auslassen
ExecStart=/bin/sh -c '[ ! -f $BASIS/deploy/server-ereignisse.sh ] || exec sh $BASIS/deploy/server-ereignisse.sh jetzt'
TimeoutStartSec=6min
Nice=10
UNIT
  cat > "$UNITS/$TIMER.timer" <<'UNIT'
[Unit]
Description=Server-Ereignisse alle 5 Minuten melden

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT
  $SYSTEMCTL daemon-reload
  $SYSTEMCTL enable --now "$TIMER.timer" >/dev/null 2>&1 || $SYSTEMCTL enable --now "$TIMER.timer"
}

case "${1:-status}" in
  einrichten)
    [ -f .env ] || { echo "Abbruch: $BASIS/.env nicht gefunden." >&2; exit 1; }
    jetzt || { echo "Abbruch: nichts eingerichtet." >&2; exit 1; }
    timer_einrichten
    echo "Eingerichtet: Der Server meldet sich alle 5 Minuten im Sicherheitszentrum, Reiter Abwehr."
    ;;
  jetzt) jetzt ;;
  aus)
    $SYSTEMCTL disable --now "$TIMER.timer" >/dev/null 2>&1 || true
    $SYSTEMCTL stop "$TIMER.service" >/dev/null 2>&1 || true
    rm -f "$UNITS/$TIMER.service" "$UNITS/$TIMER.timer"
    $SYSTEMCTL daemon-reload >/dev/null 2>&1 || true
    rm -f "$ZUSTAND/stand.json" "$ZUSTAND/stand.neu" "$ZUSTAND/meldung" "$ZUSTAND/meldung.neu" "$ZUSTAND/sperre"
    rmdir "$ZUSTAND" 2>/dev/null || true
    if im_dienst aus < /dev/null; then echo "$AUS"
    else
      printf '%s\n' "Der Timer ist entfernt, aber die Anwendung antwortet nicht. Bitte später noch einmal aufrufen, sonst steht der Server dort als stumm." "$AUS" >&2
      exit 1
    fi
    ;;
  status)
    if [ ! -f "$UNITS/$TIMER.timer" ]; then echo "Server-Ereignisse: nicht eingerichtet"; exit 0; fi
    echo "Server-Ereignisse: eingerichtet, Timer $($SYSTEMCTL is-active "$TIMER.timer" 2>/dev/null || true)"
    if [ -f "$ZUSTAND/meldung.neu" ]; then
      echo "Letzter Lauf ($(date -r "$ZUSTAND/meldung.neu" '+%d.%m.%Y %H:%M')) nicht angenommen. Grund: journalctl -u $TIMER.service -n 20"
    fi
    [ ! -f "$ZUSTAND/meldung" ] || { echo "Zuletzt gemeldet ($(date -r "$ZUSTAND/meldung" '+%d.%m.%Y %H:%M')):"; sed 's/^/  /' "$ZUSTAND/meldung"; }
    ;;
  *) echo "Aufruf: sh deploy/server-ereignisse.sh einrichten|jetzt|status|aus" >&2; exit 2 ;;
esac
