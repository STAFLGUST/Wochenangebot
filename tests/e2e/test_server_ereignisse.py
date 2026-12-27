"""Server im Sicherheitszentrum (lib/server-lage.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §12): Die Meldung
kommt wie auf dem Server über die Standardeingabe der Kommandozeile. Geprüft: ohne Einrichtung, Karte, Quelle, Ereignisse, Vorfälle
und Protokoll; Fluten nur als Zahl; erfundene, übergroße und unvollständige Meldungen; gefälschte Angaben der Kundenseite;
stummer Server, belegte Datenbank, Ausschalten; Oberfläche (1280/390 px, hell/dunkel). Was der Server sammelt, prüft
tests/deploy/test_server_ereignisse.sh. Nur Adressen aus Dokumentationsnetzen."""
import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client
from umgebung import BASE, SH, storage_lock, storage_raw, storage_sqlite, storage_write

PW = 'Sicheres-Passwort-1'
APP = os.path.dirname(os.environ['UDATA'])
AUFRUF = 'require getenv("WA_APP_DIR") . "/api/lib/serverwerkzeug.php"; exit(server_werkzeug($argv[1]));'   # wie deploy/server-ereignisse.sh
QUELLEN = ['quelle journal ok', 'quelle docker ok', 'quelle netzsperre an']
res = []


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def werkzeug(modus, eingabe=b''):
    r = subprocess.run(['php', '-r', AUFRUF, '--', modus], input=eingabe, env={**os.environ, 'WA_APP_DIR': APP}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode()


def melden(*zeilen):
    return werkzeug('melden', '\n'.join([*QUELLEN, *zeilen, 'ende', '']).encode())


def doc(name):
    raw = storage_raw(name) or 'null'
    return json.loads(raw.split('\n', 1)[1] if raw.startswith('<?php') else raw)


def abwehr():
    return A.call('sicherheit_abwehr')[1]['abwehr']


def karte():
    k = abwehr()['server']
    return k['stufe'], k['wert'], ' | '.join(z['text'] for z in k['zeilen'])


def quelle(name='Server'):
    return next(q for q in abwehr()['quellen'] if q['name'] == name)


def protokoll():
    return [e for e in doc('protokoll/' + time.strftime('%Y-%m', time.gmtime())) or [] if e['u'] in ('abwehr', 'system')]


def liste(art):
    return [e for e in (doc('abwehr/' + time.strftime('%Y-%m-%d', time.gmtime())) or {'liste': []})['liste'] if e['a'] == art]


def ereignisse():
    return A.call('sicherheit_ereignisse&tage=7&art=abwehr')[1]['ereignisse']


A = Client('198.51.100.2')
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200
t = int(time.time())

# ---------- Ohne Einrichtung ----------
k = abwehr()
check('ohne Einrichtung: Karte und Quelle nennen den Befehl, die sechs Gruppen bleiben', len(k['gruppen']) == 6 and k['server']['wert'] == 'noch nicht eingerichtet'
      and k['server']['befehl'] == 'sh /opt/wochenangebot/deploy/server-ereignisse.sh einrichten' and quelle()['stufe'] == 'info' and k['server']['befehl'] in quelle()['text'], k['server'])

# ---------- Gewöhnliche Meldung ----------
rc = melden('platte 62 248', 'neustart 0', 'pruefung 0')
check('ruhiger Server: angenommen, Karte und Quelle grün, kein Vorfall, kein Protokolleintrag', rc == (0, 'Gemeldet.') and karte()[:2] == ('ok', 'in Ordnung') and 'Platte: 62 % frei (248 GB)' in karte()[2]
      and 'keine Warnung' in karte()[2] and quelle()['stufe'] == 'ok' and not abwehr()['vorfaelle'] and not protokoll(), (rc, karte(), protokoll()))
melden(f'ssh {t - 7200} root 192.0.2.7 publickey 1', 'platte 62 248', 'neustart 0')
P = protokoll()
check('SSH aus einem neuen Netz: ein Vorfall und ein Protokolleintrag mit Zeit und Adresse der Anmeldung', len(P) == 1 and 'root“ mit Schlüssel von 192.0.2.7' in P[0]['s'] and time.strftime('%H:%M', time.localtime(t - 7200)) in P[0]['s']
      and P[0]['ip'] == '' and abwehr()['vorfaelle'][0]['adr'] == ['192.0.2.7'], P)
e = next((x for x in ereignisse() if x['a'] == 'abwehr_ssh'), {})
check('… und ein Ereignis mit der Quelle „Server“', e.get('s') == 'SSH-Anmeldung am Server: root mit Schlüssel' and e['ip'] == '192.0.2.7' and any(d['to'] == 'Server' for d in e['d'])
      and e['t'] == time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t - 7200)), e)
