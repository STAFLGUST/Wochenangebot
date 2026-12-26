"""Container-Import · EUDR: Abgleich der Farmer mit LandMark (Land indigener Völker und lokaler Gemeinschaften; Auftrag des
Inhabers 16.12.2026: „geht das nicht automatisch?“). Aktion containerimport_eudr_landmark, app/api/module/containerimport/landmark.php,
Oberfläche im Bereich der Gegenprüfung (containerimport.js, landmarkZeigen). Die Daten dieser Gruppe sind erfunden
(tests/fixtures/karte/landmark.geojson, von tests/run_e2e.py mit deploy/karte/landmark.py umgewandelt, WA_LANDMARK); die
übrigen Gruppen laufen ohne Daten.
Geprüft: Rechte (ohne Anmeldung 401, nur ansehen genügt, unbekannter Farmer 404); Überschneidung → Vorschlag „Befund“ mit
Text; nichts näher als 1 km → „ohne Befund“ mit nächster Fläche; Ort ohne Umriss nah und Hinweisgebiet → kein Vorschlag;
gespeichert wird nichts. Oberfläche im Reiter „Prüfung“: Kasten mit Treffern und Vorschlag, „Übernehmen“ füllt das Formular
(Portal LandMark, Ergebnis, Bemerkung), Eintragen wirkt auf die Bewertung; ohne Vorschlag bleibt das Ergebnis leer; im
Fenster „Farmer“ derselbe Kasten; nur ansehen ohne Knopf; 390 px dunkel ohne Querlauf. Alle Namen sind erfunden (GR-007)."""
import json
import os
from playwright.sync_api import sync_playwright
import sqlite3
from containerimport_hilfe import check, ende, nutzer_anlegen, stand, container_anlegen, seite, reiter, kalender
from kunden_hilfe import Client
from umgebung import SH, shot

A, I, L = nutzer_anlegen()


def farmer(name, x, y=-24.0, land='PY'):
    """Farmer mit einem Quadrat von rund 1 km (Nordwestecke x/y) – Lage passend zu den Testflächen."""
    dx, dy = 0.00983, 0.00904
    ring = [[x, y], [x + dx, y], [x + dx, y - dy], [x, y - dy], [x, y]]
    return {'name': name, 'land': land, 'kennung': 'LM-' + name[-4:], 'geometrie': {'type': 'Polygon', 'coordinates': [ring]}}


c = container_anlegen(I, 'LM-1')
st, r = I.call('containerimport_eudr_betriebe_save', {'sendung': c['id'], 'betriebe': [
    farmer('Estancia Solapada', -58.0), farmer('Estancia Lejana', -58.20), farmer('Estancia Vecina', -58.40), farmer('Estancia Indicativa', -58.60)]})
st2, r2 = I.call('containerimport_eudr_betriebe_save', {'sendung': '', 'betriebe': [farmer('Estancia Oriental', -56.0, -32.0, 'UY'), farmer('Estancia Perdida', -50.0, -20.0)]})
ids = {b['name']: b['id'] for b in r2.get('betriebe', [])}
assert st == 200 and st2 == 200 and len(ids) == 6, (st, r.get('error'), st2, r2.get('error'))
# Mitarbeiter mit Modulzugang, aber ohne „EUDR ansehen“
nr = A.call('user_save', {'id': '', 'name': 'Olaf Ohne', 'username': 'olaf', 'role': 'viewer', 'active': True, 'password': 'Leserin-Zugang-1', 'mustChange': False})
OLAF = Client('198.51.100.40')
OLAF.call('login', {'username': 'olaf', 'password': 'Leserin-Zugang-1'})


def lm(client, name):
    """Abgleich eines Farmers (GET mit Kennung in der Adresse) – name: Name eines Testfarmers oder eine Kennung."""
    return client.call('containerimport_eudr_landmark&id=' + ids.get(name, name))


