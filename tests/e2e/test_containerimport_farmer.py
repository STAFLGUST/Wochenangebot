"""Container-Import: Farmer je Container (Auftrag des Inhabers 19.11.2026) – eigene fortlaufende Farmer-Nummer neben der
Nummer aus den Papieren (Kennung), Farmer über die Nummern aus den Papieren einem Container zuordnen (Vorschau, Aktion
containerimport_eudr_nummern; bekannte verknüpft, unbekannte als „Unterlagen fehlen“ am Container vermerkt und später
selbsttätig zugeordnet), Gesamtprüfung je Container aus allen Farmern, Gesamtübersicht der Farmer mit ihren Containern,
Akten- und Partienummer gleichrangig vorn, zuletzt benutzter Schlachthof des Lieferanten als Vorschlag.
Geprüft auch: Nummer aus den Papieren je Land eindeutig, auch zweimal in einem Einlese-Durchgang; dieselbe Fläche zweimal
(gespeicherte Zwillinge am Namen erkannt, ein weiterer Zwilling wird eigener Farmer mit Hinweis und nimmt keinem
gleichnamigen seinen weg, getauschte Namen und nachrückende Ersatznamen weiter am Umriss erkannt, derselbe Ort zweimal
(auch über zwei Dateien) und Nummern bekannter Orte gemeldet, nie „von jemand anderem geändert“); Nummern ohne Inhalt („-“)
lassen keine Farmer zusammenfallen; die eigene Nummer wird nie gespeichert; Gesamtprüfung je Thema nach kritisch und offen;
archivierte Container werden nicht selbsttätig zugeordnet; ältere Einträge ohne die neuen Felder (GR-006, Rückfall);
abgeschlossene Container bleiben, wie sie sind (GR-106). Oberfläche: Unterlagen einlesen mit Container, Lieferant, Ablage und
Land, die erst nach der Datei gewählt werden; ungespeicherte Eingaben bleiben beim Eintragen einer Gegenprüfung und werden beim
Abschließen und Wiederöffnen mitgespeichert. Alle Namen und Nummern sind erfunden (GR-007)."""
import json
import os
from playwright.sync_api import sync_playwright
from containerimport_hilfe import check, ende, nutzer_anlegen, seite, container_anlegen, container, stand, reiter
from kunden_hilfe import Client
from umgebung import SH, WORK, shot, storage_raw, storage_write, _json

A, I, L = nutzer_anlegen()
A.call('lieferanten_save', {'rev': 0, 'groups': [{'nr': '70012', 'name': 'Frigorifico Beispiel S.A.', 'kurz': 'FRIGOBSP'}], 'quelle': 'Test'})


def farmer(name, kennung, x, land='PY', y=-23.0, **mehr):
    """Farmer mit kleinem Umriss (Westecke x/y) und Nummer aus den Papieren."""
    ring = [[x, y], [x + 0.01, y], [x + 0.01, y - 0.01], [x, y - 0.01], [x, y]]
    return {'name': name, 'land': land, 'kennung': kennung, 'geometrie': {'type': 'Polygon', 'coordinates': [ring]}, **mehr}


def betrieb(name, r=None):
    return next(b for b in (r or stand(I))['betriebe'] if b['name'] == name)


def speichern(*betriebe, sendung=''):
    return I.call('containerimport_eudr_betriebe_save', {'sendung': sendung, 'betriebe': list(betriebe)})


# ---------- Eigene Farmer-Nummer, Nummer aus den Papieren ----------
KONFORM = {'datum': stand(I)['heute'], 'entwaldung': 'konform', 'schutzgebiet': 'konform', 'indigen': 'konform', 'landnutzung': 'konform', 'umwelt': 'konform'}
st, r = speichern(farmer('Estancia Uno', '12.345', -57.5, bericht=KONFORM), farmer('Estancia Dos', 'PY-2002', -57.4))
check('eigene Farmer-Nummer: fortlaufend in der Reihenfolge des Anlegens, neben der Nummer aus den Papieren',
      st == 200 and [(b['farmerNr'], b['kennung']) for b in r['betriebe']] == [('F-0001', '12.345'), ('F-0002', 'PY-2002')], (st, r.get('error')))
uno, dos = betrieb('Estancia Uno', r), betrieb('Estancia Dos', r)
I.call('containerimport_eudr_gegenpruefung', {'id': uno['id'], 'portal': 'gnw', 'datum': stand(I)['heute'], 'ergebnis': 'ohne_befund'})
check('Farmer ohne Prüfung in LandMark bleibt gelb (Landrechte offen)', betrieb('Estancia Uno')['ampel'] == 'gelb' and betrieb('Estancia Uno')['bewertung']['landrechte'] == 'offen')
I.call('containerimport_eudr_gegenpruefung', {'id': uno['id'], 'portal': 'landmark', 'datum': stand(I)['heute'], 'ergebnis': 'ohne_befund'})
check('Farmer mit Bericht und eigener Prüfung ohne Befund ist grün', betrieb('Estancia Uno')['ampel'] == 'gruen', betrieb('Estancia Uno')['bewertung'])

st, r = speichern(farmer('Estancia Doppelt', '12 345', -57.3))
check('Nummer aus den Papieren je Land eindeutig: anders geschrieben („12 345“ = „12.345“) wird abgewiesen und nennt den Farmer',
      st == 422 and 'Estancia Uno' in r.get('error', '') and 'F-0001' in r.get('error', ''), (st, r))
st, r = speichern({**dos, 'kennung': '12345'})
check('auch beim Ändern: die Nummer eines anderen Farmers wird abgewiesen', st == 422, (st, r))
st, r = speichern(farmer('Estancia Argentina', '12345', -60.0, land='AR', y=-30.0))
check('dieselbe Nummer in einem anderen Land ist ein anderer Farmer', st == 200 and betrieb('Estancia Argentina', r)['farmerNr'] == 'F-0003', (st, r.get('error')))
st, r = speichern({**betrieb('Estancia Dos'), 'notiz': 'geändert'})
check('Farmer ändern behält seine Nummer', st == 200 and betrieb('Estancia Dos', r)['farmerNr'] == 'F-0002', (st, r.get('error')))
speichern({**betrieb('Estancia Argentina'), 'aktiv': False})
st, r = speichern(farmer('Estancia Cuatro', 'C-4', -57.2))
check('archivierte Farmer behalten ihre Nummer, keine wird wiederverwendet', st == 200 and betrieb('Estancia Cuatro', r)['farmerNr'] == 'F-0004'
      and betrieb('Estancia Argentina', r)['farmerNr'] == 'F-0003', (st, r.get('error')))

# Die eigene Nummer ergibt sich aus der Stelle in der Liste und wird nie gespeichert (Rückfall auf die Vorversion, GR-006)
doc = _json(storage_raw('containerimport-eudr-betriebe'))
check('eigene Nummer steht nicht im Speicher', [b.get('nr') for b in doc['liste']] == [None] * 4, [b.get('nr') for b in doc['liste']])
for b in doc['liste']: b['nr'] = 99
storage_write('containerimport-eudr-betriebe', doc)
r = stand(I)
check('eine gespeicherte Nummer (fremder Stand) zählt nicht – es gilt die Stelle', [b['farmerNr'] for b in r['betriebe']] == ['F-0001', 'F-0002', 'F-0003', 'F-0004'],
      [b.get('farmerNr') for b in r['betriebe']])
speichern({**betrieb('Estancia Dos', r), 'notiz': 'nochmal'})
check('mit dem nächsten Speichern ist sie wieder aus dem Speicher', [b.get('nr') for b in _json(storage_raw('containerimport-eudr-betriebe'))['liste']] == [None] * 4)

