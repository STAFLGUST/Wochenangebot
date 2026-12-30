"""REWE: Bestellschluss an Feiertagen (Inhaber 29.12.2026). Fällt der übliche Freitag auf einen gesetzlichen Feiertag in Hamburg,
gilt der letzte Arbeitstag davor.

Der Testserver steht fest auf Mittwoch, 30.12.2026 (tests/run_e2e.py, UHR); ein zweiter Server auf dem Hilfsport arbeitet mit denselben Daten
am Donnerstag, 31.12.2026. Freitag ist Neujahr. Geprüft: Rechenregeln ohne Server (tests/unit/rewe_bestellschluss.php); am Mittwoch ist KW 1
offen, der Lieferweg nennt den vorgezogenen Tag, ein eigener Text ohne Freitag bleibt, die Startseite des Dashboards nennt Tag und Grund
als „heute“; am Donnerstag ist KW 1 geschlossen: der fällige Dauerauftrag ist bestellt, der Wochenabschluss zeigt KW 1, abgefragt
wird KW 2 mit dem üblichen Freitag; Oberfläche 1280 und 390 px ohne waagerechtes Scrollen und ohne JavaScript-Fehler. Nur erfundene Testdaten."""
import os
import signal
import subprocess
import time
import urllib.request

from playwright.sync_api import sync_playwright

import kunden_hilfe
from kunden_hilfe import Client, B
from umgebung import AUX_PORT, REPO, SH, WORK

PW = 'Sicheres-Passwort-1'
DO = f'http://127.0.0.1:{AUX_PORT}'   # Server am Donnerstag
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i and not c else ''))


p_ = subprocess.run(['php', os.path.join(REPO, 'tests', 'unit', 'rewe_bestellschluss.php')], capture_output=True, text=True)
print(p_.stdout, end='')
check('Einheitentest des Bestellschlusses (tests/unit/rewe_bestellschluss.php)', p_.returncode == 0 and 'FAIL' not in p_.stdout, p_.stdout + p_.stderr)

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
for u, n, p, rechte in (('lena', 'Lena Leitung', 'Leitung-Konto-11', ['rewe.verwalten', 'rewe.exportieren']), ('mark', 'Mark Markt', 'Laden-Konto-22', ['rewe.bearbeiten'])):
    st, r = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'editor', 'active': True, 'password': p, 'mustChange': False, 'grant': rechte})
    assert st == 200, r
mark_id = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == 'mark')
LE, M = Client('198.51.100.10'), Client('198.51.100.11')
LE.call('login', {'username': 'lena', 'password': 'Leitung-Konto-11'}); M.call('login', {'username': 'mark', 'password': 'Laden-Konto-22'})

# ── Mittwoch, 30.12.2026: Der Bestellschluss für KW 1 ist morgen ──
d = LE.call('rewe_start')[1]
check('Testserver steht auf Mittwoch, 30.12.2026', d['datum'] == '2026-12-30', d['datum'])
check('Mittwoch: abgefragt wird KW 1, geschlossen ist zuletzt KW 53', (d['abfrage'], d['abschlussKw']) == ('2027-01', '2026-53'), (d['abfrage'], d['abschlussKw']))
st, r = LE.call('rewe_stamm_save', {'rev': d['stammRev'], 'lieferwege': d['lieferwege'] + [{'id': '', 'name': 'Zentrallager Nord', 'art': 'lager', 'bestellschluss': 'Mittwoch 12 Uhr', 'aktiv': True}]})
assert st == 200, r
NORD = next(x['id'] for x in LE.call('rewe_start')[1]['lieferwege'] if x['name'] == 'Zentrallager Nord')
for ort, kd, weg, dauer in (('Dauerdorf', '1799101', 'direkt', {'rhythmus': 1, 'mengen': {'rb': 2}, 'ab': '2027-01'}), ('Offendorf', '1799102', 'direkt', None), ('Nordstadt', '1799103', NORD, None)):
    st, r = LE.call('rewe_markt_save', {'kdNr': kd, 'name': 'REWE ' + ort, 'ort': ort, 'lieferweg': weg, 'zustaendig': mark_id, 'ab': '2026-50', **({'dauer': dauer} if dauer else {})})
    assert st == 200, r


def gruppen(k, kw):
    w = k.call(f'rewe_woche&kw={kw}')[1]['woche']
    return w, {g['name']: g['bestellschluss'] for g in w['gruppen']}, {m['ort']: m for g in w['gruppen'] for m in g['maerkte']}


