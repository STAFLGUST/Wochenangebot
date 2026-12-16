"""Container-Import: Auswertung je Lieferant, Schlachthof und Farmer (Aktion containerimport_auswertung,
app/api/module/containerimport/auswertung.php, Oberfläche app/module/containerimport/auswertung.js) und Partie eines Containers
im Bestand (Aktion containerimport_bestand über die Schnittstelle bestand_partien des Moduls Bestand, lib/bestand.php).
Geprüft: Rechte (ohne Anmeldung 401, ohne „EUDR ansehen“ 403, nur ansehen genügt; Bestand zusätzlich nur mit „Bestand
ansehen“ und nie mit Einkaufspreisen); Zahlen je Lieferant, Schlachthof und Farmer (Container, Menge, ohne Menge, Zeitraum,
Bewertungen, häufigste Punkte, Farmer mit Befund, Ampel, Reihenfolge nach Risiko); Filter Zeitraum (von, bis, ungültig 422)
und archivierte Container; Schnappschuss-Regel (GR-106): ein abgeschlossener Container zählt mit Profil und Farmern vom
Abschluss, auch wenn ein Farmer später einen Befund bekommt; Partie im Bestand gefunden (eingelagert und erwartet, andere
Schreibweise, keine Teiltreffer), nicht gefunden, ohne Bestandsliste, unbekannter Container. Oberfläche: Ansicht mit
Gliederung und Zeitraum, Klick zur gefilterten Liste bzw. zum Farmer, Bereich „Im Bestand“ im Fenster „Container“, ohne Recht
nur ein Hinweis, 1280 px hell und 390 px dunkel ohne Überlauf, keine JavaScript-Fehler, keine Anfrage nach außen.
Alle Namen, Nummern und Mengen sind erfunden (GR-007)."""
import re
from playwright.sync_api import sync_playwright
from containerimport_hilfe import USERS, check, ende, nutzer_anlegen, login, kalender, container_anlegen, container, seite, stand
from kunden_hilfe import Client
from umgebung import SH, shot

USERS['ole'] = ('Ole Ohne', 'viewer', 'Leser-Zugang-66', [])   # Modulzugang der Standardrolle, aber ohne „EUDR ansehen“
USERS['bea'] = ('Bea Ohne Bestand', 'viewer', 'Leser-Zugang-77', ['containerimport.eudr_sehen'])   # „Bestand ansehen“ wird unten verboten
USERS['kai'] = ('Kai Ohne Kachel', 'viewer', 'Leser-Zugang-56', ['containerimport.eudr_sehen'])   # Zugang zum Bereich Bestand wird unten verboten
A, I, L = nutzer_anlegen()
for user, verbot in (('bea', 'bestand.sehen'), ('kai', 'bestand.zugang')):
    nr = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == user)
    A.call('user_save', {'id': nr, 'name': USERS[user][0], 'role': 'viewer', 'active': True, 'grant': USERS[user][3], 'deny': [verbot]})
O, B, K = login('ole'), login('bea'), login('kai')
tag = kalender(I)
JAHR = int(tag(0)[:4])
A.call('lieferanten_save', {'rev': 0, 'groups': [{'nr': '70012', 'name': 'Frigorifico Beispiel S.A.', 'kurz': 'FRIGOBSP'}, {'nr': '70020', 'name': 'Carnes del Sur Ltda.', 'kurz': 'CARNESUR'}], 'quelle': 'Test'})


def auswertung(client, frage=''):
    return client.call('containerimport_auswertung' + frage)


def zeile(r, je, name):
    return next((z for z in r.get(je, []) if z['name'] == name), {})


def farmer(name, kennung, x, **mehr):
    ring = [[x, -23.0], [x + 0.01, -23.0], [x + 0.01, -23.01], [x, -23.01], [x, -23.0]]
    return {'name': name, 'land': 'PY', 'kennung': kennung, 'geometrie': {'type': 'Polygon', 'coordinates': [ring]}, **mehr}


