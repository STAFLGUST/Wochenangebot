#!/bin/sh
# Test von deploy/server-pruefen.sh (Grundhärtung des Servers, nur lesend) – mit Platzhaltern für sshd, ss, apt, systemctl,
# passwd, nft, ufw, getent und docker in einem Wegwerf-Ordner. Zwei Lagen: ein sauber eingestellter Server (keine Warnung,
# Ende 0) und ein nachlässiger (jede Prüfung warnt, Ende 1). Jeder Platzhalter schreibt seinen Aufruf mit: das Skript darf
# nur lesende Aufrufe machen.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
mkdir -p "$T/bin" "$T/i" "$T/w/etc" "$T/w/root/.ssh" "$T/w/var/run"
printf 'PRETTY_NAME="Ubuntu 24.04.3 LTS"\n' > "$T/w/etc/os-release"
printf '# Kommentar\nssh-ed25519 AAAAPLATZHALTER eins\n\nssh-ed25519 AAAAPLATZHALTER zwei\n' > "$T/w/root/.ssh/authorized_keys"
# Platzhalter: $LAGE = gut | schlecht (Datei $T/lage)
stub() { printf '#!/bin/sh\necho "%s $*" >> "%s/aufrufe"\nLAGE=$(cat "%s/lage")\n%s\n' "$1" "$T" "$T" "$2" > "$T/bin/$1"; chmod +x "$T/bin/$1"; }
stub id 'echo 0'
stub uname 'echo 6.8.0-probe'
stub sshd '[ ! -f "'"$T"'/ohne-ssh-dienst" ] || [ "$1" = -G ] || { echo "Missing privilege separation directory: /run/sshd" >&2; exit 255; }
[ "$1" = -T ] || [ "$1" = -G ] || exit 9
if [ "$LAGE" = gut ]; then printf "port 22\npermitrootlogin prohibit-password\npubkeyauthentication yes\npasswordauthentication no\nkbdinteractiveauthentication no\npermitemptypasswords no\n"
else printf "port 2222\npermitrootlogin yes\npubkeyauthentication no\npasswordauthentication yes\nkbdinteractiveauthentication yes\npermitemptypasswords yes\n"; fi'
stub systemctl 'case "$*" in
  "is-active --quiet fail2ban"|"is-enabled --quiet apt-daily-upgrade.timer") [ "$LAGE" = gut ] ;;
  *) echo "unerwartet: systemctl $*" >&2; exit 9 ;; esac'
stub apt-config '[ "$1" = dump ] || exit 9
if [ "$LAGE" = gut ]; then printf "APT::Periodic::Update-Package-Lists \"1\";\nAPT::Periodic::Unattended-Upgrade \"1\";\n"; else printf "APT::Periodic::Update-Package-Lists \"0\";\n"; fi'
stub dpkg-query '[ "$LAGE" = gut ] && printf "install ok installed" || exit 1'
stub apt-get 'case "$*" in "-s -o Debug::NoLocking=true upgrade") ;; *) echo "unerwartet: apt-get $*" >&2; exit 9 ;; esac
[ "$LAGE" = gut ] || printf "Inst libssl3t64 [3.0.13-0ubuntu3.5] (3.0.13-0ubuntu3.6 Ubuntu:24.04/noble-security [amd64])\nInst vim [2:9.1] (2:9.2 Ubuntu:24.04/noble-updates [amd64])\n"'
stub ss 'case "$*" in
  "-H -tln -p") printf "LISTEN 0 4096 127.0.0.53%%lo:53 0.0.0.0:* users:((\"systemd-resolve\",pid=1,fd=1))\nLISTEN 0 4096 0.0.0.0:22 0.0.0.0:* users:((\"sshd\",pid=2,fd=3))\nLISTEN 0 4096 [::]:22 [::]:* users:((\"sshd\",pid=2,fd=4))\nLISTEN 0 4096 0.0.0.0:443 0.0.0.0:* users:((\"docker-proxy\",pid=3,fd=4))\nLISTEN 0 4096 0.0.0.0:80 0.0.0.0:* users:((\"docker-proxy\",pid=4,fd=4))\nLISTEN 0 4096 127.0.0.1:8180 0.0.0.0:* users:((\"docker-proxy\",pid=5,fd=4))\n"
     [ "$LAGE" = gut ] || printf "LISTEN 0 4096 0.0.0.0:5432 0.0.0.0:* users:((\"postgres\",pid=6,fd=4))\n" ;;
  "-H -uln -p") printf "UNCONN 0 0 0.0.0.0:443 0.0.0.0:* users:((\"docker-proxy\",pid=7,fd=4))\nUNCONN 0 0 127.0.0.54:53 0.0.0.0:* users:((\"systemd-resolve\",pid=1,fd=2))\n"
     [ "$LAGE" = gut ] || printf "UNCONN 0 0 0.0.0.0:161 0.0.0.0:* users:((\"snmpd\",pid=8,fd=4))\n" ;;
  *) echo "unerwartet: ss $*" >&2; exit 9 ;; esac'
