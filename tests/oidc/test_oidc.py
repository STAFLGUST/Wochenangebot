"""Anmeldung über Keycloak (Roadmap 7b, ADR-003, GR-108/GR-110) – Prüfungen gegen die Testumgebung aus umgebung.sh.

Prüft die Bedrohungen aus ADR-003 §1, soweit sie diese Stufe betreffen: Härtung von Keycloak (Verwaltung nicht öffentlich,
kein Passwort-Grant, PKCE, exakte Weiterleitungen), Pflicht zum zweiten Faktor, eigene Sitzung je Host (__Host-Cookies,
keine Domain-Cookies, Sitzung eines Hosts gilt nicht auf dem anderen), Single Sign-on, Rechte bleiben bei uns, Aktionen nur
auf ihrem Host (GR-109, HR, CRM, Marketing), keine
eigenen Anmeldeverfahren auf Keycloak-Hosts, untergeschobene Kopfzeilen, gesperrte und unbekannte Konten, Abmelden für
alle Anwendungen (Back-Channel-Logout).
"""
import base64
import calendar
import hashlib
import hmac
import http.cookiejar
import json
import os
import re
import ssl
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import TimeoutError as PwTimeout, sync_playwright

for _v in ('no_proxy', 'NO_PROXY'):   # Testhosts nie über einen Proxy
    os.environ[_v] = ','.join(x for x in (os.environ.get(_v), '.stafl.test') if x)
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
WORK = os.environ.get('OIDC_WORK') or os.path.join(REPO, 'tests', '.arbeit', 'oidc')
SH = os.environ.get('WA_SHOTS') or os.path.join(REPO, 'tests', '.ergebnisse')
os.makedirs(SH, exist_ok=True)
PORT = 8443
D, A, W, B, HR, CRM, MKT, L = (f'https://{h}.stafl.test:{PORT}' for h in ('dashboard', 'angebot', 'verwaltung', 'bestand', 'hr', 'crm', 'marketing', 'login'))
SIC = f'https://sicherheit.stafl.test:{PORT}'   # Modul Sicherheit (Stand 9, Freigabe des Inhabers 26.10.2026)
CTL = f'https://controlling.stafl.test:{PORT}'   # Modul Controlling (Stand 10, Freigabe des Inhabers 28.10.2026)
LG = f'https://leergut.stafl.test:{PORT}'   # Modul Leergut (Stand 11, Auftrag des Inhabers 29.10.2026)
RW = f'https://rewe.stafl.test:{PORT}'   # Modul REWE (Stand 12, Auftrag des Inhabers 30.10.2026)
QS = f'https://qs.stafl.test:{PORT}'   # Modul Qualitätssicherung (Stand 13, Auftrag des Inhabers 30.10.2026)
VS = f'https://versand.stafl.test:{PORT}'   # Modul Versand (Stand 18, Auftrag des Inhabers 13.11.2026)
CIM = f'https://container-import.stafl.test:{PORT}'   # Modul Container-Import (Stand 19, Entscheidung des Inhabers 18.11.2026)
HM = f'https://hausmeister.stafl.test:{PORT}'   # Modul Hausmeister (Stand 21, Auftrag des Inhabers 28.12.2026)
LEGACY = f'http://127.0.0.1:{os.environ.get("APACHE_PORT", "8280")}'
NZ = f'http://127.0.0.1:{os.environ.get("NOTZUGANG_PORT", "8290")}'   # Notzugang über einen SSH-Tunnel (ADR-007 Regel 6)
KC = f'http://127.0.0.1:{os.environ.get("KC_PORT", "8180")}'
CA = os.path.join(WORK, 'caddy', 'pki', 'authorities', 'local', 'root.crt')
GEHEIM = dict(z.strip().split('=', 1) for z in open(os.path.join(WORK, 'geheim.env')) if '=' in z)
PW_ALT = 'Sicheres-Passwort-1'   # Administrator der Testdaten (tests/fixtures/data-seed)
NUTZER = {'admin': ('Admin-Kennwort-CI-1', 'nur-fuer-tests-otp-admin'), 'erika': ('Erika-Kennwort-CI-1', 'nur-fuer-tests-otp-erika'),
          'fremd': ('Fremd-Kennwort-CI-1', 'nur-fuer-tests-otp-fremd'), 'neu': ('Neu-Kennwort-CI-1', None),
          'chef': ('Chef-Kennwort-CI-1', None)}
SVEN = {'eigen': 'Sven-Eigenes-Kennwort-1', 'zweit': 'Sven-Zweites-Kennwort-2', 'dritt': 'Sven-Drittes-Kennwort-3', 'neu_app': 'Bearbeiter-Zugang-7788', 'chef_app': 'Leitung-Zugang-7788', 'eva': 'Eva-Eigenes-Kennwort-1'}   # über die Konsole angelegte Konten (nur Test)
POSTFACH = {'port': int(os.environ.get('OIDC_SMTP_PORT', '2526')), 'user': 'postfach@stafl.test', 'pass': 'Postfach-Test-' + str(os.getpid())}
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + ' '.join(str(i).split())[:300]) if i else ''), flush=True)


