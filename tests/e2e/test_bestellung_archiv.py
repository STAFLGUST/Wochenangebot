"""Testgruppe bestellung_archiv: Archiv der Bestellwünsche (Inhaber 07.12.2026: 10 Jahre aufbewahren, archiviert, per Knopf) –
Auswahl (nur abgeschlossen, ohne offene E-Mail, frühestens einen Tag nach Eingang, die höchste Nummer bleibt), Rechte,
Archivansicht nur lesen, Nummernvergabe danach, Jahreswechsel, Wiederholung nach Abbruch mit neuerer Fassung, Oberfläche
(Desktop und 390 px). Läuft ein Lauf über Mitternacht am 31.12., stimmen die erwarteten Nummern nicht (selten, bewusst)."""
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
def nummern(name):
    d = doc(name) or ([] if name == 'bestellungen' else {})
    return [o['nr'] for o in (d if name == 'bestellungen' else d.get('bestellungen', []))]
def aendern(nrs, **felder):   # Vorgänge direkt im Speicher ändern (Alter, Versandzustand …)
    alle = doc('bestellungen')
    for o in alle:
        if o['nr'] in nrs: o.update(felder)
    storage_write('bestellungen', alle)
def ohne_archivvermerk(o):
    return {x: y for x, y in o.items() if x not in ('archiviert', 'archiviertVon')}
VOR_2_TAGEN = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 2 * 86400))

smtp, a, k, other, kid, payload, nr1 = setup()
archivieren = lambda: a.call('bestellungen_archivieren', {'confirm': True})
neu = lambda i: k.call('kunde_bestellung', {**payload, 'requestId': f'archiv-request-{i:012d}'})[1]['nr']
jahr = nr1[2:6]
nrs = [nr1] + [neu(i) for i in range(2, 5)]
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
check('am Tag des Eingangs nichts (Wiederholungsschutz und Tagesgrenze brauchen die Vorgänge)', archivieren()[1]['anzahl'] == 0)
aendern(nrs, t=VOR_2_TAGEN)
r = archivieren()
check('erledigt und storniert archiviert, offener Vorgang und höchste Nummer bleiben', r[0] == 200 and r[1]['anzahl'] == 2, r)
aktiv = a.call('bestellungen')[1]
check('aktuelle Liste: nur noch offener Vorgang und letzte Nummer', sorted(o['nr'] for o in aktiv['orders']) == sorted([nrs[2], nrs[3]]) and aktiv['archivJahre'] == [jahr], aktiv)
ar = a.call('bestellungen&archiv=' + jahr)[1]
check('Archiv des Jahres: beide Vorgänge, aufbewahrt bis Ende des 10. Jahres', sorted(o['nr'] for o in ar['orders']) == sorted(nrs[:2])
      and ar['aufbewahrenBis'] == f'{int(jahr) + 10}-12-31', ar)
check('Archiv: Suche und Statusfilter wie in der Liste', a.call(f'bestellungen&archiv={jahr}&workflow=storniert')[1]['total'] == 1
      and a.call(f'bestellungen&archiv={jahr}&q=' + nrs[0])[1]['total'] == 1)
d = a.call(f'bestellung&nr={nrs[0]}&archiv={jahr}')
check('Archiv: Vorgang mit Positionen und Zeitpunkt der Archivierung', d[0] == 200 and d[1]['order']['positions'] and d[1]['order']['archiviert']['von'] and d[1]['order']['archiviert']['t'], d)
check('archivierter Vorgang nicht mehr in der aktuellen Liste', a.call('bestellung&nr=' + nrs[0])[0] == 404)
check('… und nicht mehr änderbar', a.call('bestellung_save', {'nr': nrs[0], 'revision': d[1]['order']['revision'], 'workflow': 'erledigt', 'assignee': '', 'note': ''})[0] == 404)
check('Leserolle darf das Archiv nicht sehen (wie die Liste)', v.call('bestellungen&archiv=' + jahr)[0] == 403)
check('Kunde sieht archivierte Vorgänge nicht mehr (Liste und Einzelansicht)', sorted(o['nr'] for o in k.call('kunde_bestellungen')[1]['orders']) == sorted([nrs[2], nrs[3]])
      and k.call('kunde_bestellung_detail&nr=' + nrs[0])[0] == 404)
