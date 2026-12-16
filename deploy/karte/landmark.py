#!/usr/bin/env python3
"""LandMark-Daten (Land indigener Völker und lokaler Gemeinschaften, landmarkmap.org, CC BY 4.0) für den Abgleich der
Farmer im Container-Import: Umrisse und Orte aus den Paketen von LandMark → SQLite-Datei.

Läuft auf dem Server in einem Container (deploy/landmark-laden.sh) mit pyshp; die Anwendung liest die Datei nur
(app/api/module/containerimport/landmark.php). Beim Abgleich geht nichts an fremde Dienste.

  python3 landmark.py ziel.sqlite paket.zip [paket.zip …]   # Pakete von LandMark (Shapefiles; entpackt mit unzip, das
                                                            # auch Deflate64 kann – Pythons zipfile kann es nicht)
  python3 landmark.py --json ziel.sqlite eintraege.geojson  # Testdaten (WGS84, Eigenschaften wie in LandMark), ohne pyshp

Behalten werden nur die Länder in LAENDER (EUDR_LAENDER des Container-Imports ohne die Länder mit hohem Risiko). Die
Shapefiles liegen in Web-Mercator (EPSG:3857) oder in Grad (WGS84); anderes bricht ab. Ebene „indikativ“: Hinweisgebiete
(Paket „Indicative Areas“, Feld layer = Indicative) – ihre Grenzen sind ungefähr; sonst „iplc“ (eingezeichnete Flächen).

Format (Tabelle info, format = 1; dazu laender und ebenen mit Daten): flaechen(id, ebene, art, land, name, identitaet, anerkannt, doku, status, kategorie,
quelle, lm, minx, miny, maxx, maxy, ringe). Koordinaten als ganze Zahlen (Grad × 1000000, etwa 0,1 m). ringe: Zahl der
Ringe (uint32), je Ring Zahl der Punkte (uint32) und die Punkte (int32 Länge, int32 Breite), alles little-endian.
art = punkt: ein Ring mit einem Punkt (Orte ohne Umriss). Löcher bleiben eigene Ringe – der Abgleich zählt gerade/ungerade.
"""
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import time
import zipfile

FORMAT = 1
FAKTOR = 1000000
LAENDER = {'PRY', 'ARG', 'BRA', 'BOL', 'URY', 'COL', 'ECU', 'PER', 'MEX', 'NZL'}
R_MERCATOR = 6378137.0
TEILE = re.compile(r'^[A-Za-z0-9_./ -]+\.(shp|shx|dbf|prj|cpg)$', re.I)
ENDUNGEN = ('.shp', '.shx', '.dbf', '.prj', '.cpg')
FELDER = (('name', 'name'), ('identitaet', 'identity'), ('anerkannt', 'form_rec'), ('doku', 'doc_status'),
          ('status', 'stat_note'), ('kategorie', 'category'), ('lm', 'landmark_i'))


def text(v, n=200):
    return str(v or '').strip()[:n]


