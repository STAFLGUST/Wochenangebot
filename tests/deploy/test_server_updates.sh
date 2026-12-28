#!/bin/sh
# Test von deploy/server-updates.sh (Updates des Betriebssystems jede Nacht um 2 Uhr) in einem Wegwerf-Ordner: Platzhalter für
# systemctl, dpkg-query und apt-get, aber echtes apt-config (liest die Einstellung so, wie apt sie später liest) und echtes
# systemd-analyze (Uhrzeit in deutscher Zeit, auch über die Zeitumstellung). Geprüft: Quellen und Neustart, feste Uhrzeit,
# wiederholbar, Abbruch ohne Rest, wenn apt die Einstellung nicht übernimmt, vollständiger Rückweg.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
SKRIPT="$REPO/deploy/server-updates.sh"
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT
PASS=0; FAIL=0
export AUS="" CODE=0 ANFANG="" QUELLEN="" EINGERICHTET="" MIT=""   # nur in den Bedingungen von ok benutzt
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
command -v apt-config >/dev/null && command -v systemd-analyze >/dev/null || { echo "apt-config und systemd-analyze nötig (Ubuntu)"; exit 1; }

mkdir -p "$T/bin" "$T/apt" "$T/units"
# Auslieferungszustand von Ubuntu: nur Sicherheitsupdates, kein Neustart
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > "$T/apt/20auto-upgrades"
cat > "$T/apt/50unattended-upgrades" <<'CONF'
Unattended-Upgrade::Allowed-Origins {
	"${distro_id}:${distro_codename}";
	"${distro_id}:${distro_codename}-security";
};
Unattended-Upgrade::Automatic-Reboot "false";
CONF
printf 'Dir::Etc::Parts "%s/apt";\nDir::Etc::Main "%s/keine";\n' "$T" "$T" > "$T/apt.conf"
printf '#!/bin/sh\necho "$*" >> "%s/systemctl"\n' "$T" > "$T/bin/systemctl"
printf '#!/bin/sh\n[ ! -f "%s/fehlt" ] && printf "install ok installed"\n' "$T" > "$T/bin/dpkg-query"
printf '#!/bin/sh\n[ "$1" = -s ] || { echo "verboten: apt-get $*" >> "%s/verboten"; exit 9; }\nprintf "Inst a [1] (2)\\nInst b [1] (2)\\nConf a\\n"\n' "$T" > "$T/bin/apt-get"
chmod +x "$T/bin/"*
export APT_CONFIG="$T/apt.conf" PATH="$T/bin:$PATH" WA_OHNE_ROOT=1 WA_APT="$T/apt" WA_UNITS="$T/units" WA_NEUSTART="$T/neustart" WA_PROTOKOLL="$T/protokoll"
lauf() { : > "$T/systemctl"; AUS=$(sh "$SKRIPT" "$@" 2>&1) && CODE=0 || CODE=$?; }
wert() { apt-config dump | sed -n "s/^$1 \"\(.*\)\";\$/\1/p"; }
stand() { find "$T/apt" "$T/units" | sort; cat "$T/apt/"*; }
ANFANG=$(stand)

lauf status
ok "status vorher: nicht eingerichtet, zwei wartende Updates, kein Neustart nötig, nichts geändert" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "nicht eingerichtet" && echo "$AUS" | grep -qx "Wartende Updates: 2" && echo "$AUS" | grep -qx "Neustart: nicht nötig" && [ "$(stand)" = "$ANFANG" ]'

touch "$T/fehlt"; lauf einrichten
ok "ohne unattended-upgrades: Abbruch mit Hinweis, nichts geändert" '[ $CODE = 1 ] && echo "$AUS" | grep -q "apt-get install -y unattended-upgrades" && [ "$(stand)" = "$ANFANG" ] && [ ! -s "$T/systemctl" ]'
rm -f "$T/fehlt"

lauf einrichten
ok "einrichten: gelingt und zeigt den Stand" '[ $CODE = 0 ] && echo "$AUS" | grep -q "jede Nacht um 2 Uhr deutscher Zeit" && echo "$AUS" | grep -qx "Nächtliche Updates: eingerichtet"'
ok "apt übernimmt: täglich, Neustart bei Bedarf sofort nach dem Einspielen, auch wenn jemand angemeldet ist" \
  '[ "$(wert APT::Periodic::Update-Package-Lists)" = 1 ] && [ "$(wert APT::Periodic::Unattended-Upgrade)" = 1 ] && [ "$(wert Unattended-Upgrade::Automatic-Reboot)" = true ] && [ "$(wert Unattended-Upgrade::Automatic-Reboot-Time)" = now ] && [ "$(wert Unattended-Upgrade::Automatic-Reboot-WithUsers)" = true ]'
