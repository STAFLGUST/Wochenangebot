#!/usr/bin/env python3
"""LandMark-Abgleich im Container-Import: Aufbau (deploy/karte/landmark.py) und Abgleich (app/api/module/containerimport/landmark.php).

Prüft: Aufbau aus Testdaten (--json) und aus Shapefile-Paketen in Web-Mercator (braucht pyshp, wie im Container auf dem
Server), Länderfilter, Abbruch bei unbekanntem Koordinatensystem oder unvollständigem Paket, die Probe-Datei von
deploy/landmark-laden.sh; im Abgleich Überschneidung, Grenzlage (Ort ohne Umriss, Hinweisgebiet, näher als 1 km), Fläche
im Loch eines Eintrags, Eintrag ganz in der Farm, Farm als Punkt, Abstand in Metern, ohne Daten und mit fremdem Format.
Alle Flächen sind erfunden (tests/fixtures/karte/landmark.geojson, GR-007).

  python3 tests/unit/test_landmark.py                # prüfen
  python3 tests/unit/test_landmark.py --probe-neu    # tests/fixtures/karte/landmark-probe.zip neu schreiben (braucht pyshp)
"""
import json
import math
import os
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
UMWANDLER = os.path.join(REPO, 'deploy', 'karte', 'landmark.py')
FIX = os.path.join(REPO, 'tests', 'fixtures', 'karte')
PROBE = os.path.join(FIX, 'landmark-probe.zip')
MERCATOR = ('PROJCS["WGS_1984_Web_Mercator_Auxiliary_Sphere",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
            'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Mercator_Auxiliary_Sphere"],PARAMETER["False_Easting",0.0],'
            'PARAMETER["False_Northing",0.0],PARAMETER["Central_Meridian",0.0],PARAMETER["Standard_Parallel_1",0.0],PARAMETER["Auxiliary_Sphere_Type",0.0],UNIT["Meter",1.0]]')
FELDER = ['identity', 'name', 'form_rec', 'doc_status', 'stat_note', 'country', 'category', 'data_src_s', 'layer', 'iso_code', 'landmark_i']
PASS = FAIL = 0


def check(name, ok, info=''):
    global PASS, FAIL
    if ok:
        PASS += 1; print('PASS', name)
    else:
        FAIL += 1; print('FAIL', name, info)


def bauen(ziel, *quellen, json_modus=False):
    r = subprocess.run([sys.executable, '-I', UMWANDLER, *(['--json'] if json_modus else []), ziel, *quellen], capture_output=True, text=True)
    return r.returncode, r.stderr


def info(db):
    with sqlite3.connect(db) as d:
        return dict(d.execute('SELECT schluessel, wert FROM info')), {r[0]: r[1:] for r in d.execute('SELECT lm, minx, miny, maxx, maxy, ebene, art, land FROM flaechen')}


def merc(lon, lat):
    return lon * math.pi / 180 * 6378137.0, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * 6378137.0


def paket(ziel, prj=MERCATOR, ohne=(), geloescht=None, name='LandMark_Test'):
    """Testdaten als Shapefile-Paket wie bei LandMark: Flächen und Orte getrennt, Web-Mercator, im Unterordner shp/.
    geloescht: Nummer eines Flächensatzes, der in der .dbf als gelöscht markiert wird."""
    import shapefile
    with open(os.path.join(FIX, 'landmark.geojson'), encoding='utf-8') as f:
        features = json.load(f)['features']
    with tempfile.TemporaryDirectory() as t:
        for art, typ in (('poly', shapefile.POLYGON), ('point', shapefile.POINT)):
            basis = os.path.join(t, f'{name}_{art}_public_v209912')
            w = shapefile.Writer(basis, shapeType=typ, encoding='utf-8')
            for n in FELDER:
                w.field(n, 'C', 254)
            for ft in features:
                g = ft['geometry']
                if (g['type'] == 'Point') != (art == 'point'):
                    continue
                if art == 'point':
                    w.point(*merc(*g['coordinates']))
                else:
                    polygone = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
                    w.poly([[list(merc(*p)) for p in ring] for poly in polygone for ring in poly])
                w.record(*[ft['properties'].get(n, '') for n in FELDER])
            w.close()
            if geloescht is not None and art == 'poly':
                with open(basis + '.dbf', 'r+b') as f:
                    kopf = f.read(12)
                    f.seek(int.from_bytes(kopf[8:10], 'little') + geloescht * int.from_bytes(kopf[10:12], 'little'))
                    f.write(b'*')
            with open(basis + '.prj', 'w') as f:
                f.write(prj)
        with zipfile.ZipFile(ziel, 'w', zipfile.ZIP_DEFLATED) as z:
            for name in sorted(os.listdir(t)):
                if not name.endswith(ohne):
                    z.write(os.path.join(t, name), 'shp/' + name)


