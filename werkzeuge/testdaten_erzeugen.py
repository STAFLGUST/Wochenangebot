"""Erzeugt Preise, Mengen und Termine der Testdaten unter tests/fixtures frei erfunden – ohne jeden Bezug zu echten Werten (GR-007).

    python3 werkzeuge/testdaten_erzeugen.py [--ordner tests/fixtures]

Das Skript liest von den vorhandenen Testdateien nur den Aufbau (Artikel, Bezeichnung, Gruppen, Zellen) und überschreibt alle Werte:
- Verkaufspreise: aus Artikelnummer und Woche, nie aus dem bisherigen Preis. Je Woche ändern sich einige Preise.
- Bestand: Anzahl der Partien, Status, Ankunft, MHD, Kolli, kg, EK-Preis, Partie- und Gruppennummern aus Artikelnummer und
  laufender Nummer der Partie, nie aus der bisherigen Zeile.
Gleiche Eingabe ergibt gleiche Dateien. Neue Testdateien aus echten Vorlagen nie mit veränderten echten Werten anlegen,
sondern mit Platzhaltern (etwa Preis 1) und dann dieses Skript laufen lassen.
Danach nötig: Referenzen des Angebotsdrucks (tests/e2e/druck_fingerabdruck.py) und Übungen (werkzeuge/lernen.py aufzeichnen).
Benötigt: openpyxl, xlrd==2.0.1, xlwt==1.3.0
"""
import argparse, datetime, glob, hashlib, json, os, re

GUARD = "<?php http_response_code(404); exit; ?>\n"
STICHTAG = datetime.date(2026, 10, 16)   # Datum der Bestandsliste
ALT, SEED_WOCHE = 36, 43                 # Woche von „Angebotsliste alt.xlsx“ und des Datenstands data-seed


# Feste Partien für Artikel, an denen Tests einzelne Zeilen prüfen: (Status, Ankunft, MHD, Kolli, kg, EK-Preis)
FEST = {
    10601: [('eingelagert', '2026-10-05', '2026-11-20', 10, 180.0, 11.5), ('eingelagert', '2026-10-12', '2026-11-27', 15, 270.5, 11.9)],
    10022: [('eingelagert', '2026-10-01', '2026-11-10', 12, 216.0, 7.5), ('eingelagert', '2026-10-08', '2026-11-17', 6, 105.5, 7.8),
            ('eingelagert', '2026-10-14', '2026-11-24', 20, 360.25, 8.1), ('erfasst', '2026-10-20', None, 8, 150.0, 12.5)],
}


def h(*teile):
    return int(hashlib.sha256('|'.join(['erfunden', *map(str, teile)]).encode()).hexdigest()[:12], 16)


def preis(artikel, woche):
    """Erfundener Verkaufspreis in €/kg, auf 5 Cent: Grundpreis 4 bis 36 €, ab der ältesten Woche einzelne Änderungen."""
    p = 400 + 5 * (h('preis', artikel) % 640)
    for w in range(ALT + 1, woche + 1):
        if h('aendern', artikel, w) % 8 == 0:
            p += 5 * (h('um', artikel, w) % 21 - 10)
    return p / 100


def flugpreis(artikel, woche):
    return round(preis(artikel, woche) + 2 + 5 * (h('flug', artikel) % 40) / 100, 2)


def schluessel(code, name):
    return str(int(code)) if code else re.sub(r'\s+', ' ', str(name or '')).strip()


