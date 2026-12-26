"""HR · Geburtstage (Inhaber 10.12.2026, app/api/module/hr/geburtstag.php).

Geprüft: Rechenregeln ohne Server (tests/unit/hr_geburtstag.php: Erinnerung am Arbeitstag davor, Sa/So/Mo schon am
Freitag, Glückwunsch bis drei Tage nachträglich, nie doppelt, 29.02., Jahreswechsel); Geburtsdatum in den HR-Angaben
(422 bei ungültigem oder zu jungem Datum, leer entfernt, nicht im Protokoll); Übersicht hr_geburtstage (nur Personalstelle
bzw. hr.uebersicht, sortiert nach dem nächsten Geburtstag, Alter); Schalter in den HR-E-Mails (Einschalten verschickt
nichts nachträglich); Versand im Dienst postausgang (ab 6 Uhr, Statusabfrage verschickt nichts): Glückwunsch an das Geburtstagskind, Erinnerung „morgen“ an alle
anderen Mitarbeiter mit Adresse (nicht an das Geburtstagskind, ohne Jahrgang), nichts doppelt, gestörtes Postfach wird
in der nächsten Stunde nachgeholt; Recht „Urlaubsübersicht“ ohne Alter; Reiter „Geburtstage“
(1280 px und 390 px, keine JavaScript-Fehler). Nur synthetische Testdaten (GR-007).
"""
import datetime as dt
import json
import os
import subprocess
import sys
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from smtp_test import TestSmtp
from umgebung import SH, SMTP_PORT, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i else ''))


def dokument(name):
    raw = storage_raw(name)
    if not raw:
        return {}
    if raw.startswith('<?php'):
        raw = raw.split('\n', 1)[1]
    return json.loads(raw)


# ── Rechenregeln ohne Server ──
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
p_ = subprocess.run(['php', os.path.join(WURZEL, 'tests', 'unit', 'hr_geburtstag.php')], capture_output=True, text=True)
print(p_.stdout.strip())
check('Einheitentest der Fälligkeit (tests/unit/hr_geburtstag.php)', p_.returncode == 0 and 'FAIL' not in p_.stdout, p_.stderr)

JETZT = dt.datetime.now(ZoneInfo('Europe/Berlin'))
HEUTE = JETZT.date()


