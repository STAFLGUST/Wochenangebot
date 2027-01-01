"""REWE (Modul rewe, Oberfläche rewe.intern unter /module/rewe/) – Vordisposition Dry Aged für REWE-Märkte.

Geprüft: Register (fertig und produktiv unter rewe.dashboard-stafl.de, Kachel verfügbar, ohne Testfreigabe erreichbar); Rechte serverseitig (GR-103):
ohne Anmeldung, ohne REWE-Recht, nur ansehen, bearbeiten (nur eigene Märkte, fremde wie nicht vorhanden), alle Listen, verwalten,
Wochenabschluss (Recht oder Team des Moduls); ohne CSRF, GET auf schreibende Aktion; Grundwerte (Direktbelieferung mit Bestellschluss
Freitag früh, Artikel Roastbeef/Filetkopf/Vac. Set); Lieferwege und Artikel (Pflichtfelder, doppelt, nicht entfernbar, WinAB-Nummer);
Märkte (anlegen nur verwalten, Pflichtfelder, Kd.-Nr. eindeutig, Name/Anschrift aus dem Kundenstamm der Verwaltung, Stammfelder nur
verwalten, Stand 409, Ansprechpartner, Kaufbereitschaft und Dauerauftrag mit Verlauf); Wochenabfrage (Standard = nächste Lieferwoche,
eigene Liste, gruppiert Zentrallager vor Direkt, alle Listen nur mit Recht/Team, ruhende Märkte als eigene Liste); Antworten
(Fehlerfälle, Mengen je Artikel, Stand 409, zurücknehmen, höchstens zwölf Wochen voraus, Schnappschuss von Lieferweg und
Zuständigkeit); Daueraufträge (fällig nach Rhythmus und ab-KW, Pause, übernehmen nur ohne Antwort, mit Filetkopf; seit 12.11.2026 Rhythmus 6/8,
Pause von–bis, Enddatum, Rechte, automatisch zum Bestellschluss – idempotent, nie über eine ausdrückliche Antwort, Schnappschuss, nicht in
älteren Wochen, Export bestellt spätestens, Excel-Spalte „Dauerauftrag“); Zuweisung und
Lieferweg ab KW (frühere Wochen unverändert, Verlauf mit Namen); Notizen und Wiedervorlagen; Wochenabschluss (Einzelaufträge je Markt,
Summen je Lieferweg und Mitarbeiter, offene Märkte, Artikel ohne Nummer, Nachträge nach dem Export, in WinAB erfasst) und Excel
(Blätter, Kopf, Auftragsnummern, Texte bleiben Text, Protokoll); Datenpaket (Rechte, Fehler je Markt, Vorschau schreibt nichts, nur in
leeres Modul oder mit „ersetzen“, Listen den Mitarbeitern zugeordnet, Verlauf über mehrere Jahre); Oberfläche (Meine Woche mit Antwort
per Klick und Mengen, „Rückgängig“ und Zurücksetzen, Bestellungen zugeklappt, Verlauf mit Vorbestellungen, Marktkarte mit Hinweis und Notizen, Reiter
Daueraufträge (Liste mit Wochenleiste, Pop-up aus Reiter, Marktkarte, Marktakte und Woche – Klick daneben schließt nicht –,
Marktsuche beim Anlegen, Pause von–bis, Ende, Filter, beenden; automatische Bestellung als erledigt, Kachel als Filter), Marktakte mit Notiz, Zuweisung, Wochenabschluss mit Excel, Einstellungen mit Datenpaket; 1280 und 390 px, hell
und dunkel, kein waagerechtes Scrollen, keine JavaScript-Fehler). Nur erfundene Testdaten.
"""
import datetime
import io
import json
import os
import re

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
HIER = os.path.dirname(os.path.abspath(__file__))
PAKET = json.load(open(os.path.join(HIER, '..', 'fixtures', 'rewe', 'datenpaket.json'), encoding='utf-8'))
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i else ''))


def kw_von(d):
    j, w, _ = d.isocalendar(); return f'{j}-{w:02d}'


def kw_plus(kw, n):
    return kw_von(datetime.date.fromisocalendar(int(kw[:4]), int(kw[5:]), 1) + datetime.timedelta(weeks=n))


def feiertag(d):
    """Gesetzlicher Feiertag in Hamburg (Ostersonntag nach Gauß, unabhängig von der Berechnung im Modul HR)"""
    a, b, c = d.year % 19, d.year % 4, d.year % 7   # gilt 1900–2099
    e = (19 * a + 24) % 30; f = (2 * b + 4 * c + 6 * e + 5) % 7
    n = 22 + e + f
    if n == 57 or (n == 56 and e == 28 and a > 10):
        n -= 7
    ostern = datetime.date(d.year, 3, 1) + datetime.timedelta(days=n - 1)
    return (d - ostern).days in (-2, 1, 39, 50) or (d.month, d.day) in ((1, 1), (5, 1), (10, 3), (10, 31), (12, 25), (12, 26))


def schlusstag(kw):
    """Tag des Bestellschlusses: Freitag der Vorwoche, an einem Feiertag der letzte Arbeitstag davor"""
    d = datetime.date.fromisocalendar(int(kw[:4]), int(kw[5:]), 1) - datetime.timedelta(days=3)
    while feiertag(d):
        d -= datetime.timedelta(days=1)
    return d


HEUTE = datetime.date.today()
ABSCHLUSS = max(k for k in (kw_plus(kw_von(HEUTE), i) for i in range(-1, 3)) if schlusstag(k) <= HEUTE)   # Woche des zuletzt erreichten Bestellschlusses
ABFRAGE = kw_plus(ABSCHLUSS, 1)
kw_text = f'KW {int(ABFRAGE[5:])}/{ABFRAGE[:4]}'

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
NUTZER = (('lena', 'Lena Leitung', 'editor', 'Leitung-Konto-11', {'grant': ['rewe.verwalten', 'rewe.exportieren']}),
          ('mark', 'Mark Markt', 'editor', 'Laden-Konto-22', {'grant': ['rewe.bearbeiten']}),
          ('evi', 'Evi Eins', 'editor', 'Eins-Konto-33', {'grant': ['rewe.bearbeiten']}),
          ('lea', 'Lea Lesen', 'viewer', 'Leserin-Konto-44', {'grant': ['rewe.sehen']}),
          ('sabi', 'Sabi Summe', 'editor', 'Summe-Konto-55', {'grant': ['rewe.bearbeiten']}),
          ('otto', 'Otto Ohne', 'editor', 'Ohne-Konto-66', {}),
          ('nina', 'Nina Neu', 'editor', 'Nicht-Konto-77', {'grant': ['rewe.bearbeiten']}),
          ('pia', 'Pia Plus', 'editor', 'Plus-Konto-88', {}),                          # ohne REWE-Recht, wird im Modul ergänzt
          ('udo', 'Udo Ohnezugang', 'editor', 'Zugang-Konto-99', {'deny': ['rewe.zugang']}),   # ohne Modulzugang
          ('vera', 'Vera Verbot', 'editor', 'Verbot-Konto-98', {'deny': ['rewe.sehen']}))      # „REWE ansehen“ verboten
for u, n, r, p, extra in NUTZER:
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
K = {}
for i, (u, _, _, p, _) in enumerate(NUTZER):
    K[u] = Client(f'198.51.100.{10 + i}'); K[u].call('login', {'username': u, 'password': p})
LE, M, E, L, SA, O, NI, PI, N = K['lena'], K['mark'], K['evi'], K['lea'], K['sabi'], K['otto'], K['nina'], K['pia'], Client('198.51.100.30')

# ── Register und Freigabe ──
mod = {m['id']: m for m in A.call('module_status')[1]['module']}['rewe']
ob = mod['oberflaechen'][0]
check('Register: REWE fertig und produktiv (Auftrag des Inhabers 30.10.2026), Adresse rewe.dashboard-stafl.de/module/rewe/',
      ob['entwicklung'] == 'fertig' and ob['freigabe'] == 'produktiv' and ob['adresse'] == 'https://rewe.dashboard-stafl.de/module/rewe/', ob)
check('Kachel: verfügbar, Ziel rewe.intern', mod['kachel']['status'] == 'verfuegbar' and mod['kachel']['zugang'] is True and mod['kachel']['ziel'] == 'rewe.intern', mod['kachel'])
check('produktiv ohne Testfreigabe: Administrator und Mitarbeiter mit REWE-Recht erreichen das Modul', A.call('rewe_start')[0] == 200 and NI.call('rewe_start')[0] == 200)

# ── Rechte ──
check('ohne Anmeldung: kein Zugang (401/404)', N.call('rewe_start')[0] in (401, 404))
check('ohne REWE-Recht (nur Modulzugang der Rolle): 403', O.call('rewe_start')[0] == 403)
st, d = L.call('rewe_start')
check('Ansehen: Start ok, keine weiteren Rechte, keine Mitarbeiterliste', st == 200 and d['rechte'] == {'bearbeiten': False, 'alle': False, 'verwalten': False, 'exportieren': False}
      and d['personen'] == [], d.get('rechte'))
check('Kalenderwochen: Abfrage = Woche nach dem nächsten Bestellschluss, Abschluss = Woche davor', d['abfrage'] == ABFRAGE and d['abschlussKw'] == ABSCHLUSS, (d['abfrage'], d['abschlussKw']))
check('Grundwerte: nur Direktbelieferung (Bestellschluss Freitag früh der Vorwoche), Artikel Roastbeef, Filetkopf, Vac. Set (Stück)',
      [(x['id'], x['art'], x['bestellschluss']) for x in d['lieferwege']] == [('direkt', 'direkt', 'Freitag früh der Vorwoche')]
      and [x['id'] for x in d['artikel']] == ['rb', 'fk', 'set'] and all(x['einheit'] == 'Stück' and x['nr'] == '' for x in d['artikel']), d['lieferwege'])
check('Bearbeiten: nur bearbeiten', M.call('rewe_start')[1]['rechte'] == {'bearbeiten': True, 'alle': False, 'verwalten': False, 'exportieren': False})
st, d = LE.call('rewe_start')
check('Verwalten + Wochenabschluss: alle Rechte, Mitarbeiter mit „REWE ansehen“ (ohne Otto)', d['rechte'] == {'bearbeiten': True, 'alle': True, 'verwalten': True, 'exportieren': True}
      and {p['name'] for p in d['personen']} >= {'Mark Markt', 'Evi Eins', 'Lea Lesen'} and 'Otto Ohne' not in {p['name'] for p in d['personen']} and d['leer'] is True, d)

# ── Lieferwege und Artikel ──
check('Stammdaten nur mit „verwalten“ (Bearbeiten 403)', M.call('rewe_stamm_save', {'lieferwege': [{'name': 'X', 'art': 'lager'}]})[0] == 403)
LW = [{'id': 'direkt', 'name': 'Direktbelieferung', 'art': 'direkt', 'bestellschluss': 'Freitag früh der Vorwoche', 'aktiv': True},
      {'name': 'Zentrallager Nord', 'art': 'lager'}, {'name': 'Zentrallager Süd', 'art': 'lager', 'bestellschluss': 'Donnerstag 12 Uhr'}]
for name, b in (('ohne Name', {'lieferwege': [LW[0], {'name': '', 'art': 'lager'}]}), ('Name doppelt', {'lieferwege': [LW[0], LW[1], {'name': 'zentrallager nord', 'art': 'lager'}]}),
                ('Art unbekannt', {'lieferwege': [LW[0], {'name': 'A', 'art': 'rakete'}]}), ('Direkt entfernt', {'lieferwege': [LW[1]]}),
                ('Artikelnummer mit Leerzeichen', {'artikel': [{'id': 'rb', 'name': 'Roastbeef Dry Aged', 'nr': '10 01'}, {'id': 'fk', 'name': 'Filetkopf'}, {'id': 'set', 'name': 'Vac. Set'}]}),
                ('kein Artikel aktiv', {'artikel': [{'id': 'rb', 'name': 'R', 'aktiv': False}, {'id': 'fk', 'name': 'F', 'aktiv': False}, {'id': 'set', 'name': 'S', 'aktiv': False}]})):
    st, r = LE.call('rewe_stamm_save', b)
    check(f'Stammdaten: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = LE.call('rewe_stamm_save', {'lieferwege': LW, 'artikel': [{'id': 'rb', 'name': 'Roastbeef Dry Aged', 'einheit': 'Stück', 'nr': '10001'},
                                                                    {'id': 'fk', 'name': 'Filetkopf', 'einheit': 'Stück'}, {'id': 'set', 'name': 'Vac. Set', 'einheit': 'Stück'}]})
lw = {x['name']: x['id'] for x in r.get('lieferwege', [])}
check('Lieferwege und Artikel gespeichert (neue Kennungen, Bestellschluss Standard, WinAB-Nummer)', st == 200 and len(lw) == 3
      and r['lieferwege'][1]['bestellschluss'] == 'Freitag früh der Vorwoche' and r['lieferwege'][2]['bestellschluss'] == 'Donnerstag 12 Uhr' and r['artikel'][0]['nr'] == '10001', r)
NORD, SUED = lw['Zentrallager Nord'], lw['Zentrallager Süd']

# ── Filetkopf extra (Inhaber 12.11.2026: bei jedem Roastbeef ist schon ein Filetkopf dabei – bestellte sind zusätzlich) ──
HINWEIS_FK = '1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei'
art = {a['id']: a for a in r['artikel']}
roh_art = {a['id']: a for a in json.loads(storage_raw('rewe-stamm').split('?>\n', 1)[-1])['artikel']}
check('Filetkopf extra als Vorgabe für bestehende Daten: extra und Hinweis aufgelöst, gespeichert unverändert ohne neue Felder (GR-006)',
      [(a['id'], a['extra'], a['anzeige']) for a in r['artikel']] == [('rb', False, 'Roastbeef Dry Aged'), ('fk', True, 'Filetkopf extra'), ('set', False, 'Vac. Set')]
      and art['fk']['extraHinweis'] == HINWEIS_FK and art['fk']['name'] == 'Filetkopf'
      and not any(k in a for a in roh_art.values() for k in ('extra', 'extraHinweis', 'anzeige')), (r['artikel'], roh_art))
ART = [{'id': 'rb', 'name': 'Roastbeef Dry Aged', 'einheit': 'Stück', 'nr': '10001'}, {'id': 'fk', 'name': 'Filetkopf', 'einheit': 'Stück'}, {'id': 'set', 'name': 'Vac. Set', 'einheit': 'Stück'}]
st, r = LE.call('rewe_stamm_save', {'artikel': [ART[0], {**ART[1], 'extraHinweis': 'x' * 121}, ART[2]]})
check('Filetkopf extra: Hinweis über 120 Zeichen → 422', st == 422 and '120' in r.get('error', ''), (st, r))
st, r = LE.call('rewe_stamm_save', {'artikel': [ART[0], {**ART[1], 'extra': False}, {**ART[2], 'extra': True, 'extraHinweis': 'Testhinweis'}]})
art = {a['id']: a for a in r.get('artikel', [])}
check('Merkmal extra pflegbar: Filetkopf abgewählt → „Filetkopf“, Hinweis bleibt gespeichert; Vac. Set → „Vac. Set extra“ mit eigenem Hinweis',
      st == 200 and art['fk']['extra'] is False and art['fk']['anzeige'] == 'Filetkopf' and art['set']['anzeige'] == 'Vac. Set extra'
      and art['set']['extraHinweis'] == 'Testhinweis' and LE.call('rewe_start')[1]['artikel'][2]['anzeige'] == 'Vac. Set extra', r)
st, r = LE.call('rewe_stamm_save', {'artikel': [ART[0], {**ART[1], 'name': 'Filetkopf Extra', 'extra': True}, {**ART[2], 'extra': False}]})
check('Name trägt schon „Extra“: kein doppeltes „extra“', st == 200 and r['artikel'][1]['anzeige'] == 'Filetkopf Extra', r.get('artikel'))
st, r = LE.call('rewe_stamm_save', {'artikel': [ART[0], {**ART[1], 'extra': True, 'extraHinweis': HINWEIS_FK}, ART[2]]})
art = {a['id']: a for a in r.get('artikel', [])}
check('Ohne Angabe bleibt gespeichert (ältere Oberfläche): Filetkopf wieder „Filetkopf extra“, Vac. Set ohne extra',
      st == 200 and art['fk']['anzeige'] == 'Filetkopf extra' and art['fk']['extraHinweis'] == HINWEIS_FK and art['set']['anzeige'] == 'Vac. Set'
      and LE.call('rewe_stamm_save', {'artikel': ART})[1]['artikel'][1]['anzeige'] == 'Filetkopf extra', r.get('artikel'))

# ── Kundenstamm der Verwaltung ──
rev = A.call('kunden')[1]['rev']
st, r = A.call('kunde_save', {'id': '', 'rev': rev, 'firma': 'REWE Markt GmbH', 'nr': '1799003', 'strasse': 'Stammstraße 3', 'plz': '20095', 'ort': 'Stammstadt',
                              'telefon': '040 333', 'email': 'markt3@example.org', 'active': True})
check('Kunde im Kundenstamm angelegt (WinAB-Kd.-Nr. 1799003)', st == 200, (st, r))

# ── Märkte ──
M1 = {'name': 'REWE Musterstadt', 'kdNr': '1799001', 'reweNr': '40001001', 'strasse': 'Marktplatz 1', 'plz': '20001', 'ort': 'Musterstadt', 'lieferweg': NORD, 'zustaendig': ids['mark']}
check('Markt anlegen nur mit „verwalten“ (Bearbeiten 403)', M.call('rewe_markt_save', M1)[0] == 403)
for name, b in (('ohne Ort', {'ort': ''}), ('ohne Name', {'name': ''}), ('ohne Lieferweg', {'lieferweg': ''}), ('Lieferweg unbekannt', {'lieferweg': 'lzzz'}),
                ('Kd.-Nr. mit Buchstaben', {'kdNr': '17A9'}), ('PLZ zu lang', {'plz': '123456'}), ('Kaufbereitschaft unbekannt', {'kauf': 'vielleicht'}),
                ('Zuständig unbekannt', {'zustaendig': 'uzzz'}), ('Abfragetag Sonntag', {'abfragetag': 'so'}), ('Dauerauftrag ohne Menge', {'dauer': {'rhythmus': 2, 'mengen': {}, 'ab': ABFRAGE}}),
                ('Dauerauftrag ohne ab', {'dauer': {'rhythmus': 1, 'mengen': {'rb': 1}}}), ('E-Mail des Ansprechpartners', {'ansprechpartner': [{'name': 'Frau X', 'email': 'kein-at'}]}),
                ('Ansprechpartner ohne Name', {'ansprechpartner': [{'telefon': '040 1'}]}), ('13 Ansprechpartner', {'ansprechpartner': [{'name': f'P{i}'} for i in range(13)]})):
    st, r = LE.call('rewe_markt_save', {**M1, **b})
    check(f'Markt: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = LE.call('rewe_markt_save', M1)
m1 = r.get('markt', {})
check('Markt 1 angelegt (Nord, Mark, ab Abfragewoche, nicht im Kundenstamm)', st == 200 and m1['lieferwegName'] == 'Zentrallager Nord' and m1['zustaendigName'] == 'Mark Markt'
      and m1['zustaendigHist'][0]['ab'] == ABFRAGE and m1['winab'] is False and m1['kauf'] == 'regelmaessig', r)
check('Kd.-Nr. doppelt → 422', LE.call('rewe_markt_save', {**M1, 'ort': 'Anderswo'})[0] == 422)
check('Kd.-Nr. doppelt mit führender Null (01799001 = 1799001) → 422', LE.call('rewe_markt_save', {**M1, 'kdNr': '0' + M1['kdNr'], 'ort': 'Anderswo'})[0] == 422)
st, r = LE.call('rewe_markt_save', {'kdNr': '1799002', 'name': 'REWE Evistadt', 'ort': 'Evistadt', 'strasse': 'Evi-Weg 2', 'lieferweg': SUED, 'zustaendig': ids['evi'], 'kauf': 'interessiert'})
m2 = r.get('markt', {})
check('Markt 2 angelegt (Süd, Evi, Kaufbereitschaft beim Anlegen „interessiert“)', st == 200 and m2['zustaendigName'] == 'Evi Eins' and m2['kauf'] == 'interessiert', r)
st, r = LE.call('rewe_markt_save', {'kdNr': '1799003', 'lieferweg': NORD, 'zustaendig': ids['mark']})
m3 = r.get('markt', {})
check('Markt 3 nur mit Kd.-Nr.: Name, Anschrift und Telefon aus dem Kundenstamm', st == 200 and m3['winab'] is True and m3['name'] == 'REWE Markt GmbH'
      and m3['ort'] == 'Stammstadt' and m3['strasse'] == 'Stammstraße 3' and m3['telefon'] == '040 333', r)
# Kundenstamm mit führender Null (01799003), Markt mit 1799003: dieselbe WinAB-Nummer (wie CRM und Controlling über code_key)
kd3 = next(c for c in A.call('kunden')[1]['customers'] if c['nr'] == '1799003')
assert A.call('kunde_save', {'id': kd3['id'], 'rev': A.call('kunden')[1]['rev'], 'nr': '01799003'})[0] == 200
x3 = LE.call('rewe_markt&id=' + m3['id'])[1]['markt']
check('Kd.-Nr. mit führender Null im Kundenstamm: Markt trotzdem zugeordnet (Name, Anschrift, Telefon)', x3['winab'] is True and x3['name'] == 'REWE Markt GmbH'
      and x3['ort'] == 'Stammstadt' and x3['telefone'] == ['040 333'], {k: x3.get(k) for k in ('winab', 'name', 'ort', 'telefone')})
assert A.call('kunde_save', {'id': kd3['id'], 'rev': A.call('kunden')[1]['rev'], 'nr': '1799003'})[0] == 200

# ── Vertreter folgt der REWE-Zuordnung (Inhaber 02.12.2026): Vertreter = Vertreternummer des Zuständigen der Abfragewoche, nur REWE-Gruppen ──
roh_ = lambda name: json.loads(storage_raw(name).split('?>\n', 1)[-1])   # noqa: E731
stand_ = {n: roh_(n) for n in ('rewe-maerkte', 'rewe-verlauf')}
vt_alt_, kg_alt_ = A.call('vertreter')[1], A.call('kundengruppen')[1]
assert A.call('vertreter_save', {'rev': vt_alt_['rev'], 'groups': [{'nr': '21', 'name': 'Mark Markt'}, {'nr': '22', 'name': 'Evi Eins'}]})[0] == 200
assert A.call('kundengruppen_save', {'rev': kg_alt_['rev'], 'groups': kg_alt_['groups'] + [{'nr': '98', 'name': 'REWE Direktanlieferung'}]})[0] == 200
kd3_ = lambda: next(c for c in A.call('kunden')[1]['customers'] if c['nr'] == '1799003')   # noqa: E731
vt3 = lambda: (LE.call('rewe_start')[0] == 200, kd3_().get('vertreter', ''))[1]   # noqa: E731 – Abgleich beim Start des Moduls
kd3_save = lambda **f: A.call('kunde_save', {'id': kd3_()['id'], 'rev': A.call('kunden')[1]['rev'], **f})   # noqa: E731
zuweisen_ = lambda ab, wer: LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ab, 'nutzer': wer})[0] == 200   # noqa: E731
for u_, n_, v_ in (('mark', 'Mark Markt', '21'), ('evi', 'Evi Eins', '22')):
    assert A.call('user_save', {'id': ids[u_], 'name': n_, 'role': 'editor', 'active': True, 'grant': ['rewe.bearbeiten'], 'vertreter': v_})[0] == 200
check('Kunde außerhalb der REWE-Gruppen: Vertreter bleibt, auch wenn ein Markt seine Kd.-Nr. trägt', vt3() == '')
assert kd3_save(gruppe='98')[0] == 200 and zuweisen_(ABFRAGE, ids['nina'])
check('REWE-Gruppe, Zuständige ohne Vertreternummer: Vertreter bleibt', vt3() == '')
assert zuweisen_(kw_plus(ABFRAGE, -3), ids['mark']) and zuweisen_(ABFRAGE, ids['evi'])
check('Vertreter = Zuständiger der Abfragewoche, wie im Tool angezeigt (Evi → 22, nicht der heutige Mark)', vt3() == '22'
      and LE.call('rewe_markt&id=' + m3['id'])[1]['markt']['zustaendigName'] == 'Evi Eins', kd3_().get('vertreter'))
e_ = next((e for e in A.call('log')[1]['entries'] if e.get('s') == 'Vertreter aus der REWE-Zuordnung (1 Kunde)'), {})
check('Protokoll: „Vertreter aus der REWE-Zuordnung (1 Kunde)“ mit altem und neuem Wert', any(x.get('from') == '' and x.get('to') == '22' for x in e_.get('d', [])), e_)
assert zuweisen_(kw_plus(ABFRAGE, 2), ids['mark'])
check('Zuweisung erst ab einer späteren KW: Vertreter bleibt bis dahin', vt3() == '22')
imp_ = lambda vt: A.call('kunden_import', {'rev': A.call('kunden')[1]['rev'], 'rows': [{'nr': '1799003', 'firma': 'REWE Markt GmbH', 'vertreter': vt, 'vertreter2': ''}]})   # noqa: E731
check('WinAB-Import überschreibt den Vertreter eines REWE-Marktes nicht', imp_('21')[0] == 200 and kd3_()['vertreter'] == '22')
st_, r_ = kd3_save(vertreter='21')
check('Verwaltung: Vertreter eines REWE-Marktes von Hand ändern → 422 mit Hinweis aufs REWE-Tool', st_ == 422 and 'REWE-Tool' in r_.get('error', '') and kd3_()['vertreter'] == '22', (st_, r_))
assert zuweisen_(ABFRAGE, '') and zuweisen_(kw_plus(ABFRAGE, 2), '')
check('Niemand zuständig: Vertreter bleibt, der Import setzt ihn danach wieder', vt3() == '22' and imp_('21')[0] == 200 and kd3_()['vertreter'] == '21')
# Stand vor dem Block wieder herstellen (Märkte, Verlauf, Nutzer, Kunde, Listen)
for n_, d_ in stand_.items():
    storage_write(n_, d_)
