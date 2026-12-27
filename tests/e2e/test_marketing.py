"""Marketing · Redaktionsplan (Modul marketing, Oberfläche marketing.intern unter /module/marketing/).

Geprüft: Freigabe (produktiv seit 25.10.2026: jeder Mitarbeiter mit Marketing-Recht, keine Testfreigabe); Rechte marketing.sehen / bearbeiten /
freigeben / verwalten serverseitig (GR-103) inkl. ohne Anmeldung, ohne CSRF, falsche Methode; Beiträge (Pflichtfeld Titel,
Prüfungen und Grenzen, nur mitgeschickte Felder, unbekannte gespeicherte Felder bleiben, gleichzeitiges Bearbeiten → 409);
Ablauf (Freigeben nur mit Recht und mit Termin und Kanal, Veröffentlichen nur freigegeben, inhaltliche Änderung eines
freigegebenen Beitrags durch Bearbeiter → zurück in die Freigabe, Zurückstufen); Kommentare; Kennzahlen; Kampagnen;
Einstellungen (Kennungen bleiben, neue aus dem Namen, Doppelte, entfernte Einträge brechen keine Beiträge); CSV-Export
(BOM, keine Formeln); Löschen; Protokoll; Oberfläche (Übersicht, Idee, Kalender mit Verschieben per Ziehen, Beitrag mit
Zählern, Checklisten-Vorlage, Ablauf, ungespeicherte Änderungen, Board, Liste mit Suche, Kampagnen, Einstellungen,
nur ansehen, hell/dunkel; Desktop und 390 px). Nur synthetische Testdaten.
"""
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i else ''))


def dokument(name):
    raw = storage_raw(name)
    if not raw:
        return None
    if raw.startswith('<?php'):
        raw = raw.split('\n', 1)[1]
    return json.loads(raw)


HEUTE = dt.date.today()
TAG = lambda n: (HEUTE + dt.timedelta(days=n)).isoformat()   # noqa: E731

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
for u, n, r, p, extra in (('vera', 'Vera Sehen', 'viewer', 'Leserin-Zugang-1', {'grant': ['marketing.sehen']}),
                          ('bert', 'Bert Bearbeiter', 'editor', 'Bearbeiter-Zugang-1', {'grant': ['marketing.bearbeiten']}),
                          ('frieda', 'Frieda Freigabe', 'editor', 'Freigabe-Zugang-4', {'grant': ['marketing.freigeben']}),
                          ('otto', 'Otto Ohne', 'editor', 'Konto-Passwort-9', {}),
                          ('nora', 'Nora Nichttester', 'editor', 'Merk-Kennwort-31', {'grant': ['marketing.bearbeiten']})):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
V = Client('198.51.100.3'); V.call('login', {'username': 'vera', 'password': 'Leserin-Zugang-1'})
Bb = Client('198.51.100.4'); Bb.call('login', {'username': 'bert', 'password': 'Bearbeiter-Zugang-1'})
F = Client('198.51.100.5'); F.call('login', {'username': 'frieda', 'password': 'Freigabe-Zugang-4'})
O = Client('198.51.100.6'); O.call('login', {'username': 'otto', 'password': 'Konto-Passwort-9'})
Nn = Client('198.51.100.7'); Nn.call('login', {'username': 'nora', 'password': 'Merk-Kennwort-31'})
N = Client('198.51.100.8')

# ── Freigabe ──
mod = {m['id']: m for m in A.call('module_status')[1]['module']}['marketing']
ob = mod['oberflaechen'][0]
check('Register: Marketing fertig und produktiv (Inhaber 25.10.2026), Adresse marketing.dashboard-stafl.de/module/marketing/', ob['entwicklung'] == 'fertig'
      and ob['freigabe'] == 'produktiv' and ob['zugang'] and ob['adresse'] == 'https://marketing.dashboard-stafl.de/module/marketing/', ob)
check('Kachel verfügbar', mod['kachel']['status'] == 'verfuegbar' and mod['kachel']['zugang'] is True, mod['kachel'])
st, r = A.call('modul_freigabe_save', {'bereich': 'marketing.intern', 'freigabe': 'test', 'grund': 'Test'})
check('Produktivbereich: keine Testfreigabe über die Modulverwaltung (nur über ein Release)', st == 422, (st, r))
check('jeder Mitarbeiter mit Marketing-Recht: Start ok (nie als Tester eingetragen)', Nn.call('marketing_start')[0] == 200)
check('ohne Anmeldung: 401', N.call('marketing_start')[0] == 401 and N.call('marketing_beitrag_save', {'felder': {'titel': 'x'}})[0] == 401)

# ── Rechte (GR-103) ──
check('Mitarbeiter ohne Marketing-Recht: 403', O.call('marketing_start')[0] == 403 and O.call('marketing_export', {})[0] == 403)
st, d = V.call('marketing_start')
check('marketing.sehen: Start ok, ohne Bearbeiten/Freigeben/Verwalten', st == 200 and d['rechte'] == {'bearbeiten': False, 'freigeben': False, 'verwalten': False}, d.get('rechte'))
for a, b in (('marketing_beitrag_save', {'felder': {'titel': 'Nur ansehen'}}), ('marketing_kommentar', {'id': 'bx', 'text': 'x'}),
             ('marketing_kampagne_save', {'name': 'K'}), ('marketing_einstellungen_save', {}), ('marketing_beitrag_loeschen', {'id': 'bx'})):
    check(f'{a}: nur ansehen → 403', V.call(a, b)[0] == 403)
check('Bearbeiter: Einstellungen und Löschen 403', Bb.call('marketing_einstellungen_save', {})[0] == 403 and Bb.call('marketing_beitrag_loeschen', {'id': 'bx'})[0] == 403)
check('Speichern nur per POST (405)', Bb.call('marketing_beitrag_save')[0] == 405)
csrf = Bb.csrf; Bb.csrf = ''
check('ohne CSRF-Token: 403', Bb.call('marketing_beitrag_save', {'felder': {'titel': 'ohne Token'}})[0] == 403)
Bb.csrf = csrf
st, d = A.call('marketing_start')
check('Administrator: alle Rechte', st == 200 and d['rechte'] == {'bearbeiten': True, 'freigeben': True, 'verwalten': True}, d.get('rechte'))
check('Freigeber: bearbeiten und freigeben, nicht verwalten', F.call('marketing_start')[1]['rechte'] == {'bearbeiten': True, 'freigeben': True, 'verwalten': False})

# ── Grundwerte ──
st, d = Bb.call('marketing_start')
E = d['einstellungen']
kanal = {k['id']: k for k in E['kanaele']}
check('Grundwerte: zwei Marken, Kanäle mit Zeichengrenzen, Formate, Säulen', [m['id'] for m in E['marken']] == ['standard-fleisch', 'fleischmeister']
      and kanal['instagram']['limit'] == 2200 and kanal['instagram']['hashtags'] == 30 and 'reel' in [f['id'] for f in E['formate']] and len(E['saeulen']) == 6, E)
team = {t['id'] for t in d['team']}
check('Verantwortliche: nur Mitarbeiter mit Bearbeitungsrecht (und Zugang)', ids['bert'] in team and ids['frieda'] in team and ids['admin'] in team
      and ids['vera'] not in team and ids['otto'] not in team, d['team'])
check('Status-Liste mit „Freigegeben & geplant“', d['status']['geplant'] == 'Freigegeben & geplant' and list(d['status'])[0] == 'idee', d['status'])
check('noch keine Beiträge, Datum vom Server', d['beitraege'] == [] and d['heute'] == HEUTE.isoformat(), d['heute'])

# ── Beiträge anlegen und prüfen ──
check('ohne Titel: 422', Bb.call('marketing_beitrag_save', {'felder': {'hook': 'nur Hook'}})[0] == 422)
for name, felder in (('unbekannter Kanal', {'kanaele': ['myspace']}), ('Link ohne http(s)', {'links': [{'titel': 'x', 'url': 'javascript:alert(1)'}]}),
                     ('unbekanntes Feld', {'preis': 3}), ('ungültiges Datum', {'veroeffentlichung': '2026-13-01'}), ('ungültige Uhrzeit', {'veroeffentlichung': TAG(3) + 'T25:00'}),
                     ('Verantwortlich ohne Bearbeitungsrecht', {'verantwortlich': ids['vera']}), ('Titel zu lang', {'titel': 'x' * 141}),
                     ('KI-Kennzeichen kein Wahrheitswert', {'ki': 'ja'}), ('zu viele Checklistenpunkte', {'checkliste': [{'text': str(i)} for i in range(41)]})):
    st, r = Bb.call('marketing_beitrag_save', {'felder': {'titel': 'Prüfung', **felder}})
    check(f'Prüfung: {name} → 422', st == 422, (st, r))