o = L.call('containerimport_eudr_pruefen', {'dateien': [{'art': 'koordinaten', 'datei': '', 'land': 'PY', 'ort': {'name': 'Andere Schreibweise', 'kennung': '12-345', 'koordinaten': {'system': 'wgs84', 'punkte': [[-57.0, -23.5]]}}}]})[1]
o = o['dateien'][0]['orte'][0] if o.get('dateien') else {}
check('Einlesen erkennt den Farmer an der Nummer aus den Papieren (andere Schreibweise) und nennt seine eigene Nummer', o.get('bekannt') == uno['id'] and o.get('farmerNr') == 'F-0001', o)


def ort(name, kennung, x):
    return {'art': 'koordinaten', 'datei': name + '.txt', 'land': 'PY', 'ort': {'name': name, 'kennung': kennung, 'koordinaten': {'system': 'wgs84', 'punkte': [[x, -24.0]]}}}


st, r = L.call('containerimport_eudr_pruefen', {'dateien': [ort('Doppel Eins', 'D-500', -56.0), ort('Doppel Zwei', 'd 500', -55.9), ort('Einzeln Drei', 'E-600', -55.8)]})
check('Einlesen: dieselbe neue Nummer zweimal in einer Auswahl – die Vorschau meldet das zweite Vorkommen und übernimmt es nicht',
      st == 200 and [[o['name'] for o in d['orte']] for d in r['dateien']] == [['Doppel Eins'], [], ['Einzeln Drei']]
      and 'gleiche Nummer „d 500“ aus den Papieren wie „Doppel Eins“' in ' '.join(r['dateien'][1]['fehler']), (st, r.get('error'), [d.get('fehler') for d in r.get('dateien', [])]))
st, r = speichern(*[o['eingabe'] for d in r['dateien'] for o in d['orte']])
check('der Rest der Auswahl wird gespeichert', st == 200 and betrieb('Doppel Eins', r)['farmerNr'] == 'F-0005' and betrieb('Einzeln Drei', r)['farmerNr'] == 'F-0006', (st, r.get('error')))
st, r = speichern(farmer('Zweimal A', 'Z-1', -55.5), farmer('Zweimal B', 'Z 1', -55.4))
check('Speichern: dieselbe neue Nummer zweimal in einem Durchgang nennt die Auswahl, keinen Farmer mit erfundener eigener Nummer',
      st == 422 and 'in dieser Auswahl zweimal' in r.get('error', '') and 'Zweimal A' in r.get('error', '') and 'F-0' not in r.get('error', ''), (st, r))

st, r = speichern(farmer('Strich Eins', '-', -55.3), farmer('Strich Zwei', '.', -55.2))
check('Nummer ohne Inhalt („-“, „.“) zählt nicht: verschiedene Farmer fallen nicht zusammen', st == 200 and betrieb('Strich Eins', r)['id'] != betrieb('Strich Zwei', r)['id'], (st, r.get('error')))
o = L.call('containerimport_eudr_pruefen', {'dateien': [ort('Strich Drei', '-', -55.1)]})[1]['dateien'][0]['orte'][0]
check('… und Einlesen erkennt keinen Farmer an „-“', o['bekannt'] == '', o.get('bekannt'))
st, r = L.call('containerimport_eudr_nummern', {'land': 'PY', 'betriebe': [], 'offeneNummern': [], 'nummern': '-\n.\nE-600'})
check('… und als Farmer-Nummer am Container fällt sie weg', st == 200 and [z['nummer'] for z in r['zeilen']] == ['E-600'], (st, r))


# ---------- Dieselbe Fläche zweimal (GeoJSON ohne Nummern: Wiedererkennen nur am Umriss) ----------
def geojson(datei, *flaechen):
    """Lieferanten-GeoJSON: (Name oder None, Westecke x) je Fläche – gleiches x = gleicher Umriss."""
    text = json.dumps({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'ProducerCountry': 'PY', **({'ProductionPlace': n} if n else {})},
        'geometry': farmer('x', '', x, y=-25.0)['geometrie']} for n, x in flaechen]})
    return {'art': 'geojson', 'datei': datei, 'sha256': 'c' * 64, 'land': 'PY', 'lieferant': 'Frigorifico Beispiel', 'text': text}


def einlesen(*dateien):
    """Prüfen und alles Gezeigte übernehmen wie die Seite → (Vorschau, Status, Antwort des Speicherns)."""
    v = I.call('containerimport_eudr_pruefen', {'dateien': list(dateien)})[1]
    st, r = speichern(*[{**o['eingabe'], 'id': o['bekannt'], 'rev': o['bekanntRev']} for d in v['dateien'] for o in d['orte']])
    return v, st, r


def zuordnung(v):
    return [(o['name'], o['bekannt']) for d in v['dateien'] for o in d['orte']]


ZWILLINGE = geojson('zwillinge.geojson', ('Zwilling Eins', -54.0), ('Zwilling Zwei', -54.0), ('Allein', -53.9))
v, st, r = einlesen(ZWILLINGE)
check('Erstes Einlesen: zwei Flächen mit gleichem Umriss werden zwei Farmer', st == 200 and betrieb('Zwilling Eins', r)['id'] != betrieb('Zwilling Zwei', r)['id'], (st, r.get('error')))
ids = {n: betrieb(n, r)['id'] for n in ('Zwilling Eins', 'Zwilling Zwei', 'Allein')}
v, st, r = einlesen(ZWILLINGE)
check('Dieselbe Datei noch einmal: jeder Zwilling wird an seinem Namen wiedererkannt, Übernehmen gelingt (kein „von jemand anderem geändert“)',
      zuordnung(v) == [('Zwilling Eins', ids['Zwilling Eins']), ('Zwilling Zwei', ids['Zwilling Zwei']), ('Allein', ids['Allein'])] and st == 200, (st, r.get('error'), zuordnung(v)))
v, st, r = einlesen(geojson('kopie.geojson', ('Allein', -53.9), ('Allein Kopie', -53.9), ('Neu daneben', -53.8)))
d = v['dateien'][0]
check('Gleicher Umriss unter anderem Namen neben dem gespeicherten Farmer: wird ein eigener Farmer (wie beim ersten Einlesen), mit Hinweis, keiner fällt weg',
      zuordnung(v) == [('Allein', ids['Allein']), ('Allein Kopie', ''), ('Neu daneben', '')] and not d['fehler']
      and any(h.startswith('Allein Kopie: gleicher Umriss wie der gespeicherte Farmer „Allein“ (F-') and h.endswith('– wird als eigener Farmer angelegt.') for h in d['hinweise']),
      (zuordnung(v), d['fehler'], d['hinweise']))
check('… und alles wird gespeichert', st == 200 and betrieb('Allein Kopie', r)['id'] not in ids.values() and betrieb('Allein', r)['id'] == ids['Allein'], (st, r.get('error')))
einlesen(geojson('solo.geojson', ('Solo', -53.7)))
solo = betrieb('Solo')
v, st, r = einlesen(geojson('davor.geojson', ('Davor', -53.7), ('Solo', -53.7)))
check('Steht der Zwilling vor dem gespeicherten Farmer, nimmt er ihm nichts weg: „Solo“ bleibt „Solo“, „Davor“ wird neu',
      zuordnung(v) == [('Davor', ''), ('Solo', solo['id'])] and st == 200 and betrieb('Solo', r)['id'] == solo['id'] and betrieb('Davor', r)['id'] != solo['id'], (zuordnung(v), st, r.get('error')))
