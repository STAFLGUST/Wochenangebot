"""HR · Urlaubsverwaltung (Modul hr, Oberfläche hr.intern unter /module/hr/).

Geprüft: Freigabe (produktiv seit 23.10.2026: jeder Mitarbeiter mit hr.antrag, keine Testfreigabe), Mitarbeiter = Nutzer
(jeder Mitarbeiter ist sofort in der Urlaubsverwaltung; Mitarbeiter ohne Anmeldung; HR-Angaben in der Verwaltung;
Übernahme alter Einträge ohne Mitarbeiter), Rechte (hr.antrag für alle, hr.verwalten nur Personalstelle, hr.genehmigen als eigenes
zuweisbares Recht, nie der eigene Antrag und nie eigene Abwesenheiten – auch nicht als Administrator; serverseitig – GR-103), Antrag → Genehmigung/Ablehnung/Zurückziehen, Grenzfälle (Vergangenheit,
Wochenende, Überschneidung, Urlaubssperre), Urlaubskonto mit Übertrag bis 31.03. und Verfall, 4-Tage-Woche,
Datenschutz im Kalender (Kollegen sehen nur „abwesend“, nie Art, Notiz oder offene Anträge; Protokoll ohne Art),
Excel-Export für den Steuerberater (Aufbau der bisherigen Planung, nur genehmigte Einträge), Schalter „Urlaubsanträge über
die Plattform“ (Verwaltung → Urlaub, Standard an; aus: Server lehnt Anträge ab, Formular ausgeblendet), Übernahme der bisherigen
Excel-Planung entfällt (Auftrag des Inhabers 02.11.2026: nicht mehr nötig – Importart und Aktionen fehlen, frühere Einträge
bleiben), Abwesenheiten aus der Zeiterfassung (Importvorlage, tests/fixtures/hr/Abwesenheitsbericht_Muster.xlsx: Personalnummer, Schreibweisen, vom Urlaub
abgezogene Krankheit – zählt hier nie gegen den Urlaub –, Ersetzen, veralteter Stand), Korrektur melden (Mitarbeiter → Personalstelle,
nie die eigene erledigen), Vorplanung (Inhaber 10.11.2026: mehrere Zeiträume auf einmal, Vorschau je Zeile, alle oder keiner,
höchstens einzeltageMax einzelne Urlaubstage, Vertretung genehmigt abwesend → abgelehnt), Sonderregelung Dezember (24.12./31.12.
verpflichtender Betriebsurlaub je ½ Tag für alle, kein Antrag nötig, nicht bei Krankheit, Weihnachtssperre bis 23.12., Excel),
genug Urlaubstage (Überziehen nur mit „Trotzdem absenden“ bis zur Grenze der Personalstelle, darüber abgelehnt), feste
Vertretung aus den Stammdaten und zusätzliche Vertretung (beide müssen da sein), E-Mail an die Vertretung und „Sie vertreten“,
Durchsicht 26.12.2026 (Abschnitt am Ende, eigene Mitarbeiter): freier Tag und Samstagsarbeit in Excel, Kalender und Import,
Einzeltage über den Jahreswechsel, Notizen der Personalstelle nie beim Mitarbeiter (auch früher gespeicherte), verfallender
Resturlaub und Übertrag nur einmal verplanbar (auch Gleittage), Arbeitstage „gültig ab“, Hinweis und Konflikt, wenn der Antragsteller
selbst jemanden vertritt, 409 bei fremder Änderung an Eintrag und E-Mail-Einstellungen,
Urlaubsregeln zugeklappt, Handy (echte Mobil-Simulation, Browser und Web-App), Mini-Kalender „Mein Jahr“ und die Oberflächen
(HR-Seite, Verwaltung → Mitarbeiter und Urlaub; Desktop, 390 px).
"""
import datetime as dt
import io
import json
import os
import subprocess
import sys
import zipfile

import openpyxl
from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from smtp_test import TestSmtp
from umgebung import SH, FIX, SMTP_PORT, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i else ''))


def montag(jahr, monat, woche=1):
    """Montag der n-ten vollen Woche eines Monats (ohne Feiertage im Februar/August)."""
    d = dt.date(jahr, monat, 1)
    while d.weekday() != 0: d += dt.timedelta(days=1)
    return d + dt.timedelta(weeks=woche - 1)


def iso(d): return d.isoformat()


def dokument(name):
    """Gespeichertes Dokument lesen (Dateien: ohne Schutzzeile)."""
    raw = storage_raw(name)
    if not raw:
        return {}
    if raw.startswith('<?php'):
        raw = raw.split('\n', 1)[1]
    return json.loads(raw)


Y = dt.date.today().year + 1           # Anträge nur für die Zukunft: alles im nächsten Jahr
FEB = montag(Y, 2)                      # Montag der ersten vollen Februarwoche (vor dem 31.03.: verbraucht Übertrag)
AUG = montag(Y, 8, 2)

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
for u, n, r, p, extra in (('erika', 'Erika Editor', 'editor', 'Editor-Zugang-77', {}), ('lena', 'Lena Leser', 'viewer', 'Leser-Zugang-77', {}),
                          ('paul', 'Paul Personal', 'viewer', 'Personal-Zugang-77', {'grant': ['hr.verwalten', 'hr.genehmigen']}), ('otto', 'Otto Ohne', 'editor', 'Ohne-Zugang-77', {})):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
st, r_ = A.call('user_save', {'id': '', 'vorname': 'Andre', 'nachname': 'Vierzig', 'role': 'editor', 'active': True, 'zugang': False})
check('Mitarbeiter ohne Anmeldung: ohne Passwort angelegt, deaktiviert, Rolle Leser', st == 200 and r_['user']['zugang'] is False and r_['user']['active'] is False
      and r_['user']['role'] == 'viewer' and r_['user']['username'] == 'andre-vierzig', r_)
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
check('… kann sich nicht anmelden', Client('198.51.100.30').call('login', {'username': 'andre-vierzig', 'password': 'Urlaub-Konto-4711'})[0] in (401, 403))
st, r_ = A.call('user_save', {'id': ids['andre-vierzig'], 'vorname': 'Andre', 'nachname': 'Vierzig', 'role': 'viewer', 'active': True, 'zugang': True})
check('Anmeldung einrichten nur mit Passwort (422)', st == 422 and 'Passwort' in r_.get('error', ''), r_)
check('eigenen Zugang nicht auf „ohne Anmeldung“ (422)', A.call('user_save', {'id': ids['admin'], 'name': 'Administrator', 'role': 'admin', 'active': True, 'zugang': False})[0] == 422)
E = Client('198.51.100.3'); E.call('login', {'username': 'erika', 'password': 'Editor-Zugang-77'})
L = Client('198.51.100.4'); L.call('login', {'username': 'lena', 'password': 'Leser-Zugang-77'})
P = Client('198.51.100.5'); P.call('login', {'username': 'paul', 'password': 'Personal-Zugang-77'})
O = Client('198.51.100.6'); O.call('login', {'username': 'otto', 'password': 'Ohne-Zugang-77'})
N = Client('198.51.100.7')

# ── Freigabe ──
# Produktiv seit der Freigabe des Inhabers (23.10.2026): kein Testbetrieb, keine Tester – jeder Mitarbeiter mit hr.antrag
mod = {m['id']: m for m in A.call('module_status')[1]['module']}['hr']
check('Register: HR fertig und produktiv, Adresse hr.dashboard-stafl.de/module/hr/', (lambda o: o['entwicklung'] == 'fertig' and o['freigabe'] == 'produktiv'
      and o['zugang'] and o['adresse'] == 'https://hr.dashboard-stafl.de/module/hr/')(mod['oberflaechen'][0]), mod)
check('Kachel verfügbar', mod['kachel']['status'] == 'verfuegbar' and mod['kachel']['zugang'] is True, mod['kachel'])
st, r = A.call('modul_freigabe_save', {'bereich': 'hr.intern', 'freigabe': 'test', 'grund': 'Test'})
check('Produktivbereich: keine Testfreigabe über die Modulverwaltung (nur über ein Release)', st == 422, (st, r))
st, r = O.call('hr_start')
check('jeder Mitarbeiter mit hr.antrag: Start ok (otto, nie als Tester eingetragen)', st == 200 and r.get('ok'), (st, r))
check('Administrator und Personalstelle: Start ok', A.call('hr_start')[0] == 200 and P.call('hr_start')[0] == 200)
check('ohne Anmeldung: 401', N.call('hr_start')[0] == 401 and N.call('hr_verwaltung')[0] == 401 and N.call('mitarbeiter_hr')[0] == 401)

# ── Rechte ──
check('Mitarbeiter ohne Personalrecht: hr_verwaltung 403', L.call('hr_verwaltung')[0] == 403 and E.call('hr_verwaltung')[0] == 403 and L.call('mitarbeiter_hr')[0] == 403)
for a, b in (('hr_entscheiden', {'id': 'x', 'entscheidung': 'genehmigt'}), ('hr_eintrag_save', {'person': 'x', 'art': 'K', 'von': iso(FEB), 'bis': iso(FEB)}),
             ('mitarbeiter_hr_save', {'nutzer': 'x', 'rev': 0}), ('hr_export', {'jahr': Y, 'monate': [2]}), ('hr_einstellungen_save', {'sperren': []}),
             ('hr_personal_uebernehmen', {})):
    check(f'{a}: ohne Personalrecht 403', L.call(a, b)[0] == 403)
check('hr_offen: ohne „Urlaub genehmigen“ 403', L.call('hr_offen')[0] == 403 and E.call('hr_offen')[0] == 403 and N.call('hr_offen')[0] == 401)
check('hr_start: Rechte-Hinweise für die Oberfläche', E.call('hr_start')[1]['genehmigen'] is False and P.call('hr_start')[1]['genehmigen'] is True)
kat = {x['key']: x for x in A.call('rechte')[1]['catalog']}
check('Recht „Urlaub genehmigen“ im Katalog: zuweisbar, keine Standardrollen, setzt hr.antrag voraus', kat['hr.genehmigen']['default'] == [] and kat['hr.genehmigen']['requires'] == ['hr.antrag']
      and kat['hr.genehmigen']['group'] == 'HR' and 'hr.verwalten' in kat, kat.get('hr.genehmigen'))

# ── Mitarbeiter = Nutzer ──
st, r = E.call('hr_start')
check('jeder Mitarbeiter ist sofort in der Urlaubsverwaltung (ohne Zuordnung)', st == 200 and r['ich'] and r['ich']['id'] == ids['erika'] and r['konto']['anspruch'] == 0, r.get('ich'))
v = P.call('mitarbeiter_hr')[1]
pv = {p_['nutzer']: p_ for p_ in v['personen'] if p_['nutzer']}
check('Verwaltung: alle Mitarbeiter mit HR-Angaben (Standard: Mo–Fr, im Urlaubsplan)', set(ids.values()) <= set(pv) and pv[ids['otto']]['arbeitstage'] == [1, 2, 3, 4, 5]
      and pv[ids['otto']]['aktiv'] is True and pv[ids['andre-vierzig']]['zugang'] is False, sorted(pv))
rev = v['rev']


def hr(uid, **werte):
    global rev
    # eigene Urlaubsangaben ändert eine andere Person der Personalstelle (Vier-Augen-Prinzip) – für Paul der Administrator
    st, r = (A if uid == ids['paul'] else P).call('mitarbeiter_hr_save', {'nutzer': uid, 'rev': rev, **werte})
    assert st == 200, r
    rev = r['rev']
    return r['person']['id']


PE = hr(ids['erika'], abteilung='Verwaltung', pos=1, jahr=Y, anspruch=30, uebertrag=5)
PL = hr(ids['lena'], abteilung='Verwaltung', pos=2, jahr=2025, anspruch=30, uebertrag=4)
PA = hr(ids['andre-vierzig'], abteilung='Lager', pos=3, arbeitstage=[1, 2, 3, 4], jahr=Y, anspruch=24)
check('Person = Mitarbeiter-Kennung', (PE, PL, PA) == (ids['erika'], ids['lena'], ids['andre-vierzig']))
check('veralteter Stand: 409', P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': rev - 1, 'pos': 1})[0] == 409)
check('ungültiger Anspruch (Viertel-Tage): 422', P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': rev, 'jahr': Y, 'anspruch': 10.25})[0] == 422)
check('ohne Arbeitstage: 422', P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': rev, 'arbeitstage': []})[0] == 422)
check('unbekannter Mitarbeiter: 404', P.call('mitarbeiter_hr_save', {'nutzer': 'u-gibt-es-nicht', 'rev': rev})[0] == 404)
hr(ids['otto'], aktiv=False)
check('nicht im Urlaubsplan: kein eigenes Konto, Antrag 409', O.call('hr_start')[1]['ich'] is None and O.call('hr_antrag', {'von': iso(AUG), 'bis': iso(AUG)})[0] == 409)
check('… und nicht im Kalender', ids['otto'] not in [p_['id'] for p_ in P.call(f'hr_monat&jahr={Y}&monat=2')[1]['personen']])
hr(ids['admin'], aktiv=False); hr(ids['paul'], aktiv=False)
check('Namen kommen aus dem Mitarbeiter (Verwaltung → Mitarbeiter)', {p_['id']: p_['name'] for p_ in P.call('hr_verwaltung')[1]['personen']}[PA] == 'Andre Vierzig')

# ── Jahresplanung (Inhaber 03.11.2026): Standard der Einstellungen; Vertretung bei Urlaubsanträgen Pflicht – für die
#    Antragstests bis zum Abschnitt „Jahresplanung“ unten ausgeschaltet (dort und in der Oberfläche geprüft) ──
v_ = P.call('mitarbeiter_hr')[1]
PLAN_STD = v_['planung']
check('Jahresplanung: Standard Beginn 01.10., Stichtag 31.01. im geplanten Jahr, höchstens 5 Urlaubstage unverplant (Inhaber 11.11.2026), Vertretung Pflicht, höchstens 4 einzelne Urlaubstage',
      PLAN_STD == {'start': '10-01', 'stichtag': '01-31', 'unverplantMax': 5, 'vertretungPflicht': True, 'einzeltageMax': 4}, PLAN_STD)
st, r = E.call('hr_antrag', {'von': iso(FEB), 'bis': iso(FEB)})
check('… Urlaubsantrag ohne Vertretung: 422 mit Hinweis', st == 422 and 'Vertretung' in r.get('error', ''), (st, r))
check('Standard (Inhaber 10.11.2026): Sonderregelung Dezember an (verpflichtend), Resturlaub höchstens 4 Tage überziehen',
      v_['schliesstage'] is True and v_['ueberziehenMax'] == 4, (v_.get('schliesstage'), v_.get('ueberziehenMax')))
# Ältere Abschnitte (vor dem 10.11.2026) rechnen ohne Betriebsurlaub 24./31.12. und ohne Überziehungsgrenze; beides prüfen
# eigene Abschnitte weiter unten („Betriebsurlaub“, „Genug Urlaubstage“). Bis dahin bestätigen Anträge das Überziehen selbst.
assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'planung': {**PLAN_STD, 'vertretungPflicht': False},
                                        'schliesstage': False, 'ueberziehenMax': 30})[0] == 200
UE_AUTO = [True]
_call_ = Client.call


def _call_mit_bestaetigung(self, action, data=None, raw=False):
    if UE_AUTO[0] and action in ('hr_antrag', 'hr_vorplanung') and isinstance(data, dict) and 'ueberziehen' not in data:
        data = {**data, 'ueberziehen': True}
    return _call_(self, action, data, raw)


Client.call = _call_mit_bestaetigung

# ── Konto und Antrag ──
st, r = E.call('hr_start&jahr=' + str(Y))
k = r['konto']
check('Konto: Anspruch 30 + Übertrag 5 = 35 Resturlaub', st == 200 and k['anspruch'] == 30 and k['uebertrag'] == 5 and k['rest'] == 35, k)
st, r = E.call('hr_antrag', {'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=2)), 'notiz': 'Skiurlaub', 'vertretung': PL})
check('Antrag gestellt (3 Arbeitstage, beantragt)', st == 200 and r['eintrag']['status'] == 'beantragt' and r['eintrag']['tage'] == 3 and r['konto']['beantragt'] == 3, r)
ANTRAG1 = r['eintrag']['id']
check('Überschneidung: 409', E.call('hr_antrag', {'von': iso(FEB + dt.timedelta(days=2)), 'bis': iso(FEB + dt.timedelta(days=4))})[0] == 409)
gestern = dt.date.today() - dt.timedelta(days=1)
check('Vergangenheit: 422', E.call('hr_antrag', {'von': iso(gestern), 'bis': iso(gestern)})[0] == 422)
samstag = FEB + dt.timedelta(days=5)
check('nur Wochenende: 422 mit Hinweis', (lambda s: s[0] == 422 and 'Arbeitstage' in s[1]['error'])(E.call('hr_antrag', {'von': iso(samstag), 'bis': iso(samstag + dt.timedelta(days=1))})))
check('Ende vor Beginn: 422', E.call('hr_antrag', {'von': iso(AUG), 'bis': iso(AUG - dt.timedelta(days=1))})[0] == 422)
check('ungültige Vertretung: 422', E.call('hr_antrag', {'von': iso(AUG), 'bis': iso(AUG), 'vertretung': PE})[0] == 422)

# Urlaubssperre
st, r = P.call('hr_einstellungen_save', {'sperren': [{'von': f'{Y}-12-14', 'bis': f'{Y}-12-31', 'text': 'Weihnachtsgeschäft'}], 'ferien': [{'von': iso(AUG), 'bis': iso(AUG + dt.timedelta(days=11)), 'text': 'Sommerferien'}]})
check('Urlaubssperre und Ferien gespeichert', st == 200 and len(r['sperren']) == 1, r)
st, r = E.call('hr_antrag', {'von': f'{Y}-12-15', 'bis': f'{Y}-12-16'})
check('Antrag in der Urlaubssperre: 422 mit Bezeichnung', st == 422 and 'Weihnachtsgeschäft' in r['error'], r)
check('Sperre: Ende vor Beginn abgelehnt', P.call('hr_einstellungen_save', {'sperren': [{'von': f'{Y}-12-14', 'bis': f'{Y}-12-01'}]})[0] == 422)

# ── Sperren aus den Urlaubsregeln und Text der Urlaubsregeln (Inhaber 03.11.2026) ──
def ostern(j):
    a, b, c = j % 19, j // 100, j % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m_ = (a + 11 * h + 22 * l_) // 451
    return dt.date(j, (h + l_ - 7 * m_ + 114) // 31, (h + l_ - 7 * m_ + 114) % 31 + 1)
def regel_sperren(j, schliess=False):   # Weihnachtsgeschäft ab 30.11. bis 24.12.; mit Sonderregelung Dezember (ab 2026) bis 23.12. – hier aus (oben)
    kf = ostern(j) - dt.timedelta(days=2)
    return [('Ostergeschäft', iso(kf - dt.timedelta(days=14)), iso(kf - dt.timedelta(days=1))),
            ('Weihnachtsgeschäft', f'{j}-11-30', f'{j}-12-23' if j >= 2026 and schliess else f'{j}-12-24')]
KF = ostern(Y) - dt.timedelta(days=2)
v = P.call('mitarbeiter_hr')[1]
J0 = dt.date.today().year
check('Standard: Sperren aus den Urlaubsregeln an; Vorschau dieses und nächstes Jahr (Karfreitag − 14 bis Gründonnerstag, 30.11. bis 24.12. – ohne Sonderregelung; Inhaber 11.11.2026)',
      v['regelSperren'] is True and [(z['text'], z['von'], z['bis']) for z in v['sperrenAuto']] == regel_sperren(J0) + regel_sperren(J0 + 1)
      and all(z['auto'] for z in v['sperrenAuto']) and len(v['sperren']) == 1, v.get('sperrenAuto'))
sp = E.call(f'hr_start&jahr={Y}')[1]['sperren']
check('… gelten wie eingetragene Sperren (Start: eigene und automatische)', [(z['text'], z['von'], z['bis']) for z in sp if z.get('auto') and z['von'][:4] == str(Y)] == regel_sperren(Y)
      and any(z['text'] == 'Weihnachtsgeschäft' and not z.get('auto') for z in sp), sp)
st, r = E.call('hr_antrag', {'von': iso(KF - dt.timedelta(days=11)), 'bis': iso(KF - dt.timedelta(days=10))})
check('Antrag im Ostergeschäft: 422 mit Bezeichnung', st == 422 and 'Ostergeschäft' in r.get('error', ''), (st, r))
tage_m = {t['datum']: t['sperre'] for t in P.call(f'hr_monat&jahr={Y}&monat={KF.month}')[1]['tage']}
check('… Kalender markiert die Tage', tage_m.get(iso(KF - dt.timedelta(days=1))) is True and tage_m.get(iso(KF + dt.timedelta(days=4)), False) is False)
base = {'sperren': v['sperren'], 'ferien': v['ferien']}
check('Schalter nur ja/nein: 422', P.call('hr_einstellungen_save', {**base, 'regelSperren': 'nein'})[0] == 422)
st, r = P.call('hr_einstellungen_save', {**base, 'regelSperren': False})
check('ausgeschaltet: keine automatischen Sperren mehr, eigene bleiben', st == 200 and r['regelSperren'] is False and len(r['sperren']) == 1
      and not any(z.get('auto') for z in E.call(f'hr_start&jahr={Y}')[1]['sperren']), r)
st, r = E.call('hr_antrag', {'von': iso(KF - dt.timedelta(days=11)), 'bis': iso(KF - dt.timedelta(days=10))})
check('… Antrag im Ostergeschäft dann möglich', st == 200, (st, r))
if st == 200: E.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})
check('… Speichern ohne Angabe lässt den Schalter', P.call('hr_einstellungen_save', base)[0] == 200 and P.call('mitarbeiter_hr')[1]['regelSperren'] is False)
check('… wieder eingeschaltet', P.call('hr_einstellungen_save', {**base, 'regelSperren': True})[1]['regelSperren'] is True)
d0 = E.call('hr_start')[1]
check('Urlaubsregeln: Vorlage wie „Urlaubsregeln kompakt“ (Inhaber 11.11.2026) und Urlaubsdauer – 9 Punkte, Vorplanung bis 31.01. mit höchstens 5 unverplanten Tagen, Einzeltage, 15 Arbeitstage am Stück, Sperre 30.11.–24.12., Sonderregelung Dezember',
      d0['regeln'].startswith('1. Urlaubsanspruch')
      and d0['regeln'].count('\n\n') == 8 and 'bis zum 31.01.' in d0['regeln'] and 'Höchstens 5 Urlaubstage dürfen unverplant bleiben' in d0['regeln']
      and 'plant die Personalstelle Ihren Urlaub' in d0['regeln'] and 'höchstens 4 einzelne Urlaubstage' in d0['regeln'] and '90 %' not in d0['regeln']
      and '(30.11.–24.12.)' in d0['regeln'] and '2 Wochen vor Ostern' in d0['regeln'] and '9. Sonderregelung Dezember' in d0['regeln'] and '1 Urlaubstag angerechnet' in d0['regeln']
      and '5. Urlaubsdauer\nAm Stück höchstens 15 Arbeitstage Urlaub' in d0['regeln'] and 'ab Montag 15 Tage wären 16' in d0['regeln'] and 'während Ihres ganzen Urlaubs anwesend' in d0['regeln']
      and 'ein Antrag ist nicht nötig' in d0['regeln'] and v['regelnStandard'] == d0['regeln']
      and len(d0['regeln']) < 1400 and all(len(a.split('\n', 1)[1]) <= 220 for a in d0['regeln'].split('\n\n')), d0['regeln'])
# Vorlage vom 11.11.2026 (acht Punkte wie die Mail, ohne Urlaubsdauer) – unverändert gespeichert, zeigt sie die aktuelle Vorlage
REGELN_1111 = '1. Urlaubsanspruch\nWie viele Urlaubstage Sie haben, steht in Ihrem Arbeitsvertrag.\n\n2. Planung\nUrlaub ist grundsätzlich im laufenden Kalenderjahr zu nehmen.\n\n3. Vorplanung\nPlanen Sie Ihren Jahresurlaub bis zum 31.01. vor (Schalter „Vorplanung“ bei „Urlaub beantragen“). Höchstens 5 Urlaubstage dürfen unverplant bleiben. Liegt keine Planung vor, plant die Personalstelle Ihren Urlaub.\n\n4. Einzelne Urlaubstage\nIn der Vorplanung höchstens 4 einzelne Urlaubstage. Den übrigen Urlaub planen Sie bitte zusammenhängend.\n\n5. Urlaubssperre\nGrundsätzlich kein Urlaub im Ostergeschäft (2 Wochen vor Ostern) und im Weihnachtsgeschäft (30.11.–24.12.).\n\n6. Resturlaub\nResturlaub ist grundsätzlich bis zum 31.03. des Folgejahres zu nehmen, sonst verfällt er.\n\n7. Vertretung\nStimmen Sie Ihren Urlaub mit Ihrer Urlaubsvertretung ab. Sie muss während Ihres ganzen Urlaubs anwesend sein – Überschneidungen sind nicht erlaubt.\n\n8. Sonderregelung Dezember\nAm 24.12. und 31.12. bleibt der Betrieb geschlossen. Für beide Tage zusammen wird 1 Urlaubstag angerechnet – automatisch, ein Antrag ist nicht nötig.'
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_1111})
check('Vorlage vom 11.11.2026 (ohne Urlaubsdauer) unverändert gespeichert: alle sehen die neue Vorlage', st == 200 and r['regeln'] == d0['regeln'] and E.call('hr_start')[1]['regeln'] == d0['regeln'], (st, r.get('regeln', '')[:60]))
# Vorlage vom 10.11.2026 (Vorplanung mit 90 %) – unverändert gespeichert, zeigt sie die aktuelle Vorlage
REGELN_1011 = ('1. Urlaubsanspruch\nWie viele Urlaubstage Sie haben, steht in Ihrem Arbeitsvertrag.\n\n2. Vorplanung\n'
               'Bitte planen Sie bis zum 31.12. mindestens 90 % Ihres Urlaubs für das nächste Jahr vor (Schalter „Vorplanung“ bei „Urlaub beantragen“) – so können alle fair planen.\n\n'
               '3. Einzelne Urlaubstage\nIn der Vorplanung höchstens 4 einzelne Urlaubstage. Den übrigen Urlaub planen Sie bitte möglichst zusammenhängend.\n\n'
               '4. Urlaubsdauer\nAm Stück sind bis zu 15 Arbeitstage Urlaub möglich (gesetzlich zugesichert: 10).\n\n5. Urlaubssperre\n'
               'Kein Urlaub im Ostergeschäft (zwei Wochen vor den Osterfeiertagen) und im Weihnachtsgeschäft (letzte Novemberwoche bis 23.12.).\n\n'
               '6. Sonderregelung Dezember\nAm 24.12. und 31.12. bleibt der Betrieb geschlossen. Dafür wird jedem automatisch 1 Urlaubstag angerechnet (je ½ Tag) – ein Antrag ist nicht nötig.\n\n'
               '7. Resturlaub\nUrlaub muss im laufenden Jahr genommen werden. Ging das wegen Urlaubssperre, viel Arbeit oder Krankheit nicht, haben Sie bis zum 31.03. des Folgejahres Zeit – danach verfällt der Rest in der Regel (§ 7 Abs. 3 BUrlG).\n\n'
               '8. Vertretung\nIhr Urlaub darf sich nicht mit dem Ihrer Vertretung überschneiden. Wer Sie vertritt, steht im Vertretungsplan.')
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_1011})
check('Vorlage vom 10.11.2026 (90 %) unverändert gespeichert: alle sehen die neue Vorlage', st == 200 and r['regeln'] == d0['regeln'] and E.call('hr_start')[1]['regeln'] == d0['regeln'], (st, r.get('regeln', '')[:60]))
# kompakte Vorlage vom 03.11.2026 (ohne Vorplanung) – unverändert gespeichert, zeigt sie die aktuelle Vorlage
REGELN_0311 = ('1. Urlaubsanspruch\nWie viele Urlaubstage Sie haben, steht in Ihrem Arbeitsvertrag.\n\n2. Planung\n'
               'Bitte reichen Sie Ihre Urlaubsplanung für das ganze Jahr bis zum 31.03. ein – so können alle fair planen.\n\n3. Urlaubsdauer\n'
               'Am Stück sind bis zu 15 Arbeitstage Urlaub möglich (gesetzlich zugesichert: 10).\n\n4. Urlaubssperre\n'
               'Kein Urlaub im Ostergeschäft (zwei Wochen vor den Osterfeiertagen) und im Weihnachtsgeschäft (letzte Novemberwoche bis 24.12.).\n\n5. Resturlaub\n'
               'Urlaub muss im laufenden Jahr genommen werden. Ging das wegen Urlaubssperre, viel Arbeit oder Krankheit nicht, haben Sie bis zum 31.03. des Folgejahres Zeit – danach verfällt der Rest in der Regel (§ 7 Abs. 3 BUrlG).\n\n'
               '6. Vertretung\nIhr Urlaub darf sich nicht mit dem Ihrer Vertretung überschneiden. Wer Sie vertritt, steht im Vertretungsplan.')
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_0311})
check('Vorlage vom 03.11.2026 unverändert gespeichert: alle sehen die neue Vorlage', st == 200 and r['regeln'] == d0['regeln'] and E.call('hr_start')[1]['regeln'] == d0['regeln'], (st, r.get('regeln', '')[:60]))
# frühere (ausführliche) Vorlage bis 03.11.2026 – unverändert gespeichert, zeigt sie die aktuelle Vorlage
REGELN_FRUEHER = ('1. Urlaubsanspruch\n'
              'Der Urlaubsanspruch jedes Arbeitnehmers ist individuell über den Arbeitsvertrag geregelt.\n'
              '\n'
              '2. Planung\n'
              'Gemäß § 7 Abs. 3 Satz 1 BUrlG muss der Urlaub im Kalenderjahr vollständig genommen werden. Um eine Planung sinnvoll und für alle Beteiligten gerecht zu gestalten, sollte die jeweilige individuelle Jahresurlaubsplanung bis zum 31.03. eines jeden Kalenderjahres vom Arbeitnehmer eingereicht werden.\n'
              '\n'
              '3. Urlaubsdauer\n'
              'Das BUrlG gesteht dem Arbeitnehmer das Anrecht auf Urlaub an 10 aufeinander folgenden Arbeitstagen zu. Die innerbetriebliche Regelung gewährt den Arbeitnehmern aktuell einen Urlaub an 15 aufeinander folgenden Arbeitstagen.\n'
              '\n'
              '4. Urlaubssperre\n'
              'Aus betrieblichen Gründen wird zu folgenden Zeiten kein Urlaub gewährt:\n'
              'Ostergeschäft: Zwei Wochen vor den Osterfeiertagen eines jeden Kalenderjahres.\n'
              'Weihnachtsgeschäft: Ab der letzten Novemberwoche bis einschließlich dem 24.12. eines jeden Kalenderjahres.\n'
              '\n'
              '5. Resturlaub\n'
              'Gemäß § 7 Abs. 3 Satz 1 BUrlG muss der Urlaub im Kalenderjahr vollständig genommen werden. Konnte der Arbeitnehmer seinen Resturlaub wegen Urlaubssperre, Übermaß an Arbeit oder wegen Krankheit nicht nehmen, so muss der Resturlaub gemäß § 7 Abs. 3 Satz 3 BUrlG in den ersten drei Monaten des folgenden Kalenderjahres, d. h. bis zum 31. März, genommen werden. Andernfalls verfällt er grundsätzlich.\n'
              '\n'
              '6. Urlaubsvertretung\n'
              'Der Urlaub muss so geplant werden, dass es keine Überschneidung mit dem jeweiligen Vertreter (Vollvertretung) gibt. Die Urlaubsvertretung ist im Vertretungsplan festgelegt.')
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_FRUEHER})
check('frühere Vorlage unverändert gespeichert: Mitarbeiter und Personalstelle sehen die kompakte Vorlage', st == 200 and r['regeln'] == d0['regeln']
      and E.call('hr_start')[1]['regeln'] == d0['regeln'] and P.call('mitarbeiter_hr')[1]['regeln'] == d0['regeln'], (st, r.get('regeln', '')[:60]))
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_FRUEHER.replace('\n', '\r\n') + '\n'})
check('… auch mit Windows-Zeilenenden und Leerzeile am Ende', st == 200 and E.call('hr_start')[1]['regeln'] == d0['regeln'])
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': REGELN_FRUEHER + '\n\n7. Hausregel\nBitte früh absprechen.'})
check('… geänderte frühere Vorlage bleibt der eigene Text der Personalstelle', st == 200 and E.call('hr_start')[1]['regeln'].endswith('7. Hausregel\nBitte früh absprechen.')
      and E.call('hr_start')[1]['regeln'].startswith('1. Urlaubsanspruch\nDer Urlaubsanspruch jedes Arbeitnehmers'))
st, r = P.call('hr_einstellungen_save', {**base, 'regeln': 'Unsere Regeln\r\n\n1. Planung\nBitte früh planen.\x07\ufeff'})
check('eigener Text gespeichert (ohne Steuerzeichen) und für Mitarbeiter sichtbar', st == 200 and r['regeln'] == 'Unsere Regeln\n\n1. Planung\nBitte früh planen.'
      and E.call('hr_start')[1]['regeln'] == r['regeln'], r.get('regeln'))
check('… zu lang oder kein Text: 422; ohne Personalrecht 403', P.call('hr_einstellungen_save', {**base, 'regeln': 'x' * 6001})[0] == 422
      and P.call('hr_einstellungen_save', {**base, 'regeln': 5})[0] == 422 and L.call('hr_einstellungen_save', {**base, 'regeln': 'x'})[0] == 403)
check('… Speichern ohne Text lässt ihn unverändert', P.call('hr_einstellungen_save', base)[0] == 200 and E.call('hr_start')[1]['regeln'] == 'Unsere Regeln\n\n1. Planung\nBitte früh planen.')
check('… leer = keine Regeln', P.call('hr_einstellungen_save', {**base, 'regeln': ''})[0] == 200 and E.call('hr_start')[1]['regeln'] == '')
check('… Vorlage wieder eingesetzt', P.call('hr_einstellungen_save', {**base, 'regeln': v['regelnStandard']})[0] == 200 and E.call('hr_start')[1]['regeln'] == d0['regeln'])
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Schalter und Regeltext', 'Sperren aus den Urlaubsregeln ausgeschaltet' in log_ and 'Sperren aus den Urlaubsregeln eingeschaltet' in log_ and 'HR: Urlaubsregeln geändert' in log_)

# Krank für Lena (Personalstelle) – Gesundheitsdatum
st, r = P.call('hr_eintrag_save', {'person': PL, 'art': 'K', 'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=1)), 'notiz': 'Arztbesuch-Notiz'})
check('Krank eingetragen (genehmigt)', st == 200 and r['eintrag']['status'] == 'genehmigt' and r['eintrag']['tage'] == 2, r)
KRANK = r['eintrag']['id']
check('Überschneidung bei der Personalstelle: 409', P.call('hr_eintrag_save', {'person': PL, 'art': 'U', 'von': iso(FEB + dt.timedelta(days=1)), 'bis': iso(FEB + dt.timedelta(days=1))})[0] == 409)
check('unbekannte Art: 422', P.call('hr_eintrag_save', {'person': PL, 'art': 'Z', 'von': iso(AUG), 'bis': iso(AUG)})[0] == 422)

# ── Datenschutz im Kalender ──
st, r, raw = E.call(f'hr_monat&jahr={Y}&monat=2', raw=True)
zeilen = {p['id']: p['tage'] for p in r['personen']}
tag = str(FEB.day)
check('Kollege sieht bei Lena nur „abwesend“', st == 200 and zeilen[PL].get(tag) == 'A' and r['voll'] is False, zeilen[PL])
check('… nie Art oder Notiz', '"K"' not in raw and 'Arzt' not in raw and 'Krank' not in raw, raw[:300])
check('eigene Zeile: beantragt mit „U?“', zeilen[PE].get(tag) == 'U?', zeilen[PE])
st, r, raw = L.call(f'hr_monat&jahr={Y}&monat=2', raw=True)
zl = {p['id']: p['tage'] for p in r['personen']}
check('offener Antrag eines Kollegen ist unsichtbar', tag not in zl[PE] and 'Skiurlaub' not in raw, zl[PE])
check('eigene Krankheit sieht Lena selbst', zl[PL].get(tag) == 'K', zl[PL])
st, r = P.call(f'hr_monat&jahr={Y}&monat=2')
zp = {p['id']: p['tage'] for p in r['personen']}
check('Personalstelle sieht Art und offene Anträge', r['voll'] is True and zp[PL].get(tag) == 'K' and zp[PE].get(tag) == 'U?', (zp[PL], zp[PE]))

# ── Anträge entscheiden ──
st, r = P.call('hr_verwaltung&jahr=' + str(Y))
offen = {a['id']: a for a in r['offen']}
a = offen.get(ANTRAG1, {})
check('offener Antrag mit Konto, Vertretung und gleichzeitig Abwesenden', a.get('tage') == 3 and a.get('vertretungName') == 'Lena Leser'
      and any('Lena Leser' in x for x in a.get('kollegen', [])) and a.get('notiz') == 'Skiurlaub', a)
# „Gleichzeitig weg“ nach derselben Regel wie die Jahresplanung (HR4): keine freien Tage, keine Mitarbeiter außerhalb des Urlaubsplans,
# ohne Abteilung keine gemeinsame Abteilung
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['andre-vierzig'], abteilung='Verwaltung'); PP = hr(ids['paul'], abteilung=''); PO = hr(ids['otto'], abteilung='')
ab_ = dokument('hr-abwesenheiten')
ab_['eintraege'] += [{'id': 'hr4-x', 'person': PL, 'art': 'X', 'von': iso(FEB + dt.timedelta(days=2)), 'bis': iso(FEB + dt.timedelta(days=2)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'},
                     {'id': 'hr4-a', 'person': PA, 'art': 'U', 'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=2)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'},
                     {'id': 'hr4-o', 'person': PO, 'art': 'U', 'von': iso(FEB), 'bis': iso(FEB), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'},
                     {'id': 'hr4-p', 'person': PP, 'art': 'U', 'von': iso(FEB), 'bis': iso(FEB), 'status': 'beantragt', 'notiz': '', 'quelle': 'antrag'}]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
hr(ids['andre-vierzig'], aktiv=False)
of_ = {a_['id']: a_ for a_ in P.call('hr_verwaltung&jahr=' + str(Y))[1]['offen']}
check('Gleichzeitig weg wie in der Jahresplanung: ohne freie Tage, ohne Inaktive, leere Abteilung ist keine gemeinsame',
      not any((FEB + dt.timedelta(days=2)).strftime('%d.%m.%Y') in x for x in of_[ANTRAG1]['kollegen']) and not any('Andre' in x for x in of_[ANTRAG1]['kollegen'])
      and any('Lena Leser' in x for x in of_[ANTRAG1]['kollegen']) and of_['hr4-p']['kollegen'] == [], (of_[ANTRAG1]['kollegen'], of_['hr4-p']['kollegen']))
ab_ = dokument('hr-abwesenheiten')
ab_['eintraege'] = [e_ for e_ in ab_['eintraege'] if not e_['id'].startswith('hr4-')]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['andre-vierzig'], abteilung='Lager', aktiv=True)
check('Ablehnen ohne Grund: 422', P.call('hr_entscheiden', {'id': ANTRAG1, 'entscheidung': 'abgelehnt'})[0] == 422)
check('Genehmigen', P.call('hr_entscheiden', {'id': ANTRAG1, 'entscheidung': 'genehmigt'})[0] == 200)
check('zweimal entscheiden: 409', P.call('hr_entscheiden', {'id': ANTRAG1, 'entscheidung': 'abgelehnt', 'grund': 'x'})[0] == 409)
k = E.call('hr_start&jahr=' + str(Y))[1]['konto']
check('Konto nach Genehmigung: geplant 3, Rest 32', k['geplant'] == 3 and k['rest'] == 32 and k['beantragt'] == 0, k)
check('Übertrag: 2 Tage verfallen nach dem 31.03., falls nicht genommen', k['verfaellt'] == 2 and k['frist'] == f'{Y}-03-31', k)

# Ablehnung mit Grund
st, r = E.call('hr_antrag', {'von': iso(AUG), 'bis': iso(AUG + dt.timedelta(days=4))})
A2 = r['eintrag']['id']
check('Ablehnen mit Grund', P.call('hr_entscheiden', {'id': A2, 'entscheidung': 'abgelehnt', 'grund': 'Inventur'})[0] == 200)
e = {x['id']: x for x in E.call('hr_start&jahr=' + str(Y))[1]['eintraege']}[A2]
check('Mitarbeiter sieht Ablehnung mit Grund', e['status'] == 'abgelehnt' and e['entscheidung']['grund'] == 'Inventur', e)

# Zurückziehen
st, r = E.call('hr_antrag', {'von': iso(AUG + dt.timedelta(days=7)), 'bis': iso(AUG + dt.timedelta(days=8))})
A3 = r['eintrag']['id']
check('fremden Antrag zurückziehen: 404', L.call('hr_antrag_zurueckziehen', {'id': A3})[0] == 404)
check('eigenen Antrag zurückziehen', E.call('hr_antrag_zurueckziehen', {'id': A3})[0] == 200)
check('zweimal zurückziehen: 409', E.call('hr_antrag_zurueckziehen', {'id': A3})[0] == 409)
check('genehmigten künftigen Urlaub zurückziehen', E.call('hr_antrag_zurueckziehen', {'id': ANTRAG1})[0] == 200)
k = E.call('hr_start&jahr=' + str(Y))[1]['konto']
check('… Konto wieder 35', k['rest'] == 35 and k['geplant'] == 0, k)
st, r = E.call('hr_antrag', {'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=2))})
P.call('hr_entscheiden', {'id': r['eintrag']['id'], 'entscheidung': 'genehmigt'})
OFFEN = E.call('hr_antrag', {'von': iso(montag(Y, 2, 3)), 'bis': iso(montag(Y, 2, 3) + dt.timedelta(days=1))})[1]['eintrag']['id']

# ── Urlaub genehmigen: eigenes, zuweisbares Recht (Inhaber 25.10.2026); nie der eigene Antrag, nie eigene Abwesenheiten ──
OKT = montag(Y, 10, 2)
for u, n, extra in (('gina', 'Gina Genehmigt', ['hr.genehmigen']), ('vera', 'Vera Verwalten', ['hr.verwalten'])):
    assert A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Genehmigen-Zugang-77', 'mustChange': False, 'grant': extra})[0] == 200
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
G = Client('198.51.100.8'); G.call('login', {'username': 'gina', 'password': 'Genehmigen-Zugang-77'})
V = Client('198.51.100.9'); V.call('login', {'username': 'vera', 'password': 'Genehmigen-Zugang-77'})
st, r = G.call('hr_offen')
og = {a['id']: a for a in r.get('offen', [])}
check('nur „Urlaub genehmigen“: offene Anträge mit Konto, ohne Personaldaten', st == 200 and OFFEN in og and 'konto' in og[OFFEN] and og[OFFEN]['eigen'] is False
      and 'personen' not in r and 'eintraege' not in r, (st, list(r)))
check('… nur Urlaubsanträge, keine Krankheiten', all(a['art'] == 'U' for a in r['offen']) and 'Arzt' not in json.dumps(r), [a['art'] for a in r['offen']])
check('… keine Personalstelle: hr_verwaltung, Einträge und Export 403', G.call('hr_verwaltung')[0] == 403
      and G.call('hr_eintrag_save', {'person': PL, 'art': 'K', 'von': iso(OKT), 'bis': iso(OKT)})[0] == 403 and G.call('hr_export', {'jahr': Y, 'monate': [2]})[0] == 403)
st, r = E.call('hr_antrag', {'von': iso(OKT), 'bis': iso(OKT + dt.timedelta(days=1))})
A_OKT = r['eintrag']['id']
check('fremden Antrag genehmigen mit „Urlaub genehmigen“', G.call('hr_entscheiden', {'id': A_OKT, 'entscheidung': 'genehmigt'})[0] == 200)
check('… Mitarbeiterin zieht den künftigen Urlaub wieder zurück (Konto unverändert)', E.call('hr_antrag_zurueckziehen', {'id': A_OKT})[0] == 200)
st, r = V.call('hr_verwaltung&jahr=' + str(Y))
check('Personalstelle ohne Genehmigungsrecht: sieht offene Anträge', st == 200 and OFFEN in [a['id'] for a in r['offen']], st)
check('… darf aber nicht entscheiden (403) und hr_offen nicht (403)', V.call('hr_entscheiden', {'id': OFFEN, 'entscheidung': 'genehmigt'})[0] == 403 and V.call('hr_offen')[0] == 403)
check('… Start: Zahl offener Anträge trotzdem (in der Planungsphase am Reiter „Jahresplanung“)',
      (lambda x: x['verwalten'] is True and x['genehmigen'] is False and x['offen'] + x['planungOffen'] >= 1)(V.call('hr_start')[1]))
# Vier-Augen-Prinzip
st, r = G.call('hr_antrag', {'von': iso(OKT + dt.timedelta(days=7)), 'bis': iso(OKT + dt.timedelta(days=8))})
A_GINA = r['eintrag']['id']
og = {a['id']: a for a in G.call('hr_offen')[1]['offen']}
check('eigener Antrag als „eigen“ markiert, zählt nicht am Reiter', og[A_GINA]['eigen'] is True and G.call('hr_start')[1]['offen'] == len(og) - 1, (og.get(A_GINA), G.call('hr_start')[1]['offen']))
st, r = G.call('hr_entscheiden', {'id': A_GINA, 'entscheidung': 'genehmigt'})
check('eigenen Antrag genehmigen: 403', st == 403 and 'eigenen Antrag' in r.get('error', ''), (st, r))
check('eigenen Antrag ablehnen: 403', G.call('hr_entscheiden', {'id': A_GINA, 'entscheidung': 'abgelehnt', 'grund': 'x'})[0] == 403)
check('… Antrag bleibt offen', {x['id']: x for x in G.call('hr_start&jahr=' + str(Y))[1]['eintraege']}[A_GINA]['status'] == 'beantragt')
check('Administrator darf ihn entscheiden (andere Person)', A.call('hr_entscheiden', {'id': A_GINA, 'entscheidung': 'abgelehnt', 'grund': 'Test'})[0] == 200)
hr(ids['admin'], aktiv=True)
st, r = A.call('hr_antrag', {'von': iso(OKT + dt.timedelta(days=14)), 'bis': iso(OKT + dt.timedelta(days=14))})
A_ADMIN = r['eintrag']['id']
check('Administrator: eigenen Antrag nicht genehmigen (403, alle Rechte reichen nicht)', A.call('hr_entscheiden', {'id': A_ADMIN, 'entscheidung': 'genehmigt'})[0] == 403)
check('… Paul genehmigt ihn', P.call('hr_entscheiden', {'id': A_ADMIN, 'entscheidung': 'genehmigt'})[0] == 200)
check('Administrator: eigenen Urlaub nicht direkt eintragen (403)', A.call('hr_eintrag_save', {'person': ids['admin'], 'art': 'U', 'von': iso(OKT + dt.timedelta(days=21)), 'bis': iso(OKT + dt.timedelta(days=21))})[0] == 403)
check('… und den genehmigten nicht ändern oder stornieren (403)', A.call('hr_eintrag_save', {'id': A_ADMIN, 'person': ids['admin'], 'art': 'U', 'von': iso(OKT + dt.timedelta(days=14)), 'bis': iso(OKT + dt.timedelta(days=16))})[0] == 403
      and A.call('hr_eintrag_save', {'id': A_ADMIN, 'stornieren': True})[0] == 403)
check('… Paul storniert ihn (andere Person)', P.call('hr_eintrag_save', {'id': A_ADMIN, 'stornieren': True})[0] == 200)
hr(ids['admin'], aktiv=False)
st, r = P.call('hr_eintrag_save', {'person': ids['paul'], 'art': 'U', 'von': iso(OKT), 'bis': iso(OKT)})
check('Personalstelle: sich selbst Urlaub eintragen 403 (auch nicht im Urlaubsplan)', st == 403 and 'andere Person' in r.get('error', ''), (st, r))
for art in ('K', 'G', 'X'):
    check(f'… auch {art} für sich selbst 403', P.call('hr_eintrag_save', {'person': ids['paul'], 'art': art, 'von': iso(OKT), 'bis': iso(OKT)})[0] == 403)
st, r = A.call('hr_eintrag_save', {'person': ids['paul'], 'art': 'K', 'von': iso(OKT), 'bis': iso(OKT)})
EP = r.get('eintrag', {}).get('id')
check('Eintrag einer anderen Person für Paul: Paul darf ihn nicht ändern oder umhängen (403)', st == 200
      and P.call('hr_eintrag_save', {'id': EP, 'person': PL, 'art': 'K', 'von': iso(OKT), 'bis': iso(OKT)})[0] == 403
      and P.call('hr_eintrag_save', {'id': EP, 'stornieren': True})[0] == 403, (st, r))
r = P.call('hr_verwaltung&jahr=' + str(Y))[1]
check('… in „Alle Einträge“ als eigen markiert', {e['id']: e for e in r['eintraege']}.get(EP, {}).get('eigen') is True)
check('… Administrator storniert ihn', A.call('hr_eintrag_save', {'id': EP, 'stornieren': True})[0] == 200)
hr(ids['gina'], aktiv=False); hr(ids['vera'], aktiv=False)

# 4-Tage-Woche
st, r = P.call('hr_eintrag_save', {'person': PA, 'art': 'U', 'von': iso(AUG), 'bis': iso(AUG + dt.timedelta(days=4))})
check('4-Tage-Woche: Mo–Fr zählt 4 Urlaubstage', st == 200 and r['eintrag']['tage'] == 4, r)
zp = {p['id']: p['tage'] for p in P.call(f'hr_monat&jahr={Y}&monat=8')[1]['personen']}
fr = str((AUG + dt.timedelta(days=4)).day)
check('… Freitag als freier Tag „x“', zp[PA].get(fr) == 'x' and zp[PA].get(str(AUG.day)) == 'U', zp[PA])
zl = {p['id']: p['tage'] for p in L.call(f'hr_monat&jahr={Y}&monat=8')[1]['personen']}
# Mitarbeiter sehen nur die eigene Abteilung (Inhaber 11.11.2026): Lena (Verwaltung) bekommt Andre (Lager) gar nicht – „A“ für
# Kollegen und freie Wochentage prüft die Gruppe hr_uebersicht
check('… andere Abteilung (Lager) wird Lena (Verwaltung) nicht ausgeliefert', PA not in zl and PL in zl and PE in zl, sorted(zl))
check('Eintrag nur an freiem Tag (U): 422', P.call('hr_eintrag_save', {'person': PA, 'art': 'U', 'von': iso(AUG + dt.timedelta(days=11)), 'bis': iso(AUG + dt.timedelta(days=11))})[0] == 422)

# Eingetragener freier Tag („X“) sperrt keine Abwesenheit: er zählt nur nicht mit
SEP = montag(Y, 9, 2)
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'X', 'von': iso(SEP + dt.timedelta(days=4)), 'bis': iso(SEP + dt.timedelta(days=4))})
check('freier Tag (X) eingetragen', st == 200, r)
FREI_X = r['eintrag']['id']
check('zweiter freier Tag am selben Tag: 409', P.call('hr_eintrag_save', {'person': PE, 'art': 'X', 'von': iso(SEP + dt.timedelta(days=4)), 'bis': iso(SEP + dt.timedelta(days=4))})[0] == 409)
st, r = E.call('hr_antrag', {'von': iso(SEP), 'bis': iso(SEP + dt.timedelta(days=4))})
check('Antrag über eine Woche mit freiem Tag: 200, zählt 4 Tage', st == 200 and r['eintrag']['tage'] == 4, (st, r))
ANTRAG_X = r['eintrag']['id'] if st == 200 else None
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'K', 'von': iso(SEP + dt.timedelta(days=4)), 'bis': iso(SEP + dt.timedelta(days=4))})
check('… Krank am freien Tag: weiter 409 wegen des Antrags, nicht wegen „X“', st == 409 and 'Eintrag' in r.get('error', ''), (st, r))
check('… aufräumen', E.call('hr_antrag_zurueckziehen', {'id': ANTRAG_X})[0] == 200 and P.call('hr_eintrag_save', {'id': FREI_X, 'stornieren': True})[0] == 200)

# Antrag über den Jahreswechsel: „Resturlaub danach“ rechnet nur die Tage im Jahr des Kontos
st, r = E.call('hr_antrag', {'von': f'{Y + 1}-12-28', 'bis': f'{Y + 2}-01-08'})
check('Antrag über den Jahreswechsel', st == 200, (st, r))
JW = r['eintrag']['id'] if st == 200 else None
jw = next((a for a in P.call('hr_verwaltung')[1]['offen'] if a['id'] == JW), {})
check('… Tage im Jahr des Kontos getrennt ausgewiesen', jw.get('tageImJahr', 0) > 0 and jw['tageImJahr'] < jw['tage'] and jw['konto']['jahr'] == Y + 1, jw)
check('… zurückgezogen', E.call('hr_antrag_zurueckziehen', {'id': JW})[0] == 200)

# Übertrag aus einem vergangenen Jahr: verfallen und automatisch übertragen
for von, bis in (('2025-02-03', '2025-02-04'), ('2025-07-07', '2025-07-11')):
    assert P.call('hr_eintrag_save', {'person': PL, 'art': 'U', 'von': von, 'bis': bis})[0] == 200
pv = {p['id']: p for p in P.call('hr_verwaltung&jahr=2025')[1]['personen']}
k = pv[PL]['konto']
check('2025: 4 Tage Übertrag, 2 bis 31.03. genommen → 2 verfallen; Rest 25', k['uebertrag'] == 4 and k['verfallen'] == 2 and k['genommen'] == 7 and k['rest'] == 25, k)
pv = {p['id']: p for p in P.call('hr_verwaltung&jahr=2026')[1]['personen']}
k = pv[PL]['konto']
check('2026: Übertrag automatisch 25, Anspruch fortgeschrieben 30', k['uebertrag'] == 25 and k['anspruch'] == 30 and not k['uebertrag_manuell'], k)

# Stornieren
check('Krank stornieren', P.call('hr_eintrag_save', {'id': KRANK, 'stornieren': True})[0] == 200)
check('zweimal stornieren: 409', P.call('hr_eintrag_save', {'id': KRANK, 'stornieren': True})[0] == 409)
assert P.call('hr_eintrag_save', {'person': PL, 'art': 'K', 'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=1))})[0] == 200

# Protokoll ohne Art der Abwesenheit
log = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll nennt HR-Vorgänge, aber nie „Krank“', 'HR: Abwesenheit Lena Leser' in log and 'Krank' not in log and 'Arzt' not in log, log[:200])
raw = storage_raw('hr-abwesenheiten') or ''
check('Einträge bleiben erhalten (Status statt Löschen)', '"storniert"' in raw and '"zurueckgezogen"' in raw and '"abgelehnt"' in raw)

# ── Altbestand: Einträge der Urlaubsliste ohne Mitarbeiter (vor „Mitarbeiter = Nutzer“) ──
for u, n in (('gerda-gleich', 'Gerda Gleich'), ('hans', 'Hans Doppelt')):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Urlaub-Konto-4711', 'mustChange': False})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
alt = dokument('hr-personal')
alt['personen'] += [{'id': 'pgerda', 'vorname': 'Gerda', 'nachname': 'Gleich', 'abteilung': 'Lager', 'pos': 4, 'aktiv': True, 'jahre': {str(Y): {'anspruch': 28}}},
                    {'id': 'phans1', 'vorname': 'Hans', 'nachname': 'Doppelt', 'abteilung': 'Lager', 'pos': 5, 'aktiv': True},
                    {'id': 'phans2', 'vorname': 'Hans', 'nachname': 'Doppelt', 'abteilung': 'GF', 'pos': 6, 'aktiv': True},
                    {'id': 'pkarl', 'vorname': 'Karl', 'nachname': 'Alt', 'abteilung': 'Lager', 'pos': 7, 'aktiv': True}]
alt['rev'] = alt.get('rev', 0) + 1
storage_write('hr-personal', alt)
ab = dokument('hr-abwesenheiten')
ab['eintraege'] += [{'id': 'aalt1', 'person': 'pgerda', 'art': 'U', 'von': iso(montag(Y, 6)), 'bis': iso(montag(Y, 6)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'},
                    {'id': 'aalt2', 'person': 'pkarl', 'art': 'U', 'von': iso(montag(Y, 6)), 'bis': iso(montag(Y, 6)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'}]
ab['rev'] = ab.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab)
v = P.call('mitarbeiter_hr')[1]
check('Verwaltung zeigt den Altbestand (ohne Mitarbeiter)', sorted(p_['id'] for p_ in v['personen'] if p_['altbestand']) == ['pgerda', 'phans1', 'phans2', 'pkarl'])
G = Client('198.51.100.8'); G.call('login', {'username': 'gerda-gleich', 'password': 'Urlaub-Konto-4711'})
PGE = 'pgerda'   # Gerda Gleich, Abteilung Lager wie Fritz – Vertretung aus der eigenen Abteilung (Mo–Fr)
rev_vorher = dokument('hr-personal').get('rev')
st, r = G.call('hr_start&jahr=' + str(Y))
# Keine automatische Verknüpfung mehr (Sicherheitsdurchsicht 26.10.2026): nur die Personalstelle ordnet zu
check('erster Aufruf: gleichnamiger Eintrag wird NICHT automatisch übernommen, nichts gespeichert', st == 200 and r['neuVerknuepft'] is False
      and r['ich']['id'] == ids['gerda-gleich'] and not any(e['id'] == 'aalt1' for e in r['eintraege']) and dokument('hr-personal').get('rev') == rev_vorher, r.get('ich'))
H = Client('198.51.100.9'); H.call('login', {'username': 'hans', 'password': 'Urlaub-Konto-4711'})
st, r = H.call('hr_start')
check('gleicher Name zweimal im Altbestand: keine automatische Übernahme', st == 200 and r['neuVerknuepft'] is False and r['ich']['id'] == ids['hans'], r.get('ich'))
# Ohne Mitarbeiter = ehemaliger Mitarbeiter (Inhaber 26.10.2026): nicht im Urlaubsplan, Einträge bleiben, keine neuen Mitarbeiter
v = P.call('mitarbeiter_hr')[1]
pv = {p_['id']: p_ for p_ in v['personen']}
check('ehemalige Mitarbeiter: markiert, nicht im Urlaubsplan', pv['pkarl']['ehemalig'] is True and pv['pkarl']['aktiv'] is False, pv['pkarl'])
check('… nicht im Kalender, nicht als Vertretung', 'pkarl' not in [p_['id'] for p_ in P.call(f'hr_monat&jahr={Y}&monat=6')[1]['personen']]
      and 'pkarl' not in [k['id'] for k in E.call('hr_start')[1]['kollegen']])
check('… ihre Einträge bleiben in „Alle Einträge“', any(e['person'] == 'pkarl' for e in P.call('hr_verwaltung&jahr=' + str(Y))[1]['eintraege']))
anzahl_nutzer = len(A.call('users')[1]['users'])
st, r = P.call('hr_personal_uebernehmen', {})
check('Gleichnamige zuordnen: nur eindeutig gleichnamige Mitarbeiter, keine neuen Mitarbeiter', st == 200 and r['anzahl'] == 2 and len(A.call('users')[1]['users']) == anzahl_nutzer, r)
st, r = G.call('hr_start&jahr=' + str(Y))
check('… Gerda Gleich jetzt durch die Personalstelle zugeordnet (mit Urlaub und Anspruch)', st == 200 and r['ich']['id'] == 'pgerda' and r['konto']['anspruch'] == 28
      and any(e['id'] == 'aalt1' for e in r['eintraege']), r.get('ich'))
v = P.call('mitarbeiter_hr')[1]
rev = v['rev']
pv = {p_['id']: p_ for p_ in v['personen']}
check('… Hans Doppelt: einer beim Mitarbeiter, der zweite bleibt ehemalig; Karl Alt bleibt ehemalig', pv['phans1']['nutzer'] == ids['hans']
      and sorted(p_['id'] for p_ in v['personen'] if p_['altbestand']) == ['phans2', 'pkarl'], sorted(p_['id'] for p_ in v['personen'] if p_['altbestand']))
hr(ids['hans'], aktiv=False)

# ── Altbestand einzeln zuordnen (abweichender Name, Mitarbeiter mit HR-Angaben: zusammenführen) ──
for u, n in (('mara', 'Mara Konto'), ('nina', 'Nina Neu')):
    assert A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Urlaub-Konto-4711', 'mustChange': False})[0] == 200
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
rev = P.call('mitarbeiter_hr')[1]['rev']
PM = hr(ids['mara'], abteilung='Vertrieb', pos=40, jahr=Y, anspruch=20)
JUL = montag(Y, 7)
alt = dokument('hr-personal')
alt['personen'] += [{'id': 'pmarlene', 'vorname': 'Marlene', 'nachname': 'Konto-Alt', 'abteilung': 'Lager', 'pos': 41, 'aktiv': True, 'personalnummer': '9901',
                     'jahre': {str(Y): {'anspruch': 25, 'uebertrag': 3}, str(Y - 1): {'anspruch': 24}}},
                    {'id': 'pmarlene2', 'vorname': 'Marlene', 'nachname': 'Zwei', 'abteilung': 'Lager', 'pos': 42, 'aktiv': True, 'personalnummer': '9902'}]
alt['rev'] = alt.get('rev', 0) + 1
storage_write('hr-personal', alt)
ab = dokument('hr-abwesenheiten')
ab['eintraege'] += [{'id': 'am1', 'person': 'pmarlene', 'art': 'U', 'von': iso(JUL), 'bis': iso(JUL + dt.timedelta(days=1)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'zeiterfassung'},
                    {'id': 'am2', 'person': 'pmarlene', 'art': 'K', 'von': iso(JUL + dt.timedelta(days=7)), 'bis': iso(JUL + dt.timedelta(days=7)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'zeiterfassung'},
                    {'id': 'am3', 'person': 'pmarlene', 'art': 'U', 'von': iso(JUL + dt.timedelta(days=14)), 'bis': iso(JUL + dt.timedelta(days=15)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'zeiterfassung'}]
ab['rev'] = ab.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab)
# Mara hat schon denselben Urlaub (doppelt) und einen überschneidenden
assert P.call('hr_eintrag_save', {'person': PM, 'art': 'U', 'von': iso(JUL), 'bis': iso(JUL + dt.timedelta(days=1))})[0] == 200
st, r = P.call('hr_eintrag_save', {'person': PM, 'art': 'U', 'von': iso(JUL + dt.timedelta(days=15)), 'bis': iso(JUL + dt.timedelta(days=16))})
UEBER = r['eintrag']['id']
v = P.call('mitarbeiter_hr')[1]
rev = v['rev']
st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['mara'], 'rev': rev, 'personalnummer': '9901'})
check('Personalnummer schon beim Eintrag ohne Mitarbeiter: 409 mit Hinweis auf „Einzeln zuordnen“', st == 409 and 'Einzeln zuordnen' in r.get('error', ''), r)
check('Zuordnen ohne Personalrecht: 403', L.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': ids['mara'], 'rev': rev})[0] == 403)
check('Zuordnen: unbekannter Mitarbeiter 422, veralteter Stand 409', P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': 'u-gibt-es-nicht', 'rev': rev})[0] == 422
      and P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': ids['mara'], 'rev': rev - 1})[0] == 409)
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': ids['mara'], 'rev': rev})
check('Überschneidung mit vorhandener Abwesenheit: 409, nichts geändert', st == 409 and 'Überschneidende' in r.get('error', '')
      and 'pmarlene' in [p_['id'] for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['altbestand']], r)
assert P.call('hr_eintrag_save', {'id': UEBER, 'stornieren': True})[0] == 200
anzahl_vorher = len(dokument('hr-abwesenheiten')['eintraege'])
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': ids['mara'], 'rev': rev})
check('zusammengeführt: 2 Abwesenheiten übernommen, 1 doppelte storniert', st == 200 and r['abwesenheiten'] == 2 and r['doppelt'] == 1, (st, r))
v = P.call('mitarbeiter_hr')[1]
pm = {p_['id']: p_ for p_ in v['personen']}[PM]
check('… Angaben: Mitarbeiter gilt, leere Felder aus dem Eintrag (Personalnummer, Übertrag, Vorjahr)', pm['personalnummer'] == '9901' and pm['abteilung'] == 'Vertrieb'
      and pm['jahre'][str(Y)] == {'anspruch': 20, 'uebertrag': 3} and pm['jahre'][str(Y - 1)]['anspruch'] == 24 and pm['nutzer'] == ids['mara'], pm)
check('… Eintrag ohne Mitarbeiter verschwunden', 'pmarlene' not in [p_['id'] for p_ in v['personen']])
abw = dokument('hr-abwesenheiten')['eintraege']
am = {e['id']: e for e in abw if e['id'] in ('am1', 'am2', 'am3')}
check('… Abwesenheiten beim Mitarbeiter, doppelte storniert mit Grund, nichts gelöscht', len(abw) == anzahl_vorher and all(e['person'] == PM for e in am.values())
      and am['am1']['status'] == 'storniert' and 'doppelt' in am['am1']['entscheidung']['grund'] and am['am2']['status'] == 'genehmigt', am)
check('… im Protokoll', 'Eintrag der Urlaubsliste „Marlene Konto-Alt“ dem Mitarbeiter Mara Konto zugeordnet' in json.dumps(A.call('log')[1], ensure_ascii=False))
rev = v['rev']
check('schon zugeordneter Eintrag: 404', P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene', 'nutzer': ids['mara'], 'rev': rev})[0] == 404)
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene2', 'nutzer': ids['mara'], 'rev': rev})
check('unterschiedliche Personalnummern: 409', st == 409 and 'Personalnummern' in r.get('error', ''), r)
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pmarlene2', 'nutzer': ids['nina'], 'rev': rev})
v = P.call('mitarbeiter_hr')[1]
pn = [p_ for p_ in v['personen'] if p_['nutzer'] == ids['nina']]
check('Mitarbeiter ohne HR-Angaben: Eintrag wird seine Person (Personalnummer bleibt)', st == 200 and len(pn) == 1 and pn[0]['id'] == 'pmarlene2' and pn[0]['personalnummer'] == '9902', (st, r, pn))
rev = v['rev']
hr(ids['mara'], aktiv=False); hr(ids['nina'], aktiv=False)

# ── Verwaiste Einträge: verknüpfter Mitarbeiter gelöscht bzw. zweiter Eintrag desselben Mitarbeiters (Fehler aus dem Betrieb
#    26.10.2026: „schon einem Mitarbeiter zugeordnet“, obwohl der Eintrag als „ohne Mitarbeiter“ angezeigt wurde) ──
for u, n in (('paula', 'Paula Platz'), ('quentin', 'Quentin Quer')):
    assert A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Urlaub-Konto-4711', 'mustChange': False})[0] == 200
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
alt = dokument('hr-personal')
alt['personen'] += [{'id': 'pverwaist', 'nutzer': 'u-geloescht-1', 'vorname': 'Paula', 'nachname': 'Alt', 'abteilung': 'Lager', 'pos': 44, 'aktiv': True, 'personalnummer': '9910'},
                    {'id': 'pdoppel', 'nutzer': ids['erika'], 'vorname': 'Erika', 'nachname': 'Doppelt', 'abteilung': '', 'pos': 45, 'aktiv': True},
                    {'id': 'pquentin', 'nutzer': 'u-geloescht-2', 'vorname': 'Quentin', 'nachname': 'Quer', 'abteilung': 'Lager', 'pos': 46, 'aktiv': True}]
alt['rev'] = alt.get('rev', 0) + 1
storage_write('hr-personal', alt)
ab = dokument('hr-abwesenheiten')
ab['eintraege'].append({'id': 'av1', 'person': 'pverwaist', 'art': 'U', 'von': iso(montag(Y, 9, 2)), 'bis': iso(montag(Y, 9, 2)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'zeiterfassung'})
ab['rev'] = ab.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab)
v = P.call('mitarbeiter_hr')[1]
rev = v['rev']
altb = sorted(p_['id'] for p_ in v['personen'] if p_['altbestand'])
check('verwaiste Einträge erscheinen als „ohne Mitarbeiter“ (gelöschter Mitarbeiter, zweiter Eintrag)', altb == ['pdoppel', 'phans2', 'pkarl', 'pquentin', 'pverwaist'], altb)
pe_vorher = {p_['id']: p_ for p_ in v['personen']}[PE]
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pverwaist', 'nutzer': ids['paula'], 'rev': rev})
v = P.call('mitarbeiter_hr')[1]
pp = [p_ for p_ in v['personen'] if p_['nutzer'] == ids['paula']]
check('Eintrag eines gelöschten Mitarbeiters zuordnen (Mitarbeiter ohne Angaben): ok, Personalnummer und Urlaub kommen mit', st == 200
      and len(pp) == 1 and pp[0]['id'] == 'pverwaist' and pp[0]['personalnummer'] == '9910' and r['abwesenheiten'] == 1, (st, r, pp))
rev = v['rev']
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'pdoppel', 'nutzer': ids['erika'], 'rev': rev})
v = P.call('mitarbeiter_hr')[1]
pe = {p_['id']: p_ for p_ in v['personen']}.get(PE, {})
check('zweiter Eintrag desselben Mitarbeiters: in seine Angaben zusammengeführt, Angaben unverändert', st == 200 and 'pdoppel' not in [p_['id'] for p_ in v['personen']]
      and pe.get('abteilung') == pe_vorher['abteilung'] and pe.get('jahre') == pe_vorher['jahre'], (st, r))
st, r = P.call('hr_personal_uebernehmen', {})
v = P.call('mitarbeiter_hr')[1]
pq = [p_ for p_ in v['personen'] if p_['nutzer'] == ids['quentin']]
check('„Gleichnamige zuordnen“ erfasst auch verwaiste Einträge', st == 200 and r['anzahl'] == 1 and len(pq) == 1 and pq[0]['id'] == 'pquentin'
      and sorted(p_['id'] for p_ in v['personen'] if p_['altbestand']) == ['phans2', 'pkarl'], (r, pq))
rev = v['rev']
hr(ids['paula'], aktiv=False); hr(ids['quentin'], aktiv=False)

# ── Vier-Augen-Prinzip auch bei Angaben, Zuordnung und Importen (Sicherheitsdurchsicht 26.10.2026) ──
for u, n, g in (('pia', 'Pia Personal', ['hr.verwalten']), ('olga', 'Olga Protokoll', ['protokoll.sehen'])):
    assert A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Urlaub-Konto-4711', 'mustChange': False, 'grant': g})[0] == 200
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
PI = Client('198.51.100.10'); PI.call('login', {'username': 'pia', 'password': 'Urlaub-Konto-4711'})
OL = Client('198.51.100.11'); OL.call('login', {'username': 'olga', 'password': 'Urlaub-Konto-4711'})
# (a) eigene Urlaubsangaben
v = P.call('mitarbeiter_hr')[1]
rev = v['rev']
pp = {p_['nutzer']: p_ for p_ in v['personen'] if p_['nutzer']}[ids['paul']]
nein = []
for werte in ({'jahr': Y, 'anspruch': 99}, {'jahr': Y, 'uebertrag': 5}, {'arbeitstage': [1, 2, 3]}, {'aktiv': not pp['aktiv']}, {'personalnummer': '777'}, {'verfall': not pp['verfall']}):
    st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': rev, **werte})
    nein.append((st, 'andere Person' in r.get('error', '')))
check('eigene Urlaubsangaben (Anspruch, Übertrag, Arbeitstage, Urlaubsplan, Personalnummer, Verfall): 403', nein == [(403, True)] * 6, nein)
st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': rev, 'abteilung': 'Personal', 'pos': 9, 'personalnummer': pp['personalnummer'],
                                        'arbeitstage': pp['arbeitstage'], 'aktiv': pp['aktiv'], 'verfall': pp['verfall'], 'jahr': Y, 'anspruch': '', 'uebertrag': ''})
check('… Abteilung und Position der eigenen Person bleiben änderbar (Dialog schickt unveränderte Werte mit)', st == 200 and r['person']['abteilung'] == 'Personal'
      and r['person']['jahre'] == pp['jahre'], (st, r))
rev = r['rev']
st, r = A.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': rev, 'jahr': Y, 'anspruch': 25})
check('… eine andere Person (Administrator) ändert sie', st == 200 and r['person']['jahre'][str(Y)]['anspruch'] == 25, (st, r))
rev = r['rev']
# (b) Zuordnung ehemaliger Mitarbeiter
alt = dokument('hr-personal')
alt['personen'] += [{'id': 'ppia', 'vorname': 'Pia', 'nachname': 'Personal', 'abteilung': 'Personal', 'pos': 47, 'aktiv': True},
                    {'id': 'ppaulalt', 'vorname': 'Paul', 'nachname': 'Früher', 'abteilung': 'Personal', 'pos': 48, 'aktiv': True}]
alt['rev'] = alt.get('rev', 0) + 1
storage_write('hr-personal', alt)
ab = dokument('hr-abwesenheiten')
ab['eintraege'] += [{'id': 'apia', 'person': 'ppia', 'art': 'U', 'von': iso(montag(Y, 12, 1)), 'bis': iso(montag(Y, 12, 1)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'},
                    {'id': 'apaul', 'person': 'ppaulalt', 'art': 'U', 'von': iso(montag(Y, 12, 1)), 'bis': iso(montag(Y, 12, 1)), 'status': 'genehmigt', 'notiz': '', 'quelle': 'personalstelle'}]
ab['rev'] = ab.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab)
rev = P.call('mitarbeiter_hr')[1]['rev']
st, r = P.call('hr_altbestand_zuordnen', {'eintrag': 'ppaulalt', 'nutzer': ids['paul'], 'rev': rev})
check('Eintrag sich selbst zuordnen: 403', st == 403 and 'andere Person' in r.get('error', ''), (st, r))
st, r = A.call('hr_altbestand_zuordnen', {'eintrag': 'ppaulalt', 'nutzer': ids['paul'], 'rev': rev})
check('… eine andere Person ordnet zu', st == 200 and r['abwesenheiten'] == 1, (st, r))
st, r = PI.call('hr_personal_uebernehmen', {})
altb = [p_['id'] for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['altbestand']]
check('„Gleichnamige zuordnen“ trifft nie die eigene Person', st == 200 and r['anzahl'] == 0 and 'ppia' in altb, (r, altb))
st, r = P.call('hr_personal_uebernehmen', {})
pv = {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}
check('… eine andere Person ordnet gleichnamig zu', st == 200 and r['anzahl'] == 1 and pv[ids['pia']]['id'] == 'ppia', r)
# (c) Importe: eigene Zeilen werden nicht übernommen, der Rest schon
NOV = montag(Y, 11, 2)
ser = lambda d: (dt.datetime(d.year, d.month, d.day) - dt.datetime(1899, 12, 30)).days
KOPF = ['Vorname', 'Nachname', 'Name (Abwesenheit)', 'Abwesenheitsvergütung', 'Startdatum', 'Enddatum', 'Dauer', 'Mitarbeiternummer', 'Zweite Mitarbeiternummer', 'Abteilung', 'Standort', 'Gesamt']
def person_zeile(v, n): return [v, n, None, None, None, None, None, '', None, 'Personal', 'STAFL', '16:00']
def urlaub(d1, d2): return [None, None, 'Urlaub ', 'Bezahlte Abwesenheit', ser(d1), ser(d2), '16:00', None, None, None, None, None]
DZ = {'blaetter': [{'name': 'Bericht', 'grid': [KOPF, person_zeile('Pia', 'Personal'), urlaub(NOV, NOV + dt.timedelta(days=1)),
                                                person_zeile('Quentin', 'Quer'), urlaub(NOV + dt.timedelta(days=2), NOV + dt.timedelta(days=3))]}]}
def zimp(cl, uebernehmen=False, stand=None):
    b = {'art': 'zeiterfassung', 'daten': DZ, 'quelle': 'test.xlsx', 'optionen': {}}
    if uebernehmen: b['stand'] = stand
    return cl.call('import_uebernehmen' if uebernehmen else 'import_pruefen', b)
# Sicherheitsaudit run-4: zu viele unbekannte Mitarbeiter – abgewiesen, bevor jemand angelegt wird (vorher erst danach, Zugänge blieben liegen)
nutzer_vorher = len(A.call('users')[1]['users'])
viele = {'blaetter': [{'name': 'Bericht', 'grid': [KOPF] + [z for i in range(520) for z in (person_zeile('Massen', f'Import{i:03d}'), urlaub(NOV, NOV))]}]}
st_v, v_ = PI.call('import_pruefen', {'art': 'zeiterfassung', 'daten': viele, 'quelle': 'viele.xlsx', 'optionen': {}})
st_u, u_ = PI.call('import_uebernehmen', {'art': 'zeiterfassung', 'daten': viele, 'quelle': 'viele.xlsx', 'optionen': {}, 'stand': 'x'})
check('Bericht mit über 500 unbekannten Mitarbeitern: Vorschau und Übernahme 422, kein Mitarbeiter angelegt', st_v == 422 and st_u == 422
      and 'unbekannte Mitarbeiter' in v_.get('error', '') and len(A.call('users')[1]['users']) == nutzer_vorher, (st_v, st_u, v_.get('error')))
st, v = zimp(PI)
eig = [z for z in v.get('zeilen', []) if z['name'] == 'Pia Personal' and z['art'] == 'fehler']
neu = [z['name'] for z in v.get('zeilen', []) if z['art'] == 'neu' and z['schluessel'] == 'Abwesenheiten']
check('Zeiterfassung: eigene Zeilen in der Vorschau als „eigene Person“ markiert, Rest wird übernommen', st == 200 and eig and 'eigene Person' in eig[0]['text'] and neu == ['Quentin Quer'], (st, v.get('zeilen')))
st, _ = zimp(PI, True, v['stand'])
ze = lambda name: [e for e in P.call('hr_verwaltung&jahr=' + str(Y))[1]['eintraege'] if e['name'] == name and e['quelle'] == 'zeiterfassung' and e['von'] >= iso(NOV)]
check('… übernommen: Quentin ja, eigene nicht', st == 200 and len(ze('Quentin Quer')) == 1 and ze('Pia Personal') == [], (ze('Quentin Quer'), ze('Pia Personal')))
st, v = zimp(P)
st, _ = zimp(P, True, v['stand'])
check('… eine andere Person übernimmt die Zeile', st == 200 and len(ze('Pia Personal')) == 1 and len(ze('Quentin Quer')) == 1)
st, v = zimp(PI)
check('… eigene frühere Übernahme wird bei erneutem Import nicht ersetzt', st == 200 and v['zahlen']['entfaellt'] == 1
      and any(z['text'].startswith('1 Eintrag der letzten Übernahme aus der Zeiterfassung wird ersetzt') for z in v['zeilen']), v)
# gleichnamiger Mitarbeiter kommt dazu: Quentin ist mehrdeutig, wird übersprungen – seine frühere Übernahme bleibt (HR2)
q_alt = ze('Quentin Quer')
pz_ = dokument('hr-personal')
pz_['personen'].append({'id': 'pquentin2', 'nutzer': None, 'vorname': 'Quentin', 'nachname': 'Quer', 'abteilung': 'Lager', 'pos': 47, 'aktiv': True})
pz_['rev'] = pz_.get('rev', 0) + 1
storage_write('hr-personal', pz_)
st, v = zimp(P)
st2, _ = zimp(P, True, v['stand'])
check('… gleichnamiger Mitarbeiter dazu: Quentin übersprungen, seine frühere Übernahme bleibt, Pia ersetzt', st == 200 and st2 == 200
      and any(z['name'] == 'Quentin Quer' and 'mehrfach' in z['text'] for z in v['zeilen']) and v['zahlen']['entfaellt'] == 1
      and len(q_alt) == 1 and ze('Quentin Quer') == q_alt and len(ze('Pia Personal')) == 1, (v['zahlen'], q_alt, ze('Quentin Quer')))
pz_ = dokument('hr-personal')
pz_['personen'] = [p_ for p_ in pz_['personen'] if p_['id'] != 'pquentin2']
pz_['rev'] = pz_.get('rev', 0) + 1
storage_write('hr-personal', pz_)
# Excel-Planung (Urlaubsplanung) gibt es nicht mehr: weder als Importart noch als Aktion
weg = (PI.call('import_pruefen', {'art': 'urlaubsplanung', 'daten': {'blaetter': []}}), P.call('hr_import_pruefen', {'daten': {'blaetter': []}})[0],
       P.call('hr_import_uebernehmen', {'daten': {'blaetter': []}})[0], [x['id'] for x in P.call('import_arten')[1]['arten']])
check('Excel-Planung entfernt: Importart unbekannt (404), Aktionen hr_import_* unbekannt (404), nicht in der Importzentrale',
      weg[0][0] == 404 and 'Importart' in weg[0][1].get('error', '') and weg[1] == 404 and weg[2] == 404 and 'urlaubsplanung' not in weg[3] and 'zeiterfassung' in weg[3], weg)
# Protokoll: Vorgänge der Urlaubsverwaltung ohne „HR verwalten“ nur als Vorgang
st, r = OL.call('log')
hr_e = [e for e in r.get('entries', []) if e.get('a') == 'hr']
check('Protokoll ohne HR-Recht: Vorgänge der Urlaubsverwaltung maskiert (keine Namen, keine Zeiträume)', st == 200 and hr_e and all(e.get('masked') and e['s'] == 'Vorgang der Urlaubsverwaltung' for e in hr_e)
      and 'Quentin' not in json.dumps(hr_e, ensure_ascii=False), hr_e[:2])
check('… mit HR-Recht (Administrator) vollständig', any(e.get('a') == 'hr' and not e.get('masked') and 'Urlaubsliste' in e['s'] for e in A.call('log')[1]['entries']))
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['pia'], aktiv=False)

# ── Excel-Export ──
# Lena nicht mehr im Urlaubsplan (z. B. ausgeschieden): im Februar (genehmigte Krankheit) weiter im Export, im August nicht
hr(ids['lena'], aktiv=False)
st, r, body = P.call('hr_export', {'jahr': Y, 'monate': [2]}, raw=True)
check('Export: 200, xlsx', st == 200 and body.startswith('PK'), (st, body[:80]))
import urllib.request
req = urllib.request.Request(B + '/api/?action=hr_export', data=json.dumps({'jahr': Y, 'monate': [2, 8]}).encode(),
                             headers={'Content-Type': 'application/json', 'X-CSRF-Token': P.csrf, 'X-Forwarded-For': P.ip})
antwort = P.http.open(req)
daten = antwort.read()
check('Dateiname und Typ', 'Urlaub_' in antwort.headers.get('Content-Disposition', '') and 'spreadsheetml' in antwort.headers.get('Content-Type', ''),
      antwort.headers.get('Content-Disposition'))
check('gültiges ZIP', zipfile.ZipFile(io.BytesIO(daten)).testzip() is None)
wb = openpyxl.load_workbook(io.BytesIO(daten))
check('je Monat ein Blatt', wb.sheetnames == [f'Februar {Y}', f'August {Y}'], wb.sheetnames)
ws = wb[f'Februar {Y}']
check('Aufbau wie die Planung: Legende, Titel K2, Pos. A8, Monat C8, Tag 1 in D8', ws['C2'].value == 'Urlaub' and ws['D2'].value == 'U' and ws['K2'].value == f'Februar {Y}'
      and ws['A8'].value == 'Pos.' and ws['C8'].value == 'Februar' and ws['D8'].value == 1 and ws.freeze_panes == 'D9',
      [ws['C2'].value, ws['K2'].value, ws['A8'].value, ws['D8'].value, ws.freeze_panes])
zeile = {ws.cell(z, 3).value: z for z in range(9, 20) if ws.cell(z, 3).value}
nt = 28 + (1 if Y % 4 == 0 and (Y % 100 or Y % 400 == 0) else 0)
spU = 3 + nt + 1
werte = lambda z: [ws.cell(z, c).value for c in range(4, 4 + nt)]
check('Erika: 3 × U (nur genehmigt, offener Antrag fehlt)', werte(zeile['Erika Editor']).count('U') == 3, werte(zeile['Erika Editor']))
check('Lena: 2 × K', werte(zeile['Lena Leser']).count('K') == 2)
check('Summenformeln wie in der Planung', str(ws.cell(zeile['Erika Editor'], spU).value).startswith('=COUNTIF(D') and ws.cell(7, spU).value == 'U', ws.cell(zeile['Erika Editor'], spU).value)
check('Abteilungen als senkrechte, verbundene Zellen', any(str(m).startswith('B') for m in ws.merged_cells.ranges) and ws.cell(zeile['Erika Editor'], 2).alignment.textRotation == 90)
ws8 = wb[f'August {Y}']
z8 = {ws8.cell(z, 3).value: z for z in range(9, 20) if ws8.cell(z, 3).value}
check('August: 4-Tage-Woche mit „x“', 'x' in [ws8.cell(z8['Andre Vierzig'], c).value for c in range(4, 35)])
check('nicht mehr im Urlaubsplan: nur in Monaten mit genehmigten Abwesenheiten im Export', 'Lena Leser' in zeile and 'Lena Leser' not in z8, (sorted(zeile), sorted(z8)))
hr(ids['lena'], aktiv=True)
# In XML verbotenes Zeichen (U+FFFF aus kopiertem Text) in der Abteilung: die Datei bleibt lesbar
hr(ids['lena'], abteilung='Verwaltung\uffff')
req = urllib.request.Request(B + '/api/?action=hr_export', data=json.dumps({'jahr': Y, 'monate': [2]}).encode(),
                             headers={'Content-Type': 'application/json', 'X-CSRF-Token': P.csrf, 'X-Forwarded-For': P.ip})
try:
    wx = openpyxl.load_workbook(io.BytesIO(P.http.open(req).read()))[f'Februar {Y}']
    abt_ = [c.value for c in wx['B'] if c.value]
except Exception as e:
    abt_ = [repr(e)]
check('Export mit in XML verbotenem Zeichen in der Abteilung bleibt lesbar', 'Verwaltung\ufffd' in abt_, abt_)
hr(ids['lena'], abteilung='Verwaltung')
check('Export ohne Monat: 422', P.call('hr_export', {'jahr': Y, 'monate': []})[0] == 422)

# ── Verfallstag des Resturlaubs einstellbar (Verwaltung → Urlaub; Standard 31.03.) ──
assert A.call('user_save', {'id': '', 'name': 'Fritz Frist', 'username': 'fritz', 'role': 'viewer', 'active': True, 'password': 'Urlaub-Konto-4711', 'mustChange': False})[0] == 200
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
rev = P.call('mitarbeiter_hr')[1]['rev']
PF = hr(ids['fritz'], abteilung='Lager', pos=50, jahr=Y, anspruch=20, uebertrag=5)
APR = montag(Y, 4, 2)
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'U', 'von': iso(APR), 'bis': iso(APR + dt.timedelta(days=4))})
NAPR = r['eintrag']['tage']
konto_f = lambda: next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={Y}')[1]['personen'] if p_['id'] == PF)['konto']
v = P.call('mitarbeiter_hr')[1]
check('Standard: Verfallstag 31.03.', v['uebertragBis'] == '03-31' and E.call('hr_start')[1]['uebertragBis'] == '03-31', v.get('uebertragBis'))
k = konto_f()
check('… Urlaub im April verbraucht den Übertrag nicht (verfällt ganz)', k['frist'] == f'{Y}-03-31' and k['verfaellt'] == 5, k)
einst = {'sperren': v['sperren'], 'ferien': v['ferien']}
for falsch in ('02-29', f'{Y}-13-01', '31.04.', 'x'):
    st, r = P.call('hr_einstellungen_save', {**einst, 'uebertragBis': falsch})
    check(f'ungültiger Verfallstag {falsch}: 422', st == 422 and 'Verfallstag' in r.get('error', ''), (st, r))
check('ohne Personalrecht: 403', L.call('hr_einstellungen_save', {**einst, 'uebertragBis': '04-30'})[0] == 403)
st, r = P.call('hr_einstellungen_save', {**einst, 'uebertragBis': f'{Y}-04-30'})
check('Verfallstag 30.04. gespeichert (aus dem Datumsfeld nur Tag und Monat)', st == 200 and r['uebertragBis'] == '04-30', r)
k = konto_f()
check('… Konto: Frist 30.04., Urlaub im April verbraucht den Übertrag zuerst', k['frist'] == f'{Y}-04-30' and k['verfaellt'] == max(0, 5 - NAPR), (k, NAPR))
check('… gilt überall (Start, Verwaltung, Übersicht)', E.call('hr_start')[1]['uebertragBis'] == '04-30'
      and P.call(f'hr_uebersicht&jahr={Y}')[1]['uebertragBis'] == '04-30')
st, r = P.call('hr_einstellungen_save', einst)
check('Speichern ohne Verfallstag lässt ihn unverändert', st == 200 and r['uebertragBis'] == '04-30' and P.call('mitarbeiter_hr')[1]['uebertragBis'] == '04-30', r)
check('Änderung im Protokoll', 'Verfallstag Resturlaub auf 30.04. geändert' in json.dumps(A.call('log')[1], ensure_ascii=False))
st, r = P.call('hr_einstellungen_save', {**einst, 'uebertragBis': '03-31'})
check('Rückweg auf 31.03.', st == 200 and r['uebertragBis'] == '03-31' and konto_f()['verfaellt'] == 5, r)

# ── Übergangsregel „Verfällt erstmals“ (Inhaber 03.11.2026: im ersten Jahr wird nichts gestrichen, erst im Jahr danach) ──
v = P.call('mitarbeiter_hr')[1]
check('Übergangsregel: Standard jedes Jahr (verfallAb null)', v['verfallAb'] is None, v.get('verfallAb'))
falsch = [P.call('hr_einstellungen_save', {**einst, 'verfallAb': w})[0] for w in (str(Y), 1999, 2101, Y + 0.5, True)]
check('… nur eine Jahreszahl 2000–2100 oder null: sonst 422', falsch == [422] * 5, falsch)
check('… ohne Personalrecht 403', L.call('hr_einstellungen_save', {**einst, 'verfallAb': Y + 1})[0] == 403 and P.call('mitarbeiter_hr')[1]['verfallAb'] is None)
k0 = konto_f()
k0n = next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={Y + 1}')[1]['personen'] if p_['id'] == PF)['konto']
st, r = P.call('hr_einstellungen_save', {**einst, 'verfallAb': Y + 1})
k = konto_f()
kn = next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={Y + 1}')[1]['personen'] if p_['id'] == PF)['konto']
check(f'verfällt erstmals {Y + 1}: in {Y} verfällt nichts (Konto ohne Verfall), Rest unverändert', st == 200 and r['verfallAb'] == Y + 1 and k['verfall'] is False
      and k['verfaellt'] == 0 and k['verfallen'] == 0 and k['rest'] == k0['rest'] and k0['verfaellt'] == 5, (r.get('verfallAb'), k))
check(f'… {Y + 1}: Übertrag um den sonst verfallenen Rest höher, Verfall gilt dort wieder', kn['uebertrag'] == k0n['uebertrag'] + 5 and kn['verfall'] is True, (kn, k0n))
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('… Protokoll nennt den ersten Verfall', f'Resturlaub verfällt erstmals am 31.03.{Y + 1}' in log_)
st, r = P.call('hr_einstellungen_save', einst)
check('… Speichern ohne Angabe lässt die Regel unverändert', st == 200 and r['verfallAb'] == Y + 1 and P.call('mitarbeiter_hr')[1]['verfallAb'] == Y + 1)
check('… gilt auch für die Startseite und die Übersicht (Konto ohne Verfall)', next(z for z in P.call(f'hr_uebersicht&jahr={Y}')[1]['zeilen'] if z['id'] == PF)['verfaellt'] == 0)
st, r = P.call('hr_einstellungen_save', {**einst, 'verfallAb': Y})
check(f'verfällt erstmals {Y}: Verfall in {Y} wie ohne Regel', st == 200 and konto_f()['verfaellt'] == 5)
st, r = P.call('hr_einstellungen_save', {**einst, 'verfallAb': None})
check('… zurück auf „jedes Jahr“ (null), Protokoll', st == 200 and r['verfallAb'] is None and konto_f()['verfaellt'] == 5
      and 'Resturlaub verfällt jedes Jahr' in json.dumps(A.call('log')[1], ensure_ascii=False))

# ── Resturlaub verfällt je Mitarbeiter abschaltbar (Verwaltung → Mitarbeiter; Inhaber 03.11.2026, Standard: verfällt) ──
person_f = lambda j=Y: next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={j}')[1]['personen'] if p_['id'] == PF)   # noqa: E731
check('Standard: Resturlaub verfällt (Angabe und Konto)', person_f()['verfall'] is True and konto_f()['verfall'] is True)
k0, k0n = konto_f(), person_f(Y + 1)['konto']
rev = P.call('mitarbeiter_hr')[1]['rev']
falsch = [P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'verfall': w}) for w in ('nein', 0, None)]
check('Verfall nur ja/nein: sonst 422, nichts gespeichert', all(st == 422 and 'Resturlaub verfällt' in r.get('error', '') for st, r in falsch)
      and person_f()['verfall'] is True, [x[0] for x in falsch])
check('… ohne Personalrecht 403', L.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'verfall': False})[0] == 403)
hr(ids['fritz'], verfall=False)
k, kn = konto_f(), person_f(Y + 1)['konto']
check('ohne Verfall: nichts verfällt, der Übertrag bleibt ganz (Rest unverändert)', person_f()['verfall'] is False and k['verfall'] is False
      and k['verfaellt'] == 0 and k['verfallen'] == 0 and k['rest'] == k0['rest'] and k['uebertrag'] == 5, k)
check('… Folgejahr: Übertrag enthält den sonst verfallenen Rest', kn['uebertrag'] == k0n['uebertrag'] + 5 and k0n['uebertrag'] == k0['rest_jahresende'], (kn, k0n))
check('… Protokoll nennt die Änderung', 'Resturlaub verfällt nicht mehr' in json.dumps(A.call('log')[1], ensure_ascii=False))
hr(ids['fritz'], abteilung='Lager')
check('… Speichern ohne Angabe lässt den Verfall unverändert', person_f()['verfall'] is False)
hr(ids['fritz'], verfall=True)
check('… wieder einschalten: verfällt wie vorher, Protokoll', konto_f()['verfaellt'] == 5 and person_f(Y + 1)['konto']['uebertrag'] == k0n['uebertrag']
      and 'Resturlaub verfällt wieder am Verfallstag' in json.dumps(A.call('log')[1], ensure_ascii=False))
# vergangenes Jahr: schon verfallener Übertrag kommt zurück (das Konto wird berechnet, gilt für alle Jahre)
kl = lambda j: next(p_ for p_ in P.call(f'hr_verwaltung&jahr={j}')[1]['personen'] if p_['id'] == PL)['konto']   # noqa: E731
v25, v26 = kl(2025), kl(2026)
hr(ids['lena'], verfall=False)
n25, n26 = kl(2025), kl(2026)
check('ohne Verfall rückwirkend: 2025 nichts verfallen, Rest und Übertrag 2026 um den Verfall höher', v25['verfallen'] > 0 and n25['verfallen'] == 0
      and n25['rest'] == v25['rest'] + v25['verfallen'] and n26['uebertrag'] == v26['uebertrag'] + v25['verfallen'], (v25, n25, v26['uebertrag'], n26['uebertrag']))
hr(ids['lena'], verfall=True)
check('… zurückgesetzt', kl(2025)['verfallen'] == v25['verfallen'])

# ── Schalter „Urlaubsanträge über die Plattform“ (Verwaltung → Urlaub; Inhaber 30.10.2026, Standard an) ──
F = Client('198.51.100.31'); assert F.call('login', {'username': 'fritz', 'password': 'Urlaub-Konto-4711'})[0] == 200
JUN = montag(Y, 6, 2)
check('Standard: Urlaubsanträge eingeschaltet (Start und Verwaltung)', F.call('hr_start')[1]['antraege'] is True and P.call('mitarbeiter_hr')[1]['antraege'] is True)
st, r = F.call('hr_antrag', {'von': iso(JUN), 'bis': iso(JUN + dt.timedelta(days=1))})
check('… Antrag möglich', st == 200, (st, r))
OFFEN_F = r['eintrag']['id']
check('Schalter: ohne Personalrecht 403, ohne Anmeldung 401', L.call('hr_antraege_save', {'an': False})[0] == 403 and E.call('hr_antraege_save', {'an': False})[0] == 403
      and N.call('hr_antraege_save', {'an': False})[0] == 401)
check('Schalter: nur ja/nein (422)', all(P.call('hr_antraege_save', b)[0] == 422 for b in ({}, {'an': 'nein'}, {'an': 0}, {'an': None})))
einst_vorher = dokument('hr-einstellungen')
st, r = P.call('hr_antraege_save', {'an': False})
check('Personalstelle schaltet Urlaubsanträge aus', st == 200 and r['antraege'] is False, (st, r))
check('… Start und Verwaltung melden „aus“', F.call('hr_start')[1]['antraege'] is False and P.call('mitarbeiter_hr')[1]['antraege'] is False)
einst_nachher = dokument('hr-einstellungen')
check('… Sperren, Ferien und Verfallstag bleiben unverändert (nur das Feld antraege, GR-006)',
      {k: v_ for k, v_ in einst_nachher.items() if k not in ('rev', 'antraege')} == {k: v_ for k, v_ in einst_vorher.items() if k not in ('rev', 'antraege')}
      and einst_nachher['antraege'] is False, (einst_vorher, einst_nachher))
st, r = F.call('hr_antrag', {'von': iso(JUN + dt.timedelta(days=3)), 'bis': iso(JUN + dt.timedelta(days=3))})
check('ausgeschaltet: neuer Antrag 409 mit Hinweis auf die Personalstelle (serverseitig, GR-103)', st == 409 and 'nicht über die Plattform' in r.get('error', ''), (st, r))
check('… nichts gespeichert', not [e for e in dokument('hr-abwesenheiten')['eintraege'] if e['person'] == PF and e['von'] == iso(JUN + dt.timedelta(days=3))])
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'K', 'von': iso(JUN + dt.timedelta(days=7)), 'bis': iso(JUN + dt.timedelta(days=7))})
check('… Personalstelle trägt weiter ein', st == 200, (st, r))
check('… offener Antrag lässt sich weiter zurückziehen', F.call('hr_antrag_zurueckziehen', {'id': OFFEN_F})[0] == 200)
check('… Sperren und Ferien speichern schaltet nicht wieder ein', P.call('hr_einstellungen_save', einst)[0] == 200 and F.call('hr_start')[1]['antraege'] is False)
check('… nochmal „aus“: kein doppelter Protokolleintrag', P.call('hr_antraege_save', {'an': False})[0] == 200
      and json.dumps(A.call('log')[1], ensure_ascii=False).count('Urlaubsanträge über die Plattform ausgeschaltet') == 1)
st, r = P.call('hr_antraege_save', {'an': True})
st2, r2 = F.call('hr_antrag', {'von': iso(JUN + dt.timedelta(days=3)), 'bis': iso(JUN + dt.timedelta(days=3))})
check('wieder eingeschaltet: Antrag möglich, Protokoll', st == 200 and r['antraege'] is True and st2 == 200
      and 'Urlaubsanträge über die Plattform eingeschaltet' in json.dumps(A.call('log')[1], ensure_ascii=False), (st2, r2))
assert F.call('hr_antrag_zurueckziehen', {'id': r2['eintrag']['id']})[0] == 200   # keine offenen Anträge für die folgenden Prüfungen

# ── Krankheit zählt nie gegen den Urlaub (Inhaber 30.10.2026) – auch mit „vom Urlaub abgezogen“ aus der Zeiterfassung ──
vorher_k = konto_f()
ab = dokument('hr-abwesenheiten')
ab['eintraege'].append({'id': 'kabzug', 'person': PF, 'art': 'K', 'von': iso(JUN + dt.timedelta(days=8)), 'bis': iso(JUN + dt.timedelta(days=9)),
                        'status': 'genehmigt', 'notiz': '', 'quelle': 'zeiterfassung', 'urlaubAbzug': True})
ab['rev'] = ab.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab)
k = konto_f()
check('Krank (auch „vom Urlaub abgezogen“) ändert das Urlaubskonto nicht', (k['genommen'], k['geplant'], k['rest']) == (vorher_k['genommen'], vorher_k['geplant'], vorher_k['rest']), (vorher_k, k))
check('… Hinweis bleibt für die Personalstelle sichtbar', next(e for e in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e['id'] == 'kabzug')['urlaubAbzug'] is True)

# ── Korrektur melden (Mitarbeiter → Personalstelle, Inhaber 30.10.2026) ──
KF = next(e for e in F.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e['art'] == 'K' and e['von'] == iso(JUN + dt.timedelta(days=7)))
fremd = next(e for e in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e['person'] != PF)
check('Korrektur: ohne Anmeldung 401, nicht im Urlaubsplan 409', N.call('hr_korrektur', {'text': 'Bitte prüfen'})[0] == 401
      and O.call('hr_korrektur', {'text': 'Bitte prüfen'})[0] == 409)
check('Korrektur: Text zu kurz, ungültiges Datum, Ende vor Beginn 422', F.call('hr_korrektur', {'text': 'x'})[0] == 422
      and F.call('hr_korrektur', {'text': 'Bitte prüfen', 'von': f'{Y}-13-01'})[0] == 422
      and F.call('hr_korrektur', {'text': 'Bitte prüfen', 'von': iso(JUN), 'bis': iso(JUN - dt.timedelta(days=1))})[0] == 422)
check('Korrektur: Eintrag einer anderen Person 404', F.call('hr_korrektur', {'text': 'Bitte prüfen', 'eintrag': fremd['id']})[0] == 404)
st, r = F.call('hr_korrektur', {'text': 'Am Tag war ich nicht krank, sondern im Urlaub.', 'von': KF['von'], 'bis': KF['bis'], 'eintrag': KF['id']})
check('Korrektur zu einem eigenen Eintrag gemeldet (offen)', st == 200 and r['meldung']['status'] == 'offen' and r['meldung']['eintrag'] == KF['id'] and r['meldung']['von'] == KF['von'], (st, r))
K1 = r['meldung']['id']
st, r = F.call('hr_korrektur', {'text': 'Mein Übertrag aus dem Vorjahr fehlt.'})
check('Korrektur ohne Zeitraum gemeldet', st == 200 and r['meldung']['von'] is None, (st, r))
K2 = r['meldung']['id']
s_ = F.call(f'hr_start&jahr={Y}')[1]
check('Start: eigene Meldungen (neueste zuerst), keine Zahl für Mitarbeiter ohne Personalrecht', [m['id'] for m in s_['korrekturen']][:2] == [K2, K1] and s_['korrekturenOffen'] is None, s_.get('korrekturen'))
check('Start der Personalstelle: Zahl offener Meldungen', P.call('hr_start')[1]['korrekturenOffen'] == 2)
check('Erledigen: ohne Personalrecht 403', E.call('hr_korrektur_erledigt', {'id': K1})[0] == 403 and L.call('hr_korrektur_erledigt', {'id': K1})[0] == 403)
kv = {m['id']: m for m in P.call(f'hr_verwaltung&jahr={Y}')[1]['korrekturen']}
check('Personalstelle sieht die Meldungen mit Name, Text und Bezug', kv[K1]['name'] == 'Fritz Frist' and 'nicht krank' in kv[K1]['text'] and kv[K1]['eigen'] is False and K2 in kv, kv.get(K1))
st, r = P.call('hr_korrektur_erledigt', {'id': K1, 'antwort': 'Auf Urlaub korrigiert.'})
check('Personalstelle erledigt mit Antwort', st == 200 and r['meldung']['status'] == 'erledigt' and r['meldung']['erledigt']['antwort'] == 'Auf Urlaub korrigiert.', (st, r))
check('… nochmal erledigen 409, unbekannt 404', P.call('hr_korrektur_erledigt', {'id': K1})[0] == 409 and P.call('hr_korrektur_erledigt', {'id': 'kgibtsnicht'})[0] == 404)
m1 = next(m for m in F.call('hr_start')[1]['korrekturen'] if m['id'] == K1)
check('… Mitarbeiter sieht „erledigt“ und die Antwort', m1['status'] == 'erledigt' and m1['erledigt']['antwort'] == 'Auf Urlaub korrigiert.' and 'byId' not in m1['erledigt'], m1)
kd = dokument('hr-korrekturen')
kd['meldungen'].append({'id': 'kpaul', 'person': ids['paul'], 'text': 'Eigene Meldung', 'status': 'offen', 'erfasst': {'t': '2026-10-30T08:00:00Z', 'by': 'Paul Personal', 'byId': ids['paul']}})
kd['rev'] = kd.get('rev', 0) + 1
storage_write('hr-korrekturen', kd)
check('Vier-Augen-Prinzip: eigene Meldung erledigt nicht die Personalstelle selbst (403), eine andere Person schon',
      P.call('hr_korrektur_erledigt', {'id': 'kpaul'})[0] == 403 and next(m for m in P.call('hr_verwaltung')[1]['korrekturen'] if m['id'] == 'kpaul')['eigen'] is True
      and A.call('hr_korrektur_erledigt', {'id': 'kpaul'})[0] == 200)
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Meldung und Erledigung ohne den Text', 'HR: Korrektur gemeldet' in log_ and 'HR: Korrekturmeldung erledigt (Fritz Frist)' in log_ and 'nicht krank' not in log_)
offen_f = 1
while True:
    st, r = F.call('hr_korrektur', {'text': f'Meldung {offen_f}'})
    if st != 200: break
    offen_f += 1
check('höchstens 20 offene Meldungen je Person (429)', st == 429 and offen_f == 20, (st, offen_f))
for m in P.call('hr_verwaltung')[1]['korrekturen']:   # aufräumen: alle offenen erledigen
    if m['status'] == 'offen': assert P.call('hr_korrektur_erledigt', {'id': m['id']})[0] == 200
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['fritz'], aktiv=False)

# ── Oberfläche: Testdaten 2025, Zeiterfassung, Verwaltung (im Browser) ──
fehler = []
# ── E-Mails der Urlaubsverwaltung (Inhaber 03.11.2026): Erinnerung, Monatsübersicht, Steuerberater, Testmodus, Automatik ──
smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
MAIL_HTML = {}   # HTML-Fassungen der Mails, unten im Browser als Bild geprüft (600 px und 390 px)


def mail_html(m_):
    for t_ in m_['msg'].walk():
        if t_.get_content_type() == 'text/html':
            return t_.get_payload(decode=True).decode(t_.get_content_charset() or 'utf-8')
    return ''


uu = {u['username']: u for u in A.call('users')[1]['users']}
for un_, adr_ in (('fritz', 'fritz@example.org'), ('erika', 'erika@example.org')):
    u_ = uu[un_]
    st, r = A.call('user_save', {'id': u_['id'], 'name': u_['name'], 'username': u_['username'], 'role': u_['role'], 'active': u_['active'], 'email': adr_})
    assert st == 200, r
F_AKTIV = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == PF)['aktiv']
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], aktiv=True)   # Fritz für diesen Abschnitt im Urlaubsplan (am Ende wie vorher)
heute_ = dt.date.today()
VOR = (heute_.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
DIES = heute_.replace(day=1)
ym = lambda d: d.strftime('%Y-%m')   # noqa: E731
MON = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']
mtext = lambda d: f'{MON[d.month - 1]} {d.year}'   # noqa: E731
# Urlaub (2 Arbeitstage) und Krankheit im Vormonat für Fritz
u1 = VOR + dt.timedelta(days=9)
while u1.weekday() > 3 or dt.date(u1.year, 1, 1) == u1: u1 += dt.timedelta(days=1)   # Mo–Do, dann zwei Tage am Stück
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'U', 'von': iso(u1), 'bis': iso(u1 + dt.timedelta(days=1))})
assert st == 200, r
U_VOR = r['eintrag']['id']; N_VOR = r['eintrag']['tage']
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'K', 'von': iso(u1 + dt.timedelta(days=7)), 'bis': iso(u1 + dt.timedelta(days=7))})
K_VOR = r['eintrag']['id'] if st == 200 else None
mv = P.call('mitarbeiter_hr')[1]['mail']
check('E-Mails ohne Postfach: Hinweis, Senden 409', mv['postfach'] is False and P.call('hr_monatsuebersicht_senden', {})[0] == 409, mv['postfach'])
konto_ = {'konto': 'intern', 'host': '127.0.0.1', 'port': SMTP_PORT, 'secure': 'none', 'user': 'portal@example.org', 'password': 'Test-Postfach-1',
          'from': 'verwaltung@example.org', 'fromName': 'STAFL Verwaltung', 'replyTo': ''}
st, r = A.call('mail_konto_save', konto_)
assert st == 200, r
mv = P.call('mitarbeiter_hr')[1]['mail']
pp_ = {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}
check('E-Mails: Standard alles aus, Postfach eingerichtet, Empfänger mit Adresse gezählt, Monate Vormonat/laufend',
      mv['einst']['monat']['an'] is False and mv['einst']['steuerberater']['an'] is False and mv['einst']['test']['an'] is False and mv['einst']['steuerberater']['tag'] == 5
      and mv['postfach'] is True and mv['empfaenger'] == 2 and mv['ohneAdresse'] > 0 and mv['monate'] == [ym(VOR), ym(DIES)],
      ({k: mv[k] for k in ('empfaenger', 'ohneAdresse', 'monate')}, [(n_, pp_[uu[n_]['id']]['aktiv']) for n_ in ('fritz', 'erika')], [u_.get('email') for u_ in A.call('users')[1]['users'] if u_['username'] in ('fritz', 'erika')]))
kein = [L.call(a_, b_)[0] for a_, b_ in (('hr_mail_save', {}), ('hr_erinnerung_senden', {}), ('hr_monatsuebersicht_senden', {}), ('hr_steuerberater_senden', {}))]
check('E-Mails: ohne Personalrecht 403 (Einstellungen und alle Knöpfe)', kein == [403] * 4, kein)
falsch_ = [P.call('hr_mail_save', b_)[0] for b_ in ({'test': {'an': True, 'adresse': ''}}, {'test': {'an': False, 'adresse': 'kein-mail'}}, {'steuerberater': {'an': True, 'adresse': ''}},
            {'steuerberater': {'adresse': 'a@example.org, b@example.org'}}, {'steuerberater': {'tag': 29}}, {'steuerberater': {'tag': '5'}}, {'monat': {'an': 'ja'}})]
check('E-Mails: Prüfungen 422 (Testadresse fehlt/ungültig, Steuerberater ohne/mit zwei Adressen, Tag 29 oder Text, ja/nein)', falsch_ == [422] * 7, falsch_)
check('Steuerberater ohne Adresse senden: 409', P.call('hr_steuerberater_senden', {})[0] == 409)
check('Erinnerung ohne verfallenden Resturlaub: 409', P.call('hr_erinnerung_senden', {})[0] == 409)
check('Monatsübersicht: ungültiger oder zukünftiger Monat 422', P.call('hr_monatsuebersicht_senden', {'monat': '2026-13'})[0] == 422
      and P.call('hr_monatsuebersicht_senden', {'monat': ym(DIES + dt.timedelta(days=40))})[0] == 422)
n0 = len(smtp.messages)
st, r = P.call('hr_monatsuebersicht_senden', {})
check('Monatsübersicht auf Knopfdruck (Vormonat): an jeden Mitarbeiter mit Adresse', st == 200 and r['ergebnis']['gesendet'] == 2 and r['ergebnis']['monat'] == ym(VOR), (st, r))
until(lambda: len(smtp.messages) >= n0 + 2)
mm = {m['to'][0]: m for m in smtp.messages[n0:]}
mf = mm.get('fritz@example.org', {})
check('… Inhalt: Urlaub im Vormonat mit Tagen, Stand im Jahr, Link – nie Krankheit', mf.get('subject') == f'Ihr Urlaub im {mtext(VOR)}' and f'{N_VOR} Tage Urlaub' in mf.get('text', '')
      and u1.strftime('%d.%m.') in mf.get('text', '') and 'Resturlaub' in mf.get('text', '') and 'hr.dashboard-stafl.de' in mf.get('text', '')
      and 'rank' not in mf.get('text', '') and 'Hallo Fritz' in mf.get('text', ''), mf.get('text', '')[:400])
check('… Erika ohne Urlaub im Vormonat: „keinen Urlaub“', 'keinen Urlaub' in mm.get('erika@example.org', {}).get('text', ''))
MAIL_HTML['monat'] = mail_html(mf)
check('… Aufbau (Inhaber 03.11.2026): Tabelle des Monats, Urlaubskonto, Jahr auf einen Blick, Knopf und Adresse des Portals',
      all(x_ in MAIL_HTML['monat'] for x_ in (f'Urlaub im {mtext(VOR)}', f'Urlaubskonto {VOR.year}', 'auf einen Blick', 'Zum Urlaubsportal', 'hr.dashboard-stafl.de', '>Jan<', '>Dez<'))
      and all(x_ in mf.get('text', '') for x_ in (f'Urlaubskonto {VOR.year}', 'Resturlaub', 'auf einen Blick', 'Urlaubsportal: https://')), mf.get('text', '')[:600])
# Erinnerung: Verfallstag in 20 Tagen, Fritz mit Übertrag im laufenden Jahr
J = heute_.year
frist_ = min(heute_ + dt.timedelta(days=20), dt.date(J, 12, 31))
if (frist_.month, frist_.day) == (2, 29): frist_ = dt.date(J, 2, 28)
v_ = P.call('mitarbeiter_hr')[1]
assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'uebertragBis': frist_.strftime('%m-%d')})[0] == 200
pf_ = next(p_ for p_ in v_['personen'] if p_['id'] == PF)
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], jahr=J, anspruch=(pf_['jahre'].get(str(J)) or {}).get('anspruch'), uebertrag=6)
kf_ = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == PF)['konto']
mv = P.call('mitarbeiter_hr')[1]['mail']
check('Erinnerung: Vorschau zählt nur Mitarbeiter mit verfallendem Resturlaub', kf_['verfaellt'] > 0 and mv['erinnerung'] == 1, (kf_['verfaellt'], mv['erinnerung']))
n0 = len(smtp.messages)
st, r = P.call('hr_erinnerung_senden', {})
until(lambda: len(smtp.messages) >= n0 + 1)
me_ = smtp.messages[n0]
tage_ = (f"{kf_['verfaellt']:g}".replace('.', ',')) + (' Tag' if kf_['verfaellt'] == 1 else ' Tage')
MAIL_HTML['erinnerung'] = mail_html(me_)
check('Erinnerung gesendet: Betreff mit Verfallstag, Tage im Text', st == 200 and r['ergebnis']['gesendet'] == 1 and me_['to'] == ['fritz@example.org']
      and me_['subject'] == f'Erinnerung: Ihr Resturlaub verfällt am {frist_.strftime("%d.%m.%Y")}' and tage_ in me_['text'], (st, me_.get('subject'), me_.get('text', '')[:300]))
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], jahr=J, anspruch=(pf_['jahre'].get(str(J)) or {}).get('anspruch'), uebertrag=(pf_['jahre'].get(str(J)) or {}).get('uebertrag'))
v_ = P.call('mitarbeiter_hr')[1]
assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'uebertragBis': '03-31'})[0] == 200
# Steuerberater auf Knopfdruck: Excel mit Vormonat und laufendem Monat
st, r = P.call('hr_mail_save', {'steuerberater': {'an': False, 'adresse': 'Kanzlei@Example.org', 'tag': 7}})
check('Steuerberater-Adresse gespeichert (klein geschrieben), Tag 7', st == 200 and r['mail']['einst']['steuerberater']['adresse'] == 'kanzlei@example.org'
      and r['mail']['einst']['steuerberater']['tag'] == 7, r)
n0 = len(smtp.messages)
st, r = P.call('hr_steuerberater_senden', {})
until(lambda: len(smtp.messages) >= n0 + 1)
ms_ = smtp.messages[n0]
xl_ = [t_ for t_ in ms_['msg'].walk() if t_.get_content_type() == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
blaetter = zipfile.ZipFile(io.BytesIO(xl_[0].get_payload(decode=True))).read('xl/workbook.xml').decode() if xl_ else ''
check('Steuerberater: Mail mit Excel (Vormonat und laufender Monat als Blätter)', st == 200 and ms_['to'] == ['kanzlei@example.org'] and len(xl_) == 1
      and xl_[0].get_filename() == f'Urlaub_{ym(VOR)}_bis_{ym(DIES)}.xlsx' and mtext(VOR) in blaetter and mtext(DIES) in blaetter
      and mtext(VOR) in ms_['subject'] and mtext(DIES) in ms_['subject'], (ms_.get('subject'), xl_[0].get_filename() if xl_ else None))
# Testmodus: alles an die Testadresse
st, r = P.call('hr_mail_save', {'test': {'an': True, 'adresse': 'test@example.org'}, 'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 7}})
n0 = len(smtp.messages)
st1, r1 = P.call('hr_monatsuebersicht_senden', {}); st2, r2 = P.call('hr_steuerberater_senden', {})
until(lambda: len(smtp.messages) >= n0 + 3)
tm_ = smtp.messages[n0:]
check('Testmodus: Monatsübersicht und Steuerberater nur an die Testadresse, Betreff nennt den Empfänger', st1 == 200 and st2 == 200 and r1['ergebnis']['test'] is True
      and all(m_['to'] == ['test@example.org'] for m_ in tm_) and any(m_['subject'].startswith('[Test – für Fritz Frist] Ihr Urlaub') for m_ in tm_)
      and any(m_['subject'].startswith('[Test – für Steuerberater]') for m_ in tm_), [m_['subject'] for m_ in tm_])
# Automatik: Einschalten sendet nicht sofort; fällig (Stand zurückgesetzt) genau einmal beim nächsten HR-Aufruf
st, r = P.call('hr_mail_save', {'monat': {'an': True}, 'test': {'an': False, 'adresse': ''}, 'steuerberater': {'an': True, 'adresse': 'kanzlei@example.org', 'tag': 1}})
nx_ = r['mail']['naechste']
check('Automatik an: nächster Versand Monatsübersicht am 1. des nächsten Monats, Steuerberater nächster Monat (Tag 1 schon vorbei)', st == 200
      and nx_['monat'] == iso((DIES + dt.timedelta(days=32)).replace(day=1)) and nx_['steuerberater'] == iso((DIES + dt.timedelta(days=32)).replace(day=1)), nx_)
n0 = len(smtp.messages)
E.call('hr_start'); P.call('mitarbeiter_hr')
check('… kein sofortiger Versand beim Einschalten', len(smtp.messages) == n0)
d_ = dokument('hr-einstellungen'); d_['mail']['monat']['stand'] = '2000-01'; d_['mail']['steuerberater']['stand'] = '2000-01'; d_['rev'] = d_.get('rev', 0) + 1
storage_write('hr-einstellungen', d_)
E.call('hr_start')
until(lambda: len(smtp.messages) >= n0 + 3)
am_ = smtp.messages[n0:]
check('fällig: beim nächsten HR-Aufruf Monatsübersicht an alle und Übersicht an den Steuerberater', len(am_) == 3 and sorted(m_['to'][0] for m_ in am_) == ['erika@example.org', 'fritz@example.org', 'kanzlei@example.org'], [m_['to'] for m_ in am_])
E.call('hr_start'); E.call(f'hr_monat&jahr={Y}&monat=3'); P.call('mitarbeiter_hr')
mv = P.call('mitarbeiter_hr')[1]['mail']
check('… genau einmal je Monat (weitere Aufrufe senden nichts), Stand vermerkt', len(smtp.messages) == n0 + 3 and mv['einst']['monat']['stand'] == ym(VOR)
      and mv['einst']['steuerberater']['stand'] == ym(DIES), (len(smtp.messages) - n0, mv['einst']))
check('Verlauf: automatische und manuelle Versände mit Zahlen', [v_['art'] for v_ in mv['verlauf'][:2]] == ['steuerberater', 'monat'] and mv['verlauf'][0]['wie'] == 'automatisch'
      and mv['verlauf'][1]['gesendet'] == 2 and any(v_['art'] == 'erinnerung' and v_['wie'] == 'manuell' for v_ in mv['verlauf']), mv['verlauf'][:3])
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Einstellungen, Versände (automatisch als System, Testmodus)', 'HR: E-Mail-Einstellungen geändert' in log_ and 'HR: Monatsübersicht (automatisch): 2 gesendet' in log_
      and 'System (automatisch)' in log_ and 'HR: Übersicht an den Steuerberater (Testmodus): 1 gesendet' in log_ and 'HR: Erinnerung „Resturlaub verfällt“: 1 gesendet' in log_)
assert P.call('hr_mail_save', {'monat': {'an': False}, 'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 5}})[0] == 200
# ── Unentschuldigtes Fehlen (F, Inhaber 03.11.2026): nur Personalstelle, E-Mail an den Mitarbeiter mit Urlaubsübersicht ──
up_ = uu['paul']
assert A.call('user_save', {'id': up_['id'], 'name': up_['name'], 'username': up_['username'], 'role': up_['role'], 'active': up_['active'], 'email': 'personal@example.org'})[0] == 200
FT = montag(Y, 5, 3) + dt.timedelta(days=1)   # Dienstag im Mai
kv_ = next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={Y}')[1]['personen'] if p_['id'] == PF)['konto']
n0 = len(smtp.messages)
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'F', 'von': iso(FT), 'bis': iso(FT), 'notiz': 'nicht erschienen'})
F1 = r['eintrag']['id'] if st == 200 else None
check('Unentschuldigt (F) eingetragen, E-Mail an den Mitarbeiter gesendet', st == 200 and r['eintrag']['art'] == 'F' and r['eintrag']['artText'] == 'Unentschuldigt'
      and (r.get('mail') or {}).get('gesendet') is True and r['mail']['an'] == 'fritz@example.org', (st, r))
until(lambda: len(smtp.messages) >= n0 + 1)
mfe = smtp.messages[n0]
check('… Mail: Datum, Bitte um unverzügliche Erklärung per E-Mail, Urlaubsübersicht des Jahres, Antwort geht an die Personalstelle',
      mfe['to'] == ['fritz@example.org'] and mfe['subject'] == f'Abwesenheit am {FT:%d.%m.%Y} – bitte um Rückmeldung' and 'unverzüglich per E-Mail' in mfe['text']
      and f'Ihre Urlaubsübersicht {Y}' in mfe['text'] and APR.strftime('%d.%m.') in mfe['text'] and mfe['msg']['Reply-To'] == 'personal@example.org'
      and 'nicht erschienen' not in mfe['text'] and 'rank' not in mfe['text'], (mfe.get('subject'), mfe['msg']['Reply-To'], mfe.get('text', '')[:500]))
MAIL_HTML['fehlen'] = mail_html(mfe)
check('… Mail als HTML: Bitte hervorgehoben, Urlaubskonto, Urlaubszeiträume, Jahr auf einen Blick, Portal', all(x_ in MAIL_HTML['fehlen'] for x_ in (
      'unverzüglich per E-Mail', f'Ihre Urlaubsübersicht {Y}', f'Ihr Urlaub {Y}', 'auf einen Blick', 'Zum Urlaubsportal')))
kn_ = next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={Y}')[1]['personen'] if p_['id'] == PF)['konto']
check('… zählt nicht gegen den Urlaub', (kn_['genommen'], kn_['geplant'], kn_['rest']) == (kv_['genommen'], kv_['geplant'], kv_['rest']))
mon_ = {p_['id']: p_ for p_ in E.call(f'hr_monat&jahr={Y}&monat={FT.month}')[1]['personen']}
monp_ = {p_['id']: p_ for p_ in P.call(f'hr_monat&jahr={Y}&monat={FT.month}')[1]['personen']}
check('… Personalstelle sieht „F“; Erika (Verwaltung) bekommt Fritz (Lager) nicht (nur eigene Abteilung)', PF not in mon_ and monp_[PF]['tage'].get(str(FT.day)) == 'F',
      (sorted(mon_), monp_[PF]['tage'].get(str(FT.day))))
ub_ = {z['id']: z for z in P.call(f'hr_uebersicht&jahr={Y}')[1]['zeilen']}
check('… Übersicht: Spalte „unentschuldigt“', ub_[PF]['unentschuldigt'] == 1 and ub_[PE]['unentschuldigt'] == 0, ub_[PF].get('unentschuldigt'))
req = urllib.request.Request(B + '/api/?action=hr_export', data=json.dumps({'jahr': Y, 'monate': [FT.month]}).encode(),
                             headers={'Content-Type': 'application/json', 'X-CSRF-Token': P.csrf, 'X-Forwarded-For': P.ip})
wsf = openpyxl.load_workbook(io.BytesIO(P.http.open(req).read()))[f'Mai {Y}']
spF = 31 + 7   # nach den Tagen: U, K, G, F
zf = {wsf.cell(z, 3).value: z for z in range(9, 40) if wsf.cell(z, 3).value}
wf = [wsf.cell(zf['Fritz Frist'], c).value for c in range(4, 35)]
check('… Excel: „F“ am Tag, Legende „Unentschuldigt“, eigene Zählspalte F', wf.count('F') == 1 and wf[FT.day - 1] == 'F' and (wsf['F3'].value, wsf['G3'].value) == ('F', 'Unentschuldigt')
      and wsf.cell(7, spF).value == 'F' and str(wsf.cell(zf['Fritz Frist'], spF).value).startswith('=COUNTIF(') and str(wsf.cell(zf['Fritz Frist'], spF).value).endswith(',"F")'),
      (wf.count('F'), wsf['F3'].value, wsf['G3'].value, wsf.cell(7, spF).value, wsf.cell(zf['Fritz Frist'], spF).value))
n0 = len(smtp.messages)
st, r = P.call('hr_eintrag_save', {'id': F1, 'person': PF, 'art': 'F', 'von': iso(FT), 'bis': iso(FT), 'notiz': 'geändert'})
check('… Ändern eines F-Eintrags sendet keine neue Mail', st == 200 and r.get('mail') is None and len(smtp.messages) == n0, (st, r.get('mail')))
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'F', 'von': iso(FT + dt.timedelta(days=1)), 'bis': iso(FT + dt.timedelta(days=1)), 'mail': False})
F2 = r['eintrag']['id'] if st == 200 else None
check('… ohne Haken „E-Mail“: eingetragen, keine Mail', st == 200 and r.get('mail') is None and len(smtp.messages) == n0, (st, r.get('mail')))
st, r = P.call('hr_eintrag_save', {'person': PL, 'art': 'F', 'von': iso(FT), 'bis': iso(FT)})
F3 = r['eintrag']['id'] if st == 200 else None
check('… Mitarbeiter ohne E-Mail-Adresse: eingetragen, Hinweis statt Mail', st == 200 and r['mail']['gesendet'] is False and 'keine E-Mail-Adresse' in r['mail']['grund'], (st, r.get('mail')))
check('… nur die Personalstelle (Mitarbeiter 403), nie für sich selbst', E.call('hr_eintrag_save', {'person': PF, 'art': 'F', 'von': iso(FT), 'bis': iso(FT)})[0] == 403
      and P.call('hr_eintrag_save', {'person': ids['paul'], 'art': 'F', 'von': iso(FT), 'bis': iso(FT)})[0] == 403)
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('… Protokoll: E-Mail zur Abwesenheit (ohne Notiz)', 'E-Mail zur Abwesenheit an Fritz Frist (Bitte um Erklärung): 1 gesendet' in log_ and 'nicht erschienen' not in log_)
vf_ = P.call('mitarbeiter_hr')[1]['mail']['verlauf'][0]
check('… Verlauf der E-Mails: Art „fehlen“ mit Namen, ohne Inhalt', vf_['art'] == 'fehlen' and vf_['name'] == 'Fritz Frist' and vf_['gesendet'] == 1 and vf_['wie'] == 'manuell'
      and 'nicht erschienen' not in json.dumps(vf_, ensure_ascii=False), vf_)
assert P.call('hr_mail_save', {'test': {'an': True, 'adresse': 'test@example.org'}, 'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 5}})[0] == 200
n0 = len(smtp.messages)
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'F', 'von': iso(FT + dt.timedelta(days=2)), 'bis': iso(FT + dt.timedelta(days=3))})
F4 = r['eintrag']['id'] if st == 200 else None
until(lambda: len(smtp.messages) >= n0 + 1)
check('… Testmodus: nur an die Testadresse, Betreff nennt den Mitarbeiter, Zeitraum „vom … bis …“', st == 200 and r['mail']['test'] is True and r['mail']['an'] == 'test@example.org'
      and smtp.messages[n0]['to'] == ['test@example.org']
      and smtp.messages[n0]['subject'] == f'[Test – für Fritz Frist] Abwesenheit vom {FT + dt.timedelta(days=2):%d.%m.%Y} bis {FT + dt.timedelta(days=3):%d.%m.%Y} – bitte um Rückmeldung',
      (r.get('mail'), smtp.messages[n0].get('subject')))
assert P.call('hr_mail_save', {'test': {'an': False, 'adresse': ''}, 'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 5}})[0] == 200
# ── Jahresplanung (Inhaber 03.11.2026): Einstellungen, Stand je Mitarbeiter, Konflikte, gesammelt genehmigen, Erinnerung,
#    Abschluss mit Jahresübersicht per E-Mail. Planungsjahr = Y (nächstes Jahr); Testdaten in den ersten Novemberwochen von Y ──
v_ = P.call('mitarbeiter_hr')[1]
EINST_ = {'sperren': v_['sperren'], 'ferien': v_['ferien']}
falsch_ = [P.call('hr_einstellungen_save', {**EINST_, 'planung': b_})[0] for b_ in (
    {'start': '10-01', 'stichtag': '10-01', 'unverplantMax': 5, 'vertretungPflicht': True}, {'start': '10-01', 'stichtag': '12-01', 'unverplantMax': -1, 'vertretungPflicht': True},
    {'start': '10-01', 'stichtag': '12-01', 'unverplantMax': 2.5, 'vertretungPflicht': True}, {'start': '10-01', 'stichtag': '12-01', 'unverplantMax': 51, 'vertretungPflicht': True},
    {'start': '10-01', 'stichtag': '12-01', 'unverplantMax': '5', 'vertretungPflicht': True}, {'start': '10-01', 'stichtag': '02-29', 'unverplantMax': 5, 'vertretungPflicht': True},
    {'start': '10-01', 'stichtag': '12-01', 'unverplantMax': 5, 'vertretungPflicht': 'ja'}, {'start': '10-01', 'stichtag': '12-01', 'prozent': 5, 'vertretungPflicht': True}, 'x')]
check('Jahresplanung einstellen: 422 bei gleichem Beginn und Stichtag, unverplanten Tagen −1, 2,5, 51 oder Text, 29.02., ja/nein, Anteil 5 % (Vorversion), kein Objekt',
      falsch_ == [422] * 9, falsch_)
check('… ohne Personalrecht 403', L.call('hr_einstellungen_save', {**EINST_, 'planung': PLAN_STD})[0] == 403)
PLAN_T = {'start': '01-01', 'stichtag': '12-31', 'unverplantMax': 5, 'vertretungPflicht': True}   # Hinweis an jedem Tag des Jahres sichtbar
st, r = P.call('hr_einstellungen_save', {**EINST_, 'planung': PLAN_T})
check('… gespeichert (Antwort und Verwaltung), Protokoll', st == 200 and r['planung'] == {**PLAN_T, 'einzeltageMax': 4} and P.call('mitarbeiter_hr')[1]['planung'] == {**PLAN_T, 'einzeltageMax': 4}
      and 'Jahresplanung eingestellt (ab 01.01., Stichtag 31.12., höchstens 5 Tage unverplant, Vertretung Pflicht, höchstens 4 einzelne Urlaubstage)' in json.dumps(A.call('log')[1], ensure_ascii=False), r.get('planung'))
check('… Speichern ohne Angabe lässt sie unverändert', P.call('hr_einstellungen_save', EINST_)[1]['planung'] == {**PLAN_T, 'einzeltageMax': 4})
st, r = E.call('hr_start')
pl_ = r.get('planung') or {}
check(f'Mitarbeiter: Hinweis Jahresplanung {Y} – Ziel: höchstens 5 Tage unverplant (25 von 30), Stichtag, Stand aus Anträgen', st == 200 and pl_.get('jahr') == Y and pl_.get('ziel') == 25
      and pl_.get('unverplantMax') == 5 and 'prozent' not in pl_
      and pl_.get('anspruch') == 30 and pl_.get('stichtag') == f'{Y - 1}-12-31' and pl_.get('vorbei') is False and pl_['geplant'] == pl_['genehmigt'] + pl_['beantragt']
      and pl_['fehlt'] == max(0, 25 - pl_['geplant']) and pl_['erreicht'] == (pl_['geplant'] >= 25) and r['vertretungPflicht'] is True, pl_)
# Einstellung „höchstens unverplant“: 0 = ganzer Urlaub, mehr als der Anspruch = Ziel 0 (nie negativ); „prozent“ der Vorversion gilt nicht mehr
ziele_ = []
for w_ in (0, 40):
    assert P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_T, 'unverplantMax': w_}})[0] == 200
    ziele_.append(E.call('hr_start')[1].get('planung', {}).get('ziel'))
st, r = P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_T, 'prozent': 80}})
check('… 0 Tage unverplant: Ziel = ganzer Anspruch; 40: Ziel 0; Anteil der Vorversion wird angenommen, gilt aber nicht', ziele_ == [30, 0] and st == 200
      and 'prozent' not in r['planung'] and E.call('hr_start')[1]['planung']['ziel'] == 25, (ziele_, r.get('planung')))
assert P.call('hr_einstellungen_save', {**EINST_, 'planung': PLAN_T})[0] == 200
# Stichtag im geplanten Jahr (Stichtag vor dem Beginn): bis zum nächsten Beginn ist das laufende Jahr das Planungsjahr
HR_PHP = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app', 'api', 'module', 'hr', 'urlaub.php')
PHP_JAHR = ("define('WA_API', true); require $argv[1]; $pe = json_decode($argv[2], true); $o = [];"
            "foreach (json_decode($argv[3], true) as $h) $o[$h] = [hr_planung_jahr($h, $pe), hr_planung_daten($pe, hr_planung_jahr($h, $pe))];"
            "echo json_encode($o);")
def planjahr(pe, tage):
    out = subprocess.run(['php', '-r', PHP_JAHR, HR_PHP, json.dumps(pe), json.dumps(tage)], check=True, capture_output=True, text=True).stdout
    return {k_: (v_[0], v_[1]['start'], v_[1]['stichtag']) for k_, v_ in json.loads(out).items()}
pj_ = planjahr({'start': '10-01', 'stichtag': '01-31'}, ['2026-09-30', '2026-10-01', '2026-12-31', '2027-01-31', '2027-02-01', '2027-09-30', '2027-10-01'])
check('Stichtag 31.01. (Beginn 01.10.): Planungsjahr 2027 vom 01.10.2026 bis 30.09.2027, Stichtag 31.01.2027; davor 2026, danach 2028', pj_ == {
    '2026-09-30': (2026, '2025-10-01', '2026-01-31'), '2026-10-01': (2027, '2026-10-01', '2027-01-31'), '2026-12-31': (2027, '2026-10-01', '2027-01-31'),
    '2027-01-31': (2027, '2026-10-01', '2027-01-31'), '2027-02-01': (2027, '2026-10-01', '2027-01-31'), '2027-09-30': (2027, '2026-10-01', '2027-01-31'),
    '2027-10-01': (2028, '2027-10-01', '2028-01-31')}, pj_)
pj_ = planjahr({'start': '10-01', 'stichtag': '12-31'}, ['2026-09-30', '2026-12-31', '2027-01-15'])
check('… Stichtag nach dem Beginn wie bisher: immer das nächste Jahr, Stichtag im Jahr davor', pj_ == {
    '2026-09-30': (2027, '2026-10-01', '2026-12-31'), '2026-12-31': (2027, '2026-10-01', '2026-12-31'), '2027-01-15': (2028, '2027-10-01', '2027-12-31')}, pj_)
HEUTE_ = dt.date.today(); MORGEN_ = HEUTE_ + dt.timedelta(days=1)
if HEUTE_.year == MORGEN_.year and '02-29' not in (HEUTE_.strftime('%m-%d'), MORGEN_.strftime('%m-%d')):   # Stichtag heute, Beginn morgen
    assert P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_T, 'start': MORGEN_.strftime('%m-%d'), 'stichtag': HEUTE_.strftime('%m-%d')}})[0] == 200
    pl_h = L.call('hr_start')[1].get('planung') or {}   # Lena: Anspruch schon im laufenden Jahr
    jp_h = P.call('hr_planung')[1]
    check('… über die API: Stichtag heute im laufenden Jahr – Hinweis für dieses Jahr, Jahresplanung ohne Jahr zeigt es, Protokoll „im geplanten Jahr“',
          pl_h.get('jahr') == HEUTE_.year and pl_h.get('stichtag') == iso(HEUTE_) and pl_h.get('vorbei') is False and jp_h['jahr'] == HEUTE_.year
          and jp_h['stichtag'] == iso(HEUTE_) and 'im geplanten Jahr' in json.dumps(A.call('log')[1], ensure_ascii=False), (pl_h, jp_h.get('jahr')))
    assert P.call('hr_einstellungen_save', {**EINST_, 'planung': PLAN_T})[0] == 200
check('… nicht im Urlaubsplan: kein Hinweis', O.call('hr_start')[1].get('planung') is None)
N1 = montag(Y, 11, 1); N3 = N1 + dt.timedelta(days=14)   # erste und dritte Novemberwoche (Weihnachtssperre erst ab der letzten)
st, r = F.call('hr_antrag', {'von': iso(N1), 'bis': iso(N1 + dt.timedelta(days=2))})
check('Urlaubsantrag ohne Vertretung (Pflicht): 422', st == 422 and 'Vertretung' in r.get('error', ''), (st, r))
st, r = F.call('hr_antrag', {'von': iso(N1), 'bis': iso(N1 + dt.timedelta(days=2)), 'vertretung': PA})
PA_ = r['eintrag']['id'] if st == 200 else None   # a) Fritz, Vertretung Andre – konfliktfrei
check('… mit Vertretung: gestellt; einziger Hinweis: Andre (ohne Anmeldung) bekommt keine E-Mail – selbst Bescheid geben', st == 200
      and r.get('hinweis') == 'Ihre Vertretung Andre Vierzig bekommt keine E-Mail (keine Adresse hinterlegt) – bitte geben Sie selbst Bescheid.', (st, r.get('hinweis')))
st, r = E.call('hr_antrag', {'von': iso(N1), 'bis': iso(N1 + dt.timedelta(days=1)), 'vertretung': PL})
PB_ = r['eintrag']['id'] if st == 200 else None   # b) Erika, Vertretung Lena – Lena ist dann selbst weg
st, r = P.call('hr_eintrag_save', {'person': PL, 'art': 'U', 'von': iso(N1 + dt.timedelta(days=1)), 'bis': iso(N1 + dt.timedelta(days=1))})
PC_ = r['eintrag']['id'] if st == 200 else None
st, r = F.call('hr_antrag', {'von': iso(N3 + dt.timedelta(days=2)), 'bis': iso(N3 + dt.timedelta(days=2)), 'vertretung': PA})
PE_ = r['eintrag']['id'] if st == 200 else None   # e) Fritz, Vertretung Andre – Andre ist danach selbst weg (Eintrag folgt)
st, r = P.call('hr_eintrag_save', {'person': PA, 'art': 'U', 'von': iso(N3), 'bis': iso(N3 + dt.timedelta(days=4))})
PD0_ = r['eintrag']['id'] if st == 200 else None
st, r = F.call('hr_antrag', {'von': iso(N3), 'bis': iso(N3 + dt.timedelta(days=1)), 'vertretung': PGE})
PD_ = r['eintrag']['id'] if st == 200 else None   # d) Fritz, Vertretung Gerda – Andre (gleiche Abteilung) ist weg
# Vertretungsprüfung (Inhaber 10.11.2026): ist die Vertretung nachweislich weg (genehmigt), wird der Antrag abgelehnt – ohne Grund
st, r = F.call('hr_antrag', {'von': iso(N3 + dt.timedelta(days=3)), 'bis': iso(N3 + dt.timedelta(days=3)), 'vertretung': PA})
check('Vertretung selbst abwesend: Antrag abgelehnt (409), Bitte um andere Vertretung, ohne Grund der Abwesenheit', st == 409
      and f'Andre Vierzig ist in dieser Zeit selbst abwesend ({(N3 + dt.timedelta(days=3)):%d.%m.%Y})' in r.get('error', '') and 'andere Vertretung' in r.get('error', '')
      and 'Urlaub' not in r.get('error', '').split('abwesend')[1], (st, r))
st, r = F.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(N3 + dt.timedelta(days=3)), 'bis': iso(N3 + dt.timedelta(days=3)), 'vertretung': PA}]})
z_ = (r.get('zeitraeume') or [{}])[0]
check('… Vorschau (speichert nichts): Vertretung „abwesend“, derselbe Grund', st == 200 and (z_.get('vertretung') or {}).get('status') == 'abwesend' and z_.get('code') == 409
      and 'selbst abwesend' in (z_.get('fehler') or ''), (st, r))
st, r = F.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(N1 + dt.timedelta(days=14 + 7)), 'bis': iso(N1 + dt.timedelta(days=14 + 7)), 'vertretung': PGE}]})
z_ = (r.get('zeitraeume') or [{}])[0]
check('… Vorschau: Vertretung da', st == 200 and (z_.get('vertretung') or {}).get('status') == 'da' and z_.get('fehler') is None and z_.get('tage') == 1, (st, r))
# Abteilungsgrenze der Vertretungsprüfung (Sicherheitsaudit run-3, Entscheidung des Inhabers 22.11.2026): frei wählbar ist
# als Vertretung nur, wen der Anfragende im Kalender ohnehin sähe – Kollegen der eigenen Abteilung, oder alle mit
# hr.verwalten/hr.uebersicht. Jede andere Person lehnt der Server schon vor der Prüfung ab (422, neutrale Meldung wie bei
# einer unbekannten Person) und liefert kein Feld „vertretung“ – sonst verrieten Status und Text tagegenau den
# Abwesenheitskalender fremder Abteilungen. Abteilungsübergreifend geht es über die feste Vertretung der Personalstelle.
# Andre (Lager) ist am N3+3 abwesend; Fritz ist Lager, Erika und Lena Verwaltung.
VT_ = iso(N3 + dt.timedelta(days=3)); VT_TAG_ = f'{(N3 + dt.timedelta(days=3)):%d.%m.%Y}'
vpr_ = lambda cl, z, **kw: ((cl.call('hr_antrag_pruefen', dict(kw, zeitraeume=[z]))[1].get('zeitraeume') or [{}])[0])   # noqa: E731
vtext_ = lambda z, k='vertretung': ((z.get(k) or {}).get('text') or '')   # noqa: E731
UNGUELTIG_ = 'Bitte eine gültige Vertretung wählen.'
zf_ = vpr_(F, {'von': VT_, 'bis': VT_, 'vertretung': PA})
ze_ = vpr_(E, {'von': VT_, 'bis': VT_, 'vertretung': PA})
check('eigene Abteilung: Status und genaue Tage wie bisher', (zf_.get('vertretung') or {}).get('status') == 'abwesend'
      and f'selbst abwesend ({VT_TAG_})' in vtext_(zf_), zf_)
check('andere Abteilung: 422 „Bitte eine gültige Vertretung wählen.“ – kein Status, kein Name, kein Datum',
      ze_.get('code') == 422 and ze_.get('fehler') == UNGUELTIG_ and ze_.get('vertretung') is None
      and 'Andre' not in json.dumps(ze_, ensure_ascii=False) and VT_TAG_ not in json.dumps(ze_, ensure_ascii=False), ze_)
# Lena ist Verwaltung, Andre Lager: mit dem Recht der Urlaubsübersicht (wie hr.verwalten) ist er wählbar, mit Tagen
lena_rechte_ = lambda g: A.call('user_save', {'id': ids['lena'], 'name': 'Lena Leser', 'role': 'viewer', 'active': True, 'grant': g})[0]   # noqa: E731
assert lena_rechte_(['hr.uebersicht']) == 200
zu_ = vpr_(L, {'von': VT_, 'bis': VT_, 'vertretung': PA})
check('mit Urlaubsübersicht (hr.uebersicht, wie die Personalstelle): auch über die Abteilung hinaus wählbar, mit Tagen',
      (zu_.get('vertretung') or {}).get('status') == 'abwesend' and f'selbst abwesend ({VT_TAG_})' in vtext_(zu_), (zu_, vtext_(zu_)))
assert lena_rechte_([]) == 200
zu0_ = vpr_(L, {'von': VT_, 'bis': VT_, 'vertretung': PA})
check('… Recht entzogen: dieselbe Anfrage wieder 422 ohne Status', zu0_.get('code') == 422 and zu0_.get('fehler') == UNGUELTIG_
      and zu0_.get('vertretung') is None, zu0_)
zz_ = vpr_(E, {'von': VT_, 'bis': VT_, 'vertretung': PL, 'vertretung2': PA})
check('zusätzliche Vertretung aus anderer Abteilung: 422, kein Status – die eigene Abteilung bleibt geprüft',
      zz_.get('code') == 422 and zz_.get('fehler') == 'Bitte eine gültige zusätzliche Vertretung wählen.' and zz_.get('vertretung2') is None
      and (zz_.get('vertretung') or {}).get('status') == 'da', zz_)
FR_ = iso(N1 + dt.timedelta(days=4))   # Freitag – Andre arbeitet Mo–Do: Hinweis, keine Ablehnung
zh_ = vpr_(F, {'von': FR_, 'bis': FR_, 'vertretung': PA})
check('„arbeitet nicht“ in der eigenen Abteilung: Hinweis mit Tagen', (zh_.get('vertretung') or {}).get('status') == 'frei'
      and f'arbeitet an diesen Tagen nicht ({(N1 + dt.timedelta(days=4)):%d.%m.%Y})' in vtext_(zh_), (zh_, vtext_(zh_)))
# Vorplanung nutzt dieselbe Prüfung (hr_vorplanung_pruefen → hr_antrag_zeitraum): auch dort nichts über die
# Abteilungsgrenze hinaus – sonst wären mit 20 Zeilen je Anfrage die Tage des ganzen Personals in einer Antwort abfragbar.
zvr_ = E.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': [
    {'von': VT_, 'bis': VT_, 'vertretung': PA},
    {'von': iso(N3 + dt.timedelta(days=4)), 'bis': iso(N3 + dt.timedelta(days=4)), 'vertretung': PA},
    {'von': iso(N3 + dt.timedelta(days=7)), 'bis': iso(N3 + dt.timedelta(days=7)), 'vertretung': PL}]})
zv_ = zvr_[1].get('zeitraeume') or [{}] * 3
check('Vorplanungs-Vorschau mit mehreren Zeiträumen: jede fremde Abteilung 422 ohne Status, eigene Abteilung mit Status',
      zvr_[0] == 200 and [z_.get('code') for z_ in zv_[:2]] == [422, 422] and all(z_.get('vertretung') is None for z_ in zv_[:2])
      and 'Andre' not in json.dumps(zv_[:2], ensure_ascii=False) and (zv_[2].get('vertretung') or {}).get('status') == 'da', zv_)
st, r = G.call('hr_antrag', {'von': iso(N1 + dt.timedelta(days=7)), 'bis': iso(N1 + dt.timedelta(days=7)), 'vertretung': PA})
PH_ = r['eintrag']['id'] if st == 200 else None   # Gerda beantragt (offen) – Lager wie Fritz, Vertretung nur aus der eigenen Abteilung
st, r = F.call('hr_antrag', {'von': iso(N1 + dt.timedelta(days=7)), 'bis': iso(N1 + dt.timedelta(days=7)), 'vertretung': PGE})
PI_ = r['eintrag']['id'] if st == 200 else None   # Fritz, Vertretung Gerda – sie hat dort einen offenen Antrag
check('Hinweis an den Mitarbeiter: offene Anträge der Vertretung bleiben verborgen (nur Genehmigtes, wie im Kalender)', st == 200
      and r.get('hinweis') == 'Ihre Vertretung Gerda Gleich bekommt keine E-Mail (keine Adresse hinterlegt) – bitte geben Sie selbst Bescheid.', (st, r.get('hinweis')))
st, r = F.call('hr_antrag', {'von': iso(N1 + dt.timedelta(days=4)), 'bis': iso(N1 + dt.timedelta(days=4)), 'vertretung': PA})
PJ_ = r['eintrag']['id'] if st == 200 else None   # Freitag – Andre arbeitet Mo–Do
check('Vertretung in Teilzeit: Hinweis „arbeitet an diesen Tagen nicht“', st == 200 and f'Andre Vierzig arbeitet an diesen Tagen nicht ({(N1 + dt.timedelta(days=4)):%d.%m.%Y})' in (r.get('hinweis') or ''), r.get('hinweis'))
check('Jahresplanung: ohne Recht 403 (Mitarbeiter, Leser)', E.call('hr_planung')[0] == 403 and L.call('hr_planung')[0] == 403)
GI = Client('198.51.100.9'); assert GI.call('login', {'username': 'gina', 'password': 'Genehmigen-Zugang-77'})[0] == 200
check('… auch nicht „Urlaub genehmigen“ ohne Personalstelle (alle Urlaubszeiträume + Kalender verrieten sonst Krankheitstage)', GI.call('hr_planung')[0] == 403
      and GI.call(f'hr_planung&jahr={Y - 1}')[0] == 403)
check('… Personalstelle: Standard ist das nächste Jahr', P.call('hr_planung')[1]['jahr'] == Y)
# Anträge der laufenden Vorplanung stehen für die Personalstelle unter „Jahresplanung“, nicht unter „Anträge“ (hr_jahresplanung_pruefer)
offen_p_ = lambda: P.call(f'hr_verwaltung&jahr={Y}')[1]['offen']   # noqa: E731
zahlen_ = lambda o, s: (s['offen'], s['planungOffen']) == (sum(1 for a_ in o if not a_['planung'] and not a_['eigen']), sum(1 for a_ in o if a_['planung'] and not a_['eigen']))   # noqa: E731
vo_ = offen_p_(); sp_ = P.call('hr_start')[1]; go_ = GI.call('hr_offen')[1]['offen']; sg_ = GI.call('hr_start')[1]
check('Vorplanung: offene Urlaubsanträge des Planungsjahres sind für die Personalstelle „planung“ und zählen am Reiter „Jahresplanung“',
      all(a_['planung'] for a_ in vo_ if a_['id'] in (PA_, PB_, PI_, PJ_)) and sp_['planungOffen'] > 0 and zahlen_(vo_, sp_), (sp_['offen'], sp_['planungOffen']))
check('… nur „Urlaub genehmigen“ (ohne Jahresplanung): alle weiter unter „Anträge“', not any(a_['planung'] for a_ in go_) and sg_['planungOffen'] is None
      and sg_['offen'] == sum(1 for a_ in go_ if not a_['eigen']) > 0, (sg_['offen'], sg_['planungOffen']))
# nicht mehr im Urlaubsplan: die Jahresplanung zeigt nur aktive Mitarbeiter – der offene Antrag muss unter „Anträge“ bleiben
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], aktiv=False)
vi_ = offen_p_()
check('… Mitarbeiter nicht mehr im Urlaubsplan: sein offener Antrag steht wieder unter „Anträge“ und zählt dort',
      [a_['planung'] for a_ in vi_ if a_['id'] in (PI_, PJ_)] == [False, False] and zahlen_(vi_, P.call('hr_start')[1])
      and not any(a_['id'] in (PI_, PJ_) for a_ in P.call(f'hr_planung&jahr={Y}')[1]['antraege']), [(a_['id'], a_['planung']) for a_ in vi_])
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], aktiv=True)
# Stichtag in deutscher Zeit (HR6): 31.12. 23:30 zählt noch zur Vorplanung, 01.01. 00:30 (UTC noch 31.12.) nicht mehr
ab_ = dokument('hr-abwesenheiten'); t_alt_ = {}
for e_ in ab_['eintraege']:
    if e_['id'] in (PI_, PJ_):
        t_alt_[e_['id']] = e_['erfasst']['t']
        e_['erfasst']['t'] = f'{Y - 1}-12-31T22:30:00Z' if e_['id'] == PI_ else f'{Y - 1}-12-31T23:30:00Z'
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
vz_ = {a_['id']: a_['planung'] for a_ in offen_p_()}
check('Stichtag 31.12. in deutscher Zeit: 23:30 noch Vorplanung, 00:30 am 01.01. nicht mehr', (vz_.get(PI_), vz_.get(PJ_)) == (True, False), (vz_.get(PI_), vz_.get(PJ_)))
ab_ = dokument('hr-abwesenheiten')
for e_ in ab_['eintraege']:
    if e_['id'] in t_alt_: e_['erfasst']['t'] = t_alt_[e_['id']]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
st, r, raw_ = P.call(f'hr_planung&jahr={Y}', raw=True)
an_ = {a_['id']: a_ for a_ in r['antraege']}
pp_ = {p_['id']: p_ for p_ in r['personen']}
arten_ = lambda i: [k_['art'] for k_ in an_.get(i, {}).get('konflikte', [])]   # noqa: E731
texte_ = lambda i: ' | '.join(k_['text'] for k_ in an_.get(i, {}).get('konflikte', []))   # noqa: E731
check('Personalstelle: Stand je Mitarbeiter (Ziel: Anspruch weniger 5 unverplante Tage), Stichtag, kein Abschluss', st == 200 and pp_[PE]['ziel'] == 25 and pp_[PF]['ziel'] == 15
      and r['stichtag'] == f'{Y - 1}-12-31' and r['unverplantMax'] == 5 and 'prozent' not in r and r['abschluss'] is None and r['verwalten'] is True, (pp_.get(PF), r.get('stichtag')))
check('… a) Vertretung da, niemand aus der Abteilung weg: konfliktfrei, gesammelt genehmigbar', an_.get(PA_, {}).get('frei') is True and arten_(PA_) == [] and an_[PA_]['vertretung'] == 'Andre Vierzig', an_.get(PA_))
check('… b) Vertretung selbst abwesend (ohne Grund)', arten_(PB_) == ['vertretung'] and 'Lena Leser ist selbst abwesend' in texte_(PB_) and an_[PB_]['frei'] is False, texte_(PB_))
check('… d) gleiche Abteilung gleichzeitig weg', 'abteilung' in arten_(PD_) and 'Gleichzeitig weg: Andre Vierzig' in texte_(PD_), texte_(PD_))
check('… e) Vertretung selbst abwesend, nicht doppelt als Abteilung', arten_(PE_) == ['vertretung'] and 'Andre Vierzig ist selbst abwesend' in texte_(PE_), texte_(PE_))
check('… Personalstelle sieht auch offene Anträge der Vertretung als Konflikt; Teilzeit-Vertretung', 'Gerda Gleich ist selbst abwesend' in texte_(PI_)
      and 'Andre Vierzig arbeitet an diesen Tagen nicht' in texte_(PJ_) and an_[PJ_]['frei'] is False, (texte_(PI_), texte_(PJ_)))
check('… genehmigte Einträge der Personalstelle ohne Vertretung: kein Konflikt „keine Vertretung“', 'Keine Vertretung' not in texte_(PC_) and an_[PC_]['status'] == 'genehmigt', texte_(PC_))
check('… alte offene Anträge ohne Vertretung: Konflikt „Keine Vertretung angegeben“', any(a_['status'] == 'beantragt' and any(k_['text'] == 'Keine Vertretung angegeben' for k_ in a_['konflikte']) for a_ in r['antraege']))
check('… nie Gründe oder Notizen anderer Abwesenheiten (Krankheit)', 'Arztbesuch' not in raw_ and '"K"' not in raw_ and 'Krank' not in raw_)
check('… Zahlen passen zur Liste („Ziel erreicht“ nur mit Anspruch im Jahr)', r['zahlen']['frei'] == sum(1 for a_ in r['antraege'] if a_['frei']) and r['zahlen']['offen'] == sum(1 for a_ in r['antraege'] if a_['status'] == 'beantragt')
      and r['zahlen']['erinnern'] == sum(1 for p_ in r['personen'] if not p_['erreicht'] and p_['adresse'])
      and r['zahlen']['personen'] == sum(1 for p_ in r['personen'] if p_['anspruch'] > 0) and r['zahlen']['erreicht'] == sum(1 for p_ in r['personen'] if p_['anspruch'] > 0 and p_['erreicht']), r['zahlen'])
# gesammelt genehmigen: nur konfliktfreie, nie die eigenen (Gina vorübergehend im Urlaubsplan mit eigenem Antrag)
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['gina'], aktiv=True, abteilung='Verwaltung')   # ohne Abteilung wäre keine Vertretung wählbar
st, r = GI.call('hr_antrag', {'von': iso(N1 + dt.timedelta(days=7)), 'bis': iso(N1 + dt.timedelta(days=7)), 'vertretung': PE})
PG_ = r['eintrag']['id'] if st == 200 else None
falsch_ = [L.call('hr_planung_freigeben', {'jahr': Y, 'ids': [PA_]})[0], P.call('hr_planung_freigeben', {'jahr': Y, 'ids': []})[0], P.call('hr_planung_freigeben', {'jahr': Y, 'ids': 'x'})[0],
           P.call('hr_planung_freigeben', {'jahr': Y, 'ids': ['a b']})[0], P.call('hr_planung_freigeben', {'jahr': 1999, 'ids': [PA_]})[0] >= 400]
check('Gesammelt genehmigen: ohne Recht 403, ohne/ungültige Anträge 422, ungültiges Jahr abgelehnt', falsch_ == [403, 422, 422, 422, True], falsch_)
st, r = GI.call('hr_planung_freigeben', {'jahr': Y, 'ids': [PA_, PD_, PG_, 'agibtsnicht']})
weg_ = {w_['id']: w_['grund'] for w_ in r.get('uebersprungen', [])}
check('… genehmigt nur den konfliktfreien; Konflikt, eigener Antrag und Unbekanntes bleiben', st == 200 and r['genehmigt'] == [PA_]
      and weg_ == {PD_: 'Konflikt', PG_: 'eigener Antrag', 'agibtsnicht': 'nicht gefunden'}, (st, r))
e_ = next(x_ for x_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if x_['id'] == PA_)
check('… Entscheidung „Jahresplanung“ mit Namen, Protokoll', e_['status'] == 'genehmigt' and e_['entscheidung']['grund'] == f'Jahresplanung {Y}' and e_['entscheidung']['by'] == 'Gina Genehmigt'
      and f'Jahresplanung {Y}: 1 Urlaubsantrag gesammelt genehmigt' in json.dumps(A.call('log')[1], ensure_ascii=False), e_.get('entscheidung'))
check('… nochmals: schon entschieden', GI.call('hr_planung_freigeben', {'jahr': Y, 'ids': [PA_]})[1]['uebersprungen'] == [{'id': PA_, 'grund': 'nicht offen'}])
A.call('hr_eintrag_save', {'id': PG_, 'stornieren': True})   # Gina ist bei Paul nicht „eigen“, aber Administrator reicht
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['gina'], aktiv=False)
# Erinnerung: an alle mit Adresse, die das Ziel noch nicht erreicht haben (Fritz, Erika)
check('Erinnerung Jahresplanung: ohne Personalrecht 403', GI.call('hr_planung_erinnern', {'jahr': Y})[0] == 403 and L.call('hr_planung_erinnern', {'jahr': Y})[0] == 403)
n0 = len(smtp.messages)
st, r = P.call('hr_planung_erinnern', {'jahr': Y})
until(lambda: len(smtp.messages) >= n0 + 2)
pm_ = {m_['to'][0]: m_ for m_ in smtp.messages[n0:]}
mfp_ = pm_.get('fritz@example.org', {})
check('… an Fritz und Erika: Stichtag, Ziel, was fehlt, Vertretung, bisherige Zeiträume mit Vertretung', st == 200 and r['ergebnis']['gesendet'] == 2 and r['ergebnis']['ohneAdresse'] > 0
      and set(pm_) == {'fritz@example.org', 'erika@example.org'} and mfp_.get('subject') == f'Bitte planen Sie Ihren Urlaub {Y} bis zum 31.12.{Y - 1}'
      and 'es fehlen noch' in mfp_.get('text', '') and 'Vertretung' in mfp_.get('text', '') and 'Andre Vierzig' in mfp_.get('text', '')
      and 'höchstens 5 Tage dürfen unverplant bleiben, also mindestens 15 von 20 Tagen' in mfp_.get('text', '') and '90 %' not in mfp_.get('text', '')
      and 'Liegt keine Planung vor, plant die Personalstelle Ihren Urlaub.' in mfp_.get('text', ''), (st, r, mfp_.get('text', '')[:500]))
check('… nennt den Weg (Schalter „Vorplanung“, alle Zeiträume auf einmal) und die Regeln; ohne feste Vertretung „wählen Sie“',
      'den Schalter „Vorplanung“ einschalten und alle Zeiträume' in mfp_.get('text', '') and 'höchstens 4 einzelne Urlaubstage, der übrige Urlaub möglichst zusammenhängend' in mfp_.get('text', '')
      and 'am Stück höchstens' in mfp_.get('text', '') and 'Wählen Sie für jeden Zeitraum eine Vertretung aus.' in mfp_.get('text', '')
      and 'Ihre Vertretung ist' not in mfp_.get('text', ''), mfp_.get('text', '')[:900])
MAIL_HTML['planung'] = mail_html(mfp_)
# Abschluss: Jahresübersicht an alle mit Adresse, Hinweis bei den Mitarbeitern verschwindet; wieder öffnen
falsch_ = [GI.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': True})[0], P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': 'ja'})[0],
           P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': False})[0]]
check('Abschluss: ohne Personalrecht 403, ja/nein 422, Öffnen ohne Abschluss 409', falsch_ == [403, 422, 409], falsch_)
n0 = len(smtp.messages)
st, r = P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': True})
until(lambda: len(smtp.messages) >= n0 + 2)
jm_ = {m_['to'][0]: m_ for m_ in smtp.messages[n0:]}
jf_ = jm_.get('fritz@example.org', {})
check('… abgeschlossen: Jahresübersicht an Fritz und Erika (genehmigter Zeitraum mit Vertretung, Konto, Jahr auf einen Blick)', st == 200 and r['ergebnis']['gesendet'] == 2
      and jf_.get('subject') == f'Ihre Urlaubsplanung {Y}' and f'{N1:%d.%m.%Y}' in jf_.get('text', '') and 'Vertretung: Andre Vierzig' in jf_.get('text', '')
      and 'auf einen Blick' in jf_.get('text', '') and 'Noch nicht verplant' in jf_.get('text', ''), (st, r, jf_.get('text', '')[:600]))
MAIL_HTML['jahresuebersicht'] = mail_html(jf_)
check('… danach keine Erinnerung mehr (409), auch nicht für vergangene Jahre', P.call('hr_planung_erinnern', {'jahr': Y})[0] == 409
      and P.call('hr_planung_erinnern', {'jahr': Y - 2})[0] == 409)
check('… noch offene Anträge stehen nach dem Abschluss wieder unter „Anträge“', not any(a_['planung'] for a_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['offen'])
      and P.call('hr_start')[1]['planungOffen'] == 0)
check('… Hinweis bei den Mitarbeitern weg, Zusammenfassung zeigt den Abschluss, doppelt 409', E.call('hr_start')[1].get('planung') is None
      and P.call('hr_planung')[1]['abschluss']['by'] == 'Paul Personal' and P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': True})[0] == 409)
n0 = len(smtp.messages)
st, r = P.call('hr_planung_uebersicht_senden', {'jahr': Y, 'person': PF})
until(lambda: len(smtp.messages) >= n0 + 1)
check('Jahresübersicht einzeln erneut senden (nur Fritz); ohne Recht 403', st == 200 and r['ergebnis']['gesendet'] == 1 and smtp.messages[n0]['to'] == ['fritz@example.org']
      and GI.call('hr_planung_uebersicht_senden', {'jahr': Y})[0] == 403, (st, r))
st, r = P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': False})
check('… ohne Jahr gilt das Planungsjahr (schon offen: 409)', P.call('hr_planung_abschluss', {'abgeschlossen': False})[0] == 409)
check('… wieder geöffnet: Hinweis wieder da, keine Mail', st == 200 and r['ergebnis'] is None and E.call('hr_start')[1].get('planung', {}).get('jahr') == Y)
log_ = json.dumps(A.call('log')[1], ensure_ascii=False)
mv_ = P.call('mitarbeiter_hr')[1]['mail']['verlauf']
check('Protokoll und Verlauf: Erinnerung, Abschluss, Jahresübersicht, wieder geöffnet', all(x_ in log_ for x_ in (f'Erinnerung Jahresplanung {Y}: 2 gesendet', f'Jahresplanung {Y} abgeschlossen',
      f'Jahresübersicht {Y}: 2 gesendet', f'Jahresplanung {Y} wieder geöffnet'))
      and [(v2_['art'], v2_.get('jahr')) for v2_ in mv_[:3]] == [('jahresuebersicht', Y), ('jahresuebersicht', Y), ('planung', Y)], [(v2_['art'], v2_.get('jahr')) for v2_ in mv_[:3]])
for id_ in (PA_, PB_, PC_, PD0_, PD_, PE_, PH_, PI_, PJ_):
    if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
assert P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_STD, 'vertretungPflicht': False}})[0] == 200   # spätere Antragstests ohne Vertretung

# ── Vorplanung (Inhaber 10.11.2026): Schalter „Vorplanung“ – mehrere Zeiträume auf einmal, jede Zeile wie ein Antrag geprüft,
#    alle oder keiner; höchstens einzeltageMax einzelne Urlaubstage (Hinweis und Konflikt, keine Sperre; Fr + Mo zusammenhängend);
#    ab hier mit der Sonderregelung Dezember (Betriebsurlaub 24./31.12., eigener Abschnitt unten) ──
SP_EIGEN = [s_ for s_ in EINST_['sperren'] if not (s_['von'] <= f'{Y + 1}-12-31' and s_['bis'] >= f'{Y}-12-24')]   # eigene Dezember-Sperren der Tests weg
EINST_VP = {'sperren': SP_EIGEN, 'ferien': EINST_['ferien']}
falsch_ = [P.call('hr_einstellungen_save', {**EINST_VP, 'planung': {**PLAN_T, 'einzeltageMax': w_}})[0] for w_ in (-1, 51, 2.5, '4', None)]
check('Einzelne Urlaubstage einstellen: 422 bei -1, 51, 2,5, Text, leer', falsch_ == [422] * 5, falsch_)
st, r = P.call('hr_einstellungen_save', {**EINST_VP, 'planung': {**PLAN_T, 'einzeltageMax': 2}, 'schliesstage': True})
check('… höchstens 2 gespeichert, Protokoll', st == 200 and r['planung']['einzeltageMax'] == 2 and 'höchstens 2 einzelne Urlaubstage' in json.dumps(A.call('log')[1], ensure_ascii=False), r.get('planung'))
st, r = F.call('hr_start')
check('Mitarbeiter: Angaben zur Vorplanung (Jahr, Stichtag, Ziel, Einzeltage, höchstens 20 Zeiträume) und Schließtage', st == 200
      and r['vorplanung'] == {'jahr': Y, 'stichtag': f'{Y - 1}-12-31', 'unverplantMax': 5, 'einzeltageMax': 2, 'max': 20}
      and {f'{Y}-12-24', f'{Y}-12-31'} <= set(r['schliesstage']) and 'Betrieb geschlossen' in r['schliesstage'][f'{Y}-12-24'], (r.get('vorplanung'), r.get('schliesstage')))
SL = [d_ for d_ in (dt.date(Y, 12, 24), dt.date(Y, 12, 31)) if d_.weekday() < 5]   # 24.12. und 31.12. fallen auf denselben Wochentag
BU_F = 0.5 * len(SL)                                                                   # Betriebsurlaub Fritz (Mo–Fr)
st, r = F.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': []})
st0 = r.get('stand') or {}
check('Vorschau ohne Zeitraum: nur der Stand (Ziel, Einzeltage, Betriebsurlaub 24./31.12. schon enthalten – nichts einzuplanen)', st == 200 and r['zeitraeume'] == []
      and st0.get('jahr') == Y and st0.get('ziel') == 15 and st0.get('einzeltageMax') == 2 and st0.get('betriebsurlaub') == BU_F and 'schliesstageOffen' not in st0, (st, r))
W2, W3, W4 = montag(Y, 7, 2), montag(Y, 7, 3), montag(Y, 7, 4)
VP_WOCHE = {'von': iso(W2), 'bis': iso(W2 + dt.timedelta(days=4)), 'vertretung': PGE}                    # 5 Tage am Stück
VP_FR, VP_MO = ({'von': iso(W3 + dt.timedelta(days=4)), 'bis': iso(W3 + dt.timedelta(days=4)), 'vertretung': PGE},
                {'von': iso(W4), 'bis': iso(W4), 'vertretung': PGE})                                      # Freitag + Montag = zusammenhängend
VP_EIN = [{'von': iso(d_), 'bis': iso(d_), 'vertretung': PGE} for d_ in (W3 + dt.timedelta(days=1), W4 + dt.timedelta(days=2), montag(Y, 7, 1) + dt.timedelta(days=2))]
st, r = P.call('hr_eintrag_save', {'person': PA, 'art': 'U', 'von': iso(W4 + dt.timedelta(days=1)), 'bis': iso(W4 + dt.timedelta(days=1))})
VP_ANDRE = r['eintrag']['id'] if st == 200 else None   # Andre genehmigt abwesend (Dienstag Woche 4 – an keinem Tag der Vorplanung unten)
n_vor = len(F.call(f'hr_start&jahr={Y}')[1]['eintraege'])
schlecht_ = [VP_WOCHE, {**VP_WOCHE, 'von': iso(W2 + dt.timedelta(days=2)), 'bis': iso(W2 + dt.timedelta(days=2))},   # überschneidet Zeile 1
             {'von': f'{Y + 1}-01-12', 'bis': f'{Y + 1}-01-12', 'vertretung': PGE},                                        # Folgejahr
             {'von': iso(W3 + dt.timedelta(days=2)), 'bis': iso(W3 + dt.timedelta(days=2))},                              # ohne Vertretung
             {'von': iso(W4 + dt.timedelta(days=1)), 'bis': iso(W4 + dt.timedelta(days=1)), 'vertretung': PA}]            # Vertretung abwesend
st, r = F.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': schlecht_})
z_ = r.get('zeitraeume') or [{}] * 5
check('Vorschau Vorplanung: je Zeile Tage und Prüfung (gültig, Überschneidung, Folgejahr, ohne Vertretung, Vertretung abwesend)', st == 200
      and z_[0]['fehler'] is None and z_[0]['tage'] == 5 and z_[0]['vertretung']['status'] == 'da'
      and 'Überschneidet sich' in (z_[1]['fehler'] or '') and f'Die Vorplanung gilt für {Y}' in (z_[2]['fehler'] or '')
      and 'Vertretung' in (z_[3]['fehler'] or '') and z_[4]['vertretung']['status'] == 'abwesend' and 'selbst abwesend' in (z_[4]['fehler'] or ''), z_)
check('… Stand zählt nur gültige Zeilen, gespeichert wird nichts', r['stand']['geplant'] == st0['geplant'] + 5 and len(F.call(f'hr_start&jahr={Y}')[1]['eintraege']) == n_vor,
      (r.get('stand'), st0))
falsch_ = [F.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': [VP_WOCHE] * 21})[0], F.call('hr_antrag_pruefen', {'zeitraeume': [VP_WOCHE, VP_FR]})[0],
           F.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': 'x'})[0], F.call('hr_antrag_pruefen', {'art': 'G', 'vorplanung': True, 'zeitraeume': [VP_WOCHE]})[0],
           F.call('hr_vorplanung', {'zeitraeume': []})[0], F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(W2), 'bis': iso(W2 - dt.timedelta(days=1))}]})[0]]
check('… Grenzen: mehr als 20 Zeiträume, mehrere ohne Vorplanung, kein Liste, Gleittage, leer, Ende vor Beginn (alle 422)', falsch_ == [422] * 6, falsch_)
check('… ohne Anmeldung 401, nicht im Urlaubsplan 409', N.call('hr_vorplanung', {'zeitraeume': [VP_WOCHE]})[0] == 401
      and O.call('hr_vorplanung', {'zeitraeume': [VP_WOCHE]})[0] == 409 and O.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': []})[0] == 409)
st, r = F.call('hr_vorplanung', {'zeitraeume': schlecht_})
check('Vorplanung mit fehlerhaften Zeilen: 422 „… es wurde nichts beantragt“ mit Ergebnis je Zeile, nichts gespeichert', st == 422
      and r.get('error') == '4 Zeiträume sind nicht in Ordnung – es wurde nichts beantragt.' and len(r.get('zeitraeume', [])) == 5
      and len(F.call(f'hr_start&jahr={Y}')[1]['eintraege']) == n_vor, (st, r.get('error')))
assert P.call('hr_antraege_save', {'an': False})[0] == 200
check('Vorplanung bei ausgeschalteten Urlaubsanträgen: 409', F.call('hr_vorplanung', {'zeitraeume': [VP_WOCHE]})[0] == 409)
assert P.call('hr_antraege_save', {'an': True})[0] == 200
ALLE_VP = [VP_WOCHE, VP_FR, VP_MO, *VP_EIN]
st, r = F.call('hr_vorplanung', {'zeitraeume': ALLE_VP, 'notiz': 'Vorplanung'})
VP_IDS = [e_['id'] for e_ in r.get('eintraege', [])]
check(f'Vorplanung: {len(ALLE_VP)} Zeiträume auf einmal beantragt (offen, Quelle Vorplanung)', st == 200 and len(VP_IDS) == len(ALLE_VP)
      and all(e_['status'] == 'beantragt' for e_ in r['eintraege']) and [e_['tage'] for e_ in r['eintraege']] == [5, 1, 1, 1, 1, 1]
      and all(e_.get('quelle') == 'vorplanung' for e_ in r['eintraege'] if 'quelle' in e_), (st, r.get('error'), [e_.get('tage') for e_ in r.get('eintraege', [])]))
stv_ = r.get('stand') or {}
check('… Einzeltage: nur die drei einzelnen Tage (nicht Fr + Mo), Hinweis über der Grenze; Stand + 10 Tage', sorted(stv_.get('einzeltage', [])) == sorted(z_['von'] for z_ in VP_EIN)
      and 'Sie haben 3 einzelne Urlaubstage geplant – vorgesehen sind höchstens 2' in (r.get('hinweis') or '') and stv_.get('geplant') == st0['geplant'] + 10, (stv_, r.get('hinweis')))
check('… Protokoll mit Zahl und Zeiträumen', f'Vorplanung {Y} beantragt – {len(ALLE_VP)} Zeiträume' in json.dumps(A.call('log')[1], ensure_ascii=False))
k_ = F.call(f'hr_start&jahr={Y}')[1]['konto']
check('Konto: 10 Tage beantragt, Betriebsurlaub 24./31.12. automatisch enthalten', k_['beantragt'] == 10 and k_['betriebsurlaub'] == BU_F, k_)
st, r = F.call('hr_antrag', {'von': iso(montag(Y, 7, 1)), 'bis': iso(montag(Y, 7, 1)), 'vertretung': PGE})   # Montag vor dem einzelnen Mittwoch
VP_NOCH = r['eintrag']['id'] if st == 200 else None
check('Einzelner Antrag danach: Hinweis „… 4 einzelne Urlaubstage … höchstens 2“ (kein Fehler)', st == 200 and 'sind damit 4 einzelne Urlaubstage geplant' in (r.get('hinweis') or ''), (st, r))
pl_ = P.call(f'hr_planung&jahr={Y}')[1]
an_ = {a_['id']: a_ for a_ in pl_['antraege']}
arten_ = lambda i: [k_['art'] for k_ in an_.get(i, {}).get('konflikte', [])]   # noqa: E731
pf_ = next(p_ for p_ in pl_['personen'] if p_['id'] == PF)
check('Jahresplanung: Konflikt „Einzeltage“ nur an den einzelnen Tagen, Stand der Person mit Einzeltagen', pl_['einzeltageMax'] == 2 and len(pf_['einzeltage']) == 4
      and arten_(VP_IDS[0]) == []
      and all('einzeltage' in arten_(i_) for i_ in VP_IDS[3:6] + [VP_NOCH]) and not any('einzeltage' in arten_(i_) for i_ in VP_IDS[:3])
      and 'Einzelner Urlaubstag – in der Vorplanung 4 einzelne Tage (höchstens 2' in ' '.join(k_['text'] for k_ in an_[VP_IDS[3]]['konflikte']),
      ([arten_(i_) for i_ in VP_IDS + [VP_NOCH]], pf_.get('einzeltage')))
for id_ in (*VP_IDS, VP_NOCH, VP_ANDRE):
    if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})

# ── Betriebsurlaub 24./31.12. (Inhaber 10.11.2026: verpflichtend, nicht je Mitarbeiter wählbar): automatisch je ½ Urlaubstag,
#    nichts gespeichert; kein Antrag nötig, in längeren Anträgen nicht doppelt; nicht bei Krankheit; Excel; abschaltbar ──
kb_ = F.call(f'hr_start&jahr={Y}')[1]['konto']
check(f'Konto: Betriebsurlaub {BU_F:g} Tag(e) automatisch als geplant – ohne Eintrag', kb_['betriebsurlaub'] == BU_F
      and not any(e_['von'] in [iso(d_) for d_ in SL] for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e_['status'] in ('beantragt', 'genehmigt')), kb_)
if SL:
    st, r = F.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(SL[0]), 'bis': iso(SL[0])}]})
    check('Antrag nur für 24.12./31.12.: nicht nötig – Vorschau, Antrag und Vorplanung 422 „Betrieb geschlossen“',
          'Betrieb geschlossen' in (((r.get('zeitraeume') or [{}])[0]).get('fehler') or '') and F.call('hr_antrag', {'von': iso(SL[0]), 'bis': iso(SL[0]), 'vertretung': PGE})[0] == 422
          and F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(SL[-1]), 'bis': iso(SL[-1]), 'vertretung': PGE}]})[0] == 422, r)
    ZW = [dt.date(Y, 12, 27) + dt.timedelta(days=i_) for i_ in range(5)]
    n_zw = sum(1 for d_ in ZW if d_.weekday() < 5 and d_ not in SL)
    st, r = F.call('hr_antrag', {'von': iso(ZW[0]), 'bis': iso(ZW[-1]), 'vertretung': PGE})
    BU_ANTRAG = r['eintrag']['id'] if st == 200 else None
    check(f'Antrag 27.–31.12.: {n_zw} Tage – der 31.12. zählt nicht doppelt, Betriebsurlaub bleibt', st == 200 and r['eintrag']['tage'] == n_zw
          and r['konto']['betriebsurlaub'] == BU_F and r['konto']['beantragt'] == kb_['beantragt'] + n_zw, (st, r.get('error'), r.get('eintrag', {}).get('tage')))
    # krank am 24.12.: dort kein Betriebsurlaub
    st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'K', 'von': iso(SL[0]), 'bis': iso(SL[0])})
    BU_K = r['eintrag']['id'] if st == 200 else None
    ke_ = E.call(f'hr_start&jahr={Y}')[1]['konto']
    check('Krank am 24.12.: kein Betriebsurlaub an diesem Tag', ke_['betriebsurlaub'] == 0.5 * (len(SL) - 1), ke_)
    req = urllib.request.Request(B + '/api/?action=hr_export', data=json.dumps({'jahr': Y, 'monate': [12]}).encode(),
                                 headers={'Content-Type': 'application/json', 'X-CSRF-Token': P.csrf, 'X-Forwarded-For': P.ip})
    xl_ = P.http.open(req).read()
    wsf_ = openpyxl.load_workbook(io.BytesIO(xl_))[f'Dezember {Y}']
    wsw_ = openpyxl.load_workbook(io.BytesIO(xl_), data_only=True)[f'Dezember {Y}']
    zl_ = {wsw_.cell(z, 3).value: z for z in range(9, 40) if wsw_.cell(z, 3).value}
    spU_ = 3 + 31 + 1
    check('Export Dezember: Betriebsurlaub als U für alle (Summe ½ je Tag, Formel zieht ½ ab), Krank bleibt K, Hinweis in der Legende',
          all(wsw_.cell(zl_['Fritz Frist'], 3 + d_.day).value == 'U' for d_ in SL) and wsw_.cell(zl_['Fritz Frist'], spU_).value == BU_F
          and wsw_.cell(zl_['Erika Editor'], 3 + SL[0].day).value == 'K' and '-0.5*COUNTIF(' in str(wsf_.cell(zl_['Fritz Frist'], spU_).value)
          and 'Betrieb geschlossen' in str(wsw_['K5'].value), (wsw_.cell(zl_['Fritz Frist'], spU_).value, wsw_['K5'].value))
    # abschaltbar (Verwaltung → Urlaub): dann zählt der 31.12. im Antrag wieder, kein Betriebsurlaub, Weihnachtssperre bis 24.12.
    falsch_ = P.call('hr_einstellungen_save', {**EINST_VP, 'schliesstage': 'ja'})
    check('Sonderregelung Dezember: nur ja/nein (422)', falsch_[0] == 422, falsch_)
    st, r = P.call('hr_einstellungen_save', {**EINST_VP, 'schliesstage': False})
    ea_ = {e_['id']: e_ for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege']}
    check('… ausgeschaltet: kein Betriebsurlaub, Antrag zählt alle Tage, Weihnachtssperre bis 24.12., Protokoll', st == 200 and r['schliesstage'] is False
          and F.call(f'hr_start&jahr={Y}')[1]['konto']['betriebsurlaub'] == 0 and ea_[BU_ANTRAG]['tage'] == n_zw + len([d_ for d_ in SL if d_ in ZW])
          and any(s_['bis'] == f'{Y}-12-24' for s_ in r['sperrenAuto']) and F.call('hr_start')[1]['schliesstage'] == {}
          and 'Sonderregelung Dezember (24.12./31.12. je ½ Urlaubstag) ausgeschaltet' in json.dumps(A.call('log')[1], ensure_ascii=False), r.get('sperrenAuto'))
    st, r = P.call('hr_einstellungen_save', {**EINST_VP, 'schliesstage': True})
    check('… wieder eingeschaltet: Weihnachtssperre bis 23.12., Betriebsurlaub wieder da', st == 200 and r['schliesstage'] is True
          and any(s_['bis'] == f'{Y}-12-23' for s_ in r['sperrenAuto']) and F.call(f'hr_start&jahr={Y}')[1]['konto']['betriebsurlaub'] == BU_F, r.get('sperrenAuto'))
    for id_ in (BU_ANTRAG, BU_K):
        if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
assert P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_STD, 'vertretungPflicht': False}})[0] == 200

# ── Genug Urlaubstage? (Inhaber 10.11.2026): reicht es nicht, nur mit „Trotzdem absenden“ – bis zur Grenze der Personalstelle;
#    darüber immer abgelehnt (auch ohne Oberfläche). Die Personalstelle selbst trägt weiter ein. ──
def freie_wochen(ab, wochen, *clients):
    """Erster Montag ab „ab“, an dem die Personen der Clients in den nächsten Wochen nichts eingetragen haben."""
    belegt = [(e_['von'], e_['bis']) for c_ in clients for e_ in c_.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e_['status'] in ('beantragt', 'genehmigt')]
    d_ = ab
    while d_.year == Y:
        if not any(v_ <= iso(d_ + dt.timedelta(days=7 * wochen - 1)) and iso(d_) <= b_ for v_, b_ in belegt): return d_
        d_ += dt.timedelta(days=7)
    raise AssertionError('keine freien Wochen')


def neue_offen(vorher):   # Einträge, die ein Abschnitt angelegt hat (zum Aufräumen, auch nach Fehlschlägen)
    return [e_['id'] for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e_['id'] not in vorher and e_['status'] in ('beantragt', 'genehmigt')]


VOR_UE = {e_['id'] for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege']}
UE_AUTO[0] = False
falsch_ = [P.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': w_})[0] for w_ in (-1, 31, 1.25, '4', None)]
check('Überziehen einstellen: 422 bei -1, 31, 1,25, Text, leer', falsch_ == [422] * 5, falsch_)
check('… ohne Personalrecht 403', L.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': 5})[0] == 403)
# Planungsjahr = Y an jedem Tag (Standard 01.10.–31.01.: vor dem 01.10. wird das laufende Jahr geplant)
st, r = P.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': 2, 'planung': {**PLAN_T, 'vertretungPflicht': False}})
check('… höchstens 2 Tage gespeichert, Protokoll', st == 200 and r['ueberziehenMax'] == 2
      and 'Resturlaub überziehen höchstens 2 Tage' in json.dumps(A.call('log')[1], ensure_ascii=False), r.get('ueberziehenMax'))
kf_ = F.call(f'hr_start&jahr={Y}')[1]['konto']
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['fritz'], jahr=Y, anspruch=kf_['anspruch'] - (kf_['verfuegbar'] - 3), uebertrag=kf_['uebertrag'])   # verfügbar genau 3 Tage
check('Fritz: verfügbar 3 Tage', F.call(f'hr_start&jahr={Y}')[1]['konto']['verfuegbar'] == 3, F.call(f'hr_start&jahr={Y}')[1]['konto'])
UW = freie_wochen(montag(Y, 8, 3), 4, F)   # Spätsommer: keine Feiertage, keine Sperren
U4 = {'von': iso(UW), 'bis': iso(UW + dt.timedelta(days=3))}                                    # Mo–Do: 4 Tage → 1 im Minus
st, r = F.call('hr_antrag_pruefen', {'zeitraeume': [U4]})
z_ = (r.get('zeitraeume') or [{}])[0]
check('Vorschau: 1 Tag über den verfügbaren Tagen – kein Fehler, aber Hinweis', st == 200 and z_.get('tage') == 4 and z_.get('ueberzug') == 1 and z_.get('fehler') is None
      and 'verfügbar 3 Tage, damit 1 Tag im Minus' in (z_.get('ueberzugText') or ''), z_)
st, r = F.call('hr_antrag', {**U4, 'notiz': 'Überzug'})
check('Antrag ohne Bestätigung: 409 mit Rückfrage (tage 1, höchstens 2), nichts gespeichert', st == 409 and (r.get('bestaetigen') or {}).get('tage') == 1
      and r['bestaetigen'].get('max') == 2 and 'Trotzdem' not in r.get('error', '') and 'verfügbar 3 Tage' in r.get('error', '')
      and not any(e_['von'] == U4['von'] for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e_['status'] == 'beantragt'), (st, r))
st, r = F.call('hr_antrag', {**U4, 'ueberziehen': True})
UE_A = r['eintrag']['id'] if st == 200 else None
check('… „Trotzdem absenden“: gestellt, Protokoll nennt die Bestätigung', st == 200 and r['konto']['verfuegbar'] == -1
      and 'über den verfügbaren Tagen – bestätigt' in json.dumps(A.call('log')[1], ensure_ascii=False), (st, r.get('error')))
U2 = {'von': iso(UW + dt.timedelta(days=7)), 'bis': iso(UW + dt.timedelta(days=8))}                 # 2 weitere Tage → 3 im Minus
st, r = F.call('hr_antrag', {**U2, 'ueberziehen': True})
check('Über der Grenze (3 > 2): immer abgelehnt, auch mit Bestätigung – Text nennt die Grenze', st == 409 and not r.get('bestaetigen')
      and 'Mehr als 2 Tage über die verfügbaren Tage ist nicht möglich' in r.get('error', ''), (st, r))
z_ = F.call('hr_antrag_pruefen', {'zeitraeume': [U2]})[1]['zeitraeume'][0]
check('… Vorschau zeigt das als Fehler', z_.get('ueberzug') == 3 and 'Mehr als 2 Tage' in (z_.get('fehler') or ''), z_)
st, r = F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(UW + dt.timedelta(days=14)), 'bis': iso(UW + dt.timedelta(days=14))},
                                                 {'von': iso(UW + dt.timedelta(days=16)), 'bis': iso(UW + dt.timedelta(days=16))}]})
check('Vorplanung: alle Zeilen zusammen (1 + 2 = 3 > 2) – abgelehnt, nichts beantragt', st == 409 and 'Es wurde nichts beantragt' in r.get('error', '') and not r.get('bestaetigen'), (st, r))
st, r = F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(UW + dt.timedelta(days=14)), 'bis': iso(UW + dt.timedelta(days=14))}]})
check('… im Rahmen (2): Rückfrage', st == 409 and (r.get('bestaetigen') or {}).get('tage') == 2, (st, r))
st, r = F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(UW + dt.timedelta(days=14)), 'bis': iso(UW + dt.timedelta(days=14))}], 'ueberziehen': True})
UE_V = [e_['id'] for e_ in r.get('eintraege', [])]
check('… bestätigt: beantragt', st == 200 and len(UE_V) == 1, (st, r.get('error')))
assert P.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': 0})[0] == 200
st, r = F.call('hr_antrag', {'von': iso(UW + dt.timedelta(days=21)), 'bis': iso(UW + dt.timedelta(days=21)), 'ueberziehen': True})
check('Grenze 0: jeder Antrag über die verfügbaren Tage abgelehnt', st == 409 and not r.get('bestaetigen') and 'kein Antrag möglich' in r.get('error', ''), (st, r))
st, r = P.call('hr_eintrag_save', {'person': PF, 'art': 'U', 'von': iso(UW + dt.timedelta(days=21)), 'bis': iso(UW + dt.timedelta(days=22))})
UE_P = r['eintrag']['id'] if st == 200 else None
check('Personalstelle trägt trotzdem ein (Grenze gilt nur für Anträge)', st == 200, (st, r))
for id_ in neue_offen(VOR_UE):
    P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['fritz'], jahr=Y, anspruch=kf_['anspruch'], uebertrag=kf_['uebertrag'])
assert P.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': 4, 'planung': {**PLAN_STD, 'vertretungPflicht': False}})[0] == 200
UE_AUTO[0] = True

# ── Feste Vertretung aus den Stammdaten (nicht änderbar, muss da sein) und optionale zusätzliche Vertretung;
#    Benachrichtigung der Vertretung beim Einreichen (Inhaber 10.11.2026) ──
rev = P.call('mitarbeiter_hr')[1]['rev']
falsch_ = [P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': w_})[0] for w_ in (PF, 'u-gibt-es-nicht', ids['otto'], 5)]
check('Feste Vertretung: 422 für sich selbst, unbekannt, nicht im Urlaubsplan, keine Kennung', falsch_ == [422] * 4, falsch_)
st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': PE})
rev = r.get('rev', rev)
check('… Erika als feste Vertretung von Fritz gespeichert, Protokoll', st == 200 and r['person']['vertretung'] == PE
      and 'Angaben von Fritz Frist geändert (feste Vertretung: Erika Editor)' in json.dumps(A.call('log')[1], ensure_ascii=False), (st, r.get('person', {}).get('vertretung')))
check('Vier-Augen: die eigene feste Vertretung ändert eine andere Person der Personalstelle (403)',
      P.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': rev, 'vertretung': PE})[0] == 403)
check('Mitarbeiter: feste Vertretung im Start (für das gesperrte Feld), andere nicht', F.call('hr_start')[1].get('festeVertretung') == {'id': PE, 'name': 'Erika Editor'}
      and E.call('hr_start')[1].get('festeVertretung') is None)
n0 = len(smtp.messages)
st, r = P.call('hr_planung_erinnern', {'jahr': Y})
until(lambda: len(smtp.messages) >= n0 + (r.get('ergebnis') or {}).get('gesendet', 1))
mff_ = next((m_ for m_ in smtp.messages[n0:] if m_['to'] == ['fritz@example.org']), {})
check('Erinnerung Jahresplanung mit fester Vertretung: „Ihre Vertretung ist Erika Editor“ statt „wählen Sie“', st == 200
      and 'Ihre Vertretung ist Erika Editor – sie muss in Ihren Zeiträumen da sein.' in mff_.get('text', '')
      and 'Wählen Sie für jeden Zeitraum' not in mff_.get('text', ''), (st, mff_.get('text', '')[:700]))
n0 = len(smtp.messages)
st, r = P.call('hr_planung_erinnern', {'jahr': Y + 1})
until(lambda: len(smtp.messages) >= n0 + (r.get('ergebnis') or {}).get('gesendet', 1))
check('… für ein anderes Jahr als das Planungsjahr ohne den Schalter „Vorplanung“ (den gibt es nur dafür)', st == 200
      and f'Stellen Sie dazu im Urlaubsportal Urlaubsanträge für {Y + 1}.' in smtp.messages[n0]['text'] and 'Schalter' not in smtp.messages[n0]['text'], (st, r))
VOR_VT = {e_['id'] for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege']}
T1 = freie_wochen(montag(Y, 5, 2), 5, F, E, L) + dt.timedelta(days=1)   # Dienstag; Fritz, Erika und Lena haben dann nichts
n0 = len(smtp.messages)
st, r = F.call('hr_antrag', {'von': iso(T1), 'bis': iso(T1 + dt.timedelta(days=1)), 'vertretung': PA, 'vertretung2': PGE, 'notiz': 'Geheime-Notiz-123'})
VT_A = r['eintrag']['id'] if st == 200 else None
check('Antrag: feste Vertretung gilt (im Browser gewählte zählt nicht), zusätzliche Vertretung gespeichert; Hinweis: Gerda bekommt keine E-Mail',
      st == 200 and r['eintrag']['vertretung'] == PE and r['eintrag']['vertretung2'] == PGE and 'Ihre Vertretung Gerda Gleich bekommt keine E-Mail' in (r.get('hinweis') or ''), (st, r))
until(lambda: any('Vertretung für Fritz Frist' in m_['subject'] for m_ in smtp.messages[n0:]))
mv_ = next((m_ for m_ in smtp.messages[n0:] if 'Vertretung für Fritz Frist' in m_['subject']), {})
check('E-Mail an die feste Vertretung (Erika): Name, Zeitraum, Rolle, Link – ohne Notiz oder Grund', mv_.get('to') == ['erika@example.org']
      and f'{T1:%d.%m.%Y}' in mv_.get('subject', '') and 'als Vertretung eingetragen' in mv_.get('text', '') and 'Sie vertreten' in mv_.get('text', '')
      and 'Geheime-Notiz' not in mv_.get('text', '') + mv_.get('html', '') and 'Krank' not in mv_.get('text', ''), (mv_.get('to'), mv_.get('subject'), mv_.get('text', '')[:300]))
MAIL_HTML['vertretung'] = mail_html(mv_) if mv_ else ''
until(lambda: 'E-Mail an die Vertretung (Antrag von Fritz Frist)' in json.dumps(A.call('log')[1], ensure_ascii=False))
check('… im Protokoll, nicht im Verlauf der Versände', 'E-Mail an die Vertretung (Antrag von Fritz Frist)' in json.dumps(A.call('log')[1], ensure_ascii=False)
      and not any(v2_['art'] == 'vertretung' for v2_ in P.call('mitarbeiter_hr')[1]['mail']['verlauf']))
ve_ = E.call('hr_start')[1].get('vertretungen') or []
vl_ = G.call('hr_start')[1].get('vertretungen') or []
check('„Sie vertreten“: Erika als Vertretung, Gerda als zusätzliche – nur Name, Zeitraum, Status, Rolle',
      {'name': 'Fritz Frist', 'von': iso(T1), 'bis': iso(T1 + dt.timedelta(days=1)), 'status': 'beantragt', 'rolle': 'vertretung'} in ve_
      and {'name': 'Fritz Frist', 'von': iso(T1), 'bis': iso(T1 + dt.timedelta(days=1)), 'status': 'beantragt', 'rolle': 'zusatz'} in vl_
      and all(set(x_) == {'name', 'von', 'bis', 'status', 'rolle'} for x_ in ve_ + vl_), (ve_, vl_))
off_ = {a_['id']: a_ for a_ in P.call('hr_offen')[1].get('offen', [])}
check('Genehmiger sehen beide Vertretungen', off_.get(VT_A, {}).get('vertretungName') == 'Erika Editor' and off_.get(VT_A, {}).get('vertretung2Name') == 'Gerda Gleich', off_.get(VT_A))
st, r = P.call('hr_eintrag_save', {'person': PGE, 'art': 'U', 'von': iso(T1), 'bis': iso(T1 + dt.timedelta(days=2))})
VT_L = r['eintrag']['id'] if st == 200 else None   # Gerda danach genehmigt weg → Konflikt in der Jahresplanung
an_ = {a_['id']: a_ for a_ in P.call(f'hr_planung&jahr={Y}')[1]['antraege']}
check('Jahresplanung: zusätzliche Vertretung mit Namen, Konflikt wenn sie selbst weg ist', an_.get(VT_A, {}).get('vertretung2') == 'Gerda Gleich'
      and any('Zusätzliche Vertretung Gerda Gleich ist selbst abwesend' in k_['text'] for k_ in an_.get(VT_A, {}).get('konflikte', [])), an_.get(VT_A))
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'U', 'von': iso(T1 + dt.timedelta(days=7)), 'bis': iso(T1 + dt.timedelta(days=7))})
VT_E = r['eintrag']['id'] if st == 200 else None   # Erika (feste Vertretung) genehmigt weg
st, r = F.call('hr_antrag', {'von': iso(T1 + dt.timedelta(days=7)), 'bis': iso(T1 + dt.timedelta(days=7))})
check('Feste Vertretung abwesend: abgelehnt (409) – „fest hinterlegt“, anderen Zeitraum oder Personalstelle', st == 409
      and 'Ihre Vertretung Erika Editor ist in dieser Zeit nicht verfügbar' in r.get('error', '') and 'fest hinterlegt' in r.get('error', ''), (st, r))   # andere Abteilung: ohne Tage
st, r = F.call('hr_antrag', {'von': iso(T1 + dt.timedelta(days=2)), 'bis': iso(T1 + dt.timedelta(days=2)), 'vertretung2': PGE})
check('Zusätzliche Vertretung abwesend: abgelehnt (409)', st == 409 and 'Ihre zusätzliche Vertretung Gerda Gleich ist in dieser Zeit selbst abwesend' in r.get('error', ''), (st, r))
check('… ungültige zusätzliche Vertretung: 422', F.call('hr_antrag', {'von': iso(T1 + dt.timedelta(days=14)), 'bis': iso(T1 + dt.timedelta(days=14)), 'vertretung2': 'u-x'})[0] == 422)
st, r = F.call('hr_antrag', {'von': iso(T1 + dt.timedelta(days=14)), 'bis': iso(T1 + dt.timedelta(days=14)), 'vertretung2': PE})
VT_C = r['eintrag']['id'] if st == 200 else None
check('Zusätzliche Vertretung = feste: nur einmal gespeichert', st == 200 and r['eintrag']['vertretung'] == PE and r['eintrag']['vertretung2'] is None, (st, r))
z_ = F.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(T1 + dt.timedelta(days=21)), 'bis': iso(T1 + dt.timedelta(days=21)), 'vertretung2': PA}]})[1]['zeitraeume'][0]
check('Vorschau: feste Vertretung (fest) und zusätzliche je mit Status', (z_.get('vertretung') or {}).get('fest') is True and (z_.get('vertretung') or {}).get('status') == 'da'
      and (z_.get('vertretung2') or {}).get('status') == 'da' and (z_.get('vertretung2') or {}).get('fest') is False, z_)
# Abteilungsgrenze neben einer festen Vertretung (Inhaber 22.11.2026): die feste Vertretung der Personalstelle gilt auch
# über die Abteilung hinaus (Erika, Verwaltung), eine frei gewählte zusätzliche aber nicht (Lena, Verwaltung; Fritz: Lager)
z2_ = F.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(T1 + dt.timedelta(days=21)), 'bis': iso(T1 + dt.timedelta(days=21)), 'vertretung2': PL}]})[1]['zeitraeume'][0]
check('… zusätzliche Vertretung aus anderer Abteilung: 422 ohne Status; die feste bleibt gültig',
      z2_.get('code') == 422 and z2_.get('fehler') == 'Bitte eine gültige zusätzliche Vertretung wählen.' and z2_.get('vertretung2') is None
      and (z2_.get('vertretung') or {}).get('fest') is True and 'Lena' not in json.dumps(z2_, ensure_ascii=False), z2_)
assert P.call('hr_einstellungen_save', {**EINST_, 'planung': PLAN_T})[0] == 200   # Vertretung Pflicht
st, r = F.call('hr_vorplanung', {'zeitraeume': [{'von': iso(T1 + dt.timedelta(days=28)), 'bis': iso(T1 + dt.timedelta(days=28))}]})
VT_V = [e_['id'] for e_ in r.get('eintraege', [])]
check('Vorplanung mit fester Vertretung: ohne Auswahl gültig (Pflicht erfüllt)', st == 200 and len(VT_V) == 1 and r['eintraege'][0]['vertretung'] == PE, (st, r.get('error')))
assert P.call('hr_einstellungen_save', {**EINST_, 'planung': {**PLAN_STD, 'vertretungPflicht': False}})[0] == 200
for id_ in neue_offen(VOR_VT):
    P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
rev = P.call('mitarbeiter_hr')[1]['rev']
st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': None})
rev = r.get('rev', rev)
check('Feste Vertretung entfernen: Fritz wählt wieder selbst, Protokoll', st == 200 and r['person']['vertretung'] is None and F.call('hr_start')[1].get('festeVertretung') is None
      and '(keine feste Vertretung mehr)' in json.dumps(A.call('log')[1], ensure_ascii=False))

for id_ in (U_VOR, K_VOR, F1, F2, F3, F4):
    if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['fritz'], aktiv=F_AKTIV)

# ── Urlaub am Stück (Inhaber 11.11.2026: „15 Tage ist das Maximum“): höchstens 15 Arbeitstage Urlaub in einem Block –
#    Wochenenden, Feiertage und Gleittage dazwischen zählen durch (Freitag plus ab Montag 15 Tage = 16); Personalstelle frei ──
v_am = P.call('mitarbeiter_hr')[1]
EINST_AM = {'sperren': v_am['sperren'], 'ferien': v_am['ferien']}
PLAN_AM = v_am['planung']
check('Urlaub am Stück: Standard höchstens 15 Arbeitstage', v_am.get('amStueckMax') == 15, v_am.get('amStueckMax'))
falsch_ = [P.call('hr_einstellungen_save', {**EINST_AM, 'amStueckMax': w_})[0] for w_ in (-1, 61, 2.5, '15', None)]
check('… einstellen: 422 bei -1, 61, 2,5, Text, leer; ohne Personalrecht 403', falsch_ == [422] * 5
      and L.call('hr_einstellungen_save', {**EINST_AM, 'amStueckMax': 10})[0] == 403, falsch_)
assert P.call('hr_einstellungen_save', {**EINST_AM, 'planung': {**PLAN_AM, 'start': PLAN_T['start'], 'stichtag': PLAN_T['stichtag'], 'vertretungPflicht': False}})[0] == 200   # Planungsjahr = Y an jedem Tag
AM1 = montag(Y + 1, 9, 1); AM_FR = AM1 - dt.timedelta(days=3); AM3 = AM1 + dt.timedelta(days=18)   # Mo Woche 1 bis Fr Woche 3 = 15 Arbeitstage
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'U', 'von': iso(AM1), 'bis': iso(AM3)})
AM_BLOCK = r['eintrag']['id'] if st == 200 else None
check('Personalstelle trägt 15 Arbeitstage am Stück für Erika ein', AM_BLOCK is not None and r['eintrag']['tage'] == 15, (st, r))
st, r = E.call('hr_antrag', {'von': iso(AM_FR), 'bis': iso(AM_FR)})
check('Freitag davor: abgelehnt (422) – zusammen 16 Arbeitstage am Stück, mit Zeitraum', st == 422 and 'höchstens 15 Arbeitstage' in r.get('error', '')
      and '16 Arbeitstage am Stück' in r.get('error', '') and AM_FR.strftime('%d.%m.') in r.get('error', ''), (st, r))
z_ = E.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(AM_FR), 'bis': iso(AM_FR)}]})[1]['zeitraeume'][0]
check('… die Vorschau zeigt es schon vor dem Absenden', z_.get('code') == 422 and '16 Arbeitstage am Stück' in (z_.get('fehler') or ''), z_)
st, r = E.call('hr_antrag', {'von': iso(AM3 + dt.timedelta(days=3)), 'bis': iso(AM3 + dt.timedelta(days=3))})
check('… ebenso der Montag danach', st == 422 and '16 Arbeitstage am Stück' in r.get('error', ''), (st, r))
st, r = E.call('hr_antrag', {'von': iso(AM_FR - dt.timedelta(days=1)), 'bis': iso(AM_FR - dt.timedelta(days=1))})
check('Donnerstag davor (Freitag dazwischen gearbeitet): möglich', st == 200, (st, r))
if st == 200: E.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'G', 'von': iso(AM3 + dt.timedelta(days=3)), 'bis': iso(AM3 + dt.timedelta(days=3))})
AM_G = r['eintrag']['id'] if st == 200 else None
st, r = E.call('hr_antrag', {'von': iso(AM3 + dt.timedelta(days=4)), 'bis': iso(AM3 + dt.timedelta(days=4))})
check('Gleittag dazwischen verbindet: Dienstag nach dem Gleittag-Montag abgelehnt', AM_G is not None and st == 422 and '16 Arbeitstage am Stück' in r.get('error', ''), (AM_G, st, r))
if AM_G: P.call('hr_eintrag_save', {'id': AM_G, 'stornieren': True})
AM_JUL = montag(Y + 1, 7, 1)   # Juli: keine Feiertage – Montag Woche 1 bis Montag Woche 4 = 16 Arbeitstage
st, r = E.call('hr_antrag', {'von': iso(AM_JUL), 'bis': iso(AM_JUL + dt.timedelta(days=21))})
check('Ein Antrag mit 16 Arbeitstagen: abgelehnt – „dieser Zeitraum hat 16 Arbeitstage“', st == 422 and 'dieser Zeitraum hat 16 Arbeitstage' in r.get('error', ''), (st, r))
st, r = E.call('hr_antrag', {'von': iso(AM_JUL), 'bis': iso(AM_JUL + dt.timedelta(days=18))})
check('… 15 Arbeitstage (Mo bis Fr der dritten Woche): möglich', st == 200, (st, r))
if st == 200: E.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})
VP_AM = montag(Y, 9, 2)
st, r = E.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': [{'von': iso(VP_AM - dt.timedelta(days=3)), 'bis': iso(VP_AM - dt.timedelta(days=3))},
                                                                         {'von': iso(VP_AM), 'bis': iso(VP_AM + dt.timedelta(days=18))}]})
zr_ = r.get('zeitraeume') or [{}, {}]
check('Vorplanung: Freitag und ab Montag drei Wochen in zwei Zeilen – die zweite Zeile zeigt 16 Arbeitstage am Stück', st == 200
      and '16 Arbeitstage am Stück' in (zr_[1].get('fehler') or '') and 'am Stück' not in (zr_[0].get('fehler') or ''), zr_)
assert P.call('hr_einstellungen_save', {**EINST_AM, 'amStueckMax': 0})[0] == 200
st, r = E.call('hr_antrag', {'von': iso(AM_FR), 'bis': iso(AM_FR)})
check('Einstellung 0 = keine Prüfung: Freitag davor dann möglich; Protokoll', st == 200
      and 'Urlaub am Stück höchstens ohne Grenze (vorher 15 Arbeitstage)' in json.dumps(A.call('log')[1], ensure_ascii=False), (st, r))
if st == 200: E.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})
st, r = P.call('hr_einstellungen_save', {**EINST_AM, 'amStueckMax': 15})
check('… wieder 15 (Antwort)', st == 200 and r.get('amStueckMax') == 15, r.get('amStueckMax'))
st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'U', 'von': iso(AM_FR), 'bis': iso(AM_FR)})
AM_PFR = r['eintrag']['id'] if st == 200 else None
jp_ = P.call(f'hr_planung&jahr={Y + 1}')[1]
an_ = {a_['id']: a_ for a_ in jp_.get('antraege', [])}
check('Personalstelle darf trotzdem eintragen; Jahresplanung zeigt den Konflikt „dauer“ an beiden Einträgen, Grenze in der Antwort', AM_PFR is not None
      and jp_.get('amStueckMax') == 15 and all(any(k_['art'] == 'dauer' and '16 Arbeitstage Urlaub am Stück' in k_['text'] for k_ in an_.get(i_, {}).get('konflikte', []))
                                               for i_ in (AM_BLOCK, AM_PFR)), [an_.get(i_, {}).get('konflikte') for i_ in (AM_BLOCK, AM_PFR)])
check('Mitarbeiter sieht die Grenze (hr_start)', E.call('hr_start')[1].get('amStueckMax') == 15)
for id_ in (AM_BLOCK, AM_PFR):
    if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
assert P.call('hr_einstellungen_save', {**EINST_AM, 'planung': PLAN_AM})[0] == 200

# ── Eintritt (Inhaber 11.11.2026): im Eintrittsjahr anteiliger Urlaubsanspruch – 1/12 je vollem Monat ab dem Eintrittstag,
#    Bruchteile ab ½ auf volle Tage, sonst auf ½; Eintritt vor dem 01.07.: mindestens der gesetzliche Mindesturlaub ──
def konto_pa(jahr):
    return next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={jahr}')[1]['personen'] if p_['id'] == PA)['konto']
rev = P.call('mitarbeiter_hr')[1]['rev']
falsch_ = []
for w_ in ('2027-02-30', '01.02.2027', 12, '1960-01-01', [f'{Y}-03-01'], f'{Y + 4}-01-01'):
    st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['andre-vierzig'], 'rev': rev, 'eintritt': w_})
    falsch_.append(st)
check('Eintritt: 422 bei ungültigem Datum, falschem Format, Zahl, vor 1970, Liste, mehr als drei Jahre voraus', falsch_ == [422] * 6, falsch_)
st_l, _ = L.call('mitarbeiter_hr_save', {'nutzer': ids['andre-vierzig'], 'rev': rev, 'eintritt': f'{Y}-03-01'})
st_n, _ = N.call('mitarbeiter_hr_save', {'nutzer': ids['andre-vierzig'], 'rev': rev, 'eintritt': f'{Y}-03-01'})
check('Eintritt setzen: ohne Personalrecht 403, ohne Anmeldung 401 – nichts gespeichert', (st_l, st_n) == (403, 401)
      and next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == PA).get('eintritt') is None, (st_l, st_n))
k0 = konto_pa(Y)
check('ohne Eintritt: voller Anspruch (Andre, 4-Tage-Woche, 24 Tage), nicht anteilig', k0['anspruch'] == 24 and k0['anspruchVoll'] == 24 and k0['anteilig'] is None, k0)
ein_ = {}
for tag_ in ('03-01', '06-15', '08-01', '11-20'):
    hr(ids['andre-vierzig'], eintritt=f'{Y}-{tag_}')
    k_ = konto_pa(Y)
    ein_[tag_] = (k_['anspruch'], k_['anteilig']['monate'], k_['anteilig']['mindest'])
check('Eintritt im Jahr: 01.03. → 10 Monate = 20; 15.06. → 6 Monate = 12, aber Mindesturlaub 16 (4 × 4 Tage, vor dem 01.07.); 01.08. → 5 Monate = 10; 20.11. → 1 Monat = 2',
      ein_ == {'03-01': (20, 10, False), '06-15': (16, 6, True), '08-01': (10, 5, False), '11-20': (2, 1, False)}, ein_)
hr(ids['andre-vierzig'], eintritt=f'{Y}-03-01')
kv_, kn_ = konto_pa(Y - 1), konto_pa(Y + 1)
check('vor dem Eintrittsjahr kein Anspruch und kein Betriebsurlaub, im Folgejahr voll; Anspruch-Feld bleibt der volle Jahreswert', kv_['anspruch'] == 0 and kv_['betriebsurlaub'] == 0
      and kn_['anspruch'] == 24 and kn_['anteilig'] is None and konto_pa(Y)['anspruchVoll'] == 24, (kv_.get('anspruch'), kv_.get('betriebsurlaub'), kn_.get('anspruch')))
check('Protokoll nennt den Eintritt', f'(Eintritt 01.03.{Y})' in json.dumps(A.call('log')[1], ensure_ascii=False))
st, r = P.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': P.call('mitarbeiter_hr')[1]['rev'], 'eintritt': f'{Y}-03-01'})
check('eigener Eintritt: nur eine andere Person der Personalstelle (Vier-Augen-Prinzip, 403)', st == 403 and 'Eintritt' in r.get('error', ''), (st, r))
hr(ids['andre-vierzig'], eintritt=f'{Y + 1}-02-01')
kf_ = konto_pa(Y)
check('Eintritt erst im Folgejahr: in diesem Jahr kein Anspruch und kein Betriebsurlaub', kf_['anspruch'] == 0 and kf_['betriebsurlaub'] == 0
      and kf_['anteilig'] == {'monate': 0, 'mindest': False, 'eintritt': f'{Y + 1}-02-01'}, kf_)
hr(ids['andre-vierzig'], eintritt='1995-04-01')
kl_ = konto_pa(Y); pa_ = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == PA)
check('Eintritt vor 2000 (langjähriger Mitarbeiter): gespeichert, voller Anspruch', pa_['eintritt'] == '1995-04-01' and kl_['anspruch'] == 24 and kl_['anteilig'] is None, (pa_.get('eintritt'), kl_))
hr(ids['andre-vierzig'], eintritt='')
pa_ = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == PA)
check('Eintritt mit leerem Feld entfernt: kein Datum, wieder voller Anspruch, Protokoll', pa_['eintritt'] is None and konto_pa(Y)['anspruch'] == 24 and konto_pa(Y)['anteilig'] is None
      and 'kein Eintrittsdatum mehr' in json.dumps(A.call('log')[1], ensure_ascii=False), pa_.get('eintritt'))
hr(ids['andre-vierzig'], eintritt=f'{Y}-03-01')
hr(ids['andre-vierzig'], eintritt=None)
check('Eintritt mit null entfernt: wieder voller Anspruch', konto_pa(Y)['anspruch'] == 24 and konto_pa(Y)['anteilig'] is None)
PHP_ANTEIL = ("define('WA_API', true); require $argv[1]; $o = [];"
              "foreach (json_decode($argv[2], true) as [$e, $v, $at]) $o[] = hr_anspruch_info(['eintritt' => $e, 'arbeitstage' => $at, 'jahre' => ['2026' => ['anspruch' => $v, 'uebertrag' => null]]], (int)substr($e, 0, 4));"
              "echo json_encode($o);")
fall_ = [['2027-02-01', 30, [1, 2, 3, 4, 5]], ['2027-02-15', 30, [1, 2, 3, 4, 5]], ['2027-06-30', 30, [1, 2, 3, 4, 5]], ['2027-07-01', 30, [1, 2, 3, 4, 5]],
         ['2027-11-10', 25, [1, 2, 3, 4, 5]], ['2027-01-31', 30, [1, 2, 3, 4, 5]], ['2027-01-01', 30, [1, 2, 3, 4, 5]],
         ['2027-03-15', 18, [1, 3, 5]], ['2027-05-20', 18, [1, 3, 5]], ['2028-01-30', 30, [1, 2, 3, 4, 5]], ['2027-12-31', 30, [1, 2, 3, 4, 5]]]
# wie im Betrieb (php:8.3-apache ohne Erweiterung „calendar“): Kalenderfunktionen abgeschaltet
OHNE_CAL = 'cal_days_in_month,cal_from_jd,cal_info,cal_to_jd,easter_date,easter_days,gregoriantojd,jddayofweek,jdmonthname,jdtogregorian,jdtojulian,jdtounix,juliantojd,unixtojd'
an_ = [[x_['tage'], x_['monate'], x_['mindest']] for x_ in json.loads(subprocess.run(['php', '-d', 'disable_functions=' + OHNE_CAL, '-r', PHP_ANTEIL, HR_PHP, json.dumps(fall_)],
                                                                                      check=True, capture_output=True, text=True).stdout)]
check('Anteil (PHP direkt, ohne „calendar“): 01.02. → 27,5 → 28; 15.02. → 10 Monate = 25; 30.06. → 15, Mindesturlaub 20; 01.07. → 15 (Wartezeit erst am 31.12., BAG 9 AZR 179/15); '
      '10.11. bei 25 → 2,08 → 2,5; 31.01. → 11 Monate (Februar endet am Monatsletzten); 01.01. → 30; Teilzeit 3 Tage, 18 Tage: 15.03. → 13,5 → 14, 20.05. → 10,5 → 11, '
      'aber Mindesturlaub 12; 30.01. im Schaltjahr → 11 Monate; 31.12. → 0',
      an_ == [[28, 11, False], [25, 10, False], [20, 6, True], [15, 6, False], [2.5, 1, False], [28, 11, False], [30, 12, False],
              [14, 9, False], [12, 7, True], [28, 11, False], [0, 0, False]], an_)

with sync_playwright() as p:
    br = p.chromium.launch()

    def anmelden(user, pw, ip, breite=1280, verfall_hinweis=False):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin')
        if not verfall_hinweis:   # Pop-up „Resturlaub verfällt bald“ (Feb./März möglich) nur im eigenen Test – sonst als heute gesehen
            ctx.add_init_script("try { localStorage.setItem('hr-verfall-gesehen', 'hr-verfall-' + new Intl.DateTimeFormat('sv-SE', {timeZone: 'Europe/Berlin'}).format(new Date())); } catch (e) {}")
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        return ctx, pg

    def plan_setzen(**w):   # Einstellungen der Jahresplanung ändern (übrige Felder bleiben)
        v2 = P.call('mitarbeiter_hr')[1]
        st_, r_ = P.call('hr_einstellungen_save', {'sperren': v2['sperren'], 'ferien': v2['ferien'], 'planung': {**v2['planung'], **w}})
        assert st_ == 200, r_

    # ── HR-Mails als Bild (Inhaber 03.11.2026: ordentlich, Tabellen, Link zum Portal): 600 px und Handy 390 px ohne waagerechtes Scrollen ──
    mctx = br.new_context(viewport={'width': 600, 'height': 900}, locale='de-DE')
    mpg = mctx.new_page()
    for art_, html_ in MAIL_HTML.items():
        breit_ = {}
        for w_ in (600, 390):
            mpg.set_viewport_size({'width': w_, 'height': 900}); mpg.set_content(html_)
            breit_[w_] = mpg.evaluate('document.documentElement.scrollWidth')
            mpg.screenshot(path=os.path.join(SH, f'hr_mail_{art_}_{w_}.png'), full_page=True)
        check(f'Mail „{art_}“: Kopfband „Urlaubsverwaltung“, passt auf 390 px', bool(html_) and 'Urlaubsverwaltung' in html_ and breit_[390] <= 391, breit_)
    mctx.close()

    # ── Testdaten 2025 (früher aus der Excel-Planung): Mitarbeiter ohne Anmeldung mit Abteilung und Position, Einträge der Personalstelle ──
    for vor, nach, abt_, pos_ in (('Anna', 'Beispiel', 'GF', 1), ('Bernd', 'Muster', 'Verwaltung', 2), ('Carla', 'Probe', 'Verwaltung', 3),
                                  ('Dieter', 'Test', 'Lager', 4), ('Emil', 'Lager', 'Lager', 5)):
        st, r_ = A.call('user_save', {'id': '', 'vorname': vor, 'nachname': nach, 'role': 'editor', 'active': True, 'zugang': False})
        assert st == 200, r_
        rev = P.call('mitarbeiter_hr')[1]['rev']
        hr(r_['user']['id'], abteilung=abt_, pos=pos_, aktiv=True)
    nutzer = {u['name']: u for u in A.call('users')[1]['users']}
    for name, art, von, bis in (('Anna Beispiel', 'U', '2025-01-13', '2025-01-17'), ('Bernd Muster', 'K', '2025-01-20', '2025-01-21'),
                                ('Carla Probe', 'G', '2025-01-31', '2025-01-31'), ('Carla Probe', 'U', '2025-02-03', '2025-02-04')):
        st, r_ = P.call('hr_eintrag_save', {'person': nutzer[name]['id'], 'art': art, 'von': von, 'bis': bis})
        assert st == 200, (name, r_)
    anzahl_personen = len(P.call('hr_verwaltung&jahr=2025')[1]['personen'])
    k26 = {p_['name']: p_['konto'] for p_ in P.call('hr_verwaltung&jahr=2026')[1]['personen']}
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.click('#vt-importe'); pg.wait_for_selector('#view-importe .imp-art[data-art="zeiterfassung"]')
    check('Importzentrale (Personalstelle): Abwesenheiten aus der Zeiterfassung unter „Personal“, keine Urlaubsplanung mehr',
          pg.text_content('#view-importe .imp-gruppe:has(.imp-art[data-art="zeiterfassung"]) h2') == 'Personal' and pg.locator('.imp-art[data-art="urlaubsplanung"]').count() == 0)
    check('ohne bekannten Anspruch im Vorjahr kein (negativer) automatischer Übertrag', k26['Anna Beispiel']['uebertrag'] == 0, k26['Anna Beispiel'])
    abt = [p_['abteilung'] for p_ in P.call(f'hr_monat&jahr={Y}&monat=1')[1]['personen']]
    bloecke = [x for i, x in enumerate(abt) if i == 0 or abt[i - 1] != x]
    check('Kalender: jede Abteilung ein Block (Reihenfolge nach Position)', len(bloecke) == len(set(bloecke)) and bloecke[0] == 'GF', abt)

    # ── Abwesenheiten aus der Zeiterfassung (Importvorlage, synthetischer Abwesenheitsbericht passend zu den Testdaten 2025) ──
    BERICHT = os.path.join(FIX, 'hr', 'Abwesenheitsbericht_Muster.xlsx')
    wsb = openpyxl.load_workbook(BERICHT).active
    D = {'blaetter': [{'name': wsb.title, 'grid': [[(v - dt.datetime(1899, 12, 30)).days if isinstance(v, dt.datetime) else v for v in z]
                                                   for z in wsb.iter_rows(values_only=True)]}]}

    def zeit(cl, uebernehmen=False, stand=None, **opt):
        b = {'art': 'zeiterfassung', 'daten': D, 'quelle': 'Abwesenheitsbericht_Muster.xlsx', 'optionen': opt}
        if uebernehmen: b['stand'] = stand
        return cl.call('import_uebernehmen' if uebernehmen else 'import_pruefen', b)

    check('Zeiterfassung: ohne Personalrecht 403', zeit(L)[0] == 403 and zeit(E)[0] == 403)
    st, r = P.call('import_pruefen', {'art': 'zeiterfassung', 'daten': {'blaetter': [{'name': 'x', 'grid': [['Artikel', 'Preis'], ['A', 1]]}]}})
    check('Zeiterfassung: andere Datei 422 mit Hinweis', st == 422 and 'Abwesenheitsbericht' in r.get('error', ''), (st, r))
    st, v = zeit(P)
    zl = {(z['art'], z['name']): z for z in v['zeilen'] if z['schluessel'] != 'Abwesenheiten'}
    hw = ' '.join(h['text'] for h in v['hinweise'])
    check('Vorschau: unbekannte Mitarbeiter neu (mit/ohne Personalnummer), Feiertage nicht übernommen', st == 200 and ('neu', 'Hans Neumann') in zl
          and 'Nr. 105' == zl[('neu', 'Hans Neumann')]['schluessel'] and ('neu', 'Ina Ohnenummer') in zl, sorted(zl))
    check('Vorschau: ähnliche Schreibweise als Hinweis, nie automatisch zugeordnet', 'ähnlich: Carla Probe' in zl.get(('neu', 'Karla Probe'), {}).get('text', ''), zl.get(('neu', 'Karla Probe')))
    check('Vorschau: schon gleich eingetragene Tage bleiben (5 Tage Anna)', v['zahlen']['unveraendert'] == 5, v['zahlen'])
    check('Vorschau: im System anders eingetragen → Fehlerzeile, bleibt unverändert', '20.01.2025 (K statt U)' in zl.get(('fehler', 'Bernd Muster'), {}).get('text', ''), zl.get(('fehler', 'Bernd Muster')))
    check('Vorschau: ungültiges Datum und unbekannte Art gemeldet', any('Hans Neumann: Start- oder Enddatum' in z['text'] for z in v['zeilen']) and '„Elternzeit“ (1×)' in hw, hw)
    check('Vorschau: Hinweis „Krank ohne AU“ sagt, was das Konto rechnet – zählt hier nicht gegen den Urlaub (HRC-13)', 'zählt hier nicht gegen den Urlaub' in hw and 'zählt wie in der Zeiterfassung' not in hw, hw)
    # gleiche Person, andere Schreibweise: Personalnummer am Mitarbeiter eintragen → Zuordnung über die Nummer
    rev = P.call('mitarbeiter_hr')[1]['rev']
    hr(nutzer['Carla Probe']['id'], personalnummer='103')
    check('Personalnummer eindeutig (409)', P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': rev, 'personalnummer': '103'})[0] == 409)
    check('Personalnummer: ungültige Zeichen 422', P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': rev, 'personalnummer': 'ab cd'})[0] == 422)
    st, v2 = zeit(P, abteilungen=True)
    check('Option Abteilungen: Abteilung aus der Zeiterfassung als Änderung', any(z['art'] == 'geaendert' and z['name'] == 'Anna Beispiel' and 'Abteilung Geschäftsführung' in z['text'] for z in v2['zeilen']), v2['zeilen'][:6])
    # Übernahme in der Oberfläche (Importzentrale)
    pg.click('#vt-importe'); pg.wait_for_selector('#view-importe input[data-imp-datei="zeiterfassung"]', state='attached')
    check('Importzentrale: Importart „Abwesenheiten aus der Zeiterfassung“', 'Zeiterfassung' in pg.text_content('#view-importe .imp-art[data-art="zeiterfassung"]'))
    pg.set_input_files('#view-importe input[data-imp-datei="zeiterfassung"]', BERICHT)
    pg.wait_for_selector('#imp-neu', timeout=20000)
    txt = pg.inner_text('#view-importe')
    check('Oberfläche: Vorschau über die Personalnummer (Carla statt neuer Karla)', 'Hans Neumann' in txt and 'Karla' not in txt and 'Carla Probe' in txt, txt[:700])
    pg.screenshot(path=os.path.join(SH, 'hr_zeiterfassung_1280.png'), full_page=True)
    pg.set_viewport_size({'width': 390, 'height': 844})
    check('390px: Vorschau ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    pg.screenshot(path=os.path.join(SH, 'hr_zeiterfassung_390.png'), full_page=True)
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#imp-ok'); pg.wait_for_selector('#imp-ergebnis')
    r = P.call('hr_verwaltung&jahr=2025')[1]
    ze = sorted((e['name'], e['art'], e['von'], e['bis'], e['urlaubAbzug'], e['status']) for e in r['eintraege'] if e['quelle'] == 'zeiterfassung')
    check('Übernommen: Zeiträume (über Wochenenden zusammengefasst), genehmigt', ze == [
        ('Bernd Muster', 'K', '2025-03-05', '2025-03-05', True, 'genehmigt'), ('Carla Probe', 'U', '2025-03-17', '2025-03-18', False, 'genehmigt'),
        ('Erika Editor', 'K', '2025-02-10', '2025-02-14', False, 'genehmigt'), ('Erika Editor', 'U', '2025-03-24', '2025-03-28', False, 'genehmigt'),
        ('Hans Neumann', 'U', '2025-02-27', '2025-03-04', False, 'genehmigt')], ze)
    kk = {p_['name']: p_['konto'] for p_ in r['personen']}
    check('Konto: Krankheit zählt nie gegen den Urlaub – auch „Krank ohne AU / vom Urlaub abgezogen“ nicht (Inhaber 30.10.2026), Hinweis bleibt gespeichert', kk['Bernd Muster']['genommen'] == 0 and kk['Erika Editor']['genommen'] == 5
          and kk['Hans Neumann']['genommen'] == 4, {k: kk[k]['genommen'] for k in ('Bernd Muster', 'Erika Editor', 'Hans Neumann')})
    check('Eintrag der Personalstelle (K 20.–21.01.) unverändert', any(e['name'] == 'Bernd Muster' and e['art'] == 'K' and e['von'] == '2025-01-20' and e['quelle'] == 'personalstelle' for e in r['eintraege']))
    pm = {p_['name']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen']}
    check('Übernommen: Personalnummern gespeichert, neue Mitarbeiter mit Abteilung, bestehende Abteilung unverändert (Option aus)',
          [pm[n]['personalnummer'] for n in ('Anna Beispiel', 'Bernd Muster', 'Carla Probe', 'Erika Editor', 'Hans Neumann', 'Ina Ohnenummer')] == ['101', '102', '103', '104', '105', '']
          and pm['Hans Neumann']['abteilung'] == 'Produktion' and pm['Anna Beispiel']['abteilung'] == 'GF' and pm['Hans Neumann']['zugang'] is False,
          {n: (pm[n]['personalnummer'], pm[n]['abteilung']) for n in pm if n in ('Anna Beispiel', 'Hans Neumann', 'Ina Ohnenummer')})
    # erneute Übernahme ersetzt die frühere, veralteter Stand wird abgewiesen
    st, v3 = zeit(P)
    check('erneut: 5 frühere Einträge ersetzt, keine neuen Mitarbeiter, 7 Tage unverändert', v3['zahlen']['entfaellt'] == 5 and not any(z['art'] == 'neu' and z['schluessel'] != 'Abwesenheiten' for z in v3['zeilen'])
          and v3['zahlen']['unveraendert'] == 7, v3['zahlen'])
    rev = P.call('mitarbeiter_hr')[1]['rev']
    hr(nutzer['Carla Probe']['id'], pos=3)
    check('Übernahme mit veraltetem Stand: 409', zeit(P, True, v3['stand'])[0] == 409)
    st, v3 = zeit(P)
    check('Übernahme mit aktuellem Stand: 200', zeit(P, True, v3['stand'])[0] == 200)
    r = P.call('hr_verwaltung&jahr=2025')[1]
    check('… keine doppelten Einträge oder Mitarbeiter', len([e for e in r['eintraege'] if e['quelle'] == 'zeiterfassung']) == 5 and len(r['personen']) == anzahl_personen + 2, (len(r['personen']), anzahl_personen))
    # gleicher Name, andere Personalnummer: andere Person – nie automatisch zuordnen, Personalnummer nicht überschreiben
    D2 = json.loads(json.dumps(D))
    for z in D2['blaetter'][0]['grid']:
        if z[0] == 'Anna' and z[1] == 'Beispiel': z[7] = '199'
    b2 = {'art': 'zeiterfassung', 'daten': D2, 'quelle': 'Abwesenheitsbericht_Muster.xlsx', 'optionen': {}}
    st, v4 = P.call('import_pruefen', b2)
    z4 = {(z['art'], z['name']): z for z in v4.get('zeilen', []) if z['schluessel'] != 'Abwesenheiten'}
    check('gleicher Name, andere Personalnummer: als neu mit Hinweis, nicht der bestehenden Anna zugeordnet',
          st == 200 and ('neu', 'Anna Beispiel') in z4 and 'Nr. 199' == z4[('neu', 'Anna Beispiel')]['schluessel']
          and 'ähnlich: Anna Beispiel' in z4[('neu', 'Anna Beispiel')]['text']
          and not any(z['art'] == 'geaendert' and z['name'] == 'Anna Beispiel' for z in v4['zeilen']), (st, sorted(z4)))

    # Personalstelle ändert die Art: der Hinweis „vom Urlaub abgezogen“ entfällt
    eb = next(e for e in r['eintraege'] if e['quelle'] == 'zeiterfassung' and e['name'] == 'Bernd Muster')
    st, x = P.call('hr_eintrag_save', {'id': eb['id'], 'person': eb['person'], 'art': 'G', 'von': eb['von'], 'bis': eb['bis']})
    r = P.call('hr_verwaltung&jahr=2025')[1]
    eb2 = next(e for e in r['eintraege'] if e['id'] == eb['id'])
    check('Art geändert: Hinweis „vom Urlaub abgezogen“ entfällt, zählt weiter nicht gegen den Urlaub', st == 200 and eb2['urlaubAbzug'] is False and {p_['name']: p_['konto'] for p_ in r['personen']}['Bernd Muster']['genommen'] == 0, (st, x, eb2))
    # erneuter Import nach Korrekturen der Personalstelle (Storno, geänderte Art): Korrektur geht vor, nichts wird wieder gebucht
    ek = next(e for e in r['eintraege'] if e['quelle'] == 'zeiterfassung' and e['name'] == 'Erika Editor' and e['art'] == 'K')
    st_s, _ = P.call('hr_eintrag_save', {'id': ek['id'], 'stornieren': True, 'grund': 'war Urlaub, Zeiterfassung falsch'})
    st, v5 = zeit(P)
    zk = {z['name']: z['text'] for z in v5.get('zeilen', []) if 'Korrektur der Personalstelle' in z['text']}
    check('erneuter Import, Vorschau: Storno und geänderte Art als „abweichend, nicht übernommen (Korrektur der Personalstelle)“', st_s == 200 and st == 200
          and '10.02.2025 (storniert statt K)' in zk.get('Erika Editor', '') and '05.03.2025 (G statt K)' in zk.get('Bernd Muster', ''), (st_s, st, zk))
    st, _ = zeit(P, True, v5['stand'])
    r = P.call('hr_verwaltung&jahr=2025')[1]
    ze2 = sorted((e['name'], e['art'], e['von'], e['bis'], e['status']) for e in r['eintraege'] if e['quelle'] == 'zeiterfassung')
    ek2 = next((e for e in r['eintraege'] if e['id'] == ek['id']), None)
    check('erneuter Import übernommen: Storno samt Grund bleibt, Krankheit nicht wieder genehmigt, geänderte Art bleibt', st == 200 and ek2 and ek2['status'] == 'storniert'
          and (ek2.get('entscheidung') or {}).get('grund') == 'war Urlaub, Zeiterfassung falsch' and ('Erika Editor', 'K', '2025-02-10', '2025-02-14', 'genehmigt') not in ze2
          and ('Bernd Muster', 'G', '2025-03-05', '2025-03-05', 'genehmigt') in ze2 and ('Bernd Muster', 'K', '2025-03-05', '2025-03-05', 'genehmigt') not in ze2
          and ('Carla Probe', 'U', '2025-03-17', '2025-03-18', 'genehmigt') in ze2, (st, ek2, ze2))
    # gekürzt, danach verschoben: ein erneuter Import bucht die ursprünglichen Tage nicht wieder (Feld „import“ vom ersten Ändern)
    ec = next(e for e in r['eintraege'] if e['quelle'] == 'zeiterfassung' and e['name'] == 'Carla Probe')
    st_k, _ = P.call('hr_eintrag_save', {'id': ec['id'], 'person': ec['person'], 'art': 'U', 'von': '2025-03-17', 'bis': '2025-03-17'})
    st_v, _ = P.call('hr_eintrag_save', {'id': ec['id'], 'person': ec['person'], 'art': 'U', 'von': '2025-03-19', 'bis': '2025-03-19'})
    st, v6 = zeit(P)
    zk = {z['name']: z['text'] for z in v6.get('zeilen', []) if 'Korrektur der Personalstelle' in z['text']}
    check('gekürzt und verschoben: Vorschau meldet die ursprünglichen Tage als Korrektur der Personalstelle', st_k == 200 and st_v == 200 and st == 200
          and '17.03.2025 (entfernt statt U)' in zk.get('Karla Probe', '') and '18.03.2025 (entfernt statt U)' in zk.get('Karla Probe', ''), (st_k, st_v, zk))   # Name wie im Bericht
    st, _ = zeit(P, True, v6['stand'])
    r = P.call('hr_verwaltung&jahr=2025')[1]
    zc = sorted((e['von'], e['bis'], e['status']) for e in r['eintraege'] if e['quelle'] == 'zeiterfassung' and e['name'] == 'Carla Probe')
    check('… übernommen: kein neuer Eintrag für die gekürzten Tage, die Korrektur bleibt', st == 200 and zc == [('2025-03-19', '2025-03-19', 'genehmigt')], (st, zc))

    # ── Verwaltung → Mitarbeiter (Personalstelle ohne Administratorrechte): nur HR-Angaben ──
    pg.click('#vt-users'); pg.wait_for_selector('#view-users tr[data-hr-uid]')
    check('Personalstelle: Mitarbeiterliste mit HR-Angaben, ohne Rollen/Rechte', 'Rest' in pg.text_content('#view-users') and pg.locator('#us-zu-rollen').count() == 0
          and pg.locator('#user-add').count() == 0)
    pg.click(f'#view-users tr[data-hr-uid="{ids["erika"]}"]'); pg.wait_for_selector('#dlg-hr-person[open]')
    pg.fill('#dlg-hr-person [name="hr_abteilung"]', 'Vertrieb'); pg.fill('#dlg-hr-person [name="hr_anspruch"]', '31')
    check('Dialog: „Resturlaub verfällt“ mit Verfallstag, Standard angehakt', pg.is_checked('#dlg-hr-person [name="hr_verfall"]')
          and 'verfällt am 31.03.' in pg.text_content('#dlg-hr-person #hr-teil'))
    pg.uncheck('#dlg-hr-person [name="hr_verfall"]')
    pg.locator('#dlg-hr-person').screenshot(path=os.path.join(SH, 'hr_verwaltung_verfall_dialog_1280.png'))
    pg.click('#dlg-hr-person [type="submit"]'); pg.wait_for_selector('#dlg-hr-person[open]', state='hidden')
    pg.wait_for_selector(f'#view-users tr[data-hr-uid="{ids["erika"]}"] .hr-kein-verfall')   # Liste nach dem Speichern neu geladen
    pe = {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[ids['erika']]
    check('Oberfläche: Abteilung und Anspruch gespeichert', pe['abteilung'] == 'Vertrieb' and pe['jahre'][str(dt.date.today().year)]['anspruch'] == 31, pe)
    check('Oberfläche: „Resturlaub verfällt“ abgehakt gespeichert, Liste zeigt „kein Verfall“', pe['verfall'] is False
          and pg.locator(f'#view-users tr[data-hr-uid="{ids["erika"]}"] .hr-kein-verfall').count() == 1
          and pg.locator('#view-users .hr-kein-verfall').count() == 1, pe.get('verfall'))
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_kein_verfall_1280.png'), full_page=True)
    pg.click(f'#view-users tr[data-hr-uid="{ids["erika"]}"]'); pg.wait_for_selector('#dlg-hr-person[open]')
    check('… beim nächsten Öffnen ohne Haken', not pg.is_checked('#dlg-hr-person [name="hr_verfall"]'))
    pg.check('#dlg-hr-person [name="hr_verfall"]')
    pg.click('#dlg-hr-person [type="submit"]'); pg.wait_for_selector('#dlg-hr-person[open]', state='hidden')
    pg.wait_for_function("document.querySelectorAll('#view-users .hr-kein-verfall').length === 0")
    check('… wieder angehakt: verfällt, kein Kennzeichen', {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[ids['erika']]['verfall'] is True
          and pg.locator('#view-users .hr-kein-verfall').count() == 0)
    # Zweite Sitzung der Personalstelle ändert denselben Mitarbeiter, während der Dialog offen ist: Hinweis und neue Fassung statt Überschreiben
    J0_ = dt.date.today().year
    erika_ = lambda: {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[ids['erika']]   # noqa: E731
    pg.click(f'#view-users tr[data-hr-uid="{ids["erika"]}"]'); pg.wait_for_selector('#dlg-hr-person[open]')
    st_b, _ = P.call('mitarbeiter_hr_save', {'nutzer': ids['erika'], 'rev': P.call('mitarbeiter_hr')[1]['rev'], 'jahr': J0_, 'anspruch': 29})
    pg.fill('#dlg-hr-person [name="hr_abteilung"]', 'Einkauf'); pg.click('#dlg-hr-person [type="submit"]')
    pg.wait_for_function("document.querySelector('#dlg-hr-person .form-err').textContent !== '' || !document.querySelector('#dlg-hr-person').open")
    pe = erika_()
    check('zweite Sitzung ändert denselben Mitarbeiter: Hinweis, Anspruch nicht überschrieben, neue Fassung im Dialog', st_b == 200 and pg.is_visible('#dlg-hr-person')
          and 'inzwischen' in pg.text_content('#dlg-hr-person .form-err') and pe['jahre'][str(J0_)]['anspruch'] == 29 and pe['abteilung'] == 'Vertrieb'
          and pg.input_value('#dlg-hr-person [name="hr_anspruch"]') == '29' and pg.input_value('#dlg-hr-person [name="hr_abteilung"]') == 'Vertrieb', (st_b, pe['abteilung'], pe['jahre']))
    sicht_ = pg.evaluate("(() => { const e = document.querySelector('#dlg-hr-person .form-err'), r = e.getBoundingClientRect(), b = e.closest('.dlg-body').getBoundingClientRect(); return r.height > 0 && r.top >= b.top && r.bottom <= b.bottom + 1; })()")
    check('… Hinweis im Dialog sichtbar (nicht unter dem Rand oder auf Höhe 0)', sicht_)
    pg.locator('#dlg-hr-person').screenshot(path=os.path.join(SH, 'hr_mitarbeiter_konflikt_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.screenshot(path=os.path.join(SH, 'hr_mitarbeiter_konflikt_390.png')); pg.set_viewport_size({'width': 1280, 'height': 900})
    st_b, _ = P.call('mitarbeiter_hr_save', {'nutzer': ids['lena'], 'rev': P.call('mitarbeiter_hr')[1]['rev'], 'pos': 2})
    pg.fill('#dlg-hr-person [name="hr_abteilung"]', 'Einkauf'); pg.click('#dlg-hr-person [type="submit"]'); pg.wait_for_selector('#dlg-hr-person[open]', state='hidden')
    pe = erika_()
    check('… nur ein anderer Mitarbeiter geändert: Speichern klappt ohne Rückfrage, beide Änderungen bleiben', st_b == 200 and pe['abteilung'] == 'Einkauf'
          and pe['jahre'][str(J0_)]['anspruch'] == 29, (st_b, pe['abteilung'], pe['jahre']))
    rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['erika'], abteilung='Vertrieb', jahr=J0_, anspruch=31)
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_personal_1280.png'), full_page=True)
    pg.click('#vt-urlaub'); pg.wait_for_selector('#hr-einst')
    check('Verwaltung → Urlaub: Sperren und Ferien aus der HR', pg.locator('#hr-sperren .hr-zr').count() == 1 and pg.locator('#hr-ferien .hr-zr').count() == 1)
    J0_ = dt.date.today().year
    check('Verwaltung → Urlaub: Sperren aus den Urlaubsregeln angehakt mit Vorschau (dieses und nächstes Jahr), Regeltext vorbelegt',
          pg.is_checked('#hr-regelsperren') and pg.locator('#hr-autosperren li').count() == 4 and f'Ostergeschäft {J0_}' in pg.text_content('#hr-autosperren')
          and pg.input_value('#hr-regeln').startswith('1. Urlaubsanspruch'))
    pg.uncheck('#hr-regelsperren')
    check('… abgehakt: Vorschau ausgeblendet', not pg.is_visible('#hr-autosperren'))
    pg.fill('#hr-regeln', '1. Test\nNur ein Test.')
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url) as antwort:
        pg.click('#hr-einst [type="submit"]')
    pg.wait_for_selector('#hr-regelsperren')
    v_ = P.call('mitarbeiter_hr')[1]
    check('Oberfläche: Schalter und Regeltext gespeichert', antwort.value.status == 200 and v_['regelSperren'] is False and v_['regeln'] == '1. Test\nNur ein Test.'
          and not pg.is_checked('#hr-regelsperren'), antwort.value.status)
    pg.check('#hr-regelsperren'); pg.click('#hr-regeln-vorlage')
    check('… „Vorlage einsetzen“ füllt den Standardtext', pg.input_value('#hr-regeln') == v_['regelnStandard'])
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_urlaubsregeln_1280.png'), full_page=True)
    pg.click('[data-plus="hr-ferien"]')
    zr = pg.locator('#hr-ferien .hr-zr').nth(1).locator('input')
    zr.nth(0).fill(f'{Y}-10-05'); zr.nth(1).fill(f'{Y}-10-16'); zr.nth(2).fill('Herbstferien')
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url) as antwort:   # auf die Antwort warten, nicht nur auf die Zeilen
        pg.click('#hr-einst [type="submit"]')
    check('Verwaltung → Urlaub: Speichern ohne Fehler', antwort.value.status == 200 and not pg.text_content('#hr-einst-err'), antwort.value.status)
    check('Verwaltung → Urlaub: Ferien gespeichert', len(P.call('mitarbeiter_hr')[1]['ferien']) == 2)
    # zweite Sitzung der Personalstelle speichert dazwischen: Hinweis (409) statt stillem Überschreiben, ohne „rev“ (ältere Oberfläche) wie bisher
    v_ = P.call('mitarbeiter_hr')[1]
    st_b, r_b = P.call('hr_einstellungen_save', {'sperren': v_['sperren'] + [{'von': f'{Y}-12-30', 'bis': f'{Y}-12-30', 'text': 'Inventur'}], 'ferien': v_['ferien'], 'rev': v_['einstRev']})
    st_c, _ = P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'regeln': 'Andere Regeln', 'rev': v_['einstRev']})
    check('Verwaltung → Urlaub: zweites Speichern mit altem Stand → 409, Sperre der ersten Sitzung bleibt', st_b == 200 and r_b['einstRev'] == v_['einstRev'] + 1 and st_c == 409
          and any(s_['text'] == 'Inventur' for s_ in P.call('mitarbeiter_hr')[1]['sperren']) and P.call('mitarbeiter_hr')[1]['regeln'] != 'Andere Regeln', (st_b, st_c))
    # dieselbe Sitzung schaltet dazwischen die Urlaubsanträge um (aus und wieder an): das gibt ihr keinen neuen Stand des Formulars
    st_t = []
    for _ in range(2):
        with pg.expect_response(lambda r_: 'action=hr_antraege_save' in r_.url) as schalter:
            pg.click('#hr-antraege')
        pg.wait_for_function('!document.querySelector("#hr-antraege").disabled')
        st_t.append(schalter.value.status)
    pg.fill('#hr-regeln', '1. Test\nZweite Fassung.')
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url) as antwort:
        pg.click('#hr-einst [type="submit"]')
    if antwort.value.status == 409:
        pg.wait_for_function("document.querySelector('#hr-einst-err').textContent !== ''")
    check('Oberfläche: inzwischen gespeichert, dazwischen Urlaubsanträge umgeschaltet → trotzdem Hinweis (409), nichts überschrieben', st_t == [200, 200]
          and antwort.value.status == 409 and 'inzwischen' in pg.text_content('#hr-einst-err')
          and any(s_['text'] == 'Inventur' for s_ in P.call('mitarbeiter_hr')[1]['sperren']), (st_t, antwort.value.status, pg.text_content('#hr-einst-err')))
    v_ = P.call('mitarbeiter_hr')[1]
    assert P.call('hr_einstellungen_save', {'sperren': [s_ for s_ in v_['sperren'] if s_['text'] != 'Inventur'], 'ferien': v_['ferien']})[0] == 200
    pg.goto(B + '/admin/#urlaub'); pg.reload(); pg.wait_for_selector('#hr-uebertrag-bis')
    check('Verwaltung → Urlaub: Verfallstag vorbelegt (31.03.)', pg.input_value('#hr-uebertrag-bis').endswith('-03-31') and '31.03.' in pg.text_content('#hr-uebertrag-anzeige'))
    pg.fill('#hr-uebertrag-bis', f'{Y}-04-15')
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url):
        pg.click('#hr-einst [type="submit"]')
    pg.wait_for_function('document.querySelector("#hr-uebertrag-anzeige") && document.querySelector("#hr-uebertrag-anzeige").textContent.includes("15.04.")')
    check('Oberfläche: Verfallstag 15.04. gespeichert, Ferien bleiben', P.call('mitarbeiter_hr')[1]['uebertragBis'] == '04-15' and len(P.call('mitarbeiter_hr')[1]['ferien']) == 2)
    # Übergangsregel „Verfällt erstmals“: Auswahl mit „jedes Jahr“, gespeichert mit den übrigen Einstellungen
    check('Verwaltung → Urlaub: „Verfällt erstmals“ vorbelegt mit „jedes Jahr“', pg.input_value('#hr-verfall-ab') == '' and 'jedes Jahr am 15.04.' in pg.text_content('#hr-uebertrag-anzeige'))
    pg.select_option('#hr-verfall-ab', str(heute_.year + 1))
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url) as antwort:
        pg.click('#hr-einst [type="submit"]')
    pg.wait_for_function(f'document.querySelector("#hr-uebertrag-anzeige") && document.querySelector("#hr-uebertrag-anzeige").textContent.includes("erstmals am 15.04.{heute_.year + 1}")')
    check('Oberfläche: Übergangsregel gespeichert, Hinweis nennt das Jahr ohne Verfall', antwort.value.status == 200 and P.call('mitarbeiter_hr')[1]['verfallAb'] == heute_.year + 1
          and f'Resturlaub aus {heute_.year - 1} bleibt {heute_.year} ganz erhalten' in pg.text_content('#hr-uebertrag-anzeige'), pg.text_content('#hr-uebertrag-anzeige'))
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_urlaub_1280.png'), full_page=True)
    v_ = P.call('mitarbeiter_hr')[1]
    assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'uebertragBis': '03-31', 'verfallAb': None})[0] == 200
    # E-Mails: gespeicherte Steuerberater-Adresse, ändern sperrt die Knöpfe bis zum Speichern, senden mit Rückfrage
    check('E-Mails-Karte: Steuerberater-Adresse und Tag aus den Einstellungen, Erinnerung ohne Kandidaten gesperrt', pg.input_value('#hrm-stb-adresse') == 'kanzlei@example.org'
          and pg.input_value('#hrm-stb-tag') == '5' and pg.is_disabled('#hr-mail [data-hr-mail="erinnerung"]') and pg.is_enabled('#hr-mail [data-hr-mail="steuerberater"]'))
    pg.fill('#hrm-stb-adresse', 'neu@example.org'); pg.select_option('#hrm-stb-tag', '12')
    check('… Änderung: Knöpfe gesperrt mit Hinweis „bitte speichern“', pg.is_disabled('#hr-mail [data-hr-mail="steuerberater"]') and 'speichern' in pg.text_content('#hr-mail-hinweis'))
    with pg.expect_response(lambda r_: 'action=hr_mail_save' in r_.url) as antwort:
        pg.click('#hr-mail [type="submit"]')
    pg.wait_for_function("document.querySelector('#hr-mail [data-hr-mail=steuerberater]') && !document.querySelector('#hr-mail [data-hr-mail=steuerberater]').disabled")
    me_ = P.call('mitarbeiter_hr')[1]['mail']['einst']['steuerberater']
    check('Oberfläche: E-Mail-Einstellungen gespeichert, Knöpfe wieder frei', antwort.value.status == 200 and me_['adresse'] == 'neu@example.org' and me_['tag'] == 12, me_)
    n0 = len(smtp.messages)
    pg.click('#hr-mail [data-hr-mail="steuerberater"]'); pg.wait_for_selector('#dlg-confirm[open]')
    check('… Senden fragt nach (Adresse und Monate)', 'neu@example.org' in pg.text_content('#confirm-body') and mtext(VOR) in pg.text_content('#confirm-body'))
    with pg.expect_response(lambda r_: 'action=hr_steuerberater_senden' in r_.url) as antwort:
        pg.click('#confirm-body .btn.primary')
    until(lambda: len(smtp.messages) >= n0 + 1)
    pg.wait_for_selector('#hrm-verlauf li')
    check('Oberfläche: Übersicht an den Steuerberater gesendet, Verlauf zeigt den Versand', antwort.value.status == 200 and smtp.messages[n0]['to'] == ['neu@example.org']
          and 'Steuerberater' in pg.text_content('#hrm-verlauf li'))
    check('… Verlauf nennt die Bitte um Erklärung (unentschuldigt) mit Namen', 'Unentschuldigt: Bitte um Erklärung an Fritz Frist' in pg.text_content('#hrm-verlauf'), pg.text_content('#hrm-verlauf')[:300])
    pg.locator('#hr-mail').screenshot(path=os.path.join(SH, 'hr_verwaltung_mails_1280.png'))
    assert P.call('hr_mail_save', {'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 5}})[0] == 200
    # Schalter „Urlaubsanträge über die Plattform“: sofort wirksam, ohne „Speichern“
    check('Verwaltung → Urlaub: Schalter „Urlaubsanträge“ eingeschaltet', pg.is_checked('#hr-antraege') and pg.text_content('#hr-antraege-t') == 'Eingeschaltet')
    pg.click('#hr-antraege'); pg.wait_for_function('document.querySelector("#hr-antraege-t").textContent === "Ausgeschaltet" && !document.querySelector("#hr-antraege").disabled')
    check('Oberfläche: Urlaubsanträge per Schalter ausgeschaltet', P.call('mitarbeiter_hr')[1]['antraege'] is False and not pg.is_checked('#hr-antraege'))
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_urlaub_antraege_aus_1280.png'), full_page=True)
    ctx.close()
    # Mitarbeiterin sieht kein Antragsformular, sondern den Hinweis (Desktop und Handy)
    for breite in (1280, 390):
        ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', breite)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-konto .hr-wert')
        check(f'{breite}px: Urlaubsanträge aus – Formular ausgeblendet, Hinweis sichtbar, „Meine Einträge“ bleibt',
              pg.is_hidden('#antrag') and pg.is_visible('#antrag-aus') and 'Personalstelle' in pg.text_content('#antrag-aus')
              and pg.is_hidden('#antrag-aus a') and pg.is_visible('#mein-liste')
              and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
        pg.screenshot(path=os.path.join(SH, f'hr_mein_antraege_aus_{breite}.png'), full_page=True)
        ctx.close()
    # Eintritt im Jahr: „Mein Urlaub“ zeigt den anteiligen Anspruch mit Hinweis (Erika: 30 Tage, Eintritt 01.03. → 10 Monate = 25)
    rev = P.call('mitarbeiter_hr')[1]['rev']
    hr(ids['erika'], eintritt=f'{Y}-03-01')
    for breite in (1280, 390):
        ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', breite)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-konto .hr-wert')
        if Y != dt.date.today().year:
            pg.click('#tab-mein [data-jahr="1"]'); pg.wait_for_function(f'document.querySelector("#mein-titel").textContent === "Mein Urlaub {Y}"')
        pg.wait_for_selector('#mein-konto :text("anteilig ab Eintritt")')
        txt_ = pg.evaluate("(() => { const w = [...document.querySelectorAll('#mein-konto .hr-wert')].find((x) => x.querySelector('span').textContent === 'Anspruch');"
                           " return w ? [w.querySelector('b').textContent, (w.querySelector('small') || {}).textContent || ''] : null; })()")
        check(f'{breite}px: Mein Urlaub – Anspruch anteilig ab Eintritt 01.03.{Y} (25 von 30 Tagen), ohne waagerechtes Scrollen',
              txt_ == ['25', f'anteilig ab Eintritt 01.03.{Y}'] and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), txt_)
        pg.screenshot(path=os.path.join(SH, f'hr_mein_eintritt_{breite}.png'), full_page=True)
        ctx.close()
    # Verwaltung → Mitarbeiter: Dialog mit Eintritt im laufenden Jahr zeigt das Ergebnis (volle Monate, x von y Tagen)
    JE = dt.date.today().year
    hr(ids['erika'], eintritt=f'{JE}-03-01')
    ke_ = next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={JE}')[1]['personen'] if p_['id'] == PE)['konto']
    tz_ = lambda x: str(int(x)) if float(x) == int(x) else str(x).replace('.', ',')
    for breite in (1280, 390):
        ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5', breite)
        pg.goto(B + '/admin/#users'); pg.wait_for_selector(f'#view-users tr[data-hr-uid="{ids["erika"]}"]')
        pg.click(f'#view-users tr[data-hr-uid="{ids["erika"]}"]'); pg.wait_for_selector('#dlg-hr-person[open] [name="hr_eintritt"]')
        hint_ = pg.text_content('#dlg-hr-person #hr-eintritt-hint')
        check(f'{breite}px Mitarbeiter-Dialog: Eintritt {JE} vorbelegt, Hinweis mit vollen Monaten und anteiligem Anspruch, Anspruch-Feld = voller Jahreswert',
              pg.input_value('#dlg-hr-person [name="hr_eintritt"]') == f'{JE}-03-01' and ke_['anteilig']['monate'] == 10
              and f'Eintritt 01.03.{JE}: {JE} anteilig – 10 volle Monate, {tz_(ke_["anspruch"])} von {tz_(ke_["anspruchVoll"])} Tagen' in hint_
              and pg.input_value('#dlg-hr-person [name="hr_anspruch"]') == tz_(ke_['anspruchVoll'])
              and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), (hint_, ke_))
        pg.locator('#dlg-hr-person #hr-eintritt-hint').scroll_into_view_if_needed()
        pg.screenshot(path=os.path.join(SH, f'hr_verwaltung_eintritt_dialog_{breite}.png'))
        ctx.close()
    # Verwaltung → Mitarbeiter (Administrator): Resturlaub in Einzahl und Mehrzahl – Spalte und Dialog. Kontostand der Antwort
    # nachgestellt (−1 Tag ergibt sich z. B. bei neuen Mitarbeitern ohne Urlaubsanspruch durch den Betriebsurlaub 24.12./31.12.)
    ctx, pg = anmelden('admin', PW, '198.51.100.2')
    def rest_setzen(route):
        r = route.fetch(); j = r.json()
        for p_ in j.get('personen', []):
            if p_['nutzer'] == ids['erika']: p_['konto']['rest'] = -1
        route.fulfill(response=r, json=j)
    pg.route('**/api/?action=mitarbeiter_hr*', rest_setzen)
    pg.goto(B + '/admin/#users'); pg.wait_for_selector(f'#view-users tr[data-uid="{ids["erika"]}"] td.u-urlaub span')
    spalte_ = pg.text_content(f'#view-users tr[data-uid="{ids["erika"]}"] td.u-urlaub span').strip()
    pg.click(f'#view-users tr[data-uid="{ids["erika"]}"]'); pg.wait_for_selector(f'#dlg-user[open] p.hint:has-text("Urlaub {JE}:")')
    dialog_ = pg.text_content(f'#dlg-user p.hint:has-text("Urlaub {JE}:")')
    check('Verwaltung → Mitarbeiter: Resturlaub „−1 Tag“ in der Einzahl (Spalte und Dialog)', spalte_ == '−1 Tag' and f'Urlaub {JE}: −1 Tag Rest' in dialog_, (spalte_, dialog_))
    ctx.close()
    hr(ids['erika'], eintritt=None)
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5', 390)
    pg.goto(B + '/admin/#urlaub'); pg.wait_for_selector('#hr-uebertrag-bis')
    check('390px Verwaltung → Urlaub: Verfallstag und Schalter ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
          and pg.is_visible('#hr-antraege-t') and pg.text_content('#hr-antraege-t') == 'Ausgeschaltet')
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_urlaub_390.png'), full_page=True)
    pg.locator('#hr-mail').screenshot(path=os.path.join(SH, 'hr_verwaltung_mails_390.png'))
    pg.click('#hr-antraege'); pg.wait_for_function('document.querySelector("#hr-antraege-t").textContent === "Eingeschaltet" && !document.querySelector("#hr-antraege").disabled')
    check('Oberfläche: Urlaubsanträge wieder eingeschaltet', P.call('mitarbeiter_hr')[1]['antraege'] is True and pg.is_checked('#hr-antraege'))
    pg.goto(B + '/admin/#users'); pg.wait_for_selector(f'#view-users tr[data-hr-uid="{ids["erika"]}"]')
    pg.click(f'#view-users tr[data-hr-uid="{ids["erika"]}"]'); pg.wait_for_selector('#dlg-hr-person[open] [name="hr_verfall"]')
    check('390px Mitarbeiter-Dialog: „Resturlaub verfällt“ und „Eintritt“ mit Hinweis sichtbar, ohne waagerechtes Scrollen', pg.is_visible('#dlg-hr-person [name="hr_verfall"]')
          and pg.is_visible('#dlg-hr-person [name="hr_eintritt"]') and 'anteilig' in pg.text_content('#dlg-hr-person #hr-eintritt-hint')
          and pg.evaluate("(() => { const d = document.querySelector('#dlg-hr-person'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.locator('#dlg-hr-person').screenshot(path=os.path.join(SH, 'hr_verwaltung_verfall_dialog_390.png'))
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-hr-person[open]', state='hidden')
    pg.goto(B + '/module/hr/#kalender'); pg.wait_for_selector('#kal-eintragen:not([hidden])')
    pg.click('#kal-eintragen'); pg.wait_for_selector('#dlg-eintrag[open]')
    pg.select_option('#eintrag-art', 'F'); pg.wait_for_selector('#eintrag-mail-feld:not([hidden])')
    check('390px Dialog „Abwesenheit eintragen“ mit „Unentschuldigt“: Haken sichtbar, ohne waagerechtes Scrollen', pg.is_visible('#eintrag-mail')
          and pg.evaluate("(() => { const d = document.querySelector('#dlg-eintrag'); return d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()"))
    pg.locator('#dlg-eintrag').screenshot(path=os.path.join(SH, 'hr_eintrag_unentschuldigt_390.png'))
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-eintrag[data-warnung]')   # geändert: erst Rückfrage, dann schließen
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-eintrag[open]', state='hidden')
    ctx.close()

    # ── Verwaltung → Mitarbeiter: Eintrag ohne Mitarbeiter einzeln zuordnen (abweichender Name) ──
    alt = dokument('hr-personal')
    alt['personen'].append({'id': 'pute', 'vorname': 'Ute', 'nachname': 'Neu', 'abteilung': 'Lager', 'pos': 43, 'aktiv': True, 'personalnummer': '9903'})
    alt['rev'] = alt.get('rev', 0) + 1
    storage_write('hr-personal', alt)
    for breite in (390, 1280):
        ctx, pg = anmelden('admin', PW, '198.51.100.2', breite)
        pg.goto(B + '/admin/#users'); pg.wait_for_selector('#hr-alt [data-hr-alt-einzeln]')
        check(f'{breite}px: Hinweis nennt ehemalige Mitarbeiter, „Einzeln zuordnen“ vorne', 'ehemalige Mitarbeiter' in pg.text_content('#hr-alt')
              and pg.locator('#hr-alt .btn.primary[data-hr-alt-einzeln]').count() == 1)
        pg.locator('#hr-alt').screenshot(path=os.path.join(SH, f'hr_ehemalige_hinweis_{breite}.png'))
        pg.click('#hr-alt [data-hr-alt-einzeln]'); pg.wait_for_selector('#dlg-hr-alt[open] li[data-eintrag="pute"]')
        breit = pg.evaluate("document.querySelector('#dlg-hr-alt').scrollWidth <= document.querySelector('#dlg-hr-alt').clientWidth + 1")
        check(f'{breite}px: Dialog „Einzeln zuordnen“ mit Eintrag und Mitarbeiterauswahl, ohne waagerechtes Scrollen', breit and pg.locator('#dlg-hr-alt li[data-eintrag="pute"] select option').count() > 3)
        pg.screenshot(path=os.path.join(SH, f'hr_alt_zuordnen_{breite}.png'))
        if breite == 1280:
            check('Vorschlag: eindeutig gleicher Nachname vorausgewählt (Nina Neu)', pg.input_value('#dlg-hr-alt li[data-eintrag="pute"] select') == ids['nina'])
            pg.click('#dlg-hr-alt li[data-eintrag="pute"] [data-zuordnen]'); pg.wait_for_selector('#dlg-hr-alt li[data-eintrag="pute"] .form-err:not(:empty)')
            check('Fehler des Servers im Dialog (verschiedene Personalnummern)', 'Personalnummern' in pg.text_content('#dlg-hr-alt li[data-eintrag="pute"] .form-err'))
            pg.select_option('#dlg-hr-alt li[data-eintrag="pute"] select', '')
            pg.click('#dlg-hr-alt li[data-eintrag="pute"] [data-zuordnen]'); pg.wait_for_function("document.querySelector('#dlg-hr-alt li[data-eintrag=\"pute\"] .form-err').textContent.includes('wählen')")
            check('ohne Auswahl: Hinweis im Dialog', 'Mitarbeiter wählen' in pg.text_content('#dlg-hr-alt li[data-eintrag="pute"] .form-err'))
            pg.select_option('#dlg-hr-alt li[data-eintrag="pute"] select', ids['otto'])
            pg.click('#dlg-hr-alt li[data-eintrag="pute"] [data-zuordnen]')
            pg.wait_for_selector('#dlg-hr-alt li[data-eintrag="pute"]', state='detached')
            pn = [p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer'] == ids['otto']]
            check('Oberfläche: Eintrag dem gewählten Mitarbeiter zugeordnet (zusammengeführt, Personalnummer übernommen)', len(pn) == 1 and pn[0]['personalnummer'] == '9903'
                  and 'pute' not in [p_['id'] for p_ in P.call('mitarbeiter_hr')[1]['personen']], pn)
        ctx.close()

    # ── Verwaltung → Mitarbeiter (Administrator): anlegen ohne Anmeldung, HR-Teil im Dialog ──
    ctx, pg = anmelden('admin', PW, '198.51.100.2')
    pg.click('#vt-users'); pg.wait_for_selector('#view-users tr[data-uid]')
    check('Navigation heißt „Mitarbeiter“, Spalten Abteilung und Urlaub', pg.text_content('#vt-users').strip() == 'Mitarbeiter' and 'Abteilung' in pg.text_content('#view-users thead')
          and 'Urlaub' in pg.text_content('#view-users thead'))
    pg.click('#user-add'); pg.wait_for_selector('#dlg-user[open]')
    pg.check('#user-body [name="zugang"][value="0"]')
    check('ohne Anmeldung: keine Felder für Passwort, Rolle, Rechte', pg.is_hidden('#user-body [name="password"]') and pg.is_hidden('#user-body .role-pick:not(.us-zugang)') and pg.is_visible('#hr-teil'))
    pg.fill('#user-body [name="vorname"]', 'Lisa'); pg.fill('#user-body [name="nachname"]', 'Lager')
    pg.fill('#user-body [name="hr_abteilung"]', 'Lager'); pg.uncheck('#user-body [name="hr_tag"][value="5"]'); pg.fill('#user-body [name="hr_anspruch"]', '25')
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_mitarbeiter_neu_1280.png'), full_page=True)
    pg.click('#user-body [type="submit"]'); pg.wait_for_selector('#dlg-user[open]', state='hidden')
    lisa = next(u for u in A.call('users')[1]['users'] if u['name'] == 'Lisa Lager')
    pl = {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[lisa['id']]
    check('Oberfläche: Mitarbeiter ohne Anmeldung mit HR-Angaben angelegt', lisa['zugang'] is False and pl['abteilung'] == 'Lager' and pl['arbeitstage'] == [1, 2, 3, 4]
          and pl['jahre'][str(dt.date.today().year)]['anspruch'] == 25, (lisa, pl))
    pg.wait_for_selector(f'#view-users tr[data-uid="{lisa["id"]}"]')
    check('Liste: „ohne Anmeldung“ statt Benutzername und Rolle', 'ohne Anmeldung' in pg.text_content(f'#view-users tr[data-uid="{lisa["id"]}"]'))
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_mitarbeiter_1280.png'), full_page=True)
    # eigener Eintrag: Urlaubsangaben gesperrt (Vier-Augen-Prinzip), Speichern des Dialogs funktioniert trotzdem
    pg.click(f'#view-users tr[data-uid="{ids["admin"]}"]'); pg.wait_for_selector('#dlg-user[open] #hr-teil')
    gesperrt = pg.evaluate('''["hr_anspruch", "hr_uebertrag", "hr_personalnummer", "hr_aktiv", "hr_verfall"].every((n) => document.querySelector(`#hr-teil [name="${n}"]`).disabled)
        && [...document.querySelectorAll('#hr-teil [name="hr_tag"]')].every((x) => x.disabled) && !document.querySelector('#hr-teil [name="hr_abteilung"]').disabled''')
    check('eigener Eintrag: Urlaubsangaben gesperrt mit Hinweis, Abteilung frei', gesperrt and 'andere Person der Personalstelle' in pg.text_content('#hr-teil'))
    sicht = pg.evaluate('''(() => { const a = getComputedStyle(document.querySelector('#hr-teil [name="hr_anspruch"]')), f = getComputedStyle(document.querySelector('#hr-teil [name="hr_abteilung"]'));
        const h = document.querySelector('#hr-teil .hr-eigen-hinweis'), l = document.querySelector('#hr-teil legend');
        return { grau: a.backgroundColor !== f.backgroundColor, cursor: a.cursor, oben: !!h && !!(l.compareDocumentPosition(h) & 4) && !!(h.compareDocumentPosition(document.querySelector('#hr-teil [name="hr_abteilung"]')) & 4) }; })()''')
    check('… gesperrte Felder sehen gesperrt aus (anderer Grund, Zeiger „nicht erlaubt“), Hinweis oben', sicht['grau'] and sicht['cursor'] == 'not-allowed' and sicht['oben'], sicht)
    pg.locator('#hr-teil').screenshot(path=os.path.join(SH, 'hr_verwaltung_eigene_angaben_1280.png'))
    pg.fill('#hr-teil [name="hr_abteilung"]', 'Geschäftsführung')
    pg.click('#user-body [type="submit"]'); pg.wait_for_selector('#dlg-user[open]', state='hidden')
    check('… Speichern des eigenen Dialogs klappt (Abteilung geändert)', {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[ids['admin']]['abteilung'] == 'Geschäftsführung')
    ctx.close()
    # Nur „Urlaub genehmigen“ (Gina): Reiter Anträge mit Knöpfen, ohne Personalstelle (Alle Einträge, Export, Verwaltungs-Links)
    for breite in (1280, 390):
        ctx, pg = anmelden('gina', 'Genehmigen-Zugang-77', '198.51.100.8', breite)
        pg.goto(B + '/module/hr/#antraege'); pg.wait_for_selector('.hr-antrag [data-genehmigen]')
        check(f'{breite}px Genehmigende: Anträge mit Knöpfen, ohne Export und „Alle Einträge“', pg.is_visible('[data-tab="antraege"]') and not pg.is_visible('[data-tab="export"]')
              and not pg.is_visible('#eintraege-tabelle') and not pg.is_visible('[data-verwaltung-link="users"]'))
        check(f'{breite}px Genehmigende: kein waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
        pg.screenshot(path=os.path.join(SH, f'hr_genehmigen_{breite}.png'), full_page=True)
        ctx.close()
    # Hier geht es um gewöhnliche Anträge: Planung so stellen, dass Anträge für Y nicht zur laufenden Vorplanung gehören
    # (sonst stehen sie für die Personalstelle unter „Jahresplanung“ – eigene Prüfung weiter unten). Am 31.12. beginnt die
    # Planung mit dem Beginn 31.12. – dann stattdessen ein Stichtag, der schon vorbei ist.
    PLAN_VOR = P.call('mitarbeiter_hr')[1]['planung']
    plan_setzen(**(dict(start='01-01', stichtag='01-02') if HEUTE_.strftime('%m-%d') == '12-31' else dict(start='12-31', stichtag='01-31')))
    # Personalstelle ohne Genehmigungsrecht (Vera): Anträge sichtbar, aber ohne Knöpfe, mit Hinweis
    ctx, pg = anmelden('vera', 'Genehmigen-Zugang-77', '198.51.100.9')
    pg.goto(B + '/module/hr/#antraege'); pg.wait_for_selector('.hr-antrag .hr-hinweis')
    check('Personalstelle ohne „Urlaub genehmigen“: Hinweis statt Knöpfe, „Alle Einträge“ sichtbar', pg.locator('.hr-antrag [data-genehmigen]').count() == 0
          and 'Urlaub genehmigen' in pg.text_content('.hr-antrag .hr-hinweis') and pg.is_visible('#eintraege-tabelle'))
    pg.screenshot(path=os.path.join(SH, 'hr_antraege_ohne_genehmigen_1280.png'), full_page=True)
    ctx.close()
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.goto(B + '/module/hr/')
    pg.wait_for_selector('#hr-app:not([hidden])')
    # Antrag genehmigen in der Oberfläche
    pg.click('[data-tab="antraege"]'); pg.wait_for_selector('.hr-antrag')
    pg.screenshot(path=os.path.join(SH, 'hr_antraege_1280.png'), full_page=True)
    pg.click('.hr-antrag [data-genehmigen]'); pg.wait_for_selector('.hr-leer')
    check('Oberfläche: Antrag genehmigt, keine offenen mehr', P.call('hr_verwaltung&jahr=' + str(Y))[1]['offen'] == [])
    plan_setzen(start=PLAN_VOR['start'], stichtag=PLAN_VOR['stichtag'])

    # Kalender der Personalstelle: Krankheit über den Monatswechsel nahe heute (für „± 2 Wochen“)
    heute_ = dt.date.today()
    grenze = dt.date(heute_.year + (heute_.month == 12), heute_.month % 12 + 1, 1)   # erster Tag des nächsten Monats
    if (grenze - heute_).days > 14: grenze = heute_.replace(day=1)
    PO = PE   # aktiv im Urlaubsplan, ohne Einträge in diesen Wochen
    st, r = P.call('hr_eintrag_save', {'person': PO, 'art': 'K', 'von': iso(grenze - dt.timedelta(days=3)), 'bis': iso(grenze + dt.timedelta(days=3))})
    check('Krankheit über den Monatswechsel eingetragen', st == 200, r)
    KRANK_WECHSEL = r['eintrag']['id'] if st == 200 else None
    pg.click('[data-tab="kalender"]'); pg.wait_for_selector('#kal-plan tbody tr')
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_1280.png'), full_page=True)
    # Abteilungen als durchgehender, dunklerer Balken mit Anzahl
    balken = pg.evaluate('''(() => {
      const rows = [...document.querySelectorAll('#kal-plan tbody tr')], spalten = document.querySelectorAll('#kal-plan thead th').length;
      let ok = true, cur = null, n = 0;
      const fertig = () => { if (cur && Number(cur.querySelector('small').textContent) !== n) ok = false; };
      for (const r of rows) { if (r.classList.contains('abt')) { fertig(); cur = r; n = 0; } else n++; }
      fertig();
      // Balken = alle Zellen der Zeile (im Monat mit „heute“ geteilt: Titel · Heute-Säule · Rest), zusammen volle Breite in der Balkenfarbe
      const tr = document.querySelector('#kal-plan tr.abt'), th = tr.querySelector('th'), name = document.querySelector('#kal-plan tbody th.name');
      const zellen = [...tr.children], breite = zellen.reduce((s, c) => s + c.getBoundingClientRect().width, 0);
      return { ok, volle: zellen.reduce((s, c) => s + c.colSpan, 0) === spalten && Math.abs(breite - document.querySelector('#kal-plan').getBoundingClientRect().width) < 2
                 && zellen.every((c) => getComputedStyle(c).backgroundColor === getComputedStyle(th).backgroundColor),
               farbe: getComputedStyle(th).backgroundColor !== getComputedStyle(name).backgroundColor };
    })()''')
    check('Kalender: Abteilung als Balken über die volle Breite, abgesetzte Farbe, Anzahl der Mitarbeiter', balken['ok'] and balken['volle'] and balken['farbe'], balken)
    # Filter nach Abteilungen (mehrere wählbar, merkt sich der Browser)
    baender = lambda: pg.eval_on_selector_all('#kal-plan tr.abt th > span', 'e => e.map((x) => x.firstChild.textContent)')   # noqa: E731
    alle_abt = baender()
    check('Filter: „Alle“ und je Abteilung ein Knopf', pg.locator('#kal-filter [data-abt]').count() == len(alle_abt) + 1 and pg.get_attribute('#kal-filter [data-abt="*"]', 'aria-pressed') == 'true', alle_abt)
    pg.click('#kal-filter [data-abt="Lager"]'); pg.wait_for_function("document.querySelectorAll('#kal-plan tr.abt').length === 1")
    check('Filter: nur Lager', baender() == ['Lager'] and pg.get_attribute('#kal-filter [data-abt="Lager"]', 'aria-pressed') == 'true'
          and pg.get_attribute('#kal-filter [data-abt="*"]', 'aria-pressed') == 'false', baender())
    pg.click('#kal-filter [data-abt="Verwaltung"]'); pg.wait_for_function("document.querySelectorAll('#kal-plan tr.abt').length === 2")
    pg.reload(); pg.wait_for_selector('#kal-plan tr.abt')
    check('Filter: Lager und Verwaltung, nach Neuladen erhalten', sorted(baender()) == ['Lager', 'Verwaltung'], baender())
    pg.click('#kal-filter [data-abt="*"]'); pg.wait_for_function(f"document.querySelectorAll('#kal-plan tr.abt').length === {len(alle_abt)}")
    check('Filter: „Alle“ zeigt wieder alle Abteilungen', baender() == alle_abt)
    # Ansicht „± 2 Wochen“: heute in der Mitte, über den Monatswechsel, Pfeile je eine Woche
    erster = lambda: pg.get_attribute('#kal-plan thead th:nth-child(2)', 'title')[:10]   # noqa: E731
    de_ = lambda d: d.strftime('%d.%m.%Y')   # noqa: E731
    pg.click('#kal-modus [data-modus="zeitraum"]'); pg.wait_for_function("document.querySelectorAll('#kal-plan thead th').length === 30")
    check('± 2 Wochen: 29 Tage, beginnt 14 Tage vor heute, heute in der Mitte', erster() == de_(heute_ - dt.timedelta(days=14))
          and pg.evaluate("[...document.querySelectorAll('#kal-plan thead th')].findIndex((th) => th.classList.contains('heute'))") == 15, erster())
    von_, bis_ = heute_ - dt.timedelta(days=14), heute_ + dt.timedelta(days=14)
    erwartet = 0
    for j, m in sorted({(von_.year, von_.month), (bis_.year, bis_.month)}):
        zeile = next(p_ for p_ in P.call(f'hr_monat&jahr={j}&monat={m}')[1]['personen'] if p_['id'] == PO)
        erwartet += sum(1 for tag, k in zeile['tage'].items() if k == 'K' and von_ <= dt.date(j, m, int(tag)) <= bis_)
    ui = pg.evaluate(f"document.querySelector('#kal-plan td[data-person=\"{PO}\"]').closest('tr').querySelectorAll('.hr-art.K').length")
    wechsel = von_.month != bis_.month
    check('± 2 Wochen: Einträge aus beiden Monaten (wie der Server je Monat), Trennlinie am Monatswechsel', ui == erwartet and (ui > 0 or not wechsel)
          and pg.locator('#kal-plan thead th.mstart').count() == (1 if wechsel else 0), (ui, erwartet, wechsel))
    # Heute-Säule (Inhaber 30.10.2026): Kopf „Heute“ mit Datum im Kreis, Kanten durch alle Zeilen und Abteilungsbalken, Legende
    hs = pg.evaluate('''() => {
      const th = document.querySelector('#kal-plan thead th.heute'), abt = [...document.querySelectorAll('#kal-plan tr.abt')];
      const breite = (tr) => [...tr.children].reduce((s, c) => s + (c.colSpan || 1), 0);
      const td = document.querySelector('#kal-plan tbody tr:not(.abt) td.heute');
      return { aktuell: th.getAttribute('aria-current'), klein: th.querySelector('small').textContent, kreis: th.querySelector('.hr-heute-tag').textContent,
               abtHeute: abt.every((tr) => tr.querySelectorAll('td.heute').length === 1 && breite(tr) === 30), kante: getComputedStyle(td).boxShadow,
               monat: (document.querySelector('#kal-plan thead th.mstart') ? getComputedStyle(document.querySelector('#kal-plan thead th.mstart')).borderLeftColor : '') };
    }''')
    check('Heute-Säule: Kopf „Heute“ mit Datum im Kreis (aria-current), Kanten in jeder Zeile, Abteilungsbalken durchlaufend',
          hs['aktuell'] == 'date' and hs['klein'] == 'Heute' and hs['kreis'] in (str(heute_.day), f'1.{heute_.month:02d}.') and hs['abtHeute']
          and hs['kante'].count('inset') == 2, hs)
    check('Monatswechsel neutral grau (Bordeaux nur für „heute“), Legende nennt „Heute“', (not wechsel or hs['monat'] == 'rgba(28, 26, 25, 0.28)')
          and 'Heute' in pg.text_content('#kal-legende'), hs['monat'])
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_2wochen_1280.png'), full_page=True)
    pg.emulate_media(color_scheme='dark')
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_1280_dunkel.png'), full_page=True)
    check('dunkles Design: dunkler Grund', pg.evaluate('getComputedStyle(document.body).backgroundColor') == 'rgb(18, 16, 17)', pg.evaluate('getComputedStyle(document.body).backgroundColor'))
    pg.emulate_media(color_scheme='light')
    # aufräumen: im Dezember reicht die Krankheit über den 31.12. und nähme Erika dort den Betriebsurlaub (Prüfung „Resturlaub verfällt bald“)
    if KRANK_WECHSEL: assert P.call('hr_eintrag_save', {'id': KRANK_WECHSEL, 'stornieren': True})[0] == 200
    pg.click('#tab-kalender [data-monat="1"]'); pg.wait_for_function(f"document.querySelector('#kal-plan thead th:nth-child(2)').title.startsWith('{de_(heute_ - dt.timedelta(days=7))}')")
    check('± 2 Wochen: Pfeil verschiebt um eine Woche', erster() == de_(heute_ - dt.timedelta(days=7)))
    pg.click('#kal-heute'); pg.wait_for_function(f"document.querySelector('#kal-plan thead th:nth-child(2)').title.startsWith('{de_(heute_ - dt.timedelta(days=14))}')")
    pg.reload(); pg.wait_for_selector('#kal-plan tbody tr')
    check('„Heute“ zurück zur Mitte, Ansicht nach Neuladen erhalten', pg.locator('#kal-plan thead th').count() == 30 and erster() == de_(heute_ - dt.timedelta(days=14)))
    pg.click('#kal-modus [data-modus="monat"]')
    tage_monat = ((dt.date(heute_.year + (heute_.month == 12), heute_.month % 12 + 1, 1)) - heute_.replace(day=1)).days
    pg.wait_for_function(f"document.querySelectorAll('#kal-plan thead th').length === {tage_monat + 1}")
    check('zurück zur Monatsansicht (aktueller Monat)', erster() == de_(heute_.replace(day=1)))
    pg.click('#kal-eintragen'); pg.wait_for_selector('#dlg-eintrag[open]')
    pg.select_option('#eintrag-person', PA); pg.select_option('#eintrag-art', 'G')
    gtag = montag(Y, 3, 2) + dt.timedelta(days=1)   # Dienstag im März (keine Feiertage)
    pg.fill('#eintrag-von', iso(gtag)); pg.dispatch_event('#eintrag-von', 'change')
    pg.click('#eintrag-speichern')
    pg.wait_for_selector('#dlg-eintrag[open]', state='hidden')
    gz = [e for e in P.call('hr_verwaltung&jahr=' + str(Y))[1]['eintraege'] if e['person'] == PA and e['art'] == 'G']
    check('Oberfläche: Gleittag eingetragen', len(gz) == 1 and gz[0]['von'] == iso(gtag) == gz[0]['bis'], gz)
    pg.click('#kal-eintragen'); pg.wait_for_selector('#dlg-eintrag[open]')
    pg.select_option('#eintrag-person', PA); pg.fill('#eintrag-von', iso(gtag + dt.timedelta(days=3))); pg.dispatch_event('#eintrag-von', 'change')
    pg.click('#eintrag-speichern'); pg.wait_for_selector('#eintrag-meldung.fehler')
    check('Oberfläche: Fehler im Dialog (freier Tag), Dialog bleibt offen', 'Arbeitstage' in pg.text_content('#eintrag-meldung') and pg.is_visible('#dlg-eintrag'))
    pg.click('#dlg-eintrag [data-schliessen]')
    # Unentschuldigt (F): Haken „E-Mail an den Mitarbeiter“ nur bei F (vorausgewählt), Ergebnis als Meldung im Kalender
    pg.click('#kal-eintragen'); pg.wait_for_selector('#dlg-eintrag[open]')
    check('Oberfläche: Haken „E-Mail“ nur bei „Unentschuldigt“', pg.is_hidden('#eintrag-mail-feld') and pg.locator('#eintrag-art option[value="F"]').count() == 1)
    ftag = montag(Y, 3, 3) + dt.timedelta(days=2)   # Mittwoch im März
    pg.select_option('#eintrag-person', PE); pg.select_option('#eintrag-art', 'F')
    pg.fill('#eintrag-von', iso(ftag)); pg.dispatch_event('#eintrag-von', 'change')
    pg.wait_for_selector('#eintrag-mail-feld:not([hidden])')
    check('… bei F sichtbar und vorausgewählt', pg.is_checked('#eintrag-mail'))
    pg.screenshot(path=os.path.join(SH, 'hr_eintrag_unentschuldigt_1280.png'))
    n0 = len(smtp.messages)
    pg.click('#eintrag-speichern'); pg.wait_for_selector('#dlg-eintrag[open]', state='hidden')
    pg.wait_for_selector('#kal-meldung.ok')
    until(lambda: len(smtp.messages) >= n0 + 1)
    fz = [e for e in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e['person'] == PE and e['art'] == 'F']
    check('Oberfläche: F eingetragen, Meldung „E-Mail … gesendet“, Mail an Erika', len(fz) == 1 and fz[0]['von'] == iso(ftag)
          and 'erika@example.org gesendet' in pg.text_content('#kal-meldung') and smtp.messages[n0]['to'] == ['erika@example.org'], (fz, pg.text_content('#kal-meldung')))
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_unentschuldigt_meldung_1280.png'))
    for _ in range(24):   # Monatsansicht bis März des Testjahres weiterblättern
        alt_ = pg.text_content('#kal-titel')
        if alt_ == f'März {Y}': break
        pg.click('#tab-kalender [data-monat="1"]'); pg.wait_for_function(f"document.querySelector('#kal-titel').textContent !== {json.dumps(alt_)}")
    pg.wait_for_selector(f'#kal-plan td[data-person="{PE}"][data-datum="{iso(ftag)}"] .hr-art')
    fzl = pg.locator(f'#kal-plan td[data-person="{PE}"][data-datum="{iso(ftag)}"] .hr-art')
    check('Kalender der Personalstelle: Tag als „F“ mit Titel „Unentschuldigt“, Legende nennt es', fzl.get_attribute('class') == 'hr-art F' and fzl.text_content() == 'F'
          and fzl.get_attribute('title') == 'Unentschuldigt' and 'unentschuldigt' in pg.text_content('#kal-legende'), (fzl.get_attribute('class'), fzl.get_attribute('title')))
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_unentschuldigt_1280.png'), full_page=True)
    pg.emulate_media(color_scheme='dark')
    pg.wait_for_function("getComputedStyle(document.body).backgroundColor === 'rgb(18, 16, 17)'")
    check('… dunkel: F in hellem Lila', fzl.evaluate('e => getComputedStyle(e).color') == 'rgb(196, 181, 253)', fzl.evaluate('e => getComputedStyle(e).color'))
    pg.screenshot(path=os.path.join(SH, 'hr_kalender_unentschuldigt_1280_dunkel.png'), full_page=True)
    pg.emulate_media(color_scheme='light')
    for e_ in fz: P.call('hr_eintrag_save', {'id': e_['id'], 'stornieren': True})

    # Export in der Oberfläche
    pg.click('[data-tab="export"]'); pg.wait_for_selector('#export-jahr option', state='attached')
    with pg.expect_download() as dl:
        pg.click('#export button[type="submit"]')
    check('Oberfläche: Excel-Download', dl.value.suggested_filename.startswith('Urlaub_') and dl.value.suggested_filename.endswith('.xlsx'), dl.value.suggested_filename)
    pg.screenshot(path=os.path.join(SH, 'hr_export_1280.png'))
    ctx.close()

    # ── Jahresplanung (Oberfläche, Inhaber 03.11.2026): Hinweis mit Stand für Mitarbeiter, Vertretung Pflicht im Antrag, Reiter
    #    „Jahresplanung“ für Personalstelle und Genehmigende (Kennzahlen, Zeitleiste, Konflikte, Filter, gesammelt genehmigen,
    #    ablehnen, Erinnerung, Abschluss mit Jahresübersicht, wieder öffnen), Einstellungen in Verwaltung → Urlaub ──
    # Erika steht seit dem Dialog „Verwaltung → Mitarbeiter“ auf „Vertrieb“ – dort hat sie keine Kollegen; Vertretungen sind aber nur
    # aus der eigenen Abteilung wählbar (Inhaber 22.11.2026). Für die folgenden Prüfungen wieder in die Abteilung von Lena.
    rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['erika'], abteilung='Verwaltung')
    PLAN_ALT = P.call('mitarbeiter_hr')[1]['planung']
    plan_setzen(start='01-01', stichtag='12-31', unverplantMax=5, vertretungPflicht=True)   # Hinweis an jedem Tag sichtbar, Planungsjahr = Y
    planung = lambda: P.call(f'hr_planung&jahr={Y}')[1]   # noqa: E731
    JP1, JP2 = montag(Y, 11, 1), montag(Y, 11, 2)          # erste zwei Novemberwochen (Weihnachtssperre erst in der letzten)
    # Lena beantragt Woche 2 mit Erika als Vertretung; danach trägt die Personalstelle Erika am Dienstag ein (genehmigt) → Konflikt
    # (umgekehrt lehnte der Server Lenas Antrag ab: Vertretung nachweislich abwesend, Inhaber 10.11.2026)
    st, r_l = L.call('hr_antrag', {'von': iso(JP2), 'bis': iso(JP2 + dt.timedelta(days=2)), 'vertretung': PE})
    JP_L = r_l['eintrag']['id'] if st == 200 else None
    st, r = P.call('hr_eintrag_save', {'person': PE, 'art': 'U', 'von': iso(JP2 + dt.timedelta(days=1)), 'bis': iso(JP2 + dt.timedelta(days=1))})
    JP_E = r['eintrag']['id'] if st == 200 else None
    st, r = P.call('hr_eintrag_save', {'person': PL, 'art': 'U', 'von': iso(JP2 + dt.timedelta(days=3)), 'bis': iso(JP2 + dt.timedelta(days=3))})
    JP_V = r['eintrag']['id'] if st == 200 else None   # Lena genehmigt abwesend (Donnerstag Woche 2) – Vertretungsprüfung in der Oberfläche
    check('Jahresplanung: Daten für die Oberfläche (Antrag Lena mit Vertretung, Eintrag Erika, Lena abwesend)', JP_E and JP_L and JP_V, (r_l, r))
    vor_ = E.call('hr_start')[1]['planung']
    for breite in (1280, 390):
        ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', breite)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-planung:not([hidden]) .hr-mp-balken')
        txt = pg.text_content('#mein-planung')
        sp_ = E.call('hr_start')[1]['planung']
        check(f'{breite}px Mitarbeiter: Hinweis „Urlaubsplanung {Y}“ mit Ziel (höchstens {sp_["unverplantMax"]} Tage unverplant, mindestens {sp_["ziel"]:g} von {sp_["anspruch"]:g} Tagen), Stand und Knopf',
              f'Urlaubsplanung {Y}' in txt and 'höchstens 5 Tage dürfen unverplant bleiben' in txt and '90 %' not in txt and f'31.12.{Y - 1}' in txt
              and f'mindestens {sp_["ziel"]:g} von {sp_["anspruch"]:g} Tagen'.replace('.', ',') in txt
              and pg.is_visible('#mp-planen') and pg.locator('#mein-planung .ziel').count() >= 1
              and (('Ziel erreicht' in txt) if sp_['erreicht'] else (f'noch {sp_["fehlt"]:g}'.replace('.', ',') in txt)), txt[:300])
        check(f'{breite}px Mitarbeiter: Reiter „Jahresplanung“ nicht sichtbar (ohne Personal- oder Genehmigungsrecht)', not pg.is_visible('[data-tab="planung"]'))
        check(f'{breite}px Mitarbeiter: Seite ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
        pg.screenshot(path=os.path.join(SH, f'hr_mein_planung_{breite}.png'), full_page=False)
        zeile = lambda i: pg.locator('#vp-liste .hr-vp-zeile').nth(i)   # noqa: E731

        def zr_setzen(i, von, bis):
            zeile(i).locator('.vp-von').fill(iso(von)); zeile(i).locator('.vp-von').dispatch_event('change')
            zeile(i).locator('.vp-bis').fill(iso(bis)); zeile(i).locator('.vp-bis').dispatch_event('change')
        if breite == 1280:
            # Vorplanung (Inhaber 10.11.2026): „Urlaub planen“ öffnet den Schalter „Vorplanung“ – mehrere Zeiträume, jede Zeile sofort geprüft
            pg.click('#mp-planen')
            pg.wait_for_function(f"document.querySelector('#mein-titel').textContent.includes('{Y}') && document.activeElement && document.activeElement.classList.contains('vp-von')")
            check('„Urlaub planen“ öffnet die Vorplanung: Schalter an, eine Zeile, Fokus im ersten Tag, Hinweis mit Stichtag und Einzeltagen', pg.is_checked('#vp-schalter')
                  and pg.is_visible('#vp') and pg.is_hidden('#antrag-einzeln') and pg.is_hidden('#antrag-art') and pg.locator('#vp-liste .hr-vp-zeile').count() == 1
                  and pg.text_content('#antrag-titel') == f'Urlaub {Y} vorplanen' and f'31.12.{Y - 1}' in pg.text_content('#vp-info')
                  and 'höchstens 4 einzelne Urlaubstage' in pg.text_content('#vp-info'), (pg.text_content('#antrag-titel'), pg.text_content('#vp-info')))
            zr_setzen(0, JP1, JP1 + dt.timedelta(days=1))
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.fehler')
            check('Vorplanung ohne Vertretung: „Zeitraum 1: bitte eine Vertretung wählen“, nichts gesendet', 'Zeitraum 1: bitte eine Vertretung wählen' in pg.text_content('#antrag-meldung')
                  and E.call('hr_start')[1]['planung']['geplant'] == vor_['geplant'], pg.text_content('#antrag-meldung'))
            zeile(0).locator('.vp-vertretung').select_option(PL)   # Auswahl bietet nur die eigene Abteilung (Verwaltung)
            pg.wait_for_function("document.querySelector('#vp-liste .hr-vp-status').classList.contains('ok')")
            check('Zeile sofort geprüft: 2 Tage, „Lena Leser ist in dieser Zeit da.“', 'Lena Leser ist in dieser Zeit da' in zeile(0).locator('.hr-vp-status').text_content()
                  and '2 Tage' in zeile(0).locator('.hr-vp-status').text_content(), zeile(0).locator('.hr-vp-status').text_content())
            pg.click('#vp-plus'); pg.wait_for_function("document.querySelectorAll('#vp-liste .hr-vp-zeile').length === 2")
            check('„Zeitraum“ hinzufügen: zweite Zeile, Vertretung aus der vorigen Zeile übernommen', zeile(1).locator('.vp-vertretung').input_value() == PL)
            zr_setzen(1, JP2 + dt.timedelta(days=3), JP2 + dt.timedelta(days=3))
            pg.wait_for_selector('#vp-liste .hr-vp-zeile.fehler')
            st2_ = zeile(1).locator('.hr-vp-status').text_content()
            check('Vertretung abwesend: Zeile rot mit Bitte um andere Vertretung (vor dem Absenden, ohne Grund der Abwesenheit)',
                  'selbst abwesend' in st2_ and 'andere Vertretung' in st2_ and 'Urlaub' not in st2_, st2_)
            pg.wait_for_function(f"document.querySelector('#vp-stand').textContent.includes('{vor_['geplant'] + 2:g}'.replace('.', ','))")
            check('Stand mit diesen Zeiträumen: zählt nur die gültige Zeile; Knopf „Alle 2 Zeiträume beantragen“', pg.is_visible('#vp-stand .hr-mp-balken')
                  and pg.text_content('#antrag-senden') == 'Alle 2 Zeiträume beantragen', (pg.text_content('#vp-stand'), pg.text_content('#antrag-senden')))
            pg.locator('#antrag').screenshot(path=os.path.join(SH, 'hr_vorplanung_1280.png'))
            pg.click('#antrag-senden'); pg.wait_for_function("document.querySelector('#antrag-meldung').textContent.includes('nichts beantragt')")
            check('Absenden mit einer fehlerhaften Zeile: nichts beantragt (alle oder keiner)', E.call('hr_start')[1]['planung']['geplant'] == vor_['geplant']
                  and pg.locator('#vp-liste .hr-vp-zeile.fehler').count() == 1, pg.text_content('#antrag-meldung'))
            zeile(1).locator('[data-vp-weg]').click(); pg.wait_for_function("document.querySelectorAll('#vp-liste .hr-vp-zeile').length === 1")
            check('Zeile entfernt: Knopf „Zeitraum beantragen“', pg.text_content('#antrag-senden') == 'Zeitraum beantragen', pg.text_content('#antrag-senden'))
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.ok, #antrag-meldung.warn')
            nach_ = E.call('hr_start')[1]['planung']
            JP_A = next((e_['id'] for e_ in E.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e_['von'] == iso(JP1) and e_['status'] == 'beantragt'), None)
            pg.wait_for_function(f"document.querySelector('#mp-stand') && document.querySelector('#mp-stand').textContent.includes('{nach_['geplant']:g}'.replace('.', ','))")
            check('Vorplanung beantragt: Meldung, Stand zählt die beantragten Tage mit, wieder eine leere Zeile', JP_A and nach_['beantragt'] == vor_['beantragt'] + 2
                  and nach_['geplant'] == vor_['geplant'] + 2 and '1 Zeitraum beantragt' in pg.text_content('#antrag-meldung')
                  and pg.locator('#vp-liste .hr-vp-zeile').count() == 1 and zeile(0).locator('.vp-von').input_value() == '', (vor_, nach_, pg.text_content('#antrag-meldung')))
            pg.click('#vp-schalter'); pg.wait_for_selector('#antrag-einzeln:not([hidden])')
            check('Schalter aus: einzelner Antrag, Vertretung ist Pflicht (ohne „optional“)', pg.is_hidden('#vp') and pg.text_content('#antrag-titel') == 'Urlaub beantragen'
                  and pg.text_content('#antrag-vertretung-opt') == '' and pg.evaluate("document.querySelector('#antrag-vertretung').required")
                  and 'bitte wählen' in pg.text_content('#antrag-vertretung option'))
        else:
            pg.click('#vp-schalter'); pg.wait_for_selector('#vp:not([hidden]) .hr-vp-zeile')
            zr_setzen(0, JP1 + dt.timedelta(days=2), JP1 + dt.timedelta(days=3))
            zeile(0).locator('.vp-vertretung').select_option(PL)
            pg.wait_for_function("document.querySelector('#vp-liste .hr-vp-status').classList.contains('ok')")
            check('390px Vorplanung: Zeile mit Prüfung, ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
                  and pg.is_visible('#vp-liste [data-vp-weg]'))
            pg.locator('#antrag').screenshot(path=os.path.join(SH, 'hr_vorplanung_390.png'))
            pg.click('#vp-schalter'); pg.wait_for_selector('#antrag-einzeln:not([hidden])')
            # einzelner Antrag: Vertretungsprüfung vor dem Absenden (Inhaber 10.11.2026)
            for f_, d_ in (('#antrag-von', JP2 + dt.timedelta(days=3)), ('#antrag-bis', JP2 + dt.timedelta(days=3))):
                pg.fill(f_, iso(d_)); pg.dispatch_event(f_, 'change')
            pg.select_option('#antrag-vertretung', PL)
            pg.wait_for_selector('#antrag-pruefung.fehler')
            check('390px einzelner Antrag: Vertretung abwesend – Hinweis vor dem Absenden', 'Lena Leser ist in dieser Zeit selbst abwesend' in pg.text_content('#antrag-pruefung'),
                  pg.text_content('#antrag-pruefung'))
            pg.screenshot(path=os.path.join(SH, 'hr_antrag_vertretung_390.png'), full_page=False)
            for f_ in ('#antrag-von', '#antrag-bis'):
                pg.fill(f_, iso(JP1 + dt.timedelta(days=2))); pg.dispatch_event(f_, 'change')
            pg.wait_for_selector('#antrag-pruefung.ok')
            check('… anderer Tag: „Vertretung Lena Leser ist in dieser Zeit da.“', 'ist in dieser Zeit da' in pg.text_content('#antrag-pruefung'), pg.text_content('#antrag-pruefung'))
        ctx.close()
    pl_ = planung()
    a_ = {a['id']: a for a in pl_['antraege']}
    check('Server: Erikas Antrag ohne Konflikt (gesammelt genehmigbar), Lenas mit Konflikt „Vertretung selbst abwesend“', a_.get(JP_A, {}).get('frei') is True
          and any('selbst abwesend' in k['text'] for k in a_.get(JP_L, {}).get('konflikte', [])), (a_.get(JP_A), a_.get(JP_L)))
    # Personalstelle (Paul, auch „Urlaub genehmigen“)
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.goto(B + f'/module/hr/#planung'); pg.wait_for_selector('#jp-zeitleiste .hr-jp-zl')
    if not pg.text_content('#jp-titel').endswith(str(Y)):   # Standard ist das nächste Jahr – sicherheitshalber
        pg.click('[data-pjahr="1"]'); pg.wait_for_function(f"document.querySelector('#jp-titel').textContent.endsWith('{Y}')")
    z_ = pl_['zahlen']
    check('Reiter „Jahresplanung“: Titel, Infozeile (Stichtag, Ziel), Kennzahlen wie der Server', pg.text_content('#jp-titel') == f'Jahresplanung {Y}'
          and f'Stichtag 31.12.{Y - 1}' in pg.text_content('#jp-info') and 'Ziel: höchstens 5 Tage unverplant' in pg.text_content('#jp-info')
          and f'{z_["erreicht"]} / {z_["personen"]}' in pg.text_content('#jp-zahlen') and pg.locator('#jp-zahlen .hr-wert').count() == 4, pg.text_content('#jp-zahlen'))
    check('Zeitleiste: eine Zeile je Mitarbeiter, ein Balken je Antrag, Konflikte rot umrandet, Monatsköpfe', pg.locator('#jp-zeitleiste .hr-jp-zeile[data-jp-person]').count() == len(pl_['personen'])
          and pg.locator('#jp-zeitleiste .hr-jp-balken').count() == len(pl_['antraege'])
          and pg.locator(f'#jp-zeitleiste .hr-jp-balken.konflikt[data-jp-antrag="{JP_L}"]').count() == 1
          and pg.locator(f'#jp-zeitleiste .hr-jp-balken.konflikt[data-jp-antrag="{JP_A}"]').count() == 0 and pg.locator('#jp-zeitleiste .hr-jp-kopf .hr-jp-spur span').count() == 12,
          (pg.locator('#jp-zeitleiste .hr-jp-balken').count(), len(pl_['antraege'])))
    check('Aktionen der Personalstelle: Erinnerung, konfliktfreie genehmigen, abschließen', all(pg.locator(f'#jp-aktionen [data-jp="{k}"]').count() == 1 for k in ('erinnern', 'freigeben', 'abschliessen')))
    check('Zeitleiste: kein Hinweis „24./31.12.“ mehr (Betriebsurlaub automatisch); Infozeile nennt die Einzeltage-Grenze',
          '24./31.12.' not in pg.text_content('#jp-zeitleiste') and 'höchstens 4 einzelne Urlaubstage' in pg.text_content('#jp-info'), pg.text_content('#jp-info'))
    pg.screenshot(path=os.path.join(SH, 'hr_planung_1280.png'), full_page=True)
    pg.set_viewport_size({'width': 390, 'height': 800}); breit_ = {}
    for d_ in ('hamburg', 'cyber'):   # breite Schrift: „Planung abschließen und Jahresübersicht senden“ bricht um
        pg.evaluate("(d) => document.documentElement.setAttribute('data-design', d)", d_); pg.evaluate('document.fonts.ready.then(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))))')
        breit_[d_] = pg.evaluate('document.documentElement.scrollWidth')
    check('390px Jahresplanung: auch in Designs mit breiter Schrift kein waagerechtes Scrollen', pg.is_visible('[data-jp="abschliessen"]') and max(breit_.values()) <= 390, breit_)
    pg.evaluate("document.documentElement.removeAttribute('data-design')"); pg.set_viewport_size({'width': 1280, 'height': 900})
    # Anträge der Vorplanung: Zahl am Reiter „Jahresplanung“, unter „Anträge“ nur ein Hinweis mit Sprung
    sp_ = P.call('hr_start')[1]
    pg.click('[data-tab="antraege"]'); pg.wait_for_selector('#antraege-liste .hr-antraege-planung')
    check('Vorplanung: Zahl am Reiter „Jahresplanung“, unter „Anträge“ keine Karten dafür, sondern ein Hinweis', sp_['planungOffen'] > 0
          and pg.text_content('#hr-planung-offen') == str(sp_['planungOffen']) and (pg.text_content('#hr-offen') or '0') == str(sp_['offen'] + sp_['korrekturenOffen'])
          and pg.locator('#antraege-liste .hr-antrag').count() == sum(1 for a in P.call(f'hr_verwaltung&jahr={Y}')[1]['offen'] if not a['planung'])
          and 'der Vorplanung' in pg.text_content('.hr-antraege-planung') and 'Jahresplanung' in pg.text_content('.hr-antraege-planung'),
          (pg.text_content('#hr-planung-offen'), pg.text_content('#hr-offen'), pg.text_content('.hr-antraege-planung')))
    pg.screenshot(path=os.path.join(SH, 'hr_antraege_vorplanung_1280.png'), full_page=True)
    pg.set_viewport_size({'width': 390, 'height': 800})
    check('390px Anträge: Hinweis auf die Vorplanung ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
          and pg.is_visible('#antraege-liste [data-zur-planung]'))
    pg.screenshot(path=os.path.join(SH, 'hr_antraege_vorplanung_390.png'), full_page=False)
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#antraege-liste [data-zur-planung]'); pg.wait_for_selector('#tab-planung:not([hidden]) #jp-zeitleiste .hr-jp-zl')
    check('… „Zur Jahresplanung“ öffnet den Reiter', pg.get_attribute('[data-tab="planung"]', 'aria-selected') == 'true')
    pg.click(f'#jp-zeitleiste .hr-jp-balken[data-jp-antrag="{JP_L}"]'); pg.wait_for_selector(f'#jp-a-{JP_L}.hervor')
    check('Klick auf einen Balken: Antrag in der Liste hervorgehoben, Konflikt als Hinweis', 'selbst abwesend' in pg.text_content(f'#jp-a-{JP_L}') and pg.is_visible(f'#jp-a-{JP_L}'))
    pg.click('#jp-filter [data-jp-filter="konflikt"]'); pg.wait_for_selector('#jp-filter [data-jp-filter="konflikt"][aria-pressed="true"]')
    n_k = sum(1 for a in pl_['antraege'] if a['konflikte'])
    check('Filter „Mit Konflikt“: nur Anträge mit Konflikt', pg.locator('#jp-antraege .hr-jp-antrag').count() == n_k == pg.locator('#jp-antraege .hr-jp-antrag.konflikt').count()
          and pg.locator(f'#jp-a-{JP_A}').count() == 0, (pg.locator('#jp-antraege .hr-jp-antrag').count(), n_k))
    pg.click('#jp-filter [data-jp-filter="frei"]'); pg.wait_for_selector(f'#jp-a-{JP_A}')
    check('Filter „Konfliktfrei“: Erikas Antrag, ohne Konflikt-Hinweis', pg.locator('#jp-antraege .hr-jp-antrag.konflikt').count() == 0 and 'Kein Konflikt' in pg.text_content(f'#jp-a-{JP_A}'))
    pg.click('#jp-filter [data-jp-filter="alle"]')
    # Erinnerung (Erika hat eine Adresse und ist unter dem Ziel)
    n0 = len(smtp.messages)
    pg.click('#jp-aktionen [data-jp="erinnern"]'); pg.wait_for_selector('#dlg-frage[open]')
    check('Erinnerung: Rückfrage nennt die Zahl der Empfänger', str(z_['erinnern']) in pg.text_content('#fr-text') and 'Erinnerung' in pg.text_content('#fr-titel'))
    pg.click('#fr-ja'); pg.wait_for_selector('#jp-meldung.ok')
    until(lambda: len(smtp.messages) >= n0 + z_['erinnern'])
    check('… gesendet: Meldung mit Zahl, Mail an Erika', 'Erinnerung' in pg.text_content('#jp-meldung')
          and any(m_['to'] == ['erika@example.org'] and m_['subject'].startswith(f'Bitte planen Sie Ihren Urlaub {Y}') for m_ in smtp.messages[n0:]), [m_['subject'] for m_ in smtp.messages[n0:]])
    # Konfliktfreie gesammelt genehmigen
    pg.click('#jp-aktionen [data-jp="freigeben"]'); pg.wait_for_selector('#dlg-frage[open]')
    pg.click('#fr-ja'); pg.wait_for_selector('#jp-meldung.ok, #jp-meldung.warn')
    st_ = {e_['id']: e_['status'] for e_ in E.call(f'hr_start&jahr={Y}')[1]['eintraege']}
    check('„Konfliktfreie genehmigen“ (mit Rückfrage): Erikas Antrag genehmigt, Lenas mit Konflikt bleibt offen', st_.get(JP_A) == 'genehmigt'
          and next(a for a in planung()['antraege'] if a['id'] == JP_L)['status'] == 'beantragt' and 'genehmigt' in pg.text_content('#jp-meldung'), pg.text_content('#jp-meldung'))
    # Ablehnen mit Grund: Dialog, Planung lädt neu
    pg.click(f'#jp-a-{JP_L} [data-jp-ablehnen]'); pg.wait_for_selector('#dlg-ablehnen[open]')
    pg.fill('#ablehnen-grund', 'Vertretung ist in der Woche selbst nicht da')
    pg.click('#ablehnen-form [type="submit"]'); pg.wait_for_selector('#dlg-ablehnen[open]', state='hidden')
    pg.wait_for_function(f"!document.getElementById('jp-a-{JP_L}') && document.querySelector('#jp-meldung').textContent.includes('abgelehnt')")
    check('Ablehnen in der Jahresplanung: Antrag abgelehnt, Liste und Zeitleiste neu geladen', not any(a['id'] == JP_L for a in planung()['antraege'])
          and pg.locator(f'.hr-jp-balken[data-jp-antrag="{JP_L}"]').count() == 0)
    # Abschluss mit Jahresübersicht, danach wieder öffnen
    n0 = len(smtp.messages)
    pg.click('#jp-aktionen [data-jp="abschliessen"]'); pg.wait_for_selector('#dlg-frage[open]')
    check('Abschluss: Rückfrage nennt die Jahresübersicht', 'Jahresübersicht' in pg.text_content('#fr-text'))
    pg.click('#fr-ja'); pg.wait_for_function("document.querySelector('#jp-meldung').textContent.includes('abgeschlossen')")
    until(lambda: any(m_['to'] == ['erika@example.org'] and m_['subject'] == f'Ihre Urlaubsplanung {Y}' for m_ in smtp.messages[n0:]))
    check('… abgeschlossen: Infozeile, Knöpfe „erneut senden“ und „Wieder öffnen“, Mitarbeiter ohne Hinweis, Jahresübersicht an Erika',
          'abgeschlossen am' in pg.text_content('#jp-info') and pg.locator('#jp-aktionen [data-jp="oeffnen"]').count() == 1 and pg.locator('#jp-aktionen [data-jp="senden"]').count() == 1
          and pg.locator('#jp-aktionen [data-jp="abschliessen"]').count() == 0 and E.call('hr_start')[1]['planung'] is None)
    pg.emulate_media(color_scheme='dark')
    pg.wait_for_function('getComputedStyle(document.body).backgroundColor === "rgb(18, 16, 17)"')
    pg.screenshot(path=os.path.join(SH, 'hr_planung_1280_dunkel.png'), full_page=True)
    pg.emulate_media(color_scheme='light')
    pg.click('#jp-aktionen [data-jp="oeffnen"]'); pg.wait_for_selector('#dlg-frage[open]'); pg.click('#fr-ja')
    pg.wait_for_selector('#jp-aktionen [data-jp="abschliessen"]')
    check('Wieder öffnen: Planung offen, Mitarbeiter sehen den Hinweis wieder', E.call('hr_start')[1]['planung'] is not None and 'wieder geöffnet' in pg.text_content('#jp-meldung'))
    # Verwaltung → Urlaub: Einstellungen der Jahresplanung
    pg.goto(B + '/admin/#urlaub'); pg.wait_for_selector('#hr-plan-unverplant')
    J_ = dt.date.today().year
    check('Verwaltung → Urlaub: Jahresplanung mit gespeicherten Werten (Hinweis ab, Stichtag, höchstens unverplant, Vertretung Pflicht), kein Anteil in %',
          pg.input_value('#hr-plan-start').endswith('-01-01') and pg.input_value('#hr-plan-stichtag').endswith('-12-31') and pg.input_value('#hr-plan-unverplant') == '5'
          and pg.is_checked('#hr-plan-vertretung') and pg.locator('#hr-plan-prozent').count() == 0)
    # Mail an die Mitarbeiter (Inhaber 11.11.2026): Vorplanung ab 01.10. bis 31.01. des geplanten Jahres, höchstens 3 Tage zum Test
    pg.fill('#hr-plan-start', f'{J_}-10-01'); pg.dispatch_event('#hr-plan-start', 'change')
    pg.fill('#hr-plan-stichtag', f'{J_ + 1}-01-31'); pg.dispatch_event('#hr-plan-stichtag', 'change')
    check('… Beispiel folgt den Tagen: Stichtag vor dem Beginn liegt im geplanten Jahr', pg.text_content('#hr-plan-beispiel') == f'01.10.{J_} bis 31.01.{J_ + 1}', pg.text_content('#hr-plan-beispiel'))
    pg.fill('#hr-plan-unverplant', '3')
    with pg.expect_response(lambda r_: 'action=hr_einstellungen_save' in r_.url) as antwort:
        pg.click('#hr-einst [type="submit"]')
    pg.wait_for_selector('#hr-plan-unverplant')
    pg.locator('#hr-plan-unverplant').scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_planung_1280.png'))
    pn_ = P.call('mitarbeiter_hr')[1]['planung']
    check('… gespeichert: 3 Tage, Stichtag 31.01., Beginn 01.10.; nach dem Neuladen Stichtag im nächsten Jahr', antwort.value.status == 200 and pn_['unverplantMax'] == 3
          and pn_['stichtag'] == '01-31' and pn_['start'] == '10-01' and pg.input_value('#hr-plan-unverplant') == '3'
          and pg.input_value('#hr-plan-stichtag') == f'{J_ + 1}-01-31', (pn_, pg.input_value('#hr-plan-stichtag')))
    pg.fill('#hr-plan-unverplant', '51')
    check('… mehr als 50 Tage ist im Formular ungültig, gespeichert bleiben 3', not pg.evaluate("document.querySelector('#hr-plan-unverplant').checkValidity()")
          and P.call('mitarbeiter_hr')[1]['planung']['unverplantMax'] == 3)
    plan_setzen(start='01-01', stichtag='12-31', unverplantMax=5)   # für die folgenden Prüfungen wieder Planungsjahr Y
    ctx.close()
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5', 390)
    pg.goto(B + '/module/hr/#planung'); pg.wait_for_selector('#jp-zeitleiste .hr-jp-zl')
    check('390px Jahresplanung: Seite ohne waagerechtes Scrollen, Zeitleiste in sich wischbar mit festen Namen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
          and pg.evaluate("(() => { const r = document.querySelector('#jp-zeitleiste'); return r.scrollWidth > r.clientWidth; })()")
          and pg.evaluate("getComputedStyle(document.querySelector('#jp-zeitleiste .hr-jp-zeile[data-jp-person] .hr-jp-name')).position") == 'sticky')
    pg.screenshot(path=os.path.join(SH, 'hr_planung_390.png'), full_page=True)
    ctx.close()
    # Nur „Urlaub genehmigen“ (Gina): kein Reiter „Jahresplanung“ (nur Personalstelle), Anträge wie bisher
    ctx, pg = anmelden('gina', 'Genehmigen-Zugang-77', '198.51.100.8')
    pg.goto(B + '/module/hr/#planung'); pg.wait_for_selector('#hr-app:not([hidden])')
    pg.wait_for_function("document.querySelector('[data-tab=antraege]') && !document.querySelector('[data-tab=antraege]').hidden")
    check('Genehmigende ohne Personalstelle: Reiter „Jahresplanung“ nicht sichtbar, „Anträge“ schon', not pg.is_visible('[data-tab="planung"]') and pg.is_visible('[data-tab="antraege"]'))
    ctx.close()
    check('Jahresplanung: keine JavaScript-Fehler', not fehler, fehler)
    # Aufräumen: eigene Einträge stornieren, Planung zurück (Vertretung freiwillig für die folgenden Antragstests)
    for id_ in (JP_A, JP_E, JP_V):
        if id_: P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
    plan_setzen(start=PLAN_ALT['start'], stichtag=PLAN_ALT['stichtag'], unverplantMax=PLAN_ALT['unverplantMax'], vertretungPflicht=False)

    # Hinweis „Resturlaub verfällt bald“: Verfallstag in 20 Tagen (laufendes Jahr), 3 Tage Übertrag
    J = dt.date.today().year
    frist = min(dt.date.today() + dt.timedelta(days=20), dt.date(J, 12, 31))
    if (frist.month, frist.day) == (2, 29): frist = dt.date(J, 2, 28)
    v_ = P.call('mitarbeiter_hr')[1]
    assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'uebertragBis': frist.strftime('%m-%d')})[0] == 200
    pe_ = next(p_ for p_ in v_['personen'] if p_['nutzer'] == ids['erika'])
    rev = v_['rev']; hr(ids['erika'], jahr=J, anspruch=(pe_['jahre'].get(str(J)) or {}).get('anspruch'), uebertrag=3)
    k_e = E.call('hr_start')[1]['konto']
    # Betriebsurlaub 24.12./31.12. (je ½ Tag, wenn Werktag) bis zum Verfallstag verbraucht Übertrag – ab Anfang Dezember weniger als 3
    n_vf = 3 - 0.5 * sum(1 for d_ in (dt.date(J, 12, 24), dt.date(J, 12, 31)) if d_.weekday() < 5 and d_ <= frist)
    t_vf = f'{n_vf:g}'.replace('.', ',') + ' Tage'
    check(f'Konto: {t_vf} Übertrag verfallen in 20 Tagen', k_e['verfaellt'] == n_vf and k_e['frist'] == frist.isoformat(), k_e)
    for breite in (1280, 390):
        ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', breite, verfall_hinweis=True)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#dlg-verfall[open]')
        t_ = pg.text_content('#verfall-text')
        check(f'{breite}px: Pop-up „Resturlaub verfällt bald“ mit Tagen und Datum, ohne waagerechtes Scrollen', t_vf in t_ and frist.strftime('%d.%m.%Y') in t_
              and pg.is_visible('#verfall-planen') and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), t_)
        pg.screenshot(path=os.path.join(SH, f'hr_verfall_hinweis_{breite}.png'))
        if breite == 1280:
            pg.click('#dlg-verfall .hr-knoepfe [data-schliessen]'); pg.wait_for_selector('#dlg-verfall[open]', state='hidden')
            pg.reload(); pg.wait_for_selector('#hr-app:not([hidden]) #mein-konto .hr-wert')
            check('… höchstens einmal am Tag', not pg.evaluate("document.querySelector('#dlg-verfall').open"))
        else:
            pg.click('#verfall-planen'); pg.wait_for_selector('#dlg-verfall[open]', state='hidden')
            check('… „Urlaub beantragen“ schließt und springt ins Formular', pg.evaluate("document.activeElement && document.activeElement.id === 'antrag-von'"))
        ctx.close()
    rev = P.call('mitarbeiter_hr')[1]['rev']; hr(ids['erika'], jahr=J, anspruch=(pe_['jahre'].get(str(J)) or {}).get('anspruch'), uebertrag=(pe_['jahre'].get(str(J)) or {}).get('uebertrag'))
    v_ = P.call('mitarbeiter_hr')[1]
    assert P.call('hr_einstellungen_save', {'sperren': v_['sperren'], 'ferien': v_['ferien'], 'uebertragBis': '03-31'})[0] == 200
    ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', 1280, verfall_hinweis=True)
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-app:not([hidden]) #mein-konto .hr-wert')
    check('… ohne verfallenden Übertrag kein Pop-up', not pg.evaluate("document.querySelector('#dlg-verfall').open"))
    ctx.close()

    # Mitarbeiterin: Mein Urlaub, Antrag in der Oberfläche, Desktop und Handy
    KRANK_UI = montag(Y, 11, 3)
    assert P.call('hr_eintrag_save', {'person': PE, 'art': 'K', 'von': iso(KRANK_UI), 'bis': iso(KRANK_UI + dt.timedelta(days=1))})[0] == 200
    for breite in (1280, 390):
        ctx, pg = anmelden('erika', 'Editor-Zugang-77', '198.51.100.3', breite)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-konto .hr-wert')
        check(f'{breite}px: Personalbereiche ausgeblendet', not pg.is_visible('[data-tab="antraege"]') and not pg.is_visible('[data-tab="export"]'))
        # Urlaubsregeln (Inhaber 10.11.2026): beim Laden immer zugeklappt, deutlich sichtbarer Knopf „Regeln anzeigen“
        check(f'{breite}px: Urlaubsregeln zugeklappt, Knopf „Regeln anzeigen“ sichtbar', not pg.evaluate("document.querySelector('#regeln').open")
              and pg.is_visible('#regeln .hr-regeln-knopf') and pg.text_content('#regeln .hr-regeln-knopf').strip().startswith('Regeln anzeigen')
              and pg.evaluate("document.querySelector('#regeln .hr-regeln-knopf').getBoundingClientRect().height") >= 40)
        pg.click('#regeln .hr-regeln-knopf'); pg.wait_for_function("document.querySelector('#regeln').open")
        check(f'{breite}px: aufgeklappt – Knopf heißt „Ausblenden“', 'Ausblenden' in pg.evaluate("document.querySelector('#regeln .hr-regeln-knopf').innerText"))
        check(f'{breite}px: Urlaubsregeln beim Antrag (9 Punkte mit Überschrift, Hinweis im Formular)', pg.is_visible('#regeln-text') and pg.locator('#regeln-text h3').count() == 9
              and '31.03.' in pg.text_content('#regeln-text') and '1 Urlaubstag angerechnet' in pg.text_content('#regeln-text')
              and pg.is_visible('#antrag-regeln') and pg.is_visible('#vp-schalter-l') and not pg.is_checked('#vp-schalter'))
        spalten = pg.evaluate("getComputedStyle(document.querySelector('#regeln-text')).gridTemplateColumns.split(' ').length")
        check(f'{breite}px: Urlaubsregeln kompakt – Nummer als Kreis, {3 if breite > 900 else 1} Spalte(n)', spalten == (3 if breite > 900 else 1)
              and [pg.locator('#regeln-text .hr-regel-nr').nth(i).text_content() for i in range(8)] == ['1', '2', '3', '4', '5', '6', '7', '8']
              and pg.locator('#regeln-text h3').first.text_content().strip() == '1 Urlaubsanspruch', spalten)
        if breite == 1280:
            pg.locator('#regeln').screenshot(path=os.path.join(SH, 'hr_regeln_offen_1280.png'))
            pg.reload(); pg.wait_for_selector('#hr-app:not([hidden]) #mein-konto .hr-wert')
            check('Urlaubsregeln nach dem Neuladen wieder zugeklappt (nichts gemerkt), Link im Formular klappt auf', not pg.evaluate("document.querySelector('#regeln').open"))
            pg.locator('#regeln').screenshot(path=os.path.join(SH, 'hr_regeln_zu_1280.png'))
            pg.click('#antrag-regeln a'); pg.wait_for_function("document.querySelector('#regeln').open")
        breit = pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
        check(f'{breite}px: kein waagerechtes Scrollen der Seite', breit)
        pg.screenshot(path=os.path.join(SH, f'hr_mein_{breite}.png'), full_page=True)
        if breite == 1280:
            # Antrag im Folgejahr über Ostern, Seite zeigt das laufende Jahr: Tagezahl wie der Server (Feiertage des Folgejahres, HR5)
            o_von, o_bis = dt.date(Y, 3, 20), dt.date(Y, 4, 26)   # enthält in jedem Jahr Karfreitag und Ostermontag
            n_os = E.call('hr_antrag_pruefen', {'zeitraeume': [{'von': iso(o_von), 'bis': iso(o_bis)}]})[1]['zeitraeume'][0]['tage']
            for f_, d_ in (('#antrag-von', o_von), ('#antrag-bis', o_bis)):
                pg.fill(f_, iso(d_)); pg.dispatch_event(f_, 'change')
            try: pg.wait_for_function(f"document.querySelector('#antrag-tage').textContent.startsWith('{n_os:g} Tage')", timeout=5000); ok_os = True
            except Exception: ok_os = False
            check('Antrag im Folgejahr über Ostern: Tagezahl wie der Server (ohne Karfreitag und Ostermontag)', ok_os and str(Y) not in pg.text_content('#mein-titel'),
                  (n_os, pg.text_content('#antrag-tage')))
            for f_ in ('#antrag-von', '#antrag-bis'):
                pg.fill(f_, ''); pg.dispatch_event(f_, 'change')
            pg.wait_for_function("document.querySelector('#antrag-tage').textContent === ''")
            pg.click('[data-jahr="1"]')
            pg.wait_for_function(f'document.querySelector("#mein-titel").textContent.includes("{Y}")')
            tag_ = montag(Y, 9)
            pg.evaluate("document.querySelectorAll('#antrag input[required]').forEach((i) => i.removeAttribute('required'))")   # eigene Meldung statt Browserhinweis
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.fehler')
            pg.fill('#antrag-von', iso(tag_)); pg.dispatch_event('#antrag-von', 'change')
            check('Meldung zum leeren Antrag verschwindet nach Eingabe der Daten', pg.text_content('#antrag-meldung') == '', pg.text_content('#antrag-meldung'))
            pg.fill('#antrag-bis', iso(tag_ - dt.timedelta(days=3))); pg.dispatch_event('#antrag-bis', 'change')
            pg.click('#antrag-senden')
            pg.wait_for_function("document.activeElement && document.activeElement.id === 'antrag-bis'")
            check('Ende vor Beginn: Hinweis nur einmal, kein Antrag gesendet', pg.text_content('#antrag-tage') == 'Das Ende liegt vor dem Beginn.' and pg.text_content('#antrag-meldung') == '',
                  (pg.text_content('#antrag-tage'), pg.text_content('#antrag-meldung')))
            pg.fill('#antrag-bis', iso(tag_ + dt.timedelta(days=4))); pg.dispatch_event('#antrag-bis', 'change')
            check('Vorschau: 5 Tage Urlaub', '5 Tage' in pg.text_content('#antrag-tage'), pg.text_content('#antrag-tage'))
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.ok')
            check('Oberfläche: Antrag gestellt, in der Liste', 'beantragt' in pg.text_content('#mein-liste'))
            # Liste nur Urlaub; Krank steht im Mini-Kalender „Mein Jahr“
            check('Liste „Mein Urlaub und Anträge“: nur Urlaub, keine Krankheit', pg.locator('#mein-liste .hr-art.K').count() == 0 and pg.locator('#mein-liste .hr-art.U').count() > 0)
            n_sl = sum(1 for d_ in (dt.date(Y, 12, 24), dt.date(Y, 12, 31)) if d_.weekday() < 5)
            check('Mini-Kalender: 24.12./31.12. als „Betrieb geschlossen (½ Urlaubstag)“ markiert', pg.locator('#mini-kalender .t.sl').count() == n_sl
                  and (n_sl == 0 or 'Betrieb geschlossen' in pg.text_content('#mini-legende')), pg.locator('#mini-kalender .t.sl').count())
            check('Mini-Kalender: 12 Monate, Krank-Tage und beantragter Urlaub markiert', pg.locator('#mini-kalender .hr-mini-monat').count() == 12
                  and pg.locator(f'#mini-kalender button.t.K[data-korr-tag="{iso(KRANK_UI)}"]').count() == 1
                  and pg.locator(f'#mini-kalender button.t.U.offen[data-korr-tag="{iso(tag_)}"]').count() == 1)
            pg.click(f'#mini-kalender button.t.K[data-korr-tag="{iso(KRANK_UI)}"]'); pg.wait_for_selector('#dlg-korrektur[open]')
            check('Klick auf einen Tag: „Korrektur melden“ mit Bezug und Zeitraum', 'Krank' in pg.text_content('#korrektur-bezug')
                  and pg.input_value('#korrektur-von') == iso(KRANK_UI) and pg.input_value('#korrektur-bis') == iso(KRANK_UI + dt.timedelta(days=1)))
            pg.click('#korrektur-senden'); pg.wait_for_selector('#korrektur-meldung.fehler')
            check('ohne Text: Hinweis im Dialog, nichts gesendet', pg.is_visible('#dlg-korrektur') and not E.call('hr_start')[1]['korrekturen'])
            pg.fill('#korrektur-text', 'Am zweiten Tag war ich wieder im Büro.')
            pg.screenshot(path=os.path.join(SH, 'hr_korrektur_dialog_1280.png'))
            pg.click('#korrektur-senden'); pg.wait_for_selector('#korrektur-info.ok')
            check('Oberfläche: Korrektur gesendet, unter „Meine Korrekturmeldungen“ offen', pg.is_visible('#korrektur-eigene') and 'offen' in pg.text_content('#korrektur-liste')
                  and 'wieder im Büro' in pg.text_content('#korrektur-liste'))
            pg.screenshot(path=os.path.join(SH, 'hr_mein_jahr_1280.png'), full_page=True)
            pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')"); pg.wait_for_function('getComputedStyle(document.body).backgroundColor === "rgb(18, 16, 17)"')
            pg.screenshot(path=os.path.join(SH, 'hr_mein_jahr_1280_dunkel.png'), full_page=True)
            pg.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
        pg.click('[data-tab="kalender"]'); pg.wait_for_selector('#kal-plan tbody tr')
        check(f'{breite}px: Kalender ohne Gründe (nur „abwesend“ in der Legende)', 'Krank' not in pg.text_content('#kal-legende') and 'abwesend' in pg.text_content('#kal-legende'))
        pg.screenshot(path=os.path.join(SH, f'hr_kalender_mitarbeiter_{breite}.png'), full_page=True)
        pg.click('#kal-modus [data-modus="zeitraum"]'); pg.wait_for_function("document.querySelectorAll('#kal-plan thead th').length === 30")
        sichtbar = pg.evaluate('''() => { const th = document.querySelector('#kal-plan thead th.heute'), box = document.querySelector('#kal-plan').parentElement;
          const n = document.querySelector('#kal-plan thead th.name').getBoundingClientRect(), r = th.getBoundingClientRect(), b = box.getBoundingClientRect();
          return r.left >= n.right - 1 && r.right <= b.right + 1; }''')
        check(f'{breite}px: Spalte „heute“ ohne Wischen sichtbar (rechts neben den Namen)', sichtbar)
        # unabhängig vom Datum: „heute“ liegt 5 px unter den festen Namen, „Heute“ baut den Kalender neu auf und holt die Spalte hervor
        pg.evaluate('''() => { const th = document.querySelector('#kal-plan thead th.heute'), box = document.querySelector('#kal-plan').parentElement;
          th.dataset.alt = '1'; box.scrollLeft += th.getBoundingClientRect().left - document.querySelector('#kal-plan thead th.name').getBoundingClientRect().right + 5; }''')
        pg.click('#kal-heute'); pg.wait_for_function("(() => { const th = document.querySelector('#kal-plan thead th.heute'); return th && !th.dataset.alt; })()")
        check(f'{breite}px: Spalte „heute“ knapp unter den Namen verdeckt – nach dem Neuaufbau wieder ganz sichtbar', pg.evaluate('''() => {
          const th = document.querySelector('#kal-plan thead th.heute'), box = document.querySelector('#kal-plan').parentElement;
          const n = document.querySelector('#kal-plan thead th.name').getBoundingClientRect(), r = th.getBoundingClientRect(), b = box.getBoundingClientRect();
          return r.left >= n.right - 1 && r.right <= b.right + 1; }'''))
        check(f'{breite}px: ± 2 Wochen auch für Mitarbeiter – nur die eigene Abteilung (ein Balken, keine Abteilungs-Auswahl), Seite ohne waagerechtes Scrollen',
              pg.locator('#kal-filter [data-abt]').count() == 0 and pg.locator('#kal-plan tr.abt').count() == 1
              and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'),
              (pg.locator('#kal-filter [data-abt]').all_inner_texts(), pg.locator('#kal-plan tr.abt th > span').all_inner_texts()))
        pg.screenshot(path=os.path.join(SH, f'hr_kalender_mitarbeiter_2wochen_{breite}.png'), full_page=True)
        ctx.close()

    # Personalstelle: Korrekturmeldung unter „Anträge“ erledigen (Desktop, dann Handy-Ansicht)
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.goto(B + '/module/hr/#antraege'); pg.wait_for_selector('#korrekturen-liste [data-korr] [data-korr-erledigt]')
    check('Personalstelle: Korrekturmeldung mit Name und Text, Zahl am Reiter', 'Erika Editor' in pg.text_content('#korrekturen-liste')
          and 'wieder im Büro' in pg.text_content('#korrekturen-liste') and pg.text_content('#korr-zahl') == '1' and int(pg.text_content('#hr-offen') or 0) >= 1)
    pg.screenshot(path=os.path.join(SH, 'hr_korrekturen_personalstelle_1280.png'), full_page=True)
    karte = pg.locator('#korrekturen-liste [data-korr]', has=pg.locator('[data-korr-erledigt]')).first
    karte.locator('input').fill('Eintrag auf einen Tag gekürzt.')
    karte.locator('[data-korr-erledigt]').click(); pg.wait_for_function('!document.querySelector("#korrekturen-liste [data-korr-erledigt]")')
    check('Oberfläche: erledigt, Antwort beim Mitarbeiter', 'Eintrag auf einen Tag gekürzt.' in pg.text_content('#korrekturen-liste')
          and any(m['erledigt'] and m['erledigt']['antwort'] == 'Eintrag auf einen Tag gekürzt.' for m in E.call('hr_start')[1]['korrekturen']))
    pg.set_viewport_size({'width': 390, 'height': 844})
    check('390px Personalstelle: Korrekturmeldungen ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    pg.screenshot(path=os.path.join(SH, 'hr_korrekturen_personalstelle_390.png'), full_page=True)
    ctx.close()

    # ── Vertretung in der Oberfläche (Inhaber 10.11.2026): feste Vertretung gesperrt, zusätzliche als Zusatz, „Sie vertreten“;
    #    „Trotzdem absenden“, wenn die Urlaubstage nicht reichen (bis zur Grenze der Personalstelle) ──
    VOR_UI = {e_['id'] for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege']}
    rev = P.call('mitarbeiter_hr')[1]['rev']
    st_, r_ = P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': PE, 'aktiv': True})   # Fritz für diesen Abschnitt im Urlaubsplan
    rev = r_.get('rev', rev)
    TU = freie_wochen(montag(Y, 9, 1), 3, F, E, L)
    for breite in (1280, 390):
        ctx, pg = anmelden('fritz', 'Urlaub-Konto-4711', '198.51.100.31', breite)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-konto .hr-wert')
        check(f'{breite}px feste Vertretung: gesperrt angezeigt („fest hinterlegt“), keine Auswahl, Zusatz „Zusätzliche Vertretung“', pg.is_visible('#antrag-vt-fest')
              and 'Erika Editor' in pg.text_content('#antrag-vt-fest') and 'fest hinterlegt' in pg.text_content('#antrag-vt-fest') and pg.is_hidden('#antrag-vertretung-l')
              and pg.is_visible('#antrag-vt2-plus') and pg.is_hidden('#antrag-vt2'))
        pg.click('#antrag-vt2-plus'); pg.wait_for_selector('#antrag-vt2:not([hidden])')
        pg.select_option('#antrag-vertretung2', PGE)   # Auswahl bietet nur die eigene Abteilung (Lager)
        tag_ = TU + dt.timedelta(days=1 if breite == 1280 else 2)
        for f_ in ('#antrag-von', '#antrag-bis'):
            pg.fill(f_, iso(tag_)); pg.dispatch_event(f_, 'change')
        pg.wait_for_function("document.querySelector('#antrag-pruefung').className.includes('ok') && document.querySelector('#antrag-pruefung').textContent.includes('Zusätzliche')")
        vt_ = pg.text_content('#antrag-pruefung')
        check(f'{breite}px: vor dem Absenden – beide Vertretungen da', 'Vertretung Erika Editor ist in dieser Zeit da' in vt_ and 'Zusätzliche Vertretung Gerda Gleich ist in dieser Zeit da' in vt_, vt_)
        check(f'{breite}px: Antrag ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
        pg.locator('#antrag').screenshot(path=os.path.join(SH, f'hr_antrag_vertretung_fest_{breite}.png'))
        if breite == 1280:
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.ok, #antrag-meldung.warn')
            ef_ = next((e_ for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege'] if e_['von'] == iso(tag_) and e_['status'] == 'beantragt'), {})
            check('Antrag mit fester und zusätzlicher Vertretung gestellt; Hinweis: Gerda bekommt keine E-Mail', ef_.get('vertretung') == PE and ef_.get('vertretung2') == PGE
                  and 'Gerda Gleich bekommt keine E-Mail' in pg.text_content('#antrag-meldung'), (ef_, pg.text_content('#antrag-meldung')))
            pg.click('#vp-schalter'); pg.wait_for_selector('#vp:not([hidden]) .hr-vp-zeile')
            check('Vorplanung: Zeile zeigt die feste Vertretung gesperrt, „Zusätzliche Vertretung“ als Zusatz', pg.locator('#vp-liste .hr-vp-zeile .hr-vt-fest').count() == 1
                  and pg.locator('#vp-liste .vp-vertretung').count() == 0 and pg.is_visible('#vp-liste .vp-vt2-plus'))
            pg.click('#vp-liste .vp-vt2-plus'); pg.wait_for_selector('#vp-liste .vp-vt2:not([hidden]) .vp-vertretung2')
            check('… Zusatz aufgeklappt: Auswahl ohne die feste Vertretung (und nur die eigene Abteilung)', 'Erika Editor' not in pg.text_content('#vp-liste .vp-vertretung2')
                  and 'Gerda Gleich' in pg.text_content('#vp-liste .vp-vertretung2') and 'Lena Leser' not in pg.text_content('#vp-liste .vp-vertretung2'))
            pg.locator('#antrag').screenshot(path=os.path.join(SH, 'hr_vorplanung_vertretung_fest_1280.png'))
            pg.click('#vp-schalter'); pg.wait_for_selector('#antrag-einzeln:not([hidden])')
            # zu wenig Urlaubstage: Rückfrage „Trotzdem absenden“ (im Rahmen), darüber abgelehnt
            kf_ = F.call(f'hr_start&jahr={Y}')[1]['konto']
            rev = P.call('mitarbeiter_hr')[1]['rev']
            hr(ids['fritz'], jahr=Y, anspruch=kf_['anspruch'] - (kf_['verfuegbar'] - 1), uebertrag=kf_['uebertrag'])   # verfügbar 1 Tag
            U_von, U_bis = TU + dt.timedelta(days=7), TU + dt.timedelta(days=8)
            pg.reload(); pg.wait_for_selector('#mein-konto .hr-wert')
            for f_, d_ in (('#antrag-von', U_von), ('#antrag-bis', U_bis)):
                pg.fill(f_, iso(d_)); pg.dispatch_event(f_, 'change')
            pg.wait_for_function("document.querySelector('#antrag-pruefung').textContent.includes('im Minus')")
            check('Vorschau: „verfügbar 1 Tag, damit 1 Tag im Minus“ als Hinweis (gelb)', 'warn' in pg.get_attribute('#antrag-pruefung', 'class')
                  and 'verfügbar 1 Tag, damit 1 Tag im Minus' in pg.text_content('#antrag-pruefung'), pg.text_content('#antrag-pruefung'))
            pg.click('#antrag-senden'); pg.wait_for_selector('#dlg-frage[open]')
            check('Absenden: Fenster „Nicht genug Urlaubstage“ mit „Trotzdem absenden“, Fokus auf Abbrechen', pg.text_content('#fr-titel') == 'Nicht genug Urlaubstage'
                  and pg.text_content('#fr-ja') == 'Trotzdem absenden' and 'Möglich sind bis zu 4 Tage' in pg.text_content('#fr-text')
                  and pg.evaluate("document.activeElement && document.activeElement.id") == 'fr-nein')
            pg.screenshot(path=os.path.join(SH, 'hr_trotzdem_absenden_1280.png'))
            pg.click('#fr-nein'); pg.wait_for_selector('#antrag-meldung.warn')
            check('… Abbrechen: nichts gesendet, Hinweis', 'Nicht abgesendet' in pg.text_content('#antrag-meldung')
                  and not any(e_['von'] == iso(U_von) and e_['status'] == 'beantragt' for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege']))
            pg.click('#antrag-senden'); pg.wait_for_selector('#dlg-frage[open]')
            pg.click('#fr-ja')
            pg.wait_for_function("document.querySelector('#antrag-meldung').textContent.includes('Antrag gestellt')")
            check('… „Trotzdem absenden“: Antrag gestellt', any(e_['von'] == iso(U_von) and e_['status'] == 'beantragt' for e_ in F.call(f'hr_start&jahr={Y}')[1]['eintraege']))
            for f_, d_ in (('#antrag-von', TU + dt.timedelta(days=14)), ('#antrag-bis', TU + dt.timedelta(days=18))):
                pg.fill(f_, iso(d_)); pg.dispatch_event(f_, 'change')
            pg.wait_for_selector('#antrag-pruefung.fehler')
            check('Über der Grenze: schon vor dem Absenden rot, Absenden abgelehnt (kein Fenster)', 'Mehr als 4 Tage' in pg.text_content('#antrag-pruefung'), pg.text_content('#antrag-pruefung'))
            pg.click('#antrag-senden'); pg.wait_for_selector('#antrag-meldung.fehler')
            check('… Meldung nennt die Grenze, kein Fenster', 'Mehr als 4 Tage' in pg.text_content('#antrag-meldung') and not pg.evaluate("document.querySelector('#dlg-frage').open"))
            rev = P.call('mitarbeiter_hr')[1]['rev']
            hr(ids['fritz'], jahr=Y, anspruch=kf_['anspruch'], uebertrag=kf_['uebertrag'])
        ctx.close()
    # zusätzliche Vertretung ist Gerda (Lager wie Fritz) – wählbar ist nur die eigene Abteilung
    for user_, pw_, ip_, wer_ in (('erika', 'Editor-Zugang-77', '198.51.100.3', 'Vertretung'), ('gerda-gleich', 'Urlaub-Konto-4711', '198.51.100.8', 'zusätzliche Vertretung')):
        ctx, pg = anmelden(user_, pw_, ip_, 390)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-vertreten:not([hidden]) li')
        txt_ = pg.text_content('#mein-vertreten')
        check(f'390px „Sie vertreten“ ({user_}): Fritz mit Zeitraum und Status' + (' – als zusätzliche Vertretung' if wer_ != 'Vertretung' else ''), 'Fritz Frist' in txt_
              and f'{TU + dt.timedelta(days=1):%d.%m.%Y}' in txt_ and 'beantragt' in txt_ and (('zusätzliche Vertretung' in txt_) == (wer_ != 'Vertretung')), txt_)
        pg.locator('#mein-vertreten').screenshot(path=os.path.join(SH, f'hr_sie_vertreten_{user_}_390.png'))
        ctx.close()
    for id_ in neue_offen(VOR_UI):
        P.call('hr_eintrag_save', {'id': id_, 'stornieren': True})
    rev = P.call('mitarbeiter_hr')[1]['rev']
    P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': None})

    # Verwaltung → Mitarbeiter: Feld „Vertretung“ (fest); Verwaltung → Urlaub: „Resturlaub überziehen“
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.goto(B + '/admin/#urlaub'); pg.wait_for_selector('#hr-ueberziehen')
    check('Verwaltung → Urlaub: „Resturlaub überziehen: höchstens“ mit gespeichertem Wert (4)', pg.input_value('#hr-ueberziehen') == '4' and 'Trotzdem absenden' in pg.text_content('#hr-ueberziehen-hint'))
    pg.fill('#hr-ueberziehen', '3'); pg.click('#hr-einst [type="submit"]')
    until(lambda: P.call('mitarbeiter_hr')[1]['ueberziehenMax'] == 3)
    check('… gespeichert (3)', P.call('mitarbeiter_hr')[1]['ueberziehenMax'] == 3)
    pg.wait_for_selector('#hr-ueberziehen'); pg.locator('#hr-ueberziehen').scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(SH, 'hr_verwaltung_ueberziehen_1280.png'))
    assert P.call('hr_einstellungen_save', {**EINST_, 'ueberziehenMax': 4})[0] == 200
    pg.goto(B + '/admin/#users'); pg.wait_for_selector(f'tr[data-hr-uid="{ids["fritz"]}"]')
    pg.click(f'tr[data-hr-uid="{ids["fritz"]}"]'); pg.wait_for_selector('#hr-teil [name="hr_vertretung"]')
    check('Verwaltung → Mitarbeiter: Feld „Vertretung“ (fest) ohne die Person selbst', 'Erika Editor' in pg.text_content('[name="hr_vertretung"]')
          and 'Fritz Frist' not in pg.text_content('[name="hr_vertretung"]') and 'Leer: wählt selbst' in pg.text_content('#hr-teil'))
    pg.select_option('#hr-teil [name="hr_vertretung"]', PE)
    pg.locator('#hr-teil').screenshot(path=os.path.join(SH, 'hr_verwaltung_vertretung_1280.png'))
    pg.click('#dlg-hr-person [type="submit"]'); pg.wait_for_selector('#dlg-hr-person[open]', state='hidden')   # Personalstelle: Dialog nur mit HR-Angaben
    check('… gespeichert: Erika ist feste Vertretung von Fritz', {p_['nutzer']: p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['nutzer']}[ids['fritz']]['vertretung'] == PE)
    ctx.close()
    rev = P.call('mitarbeiter_hr')[1]['rev']
    P.call('mitarbeiter_hr_save', {'nutzer': ids['fritz'], 'rev': rev, 'vertretung': None, 'aktiv': F_AKTIV})

    # ── Handy (Prüfung 10.11.2026): echte Mobil-Simulation (390 px, Touch, mobiles Ansichtsfenster, 3-fache Pixeldichte) –
    #    im Browser (Höhe 664 mit Leisten) und als Web-App vom Home-Bildschirm (Höhe 844). Prüft: kein waagerechtes Scrollen,
    #    Eingaben ≥ 16 px (sonst vergrößert iOS beim Antippen), Bedienung per Antippen. ──
    def anmelden_handy(user, pw, ip, hoehe):
        ctx = br.new_context(viewport={'width': 390, 'height': hoehe}, device_scale_factor=3, is_mobile=True, has_touch=True,
                             extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin')
        ctx.add_init_script("try { localStorage.setItem('hr-verfall-gesehen', 'hr-verfall-' + new Intl.DateTimeFormat('sv-SE', {timeZone: 'Europe/Berlin'}).format(new Date())); } catch (e) {}")
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.tap('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        return ctx, pg
    HANDY_JS = ("() => ({ breit: document.documentElement.scrollWidth <= window.innerWidth + 1, vw: window.innerWidth, "
                "klein: [...document.querySelectorAll('.hr input:not([type=checkbox]):not([type=file]), .hr select, .hr textarea')]"
                ".filter((e) => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => e.id || e.className).slice(0, 5) })")
    for hoehe_, art_ in ((664, 'browser'), (844, 'webapp')):
        ctx, pg = anmelden_handy('erika', 'Editor-Zugang-77', '198.51.100.3', hoehe_)
        pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-konto .hr-wert')
        h_ = pg.evaluate(HANDY_JS)
        check(f'Handy ({art_}): Mein Urlaub ohne waagerechtes Scrollen, Eingaben ≥ 16 px (kein Zoom beim Antippen)', h_['breit'] and h_['vw'] == 390 and not h_['klein'], h_)
        pg.screenshot(path=os.path.join(SH, f'hr_handy_{art_}_start.png'))
        pg.tap('#regeln .hr-regeln-knopf'); pg.wait_for_function("document.querySelector('#regeln').open")
        pg.tap('#vp-schalter'); pg.wait_for_selector('#vp:not([hidden]) .hr-vp-zeile')
        pg.tap('#vp-plus'); pg.wait_for_function("document.querySelectorAll('#vp-liste .hr-vp-zeile').length === 2")
        h_ = pg.evaluate(HANDY_JS)
        weg_ = pg.evaluate("Math.min(...[...document.querySelectorAll('#vp-liste [data-vp-weg]')].map((b) => b.getBoundingClientRect().height))")
        check(f'Handy ({art_}): Vorplanung und Regeln per Antippen, zwei Zeilen ohne waagerechtes Scrollen, Tippflächen ≥ 40 px', h_['breit'] and not h_['klein'] and weg_ >= 40, (h_, weg_))
        pg.screenshot(path=os.path.join(SH, f'hr_handy_{art_}_mein.png'), full_page=True)
        pg.tap('[data-tab="kalender"]'); pg.wait_for_selector('#kal-plan tbody tr')
        h_ = pg.evaluate(HANDY_JS)
        check(f'Handy ({art_}): Kalender ohne waagerechtes Scrollen der Seite', h_['breit'] and not h_['klein'], h_)
        pg.screenshot(path=os.path.join(SH, f'hr_handy_{art_}_kalender.png'), full_page=True)
        ctx.close()
    ctx, pg = anmelden_handy('paul', 'Personal-Zugang-77', '198.51.100.5', 844)
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-app:not([hidden])')
    for tab_, sel_ in (('antraege', '#antraege-liste > *'), ('planung', '#jp-zeitleiste .hr-jp-zl'), ('uebersicht', '#ueb-tabelle tr'), ('export', '#export-jahr option')):
        pg.tap(f'[data-tab="{tab_}"]'); pg.wait_for_selector(f'#tab-{tab_}:not([hidden]) {sel_}', state='attached')
        h_ = pg.evaluate(HANDY_JS)
        check(f'Handy (Personalstelle): „{tab_}“ ohne waagerechtes Scrollen, Eingaben ≥ 16 px', h_['breit'] and not h_['klein'], h_)
        pg.screenshot(path=os.path.join(SH, f'hr_handy_personal_{tab_}.png'), full_page=True)
    ctx.close()

    # produktiv: jeder Mitarbeiter sieht die normale Seite (otto war nie Tester)
    ctx, pg = anmelden('otto', 'Ohne-Zugang-77', '198.51.100.6')
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-app:not([hidden]), #hr-err:not([hidden])')
    check('Mitarbeiter ohne Tester-Eintrag: normale Seite (Mein Urlaub), kein Hinweis „nicht freigegeben“',
          pg.is_visible('#hr-app') and pg.is_hidden('#hr-err') and pg.is_hidden('[data-tab="antraege"]'), pg.text_content('#hr-err'))
    ctx.close()
    ctx = br.new_context(); pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-login:not([hidden])')
    check('ohne Anmeldung: Anmeldehinweis', pg.is_visible('#hr-login a'))
    ctx.close()
    br.close()

# ── Durchsicht 26.12.2026 (HRC-…): eigene Mitarbeiter in eigener Abteilung, unabhängig vom Stand der Abschnitte oben ──
UE_AUTO = [False]   # Überziehen hier nie von selbst bestätigen
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200   # Mitarbeiter anlegen verlangt eine Anmeldung der letzten Minuten
for u, n, extra in (('rita', 'Rita Richtig', {}), ('viktor', 'Viktor Vertreter', {}), ('petra', 'Petra Zweite', {'grant': ['hr.verwalten', 'hr.genehmigen']}),
                    ('greta', 'Greta Genehmigt', {'grant': ['hr.genehmigen']})):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Durchsicht-Zugang-77', 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
RI, VI, PZ, GR = (Client(f'198.51.100.{i_}') for i_ in (61, 62, 63, 64))
for c_, u in ((RI, 'rita'), (VI, 'viktor'), (PZ, 'petra'), (GR, 'greta')):
    assert c_.call('login', {'username': u, 'password': 'Durchsicht-Zugang-77'})[0] == 200


def angaben(u, **werte):
    global rev
    rev = P.call('mitarbeiter_hr')[1]['rev']
    return hr(ids[u], **werte)


for u in ('rita', 'viktor'):
    angaben(u, abteilung='Durchsicht', jahr=Y - 1, anspruch=30, uebertrag=0)
for u in ('petra', 'greta'):
    angaben(u, aktiv=False)
assert P.call('hr_einstellungen_save', {'sperren': [], 'ferien': [], 'regelSperren': False, 'schliesstage': False, 'verfallAb': None, 'uebertragBis': f'{Y}-03-31',
                                        'ueberziehenMax': 4, 'amStueckMax': 0, 'planung': {'start': '10-01', 'stichtag': '12-31', 'vertretungPflicht': False}})[0] == 200


def eintragen(person, art, von, bis, **w):
    st, r = P.call('hr_eintrag_save', {'person': person, 'art': art, 'von': iso(von), 'bis': iso(bis), 'mail': False, **w})
    assert st == 200, (st, r)
    return r['eintrag']


def aufraeumen(*personen):
    for j_ in (Y - 1, Y, Y + 1):
        for e_ in P.call(f'hr_verwaltung&jahr={j_}')[1]['eintraege']:
            if e_['person'] in personen and e_['status'] in ('beantragt', 'genehmigt'):
                assert P.call('hr_eintrag_save', {'id': e_['id'], 'stornieren': True})[0] == 200


def excel_zeile(name, jahr, monat):
    """Kürzel je Tag eines Mitarbeiters im Export (Index 0 = Tag 1), dazu die Summe Urlaub."""
    req = urllib.request.Request(B + '/api/?action=hr_export', data=json.dumps({'jahr': jahr, 'monate': [monat]}).encode(),
                                 headers={'Content-Type': 'application/json', 'X-CSRF-Token': P.csrf, 'X-Forwarded-For': P.ip})
    ws_ = openpyxl.load_workbook(io.BytesIO(P.http.open(req).read()), data_only=True).worksheets[0]
    z = next(z_ for z_ in range(9, 90) if ws_.cell(z_, 3).value == name)
    k_ = [ws_.cell(z, 4 + i_).value or '' for i_ in range(31)]
    return k_, k_.count('U')


def plan_zeile(c_, person, jahr, monat):
    return next(p_ for p_ in c_.call(f'hr_monat&jahr={jahr}&monat={monat}')[1]['personen'] if p_['id'] == person)['tage']


# HRC-06: erst der freie Tag, dann Urlaub über die ganze Woche – der freie Tag bleibt frei (wie im Konto)
eintragen(ids['rita'], 'X', FEB + dt.timedelta(days=2), FEB + dt.timedelta(days=2))
e_ = eintragen(ids['rita'], 'U', FEB, FEB + dt.timedelta(days=4))
k_, n_ = excel_zeile('Rita Richtig', Y, 2)
i0 = FEB.day - 1
check('Freier Tag vor dem Urlaub eingetragen: Excel zählt so viele Urlaubstage wie das Konto (HRC-06)', e_['tage'] == 4 and n_ == 4 and k_[i0:i0 + 5] == ['U', 'U', 'x', 'U', 'U'], (e_['tage'], k_[i0:i0 + 5]))
pz_ = plan_zeile(P, ids['rita'], Y, 2)
check('… Kalender ebenso; Kollegen sehen durchgehend „abwesend“', [pz_.get(str(FEB.day + i_)) for i_ in range(5)] == ['U', 'U', 'x', 'U', 'U']
      and [plan_zeile(VI, ids['rita'], Y, 2).get(str(FEB.day + i_)) for i_ in range(5)] == ['A'] * 5, pz_)
aufraeumen(ids['rita'])

# HRC-07: Arbeitstage Dienstag bis Samstag – der Samstag zählt im Konto und steht auch in Excel und Kalender
angaben('rita', arbeitstage=[2, 3, 4, 5, 6])
e_ = eintragen(ids['rita'], 'U', FEB + dt.timedelta(days=1), FEB + dt.timedelta(days=5))
eintragen(ids['rita'], 'K', FEB + dt.timedelta(days=12), FEB + dt.timedelta(days=12))
eintragen(ids['viktor'], 'U', FEB + dt.timedelta(days=4), FEB + dt.timedelta(days=7))
k_, n_ = excel_zeile('Rita Richtig', Y, 2)
check('Arbeitstage Di–Sa: Urlaub Di–Sa zählt in Excel fünf Tage wie im Konto, krank am Samstag steht da (HRC-07)', e_['tage'] == 5 and n_ == 5
      and k_[i0:i0 + 7] == ['x', 'U', 'U', 'U', 'U', 'U', ''] and k_[i0 + 12] == 'K', (e_['tage'], k_[i0:i0 + 13]))
pz_ = plan_zeile(P, ids['rita'], Y, 2)
check('… Kalender ebenso', pz_.get(str(FEB.day + 5)) == 'U' and str(FEB.day + 6) not in pz_ and pz_.get(str(FEB.day + 12)) == 'K', pz_)
k_, _ = excel_zeile('Viktor Vertreter', Y, 2)
check('… wer Mo–Fr arbeitet: Wochenende bleibt leer', k_[i0 + 4:i0 + 8] == ['U', '', '', 'U'], k_[i0:i0 + 8])
aufraeumen(ids['rita'], ids['viktor'])
WOCHE_ZE = {'blaetter': [{'name': 'Bericht', 'grid': [
    ['Vorname', 'Nachname', 'Name (Abwesenheit)', 'Abwesenheitsvergütung', 'Startdatum', 'Enddatum', 'Dauer', 'Mitarbeiternummer'],
    ['Rita', 'Richtig', None, None, None, None, None, ''], [None, None, 'Urlaub ', 'Bezahlte Abwesenheit', *[f'{d_:%d.%m.%Y}' for d_ in (FEB + dt.timedelta(days=1), FEB + dt.timedelta(days=5))], '40:00', None],
    ['Viktor', 'Vertreter', None, None, None, None, None, ''], [None, None, 'Urlaub ', 'Bezahlte Abwesenheit', *[f'{d_:%d.%m.%Y}' for d_ in (FEB + dt.timedelta(days=1), FEB + dt.timedelta(days=5))], '32:00', None]]}]}
IMP_ZE = {'art': 'zeiterfassung', 'daten': WOCHE_ZE, 'quelle': 'woche.xlsx', 'optionen': {}}
st, v_ = P.call('import_pruefen', IMP_ZE)
t_ = {z_['name']: z_['text'] for z_ in v_.get('zeilen', []) if z_['schluessel'] == 'Abwesenheiten'}
st2, r = P.call('import_uebernehmen', {**IMP_ZE, 'stand': v_.get('stand')})
ze_ = {e_['person']: (e_['von'], e_['bis'], e_['tage']) for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e_['quelle'] == 'zeiterfassung' and e_['status'] == 'genehmigt'}
check('Import aus der Zeiterfassung: Samstag nur für den, der samstags arbeitet', st == 200 and st2 == 200 and t_ == {'Rita Richtig': 'Urlaub 5 Tage', 'Viktor Vertreter': 'Urlaub 4 Tage'}
      and ze_.get(ids['rita']) == (iso(FEB + dt.timedelta(days=1)), iso(FEB + dt.timedelta(days=5)), 5)
      and ze_.get(ids['viktor']) == (iso(FEB + dt.timedelta(days=1)), iso(FEB + dt.timedelta(days=4)), 4), (st, st2, r.get('error'), t_, ze_))
aufraeumen(ids['rita'], ids['viktor'])
angaben('rita', arbeitstage=[1, 2, 3, 4, 5])

# HRC-15: Urlaub über den Jahreswechsel ist ein Block – kein Einzeltag; ein einzelner Tag im Januar bleibt einer
PHP_EINZEL = ("define('WA_API', true); function ortstag($t) { return substr($t, 0, 10); } function store_read($n) { return []; } require $argv[1]; [$jahr, $l] = json_decode($argv[2], true);"
              "$p = hr_person_norm(['id' => 'p']); $e = []; foreach ($l as $i => [$art, $von, $bis]) $e[] = ['id' => \"e$i\", 'person' => 'p', 'art' => $art, 'von' => $von, 'bis' => $bis, 'status' => 'beantragt', 'erfasst' => ['t' => '2026-12-01T10:00:00Z']];"
              "echo json_encode(hr_einzeltage($p, $e, $jahr, hr_planung_einst()));")


def einzeltage(jahr, *l):
    return json.loads(subprocess.run(['php', '-r', PHP_EINZEL, HR_PHP, json.dumps([jahr, l])], check=True, capture_output=True, text=True).stdout)


ez_ = [einzeltage(2027, ['U', '2026-12-28', '2027-01-04']), einzeltage(2027, ['U', '2026-12-28', '2026-12-30'], ['U', '2027-01-04', '2027-01-04']),
       einzeltage(2027, ['U', '2027-01-04', '2027-01-04']), einzeltage(2027, ['U', '2026-12-28', '2026-12-29'], ['U', '2027-01-04', '2027-01-04']),
       einzeltage(2027, ['U', '2027-12-30', '2028-01-05']), einzeltage(2026, ['U', '2026-12-30', '2027-01-08']), einzeltage(2027, ['U', '2026-12-10', '2026-12-10'])]
check('Einzelne Urlaubstage: Block über den Jahreswechsel (ein Antrag oder zwei) ist kein Einzeltag; allein stehender 04.01. und Lücke am 30.12. schon; Tage anderer Jahre zählen nicht (HRC-15)',
      ez_ == [[], [], ['2027-01-04'], ['2027-01-04'], [], [], []], ez_)

# HRC-01: Notiz „nur für die Personalstelle“ geht nie an den Mitarbeiter – neue, geänderte und früher gespeicherte Einträge
def meine(c_, id_):
    return next(e_ for j_ in (Y, Y - 1) for e_ in c_.call(f'hr_start&jahr={j_}')[1]['eintraege'] if e_['id'] == id_)


ni_u = eintragen(ids['rita'], 'U', FEB, FEB, notiz='Intern-Eins')
ni_k = eintragen(ids['rita'], 'K', FEB + dt.timedelta(days=1), FEB + dt.timedelta(days=1), notiz='Intern-Zwei')
st, r = RI.call('hr_antrag', {'von': iso(FEB + dt.timedelta(days=7)), 'bis': iso(FEB + dt.timedelta(days=8)), 'notiz': 'Meine Reise'})
ni_a = r['eintrag']['id']
assert P.call('hr_entscheiden', {'id': ni_a, 'entscheidung': 'genehmigt'})[0] == 200
eintragen(ids['rita'], 'U', FEB + dt.timedelta(days=7), FEB + dt.timedelta(days=9), id=ni_a, notiz='Intern-Drei')
raw_ = RI.call(f'hr_start&jahr={Y}', raw=True)[2]
check('Notiz der Personalstelle steht nicht in der Antwort an den Mitarbeiter (Urlaub, Krank, geänderter Antrag) (HRC-01)', 'Intern-' not in raw_ and 'notizIntern' not in raw_, raw_[:200])
check('… eigene Notiz am Antrag sieht er weiter, auch nach der Änderung durch die Personalstelle', meine(RI, ni_a)['notiz'] == 'Meine Reise' and meine(RI, ni_a)['bis'] == iso(FEB + dt.timedelta(days=9)), meine(RI, ni_a))
vw_ = {e_['id']: e_ for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege']}
check('… Personalstelle sieht beide getrennt', [(vw_[i_]['notiz'], vw_[i_].get('notizIntern')) for i_ in (ni_u['id'], ni_k['id'], ni_a)]
      == [('', 'Intern-Eins'), ('', 'Intern-Zwei'), ('Meine Reise', 'Intern-Drei')], [(vw_[i_]['notiz'], vw_[i_].get('notizIntern')) for i_ in (ni_u['id'], ni_k['id'], ni_a)])
pn_ = next(a_ for a_ in P.call(f'hr_planung&jahr={Y}')[1]['antraege'] if a_['id'] == ni_a)['notiz']
check('… Jahresplanung (nur Personalstelle) zeigt beide', pn_ == 'Meine Reise · Intern-Drei', pn_)
# R3A-05: eine vor dem Release geöffnete Seite schickt keinen Stand und als Notiz, was sie zeigt (die des Mitarbeiters bzw. nichts)
eintragen(ids['rita'], 'U', FEB, FEB, id=ni_u['id'], notiz='')
eintragen(ids['rita'], 'U', FEB + dt.timedelta(days=7), FEB + dt.timedelta(days=8), id=ni_a, notiz='Meine Reise')
ni_l = lambda *l_: [next((e_['notiz'], e_['notizIntern'], e_['bis']) for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e_['id'] == i_) for i_ in l_]   # noqa: E731
alt_seite = ni_l(ni_u['id'], ni_a)
check('Alte Seite ändert nur den Zeitraum: die interne Notiz bleibt (R3A-05)', alt_seite == [('', 'Intern-Eins', iso(FEB)), ('Meine Reise', 'Intern-Drei', iso(FEB + dt.timedelta(days=8)))], alt_seite)
eintragen(ids['rita'], 'U', FEB, FEB, id=ni_u['id'], notiz='Intern-Neu')
neu_n = ni_l(ni_u['id'])
eintragen(ids['rita'], 'U', FEB, FEB, id=ni_u['id'], notiz='', stand=next(e_['stand'] for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e_['id'] == ni_u['id']))
check('… ein neuer Text ersetzt sie, die heutige Seite kann sie leeren', neu_n[0][1] == 'Intern-Neu' and ni_l(ni_u['id'])[0][1] == '', (neu_n, ni_l(ni_u['id'])))
eintragen(ids['viktor'], 'U', FEB + dt.timedelta(days=7), FEB + dt.timedelta(days=9), id=ni_a, notiz='')
check('… Antrag einem anderen Mitarbeiter zugeordnet: dieser sieht die Notiz des ersten nicht', meine(VI, ni_a)['notiz'] == '', meine(VI, ni_a))
# früher gespeichert (nur „notiz“): Eintrag der Personalstelle und von ihr geänderter Antrag = intern, unveränderter Antrag = eigene Notiz
ab_ = dokument('hr-abwesenheiten')
alt_ = {'person': ids['rita'], 'art': 'U', 'status': 'genehmigt', 'vertretung': None, 'erfasst': {'t': '2026-11-02T09:00:00Z', 'by': 'x', 'byId': 'x'}}
ab_['eintraege'] += [{**alt_, 'id': 'nialt1', 'von': iso(FEB + dt.timedelta(days=14)), 'bis': iso(FEB + dt.timedelta(days=14)), 'quelle': 'personalstelle', 'notiz': 'Alt-Intern-1'},
                     {**alt_, 'id': 'nialt2', 'von': iso(FEB + dt.timedelta(days=15)), 'bis': iso(FEB + dt.timedelta(days=15)), 'quelle': 'antrag', 'notiz': 'Alt-Intern-2',
                      'geaendert': {'t': '2026-11-03T09:00:00Z', 'by': 'x', 'byId': 'x'}},
                     {**alt_, 'id': 'nialt4', 'von': iso(FEB + dt.timedelta(days=17)), 'bis': iso(FEB + dt.timedelta(days=17)), 'quelle': 'personalstelle', 'notizIntern': 'Alt-Intern-4', 'notiz': 'Alt-Intern-Rückfall'},
                     {**alt_, 'id': 'nialt3', 'von': iso(FEB + dt.timedelta(days=16)), 'bis': iso(FEB + dt.timedelta(days=16)), 'quelle': 'vorplanung', 'notiz': 'Alt-Eigen'}]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
raw_ = RI.call(f'hr_start&jahr={Y}', raw=True)[2]
check('Schon gespeicherte Notizen der Personalstelle verschwinden beim Mitarbeiter, seine eigene bleibt', 'Alt-Intern' not in raw_ and meine(RI, 'nialt3')['notiz'] == 'Alt-Eigen', raw_[:200])
vw_ = {e_['id']: e_ for e_ in P.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege']}
check('… die Personalstelle sieht sie weiter', [vw_[i_].get('notizIntern') for i_ in ('nialt1', 'nialt2', 'nialt3', 'nialt4')] == ['Alt-Intern-1', 'Alt-Intern-2', '', 'Alt-Intern-4 · Alt-Intern-Rückfall'], [vw_[i_].get('notizIntern') for i_ in ('nialt1', 'nialt2', 'nialt3', 'nialt4')])
# auch wer selbst zur Personalstelle gehört, sieht interne Notizen über sich nicht
angaben('petra', aktiv=True)
ni_p = eintragen(ids['petra'], 'K', FEB, FEB, notiz='Intern-Petra')
check('Personalstelle: interne Notiz zum eigenen Eintrag fehlt in „Alle Einträge“ und Jahresplanung', 'Intern-Petra' not in PZ.call(f'hr_verwaltung&jahr={Y}', raw=True)[2]
      and 'Intern-Petra' in P.call(f'hr_verwaltung&jahr={Y}', raw=True)[2] and 'Intern-Petra' not in PZ.call(f'hr_start&jahr={Y}', raw=True)[2])
aufraeumen(ids['petra']); angaben('petra', aktiv=False)
aufraeumen(ids['rita'], ids['viktor'])

# HRC-02: Resturlaub, der am Verfallstag verfällt, deckt keinen Urlaub danach (Antrag, Vorschau, Vorplanung, Jahresplanung, Freigabe)
angaben('rita', jahr=Y, anspruch=30, uebertrag=9, arbeitstage=[1, 2, 3, 4, 5, 6, 7])   # ohne Wochenenden: die Tage lassen sich ohne Kalender zählen
JUL = dt.date(Y, 7, 1)   # Juli bis September: keine Feiertage in Hamburg
ZR38 = [{'von': iso(JUL + dt.timedelta(days=30 * i_)), 'bis': iso(JUL + dt.timedelta(days=30 * i_ + n_ - 1))} for i_, n_ in enumerate((14, 14, 10))]
st, r = RI.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': ZR38})
check('Resturlaub 9 (verfällt am 31.03.), Anspruch 30: 38 Tage ab Juli gehen um 8 ins Minus – der Text nennt die Frist (HRC-02)', st == 200 and r['ueberzug'] == 8 and r['verfuegbarDanach'] == -8
      and 'verfügbar 30 Tage, damit 8 Tage im Minus.' in (r['ueberzugText'] or '') and f'Nicht mitgezählt: 9 Tage Resturlaub, nur bis zum 31.03.{Y} zu nehmen.' in r['ueberzugText'], (r.get('ueberzug'), r.get('ueberzugText')))
st, r = RI.call('hr_vorplanung', {'zeitraeume': ZR38, 'ueberziehen': True})
check('… Vorplanung über der Grenze von 4 Tagen abgelehnt, auch mit Bestätigung', st == 409 and 'nicht möglich' in r.get('error', ''), (st, r.get('error')))
VOR_FRIST = {'von': f'{Y}-02-01', 'bis': f'{Y}-02-09'}
st, r = RI.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': [VOR_FRIST] + ZR38[:2]})
check('… 9 Tage vor dem Verfallstag und 28 danach reichen wie bisher', st == 200 and r['ueberzug'] == 0 and r['verfuegbarDanach'] == 2, (r.get('ueberzug'), r.get('verfuegbarDanach')))
# R3A-04: was der Antrag vom verfallenden Resturlaub selbst nutzt, zählt als verfügbar – „nicht mitgezählt“ ist nur, was danach noch verfällt
e_ = eintragen(ids['rita'], 'U', JUL, JUL + dt.timedelta(days=29))   # die 30 Tage Anspruch sind verplant, 9 Tage Resturlaub offen
FRIST_ = f'nur bis zum 31.03.{Y} zu nehmen.'
tx_ = [RI.call('hr_antrag_pruefen', {'vorplanung': True, 'zeitraeume': z_})[1]['ueberzugText'] or '' for z_ in (
    [{'von': f'{Y}-02-01', 'bis': f'{Y}-02-12'}],
    [{'von': f'{Y}-02-01', 'bis': f'{Y}-02-05'}, {'von': f'{Y}-09-06', 'bis': f'{Y}-09-07'}])]
check('Hinweis beim Überziehen: 12 Tage im Februar brauchen den Resturlaub ganz auf, 5 im Februar und 2 im September lassen 4 Tage verfallen (R3A-04)',
      'verfügbar 9 Tage, damit 3 Tage im Minus.' in tx_[0] and 'Nicht mitgezählt' not in tx_[0]
      and 'verfügbar 5 Tage, damit 2 Tage im Minus.' in tx_[1] and f'Nicht mitgezählt: 4 Tage Resturlaub, {FRIST_}' in tx_[1], tx_)
assert P.call('hr_eintrag_save', {'id': e_['id'], 'stornieren': True})[0] == 200
# schon gespeicherte Anträge (Stand vor dieser Prüfung): Genehmigende sehen das Minus, die Jahresplanung meldet einen Konflikt, die Freigabe überspringt sie
ab_ = dokument('hr-abwesenheiten')
ab_['eintraege'] += [{'id': f'vf{i_}', 'person': ids['rita'], 'art': 'U', **z_, 'status': 'beantragt', 'notiz': '', 'vertretung': None, 'quelle': 'antrag',
                      'erfasst': {'t': f'{Y - 1}-12-01T09:00:00Z', 'by': 'Rita Richtig', 'byId': ids['rita']}} for i_, z_ in enumerate(ZR38)]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
of_ = {a_['id']: a_ for a_ in GR.call('hr_offen')[1]['offen']}
check('Offene Anträge: Genehmigende sehen den Überzug (8 Tage, Resturlaub verfällt)', (of_['vf0'].get('ueberzug') or {}).get('tage') == 8 and of_['vf0']['ueberzug']['jahr'] == Y, of_['vf0'].get('ueberzug'))
pl_ = [a_ for a_ in P.call(f'hr_planung&jahr={Y}')[1]['antraege'] if a_['person'] == ids['rita']]
check('Jahresplanung: Konflikt „Mehr als der Resturlaub (um 8 Tage)“, nicht gesammelt genehmigbar', len(pl_) == 3 and not any(a_['frei'] for a_ in pl_)
      and all('Mehr als der Resturlaub (um 8 Tage)' in [k_['text'] for k_ in a_['konflikte']] for a_ in pl_), pl_)
st, r = P.call('hr_planung_freigeben', {'jahr': Y, 'ids': ['vf0', 'vf1', 'vf2']})
check('… Freigabe überspringt alle drei', st == 200 and r['genehmigt'] == [] and {x_['grund'] for x_ in r['uebersprungen']} == {'Konflikt'}, r)
aufraeumen(ids['rita'])

# HRC-03: Übertrag über den Jahreswechsel nur einmal verplanbar – offene Anträge des alten Jahres mindern ihn, und ein
# nachgereichter Antrag im alten Jahr zählt gegen den schon verplanten Urlaub des neuen (Jahrespaar Y und Y + 1, ohne Verfall)
angaben('rita', jahr=Y, anspruch=30, uebertrag=0, verfall=False)
eintragen(ids['rita'], 'U', JUL, JUL + dt.timedelta(days=26))   # 27 von 30 Tagen: 3 gehen nach Y + 1
NOV3 = {'von': f'{Y}-11-08', 'bis': f'{Y}-11-10'}
konto_ = lambda c_, j_, feld='konto': c_.call(f'hr_start&jahr={j_}')[1][feld]   # noqa: E731
vor_ = konto_(RI, Y + 1)['verfuegbar']
st, r = RI.call('hr_antrag', NOV3)
k_ = konto_(RI, Y + 1)
check('Offener Antrag im alten Jahr mindert, was im neuen verfügbar ist (33 → 30), der Übertrag selbst bleibt bis zur Genehmigung (HRC-03)',
      st == 200 and vor_ == 33 and k_['verfuegbar'] == 30 and k_['uebertrag'] == 3, (st, vor_, k_))
assert RI.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})[0] == 200
e33_ = eintragen(ids['rita'], 'U', dt.date(Y + 1, 7, 1), dt.date(Y + 1, 8, 2))   # 33 Tage: Übertrag ganz verplant
st, r = RI.call('hr_antrag', NOV3)
check('Nachgereichter Antrag im alten Jahr: Rückfrage, weil der Übertrag im neuen Jahr schon verplant ist', st == 409 and (r.get('bestaetigen') or {}).get('tage') == 3
      and f'Ihre Urlaubstage {Y + 1} nicht' in r.get('error', ''), (st, r))
z_ = RI.call('hr_antrag_pruefen', {'zeitraeume': [{'von': f'{Y}-11-08', 'bis': f'{Y}-11-12'}]})[1]['zeitraeume'][0]
check('… 5 Tage: über der Grenze von 4 abgelehnt', z_['ueberzug'] == 5 and 'nicht möglich' in (z_['fehler'] or ''), z_)
st, r = RI.call('hr_antrag', {**NOV3, 'ueberziehen': True})
of_ = next((a_ for a_ in GR.call('hr_offen')[1]['offen'] if a_['person'] == ids['rita']), {})
check('… bestätigt: Hinweis nennt das Jahr, der Genehmigende sieht 3 Tage im Minus', st == 200 and f'übersteigt Ihren Resturlaub {Y + 1} um 3 Tage' in (r.get('hinweis') or '')
      and (of_.get('ueberzug') or {}).get('tage') == 3 and of_['ueberzug']['jahr'] == Y + 1, (st, r.get('hinweis'), of_.get('ueberzug')))
if st == 200: assert RI.call('hr_antrag_zurueckziehen', {'id': r['eintrag']['id']})[0] == 200
angaben('rita', jahr=Y + 1, anspruch=30, uebertrag=1)   # von Hand gesetzter Übertrag: das alte Jahr ändert nichts mehr, 2 Tage Minus standen schon da
z_ = RI.call('hr_antrag_pruefen', {'zeitraeume': [NOV3]})[1]['zeitraeume'][0]
check('… ein Minus im Folgejahr, das der Antrag nicht verursacht, hält ihn nicht auf', konto_(RI, Y + 1)['verfuegbar'] == -2 and z_['ueberzug'] == 0 and z_['fehler'] is None, z_)
angaben('rita', jahr=Y + 1, anspruch=None, uebertrag=None)
aufraeumen(ids['rita'])
# Gleittage: zwei gewährt, Dezember/Januar hintereinander – in beiden Reihenfolgen nur einmal
assert P.call('hr_gleittage_save', {'person': ids['rita'], 'tage': 2, 'grund': 'Test', 'jahr': Y})[0] == 200
G_ALT, G_NEU = ({'art': 'G', 'von': f'{Y}-11-08', 'bis': f'{Y}-11-09'}, {'art': 'G', 'von': f'{Y + 1}-01-11', 'bis': f'{Y + 1}-01-12'})
for erst_, dann_ in ((G_ALT, G_NEU), (G_NEU, G_ALT)):
    st, r = RI.call('hr_antrag', erst_)
    st2, r2 = RI.call('hr_antrag', dann_)
    frei_ = [konto_(RI, j_, 'gleitKonto')['verfuegbar'] for j_ in (Y, Y + 1)]
    check(f'Gleittage: 2 gewährt, zuerst {erst_["von"]} beantragt – {dann_["von"]} dann abgelehnt, in beiden Jahren nichts mehr verfügbar', st == 200 and st2 == 409
          and 'verfügbar 0 Tage' in r2.get('error', '') and frei_ == [0, 0], (st, st2, r2.get('error'), frei_))
    for x_ in (r, r2):
        if x_.get('eintrag'): assert RI.call('hr_antrag_zurueckziehen', {'id': x_['eintrag']['id']})[0] == 200
ab_ = dokument('hr-abwesenheiten')
ab_['eintraege'] += [{'id': f'gl{i_}', 'person': ids['rita'], **z_, 'status': 'beantragt', 'notiz': '', 'vertretung': None, 'quelle': 'antrag',
                      'erfasst': {'t': f'{Y - 1}-12-01T09:00:00Z', 'by': 'Rita Richtig', 'byId': ids['rita']}} for i_, z_ in enumerate((G_ALT, G_NEU))]
ab_['rev'] = ab_.get('rev', 0) + 1
storage_write('hr-abwesenheiten', ab_)
of_ = {a_['id']: a_ for a_ in GR.call('hr_offen')[1]['offen']}
check('… früher doppelt gestellt: der Genehmigende sieht an beiden 2 Tage im Minus', [(of_[i_].get('ueberzug') or {}).get('tage') for i_ in ('gl0', 'gl1')] == [2, 2], [of_[i_].get('ueberzug') for i_ in ('gl0', 'gl1')])
aufraeumen(ids['rita'])
angaben('rita', jahr=Y, anspruch=30, uebertrag=0, verfall=True, arbeitstage=[1, 2, 3, 4, 5])

# HRC-04: geänderte Arbeitstage gelten ab einem Tag – vergangener Urlaub, Übertrag und Excel bleiben, wie sie waren
eintragen(ids['rita'], 'U', montag(Y, 8, 2), montag(Y, 8, 2) + dt.timedelta(days=11))      # zwei Wochen, Mo–Fr = 10 Tage
eintragen(ids['rita'], 'U', montag(Y + 1, 2), montag(Y + 1, 2) + dt.timedelta(days=4))     # eine Woche im Folgejahr
bild_ = lambda: ([konto_(RI, Y)[f_] for f_ in ('anspruch', 'genommen', 'geplant', 'rest', 'verfuegbar')], excel_zeile('Rita Richtig', Y, 8))   # noqa: E731
vor_, folge_ = bild_(), konto_(RI, Y + 1)
check('Ausgangslage: fünf Arbeitstage, 10 Tage geplant, Übertrag 20', vor_[0] == [30, 0, 10, 20, 20] and folge_['uebertrag'] == 20 and folge_['geplant'] == 5, (vor_[0], folge_))
rev = P.call('mitarbeiter_hr')[1]['rev']
falsch_ = [P.call('mitarbeiter_hr_save', {'nutzer': ids['rita'], 'rev': rev, 'arbeitstage': [1, 2, 3, 4], 'arbeitstageAb': w_})[0] for w_ in ('2027-02-30', 'morgen', 5, f'{Y + 5}-01-01')]
check('Arbeitstage gültig ab: ungültiges Datum 422', falsch_ == [422] * 4, falsch_)
angaben('rita', arbeitstage=[1, 2, 3, 4], arbeitstageAb=f'{Y + 1}-01-01')
nach_, folge_ = bild_(), konto_(RI, Y + 1)
check(f'Mo–Do ab 01.01.{Y + 1}: Konto und Excel des Jahres davor unverändert, der Übertrag auch; im neuen Jahr zählt die Woche 4 Tage (HRC-04)',
      nach_ == vor_ and folge_['uebertrag'] == 20 and folge_['geplant'] == 4, (vor_, nach_, folge_))
pr_ = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == ids['rita'])
check('… gespeichert mit dem früheren Abschnitt, Protokoll nennt das Datum', pr_['arbeitstage'] == [1, 2, 3, 4] and pr_['arbeitstageFrueher'] == [{'bis': f'{Y}-12-31', 'tage': [1, 2, 3, 4, 5]}]
      and f'(Arbeitstage ab 01.01.{Y + 1}: Mo Di Mi Do)' in json.dumps(A.call('log')[1], ensure_ascii=False), pr_)
check('… Mitarbeiter: Seite bekommt beide Abschnitte (Vorschau der Tage)', konto_(RI, Y, 'ich')['arbeitstageFrueher'] == pr_['arbeitstageFrueher'])
angaben('rita', arbeitstage=[1, 2, 3, 4], pos=5)
check('… Speichern ohne Änderung der Arbeitstage lässt die Abschnitte stehen', bild_() == vor_ and konto_(RI, Y + 1)['geplant'] == 4)
angaben('rita', arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb=f'{Y + 1}-01-01')
pr_ = next(p_ for p_ in P.call('mitarbeiter_hr')[1]['personen'] if p_['id'] == ids['rita'])
check('… zurück auf fünf Tage ab demselben Tag: kein eigener Abschnitt mehr', pr_['arbeitstageFrueher'] == [] and konto_(RI, Y + 1)['geplant'] == 5, pr_)
angaben('rita', arbeitstage=[1, 2, 3, 4])
check('… ohne „gültig ab“ (ältere Oberfläche) wie bisher für alle Zeit', konto_(RI, Y)['geplant'] == 8 and konto_(RI, Y + 1)['uebertrag'] == 22, (konto_(RI, Y), konto_(RI, Y + 1)))
angaben('rita', arbeitstage=[1, 2, 3, 4, 5])
aufraeumen(ids['rita'])
PHP_TAGE = ("define('WA_API', true); function store_read($n) { return []; } require $argv[1]; $p = hr_person_norm(['id' => 'p', 'eintritt' => '2026-03-01', 'jahre' => ['2026' => ['anspruch' => 30]]]);"
            "$o = [hr_anspruch_info($p, 2026)['mindest']]; foreach (json_decode($argv[2], true) as [$t, $ab]) { $p = hr_person_norm(array_merge($p, hr_arbeitstage_ab($p, $t, $ab)));"
            "$o[] = array_map(function ($a) { return $a['bis'] . ':' . implode('', $a['tage']); }, $p['arbeitstageFrueher']); } $p['eintritt'] = '2026-06-15'; $o[] = hr_anspruch_info($p, 2026)['tage']; echo json_encode($o);")
pt_ = json.loads(subprocess.run(['php', '-r', PHP_TAGE, HR_PHP, json.dumps([[[1, 2, 3, 4], '2027-01-01'], [[1, 3, 5], '2027-07-01'], [[1, 2], '2027-03-01'], [[1, 2, 3, 4], '2027-02-01'],
                                                                             [[1, 2, 3, 4], '2027-04-01'], [[1, 2, 3, 4], '2026-06-01']])],
                                check=True, capture_output=True, text=True).stdout)
check('Mehrere Wechsel: Abschnitte aufsteigend, ein früherer Wechsel ersetzt spätere, gleiche Tage verschmelzen, ihr Beginn lässt sich nach hinten und vorn berichtigen; Mindesturlaub im Eintrittsjahr nach den damaligen Tagen',
      pt_ == [False, ['2026-12-31:12345'], ['2026-12-31:12345', '2027-06-30:1234'], ['2026-12-31:12345', '2027-02-28:1234'], ['2026-12-31:12345'],
              ['2027-03-31:12345'], ['2026-05-31:12345'], 16], pt_)

# R3A-01/02: die ersten Angaben eines Mitarbeiters gelten von Anfang an, ein falsches „gültig ab“ lässt sich berichtigen
for u, n in (('nadja', 'Nadja Neu'), ('ole', 'Ole Angelegt')):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': 'viewer', 'active': True, 'password': 'Durchsicht-Zugang-77', 'mustChange': False})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
pers_ = lambda u_, j_=Y: next(p_ for p_ in P.call(f'mitarbeiter_hr&jahr={j_}')[1]['personen'] if p_['id'] == ids[u_])   # noqa: E731
angaben('nadja', jahr=Y, anspruch=24, eintritt=f'{Y}-06-01', arbeitstage=[1, 2, 3, 4], arbeitstageAb=f'{Y}-09-01')
eintragen(ids['nadja'], 'U', montag(Y, 7, 2), montag(Y, 7, 2) + dt.timedelta(days=11))   # zwei Wochen Mo–Do = 8 Tage
n_ = pers_('nadja')
check('Erste Angaben (Eintritt 01.06., 24 Tage, Mo–Do): gelten von Anfang an – Mindesturlaub 16, zwei Wochen Urlaub 8 Tage (R3A-01)',
      n_['arbeitstageFrueher'] == [] and [n_['konto'][f_] for f_ in ('anspruch', 'geplant', 'rest')] == [16, 8, 8], (n_['arbeitstageFrueher'], n_['konto']))
angaben('nadja', arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb=f'{Y}-10-01')
stand_ = []
for ab_ in (f'{Y}-07-01', f'{Y}-11-01', f'{Y}-11-01'):
    angaben('nadja', arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb=ab_)
    n_ = pers_('nadja'); stand_.append((n_['arbeitstageFrueher'], n_['konto']['geplant']))
check('Falsches „gültig ab“ bei gleichen Arbeitstagen berichtigt, nach vorn und nach hinten: der Urlaub im Juli zählt 10 bzw. 8 Tage (R3A-02)',
      stand_ == [([{'bis': f'{Y}-06-30', 'tage': [1, 2, 3, 4]}], 10)] + [([{'bis': f'{Y}-10-31', 'tage': [1, 2, 3, 4]}], 8)] * 2, stand_)
lg_ = json.dumps(A.call('log')[1], ensure_ascii=False)
check('… im Protokoll steht jede Berichtigung einmal, Speichern ohne Änderung nicht', [lg_.count(f'(Arbeitstage ab 01.{m_}.{Y}: Mo Di Mi Do Fr)') for m_ in ('10', '07', '11')] == [1, 1, 1], lg_[:900])
angaben('nadja', arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb='1995-04-01')
check('… Beginn vor 2000 (langjährige Mitarbeiter): gilt für alle Zeit', pers_('nadja')['arbeitstageFrueher'] == [], pers_('nadja')['arbeitstageFrueher'])
hr(ids['paul'], arbeitstage=[1, 2, 3, 4, 5]); hr(ids['paul'], arbeitstage=[1, 2, 3, 4], arbeitstageAb=f'{Y}-01-01')
eigen_ = [P.call('mitarbeiter_hr_save', {'nutzer': ids['paul'], 'rev': P.call('mitarbeiter_hr')[1]['rev'], 'arbeitstage': [1, 2, 3, 4], 'arbeitstageAb': ab_})[0] for ab_ in (f'{Y}-02-01', f'{Y}-01-01')]
check('… den eigenen Beginn ändert nur eine andere Person (Vier-Augen-Prinzip), unverändert geschickt stört er nicht', eigen_ == [403, 200] and pers_('paul')['arbeitstageFrueher'][0]['bis'] == f'{Y - 1}-12-31', eigen_)
rev = P.call('mitarbeiter_hr')[1]['rev']
hr(ids['paul'], arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb=f'{Y}-01-01')
aufraeumen(ids['nadja']); angaben('nadja', aktiv=False)

# HRC-05: wer in der Zeit selbst jemanden vertritt – Hinweis für Genehmigende und Konflikt in der Jahresplanung, keine Ablehnung
angaben('rita', vertretung=ids['viktor']); angaben('viktor', abteilung='Durchsicht Zwei')   # Viktor vertritt Rita fest, andere Abteilung
RW = {'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=4))}
st, r = RI.call('hr_antrag', RW)
VR = r['eintrag']['id']
assert P.call('hr_entscheiden', {'id': VR, 'entscheidung': 'genehmigt'})[0] == 200
st, r = VI.call('hr_antrag', {'von': iso(FEB + dt.timedelta(days=2)), 'bis': iso(FEB + dt.timedelta(days=8))})
VV = r['eintrag']['id'] if st == 200 else None
TEXT_ = f'{FEB + dt.timedelta(days=2):%d.%m.%Y}–{FEB + dt.timedelta(days=4):%d.%m.%Y}'
check('Vertretung beantragt Urlaub in der Zeit, in der sie vertritt: angenommen (HRC-05)', st == 200, (st, r))
offen_ = lambda c_: next(a_ for a_ in c_.call('hr_offen')[1]['offen'] if a_['id'] == VV)   # noqa: E731
check('… Personalstelle sieht am Antrag, wen sie dann vertritt', offen_(P)['vertritt'] == [f'Rita Richtig ({TEXT_})'], offen_(P).get('vertritt'))
gr_ = GR.call('hr_offen', raw=True)[2]
check('… wer nur genehmigt und beide Abteilungen im Kalender nicht sieht: Hinweis ohne Namen und Tage', offen_(GR)['vertritt'] == ['eine Person aus einer anderen Abteilung'] and 'Rita' not in gr_, offen_(GR).get('vertritt'))
angaben('greta', aktiv=True, abteilung='Durchsicht')
check('… aus der Abteilung der vertretenen Person: mit Namen (steht dort auch im Kalender als abwesend)', offen_(GR)['vertritt'] == [f'Rita Richtig ({TEXT_})'], offen_(GR).get('vertritt'))
pj_ = lambda: next(a_ for a_ in P.call(f'hr_planung&jahr={Y}')[1]['antraege'] if a_['id'] == VV)   # noqa: E731
check('… Jahresplanung: Konflikt, nicht gesammelt genehmigbar', pj_()['frei'] is False and [k_['text'] for k_ in pj_()['konflikte']] == [f'Vertritt in dieser Zeit Rita Richtig ({TEXT_})'], pj_())
st, r = P.call('hr_planung_freigeben', {'jahr': Y, 'ids': [VV]})
check('… Freigabe überspringt ihn', st == 200 and r['genehmigt'] == [] and r['uebersprungen'] == [{'id': VV, 'grund': 'Konflikt'}], r)
eintragen(ids['rita'], 'K', FEB, FEB + dt.timedelta(days=4), id=VR)
gr_ = GR.call('hr_offen', raw=True)[2]
check('… Ritas Urlaub wird zu Krank geändert: der Hinweis bleibt gleich und verrät nichts', offen_(GR)['vertritt'] == [f'Rita Richtig ({TEXT_})'] and 'Krank' not in gr_ and '"K"' not in gr_, offen_(GR))
aufraeumen(ids['rita'])
check('… Abwesenheit storniert: kein Hinweis, kein Konflikt mehr', offen_(P)['vertritt'] == [] and pj_()['frei'] is True, pj_())
eintragen(ids['rita'], 'U', FEB, FEB + dt.timedelta(days=4))
check('… Urlaub der Personalstelle ohne Vertretung: kein Hinweis', offen_(P)['vertritt'] == [])
aufraeumen(ids['rita'], ids['viktor'])
angaben('rita', vertretung=None); angaben('viktor', abteilung='Durchsicht'); angaben('greta', aktiv=False)

# HRC-08: zwei Bearbeiter – wer mit veraltetem Stand speichert, bekommt 409 statt die fremde Änderung zu überschreiben
liste_ = lambda c_, id_: next(e_ for e_ in c_.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if e_['id'] == id_)   # noqa: E731
KR = {'person': ids['rita'], 'art': 'K', 'von': iso(FEB), 'bis': iso(FEB + dt.timedelta(days=2))}
kr_ = eintragen(ids['rita'], 'K', FEB, FEB + dt.timedelta(days=2))['id']
s_paul, s_petra = liste_(P, kr_)['stand'], liste_(PZ, kr_)['stand']
st, r = PZ.call('hr_eintrag_save', {**KR, 'id': kr_, 'bis': iso(FEB + dt.timedelta(days=9)), 'notiz': 'verlängert', 'stand': s_petra})
st2, r2 = P.call('hr_eintrag_save', {**KR, 'id': kr_, 'notiz': 'AU liegt vor', 'stand': s_paul})
e_ = liste_(P, kr_)
check('Eintrag inzwischen von jemand anderem geändert: 409 mit Hinweis, die Verlängerung bleibt (HRC-08)', st == 200 and st2 == 409 and 'von jemand anderem geändert' in r2.get('error', '')
      and (e_['bis'], e_['notizIntern']) == (iso(FEB + dt.timedelta(days=9)), 'verlängert'), (st, st2, r2.get('error'), e_))
check('… Stornieren mit altem Stand ebenso', P.call('hr_eintrag_save', {'id': kr_, 'stornieren': True, 'stand': s_paul})[0] == 409 and liste_(P, kr_)['status'] == 'genehmigt')
st, r = P.call('hr_eintrag_save', {**KR, 'id': kr_, 'bis': e_['bis'], 'notiz': 'AU liegt vor', 'stand': e_['stand']})
check('… mit dem aktuellen Stand gespeichert, die Antwort nennt den neuen', st == 200 and r['eintrag']['stand'] == liste_(P, kr_)['stand'] != e_['stand'], (st, r))
check('… ohne Stand (ältere Oberfläche) wie bisher', P.call('hr_eintrag_save', {**KR, 'id': kr_, 'notiz': ''})[0] == 200)
check('… Mitarbeiter bekommt keinen Stand', 'stand' not in RI.call(f'hr_start&jahr={Y}')[1]['eintraege'][0])
aufraeumen(ids['rita'])
MA_ALT = P.call('mitarbeiter_hr')[1]['mail']
MB = {'monat': {'an': False}, 'test': {'an': False, 'adresse': ''}, 'geburtstag': {'an': False}, 'steuerberater': {'an': False, 'adresse': '', 'tag': 5}}
assert P.call('hr_mail_save', MB)[0] == 200
s_paul = P.call('mitarbeiter_hr')[1]['mail']['einstStand']
st, r = PZ.call('hr_mail_save', {**MB, 'steuerberater': {'an': False, 'adresse': 'kanzlei@example.org', 'tag': 3}, 'stand': s_paul})
st2, r2 = P.call('hr_mail_save', {**MB, 'test': {'an': False, 'adresse': 'test@example.org'}, 'stand': s_paul})
em_ = P.call('mitarbeiter_hr')[1]['mail']
check('E-Mail-Einstellungen: veralteter Stand 409, die Adresse des Steuerberaters bleibt', st == 200 and st2 == 409 and 'von jemand anderem geändert' in r2.get('error', '')
      and em_['einst']['steuerberater']['adresse'] == 'kanzlei@example.org' and em_['einst']['test']['adresse'] == '', (st, st2, r2.get('error'), em_['einst']))
d_ = dokument('hr-einstellungen'); d_['mail']['monat']['stand'] = '2026-11'; storage_write('hr-einstellungen', d_)
st, r = P.call('hr_mail_save', {**MB, 'stand': em_['einstStand']})
check('… Vermerk eines automatischen Versands ist keine fremde Änderung; ohne Stand wie bisher', st == 200 and P.call('hr_mail_save', MB)[0] == 200, (st, r.get('error')))

# Oberfläche der Durchsicht (Personalstelle Paul, Mitarbeiterin Rita)
with sync_playwright() as p:
    br = p.chromium.launch()
    # HRC-04: Dialog fragt nach dem ersten Tag, sobald sich die Arbeitstage ändern
    ctx, pg = anmelden('paul', 'Personal-Zugang-77', '198.51.100.5')
    pg.click('#vt-users'); pg.wait_for_selector(f'tr[data-hr-uid="{ids["rita"]}"]')

    def rita_dialog():
        pg.click(f'tr[data-hr-uid="{ids["rita"]}"] button'); pg.wait_for_selector('#dlg-hr-person[open] [name="hr_tag"]')

    rita_dialog()
    zu_ = pg.is_hidden('.hr-tage-ab')
    pg.uncheck('#dlg-hr-person [name="hr_tag"][value="5"]'); auf_ = pg.is_visible('.hr-tage-ab'); heute_ = pg.input_value('[name="hr_tage_ab"]')
    pg.check('#dlg-hr-person [name="hr_tag"][value="5"]'); wieder_ = pg.is_hidden('.hr-tage-ab')
    check('Verwaltung → Mitarbeiter: „gültig ab“ erscheint nur bei geänderten Arbeitstagen, Vorgabe heute (HRC-04)', zu_ and auf_ and wieder_ and heute_ == iso(dt.date.today()), (zu_, auf_, wieder_, heute_))
    pg.uncheck('#dlg-hr-person [name="hr_tag"][value="5"]'); pg.fill('[name="hr_tage_ab"]', '')
    pg.click('#dlg-hr-person button[type="submit"]')
    pg.wait_for_function("document.querySelector('#dlg-hr-person .form-err').textContent.includes('ersten Tag')")
    pg.fill('[name="hr_tage_ab"]', f'{Y + 1}-01-01')
    pg.locator('.hr-tage-ab').scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_arbeitstage_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.locator('.hr-tage-ab').scroll_into_view_if_needed()
    breit_ = pg.evaluate('document.documentElement.scrollWidth')
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_arbeitstage_390.png'))
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#dlg-hr-person button[type="submit"]'); pg.wait_for_selector('#dlg-hr-person', state='hidden')
    pg.wait_for_selector(f'tr[data-hr-uid="{ids["rita"]}"]:has-text("ab 01.01.{Y + 1}")')
    rita_dialog()
    txt_ = pg.inner_text('#dlg-hr-person .hr-tage-feld')
    check('… gespeichert: Liste und Dialog nennen den Beginn und die bisherigen Tage; 390 px ohne waagerechtes Scrollen', f'Gilt ab 01.01.{Y + 1}. Davor: Mo Di Mi Do Fr (bis 31.12.{Y})' in txt_ and breit_ <= 391, (txt_, breit_))
    # R3A-02: der gespeicherte Beginn steht im Feld und lässt sich berichtigen, ohne die Arbeitstage zu ändern
    da_ = pg.is_visible('.hr-tage-ab') and pg.input_value('[name="hr_tage_ab"]')
    pg.locator('.hr-tage-ab').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_arbeitstage_gespeichert.png'))
    pg.fill('[name="hr_tage_ab"]', f'{Y + 1}-04-01')
    pg.click('#dlg-hr-person button[type="submit"]'); pg.wait_for_selector('#dlg-hr-person', state='hidden')
    pg.wait_for_selector(f'tr[data-hr-uid="{ids["rita"]}"]:has-text("ab 01.04.{Y + 1}")')
    check('… Feld zeigt den gespeicherten Beginn; ein anderer Tag berichtigt ihn (R3A-02)', da_ == f'{Y + 1}-01-01' and pers_('rita')['arbeitstageFrueher'] == [{'bis': f'{Y + 1}-03-31', 'tage': [1, 2, 3, 4, 5]}], (da_, pers_('rita')['arbeitstageFrueher']))

    # R3A-01: Ole hat noch keine Angaben – kein Datum, die Arbeitstage gelten von Anfang an; nur angelegt (ohne Anspruch): Vorgabe Jahresbeginn statt heute
    def ole_dialog():
        pg.reload(); pg.click('#vt-users'); pg.wait_for_selector(f'tr[data-hr-uid="{ids["ole"]}"]')
        pg.click(f'tr[data-hr-uid="{ids["ole"]}"] button'); pg.wait_for_selector('#dlg-hr-person[open] [name="hr_tag"]')
        pg.uncheck('#dlg-hr-person [name="hr_tag"][value="5"]')

    ole_dialog(); neu_ = pg.is_hidden('.hr-tage-ab')
    angaben('ole', arbeitstage=[1, 2, 3, 4, 5], jahr=Y - 1, anspruch='', uebertrag='')   # wie „Mitarbeiter anlegen“ des Administrators
    ole_dialog(); vorgabe_ = pg.input_value('[name="hr_tage_ab"]') if pg.is_visible('.hr-tage-ab') else None
    pg.fill('[name="hr_tage_ab"]', f'{Y - 1}-02-01'); pg.uncheck('#dlg-hr-person [name="hr_tag"][value="4"]'); bleibt_ = pg.input_value('[name="hr_tage_ab"]')
    pg.fill('[name="hr_anspruch"]', '24')
    pg.click('#dlg-hr-person button[type="submit"]'); pg.wait_for_selector('#dlg-hr-person', state='hidden')
    check('Erste Angaben: kein „gültig ab“; nur angelegter Mitarbeiter: Vorgabe Jahresbeginn, weitere Haken lassen den gewählten Tag stehen (R3A-01)', neu_ and vorgabe_ == f'{Y - 1}-01-01' and bleibt_ == f'{Y - 1}-02-01'
          and pers_('ole')['arbeitstage'] == [1, 2, 3] and pers_('ole')['arbeitstageFrueher'] == [{'bis': f'{Y - 1}-01-31', 'tage': [1, 2, 3, 4, 5]}], (neu_, vorgabe_, bleibt_, pers_('ole')))
    angaben('ole', aktiv=False)
    # R3A-06: „Speichern“ der Urlaubseinstellungen lässt angefangene Eingaben der E-Mail-Karte stehen
    pg.click('#vt-urlaub'); pg.wait_for_selector('#hr-mail')
    pg.fill('#hrm-test-adresse', 'angefangen@example.org'); pg.check('#hrm-geburtstag-an')
    pg.evaluate("document.querySelector('#hr-einst').dataset.alt = '1'")
    pg.click('#hr-einst [type="submit"]'); pg.wait_for_selector('#hr-einst:not([data-alt])'); pg.wait_for_selector('#hr-mail')
    try: pg.wait_for_function("document.querySelector('#hrm-test-adresse').value === 'angefangen@example.org'", timeout=5000)
    except Exception: pass   # die Prüfung darunter meldet den Fehler
    offen_ = (pg.input_value('#hrm-test-adresse'), pg.is_checked('#hrm-geburtstag-an'), pg.text_content('#hr-mail-hinweis'))
    pg.click('#hr-mail [type="submit"]'); pg.wait_for_function("!document.querySelector('#hr-mail-hinweis').textContent")
    check('Urlaubseinstellungen gespeichert: Eingaben der E-Mail-Karte bleiben stehen und lassen sich danach speichern (R3A-06)', offen_ == ('angefangen@example.org', True, 'Geändert – bitte speichern, dann senden.')
          and P.call('mitarbeiter_hr')[1]['mail']['einst']['test']['adresse'] == 'angefangen@example.org', (offen_, pg.text_content('#hr-mail-err')))
    assert P.call('hr_mail_save', MB)[0] == 200
    # HRC-01/02/05: Karte unter „Anträge“ (Überzug, „Vertritt selbst“), getrennte Notizen in Liste, Dialog und „Mein Urlaub“
    angaben('rita', jahr=Y, anspruch=5, uebertrag=3, vertretung=ids['viktor']); angaben('viktor', vertretung=ids['rita'])
    V_ANTRAG = VI.call('hr_antrag', {'von': iso(AUG), 'bis': iso(AUG + dt.timedelta(days=4))})[1]['eintrag']['id']
    assert P.call('hr_entscheiden', {'id': V_ANTRAG, 'entscheidung': 'genehmigt'})[0] == 200
    ab_ = dokument('hr-abwesenheiten')   # wie vor dieser Prüfung gestellt: sieben Tage nach dem Verfallstag bei fünf Tagen Anspruch
    ab_['eintraege'].append({'id': 'uikarte', 'person': ids['rita'], 'art': 'U', 'von': iso(AUG + dt.timedelta(days=1)), 'bis': iso(AUG + dt.timedelta(days=9)), 'status': 'beantragt',
                             'notiz': 'Reise-Notiz', 'vertretung': ids['viktor'], 'quelle': 'antrag', 'erfasst': {'t': f'{Y - 1}-02-01T09:00:00Z', 'by': 'Rita Richtig', 'byId': ids['rita']}})
    ab_['rev'] = ab_.get('rev', 0) + 1
    storage_write('hr-abwesenheiten', ab_)
    assert P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': True, 'senden': False})[0] in (200, 409)   # sonst steht der Antrag unter „Jahresplanung“
    pg.goto(B + '/module/hr/#antraege'); pg.wait_for_selector('.hr-antrag[data-id="uikarte"]')
    karte_ = pg.inner_text('.hr-antrag[data-id="uikarte"]')
    check('Anträge: Karte nennt den Überzug mit dem verfallenden Resturlaub und wen der Mitarbeiter dann selbst vertritt (HRC-02, HRC-05)',
          f'2 Tage im Minus ({Y}) – 3 Tage Resturlaub verfallen am 31.03.{Y}' in karte_ and 'Vertritt selbst' in karte_ and 'Viktor Vertreter (' in karte_, karte_)
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_antrag_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.locator('.hr-antrag[data-id="uikarte"]').scroll_into_view_if_needed()
    check('… 390 px ohne waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth') <= 391)
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_antrag_390.png'))
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('.hr-antrag[data-id="uikarte"] [data-genehmigen]'); pg.wait_for_selector('.hr-antrag[data-id="uikarte"]', state='detached')
    aufraeumen(ids['viktor'])
    # HRC-01/08: Dialog mit der internen Notiz; hat inzwischen jemand anderes geändert, wird nichts überschrieben und die Liste neu geladen
    pg.click('#tab-antraege [data-jahr="1"]')
    AENDERN = f'#eintraege-tabelle tr:has-text("Rita Richtig") [data-bearbeiten="uikarte"]'
    pg.wait_for_selector(AENDERN); pg.click(AENDERN); pg.wait_for_selector('#dlg-eintrag[open]')
    leer_ = pg.input_value('#eintrag-notiz')
    e_ = next(x_ for x_ in PZ.call(f'hr_verwaltung&jahr={Y}')[1]['eintraege'] if x_['id'] == 'uikarte')
    eintragen(ids['rita'], 'U', dt.date.fromisoformat(e_['von']), dt.date.fromisoformat(e_['bis']) - dt.timedelta(days=1), id='uikarte', notiz='Intern-Petra')
    pg.fill('#eintrag-notiz', 'Intern-Paul'); pg.click('#eintrag-speichern')
    pg.wait_for_function("document.querySelector('#eintrag-meldung').textContent.includes('von jemand anderem geändert')")
    pg.wait_for_function("document.querySelector('#eintraege-tabelle').innerText.includes('Reise-Notiz · intern: Intern-Petra')")
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_eintrag_409.png'))
    pg.click('#dlg-eintrag [data-schliessen]'); pg.click(AENDERN); pg.wait_for_selector('#dlg-eintrag[open]')
    neu_ = pg.input_value('#eintrag-notiz')
    pg.fill('#eintrag-notiz', 'Intern-Paul'); pg.click('#eintrag-speichern'); pg.wait_for_selector('#dlg-eintrag', state='hidden')
    pg.wait_for_function("document.querySelector('#eintraege-tabelle').innerText.includes('Reise-Notiz · intern: Intern-Paul')")
    check('Abwesenheit ändern: Dialog zeigt nur die interne Notiz, fremde Änderung wird gemeldet statt überschrieben, danach neu geöffnet gespeichert (HRC-01, HRC-08)',
          leer_ == '' and neu_ == 'Intern-Petra', (leer_, neu_))
    ctx.close()
    ctx, pg = anmelden('rita', 'Durchsicht-Zugang-77', '198.51.100.61')
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#mein-liste li'); pg.click('#tab-mein [data-jahr="1"]')
    pg.wait_for_function("document.querySelector('#mein-liste').innerText.includes('Reise-Notiz')")
    check('Mein Urlaub: eigene Notiz steht am Antrag, die der Personalstelle nirgends', 'Intern-' not in pg.content(), pg.inner_text('#mein-liste'))
    pg.screenshot(path=os.path.join(SH, 'hr_durchsicht_mein_1280.png'))
    ctx.close()
    br.close()
assert P.call('hr_planung_abschluss', {'jahr': Y, 'abgeschlossen': False})[0] in (200, 409)
aufraeumen(ids['rita'], ids['viktor'])
angaben('viktor', vertretung=None); angaben('rita', jahr=Y, anspruch=30, uebertrag=0, vertretung=None)
angaben('rita', arbeitstage=[1, 2, 3, 4, 5], arbeitstageAb=f'{Y + 1}-01-01')

check('keine JavaScript-Fehler', not fehler, fehler)

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