def jahre_vorher(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:   # 29.02.
        return d.replace(year=d.year - n, day=28)


A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
LEUTE = (('anna', 'Anna', 'Apfel', 0, 30), ('bernd', 'Bernd', 'Brot', 1, 40), ('carla', 'Carla', 'Creme', 5, 25), ('dora', 'Dora', 'Dattel', -2, 50))
for un, vor, nach, _, _ in LEUTE:
    st, r = A.call('user_save', {'id': '', 'vorname': vor, 'nachname': nach, 'username': un, 'role': 'editor', 'active': True, 'password': 'Konto-Passwort-9',
                                 'mustChange': False, 'email': f'{un}@example.org'})
    assert st == 200, r
st, r = A.call('user_save', {'id': '', 'name': 'Lena Leser', 'username': 'lena', 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-56', 'mustChange': False})
assert st == 200, r
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
L = Client('198.51.100.4'); L.call('login', {'username': 'lena', 'password': 'Leser-Zugang-56'})
rev = A.call('mitarbeiter_hr')[1]['rev']


def hr(un, **werte):
    global rev
    st_, r_ = A.call('mitarbeiter_hr_save', {'nutzer': ids[un], 'rev': rev, **werte})
    if st_ == 200:
        rev = r_['rev']
    return st_, r_


st, r = hr('anna', geburtsdatum='1919-12-31')
check('Geburtsdatum vor 1920: 422', st == 422 and 'Geburtsdatum' in r.get('error', ''), r)
st, r = hr('anna', geburtsdatum=(HEUTE - dt.timedelta(days=365 * 10)).isoformat())
check('Geburtsdatum jünger als 14 Jahre: 422', st == 422, r)
check('Geburtsdatum kein Datum: 422', hr('anna', geburtsdatum='17.05.1990')[0] == 422)
GEB = {}
for un, _, _, plus, alter in LEUTE:
    GEB[un] = jahre_vorher(HEUTE + dt.timedelta(days=plus), alter)
    st, r = hr(un, geburtsdatum=GEB[un].isoformat())
    assert st == 200, r
check('Geburtsdatum gespeichert und in den HR-Angaben', r['person']['geburtsdatum'] == GEB['dora'].isoformat(), r['person'].get('geburtsdatum'))
st, r = A.call('mitarbeiter_hr')
check('Verwaltung: Geburtsdatum in der Personenliste', {p['nutzer']: p.get('geburtsdatum') for p in r['personen'] if p['nutzer']}[ids['anna']] == GEB['anna'].isoformat())
prot = json.dumps(dokument('protokoll/' + HEUTE.strftime('%Y-%m')), ensure_ascii=False)
check('Protokoll: Änderung vermerkt, Datum selbst nicht', 'Geburtsdatum geändert' in prot and GEB['bernd'].isoformat() not in prot)

# ── Übersicht ──
check('Übersicht: ohne Personalrecht 403, ohne Anmeldung 401', L.call('hr_geburtstage')[0] == 403 and Client('198.51.100.9').call('hr_geburtstage')[0] == 401)
st, r = A.call('hr_geburtstage')
z = [(x['name'], x['inTagen'], x['alter']) for x in r.get('zeilen', [])]
check('Übersicht: nach dem nächsten Geburtstag sortiert, mit Alter', st == 200 and z[:3] == [('Anna Apfel', 0, 30), ('Bernd Brot', 1, 40), ('Carla Creme', 5, 25)]
      and z[-1][0] == 'Dora Dattel' and z[-1][1] > 300 and r['mails'] is False and 'geburtsdatum' not in r['zeilen'][0], z)
st, r = A.call('user_save', {'id': '', 'name': 'Uwe Uebersicht', 'username': 'uwe', 'role': 'viewer', 'active': True, 'password': 'Bearbeiter-Zugang-1', 'mustChange': False,
                             'grant': ['hr.uebersicht']})
assert st == 200, r
U = Client('198.51.100.5'); U.call('login', {'username': 'uwe', 'password': 'Bearbeiter-Zugang-1'})
st, r = U.call('hr_geburtstage')
check('Recht „Urlaubsübersicht“: Tag ja, Alter und Jahrgang nein', st == 200 and r['zeilen'] and all(set(x) == {'id', 'name', 'abteilung', 'naechster', 'inTagen'} for x in r['zeilen']),
      (st, r.get('zeilen', [])[:1]))

# ── Schalter und Versand ──
smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
st, r = A.call('mail_konto_save', {'konto': 'intern', 'host': '127.0.0.1', 'port': SMTP_PORT, 'secure': 'none', 'user': 'portal@example.org', 'password': 'Test-Postfach-1',
                                   'from': 'verwaltung@example.org', 'fromName': 'STAFL Verwaltung', 'replyTo': ''})
assert st == 200, r
check('Schalter: ohne Personalrecht 403', L.call('hr_mail_save', {'geburtstag': {'an': True}})[0] == 403)
st, r = A.call('hr_mail_save', {'geburtstag': {'an': True}})
g = r['mail']['einst']['geburtstag'] if st == 200 else {}
check('Geburtstagsmails eingeschaltet, ab heute, Zahl der Mitarbeiter mit Geburtsdatum', st == 200 and g['an'] is True and g['ab'] == HEUTE.isoformat()
      and r['mail']['geburtstage'] >= 4, (st, g, r.get('mail', {}).get('geburtstage')))
check('ältere Oberfläche ohne Feld lässt den Schalter, wie er ist', A.call('hr_mail_save', {'monat': {'an': False}})[1]['mail']['einst']['geburtstag']['an'] is True)

def text(m):
    return ''.join(t.get_payload(decode=True).decode(t.get_content_charset() or 'utf-8') for t in m['msg'].walk() if t.get_content_type() in ('text/plain', 'text/html'))


APP = os.path.dirname(os.environ['UDATA'])   # Kopie, die der Testserver ausliefert (mit ihren Daten)


def dienst(uhrzeit):
    """Geburtstagsprüfung wie im Dienst postausgang (eigener PHP-Prozess), mit fester Uhrzeit von heute (deutsche Zeit)"""
    code = ("const WA_API = true; const WA_CLI = true; date_default_timezone_set('Europe/Berlin');"
            f"require '{APP}/api/lib/laden.php'; require_once '{APP}/api/module/hr/geburtstag.php';"
            f"hr_geburtstag_anstossen(new DateTimeImmutable('{HEUTE.isoformat()} {uhrzeit}'));")
    r_ = subprocess.run(['php', '-r', code], env=os.environ, capture_output=True, text=True, timeout=60)
    assert r_.returncode == 0, r_.stdout + r_.stderr


n0 = len(smtp.messages)
dienst('05:30')
check('vor 6 Uhr: nichts geprüft und nichts verschickt', not dokument('hr-einstellungen').get('geburtstagGeprueft') and len(smtp.messages) == n0)
check('Statusabfrage verschickt nichts (Versand nur im Dienst)', A.call('status')[0] == 200 and not dokument('hr-einstellungen').get('geburtstagGeprueft'))
st_w, r_w = A.call('modul_wartung_save', {'bereich': 'hr.intern', 'active': True, 'grund': 'Test'})
dienst('07:00')
check('HR in Wartung: Dienst verschickt nichts und vermerkt nichts', st_w == 200 and len(smtp.messages) == n0 and not dokument('hr-einstellungen').get('geburtstagGeprueft'), (st_w, r_w))
A.call('modul_wartung_save', {'bereich': 'hr.intern', 'active': False, 'grund': ''})
dienst('08:00')
until(lambda: len(smtp.messages) >= n0 + 4, timeout=20)
neu = smtp.messages[n0:]
an = {}
for m in neu:
    for t in m['to']:
        an.setdefault(t, []).append(m)
gruss = [m for m in an.get('anna@example.org', []) if 'Alles Gute' in m['subject']]
check('Glückwunsch an das Geburtstagskind: Firma gratuliert und dankt für die Leistung', len(gruss) == 1 and gruss[0]['subject'] == 'Alles Gute zum Geburtstag, Anna!'
      and 'Leistung' in text(gruss[0]), [m['subject'] for m in an.get('anna@example.org', [])])
vb = an.get('carla@example.org', [])
check('Erinnerung an die Kollegen: „Morgen hat Bernd Brot Geburtstag“, ohne Jahrgang', [m['subject'] for m in vb] == ['Morgen hat Bernd Brot Geburtstag']
      and str(GEB['bernd'].year) not in text(vb[0]), [m['subject'] for m in vb])
check('… auch an Anna und Dora, nicht an Bernd selbst', any(m['subject'] == 'Morgen hat Bernd Brot Geburtstag' for m in an.get('anna@example.org', []))
      and [m['subject'] for m in an.get('dora@example.org', [])] == ['Morgen hat Bernd Brot Geburtstag'] and 'bernd@example.org' not in an, sorted(an))
check('Dora (vorgestern): kein nachträglicher Glückwunsch – eingeschaltet erst heute', not any('Alles Gute' in m['subject'] for m in an.get('dora@example.org', [])))
d = dokument('hr-einstellungen')
pid = next(p['id'] for p in A.call('mitarbeiter_hr')[1]['personen'] if p['nutzer'] == ids['anna'])
check('Vermerk je Person und Verlauf', d['geburtstagVersand'][pid]['gruss'] == GEB['anna'].replace(year=HEUTE.year).isoformat()
      and any(v.get('art') == 'geburtstag' for v in d.get('mailVerlauf', [])) and d.get('geburtstagGeprueft') == HEUTE.isoformat() + ' 08', d.get('geburtstagVersand'))
n1 = len(smtp.messages)
dienst('08:30'); dienst('09:00')
check('gleiche Stunde übersprungen, nächste Stunde: nichts doppelt', len(smtp.messages) == n1 and dokument('hr-einstellungen')['geburtstagVersand'] == d['geburtstagVersand']
      and dokument('hr-einstellungen')['geburtstagGeprueft'] == HEUTE.isoformat() + ' 09')
# Postfach gestört: Erik hat heute Geburtstag, Versand scheitert – kein Vermerk, die nächste Stunde holt ihn nach
st, r = A.call('user_save', {'id': '', 'vorname': 'Erik', 'nachname': 'Eiche', 'username': 'erik', 'role': 'editor', 'active': True, 'password': 'Weg-Kennwort-42',
                             'mustChange': False, 'email': 'erik@example.org'})
assert st == 200, r
ids['erik'] = r['user']['id']
rev = A.call('mitarbeiter_hr')[1]['rev']
assert hr('erik', geburtsdatum=jahre_vorher(HEUTE, 33).isoformat())[0] == 200
smtp.close()
dienst('10:00')
pe = next(p['id'] for p in A.call('mitarbeiter_hr')[1]['personen'] if p['nutzer'] == ids['erik'])
check('Postfach nicht erreichbar: kein Vermerk für Erik', pe not in dokument('hr-einstellungen')['geburtstagVersand'])
smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
dienst('11:00')
until(lambda: any('erik@example.org' in m['to'] for m in smtp.messages), timeout=20)
check('nächste Stunde: Glückwunsch an Erik nachgeholt, danach vermerkt', [m['subject'] for m in smtp.messages if 'erik@example.org' in m['to']] == ['Alles Gute zum Geburtstag, Erik!']
      and dokument('hr-einstellungen')['geburtstagVersand'][pe]['gruss'] == HEUTE.isoformat())
# ── Oberfläche ──
with sync_playwright() as p:
    br = p.chromium.launch()
    for breite in (1280, 390):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.2'}, locale='de-DE', timezone_id='Europe/Berlin')
        ctx.add_init_script("try { localStorage.setItem('hr-verfall-gesehen', 'hr-verfall-' + new Intl.DateTimeFormat('sv-SE', {timeZone: 'Europe/Berlin'}).format(new Date())); } catch (e) {}")
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-app:not([hidden])')
        pg.click('[data-tab="geburtstage"]'); pg.wait_for_selector('#gb-tabelle tbody tr')
        t = pg.text_content('#gb-tabelle')
        check(f'Reiter „Geburtstage“ ({breite} px): Anna und Erik heute hervorgehoben, Bernd morgen', 'Anna Apfel' in t and pg.locator('#gb-tabelle tr.hr-gb-heute').count() == 2
              and 'morgen' in t and 'eingeschaltet' in pg.text_content('#gb-hinweis'), t[:200])
        breit = pg.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1')
        check(f'… ohne waagerechtes Scrollen ({breite} px)', breit)
        pg.screenshot(path=os.path.join(SH, f'hr_geburtstage_{breite}.png'), full_page=True)
        # noch kein Geburtsdatum eingetragen (Antwort ohne Zeilen): die Meldung bleibt ganz lesbar
        pg.route('**/api/?action=hr_geburtstage*', lambda r: r.fulfill(json={**r.fetch().json(), 'zeilen': []}))
        pg.click('[data-tab="mein"]'); pg.click('[data-tab="geburtstage"]'); pg.wait_for_selector('#gb-tabelle td.gedaempft')
        leer = pg.evaluate("(() => { const t = document.querySelector('#gb-tabelle td'), r = document.createRange(); r.selectNodeContents(t); return [t.textContent, Math.round(r.getBoundingClientRect().right), Math.round(t.closest('div').getBoundingClientRect().right)]; })()")
        check(f'ohne Geburtsdaten ({breite} px): Hinweis ganz im Kasten', leer[0].startswith('Noch bei keinem') and leer[1] <= leer[2], leer)
        ctx.close()
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)
smtp.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