o = I.call('containerimport_eudr_pruefen', {'dateien': [geojson('umbenannt.geojson', ('Neuer Name', -53.8))]})[1]['dateien'][0]['orte'][0]
check('Ein einzelner Ort mit bekanntem Umriss unter neuem Namen wird weiter am Umriss erkannt (wie bisher)', o['bekannt'] == betrieb('Neu daneben')['id'], o.get('bekannt'))
v = I.call('containerimport_eudr_pruefen', {'dateien': [geojson('umbenannt.geojson', ('Neuer Name', -53.8))]})[1]
check('… und die Vorschau sagt, dass sich sein Name ändert', v['dateien'][0]['hinweise'] == [f'Neuer Name: gespeichert als „Neu daneben“ ({betrieb("Neu daneben")["farmerNr"]}) – der Name wird geändert.'], v['dateien'][0]['hinweise'])
v, st, r = einlesen(geojson('tausch.geojson', ('Tausch A', -53.3), ('Tausch B', -53.2)))
tausch = {n: betrieb(n, r)['id'] for n in ('Tausch A', 'Tausch B')}
v = I.call('containerimport_eudr_pruefen', {'dateien': [geojson('tausch.geojson', ('Tausch A', -53.2), ('Tausch B', -53.3))]})[1]
check('Lieferant tauscht zwei Namen: beide Farmer weiter am Umriss erkannt, keiner doppelt', zuordnung(v) == [('Tausch A', tausch['Tausch B']), ('Tausch B', tausch['Tausch A'])], zuordnung(v))
v, st, r = einlesen(geojson('ohne-namen.geojson', (None, -53.1), (None, -53.0)))
ohne = [o['id'] for o in r['betriebe'] if o['name'].endswith('aus ohne-namen.geojson')]
v = I.call('containerimport_eudr_pruefen', {'dateien': [geojson('ohne-namen.geojson', (None, -53.05), (None, -53.1), (None, -53.0))]})[1]
check('Datei ohne Namen, vorn eine Fläche eingefügt (Ersatznamen verschieben sich): die beiden bekannten werden weiter erkannt',
      st == 200 and len(ohne) == 2 and [b for _, b in zuordnung(v)] == ['', ohne[0], ohne[1]], (st, ohne, zuordnung(v)))
v, st, r = einlesen(geojson('zweimal.geojson', ('Allein', -53.9), ('Allein', -53.9), ('Rest', -52.5)))
check('Dieselbe Fläche mit demselben Namen zweimal in einer Datei: die Vorschau meldet die zweite, der Rest wird gespeichert',
      zuordnung(v) == [('Allein', ids['Allein']), ('Rest', '')] and v['dateien'][0]['fehler'] == ['Allein: passt auf denselben gespeicherten Farmer wie „Allein“ in dieser Auswahl – nicht übernommen.']
      and st == 200, (zuordnung(v), v['dateien'][0]['fehler'], st, r.get('error')))
v = L.call('containerimport_eudr_pruefen', {'dateien': [geojson('tag1.geojson', ('Allein', -53.9)), geojson('tag2.geojson', ('Allein', -53.9))]})[1]
check('… ebenso über zwei Dateien einer Auswahl (z. B. eine Datei je Schlachttag): kein doppelter Farmer',
      zuordnung(v) == [('Allein', ids['Allein'])] and v['dateien'][1]['fehler'] == ['Allein: passt auf denselben gespeicherten Farmer wie „Allein“ in dieser Auswahl – nicht übernommen.'],
      (zuordnung(v), [d['fehler'] for d in v['dateien']]))
v = L.call('containerimport_eudr_pruefen', {'dateien': [ort('Kenn Eins', '12-345', -52.0), ort('Kenn Zwei', '12 345', -51.9)]})[1]
check('Zwei Orte mit der Nummer desselben gespeicherten Farmers: die Vorschau meldet den zweiten und übernimmt ihn nicht',
      zuordnung(v) == [('Kenn Eins', uno['id'])] and v['dateien'][1]['fehler'] == ['Kenn Zwei: passt auf denselben gespeicherten Farmer wie „Kenn Eins“ in dieser Auswahl – nicht übernommen.'],
      (zuordnung(v), [d['fehler'] for d in v['dateien']]))
v = I.call('containerimport_eudr_pruefen', {'dateien': [ort('Punkt Farm', '', -51.5)]})[1]
st, r = speichern(*[o['eingabe'] for d in v['dateien'] for o in d['orte']])
punkt = betrieb('Punkt Farm', r)
v = L.call('containerimport_eudr_pruefen', {'dateien': [ort('Punkt Farm', 'K-77', -51.5), {**ort('Punkt Farm', 'K-77', -51.5), 'datei': 'zweiter Bericht.txt'}]})[1]
check('Zwei Berichte desselben gespeicherten Farmers (gleicher Name und Ort, neue Nummer): der zweite wird gemeldet, nicht neu angelegt',
      zuordnung(v) == [('Punkt Farm', punkt['id'])] and v['dateien'][1]['fehler'] == ['Punkt Farm: passt auf denselben gespeicherten Farmer wie „Punkt Farm“ in dieser Auswahl – nicht übernommen.'],
      (zuordnung(v), [d['fehler'] for d in v['dateien']]))
v = L.call('containerimport_eudr_pruefen', {'dateien': [ort('Punkt Farm', 'K-78', -51.5), ort('Anders', 'K-78', -51.4)]})[1]
check('Ein bekannter Farmer bringt eine Nummer mit, ein neuer Ort hat dieselbe: die Vorschau meldet den neuen (sonst scheiterte das Speichern)',
      zuordnung(v) == [('Punkt Farm', punkt['id'])] and v['dateien'][1]['fehler'] == ['Anders: gleiche Nummer „K-78“ aus den Papieren wie „Punkt Farm“ in dieser Auswahl – nicht übernommen.'],
      (zuordnung(v), [d['fehler'] for d in v['dateien']]))
# Zwei Tierhalter auf demselben Land: gleicher Umriss, aber jeder mit eigener Nummer aus den Papieren
einlesen(ort('Estancia Halter', 'H-100', -51.2))
halter = betrieb('Estancia Halter')
for name in ('Rancho Halter', 'Estancia Halter'):   # anderer wie gleicher Name
    v, st, r = einlesen(ort(name, 'H-200' if name == 'Rancho Halter' else 'H-300', -51.2))
    neu = next((b for b in r.get('betriebe', []) if b['kennung'] in ('H-200', 'H-300') and b['name'] == name), {})
    check(f'Gleicher Umriss, andere Nummer aus den Papieren („{name}“): ein eigener Farmer mit Hinweis, der gespeicherte behält Name und Nummer',
          zuordnung(v) == [(name, '')] and any('gleicher Umriss' in h and f'„Estancia Halter“ ({halter["farmerNr"]})' in h for h in v['dateien'][0]['hinweise'])
          and st == 200 and neu.get('id') != halter['id'] and [b['name'] for b in r['betriebe'] if b['id'] == halter['id'] and b['kennung'] == 'H-100'] == ['Estancia Halter'],
          (zuordnung(v), v['dateien'][0]['hinweise'], st, r.get('error'), [(b['name'], b['kennung']) for b in r.get('betriebe', []) if b['id'] == halter['id']]))
# … und eine Datei ohne Nummern nennt nur einen von ihnen: im Zweifel ein neuer Farmer mit Hinweis, nie der falsche geändert
einlesen(ort('Rancho Norte', 'G-100', -56.5)); einlesen(ort('Rancho Maria', 'G-200', -56.5))
norte, maria = betrieb('Rancho Norte'), betrieb('Rancho Maria')
v, st, r = einlesen(ort('RANCHO  MARIA', '', -56.5))
check('Zwei Tierhalter, Datei ohne Nummer in anderer Schreibweise: am Namen erkannt, der andere Farmer bleibt unberührt', zuordnung(v) == [('RANCHO  MARIA', maria['id'])] and st == 200
      and next(b for b in r['betriebe'] if b['id'] == norte['id']) == norte and next(b for b in r['betriebe'] if b['id'] == maria['id'])['kennung'] == 'G-200', (zuordnung(v), st, r.get('error')))