stub nft '[ "$*" = "list tables" ] || exit 9; [ "$LAGE" = gut ] && echo "table inet stafl_netzsperre" || true'
stub ufw '[ "$*" = status ] || exit 9; echo "Status: inactive"'
stub passwd '[ "$*" = "-S -a" ] || exit 9
if [ "$LAGE" = gut ]; then printf "root P 2026-10-01 0 99999 7 -1\nubuntu L 2026-10-01 0 99999 7 -1\nwww-data L 2026-10-01 0 99999 7 -1\n"
else printf "root P 2026-10-01 0 99999 7 -1\nubuntu P 2026-10-01 0 99999 7 -1\n"; fi'
stub getent '[ "$*" = "group docker" ] || exit 9; [ "$LAGE" = gut ] && echo "docker:x:999:" || echo "docker:x:999:ubuntu"'
cat > "$T/docker" <<STUB
#!/bin/sh
echo "docker \$*" >> "$T/aufrufe"
LAGE=\$(cat "$T/lage")
case "\$*" in
  info) [ ! -f "$T/ohne-docker" ] ;;
  "ps -q") printf 'c1\nc2\n' ;;
  "inspect -f {{.Name}} {{.HostConfig.ReadonlyRootfs}} {{json .HostConfig.CapDrop}} {{json .HostConfig.SecurityOpt}} c1")
    [ "\$LAGE" = gut ] && echo '/wochenangebot-app-mitarbeiter-1 true ["ALL"] ["no-new-privileges:true"]' || echo '/wochenangebot-app-mitarbeiter-1 false null null' ;;
  "inspect -f {{.Name}} {{.HostConfig.ReadonlyRootfs}} {{json .HostConfig.CapDrop}} {{json .HostConfig.SecurityOpt}} c2")
    echo '/wochenangebot-keycloak-1 false ["ALL"] ["no-new-privileges:true"]' ;;
  *) echo "unerwartet: docker \$*" >&2; exit 9 ;;
esac
STUB
chmod +x "$T/docker"
export DOCKER="$T/docker" WA_WURZEL="$T/w" PATH="$T/bin:$PATH" AUS CODE STAND
cd "$T/i" && touch docker-compose.yml .env .sicherung-extern-passwort && mkdir daten-geheim && chmod 600 .env .sicherung-extern-passwort && chmod 700 daten-geheim
vorher() { find "$T/i" "$T/w" -exec stat -c '%n %a %Y %s' {} + | sort; }
STAND=$(vorher)

echo gut > "$T/lage"; : > "$T/aufrufe"
AUS=$(sh "$REPO/deploy/server-pruefen.sh" 2>&1) && CODE=0 || CODE=$?
ok "sauberer Server: keine Warnung, Ende 0" '[ $CODE = 0 ] && ! echo "$AUS" | grep -q "^WARNUNG" && echo "$AUS" | grep -q "^0 Warnungen, 1 Hinweise. Dieses Skript hat nichts verändert."'
ok "SSH: nur mit Schlüssel, root ohne Passwort-Anmeldung, zwei hinterlegte Schlüssel gezählt (ohne Kommentar und Leerzeile)" \
  'echo "$AUS" | grep -q "^OK       Anmeldung mit Passwort ist aus" && echo "$AUS" | grep -q "^OK       root: Anmeldung mit Passwort ausgeschlossen (PermitRootLogin prohibit-password)" && echo "$AUS" | grep -q "root: 2 hinterlegte Schlüssel"'
