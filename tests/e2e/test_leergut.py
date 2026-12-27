"""Leergut (Modul leergut, Oberfläche leergut.intern unter /module/leergut/) – Leergutkonten und Abstimmung.

Geprüft: Register (fertig und produktiv unter leergut.dashboard-stafl.de, Kachel verfügbar, ohne Testfreigabe erreichbar); Rechte serverseitig (GR-103): ohne
Anmeldung, ohne Leergut-Recht, nur ansehen, buchen, verwalten; ohne CSRF, GET auf schreibende Aktion; Grundwerte der
Lademittel (E2 5,50 €, H1 36,00 €); Partner (Pflichtfelder, doppelt, Art, Firma, Frist, E-Mail, Lademittel, ändern mit
Stand, veralteter Stand 409, deaktivieren); Bewegungen (Fehlerfälle, Vorzeichen Abgang +/Zugang −, Sortierung, stornieren
nur mit Grund, nicht doppelt, storniert zählt nicht, nie gelöscht); Abstimmungen (Frist aus Eingang + Tage des Partners,
Differenz zum eigenen Saldo zum Stichtag, Schnappschuss, Status mit Verlauf, veralteter Stand 409, Ampel, überfällig,
bestätigter Stand und „davon offen“ je Konto); Dachser-Abschreibungen (Fehlerfälle, Status mit Verlauf); Inventur;
Bilanz zum Stichtag (je Firma, Inventur, Wert, unvollständige Werte); CSV (BOM, keine Formeln, Protokoll); Lademittel
(umbenennen, Wert, neu, nicht entfernbar, deaktivieren); Datenpaket (Rechte, Vorschau mit Fehlern je Zeile, nichts
übernommen bei Fehlern, nur in leeres Modul oder mit „ersetzen“, Schnappschuss); WinAB-Bericht „Lademittelbewegungen Kunden“
(Rechte, Fehler je Beleg, Vorschau schreibt nichts, Kundenkonten mit Nummer im Namen, Kundennummer am Partner eindeutig und
nur Ziffern, Vorzeichen, Gutschrift als Abholung, erneuter Bericht unverändert, geändert → storniert und neu, fehlend →
ausgeglichen, nur Zeitraum und Kunden des Berichts; in der Oberfläche eine erfundene .XLS im WinAB-Aufbau: Sammelrechnungen,
Karton, Offerten und reiner Tausch weggelassen, Kunden zusammengefasst in Übersicht und Bilanz); Leergut bei Kunden (letzte
Lieferung und Rückgabe aus Buchungen und Bericht, unbekannt bei älteren WinAB-Buchungen, frühere Berichte bleiben gültig,
Abholliste als CSV mit Rechten, Übersicht nach Wert mit Ampel, Konten nach Wert); Dachser-Liste „Unterkonto-Vorspediteur“
(Rechte, Fälle je Sendung, REWE nur H1, mehrfach, unbekanntes Packmittel, Summe = Saldo laut Dachser, schon erfasst, ergänzt,
andere Menge, abgeschlossener Fall, .eml mit quoted-printable/ISO-8859-1, unlesbares Datum, überlange Zeile: langer Absatz
ohne Fall wird übergangen, überlange Fallzeile kommt als Fehler „Zeile zu lang“ zurück und die Antwort kommt in Sekunden
statt Minuten; Dialog mit Datei, 390 px); Protokoll; Oberfläche (Übersicht,
Konto mit Saldo-Karten und Journal, Eingabemasken für Bewegung, Auszug, Abschreibung, Inventur, Partner, Lademittel,
Import der Datei, nur ansehen; 1280 und 390 px, hell und dunkel, keine JavaScript-Fehler). Nur erfundene Testdaten.
"""
import datetime
import json
import os
import tempfile
import time

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
HIER = os.path.dirname(os.path.abspath(__file__))
PAKET_DATEI = os.path.join(HIER, '..', 'fixtures', 'leergut', 'datenpaket.json')
res = []
fehler = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i else ''))


A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
NUTZER = (('lea', 'Lea Lesen', 'viewer', 'Leserin-Konto-12', {'grant': ['leergut.sehen']}),
          ('bea', 'Bea Buchen', 'editor', 'Buchung-Konto-34', {'grant': ['leergut.bearbeiten']}),
          ('vera', 'Vera Verwalten', 'editor', 'Verwalt-Konto-56', {'grant': ['leergut.verwalten']}),
          ('otto', 'Otto Ohne', 'editor', 'Ohne-Konto-78', {}))
for u, n, r, p, extra in NUTZER:
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
K = {}
for i, (u, _, _, p, _) in enumerate(NUTZER):
    K[u] = Client(f'198.51.100.{10 + i}'); K[u].call('login', {'username': u, 'password': p})
L, Bb, V, O, N = K['lea'], K['bea'], K['vera'], K['otto'], Client('198.51.100.20')

# ── Register und Freigabe ──
mod = {m['id']: m for m in A.call('module_status')[1]['module']}['leergut']
ob = mod['oberflaechen'][0]
check('Register: Leergut fertig und produktiv (Auftrag des Inhabers 29.10.2026), Adresse leergut.dashboard-stafl.de/module/leergut/',
      ob['entwicklung'] == 'fertig' and ob['freigabe'] == 'produktiv' and ob['adresse'] == 'https://leergut.dashboard-stafl.de/module/leergut/', ob)
check('Kachel: verfügbar, Ziel leergut.intern', mod['kachel']['status'] == 'verfuegbar' and mod['kachel']['zugang'] is True and mod['kachel']['ziel'] == 'leergut.intern', mod['kachel'])
check('produktiv ohne Testfreigabe: Administrator erreicht das Modul', A.call('leergut_start')[0] == 200)

# ── Rechte ──
check('ohne Anmeldung: kein Zugang (401/404)', N.call('leergut_start')[0] in (401, 404))
check('ohne Leergut-Recht (nur Modulzugang der Rolle): 403', O.call('leergut_start')[0] == 403)
st, r = L.call('leergut_start')
check('Ansehen: Start ok, ohne Bearbeiten und Verwalten, leer', st == 200 and r['rechte'] == {'bearbeiten': False, 'verwalten': False} and r['leer'] is True, r)
check('Grundwerte Lademittel: E2 5,50 €, H1 36,00 €, neun Arten (mit Karton und WK2-Kiste aus WinAB)',
      [x['id'] for x in r['lademittel']] == ['e2', 'h1', 'eu', 'haken', 'e1', 'be2', 'kuebel', 'karton', 'wk2']
      and r['lademittel'][0]['wert'] == 5.5 and r['lademittel'][1]['wert'] == 36.0 and r['lademittel'][2]['wert'] is None, r['lademittel'])
check('WinAB-Stammdaten: Nummer und Kurzbezeichnung wie in WinAB („Lademittel suchen“), E1 und Blaue E2 ohne Nummer',
      {x['id']: (x.get('winabNr', ''), x.get('kurz', '')) for x in r['lademittel']} == {'e2': ('1', 'E2'), 'h1': ('2', 'H1'), 'kuebel': ('3', 'KÜ'), 'eu': ('4', 'EU'),
      'karton': ('5', 'KT'), 'haken': ('6', 'EH'), 'wk2': ('7', 'WK2'), 'e1': ('', ''), 'be2': ('', '')}, r['lademittel'])
check('Karton angelegt, aber inaktiv (kein Leergut); WK2-Kiste aktiv', {x['id']: x['aktiv'] for x in r['lademittel']}['karton'] is False
      and {x['id']: x['aktiv'] for x in r['lademittel']}['wk2'] is True and [x['name'] for x in r['lademittel'] if x['id'] == 'wk2'] == ['WK2-Kiste'])
check('Buchen: bearbeiten ja, verwalten nein', Bb.call('leergut_start')[1]['rechte'] == {'bearbeiten': True, 'verwalten': False})
check('Verwalten: beides', V.call('leergut_start')[1]['rechte'] == {'bearbeiten': True, 'verwalten': True})

# ── Partner ──
P1 = {'name': 'Test-Spedition Nord', 'art': 'spedition', 'mandant': 'standard', 'kontoNr': '4711', 'fristTage': 14, 'email': 'leergut@example.invalid',
      'ansprechpartner': 'Frau Muster', 'lieferanten': 'Lieferant A, Lieferant B', 'lademittel': ['e2', 'h1', 'eu']}