w, texte, maerkte = gruppen(M, '2027-01')
check('KW 1: Lieferweg nennt den vorgezogenen Bestellschluss mit Grund', texte['Direktbelieferung'] == 'Freitag früh der Vorwoche, wegen Neujahr schon Donnerstag früh (31.12.)', texte)
check('… ein Lieferweg mit eigenem Tag behält seinen Text', texte['Zentrallager Nord'] == 'Mittwoch 12 Uhr', texte)
check('… Dauerauftrag noch nicht bestellt, wird automatisch bestellt', w['bestellschluss'] is False and maerkte['Dauerdorf']['antwort'] is None and maerkte['Dauerdorf']['dauerAuto'] is True)
check('KW 2: wieder der übliche Freitag', gruppen(M, '2027-02')[1]['Direktbelieferung'] == 'Freitag früh der Vorwoche')
check('Einstellungen: gespeicherter Text bleibt unverändert', next(x for x in LE.call('rewe_start')[1]['lieferwege'] if x['id'] == 'direkt')['bestellschluss'] == 'Freitag früh der Vorwoche')
punkt = next((x for x in M.call('start_heute')[1].get('punkte', []) if x.get('modul') == 'rewe'), {})
check('Startseite: zwei Märkte offen, heute, Bestellschluss 31.12. wegen Neujahr', punkt.get('titel') == '2 Märkte ohne Antwort' and punkt.get('art') == 'heute'
      and punkt.get('datum') == '2026-12-31' and punkt.get('detail') == 'Wochenabfrage KW 1/2027 · Bestellschluss 31.12. wegen Neujahr', punkt)

with sync_playwright() as pw:
    br = pw.chromium.launch()
    for breite, thema in ((1280, 'light'), (390, 'dark')):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.11'}, locale='de-DE', timezone_id='Europe/Berlin', color_scheme=thema)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'mark'); pg.fill('#pw1', 'Laden-Konto-22'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/rewe/'); pg.wait_for_selector('.rw-gruppe .rw-gkopf')
        kopf = pg.inner_text('[data-gruppe="direkt"] .rw-gkopf').replace('\xa0', ' ')
        check(f'{breite}px {thema}: Kopf des Lieferwegs zeigt den vorgezogenen Bestellschluss', 'wegen Neujahr schon Donnerstag früh (31.12.)' in kopf, kopf)
        check(f'{breite}px {thema}: kein waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
        pg.screenshot(path=os.path.join(SH, f'rewe_feiertag_{breite}.png'))
        ctx.close()
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)

# ── Donnerstag, 31.12.2026: KW 1 ist geschlossen, obwohl noch nicht Freitag ist ──
app = os.path.dirname(os.environ['UDATA'])
log = open(os.path.join(WORK, 'php-rewe_feiertag-donnerstag.log'), 'w')
srv = subprocess.Popen(['env', 'TZ=Europe/Berlin', 'faketime', '-f', '@2026-12-31 07:00:00', 'php', '-d', 'session.save_path=' + os.environ['WA_SESSION_DIR'], '-S', f'127.0.0.1:{AUX_PORT}'],
                       cwd=app, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
try:
    for _ in range(100):
        try:
            urllib.request.urlopen(DO + '/api/?action=status', timeout=5).read(); break
        except OSError:
            time.sleep(0.1)
    kunden_hilfe.API = DO + '/api/?action='
    LE, M = Client('198.51.100.10'), Client('198.51.100.11')
    LE.call('login', {'username': 'lena', 'password': 'Leitung-Konto-11'}); M.call('login', {'username': 'mark', 'password': 'Laden-Konto-22'})
    d = LE.call('rewe_start')[1]
    check('Donnerstag, 31.12.: geschlossen ist KW 1, abgefragt wird KW 2', (d.get('datum'), d.get('abfrage'), d.get('abschlussKw')) == ('2026-12-31', '2027-02', '2027-01'), d.get('abfrage'))
    ab = LE.call('rewe_abschluss')[1]['abschluss']
    check('Wochenabschluss: KW 1, Dauerauftrag automatisch bestellt, die übrigen Märkte ohne Antwort', ab['kw'] == '2027-01' and ab['bestellschluss'] is True
          and [(z['ort'], z['menge'], z['auto']) for z in ab['zeilen']] == [('Dauerdorf', 2, True)] and {x['ort'] for x in ab['offen']} == {'Offendorf', 'Nordstadt'}, ab)
    w, texte, maerkte = gruppen(M, '2027-01')
    check('Woche: geschlossen, Dauerauftrag mit Herkunft „auto“', w['bestellschluss'] is True and maerkte['Dauerdorf']['antwort']['auto'] is True and maerkte['Dauerdorf']['antwort']['mengen'] == {'rb': 2})
    punkt = next((x for x in M.call('start_heute')[1].get('punkte', []) if x.get('modul') == 'rewe'), {})
    check('Startseite: KW 2, Bestellschluss am Freitag, 08.01., ohne Zusatz', punkt.get('datum') == '2027-01-08' and punkt.get('detail') == 'Wochenabfrage KW 2/2027 · Bestellschluss 08.01.', punkt)
finally:   # ganze Prozessgruppe: faketime startet PHP als Kindprozess, der sonst weiterläuft und den Port für die nächste Gruppe belegt
    os.killpg(srv.pid, signal.SIGTERM); srv.wait(timeout=10); log.close()

print(f'{sum(res)}/{len(res)} passed')