check('Protokoll vermerkt die Archivierung', '2 abgeschlossene Bestellwünsche archiviert' in json.dumps(a.call('log')[1], ensure_ascii=False))
check('Archiv liegt in eigenem Dokument', sorted(nummern('bestellungen-archiv/' + jahr)) == sorted(nrs[:2]))

n5 = neu(5)
check('Nummernvergabe läuft nach dem Archivieren weiter (keine doppelte Nummer)', n5 == f'B-{jahr}-0005', n5)
check('mit neuer höchster Nummer wird die bisherige letzte archiviert', archivieren()[1]['anzahl'] == 1 and nrs[3] in nummern('bestellungen-archiv/' + jahr))

# Abbruch zwischen Archiv und Liste, danach in der Liste noch geändert: die neuere Fassung ersetzt die archivierte
alt = ohne_archivvermerk([o for o in doc('bestellungen-archiv/' + jahr)['bestellungen'] if o['nr'] == nrs[0]][0])
storage_write('bestellungen', doc('bestellungen') + [{**alt, 'revision': alt['revision'] + 1, 'note': 'neuere Fassung'}])
r = archivieren()
fassungen = [o for o in doc('bestellungen-archiv/' + jahr)['bestellungen'] if o['nr'] == nrs[0]]
check('nach Abbruch: aus der Liste, im Archiv genau einmal und in der neueren Fassung', r[1]['anzahl'] == 1 and len(fassungen) == 1 and fassungen[0]['note'] == 'neuere Fassung'
      and nrs[0] not in nummern('bestellungen'), (r, fassungen))

# offene E-Mail (wartend oder fehlgeschlagen – „Nachsenden“ geht nur in der Liste): bleibt aktiv
o3 = [o for o in doc('bestellungen') if o['nr'] == nrs[2]][0]
aendern([nrs[2]], workflow='erledigt', outbox=[{**o3['outbox'][0], 'state': 'failed'}])
check('abgeschlossen, aber E-Mail fehlgeschlagen: nicht archiviert', archivieren()[1]['anzahl'] == 0 and nrs[2] in nummern('bestellungen'))

# Jahreswechsel: ein Vorgang des Vorjahres geht ins Archiv des Vorjahres, die Nummern des laufenden Jahres zählen weiter
vorjahr = str(int(jahr) - 1)
storage_write('bestellungen', doc('bestellungen') + [{**alt, 'nr': f'B-{vorjahr}-0009'}])
check('Vorjahresvorgang ins Archiv des Vorjahres', archivieren()[1]['anzahl'] == 1 and nummern('bestellungen-archiv/' + vorjahr) == [f'B-{vorjahr}-0009']
      and a.call('bestellungen')[1]['archivJahre'] == [jahr, vorjahr])
check('nächste Nummer weiter im laufenden Jahr', neu(6) == f'B-{jahr}-0006')