check('Partner anlegen nur mit „verwalten“ (Buchen 403)', Bb.call('leergut_partner_save', P1)[0] == 403)
for name, b in (('ohne Name', {'name': ''}), ('Art unbekannt', {'art': 'freund'}), ('Firma unbekannt', {'mandant': 'xyz'}), ('Frist 100 Tage', {'fristTage': 100}),
                ('Frist Text', {'fristTage': 'bald'}), ('E-Mail ungültig', {'email': 'kein-at'}), ('Lademittel leer', {'lademittel': []}),
                ('Lademittel unbekannt', {'lademittel': ['zz']}), ('Name zu lang', {'name': 'x' * 101})):
    st, r = V.call('leergut_partner_save', {**P1, **b})
    check(f'Partner: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = V.call('leergut_partner_save', P1)
p1 = r.get('partner', {})
check('Partner angelegt (Kennung, Stand 1, Lademittel)', st == 200 and p1['id'].startswith('p') and p1['rev'] == 1 and p1['lademittel'] == ['e2', 'h1', 'eu']
      and p1['erstellt']['von'] == 'Vera Verwalten', r)
check('Partner doppelt (Groß/Klein egal) → 422', V.call('leergut_partner_save', {**P1, 'name': 'test-spedition nord'})[0] == 422)
st, r = V.call('leergut_partner_save', {'name': 'Kühlhaus Süd', 'art': 'kuehlhaus', 'mandant': 'matthies', 'fristTage': '', 'lademittel': ['e2', 'h1']})
p2 = r.get('partner', {})
check('zweiter Partner (Firma Matthies, ohne Frist = 0)', st == 200 and p2['mandant'] == 'matthies' and p2['fristTage'] == 0, r)
st, r = V.call('leergut_partner_save', {**P1, 'id': p1['id'], 'rev': 1, 'notiz': 'Abholung nur Mo–Fr'})
check('Partner ändern mit Stand', st == 200 and r['partner']['rev'] == 2 and r['partner']['notiz'] == 'Abholung nur Mo–Fr', r)
check('Partner: veralteter Stand 409', V.call('leergut_partner_save', {**P1, 'id': p1['id'], 'rev': 1})[0] == 409)
check('Partner: unbekannte Kennung 404', V.call('leergut_partner_save', {**P1, 'id': 'pnix', 'rev': 1})[0] == 404)

# ── Bewegungen ──
BW = {'partner': p1['id'], 'datum': '2026-01-10', 'typ': 'bewegung', 'abgang': {'e2': 10}, 'zugang': {'h1': 2}, 'beleg': 'LS-1001', 'text': 'Anlieferung'}
check('Bewegung: nur ansehen 403', L.call('leergut_bewegung_save', BW)[0] == 403)
csrf = Bb.csrf; Bb.csrf = ''
check('Bewegung ohne CSRF: 403', Bb.call('leergut_bewegung_save', BW)[0] == 403)
Bb.csrf = csrf
check('schreibende Aktion per GET: 405', Bb.call('leergut_bewegung_save')[0] == 405)
check('Bewegung: unbekannter Partner 404', Bb.call('leergut_bewegung_save', {**BW, 'partner': 'pnix'})[0] == 404)
for name, b in (('ohne Datum', {'datum': ''}), ('Datum 31.02.', {'datum': '2026-02-31'}), ('Datum deutsch', {'datum': '10.01.2026'}),
                ('negative Menge', {'abgang': {'e2': -3}}), ('Kommazahl', {'abgang': {'e2': 2.5}}), ('Text statt Zahl', {'zugang': {'h1': 'zwei'}}),
                ('unbekanntes Lademittel', {'abgang': {'zz': 1}}), ('keine Menge', {'abgang': {}, 'zugang': {'e2': 0}}), ('Art unbekannt', {'typ': 'geschenk'}),
                ('zu große Menge', {'abgang': {'e2': 2000000}}), ('Kommazahl als Text mit Punkt „2.5“', {'abgang': {'e2': '2.5'}})):
    st, r = Bb.call('leergut_bewegung_save', {**BW, **b})
    check(f'Bewegung: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = Bb.call('leergut_bewegung_save', BW)
b1 = r.get('bewegung', {})
check('Bewegung gebucht (Abgang/Zugang, Herkunft von Hand, Name)', st == 200 and b1['abgang'] == {'e2': 10} and b1['zugang'] == {'h1': 2}
      and b1['quelle'] == 'hand' and b1['erfasst']['von'] == 'Bea Buchen' and b1['storno'] is None, r)
st, r = Bb.call('leergut_bewegung_save', {**BW, 'datum': '2026-02-01', 'abgang': {}, 'zugang': {'e2': '30'}, 'beleg': 'LS-1002'})
b2 = r.get('bewegung', {})
check('zweite Bewegung (Menge als Text „30“)', st == 200 and b2['zugang'] == {'e2': 30}, r)
st, r = Bb.call('leergut_bewegung_save', {**BW, 'datum': '2025-12-31', 'typ': 'anfang', 'abgang': {'eu': 5}, 'zugang': {}, 'beleg': '', 'text': 'Übernahme'})
b0 = r.get('bewegung', {})
check('Anfangsbestand', st == 200 and b0['typ'] == 'anfang', r)
st, k = L.call('leergut_konto&partner=' + p1['id'])
check('Konto: Bewegungen nach Datum', st == 200 and [b['id'] for b in k['bewegungen']] == [b0['id'], b1['id'], b2['id']], k)
konto = {x['id']: x for x in L.call('leergut_start')[1]['konten']}[p1['id']]
check('Saldo: + Abgang, − Zugang (E2 10 − 30 = −20, H1 −2, EU +5)', konto['saldo'] == {'e2': -20, 'h1': -2, 'eu': 5} and konto['letzteBewegung'] == '2026-02-01'
      and konto['bewegungen'] == 3, konto)
check('Stornieren ohne Grund → 422', Bb.call('leergut_bewegung_storno', {'id': b2['id'], 'grund': ''})[0] == 422)
check('Stornieren: nur ansehen 403', L.call('leergut_bewegung_storno', {'id': b2['id'], 'grund': 'Fehler'})[0] == 403)
st, r = Bb.call('leergut_bewegung_storno', {'id': b2['id'], 'grund': 'doppelt erfasst'})
check('storniert mit Grund und Name', st == 200 and r['bewegung']['storno']['grund'] == 'doppelt erfasst' and r['bewegung']['storno']['von'] == 'Bea Buchen', r)
check('nicht doppelt stornieren (409)', Bb.call('leergut_bewegung_storno', {'id': b2['id'], 'grund': 'nochmal'})[0] == 409)
check('Stornieren: unbekannt 404', Bb.call('leergut_bewegung_storno', {'id': 'bnix', 'grund': 'x'})[0] == 404)
st, k = L.call('leergut_konto&partner=' + p1['id'])
konto = {x['id']: x for x in L.call('leergut_start')[1]['konten']}[p1['id']]
check('storniert bleibt sichtbar, zählt aber nicht (E2 +10)', len(k['bewegungen']) == 3 and konto['saldo'] == {'e2': 10, 'h1': -2, 'eu': 5} and konto['bewegungen'] == 2, konto)
Bb.call('leergut_bewegung_save', {**BW, 'datum': '2026-03-05', 'abgang': {}, 'zugang': {'e2': 4}, 'beleg': 'LS-1003'})

# ── Abstimmungen ──
AB = {'partner': p1['id'], 'stichtag': '2026-01-31', 'eingang': '2026-02-10', 'saldo': {'e2': 8, 'h1': -2, 'eu': 5}, 'quelle': 'Mail vom 10.02.', 'notiz': ''}
check('Auszug: nur ansehen 403', L.call('leergut_abstimmung_save', AB)[0] == 403)
for name, b in (('ohne Stichtag', {'stichtag': ''}), ('Eingang vor Stichtag', {'eingang': '2026-01-01'}), ('Saldo Text', {'saldo': {'e2': 'acht'}}),
                ('Status unbekannt', {'status': 'egal'}), ('unbekanntes Lademittel', {'saldo': {'zz': 1}})):
    st, r = Bb.call('leergut_abstimmung_save', {**AB, **b})
    check(f'Auszug: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = Bb.call('leergut_abstimmung_save', AB)
a1 = r.get('abstimmung', {})
check('Auszug erfasst: Frist = Eingang + 14 Tage, Status offen, negativer Saldo erlaubt', st == 200 and a1['fristBis'] == '2026-02-24' and a1['status'] == 'offen'
      and a1['saldo'] == {'e2': 8, 'h1': -2, 'eu': 5}, r)
check('Schnappschuss und Differenz zum eigenen Saldo zum Stichtag (E2 8 statt 10 → −2)', a1['eigen'] == {'e2': 10, 'h1': -2, 'eu': 5} and a1['differenz'] == {'e2': -2}, a1)
check('Ampel rot: Frist abgelaufen (gilt beim Partner als anerkannt)', a1['ampel'] == 'rot' and a1['restTage'] < 0, a1)
check('Verlauf: erfasst', a1['verlauf'][0]['was'] == 'erfasst (Offen)' and a1['verlauf'][0]['von'] == 'Bea Buchen', a1['verlauf'])
konto = {x['id']: x for x in L.call('leergut_start')[1]['konten']}[p1['id']]
check('Konto: eine offene, überfällige Abstimmung, Differenz', konto['abstimmungenOffen'] == 1 and konto['ueberfaellig'] == 1
      and konto['letzteAbstimmung']['differenz'] == {'e2': -2}, konto)
st, r = Bb.call('leergut_abstimmung_save', {**AB, 'id': a1['id'], 'rev': a1['rev'], 'status': 'widersprochen', 'notiz': 'LS-1001 nicht verbucht'})
check('Widersprochen: Status im Verlauf', st == 200 and r['abstimmung']['status'] == 'widersprochen' and r['abstimmung']['verlauf'][-1]['was'] == 'Status: Offen → Widersprochen'
      and r['abstimmung']['ampel'] == '', r)
check('Auszug: veralteter Stand 409 mit aktuellem Eintrag', (lambda s_r: s_r[0] == 409 and s_r[1]['eintrag']['status'] == 'widersprochen')(Bb.call('leergut_abstimmung_save', {**AB, 'id': a1['id'], 'rev': a1['rev']})))
st, r = Bb.call('leergut_abstimmung_save', {**AB, 'stichtag': '2026-02-28', 'eingang': '2026-03-02', 'saldo': {'e2': 10, 'h1': -2, 'eu': 5}, 'status': 'bestaetigt'})
check('zweiter Auszug sofort bestätigt (keine Differenz)', st == 200 and not r['abstimmung']['differenz'] and r['abstimmung']['status'] == 'bestaetigt', r)
konto = {x['id']: x for x in L.call('leergut_start')[1]['konten']}[p1['id']]
check('Konto: bestätigter Stand 28.02. und „davon offen“ seither (E2 −4)', konto['bestaetigt'] == {'stichtag': '2026-02-28', 'saldo': {'e2': 10, 'h1': -2, 'eu': 5}}
      and konto['offenSeitBestaetigung'] == {'e2': -4} and konto['saldo'] == {'e2': 6, 'h1': -2, 'eu': 5} and konto['abstimmungenOffen'] == 0, konto)
st, r = Bb.call('leergut_abstimmung_save', {'partner': p2['id'], 'stichtag': '2026-10-01', 'eingang': '2099-01-01', 'saldo': {'e2': -3}})
check('Partner ohne Frist: keine Frist, keine Ampel', st == 200 and r['abstimmung']['fristBis'] == '' and r['abstimmung']['ampel'] == '', r)
st, r = Bb.call('leergut_abstimmung_save', {**AB, 'stichtag': '2026-03-31', 'eingang': '2099-01-01', 'saldo': {}, 'fristBis': '2099-01-15'})
check('Frist von Hand, Ampel grün', st == 200 and r['abstimmung']['fristBis'] == '2099-01-15' and r['abstimmung']['ampel'] == 'gruen', r)
BW2 = {'partner': p2['id'], 'typ': 'bewegung', 'zugang': {}, 'text': ''}
Bb.call('leergut_bewegung_save', {**BW2, 'datum': '2026-10-20', 'abgang': {'e2': 10}, 'beleg': 'LS-2001'})
AB2 = {'partner': p2['id'], 'stichtag': '2026-10-31', 'eingang': '2026-11-02', 'saldo': {'e2': 10}}
a3 = Bb.call('leergut_abstimmung_save', AB2)[1]['abstimmung']
Bb.call('leergut_bewegung_save', {**BW2, 'datum': '2026-10-28', 'abgang': {'e2': 5}, 'beleg': 'LS-2002'})   # später erfasst, zurückdatiert
st, r = Bb.call('leergut_abstimmung_save', {**AB2, 'id': a3['id'], 'rev': a3['rev'], 'status': 'widersprochen'})
a3b = r.get('abstimmung', {})
check('Schnappschuss bleibt beim Ändern des Status (GR-106): eigen E2 10 wie bei Erfassung, heute 15', st == 200 and a3['eigen'] == {'e2': 10}
      and a3b['eigen'] == {'e2': 10} and a3b['eigenJetzt'] == {'e2': 15}, (a3, r))
st, r = Bb.call('leergut_abstimmung_save', {**AB2, 'id': a3['id'], 'rev': a3b['rev'], 'stichtag': '2026-10-30', 'status': 'widersprochen'})
check('Schnappschuss neu bei geändertem Stichtag (E2 15)', st == 200 and r['abstimmung']['eigen'] == {'e2': 15}, r)

# ── Dachser-Abschreibungen ──
AS = {'zugestellt': '2026-04-08', 'auftrag': '2026-04-07', 'empfaenger': 'Testmarkt GmbH', 'empfaengerNr': '0001', 'ort': 'Teststadt', 'sendung': '0400000001',
      'menge': {'e2': 72, 'h1': 2}, 'grund': 'R Abschreibung lt. Empfänger'}
check('Abschreibung: nur ansehen 403', L.call('leergut_abschreibung_save', AS)[0] == 403)
for name, b in (('ohne Empfänger', {'empfaenger': ''}), ('ohne Menge', {'menge': {}}), ('ohne Zustelldatum', {'zugestellt': ''}), ('Status unbekannt', {'status': 'weg'})):
    st, r = Bb.call('leergut_abschreibung_save', {**AS, **b})
    check(f'Abschreibung: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = Bb.call('leergut_abschreibung_save', AS)
d1 = r.get('abschreibung', {})
check('Abschreibung erfasst (offen)', st == 200 and d1['status'] == 'offen' and d1['menge'] == {'e2': 72, 'h1': 2}, r)
st, r = Bb.call('leergut_abschreibung_save', {**AS, 'id': d1['id'], 'rev': d1['rev'], 'status': 'berechnet', 'rechnung': 'Auftrag 760900'})
check('Abschreibung berechnet mit WinAB-Auftrag, Verlauf', st == 200 and r['abschreibung']['status'] == 'berechnet' and r['abschreibung']['rechnung'] == 'Auftrag 760900'
      and r['abschreibung']['verlauf'][-1]['was'] == 'Status: Offen → Berechnet', r)
check('Abschreibung: veralteter Stand 409', Bb.call('leergut_abschreibung_save', {**AS, 'id': d1['id'], 'rev': d1['rev']})[0] == 409)

# ── Inventur ──
check('Inventur: nur ansehen 403', L.call('leergut_inventur_save', {'stichtag': '2026-02-28', 'positionen': [{'name': 'Lager', 'werte': {'e2': 100}}]})[0] == 403)
for name, b in (('ohne Positionen', {'positionen': []}), ('Position ohne Name', {'positionen': [{'name': '', 'werte': {'e2': 1}}]}),
                ('negativer Bestand', {'positionen': [{'name': 'Lager', 'werte': {'e2': -1}}]})):
    st, r = Bb.call('leergut_inventur_save', {'stichtag': '2026-02-28', **b})
    check(f'Inventur: {name} → 422', st == 422, (st, r))
st, r = Bb.call('leergut_inventur_save', {'stichtag': '2026-02-28', 'positionen': [{'name': 'Lager gefüllt', 'werte': {'e2': 100, 'h1': 3}}, {'name': 'Kisten unbenutzt', 'werte': {'e2': 50}}],
                                          'notiz': 'Inventur Februar'})
check('Inventur erfasst', st == 200 and len(r['inventur']['positionen']) == 2, r)

# ── Bilanz ──
st, r = L.call('leergut_bilanz&stichtag=2026-02-28')
bil = r.get('bilanz', {})
check('Bilanz 28.02.: Konten, Firma Matthies ohne Buchung entfällt nicht (aktiver Partner)', st == 200 and [z['name'] for z in bil['zeilen']] == ['Test-Spedition Nord', 'Kühlhaus Süd'], bil)
check('Bilanz: Summe Konten, Inventur, Gesamt', bil['summe'] == {'e2': 10, 'h1': -2, 'eu': 5} and bil['bestand'] == {'e2': 150, 'h1': 3}
      and bil['gesamt'] == {'e2': 160, 'h1': 1, 'eu': 5} and bil['inventur']['stichtag'] == '2026-02-28', bil)
check('Bilanz: Wert (E2 10 × 5,50 − H1 2 × 36 = −17,00 €), Europalette ohne Wert → unvollständig',
      bil['zeilen'][0]['euro'] == {'betrag': -17.0, 'vollstaendig': False} and bil['euro']['gesamt']['betrag'] == 916.0, bil['euro'])
check('Bilanz: letzte Abstimmung bis Stichtag', bil['zeilen'][0]['abstimmung'] == {'stichtag': '2026-02-28', 'status': 'bestaetigt'}, bil['zeilen'][0])
check('Bilanz 31.01.: ohne Inventur', L.call('leergut_bilanz&stichtag=2026-01-31')[1]['bilanz']['inventur'] is None)
check('Bilanz: ungültiger Stichtag 422', L.call('leergut_bilanz&stichtag=gestern')[0] == 422)

# ── CSV ──
V.call('leergut_partner_save', {'name': '\x01\t=HYPERLINK("http://x")', 'art': 'sonstige', 'lademittel': ['e2']})   # auch nach Steuerzeichen/Tabulator
st, _, raw = L.call('leergut_export', {'stichtag': '2026-02-28'}, raw=True)
check('CSV: BOM, Kopf mit Lademitteln, Summen', st == 200 and raw.startswith('﻿"Firma";"Partner";"Art";"E2-Kiste";"H1-Palette"') and '"Summe Konten"' in raw and '"Gesamt"' in raw, raw[:200])
check('CSV nur per POST', L.call('leergut_export')[0] == 405)
check('CSV: keine Formeln (Name mit „=“ wird entschärft), negative Zahlen bleiben Zahlen', '"\'=HYPERLINK' in raw and '"\t' not in raw and '"-2"' in raw, raw[:600])

# ── Lademittel ──
lm = L.call('leergut_start')[1]['lademittel']
check('Lademittel ändern: nur verwalten (403)', Bb.call('leergut_lademittel_save', {'lademittel': lm})[0] == 403)
neu = [{**x, 'wert': 4.5} if x['id'] == 'e2' else ({**x, 'name': 'H1 grau', 'wert': '45,00'} if x['id'] == 'h1' else x) for x in lm] + [{'name': 'Dolav-Box', 'wert': ''}]
st, r = V.call('leergut_lademittel_save', {'lademittel': neu})
check('Lademittel: Wert und Name geändert, neues mit Kennung aus dem Namen', st == 200 and r['lademittel'][0]['wert'] == 4.5 and r['lademittel'][1]['name'] == 'H1 grau'
      and r['lademittel'][1]['wert'] == 45.0 and r['lademittel'][-1]['id'] == 'dolavbox', r)
lm1 = r['lademittel']
st, r2 = V.call('leergut_lademittel_save', {'lademittel': [{**x, 'wert': '5.50'} if x['id'] == 'e2' else ({**x, 'wert': '1.234,56'} if x['id'] == 'h1' else x) for x in lm1]})
check('Lademittel: Wert „5.50“ (Dezimalpunkt) → 5,50 €, „1.234,56“ → 1.234,56 €', st == 200 and r2['lademittel'][0]['wert'] == 5.5 and r2['lademittel'][1]['wert'] == 1234.56, r2)
check('Lademittel: Wert „1,234.56“ (Komma und Punkt vertauscht) → 422',
      V.call('leergut_lademittel_save', {'lademittel': [{**x, 'wert': '1,234.56'} if x['id'] == 'h1' else x for x in lm1]})[0] == 422)
V.call('leergut_lademittel_save', {'lademittel': lm1})
check('Lademittel entfernen → 422 (deaktivieren statt löschen)', V.call('leergut_lademittel_save', {'lademittel': r['lademittel'][1:]})[0] == 422)
check('Lademittel: doppelt → 422', V.call('leergut_lademittel_save', {'lademittel': r['lademittel'] + [{'id': 'e2', 'name': 'E2'}]})[0] == 422)
check('Lademittel: negativer Wert → 422', V.call('leergut_lademittel_save', {'lademittel': [{**r['lademittel'][0], 'wert': -1}] + r['lademittel'][1:]})[0] == 422)
st, r = V.call('leergut_lademittel_save', {'lademittel': [{**x, 'aktiv': x['id'] != 'kuebel'} for x in r['lademittel']]})
check('Lademittel deaktiviert', st == 200 and [x['aktiv'] for x in r['lademittel'] if x['id'] == 'kuebel'] == [False], r)
check('Lademittel gespeichert: WinAB-Nummern bleiben (auch ergänzte), neues ohne Nummer', st == 200
      and {x['id']: x.get('winabNr', '') for x in r['lademittel']}.get('wk2') == '7' and {x['id']: x.get('winabNr', '') for x in r['lademittel']}.get('dolavbox', '') == '', r)
lm2 = r['lademittel']
for name, aend in (('WinAB-Nr. doppelt', {'winabNr': '1'}), ('WinAB-Nr. mit Buchstaben', {'winabNr': '7a'}), ('WinAB-Nr. zu lang', {'winabNr': '12345'}),
                   ('Kurzbezeichnung zu lang', {'kurz': 'X' * 9})):
    st, r = V.call('leergut_lademittel_save', {'lademittel': [({**x, **aend} if x['id'] == 'dolavbox' else x) for x in lm2]})
    check(f'Lademittel: {name} → 422', st == 422 and r.get('error'), (st, r))
st, r = V.call('leergut_lademittel_save', {'lademittel': [({**x, 'winabNr': '8', 'kurz': 'DB'} if x['id'] == 'dolavbox' else x) for x in lm2]})
lm3 = r['lademittel']
st, r = V.call('leergut_lademittel_save', {'lademittel': [({**x, 'wert': 9} if x['id'] == 'h1' else x) for x in lm2], 'vorher': lm2})
check('Lademittel: mit altem Stand („vorher“) → 409, nennt das geänderte Lademittel, nichts gespeichert', st == 409 and r.get('code') == 'konflikt' and '(Dolav-Box)' in r.get('error', '')
      and r.get('lademittel') == lm3 and L.call('leergut_start')[1]['lademittel'] == lm3, (st, r))
st, r = V.call('leergut_lademittel_save', {'lademittel': lm3, 'vorher': lm3})
check('Lademittel: mit aktuellem Stand gespeichert', st == 200 and r['lademittel'] == lm3, (st, r))
check('Lademittel: eigene WinAB-Nr. und Kurzbezeichnung', st == 200 and [(x['winabNr'], x['kurz']) for x in r['lademittel'] if x['id'] == 'dolavbox'] == [('8', 'DB')], r)

# ── Datenpaket ──
PAKET = json.load(open(PAKET_DATEI, encoding='utf-8'))
check('Datenpaket: buchen-Recht reicht nicht (403)', Bb.call('leergut_import', {'paket': PAKET, 'vorschau': True})[0] == 403)
check('Datenpaket: falsches Format → 422', V.call('leergut_import', {'paket': {'format': 'excel'}, 'vorschau': True})[0] == 422)
kaputt = json.loads(json.dumps(PAKET))
kaputt['bewegungen'].append({'partner': 'gibt-es-nicht', 'datum': '2026-01-01', 'abgang': {'e2': 1}})
kaputt['bewegungen'].append({'partner': PAKET['partner'][0]['schluessel'], 'datum': '2026-13-01', 'abgang': {'e2': 1}})
st, r = V.call('leergut_import', {'paket': kaputt, 'vorschau': True})
check('Vorschau: Zahlen und Fehler je Abschnitt und Zeile, Modul nicht leer', st == 200 and r['leer'] is False and len(r['fehler']) == 2
      and r['fehler'][0]['teil'] == 'bewegungen' and r['fehler'][0]['zeile'] == len(PAKET['bewegungen']) + 1 and 'unbekannter Partner' in r['fehler'][0]['text'], r)
st, r = V.call('leergut_import', {'paket': kaputt, 'ersetzen': True})
check('Übernahme mit Fehlern → 422, nichts übernommen', st == 422 and r['fehler'] and len(L.call('leergut_start')[1]['partner']) == 3, r)
st, r = V.call('leergut_import', {'paket': PAKET})
check('Übernahme in Modul mit Daten ohne „ersetzen“ → 409', st == 409, r)
st, r = V.call('leergut_import', {'paket': PAKET, 'ersetzen': True})
z = r.get('zahlen', {})
check('Übernahme mit „ersetzen“: Zahlen wie im Paket', st == 200 and z['partner'] == len(PAKET['partner']) and z['bewegungen'] == len(PAKET['bewegungen'])
      and z['abstimmungen'] == len(PAKET['abstimmungen']) and z['abschreibungen'] == len(PAKET['abschreibungen']) and z['inventur'] == len(PAKET['inventur']), r)
s = L.call('leergut_start')[1]
namen = {p['name']: p['id'] for p in s['partner']}
check('ersetzt: alte Partner weg, Lademittel aus dem Paket, fehlende WinAB-Lademittel ergänzt (Kübel, Karton inaktiv, WK2-Kiste)',
      'Test-Spedition Nord' not in namen and set(namen) == {p['name'] for p in PAKET['partner']}
      and [x['id'] for x in s['lademittel']] == [x['id'] for x in PAKET['lademittel']] + ['kuebel', 'karton', 'wk2']
      and [x.get('winabNr') for x in s['lademittel'] if x['id'] in ('e2', 'haken')] == ['1', '6'], (namen, s['lademittel']))
erw = {}
for b in PAKET['bewegungen']:
    if b['partner'] == 'spedition':
        for k, n in b.get('abgang', {}).items(): erw[k] = erw.get(k, 0) + n
        for k, n in b.get('zugang', {}).items(): erw[k] = erw.get(k, 0) - n
konto = {x['id']: x for x in s['konten']}[namen['Beispiel-Spedition']]
check('Saldo aus dem Paket nachgerechnet', konto['saldo'] == {k: n for k, n in erw.items() if n}, (konto['saldo'], erw))
abst = [a for a in s['abstimmungen'] if a['partner'] == namen['Beispiel-Spedition']]
check('Abstimmungen aus dem Paket mit Schnappschuss und Herkunft', abst and all(a.get('herkunft') == 'import' and isinstance(a['eigen'], dict) for a in abst), abst[:1])
check('Bewegungen aus dem Paket: Herkunft „import“', all(b['quelle'] == 'import' for b in L.call('leergut_konto&partner=' + namen['Beispiel-Spedition'])[1]['bewegungen']))
# Abgebrochene Übernahme (Dateispeicher ohne Transaktion): die Marke am Stamm bleibt stehen, bis eine Übernahme vollständig ist
roh_st = json.loads(storage_raw('leergut-stamm').split('?>\n', 1)[-1])
check('vollständige Übernahme hinterlässt keine Marke', 'uebernahme' not in roh_st and V.call('leergut_import', {'paket': PAKET, 'vorschau': True})[1]['abgebrochen'] is False, roh_st.keys())
storage_write('leergut-stamm', {**roh_st, 'uebernahme': {'t': '2026-01-01T00:00:00Z'}})
check('Vorschau meldet die abgebrochene Übernahme', V.call('leergut_import', {'paket': PAKET, 'vorschau': True})[1]['abgebrochen'] is True)
storage_write('leergut-stamm', roh_st)

# ── WinAB-Bericht „Lademittelbewegungen Kunden“ ──
# Erfundener Bericht im Aufbau des WinAB-Exports (BIFF wie die echte .XLS): Kopf je Kunde und Lademittel, Bewegungen,
# Summenzeilen, Sammelwerte oben, Auswertungszeitraum unten. Die Oberfläche liest ihn im Browser; die API-Prüfungen
# schicken dieselben Belege als JSON.
WLM = {1: 'E2 Kisten', 2: 'H1 Paletten', 4: 'Euro-Paletten', 5: 'Karton'}
WZEILEN = [  # Kd.-Nr., Name, Lademittel, Belegnr., Belegart, Datum (TTMMJJJJ), Bewegungsart, Menge
    (9100001, 'Testkunde Nord GmbH', 1, 500001, 'Lieferschein', 2032026, 'Abgang', -10),
    (9100001, 'Testkunde Nord GmbH', 1, 500001, 'Lieferschein', 2032026, 'Zugang', 4),
    (9100001, 'Testkunde Nord GmbH', 1, 900001, 'Sammelrechnun', 6032026, 'Abgang', -10),
    (9100001, 'Testkunde Nord GmbH', 1, 500002, 'Lieferschein', 9032026, 'Abgang', -5),
    (9100001, 'Testkunde Nord GmbH', 1, 500002, 'Lieferschein', 9032026, 'Zugang', 5),
    (9100001, 'Testkunde Nord GmbH', 2, 500001, 'Lieferschein', 2032026, 'Abgang', -1),
    (9100001, 'Testkunde Nord GmbH', 5, 500001, 'Lieferschein', 2032026, 'Abgang', -3),
    (9100002, 'Testkunde Süd', 1, 600001, 'Gutschrift', 1042026, 'Zugang', 7),
    (9100002, 'Testkunde Süd', 1, 700001, 'Rechnung', 2042026, 'Abgang', -2),
    (9100002, 'Testkunde Süd', 1, None, 'Offerte', 3042026, 'Zugang', 2),
    (9100003, 'Testkunde Nord GmbH', 1, 500010, 'Lieferschein', 15102026, 'Abgang', -3),
    (9100004, 'Nur Tausch KG', 4, 500020, 'Lieferschein', 5052026, 'Abgang', -2),
    (9100004, 'Nur Tausch KG', 4, 500020, 'Lieferschein', 5052026, 'Zugang', 2),
]


def winab_xls(zeilen=WZEILEN, stand='15.10.2026', titel='Lademittelbewegungen Kunden'):
    """BIFF-Datei (Datensätze BOF, LABEL, NUMBER, EOF wie im WinAB-Export) aus den Bewegungszeilen."""
    import struct
    reihen = [{0: 'Standard Fleisch HH', 7: titel, 21: 'Datum:' + stand},
              {1: 'Kunden-Nr.', 3: 'Name', 8: 'Belegnr.', 9: 'Belegart', 14: 'Datum', 16: 'Bewegungsart', 19: 'Menge'}]
    for nr, wert in ((1, -12), (5, 348)):   # Sammelwerte oben (nur zur Information)
        reihen += [{1: 'Hinweis: Ein Minuswert bedeutet,'}, {13: 'Summe', 17: 'Lademittel', 18: nr, 20: wert}, {1: 'dass mehr Lademittel an den Kunden abgegeben wie zurückgenommen wurden.'}]
    bloecke = {}
    for z in zeilen:
        bloecke.setdefault((z[0], z[2]), []).append(z)
    for (kd, lmnr), zz in bloecke.items():
        reihen += [{2: kd, 3: zz[0][1], 10: 'Lademittel', 11: lmnr, 12: WLM[lmnr]}, {}, {}]
        for z in zz:
            reihen.append({k: v for k, v in {2: z[0], 3: z[1], 8: z[3], 9: z[4], 14: z[5], 16: z[6], 20: z[7]}.items() if v is not None})
        reihen += [{1: 'Hinweis: Ein Minuswert bedeutet,'}, {13: 'Summe', 17: 'Lademittel', 18: lmnr, 20: sum(z[7] for z in zz)},
                   {1: 'dass mehr Lademittel an den Kunden abgegeben wie zurückgenommen wurden.'}]
    reihen += [{}, {0: 'Auswertungszeitraum', 4: 1012026, 5: 'bis', 6: 31122078}, {0: 'Sätze Gesamt:   99'}]
    out = bytearray(struct.pack('<HHHH', 0x0809, 4, 0, 0x10))
    for r, zellen in enumerate(reihen):
        for c, v in sorted(zellen.items()):
            if isinstance(v, str):
                t = v.encode('cp1252')
                out += struct.pack('<HHHH', 0x0004, 8 + len(t), r, c) + b'\0\0\0' + bytes([len(t)]) + t
            else:
                out += struct.pack('<HHHH', 0x0003, 15, r, c) + b'\0\0\0' + struct.pack('<d', float(v))
    out += struct.pack('<HH', 0x000a, 0)
    return bytes(out)


# Erfundene Datei im Aufbau des WinAB-Exports „Lademittelbewegungen komplett“ (CSV, Semikolon, Windows-1252): Kundenzeilen (auch
# mit zusätzlicher Lieferantennummer – zählt dort nicht), Sammelrechnung (wiederholt den Lieferschein), Karton, Korrekturzeilen mit
# Minus, älterer Beleg, Lieferanten mit und ohne Tausch, Offerte, Kübel.
WCSV = [  # Lademittel, Datum, Kunde, Lieferant, Menge, Bewegungsart, Belegnr., Belegart, Bezeichnung
    (1, '01.09.2026', '9100006', '4000017', 10, 'Abgang', '820001', 'Lieferschein', 'E2 Kisten'),
    (1, '01.09.2026', '9100006', '4000017', 6, 'Zugang', '820001', 'Lieferschein', 'E2 Kisten'),
    (1, '05.09.2026', '9100006', '4000017', 10, 'Abgang', '920001', 'Sammelrechnung', 'E2 Kisten'),
    (5, '01.09.2026', '9100006', '4000017', 5, 'Abgang', '820001', 'Lieferschein', 'Karton'),
    (1, '02.09.2026', '9100006', '', 8, 'Abgang', '820002', 'Lieferschein', 'E2 Kisten'),
    (1, '02.09.2026', '9100006', '', -8, 'Abgang', '820002', 'Lieferschein', 'E2 Kisten'),
    (1, '03.09.2026', '9100007', '', 6, 'Abgang', '820003', 'Lieferschein', 'E2 Kisten'),
    (1, '03.09.2026', '9100007', '', -2, 'Abgang', '820003', 'Lieferschein', 'E2 Kisten'),
    (2, '03.09.2026', '9100007', '', 1, 'Abgang', '820003', 'Lieferschein', 'H1 Paletten'),
    (1, '05.06.2021', '9100008', '', 9, 'Abgang', '120001', 'Lieferschein', 'E2 Kisten'),
    (1, '04.09.2026', '', '2930028', 15, 'Zugang', '44319', 'Lieferschein', 'E2 Kisten'),
    (1, '05.09.2026', '', '2850008', 5, 'Zugang', '44020', 'Lieferschein', 'E2 Kisten'),
    (1, '05.09.2026', '', '2850008', 5, 'Abgang', '44020', 'Lieferschein', 'E2 Kisten'),
    (1, '06.09.2026', '', '2300004', 4, 'Abgang', '44021', 'Lieferschein', 'E2 Kisten'),
    (1, '06.09.2026', '9100007', '', 3, 'Zugang', '0', 'Offerte', 'E2 Kisten'),
    (3, '07.09.2026', '9100007', '', 2, 'Abgang', '820004', 'Lieferschein', 'Kübel'),
]


def winab_csv(zeilen=WCSV):
    q = lambda v: '' if v == '' else f'"{v}"'
    kopf = '"Lademittel";"Datum";"Kunde";"Lieferant";"Menge";"Bewegungsart";"Belegnummer";"Belegart";"Bezeichnung";"Art"'
    return ('\r\n'.join([kopf] + [';'.join(q(x) for x in (*z, z[5][:2])) for z in zeilen]) + '\r\n').encode('cp1252')


WB = {'bericht': {'datei': 'Lademittel_Test.XLS', 'von': '2026-01-01', 'bis': '2026-10-15', 'datum': '2026-10-15'},
      'kunden': [{'nr': '9100001', 'name': 'Testkunde Nord GmbH'}, {'nr': '9100002', 'name': 'Testkunde Süd'},
                 {'nr': '9100003', 'name': 'Testkunde Nord GmbH'}, {'nr': '9100004', 'name': 'Nur Tausch KG'}],
      'belege': [{'kd': '9100001', 'art': 'Lieferschein', 'beleg': '500001', 'datum': '2026-03-02', 'abgang': {'e2': 10, 'h1': 1}, 'zugang': {'e2': 4}},
                 {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '500002', 'datum': '2026-03-09', 'abgang': {'e2': 5}, 'zugang': {'e2': 5}},
                 {'kd': '9100002', 'art': 'Gutschrift', 'beleg': '600001', 'datum': '2026-04-01', 'abgang': {}, 'zugang': {'e2': 7}},
                 {'kd': '9100002', 'art': 'Rechnung', 'beleg': '700001', 'datum': '2026-04-02', 'abgang': {'e2': 2}, 'zugang': {}},
                 {'kd': '9100003', 'art': 'Lieferschein', 'beleg': '500010', 'datum': '2026-10-15', 'abgang': {'e2': 3}, 'zugang': {}}]}


def wb(**aend):
    x = json.loads(json.dumps(WB)); x.update(aend); return x


check('WinAB: buchen-Recht reicht nicht (403), nur ansehen 403, ohne Anmeldung kein Zugang',
      Bb.call('leergut_winab_import', {**WB, 'vorschau': True})[0] == 403 and L.call('leergut_winab_import', {**WB, 'vorschau': True})[0] == 403
      and N.call('leergut_winab_import', {**WB, 'vorschau': True})[0] in (401, 403, 404))
for name, b in (('„bis“ vor „von“', wb(bericht={**WB['bericht'], 'von': '2026-11-01'})), ('Datum ungültig', wb(bericht={**WB['bericht'], 'bis': '2026-02-30'})),
                ('Kundennummer mit Buchstaben', wb(kunden=[{'nr': '10A', 'name': 'X'}])), ('Kundenliste fehlt', wb(kunden='alle'))):
    st, r = V.call('leergut_winab_import', {**b, 'vorschau': True})
    check(f'WinAB: {name} → 422', st == 422 and r.get('error'), (st, r))
schlecht = wb(belege=WB['belege'] + [{'kd': '1009999', 'art': 'Lieferschein', 'beleg': '1', 'datum': '2026-05-01', 'abgang': {'e2': 1}},
                                     {'kd': '9100001', 'art': 'Sammelrechnung', 'beleg': '2', 'datum': '2026-05-01', 'abgang': {'e2': 1}},
                                     {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '3', 'datum': '2026-10-20', 'abgang': {'e2': 1}},
                                     {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '500001', 'datum': '2026-03-02', 'abgang': {'e2': 1}},
                                     {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '4', 'datum': '2026-05-01', 'abgang': {'karton': 1}},
                                     {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '5', 'datum': '2026-05-01', 'abgang': {'e2': -1}}])
st, r = V.call('leergut_winab_import', {**schlecht, 'vorschau': True})
texte = [f['text'] for f in r.get('fehler', [])]
check('WinAB-Vorschau: Fehler je Beleg (Kunde fehlt, Sammelrechnung, außerhalb des Zeitraums, doppelt, Karton, negativ)', st == 200 and len(texte) == 6
      and 'fehlt in der Kundenliste' in texte[0] and 'Belegart' in texte[1] and 'außerhalb' in texte[2] and 'doppelt' in texte[3] and [f['zeile'] for f in r['fehler']][:1] == [6], r)
n_p = len(V.call('leergut_start')[1]['partner'])
st, r = V.call('leergut_winab_import', schlecht)
check('WinAB mit Fehlern übernehmen → 422, nichts angelegt', st == 422 and r.get('fehler') and len(V.call('leergut_start')[1]['partner']) == n_p, (st, r.get('error')))

# Kunde, der schon von Hand angelegt ist: die WinAB-Kundennummer verknüpft ihn
st, r = V.call('leergut_partner_save', {'name': 'Testkunde Süd (von Hand)', 'art': 'kunde', 'kundenNr': '9100002', 'lademittel': ['e2']})
hand = r.get('partner', {})
check('Partner mit WinAB-Kundennummer', st == 200 and hand.get('kundenNr') == '9100002', r)
check('WinAB-Kundennummer: nur Ziffern (422)', V.call('leergut_partner_save', {'name': 'Kunde X', 'art': 'kunde', 'kundenNr': '12-34', 'lademittel': ['e2']})[0] == 422)
st, r = V.call('leergut_partner_save', {'name': 'Kunde Y', 'art': 'kunde', 'kundenNr': '9100002', 'lademittel': ['e2']})
check('WinAB-Kundennummer doppelt → 422 mit Namen', st == 422 and 'Testkunde Süd (von Hand)' in r.get('error', ''), r)
# WinAB-Lieferantennummer (Lieferanten, Speditionen) – wie die Kundennummer: nur Ziffern, eindeutig, bleibt ohne Angabe
st, r = V.call('leergut_partner_save', {'name': 'Testlieferant WinAB', 'art': 'lieferant', 'lieferantNr': '2850008', 'lademittel': ['e2']})
lief = r.get('partner', {})
check('Partner mit WinAB-Lieferantennummer', st == 200 and lief.get('lieferantNr') == '2850008', r)
check('WinAB-Lieferantennummer: nur Ziffern (422)', V.call('leergut_partner_save', {'name': 'Lieferant X', 'art': 'lieferant', 'lieferantNr': '28-5', 'lademittel': ['e2']})[0] == 422)
st, r = V.call('leergut_partner_save', {'name': 'Lieferant Y', 'art': 'spedition', 'lieferantNr': '2850008', 'lademittel': ['e2']})
check('WinAB-Lieferantennummer doppelt → 422 mit Namen', st == 422 and 'Testlieferant WinAB' in r.get('error', ''), r)
st, r = V.call('leergut_partner_save', {'id': lief['id'], 'rev': lief['rev'], 'name': lief['name'], 'art': 'lieferant', 'lademittel': ['e2']})
check('Partner ändern ohne Lieferantennummer im Aufruf: Nummer bleibt', st == 200 and r['partner']['lieferantNr'] == '2850008', r)
st, r = V.call('leergut_partner_save', {'id': hand['id'], 'rev': hand['rev'], 'name': hand['name'], 'art': 'kunde', 'lademittel': ['e2'], 'notiz': 'ohne Nummer gesendet'})
check('Partner ändern ohne Kundennummer im Aufruf: Nummer bleibt', st == 200 and r['partner']['kundenNr'] == '9100002', r)

st, r = V.call('leergut_winab_import', {**WB, 'vorschau': True})
z = r.get('zahlen', {})
check('WinAB-Vorschau: 2 neue Kundenkonten, 4 neue Belege, 1 ohne Wirkung, Saldo danach', st == 200 and not r['fehler'] and z.get('kunden') == 2 and z['neu'] == 4
      and z['gleich'] == 0 and z['ohneWirkung'] == 1 and r['summe'] == {'e2': 4, 'h1': 1} and z['konten'] == 3, r)
check('WinAB-Vorschau schreibt nichts', len(V.call('leergut_start')[1]['partner']) == n_p + 2 and not any(b.get('quelle') == 'winab' for b in V.call('leergut_konto&partner=' + hand['id'])[1]['bewegungen']))
st, r = V.call('leergut_winab_import', WB)
check('WinAB übernommen', st == 200 and r['zahlen']['neu'] == 4 and sorted(r['neueKunden']) == ['Testkunde Nord GmbH (9100001)', 'Testkunde Nord GmbH (9100003)'], r)
s = V.call('leergut_start')[1]
wk = {p['kundenNr']: p for p in s['partner'] if p.get('kundenNr')}
salden = {x['id']: x['saldo'] for x in s['konten']}
check('WinAB: Kundenkonten mit Kundennummer im Namen (gleiche Namen unterscheidbar), Art Kunde, Herkunft winab', set(wk) == {'9100001', '9100002', '9100003'}
      and wk['9100001']['name'] == 'Testkunde Nord GmbH (9100001)' and wk['9100003']['name'] == 'Testkunde Nord GmbH (9100003)'
      and all(wk[k]['art'] == 'kunde' and wk[k]['quelle'] == 'winab' and wk[k]['mandant'] == 'standard' for k in ('9100001', '9100003')), wk)
check('WinAB: Salden – Abgang an den Kunden +, Rückgabe −, Gutschrift/Rechnung, nur Tausch zählt nicht', salden[wk['9100001']['id']] == {'e2': 6, 'h1': 1}
      and salden[wk['9100002']['id']] == {'e2': -5} and salden[wk['9100003']['id']] == {'e2': 3} and '9100004' not in wk, {k: salden[p['id']] for k, p in wk.items()})
check('WinAB: von Hand angelegter Kunde bleibt von Hand (nur verknüpft)', wk['9100002']['id'] == hand['id'] and wk['9100002'].get('quelle') != 'winab')
kb = V.call('leergut_konto&partner=' + wk['9100001']['id'])[1]['bewegungen']
gs = [b for b in V.call('leergut_konto&partner=' + hand['id'])[1]['bewegungen'] if b['beleg'] == 'Gutschrift 600001']
off = V.call('leergut_konto&partner=' + wk['9100003']['id'])[1]['bewegungen']
check('WinAB-Buchung: Beleg mit Art, Herkunft, Schlüssel, Abgang und Zugang getrennt', len(kb) == 1 and kb[0]['beleg'] == 'Lieferschein 500001' and kb[0]['quelle'] == 'winab'
      and kb[0]['winab'] == {'kd': '9100001', 'art': 'Lieferschein', 'beleg': '500001'} and kb[0]['abgang'] == {'e2': 10, 'h1': 1} and kb[0]['zugang'] == {'e2': 4}
      and 'Lademittel_Test.XLS' in kb[0]['text'], kb)
check('WinAB: Gutschrift als Abholung, Lieferschein am Berichtsdatum „noch nicht zurück“', len(gs) == 1 and gs[0]['typ'] == 'abholung'
      and 'noch nicht zurück' in off[0]['text'] and 'noch nicht zurück' not in kb[0]['text'], (gs, off))
st, r = V.call('leergut_winab_import', WB)
check('WinAB erneut: alles unverändert, keine neuen Konten', st == 200 and r['zahlen']['gleich'] == 4 and r['zahlen']['neu'] == 0 and r['zahlen']['kunden'] == 0
      and len(V.call('leergut_start')[1]['partner']) == n_p + 4, r)
for name, b, erw in (('Zeitraum ab 01.06.: frühere Belege bleiben', wb(bericht={**WB['bericht'], 'von': '2026-06-01'}, belege=WB['belege'][4:]), {'gleich': 1, 'ausgeglichen': 0}),
                     ('nur Kunde 9100003 im Bericht: andere bleiben', wb(kunden=WB['kunden'][2:3], belege=WB['belege'][4:]), {'gleich': 1, 'ausgeglichen': 0}),
                     ('Kunde 9100001 ohne Belege im Bericht: ausgeglichen', wb(kunden=WB['kunden'][::2], belege=WB['belege'][4:]), {'gleich': 1, 'ausgeglichen': 1})):
    st, r = V.call('leergut_winab_import', {**b, 'vorschau': True})
    check(f'WinAB-Vorschau {name}', st == 200 and all(r['zahlen'][k] == n for k, n in erw.items()), r.get('zahlen'))
geaendert = wb(belege=[{**WB['belege'][0], 'abgang': {'e2': 12, 'h1': 1}}] + WB['belege'][1:3] + WB['belege'][4:])
st, r = V.call('leergut_winab_import', geaendert)
check('WinAB geändert: Beleg geändert → storniert und neu, fehlender Beleg → ausgeglichen', st == 200 and r['zahlen']['geaendert'] == 1 and r['zahlen']['ausgeglichen'] == 1
      and r['zahlen']['gleich'] == 2 and r['zahlen']['neu'] == 0, r)
kb = V.call('leergut_konto&partner=' + wk['9100001']['id'])[1]['bewegungen']
re_ = [b for b in V.call('leergut_konto&partner=' + hand['id'])[1]['bewegungen'] if b['beleg'] == 'Rechnung 700001']
check('WinAB geändert: alter Beleg storniert mit Grund, neuer gebucht, Saldo neu', len(kb) == 2 and 'Beleg geändert' in kb[0]['storno']['grund'] and kb[1]['abgang'] == {'e2': 12, 'h1': 1}
      and not kb[1]['storno'] and re_ and 'ausgeglichen' in re_[0]['storno']['grund']
      and {x['id']: x['saldo'] for x in V.call('leergut_start')[1]['konten']}[hand['id']] == {'e2': -7}, (kb, re_))

# ── Leergut bei Kunden: letzte Lieferung und Rückgabe, Abholliste ──
s = V.call('leergut_start')[1]
ko = {x['id']: x for x in s['konten']}
check('Konto: letzte Lieferung aus den Buchungen; WinAB-Buchungen ohne Angaben aus dem Bericht → letzte Rückgabe unbekannt',
      ko[wk['9100001']['id']]['letzteAbgabe'] == '2026-03-02' and ko[wk['9100001']['id']]['rueckgabeUnbekannt'] is True and ko[hand['id']]['rueckgabeUnbekannt'] is True
      and ko[namen['Beispiel-Spedition']]['rueckgabeUnbekannt'] is False, ko[wk['9100001']['id']])
WBD = wb(kunden=[{**WB['kunden'][0], 'ersteLieferung': '2026-03-02', 'letzteLieferung': '2026-03-09', 'letzteRueckgabe': '2026-03-09'},
                 {**WB['kunden'][1], 'ersteLieferung': '2026-04-02', 'letzteLieferung': '2026-04-02', 'letzteRueckgabe': '2026-04-01'},
                 {**WB['kunden'][2], 'ersteLieferung': '2026-10-15', 'letzteLieferung': '2026-10-15', 'letzteRueckgabe': ''}, WB['kunden'][3]],
         belege=geaendert['belege'])
st, r = V.call('leergut_winab_import', {**WBD, 'vorschau': True})
check('WinAB-Vorschau: Lieferung/Rückgabe laut Bericht für 3 Konten, Belege unverändert', st == 200 and r['zahlen']['daten'] == 3 and r['zahlen']['gleich'] == 3
      and r['zahlen']['neu'] == 0 and r['zahlen']['ausgeglichen'] == 0, r.get('zahlen'))
st, r = V.call('leergut_winab_import', wb(kunden=[{**WBD['kunden'][0], 'letzteRueckgabe': '2026-10-20'}] + WBD['kunden'][1:], belege=geaendert['belege'], vorschau=True))
check('WinAB: Rückgabe nach dem Berichtsdatum → 422', st == 422 and 'außerhalb' in r.get('error', ''), r)
check('WinAB: Lieferdaten übernommen', V.call('leergut_winab_import', WBD)[0] == 200)
s = V.call('leergut_start')[1]
ko = {x['id']: x for x in s['konten']}; pa = {p['id']: p for p in s['partner']}
check('Konto: Lieferung und Rückgabe laut Bericht (auch aus reinem Tausch), nicht mehr unbekannt',
      ko[wk['9100001']['id']]['letzteAbgabe'] == '2026-03-09' and ko[wk['9100001']['id']]['letzteRueckgabe'] == '2026-03-09' and ko[wk['9100001']['id']]['rueckgabeUnbekannt'] is False
      and ko[wk['9100003']['id']]['letzteRueckgabe'] == '' and ko[wk['9100003']['id']]['ersteAbgabe'] == '2026-10-15'
      and pa[wk['9100001']['id']]['winab'] == {'ersteLieferung': '2026-03-02', 'letzteLieferung': '2026-03-09', 'letzteRueckgabe': '2026-03-09', 'bis': '2026-10-15'}, pa[wk['9100001']['id']].get('winab'))
st, r = V.call('leergut_winab_import', wb(kunden=[{**WBD['kunden'][0], 'ersteLieferung': '2026-01-05', 'letzteRueckgabe': '2026-02-01'}] + WBD['kunden'][1:], belege=geaendert['belege']))
pw = {p['id']: p for p in V.call('leergut_start')[1]['partner']}[wk['9100001']['id']]['winab']
check('WinAB: älterer Bericht – früheste erste Lieferung, späteste Rückgabe bleibt', st == 200 and r['zahlen']['daten'] == 1 and pw['ersteLieferung'] == '2026-01-05' and pw['letzteRueckgabe'] == '2026-03-09', (r.get('zahlen'), pw))
st, r = V.call('leergut_winab_import', {**WBD, 'vorschau': True})
check('WinAB: derselbe Bericht noch einmal – keine geänderten Lieferdaten', st == 200 and r['zahlen']['daten'] == 0, r.get('zahlen'))

check('Abholliste: ohne Anmeldung kein Zugang, ohne Leergut-Recht 403, unbekannte Liste 422',
      N.call('leergut_export', {'liste': 'kunden'})[0] in (401, 403, 404) and O.call('leergut_export', {'liste': 'kunden'})[0] == 403
      and L.call('leergut_export', {'liste': 'kreditoren'})[0] == 422)
st, _, raw = L.call('leergut_export', {'liste': 'kunden'}, raw=True)
zeilen_csv = raw.lstrip('﻿').rstrip('\r\n').split('\r\n')
heute_api = datetime.date.fromisoformat(s['heute'])
tage = lambda iso: str((heute_api - datetime.date.fromisoformat(iso)).days)
check('Abholliste (CSV): BOM, nur Kunden mit Saldo, nach Wert, Kundennummer, Lieferung/Rückgabe, Tage ohne Rückgabe nur bei Schuld',
      st == 200 and raw.startswith('﻿') and zeilen_csv == [
          '"Kunde";"WinAB-Kd.-Nr.";"Firma";"E2-Kiste";"H1-Palette";"Wert €";"Letzte Lieferung";"Letzte Rückgabe";"Ohne Rückgabe seit (Tage)"',
          f'"Testkunde Nord GmbH (9100001)";"9100001";"Standard-Fleisch";"8";"1";"80,00";"09.03.2026";"09.03.2026";"{tage("2026-03-09")}"',
          f'"Testkunde Nord GmbH (9100003)";"9100003";"Standard-Fleisch";"3";"";"16,50";"15.10.2026";"";"{tage("2026-10-15")}"',
          '"Testkunde Süd (von Hand)";"9100002";"Standard-Fleisch";"-7";"";"-38,50";"02.04.2026";"01.04.2026";""'], zeilen_csv)

# ── WinAB-Datei „Lademittelbewegungen komplett“ (.CSV): Kunden und Lieferanten ──
# Die Oberfläche liest die Datei (siehe unten) und schickt Belege mit Wirkung; Kunden-Namen kommen aus dem Kundenstamm der
# Verwaltung, Lieferanten werden nur auf zugeordnete Konten gebucht.
storage_write('kunden', {'rev': 1, 'customers': [{'id': 'klg000000001', 'nr': '9100006', 'firma': 'Fleischerei Beispiel', 'active': True}]})
WC = {'bericht': {'datei': 'Lademittelbewegungen_Test.csv', 'von': '2026-01-01', 'bis': '2026-10-20', 'datum': '2026-10-20', 'dateiVon': '2020-05-04', 'quelle': 'csv'},
      'kunden': [{'nr': '9100006', 'ersteLieferung': '2020-05-04', 'letzteLieferung': '2026-09-01', 'letzteRueckgabe': '2026-09-01'}],
      'lieferanten': [{'nr': '2850008', 'lieferscheine': 2}, {'nr': '2250053', 'lieferscheine': 1}, {'nr': '2300099', 'lieferscheine': 3}, {'nr': '2999999', 'lieferscheine': 4}],
      'belege': [{'kd': '9100006', 'art': 'Lieferschein', 'beleg': '810001', 'datum': '2026-09-01', 'abgang': {'e2': 20}, 'zugang': {'e2': 15}},
                 {'lf': '2300099', 'art': 'Gutschrift', 'beleg': '102900', 'datum': '2026-09-02', 'abgang': {}, 'zugang': {'h1': 1}},
                 {'lf': '2850008', 'art': 'Lieferschein', 'beleg': '44001', 'datum': '2026-08-03', 'abgang': {}, 'zugang': {'e2': 20}},
                 {'lf': '2250053', 'art': 'Lieferschein', 'beleg': '44010', 'datum': '2026-08-04', 'abgang': {'e2': 7}, 'zugang': {}}]}
wc = lambda **aend: {**json.loads(json.dumps(WC)), **aend}
st, r = V.call('leergut_winab_import', {**WC, 'vorschau': True})
lz = {x['nr']: x for x in r.get('lieferanten', [])}
check('CSV-Vorschau: neues Kundenkonto mit Namen aus dem Kundenstamm der Verwaltung, zugeordneter Lieferant gebucht, andere nur gezählt',
      st == 200 and not r['fehler'] and r['zahlen']['kunden'] == 1 and r['zahlen']['neu'] == 2 and r['zahlen']['ohneKonto'] == 2
      and r['neueKunden'] == ['Fleischerei Beispiel (9100006)'], r)
check('CSV-Vorschau: Lieferanten zur Zuordnung (reiner Tausch ohne Zuordnung entfällt)', set(lz) == {'2850008', '2250053', '2300099'}
      and lz['2250053']['partner'] is None and lz['2250053']['belege'] == 1 and lz['2250053']['saldo'] == {'e2': 7}
      and lz['2850008']['partner']['name'] == 'Testlieferant WinAB' and lz['2300099']['lieferscheine'] == 3, lz)
kunde_p = next(p for p in V.call('leergut_start')[1]['partner'] if p['art'] == 'kunde')
for name, zu, text in (('auf ein Kundenkonto', {'2250053': kunde_p['id']}, 'Kundenkonto'), ('auf einen Partner mit Nummer', {'2250053': lief['id']}, 'schon die WinAB-Lieferantennummer'),
                       ('auf einen unbekannten Partner', {'2250053': 'pxxxxxxxxxxxx'}, 'nicht gefunden')):
    st, r = V.call('leergut_winab_import', wc(zuordnung=zu, vorschau=True))
    check(f'CSV: Zuordnung {name} → 422', st == 422 and text in r.get('error', ''), (st, r.get('error')))
schlecht = wc(belege=WC['belege'] + [{'kd': '9100006', 'lf': '2850008', 'art': 'Lieferschein', 'beleg': '1', 'datum': '2026-09-02', 'abgang': {'e2': 1}},
                                     {'lf': '2777777', 'art': 'Lieferschein', 'beleg': '2', 'datum': '2026-09-02', 'abgang': {'e2': 1}}], vorschau=True)
st, r = V.call('leergut_winab_import', schlecht)
check('CSV: Beleg mit Kunde und Lieferant, Lieferant nicht in der Liste → Fehler je Beleg', st == 200 and len(r['fehler']) == 2
      and 'Kunde und Lieferant' in r['fehler'][0]['text'] and 'Lieferantenliste' in r['fehler'][1]['text'], r.get('fehler'))
st, r = V.call('leergut_winab_import', wc(kunden=[{**WC['kunden'][0], 'ersteLieferung': '2019-01-01'}], vorschau=True))
check('CSV: Lieferung vor dem Beginn der Datei → 422', st == 422 and 'außerhalb des Zeitraums der Datei' in r.get('error', ''), r)
st, r = V.call('leergut_winab_import', wc(zuordnung={'2250053': 'neu'}))
check('CSV übernommen: neues Lieferantenkonto aus der Zuordnung, 3 Belege', st == 200 and r['zahlen']['lieferantenNeu'] == 1 and r['zahlen']['neu'] == 3
      and r['lieferantenNeu'] == ['Lieferant 2250053 (WinAB)'] and r['summeLieferanten'] == {'e2': -13}, r)
s = V.call('leergut_start')[1]
pz = {p.get('lieferantNr') or p.get('kundenNr'): p for p in s['partner'] if p.get('lieferantNr') or p.get('kundenNr')}
sal = {x['id']: x['saldo'] for x in s['konten']}
check('CSV: Konten und Salden – Kunde +5, Lieferant ohne Tausch −20, neues Lieferantenkonto +7 (Art Lieferant, Nummer gemerkt)',
      sal[pz['9100006']['id']] == {'e2': 5} and sal[pz['2850008']['id']] == {'e2': -20} and sal[pz['2250053']['id']] == {'e2': 7}
      and pz['2250053']['art'] == 'lieferant' and pz['2250053']['quelle'] == 'winab' and pz['9100006']['name'] == 'Fleischerei Beispiel (9100006)', pz)
kb = V.call('leergut_konto&partner=' + pz['9100006']['id'])[1]['bewegungen']
check('CSV: Kundenbeleg mit Herkunft aus der Datei, Lieferung laut WinAB auch vor dem Zeitraum',
      len(kb) == 1 and kb[0]['text'] == 'Aus WinAB („Lademittelbewegungen“, Lademittelbewegungen_Test.csv)' and kb[0]['winab'] == {'kd': '9100006', 'art': 'Lieferschein', 'beleg': '810001'}
      and pz['9100006']['winab']['ersteLieferung'] == '2020-05-04' and 'spedition' not in pz['9100006']['winab'], (kb, pz['9100006'].get('winab')))
lb = V.call('leergut_konto&partner=' + pz['2850008']['id'])[1]['bewegungen']
check('CSV: Lieferantenbeleg mit eigenem Schlüssel', [b['winab'] for b in lb if b.get('quelle') == 'winab'] == [{'lf': '2850008', 'art': 'Lieferschein', 'beleg': '44001'}], lb)
st, r = V.call('leergut_winab_import', {**WC, 'vorschau': True})
check('CSV erneut: alles unverändert, nur der nicht zugeordnete Lieferant bleibt offen', st == 200 and r['zahlen']['gleich'] == 3 and r['zahlen']['neu'] == 0 and r['zahlen']['ohneKonto'] == 1
      and {x['nr']: x['partner']['name'] for x in r['lieferanten'] if x['partner']}.get('2250053') == 'Lieferant 2250053 (WinAB)', r.get('zahlen'))
# Lieferant einem bestehenden Konto zuordnen; ganze Geschichte: Übernehmen ab dem Beginn der Datei
best_p = next(p for p in s['partner'] if p['art'] in ('lieferant', 'spedition', 'kuehlhaus') and not p.get('lieferantNr'))
alt = {'kd': '9100006', 'art': 'Lieferschein', 'beleg': '100001', 'datum': '2020-05-04', 'abgang': {'e2': 12}, 'zugang': {}}
st, r = V.call('leergut_winab_import', wc(bericht={**WC['bericht'], 'von': '2020-05-04'}, belege=WC['belege'] + [alt], zuordnung={'2300099': best_p['id']}))
bk = [b for b in V.call('leergut_konto&partner=' + best_p['id'])[1]['bewegungen'] if b.get('quelle') == 'winab']
check('CSV ab Beginn der Datei: älterer Beleg und Beleg des zugeordneten Lieferanten neu, übrige unverändert; Nummer am bestehenden Konto',
      st == 200 and r['zahlen']['neu'] == 2 and r['zahlen']['gleich'] == 3 and r['zahlen']['lieferantenNeu'] == 0
      and {p['id']: p.get('lieferantNr') for p in V.call('leergut_start')[1]['partner']}[best_p['id']] == '2300099'
      and [b['zugang'] for b in bk] == [{'h1': 1}], (r.get('zahlen'), bk))
st, r = V.call('leergut_winab_import', {**WC, 'vorschau': True})
check('CSV wieder ab 2026: der ältere Beleg liegt außerhalb und bleibt', st == 200 and r['zahlen']['ausgeglichen'] == 0 and r['zahlen']['gleich'] == 4, r.get('zahlen'))
st, _, raw = L.call('leergut_export', {'liste': 'kunden'}, raw=True)
zeile6 = next((z for z in raw.split('\r\n') if '9100006' in z), '')
check('Abholliste: Kundenkonto aus der Datei mit ganzer Geschichte (+17 E2)', '"17"' in zeile6 and zeile6.startswith('"Fleischerei Beispiel (9100006)"'), zeile6)

# ── Lieferantenstamm der Verwaltung, Wareneingang ohne Tausch, Sammelkonto mit „WinAB ab“ (Wunsch des Inhabers 06.11.2026) ──
# Erfundene Stammdaten: Name und Versandart je WinAB-Lieferant (Verwaltung → Lieferanten / Versandarten)
storage_write('versandarten', {'rev': 1, 'groups': [{'nr': '1', 'name': 'Direktlieferung'}]})
storage_write('lieferanten', {'rev': 1, 'groups': [{'nr': '2550077', 'name': 'Musterfleisch GmbH & Co. KG', 'kurz': 'MUSTER', 'versandart': '1', 'umsatzJahr': '1,00 €'},
                                                   {'nr': '2550078', 'name': '', 'kurz': 'NURKURZ', 'versandart': ''}]})
st, r = V.call('leergut_partner_save', {'name': 'Musterfleisch', 'art': 'lieferant', 'lademittel': ['e2', 'h1']})
must = r.get('partner', {})
WL = {'bericht': {'datei': 'Lademittelbewegungen_Lief.csv', 'von': '2026-01-01', 'bis': '2026-10-20', 'datum': '2026-10-20', 'dateiVon': '2025-01-02', 'quelle': 'csv'},
      'kunden': [], 'lieferanten': [{'nr': '2550077', 'lieferscheine': 3}, {'nr': '2550078', 'lieferscheine': 1}],
      'belege': [{'lf': '2550077', 'art': 'Lieferschein', 'beleg': '45001', 'datum': '2026-08-04', 'abgang': {'e2': 5, 'h1': 1}, 'zugang': {'e2': 5, 'h1': 1}},   # Tausch laut WinAB
                 {'lf': '2550077', 'art': 'Lieferschein', 'beleg': '45002', 'datum': '2026-09-05', 'abgang': {}, 'zugang': {'e2': 3}},
                 {'lf': '2550077', 'art': 'Lieferschein', 'beleg': '45003', 'datum': '2026-09-10', 'abgang': {'e2': 9}, 'zugang': {'e2': 4}},                   # 4 getauscht, 5 zurück
                 {'lf': '2550078', 'art': 'Lieferschein', 'beleg': '45010', 'datum': '2026-09-11', 'abgang': {'e2': 2}, 'zugang': {'e2': 2}}]}
wl = lambda **aend: {**json.loads(json.dumps(WL)), **aend}
st, r = V.call('leergut_winab_import', wl(vorschau=True))
lz = {x['nr']: x for x in r.get('lieferanten', [])}
check('Lieferantenstamm: Name, Versandart und Vorschlag (Konto mit passendem Namen) in der Vorschau – ohne Umsätze',
      st == 200 and lz['2550077']['name'] == 'Musterfleisch GmbH & Co. KG' and lz['2550077']['versandart'] == '1 · Direktlieferung' and lz['2550077']['vorschlag'] == must.get('id')
      and lz['2550078']['name'] == 'NURKURZ' and lz['2550078']['vorschlag'] is None and 'umsatz' not in json.dumps(r).lower(), lz)
check('Wareneingang: Tausch laut WinAB zählt nicht – Zugang bleibt (−5/−1, −3, Rückgabe +5 −4), reiner Tausch eines anderen Lieferanten −2',
      lz['2550077']['saldo'] == {'e2': -7, 'h1': -1} and lz['2550077']['belege'] == 3 and lz['2550078']['saldo'] == {'e2': -2} and r['zahlen']['tausch'] == 3, (lz, r.get('zahlen')))
st, r = V.call('leergut_winab_import', wl(zuordnung={'2550077': must['id'], '2550078': 'neu'}))
s = V.call('leergut_start')[1]
pz = {p.get('lieferantNr'): p for p in s['partner'] if p.get('lieferantNr')}
sal = {x['id']: x['saldo'] for x in s['konten']}
check('Zugeordnet: Konto „Musterfleisch“ mit Nummer, neues Konto mit Namen aus dem Stamm', st == 200 and pz['2550077']['id'] == must['id'] and pz['2550078']['name'] == 'NURKURZ (2550078)'
      and sal[must['id']] == {'e2': -7, 'h1': -1} and r['lieferantenNeu'] == ['NURKURZ (2550078)'], (r.get('zahlen'), r.get('lieferantenNeu')))
mb = [b for b in V.call('leergut_konto&partner=' + must['id'])[1]['bewegungen'] if b.get('quelle') == 'winab']
check('Buchungstext nennt den nicht gezählten Tausch', len(mb) == 3 and 'Tausch laut WinAB nicht gezählt (5 E2, 1 H1)' in mb[0]['text'] and mb[0]['abgang'] in ({}, []) and mb[0]['zugang'] == {'e2': 5, 'h1': 1}
      and mb[2]['abgang'] == {'e2': 5} and 'Tausch' not in mb[1]['text'], [(b['beleg'], b['abgang'], b['zugang'], b['text'][-80:]) for b in mb])
check('Versandart am Konto (Start): laut Lieferantenstamm', s.get('versand', {}).get(must['id']) == '1 · Direktlieferung', s.get('versand'))
# Lademittelbestand laut WinAB-Stammdaten (Zähler der Warenwirtschaft) je Konto: Lieferanten- bzw. Kundenstamm, nur zur Anzeige
storage_write('lieferanten', {'rev': 2, 'groups': [{'nr': '2550077', 'name': 'Musterfleisch GmbH & Co. KG', 'kurz': 'MUSTER', 'versandart': '1', 'lademittelbestand': '-1.234'},
                                                   {'nr': '2550078', 'name': '', 'kurz': 'NURKURZ', 'versandart': '', 'lademittelbestand': 'unlesbar'}]})
storage_write('kunden', {'rev': 2, 'customers': [{'id': 'klg000000001', 'nr': '9100006', 'firma': 'Fleischerei Beispiel', 'active': True, 'versandart': '1', 'wawi': {'lademittelbestand': 17}}]})
s = V.call('leergut_start')[1]
p6 = next(p for p in s['partner'] if p.get('kundenNr') == '9100006')
wb = s.get('winabBestand', {})
check('WinAB-Lademittelbestand je Konto: Lieferant aus dem Lieferantenstamm (-1.234), Kunde aus dem Kundenstamm, unlesbar → keiner',
      wb.get(must['id']) == [['2550077', -1234]] and wb.get(p6['id']) == [['9100006', 17]] and pz['2550078']['id'] not in wb
      and s['versand'].get(p6['id']) == '1 · Direktlieferung', (wb, s.get('versand')))
check('WinAB-Lademittelbestand: Leser sieht ihn auch (nur Anzeige, keine Umsätze)', L.call('leergut_start')[1].get('winabBestand', {}).get(must['id']) == [['2550077', -1234]])
# Führende Null: Konto von Hand mit „0091011“, der .XLS-Bericht liefert die Zahl 91011, die .CSV den Text „0091011“ – derselbe Kunde
st, r = V.call('leergut_partner_save', {'name': 'Testkunde Null (von Hand)', 'art': 'kunde', 'kundenNr': '0091011', 'lademittel': ['e2']})
nullk = r.get('partner', {})
st2, r2 = V.call('leergut_partner_save', {'name': 'Kunde ohne Null', 'art': 'kunde', 'kundenNr': '91011', 'lademittel': ['e2']})
check('WinAB-Kundennummer mit führender Null: dieselbe Nummer ohne Null ist doppelt (422)', st == 200 and nullk.get('kundenNr') == '0091011'
      and st2 == 422 and 'Testkunde Null (von Hand)' in r2.get('error', ''), (st, r, st2, r2))
# Altbestand des früheren Abgleichs ohne code_key: „0091011“ und ein angelegtes „Kunde (91011)“ nebeneinander. Speichern ohne
# geänderte Nummer bleibt möglich; wer die Nummer ändert, wird weiter geprüft.
sd = json.loads(storage_raw('leergut-stamm').split('?>\n', 1)[-1])
paar = {**nullk, 'id': 'pAltpaar91011', 'name': 'Kunde (91011)', 'kundenNr': '91011', 'rev': 1}
storage_write('leergut-stamm', {**sd, 'partner': sd['partner'] + [paar]})
st, r = V.call('leergut_partner_save', {'id': nullk['id'], 'rev': nullk['rev'], 'name': nullk['name'], 'art': 'kunde', 'kundenNr': '0091011', 'lademittel': ['e2'], 'notiz': 'Altpaar'})
st2, r2 = V.call('leergut_partner_save', {'id': paar['id'], 'rev': 1, 'name': paar['name'], 'art': 'kunde', 'kundenNr': '91011', 'lademittel': ['e2'], 'notiz': 'Altpaar'})
st3, r3 = V.call('leergut_partner_save', {'id': paar['id'], 'rev': 2, 'name': paar['name'], 'art': 'kunde', 'kundenNr': '00091011', 'lademittel': ['e2']})
storage_write('leergut-stamm', sd)
check('Altpaar „0091011“ / „Kunde (91011)“: beide speicherbar ohne geänderte Nummer, eine geänderte Nummer weiter 422',
      st == 200 and st2 == 200 and st3 == 422 and 'gehört schon' in r3.get('error', ''), (st, r.get('error'), st2, r2.get('error'), st3, r3.get('error')))
WN = {'bericht': {'datei': 'Lademittel_Null.XLS', 'von': '2026-01-01', 'bis': '2026-10-15', 'datum': '2026-10-15'},
      'kunden': [{'nr': '91011', 'name': 'Testkunde Null'}],
      'belege': [{'kd': '91011', 'art': 'Lieferschein', 'beleg': '510001', 'datum': '2026-05-04', 'abgang': {'e2': 6}, 'zugang': {}}]}
n0_ = len(V.call('leergut_start')[1]['partner'])
st, r = V.call('leergut_winab_import', WN)
s = V.call('leergut_start')[1]
bn = [b for b in V.call('leergut_konto&partner=' + nullk['id'])[1]['bewegungen'] if b.get('quelle') == 'winab']
check('WinAB .XLS mit Kundennummer ohne führende Null: kein zweites Konto, Beleg am Konto „0091011“, Nummer unverändert (GR-006)',
      st == 200 and r['zahlen']['kunden'] == 0 and r['zahlen']['neu'] == 1 and len(s['partner']) == n0_ and [b['abgang'] for b in bn] == [{'e2': 6}]
      and {p['id']: p['kundenNr'] for p in s['partner']}[nullk['id']] == '0091011', (st, r.get('zahlen'), r.get('neueKunden'), bn))
st, r = V.call('leergut_winab_import', {**WN, 'bericht': {**WN['bericht'], 'quelle': 'csv', 'dateiVon': '2026-01-01'}, 'kunden': [{'nr': '0091011'}],
                                        'belege': [{**WN['belege'][0], 'kd': '0091011'}], 'lieferanten': []})
check('… derselbe Beleg aus der .CSV (Text mit Null): unverändert, nicht doppelt gebucht', st == 200 and r['zahlen']['gleich'] == 1 and r['zahlen']['neu'] == 0
      and r['zahlen']['ausgeglichen'] == 0 and r['zahlen']['kunden'] == 0, r.get('zahlen'))
storage_write('kunden', {'rev': 3, 'customers': [{'id': 'klg000000001', 'nr': '9100006', 'firma': 'Fleischerei Beispiel', 'active': True, 'versandart': '1', 'wawi': {'lademittelbestand': 17}},
                                                 {'id': 'klg000000002', 'nr': '91011', 'firma': 'Testkunde Null', 'active': True, 'wawi': {'lademittelbestand': 4}}]})
check('WinAB-Lademittelbestand aus dem Kundenstamm auch bei führender Null am Konto', V.call('leergut_start')[1].get('winabBestand', {}).get(nullk['id']) == [['0091011', 4]],
      V.call('leergut_start')[1].get('winabBestand'))
# Konto mit „Tausch laut WinAB zählt“: der reine Tausch fällt weg, der gebuchte Beleg wird storniert
mp = next(p for p in s['partner'] if p['id'] == must['id'])
st, r = V.call('leergut_partner_save', {'id': mp['id'], 'rev': mp['rev'], 'name': mp['name'], 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'wareneingangTausch': True})
check('Partner: „Tausch laut WinAB zählt“ gespeichert', st == 200 and r['partner']['wareneingangTausch'] is True and r['partner']['lieferantNr'] == '2550077', r)
st, r = V.call('leergut_winab_import', wl())
sal = {x['id']: x['saldo'] for x in V.call('leergut_start')[1]['konten']}
check('Tausch zählt: reiner Tausch ausgeglichen (storniert), teilweiser Tausch geändert (9 ab, 4 zu: +5)', st == 200 and r['zahlen']['ausgeglichen'] == 1 and r['zahlen']['geaendert'] == 1
      and r['zahlen']['gleich'] == 2 and sal[must['id']] == {'e2': 2}, (r.get('zahlen'), sal.get(must['id'])))
mp = next(p for p in V.call('leergut_start')[1]['partner'] if p['id'] == must['id'])
V.call('leergut_partner_save', {'id': mp['id'], 'rev': mp['rev'], 'name': mp['name'], 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'wareneingangTausch': False})
# Sammelkonto: weitere Nummer ab einem Tag – Belege ab dann dort, davor beim bisherigen Konto
st, r = V.call('leergut_partner_save', {'name': 'Sammelkonto Test', 'art': 'spedition', 'lademittel': ['e2', 'h1'], 'lieferantNrWeitere': '2550077, 2550077', 'winabAb': '2026-09-01'})
sk = r.get('partner', {})
check('Sammelkonto: weitere Nummer und „WinAB ab“ gespeichert (doppelte entfällt)', st == 200 and sk.get('lieferantNrWeitere') == ['2550077'] and sk.get('winabAb') == '2026-09-01', r)
st, r = V.call('leergut_partner_save', {'name': 'Sammelkonto Doppelt', 'art': 'spedition', 'lademittel': ['e2'], 'lieferantNrWeitere': '2550077', 'winabAb': '2026-09-01'})
check('Sammelkonto: gleiche Nummer mit gleichem „WinAB ab“ → 422', st == 422 and 'Sammelkonto Test' in r.get('error', ''), r)
check('Sammelkonto: Nummer nur aus Ziffern (422)', V.call('leergut_partner_save', {'name': 'Sammelkonto X', 'art': 'spedition', 'lademittel': ['e2'], 'lieferantNrWeitere': '25-5'})[0] == 422)
st, r = V.call('leergut_winab_import', wl())
konto = lambda pid: [b['beleg'] for b in V.call('leergut_konto&partner=' + pid)[1]['bewegungen'] if b.get('quelle') == 'winab' and not b.get('storno')]
check('Sammelkonto: Belege ab 01.09. umgebucht (storniert und neu), August bleibt beim bisherigen Konto',
      st == 200 and r['zahlen']['geaendert'] == 2 and konto(sk['id']) == ['Lieferschein 45002', 'Lieferschein 45003'] and konto(must['id']) == ['Lieferschein 45001'], (r.get('zahlen'), konto(sk['id']), konto(must['id'])))
# „WinAB ab“ vor dem Zeitraum: Lieferantenbelege ab diesem Tag (z. B. Bochumer 2025), Kunden weiter ab „von“
mp = next(p for p in V.call('leergut_start')[1]['partner'] if p['id'] == must['id'])
st, r = V.call('leergut_partner_save', {'id': mp['id'], 'rev': mp['rev'], 'name': mp['name'], 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'winabAb': '2025-11-01'})
alt25 = {'lf': '2550077', 'art': 'Lieferschein', 'beleg': '44001', 'datum': '2025-11-12', 'abgang': {'e2': 7}, 'zugang': {'e2': 7}}
check('Lieferantenbeleg vor „von“ ohne „lfVon“ (ältere Oberfläche) → Fehler', V.call('leergut_winab_import', wl(belege=WL['belege'] + [alt25], vorschau=True))[1].get('fehler'))
st, r = V.call('leergut_winab_import', wl(bericht={**WL['bericht'], 'lfVon': '2025-11-01'}, belege=WL['belege'] + [alt25]))
check('Sammelkonto: WinAB-Lademittelbestand der weiteren Nummer', V.call('leergut_start')[1]['winabBestand'].get(sk['id']) == [['2550077', -1234]])
check('„WinAB ab“ 01.11.2025: Wareneingang vom 12.11.2025 gebucht', st == 200 and r['zahlen']['neu'] == 1 and konto(must['id']) == ['Lieferschein 44001', 'Lieferschein 45001'], (r.get('zahlen'), konto(must['id'])))
mp = next(p for p in V.call('leergut_start')[1]['partner'] if p['id'] == must['id'])
V.call('leergut_partner_save', {'id': mp['id'], 'rev': mp['rev'], 'name': mp['name'], 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'winabAb': '2026-08-10'})
st, r = V.call('leergut_winab_import', wl(bericht={**WL['bericht'], 'lfVon': '2025-11-01'}, belege=WL['belege'] + [alt25]))
check('„WinAB ab“ später gesetzt: ältere Belege des Kontos werden storniert und nicht mehr gebucht', st == 200 and r['zahlen']['vorStart'] == 2 and r['zahlen']['vorBeginnStorniert'] == 2
      and r['zahlen']['ausgeglichen'] == 0 and konto(must['id']) == [], (r.get('zahlen'), konto(must['id'])))
grd = [b['storno']['grund'] for b in V.call('leergut_konto&partner=' + must['id'])[1]['bewegungen'] if b.get('quelle') == 'winab' and b.get('storno')]
check('„WinAB ab“ später gesetzt: Grund der Stornierung', any('vor „WinAB-Belege ab“ des Kontos' in g for g in grd), grd)

# ── Excel-Liste und WinAB: keine doppelten Buchungen (Wunsch des Inhabers 06.11.2026, Bochumer doppelt) ──
# Bis zur letzten Excel-Buchung eines Kontos gilt die Excel-Liste: WinAB-Belege mit gleicher Menge (±3 Tage) nicht buchen,
# am selben Tag mit anderer Menge nicht buchen und zeigen, ohne Gegenstück buchen („fehlt in der Excel-Liste“); früher doppelt gebuchte stornieren.
st, r = V.call('leergut_partner_save', {'name': 'Excel-Testlieferant', 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'lieferantNr': '2660001', 'winabAb': '2025-06-01'})
xl = r.get('partner', {})
ls = lambda nr, dt, zu: {'lf': '2660001', 'art': 'Lieferschein', 'beleg': nr, 'datum': dt, 'abgang': dict(zu), 'zugang': dict(zu)}   # Tausch laut WinAB
XW = {'bericht': {'datei': 'Lademittelbewegungen_Excel.csv', 'von': '2026-01-01', 'bis': '2026-10-20', 'datum': '2026-10-20', 'dateiVon': '2025-01-02', 'lfVon': '2025-06-01', 'quelle': 'csv'},
      'kunden': [], 'lieferanten': [{'nr': '2660001', 'lieferscheine': 6}],
      'belege': [ls('41330', '2025-07-04', {'e2': 27, 'h1': 1}), ls('41356', '2025-07-09', {'e2': 32, 'h1': 1}), ls('41400', '2025-07-15', {'e2': 10}),
                 ls('41500', '2025-07-20', {'e2': 5}), ls('41600', '2025-09-01', {'e2': 7})]}
st, r = V.call('leergut_winab_import', XW)
check('Excel-Abgleich: ohne Excel-Liste alle 5 Wareneingänge gebucht (Stand vor der Bereinigung)', st == 200 and r['zahlen']['neu'] == 5 and r['zahlen']['inExcel'] == 0, r.get('zahlen'))
# Excel-Liste des Kontos (wie aus dem Datenpaket, Quelle „import“): 04.07. ohne H1, 09.07. gleich, 14.07. (WinAB 15.07.), Rückgabe 01.08.
roh = storage_raw('leergut-bewegungen')
bd = json.loads(roh.split('\n', 1)[1] if roh.startswith('<?php') else roh)
xe = lambda i, dt, typ, ab, zu, beleg: {'id': 'bxl' + i, 'partner': xl['id'], 'datum': dt, 'typ': typ, 'abgang': ab, 'zugang': zu, 'beleg': beleg, 'text': 'Excel-Zeile ' + i,
                                         'quelle': 'import', 'erfasst': {'t': '2026-10-29T08:00:00Z', 'von': 'Test', 'vonId': 'u0'}, 'storno': None}
bd['liste'] += [xe('13', '2025-07-04', 'bewegung', {}, {'e2': 27}, '126717'), xe('14', '2025-07-09', 'bewegung', {}, {'e2': 32, 'h1': 1}, '126835'),
                xe('15', '2025-07-14', 'bewegung', {}, {'e2': 10}, '126900'), xe('16', '2025-08-01', 'abholung', {'e2': 50}, {}, 'Abholung')]
bd['rev'] = bd.get('rev', 0) + 1
storage_write('leergut-bewegungen', bd)
XW2 = {**XW, 'belege': XW['belege'] + [ls('41550', '2025-07-25', {'e2': 3})]}
st, r = V.call('leergut_winab_import', {**XW2, 'vorschau': True})
zz = r.get('zahlen', {})
check('Excel-Abgleich (Vorschau): 2 schon in der Excel-Liste (09.07. gleich, 15.07. ±1 Tag), 1 abweichend (04.07. ohne H1), 2 fehlen, 3 doppelte werden storniert',
      st == 200 and zz.get('inExcel') == 2 and zz.get('abweichend') == 1 and zz.get('nurWinab') == 2 and zz.get('doppeltStorniert') == 3 and zz.get('neu') == 1 and zz.get('gleich') == 2, zz)
ab = r.get('abweichend') or [{}]
check('Excel-Abgleich (Vorschau): abweichender Beleg mit beiden Mengen und Excel-Beleg', len(r.get('abweichend', [])) == 1 and ab[0].get('beleg') == 'Lieferschein 41330'
      and ab[0].get('winab') == {'e2': -27, 'h1': -1} and ab[0].get('excel') == {'e2': -27} and ab[0].get('excelBeleg') == '126717' and ab[0].get('name') == 'Excel-Testlieferant', ab)
st, r = V.call('leergut_winab_import', XW2)
kb = V.call('leergut_konto&partner=' + xl['id'])[1]['bewegungen']
aktiv = {b['beleg']: b for b in kb if b.get('quelle') == 'winab' and not b.get('storno')}
weg = {b['beleg']: b['storno']['grund'] for b in kb if b.get('quelle') == 'winab' and b.get('storno')}
sal = {x['id']: x['saldo'] for x in V.call('leergut_start')[1]['konten']}
check('Excel-Abgleich: doppelte storniert mit Grund, fehlende und spätere gebucht', st == 200 and set(aktiv) == {'Lieferschein 41500', 'Lieferschein 41550', 'Lieferschein 41600'}
      and 'steht schon in der Excel-Liste' in weg.get('Lieferschein 41356', '') and 'weicht von der Excel-Liste ab' in weg.get('Lieferschein 41330', '')
      and 'steht schon in der Excel-Liste' in weg.get('Lieferschein 41400', ''), (sorted(aktiv), weg))
check('Excel-Abgleich: Text „fehlt in der Excel-Liste“ nur im Excel-Zeitraum', 'fehlt in der Excel-Liste' in aktiv['Lieferschein 41550']['text'] and 'fehlt in der Excel-Liste' not in aktiv['Lieferschein 41600']['text'])
check('Excel-Abgleich: Saldo = Excel-Liste + fehlende + spätere WinAB-Belege (E2 −27 −32 −10 +50 −5 −3 −7 = −34, H1 −1)', sal.get(xl['id']) == {'e2': -34, 'h1': -1}, sal.get(xl['id']))
check('Excel-Abgleich: Excel-Buchungen bleiben unverändert', sum(1 for b in kb if b.get('quelle') == 'import' and not b.get('storno')) == 4)
st, r = V.call('leergut_winab_import', XW2)
zz = r.get('zahlen', {})
check('Excel-Abgleich: erneut dieselbe Datei – nichts mehr zu tun', st == 200 and zz.get('doppeltStorniert') == 0 and zz.get('neu') == 0 and zz.get('ausgeglichen') == 0 and zz.get('gleich') == 3 and zz.get('inExcel') == 2, zz)
check('Protokoll: Abgleich nennt die Excel-Liste', 'schon in der Excel-Liste (0 doppelte storniert)' in json.dumps(A.call('log')[1], ensure_ascii=False))
# Ohne eigenes „WinAB-Belege ab“: WinAB zählt erst nach der letzten Buchung der Excel-Liste (01.08.2025) – frühere WinAB-Buchungen werden storniert
xp = next(p for p in V.call('leergut_start')[1]['partner'] if p['id'] == xl['id'])
V.call('leergut_partner_save', {'id': xp['id'], 'rev': xp['rev'], 'name': xp['name'], 'art': 'lieferant', 'lademittel': ['e2', 'h1'], 'winabAb': ''})
st, r = V.call('leergut_winab_import', XW2)
zz = r.get('zahlen', {})
kb = V.call('leergut_konto&partner=' + xl['id'])[1]['bewegungen']
aktiv = sorted(b['beleg'] for b in kb if b.get('quelle') == 'winab' and not b.get('storno'))
sal = {x['id']: x['saldo'] for x in V.call('leergut_start')[1]['konten']}
check('Excel-Konto ohne „WinAB ab“: Belege bis zum Ende der Excel-Liste storniert (Grund), nur der spätere bleibt, Excel unverändert',
      st == 200 and zz.get('vorBeginnStorniert') == 2 and zz.get('vorStart') == 5 and aktiv == ['Lieferschein 41600'] and sal.get(xl['id']) == {'e2': -26, 'h1': -1}
      and any('vor dem Ende der Excel-Liste' in (b.get('storno') or {}).get('grund', '') for b in kb)
      and sum(1 for b in kb if b.get('quelle') == 'import' and not b.get('storno')) == 4, (zz, aktiv, sal.get(xl['id'])))
# Konto ohne Excel-Liste und ohne „WinAB ab“: ältere Buchungen vor „Übernehmen ab“ bleiben – nur mit „aeltereStornieren“ storniert
st, r = V.call('leergut_partner_save', {'name': 'Altlieferant Test', 'art': 'lieferant', 'lademittel': ['e2'], 'lieferantNr': '2660002', 'winabAb': '2025-03-01'})
al = r.get('partner', {})
AW = {'bericht': {**XW['bericht'], 'lfVon': '2025-01-02'}, 'kunden': [], 'lieferanten': [{'nr': '2660002', 'lieferscheine': 2}],
      'belege': [{**ls('47001', '2025-03-10', {'e2': 4}), 'lf': '2660002'}, {**ls('47002', '2026-02-10', {'e2': 6}), 'lf': '2660002'}]}
V.call('leergut_winab_import', AW)
ap = next(p for p in V.call('leergut_start')[1]['partner'] if p['id'] == al['id'])
V.call('leergut_partner_save', {'id': ap['id'], 'rev': ap['rev'], 'name': ap['name'], 'art': 'lieferant', 'lademittel': ['e2'], 'winabAb': ''})
st, r = V.call('leergut_winab_import', AW)
ak = lambda: sorted(b['beleg'] for b in V.call('leergut_konto&partner=' + al['id'])[1]['bewegungen'] if b.get('quelle') == 'winab' and not b.get('storno'))
check('Ohne Excel und „WinAB ab“: Buchung vor „Übernehmen ab“ bleibt ohne Option (nicht ausgeglichen)', st == 200 and r['zahlen']['vorBeginnStorniert'] == 0 and r['zahlen']['ausgeglichen'] == 0
      and ak() == ['Lieferschein 47001', 'Lieferschein 47002'], (r.get('zahlen'), ak()))
st, r = V.call('leergut_winab_import', {**AW, 'bericht': {**AW['bericht'], 'aeltereStornieren': True}, 'vorschau': True})
check('„Ältere stornieren“ (Vorschau): zählt die Buchung, schreibt nichts', st == 200 and r['zahlen']['vorBeginnStorniert'] >= 1 and ak() == ['Lieferschein 47001', 'Lieferschein 47002'], r.get('zahlen'))
st, r = V.call('leergut_winab_import', {**AW, 'bericht': {**AW['bericht'], 'aeltereStornieren': True}})
check('„Ältere stornieren“: Buchung vor „Übernehmen ab“ storniert, spätere bleibt', st == 200 and r['zahlen']['vorBeginnStorniert'] >= 1 and ak() == ['Lieferschein 47002'], (r.get('zahlen'), ak()))

# ── Dachser-Liste „Unterkonto-Vorspediteur“ (Mail „Infos von Fa. DACHSER“) ──
# Erfundene Liste im Aufbau der Dachser-Mail: Seitenkopf mit Anschrift, je Fall drei Zeilen, Saldo „zu Gunsten DA“.
def dachser_liste(faelle, per='31.10.26', saldo=None, seiten=2):
    kopf = lambda s: [f'\f      Unterkonto-Vorspediteur          404/09999999      UK                     Seite:   {s}',
                      f'      per   {per}     Letzter Abschluss: 30.09.2026                          14.11.2026', '',
                      '                                                       DACHSER SE', '         TESTKUNDE GMBH', '         TESTSTR. 1', '',
                      '         20000 TESTSTADT', '', '      ' + '-' * 84, '      Auft.Dat  Absender                                                SendungsNr.',
                      '                Empfänger', '      Zust.Dat  Anz   PM  Grund', '      ' + '-' * 84]
    z = kopf(1)
    for i, (auf, nr, name, ort, zug, anz, pm, kz, sendung) in enumerate(faelle):
        if seiten > 1 and i == len(faelle) // 2:
            z += kopf(2)
        z += [f'      {auf:>8}  09999999  TESTKUNDE GMBH        TESTSTADT', f'                {nr}  {name:<20}  {ort}', '',
              f'      {zug:>8}  {anz:>5} {pm}  {kz}  Abschreibung lt. Empfänger                 {sendung}', '      ' + '-' * 84]
    if saldo is not None:
        z += ['', f'      Unterkonto Saldo per {per[:6]}20{per[6:]}             - - -  Einzeldarstellung  - - -',
              '                                                   Einweg Schrott K-Eigen   Sonst']
        z += [f'      {pm:<2}   {n:>4}   zu Gunsten DA 404                                           {n:>5}' for pm, n in saldo.items()]
        z += ['', '      Dieser Saldo wird von uns auf Ihr Packmittelkonto 09999999 umgebucht.']
    return '\n'.join(z) + '\n'


def als_mail(text):
    """Gespeicherte Mail (.eml) wie vom Dachser-Mailprogramm: quoted-printable, ISO-8859-1, umgebrochene Zeilen."""
    import quopri
    rumpf = quopri.encodestring(text.replace('\n', '\r\n').encode('iso-8859-1')).decode('ascii')
    return ('From: <packmittel@example.invalid>\r\nSubject: Infos von Fa. DACHSER\r\nMIME-Version: 1.0\r\nContent-Type: text/plain;\r\n charset="iso-8859-1"\r\n'
            'Content-Transfer-Encoding: quoted-printable\r\n\r\n' + rumpf)


DF = [('2.10.26', '09900001', 'TESTMARKT NORD GMBH', 'MUSTERSTADT', '3.10.26', 12, 'E2', 'R', '09900000001'),
      ('2.10.26', '09900001', 'TESTMARKT NORD GMBH', 'MUSTERSTADT', '3.10.26', 2, 'H1', 'R', '09900000001'),
      ('5.10.26', '09900002', 'REWE TESTMARKT OHG', 'TESTHAUSEN', '6.10.26', 1, 'H1', 'R', '09900000002'),
      ('6.10.26', '09900003', 'FLEISCHEREI PROBE', 'BEISPIELORT', '7.10.26', 4, 'E2', 'K', '09900000003'),
      ('6.10.26', '09900003', 'FLEISCHEREI PROBE', 'BEISPIELORT', '7.10.26', 4, 'E2', 'K', '09900000003'),
      ('8.10.26', '09900004', 'GITTER UND CO', 'ORT', '9.10.26', 2, 'GB', 'R', '09900000004'),
      ('9.10.26', '09900005', 'BÄCKEREI MÜLLER', 'KÖLN', '10.10.26', 1, 'E2', 'R', '09900000005'),
      ('7.04.26', '46600001', 'BEISPIEL-SCHLACHTEREI', 'MUSTERDORF', '8.04.26', 72, 'E2', 'R', '04606394990')]
DL = dachser_liste(DF, saldo={'E2': 93, 'H1': 3, 'GB': 2})
abschr = lambda: Bb.call('leergut_start')[1]['abschreibungen']
nach_sendung = lambda: {d['sendung']: d for d in abschr()}
check('Dachser-Liste: nur ansehen 403, ohne Anmeldung kein Zugang', L.call('leergut_dachser_import', {'text': DL, 'vorschau': True})[0] == 403
      and N.call('leergut_dachser_import', {'text': DL, 'vorschau': True})[0] in (401, 403, 404))
check('Dachser-Liste: leerer Text 422, Text ohne Liste 422', Bb.call('leergut_dachser_import', {'text': '  ', 'vorschau': True})[0] == 422
      and 'keine Dachser-Liste' in Bb.call('leergut_dachser_import', {'text': 'Hallo, anbei die Liste.', 'vorschau': True})[1].get('error', ''))
n_d = len(abschr())
st, r = Bb.call('leergut_dachser_import', {'text': DL, 'vorschau': True})
z = r.get('zahlen', {})
check('Dachser-Vorschau: Zeilen, Sendungen, neu, schon erfasst, REWE nur H1, mehrfach, unbekanntes Packmittel, Summe = Saldo laut Dachser',
      st == 200 and r['per'] == '2026-10-31' and r['konto'] == '404/09999999' and z == {'zeilen': 7, 'sendungen': 5, 'neu': 4, 'ergaenzt': 0, 'schon': 1, 'abweichend': 0, 'ignoriert': 1, 'doppelt': 1}
      and r['summe'] == {'e2': 93, 'h1': 3} and r['saldo'] == {'e2': 93, 'h1': 3} and r['unbekannt'] == {'GB': 1}
      and r['doppelt'] == [{'sendung': '09900000003', 'empfaenger': 'Fleischerei Probe', 'lm': 'e2'}] and r['text'] is None, r)
check('Dachser-Vorschau schreibt nichts', len(abschr()) == n_d)
st, r = Bb.call('leergut_dachser_import', {'text': DL})
ns = nach_sendung()
d1, d2, d3, d5 = (ns.get(f'0990000000{i}', {}) for i in (1, 2, 3, 5))
check('Dachser übernommen: je Sendung ein Fall mit allen Lademitteln, Felder aus der Liste, Herkunft und Verlauf',
      st == 200 and r['zahlen']['neu'] == 4 and len(abschr()) == n_d + 4 and d1.get('menge') == {'e2': 12, 'h1': 2} and d1['empfaenger'] == 'Testmarkt Nord Gmbh'
      and d1['empfaengerNr'] == '09900001' and d1['ort'] == 'Musterstadt' and d1['auftrag'] == '2026-10-02' and d1['zugestellt'] == '2026-10-03'
      and d1['grund'] == 'Abschreibung lt. Empfänger (Kz. R)' and d1['status'] == 'offen' and d1['quelle'] == 'dachser'
      and 'Dachser-Liste per 31.10.2026' in d1['verlauf'][0]['was'] and d1['erfasst']['von'] == 'Bea Buchen', d1)
check('Dachser: REWE nur mit H1 → „Nicht zu beachten“, mehrfach genannte Menge addiert, Umlaute', d2.get('status') == 'ignoriert' and 'REWE' in d2.get('notiz', '')
      and d3.get('menge') == {'e2': 8} and d3['grund'].endswith('(Kz. K)') and d5.get('empfaenger') == 'Bäckerei Müller' and d5['ort'] == 'Köln'
      and '09900000004' not in ns and ns['04606394990']['menge'] == {'e2': 72, 'h1': 2}, (d2, d3, d5))
st, r = Bb.call('leergut_dachser_import', {'text': DL, 'vorschau': True})
check('Dachser: dieselbe Liste noch einmal – alles schon erfasst', st == 200 and r['zahlen']['neu'] == 0 and r['zahlen']['schon'] == 5 and r['zahlen']['ergaenzt'] == 0, r.get('zahlen'))
st, r = Bb.call('leergut_dachser_import', {'text': als_mail(DL), 'vorschau': True})
check('Dachser: gespeicherte Mail (.eml, quoted-printable, ISO-8859-1) – lesbarer Text zurück', st == 200 and r['zahlen']['schon'] == 5 and r['zahlen']['neu'] == 0
      and 'Unterkonto-Vorspediteur' in (r.get('text') or '') and 'BÄCKEREI MÜLLER' in r['text'] and 'Content-Transfer-Encoding' not in r['text'], r.get('zahlen'))
DL2 = dachser_liste([('6.10.26', '09900003', 'FLEISCHEREI PROBE', 'BEISPIELORT', '7.10.26', 1, 'H1', 'K', '09900000003'),
                     ('2.10.26', '09900001', 'TESTMARKT NORD GMBH', 'MUSTERSTADT', '3.10.26', 10, 'E2', 'R', '09900000001'),
                     ('5.10.26', '09900002', 'REWE TESTMARKT OHG', 'TESTHAUSEN', '6.10.26', 3, 'E2', 'R', '09900000002')], per='30.11.26', seiten=1)
st, r = Bb.call('leergut_dachser_import', {'text': DL2})
ns = nach_sendung(); neu2 = [d for d in abschr() if d['sendung'] == '09900000002']
check('Dachser: fehlendes Lademittel eines offenen Falls ergänzt, andere Menge nur gemeldet, abgeschlossener Fall → neuer Fall',
      st == 200 and r['zahlen'] == {'zeilen': 3, 'sendungen': 3, 'neu': 1, 'ergaenzt': 1, 'schon': 0, 'abweichend': 1, 'ignoriert': 0, 'doppelt': 0}
      and r['abweichend'] == [{'sendung': '09900000001', 'empfaenger': 'Testmarkt Nord Gmbh', 'lm': 'e2', 'erfasst': 12, 'dachser': 10}]
      and ns['09900000003']['menge'] == {'e2': 8, 'h1': 1} and 'ergänzt: H1 1' in ns['09900000003']['verlauf'][-1]['was'] and ns['09900000001']['menge'] == {'e2': 12, 'h1': 2}
      and len(neu2) == 2 and {d['status'] for d in neu2} == {'ignoriert', 'offen'} and [d['menge'] for d in neu2 if d['status'] == 'offen'] == [{'e2': 3}], (r.get('zahlen'), neu2))
kaputt = DL2.replace('      7.10.26      1 H1', '     31.02.26      1 H1')
st, r = Bb.call('leergut_dachser_import', {'text': kaputt, 'vorschau': True})
st2, r2 = Bb.call('leergut_dachser_import', {'text': kaputt})
check('Dachser: unlesbares Datum → Fehler mit Zeile, Übernehmen 422', st == 200 and len(r['fehler']) == 1 and 'Zustelldatum' in r['fehler'][0]['text'] and st2 == 422, (r, st2))
DL4 = dachser_liste([('12.10.26', '09900021', 'MINUSMARKT', 'TESTORT', '13.10.26', -2, 'E2', 'R', '09900000021'),
                     ('12.10.26', '09900022', 'NULLMARKT', 'TESTORT', '13.10.26', 2, 'E2', 'R', '09900000022'),
                     ('12.10.26', '09900022', 'NULLMARKT', 'TESTORT', '13.10.26', -2, 'E2', 'R', '09900000022')], per='30.11.26', seiten=1)
n_d = len(abschr())
st, r = Bb.call('leergut_dachser_import', {'text': DL4})
ns = nach_sendung()
check('Dachser: Anzahl −2 → keine Abschreibung, nur Abweichung (erfasst 0); +2 und −2 in einer Sendung → nichts angelegt',
      st == 200 and len(abschr()) == n_d and '09900000021' not in ns and '09900000022' not in ns and r['zahlen']['neu'] == 0
      and r['abweichend'] == [{'sendung': '09900000021', 'empfaenger': 'Minusmarkt', 'lm': 'e2', 'erfasst': 0, 'dachser': -2}], r)

# Sehr lange Zeilen gehen nicht mehr durch die Zeilen-Regexe: die Fallzeile „… (.+?)\s+(\d{8,14})\s*$“ brauchte dafür
# quadratisch viel Rechenzeit (isoliert gemessen 15 s bei 100 KB, 79 s bei 200 KB; bei den zugelassenen 2 MB etwa eine
# halbe Stunde) und hielt dabei einen PHP-Prozess des gemeinsamen Mitarbeiter-Containers fest – preg_match läuft in C
# und wird von max_execution_time nicht unterbrochen. Geprüft wird nicht mit einer Wartezeit, sondern an der Antwortzeit.
DL3 = dachser_liste([('2.10.26', '09900001', 'TESTMARKT NORD GMBH', 'MUSTERSTADT', '3.10.26', 12, 'E2', 'R', '09900000001')], per='31.12.26', seiten=1)
lang_harmlos = '      Hinweis: ' + 'ein sehr langer Absatz ohne Fall ' * 3000          # kein Fall: wird wie jede andere Zeile übergangen
lang_fall = '      3.10.26     12 E2  R  ' + 'A' * 100000 + ' ' * 100000             # Fallzeile ohne Sendungsnummer: der teure Fall
vorher = len(abschr())
st, r = Bb.call('leergut_dachser_import', {'text': DL3 + lang_harmlos + '\n', 'vorschau': True})
check('Dachser: langer Absatz ohne Fall blockiert den Import nicht, echte Fallzeile weiter erkannt',
      st == 200 and not r.get('fehler') and r['zahlen']['zeilen'] == 1 and r['zahlen']['schon'] == 1, r)
t0 = time.monotonic()
st, r = Bb.call('leergut_dachser_import', {'text': DL3 + lang_fall + '\n', 'vorschau': True})
dauer = time.monotonic() - t0
check('Dachser: überlange Fallzeile wird nicht geparst – Fehler „Zeile zu lang“ mit Zeilennummer, Antwort in Sekunden',
      st == 200 and dauer < 10 and [f['text'] for f in r.get('fehler', [])] == ['Zeile zu lang (höchstens 300 Zeichen)']
      and r['fehler'][0]['zeile'] == len(DL3.split('\n')), (st, round(dauer, 2), r))
st, r = Bb.call('leergut_dachser_import', {'text': DL3 + lang_fall + '\n'})
check('Dachser: überlange Fallzeile beim Übernehmen 422, nichts gespeichert', st == 422 and len(abschr()) == vorher, (st, vorher, len(abschr())))

# ── Protokoll ──
log = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Buchung, Storno, Abstimmung, Export, Datenpaket, WinAB', all(t in log for t in ('Leergut: Bewegung gebucht – Test-Spedition Nord', 'Leergut: Bewegung storniert',
      'Leergut: Abstimmung Test-Spedition Nord zum 2026-01-31 gespeichert (Widersprochen)', 'Leergut: Bilanz zum 2026-02-28 als CSV', 'Leergut: Datenpaket übernommen (vorhandene Daten ersetzt)',
      'Leergut: WinAB-Lademittelbewegungen 2026-01-01 bis 2026-10-15 abgeglichen – 2 neue Kundenkonten, 4 neue Belege',
      'Leergut: WinAB-Lademittelbewegungen 2026-01-01 bis 2026-10-20 abgeglichen – 1 neues Kundenkonto, 1 neues Lieferantenkonto, 3 neue Belege',
      'Leergut: Leergut bei Kunden als CSV heruntergeladen (3 Kunden)',
      'Leergut: Dachser-Liste per 2026-10-31 eingelesen – 4 neue Abschreibungen, 0 ergänzt, 1 schon erfasst, 0 abweichend')))
check('Protokoll ohne Notizen, Belegnummern und Kundennamen', 'LS-1001' not in log and 'nicht verbucht' not in log and '500001' not in log and 'Testkunde Nord' not in log)


# ── Oberfläche ──
s = V.call('leergut_start')[1]
HEUTE = s['heute']
HEUTE_DE = f'{HEUTE[8:10]}.{HEUTE[5:7]}.{HEUTE[:4]}'
namen = {p['name']: p['id'] for p in s['partner']}
SP = namen['Beispiel-Spedition']
saldo_sp = {x['id']: x for x in s['konten']}[SP]['saldo']


def vz(n):
    return ('+' if n > 0 else '−' if n < 0 else '') + f'{abs(n):,}'.replace(',', '.')


with sync_playwright() as p:
    br = p.chromium.launch()

    def text(pg, sel):
        return pg.inner_text(sel).replace('\xa0', ' ').replace(' ', ' ')   # Zahlenformat: geschützte Leerzeichen vor €

    def anmelden(user, pw, ip, breite=1280, thema='light', hoehe=900, ziel='#lg-app:not([hidden])'):
        ctx = br.new_context(viewport={'width': breite, 'height': hoehe}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin',
                             color_scheme=thema, accept_downloads=True)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/leergut/'); pg.wait_for_selector(ziel)
        return ctx, pg

    def zurueckhalten(pg, muster, anzahl=1):
        """Hält die ersten Anfragen an; liefert die Liste der gehaltenen (route.continue_() lässt sie später weiterlaufen)."""
        halten = []
        pg.route(muster, lambda x: halten.append(x) if len(halten) < anzahl else x.continue_())
        return halten

    def verspaetet(pg, route):
        """Gehaltene Anfrage beantworten lassen und warten, bis die Seite die Antwort verarbeitet hat."""
        with pg.expect_response(lambda x: x.request == route.request) as antwort:
            route.continue_()
        antwort.value.finished()
        pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")

    def zu(pg, sel):
        pg.wait_for_selector(sel + '[open]', state='hidden')

    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12')
    pg.wait_for_selector('#lg-u-kpis .lg-kpi')
    check('Übersicht: Adresse #uebersicht, Kennzahlen, Fristen, Salden mit Partnern', pg.url.endswith('#uebersicht') and pg.locator('#lg-u-kpis .lg-kpi').count() == 4
          and pg.locator('#lg-u-fristen .lg-frist').count() >= 2 and 'Beispiel-Schlachthof' in text(pg, '#lg-u-salden') and 'Summe aller Konten' in text(pg, '#lg-u-salden'))
    check('Verwalten: Schnellaktionen und Reiter Einstellungen sichtbar', pg.is_visible('#lg-neu-bewegung') and pg.is_visible('#lg-tabs [data-tab="einstellungen"]'))
    pg.screenshot(path=os.path.join(SH, 'leergut_uebersicht_1280.png'), full_page=True)

    # Konto mit Saldo-Karten
    pg.click('#lg-tabs [data-tab="konten"]')
    pg.click(f'#lg-k-liste [data-konto="{SP}"]'); pg.wait_for_selector('.lg-saldo')
    karten = text(pg, '#lg-k-detail .lg-salden')
    check('Konto: Adresse #konten/<Partner>, Karte je Lademittel mit Saldo, bestätigt (31.01.2026) und offen', pg.url.endswith('#konten/' + SP)
          and pg.locator('.lg-saldo').count() == 3 and vz(saldo_sp['e2']) in karten and 'davon bestätigt (31.01.2026)' in karten and 'davon offen' in karten, karten)
    check('Konto: Bewegungen mit laufendem Saldo und Herkunft', '= ' + vz(saldo_sp['e2']) in text(pg, '#lg-k-detail') and 'aus Excel' in text(pg, '#lg-k-detail'))
    # viele Partner (Liste im Test verlängert): das Suchfeld behält seine Höhe, nur die Liste rollt
    hoehe = pg.evaluate("""() => { const l = document.querySelector('.lg-liste'), n = l.children.length; while (l.children.length < 60) l.append(l.firstElementChild.cloneNode(true));
      const h = ['#lg-k-suche', '#lg-k-art'].map((s) => Math.round(document.querySelector(s).getBoundingClientRect().height)); while (l.children.length > n) l.lastElementChild.remove(); return h; }""")
    check('Konten: Suchfeld auch bei 60 Partnern so hoch wie die Auswahl darunter', hoehe[0] == hoehe[1] and hoehe[0] >= 36, hoehe)
    pg.fill('#lg-k-suche', 'schlacht')
    check('Konten: Suche', pg.locator('#lg-k-liste [data-konto]').count() == 1)
    pg.fill('#lg-k-suche', '')
    pg.screenshot(path=os.path.join(SH, 'leergut_konto_1280.png'), full_page=True)

    # Eingabemaske Bewegung
    pg.click('[data-k-aktion="bewegung"]'); pg.wait_for_selector('#dlg-bewegung[open]')
    check('Bewegung: Partner vorausgewählt, Datum heute, Lademittel des Partners', pg.input_value('#bw-partner') == SP and pg.input_value('#bw-datum') == HEUTE
          and pg.locator('#bw-mengen tr').count() == 3)
    pg.fill('#bw-mengen [data-seite="a"][data-lm="e2"]', 'zwölf'); pg.click('#bw-form [type="submit"]')
    check('Bewegung: Text statt Zahl wird vor dem Senden gemeldet', 'ganze Stückzahlen' in text(pg, '#bw-meldung') and pg.get_attribute('#bw-mengen [data-seite="a"][data-lm="e2"]', 'aria-invalid') == 'true')
    for falsch_ in ('1.5', '2.50'):   # Punkt nur als Tausenderpunkt wie im Server: kein stilles 15 bzw. 250
        pg.evaluate("document.querySelector('#bw-meldung').textContent = ''")
        pg.fill('#bw-mengen [data-seite="a"][data-lm="e2"]', falsch_); pg.click('#bw-form [type="submit"]')
        pg.wait_for_function("document.querySelector('#bw-meldung').textContent !== '' || !document.querySelector('#dlg-bewegung').open")
        check(f'Bewegung: „{falsch_}“ ist keine Stückzahl (Saldo danach „?“, nicht gebucht)', 'ganze Stückzahlen' in text(pg, '#bw-meldung')
              and pg.get_attribute('#bw-mengen [data-seite="a"][data-lm="e2"]', 'aria-invalid') == 'true' and '?' in text(pg, '#bw-mengen [data-danach="e2"]')
              and pg.is_visible('#dlg-bewegung'), (text(pg, '#bw-meldung'), text(pg, '#bw-mengen [data-danach="e2"]')))
    pg.fill('#bw-mengen [data-seite="a"][data-lm="e2"]', '1.200'); pg.fill('#bw-mengen [data-seite="z"][data-lm="e2"]', '200'); pg.fill('#bw-beleg', 'UI-LS-1')
    check('Bewegung: Saldo danach rechnet mit', vz(saldo_sp['e2'] + 1000) in text(pg, '#bw-mengen [data-danach="e2"]'), text(pg, '#bw-mengen'))
    pg.check('#bw-alle')
    check('Bewegung: alle aktiven Lademittel zeigen (ohne Karton), Eingaben bleiben', pg.locator('#bw-mengen tr').count() == len([x for x in s['lademittel'] if x['aktiv']]) and pg.input_value('#bw-mengen [data-seite="a"][data-lm="e2"]') == '1.200')
    pg.screenshot(path=os.path.join(SH, 'leergut_bewegung_1280.png'))
    pg.click('#bw-form [type="submit"]'); zu(pg, '#dlg-bewegung')
    pg.wait_for_function(f"(document.querySelector('#lg-k-detail .lg-salden')?.textContent || '').includes('{vz(saldo_sp['e2'] + 1000)}')")
    k = V.call('leergut_konto&partner=' + SP)[1]
    neu = [b for b in k['bewegungen'] if b['beleg'] == 'UI-LS-1']
    check('Oberfläche: Bewegung gebucht (deutsche Schreibweise 1.200)', len(neu) == 1 and neu[0]['abgang'] == {'e2': 1200} and neu[0]['zugang'] == {'e2': 200} and neu[0]['quelle'] == 'hand', neu)

    # Die Mengen der vorigen Buchung (bzw. einer abgebrochenen) stehen in der nächsten nicht mehr drin
    leer = lambda tabelle: all(x.input_value() == '' for x in pg.locator(tabelle + ' input').all())
    nach_buchung = []
    for menge in ('7', None):
        pg.click('#lg-neu-bewegung'); pg.wait_for_selector('#dlg-bewegung[open]'); pg.select_option('#bw-partner', SP); pg.check('#bw-alle')
        nach_buchung.append((leer('#bw-mengen'), pg.locator('#bw-mengen input').count()))
        if menge:
            pg.fill('#bw-mengen [data-seite="a"][data-lm="e2"]', menge)
        pg.click('#dlg-bewegung .btn[data-schliessen]'); zu(pg, '#dlg-bewegung')
    check('Bewegung: nach dem Buchen und nach „Abbrechen“ öffnet die Maske ohne Mengen', all(l and n > 0 for l, n in nach_buchung), nach_buchung)

    # Stornieren
    pg.click(f'[data-storno="{neu[0]["id"]}"]'); pg.wait_for_selector('#dlg-storno[open]')
    pg.click('#st-form [type="submit"]')
    check('Storno: ohne Grund gemeldet', 'Grund' in text(pg, '#st-meldung'))
    pg.fill('#st-grund', 'UI-Test doppelt'); pg.click('#st-form [type="submit"]'); zu(pg, '#dlg-storno')
    pg.wait_for_selector('#lg-k-detail tr.lg-storniert')
    check('Oberfläche: storniert, Saldo wieder wie vorher, Zeile durchgestrichen', {x['id']: x for x in V.call('leergut_start')[1]['konten']}[SP]['saldo'] == saldo_sp
          and 'UI-Test doppelt' in text(pg, '#lg-k-detail'))

    # Konto lädt noch, inzwischen wird gebucht: die alte Antwort kommt zuletzt an und darf die Buchung nicht wieder verdecken
    alt_konto = []
    pg.route('**/api/?action=leergut_konto&*', lambda x: x.continue_() if alt_konto else alt_konto.append((x, x.fetch())))
    pg.goto('about:blank'); pg.goto(B + '/module/leergut/#konten/' + SP); pg.wait_for_selector('#lg-neu-bewegung')
    pg.click('#lg-neu-bewegung'); pg.wait_for_selector('#dlg-bewegung[open]'); pg.select_option('#bw-partner', SP)
    pg.fill('#bw-mengen [data-seite="a"][data-lm="e2"]', '3'); pg.fill('#bw-beleg', 'UI-LS-SPAET'); pg.click('#bw-form [type="submit"]'); zu(pg, '#dlg-bewegung')
    pg.wait_for_function("(document.querySelector('#lg-k-detail')?.textContent || '').includes('UI-LS-SPAET')")
    with pg.expect_response(lambda x: x.request == alt_konto[0][0].request):
        alt_konto[0][0].fulfill(response=alt_konto[0][1])
    pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    check('Konto: verspätete Antwort von vor der Buchung verdeckt sie nicht', 'UI-LS-SPAET' in text(pg, '#lg-k-detail'))
    pg.unroute('**/api/?action=leergut_konto&*')
    spaet = next(b for b in V.call('leergut_konto&partner=' + SP)[1]['bewegungen'] if b['beleg'] == 'UI-LS-SPAET')
    assert V.call('leergut_bewegung_storno', {'id': spaet['id'], 'grund': 'UI-Test verspätet'})[0] == 200
    pg.reload(); pg.wait_for_selector('#lg-k-detail .lg-saldo')

    # Auszug erfassen mit umgekehrtem Vorzeichen
    pg.click('[data-k-aktion="auszug"]'); pg.wait_for_selector('#az-mengen [data-eigen]')
    check('Auszug: Stichtag und Eingang heute, unser Saldo zum Stichtag', pg.input_value('#az-stichtag') == HEUTE and pg.input_value('#az-eingang') == HEUTE
          and vz(saldo_sp['e2']) in text(pg, '#az-mengen [data-eigen="e2"]'))
    check('Auszug: Frist automatisch (Eingang + 14 Tage) als Hinweis', '14 Tage' in text(pg, '#az-frist-hilfe'))
    pg.fill('#az-mengen input[data-lm="e2"]', '120'); pg.click('#az-umkehren')
    check('Auszug: Vorzeichen umkehren', pg.input_value('#az-mengen input[data-lm="e2"]') == '-120')
    check('Auszug: Differenz rechnet mit', vz(-120 - saldo_sp['e2']) in text(pg, '#az-mengen [data-diff="e2"]'), text(pg, '#az-mengen'))
    pg.select_option('#az-status', 'widersprochen'); pg.fill('#az-quelle', 'UI-Auszug'); pg.fill('#az-notiz', 'Abholung fehlt')
    pg.screenshot(path=os.path.join(SH, 'leergut_auszug_1280.png'))
    pg.click('#az-form [type="submit"]'); zu(pg, '#dlg-auszug')
    pg.click('#lg-neu-auszug'); pg.wait_for_selector('#dlg-auszug[open]')
    check('Auszug: der nächste neue Auszug öffnet ohne die Mengen des vorigen', leer('#az-mengen') and pg.locator('#az-mengen input').count() > 0
          and vz(saldo_sp['e2']) in text(pg, '#az-mengen [data-eigen="e2"]'), text(pg, '#az-mengen'))
    pg.click('#dlg-auszug .btn[data-schliessen]'); zu(pg, '#dlg-auszug')
    a = [x for x in V.call('leergut_start')[1]['abstimmungen'] if x['quelle'] == 'UI-Auszug']
    check('Oberfläche: Auszug gespeichert (−120, widersprochen, Frist aus Eingang)', len(a) == 1 and a[0]['saldo'].get('e2') == -120 and a[0]['status'] == 'widersprochen'
          and a[0]['fristBis'] > HEUTE, a)
    pg.click('#lg-tabs [data-tab="uebersicht"]')
    pg.click(f'#lg-u-fristen [data-abst="{a[0]["id"]}"]'); pg.wait_for_selector('#dlg-auszug[open]')
    check('Auszug bearbeiten aus der Fristenliste: Werte und Verlauf', pg.input_value('#az-mengen input[data-lm="e2"]') == '-120' and pg.is_disabled('#az-partner')
          and 'erfasst (Widersprochen)' in text(pg, '#az-verlauf'))
    pg.select_option('#az-status', 'bestaetigt'); pg.click('#az-form [type="submit"]'); zu(pg, '#dlg-auszug')
    pg.wait_for_selector(f'#lg-u-fristen [data-abst="{a[0]["id"]}"]', state='detached')   # neu geladen: bestätigte stehen nicht mehr in der Fristenliste
    a = [x for x in V.call('leergut_start')[1]['abstimmungen'] if x['quelle'] == 'UI-Auszug'][0]
    check('Oberfläche: Status bestätigt mit Verlauf', a['status'] == 'bestaetigt' and any('Widersprochen → Bestätigt' in v['was'] for v in a['verlauf']), a['verlauf'])
    pg.click('#lg-tabs [data-tab="konten"]'); pg.wait_for_selector('.lg-saldo')
    pg.wait_for_function(f"(document.querySelector('#lg-k-detail .lg-salden')?.textContent || '').includes('({HEUTE_DE})')")
    check('Konto: bestätigter Stand jetzt heute', f'davon bestätigt ({HEUTE_DE})' in text(pg, '#lg-k-detail .lg-salden'), text(pg, '#lg-k-detail .lg-salden'))

    # Abstimmungen
    pg.click('#lg-tabs [data-tab="abstimmungen"]')
    offen = text(pg, '#lg-a-liste')
    pg.select_option('#lg-a-status', '')
    check('Abstimmungen: offen/widersprochen, „Alle“ zeigt auch bestätigte', 'Beispiel-Schlachthof' in offen and 'UI-Auszug' not in offen and 'UI-Auszug' in text(pg, '#lg-a-liste'))

    # Abschreibung
    pg.click('#lg-tabs [data-tab="abschreibungen"]')
    pg.click('#lg-d-neu'); pg.wait_for_selector('#dlg-abschr[open]')
    pg.fill('#ds-empfaenger', 'UI-Kunde'); pg.fill('#ds-zugestellt', '2026-10-01'); pg.fill('#ds-mengen [data-lm="e2"]', '5')
    check('Abschreibung: Wert bei Berechnung (5 × 5,50 €)', '27,50 €' in text(pg, '#ds-wert'), text(pg, '#ds-wert'))
    pg.click('#ds-form [type="submit"]'); zu(pg, '#dlg-abschr')
    pg.wait_for_function("(document.querySelector('#lg-d-liste')?.textContent || '').includes('UI-Kunde')")
    pg.click('#lg-d-liste [data-abschr] >> text=UI-Kunde'); pg.wait_for_selector('#dlg-abschr[open]')
    pg.select_option('#ds-status', 'ausgeglichen'); pg.fill('#ds-rechnung', 'WA-77'); pg.click('#ds-form [type="submit"]'); zu(pg, '#dlg-abschr')
    d = [x for x in V.call('leergut_start')[1]['abschreibungen'] if x['empfaenger'] == 'UI-Kunde']
    check('Oberfläche: Abschreibung erfasst und ausgeglichen', len(d) == 1 and d[0]['menge'] == {'e2': 5} and d[0]['status'] == 'ausgeglichen' and d[0]['rechnung'] == 'WA-77', d)
    pg.wait_for_function("!(document.querySelector('#lg-d-liste')?.textContent || '').includes('UI-Kunde')")
    check('Abschreibungen: Filter „Offen“ blendet ausgeglichene aus', 'UI-Kunde' not in text(pg, '#lg-d-liste'))

    # Dachser-Liste einlesen: gespeicherte Mail wählen → lesbarer Text, Vorschau, übernehmen
    eml = os.path.join(tempfile.mkdtemp(), 'Infos von Fa. DACHSER.eml')
    with open(eml, 'w', encoding='ascii', newline='') as f:
        f.write(als_mail(dachser_liste([('20.10.26', '09900011', 'UI-MARKT SÜD', 'TESTSTADT', '21.10.26', 6, 'E2', 'R', '09900000011'),
                                        ('20.10.26', '09900011', 'UI-MARKT SÜD', 'TESTSTADT', '21.10.26', 1, 'H1', 'R', '09900000011'),
                                        ('22.10.26', '09900012', 'UI-FLEISCHEREI', 'MUSTERHAUSEN', '23.10.26', 3, 'E2', 'E', '09900000012')], saldo={'E2': 9, 'H1': 1})))
    pg.click('#lg-d-dachser'); pg.wait_for_selector('#dlg-dachser[open]')
    pg.click('#dl-pruefen')
    check('Dachser-Dialog: ohne Text Hinweis', 'einfügen' in text(pg, '#dl-meldung') and pg.is_disabled('#dl-uebernehmen'))
    pg.set_input_files('#dl-datei', eml)
    pg.wait_for_selector('#dl-vorschau .lg-vorschau')
    vor = text(pg, '#dl-vorschau')
    check('Dachser-Dialog: Mail gelesen (lesbarer Text), Vorschau mit neuen Fällen und Saldo-Abgleich',
          'Unterkonto-Vorspediteur' in pg.input_value('#dl-text') and 'quoted-printable' not in pg.input_value('#dl-text') and 'UI-MARKT SÜD' in pg.input_value('#dl-text')
          and pg.inner_text('#dl-vorschau [data-z="neu"] b') == '2' and pg.inner_text('#dl-vorschau [data-z="zeilen"] b') == '3'
          and 'stimmt mit dem Saldo laut Dachser überein' in vor and pg.is_enabled('#dl-uebernehmen'), vor)
    pg.screenshot(path=os.path.join(SH, 'leergut_dachser_1280.png'))
    pg.fill('#dl-text', pg.input_value('#dl-text') + ' ')
    check('Dachser-Dialog: Text geändert → erst wieder prüfen', pg.is_disabled('#dl-uebernehmen') and not text(pg, '#dl-vorschau'))
    halten = zurueckhalten(pg, '**/api/?action=leergut_dachser_import')
    voll = pg.input_value('#dl-text')
    pg.click('#dl-pruefen'); pg.wait_for_function("document.querySelector('#dl-pruefen').disabled")
    pg.fill('#dl-text', 'Rest der Mail fehlt noch')
    verspaetet(pg, halten[0]); pg.unroute('**/api/?action=leergut_dachser_import')
    check('Dachser-Dialog: Text während der Prüfung geändert – die alte Prüfung gilt nicht, der neue Text bleibt', pg.is_disabled('#dl-uebernehmen') and not text(pg, '#dl-vorschau')
          and pg.input_value('#dl-text') == 'Rest der Mail fehlt noch' and pg.is_enabled('#dl-pruefen'), (pg.is_disabled('#dl-uebernehmen'), text(pg, '#dl-vorschau')[:200], pg.input_value('#dl-text')[:60]))
    pg.fill('#dl-text', voll)
    pg.click('#dl-pruefen'); pg.wait_for_selector('#dl-uebernehmen:not([disabled])')
    pg.click('#dl-uebernehmen'); zu(pg, '#dlg-dachser')
    pg.wait_for_function("(document.querySelector('#lg-d-liste')?.textContent || '').includes('Ui-Markt Süd')")
    neu_d = [d for d in V.call('leergut_start')[1]['abschreibungen'] if d['sendung'] in ('09900000011', '09900000012')]
    check('Oberfläche: Dachser-Liste übernommen (2 Fälle, E2 und H1 in einem Fall)', len(neu_d) == 2 and {tuple(sorted(d['menge'].items())) for d in neu_d} == {(('e2', 6), ('h1', 1)), (('e2', 3),)}, neu_d)

    # Bilanz, Inventur, CSV
    pg.click('#lg-tabs [data-tab="bilanz"]'); pg.wait_for_selector('#lg-b-tabelle table')
    check('Bilanz: Stichtag heute, je Firma, Gesamt', pg.input_value('#lg-b-tag') == HEUTE and 'Matthies Fleischwaren' in text(pg, '#lg-b-tabelle') and 'Gesamt' in text(pg, '#lg-b-tabelle'))
    check('Bilanz: Tabelle nennt ihren Stichtag', f'Stichtag {HEUTE_DE}' in text(pg, '#lg-b-tabelle'))
    halten = zurueckhalten(pg, '**/api/?action=leergut_bilanz*')
    pg.fill('#lg-b-tag', '2026-02-28'); pg.wait_for_timeout(50); pg.fill('#lg-b-tag', HEUTE)
    pg.wait_for_function("performance.getEntriesByType('resource').some((x) => x.name.includes('leergut_bilanz'))")
    verspaetet(pg, halten[0]); pg.unroute('**/api/?action=leergut_bilanz*')
    check('Bilanz: verspätete Antwort eines früheren Stichtags wird verworfen', f'Stichtag {HEUTE_DE}' in text(pg, '#lg-b-tabelle') and pg.input_value('#lg-b-tag') == HEUTE, text(pg, '#lg-b-tabelle')[:200])
    pg.focus('#lg-b-tag'); pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight')   # Jahr (letzter Teil des Feldes)
    pg.keyboard.type('202'); pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    check('Bilanz: angefangene Jahreszahl zeigt keine Fehlermeldung', pg.input_value('#lg-b-tag').startswith('0202-') and pg.locator('#lg-b-tabelle .lg-meldung').count() == 0
          and f'Stichtag {HEUTE_DE}' in text(pg, '#lg-b-tabelle'), (pg.input_value('#lg-b-tag'), text(pg, '#lg-b-tabelle')[:200]))
    pg.fill('#lg-b-tag', HEUTE); pg.wait_for_selector('#lg-b-tabelle table')
    n_inv = len(V.call('leergut_start')[1]['inventur'])
    pg.click('#lg-i-neu'); pg.wait_for_selector('#dlg-inventur[open]')
    check('Inventur: drei Positionen wie in der Excel-Liste', pg.locator('#iv-zeilen tr').count() == 3)
    pg.fill('#iv-zeilen tr:first-child [data-lm="e2"]', '100'); pg.click('#iv-form [type="submit"]'); zu(pg, '#dlg-inventur')
    pg.wait_for_function(f"(document.querySelector('#lg-b-tabelle')?.textContent || '').includes('Inventur {HEUTE_DE}')")
    check('Oberfläche: Inventur gespeichert, Bilanz zeigt eigenen Bestand', len(V.call('leergut_start')[1]['inventur']) == n_inv + 1)
    with pg.expect_download() as dl:
        pg.click('#lg-b-csv')
    datei = dl.value
    inhalt = open(datei.path(), 'rb').read()
    check('CSV aus der Oberfläche (Dateiname, BOM, Gesamt)', datei.suggested_filename == f'Leergut-Bilanz_{HEUTE}.csv' and inhalt.startswith(b'\xef\xbb\xbf') and 'Gesamt' in inhalt.decode('utf-8'))
    pg.screenshot(path=os.path.join(SH, 'leergut_bilanz_1280.png'), full_page=True)

    # Einstellungen: Partner, Lademittel, Datenpaket
    pg.click('#lg-tabs [data-tab="einstellungen"]')
    lm_feld = lambda k, f: f'#lg-e-lm tr[data-id="{k}"] [data-f="{f}"]'   # noqa: E731
    pg.fill(lm_feld('e2', 'wert'), '4,75'); pg.click('#lg-e-lm-plus'); pg.fill('#lg-e-lm tr:last-child [data-f="name"]', 'Dolly')   # noch nicht gespeichert
    pg.click('#lg-e-partner-neu'); pg.wait_for_selector('#dlg-partner[open]')
    check('Partner: Frist 14 Tage und E2/H1 vorgeschlagen', pg.input_value('#pa-frist') == '14' and pg.is_checked('#pa-lm input[value="e2"]') and pg.is_checked('#pa-lm input[value="h1"]'))
    pg.fill('#pa-name', 'UI-Kühlhaus'); pg.select_option('#pa-art', 'kuehlhaus'); pg.fill('#pa-email', 'kein-at')
    pg.click('#pa-form [type="submit"]'); pg.wait_for_selector('#pa-meldung:not(:empty)')
    check('Partner: Fehler des Servers im Dialog', 'E-Mail' in text(pg, '#pa-meldung'))
    check('Partner: Felder für Sammelkonto, „WinAB-Belege ab“ und Tausch beim Wareneingang (aus)', pg.input_value('#pa-lfweitere') == '' and pg.input_value('#pa-winab-ab') == '' and not pg.is_checked('#pa-tausch'))
    pg.fill('#pa-email', 'ui@example.invalid'); pg.fill('#pa-lfnr', '2300004'); pg.fill('#pa-lfweitere', '2550091; 2550092'); pg.fill('#pa-winab-ab', '2021-01-01')
    pg.click('#pa-form [type="submit"]'); zu(pg, '#dlg-partner')
    pa = [x for x in V.call('leergut_start')[1]['partner'] if x['name'] == 'UI-Kühlhaus']
    check('Oberfläche: Partner angelegt (mit WinAB-Lieferantennummer, weiteren Nummern und „WinAB-Belege ab“)', len(pa) == 1 and pa[0]['art'] == 'kuehlhaus' and pa[0]['fristTage'] == 14 and pa[0]['lademittel'] == ['e2', 'h1']
          and pa[0]['lieferantNr'] == '2300004' and pa[0]['lieferantNrWeitere'] == ['2550091', '2550092'] and pa[0]['winabAb'] == '2021-01-01' and pa[0]['wareneingangTausch'] is False, pa)
    pg.wait_for_function("(document.querySelector('#lg-e-partner')?.textContent || '').includes('UI-Kühlhaus')")
    check('Partnerliste zeigt die WinAB-Lieferantennummer', 'WinAB-Lief. 2300004' in text(pg, '#lg-e-partner'))
    check('Lademittel: WinAB-Nr. und Kurzbezeichnung je Zeile (WK2-Kiste 7, Karton 5 inaktiv)',
          pg.input_value('#lg-e-lm tr[data-id="wk2"] [data-f="winabNr"]') == '7' and pg.input_value('#lg-e-lm tr[data-id="wk2"] [data-f="kurz"]') == 'WK2'
          and pg.input_value('#lg-e-lm tr[data-id="karton"] [data-f="winabNr"]') == '5' and not pg.is_checked('#lg-e-lm tr[data-id="karton"] [data-f="aktiv"]'))
    pg.screenshot(path=os.path.join(SH, 'leergut_einstellungen_1280.png'), full_page=True)
    check('Lademittel in Arbeit bleiben stehen, wenn ein Partner gespeichert wird', pg.input_value(lm_feld('e2', 'wert')) == '4,75' and pg.input_value('#lg-e-lm tr:last-child [data-f="name"]') == 'Dolly')
    # Ein zweiter Bearbeiter ändert H1, danach speichert die Seite mit altem Stand
    V.call('leergut_lademittel_save', {'lademittel': [({**x, 'wert': 41.5} if x['id'] == 'h1' else x) for x in V.call('leergut_start')[1]['lademittel']]})
    werte_ = lambda: {x['name']: x['wert'] for x in V.call('leergut_start')[1]['lademittel']}   # noqa: E731
    alt_ = werte_()
    pg.click('#lg-e-lm-form [type="submit"]'); pg.wait_for_function("document.querySelector('#lg-e-lm-meldung').textContent.includes('inzwischen geändert')")
    pg.wait_for_function("document.querySelector('#lg-e-lm tr[data-id=\"h1\"] [data-f=\"wert\"]').value === '41,50'")
    check('Lademittel: fremde Änderung wird genannt und angezeigt, eigene Eingaben bleiben, nichts überschrieben', werte_() == alt_ and pg.input_value(lm_feld('e2', 'wert')) == '4,75'
          and pg.input_value('#lg-e-lm tr:last-child [data-f="name"]') == 'Dolly', (text(pg, '#lg-e-lm-meldung'), alt_, werte_()))
    pg.click('#lg-e-lm-form [type="submit"]'); pg.wait_for_function("document.querySelector('#lg-toast').textContent === 'Lademittel gespeichert' && !!document.querySelector('#lg-e-lm tr[data-id=\"dolly\"]')")
    neu_ = werte_()
    check('… erneut gespeichert: beide Änderungen und das neue Lademittel da', [v for k, v in neu_.items() if v != alt_.get(k)] == [4.75] and 'Dolly' in neu_ and 41.5 in neu_.values(), neu_)
    pg.fill('#lg-e-lm tr[data-id="e2"] [data-f="wert"]', '6,25'); pg.click('#lg-e-lm-form [type="submit"]')
    from umgebung import until as _until   # gespeicherten Stand abwarten (das Feld zeigt den Wert schon vor dem Speichern)
    check('Oberfläche: Wert E2 geändert (6,25 €)', _until(lambda: V.call('leergut_start')[1]['lademittel'][0]['wert'] == 6.25, timeout=10))
    pg.set_input_files('#lg-e-datei', PAKET_DATEI)
    pg.wait_for_selector('#lg-e-import-knoepfe:not([hidden])')
    vor = text(pg, '#lg-e-vorschau')
    check('Datenpaket: Vorschau mit Zahlen, „ersetzen“ nötig (Modul nicht leer)', str(len(PAKET['bewegungen'])) in vor and pg.is_visible('#lg-e-ersetzen-zeile') and pg.is_disabled('#lg-e-uebernehmen'), vor)
    pg.check('#lg-e-ersetzen'); pg.click('#lg-e-uebernehmen')
    pg.wait_for_selector('#lg-tabs [data-tab="uebersicht"][aria-selected="true"]')
    nach = V.call('leergut_start')[1]
    check('Oberfläche: Datenpaket übernommen (UI-Daten ersetzt)', {x['name'] for x in nach['partner']} == {x['name'] for x in PAKET['partner']} and nach['lademittel'][0]['wert'] == 5.5)
    SP = {x['name']: x['id'] for x in nach['partner']}['Beispiel-Spedition']   # neue Kennungen nach dem Ersetzen

    # WinAB-Bericht (.XLS) – liest der Browser, abgleichen macht der Server
    xls = os.path.join(tempfile.mkdtemp(), 'Lademittel_Test.XLS')
    with open(xls, 'wb') as f:
        f.write(winab_xls())
    n_p = len(nach['partner'])
    pg.click('#lg-tabs [data-tab="einstellungen"]')
    check('Einstellungen: ohne WinAB-Kunden kein Schalter dafür', pg.is_hidden('#lg-e-kunden-zeile'))
    pg.set_input_files('#lg-w-datei', xls)
    pg.wait_for_selector('#lg-w-knoepfe:not([hidden])')
    vor = text(pg, '#lg-w-vorschau')
    kachel = lambda k: pg.inner_text(f'#lg-w-vorschau [data-z="{k}"] b')
    check('WinAB-Vorschau: 4 Kunden im Bericht, 4 Belege mit Wirkung, 3 neue Konten, 4 neue Belege', [kachel(k) for k in ('kunden', 'belege', 'neuKd', 'neu', 'gleich')] == ['4', '4', '3', '4', '0'], vor)
    check('WinAB-Vorschau: Zeitraum bis Berichtsdatum, weggelassen (Sammelrechnung, Karton, Offerte, nur Tausch), Saldo, Gesamtwert nur zur Information',
          'Zeitraum 01.01.2026 bis 15.10.2026' in vor and '1 Zeile aus Sammelrechnungen' in vor and '1 Kartonzeile,' in vor and '1 × Offerte' in vor
          and '2 Belege ohne Wirkung' in vor and '(3 mit Saldo)' in vor and 'E2 Kisten −12 · Karton +348' in vor, vor)
    check('WinAB-Vorschau schreibt nichts', len(V.call('leergut_start')[1]['partner']) == n_p)
    pg.screenshot(path=os.path.join(SH, 'leergut_winab_1280.png'), full_page=True)
    # Kundenstamm der Verwaltung mit Versandart und Lademittelbestand laut WinAB (Anzeige im Kontokopf)
    storage_write('kunden', {'rev': 3, 'customers': [{'id': 'klg000000001', 'nr': '9100006', 'firma': 'Fleischerei Beispiel', 'active': True},
                                                     {'id': 'klg000000002', 'nr': '9100003', 'firma': 'Testkunde Nord GmbH', 'active': True, 'versandart': '1', 'wawi': {'lademittelbestand': -6}}]})
    pg.click('#lg-w-uebernehmen')
    pg.wait_for_function("(document.querySelector('#lg-w-meldung')?.textContent || '').startsWith('Übernommen')")
    check('WinAB aus der Oberfläche übernommen', 'Übernommen: 3 neue Kundenkonten, 4 neue Belege, 0 geändert, 0 ausgeglichen.' in text(pg, '#lg-w-meldung'), text(pg, '#lg-w-meldung'))
    s = V.call('leergut_start')[1]
    wk = {p['kundenNr']: p for p in s['partner'] if p.get('kundenNr')}
    salden = {x['id']: x['saldo'] for x in s['konten']}
    check('Oberfläche: WinAB-Salden wie aus dem Bericht berechnet', {k: salden[p['id']] for k, p in wk.items()} == {'9100001': {'e2': 6, 'h1': 1}, '9100002': {'e2': -5}, '9100003': {'e2': 3}}
          and wk['9100002']['name'] == 'Testkunde Süd (9100002)', wk)
    pg.wait_for_selector('#lg-e-kunden-zeile:not([hidden])')
    check('Einstellungen: WinAB-Kunden zunächst ausgeblendet, Schalter mit Anzahl', 'Testkunde' not in text(pg, '#lg-e-partner') and '(3)' in text(pg, '#lg-e-kunden-zeile'))
    pg.check('#lg-e-kunden')
    check('Einstellungen: WinAB-Kunden einblenden, mit Kundennummer', 'Testkunde Nord GmbH (9100003)' in text(pg, '#lg-e-partner') and 'WinAB-Kd. 9100003' in text(pg, '#lg-e-partner'))
    pg.set_input_files('#lg-w-datei', xls)
    pg.wait_for_function("(document.querySelector('#lg-w-meldung')?.textContent || '').includes('nichts Neues')")
    check('WinAB derselbe Bericht noch einmal: nichts Neues, kein Übernehmen-Knopf', pg.is_hidden('#lg-w-knoepfe') and kachel('gleich') == '4')
    kaputt = os.path.join(os.path.dirname(xls), 'falsch.XLS')
    with open(kaputt, 'wb') as f:
        f.write(winab_xls(titel='Lademittelbewegungen Lieferanten'))
    pg.set_input_files('#lg-w-datei', kaputt)
    pg.wait_for_function("(document.querySelector('#lg-w-meldung')?.textContent || '').includes('nicht der WinAB-Bericht')")
    check('WinAB: falscher Bericht wird erkannt', pg.is_hidden('#lg-w-knoepfe') and not text(pg, '#lg-w-vorschau'))
    pg.click('#lg-tabs [data-tab="uebersicht"]')
    zeile = text(pg, '#lg-u-salden tr[data-kunden]')
    check('Übersicht: Kunden aus WinAB in einer Zeile mit Summe', 'Kunden aus WinAB' in zeile and '3 von 3 Kundenkonten mit Saldo' in zeile and '+4' in zeile
          and 'Testkunde' not in text(pg, '#lg-u-salden'), zeile)
    # Leergut bei Kunden (Übersicht): nach Wert, Lieferung/Rückgabe laut Bericht, Ampel, Abholliste
    heute_d = datetime.date.fromisoformat(HEUTE)
    t1, t3 = (heute_d - datetime.date(2026, 3, 9)).days, (heute_d - datetime.date(2026, 10, 15)).days
    ampel = lambda t: 'rot' if t >= 60 else 'gelb' if t >= 30 else 'gruen'
    reihen = pg.locator('#lg-u-kunden tbody tr')
    namen_k = [reihen.nth(i).locator('.lg-name').inner_text() for i in range(reihen.count())]
    check('Leergut bei Kunden: alle Kundenkonten mit Saldo, nach Wert', namen_k == ['Testkunde Nord GmbH (9100001)', 'Testkunde Nord GmbH (9100003)', 'Testkunde Süd (9100002)'], namen_k)
    r1, r2, r3 = (text(pg, f'#lg-u-kunden tbody tr:nth-child({i})') for i in (1, 2, 3))
    check('Leergut bei Kunden: letzte Rückgabe laut Bericht (auch aus reinem Tausch) mit Ampel', '69,00 €' in r1 and '09.03.2026' in r1 and f'seit {t1} Tagen' in r1
          and pg.locator(f'#lg-u-kunden tbody tr:nth-child(1) .lg-chip.{ampel(t1)}').count() == 1, r1)
    check('Leergut bei Kunden: ohne Rückgabe seit der ersten Lieferung, Schuld von uns ohne Ampel', 'noch nie' in r2 and '15.10.2026' in r2
          and pg.locator(f'#lg-u-kunden tbody tr:nth-child(2) .lg-chip.{ampel(t3)}').count() == 1 and pg.locator('#lg-u-kunden tbody tr:nth-child(3) .lg-chip').count() == 0
          and '01.04.2026' in r3, (r2, r3))
    summe_k = text(pg, '#lg-u-kunden-sum')
    check('Leergut bei Kunden: Summe der Kunden, die uns schulden', summe_k.startswith('2 Kunden haben Leergut von uns im Wert von 85,50 €')
          and (f'{(t1 >= 60) + (t3 >= 60)} seit mindestens 60 Tagen' in summe_k if t1 >= 60 or t3 >= 60 else True), summe_k)
    with pg.expect_download() as dl:
        pg.click('#lg-u-kunden-csv')
    abhol = open(dl.value.path(), encoding='utf-8-sig').read().splitlines()
    check('Abholliste aus der Oberfläche (Dateiname, nach Wert)', dl.value.suggested_filename == f'Leergut-Kunden_{HEUTE}.csv' and abhol[1].startswith('"Testkunde Nord GmbH (9100001)"'), abhol[:2])
    pg.screenshot(path=os.path.join(SH, 'leergut_kunden_1280.png'), full_page=True)
    pg.click('#lg-u-salden tr[data-kunden]')
    pg.wait_for_selector('#lg-tabs [data-tab="konten"][aria-selected="true"]')
    check('Übersicht → Konten mit Filter Kunde', pg.input_value('#lg-k-art') == 'kunde' and pg.locator('#lg-k-liste [data-konto]').count() == 3)
    liste_k = [pg.locator('#lg-k-liste [data-konto] .lg-name').nth(i).inner_text() for i in range(3)]
    check('Konten: Kunden nach Wert sortiert, mit Wert', pg.input_value('#lg-k-sort') == 'wert' and liste_k[0] == 'Testkunde Nord GmbH (9100001)'
          and liste_k[2] == 'Testkunde Süd (9100002)' and '69,00 €' in text(pg, '#lg-k-liste'), liste_k)
    pg.select_option('#lg-k-sort', '')
    check('Konten: wieder nach Name', [pg.locator('#lg-k-liste [data-konto] .lg-name').nth(i).inner_text() for i in range(3)][1] == 'Testkunde Nord GmbH (9100003)'
          and '69,00 €' not in text(pg, '#lg-k-liste'))
    pg.fill('#lg-k-suche', '9100003')
    check('Konten: Suche nach WinAB-Kundennummer', pg.locator('#lg-k-liste [data-konto]').count() == 1)
    pg.click(f'#lg-k-liste [data-konto="{wk["9100003"]["id"]}"]'); pg.wait_for_selector('.lg-saldo')
    pg.wait_for_function("(document.querySelector('#lg-k-detail')?.textContent || '').includes('WinAB-Kd. 9100003')")
    check('Konto: WinAB-Kundennummer und Herkunft der Buchung', 'Lieferschein 500010' in text(pg, '#lg-k-detail') and 'noch nicht zurück' in text(pg, '#lg-k-detail'))
    kopf = text(pg, '#lg-k-detail .lg-winab-bestand')
    check('Kontokopf: Versandart und WinAB-Lademittelbestand laut Kundenstamm neben der Summe des Kontos', 'WinAB-Lademittelbestand −6 · Konto zusammen' in kopf
          and 'Versandart 1 · Direktlieferung' in text(pg, '#lg-k-detail'), kopf)
    pg.screenshot(path=os.path.join(SH, 'leergut_winab_konto_1280.png'), full_page=True)
    pg.fill('#lg-k-suche', '')
    pg.click('#lg-tabs [data-tab="einstellungen"]')
    pg.click(f'#lg-e-partner [data-partner="{wk["9100001"]["id"]}"]'); pg.wait_for_selector('#dlg-partner[open]')
    check('Partner-Dialog: WinAB-Kundennummer', pg.input_value('#pa-kdnr') == '9100001')
    pg.fill('#pa-kdnr', '9100003'); pg.click('#pa-form [type="submit"]'); pg.wait_for_selector('#pa-meldung:not(:empty)')
    check('Partner-Dialog: Kundennummer doppelt gemeldet', 'gehört schon' in text(pg, '#pa-meldung'))
    pg.click('#dlg-partner [data-schliessen]'); zu(pg, '#dlg-partner')
    pg.click('#lg-tabs [data-tab="bilanz"]')   # die Bilanz von vorhin zeigt noch die Kunden aus dem API-Teil
    # erst die neu berechnete Bilanz (die alte aus dem API-Teil hat ebenfalls 3 WinAB-Konten, aber „Test-Spedition Nord“)
    pg.wait_for_function("(() => { const t = document.querySelector('#lg-b-tabelle')?.textContent || ''; return t.includes('Beispiel-Spedition') && !t.includes('Test-Spedition Nord') && (document.querySelector('#lg-b-tabelle tr[data-kunden]')?.textContent || '').includes('(3 Konten)'); })()")
    try:   # die Bilanz wird nach dem Schließen des Dialogs im Hintergrund neu geladen – auf den fertigen Stand warten
        pg.wait_for_function("(() => { const t = document.querySelector('#lg-b-tabelle')?.textContent || ''; return t.includes('Kunden aus WinAB (3 Konten)') && !t.includes('Testkunde'); })()", timeout=15000)
        bil_ok = True
    except Exception:
        bil_ok = False
    check('Bilanz: Kunden aus WinAB in einer Zeile (CSV bleibt je Konto)', bil_ok, text(pg, '#lg-b-tabelle'))

    # WinAB-Datei „Lademittelbewegungen komplett“ (.CSV) – Kunden, Lieferanten, „Übernehmen ab“
    storage_write('lieferanten', {'rev': 2, 'groups': [{'nr': '2930028', 'name': 'Testgeflügel GmbH', 'kurz': 'TESTGEFL', 'versandart': '1'}]})   # Name und Versandart in der Vorschau
    csvd = os.path.join(os.path.dirname(xls), 'Lademittelbewegungen_komplett_.csv')
    with open(csvd, 'wb') as f:
        f.write(winab_csv())
    pg.click('#lg-tabs [data-tab="einstellungen"]')
    pg.set_input_files('#lg-w-datei', csvd)
    pg.wait_for_selector('#lg-w-knoepfe:not([hidden])')
    vor = text(pg, '#lg-w-vorschau')
    check('CSV-Vorschau: Übernehmen ab 01.01.2026 (Datei ab 05.06.2021), 3 Kunden, 6 Belege zum Abgleich (auch Wareneingang mit Tausch), 2 neue Kundenkonten, 3 neue Belege',
          pg.input_value('#lg-w-ab') == '2026-01-01' and pg.get_attribute('#lg-w-ab', 'min') == '2021-06-05' and [kachel(k) for k in ('kunden', 'belege', 'neuKd', 'neu')] == ['3', '6', '2', '3'], vor)
    check('CSV-Vorschau: weggelassen (Sammelrechnung, Karton, Offerte, ohne Wirkung), Korrekturen verrechnet, älterer Beleg genannt, Wareneingang mit Tausch',
          '1 Zeile aus Sammelrechnungen' in vor and '1 Kartonzeile' in vor and '1 × Offerte' in vor and '1 Beleg ohne Wirkung' in vor and '2 Korrekturzeilen mit Minus verrechnet' in vor
          and 'Vor dem 01.01.2026: 1 Kundenbeleg mit Wirkung' in vor and '+9' in text(pg, '#lg-w-vorher') and '1 Wareneingang mit Tausch laut WinAB – gezählt wird der Zugang' in vor, vor)
    lief_t = text(pg, '#lg-w-lief')
    check('CSV-Vorschau: Lieferanten ohne Konto (Saldo nicht gebucht) zur Zuordnung – Wareneingang mit Tausch zählt den Zugang (−5); Lieferantennummer an Kundenzeilen fehlt',
          '2930028' in lief_t and '2300004' in lief_t and '4000017' not in lief_t and '2850008' in lief_t and '−15' in lief_t and '−5' in lief_t and 'nicht gebucht' in lief_t
          and pg.input_value('[data-lf="2930028"]') == '' and '3 Lieferantenbelege werden nicht gebucht' in vor, lief_t)
    check('CSV-Vorschau: Name und Versandart aus dem Lieferantenstamm, neues Konto mit dem Namen',
          'Testgeflügel GmbH' in lief_t and '1 · Direktlieferung' in lief_t and 'Neues Konto anlegen („Testgeflügel GmbH“)' in text(pg, '[data-lf="2930028"]'), lief_t)
    pg.screenshot(path=os.path.join(SH, 'leergut_winab_csv_1280.png'), full_page=True)
    pg.select_option('[data-lf="2930028"]', 'neu')
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('2 Lieferantenbelege werden nicht gebucht') && !document.querySelector('#lg-w-knoepfe').hidden")
    check('CSV-Vorschau: Zuordnung „neues Konto“ – Lieferantensaldo danach, Auswahl behält den Fokus', 'Saldo der zugeordneten Lieferantenkonten danach' in text(pg, '#lg-w-vorschau')
          and pg.evaluate("document.activeElement?.dataset?.lf") == '2930028', text(pg, '#lg-w-vorschau'))
    pg.select_option('[data-lf="2300004"]', SP)
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('1 Lieferantenbeleg wird nicht gebucht') && !document.querySelector('#lg-w-knoepfe').hidden")
    # Datum tippen: keine Prüfung nach jeder Ziffer, das getippte Jahr bleibt stehen; erst das Verlassen des Feldes prüft
    anfragen = []
    zaehlen = lambda x: anfragen.append(1) if 'leergut_winab_import' in x.url else None   # noqa: E731
    pg.on('request', zaehlen)
    pg.focus('#lg-w-ab'); pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); pg.keyboard.type('2022', delay=60)
    check('CSV-Vorschau: Jahr bei „Übernehmen ab“ getippt – Feld wie getippt, noch keine Prüfung', pg.input_value('#lg-w-ab') == '2022-01-01' and not anfragen, (pg.input_value('#lg-w-ab'), anfragen))
    pg.keyboard.press('Enter')
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('Vor dem 01.01.2022') && !document.querySelector('#lg-w-knoepfe').hidden")
    check('CSV-Vorschau: Enter prüft einmal mit dem getippten Datum, Fokus bleibt im Feld', len(anfragen) == 1 and pg.evaluate("document.activeElement?.id") == 'lg-w-ab', anfragen)
    pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); pg.keyboard.type('2026', delay=60)
    pg.locator('#lg-w-uebernehmen').hover(); pg.mouse.down()   # das Verlassen des Feldes prüft zuerst neu; auch ein langsamer Klick übernimmt nicht ungesehen
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('Vor dem 01.01.2026') && !document.querySelector('#lg-w-knoepfe').hidden")
    pg.locator('#lg-w-uebernehmen').hover(); pg.mouse.up()
    pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    check('CSV-Vorschau: Klick auf „Übernehmen“ direkt nach dem Tippen prüft erst neu, nichts übernommen', len(anfragen) == 2 and not [p for p in V.call('leergut_start')[1]['partner'] if p.get('kundenNr') == '9100008'], anfragen)
    pg.remove_listener('request', zaehlen)
    # Jahr zweistellig (das Feld liest „26“ als Jahr 0026): der bisherige Tag bleibt, statt still die ganze Datei zu nehmen
    pg.fill('#lg-w-ab', '2026-09-03')
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('Zeitraum 03.09.2026 bis') && !document.querySelector('#lg-w-knoepfe').hidden")
    ab_vor = [kachel(k) for k in ('belege', 'neu')]
    pg.focus('#lg-w-ab'); pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); pg.keyboard.type('26', delay=60)
    getippt = pg.input_value('#lg-w-ab')
    pg.locator('#lg-w-ab').blur(); pg.wait_for_selector('#lg-w-ab-meldung'); pg.wait_for_selector('#lg-w-knoepfe:not([hidden])')
    check('CSV-Vorschau: Jahr zweistellig getippt – Datum gilt nicht, der bisherige Tag und die Belege bleiben, mit Hinweis', getippt == '0026-09-03' and pg.input_value('#lg-w-ab') == '2026-09-03'
          and [kachel(k) for k in ('belege', 'neu')] == ab_vor and 'bleibt beim 03.09.2026' in text(pg, '#lg-w-ab-meldung') and '05.06.2021 bis' in text(pg, '#lg-w-ab-meldung'),
          (getippt, pg.input_value('#lg-w-ab'), ab_vor, [kachel(k) for k in ('belege', 'neu')], text(pg, '#lg-w-ab-meldung')))
    pg.locator('#lg-w-ab').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'leergut_winab_ab_hinweis_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.locator('#lg-w-ab').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'leergut_winab_ab_hinweis_390.png')); pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.fill('#lg-w-ab', '2026-01-01')
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau')?.textContent || '').includes('Zeitraum 01.01.2026 bis') && !document.querySelector('#lg-w-knoepfe').hidden")
    check('CSV-Vorschau: gültiges Datum danach – der Hinweis ist weg', pg.locator('#lg-w-ab-meldung').count() == 0)
    # Zwei Prüfungen gleichzeitig: es zählt die zuletzt gewählte Angabe, auch wenn die erste Antwort später kommt
    vor_ = [kachel(k) for k in ('belege', 'neuKd', 'neu')]
    halten = zurueckhalten(pg, '**/api/?action=leergut_winab_import')
    pg.fill('#lg-w-ab', '2021-06-05'); pg.fill('#lg-w-ab', '2026-01-01')
    pg.wait_for_function("!document.querySelector('#lg-w-knoepfe').hidden")
    verspaetet(pg, halten[0]); pg.unroute('**/api/?action=leergut_winab_import')
    check('CSV-Vorschau: verspätete Antwort einer früheren Prüfung ändert nichts', [kachel(k) for k in ('belege', 'neuKd', 'neu')] == vor_, (vor_, [kachel(k) for k in ('belege', 'neuKd', 'neu')]))
    pg.fill('#lg-w-ab', '2021-06-05'); pg.dispatch_event('#lg-w-ab', 'change')
    pg.wait_for_function("(document.querySelector('#lg-w-vorschau [data-z=\"belege\"] b')?.textContent || '') === '7'")
    check('CSV-Vorschau: ganze Geschichte – älterer Beleg dabei, Hinweis entfällt', [kachel(k) for k in ('belege', 'neuKd', 'neu')] == ['7', '3', '6'] and pg.locator('#lg-w-vorher').count() == 0)
    pg.click('#lg-w-uebernehmen')
    pg.wait_for_function("(document.querySelector('#lg-w-meldung')?.textContent || '').startsWith('Übernommen')")
    check('CSV übernommen aus der Oberfläche', 'Übernommen: 3 neue Kundenkonten, 1 neues Lieferantenkonto, 6 neue Belege, 0 geändert, 0 ausgeglichen.' in text(pg, '#lg-w-meldung'), text(pg, '#lg-w-meldung'))
    s = V.call('leergut_start')[1]
    pz = {p.get('kundenNr') or p.get('lieferantNr'): p for p in s['partner'] if p.get('kundenNr') or p.get('lieferantNr')}
    sal = {x['id']: x['saldo'] for x in s['konten']}
    check('CSV: Salden aus der Datei (Korrekturen verrechnet, Kübel), Namen aus dem Kundenstamm bzw. „Kunde“, Lieferant am bestehenden Konto',
          sal[pz['9100006']['id']] == {'e2': 4} and sal[pz['9100007']['id']] == {'e2': 4, 'h1': 1, 'kuebel': 2} and sal[pz['9100008']['id']] == {'e2': 9}
          and sal[pz['2930028']['id']] == {'e2': -15} and pz['9100006']['name'] == 'Fleischerei Beispiel (9100006)' and pz['9100007']['name'] == 'Kunde (9100007)'
          and pz['2300004']['id'] == SP and '4000017' not in pz and 'spedition' not in pz['9100006']['winab'], {k: (p['name'], sal.get(p['id'])) for k, p in pz.items()})
    pg.click('#lg-tabs [data-tab="uebersicht"]'); pg.wait_for_selector('#lg-u-kunden tbody tr')
    zeile6 = pg.locator('#lg-u-kunden tbody tr', has_text='9100006').inner_text()
    check('Leergut bei Kunden: letzte Lieferung aus saldierten Belegen (stornierte Lieferung vom 02.09. zählt nicht)', '01.09.2026' in zeile6 and '02.09.2026' not in zeile6, zeile6)
    ctx.close()

    # Einstellungen am Handy: Lademittel mit Kurzbezeichnung und WinAB-Nr. passen in die Breite
    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12', 390, 'dark', 844)
    pg.click('#lg-tabs [data-tab="einstellungen"]'); pg.wait_for_selector('#lg-e-lm tr[data-id="wk2"]')
    check('390px verwalten: Einstellungen mit WinAB-Nr. ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    pg.screenshot(path=os.path.join(SH, 'leergut_einstellungen_390_dark.png'), full_page=True)
    # Excel-Liste der Spedition bis 06.09.2026 mit anderer Menge als WinAB-Beleg 44021 (Lieferant 2300004) → Abgleich in der Vorschau
    roh = storage_raw('leergut-bewegungen')
    bd_alt = json.loads(roh.split('\n', 1)[1] if roh.startswith('<?php') else roh)
    bd = json.loads(json.dumps(bd_alt))
    bd['liste'].append({'id': 'bxlui1', 'partner': SP, 'datum': '2026-09-06', 'typ': 'bewegung', 'abgang': {'e2': 6}, 'zugang': {}, 'beleg': 'LS-Excel-7', 'text': 'Excel-Zeile 99',
                        'quelle': 'import', 'erfasst': {'t': '2026-10-29T08:00:00Z', 'von': 'Test', 'vonId': 'u0'}, 'storno': None})
    bd['rev'] = bd_alt.get('rev', 0) + 1
    storage_write('leergut-bewegungen', bd)
    roh = storage_raw('leergut-stamm')
    sd_alt = json.loads(roh.split('\n', 1)[1] if roh.startswith('<?php') else roh)
    sd = json.loads(json.dumps(sd_alt))
    next(p for p in sd['partner'] if p['id'] == SP)['winabAb'] = '2026-01-01'   # WinAB ergänzt die Excel-Liste ab 2026
    sd['rev'] = sd_alt.get('rev', 0) + 1
    storage_write('leergut-stamm', sd)
    with open(csvd, 'wb') as f:
        f.write(winab_csv(WCSV + [(1, '08.09.2026', '', '2222222', 3, 'Abgang', '44400', 'Lieferschein', 'E2 Kisten')]))
    pg.set_input_files('#lg-w-datei', csvd)
    pg.wait_for_selector('#lg-w-lief [data-lf="2222222"]')
    exc = text(pg, '#lg-w-excel')
    check('CSV-Vorschau: Abgleich mit der Excel-Liste – abweichender Beleg nicht gebucht, früher gebuchter wird storniert, Tabelle mit beiden Mengen',
          '1 Beleg weicht am selben Tag von der Excel-Liste ab' in exc and '1 früher doppelt gebuchter Beleg wird storniert' in exc
          and 'Lieferschein 44021' in text(pg, '#lg-w-abweichend') and 'LS-Excel-7' in text(pg, '#lg-w-abweichend') and '+6' in text(pg, '#lg-w-abweichend'), (exc, text(pg, '#lg-w-abweichend')))
    check('390px: CSV-Vorschau mit Zuordnung und Excel-Abgleich ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    check('CSV-Vorschau: Option „ältere WinAB-Belege stornieren“ vorhanden, standardmäßig aus', pg.locator('#lg-w-aeltere').count() == 1 and not pg.is_checked('#lg-w-aeltere'))
    pg.locator('#lg-w-vorschau').screenshot(path=os.path.join(SH, 'leergut_winab_csv_390_dark.png'))
    bd_alt['rev'] = bd['rev'] + 1
    storage_write('leergut-bewegungen', bd_alt)   # nur Vorschau: Stand von vorher wiederherstellen
    sd_alt['rev'] = sd['rev'] + 1
    storage_write('leergut-stamm', sd_alt)
    ctx.close()

    # Buchen am Handy: Abschreibungen mit beiden Knöpfen, Dachser-Dialog
    ctx, pg = anmelden('bea', 'Buchung-Konto-34', '198.51.100.11', 390, 'light', 844)
    pg.click('#lg-tabs [data-tab="abschreibungen"]'); pg.wait_for_selector('#lg-d-dachser:not([hidden])')
    check('390px buchen: Abschreibungen mit „Dachser-Liste einlesen“ ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    pg.click('#lg-d-dachser'); pg.wait_for_selector('#dlg-dachser[open]')
    pg.fill('#dl-text', DL); pg.click('#dl-pruefen'); pg.wait_for_selector('#dl-vorschau .lg-vorschau')
    check('390px: Dachser-Dialog mit Vorschau passt in die Breite', pg.evaluate("(() => { const d = document.querySelector('#dlg-dachser'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.screenshot(path=os.path.join(SH, 'leergut_dachser_390.png'))
    ctx.close()

    # Nur ansehen: Handy und dunkel
    for breite, thema in ((390, 'light'), (390, 'dark'), (1280, 'dark')):
        ctx, pg = anmelden('lea', 'Leserin-Konto-12', '198.51.100.10', breite, thema, 844 if breite < 500 else 900)
        pg.wait_for_selector('#lg-u-kpis .lg-kpi')
        check(f'{breite}px {thema}: nur ansehen (keine Schnellaktionen, keine Einstellungen)', pg.is_hidden('#lg-schnell') and pg.is_hidden('#lg-tabs [data-tab="einstellungen"]'))
        breit = []
        for tab in ('uebersicht', 'konten', 'abstimmungen', 'abschreibungen', 'bilanz'):
            pg.click(f'#lg-tabs [data-tab="{tab}"]')
            if tab == 'konten':
                pg.click(f'#lg-k-liste [data-konto="{SP}"]'); pg.wait_for_selector('.lg-saldo')
            if tab == 'bilanz':
                pg.wait_for_selector('#lg-b-tabelle table')
            if not pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'):
                breit.append(tab)
            if breite == 390:
                pg.screenshot(path=os.path.join(SH, f'leergut_{tab}_{breite}_{thema}.png'), full_page=True)
        check(f'{breite}px {thema}: kein waagerechtes Scrollen', not breit, breit)
        pg.click('#lg-tabs [data-tab="konten"]')
        check(f'{breite}px {thema}: Konto ohne Buchen-Knöpfe', pg.locator('[data-k-aktion="bewegung"], [data-storno]').count() == 0)
        if thema == 'dark':
            check(f'{breite}px: dunkler Grund', pg.evaluate('getComputedStyle(document.body).backgroundColor') == 'rgb(18, 16, 17)')
        ctx.close()

    ctx, pg = anmelden('otto', 'Ohne-Konto-78', '198.51.100.13', ziel='#lg-err:not([hidden])')
    check('ohne Leergut-Recht: Hinweis statt Inhalt', 'Berechtigung' in text(pg, '#lg-err') and pg.is_hidden('#lg-app'))
    ctx.close()

    # ── Kontoauszug aus Excel (ergänzt nur, ändert nichts): API ──
    def neues_konto(name, **mehr):
        st_, r_ = V.call('leergut_partner_save', {'name': name, 'art': 'spedition', 'mandant': 'standard', 'fristTage': 14, 'lademittel': ['eu', 'e2', 'h1'], **mehr})
        assert st_ == 200, r_
        return r_['partner']['id']

    def saldo_bis(liste, bis=''):
        s_ = {}
        for b_ in liste:
            if b_.get('storno') or (bis and b_['datum'] > bis):
                continue
            for k_, n_ in (b_['abgang'] or {}).items():
                s_[k_] = s_.get(k_, 0) + n_
            for k_, n_ in (b_['zugang'] or {}).items():
                s_[k_] = s_.get(k_, 0) - n_
        return {k_: n_ for k_, n_ in s_.items() if n_}

    def konto_der(pid):
        return V.call('leergut_konto&partner=' + pid)[1]

    def tag(d, bk, mg):
        return {'datum': d, 'zugang': {k: n for k, n in zip(('eu', 'e2', 'h1'), bk) if n}, 'abgang': {k: n for k, n in zip(('eu', 'e2', 'h1'), mg) if n}}

    # Inhalt der Testdatei tests/fixtures/leergut/packmittel-konto.xlsx (Generator konto_erzeugen.py), ohne den Tag mit lauter Nullen
    KT = [tag('2026-06-11', (0, 10, 2), (0, 0, 0)), tag('2026-08-03', (0, 100, 5), (0, 120, 8)), tag('2026-08-04', (2, 60, 3), (0, 50, 6)),
          tag('2026-09-02', (0, 40, 4), (1, 90, 2)), tag('2026-10-05', (0, 30, 0), (0, 25, 5))]
    KA = [{'stichtag': '2026-07-31', 'saldo': {'eu': -10, 'e2': 200, 'h1': 20}}, {'stichtag': '2026-08-31', 'saldo': {'eu': -12, 'e2': 200, 'h1': 24}},
          {'stichtag': '2026-09-30', 'saldo': {'eu': -11, 'e2': 250, 'h1': 22}}, {'stichtag': '2026-10-31', 'saldo': {'eu': -11, 'e2': 245, 'h1': 27}}]
    KB = {'datei': 'packmittel-konto.xlsx', 'bewegungen': KT, 'abstimmungen': KA}
    ANFANG = {'datum': '2026-06-10', 'typ': 'anfang', 'zugang': {'eu': 10}, 'abgang': {'e2': 200, 'h1': 20}}   # Stand vor dem Auszug
    def zahlen(**kw):
        return {'neu': 0, 'gleich': 0, 'abweichend': 0, 'storniert': 0, 'vorBeginn': 0, 'abstimmungenNeu': 0, 'abstimmungenDa': 0,
                'abstimmungenAbweichend': 0, 'abstimmungenZukunft': 0, **kw}

    def winab_buchungen(pid):
        # gleich: 03.08.; abweichend: 04.08. (eu fehlt, e2 61 statt 60); nur bei uns: 15.07. (Bewegung + Korrektur); 02.09. nur storniert; 11.06./05.10. fehlen;
        # Zeitraum = 11.06. (erster Tag der Datei) bis 31.10. (letzter Monatsstand): 01.05. davor und 15.11. danach zählen nicht, 20.10. liegt dahinter
        # noch im Zeitraum (nur bei uns); der Anfangsbestand (15.09.) ist keine Tagesbewegung
        mit_ = [{'datum': '2026-05-01', 'abgang': {'e2': 99}}, {'datum': '2026-07-15', 'abgang': {'e2': 5}}, {'datum': '2026-07-15', 'typ': 'korrektur', 'zugang': {'e2': 1}},
                {'datum': '2026-08-03', 'zugang': {'e2': 100, 'h1': 5}, 'abgang': {'e2': 120, 'h1': 8}}, {'datum': '2026-08-04', 'zugang': {'e2': 61, 'h1': 3}, 'abgang': {'e2': 50, 'h1': 6}},
                {'datum': '2026-09-02', 'zugang': {'e2': 7}}, {'datum': '2026-10-20', 'abgang': {'e2': 9}},
                {'datum': '2026-09-15', 'typ': 'anfang', 'abgang': {'e2': 300}}, {'datum': '2026-11-15', 'abgang': {'e2': 4}}]
        for b_ in mit_:
            st_, r_ = Bb.call('leergut_bewegung_save', {'partner': pid, **b_})
            assert st_ == 200, r_
            if b_['datum'] == '2026-09-02':
                st_, r_ = Bb.call('leergut_bewegung_storno', {'id': r_['bewegung']['id'], 'grund': 'Test'})
                assert st_ == 200, r_

    PK = neues_konto('Test-Packmittelkonto')
    for b_ in (ANFANG, tag('2026-08-03', (0, 100, 5), (0, 120, 8)), tag('2026-08-04', (0, 61, 3), (0, 50, 6)), tag('2026-09-02', (0, 0, 0), (0, 1, 0))):
        st, r = Bb.call('leergut_bewegung_save', {'partner': PK, **b_})
        assert st == 200, r
    st, r = Bb.call('leergut_bewegung_storno', {'id': r['bewegung']['id'], 'grund': 'Test'})
    assert st == 200, r
    vorher = konto_der(PK)
    abst_vorher = len(V.call('leergut_start')[1]['abstimmungen'])
    st, r = V.call('leergut_konto_import', {'partner': PK, **KB, 'vorschau': True})
    check('Kontoauszug Vorschau: 3 neue Tage, 1 gleich (08-03), 1 abweichend (08-04, stornierter Tag 09-02 zählt nicht), 4 Monatsstände', st == 200 and not r['fehler']
          and r['zahlen'] == zahlen(neu=3, gleich=1, abweichend=1, abstimmungenNeu=4) and r['beginn'] == '2026-06-10' and r['storniert'] == [] and r['andere'] == []
          and r['modus'] == 'ergaenzen' and 'tagesabgleich' not in r, r)
    check('Kontoauszug Vorschau: abweichender Tag mit beiden Werten, Konto zum letzten Stichtag vorher/nachher gegen den Stand laut Auszug',
          [(x['datum'], x['bisher']['zugang'], x['datei']['zugang']) for x in r['abweichend']] == [('2026-08-04', {'e2': 61, 'h1': 3}, {'eu': 2, 'e2': 60, 'h1': 3})]
          and r['konto']['stichtag'] == '2026-10-31' and r['konto']['vorher'] == saldo_bis(vorher['bewegungen'], '2026-10-31') and r['konto']['auszug'] == KA[-1]['saldo']
          and r['konto']['nachher'] != r['konto']['vorher'], r['konto'])
    check('Kontoauszug Vorschau schreibt nichts', konto_der(PK)['bewegungen'] == vorher['bewegungen'] and len(V.call('leergut_start')[1]['abstimmungen']) == abst_vorher)
    st, r = V.call('leergut_konto_import', {'partner': PK, **KB})
    k = konto_der(PK)
    neu_b = [b for b in k['bewegungen'] if b['quelle'] == 'konto']
    check('Kontoauszug übernommen: nur die 3 neuen Tage gebucht (Quelle „konto“, Text mit Dateiname, erfasst von Vera), Vorhandenes unverändert',
          st == 200 and r['zahlen']['neu'] == 3 and sorted(b['datum'] for b in neu_b) == ['2026-06-11', '2026-09-02', '2026-10-05']
          and all('packmittel-konto.xlsx' in b['text'] and b['erfasst']['von'] == 'Vera Verwalten' and b['typ'] == 'bewegung' and b['storno'] is None for b in neu_b)
          and all(b in k['bewegungen'] for b in vorher['bewegungen']), (r, k['bewegungen']))
    a_konto = [a for a in k['abstimmungen'] if a['herkunft'] == 'konto']
    check('Kontoauszug: 4 Monatsstände als offene Abstimmung (inkl. 31.07. vor dem ersten Monat), Quelle mit Dateiname, Saldo wie in der Datei',
          sorted((a['stichtag'], a['saldo']) for a in a_konto) == sorted((x['stichtag'], x['saldo']) for x in KA) and all(a['status'] == 'offen' and 'packmittel-konto.xlsx' in a['quelle'] for a in a_konto), a_konto)
    check('Kontoauszug: unser Saldo je Auszug ist der Stand nach den neuen Buchungen (Schnappschuss)',
          all(a['eigen'] == saldo_bis(k['bewegungen'], a['stichtag']) for a in a_konto) and {a['stichtag']: a['eigen'] for a in a_konto}['2026-07-31'] == {'eu': -10, 'e2': 190, 'h1': 18}, [(a['stichtag'], a['eigen']) for a in a_konto])
    check('Kontoauszug: Abweichung nicht gebucht – Tag 08-04 weiter nur mit der alten Buchung', [b['zugang'] for b in k['bewegungen'] if b['datum'] == '2026-08-04'] == [{'e2': 61, 'h1': 3}])
    st, r2 = V.call('leergut_konto_import', {'partner': PK, **KB})
    k2 = konto_der(PK)
    check('Kontoauszug zweimal: nichts geändert (idempotent), alle Tage gleich bzw. abweichend, Monatsstände schon da',
          st == 200 and r2['zahlen'] == zahlen(gleich=4, abweichend=1, abstimmungenDa=4)
          and k2['bewegungen'] == k['bewegungen'] and k2['abstimmungen'] == k['abstimmungen'], r2)
    check('Kontoauszug: Protokoll ohne Mengen', 'Leergut: Kontoauszug (Excel) abgeglichen – Test-Packmittelkonto, 3 neue Tage, 1 schon gebucht, 1 abweichend (nicht gebucht), 4 neue Abstimmungen'
          in json.dumps(A.call('log')[1], ensure_ascii=False))
    # Fehler und Rechte
    PL = neues_konto('Test-Packmittelkonto leer')
    n_leer = len(konto_der(PL)['bewegungen'])
    for name, kb, text_ in (('unbekanntes Lademittel', {'bewegungen': [tag('2026-08-03', (0, 1, 0), (0, 0, 0)) | {'zugang': {'zz': 1}}]}, 'unbekanntes Lademittel'),
                            ('Datum doppelt', {'bewegungen': [KT[0], KT[0]]}, 'doppelt'), ('ungültiges Datum', {'bewegungen': [{**KT[0], 'datum': '31.04.2026'}]}, 'Datum'),
                            ('Menge negativ', {'bewegungen': [tag('2026-08-03', (0, -1, 0), (0, 0, 0))]}, 'Zahl ab 0'),
                            ('Stichtag doppelt', {'bewegungen': [], 'abstimmungen': [KA[0], KA[0]]}, 'doppelt')):
        st, r = V.call('leergut_konto_import', {'partner': PL, 'datei': 'x.xlsx', 'abstimmungen': [], **kb, 'vorschau': True})
        check(f'Kontoauszug Vorschau: {name} → Fehler mit Zeilennummer', st == 200 and len(r['fehler']) >= 1 and text_ in r['fehler'][-1]['text'] and r['fehler'][-1]['zeile'] >= 1, r)
        st, r = V.call('leergut_konto_import', {'partner': PL, 'datei': 'x.xlsx', 'abstimmungen': [], **kb})
        check(f'Kontoauszug übernehmen: {name} → 422, nichts gebucht', st == 422 and r['fehler'] and len(konto_der(PL)['bewegungen']) == n_leer, (st, r))
    check('Kontoauszug: unbekannter Partner → 404', V.call('leergut_konto_import', {'partner': 'pnix', **KB, 'vorschau': True})[0] == 404)
    check('Kontoauszug: nur mit „verwalten“ (Buchen und Ansehen 403, ohne Anmeldung nicht)', Bb.call('leergut_konto_import', {'partner': PL, **KB})[0] == 403
          and L.call('leergut_konto_import', {'partner': PL, **KB})[0] == 403 and N.call('leergut_konto_import', {'partner': PL, **KB})[0] in (401, 404) and len(konto_der(PL)['bewegungen']) == n_leer)
    check('Kontoauszug: inaktives Konto → 422', V.call('leergut_konto_import', {'partner': neues_konto('Test-Packmittelkonto inaktiv', aktiv=False), **KB, 'vorschau': True})[0] == 422)
    # Konten mit WinAB-Nummer: Modus „vergleich“ – nie eine Tagesbuchung, nur Monatsstände als Auszüge, Tage nur im Tagesabgleich
    for name, mehr in (('Kundennummer', {'art': 'kunde', 'kundenNr': '9100901'}), ('Lieferantennummer', {'lieferantNr': '2850901'}),
                       ('weitere Lieferantennummern', {'lieferantNr': '2850902', 'lieferantNrWeitere': ['2850903']})):
        pw_ = neues_konto('Test-Packmittelkonto WinAB ' + name, **mehr)
        st1, r1 = V.call('leergut_konto_import', {'partner': pw_, **KB, 'vorschau': True})
        check(f'Kontoauszug WinAB-{name}: Vorschau im Modus „vergleich“, keine neuen Tage, 4 neue Monatsstände, alle 5 Tage nur in der Datei, nichts geschrieben',
              st1 == 200 and r1['modus'] == 'vergleich' and r1['zahlen'] == zahlen(abstimmungenNeu=4) and r1['tagesabgleich']['tageAbweichend'] == 5 and r1['tagesabgleich']['nurDatei'] == 5
              and r1['abweichend'] == [] and r1['andere'] == [] and not konto_der(pw_)['bewegungen'] and not konto_der(pw_)['abstimmungen'], r1)
        st2, r2_ = V.call('leergut_konto_import', {'partner': pw_, **KB})
        check(f'Kontoauszug WinAB-{name}: Übernehmen bucht KEINE Bewegung, legt nur die 4 Monatsstände an',
              st2 == 200 and not konto_der(pw_)['bewegungen'] and sorted((a['stichtag'], a['saldo']) for a in konto_der(pw_)['abstimmungen']) == sorted((x['stichtag'], x['saldo']) for x in KA), r2_)
    # Ein Konto mit eigenen Buchungen: Tagesabgleich je Tag
    PV = neues_konto('Test-Packmittelkonto WinAB Vergleich', art='kunde', kundenNr='9100902')
    winab_buchungen(PV)
    st, r = V.call('leergut_konto_import', {'partner': PV, **KB, 'vorschau': True})
    ta = r.get('tagesabgleich', {})
    check('Tagesabgleich: gleicher Tag (03.08.) nicht gelistet; Tage nur in der Datei, abweichender Tag, Tage nur bei uns (mit Korrektur gerechnet; auch am Rand 20.10. nach dem letzten Tag der Datei), stornierte Buchung und Anfangsbestand zählen nicht, Tage außerhalb des Zeitraums (01.05., 15.11.) ignoriert',
          st == 200 and [x['datum'] for x in ta['zeilen']] == ['2026-06-11', '2026-07-15', '2026-08-04', '2026-09-02', '2026-10-05', '2026-10-20']
          and (ta['tageGleich'], ta['tageAbweichend'], ta['nurDatei'], ta['nurWir']) == (1, 6, 3, 2), r)
    check('Tagesabgleich: Zeitraum = erster Tag der Datei bis letzter Monatsstand (31.10. liegt nach dem letzten Tag 05.10.)', (ta['von'], ta['bis']) == ('2026-06-11', '2026-10-31'), ta)
    st_, r_ = V.call('leergut_konto_import', {'partner': PV, **KB, 'abstimmungen': [], 'vorschau': True})
    check('Tagesabgleich: ohne Monatsstände endet der Zeitraum am letzten Tag der Datei (20.10. fällt weg)', st_ == 200 and (r_['tagesabgleich']['von'], r_['tagesabgleich']['bis']) == ('2026-06-11', '2026-10-05')
          and [x['datum'] for x in r_['tagesabgleich']['zeilen']][-1] == '2026-10-05', r_)
    st_, r_ = V.call('leergut_konto_import', {'partner': PV, **KB, 'abstimmungen': [{'stichtag': '2026-05-31', 'saldo': {'e2': 1}}], 'vorschau': True})
    check('Tagesabgleich: ein Monatsstand vor der Datei zieht den Anfang auf den Tag danach (01.06.)', st_ == 200 and r_['tagesabgleich']['von'] == '2026-06-01', r_)
    check('Tagesabgleich: Werte je Tag (Datei, bei uns, Differenz = Datei − wir)',
          [(x['datei'], x['wir'], x['diff']) for x in ta['zeilen']] == [
              ({'e2': -10, 'h1': -2}, {}, {'e2': -10, 'h1': -2}),
              ({}, {'e2': 4}, {'e2': -4}),
              ({'eu': -2, 'e2': -10, 'h1': 3}, {'e2': -11, 'h1': 3}, {'eu': -2, 'e2': 1}),
              ({'eu': 1, 'e2': 50, 'h1': -2}, {}, {'eu': 1, 'e2': 50, 'h1': -2}),
              ({'e2': -5, 'h1': 5}, {}, {'e2': -5, 'h1': 5}),
              ({}, {'e2': 9}, {'e2': -9})], ta['zeilen'])
    check('Tagesabgleich: laufende Summe der Differenzen ab dem ersten Tag, Summe = letzter Stand',
          [x['lauf'] for x in ta['zeilen']] == [{'e2': -10, 'h1': -2}, {'e2': -14, 'h1': -2}, {'eu': -2, 'e2': -13, 'h1': -2}, {'eu': -1, 'e2': 37, 'h1': -4}, {'eu': -1, 'e2': 32, 'h1': 1}, {'eu': -1, 'e2': 23, 'h1': 1}]
          and ta['summe'] == {'eu': -1, 'e2': 23, 'h1': 1}, ta)
    vor_ = konto_der(PV)
    st, r = V.call('leergut_konto_import', {'partner': PV, **KB})
    nach_ = konto_der(PV)
    check('Tagesabgleich: Übernehmen ändert keine Bewegung (Liste unverändert, keine Quelle „konto“), 4 neue Monatsstände mit unserem Saldo als Schnappschuss',
          st == 200 and nach_['bewegungen'] == vor_['bewegungen'] and not [b for b in nach_['bewegungen'] if b['quelle'] == 'konto']
          and sorted(a['stichtag'] for a in nach_['abstimmungen']) == [x['stichtag'] for x in KA]
          and all(a['eigen'] == saldo_bis(nach_['bewegungen'], a['stichtag']) for a in nach_['abstimmungen']), r)
    st, r = V.call('leergut_konto_import', {'partner': PV, **KB})
    check('Tagesabgleich: zweites Übernehmen ändert nichts (Monatsstände schon da), Abgleich bleibt gleich',
          st == 200 and nach_ == konto_der(PV) and r['zahlen'] == zahlen(abstimmungenDa=4) and r['tagesabgleich'] == ta, r)
    # CSV des Tagesabgleichs
    EXP = {'liste': 'tagesabgleich', 'partner': PV, **KB}
    check('Tagesabgleich-CSV: nur mit „verwalten“ (Buchen und Ansehen 403, ohne Anmeldung nicht)', Bb.call('leergut_export', EXP)[0] == 403 and L.call('leergut_export', EXP)[0] == 403
          and N.call('leergut_export', EXP)[0] in (401, 403, 404))
    check('Tagesabgleich-CSV: Konto ohne WinAB-Nummer 422, Fehler in der Datei 422, unbekanntes Konto 404',
          V.call('leergut_export', {**EXP, 'partner': PL})[0] == 422 and V.call('leergut_export', {**EXP, 'bewegungen': [KT[0], KT[0]]})[0] == 422
          and V.call('leergut_export', {**EXP, 'partner': 'pnix'})[0] == 404)
    st, _, raw = V.call('leergut_export', EXP, raw=True)
    csv_ = raw.lstrip('\ufeff').rstrip('\r\n').split('\r\n')
    check('Tagesabgleich-CSV: BOM, Kopf je Packmittel (Kurzbezeichnung) laut Datei / bei uns / Differenz / laufend, 6 Tage mit Zahlen, Summenzeile',
          st == 200 and raw.startswith('\ufeff"Datum";') and csv_ == [
              '"Datum";"E2 laut Datei";"E2 bei uns";"E2 Differenz";"E2 laufend";"H1 laut Datei";"H1 bei uns";"H1 Differenz";"H1 laufend";"EU laut Datei";"EU bei uns";"EU Differenz";"EU laufend"',
              '"11.06.2026";"-10";"0";"-10";"-10";"-2";"0";"-2";"-2";"0";"0";"0";"0"',
              '"15.07.2026";"0";"4";"-4";"-14";"0";"0";"0";"-2";"0";"0";"0";"0"',
              '"04.08.2026";"-10";"-11";"1";"-13";"3";"3";"0";"-2";"-2";"0";"-2";"-2"',
              '"02.09.2026";"50";"0";"50";"37";"-2";"0";"-2";"-4";"1";"0";"1";"-1"',
              '"05.10.2026";"-5";"0";"-5";"32";"5";"0";"5";"1";"0";"0";"0";"-1"',
              '"20.10.2026";"0";"9";"-9";"23";"0";"0";"0";"1";"0";"0";"0";"-1"',
              '"Summe";"";"";"23";"";"";"";"1";"";"";"";"-1";""'], csv_)
    check('Tagesabgleich-CSV: schreibt nichts (Konto unverändert), Protokoll nennt Konto und Zahl, keine Mengen',
          konto_der(PV) == nach_ and 'Leergut: Tagesabgleich Test-Packmittelkonto WinAB Vergleich als CSV heruntergeladen (6 abweichende Tage)' in json.dumps(A.call('log')[1], ensure_ascii=False))
    # Der Modus der Vorschau gilt beim Übernehmen: ein inzwischen geändertes Konto (WinAB-Nummer entfernt) bucht nichts, sondern bekommt 409
    PM = neues_konto('Test-Packmittelkonto Moduswechsel', art='kunde', kundenNr='9100904')
    st, r = V.call('leergut_konto_import', {'partner': PM, **KB, 'vorschau': True})
    pm_ = konto_der(PM)['partner']
    st2, r2 = V.call('leergut_partner_save', {'id': PM, 'rev': pm_['rev'], 'name': pm_['name'], 'art': 'kunde', 'mandant': 'standard', 'fristTage': 14, 'lademittel': ['eu', 'e2', 'h1'], 'kundenNr': ''})
    st3, r3 = V.call('leergut_konto_import', {'partner': PM, **KB, 'modus': r['modus']})
    check('Kontoauszug: Modus der Vorschau „vergleich“, danach WinAB-Nummer entfernt – Übernehmen mit dem alten Modus 409, nichts gebucht, keine Abstimmung',
          st == 200 and r['modus'] == 'vergleich' and st2 == 200 and st3 == 409 and 'inzwischen geändert' in r3['error'] and not konto_der(PM)['bewegungen'] and not konto_der(PM)['abstimmungen'], (r2, r3))
    st, r = V.call('leergut_konto_import', {'partner': PM, **KB, 'modus': 'ergaenzen'})
    check('Kontoauszug: mit dem gültigen Modus „ergaenzen“ wird übernommen (5 neue Tage, 4 Monatsstände)', st == 200 and r['zahlen']['neu'] == 5 and r['zahlen']['abstimmungenNeu'] == 4, r)
    st, r = V.call('leergut_konto_import', {'partner': PL, 'datei': 'x.xlsx', 'abstimmungen': [], 'bewegungen': [KT[0]] * 5001, 'vorschau': True})
    check('Kontoauszug: zu viele Tage in einer Datei → 422 (Grenze), nichts gebucht', st == 422 and 'Zu viele' in r.get('error', '') and len(konto_der(PL)['bewegungen']) == n_leer, (st, r))
    st, r = V.call('leergut_konto_import', {'partner': PL, **KB, 'datei': 'x' * 101, 'vorschau': True})
    check('Kontoauszug: Dateiname über 100 Zeichen → 422 statt stilles Kürzen', st == 422 and 'Dateiname' in r.get('error', ''), (st, r))

    # Beginn des Kontos und Klassen je Tag
    PB = neues_konto('Test-Packmittelkonto Anfang inmitten')
    st, r = Bb.call('leergut_bewegung_save', {'partner': PB, **ANFANG, 'datum': '2026-08-31'})
    assert st == 200, r
    st, r = V.call('leergut_konto_import', {'partner': PB, **KB, 'vorschau': True})
    check('Kontoauszug: Anfangsbestand mitten in der Datei – frühere Tage nicht gebucht (vorBeginn), spätere neu', st == 200 and r['beginn'] == '2026-08-31'
          and r['zahlen'] == zahlen(neu=2, vorBeginn=3, abstimmungenNeu=4) and not [b for b in konto_der(PB)['bewegungen'] if b['quelle'] == 'konto'], r)
    st, r = V.call('leergut_konto_import', {'partner': PB, **KB})
    k = konto_der(PB)
    check('Kontoauszug: übernommen – nur 09-02 und 10-05 gebucht', st == 200 and sorted(b['datum'] for b in k['bewegungen'] if b['quelle'] == 'konto') == ['2026-09-02', '2026-10-05'], r)
    st, r = V.call('leergut_konto_import', {'partner': PB, **KB})
    check('Kontoauszug: Anfangsbestand-Konto zweimal – nichts mehr zu tun', r['zahlen'] == zahlen(gleich=2, vorBeginn=3, abstimmungenDa=4), r)

    PC = neues_konto('Test-Packmittelkonto bestätigter Auszug')
    st, r = Bb.call('leergut_abstimmung_save', {'partner': PC, 'stichtag': '2026-09-30', 'eingang': '2026-10-02', 'saldo': {'e2': 251}, 'status': 'bestaetigt'})
    assert st == 200, r
    st, r = V.call('leergut_konto_import', {'partner': PC, **KB})
    k = konto_der(PC)
    check('Kontoauszug: bestätigter Auszug setzt den Beginn – bis 30.09. nicht gebucht, nur 10-05 neu; gleicher Stichtag mit anderem Saldo bleibt unverändert',
          st == 200 and r['beginn'] == '2026-09-30' and r['zahlen'] == zahlen(neu=1, vorBeginn=4, abstimmungenNeu=3, abstimmungenAbweichend=1)
          and [b['datum'] for b in k['bewegungen']] == ['2026-10-05'] and len(k['abstimmungen']) == 4
          and [(a['saldo'], a['status']) for a in k['abstimmungen'] if a['stichtag'] == '2026-09-30'] == [({'e2': 251}, 'bestaetigt')]
          and [(x['art'], x['datei'], x['modul']) for x in r['auszuege'] if x['stichtag'] == '2026-09-30'] == [('abweichend', KA[2]['saldo'], {'e2': 251})], r)

    PS = neues_konto('Test-Packmittelkonto storniert')
    V.call('leergut_konto_import', {'partner': PS, **KB})
    st, r = Bb.call('leergut_bewegung_storno', {'id': [b['id'] for b in konto_der(PS)['bewegungen'] if b['datum'] == '2026-08-03'][0], 'grund': 'Test'})
    assert st == 200, r
    n_s = len(konto_der(PS)['bewegungen'])
    st, r = V.call('leergut_konto_import', {'partner': PS, **KB})
    check('Kontoauszug: bewusst stornierter Tag wird nicht erneut gebucht (storniert), Rest gleich', st == 200 and r['zahlen'] == zahlen(gleich=4, storniert=1, abstimmungenDa=4)
          and r['storniert'] == ['2026-08-03'] and len(konto_der(PS)['bewegungen']) == n_s, r)

    PA = neues_konto('Test-Packmittelkonto andere Tage')
    for d_, typ_ in (('2026-05-01', 'bewegung'), ('2026-08-10', 'korrektur'), ('2026-11-01', 'bewegung')):
        st, r = Bb.call('leergut_bewegung_save', {'partner': PA, 'datum': d_, 'typ': typ_, 'zugang': {'e2': 7}})
        assert st == 200, r
    st, r = Bb.call('leergut_abstimmung_save', {'partner': PA, 'stichtag': '2026-08-31', 'saldo': {'e2': 1}})
    assert st == 200, r
    st, r = V.call('leergut_konto_import', {'partner': PA, **KB})
    k = konto_der(PA)
    check('Kontoauszug: Fremdbuchung an einem Tag zwischen den Tagen der Datei wird gemeldet („andere“), nichts geändert; Tage davor und danach nicht',
          st == 200 and [(x['datum'], x['typ'], x['quelle'], x['zugang']) for x in r['andere']] == [('2026-08-10', 'korrektur', 'hand', {'e2': 7})] and r['zahlen']['neu'] == 5
          and len([b for b in k['bewegungen'] if b['quelle'] == 'hand']) == 3, r)
    check('Kontoauszug: vorhandener Auszug mit anderem Saldo bleibt unverändert, drei neu; alle vier in der Antwort mit Ergebnis',
          r['zahlen']['abstimmungenAbweichend'] == 1 and r['zahlen']['abstimmungenNeu'] == 3 and len(k['abstimmungen']) == 4
          and [a['saldo'] for a in k['abstimmungen'] if a['stichtag'] == '2026-08-31'] == [{'e2': 1}]
          and [x['art'] for x in r['auszuege']] == ['neu', 'abweichend', 'neu', 'neu'], r)

    PZ = neues_konto('Test-Packmittelkonto Zukunft')
    st, r = V.call('leergut_konto_import', {'partner': PZ, 'datei': 'x.xlsx', 'bewegungen': [], 'abstimmungen': [KA[0], {'stichtag': '2099-12-31', 'saldo': {'e2': 5}}]})
    k = konto_der(PZ)
    check('Kontoauszug: Stichtag in der Zukunft wird nicht angelegt (zukunft), der vergangene schon',
          st == 200 and r['zahlen'] == zahlen(abstimmungenNeu=1, abstimmungenZukunft=1) and [a['stichtag'] for a in k['abstimmungen']] == ['2026-07-31']
          and [(x['stichtag'], x['art']) for x in r['auszuege']] == [('2026-07-31', 'neu'), ('2099-12-31', 'zukunft')] and r['konto']['stichtag'] == '2026-07-31', r)

    # ── Kontoauszug aus Excel: Oberfläche ──
    xlsx = os.path.join(HIER, '..', 'fixtures', 'leergut', 'packmittel-konto.xlsx')
    P2 = neues_konto('Test-Spedition Excel')
    st, r = Bb.call('leergut_bewegung_save', {'partner': P2, **ANFANG})
    P3 = neues_konto('Test-Spedition Handy')
    P4 = neues_konto('Test-Spedition Anfang')
    for b_ in ({**ANFANG, 'datum': '2026-08-31'}, {'datum': '2026-09-10', 'typ': 'korrektur', 'zugang': {'e2': 3}}):
        st, r = Bb.call('leergut_bewegung_save', {'partner': P4, **b_})
        assert st == 200, r
    P5 = neues_konto('Test-Spedition Storno')
    V.call('leergut_konto_import', {'partner': P5, **KB})
    st, r = Bb.call('leergut_bewegung_storno', {'id': [b['id'] for b in konto_der(P5)['bewegungen'] if b['datum'] == '2026-08-03'][0], 'grund': 'Test'})
    assert st == 200, r
    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12')
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{P2}"]'); pg.wait_for_selector('.lg-saldo')
    check('Kontoauszug UI: Knopf „Kontoauszug einlesen (Excel)“ am Konto mit Recht verwalten', pg.is_visible('[data-k-aktion="kontoauszug"]'))
    pg.set_input_files('#ka-datei', xlsx)
    pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    kachel = lambda n: pg.inner_text(f'#ka-vorschau [data-z="{n}"] b') if pg.locator(f'#ka-vorschau [data-z="{n}"]').count() else '–'   # Kachel nur bei Zahl über 0
    check('Kontoauszug UI: Vorschau – 5 neue Tage (Nulltag weggelassen), 4 Monatsstände, sonst keine Kachel (nichts abweichend, storniert, vor Beginn)',
          [kachel(n) for n in ('neu', 'gleich', 'abweichend', 'abstimmungenNeu', 'abstimmungenDa', 'storniert', 'vorBeginn')] == ['5', '–', '–', '4', '–', '–', '–'] and pg.is_enabled('#ka-uebernehmen')
          and pg.locator('#ka-beginn, #ka-storniert, #ka-andere').count() == 0 and pg.locator('#ka-auszuege tbody tr').count() == 4
          and 'test-spedition excel' in text(pg, '#ka-kopf').lower() and 'packmittel-konto.xlsx' in text(pg, '#ka-kopf'), text(pg, '#ka-vorschau'))
    check('Kontoauszug UI: Konto danach stimmt mit dem Stand laut Datei überein (31.10.2026)', 'Konto zum 31.10.2026' in text(pg, '#ka-vorschau') and 'danach gleich dem Stand laut Datei' in text(pg, '#ka-vorschau'), text(pg, '#ka-vorschau'))
    check('Kontoauszug UI: noch nichts gebucht (Vorschau)', not [b for b in konto_der(P2)['bewegungen'] if b['quelle'] == 'konto'])
    pg.screenshot(path=os.path.join(SH, 'leergut_kontoauszug_1280.png'))
    pg.mouse.click(4, 4)
    check('Kontoauszug UI: Klick neben den Dialog schließt nicht', pg.is_visible('#dlg-kontoauszug'))
    pg.click('#ka-uebernehmen'); zu(pg, '#dlg-kontoauszug')
    pg.wait_for_function("(document.querySelector('#lg-toast')?.textContent || '').startsWith('Kontoauszug übernommen')")
    k = konto_der(P2)
    check('Kontoauszug UI: übernommen – Tage und Monatsstände wie in der Datei (Parser = Testdaten), Saldo zum 31.10. gleich dem Stand laut Datei',
          sorted((b['datum'], b['zugang'] or {}, b['abgang'] or {}) for b in k['bewegungen'] if b['quelle'] == 'konto') == sorted((b['datum'], b['zugang'], b['abgang']) for b in KT)
          and sorted((a['stichtag'], a['saldo']) for a in k['abstimmungen']) == sorted((x['stichtag'], x['saldo']) for x in KA)
          and saldo_bis(k['bewegungen'], '2026-10-31') == KA[-1]['saldo'], k['abstimmungen'])
    pg.wait_for_function("(document.querySelector('#lg-k-detail')?.textContent || '').includes('+245')")
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    check('Kontoauszug UI: zweimal dieselbe Datei – „Alles schon erfasst“, Übernehmen gesperrt', 'Alles schon erfasst' in text(pg, '#ka-meldung') and pg.is_disabled('#ka-uebernehmen')
          and [kachel(n) for n in ('neu', 'gleich', 'abstimmungenNeu', 'abstimmungenDa')] == ['0', '5', '0', '4'], text(pg, '#ka-vorschau'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    # Datei gewählt, Fenster geschlossen, anderes Konto: die verspätete Vorschau des ersten Kontos erscheint nicht im Fenster des zweiten
    halten = zurueckhalten(pg, '**/api/?action=leergut_konto_import')
    pg.click(f'#lg-k-liste [data-konto="{P3}"]'); pg.wait_for_function("document.querySelector('#lg-k-detail').textContent.includes('Test-Spedition Handy')")
    with pg.expect_request('**/api/?action=leergut_konto_import'):
        pg.set_input_files('#ka-datei', xlsx)
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.click(f'#lg-k-liste [data-konto="{P4}"]'); pg.wait_for_function("document.querySelector('#lg-k-detail').textContent.includes('Test-Spedition Anfang')")
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    vor_ = text(pg, '#ka-vorschau')
    verspaetet(pg, halten[0]); pg.unroute('**/api/?action=leergut_konto_import')
    check('Kontoauszug UI: verspätete Vorschau eines anderen Kontos wird verworfen', text(pg, '#ka-vorschau') == vor_ and 'test-spedition anfang' in text(pg, '#ka-kopf').lower(), text(pg, '#ka-vorschau')[:300])
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.click(f'#lg-k-liste [data-konto="{P2}"]'); pg.wait_for_function("document.querySelector('#lg-k-detail').textContent.includes('Test-Spedition Excel')")
    # Dateien mit Fehlern in Kopfzeilen und Monaten: klare Meldung, nichts zu übernehmen
    import openpyxl

    def ka_variante(name, aendern, fehlertext=None):
        wb_ = openpyxl.load_workbook(xlsx)
        aendern(wb_)
        pfad_ = os.path.join(tempfile.mkdtemp(), 'variante.xlsx'); wb_.save(pfad_)
        pg.set_input_files('#ka-datei', pfad_)
        pg.wait_for_function("(document.querySelector('#ka-meldung')?.textContent || '').length > 0 || !!document.querySelector('#ka-vorschau .lg-vorschau')")
        t_ = text(pg, '#ka-meldung')
        if fehlertext:
            check(f'Kontoauszug UI: {name} – „{fehlertext}“, Übernehmen gesperrt', fehlertext in t_ and pg.is_disabled('#ka-uebernehmen') and not text(pg, '#ka-vorschau'), t_)
            pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')

    def umbenennen(zelle, wert):
        def f_(wb_): wb_['Pro Tag'][zelle] = wert
        return f_

    def ohne_seite(wb_):
        wb_['Pro Tag'].unmerge_cells('C4:E4'); wb_['Pro Tag']['C4'] = None

    def monat_mit_jahr(wb_):
        for z_ in wb_['Stand Monatsende']['B']:
            if z_.value in ('August', 'September', 'Oktober'): z_.value += ' 2026'

    ka_variante('unbekanntes Packmittel', umbenennen('C5', 'Kartons'), 'Das Packmittel „Kartons“ gibt es im Modul nicht')
    ka_variante('Teiltreffer ist kein Treffer', umbenennen('C5', 'Euro-Paletten-Kartons'), 'gibt es im Modul nicht')
    ka_variante('Packmittel ohne Überschrift bekommen/mitgegeben', ohne_seite, 'keiner Überschrift')
    ka_variante('Packmittel zweimal unter bekommen', umbenennen('D5', 'Euro-Paletten'), 'zweimal unter „bekommen“')
    ka_variante('Stand fehlt', lambda wb_: wb_['Stand Monatsende'].__setitem__('H10', None), 'fehlt der Stand von')
    ka_variante('Stand doppelt', lambda wb_: wb_['Stand Monatsende'].__setitem__('B6', 'August'), 'zweimal')
    ka_variante('Jahr nicht eindeutig', lambda wb_: wb_['Pro Tag'].__setitem__('A7', datetime.datetime(2025, 6, 11)), 'Bitte den Monat mit Jahr eintragen')
    ka_variante('Monat mit Jahr', monat_mit_jahr)
    check('Kontoauszug UI: Monat „August 2026“ in der Datei wird gelesen – dieselben 4 Monatsstände und 5 Tage wie ohne Jahr (am Konto schon da)', [kachel(n) for n in ('gleich', 'abstimmungenDa', 'abstimmungenNeu')] == ['5', '4', '0'] and pg.is_disabled('#ka-uebernehmen'), text(pg, '#ka-vorschau'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')

    # Vorschau mit Beginn und Fremdbuchungen (P4), mit stornierem Tag (P5)
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{P4}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    check('Kontoauszug UI: Anfangsbestand mitten in der Datei – Hinweis „3 Tage bis 31.08.2026 nicht gebucht“, Kacheln, Fremdbuchung vom 10.09. gelistet, Monatsstände-Tabelle',
          '3 Tage bis 31.08.2026 nicht gebucht' in text(pg, '#ka-beginn') and 'bestätigter Auszug' in text(pg, '#ka-beginn') and [kachel(n) for n in ('neu', 'vorBeginn', 'gleich')] == ['2', '3', '–']
          and '10.09.2026' in text(pg, '#ka-andere') and pg.locator('#ka-andere tbody tr').count() == 1 and pg.locator('#ka-auszuege tbody tr').count() == 4
          and 'wird angelegt' in text(pg, '#ka-auszuege') and pg.is_enabled('#ka-uebernehmen'), text(pg, '#ka-vorschau'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.click(f'#lg-k-liste [data-konto="{P5}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    check('Kontoauszug UI: bewusst stornierter Tag 03.08.2026 genannt, nicht erneut gebucht, sonst alles schon da – nichts zu übernehmen',
          '03.08.2026' in text(pg, '#ka-storniert') and [kachel(n) for n in ('neu', 'storniert', 'gleich', 'abstimmungenDa')] == ['0', '1', '4', '4']
          and 'schon da' in text(pg, '#ka-auszuege') and 'Alles schon erfasst' in text(pg, '#ka-meldung') and pg.is_disabled('#ka-uebernehmen'), text(pg, '#ka-vorschau'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    ctx.close()

    ctx, pg = anmelden('bea', 'Buchung-Konto-34', '198.51.100.11')
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{P3}"]'); pg.wait_for_selector('.lg-salden, .lg-leer-text')
    pg.wait_for_selector('[data-k-aktion="bewegung"]')
    check('Kontoauszug UI: ohne Recht verwalten kein Knopf', pg.locator('[data-k-aktion="kontoauszug"]').count() == 0)
    ctx.close()

    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12', 390, 'dark', 844)
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{P3}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau #ka-konto')
    check('Kontoauszug UI 390px: Vorschau (Konto ohne Anfangsbestand weicht ab) ohne waagerechtes Scrollen',
          'weicht vom Stand laut Datei ab' in text(pg, '#ka-vorschau') and pg.evaluate("(() => { const d = document.querySelector('#dlg-kontoauszug'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.click(f'#lg-k-liste [data-konto="{P4}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau #ka-andere')
    check('Kontoauszug UI 390px: Vorschau mit Beginn-Hinweis, Fremdbuchungen und Monatsständen ohne waagerechtes Scrollen',
          pg.is_visible('#ka-beginn') and pg.is_visible('#ka-auszuege') and pg.evaluate("(() => { const d = document.querySelector('#dlg-kontoauszug'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.screenshot(path=os.path.join(SH, 'leergut_kontoauszug_390_dark.png'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    ctx.close()

    # Konto mit WinAB-Nummer: Tagesabgleich statt Tagesbuchungen
    PU = neues_konto('Test-Spedition WinAB', art='kunde', kundenNr='9100903')
    winab_buchungen(PU)
    bew_vor = konto_der(PU)['bewegungen']
    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12')
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{PU}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    import openpyxl
    wb_ = openpyxl.load_workbook(xlsx); wb_['Pro Tag']['C5'] = 'Kartons'
    kaputt_ = os.path.join(tempfile.mkdtemp(), 'kaputt.xlsx'); wb_.save(kaputt_)
    pg.set_input_files('#ka-datei', kaputt_)
    pg.wait_for_function("(document.querySelector('#ka-meldung')?.textContent || '').length > 0")
    check('Tagesabgleich UI: WinAB-Konto mit fehlerhafter Datei – kein Hinweis (schon gar nicht „werden neu gebucht“), Übernehmen gesperrt',
          not pg.is_visible('#ka-hilfe') and text(pg, '#ka-hilfe') == '' and 'neu gebucht' not in text(pg, '#dlg-kontoauszug') and pg.is_disabled('#ka-uebernehmen'), text(pg, '#dlg-kontoauszug'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-tagesabgleich')
    check('Tagesabgleich UI: Hinweis zum WinAB-Konto, Ergänzungs-Hinweis weg, Knopf „Monatsstände übernehmen“ aktiv',
          'wird aus WinAB bzw. der Dachser-Liste geführt' in text(pg, '#ka-hilfe') and 'Übernommen werden nur die Monatsstände als Auszüge' in text(pg, '#ka-hilfe')
          and 'neu gebucht' not in text(pg, '#ka-hilfe') and pg.is_visible('#ka-hilfe') and text(pg, '#ka-uebernehmen') == 'Monatsstände übernehmen' and pg.is_enabled('#ka-uebernehmen'))
    check('Tagesabgleich UI: Zeitraum der Datei 11.06. bis 31.10. (letzter Monatsstand), Kacheln Tage gleich 1, Tage abweichend 6 (nur Datei 3 · nur bei uns 2), Monatsstände neu 4 / schon da 0, keine Kachel „Neue Tage“',
          [kachel(n) for n in ('tageGleich', 'tageAbweichend', 'abstimmungenNeu', 'abstimmungenDa', 'neu')] == ['1', '6', '4', '0', '–']
          and 'Zeitraum der Datei: 11.06.2026 bis 31.10.2026' in text(pg, '#ka-zeitraum')
          and 'nur Datei 3 · nur bei uns 2' in text(pg, '#ka-vorschau [data-z="tageAbweichend"] span'), text(pg, '#ka-vorschau'))
    check('Tagesabgleich UI: Tabelle mit 6 Tagen (Datum, laut Datei, bei uns, Differenz, laufend), Summenzeile',
          pg.locator('#ka-tagesabgleich tbody tr').count() == 6 and [t.strip() for t in pg.locator('#ka-tagesabgleich thead th').all_text_contents()] == ['Datum', 'laut Datei', 'bei uns', 'Differenz', 'laufend']
          and text(pg, '#ka-tagesabgleich tbody tr:nth-child(3) td:nth-child(1)') == '04.08.2026' and pg.locator('#ka-tagesabgleich tfoot tr').count() == 1 and 'Summe' in text(pg, '#ka-tagesabgleich tfoot'), text(pg, '#ka-tagesabgleich'))
    check('Tagesabgleich UI: Monatsstände-Tabelle und Konto „bei uns“ gegen „laut Datei“, noch nichts geschrieben',
          pg.locator('#ka-auszuege tbody tr').count() == 4 and 'bei uns' in text(pg, '#ka-konto thead').lower() and 'konto vorher' not in text(pg, '#ka-konto thead').lower() and konto_der(PU)['bewegungen'] == bew_vor and not konto_der(PU)['abstimmungen'])
    pg.screenshot(path=os.path.join(SH, 'leergut_tagesabgleich_1280.png'))
    with pg.expect_download() as dl_:
        pg.click('#ka-csv')
    csv_ui = open(dl_.value.path(), encoding='utf-8', newline='').read()
    check('Tagesabgleich UI: „Als CSV herunterladen“ liefert die Datei (Name Leergut-Tagesabgleich_…, Kopf „Datum“, 6 Tage und Summe, gleiche Zahlen wie die Tabelle)',
          dl_.value.suggested_filename.startswith('Leergut-Tagesabgleich_') and csv_ui.startswith('\ufeff"Datum";') and len(csv_ui.strip().split('\r\n')) == 8
          and csv_ui.strip().split('\r\n')[-1] == '"Summe";"";"";"23";"";"";"";"1";"";"";"";"-1";""', csv_ui[:200])
    pg.mouse.click(4, 4)
    check('Tagesabgleich UI: Klick neben den Dialog schließt nicht', pg.is_visible('#dlg-kontoauszug'))
    pg.click('#ka-uebernehmen'); zu(pg, '#dlg-kontoauszug')
    pg.wait_for_function("(document.querySelector('#lg-toast')?.textContent || '').startsWith('Monatsstände übernommen')")
    k = konto_der(PU)
    check('Tagesabgleich UI: Monatsstände übernommen, keine einzige Bewegung gebucht (Liste unverändert)',
          k['bewegungen'] == bew_vor and sorted(a['stichtag'] for a in k['abstimmungen']) == [x['stichtag'] for x in KA], k['abstimmungen'])
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-tagesabgleich')
    check('Tagesabgleich UI: noch einmal – Monatsstände schon da, Übernehmen gesperrt, Tagesabgleich bleibt sichtbar',
          'Alle Monatsstände sind schon erfasst' in text(pg, '#ka-meldung') and pg.is_disabled('#ka-uebernehmen') and [kachel(n) for n in ('abstimmungenNeu', 'abstimmungenDa')] == ['0', '4'], text(pg, '#ka-vorschau'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    pg.click(f'#lg-k-liste [data-konto="{P2}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-vorschau .lg-vorschau')
    check('Tagesabgleich UI: Konto ohne WinAB-Nummer danach wieder wie gewohnt (Ergänzungs-Hinweis, „Übernehmen“, kein Tagesabgleich)',
          'Nur Ergänzung' in text(pg, '#ka-hilfe') and 'WinAB' not in text(pg, '#ka-hilfe') and text(pg, '#ka-uebernehmen') == 'Übernehmen' and pg.locator('#ka-tagesabgleich').count() == 0)
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    ctx.close()

    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12', 390, 'dark', 844)
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{PU}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx); pg.wait_for_selector('#ka-tagesabgleich')
    check('Tagesabgleich UI 390px: Hinweis, Tabelle und CSV-Knopf ohne waagerechtes Scrollen',
          pg.is_visible('#ka-hilfe') and pg.is_visible('#ka-csv') and pg.is_visible('#ka-tagesabgleich') and pg.evaluate("(() => { const d = document.querySelector('#dlg-kontoauszug'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.locator('#ka-vorschau .lg-vorschau').scroll_into_view_if_needed(); pg.evaluate("document.querySelector('#dlg-kontoauszug').scrollTop = 0")
    pg.screenshot(path=os.path.join(SH, 'leergut_tagesabgleich_390_dark.png'))
    pg.keyboard.press('Escape'); zu(pg, '#dlg-kontoauszug')
    ctx.close()

    # zwei Lademittel mit gleichem Namen: Beschriftung nicht eindeutig (danach wieder abgeschaltet)
    lm_neu = V.call('leergut_lademittel_save', {'lademittel': V.call('leergut_start')[1]['lademittel'] + [{'name': 'Europalette', 'aktiv': True}]})[1]['lademittel']
    ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12')
    pg.click('#lg-tabs [data-tab="konten"]'); pg.click(f'#lg-k-liste [data-konto="{P3}"]'); pg.wait_for_selector('[data-k-aktion="kontoauszug"]')
    pg.set_input_files('#ka-datei', xlsx)
    pg.wait_for_function("(document.querySelector('#ka-meldung')?.textContent || '').length > 0")
    check('Kontoauszug UI: Beschriftung passt zu zwei Lademitteln – „nicht eindeutig“ mit beiden Namen, nichts zu übernehmen',
          'nicht eindeutig' in text(pg, '#ka-meldung') and text(pg, '#ka-meldung').count('Europalette') >= 2 and pg.is_disabled('#ka-uebernehmen'), text(pg, '#ka-meldung'))
    ctx.close()
    V.call('leergut_lademittel_save', {'lademittel': [{**x, 'aktiv': False} if x['name'] == 'Europalette' and x['id'] != 'eu' else x for x in lm_neu]})

    # Von Hand stornierter WinAB-Beleg: bleibt storniert, wenn die nächste Datei ihn weiter enthält – die Vorschau nennt ihn
    WH = {'bericht': {'datei': 'Lademittel_Hand.csv', 'von': '2026-01-01', 'bis': '2026-10-20', 'datum': '2026-10-20', 'dateiVon': '2026-01-01', 'quelle': 'csv'},
          'kunden': [{'nr': '9100071', 'name': 'Testkunde Storno'}], 'lieferanten': [{'nr': '2950071', 'lieferscheine': 1}], 'zuordnung': {'2950071': 'neu'},
          'belege': [{'kd': '9100071', 'art': 'Lieferschein', 'beleg': '510071', 'datum': '2026-09-01', 'abgang': {'e2': 100}, 'zugang': {}},
                     {'kd': '9100071', 'art': 'Lieferschein', 'beleg': '510072', 'datum': '2026-09-08', 'abgang': {'e2': 40}, 'zugang': {}},
                     {'lf': '2950071', 'art': 'Lieferschein', 'beleg': '46071', 'datum': '2026-09-09', 'abgang': {}, 'zugang': {'e2': 15}}]}
    assert V.call('leergut_winab_import', WH)[0] == 200

    def konto_wh(feld, nr):
        s_ = V.call('leergut_start')[1]
        pid = next(p_['id'] for p_ in s_['partner'] if p_.get(feld) == nr)
        return next(k_['saldo'] for k_ in s_['konten'] if k_['id'] == pid), V.call('leergut_konto&partner=' + pid)[1]['bewegungen']

    for feld, nr, beleg in (('kundenNr', '9100071', 'Lieferschein 510071'), ('lieferantNr', '2950071', 'Lieferschein 46071')):
        b = next(x for x in konto_wh(feld, nr)[1] if x['beleg'] == beleg)
        assert V.call('leergut_bewegung_storno', {'id': b['id'], 'grund': 'sofort getauscht'})[0] == 200
    st, r = V.call('leergut_winab_import', {**WH, 'vorschau': True})
    check('WinAB: von Hand stornierte Belege (Kunde und Lieferant) kommen nicht zurück, die Vorschau nennt sie mit Grund',
          st == 200 and (r['zahlen']['neu'], r['zahlen']['gleich'], r['zahlen']['storniert']) == (0, 1, 2)
          and [(x['beleg'], x['winab'], x['grund']) for x in r['storniert']] == [('Lieferschein 510071', {'e2': 100}, 'sofort getauscht'), ('Lieferschein 46071', {'e2': -15}, 'sofort getauscht')],
          (r.get('zahlen'), r.get('storniert')))
    V.call('leergut_winab_import', WH)
    check('WinAB: nach dem Übernehmen gilt der Saldo ohne die stornierten Belege', konto_wh('kundenNr', '9100071')[0] == {'e2': 40} and not konto_wh('lieferantNr', '2950071')[0]
          and len(konto_wh('kundenNr', '9100071')[1]) == 2, konto_wh('kundenNr', '9100071'))
    anders = {**WH, 'belege': [{**WH['belege'][0], 'zugang': {'e2': 20}}] + WH['belege'][1:]}
    st, r = V.call('leergut_winab_import', {**anders, 'vorschau': True})
    check('WinAB: auch ein in WinAB geänderter Beleg bleibt storniert – beide Mengen stehen in der Vorschau', r['zahlen']['neu'] == 0
          and (r['storniert'][0]['winab'], r['storniert'][0]['gebucht']) == ({'e2': 80}, {'e2': 100}), r.get('storniert'))
    assert V.call('leergut_winab_import', {**WH, 'belege': WH['belege'][2:]})[1]['zahlen']['ausgeglichen'] == 1
    st, r = V.call('leergut_winab_import', WH)
    check('WinAB: ein vom Abgleich selbst stornierter Beleg kommt dagegen wieder, wenn er wieder in der Datei steht',
          (r['zahlen']['neu'], r['zahlen']['storniert']) == (1, 2) and konto_wh('kundenNr', '9100071')[0] == {'e2': 40}, (r.get('zahlen'), konto_wh('kundenNr', '9100071')))
    xls_h = os.path.join(tempfile.mkdtemp(), 'Lademittel_Hand.XLS')
    with open(xls_h, 'wb') as f:
        f.write(winab_xls([(9100071, 'Testkunde Storno', 1, 510071, 'Lieferschein', 1092026, 'Abgang', -80), (9100071, 'Testkunde Storno', 1, 510072, 'Lieferschein', 8092026, 'Abgang', -40)]))
    for breite, thema in ((1280, 'light'), (390, 'dark')):
        ctx, pg = anmelden('vera', 'Verwalt-Konto-56', '198.51.100.12', breite, thema)
        pg.click('#lg-tabs [data-tab="einstellungen"]'); pg.set_input_files('#lg-w-datei', xls_h)
        pg.wait_for_selector('#lg-w-storniert')
        zeile_h = text(pg, '#lg-w-storniert tbody')
        check(f'WinAB-Vorschau {breite}px: Tabelle „Von Hand storniert“ mit Konto, Beleg, Mengen und Grund', 'Testkunde Storno (9100071)' in zeile_h and 'Lieferschein 510071' in zeile_h
              and '+80' in zeile_h and '+100' in zeile_h and 'sofort getauscht' in zeile_h and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), zeile_h)
        pg.locator('#lg-w-vorschau').screenshot(path=os.path.join(SH, f'leergut_winab_storniert_{breite}.png'))
        ctx.close()
    log = json.dumps(A.call('log')[1], ensure_ascii=False)
    check('Kontoauszug: Protokoll nennt Konto und Zahlen, keine Mengen', 'Test-Spedition Excel, 5 neue Tage, 0 schon gebucht, 0 abweichend (nicht gebucht), 4 neue Abstimmungen' in log)
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)

print(f'{sum(res)}/{len(res)} passed')
