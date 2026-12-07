"""CRM · Angebot an Interessenten und Kontakte der Akquise senden (Inhaber 03.12.2026).

Empfänger ohne Kundenzugang bekommen im Fenster „Angebot senden“ zuoberst das Wochenangebot als Link zur öffentlichen
Angebotsseite (crm_angebot_senden) und Einzelangebote nur per E-Mail, als Liste oder PDF (crm_einzel_*), nie im Portal.

Geprüft: Einzelangebot für einen Kontakt der Akquise und einen Interessenten (Empfänger als Schnappschuss vom Server, ein
mitgeschickter Kunde oder Empfänger wird ignoriert); gespeichert im internen Dokument einzelangebote-intern – das Dokument
einzelangebote, das als Kopie zur Kundenseite geht, enthält weder sie noch ihre Empfänger (ADR-007); keine Freigabe im Portal
(CRM und Eingabebereich), keine Partien; der Eingabebereich ändert es, der Empfänger bleibt aber fest (ein mitgeschickter
Kunde der Stammdaten zählt nicht – auch nach einem Versand bleibt das Angebot intern), senden kann er es nicht (nur das CRM
kennt den Stand des Kontakts); Design eines Einzelangebots lässt die Trennung unberührt, das Dokument einzelangebote schreibt
im Quelltext nur einzel_save; „Kein Interesse heißt kein Angebot“: für einen abgelegten
Kontakt wird nichts angelegt, geändert oder gesendet (422, ansehen bleibt), nach „Wieder aufnehmen“ geht es wieder; Versand an gewählte Adressen des
Kontakts (eigene Anrede, ohne Portal-Link und Benutzerkennung, Fußzeile für persönliche E-Mails, PDF); Link zum Wochenangebot
(ohne Kundenangebote, ohne Abmeldelink; 422, wenn das Wochenangebot nicht öffentlich ist); Stufe „Angebot gesendet“ auch ohne
Vermerk im Verlauf; nur wer den Kontakt gezogen hat oder crm.master legt an, ändert und sendet (ansehen dürfen alle mit dem
Recht); Kontakt im Pool 404; Rechte und Bestätigung wie beim Kunden; die Stammdaten der Verwaltung bleiben unverändert (E-1);
nach der Übernahme ins CRM bleiben die Einzelangebote am Interessenten. Oberfläche: Knopf „Angebot senden“ in der Leiste,
Karte „Angebote“, Fenster mit vorgewähltem Wochenangebot, Versand mit Wechsel der Stufe, Reiter „Angebote“ ohne Freigabe im
Portal, Fortsetzen nach der Bestätigung (neu geladene Seite), Eingabebereich; 1280 und 390 px. Nur synthetische Testdaten; es werden keine echten E-Mails versendet.

Nutzer: vera und tom (CRM bearbeiten, Einzelangebote bearbeiten, Wochenangebot senden mit Zugang „Versand“; vera dazu crm.master –
die Akquise nutzt seit 04.12.2026 nur, wer es hat), mara (dazu crm.master), leo (CRM und Einzelangebote nur ansehen).
"""
import datetime as dt
import json
import os
import sys

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from smtp_test import TestSmtp
from umgebung import REPO, SH, SMTP_PORT, _storage_raw, storage_raw, storage_write, trennstufe, until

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


def post(n0, n=1):   # die n E-Mails seit dem Stand n0, nach Empfänger
    until(lambda: len(smtp.messages) >= n0 + n)
    return {m['to'][0]: m for m in smtp.messages[n0:]}


def inhalt(m):
    return (m.get('text') or '') + (m.get('html') or '')


BIS = (dt.date.today() + dt.timedelta(days=10)).isoformat()
POS = [{'code': '', 'name': 'Rinderhüfte, frisch', 'qty': 20, 'price': 18.9, 'notiz': 'gereift'}, {'code': '', 'name': 'Dry Aged nach Absprache', 'qty': None, 'price': None, 'notiz': ''}]

smtp = TestSmtp(SMTP_PORT)
storage_write('vertreter', {'rev': 1, 'groups': [{'nr': '11', 'name': 'Vera Vertrieb', 'kurz': 'VV', 'telefon': '', 'plz': '', 'ort': '', 'land': ''}]})
storage_write('kunden', {'rev': 3, 'updatedAt': '2026-10-01T08:00:00Z', 'customers': [
    {'id': 'kaaa111111111', 'nr': '900001', 'gruppe': '', 'vertreter': '11', 'vertreter2': '', 'firma': 'Musterfleischerei Nord GmbH', 'ansprechpartner': 'Frau Muster', 'strasse': 'Musterstr. 10',
     'plz': '20095', 'ort': 'Hamburg', 'land': '', 'email': 'einkauf@musterfleischerei.example', 'telefon': '040 1234567', 'notiz': '', 'angebote': ['std'], 'active': True, 'login': None,
     'mailAngebot': True, 'created': '2026-10-01T08:00:00Z', 'changed': '2026-10-01T08:00:00Z'}]})
kunden_vorher = storage_raw('kunden')

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
SENDEN = ['crm.sehen', 'crm.bearbeiten', 'einzelangebote.bearbeiten', 'kunden.sehen', 'wochenangebot.senden', 'versand.zugang']
for u, n, r, p, grant in (('vera', 'Vera Vertrieb', 'viewer', 'Editor-Zugang-77', SENDEN + ['crm.master']), ('tom', 'Tom Tour', 'viewer', 'Bearbeiter-Zugang-1', SENDEN),
                          ('mara', 'Mara Master', 'viewer', 'Merk-Kennwort-31', SENDEN + ['crm.master']), ('leo', 'Leo Leser', 'viewer', 'Leserin-Zugang-1', ['crm.sehen', 'einzelangebote.sehen'])):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, 'grant': grant, 'vertreter': '11' if u == 'vera' else ''})
    assert st == 200, r_