st, r = Bb.call('marketing_beitrag_save', {'felder': {'titel': '  Reel: Woran erkennt man gutes Dry Aged?  ', 'marke': 'standard-fleisch', 'kanaele': ['instagram', 'tiktok', 'instagram'],
                                                      'format': 'reel', 'saeule': 'wissen', 'verantwortlich': ids['bert'], 'drehtermin': TAG(1), 'produktionBis': TAG(2),
                                                      'hook': 'Drei Zeichen, an denen Profis gutes Dry Aged erkennen', 'text': 'Kurzer Text.', 'hashtags': '#dryaged #fleisch',
                                                      'checkliste': [{'text': 'Skript', 'erledigt': True}, {'text': ''}, {'text': 'Dreh'}],
                                                      'links': [{'titel': 'Canva', 'url': 'https://www.canva.com/design/beispiel'}], 'ki': False}})
b1 = r.get('beitrag', {})
check('Beitrag angelegt: Titel getrimmt, Kanäle ohne Doppelte, Status Idee, Verlauf „angelegt“, rev 1', st == 200 and b1['titel'] == 'Reel: Woran erkennt man gutes Dry Aged?'
      and b1['kanaele'] == ['instagram', 'tiktok'] and b1['status'] == 'idee' and b1['verlauf'][0]['was'] == 'angelegt' and b1['rev'] == 1
      and b1['erstellt']['von'] == 'Bert Bearbeiter' and b1['verantwortlichName'] == 'Bert Bearbeiter', (st, r))
check('Checkliste: leere Punkte entfallen', b1['checkliste'] == [{'text': 'Skript', 'erledigt': True}, {'text': 'Dreh', 'erledigt': False}], b1.get('checkliste'))
st, r = Bb.call('marketing_beitrag_save', {'felder': {'titel': 'Karussell: 4 Grillfehler'}, 'status': 'planung'})
b2 = r.get('beitrag', {})
check('Beitrag mit Startstatus Planung', st == 200 and b2['status'] == 'planung' and any('Planung' in v['was'] for v in b2['verlauf']), (st, r))

# unbekannte gespeicherte Felder bleiben, nur mitgeschickte Felder ändern sich
doc = dokument('marketing-beitraege')
for e in doc['liste']:
    if e['id'] == b1['id']:
        e['zukunftsfeld'] = {'von': 'späterer Version'}
storage_write('marketing-beitraege', doc)
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'rev': 1, 'felder': {'veroeffentlichung': TAG(3) + 'T18:30'}})
b1 = r.get('beitrag', {})
gesp = [e for e in dokument('marketing-beitraege')['liste'] if e['id'] == b1.get('id')][0]
check('Teiländerung (Termin): übrige Felder und unbekannte Felder bleiben', st == 200 and b1['veroeffentlichung'] == TAG(3) + 'T18:30' and b1['hook'].startswith('Drei Zeichen')
      and b1['kanaele'] == ['instagram', 'tiktok'] and gesp.get('zukunftsfeld') == {'von': 'späterer Version'} and b1['rev'] == 2, (st, r))
check('Verlauf nennt die geänderten Felder', b1['verlauf'][-1]['was'] == 'geändert: veroeffentlichung', b1['verlauf'][-1])
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'rev': 2, 'felder': {'hook': b1['hook'], 'titel': b1['titel']}})
check('unverändert gespeichert: kein neuer Stand', st == 200 and r['beitrag']['rev'] == 2, r.get('beitrag', {}).get('rev'))

# gleichzeitiges Bearbeiten
st, r = F.call('marketing_beitrag_save', {'id': b1['id'], 'rev': 1, 'felder': {'cta': 'Link in der Bio'}})
check('veralteter Stand: 409 mit aktuellem Beitrag, nichts überschrieben', st == 409 and r.get('code') == 'konflikt' and r['beitrag']['rev'] == 2
      and 'Bert Bearbeiter' in r.get('error', '') and r['beitrag']['cta'] == '', (st, r))
check('unbekannter Beitrag: 404', Bb.call('marketing_beitrag_save', {'id': 'bnichtda', 'felder': {'cta': 'x'}})[0] == 404)

# ── Ablauf ──
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'rev': 2, 'felder': {}, 'status': 'geplant'})
check('Bearbeiter darf nicht freigeben (403)', st == 403, (st, r))
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'freigabe'})
check('Bearbeiter: „Zur Freigabe“', st == 200 and r['beitrag']['status'] == 'freigabe', (st, r))
check('Bearbeiter: Veröffentlichen ohne Freigabe → 409', Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'veroeffentlicht'})[0] == 409)
st, r = F.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {}, 'status': 'geplant'})
check('Freigeben ohne Termin: 422 mit Hinweis', st == 422 and 'Veröffentlichungstermin' in r.get('error', ''), (st, r))
st, r = F.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {'veroeffentlichung': TAG(5)}, 'status': 'geplant'})
check('Freigeben ohne Kanal: 422', st == 422 and 'Kanal' in r.get('error', ''), (st, r))
st, r = F.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'geplant'})
b1 = r.get('beitrag', {})
check('Freigeberin gibt frei: Status geplant, Freigabe mit Name (Schnappschuss)', st == 200 and b1['status'] == 'geplant' and b1['freigabe']['von'] == 'Frieda Freigabe', (st, r))
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'rev': b1['rev'], 'felder': {'notizen': 'Szene 1: Reifekammer'}})
check('Bearbeiter ändert Skript (kein Freigabefeld): bleibt freigegeben', st == 200 and r['beitrag']['status'] == 'geplant' and r['beitrag']['freigabe'], r.get('beitrag', {}).get('status'))
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'rev': r['beitrag']['rev'], 'felder': {'text': 'Neuer Text nach der Freigabe.'}})
b1 = r.get('beitrag', {})
check('Bearbeiter ändert Text eines freigegebenen Beitrags → zurück „Zur Freigabe“, Freigabe gelöscht', st == 200 and b1['status'] == 'freigabe' and b1['freigabe'] is None
      and any('Freigabe zurückgenommen' in v['was'] for v in b1['verlauf']), (st, r))
F.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'geplant'})
st, r = F.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'text': 'Freigeberin korrigiert selbst.'}})
check('Freigeberin ändert Text: bleibt freigegeben', st == 200 and r['beitrag']['status'] == 'geplant', r.get('beitrag', {}).get('status'))
st, r = F.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'veroeffentlichung': ''}})
check('freigegebener Beitrag ohne Termin: 422', st == 422, (st, r))
# Nebenweg (Sicherheitsdurchsicht 15.11.2026): ein mitgesendetes Feld „status“ hob die Rücknahme der Freigabe auf –
# damit änderte und veröffentlichte ein Bearbeiter ohne Freigaberecht einen schon freigegebenen Beitrag.
_b = lambda: [e for e in F.call('marketing_start')[1]['beitraege'] if e['id'] == b1['id']][0]   # noqa: E731
_vor = _b()
assert _vor['status'] == 'geplant' and _vor['freigabe']
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'text': 'Nebenweg: Text geändert.'}, 'status': 'geplant'})
_n = _b()
check('Bearbeiter ändert Text und schickt status „geplant“ mit: 403, Status und Freigabe unverändert', st == 403
      and _n['status'] == 'geplant' and _n['freigabe'] == _vor['freigabe'] and _n['text'] == _vor['text'], (st, r, _n.get('status')))
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'text': 'Nebenweg: Text geändert.'}, 'status': 'veroeffentlicht'})
_n = _b()
check('… dasselbe mit status „veröffentlicht“: 409, nichts veröffentlicht', st == 409 and _n['status'] == 'geplant'
      and _n['freigabe'] == _vor['freigabe'] and not _n.get('veroeffentlichtAm') and _n['text'] == _vor['text'], (st, r, _n.get('status')))
check('wiederholter Status „geplant“ ohne Änderung braucht das Freigaberecht (nie rechtefrei)',
      Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'geplant'})[0] == 403)
check('Freigeberin darf den Text eines freigegebenen Beitrags mit status „geplant“ ändern', F.call('marketing_beitrag_save',
      {'id': b1['id'], 'felder': {'text': 'Freigeberin ändert mit Status.'}, 'status': 'geplant'})[0] == 200 and _b()['status'] == 'geplant')
st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'veroeffentlicht': {'instagram': 'https://www.instagram.com/p/beispiel/'},
                                                                     'ergebnisse': {'instagram': {'reichweite': '1200', 'interaktionen': 85, 'aufrufe': None}, 'tiktok': {}}},
                                           'status': 'veroeffentlicht'})
b1 = r.get('beitrag', {})
check('Bearbeiter markiert freigegebenen Beitrag als veröffentlicht, mit Link und Kennzahlen', st == 200 and b1['status'] == 'veroeffentlicht' and b1.get('veroeffentlichtAm')
      and b1['veroeffentlicht'] == {'instagram': 'https://www.instagram.com/p/beispiel/'} and b1['ergebnisse'] == {'instagram': {'reichweite': 1200, 'interaktionen': 85, 'aufrufe': None}}, (st, r))
for ein_, aus_ in (('1.234', 1234), ('1.234.567', 1234567), ('12,5', 13), ('12.5', 13)):   # deutsche Schreibweise
    st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'ergebnisse': {'instagram': {'reichweite': ein_}}}})
    check(f'Kennzahl „{ein_}“ wird {aus_}', st == 200 and r['beitrag']['ergebnisse']['instagram']['reichweite'] == aus_, (st, r.get('error') or r['beitrag']['ergebnisse']))
