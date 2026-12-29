"""Modul Lernen (app/module/lernen/, Oberfläche lernen.intern auf dem Host des Dashboards, Auftrag des Inhabers 29.12.2026: „jeder
soll seine eigene sehen aber es soll auch eine Möglichkeit geben per recht zb für die GF den Fortschritt der Personen zu sehen“).
Geprüft: Register; Host-Regel; Rechte serverseitig (ohne Anmeldung 401, ohne Zugang und ohne „fortschritt“ 403, CSRF, GET);
nur Übungen zu eigenen Rechten; Abschluss (unbekannte und fremde Übung 404); eigener Stand ohne den der anderen; neue Fassung;
gelöschte Mitarbeiter; Oberfläche am PC und Handy, hell und dunkel. Den Ablauf jeder Übung prüft die Gruppe lernen_spielen."""
import json
import os
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from kunden_hilfe import B, Client
from umgebung import REPO, SH, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
VERZEICHNIS = json.loads((Path(REPO) / 'app/module/lernen/verzeichnis.json').read_text(encoding='utf-8'))
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i and not c else ''))


def dokument():
    return json.loads((storage_raw('lernen-stand') or 'null').split('?>\n', 1)[-1])


A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)

# ---------- Register und Host ----------
m = next((x for x in A.call('module_status')[1]['module'] if x['id'] == 'lernen'), None)
check('Register: Modul Lernen im Bereich „Anwendungen“ mit eigenem Zeichen, freigegeben auf dem Host des Dashboards',
      m and m['dashboard'] and m.get('gruppe') == 'anwendungen' and m['icon'] == 'book' and m['kachel']['adresse'] == 'https://dashboard-stafl.de/module/lernen/', m)
PHP = r'''define('WA_API', 1); chdir($argv[1] . '/app/api'); $_SERVER['WA_OIDC'] = '1'; require 'lib/laden.php'; $out = [];
foreach (['dashboard.start', 'crm.intern', 'angebot.kunden'] as $h) { $_SERVER['WA_OBERFLAECHE'] = $h;
  foreach (['lernen_start', 'start_heute', 'crm_start'] as $a) $out[$h][$a] = !host_fremd(AKTIONEN[$a]); }
echo json_encode($out);'''
p = subprocess.run(['php', '-r', PHP, REPO], capture_output=True, text=True)
h = json.loads(p.stdout) if p.stdout.startswith('{') else {}
check('Host: Aktionen von Lernen nur auf dem Host des Dashboards, dort sonst nur dessen eigene (GR-109)', h.get('dashboard.start') == {'lernen_start': True, 'start_heute': True, 'crm_start': False}
      and h.get('crm.intern') == {'lernen_start': False, 'start_heute': False, 'crm_start': True} and not h.get('angebot.kunden', {}).get('lernen_start', True), p.stdout[:300] + p.stderr[:300])

