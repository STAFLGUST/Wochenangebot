#!/bin/sh
# Updates jede Nacht um 2 Uhr deutscher Zeit, davor eine Sicherung zu Hetzner (Aufträge des Inhabers 28.12.2026). Als root auf dem Server:
#
#   sh /opt/wochenangebot/deploy/server-updates.sh einrichten   # einmalig; erneut ausführen übernimmt Änderungen
#   sh /opt/wochenangebot/deploy/server-updates.sh status       # nächster Lauf, wartende Updates, letztes Protokoll (ändert nichts)
#   sh /opt/wochenangebot/deploy/server-updates.sh aus          # zurück auf die Voreinstellung von Ubuntu
#
# Ablauf jeder Nacht (systemd: apt-daily-upgrade.service, ab 2 Uhr), alles nacheinander:
#   1. Sicherung (deploy/sichern.sh) und Kopie zu Hetzner (deploy/sicherung-extern.sh). Scheitert eine davon, gibt es in dieser
#      Nacht keine Updates – auch nicht vom Betriebssystem.
#   2. Container-Updates (deploy/freigabe-einspielen.sh automatik): neue Digests der festgelegten Images, die auf main liegen und die
#      volle CI bestanden haben. Mit Gesundheitsprüfung und Rückfall; scheitern sie, geht es mit 3. weiter.
#   3. Betriebssystem (unattended-upgrades von Ubuntu): alle Updates von Ubuntu und Docker, danach Neustart – nur, wenn einer nötig ist.
#      Ohne die Einrichtung spielt Ubuntu nur Sicherheitsupdates ein und startet nie neu: Ein neuer Kernel wirkt dann nie von selbst.
# Die Seiten sind dabei einige Minuten nicht erreichbar; die Container starten von selbst wieder (restart in den Compose-Dateien).
# Eigene Einstellungen in /etc bleiben, wenn ein Paket eine neue Fassung mitbringt (sonst ließe unattended-upgrades es liegen).
# Vor einem Rückfall auf ein Release vor dem 29.12.2026: „aus“ – dessen Skript kennt „nacht“ nicht, die Updates blieben aus.
# Anleitung: docs/entwickler/08-betrieb.md, „Updates jede Nacht“. Test: tests/deploy/test_server_updates.sh.
set -eu
BASIS=$(cd "$(dirname "$0")/.." && pwd)
APT=${WA_APT:-/etc/apt/apt.conf.d}
UNITS=${WA_UNITS:-/etc/systemd/system}
SYSTEMCTL=${WA_SYSTEMCTL:-systemctl}
PROTOKOLL=${WA_PROTOKOLL:-/var/log/unattended-upgrades/unattended-upgrades.log}
NEUSTART=${WA_NEUSTART:-/var/run/reboot-required}
EINSTELLUNG="$APT/99stafl-updates"   # 99: gilt vor den Dateien von Ubuntu (20auto-upgrades, 50unattended-upgrades)
TIMER="apt-daily.timer apt-daily-upgrade.timer"
ZUSATZ="apt-daily.timer apt-daily-upgrade.timer apt-daily-upgrade.service"   # Units, die hier ein stafl.conf bekommen

[ "$(id -u)" = 0 ] || [ -n "${WA_OHNE_ROOT:-}" ] || { echo "Abbruch: als root ausführen." >&2; exit 1; }

# Uhrzeit in deutscher Zeit, auch wenn der Server in UTC läuft. Persistent=false: ein verpasster Lauf wartet bis zur nächsten Nacht,
# statt nach einem Neustart am Tag sofort loszulegen
zeitgeber() { # Timer Uhrzeit
  mkdir -p "$UNITS/$1.d"
  printf '[Timer]\nOnCalendar=\nOnCalendar=*-*-* %s Europe/Berlin\nRandomizedDelaySec=0\nPersistent=false\n' "$2" > "$UNITS/$1.d/stafl.conf"
}

uebernehmen() {
  $SYSTEMCTL daemon-reload
  # shellcheck disable=SC2086  # bewusst zwei Timer
  $SYSTEMCTL enable $TIMER
  # shellcheck disable=SC2086
  $SYSTEMCTL restart $TIMER
}

entfernen() {
  rm -f "${APT:?}/99stafl-updates"
  for t in $ZUSATZ; do
    rm -f "${UNITS:?}/${t:?}.d/stafl.conf"
    rmdir "${UNITS:?}/${t:?}.d" 2>/dev/null || true
  done
}

