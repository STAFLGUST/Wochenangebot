"""Testgruppe bestellung_archiv: Archiv der Bestellwünsche (Inhaber 07.12.2026: 10 Jahre aufbewahren, archiviert, per Knopf) –
Auswahl (nur erledigt/storniert, kein wartender Versand, höchste Nummer des Jahres bleibt), Rechte, Archivansicht nur lesen,
Nummernvergabe danach, Wiederholung nach Abbruch, Oberfläche (Desktop und 390 px)."""
import json, sys, time
from playwright.sync_api import sync_playwright
from kunden_hilfe import B, Client
from order_setup import setup, PW
from umgebung import SH, storage_raw, storage_write

res = []
def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else f'  {i}'))
def doc(name):
    raw = storage_raw(name)
    return json.loads(raw.split('?>\n', 1)[-1]) if raw else None

smtp, a, k, other, kid, payload, nr1 = setup()
jahr = nr1[2:6]
nrs = [nr1] + [k.call('kunde_bestellung', {**payload, 'requestId': f'archiv-request-{i:012d}'})[1]['nr'] for i in range(2, 5)]
check('vier Bestellwünsche fortlaufend nummeriert', [int(n[7:]) for n in nrs] == [1, 2, 3, 4], nrs)

def abschliessen(nr, ziel):
    for w in (['in_bearbeitung', 'bestaetigt', 'erledigt'] if ziel == 'erledigt' else ['storniert']):
        o = a.call('bestellung&nr=' + nr)[1]['order']
        assert a.call('bestellung_save', {'nr': nr, 'revision': o['revision'], 'workflow': w, 'assignee': '', 'note': ''})[0] == 200
abschliessen(nrs[0], 'erledigt'); abschliessen(nrs[1], 'storniert'); abschliessen(nrs[3], 'erledigt')

# ---------- Rechte ----------
a.call('user_save', {'username': 'viewer.archiv', 'name': 'Viewer Archiv', 'role': 'viewer', 'active': True, 'password': 'Leserin-Zugang-1', 'mustChange': False})
v = Client(); v.call('login', {'username': 'viewer.archiv', 'password': 'Leserin-Zugang-1'})
check('ohne Anmeldung 401', Client().call('bestellungen_archivieren', {'confirm': True})[0] == 401)
check('Kunde 401', k.call('bestellungen_archivieren', {'confirm': True})[0] == 401)
check('Leserolle ohne bestellungen.bearbeiten 403', v.call('bestellungen_archivieren', {'confirm': True})[0] == 403)
check('nur per POST', a.call('bestellungen_archivieren')[0] == 405)
check('ohne Bestätigung 422', a.call('bestellungen_archivieren', {})[0] == 422)
check('Kunden haben kein Archiv', k.call('kunde_bestellungen&archiv=' + jahr)[0] == 422)
check('ungültiges Archivjahr 422', a.call('bestellungen&archiv=20x6')[0] == 422)

# ---------- Archivieren ----------
r = a.call('bestellungen_archivieren', {'confirm': True})
check('erledigt und storniert archiviert, offener Vorgang und höchste Nummer des Jahres bleiben', r[0] == 200 and r[1]['anzahl'] == 2, r)
aktiv = a.call('bestellungen')[1]
check('aktuelle Liste: nur noch offener Vorgang und letzte Nummer', sorted(o['nr'] for o in aktiv['orders']) == sorted([nrs[2], nrs[3]]) and aktiv['archivJahre'] == [jahr], aktiv)
ar = a.call('bestellungen&archiv=' + jahr)[1]
check('Archiv des Jahres: beide Vorgänge, aufbewahrt bis Ende des 10. Jahres', sorted(o['nr'] for o in ar['orders']) == sorted(nrs[:2])
      and ar['aufbewahrenBis'] == f'{int(jahr) + 10}-12-31' and ar['archiv'] == jahr, ar)
check('Archiv: Suche und Statusfilter wie in der Liste', a.call(f'bestellungen&archiv={jahr}&workflow=storniert')[1]['total'] == 1
      and a.call(f'bestellungen&archiv={jahr}&q=' + nrs[0])[1]['total'] == 1)
d = a.call(f'bestellung&nr={nrs[0]}&archiv={jahr}')
check('Archiv: Vorgang mit Positionen und Zeitpunkt der Archivierung', d[0] == 200 and d[1]['order']['positions'] and d[1]['order']['archiviert']['von'] and d[1]['order']['archiviert']['t'], d)
check('archivierter Vorgang nicht mehr in der aktuellen Liste', a.call('bestellung&nr=' + nrs[0])[0] == 404)
check('… und nicht mehr änderbar', a.call('bestellung_save', {'nr': nrs[0], 'revision': d[1]['order']['revision'], 'workflow': 'erledigt', 'assignee': '', 'note': ''})[0] == 404)
check('Leserolle darf das Archiv nicht sehen (wie die Liste)', v.call('bestellungen&archiv=' + jahr)[0] == 403)
check('Kunde sieht archivierte Vorgänge nicht mehr', sorted(o['nr'] for o in k.call('kunde_bestellungen')[1]['orders']) == sorted([nrs[2], nrs[3]]))
check('Protokoll vermerkt die Archivierung', '2 abgeschlossene Bestellwünsche archiviert' in json.dumps(a.call('log')[1], ensure_ascii=False))
check('Archiv liegt in eigenem Dokument (Mitarbeiterseite)', len((doc('bestellungen-archiv/' + jahr) or {}).get('bestellungen', [])) == 2)