V = Client('198.51.100.11'); V.call('login', {'username': 'vera', 'password': 'Editor-Zugang-77'})
T = Client('198.51.100.12'); T.call('login', {'username': 'tom', 'password': 'Bearbeiter-Zugang-1'})
M = Client('198.51.100.13'); M.call('login', {'username': 'mara', 'password': 'Merk-Kennwort-31'})
L = Client('198.51.100.14'); L.call('login', {'username': 'leo', 'password': 'Leserin-Zugang-1'})

# ── Testdaten: zwei Kontakte der Akquise (Vera), einer im Pool, ein Interessent ──
FIRMA = {'firma': 'Grillhaus Muster GmbH', 'ansprechpartner': 'Karl Koch', 'plz': '20095', 'ort': 'Hamburg'}   # = Schnappschuss am Angebot (ohne Adresse und E-Mail)
MAIL = 'info@grillhaus-muster.example'
st, d = V.call('crm_akquise_save', {**FIRMA, 'email': MAIL, 'strasse': 'Musterstr. 12', 'bereich': 'Gastronomie', 'telefon': '040 5550 100'})
assert st == 200, d
GRILL = d['kontakt']['key']
assert V.call('crm_kunde_save', {'key': GRILL, 'felder': {'kontakte': [{'name': 'Karla Küche', 'funktion': 'Einkauf', 'email': 'kueche@grillhaus-muster.example'},
                                                                       {'name': 'Abe Abgelehnt', 'email': 'abgelehnt@grillhaus-muster.example'}]}})[0] == 200
st, d = V.call('crm_akquise_save', {'firma': 'Landhotel Muster', 'plz': '25335', 'ort': 'Elmshorn', 'email': 'empfang@landhotel-muster.example'})
LAND = d['kontakt']['key']
assert V.call('crm_akquise_save', {'firma': 'Pool-Metzgerei Beispiel', 'plz': '30159', 'ort': 'Hannover', 'email': 'pool@metzgerei.example', 'pool': True})[0] == 200
POOL = next(x['id'] for x in dokument('crm-akquise')['liste'] if x['stand'] == 'pool')
st, d = V.call('crm_interessent_save', {'firma': 'Bistro Beispiel', 'ansprechpartner': 'Frau Beispiel', 'plz': '21335', 'ort': 'Lüneburg', 'email': 'bistro@beispiel.example', 'vertreter': '11'})
assert st == 200, d
BISTRO = d['kunde']['key']

st, d = V.call('crm_start')
check('crm_start: das Wochenangebot ist öffentlich (sein Link lässt sich ohne Kundenzugang öffnen)', st == 200 and d['wochenangebotOeffentlich'] is True and d['rechte']['angebotSenden'] is True)

# ── Einzelangebot für einen Kontakt der Akquise ──
st, d = V.call('crm_einzel_liste&key=' + GRILL)
check('Liste: Kontakt der Akquise ohne Kundenzugang, noch leer', st == 200 and d['ohneZugang'] is True and d['portal'] is False and d['liste'] == [] and d['email'] == MAIL and d['bearbeiten'] is True, d)
check('Liste: Kunde der Verwaltung wie bisher; Kontakt im Pool und unbekannter Schlüssel 404', V.call('crm_einzel_liste&key=kaaa111111111')[1]['ohneZugang'] is False
      and V.call('crm_einzel_liste&key=' + POOL)[0] == 404 and V.call('crm_einzel_liste&key=iunbekannt')[0] == 404)
st, d = V.call('crm_einzel_save', {'key': GRILL, 'kid': 'kaaa111111111', 'empfaenger': {'firma': 'Fremd GmbH', 'email': 'fremd@example.org'}, 'titel': 'Grillsaison', 'gueltigBis': BIS,
                                   'hinweis': 'Lieferung Dienstag', 'positions': POS})
ez = d.get('angebot', {})
check('Angelegt: gehört dem Kontakt, Empfänger als Schnappschuss vom Server (mitgeschickter Kunde und Empfänger ignoriert), Entwurf', st == 200 and ez['kid'] == GRILL
      and ez['empfaenger'] == FIRMA and ez['firma'] == FIRMA['firma'] and ez['hatZugang'] is False and ez['status'] == 'entwurf' and ez['summen']['summe'] == 378.0, ez)
oeff, intern = dokument('einzelangebote'), dokument('einzelangebote-intern')
check('Gespeichert im internen Dokument; das veröffentlichte (Kopie für die Kundenseite) führt nur den Nummernkreis weiter – kein Angebot, keine Firma, keine Adresse', [x['id'] for x in intern['list']] == [ez['id']]
      and oeff['list'] == [] and list(oeff['seq'].values()) == [1] and not any(w in json.dumps(oeff) for w in ('Grillhaus', GRILL)) and MAIL not in json.dumps(intern), oeff)