# ---------- Schnittstelle ----------
check('ohne Anmeldung: kein Zugriff (401)', lm(Client('198.51.100.99'), 'Estancia Solapada')[0] == 401)
st, r = lm(L, 'Estancia Solapada')
check('nur ansehen genügt (nichts wird gespeichert, nichts geht hinaus)', st == 200 and r['stand']['flaechen'] == 4, (st, r))
check('unbekannter Farmer: 404', lm(I, 'gibt-es-nicht')[0] == 404)
check('ohne „EUDR ansehen“: 403', lm(OLAF, 'Estancia Solapada')[0] == 403, lm(OLAF, 'Estancia Solapada'))
check('Überschneidung mit eingezeichneter Fläche: Vorschlag „Befund“, Text nennt sie',
      r['vorschlag'] == 'befund' and r['treffer'][0]['name'] == 'Tierra Ejemplo Uno' and r['treffer'][0]['abstandM'] == 0
      and r['text'].startswith('Abgleich mit LandMark (landmarkmap.org, Datenstand test): Überschneidung mit Tierra Ejemplo Uno'), r)
st, r = lm(I, 'Estancia Lejana')
check('nichts näher als 1 km: „ohne Befund“, nächste Fläche rund 3 km', st == 200 and r['vorschlag'] == 'ohne_befund'
      and r['treffer'][0]['name'] == 'Tierra Ejemplo Dos' and 2950 <= r['treffer'][0]['abstandM'] <= 3150, r)
st, r = lm(I, 'Estancia Vecina')
check('Ort ohne Umriss rund 0,5 km entfernt: kein Vorschlag (Grenzlage)', r['vorschlag'] is None and r['treffer'][0]['art'] == 'punkt' and 450 <= r['treffer'][0]['abstandM'] <= 560, r)
st, r = lm(I, 'Estancia Indicativa')
check('im Hinweisgebiet: kein Vorschlag', r['vorschlag'] is None and r['treffer'][0]['ebene'] == 'indikativ' and r['treffer'][0]['abstandM'] == 0, r)
st, r = lm(I, 'Estancia Oriental')
check('Uruguay (keine LandMark-Daten): kein „ohne Befund“, Grund genannt', r['vorschlag'] is None and r['grund'] == 'keine_daten' and 'Für Uruguay liegen keine LandMark-Daten vor' in r['grundText'], r)
st, r = lm(I, 'Estancia Perdida')
check('Fläche nicht im angegebenen Land (Lage): kein Vorschlag', r['vorschlag'] is None and r['grund'] == 'lage', r)
PUNKT = {'name': 'Estancia Punto', 'land': 'PY', 'kennung': 'LM-PUNKT', 'flaecheAngabe': 5000, 'geometrie': {'type': 'Point', 'coordinates': [-58.20, -24.0]}}
st, r = I.call('containerimport_eudr_betriebe_save', {'sendung': '', 'betriebe': [PUNKT]})
st, r = lm(I, next((b['id'] for b in r.get('betriebe', []) if b['name'] == 'Estancia Punto'), ''))
check('nur als Punkt mit 5000 ha erfasst, nächste Fläche 3 km weit: kein „ohne Befund“, der Grund nennt Punkt und Fläche',
      st == 200 and r['vorschlag'] is None and r['grund'] == 'grenzlage' and 'Punkt mit 5.000 ha' in r['grundText'] and 4900 <= r['nahM'] <= 5000, (st, r))
check('gespeichert wird nichts: keine Gegenprüfung am Farmer', all(not b.get('pruefungen') for b in stand(I)['betriebe']))
check('Datenstand der Testdaten gilt nicht als alt (nur Fassungen vJJJJMM können veralten)', lm(I, 'Estancia Lejana')[1]['stand']['alt'] is False)

# ---------- Gültigkeit der Gegenprüfungen (Auftrag des Inhabers 16.12.2026: Daten aktuell halten) ----------
tag = kalender(I)
farm = lambda name: next(b for b in stand(I)['betriebe'] if b['id'] == ids[name])
gp = lambda name, **x: I.call('containerimport_eudr_gegenpruefung', {'id': ids[name], 'portal': 'gnw', 'ergebnis': 'ohne_befund', 'bemerkung': 'Test', **x})
st, _ = gp('Estancia Perdida', datum=tag(-370)); b = farm('Estancia Perdida')
check('Gegenprüfung älter als 12 Monate: steht da, zählt nicht („alt“), Entwaldung bleibt offen',
      st == 200 and b['pruefungen'][-1]['ungueltig'] == 'alt' and b['pruefungenAktuell'] == [] and b['bewertung']['gegenpruefung'] == 'offen', b['pruefungen'])