check('Kennzahl „viele“: 422', Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'ergebnisse': {'instagram': {'reichweite': 'viele'}}}})[0] == 422)
Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'ergebnisse': b1['ergebnisse']}})
for feld_, wert_ in (('veroeffentlichung', '0027-01-15'), ('veroeffentlichung', '0027-01-15T10:00'), ('drehtermin', '0027-01-10')):
    st, r = Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {feld_: wert_}})
    check(f'{feld_} {wert_} (zweistelliges Jahr): 422 mit verständlicher Meldung', st == 422 and 'Jahr vierstellig' in r.get('error', ''), (st, r.get('error')))
check('Kennzahl negativ: 422', Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {'ergebnisse': {'instagram': {'reichweite': -5}}}})[0] == 422)
check('Bearbeiter darf Veröffentlichtes nicht zurückstufen (403)', Bb.call('marketing_beitrag_save', {'id': b1['id'], 'felder': {}, 'status': 'produktion'})[0] == 403)
st, r = Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {}, 'status': 'verworfen'})
check('Verwerfen', st == 200 and r['beitrag']['status'] == 'verworfen')
st, r = Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {}, 'status': 'idee'})
check('Wieder aufnehmen', st == 200 and r['beitrag']['status'] == 'idee')
check('unbekannter Status: 422', Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {}, 'status': 'archiv'})[0] == 422)

# ── Kommentare ──
check('leerer Kommentar: 422', Bb.call('marketing_kommentar', {'id': b2['id'], 'text': '  '})[0] == 422)
rev = [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == b2['id']][0]['rev']
st, r = V.call('marketing_kommentar', {'id': b2['id'], 'text': 'Darf ich nicht'})
st, r = F.call('marketing_kommentar', {'id': b2['id'], 'text': 'Bitte Hook kürzer.'})
check('Kommentar gespeichert (Name, neuer Stand)', st == 200 and r['beitrag']['kommentare'][-1]['von'] == 'Frieda Freigabe' and r['beitrag']['kommentare'][-1]['text'] == 'Bitte Hook kürzer.'
      and r['beitrag']['rev'] == rev + 1, (st, r))
check('Kommentar zu unbekanntem Beitrag: 404', F.call('marketing_kommentar', {'id': 'bnichtda', 'text': 'x'})[0] == 404)

# ── Kampagnen ──
check('Kampagne ohne Name: 422', Bb.call('marketing_kampagne_save', {'name': ' '})[0] == 422)
check('Kampagne Ende vor Beginn: 422', Bb.call('marketing_kampagne_save', {'name': 'Grillsaison', 'von': TAG(10), 'bis': TAG(2)})[0] == 422)
st, r = Bb.call('marketing_kampagne_save', {'name': 'Grillsaison', 'ziel': 'Mehr Grillpakete', 'von': TAG(0), 'bis': TAG(30), 'marke': 'fleischmeister', 'farbe': '#c27a1a'})
k1 = r.get('kampagne', {})
check('Kampagne angelegt', st == 200 and k1['name'] == 'Grillsaison' and k1['farbe'] == '#c27a1a' and k1['archiviert'] is False and len(r['kampagnen']) == 1, (st, r))
check('Kampagne mit ungültiger Farbe: 422', Bb.call('marketing_kampagne_save', {'id': k1['id'], 'name': 'Grillsaison', 'farbe': 'red'})[0] == 422)
st, r = Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {'kampagne': k1['id'], 'kanaele': ['instagram'], 'veroeffentlichung': TAG(5)}})
check('Beitrag einer Kampagne zuordnen', st == 200 and r['beitrag']['kampagne'] == k1['id'], (st, r))
check('unbekannte Kampagne: 422', Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {'kampagne': 'knichtda'}})[0] == 422)
st, r = Bb.call('marketing_kampagne_save', {'id': k1['id'], 'name': 'Grillsaison 2026', 'ziel': 'Mehr Grillpakete', 'von': TAG(0), 'bis': TAG(30), 'marke': 'fleischmeister',
                                            'farbe': '#c27a1a', 'archiviert': False})
check('Kampagne umbenannt (gleiche Kennung)', st == 200 and r['kampagne']['id'] == k1['id'] and r['kampagne']['name'] == 'Grillsaison 2026', (st, r))
# Zwei Bearbeiter (Durchsicht 26.12.2026): mit „rev“ 409 statt still überschreiben, ohne „rev“ (ältere Oberfläche) wie bisher
ka = r['kampagne']
assert F.call('marketing_kampagne_save', {**ka, 'ziel': 'Ziel von Frieda'})[0] == 200
st, r = Bb.call('marketing_kampagne_save', {**ka, 'bis': TAG(31)})
check('Kampagne mit altem Stand: 409 mit Name und neuer Fassung, nichts überschrieben', st == 409 and r.get('code') == 'konflikt' and 'Frieda Freigabe' in r.get('error', '') and r['kampagne']['ziel'] == 'Ziel von Frieda'
      and next(x for x in Bb.call('marketing_start')[1]['kampagnen'] if x['id'] == ka['id'])['bis'] == ka['bis'], (st, r))
st, r = Bb.call('marketing_kampagne_save', {**r.get('kampagne', ka), 'ziel': 'Mehr Grillpakete'})
check('Kampagne mit dem neuen Stand gespeichert', st == 200 and r['kampagne']['ziel'] == 'Mehr Grillpakete', (st, r))
st, r = Bb.call('marketing_kampagne_save', {f: w for f, w in ka.items() if f != 'rev'})
check('Kampagne ohne „rev“: gespeichert wie bisher (GR-006)', st == 200 and r['kampagne']['bis'] == ka['bis'], (st, r))
k_alt = dokument('marketing-kampagnen'); k_alt['liste'] = [{f: w for f, w in x.items() if f not in ('rev', 'geaendert')} for x in k_alt['liste']]
storage_write('marketing-kampagnen', k_alt)
st, r = Bb.call('marketing_kampagne_save', {**k_alt['liste'][0], 'rev': 0})
check('Kampagne aus der Zeit vor „rev“ (zählt als 0): speicherbar', st == 200 and r['kampagne']['rev'] == 1, (st, r))

# ── Einstellungen ──
E = A.call('marketing_start')[1]['einstellungen']
kan = [dict(k) for k in E['kanaele']]
kan[0]['name'] = 'Instagram (Feed)'
kan.append({'name': 'Pinterest', 'limit': 500, 'hashtags': 20})
kan.append({'name': 'Tik Tok', 'limit': 0})
st, r = A.call('marketing_einstellungen_save', {'kanaele': kan})
neu = {k['name']: k for k in r.get('einstellungen', {}).get('kanaele', [])}
check('Einstellungen: umbenannt mit gleicher Kennung, neue Kennung aus dem Namen, belegte Kennung nicht doppelt', st == 200 and neu['Instagram (Feed)']['id'] == 'instagram'
      and neu['Pinterest']['id'] == 'pinterest' and neu['Pinterest']['limit'] == 500 and neu['Tik Tok']['id'] not in ('tiktok', '') and len(neu) == 9, (st, r))