def abschliessen(s, ergebnis, begruendung=''):
    st, r = I.call('containerimport_eudr_sendung_abschluss', {'id': s['id'], 'rev': s['rev'], 'ergebnis': ergebnis, 'begruendung': begruendung})
    assert st == 200, (st, r)


# ---------- Testdaten: zwei Lieferanten, ein Schlachthof, zwei Farmer, fünf Container ----------
st, r = I.call('containerimport_schlachthof_save', {'id': '', 'rev': 0, 'name': 'Werk Asunción', 'lieferantNr': '70012', 'land': 'PY', 'ort': 'Asunción', 'zulassung': 'PY-38', 'notiz': ''})
H1 = r['id']
KONFORM = {'datum': tag(0), 'entwaldung': 'konform', 'schutzgebiet': 'konform', 'indigen': 'konform', 'landnutzung': 'konform', 'umwelt': 'konform'}
r = I.call('containerimport_eudr_betriebe_save', {'betriebe': [farmer('Estancia Uno', 'AW-F1', -57.5, bericht=KONFORM), farmer('Estancia Dos', 'AW-F2', -57.4)]})[1]
uno, dos = (next(b for b in r['betriebe'] if b['name'] == n) for n in ('Estancia Uno', 'Estancia Dos'))
I.call('containerimport_eudr_gegenpruefung', {'id': dos['id'], 'portal': 'gnw', 'datum': tag(0), 'ergebnis': 'befund', 'bemerkung': 'Baumverlust seit 2021'})

c1 = container_anlegen(I, 'AW-1', lieferantNr='70012', schlachthof=H1, betriebe=[uno['id']], mengeKg=20000, schlachtVon=tag(-40))
abschliessen(c1, 'vernachlaessigbar', 'Offene Nachweise mit dem Lieferanten geklärt (Test).')
# Nach dem Abschluss bekommt Estancia Uno einen Befund – der abgeschlossene Container bleibt, wie er war (GR-106)
I.call('containerimport_eudr_gegenpruefung', {'id': uno['id'], 'portal': 'whisp', 'datum': tag(0), 'ergebnis': 'befund', 'bemerkung': 'Störung nach 2020'})
c2 = container_anlegen(I, 'AW-2', lieferantNr='70012', schlachthof=H1, betriebe=[uno['id'], dos['id']], mengeKg=5000, schlachtVon=tag(-10))
c3 = container_anlegen(I, 'AW-3', lieferantNr='70020')   # ohne Schlachthof, Farmer, Menge und Schlachtdatum: zählt am Tag der Anlage
abschliessen(c3, 'nicht_vernachlaessigbar')
container_anlegen(I, 'AW-4', lieferantNr='70020', mengeKg=700, schlachtVon=tag(-5), aktiv=False)   # archiviert
container_anlegen(I, 'AW-5', lieferantNr='70012', mengeKg=1000, schlachtVon=f'{JAHR - 1}-01-15')
c1 = container(stand(I), 'AW-1')

# ---------- Rechte ----------
anon = Client('198.51.100.40')
check('ohne Anmeldung: 401 (Auswertung und Bestand)', [anon.call(a)[0] for a in ('containerimport_auswertung', 'containerimport_bestand&sendung=' + c1['id'])] == [401, 401])
check('ohne „EUDR ansehen“: 403 (Auswertung und Bestand)', [O.call(a)[0] for a in ('containerimport_auswertung', 'containerimport_bestand&sendung=' + c1['id'])] == [403, 403])
check('nur ansehen genügt für die Auswertung', auswertung(L)[0] == 200 and auswertung(B)[0] == 200)
st, r = B.call('containerimport_bestand&sendung=' + c1['id'])
check('ohne „Bestand ansehen“: Partie im Bestand 403', st == 403, (st, r))
st, r = K.call('containerimport_bestand&sendung=' + c1['id'])
check('„Bestand ansehen“, aber ohne Zugang zum Bereich Bestand (Kachel entzogen): 403', st == 403 and 'Zugang zum Bereich' in r.get('error', ''), (st, r))
check('Partie im Bestand: unbekannter Container 404', I.call('containerimport_bestand&sendung=gibt-es-nicht')[0] == 404)
check('Zeitraum ungültig oder „bis“ vor „von“: 422', [auswertung(I, q)[0] for q in ('&von=2026-13-01', '&von=2026-05-01&bis=2026-04-30', '&bis=morgen')] == [422, 422, 422])

