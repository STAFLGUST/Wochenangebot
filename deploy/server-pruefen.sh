#!/bin/sh
# Grundhärtung des Servers prüfen – NUR LESEND: dieses Skript ändert nichts (keine Einstellung, kein Paket, kein Dienst).
# Auftrag des Inhabers 30.11.2026: wie der Server selbst eingestellt ist (SSH, Betriebssystem-Updates, offene Ports),
# steht nicht im Repository – der wöchentliche Lauf „Sicherheitsupdates“ erneuert nur die Docker-Images.
#
#   cd /opt/wochenangebot && sh deploy/server-pruefen.sh        # als root
#
# Geprüft wird: SSH (Anmeldung nur mit Schlüssel), automatische Sicherheitsupdates des Betriebssystems und wartende
# Updates, von außen ansprechbare Ports, Firewall auf dem Server, Konten mit Passwort, Dateirechte der Geheimnisse und die
# Härtung der laufenden Container (docker-compose.yml, ADR-007). Ausgabe je Zeile: OK, HINWEIS (ansehen) oder WARNUNG
# (beheben – Änderungen am Server nur mit Freigabe des Inhabers, AGENTS.md Regel 2). Ende: 0 = keine Warnung, 1 = Warnungen.
# Die Ausgabe nennt keine Adressen, Schlüssel oder Passwörter und kann weitergegeben werden.
# Nicht sichtbar von hier: die Firewall beim Anbieter (Hostinger) und die Einstellungen bei bunny.net.
# Test: tests/deploy/test_server_pruefen.sh (Platzhalter für sshd, ss, apt, systemctl, docker …; WA_WURZEL = anderes /).
set -eu
W=${WA_WURZEL:-}                       # nur für den Test: Dateien unter einem anderen Wurzelordner lesen
DOCKER=${DOCKER:-docker}
[ $# = 0 ] || { echo "Aufruf: sh deploy/server-pruefen.sh   (ohne Angaben; ändert nichts)" >&2; exit 2; }
[ -f docker-compose.yml ] || { echo "Bitte im Installationsordner ausführen: cd /opt/wochenangebot" >&2; exit 2; }
WARN=0; HINW=0
ok() { echo "OK       $1"; }
hinweis() { HINW=$((HINW + 1)); echo "HINWEIS  $1"; }
warnung() { WARN=$((WARN + 1)); echo "WARNUNG  $1"; }
hat() { command -v "$1" >/dev/null 2>&1; }

echo "== System"
[ -r "$W/etc/os-release" ] && sed -n 's/^PRETTY_NAME="\{0,1\}\([^"]*\)"\{0,1\}$/         \1/p' "$W/etc/os-release"
echo "         Kernel $(uname -r)"
[ "$(id -u)" = 0 ] || hinweis "nicht als root gestartet – SSH, Konten und Docker lassen sich dann nur teilweise lesen"

echo; echo "== SSH"
# sshd -T bricht ab, solange kein SSH-Dienst läuft (Ubuntu startet ihn erst mit der ersten Verbindung: /run/sshd fehlt) –
# auf einem Server, den man nur über die Konsole des Anbieters bedient, also immer. -G liest dieselben Einstellungen ohne das.
SSHD=$(sshd -T 2>/dev/null) || SSHD=$(sshd -G 2>/dev/null) || SSHD=
wert() { printf '%s\n' "$SSHD" | awk -v k="$1" 'tolower($1) == k { print tolower($2); exit }'; }
if [ -z "$SSHD" ]; then
  hinweis "Einstellungen von SSH nicht lesbar (sshd -T und sshd -G; als root ausführen)"
else
  PW=$(wert passwordauthentication); KBD=$(wert kbdinteractiveauthentication); ROOT=$(wert permitrootlogin)
  if [ "$PW" = no ] && [ "$KBD" != yes ]; then ok "Anmeldung mit Passwort ist aus – nur mit Schlüssel"
  else warnung "Anmeldung mit Passwort ist möglich (PasswordAuthentication $PW, KbdInteractiveAuthentication ${KBD:-?}) – besser nur mit Schlüssel"; fi
  case "$ROOT" in
    no|prohibit-password|without-password|forced-commands-only) ok "root: Anmeldung mit Passwort ausgeschlossen (PermitRootLogin $ROOT)" ;;
    yes) if [ "$PW" = no ] && [ "$KBD" != yes ]; then hinweis "PermitRootLogin yes – wirkt wegen der abgeschalteten Passwörter wie nur mit Schlüssel; klarer wäre prohibit-password"
         else warnung "root darf sich mit Passwort anmelden (PermitRootLogin yes)"; fi ;;
    *) hinweis "PermitRootLogin: ${ROOT:-nicht gesetzt}" ;;
  esac
  [ "$(wert pubkeyauthentication)" = yes ] && ok "Anmeldung mit Schlüssel ist an" || warnung "Anmeldung mit Schlüssel ist aus (PubkeyAuthentication)"
  [ "$(wert permitemptypasswords)" = yes ] && warnung "leere Passwörter sind erlaubt (PermitEmptyPasswords yes)"