QUELLEN=$(wert Unattended-Upgrade::Allowed-Origins::)
ok "Quellen: Ubuntu mit Sicherheits- und übrigen Updates und Docker, sonst nichts (keine Vorabfassungen)" \
  '(for q in "\${distro_id}:\${distro_codename}-security" "\${distro_id}:\${distro_codename}-updates" "Docker:\${distro_codename}"; do echo "$QUELLEN" | grep -qxF "$q" || exit 1; done) && ! echo "$QUELLEN" | grep -qE "proposed|backports"'
ok "eigene Einstellungen in /etc bleiben bei neuen Paketfassungen" '[ "$(wert DPkg::Options:: | tr "\n" " ")" = "--force-confdef --force-confold " ]'
ok "beide Zeitgeber neu eingelesen, eingeschaltet, neu gestartet" \
  '[ "$(sed -n 1,3p "$T/systemctl" | tr "\n" "|")" = "daemon-reload|enable apt-daily.timer apt-daily-upgrade.timer|restart apt-daily.timer apt-daily-upgrade.timer|" ]'
zeile() { sed -n 's/^OnCalendar=\(..*\)$/\1/p' "$T/units/$1.d/stafl.conf"; }
ok "Zeitgeber ersetzt die Uhrzeit von Ubuntu, ohne Zufallszeit und ohne Nachholen am Tag" \
  '(for t in apt-daily apt-daily-upgrade; do f="$T/units/$t.timer.d/stafl.conf"; [ "$(sed -n 2p "$f")" = "OnCalendar=" ] && [ "$(grep -c "^OnCalendar=." "$f")" = 1 ] && grep -qx "RandomizedDelaySec=0" "$f" && grep -qx "Persistent=false" "$f" || exit 1; done)'
um() { TZ=UTC systemd-analyze calendar --base-time="$2" "$(zeile "$1")" | sed -n 's/^ *Next elapse: *//p'; }
ok "Winter: 2 Uhr deutscher Zeit = 1 Uhr UTC; Paketlisten vorher" '[ "$(um apt-daily-upgrade.timer "2027-01-10 12:00 UTC")" = "Mon 2027-01-11 01:00:00 UTC" ] && [ "$(um apt-daily.timer "2027-01-10 12:00 UTC")" = "Mon 2027-01-11 00:40:00 UTC" ]'
ok "Sommer: 2 Uhr deutscher Zeit = 0 Uhr UTC" '[ "$(um apt-daily-upgrade.timer "2027-07-10 12:00 UTC")" = "Sun 2027-07-11 00:00:00 UTC" ]'
ok "immer vor der Datensicherung (02:30 Uhr UTC, sicherung-einrichten.sh)" 'grep -qx "OnCalendar=\*-\*-\* 02:30:00" "$REPO/deploy/sicherung-einrichten.sh"'

EINGERICHTET=$(stand); lauf einrichten
ok "erneut einrichten: gleicher Stand" '[ $CODE = 0 ] && [ "$(stand)" = "$EINGERICHTET" ]'
touch "$T/neustart"; printf 'eins\nzwei\n' > "$T/protokoll"; lauf status
ok "status: Neustart nötig und letztes Protokoll" 'echo "$AUS" | grep -qx "Neustart: nötig" && echo "$AUS" | tail -n 1 | grep -qx zwei'

lauf aus
ok "aus: Voreinstellung von Ubuntu vollständig zurück, Zeitgeber neu eingelesen" '[ $CODE = 0 ] && [ "$(stand)" = "$ANFANG" ] && [ "$(wert Unattended-Upgrade::Automatic-Reboot)" = false ] && grep -qx daemon-reload "$T/systemctl"'

printf 'Unattended-Upgrade::Automatic-Reboot "false";\n' > "$T/apt/99zz-anbieter"; MIT=$(stand); lauf einrichten
ok "setzt sich eine andere Datei durch: Abbruch, kein Rest" '[ $CODE = 1 ] && echo "$AUS" | grep -q "Nichts geändert" && [ "$(stand)" = "$MIT" ] && [ ! -s "$T/systemctl" ]'
lauf; ok "ohne Angabe: nur der Aufruf" '[ $CODE = 2 ] && echo "$AUS" | grep -q "einrichten|status|aus"'
WA_OHNE_ROOT="" ; export WA_OHNE_ROOT; printf '#!/bin/sh\necho 1000\n' > "$T/bin/id"; chmod +x "$T/bin/id"; lauf einrichten
ok "nicht als root: Abbruch" '[ $CODE = 1 ] && echo "$AUS" | grep -q "als root"'
ok "spielt selbst nie etwas ein" '[ ! -e "$T/verboten" ]'

echo "$PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
