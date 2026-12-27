"""CRM · Akquise (Modul crm, Reiter „Akquise“ unter /module/crm/, Inhaber 03.12.2026).

Geprüft: Rechte serverseitig (GR-103: ohne Anmeldung, ohne CRM-Recht; die Akquise nur mit crm.master – Inhaber 04.12.2026,
auch „CRM bearbeiten“ genügt nicht; Poolsuche nur per POST); Import einer Liste als Raster (Vorschau schreibt nichts; neu / doppelt in der Datei / schon Kunde / ohne Firma;
PLZ ohne führende Null, unbekannter Bereich → Standard, ungültige E-Mail geleert; zweiter Import überspringt alles; Grenzen);
Poolsuche (Suchregel der Plattform, Bereich, PLZ-Anfang, Liste, nur mit Telefon; Antwort ohne E-Mail und Hinweis); Ziehen
(mehrere, schon vergeben, Grenzen); gezogene Kontakte stehen in keiner Liste des CRM und nicht im CSV; Kundenblatt und Verlauf
des CRM für gezogene Kontakte (Ansprechpartner, Interessen, Notiz → „in Kontakt“, Notiz „Angebot“ → „Angebot gesendet“),
für Kontakte im Pool nicht; Feld „Interessen“ (Bausteine und Hinweis, Grenzen, gleichzeitiges Bearbeiten, Vorschläge mit
„Weitere“, auch für Kunden der Verwaltung); von Hand anlegen und Firmendaten ändern (Prüfungen, nur wer gezogen hat oder
crm.master); Stand (kein Interesse mit Grund, wieder aufnehmen, zurück in den Pool – nächster Schritt entfällt, Verlauf und
Interessen bleiben für den Nächsten); Übernahme ins CRM (wird Interessent mit gleichem Schlüssel, Vertreter des Mitarbeiters,
Bereich → Kategorie, Ansprechpartner/Interessen/Verlauf bleiben, wiederholbar, nichts doppelt; spätere Änderung des
Interessenten behält Website, Hinweis und Herkunft); Stammdaten der Verwaltung unverändert (E-1). Oberfläche: Reiter mit Zahl,
Liste nach Dringlichkeit, Fenster „Aus dem Pool“, Kontakt im Kunden-Pop-up (Leiste, Interesse eintragen per Tastatur,
Notiz, Firmendaten), „Kein Interesse“, Übernahme, „Neu anlegen“, Import einer Excel-Datei; 1280 und 390 px, hell und dunkel.
An Verkäufer geben (Inhaber 04.12.2026, crm_akquise_zuweisen): Rechte, Grenzen, aus dem Pool und aus der Akquise, wird Interessent
des Vertreters mit Wiedervorlage heute „Erstkontakt (Akquise)“ (eine vorhandene bleibt), Herkunft „zugewiesen von …“, nichts
doppelt; Knopf „Interessent“ der Kundenliste legt ohne Master den Interessenten direkt im CRM an (crm_akquise_save mit „crm“);
ohne Master kein Reiter „Akquise“; Oberfläche: Zuweisen im Pool-Fenster und in der Leiste, Cockpit des Verkäufers mit
„Akquise“ unter „Heute dran“ und den Bestellpausen als zugeklappte Gruppe (Signal eingesetzt). Nur synthetische Testdaten.

Nutzer: vera (sehen + bearbeiten + Master, Vertreter 11), tom (sehen + bearbeiten + Master, Vertreter 12), mara (Master und
Export), sina (sehen + bearbeiten ohne Master, Vertreter 12), leo (nur sehen), otto (ohne CRM-Recht). Kunde der Verwaltung: 900001 Musterfleischerei Nord GmbH (20095 Hamburg).
"""
import datetime as dt
import json
import os
import re
import zipfile
import sys

import openpyxl
from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH, WORK, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:500]) if i else ''))


def dokument(name):
    raw = storage_raw(name)
    if not raw:
        return None
    if raw.startswith('<?php'):
        raw = raw.split('\n', 1)[1]
    return json.loads(raw)


HEUTE = dt.date.today()
MORGEN = (HEUTE + dt.timedelta(days=1)).isoformat()

# ── Testdaten: Vertreter und ein Kunde der Verwaltung (für „schon Kunde“ beim Import) ──
storage_write('vertreter', {'rev': 1, 'groups': [{'nr': '11', 'name': 'Vera Vertrieb', 'kurz': 'VV', 'telefon': '', 'plz': '', 'ort': '', 'land': ''},
                                                 {'nr': '12', 'name': 'Tom Tour', 'kurz': 'TT', 'telefon': '', 'plz': '', 'ort': '', 'land': ''}]})
storage_write('kundengruppen', {'rev': 1, 'groups': [{'nr': '5', 'name': 'Fleischereien Nord', 'klasse': '', 'kategorie': ''}]})
storage_write('kunden', {'rev': 3, 'updatedAt': '2026-10-01T08:00:00Z', 'customers': [
    {'id': 'kaaa111111111', 'nr': '900001', 'gruppe': '5', 'vertreter': '11', 'vertreter2': '', 'firma': 'Musterfleischerei Nord GmbH', 'ansprechpartner': '', 'strasse': 'Musterstr. 10',
     'plz': '20095', 'ort': 'Hamburg', 'land': '', 'email': '', 'telefon': '040 1234567', 'notiz': '', 'angebote': [], 'active': True, 'login': None, 'mailAngebot': True,
     'created': '2026-10-01T08:00:00Z', 'changed': '2026-10-01T08:00:00Z'},
    # Gruppe 201 (Mitarbeiter): zeigt das CRM nicht – die Akquise erkennt ihn nur am Namen und nennt ihn nicht
    {'id': 'kbbb222222222', 'nr': '900002', 'gruppe': '201', 'vertreter': '', 'vertreter2': '', 'firma': 'Mitarbeiter Muster', 'ansprechpartner': '', 'strasse': 'Privatweg 3',
     'plz': '22765', 'ort': 'Hamburg', 'land': '', 'email': 'privat@muster.example', 'telefon': '0171 5550 77', 'notiz': '', 'angebote': [], 'active': True, 'login': None, 'mailAngebot': False,
     'created': '2026-10-01T08:00:00Z', 'changed': '2026-10-01T08:00:00Z'}]})
kunden_vorher = storage_raw('kunden')

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
BEARB = ['crm.sehen', 'crm.bearbeiten']
# die Akquise nutzt nur, wer „CRM: Master-Cockpit“ hat (Inhaber 04.12.2026) – vera und tom haben es, sina nicht
for u, n, r, p, extra in (('vera', 'Vera Vertrieb', 'editor', 'Editor-Zugang-77', {'grant': BEARB + ['crm.master'], 'vertreter': '11'}),
                          ('tom', 'Tom Tour', 'editor', 'Bearbeiter-Zugang-1', {'grant': BEARB + ['crm.master'], 'vertreter': '12'}),
                          ('sina', 'Sina Verkauf', 'editor', 'Vertrieb-Zugang-55', {'grant': BEARB, 'vertreter': '12'}),
                          ('mara', 'Mara Master', 'editor', 'Merk-Kennwort-31', {'grant': BEARB + ['crm.master', 'crm.exportieren']}),
                          ('leo', 'Leo Leser', 'viewer', 'Leserin-Zugang-1', {'grant': ['crm.sehen']}),
                          ('otto', 'Otto Ohne', 'editor', 'Konto-Passwort-9', {})):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
V = Client('198.51.100.11'); V.call('login', {'username': 'vera', 'password': 'Editor-Zugang-77'})
T = Client('198.51.100.12'); T.call('login', {'username': 'tom', 'password': 'Bearbeiter-Zugang-1'})
M = Client('198.51.100.13'); M.call('login', {'username': 'mara', 'password': 'Merk-Kennwort-31'})
L = Client('198.51.100.14'); L.call('login', {'username': 'leo', 'password': 'Leserin-Zugang-1'})
O = Client('198.51.100.15'); O.call('login', {'username': 'otto', 'password': 'Konto-Passwort-9'})
S = Client('198.51.100.17'); S.call('login', {'username': 'sina', 'password': 'Vertrieb-Zugang-55'})
N = Client('198.51.100.16')

def pool_roh(c, **q):
    return c.call('crm_akquise_pool', q)[1]


# ── Rechte (GR-103) ──
check('ohne Anmeldung: 401 (ansehen und ziehen)', N.call('crm_akquise')[0] == 401 and N.call('crm_akquise_ziehen', {'ids': ['x']})[0] == 401)
check('ohne CRM-Recht: 403', O.call('crm_akquise')[0] == 403 and O.call('crm_akquise_pool', {})[0] == 403)
check('ohne „Master-Cockpit“: Akquise 403 – nur ansehen und auch „CRM bearbeiten“ (Inhaber 04.12.2026)', L.call('crm_akquise')[0] == 403 and S.call('crm_akquise')[0] == 403
      and L.call('crm_akquise_pool', {})[0] == 403 and S.call('crm_akquise_pool', {})[0] == 403)
for a, b in (('crm_akquise_ziehen', {'ids': ['x']}), ('crm_akquise_save', {'firma': 'Neu GmbH'}), ('crm_akquise_save', {'firma': 'Neu GmbH', 'pool': True}),
             ('crm_akquise_stand', {'id': 'x', 'stand': 'kein'}), ('crm_akquise_uebernehmen', {'id': 'x'}), ('crm_akquise_zuweisen', {'ids': ['x'], 'vertreter': '11'}),
             ('crm_akquise_import', {'grid': [['Firma'], ['X GmbH']], 'quelle': 'x'})):
    check(f'{a}: ohne Master → 403 (nur ansehen und bearbeiten)', L.call(a, b)[0] == 403 and S.call(a, b)[0] == 403)
st, d = V.call('crm_akquise')
check('mit Master: Reiter ok, leer, Import, Übernahmen eigene und alle', st == 200 and d['kontakte'] == [] and d['pool'] == 0 and d['importieren'] is True and d['master'] is True
      and d['uebernommen'] == {'meine': 0, 'alle': 0} and d['ich'] == ids['vera'], d)
check('Poolsuche nur per POST (Suchwörter nie in der Adresse): GET → 405', V.call('crm_akquise_pool&q=grill')[0] == 405)

# ── Import einer Liste (nur mit crm.master) ──
KOPF = ['Firma', 'Straße', 'PLZ', 'Ort', 'Telefon', 'E-Mail', 'Ansprechpartner', 'Bereich', 'Website', 'Hinweis']
ZEILEN = [
    ['Grillhaus Muster GmbH', 'Musterstr. 12', '20095', 'Hamburg', '040 5550 100', 'info@grillhaus-muster.example', 'Karl Koch', 'Gastronomie', 'grillhaus-muster.example', 'Empfehlung'],
    ['Steakhaus Beispiel', 'Beispielweg 3', '22765', 'Hamburg', '040 5550 200', '', '', 'gastronomie', '', ''],          # Bereich klein geschrieben
    ['Fleischerei Beispiel & Sohn', 'Marktplatz 1', '23552', 'Lübeck', '0451 5550 300', '', 'Herr Beispiel', 'Fleischerei', '', ''],
    ['Catering Muster KG', 'Hafenstr. 8', '24103', 'Kiel', '', 'kontakt@catering-muster.example', '', 'Catering', '', ''],   # ohne Telefon
    ['Probe Imbiss', 'Testgasse 2', 1067, 'Dresden', '0351 5550 400', '', '', 'Raumfahrt', '', ''],                        # PLZ als Zahl, Bereich unbekannt
    ['Grillhaus  Muster', '', '20095', 'Hamburg', '', '', '', '', '', ''],                                                 # doppelt in der Datei (ohne Rechtsform)
    ['Musterfleischerei Nord', '', '20095', 'Hamburg', '', '', '', '', '', ''],                                            # schon Kunde der Verwaltung
    ['', '', '99999', 'Ohnefirma', '', '', '', '', '', ''],                                                               # ohne Firma
    [None, None, None, None, None, None, None, None, None, None],                                                          # Leerzeile
    ['Bistro\n Beispiel\x07', '', '21335', 'Lüneburg', '04131 5550 50', 'kein-at-zeichen', '', 'Gastronomie', '', ''],    # ungültige E-Mail, Zeilenumbruch und Steuerzeichen in der Zelle
]
GRID = [KOPF] + ZEILEN
IMP = {'grid': GRID, 'quelle': 'Gastro Nord 12/2026', 'bereich': 'Sonstige'}
check('Import: ohne crm.master 403 (bearbeiten genügt nicht)', S.call('crm_akquise_import', IMP)[0] == 403)
st, d = M.call('crm_akquise_import', IMP)
check('Import-Vorschau: 6 neu, 1 doppelt, 1 schon Kunde, 1 ohne Firma; Leerzeile zählt nicht', st == 200 and d['uebernommen'] is False
      and d['zahlen'] == {'neu': 6, 'doppelt': 1, 'vorhanden': 0, 'kunde': 1, 'fehler': 1}, d.get('zahlen'))
check('Import-Vorschau: erkannte Spalten mit Namen, Zeilen mit Nummer der Datei und Art',
      d['spalten'] == ['Firma', 'Straße', 'PLZ', 'Ort', 'Telefon', 'E-Mail', 'Ansprechpartner', 'Bereich', 'Website', 'Hinweis']
      and [(z['zeile'], z['art']) for z in d['zeilen']] == [(2, 'neu'), (3, 'neu'), (4, 'neu'), (5, 'neu'), (6, 'neu'), (7, 'doppelt'), (8, 'kunde'), (9, 'fehler'), (11, 'neu')]
      and d['zeilen'][4]['ort'] == '01067 Dresden', d.get('zeilen'))
check('Import-Vorschau schreibt nichts', M.call('crm_akquise')[1]['pool'] == 0 and pool_roh(M)['treffer'] == 0)
st, d = M.call('crm_akquise_import', {**IMP, 'grid': [['Name', 'Firma', 'Ortsteil', 'Ort', 'Landkreis', 'PLZ'], ['Frau Beispiel', 'Echte Firma GmbH', 'Altstadt', 'Kiel', 'Kreis Kiel', '24103']]})
check('Import: Spalten nach genauer Überschrift – „Firma“ geht vor „Name“, „Ortsteil“ ist nicht der Ort, „Landkreis“ nicht das Land', st == 200 and d['spalten'] == ['Firma', 'Ort', 'PLZ']
      and d['zeilen'][0]['firma'] == 'Echte Firma GmbH' and d['zeilen'][0]['ort'] == '24103 Kiel', d)
st, d = M.call('crm_akquise_import', {**IMP, 'grid': [['Name', 'PLZ'], ['Nur Name GmbH', '24103']]})
check('Import: ohne Spalte „Firma“ gilt „Name“ als Firma', st == 200 and set(d['spalten']) == {'Firma', 'PLZ'} and d['zeilen'][0]['firma'] == 'Nur Name GmbH', d)
st, d = M.call('crm_akquise_import', {**IMP, 'grid': [['Firma', 'Kontakt-E-Mail', 'Kontakt', 'Kontakttelefon', 'PLZ', 'Ort'], ['Musterfleischerei Nord', '', '', '', 'D-20095', 'Hamburg'],
                                                      ['Andere Beispiel GmbH', 'chefin@andere.example', 'Frau Andere', '040 5550 77', 'DE 22113', 'Oststeinbek']]})
check('Import: „Kontakt-E-Mail“ und „Kontakttelefon“ sind E-Mail und Telefon, nicht der Name; „D-20095“ ist 20095 – der Kunde wird erkannt (R3A)', st == 200
      and d['spalten'] == ['Firma', 'E-Mail', 'Ansprechpartner', 'Telefon', 'PLZ', 'Ort'] and [(z['art'], z['ort']) for z in d['zeilen']] == [('kunde', '20095 Hamburg'), ('neu', '22113 Oststeinbek')], d)