fi
SSHPORT=$(wert port); SSHPORT=${SSHPORT:-22}
if [ -r "$W/root/.ssh/authorized_keys" ]; then
  N=$(grep -cvE '^[[:space:]]*(#|$)' "$W/root/.ssh/authorized_keys" || true)
  echo "         root: $N hinterlegte Schlüssel – bitte prüfen, ob alle bekannt und noch nötig sind"
fi
if hat systemctl && systemctl is-active --quiet fail2ban 2>/dev/null; then ok "fail2ban läuft (sperrt Adressen nach Fehlversuchen)"
else hinweis "fail2ban läuft nicht – ohne Passwort-Anmeldung kein Muss, hält aber die Protokolle ruhig"; fi

echo; echo "== Sicherheitsupdates des Betriebssystems"
if hat apt-config; then
  PERIODISCH=$(apt-config dump 2>/dev/null | grep -E '^APT::Periodic::(Update-Package-Lists|Unattended-Upgrade) ' || true)
  listen=$(printf '%s\n' "$PERIODISCH" | sed -n 's/^APT::Periodic::Update-Package-Lists "\([0-9]*\)";$/\1/p')
  auto=$(printf '%s\n' "$PERIODISCH" | sed -n 's/^APT::Periodic::Unattended-Upgrade "\([0-9]*\)";$/\1/p')
  if [ "${listen:-0}" -ge 1 ] && [ "${auto:-0}" -ge 1 ] && dpkg-query -W -f='${Status}' unattended-upgrades 2>/dev/null | grep -q 'install ok installed'; then
    ok "automatische Sicherheitsupdates sind eingerichtet (unattended-upgrades)"
    if hat systemctl && ! systemctl is-enabled --quiet apt-daily-upgrade.timer 2>/dev/null; then warnung "… aber der Zeitgeber apt-daily-upgrade.timer ist aus – die Updates laufen nicht"; fi
  else
    warnung "automatische Sicherheitsupdates sind nicht eingerichtet (unattended-upgrades fehlt oder ist aus) – das Betriebssystem bleibt ohne Handarbeit ungepatcht"
  fi
  # nur Probelauf (-s): liest die Paketlisten, ändert nichts
  PROBE=$(apt-get -s -o Debug::NoLocking=true upgrade 2>/dev/null | grep '^Inst ' || true)
  ALLE=$(printf '%s\n' "$PROBE" | grep -c . || true); SICH=$(printf '%s\n' "$PROBE" | grep -ci 'security' || true)
  if [ "$SICH" -gt 0 ]; then warnung "$SICH Sicherheitsupdates warten ($ALLE Updates insgesamt)"
  elif [ "$ALLE" -gt 0 ]; then hinweis "$ALLE Updates warten (keine davon als Sicherheitsupdate gekennzeichnet)"
  else ok "keine wartenden Updates (Stand der zuletzt geladenen Paketlisten)"; fi
else
  hinweis "kein apt gefunden – Updates des Betriebssystems hier nicht prüfbar"
fi
if [ -e "$W/var/run/reboot-required" ]; then warnung "Neustart nötig: ein eingespieltes Update (meist der Kernel) wirkt erst danach"
else ok "kein Neustart ausstehend"; fi

echo; echo "== Von außen ansprechbare Ports (lauschen nicht nur auf 127.0.0.1)"
# erwartet: SSH, Caddy (80/443 TCP; 443 UDP = HTTP/3). Alles andere ansehen – auch wenn eine Firewall davor es sperrt.
if hat ss; then
  ports() {   # $1 = -tln bzw. -uln → Zeilen „Port Programm“
    ss -H "$1" -p 2>/dev/null | awk '{
      a = $4; n = split(a, t, ":"); port = t[n]; adr = substr(a, 1, length(a) - length(port) - 1)
      if (adr ~ /^127\./ || adr == "[::1]" || adr ~ /%lo$/) next
      prog = "?"; if (match($0, /users:\(\("[^"]+"/)) prog = substr($0, RSTART + 9, RLENGTH - 10)
      print port, prog }' | sort -un
  }
  TCP=$(ports -tln); UDP=$(ports -uln)
  [ -n "$TCP$UDP" ] || hinweis "keine lauschenden Ports gefunden (ss; als root ausführen)"
  printf '%s\n' "$TCP" | while read -r port prog; do
    [ -n "$port" ] || continue
    case "$port" in "$SSHPORT"|80|443) echo "OK       TCP $port ($prog) – erwartet" ;; *) echo "WARNUNG  TCP $port ($prog) – nicht erwartet: schließen oder prüfen, dass die Firewall ihn sperrt" ;; esac
  done
  printf '%s\n' "$UDP" | while read -r port prog; do
    [ -n "$port" ] || continue
    case "$port" in 443) echo "OK       UDP $port ($prog) – erwartet (HTTP/3)" ;; 68|546) echo "OK       UDP $port ($prog) – Adressvergabe des Anbieters (DHCP)" ;; *) echo "WARNUNG  UDP $port ($prog) – nicht erwartet: schließen oder prüfen, dass die Firewall ihn sperrt" ;; esac
  done
  # die Schleifen laufen in einer Unterschale – Warnungen hier noch einmal zählen
  UNERW=$( { printf '%s\n' "$TCP" | awk -v s="$SSHPORT" 'NF && $1 != s && $1 != 80 && $1 != 443'; printf '%s\n' "$UDP" | awk 'NF && $1 != 443 && $1 != 68 && $1 != 546'; } | grep -c . || true)
  WARN=$((WARN + UNERW))