check('Kollege: ansehen ja, anlegen, ändern, Status und löschen nein (403) – nur wer gezogen hat oder crm.master', T.call('crm_einzel_liste&key=' + GRILL)[0] == 200
      and T.call('crm_einzel_detail&key=' + GRILL + '&id=' + ez['id'])[0] == 200 and T.call('crm_einzel_save', {'key': GRILL, 'positions': POS})[0] == 403
      and T.call('crm_einzel_save', {'key': GRILL, 'id': ez['id'], 'revision': ez['revision'], 'positions': POS})[0] == 403
      and T.call('crm_einzel_status', {'key': GRILL, 'id': ez['id'], 'revision': ez['revision'], 'status': 'zurueckgezogen'})[0] == 403
      and T.call('crm_einzel_loeschen', {'key': GRILL, 'id': ez['id']})[0] == 403)
check('Nur ansehen: Liste ja, anlegen 403', L.call('crm_einzel_liste&key=' + GRILL)[0] == 200 and L.call('crm_einzel_save', {'key': GRILL, 'positions': POS})[0] == 403)
st, d = V.call('crm_einzel_status', {'key': GRILL, 'id': ez['id'], 'revision': ez['revision'], 'status': 'freigegeben'})
st2, d2 = A.call('einzel_status', {'id': ez['id'], 'revision': ez['revision'], 'status': 'freigegeben'})
check('Keine Freigabe im Portal – weder im CRM noch im Eingabebereich (422 mit Grund)', st == 422 and 'nur per E-Mail' in d['error'] and st2 == 422 and 'nur per E-Mail' in d2['error'], (d, d2))
st, _, pdf = V.call('crm_einzel_pdf&key=' + GRILL + '&id=' + ez['id'], raw=True)
check('PDF des Einzelangebots', st == 200 and pdf.startswith('%PDF'))
check('Einzelangebot über den Schlüssel eines anderen Kontakts: 404', V.call('crm_einzel_detail&key=' + LAND + '&id=' + ez['id'])[0] == 404)

# Eingabebereich (Angebot bearbeiten → Einzelangebote): sieht es mit Firma, ändert es und behält den Empfänger
zeile = next((x for x in A.call('einzel_liste')[1]['list'] if x['id'] == ez['id']), {})
check('Eingabebereich: in der Liste mit der Firma des Kontakts', zeile.get('firma') == FIRMA['firma'] and zeile.get('empfaenger') == FIRMA, zeile)
st, d = A.call('einzel_save', {'id': ez['id'], 'revision': ez['revision'], 'kid': GRILL, 'titel': 'Grillsaison 2027', 'gueltigBis': BIS, 'hinweis': 'Lieferung Dienstag', 'positions': POS})
check('Eingabebereich: ändern behält den Empfänger', st == 200 and d['angebot']['titel'] == 'Grillsaison 2027' and d['angebot']['empfaenger'] == FIRMA and d['angebot']['kid'] == GRILL, d)
ez = d.get('angebot', ez)
check('Eingabebereich: neues Einzelangebot nur für Kunden der Stammdaten (Schlüssel eines Kontakts → 422)', A.call('einzel_save', {'kid': GRILL, 'positions': POS})[0] == 422)
st, d = A.call('einzel_save', {'id': ez['id'], 'revision': ez['revision'], 'kid': GRILL, 'positions': [{'code': '10601', 'name': 'Roastbeef, frisch', 'qty': 5, 'price': 23.9, 'partie': {'lot': 'L-1'}}]})
check('Keine Partien (Charge, MHD, Menge) für Empfänger ohne Kundenzugang: 422 mit Grund', st == 422 and 'nur Kunden der Stammdaten' in d['error'], d)
st, d = A.call('angebot_design_setzen', {'angebot': 'e-' + ez['id'], 'design': None})
check('Design eines solchen Einzelangebots speichern (eigene Schreibstelle im Modul Angebot) lässt es im internen Dokument', st == 200 and dokument('einzelangebote')['list'] == []
      and [x['id'] for x in dokument('einzelangebote-intern')['list']] == [ez['id']], (st, d))
# Sicherung der Trennung im Quelltext: „einzelangebote“ schreibt nur einzel_save (ein store_write mit der Liste aus einzel_load
# brächte die internen Einzelangebote in die Kopie der Kundenseite)
stellen = []
for ordner, _, dateien in os.walk(os.path.join(REPO, 'app', 'api')):
    for f in dateien:
        if f.endswith('.php'):
            with open(os.path.join(ordner, f), encoding='utf-8', errors='replace') as fh:   # einzelne Dateien tragen Binärtabellen
                stellen += [f for zeile in fh if "store_write('einzelangebote', $" in zeile]   # Aufrufe, nicht die Kommentare dazu
check('Quelltext: das Dokument einzelangebote schreibt nur einzel_save (eine Stelle in lib/einzelangebote.php)', stellen == ['einzelangebote.php'], stellen)

# ── Einzelangebot per E-Mail an gewählte Adressen des Kontakts ──
check('Senden: fremde Adresse 422, Kollege 403, ohne Bearbeiten-Recht 403', V.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': ['fremd@example.org']})[0] == 422
      and T.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': [MAIL]})[0] == 403 and L.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': [MAIL]})[0] == 403)
n0 = len(smtp.messages)
st, r = V.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': ['KUECHE@grillhaus-muster.example', MAIL, 'abgelehnt@grillhaus-muster.example'], 'note': 'Wie am Telefon besprochen.', 'verlauf': True})
neu = post(n0, 2)
check('Einzelangebot an drei Adressen des Kontakts: je Adresse ein Ergebnis mit Namen vom Server, eine abgewiesen', st == 200 and [(x['email'], x['name'], x['ok']) for x in r.get('ergebnisse', [])]
      == [('kueche@grillhaus-muster.example', 'Karla Küche', True), (MAIL, 'Karl Koch', True), ('abgelehnt@grillhaus-muster.example', 'Abe Abgelehnt', False)], (st, r))