check('Import: ohne Namen der Liste → 422', M.call('crm_akquise_import', {**IMP, 'quelle': ' '})[0] == 422)
check('Import: ohne Spalte „Firma“ → 422', M.call('crm_akquise_import', {**IMP, 'grid': [['Ort', 'PLZ'], ['Kiel', '24103']]})[0] == 422)
check('Import: nur Kopfzeile → 422', M.call('crm_akquise_import', {**IMP, 'grid': [KOPF]})[0] == 422)
check('Import: mehr als 5000 Zeilen → 422', M.call('crm_akquise_import', {**IMP, 'grid': [['Firma']] + [[f'Firma {i}'] for i in range(5001)]})[0] == 422)
check('Import: unbekannter Standard-Bereich → 422', M.call('crm_akquise_import', {**IMP, 'bereich': 'Imbissbuden'})[0] == 422)
st, d = M.call('crm_akquise_import', {**IMP, 'uebernehmen': True})
check('Import übernommen: 6 Kontakte im Pool', st == 200 and d['uebernommen'] is True and d['zahlen']['neu'] == 6 and M.call('crm_akquise')[1]['pool'] == 6, d.get('zahlen'))
roh = {x['firma']: x for x in dokument('crm-akquise')['liste']}
check('Import gespeichert: PLZ mit führender Null, unbekannter Bereich → Standard, Bereich unabhängig von der Schreibweise, ungültige E-Mail geleert, Zeilenumbruch und Steuerzeichen aus der Zelle entfernt',
      roh['Probe Imbiss']['plz'] == '01067' and roh['Probe Imbiss']['bereich'] == 'Sonstige' and roh['Steakhaus Beispiel']['bereich'] == 'Gastronomie'
      and roh['Bistro Beispiel']['email'] == '' and 'Bistro Beispiel' in roh and roh['Grillhaus Muster GmbH']['email'] == 'info@grillhaus-muster.example', roh['Probe Imbiss'])
check('Import gespeichert: alle im Pool, Liste und Schlüssel wie ein Interessent („i…“)',
      all(x['stand'] == 'pool' and x['quelle'] == 'Gastro Nord 12/2026' and x['id'].startswith('i') and x['von'] == '' for x in roh.values()) and len(roh) == 6)
st, d = M.call('crm_akquise_import', {**IMP, 'uebernehmen': True})
check('Zweiter Import derselben Datei: alles schon vorhanden, nichts geschrieben', st == 200 and d['uebernommen'] is False
      and d['zahlen'] == {'neu': 0, 'doppelt': 0, 'vorhanden': 7, 'kunde': 1, 'fehler': 1} and len(dokument('crm-akquise')['liste']) == 6, d.get('zahlen'))
ID = {x['firma']: x['id'] for x in roh.values()}
GRILL, STEAK, FLEISCH, CATERING, IMBISS, BISTRO = (ID[f] for f in ('Grillhaus Muster GmbH', 'Steakhaus Beispiel', 'Fleischerei Beispiel & Sohn', 'Catering Muster KG', 'Probe Imbiss', 'Bistro Beispiel'))

# ── Poolsuche ──
def pool(c=V, **q):
    st_, d_ = c.call('crm_akquise_pool', q)
    assert st_ == 200, (st_, d_)
    return d_


d = pool()
check('Pool: alle 6, nach Firma geordnet, Bereiche und Listen mit Anzahl', d['pool'] == 6 and d['treffer'] == 6
      and [z['firma'] for z in d['zeilen']] == sorted(ID, key=str.casefold) and d['bereiche'] == {'Gastronomie': 3, 'Fleischerei': 1, 'Catering': 1, 'Sonstige': 1}
      and d['quellen'] == {'Gastro Nord 12/2026': 6}, (d['bereiche'], d['quellen']))
check('Pool: Zeilen nur mit dem Nötigen (keine E-Mail, kein Hinweis, kein Ansprechpartner)',
      set(d['zeilen'][0]) == {'id', 'firma', 'plz', 'ort', 'telefon', 'bereich', 'quelle', 'vorher', 'standorteZahl'} and 'example' not in json.dumps(d), d['zeilen'][0])
check('Poolsuche: mehrere Wörter über Felder („grill hamburg“), Umlaut ausgeschrieben („luebeck“), Telefon ohne Gliederung',
      [z['id'] for z in pool(q='grill hamburg')['zeilen']] == [GRILL] and [z['id'] for z in pool(q='luebeck')['zeilen']] == [FLEISCH]
      and [z['id'] for z in pool(q='04515550300')['zeilen']] == [FLEISCH])
d = pool(bereich='Gastronomie')
check('Poolsuche: Bereich – Treffer gefiltert, die Zahlen je Bereich bleiben für die Auswahl', d['treffer'] == 3 and d['bereiche']['Fleischerei'] == 1 and d['pool'] == 6, d['bereiche'])
check('Poolsuche: PLZ-Anfang und „nur mit Telefon“', pool(plz='2')['treffer'] == 5 and pool(plz='01')['treffer'] == 1 and pool(tel=True)['treffer'] == 5
      and CATERING not in [z['id'] for z in pool(tel=True)['zeilen']])
check('Poolsuche: Liste; unbekannte Liste → nichts', pool(quelle='Gastro Nord 12/2026')['treffer'] == 6 and pool(quelle='Andere')['treffer'] == 0)
check('Poolsuche: unbekannter Bereich → 422', V.call('crm_akquise_pool', {'bereich': 'Imbissbuden'})[0] == 422)
check('Poolsuche: jeder mit Master (Tom)', pool(T)['treffer'] == 6)
check('Kontakt im Pool ist kein Kunde des CRM: Verlauf und Kundenblatt 404', V.call('crm_verlauf&key=' + GRILL)[0] == 404
      and V.call('crm_kunde_save', {'key': GRILL, 'felder': {'praeferenz': 'x'}})[0] == 404 and V.call('crm_aktivitaet', {'key': GRILL, 'art': 'Notiz', 'notiz': 'x'})[0] == 404)

# ── Ziehen ──
check('Ziehen: leere Auswahl → 422, mehr als 25 → 422', V.call('crm_akquise_ziehen', {'ids': []})[0] == 422 and V.call('crm_akquise_ziehen', {'ids': [f'i{i}' for i in range(26)]})[0] == 422)
st, d = V.call('crm_akquise_ziehen', {'ids': [GRILL, STEAK, 'iunbekannt']})
k = {x['key']: x for x in d.get('kontakte', [])}
check('Ziehen: zwei Kontakte gehören jetzt Vera (unbekannter Schlüssel zählt nicht)', st == 200 and set(k) == {GRILL, STEAK} and d['vergeben'] == []
      and all(x['art'] == 'akquise' and x['akquise']['stand'] == 'offen' and x['akquise']['stufe'] == 'neu' and x['akquise']['von'] == ids['vera']
              and x['akquise']['vonName'] == 'Vera Vertrieb' and x['akquise']['gezogenAm'] == HEUTE.isoformat() for x in k.values()), d)
check('Gezogener Kontakt: Form wie ein CRM-Eintrag (Firmendaten, leeres Kundenblatt, Bereich, Liste)', k[GRILL]['firma'] == 'Grillhaus Muster GmbH' and k[GRILL]['website'] == 'grillhaus-muster.example'
      and k[GRILL]['hinweis'] == 'Empfehlung' and k[GRILL]['crm']['kontakte'] == [] and k[GRILL]['crm']['interessen'] == [] and k[GRILL]['akquise']['bereich'] == 'Gastronomie'
      and k[GRILL]['akquise']['quelle'] == 'Gastro Nord 12/2026' and k[GRILL]['nr'] == '' and k[GRILL]['vertreter'] == '', k[GRILL])
st, d = V.call('crm_akquise_ziehen', {'ids': [GRILL]})
check('Ziehen: der eigene Kontakt noch einmal (zweiter Klick) zählt als gezogen, nicht als vergeben', st == 200 and [x['key'] for x in d['kontakte']] == [GRILL] and d['vergeben'] == [], d)
st, d = T.call('crm_akquise_ziehen', {'ids': [STEAK, FLEISCH]})
check('Ziehen: schon vergebener Kontakt wird genannt, nicht gezogen', st == 200 and [x['key'] for x in d['kontakte']] == [FLEISCH] and d['vergeben'] == ['Steakhaus Beispiel'], d)
check('Pool danach: 3; gezogene sind nicht mehr auffindbar', pool()['pool'] == 3 and pool(q='steakhaus')['treffer'] == 0)
check('Gezogen: Vera 2, Tom 1 (am Kontakt steht, wer); mit Master sehen alle alle 3 – „Meine Akquise“ filtert die Seite',
      {x['key']: x['akquise']['von'] for x in V.call('crm_akquise')[1]['kontakte']} == {GRILL: ids['vera'], STEAK: ids['vera'], FLEISCH: ids['tom']}
      and len(T.call('crm_akquise')[1]['kontakte']) == 3 and len(M.call('crm_akquise')[1]['kontakte']) == 3 and M.call('crm_akquise')[1]['master'] is True
      and M.call('crm_akquise')[1]['importieren'] is True and M.call('crm_akquise')[1]['uebernommen'] == {'meine': 0, 'alle': 0})
st, d = M.call('crm_start')
check('Kontakte der Akquise stehen in keiner Liste des CRM (Start) und nicht im CSV', st == 200 and [x['key'] for x in d['kunden']] == ['kaaa111111111']
      and 'Grillhaus' not in M.call('crm_export', {}, raw=True)[2], [x['key'] for x in d.get('kunden', [])])

# ── Gezogener Kontakt: Kundenblatt und Verlauf des CRM ──
AP = [{'name': 'Karl Koch', 'funktion': 'Küchenchef', 'telefon': '0172 5550123', 'telefon2': '', 'email': 'koch@grillhaus-muster.example', 'notiz': 'entscheidet über die Karte'}]
st, d = V.call('crm_kunde_save', {'key': GRILL, 'felder': {'kontakte': AP}})
check('Gezogener Kontakt: Ansprechpartner im Kundenblatt, Antwort bleibt ein Kontakt der Akquise', st == 200 and d['kunde']['art'] == 'akquise' and d['kunde']['crm']['kontakte'] == AP, d)
INT1 = [{'b': ['Rind', 'Südamerika', 'Kugel'], 't': 'ca. 150 kg pro Woche, frisch'}]
st, d = V.call('crm_kunde_save', {'key': GRILL, 'felder': {'interessen': INT1}, 'vorher': {'interessen': []}})
check('Interessen: Bausteine und Hinweis gespeichert', st == 200 and d['kunde']['crm']['interessen'] == INT1, d)
st, d = V.call('crm_kunde_save', {'key': GRILL, 'felder': {'interessen': INT1 + [{'b': ['Rind', 'rind ', 'Flanksteak', ''], 't': ''}, {'b': [], 't': ''}]}, 'vorher': {'interessen': INT1}})
INT2 = INT1 + [{'b': ['Rind', 'rind', 'Flanksteak'], 't': ''}]
check('Interessen: leere Bausteine und leere Einträge entfallen, gleiche Bausteine einmal', st == 200 and d['kunde']['crm']['interessen'] == INT2, d['kunde']['crm']['interessen'] if st == 200 else d)
st, d = V.call('crm_kunde_save', {'key': GRILL, 'felder': {'interessen': []}, 'vorher': {'interessen': INT1}})
check('Interessen: gleichzeitiges Bearbeiten → 409 mit der aktuellen Fassung, nichts überschrieben', st == 409 and d['kunde']['crm']['interessen'] == INT2, (st, d))
for name, wert in (('mehr als 20 Interessen', [{'b': ['Rind'], 't': str(i)} for i in range(21)]), ('mehr als 8 Bausteine', [{'b': [f'B{i}' for i in range(9)], 't': ''}]),
                   ('Baustein über 40 Zeichen', [{'b': ['x' * 41], 't': ''}]), ('Hinweis über 160 Zeichen', [{'b': [], 't': 'x' * 161}]), ('keine Liste', 'Rind'), ('Baustein keine Liste', [{'b': 'Rind', 't': ''}])):
    check(f'Interessen: {name} → 422', V.call('crm_kunde_save', {'key': GRILL, 'felder': {'interessen': wert}})[0] == 422)
bs = V.call('crm_start')[1]['bausteine']
check('Vorschläge: feste Gruppen und unter „Weitere“ das eigene Stichwort', list(bs) == ['Tierart', 'Herkunft', 'Teilstück', 'Zustand und Besonderes', 'Weitere']
      and 'Rind' in bs['Tierart'] and 'Südamerika' in bs['Herkunft'] and 'Kugel' in bs['Teilstück'] and bs['Weitere'] == ['Flanksteak'], bs)
st, d = V.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'interessen': [{'b': ['Schwein', 'Nacken'], 't': ''}]}})
check('Interessen auch am Kunden der Verwaltung (Kundenblatt)', st == 200 and d['kunde']['art'] == 'kunde' and d['kunde']['crm']['interessen'] == [{'b': ['Schwein', 'Nacken'], 't': ''}])
st, d = V.call('crm_aktivitaet', {'key': GRILL, 'art': 'Telefonat', 'notiz': 'Küchenchef möchte Kugel aus Südamerika testen.', 'naechster': 'Muster Kugel anbieten', 'faellig': MORGEN})
check('Notiz am Kontakt: Stufe „in Kontakt“, nächster Schritt und Wiedervorlage im Kundenblatt', st == 200 and d['kunde']['akquise']['stufe'] == 'kontakt'
      and d['kunde']['crm']['naechsterSchritt'] == 'Muster Kugel anbieten' and d['kunde']['crm']['wiedervorlage'] == MORGEN and d['kunde']['crm']['letzterKontakt'] == HEUTE.isoformat(), d)
V.call('crm_aktivitaet', {'key': GRILL, 'art': 'Angebot', 'notiz': 'Wochenangebot KW 49 gesendet.'})
st, d = V.call('crm_aktivitaet', {'key': GRILL, 'art': 'Telefonat', 'notiz': 'Nachgefasst.'})
check('Notiz „Angebot“: Stufe „Angebot gesendet“ – bleibt auch nach weiteren Notizen; der Kontakt zählt seine Notizen', st == 200 and d['kunde']['akquise']['stufe'] == 'angebot'
      and d['kunde']['aktivitaeten'] == 3, d['kunde'].get('aktivitaeten'))
check('Verlauf des Kontakts: 3 Einträge', len(V.call('crm_verlauf&key=' + GRILL)[1]['aktivitaeten']) == 3)
st, d = M.call('crm_start')
check('Notizen an Kontakten der Akquise zählen im CRM nicht mit (letzte Aktivitäten, Statistik)', d['letzte'] == [] and d['statistik']['gesamt'] == 0, d.get('statistik'))

# ── Von Hand anlegen, Firmendaten ändern ──
st, d = V.call('crm_akquise_save', {'firma': 'Landhotel Muster', 'plz': '25335', 'ort': 'Elmshorn', 'bereich': 'Gastronomie', 'telefon': '04121 5550 60', 'website': 'landhotel-muster.example'})
LAND = d['kontakt']['key'] if st == 200 else ''
check('Neu anlegen: gehört gleich dem Anlegenden', st == 200 and d['pool'] is False and d['kontakt']['akquise']['von'] == ids['vera'] and d['kontakt']['akquise']['quelle'] == 'Von Hand angelegt'
      and d['kontakt']['akquise']['stand'] == 'offen' and d['kontakt']['akquise']['bereich'] == 'Gastronomie' and LAND.startswith('i'), d)
st, d = V.call('crm_akquise_save', {'firma': 'Pool-Metzgerei Beispiel', 'plz': '30159', 'ort': 'Hannover', 'pool': True})
check('Neu anlegen „nur in den Pool“: kein eigener Kontakt, Pool wächst, Bereich „Nicht zugeordnet“', st == 200 and d['pool'] is True and d['kontakt'] is None and pool()['pool'] == 4
      and pool(q='pool-metzgerei')['zeilen'][0]['bereich'] == 'Nicht zugeordnet', d)
POOLM = pool(q='pool-metzgerei')['zeilen'][0]['id']
st, d = T.call('crm_akquise_save', {'firma': 'Landhotel Muster GmbH', 'plz': '25335', 'ort': 'Elmshorn'})
st2, d2 = T.call('crm_akquise_save', {'firma': 'musterfleischerei nord', 'plz': '20095'})
check('Neu anlegen: die Firma gibt es schon (in der Akquise bzw. als Kunde) → 409 „doppelt“, nichts angelegt', st == 409 and d['code'] == 'doppelt' and 'in der Akquise' in d['error']
      and st2 == 409 and 'als Kunden oder Interessenten' in d2['error'] and [x['key'] for x in T.call('crm_akquise')[1]['kontakte'] if x['akquise']['von'] == ids['tom']] == [FLEISCH], (st, d, st2, d2))
st, d = T.call('crm_akquise_save', {'firma': 'Landhotel Muster GmbH', 'plz': '25335', 'ort': 'Elmshorn', 'trotzdem': True})
check('Neu anlegen „trotzdem“: angelegt (z. B. eine andere Firma gleichen Namens)', st == 200 and d['kontakt']['akquise']['von'] == ids['tom'], d)
for name, b in (('Firma zu kurz', {'firma': 'X'}), ('deutsche PLZ vierstellig', {'firma': 'Neu GmbH', 'plz': '2533'}), ('ungültige E-Mail', {'firma': 'Neu GmbH', 'email': 'kein-at'}),
                ('unbekannter Bereich', {'firma': 'Neu GmbH', 'bereich': 'Imbissbuden'}), ('Firma über 120 Zeichen', {'firma': 'x' * 121})):
    check(f'Neu anlegen: {name} → 422', V.call('crm_akquise_save', b)[0] == 422)