ok "Updates: eingerichtet, nichts wartet, kein Neustart" 'echo "$AUS" | grep -q "^OK       automatische Sicherheitsupdates sind eingerichtet" && echo "$AUS" | grep -q "^OK       keine wartenden Updates" && echo "$AUS" | grep -q "^OK       kein Neustart ausstehend"'
ok "Ports: 22, 80, 443 und UDP 443 erwartet; nur auf 127.0.0.1 lauschende (53, 8180) nicht genannt; IPv4 und IPv6 nur einmal" \
  '[ "$(echo "$AUS" | grep -c "^OK       TCP 22 (sshd) – erwartet")" = 1 ] && echo "$AUS" | grep -q "^OK       TCP 80 (docker-proxy)" && echo "$AUS" | grep -q "^OK       TCP 443 (docker-proxy)" && echo "$AUS" | grep -q "^OK       UDP 443 (docker-proxy) – erwartet (HTTP/3)" && ! echo "$AUS" | grep -qE "(TCP|UDP) (53|8180) "'
ok "Firewall, Konten, Gruppe docker" 'echo "$AUS" | grep -q "^OK       Netzsperre eingerichtet" && echo "$AUS" | grep -q "^HINWEIS  nur root hat ein Passwort" && echo "$AUS" | grep -q "^OK       niemand außer root in der Gruppe docker"'
ok "Geheimnisse nicht für andere lesbar" 'echo "$AUS" | grep -q "^OK       .env (600)" && echo "$AUS" | grep -q "^OK       daten-geheim (700)"'
ok "Container: gehärtet (nur lesbar bzw. beschreibbar genannt)" 'echo "$AUS" | grep -q "^OK       wochenangebot-app-mitarbeiter-1: ohne Sonderrechte, keine Rechteausweitung, Dateisystem nur lesbar" && echo "$AUS" | grep -q "^OK       wochenangebot-keycloak-1: ohne Sonderrechte, keine Rechteausweitung (Dateisystem beschreibbar)"'
ok "Ausgabe ohne Adressen und Schlüssel (nur die Überschrift nennt 127.0.0.1)" '! echo "$AUS" | grep -v "^==" | grep -qE "[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+|AAAAPLATZHALTER|\[::\]"'

echo schlecht > "$T/lage"; : > "$T/aufrufe"; touch "$T/w/var/run/reboot-required"; chmod 644 .env; chmod 755 daten-geheim; STAND=$(vorher)
AUS=$(sh "$REPO/deploy/server-pruefen.sh" 2>&1) && CODE=0 || CODE=$?
ok "nachlässiger Server: Ende 1" '[ $CODE = 1 ]'
ok "SSH: Passwort-Anmeldung, root mit Passwort, Schlüssel aus, leere Passwörter – je eine Warnung" \
  'echo "$AUS" | grep -q "^WARNUNG  Anmeldung mit Passwort ist möglich" && echo "$AUS" | grep -q "^WARNUNG  root darf sich mit Passwort anmelden" && echo "$AUS" | grep -q "^WARNUNG  Anmeldung mit Schlüssel ist aus" && echo "$AUS" | grep -q "^WARNUNG  leere Passwörter sind erlaubt"'