else
  hinweis "ss nicht gefunden – offene Ports hier nicht prüfbar"
fi

echo; echo "== Firewall auf dem Server"
FW=0
if hat nft && nft list tables 2>/dev/null | grep -q 'inet stafl_netzsperre'; then FW=1; ok "Netzsperre eingerichtet (nftables, Tabelle stafl_netzsperre) – Stand: sh deploy/cdn-netzsperre.sh status"; fi
if hat ufw && ufw status 2>/dev/null | grep -qi '^Status: active'; then FW=1; ok "ufw ist aktiv"; fi
[ "$FW" = 1 ] || hinweis "auf dem Server selbst ist keine Firewall erkennbar – dann schützt nur die Firewall beim Anbieter (von hier nicht sichtbar)"

echo; echo "== Konten"
if KONTEN=$(passwd -S -a 2>/dev/null) && [ -n "$KONTEN" ]; then
  MITPW=$(printf '%s\n' "$KONTEN" | awk '$2 == "P" { print $1 }' | tr '\n' ' ' | sed 's/ $//')
  case "$MITPW" in
    "") ok "kein Konto hat ein Passwort (Anmeldung nur mit Schlüssel)" ;;
    root) hinweis "nur root hat ein Passwort (für die Notfallkonsole des Anbieters) – lang und einmalig halten" ;;
    *) warnung "Konten mit Passwort: $MITPW – jedes nicht benötigte sperren" ;;
  esac
else
  hinweis "Konten nicht lesbar (passwd -S -a; als root ausführen)"
fi
if hat getent; then
  DG=$(getent group docker 2>/dev/null | cut -d: -f4)
  [ -z "$DG" ] && ok "niemand außer root in der Gruppe docker" || warnung "Gruppe docker hat Mitglieder ($DG) – das ist gleichbedeutend mit root"
fi

echo; echo "== Dateirechte der Geheimnisse (nicht für andere lesbar)"
for f in .env .sicherung-extern-passwort .sicherung-extern-schluessel daten-geheim daten-anmeldung daten-intern; do
  [ -e "$f" ] || continue
  R=$(stat -c '%a' "$f" 2>/dev/null) || continue
  case "$R" in *0) ok "$f ($R)" ;; *) warnung "$f ist für alle Konten des Servers lesbar ($R) – chmod o-rwx" ;; esac
done

echo; echo "== Härtung der laufenden Container"
if $DOCKER info >/dev/null 2>&1; then
  for c in $($DOCKER ps -q 2>/dev/null); do
    Z=$($DOCKER inspect -f '{{.Name}} {{.HostConfig.ReadonlyRootfs}} {{json .HostConfig.CapDrop}} {{json .HostConfig.SecurityOpt}}' "$c" 2>/dev/null) || continue
    set -- $Z
    NAME=${1#/}; NURLESEN=$2; CAPS=$3; SECOPT=$4
    FEHLT=
    case "$CAPS" in *ALL*) ;; *) FEHLT="$FEHLT Linux-Sonderrechte nicht entzogen;" ;; esac
    case "$SECOPT" in *no-new-privileges*) ;; *) FEHLT="$FEHLT Rechteausweitung nicht gesperrt;" ;; esac
    if [ -n "$FEHLT" ]; then warnung "$NAME:$FEHLT"
    elif [ "$NURLESEN" = true ]; then ok "$NAME: ohne Sonderrechte, keine Rechteausweitung, Dateisystem nur lesbar"
    else ok "$NAME: ohne Sonderrechte, keine Rechteausweitung (Dateisystem beschreibbar)"; fi
  done
else
  hinweis "Docker ist nicht erreichbar (als root ausführen?) – Container nicht geprüft"
fi

echo; echo "== Zusammenfassung"
echo "$WARN Warnungen, $HINW Hinweise. Dieses Skript hat nichts verändert."
[ "$WARN" = 0 ]
