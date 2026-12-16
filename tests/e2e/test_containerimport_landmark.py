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
import os
from playwright.sync_api import sync_playwright
from containerimport_hilfe import check, ende, nutzer_anlegen, stand, container_anlegen, seite, reiter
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
check('gespeichert wird nichts: keine Gegenprüfung am Farmer', all(not b.get('pruefungen') for b in stand(I)['betriebe']))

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

    m = seite(br, 'lea', errs, fremd, {'width': 390, 'height': 844}, 'dark')
    m.click(f'[data-sendung="{c["id"]}"]'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'pruefung')
    m.click(f'[data-gp-farmer="{ids["Estancia Indicativa"]}"]')
    m.wait_for_function("document.querySelector('#betrieb-landmark') && document.querySelector('#betrieb-landmark').innerText.includes('Pueblo Ejemplo')")
    check('nur ansehen: Kasten mit Treffern, ohne Knopf zum Übernehmen', m.locator('#betrieb-landmark-nehmen').count() == 0 and 'Hinweisgebiet' in m.inner_text('#betrieb-landmark'))
    m.locator('#betrieb-landmark').scroll_into_view_if_needed(); shot(m, os.path.join(SH, 'containerimport-landmark-abgleich-390-dunkel.png'))
    check('390 px: kein waagerechtes Scrollen im Kasten', m.evaluate("(() => { const d = document.querySelector('#betrieb-landmark'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    m.context.close()
    br.close()
check('Keine JavaScript-Fehler', not errs, errs)
check('Die Seite rief LandMark nie ab', not [u for u in fremd if 'landmark' in u.lower()], fremd)
ende()