def angebot_xlsx(pfad):
    import openpyxl   # erst hier: preis() und abweichungen() kommen ohne Zusatzpakete aus (CI)
    m = re.search(r'KW (\d+)', os.path.basename(pfad))
    woche = int(m.group(1)) if m else ALT
    wb = openpyxl.load_workbook(pfad)
    zahl = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for ws in wb.worksheets:
        for zeile in ws.iter_rows():
            art, preise = None, []
            def setzen():   # zwei Preise je Artikel: erst Flugware, dann Schiffsware
                for i, c in enumerate(preise):
                    neu = flugpreis(art, woche) if len(preise) == 2 and i == 0 else preis(art, woche)
                    c.value = f'{neu:.2f}'.replace('.', ',') if isinstance(c.value, str) else neu
            for i, c in enumerate(zeile):
                if zahl(c.value) and c.value >= 1000:
                    setzen(); art, preise = schluessel(c.value, None), []
                elif (zahl(c.value) and c.data_type != 'f') or (isinstance(c.value, str) and re.fullmatch(r'\d+,\d\d', c.value.strip())):
                    if art is None or i - max((x.column for x in preise), default=i) > 2:   # Artikel ohne Nummer: nach der Bezeichnung
                        setzen(); preise = []
                        art = schluessel(None, next((x.value for x in reversed(zeile[:i]) if isinstance(x.value, str)), c.coordinate))
                    preise.append(c)
            setzen()
    p = wb.properties
    p.creator = p.lastModifiedBy = 'Testdaten'
    p.title = p.subject = p.description = p.keywords = p.lastPrinted = None
    p.created = p.modified = datetime.datetime(2026, 1, 1)
    wb.save(pfad)


def preisfelder(pfad):
    """Liest einen Datenstand: (Dokument, [(Preisfeld, erfundener Wert)])."""
    roh = open(pfad, encoding='utf-8').read()
    d = json.loads(roh[roh.index('\n') + 1:])
    return d, [(p, wert(schluessel(i.get('code'), i.get('name')), SEED_WOCHE)) for i in d['items']
               for p, wert in [(i['price'], preis)] + [(a, flugpreis) for a in i.get('altPrices') or []] if p.get('status') == 'value']


def abweichungen(pfad):
    """Anzahl der Preise eines Datenstands, die nicht aus diesem Skript stammen (0 = alles erfunden)."""
    return sum(p['value'] != soll for p, soll in preisfelder(pfad)[1])


def datenstand(pfad):
    d, felder = preisfelder(pfad)
    for p, soll in felder:
        p['value'], p['raw'] = soll, str(soll)
    with open(pfad, 'w', encoding='utf-8') as fh:
        fh.write(GUARD + json.dumps(d, ensure_ascii=False, separators=(',', ':')))


def tag(d):
    return float(f'{d.day}{d.month:02d}{d.year}')


def partie(code, name, n):
    """Eine erfundene Partie: {Spalte: Wert} (Aufbau der Bestandsliste siehe bestand_xls)."""
    z = lambda was, bis: h('partie', code, n, was) % bis
    etikett = not isinstance(code, float)
    status = 'verkauft' if z('status', 400) == 0 else 'erfasst' if z('status', 4) == 1 and not etikett else 'eingelagert'
    ankunft = STICHTAG + datetime.timedelta(days=z('ankunft', 45) + 1 if status == 'erfasst' else -z('ankunft', 40))
    gefroren = 'gefr' in str(name).lower()
    kg = round((z('kg', 40000) + 500) / 100 * (4 if z('gross', 9) == 0 else 1), 3)
    if z('minus', 120) == 0:   # Korrekturbuchung
        kg = -round(kg / 10, 3)
    w = {1: code, 4: name, 8: float(100 + h('vk', str(code)[:3]) % 900), 9: status, 18: float(max(1, round(abs(kg) / 18))), 21: kg}
    if etikett:
        return w
    if code in FEST:
        status, an, mhd, kolli, kg, ek = FEST[code][n]
        w |= {9: status, 12: tag(datetime.date.fromisoformat(an)), 18: float(kolli), 21: kg, 22: ek}
        w[6] = float(100 + h('ek', str(code)[:3]) % 900)
        return w | ({16: tag(datetime.date.fromisoformat(mhd))} if mhd else {})
    w[6] = float(100 + h('ek', str(code)[:3]) % 900)
    w[22] = round(3 + z('ekpreis', 3700) / 100, 2)
    if z('ohne', 25):
        w[12] = tag(ankunft)
    if z('mhd', 10) < (3 if status == 'erfasst' else 8):
        w[16] = tag(ankunft + datetime.timedelta(days=(300 + z('frist', 400)) if gefroren else 20 + z('frist', 70)))
    return w