for u_, n_ in (('mark', 'Mark Markt'), ('evi', 'Evi Eins')):
    assert A.call('user_save', {'id': ids[u_], 'name': n_, 'role': 'editor', 'active': True, 'grant': ['rewe.bearbeiten'], 'vertreter': ''})[0] == 200
assert kd3_save(gruppe='', vertreter='')[0] == 200
assert A.call('kundengruppen_save', {'rev': A.call('kundengruppen')[1]['rev'], 'groups': kg_alt_['groups']})[0] == 200
assert A.call('vertreter_save', {'rev': A.call('vertreter')[1]['rev'], 'groups': vt_alt_['groups']})[0] == 200
st, r = LE.call('rewe_markt_save', {'kdNr': '1799004', 'reweNr': '040004', 'name': 'REWE Dauerdorf', 'ort': 'Dauerdorf', 'lieferweg': 'direkt', 'zustaendig': ids['mark'],
                                    'dauer': {'rhythmus': 2, 'mengen': {'rb': 1, 'fk': 1}, 'ab': ABFRAGE}, 'abfragetag': 'do',
                                    'ansprechpartner': [{'name': 'Frau Dauer', 'rolle': 'Metzgerei', 'telefon': '040 4', 'email': 'dauer@example.org'}]})
m4 = r.get('markt', {})
check('Markt 4 (Direkt) mit Dauerauftrag alle 2 Wochen 1 Roastbeef + 1 Filetkopf, Abfragetag, Ansprechpartner', st == 200 and m4['dauer'] == {'rhythmus': 2, 'mengen': {'rb': 1, 'fk': 1}, 'ab': ABFRAGE, 'pauseBis': '', 'pauseVon': '', 'bis': ''}
      and m4['ansprechpartner'][0]['email'] == 'dauer@example.org' and m4['abfragetag'] == 'do', r)

# ── Telefon in der Marktzeile (Inhaber 12.11.2026): Marktakte vor Kundenstamm, mehrere Nummern, ohne Nummer nichts ──
check('Telefon: ohne Nummer leer (Markt 1), nur Kundenstamm → dessen Nummer (Markt 3), Ansprechpartner (Markt 4)',
      m1['telefone'] == [] and m3['telefone'] == ['040 333'] and m4['telefone'] == ['040 4'], (m1['telefone'], m3['telefone'], m4['telefone']))
st, r = LE.call('rewe_markt_save', {'id': m3['id'], 'telefon': '040 3000'})
check('Telefon: Nummer der Marktakte hat Vorrang vor dem Kundenstamm (Anzeige des Stamms bleibt)', st == 200 and r['markt']['telefone'] == ['040 3000']
      and r['markt']['telefon'] == '040 333', r.get('markt', {}).get('telefone'))
st, r = LE.call('rewe_markt_save', {'id': m4['id'], 'telefon': '040 4444; 040 4'})
w4 = next(x for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m4['id'])
check('Telefon: mehrere Nummern in Reihenfolge Markt, Ansprechpartner – jede einmal; auch in der Wochenabfrage', st == 200 and r['markt']['telefone'] == ['040 4444', '040 4']
      and w4['telefone'] == ['040 4444', '040 4'], (r.get('markt', {}).get('telefone'), w4.get('telefone')))
check('Telefon nur mit Zugriff auf den Markt: fremder Markt (Evi → Markt 4) 404, ohne REWE-Recht 403',
      E.call('rewe_markt&id=' + m4['id'])[0] == 404 and O.call('rewe_woche')[0] == 403)
LE.call('rewe_markt_save', {'id': m3['id'], 'telefon': ''}); LE.call('rewe_markt_save', {'id': m4['id'], 'telefon': ''})

# ── Wochenabfrage ──
st, r = M.call('rewe_woche')
w = r.get('woche', {})
check('Woche: Standard = Abfragewoche', st == 200 and w['kw'] == ABFRAGE, (st, w.get('kw')))
gr = [(g['name'], [x['id'] for x in g['maerkte']]) for g in w.get('gruppen', [])]
check('Woche: nur eigene Märkte, Zentrallager vor Direktbelieferung', gr == [('Zentrallager Nord', sorted([m1['id'], m3['id']], key=lambda i: {m1['id']: 'Musterstadt', m3['id']: 'Stammstadt'}[i])),
                                                                              ('Direktbelieferung', [m4['id']])], gr)
x4 = w['gruppen'][1]['maerkte'][0]
check('Woche: Dauerauftrag fällig, Text, Verlauf acht Wochen, darf antworten', x4['dauerFaellig'] is True and 'Dauerauftrag alle 2 Wochen' in x4['dauerText']
      and len(x4['verlauf']) == 8 and x4['verlauf'][-1]['kw'] == kw_plus(ABFRAGE, -1) and x4['darfAntworten'] is True, x4)
check('Woche: Vorschau der drei folgenden Wochen (Vorbestellungen), Zahl der Notizen', [v['kw'] for v in x4['vorschau']] == [kw_plus(ABFRAGE, i) for i in (1, 2, 3)]
      and all(v['status'] == '' for v in x4['vorschau']) and x4['notizen'] == 0, (x4.get('vorschau'), x4.get('notizen')))