st, d = V.call('crm_akquise_save', {'id': GRILL, 'firma': 'Grillhaus Muster GmbH', 'strasse': 'Musterstr. 12', 'plz': '20095', 'ort': 'Hamburg', 'telefon': '040 5550 111',
                                    'email': 'info@grillhaus-muster.example', 'website': 'grillhaus-muster.example', 'hinweis': 'Kauft bisher beim Großmarkt', 'bereich': 'Gastronomie'})
check('Firmendaten ändern: gespeichert, Kundenblatt und Stand unberührt', st == 200 and d['kontakt']['telefon'] == '040 5550 111' and d['kontakt']['hinweis'] == 'Kauft bisher beim Großmarkt'
      and d['kontakt']['crm']['interessen'] == INT2 and d['kontakt']['akquise']['stufe'] == 'angebot' and d['kontakt']['akquise']['von'] == ids['vera'], d)
# Zwei Bearbeiter: „vorher“ = Angaben beim Öffnen; hat sie inzwischen jemand geändert, 409 statt still überschreiben
AKQ_F = ('firma', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'telefon', 'email', 'website', 'hinweis')
stand_ = lambda k: {**{f_: k[f_] for f_ in AKQ_F}, 'bereich': k['akquise']['bereich']}
alt_ = stand_(d['kontakt'])
assert M.call('crm_akquise_save', {**alt_, 'id': GRILL, 'telefon': '040 5550 222', 'bereich': 'Einzelhandel', 'vorher': alt_})[0] == 200
st, r_ = V.call('crm_akquise_save', {**alt_, 'id': GRILL, 'strasse': 'Musterstr. 13', 'vorher': alt_})
check('Firmendaten mit altem Stand gespeichert: 409, Meldung nennt die Felder, neue Fassung dabei, nichts überschrieben', st == 409 and r_.get('code') == 'konflikt' and '(Telefon, Bereich)' in r_.get('error', '')
      and r_['kontakt']['telefon'] == '040 5550 222' and r_['kontakt']['strasse'] == 'Musterstr. 12', (st, r_))
st, r_ = V.call('crm_akquise_save', {**alt_, 'id': GRILL})
check('… ohne „vorher“ (ältere Oberfläche) wie bisher gespeichert (GR-006)', st == 200 and stand_(r_['kontakt']) == alt_, (st, r_))
check('Firmendaten ändern: ohne Master 403, Master 200, Kontakt im Pool 404, unbekannt 404',
      S.call('crm_akquise_save', {'id': GRILL, 'firma': 'Fremd GmbH'})[0] == 403 and M.call('crm_akquise_save', {'id': STEAK, 'firma': 'Steakhaus Beispiel', 'plz': '22765', 'ort': 'Hamburg', 'bereich': 'Gastronomie'})[0] == 200
      and V.call('crm_akquise_save', {'id': IMBISS, 'firma': 'Probe Imbiss'})[0] == 404 and V.call('crm_akquise_save', {'id': 'iunbekannt', 'firma': 'Neu GmbH'})[0] == 404)

# ── Stand: kein Interesse, wieder aufnehmen, zurück in den Pool ──
V.call('crm_aktivitaet', {'key': STEAK, 'art': 'Telefonat', 'notiz': 'Hat einen festen Lieferanten.', 'naechster': 'In einem Jahr nachfragen', 'faellig': MORGEN})
V.call('crm_kunde_save', {'key': STEAK, 'felder': {'interessen': [{'b': ['Rind', 'USA'], 't': ''}]}})
check('Stand: ohne Master 403, ungültiger Stand 422, Kontakt im Pool 404', S.call('crm_akquise_stand', {'id': STEAK, 'stand': 'kein'})[0] == 403
      and V.call('crm_akquise_stand', {'id': STEAK, 'stand': 'weg'})[0] == 422 and V.call('crm_akquise_stand', {'id': IMBISS, 'stand': 'kein'})[0] == 404)
st, d = V.call('crm_akquise_stand', {'id': STEAK, 'stand': 'kein', 'grund': 'fester Lieferant'})
check('Kein Interesse: Stand und Grund, nächster Schritt und Wiedervorlage entfallen, Interessen bleiben', st == 200 and d['kontakt']['akquise']['stand'] == 'kein'
      and d['kontakt']['akquise']['grund'] == 'fester Lieferant' and d['kontakt']['crm']['naechsterSchritt'] == '' and d['kontakt']['crm']['wiedervorlage'] == ''
      and d['kontakt']['crm']['interessen'] == [{'b': ['Rind', 'USA'], 't': ''}] and d['kontakt']['akquise']['hist'][-1]['was'] == 'kein Interesse: fester Lieferant', d)
check('Kein Interesse: lässt sich nicht ins CRM übernehmen (404)', V.call('crm_akquise_uebernehmen', {'id': STEAK})[0] == 404)
st, d = V.call('crm_akquise_stand', {'id': STEAK, 'stand': 'offen'})
check('Wieder aufnehmen: offen, Grund leer', st == 200 and d['kontakt']['akquise']['stand'] == 'offen' and d['kontakt']['akquise']['grund'] == '')
V.call('crm_akquise_stand', {'id': STEAK, 'stand': 'kein', 'grund': 'fester Lieferant'})
st, d = V.call('crm_akquise_stand', {'id': STEAK, 'stand': 'pool'})
z = pool(q='steakhaus')['zeilen']
check('Zurück in den Pool: kein eigener Kontakt mehr, im Pool mit Hinweis, was war', st == 200 and d['kontakt'] is None and len(z) == 1
      and z[0]['vorher'] == {'was': 'kein Interesse (fester Lieferant), zurück in den Pool', 'am': HEUTE.isoformat(), 'wer': 'Vera Vertrieb'}, z)
check('Zurück im Pool: Kundenblatt und Verlauf nicht mehr erreichbar', V.call('crm_verlauf&key=' + STEAK)[0] == 404 and STEAK not in [x['key'] for x in V.call('crm_akquise')[1]['kontakte']])
st, d = T.call('crm_akquise_ziehen', {'ids': [STEAK]})
check('Wieder gezogen (Kollege): Verlauf und Interessen sind noch da, was vorher war steht am Kontakt', st == 200 and d['kontakte'][0]['akquise']['von'] == ids['tom']
      and d['kontakte'][0]['crm']['interessen'] == [{'b': ['Rind', 'USA'], 't': ''}] and d['kontakte'][0]['akquise']['stufe'] == 'kontakt'
      and [h['was'] for h in d['kontakte'][0]['akquise']['hist']][-1] == 'kein Interesse (fester Lieferant), zurück in den Pool'
      and len(T.call('crm_verlauf&key=' + STEAK)[1]['aktivitaeten']) == 1, d)

# ── Übernahme ins CRM ──
check('Übernehmen: ohne Master 403, unbekannt 404, Kontakt im Pool 404', S.call('crm_akquise_uebernehmen', {'id': GRILL})[0] == 403
      and V.call('crm_akquise_uebernehmen', {'id': 'iunbekannt'})[0] == 404 and V.call('crm_akquise_uebernehmen', {'id': IMBISS})[0] == 404)
st, d = V.call('crm_akquise_uebernehmen', {'id': GRILL})
ku = d.get('kunde') or {}
check('Übernehmen: wird Interessent mit gleichem Schlüssel, Vertreter des Mitarbeiters, Bereich als Kategorie', st == 200 and ku['key'] == GRILL and ku['art'] == 'interessent'
      and ku['vertreter'] == '11' and ku['crm']['segment'] == 'Gastronomie' and ku['crm']['status'] == 'Interessent' and 'akquise' not in ku, ku)
check('Übernehmen: Ansprechpartner, Interessen, nächster Schritt, Firmendaten, Website, Hinweis und Herkunft sind da', ku['crm']['kontakte'] == AP and ku['crm']['interessen'] == INT2
      and ku['crm']['naechsterSchritt'] == 'Muster Kugel anbieten' and ku['telefon'] == '040 5550 111' and ku['website'] == 'grillhaus-muster.example'
      and ku['hinweis'] == 'Kauft bisher beim Großmarkt' and ku['herkunft'] == {'quelle': 'Gastro Nord 12/2026', 'uebernommen': HEUTE.isoformat(), 'hist': [], 'standorte': [], 'zugewiesen': None}
      and ku['aktivitaeten'] == 3, ku)
blatt = dokument('crm-kunden')['eintraege'][GRILL]
check('Übernehmen: Website, Hinweis und Herkunft stehen im Kundenblatt (dort behält sie auch die Vorversion), nicht in der Zeile des Interessenten',
      blatt['akquise']['vonId'] == ids['vera'] and blatt['akquise']['website'] == 'grillhaus-muster.example' and blatt['akquise']['quelle'] == 'Gastro Nord 12/2026'
      and not {'akquise', 'website', 'hinweis'} & set(dokument('crm-interessenten')['liste'][0]), blatt.get('akquise'))
check('Übernehmen: die Website wird das Feld „Website“ des Kundenblatts (Inhaber 04.12.2026)', blatt.get('website') == 'grillhaus-muster.example'
      and ku['crm']['website'] == 'grillhaus-muster.example', (blatt.get('website'), ku['crm'].get('website')))
st, d = V.call('crm_start')
check('Nach der Übernahme: in der Kundenliste, Notizen zählen jetzt mit, nicht mehr in der Akquise', GRILL in [x['key'] for x in d['kunden']] and d['statistik']['gesamt'] == 3
      and GRILL not in [x['key'] for x in V.call('crm_akquise')[1]['kontakte']] and len(V.call('crm_verlauf&key=' + GRILL)[1]['aktivitaeten']) == 3, d.get('statistik'))
check('Übernommen in diesem Monat: Vera 1, Tom 0, alle 1', V.call('crm_akquise')[1]['uebernommen'] == {'meine': 1, 'alle': 1} and T.call('crm_akquise')[1]['uebernommen'] == {'meine': 0, 'alle': 1}
      and M.call('crm_akquise')[1]['uebernommen'] == {'meine': 0, 'alle': 1})
check('Übernehmen zweimal: 404, kein zweiter Interessent', V.call('crm_akquise_uebernehmen', {'id': GRILL})[0] == 404 and len(dokument('crm-interessenten')['liste']) == 1)
# Abbruch nach dem ersten Schreibvorgang nachstellen: der Kontakt steht schon bei den Interessenten, aber noch in der Akquise,
# und das Kundenblatt kennt weder Herkunft noch Kategorie
akq = dokument('crm-akquise')
akq['liste'].append({**roh['Grillhaus Muster GmbH'], 'stand': 'offen', 'von': ids['vera'], 'vonName': 'Vera Vertrieb', 'vonVertreter': '11', 'gezogen': '2026-12-01T08:00:00Z', 'grund': ''})
storage_write('crm-akquise', akq)
kb = dokument('crm-kunden')
del kb['eintraege'][GRILL]['akquise'], kb['eintraege'][GRILL]['segment']
storage_write('crm-kunden', kb)
check('Nach dem Abbruch: der Kontakt geht nicht zurück in den Pool (er ist schon Interessent) → 409', V.call('crm_akquise_stand', {'id': GRILL, 'stand': 'pool'})[0] == 409)
st, d = V.call('crm_akquise_uebernehmen', {'id': GRILL})
check('Übernehmen ist wiederholbar: der zweite Versuch holt Herkunft und Kategorie nach, legt keinen zweiten Interessenten an und nimmt den Kontakt aus der Akquise', st == 200
      and len(dokument('crm-interessenten')['liste']) == 1 and d['kunde']['crm']['segment'] == 'Gastronomie' and d['kunde']['herkunft']['quelle'] == 'Gastro Nord 12/2026'
      and d['kunde']['telefon'] == '040 5550 111' and GRILL not in [x['id'] for x in dokument('crm-akquise')['liste']], d)
st, d = V.call('crm_interessent_save', {'id': GRILL, 'firma': 'Grillhaus Muster GmbH', 'strasse': 'Neue Str. 1', 'plz': '20095', 'ort': 'Hamburg', 'vertreter': '11'})
check('Interessent später ändern: Website, Hinweis und Herkunft bleiben', st == 200 and d['kunde']['strasse'] == 'Neue Str. 1' and d['kunde']['website'] == 'grillhaus-muster.example'
      and d['kunde']['herkunft']['quelle'] == 'Gastro Nord 12/2026', d)
# vor dem Feld „Website“ übernommen (Kundenblatt ohne den Schlüssel): die Website der Akquise gilt, bis im Kundenblatt eine eingetragen oder gelöscht wird
kb = dokument('crm-kunden'); del kb['eintraege'][GRILL]['website']; storage_write('crm-kunden', kb)
web = lambda: next(x for x in V.call('crm_start')[1]['kunden'] if x['key'] == GRILL)['crm']['website']   # noqa: E731
check('Website: ältere Übernahme ohne das Feld zeigt die Website der Akquise', web() == 'grillhaus-muster.example')
V.call('crm_kunde_save', {'key': GRILL, 'felder': {'website': 'https://grillhaus-muster.example/karte'}})
check('Website: im Kundenblatt eingetragen gilt sie, die der Akquise bleibt als Herkunft', web() == 'https://grillhaus-muster.example/karte'
      and dokument('crm-kunden')['eintraege'][GRILL]['akquise']['website'] == 'grillhaus-muster.example')
V.call('crm_kunde_save', {'key': GRILL, 'felder': {'website': ''}})
check('Website: gelöscht bleibt sie leer (die der Akquise kommt nicht zurück)', web() == '')
V.call('crm_kunde_save', {'key': GRILL, 'felder': {'website': 'grillhaus-muster.example'}})
st, d = M.call('crm_akquise_uebernehmen', {'id': STEAK})
check('Übernehmen durch den Master: Vertreter dessen, der gezogen hat (Tom), und die Vorgeschichte geht mit ins CRM', st == 200 and d['kunde']['vertreter'] == '12'
      and [h['was'] for h in d['kunde']['herkunft']['hist']] == ['kein Interesse: fester Lieferant', 'wieder aufgenommen', 'kein Interesse: fester Lieferant', 'kein Interesse (fester Lieferant), zurück in den Pool']
      and d['kunde']['herkunft']['hist'][-1]['wer'] == 'Vera Vertrieb' and d['kunde']['crm']['interessen'] == [{'b': ['Rind', 'USA'], 't': ''}], d.get('kunde', d))
check('Stammdaten der Verwaltung unverändert (E-1)', storage_raw('kunden') == kunden_vorher)

# ── Oberfläche ──
XLSX = os.path.join(WORK, 'akquise-liste.xlsx')
wb = openpyxl.Workbook(); ws = wb.active
for zeile in ([KOPF] + [['Weinstube Muster', 'Rebenweg 4', 55116, 'Mainz', '06131 5550 70', '', 'Frau Muster', 'Gastronomie', '', ''],
                        ['Hofladen Beispiel', 'Feldweg 9', 31134, 'Hildesheim', '', 'hofladen@beispiel.example', '', 'Einzelhandel', '', 'Regional'],
                        ['Musterfleischerei Nord GmbH', '', 20095, 'Hamburg', '', '', '', '', '', '']]):
    ws.append(zeile)
wb.save(XLSX)
# dieselbe Liste, wie manche Programme sie schreiben: jedes Element mit Kürzel („<x:sheet>“ statt „<sheet>“) – gültiges Excel
XLSX_KUERZEL = os.path.join(WORK, 'akquise-kuerzel.xlsx')
with zipfile.ZipFile(XLSX) as ein, zipfile.ZipFile(XLSX_KUERZEL, 'w', zipfile.ZIP_DEFLATED) as aus:
    for name in ein.namelist():
        inhalt_ = ein.read(name)
        if re.match(r'xl/(workbook\.xml|sharedStrings\.xml|worksheets/.+\.xml)$', name):
            xml_ = inhalt_.decode('utf-8').replace('xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"', 'xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main"')
            inhalt_ = re.sub(r'<(/?)(?=[A-Za-z])', r'<\1x:', xml_).encode('utf-8')
        aus.writestr(name, inhalt_)