melden(f'ssh {t} root 192.0.2.99 publickey 1')
check('bekanntes Netz: gezählt, nicht noch einmal gemeldet', len(protokoll()) == 1 and '2 SSH-Anmeldungen' in karte()[2], karte())

# ---------- Fluten ----------
vorher = (doc('sperrliste'), len(protokoll()), len(abwehr()['vorfaelle']), quelle('Mitarbeiterseite')['text'])
for _ in range(4):
    melden('sshfehler 50000 203.0.113.9', 'sshfehler 70000 -', 'sudofehler 2', 'verworfen 90000')
z = {a: (len(liste(a)), sum(x['n'] for x in liste(a))) for a in ('ssh_fehler', 'sudo_fehler', 'netzsperre')}
check('Hunderttausende Fehlversuche und verworfene Verbindungen: je Art eine Zeile mit der Zahl, ohne Adresse', z == {'ssh_fehler': (1, 480000), 'sudo_fehler': (1, 8), 'netzsperre': (1, 360000)} and all(x['ip'] == '' for x in liste('ssh_fehler')), z)
check('… kein Protokolleintrag, kein Vorfall, keine Sperre, Abwehrstufe normal; die Mitarbeiterseite zählt sie nicht als ihre Ereignisse', abwehr()['stufe'] == 0
      and (doc('sperrliste'), len(protokoll()), len(abwehr()['vorfaelle']), quelle('Mitarbeiterseite')['text']) == vorher, vorher)
check('… die Karte nennt Zahl und häufigste Adresse', '480.000 Fehlversuche (zuletzt vor allem von 203.0.113.9)' in karte()[2] and '8 mit sudo' in karte()[2], karte())

# ---------- Container, Platte, Serverprüfung ----------
melden('container wa-app-1 1 137 0', 'container wa-postausgang-1 0 - 1', 'platte 7 28', 'neustart 1', 'pruefung 2', 'warnung 3 Sicherheitsupdates warten (5 Updates insgesamt)', 'warnung <b>Gruppe docker</b> hat Mitglieder')
P = [x['s'] for x in protokoll()][1:]
check('Absturz, Speichermangel, volle Platte, neue Warnungen: je ein Protokolleintrag', len(P) == 4 and any('„wa-app-1“ abgestürzt – 1 Neustart, Ausgangscode 137' in s for s in P) and any('Speicher reichte nicht' in s for s in P)
      and any('Noch 7 % frei (28 GB)' in s for s in P) and any('2 neue Warnungen – 3 Sicherheitsupdates' in s for s in P), P)