check('übrige Listen unverändert', r['einstellungen']['marken'] == E['marken'] and r['einstellungen']['formate'] == E['formate'])
check('Einstellungen: doppelte Kennung 422', A.call('marketing_einstellungen_save', {'formate': E['formate'] + [dict(E['formate'][0])]})[0] == 422)
check('Einstellungen: leere Liste 422', A.call('marketing_einstellungen_save', {'saeulen': []})[0] == 422)
check('Einstellungen: Grenze zu hoch 422', A.call('marketing_einstellungen_save', {'kanaele': [{'name': 'X', 'limit': 999999}]})[0] == 422)
st, r = Bb.call('marketing_beitrag_save', {'felder': {'titel': 'Pin: Rezeptkarte Rinderbrühe', 'kanaele': ['pinterest'], 'marke': 'fleischmeister', 'veroeffentlichung': TAG(4)}})
b3 = r.get('beitrag', {})
check('neuer Kanal sofort wählbar', st == 200 and b3['kanaele'] == ['pinterest'], (st, r))
# Marke „fleischmeister“ entfernen: Beitrag bleibt lesbar, Teiländerung anderer Felder geht weiter
st, r = A.call('marketing_einstellungen_save', {'marken': [m for m in E['marken'] if m['id'] != 'fleischmeister']})
check('Marke entfernt', st == 200 and [m['id'] for m in r['einstellungen']['marken']] == ['standard-fleisch'])
st, r = Bb.call('marketing_beitrag_save', {'id': b3['id'], 'felder': {'marke': 'fleischmeister', 'cta': 'Rezept speichern'}})
check('entfernte Marke unverändert mitgeschickt: Speichern anderer Felder geht', st == 200 and r['beitrag']['marke'] == 'fleischmeister' and r['beitrag']['cta'] == 'Rezept speichern', (st, r))
check('entfernte Marke neu wählen: 422', Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {'marke': 'fleischmeister'}})[0] == 422)
k_marke = next(x for x in Bb.call('marketing_start')[1]['kampagnen'] if x['id'] == k1['id'])
st, r = Bb.call('marketing_kampagne_save', {**k_marke, 'archiviert': True})
check('Kampagne mit inzwischen entfernter Marke lässt sich archivieren, die Marke bleibt', st == 200 and r['kampagne']['archiviert'] is True and r['kampagne']['marke'] == 'fleischmeister', (st, r))
check('entfernte Marke bei einer neuen Kampagne: 422', Bb.call('marketing_kampagne_save', {'name': 'Neu', 'marke': 'fleischmeister'})[0] == 422)
assert Bb.call('marketing_kampagne_save', {**r.get('kampagne', k_marke), 'archiviert': False})[0] == 200
A.call('marketing_einstellungen_save', {'marken': E['marken']})
# Kanal „pinterest“ entfernen: Link und Kennzahlen des Beitrags bleiben, auch wenn die Listen im Ganzen kommen
ERG = {'reichweite': 4200, 'interaktionen': None, 'aufrufe': None}
st, r = Bb.call('marketing_beitrag_save', {'id': b3['id'], 'felder': {'veroeffentlicht': {'pinterest': 'https://pin.example/12'}, 'ergebnisse': {'pinterest': ERG}}})
assert st == 200, r
KAN = A.call('marketing_start')[1]['einstellungen']['kanaele']
assert A.call('marketing_einstellungen_save', {'kanaele': [k for k in KAN if k['id'] != 'pinterest']})[0] == 200
st, r = Bb.call('marketing_beitrag_save', {'id': b3['id'], 'felder': {'kanaele': ['pinterest', 'facebook'], 'veroeffentlicht': {'pinterest': 'https://pin.example/12', 'facebook': 'https://fb.example/3'}}})
check('entfernter Kanal: der Beitrag behält ihn mit Link, auch wenn ein weiterer dazukommt', st == 200 and r['beitrag']['kanaele'] == ['pinterest', 'facebook']
      and r['beitrag']['veroeffentlicht']['pinterest'] == 'https://pin.example/12' and r['beitrag']['ergebnisse']['pinterest']['reichweite'] == 4200, (st, r))
check('entfernter Kanal bei einem anderen Beitrag neu gewählt: 422', Bb.call('marketing_beitrag_save', {'id': b2['id'], 'felder': {'kanaele': ['instagram', 'pinterest']}})[0] == 422)
A.call('marketing_einstellungen_save', {'kanaele': KAN})
e0 = A.call('marketing_start')[1]['einstellungen']
assert A.call('marketing_einstellungen_save', {'rev': e0['rev'], 'formate': e0['formate'] + [{'name': 'Newsletter-Text'}]})[0] == 200
st, r = A.call('marketing_einstellungen_save', {'rev': e0['rev'], 'formate': e0['formate'], 'saeulen': e0['saeulen']})
check('Einstellungen mit altem Stand: 409 mit Name und neuer Fassung, der neue Eintrag bleibt', st == 409 and r.get('code') == 'konflikt' and 'Administrator' in r.get('error', '')
      and any(x['name'] == 'Newsletter-Text' for x in r['einstellungen']['formate']) and any(x['name'] == 'Newsletter-Text' for x in A.call('marketing_start')[1]['einstellungen']['formate']), (st, r))
st, r = A.call('marketing_einstellungen_save', {'rev': r.get('einstellungen', e0)['rev'], 'formate': e0['formate']})
check('Einstellungen mit dem neuen Stand gespeichert', st == 200 and r['einstellungen']['formate'] == e0['formate'], (st, r))

# ── CSV ──
Bb.call('marketing_beitrag_save', {'felder': {'titel': '\x01\t=HYPERLINK("https://beispiel.example","klick")', 'veroeffentlichung': TAG(6)}})
st, d, raw = V.call('marketing_export', {}, raw=True)
zeilen = raw.lstrip('﻿').strip().split('\n')
check('CSV (auch nur mit Ansehrecht): BOM, Kopf, alle Beiträge', st == 200 and raw.startswith('﻿') and zeilen[0].startswith('"') and ';' in zeilen[0] and len(zeilen) == 1 + 4, (st, zeilen[:2]))
check('CSV: Werte (Titel, Kanalnamen, Kennzahlen)', any('Woran erkennt man gutes Dry Aged' in z and 'Instagram (Feed)' in z and '"1200"' in z for z in zeilen), zeilen)
check('CSV: keine Formeln (auch nicht nach Steuerzeichen/Tabulator)', any('"\'=HYPERLINK' in z for z in zeilen) and not any(';"=' in z or ';"\t' in z for z in zeilen))
check('CSV nur per POST', V.call('marketing_export')[0] == 405)
# Freigabe um 00:30 Berliner Zeit (23:30 UTC am Vortag): CSV zeigt den Berliner Kalendertag
doc = dokument('marketing-beitraege')
fg = next(e for e in doc['liste'] if e.get('freigabe'))
fg['freigabe']['t'] = '2026-03-14T23:30:00Z'
storage_write('marketing-beitraege', doc)
zeile = next(z for z in V.call('marketing_export', {}, raw=True)[2].split('\n') if fg['titel'] in z)
check('CSV: Freigabedatum als Berliner Kalendertag (00:30 Uhr → 15.03., nicht 14.03.)', '"2026-03-15"' in zeile and '"2026-03-14"' not in zeile, zeile)

# ── Löschen ──
st, r = A.call('marketing_beitrag_loeschen', {'id': b3['id']})
check('Löschen (verwalten)', st == 200 and b3['id'] not in [e['id'] for e in A.call('marketing_start')[1]['beitraege']])
check('erneut löschen: 404', A.call('marketing_beitrag_loeschen', {'id': b3['id']})[0] == 404)

# ── Protokoll und Datenverantwortung ──
log = dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or []
mlog = [e for e in log if e.get('a') == 'marketing']
txt = json.dumps(mlog, ensure_ascii=False)
check('Protokoll: Beiträge, Kampagnen, Einstellungen, Export, Löschen', 'Beitrag „Reel: Woran erkennt man gutes Dry Aged?“ gespeichert' in txt and 'Kampagne' in txt
      and 'Einstellungen gespeichert' in txt and 'CSV' in txt and 'gelöscht' in txt, txt[:400])
check('Protokoll ohne Texte, Skripte und Kommentare', 'Szene 1' not in txt and 'Hook kürzer' not in txt and 'Neuer Text' not in txt)
check('eigene Dokumente geschrieben (Beiträge, Kampagnen, Einstellungen)', all(dokument(n) for n in ('marketing-beitraege', 'marketing-kampagnen', 'marketing-einstellungen')))

# Veröffentlicht um 00:30 Berliner Zeit genau vor 30 Tagen (UTC noch am Vortag): zählt zu „Veröffentlicht – letzte 30 Tage“
BERLIN = ZoneInfo('Europe/Berlin')
HEUTE_B = dt.datetime.now(BERLIN).date()
doc = dokument('marketing-beitraege')
vo = next(e for e in doc['liste'] if e['status'] == 'veroeffentlicht')
vo['veroeffentlichtAm'] = dt.datetime.combine(HEUTE_B - dt.timedelta(days=30), dt.time(0, 30), BERLIN).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
storage_write('marketing-beitraege', doc)
VEROEFF30 = sum(1 for e in doc['liste'] if e['status'] == 'veroeffentlicht'
                and (dt.datetime.fromisoformat(e['veroeffentlichtAm'].replace('Z', '+00:00')).astimezone(BERLIN).date().isoformat() if e.get('veroeffentlichtAm')
                     else (e.get('veroeffentlichung') or '')[:10]) >= (HEUTE_B - dt.timedelta(days=30)).isoformat())

