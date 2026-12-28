#!/bin/sh
# Holt neue Versionen aus GitHub und spielt sie ein (läuft alle 2 Minuten per systemd-Timer).
# .env und daten/ werden nie verändert (außer der Statusdatei daten/sicherung.php der Datensicherung).
set -eu
cd "${WA_BASIS:-/opt/wochenangebot}"   # überschreibbar nur für Tests
# Übergang: Solange die Sicherung keine eigene Zeitsteuerung hat (deploy/sicherung-einrichten.sh),
# läuft sie hier mit (höchstens 1× pro Tag). Fehler blockieren die Aktualisierung nicht, werden aber vom
# Sicherungsskript selbst als Status gespeichert und gemeldet.
if ! systemctl is-enabled --quiet wochenangebot-sicherung.timer 2>/dev/null; then
  sh deploy/sichern.sh || echo "Hinweis: Datensicherung fehlgeschlagen – Status im Bereich Sicherheit"
fi
# Nächtliche Updates (server-updates.sh: Sicherung, Container, Betriebssystem, Neustart) laufen allein: Ein Release dazwischen träfe auf
# ein Docker, das gerade neu startet. Der Dienst ist bis zum Ende „activating“ (oneshot)
if [ "$(systemctl show -p ActiveState --value apt-daily-upgrade.service 2>/dev/null || true)" = activating ]; then
  echo "Nächtliche Updates laufen – nächster Versuch danach"; exit 0
fi
. deploy/release-gemeinsam.sh
sperren -n || { echo "Ein anderer Lauf wechselt gerade den Stand – nächster Versuch beim nächsten Lauf"; exit 0; }
# Gesamtfrist der Unit (einrichten.sh) auf älteren Servern nachtragen, kein Konsolenschritt nötig: ohne sie hielte ein hängender
# Lauf alle weiteren auf. Bricht systemd ihn ab, bringt der nächste einen begonnenen Wechsel zu Ende (release-gemeinsam.sh)
UNIT=${WA_UNITS:-/etc/systemd/system}/wochenangebot-update.service
if [ -f "$UNIT" ] && ! grep -q '^TimeoutStartSec=' "$UNIT"; then
  { sed -i 's/^\[Service\]$/&\nTimeoutStartSec=2h/' "$UNIT" && systemctl daemon-reload; } || echo "Hinweis: Frist in $UNIT nicht eingetragen"
fi
# Bereitstellung des aktiven Stands sicherstellen (Versionsnummern, Prüfliste der Dateiprüfung aus dem Commit). Schreibt
# nur, wenn etwas fehlt – z. B. nach dem ersten Release mit deploy/bereitstellen.py, den noch das alte Skript eingespielt
# hat, oder nach einem „git reset“ von Hand. Eine anders veränderte Datei bleibt unangetastet (meldet die Dateiprüfung).
if [ -f deploy/bereitstellen.py ]; then
  python3 deploy/bereitstellen.py || echo "Hinweis: Bereitstellung unvollständig (Versionsnummern/Prüfliste)"
fi
# Release-Modus (nach deploy/release-modus-einrichten.sh): nur noch von Hand freigegebene Releases einspielen
if [ -f .release-modus ]; then
  exec 8>&-   # freigabe-einspielen.sh sperrt selbst
  exec sh deploy/freigabe-einspielen.sh
fi
abholen
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] && exit 0
ALT=$(git rev-parse HEAD)
git reset -q --hard origin/main
if [ -f deploy/bereitstellen.py ]; then python3 deploy/bereitstellen.py || echo "Hinweis: Bereitstellung unvollständig"; fi
container_erneuern "$ALT" HEAD 0
echo "Aktualisiert auf $(git log -1 --format='%h %s')"