s = {v['art'].split(':')[0] + ':' + v['art'].split(':')[-1][:14]: v['stufe'] for v in abwehr()['vorfaelle']}
check('Schwere: einzelner Absturz gelb, Speichermangel und Platte rot', s.get('container:wa-app-1') == 1 and s.get('container:wa-postausgang') == 2 and s.get('platte:platte') == 2, s)
check('Karte rot mit vier Hinweisen', karte()[:2] == ('bad', '4 Hinweise') and 'Neustart nötig' in karte()[2], karte())
melden('platte 6 24', 'neustart 1', 'pruefung 2', 'warnung 4 Sicherheitsupdates warten (9 Updates insgesamt)', 'warnung <b>Gruppe docker</b> hat Mitglieder')
check('dauert es an, steht es nicht noch einmal im Protokoll', len(protokoll()) == 5, [x['s'] for x in protokoll()][5:])
v = next(v for v in abwehr()['vorfaelle'] if v['art'] == 'container:wa-app-1')
A.call('sicherheit_abwehr_vorfall', {'id': v['id'], 'status': 'fehlalarm'})
n = len(protokoll())
melden('container wa-app-1 1 0 0')
ruhig = len(protokoll()) == n and next(v for v in abwehr()['vorfaelle'] if v['art'] == 'container:wa-app-1')['n'] == 1
melden('container wa-app-1 3 1 0')
check('nach „Fehlalarm“ meldet sich ein Container erst bei doppelter Zahl, eine Absturzserie wieder als schwer', ruhig and len(protokoll()) == n + 1 and next(v for v in abwehr()['vorfaelle'] if v['art'] == 'container:wa-app-1')['stufe'] == 2, protokoll()[n:])
n = len(protokoll())
melden(*[f'ssh {t} root 198.18.{i}.1 publickey 1' for i in range(12)])
check('zwölf neue Netze in einer Meldung: fünf einzeln, der Rest in einem Eintrag', len(protokoll()) == n + 6 and '7 weitere' in protokoll()[-1]['s'], [x['s'][:80] for x in protokoll()[n:]])
storage_write('server-lage', {**doc('server-lage'), 'gesehen': {}})
storage_write('abwehr-lage', {**doc('abwehr-lage'), 'vorfaelle': []})
n = len(protokoll())
melden(*[f'container wa-dienst-{i} 5 1 0' for i in range(6)], 'platte 1 4', f'ssh {t} root 198.18.220.1 publickey 1')
check('sechs Absturzserien, volle Platte und eine fremde Anmeldung: Platte und Anmeldung stehen zuerst im Protokoll', 'Platte des Servers fast voll' in protokoll()[n]['s'] and '198.18.220.1' in protokoll()[n + 1]['s'],
      [x['s'][:80] for x in protokoll()[n:]])

# ---------- Erraten, Uhr ----------
melden('sshfehler 1 203.0.113.140', f'ssh {t} root 203.0.113.140 publickey 1')   # ein Vertipper des Chefs: der Vorfall dieses Netzes ist damit schon rot
n = len(protokoll())
melden('sshfehler 400 203.0.113.141')
melden(f'ssh {t} root 203.0.113.141 password 1')
P = [x['s'] for x in protokoll()[n:]]
check('Fehlversuche im vorigen Lauf, dann eine Anmeldung aus einem bekannten Netz: schwerer Vorfall mit der Zahl', len(P) == 1 and 'nach vielen Fehlversuchen' in P[0] and 'dazu 400 Fehlversuche von dort' in P[0]
      and next(v for v in abwehr()['vorfaelle'] if v['art'] == 'ssh-raten:203.0.113.141')['stufe'] == 2, P)
n = len(protokoll())
melden(f'ssh {t} root 203.0.113.141 password 1')
check('… die nächste Anmeldung von dort meldet es nicht noch einmal', len(protokoll()) == n)
melden(f'ssh {t + 4000} root 198.18.200.1 publickey 1')
e = [x for x in liste('ssh') if x['ip'] == '198.18.200.1']
check('Uhr des Servers ging vor: die Anmeldung zählt mit der jetzigen Zeit', len(e) == 1 and abs(e[0]['t'] - time.time()) < 60, e)

# ---------- Lücken ----------
melden('platte 62 248', 'neustart 0', 'pruefung 0')
gut = doc('server-lage')
storage_write('server-lage', {**gut, 'geprueft': int(time.time()) - 20 * 86400})
check('Serverprüfung seit 20 Tagen nicht gelungen: Karte und Quelle gelb, nicht „keine Warnung“', karte()[0] == 'warn' and 'Serverprüfung zuletzt am' in karte()[2] and 'keine Warnung' not in karte()[2] and quelle()['stufe'] == 'warn', (karte(), quelle()))
storage_write('server-lage', gut)
rc = melden('lauf 1798330000123', 'sudofehler 5', 'platte 62 248'), melden('lauf 1798330000123', 'sudofehler 5', 'platte 62 248')
check('dieselbe Meldung zweimal: das zweite Mal nur bestätigt', rc == ((0, 'Gemeldet.'), (0, 'Schon übernommen.')), rc)

