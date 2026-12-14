"""Kunden: Stammdaten, Freischaltung von Angeboten, Kunden-Anmeldung auf der Angebotsseite.
Regeln: Kunden sehen nur freigeschaltete Angebote, nie den Eingabebereich; Passwörter nie im Klartext/Hash nach außen.
Nach einem 409 beim Speichern lädt die Kundenliste neu und bleibt bedienbar; hat eine zweite Sitzung denselben Kunden geändert,
zeigt das Fenster die neue Fassung (erneutes Speichern überschreibt sie nicht still)."""
from umgebung import storage_raw, storage_write
from umgebung import BASE  # Testserver je Gruppe (parallel)
import http.cookiejar
import json
import re
import sys
import urllib.error
import urllib.request
from playwright.sync_api import sync_playwright
from umgebung import SH

B = BASE
API = B + '/api/?action='
PW = 'Sicheres-Passwort-1'
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


class Client:
    """HTTP-Client mit eigener Sitzung; IP über X-Forwarded-For (lokaler Proxy-Fall)."""
    def __init__(self, ip='198.51.100.1'):
        self.http = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = ''
        self.ip = ip

    def call(self, action, data=None, raw=False):
        headers = {'X-Forwarded-For': self.ip, 'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf}
        req = urllib.request.Request(API + action, data=None if data is None else json.dumps(data).encode(), headers=headers)
        try:
            r = self.http.open(req)
        except urllib.error.HTTPError as e:
            r = e
        body = r.read()
        try:
            j = json.loads(body)
        except ValueError:
            j = {}
        if isinstance(j, dict) and j.get('csrf'):
            self.csrf = j['csrf']
        return (r.code, j, body.decode('utf-8', 'replace')) if raw else (r.code, j)


def admin():
    c = Client('198.51.100.2')
    assert c.call('login', {'username': 'admin', 'password': PW})[0] == 200
    return c


A = admin()
code, st = A.call('kunden')
check('kunden list (admin) starts empty', code == 200 and st['customers'] == [] and st['rev'] == 0, st)

# ---------- Stammdaten anlegen (API-Validierung) ----------
base = {'id': '', 'rev': 0, 'firma': 'Gasthaus Muster GmbH', 'nr': 'K-1001', 'ansprechpartner': 'Frau Beispiel', 'strasse': 'Musterweg 1',
        'plz': '20095', 'ort': 'Hamburg', 'land': 'Deutschland', 'email': 'einkauf@example.org', 'telefon': '040 000000', 'notiz': 'intern',
        'active': True, 'angebote': ['edeka', 'bela', 'gibts-nicht'],
        'login': {'username': 'gasthaus.muster', 'password': 'Start-Kennwort-42', 'mustChange': True, 'active': True}}
check('invalid email rejected', A.call('kunde_save', {**base, 'email': 'kein-mail'})[0] == 422)
check('missing firma rejected', A.call('kunde_save', {**base, 'firma': ' '})[0] == 422)
check('weak start password rejected', A.call('kunde_save', {**base, 'login': {**base['login'], 'password': 'passwort123'}})[0] == 422)
check('bad username rejected', A.call('kunde_save', {**base, 'login': {**base['login'], 'username': 'A B'}})[0] == 422)
check('login without password rejected', A.call('kunde_save', {**base, 'login': {**base['login'], 'password': ''}})[0] == 422)
check('stale rev rejected (409)', A.call('kunde_save', {**base, 'rev': 5})[0] == 409)
code, r, raw = A.call('kunde_save', base, raw=True)
check('customer created', code == 200 and r['customer']['firma'] == 'Gasthaus Muster GmbH', r)
K1 = r['customer']['id']; rev = r['rev']
check('unknown offer ids dropped', r['customer']['angebote'] == ['edeka', 'bela'], r['customer']['angebote'])
check('no password hash in save response', 'hash' not in raw and 'Start-Kennwort' not in raw and '$2y$' not in raw)
code, r = A.call('kunde_save', {**base, 'rev': rev, 'firma': 'Zweitkunde', 'nr': 'K-1001', 'login': {**base['login'], 'username': 'zweit.kunde'}})
check('duplicate customer number rejected', code == 422 and 'Kundennummer' in r.get('error', ''), r)
code, r = A.call('kunde_save', {**base, 'rev': rev, 'firma': 'Zweitkunde', 'nr': 'K-1002'})
check('duplicate username rejected', code == 422 and 'Benutzername' in r.get('error', ''), r)
code, r = A.call('kunde_save', {**base, 'rev': rev, 'firma': 'Ohne Zugang KG', 'nr': 'K-1002', 'angebote': ['chefs-culinar'], 'login': None})
check('customer without login allowed', code == 200 and r['customer']['login'] is None)
K2 = r['customer']['id']; rev = r['rev']
code, r, raw = A.call('kunden', raw=True)
check('list sorted by firma, no secrets', [c['firma'] for c in r['customers']] == ['Gasthaus Muster GmbH', 'Ohne Zugang KG'] and '$2y$' not in raw and '"hash"' not in raw)
c1 = r['customers'][0]
check('stored master data complete', all(c1[k] == base[k] for k in ['nr', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'email', 'telefon', 'notiz']))
check('login status: mustChange, never logged in', c1['login'] == {'username': 'gasthaus.muster', 'active': True, 'mustChange': True, 'lastLogin': None, 'pwSet': c1['login']['pwSet'], 'lockedUntil': 0, 'hasPassword': True, 'geraete': [], 'link': None})

# ---------- Speichern mit Teilangaben (älterer/anderer Client): nichts geht verloren (GR-006) ----------
def kdoc():
    raw = storage_raw('kunden'); return json.loads(raw[raw.index('{'):])
d = kdoc()
for c in d['customers']:
    if c['id'] == K1: c['zukunftsfeld'] = {'von': 'neuerer Fassung'}
storage_write('kunden', d)
rev = A.call('kunden')[1]['rev']
code, r = A.call('kunde_save', {'id': K1, 'rev': rev, 'firma': 'Gasthaus Muster GmbH', 'telefon': '040 111111'})
cu = r.get('customer') or {}
check('Teilangaben: nur gesendete Felder ändern sich', code == 200 and cu.get('telefon') == '040 111111' and cu.get('email') == base['email'] and cu.get('notiz') == 'intern'
      and cu.get('angebote') == ['edeka', 'bela'] and cu.get('active') is True and cu.get('mailAngebot') is True, (code, r))
check('Teilangaben ohne „login“: Zugang bleibt (Passwort, Benutzername)', (cu.get('login') or {}).get('username') == 'gasthaus.muster' and (cu.get('login') or {}).get('hasPassword') is True, cu.get('login'))
k1 = next(c for c in kdoc()['customers'] if c['id'] == K1)
check('unbekanntes Feld einer neueren Fassung bleibt erhalten', k1.get('zukunftsfeld') == {'von': 'neuerer Fassung'} and k1['login'].get('hash'), sorted(k1))
code, r = A.call('kunde_save', {'id': K1, 'rev': r['rev'], 'firma': 'Gasthaus Muster GmbH', 'notiz': '', 'telefon': '040 000000'})
check('absichtlich geleertes Feld wird geleert', code == 200 and r['customer']['notiz'] == '', r)
rev = r['rev']

# ---------- Rechte im Eingabebereich ----------
code, r = A.call('user_save', {'id': '', 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
E = Client('198.51.100.3'); E.call('login', {'username': 'erika', 'password': 'Editor-Zugang-77'})
check('editor cannot read customers', E.call('kunden')[0] == 403)
check('editor cannot save customers', E.call('kunde_save', {**base, 'rev': rev, 'nr': 'K-9', 'firma': 'X', 'login': None})[0] == 403)
check('editor cannot delete customers', E.call('kunde_delete', {'id': K2, 'rev': rev})[0] == 403)
check('anonymous cannot read customers', Client('198.51.100.4').call('kunden')[0] == 401)

# ---------- Kunden-Anmeldung (API) ----------
K = Client('198.51.100.10')
check('status before login: no customer', K.call('kunde_status')[1].get('kunde') is None)
check('wrong password rejected', K.call('kunde_login', {'username': 'gasthaus.muster', 'password': 'falsch-falsch'})[0] == 401)
check('unknown user rejected same message', K.call('kunde_login', {'username': 'niemand', 'password': 'falsch-falsch'})[1].get('error') == 'Benutzername oder Passwort ist nicht korrekt.')
K = Client('198.51.100.11')
code, r, raw = K.call('kunde_login', {'username': 'Gasthaus.Muster ', 'password': 'Start-Kennwort-42'}, raw=True)
check('customer login works (case-insensitive name)', code == 200 and r['kunde']['firma'] == 'Gasthaus Muster GmbH' and r['kunde']['mustChange'] is True, r)
check('login payload lists offer names, no secrets', [o['name'] for o in r['kunde']['angebote']] == ['Wochenangebot Edeka', 'Wochenangebot Bela'] and '$2y$' not in raw and 'notiz' not in raw)
check('mustChange blocks customer offers', K.call('offer&angebot=edeka')[0] == 403)
check('public offer still visible', K.call('offer')[0] == 200)
check('password change needs csrf', Client('198.51.100.11').call('kunde_passwort', {'current': 'x', 'password': 'y'})[0] == 401)
tok = K.csrf; K.csrf = 'falsch'
check('password change with wrong csrf rejected', K.call('kunde_passwort', {'current': 'Start-Kennwort-42', 'password': 'Eigenes-Kennwort-55'})[0] == 403)
K.csrf = tok
check('password change needs current password', K.call('kunde_passwort', {'current': 'falsch', 'password': 'Eigenes-Kennwort-55'})[0] == 422)
check('password change rejects username inside', K.call('kunde_passwort', {'current': 'Start-Kennwort-42', 'password': 'x-gasthaus.muster-1'})[0] == 422)
check('password change rejects same password', K.call('kunde_passwort', {'current': 'Start-Kennwort-42', 'password': 'Start-Kennwort-42'})[0] == 422)
code, r = K.call('kunde_passwort', {'current': 'Start-Kennwort-42', 'password': 'Eigenes-Kennwort-55'})
check('own password set', code == 200 and r['kunde']['mustChange'] is False)
code, r = K.call('offer&angebot=edeka')
check('assigned offer visible', code == 200 and r['offer']['meta']['offerName'] == 'Wochenangebot Edeka' and 'variants' not in json.dumps(r))
check('second assigned offer visible', K.call('offer&angebot=bela')[0] == 200)
check('other customer offer forbidden', K.call('offer&angebot=chefs-culinar')[0] == 403)
check('unknown offer: no information leak', K.call('offer&angebot=gibts-nicht')[0] == 403)
check('customer cannot read draft preview', K.call('offer&angebot=edeka&draft=1')[0] == 401)
for act in ['draft', 'status&x=1', 'offers', 'stock', 'versions', 'history_list', 'history_data', 'users', 'kunden', 'log', 'security_status', 'master']:
    c = K.call(act)
    ok = c[0] in (401, 403) or (act.startswith('status') and not c[1].get('user'))
    check(f'customer has no staff access: {act}', ok, c[0])
check('customer cannot write draft', K.call('save_draft', {'offer': {}, 'rev': 0})[0] in (401, 403))
check('customer cannot save customers', K.call('kunde_save', {**base, 'rev': rev})[0] in (401, 403))
code, r = A.call('kunden')
c1 = next(c for c in r['customers'] if c['id'] == K1)
check('admin sees last login + active session', c1['login']['lastLogin'] and c1['sessions'] == 1 and c1['login']['mustChange'] is False)

# ---------- Änderungen wirken sofort ----------
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': r['rev'], 'angebote': ['edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': True}})
rev = r['rev']
check('removing an assignment takes effect immediately', code == 200 and K.call('offer&angebot=bela')[0] == 403 and K.call('offer&angebot=edeka')[0] == 200)
check('master-data edit keeps session + password', K.call('kunde_status')[1]['kunde']['angebote'] == [{'id': 'edeka', 'name': 'Wochenangebot Edeka'}])
# Wochenangebot nicht öffentlich
code, offs = A.call('offers')
check('offers report stdPublic (default true)', offs['stdPublic'] is True)
code, r = E.call('offers_save', {'rev': offs['rev'], 'offers': offs['offers'], 'stdPublic': False})
check('editor cannot change stdPublic', code == 403)
code, r = A.call('offers_save', {'rev': offs['rev'], 'offers': offs['offers'], 'stdPublic': False})
check('admin sets Wochenangebot non-public', code == 200 and r['stdPublic'] is False)
check('anonymous: Wochenangebot needs login', Client('198.51.100.20').call('offer')[0] == 401)
check('customer without std assignment: forbidden', K.call('offer')[0] == 403)
check('staff still sees Wochenangebot', E.call('offer')[0] == 200)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': rev, 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': True}})
rev = r['rev']
check('customer with std assignment sees it', K.call('offer')[0] == 200)
code, r, raw = A.call('log', raw=True)
ents = r.get('entries', [])
check('audit: customer changes logged', any(e['a'] == 'customers' and 'angelegt' in e['s'] for e in ents) and any(e['a'] == 'customers' and 'bearbeitet' in e['s'] for e in ents))
check('audit: customer logins logged', any(e['a'] == 'kunde_login' for e in ents) and any(e['a'] == 'kunde_login_fail' for e in ents) and any(e['a'] == 'kunde_password' for e in ents))
check('audit: Wochenangebot visibility change logged', any(e['a'] == 'offers' and any(d.get('f') == 'Öffentlich ohne Anmeldung' for d in e.get('d', [])) for e in ents))
check('audit never contains passwords', 'Start-Kennwort-42' not in raw and 'Eigenes-Kennwort-55' not in raw and '$2y$' not in raw)