st, _ = gp('Estancia Perdida', datum=tag(-300)); b = farm('Estancia Perdida')
check('jünger als 12 Monate: zählt; gespeichert mit der Kennung des geprüften Umrisses',
      st == 200 and b['pruefungen'][-1]['ungueltig'] == '' and b['pruefungen'][-1]['flaeche'] == b['flaecheKennung'] and len(b['flaecheKennung']) == 40
      and [p['datum'] for p in b['pruefungenAktuell']] == [tag(-300)] and b['bewertung']['gegenpruefung'] == 'ok', b['pruefungen'])
st, r = gp('Estancia Perdida', datum=tag(0), flaeche='0' * 40)
check('Kennung eines anderen Umrisses: 409, nichts gespeichert', st == 409 and 'inzwischen geändert' in r.get('error', '') and len(farm('Estancia Perdida')['pruefungen']) == 2, (st, r))
alt = farm('Estancia Perdida')
st, r = I.call('containerimport_eudr_betriebe_save', {'betriebe': [{'id': alt['id'], 'rev': alt['rev'], 'geometrie': farmer('x', -50.01, -20.0)['geometrie']}]})
b = farm('Estancia Perdida')
check('Umriss geändert: frühere Prüfungen stehen da, zählen nicht mehr („flaeche“), Entwaldung wieder offen',
      st == 200 and b['flaecheKennung'] != alt['flaecheKennung'] and [p['ungueltig'] for p in b['pruefungen']] == ['flaeche', 'flaeche'] and b['bewertung']['gegenpruefung'] == 'offen', (st, r.get('error'), b['pruefungen']))
st, r = gp('Estancia Perdida', datum=tag(0), flaeche=alt['flaecheKennung'])
check('Eintrag mit der Kennung von vorher (Prüfung am alten Umriss): 409', st == 409, (st, r))
# Ein Befund verfällt nie: weder nach 12 Monaten noch mit neuem Umriss – bis dasselbe Portal neu entwarnt
st, _ = gp('Estancia Oriental', portal='whisp', datum=tag(-400), ergebnis='befund', verlustHa='2'); gp('Estancia Oriental', portal='gnw', datum=tag(-10))
b = farm('Estancia Oriental')
check('Befund älter als 12 Monate bleibt kritisch (andere Portale entwarnen nicht), ohne Vermerk „zählt nicht mehr“',
      st == 200 and b['bewertung']['gegenpruefung'] == 'kritisch' and [p['ungueltig'] for p in b['pruefungen']] == ['', ''], b['pruefungen'])
o = farm('Estancia Oriental')
I.call('containerimport_eudr_betriebe_save', {'betriebe': [{'id': o['id'], 'rev': o['rev'], 'geometrie': farmer('x', -56.01, -32.0, 'UY')['geometrie']}]})
b = farm('Estancia Oriental')
check('Befund am alten Umriss bleibt kritisch; die Entwarnung des anderen Portals zählt nicht mehr („flaeche“)',
      b['bewertung']['gegenpruefung'] == 'kritisch' and [p['ungueltig'] for p in b['pruefungen']] == ['', 'flaeche'], b['pruefungen'])
gp('Estancia Oriental', portal='whisp', datum=tag(-370))
b = farm('Estancia Oriental')
check('Entwarnung desselben Portals, aber veraltet: offen – der ältere Befund lebt nicht wieder auf',
      b['bewertung']['gegenpruefung'] == 'offen' and [p['ungueltig'] for p in b['pruefungen']] == ['', 'flaeche', 'alt'], b['pruefungen'])