def bestand_xls(pfad):
    """WinAB-Partieliste: Spalten 1 Art.-Nr., 4 Bezeichnung, 6 EK-Gruppe, 8 VK-Gruppe, 9 Status, 12 Ankunft, 14 Partie, 16 MHD,
    18 Kolli, 21 netto kg, 22 EK-Preis. Zeilen 0 bis 3 sind der Kopf."""
    import xlrd, xlwt
    sh = xlrd.open_workbook(pfad, logfile=open(os.devnull, 'w')).sheet_by_index(0)
    artikel = {}
    for r in range(4, sh.nrows):
        if sh.cell_value(r, 1) != '':
            artikel.setdefault(sh.cell_value(r, 1), sh.cell_value(r, 4))
    out = xlwt.Workbook(encoding='utf-8')
    ws = out.add_sheet('Sheet 1')
    for r in range(4):
        for c in range(sh.ncols):
            if sh.cell_value(r, c) != '':
                ws.write(r, c, sh.cell_value(r, c))
    r = 4
    for code, name in artikel.items():
        for n in range(len(FEST[code]) if code in FEST else 1 + h('partien', code) % 5):
            for c, v in partie(code, name, n).items():
                ws.write(r, c, v)
            ws.write(r, 14, float(500000 + r))
            r += 1
            if r == 55:   # Seitenfuß mitten in der Liste, wie im Ausdruck der Warenwirtschaft
                ws.write(r, 0, '(Gedruckt durch:  Testnutzer)'); ws.write(r, 24, 'Seite:  1')
                r += 1
    ws.write(r, 0, f'Sätze Gesamt:   {r - 5}')
    ws.write(r + 1, 0, f'Sätze Gedruckt: {len(artikel)}')
    out.save(pfad)


def ddmmyyyy(v):
    if v in ('', None):
        return None
    s = str(int(v)).zfill(8)
    return f'{s[4:]}-{s[2:4]}-{s[:2]}'


def referenz(pfad):
    """Referenzauswertung (unabhängig von der App): je Artikel Summe kg der eingelagerten Zeilen,
    frühestes MHD und kg am frühesten MHD."""
    import xlrd
    sh = xlrd.open_workbook(pfad, logfile=open(os.devnull, 'w')).sheet_by_index(0)
    arts = {}
    for r in range(3, sh.nrows):
        code = sh.cell_value(r, 1)
        if not isinstance(code, float):
            continue
        a = arts.setdefault(str(int(code)).zfill(5), {'name': sh.cell_value(r, 4), 'rows': []})
        if sh.cell_value(r, 9) == 'eingelagert':
            a['rows'].append((sh.cell_value(r, 21) or 0, ddmmyyyy(sh.cell_value(r, 16))))
    res = []
    for c, a in arts.items():
        kg = round(sum(k for k, _ in a['rows']), 6)
        if kg <= 0:      # App zeigt nur positiven Bestand
            continue
        mhd = min((d for k, d in a['rows'] if d and k > 0), default=None)   # wie die App: nur Partien mit Menge über 0
        res.append([c, a['name'], kg, mhd, round(sum(k for k, d in a['rows'] if d == mhd and k > 0), 6) if mhd else None])
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ordner', default='tests/fixtures')
    o = ap.parse_args().ordner
    for f in sorted(glob.glob(f'{o}/angebote/*.xlsx')):
        angebot_xlsx(f)
    for name in ('data-seed', 'data-seed-clean'):
        datenstand(f'{o}/{name}/angebot.php')
    bestand_xls(f'{o}/bestand/bestand.xls')
    with open(f'{o}/bestand/master_stock.json', 'w', encoding='utf-8') as fh:
        json.dump(referenz(f'{o}/bestand/bestand.xls'), fh, ensure_ascii=False)
    print('Testdaten erfunden in', o)


if __name__ == '__main__':
    main()
