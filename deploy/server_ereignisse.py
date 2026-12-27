#!/usr/bin/env python3
"""Server-Ereignisse sammeln, Teil auf dem Server – aufgerufen von deploy/server-ereignisse.sh (als root, im Installationsordner).

    python3 deploy/server_ereignisse.py STAND NEUER_STAND > Meldung

Liest, was seit STAND (JSON: Zeiger des Journals, Neustartzähler, Zähler der Netzsperre, Tag und letzter Versuch der Serverprüfung)
geschehen ist, und gibt es Zeile für Zeile aus. Ändert nichts am Server; NEUER_STAND gilt erst, wenn die Anwendung die Meldung
angenommen hat. Fehlt ein Werkzeug oder antwortet es nicht rechtzeitig, meldet die Zeile „quelle“ das, der Rest läuft weiter.

    lauf <Zeit in ms>                                        Kennung: Kommt dieselbe Meldung noch einmal, zählt sie nicht doppelt
    quelle journal|docker ok|fehlt · quelle netzsperre an|beobachten|aus
    rueckstand <Zeit>                                        mehr Einträge, als ein Lauf liest; gelesen bis dahin
    ssh <Zeit> <Benutzer> <Adresse> <Verfahren> <Zahl>       erfolgreiche Anmeldungen, je Benutzer, Adresse und Verfahren
    sshfehler <Zahl> <Adresse|->                             gescheiterte: die häufigsten Adressen, der Rest unter „-“
    sudofehler <Zahl> · verworfen <Zahl>                     sudo/su; fremde Verbindungen laut Netzsperre
    container <Name> <Neustarts> <Ausgangscode|-> <0|1>      von selbst neu gestartet; 1 = Speichermangel
    platte <Prozent frei> <GiB frei> · neustart <0|1>
    pruefung <Zahl der Warnungen> · warnung <Text>           deploy/server-pruefen.sh, einmal am Tag; scheitert es, stündlich noch einmal
    ende                                                     nur damit gilt die Meldung als vollständig

Was jemand von außen auslösen kann, steht hier nur als Zahl. Nie ausgegeben werden Befehlszeilen, Schlüssel und
Umgebungsvariablen. Die Gegenseite prüft jede Zeile noch einmal (app/api/lib/server-lage.php)."""
import ipaddress
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import Counter

FRIST = 20                # Sekunden je Werkzeug
JOURNAL_MAX = 50000       # Einträge je Lauf; der Rest kommt beim nächsten dran
SSH_MAX, ADRESSEN_MAX, CONTAINER_MAX, WARNUNGEN_MAX = 50, 10, 30, 20
DOCKER = os.environ.get('DOCKER', 'docker')
WURZEL = os.environ.get('WA_WURZEL', '')   # nur für den Test
# Nur Meldungen von sshd selbst (_UID=0): Ein anderes Konto des Servers könnte sonst eine Anmeldung vortäuschen
JOURNAL_FILTER = ['_UID=0', 'SYSLOG_IDENTIFIER=sshd', 'SYSLOG_IDENTIFIER=sshd-session', '+', 'SYSLOG_IDENTIFIER=sudo', 'SYSLOG_IDENTIFIER=su']
SSH_OK = re.compile(r'Accepted ([a-z0-9/-]{1,40}) for (.+?) from (\S+) port \d+ ssh2(?:: .*)?')
# Den Namen bestimmt hier der Angreifer. Adresse und Port stehen am Ende, das gierige .* nimmt deshalb den letzten Treffer
SSH_FEHLER = re.compile(r'(?:(Failed) \S+ for|Invalid user|(?:Connection (?:closed|reset)|Disconnected) (?:by|from) (?:authenticating|invalid) user)'
                        r' (?:.* )?(\S+) port (\d+)(?: ssh2(?:: .*)?| \[preauth\])?', re.S)
# Zeilen mit dieser Kennung kann jedes Konto des Servers schreiben: Zahl begrenzt, sonst kostet eine lange Ziffernfolge den ganzen Lauf
SUDO_FEHLER = re.compile(r'(?<!\d)(\d{1,4}) incorrect password attempts? ;|user NOT in sudoers ;|command not allowed ;|FAILED SU \(')


def befehl(args, frist=FRIST, erlaubt=(0,)):
    """Ausgabe eines Werkzeugs oder None, wenn es fehlt, scheitert oder zu lange braucht"""
    try:
        r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=frist)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode('utf-8', 'replace') if r.returncode in erlaubt else None


