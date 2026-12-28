"""Alter Eingabebereich stillgelegt (WA_EIGENE_ANMELDUNG=aus, lib/oidc.php): auf dem Host ohne zentrale Anmeldung
(angebot-stafl.de) gibt es keine Mitarbeiteranmeldung und keine Mitarbeiteraktionen mehr; die Kundenseite und alle
Kundenfunktionen bleiben unverändert. Den Normalbetrieb ohne die Einstellung prüfen alle übrigen Gruppen."""
import json
import sys
import time

from kunden_hilfe import Client
from playwright.sync_api import sync_playwright
from umgebung import BASE, SH, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
ZIEL = 'https://angebot.dashboard-stafl.de/admin/'
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


M = Client('198.51.100.40')
code, r = M.call('status')
check('Status bleibt erreichbar (Healthcheck), nicht angemeldet, mit neuer Adresse', code == 200 and r.get('ok') is True and r.get('loggedIn') is False
      and r.get('umgezogen') == ZIEL, r)
for a, daten in (('login', {'username': 'admin', 'password': PW}), ('login_2fa', {'code': '123456'}), ('setup', {'username': 'x', 'password': PW}),
                 ('passkey_login_begin', {}), ('change_password', {'password': PW})):
    code, r = M.call(a, daten)
    check(f'Mitarbeiteranmeldung {a}: 410 „umgezogen“ mit Ziel', code == 410 and r.get('code') == 'umgezogen' and r.get('ziel') == ZIEL
          and 'umgezogen' in r.get('error', ''), (code, r))
for a in ('draft', 'users', 'security_status', 'module_status', 'einkauf_list'):
    code, r = M.call(a)
    check(f'Mitarbeiteraktion {a}: 410, keine Daten', code == 410 and r.get('code') == 'umgezogen' and set(r) <= {'ok', 'code', 'ziel', 'error'}, (code, sorted(r)))
code, r = M.call('draft_save', {'week': 1})
check('Schreibende Mitarbeiteraktion: 410 (vor Rechte- und Herkunftsprüfung der Aktion selbst)', code == 410, (code, r))
check('Abmelden bleibt möglich (alte Sitzung beenden)', M.call('logout', {})[0] == 200)

K = Client('198.51.100.41')
code, r = K.call('offer')
check('Kundenseite: öffentliches Wochenangebot unverändert', code == 200 and r.get('ok') is not False and 'umgezogen' not in r, (code, sorted(r)[:8]))
check('Kundenstatus unverändert', K.call('kunde_status')[0] == 200)
code, r = K.call('kunde_login', {'username': 'gibt-es-nicht', 'password': 'falsch-falsch'})
check('Kundenanmeldung unverändert (falsche Daten: abgelehnt, nicht „umgezogen“)', code in (401, 403, 422) and r.get('code') != 'umgezogen', (code, r))

# Gesundheitsprüfung nach dem Einspielen (deploy/freigabe-einspielen.sh, gesund): Der Server ruft Status, Angebot, Startseite und /admin/
# von seiner internen Adresse aus ab. Mit eingeschalteter IP-Freigabe bekam er dort 403 und nahm jedes Release zurück (28.12.2026)
storage_write('sicherheit', {'ipEnabled': True, 'adminIps': ['192.0.2.1']})
for ip, wer in (('172.19.0.1', 'den Server selbst (Docker-Netz)'), ('198.51.100.42', 'eine nicht freigegebene Adresse')):
    code, r = Client(ip).call('status')
    check(f'IP-Freigabe an: Status antwortet für {wer}, ohne Mitarbeiterdaten', code == 200 and r.get('ok') is True and r.get('loggedIn') is False
          and all(r.get(k) is None for k in ('user', 'csrf', 'wartung', 'wartungEingabe', 'notfall')) and r.get('umgezogen') == ZIEL, (code, r))
