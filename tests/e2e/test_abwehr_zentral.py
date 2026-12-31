"""Zentrale Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php; docs/plattform/modul-sicherheit.md §11) gegen ein nachgebautes
Keycloak auf AUX_PORT (Antworten in der Form von Keycloak 26.8.2): Fehlversuche, geänderte Passwörter und zweite Faktoren sowie
Änderungen von Hand landen einmal im Protokoll, eingetippte fremde Namen nie; wer Namen oder Passwörter durchprobiert, wird
gesperrt (IPv6 je Anschluss, unabhängig von der Abwehrstufe), ein Büro mit Tippfehlern nicht, und nie jemand wegen Anfragen, die
eine fremde Webseite an den Token-Endpunkt schickt; eine Flut verdeckt weder echte Fehlversuche noch verdrängt sie das Protokoll;
Anmeldung nach vielen Fehlversuchen als Vorfall; fehlendes Recht und Ausfall werden
angezeigt und stören die Anmeldung nicht. Nur Dokumentationsadressen und erfundene Namen."""
import datetime
import http.server
import json
import sys
import threading
import time
import urllib.parse
import urllib.request
import zoneinfo

from kunden_hilfe import Client
from smtp_test import TestSmtp
from umgebung import AUX_PORT, BASE, SMTP_PORT, abwehr_bremse_loesen, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
res = []
EREIGNISSE, VERWALTUNG, ANFRAGEN = [], [], []
LAGE = {'status': 200, 'pause': 0, 'fehler_ab': 0, 'ohne_verwaltung': False}   # fehler_ab: ab dieser Stelle antwortet Keycloak mit einem Fehler


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def doc(name):
    raw = storage_raw(name) or 'null'
    return json.loads(raw.split('\n', 1)[1] if raw.startswith('<?php') else raw)


class Keycloak(http.server.BaseHTTPRequestHandler):
    def antwort(self, st, j):
        body = json.dumps(j).encode()
        self.send_response(st); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        self.antwort(200, {'access_token': 'test-token'})

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        ANFRAGEN.append((u.path, q, self.headers.get('Authorization')))
        time.sleep(LAGE['pause'])
        if LAGE['status'] != 200:
            return self.antwort(LAGE['status'], {'error': 'x'})
        if LAGE['ohne_verwaltung'] and u.path.endswith('/admin-events'):
            return self.antwort(500, {'error': 'x'})
        ab, arten = int(q['dateFrom'][0]), q.get('type')
        liste = VERWALTUNG if u.path.endswith('/admin-events') else EREIGNISSE
        out = [e for e in liste if e['time'] >= ab and (arten is None or e['type'] in arten)]
        erste = int(q.get('first', ['0'])[0])
        if LAGE['fehler_ab'] and erste >= LAGE['fehler_ab']:
            return self.antwort(500, {'error': 'x'})
        vorzeichen = 1 if q.get('direction') == ['asc'] else -1   # ohne Angabe liefert Keycloak die neuesten zuerst
        self.antwort(200, sorted(out, key=lambda e: vorzeichen * e['time'])[erste:erste + int(q['max'][0])])

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', AUX_PORT), Keycloak)
threading.Thread(target=srv.serve_forever, daemon=True).start()
nr = 0


def ereignis(typ, ip, name='', fehler='', vor=1, seite=True, **d):
    """seite: über die Anmeldeseite (Keycloak nennt dann „code_id“), sonst über den Token-Endpunkt"""
    global nr
    nr += 1
    e = {'id': f'ev-{nr}', 'time': int((time.time() - vor) * 1000) + nr % 7, 'type': typ, 'realmId': 'r1', 'clientId': 'verwaltung', 'ipAddress': ip,
         'details': {**({'username': name} if name else {}), **({'code_id': f'c{nr}'} if seite else {'grant_type': 'password'}), **d}}
    if fehler:
        e['error'] = fehler
    EREIGNISSE.append(e)


def abholen():
    """Die Bremse (höchstens alle 20 Sekunden) verwerfen und die Prüfung vor der Anmeldeseite auslösen, wie Caddy es tut"""
    abwehr_bremse_loesen()
    n = len(ANFRAGEN)
    A.call('anmeldung_pruefen')
    until(lambda: len(ANFRAGEN) >= n + 2, timeout=6)
    A.call('log')   # der eine Arbeiter ist erst nach dem Abruf wieder frei (Statusabfragen stießen selbst einen an)


def protokoll():
    return A.call('log')[1]['entries']


