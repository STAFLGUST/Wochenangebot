"""Zentrale Anmeldung im Sicherheitszentrum (lib/abwehr-zentral.php; docs/plattform/modul-sicherheit.md §11) gegen ein nachgebautes
Keycloak auf AUX_PORT (Antworten in der Form von Keycloak 26.8.2): Fehlversuche, geänderte Passwörter und zweite Faktoren sowie
Änderungen von Hand landen einmal im Protokoll, eingetippte fremde Namen nie; wer Namen oder Passwörter durchprobiert, wird
gesperrt (IPv6 je Anschluss, unabhängig von der Abwehrstufe), ein Büro mit Tippfehlern nicht, und nie jemand wegen Anfragen, die
eine fremde Webseite an den Token-Endpunkt schickt; eine Flut verdrängt weder echte Fehlversuche noch das Protokoll; Anmeldung nach vielen Fehlversuchen als Vorfall; fehlendes Recht und Ausfall werden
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
        erste = int(q.get('first', ['0'])[0])
        self.antwort(200, sorted(out, key=lambda e: -e['time'])[erste:erste + int(q['max'][0])])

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
n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
for i in range(80):
    ereignis('LOGIN_ERROR', f'198.18.{i}.1', 'x', 'user_not_found')
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail']
check('Flut: 25 einzelne Einträge und eine Zusammenfassung', len(f) - n0 == 26 and any('55 weitere Fehlversuche von 55 Adressen' in e['s'] for e in f), len(f) - n0)
n0 = len(f)
for i in range(60):
    ereignis('LOGIN_ERROR', '198.18.200.1', f'q{i}', 'user_not_found', vor=9)
for _ in range(3):
    ereignis('LOGIN_ERROR', '203.0.113.50', 'eddi', 'invalid_user_credentials', vor=2)
abholen()
f = [e for e in protokoll() if e['a'] == 'login_fail'][:-n0 or None]
check('Flut einer Adresse: eine Zeile mit Anzahl; Versuche auf ein echtes Konto stehen mit Namen da', len(f) == 2 and any('(60-mal)' in e['s'] for e in f)
      and any(e['u'] == 'eddi' and e['ip'] == '203.0.113.50' and '(3-mal)' in e['s'] for e in f), [(e['u'], e['ip'], e['s']) for e in f])
storage_write('abwehr-zentral', {**doc('abwehr-zentral'), 'tag': [time.strftime('%Y-%m-%d', time.gmtime()), 290]})
zeilen = []
for lauf in range(2):
    n0 = len([e for e in protokoll() if e['a'] == 'login_fail'])
    for i in range(40):
        ereignis('LOGIN_ERROR', f'198.19.{lauf}.{i}', 'x', 'user_not_found')
    abholen()
    zeilen.append(len([e for e in protokoll() if e['a'] == 'login_fail']) - n0)
check('Tagesgrenze: danach schreibt eine Flut nichts mehr ins Protokoll, der Vorfall sagt es', zeilen == [26, 0] and any(x['art'] == 'zentral-flut' for x in doc('abwehr-lage')['vorfaelle']), zeilen)
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('… die Quelle bleibt grün, solange alles gelesen wird', q['stufe'] == 'ok', q)
# Mehr als eine Seite: ein Versuch hinter 600 anderen kommt an; mehr als fünf Seiten: gemeldet statt verschwiegen
for i in range(5):
    ereignis('LOGIN_ERROR', '203.0.113.51', f'hinten{i}', 'user_not_found', vor=30)
for i in range(600):
    ereignis('LOGIN_ERROR', '198.18.201.1', '', 'client_not_found', vor=5, seite=False)
abholen()
check('fünf Namen hinter 600 anderen Ereignissen: trotzdem gesperrt', '203.0.113.51' in auto(), list(auto())[-3:])
for i in range(2600):
    ereignis('LOGIN_ERROR', '198.18.202.1', '', 'client_not_found', vor=3, seite=False)
abholen()
q = {x['name']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['quellen']}['Zentrale Anmeldung']
check('mehr als 2.500 Ereignisse: Quelle gelb und Vorfall', q['stufe'] == 'warn' and 'nicht alle' in q['text'] and any(x['art'] == 'zentral-luecke' for x in doc('abwehr-lage')['vorfaelle']), q)
for i in range(2600):
    ereignis('LOGIN_ERROR', '198.18.203.1', '', 'client_not_found', vor=3, seite=False)
ereignis('LOGIN_ERROR', '203.0.113.53', 'eddi', 'invalid_user_credentials', vor=1)
abholen()
check('hält die Flut an, wird der Vorfall fortgeschrieben und der nächste Fehlversuch trotzdem eingetragen', any(e['ip'] == '203.0.113.53' and e['u'] == 'eddi' for e in doc('abwehr/' + time.strftime('%Y-%m-%d', time.gmtime()))['liste'])
      and [x['n'] for x in doc('abwehr-lage')['vorfaelle'] if x['art'] == 'zentral-luecke'] == [2] and all(isinstance(v['adr'], list) for v in A.call('sicherheit_abwehr')[1]['abwehr']['vorfaelle']))
EREIGNISSE.clear()

# ---------- Nach einer Pause ----------
storage_write('abwehr-zentral', {'bis': int((time.time() - 60 * 3600) * 1000), 'gesehen': {}, 'geprueft': int(time.time()) - 60 * 3600, 'fehler': ''})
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
