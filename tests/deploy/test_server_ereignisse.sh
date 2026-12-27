#!/bin/sh
# Test der Server-Ereignisse (deploy/server-ereignisse.sh, deploy/server_ereignisse.py, app/api/lib/server-lage.php) – die ganze
# Kette vom Journal bis in die gespeicherten Daten: Platzhalter für journalctl, docker, nft, df, systemctl und server-pruefen.sh
# liefern Angaben in der Form der echten Werkzeuge, der Platzhalter für „docker compose exec … php“ führt das echte PHP mit einer
# Kopie der Anwendung aus. Geprüft: einrichten, jetzt, status, aus; was gezählt, was gemeldet und was nie ausgegeben wird;
# erfundene Benutzernamen, Zeilenumbrüche und fremde Konten im Journal; Fluten; fehlende und hängende Werkzeuge; Anwendung nicht
# erreichbar; Rückfall auf einen älteren Stand. Nur Adressen aus Dokumentationsnetzen.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
command -v php >/dev/null 2>&1 || { echo "übersprungen: php fehlt"; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0; AUS=""; CODE=0; M="$T/zustand/meldung"
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; printf '%s\n' "$AUS" | sed 's/^/    /'; sed 's/^/    | /' "$M" 2>/dev/null || true; fi; }
mkdir -p "$T/i/deploy" "$T/i/daten" "$T/bin" "$T/units" "$T/app" "$T/wurzel/var/run"
cp -R "$REPO/app/." "$T/app/"; rm -rf "$T/app/data"; mkdir "$T/app/data"
cp "$REPO/deploy/server-ereignisse.sh" "$REPO/deploy/server_ereignisse.py" "$T/i/deploy/"
export PATH="$T/bin:$PATH" WA_ZUSTAND="$T/zustand" WA_UNITS="$T/units" WA_OHNE_ROOT=1 WA_WURZEL="$T/wurzel" WA_APP_DIR="$T/app" T M AUS CODE PASS

# Journal: Zeilen „Zähler<TAB>Kennung<TAB>uid<TAB>Text“; der Platzhalter wendet Filter und Zeiger an wie journalctl
cat > "$T/bin/journalctl" <<'PY'
#!/usr/bin/env python3
import json, os, sys, time
T = os.environ['T']
if os.path.exists(T + '/journal-haengt'): time.sleep(60)
if os.path.exists(T + '/journal-kaputt'): sys.exit(1)
ab = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--after-cursor=')), None)
if ab and not ab.startswith('z'): sys.exit(1)
assert ab or '--since=-1h' in sys.argv
assert sys.argv[-6:] == ['_UID=0', 'SYSLOG_IDENTIFIER=sshd', 'SYSLOG_IDENTIFIER=sshd-session', '+', 'SYSLOG_IDENTIFIER=sudo', 'SYSLOG_IDENTIFIER=su']
for n, z in enumerate(open(T + '/journal', encoding='utf-8') if os.path.exists(T + '/journal') else [], 1):
    kennung, uid, text = json.loads(z)
    if ab and n <= int(ab[1:]): continue
    if not (kennung in ('sshd', 'sshd-session') and uid == 0 or kennung in ('sudo', 'su')): continue
    if text == 'BINAER': text = [255, 254]   # so liefert journalctl Meldungen, die kein Text sind
    print(json.dumps({'__CURSOR': 'z%d' % n, '__REALTIME_TIMESTAMP': str(int(time.time() * 1e6)), 'SYSLOG_IDENTIFIER': kennung, 'MESSAGE': text}))
PY
cat > "$T/bin/docker" <<'STUB'
#!/bin/sh
echo "docker $*" >> "$T/aufrufe"
case "$1" in
  compose) [ ! -f "$T/app-weg" ] || { cat > /dev/null; echo "service \"app-mitarbeiter\" is not running"; exit 1; }
    [ ! -f "$T/app-stumm" ] || { shift 6; "$@" > /dev/null; exit 1; }
    [ ! -f "$T/app-boese" ] || { cat > /dev/null; while printf '\033[31mGemeldet. Ende 0\n'; do :; done; exit 0; }
    shift 6; exec "$@" ;;
  ps) [ ! -f "$T/docker-weg" ] || exit 1; sed 's/ .*//' "$T/container" ;;
  inspect) cat "$T/container" ;;
  events) cat "$T/ereignisse" 2>/dev/null || true ;;