# ---------- Erfundenes und Beschädigtes ----------
melden('platte 62 248', 'neustart 0', 'pruefung 0')
lage, tag, n = doc('server-lage'), doc('abwehr/' + time.strftime('%Y-%m-%d', time.gmtime())), len(protokoll())
SCHLECHT = {
    'Steuerzeichen': 'warnung rot\x1b[31m', 'Nullzeichen': 'warnung a\x00b', 'Wagenrücklauf': 'neustart 1\r', 'Zeilentrenner': 'warnung a\u2028ssh', 'Schreibrichtung': 'warnung a\u202eb',
    'übergroße Zeile': 'warnung ' + 'x' * 5000, 'zu langer Text': 'warnung ' + 'x' * 201, 'erfundenes Wort': 'befehl rm', 'erfundene Quelle': 'quelle bunny ok', 'leere Zeile': '',
    'Zusatzfeld': f'ssh {t} root 192.0.2.7 publickey 1 --root', 'uralt': f'ssh {t - 40 * 86400} root 203.0.113.1 publickey 1', 'keine Adresse': f'ssh {t} root 999.1.1.1 publickey 1',
    'Benutzer mit Auszeichnung': f'ssh {t} <b> 203.0.113.1 publickey 1', 'negative Zahl': 'sshfehler -5 -', 'zu große Zahl': 'sudofehler 99999999999', 'Kommazahl': 'verworfen 1.5', 'mehr als alles frei': 'platte 101 5',
    'Containername mit Pfad': 'container ../x 1 1 0', 'Großschreibung': 'ENDE'}
falsch = {k: r for k, z in SCHLECHT.items() if (r := melden(z)) != (0, 'Gemeldet. Verworfen: 1 Zeile.')}
check(f'{len(SCHLECHT)} unzulässige Zeilen: jede verworfen und gezählt', not falsch, falsch)
check('ungültiges UTF-8: verworfen', werkzeug('melden', '\n'.join([*QUELLEN, 'platte 62 248', 'warnung ']).encode() + b'\xff\xfe\nende\n') == (0, 'Gemeldet. Verworfen: 1 Zeile.'))
check('… nichts davon gespeichert oder gemeldet', {**doc('server-lage'), **{k: lage[k] for k in ('t', 'platte', 'quellen', 'ungueltig')}} == lage and doc('abwehr/' + time.strftime('%Y-%m-%d', time.gmtime())) == tag and len(protokoll()) == n, doc('server-lage'))
check('… und die Quelle wird gelb', quelle()['stufe'] == 'warn' and '1 Zeile der letzten Meldung verworfen' in quelle()['text'], quelle())
rc = melden(*[f'ssh {t} root 192.0.2.{i} publickey 1' for i in range(60)], 'platte 50 1', 'platte 60 1')
check('mehr Zeilen als vorgesehen: überzählige verworfen', rc == (0, 'Gemeldet. Verworfen: 11 Zeilen.') and doc('server-lage')['platte'] == [50, 1], rc)
lage = doc('server-lage')
alle = {'leer': b'', 'ohne Ende': b'platte 1 1\n', 'Ende mittendrin': b'ende\nplatte 1 1\n', 'zu groß': b'warnung x\n' * 9000 + b'ende\n'}
check('unvollständige und übergroße Meldungen: ganz abgelehnt, der Server versucht es wieder', all(werkzeug('melden', x)[0] == 1 for x in alle.values()) and doc('server-lage') == lage, {k: werkzeug('melden', x) for k, x in alle.items()})
check('unbekannter Aufruf abgelehnt', werkzeug('irgendwas')[0] == 2)
storage_write('kundenabwehr/' + time.strftime('%Y-%m-%d', time.gmtime()), {'std': {time.strftime('%H', time.gmtime()): {'ssh': 77, 'container': 5, 'falle': 1}},
              'liste': [{'t': t, 's': t, 'a': a, 'ip': '203.0.113.77', 'q': '', 'x': 'gefälscht', 'n': 1, 'u': '', 'ua': ''} for a in ('ssh', 'container', 'falle')]})
g = [x['a'] for x in ereignisse() if x['ip'] == '203.0.113.77']
check('Angaben über den Server im Dokument der Kundenseite gelten nicht', g == ['abwehr_falle'] and '77' not in karte()[2].split('24 Stunden')[1], (g, karte()))