A = Client('198.51.100.2')
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200
for n in ('eddi', 'berta', 'carl'):
    A.call('user_save', {'username': n, 'name': n.title() + ' Test', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
abholen()

# ---------- Übernehmen ----------
ereignis('LOGIN_ERROR', '203.0.113.5', 'eddi', 'invalid_user_credentials')
ereignis('LOGIN_ERROR', '203.0.113.5', 'mein-geheimes-passwort', 'user_not_found')
ereignis('LOGIN_ERROR', '203.0.113.5', 'eddi', 'expired_code')
ereignis('UPDATE_CREDENTIAL', '203.0.113.6', 'berta', credential_type='password')
ereignis('REMOVE_CREDENTIAL', '203.0.113.6', 'berta', credential_type='otp')
VERWALTUNG += [{'id': f'av-{i}', 'time': int(time.time() * 1000), 'realmId': 'r1', 'authDetails': {'realmId': 'master-id', 'ipAddress': '127.0.0.1'}, 'operationType': 'UPDATE', 'resourceType': a}
               for i, a in enumerate(['USER', 'USER', 'CLIENT'])]
VERWALTUNG.append({'id': 'av-9', 'time': int(time.time() * 1000), 'realmId': 'r1', 'authDetails': {'realmId': 'r1'}, 'operationType': 'CREATE', 'resourceType': 'GROUP'})
abholen()
P = protokoll()
f = [e for e in P if e['a'] == 'login_fail']
check('Fehlversuche mit Konto, Adresse und Grund im Protokoll', any(e['u'] == 'eddi' and e['ip'] == '203.0.113.5' and 'Passwort oder Code falsch' in e['s'] for e in f), f)
check('unbekannter Name: Versuch ja, eingetippter Text nie', any(e['u'] == '' and 'Benutzername unbekannt' in e['s'] for e in f) and 'geheimes' not in json.dumps([P, doc('abwehr/' + time.strftime('%Y-%m-%d', time.gmtime()))]))
check('abgelaufene Seite ist kein Fehlversuch', len(f) == 2, len(f))
check('Passwort geändert und Einmalcode entfernt beim Mitarbeiter', any(e['a'] == 'password' and e['u'] == 'berta' and 'selbst geändert' in e['s'] for e in P)
      and any(e['a'] == 'twofa' and e['u'] == 'berta' and 'Einmalcode entfernt' in e['s'] for e in P), [e['s'] for e in P[:8]])
check('Änderungen von Hand an Keycloak zusammengefasst, eigene der Anwendung nicht', any('Serverkonsole' in e['s'] and 'USER 2, CLIENT 1' in e['s'] and 'GROUP' not in e['s'] for e in P), [e['s'] for e in P[:8]])
check('nur mit Token abgefragt', all(a == 'Bearer test-token' for _, _, a in ANFRAGEN))
n0 = len(protokoll())
abholen(); abholen()
check('erneutes Abholen trägt nichts doppelt ein', len(protokoll()) == n0, (n0, len(protokoll())))
n1 = len(ANFRAGEN)
for _ in range(5):
    A.call('anmeldung_pruefen')
A.call('status')
check('höchstens alle 20 Sekunden eine Abfrage', len(ANFRAGEN) <= n1, len(ANFRAGEN) - n1)
L = A.call('sicherheit_lage')[1]['lage']
check('Lagebild zählt die Fehlversuche der zentralen Anmeldung mit', L['kennzahlen']['fehl24'] == 2, L['kennzahlen'])
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}
check('Quelle „Zentrale Anmeldung“ grün', q.get('Zentrale Anmeldung', {}).get('stufe') == 'ok', q)

# ---------- Ausprobieren ----------
auto = lambda: (doc('sperrliste') or {}).get('auto') or {}
smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
storage_write('benachrichtigungen', {'events': {'sicherheit': {'on': True, 'to': ['it@example.org']}}})
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.20', f'name{i}', 'user_not_found')
abholen()
check('fünf unbekannte Namen von einer Adresse: gesperrt', '203.0.113.20' in auto() and 'zentralen Anmeldung' in auto()['203.0.113.20']['grund'], auto())
check('… sofort per E-Mail gemeldet (nicht erst in der Tagesmeldung)', until(lambda: any('203.0.113.20 automatisch gesperrt' in m['text'] for m in smtp.messages), 10), [m['subject'] for m in smtp.messages])
storage_write('benachrichtigungen', {'events': {'sicherheit': {'on': False, 'to': []}}})
check('… die Anmeldeseite ist von dort zu', Client('203.0.113.20').call('anmeldung_pruefen')[0] == 403)
check('… die abfragende Adresse nicht', '198.51.100.2' not in auto() and A.call('status')[0] == 200)
check('… gemerkt wird die Adresse, nicht das Programm des Abrufers', '203.0.113.20' in doc('abwehr-gedaechtnis')['adr'] and not doc('abwehr-gedaechtnis')['ua'], doc('abwehr-gedaechtnis'))
assert A.call('fw_freigeben', {'ip': '203.0.113.20'})[0] == 200
ereignis('LOGIN_ERROR', '203.0.113.20', 'eddi', 'invalid_user_credentials', vor=0)
abholen()
check('vom Administrator aufgehoben: ein Tippfehler danach sperrt nicht gleich wieder', '203.0.113.20' not in auto(), auto())
for i in range(20):
    ereignis('LOGIN_ERROR', '203.0.113.21', 'carl', 'invalid_user_credentials', vor=20 - i / 2)
abholen()
check('zwanzig Fehlversuche auf ein Konto: gesperrt', '203.0.113.21' in auto(), list(auto()))
for i in range(5):
    ereignis('LOGIN_ERROR', f'3fff:0:1:1::{i + 1}', f'sechs{i}', 'user_not_found')
abholen()
check('IPv6: fünf Namen von wechselnden Adressen eines Anschlusses: Anschluss gesperrt', '3fff:0:1:1::/64' in auto(), list(auto()))
# Fremde Webseite: schickt im Browser ihrer Besucher Formulare an den Token-Endpunkt – ohne Anmeldeseite, also ohne „code_id“
n0 = len(protokoll())
for i in range(30):
    ereignis('CLIENT_LOGIN_ERROR', '203.0.113.40', '', 'invalid_client_credentials', seite=False)
    ereignis('LOGIN_ERROR', '203.0.113.40', f'untergeschoben{i}', 'user_not_found', seite=False)
abholen()
check('Anfragen an den Token-Endpunkt sperren niemanden und füllen kein Protokoll', '203.0.113.40' not in auto() and len(protokoll()) == n0, (list(auto()), len(protokoll()) - n0))
# Abwehrstufe „hoch“: Mitarbeiter, die sich vertippen, trifft sie nicht
A.call('sicherheit_abwehr_stufe', {'stufe': 2, 'stunden': 1})
check('Abwehrstufe „hoch“ gesetzt', doc('abwehr-stufe').get('stufe') == 2, doc('abwehr-stufe'))
for i in range(4):
    ereignis('LOGIN_ERROR', '203.0.113.41', f'vertippt{i}', 'user_not_found')
abholen()
check('… vier vertippte Namen: weiter nicht gesperrt', '203.0.113.41' not in auto(), list(auto()))
ereignis('LOGIN_ERROR', '203.0.113.41', 'vertippt9', 'user_not_found')
abholen()
s = auto().get('203.0.113.41') or {}
check('… fünf: gesperrt mit der eingestellten Dauer (eine Stunde)', 3000 < s.get('bis', 0) - time.time() <= 3600, s)
A.call('sicherheit_abwehr_stufe', {'stufe': 0, 'stunden': 1})
for n in ('eddi', 'berta', 'carl'):
    for _ in range(3):
        ereignis('LOGIN_ERROR', '203.0.113.22', n, 'invalid_user_credentials', vor=60)
    ereignis('LOGIN', '203.0.113.22', n, vor=30)
abholen()
check('Büro mit Tippfehlern und erfolgreichen Anmeldungen: nicht gesperrt', '203.0.113.22' not in auto() and Client('203.0.113.22').call('anmeldung_pruefen')[0] == 200, list(auto()))
A.call('fw_save', {'erlaubt': ['203.0.113.23']})
for i in range(25):
    ereignis('LOGIN_ERROR', '203.0.113.23', f'n{i}', 'user_not_found')
abholen()
check('„nie sperren“ gilt auch hier', '203.0.113.23' not in auto())
for i in range(12):
    ereignis('LOGIN_ERROR', '203.0.113.24', 'berta', 'invalid_user_credentials', vor=40 - i)
ereignis('LOGIN', '203.0.113.24', 'berta', vor=5)
abholen()
v = [x for x in doc('abwehr-lage')['vorfaelle'] if x['art'] == 'erraten:berta']
check('Anmeldung nach zwölf Fehlversuchen: Vorfall', len(v) == 1 and '12 Fehlversuche' in v[0]['text'], doc('abwehr-lage')['vorfaelle'])
for i in range(11):
    ereignis('LOGIN_ERROR', '203.0.113.25', 'carl', 'invalid_user_credentials', vor=20 - i)
abholen()
ereignis('LOGIN', '203.0.113.25', 'carl', vor=0)
abholen()
check('… auch wenn die Anmeldung erst beim nächsten Abruf kommt', any(x['art'] == 'erraten:carl' and '11 Fehlversuche' in x['text'] for x in doc('abwehr-lage')['vorfaelle']), [x['art'] for x in doc('abwehr-lage')['vorfaelle']])
check('gemerkt wird je Versuch nur Zeit, Anschluss, Art und bei unbekannten Namen ein kurzer Prüfwert', all(len(z) == 4 and z[2] in ('fehl', 'fremd', 'ok') and (z[2] == 'ok' or len(z[3]) == 4) for z in doc('abwehr-zentral')['fenster']), doc('abwehr-zentral')['fenster'][:3])
n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
for i in range(80):
    ereignis('LOGIN_ERROR', f'198.18.{i}.1', 'x', 'user_not_found')
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail']
check('Flut: 25 einzelne Einträge und eine Zusammenfassung', len(f) - n0 == 26 and any('55 weitere Fehlversuche von 55 Adressen' in e['s'] for e in f), len(f) - n0)
for i in range(26):
    ereignis('LOGIN_ERROR', f'198.18.{100 + i}.1', 'berta', 'invalid_user_credentials', vor=9)
abholen()
e = [x for x in A.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]['ereignisse'] if x['u'] == 'berta']
f = [e for e in protokoll() if e['a'] == 'login_fail']
check('… ein Mitarbeiterkonto, das in der Zusammenfassung verschwindet, steht mit Adresse unter „Ereignisse“', len(e) == 1 and e[0]['ip'].startswith('198.18.1')
      and not any(x['ip'] == e[0]['ip'] and x['u'] == 'berta' for x in f), e)