# ---------- Zahlen ohne Filter (archivierte nicht) ----------
st, r = auswertung(I)
check('ohne Filter: 200, vier Container (der archivierte fehlt)', st == 200 and r.get('container') == 4 and (r.get('von'), r.get('bis')) == ('', ''), (st, r.get('container'), r.get('error')))
check('Lieferanten nach Risiko: „nicht vernachlässigbar“ zuerst', [z['name'] for z in r['lieferanten']] == ['Carnes del Sur Ltda.', 'Frigorifico Beispiel S.A.'], [z['name'] for z in r['lieferanten']])
fb, cs = zeile(r, 'lieferanten', 'Frigorifico Beispiel S.A.'), zeile(r, 'lieferanten', 'Carnes del Sur Ltda.')
check('je Lieferant: Container, Menge, Zeitraum, Bewertungen, Nummer der Stammdaten',
      (fb['container'], fb['kg'], fb['ohneMenge'], fb['von'], fb['bis'], fb['unter']) == (3, 26000, 0, f'{JAHR - 1}-01-15', tag(-10), 'Nr. 70012')
      and fb['ergebnis'] == {'vernachlaessigbar': 1, 'nicht_vernachlaessigbar': 0, 'pruefung': 2}, fb)
check('ohne Menge und Schlachtdatum: gezählt, Tag der Anlage, Ampel rot bei „nicht vernachlässigbar“',
      (cs['container'], cs['kg'], cs['ohneMenge'], cs['von'], cs['ampel']) == (1, 0, 1, tag(0), 'rot') and cs['ergebnis']['nicht_vernachlaessigbar'] == 1, cs)
check('Farmer mit Befund je Lieferant: nur aus dem offenen Container (Name und eigene Nummer)', sorted((f['name'], f['nr']) for f in fb['befund']) == [('Estancia Dos', 'F-0002'), ('Estancia Uno', 'F-0001')] and fb['ampel'] == 'rot', fb['befund'])
gp = fb['punkte'][0] if fb['punkte'] else {}
check('häufigste Punkte: höchstens drei, der Punkt mit kritischem Anteil vorn; Gegenprüfung aus dem Abschluss offen, heute kritisch (GR-106)',
      len(fb['punkte']) == 3 and (gp.get('id'), gp.get('kritisch'), gp.get('offen')) == ('gegenpruefung', 1, 2) and gp.get('titel') == 'Eigene Gegenprüfung der Entwaldung', fb['punkte'])

check('Schlachthöfe: ohne Schlachthof (mit „nicht vernachlässigbar“) vor dem Werk', [(z['name'], z['container']) for z in r['schlachthoefe']] == [('', 2), ('Werk Asunción', 2)], r['schlachthoefe'])
werk = zeile(r, 'schlachthoefe', 'Werk Asunción')
check('je Schlachthof: Kennung, Lieferant, Menge, Befunde', (werk['id'], werk['unter'], werk['kg'], len(werk['befund'])) == (H1, 'Frigorifico Beispiel S.A.', 25000, 2), werk)

check('Farmer: nur zugeordnete, mit mehr Containern zuerst', [z['name'] for z in r['farmer']] == ['Estancia Uno', 'Estancia Dos'], [z['name'] for z in r['farmer']])
fu = zeile(r, 'farmer', 'Estancia Uno')
pu = {p['id']: (p['kritisch'], p['offen']) for p in fu['punkte']}
check('je Farmer: Kennung, Nummer und Land, Menge der Container, Befund', (fu['id'], fu['unter'], fu['container'], fu['kg'], fu['ampel']) == (uno['id'], 'F-0001 · Paraguay', 2, 25000, 'rot')
      and [f['id'] for f in fu['befund']] == [uno['id']], fu)