v, st, r = einlesen(ort('Rancho Mitte', '', -56.5))
check('… unter einem Namen, den keiner hat: ein eigener Farmer, der Hinweis nennt beide', zuordnung(v) == [('Rancho Mitte', '')] and st == 200
      and v['dateien'][0]['hinweise'] == [f'Rancho Mitte: gleicher Umriss wie die gespeicherten Farmer „Rancho Norte“ ({norte["farmerNr"]}), „RANCHO  MARIA“ ({maria["farmerNr"]}) – wird als eigener Farmer angelegt.']
      and next(b for b in r['betriebe'] if b['id'] == norte['id']) == norte, (zuordnung(v), v['dateien'][0]['hinweise'], st, r.get('error')))
check('… dieselbe Datei noch einmal trifft ihn wieder', zuordnung(einlesen(ort('Rancho Mitte', '', -56.5))[0]) == [('Rancho Mitte', betrieb('Rancho Mitte')['id'])])
v, st, r = einlesen(ort('Estancia Halter', '', -51.2))
check('Zwei Tierhalter mit gleichem Namen und verschiedenen Nummern, Datei ohne Nummer: keiner von beiden wird geändert', zuordnung(v) == [('Estancia Halter', '')] and st == 200
      and next(b for b in r['betriebe'] if b['id'] == halter['id'])['rev'] == halter['rev'], (zuordnung(v), st, r.get('error')))
einlesen(ort('Rancho Allein', 'G-300', -56.4)); allein = betrieb('Rancho Allein')
v = I.call('containerimport_eudr_pruefen', {'dateien': [ort('Estancia Fremd', '', -56.4)]})[1]
check('Ein Farmer mit Nummer, Datei ohne Nummer mit anderem Namen: nicht umbenannt, sondern neu mit Hinweis', zuordnung(v) == [('Estancia Fremd', '')]
      and 'gleicher Umriss wie der gespeicherte Farmer „Rancho Allein“' in ' '.join(v['dateien'][0]['hinweise']), (zuordnung(v), v['dateien'][0]['hinweise']))
v, st, r = einlesen({**ort('', '', -56.4), 'datei': 'ohne Namen.txt'})
check('… Datei ohne Namen und Nummer: der eine Farmer auf dieser Fläche, Name und Nummer bleiben', zuordnung(v) == [('Rancho Allein', allein['id'])] and st == 200
      and (betrieb('Rancho Allein')['kennung'], betrieb('Rancho Allein')['rev']) == ('G-300', allein['rev'] + 1), (zuordnung(v), st, r.get('error')))
# Eigene GeoJSON-Datei für TRACES wieder einlesen: der Ort heißt dort „Name (Nummer)“
container_anlegen(I, 'P-290090', betriebe=[norte['id'], maria['id'], allein['id'], uno['id']])
export = I.call('containerimport_eudr_export&sendung=' + container(stand(I), 'P-290090')['id'])[1]['geojson']
export['features'].reverse()
vorher = {b['id']: (b['name'], b['kennung']) for b in stand(I)['betriebe']}
v, st, r = einlesen({'art': 'geojson', 'datei': 'EUDR_P-290090.geojson', 'sha256': 'f' * 64, 'land': 'PY', 'text': json.dumps(export)})
check('Eigene Datei für TRACES wieder eingelesen: jeder Farmer an Name und Nummer erkannt, auch zwei auf derselben Fläche; Namen und Nummern bleiben',
      [b for _, b in zuordnung(v)] == [allein['id'], maria['id'], norte['id'], uno['id']] and st == 200 and v['dateien'][0]['hinweise'] == []
      and {b['id']: (b['name'], b['kennung']) for b in r['betriebe']} == vorher, (zuordnung(v), v['dateien'][0]['hinweise'], st, r.get('error')))
# Unterlagen ohne Lieferanten: der gespeicherte bleibt
mit = geojson('lieferant.geojson', ('Mit Lieferant', -50.7)); einlesen(mit)
v, st, r = einlesen({**mit, 'lieferant': ''})
check('Erneut eingelesen ohne Angabe des Lieferanten: der gespeicherte bleibt am Farmer', st == 200 and betrieb('Mit Lieferant', r)['quelle']['lieferant'] == 'Frigorifico Beispiel', (st, betrieb('Mit Lieferant', r)['quelle']))
# Länge und Breite vertauscht: fällt in jedem Land auf, sonst ginge eine Fläche im Meer oder in der Antarktis an TRACES
ORTE = {'CO': (-74.1, 4.7), 'EC': (-79.0, -2.0), 'PE': (-75.0, -10.0), 'BY': (27.6, 53.9), 'MX': (-88.0, 20.5), 'NZ': (175.5, -38.0), 'PY': (-57.6, -25.2)}


def punkt_in(land, x, y):
    return {'art': 'koordinaten', 'datei': f'{land}.txt', 'land': land, 'ort': {'name': 'Lage ' + land, 'koordinaten': {'system': 'wgs84', 'punkte': [[x, y]]}}}


richtig = [d['orte'][0]['stand'] for d in L.call('containerimport_eudr_pruefen', {'dateien': [punkt_in(k, x, y) for k, (x, y) in ORTE.items()]})[1]['dateien']]
falsch = [[o['stand'] for o in d['orte']] for d in L.call('containerimport_eudr_pruefen', {'dateien': [punkt_in(k, y, x) for k, (x, y) in ORTE.items()]})[1]['dateien']]
check('Lage im Land: richtige Koordinaten ohne Befund, vertauschte ein Fehler (oder gleich abgewiesen)', richtig == ['ok'] * 7 and all(x in ([], ['fehler']) for x in falsch), (richtig, dict(zip(ORTE, falsch))))
# Obergrenze: 1000 Farmer je Datei und je Durchgang; ein MultiPoint zählt mit jedem Punkt
def punktwolke(datei, n):
    text = json.dumps({'type': 'Feature', 'properties': {'ProductionPlace': datei}, 'geometry': {'type': 'MultiPoint', 'coordinates': [[-57 + i / 10000, -23.0] for i in range(n)]}})
    return {'art': 'geojson', 'datei': datei, 'sha256': 'e' * 64, 'land': 'PY', 'text': text}


st, r = L.call('containerimport_eudr_pruefen', {'dateien': [punktwolke('genau.geojson', 1000)]})
st2, r2 = L.call('containerimport_eudr_pruefen', {'dateien': [punktwolke('zuviel.geojson', 1001)]})
check('MultiPoint: 1000 Punkte werden gelesen, 1001 mit Hinweis „bitte teilen“ abgewiesen', st == 200 and len(r['dateien'][0]['orte']) == 1000
      and st2 == 200 and r2['dateien'][0]['orte'] == [] and r2['dateien'][0]['fehler'] == ['Mehr als 1000 Flächen in einer Datei – bitte teilen.'], (st, st2, len(r2.get('dateien', [{}])[0].get('orte', []))))
st, r = L.call('containerimport_eudr_pruefen', {'dateien': [punktwolke('a.geojson', 600), punktwolke('b.geojson', 600)]})
check('… ebenso zwei Dateien mit zusammen 1200 Punkten: 422 schon beim Prüfen, nicht erst beim Übernehmen', st == 422 and 'einzeln einlesen' in r.get('error', ''), (st, r.get('error')))
st, r = speichern(*[farmer(f'Zuviel {i}', '', -57.0) for i in range(1001)])
check('Speichern von mehr als 1000 Farmern: die Meldung nennt den Grund', st == 422 and 'Höchstens 1000 Farmer auf einmal' in r.get('error', ''), (st, r.get('error')))
alt = betrieb('Allein')
st, r = speichern({**alt, 'notiz': 'eins'}, {**alt, 'notiz': 'zwei'})
check('Speichern: derselbe Farmer zweimal in einem Durchgang nennt die Auswahl, nicht „von jemand anderem geändert“',
      st == 422 and r.get('error') == 'Der Farmer „Allein“ steht in dieser Auswahl zweimal. Bitte nur einmal übernehmen.' and betrieb('Allein')['notiz'] == alt['notiz'], (st, r))