n0 = len(f)
for i in range(60):
    ereignis('LOGIN_ERROR', '198.18.200.1', f'q{i}', 'user_not_found', vor=9)
for _ in range(3):
    ereignis('LOGIN_ERROR', '203.0.113.50', 'eddi', 'invalid_user_credentials', vor=2)
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail'][:-n0 or None]
check('Flut einer Adresse: eine Zeile mit Anzahl; Versuche auf ein echtes Konto stehen mit Namen da', len(f) == 2 and any('(60-mal)' in e['s'] for e in f)
      and any(e['u'] == 'eddi' and e['ip'] == '203.0.113.50' and '(3-mal)' in e['s'] for e in f), [(e['u'], e['ip'], e['s']) for e in f])
storage_write('abwehr-zentral', {**doc('abwehr-zentral'), 'tag': [datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).strftime('%Y-%m-%d'), 290]})
zeilen = []
for lauf in range(2):
    n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
    for i in range(40):
        ereignis('LOGIN_ERROR', f'198.19.{lauf}.{i}', 'x', 'user_not_found')
    abholen()
    zeilen.append(len([e for e in protokoll() if e['a'] == 'login_fail']) - n0)
check('Tagesgrenze: danach schreibt eine Flut nichts mehr ins Protokoll, der Vorfall sagt es', zeilen == [26, 0] and any(x['art'] == 'zentral-flut' for x in doc('abwehr-lage')['vorfaelle']), zeilen)
ereignis('LOGIN_ERROR', '203.0.113.54', 'eddi', 'invalid_user_credentials')
abholen()
e = [x for x in A.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]['ereignisse'] if x['ip'] == '203.0.113.54']
check('… Versuche danach stehen mit Konto und Adresse unter „Ereignisse“', len(e) == 1 and e[0]['u'] == 'eddi' and not any(x['ip'] == '203.0.113.54' for x in protokoll()), e)
check('… die davor nur einmal, im Protokoll', not any(x['ip'] == '203.0.113.50' for x in A.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]['ereignisse']))
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('… die Quelle bleibt grün, solange alles gelesen wird', q['stufe'] == 'ok', q)
# Mehr als eine Seite: ein Versuch hinter 600 anderen kommt an; mehr als fünf Seiten: gemeldet statt verschwiegen
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.51', f'hinten{i}', 'user_not_found', vor=30)
for i in range(600):
    ereignis('LOGIN_ERROR', '198.18.201.1', '', 'client_not_found', vor=5, seite=False)