esac
STUB
cat > "$T/bin/nft" <<'STUB'
#!/bin/sh
[ -f "$T/nft" ] || exit 1
printf 'table inet stafl_netzsperre {\n\tchain fremd {\n\t\tlimit rate 6/minute burst 12 packets log prefix "stafl-netzsperre: " level info\n%s\n\t}\n' "$(cat "$T/nft-modus")"
printf '\t\tip saddr != @bunny4 counter packets %s bytes 60 jump fremd\n\t\tip6 saddr != @bunny6 counter packets 1 bytes 60 jump fremd\n}\n' "$(cat "$T/nft")"
STUB
printf '\t\tdrop\n' > "$T/nft-modus"
printf '#!/bin/sh\nprintf "Filesystem 1024-blocks Used Available Capacity Mounted on\\n/dev/sda1 419430400 %%s %%s 1%%%% /\\n" $(cat "%s/platte")\n' "$T" > "$T/bin/df"
printf '#!/bin/sh\necho "systemctl $*" >> "%s/aufrufe"\n[ "$1" != is-active ] || echo active\n' "$T" > "$T/bin/systemctl"
chmod +x "$T/bin/"*
echo "209715200 209715200" > "$T/platte"   # 50 % frei, 200 GiB
A=aaaaaaaaaaaaaaaa; B=bbbbbbbbbbbbbbbb
printf '%s /wa-app-1 4\n%s /wa-app-mitarbeiter-1 0\n' "$A" "$B" > "$T/container"
cat > "$T/i/deploy/server-pruefen.sh" <<'STUB'
echo lauf >> "$T/pruefungen"; cat "$T/warnungen"; echo; echo "== Zusammenfassung"; exit 1
STUB
printf 'OK       alles gut\nWARNUNG  3 Sicherheitsupdates warten (5 Updates insgesamt)\nHINWEIS  nur ein Hinweis\n' > "$T/warnungen"