check('Schnappschuss je Farmer: Gegenprüfung im abgeschlossenen Container offen, im offenen kritisch', pu.get('gegenpruefung') == (1, 1), fu['punkte'])

# ---------- Filter ----------
r = auswertung(I, f'&von={tag(-60)}')[1]
fb = zeile(r, 'lieferanten', 'Frigorifico Beispiel S.A.')
check('von: der Container aus dem Vorjahr fällt heraus', r['container'] == 3 and (fb['container'], fb['kg'], fb['von'], fb['bis']) == (2, 25000, tag(-40), tag(-10)), (r['container'], fb))
r = auswertung(I, f'&bis={tag(-20)}')[1]
check('bis: nur Container bis zu diesem Tag', r['container'] == 2 and [z['name'] for z in r['lieferanten']] == ['Frigorifico Beispiel S.A.'], r.get('container'))
soll = sum(1 for t in (tag(-40), tag(-10), f'{JAHR - 1}-01-15', tag(0)) if t.startswith(str(JAHR - 1)))
check('Jahr davor', auswertung(I, f'&von={JAHR - 1}-01-01&bis={JAHR - 1}-12-31')[1].get('container') == soll)
r = auswertung(I, '&archiv=1')[1]
cs = zeile(r, 'lieferanten', 'Carnes del Sur Ltda.')
check('mit archivierten: fünf Container, der archivierte zählt beim Lieferanten', r['container'] == 5 and (cs['container'], cs['kg'], cs['ohneMenge']) == (2, 700, 1), (r['container'], cs))

# ---------- Partie im Bestand ----------
st, r = I.call('containerimport_bestand&sendung=' + c1['id'])
check('ohne Bestandsliste: 200, kein Stand, keine Treffer', st == 200 and r.get('stand') is None and r.get('treffer') == [] and r.get('partie') == 'AW-1', (st, r))
st, r = A.call('stock_import', {'date': tag(0), 'source': 'Bestand-Test.csv', 'articles': [
    {'code': '10601', 'name': 'Testhälfte, frisch', 'kg': 1300.5, 'mhd': tag(30), 'mhdKg': 1200.5, 'lots': [
        {'lot': 'aw 1', 'marke': 'Weide Nord', 'arrival': tag(-3), 'mhd': tag(30), 'kolli': 40, 'kg': 1200.5, 'ek': 9.87},
        {'lot': 'AW-10', 'marke': 'Weide Nord', 'arrival': tag(-3), 'mhd': tag(31), 'kolli': 4, 'kg': 100, 'ek': 9.87}]}],
    'incoming': [{'code': '10823', 'name': 'Teststeak, frisch', 'lot': 'AW-1', 'marke': '', 'arrival': tag(5), 'kg': 300, 'ek': 12.34}]})
check('Bestandsliste übernommen (Testvorbereitung)', st == 200, (st, r.get('error')))
st, r, roh = I.call('containerimport_bestand&sendung=' + c1['id'], raw=True)
t = r.get('treffer', [])
check('gefunden: eingelagerte Partie und erwarteter Zugang, andere Schreibweise („aw 1“), kein Teiltreffer („AW-10“)',
      st == 200 and [(x['code'], x['lot'], x['status'], x['kg']) for x in t] == [('10601', 'aw 1', 'eingelagert', 1200.5), ('10823', 'AW-1', 'erwartet', 300)], (st, t))
check('Angaben je Treffer: Kolli, MHD, Ankunft, Marke; Stand der Liste', (t[0]['kolli'], t[0]['mhd'], t[0]['arrival'], t[0]['marke']) == (40, tag(30), tag(-3), 'Weide Nord')
      and r['stand']['datum'] == tag(0) and r['stand']['quelle'] == 'Bestand-Test.csv', (t[:1], r.get('stand')))
check('nie Einkaufspreise – auch nicht für jemanden, der sie im Bestand sehen darf (GR-008)', '"ek"' not in roh and '9.87' not in roh and '12.34' not in roh)
st, r = L.call('containerimport_bestand&sendung=' + c2['id'])
check('nicht gefunden: 200 mit Stand und ohne Treffer (nur ansehen genügt mit „Bestand ansehen“)', st == 200 and r['treffer'] == [] and r['stand'] is not None, (st, r))