einrichten() {
  # Der Pfad steht ungeschützt in der systemd-Unit (wie sicherung-extern.sh)
  case "$BASIS" in *[!A-Za-z0-9/._-]*) echo "Abbruch: Installationsordner $BASIS enthält Leerzeichen oder Sonderzeichen." >&2; exit 1 ;; esac
  dpkg-query -W -f='${Status}' unattended-upgrades 2>/dev/null | grep -q 'install ok installed' \
    || { echo "Abbruch: unattended-upgrades fehlt. Zuerst: apt-get update && apt-get install -y unattended-upgrades" >&2; exit 1; }
  # Ohne eingerichtete und erreichbare externe Kopie fände nachts nie ein Update statt – lieber gleich sagen
  EXTERN=$(sh "$BASIS/deploy/sicherung-extern.sh" status 2>&1) && case "$EXTERN" in "Externe Kopie: eingerichtet"*) true ;; *) false ;; esac \
    || { echo "Abbruch: Die externe Sicherung ist nicht einsatzbereit (sh deploy/sicherung-extern.sh status). Ohne sie gibt es keine Updates. Nichts geändert." >&2; exit 1; }
  cat > "$EINSTELLUNG" <<'CONF'
// Updates jede Nacht um 2 Uhr – angelegt von deploy/server-updates.sh, nicht von Hand ändern
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Allowed-Origins:: "${distro_id}:${distro_codename}-security";
Unattended-Upgrade::Allowed-Origins:: "${distro_id}:${distro_codename}-updates";
Unattended-Upgrade::Allowed-Origins:: "Docker:${distro_codename}";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-WithUsers "true";
Unattended-Upgrade::Automatic-Reboot-Time "now";
DPkg::Options:: "--force-confdef";
DPkg::Options:: "--force-confold";
CONF
  chmod 644 "$EINSTELLUNG"
  # apt liest die Datei ab sofort bei jedem Aufruf: Eine fehlerhafte würde auch Updates von Hand verhindern
  if ! apt-config dump 2>/dev/null | grep -qx 'Unattended-Upgrade::Automatic-Reboot "true";'; then
    entfernen; echo "Abbruch: apt übernimmt die Einstellung nicht. Nichts geändert." >&2; exit 1
  fi
  zeitgeber apt-daily.timer 01:40:00           # Paketlisten laden
  zeitgeber apt-daily-upgrade.timer 02:00:00   # Sicherung, Container, Betriebssystem, Neustart, falls nötig
  # Läuft im selben Dienst vor den Updates; scheitert es, startet systemd sie nicht. Keine Frist am Dienst: Ein Abbruch mitten im
  # Einspielen eines Pakets wäre schlimmer als ein langer Lauf – die Schritte davor haben eigene Fristen (nacht)
  mkdir -p "$UNITS/apt-daily-upgrade.service.d"
  printf '[Service]\nExecStartPre=/bin/sh %s/deploy/server-updates.sh nacht\n' "$BASIS" > "$UNITS/apt-daily-upgrade.service.d/stafl.conf"
  uebernehmen
  echo "Eingerichtet: jede Nacht um 2 Uhr deutscher Zeit Sicherung zu Hetzner, dann Updates, Neustart nur bei Bedarf."
}

# Vor den Updates (ExecStartPre von apt-daily-upgrade.service). Ende ungleich 0: In dieser Nacht wird nichts aktualisiert
nacht() {
  cd "$BASIS"
  echo "== Sicherung vor den Updates"
  timeout -k 60 2h sh deploy/sichern.sh --jetzt || { echo "Keine Updates in dieser Nacht: Datensicherung fehlgeschlagen." >&2; exit 1; }
  timeout -k 60 3h sh deploy/sicherung-extern.sh jetzt || { echo "Keine Updates in dieser Nacht: Kopie zu Hetzner fehlgeschlagen." >&2; exit 1; }
  echo "== Container-Updates"
  timeout -k 60 1h sh deploy/freigabe-einspielen.sh automatik || echo "Container-Updates nicht eingespielt (Grund oben). Das Betriebssystem wird trotzdem aktualisiert."
  echo "== Betriebssystem"
}

status() {
  if [ -f "$EINSTELLUNG" ]; then echo "Nächtliche Updates: eingerichtet"; else echo "Nächtliche Updates: nicht eingerichtet (Voreinstellung von Ubuntu)"; fi
  # shellcheck disable=SC2086
  $SYSTEMCTL list-timers $TIMER --no-pager || true
  echo "Wartende Updates: $(apt-get -s -o Debug::NoLocking=true dist-upgrade 2>/dev/null | grep -c '^Inst ' || true)"
  if [ -e "$NEUSTART" ]; then echo "Neustart: nötig"; else echo "Neustart: nicht nötig"; fi
  if [ -r "$PROTOKOLL" ]; then echo "Letztes Protokoll ($PROTOKOLL):"; tail -n 6 "$PROTOKOLL"; fi
  echo "Ganze letzte Nacht: journalctl -u apt-daily-upgrade.service --since yesterday"
}

case "${1:-}" in
  einrichten) einrichten; status ;;
  status) status ;;
  nacht) nacht ;;
  aus) entfernen; uebernehmen; echo "Nächtliche Updates entfernt – es gilt wieder die Voreinstellung von Ubuntu (nur Sicherheitsupdates, kein Neustart)." ;;
  *) echo "Aufruf: sh deploy/server-updates.sh einrichten|status|aus" >&2; exit 2 ;;
esac