mk = neu.get('kueche@grillhaus-muster.example', {})
check('E-Mail: eigene Anrede, Positionen, Nachricht – ohne Portal-Link und Benutzerkennung, Fußzeile der persönlichen E-Mail', set(neu) == {'kueche@grillhaus-muster.example', MAIL}
      and 'Guten Tag Karla Küche,' in mk.get('text', '') and 'Guten Tag Karl Koch,' in neu[MAIL]['text'] and ez['nr'] in mk.get('subject', '') and '18,90 €/kg' in inhalt(mk)
      and 'Wie am Telefon besprochen.' in inhalt(mk) and 'persönlich gesendet' in mk['text'] and 'persönlich gesendet' in mk['html']
      and not any(w in inhalt(mk) for w in ('Angebotsportal', 'Benutzerkennung', 'angebot=e-', 'abmelden')), (list(neu), mk.get('text')))
akt = [a for a in dokument('crm-aktivitaeten')['liste'] if a['key'] == GRILL]
check('Verlauf: als E-Mail vermerkt, nicht zugestellte Adresse genannt; der Kontakt kommt mit der Stufe „Angebot“ zurück', len(akt) == 1 and akt[0]['art'] == 'E-Mail'
      and akt[0]['notiz'].startswith(f'Einzelangebot {ez["nr"]} gesendet an Karla Küche (kueche@grillhaus-muster.example), Karl Koch (info@grillhaus-muster.example) · nicht zugestellt an Abe Abgelehnt')
      and r['aktivitaet']['id'] == akt[0]['id'] and r['kunde']['art'] == 'akquise' and r['kunde']['akquise']['stufe'] == 'angebot', (akt, r.get('kunde')))
check('Am Angebot je Adresse vermerkt; Versandprotokoll mit dem Schlüssel des Kontakts; Stammdaten der Verwaltung unverändert (E-1)', [g['ok'] for g in r['angebot']['gesendet']] == [True, True, False]
      and sum(1 for x in dokument('mailversand') if x['typ'] == 'einzelangebot' and x['kid'] == GRILL) == 3 and storage_raw('kunden') == kunden_vorher, r['angebot'].get('gesendet'))
n0 = len(smtp.messages)
st, r = M.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': [MAIL], 'format': 'pdf'})
m = post(n0).get(MAIL, {})
check('Master sendet für den Kollegen, als PDF im Anhang; ohne „verlauf“ kein Eintrag im Verlauf', st == 200 and 'aktivitaet' not in r and r['kunde']['akquise']['stufe'] == 'angebot'
      and m and any(a.get_content_type() == 'application/pdf' for a in m['msg'].iter_attachments()) and len([a for a in dokument('crm-aktivitaeten')['liste'] if a['key'] == GRILL]) == 1, (st, r))