ok "Updates: nicht eingerichtet, 1 Sicherheitsupdate von 2 wartet, Neustart nötig" 'echo "$AUS" | grep -q "^WARNUNG  automatische Sicherheitsupdates sind nicht eingerichtet" && echo "$AUS" | grep -q "^WARNUNG  1 Sicherheitsupdates warten (2 Updates insgesamt)" && echo "$AUS" | grep -q "^WARNUNG  Neustart nötig"'
ok "Ports: abweichender SSH-Port gilt als erwartet, 5432 und UDP 161 nicht" 'echo "$AUS" | grep -q "^WARNUNG  TCP 5432 (postgres) – nicht erwartet" && echo "$AUS" | grep -q "^WARNUNG  UDP 161 (snmpd) – nicht erwartet" && echo "$AUS" | grep -q "^WARNUNG  TCP 22 (sshd) – nicht erwartet"'
ok "Firewall fehlt (Hinweis), zweites Konto mit Passwort, Mitglied in docker" 'echo "$AUS" | grep -q "^HINWEIS  auf dem Server selbst ist keine Firewall erkennbar" && echo "$AUS" | grep -q "^WARNUNG  Konten mit Passwort: root ubuntu" && echo "$AUS" | grep -q "^WARNUNG  Gruppe docker hat Mitglieder (ubuntu)"'
ok "Geheimnisse für alle lesbar" 'echo "$AUS" | grep -q "^WARNUNG  .env ist für alle Konten des Servers lesbar (644)" && echo "$AUS" | grep -q "^WARNUNG  daten-geheim ist für alle Konten des Servers lesbar (755)"'
ok "Container ohne Härtung gewarnt, gehärteter nicht" 'echo "$AUS" | grep -q "^WARNUNG  wochenangebot-app-mitarbeiter-1: Linux-Sonderrechte nicht entzogen; Rechteausweitung nicht gesperrt;" && echo "$AUS" | grep -q "^OK       wochenangebot-keycloak-1"'
ok "Zusammenfassung zählt jede Warnzeile (auch die der Ports)" '[ "$(echo "$AUS" | grep -c "^WARNUNG")" = "$(echo "$AUS" | sed -n "s/^\([0-9]*\) Warnungen, .*/\1/p")" ] && [ "$(echo "$AUS" | grep -c "^HINWEIS")" = "$(echo "$AUS" | sed -n "s/^[0-9]* Warnungen, \([0-9]*\) Hinweise.*/\1/p")" ]'
ok "nur lesende Aufrufe: nichts außer den erwarteten Abfragen, keine Datei verändert" \
  '! grep -vE "^(id -u|uname -r|sshd -[TG]|systemctl is-(active|enabled) --quiet [a-z0-9.-]+|apt-config dump|dpkg-query -W .*|apt-get -s -o Debug::NoLocking=true upgrade|ss -H -[tu]ln -p|nft list tables|ufw status|passwd -S -a|getent group docker|docker (info|ps -q|inspect -f .*))$" "$T/aufrufe" | grep -q . && [ "$STAND" = "$(vorher)" ]'

# kein SSH-Dienst gestartet (Server nur über die Konsole des Anbieters bedient): sshd -T bricht ab, die Einstellungen werden trotzdem gelesen
touch "$T/ohne-ssh-dienst"; echo gut > "$T/lage"
AUS=$(PATH="$T/bin:/usr/bin:/bin" sh "$REPO/deploy/server-pruefen.sh" 2>&1) && CODE=0 || CODE=$?
ok "ohne laufenden SSH-Dienst (sshd -T bricht ab): Einstellungen über sshd -G gelesen" \
  'echo "$AUS" | grep -q "^OK       Anmeldung mit Passwort ist aus" && ! echo "$AUS" | grep -q "Einstellungen von SSH nicht lesbar" && grep -q "^sshd -G$" "$T/aufrufe"'
rm "$T/ohne-ssh-dienst"; echo schlecht > "$T/lage"

touch "$T/ohne-docker"; rm "$T/bin/sshd" "$T/bin/ss" "$T/bin/passwd"
printf '#!/bin/sh\nexit 1\n' > "$T/bin/sshd"; printf '#!/bin/sh\nexit 1\n' > "$T/bin/passwd"; chmod +x "$T/bin/sshd" "$T/bin/passwd"
echo gut > "$T/lage"; rm "$T/w/var/run/reboot-required"; chmod 600 .env; chmod 700 daten-geheim
AUS=$(PATH="$T/bin:/usr/bin:/bin" sh "$REPO/deploy/server-pruefen.sh" 2>&1) && CODE=0 || CODE=$?
ok "ohne Rechte bzw. Werkzeuge: Hinweise statt Abbruch (SSH, Konten, Docker; ss nur wenn es fehlt)" \
  'echo "$AUS" | grep -q "^HINWEIS  Einstellungen von SSH nicht lesbar" && echo "$AUS" | grep -q "^HINWEIS  Konten nicht lesbar" && echo "$AUS" | grep -q "^HINWEIS  Docker ist nicht erreichbar" && echo "$AUS" | grep -q "Dieses Skript hat nichts verändert."'
AUS=$(sh "$REPO/deploy/server-pruefen.sh" etwas 2>&1) && CODE=0 || CODE=$?
ok "mit Angabe: Aufruf erklärt, Ende 2" '[ $CODE = 2 ] && echo "$AUS" | grep -q "ändert nichts"'
cd "$T" && AUS=$(sh "$REPO/deploy/server-pruefen.sh" 2>&1) && CODE=0 || CODE=$?
ok "außerhalb des Installationsordners: abgelehnt" '[ $CODE = 2 ] && echo "$AUS" | grep -q "cd /opt/wochenangebot"'
echo "$PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