# ---------- Oberfläche ----------
abschliessen(n5, 'storniert'); aendern([n5], t=VOR_2_TAGEN)
with sync_playwright() as p:
    br = p.chromium.launch(); errors = []
    pg = br.new_page(viewport={'width': 1440, 'height': 950}); pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(B + '/admin/'); pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('tr[data-id]')
    pg.click('#vt-orders'); pg.wait_for_selector('[data-orders-archivieren]')
    pg.screenshot(path=SH + '/bestellungen-archivknopf.png')
    check('Knopf „Abgeschlossene archivieren“ und Archivauswahl (aktuell + zwei Jahre)', pg.locator('#orders-filter [name=archiv] option').count() == 3)
    pg.click('[data-orders-archivieren]'); pg.wait_for_selector('#dlg-confirm[open]')
    check('Bestätigung erklärt, was passiert', 'Kunden sehen archivierte Vorgänge im Portal nicht mehr' in pg.inner_text('#dlg-confirm'))
    pg.click('#confirm-body [data-v="1"]')
    pg.wait_for_function("document.body.innerText.includes('1 Bestellwunsch archiviert')")
    pg.wait_for_function(f"!document.querySelector('#view-orders').innerText.includes('{n5}') && document.querySelector('#orders-filter [name=archiv]')")
    check('nach dem Archivieren: Vorgang aus der Liste', n5 not in pg.inner_text('#view-orders'))
    pg.select_option('#orders-filter [name=archiv]', jahr); pg.click('#orders-filter [type=submit]')
    pg.wait_for_function(f"document.querySelector('#view-orders').innerText.includes('aufbewahrt bis 31.12.{int(jahr) + 10}')")
    check('Archivansicht: ohne Archivierknopf, Status nur abgeschlossene', pg.locator('[data-orders-archivieren]').count() == 0
          and pg.locator('#orders-filter [name=workflow] option').count() == 3)
    pg.screenshot(path=SH + '/bestellungen-archiv.png')
    pg.click(f'[data-order-nr="{nrs[0]}"]'); pg.wait_for_selector('#order-edit-form')
    check('archivierter Vorgang: nur lesen', pg.locator('#order-edit-form [type=submit]').is_hidden() and pg.locator('#order-edit-form [name=workflow]').is_disabled())
    pg.click('#order-edit-form [data-close]')
    # erst nach einem offenen Status filtern, dann ins Archiv: dort gibt es ihn nicht, der Filter fällt weg
    anzeigen = lambda: pg.click('#orders-filter [type=submit]')   # noqa: E731
    pg.select_option('#orders-filter [name=archiv]', ''); anzeigen(); pg.wait_for_selector('[data-orders-archivieren]')
    pg.select_option('#orders-filter [name=workflow]', 'neu'); anzeigen()
    pg.wait_for_function("document.querySelector('#orders-filter [name=workflow]').value === 'neu' && !document.querySelector('#view-orders .ord-storniert, #view-orders .ord-erledigt')")
    pg.select_option('#orders-filter [name=archiv]', jahr); anzeigen()
    pg.wait_for_function("document.querySelector('#view-orders').innerText.includes('aufbewahrt bis')")
    check('Archiv nach dem Filter „Neu“: „Alle Status“ zeigt auch wirklich alle', pg.input_value('#orders-filter [name=workflow]') == ''
          and pg.locator('[data-order-nr]').count() == a.call('bestellungen&archiv=' + jahr)[1]['total'] > 0, pg.inner_text('#view-orders')[-300:])
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_selector('[data-order-nr]')
    pg.screenshot(path=SH + '/bestellungen-archiv-mobil.png')
    check('390 px: kein waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth') <= 390)
    # Kunde, dessen Vorgänge alle archiviert sind: nicht „noch keine gesendet“
    for nr in [o['nr'] for o in k.call('kunde_bestellungen')[1]['orders']]:
        if a.call('bestellung&nr=' + nr)[1]['order']['workflow'] not in ('erledigt', 'storniert'): abschliessen(nr, 'storniert')
    storage_write('bestellungen', [{**o, 't': VOR_2_TAGEN, 'outbox': [{**j, 'state': 'sent'} for j in o.get('outbox', [])]} for o in doc('bestellungen')])
    other.call('kunde_bestellung', {**payload, 'angebot': 'std', 'requestId': 'archiv-request-000000000099'})   # höchste Nummer gehört jetzt einem anderen Kunden
    archivieren()
    check('Vorbereitung: alle Vorgänge des Kunden archiviert', k.call('kunde_bestellungen')[1]['total'] == 0, k.call('kunde_bestellungen')[1])
    kp = br.new_page(viewport={'width': 1280, 'height': 900}); kp.on('pageerror', lambda e: errors.append(str(e)))
    kp.goto(B + '/'); kp.click('#btn-kunde-login'); kp.fill('#kl-form [name=username]', 'kantine.test'); kp.fill('#kl-form [name=password]', 'Kantine-Kennwort-5')
    kp.click('#kl-form [type=submit]'); kp.wait_for_selector('#btn-kunde'); kp.wait_for_selector('html[data-bereit]')
    kp.click('#btn-kunde'); kp.click('[data-kact=orders]'); kp.wait_for_selector('#dlg-customer-orders .dlg-foot')
    txt = kp.inner_text('#dlg-customer-orders')
    check('Portal, alles archiviert: keine laufenden Bestellwünsche, Hinweis auf das Archiv', 'keine laufenden Bestellwünsche' in txt and 'archiviert' in txt and 'noch keine' not in txt, txt)
    kp.screenshot(path=SH + '/bestellungen-kunde-archiviert.png')
    kp.set_viewport_size({'width': 390, 'height': 844}); kp.screenshot(path=SH + '/bestellungen-kunde-archiviert-mobil.png')
    check('keine JavaScript-Fehler', not errors, errors)
    br.close()
smtp.close()
print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