abholen()
check('fünf Namen hinter 600 anderen Ereignissen: trotzdem gesperrt', '203.0.113.51' in auto(), list(auto())[-3:])
# Mehr, als ein Abruf liest: Versuche davor und danach werden gezählt, die dahinter erst beim nächsten Abruf
storage_write('abwehr-zentral', {**doc('abwehr-zentral'), 'tag': ['2026-01-01', 0]})
n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.55', f'davor{i}', 'user_not_found', vor=8)
for i in range(5600):
    ereignis('LOGIN_ERROR', '198.18.202.1', '', 'client_not_found', vor=5, seite=False)
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.56', f'danach{i}', 'user_not_found', vor=2)
abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('Flut: was davor lag, ist gesperrt; Quelle gelb und Vorfall „Rückstand“', '203.0.113.55' in auto() and '203.0.113.56' not in auto() and q['stufe'] == 'warn' and 'liest gerade' in q['text']
      and any(x['art'] == 'zentral-rueckstand' for x in doc('abwehr-lage')['vorfaelle']), (q, list(auto())[-3:]))
abholen()
check('… der nächste Abruf liest dort weiter: auch was dahinter lag, ist gesperrt', '203.0.113.56' in auto(), list(auto())[-3:])
for _ in range(2):
    abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('… danach steht nichts doppelt im Protokoll', len([e for e in protokoll() if e['a'] == 'login_fail']) - n0 == 10, len([e for e in protokoll() if e['a'] == 'login_fail']) - n0)