# mehrere auf einmal: alle oder keine
eintrag = lambda name, **x: {'id': ids[name], 'portal': 'landmark', 'datum': tag(0), 'ergebnis': 'ohne_befund', 'bemerkung': 'Sammel', **x}
vorher = {n: len(farm(n)['pruefungen'] or []) for n in ('Estancia Oriental', 'Estancia Perdida')}
for name, liste, soll in (('unbekannter Farmer', [eintrag('Estancia Oriental'), {**eintrag('Estancia Perdida'), 'id': 'gibt-es-nicht'}], 404),
                          ('ungültiges Ergebnis (Meldung nennt den Farmer)', [eintrag('Estancia Oriental'), eintrag('Estancia Perdida', ergebnis='vielleicht')], 422),
                          ('Kennung eines anderen Umrisses', [eintrag('Estancia Oriental'), eintrag('Estancia Perdida', flaeche=alt['flaecheKennung'])], 409),
                          ('leere Liste', [], 422), ('zu viele (über 200)', [eintrag('Estancia Oriental')] * 201, 422), ('keine Liste', {'a': 1}, 422)):
    st, r = I.call('containerimport_eudr_gegenpruefung', {'liste': liste})
    check(f'mehrere auf einmal, {name}: {soll}, nichts gespeichert', st == soll and {n: len(farm(n)['pruefungen'] or []) for n in vorher} == vorher
          and (not name.startswith('ungültiges') or r.get('error', '').startswith('„Estancia Perdida“: Ergebnis')), (st, r.get('error')))
check('mehrere auf einmal, nur ansehen: 403', L.call('containerimport_eudr_gegenpruefung', {'liste': [eintrag('Estancia Oriental')]})[0] == 403)
st, r = I.call('containerimport_eudr_gegenpruefung', {'liste': [eintrag('Estancia Oriental'), eintrag('Estancia Perdida', flaeche=farm('Estancia Perdida')['flaecheKennung'])]})
check('mehrere auf einmal: beide eingetragen, Landrechte in Ordnung', st == 200 and all(farm(n)['bewertung']['landrechte'] == 'ok' and farm(n)['pruefungen'][-1]['bemerkung'] == 'Sammel' for n in vorher), (st, r.get('error')))