check('Alle Adressen abgewiesen → 502', V.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': ['abgelehnt@grillhaus-muster.example']})[0] == 502)
ez = V.call('crm_einzel_detail&key=' + GRILL + '&id=' + ez['id'])[1]['angebot']
st, d = A.call('einzel_save', {'id': ez['id'], 'revision': ez['revision'], 'kid': 'kaaa111111111', 'titel': 'Grillsaison 2027', 'gueltigBis': BIS, 'hinweis': 'Lieferung Dienstag', 'positions': POS})
check('Eingabebereich: der Empfänger bleibt fest – ein mitgeschickter Kunde der Stammdaten zählt nicht, das Angebot (mit den Versandadressen) bleibt intern', st == 200
      and d['angebot']['kid'] == GRILL and d['angebot']['empfaenger'] == FIRMA and len(d['angebot']['gesendet']) == 5 and dokument('einzelangebote')['list'] == []
      and 'grillhaus-muster' not in storage_raw('einzelangebote') and [x['id'] for x in V.call('crm_einzel_liste&key=' + GRILL)[1]['liste']] == [ez['id']], d)
ez = d.get('angebot', ez)
n0 = len(smtp.messages)
st, r = A.call('einzel_senden', {'id': ez['id']})
check('Eingabebereich: sendet solche Einzelangebote nicht (422 mit Verweis auf das CRM), keine E-Mail', st == 422 and 'im CRM' in r['error'] and len(smtp.messages) == n0, (st, r))

# ── Kein Interesse heißt kein Angebot (Inhaber 03.12.2026) ──
assert V.call('crm_akquise_stand', {'id': GRILL, 'stand': 'kein', 'grund': 'fester Lieferant'})[0] == 200
st, d = V.call('crm_einzel_liste&key=' + GRILL)
check('Abgelegter Kontakt: Einzelangebote nur zum Ansehen (Liste, Einzelangebot, PDF)', st == 200 and d['bearbeiten'] is False and [x['id'] for x in d['liste']] == [ez['id']]
      and V.call('crm_einzel_detail&key=' + GRILL + '&id=' + ez['id'])[0] == 200 and V.call('crm_einzel_pdf&key=' + GRILL + '&id=' + ez['id'], raw=True)[0] == 200, d)
n0 = len(smtp.messages)
antworten = [V.call('crm_angebot_senden', {'key': GRILL, 'an': [MAIL]}), V.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': [MAIL]}),
             M.call('crm_einzel_senden', {'key': GRILL, 'id': ez['id'], 'an': [MAIL], 'format': 'pdf'}), V.call('crm_einzel_save', {'key': GRILL, 'titel': 'Neu', 'positions': POS}),
             V.call('crm_einzel_save', {'key': GRILL, 'id': ez['id'], 'revision': ez['revision'], 'titel': 'Geändert', 'positions': POS}),
             V.call('crm_einzel_status', {'key': GRILL, 'id': ez['id'], 'revision': ez['revision'], 'status': 'zurueckgezogen'}), V.call('crm_einzel_loeschen', {'key': GRILL, 'id': ez['id']})]
check('Abgelegter Kontakt: kein Wochenangebot, kein Einzelangebot (auch nicht vom Master), nichts anlegen, ändern, zurückziehen, löschen – 422 mit Grund, keine E-Mail',
      all(a[0] == 422 and 'Kein Interesse' in a[1].get('error', '') for a in antworten) and len(smtp.messages) == n0, [a[0] for a in antworten])
assert V.call('crm_akquise_stand', {'id': GRILL, 'stand': 'offen'})[0] == 200
n0 = len(smtp.messages)
st, r = V.call('crm_angebot_senden', {'key': GRILL, 'an': [MAIL]})
check('Wieder aufgenommen: Angebot geht wieder', st == 200 and MAIL in post(n0) and V.call('crm_einzel_liste&key=' + GRILL)[1]['bearbeiten'] is True, (st, r))

# ── Link zum öffentlichen Wochenangebot ──
check('Wochenangebot: fremde Adresse 422, Kollege 403, ohne Recht „Wochenangebot senden“ 403, Kontakt im Pool 404', V.call('crm_angebot_senden', {'key': LAND, 'an': ['fremd@example.org']})[0] == 422
      and T.call('crm_angebot_senden', {'key': LAND, 'an': ['empfang@landhotel-muster.example']})[0] == 403 and L.call('crm_angebot_senden', {'key': LAND, 'an': ['empfang@landhotel-muster.example']})[0] == 403
      and V.call('crm_angebot_senden', {'key': POOL, 'an': ['pool@metzgerei.example']})[0] == 404)
check('Vor dem Versand: Stufe „neu“', next(x for x in V.call('crm_akquise')[1]['kontakte'] if x['key'] == LAND)['akquise']['stufe'] == 'neu')
n0 = len(smtp.messages)
st, r = V.call('crm_angebot_senden', {'key': LAND, 'an': ['empfang@landhotel-muster.example'], 'note': 'Schauen Sie gern hinein.'})
m = post(n0).get('empfang@landhotel-muster.example', {})
check('Wochenangebot an den Kontakt: Link zur öffentlichen Angebotsseite, Nachricht, Fußzeile der persönlichen E-Mail', st == 200
      and r['ergebnisse'] == [{'email': 'empfang@landhotel-muster.example', 'name': '', 'ok': True, 'error': ''}] and 'Wochenangebot' in m.get('subject', '')
      and f'Wochenangebot:\n{B}/\n' in m.get('text', '') and 'Schauen Sie gern hinein.' in m['text'] and 'persönlich gesendet' in m['text'], (st, r, m.get('text')))
check('… ohne Benutzerkennung, ohne Kundenangebot im Link, ohne Abmeldelink', m and m['msg']['List-Unsubscribe'] is None
      and not any(w in inhalt(m).lower() for w in ('benutzerkennung', 'angebot=', 'abmelden', 'passwort')), m.get('text'))
zeile = next(x for x in dokument('crm-akquise')['liste'] if x['id'] == LAND)
check('Ohne Vermerk im Verlauf: trotzdem Stufe „Angebot gesendet“ (am Kontakt vermerkt), kein Eintrag im Verlauf', 'aktivitaet' not in r and r['kunde']['akquise']['stufe'] == 'angebot'
      and zeile.get('angebot') and not [a for a in dokument('crm-aktivitaeten')['liste'] if a['key'] == LAND]
      and next(x for x in V.call('crm_akquise')[1]['kontakte'] if x['key'] == LAND)['akquise']['stufe'] == 'angebot', (r, zeile))
n0 = len(smtp.messages)
st, r = T.call('crm_angebot_senden', {'key': BISTRO, 'an': ['bistro@beispiel.example'], 'verlauf': True})
m = post(n0).get('bistro@beispiel.example', {})
check('Interessent (kein Kontakt der Akquise): jeder mit den Rechten sendet; im Verlauf „Link zum Wochenangebot“', st == 200 and 'Guten Tag Frau Beispiel,' in m.get('text', '')
      and r['aktivitaet']['notiz'] == 'Link zum Wochenangebot gesendet an Frau Beispiel (bistro@beispiel.example)' and r['kunde']['art'] == 'interessent', (st, r))
st, d = T.call('crm_einzel_save', {'key': BISTRO, 'titel': 'Für das Bistro', 'positions': POS})
check('Interessent: Einzelangebot mit Empfänger, keine Freigabe im Portal', st == 200 and d['angebot']['empfaenger'] == {'firma': 'Bistro Beispiel', 'ansprechpartner': 'Frau Beispiel', 'plz': '21335', 'ort': 'Lüneburg'}
      and T.call('crm_einzel_status', {'key': BISTRO, 'id': d['angebot']['id'], 'revision': d['angebot']['revision'], 'status': 'freigegeben'})[0] == 422, d)
check('Versand an Empfänger ohne Kundenzugang ändert die Stammdaten der Verwaltung nicht (E-1)', storage_raw('kunden') == kunden_vorher)
check('Nach allem Versand: das veröffentlichte Dokument kennt weder die Angebote noch Adressen der Empfänger', dokument('einzelangebote')['list'] == []
      and not any(w in storage_raw('einzelangebote') for w in ('grillhaus-muster', 'beispiel.example', 'Bistro')) and len(dokument('einzelangebote-intern')['list']) == 2)
aussen = os.environ['UDATA']   # gemeinsamer Ordner: mit getrennten Daten (WA_TEST_TRENNUNG=1) alles, was die Kundenseite sieht
check('Gemeinsamer Ordner der Kundenseite: Kopie ohne Empfänger; mit getrennten Daten liegt das interne Dokument dort nicht',
      not any(w in (_storage_raw(aussen, 'einzelangebote') or '') for w in ('grillhaus-muster', 'beispiel.example', 'Bistro', GRILL, BISTRO))
      and (trennstufe() == 0 or _storage_raw(aussen, 'einzelangebote-intern') is None), trennstufe())

# Wochenangebot nicht öffentlich: sein Link lässt sich ohne Kundenzugang nicht öffnen
offs = A.call('offers')[1]
assert A.call('offers_save', {'rev': offs['rev'], 'offers': offs['offers'], 'stdPublic': False})[0] == 200
n0 = len(smtp.messages)
st, r = V.call('crm_angebot_senden', {'key': LAND, 'an': ['empfang@landhotel-muster.example']})
check('Wochenangebot nicht öffentlich: 422 mit Grund, keine E-Mail; crm_start meldet es', st == 422 and 'nicht öffentlich' in r['error'] and len(smtp.messages) == n0
      and V.call('crm_start')[1]['wochenangebotOeffentlich'] is False, (st, r))
offs = A.call('offers')[1]
assert A.call('offers_save', {'rev': offs['rev'], 'offers': offs['offers'], 'stdPublic': True})[0] == 200

# ── Übernahme ins CRM: die Einzelangebote bleiben am Interessenten (gleicher Schlüssel) ──
st, d = V.call('crm_akquise_uebernehmen', {'id': LAND})
st2, d2 = V.call('crm_einzel_save', {'key': LAND, 'titel': 'Nach der Übernahme', 'positions': POS})
check('Nach der Übernahme: Interessent ohne Kundenzugang – Einzelangebot anlegen und Wochenangebot senden wie zuvor', st == 200 and d['kunde']['art'] == 'interessent' and st2 == 200
      and d2['angebot']['empfaenger']['firma'] == 'Landhotel Muster' and V.call('crm_einzel_liste&key=' + LAND)[1]['ohneZugang'] is True
      and T.call('crm_angebot_senden', {'key': LAND, 'an': ['empfang@landhotel-muster.example']})[0] == 200, (d, d2))

# ── Oberfläche ──
with sync_playwright() as p:
    br = p.chromium.launch()

    def anmelden(user, pw, ip, breite=1280):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        return ctx, pg

    def text(pg, sel):
        return ' '.join(pg.locator(sel).first.inner_text().split())
    def inhalt(pg, sel):   # Text auch, wenn er gerade nicht zu sehen ist (Kennzahlen der Akquise: beim Öffnen zugeklappt)
        return ' '.join(pg.locator(sel).first.text_content().split())

    def breit(pg, sel):
        return pg.evaluate(f"(() => {{ const e = document.querySelector('{sel}'); return e.scrollWidth <= e.clientWidth + 1; }})()")

    # Ein neuer Kontakt: Stufe „Neu gezogen“, mit einem Einzelangebot
    st, d = V.call('crm_akquise_save', {'firma': 'Weinstube Muster', 'ansprechpartner': 'Frau Wein', 'plz': '55116', 'ort': 'Mainz', 'email': 'post@weinstube-muster.example', 'bereich': 'Gastronomie'})
    WEIN = d['kontakt']['key']
    st, d = V.call('crm_einzel_save', {'key': WEIN, 'titel': 'Zur Eröffnung', 'gueltigBis': BIS, 'positions': POS})
    ezw = d['angebot']
    st, d = V.call('crm_akquise_save', {'firma': 'Abgelegt Muster', 'plz': '10115', 'ort': 'Berlin', 'email': 'post@abgelegt-muster.example'})
    ABG = d['kontakt']['key']
    assert V.call('crm_einzel_save', {'key': ABG, 'titel': 'Vor der Absage', 'gueltigBis': BIS, 'positions': POS})[0] == 200
    assert V.call('crm_akquise_stand', {'id': ABG, 'stand': 'kein', 'grund': 'kein Bedarf'})[0] == 200

    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11')
    pg.goto(B + '/module/crm/#akquise'); pg.wait_for_selector('#akq-tabelle')
    pg.click(f'#akq-tabelle [data-oeffnen="{WEIN}"]'); pg.wait_for_selector(f'#ku-angebote [data-senden="e:{ezw["id"]}"]')
    karte = text(pg, '#ku-angebote')
    check('Kontakt im Pop-up: Knopf „Angebot senden“ in der Leiste; Karte „Angebote“ mit dem Wochenangebot zuoberst und dem Einzelangebot', pg.locator('#akq-leiste [data-senden="link"]').count() == 1
          and karte.index('Wochenangebot') < karte.index(ezw['nr']) and 'Link zur öffentlichen Angebotsseite' in karte and pg.locator('#ku-angebote [data-senden]').count() == 2, karte)
    check('Leiste: Stand „Gezogen“ (Schritt 1)', text(pg, '#akq-leiste [aria-current="step"]').startswith('1 Gezogen'), text(pg, '#akq-leiste'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_kontakt_1280.png'))
    pg.click('#akq-leiste [data-senden="link"]'); pg.wait_for_selector('#dlg-senden[open]')
    wahl = pg.eval_on_selector_all('#senden-angebote input', 'x => x.map((i) => [i.value, i.checked])')
    check('Fenster „Angebot senden“: Angebot wählbar, das Wochenangebot steht oben und ist vorgewählt; Adresse des Kontakts vorgewählt', wahl == [['link', True], ['e:' + ezw['id'], False]]
          and 'Link zur öffentlichen Angebotsseite' in text(pg, '#senden-angebote') and pg.eval_on_selector_all('#senden-an input', 'x => x.map((i) => [i.value, i.checked])') == [['post@weinstube-muster.example', True]]
          and pg.is_hidden('#senden-format'), (wahl, text(pg, '#senden-an')))
    pg.fill('#senden-note', 'Unser Angebot dieser Woche.')
    check('… Form „PDF im Anhang“ vorgewählt (Inhaber 04.12.2026); hier als Link gesendet', pg.is_checked('#senden-format-w input[value="pdf"]'))
    pg.check('#senden-format-w input[value="link"]')
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_senden_1280.png'))
    n0 = len(smtp.messages)
    pg.click('#senden-knopf'); pg.wait_for_function("document.querySelector('#crm-toast').textContent === 'Angebotslink an Frau Wein gesendet.'")
    pg.wait_for_function("!document.querySelector('#dlg-senden').open && document.querySelector('#akq-leiste [aria-current=\"step\"]').textContent.includes('Angebot gesendet')")
    pg.wait_for_function("document.querySelector('#kunde-inhalt').textContent.includes('Link zum Wochenangebot gesendet an Frau Wein')")   # Verlauf lädt nach
    m = post(n0).get('post@weinstube-muster.example', {})
    check('Gesendet (Meldung oben abgewartet): E-Mail mit Anrede und Link, Leiste auf „Angebot gesendet“, Notiz im Verlauf', 'Guten Tag Frau Wein,' in m.get('text', '') and f'{B}/\n' in m['text'] and 'Unser Angebot dieser Woche.' in m['text']
          and 'Link zum Wochenangebot gesendet an Frau Wein' in text(pg, '#kunde-inhalt'), m.get('text'))
    # Reiter „Angebote“: Einzelangebot ohne Freigabe im Portal
    pg.click('#dlg-kunde [data-ku-tab="angebote"]'); pg.wait_for_selector(f'[data-ez-oeffnen="{ezw["id"]}"]')
    check('Reiter „Angebote“: Hinweis „ohne Kundenzugang … per E-Mail“', 'ohne Kundenzugang geht es per E-Mail' in text(pg, '.crm-ez-kopf'), text(pg, '.crm-ez-kopf'))
    pg.click(f'[data-ez-oeffnen="{ezw["id"]}"]'); pg.wait_for_selector('.crm-ez-knoepfe')
    check('Einzelangebot des Kontakts: speichern, PDF und „Per E-Mail senden“ – kein „Im Portal freigeben“', pg.locator('.crm-ez-knoepfe [data-ez-status]').count() == 0
          and pg.locator('.crm-ez-knoepfe [data-ez="mail"]:not([disabled])').count() == 1 and pg.locator('.crm-ez-knoepfe [data-ez-pdf]').count() == 1
          and 'erscheint in der E-Mail und im PDF' == pg.get_attribute('[data-k="hinweis"]', 'placeholder'), text(pg, '.crm-ez-knoepfe'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_einzel_1280.png'))
    pg.click('.crm-ez-knoepfe [data-ez="mail"]'); pg.wait_for_selector('#dlg-senden[open]')
    check('„Per E-Mail senden“ im Reiter: das Einzelangebot ist gewählt, Form (Liste oder PDF) wählbar', pg.is_checked(f'#senden-angebote input[value="e:{ezw["id"]}"]') and pg.is_visible('#senden-format'))
    pg.keyboard.press('Escape'); pg.wait_for_function("!document.querySelector('#dlg-senden').open")
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
    pg.wait_for_function("(k) => document.querySelector(`#akq-tabelle tr:has([data-oeffnen=\"${k}\"])`).textContent.includes('Angebot gesendet')", arg=WEIN)
    gesendet_n = sum(1 for x in V.call('crm_akquise')[1]['kontakte'] if x['akquise']['stand'] == 'offen' and x['akquise']['stufe'] == 'angebot')
    check('Liste der Akquise: Stand „Angebot gesendet“, die Kennzahl „Angebot gesendet“ zählt den Kontakt mit', gesendet_n >= 1
          and inhalt(pg, '.crm-akq-kpis .crm-wert:has-text("Angebot gesendet") b') == str(gesendet_n), inhalt(pg, '.crm-akq-kpis'))
    # Kein Interesse heißt kein Angebot: abgelegter Kontakt ohne „Senden“, sein Einzelangebot nur zum Ansehen
    pg.click('[data-akq-ansicht="kein"]'); pg.click(f'#akq-tabelle [data-oeffnen="{ABG}"]'); pg.wait_for_selector('#ku-angebote:has-text("Einzelangebot")')
    check('Abgelegter Kontakt: kein „Angebot senden“ in der Leiste, Karte „Angebote“ ohne „Senden“', pg.locator('#dlg-kunde [data-senden]').count() == 0
          and 'Einzelangebot' in text(pg, '#ku-angebote') and 'Wochenangebot' not in text(pg, '#ku-angebote'), text(pg, '#ku-angebote'))
    pg.click('#dlg-kunde [data-ku-tab="angebote"]'); pg.wait_for_selector('.crm-ez-zeile')
    check('… Reiter „Angebote“: ansehen, aber kein „Neues Einzelangebot“', pg.locator('.crm-ez-zeile').count() == 1 and pg.locator('[data-ez="neu"]').count() == 0)
    pg.click('.crm-ez-zeile'); pg.wait_for_selector('.crm-ez-knoepfe')
    check('… Einzelangebot ohne Speichern, Senden und Löschen (PDF bleibt)', pg.locator('.crm-ez-knoepfe button').count() == 0 and pg.locator('.crm-ez-knoepfe [data-ez-pdf]').count() == 1, text(pg, '.crm-ez-knoepfe'))
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
    # Interessent in der Kundenliste: Karte und Reiter „Angebote“
    pg.click('#crm-tabs [data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.click(f'#k-tabelle button[data-oeffnen="{BISTRO}"]'); pg.wait_for_selector('#ku-angebote [data-senden="link"]')
    check('Interessent: Karte „Angebote“ mit dem Wochenangebot, Reiter „Angebote“ vorhanden', 'Link zur öffentlichen Angebotsseite' in text(pg, '#ku-angebote')
          and pg.locator('#dlg-kunde [data-ku-tab="angebote"]').count() >= 1, text(pg, '#ku-angebote'))
    ctx.close()

    # Kollege: der Kontakt gehört Vera – keine Knöpfe zum Senden nötig, der Server lehnt ab (oben geprüft). Nur ansehen: keine Karte ohne Recht
    ctx, pg = anmelden('leo', 'Leserin-Zugang-1', '198.51.100.14')
    pg.goto(B + '/module/crm/#kunden'); pg.wait_for_selector('#k-tabelle')
    pg.click(f'#k-tabelle button[data-oeffnen="{BISTRO}"]'); pg.wait_for_selector('#ku-angebote')
    check('Nur ansehen: Karte „Angebote“ ohne Wochenangebot und ohne „Senden“', pg.locator('#ku-angebote [data-senden]').count() == 0, text(pg, '#ku-angebote'))
    ctx.close()

    # Eingabebereich: Einzelangebot eines Kontakts – Firma im Feld „Kunde“, Hinweis, keine Freigabe im Portal
    ctx, pg = anmelden('admin', PW, '198.51.100.2')
    pg.click('#vt-einzel'); pg.wait_for_selector(f'#view-einzel tr[data-ez="{ezw["id"]}"]')
    check('Eingabebereich: Liste zeigt die Firma des Kontakts', 'Weinstube Muster' in text(pg, f'#view-einzel tr[data-ez="{ezw["id"]}"]'))
    pg.click(f'#view-einzel tr[data-ez="{ezw["id"]}"]'); pg.wait_for_selector('#ez-kunde')
    check('Eingabebereich: Feld „Kunde“ mit der Firma, Hinweis „Versand nur im CRM“, kein „Im Portal freigeben“, kein „Per E-Mail senden“', pg.input_value('#ez-kunde').startswith('Weinstube Muster')
          and 'Versand per E-Mail nur im CRM' in text(pg, '.ez-kinfo') and pg.locator('#ez-freigeben').count() == 0 and pg.locator('#ez-mail').count() == 0 and pg.is_disabled('#ez-kunde')
          and 'weinstube-muster.example' not in text(pg, '.ez-kinfo'), text(pg, '.ez-kinfo'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_eingabe_1280.png'))
    ctx.close()

    # Handy (390 px)
    ctx, pg = anmelden('vera', 'Editor-Zugang-77', '198.51.100.11', breite=390)
    pg.goto(B + '/module/crm/#akquise'); pg.wait_for_selector('#akq-tabelle')
    pg.click(f'#akq-tabelle [data-oeffnen="{WEIN}"]'); pg.wait_for_selector(f'#ku-angebote [data-senden="e:{ezw["id"]}"]')
    check('390 px: Kontakt mit Leiste und Karte „Angebote“ ohne seitliches Scrollen', breit(pg, '#dlg-kunde') and breit(pg, '#kunde-inhalt'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_kontakt_390.png'))
    pg.click('#akq-leiste [data-senden="link"]'); pg.wait_for_selector('#dlg-senden[open]')
    check('390 px: Fenster „Angebot senden“ ohne seitliches Scrollen, Wochenangebot vorgewählt', breit(pg, '#dlg-senden') and pg.is_checked('#senden-angebote input[value="link"]'))
    pg.screenshot(path=os.path.join(SH, 'crm_akquise_angebot_senden_390.png'))
    # Zurück von der Bestätigung bei Keycloak: die Seite lädt neu und öffnet Kontakt und Fenster mit den gemerkten Angaben wieder
    pg.evaluate("(w) => sessionStorage.setItem('crm.angebot.senden', JSON.stringify(w))",
                {'key': WEIN, 'wahl': 'e:' + ezw['id'], 'an': ['post@weinstube-muster.example'], 'note': 'Nach der Bestätigung.', 'verlauf': True, 'format': 'pdf'})
    pg.reload(); pg.wait_for_selector('#dlg-senden[open]')
    check('Nach der Bestätigung (neu geladene Seite): Kontakt der Akquise und Fenster wieder offen, Angaben wie zuvor', text(pg, '#kunde-titel') == 'Weinstube Muster'
          and pg.is_checked(f'#senden-angebote input[value="e:{ezw["id"]}"]') and pg.input_value('#senden-note') == 'Nach der Bestätigung.'
          and pg.is_checked('#senden-format input[value="pdf"]') and pg.evaluate("sessionStorage.getItem('crm.angebot.senden')") is None)
    ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