# ---------- Stumm, belegte Datenbank, ausschalten ----------
storage_write('server-lage', {**doc('server-lage'), 't': int(time.time()) - 1900})
check('über 30 Minuten stumm: Quelle und Karte gelb', quelle()['stufe'] == 'warn' and 'stumm' in quelle()['text'] and karte()[0] == 'warn' and 'Keine Meldung seit' in karte()[2], (quelle(), karte()))
if storage_sqlite():
    with storage_lock('server-lage'):
        rc = melden(f'ssh {t} root 203.0.113.200 publickey 1')
    halb = [x for x in liste('ssh') if x['ip'] == '203.0.113.200']
    melden(f'ssh {t} root 203.0.113.200 publickey 1')
    check('belegte Datenbank: Meldung nicht angenommen und nichts halb gespeichert, der nächste Lauf holt sie nach', rc[0] != 0 and not halb and sum(x['n'] for x in liste('ssh') if x['ip'] == '203.0.113.200') == 1, (rc, halb))

fehler = []
with sync_playwright() as p:
    br = p.chromium.launch()

    def seite(w, h, dunkel):
        a = br.new_context(viewport={'width': w, 'height': h}, color_scheme='dark' if dunkel else 'light').new_page()
        a.on('pageerror', lambda ex: fehler.append(str(ex)))
        a.goto(BASE + '/admin/')
        a.wait_for_selector('#screen-auth:not([hidden])')
        a.fill('#au-user', 'admin'); a.fill('#pw1', PW); a.click('#auth-submit')
        a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        return a

    def bild(a, name):
        a.goto(BASE + '/module/sicherheit/#lage'); a.goto(BASE + '/module/sicherheit/#abwehr'); a.reload()
        a.wait_for_selector('.ab-gruppen .sic-karte:nth-child(7)')
        a.screenshot(path=os.path.join(SH, f'server_{name}.png'), full_page=True)
        return a.inner_text('.ab-gruppen .sic-karte:nth-child(7)')

    seiten = {f'{w}{"_dunkel" if d else ""}': seite(w, h, d) for w, h, d in ((1280, 900, False), (1280, 900, True), (390, 820, False), (390, 820, True))}
    melden('platte 62 248', 'neustart 0', 'pruefung 0')
    texte = {k: bild(a, 'ruhig_' + k) for k, a in seiten.items()}
    check('Karte „Server“ in allen Ansichten', all('in Ordnung' in x and '62 % frei' in x for x in texte.values()), texte)
    melden('platte 7 28', 'neustart 1', 'pruefung 2', 'warnung 3 Sicherheitsupdates warten (5 Updates insgesamt)', 'warnung <b>Gruppe docker</b> hat Mitglieder (wartung) – das ist gleichbedeutend mit root')
    texte = {k: bild(a, 'hinweise_' + k) for k, a in seiten.items()}
    check('… mit Hinweisen; Text des Servers wird maskiert', all('4 Hinweise' in x and '<b>Gruppe docker</b>' in x for x in texte.values()), texte)
    breit = {k: a.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') for k, a in seiten.items()}
    check('kein waagrechtes Scrollen', all(x <= 1 for x in breit.values()), breit)
    a = seiten['1280']
    a.click('[data-ab=ereignisse]'); a.wait_for_selector('#tab-ereignisse table tbody tr')
    check('Ereignisse des Servers stehen in der Liste', 'SSH-Anmeldung am Server' in a.inner_text('#tab-ereignisse'))
    a.screenshot(path=os.path.join(SH, 'server_ereignisse_1280.png'), full_page=True)
    n = len(protokoll())
    rc = (werkzeug('aus'), werkzeug('aus'))
    check('ausschalten: Angaben gelöscht, einmal im Protokoll', rc == ((0, 'Server-Ereignisse ausgeschaltet.'),) * 2 and doc('server-lage') is None and len(protokoll()) == n + 1 and 'ausgeschaltet' in protokoll()[-1]['s'], rc)
    texte = {k: bild(a, 'ohne_' + k) for k, a in seiten.items()}
    check('… Karte wieder mit dem Befehl', all('server-ereignisse.sh einrichten' in x for x in texte.values()), texte)
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
