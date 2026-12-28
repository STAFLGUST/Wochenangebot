#!/bin/sh
# Updates des Betriebssystems jede Nacht um 2 Uhr deutscher Zeit (Auftrag des Inhabers 28.12.2026). Als root auf dem Server:
#
#   sh /opt/wochenangebot/deploy/server-updates.sh einrichten   # einmalig; erneut ausführen übernimmt Änderungen
#   sh /opt/wochenangebot/deploy/server-updates.sh status       # nächster Lauf, wartende Updates, letztes Protokoll (ändert nichts)
#   sh /opt/wochenangebot/deploy/server-updates.sh aus          # zurück auf die Voreinstellung von Ubuntu
#
# Nutzt nur, was Ubuntu mitbringt (unattended-upgrades mit apt-daily.timer und apt-daily-upgrade.timer). Die Voreinstellung spielt
# allein Sicherheitsupdates ein, irgendwann zwischen 6 und 7 Uhr und ohne Neustart: Ein neuer Kernel wirkt dann nie von selbst.
# Hier: alle Updates von Ubuntu und Docker, feste Uhrzeit, danach Neustart – nur, wenn ein Update ihn verlangt. Die Seiten sind
# dabei einige Minuten nicht erreichbar; die Container starten von selbst wieder (restart in den Compose-Dateien).
# Eigene Einstellungen in /etc bleiben, wenn ein Paket eine neue Fassung mitbringt (sonst ließe unattended-upgrades es liegen).
#
# Nicht dabei: die Images der Container. Sie sind über ihren Digest festgelegt und kommen nur mit einem freigegebenen Release
# (.github/workflows/sicherheitsupdates.yml, docs/entwickler/08-betrieb.md). Test: tests/deploy/test_server_updates.sh.
set -eu
APT=${WA_APT:-/etc/apt/apt.conf.d}
UNITS=${WA_UNITS:-/etc/systemd/system}
SYSTEMCTL=${WA_SYSTEMCTL:-systemctl}
PROTOKOLL=${WA_PROTOKOLL:-/var/log/unattended-upgrades/unattended-upgrades.log}
NEUSTART=${WA_NEUSTART:-/var/run/reboot-required}
EINSTELLUNG="$APT/99stafl-updates"   # 99: gilt vor den Dateien von Ubuntu (20auto-upgrades, 50unattended-upgrades)
TIMER="apt-daily.timer apt-daily-upgrade.timer"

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
  for t in $TIMER; do
    rm -f "${UNITS:?}/${t:?}.d/stafl.conf"
    rmdir "${UNITS:?}/${t:?}.d" 2>/dev/null || true
  done
}

einrichten() {
  dpkg-query -W -f='${Status}' unattended-upgrades 2>/dev/null | grep -q 'install ok installed' \
    || { echo "Abbruch: unattended-upgrades fehlt. Zuerst: apt-get update && apt-get install -y unattended-upgrades" >&2; exit 1; }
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
  zeitgeber apt-daily-upgrade.timer 02:00:00   # einspielen, danach Neustart, falls nötig
  uebernehmen
  echo "Eingerichtet: Updates jede Nacht um 2 Uhr deutscher Zeit, Neustart nur bei Bedarf."
}

status() {
  if [ -f "$EINSTELLUNG" ]; then echo "Nächtliche Updates: eingerichtet"; else echo "Nächtliche Updates: nicht eingerichtet (Voreinstellung von Ubuntu)"; fi
  # shellcheck disable=SC2086
  $SYSTEMCTL list-timers $TIMER --no-pager || true
  echo "Wartende Updates: $(apt-get -s -o Debug::NoLocking=true dist-upgrade 2>/dev/null | grep -c '^Inst ' || true)"
  if [ -e "$NEUSTART" ]; then echo "Neustart: nötig"; else echo "Neustart: nicht nötig"; fi
  if [ -r "$PROTOKOLL" ]; then echo "Letztes Protokoll ($PROTOKOLL):"; tail -n 6 "$PROTOKOLL"; fi
}

case "${1:-}" in
  einrichten) einrichten; status ;;
  status) status ;;
  aus) entfernen; uebernehmen; echo "Nächtliche Updates entfernt – es gilt wieder die Voreinstellung von Ubuntu (nur Sicherheitsupdates, kein Neustart)." ;;
  *) echo "Aufruf: sh deploy/server-updates.sh einrichten|status|aus" >&2; exit 2 ;;
esac