check('Woche: Evi sieht nur Markt 2', [x['id'] for g in E.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte']] == [m2['id']])
check('Woche: Lesen ohne eigene Märkte → leer', L.call('rewe_woche')[1]['woche']['gruppen'] == [])
check('andere Liste ohne „alle“ → 403', M.call('rewe_woche&wer=*')[0] == 403 and M.call('rewe_woche&wer=' + ids['evi'])[0] == 403)
st, r = LE.call('rewe_woche&wer=*')
check('Leitung: alle Listen (4 Märkte), Liste von Evi (1 Markt)', st == 200 and sum(len(g['maerkte']) for g in r['woche']['gruppen']) == 4
      and [x['id'] for g in LE.call('rewe_woche&wer=' + ids['evi'])[1]['woche']['gruppen'] for x in g['maerkte']] == [m2['id']], r)
check('Woche: ungültige KW → 422', M.call('rewe_woche&kw=2026-60')[0] == 422 and M.call('rewe_woche&kw=morgen')[0] == 422)

# ── Antworten ──
AW = {'markt': m1['id'], 'kw': ABFRAGE, 'status': 'bestellt', 'mengen': {'rb': 2}}
check('Antwort: nur ansehen → 403', L.call('rewe_antwort', AW)[0] == 403)
csrf = M.csrf; M.csrf = ''
check('Antwort ohne CSRF: 403', M.call('rewe_antwort', AW)[0] == 403)
M.csrf = csrf
check('Antwort per GET: 405', M.call('rewe_antwort')[0] == 405)
check('fremder Markt (Evi) für Mark: 404', M.call('rewe_antwort', {**AW, 'markt': m2['id']})[0] == 404)
check('unbekannter Markt: 404', M.call('rewe_antwort', {**AW, 'markt': 'mzzz'})[0] == 404)
for name, b in (('bestellt ohne Menge', {'mengen': {}}), ('Menge 0', {'mengen': {'rb': 0}}), ('negative Menge', {'mengen': {'rb': -1}}), ('Kommazahl', {'mengen': {'rb': 1.5}}),
                ('Menge 1000', {'mengen': {'rb': 1000}}), ('unbekannter Artikel', {'mengen': {'lachs': 1}}), ('Antwort unbekannt', {'status': 'vielleicht'}),
                ('KW ungültig', {'kw': '2026-54'}), ('13 Wochen voraus', {'kw': kw_plus(kw_von(HEUTE), 13)}), ('Notiz zu lang', {'notiz': 'x' * 301})):
    st, r = M.call('rewe_antwort', {**AW, **b})
    check(f'Antwort: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = M.call('rewe_antwort', {**AW, 'r': 0, 'notiz': '=SUMME(A1)'})
a1 = r.get('antwort', {})
check('Antwort bestellt (2 Roastbeef, Stand 1, Schnappschuss Lieferweg und Zuständigkeit, Name)', st == 200 and a1['status'] == 'bestellt' and a1['mengen'] == {'rb': 2}
      and a1['r'] == 1 and a1['lieferweg'] == NORD and a1['zustaendig'] == 'Mark Markt' and a1['von'] == 'Mark Markt' and a1['quelle'] == 'hand', r)
check('Antwort: veralteter Stand → 409 mit aktueller Antwort', (lambda x: x[0] == 409 and x[1]['antwort']['r'] == 1)(M.call('rewe_antwort', {**AW, 'r': 0})))
st, r = M.call('rewe_antwort', {**AW, 'status': 'kein', 'mengen': {'rb': 5}, 'r': 1})
check('Kein Bedarf: Mengen entfallen', st == 200 and r['antwort']['status'] == 'kein' and r['antwort']['mengen'] == [] or r['antwort']['mengen'] == {}, r)
st, r = M.call('rewe_antwort', {**AW, 'status': '', 'r': 2})
check('Antwort zurückgenommen (offen)', st == 200 and r['antwort'] is None, r)
st, r = M.call('rewe_antwort', {**AW, 'mengen': {'rb': 2, 'set': 1}, 'ohneBerechnung': True, 'notiz': '=SUMME(A1)'})
check('wieder bestellt: 2 Roastbeef + 1 Vac. Set, ohne Berechnung', st == 200 and r['antwort']['mengen'] == {'rb': 2, 'set': 1} and r['antwort']['ohneBerechnung'] is True, r)
check('Mark beantwortet Markt 3 (kein Bedarf) und vergangene Woche bei Markt 1', M.call('rewe_antwort', {'markt': m3['id'], 'kw': ABFRAGE, 'status': 'kein'})[0] == 200
      and M.call('rewe_antwort', {'markt': m1['id'], 'kw': kw_plus(ABFRAGE, -1), 'status': 'bestellt', 'mengen': {'rb': 1}})[0] == 200)
x1 = next(x for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m1['id'])
check('Verlauf zeigt die Vorwoche (1 bestellt)', x1['verlauf'][-1] == {'kw': kw_plus(ABFRAGE, -1), 'status': 'bestellt', 'menge': 1}, x1['verlauf'][-1])
st, r = LE.call('rewe_antwort', {'markt': m2['id'], 'kw': ABFRAGE, 'status': 'ne'})
check('Leitung (alle + bearbeiten) antwortet für Evis Markt (Vertretung), Schnappschuss Zuständig Evi', st == 200 and r['antwort']['zustaendig'] == 'Evi Eins' and r['antwort']['von'] == 'Lena Leitung', r)

# ── Daueraufträge ──
check('Dauerauftrag übernehmen: nur ansehen 403', L.call('rewe_dauer_uebernehmen', {'kw': ABFRAGE})[0] == 403)
st, r = M.call('rewe_dauer_uebernehmen', {'kw': ABFRAGE})
check('fällige Daueraufträge übernommen (1)', st == 200 and r['uebernommen'] == 1, r)
x4 = next(x for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m4['id'])
check('Dauerauftrag als Bestellung: 1 Roastbeef + 1 Filetkopf, Herkunft Dauerauftrag', x4['antwort']['mengen'] == {'rb': 1, 'fk': 1} and x4['antwort']['quelle'] == 'dauer', x4['antwort'])
check('Texte mit „Filetkopf extra“ (Dauerauftrag), gespeicherte Mengen unverändert (1 Filetkopf, nichts dazugerechnet)',
      x4['dauerText'] == 'Dauerauftrag alle 2 Wochen · 1 Roastbeef Dry Aged + 1 Filetkopf extra' and x4['dauer']['mengen'] == {'rb': 1, 'fk': 1}, (x4['dauerText'], x4['dauer']))
check('zweites Übernehmen ändert nichts (nur ohne Antwort)', M.call('rewe_dauer_uebernehmen', {'kw': ABFRAGE})[1]['uebernommen'] == 0)
x4n = next(x for g in M.call(f'rewe_woche&kw={kw_plus(ABFRAGE, 1)}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m4['id'])
check('Folgewoche: nicht fällig, nächste Lieferung in zwei Wochen', x4n['dauerFaellig'] is False and x4n['dauerNaechste'] == kw_plus(ABFRAGE, 2), x4n)
st, r = M.call('rewe_markt_save', {'id': m4['id'], 'dauer': {'rhythmus': 2, 'mengen': {'rb': 1, 'fk': 1}, 'ab': ABFRAGE, 'pauseBis': kw_plus(ABFRAGE, 2)}})
x4p = next(x for g in M.call(f'rewe_woche&kw={kw_plus(ABFRAGE, 2)}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m4['id'])
check('Pause bis zur fälligen Woche: nächste Lieferung danach im Rhythmus', st == 200 and x4p['dauerFaellig'] is False and x4p['dauerNaechste'] == kw_plus(ABFRAGE, 4), x4p.get('dauerNaechste'))
l4 = next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['id'] == m4['id'])
check('Märkteliste für den Reiter „Daueraufträge“: Dauerauftrag, nächste Lieferung (Abfragewoche), Stand, darf pflegen',
      l4['dauer']['rhythmus'] == 2 and l4['dauer']['pauseBis'] == kw_plus(ABFRAGE, 2) and l4['dauerNaechste'] == kw_plus(ABFRAGE, 4) and l4['darfPflegen'] is True and l4['rev'] >= 1, l4)
check('Märkteliste: „nur ansehen“ darf nicht pflegen', all(m['darfPflegen'] is False for m in L.call('rewe_maerkte')[1]['maerkte']))

# ── Markt pflegen ──
st, r = M.call('rewe_markt_save', {'id': m1['id'], 'rev': m1['rev'], 'kauf': 'gelegentlich', 'hinweis': 'nur gereifte Ware'})
check('Mark ändert Kaufbereitschaft und Hinweis seines Marktes', st == 200 and r['markt']['kauf'] == 'gelegentlich' and r['markt']['rev'] == m1['rev'] + 1, r)
check('veralteter Stand → 409', M.call('rewe_markt_save', {'id': m1['id'], 'rev': m1['rev'], 'kauf': 'regelmaessig'})[0] == 409)
check('Stammfelder nur mit „verwalten“ (403)', M.call('rewe_markt_save', {'id': m1['id'], 'ort': 'Woanders'})[0] == 403)
check('fremden Markt pflegen → 404', M.call('rewe_markt_save', {'id': m2['id'], 'kauf': 'ruhend'})[0] == 404)
check('Leitung ändert Stammfelder', LE.call('rewe_markt_save', {'id': m1['id'], 'strasse': 'Marktplatz 1a'})[1]['markt']['strasse'] == 'Marktplatz 1a')

# ── Notizen und Wiedervorlagen ──
NZ = {'markt': m1['id'], 'art': 'telefonat', 'text': 'Möchte ab nächster Woche wieder wöchentlich', 'wiedervorlage': HEUTE.isoformat()}
check('Notiz: nur ansehen 403', L.call('rewe_notiz_save', NZ)[0] == 403)
for name, b in (('ohne Text', {'text': ' '}), ('Art Änderung', {'art': 'system'}), ('Datum ungültig', {'wiedervorlage': '2026-02-30'}), ('Datum in drei Jahren', {'wiedervorlage': (HEUTE + datetime.timedelta(days=1100)).isoformat()})):
    st, r = M.call('rewe_notiz_save', {**NZ, **b})
    check(f'Notiz: {name} → 422', st == 422, (st, r))
st, r = M.call('rewe_notiz_save', {**NZ, 'wiedervorlage': '0027-01-15'})
check('Wiedervorlage mit zweistelligem Jahr (0027) → 422 mit verständlicher Meldung', st == 422 and 'Jahr vierstellig' in r.get('error', ''), (st, r))
check('Notiz an fremdem Markt → 404', M.call('rewe_notiz_save', {**NZ, 'markt': m2['id']})[0] == 404)
st, r = M.call('rewe_notiz_save', NZ)
n1 = r.get('notiz', {})
check('Notiz mit Wiedervorlage heute', st == 200 and n1['wv'] == HEUTE.isoformat() and n1['von'] == 'Mark Markt', r)
x1 = next(x for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m1['id'])
check('Woche zeigt die fällige Wiedervorlage', [v['id'] for v in x1['wiedervorlagen']] == [n1['id']], x1['wiedervorlagen'])
check('Woche zählt die Notizen ohne automatische Änderungen (1 Telefonat)', x1['notizen'] == 1, x1.get('notizen'))
# Vorbestellung in zwei Wochen erscheint in der Vorschau der Abfragewoche; danach wieder zurückgenommen
st, r = M.call('rewe_antwort', {'markt': m1['id'], 'kw': kw_plus(ABFRAGE, 2), 'status': 'bestellt', 'mengen': {'rb': 2}})
v1 = next(x for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m1['id'])['vorschau']
check('Vorbestellung KW+2 in der Vorschau (bestellt, 2 Stück)', st == 200 and v1[1] == {'kw': kw_plus(ABFRAGE, 2), 'status': 'bestellt', 'menge': 2, 'dauer': 0} and v1[0]['status'] == '', v1)
check('Vorbestellung zurückgenommen', M.call('rewe_antwort', {'markt': m1['id'], 'kw': kw_plus(ABFRAGE, 2), 'status': '', 'r': r['antwort']['r']})[0] == 200)
# Hinweis bis 4.000 Zeichen (vorher 1.000)
akt = M.call('rewe_markt&id=' + m1['id'])[1]['markt']
st, r = M.call('rewe_markt_save', {'id': m1['id'], 'rev': akt['rev'], 'hinweis': 'Wichtig ' * 500})
check('Hinweis mit 4.000 Zeichen gespeichert, mehrzeilig', st == 200 and len(r['markt']['hinweis']) == 3999, (st, len(r.get('markt', {}).get('hinweis', ''))))
check('Hinweis über 4.000 Zeichen → 422', M.call('rewe_markt_save', {'id': m1['id'], 'hinweis': 'x' * 4001})[0] == 422)
M.call('rewe_markt_save', {'id': m1['id'], 'hinweis': 'nur gereifte Ware\nvorher anrufen'})
st, r = M.call('rewe_notiz_save', {'id': n1['id'], 'erledigt': True})
check('Wiedervorlage erledigt (mit Namen)', st == 200 and r['notiz']['erledigt']['von'] == 'Mark Markt', r)
st, r = M.call('rewe_markt&id=' + m1['id'])
arten = [n['art'] for n in r.get('notizen', [])]
check('Marktakte: Wochen, Notizen und Änderungen (Kaufbereitschaft, Anlage) im Verlauf, Kennzahlen', st == 200 and r['wochen'][ABFRAGE]['status'] == 'bestellt'
      and 'telefonat' in arten and arten.count('system') >= 2 and any('Kaufbereitschaft: Kauft regelmäßig → Gelegentlich' in n['text'] for n in r['notizen']), r.get('notizen'))
check('Marktakte eines fremden Marktes → 404, mit „alle“ sichtbar', M.call('rewe_markt&id=' + m2['id'])[0] == 404 and LE.call('rewe_markt&id=' + m2['id'])[0] == 200)

# ── Zuweisung und Lieferweg ab KW ──
ZW = {'maerkte': [m1['id']], 'ab': kw_plus(ABFRAGE, 1), 'nutzer': ids['evi'], 'lieferweg': SUED}
check('Zuweisen nur mit „verwalten“ (403)', M.call('rewe_zuweisen', ZW)[0] == 403)
for name, b in (('ohne Märkte', {'maerkte': []}), ('KW ungültig', {'ab': 'bald'}), ('Mitarbeiter unbekannt', {'nutzer': 'uzzz'}), ('Lieferweg unbekannt', {'lieferweg': 'lzzz', 'nutzer': None}),
                ('nichts gewählt', {'nutzer': None, 'lieferweg': None})):
    body = {**ZW, **b}
    body = {k: v for k, v in body.items() if v is not None}
    st, r = LE.call('rewe_zuweisen', body)
    check(f'Zuweisen: {name} → 422', st == 422, (st, r))
st, r = LE.call('rewe_zuweisen', ZW)
check('Markt 1 ab nächster Woche zu Evi und Lager Süd', st == 200 and r['geaendert'] == 1, r)
check('Abfragewoche bleibt bei Mark (Lager Nord), Folgewoche bei Evi (Lager Süd)', m1['id'] in [x['id'] for g in M.call('rewe_woche')[1]['woche']['gruppen'] for x in g['maerkte']]
      and m1['id'] not in [x['id'] for g in M.call(f'rewe_woche&kw={kw_plus(ABFRAGE, 1)}')[1]['woche']['gruppen'] for x in g['maerkte']]
      and [(g['name'], [x['id'] for x in g['maerkte']]) for g in E.call(f'rewe_woche&kw={kw_plus(ABFRAGE, 1)}')[1]['woche']['gruppen']] == [('Zentrallager Süd', sorted([m1['id'], m2['id']], key=lambda i: {m1['id']: 'Musterstadt', m2['id']: 'Evistadt'}[i]))])
akte = LE.call('rewe_markt&id=' + m1['id'])[1]
check('Akte: Historie Zuständig und Lieferweg, Verlauf mit Namen, alte Antwort mit altem Schnappschuss', [h['name'] for h in akte['markt']['zustaendigHist']] == ['Mark Markt', 'Evi Eins']
      and [h['name'] for h in akte['markt']['lieferwegHist']] == ['Zentrallager Nord', 'Zentrallager Süd']
      and any('Zuständig Mark Markt → Evi Eins' in n['text'] and 'Lieferweg Zentrallager Nord → Zentrallager Süd' in n['text'] for n in akte['notizen']), akte['markt'])
check('dieselbe Zuweisung noch einmal ändert nichts', LE.call('rewe_zuweisen', ZW)[1]['geaendert'] == 0)

# ── Ruhende Märkte ──
check('Evi setzt Markt 2 auf ruhend', E.call('rewe_markt_save', {'id': m2['id'], 'kauf': 'ruhend'})[0] == 200)
w2 = E.call(f'rewe_woche&kw={kw_plus(ABFRAGE, 2)}')[1]['woche']
check('ruhender Markt nicht in der Abfrage, aber in der eigenen Liste „ruhend“', m2['id'] not in [x['id'] for g in w2['gruppen'] for x in g['maerkte']]
      and [x['id'] for x in w2['ruhend']] == [m2['id']] and w2['ruhend'][0]['darfPflegen'] is True, w2.get('ruhend'))
w2b = E.call('rewe_woche')[1]['woche']
check('mit Antwort in der Woche bleibt er dort in der Abfrage', m2['id'] in [x['id'] for g in w2b['gruppen'] for x in g['maerkte']] and not w2b['ruhend'])

# ── Team und Wochenabschluss ──
check('Wochenabschluss ohne Recht/Team → 403', SA.call('rewe_abschluss')[0] == 403 and M.call('rewe_abschluss')[0] == 403)
check('Team nur mit „verwalten“ (403)', M.call('rewe_team_save', {'team': {}})[0] == 403)
check('Team: unbekannter Mitarbeiter / ohne REWE-Recht → 422', LE.call('rewe_team_save', {'team': {'uzzz': {'alle': True}}})[0] == 422
      and LE.call('rewe_team_save', {'team': {ids['otto']: {'alle': True}}})[0] == 422)
st, r = LE.call('rewe_team_save', {'team': {ids['sabi']: {'export': True}, ids['lea']: {'alle': True}}})
check('Team gespeichert: Sabi Wochenabschluss, Lea alle Listen', st == 200, r)
check('Team wirkt: Sabi sieht den Abschluss, Lea alle Listen (ohne bearbeiten)', SA.call('rewe_abschluss')[0] == 200 and SA.call('rewe_start')[1]['rechte']['exportieren'] is True
      and L.call('rewe_woche&wer=*')[0] == 200 and L.call('rewe_start')[1]['rechte'] == {'bearbeiten': False, 'alle': True, 'verwalten': False, 'exportieren': False}
      and L.call('rewe_antwort', AW)[0] == 403)
pers = {p['name']: p for p in LE.call('rewe_start')[1]['personen']}
check('Mitarbeiterliste zeigt Team und Rechte getrennt', pers['Sabi Summe']['teamExport'] is True and pers['Sabi Summe']['rechtExport'] is False and pers['Lena Leitung']['rechtExport'] is True, pers.get('Sabi Summe'))
# Ein ausdrückliches Verbot am Konto geht der Team-Zuweisung vor; „Wochenabschluss“ setzt „alle Listen“ voraus (rechte.php)
sabi_ = lambda deny: A.call('user_save', {'id': ids['sabi'], 'name': 'Sabi Summe', 'role': 'editor', 'active': True, 'grant': ['rewe.bearbeiten'], 'deny': deny})[0]   # noqa: E731
lea_ = lambda deny: A.call('user_save', {'id': ids['lea'], 'name': 'Lea Lesen', 'role': 'viewer', 'active': True, 'grant': ['rewe.sehen'], 'deny': deny})[0]   # noqa: E731
pers_ = lambda n: next(p for p in LE.call('rewe_start')[1]['personen'] if p['name'] == n)   # noqa: E731
for verbot in (['rewe.exportieren'], ['rewe.alle']):
    check(f'Verbot {verbot[0]} sperrt den Wochenabschluss trotz Team (403)', sabi_(verbot) == 200 and SA.call('rewe_abschluss')[0] == 403
          and SA.call('rewe_export', {'kw': ABSCHLUSS})[0] == 403 and SA.call('rewe_start')[1]['rechte']['exportieren'] is False
          and pers_('Sabi Summe')['export'] is False and pers_('Sabi Summe')['teamExport'] is True)
check('Verbot rewe.alle sperrt „alle Listen“ trotz Team (403)', lea_(['rewe.alle']) == 200 and L.call('rewe_woche&wer=*')[0] == 403
      and L.call('rewe_start')[1]['rechte']['alle'] is False and pers_('Lea Lesen')['alle'] is False)
check('ohne Verbot wirkt das Team wieder', sabi_([]) == 200 and lea_([]) == 200 and SA.call('rewe_abschluss')[0] == 200 and L.call('rewe_woche&wer=*')[0] == 200)

st, r = SA.call(f'rewe_abschluss&kw={ABFRAGE}')
ab = r.get('abschluss', {})
pos = [(z['auftrag'], z['lieferweg'], z['kdNr'], z['artikel'], z['menge']) for z in ab.get('zeilen', [])]
check('Abschluss: Einzelaufträge je Markt, Zentrallager vor Direkt, Artikel in Reihenfolge, „Filetkopf extra“ mit der gespeicherten Menge', pos == [(1, 'Zentrallager Nord', '1799001', 'Roastbeef Dry Aged', 2), (1, 'Zentrallager Nord', '1799001', 'Vac. Set', 1),
                                                                                              (2, 'Direktbelieferung', '1799004', 'Roastbeef Dry Aged', 1), (2, 'Direktbelieferung', '1799004', 'Filetkopf extra', 1)], pos)
check('Abschluss: Summen je Lieferweg und Mitarbeiter, Artikel ohne WinAB-Nummer, ohne Kundenstamm', ab['maerkte'] == 2 and [x['name'] for x in ab['lieferwege']] == ['Zentrallager Nord', 'Direktbelieferung']
      and [(x['name'], x['maerkte']) for x in ab['personen']] == [('Mark Markt', 2)] and ab['ohneNr'] == ['Filetkopf extra', 'Vac. Set'] and ab['ohneStamm'] == 2
      and ab['zeilen'][0]['ohneBerechnung'] is True and ab['exportiert'] is None, ab)
check('Abschluss: „in WinAB erfasst“ erst nach dem Excel (422)', SA.call('rewe_erfasst', {'kw': ABFRAGE, 'erfasst': True})[0] == 422)
check('Excel: Woche ohne Bestellung (und ohne fälligen Dauerauftrag) → 422', SA.call('rewe_export', {'kw': kw_plus(ABFRAGE, 9)})[0] == 422)
st, r, roh = SA.call('rewe_export', {'kw': ABFRAGE}, raw=True)
check('Excel erstellt (200, keine JSON-Antwort)', st == 200 and not r, st)
import urllib.request  # noqa: E402  (für die Binärantwort)
req = urllib.request.Request(B + '/api/?action=rewe_export', data=json.dumps({'kw': ABFRAGE}).encode(),
                             headers={'X-Forwarded-For': SA.ip, 'Content-Type': 'application/json', 'X-CSRF-Token': SA.csrf})
antwort = SA.http.open(req)
daten = antwort.read()
check('Excel: Dateiname und Typ', 'REWE_WinAB_' + ABFRAGE.replace('-', '_KW') + '.xlsx' in antwort.headers.get('Content-Disposition', '')
      and antwort.headers.get('Content-Type', '').startswith('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'), antwort.headers.get('Content-Disposition'))
wb = load_workbook(io.BytesIO(daten))
ws = wb['WinAB-Erfassung']
kopf = [c.value for c in ws[4]]
zeilen = [[c.value for c in row] for row in ws.iter_rows(min_row=5, max_row=8)]
check('Excel: Blätter und Kopfzeile', wb.sheetnames == ['WinAB-Erfassung', 'Je Lieferweg', 'Je Mitarbeiter'] and kopf[:6] == ['Auftrag', 'Lieferweg', 'Liefer-KW', 'Kd.-Nr. (WinAB)', 'REWE-Markt-Nr.', 'Markt'], kopf)
check('Excel: vier Positionen in zwei Aufträgen, Kd.-Nr. als Zahl, WinAB-Nummer, Menge, ohne Berechnung', [z[0] for z in zeilen] == [1, 1, 2, 2] and zeilen[0][3] == 1799001
      and zeilen[0][9] == '10001' and zeilen[0][11] == 2 and zeilen[0][13] == 'ja' and zeilen[3][10] == 'Filetkopf extra' and zeilen[3][11] == 1, zeilen)
check('Excel: REWE-Markt-Nr. mit führender Null bleibt Text (040004, nicht 40004)', zeilen[2][4] == '040004' and ws.cell(row=7, column=5).data_type == 's', zeilen[2][4])
lw_kopf = [c.value for c in wb['Je Lieferweg'][3]][:6]
check('Excel: Spaltenköpfe „Je Lieferweg“ mit „Filetkopf extra“, Mengen wie gespeichert (kein enthaltener Filetkopf dazugerechnet)',
      lw_kopf == ['Lieferweg', 'Märkte', 'Roastbeef Dry Aged', 'Filetkopf extra', 'Vac. Set', None][:len(lw_kopf)]
      and [c.value for c in wb['Je Lieferweg'][5]][:5] == ['Direktbelieferung', 1, 1, 1, 0], (lw_kopf, [[c.value for c in r] for r in wb['Je Lieferweg'].iter_rows(min_row=4, max_row=6)]))
notiz = ws.cell(row=5, column=16)
check('Excel: Notiz „=SUMME(A1)“ bleibt Text (keine Formel)', notiz.value == '=SUMME(A1)' and notiz.data_type == 's', (notiz.value, notiz.data_type))
summen = {row[0].value: row[1].value for row in wb['Je Lieferweg'].iter_rows(min_row=4) if row[0].value}
check('Excel: Je Lieferweg mit Summe', summen.get('Zentrallager Nord') == 1 and summen.get('Direktbelieferung') == 1 and summen.get('Summe') == 2, summen)
ab = SA.call(f'rewe_abschluss&kw={ABFRAGE}')[1]['abschluss']
check('nach dem Export: exportiert mit Name, Zeilen und Stück', ab['exportiert']['von'] == 'Sabi Summe' and ab['exportiert']['zeilen'] == 4 and ab['exportiert']['stueck'] == 5, ab['exportiert'])
st, r = M.call('rewe_antwort', {'markt': m3['id'], 'kw': ABFRAGE, 'status': 'bestellt', 'mengen': {'rb': 1}})
check('Änderung nach dem Export ist ein Nachtrag', st == 200 and r['antwort']['nachtrag'] is True, r)
check('Abschluss zählt den Nachtrag', SA.call(f'rewe_abschluss&kw={ABFRAGE}')[1]['abschluss']['nachtraege'] == 1)
req = urllib.request.Request(B + '/api/?action=rewe_export', data=json.dumps({'kw': ABFRAGE}).encode(),
                             headers={'X-Forwarded-For': SA.ip, 'Content-Type': 'application/json', 'X-CSRF-Token': SA.csrf})
ws2 = load_workbook(io.BytesIO(SA.http.open(req).read()))['WinAB-Erfassung']
nach = [(row[3], row[16]) for row in ws2.iter_rows(min_row=5, values_only=True) if row[16] == 'ja']
ab = SA.call(f'rewe_abschluss&kw={ABFRAGE}')[1]['abschluss']
check('zweites Excel derselben Woche: Nachtrag steht drin (Spalte Nachtrag „ja“), danach keiner mehr offen, exportiert mit 5 Zeilen',
      nach == [(1799003, 'ja')] and ab['nachtraege'] == 0 and ab['exportiert']['zeilen'] == 5, (nach, ab['nachtraege'], ab['exportiert']))
st, r = SA.call('rewe_erfasst', {'kw': ABFRAGE, 'erfasst': True})
check('in WinAB erfasst (mit Name), zurücknehmbar', st == 200 and r['erfasst']['von'] == 'Sabi Summe' and SA.call('rewe_erfasst', {'kw': ABFRAGE, 'erfasst': False})[1]['erfasst'] is None, r)
prot = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Antworten, Dauerauftrag, Zuweisung, Excel, erfasst', all(t in prot for t in ('REWE: REWE Musterstadt, ' + kw_text, 'Daueraufträge für', 'Märkte ab', 'neu zugewiesen',
      'REWE: Excel für WinAB erstellt – ' + kw_text + ', 2 Einzelaufträge, 4 Positionen', 'als in WinAB erfasst markiert')), prot[:400])
check('Protokoll ohne Notizen', 'SUMME' not in prot and 'Möchte ab nächster Woche' not in prot)

# ── Daueraufträge neu (Inhaber 12.11.2026): Rhythmus 6/8, Pause von–bis, Enddatum, Rechte, automatisch zum Bestellschluss ──
# Eigene Testmärkte bei Nina (nicht bei Mark: dessen Märkte zählt die Team-Prüfung weiter unten)
def neuer_markt(ort, kd, dauer=None, **extra):
    b = {'kdNr': kd, 'name': 'REWE ' + ort, 'ort': ort, 'lieferweg': NORD, 'zustaendig': ids['nina'], 'ab': kw_plus(ABSCHLUSS, -3), **extra}
    if dauer:
        b['dauer'] = dauer
    st_, r_ = LE.call('rewe_markt_save', b)
    assert st_ == 200, r_
    return r_['markt']


def wochenmarkt(kw, mid, wer='*'):
    return next((x for g in LE.call(f'rewe_woche&kw={kw}&wer={wer}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == mid), None)


for name, d in (('Rhythmus 5', {'rhythmus': 5, 'mengen': {'rb': 1}, 'ab': ABFRAGE}),
                ('Pause „von“ ohne „bis“', {'rhythmus': 1, 'mengen': {'rb': 1}, 'ab': ABFRAGE, 'pauseVon': kw_plus(ABFRAGE, 1)}),
                ('Pause „von“ nach „bis“', {'rhythmus': 1, 'mengen': {'rb': 1}, 'ab': ABFRAGE, 'pauseVon': kw_plus(ABFRAGE, 3), 'pauseBis': kw_plus(ABFRAGE, 2)}),
                ('Ende vor der ersten Lieferung', {'rhythmus': 1, 'mengen': {'rb': 1}, 'ab': ABFRAGE, 'bis': kw_plus(ABFRAGE, -1)})):
    st, r = LE.call('rewe_markt_save', {'id': m4['id'], 'dauer': d})
    check(f'Dauerauftrag: {name} → 422', st == 422 and r.get('error'), (st, r))
takt = neuer_markt('Taktdorf', '1799011', {'rhythmus': 1, 'mengen': {'rb': 1, 'fk': 1}, 'ab': ABFRAGE, 'pauseVon': kw_plus(ABFRAGE, 1),
                                           'pauseBis': kw_plus(ABFRAGE, 2), 'bis': kw_plus(ABFRAGE, 4)})
check('Dauerauftrag mit geplanter Pause und Ende gespeichert', takt['dauer'] == {'rhythmus': 1, 'mengen': {'rb': 1, 'fk': 1}, 'ab': ABFRAGE, 'pauseBis': kw_plus(ABFRAGE, 2),
      'pauseVon': kw_plus(ABFRAGE, 1), 'bis': kw_plus(ABFRAGE, 4)}, takt['dauer'])
x = wochenmarkt(ABFRAGE, takt['id'])
check('Pause von–bis: Abfragewoche fällig, KW+1 und +2 Pause, +3 geplant (Verlauf voraus)', x['dauerFaellig'] is True and [v['dauer'] for v in x['vorschau']] == [0, 0, 2], x['vorschau'])
x1, x4, x5 = (wochenmarkt(kw_plus(ABFRAGE, i), takt['id']) for i in (1, 4, 5))
check('… in der Pause nicht fällig, nächste Lieferung nach der Pause; Enddatum: KW+4 fällig, danach keine mehr', x1['dauerFaellig'] is False
      and x1['dauerNaechste'] == kw_plus(ABFRAGE, 3) and x4['dauerFaellig'] is True and (x5 is None or (x5['dauerFaellig'] is False and x5['dauerNaechste'] == '')), (x1['dauerNaechste'], x5 and x5['dauerNaechste']))
sechs = neuer_markt('Sechsdorf', '1799012', {'rhythmus': 6, 'mengen': {'rb': 2}, 'ab': ABFRAGE})
check('Rhythmus alle 6 Wochen: Text, fällig in der Abfragewoche und nach 6 Wochen, nicht dazwischen', wochenmarkt(ABFRAGE, sechs['id'])['dauerText'].startswith('Dauerauftrag alle 6 Wochen')
      and wochenmarkt(kw_plus(ABFRAGE, 6), sechs['id'])['dauerFaellig'] is True and wochenmarkt(kw_plus(ABFRAGE, 3), sechs['id'])['dauerNaechste'] == kw_plus(ABFRAGE, 6))
st, r = LE.call('rewe_markt_save', {'id': sechs['id'], 'rev': sechs['rev'], 'dauer': {'rhythmus': 8, 'mengen': {'rb': 2}, 'ab': ABFRAGE}})
check('Rhythmus alle 8 Wochen: nächste Lieferung nach der Abfragewoche in 8 Wochen', st == 200 and r['markt']['dauer']['rhythmus'] == 8
      and wochenmarkt(kw_plus(ABFRAGE, 1), sechs['id'])['dauerNaechste'] == kw_plus(ABFRAGE, 8), r)
check('Rhythmen in rewe_start: 1–4, 6, 8 Wochen, einheitliche Begriffe', {k: v for k, v in LE.call('rewe_start')[1]['rhythmen'].items() if k != '0'}
      == {'1': 'jede Woche', '2': 'alle 2 Wochen', '3': 'alle 3 Wochen', '4': 'alle 4 Wochen', '6': 'alle 6 Wochen', '8': 'alle 8 Wochen'})
roh_m = {m_['id']: m_ for m_ in json.loads(storage_raw('rewe-maerkte').split('?>\n', 1)[-1])['liste']}
check('Speicher nur erweitert: neue Felder nur, wenn gesetzt; ältere Aufträge ohne pauseVon/bis werden mit leeren Werten gelesen',
      set(roh_m[takt['id']]['dauer']) == {'rhythmus', 'mengen', 'ab', 'pauseBis', 'pauseVon', 'bis'} and 'pauseVon' not in roh_m[m4['id']]['dauer']
      and 'bis' not in roh_m[m4['id']]['dauer'] and l4['dauer']['pauseVon'] == '' and l4['dauer']['bis'] == '', roh_m[m4['id']]['dauer'])
# Rechte wie bisher: Verkäufer nur eigene Märkte (fremde wie nicht vorhanden), Leitung alle, nur ansehen gar nicht
DA = {'rhythmus': 1, 'mengen': {'rb': 1}, 'ab': ABFRAGE}
check('Rechte: Verkäufer Dauerauftrag an fremdem Markt → 404, nur ansehen → 403', M.call('rewe_markt_save', {'id': takt['id'], 'dauer': DA})[0] == 404
      and L.call('rewe_markt_save', {'id': takt['id'], 'dauer': DA})[0] == 403)
check('Rechte: Verkäuferin am eigenen Markt (bearbeiten) ok, Leitung an jedem Markt ok', NI.call('rewe_markt_save', {'id': takt['id'], 'dauer': DA})[0] == 200
      and LE.call('rewe_markt_save', {'id': sechs['id'], 'dauer': DA})[0] == 200)

# Automatisch zum Bestellschluss (KW ≤ Abschlusswoche): nur ohne Antwort, idempotent, mit Schnappschuss
W1 = {'rhythmus': 1, 'mengen': {'rb': 2}, 'ab': kw_plus(ABSCHLUSS, -3)}
auto_m = neuer_markt('Autodorf', '1799013', W1)
anders_m = neuer_markt('Andersdorf', '1799014', {**W1, 'mengen': {'rb': 1}})
kein_m = neuer_markt('Keindorf', '1799015', W1)
ruhe_m = neuer_markt('Ruhedorf', '1799016', W1, kauf='ruhend')
check('vor dem Lesen: „Diese Woche anders“ – Andersdorf 3 Stück, Keindorf Kein Bedarf', NI.call('rewe_antwort', {'markt': anders_m['id'], 'kw': ABSCHLUSS, 'status': 'bestellt', 'mengen': {'rb': 3}})[0] == 200
      and NI.call('rewe_antwort', {'markt': kein_m['id'], 'kw': ABSCHLUSS, 'status': 'kein'})[0] == 200)
wa = {x_['id']: x_ for g in LE.call(f'rewe_woche&kw={ABSCHLUSS}&wer=*')[1]['woche']['gruppen'] for x_ in g['maerkte']}
aa = wa[auto_m['id']]['antwort']
check('nach dem Bestellschluss: fälliger Dauerauftrag automatisch bestellt (Herkunft dauer, auto, Schnappschuss Lieferweg/Zuständig)', aa and aa['status'] == 'bestellt'
      and aa['mengen'] == {'rb': 2} and aa['quelle'] == 'dauer' and aa['auto'] is True and aa['von'] == 'automatisch (Dauerauftrag)' and aa['zustaendig'] == 'Nina Neu'
      and aa['lieferweg'] == NORD and LE.call(f'rewe_woche&kw={ABSCHLUSS}')[1]['woche']['bestellschluss'] is True, aa)
check('… ausdrückliche Antworten bleiben (3 Stück, Kein Bedarf), ruhender Markt nicht automatisch', wa[anders_m['id']]['antwort']['mengen'] == {'rb': 3}
      and wa[anders_m['id']]['antwort']['auto'] is False and wa[kein_m['id']]['antwort']['status'] == 'kein' and wa[ruhe_m['id']]['antwort'] is None,
      {k: wa[v['id']]['antwort'] for k, v in (('anders', anders_m), ('kein', kein_m), ('ruhe', ruhe_m))})
st, r = SA.call(f'rewe_abschluss&kw={ABSCHLUSS}')
aa2 = wochenmarkt(ABSCHLUSS, auto_m['id'])['antwort']
check('idempotent: erneutes Lesen und Wochenabschluss schreiben nichts doppelt (gleicher Stand, gleiche Zeit)', st == 200 and aa2['r'] == aa['r'] and aa2['t'] == aa['t'])
prot = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: genau einmal „automatisch bestellt (Bestellschluss)“ für die Woche', prot.count('für ' + f'KW {int(ABSCHLUSS[5:])}/{ABSCHLUSS[:4]}' + ' automatisch bestellt (Bestellschluss)') == 1, prot[:200])
ab = r['abschluss']
check('Wochenabschluss: automatische Bestellung als „auto“, ruhender Markt als Dauerauftrag ohne Bestellung', any(z['markt'] == 'REWE Autodorf' and z['auto'] for z in ab['zeilen'])
      and ab['auto'] >= 1 and [(x_['ort'], x_['art']) for x_ in ab['dauerOffen']] == [('Ruhedorf', 'ohne')] and ab['bestellschluss'] is True, (ab['dauerOffen'], ab['auto']))
alt_w = wochenmarkt(kw_plus(ABSCHLUSS, -2), auto_m['id'])
check('ältere Wochen (vor der vorigen Abschlusswoche) bleiben, wie sie waren: keine nachträgliche Bestellung', alt_w['antwort'] is None
      and [x_['art'] for x_ in SA.call(f'rewe_abschluss&kw={kw_plus(ABSCHLUSS, -2)}')[1]['abschluss']['dauerOffen'] if x_['ort'] == 'Autodorf'] == ['ohne'], alt_w['antwort'])
LE.call('rewe_markt_save', {'id': auto_m['id'], 'dauer': {**W1, 'mengen': {'rb': 5}}})
LE.call('rewe_zuweisen', {'maerkte': [auto_m['id']], 'ab': kw_plus(ABSCHLUSS, -3), 'nutzer': ids['evi']})
aa3 = wochenmarkt(ABSCHLUSS, auto_m['id'])['antwort']
check('Schnappschuss (GR-106): spätere Änderung von Menge und Zuständigkeit ändert die abgeschlossene Woche nicht', aa3['mengen'] == {'rb': 2} and aa3['zustaendig'] == 'Nina Neu' and aa3['r'] == aa['r'], aa3)
KWO = kw_plus(ABFRAGE, 1)   # die Abfragewoche ist oben schon exportiert
offen_w = wochenmarkt(KWO, auto_m['id'])
check('vor dem Bestellschluss (Woche ohne Excel): nichts geschrieben, „wird automatisch bestellt“', offen_w['antwort'] is None and offen_w['dauerFaellig'] is True
      and offen_w['dauerAuto'] is True and LE.call(f'rewe_woche&kw={KWO}')[1]['woche']['bestellschluss'] is False
      and [x_['art'] for x_ in SA.call(f'rewe_abschluss&kw={KWO}')[1]['abschluss']['dauerOffen'] if x_['ort'] == 'Autodorf'] == ['geplant'])
# Änderung, bevor jemand die geschlossene Woche geöffnet hat: der fällige Dauerauftrag ist trotzdem bestellt, wie er zum Bestellschluss galt
wechsel = {}
for ort, kd, aendern in (('Taktwechsel', '1799031', lambda i: LE.call('rewe_markt_save', {'id': i, 'dauer': {'rhythmus': 2, 'mengen': {'rb': 9}, 'ab': ABFRAGE}})),
                         ('Ruhewechsel', '1799032', lambda i: LE.call('rewe_markt_save', {'id': i, 'kauf': 'ruhend'})),
                         ('Personenwechsel', '1799033', lambda i: LE.call('rewe_zuweisen', {'maerkte': [i], 'ab': kw_plus(ABSCHLUSS, -3), 'nutzer': ids['evi']}))):
    wechsel[ort] = neuer_markt(ort, kd, W1)
    assert aendern(wechsel[ort]['id'])[0] == 200
for kw_ in (ABSCHLUSS, kw_plus(ABSCHLUSS, -1)):
    zl = {z['ort']: (z['menge'], z['auto'], z['zustaendig']) for z in SA.call(f'rewe_abschluss&kw={kw_}')[1]['abschluss']['zeilen'] if z['ort'] in wechsel}
    check(f'Dauerauftrag, Kaufbereitschaft oder Zuständigkeit geändert: geschlossene Woche {kw_} bleibt bestellt (2 Stück, Nina)',
          zl == {o: (2, True, 'Nina Neu') for o in wechsel}, zl)
# Umgekehrt: Was in der geschlossenen Woche nicht fällig war (Pause, Takt, ruhend), wird durch die Änderung nicht rückwirkend bestellt
VORIGE = kw_plus(ABSCHLUSS, -1)
W4 = {**W1, 'mengen': {'rb': 4}}
rueck = {}
for ort, kd, vorher, aendern in (
        ('Pausendorf', '1799034', {'dauer': {**W4, 'pauseVon': VORIGE, 'pauseBis': ABSCHLUSS}}, {'dauer': {**W4, 'mengen': {'rb': 5}}}),
        ('Zweiwochendorf', '1799035', {'dauer': {**W4, 'rhythmus': 2}}, {'dauer': {**W4, 'mengen': {'rb': 6}}}),   # in der vorigen Woche fällig, in der letzten nicht
        ('Weckdorf', '1799036', {'dauer': W4, 'kauf': 'ruhend'}, {'kauf': 'gelegentlich'}),
        ('Donnerstagsdorf', '1799037', {}, {'dauer': {**W4, 'ab': ABSCHLUSS}})):   # erste Lieferung ausdrücklich in der geschlossenen Woche (Seite noch von vor dem Bestellschluss offen)
    rueck[ort] = neuer_markt(ort, kd, **vorher)
    assert LE.call('rewe_markt_save', {'id': rueck[ort]['id'], **aendern})[0] == 200
ist = {kw_: {z['ort']: z['menge'] for z in SA.call(f'rewe_abschluss&kw={kw_}')[1]['abschluss']['zeilen'] if z['ort'] in rueck} for kw_ in (VORIGE, ABSCHLUSS)}
check('geänderter Dauerauftrag bestellt nichts rückwirkend; Fälliges nach dem alten Auftrag und eine ausdrücklich gewählte erste Lieferung bleiben',
      ist == {VORIGE: {'Zweiwochendorf': 4}, ABSCHLUSS: {'Donnerstagsdorf': 4}}, ist)
warnt = {x_['ort'] for x_ in SA.call(f'rewe_abschluss&kw={ABSCHLUSS}')[1]['abschluss']['dauerOffen']} & set(rueck)
naechste = {o: wochenmarkt(ABSCHLUSS, m_['id'])['dauerNaechste'] for o, m_ in rueck.items() if o != 'Donnerstagsdorf'}
check('… geschlossene Woche: kein „Dauerauftrag ohne Bestellung“, nächste Lieferung ist die Abfragewoche; danach gilt der neue Auftrag', not warnt
      and naechste == {o: ABFRAGE for o in naechste} and all(wochenmarkt(KWO, m_['id'])['dauerAuto'] for m_ in rueck.values()), (warnt, naechste))
KW5 = kw_plus(ABFRAGE, 5)
st, r, roh = SA.call('rewe_export', {'kw': KW5}, raw=True)
check('Excel-Export vor dem Bestellschluss bestellt fällige Daueraufträge spätestens jetzt', st == 200 and wochenmarkt(KW5, auto_m['id'])['antwort']['auto'] is True)
req = urllib.request.Request(B + '/api/?action=rewe_export', data=json.dumps({'kw': ABSCHLUSS}).encode(),
                             headers={'X-Forwarded-For': SA.ip, 'Content-Type': 'application/json', 'X-CSRF-Token': SA.csrf})
ws = load_workbook(io.BytesIO(SA.http.open(req).read()))['WinAB-Erfassung']
xl = {(row[5].value, row[17].value) for row in ws.iter_rows(min_row=5) if row[5].value and row[0].value}
check('Excel enthält die automatischen Bestellungen (Spalte „Dauerauftrag“: automatisch), ausdrückliche ohne Vermerk', ws.cell(row=4, column=18).value == 'Dauerauftrag'
      and ('REWE Autodorf', 'automatisch') in xl and ('REWE Andersdorf', None) in xl and not any(m_ == 'REWE Ruhedorf' for m_, _ in xl), xl)
# Dauerauftrag nach dem vorgezogenen Excel: für diese Woche nicht mehr „automatisch“, für die nächste schon
feier_m = neuer_markt('Feiertagsdorf', '1799024', {'rhythmus': 1, 'mengen': {'rb': 5}, 'ab': KW5})
x5, x6 = wochenmarkt(KW5, feier_m['id']), wochenmarkt(kw_plus(KW5, 1), feier_m['id'])
art5 = [x_['art'] for x_ in SA.call(f'rewe_abschluss&kw={KW5}')[1]['abschluss']['dauerOffen'] if x_['ort'] == 'Feiertagsdorf']
check('neuer Dauerauftrag nach vorgezogenem Excel: nicht „wird automatisch bestellt“, im Wochenabschluss ohne Bestellung', (x5['dauerFaellig'], x5['dauerAuto'], x6['dauerAuto']) == (True, False, True) and art5 == ['ohne'],
      (x5['dauerAuto'], x6['dauerAuto'], art5))
# Zurücksetzen und neu antworten: ein noch offener alter Stand wird als Konflikt erkannt
zaehl_m = neuer_markt('Zählerdorf', '1799025')
setze = lambda cl, status, **mehr: cl.call('rewe_antwort', {'markt': zaehl_m['id'], 'kw': kw_plus(ABFRAGE, 6), 'status': status, **mehr})
alt_r = setze(NI, 'bestellt', mengen={'rb': 4})[1]['antwort']['r']
setze(LE, ''); setze(LE, 'kein')
st, r = setze(NI, 'bestellt', mengen={'rb': 6}, r=alt_r)
check('zurückgesetzt und neu beantwortet: Ändern mit dem alten Stand → 409, die neue Antwort bleibt', st == 409 and r.get('code') == 'konflikt'
      and wochenmarkt(kw_plus(ABFRAGE, 6), zaehl_m['id'])['antwort']['status'] == 'kein', (st, r))

# ── Nach dem Excel: „in WinAB erfasst“ und Absagen ──
KW7 = kw_plus(ABFRAGE, 7)
abs_m, zur_m, nach_m = (neuer_markt(o, k) for o, k in (('Absagedorf', '1799021'), ('Zurückdorf', '1799022'), ('Nachtragsdorf', '1799023')))


def antworte(m_, status, **mehr):
    st_, r_ = LE.call('rewe_antwort', {'markt': m_['id'], 'kw': KW7, 'status': status, **mehr})
    assert st_ == 200, r_
    return r_['antwort']


def abschluss7():
    a_ = SA.call(f'rewe_abschluss&kw={KW7}')[1]['abschluss']
    return a_, {x_['ort']: (x_['kdNr'], x_['mengen']) for x_ in a_.get('abgesagt', [])}


def excel7():
    rq = urllib.request.Request(B + '/api/?action=rewe_export', data=json.dumps({'kw': KW7}).encode(),
                                headers={'X-Forwarded-For': SA.ip, 'Content-Type': 'application/json', 'X-CSRF-Token': SA.csrf})
    return [r_ for r_ in load_workbook(io.BytesIO(SA.http.open(rq).read()))['WinAB-Erfassung'].iter_rows(min_row=4, values_only=True)]


erfasst7 = lambda ja: SA.call('rewe_erfasst', {'kw': KW7, 'erfasst': ja})[1].get('erfasst')
antworte(abs_m, 'bestellt', mengen={'rb': 3}); antworte(zur_m, 'bestellt', mengen={'rb': 2, 'fk': 1})
kopf7 = excel7()[0]
assert erfasst7(True)
antworte(nach_m, 'kein')
check('Kein Bedarf ohne Bestellung im Excel: „in WinAB erfasst“ bleibt', abschluss7()[0]['erfasst'] and abschluss7()[0]['nachtraege'] == 0, abschluss7()[0]['erfasst'])
antworte(nach_m, 'bestellt', mengen={'rb': 20})
a7 = abschluss7()[0]
excel7()
b7 = abschluss7()[0]
check('Nachtrag nach dem Haken: „in WinAB erfasst“ wieder offen, auch nach dem zweiten Excel', a7['nachtraege'] == 1 and a7['erfasst'] is None and b7['nachtraege'] == 0 and b7['erfasst'] is None,
      (a7['nachtraege'], a7['erfasst'], b7['nachtraege'], b7['erfasst']))
assert erfasst7(True)
antworte(abs_m, 'bestellt', mengen={'rb': 5}); antworte(abs_m, 'kein'); antworte(zur_m, '')
a7, weg7 = abschluss7()
SOLL7 = {'Absagedorf': ('1799021', {'rb': 3}), 'Zurückdorf': ('1799022', {'rb': 2, 'fk': 1})}
check('Kein Bedarf und Zurücksetzen nach dem Excel: beide als Nachtrag mit Kd.-Nr. und exportierter Menge', weg7 == SOLL7 and a7['nachtraege'] == 2 and a7['erfasst'] is None, (weg7, a7['nachtraege']))
zeilen7 = excel7()
a7, weg7 = abschluss7()
check('weiteres Excel: Aufbau unverändert, ohne die abgesagten Märkte – der Hinweis zum Stornieren bleibt', zeilen7[0] == kopf7 and not any(r_[3] in (1799021, 1799022) for r_ in zeilen7)
      and any(r_[3] == 1799023 for r_ in zeilen7) and weg7 == SOLL7 and a7['nachtraege'] == 2, (weg7, zeilen7[:1]))
antworte(zur_m, 'bestellt', mengen={'rb': 1})
check('wieder bestellt: nicht mehr abgesagt, sondern gewöhnlicher Nachtrag', set(abschluss7()[1]) == {'Absagedorf'} and abschluss7()[0]['nachtraege'] == 2, abschluss7()[1])
erfasst7(True); mit_haken = abschluss7()[1]; erfasst7(False); ohne_haken = abschluss7()[1]; erfasst7(True)
check('Haken „in WinAB erfasst“ erledigt die Absagen, ohne Haken stehen sie wieder da', mit_haken == {} and set(ohne_haken) == {'Absagedorf'}, (mit_haken, ohne_haken))
antworte(zur_m, 'kein')
check('nach dem Haken abgesagt: Menge, wie sie zuletzt in WinAB erfasst war (auch ein von Hand erfasster Nachtrag)', abschluss7()[1] == {'Zurückdorf': ('1799022', {'rb': 1})}, abschluss7()[1])
antworte(nach_m, 'bestellt', mengen={'rb': 20}, notiz='Rampe hinten\uffff')
try:
    notizen7 = [r_[15] for r_ in excel7() if r_[3] == 1799023]
except Exception as e:
    notizen7 = repr(e)
check('Excel mit in XML verbotenem Zeichen in der Notiz (U+FFFF aus kopiertem Text) bleibt lesbar', notizen7 == ['Rampe hinten\ufffd'], notizen7)
# Testmärkte wieder ohne Dauerauftrag (die folgenden Prüfungen zählen Märkte und Wochen)
for mm in (takt, sechs, auto_m, anders_m, kein_m, ruhe_m, *wechsel.values(), *rueck.values(), zaehl_m, feier_m, abs_m, zur_m, nach_m):
    LE.call('rewe_markt_save', {'id': mm['id'], 'dauer': {'rhythmus': 0}, 'kauf': 'ausgelistet'})

# ── Team: Mitarbeiter hinzufügen und entfernen (Wunsch des Inhabers 11.11.2026) ──
def namen(liste):
    return {p['name'] for p in liste}


def person(name, liste=None):
    return next((p for p in (liste if liste is not None else LE.call('rewe_start')[1]['personen']) if p['name'] == name), {})


def stamm_roh():
    return json.loads(storage_raw('rewe-stamm').split('?>\n', 1)[-1])


st, d = LE.call('rewe_start')
check('Hinzufügen: Auswahl = aktive Mitarbeiter mit Modulzugang, noch nicht im Team (ohne Modulzugang oder mit Verbot nicht)',
      st == 200 and {'Otto Ohne', 'Pia Plus'} <= namen(d['kandidaten']) and not ({'Udo Ohnezugang', 'Vera Verbot', 'Mark Markt', 'Lena Leitung'} & namen(d['kandidaten']))
      and 'Pia Plus' not in namen(d['personen']), (namen(d['kandidaten']), namen(d['personen'])))
check('Auswahl nur mit „verwalten“', M.call('rewe_start')[1]['kandidaten'] == [] and L.call('rewe_start')[1]['kandidaten'] == [])
check('Hinzufügen/Entfernen ohne „verwalten“ → 403', M.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})[0] == 403 and L.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})[0] == 403
      and PI.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})[0] == 403 and M.call('rewe_team_entfernen', {'nutzer': ids['sabi']})[0] == 403)