# ---------- Oberfläche ----------
with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs, fremd = [], []
    p = seite(br, 'ina', errs, fremd)
    p.click(f'[data-sendung="{c["id"]}"]'); p.wait_for_selector('#dlg-sendung[open]'); reiter(p, 'pruefung')
    p.click(f'[data-gp-farmer="{ids["Estancia Solapada"]}"]')
    p.wait_for_function("document.querySelector('#sendung-gp #betrieb-landmark') && document.querySelector('#sendung-gp #betrieb-landmark').innerText.includes('Vorschlag')")
    kasten = p.inner_text('#betrieb-landmark')
    check('Reiter „Prüfung“: Kasten „Abgleich mit LandMark“ mit Treffer, Abstand und Vorschlag „Befund“',
          'Abgleich mit LandMark' in kasten and 'Tierra Ejemplo Uno' in kasten and 'überschneidet' in kasten and 'Befund' in kasten and 'Datenstand test' in kasten, kasten)
    vorher = len(next(b for b in stand(I)['betriebe'] if b['id'] == ids['Estancia Solapada']).get('pruefungen') or [])
    p.click('#betrieb-landmark-nehmen')
    check('Übernehmen füllt das Formular: Portal LandMark, Ergebnis Befund, Bemerkung, kein Feld „Baumverlust“',
          p.input_value('#gp [name=p_portal]') == 'landmark' and p.input_value('#gp [name=p_ergebnis]') == 'befund'
          and p.input_value('#gp [name=p_bemerkung]').startswith('Abgleich mit LandMark') and p.locator('#gp [name=p_verlustHa]').is_hidden())
    p.locator('#betrieb-landmark').scroll_into_view_if_needed(); shot(p.locator('#dlg-sendung'), os.path.join(SH, 'containerimport-landmark-abgleich-1280.png'))
    p.click('#betrieb-pruefung')
    p.wait_for_function("(n) => document.querySelectorAll('#sendung-gp .ci-pruefungen li').length === n + 1", arg=vorher)
    b = next(b for b in stand(I)['betriebe'] if b['id'] == ids['Estancia Solapada'])
    check('Eingetragen: Prüfung im Portal LandMark mit Befund – Landrechte kritisch', b['pruefungen'][-1]['portal'] == 'landmark' and b['bewertung']['landrechte'] == 'kritisch', b.get('bewertung'))
    p.click(f'[data-gp-farmer="{ids["Estancia Vecina"]}"]')
    p.wait_for_function("document.querySelector('#betrieb-landmark') && document.querySelector('#betrieb-landmark').innerText.includes('Comunidad Ejemplo')")
    check('Grenzlage: „kein Vorschlag“ mit Begründung', 'kein Vorschlag' in p.inner_text('#betrieb-landmark') and 'Grenzlage' in p.inner_text('#betrieb-landmark'))
    p.click('#betrieb-landmark-nehmen')
    check('ohne Vorschlag bleibt das Ergebnis leer (nie still „ohne Befund“)', p.input_value('#gp [name=p_ergebnis]') == '' and p.input_value('#gp [name=p_portal]') == 'landmark')
    p.click('#dlg-sendung .dlg-foot [data-zu]'); p.wait_for_selector('#dlg-sendung', state='hidden')
    p.click('[data-sicht="betriebe"]'); p.click(f'#ci-betriebe tr[data-betrieb="{ids["Estancia Lejana"]}"]'); p.wait_for_selector('#dlg-betrieb[open]')
    p.wait_for_function("document.querySelector('#dlg-betrieb #betrieb-landmark') && document.querySelector('#dlg-betrieb #betrieb-landmark').innerText.includes('Vorschlag')")
    check('Fenster „Farmer“: derselbe Kasten, Vorschlag „ohne Befund“, nächste Fläche mit Abstand',
          'ohne Befund' in p.inner_text('#betrieb-landmark') and 'Tierra Ejemplo Dos' in p.inner_text('#betrieb-landmark') and '3,1 km' in p.inner_text('#betrieb-landmark'), p.inner_text('#betrieb-landmark'))
    p.context.close()

    # Kasten „Alle Farmer auf einmal“ (eudr-alle.js): LandMark für alle von selbst, eindeutige Vorschläge auf einmal übernehmen
    p = seite(br, 'ina', errs, fremd)
    p.click(f'[data-sendung="{c["id"]}"]'); p.wait_for_selector('#dlg-sendung[open]'); reiter(p, 'pruefung')
    p.wait_for_function("document.querySelectorAll('#sendung-alle tr[data-alle]').length === 4 && !/wartet|läuft/.test(document.querySelector('#sendung-alle').innerText)")
    zelle = lambda name: p.inner_text(f'#sendung-alle tr[data-alle="{ids[name]}"] td[data-quelle="landmark"]')
    check('Kasten: alle Farmer von selbst abgeglichen – eingetragene Prüfung, Vorschlag, Grenzlage und Hinweisgebiet ohne Vorschlag',
          'Befund' in zelle('Estancia Solapada') and 'eingetragen' in zelle('Estancia Solapada') and 'ohne Befund' in zelle('Estancia Lejana') and 'Vorschlag' in zelle('Estancia Lejana')
          and 'kein Vorschlag' in zelle('Estancia Vecina') and 'Grenzlage' in zelle('Estancia Vecina') and 'kein Vorschlag' in zelle('Estancia Indicativa'), p.inner_text('#sendung-alle'))
    check('ohne Whisp-Schlüssel kein Knopf „Whisp starten“; ein eindeutiger Vorschlag zum Übernehmen',
          p.locator('#alle-whisp').count() == 0 and p.inner_text('#alle-nehmen') == 'Alle eindeutigen Vorschläge übernehmen (1)' and farm('Estancia Lejana')['bewertung']['landrechte'] == 'offen')
    p.click('#alle-nehmen'); p.wait_for_selector('.ci-alle-bestaetigen')
    check('Bestätigung nennt den Eintrag', 'Diese Gegenprüfung wird mit heutigem Datum eingetragen' in p.inner_text('.ci-alle-bestaetigen')
          and 'Estancia Lejana · LandMark: ohne Befund' in p.inner_text('.ci-alle-bestaetigen'), p.inner_text('.ci-alle-bestaetigen'))
    p.locator('#sendung-alle').scroll_into_view_if_needed(); shot(p.locator('#dlg-sendung'), os.path.join(SH, 'containerimport-alle-1280.png'))
    p.click('#alle-ja')
    p.wait_for_function("(id) => document.querySelector(`#sendung-alle tr[data-alle='${id}'] td[data-quelle=landmark]`).innerText.includes('eingetragen')", arg=ids['Estancia Lejana'])
    b = farm('Estancia Lejana')
    check('Übernommen: LandMark „ohne Befund“ mit dem Text des Abgleichs, Landrechte in Ordnung, kein Knopf mehr',
          b['pruefungen'][-1]['portal'] == 'landmark' and b['pruefungen'][-1]['ergebnis'] == 'ohne_befund' and b['pruefungen'][-1]['bemerkung'].startswith('Abgleich mit LandMark')
          and b['pruefungen'][-1]['flaeche'] == b['flaecheKennung'] and b['bewertung']['landrechte'] == 'ok' and p.locator('#alle-nehmen').count() == 0, b['pruefungen'])
    p.click(f'#sendung-alle [data-gp-farmer="{ids["Estancia Vecina"]}"]')
    p.wait_for_function("(id) => document.querySelector('#gp') && document.querySelector('#gp').dataset.id === id", arg=ids['Estancia Vecina'])
    check('Farmer in der Tabelle gewählt: darunter seine einzelne Prüfung', p.get_attribute(f'#sendung-gp [data-gp-farmer="{ids["Estancia Vecina"]}"]', 'aria-pressed') == 'true')
    p.context.close()

    # Großer Container: mehr Vorschläge, als der Server je Aufruf annimmt (200). Den Abgleich beantwortet hier der Test, sonst
    # rechnete der Testserver 205-mal; eine Fläche ändert sich, während die Bestätigung schon offen ist.
    viele = [{**farmer(f'Gran Estancia {n:03d}', -57.0 + 0.012 * (n % 20), -25.0 - 0.012 * (n // 20)), 'kennung': f'GR-{n:03d}'} for n in range(205)]
    g = container_anlegen(I, 'LM-205')
    st, r = I.call('containerimport_eudr_betriebe_save', {'sendung': g['id'], 'betriebe': viele})
    assert st == 200, (st, r.get('error'))
    antwort = json.dumps({**lm(I, 'Estancia Lejana')[1], 'treffer': []})
    p = seite(br, 'ina', errs, fremd)
    beantwortet, haelt = set(), []   # die Einzelprüfung darunter fragt denselben Farmer noch einmal ab

    def abgleich(route):
        if len(beantwortet) == 3 and route.request.url not in beantwortet and not haelt:
            haelt.append(route); return   # der vierte Farmer wartet, bis die Anzeige gelesen ist
        beantwortet.add(route.request.url); route.fulfill(status=200, content_type='application/json', body=antwort)
    p.route('**/api/?action=containerimport_eudr_landmark*', abgleich)
    p.click(f'[data-sendung="{g["id"]}"]'); p.wait_for_selector('#dlg-sendung[open]'); reiter(p, 'pruefung')
    p.wait_for_function("[...document.querySelectorAll('#sendung-alle td[data-quelle=landmark]')].filter((td) => td.innerText.includes('Vorschlag')).length === 3")
    check('Fortschritt des Abgleichs: laufende zählen nicht als fertig', '(3 von 205)' in p.inner_text('#sendung-alle > p'), p.inner_text('#sendung-alle > p'))
    p.locator('#sendung-alle').scroll_into_view_if_needed(); shot(p, os.path.join(SH, 'containerimport-alle-205-1280.png'))
    haelt[0].fulfill(status=200, content_type='application/json', body=antwort)
    p.wait_for_function("(document.querySelector('#alle-nehmen') || {}).textContent === 'Alle eindeutigen Vorschläge übernehmen (205)'", timeout=60000)
    p.click('#alle-nehmen'); p.wait_for_selector('.ci-alle-bestaetigen')
    letzte = next(b for b in stand(I)['betriebe'] if b['name'] == 'Gran Estancia 203')
    I.call('containerimport_eudr_betriebe_save', {'betriebe': [{**letzte, **{'geometrie': farmer('x', -57.0, -25.5)['geometrie']}}]})
    offen = lambda: sum(b['bewertung']['landrechte'] == 'offen' for b in stand(I)['betriebe'] if b['name'].startswith('Gran Estancia'))
    p.click('#alle-ja'); p.wait_for_function("document.querySelector('#ci-toast').textContent.includes('Gegenprüfung')", timeout=60000)
    check('205 Vorschläge: in Teilen eingetragen; scheitert ein Teil, sagt die Meldung, wie viele schon stehen und warum', offen() == 5
          and p.inner_text('#ci-toast') == '200 von 205 Gegenprüfungen eingetragen. Die Fläche von „Gran Estancia 203“ wurde inzwischen geändert – bitte neu prüfen.', (offen(), p.inner_text('#ci-toast')))
    p.wait_for_function("(document.querySelector('#alle-nehmen') || {}).textContent === 'Alle eindeutigen Vorschläge übernehmen (5)'", timeout=60000)
    p.click('#alle-nehmen'); p.click('#alle-ja'); p.wait_for_function("document.querySelector('#ci-toast').textContent.startsWith('5 Gegenprüfungen')", timeout=60000)
    check('… und die übrigen lassen sich danach eintragen', offen() == 0, offen())
    p.context.close()

    m = seite(br, 'lea', errs, fremd, {'width': 390, 'height': 844}, 'dark')
    m.click(f'[data-sendung="{c["id"]}"]'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'pruefung')
    m.click(f'[data-gp-farmer="{ids["Estancia Indicativa"]}"]')
    m.wait_for_function("document.querySelector('#betrieb-landmark') && document.querySelector('#betrieb-landmark').innerText.includes('Pueblo Ejemplo')")
    check('nur ansehen: Kasten mit Treffern, ohne Knopf zum Übernehmen', m.locator('#betrieb-landmark-nehmen').count() == 0 and 'Hinweisgebiet' in m.inner_text('#betrieb-landmark'))
    m.locator('#betrieb-landmark').scroll_into_view_if_needed(); shot(m, os.path.join(SH, 'containerimport-landmark-abgleich-390-dunkel.png'))
    check('390 px: kein waagerechtes Scrollen im Kasten', m.evaluate("(() => { const d = document.querySelector('#betrieb-landmark'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    m.wait_for_function("document.querySelectorAll('#sendung-alle tr[data-alle]').length === 4 && !/wartet|läuft/.test(document.querySelector('#sendung-alle').innerText)")
    check('nur ansehen: Kasten „Alle Farmer“ mit Ergebnissen, ohne Knöpfe; 390 px ohne waagerechtes Scrollen',
          m.locator('#sendung-alle .ci-knopf').count() == 0 and 'Grenzlage' in m.inner_text('#sendung-alle')
          and m.evaluate("(() => { const d = document.querySelector('#sendung-alle'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth + 1; })()"))
    m.locator('#sendung-alle').scroll_into_view_if_needed(); shot(m, os.path.join(SH, 'containerimport-alle-390-dunkel.png'))
    m.context.close()

    # LandMark-Daten älter als ein Jahr: Hinweis im Kasten (Fassung der Testdaten kurz auf 01/2020 gesetzt)
    db = os.path.join(os.environ['WA_WORK'], 'landmark-test.sqlite')
    d = sqlite3.connect(db); fassung = d.execute("SELECT wert FROM info WHERE schluessel = 'version'").fetchone()[0]
    d.execute("UPDATE info SET wert = 'v202001' WHERE schluessel = 'version'"); d.commit(); d.close()
    try:
        check('Schnittstelle: Datenstand 01/2020 gilt als alt', lm(L, 'Estancia Vecina')[1]['stand'] == {**lm(L, 'Estancia Vecina')[1]['stand'], 'datenstand': '01/2020', 'alt': True})
        m = seite(br, 'lea', errs, fremd)
        m.click(f'[data-sendung="{c["id"]}"]'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'pruefung')
        m.wait_for_selector('#sendung-alle [data-landmark-alt]')
        check('Kasten: Hinweis „älter als ein Jahr“ mit Weg zur neuen Fassung', 'Datenstand 01/2020' in m.inner_text('#sendung-alle [data-landmark-alt]')
              and 'landmark-laden.sh' in m.inner_text('#sendung-alle [data-landmark-alt]'), m.inner_text('#sendung-alle'))
        m.context.close()
    finally:
        d = sqlite3.connect(db); d.execute("UPDATE info SET wert = ? WHERE schluessel = 'version'", (fassung,)); d.commit(); d.close()
    br.close()
check('Keine JavaScript-Fehler', not errs, errs)
check('Die Seite rief LandMark nie ab', not [u for u in fremd if 'landmark' in u.lower()], fremd)
ende()