class Ziel:
    def __init__(self, arbeit):
        if os.path.exists(arbeit):
            os.remove(arbeit)
        self.db = sqlite3.connect(arbeit)
        self.db.executescript('''
            PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;
            CREATE TABLE info(schluessel TEXT PRIMARY KEY, wert TEXT);
            CREATE TABLE flaechen(id INTEGER PRIMARY KEY, ebene TEXT NOT NULL, art TEXT NOT NULL, land TEXT NOT NULL,
                name TEXT, identitaet TEXT, anerkannt TEXT, doku TEXT, status TEXT, kategorie TEXT, quelle TEXT, lm TEXT,
                minx INTEGER NOT NULL, miny INTEGER NOT NULL, maxx INTEGER NOT NULL, maxy INTEGER NOT NULL, ringe BLOB NOT NULL);''')
        self.puffer = []
        self.versionen = set()

    def aufnehmen(self, rec, ebene, art, ringe_grad):
        """rec: Eigenschaften wie in LandMark; ringe_grad: Liste von Ringen [(Länge, Breite), …] in Grad."""
        ringe = []
        for ring in ringe_grad:
            r = []
            for x, y in ring:
                p = (round(x * FAKTOR), round(y * FAKTOR))
                if not r or r[-1] != p:
                    r.append(p)
            if art == 'flaeche':
                if len(r) >= 3 and r[0] != r[-1]:
                    r.append(r[0])
                if len(r) < 4:
                    continue
            ringe.append(r)
        if not ringe:
            return
        xs = [p[0] for r in ringe for p in r]
        ys = [p[1] for r in ringe for p in r]
        blob = bytearray(struct.pack('<I', len(ringe)))
        for r in ringe:
            blob += struct.pack('<I', len(r)) + struct.pack(f'<{2 * len(r)}i', *(c for p in r for c in p))
        werte = {k: text(rec.get(f)) for k, f in FELDER}
        quelle = text(rec.get('data_src_s')) or text(rec.get('data_src'))
        self.puffer.append((ebene, art, text(rec.get('iso_code'), 3), werte['name'], werte['identitaet'], werte['anerkannt'],
                            werte['doku'], werte['status'], werte['kategorie'], quelle, werte['lm'],
                            min(xs), min(ys), max(xs), max(ys), bytes(blob)))
        if len(self.puffer) >= 2000:
            self.schreiben()

    def schreiben(self):
        self.db.executemany('''INSERT INTO flaechen(ebene, art, land, name, identitaet, anerkannt, doku, status, kategorie,
                               quelle, lm, minx, miny, maxx, maxy, ringe) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', self.puffer)
        self.puffer = []

    def fertig(self, ziel, quellen):
        self.schreiben()
        db = self.db
        db.execute('CREATE INDEX flaechen_rahmen ON flaechen(minx, maxx)')
        n = dict(db.execute('SELECT art, count(*) FROM flaechen GROUP BY art').fetchall())
        laender = ','.join(r[0] for r in db.execute('SELECT DISTINCT land FROM flaechen ORDER BY land'))
        ebenen = ','.join(r[0] for r in db.execute('SELECT DISTINCT ebene FROM flaechen ORDER BY ebene'))
        db.executemany('INSERT INTO info VALUES (?, ?)', [
            ('format', str(FORMAT)), ('quelle', ', '.join(quellen)), ('version', ', '.join(sorted(self.versionen)) or 'unbekannt'),
            ('flaechen', str(n.get('flaeche', 0))), ('punkte', str(n.get('punkt', 0))), ('laender', laender), ('ebenen', ebenen),
            ('erzeugt', time.strftime('%Y-%m-%d', time.gmtime()))])
        db.commit()
        if os.path.exists(ziel):
            os.remove(ziel)
        db.execute('VACUUM INTO ?', (ziel,))
        db.close()
        return n.get('flaeche', 0), n.get('punkt', 0)


def umrechner(prj):
    """Koordinatensystem aus der .prj-Datei: Funktion (x, y) → (Länge, Breite) in Grad."""
    if re.search(r'Web_Mercator|Pseudo[-_ ]Mercator|Mercator_Auxiliary_Sphere', prj, re.I):
        return lambda x, y: (math.degrees(x / R_MERCATOR), math.degrees(2 * math.atan(math.exp(y / R_MERCATOR)) - math.pi / 2))
    if prj.lstrip().upper().startswith('GEOGCS') and 'WGS' in prj.upper():
        return lambda x, y: (x, y)
    raise SystemExit('Unbekanntes Koordinatensystem in der .prj-Datei – Umwandlung abgebrochen.')


def aus_shapefile(basis, z):
    import shapefile   # pyshp – nur hier nötig (Container auf dem Server; Tests mit --json brauchen es nicht)
    with open(basis + '.prj', encoding='utf-8', errors='replace') as f:
        nach_grad = umrechner(f.read())
    r = shapefile.Reader(basis, encoding='utf-8', encodingErrors='replace')
    n = 0
    for i, rec in enumerate(r.iterRecords(deleted_as_None=True)):   # gelöschte Sätze als None: sonst verrutscht die Zuordnung zu shape(i)
        if rec is None:
            continue
        rec = rec.as_dict()
        if text(rec.get('iso_code'), 3) not in LAENDER:
            continue
        s = r.shape(i)
        if not s.points:
            continue
        ebene = 'indikativ' if text(rec.get('layer')).lower() == 'indicative' else 'iplc'
        if s.shapeType in (shapefile.POINT, shapefile.POINTZ, shapefile.POINTM, shapefile.MULTIPOINT, shapefile.MULTIPOINTZ):
            for p in s.points:
                z.aufnehmen(rec, ebene, 'punkt', [[nach_grad(p[0], p[1])]])
        elif s.shapeType in (shapefile.POLYGON, shapefile.POLYGONZ, shapefile.POLYGONM):
            grenzen = list(s.parts) + [len(s.points)]
            z.aufnehmen(rec, ebene, 'flaeche', [[nach_grad(p[0], p[1]) for p in s.points[a:b]] for a, b in zip(grenzen, grenzen[1:])])
        else:
            continue
        n += 1
    return n


def aus_zip(paket, arbeit, z):
    """Shapefiles eines Pakets entpacken (flach, nur bekannte Endungen) und einlesen."""
    alle = [m for m in zipfile.ZipFile(paket).namelist() if m.lower().endswith(ENDUNGEN)]
    namen = [m for m in alle if TEILE.match(m) and '..' not in m]
    if len(namen) != len(alle):   # nie still übergehen: fehlende Teile fielen sonst erst im Abgleich auf
        raise SystemExit(f'{os.path.basename(paket)}: unerwartete Dateinamen ({", ".join(sorted(set(alle) - set(namen)))[:200]}) – Umwandlung abgebrochen.')
    if len({os.path.basename(m).lower() for m in namen}) != len(namen):
        raise SystemExit(f'{os.path.basename(paket)}: ein Dateiname kommt in zwei Ordnern vor – Umwandlung abgebrochen.')
    basen = sorted({os.path.splitext(os.path.basename(m))[0] for m in namen if m.lower().endswith('.shp')})
    if not basen:
        raise SystemExit(f'{os.path.basename(paket)}: keine Shapefiles gefunden – Umwandlung abgebrochen.')
    n = 0
    for basis in basen:
        teile = [m for m in namen if os.path.splitext(os.path.basename(m))[0] == basis]
        if {os.path.splitext(m)[1].lower() for m in teile} < {'.shp', '.shx', '.dbf', '.prj'}:
            raise SystemExit(f'{basis}: unvollständiges Shapefile im Paket – Umwandlung abgebrochen.')
        os.makedirs(arbeit, exist_ok=True)
        subprocess.run(['unzip', '-o', '-q', '-j', paket, *teile, '-d', arbeit], check=True)
        z.versionen.update(re.findall(r'v\d{6}', basis))
        k = aus_shapefile(os.path.join(arbeit, basis), z)
        print(f'  {basis}: {k} Einträge', file=sys.stderr, flush=True)
        n += k
        for m in teile:
            p = os.path.join(arbeit, os.path.basename(m))
            if os.path.exists(p):
                os.remove(p)
    return n


def aus_json(quelle, z):
    """Testdaten: GeoJSON-FeatureCollection in Grad; properties wie in LandMark (iso_code, name, layer, …)."""
    with open(quelle, encoding='utf-8') as f:
        for ft in json.load(f)['features']:
            g, rec = ft['geometry'], ft['properties']
            ebene = 'indikativ' if text(rec.get('layer')).lower() == 'indicative' else 'iplc'
            if rec.get('iso_code') not in LAENDER:
                continue
            if g['type'] == 'Point':
                z.aufnehmen(rec, ebene, 'punkt', [[tuple(g['coordinates'][:2])]])
            else:
                polygone = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
                z.aufnehmen(rec, ebene, 'flaeche', [[tuple(p[:2]) for p in ring] for poly in polygone for ring in poly])
    z.versionen.add('test')


def main(argv):
    json_modus = argv[:1] == ['--json']
    if json_modus:
        argv = argv[1:]
    if len(argv) < 2 or (json_modus and len(argv) != 2):
        print(__doc__, file=sys.stderr)
        return 2
    ziel, quellen = argv[0], argv[1:]
    z = Ziel(ziel + '.arbeit')
    arbeit = ziel + '.entpackt'
    try:
        if json_modus:
            aus_json(quellen[0], z)
        else:
            for q in quellen:
                aus_zip(q, arbeit, z)
        n_fl, n_pt = z.fertig(ziel, [os.path.basename(q) for q in quellen])
    finally:
        if os.path.exists(ziel + '.arbeit'):
            os.remove(ziel + '.arbeit')
        shutil.rmtree(arbeit, ignore_errors=True)
    print(f'{n_fl} Flächen und {n_pt} Orte ohne Umriss → {ziel}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