csrf = LE.csrf; LE.csrf = ''
check('Hinzufügen ohne CSRF: 403', LE.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})[0] == 403)
LE.csrf = csrf
check('Hinzufügen/Entfernen per GET: 405', LE.call('rewe_team_ergaenzen')[0] == 405 and LE.call('rewe_team_entfernen')[0] == 405)
check('vor dem Hinzufügen: Pia ohne REWE-Recht 403, Zuweisen an Pia 422 (nicht im Team)', PI.call('rewe_start')[0] == 403
      and LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ABFRAGE, 'nutzer': ids['pia']})[0] == 422)
for name, b in (('unbekannt', {'nutzer': 'uzzz'}), ('ohne Angabe', {}), ('ohne Modulzugang', {'nutzer': ids['udo']}), ('Verbot „REWE ansehen“', {'nutzer': ids['vera']}),
                ('schon im Team', {'nutzer': ids['mark']})):
    st, r = LE.call('rewe_team_ergaenzen', b)
    check(f'Hinzufügen: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = LE.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})
pia = person('Pia Plus', r.get('personen', []))
check('Pia hinzugefügt: in der Liste (ergänzt, bearbeiten, ohne Rollenrecht, 0 Märkte), nicht mehr in der Auswahl', st == 200 and pia.get('ergaenzt') is True
      and pia['bearbeiten'] is True and pia['rechtSehen'] is False and pia['maerkte'] == 0 and pia['alle'] is False and 'Pia Plus' not in namen(r['kandidaten']), r)
check('Pia: Start mit „bearbeiten“, keine weiteren Rechte, andere Listen 403', PI.call('rewe_start')[1]['rechte'] == {'bearbeiten': True, 'alle': False, 'verwalten': False, 'exportieren': False}
      and PI.call('rewe_woche&wer=*')[0] == 403 and PI.call('rewe_abschluss')[0] == 403)
st, r = LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ABFRAGE, 'nutzer': ids['pia']})
check('Markt 3 ab Abfragewoche an Pia (jetzt in der Personenauswahl)', st == 200 and r['geaendert'] == 1, r)
w = PI.call('rewe_woche')[1]['woche']
check('Pia sieht ihren Markt (Woche, Märkte, Akte) und darf antworten; fremde Märkte wie nicht vorhanden (404)', [x['id'] for g in w['gruppen'] for x in g['maerkte']] == [m3['id']]
      and w['gruppen'][0]['maerkte'][0]['darfAntworten'] is True and [m['id'] for m in PI.call('rewe_maerkte')[1]['maerkte']] == [m3['id']]
      and PI.call('rewe_markt&id=' + m3['id'])[0] == 200 and PI.call('rewe_markt&id=' + m1['id'])[0] == 404, w.get('gruppen'))
KW1 = kw_plus(ABFRAGE, 1)
st, r = PI.call('rewe_antwort', {'markt': m3['id'], 'kw': KW1, 'status': 'bestellt', 'mengen': {'rb': 1}})
check('Pia speichert eine Antwort (Schnappschuss Zuständig Pia)', st == 200 and r['antwort']['zustaendig'] == 'Pia Plus' and r['antwort']['von'] == 'Pia Plus', r)
check('Pia: fremder Markt → 404; Notiz und Abfragetag am eigenen Markt ok, Stammfelder 403',
      PI.call('rewe_antwort', {'markt': m2['id'], 'kw': KW1, 'status': 'kein'})[0] == 404 and PI.call('rewe_notiz_save', {'markt': m3['id'], 'art': 'telefonat', 'text': 'Rückruf am Montag'})[0] == 200
      and PI.call('rewe_markt_save', {'id': m3['id'], 'abfragetag': 'di'})[0] == 200 and PI.call('rewe_markt_save', {'id': m3['id'], 'ort': 'Woanders'})[0] == 403)
st, r = LE.call('rewe_team_entfernen', {'nutzer': ids['pia']})
check('Entfernen mit Markt → 422 „erst den Markt umverteilen“', st == 422 and 'erst den Markt umverteilen' in r.get('error', ''), (st, r))
mk = person('Mark Markt')
st, r = LE.call('rewe_team_entfernen', {'nutzer': ids['mark']})
check('Mark mit 2 Märkten → 422 „erst die 2 Märkte umverteilen“, bleibt im Team', st == 422 and mk['maerkte'] == 2 and 'erst die 2 Märkte umverteilen' in r.get('error', '')
      and person('Mark Markt'), (mk.get('maerkte'), r))
LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': KW1, 'nutzer': ids['mark']})
check('Markt ab KW+1 zurück an Mark: Pia ist in der Abfragewoche noch zuständig → 422', LE.call('rewe_team_entfernen', {'nutzer': ids['pia']})[0] == 422)
LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ABFRAGE, 'nutzer': ids['mark']})
LE.call('rewe_zuweisen', {'maerkte': [m2['id']], 'ab': kw_plus(ABFRAGE, 3), 'nutzer': ids['pia']})
check('künftige Zuständigkeit (ab KW+3) zählt mit → 422, Zahl 1', LE.call('rewe_team_entfernen', {'nutzer': ids['pia']})[0] == 422 and person('Pia Plus')['maerkte'] == 1)
LE.call('rewe_zuweisen', {'maerkte': [m2['id']], 'ab': kw_plus(ABFRAGE, 3), 'nutzer': ids['evi']})
st, r = LE.call('rewe_team_entfernen', {'nutzer': ids['pia']})
check('Pia ohne Märkte entfernt: nicht mehr in der Liste, wieder in der Auswahl', st == 200 and 'Pia Plus' not in namen(r['personen']) and 'Pia Plus' in namen(r['kandidaten']), r)
check('ehemals Ergänzte ohne Recht verliert den Inhaltszugang (403)', PI.call('rewe_start')[0] == 403 and PI.call('rewe_woche')[0] == 403 and PI.call('rewe_markt&id=' + m3['id'])[0] == 403
      and PI.call('rewe_antwort', {'markt': m3['id'], 'kw': KW1, 'status': 'kein'})[0] == 403)
check('Zuweisen an die Entfernte → 422', LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ABFRAGE, 'nutzer': ids['pia']})[0] == 422)
akte = LE.call('rewe_markt&id=' + m3['id'])[1]
aw = next(x for g in M.call(f'rewe_woche&kw={KW1}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['id'] == m3['id'])['antwort']
check('Schnappschuss und Verlauf bleiben (GR-106): Antwort KW+1 von Pia mit Zuständig Pia, Zuweisung im Verlauf', aw['von'] == 'Pia Plus' and aw['zustaendig'] == 'Pia Plus'
      and akte['wochen'][KW1]['von'] == 'Pia Plus' and any('Mark Markt → Pia Plus' in n['text'] for n in akte['notizen']), (aw, akte['wochen'].get(KW1)))
# Rollen-Inhaberin („REWE ansehen“ über die Rolle) wird nur ausgeblendet; erneutes Hinzufügen hebt das auf
st, r = LE.call('rewe_team_entfernen', {'nutzer': ids['lea']})
check('Lea (Recht über die Rolle) ausgeblendet: nicht in der Liste, in der Auswahl', st == 200 and 'Lea Lesen' not in namen(r['personen'])
      and person('Lea Lesen', r['kandidaten']).get('rechtSehen') is True, r)
check('… Rechte der Rolle bleiben (Start 200), Team „alle Listen“ entfällt, Zuweisen und Team speichern 422', L.call('rewe_start')[0] == 200 and L.call('rewe_start')[1]['rechte']['alle'] is False
      and L.call('rewe_woche&wer=*')[0] == 403 and LE.call('rewe_zuweisen', {'maerkte': [m3['id']], 'ab': ABFRAGE, 'nutzer': ids['lea']})[0] == 422
      and LE.call('rewe_team_save', {'team': {ids['lea']: {'alle': True}}})[0] == 422)
st, r = LE.call('rewe_team_ergaenzen', {'nutzer': ids['lea']})
lea = person('Lea Lesen', r.get('personen', []))
check('Lea erneut hinzugefügt: wieder in der Liste, nicht „ergänzt“ (Recht der Rolle), bleibt bei „nur ansehen“', st == 200 and lea.get('ergaenzt') is False and lea['bearbeiten'] is False
      and lea['rechtSehen'] is True and L.call('rewe_start')[1]['rechte']['bearbeiten'] is False, r)
st, r = LE.call('rewe_team_ergaenzen', {'nutzer': ids['pia']})
roh = stamm_roh()
check('Pia erneut hinzugefügt; gespeichert als Listen von Nutzer-IDs (mitglieder, ausgeblendet)', st == 200 and roh['mitglieder'] == [ids['pia']] and roh['ausgeblendet'] == []
      and PI.call('rewe_start')[0] == 200, roh)
# Rückfall: Daten ohne die neuen Felder (wie vor dieser Fassung) werden gelesen – Ergänzte fehlen dann, alles andere bleibt
storage_write('rewe-stamm', {k: v for k, v in roh.items() if k not in ('mitglieder', 'ausgeblendet')})
d = LE.call('rewe_start')[1]
check('alte Daten ohne mitglieder/ausgeblendet: Start ok, Rollen-Inhaber und Team wie bisher, Ergänzte nicht im Team (403)', 'Pia Plus' not in namen(d['personen'])
      and {'Mark Markt', 'Lea Lesen', 'Sabi Summe'} <= namen(d['personen']) and person('Sabi Summe', d['personen'])['teamExport'] is True
      and 'Pia Plus' in namen(d['kandidaten']) and PI.call('rewe_start')[0] == 403, namen(d['personen']))
storage_write('rewe-stamm', roh)
st, r = LE.call('rewe_team_save', {'team': {ids['sabi']: {'export': True}, ids['lea']: {'alle': True}}})
check('Team speichern behält die neuen Felder; Pia wieder im Team', st == 200 and stamm_roh()['mitglieder'] == [ids['pia']] and PI.call('rewe_start')[0] == 200
      and person('Lea Lesen')['teamAlle'] is True, stamm_roh())
prot = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Hinzufügen und Entfernen mit Namen', all(t in prot for t in ('REWE: Pia Plus ins Team aufgenommen (eigene Märkte ansehen und bearbeiten)', 'REWE: Pia Plus aus dem Team entfernt',
      'REWE: Lea Lesen aus dem Team entfernt (ausgeblendet, Rechte der Rolle bleiben)', 'REWE: Lea Lesen ins Team aufgenommen (wieder eingeblendet)')), prot[:300])

# ── Datenpaket ──
anzahl_maerkte = len(LE.call('rewe_maerkte')[1]['maerkte'])
check('Datenpaket nur mit „verwalten“ (403)', M.call('rewe_import', {'paket': PAKET, 'vorschau': True})[0] == 403)
st, r = LE.call('rewe_import', {'paket': {'format': 'falsch'}, 'vorschau': True})
check('falsches Format: Fehler', st == 200 and r['fehler'] and not r['zahlen'], r)
kaputt = json.loads(json.dumps(PAKET))
kaputt['maerkte'][1]['lieferweg'][0]['id'] = 'gibtsnicht'
kaputt['maerkte'][2]['kdNr'] = kaputt['maerkte'][0]['kdNr']
kaputt['maerkte'][3]['wochen'] = {'2026-05': {'s': 'bestellt', 'm': {}}}
st, r = LE.call('rewe_import', {'paket': kaputt, 'vorschau': True})
check('Vorschau mit Fehlern je Markt (Lieferweg, Kd.-Nr. doppelt, bestellt ohne Menge)', st == 200 and len(r['fehler']) == 3 and 'Musterdorf' in r['fehler'][0]
      and 'doppelt' in r['fehler'][1] and 'ohne Menge' in r['fehler'][2], r['fehler'])
check('mit Fehlern nichts übernommen (422)', LE.call('rewe_import', {'paket': kaputt, 'ersetzen': True})[0] == 422)
null = json.loads(json.dumps(PAKET))
null['maerkte'][2]['kdNr'] = '0' + null['maerkte'][0]['kdNr']
fz = LE.call('rewe_import', {'paket': null, 'vorschau': True})[1]['fehler']
check('Datenpaket: Kd.-Nr. mit führender Null gilt als doppelt', len(fz) == 1 and 'doppelt' in fz[0], fz)
zu = {'Liste A': ids['mark'], 'Liste B': ids['evi']}
st, r = LE.call('rewe_import', {'paket': PAKET, 'zuordnung': zu, 'vorschau': True})
check('Vorschau: Zahlen, Listen, nicht leer', st == 200 and r['zahlen']['maerkte'] == 4 and r['zahlen']['antworten'] == 11 and r['zahlen']['bestellungen'] == 6
      and r['zahlen']['stueck'] == 8 and r['zahlen']['dauerauftraege'] == 1 and r['listen'] == {'Liste A': 2, 'Liste B': 2, 'Liste C': 1} and r['leer'] is False and not r['fehler'], r)
check('Vorschau schreibt nichts', len(LE.call('rewe_maerkte')[1]['maerkte']) == anzahl_maerkte)
check('Liste einem Mitarbeiter ohne „REWE ansehen“ zuordnen → Fehler', LE.call('rewe_import', {'paket': PAKET, 'zuordnung': {'Liste A': ids['otto']}, 'vorschau': True})[1]['fehler'])
check('Liste einer im Modul ergänzten Mitarbeiterin zuordnen → ohne Fehler', LE.call('rewe_import', {'paket': PAKET, 'zuordnung': {'Liste A': ids['pia']}, 'vorschau': True})[1]['fehler'] == [])
check('nicht leer ohne „ersetzen“ → 409', LE.call('rewe_import', {'paket': PAKET, 'zuordnung': zu})[0] == 409)
storage_write('rewe-wochen/2019', {'rev': 3, 'maerkte': {}, 'abschluss': []})   # altes Jahr, nicht im Paket
st, r = LE.call('rewe_import', {'paket': PAKET, 'zuordnung': zu, 'ersetzen': True})
check('Datenpaket übernommen (ersetzt)', st == 200 and r['zahlen']['maerkte'] == 4, r)
check('ersetzt: altes Jahr gelöscht (Löschen erst nach dem Schreiben), Jahr aus dem Paket geschrieben',
      storage_raw('rewe-wochen/2019') is None and storage_raw('rewe-wochen/2026') is not None)
d = LE.call('rewe_start')[1]
check('Lieferwege aus dem Paket (mit Direkt), Team bleibt', [x['id'] for x in d['lieferwege']] == ['nordlager', 'suedlager', 'direkt']
      and next(p for p in d['personen'] if p['name'] == 'Sabi Summe')['teamExport'] is True, d['lieferwege'])
check('Datenpaket „ersetzen“ behält ergänzte Mitarbeiter (Pia im Team)', person('Pia Plus', d['personen']).get('ergaenzt') is True and stamm_roh()['mitglieder'] == [ids['pia']])
maerkte = {m['ort']: m for m in LE.call('rewe_maerkte')[1]['maerkte']}
check('Märkte: Zuständigkeit aus den Listen (Liste C → niemand), Kaufbereitschaft, Name fehlt → „REWE <Ort>“', maerkte['Beispielstadt']['zustaendigName'] == 'Mark Markt'
      and maerkte['Neustadt']['zustaendigName'] == '' and maerkte['Stillhausen']['kauf'] == 'ruhend' and maerkte['Musterdorf']['name'] == 'REWE Musterdorf',
      {o: (x['zustaendigName'], x['kauf'], x['name']) for o, x in maerkte.items()})
wa = M.call(f'rewe_woche&kw=2026-43')[1]['woche']
check('Lagerwechsel KW 42: Musterdorf ab KW 42 bei Mark über Lager Nord', [(g['id'], [x['ort'] for x in g['maerkte']]) for g in wa['gruppen']] == [('nordlager', ['Beispielstadt', 'Musterdorf'])], wa['gruppen'])
ev = E.call('rewe_woche&kw=2026-41')
check('vor KW 42 bei Evi über Lager Süd', [(g['id'], [x['ort'] for x in g['maerkte']]) for g in ev[1]['woche']['gruppen']] == [('suedlager', ['Musterdorf'])], ev)
akte = M.call('rewe_markt&id=' + maerkte['Beispielstadt']['id'])[1]
check('Akte: Verlauf über zwei Jahre, Kennzahlen, Notiz aus Excel, Herkunft Excel', akte['wochen']['2025-50']['status'] == 'bestellt' and akte['wochen']['2026-06']['status'] == 'pause'
      and akte['zahlen']['2026']['lieferungen'] == 2 and akte['zahlen']['2026']['mengen'] == {'rb': 3, 'fk': 1} and akte['notizen'][0]['q'] == 'datenpaket'
      and akte['wochen']['2026-04']['quelle'] == 'excel', akte['zahlen'])