with sync_playwright() as p:
    br = p.chromium.launch()

    def anmelden(user, pw, ip, breite=1280, thema='light', warte='#akq-tabelle'):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin', color_scheme=thema)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e))); # abgelehnte Anfragen (422 bei der geprüften Fehleingabe) meldet der Browser auch in der Konsole – das sind keine Skriptfehler
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/#akquise'); pg.wait_for_selector(warte)
        return ctx, pg

    def text(pg, sel):
        return ' '.join(pg.locator(sel).first.inner_text().split())
    def inhalt(pg, sel):   # Text auch, wenn er gerade nicht zu sehen ist (Kennzahlen der Akquise: beim Öffnen zugeklappt)
        return ' '.join(pg.locator(sel).first.text_content().split())

    def marken(pg, sel):   # Bausteine als Liste (ohne das × der Marken im Fenster)
        return pg.evaluate("(s) => [...document.querySelectorAll(s + ' .crm-bs')].map((e) => e.firstChild.textContent)", sel)

    def schliessen(pg, liste):   # Pop-up schließen und auf die neu gezeichnete Liste warten (gezeichnet wird erst nach dem Schließen)
        pg.click('#dlg-kunde [data-schliessen]')
        pg.wait_for_function("(l) => !document.querySelector('#dlg-kunde').open && l[0] === document.querySelector('#akq-tabelle').textContent.includes(l[1])", arg=list(liste))

    def zeilen(pg):
        return pg.locator('#akq-tabelle tbody tr:not(.crm-akq-gruppe)').count()

    def breit(pg, sel='document.documentElement'):
        return pg.evaluate(f"(() => {{ const e = {sel}; return e.scrollWidth <= e.clientWidth + 1; }})()")

    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11')
    check('Reiter „Akquise“ aus der Adresse (#akquise), Zahl am Reiter = heute dran (Landhotel: neu gezogen)',
          pg.get_attribute('#crm-tabs [data-tab="akquise"]', 'aria-selected') == 'true' and text(pg, '#crm-akq-zahl') == '1', text(pg, '#crm-tabs'))
    check('Kennzahlen beim Öffnen zugeklappt (wie im Cockpit, Inhaber 03.12.2026)', pg.is_visible('.crm-akq-klappe > summary') and pg.is_hidden('.crm-akq-kpis'))
    pg.click('.crm-akq-klappe > summary'); pg.wait_for_selector('.crm-akq-kpis', state='visible')
    werte = [inhalt(pg, f'.crm-akq-kpis .crm-wert:nth-child({i}) b') for i in range(1, 6)]
    check('Zahlen: Pool 4, Meine Akquise 1, in Kontakt 0, Angebot gesendet 0, übernommen 1', werte == ['4', '1', '0', '0', '1'], werte)
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_kennzahlen_1280.png'), animations='disabled')   # Pfeil am Ende seiner Drehung
    pg.fill('#akq-suche', 'gibtesnicht'); pg.wait_for_function("document.querySelector('#akq-tabelle').textContent.includes('Kein Kontakt passt zu Suche und Auswahl.')")   # Liste neu gezeichnet
    check('Aufgeklappt bleibt aufgeklappt, wenn die Liste neu gezeichnet wird', pg.is_visible('.crm-akq-kpis'))
    pg.fill('#akq-suche', ''); pg.wait_for_function("document.querySelectorAll('#akq-tabelle tbody tr:not(.crm-akq-gruppe)').length === 1")
    pg.click('.crm-akq-klappe > summary'); pg.wait_for_selector('.crm-akq-kpis', state='hidden')
    check('Liste: Abschnitt „Heute dran“ mit dem neu gezogenen Kontakt, Stand „Neu gezogen“, nächster Schritt „Erstkontakt“',
          text(pg, '#akq-tabelle .crm-akq-gruppe th') == 'Heute dran 1' and 'Landhotel Muster' in text(pg, '#akq-tabelle tbody tr:nth-child(2)')
          and 'Neu gezogen' in text(pg, '#akq-tabelle tbody tr:nth-child(2)') and 'Erstkontakt' in text(pg, '#akq-tabelle tbody tr:nth-child(2) td.schritt'), text(pg, '#akq-tabelle'))
    check('Mit Master (Vera): Ansicht „Team“ und „Importieren“, Knopf „Aus dem Pool“', pg.locator('[data-akq-ansicht="team"]').count() == 1 and pg.locator('[data-akq-import]').count() == 1
          and text(pg, '[data-akq-pool-oeffnen]') == 'Aus dem Pool')

    # Aus dem Pool ziehen
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    check('Pool-Fenster: 4 Kontakte, Bereiche zum Antippen mit Anzahl', pg.locator('#akq-pool-liste .crm-akq-pz').count() == 4 and text(pg, '#akq-pool-sub').startswith('4 mögliche Kunden')
          and [' '.join(t.split()) for t in pg.locator('#akq-pool-bereiche button').all_inner_texts()] == ['Alle 4', 'Catering 1', 'Gastronomie 1', 'Sonstige 1', 'Nicht zugeordnet 1'],
          pg.locator('#akq-pool-bereiche button').all_inner_texts())
    check('Pool-Fenster: früherer Stand steht in der Zeile nicht bei neuen Kontakten; Liste als Nebenangabe', 'Gastro Nord 12/2026' in text(pg, f'.crm-akq-pz:has([data-akq-wahl="{BISTRO}"]) .neben')
          and pg.locator('#akq-pool-liste .neben.vorher').count() == 0)
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_1280.png'))
    pg.fill('#akq-pool-q', 'imbiss dresden'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    check('Pool-Fenster: Suche auf dem Server, Trefferzahl', text(pg, '#akq-pool-treffer') == '1 Treffer' and 'Probe Imbiss' in text(pg, '#akq-pool-liste'))
    pg.fill('#akq-pool-q', ''); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 4")
    pg.click('#akq-pool-bereiche [data-akq-pb="Catering"]'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    check('Pool-Fenster: Bereich gewählt', pg.get_attribute('#akq-pool-bereiche [data-akq-pb="Catering"]', 'aria-pressed') == 'true' and 'Catering Muster KG' in text(pg, '#akq-pool-liste'))
    pg.check(f'[data-akq-wahl="{CATERING}"]')
    check('Pool-Fenster: Auswahl zählt am Knopf', text(pg, '#akq-pool-ziehen') == '1 Kontakt ziehen' and pg.is_enabled('#akq-pool-ziehen'))
    pg.click('#akq-pool-bereiche [data-akq-pb=""]'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 4")
    check('Pool-Fenster: Auswahl bleibt über die Suche hinweg', pg.is_checked(f'[data-akq-wahl="{CATERING}"]'))
    pg.click('#akq-pool-ziehen'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    pg.wait_for_function("document.querySelector('#akq-tabelle').textContent.includes('Catering Muster KG')")
    check('Mehrere ziehen: Fenster zu, Kontakt steht unter „Heute dran“, Zahl am Reiter 2, Pool 3', text(pg, '#crm-akq-zahl') == '2' and inhalt(pg, '.crm-akq-kpis .crm-wert:nth-child(1) b') == '3')
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.click(f'[data-akq-zieh="{BISTRO}"]'); pg.wait_for_selector('#dlg-kunde[open] #akq-leiste')
    check('Einzeln ziehen öffnet den Kontakt: Kopf „Akquise · Bereich“, gezogen von, Leiste mit Stand „Gezogen“',
          pg.text_content('#kunde-kicker') == 'Akquise · Gastronomie' and text(pg, '#kunde-titel') == 'Bistro Beispiel' and 'gezogen von Vera Vertrieb' in text(pg, '#kunde-sub')
          and 'Gezogen' in text(pg, '#akq-leiste [aria-current="step"]'), (pg.text_content('#kunde-kicker'), text(pg, '#kunde-sub')))
    check('Kontakt: Reiter Übersicht und Kundenblatt (keine Kennzahlen, keine Angebote), keine Karte „Angebote“',
          [text(pg, f'#kunde-reiter button:nth-child({i})') for i in range(1, pg.locator('#kunde-reiter button').count() + 1)] == ['Übersicht', 'Kundenblatt'] and pg.locator('#ku-angebote').count() == 0)

    # Interesse eintragen – nur mit der Tastatur
    pg.click('#ku-interessen [data-interesse="neu"]'); pg.wait_for_selector('#dlg-interesse[open]')
    check('Fenster „Interesse eintragen“: Bausteine in Gruppen, Entfernen ausgeblendet', pg.locator('#ie-gruppen .crm-ie-gruppe').count() == 5 and pg.is_hidden('#ie-entfernen')
          and pg.evaluate("document.activeElement.id") == 'ie-wort', pg.locator('#ie-gruppen .crm-ie-gruppe').count())
    pg.keyboard.type('rind suedamerika ')
    check('Tippen: bekannte Bausteine werden beim Leerzeichen übernommen (auch „suedamerika“ → Südamerika)', marken(pg, '#ie-chips') == ['Rind', 'Südamerika'] and pg.input_value('#ie-wort') == '', marken(pg, '#ie-chips'))
    pg.keyboard.type('kug')
    check('Tippen: Vorschlag „Kugel“ aus „Teilstück“, Enter übernimmt ihn', 'Kugel' in text(pg, '#ie-vorschlag button:first-child') and 'Teilstück' in text(pg, '#ie-vorschlag button:first-child'), text(pg, '#ie-vorschlag'))
    pg.keyboard.press('Enter')
    pg.keyboard.type('Flanksteak,Tomahawk')
    check('Tippen: Komma macht ein eigenes Stichwort; „Flanksteak“ ist schon als Vorschlag bekannt (Weitere)', marken(pg, '#ie-chips') == ['Rind', 'Südamerika', 'Kugel', 'Flanksteak'] and pg.input_value('#ie-wort') == 'Tomahawk', marken(pg, '#ie-chips'))
    pg.keyboard.press('Enter')
    check('Antippen: gewählte Bausteine sind in den Gruppen markiert', pg.get_attribute('#ie-gruppen [data-ie-b="Rind"]', 'aria-pressed') == 'true' and pg.get_attribute('#ie-gruppen [data-ie-b="Kalb"]', 'aria-pressed') == 'false')
    pg.focus('#ie-gruppen [data-ie-b="frisch"]'); pg.keyboard.press('Enter')
    check('Antippen mit der Tastatur: der Knopf behält den Fokus und ist gewählt', pg.evaluate("document.activeElement.dataset.ieB") == 'frisch' and pg.get_attribute('#ie-gruppen [data-ie-b="frisch"]', 'aria-pressed') == 'true')
    pg.click('#ie-chips [data-ie-weg="3"]')
    pg.fill('#ie-hinweis', 'ca. 80 kg pro Woche')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_interesse_1280.png'))
    pg.click('#ie-speichern'); pg.wait_for_function("!document.querySelector('#dlg-interesse').open")
    check('Interesse gespeichert: Karte zeigt Bausteine und Hinweis', marken(pg, '#ku-interessen') == ['Rind', 'Südamerika', 'Kugel', 'Tomahawk', 'frisch'] and 'ca. 80 kg pro Woche' in text(pg, '#ku-interessen'), text(pg, '#ku-interessen'))
    st, d = V.call('crm_akquise')
    bistro = next(x for x in d['kontakte'] if x['key'] == BISTRO)
    check('Interesse steht auf dem Server', bistro['crm']['interessen'] == [{'b': ['Rind', 'Südamerika', 'Kugel', 'Tomahawk', 'frisch'], 't': 'ca. 80 kg pro Woche'}], bistro['crm']['interessen'])
    pg.click('#ku-interessen [data-interesse="0"]'); pg.wait_for_selector('#dlg-interesse[open]')
    check('Interesse bearbeiten: Bausteine und Hinweis vorbelegt, „Entfernen“ sichtbar', marken(pg, '#ie-chips')[:2] == ['Rind', 'Südamerika'] and pg.input_value('#ie-hinweis') == 'ca. 80 kg pro Woche' and pg.is_visible('#ie-entfernen'))
    pg.dblclick('#ie-entfernen')
    check('Interesse entfernen fragt nach, auch ein Doppelklick bestätigt nicht', text(pg, '#ie-entfernen') == 'Wirklich entfernen?' and pg.is_visible('#dlg-interesse[open]'))
    # Liste mit mehr als acht Bausteinen einfügen: nichts geht verloren, der Rest bleibt im Feld
    pg.fill('#ie-wort', 'Hals, Nacken vom Weiderind, Beinscheibe, Tafelspitz, Bürgermeisterstück')
    check('Interesse: eingefügte Liste – acht Bausteine, der Rest bleibt im Feld, Hinweis', len(marken(pg, '#ie-chips')) == 8 and pg.input_value('#ie-wort') == 'Tafelspitz, Bürgermeisterstück'
          and 'Höchstens 8' in text(pg, '#interesse-meldung') and pg.is_hidden('#ie-vorschlag'), (marken(pg, '#ie-chips'), pg.input_value('#ie-wort')))
    pg.click('#ie-speichern')
    check('… Speichern verwirft den Rest nicht', pg.is_visible('#dlg-interesse[open]') and pg.input_value('#ie-wort') == 'Tafelspitz, Bürgermeisterstück', pg.input_value('#ie-wort'))
    pg.click('#ie-chips [data-ie-weg="0"]'); pg.fill('#ie-wort', 'Tafelspitz, Bürgermeisterstück')
    check('… Platz geschaffen: der nächste rückt nach, der letzte bleibt stehen', marken(pg, '#ie-chips')[-1] == 'Tafelspitz' and pg.input_value('#ie-wort') == 'Bürgermeisterstück', (marken(pg, '#ie-chips'), pg.input_value('#ie-wort')))
    pg.fill('#ie-wort', 'x' * 41); pg.keyboard.press('Enter')
    check('Interesse: Baustein über 40 Zeichen wird gemeldet, nicht gekürzt', pg.input_value('#ie-wort') == 'x' * 41 and '40 Zeichen' in text(pg, '#interesse-meldung'))
    pg.click('#dlg-interesse button.btn[data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-interesse').open")

    # Notiz → Stand „In Kontakt“
    pg.fill('#akt-notiz', 'Erstes Gespräch mit der Inhaberin, will Muster.'); pg.fill('#akt-naechster', 'Muster bringen'); pg.click('.crm-notiz-schnell [data-wv]:first-child')
    pg.click('#akt-speichern'); pg.wait_for_function("document.querySelector('#akq-leiste [aria-current=step]').textContent.includes('In Kontakt')")
    check('Notiz gespeichert: Leiste „In Kontakt“, „Gezogen“ erledigt, nächster Schritt in der Karte', pg.locator('#akq-leiste li.fertig').count() == 1 and 'Muster bringen' in text(pg, '#ku-schritt'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_kontakt_1280.png'))

    # Kundenblatt: Firmendaten bearbeiten
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    check('Kundenblatt des Kontakts: Firmendaten mit Liste, ohne Einordnung/Anrufen/Letzter Auftrag', 'Firmendaten' in text(pg, '.crm-ku-stamm') and 'Gastro Nord 12/2026' in text(pg, '.crm-ku-stamm')
          and pg.evaluate("[...document.querySelectorAll('#kunde-inhalt [data-blatt]')].map((e) => e.dataset.blatt)") == ['wiedervorlage', 'letzterKontakt', 'praeferenz'])
    pg.click('[data-akq-bearbeiten]'); pg.wait_for_selector('#dlg-akq-kontakt[open]')
    check('Firmendaten bearbeiten: vorbelegt, „nur in den Pool“ ausgeblendet', pg.input_value('#aq-firma') == 'Bistro Beispiel' and pg.input_value('#aq-plz') == '21335'
          and pg.input_value('#aq-bereich') == 'Gastronomie' and pg.is_hidden('#aq-pool-zeile'))
    pg.fill('#aq-plz', '2133'); pg.click('#aq-speichern'); pg.wait_for_selector('#akq-meldung.fehler')
    check('Firmendaten: Fehler des Servers steht im Fenster', 'PLZ' in text(pg, '#akq-meldung') or 'Postleitzahl' in text(pg, '#akq-meldung'), text(pg, '#akq-meldung'))
    pg.fill('#aq-plz', '21335'); pg.fill('#aq-email', 'bistro@beispiel.example'); pg.fill('#aq-website', 'bistro-beispiel.example')
    b_ = next(x for x in dokument('crm-akquise')['liste'] if x['firma'] == 'Bistro Beispiel')
    assert M.call('crm_akquise_save', {**{f_: b_.get(f_, '') for f_ in (*AKQ_F, 'bereich')}, 'id': b_['id'], 'telefon': '04131 777'})[0] == 200
    pg.click('#aq-speichern'); pg.wait_for_function("document.querySelector('#akq-meldung').textContent.includes('inzwischen')")
    check('Firmendaten: inzwischen hat jemand anderes gespeichert – Hinweis, fremde Änderung steht im Formular, eigene bleibt', '(Telefon)' in text(pg, '#akq-meldung')
          and pg.input_value('#aq-telefon') == '04131 777' and pg.input_value('#aq-email') == 'bistro@beispiel.example', text(pg, '#akq-meldung'))
    pg.click('#aq-speichern'); pg.wait_for_function("!document.querySelector('#dlg-akq-kontakt').open")
    pg.wait_for_function("document.querySelector('.crm-ku-stamm').textContent.includes('bistro@beispiel.example')")
    check('Firmendaten gespeichert: Kundenblatt zeigt E-Mail und Website als Link (https)', pg.get_attribute('.crm-ku-stamm a[target="_blank"]', 'href') == 'https://bistro-beispiel.example'
          and pg.get_attribute('.crm-ku-stamm a[target="_blank"]', 'rel') == 'noopener noreferrer')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_kundenblatt_1280.png'))
    schliessen(pg, (True, 'Muster bringen'))

    # Liste nach Dringlichkeit, Wege je Zeile
    gruppen = [' '.join(t.split()) for t in pg.locator('#akq-tabelle .crm-akq-gruppe th').all_inner_texts()]
    check('Liste: nach Dringlichkeit – heute dran (neu gezogen), nächste 7 Tage (Wiedervorlage morgen)', gruppen == ['Heute dran 2', 'In den nächsten 7 Tagen 1'] and zeilen(pg) == 3, gruppen)
    check('Liste: Interesse, Stand und nächster Schritt in der Zeile', 'Rind · Südamerika · Kugel · Tomahawk · frisch' in text(pg, '#akq-tabelle tr:has-text("Bistro Beispiel") td.int')
          and 'In Kontakt' in text(pg, '#akq-tabelle tr:has-text("Bistro Beispiel")') and text(pg, '#akq-tabelle tr:has-text("Bistro Beispiel") td.schritt') == 'Muster bringen morgen',
          text(pg, '#akq-tabelle tr:has-text("Bistro Beispiel")'))
    check('Liste: Anrufen und E-Mail je Zeile als Link', pg.get_attribute('#akq-tabelle tr:has-text("Landhotel Muster") td.wege a', 'href') == 'tel:04121555060'
          and pg.get_attribute('#akq-tabelle tr:has-text("Bistro Beispiel") td.wege a[href^="mailto:"]', 'href') == 'mailto:bistro@beispiel.example')
    check('Zahlen folgen: Meine Akquise 3, in Kontakt 1', [inhalt(pg, f'.crm-akq-kpis .crm-wert:nth-child({i}) b') for i in (2, 3)] == ['3', '1'])
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_1280.png'), full_page=True)

    # Kein Interesse (mit Grund), Ansicht „Kein Interesse“, wieder aufnehmen
    pg.click('#akq-tabelle tr:has-text("Bistro Beispiel") [data-oeffnen]'); pg.wait_for_selector('#akq-leiste')
    pg.click('[data-akq-kein]'); pg.fill('#akq-grund', 'zu klein'); pg.keyboard.press('Enter')
    pg.wait_for_selector('#akq-leiste .crm-akq-kein')
    check('Kein Interesse: Leiste zeigt Grund, „Wieder aufnehmen“ und „Zurück in den Pool“', text(pg, '#akq-leiste .crm-akq-kein') == 'Kein Interesse · zu klein'
          and pg.locator('#akq-leiste [data-akq-offen]').count() == 1 and pg.locator('#akq-leiste [data-akq-uebernehmen]').count() == 0 and 'Kein nächster Schritt' in text(pg, '#ku-schritt'))
    schliessen(pg, (False, 'Bistro Beispiel'))
    check('Liste: abgelegter Kontakt nicht mehr unter „Meine Akquise“', 'Bistro Beispiel' not in text(pg, '#akq-tabelle') and text(pg, '[data-akq-ansicht="kein"]') == 'Kein Interesse · 1')
    pg.click('[data-akq-ansicht="kein"]')
    check('Ansicht „Kein Interesse“: Kontakt mit Grund', 'Bistro Beispiel' in text(pg, '#akq-tabelle') and 'zu klein' in text(pg, '#akq-tabelle') and pg.locator('#akq-stufe').count() == 0)
    pg.click('#akq-tabelle [data-oeffnen]'); pg.wait_for_selector('#akq-leiste [data-akq-offen]')
    pg.click('[data-akq-offen]'); pg.wait_for_selector('#akq-leiste .crm-akq-schritte')
    check('Wieder aufnehmen: Leiste zurück, was vorher war steht darunter', 'Vorher in der Akquise: kein Interesse: zu klein' in text(pg, '#akq-leiste'), text(pg, '#akq-leiste'))
    schliessen(pg, (False, 'Bistro Beispiel'))
    pg.click('[data-akq-ansicht="meine"]')

    # Liste: „Später“ erst auf Klick, Suche nach Interesse, Bereich
    gruppen = [' '.join(t.split()) for t in pg.locator('#akq-tabelle .crm-akq-gruppe th').all_inner_texts()]
    check('Liste: wieder aufgenommen ohne Termin steht unter „Später“ – zugeklappt, solange Dringenderes da ist', gruppen == ['Heute dran 2', 'Später und ohne Termin · 1 anzeigen'] and zeilen(pg) == 2, gruppen)
    pg.fill('#akq-suche', 'tomahawk'); pg.wait_for_function("document.querySelectorAll('#akq-tabelle tbody tr:not(.crm-akq-gruppe)').length === 1")
    check('Liste: Suche findet das Interesse (auch unter „Später“), Fokus bleibt im Suchfeld', 'Bistro Beispiel' in text(pg, '#akq-tabelle') and pg.evaluate("document.activeElement.id") == 'akq-suche', text(pg, '#akq-tabelle'))
    pg.fill('#akq-suche', ''); pg.wait_for_function("document.querySelectorAll('#akq-tabelle tbody tr:not(.crm-akq-gruppe)').length === 2")
    pg.click('[data-akq-spaeter]')
    check('Liste: „Später“ aufgeklappt', zeilen(pg) == 3 and 'Später und ohne Termin 1' in text(pg, '#akq-tabelle tbody:last-child .crm-akq-gruppe th'))
    pg.select_option('#akq-bereich', 'Catering')
    check('Liste: Bereich gefiltert', zeilen(pg) == 1 and 'Catering Muster KG' in text(pg, '#akq-tabelle'))
    pg.select_option('#akq-bereich', '')

    # Neu anlegen
    pg.click('[data-akq-neu]'); pg.wait_for_selector('#dlg-akq-kontakt[open]')
    check('Neu anlegen: leeres Fenster, „nur in den Pool“ wählbar', pg.input_value('#aq-firma') == '' and pg.is_visible('#aq-pool-zeile') and text(pg, '#akq-kontakt-titel') == 'Neuer Kontakt')
    pg.fill('#aq-firma', 'Catering Muster'); pg.fill('#aq-plz', '24103'); pg.click('#aq-speichern'); pg.wait_for_selector('#akq-meldung.fehler')
    check('Neu anlegen: Hinweis, wenn es die Firma schon gibt – der Knopf legt sie auf Wunsch trotzdem an', 'gibt es schon in der Akquise' in text(pg, '#akq-meldung') and text(pg, '#aq-speichern') == 'Trotzdem anlegen', text(pg, '#akq-meldung'))
    pg.fill('#aq-firma', 'Weinlokal Beispiel')
    check('Neu anlegen: geänderte Firma nimmt den Hinweis zurück (der Server prüft neu)', text(pg, '#aq-speichern') == 'Speichern' and pg.is_hidden('#akq-meldung'))
    pg.select_option('#aq-bereich', 'Gastronomie'); pg.fill('#aq-plz', '55116'); pg.fill('#aq-ort', 'Mainz'); pg.fill('#aq-ansprechpartner', 'Frau Wein')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_neu_1280.png'))
    pg.click('#aq-speichern'); pg.wait_for_selector('#dlg-kunde[open] #akq-leiste')
    check('Neu angelegt: Kontakt öffnet sich, Ansprechpartner aus den Firmendaten', text(pg, '#kunde-titel') == 'Weinlokal Beispiel' and 'Frau Wein' in text(pg, '.crm-ku-ap'), text(pg, '.crm-ku-ap'))

    # Ins CRM übernehmen (zweiter Klick bestätigt)
    pg.dblclick('[data-akq-uebernehmen]')
    check('Übernehmen fragt nach: erster Klick ändert nur den Knopf, auch ein Doppelklick bestätigt nicht', text(pg, '[data-akq-uebernehmen]') == 'Jetzt ins CRM übernehmen?' and pg.locator('#akq-leiste').count() == 1)
    pg.click('[data-akq-uebernehmen]'); pg.wait_for_function("document.querySelector('#kunde-kicker').textContent.startsWith('Interessent')")
    check('Übernommen: Pop-up zeigt den Interessenten (Kategorie aus dem Bereich, Vertreter des Mitarbeiters), Leiste weg',
          pg.text_content('#kunde-kicker') == 'Interessent · Gastronomie' and 'Vertreter Vera Vertrieb' in text(pg, '#kunde-sub') and pg.locator('#akq-leiste').count() == 0, pg.text_content('#kunde-kicker'))
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    check('Übernommen: Kundenblatt nennt die Herkunft aus der Akquise', 'Herkunft' in text(pg, '.crm-ku-stamm') and 'Akquise · Von Hand angelegt' in text(pg, '.crm-ku-stamm'), text(pg, '.crm-ku-stamm'))
    schliessen(pg, (False, 'Weinlokal Beispiel'))
    check('Nach der Übernahme: nicht mehr in der Liste, „übernommen“ zählt 2', 'Weinlokal Beispiel' not in text(pg, '#akq-tabelle') and inhalt(pg, '.crm-akq-kpis .crm-wert:nth-child(5) b') == '2',
          (inhalt(pg, '.crm-akq-kpis'), text(pg, '#akq-tabelle')))
    pg.click('#crm-tabs [data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.click('[data-k-chip="alle"]')
    check('Kundenliste: der übernommene Kontakt steht als Interessent da', 'Weinlokal Beispiel' in text(pg, '#k-tabelle') and pg.locator('#k-tabelle tr:has-text("Weinlokal Beispiel") .crm-pille.info').count() == 1)
    pg.fill('#k-suche', 'kugel südamerika'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 1")
    check('Kundenliste: Suche findet Kunden über ihr Interesse', 'Grillhaus Muster GmbH' in text(pg, '#k-tabelle'), text(pg, '#k-tabelle'))
    pg.click('#k-tabelle [data-oeffnen]'); pg.wait_for_selector('#ku-interessen')
    check('Kunden-Pop-up eines Interessenten: Karte „Interessiert sich für“ mit den Daten aus der Akquise', 'Rind Südamerika Kugel' in text(pg, '#ku-interessen') and 'ca. 150 kg pro Woche' in text(pg, '#ku-interessen'))
    # nach dem Schließen zeichnet die Seite die Liste neu (close-Ereignis) – erst danach ins neue Suchfeld schreiben
    pg.evaluate("document.querySelector('#k-suche').dataset.alt = '1'")
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open && !document.querySelector('#k-suche').dataset.alt")
    pg.fill('#k-suche', 'steakhaus'); pg.wait_for_function("document.querySelector('#k-tabelle tbody').textContent.includes('Steakhaus Beispiel')")
    pg.click('#k-tabelle [data-oeffnen]'); pg.wait_for_selector('#ku-interessen'); pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    check('Kundenblatt eines übernommenen Interessenten: was vorher in der Akquise war, steht dabei', 'Vorher in der Akquise' in text(pg, '.crm-ku-stamm')
          and 'kein Interesse (fester Lieferant), zurück in den Pool' in text(pg, '.crm-ku-stamm'), text(pg, '.crm-ku-stamm'))
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")

    # Der Kontakt ist inzwischen weg (ein Kollege mit Master-Recht hat ihn zurück in den Pool gelegt): neu laden statt hängen bleiben
    pg.click('#crm-tabs [data-tab="akquise"]'); pg.wait_for_selector('#akq-tabelle')
    pg.click('#akq-tabelle tr:has-text("Catering Muster KG") [data-oeffnen]'); pg.wait_for_selector('#akq-leiste')
    assert M.call('crm_akquise_stand', {'id': CATERING, 'stand': 'pool'})[0] == 200
    pg.click('[data-akq-kein]'); pg.fill('#akq-grund', 'x'); pg.keyboard.press('Enter')
    pg.wait_for_function("!document.querySelector('#dlg-kunde').open && document.querySelector('#akq-tabelle') && !document.querySelector('#akq-tabelle').textContent.includes('Catering Muster KG')")
    check('Veralteter Kontakt: Pop-up zu, Liste und Pool neu vom Server (Pool 3)', zeilen(pg) == 2 and inhalt(pg, '.crm-akq-kpis .crm-wert:nth-child(1) b') == '3' and text(pg, '#crm-akq-zahl') == '1', inhalt(pg, '.crm-akq-kpis'))
    ctx.close()

    # Master: Team, Import einer Excel-Datei
    ctx, pg = anmelden('mara', 'Merk-Kennwort-31', '198.51.100.13')
    check('Master: Ansicht „Team“ und „Importieren“; eigene Liste leer mit Hinweis auf den Pool', pg.locator('[data-akq-ansicht="team"]').count() == 1 and pg.locator('[data-akq-import]').count() == 1
          and 'Noch kein Kontakt gezogen' in text(pg, '#akq-tabelle') and pg.is_hidden('#crm-akq-zahl'), text(pg, '#akq-tabelle'))
    pg.click('[data-akq-ansicht="team"]'); pg.click('[data-akq-spaeter]')
    pg.focus('[data-akq-pool-oeffnen]'); pg.keyboard.press('Enter'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.focus('#akq-pool-bereiche [data-akq-pb="Sonstige"]'); pg.keyboard.press('Enter'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    check('Pool-Fenster mit der Tastatur: der gewählte Bereich behält den Fokus', pg.evaluate("document.activeElement.dataset.akqPb") == 'Sonstige')
    pg.click('#dlg-akq-pool .crm-akq-fuss [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    check('Team: Kontakte aller mit dem Namen dessen, der gezogen hat', zeilen(pg) == 4 and 'Tom Tour' in text(pg, '#akq-tabelle tr:has-text("Fleischerei Beispiel")')
          and inhalt(pg, '.crm-akq-kpis .crm-wert:nth-child(2) span') == 'Team in der Akquise', text(pg, '#akq-tabelle'))
    pg.click('[data-akq-import]'); pg.wait_for_selector('#dlg-akq-import[open]')
    pg.click('#aq-import-knopf'); pg.wait_for_selector('#akq-import-meldung.fehler')
    check('Import ohne Datei: Hinweis im Fenster', 'Excel-Datei' in text(pg, '#akq-import-meldung'))
    pg.set_input_files('#aq-datei', XLSX_KUERZEL); pg.wait_for_function("document.querySelector('#aq-quelle').value === 'akquise-kuerzel'")
    pg.click('#aq-import-knopf'); pg.wait_for_selector('#aq-vorschau .crm-akq-vorschau li')
    erste = text(pg, '#aq-vorschau .crm-akq-vorschau li:first-child')
    check('Import liest auch eine Excel-Datei mit Kürzel vor jedem Element; Übersprungenes steht zuerst, mit dem Kunden und dem Grund',
          text(pg, '#aq-vorschau .crm-akq-zahlen') == '2 neu · übersprungen: 1 schon Kunde oder Interessent' and 'Erkannte Spalten: Firma, Straße, PLZ' in text(pg, '#aq-vorschau')
          and erste.startswith('Zeile 4 Musterfleischerei Nord GmbH') and erste.endswith('gleicht: Musterfleischerei Nord GmbH – gleicher Name'), (erste, text(pg, '#akq-import-meldung')))
    pg.fill('#aq-quelle', '')
    pg.set_input_files('#aq-datei', XLSX); pg.wait_for_function("document.querySelector('#aq-quelle').value === 'akquise-liste'")
    pg.fill('#aq-quelle', 'Rhein-Main 01/2027'); pg.click('#aq-import-knopf'); pg.wait_for_selector('#aq-vorschau .crm-akq-vorschau li')
    check('Import-Vorschau: 2 neu, 1 schon Kunde; Knopf nennt die Zahl', text(pg, '#aq-vorschau .crm-akq-zahlen') == '2 neu · übersprungen: 1 schon Kunde oder Interessent'
          and text(pg, '#aq-import-knopf') == '2 Kontakte übernehmen' and pg.locator('#aq-vorschau .crm-akq-vorschau li').count() == 3, text(pg, '#aq-vorschau'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_import_1280.png'))
    pg.fill('#aq-quelle', 'Rhein-Main 02/2027')
    check('Import: geänderter Name verwirft die Vorschau (erst wieder prüfen)', text(pg, '#aq-import-knopf') == 'Prüfen' and pg.locator('#aq-vorschau li').count() == 0)
    pg.click('#aq-import-knopf'); pg.wait_for_selector('#aq-vorschau .crm-akq-vorschau li')
    pg.click('#aq-import-knopf'); pg.wait_for_function("!document.querySelector('#dlg-akq-import').open")
    pg.wait_for_function("document.querySelector('.crm-akq-kpis .crm-wert:nth-child(1) b').textContent === '5'")
    neu = {x['firma']: x for x in dokument('crm-akquise')['liste'] if x['quelle'] == 'Rhein-Main 02/2027'}
    check('Import aus Excel: 2 Kontakte im Pool, PLZ aus der Zahlenzelle, Bereich aus der Spalte', set(neu) == {'Weinstube Muster', 'Hofladen Beispiel'} and neu['Weinstube Muster']['plz'] == '55116'
          and neu['Hofladen Beispiel']['bereich'] == 'Einzelhandel' and neu['Hofladen Beispiel']['hinweis'] == 'Regional', neu)
    ctx.close()

    # Ohne „Master-Cockpit“ (nur ansehen bzw. bearbeiten): kein Reiter „Akquise“, die alte Adresse #akquise öffnet „Kunden“
    for user, pw_, ip in (('leo', 'Leserin-Zugang-1', '198.51.100.14'), ('sina', 'Vertrieb-Zugang-55', '198.51.100.17')):
        ctx, pg = anmelden(user, pw_, ip, warte='#k-tabelle')
        check(f'Ohne Master ({user}): kein Reiter „Akquise“, #akquise öffnet „Kunden“', pg.is_hidden('#crm-tabs [data-tab="akquise"]')
              and pg.get_attribute('#crm-tabs [data-tab="kunden"]', 'aria-selected') == 'true' and pg.evaluate('location.hash') == '#kunden' and pg.locator('#akq-tabelle').count() == 0)
        ctx.close()

    # Dunkel
    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11', thema='dark')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_dunkel_1280.png'), full_page=True)
    pg.click('#akq-tabelle [data-oeffnen] >> nth=0'); pg.wait_for_selector('#akq-leiste')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_kontakt_dunkel_1280.png'))
    pg.click('#ku-interessen [data-interesse]'); pg.wait_for_selector('#dlg-interesse[open]')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_interesse_dunkel_1280.png'))
    ctx.close()

    # Handy (390 px)
    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11', breite=390)
    check('390 px: Reiter Akquise ohne seitliches Scrollen, Kontakte als Karten', breit(pg) and pg.evaluate("getComputedStyle(document.querySelector('#akq-tabelle thead')).display") == 'none')
    check('390 px: der gewählte Reiter steht ganz in der Leiste (nicht abgeschnitten)', pg.evaluate("""(() => { const l = document.querySelector('#crm-tabs').getBoundingClientRect(),
        a = document.querySelector('#crm-tabs [aria-selected="true"]').getBoundingClientRect(); return a.left >= l.left && a.right <= l.right; })()"""))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_390.png'), full_page=True)
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    check('390 px: Pool-Fenster ohne seitliches Scrollen', breit(pg, "document.querySelector('#dlg-akq-pool')"))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_390.png'))
    pg.click('#dlg-akq-pool .crm-akq-fuss [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    pg.click('#akq-tabelle [data-oeffnen] >> nth=0'); pg.wait_for_selector('#akq-leiste')
    check('390 px: Kontakt im Pop-up ohne seitliches Scrollen', breit(pg, "document.querySelector('#dlg-kunde')") and breit(pg, "document.querySelector('#kunde-inhalt')"))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_kontakt_390.png'))
    pg.locator('#ku-interessen').scroll_into_view_if_needed()
    pg.click('#ku-interessen [data-interesse]'); pg.wait_for_selector('#dlg-interesse[open]')
    check('390 px: Fenster „Interesse“ ohne seitliches Scrollen', breit(pg, "document.querySelector('#dlg-interesse')"))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_interesse_390.png'))
    ctx.close()

    # ── Pool pflegen (Inhaber 03.12.2026): Kontakte einer Zentrale zusammenfassen, Kontakte löschen – nur mit crm.master ──
    def im_pool(firma, plz, ort, tel='', **mehr):
        st_, d_ = M.call('crm_akquise_save', {'firma': firma, 'plz': plz, 'ort': ort, 'telefon': tel, 'bereich': 'Einzelhandel', 'pool': True, 'trotzdem': True, **mehr})
        assert st_ == 200, d_
        return next(x['id'] for x in dokument('crm-akquise')['liste'] if x['firma'] == firma and x['plz'] == plz and x['stand'] == 'pool')
    GERA, CHEM, DRES = (im_pool('EDEKA Simmel', '07545', 'Gera', strasse='Marktstr. 1', email='gera@simmel.example'),
                        im_pool('Edeka Simmel', '09224', 'Chemnitz', '0371 5550 2', hinweis='kauft beim Großmarkt'), im_pool('Simmel (EDEKA)', '01097', 'Dresden', '0351 5550 3'))
    # ein Kontakt, der schon in der Akquise war (Notiz und Kundenblatt), wieder im Pool
    st, d = V.call('crm_akquise_save', {'firma': 'Simmel Altkontakt', 'plz': '08393', 'ort': 'Meerane'})
    ALT = d['kontakt']['key']
    assert V.call('crm_aktivitaet', {'key': ALT, 'art': 'Telefonat', 'notiz': 'Zentrale entscheidet'})[0] == 200
    assert V.call('crm_kunde_save', {'key': ALT, 'felder': {'kontakte': [{'name': 'Herr Alt'}]}})[0] == 200
    assert V.call('crm_akquise_stand', {'id': ALT, 'stand': 'pool'})[0] == 200
    vor = dokument('crm-akquise')
    check('Pool pflegen nur mit crm.master: ohne 403 (zusammenfassen und löschen), nur ansehen 403, ohne Anmeldung 401',
          S.call('crm_akquise_zusammenfassen', {'ids': [GERA, CHEM], 'haupt': GERA})[0] == 403 and S.call('crm_akquise_loeschen', {'ids': [GERA]})[0] == 403
          and L.call('crm_akquise_loeschen', {'ids': [GERA]})[0] == 403 and N.call('crm_akquise_zusammenfassen', {'ids': [GERA, CHEM], 'haupt': GERA})[0] == 401)
    for name, b, code in (('nur ein Kontakt', {'ids': [GERA], 'haupt': GERA}, 422), ('zweimal derselbe', {'ids': [GERA, GERA], 'haupt': GERA}, 422),
                          ('Hauptkontakt nicht in der Auswahl', {'ids': [GERA, CHEM], 'haupt': DRES}, 422), ('keine Liste', {'ids': GERA, 'haupt': GERA}, 422),
                          ('mehr als 25', {'ids': [f'i{i}' for i in range(26)], 'haupt': 'i0'}, 422), ('unbekannter Kontakt', {'ids': [GERA, 'iunbekannt'], 'haupt': GERA}, 409),
                          ('gezogener Kontakt (nicht im Pool)', {'ids': [GERA, LAND], 'haupt': GERA}, 409),
                          ('Kontakt mit Vorgeschichte als Standort', {'ids': [GERA, ALT], 'haupt': GERA}, 422)):
        check(f'Zusammenfassen: {name} → {code}', M.call('crm_akquise_zusammenfassen', b)[0] == code)
    check('… dabei nichts geändert', dokument('crm-akquise') == vor)
    vor = M.call('crm_akquise')[1]['pool']
    st, d = M.call('crm_akquise_zusammenfassen', {'ids': [GERA, CHEM, DRES], 'haupt': GERA})
    zeile = next(x for x in dokument('crm-akquise')['liste'] if x['id'] == GERA)
    check('Zusammengefasst: ein Kontakt bleibt, die anderen sind seine Standorte (Firma, Anschrift, Telefon) und aus dem Pool heraus', st == 200 and d['zusammengefasst'] == 3
          and M.call('crm_akquise')[1]['pool'] == vor - 2 and [(x['firma'], x['plz'], x['ort'], x['telefon']) for x in zeile['standorte']]
          == [('Edeka Simmel', '09224', 'Chemnitz', '0371 5550 2'), ('Simmel (EDEKA)', '01097', 'Dresden', '0351 5550 3')] and zeile['standorte'][0]['hinweis'] == 'kauft beim Großmarkt'
          and not {CHEM, DRES} & {x['id'] for x in dokument('crm-akquise')['liste']}, (d, zeile.get('standorte')))
    z = pool(M, q='simmel edeka')['zeilen']
    check('Poolsuche: der Kontakt nennt die Zahl der Standorte und wird auch über Ort, PLZ und Telefon eines Standorts gefunden (er selbst hat keine Nummer)', [(x['id'], x['standorteZahl']) for x in z] == [(GERA, 2)]
          and [x['id'] for x in pool(M, q='chemnitz')['zeilen']] == [GERA] and GERA in [x['id'] for x in pool(M, plz='010')['zeilen']] and pool(M, q='simmel', plz='99')['zeilen'] == []
          and [x['id'] for x in pool(M, q='simmel', tel=True)['zeilen']] == [GERA], z)
    st, d = M.call('crm_akquise_save', {'firma': 'Edeka Simmel', 'plz': '09224', 'ort': 'Chemnitz', 'pool': True})
    check('Ein zusammengefasster Standort gilt weiter als bekannt (von Hand und beim Import): 409 „doppelt“', st == 409 and d['code'] == 'doppelt'
          and M.call('crm_akquise_import', {'grid': [['Firma', 'PLZ', 'Ort'], ['Simmel (EDEKA)', '01097', 'Dresden']], 'quelle': 'Probe'})[1]['zahlen']['vorhanden'] == 1, d)
    st, d = M.call('crm_akquise_zusammenfassen', {'ids': [ALT, GERA], 'haupt': ALT})
    alt = next(x for x in dokument('crm-akquise')['liste'] if x['id'] == ALT)
    check('Kontakt mit Vorgeschichte als Hauptkontakt: nimmt den anderen samt dessen Standorten auf, Notiz und Kundenblatt bleiben', st == 200
          and [x['ort'] for x in alt['standorte']] == ['Gera', 'Chemnitz', 'Dresden'] and alt['standorte'][0]['strasse'] == 'Marktstr. 1' and alt['standorte'][0]['email'] == 'gera@simmel.example'
          and 'standorte' not in alt['standorte'][0]
          and dokument('crm-kunden')['eintraege'][ALT]['kontakte'][0]['name'] == 'Herr Alt' and any(a_['key'] == ALT for a_ in dokument('crm-aktivitaeten')['liste']), alt.get('standorte'))
    st, d = V.call('crm_akquise_ziehen', {'ids': [ALT]})
    check('Gezogen: der Kontakt bringt seine Standorte mit', st == 200 and [x['ort'] for x in d['kontakte'][0]['akquise']['standorte']] == ['Gera', 'Chemnitz', 'Dresden'], d)
    # Löschen
    WEG1, WEG2 = im_pool('Loeschmich Eins', '10115', 'Berlin'), im_pool('Loeschmich Zwei', '10117', 'Berlin')
    st, d = V.call('crm_akquise_save', {'firma': 'Loeschmich Alt', 'plz': '10119', 'ort': 'Berlin'})
    WEG3 = d['kontakt']['key']
    assert V.call('crm_aktivitaet', {'key': WEG3, 'art': 'Telefonat', 'notiz': 'gibt es nicht mehr'})[0] == 200 and V.call('crm_akquise_stand', {'id': WEG3, 'stand': 'pool'})[0] == 200
    vor = M.call('crm_akquise')[1]['pool']
    vor_doc = dokument('crm-akquise')
    check('Löschen: leere Auswahl 422, unbekannt 409, gezogener Kontakt 409 – nichts geändert', M.call('crm_akquise_loeschen', {'ids': []})[0] == 422
          and M.call('crm_akquise_loeschen', {'ids': [WEG1, 'iunbekannt']})[0] == 409 and M.call('crm_akquise_loeschen', {'ids': [WEG1, ALT]})[0] == 409 and dokument('crm-akquise') == vor_doc)
    st, d = M.call('crm_akquise_loeschen', {'ids': [WEG1, WEG3]})
    check('Gelöscht: aus dem Pool heraus – mit Kundenblatt und Verlauf des Kontakts, der schon in der Akquise war; andere unberührt', st == 200 and d['geloescht'] == 2
          and M.call('crm_akquise')[1]['pool'] == vor - 2 and not {WEG1, WEG3} & {x['id'] for x in dokument('crm-akquise')['liste']} and WEG3 not in dokument('crm-kunden')['eintraege']
          and not any(a_['key'] == WEG3 for a_ in dokument('crm-aktivitaeten')['liste']) and any(a_['key'] == ALT for a_ in dokument('crm-aktivitaeten')['liste']), d)
    check('Stammdaten der Verwaltung weiter unverändert (E-1)', storage_raw('kunden') == kunden_vorher)

    # Oberfläche: Auswahl im Fenster „Aus dem Pool“
    MA, MB = im_pool('Markt Muster', '20095', 'Hamburg', '040 5550 71'), im_pool('Markt Muster Filiale', '22765', 'Hamburg', '040 5550 72')
    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11')
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.fill('#akq-pool-q', 'markt muster'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 2")
    pg.check(f'[data-akq-wahl="{MA}"]'); pg.check(f'[data-akq-wahl="{MB}"]')
    check('Mit Master: Auswahl zum Zuweisen, Ziehen und Pflegen – „Zuweisen“ erst mit gewähltem Verkäufer, „Alle auswählen“ erst mit „schon Kunde“',
          pg.is_visible('#akq-pool-pflege') and pg.is_visible('#akq-pool-kunde-zeile') and pg.is_hidden('#akq-pool-alle') and text(pg, '#akq-pool-ziehen') == '2 Kontakte ziehen'
          and text(pg, '#akq-pool-zuweisen') == '2 Kontakte zuweisen' and pg.is_disabled('#akq-pool-zuweisen'))
    pg.select_option('#akq-pool-vertreter', '12')
    check('… mit Verkäufer: „Zuweisen“ frei', pg.is_enabled('#akq-pool-zuweisen'))
    pg.click('#dlg-akq-pool .crm-akq-fuss [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    pg.click('[data-akq-spaeter]')   # ohne Termin steht der Kontakt unter „Später“ – zugeklappt, weil Dringenderes da ist (Landhotel: heute dran)
    pg.click(f'#akq-tabelle [data-oeffnen="{ALT}"]'); pg.wait_for_selector('#akq-leiste .crm-akq-standorte')
    pg.click('#akq-leiste .crm-akq-standorte summary')
    check('Gezogener Kontakt: „3 weitere Standorte“ in der Leiste, aufgeklappt mit Ort, Telefon und Hinweis', text(pg, '#akq-leiste .crm-akq-standorte summary') == '3 weitere Standorte'
          and '09224 Chemnitz' in text(pg, '#akq-leiste .crm-akq-standorte') and 'kauft beim Großmarkt' in text(pg, '#akq-leiste .crm-akq-standorte')
          and pg.get_attribute('#akq-leiste .crm-akq-standorte a[href^="tel:"]', 'href') == 'tel:037155502', text(pg, '#akq-leiste .crm-akq-standorte'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_standorte_1280.png'))
    ctx.close()

    # Master, 1280 px: zwei Kontakte zusammenfassen
    ctx, pg = anmelden('mara', 'Merk-Kennwort-31', '198.51.100.13')
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.fill('#akq-pool-q', 'markt muster'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 2")
    pg.check(f'[data-akq-wahl="{MA}"]'); pg.check(f'[data-akq-wahl="{MB}"]')
    wahl_ = pg.eval_on_selector_all('#akq-pool-haupt option', 'o => o.map((x) => [x.value, x.textContent])')
    check('Mit Master: zwei gewählt – „Zusammenfassen“ mit Auswahl des Kontakts, der bleibt, und „Löschen“', pg.is_visible('#akq-pool-zusammen') and pg.is_visible('#akq-pool-weg')
          and wahl_ == [[MA, 'Markt Muster · 20095 Hamburg'], [MB, 'Markt Muster Filiale · 22765 Hamburg']], wahl_)
    pg.select_option('#akq-pool-haupt', MB)
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_pflege_1280.png'))
    pg.click('#akq-pool-zusammen')
    check('Zusammenfassen fragt nach: erster Klick ändert nur den Knopf', text(pg, '#akq-pool-zusammen') == '2 Kontakte zu einem zusammenfassen?' and len(pool(M, q='markt muster')['zeilen']) == 2)
    pg.click('#akq-pool-zusammen'); pg.wait_for_function("document.querySelector('#crm-toast').textContent === '2 Kontakte zusammengefasst – es bleibt „Markt Muster Filiale“.'")
    pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    check('Zusammengefasst: eine Zeile mit „1 weiterer Standort“, Auswahl leer', '1 weiterer Standort' in text(pg, '#akq-pool-liste .crm-akq-pz') and 'Markt Muster Filiale' in text(pg, '#akq-pool-liste .crm-akq-pz')
          and pg.is_hidden('#akq-pool-pflege') and [x['id'] for x in pool(M, q='markt muster')['zeilen']] == [MB], text(pg, '#akq-pool-liste'))
    ctx.close()
    # nach der Übernahme ins CRM gilt ein Standort weiter als bekannt (er steht dann im Kundenblatt)
    assert V.call('crm_akquise_uebernehmen', {'id': ALT})[0] == 200
    st, d = M.call('crm_akquise_save', {'firma': 'Simmel (EDEKA)', 'plz': '01097', 'ort': 'Dresden', 'pool': True})
    check('Standort eines übernommenen Kontakts: im Kundenblatt, weiter als bekannt erkannt (409 „doppelt“, Import „schon Kunde“)', st == 409 and d['code'] == 'doppelt'
          and [x['ort'] for x in next(k for k in V.call('crm_start')[1]['kunden'] if k['key'] == ALT)['herkunft']['standorte']] == ['Gera', 'Chemnitz', 'Dresden']
          and M.call('crm_akquise_import', {'grid': [['Firma', 'PLZ', 'Ort'], ['Edeka Simmel', '09224', 'Chemnitz']], 'quelle': 'Probe'})[1]['zahlen']['kunde'] == 1, d)

    # ── „Schon Kunde“ (Inhaber 03.12.2026): Kunden und Interessenten kommen nicht in den Pool – erkannt auch an Telefon, E-Mail,
    #    ähnlichem Namen und Anschrift; was schon im Pool ist, findet (und löscht) der Master ──
    KUNDE = 'Musterfleischerei Nord GmbH'   # Kunde der Verwaltung: Musterstr. 10, 20095 Hamburg, 040 1234567
    assert M.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'kontakte': [{'name': 'Frau Einkauf', 'email': 'Einkauf@muster.example', 'telefon2': '0171 5550 9'},
                                                                                   {'name': 'Zentrale', 'telefon': '12345'}]}})[0] == 200
    st, d = V.call('crm_interessent_save', {'firma': 'Hofladen Beispiel e.K.', 'plz': '24103', 'ort': 'Kiel', 'telefon': '0431 5550 44', 'vertreter': '11'})
    assert st == 200, d
    im_pool('Müllerei Probe', '10115', 'Berlin')
    HOF, VERDECKT = 'Hofladen Beispiel e.K.', 'Kunde der Verwaltung, nicht im CRM'
    reihen = [(['Nordmusterei', '', '22765', 'Hamburg', '+49 40 1234567', ''], 'kunde', KUNDE, 'gleiche Telefonnummer'),                # anders geschrieben
              (['Ganz Anders KG', '', '24103', 'Kiel', '', 'einkauf@MUSTER.example'], 'kunde', KUNDE, 'gleiche E-Mail-Adresse'),       # Ansprechpartner im Kundenblatt
              (['Mobil Imbiss', '', '24103', 'Kiel', '0171/55509', ''], 'kunde', KUNDE, 'gleiche Telefonnummer'),                       # Telefon 2 eines Ansprechpartners
              (['Kurzwahl Imbiss', '', '24103', 'Kiel', '12345', ''], 'neu', None, None),                                               # unter 6 Ziffern zählt eine Nummer nicht
              (['Wiener Imbiss', '', '24103', 'Kiel', '+43 40 1234567', ''], 'neu', None, None),                                        # andere Landesvorwahl
              (['Musterfleischerei Nord', '', '', '', '', ''], 'neu', None, None),                                                      # gleicher Name ohne PLZ und Ort genügt nicht
              (['Musterfleischerei Nord', '', '', 'Hamburg', '', ''], 'kunde', KUNDE, 'gleicher Name'),                                 # Liste ohne PLZ, gleicher Ort
              (['Musterfleischerei Nord Filiale Altona', '', '20095', 'Hamburg', '', ''], 'kunde', KUNDE, 'ähnlicher Name, gleiche PLZ'),  # alle Wörter des Kunden im Namen
              (['Nord Imbiss', 'Musterstraße 10', '20095', 'Hamburg', '', ''], 'kunde', KUNDE, 'gleiche Anschrift'),                    # … und ein gemeinsames Wort
              (['Kiosk Sued', 'Musterstraße 10', '20095', 'Hamburg', '', ''], 'neu', None, None),                                       # gleiche Anschrift, anderer Name
              (['Musterfleischerei Nord Altona', 'Musterstr. 10a', '20095', 'Hamburg', '', ''], 'kunde', KUNDE, 'ähnlicher Name, gleiche PLZ'),  # „10a“ ist dieselbe Straße
              (['Nordmusterei', '', '22765', 'Hamburg', '', ''], 'doppelt', 'Zeile 2: Nordmusterei', 'gleicher Name'),                   # die erste Zeile war ein Kunde: bleibt draußen
              (['Nord', '', '20095', 'Hamburg', '', ''], 'neu', None, None),                                                            # ein gemeinsames Wort allein
              (['Stadtteil Treff', '', '22765', 'Hamburg', '0431 555044', ''], 'kunde', HOF, 'gleiche Telefonnummer'),                  # Interessent des CRM
              (['Beispiel e.K.', '', '24103', 'Kiel', '', ''], 'neu', None, None),                                                      # „e.K.“ zählt nicht als gemeinsame Wörter
              (['Muellerei Probe', '', '10115', 'Berlin', '', ''], 'vorhanden', 'Müllerei Probe', 'gleicher Name'),                                            # Umlaut ausgeschrieben: schon in der Akquise
              (['Privat Anders', '', '24103', 'Kiel', '0171 5550 77', 'privat@muster.example'], 'neu', None, None),                     # Mitarbeiter (Gruppe 201): Telefon und E-Mail verraten nichts
              (['Mitarbeiter Muster', '', '22765', 'Hamburg', '', ''], 'kunde', VERDECKT, 'gleicher Name')]                              # … am Namen erkannt, aber nicht genannt
    vor_doc = dokument('crm-akquise')
    st, d = M.call('crm_akquise_import', {'grid': [['Firma', 'Straße', 'PLZ', 'Ort', 'Telefon', 'E-Mail']] + [r[0] for r in reihen], 'quelle': 'Probe Kunden'})
    woran = [(z['art'], z.get('gleich', {}).get('firma'), z.get('gleich', {}).get('grund')) for z in d['zeilen']]
    check('Import erkennt Kunden und Interessenten auch an Telefon, E-Mail, ähnlichem Namen und Anschrift (mit Gegenproben) – und nennt in der Vorschau den Kunden',
          st == 200 and woran == [r[1:] for r in reihen] and d['zahlen'] == {'neu': 7, 'doppelt': 1, 'vorhanden': 1, 'kunde': 9, 'fehler': 0} and dokument('crm-akquise') == vor_doc,
          [x for x in zip(woran, reihen) if x[0] != x[1][1:]] or d)
    st, d = V.call('crm_akquise_save', {'firma': 'Nordmusterei', 'plz': '22765', 'ort': 'Hamburg', 'telefon': '040-1234567'})
    check('Neu anlegen: gleiche Telefonnummer wie ein Kunde → 409 „doppelt“ mit Kunde und Grund; „trotzdem“ legt an', st == 409 and d['code'] == 'doppelt'
          and KUNDE in d['error'] and 'gleiche Telefonnummer' in d['error'] and dokument('crm-akquise') == vor_doc, d)

    # ── Dublettenprüfung beim Import (Inhaber 03.12.2026): gegen die Akquise und innerhalb der Datei – wie bei Kunden, aber gleiche
    #    Telefonnummer oder E-Mail nur bei gleicher PLZ (Filialen mit Zentralnummer bleiben einzeln); Bereiche werden toleranter erkannt ──
    DKOPF = ['Firma', 'Straße', 'PLZ', 'Ort', 'Telefon', 'E-Mail', 'Bereich']
    dubl = [(['Grillhaus Probe', 'Hafenstr. 1', '18055', 'Rostock', '0381 5550 10', 'info@grill.example', 'Eventcatering; Gastronomie'], 'neu', None, None),
            (['Grill Haus Probe GmbH', '', '18055', 'Rostock', '', '', ''], 'doppelt', 'Zeile 2: Grillhaus Probe', 'gleicher Name'),
            (['Ganz anderer Name', '', '18055', 'Rostock', '+49 381 555010', '', ''], 'doppelt', 'Zeile 2: Grillhaus Probe', 'gleiche Telefonnummer'),
            (['Filiale Stralsund', '', '18435', 'Stralsund', '0381 5550 10', 'info@grill.example', 'Metzgerei'], 'neu', None, None),   # gleiche Nummer, andere PLZ: bleibt
            (['Grillhaus Probe Hafen', 'Hafenstraße 1', '18055', 'Rostock', '', '', ''], 'doppelt', 'Zeile 2: Grillhaus Probe', 'ähnlicher Name, gleiche PLZ'),
            (['Grillhaus Probe Mitte', 'Lange Str. 7', '18055', 'Rostock', '', '', 'Raumfahrt'], 'neu', None, None),                  # ähnlicher Name, aber andere Straße: bleibt
            (['Mail Doppel', '', '18055', 'Rostock', '', 'INFO@grill.example', ''], 'doppelt', 'Zeile 2: Grillhaus Probe', 'gleiche E-Mail-Adresse'),
            (['Hafen Imbiss Probe', 'Hafenstr. 1', '18055', 'Rostock', '', '', ''], 'doppelt', 'Zeile 2: Grillhaus Probe', 'gleiche Anschrift'),
            (['Kette Nord', '', '', 'Rostock', '0381 5550 77', 'kette@beispiel.example', 'Gastro-Großhandel'], 'neu', None, None),
            (['Kette Sued', '', 'k. A.', 'Wismar', '0381 5550 77', 'kette@beispiel.example', ''], 'neu', None, None),               # gleiche Nummer ohne PLZ: bleibt
            (['GmbH', '', '18055', 'Rostock', '', '', ''], 'fehler', None, None),                                                    # nur eine Rechtsform
            (['', '', '18055', 'Rostock', '', '', ''], 'fehler', None, None)]
    DIMP = {'grid': [DKOPF] + [r[0] for r in dubl], 'quelle': 'Probe Dubletten', 'bereich': 'Großhandel'}
    vor_doc = dokument('crm-akquise')
    st, d = M.call('crm_akquise_import', DIMP)
    woran = [(z['art'], z.get('gleich', {}).get('firma'), z.get('gleich', {}).get('grund')) for z in d['zeilen']]
    check('Dubletten in der Datei: gleicher Name, Telefon, E-Mail (bei gleicher PLZ), ähnlicher Name, Anschrift – die Vorschau nennt Zeile und Grund; Filiale und andere Straße bleiben',
          st == 200 and woran == [r[1:] for r in dubl] and d['zahlen'] == {'neu': 5, 'doppelt': 5, 'vorhanden': 0, 'kunde': 0, 'fehler': 2} and dokument('crm-akquise') == vor_doc,
          [x for x in zip(woran, dubl) if x[0] != x[1][1:]] or d)
    st, d = M.call('crm_akquise_import', {**DIMP, 'uebernehmen': True})
    neu_ = {x['firma']: x['bereich'] for x in dokument('crm-akquise')['liste'] if x.get('quelle') == 'Probe Dubletten'}
    check('Übernommen: nur die fünf neuen; Bereich aus der Angabe („Eventcatering; Gastronomie“ → Catering, „Metzgerei“ → Fleischerei, „Gastro-Großhandel“ → Großhandel), Unbekanntes bekommt den gewählten',
          st == 200 and d['uebernommen'] is True and neu_ == {'Grillhaus Probe': 'Catering', 'Filiale Stralsund': 'Fleischerei', 'Grillhaus Probe Mitte': 'Großhandel', 'Kette Nord': 'Großhandel', 'Kette Sued': 'Großhandel'}, neu_)
    st, d = M.call('crm_akquise_import', DIMP)
    check('Zweiter Import derselben Liste: alles schon in der Akquise – auch die Zeilen, die nur per Telefon, E-Mail oder Anschrift gleich waren',
          st == 200 and d['zahlen'] == {'neu': 0, 'doppelt': 0, 'vorhanden': 10, 'kunde': 0, 'fehler': 2}
          and all(z['gleich']['firma'] in neu_ for z in d['zeilen'] if z['art'] == 'vorhanden'), d)
    st, d = M.call('crm_akquise_import', {'grid': [DKOPF, ['Filiale Greifswald', '', '17489', 'Greifswald', '0381 5550 10', 'info@grill.example', 'Hotel und Restaurant'],
                                                   ['Kette Nord', '', '', 'Wismar', '', '', '']], 'quelle': 'Probe Filiale'})
    check('Gegen die Akquise wie in der Datei: gleiche Nummer und E-Mail, aber andere PLZ → neu; gleicher Name ohne PLZ in einem anderen Ort → neu',
          st == 200 and d['zahlen']['neu'] == 2 and not any('gleich' in z for z in d['zeilen']), d)
    st, d = V.call('crm_akquise_save', {'firma': 'Ganz anderer Name', 'plz': '18055', 'ort': 'Rostock', 'telefon': '0381 555010'})
    check('Neu anlegen: gleicht einem Kontakt der Akquise → 409 mit dem Grund, ohne dessen Namen (er kann einem Kollegen gehören)', st == 409 and d['code'] == 'doppelt'
          and 'in der Akquise (gleiche Telefonnummer)' in d['error'] and 'Grillhaus' not in d['error'], d)
    lang = [[f'Kappe {i}', '', str(30000 + i), 'Hannover', '', '', ''] for i in range(40)]
    st, d = M.call('crm_akquise_import', {'grid': [DKOPF] + lang + lang[:35], 'quelle': 'Probe lang'})
    arten = [z['art'] for z in d['zeilen']]
    check('Vorschau einer langen Liste: alle übersprungenen Zeilen (auch hinter Zeile 30) und die ersten 30 neuen', st == 200 and d['zahlen']['neu'] == 40 and d['zahlen']['doppelt'] == 35
          and arten.count('neu') == 30 and arten.count('doppelt') == 35 and d['zeilen'][-1]['gleich'] == {'firma': 'Zeile 36: Kappe 34', 'grund': 'gleicher Name'}, (d['zahlen'], len(arten)))
    KA, KB = im_pool('Nordmusterei', '22765', 'Hamburg', '+49 40 1234567'), im_pool('Musterfleischerei Nord Filiale Altona', '20095', 'Hamburg')
    d = pool(M, kunde=True)
    check('Pool „schon Kunde“: nur mit crm.master (sonst 403); nur die Kontakte, die schon Kunde sind, mit Kunde und Grund – ohne den Filter nennt der Pool keine Kunden',
          S.call('crm_akquise_pool', {'kunde': True})[0] == 403 and L.call('crm_akquise_pool', {'kunde': True})[0] == 403
          and {z['id']: z['kunde'] for z in d['zeilen']} == {KA: {'firma': KUNDE, 'grund': 'gleiche Telefonnummer'}, KB: {'firma': KUNDE, 'grund': 'ähnlicher Name, gleiche PLZ'}}
          and d['treffer'] == 2 and d['pool'] > 2 and len(pool(M)['zeilen']) > 2 and all('kunde' not in z for z in pool(M)['zeilen']) and pool(M, kunde=True, q='altona')['treffer'] == 1, d)
    ctx, pg = anmelden('mara', 'Merk-Kennwort-31', '198.51.100.13')
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    check('Mit Master: Filter „schon Kunde“ im Fenster, „Alle auswählen“ erst mit dem Filter', pg.is_visible('#akq-pool-kunde-zeile') and pg.is_hidden('#akq-pool-alle'))
    pg.check('#akq-pool-kunde'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 2")
    pg.click('#akq-pool-alle')
    check('„schon Kunde“: Zeilen nennen Kunde und Grund; „Alle auswählen“ wählt beide – „Löschen“ steht bereit',
          text(pg, f'#akq-pool-liste .crm-akq-pz:has([data-akq-wahl="{KA}"]) .neben') == f'Schon Kunde: {KUNDE} (gleiche Telefonnummer)'
          and pg.is_checked(f'[data-akq-wahl="{KA}"]') and pg.is_checked(f'[data-akq-wahl="{KB}"]') and pg.is_visible('#akq-pool-weg') and text(pg, '#akq-pool-ziehen') == '2 Kontakte ziehen',
          text(pg, '#akq-pool-liste'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_kunde_1280.png'))
    ctx.close()

    # Master, 390 px: einen Kontakt löschen
    ctx, pg = anmelden('mara', 'Merk-Kennwort-31', '198.51.100.13', breite=390)
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.fill('#akq-pool-q', 'loeschmich'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    pg.check(f'[data-akq-wahl="{WEG2}"]')
    check('390 px: ein Kontakt gewählt – nur „Löschen“ (kein „Zusammenfassen“), Fenster ohne seitliches Scrollen', pg.is_visible('#akq-pool-weg') and pg.is_hidden('#akq-pool-zusammen')
          and pg.is_hidden('#akq-pool-haupt-zeile') and breit(pg, "document.querySelector('#dlg-akq-pool')"))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_pflege_390.png'))
    pg.dblclick('#akq-pool-weg')
    check('Löschen fragt nach: erster Klick ändert nur den Knopf, auch ein Doppelklick bestätigt nicht', text(pg, '#akq-pool-weg') == '1 Kontakt endgültig löschen?' and WEG2 in [x['id'] for x in dokument('crm-akquise')['liste']])
    pg.click('#akq-pool-weg'); pg.wait_for_function("document.querySelector('#crm-toast').textContent === '1 Kontakt aus dem Pool gelöscht.'")
    pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 0")
    check('Gelöscht: Kontakt weg, Auswahl leer', WEG2 not in [x['id'] for x in dokument('crm-akquise')['liste']] and pg.is_hidden('#akq-pool-pflege') and text(pg, '#akq-pool-ziehen') == 'Ziehen')
    # … und die Kontakte, die schon Kunde sind, in einem Zug aus dem Pool nehmen
    pg.fill('#akq-pool-q', ''); pg.check('#akq-pool-kunde'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 2")
    check('390 px: „schon Kunde“ ohne seitliches Scrollen', breit(pg, "document.querySelector('#dlg-akq-pool')"))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_pool_kunde_390.png'))
    pg.click('#akq-pool-alle'); pg.click('#akq-pool-weg'); pg.click('#akq-pool-weg')
    pg.wait_for_function("document.querySelector('#crm-toast').textContent === '2 Kontakte aus dem Pool gelöscht.'")
    pg.wait_for_function("document.querySelector('#akq-pool-liste .crm-leer')?.textContent === 'Kein Kontakt im Pool ist schon Kunde oder Interessent.'")
    check('Aufgeräumt: kein Kontakt im Pool ist mehr Kunde – die übrigen sind noch da', not {KA, KB} & {x['id'] for x in dokument('crm-akquise')['liste']}
          and pool(M, kunde=True)['treffer'] == 0 and pool(M)['pool'] > 0 and pg.is_hidden('#akq-pool-alle'))
    # Import am Handy: die Liste von oben noch einmal – alles übersprungen, je Zeile steht, wem sie gleicht
    pg.click('#dlg-akq-pool .crm-akq-fuss [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    pg.click('[data-akq-import]'); pg.wait_for_selector('#dlg-akq-import[open]')
    pg.set_input_files('#aq-datei', XLSX_KUERZEL); pg.wait_for_function("document.querySelector('#aq-quelle').value === 'akquise-kuerzel'")
    pg.click('#aq-import-knopf'); pg.wait_for_selector('#aq-vorschau .crm-akq-vorschau li')
    gleicht = pg.eval_on_selector_all('#aq-vorschau .crm-akq-vorschau small', 'e => e.map((x) => x.textContent)')
    check('390 px: Vorschau nennt je übersprungener Zeile den gleichen Eintrag und den Grund – lesbar, ohne seitliches Scrollen; nichts zu übernehmen',
          sorted(gleicht) == ['gleicht: Hofladen Beispiel – gleiche E-Mail-Adresse', 'gleicht: Musterfleischerei Nord GmbH – gleicher Name', 'gleicht: Weinstube Muster – gleiche Telefonnummer']
          and all(pg.locator('#aq-vorschau .crm-akq-vorschau small').nth(i).is_visible() for i in range(3)) and text(pg, '#aq-import-knopf') == 'Nichts zu übernehmen'
          and pg.is_disabled('#aq-import-knopf') and breit(pg, "document.querySelector('#dlg-akq-import')"), gleicht)
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_import_390.png'))
    ctx.close()

    # ── An Verkäufer geben (Inhaber 04.12.2026): die Geschäftsführung gibt Kontakte aus dem Pool oder der Akquise an einen
    #    Verkäufer – sie werden sofort Interessenten seines Vertreters, mit Wiedervorlage heute („Heute dran“ im Cockpit) ──
    Z1, Z2, Z3 = (im_pool(f'Zuweis Probe {i}', f'4400{i}', 'Dortmund', f'0231 5550 {i}0') for i in (1, 2, 3))
    st, d = V.call('crm_akquise_save', {'firma': 'Zuweis Gezogen', 'plz': '44010', 'ort': 'Dortmund'})
    ZG = d['kontakt']['key']
    assert V.call('crm_aktivitaet', {'key': ZG, 'art': 'Telefonat', 'notiz': 'Rückruf vereinbart', 'naechster': 'Preise schicken', 'faellig': MORGEN})[0] == 200
    for name, b, code in (('leere Auswahl', {'ids': [], 'vertreter': '12'}, 422), ('keine Liste', {'ids': Z1, 'vertreter': '12'}, 422),
                          ('mehr als 25', {'ids': [f'i{i}' for i in range(26)], 'vertreter': '12'}, 422), ('ohne Verkäufer', {'ids': [Z1]}, 422),
                          ('unbekannter Verkäufer', {'ids': [Z1], 'vertreter': '99'}, 422), ('unbekannter Kontakt', {'ids': [Z1, 'iunbekannt'], 'vertreter': '12'}, 409)):
        check(f'Zuweisen: {name} → {code}', M.call('crm_akquise_zuweisen', b)[0] == code)
    check('Zuweisen: ohne Anmeldung 401, ohne Master 403 – nichts geändert', N.call('crm_akquise_zuweisen', {'ids': [Z1], 'vertreter': '12'})[0] == 401
          and S.call('crm_akquise_zuweisen', {'ids': [Z1], 'vertreter': '12'})[0] == 403 and Z1 in [x['id'] for x in dokument('crm-akquise')['liste'] if x['stand'] == 'pool']
          and Z1 not in [x['id'] for x in dokument('crm-interessenten')['liste']])
    pool_vor = M.call('crm_akquise')[1]['pool']
    st, d = M.call('crm_akquise_zuweisen', {'ids': [Z1, Z2, ZG], 'vertreter': '12'})
    nz = {x['key']: x for x in d.get('kunden', [])}
    check('Zugewiesen: drei Interessenten von Tom (12) mit gleichem Schlüssel, Bereich als Kategorie, nicht mehr in der Akquise (Pool 2 weniger)', st == 200 and set(nz) == {Z1, Z2, ZG}
          and all(x['art'] == 'interessent' and x['vertreter'] == '12' and x['crm']['status'] == 'Interessent' for x in nz.values()) and nz[Z1]['crm']['segment'] == 'Einzelhandel'
          and M.call('crm_akquise')[1]['pool'] == pool_vor - 2 and not {Z1, Z2, ZG} & {x['id'] for x in dokument('crm-akquise')['liste']}, d)
    check('Zugewiesen: Wiedervorlage heute mit „Erstkontakt (Akquise)“ – eine vorhandene Wiedervorlage mit ihrem Schritt bleibt',
          nz[Z1]['crm']['wiedervorlage'] == HEUTE.isoformat() and nz[Z1]['crm']['naechsterSchritt'] == 'Erstkontakt (Akquise)'
          and nz[ZG]['crm']['wiedervorlage'] == MORGEN and nz[ZG]['crm']['naechsterSchritt'] == 'Preise schicken', (nz[Z1]['crm'], nz[ZG]['crm']))
    kb = dokument('crm-kunden')['eintraege']
    check('Zugewiesen: Herkunft nennt, wer wann gegeben hat; im Kundenblatt an wen und von wem (Schlüssel des Mitarbeiters)',
          nz[Z1]['herkunft']['zugewiesen'] == {'von': 'Mara Master', 'am': HEUTE.isoformat()} and nz[Z1]['herkunft']['quelle'] == 'Von Hand angelegt'
          and kb[Z1]['akquise']['zugewiesen']['an'] == '12' and kb[Z1]['akquise']['zugewiesen']['vonId'] == ids['mara'], (nz[Z1]['herkunft'], kb[Z1].get('akquise')))
    check('Zugewiesen aus der Akquise (von Vera gezogen): Verlauf bleibt, Vertreter ist der gewählte, gezogen hat weiter Vera', nz[ZG]['vertreter'] == '12'
          and len(M.call('crm_verlauf&key=' + ZG)[1]['aktivitaeten']) == 1 and kb[ZG]['akquise']['vonId'] == ids['vera'])
    st, d = M.call('crm_akquise_zuweisen', {'ids': [Z1], 'vertreter': '11'})
    check('Zuweisen zweimal: 409, ein Interessent je Kontakt, Vertreter bleibt', st == 409 and [x['vertreter'] for x in dokument('crm-interessenten')['liste'] if x['id'] == Z1] == ['12'])
    # Knopf „Interessent“ der Kundenliste: ohne Master direkt ins CRM (crm_akquise_save mit „crm“)
    st, d = S.call('crm_akquise_save', {'crm': True, 'firma': 'Feinkost Neu Probe', 'plz': '44135', 'ort': 'Dortmund', 'vertreter': '12', 'website': 'feinkost-neu.example', 'hinweis': 'Messe'})
    ki = d.get('kunde') or {}
    check('Knopf „Interessent“ ohne Master: Interessent beim gewählten Vertreter, Website im Kundenblatt, ohne Wiedervorlage, nicht zugewiesen, nicht in der Akquise', st == 200
          and ki['art'] == 'interessent' and ki['vertreter'] == '12' and ki['crm']['website'] == 'feinkost-neu.example' and ki['crm']['wiedervorlage'] == ''
          and ki['herkunft']['zugewiesen'] is None and ki['key'] not in [x['id'] for x in dokument('crm-akquise')['liste']], d)
    check('… dieselbe Firma noch einmal → 409 „doppelt“, „trotzdem“ legt an; nur ansehen 403; unbekannter Vertreter 422',
          S.call('crm_akquise_save', {'crm': True, 'firma': 'Feinkost Neu Probe', 'plz': '44135', 'ort': 'Dortmund'})[0] == 409
          and S.call('crm_akquise_save', {'crm': True, 'firma': 'Feinkost Neu Probe', 'plz': '44135', 'ort': 'Dortmund', 'trotzdem': True})[0] == 200
          and L.call('crm_akquise_save', {'crm': True, 'firma': 'Andere Probe', 'plz': '44135'})[0] == 403
          and S.call('crm_akquise_save', {'crm': True, 'firma': 'Andere Probe', 'plz': '44135', 'vertreter': '99'})[0] == 422)
    check('… „crm“ zusammen mit „in den Pool“ oder an einem bestehenden Kontakt braucht Master (403)', S.call('crm_akquise_save', {'crm': True, 'pool': True, 'firma': 'Andere Probe'})[0] == 403
          and S.call('crm_akquise_save', {'crm': True, 'id': Z3, 'firma': 'Andere Probe'})[0] == 403)

    # Oberfläche: im Pool-Fenster zwei Kontakte an Vera, einen gezogenen aus der Leiste an Tom
    Z4, Z5 = im_pool('Zuweis Probe 4', '44004', 'Dortmund', '0231 5550 40'), im_pool('Zuweis Probe 5', '44005', 'Dortmund', '0231 5550 50')
    ctx, pg = anmelden('mara', 'Merk-Kennwort-31', '198.51.100.13')
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.fill('#akq-pool-q', 'zuweis probe'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 3")
    pg.check(f'[data-akq-wahl="{Z4}"]'); pg.check(f'[data-akq-wahl="{Z5}"]')
    check('Pool-Fenster: „2 Kontakte zuweisen“ erst mit Verkäufer', pg.is_disabled('#akq-pool-zuweisen') and text(pg, '#akq-pool-zuweisen') == '2 Kontakte zuweisen')
    pg.select_option('#akq-pool-vertreter', '11')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_zuweisen_1280.png'))
    pg.click('#akq-pool-zuweisen'); pg.wait_for_function("!document.querySelector('#dlg-akq-pool').open")
    pg.wait_for_function("document.querySelector('#crm-toast').textContent.includes('2 Kontakte an Vera Vertrieb gegeben')")
    check('Zugewiesen über das Fenster: beide Interessenten von Vera', sorted(x['vertreter'] for x in dokument('crm-interessenten')['liste'] if x['id'] in (Z4, Z5)) == ['11', '11'])
    pg.click('[data-akq-pool-oeffnen]'); pg.wait_for_selector('#akq-pool-liste .crm-akq-pz')
    pg.fill('#akq-pool-q', 'zuweis probe'); pg.wait_for_function("document.querySelectorAll('#akq-pool-liste .crm-akq-pz').length === 1")
    pg.click(f'[data-akq-zieh="{Z3}"]'); pg.wait_for_selector('#dlg-kunde[open] #akq-leiste [data-akq-an]')
    pg.select_option('#akq-an', '12'); pg.click('[data-akq-an]')
    pg.wait_for_function("document.querySelector('#kunde-kicker').textContent.startsWith('Interessent') && !document.querySelector('#akq-leiste')")
    check('Aus der Leiste gegeben: Pop-up zeigt den Interessenten von Tom', 'Vertreter Tom Tour' in text(pg, '#kunde-sub') and 'an Tom Tour gegeben' in pg.text_content('#crm-toast'), text(pg, '#kunde-sub'))
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    check('Kundenblatt: Herkunft „Akquise · … · zugewiesen von Mara Master am …“', 'zugewiesen von Mara Master am ' in text(pg, '.crm-ku-stamm'), text(pg, '.crm-ku-stamm'))
    ctx.close()

    # Cockpit des Verkäufers: „Akquise“ unter „Heute dran“, Bestellpausen als eigene, zugeklappte Gruppe (Signal eingesetzt –
    # die Regel der Bestellpause prüft test_crm.py mit Umsatzdaten)
    def mit_pause(route):
        r = route.fetch(); d_ = r.json()
        d_['signale'] = [{'art': 'pause', 'key': 'kaaa111111111', 'pause': 35, 'abstand': 7, 'letzter': '2026-10-30', 'vertreter': '11'}]
        route.fulfill(response=r, body=json.dumps(d_))
    for breite, thema in ((1280, 'light'), (390, 'dark')):
        ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11', breite=breite, thema=thema)
        pg.route('**/api/?action=crm_cockpit*', mit_pause)
        pg.goto('about:blank'); pg.goto(B + '/module/crm/#cockpit'); pg.wait_for_selector('#tab-cockpit .crm-ck-heute')
        hk = pg.locator('#tab-cockpit .crm-ck-heute')
        z4 = hk.locator('> ul > li').filter(has_text='Zuweis Probe 4')
        check(f'{breite} px Cockpit (Vera): zugewiesene Kontakte unter „Heute dran“ mit „Akquise“, „Erstkontakt (Akquise) · zugewiesen von Mara Master“, heute',
              z4.count() == 1 and z4.locator('.crm-ck-art').inner_text().upper() == 'AKQUISE' and 'Erstkontakt (Akquise) · zugewiesen von Mara Master' in z4.inner_text()
              and 'heute' in z4.inner_text() and hk.locator('> ul > li').filter(has_text='Zuweis Probe 5').count() == 1, hk.inner_text())
        n_li, pille_ = hk.locator('> ul > li').count(), int(hk.locator('h3 .crm-pille').inner_text())
        check(f'{breite} px Cockpit: Bestellpause nicht in der offenen Liste, sondern als Gruppe „Bestellpausen 1“ – zugeklappt; Zahl oben ohne Pausen',
              'BESTELLPAUSE' not in [x.upper() for x in hk.locator('> ul .crm-ck-art').all_inner_texts()] and hk.locator('details.crm-ck-pausen:not([open])').count() == 1
              and hk.locator('.crm-ck-pausen summary .crm-pille').inner_text() == '1' and pg.is_hidden('.crm-ck-pausen li') and (pille_ == n_li or (n_li == 10 and pille_ > 10)),
              (hk.inner_text(), n_li, pille_))
        pg.screenshot(path=os.path.join(SH, f'crm_cockpit_akquise_{breite}.png'), full_page=True)
        hk.locator('.crm-ck-pausen > summary').click(); pg.wait_for_selector('.crm-ck-pausen li', state='visible')
        check(f'{breite} px Cockpit: aufgeklappt mit Kunde und „seit 35 Tagen nichts“', 'Musterfleischerei Nord GmbH' in hk.locator('.crm-ck-pausen').inner_text()
              and 'seit 35 Tagen nichts' in hk.locator('.crm-ck-pausen').inner_text(), hk.locator('.crm-ck-pausen').inner_text())
        z4.locator('[data-oeffnen]').click(); pg.wait_for_selector('#dlg-kunde[open]')
        pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
        check(f'{breite} px Cockpit: Gruppe bleibt nach dem Pop-up offen, kein seitliches Scrollen', pg.locator('.crm-ck-pausen[open]').count() == 1 and breit(pg))
        pg.screenshot(path=os.path.join(SH, f'crm_cockpit_akquise_pausen_{breite}.png'), full_page=True)
        ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