for i in range(5600):
    ereignis('LOGIN_ERROR', '198.18.203.1', '', 'client_not_found', vor=1, seite=False)
abholen()
v = A.call('sicherheit_abwehr')[1]['abwehr']['vorfaelle']
check('hält die Flut an, wird derselbe Vorfall fortgeschrieben', [x['n'] for x in v if x['art'] == 'zentral-rueckstand'] == [2] and all(isinstance(x['adr'], list) for x in v), v[:2])
EREIGNISSE.clear()
# Scheitert eine spätere Seite, zählt trotzdem, was davor gelesen wurde
storage_write('abwehr-zentral', {})
abholen()
LAGE['fehler_ab'] = 1000
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.57', f'vorn{i}', 'user_not_found', vor=9)
for i in range(1200):
    ereignis('LOGIN_ERROR', '198.18.204.1', '', 'client_not_found', vor=5, seite=False)
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.58', f'hinten{i}', 'user_not_found', vor=2)
abholen()
check('dritte Seite nicht lesbar: die ersten beiden zählen', '203.0.113.57' in auto() and '203.0.113.58' not in auto(), list(auto())[-3:])
LAGE['fehler_ab'] = 0
abholen()
check('… der nächste Abruf holt den Rest nach', '203.0.113.58' in auto(), list(auto())[-3:])
EREIGNISSE.clear()
# Scheitern nur die Änderungen an Keycloak, zählen die Fehlversuche trotzdem
LAGE['ohne_verwaltung'] = True
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.62', f'allein{i}', 'user_not_found')
abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('Verwaltungsereignisse nicht lesbar: gesperrt wird weiter, die Quelle ist gelb', '203.0.113.62' in auto() and q['stufe'] == 'warn' and 'Fehlversuche schon' in q['text'], q)
LAGE['ohne_verwaltung'] = False
# Uhr ging vor und wurde zurückgestellt
storage_write('abwehr-zentral', {**doc('abwehr-zentral'), 'geprueft': int(time.time()) + 7200, 'fehler': ''})
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.63', f'uhr{i}', 'user_not_found')
abholen()
check('letzter Abruf liegt nach einem Uhrsprung in der Zukunft: es wird trotzdem gelesen', '203.0.113.63' in auto())
# Alte Zeilen vom letzten Abruf: eine gewöhnliche Anmeldung Tage später meldet den alten Anlass nicht noch einmal
storage_write('abwehr-lage', {**doc('abwehr-lage'), 'vorfaelle': []})
drei = int((time.time() - 3 * 86400) * 1000)
storage_write('abwehr-zentral', {**doc('abwehr-zentral'), 'fenster': [[drei + i, '203.0.113.64', 'fehl', 'abcd'] for i in range(12)] + [[drei + 50, '203.0.113.64', 'ok', 'eddi']]})
ereignis('LOGIN', '203.0.113.64', 'berta', vor=0)
abholen()
check('gewöhnliche Anmeldung Tage nach einem Vorfall: keine neue Meldung', not any(x['art'].startswith('erraten:') for x in doc('abwehr-lage')['vorfaelle']), doc('abwehr-lage')['vorfaelle'])
EREIGNISSE.clear()