ev = E.call('rewe_woche')[1]['woche']
check('Ruhend: Stillhausen in Evis Liste „ruhend“ mit letzter Bestellung', [(x['ort'], x['letzte']) for x in ev['ruhend']] == [('Stillhausen', '2024-10')], (ev['ruhend'], [[x['ort'] for x in g['maerkte']] for g in ev['gruppen']]))
a43, a44 = (SA.call(f'rewe_abschluss&kw={k}')[1]['abschluss'] for k in ('2026-43', '2026-44'))
check('Abschluss: ohne Antwort nur abzufragende Märkte (ruhend und nicht fälliger Dauerauftrag zählen nicht), fälliger Dauerauftrag als Hinweis',
      [x['ort'] for x in a43['offen']] == ['Musterdorf', 'Neustadt'] and a43['dauerOffen'] == [] and [x['ort'] for x in a44['dauerOffen']] == ['Beispielstadt']
      and 'Beispielstadt' not in [x['ort'] for x in a44['offen']], ([x['ort'] for x in a43['offen']], a43['dauerOffen'], a44['dauerOffen']))
check('ohne Zuständigkeit: niemandem außer „alle“ sichtbar', LE.call('rewe_markt&id=' + maerkte['Neustadt']['id'])[0] == 200 and M.call('rewe_markt&id=' + maerkte['Neustadt']['id'])[0] == 404)

bsp_m = LE.call('rewe_markt&id=' + maerkte['Beispielstadt']['id'])[1]['markt']
kontakte = [{k: (v or '') for k, v in x.items()} for x in bsp_m['ansprechpartner']]
kontakte[0]['telefon'] = '0400 000002'
st, r = LE.call('rewe_markt_save', {'id': bsp_m['id'], 'ansprechpartner': kontakte})
check('Telefon Beispielstadt: eigene Nummer zuerst, dann die des Ansprechpartners', st == 200 and r['markt']['telefone'] == ['0400 000001', '0400 000002'], r.get('markt', {}).get('telefone'))