def totp_zaehler(geheim, zaehler):
    """Einmalcode wie Keycloak (HmacSHA1, 6 Stellen, 30 s; Schlüssel = Bytes des gespeicherten Geheimnisses)."""
    h = hmac.new(geheim.encode(), struct.pack('>Q', zaehler), hashlib.sha1).digest()
    o = h[-1] & 15
    return '%06d' % ((struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 1000000)


BENUTZT = {}   # Geheimnis → schon eingegebene Zeitschritte (Keycloak lässt jeden Code nur einmal zu: otpPolicyCodeReusable=false)


def totp(geheim, versatz=0):
    """Noch nie eingegebener, gültiger Einmalcode (aktueller oder nächster Zeitschritt; Keycloak lässt ±1 Schritt zu).
    Sind beide schon verbraucht, wird bis zum nächsten Zeitschritt gewartet (Zustand der Uhr, keine feste Wartezeit).
    So entstehen keine Fehlversuche, die der Brute-Force-Schutz als schnelle Wiederholung werten würde. „versatz“
    bleibt aus älteren Aufrufen erhalten und ist nur noch ein Mindestabstand."""
    benutzt = BENUTZT.setdefault(geheim, set())
    while True:
        jetzt = int(time.time() // 30)
        frei = [z for z in (jetzt + versatz, jetzt + 1) if z >= jetzt and z <= jetzt + 1 and z not in benutzt]
        if frei:
            benutzt.add(frei[0])
            return totp_zaehler(geheim, frei[0])
        while int(time.time() // 30) == jetzt:
            time.sleep(0.2)


TLS = ssl.create_default_context(cafile=CA)
# Seitenaufruf wie ein Browser (mod_auth_openidc leitet nur Seitenaufrufe zur Anmeldung weiter, sonst 401)
SEITE = {'Accept': 'text/html', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'}


class OhneWeiterleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def anfrage(url, method='GET', daten=None, kopf=None, folgen=False, jar=None):
    h = [urllib.request.HTTPSHandler(context=TLS)]
    if not folgen: h.append(OhneWeiterleitung())
    if jar is not None: h.append(urllib.request.HTTPCookieProcessor(jar))
    op = urllib.request.build_opener(*h)
    req = urllib.request.Request(url, data=daten, method=method, headers=kopf or {})
    try:
        r = op.open(req, timeout=30)
    except urllib.error.HTTPError as e:
        r = e
    text = r.read().decode('utf-8', 'replace')
    return r.code, r.headers, text


class Legacy:
    """Bisheriger Zugang (wie heute angebot-stafl.de) – nur zur Vorbereitung der Mitarbeiterkonten."""
    def __init__(self):
        self.jar = http.cookiejar.CookieJar(); self.csrf = ''

    def call(self, action, data=None, _erneut=True):
        h = {'Host': 'legacy.stafl.test', 'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf, 'X-Forwarded-For': '198.51.100.9'}
        code, _, text = anfrage(LEGACY + '/api/?action=' + action, 'POST' if data is not None else 'GET',
                                None if data is None else json.dumps(data).encode(), h, jar=self.jar)
        try: j = json.loads(text)
        except ValueError: j = {}
        if j.get('csrf'): self.csrf = j['csrf']
        if action == 'login' and code == 200 and data:
            self.pw = data.get('password')
        # Vorbereitung über den bisherigen Zugang: Bestätigung (5 Minuten seit der Anmeldung) in langsamen Umgebungen
        # abgelaufen → einmal mit dem Passwort bestätigen und wiederholen (Prüfungen der Bestätigung selbst laufen über Keycloak)
        if _erneut and code == 403 and j.get('code') == 'confirmation_required' and getattr(self, 'pw', None):
            if self.call('reauth', {'password': self.pw}, False)[0] == 200:
                return self.call(action, data, False)
        return code, j


def protokoll_roh():
    """Einträge des Protokolls (Dateispeicher der Testumgebung, aktueller Monat)."""
    pfad = os.path.join(WORK, 'app', 'data', 'protokoll', time.strftime('%Y-%m', time.gmtime()) + '.php')
    if not os.path.exists(pfad):
        return []
    roh = open(pfad, encoding='utf-8').read()
    return json.loads(roh[roh.index('?>') + 2:].strip()) if '?>' in roh else json.loads(roh)


def nutzer_roh():
    with open(os.path.join(WORK, 'app', 'data', 'nutzer.php'), encoding='utf-8') as f:
        roh = f.read()
    return {u['username']: u for u in json.loads(roh[roh.index('?>') + 2:].strip())['users']}


# ── Vorbereitung: Mitarbeiterkonten im bisherigen Eingabebereich (gleiche Benutzernamen wie in Keycloak) ──
V = Legacy()
check('Vorbereitung: Administrator der Testdaten angemeldet (bisheriger Zugang)', V.call('login', {'username': 'admin', 'password': PW_ALT})[0] == 200)
V.call('user_save', {'id': '', 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
if not nutzer_roh()['erika'].get('active'):   # Wiederholung ohne Neustart der Umgebung
    V.call('user_save', {'id': nutzer_roh()['erika']['id'], 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True})
check('Vorbereitung: Bearbeiterin erika angelegt und aktiv', nutzer_roh()['erika'].get('active') is True)
V.call('user_save', {'id': '', 'name': 'Sven Start', 'username': 'Sven.Start', 'role': 'editor', 'active': True, 'password': 'Start-Zugang-77', 'mustChange': False})
check('Vorbereitung: Mitarbeiterkonto für ein später über die Konsole angelegtes Keycloak-Konto', 'sven.start' in nutzer_roh())
V.call('user_save', {'id': '', 'name': 'Neu Ohne Zweitfaktor', 'username': 'neu', 'role': 'editor', 'active': True, 'password': SVEN['neu_app'], 'mustChange': False})
V.call('user_save', {'id': '', 'name': 'Chef Administrator', 'username': 'chef', 'role': 'admin', 'active': True, 'password': SVEN['chef_app'], 'mustChange': False})
check('Vorbereitung: Bearbeiter „neu“ und Administrator „chef“ (beide ohne zweiten Faktor)', {'neu', 'chef'} <= set(nutzer_roh()))
V.call('user_save', {'id': '', 'name': 'Eva Einladung', 'username': 'eva.einladung', 'role': 'editor', 'active': True, 'password': 'Eva-Zugang-7788', 'mustChange': False})
check('Vorbereitung: Mitarbeiterkonto für eine Einladung per Mail', 'eva.einladung' in nutzer_roh())

# ── Härtung von Keycloak (ADR-003 §2) ──
code, _, text = anfrage(L + '/realms/mitarbeiter/.well-known/openid-configuration')
meta = json.loads(text) if code == 200 else {}
check('Realm „mitarbeiter“ über login.stafl.test erreichbar, Aussteller stimmt', meta.get('issuer') == L + '/realms/mitarbeiter', meta.get('issuer'))
for _p in ('/realms/mitarbeiter/account', '/realms/mitarbeiter/account/', '/realms/mitarbeiter/account/personal-info'):
    check(f'Kontokonsole von Keycloak gesperrt ({_p}): 404, E-Mail-Adresse dort nicht änderbar', anfrage(L + _p)[0] == 404, _p)
check('PKCE mit S256 angeboten', 'S256' in meta.get('code_challenge_methods_supported', []))
for pfad in ('/admin/', '/admin/master/console/', '/realms/master/.well-known/openid-configuration', '/realms/master/protocol/openid-connect/auth'):
    check(f'Verwaltung/Master-Realm nicht öffentlich: {pfad} → 404', anfrage(L + pfad)[0] == 404)
code, _, text = anfrage(meta.get('token_endpoint', L + '/x'), 'POST', urllib.parse.urlencode({
    'grant_type': 'password', 'client_id': 'dashboard', 'client_secret': GEHEIM['OIDC_SECRET_DASHBOARD'],
    'username': 'erika', 'password': NUTZER['erika'][0], 'scope': 'openid'}).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
check('Passwort-Grant (Anmeldung ohne Browser) abgelehnt', code in (400, 401) and 'access_token' not in text, (code, text[:120]))
code, kopf, _ = anfrage(meta.get('authorization_endpoint', L) + '?' + urllib.parse.urlencode({
    'client_id': 'dashboard', 'response_type': 'code', 'scope': 'openid', 'redirect_uri': 'https://angreifer.example/oidc/callback', 'state': 'x'}))
check('fremde Weiterleitungsadresse abgelehnt (exakte Adressen)', code == 400, code)
code, kopf, _ = anfrage(meta.get('authorization_endpoint', L) + '?' + urllib.parse.urlencode({
    'client_id': 'dashboard', 'response_type': 'code', 'scope': 'openid', 'redirect_uri': D + '/oidc/callback', 'state': 'x'}))
check('Anmeldung ohne PKCE abgelehnt', code in (302, 303, 400) and ('code_challenge' in (kopf.get('Location') or '') or code == 400 or 'error=' in (kopf.get('Location') or '')), (code, kopf.get('Location')))

# ── Prüfung vor der Anmeldeseite (Caddy forward_auth → Aktion anmeldung_pruefen auf dem Host login.*, apache.conf) ──
# Firewall, Länder- und IP-Sperre des Eingabebereichs gelten schon vor Keycloak. Hier über die IP-Freigabe nachgestellt
# (in dieser Umgebung kommt jede Anfrage von 127.0.0.1; Ländersperre und Firewall im Einzelnen: E2E-Gruppe anmeldeseite).
ZUGRIFF = os.path.join(WORK, 'apache', 'access.log')
_auth = meta.get('authorization_endpoint', L + '/realms/mitarbeiter/protocol/openid-connect/auth') + '?' + urllib.parse.urlencode({
    'client_id': 'dashboard', 'response_type': 'code', 'scope': 'openid', 'redirect_uri': D + '/oidc/callback', 'state': 'x',
    'code_challenge': 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM', 'code_challenge_method': 'S256'})
code, _, text = anfrage(_auth, kopf={**SEITE, 'Cookie': 'probe=nicht-weitergeben'})
_log = open(ZUGRIFF, encoding='utf-8', errors='replace').read() if os.path.exists(ZUGRIFF) else ''
check('Anmeldeseite: vorher geprüft (anmeldung_pruefen auf dem Host der Anmeldung), dann von Keycloak ausgeliefert',
      code == 200 and 'id="username"' in text and re.search(r'login\.stafl\.test:?\d* "GET /api/index\.php\?action=anmeldung_pruefen HTTP/1\.1" 200', _log), (code, _log[-300:]))
_sic = os.path.join(WORK, 'app', 'data', 'sicherheit.php')
_sic_vorher = open(_sic, encoding='utf-8').read() if os.path.exists(_sic) else None
_sic_wert = json.loads(_sic_vorher[_sic_vorher.index('?>') + 2:].strip()) if _sic_vorher else {}
try:
    with open(_sic, 'w', encoding='utf-8') as f:
        f.write('<?php http_response_code(404); exit; ?>\n' + json.dumps({**_sic_wert, 'ipEnabled': True, 'adminIps': ['198.51.100.0/24']}))
    code, _, text = anfrage(_auth, kopf=SEITE)
    check('IP-Freigabe ohne diese Adresse: Anmeldeseite gesperrt (403 mit Hinweis von Caddy, nichts von Keycloak)',
          code == 403 and 'nicht möglich' in text and 'id="username"' not in text, (code, text[:200]))
    code, _, text = anfrage(L + '/realms/mitarbeiter/.well-known/openid-configuration')
    check('… Abrufe der Anwendung selbst (Metadaten, Schlüssel, Token) bleiben frei', code == 200 and '"issuer"' in text, code)
    check('… Dateien der Anmeldeseite ebenso (nicht geprüft)', anfrage(L + '/resources/nicht-vorhanden.css')[0] != 403)
    # Notzugang über den SSH-Tunnel: dorthin kommt nur, wer sich am Server anmelden kann – die IP-Freigabe gilt dort nicht
    code, _, text = anfrage(NZ + '/api/?action=users')
    check('Notzugang (Tunnel): IP-Freigabe gilt dort nicht – ohne Anmeldung 401 statt 403', code == 401, (code, text[:160]))
    code, _, text = anfrage(LEGACY + '/api/?action=users', kopf={'Host': 'legacy.stafl.test'})
    check('… dieselbe Anfrage an einen anderen Host ohne Keycloak: 403 (Ausnahme nur für den Notzugang)', code == 403 and 'nicht freigegeben' in text, (code, text[:160]))
    code, _, text = anfrage(NZ + '/api/?action=users', kopf={'X-Forwarded-For': '203.0.113.7'})
    check('… über den Notzugang mit weitergereichter Besucheradresse (nicht der Tunnel): keine Ausnahme (403)', code == 403 and 'nicht freigegeben' in text, (code, text[:160]))
finally:
    if _sic_vorher is None:
        os.remove(_sic)
    else:
        with open(_sic, 'w', encoding='utf-8') as f:
            f.write(_sic_vorher)
check('… danach wieder frei', anfrage(_auth, kopf=SEITE)[0] == 200)

# Einstellungen aus der Verwaltungsschnittstelle (nur lokal auf 127.0.0.1, nie über Caddy)
code, _, text = anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
    'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung-ci', 'password': GEHEIM['KC_ADMIN_PASSWORD']}).encode(),
    {'Content-Type': 'application/x-www-form-urlencoded'})
tok = json.loads(text).get('access_token', '') if code == 200 else ''
check('Verwaltungszugang nur lokal (Testvorbereitung)', bool(tok), (code, text[:100]))
_, _, text = anfrage(KC + '/admin/realms/mitarbeiter', kopf={'Authorization': 'Bearer ' + tok})
realm = json.loads(text) if text.startswith('{') else {}
check('Realm: Brute-Force-Schutz an, keine Selbstregistrierung, kein Passwort-Zurücksetzen per E-Mail (bis konten.sh passwort-vergessen an – wie im Betrieb)',
      realm.get('bruteForceProtected') is True and realm.get('registrationAllowed') is False and realm.get('resetPasswordAllowed') is False, realm.get('bruteForceProtected'))
check('Realm: nur HTTPS, Anmeldesitzung 4 Std. Leerlauf / 10 Std. höchstens',
      realm.get('sslRequired') == 'all' and realm.get('ssoSessionIdleTimeout') == 14400 and realm.get('ssoSessionMaxLifespan') == 36000)
_, _, text = anfrage(KC + '/admin/realms/mitarbeiter/clients', kopf={'Authorization': 'Bearer ' + tok})
clients = {c['clientId']: c for c in (json.loads(text) if text.startswith('[') else [])}
for cid in ('dashboard', 'angebot', 'verwaltung', 'bestand', 'hr', 'crm', 'marketing', 'sicherheit', 'controlling', 'leergut', 'rewe', 'qs', 'versand', 'containerimport', 'hausmeister'):
    c = clients.get(cid, {})
    check(f'Client {cid}: vertraulich, nur Code-Ablauf, PKCE S256, exakte Weiterleitung, kein CORS',
          c.get('publicClient') is False and c.get('directAccessGrantsEnabled') is False and c.get('implicitFlowEnabled') is False
          and c.get('serviceAccountsEnabled') is False and c.get('attributes', {}).get('pkce.code.challenge.method') == 'S256'
          and all('*' not in u for u in c.get('redirectUris', ['*'])) and c.get('webOrigins') == [], c.get('redirectUris'))
    # Host = Name des Clients – außer beim Container-Import (Adresse mit Bindestrich, Client ohne: der Name steht in OIDC_SECRET_…)
    _host = {'containerimport': 'container-import'}.get(cid, cid)
    check(f'Client {cid}: Back-Channel-Logout eingerichtet (eigener Host)', c.get('attributes', {}).get('backchannel.logout.url', '') == f'https://{_host}.stafl.test:{PORT}/oidc/callback?logout=backchannel',
          c.get('attributes', {}).get('backchannel.logout.url'))
    check(f'Client {cid}: Standard nur Passwort (zweiter Faktor je Konto), Anmeldemethoden im Claim amr',
          c.get('attributes', {}).get('minimum.acr.value') == 'pwd' and any(m.get('protocolMapper') == 'oidc-amr-mapper' for m in c.get('protocolMappers', [])),
          (c.get('attributes', {}).get('minimum.acr.value'), [m.get('protocolMapper') for m in c.get('protocolMappers', [])]))
check('Realm: eigener Anmeldeablauf mit Stufen (Passwort, zweiter Faktor)', realm.get('browserFlow') == 'mitarbeiter-browser', realm.get('browserFlow'))
_log = open(os.path.join(WORK, 'realm-aktualisieren.log'), encoding='utf-8').read()
check('Realm auf aktuellem Stand (realm-aktualisieren beim Start, Protokoll)', 'Realm aktuell (Stand 21' in _log, _log[-300:])
# Stand 15: Passwortregeln aus der Anwendung – beim Start ist sie hier nicht über APP_PHP erreichbar: Hinweis, nichts geändert, kein Abbruch
check('Stand 15: ohne lesbare Anwendung Hinweis statt Abbruch, Passwortregeln unverändert',
      'Einstellungen der Anwendung nicht lesbar' in _log and 'konten.sh richtlinien' in _log and realm.get('failureFactor') == 5, _log[-500:])
# Stand 14: kein Passwort-Grant – auch nicht über die Clients, die Keycloak selbst anlegt
check('Stand 14: kein Client des Realms erlaubt den Passwort-Grant', not [c['clientId'] for c in clients.values() if c.get('directAccessGrantsEnabled')],
      [c['clientId'] for c in clients.values() if c.get('directAccessGrantsEnabled')])
for _cid in ('admin-cli', 'dashboard'):
    code, _, text = anfrage(L + '/realms/mitarbeiter/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'password', 'client_id': _cid, 'username': 'gibt-es-nicht', 'password': 'falsch-falsch'}).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
    check(f'Token-Endpunkt über Caddy: Passwort-Grant mit {_cid} abgelehnt', code in (400, 401) and 'invalid_grant' not in text, (code, text[:120]))
check('Stand 3: Client „verwaltung“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige), Hinweis auf Neustart',
      'angelegt:  Client verwaltung' in _log and 'erzeugt:   OIDC_SECRET_VERWALTUNG in .env' in _log and 'erzeugt:   OIDC_CRYPTO_VERWALTUNG in .env' in _log
      and GEHEIM['OIDC_SECRET_VERWALTUNG'] not in _log and 'docker compose up -d app-mitarbeiter' in _log, _log[-400:])
check('Client „verwaltung“: Geheimnis aus .env übernommen (Code-Austausch funktioniert, siehe Anmeldung unten), kein Platzhalter',
      clients.get('verwaltung', {}).get('secret') not in (None, '@GEHEIM_VERWALTUNG@'))
check('Stand 4: Client „bestand“ nachträglich angelegt (Schleife über alle Clients der Realm-Datei), Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client bestand' in _log and 'erzeugt:   OIDC_SECRET_BESTAND in .env' in _log and 'erzeugt:   OIDC_CRYPTO_BESTAND in .env' in _log
      and GEHEIM['OIDC_SECRET_BESTAND'] not in _log and 'angelegt:  Client dashboard' not in _log and 'angelegt:  Client angebot' not in _log, _log[-500:])
check('Client „bestand“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('bestand', {}).get('secret') not in (None, '@GEHEIM_BESTAND@') and clients.get('bestand', {}).get('redirectUris') == [B + '/oidc/callback'])
check('Stand 5: Client „hr“ nachträglich angelegt (Schleife über die Clients der Realm-Datei), Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client hr' in _log and 'erzeugt:   OIDC_SECRET_HR in .env' in _log and 'erzeugt:   OIDC_CRYPTO_HR in .env' in _log
      and GEHEIM['OIDC_SECRET_HR'] not in _log, _log[-500:])
check('Client „hr“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('hr', {}).get('secret') not in (None, '@GEHEIM_HR@') and clients.get('hr', {}).get('redirectUris') == [HR + '/oidc/callback'])
check('Stand 6: Client „crm“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client crm' in _log and 'erzeugt:   OIDC_SECRET_CRM in .env' in _log and 'erzeugt:   OIDC_CRYPTO_CRM in .env' in _log
      and GEHEIM['OIDC_SECRET_CRM'] not in _log, _log[-500:])
check('Client „crm“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('crm', {}).get('secret') not in (None, '@GEHEIM_CRM@') and clients.get('crm', {}).get('redirectUris') == [CRM + '/oidc/callback'])
check('Stand 7: Client „marketing“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client marketing' in _log and 'erzeugt:   OIDC_SECRET_MARKETING in .env' in _log and 'erzeugt:   OIDC_CRYPTO_MARKETING in .env' in _log
      and GEHEIM['OIDC_SECRET_MARKETING'] not in _log, _log[-500:])
check('Client „marketing“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('marketing', {}).get('secret') not in (None, '@GEHEIM_MARKETING@') and clients.get('marketing', {}).get('redirectUris') == [MKT + '/oidc/callback'])
check('Stand 9: Client „sicherheit“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client sicherheit' in _log and 'erzeugt:   OIDC_SECRET_SICHERHEIT in .env' in _log and 'erzeugt:   OIDC_CRYPTO_SICHERHEIT in .env' in _log
      and GEHEIM['OIDC_SECRET_SICHERHEIT'] not in _log, _log[-500:])
check('Client „sicherheit“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('sicherheit', {}).get('secret') not in (None, '@GEHEIM_SICHERHEIT@') and clients.get('sicherheit', {}).get('redirectUris') == [SIC + '/oidc/callback'])
check('Stand 10: Client „controlling“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client controlling' in _log and 'erzeugt:   OIDC_SECRET_CONTROLLING in .env' in _log and 'erzeugt:   OIDC_CRYPTO_CONTROLLING in .env' in _log
      and GEHEIM['OIDC_SECRET_CONTROLLING'] not in _log, _log[-500:])
check('Client „controlling“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('controlling', {}).get('secret') not in (None, '@GEHEIM_CONTROLLING@') and clients.get('controlling', {}).get('redirectUris') == [CTL + '/oidc/callback'])
check('Stand 11: Client „leergut“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client leergut' in _log and 'erzeugt:   OIDC_SECRET_LEERGUT in .env' in _log and 'erzeugt:   OIDC_CRYPTO_LEERGUT in .env' in _log
      and GEHEIM['OIDC_SECRET_LEERGUT'] not in _log, _log[-500:])
check('Client „leergut“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('leergut', {}).get('secret') not in (None, '@GEHEIM_LEERGUT@') and clients.get('leergut', {}).get('redirectUris') == [LG + '/oidc/callback'])
check('Stand 12: Client „rewe“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client rewe' in _log and 'erzeugt:   OIDC_SECRET_REWE in .env' in _log and 'erzeugt:   OIDC_CRYPTO_REWE in .env' in _log
      and GEHEIM['OIDC_SECRET_REWE'] not in _log, _log[-500:])
check('Client „rewe“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('rewe', {}).get('secret') not in (None, '@GEHEIM_REWE@') and clients.get('rewe', {}).get('redirectUris') == [RW + '/oidc/callback'])
check('Stand 13: Client „qs“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client qs' in _log and 'erzeugt:   OIDC_SECRET_QS in .env' in _log and 'erzeugt:   OIDC_CRYPTO_QS in .env' in _log
      and GEHEIM['OIDC_SECRET_QS'] not in _log, _log[-500:])
check('Client „qs“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('qs', {}).get('secret') not in (None, '@GEHEIM_QS@') and clients.get('qs', {}).get('redirectUris') == [QS + '/oidc/callback'])
check('Stand 18: Client „versand“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client versand' in _log and 'erzeugt:   OIDC_SECRET_VERSAND in .env' in _log and 'erzeugt:   OIDC_CRYPTO_VERSAND in .env' in _log
      and GEHEIM['OIDC_SECRET_VERSAND'] not in _log, _log[-500:])
check('Client „versand“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('versand', {}).get('secret') not in (None, '@GEHEIM_VERSAND@') and clients.get('versand', {}).get('redirectUris') == [VS + '/oidc/callback'])
check('Stand 19: Client „containerimport“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client containerimport' in _log and 'erzeugt:   OIDC_SECRET_CONTAINERIMPORT in .env' in _log and 'erzeugt:   OIDC_CRYPTO_CONTAINERIMPORT in .env' in _log
      and GEHEIM['OIDC_SECRET_CONTAINERIMPORT'] not in _log, _log[-500:])
check('Client „containerimport“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('containerimport', {}).get('secret') not in (None, '@GEHEIM_CONTAINERIMPORT@') and clients.get('containerimport', {}).get('redirectUris') == [CIM + '/oidc/callback'])
check('Stand 21: Client „hausmeister“ nachträglich angelegt, Geheimnisse in .env erzeugt (ohne Anzeige)',
      'angelegt:  Client hausmeister' in _log and 'erzeugt:   OIDC_SECRET_HAUSMEISTER in .env' in _log and 'erzeugt:   OIDC_CRYPTO_HAUSMEISTER in .env' in _log
      and GEHEIM['OIDC_SECRET_HAUSMEISTER'] not in _log, _log[-500:])
check('Client „hausmeister“: Geheimnis aus .env übernommen, kein Platzhalter, Rücksprung nur auf den eigenen Host',
      clients.get('hausmeister', {}).get('secret') not in (None, '@GEHEIM_HAUSMEISTER@') and clients.get('hausmeister', {}).get('redirectUris') == [HM + '/oidc/callback'])
check('Stand 8: Client „konten“ (Mitarbeiterkonten aus der Verwaltung) nachträglich angelegt, nur Geheimnis (kein Sitzungsschlüssel), nicht angezeigt',
      'angelegt:  Client konten' in _log and 'erzeugt:   OIDC_SECRET_KONTEN in .env' in _log and 'OIDC_CRYPTO_KONTEN' not in _log
      and GEHEIM['OIDC_SECRET_KONTEN'] not in _log and 'gesetzt:   Recht view-users' in _log and 'manage-users' not in _log, _log[-600:])
# Stand 16 (ADR-007 Stufe 1b): ändern nur Konten der Gruppe anwendungskonten – beim Start ist die Anwendung nicht lesbar:
# Gruppe, Regel und Berechtigung angelegt, Abgleich mit Hinweis auf später (kein Abbruch), Gruppe noch leer
check('Stand 16: Gruppe anwendungskonten, Regel und Berechtigung angelegt; ohne lesbare Anwendung Hinweis auf gruppe-abgleichen',
      'angelegt:  Gruppe anwendungskonten' in _log and "angelegt:  Regel 'Dienstkonto der Anwendung (Client konten)'" in _log
      and "angelegt:  Berechtigung 'Anwendung verwaltet Mitarbeiterkonten (Gruppe anwendungskonten)'" in _log
      and 'konten.sh gruppe-abgleichen' in _log, _log[-900:])
check('Stand 16: feingranulare Verwaltungsrechte im Realm eingeschaltet', realm.get('adminPermissionsEnabled') is True, realm.get('adminPermissionsEnabled'))
_k = clients.get('konten', {})
check('Client „konten“: vertraulich, nur Service-Account (kein Anmeldeablauf, kein Passwort-Grant, keine Weiterleitungen), ohne Anmeldestufe',
      _k.get('publicClient') is False and _k.get('serviceAccountsEnabled') is True and _k.get('standardFlowEnabled') is False
      and _k.get('directAccessGrantsEnabled') is False and _k.get('implicitFlowEnabled') is False and not _k.get('redirectUris')
      and 'minimum.acr.value' not in _k.get('attributes', {}) and _k.get('secret') not in (None, '@GEHEIM_KONTEN@'), _k)
_ks = [x.get('name') for x in json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/clients/{_k.get('id')}/default-client-scopes", kopf={'Authorization': 'Bearer ' + tok})[2] or '[]')]
check('Stand 17: Client „konten“ mit Scope kc-admin-api (Verwaltungsschnittstelle ab Keycloak 26.8.2 nur mit diesem Scope)', 'kc-admin-api' in _ks, _ks)
_sa = json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/clients/{_k.get('id')}/service-account-user", kopf={'Authorization': 'Bearer ' + tok})[2])
_rm = clients.get('realm-management', {}).get('id')
_rollen = sorted(x['name'] for x in json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/users/{_sa.get('id')}/role-mappings/clients/{_rm}", kopf={'Authorization': 'Bearer ' + tok})[2]))
check('Service-Account „konten“: nur view-users und view-events (Ändern nur über die Gruppe; keine Realm-/Client-Verwaltung, kein impersonation)', _rollen == ['view-events', 'view-users'], _rollen)
_c, _, _t = anfrage(KC + '/realms/mitarbeiter/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
    'grant_type': 'client_credentials', 'client_id': 'konten', 'client_secret': GEHEIM['OIDC_SECRET_KONTEN']}).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
_kt = json.loads(_t).get('access_token', '') if _c == 200 else ''
check('Service-Account „konten“: Token per client_credentials', bool(_kt), (_c, _t[:120]))
check('… darf keine Realm-Einstellungen ändern und keine Clients lesen (403)',
      anfrage(KC + '/admin/realms/mitarbeiter', 'PUT', b'{"registrationAllowed":true}', {'Authorization': 'Bearer ' + _kt, 'Content-Type': 'application/json'})[0] == 403
      and anfrage(KC + '/admin/realms/mitarbeiter/clients', kopf={'Authorization': 'Bearer ' + _kt})[0] == 403
      and anfrage(KC + '/admin/realms/master/users', kopf={'Authorization': 'Bearer ' + _kt})[0] in (401, 403))
_c, _, _t = anfrage(KC + '/realms/mitarbeiter/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
    'grant_type': 'password', 'client_id': 'konten', 'client_secret': GEHEIM['OIDC_SECRET_KONTEN'], 'username': 'erika', 'password': NUTZER['erika'][0]}).encode(),
    {'Content-Type': 'application/x-www-form-urlencoded'})
check('… kein Passwort-Grant (Anmeldung im Namen von Mitarbeitern unmöglich)', _c in (400, 401) and 'access_token' not in _t, (_c, _t[:120]))
# Stand 16: was der Client „konten“ außerhalb der Gruppe darf – nichts ändern, nur lesen; Konten nur in der Gruppe anlegen
_KA = KC + '/admin/realms/mitarbeiter'
def _frisch(daten):   # frisches Token (Verwaltungs-Tokens gelten nur kurz)
    _c, _, _t = anfrage(daten[0], 'POST', urllib.parse.urlencode(daten[1]).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
    return json.loads(_t).get('access_token', '') if _c == 200 else ''
_kt = _frisch((KC + '/realms/mitarbeiter/protocol/openid-connect/token', {'grant_type': 'client_credentials', 'client_id': 'konten', 'client_secret': GEHEIM['OIDC_SECRET_KONTEN']}))
_at = _frisch((KC + '/realms/master/protocol/openid-connect/token', {'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung-ci', 'password': GEHEIM['KC_ADMIN_PASSWORD']}))
def _kh(json_=False):
    return {'Authorization': 'Bearer ' + _kt, **({'Content-Type': 'application/json'} if json_ else {})}
def _uid(n):
    _j = json.loads(anfrage(f'{_KA}/users?exact=true&username={n}', kopf={'Authorization': 'Bearer ' + _at})[2] or '[]')
    return _j[0]['id'] if _j else ''
_gid = json.loads(anfrage(f'{_KA}/group-by-path/anwendungskonten', kopf={'Authorization': 'Bearer ' + _at})[2] or '{}').get('id', '')
_admin_kc = _uid('admin')
_rm_roll = json.loads(anfrage(f"{_KA}/clients/{_rm}/roles/realm-admin", kopf={'Authorization': 'Bearer ' + _at})[2] or '{}')
check('Stand 16: „konten“ liest Konten (Administrator: access.manage = false)', _admin_kc != '' and json.loads(
      anfrage(f'{_KA}/users/{_admin_kc}', kopf=_kh())[2] or '{}').get('access', {}).get('manage') is False)
check('… darf Konten außerhalb der Gruppe nicht ändern: Passwort, Daten, Abmelden, Löschen, Mail (403)', all(c == 403 for c in (
      anfrage(f'{_KA}/users/{_admin_kc}/reset-password', 'PUT', json.dumps({'type': 'password', 'value': 'Fremd-Gesetzt-Kennwort-9', 'temporary': True}).encode(), _kh(json_=True))[0],
      anfrage(f'{_KA}/users/{_admin_kc}', 'PUT', b'{"email":"x@stafl.test"}', _kh(json_=True))[0],
      anfrage(f'{_KA}/users/{_admin_kc}/logout', 'POST', b'', _kh())[0],
      anfrage(f'{_KA}/users/{_admin_kc}', 'DELETE', None, _kh())[0],
      anfrage(f'{_KA}/users/{_admin_kc}/execute-actions-email', 'PUT', b'["UPDATE_PASSWORD"]', _kh(json_=True))[0])))
check('… darf niemanden in die Gruppe aufnehmen und keine Rollen vergeben (403)', _gid != '' and all(c == 403 for c in (
      anfrage(f'{_KA}/users/{_admin_kc}/groups/{_gid}', 'PUT', b'', _kh())[0],
      anfrage(f'{_KA}/groups/{_gid}/role-mappings/clients/{_rm}', 'POST', json.dumps([_rm_roll]).encode(), _kh(json_=True))[0],
      anfrage(f'{_KA}/groups', 'POST', b'{"name":"andere"}', _kh(json_=True))[0])))
check('… legt kein Konto außerhalb der Gruppe an (403)',
      anfrage(f'{_KA}/users', 'POST', b'{"username":"probe-ohne-gruppe","enabled":true}', _kh(json_=True))[0] == 403 and _uid('probe-ohne-gruppe') == '')
_c, _, _t = anfrage(f'{_KA}/users', 'POST', b'{"username":"probe-in-gruppe","enabled":true,"groups":["/anwendungskonten"]}', _kh(json_=True))
_pid = _uid('probe-in-gruppe')
_mit = [g.get('path') for g in json.loads(anfrage(f'{_KA}/users/{_pid}/groups', kopf={'Authorization': 'Bearer ' + _at})[2] or '[]')] if _pid else []
check('… legt Konten nur in der Gruppe an, ändert sie, vergibt aber keine Verwaltungsrolle und entfernt sie nicht aus der Gruppe',
      _c == 201 and _mit == ['/anwendungskonten']
      and anfrage(f'{_KA}/users/{_pid}', 'PUT', b'{"firstName":"Probe"}', _kh(json_=True))[0] == 204
      and anfrage(f'{_KA}/users/{_pid}/role-mappings/clients/{_rm}', 'POST', json.dumps([_rm_roll]).encode(), _kh(json_=True))[0] == 403
      and anfrage(f'{_KA}/users/{_pid}/groups/{_gid}', 'DELETE', None, _kh())[0] == 403, (_c, _mit))
check('… und löscht nur Konten der Gruppe', anfrage(f'{_KA}/users/{_pid}', 'DELETE', None, _kh())[0] == 204 and _uid('probe-in-gruppe') == '')


def kc_token():
    _, _, t = anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung-ci', 'password': GEHEIM['KC_ADMIN_PASSWORD']}).encode(),
        {'Content-Type': 'application/x-www-form-urlencoded'})
    return json.loads(t)['access_token']


_env = os.path.join(WORK, 'installation', '.env')
_vorher = open(_env, encoding='utf-8').read()
# Zustand wie im Betrieb nachstellen: nur die Passwort-Abfrage meldet ihre Anmeldemethode (amr), Einmalcode und Passkey
# nicht – so hatte „… | while read“ mit docker compose exec den Realm hinterlassen (doppelte Code-Abfrage)
def _ablauf():
    return json.loads(anfrage(KC + '/admin/realms/mitarbeiter/authentication/flows/mitarbeiter-browser/executions', kopf={'Authorization': 'Bearer ' + kc_token()})[2])
_geloescht = 0
for _e in _ablauf():
    if _e.get('providerId') in ('auth-otp-form', 'webauthn-authenticator') and _e.get('authenticationConfig'):
        _geloescht += anfrage(f"{KC}/admin/realms/mitarbeiter/authentication/config/{_e['authenticationConfig']}", 'DELETE', None,
                              {'Authorization': 'Bearer ' + kc_token()})[0] == 204
_vorher_amr = [e['providerId'] for e in _ablauf() if e.get('providerId') in ('auth-otp-form', 'webauthn-authenticator') and not e.get('authenticationConfig')]
check('Vorbereitung: Einmalcode und Passkey ohne gemeldete Anmeldemethode (Zustand im Betrieb)', _geloescht == 4 and len(_vorher_amr) == 4, (_geloescht, _vorher_amr))
_r = subprocess.run(['sh', 'deploy/anmeldung/konten.sh', 'realm-aktualisieren'], cwd=os.path.join(WORK, 'installation'), capture_output=True, text=True,
                    # Ausgabe stückweise wie über docker compose exec (im Betrieb gab es sonst falsche „Abbruch“-Meldungen)
                    env=dict(os.environ, KCADM=f"sh {os.path.join(REPO, 'tests', 'oidc', 'kcadm-stueckweise.sh')} env -u JAVA_TOOL_OPTIONS -u https_proxy -u HTTPS_PROXY {next(d for d in (os.path.join(WORK, x) for x in os.listdir(WORK)) if os.path.isfile(os.path.join(d, 'bin', 'kcadm.sh')))}/bin/kcadm.sh",
                             KC_SERVER=KC, KC_ADMIN_USER_TEST='verwaltung-ci', KC_ADMIN_PASSWORD_TEST=GEHEIM['KC_ADMIN_PASSWORD'],
                             KC_REALM_DATEI=os.path.join(REPO, 'tests', 'oidc', 'realm-mitarbeiter.json')))
check('realm-aktualisieren ein zweites Mal: nichts neu angelegt, .env unverändert',
      _r.returncode == 0 and 'angelegt:' not in _r.stdout and 'erzeugt:' not in _r.stdout and open(_env, encoding='utf-8').read() == _vorher, (_r.returncode, _r.stdout[-300:], _r.stderr[-300:]))
_amr = {}
for _e in _ablauf():
    if _e.get('providerId') in ('auth-username-password-form', 'auth-otp-form', 'webauthn-authenticator') and _e.get('authenticationConfig'):
        _c = json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/authentication/config/{_e['authenticationConfig']}", kopf={'Authorization': 'Bearer ' + kc_token()})[2])
        _amr.setdefault(_e['providerId'], []).append(_c['config'].get('default.reference.value'))
check('realm-aktualisieren (Eingabe wie docker compose exec mitgelesen): Anmeldemethode für ALLE Einmalcode- und Passkey-Abfragen nachgetragen',
      _amr.get('auth-otp-form') == ['otp', 'otp'] and _amr.get('webauthn-authenticator') == ['hwk', 'hwk'] and _amr.get('auth-username-password-form') == ['pwd']
      and _r.stdout.count("gesetzt:   amr 'otp'") == 2 and _r.stdout.count("gesetzt:   amr 'hwk'") == 2, (_amr, _r.stdout[-400:]))
check('realm-aktualisieren mit stückweiser Ausgabe (wie docker compose exec): keine Abbruch-Meldung', 'Abbruch' not in _r.stderr, _r.stderr[-300:])

# ── Anmeldeseite im Plattform-Design (Theme „stafl“ aus deploy/anmeldung/theme, konten.sh design-setzen) ──
THEME = os.path.join(REPO, 'deploy', 'anmeldung', 'theme', 'stafl', 'login')
_dlog = open(os.path.join(WORK, 'design-setzen.log'), encoding='utf-8').read()
check("Design: beim Start mit konten.sh design-setzen gesetzt (Realm ohne Design wie im Betrieb)", "gesetzt:   Anmeldeseite im Design 'stafl'" in _dlog, _dlog)
check("Design der E-Mails: beim Start ebenfalls gesetzt (emailTheme)", "gesetzt:   E-Mails im Design 'stafl'" in _dlog, _dlog)


def design_setzen(*args):
    return subprocess.run(['sh', 'deploy/anmeldung/konten.sh', 'design-setzen', *args], cwd=os.path.join(WORK, 'installation'), capture_output=True, text=True,
                          env=dict(os.environ, KCADM=f"sh {os.path.join(REPO, 'tests', 'oidc', 'kcadm-stueckweise.sh')} env -u JAVA_TOOL_OPTIONS -u https_proxy -u HTTPS_PROXY {next(d for d in (os.path.join(WORK, x) for x in os.listdir(WORK)) if os.path.isfile(os.path.join(d, 'bin', 'kcadm.sh')))}/bin/kcadm.sh",
                                   KC_SERVER=KC, KC_ADMIN_USER_TEST='verwaltung-ci', KC_ADMIN_PASSWORD_TEST=GEHEIM['KC_ADMIN_PASSWORD']), timeout=300)


def realm_jetzt():   # eigenes Token je Abfrage (Token der Verwaltung gelten nur kurz)
    t = json.loads(anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung-ci', 'password': GEHEIM['KC_ADMIN_PASSWORD']}).encode(),
        {'Content-Type': 'application/x-www-form-urlencoded'})[2])['access_token']
    return json.loads(anfrage(KC + '/admin/realms/mitarbeiter', kopf={'Authorization': 'Bearer ' + t})[2])


def anmeldeseite():
    """Anmeldeseite von Keycloak wie ein Browser (Weiterleitung vom Dashboard)."""
    _, kopf, _ = anfrage(D + '/dashboard/', kopf=SEITE)
    jar = http.cookiejar.CookieJar()
    return anfrage(kopf.get('Location') or L, jar=jar)


_vorher = realm_jetzt()
_r = design_setzen()
check('design-setzen ein zweites Mal: unverändert (idempotent), auch mit stückweiser Ausgabe', _r.returncode == 0 and 'unverändert: Anmeldeseite' in _r.stdout and 'unverändert: E-Mails' in _r.stdout and 'Abbruch' not in _r.stderr,
      (_r.returncode, _r.stdout, _r.stderr[-300:]))
_r = design_setzen('standard')
_std = realm_jetzt()
code, _, text = anmeldeseite()
check('Rückfall: design-setzen standard → mitgeliefertes Design von Keycloak (Anmeldeseite und E-Mails)', _r.returncode == 0 and 'gesetzt:' in _r.stdout and _std.get('loginTheme') in (None, '', 'keycloak.v2')
      and _std.get('emailTheme') in (None, '', 'keycloak')
      and code == 200 and '/login/stafl/' not in text and '/login/keycloak.v2/' in text, (_r.stdout, _r.stderr[-200:], _std.get('loginTheme')))
_r = design_setzen()
_r2 = design_setzen()
_nachher = realm_jetzt()
check('design-setzen danach: wieder gesetzt, zweiter Lauf unverändert', _r.returncode == 0 and 'gesetzt:' in _r.stdout and _r2.returncode == 0 and 'unverändert' in _r2.stdout
      and _nachher.get('loginTheme') == 'stafl' and _nachher.get('emailTheme') == 'stafl', (_r.stdout, _r2.stdout, _nachher.get('loginTheme'), _nachher.get('emailTheme')))
check('design-setzen ändert nur das Design (Brute-Force-Schutz, Einmalcode-Richtlinie, Abläufe, Sitzungen unverändert)',
      {k: v for k, v in _vorher.items() if k not in ('loginTheme', 'emailTheme')} == {k: v for k, v in _nachher.items() if k not in ('loginTheme', 'emailTheme')},
      sorted(k for k in set(_vorher) | set(_nachher) if k not in ('loginTheme', 'emailTheme') and _vorher.get(k) != _nachher.get(k)))
_r = design_setzen('irgendwas')
check('design-setzen mit unbekanntem Wert abgelehnt', _r.returncode == 1 and 'Aufruf' in _r.stderr, (_r.returncode, _r.stderr[-200:]))
code, _, text = anmeldeseite()
_css = re.search(r'href="(/resources/[^"]+/login/stafl/css/stafl\.css)"', text)
check('Anmeldeseite liefert das STAFL-Stylesheet und das Skript für den Einmalcode, Sprache Deutsch',
      code == 200 and bool(_css) and re.search(r'src="/resources/[^"]+/login/stafl/js/stafl-otp\.js"', text) and 'lang="de"' in text
      and 'class="stafl-sr"' in text and '>Plattform<' not in text and 'Anmelden' in text, text[:300])
code, kopf, css = anfrage(L + _css.group(1)) if _css else (0, {}, '')
check('Stylesheet: Gestaltung C2 (Grund, Bordeaux hell und dunkel, Schrift Geist, kein Glas, keine Farbflächen)',
      code == 200 and all(x in css for x in ('#f6f4f1', '#121011', '#8c1d2c', '#b23a4b', '"Geist"', 'prefers-color-scheme: dark', 'border-radius: 16px'))
      and 'backdrop-filter' not in css and 'blur(' not in css and 'radial-gradient' not in css, code)


def _r_werte(text, dunkel):
    # --r-* einer Stylesheet-Datei: hell aus dem ersten :root, dunkel aus dem Block für prefers-color-scheme: dark
    teile = re.split(r'@media[^{]*prefers-color-scheme: dark[^{]*\{', text, maxsplit=1)
    block = teile[1].split('}', 1)[0] if dunkel and len(teile) > 1 else text.split(':root {', 1)[1].split('}', 1)[0]
    return {m.group(1): ' '.join(m.group(2).split()) for m in re.finditer(r'(--r-[a-z0-9-]+):\s*([^;]+);', block)}


_rahmen = open(os.path.join(REPO, 'app', 'assets', 'rahmen.css'), encoding='utf-8').read()
_theme = open(os.path.join(THEME, 'resources', 'css', 'stafl.css'), encoding='utf-8').read()
for _dunkel in (False, True):
    _soll, _ist = _r_werte(_rahmen, _dunkel), _r_werte(_theme, _dunkel)
    _abw = {k: (v, _soll.get(k)) for k, v in _ist.items() if _soll.get(k) != v}
    check(f'Stylesheet: Farben ({"dunkel" if _dunkel else "hell"}) gleich wie --r-* in app/assets/rahmen.css', len(_ist) >= 20 and not _abw, _abw or len(_ist))
check('Stylesheet: Browser fragen spätestens nach einer Stunde neu (Änderungen am Design kommen an)', 'max-age=3600' in (kopf.get('Cache-Control') or ''), kopf.get('Cache-Control'))
_res = _css.group(1).rsplit('/css/', 1)[0] if _css else ''
for _quelle, _ziel in (('app/assets/logo-standard-fleisch-kopf.png', '/img/logo-standard-fleisch-kopf.png'), ('app/assets/icons/favicon-32.png', '/img/favicon.ico'),
                       ('app/assets/fonts/geist-latin-wght-normal.woff2', '/fonts/geist-latin-wght-normal.woff2'),
                       ('app/assets/fonts/geist-latin-ext-wght-normal.woff2', '/fonts/geist-latin-ext-wght-normal.woff2'),
                       ('app/assets/fonts/geist-mono-latin-wght-normal.woff2', '/fonts/geist-mono-latin-wght-normal.woff2')):
    _req = urllib.request.Request(L + _res + _ziel)
    with urllib.request.urlopen(_req, context=TLS, timeout=30) as _antwort:
        _bild = _antwort.read()
    check(f'Logo, Symbol und Schrift der Anmeldeseite sind dieselbe Datei wie im Dashboard ({_quelle})', _bild == open(os.path.join(REPO, _quelle), 'rb').read() and len(_bild) > 500)
_kc_version = re.search(r'^KC_VERSION=(\S+)', open(os.path.join(REPO, 'tests', 'oidc', 'umgebung.sh'), encoding='utf-8').read(), re.M).group(1)
check('eigene Vorlagen beruhen auf der verwendeten Keycloak-Version (bei Updates mit der neuen Fassung vergleichen)',
      all(f'keycloak.v2 aus Keycloak {_kc_version}' in open(os.path.join(THEME, f), encoding='utf-8').read() for f in ('login-otp.ftl', 'login-config-totp.ftl'))
      and f'Keycloak {_kc_version}' in open(os.path.join(THEME, 'theme.properties'), encoding='utf-8').read(), _kc_version)

# ── Ohne Anmeldung ──
code, kopf, _ = anfrage(D + '/dashboard/', kopf=SEITE)
ziel = urllib.parse.urlparse(kopf.get('Location') or '')
q = urllib.parse.parse_qs(ziel.query)
check('Dashboard ohne Anmeldung → Weiterleitung zu Keycloak', code in (302, 303) and ziel.netloc == f'login.stafl.test:{PORT}', kopf.get('Location'))
check('… mit state, nonce und PKCE (S256)', q.get('state') and q.get('nonce') and q.get('code_challenge') and q.get('code_challenge_method') == ['S256'], q)
check('… an die eigene, registrierte Rücksprungadresse', q.get('redirect_uri') == [D + '/oidc/callback'], q.get('redirect_uri'))
code, kopf, text = anfrage(D + '/api/?action=status')
check('Schnittstelle ohne Anmeldung: 401 statt Weiterleitung', code == 401, code)
for k in ({'OIDC_CLAIM_sub': 'x', 'OIDC-CLAIM-sub': 'x', 'OIDC_CLAIM_preferred_username': 'admin'}, {'Remote-User': 'admin', 'X-Remote-User': 'admin'},
          {'X-Forwarded-User': 'admin', 'X-Auth-Request-User': 'admin'}):
    check(f'untergeschobene Kopfzeilen melden nicht an: {", ".join(k)}', anfrage(D + '/api/?action=status', kopf=k)[0] == 401)
check('abgemeldet-Seite und Stylesheets ohne Anmeldung erreichbar', anfrage(D + '/dashboard/abgemeldet.html')[0] == 200 and anfrage(D + '/assets/app.css')[0] == 200)
check('Lernen ohne Anmeldung: Seite → Keycloak, Schnittstelle 401', anfrage(D + '/module/lernen/', kopf=SEITE)[0] in (302, 303)
      and all(anfrage(D + '/api/?action=' + a)[0] == 401 for a in ('lernen_start', 'lernen_fortschritt')))
check('Mitarbeiter-Eingabe (angebot) ohne Anmeldung → Keycloak', anfrage(A + '/admin/', kopf=SEITE)[0] in (302, 303))
code, kopf, _ = anfrage(W + '/admin/', kopf=SEITE)
check('Verwaltung ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['verwaltung']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [W + '/oidc/callback'], kopf.get('Location'))
check('Verwaltung: Schnittstelle ohne Anmeldung 401', anfrage(W + '/api/?action=status')[0] == 401)
code, kopf, _ = anfrage(B + '/admin/', kopf=SEITE)
check('Bestand ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['bestand']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [B + '/oidc/callback'], kopf.get('Location'))
check('Bestand: Schnittstelle ohne Anmeldung 401', anfrage(B + '/api/?action=status')[0] == 401)
code, kopf, _ = anfrage(B + '/', kopf=SEITE)
check('Bestand: Startadresse führt in den Eingabebereich', code == 302 and (kopf.get('Location') or '').endswith('/admin/'), (code, kopf.get('Location')))
for pfad in ('/import/', '/import'):
    code, kopf, _ = anfrage(W + pfad, kopf=SEITE)
    check(f'Import-Adresse {pfad} (Verwaltungs-Host): Weiterleitung in die Importzentrale', code == 302 and (kopf.get('Location') or '').endswith('/admin/?ansicht=importe&nur=import'), (code, kopf.get('Location')))
code, kopf, _ = anfrage(B + '/import/', kopf=SEITE)
check('Import-Adresse nur auf dem Verwaltungs-Host (Bestand: keine Weiterleitung in die Importzentrale)', 'ansicht=importe' not in (kopf.get('Location') or ''), (code, kopf.get('Location')))
code, kopf, _ = anfrage(HR + '/module/hr/', kopf=SEITE)
check('HR ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['hr']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [HR + '/oidc/callback'], kopf.get('Location'))
check('HR: Schnittstelle ohne Anmeldung 401 (auch hr_start)', anfrage(HR + '/api/?action=status')[0] == 401 and anfrage(HR + '/api/?action=hr_start')[0] == 401)
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(HR + pfad, kopf=SEITE)
    check(f'HR {pfad}: Weiterleitung zur Urlaubsverwaltung (/module/hr/), kein Eingabebereich auf dem HR-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/hr/'), (code, kopf.get('Location')))
check('HR: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(HR + '/assets/app.css')[0] == 200 and anfrage(HR + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(CRM + '/module/crm/', kopf=SEITE)
check('CRM ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['crm']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [CRM + '/oidc/callback'], kopf.get('Location'))
check('CRM: Schnittstelle ohne Anmeldung 401 (auch crm_start), Postleitzahlen nur mit Anmeldung',
      anfrage(CRM + '/api/?action=status')[0] == 401 and anfrage(CRM + '/api/?action=crm_start')[0] == 401 and anfrage(CRM + '/module/crm/plz.json')[0] in (302, 303, 401))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(CRM + pfad, kopf=SEITE)
    check(f'CRM {pfad}: Weiterleitung zum CRM (/module/crm/), kein Eingabebereich auf dem CRM-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/crm/'), (code, kopf.get('Location')))
check('CRM: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(CRM + '/assets/app.css')[0] == 200 and anfrage(CRM + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(MKT + '/module/marketing/', kopf=SEITE)
check('Marketing ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['marketing']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [MKT + '/oidc/callback'], kopf.get('Location'))
check('Marketing: Schnittstelle ohne Anmeldung 401 (auch marketing_start)',
      anfrage(MKT + '/api/?action=status')[0] == 401 and anfrage(MKT + '/api/?action=marketing_start')[0] == 401)
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(MKT + pfad, kopf=SEITE)
    check(f'Marketing {pfad}: Weiterleitung zum Redaktionsplan (/module/marketing/), kein Eingabebereich auf dem Marketing-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/marketing/'), (code, kopf.get('Location')))
check('Marketing: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(MKT + '/assets/app.css')[0] == 200 and anfrage(MKT + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(SIC + '/module/sicherheit/', kopf=SEITE)
check('Sicherheit ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['sicherheit']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [SIC + '/oidc/callback'], kopf.get('Location'))
check('Sicherheit: Schnittstelle ohne Anmeldung 401 (auch sicherheit_lage, security_status)',
      all(anfrage(SIC + '/api/?action=' + a)[0] == 401 for a in ('status', 'sicherheit_lage', 'security_status')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(SIC + pfad, kopf=SEITE)
    check(f'Sicherheit {pfad}: Weiterleitung zur Sicherheitszentrale (/module/sicherheit/), kein Eingabebereich auf dem Sicherheits-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/sicherheit/'), (code, kopf.get('Location')))
code, kopf, _ = anfrage(CTL + '/module/controlling/', kopf=SEITE)
check('Controlling ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['controlling']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [CTL + '/oidc/callback'], kopf.get('Location'))
check('Controlling: Schnittstelle ohne Anmeldung 401 (auch controlling_start, controlling_umsatz)',
      all(anfrage(CTL + '/api/?action=' + a)[0] == 401 for a in ('status', 'controlling_start', 'controlling_umsatz')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(CTL + pfad, kopf=SEITE)
    check(f'Controlling {pfad}: Weiterleitung zum Controlling (/module/controlling/), kein Eingabebereich auf dem Controlling-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/controlling/'), (code, kopf.get('Location')))
check('Controlling: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(CTL + '/assets/app.css')[0] == 200 and anfrage(CTL + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(LG + '/module/leergut/', kopf=SEITE)
check('Leergut ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['leergut']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [LG + '/oidc/callback'], kopf.get('Location'))
check('Leergut: Schnittstelle ohne Anmeldung 401 (auch leergut_start, leergut_bilanz)',
      all(anfrage(LG + '/api/?action=' + a)[0] == 401 for a in ('status', 'leergut_start', 'leergut_bilanz')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(LG + pfad, kopf=SEITE)
    check(f'Leergut {pfad}: Weiterleitung zum Leergut (/module/leergut/), kein Eingabebereich auf dem Leergut-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/leergut/'), (code, kopf.get('Location')))
check('Leergut: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(LG + '/assets/app.css')[0] == 200 and anfrage(LG + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(RW + '/module/rewe/', kopf=SEITE)
check('REWE ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['rewe']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [RW + '/oidc/callback'], kopf.get('Location'))
check('REWE: Schnittstelle ohne Anmeldung 401 (auch rewe_start, rewe_woche)',
      all(anfrage(RW + '/api/?action=' + a)[0] == 401 for a in ('status', 'rewe_start', 'rewe_woche')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(RW + pfad, kopf=SEITE)
    check(f'REWE {pfad}: Weiterleitung zum REWE-Modul (/module/rewe/), kein Eingabebereich auf dem REWE-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/rewe/'), (code, kopf.get('Location')))
check('REWE: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(RW + '/assets/app.css')[0] == 200 and anfrage(RW + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(QS + '/module/qs/', kopf=SEITE)
check('Qualitätssicherung ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['qs']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [QS + '/oidc/callback'], kopf.get('Location'))
check('Qualitätssicherung: Schnittstelle ohne Anmeldung 401 (auch qs_start, qs_datei, qs_ablage_export)',
      all(anfrage(QS + '/api/?action=' + a)[0] == 401 for a in ('status', 'qs_start', 'qs_datei', 'qs_ablage_export')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(QS + pfad, kopf=SEITE)
    check(f'Qualitätssicherung {pfad}: Weiterleitung zum QM-System (/module/qs/), kein Eingabebereich auf dem QS-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/qs/'), (code, kopf.get('Location')))
check('Qualitätssicherung: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(QS + '/assets/app.css')[0] == 200 and anfrage(QS + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(VS + '/module/versand/', kopf=SEITE)
check('Versand ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['versand']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [VS + '/oidc/callback'], kopf.get('Location'))
check('Versand: Schnittstelle ohne Anmeldung 401 (auch versand_start, versand_aenderungen, versand_empfaenger, versand_verlauf)',
      all(anfrage(VS + '/api/?action=' + a)[0] == 401 for a in ('status', 'versand_start', 'versand_aenderungen', 'versand_empfaenger&art=woche', 'versand_verlauf')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(VS + pfad, kopf=SEITE)
    check(f'Versand {pfad}: Weiterleitung zum Versand (/module/versand/), kein Eingabebereich auf dem Versand-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/versand/'), (code, kopf.get('Location')))
check('Versand: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(VS + '/assets/app.css')[0] == 200 and anfrage(VS + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(CIM + '/module/containerimport/', kopf=SEITE)
check('Container-Import ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['containerimport']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [CIM + '/oidc/callback'], kopf.get('Location'))
check('Container-Import: Schnittstelle ohne Anmeldung 401 (auch containerimport_start, containerimport_eudr_export)',
      all(anfrage(CIM + '/api/?action=' + a)[0] == 401 for a in ('status', 'containerimport_start', 'containerimport_eudr_export&sendung=x')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(CIM + pfad, kopf=SEITE)
    check(f'Container-Import {pfad}: Weiterleitung zum Container-Import (/module/containerimport/), kein Eingabebereich auf dem Host des Container-Imports',
          code == 302 and (kopf.get('Location') or '').endswith('/module/containerimport/'), (code, kopf.get('Location')))
check('Container-Import: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(CIM + '/assets/app.css')[0] == 200 and anfrage(CIM + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(HM + '/module/hausmeister/', kopf=SEITE)
check('Hausmeister ohne Anmeldung → Keycloak, eigener Client und eigene Rücksprungadresse',
      code in (302, 303) and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('client_id') == ['hausmeister']
      and urllib.parse.parse_qs(urllib.parse.urlparse(kopf.get('Location') or '').query).get('redirect_uri') == [HM + '/oidc/callback'], kopf.get('Location'))
check('Hausmeister: Schnittstelle ohne Anmeldung 401 (auch hausmeister_start, hausmeister_foto)',
      all(anfrage(HM + '/api/?action=' + a)[0] == 401 for a in ('status', 'hausmeister_start', 'hausmeister_foto&id=x&foto=x')))
for pfad in ('/', '/admin/', '/admin'):
    code, kopf, _ = anfrage(HM + pfad, kopf=SEITE)
    check(f'Hausmeister {pfad}: Weiterleitung zum Hausmeister (/module/hausmeister/), kein Eingabebereich auf dem Hausmeister-Host',
          code == 302 and (kopf.get('Location') or '').endswith('/module/hausmeister/'), (code, kopf.get('Location')))
check('Hausmeister: Stylesheets ohne Anmeldung (Abmeldeseite)', anfrage(HM + '/assets/app.css')[0] == 200 and anfrage(HM + '/dashboard/abgemeldet.html')[0] == 200)
code, kopf, _ = anfrage(CIM + '/karte/herkunft.pmtiles', kopf={'Range': 'bytes=0-6', **SEITE})
check('Herkunftskarte: ohne Anmeldung nicht abrufbar (Weiterleitung zu Keycloak)', code in (302, 303, 401), (code, kopf.get('Location', '')[:80]))
for h in (D, A, W, B, HR, CRM, MKT, SIC, CTL, LG, RW, QS, VS, CIM, HM):
    code, kopf, text = anfrage(h + '/oidc/callback?' + urllib.parse.urlencode({'state': 'abgelaufen-oder-fremder-tab', 'code': 'x'}), kopf=SEITE)
    check(f'Rückkehr von der Anmeldung ohne passenden Zustand ({h.split("//")[1].split(".")[0]}): Weiterleitung zum Host statt „Bad Request“',
          code in (302, 303) and (kopf.get('Location') or '').startswith(h + '/'), (code, kopf.get('Location'), text[:80]))

fehler = []


def client_attribute(cid, **attr):
    """Attribute eines Clients in Keycloak ändern (Testvorbereitung über die lokale Verwaltungsschnittstelle)."""
    t = kc_token(); kopf = {'Authorization': 'Bearer ' + t, 'Content-Type': 'application/json'}
    c = clients[cid]
    _, _, text = anfrage(f"{KC}/admin/realms/mitarbeiter/clients/{c['id']}", kopf=kopf)
    c = json.loads(text); c['attributes'].update(attr)
    return anfrage(f"{KC}/admin/realms/mitarbeiter/clients/{c['id']}", 'PUT', json.dumps(c).encode(), kopf)[0]


def bestaetigung_abgelaufen(ctx, host):
    """Nachgestellt: die Bestätigung sensibler Aktionen ist abgelaufen (sonst 5 Minuten warten) – PHP-Sitzungsdatei."""
    sid = kekse(ctx, host)['__Host-WA_ADMIN']['value']
    pfad = os.path.join(WORK, 'sessions', 'sess_' + sid)
    with open(pfad, encoding='utf-8') as f:
        roh = f.read()
    neu = re.sub(r'adminConfirmedAt\|i:\d+;', 'adminConfirmedAt|i:0;', roh)
    with open(pfad, 'w', encoding='utf-8') as f:
        f.write(neu)
    return neu != roh


def bestaetigung_stand(ctx, host):
    """Zeitpunkt der letzten Bestätigung in der PHP-Sitzung (Diagnose; 0 = abgelaufen)."""
    sid = kekse(ctx, host).get('__Host-WA_ADMIN', {}).get('value', '')
    try:
        with open(os.path.join(WORK, 'sessions', 'sess_' + sid), encoding='utf-8') as f:
            m = re.search(r'adminConfirmedAt\|i:(\d+);', f.read())
        return int(m.group(1)) if m else None
    except OSError:
        return 'keine Sitzungsdatei'


def anmelden(pg, wer, otp=True):
    pg.wait_for_selector('#username'); pg.fill('#username', wer); pg.fill('#password', NUTZER[wer][0]); pg.click('#kc-login')
    if otp:
        pg.wait_for_selector('#otp'); pg.fill('#otp', totp(NUTZER[wer][1])); pg.click('#kc-login')


FEHLVERSUCH = [0.0]   # Zeitpunkt des letzten absichtlichen Fehlversuchs


def fehlversuch_abstand():
    """Keycloak sperrt 60 s, wenn zwei Fehlversuche weniger als 1 s (quickLoginCheckMilliSeconds) auseinanderliegen – der
    Test wartet daher bis 1,2 s nach dem letzten absichtlichen Fehlversuch (Zustand der Uhr, keine feste Pause)."""
    while time.time() - FEHLVERSUCH[0] < 1.2:
        time.sleep(0.05)


def otp_eingeben(pg, wer):
    """Einmalcode eingeben – immer ein noch nicht verwendeter Code (totp), daher ohne Fehlversuch."""
    pg.wait_for_selector('#otp'); pg.fill('#otp', totp(NUTZER[wer][1])); pg.click('#kc-login')
    pg.wait_for_load_state()


def eigene_seite(pg):
    pg.on('pageerror', lambda e: fehler.append(f'{pg.url}: {e}') if '.stafl.test' in pg.url and 'login.' not in pg.url else None)
    return pg


def karte_bereit(seite, sel, timeout=60000):
    """Wartet, bis die Detailkarte in `sel` fertig gezeichnet ist (data-karte="bereit": Stil, Kacheln, keine Bewegung).
    Per CSS-Selektor statt wait_for_function: die Content-Security-Policy der Seiten verbietet eval, mit dem Playwright
    Bedingungen wiederholt prüft. Gibt (True, '') oder (False, Diagnose) zurück – ein Fehlschlag erscheint so als FAIL mit
    Ursache (Konsole, fehlgeschlagene Abrufe, Zustand) statt als Abbruch."""
    meldungen = []
    hoeren = [('console', lambda m: meldungen.append(f'{m.type}: {m.text}'[:200]) if m.type in ('error', 'warning') else None),
              ('requestfailed', lambda r: meldungen.append(f'abgebrochen: {r.url[-90:]} {r.failure}')),
              ('response', lambda r: meldungen.append(f'{r.status}: {r.url[-90:]}') if r.status >= 400 else None)]
    for art, f in hoeren:
        seite.on(art, f)
    try:
        seite.wait_for_selector(sel + '[data-karte="bereit"]', timeout=timeout)
        if seite.evaluate("(sel) => !!document.querySelector(sel).staflKarte", sel):
            return True, ''
        raise RuntimeError('Karte ohne Schnittstelle am Element')
    except Exception:
        zustand = seite.evaluate("""async (sel) => { const e = document.querySelector(sel), k = e && e.staflKarte;
            return { element: !!e, karte: !!k, text: e ? e.textContent.slice(0, 160) : '', svg: !!document.querySelector('#km-svg, #aw-svg'),
                     verfuegbar: window.STAFLKarte ? await window.STAFLKarte.verfuegbar() : 'keine Komponente',
                     geladen: k ? [k.map.isStyleLoaded(), k.map.loaded(), k.map.areTilesLoaded()] : null }; }""", sel)
        return False, f'{zustand} {meldungen[-12:]}'
    finally:
        for art, f in hoeren:
            seite.remove_listener(art, f)


def kekse(ctx, host):
    return {c['name']: c for c in ctx.cookies() if c['domain'].lstrip('.') == host}


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--proxy-server=direct://', '--proxy-bypass-list=*'])   # Testhosts direkt, nie über einen Proxy
    ctx = br.new_context(ignore_https_errors=True, viewport={'width': 1280, 'height': 900})
    pg = eigene_seite(ctx.new_page())

    # ── Notzugang über einen SSH-Tunnel (ADR-007 Regel 6): alter Eingabebereich mit eigener Anmeldung über http (wie
    #    http://localhost:8190/admin/ auf dem eigenen Rechner) – Skripte laden ohne upgrade-insecure-requests, keine Fehler ──
    _h = anfrage(NZ + '/admin/')[1]
    _hl = anfrage(LEGACY + '/admin/', kopf={'Host': 'legacy.stafl.test'})[1]
    check('Notzugang: Inhaltsrichtlinie ohne upgrade-insecure-requests (nur http über den Tunnel), sonst unverändert',
          'upgrade-insecure-requests' not in (_h.get('Content-Security-Policy') or '') and "script-src 'self'" in (_h.get('Content-Security-Policy') or '')
          and 'upgrade-insecure-requests' in (_hl.get('Content-Security-Policy') or '') and 'noindex' in (_h.get('X-Robots-Tag') or ''),
          (_h.get('Content-Security-Policy'), _hl.get('Content-Security-Policy')))
    _nz = br.new_context(viewport={'width': 1280, 'height': 900}); _np = _nz.new_page()
    _nz_fehler, _nz_https = [], []
    _np.on('pageerror', lambda e: _nz_fehler.append(str(e)))
    _np.on('request', lambda r: _nz_https.append(r.url) if r.url.startswith('https://') else None)
    _np.goto(NZ + '/admin/')
    _nz_st = {}
    try:
        _np.wait_for_selector('#screen-auth:not([hidden])', timeout=20000)
        _np.fill('#au-user', 'admin'); _np.fill('#pw1', PW_ALT); _np.click('#auth-submit')
        _np.wait_for_selector('#screen-editor:not([hidden])', timeout=20000)
        _nz_st = _np.evaluate("fetch('../api/?action=status').then(r => r.json())")
        _np.screenshot(path=os.path.join(SH, 'oidc_notzugang_1280.png'))
        _np.set_viewport_size({'width': 390, 'height': 844}); _np.screenshot(path=os.path.join(SH, 'oidc_notzugang_390.png'))
    except Exception as _e:
        _nz_fehler.append(f'{type(_e).__name__}: {_np.url}')
    check('Notzugang: Anmeldung mit dem bisherigen Passwort über http, Eingabebereich geladen, keine Skriptfehler, nichts über https',
          bool(_nz_st.get('loggedIn')) and (_nz_st.get('user') or {}).get('username') == 'admin' and not _nz_fehler and not _nz_https,
          (_nz_st.get('user'), _nz_fehler[:3], _nz_https[:3]))
    check('… Sitzung des Notzugangs ohne Keycloak-Verknüpfung (zentral = nein)', not (_nz_st.get('user') or {}).get('zentral'), _nz_st.get('user'))
    _nz.close()

    # ── Skript des Designs: Formular kommt beim Server nur einmal an, auch wenn es mehrmals kurz nacheinander abgeschickt wird
    #    (langsamer Server nachgestellt; ohne das Skript kommen alle Absendungen an → bei Keycloak Sperre für 60 s) ──
    import http.server, socketserver, threading
    _ankunft = []
    _skript = open(os.path.join(REPO, 'deploy', 'anmeldung', 'theme', 'stafl', 'login', 'resources', 'js', 'stafl-otp.js')).read()
    _seite = {'html': ''}

    class _Langsam(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers(); self.wfile.write(_seite['html'].encode())

        def do_POST(self):
            _ankunft.append(self.rfile.read(int(self.headers.get('Content-Length', 0))).decode())
            time.sleep(0.8)
            try:
                self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write(b'<p id="fertig">ok</p>')
            except OSError:
                pass   # Browser hat die frühere Absendung abgebrochen

        def log_message(self, *a):
            pass

    class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
    _srv = _Server(('127.0.0.1', 0), _Langsam); threading.Thread(target=_srv.serve_forever, daemon=True).start()
    _form = ('<!doctype html><html lang="de"><body><form id="f" method="post" action="/anmelden" onsubmit="login.disabled = true; return true;">'
             '<input id="otp" name="otp" data-stafl-otp pattern="[0-9]{6}"><button id="kc-login" name="login" type="submit">Anmelden</button></form>%s</body></html>')
    _zahl = {}
    for _mit in (True, False):
        _seite['html'] = _form % (f'<script>{_skript}</script>' if _mit else ''); _ankunft.clear()
        _pz = br.new_page(); _pz.goto(f'http://127.0.0.1:{_srv.server_address[1]}/')
        _pz.fill('#otp', '12 34 56' if _mit else '123456')
        _pz.evaluate("() => { const f = document.querySelector('#f'); f.requestSubmit(); setTimeout(() => f.requestSubmit(), 150); setTimeout(() => f.requestSubmit(), 300); }")
        _pz.wait_for_selector('#fertig', timeout=10000)
        _zahl[_mit] = (len(_ankunft), list(_ankunft))
        _pz.close()
    # Seitenwechsel abgebrochen (schlechtes Netz): nach acht Sekunden ist das Formular samt Knopf wieder bedienbar
    _seite['html'] = _form % f'<script>{_skript}</script>'
    _pz = br.new_page(); _pz.clock.install(); _pz.goto(f'http://127.0.0.1:{_srv.server_address[1]}/'); _pz.fill('#otp', '123456')
    _pz.evaluate("() => { document.querySelector('#f').requestSubmit(); setTimeout(() => window.stop(), 100); }"); _pz.clock.run_for(200)
    _gesperrt = _pz.is_disabled('#kc-login'); _pz.clock.run_for(8000); _frei = _pz.is_enabled('#kc-login'); _pz.close()
    _srv.shutdown()
    check('Skript: dreimal kurz nacheinander abgeschickt → beim Server genau einmal, Code ohne Leerzeichen', _zahl[True][0] == 1 and 'otp=123456' in _zahl[True][1][0], _zahl[True])
    check('… Gegenprobe ohne Skript: alle Absendungen kommen an (so entstand die Sperre)', _zahl[False][0] >= 2, _zahl[False])

    check('Skript: nach einem abgebrochenen Seitenwechsel ist „Anmelden“ wieder bedienbar', _gesperrt and _frei, (_gesperrt, _frei))

    # ── Anmeldeseite im Plattform-Design: hell und dunkel, 390 px, keine JavaScript-Fehler ──
    login_fehler = []
    for _schema, _grund, _akzent in (('light', 'rgb(246, 244, 241)', 'rgb(140, 29, 44)'), ('dark', 'rgb(18, 16, 17)', 'rgb(178, 58, 75)')):
        _ctx = br.new_context(ignore_https_errors=True, viewport={'width': 390, 'height': 844}, color_scheme=_schema)
        _pg = _ctx.new_page(); _pg.on('pageerror', lambda e: login_fehler.append(str(e)))
        _pg.on('console', lambda m: login_fehler.append(m.text) if m.type == 'error' else None)
        _pg.goto(D + '/'); _pg.wait_for_selector('#username')
        _pg.evaluate('document.fonts.ready.then(() => true)')
        _stil = _pg.evaluate("""() => { const k = getComputedStyle(document.querySelector('.pf-v5-c-login__container')), b = getComputedStyle(document.querySelector('#kc-login'));
            const r = document.querySelector('.pf-v5-c-login__container').getBoundingClientRect(); return {
            grund: getComputedStyle(document.body).backgroundColor, karte: k.backgroundColor, radius: k.borderTopLeftRadius, rand: k.borderTopWidth,
            filter: k.backdropFilter || k.webkitBackdropFilter || 'none', logo: getComputedStyle(document.querySelector('#kc-header-wrapper'), '::before').backgroundImage,
            knopf: b.backgroundColor, verlauf: b.backgroundImage, knopfRadius: b.borderTopLeftRadius, schrift: getComputedStyle(document.body).fontFamily,
            geist: [...document.fonts].some((f) => f.family.replace(/"/g, '') === 'Geist' && f.status === 'loaded'), feld: document.querySelector('#username').parentElement.getBoundingClientRect().height,
            links: r.left, rechts: innerWidth - r.right, breit: document.documentElement.scrollWidth > innerWidth }; }""")
        check(f'Anmeldeseite {_schema}, 390 px: Gestaltung C2 – Grund, Karte mit feiner Linie ohne Glas, Logo, flacher Bordeaux-Knopf, Geist, kein waagerechtes Scrollen',
              _stil['grund'] == _grund and _stil['radius'] == '16px' and _stil['rand'] == '1px' and _stil['filter'] == 'none' and _stil['karte'] != _grund
              and 'logo-standard-fleisch-kopf.png' in _stil['logo'] and _stil['knopf'] == _akzent and _stil['verlauf'] == 'none' and _stil['knopfRadius'] == '10px'
              and _stil['schrift'].startswith('Geist') and _stil['geist'] and _stil['feld'] >= 44 and _stil['links'] >= 15 and _stil['rechts'] >= 15 and not _stil['breit'], _stil)
        _pg.screenshot(path=os.path.join(SH, f'oidc_anmeldung_{_schema}_390.png'), full_page=True)
        _ctx.close()

    # ── Anmeldung erika (Bearbeiterin, Einmalcode freiwillig eingerichtet): wird abgefragt ──
    pg.on('pageerror', lambda e: login_fehler.append(f'{pg.url}: {e}') if pg.url.startswith(L) else None)
    pg.goto(D + '/'); pg.wait_for_selector('#username')
    check('Anmeldeseite von Keycloak (login.stafl.test)', pg.url.startswith(L + '/realms/mitarbeiter/'), pg.url)
    pg.screenshot(path=os.path.join(SH, 'oidc_anmeldung_1280.png'))
    pg.fill('#username', 'erika'); pg.fill('#password', NUTZER['erika'][0]); pg.click('#kc-login')
    pg.wait_for_selector('#otp')
    check('nach dem Passwort wird der Einmalcode verlangt (eingerichtet = wird abgefragt)', pg.is_visible('#otp'))
    _otp = pg.evaluate("""() => { const f = document.querySelector('#otp'); return { ac: f.autocomplete, im: f.inputMode, muster: f.pattern, fokus: document.activeElement === f,
        label: document.querySelector('label[for=otp]').textContent.trim(), hinweis: document.querySelector('#stafl-otp-hinweis').textContent }; }""")
    check('Einmalcode-Feld: autocomplete=one-time-code, Ziffernblock, 6 Ziffern, Fokus, deutscher Hinweis',
          _otp['ac'] == 'one-time-code' and _otp['im'] == 'numeric' and _otp['muster'] == '[0-9]{6}' and _otp['fokus'] and _otp['label'] == 'Einmalcode'
          and 'STAFL-Plattform' in _otp['hinweis'] and '30 Sekunden' in _otp['hinweis'], _otp)
    pg.screenshot(path=os.path.join(SH, 'oidc_einmalcode_1280.png'))
    pg.fill('#otp', '000000'); pg.click('#kc-login'); pg.wait_for_selector('#otp'); FEHLVERSUCH[0] = time.time()
    check('falscher Einmalcode: keine Anmeldung', pg.url.startswith(L))
    _meldung = pg.text_content('#input-error-otp')
    check('falscher Einmalcode: verständliche deutsche Meldung (nur einmal gültig, auf neuen Code warten, Sperre nach Fehlversuchen)',
          'nicht angenommen' in _meldung and 'nur einmal' in _meldung and 'neuen Code' in _meldung and 'gesperrt' in _meldung, _meldung)
    _nach = pg.evaluate("() => ({ leer: document.querySelector('#otp').value === '', fokus: document.activeElement === document.querySelector('#otp'),"
                        " ungueltig: document.querySelector('#otp').getAttribute('aria-invalid'), sichtbar: !!document.querySelector('#input-error-otp').offsetParent })")
    check('… danach: Feld leer und wieder im Fokus, als fehlerhaft markiert, Meldung sichtbar', _nach['leer'] and _nach['fokus'] and _nach['ungueltig'] == 'true' and _nach['sichtbar'], _nach)
    pg.screenshot(path=os.path.join(SH, 'oidc_einmalcode_fehler_1280.png'))
    # Doppelt abgeschickt (Eingabetaste, noch einmal, Klick – in einem Zug): nur ein Fehlversuch. Zwei Fehlversuche in weniger
    # als einer Sekunde sperren das Konto 60 s (quickLoginCheckMilliSeconds), danach gälte auch der richtige Code als falsch.
    _eid = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=erika', kopf={'Authorization': 'Bearer ' + kc_token()})[2])[0]['id']
    _bf = lambda: json.loads(anfrage(f'{KC}/admin/realms/mitarbeiter/attack-detection/brute-force/users/{_eid}', kopf={'Authorization': 'Bearer ' + kc_token()})[2])
    _vor = _bf().get('numFailures', 0)
    fehlversuch_abstand()
    pg.fill('#otp', '000000')
    with pg.expect_navigation():
        pg.evaluate("() => { const f = document.querySelector('#otp').form; f.requestSubmit(); f.requestSubmit(); document.querySelector('#kc-login').click(); }")
    pg.wait_for_selector('#input-error-otp'); FEHLVERSUCH[0] = time.time()
    _nach_bf = _bf()
    check('Formular dreimal schnell abgeschickt: nur ein Fehlversuch, keine Sperre', _nach_bf.get('numFailures', 0) == _vor + 1 and not _nach_bf.get('disabled'), (_vor, _nach_bf))
    # Keycloak selbst nimmt „123 456“ nicht an (Fehlversuch) – deshalb bereinigt das Skript des Designs die Eingabe
    _c = totp(NUTZER['erika'][1])
    fehlversuch_abstand()
    pg.evaluate("c => { const f = document.querySelector('#otp'); f.value = c.slice(0, 3) + ' ' + c.slice(3); f.form.noValidate = true; f.form.submit(); }", _c)
    pg.wait_for_selector('#otp'); FEHLVERSUCH[0] = time.time()
    fehlversuch_abstand()
    check('ohne Skript: Keycloak lehnt einen Code mit Leerzeichen ab (Grund für die Bereinigung im Design)', pg.url.startswith(L) and pg.locator('#input-error-otp').count() == 1)
    pg.evaluate("() => { const f = document.querySelector('#otp'); f.value = '12 34 56'; f.dispatchEvent(new Event('input', { bubbles: true })); }")
    _ohne_ohne = pg.input_value('#otp')
    pg.fill('#otp', ''); pg.focus('#otp'); pg.keyboard.insert_text(_c[:3] + ' ' + _c[3:])
    check('Eingabe „123 456“ (wie in der App angezeigt): Leerzeichen entfernt', pg.input_value('#otp') == _c and _ohne_ohne == '123456', (pg.input_value('#otp'), _ohne_ohne))
    pg.click('#kc-login')
    pg.wait_for_selector('#db-grid .db-tile')
    check('… und angemeldet (derselbe Code, keine Änderung an der Prüfung)', pg.url.startswith(D + '/dashboard/'), pg.url)
    # Häufigster Fall in der Produktion: derselbe Code kurz danach noch einmal (zweiter Tab, Neuladen) – Keycloak lehnt ab,
    # die Seite sagt, warum; mit dem nächsten Code (Eingabetaste statt Klick) klappt es
    _c2 = br.new_context(ignore_https_errors=True, viewport={'width': 390, 'height': 844}); _p2 = eigene_seite(_c2.new_page())
    _p2.on('pageerror', lambda e: login_fehler.append(str(e)))
    _p2.goto(D + '/'); _p2.wait_for_selector('#username'); _p2.fill('#username', 'erika'); _p2.fill('#password', NUTZER['erika'][0]); _p2.keyboard.press('Enter')
    _p2.wait_for_selector('#otp'); _p2.fill('#otp', _c); _p2.keyboard.press('Enter'); _p2.wait_for_selector('#input-error-otp')
    check('derselbe Code ein zweites Mal: abgelehnt mit Hinweis „nur einmal … neuen Code“', _p2.url.startswith(L) and 'nur einmal' in _p2.text_content('#input-error-otp'),
          _p2.text_content('#input-error-otp'))
    _p2.screenshot(path=os.path.join(SH, 'oidc_einmalcode_doppelt_390.png'), full_page=True)
    _p2.fill('#otp', totp(NUTZER['erika'][1])); _p2.keyboard.press('Enter'); _p2.wait_for_selector('#db-grid .db-tile')
    check('… mit dem nächsten Code und der Eingabetaste angemeldet', _p2.url.startswith(D + '/dashboard/'), _p2.url)
    _c2.close()
    check('nach der Anmeldung: Dashboard auf dashboard.stafl.test', pg.url.startswith(D + '/dashboard/'), pg.url)
    pg.wait_for_selector('#r-leiste .r-eintrag')   # Seitenleiste des Rahmens „C2“ (06.11.2026) mit Name und Abmelden
    check('Dashboard zeigt den Namen aus unserem Mitarbeiterkonto (Seitenleiste)', 'Erika Editor' in pg.text_content('#r-nutzer-name'), pg.text_content('#r-nutzer-name'))
    # Startseite „C2“ (06.11.2026): Anwendungen in der Seitenleiste, Favoriten als Kacheln, „Heute für Sie“ aus start_heute –
    # diese Aktion gibt es nur auf dem Dashboard-Host (GR-109); hier läuft sie mit echter Anmeldung auf genau diesem Host
    pg.wait_for_selector('#db-heute-liste[aria-busy="false"]'); pg.wait_for_selector('#db-grid .db-tile')
    _lz = {m: (tag_, href) for m, tag_, href in pg.eval_on_selector_all('#r-leiste .r-eintrag[data-modul]', 'els => els.map(e => [e.dataset.modul, e.tagName, e.getAttribute("href")])')}
    # Controlling und Versand: Modulzugang standardmäßig niemand (Finanzdaten, 28.10.2026; Versand, 13.11.2026), Hausmeister nur mit dessen Rechten – der Eintrag fehlt ohne Zugang
    check('Seitenleiste: Start und dreizehn Anwendungen mit Lernen (ohne Controlling, Versand und Hausmeister), Angebot verfügbar', len(_lz) == 14 and 'lernen' in _lz and not {'controlling', 'versand', 'hausmeister'} & set(_lz) and _lz['angebot'][0] == 'A', sorted(_lz))
    check('Verwaltung verfügbar (freigegeben, Verweis)', _lz['verwaltung'][0] == 'A' and _lz['verwaltung'][1], _lz.get('verwaltung'))
    check('Bestand, Import, HR, CRM, Marketing, Leergut, REWE und Qualitätssicherung verfügbar (Verweise)', all(_lz[m][0] == 'A' and _lz[m][1]
          for m in ('bestand', 'import', 'hr', 'crm', 'marketing', 'leergut', 'rewe', 'qs')), _lz)
    check('HR führt zur Urlaubsverwaltung (Testserver: Pfad /module/hr/)', _lz['hr'][1] == '/module/hr/', _lz['hr'])
    check('CRM führt zum CRM (Testserver: Pfad /module/crm/)', _lz['crm'][1] == '/module/crm/', _lz['crm'])
    check('Favoriten: die ersten vier Anwendungen als Kacheln, Angebot verfügbar', pg.eval_on_selector_all('#db-grid .db-tile', 'els => els.map(e => e.dataset.modul)')
          == ['angebot', 'bestand', 'leergut', 'crm'] and pg.text_content('#db-grid [data-modul="angebot"] .db-badge') == 'Verfügbar')
    check('„Heute für Sie“ auf dem Dashboard-Host geladen (start_heute), für Erika nichts offen', pg.locator('#db-heute-liste .db-erledigt').count() == 1
          and pg.text_content('#db-sub') == 'keine offenen Punkte', (pg.text_content('#db-heute-liste'), pg.text_content('#db-sub')))
    check('Marketing führt zum Redaktionsplan (Testserver: Pfad /module/marketing/)', _lz['marketing'][1] == '/module/marketing/', _lz['marketing'])
    pg.screenshot(path=os.path.join(SH, 'oidc_dashboard_1280.png'), full_page=True)
    # Lernen liegt auf dem Host des Dashboards (Registerfeld host): Seite, Schnittstelle und das Fenster einer Übung mit der echten
    # Content-Security-Policy; das Fenster zeigt die Seite einer anderen Anwendung und fragt nie den Server (GR-112)
    pln = ctx.new_page(); _aus_fenster, _csp = [], []
    pln.on('request', lambda r: _aus_fenster.append(r.url) if 'action=' in r.url and r.frame.parent_frame else None)
    pln.on('console', lambda m: _csp.append(m.text) if 'Content Security Policy' in m.text else None)
    for _u in ('dash-start', 'ang-preis'):
        pln.goto(D + '/module/lernen/'); pln.wait_for_selector(f'.ln-module [data-uebung="{_u}"]')
        pln.click(f'.ln-module [data-uebung="{_u}"]')
        try: pln.wait_for_selector('#ln-licht.an', timeout=20000); _da = True
        except PwTimeout: _da = False
        check(f'Lernen auf dem Dashboard-Host: Übung {_u} läuft im Fenster, ohne Anfrage an den Server', _da and not _aus_fenster and not _csp, (_da, _aus_fenster[:3], _csp[:2]))
    check('Lernen: Reiter „Fortschritt der Mitarbeiter“ fehlt ohne das Recht', not pln.is_visible('#ln-reiter'))
    pln.screenshot(path=os.path.join(SH, 'oidc_lernen_1280.png')); pln.close()
    k = kekse(ctx, f'dashboard.stafl.test')
    check('Cookies des Dashboards nur mit __Host-Präfix (Secure, Pfad /, ohne Domain)',
          k and all(n.startswith('__Host-') and c['secure'] and c['path'] == '/' for n, c in k.items()), sorted(k))
    check('Sitzungs-Cookies HttpOnly', k.get('__Host-oidc_sitzung', {}).get('httpOnly') and k.get('__Host-WA_ADMIN', {}).get('httpOnly'), sorted(k))
    check('kein Cookie für alle Subdomains (.stafl.test)', not [c for c in ctx.cookies() if c['domain'] in ('.stafl.test', 'stafl.test')])
    check('Verknüpfung: Mitarbeiterkonto erika trägt die Keycloak-Kennung', bool(nutzer_roh()['erika'].get('oidcSub')))

    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('status: angemeldet, zentrale Anmeldung, kein eigener 2FA-Zwang', st.get('loggedIn') and st['user'].get('zentral') and not st['user'].get('needTwofa'), st.get('user'))
    csrf = st.get('csrf', '')
    js_post = "([a, b, t]) => fetch('../api/?action=' + a, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': t}, body: JSON.stringify(b)}).then(async r => [r.status, await r.json().catch(() => ({}))])"
    # Dashboard-Host: nur Grundaktionen (Status, Modulübersicht, Darstellung, Abmelden) – alles andere „gibt es unter dieser
    # Adresse nicht“ (404, lib/herkunft.php host_nur_grundaktionen); eigene Anmeldeverfahren sind ohnehin gesperrt (403)
    for a in ('login', 'login_2fa', 'setup', 'change_password', 'twofa_begin', 'passkey_begin', 'passkey_login_begin', 'reauth', 'kunde_login'):
        code, j = pg.evaluate(js_post, [a, {'username': 'admin', 'password': PW_ALT}, csrf])
        check(f'eigenes Anmeldeverfahren auf dem Dashboard-Host nicht verfügbar: {a} → 403/404', (code == 403 and 'zentral' in j.get('error', '')) or (code == 404 and 'Adresse' in j.get('error', '')), (code, j))
    code, j = pg.evaluate("t => fetch('../api/?action=security_status', {headers: {'X-CSRF-Token': t}}).then(async r => [r.status, await r.json()])", csrf)
    check('Dashboard-Host: Sicherheitseinstellungen nicht abrufbar (404)', code == 404, (code, j))
    code, _ = pg.evaluate(js_post, ['user_save', {'id': '', 'name': 'X', 'username': 'x', 'role': 'admin', 'active': True}, csrf])
    check('Dashboard-Host: keine Nutzerverwaltung (404)', code == 404, code)
    for a in ('draft', 'bestellungen', 'kunden', 'stock', 'history_list'):
        code = pg.evaluate("a => fetch('../api/?action=' + a).then(r => r.status)", a)
        check(f'Dashboard-Host: Fachaktion {a} nicht verfügbar (404, Modulzugang nicht umgehbar)', code == 404, code)
    check('Dashboard-Host: Modulübersicht weiter erreichbar', pg.evaluate("fetch('../api/?action=module_status').then(r => r.status)") == 200)

    # ── Single Sign-on in die zweite Anwendung, aber eigene Sitzung je Host ──
    pa = eigene_seite(ctx.new_page())
    pa.goto(A + '/admin/'); pa.wait_for_url(lambda u: urllib.parse.urlsplit(u).hostname.startswith('angebot.'))
    sta = pa.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Single Sign-on: Mitarbeiter-Eingabe ohne erneute Eingabe angemeldet', sta.get('loggedIn') and sta['user']['username'] == 'erika', sta.get('user'))
    code, j = pa.evaluate("t => fetch('../api/?action=security_status', {headers: {'X-CSRF-Token': t}}).then(async r => [r.status, await r.json()])", sta.get('csrf', ''))
    check('Rechte bleiben bei uns: Bearbeiterin liest keine Sicherheitseinstellungen (403; seit dem Modul Sicherheit nur auf dessen Host: 404)', code in (403, 404), (code, j))
    code, _ = pa.evaluate(js_post, ['user_save', {'id': '', 'name': 'X', 'username': 'x', 'role': 'admin', 'active': True}, sta.get('csrf', '')])
    check('Rechte bleiben bei uns: Bearbeiterin legt keine Nutzer an', code == 403, code)
    ka = kekse(ctx, 'angebot.stafl.test')
    check('eigene Sitzung je Host: andere Cookie-Werte auf angebot', ka.get('__Host-oidc_sitzung', {}).get('value') not in (None, k.get('__Host-oidc_sitzung', {}).get('value'))
          and ka.get('__Host-WA_ADMIN', {}).get('value') != k.get('__Host-WA_ADMIN', {}).get('value'), sorted(ka))
    pa.wait_for_selector('#screen-editor:not([hidden]), #screen-auth:not([hidden])', timeout=30000)
    check('Mitarbeiter-Eingabe zeigt den Editor (keine eigene Anmeldemaske)', pa.is_visible('#screen-editor'))
    pa.wait_for_selector('#groups section.gcard', state='attached')
    check('Angebot: Artikelliste des Editors aufgebaut (hier ist die Ansicht erlaubt)', pa.evaluate("document.querySelectorAll('#groups section.gcard').length") > 0)
    pa.wait_for_selector('#vt-edit:not([hidden])', state='attached'); pa.wait_for_selector('#vt-master[hidden]', state='attached')
    sicht_a = pa.evaluate("[...document.querySelectorAll('[id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3))")
    check('Angebot (angebot.stafl.test): nur Angebotsbereiche, keine Verwaltung (Stammdaten, Kunden, Import …) und keine Bestandsliste (wandert ins Bestandsmodul)',
          'edit' in sicht_a and not {'stock', 'master', 'vkgruppen', 'kunden', 'gruppen', 'vertreter', 'importe', 'auswertung', 'users', 'log', 'sec'} & set(sicht_a), sicht_a)
    pa.goto(A + '/admin/?ansicht=stock'); pa.wait_for_selector('#screen-editor:not([hidden])'); pa.wait_for_selector('#vt-edit:not([hidden])', state='attached')
    check('Angebot: Bestandsliste auch über die Adresse nicht zu öffnen (?ansicht=stock → Angebot bearbeiten)', pa.is_hidden('#view-stock') and pa.is_visible('#view-edit'))
    check('Angebot: Bestandsdaten im Angebotseditor bleiben (Bestandsliste über die Schnittstelle lesbar)', pa.evaluate("fetch('../api/?action=stock').then(r => r.status)") == 200)
    # Gemeldet 25.10.2026: „Angebotsseite“ öffnete auf diesem Host wieder den Editor („/“ → /admin/). Jetzt index.html.
    with ctx.expect_page() as _neu:
        pa.click('#btn-site')
    ps = _neu.value; ps.wait_for_selector('#main', timeout=30000); ps.wait_for_load_state('networkidle')
    check('Angebot: Knopf „Angebotsseite“ öffnet die Angebotsseite (nicht wieder den Editor)', ps.url == A + '/index.html' and ps.locator('#screen-editor').count() == 0
          and ps.locator('#kw-pill').count() == 1, ps.url)
    ps.close()
    # Vorschau seit 27.10.2026 als Fenster im Editor (iframe derselben Adresse) statt eines neuen Tabs
    pa.click('#btn-preview'); pa.wait_for_selector('#dlg-vorschau[open] #pv-stage:not(.laden)', timeout=30000)
    pa.frame_locator('#pv-frame').locator('#list > *').first.wait_for(state='attached', timeout=30000)
    pv = pa.frame_locator('#pv-frame')
    pvu = pa.eval_on_selector('#pv-frame', 'f => f.contentWindow.location.href')
    check('Angebot: Vorschau zeigt den Entwurf der Angebotsseite im Fenster (index.html?vorschau=1, nicht den Editor)', pvu.startswith(A + '/index.html?vorschau=1&eingebettet=1')
          and pv.locator('#screen-editor').count() == 0 and pv.locator('#preview-banner').is_hidden(), pvu)
    pa.keyboard.press('Escape'); pa.wait_for_selector('#dlg-vorschau', state='hidden')
    # Sitzung des Dashboards auf dem anderen Host untergeschoben
    fremd = br.new_context(ignore_https_errors=True)
    fremd.add_cookies([{'name': n, 'value': c['value'], 'url': A + '/'} for n, c in k.items()])
    pf = fremd.new_page(); pf.goto(A + '/dashboard/abgemeldet.html')
    code = pf.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Sitzung des Dashboards gilt nicht auf angebot (GR-108)', code == 401, code)
    fremd.close()

    # ── Verwaltung unter eigener Adresse: Single Sign-on, eigene Sitzung, nur Verwaltungsbereiche (Rechte unverändert) ──
    pv = eigene_seite(ctx.new_page())
    pv.goto(W + '/'); pv.wait_for_selector('#screen-editor:not([hidden]), #screen-auth:not([hidden])', timeout=30000)
    check('Verwaltung: Single Sign-on, Startadresse führt in den Eingabebereich', pv.url == W + '/admin/' and pv.is_visible('#screen-editor'), pv.url)
    stv = pv.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Verwaltung: Bereich kommt vom Webserver (verwaltung.verwaltung)', stv.get('loggedIn') and stv['user'].get('bereich') == 'verwaltung.verwaltung', stv.get('user'))
    check('Angebot: Bereich angebot.eingabe', sta['user'].get('bereich') == 'angebot.eingabe', sta.get('user'))
    kv = kekse(ctx, 'verwaltung.stafl.test')
    check('Verwaltung: eigene Sitzung (andere Cookie-Werte als angebot)', kv.get('__Host-oidc_sitzung', {}).get('value') not in (None, ka.get('__Host-oidc_sitzung', {}).get('value'))
          and kv.get('__Host-WA_ADMIN', {}).get('value') not in (None, ka.get('__Host-WA_ADMIN', {}).get('value')), sorted(kv))
    pv.wait_for_selector('#vt-master:not([hidden])', state='attached')
    check('Verwaltung: Überschrift und Titel', pv.text_content('#topbar h1') == 'Verwaltung' and pv.title().startswith('Verwaltung'), (pv.text_content('#topbar h1'), pv.title()))
    sichtbar = pv.evaluate("[...document.querySelectorAll('[id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3))")
    check('Verwaltung: nur Verwaltungsbereiche (kein Angebot, Bestand, Einkauf, Bestellungen); Bearbeiterin ohne Nutzer/Sicherheit',
          'master' in sichtbar and not {'edit', 'einzel', 'hist', 'stock', 'einkauf', 'orders', 'angebote', 'users', 'sec', 'schutz', 'mail'} & set(sichtbar), sichtbar)
    check('Verwaltung: erster erlaubter Bereich geöffnet (nicht der Angebotseditor)', pv.is_hidden('#view-edit') and pv.is_visible('#view-master'))
    # Leistung (24.11.2026): wo die Ansicht „Angebot“ nicht erlaubt ist, baut der Eingabebereich die Artikelliste nicht versteckt mit auf
    check('Verwaltung: Artikelliste des Angebotseditors nicht aufgebaut', pv.evaluate("document.querySelector('#groups').childElementCount") == 0,
          pv.evaluate("document.querySelector('#groups').innerHTML.slice(0, 120)"))
    check('Verwaltung: keine Angebotsaktionen in der Kopfzeile (Veröffentlichen, Entwurfsstand, Angebotsseite)',
          pv.is_hidden('#btn-publish') and pv.is_hidden('#save-state') and pv.is_hidden('#btn-site') and pv.is_hidden('#btn-send'))
    # Seit 13.11.2026 liegen „Veröffentlichen“ und „An Kunden senden“ im Modul Versand; im Angebot steht an ihrer Stelle „Drucken“
    check('Angebot: Kopfzeile mit „Drucken“, ohne „Veröffentlichen“/„An Kunden senden“ (Modul Versand)',
          pa.is_visible('#btn-drucken') and pa.locator('#btn-publish, #btn-send').count() == 0 and pa.text_content('#topbar h1') == 'Eingabebereich',
          (pa.is_visible('#btn-drucken'), pa.locator('#btn-publish, #btn-send').count(), pa.text_content('#topbar h1')))
    # Rückweg zum Dashboard in der Kopfzeile (Adresse vom Webserver: WA_DASHBOARD, sonst https://dashboard-stafl.de/)
    for name, seite in (('Angebot', pa), ('Verwaltung', pv)):
        check(f'{name}: Knopf „Start“ oben sichtbar, führt zum Dashboard-Host', seite.is_visible('#btn-dashboard')
              and seite.get_attribute('#btn-dashboard', 'href') == D + '/' and seite.text_content('#btn-dashboard').strip() == 'Start',
              (seite.is_visible('#btn-dashboard'), seite.get_attribute('#btn-dashboard', 'href')))
    check('Angebot: Adresse des Dashboards kommt vom Server', sta['user'].get('dashboard') == D + '/', sta['user'].get('dashboard'))
    pz = eigene_seite(ctx.new_page())
    pz.goto(A + '/admin/'); pz.wait_for_selector('#btn-dashboard:not([hidden])', timeout=30000)
    pz.click('#btn-dashboard'); pz.wait_for_selector('#db-grid .db-tile', timeout=30000)
    check('Klick auf „Dashboard“: zurück im Dashboard, ohne erneute Anmeldung', pz.url in (D + '/', D + '/dashboard/'), pz.url)
    pz.close()
    code, _ = pv.evaluate(js_post.replace("'../api/", "'/api/"), ['user_save', {'id': '', 'name': 'X', 'username': 'x', 'role': 'admin', 'active': True}, stv.get('csrf', '')])
    check('Verwaltung: Rechte bleiben serverseitig (Bearbeiterin legt keine Nutzer an)', code == 403, code)
    pv.screenshot(path=os.path.join(SH, 'oidc_verwaltung_1280.png'))
    pv.set_viewport_size({'width': 390, 'height': 860}); pv.reload(); pv.wait_for_selector('#screen-editor:not([hidden])')
    check('Verwaltung 390 px: kein waagerechtes Scrollen', not pv.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    zb = pv.locator('#btn-dashboard').bounding_box()
    check('Verwaltung 390 px: Dashboard-Knopf als Symbol sichtbar und mindestens 36 px groß', pv.is_visible('#btn-dashboard') and zb and zb['x'] >= 0
          and zb['width'] >= 36 and zb['height'] >= 36 and zb['x'] + zb['width'] <= 390, zb)
    pv.screenshot(path=os.path.join(SH, 'oidc_verwaltung_390.png'))
    pv.set_viewport_size({'width': 1280, 'height': 900})
    # Import-Kachel: /import/ auf dem Verwaltungs-Host öffnet die Importzentrale (Single Sign-on)
    pv.goto(W + '/import/'); pv.wait_for_selector('#view-importe:not([hidden])')
    check('Import-Adresse öffnet den Eingabebereich in der Importzentrale', pv.url == W + '/admin/?ansicht=importe&nur=import' and pv.is_hidden('#view-master')
          and pv.get_attribute('#vt-importe', 'aria-selected') == 'true', pv.url)
    pv.screenshot(path=os.path.join(SH, 'oidc_import_1280.png'))
    pv.goto(W + '/admin/#importe'); pv.wait_for_selector('#view-importe:not([hidden])')
    check('Ansicht auch über #importe', pv.is_visible('#view-importe'))
    pv.goto(W + '/admin/?ansicht=edit'); pv.wait_for_selector('#view-master:not([hidden])')
    check('nicht erlaubte Ansicht in der Adresse wird ignoriert (Verwaltung: ?ansicht=edit → erster Verwaltungsbereich)', pv.is_hidden('#view-edit') and pv.is_visible('#view-master'))

    # ── Bestand unter eigener Adresse: Single Sign-on, eigene Sitzung, nur die Bestandsliste (Rechte unverändert) ──
    pb = eigene_seite(ctx.new_page())
    pb.goto(B + '/'); pb.wait_for_selector('#screen-editor:not([hidden]), #screen-auth:not([hidden])', timeout=30000)
    check('Bestand: Single Sign-on, Startadresse führt in den Eingabebereich', pb.url == B + '/admin/' and pb.is_visible('#screen-editor'), pb.url)
    stb = pb.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Bestand: Bereich kommt vom Webserver (bestand.intern)', stb.get('loggedIn') and stb['user'].get('bereich') == 'bestand.intern', stb.get('user'))
    kb = kekse(ctx, 'bestand.stafl.test')
    check('Bestand: eigene Sitzung (andere Cookie-Werte als angebot und verwaltung, nur __Host-)',
          kb.get('__Host-oidc_sitzung', {}).get('value') not in (None, ka.get('__Host-oidc_sitzung', {}).get('value'), kv.get('__Host-oidc_sitzung', {}).get('value'))
          and kb.get('__Host-WA_ADMIN', {}).get('value') not in (None, ka.get('__Host-WA_ADMIN', {}).get('value'), kv.get('__Host-WA_ADMIN', {}).get('value'))
          and all(n.startswith('__Host-') for n in kb), sorted(kb))
    pb.wait_for_selector('#view-stock:not([hidden])')
    sicht_b = pb.evaluate("[...document.querySelectorAll('.side-tabs [id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3))")
    check('Bestand: nur die Bestandsliste (kein Angebot, Einkauf, Stammdaten, Import …)', sicht_b == ['stock'], sicht_b)
    check('Bestand: Bestandsliste geöffnet, Überschrift und Titel', pb.is_hidden('#view-edit') and pb.text_content('#topbar h1') == 'Bestand' and pb.title().startswith('Bestand'),
          (pb.text_content('#topbar h1'), pb.title()))
    check('Bestand: Artikelliste des Angebotseditors nicht aufgebaut (im Betrieb ~10 000 versteckte Elemente)', pb.evaluate("document.querySelector('#groups').childElementCount") == 0,
          pb.evaluate("document.querySelector('#groups').innerHTML.slice(0, 120)"))
    check('Bestand: keine Angebotsaktionen in der Kopfzeile (Veröffentlichen, Entwurfsstand, Angebotsseite, Versand)',
          pb.is_hidden('#btn-publish') and pb.is_hidden('#save-state') and pb.is_hidden('#btn-site') and pb.is_hidden('#btn-send'))
    pb.wait_for_selector('#view-stock [data-st="import"]')
    check('Bestand: Bestandsimport angeboten (Bearbeiterin mit Recht bestand.importieren)', pb.is_visible('#view-stock [data-st="import"]'))
    code = pb.evaluate("fetch('../api/?action=stock').then(r => r.status)")
    check('Bestand: Bestandsliste über die Schnittstelle (Recht bestand.sehen)', code == 200, code)
    code, _ = pb.evaluate(js_post.replace("'../api/", "'/api/"), ['user_save', {'id': '', 'name': 'X', 'username': 'x', 'role': 'admin', 'active': True}, stb.get('csrf', '')])
    check('Bestand: Rechte bleiben serverseitig (Bearbeiterin legt keine Nutzer an)', code == 403, code)
    pb.goto(B + '/admin/?ansicht=users'); pb.wait_for_selector('#view-stock:not([hidden])')
    check('Bestand: nicht erlaubte Ansicht in der Adresse wird ignoriert (?ansicht=users → Bestandsliste)', pb.is_hidden('#view-users'))
    pb.screenshot(path=os.path.join(SH, 'oidc_bestand_1280.png'))
    pb.set_viewport_size({'width': 390, 'height': 860}); pb.reload(); pb.wait_for_selector('#view-stock:not([hidden])')
    check('Bestand 390 px: kein waagerechtes Scrollen', not pb.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    pb.screenshot(path=os.path.join(SH, 'oidc_bestand_390.png'))
    # Recht entzogen (Ausnahme je Nutzer): Server verweigert die Bestandsliste auch auf dem Bestands-Host
    uid_e = nutzer_roh()['erika']['id']
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': ['bestand.sehen', 'bestand.importieren', 'bestand.einkaufspreise']})
    code = pb.evaluate("fetch('../api/?action=stock').then(r => r.status)")
    check('Bestand: ohne Recht bestand.sehen verweigert der Server die Bestandsliste (403)', code == 403, code)
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': []})
    check('Bestand: Recht wieder hergestellt', pb.evaluate("fetch('../api/?action=stock').then(r => r.status)") == 200)
    # Modulzugang je Rolle (lib/rechte.php): ohne „bestand.zugang“ sperrt der Server den ganzen Bestands-Host (WA_OBERFLAECHE vom
    # Webserver), obwohl bestand.sehen bleibt. Seit 15.11.2026 (Sicherheitsfund) gilt der entzogene Zugang auch auf jedem
    # anderen Host: die Bestandsliste mit Mengen, Chargen, MHD und EK ist auch über den Angebots-Host gesperrt – dort
    # allerdings nur diese Aktion („seite“ false), damit der Angebotsbereich bedienbar bleibt
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': ['bestand.zugang']})
    code, j = pb.evaluate("fetch('../api/?action=stock').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('Modulzugang: ohne bestand.zugang sperrt der Bestands-Host (403 kein_modulzugang)', code == 403 and j.get('code') == 'kein_modulzugang' and j.get('name') == 'Bestand', (code, j))
    stz = pb.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Modulzugang: Status meldet den fehlenden Zugang', stz.get('loggedIn') and stz['user'].get('modulzugang') is False and stz['user'].get('modulName') == 'Bestand', stz.get('user'))
    pb.reload(); pb.wait_for_selector('#kein-zugang')
    check('Modulzugang: Seite zeigt „Kein Zugang“ mit Rückweg zum Dashboard', 'Kein Zugang zu „Bestand“' in pb.text_content('#kein-zugang')
          and pb.get_attribute('#kein-zugang a.btn', 'href') == D + '/', pb.text_content('#kein-zugang'))
    code, j = pa.evaluate("fetch('/api/?action=stock').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('Modulzugang: auch der Angebots-Host sperrt die Bestandsliste, ohne die Seite zu sperren',
          code == 403 and j.get('code') == 'kein_modulzugang' and j.get('modul') == 'bestand' and j.get('seite') is False, (code, j))
    check('Modulzugang: Angebotsaktionen auf dem Angebots-Host laufen weiter', pa.evaluate("fetch('/api/?action=draft').then(r => r.status)") == 200)
    kach = pg.evaluate("fetch('/api/?action=module_status').then(r => r.json()).then(d => Object.fromEntries(d.module.filter(m => m.kachel).map(m => [m.id, m.kachel.recht])))")
    check('Modulzugang: Dashboard bekommt die Kachel Bestand ohne Recht', kach.get('bestand') is False and kach.get('angebot') is True, kach)
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': []})
    pb.reload(); pb.wait_for_selector('#view-stock:not([hidden])')
    check('Modulzugang: wieder erteilt, Bestand offen', pb.evaluate("fetch('../api/?action=stock').then(r => r.status)") == 200)

    # ── HR unter eigener Adresse: Single Sign-on, eigene Sitzung, Urlaubsverwaltung für jede Mitarbeiterin mit hr.antrag ──
    ph = eigene_seite(ctx.new_page())
    ph.goto(HR + '/'); ph.wait_for_selector('#hr-app:not([hidden]), #hr-err:not([hidden]), #hr-login:not([hidden])', timeout=30000)
    check('HR: Single Sign-on, Startadresse führt zur Urlaubsverwaltung (normale Seite)', ph.url.startswith(HR + '/module/hr/') and ph.is_visible('#hr-app'),
          (ph.url, ph.text_content('#hr-err')))
    sth = ph.evaluate("fetch('../../api/?action=status').then(r => r.json())")
    check('HR: Bereich kommt vom Webserver (hr.intern)', sth.get('loggedIn') and sth['user'].get('bereich') == 'hr.intern', sth.get('user'))
    kh = kekse(ctx, 'hr.stafl.test')
    check('HR: eigene Sitzung (andere Cookie-Werte als angebot, verwaltung und bestand, nur __Host-)',
          kh.get('__Host-oidc_sitzung', {}).get('value') not in (None, ka.get('__Host-oidc_sitzung', {}).get('value'), kv.get('__Host-oidc_sitzung', {}).get('value'), kb.get('__Host-oidc_sitzung', {}).get('value'))
          and kh.get('__Host-WA_ADMIN', {}).get('value') not in (None, ka.get('__Host-WA_ADMIN', {}).get('value'), kv.get('__Host-WA_ADMIN', {}).get('value'), kb.get('__Host-WA_ADMIN', {}).get('value'))
          and all(n.startswith('__Host-') for n in kh), sorted(kh))
    code, j = ph.evaluate("fetch('../../api/?action=hr_start').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('HR: hr_start für die Mitarbeiterin (Recht hr.antrag, kein Tester-Eintrag nötig) 200', code == 200 and j.get('ok') and j.get('name') == 'Erika Editor', (code, j))
    check('HR: Name im Kopf, Personalbereiche ausgeblendet (ohne hr.verwalten)', 'Erika Editor' in (ph.text_content('#hr-user-name') or '') and ph.is_hidden('[data-tab="antraege"]'),
          ph.text_content('#hr-user-name'))
    ph.goto(HR + '/admin/'); ph.wait_for_selector('#hr-app:not([hidden])')
    check('HR: Adresse /admin/ (Anmeldehinweis der Seite) führt zurück zur Urlaubsverwaltung', ph.url.startswith(HR + '/module/hr/'), ph.url)
    # Aktion ↔ Host (GR-109): HR-Aktionen nur auf dem HR-Host; dort keine Aktionen des Eingabebereichs
    for name, seite in (('Dashboard', pg), ('Angebot', pa), ('Verwaltung', pv), ('Bestand', pb)):
        code = seite.evaluate("fetch('/api/?action=hr_start').then(r => r.status)")
        check(f'GR-109: hr_start auf dem Host „{name}“ abgewiesen (404)', code == 404, code)
    code, _ = pa.evaluate(js_post.replace("'../api/", "'/api/"), ['hr_antrag', {'von': '2031-03-03', 'bis': '2031-03-03'}, sta.get('csrf', '')])
    check('GR-109: Urlaubsantrag über den Angebots-Host abgewiesen (404)', code == 404, code)
    for a in ('stock', 'users', 'module_status'):
        code = ph.evaluate("a => fetch('/api/?action=' + a).then(r => r.status)", a)
        check(f'GR-109: auf dem HR-Host {a} → ' + ('200 (Grundaktion der Plattform)' if a == 'module_status' else '404 (Aktion des Eingabebereichs)'),
              code == (200 if a == 'module_status' else 404), code)
    # Recht entzogen (Ausnahme je Nutzer): Server verweigert die Urlaubsverwaltung auch auf dem HR-Host
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': ['hr.antrag']})
    code = ph.evaluate("fetch('/api/?action=hr_start').then(r => r.status)")
    check('HR: ohne Recht hr.antrag verweigert der Server die Urlaubsverwaltung (403)', code == 403, code)
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': []})
    check('HR: Recht wieder hergestellt', ph.evaluate("fetch('/api/?action=hr_start').then(r => r.status)") == 200)
    ph.reload(); ph.wait_for_selector('#hr-app:not([hidden])')
    ph.screenshot(path=os.path.join(SH, 'oidc_hr_1280.png'), full_page=True)
    ph.set_viewport_size({'width': 390, 'height': 860}); ph.reload(); ph.wait_for_selector('#hr-app:not([hidden])')
    check('HR 390 px: kein waagerechtes Scrollen', not ph.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    ph.screenshot(path=os.path.join(SH, 'oidc_hr_390.png'), full_page=True)
    ph.set_viewport_size({'width': 1280, 'height': 900})

    # ── CRM unter eigener Adresse: Single Sign-on, eigene Sitzung, Kundendaten nur mit Recht crm.sehen (keine Standardrolle) ──
    pc = eigene_seite(ctx.new_page())
    pc.goto(CRM + '/'); pc.wait_for_selector('#crm-app:not([hidden]), #crm-err:not([hidden]), #crm-login:not([hidden])', timeout=30000)
    check('CRM: Single Sign-on, Startadresse führt zum CRM; ohne Recht „CRM ansehen“ verständlicher Hinweis statt Daten',
          pc.url.startswith(CRM + '/module/crm/') and pc.is_visible('#crm-err') and 'Berechtigung' in (pc.text_content('#crm-err') or ''), (pc.url, pc.text_content('#crm-err')))
    stc = pc.evaluate("fetch('../../api/?action=status').then(r => r.json())")
    check('CRM: Bereich kommt vom Webserver (crm.intern)', stc.get('loggedIn') and stc['user'].get('bereich') == 'crm.intern', stc.get('user'))
    kc_ = kekse(ctx, 'crm.stafl.test')
    check('CRM: eigene Sitzung (andere Cookie-Werte als angebot, verwaltung, bestand und hr, nur __Host-)',
          kc_.get('__Host-oidc_sitzung', {}).get('value') not in (None, ka.get('__Host-oidc_sitzung', {}).get('value'), kv.get('__Host-oidc_sitzung', {}).get('value'), kb.get('__Host-oidc_sitzung', {}).get('value'), kh.get('__Host-oidc_sitzung', {}).get('value'))
          and kc_.get('__Host-WA_ADMIN', {}).get('value') not in (None, ka.get('__Host-WA_ADMIN', {}).get('value'), kv.get('__Host-WA_ADMIN', {}).get('value'), kb.get('__Host-WA_ADMIN', {}).get('value'), kh.get('__Host-WA_ADMIN', {}).get('value'))
          and all(n.startswith('__Host-') for n in kc_), sorted(kc_))
    code = pc.evaluate("fetch('/api/?action=crm_start').then(r => r.status)")
    check('CRM: ohne Recht crm.sehen verweigert der Server die Kundendaten (403)', code == 403, code)
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': [], 'grant': ['crm.sehen']})
    pc.reload(); pc.wait_for_selector('#crm-app:not([hidden])', timeout=30000)
    code, j = pc.evaluate("fetch('../../api/?action=crm_start').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('CRM: mit „CRM ansehen“ crm_start 200, nur ansehen (ohne Bearbeiten/Export)', code == 200 and j.get('ok') and j.get('rechte', {}).get('bearbeiten') is False
          and j.get('rechte', {}).get('exportieren') is False, (code, j.get('rechte')))
    check('CRM: Name im Kopf, kein CSV-Knopf', 'Erika Editor' in (pc.text_content('#crm-user-name') or '') and pc.is_hidden('#crm-export'), pc.text_content('#crm-user-name'))
    pc.goto(CRM + '/admin/'); pc.wait_for_selector('#crm-app:not([hidden])')
    check('CRM: Adresse /admin/ (Anmeldehinweis der Seite) führt zurück zum CRM', pc.url.startswith(CRM + '/module/crm/'), pc.url)
    # Detailkarte (OpenStreetMap vom eigenen Server, Testauszug tests/fixtures/karte): Datei nur mit Anmeldung und nur auf den
    # Hosts von CRM und Verwaltung; die Seite zeigt Straßen und Gebäude statt der eigenen Übersichtszeichnung
    for nr, firma, plz, ort in (('970001', 'Karten-Test Hamburg', '20095', 'Hamburg'), ('970002', 'Karten-Test Berlin', '10117', 'Berlin')):
        V.call('kunde_save', {'id': '', 'rev': V.call('kunden')[1].get('rev', 0), 'firma': firma, 'nr': nr, 'plz': plz, 'ort': ort, 'active': True, 'angebote': [], 'login': None})
    pc.reload(); pc.wait_for_selector('#crm-app:not([hidden])')
    code, kopf = pc.evaluate("fetch('/karte/karte.pmtiles', {headers: {Range: 'bytes=0-6'}}).then(async r => [r.status, await r.text()])")
    check('Detailkarte: Datei auf dem CRM-Host mit Anmeldung als Byte-Bereich (206, PMTiles)', code == 206 and kopf == 'PMTiles', (code, kopf))
    code, kopf, _ = anfrage(CRM + '/karte/karte.pmtiles', kopf={'Range': 'bytes=0-6', **SEITE})
    check('Detailkarte: ohne Anmeldung nicht abrufbar (Weiterleitung zu Keycloak)', code in (302, 303, 401) and code != 206, (code, kopf.get('Location', '')[:80]))
    check('Detailkarte: nicht auf dem Angebots-Host (404)', pa.evaluate("fetch('/karte/karte.pmtiles', {headers: {Range: 'bytes=0-6'}}).then(r => r.status)") == 404)
    # Herkunftskarte (Südamerika und Neuseeland, hier derselbe Testauszug): nur auf dem Host des Container-Imports und nur mit
    # Anmeldung; dessen Aktionen beantwortet nur sein Host (GR-109) – Erika hat den Modulzugang, aber kein „EUDR ansehen“ (403)
    check('Herkunftskarte: nicht auf dem CRM-Host (404)', pc.evaluate("fetch('/karte/herkunft.pmtiles', {headers: {Range: 'bytes=0-6'}}).then(r => r.status)") == 404)
    pk = eigene_seite(ctx.new_page()); pk.goto(CIM + '/module/containerimport/'); pk.wait_for_url(lambda u: u.startswith(CIM + '/module/containerimport/'))
    code, kopf = pk.evaluate("fetch('/karte/herkunft.pmtiles', {headers: {Range: 'bytes=0-6'}}).then(async r => [r.status, await r.text()])")
    check('Herkunftskarte: auf dem Host des Container-Imports mit Anmeldung als Byte-Bereich (206, PMTiles)', code == 206 and kopf == 'PMTiles', (code, kopf))
    check('Herkunftskarte: die Detailkarte für Deutschland liefert dieser Host nicht aus (404)', pk.evaluate("fetch('/karte/karte.pmtiles', {headers: {Range: 'bytes=0-6'}}).then(r => r.status)") == 404)
    code = pk.evaluate("fetch('/api/?action=containerimport_start').then(r => r.status)")
    check('GR-109: containerimport_start auf dem eigenen Host erreichbar (403 ohne „EUDR ansehen“), auf dem CRM-Host 404',
          code == 403 and pc.evaluate("fetch('/api/?action=containerimport_start').then(r => r.status)") == 404, code)
    pk.close()
    pc.click('#crm-tabs button[data-tab="karte"]')
    ok_km, diag = karte_bereit(pc, '#km-detail')
    n_km = pc.evaluate("document.querySelector('#km-detail').staflKarte.anzahl()") if ok_km else 0
    check('CRM-Karte: Detailkarte (MapLibre) statt eigener Zeichnung, Kundenpunkte darauf', ok_km and pc.locator('#km-svg').count() == 0 and n_km >= 2, diag or n_km)
    if ok_km:
        pc.evaluate("document.querySelector('#km-detail').staflKarte.map.jumpTo({center: [9.993, 53.5506], zoom: 15.5})")
        ok_km, diag = karte_bereit(pc, '#km-detail')
    ebenen = pc.evaluate("(() => { const m = document.querySelector('#km-detail').staflKarte.map; const f = m.queryRenderedFeatures(); return [...new Set(f.map((x) => x.sourceLayer).filter(Boolean))]; })()") if ok_km else []
    check('CRM-Karte: auf Straßenebene Gebäude, Straßen und Wasser aus der eigenen Kartendatei', {'buildings', 'roads', 'water'} <= set(ebenen), diag or ebenen)
    check('CRM-Karte: Quellenangabe OpenStreetMap', ok_km and 'OpenStreetMap' in (pc.text_content('#km-detail .maplibregl-ctrl-attrib') or ''))
    if ok_km:   # Nielsen-Gebiete als Flächen der Detailkarte (Schalter „Gebiete zeigen“)
        pc.check('#km-gebiete')
        ok_km, diag = karte_bereit(pc, '#km-detail')
    gb = pc.evaluate("(() => { const k = document.querySelector('#km-detail').staflKarte; return [k.gebiete(), !!k.map.getLayer('gebiete-flaeche'), k.map.queryRenderedFeatures({ layers: ['gebiete-flaeche'] }).length > 0]; })()") if ok_km else None
    check('CRM-Karte: Nielsen-Gebiete als Flächen auf der Detailkarte', bool(gb) and gb[0] == 8 and gb[1] and gb[2], diag or gb)
    pc.screenshot(path=os.path.join(SH, 'oidc_crm_karte_1280.png'))
    # Aktion ↔ Host (GR-109): CRM-Aktionen nur auf dem CRM-Host; dort weder Eingabebereich noch HR
    for name, seite in (('Dashboard', pg), ('Angebot', pa), ('Verwaltung', pv), ('Bestand', pb), ('HR', ph)):
        code = seite.evaluate("fetch('/api/?action=crm_start').then(r => r.status)")
        check(f'GR-109: crm_start auf dem Host „{name}“ abgewiesen (404)', code == 404, code)
    for a in ('stock', 'users', 'kunden', 'hr_start', 'module_status'):
        code = pc.evaluate("a => fetch('/api/?action=' + a).then(r => r.status)", a)
        check(f'GR-109: auf dem CRM-Host {a} → ' + ('200 (Grundaktion der Plattform)' if a == 'module_status' else '404 (Aktion einer anderen Oberfläche)'),
              code == (200 if a == 'module_status' else 404), code)
    pc.screenshot(path=os.path.join(SH, 'oidc_crm_1280.png'), full_page=True)
    pc.set_viewport_size({'width': 390, 'height': 860}); pc.reload(); pc.wait_for_selector('#crm-app:not([hidden])')
    check('CRM 390 px: kein waagerechtes Scrollen', not pc.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    pc.screenshot(path=os.path.join(SH, 'oidc_crm_390.png'), full_page=True)
    pc.set_viewport_size({'width': 1280, 'height': 900})
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': [], 'grant': []})

    # ── Marketing unter eigener Adresse: Single Sign-on, eigene Sitzung, Redaktionsplan nur mit Recht marketing.sehen ──
    pm = eigene_seite(ctx.new_page())
    pm.goto(MKT + '/'); pm.wait_for_selector('#mkt-app:not([hidden]), #mkt-err:not([hidden]), #mkt-login:not([hidden])', timeout=30000)
    check('Marketing: Single Sign-on, Startadresse führt zum Redaktionsplan; ohne Recht verständlicher Hinweis statt Daten',
          pm.url.startswith(MKT + '/module/marketing/') and pm.is_visible('#mkt-err') and 'Berechtigung' in (pm.text_content('#mkt-err') or ''), (pm.url, pm.text_content('#mkt-err')))
    stm = pm.evaluate("fetch('../../api/?action=status').then(r => r.json())")
    check('Marketing: Bereich kommt vom Webserver (marketing.intern)', stm.get('loggedIn') and stm['user'].get('bereich') == 'marketing.intern', stm.get('user'))
    km = kekse(ctx, 'marketing.stafl.test')
    andere = (ka, kv, kb, kh, kc_)
    check('Marketing: eigene Sitzung (andere Cookie-Werte als alle anderen Hosts, nur __Host-)',
          km.get('__Host-oidc_sitzung', {}).get('value') not in (None, *(k.get('__Host-oidc_sitzung', {}).get('value') for k in andere))
          and km.get('__Host-WA_ADMIN', {}).get('value') not in (None, *(k.get('__Host-WA_ADMIN', {}).get('value') for k in andere))
          and all(n.startswith('__Host-') for n in km), sorted(km))
    code = pm.evaluate("fetch('/api/?action=marketing_start').then(r => r.status)")
    check('Marketing: ohne Recht marketing.sehen verweigert der Server den Redaktionsplan (403)', code == 403, code)
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': [], 'grant': ['marketing.sehen']})
    pm.reload(); pm.wait_for_selector('#mkt-app:not([hidden])', timeout=30000)
    code, j = pm.evaluate("fetch('../../api/?action=marketing_start').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('Marketing: mit „Marketing ansehen“ marketing_start 200, nur ansehen', code == 200 and j.get('ok')
          and j.get('rechte') == {'bearbeiten': False, 'freigeben': False, 'verwalten': False}, (code, j.get('rechte')))
    check('Marketing: Name im Kopf, kein „+ Beitrag“', 'Erika Editor' in (pm.text_content('#mkt-user-name') or '') and pm.is_hidden('#mkt-neu'), pm.text_content('#mkt-user-name'))
    pm.goto(MKT + '/admin/'); pm.wait_for_selector('#mkt-app:not([hidden])')
    check('Marketing: Adresse /admin/ (Anmeldehinweis der Seite) führt zurück zum Redaktionsplan', pm.url.startswith(MKT + '/module/marketing/'), pm.url)
    for name, seite in (('Dashboard', pg), ('Angebot', pa), ('Verwaltung', pv), ('Bestand', pb), ('HR', ph), ('CRM', pc)):
        code = seite.evaluate("fetch('/api/?action=marketing_start').then(r => r.status)")
        check(f'GR-109: marketing_start auf dem Host „{name}“ abgewiesen (404)', code == 404, code)
    for a in ('stock', 'users', 'kunden', 'hr_start', 'crm_start', 'module_status'):
        code = pm.evaluate("a => fetch('/api/?action=' + a).then(r => r.status)", a)
        check(f'GR-109: auf dem Marketing-Host {a} → ' + ('200 (Grundaktion der Plattform)' if a == 'module_status' else '404 (Aktion einer anderen Oberfläche)'),
              code == (200 if a == 'module_status' else 404), code)
    pm.screenshot(path=os.path.join(SH, 'oidc_marketing_1280.png'), full_page=True)
    pm.set_viewport_size({'width': 390, 'height': 860}); pm.reload(); pm.wait_for_selector('#mkt-app:not([hidden])')
    check('Marketing 390 px: kein waagerechtes Scrollen', not pm.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    pm.screenshot(path=os.path.join(SH, 'oidc_marketing_390.png'), full_page=True)
    pm.set_viewport_size({'width': 1280, 'height': 900})
    V.call('user_save', {'id': uid_e, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'deny': [], 'grant': []})

    # ── Gesperrtes Konto: sofort ausgesperrt, trotz gültiger Keycloak-Sitzung ──
    uid = nutzer_roh()['erika']['id']
    V.call('user_save', {'id': uid, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': False})
    code, j = pg.evaluate("fetch('../api/?action=status').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('gesperrtes Mitarbeiterkonto: sofort 403', code == 403 and 'gesperrt' in j.get('error', ''), (code, j))
    pg.reload(); pg.wait_for_selector('#db-err:not([hidden])')
    check('Dashboard zeigt die Sperre verständlich an', 'gesperrt' in pg.text_content('#db-err'))
    V.call('user_save', {'id': uid, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True})
    pg.reload(); pg.wait_for_selector('#db-grid .db-tile')
    check('wieder freigegeben: Dashboard nutzbar', pg.is_visible('#db-grid'))

    # ── Mobil ──
    pg.set_viewport_size({'width': 390, 'height': 860}); pg.reload(); pg.wait_for_selector('#db-grid .db-tile')
    check('390 px: kein waagerechtes Scrollen', not pg.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    pg.screenshot(path=os.path.join(SH, 'oidc_dashboard_390.png'), full_page=True)
    pg.set_viewport_size({'width': 1280, 'height': 900})

    # ── Abmelden: beendet die Anmeldung für alle Anwendungen ──
    pg.click('#r-abmelden'); pg.wait_for_url('**/dashboard/abgemeldet.html')
    check('Abmelden führt über Keycloak zur Abmeldeseite', pg.url == D + '/dashboard/abgemeldet.html', pg.url)
    pg.screenshot(path=os.path.join(SH, 'oidc_abgemeldet.png'))
    code = pg.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Dashboard danach abgemeldet (401)', code == 401, code)
    code = pa.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: Mitarbeiter-Eingabe ebenfalls abgemeldet', code == 401, code)
    code = pv.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: Verwaltung ebenfalls abgemeldet', code == 401, code)
    code = pb.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: Bestand ebenfalls abgemeldet', code == 401, code)
    code = ph.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: HR ebenfalls abgemeldet', code == 401, code)
    code = pc.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: CRM ebenfalls abgemeldet', code == 401, code)
    code = pm.evaluate("fetch('/api/?action=status').then(r => r.status)")
    check('Back-Channel-Logout: Marketing ebenfalls abgemeldet', code == 401, code)
    # Offene HR-Seite: Antwort 401 ohne JSON (Webserver) → Anmeldehinweis „neu laden“, der über Keycloak zurückführt
    ph.click('[data-jahr="1"]'); ph.wait_for_selector('#hr-login:not([hidden])')
    check('HR nach dem Abmelden: Anmeldehinweis, Knopf lädt die Seite neu (nicht /admin/)', ph.get_attribute('#hr-login a', 'href') == './', ph.get_attribute('#hr-login a', 'href'))
    ph.click('#hr-login a'); ph.wait_for_selector('#username')
    check('… erneute Anmeldung über Keycloak verlangt', ph.url.startswith(L), ph.url)
    pg.goto(D + '/'); pg.wait_for_selector('#username')
    check('erneuter Aufruf verlangt wieder Passwort (zentrale Sitzung beendet)', pg.url.startswith(L))
    ctx.close()

    # ── Import-Adresse mit erstmaliger Anmeldung: die Ansicht übersteht den Weg über Keycloak ──
    ctx = br.new_context(ignore_https_errors=True, viewport={'width': 1280, 'height': 900}); pg = eigene_seite(ctx.new_page())
    pg.goto(W + '/import/'); pg.wait_for_selector('#username')
    pg.fill('#username', 'erika'); pg.fill('#password', NUTZER['erika'][0]); pg.click('#kc-login'); otp_eingeben(pg, 'erika')
    pg.wait_for_selector('#view-importe:not([hidden])')
    check('Import-Adresse ohne Sitzung: nach der Anmeldung direkt in der Importzentrale', pg.url == W + '/admin/?ansicht=importe&nur=import' and pg.is_visible('#view-importe'), pg.url)
    ctx.close()

    # ── Keycloak-Nutzer ohne Mitarbeiterkonto ──
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); anmelden(pg, 'fremd'); pg.wait_for_selector('#db-err:not([hidden])')
    check('ohne Mitarbeiterkonto: kein Zugang, verständlicher Hinweis', 'kein Mitarbeiterkonto' in pg.text_content('#db-err') and pg.is_hidden('#db-bereich'))
    check('ohne Mitarbeiterkonto: keine Verknüpfung angelegt', not any(u.get('oidcSub') and u['username'] == 'fremd' for u in nutzer_roh().values()))
    ctx.close()

    # ── Bearbeiter ohne zweiten Faktor (nicht vorgeschrieben): nur Passwort ──
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); anmelden(pg, 'neu', otp=False); pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Bearbeiter ohne zweiten Faktor: nur mit Passwort im Dashboard (nicht vorgeschrieben)', st.get('loggedIn') and st['user']['username'] == 'neu', st.get('user'))
    ctx.close()

    # ── Bearbeiter einzeln verpflichtet (Nutzerfeld twofaPflicht, Nutzer bearbeiten): unser Server verlangt die zweite Stufe ──
    V2 = Legacy()   # frische Anmeldung: Bestätigung für user_save gültig
    check('Vorbereitung: Administrator erneut angemeldet (bisheriger Zugang)', V2.call('login', {'username': 'admin', 'password': PW_ALT})[0] == 200)
    code, j = V2.call('user_save', {'id': nutzer_roh()['neu']['id'], 'name': 'Neu Ohne Zweitfaktor', 'role': 'editor', 'active': True, 'twofaPflicht': True})
    check('Zwei-Faktor-Pflicht für Bearbeiter „neu“ gesetzt', code == 200 and nutzer_roh()['neu'].get('twofaPflicht') is True, (code, j))
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.route('**/dashboard/dashboard.js', lambda r: r.abort())   # nur die Antwort der Schnittstelle ansehen
    pg.goto(D + '/'); anmelden(pg, 'neu', otp=False); pg.wait_for_url(D + '/dashboard/**')
    code, j = pg.evaluate("fetch('../api/?action=status').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('einzeln verpflichteter Bearbeiter nur mit Passwort: kein Zugang, zweite Stufe angefordert (403)', code == 403
          and j.get('code') == 'reauth_required' and 'acr_values%3Dmfa' in j.get('anmelden', ''), (code, j))
    ctx.close()
    code, j = V2.call('user_save', {'id': nutzer_roh()['neu']['id'], 'name': 'Neu Ohne Zweitfaktor', 'role': 'editor', 'active': True, 'twofaPflicht': False})
    check('… Pflicht wieder entfernt', code == 200 and 'twofaPflicht' not in nutzer_roh()['neu'], (code, j))

    # ── Administrator ohne zweiten Faktor: unser Server verlangt ihn (zweite Stufe, Einrichtung bei Keycloak) ──
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.route('**/dashboard/dashboard.js', lambda r: r.abort())   # erst die Antwort der Schnittstelle ansehen
    pg.goto(D + '/'); anmelden(pg, 'chef', otp=False); pg.wait_for_url(D + '/dashboard/**')
    code, j = pg.evaluate("fetch('../api/?action=status').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('Administrator nur mit Passwort: kein Zugang, zweite Stufe angefordert (403)', code == 403 and j.get('code') == 'reauth_required'
          and 'acr_values%3Dmfa' in j.get('anmelden', '') and 'vorgeschrieben' in j.get('error', ''), (code, j))
    _stufe = [e for e in protokoll_roh() if e.get('a') == 'oidc_stufe' and e.get('u') == 'chef']
    _d = {x['f']: x['to'] for x in _stufe[-1].get('d') or []} if _stufe else {}
    check('Protokoll: zweite Stufe mit gemeldeter Stufe und Anmeldemethoden (nur Kürzel, hier nur Passwort)',
          _stufe and _d.get('Stufe') == 'pwd' and _d.get('Methoden') == 'pwd', _stufe[-1:] if _stufe else protokoll_roh()[-3:])
    pg.unroute('**/dashboard/dashboard.js'); pg.reload()
    pg.wait_for_selector('#totpSecret', state='attached')
    check('… Dashboard leitet zur zweiten Stufe, Keycloak verlangt die Einrichtung des Einmalcodes', pg.url.startswith(L) and 'CONFIGURE_TOTP' in pg.url, pg.url)
    chef_otp = pg.get_attribute('#totpSecret', 'value')
    pg.fill('#totp', totp(chef_otp)); pg.fill('#userLabel', 'Telefon'); pg.click('#saveTOTPBtn')
    pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… danach als Administrator angemeldet', st.get('loggedIn') and st['user']['username'] == 'chef', st.get('user'))
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(A + '/admin/'); pg.wait_for_selector('#username'); pg.fill('#username', 'chef'); pg.fill('#password', NUTZER['chef'][0]); pg.click('#kc-login')
    pg.wait_for_selector('#otp')
    check('nächste Anmeldung des Administrators: Einmalcode gleich in der ersten Stufe', pg.is_visible('#otp'))
    pg.fill('#otp', totp(chef_otp, 1)); pg.click('#kc-login'); pg.wait_for_selector('#screen-editor:not([hidden])')
    code, _ = pg.evaluate("fetch('../api/?action=status').then(async r => [r.status, await r.json().catch(() => ({}))])")
    check('… ohne zweite Abfrage in der Mitarbeiter-Eingabe (Einmalcode als Anmeldemethode erkannt)', code == 200 and pg.url.startswith(A + '/admin/'), (code, pg.url))
    pg.goto(W + '/admin/'); pg.wait_for_selector('#screen-editor:not([hidden])'); pg.wait_for_selector('#vt-users:not([hidden])', state='attached')
    sichtbar = pg.evaluate("[...document.querySelectorAll('[id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3))")
    check('Administrator in der Verwaltung (Single Sign-on mit zweitem Faktor): Import, Nutzer, E-Mail, Protokoll; kein Angebot, kein „Schutz“, kein System (Modul Sicherheit)',
          {'master', 'kunden', 'importe', 'users', 'mail', 'log'} <= set(sichtbar) and not {'edit', 'schutz', 'sec'} & set(sichtbar), sichtbar)
    pg.click('#vt-users'); pg.wait_for_selector('#view-users:not([hidden])')
    pg.screenshot(path=os.path.join(SH, 'oidc_verwaltung_admin_1280.png'))
    # Kachel „Import“: nur die Importzentrale – Nutzer, Protokoll, System nur über die Kachel „Verwaltung“
    pg.goto(W + '/import/'); pg.wait_for_selector('#view-importe:not([hidden])')
    nur_import = pg.evaluate("[...document.querySelectorAll('[role=tab][id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3))")
    check('Administrator über die Kachel „Import“: nur die Importzentrale, keine Verwaltungsbereiche, ohne Seitenleiste, Titel „Import“',
          nur_import == ['importe'] and pg.is_hidden('.side-nav') and pg.text_content('#topbar h1') == 'Import' and pg.title().startswith('Import')
          and pg.is_visible('#btn-dashboard'), (nur_import, pg.title()))
    pg.goto(W + '/admin/?ansicht=importe&nur=import#users'); pg.wait_for_selector('#view-importe:not([hidden])')
    check('… auch über #users in der Adresse keine Nutzerverwaltung', pg.is_hidden('#view-users'))
    pg.screenshot(path=os.path.join(SH, 'oidc_import_admin_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.reload(); pg.wait_for_selector('#view-importe:not([hidden])')
    check('Kachel „Import“ 390 px: ohne Seitenleiste, kein waagerechtes Scrollen', pg.is_hidden('.side-nav') and not pg.evaluate('document.documentElement.scrollWidth > innerWidth'))
    pg.screenshot(path=os.path.join(SH, 'oidc_import_admin_390.png'))
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.goto(W + '/admin/'); pg.wait_for_selector('#screen-editor:not([hidden])')
    try:
        pg.wait_for_selector('#vt-users:not([hidden])', state='attached', timeout=10000)
    except Exception:
        pass
    _zustand = pg.evaluate("({ url: location.href, titel: document.title, sichtbar: [...document.querySelectorAll('[role=tab][id^=vt-]')].filter(b => !b.hidden).map(b => b.id.slice(3)), "
                           "klassen: document.body.className })")
    check('… über die Kachel „Verwaltung“ wieder alle Verwaltungsbereiche (ohne System – liegt im Modul Sicherheit)', pg.is_visible('.side-nav') and pg.is_visible('#vt-users')
          and pg.is_visible('#vt-log') and pg.locator('#vt-sec').count() == 0, _zustand)
    # Reiter System (seit 27.10.2026 im Modul Sicherheit): seine Aktionen antworten auf dem Verwaltungs-Host nicht mehr (GR-109)
    for a in ('betrieb_status', 'security_diag', 'wartung_save', 'modul_wartung_save', 'modul_freigabe_save', 'modul_tester_save'):
        code = pg.evaluate("a => fetch('../api/?action=' + a).then(r => r.status)", a)
        check(f'GR-109: {a} auf dem Verwaltungs-Host → 404 (Sicherheit → System)', code == 404, code)
    code = pg.evaluate("fetch('../api/?action=lernen_start').then(r => r.status)")
    check('GR-109: lernen_start auf dem Verwaltungs-Host → 404 (Lernen gehört zum Dashboard-Host)', code == 404, code)
    ctx.close()

    # ── Sensible Aktion: erneute Anmeldung bei Keycloak statt eigener Passwortabfrage (ADR-003, max_age=0) ──
    #    Sicherheitsaktionen (geo_clear_stats, security_save) liegen seit Stand 9 auf dem Host des Moduls Sicherheit.
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(SIC + '/module/sicherheit/'); anmelden(pg, 'admin'); pg.wait_for_selector('#sic-app:not([hidden])')
    angemeldet_um = time.time()
    code = pg.evaluate("fetch('/api/?action=betrieb_status').then(r => r.status)")
    check('Sicherheit → System: Betriebszustand auf dem Host des Moduls (200)', code == 200, code)
    pg.click('#sic-tabs [data-tab="system"]'); pg.wait_for_selector('#tab-system:not([hidden]) #sy-module tbody tr')
    check('… Reiter System mit Wartung und Module und Freigaben', pg.locator('#sy-kunden, #sy-eingabe').count() == 2)
    st = pg.evaluate("fetch('/api/?action=status').then(r => r.json())")
    js = "([a, t]) => fetch('/api/?action=' + a, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': t}, body: '{}'}).then(async r => [r.status, await r.json().catch(() => ({}))])"
    code, j = pg.evaluate(js, ['geo_clear_stats', st['csrf']])
    check('direkt nach der Anmeldung: sensible Aktion ohne weitere Abfrage (Anmeldezeitpunkt zählt)', code == 200, (code, j))
    check('Bestätigung nachgestellt abgelaufen', bestaetigung_abgelaufen(ctx, 'sicherheit.stafl.test'))
    code, j = pg.evaluate(js, ['geo_clear_stats', st['csrf']])
    check('abgelaufen: 403 „erneut anmelden“ statt Passwortabfrage', code == 403 and j.get('code') == 'reauth_required', (code, j))
    neu = j.get('anmelden', '')
    check('… mit Adresse für die erneute Anmeldung (eigener Host, max_age=0)', neu.startswith('/oidc/callback?iss=') and 'auth_request_params=max_age%3D0' in neu, neu)
    code, j = pg.evaluate(js, ['reauth', st['csrf']])
    check('eigene Passwortbestätigung bleibt gesperrt (403; auf dem Host des Moduls gibt es sie nicht: 404)', code in (403, 404), (code, j))
    # Oberfläche (Modul Sicherheit unter eigener Adresse): Speichern der Einstellungen führt selbst zur erneuten Anmeldung und zurück
    pg.reload(); pg.wait_for_selector('#sic-app:not([hidden])')
    pg.click('#sic-tabs [data-tab="einstellungen"]'); pg.wait_for_selector('#tab-einstellungen:not([hidden]) [data-e="e-anmeldung"]')
    pg.click('[data-e="e-anmeldung"]'); pg.wait_for_selector('#sic-dlg[open] #sec-form')
    vorher = bestaetigung_stand(ctx, 'sicherheit.stafl.test')
    bestaetigung_abgelaufen(ctx, 'sicherheit.stafl.test')   # unmittelbar vor dem Speichern (Seitenaufbau dazwischen)
    # Keycloak vergleicht auth_time in ganzen Sekunden: max_age=0 verlangt die erneute Anmeldung erst, wenn die letzte
    # Anmeldung in einer früheren Sekunde lag (sonst gilt sie als frisch und Keycloak leitet ohne Abfrage zurück).
    # Der Test ist schneller als ein Mensch – daher bis 2 s nach der Anmeldung warten (Zustand der Uhr, keine feste Pause).
    while time.time() - angemeldet_um < 2:
        time.sleep(0.05)
    with pg.expect_response(lambda r: 'action=security_save' in r.url) as antwort:
        pg.click('#sic-dlg .sic-dfuss [type=submit]')
    # Inhalt der Antwort ist nach der Weiterleitung nicht mehr abrufbar – Status genügt (Code prüft der Aufruf oben)
    check('Speichern ohne gültige Bestätigung: Server verlangt die Bestätigung (403)', antwort.value.status == 403,
          {'status': antwort.value.status, 'bestaetigt_vor_dem_ablauf': vorher})
    try:
        pg.wait_for_url(lambda u: u.startswith(L), timeout=20000); bei_keycloak = True
    except Exception:
        bei_keycloak = False
    _log = os.path.join(WORK, 'apache', 'access.log')
    _zeilen = open(_log, encoding='utf-8', errors='replace').read().splitlines()[-14:] if os.path.exists(_log) else []
    check('… Seite leitet zu Keycloak mit max_age=0', bei_keycloak and 'max_age=0' in urllib.parse.unquote(pg.url), {'url': pg.url, 'zugriffe': _zeilen})
    if bei_keycloak:
        pg.wait_for_selector('#password')
        check('Keycloak verlangt erneut Passwort und zweiten Faktor', pg.is_visible('#password'))
        pg.fill('#password', NUTZER['admin'][0]); pg.click('#kc-login')
        pg.wait_for_selector('#otp'); pg.fill('#otp', totp(NUTZER['admin'][1], 1)); pg.click('#kc-login')   # nächster Code (keine Wiederverwendung)
        pg.wait_for_url(SIC + '/module/sicherheit/**'); pg.wait_for_selector('#sic-app:not([hidden])')
        code, j = pg.evaluate(js, ['geo_clear_stats', st['csrf']])
        check('nach der erneuten Anmeldung: Aktion bestätigt (Rücksprung ins Modul Sicherheit)', code == 200, (code, j))
        # Befund 03.11.2026: Zwei-Faktor-Pflicht „Administratoren“ speichern – der eigene zweite Faktor zählt an der Keycloak-
        # Anmeldung (vorher am alten Konto: ohne lokalen Einmalcode konnte kein Administrator mehr speichern)
        pg.click('#sic-tabs [data-tab="einstellungen"]'); pg.wait_for_selector('#tab-einstellungen:not([hidden]) [data-e="e-anmeldung"]')
        pg.click('[data-e="e-anmeldung"]'); pg.wait_for_selector('#sic-dlg[open] #sec-form')
        twofa_vorher = pg.input_value('#sec-form [name="twofa"]')
        pg.select_option('#sec-form [name="twofa"]', 'admins')
        with pg.expect_response(lambda r: 'action=security_save' in r.url) as antwort2:
            pg.click('#sic-dlg .sic-dfuss [type=submit]')
        check('Administrator (zweiter Faktor bei Keycloak) speichert Zwei-Faktor-Pflicht „Administratoren“ (200)', antwort2.value.status == 200, antwort2.value.status)
        # Warten über Selektoren statt wait_for_function("…"): ein Text-Prädikat wertet Playwright beim Nachprüfen mit eval aus –
        # die CSP (script-src 'self', wie im Betrieb) verbietet das; es klappte nur, wenn die Bedingung sofort galt (wackelig)
        pg.wait_for_selector('#sic-dlg[open]', state='detached')
        if twofa_vorher != 'admins':   # Ausgangszustand für die weiteren Prüfungen wiederherstellen
            pg.click('[data-e="e-anmeldung"]'); pg.wait_for_selector('#sic-dlg[open] #sec-form')
            pg.select_option('#sec-form [name="twofa"]', twofa_vorher)
            with pg.expect_response(lambda r: 'action=security_save' in r.url) as antwort3:
                pg.click('#sic-dlg .sic-dfuss [type=submit]')
            check('… Ausgangszustand wiederhergestellt', antwort3.value.status == 200, antwort3.value.status)
            pg.wait_for_selector('#sic-dlg[open]', state='detached')
    # Bestätigung über ein Recht (require_perm_confirmed, z. B. Kunden pflegen, Wochenangebot senden): ebenfalls erneute
    # Anmeldung bei Keycloak – nie die hier gesperrte Passwortabfrage (sonst wäre die Aktion nicht mehr bestätigbar)
    pg.goto(W + '/admin/'); pg.wait_for_selector('#screen-editor:not([hidden])')   # Single Sign-on auf die Verwaltung
    stw = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Bestätigung in der Verwaltung nachgestellt abgelaufen', bestaetigung_abgelaufen(ctx, 'verwaltung.stafl.test'))
    code, j = pg.evaluate(js.replace("'/api/", "'../api/"), ['kunde_delete', stw['csrf']])
    check('abgelaufen, Bestätigung über ein Recht: 403 „erneut anmelden“ statt Passwortabfrage', code == 403 and j.get('code') == 'reauth_required'
          and j.get('anmelden', '').startswith('/oidc/callback?iss='), (code, j))
    # Kunde mit Startpasswort in der Verwaltung, Bestätigung abgelaufen: Bestätigung im eigenen Fenster, Kunden-Dialog und
    # Eingaben bleiben, danach wird gespeichert – und der Kunde kommt mit dem Passwort auf der Kundenseite (bisheriger Host)
    # hinein. Vorher: ganze Seite zur Anmeldung, Dialog weg, Passwort nie gespeichert („Benutzername oder Passwort ist nicht korrekt“).
    t0 = time.time()
    pg.click('#vt-kunden'); pg.wait_for_selector('#view-kunden #k-add')
    pg.click('#k-add'); pg.wait_for_selector('#dlg-kunde[open] [name="firma"]')
    pg.fill('#kunde-body [name="firma"]', 'Gasthaus Fenstertest')
    pg.fill('#kunde-body [name="username"]', 'gasthaus.fenster')
    if pg.locator('#kunde-body [name="pwmode"][value="manual"]').count():
        pg.check('#kunde-body [name="pwmode"][value="manual"]')
    pg.fill('#kunde-body [name="password"]', 'Fenster-Kundenpasswort-7')
    pg.uncheck('#kunde-body [name="mustChange"]')
    bestaetigung_abgelaufen(ctx, 'verwaltung.stafl.test')   # kann schon abgelaufen sein (Prüfung oben) – entscheidend ist der Stand
    check('Kunde: Bestätigung in der Verwaltung nachgestellt abgelaufen', bestaetigung_stand(ctx, 'verwaltung.stafl.test') == 0, bestaetigung_stand(ctx, 'verwaltung.stafl.test'))
    while time.time() - t0 < 2:   # max_age=0 fragt nur, wenn die letzte Anmeldung in einer früheren Sekunde lag (s. o.)
        time.sleep(0.05)
    pg.click('#kunde-body [type="submit"]')
    pg.wait_for_selector('#dlg-reauth-kc[open]')
    check('… Hinweis „Kurz bestätigen“ statt Seitenwechsel, Kunden-Dialog mit Eingaben bleibt offen',
          pg.url.startswith(W + '/admin/') and pg.locator('#dlg-kunde[open]').count() == 1
          and pg.input_value('#kunde-body [name="password"]') == 'Fenster-Kundenpasswort-7', pg.url)
    pg.screenshot(path=os.path.join(SH, 'oidc_bestaetigung_fenster_1280.png'))
    with ctx.expect_page() as _neu:
        pg.click('#rkc-auf')
    pop = _neu.value
    pop.wait_for_selector('#password')
    check('… eigenes Fenster: Keycloak verlangt erneut Passwort und zweiten Faktor', pop.url.startswith(L) and 'max_age=0' in urllib.parse.unquote(pop.url), pop.url)
    pop.fill('#password', NUTZER['admin'][0]); pop.click('#kc-login')
    pop.wait_for_selector('#otp'); pop.fill('#otp', totp(NUTZER['admin'][1], 1)); pop.click('#kc-login')
    pg.wait_for_selector('#dlg-kunde', state='hidden', timeout=30000)
    check('… danach automatisch gespeichert (Dialog zu, Hinweis „Gespeichert“)', 'Gespeichert' in pg.inner_text('#toast') and pg.locator('#dlg-reauth-kc[open]').count() == 0,
          pg.inner_text('#toast'))
    try:
        pop.wait_for_event('close', timeout=10000); zu = True
    except Exception:
        zu = pop.is_closed()
    check('… Anmeldefenster schließt sich selbst', zu, '' if zu else pop.url)
    check('Protokoll: Passwort des Kunden gesetzt', any('Gasthaus Fenstertest' in str(e) and 'neu gesetzt' in str(e) for e in protokoll_roh()))
    K = Legacy()
    code, j = K.call('kunde_login', {'username': 'gasthaus.fenster', 'password': 'Fenster-Kundenpasswort-7'})
    check('Kunde meldet sich auf der Kundenseite mit dem gesetzten Passwort an', code == 200 and j.get('ok'), (code, j))
    # Auswertung (Verwaltung): Detailkarte vom eigenen Server statt eigener Zeichnung
    pg.click('#vt-auswertung')
    ok_aw, diag = karte_bereit(pg, '#aw-detail')
    check('Auswertung: Detailkarte (MapLibre) statt eigener Zeichnung', ok_aw and pg.locator('#aw-svg').count() == 0 and 'OpenStreetMap' in (pg.text_content('#view-auswertung .aw-foot') or ''), diag)
    pg.goto(D + '/'); pg.wait_for_selector('#db-grid .db-tile')   # SSO auf den anderen Host
    pg.goto(A + '/oidc/callback?' + urllib.parse.urlencode({'iss': L + '/realms/mitarbeiter', 'target_link_uri': 'https://angreifer.example/'}))
    check('erneute Anmeldung leitet nie auf fremde Seiten (offene Weiterleitung)', urllib.parse.urlparse(pg.url).hostname != 'angreifer.example', pg.url)
    ctx.close()

    # ── Passkey als zweiter Faktor (virtueller Authenticator mit Bestätigung am Gerät) ──
    kopf = {'Authorization': 'Bearer ' + kc_token(), 'Content-Type': 'application/json'}
    _, _, text = anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=erika', kopf=kopf)
    kc_erika = json.loads(text)[0]
    kc_erika['requiredActions'] = ['webauthn-register']
    check('Testvorbereitung: erika soll einen Passkey einrichten', anfrage(f"{KC}/admin/realms/mitarbeiter/users/{kc_erika['id']}", 'PUT', json.dumps(kc_erika).encode(), kopf)[0] == 204)
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    cdp = ctx.new_cdp_session(pg); cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True,
             'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.on('dialog', lambda d: d.accept('Testschlüssel'))
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'erika'); pg.fill('#password', NUTZER['erika'][0]); pg.click('#kc-login')
    otp_eingeben(pg, 'erika')
    pg.wait_for_selector('#registerWebAuthn')
    check('Passkey-Einrichtung bei Keycloak angeboten', pg.is_visible('#registerWebAuthn'))
    pg.click('#registerWebAuthn'); pg.wait_for_selector('#db-grid .db-tile')
    _, _, text = anfrage(f"{KC}/admin/realms/mitarbeiter/users/{kc_erika['id']}/credentials", kopf={'Authorization': 'Bearer ' + kc_token()})
    arten = sorted(c['type'] for c in json.loads(text))
    check('Passkey bei Keycloak gespeichert (neben Passwort und Einmalcode)', 'webauthn' in arten, arten)
    pg.click('#r-abmelden'); pg.wait_for_url('**/dashboard/abgemeldet.html')
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'erika'); pg.fill('#password', NUTZER['erika'][0]); pg.click('#kc-login')
    pg.wait_for_selector('#authenticateWebAuthnButton')
    check('mit Passkey: zweiter Faktor per Passkey, kein Einmalcode verlangt', pg.locator('#otp').count() == 0)
    pg.click('#authenticateWebAuthnButton'); pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('Anmeldung mit Passkey: Stufe „mfa“, unser Server lässt sie zu', st.get('loggedIn') and st['user']['username'] == 'erika', st.get('user'))
    pg.screenshot(path=os.path.join(SH, 'oidc_passkey_dashboard.png'))
    ctx.close()

    # ── Realm-Einstellungen für den Betrieb ──
    _, _, text = anfrage(KC + '/admin/realms/mitarbeiter', kopf={'Authorization': 'Bearer ' + kc_token()})
    realm = json.loads(text)
    check('Anmeldeereignisse werden 30 Tage aufbewahrt (Datenschutz)', realm.get('eventsEnabled') and realm.get('eventsExpiration') == 2592000, realm.get('eventsExpiration'))
    _, _, text = anfrage(KC + '/admin/realms/mitarbeiter/authentication/required-actions', kopf={'Authorization': 'Bearer ' + kc_token()})
    aktiv = sorted(a['alias'] for a in json.loads(text) if a.get('enabled'))
    check('Pflichtaktionen: nur Passwort ändern, Einmalcode, Passkey', aktiv == sorted(['UPDATE_PASSWORD', 'CONFIGURE_TOTP', 'webauthn-register']), aktiv)
    check('neue Konten müssen den Einmalcode nicht automatisch einrichten', not any(a.get('defaultAction') for a in json.loads(text)), [a['alias'] for a in json.loads(text) if a.get('defaultAction')])

    # ── Konten über die Serverkonsole (deploy/anmeldung/konten.sh, Schritt 4) – zuletzt: löscht das Start-Konto ──
    ordner = tempfile.mkdtemp(prefix='konten-')
    with open(os.path.join(ordner, '.env'), 'w') as f:
        f.write("DOMAIN=angebot-stafl.de\n")
    os.makedirs(os.path.join(ordner, 'daten-anmeldung'), mode=0o700)
    start_datei = os.path.join(ordner, 'daten-anmeldung', 'einrichtung.env')   # Start-Konto wie von einrichten.sh
    with open(start_datei, 'w') as f:
        f.write(f"KC_BOOTSTRAP_ADMIN_USERNAME=verwaltung-ci\nKC_BOOTSTRAP_ADMIN_PASSWORD={GEHEIM['KC_ADMIN_PASSWORD']}\n")
    kc_dir = next(os.path.join(WORK, d) for d in sorted(os.listdir(WORK)) if os.path.isfile(os.path.join(WORK, d, 'bin', 'kcadm.sh')))
    umg = dict(os.environ, KCADM=f"env -u JAVA_TOOL_OPTIONS {kc_dir}/bin/kcadm.sh", KC_SERVER=KC)

    def konten(*args):
        r = subprocess.run(['sh', os.path.join(REPO, 'deploy', 'anmeldung', 'konten.sh'), *args], cwd=ordner, env=umg,
                           capture_output=True, text=True, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def env_datei():
        return dict(z.strip().split('=', 1) for z in open(os.path.join(ordner, '.env')) if '=' in z)

    code, aus = konten('anlegen', 'sven.start', 'sven@stafl.test', 'Sven', 'Start')
    check('Konsole: ohne Verwaltungskonto kein Anlegen (Hinweis auf „verwaltung“)', code == 1 and 'konten.sh verwaltung' in aus, aus)
    code, aus = konten('verwaltung')
    e = env_datei()
    check('Konsole: dauerhaftes Verwaltungskonto angelegt, Start-Konto gelöscht', code == 0 and 'angelegt:' in aus and 'gelöscht:' in aus, aus)
    check('Konsole: Datei mit dem Start-Konto gelöscht', not os.path.exists(start_datei))
    check('Konsole: Start-Konto aus .env entfernt, Verwaltungspasswort nur in .env (nie angezeigt)',
          not any(k.startswith('KC_BOOTSTRAP_') for k in e) and len(e.get('KC_VERWALTUNG_PASSWORD', '')) >= 40
          and e['KC_VERWALTUNG_PASSWORD'] not in aus and oct(os.stat(os.path.join(ordner, '.env')).st_mode)[-3:] == '600')
    code, _, text = anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung-ci', 'password': GEHEIM['KC_ADMIN_PASSWORD']}).encode(),
        {'Content-Type': 'application/x-www-form-urlencoded'})
    check('Konsole: Start-Konto kann sich nicht mehr anmelden', code in (400, 401) and 'access_token' not in text, (code, text[:120]))
    code, aus = konten('verwaltung')
    check('Konsole: „verwaltung“ erneut ausgeführt ändert nichts', code == 0 and 'vorhanden:' in aus and 'angelegt:' not in aus, aus)
    code, aus = konten('anlegen', 'Sven.Start', 'sven@stafl.test', 'Sven', 'Start')
    m = re.search(r'weitergeben\): (\S+)', aus)
    check('Konsole: Mitarbeiterkonto angelegt (Name klein wie im Eingabebereich), Startpasswort einmal angezeigt', code == 0 and m and len(m.group(1)) >= 12, aus)
    start_pw = m.group(1) if m else ''
    code, aus = konten('anlegen', 'sven.start', 'sven@stafl.test', 'Sven', 'Start')
    check('Konsole: doppeltes Konto abgelehnt', code == 1 and 'gibt es schon' in aus, aus)
    code, aus = konten('anlegen', 'x; rm -rf /', 'a@b.de', 'A', 'B')
    check('Konsole: ungültiger Benutzername abgelehnt', code == 1 and 'Benutzername' in aus, aus)
    code, aus = konten('liste')
    check('Konsole: Liste zeigt das neue Konto', code == 0 and 'sven.start,Sven,Start,sven@stafl.test,true' in aus, aus)

    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', start_pw); pg.click('#kc-login')
    pg.wait_for_selector('#password-new')
    check('erste Anmeldung mit Startpasswort: eigenes Passwort verlangt', 'UPDATE_PASSWORD' in pg.url, pg.url)
    pg.fill('#password-new', 'kurz'); pg.fill('#password-confirm', 'kurz'); pg.click('#kc-submit'); pg.wait_for_selector('#password-new')
    check('… zu kurzes Passwort abgelehnt (Richtlinie des Realms)', 'UPDATE_PASSWORD' in pg.url and pg.locator('#input-error-password, .kc-feedback-text, [id*=error]').count() > 0)
    pg.fill('#password-new', SVEN['eigen']); pg.fill('#password-confirm', SVEN['eigen']); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile')
    check('… danach ohne Einmalcode im Dashboard (für Bearbeiter nicht vorgeschrieben)', pg.url.startswith(D + '/dashboard/'), pg.url)
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… angemeldet und mit dem Mitarbeiterkonto verknüpft', st.get('loggedIn') and st['user']['username'] == 'sven.start', st.get('user'))
    code, aus = konten('sperren', 'sven.start')
    check('Konsole: Konto gesperrt', code == 0 and 'gesperrt' in aus, aus)
    # bis zu 15 s auf den Zustand warten (vorher wait_for_function mit Text-Prädikat: lieferte schon beim ersten Versuch
    # das Promise als „wahr“ und prüfte damit nichts; Nachprüfen per eval verbietet ohnehin die CSP)
    _status = []
    for _ in range(30):
        _status.append(pg.evaluate("fetch('../api/?action=status').then(r => r.status)"))
        if _status[-1] == 401:
            break
        pg.wait_for_timeout(500)
    check('… und sofort überall abgemeldet (Back-Channel-Logout)', _status[-1] == 401, _status)
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', SVEN['eigen']); pg.click('#kc-login')
    pg.wait_for_load_state()
    check('gesperrtes Konto: keine Anmeldung', pg.url.startswith(L) and pg.locator('#db-grid').count() == 0, pg.url)
    code, aus = konten('entsperren', 'sven.start')
    code2, aus2 = konten('startpasswort', 'sven.start')
    m = re.search(r'weitergeben\): (\S+)', aus2)
    check('Konsole: entsperrt, neues Startpasswort', code == 0 and code2 == 0 and m and 'überall abgemeldet' in aus2, aus + aus2)
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', m.group(1) if m else 'x'); pg.click('#kc-login')
    pg.wait_for_selector('#password-new')
    check('neues Startpasswort: danach eigenes Passwort verlangt', 'UPDATE_PASSWORD' in pg.url, pg.url)
    pg.fill('#password-new', SVEN['zweit']); pg.fill('#password-confirm', SVEN['zweit']); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile')
    ctx.close()
    # Automatische Sperre nach Fehlversuchen (Brute-Force-Schutz): entsperren hebt sie auf
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    for _ in range(6):
        pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', 'Falsch-Falsch-1'); pg.click('#kc-login')
        pg.wait_for_load_state()
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', SVEN['zweit']); pg.click('#kc-login')
    pg.wait_for_selector('#input-error-username, .kc-feedback-text')
    _m = pg.inner_text('.pf-v5-c-login__main')
    check('gesperrt nach Fehlversuchen: auch mit richtigem Passwort keine Anmeldung, Meldung erklärt die Sperre (ohne sie zu verraten)',
          pg.url.startswith(L) and 'Benutzername oder Passwort stimmt nicht' in _m and 'einige Minuten gesperrt' in _m, _m[:300])
    ctx.close()
    def vtoken_bf():   # das Start-Konto der Tests gibt es hier nicht mehr (konten.sh verwaltung)
        return json.loads(anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
            'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung', 'password': env_datei()['KC_VERWALTUNG_PASSWORD']}).encode(),
            {'Content-Type': 'application/x-www-form-urlencoded'})[2])['access_token']
    _, _, text = anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=sven.start', kopf={'Authorization': 'Bearer ' + vtoken_bf()})
    sid = json.loads(text)[0]['id']
    bf = lambda: json.loads(anfrage(f'{KC}/admin/realms/mitarbeiter/attack-detection/brute-force/users/{sid}', kopf={'Authorization': 'Bearer ' + vtoken_bf()})[2])
    vorher = bf()
    check('Fehlversuche: Konto automatisch vorübergehend gesperrt', vorher.get('disabled') is True and vorher.get('numFailures', 0) >= 1, vorher)
    code, aus = konten('entsperren', 'sven.start')
    nachher = bf()
    check('Konsole: entsperren hebt auch die automatische Sperre auf', code == 0 and 'Fehlversuchen' in aus and not nachher.get('disabled') and nachher.get('numFailures', 0) == 0, (aus, nachher))

    # Freiwillig eingerichteter Einmalcode (wie über „Konto“ auf der Anmeldeseite): wird danach immer abgefragt
    def vtoken():
        return json.loads(anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
            'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung', 'password': env_datei()['KC_VERWALTUNG_PASSWORD']}).encode(),
            {'Content-Type': 'application/x-www-form-urlencoded'})[2])['access_token']
    kopf = {'Authorization': 'Bearer ' + vtoken(), 'Content-Type': 'application/json'}
    kc_sven = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=sven.start', kopf=kopf)[2])[0]
    kc_sven['requiredActions'] = ['CONFIGURE_TOTP']
    anfrage(f"{KC}/admin/realms/mitarbeiter/users/{kc_sven['id']}", 'PUT', json.dumps(kc_sven).encode(), kopf)
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', SVEN['zweit']); pg.click('#kc-login')
    pg.wait_for_selector('#totpSecret', state='attached')
    _w = pg.text_content('#stafl-totp-alt') if pg.locator('#stafl-totp-alt').count() else ''
    check('Einrichtung des Einmalcodes: deutlicher Hinweis, alte Einträge in der App zu löschen', pg.is_visible('#stafl-totp-alt') and 'alte Einträge' in _w and 'löschen' in _w
          and 'STAFL-Plattform' in _w, _w)
    _t = pg.evaluate("() => { const f = document.querySelector('#totp'); return [f.autocomplete, f.inputMode, f.pattern, document.querySelector('#kc-page-title').textContent.trim()]; }")
    check('Einrichtung: Code-Feld mit autocomplete=one-time-code, Ziffernblock, 6 Ziffern; Titel „Einmalcode einrichten“',
          _t == ['one-time-code', 'numeric', '[0-9]{6}', 'Einmalcode einrichten'], _t)
    pg.set_viewport_size({'width': 390, 'height': 844})
    check('Einrichtung 390 px: kein waagerechtes Scrollen', not pg.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
    pg.screenshot(path=os.path.join(SH, 'oidc_einmalcode_einrichten_390.png'), full_page=True)
    pg.set_viewport_size({'width': 1280, 'height': 900})
    sven_otp = pg.get_attribute('#totpSecret', 'value')
    pg.fill('#totp', totp(sven_otp)); pg.fill('#userLabel', 'Telefon'); pg.click('#saveTOTPBtn')
    pg.wait_for_selector('#db-grid .db-tile')
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', SVEN['zweit']); pg.click('#kc-login')
    pg.wait_for_selector('#otp')
    check('freiwillig eingerichteter Einmalcode wird bei der Anmeldung abgefragt', pg.is_visible('#otp'))
    pg.fill('#otp', totp(sven_otp, 1)); pg.click('#kc-login'); pg.wait_for_selector('#db-grid .db-tile')
    ctx.close()
    # Diagnose (konten.sh pruefen): falscher Einmalcode erscheint als Ereignis, nur lesend, kein Geheimnis in der Ausgabe
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', SVEN['zweit']); pg.click('#kc-login')
    pg.wait_for_selector('#otp'); pg.fill('#otp', '000000' if totp(sven_otp, 1) != '000000' else '111111'); pg.click('#kc-login')
    pg.wait_for_selector('#otp')
    ctx.close()
    vorher = anfrage(f"{KC}/admin/realms/mitarbeiter/users/{kc_sven['id']}", kopf={'Authorization': 'Bearer ' + vtoken()})[2]
    code, aus = konten('pruefen', 'Sven.Start')
    check('Konsole pruefen: Konto aktiv, ein Einmalcode-Gerät mit Bezeichnung',
          code == 0 and "Konto 'sven.start': aktiv" in aus and aus.count('Einmalcode (App): eingerichtet') == 1 and '„Telefon“' in aus, aus)
    check('… falscher Einmalcode als Ereignis mit verständlicher Ursache',
          re.search(r'LOGIN_ERROR · Passwort oder Einmalcode falsch', aus) and 'Fehlversuche in Folge: 1' in aus, aus)
    check('… Regeln und Uhr angezeigt, kein Geheimnis des Einmalcodes', 'jeder Code nur einmal' in aus and 'Serveruhr:' in aus and sven_otp not in aus, aus)
    check('… ändert nichts am Konto', json.loads(vorher) == json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/users/{kc_sven['id']}", kopf={'Authorization': 'Bearer ' + vtoken()})[2]))
    check('… Anmeldeablauf: Passwort und Einmalcode (beide Stufen) melden ihre Anmeldemethode', "Passwort (Ebene" in aus and aus.count("Einmalcode (Ebene") >= 2
          and "meldet NICHTS" not in aus and "meldet 'otp', gültig 36000 s" in aus, aus)
    check('… alle Anwendungen mit Anmeldemethoden im Anmelde-Token', all(f'{c}: amr-Claim im Anmelde-Token' in aus for c in ('dashboard', 'angebot', 'verwaltung', 'bestand'))
          and 'FEHLT' not in aus, aus)
    code, aus = konten('entsperren', 'sven.start')   # Fehlversuch zurücksetzen, damit die folgenden Anmeldungen nicht in die Sperre laufen

    code, aus = konten('zuruecksetzen', 'sven.start')
    m = re.search(r'weitergeben\): (\S+)', aus)
    check('Konsole: zweiter Faktor zurückgesetzt (Handy verloren), neues Startpasswort', code == 0 and 'gelöscht' in aus and m, aus)
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'sven.start'); pg.fill('#password', m.group(1) if m else 'x'); pg.click('#kc-login')
    pg.wait_for_selector('#password-new')
    check('… alter Einmalcode nicht mehr abgefragt, eigenes Passwort verlangt', pg.locator('#otp').count() == 0 and 'UPDATE_PASSWORD' in pg.url, pg.url)
    pg.fill('#password-new', SVEN['dritt']); pg.fill('#password-confirm', SVEN['dritt']); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… danach wieder dasselbe Mitarbeiterkonto (Verknüpfung bleibt)', st.get('loggedIn') and st['user']['username'] == 'sven.start', st.get('user'))
    ctx.close()
    code, aus = konten('passkey', 'gibt-es-nicht')
    check('Konsole: unbekanntes Konto verständlich abgelehnt', code == 1 and 'gibt es in Keycloak nicht' in aus, aus)

    # ── Einladung per Mail (konten.sh mail-einrichten / einladen): Link statt Passwort, Postfach-Passwort nur im Tresor ──
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from postfach import Postfach
    pf = Postfach(POSTFACH['port'], POSTFACH['user'], POSTFACH['pass'])
    umg.update(APP_PHP=f"env WA_APP_DIR={WORK}/app MAIL_SMTP_HOST=127.0.0.1 MAIL_SMTP_PORT={POSTFACH['port']} MAIL_SMTP_SECURE=none "
                       f"MAIL_SMTP_USER={POSTFACH['user']} MAIL_SMTP_PASS={POSTFACH['pass']} MAIL_FROM=anmeldung@stafl.test MAIL_FROM_NAME=STAFL php",
               KC_VAULT_HOST_DIR=os.path.join(WORK, 'vault'), KC_BASEURL_BEHALTEN='1')
    os.symlink(os.path.join(REPO, 'deploy'), os.path.join(ordner, 'deploy'))   # app-abfrage.php relativ zum Installationsordner

    def warte_mail(adresse, anzahl=1):
        for _ in range(60):
            if len(pf.an(adresse)) >= anzahl: return pf.an(adresse)[anzahl - 1]
            time.sleep(0.5)
        return None

    code, aus = konten('einladen', 'eva.einladung')
    check('Einladung: ohne eingerichteten Mailversand abgelehnt', code == 1 and 'mail-einrichten' in aus, aus)
    code, aus = konten('passwort-vergessen', 'an')
    check('Passwort vergessen: ohne eingerichteten Mailversand nicht einschaltbar', code == 1 and 'mail-einrichten' in aus, aus)
    code, aus = konten('passwort-vergessen', 'status')
    check('… Status wie bisher im Betrieb: aus, Keycloak-Standardablauf (nicht abgesichert), Mailversand fehlt', code == 0 and 'Passwort vergessen: aus' in aus
          and 'NICHT abgesichert' in aus and 'Mailversand der Anmeldung: fehlt' in aus, aus)
    code, aus = konten('mail-einrichten', 'pruefung@stafl.test')
    tresor = os.path.join(WORK, 'vault', 'mitarbeiter_smtp__password')
    check('Mailversand eingerichtet, Testmail angekommen', code == 0 and warte_mail('pruefung@stafl.test') is not None, aus)
    check('Postfach-Passwort nur in der Tresor-Datei (nur Besitzer), nie in der Ausgabe',
          open(tresor).read() == POSTFACH['pass'] and oct(os.stat(tresor).st_mode)[-3:] == '600' and POSTFACH['pass'] not in aus)
    vtok = json.loads(anfrage(KC + '/realms/master/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'password', 'client_id': 'admin-cli', 'username': 'verwaltung', 'password': env_datei()['KC_VERWALTUNG_PASSWORD']}).encode(),
        {'Content-Type': 'application/x-www-form-urlencoded'})[2])['access_token']
    smtp = json.loads(anfrage(KC + '/admin/realms/mitarbeiter', kopf={'Authorization': 'Bearer ' + vtok})[2]).get('smtpServer', {})
    check('Keycloak-Datenbank kennt nur den Verweis auf den Tresor (nicht in der Sicherung)', smtp.get('password') == '${vault.smtp_password}' and smtp.get('host') == '127.0.0.1', smtp)
    check('Postfach mit den Zugangsdaten der Anwendung angemeldet', (POSTFACH['user'], True) in pf.anmeldungen and not any(not ok for _, ok in pf.anmeldungen), pf.anmeldungen)
    code, aus = konten('einladen', 'ohne.konto', 'ohne@stafl.test', 'Ohne', 'Konto')
    check('Einladung ohne Mitarbeiterkonto im Eingabebereich abgelehnt', code == 1 and 'kein Mitarbeiterkonto' in aus and not pf.an('ohne@stafl.test'), aus)
    code, aus = konten('einladen', 'Eva.Einladung', 'eva@stafl.test', 'Eva', 'Einladung')
    m = warte_mail('eva@stafl.test')
    link = re.search(r'https://login\.stafl\.test:8443/realms/mitarbeiter/login-actions/action-token\?key=\S+', m['text']).group(0) if m else ''
    check('Einladung verschickt: Mail mit Link, ohne Passwort, nur „Passwort festlegen“', code == 0 and link and 'Passwort festlegen' in m['text'] and 'Mehrfachauthentifizierung' not in m['text']
          and m['von'] == 'anmeldung@stafl.test', (aus, m and m['text'][:300]))
    check('Einladung im STAFL-Design: Betreff, Überschrift, Benutzername, Knopf mit Link, Schritte; Textfassung mit Link',
          m and m['betreff'] == 'Ihr Zugang zur STAFL-Plattform – Passwort festlegen' and 'Ihr Zugang zur STAFL-Plattform' in m['html']
          and 'Ihr Benutzername' in m['html'] and 'eva.einladung' in m['html'] and 'Passwort festlegen &rarr;' in m['html']
          and 'So geht es weiter' in m['html'] and 'action-token' in m['html'] and 'Guten Tag Eva,' in m['text'] and 'Ihr Benutzername: eva.einladung' in m['text']
          and 'Ihr Administrator hat Sie aufgefordert' not in m['text'], (m and m['betreff'], m and m['text'][:300]))
    check('Einladung ohne Bilder und ohne nachgeladene Inhalte', m and '<img' not in m['html'].lower() and 'src=' not in m['html'].lower())
    if m and m['html']:
        with open(os.path.join(SH, 'oidc_einladung_mail.html'), 'w', encoding='utf-8') as _f:
            _f.write(m['html'])
    code, aus = konten('einladen', 'eva.einladung', 'eva@stafl.test', 'Eva', 'Einladung')
    check('vorhandenes Konto nicht doppelt angelegt (Hinweis auf erneutes Senden)', code == 1 and 'gibt es schon' in aus, aus)
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(link); pg.wait_for_selector('a[href*="action-token"], #password-new')
    if pg.locator('#password-new').count() == 0:
        pg.click('a[href*="action-token"]'); pg.wait_for_selector('#password-new')
    check('Link aus der Einladung: eigenes Passwort festlegen', 'UPDATE_PASSWORD' in pg.url, pg.url)
    pg.fill('#password-new', SVEN['eva']); pg.fill('#password-confirm', SVEN['eva']); pg.click('#kc-submit')
    pg.wait_for_selector('a[href="https://dashboard.stafl.test:8443/"]')
    check('… danach Konto aktualisiert (ohne Einmalcode), Rückweg zum Dashboard', 'aktualisiert' in pg.inner_text('body') and pg.locator('#totpSecret').count() == 0)
    pg.click('a[href="https://dashboard.stafl.test:8443/"]')
    pg.wait_for_selector('#db-grid .db-tile, #username, #otp')
    if pg.locator('#username').count():
        pg.fill('#username', 'eva.einladung'); pg.fill('#password', SVEN['eva']); pg.click('#kc-login'); pg.wait_for_selector('#db-grid .db-tile, #otp')
    pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… im Dashboard angemeldet, mit dem Mitarbeiterkonto verknüpft', st.get('loggedIn') and st['user']['username'] == 'eva.einladung', st.get('user'))
    pg.screenshot(path=os.path.join(SH, 'oidc_einladung_dashboard.png'))
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = ctx.new_page()
    pg.goto(link); pg.wait_for_load_state()
    check('Link aus der Einladung nur einmal verwendbar', pg.locator('#password-new').count() == 0 and pg.url.startswith(L), pg.url)
    ctx.close()
    code, aus = konten('einladen', 'eva.einladung')
    m2 = warte_mail('eva@stafl.test', 2)
    check('erneute Einladung: wieder nur „Passwort festlegen“', code == 0 and m2 and 'Passwort festlegen' in m2['text'] and 'Mehrfachauthentifizierung' not in m2['text'], (aus, m2 and m2['text'][:200]))

    # ── Stand 16 (ADR-007 Stufe 1b): Gruppe anwendungskonten abgleichen – Konten der Mitarbeiter ohne Administratorrolle ──
    def kc_mitglied(n):
        _k = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=' + n, kopf={'Authorization': 'Bearer ' + vtoken()})[2] or '[]')
        return bool(_k) and '/anwendungskonten' in [g.get('path') for g in json.loads(anfrage(
            f"{KC}/admin/realms/mitarbeiter/users/{_k[0]['id']}/groups", kopf={'Authorization': 'Bearer ' + vtoken()})[2] or '[]')]
    check('Einladung aus der Konsole: neues Konto gleich in der Gruppe (Bearbeiterin)', kc_mitglied('eva.einladung'))
    code, aus = konten('gruppe-abgleichen')
    check('Konsole gruppe-abgleichen: Bearbeiter aufgenommen, Administratoren und Konten ohne Mitarbeiter nicht',
          code == 0 and "aufgenommen: Konto 'erika'" in aus and "aufgenommen: Konto 'neu'" in aus and 'Gruppe anwendungskonten:' in aus
          and not any(f"Konto '{n}'" in aus for n in ('admin', 'chef', 'fremd')), aus)
    check('… Mitglieder in Keycloak: erika und neu ja; admin, chef und fremd nein',
          kc_mitglied('erika') and kc_mitglied('neu') and not any(kc_mitglied(n) for n in ('admin', 'chef', 'fremd')))
    code, aus = konten('gruppe-abgleichen')
    check('… erneut ausgeführt ändert nichts', code == 0 and 'aufgenommen:' not in aus and 'entfernt:' not in aus, aus)

    # ── Mitarbeiterkonten aus der Verwaltung (Stand 8, lib/anmeldekonten.php): EIN Passwort – das der zentralen Anmeldung ──
    KIM = {'eigen': 'Kim-Eigenes-Kennwort-1', 'zweit': 'Kim-Zweites-Kennwort-2'}
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(W + '/admin/'); anmelden(pg, 'admin'); pg.wait_for_selector('#screen-editor:not([hidden])')
    post = "([a, b]) => fetch('../api/?action=status').then(r => r.json()).then(s => fetch('../api/?action=' + a, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf}, body: JSON.stringify(b)})).then(async r => [r.status, await r.json().catch(() => ({}))])"
    hole = "id => fetch('../api/?action=anmeldekonto&id=' + encodeURIComponent(id)).then(async r => [r.status, await r.json().catch(() => ({}))])"
    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Kim', 'nachname': 'Konto', 'username': 'kim.konto', 'email': 'kim@stafl.test', 'rollen': ['editor'], 'active': True, 'password': 'Lokales-Kennwort-99'}])
    check('Verwaltung (zentrale Anmeldung): kein Passwort der Anwendung mehr (422 mit Hinweis)', code == 422 and 'zentrale Anmeldung' in j.get('error', ''), (code, j))
    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Kim', 'nachname': 'Konto', 'username': 'kim.konto', 'email': 'kim@stafl.test', 'rollen': ['editor'], 'active': True}])
    kim = j.get('user', {}).get('id', '')
    check('… Mitarbeiter ohne Passwort angelegt (Passwort vergibt Keycloak)', code == 200 and kim and j['user']['mustChange'] is False, (code, j))
    code, j = pg.evaluate(hole, kim)
    check('Zustand: eingerichtet, noch kein Konto in Keycloak', code == 200 and j['konto'].get('eingerichtet') is True and j['konto'].get('vorhanden') is False, (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'anlegen'}])
    check('Konto anlegen: vorhanden, verknüpft, muss Passwort festlegen', code == 200 and j['konto'].get('vorhanden') and j['konto'].get('verknuepft')
          and j['konto'].get('passwortAendern') and j['konto'].get('email') == 'kim@stafl.test', (code, j))
    check('… Verknüpfung (oidcSub) im Mitarbeiterkonto gesetzt', bool(nutzer_roh()['kim.konto'].get('oidcSub')))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'anlegen'}])
    check('… zweites Anlegen abgelehnt (409)', code == 409, (code, j))
    # Oberfläche: Abschnitt „Zentrale Anmeldung“ statt Passwortfeld, Passwort setzen
    pg.click('#vt-users'); pg.wait_for_selector(f'#view-users tr[data-uid="{kim}"]')
    check('Liste: kein irreführendes „muss Passwort ändern“ der Anwendung', 'muss Passwort ändern' not in pg.inner_text(f'#view-users tr[data-uid="{kim}"]'))
    pg.click(f'#view-users tr[data-uid="{kim}"]'); pg.wait_for_selector('#ka-knoepfe [data-ka="pw-auf"]')
    check('Dialog: Abschnitt „Zentrale Anmeldung“ mit Zustand, ohne Passwort der Anwendung', pg.locator('#user-body [name=password]').count() == 0
          and pg.locator('#user-body [name=mustChange]').count() == 0 and 'Passwort gesetzt' not in pg.inner_text('#ka-status') and 'eigenes Passwort festlegen' in pg.inner_text('#ka-status'), pg.inner_text('#ka'))
    pg.click('#ka-knoepfe [data-ka="pw-auf"]'); pg.click('#ka-pw [data-ka="gen"]')
    kim_start = pg.input_value('#user-body [name=ka_pw]')
    pg.screenshot(path=os.path.join(SH, 'oidc_anmeldekonto_1280.png'))
    pg.click('#ka-pw [data-ka="passwort"]'); pg.wait_for_selector('#ka-meldung.st-ok')
    check('Oberfläche: Passwort gesetzt (Vorschlag, muss geändert werden), Zustand aktualisiert', len(kim_start) >= 16 and 'Passwort gesetzt' in pg.inner_text('#ka-status')
          and 'eigenes Passwort festlegen' in pg.inner_text('#ka-status'), pg.inner_text('#ka'))
    check('… Protokoll ohne Passwort', any('Passwort für „kim.konto“ in der zentralen Anmeldung gesetzt' in str(e) for e in protokoll_roh())
          and kim_start not in json.dumps(protokoll_roh(), ensure_ascii=False) and kim_start not in open(os.path.join(WORK, 'app', 'data', 'nutzer.php'), encoding='utf-8').read())
    pg.set_viewport_size({'width': 390, 'height': 844})
    check('Dialog 390 px: kein waagerechtes Scrollen', pg.evaluate("document.querySelector('#dlg-user').scrollWidth <= document.querySelector('#dlg-user').clientWidth + 1"))
    pg.locator('#ka').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'oidc_anmeldekonto_390.png'))
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#dlg-user [data-close]')
    # Freischalten = Einladung: neuer Mitarbeiter mit Anmeldung und E-Mail → Konto in Keycloak und Mail zum Passwort-Festlegen
    pg.click('#user-add'); pg.wait_for_selector('#dlg-user[open] [name="vorname"]')
    pg.fill('#user-body [name="vorname"]', 'Lea'); pg.fill('#user-body [name="nachname"]', 'Einladung'); pg.fill('#user-body [name="email"]', 'lea@stafl.test')
    if not pg.locator('#user-body [name="rollen"]:checked').count():
        pg.check('#user-body [name="rollen"][value="editor"]')
    check('Neuer Mitarbeiter (zentrale Anmeldung): Hinweis auf die Einladung statt Passwortfeld',
          'Einladung zum Passwort-Festlegen' in pg.inner_text('#user-body') and pg.locator('#user-body [name=password]').count() == 0)
    pg.click('#user-body [type="submit"]')
    pg.wait_for_selector('#ka-meldung.st-ok', timeout=30000)
    lea = nutzer_roh().get('lea-einladung', {})
    m4 = warte_mail('lea@stafl.test')
    check('… beim Anlegen: Konto in Keycloak angelegt und verknüpft, Einladung verschickt', bool(lea.get('oidcSub')) and 'Einladung an lea@stafl.test' in pg.inner_text('#ka-meldung')
          and m4 and 'action-token' in m4['text'] and 'Ihr Benutzername: lea-einladung' in m4['text'] and 'Guten Tag Lea,' in m4['text'],
          (pg.inner_text('#ka-meldung'), lea.get('username'), m4 and m4['text'][:200]))
    check('… Zustand: Konto aktiv, noch kein Passwort (legt Lea selbst fest)', 'noch kein Passwort' in pg.inner_text('#ka-status') or 'eigenes Passwort festlegen' in pg.inner_text('#ka-status'), pg.inner_text('#ka-status'))
    check('… Protokoll: angelegt und Einladung geschickt', any('Konto „lea-einladung“ in der zentralen Anmeldung angelegt' in str(e) for e in protokoll_roh())
          and any('Einladung (Link zum Passwort-Festlegen) an „lea-einladung“' in str(e) for e in protokoll_roh()))
    pg.screenshot(path=os.path.join(SH, 'oidc_einladung_verwaltung_1280.png'))
    pg.click('#dlg-user [data-close]')
    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Ole', 'nachname': 'Ohnemail', 'username': 'ole.ohnemail', 'email': '', 'rollen': ['editor'], 'active': True}])
    ole = j.get('user', {}).get('id', '')
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': ole, 'was': 'anlegen', 'einladen': True}])
    check('Anlegen mit Einladung ohne E-Mail: Konto angelegt, Einladung mit Hinweis abgelehnt', code == 200 and j['konto'].get('vorhanden') and not j.get('an')
          and 'keine E-Mail-Adresse' in j.get('einladungFehler', ''), (code, j))
    c2 = br.new_context(ignore_https_errors=True); p2 = eigene_seite(c2.new_page())
    p2.goto(D + '/'); p2.wait_for_selector('#username'); p2.fill('#username', 'kim.konto'); p2.fill('#password', kim_start); p2.click('#kc-login')
    p2.wait_for_selector('#password-new')
    check('Anmeldung mit dem aus der Verwaltung gesetzten Passwort: eigenes Passwort verlangt', 'UPDATE_PASSWORD' in p2.url, p2.url)
    p2.fill('#password-new', KIM['eigen']); p2.fill('#password-confirm', KIM['eigen']); p2.click('#kc-submit'); p2.wait_for_selector('#db-grid .db-tile')
    st = p2.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… danach im Dashboard, mit dem Mitarbeiterkonto (Verknüpfung über die ID)', st.get('loggedIn') and st['user']['username'] == 'kim.konto', st.get('user'))
    _ll = nutzer_roh()['kim.konto'].get('lastLogin') or ''
    _alter = time.time() - calendar.timegm(time.strptime(_ll, '%Y-%m-%dT%H:%M:%SZ')) if _ll else None
    check('… letzte Anmeldung am Mitarbeiterkonto = Anmeldung bei Keycloak (ungenutzte Zugänge, Modul Sicherheit)', _alter is not None and -5 < _alter < 300, (_ll, _alter))
    c2.close()
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'passwort', 'passwort': KIM['eigen'], 'aendern': False}])
    check('Passwortregeln von Keycloak verständlich (kürzlich verwendet → 422)', code == 422 and 'kürzlich' in j.get('error', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'passwort', 'passwort': 'kurz'}])
    check('zu kurzes Passwort: 422', code == 422, (code, j))
    # Sperre nach Fehlversuchen: in der Verwaltung sichtbar und aufhebbar
    c2 = br.new_context(ignore_https_errors=True); p2 = c2.new_page()
    for _ in range(6):
        fehlversuch_abstand()
        p2.goto(D + '/'); p2.wait_for_selector('#username'); p2.fill('#username', 'kim.konto'); p2.fill('#password', 'Falsch-Falsch-1'); p2.click('#kc-login')
        p2.wait_for_load_state(); FEHLVERSUCH[0] = time.time()
    c2.close()
    code, j = pg.evaluate(hole, kim)
    check('Zustand: vorübergehend gesperrt mit Zahl der Fehlversuche', code == 200 and j['konto'].get('gesperrt') is True and j['konto'].get('fehlversuche', 0) >= 1, j)
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'entsperren'}])
    check('Entsperren aus der Verwaltung', code == 200 and j['konto'].get('gesperrt') is False and j['konto'].get('fehlversuche') == 0, (code, j))
    c2 = br.new_context(ignore_https_errors=True); p2 = c2.new_page()
    p2.goto(D + '/'); p2.wait_for_selector('#username'); p2.fill('#username', 'kim.konto'); p2.fill('#password', KIM['eigen']); p2.click('#kc-login')
    p2.wait_for_selector('#db-grid .db-tile')
    check('… danach Anmeldung mit dem eigenen Passwort wieder möglich', p2.url.startswith(D + '/dashboard/'), p2.url)
    c2.close()
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'link'}])
    m3 = warte_mail('kim@stafl.test')
    check('Link zum Passwort-Festlegen per Mail (über Keycloak, nur „Passwort aktualisieren“)', code == 200 and j.get('an') == 'kim@stafl.test' and m3
          and 'Passwort festlegen' in m3['text'] and 'action-token' in m3['text'] and 'kim.konto' in m3['text'], (code, j, m3 and m3['text'][:200]))
    # Zweiter Faktor bleibt beim Zurücksetzen (Pflicht-Konten bleiben geschützt)
    erika_id = nutzer_roh()['erika']['id']
    code, j = pg.evaluate(hole, erika_id)
    vor = j.get('konto', {})
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': erika_id, 'was': 'passwort', 'passwort': 'Erika-Neues-Kennwort-7'}])
    check('Passwort setzen: Einmalcode bleibt eingerichtet', code == 200 and vor.get('einmalcode', 0) >= 1 and j['konto'].get('einmalcode') == vor.get('einmalcode'), (vor, j))
    # Administratoren und Pflicht-Konten: Passwort nur vorübergehend (Sicherheitsdurchsicht 26.10.2026)
    V3 = Legacy()   # frische Anmeldung: Bestätigung für user_save gültig (wie V2 oben)
    V3.call('login', {'username': 'admin', 'password': PW_ALT})
    code_p, j_p = V3.call('user_save', {'id': erika_id, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'twofaPflicht': True})
    check('Vorbereitung: Zwei-Faktor-Pflicht für erika gesetzt', code_p == 200 and nutzer_roh()['erika'].get('twofaPflicht') is True, (code_p, j_p))
    code, j = pg.evaluate(hole, erika_id)
    check('Pflicht-Konto (zweiter Faktor verpflichtend): Passwort nur vorübergehend', code == 200 and j['konto'].get('nurTemporaer') is True, (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': erika_id, 'was': 'passwort', 'passwort': 'Erika-Drittes-Kennwort-9', 'aendern': False}])
    check('… „dauerhaft“ wird übergangen: muss bei der nächsten Anmeldung ein eigenes festlegen', code == 200 and j.get('temporaer') is True
          and j['konto'].get('passwortAendern') is True, (code, j))
    V3.call('user_save', {'id': erika_id, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'twofaPflicht': False})
    # Einmalcode ohne Pflicht: Datum und „freiwillig“ im Zustand, aus der Verwaltung entfernbar (Befund Inhaber 28.12.2026)
    code, j = pg.evaluate(hole, erika_id)
    check('Zustand Einmalcode: Datum der Einrichtung, 2FA-Pflicht aus', code == 200 and j['konto'].get('einmalcode', 0) >= 1
          and re.match(r'^\d{4}-\d\d-\d\dT', j['konto'].get('einmalcodeSeit') or '') and j['konto'].get('zweiFaktorPflicht') is False, (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': erika_id, 'was': 'einmalcode'}])
    check('Einmalcode entfernen: in Keycloak gelöscht, Passwort bleibt', code == 200 and j.get('entfernt', 0) >= 1 and j['konto'].get('einmalcode') == 0
          and j['konto'].get('einmalcodeSeit') is None and j['konto'].get('passwort') is True, (code, j))
    check('… im Protokoll', any('Einmalcode von „erika“ in der zentralen Anmeldung entfernt' in str(e) for e in protokoll_roh()))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': erika_id, 'was': 'einmalcode'}])
    check('… erneut: 422 „kein Einmalcode eingerichtet“', code == 422 and 'kein Einmalcode' in j.get('error', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': nutzer_roh()['chef']['id'], 'was': 'einmalcode'}])
    check('… Administrator: nur Serverkonsole (403)', code == 403 and 'Serverkonsole' in j.get('error', ''), (code, j))
    code, j = pg.evaluate(hole, kim)
    check('normales Konto: Wahl bleibt', code == 200 and j['konto'].get('nurTemporaer') is False, (code, j))
    c2 = br.new_context(ignore_https_errors=True); p2 = eigene_seite(c2.new_page())
    p2.goto(D + '/'); p2.wait_for_selector('#username'); p2.fill('#username', 'kim.konto'); p2.fill('#password', KIM['eigen']); p2.click('#kc-login')
    p2.wait_for_selector('#db-grid .db-tile')
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'passwort', 'passwort': KIM['zweit'], 'aendern': False}])
    check('neues Passwort: laufende Sitzung sofort beendet', p2.evaluate("fetch('../api/?action=status').then(r => r.json()).then(j => !!j.loggedIn, () => false)") is False)
    p2.goto(D + '/'); p2.wait_for_selector('#password')
    check('… auch die Sitzung der zentralen Anmeldung: Passwort wird wieder verlangt', p2.url.startswith(L), p2.url)
    check('… im Protokoll', any('Passwort für „kim.konto“' in str(e) and 'überall abgemeldet' in str(e) for e in protokoll_roh()))
    c2.close()
    check('… dauerhaft gesetzt (kein eigenes Passwort verlangt)', code == 200 and j.get('temporaer') is False and j['konto'].get('passwortAendern') is False, (code, j))
    check('… über die Verwaltung angelegte Konten stehen in der Gruppe (Kim, Lea, Ole)', all(kc_mitglied(n) for n in ('kim.konto', 'lea-einladung', 'ole.ohnemail')))

    # ── Stand 16: Konten von Administratoren nur über die Serverkonsole ──
    chef_id = nutzer_roh()['chef']['id']
    code, j = pg.evaluate(hole, chef_id)
    check('Administrator „chef“: Zustand lesbar, nicht über die Verwaltung änderbar (Befehl der Serverkonsole genannt)',
          code == 200 and j['konto'].get('vorhanden') is True and j['konto'].get('verwaltbar') is False and j['konto'].get('admin') is True
          and 'konten.sh startpasswort chef' in j['konto'].get('hinweis', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': chef_id, 'was': 'passwort', 'passwort': 'Fremd-Gesetzt-Kennwort-2'}])
    code2, j2 = pg.evaluate(post, ['anmeldekonto_aendern', {'id': chef_id, 'was': 'entsperren'}])
    check('… Passwort setzen und Entsperren abgelehnt (403, Hinweis auf die Serverkonsole)', code == 403 and code2 == 403
          and 'Serverkonsole' in j.get('error', '') and 'Serverkonsole' in j2.get('error', ''), (code, j, code2, j2))
    pg.click('#vt-users'); pg.wait_for_selector(f'#view-users tr[data-uid="{chef_id}"]')
    pg.click(f'#view-users tr[data-uid="{chef_id}"]'); pg.wait_for_selector('#ka-status:has-text("Serverkonsole")')
    check('Dialog Administrator: keine Knöpfe (Passwort, Link, Entsperren), Hinweis mit Befehl',
          pg.locator('#ka-knoepfe button').count() == 0 and 'konten.sh startpasswort chef' in pg.inner_text('#ka-status'), pg.inner_text('#ka'))
    pg.locator('#ka').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'oidc_anmeldekonto_admin_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844})
    check('… 390 px: kein waagerechtes Scrollen', pg.evaluate("document.querySelector('#dlg-user').scrollWidth <= document.querySelector('#dlg-user').clientWidth + 1"))
    pg.locator('#ka').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'oidc_anmeldekonto_admin_390.png'))
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#dlg-user [data-close]')
    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Bea', 'nachname': 'Boss', 'username': 'bea.boss', 'email': 'bea@stafl.test', 'rollen': ['admin'], 'active': True}])
    bea = j.get('user', {}).get('id', '')
    code, j = pg.evaluate(hole, bea)
    check('Neuer Administrator ohne Konto: kein „Konto anlegen“, Befehl der Serverkonsole genannt', bool(bea) and code == 200
          and j['konto'].get('vorhanden') is False and j['konto'].get('anlegbar') is False and 'konten.sh einladen bea.boss' in j['konto'].get('hinweis', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': bea, 'was': 'anlegen', 'einladen': True}])
    _bea_kc = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=bea.boss', kopf={'Authorization': 'Bearer ' + vtoken()})[2] or '[]')
    check('… Anlegen über die Verwaltung abgelehnt (403), kein Konto in Keycloak', code == 403 and 'Serverkonsole' in j.get('error', '') and not _bea_kc, (code, j))
    # Angriff mit dem Geheimnis des Clients „konten“: Konto mit dem Namen des noch nicht verknüpften Administrators in der Gruppe
    # anlegen, Passwort setzen, anmelden → abgelehnt (lib/oidc.php, oidc_admin_konto_pruefen), keine Verknüpfung
    _ktok = json.loads(anfrage(KC + '/realms/mitarbeiter/protocol/openid-connect/token', 'POST', urllib.parse.urlencode({
        'grant_type': 'client_credentials', 'client_id': 'konten', 'client_secret': GEHEIM['OIDC_SECRET_KONTEN']}).encode(),
        {'Content-Type': 'application/x-www-form-urlencoded'})[2]).get('access_token', '')
    _kk = {'Authorization': 'Bearer ' + _ktok, 'Content-Type': 'application/json'}
    ANGRIFF_PW = 'Angreifer-Kennwort-CI-7'   # nur Testumgebung
    _c1 = anfrage(KC + '/admin/realms/mitarbeiter/users', 'POST', json.dumps({'username': 'bea.boss', 'enabled': True, 'email': 'angreifer@stafl.test',
        'emailVerified': True, 'firstName': 'Bea', 'lastName': 'Boss', 'groups': ['/anwendungskonten']}).encode(), _kk)[0]
    _bid = (json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=bea.boss', kopf={'Authorization': 'Bearer ' + vtoken()})[2] or '[{}]') or [{}])[0].get('id', '')
    _c2 = anfrage(f'{KC}/admin/realms/mitarbeiter/users/{_bid}/reset-password', 'PUT', json.dumps({'type': 'password', 'value': ANGRIFF_PW, 'temporary': False}).encode(), _kk)[0]
    ca = br.new_context(ignore_https_errors=True); pa = eigene_seite(ca.new_page())
    pa.goto(D + '/'); pa.wait_for_selector('#username'); pa.fill('#username', 'bea.boss'); pa.fill('#password', ANGRIFF_PW); pa.click('#kc-login')
    pa.wait_for_selector('#db-err:not([hidden])')
    check('Angriff (Konto mit dem Namen eines Administrators über den Client „konten“): Anmeldung abgelehnt, keine Verknüpfung, protokolliert',
          _c1 == 201 and _c2 == 204 and 'gruppe-abgleichen' in pa.text_content('#db-err') and pa.is_hidden('#db-bereich')
          and not nutzer_roh()['bea.boss'].get('oidcSub') and any('mit einem Konto der Gruppe anwendungskonten abgelehnt' in str(e) for e in protokoll_roh()),
          (_c1, _c2, pa.text_content('#db-err'), nutzer_roh()['bea.boss'].get('oidcSub')))
    ca.close()
    check('… das Konto in der Gruppe löscht die Verwaltung wieder (Aufräumen)', anfrage(f'{KC}/admin/realms/mitarbeiter/users/{_bid}', 'DELETE', None, _kk)[0] == 204)
    # Beförderung: Erikas Konto steht noch in der Gruppe – als Administratorin erst nach konten.sh gruppe-abgleichen
    V4 = Legacy()
    V4.call('login', {'username': 'admin', 'password': PW_ALT})
    code_p, j_p = V4.call('user_save', {'id': erika_id, 'name': 'Erika Editor', 'username': 'erika', 'role': 'admin', 'active': True})
    code, j = pg.evaluate(hole, erika_id)
    check('Befördert (Konto noch in der Gruppe): Verwaltung ändert es nicht mehr und warnt mit Befehl', code_p == 200 and code == 200
          and j['konto'].get('verwaltbar') is False and j['konto'].get('warnung') is True and 'gruppe-abgleichen' in j['konto'].get('hinweis', ''), (code_p, j_p, j))
    # Anmeldung eines Administrators, dessen Konto noch in der Gruppe steht – nachgestellt mit „chef“ (Einmalcode oben eingerichtet):
    # Konto wie die Serverkonsole in die Gruppe legen, anmelden → abgelehnt; konten.sh gruppe-abgleichen chef nimmt es wieder heraus
    _vk = {'Authorization': 'Bearer ' + vtoken(), 'Content-Type': 'application/json'}
    _chef_kc = (json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=chef', kopf=_vk)[2] or '[{}]') or [{}])[0].get('id', '')
    _g16 = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/group-by-path/anwendungskonten', kopf=_vk)[2] or '{}').get('id', '')
    _ca = anfrage(f'{KC}/admin/realms/mitarbeiter/users/{_chef_kc}/groups/{_g16}', 'PUT', b'', _vk)[0]
    c4 = br.new_context(ignore_https_errors=True); p4 = eigene_seite(c4.new_page())
    p4.goto(D + '/'); p4.wait_for_selector('#username'); p4.fill('#username', 'chef'); p4.fill('#password', NUTZER['chef'][0]); p4.click('#kc-login')
    _seite = ''
    try:
        p4.wait_for_selector('#otp', timeout=15000); p4.fill('#otp', totp(chef_otp)); p4.click('#kc-login')
        p4.wait_for_selector('#db-err:not([hidden])', timeout=20000)
    except Exception as _e:   # Anmeldeseite festhalten statt abzubrechen (Fehlersuche)
        _seite = f'{type(_e).__name__}: {p4.url} {p4.inner_text("body")[:300]}'
    _db_err = p4.text_content('#db-err') if p4.locator('#db-err').count() else ''
    check('Administrator mit einem Konto der Gruppe: Anmeldung abgelehnt (Hinweis gruppe-abgleichen)', _ca == 204 and not _seite
          and 'gruppe-abgleichen' in (_db_err or '') and p4.is_hidden('#db-bereich'), (_ca, _seite, _db_err))
    c4.close()
    code, aus = konten('gruppe-abgleichen', 'chef')
    check('… konten.sh gruppe-abgleichen chef nimmt das Administratorkonto heraus', code == 0 and "entfernt:  Konto 'chef'" in aus and 'Administrator' in aus
          and not kc_mitglied('chef'), aus)
    code, aus = konten('gruppe-abgleichen', 'erika')
    check('Konsole gruppe-abgleichen erika: als Administratorin aus der Gruppe entfernt', code == 0 and "entfernt:  Konto 'erika'" in aus and 'Administrator' in aus
          and not kc_mitglied('erika'), aus)
    code_p, j_p = V4.call('user_save', {'id': erika_id, 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True})
    code, aus = konten('gruppe-abgleichen', 'erika')
    check('… zurückgestuft: wieder aufgenommen', code_p == 200 and code == 0 and "aufgenommen: Konto 'erika'" in aus and kc_mitglied('erika'), (code_p, aus))

    # ── Ablauf und Beenden von Sitzungen auf Keycloak-Hosts (Sicherheitsdurchsicht 26.10.2026): keine stille neue Sitzung ──
    ck = br.new_context(ignore_https_errors=True); pk = eigene_seite(ck.new_page())
    pk.goto(D + '/'); pk.wait_for_selector('#username'); pk.fill('#username', 'kim.konto'); pk.fill('#password', KIM['zweit']); pk.click('#kc-login')
    pk.wait_for_selector('#db-grid .db-tile')
    stat = "fetch('../api/?action=status').then(async r => [r.status, await r.json().catch(() => ({}))])"
    code, j = pk.evaluate(stat)
    check('Sitzungen: Kim im Dashboard angemeldet', code == 200 and j.get('loggedIn'), (code, j))
    # Abmelden nach Inaktivität gilt über alle Adressen zusammen (04.11.2026): letzte Aktivität je Anmeldung bei Keycloak im
    # Dokument oidc-aktivitaet. Inaktivität nachgestellt (sonst 8 Stunden warten): Kims Eintrag zurückdrehen.
    def doc_roh(name):
        p_ = os.path.join(WORK, 'app', 'data', name + '.php')
        if not os.path.exists(p_):
            return {}
        r_ = open(p_, encoding='utf-8').read()
        return json.loads(r_[r_.index('?>') + 2:].strip()) if '?>' in r_ else json.loads(r_)

    def kim_inaktiv(sekunden):
        sids = {v.get('oidcSid') for v in doc_roh('sitzungen').values() if v.get('uid') == kim and v.get('oidcSid')}
        d = doc_roh('oidc-aktivitaet')
        for k_ in d:
            if k_ in sids:
                d[k_] = int(time.time()) - sekunden
        with open(os.path.join(WORK, 'app', 'data', 'oidc-aktivitaet.php'), 'w', encoding='utf-8') as f:
            f.write('<?php http_response_code(404); exit; ?>\n' + json.dumps(d))
        return bool(sids & set(d))

    def php_sitzung_ruht(host, sekunden):
        sid_ = kekse(ck, host)['__Host-WA_ADMIN']['value']; pfad_ = os.path.join(WORK, 'sessions', 'sess_' + sid_)
        with open(pfad_, encoding='utf-8') as f:
            roh_ = f.read()
        with open(pfad_, 'w', encoding='utf-8') as f:
            f.write(re.sub(r'(^|;)seen\|i:\d+;', lambda m: f'{m.group(1)}seen|i:{int(time.time()) - sekunden};', roh_))

    pa_i = eigene_seite(ck.new_page())
    pa_i.goto(A + '/admin/'); pa_i.wait_for_selector('#screen-editor:not([hidden])')
    check('Kim zusätzlich im Eingabebereich (Single Sign-on), Aktivität je Anmeldung vermerkt', kim_inaktiv(0))
    # Dashboard ruht 9 Stunden, Kim arbeitet aber im Eingabebereich: zählt, die Anmeldung gilt weiter (vorher je Adresse)
    php_sitzung_ruht('dashboard.stafl.test', 9 * 3600)
    code, j = pk.evaluate(stat)
    check('Leerlauf über alle Adressen: Dashboard lange ohne Anfrage, im Eingabebereich aktiv → weiter angemeldet', code == 200 and j.get('loggedIn'), (code, j))
    check('Kim inaktiv nachgestellt (9 Stunden, Einstellung 8 Stunden)', kim_inaktiv(9 * 3600))
    code, j = pk.evaluate(stat)
    check('nach Inaktivität: keine neue Sitzung ohne erneute Anmeldung (403, max_age=0)', code == 403 and j.get('code') == 'reauth_required'
          and 'max_age%3D0' in j.get('anmelden', '') and 'Inaktivität' in j.get('error', ''), (code, j))
    # Bestand hat Kim noch nie geöffnet: dort entstünde sonst über Single Sign-on still eine neue Sitzung
    pb_i = eigene_seite(ck.new_page())
    pb_i.goto(B + '/admin/'); pb_i.wait_for_selector('#password', timeout=30000)
    check('… auch auf einer noch nie geöffneten Adresse: Keycloak verlangt das Passwort', pb_i.url.startswith(L) and pb_i.is_visible('#password'), pb_i.url)
    pk.goto(D + j.get('anmelden', '') + urllib.parse.quote(D + '/dashboard/', safe=''))
    pk.wait_for_selector('#password')
    check('… Keycloak verlangt das Passwort erneut', pk.is_visible('#password'))
    pk.fill('#password', KIM['zweit']); pk.click('#kc-login'); pk.wait_for_load_state()
    code, j = pk.evaluate(stat)
    check('… nach erneuter Anmeldung weiter', code == 200 and j.get('loggedIn'), (code, j))
    # Die erneute Anmeldung gilt überall: Eingabebereich (Sitzung von vorher) und Bestand (verlangte eben noch das Passwort)
    code, j = pa_i.evaluate(stat)
    check('… danach im Eingabebereich ohne weitere Passwortabfrage', code == 200 and j.get('loggedIn'), (code, j))
    pb_i.goto(B + '/admin/'); pb_i.wait_for_selector('#screen-editor:not([hidden]), #password', timeout=30000)
    check('… und im Bestand ohne weitere Passwortabfrage', pb_i.url.startswith(B + '/admin/') and pb_i.locator('#password').count() == 0, pb_i.url)
    pa_i.close(); pb_i.close()
    # „Sitzung beenden“ (seit Stand 9 im Modul Sicherheit, Aktion nur auf dessen Host – GR-109): gilt auch, solange die
    # Sitzung bei Keycloak und im Webserver-Modul noch läuft. Der Administrator ist in diesem Browser angemeldet (SSO).
    check('„Sitzung beenden“ auf dem Verwaltungs-Host nicht mehr erreichbar (404)', pg.evaluate(post, ['session_end', {'uid': kim}])[0] == 404)
    ps = eigene_seite(ctx.new_page())
    ps.goto(SIC + '/module/sicherheit/'); ps.wait_for_selector('#sic-app:not([hidden])')
    code, j = ps.evaluate(post.replace("'../api/", "'/api/"), ['session_end', {'uid': kim}])
    if code == 403:   # Bestätigung abgelaufen (langsame Umgebung): über den bisherigen Zugang beenden
        V.call('reauth', {'password': PW_ALT}); code, j = V.call('session_end', {'uid': kim})
    ps.close()
    check('Sitzung beenden (alle Sitzungen von Kim)', code == 200 and j.get('ended', 0) >= 1, (code, j))
    code, j = pk.evaluate(stat)
    check('… beendete Sitzung entsteht nicht neu: erneute Anmeldung verlangt (403)', code == 403 and j.get('code') == 'reauth_required' and 'beendet' in j.get('error', ''), (code, j))
    # anderer Host ohne bisherige Sitzung dort: Single Sign-on gilt, aber vor dem Beenden angemeldet → erneute Anmeldung
    pa_k = eigene_seite(ck.new_page())
    pa_k.goto(A + '/admin/'); pa_k.wait_for_selector('#password', timeout=30000)
    check('… auch auf einem anderen Host: Keycloak verlangt das Passwort erneut (Mitarbeiter vermerkt)', pa_k.url.startswith(L) and pa_k.is_visible('#password'), pa_k.url)
    pa_k.fill('#password', KIM['zweit']); pa_k.click('#kc-login'); pa_k.wait_for_selector('#screen-editor:not([hidden])')
    check('… danach dort weiter', pa_k.url.startswith(A + '/admin/'), pa_k.url)
    code, j = pk.evaluate(stat)
    pk.goto(D + j.get('anmelden', '') + urllib.parse.quote(D + '/dashboard/', safe=''))
    # Kim hat das Passwort eben auf dem anderen Host neu eingegeben (nach dem Beenden). Keycloak fragt bei max_age=0
    # nur, wenn diese Eingabe mindestens eine Sekunde zurückliegt – beides ist richtig (frische Anmeldung nach dem Ende).
    if pk.url.startswith(L):
        pk.wait_for_selector('#password'); pk.fill('#password', KIM['zweit']); pk.click('#kc-login')
    pk.wait_for_url(D + '/dashboard/**')
    code, j = pk.evaluate(stat)
    check('… nach erneuter Anmeldung wieder möglich', code == 200 and j.get('loggedIn'), (code, j))
    # Stand 20: Fehlversuche bei Keycloak stehen im Protokoll der Anwendung (lib/abwehr-zentral.php, abgeholt von anmeldung_pruefen)
    fehl = eigene_seite(br.new_context(ignore_https_errors=True).new_page())
    fehl.goto(D + '/dashboard/'); fehl.wait_for_selector('#password')
    fehl.fill('#username', 'kim.konto'); fehl.fill('#password', 'falsch-falsch'); fehl.click('#kc-login'); fehl.wait_for_load_state()
    ende = time.time() + 60
    while time.time() < ende and not any('Zentrale Anmeldung fehlgeschlagen: Passwort oder Code falsch' in str(e) for e in protokoll_roh()):
        fehl.goto(D + '/dashboard/'); time.sleep(3)   # jede Seite der Anmeldung stößt den Abruf an, höchstens alle 20 Sekunden
    check('Fehlversuch bei Keycloak steht im Protokoll der Anwendung', any('Zentrale Anmeldung fehlgeschlagen: Passwort oder Code falsch' in str(e) for e in protokoll_roh()))
    fehl.context.close()
    check('Protokoll: Ablauf und Beenden vermerkt', any('Inaktivität abgelaufen' in str(e) for e in protokoll_roh()) and any('Beendete Sitzung' in str(e) for e in protokoll_roh()))
    # Abmelden nach Inaktivität (Befund 03.11.2026): vorher 403 „erneut anmelden“ ohne Abmeldeadresse – die Seite sah abgemeldet
    # aus, die Anmeldung bei Keycloak blieb bestehen. Jetzt: 200 mit Adresse der zentralen Abmeldung, danach auch Keycloak abgemeldet.
    # Wie die Oberfläche: CSRF-Token von vorher (die Seite kennt es), dann inaktiv
    tok_k = pk.evaluate("fetch('../api/?action=status').then(r => r.json()).then(s => s.csrf)")
    kim_inaktiv(9 * 3600)
    code, j = pk.evaluate("t => fetch('../api/?action=logout', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': t}, body: '{}'}).then(async r => [r.status, await r.json().catch(() => ({}))])", tok_k)
    check('Abmelden nach Inaktivität: 200 mit Adresse der zentralen Abmeldung', code == 200 and str(j.get('abmelden', '')).startswith('/oidc/callback?logout='), (code, j))
    pk.goto(D + str(j.get('abmelden', '/'))); pk.wait_for_url('**/dashboard/abgemeldet.html')
    pk.goto(D + '/dashboard/'); pk.wait_for_selector('#username')
    check('… danach auch bei Keycloak abgemeldet (Anmeldeseite mit Benutzername)', pk.url.startswith(L), pk.url)
    ck.close()
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': nutzer_roh()['admin']['id'], 'was': 'passwort', 'passwort': 'Admin-Neues-Kennwort-7'}])
    check('eigenes Konto nicht über die Verwaltung (403)', code == 403, (code, j))
    check('Bestätigung nachgestellt abgelaufen', bestaetigung_abgelaufen(ctx, 'verwaltung.stafl.test'))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': kim, 'was': 'entsperren'}])
    check('ohne frische Bestätigung: erneute Anmeldung verlangt (403)', code == 403 and j.get('code') == 'reauth_required', (code, j))
    code, j = pg.evaluate(hole, kim)
    check('… Lesen bleibt möglich', code == 200 and j['konto'].get('vorhanden') is True, (code, j))
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(A + '/admin/'); pg.wait_for_selector('#username'); pg.fill('#username', 'kim.konto'); pg.fill('#password', KIM['zweit']); pg.click('#kc-login')
    pg.wait_for_selector('#screen-editor:not([hidden])')
    code, j = pg.evaluate(hole, kim)
    check('Bearbeiterin: Zustand nicht lesbar (403)', code == 403, (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': erika_id, 'was': 'passwort', 'passwort': 'Fremd-Gesetzt-Kennwort-1'}])
    check('Bearbeiterin: kein Passwort für andere (403)', code == 403, (code, j))
    ctx.close()
    # ── Passwort vergessen (Stand 14, konten.sh passwort-vergessen; Inhaber 03.11.2026): Link per Mail an die hinterlegte
    #    Adresse, eigener Ablauf ohne „Reset OTP“ – wer einen zweiten Faktor hat, braucht ihn auch hier; er bleibt erhalten ──
    def anmelde_link_vergessen():
        c = br.new_context(ignore_https_errors=True); p_ = c.new_page()
        p_.goto(D + '/'); p_.wait_for_selector('#username')
        n = p_.locator('a', has_text='Passwort vergessen').count()
        c.close()
        return n
    check('Anmeldeseite ohne „Passwort vergessen?“, solange ausgeschaltet', anmelde_link_vergessen() == 0)
    code, aus = konten('passwort-vergessen', 'an')
    check('Konsole: Passwort vergessen eingeschaltet, eigener Ablauf angelegt, Link 15 Minuten', code == 0 and 'angelegt:  Ablauf mitarbeiter-passwort-vergessen' in aus
          and 'eingeschaltet' in aus and '15 Minuten' in aus, aus)
    code, aus = konten('passwort-vergessen', 'an')
    check('… erneut ausgeführt: nichts doppelt angelegt', code == 0 and 'angelegt:' not in aus and 'eingeschaltet' in aus, aus)
    code, aus = konten('passwort-vergessen', 'status')
    check('… Status: an, Ablauf abgesichert, Mailversand eingerichtet', code == 0 and 'Passwort vergessen: an' in aus and '(abgesichert)' in aus
          and 'Mailversand der Anmeldung: eingerichtet' in aus, aus)
    vkopf = {'Authorization': 'Bearer ' + vtoken()}
    _r = json.loads(anfrage(KC + '/admin/realms/mitarbeiter', kopf=vkopf)[2])
    check('Realm: Zurücksetzen erlaubt, eigener Ablauf, Link 900 s gültig', _r.get('resetPasswordAllowed') is True and _r.get('resetCredentialsFlow') == 'mitarbeiter-passwort-vergessen'
          and _r.get('attributes', {}).get('actionTokenGeneratedByUserLifespan.reset-credentials') == '900', (_r.get('resetPasswordAllowed'), _r.get('resetCredentialsFlow')))

    def ablauf_datei():   # erwarteter Aufbau aus der Realm-Datei (gilt für neue Installationen)
        r = json.load(open(os.path.join(REPO, 'tests', 'oidc', 'realm-mitarbeiter.json'), encoding='utf-8'))
        fl = {f['alias']: f for f in r['authenticationFlows']}
        z = []
        def lauf(alias, ebene):
            for e in sorted(fl[alias]['authenticationExecutions'], key=lambda e: e['priority']):
                z.append(f"{ebene}|{e.get('flowAlias') or e.get('authenticator')}|{e['requirement']}|{e['priority']}")
                if e.get('authenticatorFlow'):
                    lauf(e['flowAlias'], ebene + 1)
        lauf(r['resetCredentialsFlow'], 0)
        return z
    _ist = [f"{e['level']}|{e.get('providerId') or e.get('displayName')}|{e['requirement']}|{e.get('priority')}"
            for e in json.loads(anfrage(KC + '/admin/realms/mitarbeiter/authentication/flows/mitarbeiter-passwort-vergessen/executions', kopf=vkopf)[2])]
    check('Ablauf von konten.sh = Ablauf der Realm-Datei (neue Installationen gleich abgesichert), ohne „Reset OTP“, zweiter Faktor vor dem neuen Passwort',
          _ist == ablauf_datei() and not any('reset-otp' in z for z in _ist)
          and max(i for i, z in enumerate(_ist) if 'auth-otp-form' in z or 'webauthn-authenticator' in z) < next(i for i, z in enumerate(_ist) if 'reset-password' in z), (_ist, ablauf_datei()))
    check('Anmeldeseite: „Passwort vergessen?“ sichtbar', anmelde_link_vergessen() == 1)

    def vergessen_anfordern(p_, wer):
        p_.goto(D + '/'); p_.wait_for_selector('#username')
        p_.locator('a', has_text='Passwort vergessen').first.click(); p_.wait_for_selector('#username')
        p_.fill('#username', wer); p_.click('[type=submit]')
        p_.locator('text=Wenn es zu diesem Benutzernamen').first.wait_for()   # Locator: übersteht den Seitenwechsel
        return p_.inner_text('body')

    def link_aus(m_):
        r_ = re.search(r'https://login\.stafl\.test:8443/realms/mitarbeiter/login-actions/action-token\?key=\S+', m_['text']) if m_ else None
        return r_.group(0) if r_ else ''

    # Konto ohne zweiten Faktor (eva): Link → gleich neues Passwort → Dashboard; Mail im STAFL-Design; unbekannter Name neutral
    EVA_NEU, EVA_ZWEIT = 'Eva-Vergessen-Kennwort-4', 'Eva-Passkey-Kennwort-6'
    vorher_alle, vorher_eva = len(pf.nachrichten), len(pf.an('eva@stafl.test'))
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    t_unbekannt = vergessen_anfordern(pg, 'gibt.es.nicht')
    t_eva = vergessen_anfordern(pg, 'eva.einladung'); eva_angefordert = time.monotonic()
    m = warte_mail('eva@stafl.test', vorher_eva + 1)
    _meldung = lambda t: next((z for z in t.splitlines() if 'Wenn es zu diesem Benutzernamen' in z), '')   # noqa: E731
    check('unbekannter Benutzername: dieselbe neutrale Bestätigung, keine Mail', _meldung(t_unbekannt) != '' and _meldung(t_unbekannt) == _meldung(t_eva)
          and len(pf.nachrichten) == vorher_alle + 1, (_meldung(t_unbekannt), len(pf.nachrichten) - vorher_alle))
    # Keycloak verschickt je Konto höchstens alle 30 Sekunden eine Mail (ab 26.8.3) – auch aus einem anderen Browser
    ctx2 = br.new_context(ignore_https_errors=True)
    t_noch_einmal = vergessen_anfordern(eigene_seite(ctx2.new_page()), 'eva.einladung')
    ctx2.close()
    check('gleich noch einmal angefordert: dieselbe neutrale Bestätigung, keine zweite Mail (30 Sekunden Sperre)', _meldung(t_noch_einmal) == _meldung(t_eva)
          and len(pf.an('eva@stafl.test')) == vorher_eva + 1, (_meldung(t_noch_einmal), len(pf.an('eva@stafl.test')) - vorher_eva, round(time.monotonic() - eva_angefordert)))
    link = link_aus(m)
    check('Mail „Passwort vergessen“ im STAFL-Design: Betreff, Benutzername, Knopf, 15 Minuten, Hinweis „Nicht angefordert?“, ohne Bilder',
          m and m['betreff'] == 'STAFL-Plattform – neues Passwort festlegen' and 'Neues Passwort festlegen &rarr;' in m['html'] and 'eva.einladung' in m['html']
          and 'Ihr Benutzername: eva.einladung' in m['text'] and '15 Minuten' in m['text'] and 'Nicht angefordert?' in m['text'] and link
          and '<img' not in m['html'].lower() and m['von'] == 'anmeldung@stafl.test', (m and m['betreff'], m and m['text'][:300]))
    if m and m['html']:
        with open(os.path.join(SH, 'oidc_passwort_vergessen_mail.html'), 'w', encoding='utf-8') as _f:
            _f.write(m['html'])
    pg.goto(link); pg.wait_for_selector('#password-new')
    check('Link: ohne zweiten Faktor direkt „neues Passwort“', pg.locator('#otp').count() == 0 and pg.locator('#authenticateWebAuthnButton').count() == 0)
    pg.screenshot(path=os.path.join(SH, 'oidc_passwort_vergessen_neu.png'))
    pg.fill('#password-new', EVA_NEU); pg.fill('#password-confirm', EVA_NEU); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… danach angemeldet im Dashboard (dasselbe Mitarbeiterkonto)', st.get('loggedIn') and st['user']['username'] == 'eva.einladung', st.get('user'))
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = ctx.new_page()
    pg.goto(link); pg.wait_for_load_state()
    check('Link nur einmal verwendbar', pg.locator('#password-new').count() == 0, pg.url)
    ctx.close()
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'eva.einladung'); pg.fill('#password', SVEN['eva']); pg.click('#kc-login')
    pg.wait_for_selector('#input-error-username, .kc-feedback-text, [id*=error]')
    check('altes Passwort gilt nicht mehr', pg.url.startswith(L) and pg.locator('#db-grid').count() == 0, pg.url)
    FEHLVERSUCH[0] = time.time(); fehlversuch_abstand()
    pg.fill('#password', EVA_NEU)
    if pg.locator('#username').is_visible() and not pg.input_value('#username'): pg.fill('#username', 'eva.einladung')
    pg.click('#kc-login'); pg.wait_for_selector('#db-grid .db-tile')
    check('neues Passwort gilt', pg.url.startswith(D + '/dashboard/'), pg.url)
    ctx.close()
    code, aus = konten('entsperren', 'eva.einladung')   # Fehlversuch zurücksetzen

    # Administrator (zweiter Faktor Pflicht, Einmalcode): Link verlangt den Einmalcode, danach neues Passwort; Einmalcode bleibt
    ADMIN_NEU = 'Admin-Vergessen-Kennwort-CI-5'
    konten('entsperren', 'admin')   # frühere absichtliche Fehlversuche dürfen hier nicht in eine Sperre laufen
    _aid = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=admin', kopf={'Authorization': 'Bearer ' + vtoken()})[2])[0]['id']
    arten = lambda: sorted(c['type'] for c in json.loads(anfrage(f'{KC}/admin/realms/mitarbeiter/users/{_aid}/credentials', kopf={'Authorization': 'Bearer ' + vtoken()})[2]))
    vor_arten = arten()
    vorher_admin = len(pf.an('admin@stafl.test'))
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    vergessen_anfordern(pg, 'admin')
    link = link_aus(warte_mail('admin@stafl.test', vorher_admin + 1))
    pg.goto(link); pg.wait_for_selector('#otp, #password-new')
    check('Link für ein Konto mit Einmalcode: zuerst der Einmalcode, kein neues Passwort ohne ihn', pg.locator('#otp').count() == 1 and pg.locator('#password-new').count() == 0, pg.url)
    pg.screenshot(path=os.path.join(SH, 'oidc_passwort_vergessen_einmalcode.png'))
    otp_eingeben(pg, 'admin'); pg.wait_for_selector('#password-new')
    pg.fill('#password-new', ADMIN_NEU); pg.fill('#password-confirm', ADMIN_NEU); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile, #otp')
    check('… danach im Dashboard ohne zweite Code-Abfrage (Pflicht-Konto: Einmalcode im Claim amr)', pg.locator('#otp').count() == 0 and pg.locator('#db-grid .db-tile').count() > 0, pg.url)
    ctx.close()
    check('… Einmalcode bleibt eingerichtet (kein „Reset OTP“)', 'otp' in arten() and [a for a in vor_arten if a != 'password-history'] == [a for a in arten() if a != 'password-history'], (vor_arten, arten()))
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'admin'); pg.fill('#password', ADMIN_NEU); pg.click('#kc-login')
    pg.wait_for_selector('#otp')
    check('nächste Anmeldung mit dem neuen Passwort: Einmalcode weiter verlangt', pg.is_visible('#otp'))
    otp_eingeben(pg, 'admin'); pg.wait_for_selector('#db-grid .db-tile')
    ctx.close()

    # Passkey: eva richtet einen ein (virtueller Authenticator); der Link verlangt dann den Passkey
    _eid = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=eva.einladung', kopf={'Authorization': 'Bearer ' + vtoken()})[2])[0]
    _eid['requiredActions'] = ['webauthn-register']
    anfrage(f"{KC}/admin/realms/mitarbeiter/users/{_eid['id']}", 'PUT', json.dumps(_eid).encode(), {'Authorization': 'Bearer ' + vtoken(), 'Content-Type': 'application/json'})
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    cdp = ctx.new_cdp_session(pg); cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True,
             'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.on('dialog', lambda d: d.accept('Testschlüssel'))
    pg.goto(D + '/'); pg.wait_for_selector('#username'); pg.fill('#username', 'eva.einladung'); pg.fill('#password', EVA_NEU); pg.click('#kc-login')
    pg.wait_for_selector('#registerWebAuthn'); pg.click('#registerWebAuthn'); pg.wait_for_selector('#db-grid .db-tile')
    pg.click('#r-abmelden'); pg.wait_for_url('**/dashboard/abgemeldet.html')
    vorher_eva = len(pf.an('eva@stafl.test'))
    time.sleep(max(0, 31 - (time.monotonic() - eva_angefordert)))   # Sperre in Keycloak abwarten (oben geprüft), kein Zustand der Seite
    vergessen_anfordern(pg, 'eva.einladung')
    link = link_aus(warte_mail('eva@stafl.test', vorher_eva + 1))
    pg.goto(link); pg.wait_for_selector('#authenticateWebAuthnButton, #otp, #password-new')
    check('Link für ein Konto mit Passkey: zuerst der Passkey (kein Einmalcode, kein neues Passwort ohne ihn)', pg.locator('#authenticateWebAuthnButton').count() == 1
          and pg.locator('#otp').count() == 0 and pg.locator('#password-new').count() == 0, pg.url)
    pg.click('#authenticateWebAuthnButton'); pg.wait_for_selector('#password-new')
    pg.fill('#password-new', EVA_ZWEIT); pg.fill('#password-confirm', EVA_ZWEIT); pg.click('#kc-submit')
    pg.wait_for_selector('#db-grid .db-tile')
    st = pg.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('… mit Passkey bestätigt, neues Passwort gesetzt, angemeldet; Passkey bleibt', st.get('loggedIn') and st['user']['username'] == 'eva.einladung'
          and 'webauthn' in [c['type'] for c in json.loads(anfrage(f"{KC}/admin/realms/mitarbeiter/users/{_eid['id']}/credentials", kopf={'Authorization': 'Bearer ' + vtoken()})[2])], st.get('user'))
    ctx.close()

    # Von Hand veränderter Ablauf wird erkannt (nicht stillschweigend eingeschaltet); ausschalten = Link weg
    _bed = next(e for e in json.loads(anfrage(KC + '/admin/realms/mitarbeiter/authentication/flows/mitarbeiter-passwort-vergessen/executions', kopf={'Authorization': 'Bearer ' + vtoken()})[2])
                if e.get('providerId') == 'auth-otp-form')
    _h = {'Authorization': 'Bearer ' + vtoken(), 'Content-Type': 'application/json'}
    anfrage(KC + '/admin/realms/mitarbeiter/authentication/flows/mitarbeiter-vergessen-einmalcode/executions', 'PUT', json.dumps({'id': _bed['id'], 'requirement': 'DISABLED', 'priority': _bed['priority']}).encode(), _h)
    code, aus = konten('passwort-vergessen', 'status')
    code2, aus2 = konten('passwort-vergessen', 'an')
    check('veränderter Ablauf (Einmalcode abgeschaltet): Status „NICHT abgesichert“, Einschalten verweigert', 'NICHT abgesichert' in aus and code2 == 1 and 'weicht' in aus2, (aus, aus2))
    anfrage(KC + '/admin/realms/mitarbeiter/authentication/flows/mitarbeiter-vergessen-einmalcode/executions', 'PUT', json.dumps({'id': _bed['id'], 'requirement': 'REQUIRED', 'priority': _bed['priority']}).encode(), _h)
    code, aus = konten('passwort-vergessen', 'aus')
    check('Konsole: ausgeschaltet, Hinweis auf den bisherigen Weg', code == 0 and 'ausgeschaltet' in aus and 'startpasswort' in aus, aus)
    check('… Anmeldeseite wieder ohne „Passwort vergessen?“', anmelde_link_vergessen() == 0)
    code, aus = konten('passwort-vergessen', 'status')
    check('… Status: aus, Ablauf bleibt abgesichert (für das nächste Einschalten)', 'Passwort vergessen: aus' in aus and '(abgesichert)' in aus, aus)

    # ── Mitarbeiter löschen: Konto der zentralen Anmeldung wird mitgelöscht (Inhaber 04.11.2026) ──
    ctx = br.new_context(ignore_https_errors=True); pg = eigene_seite(ctx.new_page())
    pg.goto(W + '/admin/'); pg.wait_for_selector('#username'); pg.fill('#username', 'admin'); pg.fill('#password', ADMIN_NEU); pg.click('#kc-login')
    otp_eingeben(pg, 'admin'); pg.wait_for_selector('#screen-editor:not([hidden])')
    kc_h = lambda: {'Authorization': 'Bearer ' + vtoken(), 'Content-Type': 'application/json'}
    kc_konto = lambda name: json.loads(anfrage(KC + '/admin/realms/mitarbeiter/users?exact=true&username=' + name, kopf=kc_h())[2])

    def geloescht_roh():
        p_ = os.path.join(WORK, 'app', 'data', 'oidc-geloescht.php')
        if not os.path.exists(p_):
            return {}
        r_ = open(p_, encoding='utf-8').read()
        return json.loads(r_[r_.index('?>') + 2:].strip()) if '?>' in r_ else {}

    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Otto', 'nachname': 'Alt', 'username': 'otto.alt', 'email': 'otto@stafl.test', 'rollen': ['editor'], 'active': True}])
    otto = j.get('user', {}).get('id', '')
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': otto, 'was': 'anlegen'}])
    otto_sub = nutzer_roh().get('otto.alt', {}).get('oidcSub', '')
    check('Vorbereitung: Otto mit verknüpftem Konto in der zentralen Anmeldung', code == 200 and otto_sub and len(kc_konto('otto.alt')) == 1, (code, j))
    code, j = pg.evaluate(post, ['user_delete', {'id': otto}])
    check('Mitarbeiter gelöscht: Konto in der zentralen Anmeldung mitgelöscht (kein Hinweis nötig)', code == 200 and not j.get('hinweis') and kc_konto('otto.alt') == [], (code, j))
    check('… Kennung als gelöscht vermerkt, Löschen im Protokoll', otto_sub in geloescht_roh()
          and any('otto.alt' in str(e) and 'Mitarbeiter gelöscht' in str(e) for e in protokoll_roh()))
    # Übrig gebliebenes Konto eines gelöschten Mitarbeiters (z. B. Keycloak beim Löschen nicht erreichbar) – nachgestellt:
    # Konto „paul.rest“ in Keycloak, seine Kennung als gelöscht vermerkt; dann ein neuer Mitarbeiter mit demselben Namen
    PAUL_PW = 'Paul-Altes-Kennwort-CI-4'
    anfrage(KC + '/admin/realms/mitarbeiter/users', 'POST', json.dumps({'username': 'paul.rest', 'enabled': True, 'email': 'paul@stafl.test', 'emailVerified': True,
            'firstName': 'Paul', 'lastName': 'Rest', 'credentials': [{'type': 'password', 'value': PAUL_PW, 'temporary': False}]}).encode(), kc_h())
    paul_alt = (kc_konto('paul.rest') or [{}])[0].get('id', '')
    _weg = {**geloescht_roh(), paul_alt: int(time.time())}   # erst lesen, dann schreiben ('w' leert die Datei sofort)
    with open(os.path.join(WORK, 'app', 'data', 'oidc-geloescht.php'), 'w', encoding='utf-8') as f:
        f.write('<?php http_response_code(404); exit; ?>\n' + json.dumps(_weg))
    code, j = pg.evaluate(post, ['user_save', {'id': '', 'vorname': 'Paul', 'nachname': 'Neu', 'username': 'paul.rest', 'email': 'paul.neu@stafl.test', 'rollen': ['editor'], 'active': True}])
    paul = j.get('user', {}).get('id', '')
    check('Vorbereitung: altes Konto „paul.rest“ (als gelöscht vermerkt), neuer Mitarbeiter „paul.rest“', bool(paul_alt) and code == 200 and paul, (paul_alt, code, j))
    c3 = br.new_context(ignore_https_errors=True); p3 = eigene_seite(c3.new_page())
    p3.goto(D + '/'); p3.wait_for_selector('#username'); p3.fill('#username', 'paul.rest'); p3.fill('#password', PAUL_PW); p3.click('#kc-login')
    p3.wait_for_selector('#db-err:not([hidden])')
    check('Anmeldung mit dem alten Konto: kein Zugang zum neuen Mitarbeiter, keine Verknüpfung', 'kein Mitarbeiterkonto' in p3.text_content('#db-err')
          and not nutzer_roh()['paul.rest'].get('oidcSub'), p3.text_content('#db-err'))
    c3.close()
    code, j = pg.evaluate(hole, paul)
    # Stand 16: das alte Konto steht nicht in der Gruppe anwendungskonten – löschen kann es nur die Serverkonsole
    check('Verwaltung: altes Konto erkannt; außerhalb der Gruppe erst in der Serverkonsole löschen (kein „Konto anlegen“)', code == 200
          and j['konto'].get('vorhanden') is False and j['konto'].get('altkonto') is True and j['konto'].get('anlegbar') is False
          and 'gelöschten Mitarbeiter' in j['konto'].get('hinweis', '') and 'verwaist --loeschen' in j['konto'].get('hinweis', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': paul, 'was': 'anlegen'}])
    check('… „Konto anlegen“ abgelehnt (403, Befehl genannt), altes Konto bleibt', code == 403 and 'verwaist --loeschen' in j.get('error', '')
          and len(kc_konto('paul.rest')) == 1, (code, j))
    # wie es die Serverkonsole täte (konten.sh verwaist --loeschen) – nachgestellt, damit „lisa.weg“ und „fremd“ für unten bleiben:
    # das alte Konto in die Gruppe (die Anwendung darf es dann ersetzen)
    _g = json.loads(anfrage(KC + '/admin/realms/mitarbeiter/group-by-path/anwendungskonten', kopf=kc_h())[2] or '{}').get('id', '')
    anfrage(f'{KC}/admin/realms/mitarbeiter/users/{paul_alt}/groups/{_g}', 'PUT', b'', kc_h())
    code, j = pg.evaluate(hole, paul)
    check('… steht es in der Gruppe: „Konto anlegen“ ersetzt es', code == 200 and j['konto'].get('anlegbar') is True and 'ersetzt es durch ein neues' in j['konto'].get('hinweis', ''), (code, j))
    code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': paul, 'was': 'anlegen'}])
    paul_neu = (kc_konto('paul.rest') or [{}])[0].get('id', '')
    check('… „Konto anlegen“ ersetzt das alte Konto: neues Konto verknüpft, altes gelöscht', code == 200 and j['konto'].get('verknuepft') and paul_neu not in ('', paul_alt)
          and nutzer_roh()['paul.rest'].get('oidcSub') == paul_neu and anfrage(f'{KC}/admin/realms/mitarbeiter/users/{paul_alt}', kopf=kc_h())[0] == 404, (code, j, paul_neu))
    # Konsole: Konten ohne Mitarbeiter (vor dem 04.11.2026 gelöschte Mitarbeiter) finden und löschen
    anfrage(KC + '/admin/realms/mitarbeiter/users', 'POST', json.dumps({'username': 'lisa.weg', 'enabled': True, 'firstName': 'Lisa', 'lastName': 'Weg'}).encode(), kc_h())
    code, aus = konten('verwaist')
    check('Konsole verwaist: zeigt Konten ohne Mitarbeiter, nicht die verknüpften oder noch nicht angemeldeten', code == 0 and "Konto 'lisa.weg'" in aus and "Konto 'fremd'" in aus
          and not any(f"Konto '{n}'" in aus for n in ('erika', 'kim.konto', 'eva.einladung', 'paul.rest', 'admin', 'neu', 'chef')) and 'verwaist --loeschen' in aus, aus)
    check('… nur lesen: nichts gelöscht', len(kc_konto('lisa.weg')) == 1)
    code, aus = konten('verwaist', '--loeschen')
    check('Konsole verwaist --loeschen: genau diese Konten gelöscht', code == 0 and "gelöscht:  Konto 'lisa.weg'" in aus and kc_konto('lisa.weg') == []
          and len(kc_konto('erika')) == 1 and len(kc_konto('paul.rest')) == 1, aus)
    code, aus = konten('verwaist', '--irgendwas')
    check('… unbekannte Angabe abgelehnt', code == 1 and 'Aufruf' in aus, aus)
    # „fremd“ (Konto ohne Mitarbeiter aus der Testdatei) für einen erneuten Testlauf ohne Neustart wiederherstellen
    _fremd = next(u for u in json.load(open(os.path.join(REPO, 'tests', 'oidc', 'realm-mitarbeiter.json'), encoding='utf-8'))['users'] if u['username'] == 'fremd')
    anfrage(KC + '/admin/realms/mitarbeiter/partialImport', 'POST', json.dumps({'ifResourceExists': 'SKIP', 'users': [_fremd]}).encode(), kc_h())
    check('… Testkonto „fremd“ wiederhergestellt', len(kc_konto('fremd')) == 1)

    # ── Passwortregeln und Kontosperre aus den Einstellungen der Anwendung (Stand 15, konten.sh richtlinien; Inhaber 04.11.2026) ──
    _sic2 = os.path.join(WORK, 'app', 'data', 'sicherheit.php')
    _sic2_alt = open(_sic2, encoding='utf-8').read() if os.path.exists(_sic2) else None
    _sic2_w = json.loads(_sic2_alt[_sic2_alt.index('?>') + 2:].strip()) if _sic2_alt else {}
    realm_kc = lambda: json.loads(anfrage(KC + '/admin/realms/mitarbeiter', kopf=kc_h())[2])
    _realm_alt = {k: realm_kc().get(k) for k in ('passwordPolicy', 'failureFactor', 'waitIncrementSeconds', 'maxFailureWaitSeconds')}
    try:
        with open(_sic2, 'w', encoding='utf-8') as f:
            f.write('<?php http_response_code(404); exit; ?>\n' + json.dumps({**_sic2_w, 'pwMin': 14, 'pwComplex': True, 'lockAfter': 4, 'lockMinutes': 7}))
        code, aus = konten('richtlinien')
        r_ = realm_kc()
        check('Konsole richtlinien: Mindestlänge, gemischte Zeichen und Kontosperre aus den Einstellungen übernommen',
              code == 0 and 'gesetzt:   Passwörter mindestens 14 Zeichen (Groß-, Kleinbuchstabe und Ziffer), Sperre nach 4 Fehlversuchen für 7 Minuten' in aus
              and all(t in r_.get('passwordPolicy', '') for t in ('length(14)', 'upperCase(1)', 'lowerCase(1)', 'digits(1)', 'notUsername', 'notEmail', 'passwordHistory(3)'))
              and r_.get('failureFactor') == 4 and r_.get('waitIncrementSeconds') == 420 and r_.get('maxFailureWaitSeconds') == 420
              and r_.get('bruteForceProtected') is True and r_.get('permanentLockout') is False, (aus, {k: r_.get(k) for k in ('passwordPolicy', 'failureFactor', 'waitIncrementSeconds')}))
        code, aus = konten('richtlinien')
        check('… zweiter Lauf: unverändert („aktuell“)', code == 0 and 'aktuell:   Passwörter mindestens 14 Zeichen' in aus and 'gesetzt:' not in aus, aus)
        code, j = pg.evaluate(hole, paul)
        check('Verwaltung: Mindestlänge der zentralen Anmeldung im Zustand (14)', code == 200 and j['konto'].get('minLaenge') == 14, (code, j))
        code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': paul, 'was': 'passwort', 'passwort': 'Kurz-Kennw-13'}])
        check('… 13 Zeichen abgelehnt („mindestens 14 Zeichen“)', code == 422 and 'mindestens 14 Zeichen' in j.get('error', ''), (code, j))
        code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': paul, 'was': 'passwort', 'passwort': 'nur-kleinbuchstaben-lang'}])
        check('… ohne Großbuchstabe und Ziffer: Keycloak lehnt ab, verständliche Meldung (422)', code == 422
              and any(w in j.get('error', '') for w in ('Großbuchstaben', 'Ziffern', 'Kleinbuchstaben')), (code, j))
        code, j = pg.evaluate(post, ['anmeldekonto_aendern', {'id': paul, 'was': 'passwort', 'erzeugen': True}])
        _sp = j.get('passwort', '')
        check('… erzeugtes Startpasswort erfüllt die Regeln (lang genug, Groß-, Kleinbuchstabe, Ziffer)', code == 200 and len(_sp) >= 14
              and re.search('[A-Z]', _sp) and re.search('[a-z]', _sp) and re.search('[0-9]', _sp), (code, {k: v for k, v in j.items() if k != 'passwort'}))
        code, aus = konten('startpasswort', 'paul.rest')
        _m = re.search(r'Startpasswort \(nur jetzt sichtbar, persönlich weitergeben\): (\S+)', aus)
        check('Konsole startpasswort: lang genug und gemischt (von Keycloak angenommen)', code == 0 and _m and len(_m.group(1)) >= 14, aus.replace(_m.group(1), '***') if _m else aus)
        # Sperre nach 4 Fehlversuchen (statt 5 der Realm-Datei) wirkt
        for _ in range(4):
            fehlversuch_abstand()
            c4 = br.new_context(ignore_https_errors=True); p4 = c4.new_page()
            p4.goto(D + '/'); p4.wait_for_selector('#username'); p4.fill('#username', 'paul.rest'); p4.fill('#password', 'Falsch-Falsch-Falsch-1'); p4.click('#kc-login')
            p4.wait_for_load_state(); FEHLVERSUCH[0] = time.time(); c4.close()
        _bf = json.loads(anfrage(f'{KC}/admin/realms/mitarbeiter/attack-detection/brute-force/users/{paul_neu}', kopf=kc_h())[2])
        check('… nach 4 Fehlversuchen vorübergehend gesperrt', _bf.get('disabled') is True and _bf.get('numFailures') == 4, _bf)
        konten('entsperren', 'paul.rest')
    finally:
        if _sic2_alt is None:
            os.path.exists(_sic2) and os.remove(_sic2)
        else:
            with open(_sic2, 'w', encoding='utf-8') as f:
                f.write(_sic2_alt)
        anfrage(KC + '/admin/realms/mitarbeiter', 'PUT', json.dumps(_realm_alt).encode(), kc_h())
    check('… Einstellungen und Realm zurückgesetzt', realm_kc().get('failureFactor') == _realm_alt['failureFactor'])
    ctx.close()

    pf.schliessen()
    br.close()

check('keine JavaScript-Fehler auf unseren Seiten', not fehler, fehler)
check('keine JavaScript-Fehler auf der Anmeldeseite (Design und Skript für den Einmalcode)', not login_fehler, login_fehler)
ok = sum(res)
print(f'{ok}/{len(res)} passed')
sys.exit(0 if ok == len(res) else 1)