# Feld einer neueren Version am Farmer (nach einem Rückfall): Speichern behält es, der Zwischenspeicher der Befunde gilt weiter dem heutigen Umriss
doc = _json(storage_raw('containerimport-eudr-betriebe'))
next(b for b in doc['liste'] if b['name'] == 'Estancia Dos')['spaeter'] = {'neu': 1}
storage_write('containerimport-eudr-betriebe', doc)
st, r = speichern({**betrieb('Estancia Dos'), 'notiz': 'nochmal'})
acht = {'type': 'Polygon', 'coordinates': [[[-57.4, -23.0], [-57.39, -23.01], [-57.39, -23.0], [-57.4, -23.01], [-57.4, -23.0]]]}
alter_umriss = betrieb('Estancia Dos', r)['geometrie']
st2, r2 = speichern({**betrieb('Estancia Dos', r), 'geometrie': acht})
gespeichert = next(b for b in _json(storage_raw('containerimport-eudr-betriebe'))['liste'] if b['name'] == 'Estancia Dos')
check('Felder einer neueren Version bleiben am Farmer erhalten (GR-006), die eigene Nummer wird weiter nicht gespeichert, ein neuer Umriss neu geprüft',
      st == 200 and st2 == 200 and gespeichert.get('spaeter') == {'neu': 1} and 'nr' not in gespeichert and betrieb('Estancia Dos', r2)['stand'] == 'fehler', (st, st2, sorted(gespeichert)))
speichern({**betrieb('Estancia Dos'), 'geometrie': alter_umriss})

# ---------- Nummern einem Container zuordnen ----------
c = container_anlegen(I, 'P-290001', akte='AK-29-1', lieferantNr='70012')
c2 = container_anlegen(I, 'P-290002', lieferantNr='70012')
VORSCHAU = {'land': 'PY', 'betriebe': [], 'offeneNummern': [], 'nummern': '12 345\nPY-2002\n77-001\n12345\n'}
check('Vorschau ohne Anmeldung: 401', Client('198.51.100.40').call('containerimport_eudr_nummern', VORSCHAU)[0] == 401)
st, r = L.call('containerimport_eudr_nummern', VORSCHAU)
zeilen = [(z['nummer'], z['status'], z['farmerNr']) for z in r.get('zeilen', [])]
check('Vorschau: bekannte Nummern mit ihrem Farmer, unbekannte als neu, Doppelte erkannt (andere Schreibweise zählt gleich)',
      st == 200 and zeilen == [('12 345', 'bekannt', 'F-0001'), ('PY-2002', 'bekannt', 'F-0002'), ('77-001', 'neu', ''), ('12345', 'doppelt', 'F-0001')], (st, zeilen, r.get('error')))
st, r = L.call('containerimport_eudr_nummern', {**VORSCHAU, 'betriebe': [uno['id']], 'offeneNummern': ['77001']})
check('Vorschau kennt den Stand des Fensters: schon zugeordnet, schon vermerkt', [z['status'] for z in r.get('zeilen', [])] == ['zugeordnet', 'bekannt', 'offen', 'doppelt'], r)
check('Vorschau speichert nichts', container(stand(I), 'P-290001')['rev'] == c['rev'])
check('Vorschau: zu viele Nummern oder unsinnige Werte 422', L.call('containerimport_eudr_nummern', {**VORSCHAU, 'nummern': '\n'.join(str(n) for n in range(501))})[0] == 422
      and L.call('containerimport_eudr_nummern', {**VORSCHAU, 'nummern': {'x': 1}})[0] == 422)

st, r = I.call('containerimport_eudr_sendung_save', {**c, 'betriebe': [uno['id']], 'offeneNummern': ['77-001', 'py 2002', '77001']})
c = container(r, 'P-290001')
check('Container speichern: vermerkte Nummern eines bekannten Farmers werden zugeordnet, Doppelte nur einmal vermerkt',
      st == 200 and set(c['betriebe']) == {uno['id'], dos['id']} and c['offeneNummern'] == ['77-001'], (st, r.get('error'), c.get('betriebe'), c.get('offeneNummern')))
p = c['farmerPruefung']
check('Gesamtprüfung je Container: alle Farmer und Nummern ohne Unterlagen gezählt, rot solange Unterlagen fehlen',
      [p['gesamt'], p['inOrdnung'], p['ohneUnterlagen'], p['ampel']] == [3, 1, 1, 'rot'] and p['themen'].get('gegenpruefung') == {'offen': 1}, p)
I.call('containerimport_eudr_gegenpruefung', {'id': dos['id'], 'portal': 'gnw', 'datum': stand(I)['heute'], 'ergebnis': 'befund'})
p = container(stand(I), 'P-290001')['farmerPruefung']
check('Gesamtprüfung trennt je Thema nach Stufe: ein Befund ist kritisch, nicht „offen“', p['themen'].get('gegenpruefung') == {'kritisch': 1}, p['themen'])
geo = next(k for k in c['profil']['kriterien'] if k['id'] == 'geo')
check('Risikoprofil: fehlende Unterlagen sind kritisch und nennen die Nummer', geo['stand'] == 'kritisch' and 'Nr. 77-001' in geo['betriebe'] and c['profil']['vernachlaessigbar'] == 'nein', geo)
check('Container heißt weiter nach der Partienummer (Dateiname, Protokoll)', c['name'] == 'P-290001')

st, r = I.call('containerimport_eudr_sendung_save', {**c2, 'offeneNummern': ['77-001']})
c2 = container(r, 'P-290002')
st, r = I.call('containerimport_eudr_sendung_abschluss', {'id': c2['id'], 'rev': c2['rev'], 'ergebnis': 'nicht_vernachlaessigbar', 'begruendung': 'Unterlagen fehlen'})
check('Container mit fehlenden Unterlagen lässt sich nur als „nicht vernachlässigbar“ abschließen', st == 200 and container(r, 'P-290002')['abschluss']['ergebnis'] == 'nicht_vernachlaessigbar', (st, r.get('error')))
st, r = speichern(farmer('Estancia Siete', '77001', -57.1))
siete = betrieb('Estancia Siete', r)
c, c2n = container(r, 'P-290001'), container(r, 'P-290002')
check('Farmer mit einer vermerkten Nummer angelegt: dem offenen Container selbsttätig zugeordnet, der Vermerk ist weg',
      siete['id'] in c['betriebe'] and c['offeneNummern'] == [] and c['farmerPruefung']['gesamt'] == 3 and c['farmerPruefung']['ohneUnterlagen'] == 0, (c['betriebe'], c['offeneNummern']))
check('abgeschlossener Container bleibt, wie er abgeschlossen wurde (GR-106)', c2n['offeneNummern'] == ['77-001'] and c2n['betriebe'] == [] and c2n['rev'] == c2['rev'] + 1, c2n)
check('Übersicht: die Nummer gilt nicht mehr als „Unterlagen fehlen“, auch nicht beim abgeschlossenen Container', all(o['nummer'] != '77-001' for o in r['offeneNummern']), r['offeneNummern'])
verlauf = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll nennt die selbsttätige Zuordnung', 'Farmer-Nummern an 1 Container zugeordnet' in verlauf, verlauf[:300])