# ── Oberfläche ──
# Kompakte Marktzeilen (Inhaber 12.11.2026), gemessen mit diesen Testdaten: offener Markt bei 1280 px vorher 132 px, jetzt 98;
# bei 390 px Beispielstadt vorher 440 px, jetzt 351, Musterdorf (bestellt mit Mengen und Notiz) vorher 711 px, jetzt 574
HOEHE_GRENZE, HOEHE_VORHER, HOEHE390_GRENZE = 110, 132, {'Beispielstadt': 380, 'Musterdorf': 610}
with sync_playwright() as p:
    br = p.chromium.launch()

    def text(pg, sel):
        return pg.inner_text(sel).replace('\xa0', ' ')

    def warte_auf(pg, js, ms=8000):   # auf einen Zustand warten; False statt Abbruch, damit die Prüfung den Fehler meldet
        try:
            pg.wait_for_function(js, timeout=ms)
            return True
        except Exception:
            return False

    def tabelle_buendig(pg, sel):
        """Zeilen einer Tabelle, deren Zellen nicht bündig sind: jede Zelle bleibt Tabellenzelle (display: table-cell),
        Ober- und Unterkante aller Zellen einer Zeile liegen gleich (± 1 px) – sonst läuft die Trennlinie versetzt."""
        return pg.evaluate("""(sel) => [...document.querySelectorAll(sel + ' tbody tr')].filter(tr => tr.offsetParent).map((tr, i) => {
            const z = [...tr.children], r = z.map(td => td.getBoundingClientRect());
            const unten = r.map(x => x.bottom), oben = r.map(x => x.top);
            return [i, Math.round(Math.max(...unten) - Math.min(...unten)), Math.round(Math.max(...oben) - Math.min(...oben)), z.filter(td => getComputedStyle(td).display !== 'table-cell').length];
          }).filter(([, u, o, n]) => u > 1 || o > 1 || n > 0)""", sel)

    def anmelden(user, pw, ip, breite=1280, thema='light', hoehe=900, ziel='#rw-app:not([hidden])', pfad='/module/rewe/'):
        ctx = br.new_context(viewport={'width': breite, 'height': hoehe}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin',
                             color_scheme=thema, accept_downloads=True)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + pfad); pg.wait_for_selector(ziel)
        return ctx, pg

    WOCHE = '2026-43'
    ctx, pg = anmelden('mark', 'Laden-Konto-22', '198.51.100.11', pfad=f'/module/rewe/#woche/{WOCHE}')
    pg.wait_for_selector('.rw-gruppe')
    check('Meine Woche: Adresse #woche/<KW>, Titel, Gruppe Lager Nord, nur Mark-Reiter', pg.url.endswith('#woche/' + WOCHE) and 'KW 43' in text(pg, '#rw-w-titel')
          and 'Zentrallager Nordheim' in text(pg, '#rw-w-gruppen') and pg.is_hidden('#rw-tabs [data-tab="zuweisung"]') and pg.is_hidden('#rw-tabs [data-tab="abschluss"]'))
    # Filter „Offen“ (Standard): nach „Bestellt“ bleibt die Zeile mit den Mengen stehen; Übersicht der Bestellungen
    zeile = '.rw-zeile:has-text("Musterdorf")'
    check('Filter „Offen“: nur offene Märkte (Musterdorf), keine Bestellübersicht', pg.locator('.rw-zeile').count() == 1 and pg.is_visible(zeile) and pg.is_hidden('#rw-w-bestellt'))
    # Kompakte Marktzeile (Inhaber 12.11.2026): offener Markt mit Antwortknöpfen; vorher (8 Wochen Verlauf, große Abstände) 132 px
    hz = pg.evaluate("(() => { const z = [...document.querySelectorAll('.rw-zeile')].find(x => x.textContent.includes('Musterdorf')); const k = z.querySelector('.rw-seg.antwort button');"
                     " return [Math.round(z.getBoundingClientRect().height), Math.round(k.getBoundingClientRect().height), parseFloat(getComputedStyle(z).paddingTop)]; })()")
    check(f'Marktzeile kompakt (1280 px): höchstens {HOEHE_GRENZE} px hoch (vorher {HOEHE_VORHER}), Innenabstand ≤ 10 px, Antwortknöpfe mind. 40 px', hz[0] <= HOEHE_GRENZE and hz[2] <= 10 and hz[1] >= 40, hz)
    check('Ohne Telefonnummer (Musterdorf): kein Telefon in der Zeile', pg.locator(f'{zeile} .rw-mtel').count() == 0)
    pg.click(f'{zeile} [data-s="bestellt"]'); pg.wait_for_selector(f'{zeile} [data-menge="rb"]')
    check('„Bestellt“ im Filter „Offen“: Zeile bleibt mit Mengen stehen (markiert), 1 Roastbeef vorgeschlagen',
          pg.is_visible(f'{zeile}.gerade') and pg.locator(f'{zeile} .rw-mzahl').first.input_value() == '1')
    pg.click(f'{zeile} [data-menge="rb"][data-d="1"]')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mzahl').defaultValue === '2')")
    check('Menge erhöht, Zeile weiter sichtbar', pg.is_visible(zeile))
    # Filetkopf extra: Beschriftung und Hinweis an der Mengeneingabe, Texte mit „Filetkopf extra“, Mengen wie eingegeben
    fk = f'{zeile} .rw-menge.extra'
    check('Mengeneingabe: „Filetkopf extra“ mit Hinweis „zusätzlich – 1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei“ (nur dort)',
          pg.locator(fk).count() == 1 and 'Filetkopf extra' in text(pg, fk) and 'zusätzlich – 1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei' in text(pg, fk)
          and pg.locator(f'{zeile} .rw-mextra').count() == 1 and pg.get_attribute(f'{fk} .rw-mzahl', 'aria-label') == 'Filetkopf extra: Menge', text(pg, f'{zeile} .rw-mengen-eingabe'))
    pg.click(f'{zeile} [data-menge="fk"][data-d="1"]')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('[data-mzahl=\"fk\"]') && z.querySelector('[data-mzahl=\"fk\"]').defaultValue === '1')")
    warte_auf(pg, "document.querySelector('#rw-w-kpis').innerText.includes('Filetkopf extra') && !!document.querySelector('#rw-w-bestellt summary')")
    aw = next(x for g in M.call(f'rewe_woche&kw={WOCHE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
    check('Kennzahl „Bestellt“ und „Bestellungen KW 43“: „2 Roastbeef Dry Aged + 1 Filetkopf extra“; gespeichert genau 1 Filetkopf (nichts dazugerechnet)',
          '2 Roastbeef Dry Aged + 1 Filetkopf extra' in text(pg, '#rw-w-kpis') and '2 Roastbeef Dry Aged + 1 Filetkopf extra' in text(pg, '#rw-w-bestellt summary')
          and aw['mengen'] == {'rb': 2, 'fk': 1}, (text(pg, '#rw-w-kpis'), aw))
    pg.click(f'{zeile} [data-menge="fk"][data-d="-1"]')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('[data-mzahl=\"fk\"]') && z.querySelector('[data-mzahl=\"fk\"]').defaultValue === '0')")
    pg.wait_for_selector('#rw-w-bestellt summary')
    check('Übersicht „Bestellungen“ ist zugeklappt (Voreinstellung)', not pg.evaluate("document.querySelector('#rw-w-bestellt details').open") and pg.is_hidden('#rw-w-bestellt .rw-beintrag'))
    pg.click('#rw-w-bestellt summary'); pg.wait_for_selector('#rw-w-bestellt .rw-beintrag')
    check('Übersicht „Bestellungen KW 43“: Markt, Lieferweg, Mengen, Summe', 'Bestellungen KW 43' in text(pg, '#rw-w-bestellt summary')
          and '1 Markt · 2 Roastbeef Dry Aged' in text(pg, '#rw-w-bestellt summary')
          and 'Musterdorf' in text(pg, '#rw-w-bestellt .rw-beintrag') and 'Zentrallager Nordheim' in text(pg, '#rw-w-bestellt .rw-beintrag')
          and '2 Roastbeef Dry Aged' in text(pg, '#rw-w-bestellt .rw-beintrag'), text(pg, '#rw-w-bestellt'))
    pg.screenshot(path=os.path.join(SH, 'rewe_woche_bestellt_1280.png'), full_page=True)
    pg.click('#rw-w-filter [data-f="offen"]'); pg.wait_for_selector(zeile, state='detached')
    check('Filter neu gewählt: erledigter Markt verschwindet, Übersicht bleibt', 'Alle Märkte dieser Gruppe sind erledigt' in text(pg, '#rw-w-gruppen') and pg.is_visible('#rw-w-bestellt .rw-beintrag'))
    pg.click('#rw-w-bestellt [data-zeige]'); pg.wait_for_selector(f'{zeile} [data-menge="rb"]')
    check('Klick in der Übersicht zeigt die Zeile wieder (zum Ändern)', pg.is_visible(zeile))
    pg.click('#rw-w-bestellt summary'); pg.wait_for_function("!document.querySelector('#rw-w-bestellt details').open")
    pg.click(f'{zeile} [data-menge="rb"][data-d="-1"]')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mzahl').defaultValue === '1')")
    check('Übersicht bleibt zugeklappt, Summe aktuell', not pg.evaluate("document.querySelector('#rw-w-bestellt details').open") and '1 Roastbeef Dry Aged' in text(pg, '#rw-w-bestellt summary'))
    pg.click('#rw-w-bestellt summary')
    pg.click('#rw-w-filter [data-f="alle"]')
    zeile = '.rw-zeile:has-text("Musterdorf")'
    pg.click(f'{zeile} [data-s="kein"]'); pg.wait_for_selector(f'{zeile} [data-s="kein"][aria-pressed="true"]')
    pg.click(f'{zeile} [data-s="bestellt"]'); pg.wait_for_selector(f'{zeile} [data-menge="rb"]')
    pg.click(f'{zeile} [data-menge="rb"][data-d="1"]'); pg.wait_for_function("document.querySelector('.rw-zeile[data-id] .rw-mzahl') && [...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mzahl') && z.querySelector('.rw-mzahl').value === '2')")
    pg.fill(f'{zeile} [data-notiz]', 'Kunde ruft zurück'); pg.press(f'{zeile} [data-notiz]', 'Tab')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('[data-notiz]') && z.querySelector('[data-notiz]').defaultValue === 'Kunde ruft zurück')")
    aw = next(x for g in M.call(f'rewe_woche&kw={WOCHE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
    check('Antwort per Klick: bestellt, 2 Roastbeef, Notiz gespeichert', aw['status'] == 'bestellt' and aw['mengen'] == {'rb': 2} and aw['notiz'] == 'Kunde ruft zurück', aw)
    # Versehentlich geklickt: der Hinweis bietet „Rückgängig“ an und stellt die vorige Antwort samt Mengen und Notiz wieder her
    # auf den neuen Hinweis warten – der vorige („Bestellt · …“) kann noch sichtbar sein, bis die Antwort gespeichert ist
    pg.click(f'{zeile} [data-s="kein"]')
    pg.wait_for_function("(() => { const t = document.querySelector('#rw-toast.zeigen'); return !!t && !!t.querySelector('[data-rueck]') && t.textContent.replace(/\\u00a0/g, ' ').includes('Musterdorf: Kein Bedarf'); })()")
    check('Antwort geändert → Hinweis mit „Rückgängig“', 'Musterdorf: Kein Bedarf' in text(pg, '#rw-toast'), text(pg, '#rw-toast'))
    pg.screenshot(path=os.path.join(SH, 'rewe_rueckgaengig_1280.png'))
    pg.click('#rw-toast [data-rueck]')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('[data-s=\"bestellt\"][aria-pressed=\"true\"]') && z.querySelector('.rw-mzahl') && z.querySelector('.rw-mzahl').defaultValue === '2')")
    aw = next(x for g in M.call(f'rewe_woche&kw={WOCHE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
    check('„Rückgängig“: wieder bestellt, 2 Roastbeef, Notiz erhalten', aw['status'] == 'bestellt' and aw['mengen'] == {'rb': 2} and aw['notiz'] == 'Kunde ruft zurück', aw)
    kws = pg.locator(f'{zeile} .rw-zw span').all_inner_texts()
    check('Verlauf: drei Wochen zurück, diese Woche (Ring) und drei Wochen voraus mit KW-Zahlen, Legende', pg.locator(f'{zeile} .rw-z').count() == 7
          and kws == [str(i) for i in range(40, 47)] and pg.locator(f'{zeile} .rw-z.jetzt').count() == 1 and pg.locator(f'{zeile} button[data-vor]').count() == 3
          and pg.is_visible('.rw-legende'), kws)
    groesse = pg.evaluate("(() => { const z = [...document.querySelectorAll('.rw-zeile')].find(x => x.textContent.includes('Musterdorf')); const c = z.querySelector('.rw-z').getBoundingClientRect();"
                          " return [Math.round(c.width), Math.round(c.height), parseFloat(getComputedStyle(z.querySelector('.rw-zw span')).fontSize), parseFloat(getComputedStyle(z.querySelector('.rw-z')).fontSize)]; })()")
    check('Verlauf größer und lesbarer: Kästchen ≥ 34 px (vorher 30), KW-Zahlen ≥ 12 px (vorher 10,5), Zahl im Kästchen ≥ 14 px; Kopf „Verlauf KW 40–42 · diese Woche · voraus bis KW 46“, Text über 8 Wochen',
          groesse[0] >= 34 and groesse[1] >= 34 and groesse[2] >= 12 and groesse[3] >= 14 and 'VERLAUF KW 40–42 · DIESE WOCHE · VORAUS BIS KW 46' in text(pg, '.rw-zkopf').upper()
          and text(pg, f'{zeile} .rw-vtext').startswith('letzte 8 Wochen: '), (groesse, text(pg, '.rw-zkopf'), text(pg, f'{zeile} .rw-vtext')))
    check('Markt groß: Name, Adresse und Kd.-Nr. (Schrift ≥ 14 px)', pg.evaluate(f"(() => {{ const z = [...document.querySelectorAll('.rw-zeile')].find(x => x.textContent.includes('Musterdorf')); return parseFloat(getComputedStyle(z.querySelector('.rw-mname')).fontSize) >= 18 && parseFloat(getComputedStyle(z.querySelector('.rw-madresse') || z.querySelector('.rw-mkd')).fontSize) >= 14; }})()"))
    # Marktkarte: Klick auf den Namen; Hinweis speichert von selbst, Notiz mit Art, Escape schließt
    pg.click(f'{zeile} .rw-mname'); pg.wait_for_selector('#dlg-karte[open] #kt-hinweis')
    check('Marktkarte: Name, Reiter Notizen/Verlauf/Wiedervorlagen, Hinweis, Ansprechpartner, Dauerauftrag', 'Musterdorf' in text(pg, '#kt-titel')
          and pg.locator('#dlg-karte [data-kreiter]').count() == 3 and pg.is_visible('#kt-ntext') and 'Ansprechpartner' in text(pg, '#dlg-karte') and 'Dauerauftrag' in text(pg, '#dlg-karte'))
    pg.click('#dlg-karte [data-kdauer]'); pg.wait_for_selector('#dlg-dauer[open] #dd-titel:has-text("Musterdorf")')
    check('Pop-up aus der Marktkarte: „Neuer Dauerauftrag · Musterdorf“ über der Karte', 'Neuer Dauerauftrag' in text(pg, '#dd-titel') and pg.is_visible('#dlg-karte[open]'))
    pg.click('#dlg-dauer .rw-ddfuss [data-dd-zu]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    pg.fill('#kt-hinweis', 'Nur donnerstags anrufen\nAnlieferung über die Rampe')
    pg.wait_for_function("document.querySelector('#kt-hstatus').textContent.includes('✓ gespeichert')", timeout=8000)
    mid = next(x['id'] for g in M.call(f'rewe_woche&kw={WOCHE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')
    check('Hinweis automatisch gespeichert (mehrzeilig)', M.call('rewe_markt&id=' + mid)[1]['markt']['hinweis'] == 'Nur donnerstags anrufen\nAnlieferung über die Rampe')
    pg.click('#dlg-karte [data-kart="telefonat"]'); pg.fill('#kt-ntext', 'Will ab KW 45 zwei Stück')
    pg.click('#kt-nsave'); pg.wait_for_selector('#dlg-karte .rw-verlaufsliste li:has-text("Will ab KW 45 zwei Stück")')
    check('Notiz in der Marktkarte (Telefonat), Feld wieder leer', 'Telefonat' in text(pg, '#dlg-karte .rw-verlaufsliste') and pg.input_value('#kt-ntext') == ''
          and 'Notizen · 1' in text(pg, '#dlg-karte [data-kreiter="notizen"]'))
    pg.click('#dlg-karte [data-kreiter="verlauf"]'); pg.wait_for_selector('#dlg-karte [data-kpanel="verlauf"]:not([hidden]) .rw-heat')
    check('Marktkarte: Reiter „Verlauf der Wochen“ mit Jahresraster', pg.is_hidden('#dlg-karte [data-kpanel="notizen"]'))
    pg.screenshot(path=os.path.join(SH, 'rewe_marktkarte_1280.png'))
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-karte', state='hidden')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mhinweis') && z.querySelector('.rw-mhinweis').textContent.includes('1 Notiz'))")
    check('Wochenliste: Hinweis unter der Adresse mit Zahl der Notizen', 'Nur donnerstags anrufen' in text(pg, f'{zeile} .rw-mhinweis'))
    # Vorbestellung: Klick auf eine künftige Woche im Verlauf öffnet diese Woche mit der Zeile
    naechste = kw_plus(WOCHE, 1)
    pg.click(f'{zeile} button[data-vor="{naechste}"]')
    pg.wait_for_function(f"location.hash === '#woche/{naechste}' && document.querySelector('#rw-w-titel').textContent.includes('KW {int(naechste[5:])}')")
    pg.wait_for_selector(f'{zeile} [data-s="bestellt"]')
    pg.click(f'{zeile} [data-s="bestellt"]'); pg.wait_for_selector(f'{zeile} .rw-mzahl')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('[data-s=\"bestellt\"][aria-pressed=\"true\"]'))")
    vb0 = next(x for g in M.call(f'rewe_woche&kw={naechste}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
    for falsch_ in ('1,5', '-2'):   # keine stille 15 bzw. 2: nur ganze Stückzahlen 0–999
        pg.evaluate("document.querySelector('#rw-toast').textContent = ''")
        pg.fill(f'{zeile} .rw-mzahl >> nth=0', falsch_); pg.press(f'{zeile} .rw-mzahl >> nth=0', 'Enter')
        pg.wait_for_function("(t) => document.querySelector('#rw-toast').textContent !== '' || [...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf')"
                             " && z.querySelector('.rw-mzahl') && z.querySelector('.rw-mzahl').value !== t)", arg=falsch_)
        vb = next(x for g in M.call(f'rewe_woche&kw={naechste}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
        check(f'Menge „{falsch_}“ eingetippt: Hinweis „ganze Stückzahl“, Menge nicht gespeichert', 'ganze Stückzahl' in text(pg, '#rw-toast')
              and vb0 and vb['mengen'] == vb0['mengen'], (text(pg, '#rw-toast'), vb0, vb))
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mzahl'))")
    pg.fill(f'{zeile} .rw-mzahl >> nth=0', '3'); pg.press(f'{zeile} .rw-mzahl >> nth=0', 'Enter')
    pg.wait_for_function("[...document.querySelectorAll('.rw-zeile')].some(z => z.textContent.includes('Musterdorf') && z.querySelector('.rw-mzahl') && z.querySelector('.rw-mzahl').defaultValue === '3')")
    vb = next(x for g in M.call(f'rewe_woche&kw={naechste}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']
    check('Menge eingetippt (3) und gespeichert', vb['status'] == 'bestellt' and vb['mengen'] == {'rb': 3}, vb)
    pg.click('#rw-w-zurueck'); pg.wait_for_function(f"location.hash === '#woche/{WOCHE}'")
    pg.wait_for_selector(f'{zeile} .rw-z.b.vor')
    check('Zurück in KW 43: Vorbestellung KW 44 im Verlauf (3) und im Text', pg.inner_text(f'{zeile} .rw-z.vor') == '3' and f'vorbestellt KW {int(naechste[5:])}: 3' in text(pg, f'{zeile} .rw-vtext'), text(pg, f'{zeile} .rw-vtext'))
    pg.screenshot(path=os.path.join(SH, 'rewe_woche_1280.png'), full_page=True)
    pg.click('#rw-w-heute'); pg.wait_for_function(f"location.hash === '#woche/{ABFRAGE}' && document.querySelector('#rw-w-titel').textContent.includes('KW {int(ABFRAGE[5:])}')")
    bsp = next(x for g in M.call(f'rewe_woche&kw={ABFRAGE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Beispielstadt')
    if bsp['dauerFaellig']:   # Dauerauftrag alle 2 Wochen ab KW 2: in geraden Wochen fällig
        pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") .rw-dauerbox')
        check('Abfragewoche: Dauerauftrag fällig → „wird zum Bestellschluss automatisch bestellt“, „Diese Woche anders“, „Dauerauftrag ändern“, keine Antwortknöpfe',
              'wird zum Bestellschluss automatisch bestellt' in text(pg, '.rw-zeile:has-text("Beispielstadt") .rw-dauerbox')
              and pg.is_visible('.rw-zeile:has-text("Beispielstadt") .rw-dauerbox [data-dauer-dlg]') and pg.locator('.rw-zeile:has-text("Beispielstadt") [data-s]').count() == 0)
        pg.click('.rw-zeile:has-text("Beispielstadt") .rw-dauerbox [data-offen]')
    else:
        pg.wait_for_selector(f'.rw-dkompakt [data-offen="{bsp["id"]}"]')
        check('Abfragewoche: Dauerauftrag nicht fällig → kompakt „Diese Woche keine Lieferung nach Dauerauftrag“ mit nächster Lieferung, keine volle Zeile',
              'Diese Woche keine Lieferung nach Dauerauftrag' in text(pg, '.rw-dkompakt') and f'nächste KW {int(bsp["dauerNaechste"][5:])}' in text(pg, '.rw-dkompakt')
              and pg.locator('.rw-zeile:has-text("Beispielstadt")').count() == 0, text(pg, '.rw-dkompakt'))
        pg.click(f'.rw-dkompakt [data-offen="{bsp["id"]}"]')
    pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-s="bestellt"]')
    check('„Diese Woche anders“ bzw. „trotzdem abfragen“: normale Antworten, „Markt pausiert“ statt „Pause“', 'Markt pausiert' in text(pg, '.rw-zeile:has-text("Beispielstadt") [data-s="pause"]'))
    bz = '.rw-zeile:has-text("Beispielstadt")'
    check('Telefon in der Zeile (Beispielstadt): erste Nummer als Link zum Anrufen, „+1“ für die weitere Nummer (Marktakte)',
          pg.locator(f'{bz} .rw-mtel').count() == 1 and pg.locator(f'{bz} .rw-mtelmehr').count() == 1
          and text(pg, f'{bz} .rw-mtel') == '0400 000001' and pg.get_attribute(f'{bz} .rw-mtel', 'href') == 'tel:0400000001'
          and text(pg, f'{bz} .rw-mtelmehr') == '+1' and '0400 000002' in pg.get_attribute(f'{bz} .rw-mtelmehr', 'title')
          and pg.get_attribute(f'{bz} .rw-mtelmehr', 'href') == '#markt/' + maerkte['Beispielstadt']['id'], text(pg, f'{bz} .rw-c-markt'))
    zeilen_daten = pg.evaluate("[...document.querySelectorAll('.rw-zeile .rw-mdaten')].map(d => { const lh = parseFloat(getComputedStyle(d).lineHeight); return Math.round(d.getBoundingClientRect().height / lh * 10) / 10; })")
    check('Adresse, Kd.-Nr. und Telefon in höchstens zwei Zeilen', bool(zeilen_daten) and max(zeilen_daten) <= 2.2, zeilen_daten)
    # Pop-up „Dauerauftrag“ aus „Meine Woche“ (Chip am Markt): schließt nur über × oder Abbrechen
    pg.click('.rw-zeile:has-text("Beispielstadt") [data-dauer-dlg]'); pg.wait_for_selector('#dlg-dauer[open] #dd-titel:has-text("Beispielstadt")')
    pg.mouse.click(5, 5)
    check('Pop-up aus „Meine Woche“: Beispielstadt, ein Klick daneben schließt nicht', pg.is_visible('#dlg-dauer[open]') and 'alle 2 Wochen' in text(pg, '#dlg-dauer [aria-pressed="true"][data-dd-rh]'))
    pg.click('#dlg-dauer .rw-dialogkopf [data-dd-zu]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    # Hinweis in der Marktkarte geändert (Revision +1), danach „Dauerauftrag ändern“ aus der Zeile: kein Konflikt mit der eigenen Änderung
    pg.click(f'{bz} .rw-mname'); pg.wait_for_selector('#dlg-karte[open] #kt-hinweis')
    hinweis_alt = pg.input_value('#kt-hinweis')
    pg.fill('#kt-hinweis', hinweis_alt + '\nRampe 2')
    pg.wait_for_function("document.querySelector('#kt-hstatus').textContent.includes('✓ gespeichert')", timeout=8000)
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-karte', state='hidden')
    pg.click(f'{bz} [data-dauer-dlg]'); pg.wait_for_selector('#dlg-dauer[open] #dd-titel:has-text("Beispielstadt")')
    pg.click('#dlg-dauer [data-dd-speichern]')
    pg.wait_for_function("!document.querySelector('#dlg-dauer').open || document.querySelector('#dd-meldung').textContent !== ''")
    check('Hinweis geändert, dann Dauerauftrag aus „Meine Woche“ gespeichert: ohne Konflikt mit sich selbst', pg.is_hidden('#dlg-dauer')
          and 'Rampe 2' in M.call('rewe_markt&id=' + maerkte['Beispielstadt']['id'])[1]['markt']['hinweis'], text(pg, '#dd-meldung') if pg.is_visible('#dlg-dauer') else '')
    if pg.is_visible('#dlg-dauer'):
        pg.click('#dlg-dauer .rw-dialogkopf [data-dd-zu]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-s="bestellt"]')
    # Antwort zurücksetzen (wieder offen): erster Klick fragt nach, zweiter setzt zurück; „Rückgängig“ holt sie zurück
    if not pg.locator('.rw-zeile:has-text("Beispielstadt") [data-zurueck]').count():
        pg.click('.rw-zeile:has-text("Beispielstadt") [data-s="kein"]'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-zurueck]')
    vor_reset = next(x for g in M.call(f'rewe_woche&kw={ABFRAGE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Beispielstadt')['antwort']
    pg.dblclick('.rw-zeile:has-text("Beispielstadt") [data-zurueck]'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-zurueck].frage')
    check('Zurücksetzen fragt erst nach (auch ein Doppelklick bestätigt nicht)', 'Wirklich zurücksetzen?' in text(pg, '.rw-zeile:has-text("Beispielstadt") [data-zurueck]'))
    pg.click('.rw-zeile:has-text("Beispielstadt") [data-zurueck]'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-zurueck]', state='detached')
    nach = next(x for g in M.call(f'rewe_woche&kw={ABFRAGE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Beispielstadt')['antwort']
    check('Antwort zurückgesetzt (wieder offen), Hinweis mit „Rückgängig“', nach is None and 'zurückgesetzt' in text(pg, '#rw-toast') and pg.is_visible('#rw-toast [data-rueck]'), nach)
    pg.click('#rw-toast [data-rueck]'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") [data-zurueck]')
    wieder = next(x for g in M.call(f'rewe_woche&kw={ABFRAGE}')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Beispielstadt')['antwort']
    check('„Rückgängig“ nach dem Zurücksetzen: vorige Antwort wieder da', wieder and wieder['status'] == vor_reset['status'] and wieder['mengen'] == vor_reset['mengen'], (vor_reset, wieder))
    # Marktakte mit Notiz
    pg.click('#rw-tabs [data-tab="maerkte"]'); pg.wait_for_selector('#rw-m-tabelle tbody tr')
    check('Märkte: nur eigene (2)', pg.locator('#rw-m-tabelle tbody tr').count() == 2 and pg.is_hidden('#rw-m-neu'))
    check('Märkte-Tabelle (1280 px): Zeilentrenner bündig – alle Zellen Tabellenzellen, gleiche Ober- und Unterkante (mit und ohne Dauerauftrag)',
          tabelle_buendig(pg, '#rw-m-tabelle') == [] and 'alle 2 Wochen' in text(pg, '#rw-m-tabelle tr:has-text("Beispielstadt") td[data-label="Dauerauftrag"]')
          and text(pg, '#rw-m-tabelle tr:has-text("Musterdorf") td[data-label="Dauerauftrag"]') == '—', tabelle_buendig(pg, '#rw-m-tabelle'))
    pg.click('#rw-m-tabelle tr:has-text("Beispielstadt")'); pg.wait_for_selector('.rw-heat')
    check('Marktakte: Adresse #markt/<id>, Jahre im Verlauf, Kennzahlen, Ansprechpartner', '#markt/' in pg.url and pg.locator('.rw-heat .jahr').count() >= 2
          and 'Frau Test' in text(pg, '#rw-akte') and 'Nur gereifte Ware' in text(pg, '#rw-akte'))
    letzte_ = pg.locator('#rw-akte .rw-zahlen div:has-text("Letzte Bestellung") b').inner_text()
    check('Marktakte: „Letzte Bestellung“ als KW n/JJJJ wie überall', re.fullmatch(r'KW \d{1,2}/\d{4}', letzte_) is not None, letzte_)
    pg.click('#rw-a-notiz'); pg.wait_for_selector('#dlg-notiz[open]')
    pg.select_option('#nz-art', 'telefonat'); pg.fill('#nz-text', 'Vac. Set angeboten'); pg.click('#nz-form button[type="submit"]')
    pg.wait_for_selector('#dlg-notiz[open]', state='hidden'); pg.wait_for_selector('.rw-verlaufsliste li:has-text("Vac. Set angeboten")')
    check('Notiz über die Eingabemaske', 'Telefonat' in text(pg, '.rw-verlaufsliste'))
    pg.click('#rw-a-bearbeiten'); pg.wait_for_selector('#dlg-markt[open]')
    check('Bearbeiten ohne Stammdaten (nur verwalten) und ohne Dauerauftrag (nur noch im Pop-up)', pg.is_hidden('#mk-stamm') and 'Dauerauftrag' not in text(pg, '#dlg-markt'))
    pg.select_option('#mk-tag', 'mi'); pg.click('#mk-form button[type="submit"]'); pg.wait_for_selector('#dlg-markt[open]', state='hidden')
    pg.wait_for_selector('.rw-kv:has-text("Mittwoch")')
    check('Abfragetag geändert', 'Mittwoch' in text(pg, '.rw-kv'))
    # nur das Raster der Akte zählen: die geschlossene Marktkarte (vorher für Beispielstadt geöffnet) behält ihres im DOM
    check('Marktakte: Dauerauftrag „… + 1 Filetkopf extra“, Wochenverlauf KW 2 „Bestellt 1 Roastbeef Dry Aged + 1 Filetkopf extra“',
          '1 Roastbeef Dry Aged + 1 Filetkopf extra' in text(pg, '.rw-kv') and pg.locator('#rw-akte .rw-heat i[title="KW 2: Bestellt 1 Roastbeef Dry Aged + 1 Filetkopf extra"]').count() == 1, text(pg, '.rw-kv'))
    pg.screenshot(path=os.path.join(SH, 'rewe_akte_1280.png'), full_page=True)
    pg.click('#rw-a-dauer'); pg.wait_for_selector('#dlg-dauer[open] #dd-titel:has-text("Beispielstadt")')
    check('Pop-up aus der Marktakte: „Dauerauftrag · Beispielstadt“', 'Dauerauftrag · Beispielstadt' in text(pg, '#dd-titel'))
    pg.click('#dlg-dauer .rw-ddfuss [data-dd-zu]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    # Reiter „Daueraufträge“: ruhige Liste mit Wochenleiste, Pop-up zum Ändern, Anlegen mit Marktsuche, Pause von–bis, Ende, beenden
    pg.click('#rw-tabs [data-tab="dauer"]'); pg.wait_for_selector('#rw-d-liste [data-dauer]')
    check('Daueraufträge: Beispielstadt alle 2 Wochen, Menge, Wochenleiste mit 8 Wochen, Zusammenfassung, Filter „KW n fällig“', pg.locator('#rw-d-liste [data-dauer]').count() == 1
          and 'alle 2 Wochen' in text(pg, '#rw-d-liste') and '1 Roastbeef Dry Aged + 1 Filetkopf extra' in text(pg, '#rw-d-liste') and pg.locator('#rw-d-liste [data-dauer] .rw-dwz').count() == 8
          and 'aktiv' in text(pg, '#rw-d-sub') and '#dauer' in pg.url and f'KW {int(ABFRAGE[5:])} fällig' in text(pg, '#rw-d-filter'), text(pg, '#rw-d-liste'))
    pg.click('#rw-d-liste [data-dauer]:has-text("Beispielstadt")'); pg.wait_for_selector('#dlg-dauer[open] [data-dd-rh]')
    check('Pop-up „Dauerauftrag“: Titel, sechs Rhythmen (1–4, 6, 8 Wochen), Lieferwochen, Vorschau', 'Beispielstadt' in text(pg, '#dd-titel') and pg.locator('#dlg-dauer [data-dd-rh]').count() == 6
          and 'alle 8 Wochen' in text(pg, '#dlg-dauer .rw-ddrh') and pg.locator('#dlg-dauer [data-dd-ab]').count() == 12 and 'Nächste Lieferungen' in text(pg, '#dd-vorschau'))
    dfk = '#dlg-dauer .rw-menge.extra'
    check('Pop-up: Mengeneingabe „Filetkopf extra“ mit Hinweis (nur dort), Menge wie gespeichert (1)', pg.locator(dfk).count() == 1 and 'Filetkopf extra' in text(pg, dfk)
          and 'zusätzlich – 1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei' in text(pg, dfk) and pg.locator('#dlg-dauer .rw-mextra').count() == 1
          and pg.input_value('#dlg-dauer [data-dd-mzahl="fk"]') == '1' and pg.get_attribute('#dlg-dauer [data-dd-mzahl="fk"]', 'aria-label') == 'Filetkopf extra: Menge', text(pg, '#dlg-dauer .rw-mengen-eingabe'))
    pg.mouse.click(5, 5)
    check('Pop-up: ein Klick daneben schließt nicht (Escape schließt wie überall, Prüfung „einheit“)', pg.is_visible('#dlg-dauer[open]'))
    pg.click('#dlg-dauer [data-dd-rh="1"]'); pg.wait_for_selector('#dlg-dauer [data-dd-rh="1"][aria-pressed="true"]')
    pg.click('#dlg-dauer [data-dd-menge="rb"][data-d="1"]'); pg.wait_for_function("document.querySelector('#dlg-dauer [data-dd-mzahl=\"rb\"]').value === '2'")
    pg.evaluate("document.querySelector('#rw-toast').textContent = ''")
    pg.fill('#dlg-dauer [data-dd-mzahl="rb"]', '1,5'); pg.press('#dlg-dauer [data-dd-mzahl="rb"]', 'Tab')
    pg.wait_for_function("document.querySelector('#rw-toast').textContent !== '' || document.querySelector('#dlg-dauer [data-dd-mzahl=\"rb\"]').value !== '1,5'")
    check('Pop-up: „1,5“ im Mengenfeld → Hinweis, Menge bleibt 2 (nicht 15)', pg.input_value('#dlg-dauer [data-dd-mzahl="rb"]') == '2'
          and 'ganze Stückzahl' in text(pg, '#rw-toast'), (pg.input_value('#dlg-dauer [data-dd-mzahl="rb"]'), text(pg, '#rw-toast')))
    pg.screenshot(path=os.path.join(SH, 'rewe_dauer_1280.png'))
    pg.click('#dlg-dauer [data-dd-speichern]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    pg.wait_for_selector('#rw-d-liste [data-dauer]:has-text("Beispielstadt"):has-text("jede Woche")')
    bd = next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Beispielstadt')['dauer']
    check('Dauerauftrag geändert: jede Woche, 2 Roastbeef + 1 Filetkopf', bd['rhythmus'] == 1 and bd['mengen'] == {'rb': 2, 'fk': 1}, bd)
    bsp_id = next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Beispielstadt')['id']
    check('Verlauf der Marktakte: „Dauerauftrag jede Woche · 2 Roastbeef Dry Aged + 1 Filetkopf extra“',
          any('jede Woche · 2 Roastbeef Dry Aged + 1 Filetkopf extra' in n['text'] for n in M.call('rewe_markt&id=' + bsp_id)[1]['notizen']))
    pg.click('#rw-d-neu'); pg.wait_for_selector('#dlg-dauer[open] #dd-suche')
    check('Anlegen: Speichern erst nach der Marktwahl', pg.is_disabled('#dlg-dauer [data-dd-speichern]'))
    pg.fill('#dd-suche', 'muster'); pg.wait_for_selector('#dd-maerkte [data-dd-markt]')
    check('Marktsuche beim Anlegen: nur eigene Märkte ohne Dauerauftrag (Musterdorf)', pg.locator('#dd-maerkte [data-dd-markt]').count() == 1 and 'Musterdorf' in text(pg, '#dd-maerkte'))
    pg.click('#dd-maerkte [data-dd-markt]'); pg.wait_for_selector('#dd-titel:has-text("Musterdorf")')
    pg.click('#dlg-dauer [data-dd-rh="4"]'); pg.wait_for_selector('#dlg-dauer [data-dd-rh="4"][aria-pressed="true"]')
    pg.check('#dd-pause'); pg.wait_for_selector('#dd-pvon')
    pg.select_option('#dd-pvon', kw_plus(ABFRAGE, 4)); pg.wait_for_selector('#dd-pbis'); pg.select_option('#dd-pbis', kw_plus(ABFRAGE, 5))
    pg.check('#dd-ende'); pg.wait_for_selector('#dd-bis'); pg.select_option('#dd-bis', kw_plus(ABFRAGE, 20))
    pg.wait_for_function("document.querySelector('#dd-vorschau').textContent.includes('Pause') && document.querySelector('#dd-vorschau').textContent.includes('endet nach')")
    check('Vorschau mit Pause (bis einschließlich) und Ende', 'bis einschließlich' in text(pg, '#dlg-dauer') and 'läuft bis einschließlich' in text(pg, '#dlg-dauer'), text(pg, '#dd-vorschau'))
    pg.click('#dlg-dauer [data-dd-speichern]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
    pg.wait_for_selector('#rw-d-liste [data-dauer]:has-text("Musterdorf"):has-text("alle 4 Wochen")')
    md = next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Musterdorf')['dauer']
    check('Neuer Dauerauftrag: Musterdorf alle 4 Wochen, Pause von–bis einschließlich, läuft bis', md['rhythmus'] == 4 and md['pauseVon'] == kw_plus(ABFRAGE, 4)
          and md['pauseBis'] == kw_plus(ABFRAGE, 5) and md['bis'] == kw_plus(ABFRAGE, 20) and pg.locator('#rw-d-liste [data-dauer]').count() == 2, md)
    mdm = next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Musterdorf')
    check('Verlauf der Marktakte nennt Rhythmus, Pause und Ende', any('alle 4 Wochen' in n['text'] and 'bis einschließlich' in n['text'] and 'läuft bis einschließlich' in n['text']
          for n in M.call('rewe_markt&id=' + mdm['id'])[1]['notizen']))
    pg.click('#rw-d-filter [data-df="pause"]'); pg.wait_for_function("document.querySelectorAll('#rw-d-liste [data-dauer]').length === 1")
    check('Filter „Pausiert“: auch eine geplante Pause (Musterdorf)', 'Musterdorf' in text(pg, '#rw-d-liste') and 'Pause' in text(pg, '#rw-d-liste'))
    pg.click('#rw-d-filter [data-df=""]'); pg.wait_for_function("document.querySelectorAll('#rw-d-liste [data-dauer]').length === 2")
    pg.click('#rw-d-liste [data-dauer]:has-text("Musterdorf")'); pg.wait_for_selector('#dlg-dauer[open] [data-dd-ende]')
    pg.dblclick('#dlg-dauer [data-dd-ende]'); pg.wait_for_selector('#dlg-dauer [data-dd-ende]:has-text("Wirklich beenden?")')   # ein Doppelklick bestätigt nicht
    pg.click('#dlg-dauer [data-dd-ende]'); pg.wait_for_selector('#rw-d-liste [data-dauer]:has-text("Musterdorf")', state='detached')
    check('Dauerauftrag beendet (Rückfrage mit zweitem Klick)', next(m for m in M.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Musterdorf')['dauer']['rhythmus'] == 0)
    # Folgewoche: Beispielstadt (jetzt jede Woche) wird automatisch bestellt – zählt als erledigt, Kachel filtert auf diese Märkte
    KWN = kw_plus(ABFRAGE, 1)
    pg.goto(B + f'/module/rewe/#woche/{KWN}'); pg.wait_for_selector('#rw-w-kpis [data-kpi-dauer]')
    pg.click('#rw-w-filter [data-f="offen"]'); pg.wait_for_selector('#rw-w-filter [data-f="offen"][aria-pressed="true"]')
    check('Folgewoche, Filter „Offen“: automatisch bestellter Dauerauftrag ist erledigt (nicht in der Liste), Kachel „Daueraufträge diese Woche: 1 · automatisch“',
          pg.locator('.rw-zeile:has-text("Beispielstadt")').count() == 0 and '1' in text(pg, '#rw-w-kpis [data-kpi-dauer] b')
          and 'automatisch bestellt' in text(pg, '#rw-w-kpis [data-kpi-dauer]'), text(pg, '#rw-w-kpis'))
    pg.click('#rw-w-kpis [data-kpi-dauer]'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt") .rw-dauerbox')
    check('Klick auf die Kachel: nur Märkte mit Dauerauftrag, Kasten „wird zum Bestellschluss automatisch bestellt“ mit „Diese Woche anders“',
          pg.get_attribute('#rw-w-kpis [data-kpi-dauer]', 'aria-pressed') == 'true' and pg.locator('.rw-zeile').count() == 1
          and 'Dauerauftrag KW' in text(pg, '.rw-dauerbox') and 'wird zum Bestellschluss automatisch bestellt' in text(pg, '.rw-dauerbox')
          and pg.is_visible('.rw-dauerbox [data-offen]') and pg.locator('.rw-zeile:has-text("Beispielstadt") .rw-z.d.jetzt').count() == 1)
    check('Dauerauftrag-Kasten: „2 Roastbeef Dry Aged + 1 Filetkopf extra“', '2 Roastbeef Dry Aged + 1 Filetkopf extra' in text(pg, '.rw-dauerbox'), text(pg, '.rw-dauerbox'))
    pg.screenshot(path=os.path.join(SH, 'rewe_dauer_woche_1280.png'), full_page=True)
    pg.click('#rw-w-kpis [data-kpi-dauer]'); pg.wait_for_selector('#rw-w-filter [data-f="offen"][aria-pressed="true"]')
    check('erneuter Klick: wieder Filter „Offen“', pg.get_attribute('#rw-w-kpis [data-kpi-dauer]', 'aria-pressed') == 'false')
    ctx.close()

    ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10')
    pg.wait_for_selector('.rw-gruppe, .rw-leer')
    check('Leitung: alle Reiter, Listenwahl', pg.is_visible('#rw-tabs [data-tab="zuweisung"]') and pg.is_visible('#rw-tabs [data-tab="abschluss"]') and pg.is_visible('#rw-w-wer'))
    pg.select_option('#rw-w-wer', '*'); pg.wait_for_function("document.querySelector('#rw-w-titel').textContent.startsWith('Alle Listen')")
    pg.click('#rw-tabs [data-tab="zuweisung"]'); pg.wait_for_selector('#rw-z-tabelle tbody tr [data-wahl]')
    check('Zuweisung: Tabelle mit bündigen Zeilentrennern', tabelle_buendig(pg, '#rw-z-tabelle') == [], tabelle_buendig(pg, '#rw-z-tabelle'))
    check('Zuweisung: Team-Karten, alle Märkte', pg.locator('#rw-z-personen [data-person]').count() >= 4 and pg.locator('#rw-z-tabelle [data-wahl]').count() == 4)
    pg.check('#rw-z-tabelle tr:has-text("Neustadt") [data-wahl]'); pg.wait_for_selector('#rw-z-bulk:not([hidden])')
    pg.select_option('#rw-z-nutzer', ids['evi']); pg.fill('#rw-z-ab', ABFRAGE); pg.click('#rw-z-los')
    pg.wait_for_selector('#rw-z-tabelle tr:has-text("Neustadt"):has-text("Evi Eins")')
    check('Zuweisung über die Oberfläche: Neustadt → Evi', any(m['ort'] == 'Neustadt' and m['zustaendigName'] == 'Evi Eins' for m in LE.call('rewe_maerkte')[1]['maerkte']))
    pg.screenshot(path=os.path.join(SH, 'rewe_zuweisung_1280.png'), full_page=True)
    # Team: Entfernen mit Märkten nur Hinweis, sonst zweiter Klick; Hinzufügen über die Auswahl
    karte, mark_knopf = f'#rw-z-personen [data-person="{ids["pia"]}"]', f'#rw-z-personen [data-person="{ids["mark"]}"] [data-entfernen]'
    check('Zuweisung: Karte „Mitarbeiter hinzufügen“, Pia „im Modul ergänzt“, Mark mit Märkten nicht entfernbar', pg.is_visible('#rw-z-kandidat') and pg.is_visible('#rw-z-ergaenzen')
          and 'im Modul ergänzt' in text(pg, karte) and pg.get_attribute(mark_knopf, 'aria-disabled') == 'true', text(pg, '#rw-z-personen'))
    pg.click(mark_knopf, force=True); pg.wait_for_selector('#rw-toast.zeigen.fehler')
    check('Entfernen mit Märkten: Hinweis „erst … umverteilen“, Mark bleibt', 'umverteilen' in text(pg, '#rw-toast') and pg.is_visible(mark_knopf), text(pg, '#rw-toast'))
    pg.dblclick(f'{karte} [data-entfernen]'); pg.wait_for_selector(f'{karte} [data-entfernen].frage')
    check('Entfernen fragt erst nach (auch beim Doppelklick, im Seitenstil, kein Browser-Dialog)', 'Wirklich entfernen?' in text(pg, f'{karte} [data-entfernen]') and 'keine REWE-Listen mehr' in text(pg, karte))
    pg.screenshot(path=os.path.join(SH, 'rewe_team_entfernen_1280.png'))
    pg.click(f'{karte} [data-entfernen]'); pg.wait_for_selector(karte, state='detached')
    check('Pia entfernt: Karte weg, in der Auswahl „Mitarbeiter hinzufügen“, nicht mehr in der Personenauswahl', pg.locator(f'#rw-z-kandidat option[value="{ids["pia"]}"]').count() == 1
          and pg.locator(f'#rw-z-nutzer option[value="{ids["pia"]}"]').count() == 0 and 'Pia Plus' not in namen(LE.call('rewe_start')[1]['personen']))
    pg.select_option('#rw-z-kandidat', ids['pia']); pg.click('#rw-z-ergaenzen'); pg.wait_for_selector(karte)
    check('Pia wieder hinzugefügt (Karte, Personenauswahl der Zuweisung, Hinweis)', 'Pia Plus' in pg.text_content(karte) and pg.locator(f'#rw-z-nutzer option[value="{ids["pia"]}"]').count() == 1
          and 'ist jetzt im Team' in text(pg, '#rw-toast') and person('Pia Plus').get('ergaenzt') is True)
    pg.screenshot(path=os.path.join(SH, 'rewe_team_1280.png'), full_page=True)
    pg.goto(B + f'/module/rewe/#abschluss/{WOCHE}'); pg.wait_for_selector('.rw-schritte')
    check('Wochenabschluss: Vorschau-Tabelle mit bündigen Zeilentrennern', tabelle_buendig(pg, '#rw-a-inhalt .rw-tabelle') == [], tabelle_buendig(pg, '#rw-a-inhalt .rw-tabelle'))
    check('Wochenabschluss: Schritte, Vorschau mit Aufträgen', pg.locator('.rw-schritte li').count() == 4 and 'Vorschau Excel für WinAB' in text(pg, '#rw-a-inhalt'))
    with pg.expect_download() as dl:
        pg.click('#rw-a-export')
    check('Excel über die Oberfläche (KW 43, Bestellung aus der Oberfläche)', dl.value.suggested_filename == 'REWE_WinAB_2026_KW43.xlsx', dl.value.suggested_filename)
    pg.wait_for_selector('#rw-a-erfasst:not([hidden])')
    pg.screenshot(path=os.path.join(SH, 'rewe_abschluss_1280.png'), full_page=True)
    pg.goto(B + f'/module/rewe/#abschluss/{kw_plus(ABFRAGE, 1)}'); pg.wait_for_selector('.rw-schritte')
    pg.wait_for_function(f"document.querySelector('#rw-a-titel').textContent.includes('KW {int(kw_plus(ABFRAGE, 1)[5:])}')")
    try:   # der Titel steht schon vor dem Laden – auf den Inhalt der neuen Woche warten
        pg.wait_for_function("document.querySelector('#rw-a-inhalt').innerText.includes('werden automatisch bestellt')", timeout=8000)
    except Exception:
        pass
    check('Wochenabschluss vor dem Bestellschluss: Daueraufträge „werden automatisch bestellt“, Excel trotzdem möglich (bestellt sie dabei)',
          'werden automatisch bestellt' in text(pg, '#rw-a-inhalt') and pg.is_enabled('#rw-a-export'), text(pg, '#rw-a-inhalt')[:300])
    pg.goto(B + '/module/rewe/#abschluss/2026-02')   # KW 2: Bestellung aus dem Datenpaket (1 Roastbeef + 1 Filetkopf)
    ok = warte_auf(pg, "document.querySelector('#rw-a-inhalt').innerText.includes('Filetkopf extra') && !!document.querySelector('#rw-a-inhalt .rw-tabelle')")
    check('Wochenabschluss mit einem Markt: „1 Auftrag“ in der Einzahl', text(pg, '#rw-a-inhalt .rw-panelkopf .rw-chip').startswith('1 Auftrag ·'), text(pg, '#rw-a-inhalt .rw-panelkopf .rw-chip'))
    check('Wochenabschluss: Vorschau (Spalte Artikel) und Kennzahl „Stück gesamt“ mit „Filetkopf extra“, Menge wie gespeichert (1)', ok and 'Filetkopf extra' in text(pg, '#rw-a-inhalt .rw-tabelle')
          and '1 Filetkopf extra' in text(pg, '#rw-a-inhalt .rw-kpis') and '1 Roastbeef Dry Aged' in text(pg, '#rw-a-inhalt .rw-kpis'), text(pg, '#rw-a-inhalt')[:600])
    pg.click('#rw-tabs [data-tab="einstellungen"]'); pg.wait_for_selector('#rw-e-lw tbody tr')
    pg.wait_for_selector('#rw-e-art tr[data-art="fk"] [data-f="extra"]')
    check('Einstellungen: Artikel mit „extra“ und „Hinweis bei der Eingabe“ (Filetkopf vorbelegt)', pg.is_checked('#rw-e-art tr[data-art="fk"] [data-f="extra"]')
          and not pg.is_checked('#rw-e-art tr[data-art="rb"] [data-f="extra"]')
          and pg.input_value('#rw-e-art tr[data-art="fk"] [data-f="extraHinweis"]') == '1 Filetkopf ist bei jedem Roastbeef Dry Aged schon dabei')
    namen = json.loads(json.dumps(PAKET).replace('"Liste A"', '"Liste Mark"').replace('"Liste B"', '"Evi"'))
    pg.set_input_files('#rw-e-datei', files=[{'name': 'paket.json', 'mimeType': 'application/json', 'buffer': json.dumps(namen).encode()}])
    pg.wait_for_selector('#rw-e-vorschau .rw-vorschau')
    wahl = {s.get_attribute('data-liste'): s.input_value() for s in pg.locator('#rw-e-vorschau [data-liste]').all()}
    check('Einstellungen: Lieferwege, Artikel, Datenpaket-Vorschau mit Listen-Zuordnung', pg.locator('#rw-e-lw tbody tr').count() == 3
          and len(wahl) == 3 and pg.is_visible('#rw-e-ersetzen'), wahl)
    check('Datenpaket: Listen nach Vornamen vorgeschlagen („Liste Mark“ → Mark, „Evi“ → Evi, „Liste C“ → niemand)',
          wahl == {'Evi': ids['evi'], 'Liste C': '', 'Liste Mark': ids['mark']} and '2 Listen wurden' in text(pg, '#rw-e-vorschlag'), wahl)
    pg.screenshot(path=os.path.join(SH, 'rewe_einstellungen_1280.png'), full_page=True)
    ctx.close()

    # ── Suche in „Meine Woche“ (Wunsch des Inhabers 12.11.2026): groß, immer über alle Listen, nur Lager mit Treffern ──
    wa = {x['ort']: x for g in LE.call(f'rewe_woche&kw={ABFRAGE}&wer=*')[1]['woche']['gruppen'] for x in g['maerkte']}
    check('Suche – Ausgangslage: Beispielstadt (Mark, Nordheim) beantwortet = erledigt, Neustadt (Evi) direkt', wa['Beispielstadt']['antwort'] is not None
          and wa['Beispielstadt']['lieferweg'] == 'nordlager' and wa['Neustadt']['lieferweg'] == 'direkt' and wa['Neustadt']['zustaendigName'] == 'Evi Eins', {o: x['zustaendigName'] for o, x in wa.items()})
    gruppen = lambda pg: pg.eval_on_selector_all('#rw-w-gruppen .rw-gruppe', 'els => els.map(e => e.dataset.gruppe)')
    zeilen = lambda pg: pg.eval_on_selector_all('#rw-w-gruppen .rw-zeile .rw-mname', 'els => els.map(e => e.textContent.trim())')
    ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10', pfad=f'/module/rewe/#woche/{ABFRAGE}', ziel='#rw-w-gruppen .rw-leer')
    breite_suche = pg.evaluate("document.querySelector('#rw-w-suche').getBoundingClientRect().width")
    check('Suchfeld groß (≥ 500 px bei 1280), mit Lupe, × erst mit Text, Hinweis verborgen', breite_suche >= 500 and pg.is_visible('.rw-suche > .i')
          and pg.is_hidden('#rw-w-suche-leeren') and pg.is_hidden('#rw-w-suchinfo') and 'Keine Märkte in dieser Liste' in text(pg, '#rw-w-gruppen'), breite_suche)
    pg.fill('#rw-w-suche', 'beispielstadt'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt")')
    check('Leitung (eigene Liste leer): Suche findet Marks Markt in allen Listen – nur das Lager mit Treffer, „1 Treffer“, Zuständig sichtbar',
          gruppen(pg) == ['nordlager'] and zeilen(pg) == ['Beispielstadt'] and '1 Treffer' in text(pg, '.rw-gruppe .rw-gzahl')
          and 'Suche in allen Listen · 1 Treffer' in text(pg, '#rw-w-suchinfo') and 'Mark Markt' in text(pg, '.rw-zeile:has-text("Beispielstadt") .rw-hinweise'), (gruppen(pg), zeilen(pg)))
    check('… erledigter Markt trotz Filter „Offen“ gefunden, Filter ruht, × sichtbar', pg.is_visible('.rw-zeile.erledigt:has-text("Beispielstadt")')
          and pg.get_attribute('#rw-w-filter [data-f="offen"]', 'aria-pressed') == 'true' and 'ruht' in pg.get_attribute('#rw-w-filter', 'class')
          and pg.is_visible('#rw-w-suche-leeren') and 'Alle Märkte dieser Gruppe' not in text(pg, '#rw-w-gruppen'))
    pg.screenshot(path=os.path.join(SH, 'rewe_suche_1280.png'), full_page=True)
    pg.fill('#rw-w-suche', 'Neustadt'); pg.wait_for_function("document.querySelector('#rw-w-suchinfo').textContent.includes('1 Treffer') && !!document.querySelector('.rw-zeile[data-id] .rw-mname') && document.querySelector('.rw-zeile .rw-mname').textContent.includes('Neustadt')")
    check('Suche „Neustadt“: nur Direktbelieferung, Lager Nordheim ausgeblendet', gruppen(pg) == ['direkt'] and zeilen(pg) == ['Neustadt'], (gruppen(pg), zeilen(pg)))
    pg.fill('#rw-w-suche', '40000001'); pg.wait_for_function("[...document.querySelectorAll('.rw-zeile .rw-mname')].map(e => e.textContent.trim()).join() === 'Beispielstadt'")
    check('Suche nach der REWE-Marktnummer findet den Markt', gruppen(pg) == ['nordlager'])
    pg.fill('#rw-w-suche', 'Stillhausen'); pg.wait_for_selector('#rw-ruhend[open] .rw-mname:has-text("Stillhausen")')
    check('ruhender Markt: nur „Ruhende Märkte“ (aufgeklappt, 1 Treffer), keine Lager', gruppen(pg) == [] and '1 Treffer' in text(pg, '#rw-ruhend summary'))
    check('Ruhende Märkte: Tabelle mit bündigen Zeilentrennern (Hinweis-Spalte)', tabelle_buendig(pg, '#rw-ruhend table') == [], tabelle_buendig(pg, '#rw-ruhend table'))
    pg.fill('#rw-w-suche', 'Gibtsnichtdorf'); pg.wait_for_selector('#rw-w-keintreffer')
    check('kein Treffer: Hinweis „Kein Markt gefunden“, keine Lager', 'Kein Markt gefunden' in text(pg, '#rw-w-keintreffer') and gruppen(pg) == [] and pg.locator('#rw-ruhend').count() == 0
          and 'Suche in allen Listen · 0 Treffer' in text(pg, '#rw-w-suchinfo'))
    pg.click('#rw-w-suche-leeren'); pg.wait_for_selector('#rw-w-suchinfo', state='hidden')
    check('× leert: eigene (leere) Liste wieder, Filter wieder aktiv, Fokus im Feld', pg.input_value('#rw-w-suche') == '' and 'Keine Märkte in dieser Liste' in text(pg, '#rw-w-gruppen')
          and 'ruht' not in pg.get_attribute('#rw-w-filter', 'class') and pg.evaluate("document.activeElement.id") == 'rw-w-suche' and pg.is_hidden('#rw-w-suche-leeren'))
    pg.select_option('#rw-w-wer', ids['mark']); pg.wait_for_function("document.querySelector('#rw-w-titel').textContent.startsWith('Mark Markt')")
    pg.wait_for_selector('.rw-gruppe')
    vor = zeilen(pg)
    pg.fill('#rw-w-suche', 'neustadt'); pg.wait_for_function("[...document.querySelectorAll('.rw-zeile .rw-mname')].map(e => e.textContent.trim()).join() === 'Neustadt'")
    check('Liste von Mark gewählt: Suche findet trotzdem Evis Markt (alle Listen)', gruppen(pg) == ['direkt'] and 'Mark Markt' in text(pg, '#rw-w-titel'))
    pg.fill('#rw-w-suche', ''); pg.wait_for_selector('#rw-w-suchinfo', state='hidden')
    check('Suchfeld geleert: Liste von Mark mit Filter „Offen“ wie vorher (erledigte Beispielstadt nicht sichtbar)', zeilen(pg) == vor and 'Beispielstadt' not in vor
          and gruppen(pg) == ['nordlager'], (vor, zeilen(pg)))
    ctx.close()

    ctx, pg = anmelden('mark', 'Laden-Konto-22', '198.51.100.11', pfad=f'/module/rewe/#woche/{ABFRAGE}', ziel='.rw-gruppe')
    anfragen = []
    pg.on('request', lambda r: anfragen.append(r.url) if 'rewe_woche' in r.url else None)
    pg.fill('#rw-w-suche', 'Neustadt'); pg.wait_for_selector('#rw-w-keintreffer')
    check('ohne „alle Listen“: Suche nur in den eigenen Märkten – Evis Markt nicht gefunden, kein Abruf anderer Listen',
          'Suche in Ihren Märkten · 0 Treffer' in text(pg, '#rw-w-suchinfo') and not any('wer=' in u for u in anfragen), anfragen)
    pg.fill('#rw-w-suche', 'Beispielstadt'); pg.wait_for_selector('.rw-zeile.erledigt:has-text("Beispielstadt")')
    check('ohne „alle Listen“: eigener erledigter Markt trotz „Offen“ gefunden', zeilen(pg) == ['Beispielstadt'] and gruppen(pg) == ['nordlager'])
    pg.keyboard.press('Escape'); pg.wait_for_selector('#rw-w-suchinfo', state='hidden')
    check('Escape leert die Suche, Filter „Offen“ gilt wieder', 'Beispielstadt' not in zeilen(pg) and pg.input_value('#rw-w-suche') == '')
    ctx.close()

    for thema in ('light', 'dark'):
        ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10', 390, thema, 844, pfad=f'/module/rewe/#woche/{ABFRAGE}', ziel='#rw-w-gruppen .rw-leer')
        pg.fill('#rw-w-suche', 'Beispielstadt'); pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt")')
        r_ = pg.evaluate("(() => { const r = document.querySelector('#rw-w-suche').getBoundingClientRect(); return [r.width, r.left, innerWidth]; })()")
        check(f'390px {thema}: Suchfeld in voller Breite, Treffer ohne waagerechtes Scrollen', r_[0] >= r_[2] - 2 * 16 - 2 and r_[1] <= 17
              and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), r_)
        pg.screenshot(path=os.path.join(SH, f'rewe_suche_390_{thema}.png'), full_page=True)
        ctx.close()

    for breite, thema in ((390, 'light'), (390, 'dark'), (1280, 'dark')):
        ctx, pg = anmelden('mark', 'Laden-Konto-22', '198.51.100.11', breite, thema, 844 if breite < 500 else 900, pfad=f'/module/rewe/#woche/{WOCHE}')
        pg.wait_for_selector('.rw-gruppe')
        breit = []
        for ziel, warte in ((f'#woche/{WOCHE}', '.rw-gruppe'), ('#dauer', '#rw-d-liste [data-dauer]'), ('#maerkte', '#rw-m-tabelle tbody tr'), ('#markt/' + maerkte['Beispielstadt']['id'], '.rw-heat')):
            pg.goto(B + '/module/rewe/' + ziel); pg.wait_for_selector(warte)
            if not pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'):
                breit.append(ziel)
            if breite == 390:
                pg.screenshot(path=os.path.join(SH, f'rewe_{ziel.split("/")[0][1:]}_{breite}_{thema}.png'), full_page=True)
        check(f'{breite}px {thema}: kein waagerechtes Scrollen', not breit, breit)
        if breite == 390:   # kompakte Marktzeilen am Handy (Inhaber 12.11.2026); vorher Beispielstadt 440 px, Musterdorf 711 px
            pg.goto(B + f'/module/rewe/#woche/{WOCHE}'); pg.wait_for_selector('.rw-gruppe')
            pg.click('#rw-w-filter [data-f="alle"]'); pg.click('.rw-dkm:text-is("Beispielstadt")')   # Dauerauftrag seit KW 43 geändert, dort nicht fällig: trotzdem abfragen
            pg.wait_for_selector('.rw-zeile:has-text("Beispielstadt")')
            h390 = pg.evaluate("[...document.querySelectorAll('.rw-zeile')].map(z => [z.querySelector('.rw-mname').textContent, Math.round(z.getBoundingClientRect().height), Math.round(Math.min(...[...z.querySelectorAll('.rw-seg.antwort button')].map(k => k.getBoundingClientRect().height), 99))])")
            check(f'{breite}px {thema}: Marktzeilen kompakt (höchstens {HOEHE390_GRENZE} px, vorher 440/711), Antwortknöpfe mind. 40 px, ohne waagerechtes Scrollen',
                  {n for n, _, _ in h390} == set(HOEHE390_GRENZE) and all(h <= HOEHE390_GRENZE[n] for n, h, _ in h390) and min(k for _, _, k in h390) >= 40 and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), h390)
            pg.screenshot(path=os.path.join(SH, f'rewe_woche_kompakt_{breite}_{thema}.png'))
            pg.click('#rw-w-filter [data-f="offen"]')
            kw_ = pg.evaluate("""() => { const w = document.createTreeWalker(document.querySelector('#rw-w-titel'), NodeFilter.SHOW_TEXT), z = []; let n;
              while ((n = w.nextNode())) for (let i = 0; i < n.length; i++) { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1); z.push([n.data[i], Math.round(r.getBoundingClientRect().top)]); }
              const t = z.map((x) => x[0]).join(''), a = t.indexOf('KW '); return [t, z[a][1], z[t.length - 1][1]]; }""")
            check(f'{breite}px {thema}: „KW“ und Nummer stehen im Titel in einer Zeile', kw_[1] == kw_[2], kw_)
            pg.goto(B + '/module/rewe/#dauer'); pg.wait_for_selector('#rw-d-liste [data-dauer]'); pg.get_by_role('button', name='Neuer Dauerauftrag').click(); pg.wait_for_selector('#dlg-dauer[open] #dd-suche')
            y_ = pg.evaluate("['#dd-titel', '#dd-suche'].map((s) => Math.round(document.querySelector(s).getBoundingClientRect().top))")
            check(f'{breite}px {thema}: „Neuer Dauerauftrag“ – das Suchfeld steht unter der Überschrift', y_[0] < y_[1], y_)
            pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-dauer', state='hidden')
        pg.goto(B + '/module/rewe/#dauer'); pg.wait_for_selector('#rw-d-liste [data-dauer]')
        pg.click('#rw-d-liste [data-dauer] >> nth=0'); pg.wait_for_selector('#dlg-dauer[open] [data-dd-rh]')
        lage = pg.evaluate("(() => { const d = document.querySelector('#dlg-dauer'), r = d.getBoundingClientRect(); return [d.scrollWidth - d.clientWidth, Math.round(r.left), Math.round(r.right), Math.round(r.bottom), innerWidth, innerHeight]; })()")
        check(f'{breite}px {thema}: Pop-up „Dauerauftrag“ ohne seitliches Scrollen' + (', am Handy als Blatt von unten' if breite <= 560 else ''),
              lage[0] <= 1 and lage[2] <= lage[4] + 1 and (breite > 560 or (lage[1] <= 0 and lage[2] >= lage[4] - 1 and lage[3] >= lage[5] - 1)), lage)
        if breite == 390:
            pg.screenshot(path=os.path.join(SH, f'rewe_dauer_popup_{breite}_{thema}.png'))
            hin = pg.evaluate("(() => { const e = document.querySelector('#dlg-dauer .rw-menge.extra .rw-mextra'); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.width), innerWidth]; })()")
            check(f'{breite}px {thema}: „Filetkopf extra“ mit Hinweis im Pop-up sichtbar, nichts ragt heraus', bool(hin) and hin[0] >= 0 and hin[1] <= hin[3] and hin[2] > 0
                  and pg.is_visible('#dlg-dauer .rw-mextra') and 'Filetkopf extra' in text(pg, '#dlg-dauer .rw-menge.extra'), hin)
        pg.click('#dlg-dauer .rw-dialogkopf [data-dd-zu]'); pg.wait_for_selector('#dlg-dauer', state='hidden')
        # Suche: am Handy (≤ 560 px) Kennzahlen und „Bestellungen KW …“ aus, damit die Treffer direkt unter dem Feld stehen
        pg.goto(B + f'/module/rewe/#woche/{WOCHE}'); pg.wait_for_selector('#rw-w-bestellt .rw-bestellt')
        handy, sichtbar_ = breite <= 560, lambda: (pg.is_visible('#rw-w-kpis'), pg.is_visible('#rw-w-bestellt .rw-bestellt'))
        vorher_ = sichtbar_()
        pg.fill('#rw-w-suche', 'Musterdorf'); pg.wait_for_selector('#rw-w-suchinfo:not([hidden])'); pg.wait_for_selector('.rw-zeile:has-text("Musterdorf")')
        waehrend = sichtbar_()
        abstand = pg.evaluate("document.querySelector('.rw-gruppe').getBoundingClientRect().top - document.querySelector('#rw-w-suche').getBoundingClientRect().bottom")
        if handy:
            pg.screenshot(path=os.path.join(SH, f'rewe_suche_handy_{breite}_{thema}.png'))
        pg.click('#rw-w-suche-leeren'); pg.wait_for_selector('#rw-w-suchinfo', state='hidden')
        check(f'{breite}px {thema}: Kennzahlen und „Bestellungen“ ' + ('während der Suche aus, Treffer direkt unter dem Feld' if handy else 'auch während der Suche sichtbar (wie #344)') + ', nach dem Leeren wieder da',
              vorher_ == (True, True) and waehrend == ((False, False) if handy else (True, True)) and sichtbar_() == (True, True) and (abstand < 120 if handy else abstand > 150),
              (vorher_, waehrend, sichtbar_(), abstand))
        pg.goto(B + f'/module/rewe/#woche/{WOCHE}'); pg.wait_for_selector('.rw-gruppe')
        pg.click('#rw-w-filter [data-f="alle"]'); pg.wait_for_selector('.rw-zeile .rw-mname')
        pg.click('.rw-zeile .rw-mname >> nth=0'); pg.wait_for_selector('#dlg-karte[open] #kt-hinweis')
        weite = pg.evaluate("(() => { const d = document.querySelector('#dlg-karte'); return [d.scrollWidth - d.clientWidth, d.getBoundingClientRect().right <= innerWidth + 1]; })()")
        check(f'{breite}px {thema}: Marktkarte ohne seitliches Scrollen, im Bild', weite[0] <= 1 and weite[1], weite)
        if breite == 390:
            pg.screenshot(path=os.path.join(SH, f'rewe_marktkarte_{breite}_{thema}.png'))
        pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-karte', state='hidden')
        if thema == 'dark':
            check(f'{breite}px: dunkler Grund', pg.evaluate('getComputedStyle(document.body).backgroundColor') == 'rgb(18, 16, 17)')
        ctx.close()

    for thema in ('light', 'dark'):
        ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10', 390, thema, 844, pfad='/module/rewe/#zuweisung', ziel='#rw-z-tabelle tbody tr [data-wahl]')
        pg.wait_for_selector('#rw-z-kandidat')
        check(f'390px {thema}: Zuweisung mit Team-Karten ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
              and pg.is_visible(f'#rw-z-personen [data-person="{ids["pia"]}"] [data-entfernen]'))
        pg.screenshot(path=os.path.join(SH, f'rewe_zuweisung_390_{thema}.png'), full_page=True)
        ctx.close()

    ctx, pg = anmelden('pia', 'Plus-Konto-88', '198.51.100.17', ziel='#rw-w-gruppen .rw-leer')
    check('im Modul ergänzt (ohne Rollenrecht): Seite mit eigener Woche, ohne Zuweisung', pg.is_visible('#rw-app') and pg.is_hidden('#rw-tabs [data-tab="zuweisung"]')
          and 'Keine Märkte in dieser Liste' in text(pg, '#rw-w-gruppen'))
    ctx.close()

    # Nach dem Excel: abgesagte Bestellung im Wochenabschluss, neuer Dauerauftrag in der Woche nicht „automatisch“
    KW8 = kw_plus(ABFRAGE, 8)
    ab8, fe8 = neuer_markt('Absagestadt', '1799041', lieferweg='direkt'), neuer_markt('Ferienstadt', '1799042', lieferweg='direkt')
    assert LE.call('rewe_antwort', {'markt': ab8['id'], 'kw': KW8, 'status': 'bestellt', 'mengen': {'rb': 3}})[0] == 200
    excel_da = SA.call('rewe_export', {'kw': KW8}, raw=True)[0]
    assert excel_da == 200 and LE.call('rewe_antwort', {'markt': ab8['id'], 'kw': KW8, 'status': 'kein'})[0] == 200
    assert LE.call('rewe_markt_save', {'id': fe8['id'], 'dauer': {'rhythmus': 1, 'mengen': {'rb': 5}, 'ab': KW8}})[0] == 200
    for breite, thema in ((390, 'dark'), (1280, 'light')):
        ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10', breite, thema, pfad=f'/module/rewe/#abschluss/{KW8}', ziel='#rw-a-inhalt .rw-schritte')
        da = warte_auf(pg, "document.querySelector('#rw-a-inhalt').innerText.includes('Nach dem Excel abgesagt (1)')")
        t8 = text(pg, '#rw-a-inhalt')
        check(f'{breite}px {thema}: Wochenabschluss nennt die abgesagte Bestellung mit Kd.-Nr. und Menge, Daueraufträge ohne Bestellung „von Hand“', da and 'Absagestadt (Kd. 1799041): 3 Roastbeef Dry Aged' in t8
              and 'in WinAB stornieren' in t8 and 'Ferienstadt' in t8 and 'von Hand bestellen' in t8 and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), t8[:700])
        pg.screenshot(path=os.path.join(SH, f'rewe_abschluss_abgesagt_{breite}.png'), full_page=True)
        if breite == 1280:
            pg.click('#rw-a-erfasst')
            check('„Als in WinAB erfasst markieren“: Hinweis auf die Absage verschwindet', warte_auf(pg, "document.querySelector('#rw-a-erfasst').innerText.includes('✓') && !document.querySelector('#rw-a-inhalt').innerText.includes('abgesagt')"),
                  text(pg, '#rw-a-inhalt')[:400])
        pg.goto(B + f'/module/rewe/#woche/{KW8}'); pg.wait_for_selector('#rw-w-wer'); pg.select_option('#rw-w-wer', '*')
        pg.wait_for_selector('.rw-zeile:has-text("Ferienstadt") .rw-dauerbox')
        check(f'{breite}px {thema}: Woche nach dem Excel – Dauerauftrag „wird nicht automatisch bestellt“ mit Knopf „Bestellen“, zählt als offen',
              'wird nicht automatisch bestellt' in text(pg, '.rw-zeile:has-text("Ferienstadt") .rw-dauerbox') and pg.is_visible('.rw-zeile:has-text("Ferienstadt") [data-dauer-ok]')
              and 'werden zum Bestellschluss' not in text(pg, '#rw-w-kpis [data-kpi-dauer]'), text(pg, '.rw-zeile:has-text("Ferienstadt")'))
        pg.locator('.rw-zeile:has-text("Ferienstadt")').screenshot(path=os.path.join(SH, f'rewe_woche_nach_excel_{breite}.png'))
        ctx.close()

    # ── Eingaben gehen beim Neuzeichnen nicht verloren (R2A-14 bis R2A-18), Team mit zwei Bearbeitern ──
    def bis(fn, runden=80):   # Stand im Server abwarten; liefert den letzten Stand, auch wenn er nicht passt
        for _ in range(runden):
            ok, wert = fn()
            if ok:
                break
            pg.wait_for_timeout(100)
        return ok, wert

    def druecke(sel):   # Maustaste drücken, das Feld davor wird verlassen, erst danach loslassen – wie ein echter Klick
        b = pg.locator(sel).first
        b.scroll_into_view_if_needed(); q = b.bounding_box()
        pg.mouse.move(q['x'] + q['width'] / 2, q['y'] + q['height'] / 2); pg.mouse.down(); pg.wait_for_timeout(70); pg.mouse.up()

    FERN = kw_plus(ABFRAGE, 6)
    antw = lambda ort: next(x for g in LE.call(f'rewe_woche&kw={FERN}&wer=*')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == ort)['antwort']   # noqa: E731
    ctx, pg = anmelden('lena', 'Leitung-Konto-11', '198.51.100.10', pfad=f'/module/rewe/#woche/{FERN}')
    pg.select_option('#rw-w-wer', '*'); pg.wait_for_function("document.querySelector('#rw-w-titel').textContent.startsWith('Alle Listen')")
    pg.click('#rw-w-filter [data-f="alle"]')
    zm, zn = '.rw-zeile:has(.rw-mname:text-is("Musterdorf"))', '.rw-zeile:has(.rw-mname:text-is("Neustadt"))'
    pg.click(f'{zm} [data-s="bestellt"]'); pg.wait_for_selector(f'{zm} [data-mzahl="rb"]')
    pg.click(f'{zm} [data-mzahl="rb"]', click_count=3); pg.keyboard.type('12'); druecke(f'{zn} [data-s="kein"]')
    ok, wert = bis(lambda: (lambda a, b: (a['mengen'] == {'rb': 12} and bool(b) and b['status'] == 'kein', (a, b)))(antw('Musterdorf'), antw('Neustadt')))
    check('Menge getippt, dann gleich „Kein Bedarf“ beim nächsten Markt: beides gespeichert', ok, wert)
    pg.click(f'{zm} [data-mzahl="rb"]', click_count=3); pg.keyboard.type('7'); druecke(f'{zm} [data-ob]')
    ok, wert = bis(lambda: (lambda a: (a['mengen'] == {'rb': 7} and a['ohneBerechnung'] is True, a))(antw('Musterdorf')))
    check('Menge getippt, dann „ohne Berechnung“ beim selben Markt: beides gespeichert', ok, wert)
    halten, auf = [], []
    pg.route('**/api/?action=rewe_antwort', lambda r: r.continue_() if auf else halten.append(r))
    pg.click(f'{zm} [data-menge="rb"][data-d="1"]'); pg.click(f'{zm} [data-menge="rb"][data-d="1"]')   # die zweite Änderung wartet auf die erste
    pg.click(f'{zn} [data-notiz]'); pg.keyboard.type('Lieferung nur ')
    bis(lambda: (len(halten) == 1, len(halten))); halten.pop(0).continue_()
    pg.wait_for_function("document.querySelector('.rw-zeile [data-mzahl=\"rb\"]').defaultValue === '8'")
    pg.keyboard.type('bis 8 Uhr')
    check('Notiz getippt, während ein anderer Markt gespeichert wird: Text und Fokus bleiben', pg.input_value(f'{zn} [data-notiz]') == 'Lieferung nur bis 8 Uhr'
          and pg.evaluate("document.activeElement.matches('[data-notiz]')"), pg.input_value(f'{zn} [data-notiz]'))
    auf.append(1); [r.continue_() for r in halten]; pg.unroute('**/api/?action=rewe_antwort')
    pg.keyboard.press('Tab')
    ok, wert = bis(lambda: (lambda a, b: (a['mengen'] == {'rb': 9} and b['notiz'] == 'Lieferung nur bis 8 Uhr', (a, b)))(antw('Musterdorf'), antw('Neustadt')))
    check('zweimal „+“, bevor die erste Antwort da ist: zwei Stück mehr; Notiz vollständig gespeichert', ok, wert)
    pg.route('**/api/?action=rewe_antwort', lambda r: r.abort())
    pg.fill(f'{zm} [data-mzahl="rb"]', '55'); pg.keyboard.press('Tab')
    check('Speichern fehlgeschlagen: das Feld zeigt wieder die gespeicherte Menge', warte_auf(pg, "document.querySelector('.rw-zeile [data-mzahl=\"rb\"]').value === '9'"))
    feld_ = lambda was, zeile=zm: f"document.querySelector('.rw-zeile[data-id=\"{pg.get_attribute(zeile, 'data-id')}\"] [{was}]')"   # noqa: E731
    pg.click(f'{zm} [data-ob]')
    check('Speichern fehlgeschlagen: „ohne Berechnung“ zeigt wieder den gespeicherten Stand', warte_auf(pg, feld_('data-ob') + '.checked === true'))
    pg.click(f'{zn} [data-notiz]'); pg.keyboard.press('End'); pg.keyboard.type(' oder später'); pg.keyboard.press('Enter')
    check('… Notiz mit Enter ebenso, auch wenn das Feld noch den Fokus hat', warte_auf(pg, feld_('data-notiz', zn) + ".value === 'Lieferung nur bis 8 Uhr'"), pg.input_value(f'{zn} [data-notiz]'))
    pg.click(f'{zm} [data-zurueck]'); pg.wait_for_selector(f'{zm} [data-zurueck].frage'); pg.click(f'{zm} [data-zurueck]')
    check('… „Wirklich zurücksetzen?“ heißt wieder „Zurücksetzen“', warte_auf(pg, "document.querySelector('#rw-toast').classList.contains('fehler') && " + feld_('data-zurueck') + ".textContent === 'Zurücksetzen'"),
          pg.inner_text(f'{zm} [data-zurueck]'))
    pg.unroute('**/api/?action=rewe_antwort')
    halten = []
    pg.route('**/api/?action=rewe_antwort', lambda r: halten.append(r))
    pg.click(f'{zn} [data-notiz]'); pg.keyboard.press('End'); pg.keyboard.type(', Tor 2'); pg.keyboard.press('Enter'); bis(lambda: (len(halten) == 1, len(halten)))
    pg.keyboard.type(' links'); halten.pop().abort(); warte_auf(pg, "document.querySelector('#rw-toast').classList.contains('fehler')")
    pg.unroute('**/api/?action=rewe_antwort'); pg.keyboard.press('Tab')
    ok, wert = bis(lambda: (lambda b: (b['notiz'] == 'Lieferung nur bis 8 Uhr, Tor 2 links', b))(antw('Neustadt')))
    check('… nach dem Absenden weitergetippt: der Text bleibt stehen und wird beim Verlassen gespeichert', ok, wert)
    # Kollege hat inzwischen geändert (409): wartende Klicks werden verworfen, auch solche während des Neuladens
    markt_ = {o: pg.get_attribute(z_, 'data-id') for o, z_ in (('Musterdorf', zm), ('Neustadt', zn))}
    kollege = lambda menge, kw_=FERN: LE.call('rewe_antwort', {'markt': markt_['Musterdorf'], 'kw': kw_, 'status': 'bestellt', 'mengen': {'rb': menge}})[0] == 200   # noqa: E731
    halten, laden_, auf = [], [], []
    pg.route('**/api/?action=rewe_antwort', lambda r: r.continue_() if auf else halten.append(r))
    pg.route('**/api/?action=rewe_woche*', lambda r: r.continue_() if len(auf) > 1 else laden_.append(r))
    assert kollege(20)
    plus = f'{zm} [data-menge="rb"][data-d="1"]'
    pg.click(plus); pg.click(plus); pg.click(plus); pg.click(f'{zm} [data-ob]')
    bis(lambda: (len(halten) == 1, len(halten))); auf.append(1); halten.pop().continue_()
    bis(lambda: (len(laden_) > 0, len(laden_))); pg.click(plus)
    auf.append(1); [r.continue_() for r in laden_]
    warte_auf(pg, feld_('data-mzahl') + ".defaultValue === '20'")
    pg.click(f'{zm} [data-notiz]'); pg.keyboard.type('Stand vom Kollegen'); pg.keyboard.press('Tab')   # läuft hinter allem, was noch wartet
    ok, wert = bis(lambda: (lambda a: (a['notiz'] == 'Stand vom Kollegen', a))(antw('Musterdorf')))
    check('Konflikt: wartende Klicks laufen nicht auf den Stand des Kollegen auf (20 Stück, mit Berechnung)', ok and wert['mengen'] == {'rb': 20} and wert['ohneBerechnung'] is False
          and pg.input_value(f'{zm} [data-mzahl="rb"]') == '20' and not pg.is_checked(f'{zm} [data-ob]'), (wert, pg.input_value(f'{zm} [data-mzahl="rb"]')))
    pg.click(plus)
    ok, wert = bis(lambda: (lambda a: (a['mengen'] == {'rb': 21}, a))(antw('Musterdorf')))
    check('… danach zählt „+“ wieder, vom gezeigten Stand aus', ok, wert)
    pg.unroute('**/api/?action=rewe_antwort'); pg.unroute('**/api/?action=rewe_woche*')
    # Während die nächste Woche lädt, in der noch gezeigten getippt: gehört in die gezeigte Woche
    NACHBAR, laden_ = kw_plus(FERN, 1), []
    assert kollege(3, NACHBAR)
    pg.route('**/api/?action=rewe_woche*', lambda r: laden_.append(r))
    pg.click('#rw-w-vor'); bis(lambda: (len(laden_) == 1, len(laden_)))
    pg.click(f'{zm} [data-mzahl="rb"]', click_count=3); pg.keyboard.type('77')
    laden_[0].continue_(); pg.wait_for_function(f"document.querySelector('#rw-w-titel').textContent.includes('KW {int(NACHBAR[5:])}/')")
    pg.unroute('**/api/?action=rewe_woche*')
    nachbar = lambda: next(x for g in LE.call(f'rewe_woche&kw={NACHBAR}&wer=*')[1]['woche']['gruppen'] for x in g['maerkte'] if x['ort'] == 'Musterdorf')['antwort']   # noqa: E731
    ok, wert = bis(lambda: (lambda a, b: (a['mengen'] == {'rb': 77} and b['mengen'] == {'rb': 3}, (a, b)))(antw('Musterdorf'), nachbar()))
    check('Menge getippt, während die nächste Woche lädt: gespeichert in der gezeigten Woche, die nächste unverändert', ok and pg.input_value(f'{zm} [data-mzahl="rb"]') == '3', wert)
    pg.click('#rw-w-zurueck'); pg.wait_for_function(f"document.querySelector('#rw-w-titel').textContent.includes('KW {int(FERN[5:])}/')")
    # Marktkarte: angefangene Notiz bleibt, wenn die Karte neu geladen wird; Pop-up „Dauerauftrag“: Speichern gleich nach der Menge
    pg.click(f'{zn} .rw-mname'); pg.wait_for_selector('#kt-ntext')
    pg.fill('#kt-ntext', 'Neue Kühltheke ab Februar'); pg.fill('#kt-nwv', (HEUTE + datetime.timedelta(days=30)).isoformat())
    pg.click('#dlg-karte [data-kdauer]'); pg.wait_for_selector('#dlg-dauer[open]')
    pg.click('#dlg-dauer [data-dd-mzahl="rb"]', click_count=3); pg.keyboard.type('7'); druecke('#dlg-dauer [data-dd-speichern]')
    zu = warte_auf(pg, "!document.querySelector('#dlg-dauer').open && document.querySelector('#dlg-karte').innerText.includes('7 Roastbeef')")
    check('Dauerauftrag: Menge getippt, „Speichern“ mit dem ersten Klick', zu and next(m for m in LE.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Neustadt')['dauer']['mengen'] == {'rb': 7})
    check('Marktkarte: angefangene Notiz und Wiedervorlage bleiben nach dem Speichern des Dauerauftrags', pg.input_value('#kt-ntext') == 'Neue Kühltheke ab Februar' and pg.input_value('#kt-nwv') != '')
    pg.fill('#kt-ntext', '')
    # Hinweis in der Marktkarte: der eines Kollegen bleibt, wenn man selbst nichts getippt hat; selbst Getipptes bleibt stehen
    hinweis_ = lambda: LE.call('rewe_markt&id=' + markt_['Neustadt'])[1]['markt']['hinweis']   # noqa: E731
    notiz_neu = lambda t: (pg.fill('#kt-ntext', t), pg.click('#kt-nsave'), warte_auf(pg, f"document.querySelector('#dlg-karte .rw-verlaufsliste').innerText.includes('{t}')"))   # noqa: E731
    pg.fill('#kt-hinweis', 'Rampe frei'); pg.press('#kt-hinweis', 'Tab'); warte_auf(pg, "document.querySelector('#kt-hstatus').textContent === '✓ gespeichert'")
    assert LE.call('rewe_markt_save', {'id': markt_['Neustadt'], 'hinweis': 'ACHTUNG: Rampe gesperrt'})[0] == 200
    notiz_neu('kurz telefoniert')
    check('Marktkarte: Hinweis eines Kollegen erscheint nach „Hinzufügen“, nicht „noch nicht gespeichert“', pg.input_value('#kt-hinweis') == 'ACHTUNG: Rampe gesperrt'
          and pg.inner_text('#kt-hstatus') == '', (pg.input_value('#kt-hinweis'), pg.inner_text('#kt-hstatus')))
    pg.route('**/api/?action=rewe_markt_save', lambda r: r.abort())
    pg.fill('#kt-hinweis', 'Rampe wieder frei'); pg.press('#kt-hinweis', 'Tab'); warte_auf(pg, "document.querySelector('#kt-hstatus').textContent === 'nicht gespeichert'")
    pg.unroute('**/api/?action=rewe_markt_save'); notiz_neu('zweites Telefonat')
    check('… selbst getippter, nicht gespeicherter Hinweis bleibt stehen', pg.input_value('#kt-hinweis') == 'Rampe wieder frei' and hinweis_() == 'ACHTUNG: Rampe gesperrt', (pg.input_value('#kt-hinweis'), hinweis_()))
    pg.click('#dlg-karte [data-schliessen]')
    ok, wert = bis(lambda: (hinweis_() == 'Rampe wieder frei', hinweis_()))
    check('… und wird beim Schließen gespeichert', ok, wert)
    # Wiedervorlagen erledigen: in der Marktkarte und in der Marktakte (derselbe Knopf, je eigene Ansicht neu geladen)
    wv_ = [LE.call('rewe_notiz_save', {'markt': markt_['Neustadt'], 'art': 'notiz', 'text': t, 'wiedervorlage': HEUTE.isoformat()})[1]['notiz']['id'] for t in ('Karte: zurückrufen', 'Akte: zurückrufen')]
    wv_erledigt = lambda: {n['id']: bool(n['erledigt']) for n in LE.call('rewe_markt&id=' + markt_['Neustadt'])[1]['notizen'] if n['id'] in wv_}   # noqa: E731
    pg.click(f'{zn} .rw-mname'); pg.click('#dlg-karte [data-kreiter="wv"]'); pg.wait_for_selector('#dlg-karte .rw-wv:has-text("Karte: zurückrufen")')
    pg.route('**/api/?action=rewe_notiz_save', lambda r: r.abort())
    pg.click('#dlg-karte .rw-wv:has-text("Karte: zurückrufen") button')
    frei_ = warte_auf(pg, "(() => { const b = [...document.querySelectorAll('#dlg-karte .rw-wv button')]; return b.length > 0 && b.every((x) => !x.disabled) && document.querySelector('#rw-toast').classList.contains('fehler'); })()")
    check('Wiedervorlage erledigen ohne Verbindung: Fehler gemeldet, Knopf wieder frei, nichts erledigt', frei_ and wv_erledigt() == {wv_[0]: False, wv_[1]: False}, wv_erledigt())
    pg.unroute('**/api/?action=rewe_notiz_save')
    pg.click('#dlg-karte .rw-wv:has-text("Karte: zurückrufen") button'); pg.wait_for_selector('#dlg-karte .rw-wv:has-text("Karte: zurückrufen")', state='hidden')
    check('Marktkarte: Wiedervorlage erledigt, die andere bleibt offen', wv_erledigt() == {wv_[0]: True, wv_[1]: False} and pg.locator('#dlg-karte .rw-wv:has-text("Akte: zurückrufen")').count() == 1, wv_erledigt())
    pg.click('#dlg-karte [data-schliessen]'); pg.click(f'{zn} .rw-akte-link'); pg.click('#rw-akte .rw-wv:has-text("Akte: zurückrufen") button')
    pg.wait_for_selector('#rw-akte .rw-wv:has-text("Akte: zurückrufen")', state='hidden')
    check('Marktakte: Wiedervorlage erledigt und im Verlauf so gekennzeichnet', wv_erledigt() == {wv_[0]: True, wv_[1]: True} and 'erledigt' in text(pg, '#rw-akte .rw-verlaufsliste'), wv_erledigt())
    # Dauerauftrag beenden, während ein Kollege den Markt geändert hat: nach dem Hinweis geht es ohne Schließen weiter
    pg.click('#rw-tabs [data-tab="dauer"]'); pg.click(f'#rw-d-liste [data-dauer="{markt_["Neustadt"]}"]'); pg.wait_for_selector('#dlg-dauer[open]')
    assert LE.call('rewe_markt_save', {'id': markt_['Neustadt'], 'hinweis': 'Rampe frei'})[0] == 200
    pg.click('[data-dd-ende]'); pg.wait_for_selector('[data-dd-ende].frage'); pg.click('[data-dd-ende]')
    warte_auf(pg, "document.querySelector('#dd-meldung').textContent.includes('erneut speichern')")
    frei_ = warte_auf(pg, "!document.querySelector('[data-dd-ende]').disabled")
    if frei_:
        pg.click('[data-dd-ende]')
    check('Dauerauftrag beenden nach einem Konflikt: der Knopf geht wieder, der zweite Versuch beendet', frei_ and warte_auf(pg, "!document.querySelector('#dlg-dauer').open")
          and LE.call('rewe_markt&id=' + markt_['Neustadt'])[1]['markt']['dauer']['rhythmus'] == 0, pg.inner_text('#dd-meldung') if not frei_ else '')
    if not frei_:
        pg.keyboard.press('Escape')
    # Doppelklick auf „Speichern“
    pg.click('#rw-tabs [data-tab="maerkte"]'); pg.click('#rw-m-neu'); pg.fill('#mk-name', 'REWE Doppel'); pg.fill('#mk-ort', 'Doppeldorf')
    pg.dblclick('#mk-form [type="submit"]'); pg.wait_for_selector('#rw-a-notiz')
    pg.click('#rw-a-notiz'); pg.fill('#nz-text', 'Nur einmal'); pg.dblclick('#nz-form [type="submit"]'); pg.wait_for_selector('#dlg-notiz', state='hidden')
    pg.wait_for_function("document.querySelector('#rw-akte .rw-verlaufsliste').innerText.includes('Nur einmal')")
    neu_ = [m for m in LE.call('rewe_maerkte')[1]['maerkte'] if m['ort'] == 'Doppeldorf']
    check('Doppelklick auf „Speichern“: ein Markt, eine Notiz', len(neu_) == 1 and [n['text'] for n in LE.call('rewe_markt&id=' + neu_[0]['id'])[1]['notizen']].count('Nur einmal') == 1, neu_)
    # Überschrift, Adresse und Inhalt gehören zusammen: fehlgeschlagenes Laden, verspätete Antwort
    assert LE.call('rewe_antwort', {'markt': markt_['Musterdorf'], 'kw': ABFRAGE, 'status': 'bestellt', 'mengen': {'rb': 1}})[0] == 200
    pg.goto(B + f'/module/rewe/#abschluss/{ABFRAGE}'); pg.wait_for_selector('.rw-schritte')
    stand_ = lambda: (pg.inner_text('#rw-a-titel'), pg.inner_text('#rw-a-sub'), pg.url.split('#')[1])   # noqa: E731
    vorher_ = stand_()
    pg.route('**/api/?action=rewe_abschluss*', lambda r: r.abort()); pg.click('#rw-a-vor')
    check('Wochenabschluss: nächste Woche lädt nicht – Titel, Inhalt und Adresse bleiben bei der gezeigten Woche',
          warte_auf(pg, "document.querySelector('#rw-toast.fehler.zeigen')") and stand_() == vorher_, (vorher_, stand_()))
    with pg.expect_download():
        pg.click('#rw-a-export')
    warte_auf(pg, "document.querySelector('#rw-toast.fehler.zeigen')")
    check('Excel erstellt, danach lädt der Wochenabschluss nicht: der Knopf geht wieder', warte_auf(pg, "!document.querySelector('#rw-a-export').disabled"))
    pg.unroute('**/api/?action=rewe_abschluss*')

    def vorversion(r):   # Server nach einem Rückfall auf die Vorversion: ohne „abgesagt“
        a_ = r.fetch(); d_ = a_.json(); d_['abschluss'].pop('abgesagt'); r.fulfill(response=a_, json=d_)
    pg.evaluate("document.querySelector('#rw-a-inhalt').innerHTML = ''")
    pg.route('**/api/?action=rewe_abschluss*', vorversion); pg.click('#rw-a-vor')
    check('Wochenabschluss von einem Server der Vorversion (ohne „abgesagt“) wird gezeigt', warte_auf(pg, f"document.querySelector('#rw-a-titel').textContent.includes('KW {int(kw_plus(ABFRAGE, 1)[5:])}') && document.querySelector('.rw-schritte')"), stand_())
    pg.unroute('**/api/?action=rewe_abschluss*')
    akte_ = {m['ort']: m['id'] for m in LE.call('rewe_maerkte')[1]['maerkte']}
    halten = []
    pg.route('**/api/?action=rewe_markt&id=' + akte_['Musterdorf'], lambda r: halten.append(r))
    pg.evaluate(f"location.hash = '#markt/{akte_['Musterdorf']}'"); bis(lambda: (len(halten) == 1, len(halten)))
    pg.evaluate(f"location.hash = '#markt/{akte_['Neustadt']}'"); pg.wait_for_selector('#rw-akte h1:text-is("Neustadt")')
    with pg.expect_response(lambda r: 'rewe_markt&id=' + akte_['Musterdorf'] in r.url):
        halten[0].continue_()
    pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    check('Marktakte: verspätete Antwort des vorigen Marktes ändert nichts', pg.inner_text('#rw-akte h1') == 'Neustadt', pg.inner_text('#rw-akte h1'))
    # Team: Häkchen eines zweiten Bearbeiters gehen nicht verloren
    pg.click('#rw-tabs [data-tab="zuweisung"]'); pg.wait_for_selector('#rw-z-personen [data-person]')
    team_ = lambda: {p_['name']: (p_['teamAlle'], p_['teamExport']) for p_ in LE.call('rewe_start')[1]['personen']}   # noqa: E731
    alt_ = team_()
    karte_ = lambda name, was: f'#rw-z-personen [data-person="{ids[name]}"] [data-team="{was}"]'   # noqa: E731
    fremd = {p_['id']: {'alle': p_['teamAlle'], 'export': p_['teamExport']} for p_ in LE.call('rewe_start')[1]['personen']}
    fremd[ids['evi']]['alle'] = not alt_['Evi Eins'][0]
    check('Team speichern ohne „vorher“ (ältere Oberfläche) geht weiter', LE.call('rewe_team_save', {'team': fremd})[0] == 200)
    pg.click(karte_('mark', 'export')); pg.click('#rw-team-speichern')
    ok = warte_auf(pg, "document.querySelector('#rw-toast').textContent.includes('inzwischen geändert (Evi Eins)')")
    check('Team: zweiter Bearbeiter mit altem Stand bekommt 409, nichts überschrieben', ok and team_()['Evi Eins'][0] is not alt_['Evi Eins'][0] and team_()['Mark Markt'] == alt_['Mark Markt'], (alt_, team_()))
    ok = warte_auf(pg, f"document.querySelector('{karte_('evi', 'alle')}').checked === {str(not alt_['Evi Eins'][0]).lower()}")
    check('… fremdes Häkchen erscheint, das eigene bleibt stehen', ok and pg.is_checked(karte_('mark', 'export')) is not alt_['Mark Markt'][1])
    pg.click('#rw-team-speichern')
    ok, wert = bis(lambda: (team_()['Mark Markt'][1] is not alt_['Mark Markt'][1] and team_()['Evi Eins'][0] is not alt_['Evi Eins'][0], team_()))
    check('… erneut gespeichert: beide Änderungen da', ok, wert)
    ctx.close()

    ctx, pg = anmelden('otto', 'Ohne-Konto-66', '198.51.100.15', ziel='#rw-err:not([hidden])')
    check('ohne REWE-Recht: Hinweis statt Inhalt', 'Berechtigung' in text(pg, '#rw-err') and pg.is_hidden('#rw-app'))
    ctx.close()
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)

print(f'{sum(res)}/{len(res)} passed')