# Deaktivieren, Passwort zurücksetzen, Sperre
K2c = Client('198.51.100.12'); K2c.call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Eigenes-Kennwort-55'})
check('second device logged in', K2c.call('offer&angebot=edeka')[0] == 200)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': rev, 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': False}})
rev = r['rev']
check('deactivating access ends all sessions', K.call('offer&angebot=edeka')[0] == 401 and K2c.call('offer&angebot=edeka')[0] == 401)
check('deactivated access cannot log in', Client('198.51.100.13').call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Eigenes-Kennwort-55'})[0] == 401)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': rev, 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': True}})
rev = r['rev']
K = Client('198.51.100.14')
check('reactivated access works with own password', K.call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Eigenes-Kennwort-55'})[0] == 200 and K.call('offer&angebot=edeka')[0] == 200)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': rev, 'active': False, 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': True}})
rev = r['rev']
check('inactive customer: session ended', K.call('offer&angebot=edeka')[0] == 401)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': rev, 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': 'Neu-Gesetzt-Kennwort-9', 'mustChange': True, 'active': True}})
rev = r['rev']
check('admin password reset requires change again', r['customer']['login']['mustChange'] is True and Client('198.51.100.15').call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Eigenes-Kennwort-55'})[0] == 401)
A.call('security_save', {'lockAfter': 3})
for i in range(3):
    c = Client('198.51.100.' + str(30 + i)).call('kunde_login', {'username': 'gasthaus.muster', 'password': 'falsch-' + str(i)})
check('account locked after failed attempts (across IPs)', c[0] == 429, c)
check('locked account rejects correct password', Client('198.51.100.40').call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Neu-Gesetzt-Kennwort-9'})[0] == 429)
code, r = A.call('kunden')
c1 = next(c for c in r['customers'] if c['id'] == K1)
check('admin sees lock', c1['login']['lockedUntil'] > 0)
code, r = A.call('kunde_save', {**base, 'id': K1, 'rev': r['rev'], 'angebote': ['std', 'edeka'], 'login': {'username': 'gasthaus.muster', 'password': '', 'active': True, 'unlock': True}})
rev = r['rev']
check('admin can unlock', r['customer']['login']['lockedUntil'] == 0 and Client('198.51.100.41').call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Neu-Gesetzt-Kennwort-9'})[0] == 200)
A.call('security_save', {'lockAfter': 10})
# Wochenangebot wieder öffentlich
code, offs = A.call('offers')
A.call('offers_save', {'rev': offs['rev'], 'offers': offs['offers'], 'stdPublic': True})
check('Wochenangebot public again', Client('198.51.100.21').call('offer')[0] == 200)
code, r = A.call('mail_status')
check('mail not configured without server settings', code == 200 and r['configured'] is False and r['smtp'] is None)
check('sending without settings is refused clearly', A.call('kunde_mail', {'id': K1, 'type': 'angebot'})[0] == 409)

# ---------- Merkliste je Kunde ----------
import os
M = Client('198.51.100.50'); M.call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Neu-Gesetzt-Kennwort-9'})
code, r = M.call('kunde_merkliste')
check('merkliste: empty at first', code == 200 and r['keys'] == [] and r['exists'] is False)
check('merkliste: anonymous gets 401', Client('198.51.100.52').call('kunde_merkliste')[0] == 401)
check('merkliste: staff session is no customer', A.call('kunde_merkliste')[0] == 401 and A.call('kunde_merkliste_save', {'keys': ['x']})[0] == 401)
tok = M.csrf; M.csrf = 'falsch'
check('merkliste: save needs customer csrf', M.call('kunde_merkliste_save', {'keys': ['a']})[0] == 403)
M.csrf = tok
code, r = M.call('kunde_merkliste_save', {'keys': ['10601|roastbeef|x', '10601|roastbeef|x', '', 5, 'a' * 300, 'Kalb|ä|ü#2', 'x\ny', '😀' * 51]})
check('merkliste: saved, duplicates + invalid entries dropped (also over 200 bytes in 4-byte characters)', code == 200 and r['count'] == 2, r)
M2 = Client('198.51.100.51'); M2.call('kunde_login', {'username': 'gasthaus.muster', 'password': 'Neu-Gesetzt-Kennwort-9'})
check('merkliste: same list on another device', M2.call('kunde_merkliste')[1]['keys'] == ['10601|roastbeef|x', 'Kalb|ä|ü#2'])
check('merkliste: limited to 1000 entries', M.call('kunde_merkliste_save', {'keys': [f'k{i}' for i in range(1500)]})[1]['count'] == 1000)
code, r = A.call('kunden')
code, r = A.call('kunde_save', {**base, 'rev': r['rev'], 'firma': 'Merk Test', 'nr': 'K-MT', 'email': '', 'angebote': ['std', 'bela'], 'login': {'username': 'merk.test', 'password': 'Merk-Kennwort-31', 'mustChange': False, 'active': True}})
KMT = r['customer']['id']
MT = Client('198.51.100.53'); MT.call('kunde_login', {'username': 'merk.test', 'password': 'Merk-Kennwort-31'})
check('merkliste: separate per customer', MT.call('kunde_merkliste')[1]['keys'] == [])
MT.call('kunde_merkliste_save', {'keys': ['nur-merk-test']})
code, r = A.call('kunden')
TMP = A.call('kunde_save', {**base, 'rev': r['rev'], 'firma': 'Wegwerf KG', 'nr': 'K-WW', 'email': '', 'angebote': ['std'], 'login': {'username': 'weg.werf', 'password': 'Weg-Kennwort-42', 'mustChange': False, 'active': True}})[1]
W = Client('198.51.100.54'); W.call('kunde_login', {'username': 'weg.werf', 'password': 'Weg-Kennwort-42'}); W.call('kunde_merkliste_save', {'keys': ['weg']})
A.call('kunde_delete', {'id': TMP['customer']['id'], 'rev': TMP['rev']})
check('merkliste: deleted with the customer', TMP['customer']['id'] not in storage_raw('merklisten'))

# ---------- Obergrenze des Sitzungsregisters (kundensitzungen wird bei jeder Kundenanfrage vollständig gelesen) ----------
# Ohne Obergrenze könnte ein einziger Zugang das Register durch wiederholtes Anmelden beliebig groß machen und damit
# die Anfragen aller anderen Kunden verlangsamen. KSESS_MAX_ZUGANG (= 10, app/api/lib/kundenmail.php) begrenzt das
# je Zugang; verdrängt wird die am längsten nicht benutzte eigene Sitzung.
KSESS_MAX_ZUGANG = 10


def ksess():
    raw = storage_raw('kundensitzungen') or ''
    d = json.loads(raw.split('?>\n', 1)[-1] or 'null')
    return d if isinstance(d, dict) else {}


code, r = A.call('kunden')
SIT = A.call('kunde_save', {**base, 'rev': r['rev'], 'firma': 'Sitzung Test', 'nr': 'K-ST', 'email': '', 'angebote': ['std'],
                            'login': {'username': 'sitz.test', 'password': 'Start-Kennwort-42', 'mustChange': False, 'active': True}})[1]
KST = SIT['customer']['id']
sitzungen = []
for i in range(KSESS_MAX_ZUGANG + 1):
    c = Client('203.0.113.' + str(60 + i))
    sitzungen.append((c, c.call('kunde_login', {'username': 'sitz.test', 'password': 'Start-Kennwort-42'})[0]))
check('Sitzungen: alle 11 Anmeldungen erfolgreich', all(st == 200 for _, st in sitzungen), [st for _, st in sitzungen])
eigene = [v for v in ksess().values() if isinstance(v, dict) and v.get('kid') == KST]
check(f'Sitzungen: höchstens {KSESS_MAX_ZUGANG} Einträge je Zugang', len(eigene) == KSESS_MAX_ZUGANG, len(eigene))
check('Sitzungen: die älteste Sitzung ist abgemeldet', sitzungen[0][0].call('kunde_merkliste')[0] == 401)
check('Sitzungen: die neuesten Sitzungen gelten weiter',
      sitzungen[-1][0].call('kunde_merkliste')[0] == 200 and sitzungen[1][0].call('kunde_merkliste')[0] == 200)
check('Sitzungen: ein Zugang verdrängt nur eigene Sitzungen (fremder Kunde bleibt angemeldet)',
      MT.call('kunde_merkliste')[0] == 200)
code, r = A.call('kunden')
A.call('kunde_delete', {'id': KST, 'rev': r['rev']})
check('Sitzungen: Testzugang wieder entfernt', all(not isinstance(v, dict) or v.get('kid') != KST for v in ksess().values()))

# ---------- Oberfläche ----------
with sync_playwright() as p:
    br = p.chromium.launch()
    actx = br.new_context(viewport={'width': 1440, 'height': 950}); a = actx.new_page(); errs = []
    a.on('pageerror', lambda e: errs.append(str(e)))
    a.goto(B + '/admin/'); a.wait_for_selector('#screen-auth:not([hidden])')
    a.fill('#au-user', 'admin'); a.fill('#pw1', PW); a.click('#auth-submit'); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
    check('nav: Kunden visible for admin', a.is_visible('#vt-kunden'))
    a.click('#vt-kunden'); a.wait_for_selector('#view-kunden tr[data-kid]')
    rows = a.locator('#view-kunden tr[data-kid]')
    check('list shows customers', rows.count() == 3 and 'Gasthaus Muster GmbH' in rows.first.inner_text(), rows.count())
    check('list shows offer chips', 'Edeka' in rows.first.inner_text() and 'Wochenangebot' in rows.first.inner_text())
    a.fill('#k-q', 'ohne'); a.wait_for_timeout(100)
    check('search filters list', a.locator('#view-kunden tr[data-kid]').count() == 1)
    a.fill('#k-q', '')
    a.click('#k-add'); a.wait_for_selector('#dlg-kunde[open]')
    a.fill('#kunde-body [name=firma]', 'Müller & Söhne GmbH')
    check('username suggestion spells out umlauts', a.input_value('#kunde-body [name=username]') == 'mueller.soehne', a.input_value('#kunde-body [name=username]'))
    a.fill('#kunde-body [name=firma]', 'Hotel Seeblick & Co. KG')
    check('username suggested from firma', a.input_value('#kunde-body [name=username]') == 'hotel.seeblick', a.input_value('#kunde-body [name=username]'))
    a.fill('#kunde-body [name=ansprechpartner]', 'Herr Test'); a.fill('#kunde-body [name=email]', 'kueche@example.org')
    a.fill('#kunde-body [name=plz]', '22111'); a.fill('#kunde-body [name=ort]', 'Hamburg')
    a.check('#kunde-body [name=angebot][value=bela]'); a.check('#kunde-body [name=angebot][value=handelshof-efs]')
    check('invite option disabled while mail is not configured', a.locator('#kunde-body [name=pwmode][value=invite]').is_disabled() and a.is_visible('#kunde-body [name=password]'))
    a.click('#kunde-body [data-kact=gen]')
    start_pw = a.input_value('#kunde-body [name=password]')
    check('password suggestion generated', len(start_pw) >= 12)
    a.screenshot(path=SH + '/kunden-dialog.png')
    a.click('#kunde-body [type=submit]'); a.wait_for_function("!document.querySelector('#dlg-kunde').open", timeout=8000)
    a.wait_for_selector('#view-kunden tr[data-kid]:has-text("Hotel Seeblick")')
    check('toast reminds to pass on credentials', 'weitergeben' in a.inner_text('#toast'))
    hrow = a.locator('#view-kunden tr[data-kid]:has-text("Hotel Seeblick")')
    check('new row: offers + must change', 'Bela' in hrow.inner_text() and 'Handelshof' in hrow.inner_text() and 'Startpasswort' in hrow.inner_text(), hrow.inner_text())
    a.screenshot(path=SH + '/kunden-liste.png')
    # Bearbeiten: Pflichtfeld + Zugang entfernen bestätigen
    a.locator('#view-kunden tr[data-kid]:has-text("Ohne Zugang")').click(); a.wait_for_selector('#dlg-kunde[open]')
    check('existing customer w/o login: login section collapsed', a.locator('#kunde-body .k-login').is_hidden())
    a.click('#kunde-body [data-close]'); a.wait_for_timeout(200)
    # 409 beim Speichern (Kundendaten inzwischen anderswo geändert): Meldung, Liste lädt neu und bleibt bedienbar
    a.locator('#view-kunden tr[data-kid]:has-text("Ohne Zugang")').click(); a.wait_for_selector('#dlg-kunde[open]')
    st_, r_ = A.call('kunde_save', {**base, 'rev': A.call('kunden')[1]['rev'], 'firma': 'Zwischendurch GmbH', 'nr': 'K-1009', 'angebote': [], 'login': None})
    assert st_ == 200, r_
    a.fill('#kunde-body [name=ort]', 'Lübeck'); a.click('#kunde-body [type=submit]'); a.wait_for_selector('#kunde-err:has-text("inzwischen an anderer Stelle")')
    a.click('#kunde-body [data-close]')
    if a.locator('#dlg-frage[open]').count():
        a.click('#fr-ja')
    a.wait_for_function("!document.querySelector('#dlg-kunde').open")
    n_err = len(errs)
    a.locator('#view-kunden tr[data-kid]:has-text("Gasthaus Muster")').click()
    try:
        a.wait_for_selector('#dlg-kunde[open]', timeout=4000); auf = True
    except Exception:
        auf = False
    check('nach 409: anderer Kunde lässt sich öffnen, Liste neu geladen, keine JS-Fehler', auf and a.locator('#view-kunden tr[data-kid]:has-text("Zwischendurch")').count() == 1
          and len(errs) == n_err, errs[n_err:])
    if auf:
        a.click('#kunde-body [data-close]'); a.wait_for_function("!document.querySelector('#dlg-kunde').open")
    # 409, weil eine zweite Sitzung DIESEN Kunden geändert hat: Fenster zeigt die neue Fassung, erneutes Speichern überschreibt sie nicht
    a.locator('#view-kunden tr[data-kid]:has-text("Ohne Zugang")').click(); a.wait_for_selector('#dlg-kunde[open]')
    st_, r_ = A.call('kunde_save', {'id': K2, 'rev': A.call('kunden')[1]['rev'], 'firma': 'Ohne Zugang KG', 'telefon': '040 222222'})
    assert st_ == 200, r_
    a.fill('#kunde-body [name=ort]', 'Kiel'); a.set_viewport_size({'width': 390, 'height': 844}); a.click('#kunde-body [type=submit]')
    try:   # Endzustand nach dem Neuladen abwarten (die Meldung des Servers erscheint schon vorher)
        a.wait_for_function("document.querySelector('#kunde-err').textContent.includes('neue Fassung')", timeout=8000)
    except Exception:
        pass
    check('409 nach fremder Änderung am selben Kunden: Hinweis, Fenster zeigt die neue Fassung (Telefon der zweiten Sitzung)',
          'neue Fassung' in a.text_content('#kunde-err') and a.input_value('#kunde-body [name=telefon]') == '040 222222'
          and a.input_value('#kunde-body [name=ort]') != 'Kiel', (a.text_content('#kunde-err'), a.input_value('#kunde-body [name=telefon]')))
    check('390 px: Hinweis zur neuen Fassung im sichtbaren Bereich', a.evaluate("(() => { const r = document.querySelector('#kunde-err').getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.bottom <= innerHeight; })()"))
    a.screenshot(path=SH + '/kunden-409-neue-fassung-390.png')
    a.set_viewport_size({'width': 1280, 'height': 900}); a.screenshot(path=SH + '/kunden-409-neue-fassung-1280.png')
    a.click('#kunde-body [type=submit]'); a.wait_for_function("!document.querySelector('#dlg-kunde').open")
    k2_ = next(x for x in A.call('kunden')[1]['customers'] if x['id'] == K2)
    check('erneutes Speichern behält die Telefonnummer der zweiten Sitzung', k2_['telefon'] == '040 222222', k2_.get('telefon'))
    # 409, weil der Kunde inzwischen gelöscht wurde: Fenster schließt mit Hinweis (kein leeres „Kunde anlegen“ mit alter ID)
    a.locator('#view-kunden tr[data-kid]:has-text("Zwischendurch")').click(); a.wait_for_selector('#dlg-kunde[open]')
    l_ = A.call('kunden')[1]
    st_, r_ = A.call('kunde_delete', {'id': next(x['id'] for x in l_['customers'] if x['firma'] == 'Zwischendurch GmbH'), 'rev': l_['rev']})
    assert st_ == 200, r_
    a.fill('#kunde-body [name=ort]', 'Kiel'); a.click('#kunde-body [type=submit]')
    try:
        a.wait_for_function("!document.querySelector('#dlg-kunde').open", timeout=8000)
    except Exception:
        pass
    check('409 nach Löschen des Kunden: Fenster geschlossen, Hinweis „gelöscht“', not a.evaluate("document.querySelector('#dlg-kunde').open")
          and 'gelöscht' in a.inner_text('#toast'), a.inner_text('#toast'))

    # Kunde im Browser
    cctx = br.new_context(viewport={'width': 1280, 'height': 900}); c = cctx.new_page(); cerr = []
    c.on('pageerror', lambda e: cerr.append(str(e)))
    c.goto(B + '/'); c.wait_for_selector('tr.row')
    check('public page: Kunden-Login button', c.is_visible('#btn-kunde-login'))
    c.click('#btn-kunde-login'); c.wait_for_selector('#dlg-kunde-login[open]')
    c.fill('#kl-form [name=username]', 'hotel.seeblick'); c.fill('#kl-form [name=password]', 'ganz-falsch-1'); c.click('#kl-form [type=submit]')
    c.wait_for_function("document.querySelector('#kl-err').textContent.length > 0")
    check('wrong password: message in dialog', 'nicht korrekt' in c.inner_text('#kl-err'))
    c.fill('#kl-form [name=password]', start_pw); c.click('#kl-form [type=submit]')
    c.wait_for_selector('#dlg-kunde-pw[open]')
    check('first login forces own password', c.inner_text('#kp-title') == 'Eigenes Passwort festlegen' and c.locator('#kp-close').is_hidden())
    c.keyboard.press('Escape'); c.wait_for_timeout(200)
    check('forced dialog cannot be dismissed', c.locator('#dlg-kunde-pw[open]').count() == 1)
    c.fill('#kp-form [name=current]', start_pw); c.fill('#kp-form [name=password]', 'Seeblick-Eigen-2026'); c.fill('#kp-form [name=password2]', 'Seeblick-Eigen-2027')
    c.click('#kp-form [type=submit]'); c.wait_for_timeout(200)
    check('mismatch detected', 'stimmen nicht' in c.inner_text('#kp-err'))
    c.fill('#kp-form [name=password2]', 'Seeblick-Eigen-2026'); c.click('#kp-form [type=submit]')
    c.wait_for_url(re.compile(r'angebot=handelshof-efs'), timeout=8000); c.wait_for_selector('tr.row')
    check('after password change: first assigned offer opens', 'angebot=handelshof-efs' in c.url, c.url)
    check('banner shows customer + switcher', 'Hotel Seeblick' in c.inner_text('#preview-banner') and c.locator('#preview-banner [data-kswitch]').count() == 2)
    check('title names the offer', 'Handelshof' in c.inner_text('#topbar h1'), c.inner_text('#topbar h1'))
    c.screenshot(path=SH + '/kunden-angebot.png')
    c.click('#preview-banner [data-kswitch=bela]'); c.wait_for_url(re.compile(r'angebot=bela')); c.wait_for_selector('tr.row')
    check('switch to second offer', 'Bela' in c.inner_text('#topbar h1'))
    c.goto(B + '/?angebot=edeka'); c.wait_for_selector('tr.row')
    check('not-assigned offer redirects to own offer', 'angebot=handelshof-efs' in c.url, c.url)
    c.goto(B + '/'); c.wait_for_selector('tr.row')
    check('public start page redirects logged-in customer to own offer', 'angebot=handelshof-efs' in c.url, c.url)
    c.click('#btn-kunde'); c.wait_for_selector('#menu-kunde:not([hidden])')
    check('customer menu: offers, password, logout', c.locator('#menu-kunde [data-kswitch]').count() == 2 and c.is_visible('#menu-kunde [data-kact=logout]'))
    c.click('#menu-kunde [data-kact=pw]'); c.wait_for_selector('#dlg-kunde-pw[open]')
    check('voluntary password dialog closable', c.inner_text('#kp-title') == 'Passwort ändern' and c.is_visible('#kp-close'))
    c.click('#kp-cancel'); c.wait_for_timeout(200)
    check('cancel closes', c.locator('#dlg-kunde-pw[open]').count() == 0)
    # Abmelden muss beim Server ankommen (Befund 03.11.2026): ohne Verbindung Hinweis und angemeldet bleiben …
    c.route('**/api/?action=kunde_logout*', lambda route: route.abort())
    c.click('#btn-kunde'); c.click('#menu-kunde [data-kact=logout]')
    c.wait_for_selector('#toast:has-text("Abmelden hat nicht geklappt")')
    check('Abmelden ohne Verbindung: Hinweis, Seite bleibt angemeldet', c.locator('#btn-kunde').count() == 1 and 'angebot=' in c.url, c.url)
    c.unroute('**/api/?action=kunde_logout*')
    # … und mit veraltetem Sicherheitsschlüssel (in einem anderen Tab neu angemeldet) wird er neu geholt
    zaehl = {'n': 0}
    def falscher_schluessel(route):
        zaehl['n'] += 1
        if zaehl['n'] == 1: route.continue_(headers={**route.request.headers, 'x-csrf-token': 'veraltet'})
        else: route.continue_()
    c.route('**/api/?action=kunde_logout*', falscher_schluessel)
    if not c.is_visible('#menu-kunde [data-kact=logout]'): c.click('#btn-kunde')
    c.click('#menu-kunde [data-kact=logout]')
    c.wait_for_selector('#btn-kunde-login'); c.wait_for_selector('tr.row')
    c.unroute('**/api/?action=kunde_logout*')
    check('Abmelden mit veraltetem Schlüssel: neu geholt, zweiter Versuch meldet ab', zaehl['n'] == 2, zaehl)
    check('logout returns to public Wochenangebot', 'angebot=' not in c.url and c.is_visible('#btn-kunde-login'), c.url)
    r = c.evaluate("async () => (await fetch('/api/?action=offer&angebot=bela')).status")
    check('after logout customer offer locked', r == 401)
    # Ohne Anmeldung: Kundenangebot zeigt Login
    c.goto(B + '/?angebot=bela'); c.wait_for_selector('#dlg-kunde-login[open]')
    check('locked page offers login, no rows', 'nur nach Anmeldung' in c.inner_text('#list') and c.locator('tr.row').count() == 0)
    c.fill('#kl-form [name=username]', 'hotel.seeblick'); c.fill('#kl-form [name=password]', 'Seeblick-Eigen-2026'); c.click('#kl-form [type=submit]')
    c.wait_for_selector('tr.row')
    check('login from locked page opens requested assigned offer', 'angebot=bela' in c.url and 'Bela' in c.inner_text('#topbar h1'), c.url)
    # Merkliste im Kundenkonto
    star = c.locator('tr.row .star').first; fkey = star.get_attribute('data-fav')
    star.click(); c.wait_for_timeout(700)
    check('star on customer offer', c.inner_text('#fav-count') == '1')
    c.click('#tab-fav'); c.wait_for_selector('#favbar:not([hidden])')
    check('favbar says stored in customer account', 'Kundenkonto' in c.inner_text('#favbar'), c.inner_text('#favbar'))
    c2ctx = br.new_context(viewport={'width': 1280, 'height': 900}); c2 = c2ctx.new_page(); c2.on('pageerror', lambda e: cerr.append(str(e)))
    c2.goto(B + '/'); c2.wait_for_selector('#btn-kunde-login')
    c2.click('#btn-kunde-login'); c2.fill('#kl-form [name=username]', 'hotel.seeblick'); c2.fill('#kl-form [name=password]', 'Seeblick-Eigen-2026'); c2.click('#kl-form [type=submit]')
    c2.wait_for_url(re.compile(r'angebot=handelshof-efs')); c2.wait_for_selector('tr.row')
    check('merkliste follows the customer to another device', c2.inner_text('#fav-count') == '1' and c2.get_attribute(f'tr.row .star[data-fav="{fkey}"]', 'aria-pressed') == 'true')
    c2.click('#btn-kunde'); c2.click('#menu-kunde [data-kact=logout]'); c2.wait_for_selector('#btn-kunde-login'); c2.wait_for_selector('tr.row')
    check('after logout the customer list is not left in the browser', c2.inner_text('#fav-count') == '0')
    # Browser-Merkliste wird beim ersten Anmelden übernommen
    c3 = c2ctx.new_page(); c3.goto(B + '/'); c3.wait_for_selector('tr.row')
    k3 = c3.locator('tr.row .star').nth(2).get_attribute('data-fav'); c3.locator('tr.row .star').nth(2).click(); c3.wait_for_timeout(100)
    r0 = A.call('kunden')[1]
    A.call('kunde_save', {**base, 'rev': r0['rev'], 'firma': 'Neu Merk', 'nr': 'K-NM', 'email': '', 'angebote': ['std'], 'login': {'username': 'neu.merk', 'password': 'Neu-Merk-Kennwort-7', 'mustChange': False, 'active': True}})
    c3.click('#btn-kunde-login'); c3.fill('#kl-form [name=username]', 'neu.merk'); c3.fill('#kl-form [name=password]', 'Neu-Merk-Kennwort-7'); c3.click('#kl-form [type=submit]')
    c3.wait_for_function("document.querySelector('#btn-kunde')"); c3.wait_for_selector('tr.row'); c3.wait_for_timeout(900)
    NM = Client('198.51.100.55'); NM.call('kunde_login', {'username': 'neu.merk', 'password': 'Neu-Merk-Kennwort-7'})
    check('first login takes over the browser list into the account', NM.call('kunde_merkliste')[1]['keys'] == [k3] and c3.inner_text('#fav-count') == '1')
    c3.click('#btn-kunde'); c3.click('#menu-kunde [data-kact=logout]'); c3.wait_for_selector('#btn-kunde-login')
    c3.goto(B + '/'); c3.wait_for_selector('#btn-kunde-login')
    check('übernommene Browser-Merkliste nach dem Abmelden fort (landet nicht im nächsten neuen Konto)', c3.inner_text('#fav-count') == '0'
          and c3.evaluate("Object.keys(localStorage).filter(k => k.endsWith('merkliste') && localStorage.getItem(k) !== '[]').length") == 0)
    c3.click('#btn-kunde-login'); c3.fill('#kl-form [name=username]', 'merk.test'); c3.fill('#kl-form [name=password]', 'Merk-Kennwort-31'); c3.click('#kl-form [type=submit]')
    c3.wait_for_function("document.querySelector('#btn-kunde')"); c3.wait_for_selector('tr.row'); c3.wait_for_timeout(900)
    check('existing account list wins over browser list', MT.call('kunde_merkliste')[1]['keys'] == ['nur-merk-test'] and c3.inner_text('#fav-count') == '0')
    # Wartung (GR-009): Kunden können sich trotzdem abmelden (Befund 03.11.2026 – vorher kein Knopf, Sitzung blieb bestehen)
    wctx = br.new_context(viewport={'width': 1280, 'height': 900}); w = wctx.new_page(); w.on('pageerror', lambda e: cerr.append(str(e)))
    w.goto(B + '/'); w.wait_for_selector('#btn-kunde-login'); w.click('#btn-kunde-login')
    w.fill('#kl-form [name=username]', 'merk.test'); w.fill('#kl-form [name=password]', 'Merk-Kennwort-31'); w.click('#kl-form [type=submit]')
    w.wait_for_selector('#btn-kunde')
    check('Wartung einschalten (Vorbereitung)', A.call('wartung_save', {'active': True, 'message': 'Kurze Pause'})[0] == 200)
    w.reload(); w.wait_for_selector('.k-wartung')
    check('Wartung: angemeldeter Kunde sieht „Abmelden“', w.locator('.k-wartung [data-wartung-logout]').count() == 1)
    w.screenshot(path=SH + '/kunden-wartung-abmelden.png')
    w.click('.k-wartung [data-wartung-logout]'); w.wait_for_function("!document.querySelector('.k-wartung [data-wartung-logout]')")
    st_ = w.evaluate("fetch('/api/?action=kunde_status').then(r => r.json())")
    check('… und ist danach abgemeldet (Server)', not st_.get('kunde'), st_)
    check('Wartung ausschalten', A.call('wartung_save', {'active': False})[0] == 200)
    wctx.close()
    # Touch-Geräte: 16 px in den Anmeldefeldern, sonst vergrößert Safari auf dem iPhone beim Antippen
    tctx = br.new_context(viewport={'width': 390, 'height': 800}, is_mobile=True, has_touch=True); t = tctx.new_page()
    t.goto(B + '/'); t.wait_for_selector('#btn-kunde-login'); t.click('#btn-kunde-login'); t.wait_for_selector('#dlg-kunde-login[open]')
    check('Login-Felder am Handy 16 px (kein Hineinzoomen)', t.evaluate("getComputedStyle(document.querySelector('#kl-form [name=username]')).fontSize") == '16px')
    t.screenshot(path=SH + '/kunden-login-handy.png')
    tctx.close()
    # Mobil
    m = cctx.new_page(); m.set_viewport_size({'width': 390, 'height': 800}); m.goto(B + '/?angebot=bela'); m.wait_for_selector('tr.row, .card')
    check('mobile: no horizontal scroll', m.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    m.screenshot(path=SH + '/kunden-mobil.png')
    check('no JS errors (admin)', not errs, errs[:3])
    check('no JS errors (customer)', not cerr, cerr[:3])
    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