# ---------- Mitarbeiter ----------
USERS = {'ole': ('Ole Ohne', [], []), 'hans': ('Hans Hausmeister', ['hausmeister.bearbeiten'], []), 'gerda': ('Gerda Geschäftsführung', ['lernen.fortschritt'], []), 'nora': ('Nora Nichtlerner', [], ['lernen.zugang'])}
for user, (name, grant, deny) in USERS.items():
    A.call('user_save', {'id': '', 'name': name, 'username': user, 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-55', 'mustChange': False, 'email': f'{user}@example.org', 'grant': grant, 'deny': deny})
A.call('user_save', {'id': '', 'name': 'Inge Inaktiv', 'username': 'inge', 'role': 'viewer', 'active': False, 'password': 'Leser-Zugang-55', 'mustChange': False, 'email': 'inge@example.org'})
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}


def login(user):
    c = Client('198.51.100.' + str(10 + list(USERS).index(user)))
    code, r = c.call('login', {'username': user, 'password': 'Leser-Zugang-55'})
    assert code == 200, (user, code, r)
    return c


OLE, HANS, GERDA, NORA = (login(u) for u in USERS)

# ---------- Rechte ----------
C0 = Client('198.51.100.9')
check('ohne Anmeldung 401', all(C0.call(a, d)[0] == 401 for a, d in (('lernen_start', None), ('lernen_geschafft', {'id': 'dash-start'}), ('lernen_fortschritt', None))))
check('ohne Zugang zum Modul: jede Aktion 403', all(NORA.call(a, d)[0] == 403 for a, d in (('lernen_start', None), ('lernen_geschafft', {'id': 'dash-start'}), ('lernen_fortschritt', None))))
check('Fortschritt aller: ohne eigenes Recht 403, mit Recht und als Administrator 200', OLE.call('lernen_fortschritt')[0] == 403 and HANS.call('lernen_fortschritt')[0] == 403
      and GERDA.call('lernen_fortschritt')[0] == 200 and A.call('lernen_fortschritt')[0] == 200)
o, s, a, g = (c.call('lernen_start')[1] for c in (OLE, HANS, A, GERDA))
check('jeder Mitarbeiter hat Übungen, ohne dass jemand ein Recht vergibt', {'dash-start', 'hr-urlaub', 'be-mhd'} <= set(o['uebungen']), sorted(o['uebungen']))
check('nur Übungen zu eigenen Rechten: Hausmeister sieht das Abarbeiten, andere nicht; nichts nur für Administratoren', 'hm-abarbeiten' in s['uebungen'] and 'hm-einstellen' in s['uebungen']
      and not {'hm-abarbeiten', 'hm-einstellen', 'vw-mitarbeiter', 'crm-notiz', 'hr-genehmigen'} & set(o['uebungen']), sorted(o['uebungen']))
check('Administrator sieht alle Übungen', set(a['uebungen']) == set(VERZEICHNIS), set(VERZEICHNIS) - set(a['uebungen']))
check('Anwendungen in der Reihenfolge der Seitenleiste, Dashboard zuerst, nur mit Übung', list(a['module'])[:3] == ['dashboard', 'angebot', 'bestand'] and set(o['module']) == {u['modul'] for u in o['uebungen'].values()}, list(a['module']))
check('Knopf „Fortschritt“ nur mit dem Recht', [x['fortschritt'] for x in (o, s, a, g)] == [False, False, True, True])

# ---------- Abschluss ----------
check('noch nichts geschafft', set(o['stand']) == set(o['uebungen']) and not any(o['stand'].values()), o['stand'])
check('Abschluss nur per POST (405)', OLE.call('lernen_geschafft')[0] == 405)
csrf, OLE.csrf = OLE.csrf, ''
check('Abschluss ohne Sicherheitsprüfung (CSRF) 403', OLE.call('lernen_geschafft', {'id': 'dash-start'})[0] == 403)
OLE.csrf = csrf
check('unbekannte Übung, fremde Übung und falsche Angaben 404', all(OLE.call('lernen_geschafft', d)[0] == 404 for d in ({'id': 'gibt-es-nicht'}, {'id': 'hm-abarbeiten'}, {'id': 'vw-recht'}, {'id': ['dash-start']}, {})) and dokument() is None)
st, r = OLE.call('lernen_geschafft', {'id': 'dash-start', 'person': ids['hans'], 'dauer': 12})
check('geschafft: Zeitpunkt und aktueller Ablauf', st == 200 and r['stand']['aktuell'] is True and r['stand']['t'].endswith('Z'), r)
HANS.call('lernen_geschafft', {'id': 'hm-abarbeiten'}); HANS.call('lernen_geschafft', {'id': 'hr-urlaub'})
o, s = OLE.call('lernen_start')[1], HANS.call('lernen_start')[1]
check('eigener Stand: nur die eigenen Abschlüsse', [k for k, v in o['stand'].items() if v] == ['dash-start'] and sorted(k for k, v in s['stand'].items() if v) == ['hm-abarbeiten', 'hr-urlaub'], o['stand'])
check('eigener Stand verrät nichts über andere', 'Hans' not in json.dumps(o) and ids['hans'] not in json.dumps(o))
d = dokument()
check('gespeichert ist je Übung nur Zeitpunkt und Fassung, immer am eigenen Konto', set(d['stand']) == {ids['ole'], ids['hans']} and d['stand'][ids['ole']] == {'dash-start': {'t': r['stand']['t'], 'fassung': VERZEICHNIS['dash-start']['fassung']}}, d)

# ---------- Fortschritt aller ----------
f = GERDA.call('lernen_fortschritt')[1]
leute = {p['name']: p for p in f['mitarbeiter']}
check('Fortschritt: alle aktiven Mitarbeiter, auch ohne Abschluss – ohne inaktive und ohne solche, die nicht üben dürfen', {'Ole Ohne', 'Hans Hausmeister', 'Gerda Geschäftsführung'} <= set(leute) and not {'Inge Inaktiv', 'Nora Nichtlerner'} & set(leute), sorted(leute))
check('Fortschritt je Mitarbeiter: nur Übungen, die er machen kann', set(leute['Ole Ohne']['uebungen']) == set(o['uebungen']) and leute['Ole Ohne']['uebungen'] == o['stand'] and leute['Hans Hausmeister']['uebungen'] == s['stand'])
check('Fortschritt enthält nur Kennung, Name und Stand (keine E-Mail, keine Rollen)', all(set(p) == {'id', 'name', 'uebungen'} for p in f['mitarbeiter']) and 'example.org' not in json.dumps(f))
d = dokument(); d['stand'][ids['ole']]['dash-start']['fassung'] = 0
storage_write('lernen-stand', d)
check('neue Fassung: älterer Abschluss gilt als „Ablauf geändert“', OLE.call('lernen_start')[1]['stand']['dash-start']['aktuell'] is False)
A.call('user_delete', {'id': ids['hans']})
GERDA.call('lernen_geschafft', {'id': 'dash-start'})
check('gelöschter Mitarbeiter: Stand verschwindet mit dem nächsten Abschluss', set(dokument()['stand']) == {ids['ole'], ids['gerda']}, dokument())
check('Protokoll: Üben wird nicht protokolliert', 'dash-start' not in json.dumps(A.call('audit')[1]))

# ---------- Oberfläche ----------
errs = []
with sync_playwright() as p:
    br = p.chromium.launch()

    def seite(user, ziel='', handy=False, schema='light', warte='.ln-module'):
        ctx = br.new_context(viewport={'width': 390, 'height': 844} if handy else {'width': 1440, 'height': 900}, color_scheme=schema, has_touch=handy, is_mobile=handy, locale='de-DE', timezone_id='Europe/Berlin')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', PW if user == 'admin' else 'Leser-Zugang-55'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/lernen/' + ziel); pg.wait_for_selector(warte)
        return pg

    n = seite('nora', warte='#ln-err:not([hidden])')
    check('ohne Zugang: Hinweis statt Inhalt, nicht in der Seitenleiste', n.is_hidden('#ln-app') and n.locator('#r-leiste [data-modul="lernen"]').count() == 0, n.inner_text('#ln-err'))
    n.context.close()

    o = seite('ole')
    check('Mitarbeiter: eigene Übungen, kein Reiter „Fortschritt“', o.locator('.ln-zeile').count() == len(OLE.call('lernen_start')[1]['uebungen']) and o.is_hidden('#ln-reiter'))
    check('geänderter Ablauf steht als „Ablauf geändert“ in der Liste', o.inner_text('[data-uebung="dash-start"] .ln-stand') == 'Ablauf geändert')
    o.wait_for_selector('#ln-blick iframe'); o.screenshot(path=SH + '/lernen-uebungen-1440.png', full_page=True)
    o.evaluate("location.hash = 'fortschritt'"); o.wait_for_selector('.ln-module')
    check('Fortschritt über die Adresse: ohne Recht nur die eigenen Übungen', o.locator('.ln-team').count() == 0)
    o.click('.ln-zeile[data-uebung="dash-start"]')
    o.wait_for_selector('#ln-licht.an')
    fr = o.frame_locator('#ln-geraet iframe')
    fr.locator('#db-fav-bearbeiten').click()   # daneben: bewirkt nichts
    check('Klick neben das Ziel bewirkt nichts', o.inner_text('#ln-schritte .jetzt b') == 'Heute für Sie' and fr.locator('#db-fav-wahl').is_hidden())
    o.click('#ln-schritte [data-tu=weiter]')
    for _ in range(3): o.click('#ln-schritte [data-tu=zeigen]'); o.wait_for_timeout(150)
    for _ in range(2): o.click('#ln-schritte [data-tu=weiter]')
    o.wait_for_selector('#ln-ende .ln-ende h2'); o.screenshot(path=SH + '/lernen-ende-1440.png')
    o.click('#ln-ende [data-tu=frei]')
    fr.locator('#db-aktionen a').first.click()
    o.wait_for_selector('#ln-toast.show')
    check('Frei ausprobieren: Verweise führen nicht aus der Übung heraus', 'gehört nicht zu dieser Übung' in o.inner_text('#ln-toast') and '/dashboard/' in o.locator('#ln-geraet iframe').element_handle().content_frame().url)
    o.click('#ln-ende [data-tu=zu]')
    o.wait_for_selector('[data-uebung="dash-start"] .ln-stand.ok')
    check('nach dem Üben: Haken in der Liste, am Server gespeichert', o.inner_text('[data-uebung="dash-start"] .ln-stand').startswith('✓') and OLE.call('lernen_start')[1]['stand']['dash-start']['aktuell'] is True)
    o.click('.ln-zeile[data-uebung="hr-urlaub"]'); o.wait_for_selector('#ln-licht.an'); o.keyboard.press('Escape')
    o.wait_for_selector('#ln-spieler', state='hidden')
    check('Escape verlässt die Übung, ohne sie abzuschließen', OLE.call('lernen_start')[1]['stand']['hr-urlaub'] is None and o.url.endswith('/module/lernen/#'), o.url)
    o.context.close()

    g = seite('gerda', '#fortschritt', warte='.ln-teamzeile')
    namen = g.locator('.ln-teamzeile b').all_inner_texts()
    check('Fortschritt: alle Mitarbeiter nach Namen', namen == sorted(namen, key=str.lower) and {'Gerda Geschäftsführung', 'Ole Ohne'} <= set(namen), namen)
    g.screenshot(path=SH + '/lernen-fortschritt-1440.png')
    g.fill('#ln-suche', 'ole')
    check('Fortschritt: Suche nach Namen', g.locator('.ln-teamzeile b').all_inner_texts() == ['Ole Ohne'])
    g.click('.ln-teamzeile'); g.wait_for_selector('#dlg-person[open]')
    g.wait_for_timeout(400)   # nur fürs Bild: Fenster fertig eingeblendet
    check('Fortschritt: je Mitarbeiter jede Übung mit Datum oder „Offen“', '✓' in g.inner_text('#pe-liste') and 'Offen' in g.inner_text('#pe-liste') and g.inner_text('#pe-stand').startswith('1 von '), g.inner_text('#pe-stand'))
    g.screenshot(path=SH + '/lernen-person-1440.png'); g.context.close()

    for user, ziel, name, warte in (('admin', '', 'uebungen', '.ln-module'), ('gerda', '#fortschritt', 'fortschritt', '.ln-teamzeile')):
        for schema in ('light', 'dark'):
            h = seite(user, ziel, handy=True, schema=schema, warte=warte)
            check(f'Handy ({name}, {schema}): kein Querscrollen', h.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            h.screenshot(path=SH + f'/lernen-{name}-390-{schema}.png')
            if name == 'uebungen' and schema == 'light':
                pc = next(k for k, v in VERZEICHNIS.items() if v['pc'])
                h.click(f'.ln-zeile[data-uebung="{pc}"]'); h.wait_for_selector('#ln-toast.show')
                check('Handy: Übung „nur am Computer“ startet nicht und sagt warum', 'nur am Computer' in h.inner_text('#ln-toast') and h.is_hidden('#ln-spieler'))
            h.context.close()
    d = seite('admin', schema='dark'); d.wait_for_selector('#ln-blick iframe'); d.wait_for_timeout(1500); d.screenshot(path=SH + '/lernen-uebungen-1440-dunkel.png', full_page=True); d.context.close()
    check('keine JavaScript-Fehler', not errs, errs[:3])
    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