n5 = k.call('kunde_bestellung', {**payload, 'requestId': 'archiv-request-000000000005'})[1]['nr']
check('Nummernvergabe läuft nach dem Archivieren weiter (keine doppelte Nummer)', n5 == f'B-{jahr}-0005', n5)
check('mit neuer höchster Nummer wird die bisherige letzte archiviert', a.call('bestellungen_archivieren', {'confirm': True})[1]['anzahl'] == 1 and nrs[3] in [o['nr'] for o in doc('bestellungen-archiv/' + jahr)['bestellungen']])

# Abbruch zwischen Archiv und Liste: Vorgang steht doppelt – der nächste Lauf nimmt ihn aus der Liste, ohne ihn doppelt zu archivieren
alle = doc('bestellungen'); alt = [o for o in doc('bestellungen-archiv/' + jahr)['bestellungen'] if o['nr'] == nrs[0]][0]
storage_write('bestellungen', alle + [{k_: v_ for k_, v_ in alt.items() if k_ not in ('archiviert', 'archiviertVon')}])
r = a.call('bestellungen_archivieren', {'confirm': True})
arch = [o['nr'] for o in doc('bestellungen-archiv/' + jahr)['bestellungen']]
check('nach Abbruch: aus der Liste genommen, im Archiv genau einmal', r[1]['anzahl'] == 1 and arch.count(nrs[0]) == 1 and nrs[0] not in [o['nr'] for o in doc('bestellungen')], (r, arch))

# wartender Versand: bleibt aktiv, auch wenn abgeschlossen
alle = doc('bestellungen')
for o in alle:
    if o['nr'] == nrs[2]:
        o['workflow'] = 'erledigt'; o['outbox'] = [{**(o.get('outbox') or [{}])[0], 'state': 'queued'}]
storage_write('bestellungen', alle)
check('abgeschlossen, aber Versand wartet: nicht archiviert', a.call('bestellungen_archivieren', {'confirm': True})[1]['anzahl'] == 0 and nrs[2] in [o['nr'] for o in doc('bestellungen')])

# ---------- Oberfläche ----------
abschliessen(n5, 'storniert')
k.call('kunde_bestellung', {**payload, 'requestId': 'archiv-request-000000000006'})   # danach ist n5 nicht mehr die höchste Nummer
with sync_playwright() as p:
    br = p.chromium.launch(); errors = []
    pg = br.new_page(viewport={'width': 1440, 'height': 950}); pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(B + '/admin/'); pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('tr[data-id]')
    pg.click('#vt-orders'); pg.wait_for_selector('[data-orders-archivieren]')
    pg.screenshot(path=SH + '/bestellungen-archivknopf.png')
    check('Knopf „Abgeschlossene archivieren“ und Archivauswahl', pg.locator('#orders-filter [name=archiv] option').count() == 2)
    pg.click('[data-orders-archivieren]'); pg.wait_for_selector('#dlg-confirm[open]')
    check('Bestätigung erklärt, was passiert', 'Kunden sehen sie im Portal nicht mehr' in pg.inner_text('#dlg-confirm'))
    pg.click('#confirm-body [data-v="1"]')
    pg.wait_for_function("document.body.innerText.includes('1 Bestellwunsch archiviert')")
    pg.wait_for_function(f"!document.querySelector('#view-orders').innerText.includes('{n5}') && document.querySelector('#orders-filter [name=archiv]')")
    check('nach dem Archivieren: Vorgang aus der Liste', n5 not in pg.inner_text('#view-orders'))
    pg.select_option('#orders-filter [name=archiv]', jahr); pg.click('#orders-filter [type=submit]')
    pg.wait_for_function(f"document.querySelector('#view-orders').innerText.includes('aufbewahrt bis 31.12.{int(jahr) + 10}')")
    check('Archivansicht: ohne Archivierknopf', pg.locator('[data-orders-archivieren]').count() == 0)
    pg.screenshot(path=SH + '/bestellungen-archiv.png')
    pg.click(f'[data-order-nr="{nrs[0]}"]'); pg.wait_for_selector('#order-edit-form')
    check('archivierter Vorgang: nur lesen', pg.locator('#order-edit-form [type=submit]').is_hidden() and pg.locator('#order-edit-form [name=workflow]').is_disabled())
    pg.click('#order-edit-form [data-close]')
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_selector('[data-order-nr]')
    pg.screenshot(path=SH + '/bestellungen-archiv-mobil.png')
    check('390 px: kein waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth') <= 390)
    check('keine JavaScript-Fehler', not errors, errors)
    br.close()
smtp.close()
print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