j() { python3 -c 'import json, sys; print(json.dumps([sys.argv[1], int(sys.argv[2]), sys.argv[3]]))' "$@" >> "$T/journal"; }
lauf() { AUS=$(cd / && sh "$T/i/deploy/server-ereignisse.sh" "$@" 2>&1) && CODE=0 || CODE=$?; }
zeile() { grep -qxE "$1" "$M"; }
cat > "$T/lies.php" <<'PHP'
<?php
require getenv('WA_APP_DIR') . '/api/lib/serverwerkzeug.php';
$log = store_read('protokoll/' . gmdate('Y-m')) ?? [];
$abw = abwehr_tag_lesen('abwehr/' . gmdate('Y-m-d')) ?? ['std' => [], 'liste' => []];
echo match ($argv[1]) {
    'protokoll' => implode("\n", array_map(fn($e) => $e['a'] . ' | ' . $e['u'] . ' | ' . $e['ip'] . ' | ' . $e['s'], $log)),
    'liste' => implode("\n", array_map(fn($e) => $e['a'] . ' | ' . $e['ip'] . ' | ' . $e['x'] . ' | ' . $e['n'], $abw['liste'])),
    'vorfaelle' => implode("\n", array_map(fn($v) => $v['art'] . ' | ' . $v['stufe'] . ' | ' . $v['text'], abwehr_lage()['vorfaelle'] ?? [])),
    'karte' => json_encode(server_karte(abwehr_stunden(time() - 86400)), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
    'quelle' => implode(' | ', array_slice(server_quelle(), 0, 2)),
    'lage' => json_encode(store_read('server-lage'), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
}, "\n";
PHP
lies() { php "$T/lies.php" "$1"; }

# ── ohne Einrichtung ──
lauf status
ok "ohne Einrichtung: status sagt es, nichts angelegt" '[ $CODE = 0 ] && [ "$AUS" = "Server-Ereignisse: nicht eingerichtet" ] && [ ! -e "$T/zustand" ] && [ -z "$(ls "$T/units")" ]'
AUS=$(lies karte; lies quelle)
ok "… Karte und Quelle nennen den einen Befehl" 'echo "$AUS" | grep -q "noch nicht eingerichtet.*sh /opt/wochenangebot/deploy/server-ereignisse.sh einrichten" && echo "$AUS" | grep -q "^info | noch nicht eingerichtet"'
lauf einrichten
ok "einrichten ohne .env: Abbruch, kein Timer" '[ $CODE = 1 ] && echo "$AUS" | grep -q ".env nicht gefunden" && [ -z "$(ls "$T/units")" ]'
printf 'DOMAIN=x\nCOMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' > "$T/i/.env"
touch "$T/app-weg"; lauf einrichten
ok "einrichten, Anwendung nicht erreichbar: Abbruch mit Grund, kein Timer" '[ $CODE = 1 ] && echo "$AUS" | grep -q "is not running" && echo "$AUS" | grep -q "nichts eingerichtet" && [ -z "$(ls "$T/units")" ]'
rm -r "$T/app-weg" "$T/zustand"; lauf vielleicht
ok "unbekannter Befehl abgelehnt" '[ $CODE = 2 ]'

# ── einrichten ──
: > "$T/pruefungen"; lauf einrichten
ok "einrichten: gemeldet, Timer alle 5 Minuten mit Frist" '[ $CODE = 0 ] && echo "$AUS" | grep -q "^Gemeldet" && grep -qx "OnUnitActiveSec=5min" "$T/units/wochenangebot-ereignisse.timer" && grep -q "^TimeoutStartSec=" "$T/units/wochenangebot-ereignisse.service" && grep -q "systemctl enable --now wochenangebot-ereignisse.timer" "$T/aufrufe"'
ok "Aufruf im Dienst app-mitarbeiter als www-data, Meldung nur über die Standardeingabe" 'grep -q "^docker compose exec -T -u www-data app-mitarbeiter php -r " "$T/aufrufe" && ! grep "^docker compose" "$T/aufrufe" | grep -q "platte\|ende"'
ok "Zustand nur für root (Ordner 700, Dateien 600)" '[ "$(stat -c %a "$T/zustand")" = 700 ] && [ "$(stat -c %a "$T/zustand/stand.json")" = 600 ] && [ "$(stat -c %a "$M")" = 600 ]'
ok "erster Lauf: Zustand und Serverprüfung; vier frühere Neustarts eines Containers sind kein Ereignis" 'zeile "platte 50 200" && zeile "neustart 0" && zeile "pruefung 1" && zeile "warnung 3 Sicherheitsupdates warten \(5 Updates insgesamt\)" && zeile "quelle netzsperre aus" && ! zeile "container.*" && ! grep -q Hinweis "$M"'
AUS=$(lies karte; lies quelle; lies protokoll)
ok "Karte, Quelle und Protokoll dazu" 'echo "$AUS" | grep -q "Platte: 50 % frei (200 GB)" && echo "$AUS" | grep -q "^ok | meldet sich alle fünf Minuten" && [ "$(echo "$AUS" | grep -c "^security | abwehr |  | Abwehr: Serverprüfung: 1 neue Warnung – 3 Sicherheitsupdates")" = 1 ]'
AUS=$(eval "$(sed -n 's/^ExecStart=//p' "$T/units/wochenangebot-ereignisse.service")" 2>&1) && CODE=0 || CODE=$?
ok "zweiter Lauf am selben Tag, mit dem Aufruf aus der Unit: Serverprüfung läuft nicht noch einmal" '[ $CODE = 0 ] && [ "$(wc -l < "$T/pruefungen")" = 1 ] && ! zeile "pruefung.*"'

# ── SSH und sudo ──
j sshd 0 'Accepted publickey for root from 192.0.2.7 port 50122 ssh2: ED25519 SHA256:GEHEIMERFINGERABDRUCK'
j sshd-session 0 'Accepted publickey for root from 192.0.2.7 port 50140 ssh2: ED25519 SHA256:x'
j sshd 1000 'Accepted password for root from 203.0.113.66 port 1 ssh2'
j cron 0 'Accepted password for root from 203.0.113.67 port 1 ssh2'
j sshd 0 'Invalid user admin from 198.51.100.1 port 1001'
j sshd 0 'Failed password for invalid user admin from 198.51.100.1 port 1001 ssh2'
j sshd 0 'Failed password for invalid user admin from 198.51.100.1 port 1001 ssh2'
j sshd 0 'Connection closed by invalid user admin 198.51.100.1 port 1001 [preauth]'
j sshd 0 'Connection closed by authenticating user root 198.51.100.2 port 1002 [preauth]'
j sshd 0 'Invalid user x from 203.0.113.99 port 5 ssh2: y from 198.51.100.2 port 1003'
j sshd 0 'Failed password for invalid user a from 203.0.113.99 port 5 ssh2: b from 198.51.100.2 port 1004 ssh2'
j sshd 0 'Invalid user x
Accepted password for root from 203.0.113.99 port 5 ssh2 from 2001:db8::5 port 1005'
j sshd 0 'Accepted publickey for root from ende port 5 ssh2'
j sshd 0 'Server listening on 0.0.0.0 port 22.'
j sudo 1000 '  bob : 3 incorrect password attempts ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/bin/cat /root/GEHEIM'
j sudo 1000 '  bob : TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/bin/ls'
j su 1000 'FAILED SU (to root) bob on pts/0'
python3 -c 'import json; [print(json.dumps(["sudo", 65534, "9" * 4000 + x])) for x in [" incorrect password attempt ;"] * 400]' >> "$T/journal"
VORHER=$(date +%s); lauf jetzt; DAUER=$(($(date +%s) - VORHER)); export DAUER
ok "Anmeldung einmal mit Zahl 2; Konten ohne root-Rechte und andere Programme täuschen keine vor" '[ $CODE = 0 ] && [ "$(grep -c "^ssh " "$M")" = 1 ] && zeile "ssh [0-9]{10} root 192.0.2.7 publickey 2"'
ok "Fehlversuche je Adresse: jedes falsche Passwort, sonst jede Verbindung; erfundene Namen ändern die Adresse nicht" 'zeile "sshfehler 3 198.51.100.2" && zeile "sshfehler 2 198.51.100.1" && zeile "sshfehler 1 2001:db8::5" && ! grep -q "203.0.113" "$M"'
ok "sudo und su: nur gescheiterte, als Zahl" 'zeile "sudofehler 4"'
ok "Zeilen mit Tausenden Ziffern von einem gewöhnlichen Konto halten den Lauf nicht auf und verfälschen die Zahl nicht" '[ $DAUER -lt 8 ]'
ok "nie Befehlszeilen, Fingerabdrücke oder Konten von Angreifern" '! grep -q "GEHEIM\|COMMAND\|bob\|admin" "$M"'
AUS=$(lies protokoll; lies vorfaelle; lies liste)
ok "neues Netz: ein Vorfall und ein Protokolleintrag mit Benutzer, Verfahren, Adresse" '[ "$(lies protokoll | grep -c "SSH-Anmeldung am Server aus einem neuen Netz – „root“ mit Schlüssel von 192.0.2.7 am ")" = 1 ] && lies vorfaelle | grep -q "^ssh:192.0.2.0/24 | 1 |"'
ok "Fehlversuche: eine Zeile mit der Zahl, ohne Adresse, kein Eintrag im Protokoll" 'lies liste | grep -qx "ssh_fehler |  |  | 6" && ! lies protokoll | grep -q "198.51.100\|Fehlversuch"'
VORHER=$(lies protokoll | wc -l); export VORHER
j sshd 0 'Accepted publickey for root from 192.0.2.201 port 50150 ssh2: ED25519 SHA256:x'
lauf jetzt
ok "dasselbe Netz noch einmal: gezählt, nicht mehr gemeldet; Früheres kommt nicht doppelt" 'zeile "ssh [0-9]{10} root 192.0.2.201 publickey 1" && ! grep -q "^sshfehler\|^sudofehler" "$M" && [ "$(lies protokoll | wc -l)" = "$VORHER" ]'
for i in $(seq 1 25); do echo "[\"sshd\", 0, \"Failed password for root from 198.51.100.$i port 7$i ssh2\"]"; done >> "$T/journal"
i=0; while [ $i -lt 40 ]; do i=$((i + 1)); echo "[\"sshd\", 0, \"Failed password for root from 203.0.113.9 port 80 ssh2\"]"; done >> "$T/journal"
j sshd 0 'Accepted password for root from 203.0.113.9 port 80 ssh2'
lauf jetzt
ok "viele Adressen: höchstens zehn einzeln, der Rest als eine Zahl; wer danach hineinkam, steht vorn" '[ "$(grep -c "^sshfehler" "$M")" = 11 ] && [ "$(grep "^sshfehler" "$M" | head -1)" = "sshfehler 40 203.0.113.9" ] && zeile "sshfehler 16 -"'
AUS=$(lies vorfaelle)
ok "Anmeldung nach Fehlversuchen: schwerer Vorfall mit der Zahl" 'echo "$AUS" | grep -q "^ssh-raten:203.0.113.9 | 2 | .*mit Passwort.*dazu 40 Fehlversuche von dort"'

# ── Container, Netzsperre, Platte ──
printf '%s /wa-app-1 5\n%s /wa-app-mitarbeiter-1 0\n' "$A" "$B" > "$T/container"; printf 'die %s 137\ndie %s 0\n' "$A" "$B" > "$T/ereignisse"
echo 100 > "$T/nft"; lauf jetzt
ok "ein Neustart durch Docker: gemeldet mit Ausgangscode; gewolltes Anhalten (Ereignis ohne Neustart) nicht" '[ "$(grep -c "^container" "$M")" = 1 ] && zeile "container wa-app-1 1 137 0"'
ok "Netzsperre: der erste Zählerstand ist nur der Ausgangswert" 'zeile "quelle netzsperre an" && ! zeile "verworfen.*"'
ok "Abfrage der Ereignisse nur seit dem letzten Lauf" 'grep "^docker events" "$T/aufrufe" | tail -1 | grep -qE -- "--since [0-9]{10}\.[0-9]{3} --until [0-9]{10}\.[0-9]{3} "'
printf 'oom %s <no value>\n' "$B" > "$T/ereignisse"; echo 130 > "$T/nft"; lauf jetzt
ok "Speichermangel ohne Neustart: gemeldet; Netzsperre zählt den Zuwachs" 'zeile "container wa-app-mitarbeiter-1 0 - 1" && zeile "verworfen 30"'
: > "$T/ereignisse"; echo 5 > "$T/nft"; printf '%s /wa-app-1 0\n' cccccccccccccccc > "$T/container"; lauf jetzt
ok "Release (neue Container, Regeln neu gesetzt): kein Absturz, der Zähler beginnt neu" '! zeile "container.*" && zeile "verworfen 6"'
: > "$T/nft-modus"; echo 9 > "$T/nft"; lauf jetzt
AUS=$(lies karte)
ok "Netzsperre im Modus beobachten: gezählt, nicht verworfen" 'zeile "quelle netzsperre beobachten" && echo "$AUS" | grep -q "gezählt, nicht verworfen"'
AUS=$(lies vorfaelle; lies protokoll)
ok "Abstürze: Vorfall je Container, Speichermangel wiegt schwerer" 'echo "$AUS" | grep -q "^container:wa-app-1 | 1 | 1 Neustart, Ausgangscode 137\." && echo "$AUS" | grep -q "^container:wa-app-mitarbeiter-1 | 2 | Speicher reichte nicht\."'
echo "390070272 29360128" > "$T/platte"; touch "$T/wurzel/var/run/reboot-required"; lauf jetzt; lauf jetzt
AUS=$(lies karte; lies protokoll)
ok "Platte unter 10 %, Neustart nötig: Karte rot, im Protokoll einmal trotz zweier Läufe" 'zeile "platte 7 28" && zeile "neustart 1" && echo "$AUS" | grep -q "\"stufe\":\"bad\"" && echo "$AUS" | grep -q "Neustart nötig" && [ "$(echo "$AUS" | grep -c "^security .*Platte des Servers fast voll – Noch 7 % frei (28 GB)")" = 1 ]'

# ── Störungen ──
j sshd 0 'Accepted publickey for root from 198.51.100.200 port 5 ssh2: x'
touch "$T/app-weg"; lauf jetzt
ok "Anwendung nicht erreichbar: Ende 1, der Stand bleibt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "nächste Lauf holt es nach"'
lauf status
ok "status nennt den gescheiterten Lauf und wörtlich die letzte angenommene Meldung" '[ $CODE = 0 ] && echo "$AUS" | grep -q "Timer active" && echo "$AUS" | grep -q "nicht angenommen" && echo "$AUS" | grep -q "^  platte 7 28$"'
rm "$T/app-weg"; touch "$T/app-boese"; lauf jetzt
ok "endlose Antwort mit Steuerzeichen aus einem übernommenen Container: abgeschnitten, bereinigt, nicht angenommen" '[ $CODE = 1 ] && [ ${#AUS} -lt 2200 ] && ! printf "%s" "$AUS" | grep -q "$(printf "\\033")"'
rm "$T/app-boese"; lauf jetzt
ok "… der nächste Lauf holt es nach" '[ $CODE = 0 ] && [ "$(lies liste | grep -c "^ssh | 198.51.100.200 | root mit Schlüssel | 1$")" = 1 ] && [ ! -e "$T/zustand/meldung.neu" ]'
j sshd 0 'Failed password for root from 198.51.100.201 port 5 ssh2'
VORHER=$(lies liste | sed -n 's/^ssh_fehler .* //p'); touch "$T/app-stumm"; lauf jetzt; lauf jetzt; rm "$T/app-stumm"; lauf jetzt
AUS=$(lies liste)
ok "gespeichert, aber die Antwort kam nicht an: nichts zählt doppelt" '[ $CODE = 0 ] && [ "$(echo "$AUS" | sed -n "s/^ssh_fehler .* //p")" = $((VORHER + 1)) ]'
j sshd 0 'Accepted publickey for root from fe80::1%eth0 port 5 ssh2: x'
lauf jetzt
ok "Adresse mit Zone: Anmeldung gemeldet, ohne Zone" 'zeile "ssh [0-9]{10} root fe80::1 publickey 1"'
mv "$T/nft" "$T/nft.weg"; lauf jetzt; lauf jetzt
AUS=$(lies karte; lies quelle; lies protokoll)
ok "Netzsperre war an und ist weg: Karte und Quelle gelb, einmal im Protokoll" 'echo "$AUS" | grep -q "Netzsperre ist seit" && echo "$AUS" | grep -q "^warn | Netzsperre ist seit" && [ "$(echo "$AUS" | grep -c "Netzsperre des Servers ist aus")" = 1 ]'
mv "$T/nft.weg" "$T/nft"; lauf jetzt
AUS=$(lies quelle)
ok "… wieder da: Quelle grün" '[ "$AUS" = "ok | meldet sich alle fünf Minuten" ]'
cp "$T/zustand/stand.json" "$T/stand.gut"; : > "$T/pruefungen"
sed -i 's/"geprueft": "[^"]*", "versuch": [0-9]*/"geprueft": null, "versuch": 0/' "$T/zustand/stand.json"
cp "$T/i/deploy/server-pruefen.sh" "$T/pruefen.gut"; printf 'echo lauf >> "%s/pruefungen"; exit 3\n' "$T" > "$T/i/deploy/server-pruefen.sh"; lauf jetzt; lauf jetzt
ok "Serverprüfung bricht ab: nicht als geprüft gemerkt, nächster Versuch erst nach einer Stunde" '[ $CODE = 0 ] && ! zeile "pruefung.*" && grep -q "\"geprueft\": null" "$T/zustand/stand.json" && [ "$(wc -l < "$T/pruefungen")" = 1 ]'
cp "$T/pruefen.gut" "$T/i/deploy/server-pruefen.sh"; cp "$T/stand.gut" "$T/zustand/stand.json"
touch "$T/journal-kaputt" "$T/docker-weg"; mv "$T/bin/df" "$T/df.weg"; printf '#!/bin/sh\nexit 1\n' > "$T/bin/df"; chmod +x "$T/bin/df"; lauf jetzt
AUS=$(lies quelle)
ok "Journal, Docker und df fehlen: der Lauf geht weiter, die Quelle ist gelb und nennt sie" '[ $CODE = 0 ] && zeile "quelle journal fehlt" && zeile "quelle docker fehlt" && ! zeile "platte.*" && echo "$AUS" | grep -q "^warn | Journal nicht lesbar.*(und 2 weitere Hinweise)$" && lies karte | grep "Docker nicht lesbar" | grep "Freier Platz auf der Platte unbekannt" | grep -vq "SSH-Anmeldungen, "'
rm "$T/journal-kaputt" "$T/docker-weg"; mv "$T/df.weg" "$T/bin/df"; lauf jetzt
ok "… danach wieder in Ordnung; der abgelehnte Zeiger ist weg, gelesen wird die letzte Stunde" '[ $CODE = 0 ] && zeile "quelle journal ok" && zeile "quelle docker ok" && [ "$(grep -c "^ssh " "$M")" = 5 ]'
python3 - "$T/i/deploy/server_ereignisse.py" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p, encoding='utf-8').read(); s, n = re.subn(r'^FRIST = 20 ', 'FRIST = 1 ', s, flags=re.M); s, k = re.subn(r'^JOURNAL_MAX = 50000 ', 'JOURNAL_MAX = 30 ', s, flags=re.M); assert n == k == 1; open(p, 'w', encoding='utf-8').write(s)
PY
VORHER=$(sed 's/.*"zeiger": "\([^"]*\)".*/\1/' "$T/zustand/stand.json"); touch "$T/journal-haengt"; lauf jetzt
ok "Journal hängt: nach der Frist weiter, der Zeiger bleibt" '[ $CODE = 0 ] && zeile "quelle journal fehlt" && grep -q "\"zeiger\": \"$VORHER\"" "$T/zustand/stand.json"'
rm "$T/journal-haengt"; for i in $(seq 1 40); do j sudo 1000 BINAER; done
j sshd 0 'Accepted publickey for root from 198.51.100.202 port 5 ssh2: x'
lauf jetzt; AUS=$(lies karte; lies quelle)
ok "mehr Einträge, als ein Lauf liest: Karte und Quelle nennen den Rückstand" 'zeile "rueckstand [0-9]{10}" && echo "$AUS" | grep -q "^warn | Journal im Rückstand" && ! zeile "ssh .*"'
lauf jetzt
ok "… der nächste Lauf liest dort weiter" 'zeile "ssh [0-9]{10} root 198.51.100.202 publickey 1" && ! zeile "rueckstand.*" && [ "$(lies quelle)" = "ok | meldet sich alle fünf Minuten" ]'
echo '{"halb' > "$T/zustand/stand.json"; lauf jetzt
ok "beschädigter Stand: beginnt neu" '[ $CODE = 0 ] && python3 -m json.tool "$T/zustand/stand.json" >/dev/null'
( flock 9; touch "$T/gesperrt"; while [ -e "$T/gesperrt" ]; do sleep 0.1; done ) 9>"$T/zustand/sperre" & while [ ! -e "$T/gesperrt" ]; do sleep 0.1; done
lauf jetzt; rm "$T/gesperrt"; wait
ok "zwei Läufe gleichzeitig: der zweite tut nichts" '[ $CODE = 0 ] && echo "$AUS" | grep -q "noch nicht fertig"'

mv "$T/i/deploy/server-ereignisse.sh" "$T/weg.sh"
AUS=$(eval "$(sed -n 's/^ExecStart=//p' "$T/units/wochenangebot-ereignisse.service")" 2>&1) && CODE=0 || CODE=$?
ok "nach einem Rückfall auf einen Stand ohne das Skript: der Timer tut still nichts" '[ $CODE = 0 ] && [ -z "$AUS" ]'
mv "$T/weg.sh" "$T/i/deploy/server-ereignisse.sh"

# ── ausschalten ──
VORHER=$(lies protokoll | wc -l); touch "$T/app-weg"; lauf aus
ok "aus, Anwendung nicht erreichbar: Timer trotzdem weg, Hinweis zum Wiederholen" '[ $CODE = 1 ] && [ -z "$(ls "$T/units")" ] && [ ! -e "$T/zustand" ] && echo "$AUS" | grep -q "noch einmal aufrufen"'
rm "$T/app-weg"; lauf aus; lauf aus
AUS=$(lies protokoll; lies lage; lies quelle)
ok "aus: gespeicherte Angaben gelöscht, genau ein Eintrag im Protokoll, Karte wieder ohne Einrichtung" '[ $CODE = 0 ] && grep -q "systemctl disable --now wochenangebot-ereignisse.timer" "$T/aufrufe" && [ "$(lies protokoll | wc -l)" = $((VORHER + 1)) ] && echo "$AUS" | grep -q "^security | system |  | Server-Ereignisse ausgeschaltet" && echo "$AUS" | grep -qx null && echo "$AUS" | grep -q "^info | noch nicht"'
echo "Server-Ereignisse: $PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