st, r = I.call('containerimport_eudr_sendung_save', {**c, 'offeneNummern': ['X-1']})
st2, r2 = I.call('containerimport_eudr_sendung_save', {**container(r, 'P-290001'), 'offeneNummern': []})
check('vermerkte Nummer wieder entfernen (Tippfehler)', st == 200 and container(r, 'P-290001')['offeneNummern'] == ['X-1'] and st2 == 200 and container(r2, 'P-290001')['offeneNummern'] == [], (st, st2))
st, r = I.call('containerimport_eudr_sendung_save', {**container(r2, 'P-290001'), 'offeneNummern': ['NEU-1']})
st2, r2 = I.call('containerimport_eudr_sendung_save', {k: v for k, v in container(r, 'P-290001').items() if k != 'offeneNummern'})
check('ältere Seite ohne das Feld: vermerkte Nummern bleiben', st2 == 200 and container(r2, 'P-290001')['offeneNummern'] == ['NEU-1'], (st2, r2.get('error')))
I.call('containerimport_eudr_sendung_save', {**container(r2, 'P-290001'), 'offeneNummern': []})

doc = _json(storage_raw('containerimport-eudr-sendungen'))
for s in doc['liste']:
    if s['partie'] == 'P-290002': s.pop('offeneNummern')
storage_write('containerimport-eudr-sendungen', doc)
c2n = container(stand(I), 'P-290002')
check('Container aus der Zeit vor den vermerkten Nummern: lesbar, ohne Vermerk (GR-006)', c2n['offeneNummern'] == [] and c2n['farmerPruefung']['ampel'] == 'rot', c2n)

c3 = container_anlegen(I, 'P-290003', lieferantNr='70012', offeneNummern=['88-001'])
I.call('containerimport_eudr_sendung_save', {**c3, 'aktiv': False})
c3 = container(stand(I), 'P-290003')
st, r = speichern(farmer('Estancia Ocho', '88-001', -54.9))
check('archivierter Container wird nicht selbsttätig zugeordnet', st == 200 and container(r, 'P-290003')['betriebe'] == [] and container(r, 'P-290003')['rev'] == c3['rev'], (st, container(r, 'P-290003')))

# ---------- Schlachthof: Vorschlag ----------
st, r = I.call('containerimport_schlachthof_save', {'id': '', 'rev': 0, 'name': 'Werk Beispiel', 'lieferantNr': '70012', 'land': 'PY'})
hof = r['id']
c = container(stand(I), 'P-290001')
I.call('containerimport_eudr_sendung_save', {**c, 'schlachthof': hof})