def abgleich(db, *farmen):
    """farmen: GeoJSON-Geometrie (Paraguay) oder {'g': Geometrie, 'land', 'name', 'lage', 'budget', 'flaeche'}"""
    env = {**os.environ, 'WA_LANDMARK': db}
    eingabe = [f if 'g' in f else {'g': f} for f in farmen]
    r = subprocess.run(['php', os.path.join(REPO, 'tests', 'unit', 'landmark.php')], input=json.dumps({'farmen': eingabe}), capture_output=True, text=True, env=env, check=True)
    return json.loads(r.stdout)


def mehrfach(*geometrien):
    return {'type': 'MultiPolygon', 'coordinates': [g['coordinates'] for g in geometrien]}


def quadrat(x, y, km=1.0):
    """Quadrat mit Nordwestecke x/y und Kantenlänge km (Länge nach der Breite umgerechnet)."""
    dx, dy = km / (111.32 * math.cos(math.radians(y))), km / 110.574
    return {'type': 'Polygon', 'coordinates': [[[x, y], [x + dx, y], [x + dx, y - dy], [x, y - dy], [x, y]]]}


def namen(a):
    return [(t['name'], t['abstandM']) for t in a['treffer']]


try:
    import shapefile  # noqa: F401
    PYSHP = True
except ImportError:
    PYSHP = False

if sys.argv[1:] == ['--probe-neu']:
    paket(PROBE)
    print('geschrieben:', PROBE)
    sys.exit(0)

