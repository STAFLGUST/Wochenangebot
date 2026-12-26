"""Zentrale Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php; docs/plattform/modul-sicherheit.md §11) gegen ein nachgebautes
Keycloak auf AUX_PORT (Antworten in der Form von Keycloak 26.8.2): Fehlversuche, geänderte Passwörter und zweite Faktoren sowie
Änderungen von Hand landen einmal im Protokoll, eingetippte fremde Namen nie; wer Namen oder Passwörter durchprobiert, wird
gesperrt, ein Büro mit Tippfehlern nicht; Anmeldung nach vielen Fehlversuchen als Vorfall; fehlendes Recht und Ausfall werden
angezeigt und stören die Anmeldung nicht. Nur Dokumentationsadressen und erfundene Namen."""
import http.server
import json
import sys
import threading
import time
import urllib.parse
import urllib.request

from kunden_hilfe import Client
from umgebung import AUX_PORT, BASE, abwehr_bremse_loesen, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
res = []
EREIGNISSE, VERWALTUNG, ANFRAGEN = [], [], []
LAGE = {'status': 200, 'pause': 0}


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
        ab, arten = int(q['dateFrom'][0]), q.get('type')
        liste = VERWALTUNG if u.path.endswith('/admin-events') else EREIGNISSE
        out = [e for e in liste if e['time'] >= ab and (arten is None or e['type'] in arten)]
        self.antwort(200, sorted(out, key=lambda e: -e['time'])[:int(q['max'][0])])

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', AUX_PORT), Keycloak)
threading.Thread(target=srv.serve_forever, daemon=True).start()
nr = 0


def ereignis(typ, ip, name='', fehler='', vor=1, **d):
    global nr
    nr += 1
    e = {'id': f'ev-{nr}', 'time': int((time.time() - vor) * 1000) + nr % 7, 'type': typ, 'realmId': 'r1', 'clientId': 'verwaltung', 'ipAddress': ip,
         'details': {**({'username': name} if name else {}), **d}}
    if fehler:
        e['error'] = fehler
    EREIGNISSE.append(e)


def abholen():
    """Die Bremse (höchstens alle 20 Sekunden) verwerfen und die Prüfung vor der Anmeldeseite auslösen, wie Caddy es tut"""
    abwehr_bremse_loesen()
    n = len(ANFRAGEN)
    A.call('anmeldung_pruefen')
    until(lambda: len(ANFRAGEN) >= n + 2, timeout=6)
    A.call('status')   # derselbe Arbeiter ist erst nach der Abschlussfunktion wieder frei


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
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.20', f'name{i}', 'user_not_found')
abholen()
check('fünf unbekannte Namen von einer Adresse: gesperrt', '203.0.113.20' in auto() and 'zentralen Anmeldung' in auto()['203.0.113.20']['grund'], auto())
check('… die Anmeldeseite ist von dort zu', Client('203.0.113.20').call('anmeldung_pruefen')[0] == 403)
check('… die abfragende Adresse nicht', '198.51.100.2' not in auto() and A.call('status')[0] == 200)
check('… gemerkt wird die Adresse, nicht das Programm des Abrufers', '203.0.113.20' in doc('abwehr-gedaechtnis')['adr'] and not doc('abwehr-gedaechtnis')['ua'], doc('abwehr-gedaechtnis'))
for i in range(20):
    ereignis('LOGIN_ERROR', '203.0.113.21', 'carl', 'invalid_user_credentials', vor=20 - i / 2)
abholen()
check('zwanzig Fehlversuche auf ein Konto: gesperrt', '203.0.113.21' in auto(), list(auto()))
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
n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
for i in range(80):
    ereignis('LOGIN_ERROR', f'198.18.{i}.1', 'x', 'user_not_found')
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail']
check('Flut: 25 einzelne Einträge und eine Zusammenfassung', len(f) - n0 == 26 and any('55 weitere Fehlversuche von 55 Adressen' in e['s'] for e in f), len(f) - n0)

# ---------- Ausfall und fehlendes Recht ----------
storage_write('abwehr-zentral', {})
LAGE['status'] = 403
abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('fehlendes Leserecht: rot mit dem nötigen Befehl', q['stufe'] == 'bad' and 'realm-aktualisieren' in q['text'], q)
n1 = len(ANFRAGEN)
abholen()
check('… danach fünf Minuten Pause', len(ANFRAGEN) == n1, len(ANFRAGEN) - n1)
storage_write('abwehr-zentral', {})
LAGE.update(status=200, pause=30)
abwehr_bremse_loesen()
t0 = time.time()
st = urllib.request.urlopen(urllib.request.Request(BASE + '/api/?action=anmeldung_pruefen', headers={'X-Forwarded-For': '203.0.113.30'}), timeout=30).code
check('hängendes Keycloak hält die Anmeldeseite höchstens wenige Sekunden auf', st == 200 and time.time() - t0 < 6, round(time.time() - t0, 1))
LAGE['pause'] = 0
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('… und steht als „nicht erreichbar“ da', q['stufe'] == 'warn' and 'nicht erreichbar' in q['text'], q)
srv.shutdown()
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