# ---------- Oberfläche ----------
with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs, fremd = [], []
    pg = seite(br, 'ina', errs, fremd)
    zeile = pg.locator('#ci-sendungen tr:has-text("P-290001")')
    check('Containerliste: Akten- und Partienummer gleichrangig vorn', zeile.locator('.ci-name').first.inner_text() == 'Akte AK-29-1 · Partie P-290001', zeile.inner_text())
    check('Containerliste: Gesamtprüfung der Farmer mit dem, was fehlt, je Thema kritisch und offen getrennt', '1 von 3 in Ordnung' in zeile.inner_text()
          and 'eigene Prüfung kritisch: 1 · eigene Prüfung offen: 1' in zeile.inner_text()
          and 'kein Farmer' in pg.inner_text('#ci-sendungen tr:has-text("P-290002")'), zeile.inner_text())
    pg.fill('#ci-suche', 'ak-29-1'); pg.wait_for_function("document.querySelectorAll('#ci-sendungen tbody tr').length === 1")
    pg.fill('#ci-suche', '')

    zeile.click(); pg.wait_for_selector('#dlg-sendung[open]'); reiter(pg, 'farmer')
    check('Fenster „Container“: Überschrift mit Akten- und Partienummer, Gesamtprüfung', pg.inner_text('#sendung-titel') == 'Akte AK-29-1 · Partie P-290001'
          and 'Gesamtprüfung: 1 von 3 in Ordnung' in pg.inner_text('#dlg-sendung'), pg.inner_text('#sendung-titel'))
    check('Fenster „Container“: zugeordnete Farmer mit beiden Nummern', all(t in pg.inner_text('#sendung-farmer') for t in ('F-0001', 'Nr. 12.345', 'Estancia Siete')), pg.inner_text('#sendung-farmer'))
    pg.fill('#nummern-text', 'C-4\nNEU-9\n12345'); pg.click('#nummern-pruefen'); pg.wait_for_selector('#nummern-vorschau li')
    check('Nummern einfügen: Vorschau vor dem Übernehmen', [t.strip() for t in pg.eval_on_selector_all('#nummern-vorschau li .ci-marke', 'ms => ms.map(m => m.textContent)')] == ['wird zugeordnet', 'unbekannt – Unterlagen fehlen', 'schon zugeordnet'],
          pg.inner_text('#nummern-vorschau'))
    shot(pg, os.path.join(SH, 'containerimport-farmer-nummern-1280.png'))
    pg.click('#nummern-ok'); pg.wait_for_selector('#sendung-farmer input[name=offeneNummern][value="NEU-9"]')
    pg.click('#dlg-sendung button[type=submit]')
    pg.wait_for_function("document.querySelector('#dlg-sendung').innerText.includes('Gesamtprüfung: 1 von 5 in Ordnung')")
    c = container(stand(I), 'P-290001')
    check('übernommen und gespeichert: bekannter Farmer zugeordnet, unbekannte Nummer vermerkt', betrieb('Estancia Cuatro')['id'] in c['betriebe'] and c['offeneNummern'] == ['NEU-9'], c)
    shot(pg, os.path.join(SH, 'containerimport-farmer-container-1280.png'))
    pg.click('#dlg-sendung [data-zu]')

    pg.click('#ci-sendung-neu'); pg.wait_for_selector('#dlg-sendung[open]')
    pg.fill('#dlg-sendung [name=lieferant]', 'Frigorifico Beispiel S.A. (70012)'); pg.locator('#dlg-sendung [name=lieferant]').blur()
    pg.wait_for_function("document.querySelector('#dlg-sendung [name=schlachthof]').options.length === 2")
    check('neuer Container: der zuletzt beim Lieferanten benutzte Schlachthof ist vorgeschlagen', pg.input_value('#dlg-sendung [name=schlachthof]') == hof)
    pg.click('#dlg-sendung [data-zu]')

    pg.click('[data-sicht="betriebe"]'); pg.wait_for_selector('#ci-betriebe')
    uebersicht = pg.inner_text('#ci-betriebe')
    check('Gesamtübersicht Farmer: beide Nummern, Container mit Akten- und Partienummer, Nummern ohne Unterlagen',
          all(t in uebersicht for t in ('F-0001', '12.345', 'Akte AK-29-1 · Partie P-290001', 'Unterlagen fehlen', 'NEU-9')), uebersicht)
    shot(pg, os.path.join(SH, 'containerimport-farmer-uebersicht-1280.png'))
    for suche, erwartet in (('F-0002', 'Estancia Dos'), ('77001', 'Estancia Siete'), ('NEU-9', 'Unterlagen fehlen')):
        pg.fill('#ci-suche', suche); pg.wait_for_function("document.querySelectorAll('#ci-betriebe tbody tr').length === 1")
        check(f'Gesamtübersicht: Suche „{suche}“ findet genau den einen Eintrag', erwartet in pg.inner_text('#ci-betriebe tbody'), pg.inner_text('#ci-betriebe tbody'))
    pg.fill('#ci-suche', 'P-290001'); pg.wait_for_function("document.querySelectorAll('#ci-betriebe tbody tr').length === 5")
    pg.fill('#ci-suche', ''); pg.click('#ci-betriebe tr:has-text("Estancia Dos")'); pg.wait_for_selector('#dlg-betrieb[open]')
    check('Fenster „Farmer“: eigene Nummer und Container', 'F-0002' in pg.inner_text('#dlg-betrieb .dlg-head') and 'Akte AK-29-1 · Partie P-290001' in pg.inner_text('#dlg-betrieb'), pg.inner_text('#dlg-betrieb .dlg-head'))
    pg.context.close()

    # Unterlagen einlesen: Datei zuerst gewählt (die Seite prüft sofort), Container, Lieferant, Ablage und Land erst danach
    ziel = container_anlegen(I, 'P-290010')
    ohne_land = os.path.join(WORK, 'spaeter.geojson')
    with open(ohne_land, 'w', encoding='utf-8') as fh:
        json.dump({'type': 'Feature', 'properties': {'ProductionPlace': 'Estancia Später'}, 'geometry': farmer('x', '', -58.6, y=-26.6)['geometrie']}, fh)
    e = seite(br, 'ina', errs, fremd)
    e.click('#ci-lesen'); e.wait_for_selector('#dlg-lesen[open]')
    e.set_input_files('#lesen-dateien', ohne_land); e.wait_for_selector('#lesen-ergebnis [data-ort]')
    e.select_option('#dlg-lesen [name=sendung]', ziel['id']); e.uncheck('#dlg-lesen [name=qm]'); e.fill('#dlg-lesen [name=lieferant]', 'Lieferant danach')
    shot(e, os.path.join(SH, 'containerimport-einlesen-danach-1280.png'))
    e.click('#lesen-ok'); e.wait_for_selector('#dlg-lesen', state='hidden')
    s = stand(I); spaeter = betrieb('Estancia Später', s)
    check('Einlesen: Container und Lieferant erst nach der Datei gewählt – es gilt, was beim Übernehmen im Fenster steht',
          container(s, 'P-290010')['betriebe'] == [spaeter['id']] and spaeter['quelle']['lieferant'] == 'Lieferant danach', (container(s, 'P-290010')['betriebe'], spaeter['quelle']))
    check('Einlesen: Ablage im QM-System danach abgewählt – kein Original abgelegt, die Meldung nennt keins', spaeter['quelle']['qm'] is None and 'QM-System' not in e.inner_text('#ci-toast'), (spaeter['quelle']['qm'], e.inner_text('#ci-toast')))
    e.reload(); e.wait_for_selector('#ci-app:not([hidden])')
    e.click('#ci-lesen'); e.wait_for_selector('#dlg-lesen[open]')
    e.set_input_files('#lesen-dateien', ohne_land); e.wait_for_selector('#lesen-ergebnis [data-ort]')
    e.select_option('#dlg-lesen [name=land]', 'AR')
    e.wait_for_function("document.querySelector('#lesen-ergebnis').innerText.includes('Argentinien') && !document.querySelector('#lesen-ok').disabled")
    e.click('#lesen-ok'); e.wait_for_selector('#dlg-lesen', state='hidden')
    check('Einlesen: Land nach der Datei geändert – neu geprüft und so übernommen', betrieb('Estancia Später')['land'] == 'AR', betrieb('Estancia Später')['land'])
    check('Einlesen: Feld Lieferant leer gelassen – der gespeicherte Lieferant bleibt am Farmer', betrieb('Estancia Später')['quelle']['lieferant'] == 'Lieferant danach', betrieb('Estancia Später')['quelle'])
    e.context.close()

    # Ungespeicherte Eingaben überstehen das Eintragen einer Gegenprüfung und das Abschließen
    f = seite(br, 'ina', errs, fremd)
    f.evaluate("window.print = () => {}")
    farmer_ui = lambda: betrieb('Estancia Dos')

    def farmer_oeffnen():
        f.click('[data-sicht="betriebe"]'); f.click('#ci-betriebe tr:has-text("Estancia Dos")'); f.wait_for_selector('#dlg-betrieb[open]')

    def gegenpruefung(bemerkung):
        vorher = f.locator('#dlg-betrieb .ci-pruefungen li').count()
        f.fill('#dlg-betrieb [name=p_bemerkung]', bemerkung); f.click('#betrieb-pruefung')
        f.wait_for_function("(n) => document.querySelectorAll('#dlg-betrieb .ci-pruefungen li').length === n + 1", arg=vorher)
    farmer_oeffnen()
    f.fill('#dlg-betrieb [name=region]', 'Chaco'); f.fill('#dlg-betrieb [name=notiz]', 'noch nicht gespeichert'); gegenpruefung('erste')
    check('Fenster „Farmer“: Gegenprüfung eingetragen, ungespeicherte Region und Notiz bleiben stehen',
          [f.input_value(f'#dlg-betrieb [name={x}]') for x in ('region', 'notiz')] == ['Chaco', 'noch nicht gespeichert'], f.input_value('#dlg-betrieb [name=notiz]'))
    shot(f, os.path.join(SH, 'containerimport-farmer-pruefung-1280.png'))
    f.click('#dlg-betrieb button[type=submit]'); f.wait_for_function("document.querySelector('#ci-toast').textContent.includes('Farmer gespeichert')")
    check('… und lassen sich danach speichern', [farmer_ui()[x] for x in ('region', 'notiz')] == ['Chaco', 'noch nicht gespeichert'], farmer_ui()['notiz'])
    I.call('containerimport_eudr_betriebe_save', {'betriebe': [{**farmer_ui(), 'notiz': 'von jemand anderem'}]})
    f.fill('#dlg-betrieb [name=notiz]', 'veraltet'); gegenpruefung('zweite')
    f.click('#dlg-betrieb button[type=submit]'); f.wait_for_function("/anderem geändert|Farmer gespeichert/.test(document.querySelector('#ci-toast').textContent)")
    check('Fenster „Farmer“: Hat inzwischen jemand anderes gespeichert, überschreibt Speichern ihn auch nach einer Gegenprüfung nicht',
          farmer_ui()['notiz'] == 'von jemand anderem' and f.input_value('#dlg-betrieb [name=notiz]') == 'veraltet', (farmer_ui()['notiz'], f.inner_text('#ci-toast')))
    f.click('#dlg-betrieb .dlg-foot [data-zu]')

    zu = container_anlegen(I, 'P-290020', betriebe=[dos['id']])
    f.click('[data-sicht="sendungen"]'); f.click('#ci-neu'); f.click('#ci-sendungen tr:has-text("P-290020")'); f.wait_for_selector('#dlg-sendung[open]')
    f.click('#sendung-abschliessen'); f.wait_for_selector('#dlg-abschluss[open]'); f.click('#dlg-abschluss .dlg-foot [data-zu]')
    check('Abschließen ohne geänderte Eingaben speichert nichts', container(stand(I), 'P-290020')['rev'] == zu['rev'], container(stand(I), 'P-290020')['rev'])
    f.fill('#dlg-sendung [name=notiz]', 'erst beim Abschließen'); f.fill('#dlg-sendung [name=mengeKg]', '1.234,5')
    f.click('#sendung-abschliessen'); f.wait_for_selector('#dlg-abschluss[open]')
    shot(f, os.path.join(SH, 'containerimport-abschluss-1280.png'))
    f.click('#dlg-abschluss button[type=submit]'); f.wait_for_selector('#dlg-abschluss', state='hidden')
    f.wait_for_selector('#sendung-oeffnen')
    c = container(stand(I), 'P-290020')
    check('Bewertung abgeschlossen: Notiz und Menge aus dem Fenster sind mitgespeichert', bool(c['abschluss']) and c['notiz'] == 'erst beim Abschließen' and c['mengeKg'] == 1234.5
          and f.input_value('#dlg-sendung [name=notiz]') == 'erst beim Abschließen', (c['notiz'], c['mengeKg']))
    f.click('#sendung-druck')
    heute = '.'.join(reversed(stand(I)['heute'].split('-')))
    check('Druck einer abgeschlossenen Bewertung: Farmer mit Nummern, Bericht und den Portalen der Gegenprüfung', all(t in f.text_content('#ci-druck') for t in ('Estancia Dos', 'F-0002 / PY-2002', 'einreichbar', f'Global Nature Watch · {heute}')), f.text_content('#ci-druck')[:600])
    f.fill('#dlg-sendung [name=notiz]', 'nach dem Abschluss'); f.click('#sendung-oeffnen'); f.wait_for_selector('#dlg-abschluss[open]')
    f.fill('#dlg-abschluss [name=grund]', 'Nachtrag'); f.click('#dlg-abschluss button[type=submit]'); f.wait_for_selector('#sendung-abschliessen')
    c = container(stand(I), 'P-290020')
    check('Wieder öffnen: die geänderte Notiz ist mitgespeichert', c['abschluss'] is None and c['notiz'] == 'nach dem Abschluss', c['notiz'])
    f.fill('#dlg-sendung [name=mengeKg]', 'viel'); f.click('#sendung-abschliessen')
    f.wait_for_function("document.querySelector('#dlg-abschluss').open || document.querySelector('#ci-toast').textContent.startsWith('Menge')")
    check('Abschließen mit ungültiger Eingabe: Meldung, kein Abschluss, die Eingabe bleibt', not f.is_visible('#dlg-abschluss') and f.input_value('#dlg-sendung [name=mengeKg]') == 'viel', f.inner_text('#ci-toast'))
    f.evaluate("document.querySelector('#ci-toast').textContent = ''"); f.press('#dlg-sendung [name=mengeKg]', 'Enter')
    f.wait_for_function("document.querySelector('#ci-toast').textContent.startsWith('Menge')")
    check('Speichern abgelehnt: der Cursor bleibt im Feld', f.evaluate('document.activeElement.name') == 'mengeKg', f.evaluate('document.activeElement.outerHTML')[:200])
    f.fill('#dlg-sendung [name=mengeKg]', '1.234,5')

    # Langsame Verbindung: Was während des Speicherns im Fenster steht, ist auch gespeichert
    def angehalten(aktion, knopf, feld, text):
        """Speichern, die Anfrage anhalten, sofort in ein anderes Feld tippen, weiterlaufen lassen → (angehaltene Anfrage, dort gezeigter Text)"""
        halten = []
        f.route(f'**/api/?action={aktion}', lambda x: halten.append(x))
        with f.expect_request(f'**/api/?action={aktion}'):
            f.click(knopf)
        f.locator(feld).scroll_into_view_if_needed(); k = f.locator(feld).bounding_box()
        f.mouse.click(k['x'] + 20, k['y'] + 10); f.keyboard.type(text)
        return halten[0], f.input_value(feld)

    def weiter(aktion, x):
        with f.expect_response(lambda y: y.request == x.request):
            x.continue_()
        f.unroute(f'**/api/?action={aktion}')
        f.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")

    f.fill('#dlg-sendung [name=ware]', 'Rump')
    x, gezeigt = angehalten('containerimport_eudr_sendung_save', '#dlg-sendung .dlg-foot button[type=submit]', '#dlg-sendung [name=notiz]', ' Ankunft Dienstag')
    weiter('containerimport_eudr_sendung_save', x); f.wait_for_selector('#sendung-abschliessen')
    c = container(stand(I), 'P-290020')
    check('Container: während des Speicherns getippt – nichts erscheint, was nicht gespeichert ist', c['ware'] == 'Rump' and c['notiz'] == gezeigt == f.input_value('#dlg-sendung [name=notiz]'), (gezeigt, c['notiz'], f.input_value('#dlg-sendung [name=notiz]')))
    reiter(f, 'farmer'); f.fill('#nummern-text', 'N-1\nN-2')
    f.evaluate("document.querySelector('#ci-toast').textContent = ''"); f.click('#dlg-sendung .dlg-foot button[type=submit]')
    f.wait_for_function("document.querySelector('#ci-toast').textContent.startsWith('Container gespeichert')")
    check('Farmer-Nummern eingefügt, aber nicht geprüft: Speichern lässt sie stehen und sagt, dass sie fehlen', f.input_value('#nummern-text') == 'N-1\nN-2' and 'Farmer-Nummern fehlen noch' in f.inner_text('#ci-toast')
          and container(stand(I), 'P-290020')['offeneNummern'] == [], (f.input_value('#nummern-text'), f.inner_text('#ci-toast')[:40], container(stand(I), 'P-290020')['offeneNummern']))
    shot(f, os.path.join(SH, 'containerimport-nummern-offen-1280.png'))
    f.fill('#nummern-text', ''); reiter(f, 'daten')
    f.fill('#dlg-sendung [name=ware]', 'Hüfte')
    x, _ = angehalten('containerimport_eudr_sendung_save', '#dlg-sendung .dlg-foot button[type=submit]', '#dlg-sendung [name=notiz]', '')
    f.click('#dlg-sendung .dlg-head [data-zu]'); f.wait_for_selector('#dlg-sendung', state='hidden')
    f.click('#ci-sendungen tr:has-text("P-290010")'); f.wait_for_selector('#dlg-sendung[open]'); f.fill('#dlg-sendung [name=notiz]', 'der nächste Container')
    weiter('containerimport_eudr_sendung_save', x)
    check('Container geschlossen und den nächsten geöffnet, bevor gespeichert war: der nächste bleibt offen, der erste ist gespeichert', f.input_value('#dlg-sendung [name=partie]') == 'P-290010'
          and f.input_value('#dlg-sendung [name=notiz]') == 'der nächste Container' and container(stand(I), 'P-290020')['ware'] == 'Hüfte', (f.input_value('#dlg-sendung [name=partie]'), f.input_value('#dlg-sendung [name=notiz]')))
    f.click('#dlg-sendung .dlg-head [data-zu]'); f.wait_for_selector('#dlg-sendung', state='hidden')
    f.click('#ci-neu'); farmer_oeffnen(); f.fill('#dlg-betrieb [name=region]', 'Alto Chaco')
    x, gezeigt = angehalten('containerimport_eudr_betriebe_save', '#dlg-betrieb button[type=submit]', '#dlg-betrieb [name=notiz]', ' noch mehr')
    weiter('containerimport_eudr_betriebe_save', x)
    check('Farmer: während des Speicherns getippt – nichts erscheint, was nicht gespeichert ist', farmer_ui()['region'] == 'Alto Chaco' and farmer_ui()['notiz'] == gezeigt == f.input_value('#dlg-betrieb [name=notiz]'),
          (gezeigt, farmer_ui()['notiz'], f.input_value('#dlg-betrieb [name=notiz]')))
    f.context.close()

    le = seite(br, 'lea', errs, fremd)
    le.click('#ci-sendungen tr:has-text("P-290001")'); le.wait_for_selector('#dlg-sendung[open]'); reiter(le, 'farmer')
    check('nur ansehen: Gesamtprüfung sichtbar, kein Feld zum Einfügen von Nummern', 'Gesamtprüfung' in le.inner_text('#dlg-sendung') and le.locator('#nummern-text').count() == 0)
    le.context.close()

    m = seite(br, 'ina', errs, fremd, {'width': 390, 'height': 844}, 'dark')
    check('Handy 390 px: Containerliste ohne waagerechtes Scrollen', m.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
    m.click('#ci-sendungen tr:has-text("P-290001")'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'farmer')
    m.fill('#nummern-text', 'C-4\nNEU-10'); m.click('#nummern-pruefen'); m.wait_for_selector('#nummern-vorschau li')
    check('Handy 390 px: Fenster „Container“ ohne waagerechtes Scrollen', m.evaluate("document.querySelector('#dlg-sendung form').scrollWidth <= document.querySelector('#dlg-sendung form').clientWidth"))
    shot(m, os.path.join(SH, 'containerimport-farmer-container-390-dunkel.png'))
    m.click('#dlg-sendung [data-zu]')
    m.click('[data-sicht="betriebe"]'); m.wait_for_selector('#ci-betriebe')
    check('Handy 390 px: Gesamtübersicht ohne waagerechtes Scrollen', m.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
    shot(m, os.path.join(SH, 'containerimport-farmer-uebersicht-390-dunkel.png'))
    m.context.close()
    br.close()

check('keine JavaScript-Fehler', not errs, errs)
ende()