# ---------- Nach einer Pause ----------
# Ein Abruf über mehr als zehn Minuten: bewertet wird, was damals zusammenlag, nicht nur das Ende
storage_write('abwehr-zentral', {'e': {'bis': int((time.time() - 3000) * 1000)}, 'geprueft': int(time.time()) - 3000, 'fehler': ''})
for i in range(20):
    ereignis('LOGIN_ERROR', '203.0.113.59', 'carl', 'invalid_user_credentials', vor=1200 - i)
for i in range(4):
    ereignis('LOGIN_ERROR', '203.0.113.60', f'langsam{i}', 'user_not_found', vor=1500 - 400 * i)
ereignis('LOGIN_ERROR', '203.0.113.60', 'langsam4', 'user_not_found', vor=1)
ereignis('LOGIN', '203.0.113.61', 'berta', vor=0)
abholen()
check('Fehlversuche vor zwanzig Minuten sperren auch dann, wenn im selben Abruf Neueres liegt', '203.0.113.59' in auto(), list(auto())[-3:])
check('… fünf Namen über 25 Minuten verteilt nicht', '203.0.113.60' not in auto(), auto().get('203.0.113.60'))
storage_write('abwehr-zentral', {'e': {'bis': int((time.time() - 60 * 3600) * 1000)}, 'geprueft': int(time.time()) - 60 * 3600, 'fehler': ''})
ereignis('LOGIN_ERROR', '203.0.113.52', 'carl', 'invalid_user_credentials', vor=50 * 3600)
ereignis('LOGIN_ERROR', '203.0.113.52', 'berta', 'invalid_user_credentials', vor=2 * 3600)
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail' and e['ip'] == '203.0.113.52']
check('nach 60 Stunden Pause: auch ältere Fehlversuche nachgetragen, mit Datum', len(f) == 2 and any(e['u'] == 'carl' and ' (am ' in e['s'] for e in f), [e['s'] for e in f])

# ---------- Ausfall und fehlendes Recht ----------
storage_write('abwehr-zentral', {})
LAGE['status'] = 403
abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('fehlendes Leserecht: rot mit dem nötigen Befehl', q['stufe'] == 'bad' and 'realm-aktualisieren' in q['text'], q)
n1 = len(ANFRAGEN)
abholen()
check('… danach fünf Minuten Pause', len(ANFRAGEN) == n1, len(ANFRAGEN) - n1)
# Meldungen der Abwehrzentrale nennen Adressen und Schwachstellen: „Protokoll ansehen“ allein genügt dafür nicht
u = next(x for x in A.call('users')[1]['users'] if x['username'] == 'carl')
assert A.call('user_save', {'id': u['id'], 'name': u['name'], 'role': 'editor', 'active': True, 'grant': ['protokoll.sehen']})[0] == 200
C = Client('198.51.100.7')
assert C.call('login', {'username': 'carl', 'password': 'Editor-Zugang-77'})[0] == 200
voll, knapp = ([e for e in X.call('log')[1]['entries'] if e['u'] == 'abwehr'] for X in (A, C))
check('Protokoll ohne „Sicherheit ansehen“: Meldungen der Abwehr nur als Vorgang', len(voll) == len(knapp) > 0 and all(e['s'].startswith('Abwehr:') for e in voll)
      and all(e['s'] == 'Meldung der Abwehrzentrale' and e.get('masked') for e in knapp), knapp[:2])
storage_write('abwehr-zentral', {})
LAGE.update(status=200, pause=30)
abwehr_bremse_loesen()
t0 = time.time()
antwort = urllib.request.urlopen(urllib.request.Request(BASE + '/api/?action=anmeldung_pruefen', headers={'X-Forwarded-For': '203.0.113.30'}), timeout=30)
antwort.read()
check('hängendes Keycloak hält die Anmeldeseite nicht auf: Antwort vollständig, bevor der Abruf fertig ist', antwort.code == 200 and time.time() - t0 < 2.5, round(time.time() - t0, 1))
until(lambda: (doc('abwehr-zentral') or {}).get('fehler') == 'aus', timeout=12)
LAGE['pause'] = 0
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('… und steht als „nicht erreichbar“ da', q['stufe'] == 'warn' and 'nicht erreichbar' in q['text'], q)
srv.shutdown()
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