def adresse(text):
    try:
        a = ipaddress.ip_address(text.split('%')[0])   # fe80::1%eth0: ohne Zone
    except ValueError:
        return None
    return str(getattr(a, 'ipv4_mapped', None) or a)


def name(text, laenge):
    return re.sub(r'[^A-Za-z0-9_.-]', '?', text)[:laenge]


def journal(zeiger):
    """([(Kennung, Text, Zeit)], neuer Zeiger, lesbar?, noch mehr da?). Ein Zeiger, den journalctl ablehnt, fällt weg: Der nächste
    Lauf beginnt dann wie der erste bei der letzten Stunde."""
    ab = '--after-cursor=' + zeiger if zeiger else '--since=-1h'
    try:
        p = subprocess.Popen(['journalctl', '--quiet', '--no-pager', '--output=json', '--output-fields=MESSAGE,SYSLOG_IDENTIFIER', ab] + JOURNAL_FILTER,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return [], zeiger, False, False
    uhr = threading.Timer(FRIST, p.kill)
    uhr.start()
    eintraege, neu = [], zeiger
    voll = False
    with p.stdout:
        for zeile in p.stdout:
            try:
                e = json.loads(zeile)
                neu = e['__CURSOR']
                zeit = int(e['__REALTIME_TIMESTAMP']) // 1000000
            except (ValueError, KeyError, TypeError):
                continue   # vom Ende der Frist abgeschnitten
            text = e.get('MESSAGE')   # binäre Meldungen liefert journalctl als Zahlenliste: mitzählen, damit der Zeiger auch an ihnen vorbeikommt
            eintraege.append((e.get('SYSLOG_IDENTIFIER'), text if isinstance(text, str) else '', zeit))
            voll = len(eintraege) >= JOURNAL_MAX
            if voll:
                break
    uhr.cancel()
    if voll:
        p.kill()
    if p.wait() == 0 or eintraege:
        return eintraege, neu, True, voll or p.returncode < 0   # nach Ablauf der Frist fehlt ebenfalls der Rest
    return [], zeiger if p.returncode < 0 else None, False, False


def anmeldungen(eintraege):
    ok, verbindungen, sudo = {}, Counter(), 0
    for kennung, text, zeit in eintraege:
        if kennung in ('sudo', 'su'):
            m = SUDO_FEHLER.search(text)
            sudo += int(m.group(1) or 1) if m else 0
            continue
        m = SSH_OK.fullmatch(text)
        if m and adresse(m.group(3)):
            k = (name(m.group(2), 32), adresse(m.group(3)), m.group(1))
            ok[k] = (zeit, ok.get(k, (0, 0))[1] + 1)
            continue
        m = SSH_FEHLER.fullmatch(text)
        if m and adresse(m.group(2)):
            verbindungen[adresse(m.group(2)), m.group(3)] += 1 if m.group(1) else 0
    fehler = Counter()
    for (a, _), falsch in verbindungen.items():
        fehler[a] += max(1, falsch)   # jedes falsche Passwort; ohne Passwortanmeldung jede Verbindung
    for (wer, a, wie), (zeit, n) in sorted(ok.items(), key=lambda x: -x[1][0])[:SSH_MAX]:
        print('ssh', zeit, wer, a, wie, n)
    drin = {a for _, a, _ in ok}
    rang = sorted(fehler.items(), key=lambda x: (x[0] not in drin, -x[1], x[0]))   # wer danach hineinkam, steht immer dabei
    for a, n in rang[:ADRESSEN_MAX]:
        print('sshfehler', n, a)
    if rang[ADRESSEN_MAX:]:
        print('sshfehler', sum(n for _, n in rang[ADRESSEN_MAX:]), '-')
    if sudo:
        print('sudofehler', min(sudo, 999999))


def container(alt):
    """Neuer Stand {seit, neustarts: {Kennung: Zahl}} oder None, wenn Docker nicht antwortet. Docker zählt nur, was es selbst neu
    gestartet hat; nach einem Release, „docker compose restart“ oder Serverneustart beginnt die Zahl bei 0. Ausgangscode und
    Speichermangel stehen nur in den Ereignissen, und davon merkt sich Docker die letzten 256 – sie können fehlen."""
    ids = befehl([DOCKER, 'ps', '-q', '--no-trunc'])
    if ids is None:
        return None
    ids = ids.split()
    liste = befehl([DOCKER, 'inspect', '-f', '{{.Id}} {{.Name}} {{.RestartCount}}'] + ids, erlaubt=(0, 1)) if ids else ''
    if liste is None:
        return None
    jetzt = '%.3f' % time.time()
    ereignisse = befehl([DOCKER, 'events', '--since', alt['seit'], '--until', jetzt, '--filter', 'type=container', '--filter', 'event=die',
                         '--filter', 'event=oom', '--format', '{{.Action}} {{.Actor.ID}} {{.Actor.Attributes.exitCode}}']) if alt else ''
    code, speicher = {}, set()
    for was, kennung, wert in re.findall(r'^(die|oom) ([0-9a-f]+) (.*)$', ereignisse or '', re.M):
        if was == 'oom':
            speicher.add(kennung)
        elif re.fullmatch(r'\d{1,3}', wert):
            code[kennung] = wert
    neu, zeilen = {}, []
    for kennung, bezeichnung, zahl in re.findall(r'^([0-9a-f]+) /?(\S+) (\d+)$', liste, re.M):
        neu[kennung] = int(zahl)
        vorher = alt['neustarts'].get(kennung, 0) if alt else 0
        mehr = neu[kennung] - vorher if neu[kennung] >= vorher else neu[kennung]
        if alt and (mehr or kennung in speicher):
            zeilen.append((mehr, 'container %s %d %s %d' % (name(bezeichnung, 60), mehr, code.get(kennung, '-') if mehr else '-', kennung in speicher)))
    for _, zeile in sorted(zeilen, reverse=True)[:CONTAINER_MAX]:
        print(zeile)
    return {'seit': jetzt, 'neustarts': neu}


def netzsperre(alt):
    """Neuer Zählerstand; None ohne Netzsperre. Neu gesetzte Regeln beginnen bei 0."""
    regeln = befehl(['nft', 'list', 'table', 'inet', 'stafl_netzsperre'])
    if regeln is None:
        print('quelle netzsperre aus')
        return None
    print('quelle netzsperre', 'an' if re.search(r'^\s*drop$', regeln, re.M) else 'beobachten')
    neu = sum(int(n) for n in re.findall(r'counter packets (\d+)', regeln))
    mehr = 0 if alt is None else neu - alt if neu >= alt else neu
    if mehr:
        print('verworfen', mehr)
    return neu


def zustand():
    m = re.search(r'\s(\d+)\s+(\d+)\s+(\d+)\s+\d+%\s', befehl(['df', '-Pk', 'daten']) or '')
    if m and int(m.group(2)) + int(m.group(3)):
        belegt, frei = int(m.group(2)), int(m.group(3))
        print('platte', frei * 100 // (belegt + frei), frei // 1048576)
    print('neustart', int(os.path.exists(WURZEL + '/var/run/reboot-required')))


def serverpruefung():
    """Lief die Prüfung bis zum Ende?"""
    aus = befehl(['sh', 'deploy/server-pruefen.sh'], frist=60, erlaubt=(0, 1))
    if aus is None or '== Zusammenfassung' not in aus:
        return False
    warnungen = [re.sub(r'\s+', ' ', z[7:]).strip()[:200] for z in aus.splitlines() if z.startswith('WARNUNG ')]
    print('pruefung', len(warnungen))
    for w in warnungen[:WARNUNGEN_MAX]:
        print('warnung', w)
    return True


def main(alt_pfad, neu_pfad):
    try:
        with open(alt_pfad, encoding='utf-8') as f:
            alt = json.load(f)
    except (OSError, ValueError):
        alt = {}
    print('lauf %d' % (time.time() * 1000))
    eintraege, zeiger, lesbar, mehr = journal(alt.get('zeiger'))
    print('quelle journal', 'ok' if lesbar else 'fehlt')
    if mehr:
        print('rueckstand', eintraege[-1][2])
    anmeldungen(eintraege)
    docker = container(alt.get('docker'))
    print('quelle docker', 'ok' if docker else 'fehlt')
    netz = netzsperre(alt.get('netz'))
    zustand()
    heute, geprueft, versuch = time.strftime('%Y-%m-%d'), alt.get('geprueft'), alt.get('versuch', 0)
    if (geprueft is None or (geprueft != heute and time.localtime().tm_hour >= 8)) and versuch < time.time() - 3600:   # nach den nächtlichen Updates
        versuch = int(time.time())
        geprueft = heute if serverpruefung() else geprueft
    print('ende')
    neu = {'zeiger': zeiger, 'docker': docker or alt.get('docker'), 'netz': netz, 'geprueft': geprueft, 'versuch': versuch}
    with open(neu_pfad, 'w', encoding='utf-8') as f:
        json.dump(neu, f)


if __name__ == '__main__':
    main(*sys.argv[1:3])