with tempfile.TemporaryDirectory() as t:
    db = os.path.join(t, 'landmark.sqlite')
    code, aus = bauen(db, os.path.join(FIX, 'landmark.geojson'), json_modus=True)
    i, e = info(db)
    check('Aufbau aus Testdaten: Flächen und Orte gezählt, Format 1, Länder und Ebenen vermerkt', code == 0 and i['format'] == '1' and i['flaechen'] == '4' and i['punkte'] == '1'
          and i['ebenen'] == 'indikativ,iplc', (code, aus, i))
    check('nur Länder der Herkunft (Deutschland nicht)', 'TEST5' not in e and i['laender'] == 'PRY', e.keys())
    check('Ebenen: Hinweisgebiet „indikativ“, sonst „iplc“; Orte als „punkt“', e['TEST4'][4] == 'indikativ' and e['TEST1'][4] == 'iplc' and e['TEST3'][5] == 'punkt', e)
    check('Rahmen in Grad × 1000000', e['TEST1'][:4] == (-58005000, -24005000, -57995000, -23995000), e['TEST1'])

    if PYSHP:
        z = os.path.join(t, 'paket.zip'); paket(z)
        db2 = os.path.join(t, 'aus-paket.sqlite')
        code, aus = bauen(db2, z)
        i2, e2 = info(db2)
        abw = max(abs(a - b) for k in e for a, b in zip(e[k][:4], e2[k][:4]))
        check('Aufbau aus Shapefile-Paket (Web-Mercator, Unterordner): gleiche Einträge, Koordinaten auf 1 Einheit (0,1 m) gleich',
              code == 0 and set(e2) == set(e) and abw <= 1 and i2['version'] == 'v209912', (code, aus, abw, i2))
        z = os.path.join(t, 'fremd.zip'); paket(z, prj='PROJCS["SIRGAS_2000_UTM_Zone_21S"]')
        code, aus = bauen(os.path.join(t, 'x.sqlite'), z)
        check('unbekanntes Koordinatensystem: Abbruch', code != 0 and 'Koordinatensystem' in aus and not os.path.exists(os.path.join(t, 'x.sqlite')), aus)
        z = os.path.join(t, 'halb.zip'); paket(z, ohne=('.dbf',))
        code, aus = bauen(os.path.join(t, 'x.sqlite'), z)
        check('Paket ohne .dbf: Abbruch', code != 0 and 'unvollständig' in aus, aus)
        z = os.path.join(t, 'geloescht.zip'); paket(z, geloescht=0)
        code, aus = bauen(os.path.join(t, 'g.sqlite'), z)
        e3 = info(os.path.join(t, 'g.sqlite'))[1]
        check('gelöschter Satz in der .dbf: übersprungen, Umrisse und Merkmale bleiben einander zugeordnet', code == 0 and 'TEST1' not in e3
              and all(abs(a - b) <= 1 for k in ('TEST2', 'TEST4', 'TEST6') for a, b in zip(e3[k][:4], e[k][:4])), (code, aus, e3))
        z = os.path.join(t, 'name.zip'); paket(z, name='LandMark_Tést')
        code, aus = bauen(os.path.join(t, 'x.sqlite'), z)
        check('Datei mit unerwartetem Namen im Paket: Abbruch statt still übergangen', code != 0 and 'unerwartete Dateinamen' in aus, aus)
        code, aus = bauen(os.path.join(t, 'probe.sqlite'), PROBE)
        check('Probe-Datei von deploy/landmark-laden.sh lässt sich umwandeln', code == 0 and info(os.path.join(t, 'probe.sqlite'))[0]['flaechen'] == '4', aus)
        check('nach dem Umwandeln nichts Entpacktes übrig', not [n for n in os.listdir(t) if n.endswith(('.entpackt', '.arbeit'))], os.listdir(t))
    else:
        print('HINWEIS ohne pyshp: Aufbau aus Shapefile-Paketen nicht geprüft (CI: venv mit deploy/karte/landmark-requirements.txt)')

    r = abgleich(db,
                 quadrat(-58.0, -24.0),                                     # 0 überschneidet Tierra Ejemplo Uno
                 quadrat(-58.20, -24.0),                                    # 1 nächste Fläche rund 3 km westlich
                 quadrat(-58.40, -24.0),                                    # 2 Ort ohne Umriss rund 0,5 km östlich
                 quadrat(-58.60, -24.0),                                    # 3 im Hinweisgebiet
                 quadrat(-58.805, -23.9955),                                # 4 im Loch von Tierra Con Hueco
                 quadrat(-58.02, -23.98, 4.0),                              # 5 Tierra Ejemplo Uno ganz in der Farm
                 {'type': 'Point', 'coordinates': [-58.0, -24.0]},          # 6 Farm als Punkt in einer Fläche
                 {'type': 'Point', 'coordinates': [-50.0, -20.0]})          # 7 weit weg von allem
    a = r['abgleich']
    check('Stand der Daten', r['stand'] and r['stand']['flaechen'] == 4 and r['stand']['punkte'] == 1 and r['stand']['datenstand'] == 'test', r['stand'])
    check('Überschneidung mit eingezeichneter Fläche: Vorschlag „Befund“, Text nennt sie mit Beschreibung',
          a[0]['vorschlag'] == 'befund' and namen(a[0])[0] == ('Tierra Ejemplo Uno', 0)
          and 'Überschneidung mit Tierra Ejemplo Uno (indigenes Land, staatlich anerkannt, dokumentiert, Tierra Indígena, Quelle TESTQUELLE)' in a[0]['text'], a[0])
    check('fremdes Land zählt nie mit', all(n != 'Anderes Land' for x in a for n, _ in namen(x)))
    m = dict(namen(a[1])).get('Tierra Ejemplo Dos', -1)
    check('nichts näher als 1 km: Vorschlag „ohne Befund“, nächste Fläche mit Abstand (rund 3 km)', a[1]['vorschlag'] == 'ohne_befund' and 2950 <= m <= 3150
          and 'nächste: Tierra Ejemplo Dos' in a[1]['text'] and '3,1 km' in a[1]['text'], (m, a[1]))
    m = dict(namen(a[2])).get('Comunidad Ejemplo', -1)
    check('Ort ohne Umriss näher als 1 km: kein Vorschlag (Grenzlage)', a[2]['vorschlag'] is None and 450 <= m <= 560 and 'Grenzlage' in a[2]['text'], (m, a[2]))
    check('im Hinweisgebiet: kein Vorschlag, als Überschneidung genannt', a[3]['vorschlag'] is None and ('Pueblo Ejemplo', 0) in namen(a[3])
          and 'Hinweisgebiet' in a[3]['treffer'][0]['beschreibung'] and 'Indicative' not in a[3]['text'], a[3])
    m = dict(namen(a[4])).get('Tierra Con Hueco', -1)
    check('Farm im Loch eines Eintrags: keine Überschneidung, Abstand zum Rand des Lochs', a[4]['vorschlag'] is None and 450 <= m <= 600, (m, a[4]))
    check('Eintrag ganz innerhalb der Farm: Überschneidung', a[5]['vorschlag'] == 'befund' and ('Tierra Ejemplo Uno', 0) in namen(a[5]), a[5])
    check('Farm als Punkt in einer Fläche: Überschneidung', a[6]['vorschlag'] == 'befund' and ('Tierra Ejemplo Uno', 0) in namen(a[6]), a[6])
    check('weit weg von allem: „ohne Befund“ ohne Treffer', a[7]['vorschlag'] == 'ohne_befund' and a[7]['treffer'] == [] and 'keine Fläche und kein Ort näher als 1,0 km.' in a[7]['text'], a[7])
    check('Texte höchstens 500 Zeichen (Bemerkung der Gegenprüfung)', all(len(x['text']) <= 500 for x in a))

    gross, klein = quadrat(-58.03, -23.97, 8.0), quadrat(-58.02, -23.98, 5.0)
    r = abgleich(db,
                 mehrfach(quadrat(-58.03, -23.97, 6.0), quadrat(-58.03, -23.97, 6.0)),   # 0 dieselbe Teilfläche doppelt um Tierra Ejemplo Uno
                 mehrfach(gross, klein),                                                    # 1 Koppel innerhalb der Gesamtfläche
                 mehrfach(quadrat(-58.40, -23.99, 3.0), quadrat(-58.40, -23.99, 3.0)),      # 2 Ort ohne Umriss in doppelter Fläche
                 {'g': quadrat(-56.0, -32.0), 'land': 'UY', 'name': 'Uruguay'},             # 3 Land ohne LandMark-Daten
                 {'g': quadrat(-50.0, -20.0), 'lage': False},                               # 4 Lage passt nicht zum Land
                 {'g': quadrat(-58.26, -23.98, 30.0), 'budget': 7},                         # 5 Befund gefunden, dann Rechenschritte aufgebraucht
                 {'g': quadrat(-58.20, -24.0), 'budget': 0},                                # 6 sofort aufgebraucht
                 {'type': 'Polygon', 'coordinates': [[]]})                                  # 7 Fläche ohne Punkte
    a = r['abgleich']
    check('überlappende Teilflächen der Farm heben sich nicht auf: Befund', a[0]['vorschlag'] == 'befund' and a[1]['vorschlag'] == 'befund', (a[0]['treffer'], a[1]['treffer']))
    check('Ort ohne Umriss in doppelter Teilfläche: innerhalb (Grenzlage), nie „ohne Befund“', a[2]['vorschlag'] is None and ('Comunidad Ejemplo', 0) in namen(a[2]), a[2])
    check('Land ohne LandMark-Daten (Uruguay): kein „ohne Befund“, Grund genannt', a[3]['vorschlag'] is None and a[3]['grund'] == 'keine_daten'
          and 'Für Uruguay liegen keine LandMark-Daten vor' in a[3]['text'], a[3])
    check('Lage passt nicht zum Land (vertauschte Länge/Breite): kein Vorschlag', a[4]['vorschlag'] is None and a[4]['grund'] == 'lage', a[4])
    check('Rechenschritte aufgebraucht nach einem Befund: Befund bleibt, als unvollständig markiert', a[5]['vorschlag'] == 'befund' and a[5]['unvollstaendig'] is True
          and len(namen(a[5])) == 1 and namen(a[5])[0][1] == 0, a[5])
    check('Rechenschritte sofort aufgebraucht: kein Vorschlag, Grund „unvollständig“', a[6]['vorschlag'] is None and a[6]['grund'] == 'unvollstaendig' and a[6]['unvollstaendig'] is True, a[6])
    check('Fläche ohne Punkte: kein Fehler, kein Vorschlag', a[7]['vorschlag'] is None and a[7]['grund'] == 'leer', a[7])

    # Farmer nur als Punkt erfasst: Sein Betrieb reicht um den Radius der angegebenen Fläche weiter (5000 ha = rund 4 km)
    ort = {'type': 'Point', 'coordinates': [-58.20, -24.0]}                                # nächste Fläche rund 3 km westlich
    a = abgleich(db, ort, {'g': ort, 'flaeche': 100}, {'g': ort, 'flaeche': 5000}, {'g': quadrat(-58.20, -24.0), 'flaeche': 5000},
                 {'g': {'type': 'Point', 'coordinates': [-50.0, -20.0]}, 'flaeche': 100000})['abgleich']
    check('Punkt ohne Fläche oder mit 100 ha, nächste Fläche 3 km weit: „ohne Befund“, der Text nennt den geprüften Abstand',
          [x['vorschlag'] for x in a[:2]] == ['ohne_befund'] * 2 and 'näher als 1,0 km' in a[0]['text'] and 'näher als 1,6 km' in a[1]['text'], a[:2])
    check('Punkt mit 5000 ha, nächste Fläche 3 km weit: kein „ohne Befund“, Grund genannt', a[2]['vorschlag'] is None and a[2]['grund'] == 'grenzlage'
          and 'näher als 5,0 km; der Farmer ist nur als Punkt mit 5.000 ha erfasst' in a[2]['grundText'] and 'Tierra Ejemplo Dos' in a[2]['text'], a[2])
    check('Mit Umriss zählt der Umriss, nicht die angegebene Fläche', a[3]['vorschlag'] == 'ohne_befund' and 'näher als 1,0 km' in a[3]['text'], a[3])
    check('Punkt mit einer Fläche, die über den Suchumkreis hinausreicht: kein „ohne Befund“, auch ohne Treffer', a[4]['vorschlag'] is None and a[4]['grund'] == 'grenzlage' and a[4]['treffer'] == [], a[4])

    r = abgleich(os.path.join(t, 'fehlt.sqlite'), quadrat(-58.0, -24.0))
    check('ohne Daten: kein Stand, kein Vorschlag, kein Text', r['stand'] is None and r['abgleich'][0]['stand'] is None and r['abgleich'][0]['vorschlag'] is None and r['abgleich'][0]['text'] == '', r)
    fremd = os.path.join(t, 'fremd.sqlite')
    with sqlite3.connect(fremd) as d:
        d.execute('CREATE TABLE info(schluessel TEXT PRIMARY KEY, wert TEXT)'); d.execute("INSERT INTO info VALUES ('format', '2')")
    check('fremdes Format: wie ohne Daten', abgleich(fremd, quadrat(-58.0, -24.0))['stand'] is None)

    # Datenstand: Hinweis „neue Fassung laden“ erst nach mehr als 12 Monaten; Namen ohne Monat (Testdaten) nie
    env = {**os.environ, 'WA_LANDMARK': fremd}
    paare = [['v202606', '2027-06-30'], ['v202606', '2027-07-01'], ['v202612', '2026-12-16'], ['test', '2040-01-01'], ['v2026', '2040-01-01']]
    r = json.loads(subprocess.run(['php', os.path.join(REPO, 'tests', 'unit', 'landmark.php')], input=json.dumps({'alt': paare}), capture_output=True, text=True, env=env, check=True).stdout)
    check('Datenstand 06/2026: im Juni 2027 noch aktuell, ab Juli 2027 alt; andere Fassungsnamen nie alt', r['alt'] == [False, True, False, False, False], r['alt'])

print(f'\n{PASS} bestanden, {FAIL} fehlgeschlagen')
sys.exit(1 if FAIL else 0)