check('IP-Freigabe an: Wochenangebot antwortet der Gesundheitsprüfung', Client('172.19.0.1').call('offer')[0] == 200)
for a, daten in (('users', None), ('draft', None), ('login', {'username': 'admin', 'password': PW})):
    code, r = Client('198.51.100.42').call(a, daten) if daten else Client('198.51.100.42').call(a)
    check(f'IP-Freigabe an: {a} bleibt geschlossen, keine Daten', code == 410 and set(r) <= {'ok', 'code', 'ziel', 'error'}, (code, r))
storage_write('sicherheit', {'geoEnabled': True, 'geoMode': 'block', 'geoCountries': ['CN'], 'geoScope': 'admin'})
check('Ländersperre gilt für den Status weiter', Client('1.0.1.1').call('status')[0] == 403 and Client('172.19.0.1').call('status')[0] == 200)
storage_write('sicherheit', {'ipEnabled': False, 'adminIps': [], 'geoEnabled': False})

# Firewall und Abwehrzentrale sehen auch, was hier stillgelegt ist (Befund 26.12.2026: 410 kam vor der Firewall) – gleiche Antwort wie immer
X = '198.18.90.1'
c = [Client(X).call('phpinfo')[0] for _ in range(4)]
check('Köder: gleiche Antwort wie jede unbekannte Funktion, nach drei Aufrufen gesperrt', c == [410, 410, 410, 403], c)
check('Angriffsmuster an stillgelegten Funktionen abgewiesen', Client('198.18.91.1').call("users&id=1'%20union%20select%201,2--")[0] == 403)
Client('198.18.92.1').call('users')
tag = 'abwehr/' + time.strftime('%Y-%m-%d', time.gmtime())
e = until(lambda: [x for x in (json.loads((storage_raw(tag) or '{}').split('?>\n', 1)[-1]).get('liste') or []) if x['ip'] == '198.18.92.1'], timeout=8)
check('Ausprobieren interner Funktionen landet in der Abwehrzentrale', e and e[0]['a'] == 'anonym' and e[0]['q'] == 'users', e)
c = [Client('198.18.93.1').call('draft_ping', {})[0] for _ in range(40)]
check('alter offener Eingabebereich ruft weiter ab: nie gesperrt', set(c) == {410}, set(c))

with sync_playwright() as p:
    br = p.chromium.launch(); fehler = []
    for w in (1280, 390):
        pg = br.new_page(viewport={'width': w, 'height': 844}, is_mobile=w < 500)
        pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.route('https://angebot.dashboard-stafl.de/**', lambda route: route.fulfill(status=200, content_type='text/html', body='<p id="neu">neu</p>'))
        # Spätere Skripte bewusst verzögert: die Antwort „umgezogen“ kommt vor ihnen – früher ersetzte die Seite sich sofort und die
        # Skripte fanden ihre Elemente nicht mehr (JavaScript-Fehler, Befund 03.11.2026 unter Last)
        pg.route('**/assets/admin-einzel.js*', lambda route: (time.sleep(0.8), route.continue_()))
        pg.goto(BASE + '/admin/'); pg.wait_for_selector('#umgezogen-weiter')
        check(f'{w}px alter Eingabebereich: Hinweis „umgezogen“ statt Anmeldemaske, Verweis auf die neue Adresse',
              'umgezogen' in pg.inner_text('h1') and pg.get_attribute('#umgezogen-weiter', 'href') == ZIEL and pg.locator('#au-user').count() == 0
              and pg.evaluate('document.documentElement.scrollWidth') <= w)
        pg.screenshot(path=f"{SH}/stilllegung-{w}.png")
        pg.wait_for_url(ZIEL, timeout=10000)
        check(f'{w}px … danach automatisch weitergeleitet', pg.url == ZIEL, pg.url)
        pg.close()
    k = br.new_page(); k.on('pageerror', lambda e: fehler.append(str(e)))
    k.goto(BASE + '/'); k.wait_for_selector('#topbar')
    check('Kundenseite lädt normal', k.locator('#topbar').is_visible())
    check('keine JavaScript-Fehler', not fehler, fehler)
    br.close()

ok = sum(res)
print(f'{ok}/{len(res)} passed')
sys.exit(0 if ok == len(res) else 1)