# ── Oberfläche ──
with sync_playwright() as p:
    br = p.chromium.launch()

    def anmelden(user, pw, ip, breite=1440, thema=None, hoehe=900):
        ctx = br.new_context(viewport={'width': breite, 'height': hoehe}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin',
                             color_scheme=thema or 'light')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/marketing/'); pg.wait_for_selector('#mkt-app:not([hidden])')
        return ctx, pg

    ctx, pg = anmelden('bert', 'Bearbeiter-Zugang-1', '198.51.100.4')
    ub = pg.inner_text('#tab-uebersicht')
    check('Übersicht: Kennzahlen, nächste Veröffentlichungen, Kanal-Mix', 'Diese Woche' in ub and 'Zur Freigabe' in ub and 'Nächste Veröffentlichungen' in ub
          and 'Karussell: 4 Grillfehler' in ub and 'Kanäle – nächste 4 Wochen' in ub, ub[:600])
    kpi_v = pg.locator('#tab-uebersicht .mkt-wert').filter(has_text='letzte 30 Tage').locator('b').inner_text()
    check('Übersicht: „Veröffentlicht – letzte 30 Tage“ nach Berliner Kalendertag (00:30 Uhr vor 30 Tagen zählt mit)', kpi_v == str(VEROEFF30), (kpi_v, VEROEFF30))
    check('Einstellungen-Reiter für Bearbeiter ausgeblendet', pg.is_hidden('#mkt-tabs [data-tab="einstellungen"]'))
    pg.fill('#idee-titel', 'Story: Frage der Woche an die Community'); pg.click('#idee-form button[type="submit"]')
    pg.wait_for_function("document.querySelector('#mkt-toast').textContent.includes('Idee gespeichert')")
    check('Idee festhalten (Schnelleingabe)', any(e['titel'] == 'Story: Frage der Woche an die Community' and e['status'] == 'idee' for e in Bb.call('marketing_start')[1]['beitraege']))
    pg.screenshot(path=os.path.join(SH, 'marketing_uebersicht_1440.png'), full_page=True)

    pg.click('#mkt-tabs button[data-tab="kalender"]'); pg.wait_for_selector('.mkt-monat')
    tag5 = f'.mkt-tag:not(.anders)[data-tag="{TAG(5)}"]'
    if pg.locator(tag5).count() == 0:   # in fünf Tagen schon im nächsten Monat: dorthin blättern
        pg.click('[data-kal="vor"]'); pg.wait_for_selector(tag5)
    chip = pg.locator(f'.mkt-chip[data-oeffnen="{b2["id"]}"]')
    check('Kalender: Beitrag am geplanten Tag', chip.count() == 1 and pg.locator(f'{tag5} .mkt-chip[data-oeffnen="{b2["id"]}"]').count() == 1, chip.count())
    pg.click('[data-kal="heute"]'); pg.wait_for_selector('.mkt-tag.heute:not(.anders)')
    check('Kalender: „Ohne Termin“ mit der neuen Idee', 'Story: Frage der Woche' in pg.inner_text('.mkt-ohne'))
    pg.screenshot(path=os.path.join(SH, 'marketing_kalender_1440.png'), full_page=True)
    pg.click('.mkt-umschalter button[data-kal="woche"]'); pg.wait_for_selector('.mkt-woche')
    ziel_tag = pg.locator('.mkt-woche .mkt-tag').nth(0).get_attribute('data-tag')
    if ziel_tag < HEUTE.isoformat():
        ziel_tag = pg.locator('.mkt-woche .mkt-tag').nth(6).get_attribute('data-tag')
    idee = pg.locator('.mkt-ohne .mkt-kartei').filter(has_text='Story: Frage der Woche')
    idee.drag_to(pg.locator(f'.mkt-woche .mkt-tag[data-tag="{ziel_tag}"]'))
    pg.wait_for_selector(f'.mkt-woche .mkt-tag[data-tag="{ziel_tag}"] .mkt-chip:has-text("Story: Frage der Woche")')
    ideeneu = [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['titel'].startswith('Story: Frage')][0]
    check('Kalender: Ziehen aus „Ohne Termin“ auf einen Tag setzt den Termin', ideeneu['veroeffentlichung'] == ziel_tag, ideeneu['veroeffentlichung'])
    pg.screenshot(path=os.path.join(SH, 'marketing_woche_1440.png'), full_page=False)

    # Beitrag öffnen und bearbeiten
    pg.click(f'.mkt-chip:has-text("Story: Frage der Woche")'); pg.wait_for_selector('#dlg-beitrag[open]')
    check('Beitrag: Titel und Status im Dialog', pg.input_value('#bt-titel') == 'Story: Frage der Woche an die Community' and 'Idee' in pg.inner_text('#bt-status'))
    pg.click('#bt-kanaele label:has-text("Instagram")')
    pg.fill('#bt-text', 'x' * 2300)
    check('Zeichenzähler je Kanal, Überschreitung markiert', '2.300/2.200' in pg.inner_text('#bt-zaehler') and pg.locator('#bt-zaehler .zuviel').count() == 1, pg.inner_text('#bt-zaehler'))
    pg.fill('#bt-text', 'Welche Grillfrage sollen wir nächste Woche beantworten?')
    pg.click('[data-vorlage="reel"]')
    check('Checklisten-Vorlage Reel', pg.locator('#bt-check li input[type="checkbox"]').count() == 9)
    pg.locator('#bt-check li input[type="checkbox"]').nth(0).check()
    check('Checkliste: Stand', '1 von 9 erledigt' in pg.inner_text('#bt-check-stand'))
    pg.fill('#bt-link-titel', 'Rohmaterial'); pg.fill('#bt-link-url', 'https://drive.google.com/beispiel'); pg.click('#bt-link-add')
    pg.check('#bt-ki')
    check('KI-Hinweis (Kennzeichnungspflicht) erscheint', pg.is_visible('#bt-ki-hinweis') and 'Art. 50' in pg.inner_text('#bt-ki-hinweis'))
    pg.screenshot(path=os.path.join(SH, 'marketing_beitrag_1440.png'), full_page=False)
    pg.click('#bt-speichern'); pg.wait_for_function("document.querySelector('#bt-meldung').textContent.startsWith('Gespeichert')")
    ideeneu = [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['titel'].startswith('Story: Frage')][0]
    check('Beitrag gespeichert (Kanal, Text, Checkliste, Link, KI)', ideeneu['kanaele'] == ['instagram'] and ideeneu['text'].startswith('Welche Grillfrage')
          and len(ideeneu['checkliste']) == 9 and ideeneu['checkliste'][0]['erledigt'] and ideeneu['links'][0]['titel'] == 'Rohmaterial' and ideeneu['ki'] is True, ideeneu)
    pg.click('#bt-schritte button[data-status="planung"]'); pg.wait_for_function("document.querySelector('#bt-status').textContent.includes('Planung')")
    check('Ablauf-Knopf: nächste Stufe', 'Planung' in pg.inner_text('#bt-status') and pg.locator('#bt-schritte button[data-status="produktion"]').count() == 1)
    pg.click('#bt-kommentar'); pg.fill('#bt-kommentar', 'Bitte bis Donnerstag drehen.'); pg.click('#bt-kommentar-add')
    pg.wait_for_selector('#bt-kommentare li:has-text("Bitte bis Donnerstag drehen.")')
    check('Kommentar im Dialog', 'Bert Bearbeiter' in pg.inner_text('#bt-kommentare'))
    pg.fill('#bt-hook', 'Neuer Hook, nicht gespeichert'); pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]')
    check('ungespeicherte Änderungen: Rückfrage statt Schließen', pg.is_visible('#bt-verwerfen') and pg.locator('#dlg-beitrag[open]').count() == 1)
    pg.click('#bt-verwerfen-ja'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    check('Verwerfen schließt ohne Speichern', not [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['titel'].startswith('Story: Frage')][0]['hook'])

    # Konflikt im Dialog: jemand anderes speichert dazwischen
    pg.click('.mkt-umschalter button[data-kal="monat"]'); pg.wait_for_selector('.mkt-monat')
    pg.click(f'.mkt-chip:has-text("Story: Frage der Woche")'); pg.wait_for_selector('#dlg-beitrag[open]')
    F.call('marketing_beitrag_save', {'id': ideeneu['id'], 'felder': {'cta': 'Frage in die Kommentare'}})
    pg.fill('#bt-hashtags', '#grillen'); pg.click('#bt-speichern'); pg.wait_for_selector('#bt-konflikt:not([hidden])')
    check('Konflikt: Hinweis mit Namen, nichts überschrieben', 'Frieda Freigabe' in pg.inner_text('#bt-konflikt')
          and [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == ideeneu['id']][0]['cta'] == 'Frage in die Kommentare')
    pg.click('#bt-neu-laden'); pg.wait_for_selector('#bt-konflikt', state='hidden')
    check('neue Fassung geladen', pg.input_value('#bt-cta') == 'Frage in die Kommentare')
    # eigener Kommentar ohne fremde Änderung: Speichern danach klappt (Basis zählt nur den eigenen Kommentar weiter)
    pg.fill('#bt-kommentar', 'Hook passt.'); pg.click('#bt-kommentar-add'); pg.wait_for_selector('#bt-kommentare li:has-text("Hook passt.")')
    pg.fill('#bt-hashtags', '#grillen'); pg.click('#bt-speichern'); pg.wait_for_function("document.querySelector('#bt-meldung').textContent.startsWith('Gespeichert')")
    check('Kommentar, dann Speichern ohne fremde Änderung: gespeichert, kein Konflikt', pg.is_hidden('#bt-konflikt')
          and [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == ideeneu['id']][0]['hashtags'] == '#grillen')
    # Kommentar nach fremder Änderung: das Formular übernimmt die fremde Fassung nicht still – Speichern meldet 409, nichts überschrieben
    _b = [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == ideeneu['id']][0]
    st_f, _ = F.call('marketing_beitrag_save', {'id': _b['id'], 'rev': _b['rev'], 'felder': {'titel': 'Story: Frage der Woche (Titel von Frieda)'}})
    pg.fill('#bt-kommentar', 'Noch ein Gedanke.'); pg.click('#bt-kommentar-add'); pg.wait_for_selector('#bt-kommentare li:has-text("Noch ein Gedanke.")')
    pg.fill('#bt-hook', 'Hook nach dem Kommentar'); pg.evaluate("document.querySelector('#bt-meldung').textContent = ''"); pg.click('#bt-speichern')
    pg.wait_for_function("!document.querySelector('#bt-konflikt').hidden || document.querySelector('#bt-meldung').textContent.startsWith('Gespeichert')")
    _b = [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == ideeneu['id']][0]
    check('Kommentar nach fremder Änderung, dann Speichern: Konflikthinweis, Titel der anderen Sitzung bleibt', st_f == 200 and pg.is_visible('#bt-konflikt')
          and _b['titel'] == 'Story: Frage der Woche (Titel von Frieda)' and _b['hook'] != 'Hook nach dem Kommentar', (st_f, _b['titel'], _b['hook']))
    pg.click('#bt-neu-laden'); pg.wait_for_selector('#bt-konflikt', state='hidden')
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.wait_for_selector('#dlg-beitrag', state='hidden')

    pg.click('#mkt-tabs button[data-tab="board"]'); pg.wait_for_selector('.mkt-board')
    check('Board: Spalten je Status, Verworfene ausgeblendet', pg.locator('.mkt-spalte').count() == 6 and 'Veröffentlicht' in pg.inner_text('.mkt-board'))
    karte = pg.locator(f'.mkt-spalte[data-spalte="planung"] .mkt-kartei[data-oeffnen="{ideeneu["id"]}"]')
    check('Board: Beitrag in „Planung“', karte.count() == 1)
    karte.drag_to(pg.locator('.mkt-spalte[data-spalte="produktion"]'))
    pg.wait_for_selector(f'.mkt-spalte[data-spalte="produktion"] .mkt-kartei[data-oeffnen="{ideeneu["id"]}"]')
    check('Board: Ziehen in „In Produktion“ ändert den Status', [e for e in Bb.call('marketing_start')[1]['beitraege'] if e['id'] == ideeneu['id']][0]['status'] == 'produktion')
    pg.screenshot(path=os.path.join(SH, 'marketing_board_1440.png'), full_page=False)

    pg.click('#mkt-tabs button[data-tab="liste"]'); pg.wait_for_selector('.mkt-tabelle')
    pg.fill('#tab-liste input[data-f="q"]', 'grillfehler')
    pg.wait_for_function("document.querySelectorAll('.mkt-tabelle tbody tr').length === 1")
    check('Liste: Suche, Fokus bleibt im Suchfeld', 'Karussell: 4 Grillfehler' in pg.inner_text('.mkt-tabelle') and pg.evaluate("document.activeElement.dataset.f") == 'q')
    pg.fill('#tab-liste input[data-f="q"]', '')
    pg.select_option('#tab-liste select[data-f="status"]', 'veroeffentlicht')
    pg.wait_for_function("document.querySelectorAll('.mkt-tabelle tbody tr').length === 1")
    check('Liste: Filter Status', 'Dry Aged' in pg.inner_text('.mkt-tabelle'))
    pg.click('[data-filter-leeren]')
    pg.screenshot(path=os.path.join(SH, 'marketing_liste_1440.png'), full_page=False)

    pg.click('#mkt-tabs button[data-tab="kampagnen"]'); pg.wait_for_selector('.mkt-kampagne')
    kt = pg.inner_text('#tab-kampagnen')
    check('Kampagnen: Karte mit Ziel und Fortschritt', 'Grillsaison 2026' in kt and 'Mehr Grillpakete' in kt and '0 von 1 veröffentlicht' in kt, kt[:300])
    pg.click('[data-kampagne-neu]'); pg.fill('#kp-name', 'Weihnachtsbraten'); pg.fill('#kp-von', TAG(20)); pg.fill('#kp-bis', TAG(10)); pg.click('#kp-speichern')
    pg.wait_for_function("document.querySelector('#kp-meldung').textContent.includes('Ende')")
    check('Kampagnen-Dialog: Fehler vom Server sichtbar', 'vor dem Beginn' in pg.inner_text('#kp-meldung'))
    pg.fill('#kp-bis', TAG(40)); pg.click('#kp-speichern'); pg.wait_for_selector('#dlg-kampagne', state='hidden')
    check('Kampagne über die Oberfläche angelegt', 'Weihnachtsbraten' in pg.inner_text('#tab-kampagnen'))
    pg.screenshot(path=os.path.join(SH, 'marketing_kampagnen_1440.png'), full_page=False)
    # Kanal aus den Einstellungen entfernt: das Fenster zeigt ihn als „(entfernt)“, eine andere Änderung lässt Link und Kennzahlen stehen
    b4 = Bb.call('marketing_beitrag_save', {'felder': {'titel': 'Pin: Schmorbraten', 'kanaele': ['pinterest', 'facebook'], 'veroeffentlicht': {'pinterest': 'https://pin.example/12'}, 'ergebnisse': {'pinterest': ERG}}})[1]['beitrag']
    assert A.call('marketing_einstellungen_save', {'kanaele': [k for k in KAN if k['id'] != 'pinterest']})[0] == 200
    pg.reload(); pg.click('#mkt-tabs button[data-tab="liste"]'); pg.click(f'#tab-liste [data-oeffnen="{b4["id"]}"]'); pg.wait_for_selector('#dlg-beitrag[open]')
    check('entfernter Kanal im Beitragsfenster: gewählt und als „(entfernt)“ benannt, Link steht da', pg.is_checked('#bt-kanaele input[value="pinterest"]')
          and 'pinterest (entfernt)' in pg.inner_text('#bt-kanaele') and pg.locator('#bt-veroeff-felder [data-vk="pinterest"] [data-v="url"]').input_value() == 'https://pin.example/12', pg.inner_text('#bt-kanaele'))
    pg.locator('#bt-kanaele').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'marketing_kanal_entfernt_1440.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.locator('#bt-kanaele').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'marketing_kanal_entfernt_390.png')); pg.set_viewport_size({'width': 1440, 'height': 900})
    pg.fill('#bt-notizen', 'nur eine Notiz ergänzt'); pg.click('#bt-speichern'); pg.wait_for_selector('#bt-meldung.ok')
    b4_ = next(x for x in Bb.call('marketing_start')[1]['beitraege'] if x['id'] == b4['id'])
    check('… nur Notiz ergänzt: Kanal, Link und Kennzahlen bleiben', b4_['notizen'] == 'nur eine Notiz ergänzt' and b4_['kanaele'] == ['pinterest', 'facebook'] and b4_['veroeffentlicht'].get('pinterest') == 'https://pin.example/12'
          and b4_['ergebnisse'].get('pinterest') == ERG, {k: b4_[k] for k in ('kanaele', 'veroeffentlicht', 'ergebnisse')})
    pg.click('#bt-duplizieren'); pg.wait_for_function("document.querySelector('#bt-titel').value.endsWith('(Kopie)')")
    check('Kopie des Beitrags: ohne den entfernten Kanal', pg.locator('#bt-kanaele input[value="pinterest"]').count() == 0 and pg.is_checked('#bt-kanaele input[value="facebook"]'))
    A.call('marketing_einstellungen_save', {'kanaele': KAN}); A.call('marketing_beitrag_loeschen', {'id': b4['id']})
    pg.reload(); pg.click('#mkt-tabs button[data-tab="kampagnen"]'); pg.wait_for_selector('.mkt-kampagne')
    # inzwischen speichert Frieda dieselbe Kampagne
    kw_ = next(x for x in Bb.call('marketing_start')[1]['kampagnen'] if x['name'] == 'Weihnachtsbraten')
    pg.click(f'[data-kampagne="{kw_["id"]}"]'); pg.wait_for_selector('#dlg-kampagne[open]')
    assert F.call('marketing_kampagne_save', {**kw_, 'ziel': 'Ziel von Frieda'})[0] == 200
    pg.fill('#kp-name', 'Weihnachtsbraten 2'); pg.click('#kp-speichern'); pg.wait_for_selector('#kp-neu-laden')
    check('Kampagne inzwischen geändert: Hinweis mit Name, Fenster bleibt mit den eigenen Eingaben offen', 'Frieda Freigabe' in pg.inner_text('#kp-meldung') and pg.input_value('#kp-name') == 'Weihnachtsbraten 2'
          and next(x for x in Bb.call('marketing_start')[1]['kampagnen'] if x['id'] == kw_['id'])['ziel'] == 'Ziel von Frieda', pg.inner_text('#kp-meldung'))
    pg.screenshot(path=os.path.join(SH, 'marketing_kampagne_konflikt_1440.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.screenshot(path=os.path.join(SH, 'marketing_kampagne_konflikt_390.png')); pg.set_viewport_size({'width': 1440, 'height': 900})
    pg.click('#kp-neu-laden')
    check('… „Neue Fassung laden“ füllt das Fenster neu', pg.input_value('#kp-ziel') == 'Ziel von Frieda' and pg.input_value('#kp-name') == 'Weihnachtsbraten' and pg.locator('#kp-neu-laden').count() == 0)
    pg.fill('#kp-name', 'Weihnachtsbraten 2'); pg.click('#kp-speichern'); pg.wait_for_selector('#dlg-kampagne', state='hidden')
    kw_ = next(x for x in Bb.call('marketing_start')[1]['kampagnen'] if x['id'] == kw_['id'])
    check('… danach gespeichert, beide Änderungen da', (kw_['name'], kw_['ziel']) == ('Weihnachtsbraten 2', 'Ziel von Frieda'), kw_)
    ctx.close()

    # Administrator: Einstellungen; dunkles Design
    ctx, pg = anmelden('admin', PW, '198.51.100.2', thema='dark')
    pg.click('#mkt-tabs button[data-tab="einstellungen"]'); pg.wait_for_selector('#einst-form')
    check('Einstellungen: vier Listen', pg.locator('[data-liste]').count() == 4 and pg.locator('[data-liste="kanaele"] .mkt-einst-zeile').count() == 9)
    pg.click('[data-zeile-neu="formate"]'); pg.locator('[data-liste="formate"] .mkt-einst-zeile').last.locator('input[data-k="name"]').fill('Podcast')
    pg.click('#einst-speichern'); pg.wait_for_function("document.querySelector('#mkt-toast').textContent.includes('Einstellungen gespeichert')")
    check('Einstellungen über die Oberfläche gespeichert', 'podcast' in [f['id'] for f in A.call('marketing_start')[1]['einstellungen']['formate']])
    e1 = A.call('marketing_start')[1]['einstellungen']
    assert A.call('marketing_einstellungen_save', {'kanaele': e1['kanaele'] + [{'name': 'Threads'}]})[0] == 200
    pg.locator('[data-liste="saeulen"] input[data-k="name"]').first.fill('Produkt'); pg.click('#einst-speichern'); pg.wait_for_selector('#einst-neu-laden')
    check('Einstellungen inzwischen geändert: Hinweis, nichts überschrieben, eigene Eingabe bleibt stehen', 'Administrator' in pg.inner_text('#einst-meldung')
          and 'Threads' in [x['name'] for x in A.call('marketing_start')[1]['einstellungen']['kanaele']] and pg.locator('[data-liste="saeulen"] input[data-k="name"]').first.input_value() == 'Produkt')
    pg.locator('#einst-meldung').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'marketing_einstellungen_konflikt_1440.png'))
    pg.click('#einst-neu-laden'); pg.wait_for_function("[...document.querySelectorAll('[data-liste=kanaele] input[data-k=name]')].some((x) => x.value === 'Threads')")
    check('… „Neue Fassung laden“ zeigt den neuen Kanal', pg.locator('#einst-neu-laden').count() == 0)
    A.call('marketing_einstellungen_save', {'kanaele': e1['kanaele']}); pg.reload(); pg.click('#mkt-tabs button[data-tab="einstellungen"]'); pg.wait_for_selector('#einst-form')
    bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    check('dunkles Design', bg == 'rgb(18, 16, 17)', bg)
    pg.screenshot(path=os.path.join(SH, 'marketing_einstellungen_dunkel_1440.png'), full_page=False)
    pg.click('#mkt-tabs button[data-tab="uebersicht"]')
    pg.screenshot(path=os.path.join(SH, 'marketing_uebersicht_dunkel_1440.png'), full_page=True)
    ctx.close()

    # Doppelklicks, verspätete Antworten, Eingaben in Arbeit (R2A-24, R2A-26 bis R2A-28)
    ctx, pg = anmelden('admin', PW, '198.51.100.2')
    alle = lambda t: [x for x in A.call('marketing_start')[1]['beitraege'] if x['titel'] == t]   # noqa: E731
    fertig = lambda sel, t: pg.wait_for_function('([s, t]) => document.querySelector(s).textContent.includes(t)', arg=[sel, t])   # noqa: E731

    def langsam():   # jede Antwort der nächsten Speicheranfragen erst auf Zuruf
        halten = []
        pg.route('**/api/?action=marketing_beitrag_save', lambda x: halten.append(x))
        return halten

    def frei(halten):
        for x in halten:
            with pg.expect_response(lambda y: y.request == x.request):
                x.continue_()
        pg.unroute('**/api/?action=marketing_beitrag_save')
        pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")

    pg.fill('#idee-titel', 'Doppelte Idee'); pg.dblclick('#idee-form button[type="submit"]'); fertig('#mkt-toast', 'Idee gespeichert')
    check('Doppelklick bei „Idee festhalten“: eine Idee, Feld leer', len(alle('Doppelte Idee')) == 1 and pg.input_value('#idee-titel') == '', len(alle('Doppelte Idee')))
    pg.click('#mkt-neu'); pg.fill('#bt-titel', 'Doppelter Beitrag'); pg.dblclick('#bt-schritte [data-status="planung"]'); fertig('#bt-meldung', 'Gespeichert')
    check('Doppelklick auf „Planung starten“ bei neuem Beitrag: ein Beitrag', [x['status'] for x in alle('Doppelter Beitrag')] == ['planung'], len(alle('Doppelter Beitrag')))
    pg.dblclick('#bt-schritte [data-status="produktion"]'); fertig('#bt-status', 'In Produktion')
    check('Doppelklick auf „In Produktion“: kein Konflikt mit sich selbst', pg.is_hidden('#bt-konflikt') and alle('Doppelter Beitrag')[0]['status'] == 'produktion')
    pg.fill('#bt-kommentar', 'Bitte prüfen'); pg.dblclick('#bt-kommentar-add'); pg.wait_for_selector('#bt-kommentare li:has-text("Bitte prüfen")')
    check('Doppelklick auf „Kommentar“: ein Kommentar', len(alle('Doppelter Beitrag')[0]['kommentare']) == 1 and pg.locator('#bt-kommentare li').count() == 1)
    # während des Speicherns weitertippen
    halten = langsam()
    pg.fill('#bt-hook', 'Erster Teil'); pg.click('#bt-speichern'); pg.press('#bt-hook', 'End'); pg.keyboard.type(' und zweiter Teil')
    frei(halten); fertig('#bt-meldung', 'Gespeichert')
    check('Während des Speicherns weitergetippt: die Eingabe bleibt', pg.input_value('#bt-hook') == 'Erster Teil und zweiter Teil' and alle('Doppelter Beitrag')[0]['hook'] == 'Erster Teil', pg.input_value('#bt-hook'))
    pg.click('#bt-speichern')
    pg.wait_for_function("!document.querySelector('#bt-speichern').disabled")
    check('… und lässt sich ohne Konflikt speichern', pg.is_hidden('#bt-konflikt') and alle('Doppelter Beitrag')[0]['hook'] == 'Erster Teil und zweiter Teil')
    # Antwort kommt, wenn schon ein anderer Beitrag offen ist
    halten = langsam()
    pg.fill('#bt-hook', 'Dritter Teil'); pg.click('#bt-speichern'); pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.click('#bt-verwerfen-ja'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    pg.click('#mkt-neu'); pg.fill('#bt-titel', 'Der nächste Beitrag'); frei(halten)
    check('Fenster gewechselt, bevor gespeichert war: der neue Beitrag bleibt offen, der alte ist gespeichert', pg.input_value('#bt-titel') == 'Der nächste Beitrag' and alle('Doppelter Beitrag')[0]['hook'] == 'Dritter Teil', pg.input_value('#bt-titel'))
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.click('#bt-verwerfen-ja'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    # Kennzahl mit Tausenderpunkt
    s_ = alle('Doppelter Beitrag')[0]
    for status_ in ('freigabe', 'geplant', 'veroeffentlicht'):
        st, r = A.call('marketing_beitrag_save', {'id': s_['id'], 'rev': s_['rev'], 'felder': {'kanaele': ['instagram'], 'veroeffentlichung': f'{HEUTE.year + 1}-01-04'} if status_ == 'freigabe' else {}, 'status': status_})
        assert st == 200, r
        s_ = r['beitrag']
    pg.reload(); pg.click('#mkt-tabs button[data-tab="liste"]')
    check('Liste: Termin im nächsten Jahr mit Jahreszahl', f'04.01.{HEUTE.year + 1}' in pg.locator(f'#tab-liste tr:has([data-oeffnen="{s_["id"]}"])').inner_text(), pg.locator(f'#tab-liste tr:has([data-oeffnen="{s_["id"]}"])').inner_text())
    pg.click(f'#tab-liste [data-oeffnen="{s_["id"]}"]'); pg.locator('[data-v="reichweite"]').press_sequentially('1.234.567'); pg.locator('[data-v="interaktionen"]').press_sequentially('12.500')
    pg.click('#bt-speichern'); fertig('#bt-meldung', 'Gespeichert')
    check('Kennzahlen mit Tausenderpunkt getippt: vollständig gespeichert', alle('Doppelter Beitrag')[0]['ergebnisse']['instagram'] == {'reichweite': 1234567, 'interaktionen': 12500, 'aufrufe': None}, alle('Doppelter Beitrag')[0]['ergebnisse'])
    # Links und Kennzahlen in Arbeit: ein Kommentar oder eine fremde Fassung dazwischen lässt sie stehen, wenn danach ein Kanal dazukommt
    feld_v = lambda n, kanal='instagram': pg.locator(f'#bt-veroeff-felder [data-vk="{kanal}"] [data-v="{n}"]')   # noqa: E731
    kanal_an = lambda k: pg.locator(f'#bt-kanaele input[value="{k}"]').check(force=True)   # noqa: E731
    feld_v('url').fill('https://www.instagram.com/p/spaeter/'); feld_v('aufrufe').fill('777')
    pg.fill('#bt-kommentar', 'Zahlen folgen'); pg.click('#bt-kommentar-add'); pg.wait_for_selector('#bt-kommentare li:has-text("Zahlen folgen")')
    kanal_an('facebook'); pg.wait_for_selector('#bt-veroeff-felder [data-vk="facebook"]')
    check('Link und Kennzahl getippt, Kommentar gesendet, Kanal ergänzt: beides steht noch da', (feld_v('url').input_value(), feld_v('aufrufe').input_value()) == ('https://www.instagram.com/p/spaeter/', '777'),
          (feld_v('url').input_value(), feld_v('aufrufe').input_value()))
    pg.click('#bt-speichern'); fertig('#bt-meldung', 'Gespeichert')
    s_ = alle('Doppelter Beitrag')[0]
    check('… und wird gespeichert', s_['veroeffentlicht'] == {'instagram': 'https://www.instagram.com/p/spaeter/'} and s_['ergebnisse']['instagram']['aufrufe'] == 777, (s_['veroeffentlicht'], s_['ergebnisse']))
    feld_v('aufrufe').fill('888')
    assert F.call('marketing_beitrag_save', {'id': s_['id'], 'rev': s_['rev'], 'felder': {'ergebnisse': {**s_['ergebnisse'], 'instagram': {**s_['ergebnisse']['instagram'], 'reichweite': 2000000}}}})[0] == 200
    pg.click('#bt-speichern'); pg.wait_for_selector('#bt-neu-laden')
    kanal_an('linkedin'); pg.wait_for_selector('#bt-veroeff-felder [data-vk="linkedin"]')
    check('Inzwischen fremd geändert, danach Kanal ergänzt: die eigene Kennzahl steht noch da', feld_v('aufrufe').input_value() == '888', feld_v('aufrufe').input_value())
    pg.click('#bt-neu-laden')
    check('… „Neue Fassung laden“ zeigt die gespeicherten Zahlen', (feld_v('aufrufe').input_value(), feld_v('reichweite').input_value()) == ('777', '2000000'), (feld_v('aufrufe').input_value(), feld_v('reichweite').input_value()))
    feld_v('aufrufe').fill('999'); pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.click('#bt-verwerfen-ja'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    pg.click(f'#tab-liste [data-oeffnen="{s_["id"]}"]'); pg.wait_for_selector('#dlg-beitrag[open]')
    check('Verworfene Kennzahl kommt beim nächsten Öffnen nicht zurück', feld_v('aufrufe').input_value() == '777', feld_v('aufrufe').input_value())
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    # Beitrag ansehen und schließen lässt Eingaben auf der Seite stehen
    pg.click('#mkt-tabs button[data-tab="uebersicht"]'); pg.fill('#idee-titel', 'Noch nicht gespeichert')
    pg.click('#mkt-neu'); pg.fill('#bt-titel', 'Beitrag neben der Idee'); pg.click('#bt-speichern'); fertig('#bt-meldung', 'Gespeichert')
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    check('Getippte Idee bleibt, wenn ein Beitrag geöffnet, gespeichert und geschlossen wird', pg.input_value('#idee-titel') == 'Noch nicht gespeichert')
    pg.fill('#idee-titel', '')
    pg.click('#mkt-tabs button[data-tab="einstellungen"]'); pg.click('[data-zeile-neu="kanaele"]'); pg.locator('[data-liste="kanaele"] .mkt-einst-zeile').last.locator('input[data-k="name"]').fill('Neuer Kanal')
    pg.click('#mkt-neu'); pg.fill('#bt-titel', 'Beitrag neben den Einstellungen'); pg.click('#bt-speichern'); fertig('#bt-meldung', 'Gespeichert')
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    check('Einstellungen in Arbeit bleiben ebenso stehen', pg.locator('[data-liste="kanaele"] .mkt-einst-zeile').last.locator('input[data-k="name"]').input_value() == 'Neuer Kanal')
    # Statusfilter der Liste gilt nicht im Kalender
    st, r = A.call('marketing_beitrag_save', {'felder': {'titel': 'Heute im Kalender', 'veroeffentlichung': HEUTE.isoformat()}}); heute_ = r['beitrag']
    st, r = A.call('marketing_beitrag_save', {'felder': {'titel': 'Heute verworfen', 'veroeffentlichung': HEUTE.isoformat()}}); assert A.call('marketing_beitrag_save', {'id': r['beitrag']['id'], 'rev': r['beitrag']['rev'], 'felder': {}, 'status': 'verworfen'})[0] == 200
    pg.reload(); pg.click('#mkt-tabs button[data-tab="liste"]'); pg.select_option('#tab-liste [data-f="status"]', 'verworfen'); pg.click('#mkt-tabs button[data-tab="kalender"]'); pg.wait_for_selector('.mkt-monat')
    check('Kalender: Statusfilter der Liste blendet nichts aus, Verworfenes bleibt draußen, kein „Filter zurücksetzen“ ohne Filter', pg.locator('.mkt-chip:has-text("Heute im Kalender")').count() == 1
          and pg.locator('.mkt-chip:has-text("Heute verworfen")').count() == 0 and pg.locator('#tab-kalender [data-filter-leeren]').count() == 0)
    # Ziehen abgebrochen, danach etwas anderes auf einen Tag gezogen: der Beitrag bleibt, wo er ist
    anfragen = []
    pg.on('request', lambda x: anfragen.append(x.url) if 'marketing_beitrag_save' in x.url else None)
    pg.evaluate("""([id, tag]) => {
        const los = (el, art) => el.dispatchEvent(new DragEvent(art, { bubbles: true, cancelable: true, dataTransfer: new DataTransfer() }));
        const chip = document.querySelector(`.mkt-chip[data-zieh="${id}"]`), ziel = [...document.querySelectorAll('.mkt-tag[data-tag]')].find((x) => x.dataset.tag !== tag);
        los(chip, 'dragstart'); los(chip, 'dragend'); los(ziel, 'dragover'); los(ziel, 'drop');
      }""", [heute_['id'], HEUTE.isoformat()])
    pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    check('Kalender: nach abgebrochenem Ziehen verschiebt das nächste Ablegen nichts', not anfragen and alle('Heute im Kalender')[0]['veroeffentlichung'] == HEUTE.isoformat(), anfragen)
    ctx.close()

    # nur ansehen
    ctx, pg = anmelden('vera', 'Leserin-Zugang-1', '198.51.100.3')
    check('nur ansehen: kein „+ Beitrag“, keine Idee-Eingabe', pg.is_hidden('#mkt-neu') and pg.locator('#idee-form').count() == 0)
    pg.click('.mkt-zeilen .mkt-titelknopf >> nth=0'); pg.wait_for_selector('#dlg-beitrag[open]')
    check('nur ansehen: Felder gesperrt, kein Speichern', pg.is_disabled('#bt-titel') and pg.is_disabled('#bt-text') and pg.is_hidden('#bt-speichern')
          and pg.locator('#bt-schritte button').count() == 0)
    ctx.close()

    # Handy
    ctx, pg = anmelden('bert', 'Bearbeiter-Zugang-1', '198.51.100.4', breite=390, hoehe=844)
    check('390 px: Übersicht ohne seitliches Scrollen', pg.evaluate("document.documentElement.scrollWidth") <= 390, pg.evaluate("document.documentElement.scrollWidth"))
    pg.screenshot(path=os.path.join(SH, 'marketing_uebersicht_390.png'), full_page=True)
    pg.click('#mkt-tabs button[data-tab="kalender"]'); pg.wait_for_selector('.mkt-agenda')
    check('390 px: Kalender als Tagesliste, ohne seitliches Scrollen', pg.evaluate("document.documentElement.scrollWidth") <= 390)
    pg.screenshot(path=os.path.join(SH, 'marketing_kalender_390.png'), full_page=True)
    # Die Tagesliste zeigt nur den laufenden Monat; die Testbeiträge liegen 1–6 Tage nach heute, am Monatsende also im nächsten
    if pg.locator('.mkt-agenda .mkt-chip').count() == 0:
        pg.click('[data-kal="vor"]'); pg.wait_for_selector('.mkt-agenda .mkt-chip')
    pg.click('.mkt-agenda .mkt-chip >> nth=0'); pg.wait_for_selector('#dlg-beitrag[open]')
    check('390 px: Beitrag passt in die Breite', pg.evaluate("document.querySelector('#dlg-beitrag').scrollWidth <= document.querySelector('#dlg-beitrag').clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'marketing_beitrag_390.png'), full_page=False)
    pg.click('#dlg-beitrag .mkt-dfuss [data-schliessen]'); pg.wait_for_selector('#dlg-beitrag', state='hidden')
    pg.click('#mkt-tabs button[data-tab="board"]'); pg.wait_for_selector('.mkt-board')
    check('390 px: Board scrollt nur in sich', pg.evaluate("document.documentElement.scrollWidth") <= 390)
    pg.screenshot(path=os.path.join(SH, 'marketing_board_390.png'), full_page=False)
    ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