# ---------- Oberfläche ----------
errs, fremd = [], []
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = seite(br, 'ina', errs, fremd)
    pg.click('[data-sicht="auswertung"]'); pg.wait_for_selector('#ci-auswertung tbody tr')
    namen = lambda: pg.eval_on_selector_all('#ci-auswertung tbody tr td:first-child .ci-name', 'els => els.map((e) => e.textContent.trim())')
    check('Ansicht „Auswertung“: Lieferanten nach Risiko, vier Container', namen() == ['Carnes del Sur Ltda.', 'Frigorifico Beispiel S.A.'] and pg.text_content('#ci-aw-summe') == '4 Container', namen())
    shot(pg, f'{SH}/containerimport-auswertung-1280.png')
    pg.click('#ci-aw-farmer'); pg.wait_for_function("document.querySelector('#ci-auswertung th').textContent === 'Farmer'")
    check('je Farmer: ohne Spalte „Farmer mit Befund“', namen() == ['Estancia Uno', 'Estancia Dos'] and pg.locator('#ci-auswertung th').count() == 5, namen())
    pg.click(f'#ci-auswertung tr[data-betrieb="{uno["id"]}"]'); pg.wait_for_selector('#dlg-betrieb[open]')
    check('Klick auf einen Farmer öffnet das Fenster „Farmer“', 'Estancia Uno' in pg.text_content('#betrieb-titel'))
    pg.click('#dlg-betrieb [data-zu]'); pg.wait_for_selector('#dlg-betrieb:not([open])', state='attached')
    pg.click('#ci-aw-schlachthoefe'); pg.wait_for_function("document.querySelector('#ci-auswertung th').textContent === 'Schlachthof'")
    check('je Schlachthof: „ohne Schlachthof“ ohne Ziel, das Werk mit Ziel', namen() == ['ohne Schlachthof', 'Werk Asunción']
          and pg.locator('#ci-auswertung tr[data-ausw-suche]').count() == 1, namen())
    pg.click('#ci-aw-lieferanten'); pg.wait_for_function("document.querySelector('#ci-auswertung th').textContent === 'Lieferant'")
    pg.click('#ci-auswertung td button[data-betrieb]'); pg.wait_for_selector('#dlg-betrieb[open]')
    check('Knopf eines Farmers mit Befund öffnet den Farmer, nicht die Liste', pg.get_attribute('[data-sicht="auswertung"]', 'aria-pressed') == 'true')
    pg.click('#dlg-betrieb [data-zu]'); pg.wait_for_selector('#dlg-betrieb:not([open])', state='attached')
    pg.click('#ci-auswertung tr[data-ausw-suche="Frigorifico Beispiel S.A."]'); pg.wait_for_selector('#ci-sendungen')
    partien = pg.eval_on_selector_all('#ci-sendungen tbody tr', 'els => els.map((e) => e.querySelector(".ci-name").textContent)')
    check('Klick auf einen Lieferanten: Liste der Container mit seinem Namen als Suche', pg.input_value('#ci-suche') == 'Frigorifico Beispiel S.A.'
          and sorted(partien) == ['Partie AW-1', 'Partie AW-2', 'Partie AW-5'], partien)
    pg.click('[data-sicht="auswertung"]'); pg.wait_for_selector('#ci-auswertung')
    pg.select_option('#ci-aw-zeitraum', str(JAHR - 1)); pg.wait_for_function(f"document.querySelector('#ci-aw-summe') && document.querySelector('#ci-aw-zeitraum').value === '{JAHR - 1}' && document.querySelector('#ci-aw-summe').textContent === '{soll} Container'")
    check('Zeitraum wählen rechnet neu', pg.text_content('#ci-aw-summe') == f'{soll} Container')
    pg.select_option('#ci-aw-zeitraum', ''); pg.wait_for_function("document.querySelector('#ci-aw-summe') && document.querySelector('#ci-aw-summe').textContent === '4 Container'")
    pg.check('#ci-archiv'); pg.wait_for_function("document.querySelector('#ci-aw-summe') && document.querySelector('#ci-aw-summe').textContent === '5 Container'")
    check('„Archivierte anzeigen“ gilt auch für die Auswertung', pg.text_content('#ci-aw-summe') == '5 Container')
    pg.uncheck('#ci-archiv'); pg.wait_for_function("document.querySelector('#ci-aw-summe') && document.querySelector('#ci-aw-summe').textContent === '4 Container'")

    # Fenster „Container“: Bereich „Im Bestand“ im Reiter „Daten“
    pg.click('[data-sicht="sendungen"]'); pg.fill('#ci-suche', '')
    pg.click(f'tr[data-sendung="{c1["id"]}"]'); pg.wait_for_selector('#bestand-treffer li')
    check('Fenster „Container“: Partie im Bestand mit zwei Treffern und Summen', pg.locator('#bestand-treffer li').count() == 2
          and 'eingelagert' in pg.text_content('#sendung-bestand') and 'erwartet' in pg.text_content('#sendung-bestand') and '9,87' not in pg.text_content('#sendung-bestand')
          and 'Partie aw 1' in pg.text_content('#bestand-treffer'))   # gefundene Schreibweise sichtbar: Trennzeichen zählen beim Vergleich nicht
    pg.eval_on_selector('#sendung-bestand', 'el => el.scrollIntoView()')
    shot(pg, f'{SH}/containerimport-bestand-1280.png')
    pg.click('#dlg-sendung [data-zu]')
    pg.click(f'tr[data-sendung="{c2["id"]}"]'); pg.wait_for_function("document.querySelector('#sendung-bestand') && document.querySelector('#sendung-bestand').textContent.includes('steht nicht in der Bestandsliste')")
    check('Partie nicht im Bestand: Hinweis statt Liste', pg.locator('#bestand-treffer').count() == 0)
    pg.click('#dlg-sendung [data-zu]')

    for schema in ('dark',):
        m = seite(br, 'ina', errs, fremd, {'width': 390, 'height': 844}, schema)
        m.click('[data-sicht="auswertung"]'); m.wait_for_selector('#ci-auswertung tbody tr')
        breit = m.evaluate('document.documentElement.scrollWidth')
        check('390 px dunkel: Auswertung ohne waagerechten Überlauf', breit <= 390, breit)
        shot(m, f'{SH}/containerimport-auswertung-390-dunkel.png')
        m.click('[data-sicht="sendungen"]'); m.click(f'tr[data-sendung="{c1["id"]}"]'); m.wait_for_selector('#bestand-treffer li')
        m.eval_on_selector('#sendung-bestand', 'el => el.scrollIntoView()')
        breit = m.evaluate('document.documentElement.scrollWidth')
        check('390 px dunkel: Bereich „Im Bestand“ ohne Überlauf', breit <= 390, breit)
        shot(m, f'{SH}/containerimport-bestand-390-dunkel.png')
        m.context.close()

    b = seite(br, 'bea', errs, fremd)
    b.click(f'tr[data-sendung="{c1["id"]}"]'); b.wait_for_function("document.querySelector('#sendung-bestand') && document.querySelector('#sendung-bestand').textContent.includes('Bestand ansehen')")
    check('ohne „Bestand ansehen“: nur ein Hinweis, keine Treffer', b.locator('#bestand-treffer').count() == 0)
    b.context.close()
    br.close()
check('keine JavaScript-Fehler', not errs, errs)
KARTE = re.compile(r'^https://(tiles\.maps\.eox\.at|ies-ows\.jrc\.ec\.europa\.eu|tiles\.globalforestwatch\.org)/')   # Karte im Fenster „Farmer“, im Test abgebrochen
check('nach außen nur die Kartendienste des Fensters „Farmer“ (Auswertung und Bestand fragen nichts ab)', all(KARTE.match(u) for u in fremd), [u for u in fremd if not KARTE.match(u)])
ende()
