"""CRM · Vertrieb (Modul crm, Oberfläche crm.intern unter /module/crm/).

Geprüft: Freigabe (produktiv seit 23.10.2026: jeder Mitarbeiter mit CRM-Recht, keine Testfreigabe), Rechte crm.sehen / crm.bearbeiten /
crm.exportieren serverseitig (GR-103) inkl. ohne Anmeldung, ohne CSRF, falsche Methode; Kunden kommen aus den
Kundenstammdaten der Verwaltung (nur lesend, E-1: das CRM schreibt das Dokument „kunden“ nie, keine Zugangsdaten in der
Antwort); Kundenblatt (Ansprechpartner mit zweiter Telefonnummer, nur mitgeschickte Felder, gleichzeitiges Bearbeiten verschiedener Felder, Prüfungen und Grenzen;
Gesprächsnotiz nach 409: eigener Text bleibt im Feld, fremde Fassung im Hinweis);
Aktivitäten (Letzter Kontakt, nächster Schritt, Bestellung → letzter Auftrag, Schnappschuss von Firma/Kundennummer nach
GR-106); Interessenten; CSV-Export (Recht, BOM, keine Formeln); Protokoll ohne Kontaktdaten und Notizen; Oberfläche
(Cockpit, Kunden, Kundenblatt, Wiedervorlagen, Karte, Auswertung, hell/dunkel; Desktop und 390 px).
Status statt Phase (Inhaber 01.12.2026): Aktiv/Interessent/Inaktiv, ohne Eintrag nach dem Aktiv-Stand der Verwaltung (folgt ihm,
bis er im CRM gesetzt ist), „Aktiv in der Wiedervorlage“ folgt dem Status, Phase und Reiter „Pipeline“ entfallen; Filter Status,
Vertreter und Vertreter 2 getrennt; Vertreter 2 direkt in der Liste (Kunden: Recht kunden.bearbeiten, über die Schnittstelle der
Verwaltung; Interessenten: crm.bearbeiten); „Wann“ (Rhythmus der Wiedervorlage) statt „Nächster Schritt“ in der Liste; Segment,
Wann und Wann 2 auch im Kunden-Dialog der Verwaltung (gespeichert im CRM, Rechte crm.sehen/crm.bearbeiten, Prüfung vor dem Speichern).
Reiter „MHD-Ware“ (Recht crm.mhd_ware): MHD-Liste des Bestands ohne Preise (Reihenfolge, Stufen), Käufer aus den Umsatzdaten
(Zeitraum 3/6/12 Monate, Liefertage, Gutschrift, ohne Berechnung zählt nicht, Kunde ohne Stammsatz, keine Beträge), Suche nach
anderem Artikel, Wiedervorlage (Recht bearbeiten und MHD-Ware, Text vom Server, Notiz im Verlauf, nicht doppelt, eigener Schritt
nie gekürzt, frühere Wiedervorlage bleibt, vorgezogene im Protokoll, Grenzen), Rechte; Oberfläche mit Farben, Zeitraum, Vertreter, „kauft regelmäßig“, Auswahl, Kundenblatt, 1280/390 px.
Cockpit (crm_cockpit) und Übersicht im Kunden-Pop-up (crm_kunde_umsatz): Mein Cockpit (Vertreter am Mitarbeiter, Vertreter 2 zählt),
Master-Cockpit (crm.master: Vergleich, Ansicht je Vertreter, ohne Vertreter, Umsatz ohne Stammsatz), Summen gegen die Testzeilen,
Signale (Bestellpause = Regel der Umsatzstatistik, kauft weniger, Artikel weg, neu), Rechte € und kg einzeln (nichts davon in der
Antwort), nie EK/DB/Spanne; Oberfläche (Umschalter, Vertreter-Auswahl, Pop-up-Reiter, Kundenliste „Meine Kunden · Alle · Mit
Signal“, Handy-Karten, dunkel). Verkäufer-Cockpit seit 04.12.2026 (Inhaber): „Heute dran“ oben offen, darunter „Heute schon Kontakt“
(crm_start.heuteKontakt: Aktivität seit Mitternacht Berlin, Notiz zählt nicht, neueste zuerst, sofort nach dem Eintragen), keine Karte
„Signale“ (MHD-Ware rechts oben), Top-Kunden zugeklappt; Reiter „Wiedervorlagen“ ausgeblendet (#wiedervorlagen → Cockpit);
Kundenliste bleibt nach dem Pop-up an derselben Stelle (Tabelle scrollt am Desktop, Seite bei 390 px). Einzelangebot beim Kunden (crm_einzel_*): Rechte (einzelangebote.sehen/bearbeiten und crm.sehen),
Kunde aus dem Pop-up, fremde Angebote 404, gleiche Prüfungen und Protokoll wie im Eingabebereich, Freigabe, PDF, Löschen, Bestätigung
beim Versand; Oberfläche (Reiter „Angebote“, Artikelsuche, Summe, Speichern, Freigabe, Warnung beim Schließen, 1280/390 px).
Nur synthetische Testdaten.

Testdaten: Vertreter 11 Vera Vertrieb, 12 Tom Tour; Kundengruppe 5 Fleischereien Nord oh. Kondi. Kunden 900001 Musterfleischerei Nord
(Hamburg, Kundenzugang, Angebot std), 900002 Beispiel Catering (Kiel, Vertreter 12 und 11), 900003 Probe Markt Ost (Dresden,
PLZ ohne führende 0), 900004 Alpen Feinkost (Österreich, kein Kartenpunkt), 900005 Ruhender Handel (inaktiv), 900006 Test-Gastro
Süd (ohne Vertreter). Nutzer: verena (sehen), bert (bearbeiten), xena (bearbeiten und exportieren), otto (ohne Recht), nora
(sehen); für die MHD-Ware mia (sehen und MHD-Ware) und max (bearbeiten und MHD-Ware). MHD-Ware: Bestand relativ zu heute
(700001 abgelaufen, 700002 in 3 Tagen, 700003 in 10 Tagen, 700004 in 30 Tagen = nicht in der Liste) und Umsatzzeilen ROH
relativ zu heute (Käufe vor 10/40/70/120/200 Tagen für 3/6/12 Monate, Gutschrift, ohne Berechnung, Kunde 999999 ohne Stammsatz).
Cockpit: Umsatzzeilen über zwei Jahre bis zum Stand (heute − 2), wöchentlich: 900001 kauft 40100 seit 70 Tagen nicht mehr, 900002
seit 35 Tagen nichts (Bestellpause), 900003 kauft −50 % zum Vorjahr, 900006 neu (vor 20 Tagen), 999999 ohne Stammsatz, Leergut;
EK-Werte als Erkennungszahl (777777/888888). Nutzer vv (Vertreter 11), gf (Master), vk (nur kg), vn (ohne € und kg).
"""
import datetime as dt
import json
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

from auth_helpers import expire_session
from kunden_hilfe import Client, B
from umgebung import SH, storage_raw, storage_sqlite, storage_write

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


HEUTE = dt.date.today().isoformat()

# ── Testdaten: Vertreter, Kundengruppe, Kunden (Stammdaten der Verwaltung) ──
storage_write('vertreter', {'rev': 1, 'groups': [{'nr': '11', 'name': 'Vera Vertrieb', 'kurz': 'VV', 'telefon': '', 'plz': '', 'ort': '', 'land': ''},
                                                 {'nr': '12', 'name': 'Tom Tour', 'kurz': 'TT', 'telefon': '', 'plz': '', 'ort': '', 'land': ''}]})
storage_write('kundengruppen', {'rev': 1, 'groups': [{'nr': '5', 'name': 'Fleischereien Nord oh. Kondi.', 'klasse': '', 'kategorie': ''},
                                                     {'nr': '201', 'name': 'Mitarbeiter', 'klasse': '', 'kategorie': ''},
                                                     {'nr': '98', 'name': 'REWE Direktanlieferung', 'klasse': '', 'kategorie': ''}]})   # Kundengruppe: nur in der Suche, nicht in der Zeile


def kunde(i, nr, firma, plz, ort, land='', aktiv=True, vt='11', vt2='', angebote=None, **extra):
    return {'id': i, 'nr': nr, 'gruppe': '5', 'vertreter': vt, 'vertreter2': vt2, 'firma': firma, 'ansprechpartner': extra.get('ap', ''),
            'strasse': extra.get('strasse', 'Musterweg 1'), 'plz': plz, 'ort': ort, 'land': land, 'email': extra.get('email', ''), 'telefon': extra.get('tel', ''), 'notiz': '',
            'angebote': angebote or [], 'active': aktiv, 'login': extra.get('login'), 'mailAngebot': True, 'created': '2026-10-01T08:00:00Z', 'changed': '2026-10-01T08:00:00Z'}


KUNDEN = {'rev': 3, 'updatedAt': '2026-10-01T08:00:00Z', 'customers': [
    kunde('kaaa111111111', '900001', 'Musterfleischerei Nord GmbH', '20095', 'Hamburg', ap='Frau Beispiel, Herr Test', strasse='Musterstr. 10', tel='040 1234567', email='einkauf@musterfleischerei.example',
          angebote=['std'], login={'username': 'muster-nord', 'hash': 'platzhalter-kein-echter-hash', 'active': True}),
    kunde('kbbb222222222', '900002', 'Beispiel Catering KG', '24103', 'Kiel', vt='12', vt2='11', tel='0431 99887766'),
    kunde('kccc333333333', '900003', 'Probe Markt Ost', '1067', 'Dresden', ap='Herr Probe', tel='0351 8104-12 / 0171 9876543'),   # PLZ ohne führende 0; zwei Nummern in einem Feld
    kunde('kddd444444444', '900004', 'Alpen Feinkost', '6020', 'Innsbruck', land='Österreich'),                  # Ausland: kein Kartenpunkt
    kunde('keee555555555', '900005', 'Ruhender Handel', '28195', 'Bremen', aktiv=False),
    kunde('kfff666666666', '900006', 'Test-Gastro Süd', '80331', 'München', vt='', strasse='Testgasse 9'),   # Nummer unbekannt: Straße
    {**kunde('kggg777777777', '900007', 'Mitarbeiterkauf Beispiel', '20095', 'Hamburg'), 'gruppe': '201'},    # Kundengruppe 201 Mitarbeiter: nie im CRM
    {**kunde('khhh888888888', '900008', 'REWE Markt Beispiel', '20095', 'Hamburg'), 'gruppe': '098'},   # REWE-Gruppe 98 (mit führender Null): im Modul REWE, nie im CRM
]}
storage_write('kunden', KUNDEN)
kunden_vorher = storage_raw('kunden')

A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
for u, n, r, p, extra in (('verena', 'Verena Sehen', 'viewer', 'Leserin-Zugang-1', {'grant': ['crm.sehen']}),
                          ('bert', 'Bert Bearbeiter', 'editor', 'Bearbeiter-Zugang-1', {'grant': ['crm.bearbeiten']}),
                          ('xena', 'Xena Export', 'editor', 'Editor-Zugang-77', {'grant': ['crm.bearbeiten', 'crm.exportieren']}),
                          ('otto', 'Otto Ohne', 'editor', 'Konto-Passwort-9', {}),
                          ('nora', 'Nora Neu', 'editor', 'Merk-Kennwort-31', {'grant': ['crm.sehen']}),
                          ('kim', 'Kim Kunden', 'editor', 'Kunden-Zugang-42', {'grant': ['kunden.sehen', 'kunden.bearbeiten']})):
    st, r_ = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r, 'active': True, 'password': p, 'mustChange': False, **extra})
    assert st == 200, r_
ids = {u['username']: u['id'] for u in A.call('users')[1]['users']}
V = Client('198.51.100.3'); V.call('login', {'username': 'verena', 'password': 'Leserin-Zugang-1'})
Bb = Client('198.51.100.4'); Bb.call('login', {'username': 'bert', 'password': 'Bearbeiter-Zugang-1'})
X = Client('198.51.100.5'); X.call('login', {'username': 'xena', 'password': 'Editor-Zugang-77'})
O = Client('198.51.100.6'); O.call('login', {'username': 'otto', 'password': 'Konto-Passwort-9'})
Nn = Client('198.51.100.7'); Nn.call('login', {'username': 'nora', 'password': 'Merk-Kennwort-31'})
Ki = Client('198.51.100.9'); Ki.call('login', {'username': 'kim', 'password': 'Kunden-Zugang-42'})
N = Client('198.51.100.8')

# ── Freigabe ──
mod = {m['id']: m for m in A.call('module_status')[1]['module']}['crm']
ob = mod['oberflaechen'][0]
check('Register: CRM fertig und produktiv, Adresse crm.dashboard-stafl.de/module/crm/', ob['entwicklung'] == 'fertig' and ob['freigabe'] == 'produktiv'
      and ob['zugang'] and ob['adresse'] == 'https://crm.dashboard-stafl.de/module/crm/', ob)
check('Kachel verfügbar', mod['kachel']['status'] == 'verfuegbar' and mod['kachel']['zugang'] is True, mod['kachel'])
st, r = A.call('modul_freigabe_save', {'bereich': 'crm.intern', 'freigabe': 'test', 'grund': 'Test'})
check('Produktivbereich: keine Testfreigabe über die Modulverwaltung (nur über ein Release)', st == 422, (st, r))
check('jeder Mitarbeiter mit „CRM ansehen“: Start ok (nie als Tester eingetragen)', Nn.call('crm_start')[0] == 200)
check('ohne Anmeldung: 401', N.call('crm_start')[0] == 401 and N.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'segment': 'Catering'}})[0] == 401)

# ── Rechte (GR-103) ──
check('Tester ohne CRM-Recht: 403', O.call('crm_start')[0] == 403 and O.call('crm_verlauf&key=kaaa111111111')[0] == 403)
st, d = V.call('crm_start')
check('crm.sehen: Start ok, ohne Bearbeiten/Export; Umsätze in € und Mengen in kg Standard an, kein Master-Cockpit', st == 200
      and d['rechte'] == {'bearbeiten': False, 'exportieren': False, 'stammdaten': False, 'euro': True, 'kg': True, 'master': False, 'einzel': False, 'einzelBearbeiten': False,
                         'angebotSenden': False, 'angebotPdf': True}
      and d['ich'] == '', d.get('rechte'))
check('Heute schon Kontakt: ohne Aktivitäten ein leeres Objekt (kein Array)', d.get('heuteKontakt') == {}, d.get('heuteKontakt'))
for a, b in (('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'segment': 'Catering'}}), ('crm_aktivitaet', {'key': 'kaaa111111111', 'art': 'Telefonat', 'notiz': 'x'}),
             ('crm_interessent_save', {'firma': 'Neu GmbH'}), ('crm_export', {})):
    check(f'{a}: nur ansehen → 403', V.call(a, b)[0] == 403)
check('crm_export: ohne Exportrecht 403 (bearbeiten genügt nicht)', Bb.call('crm_export', {})[0] == 403)
check('Website: nur ansehen → 403, nichts gespeichert', V.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'website': 'www.beispiel.example'}})[0] == 403
      and 'website' not in (dokument('crm-kunden') or {'eintraege': {}})['eintraege'].get('kaaa111111111', {}))   # Dokument entsteht erst mit dem ersten Speichern

# ── Genaue Lage der Anschriften (crm_karte, Adressverzeichnis lib/adressen.php; Testadressen tests/fixtures/karte/adressen.json) ──
check('crm_karte: ohne CRM-Recht 403, ohne Anmeldung 401', O.call('crm_karte')[0] == 403 and N.call('crm_karte')[0] == 401)
st, d = V.call('crm_karte')
pk = d.get('punkte', {}) if st == 200 else {}
check('crm_karte (crm.sehen): Hausnummer genau aus dem Adressverzeichnis („Musterstr. 10“ = Musterstraße 10)',
      st == 200 and pk.get('kaaa111111111') == [53.55012, 9.99018, 'h'], (st, pk))
check('crm_karte: unbekannte Hausnummer → Straßenmitte, unbekannte Straße/Ausland → kein Eintrag (Karte: PLZ-Mittelpunkt)',
      (pk.get('kfff666666666') or [0, 0, ''])[2] == 's' and set(pk) == {'kaaa111111111', 'kfff666666666'}, pk)
check('crm_karte: Stand des Verzeichnisses (Anzahl Adressen), ohne Pfade oder Dateinamen', d.get('stand', {}).get('adressen') == 6 and 'sqlite' not in json.dumps(d), d.get('stand'))
check('Speichern nur per POST (405)', Bb.call('crm_kunde_save')[0] == 405)
csrf = Bb.csrf; Bb.csrf = ''
check('ohne CSRF-Token: 403', Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'segment': 'Catering'}})[0] == 403)
Bb.csrf = csrf
st, d = A.call('crm_start')
check('Administrator: alle Rechte inkl. Stammdaten-Verweis und Master-Cockpit', st == 200
      and d['rechte'] == {'bearbeiten': True, 'exportieren': True, 'stammdaten': True, 'euro': True, 'kg': True, 'master': True, 'einzel': True, 'einzelBearbeiten': True,
                         'angebotSenden': True, 'angebotPdf': True}, d.get('rechte'))

# ── Kunden aus den Stammdaten (nur lesend) ──
st, d = Bb.call('crm_start')
kd = {k['key']: k for k in d['kunden']}
k1 = kd['kaaa111111111']
check('alle 6 Kunden der Verwaltung, keine Interessenten, ohne Kundengruppe 201 (Mitarbeiter) und ohne REWE-Gruppen (98)', st == 200 and len(d['kunden']) == 6
      and all(k['art'] == 'kunde' for k in d['kunden']) and not {'kggg777777777', 'khhh888888888'} & {k['key'] for k in d['kunden']}, len(d.get('kunden', [])))
check('Stammfelder übernommen (Nummer, Firma, Anschrift, Telefon, E-Mail, Ansprechpartner, Vertreter, Gruppe)', k1['nr'] == '900001' and k1['firma'] == 'Musterfleischerei Nord GmbH'
      and k1['plz'] == '20095' and k1['telefon'] == '040 1234567' and k1['email'] == 'einkauf@musterfleischerei.example' and k1['vertreter'] == '11'
      and k1['gruppe'] == 'Fleischereien Nord oh. Kondi.' and k1['gruppeNr'] == '5' and k1['ansprechpartner'] == 'Frau Beispiel, Herr Test', k1)
check('Angebote nur als Namen', k1['angebote'] == ['Wochenangebot'], k1['angebote'])
roh = json.dumps(d)
check('keine Zugangsdaten der Kunden in der Antwort', 'muster-nord' not in roh and 'platzhalter-kein-echter-hash' not in roh and '"login"' not in roh)
check('Standard-Kundenblatt: Status nach der Verwaltung (aktiv → Aktiv, inaktiv → Inaktiv), nicht zugeordnet, Wiedervorlage wie der Status',
      k1['crm']['status'] == 'Aktiv' and kd['keee555555555']['crm']['status'] == 'Inaktiv' and k1['aktiv'] is True and kd['keee555555555']['aktiv'] is False
      and k1['crm']['segment'] == 'Nicht zugeordnet' and k1['crm']['anrufAktiv'] is True and kd['keee555555555']['crm']['anrufAktiv'] is False and 'phase' not in k1['crm'], k1['crm'])
check('Vertreter und Auswahllisten', [v['name'] for v in d['vertreter']] == ['Vera Vertrieb', 'Tom Tour'] and 'Dienstag - wöchentlich' in d['rhythmen']
      and 'Freitag - 14-tägig (ungerade KW)' in d['rhythmen'] and d['status'] == ['Aktiv', 'Interessent', 'Inaktiv'] and 'phasen' not in d and 'Telefonat' in d['arten'])

# ── Kundenblatt ──
st, r = Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'segment': 'Fleischerei', 'status': 'Aktiv', 'rhythmus1': 'Dienstag - wöchentlich',
                                                                      'potenzialKg': '120,5', 'preisKg': 7.9, 'dbKg': '1,25', 'wiedervorlage': HEUTE, 'naechsterSchritt': 'Angebot nachfassen'}})
c = r.get('kunde', {}).get('crm', {})
check('Kundenblatt gespeichert (Komma-Zahlen, Datum, Auswahl)', st == 200 and c['segment'] == 'Fleischerei' and c['status'] == 'Aktiv' and c['potenzialKg'] == 120.5
      and c['dbKg'] == 1.25 and c['rhythmus1'] == 'Dienstag - wöchentlich' and c['geaendertVon'] == 'Bert Bearbeiter', (st, r))
# zwei Personen, verschiedene Felder: beide bleiben erhalten
X.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'anrufStatus': 'Nochmal'}})
Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'praeferenz': 'vormittags anrufen'}})
c = dokument('crm-kunden')['eintraege']['kaaa111111111']
check('gleichzeitiges Bearbeiten verschiedener Felder überschreibt nichts', c['anrufStatus'] == 'Nochmal' and c['praeferenz'] == 'vormittags anrufen' and c['segment'] == 'Fleischerei', c)
# Website im Kundenblatt (Inhaber 04.12.2026): Adresse ohne Leerzeichen mit Punkt im Namen, nur http(s) oder ohne Schema, höchstens 160 Zeichen
st, r = Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'website': ' www.musterfleischerei.example '}})
check('Website im Kundenblatt gespeichert (Leerraum entfernt), andere Felder bleiben', st == 200 and r['kunde']['crm']['website'] == 'www.musterfleischerei.example'
      and r['kunde']['crm']['praeferenz'] == 'vormittags anrufen', (st, r))
for name_, w_ in (('javascript:', 'javascript:alert(1)'), ('ohne Punkt', 'musterfleischerei'), ('mit Leerzeichen', 'muster fleischerei.example'),
                  ('anderes Schema', 'ftp://musterfleischerei.example'), ('E-Mail statt Adresse', 'info@musterfleischerei.example'), ('zu lang', 'www.' + 'x' * 150 + '.example')):
    check(f'Website {name_} → 422, alter Wert bleibt', Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'website': w_}})[0] == 422
          and dokument('crm-kunden')['eintraege']['kaaa111111111']['website'] == 'www.musterfleischerei.example')
for w_ in ('https://musterfleischerei.example/shop?x=1', 'http://Müller-Fleisch.example:8080', ''):
    check(f'Website „{w_}“ erlaubt', Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'website': w_}})[0] == 200
          and dokument('crm-kunden')['eintraege']['kbbb222222222'].get('website', '') == w_)
st, r = Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'kontakte': [{'name': 'Clara Koch', 'funktion': 'Küchenchefin', 'telefon': '0431 1111', 'telefon2': '0170 2222', 'email': 'c.koch@beispiel.example',
                                                                                    'notiz': ' leicht reizbar\nvormittags besser '},
                                                                                   {'name': '', 'funktion': '', 'telefon': '', 'email': ''}]}})
check('Ansprechpartner mit zweiter Telefonnummer und Notiz (Inhaber 02.12.2026) gespeichert, leere Zeile weggelassen', st == 200 and r['kunde']['crm']['kontakte'] == [{'name': 'Clara Koch',
      'funktion': 'Küchenchefin', 'telefon': '0431 1111', 'telefon2': '0170 2222', 'email': 'c.koch@beispiel.example', 'notiz': 'leicht reizbar\nvormittags besser'}], r)
check('Ansprechpartner: Notiz über 300 Zeichen → 422', Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'kontakte': [{'name': 'A', 'notiz': 'x' * 301}]}})[0] == 422)
check('Ansprechpartner: Telefon 2 zu lang → 422', Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'kontakte': [{'name': 'A', 'telefon2': '1' * 41}]}})[0] == 422)
# Ansprechpartner und Notiz mit dem Stand beim Öffnen („vorher“, nur erweitert): wer als Zweiter speichert, überschreibt nicht still
alt_k = r['kunde']['crm']['kontakte']
st1, _ = Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'kontakte': alt_k + [{'name': 'Max Müller'}]}, 'vorher': {'kontakte': alt_k}})
st2, r2 = X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'kontakte': alt_k + [{'name': 'Sara Schmidt'}]}, 'vorher': {'kontakte': alt_k}})
c = dokument('crm-kunden')['eintraege']['kbbb222222222']
check('Ansprechpartner gleichzeitig ergänzt: zweite Sitzung 409 mit Namen und aktuellem Kundenblatt, erster Eintrag bleibt', st1 == 200 and st2 == 409
      and r2.get('code') == 'konflikt' and 'Bert Bearbeiter' in r2.get('error', '') and [k['name'] for k in r2['kunde']['crm']['kontakte']] == ['Clara Koch', 'Max Müller']
      and [k['name'] for k in c['kontakte']] == ['Clara Koch', 'Max Müller'], (st1, st2, r2.get('error'), c.get('kontakte')))
st1, _ = Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': 'Bedarf: Grillware'}, 'vorher': {'notiz': ''}})
st2, r2 = X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': 'Bedarf: Suppenfleisch'}, 'vorher': {'notiz': ''}})
st3, r3 = X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': 'Bedarf: Grillware, Suppenfleisch'}, 'vorher': {'notiz': 'Bedarf: Grillware'}})
check('Gesprächsnotiz: zweite Sitzung mit altem Stand 409, mit aktuellem Stand gespeichert', st1 == 200 and st2 == 409 and st3 == 200
      and r3['kunde']['crm']['notiz'] == 'Bedarf: Grillware, Suppenfleisch', (st1, st2, st3))
check('ohne „vorher“ (ältere Oberfläche) wie bisher gespeichert', X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': ''}})[0] == 200
      and dokument('crm-kunden')['eintraege']['kbbb222222222']['notiz'] == '')
# streng verglichen: „401“ und „0401“ sind verschiedene Stände (PHP hielt die Zahlentexte mit != für gleich)
st1, _ = Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': '401'}, 'vorher': {'notiz': ''}})
st2, _ = Bb.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': '0401'}, 'vorher': {'notiz': '401'}})
st3, r3 = X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': '401 Rückruf'}, 'vorher': {'notiz': '401'}})
check('Gesprächsnotiz „401“ inzwischen zu „0401“ geändert: zweite Sitzung mit altem Stand 409', (st1, st2, st3) == (200, 200, 409)
      and dokument('crm-kunden')['eintraege']['kbbb222222222']['notiz'] == '0401', (st1, st2, st3, r3.get('error')))
X.call('crm_kunde_save', {'key': 'kbbb222222222', 'felder': {'notiz': ''}})
# Zahlen in deutscher Schreibweise: Mengen „1.500“ = 1500 kg, Preise „4.50“ = 4,50 €; unlesbar → 422
for feld_, ein_, soll_ in (('potenzialKg', '1.500', 1500), ('potenzialKg', '1.234,5', 1234.5), ('bestellKg', '12.000', 12000), ('potenzialKg', '0,5', 0.5),
                           ('preisKg', '4,50', 4.5), ('preisKg', '4.50', 4.5), ('preisKg', '1.234,50', 1234.5), ('dbKg', '1,25', 1.25)):
    st, r = Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {feld_: ein_}})
    check(f'Kundenblatt: {feld_} „{ein_}“ → {soll_}', st == 200 and r['kunde']['crm'][feld_] == soll_, (st, r.get('kunde', {}).get('crm', {}).get(feld_), r.get('error')))
for ein_ in ('1.5.0', '12 kg', '1,2,3'):
    check(f'Kundenblatt: Potenzial „{ein_}“ unlesbar → 422', Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'potenzialKg': ein_}})[0] == 422)
Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'potenzialKg': None, 'bestellKg': None, 'preisKg': None, 'dbKg': None}})
st, r = Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'wiedervorlage': '0027-01-15'}})
check('Kundenblatt: zweistelliges Jahr (0027) → 422 mit verständlicher Meldung', st == 422 and 'Jahr vierstellig' in r.get('error', ''), (st, r))
for name, felder in (('unbekanntes Segment', {'segment': 'Raumfahrt'}), ('ungültiges Datum', {'wiedervorlage': '2026-02-30'}), ('negative Menge', {'potenzialKg': -3}),
                     ('Text statt Zahl', {'dbKg': 'viel'}), ('ungültige E-Mail eines Ansprechpartners', {'kontakte': [{'name': 'A', 'email': 'kein-mail'}]}),
                     ('zu viele Ansprechpartner', {'kontakte': [{'name': f'P{i}'} for i in range(13)]}), ('zu lange Notiz', {'notiz': 'x' * 2001}),
                     ('unbekannter Rhythmus', {'rhythmus1': 'Sonntag - stündlich'}), ('Aktiv kein Wahrheitswert', {'anrufAktiv': 'ja'}), ('unbekanntes Feld', {'firma': 'Umbenannt'}),
                     ('unbekannter Status', {'status': 'Verloren'}), ('leerer Status', {'status': ''}), ('Phase (entfallen)', {'phase': 'Angebot'})):
    check(f'Kundenblatt: {name} → 422', Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': felder})[0] == 422)
check('Kundenblatt: unbekannter Kunde → 404', Bb.call('crm_kunde_save', {'key': 'kzzz999999999', 'felder': {'segment': 'Catering'}})[0] == 404)
check('Kundengruppe 201 (Mitarbeiter) und REWE-Gruppe 98: im CRM unbekannt → 404', Bb.call('crm_kunde_save', {'key': 'kggg777777777', 'felder': {'segment': 'Catering'}})[0] == 404
      and Bb.call('crm_kunde_save', {'key': 'khhh888888888', 'felder': {'segment': 'Catering'}})[0] == 404)
check('Kundenblatt: ohne Felder → 422', Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {}})[0] == 422)
# inaktiver Kunde ohne Kundenblatt: „Aktiv in der Wiedervorlage“ einschalten wird gespeichert (Vergleich mit dem echten Standard „nein“)
st, r = Bb.call('crm_kunde_save', {'key': 'keee555555555', 'felder': {'anrufAktiv': True}})
check('inaktiver Kunde: Wiedervorlage einschalten gespeichert', st == 200 and r['kunde']['crm']['anrufAktiv'] is True, r)
check('… bleibt nach dem Neuladen eingeschaltet', {k_['key']: k_ for k_ in Bb.call('crm_start')[1]['kunden']}['keee555555555']['crm']['anrufAktiv'] is True)
check('… wieder ausschalten', Bb.call('crm_kunde_save', {'key': 'keee555555555', 'felder': {'anrufAktiv': False}})[1]['kunde']['crm']['anrufAktiv'] is False)
# Status: im CRM gesetzt gilt er, sonst folgt er dem Aktiv-Stand der Verwaltung; „Aktiv in der Wiedervorlage“ folgt ihm, solange nicht gesetzt
st, r = Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'status': 'Inaktiv'}})
check('Status Inaktiv gesetzt: Eintrag inaktiv, Wiedervorlage folgt (nicht gesetzt → nein)', st == 200 and r['kunde']['crm']['status'] == 'Inaktiv' and r['kunde']['aktiv'] is False
      and r['kunde']['stammAktiv'] is True and r['kunde']['crm']['anrufAktiv'] is False, r.get('kunde', {}).get('crm'))
st, r = Bb.call('crm_kunde_save', {'key': 'keee555555555', 'felder': {'status': 'Interessent'}})
check('inaktiver Kunde der Verwaltung als Interessent: Status gilt, Wiedervorlage bleibt wie gesetzt (nein)', st == 200 and r['kunde']['crm']['status'] == 'Interessent'
      and r['kunde']['aktiv'] is True and r['kunde']['stammAktiv'] is False and r['kunde']['crm']['anrufAktiv'] is False, r.get('kunde', {}).get('crm'))
k3 = json.loads(json.dumps(KUNDEN)); k3['customers'][2]['active'] = False; k3['customers'][3]['active'] = False; storage_write('kunden', k3)
kd3 = {k_['key']: k_ for k_ in Bb.call('crm_start')[1]['kunden']}
check('Verwaltung setzt Kunden inaktiv: ohne Status im CRM folgt er (Inaktiv), gesetzter Status bleibt', kd3['kccc333333333']['crm']['status'] == 'Inaktiv'
      and kd3['kddd444444444']['crm']['status'] == 'Inaktiv' and kd3['keee555555555']['crm']['status'] == 'Interessent', {k_: kd3[k_]['crm']['status'] for k_ in kd3})
storage_write('kunden', KUNDEN)
Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'status': 'Aktiv'}}); Bb.call('crm_kunde_save', {'key': 'keee555555555', 'felder': {'status': 'Inaktiv'}})
check('gespeicherte Phase älterer Einträge bleibt erhalten, wird aber nicht mehr gezeigt (GR-006)', True)
alt_doc = dokument('crm-kunden'); alt_doc['eintraege']['kccc333333333'] = {'phase': 'Verhandlung', 'segment': 'Einzelhandel'}; storage_write('crm-kunden', alt_doc)
st, r = Bb.call('crm_kunde_save', {'key': 'kccc333333333', 'felder': {'status': 'Interessent'}})
check('… Eintrag mit alter Phase: Status gespeichert, Phase unverändert im Dokument (Rückfall auf die Vorversion)', st == 200 and r['kunde']['crm']['status'] == 'Interessent'
      and 'phase' not in r['kunde']['crm'] and dokument('crm-kunden')['eintraege']['kccc333333333']['phase'] == 'Verhandlung', r.get('kunde', {}).get('crm'))
Bb.call('crm_kunde_save', {'key': 'kccc333333333', 'felder': {'status': 'Aktiv'}})
check('Stammdaten unverändert (CRM schreibt das Dokument „kunden“ nie, E-1)', storage_raw('kunden') == kunden_vorher)

# ── Aktivitäten ──
st, r = Bb.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Telefonat', 'notiz': 'Bedarf KW 44 besprochen', 'naechster': 'Muster schicken', 'faellig': HEUTE})
check('Aktivität gespeichert: letzter Kontakt heute, nächster Schritt mit Wiedervorlage', st == 200 and r['kunde']['crm']['letzterKontakt'] == HEUTE
      and r['kunde']['crm']['naechsterSchritt'] == 'Muster schicken' and r['kunde']['crm']['wiedervorlage'] == HEUTE and r['aktivitaet']['von'] == 'Bert Bearbeiter', r)
st, r = X.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Bestellung', 'notiz': '240 kg Hüfte'})
akt_ = dokument('crm-aktivitaeten')
# „Heute schon Kontakt“ (Inhaber 04.12.2026): Grenze ist Mitternacht Ortszeit des Servers (Europe/Berlin), nicht UTC
from zoneinfo import ZoneInfo
mitternacht_ = dt.datetime.combine(dt.date.fromisoformat(Bb.call('crm_start')[1]['heute']), dt.time(0, 0), ZoneInfo('Europe/Berlin')).astimezone(dt.timezone.utc)
utc_ = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')   # noqa: E731
jetzt_ = utc_(dt.datetime.now(dt.timezone.utc))
probe_ = lambda id_, key, art, at: {'id': id_, 'key': key, 'art': art, 'notiz': 'Probe', 'at': at, 'von': 'Test', 'firma': '', 'nr': ''}   # noqa: E731
storage_write('crm-aktivitaeten', {**akt_, 'liste': akt_['liste'] + [{'id': 'aREWE1', 'key': 'khhh888888888', 'art': 'Telefonat', 'notiz': 'aus der Zeit vor dem Ausblenden',
                                                                  'at': jetzt_, 'von': 'Test', 'firma': 'REWE Markt Beispiel', 'nr': '900008'},
                                                                 probe_('aHK1', 'kccc333333333', 'Telefonat', utc_(mitternacht_ - dt.timedelta(minutes=1))),
                                                                 probe_('aHK2', 'kddd444444444', 'Besuch', utc_(mitternacht_ + dt.timedelta(minutes=1))),
                                                                 probe_('aHK3', 'kfff666666666', 'Notiz', jetzt_)]})
d_ = Bb.call('crm_start')[1]
check('Aktivitäten ausgeblendeter Kunden (REWE-Gruppe) nicht unter „Letzte Aktivitäten“ und nicht in der Statistik', 'aREWE1' not in [a['id'] for a in d_['letzte']]
      and d_['statistik']['gesamt'] == len(akt_['liste']) + 3, d_['statistik'])
hk_ = d_.get('heuteKontakt')
check('Heute schon Kontakt: je Kunde der letzte Kontakt von heute – Art, Zeit, wer, ohne Notiztext (Bestellung nach Telefonat)',
      isinstance(hk_, dict) and hk_.get('kbbb222222222') == {'art': 'Bestellung', 'at': r['aktivitaet']['at'], 'von': r['aktivitaet']['von']}, hk_)
check('Heute schon Kontakt: ab Mitternacht Ortszeit (00:01 ja, 23:59 gestern nein), reine Notiz nein, ausgeblendete Kunden nein',
      'kddd444444444' in hk_ and 'kccc333333333' not in hk_ and 'kfff666666666' not in hk_ and 'khhh888888888' not in hk_, sorted(hk_))
storage_write('crm-aktivitaeten', akt_)
check('Bestellung setzt „Letzter Auftrag“, nächster Schritt bleibt', st == 200 and r['kunde']['crm']['letzterAuftrag'] == HEUTE and r['kunde']['crm']['naechsterSchritt'] == 'Muster schicken', r)
check('Aktivität ohne Ergebnis und nächsten Schritt → 422', Bb.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Notiz'})[0] == 422)
check('Wiedervorlage ohne nächsten Schritt → 422', Bb.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Notiz', 'notiz': 'x', 'faellig': HEUTE})[0] == 422)
check('unbekannte Art → 422', Bb.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Fax', 'notiz': 'x'})[0] == 422)
check('Notiz über 2000 Zeichen → 422 (bis 2000 erlaubt, früher 500)', Bb.call('crm_aktivitaet', {'key': 'kbbb222222222', 'art': 'Notiz', 'notiz': 'x' * 2001})[0] == 422)
# Schnappschuss (GR-106): Firma in den Stammdaten umbenennen – der Verlauf behält den alten Namen
k2 = json.loads(json.dumps(KUNDEN)); k2['customers'][1]['firma'] = 'Beispiel Catering Neu GmbH'; storage_write('kunden', k2)
st, r = V.call('crm_verlauf&key=kbbb222222222')
check('Verlauf: neueste zuerst, mit Schnappschuss von Firma und Kundennummer (GR-106)', st == 200 and [a['art'] for a in r['aktivitaeten']] == ['Bestellung', 'Telefonat']
      and all(a['firma'] == 'Beispiel Catering KG' and a['nr'] == '900002' for a in r['aktivitaeten']), r)
check('… Liste zeigt den neuen Namen aus den Stammdaten', {k['key']: k for k in V.call('crm_start')[1]['kunden']}['kbbb222222222']['firma'] == 'Beispiel Catering Neu GmbH')
storage_write('kunden', KUNDEN)
check('Verlauf: unbekannter Kunde → 404', V.call('crm_verlauf&key=k-gibt-es-nicht')[0] == 404)
check('Verlauf ohne interne Kennung der Person', 'vonId' not in json.dumps(r))

# ── Interessenten ──
st, r = Bb.call('crm_interessent_save', {'firma': 'Neukunde Grillhaus', 'ansprechpartner': 'Herr Grill', 'plz': '22765', 'ort': 'Hamburg', 'telefon': '040 555', 'vertreter': '12'})
INT = r.get('kunde', {})
check('Interessent angelegt: Status Interessent, ohne Kundennummer', st == 200 and INT['art'] == 'interessent' and INT['key'].startswith('i') and INT['nr'] == ''
      and INT['crm']['status'] == 'Interessent' and INT['vertreter'] == '12', r)
check('Interessent: unbekannter Vertreter → 422', Bb.call('crm_interessent_save', {'firma': 'X GmbH', 'vertreter': '99'})[0] == 422)
check('Interessent: ohne Firma → 422', Bb.call('crm_interessent_save', {'firma': ' '})[0] == 422)
check('Interessent: ungültige E-Mail → 422', Bb.call('crm_interessent_save', {'firma': 'X GmbH', 'email': 'nein'})[0] == 422)
check('Interessent: PLZ ohne Ziffern → 422', Bb.call('crm_interessent_save', {'firma': 'X GmbH', 'plz': 'abcde'})[0] == 422)
check('Interessent: deutsche PLZ nicht fünfstellig → 422', Bb.call('crm_interessent_save', {'firma': 'X GmbH', 'plz': '2276', 'land': 'Deutschland'})[0] == 422)
st, r = Bb.call('crm_interessent_save', {'id': INT['key'], 'firma': 'Neukunde Grillhaus', 'plz': '1010', 'ort': 'Wien', 'land': 'Österreich', 'vertreter': '12'})
check('Interessent: ausländische PLZ (Österreich, 4 Ziffern) angenommen', st == 200 and r['kunde']['plz'] == '1010', (st, r))
st, r = Bb.call('crm_interessent_save', {'id': INT['key'], 'firma': 'Neukunde Grillhaus GmbH', 'plz': '22765', 'ort': 'Hamburg', 'vertreter': '12'})
check('Interessent geändert (gleicher Schlüssel)', st == 200 and r['kunde']['key'] == INT['key'] and r['kunde']['firma'] == 'Neukunde Grillhaus GmbH', r)
check('Interessent: unbekannte ID → 404', Bb.call('crm_interessent_save', {'id': 'igibtesnicht', 'firma': 'X GmbH'})[0] == 404)
check('Kundenblatt und Aktivität auch für Interessenten', Bb.call('crm_kunde_save', {'key': INT['key'], 'felder': {'segment': 'Gastronomie'}})[0] == 200
      and Bb.call('crm_aktivitaet', {'key': INT['key'], 'art': 'Besuch', 'notiz': 'Erstgespräch vor Ort'})[0] == 200)
Bb.call('crm_interessent_save', {'firma': '\x01\t=HYPERLINK("http://x.example")', 'ort': 'Kiel'})   # auch nach Steuerzeichen/Tabulator
st, r = Bb.call('crm_interessent_save', {'firma': 'Ruhender Interessent', 'ort': 'Lübeck', 'aktiv': False})
check('Interessent (ältere Oberfläche) inaktiv angelegt → Status Inaktiv', st == 200 and r['kunde']['crm']['status'] == 'Inaktiv', r.get('kunde', {}).get('crm'))
st, r = Bb.call('crm_interessent_save', {'id': r['kunde']['key'], 'firma': 'Ruhender Interessent KG', 'ort': 'Lübeck'})
check('… ohne „aktiv“ gespeichert (heutige Oberfläche): bleibt inaktiv', st == 200 and r['kunde']['crm']['status'] == 'Inaktiv' and r['kunde']['firma'] == 'Ruhender Interessent KG', r)
RUHT = r['kunde']['key']
check('Stammdaten weiterhin unverändert', storage_raw('kunden') == kunden_vorher)
# Zwei Bearbeiter (Durchsicht 26.12.2026): „vorher“ = Angaben beim Öffnen; hat sie inzwischen jemand geändert, 409 statt still überschreiben
st, r = Bb.call('crm_interessent_save', {'firma': 'Zwei Bearbeiter GmbH', 'ort': 'Kiel', 'vertreter': '11'})
ZWEI = r['kunde']
INT_F = ('firma', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'telefon', 'email', 'vertreter', 'vertreter2')
alt_ = {f_: ZWEI[f_] for f_ in INT_F}
assert X.call('crm_interessent_save', {**alt_, 'id': ZWEI['key'], 'telefon': '0431 777', 'email': 'neu@zwei.example', 'vorher': alt_})[0] == 200
st, r = Bb.call('crm_interessent_save', {**alt_, 'id': ZWEI['key'], 'strasse': 'Neue Str. 1', 'vorher': alt_})
check('Interessent mit altem Stand gespeichert: 409, Meldung nennt Person und Felder, neue Fassung dabei', st == 409 and r.get('code') == 'konflikt' and 'Xena Export' in r.get('error', '')
      and 'Telefon, E-Mail' in r['error'] and r['kunde']['telefon'] == '0431 777' and r['kunde']['strasse'] == '', (st, r))
neu_ = {f_: r['kunde'][f_] for f_ in INT_F}
st, r = Bb.call('crm_interessent_save', {**neu_, 'id': ZWEI['key'], 'strasse': 'Neue Str. 1', 'vorher': neu_})
check('… mit dem neuen Stand gespeichert: beide Änderungen da', st == 200 and r['kunde']['strasse'] == 'Neue Str. 1' and r['kunde']['telefon'] == '0431 777', (st, r))
st, r = Bb.call('crm_interessent_save', {**alt_, 'id': ZWEI['key'], 'strasse': 'Alte Fassung 2'})
check('… ohne „vorher“ (ältere Oberfläche) wie bisher gespeichert (GR-006)', st == 200 and r['kunde']['strasse'] == 'Alte Fassung 2' and r['kunde']['telefon'] == '', (st, r))
d_ = dokument('crm-interessenten'); storage_write('crm-interessenten', {**d_, 'liste': [i for i in d_['liste'] if i['id'] != ZWEI['key']]})

# ── Vertreter 2 aus der Kundenliste (Kunden: Schnittstelle der Verwaltung, Recht kunden.bearbeiten) ──
check('Vertreter 2: nur ansehen → 403', V.call('crm_vertreter2', {'key': 'kaaa111111111', 'vertreter2': '12'})[0] == 403)
st, r = Bb.call('crm_vertreter2', {'key': 'kaaa111111111', 'vertreter2': '12'})
check('Vertreter 2 eines Kunden: CRM bearbeiten ohne „Kunden bearbeiten“ → 403, Stammdaten unverändert', st == 403 and storage_raw('kunden') == kunden_vorher, (st, r))
st, r = A.call('crm_vertreter2', {'key': 'kaaa111111111', 'vertreter2': '12'})
c_ = next(c for c in dokument('kunden')['customers'] if c['id'] == 'kaaa111111111')
check('Vertreter 2 eines Kunden mit „Kunden bearbeiten“: in den Stammdaten gespeichert und als „von Hand“ vermerkt (Import überschreibt nicht)',
      st == 200 and r['kunde']['vertreter2'] == '12' and c_['vertreter2'] == '12' and c_.get('vertreter2VonHand') and c_['vertreter'] == '11', (st, r.get('kunde', {}).get('vertreter2'), c_))
check('Vertreter 2: unbekannter Vertreter → 422', A.call('crm_vertreter2', {'key': 'kaaa111111111', 'vertreter2': '99'})[0] == 422)
check('Vertreter 2: unbekannter Kunde → 404', A.call('crm_vertreter2', {'key': 'kzzz999999999', 'vertreter2': '12'})[0] == 404)
st, r = A.call('crm_vertreter2', {'key': 'kaaa111111111', 'vertreter2': ''})
check('Vertreter 2 leeren', st == 200 and r['kunde']['vertreter2'] == '' and next(c for c in dokument('kunden')['customers'] if c['id'] == 'kaaa111111111')['vertreter2'] == '')
log_ = json.dumps(dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or [], ensure_ascii=False)
check('Protokoll der Verwaltung: Vertreter 2 mit altem und neuem Wert, aus dem CRM', 'Kunde „Musterfleischerei Nord GmbH“ bearbeitet (CRM)' in log_ and '"f": "Vertreter 2"' in log_)
st, r = Bb.call('crm_vertreter2', {'key': INT['key'], 'vertreter2': '11'})
check('Vertreter 2 eines Interessenten: mit „CRM bearbeiten“ im CRM gespeichert', st == 200 and r['kunde']['vertreter2'] == '11'
      and next(i for i in dokument('crm-interessenten')['liste'] if i['id'] == INT['key'])['vertreter2'] == '11', (st, r))
check('Vertreter 2 eines Interessenten: unbekannter Vertreter → 422', Bb.call('crm_vertreter2', {'key': INT['key'], 'vertreter2': '99'})[0] == 422)
check('Vertreter 2 nur per POST (405)', A.call('crm_vertreter2')[0] == 405)
storage_write('kunden', KUNDEN)
kunden_vorher = storage_raw('kunden')

# ── CSV-Export ──
st, _, body = X.call('crm_export', {}, raw=True)
zeilen = body.lstrip('﻿').splitlines()
check('CSV: Kopf, alle Kunden und Interessenten', st == 200 and zeilen[0].startswith('"Art";"Kundennummer";"Firma"') and len(zeilen) == 1 + 6 + 3, (st, zeilen[:2], len(zeilen)))
check('CSV: Kundenblatt-Werte (Segment, Wann, Komma-Zahlen, weitere Ansprechpartner)', any('"Musterfleischerei Nord GmbH"' in z and '"Fleischerei"' in z and '"Dienstag - wöchentlich"' in z
      and '"120,5"' in z for z in zeilen) and any('Clara Koch, Küchenchefin' in z for z in zeilen))
check('CSV: Spalte Status statt Aktiv und Phase', '"Status"' in zeilen[0] and '"Phase"' not in zeilen[0] and '"Aktiv"' not in zeilen[0]
      and any('"Ruhender Handel"' in z and '"Inaktiv"' in z for z in zeilen), zeilen[0])
check('CSV: Spalte „Website“ hinten angefügt (bestehende Spalten behalten ihre Stelle)', zeilen[0].endswith('"Kontaktpräferenz";"Notiz";"Website"')
      and any('"Musterfleischerei Nord GmbH"' in z and z.endswith(';"www.musterfleischerei.example"') for z in zeilen), zeilen[0])
check('CSV: keine Formeln (Zelle beginnt nicht mit =, auch nicht nach Tabulator)', any('"\'=HYPERLINK' in z for z in zeilen) and not any(';"=' in z or ';"\t' in z for z in zeilen))
X.call('crm_export', {})

# ── Protokoll: ohne Kontaktdaten und Notizen ──
log = dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or []
crm_log = [e for e in log if e.get('a') == 'crm']
txt = json.dumps(crm_log, ensure_ascii=False)
check('Protokoll: Kundenblätter (zusammengefasst), Interessenten, Export', any(e['s'] == 'CRM: Kundenblätter bearbeitet' for e in crm_log)
      and any(e['s'] == 'CRM: Interessent angelegt' for e in crm_log) and any(e['s'].startswith('CRM: Liste als CSV') for e in crm_log), [e['s'] for e in crm_log])
check('Protokoll: Auswahlwerte ja, Kontaktdaten/Notizen nein', 'Fleischerei' in txt and '900001' in txt and 'c.koch@' not in txt and 'vormittags' not in txt
      and 'Clara' not in txt and 'Musterfleischerei' not in txt, txt[:300])

# ── Segment, Wann und Wann 2 im Kunden-Dialog der Verwaltung (gespeichert im Kundenblatt des CRM, Schnittstelle des CRM) ──
st, r = A.call('kunden')
cw = r.get('crm', {})
check('Verwaltung → Kunden: Segment/Wann aus dem CRM (Auswahllisten, gesetzte Werte, Standard)', st == 200 and cw.get('bearbeiten') is True
      and cw['werte'].get('kaaa111111111', {}).get('segment') == 'Fleischerei' and cw['werte']['kaaa111111111'].get('rhythmus1') == 'Dienstag - wöchentlich'
      and cw['standard'] == 'Nicht zugeordnet' and 'Dienstag - wöchentlich' in cw['rhythmen'] and 'Catering' in cw['segmente']
      and not any(k_.startswith('i') for k_ in cw['werte']), cw.get('werte'))
check('… ohne „CRM ansehen“ keine CRM-Werte in der Kundenliste', Ki.call('kunden')[0] == 200 and 'crm' not in Ki.call('kunden')[1])
rev = A.call('kunden')[1]['rev']
st, r = Ki.call('kunde_save', {'id': 'kaaa111111111', 'rev': rev, 'firma': 'Musterfleischerei Nord GmbH', 'crm': {'segment': 'Catering'}})
check('… Segment ändern ohne „CRM bearbeiten“ → 403, Stammdaten unverändert', st == 403 and storage_raw('kunden') == kunden_vorher, (st, r))
st, r = A.call('kunde_save', {'id': 'kaaa111111111', 'rev': rev, 'firma': 'Musterfleischerei Nord GmbH', 'crm': {'segment': 'Raumfahrt'}})
check('… ungültiges Segment → 422, Stammdaten unverändert (vor dem Speichern geprüft)', st == 422 and storage_raw('kunden') == kunden_vorher, (st, r))
check('… unbekanntes Feld (Status bleibt im CRM) → 422', A.call('kunde_save', {'id': 'kaaa111111111', 'rev': rev, 'firma': 'Musterfleischerei Nord GmbH', 'crm': {'status': 'Inaktiv'}})[0] == 422)
st, r = A.call('kunde_save', {'id': 'kaaa111111111', 'rev': rev, 'firma': 'Musterfleischerei Nord GmbH', 'crm': {'segment': 'Catering', 'rhythmus2': 'Freitag - wöchentlich'}})
bl = dokument('crm-kunden')['eintraege']['kaaa111111111']
check('… mit „CRM bearbeiten“: im Kundenblatt des CRM gespeichert, übrige Felder unverändert', st == 200 and bl['segment'] == 'Catering' and bl['rhythmus2'] == 'Freitag - wöchentlich'
      and bl['rhythmus1'] == 'Dienstag - wöchentlich' and bl['geaendertVon'] and A.call('kunden')[1]['crm']['werte']['kaaa111111111']['segment'] == 'Catering', (st, bl))
log_ = json.dumps(dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or [], ensure_ascii=False)
check('… Protokoll: „Kundenblätter bearbeitet (Verwaltung)“ mit Segment', 'CRM: Kundenblätter bearbeitet (Verwaltung)' in log_)
Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'segment': 'Fleischerei', 'rhythmus2': ''}})
storage_write('kunden', KUNDEN)

# Ansprechpartner mit unterschiedlich geschriebenen Nummern (Spalte „Kontakt“, Karten, einheitliche Anzeige): Mobilnummer im
# Feld „Telefon“, gegliederte Schreibweisen, ein Ansprechpartner ohne Nummer
st, _ = Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'kontakte': [
    {'name': 'Marc Lischick', 'telefon2': '0172 - 630 15 60', 'email': 'm.lischick@beispiel.example'}, {'name': 'Herr Quadt', 'telefon': '6301560'},   # ältere Nummer ohne Vorwahl
    {'name': 'Ida Inhaberin', 'funktion': 'Inhaberin', 'telefon': '01519 / 123 45 67'}]}})
assert st == 200
# alte Gesprächsnotiz aus der Zeit, als das Kundenblatt das Feld noch hatte (seit 03.12.2026 nur noch lesend in der Übersicht)
assert Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'notiz': 'Bedarf: Kalbsrücken'}})[0] == 200

# ── Oberfläche ──
with sync_playwright() as p:
    br = p.chromium.launch()

    def anmelden(user, pw, ip, breite=1280, thema=None):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin',
                             color_scheme=thema or 'light')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/'); pg.wait_for_selector('#crm-app:not([hidden])')
        return ctx, pg

    ctx, pg = anmelden('bert', 'Bearbeiter-Zugang-1', '198.51.100.4')
    pg.wait_for_selector('#k-tabelle')
    reiter_ = pg.eval_on_selector_all('#crm-tabs [data-tab]', 'b => b.map((x) => [x.dataset.tab, x.getAttribute("aria-selected")])')
    check('CRM öffnet mit „Kunden“, danach „Cockpit“ (Inhaber 02.12.2026)', reiter_[:2] == [['kunden', 'true'], ['cockpit', 'false']] and pg.is_hidden('#tab-cockpit')
          and pg.is_visible('#tab-kunden') and pg.evaluate('location.hash') == '#kunden', reiter_)
    pg.click('#crm-tabs button[data-tab="cockpit"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-klappe')
    check('Cockpit: Kennzahlen-Leiste zugeklappt, Knopf „Kennzahlen“', pg.is_hidden('#tab-cockpit .crm-ck-kpis') and pg.text_content('.crm-ck-klappe > summary').strip() == 'Kennzahlen')
    pg.click('.crm-ck-klappe > summary'); pg.wait_for_selector('#tab-cockpit .crm-ck-kpis', state='visible')
    check('… Knopf klappt die Leiste auf, der Fokus bleibt auf dem Knopf', pg.evaluate("document.activeElement.tagName") == 'SUMMARY')
    kp = pg.inner_text('#tab-cockpit')
    check('Cockpit ohne zugeordneten Vertreter: Hinweis, Kennzahlen, Heute dran (Wiedervorlagen), letzte Aktivität, keine Umsätze', 'Aktive Kunden' in kp
          and 'Angebot nachfassen' in kp and 'Muster schicken' in kp and 'Erstgespräch vor Ort' in kp and 'kein Vertreter zugeordnet' in kp and '€' not in kp, kp[:500])
    check('Reiter „Wiedervorlagen“ ausgeblendet (Inhaber 04.12.2026) – fällige Wiedervorlagen stehen unter „Heute dran“', pg.is_hidden('#crm-tabs [data-tab="wiedervorlagen"]')
          and pg.locator('#tab-cockpit [data-gehe="wiedervorlagen"]').count() == 0)
    # Heute dran (Inhaber 04.12.2026): offen oben, „Heute schon Kontakt“ unten – Beispiel Catering hatte heute Telefonat und Bestellung
    offen_ = lambda: pg.locator('#tab-cockpit .crm-ck-heute > ul .crm-firma').all_inner_texts()   # noqa: E731
    schon_ = lambda: pg.locator('#tab-cockpit .crm-ck-schon .crm-firma').all_inner_texts()   # noqa: E731
    cat_ = pg.locator('#tab-cockpit .crm-ck-schon li').filter(has_text='Beispiel Catering KG')
    check('Heute dran: Kunde ohne Kontakt oben, Kunde mit Kontakt von heute unten unter „Heute schon Kontakt“ (Zahl oben = offene)',
          'Musterfleischerei Nord GmbH' in offen_() and 'Beispiel Catering KG' in schon_() and 'Beispiel Catering KG' not in offen_()
          and pg.inner_text('#tab-cockpit .crm-ck-heute h3 .crm-pille') == str(len(offen_())) and 'heute schon kontakt' in pg.inner_text('.crm-ck-schon h4').lower(), (offen_(), schon_()))
    check('… Zeile mit Grund (Wiedervorlage), letztem Kontakt (Bestellung um … Uhr, von wem), nächstem Schritt, Haken mit Uhrzeit',
          'WIEDERVORLAGE' in cat_.locator('.crm-ck-art').inner_text().upper() and re.search(r'Bestellung um \d\d:\d\d Uhr · von \S', cat_.inner_text())
          and 'Muster schicken' in cat_.inner_text() and cat_.locator('.wann.ok svg').count() == 1, cat_.inner_text())
    pg.click('#tab-cockpit .crm-ck-heute > ul button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open] #akt-form')
    pg.fill('#akt-notiz', 'Angerufen, Angebot kommt'); pg.click('#akt-speichern')
    pg.wait_for_function("document.querySelector('#crm-toast').textContent.includes('Notiz gespeichert')")
    pg.click('#dlg-kunde [data-schliessen]')
    pg.wait_for_function("(document.querySelector('#tab-cockpit .crm-ck-schon .crm-firma') || {}).textContent === 'Musterfleischerei Nord GmbH'")
    check('Telefonat im Pop-up: Kunde steht sofort unten (jüngster Kontakt zuerst), oben nicht mehr', 'Musterfleischerei Nord GmbH' not in offen_()
          and 'Telefonat um ' in pg.locator('#tab-cockpit .crm-ck-schon li').first.inner_text(), (offen_(), schon_()))
    # gekürzte Zeilen (eine Zeile mit „…“) tragen den vollen Text im Tooltip – Regel „kein abgeschnittener Text“ (Gruppe einheit)
    akt = pg.evaluate("""() => [...document.querySelectorAll('#tab-cockpit section')].filter((s) => /Aktivit/.test((s.querySelector('h3') || {}).textContent || ''))
      .flatMap((s) => [...s.querySelectorAll('.crm-zeilen small')]).map((e) => [e.textContent.trim(), e.title])""")
    check('Cockpit „Letzte Aktivitäten“: jede Zeile mit vollem Text im Tooltip', akt and all(t == x for x, t in akt), akt[:3])
    pg.screenshot(path=os.path.join(SH, 'crm_cockpit_1280.png'), full_page=True)

    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    check('Kunden: Aktive und Interessenten (Standard) – inaktive ausgeblendet, Interessenten dabei', 'Ruhender Handel' not in pg.inner_text('#k-tabelle')
          and 'Ruhender Interessent' not in pg.inner_text('#k-tabelle') and 'Neukunde Grillhaus GmbH' in pg.inner_text('#k-tabelle')
          and pg.input_value('#k-status') == 'offen' and pg.locator('#k-phase').count() == 0)
    kopf_ = pg.eval_on_selector_all('#k-tabelle thead th', 'e => e.map((x) => x.textContent)')
    check('Kunden: Spalten Kontakt, Angebot (links neben Kategorie), Kategorie statt Segment', kopf_ == ['Kunde', 'Kontakt', 'Vertreter', 'Angebot', 'Kategorie', 'Status', 'Wiedervorlage'], kopf_)
    filter_ = [pg.evaluate(f"document.querySelector('#{i} option').textContent") for i in ('k-vertreter', 'k-vertreter2', 'k-angebot', 'k-segment', 'k-wv1', 'k-wv2', 'k-termin')]
    check('Kunden: Filter heißen Vertreter 1, Vertreter 2, Angebot, Kategorie, Wiedervorlage 1, Wiedervorlage 2, Termin (Inhaber 02.12.2026)',
          filter_ == ['Vertreter 1', 'Vertreter 2', 'Angebot', 'Kategorie', 'Wiedervorlage 1', 'Wiedervorlage 2', 'Termin'], filter_)
    pg.select_option('#k-status', 'Inaktiv'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 2")
    check('Filter Status „Nur inaktive“: Kunde und Interessent', 'Ruhender Handel' in pg.inner_text('#k-tabelle') and 'Ruhender Interessent' in pg.inner_text('#k-tabelle'))

    def kundenblatt_oeffnen(key):
        """Kunden-Pop-up eines Kunden der Liste im Reiter „Kundenblatt“ öffnen"""
        pg.click(f'#k-tabelle button[data-oeffnen="{key}"]'); pg.wait_for_selector('#dlg-kunde[open]')
        pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden])')

    def popup_schliessen():
        pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
    kundenblatt_oeffnen('keee555555555')
    pille_ = pg.text_content('#kunde-inhalt .crm-ku-stamm .crm-pille')
    check('Kundenblatt eines in der Verwaltung inaktiven Kunden: Hinweis „inaktiv“ neben „Stammdaten“ (für Bildschirmleser „In der Verwaltung inaktiv“)',
          pille_ == 'In der Verwaltung inaktiv' and pg.inner_text('#kunde-inhalt .crm-ku-stamm .crm-pille .sr-only') != '', pille_)
    popup_schliessen()
    pg.select_option('#k-status', 'Interessent'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 2")
    check('Filter Status „Nur Interessenten“ (ohne den inaktiven)', 'Neukunde Grillhaus' in pg.inner_text('#k-tabelle') and 'Ruhender Interessent' not in pg.inner_text('#k-tabelle'))
    kundenblatt_oeffnen(INT['key'])
    st_ = pg.inner_text('#kunde-inhalt .crm-ku-stamm')
    check('Kundenblatt eines Interessenten: rechts „Adresse des Interessenten“ mit „Adresse bearbeiten“, ohne aktiv/inaktiv und ohne „Pflege in der Verwaltung“',
          'Adresse des Interessenten' in st_ and pg.locator('#kunde-inhalt .crm-ku-stamm [data-interessent-bearbeiten]').count() == 1
          and pg.locator('#kunde-inhalt .crm-ku-stamm .crm-pille').count() == 0 and 'Pflege in der Verwaltung' not in st_, st_)
    popup_schliessen()
    pg.select_option('#k-status', 'alle'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 9")
    check('Filter Status „Alle“: Kunden und Interessenten', True)
    pg.select_option('#k-status', 'offen')
    pg.fill('#k-suche', 'küchenchefin'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 1")
    check('Suche findet Ansprechpartner aus dem Kundenblatt', 'Beispiel Catering KG' in pg.inner_text('#k-tabelle'))
    check('Suchfeld behält den Fokus', pg.evaluate("document.activeElement.id") == 'k-suche')
    def suche_eine(q, key):   # die Liste zeichnet verzögert neu: auf genau diesen Kunden warten, nicht nur auf eine Zeile
        pg.fill('#k-suche', q)
        pg.wait_for_function(f"document.querySelectorAll('#k-tabelle tbody tr').length === 1 && !!document.querySelector('#k-tabelle tbody button[data-oeffnen=\"{key}\"]')")
    # Spalte „Kontakt“: jede Nummer steht bei ihrem Besitzer (vorher zwei unabhängige Spalten, Firmennummer neben dem ersten Namen)
    def zelle():
        return pg.evaluate("""() => { const z = document.querySelector('#k-tabelle tbody tr td.kontakt');
      return { zentrale: (z.querySelector('.crm-kontaktzelle > .crm-nr') || {}).textContent || '', person: (z.querySelector('.haupt .person') || {}).textContent || '',
               nr: [...z.querySelectorAll('.haupt .crm-nr')].map((e) => e.textContent), weitere: (z.querySelector('.crm-kontaktzelle > .gedaempft') || {}).textContent || '',
               tel: [...z.querySelectorAll('a[href^="tel:"]')].map((a) => a.getAttribute('href')) }; }""")
    z_ = zelle()
    check('Kontakt: Zentrale, dann der Ansprechpartner mit Funktion und seinen eigenen Nummern (Telefon, Mobil an der Vorwahl erkannt)',
          z_['zentrale'] == 'Zentrale0431 9988 7766' and z_['person'] == 'Clara Koch · Küchenchefin' and z_['nr'] == ['Telefon0431 1111', 'Mobil0170 2222']
          and z_['tel'] == ['tel:043199887766', 'tel:04311111', 'tel:01702222'], z_)
    suche_eine('alpen', 'kddd444444444')
    z_ = zelle()
    check('Kontakt ohne Zentrale: Hauptansprechpartner (erster), Nummer nach der Vorwahl in Viererblöcken („0172 - 630 15 60“ → „0172 6301 560“), weitere als Hinweis',
          z_['zentrale'] == '' and z_['person'] == 'Marc Lischick' and z_['nr'] == ['Mobil0172 6301 560'] and z_['weitere'] == '+2 weitere: Herr Quadt, Ida Inhaberin'
          and z_['tel'] == ['tel:01726301560'], z_)
    wann_ = pg.evaluate('''() => { const s = document.querySelector('#k-tabelle select[data-feld="rhythmus1"]'); s.value = 'Donnerstag - 14-tägig (gerade KW)'; const o = s.selectedOptions[0], st = getComputedStyle(s), c = document.createElement('canvas').getContext('2d');
      c.font = `${st.fontWeight} ${st.fontSize} ${st.fontFamily}`; return [o.text, o.value, Math.ceil(c.measureText(o.text).width), Math.floor(s.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight))]; }''')
    check('„Wann“: gerade und ungerade KW stehen lesbar in der Liste, gespeichert wird weiter der volle Text', wann_[0] == 'Do, gerade KW' and wann_[1] == 'Donnerstag - 14-tägig (gerade KW)' and wann_[2] <= wann_[3], wann_)
    check('Beschriftung „Wiedervorlage 2“ unter „Wann“ in der Liste', pg.text_content('#k-tabelle tbody tr td.wann label.crm-zweit').startswith('Wiedervorlage 2'))
    gespeichert = lambda: pg.expect_response(lambda r: 'action=crm_kunde_save' in r.url)   # noqa: E731 – auf die Antwort warten, nicht auf die Meldung (kann vom vorigen Speichern noch stehen)
    with gespeichert():   # „Monatlich“ ohne Wochentag: kein späteres Ergebnis hängt vom Tag des Testlaufs ab
        pg.select_option('#k-tabelle select[data-feld="rhythmus2"][data-key="kddd444444444"]', 'Monatlich')
    check('„Wiedervorlage 2“ (zweiter Rhythmus) direkt in der Liste gespeichert', dokument('crm-kunden')['eintraege']['kddd444444444'].get('rhythmus2') == 'Monatlich')
    suche_eine('musterfleischerei', 'kaaa111111111')
    z_ = zelle()
    check('Kontakt mit Namen aus den Stammdaten (ohne Nummer): Zentrale, erster Name, „+1 weiterer“', z_['zentrale'] == 'Zentrale040 1234 567'
          and z_['person'] == 'Frau Beispiel' and z_['nr'] == [] and z_['weitere'] == '+1 weiterer: Herr Test', z_)
    angebot_ = lambda key: pg.text_content(f'#k-tabelle tr:has(button[data-oeffnen="{key}"]) td.angebot')   # noqa: E731
    check('Spalte „Angebot“: wirksame Angebote mit Namen (direkt und über die Kundengruppe, einmal)', angebot_('kaaa111111111') == 'Wochenangebot', angebot_('kaaa111111111'))
    zeile_ = pg.inner_text('#k-tabelle tr:has(button[data-oeffnen="kaaa111111111"]) td.kunde')
    check('Kundenzeile: nur Name, Kundennummer und Anschrift (Straße, PLZ, Ort) – keine Kundengruppe, kein Signal-Hinweis (Inhaber 02.12.2026)',
          zeile_.split('\n') == ['Musterfleischerei Nord GmbH', 'KN 900001 · Musterstr. 10, 20095 Hamburg'], zeile_)
    suche_eine('probe markt', 'kccc333333333')
    z_ = zelle()
    check('Zwei Nummern in einem Feld bleiben lesbar wie eingegeben (nicht zu einer Nummer verschmolzen), Durchwahl „8104-12“ bleibt',
          z_['zentrale'] == 'Zentrale0351 8104-12 / 0171 9876543', z_)
    suche_eine('test-gastro', 'kfff666666666')
    check('Kontakt leer: „Kein Ansprechpartner · ergänzen“', pg.text_content('#k-tabelle tbody tr td.kontakt').strip() == 'Kein Ansprechpartner · ergänzen', pg.text_content('#k-tabelle tbody tr td.kontakt'))
    pg.click('#k-tabelle [data-kontakt-ergaenzen="kfff666666666"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('„ergänzen“ öffnet das Kundenblatt und das Fenster „Neuer Ansprechpartner“ (als Hauptansprechpartner vorgewählt)', pg.is_visible('#kunde-inhalt [data-ku-panel="kundenblatt"]')
          and pg.text_content('#kontakt-titel') == 'Neuer Ansprechpartner' and pg.text_content('#kontakt-kunde') == 'Test-Gastro Süd' and pg.is_checked('#kt-haupt'))
    # Vorschlag „Hauptansprechpartner“ (Liste war leer) gilt nach einem Konflikt neu: wer inzwischen eingetragen wurde, bleibt vorn
    st_x, _ = X.call('crm_kunde_save', {'key': 'kfff666666666', 'felder': {'kontakte': [{'name': 'Gerd Gast'}]}, 'vorher': {'kontakte': []}})
    pg.fill('#kt-name', 'Hanna Haupt')
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("document.querySelector('#kontakt-meldung').textContent.includes('inzwischen')")
    check('Konflikt bei leerer Liste: Vorschlag „Hauptansprechpartner“ zurückgenommen, Eingabe bleibt', st_x == 200 and not pg.is_checked('#kt-haupt') and pg.input_value('#kt-name') == 'Hanna Haupt')
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    gast_ = [k['name'] for k in dokument('crm-kunden')['eintraege']['kfff666666666']['kontakte']]
    check('… erneut „Speichern“: neuer Ansprechpartner hinter dem inzwischen eingetragenen', gast_ == ['Gerd Gast', 'Hanna Haupt'], gast_)
    pg.click('#dlg-kunde [data-schliessen]')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open && !document.querySelector('#dlg-kunde').open")
    pg.fill('#k-suche', 'fleischereien nord'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 5")
    check('Suche nach Kundengruppe (Name): alle aktiven Kunden der Gruppe, keine Interessenten – die Gruppe selbst steht nicht in der Zeile',
          'Neukunde Grillhaus' not in pg.inner_text('#k-tabelle') and 'Musterfleischerei Nord' in pg.inner_text('#k-tabelle') and 'Fleischereien Nord' not in pg.inner_text('#k-tabelle'))
    pg.fill('#k-suche', 'KG 5'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 5")
    check('Suche nach Kundengruppe (Nummer „KG 5“)', 'Musterfleischerei Nord' in pg.inner_text('#k-tabelle'))
    check('Suchfeld nennt die Kundengruppe', 'Kundengruppe' in pg.get_attribute('#k-suche', 'placeholder'))
    pg.fill('#k-suche', '')
    pg.select_option('#k-vertreter', '12'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 2")
    check('Filter Vertreter (nur Vertreter 1)', 'Beispiel Catering' in pg.inner_text('#k-tabelle') and 'Neukunde Grillhaus' in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-vertreter', '11'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 3")
    check('Filter Vertreter 11: ohne den Kunden, bei dem er nur Vertreter 2 ist', 'Beispiel Catering' not in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-vertreter', ''); pg.select_option('#k-vertreter2', '11'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 2")
    check('Filter Vertreter 2 getrennt: Kunde (Stammdaten) und Interessent mit Vertreter 2 = 11', 'Beispiel Catering' in pg.inner_text('#k-tabelle') and 'Neukunde Grillhaus' in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-vertreter2', '-'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 5")
    check('Filter „ohne Vertreter 2“', 'Beispiel Catering' not in pg.inner_text('#k-tabelle') and 'Neukunde Grillhaus' not in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-vertreter2', '')
    zeilen_ = lambda: pg.evaluate("[...document.querySelectorAll('#k-tabelle tbody tr')].map((t) => t.innerText)")   # noqa: E731
    pg.select_option('#k-angebot', '-'); pg.wait_for_selector('#k-tabelle td.crm-leer')
    check('Filter Angebot „ohne Angebot“: keine (alle Kunden der Gruppe haben das Wochenangebot, Interessenten zählen nicht)', 'Keine Kunden gefunden.' in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-angebot', 'Wochenangebot'); pg.wait_for_function("document.querySelectorAll('#k-tabelle button[data-oeffnen]').length > 0")
    check('Filter Angebot „Wochenangebot“: Kunden mit dem Angebot, keine Interessenten', pg.locator('#k-tabelle td.kunde .crm-pille.info').count() == 0 and any('Musterfleischerei' in z for z in zeilen_()), zeilen_())
    pg.select_option('#k-angebot', '')
    pg.select_option('#k-wv2', 'Monatlich'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 1 && !!document.querySelector('#k-tabelle button[data-oeffnen=\"kddd444444444\"]')")
    check('Filter Wiedervorlage 2 „Monatlich“', 'Alpen Feinkost' in pg.inner_text('#k-tabelle'))
    pg.select_option('#k-wv2', ''); pg.select_option('#k-wv1', 'Monatlich'); pg.wait_for_selector('#k-tabelle td.crm-leer')
    check('Filter Wiedervorlage 1 „Monatlich“ sucht nur in Wiedervorlage 1 (Alpen Feinkost hat „Monatlich“ nur als Wiedervorlage 2)', 'Keine Kunden gefunden.' in pg.inner_text('#k-tabelle'))
    keys_ = lambda: set(pg.eval_on_selector_all('#k-tabelle button[data-oeffnen]', 'b => b.map((x) => x.dataset.oeffnen)'))   # noqa: E731 – die Liste zeichnet beim Wechsel sofort neu
    def je_wert(sel, werte):   # je Auswahl die angezeigten Kunden, danach wieder „alle“
        out = {}
        for w in werte:
            pg.select_option(sel, w); out[w] = keys_()
        pg.select_option(sel, ''); return out
    pg.select_option('#k-wv1', '')
    alle_ = keys_()
    for sel_, feld_, name_ in (('#k-wv1', 'rhythmus1', 'Wiedervorlage 1'), ('#k-wv2', 'rhythmus2', 'Wiedervorlage 2')):
        mo_ = je_wert(sel_, ('+', '-'))
        mit_ = set(pg.evaluate(f"[...document.querySelectorAll('#k-tabelle tbody tr')].filter((t) => t.querySelector('td.wann select[data-feld={feld_}]').value)"
                               ".map((t) => t.querySelector('button[data-oeffnen]').dataset.oeffnen)"))
        check(f'Filter {name_} „mit“ und „ohne“: genau die Kunden mit bzw. ohne {name_}, zusammen die ganze Liste',
              mo_['+'] == mit_ and mo_['-'] == alle_ - mit_ and mit_ and alle_ - mit_, (mo_, mit_))
    # Termin: Daten mit Grenzfällen setzen (gestern, Sonntag dieser Woche, Montag danach), Seite neu laden, danach zurücksetzen
    heute_ = dt.date.fromisoformat(HEUTE)
    sonntag_ = heute_ + dt.timedelta(days=6 - heute_.weekday())
    termine_ = {'kccc333333333': sonntag_, 'kddd444444444': sonntag_ + dt.timedelta(days=1), 'kfff666666666': heute_ - dt.timedelta(days=1)}
    vorher_ = {k: dokument('crm-kunden')['eintraege'].get(k) or {} for k in termine_}
    for k, d_ in termine_.items():
        assert Bb.call('crm_kunde_save', {'key': k, 'felder': {'naechsterSchritt': 'Termin-Test', 'wiedervorlage': d_.isoformat()}})[0] == 200
    pg.reload(); pg.wait_for_selector('#k-tabelle')
    datum_ = {**{k: dt.date.fromisoformat(HEUTE) for k in ('kaaa111111111', 'kbbb222222222')}, **termine_}
    soll_ = {'ueber': {k for k, d in datum_.items() if d < heute_}, 'wv-heute': {k for k, d in datum_.items() if d == heute_},
             'woche': {k for k, d in datum_.items() if heute_ <= d <= sonntag_}, 'kuenftig': {k for k, d in datum_.items() if d > heute_}, 'ohne': alle_ - set(datum_)}
    ist_ = je_wert('#k-termin', tuple(soll_))
    check('Filter Termin: überfällig (gestern), heute, diese Woche (bis einschließlich Sonntag, nicht der Montag danach), künftig, ohne Termin – je genau die erwarteten Kunden',
          ist_ == soll_ and 'kccc333333333' in ist_['woche'] and 'kddd444444444' not in ist_['woche'] and ist_['ueber'] == {'kfff666666666'}, (ist_, soll_))
    for k, b_ in vorher_.items():
        assert Bb.call('crm_kunde_save', {'key': k, 'felder': {'naechsterSchritt': b_.get('naechsterSchritt', ''), 'wiedervorlage': b_.get('wiedervorlage', '')}})[0] == 200
    pg.reload(); pg.wait_for_selector('#k-tabelle')
    check('Vertreter 2 ohne „Kunden bearbeiten“: bei Kunden nur Text, bei Interessenten Auswahl', pg.locator('#k-tabelle select[data-v2-key="kbbb222222222"]').count() == 0
          and 'Vertreter 2: Vera Vertrieb' in pg.text_content('#k-tabelle tr:has(button[data-oeffnen="kbbb222222222"]) td.vt') and pg.locator(f'#k-tabelle select[data-v2-key="{INT["key"]}"]').count() == 1
          and pg.text_content(f'#k-tabelle label.crm-zweit:has(select[data-v2-key="{INT["key"]}"])').startswith('Vertreter 2'))
    check('Interessent: Angebot „—“ (Angebote gibt es nur für Kunden der Verwaltung)', pg.text_content(f'#k-tabelle tr:has(button[data-oeffnen="{INT["key"]}"]) td.angebot') == '—')
    pg.select_option(f'#k-tabelle select[data-v2-key="{INT["key"]}"]', '12'); pg.wait_for_function("document.querySelector('#crm-toast').textContent === 'Vertreter 2 gespeichert.'")
    check('Vertreter 2 des Interessenten direkt in der Liste gespeichert', next(i for i in dokument('crm-interessenten')['liste'] if i['id'] == INT['key'])['vertreter2'] == '12')
    with gespeichert():
        pg.select_option('#k-tabelle select[data-feld="status"][data-key="kfff666666666"]', 'Inaktiv')
    pg.wait_for_function("document.querySelector('#k-tabelle tr:has(button[data-oeffnen=\"kfff666666666\"])').classList.contains('aus')")
    check('Status direkt in der Liste gespeichert, Zeile gedämpft', dokument('crm-kunden')['eintraege']['kfff666666666']['status'] == 'Inaktiv')
    with gespeichert():
        pg.select_option('#k-tabelle select[data-feld="status"][data-key="kfff666666666"]', 'Aktiv')
    pg.wait_for_function("!document.querySelector('#k-tabelle tr:has(button[data-oeffnen=\"kfff666666666\"])').classList.contains('aus')")
    with gespeichert():
        pg.select_option('#k-tabelle select[data-feld="rhythmus1"][data-key="kfff666666666"]', 'Mittwoch - wöchentlich')
    check('„Wann“ (Rhythmus der Wiedervorlage) direkt in der Liste gespeichert', dokument('crm-kunden')['eintraege']['kfff666666666']['rhythmus1'] == 'Mittwoch - wöchentlich')
    check('Reiter „Pipeline“ entfallen', pg.locator('#crm-tabs [data-tab="pipeline"]').count() == 0)
    sel = pg.locator('#k-tabelle select[data-feld="segment"][data-key="kfff666666666"]')
    with gespeichert():
        sel.select_option('Gastronomie')
    check('Segment direkt in der Tabelle gespeichert', dokument('crm-kunden')['eintraege']['kfff666666666']['segment'] == 'Gastronomie')
    check('1280 px: Kundenliste mit sieben Spalten ohne seitliches Scrollen (auch mit zwei Nummern in einem Feld)',
          pg.evaluate("(() => { const t = document.querySelector('#k-tabelle'); return t.scrollWidth <= t.parentElement.clientWidth + 1; })()"),
          pg.evaluate("[document.querySelector('#k-tabelle').scrollWidth, document.querySelector('#k-tabelle').parentElement.clientWidth, [...document.querySelectorAll('#k-tabelle th')].map((t) => t.offsetWidth)]"))
    pg.screenshot(path=os.path.join(SH, 'crm_kunden_1280.png'), full_page=False)

    # Kunden-Pop-up: Übersicht (Notiz, Verlauf, nächster Schritt, zuletzt gekauft – ohne Umsatzdaten mit Hinweis), Kennzahlen, Kundenblatt
    pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open] [data-ku-panel="uebersicht"]:not([hidden])')
    pg.wait_for_function("document.querySelector('[data-ku-panel=\"uebersicht\"]').textContent.includes('Noch keine Umsatzdaten')")
    check('Pop-up: Reiter Übersicht · Kennzahlen · Kundenblatt (kein Reiter „Verlauf“), Übersicht mit „Neue Notiz“ und Verlauf zuerst (ohne Umsatzdaten mit Hinweis)',
          [t.strip() for t in pg.eval_on_selector_all('#kunde-reiter [data-ku-tab]', 'b => b.map((x) => x.childNodes[0].textContent)')] == ['Übersicht', 'Kennzahlen', 'Kundenblatt']
          and pg.is_visible('#akt-form') and pg.is_visible('.crm-ku-verlauf') and pg.is_hidden('#akt-naechster')
          and 'nächster schritt' in pg.inner_text('[data-ku-panel="uebersicht"]').lower() and 'Angebot nachfassen' in pg.inner_text('[data-ku-panel="uebersicht"]'))
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden])')
    inh = pg.inner_text('#kunde-inhalt')
    check('Kundenblatt: Stammdaten aus der Verwaltung (nur lesend)', '900001' in inh and 'Fleischereien Nord' in inh and 'Vera Vertrieb' in inh and 'Wochenangebot' in inh
          and 'Pflege in der Verwaltung' in inh and pg.locator('#kunde-inhalt .crm-stamm input').count() == 0, inh[:300])
    blatt_felder_ = pg.eval_on_selector_all('#kunde-inhalt [data-blatt]', 'e => e.map((x) => x.dataset.blatt)')
    check('Kundenblatt „Vertrieb“ ohne Potenzial, Nettoverkaufspreis, DB, Ø Bestellmenge, Nächster Schritt und Gesprächsnotiz (Inhaber 03.12.2026), die übrigen zehn Felder bleiben, dazu „Website“ (04.12.2026)',
          sorted(blatt_felder_) == sorted(['segment', 'status', 'rhythmus1', 'rhythmus2', 'anrufStatus', 'anrufAktiv', 'letzterKontakt', 'letzterAuftrag', 'wiedervorlage', 'praeferenz', 'website']),
          blatt_felder_)
    pf_ = '#kunde-inhalt input[data-blatt="praeferenz"]'
    pg.fill(pf_, 'lieber nachmittags'); pg.press(pf_, 'Tab')
    pg.wait_for_function("document.querySelector('#blatt-status').textContent === 'Gespeichert.'")
    blatt_ = dokument('crm-kunden')['eintraege']['kaaa111111111']
    check('Feld beim Verlassen gespeichert; die gestrichenen Werte bleiben gespeichert (GR-006)', blatt_['praeferenz'] == 'lieber nachmittags'
          and blatt_['potenzialKg'] == 120.5 and blatt_['dbKg'] == 1.25 and blatt_['naechsterSchritt'] == 'Angebot nachfassen' and blatt_['notiz'] == 'Bedarf: Kalbsrücken', blatt_)
    pg.fill(pf_, 'x' * 121); pg.press(pf_, 'Tab')   # Grenze des Servers: 120 Zeichen (crm_felder); das Feld selbst hat kein maxlength
    pg.wait_for_function("document.querySelector('#blatt-status').classList.contains('fehler')")
    check('zu lange Eingabe: Hinweis, alter Wert steht wieder im Feld', pg.input_value(pf_) == 'lieber nachmittags'
          and dokument('crm-kunden')['eintraege']['kaaa111111111']['praeferenz'] == 'lieber nachmittags', pg.input_value(pf_))
    # Website (Inhaber 04.12.2026): Feld unter „Kontakt“, rechts in den Stammdaten als Link
    web_, link_sel_ = '#kunde-inhalt input[data-blatt="website"]', '#kunde-inhalt .crm-stamm a[target="_blank"]'
    link_ = lambda: pg.get_attribute(link_sel_, 'href') if pg.locator(link_sel_).count() == 1 else None   # noqa: E731
    check('Website: Feld unter „Kontakt“ vorbelegt, in den Stammdaten als Link (ohne Schema mit https://)', pg.input_value(web_) == 'www.musterfleischerei.example'
          and pg.get_attribute(web_, 'inputmode') == 'url' and link_() == 'https://www.musterfleischerei.example'
          and pg.locator('#kunde-inhalt .crm-vgruppe:has(h4:text-is("Kontakt")) [data-blatt="website"]').count() == 1, (pg.input_value(web_), link_()))
    pg.fill(web_, 'https://musterfleischerei.example/shop'); pg.press(web_, 'Tab')
    pg.wait_for_function("document.querySelector('#blatt-status').textContent === 'Gespeichert.' && document.querySelector('#kunde-inhalt .crm-stamm a[target=\"_blank\"]').getAttribute('href') === 'https://musterfleischerei.example/shop'")
    check('Website geändert: gespeichert, der Link in den Stammdaten folgt sofort (öffnet ohne Verweis auf das CRM)',
          dokument('crm-kunden')['eintraege']['kaaa111111111']['website'] == 'https://musterfleischerei.example/shop' and pg.get_attribute(link_sel_, 'rel') == 'noopener noreferrer')
    pg.fill(web_, 'javascript:alert(1)'); pg.press(web_, 'Tab')
    pg.wait_for_function("document.querySelector('#blatt-status').classList.contains('fehler')")
    check('Website ungültig (javascript:): Hinweis, alter Wert steht wieder im Feld, Link unverändert', pg.input_value(web_) == 'https://musterfleischerei.example/shop'
          and link_() == 'https://musterfleischerei.example/shop' and dokument('crm-kunden')['eintraege']['kaaa111111111']['website'] == 'https://musterfleischerei.example/shop', pg.input_value(web_))
    # neuer Aufbau (Entwurf „CRM Kundenblatt“, Inhaber 03.12.2026): Vertrieb in Gruppen, Stammdaten rechts, Schalter, Abstand zu heute
    def rel_(iso):
        """Abstand eines Datums zu heute wie relTag in crm.js („heute“, „in 3 Tagen“, „vor 5 Tagen“)"""
        if not iso:
            return ''
        t = (dt.date.fromisoformat(iso) - dt.date.fromisoformat(HEUTE)).days
        return {0: 'heute', 1: 'morgen', -1: 'gestern'}.get(t, f'in {t} Tagen' if t > 0 else f'vor {-t} Tagen')
    gruppen_ = pg.eval_on_selector_all('#kunde-inhalt .crm-vgruppe > h4', 'e => e.map((x) => x.textContent)')
    check('Kundenblatt neu: Vertrieb in den Gruppen Einordnung · Anrufen · Termine · Kontakt', gruppen_ == ['Einordnung', 'Anrufen', 'Termine', 'Kontakt'], gruppen_)
    box_ = lambda s: pg.eval_on_selector(s, 'e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }')   # noqa: E731
    haupt_, stamm_ = box_('#kunde-inhalt .crm-ku-blatt > .haupt'), box_('#kunde-inhalt .crm-ku-stamm')
    hinweis_ = pg.text_content('#kunde-inhalt .crm-ku-stamm .crm-pille')
    check('1280 px: Stammdaten rechts neben Vertrieb, Hinweis „aktiv“ statt Feld „In der Verwaltung“', stamm_[0] >= haupt_[2] and abs(stamm_[1] - haupt_[1]) < 2
          and hinweis_ == 'In der Verwaltung aktiv' and 'In der Verwaltung' not in pg.inner_text('#kunde-inhalt .crm-stamm'), (haupt_, stamm_, hinweis_))
    wv_alt_ = dokument('crm-kunden')['eintraege']['kaaa111111111']['wiedervorlage']
    rel_feld_ = lambda n: pg.inner_text(f'#kunde-inhalt input[data-blatt="{n}"] + .crm-relativ')   # noqa: E731
    check('Datum mit Abstand zu heute darunter', rel_feld_('wiedervorlage') == rel_(wv_alt_) != '', (rel_feld_('wiedervorlage'), wv_alt_))
    in_3_ = (dt.date.fromisoformat(HEUTE) + dt.timedelta(days=3)).isoformat()
    pg.fill('#kunde-inhalt input[data-blatt="wiedervorlage"]', in_3_); pg.press('#kunde-inhalt input[data-blatt="wiedervorlage"]', 'Tab')
    pg.wait_for_function("document.querySelector('#kunde-inhalt input[data-blatt=\"wiedervorlage\"] + .crm-relativ').textContent === 'in 3 Tagen'")
    check('Wiedervorlage geändert: gespeichert, darunter „in 3 Tagen“', dokument('crm-kunden')['eintraege']['kaaa111111111']['wiedervorlage'] == in_3_)
    pg.fill('#kunde-inhalt input[data-blatt="wiedervorlage"]', wv_alt_); pg.press('#kunde-inhalt input[data-blatt="wiedervorlage"]', 'Tab')
    pg.wait_for_function(f"document.querySelector('#kunde-inhalt input[data-blatt=\"wiedervorlage\"] + .crm-relativ').textContent === '{rel_(wv_alt_)}'")
    sw_ = '#kunde-inhalt input[data-blatt="anrufAktiv"]'
    sw_text_ = lambda: pg.inner_text('#kunde-inhalt .crm-schalter b')   # noqa: E731
    check('Schalter „In der Wiedervorlage“ statt Auswahl Ja/Nein', pg.is_checked(sw_) and pg.get_attribute(sw_, 'role') == 'switch' and sw_text_() == 'Ja, anrufen', sw_text_())
    pg.click('#kunde-inhalt .crm-schalter > span'); pg.wait_for_function("document.querySelector('#kunde-inhalt .crm-schalter b').textContent === 'Nein'")
    check('Schalter aus: „Aktiv in der Wiedervorlage“ = nein gespeichert', dokument('crm-kunden')['eintraege']['kaaa111111111']['anrufAktiv'] is False and not pg.is_checked(sw_))
    pg.click('#kunde-inhalt .crm-schalter > span'); pg.wait_for_function("document.querySelector('#kunde-inhalt .crm-schalter b').textContent === 'Ja, anrufen'")
    check('Schalter wieder an: gespeichert', dokument('crm-kunden')['eintraege']['kaaa111111111']['anrufAktiv'] is True and pg.is_checked(sw_))
    ablehnen_ = lambda u: 'action=crm_kunde_save' in u   # noqa: E731
    pg.route(ablehnen_, lambda r_: r_.fulfill(status=422, content_type='application/json', body='{"ok": false, "error": "Test: abgelehnt"}'))
    pg.click('#kunde-inhalt .crm-schalter > span'); pg.wait_for_function("document.querySelector('#blatt-status').classList.contains('fehler')")
    check('Schalter: Speichern abgelehnt → Hinweis, Schalter und Text wieder „Ja, anrufen“, nichts gespeichert', pg.is_checked(sw_) and sw_text_() == 'Ja, anrufen'
          and dokument('crm-kunden')['eintraege']['kaaa111111111']['anrufAktiv'] is True, sw_text_())
    pg.unroute(ablehnen_)
    # Ansprechpartner: Karten im Kundenblatt, bearbeitet im Fenster „Ansprechpartner“
    karten = lambda: pg.eval_on_selector_all('#kontakte .crm-kkarte .wer b', 'e => e.map((x) => x.textContent)')   # noqa: E731
    namen = lambda: [k['name'] for k in dokument('crm-kunden')['eintraege']['kaaa111111111'].get('kontakte', [])]   # noqa: E731
    offen = lambda: pg.evaluate("document.querySelector('#dlg-kontakt').open")   # noqa: E731
    check('Kundenblatt: Namen aus den Stammdaten als eigene Karten, „Zentrale“ statt „Telefon“, kein Feld „Ansprechpartner (Stammdaten)“',
          karten() == ['Frau Beispiel', 'Herr Test'] and pg.locator('#kontakte .crm-kkarte .crm-pille:has-text("Stammdaten")').count() == 2
          and 'Zentrale' in pg.inner_text('#kunde-inhalt .crm-stamm') and 'Ansprechpartner (Stammdaten)' not in pg.inner_text('#kunde-inhalt')
          and pg.locator('#kontakte input').count() == 0, karten())
    pg.click('[data-kontakt-neu]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('Fenster „Neuer Ansprechpartner“: der erste im Kundenblatt ist als Hauptansprechpartner vorgewählt, ohne „Entfernen“',
          pg.text_content('#kontakt-titel') == 'Neuer Ansprechpartner' and pg.is_checked('#kt-haupt') and pg.is_hidden('#kt-entfernen'))
    pg.click('#kt-speichern'); pg.wait_for_function("document.querySelector('#kontakt-meldung').textContent !== ''")
    check('ohne Namen: Hinweis im Fenster, nichts gespeichert', 'Namen' in pg.text_content('#kontakt-meldung') and offen() and namen() == [])
    felder_ = pg.eval_on_selector_all('#dlg-kontakt .crm-tel-feld', 'e => e.map((x) => [x.firstChild.textContent.trim(), [...x.querySelectorAll("input")].map((i) => i.id)])')
    check('Fenster: „Telefon 1“ und „Telefon 2“ (statt Telefon/Mobil) je mit eigenem Feld für die Vorwahl, Notizfeld (Inhaber 02.12.2026)',
          felder_ == [['Telefon 1', ['kt-telefon-vw', 'kt-telefon']], ['Telefon 2', ['kt-telefon2-vw', 'kt-telefon2']]] and pg.is_visible('#kt-notiz')
          and 'Mobil' not in pg.inner_text('#dlg-kontakt'), felder_)
    pg.fill('#kt-name', 'Dora Disponentin'); pg.fill('#kt-funktion', 'Disposition')
    for vw_, nr_, meld_, feld_ in (('04a', '555', 'Vorwahl bitte nur aus Ziffern', 'kt-telefon-vw'), ('', '555 66 77', 'Bitte die Vorwahl eintragen', 'kt-telefon-vw'),
                                   ('0176', '', 'Rufnummer zur Vorwahl', 'kt-telefon'), ('0176', '0176 5556677', 'Rufnummer ohne Vorwahl', 'kt-telefon')):
        pg.fill('#kt-telefon-vw', vw_); pg.fill('#kt-telefon', nr_); pg.click('#kt-speichern')
        pg.wait_for_function(f"document.querySelector('#kontakt-meldung').textContent.includes({meld_!r})")
        check(f'Telefon 1 „{vw_}“ / „{nr_}“: Hinweis „{meld_} …“, Fokus im betroffenen Feld, Fenster bleibt offen, nichts gespeichert', offen() and namen() == []
              and pg.evaluate("document.activeElement.id") == feld_, (pg.text_content('#kontakt-meldung'), pg.evaluate("document.activeElement.id")))
    pg.fill('#kt-telefon-vw', '0176'); pg.fill('#kt-telefon', '555 66 77'); pg.fill('#kt-notiz', 'immer gut drauf')
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    d_ = dokument('crm-kunden')['eintraege']['kaaa111111111']['kontakte']
    check('Ansprechpartner angelegt: Vorwahl und Rufnummer als eine Nummer, Mobilnummer bleibt in Telefon 1 (kein Tausch mehr), Notiz',
          d_ == [{'name': 'Dora Disponentin', 'funktion': 'Disposition', 'telefon': '0176 555 66 77', 'telefon2': '', 'email': '', 'notiz': 'immer gut drauf'}], d_)
    k_ = pg.inner_text('#kontakte .crm-kkarte.haupt')
    check('Karte: Hauptansprechpartner mit Funktion, „Mobil 0176 5556 677“ (Viererblöcke, anklickbar), Notiz, Stammdaten-Namen dahinter',
          'Dora Disponentin' in k_ and 'Hauptansprechpartner' in k_ and 'Disposition' in k_ and '0176 5556 677' in k_ and 'Mobil' in k_
          and pg.text_content('#kontakte .crm-kkarte.haupt .crm-kk-notiz') == 'immer gut drauf'
          and pg.get_attribute('#kontakte .crm-kkarte.haupt a[href^="tel:"]', 'href') == 'tel:01765556677' and karten() == ['Dora Disponentin', 'Frau Beispiel', 'Herr Test'], (k_, karten()))
    check('Übersicht: Notiz beim Ansprechpartner', 'immer gut drauf' in pg.text_content('#kunde-inhalt .crm-ku-ap'))
    pg.click('#kontakte [data-kontakt-bearbeiten="0"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('Fenster „bearbeiten“: gespeicherte Nummer wieder in Vorwahl und Rufnummer (in Viererblöcken) geteilt, Notiz da', pg.input_value('#kt-telefon-vw') == '0176'
          and pg.input_value('#kt-telefon') == '5556 677' and pg.input_value('#kt-telefon2-vw') == '' and pg.input_value('#kt-notiz') == 'immer gut drauf',
          [pg.input_value(x) for x in ('#kt-telefon-vw', '#kt-telefon', '#kt-notiz')])
    pg.click('#dlg-kontakt [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    # zweite Sitzung ergänzt inzwischen einen Ansprechpartner: Hinweis im Fenster, Karten mit der neuen Fassung, nichts überschrieben, Eingabe bleibt
    _k = dokument('crm-kunden')['eintraege']['kaaa111111111']['kontakte']
    st_x, _ = X.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'kontakte': _k + [{'name': 'Erik Einkauf'}]}, 'vorher': {'kontakte': _k}})
    pg.click('[data-kontakt-neu]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open"); pg.fill('#kt-name', 'Fritz Fahrer')
    check('zweiter Ansprechpartner: nicht als Hauptansprechpartner vorgewählt', not pg.is_checked('#kt-haupt'))
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("document.querySelector('#kontakt-meldung').textContent.includes('inzwischen')")
    check('Ansprechpartner von anderer Sitzung ergänzt: Hinweis im Fenster, Karten mit der neuen Fassung, nichts überschrieben, Eingabe bleibt',
          st_x == 200 and namen() == ['Dora Disponentin', 'Erik Einkauf'] and karten()[:2] == ['Dora Disponentin', 'Erik Einkauf'] and offen()
          and pg.input_value('#kt-name') == 'Fritz Fahrer' and 'inzwischen' in pg.text_content('#crm-toast'), (st_x, namen(), karten(), pg.text_content('#kontakt-meldung')))
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    check('erneut „Speichern“ übernimmt die Eingabe auf die neue Fassung', namen() == ['Dora Disponentin', 'Erik Einkauf', 'Fritz Fahrer'], namen())
    with gespeichert():
        pg.click('#kontakte [data-kontakt-haupt="2"]')
    pg.wait_for_function("document.querySelector('#kontakte .crm-kkarte.haupt .wer b').textContent === 'Fritz Fahrer'")
    check('Stern „Zum Hauptansprechpartner machen“: Fritz Fahrer an erster Stelle, die übrigen in ihrer Reihenfolge', namen() == ['Fritz Fahrer', 'Dora Disponentin', 'Erik Einkauf']
          and pg.locator('#kontakte [data-kontakt-haupt="0"]').count() == 0, namen())
    pg.click('#kontakte [data-kontakt-bearbeiten="2"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('Fenster „bearbeiten“: Werte von Erik, nicht Hauptansprechpartner, „Entfernen“ sichtbar', pg.text_content('#kontakt-titel') == 'Ansprechpartner bearbeiten'
          and pg.input_value('#kt-name') == 'Erik Einkauf' and not pg.is_checked('#kt-haupt') and pg.is_visible('#kt-entfernen'))
    pg.fill('#kt-telefon-vw', '040'); pg.fill('#kt-telefon', '765 43 - 21'); pg.fill('#kt-telefon2', '0170 / 33 44 55'); pg.fill('#kt-email', 'erik@musterfleischerei.example')
    with gespeichert():
        pg.click('#kt-speichern')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    k_ = pg.inner_text('#kontakte .crm-kkarte:has-text("Erik Einkauf")')
    e_ = next(x for x in dokument('crm-kunden')['eintraege']['kaaa111111111']['kontakte'] if x['name'] == 'Erik Einkauf')
    check('Festnetznummer als „Telefon“ in Viererblöcken („040“ + „765 43 - 21“ → „040 7654 321“); ganze Nummer im Feld Rufnummer geht ohne Vorwahlfeld',
          'Telefon' in k_ and '040 7654 321' in k_ and '0170 3344 55' in k_ and (e_['telefon'], e_['telefon2']) == ('040 765 43 - 21', '0170 / 33 44 55'), (k_, e_))
    mails_ = pg.eval_on_selector_all('#kunde-aktionen .crm-mail .menue a', 'a => a.map((x) => [x.getAttribute("href"), x.querySelector("b").textContent])')
    check('Kopf: Menü „E-Mail“ – allgemeine Adresse und jeder Ansprechpartner mit Adresse öffnen das E-Mail-Programm (mailto:)', mails_ == [['mailto:einkauf@musterfleischerei.example', 'Allgemein'],
          ['mailto:erik@musterfleischerei.example', 'Erik Einkauf']], mails_)
    check('Übersicht: Ansprechpartner nach dem Speichern ohne neues Öffnen aktuell', 'Erik Einkauf' in pg.text_content('#kunde-inhalt .crm-ku-ap'))
    pg.click('#kunde-aktionen .crm-anrufen summary')
    m_ = pg.inner_text('#kunde-aktionen .crm-anrufen .menue')
    check('Kopf: Menü „Anrufen“ – Zentrale und jede Nummer mit Namen und Art (Ansprechpartner ohne Nummer fehlen)', pg.is_visible('#kunde-aktionen .crm-anrufen .menue')
          and 'Zentrale' in m_ and '040 1234 567' in m_ and 'Dora Disponentin' in m_ and 'Mobil' in m_ and '0176 5556 677' in m_ and 'Erik Einkauf' in m_ and '040 7654 321' in m_ and 'Fritz' not in m_
          and pg.locator('#kunde-aktionen .crm-anrufen .menue a').count() == 4, m_)
    pg.screenshot(path=os.path.join(SH, 'crm_anrufen_1280.png'))
    pg.click('#kunde-aktionen .crm-anrufen summary')
    pg.locator('#kontakte').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'crm_kontakte_1280.png'))
    pg.click('#kontakte [data-kontakt-bearbeiten="2"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    pg.screenshot(path=os.path.join(SH, 'crm_kontakt_fenster_1280.png'))
    pg.dblclick('#kt-entfernen')
    check('„Entfernen“ fragt nach (erster Klick ändert nur den Knopf, auch ein Doppelklick bestätigt nicht)', pg.text_content('#kt-entfernen') == 'Wirklich entfernen?' and len(namen()) == 3)
    with gespeichert():
        pg.click('#kt-entfernen')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    check('Ansprechpartner entfernt', namen() == ['Fritz Fahrer', 'Dora Disponentin'], namen())
    check('… Übersicht und Knopf „E-Mail“ folgen: Erik fehlt, nur noch die allgemeine Adresse (direkt als Link)', 'Erik' not in pg.text_content('#kunde-inhalt .crm-ku-ap')
          and pg.locator('#kunde-aktionen .crm-mail .menue').count() == 0 and pg.get_attribute('#kunde-aktionen a.crm-mail', 'href') == 'mailto:einkauf@musterfleischerei.example')
    check('nach dem Speichern: Fokus auf „+ Ansprechpartner“ (die Karten sind neu gezeichnet)', pg.evaluate("document.activeElement.matches('[data-kontakt-neu]')"))
    pg.click('[data-kontakt-neu]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open"); pg.keyboard.press('Escape')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    check('Escape schließt nur das Fenster „Ansprechpartner“, das Kunden-Pop-up bleibt offen', pg.evaluate("document.querySelector('#dlg-kunde').open"))
    pg.click('#kunde-aktionen [data-ku-tab="uebersicht"]'); pg.wait_for_selector('#dlg-kunde[open] [data-ku-panel="uebersicht"]:not([hidden]) #verlauf li')
    check('Knopf „+ Notiz“ im Kopf öffnet die Übersicht mit dem Notizfeld; nächster Schritt und Wiedervorlage klappen auf', pg.evaluate("document.activeElement.id") == 'akt-notiz'
          and pg.is_visible('#akt-naechster') and pg.text_content('#kunde-aktionen .btn.primary').strip() == 'Notiz')
    check('Übersicht: alte Gesprächsnotiz als „Bedarf & Absprachen“ oben im Verlauf, nur zum Lesen (kein Sprung ins Kundenblatt)',
          'Bedarf: Kalbsrücken' in pg.inner_text('#ku-bedarf') and pg.locator('#ku-bedarf button, #ku-bedarf [data-ku-tab]').count() == 0, pg.inner_text('#ku-bedarf'))
    pg.click('[data-akt-art="Besuch"]')
    lang_ = 'Kühlhaus besichtigt.\nBedarf: ' + 'Rinderhüfte, ' * 45 + 'Ende'
    pg.fill('#akt-notiz', lang_); pg.fill('#akt-naechster', 'Preise schicken')
    fr_ = pg.get_attribute('.crm-notiz-schnell button:has-text("Freitag")', 'data-wv'); pg.click('.crm-notiz-schnell button:has-text("Freitag")')
    fr_d = dt.date.fromisoformat(fr_)
    check('Wiedervorlage „Freitag“: der nächste Freitag (heute Freitag: in einer Woche)', fr_d.weekday() == 4 and 1 <= (fr_d - dt.date.today()).days <= 7
          and pg.input_value('#akt-faellig') == fr_, (fr_, pg.input_value('#akt-faellig')))
    pg.click('.crm-notiz-schnell button:has-text("1 Woche")')
    in_7 = (dt.date.today() + dt.timedelta(days=7)).isoformat()
    check('Neue Notiz: Art per Knopf, Wiedervorlage „1 Woche“ setzt das Datum', pg.get_attribute('[data-akt-art="Besuch"]', 'aria-pressed') == 'true'
          and pg.get_attribute('[data-akt-art="Telefonat"]', 'aria-pressed') == 'false' and pg.input_value('#akt-art') == 'Besuch' and pg.input_value('#akt-faellig') == in_7, pg.input_value('#akt-faellig'))
    pg.locator('#akt-form').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'crm_kunde_notiz_1280.png'))
    with pg.expect_response(lambda r: 'action=crm_aktivitaet' in r.url):
        pg.click('#akt-speichern')
    pg.wait_for_function("document.querySelector('#verlauf') && document.querySelector('#verlauf').textContent.includes('Kühlhaus besichtigt')")
    a_ = next(a for a in reversed(dokument('crm-aktivitaeten')['liste']) if a['key'] == 'kaaa111111111')
    v_ = pg.locator('#verlauf li').first.inner_text()
    check('Notiz gespeichert (über 500 Zeichen, mit Absatz), nächster Schritt mit Wiedervorlage; im Verlauf oben mit Art, wer und Wiedervorlage', a_['art'] == 'Besuch' and len(a_['notiz']) > 500
          and a_['notiz'].startswith('Kühlhaus besichtigt.\nBedarf:') and a_['naechster'] == 'Preise schicken' and a_['faellig'] == in_7
          and v_.startswith('Besuch') and 'Bert Bearbeiter' in v_ and 'Kühlhaus besichtigt.\nBedarf:' in v_ and 'Preise schicken' in v_ and 'Wiedervorlage' in v_, (a_, v_[:200]))
    check('Nach dem Speichern: Notizfeld leer und zugeklappt, Nächster Schritt rechts aktualisiert', pg.input_value('#akt-notiz') == '' and pg.is_hidden('#akt-naechster')
          and 'Preise schicken' in pg.inner_text('#ku-schritt'))
    # angefangene Notiz bleibt stehen, wenn „Verschieben“ die Übersicht neu zeichnet; Schließen fragt einmal nach
    pg.fill('#akt-notiz', 'Entwurf: Rückfrage Lieferzeit')
    pg.click('[data-ku-verschieben]'); wv_alt = pg.input_value('#ku-wv'); pg.click('[data-ku-wv-speichern]')
    pg.wait_for_function("document.querySelector('#crm-toast').textContent === 'Wiedervorlage verschoben.' && document.querySelector('#ku-schritt').textContent.includes('Wiedervorlage')")
    pg.wait_for_selector('#verlauf li:not(.crm-leer)')
    check('„Verschieben“: neue Wiedervorlage gespeichert, die angefangene Notiz bleibt im Feld (aufgeklappt)', dokument('crm-kunden')['eintraege']['kaaa111111111']['wiedervorlage'] == wv_alt
          and pg.input_value('#akt-notiz') == 'Entwurf: Rückfrage Lieferzeit' and 'offen' in pg.get_attribute('#akt-form', 'class'), pg.input_value('#akt-notiz'))
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden])')
    pg.screenshot(path=os.path.join(SH, 'crm_kundenblatt_1280.png'), full_page=False)
    pg.locator('#kunde-inhalt .crm-vertrieb').scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(SH, 'crm_kundenblatt_vertrieb_1280.png'), full_page=False)
    pg.click('#dlg-kunde [data-schliessen]')
    pg.wait_for_function("document.querySelector('#crm-toast').textContent.startsWith('Die Notiz ist nicht gespeichert')")
    check('Schließen mit angefangener Notiz: Hinweis, das Pop-up bleibt offen und zeigt die Notiz', pg.evaluate("document.querySelector('#dlg-kunde').open")
          and pg.evaluate("document.activeElement.id") == 'akt-notiz')
    pg.fill('#akt-notiz', '')
    pg.screenshot(path=os.path.join(SH, 'crm_kunde_uebersicht_neu_1280.png'))
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")

    # Kundenliste bleibt nach dem Pop-up stehen (Inhaber 04.12.2026): niedriges Fenster, damit die Tabelle selbst scrollt
    pg.set_viewport_size({'width': 1280, 'height': 520})
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.click('[data-k-chip="alle"]'); pg.fill('#k-suche', ''); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length > 5")
    pg.evaluate("(() => { const r = document.querySelector('#tab-kunden .crm-tabelle-rahmen'); r.scrollTop = r.scrollHeight; })()")
    knopf_ = pg.locator('#k-tabelle tbody tr:last-child [data-oeffnen]'); name_ = knopf_.inner_text()
    knopf_.click(); pg.wait_for_selector('#dlg-kunde[open]')
    vor_ = pg.evaluate("document.querySelector('#tab-kunden .crm-tabelle-rahmen').scrollTop")
    pg.evaluate("document.querySelector('#k-tabelle').dataset.alt = '1'")   # erkennt das Neuzeichnen nach dem Schließen
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#k-tabelle').dataset.alt")
    nach_ = pg.evaluate("document.querySelector('#tab-kunden .crm-tabelle-rahmen').scrollTop")
    check('Kundenliste: nach dem Schließen des Pop-ups an derselben Stelle (Tabelle scrollt), Fokus wieder auf dem Kunden',
          vor_ > 50 and abs(nach_ - vor_) <= 2 and pg.evaluate("document.activeElement.textContent") == name_, (vor_, nach_, name_))
    pg.set_viewport_size({'width': 1280, 'height': 900})

    # Wiedervorlagen – Reiter vorerst ausgeblendet (Inhaber 04.12.2026); die Ansicht bleibt im Code und wird weiter geprüft
    pg.evaluate("document.querySelector('#crm-tabs [data-tab=\"wiedervorlagen\"]').hidden = false")
    pg.click('#crm-tabs button[data-tab="wiedervorlagen"]'); pg.wait_for_selector('#wv-tabelle')
    pg.select_option('#wv-tabelle select[data-feld="rhythmus1"][data-key="kbbb222222222"]', 'Montag - wöchentlich')
    pg.wait_for_function("document.querySelector('#crm-toast').classList.contains('zeigen')")
    st_sel = pg.locator('#wv-tabelle select[data-feld="anrufStatus"][data-key="kbbb222222222"]')
    st_sel.select_option('Erledigt'); pg.wait_for_function("document.querySelector('#wv-tabelle select[data-feld=\"anrufStatus\"][data-key=\"kbbb222222222\"]').className === 'st-Erledigt'")
    e2 = dokument('crm-kunden')['eintraege']['kbbb222222222']
    check('Wiedervorlage: Wann und Erledigt direkt gespeichert, Farbe folgt dem Status', e2['rhythmus1'] == 'Montag - wöchentlich' and e2['anrufStatus'] == 'Erledigt', e2)
    reihen = pg.eval_on_selector_all('#wv-tabelle tbody tr', 'r => r.map(x => x.querySelector(".crm-firma").textContent)')
    check('Reihenfolge bleibt beim Bearbeiten stehen', reihen == pg.eval_on_selector_all('#wv-tabelle tbody tr', 'r => r.map(x => x.querySelector(".crm-firma").textContent)'))
    pg.click('#wv-wann summary'); pg.check('#wv-wann input[value="Dienstag - wöchentlich"]')
    pg.wait_for_function("document.querySelectorAll('#wv-tabelle tbody tr').length === 1")
    check('Filter „Wann“ (Mehrfachauswahl)', 'Musterfleischerei Nord' in pg.inner_text('#wv-tabelle'))
    pg.click('#wv-wann-alle'); pg.click('#wv-wann summary')
    # „Wann“ bedient sich wie jedes Menü: Escape schließt (Fokus zurück), ein Klick daneben ebenso
    pg.click('#wv-wann summary'); pg.wait_for_selector('#wv-wann[open]')
    pg.keyboard.press('Escape'); pg.wait_for_function("!document.querySelector('#wv-wann').open")
    check('Filter „Wann“: Escape schließt die Auswahl, Fokus auf dem Titel', pg.evaluate("document.activeElement.matches('#wv-wann summary')"))
    pg.click('#wv-wann summary'); pg.wait_for_selector('#wv-wann[open]')
    pg.click('.crm-kopf .crm-modul'); pg.wait_for_function("!document.querySelector('#wv-wann').open")
    check('Filter „Wann“: Klick daneben schließt die Auswahl', True)
    pg.select_option('#wv-termin', 'ueber'); pg.wait_for_function("document.querySelector('#wv-tabelle tbody').textContent.includes('Keine Kunden')")
    check('Filter „Wiedervorlage überfällig“ (keine überfälligen)', True)
    pg.select_option('#wv-termin', 'alle')
    pg.screenshot(path=os.path.join(SH, 'crm_wiedervorlagen_1280.png'), full_page=False)

    # Karte, Auswertung
    pg.click('#crm-tabs button[data-tab="karte"]'); pg.wait_for_selector('#km-pts .pt')
    n_pts = pg.locator('#km-pts .pt').count()
    kt = pg.inner_text('#tab-karte')
    check('Karte: deutsche PLZ als Punkte (auch PLZ ohne führende 0), Ausland/ohne PLZ ohne Punkt', n_pts == 5 and pg.locator('#km-pts .pt[data-plz="01067"]').count() == 1
      and '2 ohne Kartenpunkt' in kt, (n_pts, kt[:200]))
    # Genaue Lage aus dem Adressverzeichnis: Hamburg auf Hausnummer genau, München an der Straße, übrige am PLZ-Mittelpunkt
    pt_haus, pt_strasse = '#km-pts .pt[data-plz="a53.55012,9.99018"]', '#km-pts .pt[data-plz="a48.13702,11.57549"]'
    check('Karte: Kunde mit bekannter Anschrift auf Hausnummer genau statt am PLZ-Mittelpunkt',
          pg.locator(pt_haus).count() == 1 and pg.locator('#km-pts .pt[data-plz="20095"]').count() == 0 and pg.locator(pt_strasse).count() == 1)
    check('Karte: Hinweis zur Genauigkeit (Hausnummer, Straße, Postleitzahl) mit Stand des Verzeichnisses',
          '1 auf Hausnummer genau' in kt and '1 an der Straße' in kt and 'am Mittelpunkt der Postleitzahl' in kt and 'OpenStreetMap-Adressverzeichnis' in kt, kt[-400:])
    check('Karte: Stand des Verzeichnisses als deutsches Datum (TT.MM.JJJJ)', re.search(r'\(Stand \d\d\.\d\d\.\d{4}\)', kt) is not None, kt[-200:])
    pg.locator(pt_strasse).dispatch_event('click'); pg.wait_for_selector('#km-pop:not([hidden])')
    check('Karte: Punkt an der Straße ist als solcher gekennzeichnet', 'Hausnummer nicht gefunden' in pg.inner_text('#km-pop') and 'Testgasse 9' in pg.inner_text('#km-pop'))
    pg.locator(pt_haus).dispatch_event('click')
    pg.wait_for_function("document.querySelector('#km-pop').textContent.includes('Musterfleischerei')")
    pop = pg.inner_text('#km-pop')
    check('Karte: Klick zeigt Kunden an der Anschrift', 'Musterfleischerei Nord GmbH' in pop and 'Musterstr. 10' in pop and 'nicht gefunden' not in pop, pop)
    pg.click('#km-pop [data-oeffnen]'); pg.wait_for_selector('#dlg-kunde[open]')
    check('… und öffnet das Kundenblatt', pg.text_content('#kunde-titel') == 'Musterfleischerei Nord GmbH')
    pg.click('#dlg-kunde [data-schliessen]')
    pg.check('#km-nein'); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 6")
    check('Karte: inaktive Kunden zuschaltbar', pg.locator('#km-pts .pt.aus').count() == 1)
    pg.screenshot(path=os.path.join(SH, 'crm_karte_1280.png'), full_page=False)

    # Nielsen-Gebiete (nielsen.json): Zahlen je Gebiet, Filter mit Ausschnitt, Flächen mit Beschriftung
    pg.uncheck('#km-nein'); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 5")
    opt = {o['value']: o['text'] for o in pg.eval_on_selector_all('#km-gebiet option', 'os => os.map((o) => ({ value: o.value, text: o.textContent }))')}
    check('Nielsen: Auswahl mit allen 8 Gebieten und Zahl der Kunden je Gebiet (Dresden VII, München IV, Hamburg/Kiel I)',
          list(opt) == ['', 'I', 'II', 'IIIa', 'IIIb', 'IV', 'V', 'VI', 'VII'] and opt['VII'].endswith('(1)') and opt['IV'].endswith('(1)')
          and int(opt['I'].rsplit('(', 1)[1].rstrip(')')) >= 2 and opt['II'].endswith('(0)'), opt)
    vb_alle = pg.get_attribute('#km-svg', 'viewBox')
    pg.select_option('#km-gebiet', 'VII'); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 1")
    check('Nielsen-Filter VII: nur Kunden des Gebiets, Ausschnitt auf das Gebiet, Gebiet hervorgehoben',
          pg.locator('#km-pts .pt[data-plz="01067"]').count() == 1 and pg.get_attribute('#km-svg', 'viewBox') != vb_alle
          and pg.locator('#km-flaechen path.hervor[data-gebiet="VII"]').count() == 1 and pg.locator('#km-flaechen path').count() == 1)
    pg.locator('#km-pts .pt[data-plz="01067"]').dispatch_event('click'); pg.wait_for_selector('#km-pop:not([hidden])')
    check('Infokarte nennt das Nielsen-Gebiet', 'Nielsen VII · Sachsen, Thüringen' in pg.inner_text('#km-pop'), pg.inner_text('#km-pop'))
    pg.check('#km-gebiete'); pg.wait_for_function("document.querySelectorAll('#km-flaechen path').length === 8")
    gt = pg.text_content('#km-flaechen-text')
    check('Gebiete zeigen: alle 8 Flächen mit Name und Kundenzahl', pg.locator('#km-flaechen-text text').count() == 8 and 'Nielsen VII1 Kunde' in gt and 'Nielsen II0 Kunden' in gt, gt[:200])
    pg.select_option('#km-gebiet', ''); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 5")
    check('Alle Gebiete: wieder alle Punkte, Flächen bleiben eingeschaltet', pg.locator('#km-flaechen path').count() == 8 and pg.is_checked('#km-gebiete'))
    pg.screenshot(path=os.path.join(SH, 'crm_karte_nielsen_1280.png'), full_page=False)
    pg.uncheck('#km-gebiete'); pg.wait_for_function("document.querySelectorAll('#km-flaechen path').length === 0")
    # Kundensuche auf der Karte: Trefferliste, Enter zeigt den Kunden, Filter werden passend gestellt
    pg.fill('#km-suche', 'probe markt'); pg.wait_for_selector('#km-treffer:not([hidden]) .km-treffer-zeile')
    check('Kartensuche: Treffer mit Firma, Kundennummer und Ort', 'Probe Markt Ost' in pg.inner_text('#km-treffer') and 'KN 900003' in pg.inner_text('#km-treffer'), pg.inner_text('#km-treffer'))
    pg.press('#km-suche', 'Enter'); pg.wait_for_selector('#km-pop:not([hidden]) li.treffer')
    check('Kartensuche: Enter zoomt zum Kunden und öffnet die Infokarte mit ihm hervorgehoben', 'Probe Markt Ost' in pg.inner_text('#km-pop li.treffer') and pg.is_hidden('#km-treffer')
          and pg.get_attribute('#km-svg', 'viewBox') != vb_alle)
    pg.select_option('#km-gebiet', 'IV'); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 1")
    pg.fill('#km-suche', 'ruhend'); pg.wait_for_selector('#km-treffer:not([hidden]) .km-treffer-zeile')
    check('Kartensuche findet auch ausgeblendete (inaktive) Kunden', 'inaktiv' in pg.inner_text('#km-treffer'))
    pg.click('#km-treffer .km-treffer-zeile'); pg.wait_for_selector('#km-pop:not([hidden]) li.treffer')
    check('… Auswahl schaltet inaktive Kunden zu und hebt den Gebietsfilter auf', pg.is_checked('#km-nein') and pg.input_value('#km-gebiet') == '' and 'Ruhender Handel' in pg.inner_text('#km-pop li.treffer'))
    pg.fill('#km-suche', 'Alpen'); pg.wait_for_selector('#km-treffer:not([hidden]) .km-treffer-zeile'); pg.press('#km-suche', 'Enter')
    pg.wait_for_selector('#crm-toast.zeigen')
    check('Kartensuche: Kunde ohne Kartenpunkt (Ausland) – Hinweis statt Sprung', 'kein Kartenpunkt' in pg.text_content('#crm-toast'), pg.text_content('#crm-toast'))
    pg.fill('#km-suche', 'gibt es nicht'); pg.wait_for_selector('#km-treffer:not([hidden])')
    check('Kartensuche ohne Treffer: Hinweis', 'Kein Kunde gefunden' in pg.inner_text('#km-treffer'))
    pg.press('#km-suche', 'Escape'); pg.wait_for_selector('#km-treffer', state='hidden')
    pg.fill('#km-suche', ''); pg.uncheck('#km-nein'); pg.wait_for_function("document.querySelectorAll('#km-pts .pt').length === 5")
    pg.click('#crm-tabs button[data-tab="auswertung"]'); pg.wait_for_selector('#tab-auswertung .crm-tabelle')
    aw = pg.inner_text('#tab-auswertung')
    check('Auswertung: Vertreter, ohne Vertreter, Aktivitäten nach Art', 'Vera Vertrieb' in aw and 'Ohne Vertreter' in aw and 'Telefonat' in aw and 'Bestellung' in aw, aw[:400])
    check('Auswertung ohne Potenzial: keine Spalte „DB-Chance“, keine Karte „Wirtschaftliche Auswertung“', 'DB-Chance' not in aw and 'Wirtschaftliche' not in aw and 'Potenzial' not in aw, aw[:400])
    pg.screenshot(path=os.path.join(SH, 'crm_auswertung_1280.png'), full_page=False)
    check('Export-Knopf ohne Exportrecht ausgeblendet', pg.locator('#crm-export').is_hidden())

    # Knopf „Interessent“ der Kundenliste (Inhaber 04.12.2026): legt den Interessenten direkt im CRM an, beim gewählten Vertreter
    # (Fenster von akquise.js); den Reiter „Akquise“ sieht nur, wer „CRM: Master-Cockpit“ hat
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    check('Ohne „Master-Cockpit“: kein Reiter „Akquise“', pg.is_hidden('#crm-tabs button[data-tab="akquise"]'))
    pg.click('[data-neu-interessent]'); pg.wait_for_selector('#dlg-akq-kontakt[open]')
    check('Knopf „Interessent“: Fenster „Neuer Interessent“ mit Hinweis auf die Kundenliste und Wahl des Vertreters, leer, ohne „nur in den Pool“, altes Fenster bleibt zu',
          pg.text_content('#akq-kontakt-titel') == 'Neuer Interessent' and pg.is_visible('#aq-kunden-hinweis') and 'Kundenliste' in pg.text_content('#aq-kunden-hinweis')
          and pg.input_value('#aq-firma') == '' and pg.is_hidden('#aq-pool-zeile') and pg.is_visible('#aq-vertreter') and pg.input_value('#aq-vertreter') == ''
          and not pg.evaluate("document.querySelector('#dlg-interessent').open"), pg.text_content('#aq-kunden-hinweis'))
    pg.fill('#aq-firma', 'Weinkontor Lindenhof'); pg.fill('#aq-plz', '23552'); pg.fill('#aq-ort', 'Lübeck'); pg.fill('#aq-website', 'weinkontor-lindenhof.example')
    pg.select_option('#aq-vertreter', '11')
    pg.screenshot(path=os.path.join(SH, 'crm_kunden_neuer_interessent_1280.png'))
    pg.click('#aq-speichern')
    pg.wait_for_function("document.querySelector('#dlg-kunde').open && document.querySelector('#kunde-titel').textContent === 'Weinkontor Lindenhof'")
    neu_int_ = [x for x in dokument('crm-interessenten')['liste'] if x['firma'] == 'Weinkontor Lindenhof']
    blatt_ = dokument('crm-kunden')['eintraege'].get(neu_int_[0]['id'], {}) if neu_int_ else {}
    check('Knopf „Interessent“: Interessent im CRM beim gewählten Vertreter (nicht in der Akquise), Website im Kundenblatt, Pop-up offen, Reiter bleibt „Kunden“',
          len(neu_int_) == 1 and neu_int_[0]['vertreter'] == '11' and blatt_.get('website') == 'weinkontor-lindenhof.example'
          and not any(x['firma'] == 'Weinkontor Lindenhof' for x in (dokument('crm-akquise') or {'liste': []})['liste'])
          and pg.text_content('#kunde-kicker').startswith('Interessent') and pg.get_attribute('#crm-tabs button[data-tab="kunden"]', 'aria-selected') == 'true'
          and pg.evaluate('location.hash') == '#kunden', (neu_int_, blatt_))
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
    pg.click('[data-neu-interessent]'); pg.wait_for_selector('#dlg-akq-kontakt[open]')
    pg.fill('#aq-firma', 'Weinkontor Lindenhof'); pg.fill('#aq-plz', '23552'); pg.fill('#aq-ort', 'Lübeck'); pg.click('#aq-speichern'); pg.wait_for_selector('#akq-meldung.fehler')
    check('Knopf „Interessent“: dieselbe Firma noch einmal → Hinweis „gibt es schon“, Knopf „Trotzdem anlegen“, nichts angelegt',
          'als Kunden oder Interessenten' in pg.text_content('#akq-meldung') and pg.text_content('#aq-speichern') == 'Trotzdem anlegen'
          and len([x for x in dokument('crm-interessenten')['liste'] if x['firma'] == 'Weinkontor Lindenhof']) == 1, pg.text_content('#akq-meldung'))
    pg.click('#dlg-akq-kontakt [data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-akq-kontakt').open")
    if neu_int_:   # weitere Prüfungen ohne den Interessenten (Zahlen, Export)
        ki_ = dokument('crm-interessenten'); ki_['liste'] = [x for x in ki_['liste'] if x['id'] != neu_int_[0]['id']]; storage_write('crm-interessenten', ki_)
        kb_ = dokument('crm-kunden'); kb_['eintraege'].pop(neu_int_[0]['id'], None); storage_write('crm-kunden', kb_)

    # Detailkarte: Liefert der Server bzw. ein vorgeschaltetes CDN statt des Abschnitts die ganze Kartendatei (Status 200,
    # so am 04.11.2026 über bunny), bleibt die Übersichtskarte und der Abruf wird sofort abgebrochen – sonst liefe ein
    # Download der ganzen Datei (mehrere GB) weiter. WebGL vorgetäuscht, damit die Prüfung überhaupt anfragt.
    pd = ctx.new_page(); warnungen = []
    pd.on('console', lambda m: warnungen.append(m.text) if m.type == 'warning' else None)
    pd.on('pageerror', lambda e: fehler.append(str(e)))
    pd.add_init_script("""(() => {
      const gc = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (art, ...rest) { return /webgl/.test(art) ? {} : gc.call(this, art, ...rest); };
      const f = window.fetch; window.__karte = { aufrufe: 0, abgebrochen: false };
      window.fetch = (url, opt) => {
        if (!String(url).includes('/karte/karte.pmtiles')) return f(url, opt);
        window.__karte.aufrufe++; window.__karte.range = opt && opt.headers && opt.headers.Range;
        if (opt && opt.signal) opt.signal.addEventListener('abort', () => { window.__karte.abgebrochen = true; });
        const strom = new ReadableStream({ pull: (c) => new Promise((ok) => setTimeout(() => { c.enqueue(new Uint8Array(65536)); ok(); }, 5)) });
        return Promise.resolve(new Response(strom, { status: 200, headers: { 'Content-Type': 'application/octet-stream' } }));
      };
    })()""")
    pd.goto(B + '/module/crm/#karte'); pd.wait_for_selector('#km-pts .pt')
    pd.wait_for_function('window.__karte.aufrufe === 1 && window.__karte.abgebrochen')
    check('Detailkarte: ganze Datei statt Abschnitt (Status 200) → Abruf sofort abgebrochen, Übersichtskarte bleibt, Hinweis in der Konsole',
          pd.evaluate('window.__karte.range') == 'bytes=0-6' and pd.locator('#km-detail').count() == 0 and pd.locator('#km-svg').count() == 1
          and any('keine Abschnitte' in w for w in warnungen), warnungen)
    pd.close()
    ctx.close()

    # Nur ansehen: keine Eingabefelder
    ctx, pg = anmelden('verena', 'Leserin-Zugang-1', '198.51.100.3')
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    check('nur ansehen: keine Auswahlfelder, kein „Interessent“, kein „ergänzen“', pg.locator('#k-tabelle select').count() == 0 and pg.locator('[data-neu-interessent]').count() == 0
          and pg.locator('#k-tabelle [data-kontakt-ergaenzen]').count() == 0 and 'Wiedervorlage 2: Monatlich' in pg.text_content('#k-tabelle'))
    pg.click('#k-tabelle button[data-oeffnen="kbbb222222222"]'); pg.wait_for_selector('#dlg-kunde[open]')
    check('nur ansehen: Kundenblatt gesperrt, keine Aktivität', pg.locator('#kunde-inhalt [data-blatt]:not([disabled])').count() == 0 and pg.locator('#akt-form').count() == 0)
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden])')
    check('nur ansehen: Ansprechpartner als Karten mit Nummern, ohne Bearbeiten, Stern und „+ Ansprechpartner“', 'Clara Koch' in pg.inner_text('#kontakte')
          and pg.locator('#kontakte a[href="tel:01702222"]').count() == 1 and pg.locator('#kunde-inhalt [data-kontakt-neu], #kontakte [data-kontakt-bearbeiten], #kontakte [data-kontakt-haupt]').count() == 0)
    ctx.close()

    # Export-Recht, dunkles Design, Handy
    ctx, pg = anmelden('xena', 'Editor-Zugang-77', '198.51.100.5', thema='dark')
    check('Export-Knopf mit Exportrecht', pg.locator('#crm-export').is_visible())
    with pg.expect_download() as dl:
        pg.click('#crm-export')
    check('CSV-Download über die Oberfläche', dl.value.suggested_filename.startswith('CRM_') and dl.value.suggested_filename.endswith('.csv'), dl.value.suggested_filename)
    bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    check('dunkles Design', bg == 'rgb(18, 16, 17)', bg)
    pg.click('#crm-tabs button[data-tab="cockpit"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-klappe')
    pg.screenshot(path=os.path.join(SH, 'crm_cockpit_dunkel_1280.png'), full_page=True)
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.click('#k-tabelle button[data-oeffnen="kddd444444444"]'); pg.wait_for_selector('#dlg-kunde[open]')
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden]) #kontakte .crm-kkarte')
    pg.click('#kunde-aktionen .crm-anrufen summary'); pg.screenshot(path=os.path.join(SH, 'crm_kontakte_dunkel_1280.png'))
    check('dunkel: Menü „Anrufen“ mit allen Nummern (Hauptansprechpartner zuerst), eine ältere ohne Vorwahl wie gespeichert',
          pg.eval_on_selector_all('#kunde-aktionen .crm-anrufen .menue .nr', 'e => e.map((x) => x.textContent)') == ['0172 6301 560', '6301560', '01519 1234 567'])
    pg.click('#kunde-aktionen .crm-anrufen summary')
    quadt_ = lambda: dokument('crm-kunden')['eintraege']['kddd444444444']['kontakte'][1]   # noqa: E731
    pg.click('#kontakte [data-kontakt-bearbeiten="1"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('Altnummer ohne Vorwahl: steht im Fenster unverändert unter Rufnummer', pg.input_value('#kt-telefon-vw') == '' and pg.input_value('#kt-telefon') == '6301560')
    pg.fill('#kt-notiz', '<b>leise</b> sprechen')
    with pg.expect_response(lambda r: 'action=crm_kunde_save' in r.url):
        pg.click('#kt-speichern')
    pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    check('Altnummer ohne Vorwahl: nur die Notiz geändert – speicherbar, die Nummer bleibt, wie sie war (kein „Bitte die Vorwahl eintragen“)',
          quadt_()['telefon'] == '6301560' and quadt_()['notiz'] == '<b>leise</b> sprechen', quadt_())
    check('Notiz mit spitzen Klammern erscheint als Text, nicht als HTML', pg.text_content('#kontakte .crm-kkarte:has-text("Herr Quadt") .crm-kk-notiz') == '<b>leise</b> sprechen'
          and pg.locator('#kontakte .crm-kk-notiz b').count() == 0)
    pg.click('#kontakte [data-kontakt-bearbeiten="1"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    pg.fill('#kt-telefon', '6301561'); pg.click('#kt-speichern')
    pg.wait_for_function("document.querySelector('#kontakt-meldung').textContent.includes('Bitte die Vorwahl eintragen')")
    check('… wird die Altnummer geändert, gilt die Vorwahl wieder', quadt_()['telefon'] == '6301560')
    pg.click('#dlg-kontakt [data-schliessen]')
    ctx.close()

    kt_ = dokument('crm-kunden')['eintraege']['kaaa111111111']['kontakte']
    check('Fritz Fahrer mit E-Mail, vor dem Laden der Seite (Menü „E-Mail“ mit zwei Adressen)', Bb.call('crm_kunde_save', {'key': 'kaaa111111111', 'felder': {'kontakte': [{**kt_[0], 'email': 'fritz@musterfleischerei.example'}] + kt_[1:]},
                                                                          'vorher': {'kontakte': kt_}})[0] == 200)
    ctx, pg = anmelden('bert', 'Bearbeiter-Zugang-1', '198.51.100.4', breite=390)
    breit = pg.evaluate("document.documentElement.scrollWidth")
    check('390 px: Cockpit ohne seitliches Scrollen', breit <= 390, breit)
    pg.screenshot(path=os.path.join(SH, 'crm_cockpit_390.png'), full_page=True)
    pg.goto('about:blank'); pg.goto(B + '/module/crm/#wiedervorlagen'); pg.wait_for_selector('#tab-cockpit .crm-ck-heute')   # voll laden wie von der Startseite (nur Hash ändern lädt nicht neu)
    check('Alte Adresse #wiedervorlagen (Startseite „Wiedervorlagen ansehen“): öffnet das Cockpit mit „Heute dran“',
          pg.get_attribute('#crm-tabs [data-tab="cockpit"]', 'aria-selected') == 'true' and pg.evaluate('location.hash') == '#cockpit' and pg.is_hidden('#crm-tabs [data-tab="wiedervorlagen"]'))
    pg.evaluate("document.querySelector('#crm-tabs [data-tab=\"wiedervorlagen\"]').hidden = false")   # ausgeblendete Ansicht weiter prüfen
    pg.click('#crm-tabs button[data-tab="wiedervorlagen"]'); pg.wait_for_selector('#wv-tabelle')
    check('390 px: Wiedervorlagen ohne seitliches Scrollen der Seite', pg.evaluate("document.documentElement.scrollWidth") <= 390)
    check('390 px: Wiedervorlagen als Karten – nichts abgeschnitten oder innen seitlich verschoben', pg.is_hidden('#wv-tabelle thead')
          and pg.evaluate("[...document.querySelectorAll('#wv-tabelle tbody tr')].every((t) => t.scrollWidth <= t.clientWidth + 1 && getComputedStyle(t).display === 'grid')")
          and pg.evaluate("document.querySelector('#wv-rahmen').scrollWidth <= document.querySelector('#wv-rahmen').clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'crm_wiedervorlagen_390.png'), full_page=False)
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.fill('#k-suche', 'fleischereien'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 5")
    check('390 px: Kunden mit Kundengruppe ohne seitliches Scrollen der Seite', pg.evaluate("document.documentElement.scrollWidth") <= 390)
    check('390 px: Kundenliste als Karten (Firma, Vertreter, Angebot, Kategorie, Status, Wiedervorlage) ohne inneres Seitwärtsscrollen', pg.is_hidden('#k-tabelle thead')
          and pg.evaluate("[...document.querySelectorAll('#k-tabelle tbody tr')].every((t) => t.scrollWidth <= t.clientWidth + 1 && getComputedStyle(t).display === 'grid')")
          and pg.evaluate("document.querySelector('#k-tabelle').scrollWidth <= document.querySelector('#k-tabelle').parentElement.clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'crm_kunden_390.png'), full_page=False)
    pg.fill('#k-suche', ''); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length > 5")
    # 390 px: die Seite scrollt (Karten) – nach dem Pop-up an derselben Stelle (Inhaber 04.12.2026)
    pg.set_viewport_size({'width': 390, 'height': 500})   # niedriges Fenster: die Liste ist sicher länger als der Bildschirm
    pg.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
    knopf_ = pg.locator('#k-tabelle tbody tr:last-child [data-oeffnen]'); knopf_.click(); pg.wait_for_selector('#dlg-kunde[open]')
    vor_ = pg.evaluate('scrollY'); pg.evaluate("document.querySelector('#k-tabelle').dataset.alt = '1'")
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_function("!document.querySelector('#k-tabelle').dataset.alt")
    check('390 px: Kundenliste nach dem Pop-up an derselben Stelle (Seite scrollt)', vor_ > 100 and abs(pg.evaluate('scrollY') - vor_) <= 2, (vor_, pg.evaluate('scrollY')))
    pg.set_viewport_size({'width': 390, 'height': 900}); pg.evaluate('scrollTo(0, 0)')
    check('5 weitere Aktivitäten angelegt', all(Bb.call('crm_aktivitaet', {'key': 'kaaa111111111', 'art': 'Telefonat', 'notiz': f'Rückruf {i_ + 1}'})[0] == 200 for i_ in range(5)))
    n_akt = sum(1 for a in dokument('crm-aktivitaeten')['liste'] if a['key'] == 'kaaa111111111')
    pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open] [data-ku-panel="uebersicht"]:not([hidden])')
    pg.wait_for_selector('#verlauf-mehr:not([hidden])')
    check('Verlauf: die neuesten 5, „Ältere anzeigen“ mit der Zahl der übrigen', pg.locator('#verlauf li').count() == 5 and 'Rückruf' in pg.locator('#verlauf li').first.inner_text()
          and pg.text_content('#verlauf-mehr') == f'Ältere anzeigen · {n_akt - 5} weitere', (n_akt, pg.text_content('#verlauf-mehr')))
    pg.click('#verlauf-mehr'); pg.wait_for_function(f"document.querySelectorAll('#verlauf li').length === {n_akt}")
    check('… „Ältere anzeigen“ zeigt alle, der Knopf verschwindet', pg.is_hidden('#verlauf-mehr'))
    pg.click('#akt-notiz'); pg.wait_for_selector('#akt-naechster')
    check('390 px: Übersicht mit offener „Neue Notiz“ passt in die Breite (Arten umbrechend, Wiedervorlage untereinander)',
          pg.evaluate("document.querySelector('#dlg-kunde').scrollWidth <= document.querySelector('#dlg-kunde').clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'crm_kunde_notiz_390.png'), full_page=False)
    pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.wait_for_selector('#kunde-inhalt [data-ku-panel="kundenblatt"]:not([hidden])')
    check('390 px: Kundenblatt passt in die Breite, Stammdaten unter Vertrieb und Ansprechpartnern, Gruppenname über den Feldern',
          pg.evaluate("document.querySelector('#dlg-kunde').scrollWidth <= document.querySelector('#dlg-kunde').clientWidth + 1")
          and pg.evaluate("document.querySelector('#kunde-inhalt .crm-ku-stamm').getBoundingClientRect().top >= document.querySelector('#kunde-inhalt .crm-ku-blatt > .haupt').getBoundingClientRect().bottom")
          and pg.evaluate("(() => { const g = document.querySelector('#kunde-inhalt .crm-vgruppe'); return g.querySelector('h4').getBoundingClientRect().bottom <= g.querySelector('label').getBoundingClientRect().top; })()"))
    pg.screenshot(path=os.path.join(SH, 'crm_kundenblatt_390.png'), full_page=False)
    pg.locator('#kontakte').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'crm_kontakte_390.png'), full_page=False)
    pg.click('#kunde-aktionen .crm-anrufen summary')
    check('390 px: Menü „Anrufen“ ganz im Bild', pg.evaluate("(() => { const r = document.querySelector('#kunde-aktionen .crm-anrufen .menue').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; })()"))
    pg.screenshot(path=os.path.join(SH, 'crm_anrufen_390.png'), full_page=False)
    pg.click('#kunde-aktionen .crm-anrufen summary')
    pg.click('#kunde-aktionen .crm-mail summary')
    check('390 px: Menü „E-Mail“ ganz im Bild, zwei Adressen', pg.locator('#kunde-aktionen .crm-mail .menue a').count() == 2
          and pg.evaluate("(() => { const r = document.querySelector('#kunde-aktionen .crm-mail .menue').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; })()"))
    pg.screenshot(path=os.path.join(SH, 'crm_mail_390.png'), full_page=False)
    pg.click('#kunde-aktionen .crm-mail summary')
    pg.click('#kontakte [data-kontakt-bearbeiten="0"]'); pg.wait_for_function("document.querySelector('#dlg-kontakt').open")
    check('390 px: Fenster „Ansprechpartner“ ohne seitliches Scrollen', pg.evaluate("document.querySelector('#dlg-kontakt').scrollWidth <= document.querySelector('#dlg-kontakt').clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'crm_kontakt_fenster_390.png'), full_page=False)
    pg.click('#dlg-kontakt button.btn[data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-kontakt').open")
    pg.click('#dlg-kunde [data-schliessen]')
    pg.click('#crm-tabs button[data-tab="karte"]'); pg.wait_for_selector('#km-pts .pt')
    pg.screenshot(path=os.path.join(SH, 'crm_karte_390.png'), full_page=False)
    ctx.close()

    # Datum tippen, verspätete Antworten (R2A-22, R2A-29, R2A-30)
    ctx, pg = anmelden('bert', 'Bearbeiter-Zugang-1', '198.51.100.4')
    KA_, KB_ = 'kaaa111111111', 'kbbb222222222'
    zeile_ = lambda k_: f'#k-tabelle button.crm-firma[data-oeffnen="{k_}"]'   # noqa: E731
    pg.wait_for_selector(zeile_(KA_))
    blatt_ = lambda k_: dokument('crm-kunden')['eintraege'].get(k_, {})   # noqa: E731
    name_ = {k_: pg.inner_text(zeile_(k_)) for k_ in (KA_, KB_)}
    anfragen_ = []
    pg.on('request', lambda x: anfragen_.append(x.post_data_json['felder']) if 'crm_kunde_save' in x.url else None)
    wv_ = '[data-blatt="wiedervorlage"]'
    pg.click(zeile_(KA_)); pg.wait_for_selector('#dlg-kunde[open]'); pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    vor_ = blatt_(KA_).get('wiedervorlage', '')
    pg.evaluate("(x) => { document.querySelector('#kunde-inhalt [data-blatt=wiedervorlage]').value = x; }", HEUTE[:4] + '-01-15')
    jahr_ = str(int(HEUTE[:4]) + 1)

    def jahr_tippen(text_):   # das Jahr steht im Feld an letzter Stelle
        pg.focus('#kunde-inhalt ' + wv_); pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); pg.keyboard.type(text_, delay=40)
        pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    jahr_tippen(jahr_[:3])
    check('Jahr halb getippt: nichts gespeichert, keine Fehlermeldung', not anfragen_ and pg.input_value('#kunde-inhalt ' + wv_).startswith('0') and pg.text_content('#blatt-status') == ''
          and pg.locator('#crm-toast.zeigen.fehler').count() == 0, (anfragen_, pg.input_value('#kunde-inhalt ' + wv_)))
    pg.keyboard.type(jahr_[3:]); pg.wait_for_function("document.querySelector('#blatt-status').textContent === 'Gespeichert.'")
    check('… Jahr vollständig: einmal gespeichert', [x['wiedervorlage'] for x in anfragen_] == [jahr_ + '-01-15'] and blatt_(KA_)['wiedervorlage'] == jahr_ + '-01-15', anfragen_)
    jahr_tippen('27'); pg.focus('[data-blatt="website"]')
    check('Zweistelliges Jahr und Feld verlassen: Hinweis, Feld zeigt wieder den gespeicherten Tag', 'Jahr vierstellig' in pg.text_content('#blatt-status') and len(anfragen_) == 1
          and pg.input_value('#kunde-inhalt ' + wv_) == jahr_ + '-01-15', (pg.text_content('#blatt-status'), pg.input_value('#kunde-inhalt ' + wv_)))
    pg.fill('#kunde-inhalt ' + wv_, vor_)
    pg.wait_for_function("(v) => document.querySelector('#blatt-status').textContent === 'Gespeichert.' && document.querySelector('#kunde-inhalt [data-blatt=wiedervorlage]').value === v", arg=vor_)

    def halte_an(aktion):
        halten = []
        pg.route(f'**/api/?action={aktion}', lambda x: halten.append(x))
        return halten

    def weiter(halten, aktion):
        with pg.expect_response(f'**/api/?action={aktion}'):
            halten[0].continue_()
        pg.unroute(f'**/api/?action={aktion}')
        pg.evaluate("() => new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)))")
    # Website beim ersten Kunden geändert, Antwort kommt beim zweiten: dessen Stammdaten bleiben
    halten_ = halte_an('crm_kunde_save')
    pg.fill('[data-blatt="website"]', 'https://nord.example'); pg.press('[data-blatt="website"]', 'Tab')
    pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#dlg-kunde', state='hidden')
    pg.click(zeile_(KB_)); pg.wait_for_selector('#dlg-kunde[open]'); pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]')
    stamm_, status_ = pg.inner_text('#kunde-inhalt .crm-stamm'), pg.text_content('#blatt-status')
    weiter(halten_, 'crm_kunde_save')
    check('Kundenwechsel beim Speichern im Kundenblatt: Stammdaten bleiben die des offenen Kunden', pg.inner_text('#kunde-inhalt .crm-stamm') == stamm_ and pg.text_content('#blatt-status') == status_
          and blatt_(KA_).get('website') == 'https://nord.example', (pg.text_content('#blatt-status'), blatt_(KA_).get('website'), pg.inner_text('#kunde-inhalt .crm-stamm'), stamm_))
    # Notiz gespeichert, Fenster geschlossen bzw. nächster Kunde offen
    pg.click('#kunde-reiter [data-ku-tab="uebersicht"]')
    halten_ = halte_an('crm_aktivitaet')
    pg.fill('#akt-notiz', 'Notiz beim Schließen'); pg.click('#akt-speichern')
    pg.click('#dlg-kunde [data-schliessen]'); pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#dlg-kunde', state='hidden')
    weiter(halten_, 'crm_aktivitaet'); pg.wait_for_function("document.querySelector('#crm-toast').textContent === 'Notiz gespeichert.'")
    check('Notiz gespeichert, Fenster schon geschlossen: es geht nicht wieder auf', pg.is_hidden('#dlg-kunde'))
    halten_ = halte_an('crm_aktivitaet')
    pg.click(zeile_(KB_)); pg.wait_for_selector('#dlg-kunde[open]'); pg.fill('#akt-notiz', 'Notiz vor dem Wechsel'); pg.click('#akt-speichern')
    pg.click('#dlg-kunde [data-schliessen]'); pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#dlg-kunde', state='hidden')
    pg.click(zeile_(KA_)); pg.wait_for_selector('#dlg-kunde[open]'); pg.fill('#akt-notiz', 'Entwurf beim nächsten Kunden')
    weiter(halten_, 'crm_aktivitaet')
    check('… nächster Kunde offen: er bleibt offen, sein Entwurf auch', pg.text_content('#kunde-titel') == name_[KA_] and pg.input_value('#akt-notiz') == 'Entwurf beim nächsten Kunden', (pg.text_content('#kunde-titel'), pg.input_value('#akt-notiz')))
    pg.fill('#akt-notiz', ''); pg.click('#kunde-reiter [data-ku-tab="kundenblatt"]'); pg.fill('[data-blatt="website"]', ''); pg.press('[data-blatt="website"]', 'Tab')
    pg.wait_for_function("document.querySelector('#blatt-status').textContent === 'Gespeichert.'")
    ctx.close()

    # Verwaltung → Kunden: Abschnitt „Vertrieb (CRM)“ im Kunden-Dialog
    ctx = br.new_context(viewport={'width': 1440, 'height': 950}, extra_http_headers={'X-Forwarded-For': '198.51.100.2'}, locale='de-DE', timezone_id='Europe/Berlin')
    pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
    pg.click('#vt-kunden'); pg.wait_for_selector('#k-list tr[data-kid]')
    pg.click('#k-list tr[data-kid="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open] [name="crm-rhythmus1"]')
    check('Verwaltung: Kunden-Dialog zeigt Segment, Wann und Wann 2 aus dem CRM', pg.input_value('#kunde-body [name="crm-segment"]') == 'Fleischerei'
          and pg.input_value('#kunde-body [name="crm-rhythmus1"]') == 'Dienstag - wöchentlich' and pg.input_value('#kunde-body [name="crm-rhythmus2"]') == ''
          and 'Vertrieb (CRM)' in pg.text_content('#kunde-body'), [pg.input_value(f'#kunde-body [name="crm-{f_}"]') for f_ in ('segment', 'rhythmus1', 'rhythmus2')])
    pg.locator('#kunde-body fieldset:has-text("Vertrieb (CRM)")').screenshot(path=os.path.join(SH, 'crm_verwaltung_vertrieb_1440.png'))
    pg.select_option('#kunde-body [name="crm-rhythmus2"]', 'Donnerstag - 14-tägig (gerade KW)'); pg.click('#kunde-body [type=submit]')
    pg.wait_for_function("!document.querySelector('#dlg-kunde').open")
    check('Verwaltung: Wann 2 im Kunden-Dialog gespeichert (Kundenblatt des CRM)', dokument('crm-kunden')['eintraege']['kaaa111111111'].get('rhythmus2') == 'Donnerstag - 14-tägig (gerade KW)')
    ctx.close()
    br.close()

# ── Kachel „MHD-Ware“ im Cockpit (statt des Reiters, Inhaber 01.12.2026): MHD-Liste des Bestands und Käufer aus den Umsatzdaten ──
heute_d = dt.date.today()
tag = lambda n: (heute_d + dt.timedelta(days=n)).isoformat()   # noqa: E731
st, r = A.call('stock_import', {'date': heute_d.isoformat(), 'source': 'Test-MHD.xls', 'articles': [
    {'code': '700001', 'name': 'Test Abgelaufen', 'kg': 40.0, 'mhd': tag(-2), 'mhdKg': 15.5, 'lots': []},
    {'code': '700002', 'name': 'Test Bald <b>fett</b>', 'kg': 120.25, 'mhd': tag(3), 'mhdKg': 60.0, 'lots': []},
    {'code': '700003', 'name': 'Test Zwei Wochen', 'kg': 80.0, 'mhd': tag(10), 'mhdKg': 80.0, 'lots': []},
    {'code': '700004', 'name': 'Test Später', 'kg': 300.0, 'mhd': tag(30), 'mhdKg': 300.0, 'lots': []}], 'incoming': []})
check('MHD-Ware: Bestand mit MHD relativ zu heute übernommen', st == 200, r)
# Umsatzzeilen [Tag, Kunde, Artikel, Kolli, Menge (Tausendstel), Umsatz (Cent), EK, Umsatz mit EK, Positionen, berechnet]
ROH = [(-10, '900001', '700002', 50000, 1), (-40, '900001', '700002', 30000, 1), (-70, '900001', '700002', 20000, 1), (-10, '900001', '700002', 3000, 0),
       (-20, '900002', '700002', 10000, 1), (-15, '900002', '700002', -2000, 1), (-120, '900003', '700002', 5000, 1), (-5, '999999', '700002', 7000, 1),
       (-3, '900003', '700001', 4000, 1), (-8, '900002', '40100', 9000, 1), (-200, '900001', '700003', 1000, 1)]
MON = {}
for d_, k_, a_, m_, b_ in ROH:
    t_ = heute_d + dt.timedelta(days=d_)
    MON.setdefault(t_.strftime('%Y-%m'), []).append([t_.day, k_, a_, 1, m_, 123456 if b_ else 0, 0, 0, 1, b_])
if not storage_sqlite():
    os.makedirs(os.path.join(os.environ['UDATA'], 'controlling-umsatzdaten'), exist_ok=True)
for m_, z_ in MON.items():
    z_.sort(key=lambda r_: (r_[0], r_[1], r_[2], r_[9]))
    storage_write('controlling-umsatzdaten/' + m_, {'monat': m_, 'hash': '0' * 64, 'zeilen': z_})
storage_write('controlling-umsatzdaten', {'rev': 1, 'monate': {m_: {'hash': '0' * 64, 'zeilen': len(z_), 'ersterTag': z_[0][0], 'letzterTag': z_[-1][0]} for m_, z_ in sorted(MON.items())},
                                          'kunden': ['900001', '900002', '900003', '999999'], 'artikel': ['40100', '700001', '700002', '700003'], 'importe': []})
for u, n, r_, p_, extra in (('mia', 'Mia MHD', 'viewer', 'Mhd-Zugang-41', {'grant': ['crm.sehen', 'crm.mhd_ware']}),
                            ('max', 'Max Vertrieb', 'editor', 'Weg-Kennwort-42', {'grant': ['crm.bearbeiten', 'crm.mhd_ware']})):
    st, r = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r_, 'active': True, 'password': p_, 'mustChange': False, **extra})
    assert st == 200, r
MIA = Client('198.51.100.21'); MIA.call('login', {'username': 'mia', 'password': 'Mhd-Zugang-41'})
MAX = Client('198.51.100.22'); MAX.call('login', {'username': 'max', 'password': 'Weg-Kennwort-42'})
katalog = {x['key']: x for x in A.call('rechte')[1].get('catalog', [])}
check('Recht „CRM: MHD-Ware“ im Katalog (ohne Standardrolle, setzt CRM ansehen voraus)', katalog.get('crm.mhd_ware', {}).get('default') == [] and katalog['crm.mhd_ware'].get('requires') == ['crm.sehen'], katalog.get('crm.mhd_ware'))
st, r = A.call('user_save', {'id': '', 'name': 'Mona Zwölf', 'username': 'mona', 'role': 'viewer', 'active': True, 'password': 'Mhd-Zugang-12', 'mustChange': False,
                             'grant': ['crm.sehen', 'crm.mhd_ware'], 'vertreter': '12'})
assert st == 200, r
MONA = Client('198.51.100.23'); MONA.call('login', {'username': 'mona', 'password': 'Mhd-Zugang-12'})
for wer, cl in (('nur CRM ansehen', V), ('CRM bearbeiten ohne MHD-Ware', Bb)):
    st, c = cl.call('crm_cockpit')
    check(f'Cockpit {wer}: keine MHD-Daten', st == 200 and 'mhd' not in c, (st, list(c)))
check('Reiter-Aktionen crm_mhd und crm_mhd_kaeufer entfernt', MIA.call('crm_mhd')[0] != 200 and MIA.call('crm_mhd_kaeufer&artikel=700002')[0] != 200)
st, c = MIA.call('crm_cockpit')
m = c.get('mhd') or {}
kd = {x['key']: x['artikel'] for x in m.get('kunden', [])}
check('MHD-Kachel ohne Vertreter (Ansicht „ohne“): alle Kunden, dringendstes MHD zuerst, dann mehr Käufe', st == 200 and c['ansicht'] == 'ohne'
      and [x['key'] for x in m['kunden']] == ['kccc333333333', 'kaaa111111111', 'kbbb222222222'], m.get('kunden'))
check('MHD-Kachel: je Kunde seine Artikel mit Käufen (Liefertage) und letztem Kauf, nur 3 Monate, ohne Kunden ohne Stammsatz',
      kd['kaaa111111111'] == [{'code': '700002', 'kaeufe': 3, 'zuletzt': tag(-10)}] and kd['kbbb222222222'] == [{'code': '700002', 'kaeufe': 1, 'zuletzt': tag(-20)}]
      and kd['kccc333333333'] == [{'code': '700001', 'kaeufe': 1, 'zuletzt': tag(-3)}] and m['von'] > tag(-100) and m['bis'] == heute_d.isoformat(), kd)
check('MHD-Kachel: Artikel der MHD-Liste mit MHD und Stufe', [(a_['code'], a_['stufe'], a_['mhd']) for a_ in m['artikel']]
      == [('700001', 'abgelaufen', tag(-2)), ('700002', '0-4', tag(3)), ('700003', '8-14', tag(10))], m.get('artikel'))
check('MHD-Kachel ohne Preise, Beträge und Mengen', '123456' not in json.dumps(m) and 'preis' not in json.dumps(m) and 'menge' not in json.dumps(m) and 'mhdKg' not in json.dumps(m))
st, c = MONA.call('crm_cockpit')
check('MHD-Kachel je Vertreter: nur Kunden der Ansicht (Vertreter oder Vertreter 2)', st == 200 and c['ansicht'] == 'vertreter'
      and [x['key'] for x in c['mhd']['kunden']] == ['kbbb222222222'], c.get('mhd', {}).get('kunden'))
check('MHD-Kachel im Master-Cockpit: alle Kunden', [x['key'] for x in A.call('crm_cockpit&vertreter=alle')[1]['mhd']['kunden']] == ['kccc333333333', 'kaaa111111111', 'kbbb222222222'])
WV = {'artikel': '700002', 'kunden': ['kccc333333333', 'kfff666666666'], 'datum': tag(2)}
check('Wiedervorlage: nur mit CRM bearbeiten → 403', MIA.call('crm_mhd_wiedervorlage', WV)[0] == 403)
check('Wiedervorlage: nur mit MHD-Ware → 403', Bb.call('crm_mhd_wiedervorlage', WV)[0] == 403)
Bb.call('crm_kunde_save', {'key': 'kfff666666666', 'felder': {'naechsterSchritt': 'Rückruf', 'wiedervorlage': tag(1)}})
st, r = MAX.call('crm_mhd_wiedervorlage', WV)
blatt = (dokument('crm-kunden') or {}).get('eintraege', {})
soll = f'MHD-Ware anbieten: Test Bald <b>fett</b> (700002), MHD {tag(3)[8:10]}.{tag(3)[5:7]}.'
check('Wiedervorlage angelegt: Text vom Server (Artikel, Nummer, MHD), Datum', st == 200 and r['anzahl'] == 2 and blatt['kccc333333333']['naechsterSchritt'] == soll
      and blatt['kccc333333333']['wiedervorlage'] == tag(2) and len(r['kunden']) == 2, (st, r.get('error'), blatt.get('kccc333333333')))
check('Wiedervorlage: bestehender Schritt bleibt dahinter, frühere Wiedervorlage bleibt', blatt['kfff666666666']['naechsterSchritt'] == soll + ' · Rückruf'
      and blatt['kfff666666666']['wiedervorlage'] == tag(1), blatt.get('kfff666666666'))
akt = lambda key: [a_ for a_ in dokument('crm-aktivitaeten')['liste'] if a_['key'] == key and a_['notiz'] == soll]   # noqa: E731
check('Wiedervorlage: Notiz im Verlauf mit Schnappschuss (Firma, Nummer), letzter Kontakt unverändert', len(akt('kccc333333333')) == 1 and akt('kccc333333333')[0]['art'] == 'Notiz'
      and akt('kccc333333333')[0]['nr'] == '900003' and akt('kccc333333333')[0]['firma'] == 'Probe Markt Ost' and not blatt['kccc333333333'].get('letzterKontakt'), akt('kccc333333333'))
check('… die Notiz der Wiedervorlage ist kein Kontakt: Kunde nicht unter „Heute schon Kontakt“', 'kccc333333333' not in MAX.call('crm_start')[1]['heuteKontakt'])
MAX.call('crm_mhd_wiedervorlage', WV)
blatt = dokument('crm-kunden')['eintraege']
check('Wiedervorlage erneut: Schritt und Notiz nicht doppelt', blatt['kfff666666666']['naechsterSchritt'] == soll + ' · Rückruf' and blatt['kccc333333333']['naechsterSchritt'] == soll
      and len(akt('kccc333333333')) == 1 and len(akt('kfff666666666')) == 1)
lang = 'Langer eigener Schritt ' + 'x' * 120
Bb.call('crm_kunde_save', {'key': 'kddd444444444', 'felder': {'naechsterSchritt': lang}})
st, r = MAX.call('crm_mhd_wiedervorlage', {**WV, 'kunden': ['kddd444444444'], 'datum': tag(5)})
blatt = dokument('crm-kunden')['eintraege']
check('Wiedervorlage: langer eigener Schritt bleibt ungekürzt, Hinweis steht im Verlauf', st == 200 and blatt['kddd444444444']['naechsterSchritt'] == lang
      and blatt['kddd444444444']['wiedervorlage'] == tag(5) and len(akt('kddd444444444')) == 1, (st, blatt.get('kddd444444444')))
st, r = MAX.call('crm_mhd_wiedervorlage', {**WV, 'kunden': ['kfff666666666'], 'datum': tag(0)})
blatt = dokument('crm-kunden')['eintraege']
eintrag = [e for e in (dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or []) if e.get('s') == 'CRM: Wiedervorlage für MHD-Ware (1 Kunde)'][-1:]
check('Wiedervorlage früher: Datum vorgezogen, alter Wert im Protokoll', st == 200 and blatt['kfff666666666']['wiedervorlage'] == tag(0)
      and any(x.get('f') == 'Wiedervorlage am' and x.get('from') == tag(1) and x.get('to') == tag(0) for x in (eintrag[0].get('d', []) if eintrag else [])), eintrag)
for b_, code_ in (({**WV, 'kunden': []}, 422), ({**WV, 'kunden': ['kunbekannt99']}, 404), ({**WV, 'datum': '2026-02-30'}, 422), ({**WV, 'artikel': 'a;b'}, 422),
                  ({**WV, 'kunden': ['kccc333333333'] * 301}, 422)):
    check(f'Wiedervorlage ungültig → {code_}', MAX.call('crm_mhd_wiedervorlage', b_)[0] == code_)
log = [e for e in (dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or []) if e.get('a') == 'crm' and 'MHD-Ware' in e.get('s', '')]
check('Wiedervorlage im Protokoll (Anzahl, ohne Kunden)', any(e['s'] == 'CRM: Wiedervorlage für MHD-Ware (2 Kunden)' for e in log) and 'Probe Markt' not in json.dumps(log, ensure_ascii=False), log[-2:])

with sync_playwright() as p:
    br = p.chromium.launch()
    for breite, thema in ((1280, 'light'), (390, 'dark')):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.22'}, locale='de-DE', timezone_id='Europe/Berlin', color_scheme=thema)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e))); pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'max'); pg.fill('#pw1', 'Weg-Kennwort-42'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/#mhd'); pg.wait_for_selector('#tab-cockpit .crm-ck-mhdkarte li.m')
        zeilen_ = pg.locator('.crm-ck-mhdkarte li.m')
        check(f'{breite}px: alte Adresse #mhd öffnet das Cockpit, Reiter MHD-Ware entfällt', pg.is_visible('#tab-cockpit') and pg.locator('#crm-tabs [data-tab="mhd"]').count() == 0)
        check(f'{breite}px: Kachel MHD-Ware nach Kunden, Marken in den Farben der MHD-Liste', zeilen_.count() == 3 and 'Probe Markt Ost' in zeilen_.nth(0).inner_text()
              and 'vorbei' in zeilen_.nth(0).locator('.crm-mhd-marke').get_attribute('class') and 'Musterfleischerei Nord GmbH' in zeilen_.nth(1).inner_text()
              and 'rot' in zeilen_.nth(1).locator('.crm-mhd-marke').get_attribute('class') and '<b>fett</b>' in pg.text_content('.crm-ck-mhdkarte')
              and '€' not in pg.text_content('.crm-ck-mhdkarte') and pg.locator('[data-ck-mhd-alle]').count() == 0, pg.text_content('.crm-ck-mhdkarte')[:300])
        check(f'{breite}px: Kachel steht rechts oben – dort, wo früher „Signale“ stand (Inhaber 04.12.2026)',
              'crm-ck-mhdkarte' in pg.get_attribute('#tab-cockpit .crm-ck-spalte >> nth=1 >> section >> nth=0', 'class')
              and 'crm-ck-heute' in pg.get_attribute('#tab-cockpit .crm-ck-spalte >> nth=0 >> section >> nth=0', 'class'))
        if breite == 1280:
            lage = pg.evaluate("""(() => { const sp = document.querySelectorAll('#tab-cockpit .crm-ck-spalte'), h = sp[0].children[0].getBoundingClientRect(),
                r = sp[1].children[0].getBoundingClientRect(), m = sp[1].children[1].getBoundingClientRect();
                return { luecke: Math.round(m.top - r.bottom), nebeneinander: r.left > h.right, oben: Math.round(r.top - h.top) }; })()""")
            check('1280px: zwei Spalten, MHD-Ware oben rechts neben „Heute dran“, nächste Kachel direkt darunter (Abstand 20 px)', lage['luecke'] == 20 and lage['nebeneinander'] and lage['oben'] == 0, lage)
            pg.screenshot(path=os.path.join(SH, 'crm_cockpit_mhd_1280.png'), full_page=True)
            pg.click('[data-ck-mhd-wv="kccc333333333"]')
            pg.wait_for_function("document.querySelector('#crm-toast').textContent.includes('Wiedervorlage für heute angelegt')")
            pg.wait_for_function("document.querySelector('.crm-ck-mhdkarte li.m').textContent.includes('Wiedervorlage ✓')")
            blatt = dokument('crm-kunden')['eintraege']['kccc333333333']
            check('Wiedervorlage aus der Kachel: für heute, Artikel mit MHD vor dem bisherigen Schritt', blatt['wiedervorlage'] == tag(0)
                  and blatt['naechsterSchritt'].startswith(f'MHD-Ware anbieten: Test Abgelaufen (700001), MHD {tag(-2)[8:10]}.{tag(-2)[5:7]}.') and soll in blatt['naechsterSchritt'], blatt)
            check('Wiedervorlage aus der Kachel: Kunde steht unter „Heute dran“', 'Probe Markt Ost' in pg.inner_text('#tab-cockpit .crm-ck-spalte >> nth=0 >> section >> nth=0'))
            pg.click('.crm-ck-mhdkarte button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open]')
            check('Kundenblatt aus der Kachel', 'Musterfleischerei Nord GmbH' in pg.text_content('#kunde-titel'))
            pg.click('#dlg-kunde [data-schliessen]')
        else:
            bw = pg.evaluate('document.documentElement.scrollWidth')
            check('390px dunkel: Cockpit mit MHD-Ware ohne seitliches Scrollen', bw <= 390, bw)
            pg.screenshot(path=os.path.join(SH, 'crm_cockpit_mhd_390.png'), full_page=True)
        ctx.close()
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.3'})
    pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', 'verena'); pg.fill('#pw1', 'Leserin-Zugang-1'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
    pg.goto(B + '/module/crm/#cockpit'); pg.wait_for_selector('#tab-cockpit .crm-ck-raster')
    check('ohne Recht MHD-Ware: keine Kachel im Cockpit', pg.locator('.crm-ck-mhdkarte').count() == 0)
    # Seite über Nacht offen: am neuen Tag lädt sie neu, am selben Tag nicht
    pg.clock.install(); pg.reload(); pg.wait_for_selector('#tab-cockpit .crm-ck-raster'); pg.evaluate('window.geblieben = true')
    pg.evaluate("window.dispatchEvent(new Event('focus'))")
    check('zurück im Fenster am selben Tag: bleibt', pg.evaluate('window.geblieben === true'))
    pg.clock.set_system_time(time.time() * 1000 + 86400000)
    with pg.expect_navigation():
        pg.evaluate("window.dispatchEvent(new Event('focus'))")
    pg.wait_for_selector('#tab-cockpit .crm-ck-raster')
    check('… am nächsten Tag: „Heute dran“ neu geladen', pg.evaluate('window.geblieben === undefined'))
    ctx.close()
    br.close()

# ── Cockpit je Verkäufer, Master-Cockpit und Übersicht im Kunden-Pop-up (Umsätze über das Controlling, Inhaber 01.11.2026) ──
# Umsatzzeilen relativ zum Stand E (= heute − 2): wöchentliche Käufe über zwei Jahre (t = Tage vor E)
E = heute_d - dt.timedelta(days=2)
ZEILEN = []   # (Datum, Kunde, Artikel, Menge in Tausendstel kg, Umsatz in Cent, berechnet)
for t in range(0, 729, 7):
    ZEILEN.append((t, '900001', '700002', 50000, 60000, 1))                        # 12 €/kg, jede Woche
    if t >= 70:
        ZEILEN.append((t, '900001', '40100', 5000, 100000, 1))                     # seit 70 Tagen nicht mehr → „Artikel weg“; 20 €/kg: mehr Umsatz als 700002
    if t >= 30:
        ZEILEN.append((t, '900002', '700002', 30000, 30000, 1))                    # seit 35 Tagen nichts → Bestellpause
    ZEILEN.append((t, '900003', '700002', 25000 if t <= 90 else 50000, 25000 if t <= 90 else 50000, 1))   # 10 €/kg, −50 % → kauft weniger
    ZEILEN.append((t, '900007', '700002', 2000, 3000, 1))                          # Mitarbeiterkauf (Gruppe 201): zählt im CRM nirgends
    if t % 14 == 0:
        ZEILEN.append((t, '999999', '700002', 10000, 10000, 1))                    # ohne Kundenstammsatz
for t in (20, 13, 6):
    ZEILEN.append((t, '900006', '700003', 10000, 15000, 1))                        # erster Kauf vor 20 Tagen → neu
ZEILEN.append((0, '900001', '90000', 99000, 0, 0))                                  # Leergut ohne Berechnung: zählt nie
MON = {}
for t_, k_, a_, m_, u_, b_ in ZEILEN:
    d_ = E - dt.timedelta(days=t_)
    MON.setdefault(d_.strftime('%Y-%m'), []).append([d_.day, k_, a_, 1, m_, u_, 777777 if b_ else 0, 888888 if b_ else 0, 1, b_])
for m_, z_ in MON.items():
    z_.sort(key=lambda r_: (r_[0], r_[1], r_[2], r_[9]))
    storage_write('controlling-umsatzdaten/' + m_, {'monat': m_, 'hash': '0' * 64, 'zeilen': z_})
storage_write('controlling-umsatzdaten', {'rev': 2, 'monate': {m_: {'hash': '0' * 64, 'zeilen': len(z_), 'ersterTag': z_[0][0], 'letzterTag': z_[-1][0]} for m_, z_ in sorted(MON.items())},
                                          'kunden': ['900001', '900002', '900003', '900006', '999999'], 'artikel': ['40100', '700002', '700003', '90000'], 'importe': []})


def vj(d_):
    try:
        return d_.replace(year=d_.year - 1)
    except ValueError:
        return d_.replace(year=d_.year - 1, day=28)


def summe(kunden, von, bis):
    u = m = 0
    for t_, k_, a_, m_, u_, b_ in ZEILEN:
        d_ = E - dt.timedelta(days=t_)
        if b_ and k_ in kunden and von <= d_ <= bis:
            u += u_; m += m_
    return {'umsatz': u, 'menge': m}


J365 = (E - dt.timedelta(days=364), E)
MONAT = (E.replace(day=1), E)
VJMONAT = (vj(E).replace(day=1), vj(E))
VERA = {'900001', '900002', '900003'}   # Vertreter 11 oder Vertreter 2 = 11 (900004/900005 ohne Umsätze)
for u, n, r_, p_, extra in (('vv', 'Vera Verkauf', 'viewer', 'Editor-Zugang-77', {'grant': ['crm.sehen'], 'vertreter': '11'}),
                            ('gf', 'Gesa Führung', 'editor', 'Konto-Passwort-9', {'grant': ['crm.master']}),
                            ('vk', 'Karl Kilo', 'viewer', 'Merk-Kennwort-31', {'grant': ['crm.sehen'], 'deny': ['crm.umsatz_euro'], 'vertreter': '11'}),
                            ('vn', 'Nina Ohnezahl', 'viewer', 'Weg-Kennwort-42', {'grant': ['crm.sehen'], 'deny': ['crm.umsatz_euro', 'crm.umsatz_kg'], 'vertreter': '11'}),
                            ('vb', 'Volker Verkauf', 'viewer', 'Editor-Zugang-77', {'grant': ['crm.sehen'], 'vertreter': '12'})):
    st, r = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r_, 'active': True, 'password': p_, 'mustChange': False, **extra})
    assert st == 200, r
VV = Client('198.51.100.31'); VV.call('login', {'username': 'vv', 'password': 'Editor-Zugang-77'})
GF = Client('198.51.100.32'); GF.call('login', {'username': 'gf', 'password': 'Konto-Passwort-9'})
VK = Client('198.51.100.33'); VK.call('login', {'username': 'vk', 'password': 'Merk-Kennwort-31'})
VN = Client('198.51.100.34'); VN.call('login', {'username': 'vn', 'password': 'Weg-Kennwort-42'})
VB = Client('198.51.100.35'); VB.call('login', {'username': 'vb', 'password': 'Editor-Zugang-77'})
st, d = VV.call('crm_start')
check('crm_start: eigener Vertreter und Rechte € und kg, kein Master', st == 200 and d['ich'] == '11' and d['rechte']['euro'] and d['rechte']['kg'] and not d['rechte']['master'])
check('Cockpit ohne Anmeldung 401, ohne CRM-Recht 403', N.call('crm_cockpit')[0] == 401 and O.call('crm_cockpit')[0] == 403 and O.call('crm_kunde_umsatz&key=kaaa111111111')[0] == 403)
st, c = VV.call('crm_cockpit')
z = c.get('kennzahlen') or {}
sig = {(x['nr'], x['art']): x for x in c.get('signale', [])}
check('Mein Cockpit: Ansicht des eigenen Vertreters (Vertreter oder Vertreter 2), Stand = letzter Tag der Umsatzdaten', st == 200 and c['ansicht'] == 'vertreter' and c['vertreter'] == '11'
      and c['stand'] == E.isoformat() and z['kunden'] == 4 and z['mitKauf'] == 3, (st, c.get('ansicht'), c.get('stand'), z.get('kunden')))
check('Mein Cockpit: 365 Tage, Monat und Vorjahresmonat bis zum Stand = Summe der eigenen Kunden (ohne Leergut)', z['j365'] == summe(VERA, *J365) and z['monat'] == summe(VERA, *MONAT)
      and z['vjMonat'] == summe(VERA, *VJMONAT) and z['jahr'] == summe(VERA, dt.date(E.year, 1, 1), E), (z.get('j365'), summe(VERA, *J365)))
check('Signale: Bestellpause (gleiche Regel wie die Umsatzstatistik) mit üblichem Monatsumsatz', ('900002', 'pause') in sig and sig[('900002', 'pause')]['pause'] == 35
      and sig[('900002', 'pause')]['abstand'] == 7 and sig[('900002', 'pause')]['umsatzMonat'] > 0 and sig[('900002', 'pause')]['key'] == 'kbbb222222222', sig.get(('900002', 'pause')))
w3 = sig.get(('900003', 'weniger'), {})
check('Signale: kauft weniger – 3 Monate −50 % Menge zum Vorjahr, vor allem der Artikel', w3.get('anteil') == -0.5 and w3.get('basis') == 'vorjahr'
      and w3.get('vorAllem', {}).get('nr') == '700002' and w3.get('menge') == 13 * 25000, w3)
wg = sig.get(('900001', 'weg'), {})
check('Signale: Artikel nicht mehr gekauft (40100 seit 70 Tagen, sonst wöchentlich), Kunde kauft weiter', wg.get('anzahl') == 1 and wg['artikel'][0]['nr'] == '40100'
      and wg['artikel'][0]['pause'] == 70 and wg['artikel'][0]['abstand'] == 7, wg)
check('Signale: nur eigene Kunden (neuer Kunde ohne Vertreter fehlt), nie Kunden ohne Stammsatz', not any(k_ in ('900006', '999999') for k_, _ in sig) and ('900001', 'weniger') not in sig, sorted(sig))
check('Top-Kunden: nach Umsatz, mit 12 Monaten und letztem Kauf', [t_['nr'] for t_ in c['top']] == ['900001', '900003', '900002'] and c['top'][0]['j365'] == summe({'900001'}, *J365) and len(c['top'][0]['reihe']) == 12
      and c['top'][1]['zuletzt'] == E.isoformat() and c['top'][2]['zuletzt'] == (E - dt.timedelta(days=35)).isoformat(), [t_['nr'] for t_ in c['top']])
roh = json.dumps(c)
check('Cockpit ohne Einkaufswerte, DB oder Spanne', '777777' not in roh and '888888' not in roh and '"ek' not in roh.lower() and 'spanne' not in roh.lower())
check('Verkäufer ohne Master: andere Vertreter und Master → 403', VV.call('crm_cockpit&vertreter=12')[0] == 403 and VV.call('crm_cockpit&vertreter=alle')[0] == 403
      and VV.call('crm_cockpit&vertreter=_')[0] == 403 and VV.call('crm_cockpit&vertreter=11')[0] == 200)
st, c = V.call('crm_cockpit')
check('ohne zugeordneten Vertreter und ohne Master: Ansicht „ohne“ – keine Zahlen', st == 200 and c['ansicht'] == 'ohne' and c['kennzahlen'] is None and c['signale'] == [] and c['top'] == []
      and V.call('crm_cockpit&vertreter=11')[0] == 403)
st, c = GF.call('crm_cockpit')
check('Master-Recht ohne eigenen Vertreter, ohne Wunsch: Verkäufer-Ansicht des ersten Vertreters (Inhaber 02.12.2026)', st == 200 and c['ansicht'] == 'vertreter'
      and c['vertreter'] == '11' and c['vergleich'] is None and c['rechte']['master'] is True, (st, c.get('ansicht'), c.get('vertreter')))
st, c = GF.call('crm_cockpit&vertreter=alle')
z = c.get('kennzahlen') or {}
vg = {x['nr']: x for x in c.get('vergleich') or []}
ALLE = {'900001', '900002', '900003', '900006', '999999'}
check('Master-Cockpit (crm.master, ohne eigenen Vertreter): alle Kunden inkl. Umsatz ohne Stammsatz, ohne Mitarbeiterkäufe (Gruppe 201)', st == 200 and c['ansicht'] == 'master' and z['j365'] == summe(ALLE, *J365)
      and z['ohneStammsatz'] == 1 and z['kunden'] == 5, (st, c.get('ansicht'), z))
check('Master: Vertreter im Vergleich – Kunden mit zwei Vertretern zählen bei beiden, „ohne Vertreter“', set(vg) == {'11', '12', '_'} and vg['11']['j365'] == summe(VERA, *J365)
      and vg['12']['j365'] == summe({'900002'}, *J365) and vg['_']['j365'] == summe({'900006'}, *J365) and vg['11']['kunden'] == 4 and vg['_']['kunden'] == 1
      and vg['11']['signale'] == {'pause': 1, 'weniger': 2, 'weg': 1, 'neu': 0} and vg['_']['signale']['neu'] == 1 and vg['11']['monat'] == summe(VERA, *MONAT), vg)
check('Master: Signal „neu dabei“ (erster Kauf vor 20 Tagen, 3 Lieferungen)', any(x['nr'] == '900006' and x['art'] == 'neu' and x['erster'] == (E - dt.timedelta(days=20)).isoformat() and x['kauftage'] == 3 for x in c['signale']))
st, c = GF.call('crm_cockpit&vertreter=12')
check('Master: Ansicht eines Vertreters (12: nur Beispiel Catering)', st == 200 and c['ansicht'] == 'vertreter' and c['vertreter'] == '12' and c['kennzahlen']['j365'] == summe({'900002'}, *J365)
      and c['vergleich'] is None and {x['nr'] for x in c['signale']} == {'900002'})
st, c = GF.call('crm_cockpit&vertreter=_')
check('Master: Kunden ohne Vertreter', st == 200 and c['ansicht'] == 'ohne_vertreter' and c['kennzahlen']['j365'] == summe({'900006'}, *J365))
check('Master: unbekannter Vertreter 404, ungültige Angabe 422', GF.call('crm_cockpit&vertreter=99')[0] == 404 and GF.call('crm_cockpit&vertreter=' + 'a%3Bb')[0] == 422)
check('Administrator: zuerst eine Verkäufer-Ansicht, Master-Cockpit auf Wunsch', A.call('crm_cockpit')[1].get('ansicht') == 'vertreter'
      and A.call('crm_cockpit&vertreter=alle')[1].get('ansicht') == 'master')
check('Kundenliste „Mit Signal“ (crm_signale): eigener Vertreter (auch als Vertreter 2), mit Master-Recht ohne eigenen Vertreter alle, ohne Vertreter keine; '
      'nur Schlüssel; ohne Anmeldung 401, ohne CRM-Recht 403',
      set(VV.call('crm_signale')[1]['keys']) == {'kaaa111111111', 'kbbb222222222', 'kccc333333333'} and VB.call('crm_signale')[1] == {'ok': True, 'keys': ['kbbb222222222']}
      and set(GF.call('crm_signale')[1]['keys']) == {'kaaa111111111', 'kbbb222222222', 'kccc333333333', 'kfff666666666'} and V.call('crm_signale')[1]['keys'] == []
      and N.call('crm_signale')[0] == 401 and O.call('crm_signale')[0] == 403, (VV.call('crm_signale')[1], GF.call('crm_signale')[1]))
st, c = VK.call('crm_cockpit')
roh = json.dumps(c)
check('Nur kg (€ verboten): keine Umsätze im Cockpit, Mengen ja, Top-Kunden nach Menge', st == 200 and '"umsatz' not in roh and c['kennzahlen']['j365'] == {'menge': summe(VERA, *J365)['menge']}
      and [t_['nr'] for t_ in c['top']] == ['900001', '900003', '900002'] and 'mengeMonat' in json.dumps([x for x in c['signale'] if x['art'] == 'pause']), roh[:300])
st, c = VN.call('crm_cockpit')
roh = json.dumps(c)
check('Ohne € und kg: Signale ja (mit Prozent), aber keine Beträge, Mengen oder Rangliste', st == 200 and '"umsatz' not in roh and '"menge' not in roh and c['top'] == []
      and c['kennzahlen']['j365'] == {} and any(x['art'] == 'weniger' and x['anteil'] == -0.5 for x in c['signale']), roh[:300])
# Übersicht im Kunden-Pop-up
st, u = VV.call('crm_kunde_umsatz&key=kaaa111111111')
k = u.get('kunde') or {}
art = {a['nr']: a for a in k.get('artikel', [])}
check('Pop-up: 365 Tage mit Vorjahr, letzter Kauf, Rhythmus (alle 7 Tage, Wochentag)', st == 200 and k['w']['j365'] == summe({'900001'}, *J365)
      and k['w']['v365'] == summe({'900001'}, E - dt.timedelta(days=729), E - dt.timedelta(days=365)) and k['zuletzt'] == E.isoformat()
      and k['rhythmus']['abstand'] == 7 and k['rhythmus']['wochentage'] == [E.isoweekday()], (st, k.get('w'), k.get('rhythmus')))
check('Pop-up: 12 Monate mit Vorjahr', len(k['monate']) == 12 and k['monate'][-1]['monat'] == E.strftime('%Y-%m') and k['monate'][-1]['jetzt']['umsatz'] > 0)
check('Pop-up: Top-Artikel nach Umsatz mit Vorjahr und Ø Preis aller Kunden (Cent je kg), Leergut nicht dabei', list(art) == ['40100', '700002'] and art['700002']['j365']['menge'] > 0
      and 0 < art['700002']['preisAlle'] < 1200 and '90000' not in art, k.get('artikel'))
check('Pop-up: Preisniveau – zahlt mehr als der Ø aller Kunden', k['preisniveau'] is not None and k['preisniveau'] > 0, k.get('preisniveau'))
check('Pop-up: Auffällig – Artikel 40100 nicht mehr gekauft', [a['nr'] for a in k['auffaellig']['weg']] == ['40100'] and k['auffaellig']['weniger'] == [] and k['signale'][0]['art'] == 'weg')
lk = k.get('letzteKaeufe') or []
check('Pop-up „Zuletzt gekauft“: die letzten 4 Liefertage (neueste zuerst) mit Artikelnamen, ohne Beträge und Mengen, Leergut nicht dabei',
      [d['datum'] for d in lk] == [(E - dt.timedelta(days=t_)).isoformat() for t_ in range(0, 28, 7)] and all([a['nr'] for a in d['artikel']] == ['700002'] for d in lk)
      and 'umsatz' not in json.dumps(lk) and 'menge' not in json.dumps(lk) and not any(a['neu'] for d in lk for a in d['artikel']), lk[:2])
st, u = VV.call('crm_kunde_umsatz&key=kccc333333333')
k = u.get('kunde') or {}
check('Pop-up: Signal „kauft weniger“ und Artikel „kauft weniger“ (−50 %)', any(x['art'] == 'weniger' for x in k['signale']) and k['auffaellig']['weniger'][0]['nr'] == '700002'
      and k['auffaellig']['weniger'][0]['anteil'] == -0.5, k.get('auffaellig'))
st, u = VV.call('crm_kunde_umsatz&key=kfff666666666')
k = u.get('kunde') or {}
check('Pop-up: neuer Kunde – Signal und Artikel „neu“ (auch für Kunden anderer Vertreter sichtbar)', st == 200 and [x['art'] for x in k['signale']] == ['neu'] and k['auffaellig']['neu'][0]['nr'] == '700003')
lk = k.get('letzteKaeufe') or []
check('Pop-up „Zuletzt gekauft“: „neu“ genau am Tag des ersten Kaufs', [d['datum'] for d in lk] == [(E - dt.timedelta(days=t_)).isoformat() for t_ in (6, 13, 20)]
      and [d['artikel'][0]['neu'] for d in lk] == [False, False, True], lk)
check('Pop-up: Kunde ohne Umsätze, Interessent', VV.call('crm_kunde_umsatz&key=kddd444444444')[1]['kunde'] is None and VV.call('crm_kunde_umsatz&key=' + INT['key'])[1]['kunde'] is None
      and VV.call('crm_kunde_umsatz&key=k-gibt-es-nicht')[0] == 404)
st, u = VK.call('crm_kunde_umsatz&key=kaaa111111111')
roh = json.dumps(u)
check('Pop-up nur kg: keine Umsätze, kein Preis, kein Preisniveau', st == 200 and '"umsatz' not in roh and u['kunde']['preisniveau'] is None and all(a['preisAlle'] is None for a in u['kunde']['artikel']))
st, u = VN.call('crm_kunde_umsatz&key=kaaa111111111')
roh = json.dumps(u)
check('Pop-up ohne € und kg: Artikel und Signale ohne Zahlen, Artikel nach Datum statt nach Umsatz (die Reihenfolge verrät keine Größe)', st == 200 and '"umsatz' not in roh and '"menge' not in roh
      and [a['nr'] for a in u['kunde']['artikel']] == ['700002', '40100'] and [a['zuletzt'] for a in u['kunde']['artikel']] == sorted([a['zuletzt'] for a in u['kunde']['artikel']], reverse=True) and '777777' not in roh)
# Kunden anderer Vertreter: ohne Master keine Umsätze und Mengen – sonst ließe sich das gesperrte Master-Cockpit aus den Pop-ups nachbauen
st, u = VB.call('crm_kunde_umsatz&key=kaaa111111111')   # Vertreter 12 öffnet einen Kunden von Vertreter 11
roh = json.dumps(u)
st2, u2 = VB.call('crm_kunde_umsatz&key=kbbb222222222')   # eigener Kunde (Vertreter 12, Vertreter 2 = 11)
st3, u3 = GF.call('crm_kunde_umsatz&key=kaaa111111111')   # Master
st4, u4 = VV.call('crm_kunde_umsatz&key=kfff666666666')   # Kunde ohne Vertreter
check('Pop-up, Kunde eines anderen Vertreters ohne Master: keine Umsätze und Mengen, kein Preisniveau, gekennzeichnet', st == 200 and u.get('fremd') is True
      and '"umsatz' not in roh and '"menge' not in roh and (u.get('kunde') or {}).get('preisniveau') is None and u['rechte']['euro'] is False, roh[:300])
check('Pop-up: eigener Kunde (auch als Vertreter 2) und Master mit Zahlen; Kunde ohne Vertreter für Verkäufer ohne Zahlen', st2 == 200 and u2.get('fremd') is False
      and 'umsatz' in u2['kunde']['w']['j365'] and st3 == 200 and u3.get('fremd') is False and 'umsatz' in u3['kunde']['w']['j365']
      and st4 == 200 and u4.get('fremd') is True and '"umsatz' not in json.dumps(u4), (st2, st3, st4, u2.get('fremd'), u3.get('fremd')))
roh = json.dumps(VV.call('crm_kunde_umsatz&key=kaaa111111111')[1])
check('Pop-up ohne Einkaufswerte, DB oder Spanne', '777777' not in roh and '888888' not in roh and '"ek' not in roh.lower())
st, pz = A.call('controlling_umsatz_pausen&bis=' + E.strftime('%Y-%m'))
check('Umsatzstatistik: Bestellpausen mit derselben Regel (gemeinsame Funktion) – Beispiel Catering', st == 200 and [x['nr'] for x in pz['zeilen']] == ['900002'] and pz['zeilen'][0]['pause'] == 35, pz)

with sync_playwright() as p:
    br = p.chromium.launch()

    def kennzahlen_auf(pg):
        pg.click('#tab-cockpit .crm-ck-klappe > summary'); pg.wait_for_selector('#tab-cockpit .crm-ck-kpis', state='visible')

    def seite(user, pw, ip, breite=1280, thema='light', kennzahlen=True, adresse='#cockpit'):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin', color_scheme=thema)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e))); pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/' + adresse)
        if adresse != '#cockpit':
            pg.wait_for_selector('#k-tabelle'); return ctx, pg
        pg.wait_for_selector('#tab-cockpit .crm-ck-klappe')
        if kennzahlen:
            kennzahlen_auf(pg)
        return ctx, pg

    ctx, pg = seite('vv', 'Editor-Zugang-77', '198.51.100.31')
    pg.evaluate("localStorage.setItem('crm.cockpit.vertreter', '12')")   # gemerkte Wahl zählt nur mit Master-Recht ohne eigenen Vertreter
    pg.reload(); pg.wait_for_selector('#tab-cockpit .crm-ck-klappe')
    check('UI neu geöffnet: Kennzahlen wieder zugeklappt (Vorauswahl), Adresse #cockpit öffnet das Cockpit, Verkäufer ohne Master: eigener Vertreter trotz gemerkter Wahl',
          pg.is_hidden('#tab-cockpit .crm-ck-kpis') and pg.get_attribute('#crm-tabs [data-tab="cockpit"]', 'aria-selected') == 'true'
          and pg.text_content('#tab-cockpit h1') == 'Mein Cockpit', pg.text_content('#tab-cockpit h1'))
    kennzahlen_auf(pg)
    t = pg.inner_text('#tab-cockpit')
    tl = t.lower()   # Überschriften und Kennzeichen erscheinen in Großbuchstaben (CSS)
    check('UI Mein Cockpit: Titel, Vertreter, Umsatz und Menge des Monats mit Vorjahr, Signale', 'Mein Cockpit' in t and 'vertreter 11' in tl and 'vera vertrieb' in tl
          and f'Umsatz {["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"][E.month - 1]}' in t and 'zum Vorjahr' in t, t[:600])
    check('UI Heute dran: Beispiel Catering (heute Telefonat und Bestellung) unter „Heute schon Kontakt“, ohne Telefon-Knopf in den Cockpit-Listen (Inhaber 02.12.2026)',
          'Beispiel Catering KG' in pg.inner_text('#tab-cockpit .crm-ck-schon') and 'Beispiel Catering KG' not in pg.evaluate("[...document.querySelectorAll('#tab-cockpit .crm-ck-heute > .crm-ck-liste')].map((x) => x.textContent).join(' ')")
          and pg.locator('#tab-cockpit .crm-ck-liste li.h').count() >= 1 and pg.locator('#tab-cockpit .crm-ck-liste a[href^="tel:"]').count() == 0, pg.inner_text('#tab-cockpit .crm-ck-heute'))
    h3_ = [x.strip().lower() for x in pg.eval_on_selector_all('#tab-cockpit h3', 'h => h.map((x) => x.textContent)')]
    check('UI Verkäufer-Cockpit: keine Karte „Signale“ mehr (Inhaber 04.12.2026) – ohne Recht MHD-Ware steht rechts oben gleich die Aktivitäten-Karte',
          not any(x.startswith('signale') for x in h3_) and 'kauft weniger' not in tl and pg.locator('#tab-cockpit .crm-ck-mhdkarte').count() == 0
          and 'aktivitäten' in pg.inner_text('#tab-cockpit .crm-ck-spalte >> nth=1 >> section >> nth=0').lower(), h3_)
    check('UI Top-Kunden: zugeklappt (Inhaber 04.12.2026), Zahl in der Überschrift, aufgeklappt mit 12-Monats-Balken',
          pg.locator('#tab-cockpit .crm-ck-topklappe[open]').count() == 0 and pg.is_hidden('#tab-cockpit .crm-ck-top .crm-ck-balken >> nth=0')
          and re.search(r'top-kunden\s*3', pg.inner_text('#tab-cockpit .crm-ck-topklappe > summary').lower()) is not None)
    pg.click('#tab-cockpit .crm-ck-topklappe > summary'); pg.wait_for_selector('#tab-cockpit .crm-ck-topklappe[open] .crm-ck-balken')
    check('UI Top-Kunden aufgeklappt: 3 Kunden mit 12-Monats-Balken', pg.locator('#tab-cockpit .crm-ck-top .crm-ck-zeile:not(.kopf)').count() == 3 and pg.locator('#tab-cockpit .crm-ck-balken').first.locator('i').count() == 12)
    check('UI ohne Master: kein Umschalter', pg.locator('[data-ck-wahl]').count() == 0)
    pg.screenshot(path=os.path.join(SH, 'crm_mein_cockpit_1280.png'), full_page=True)
    pg.click('#tab-cockpit .crm-ck-top button[data-oeffnen="kaaa111111111"]')
    pg.wait_for_selector('#dlg-kunde[open] #ku-gekauft .crm-ku-takt')
    gk = pg.inner_text('#ku-gekauft')
    wt_ = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'][E.weekday()] + E.strftime(' %d.%m.')
    check('UI Übersicht „Zuletzt gekauft“: letzter Kauf mit Rhythmus, die letzten 4 Liefertage mit Artikeln, ohne Beträge und Mengen, Link zu den Kennzahlen',
          f'Letzter Kauf {wt_}' in gk and 'alle 7 Tage' in gk and pg.locator('#ku-gekauft .crm-ku-kaeufe li').count() == 4
          and pg.locator('#ku-gekauft .crm-ku-kaeufe li').first.inner_text().startswith(wt_) and '€' not in gk and ' kg' not in gk and pg.is_visible('#ku-gekauft [data-ku-tab="kennzahlen"]'), gk)
    check('UI Übersicht: keine Statistik (Kacheln, Balken) – die steht im Reiter „Kennzahlen“', pg.locator('[data-ku-panel="uebersicht"] .crm-ku-kpis, [data-ku-panel="uebersicht"] .crm-ku-saeule').count() == 0
          and 'Verlauf' not in [t.strip() for t in pg.eval_on_selector_all('#kunde-reiter [data-ku-tab]', 'b => b.map((x) => x.textContent)')])
    check('UI Übersicht ohne Rechte zum Senden (nur „CRM ansehen“): keine Karte „Angebote“', pg.locator('#ku-angebote').count() == 0)
    ap_ = pg.evaluate("""[...document.querySelectorAll('#kunde-inhalt .crm-ku-ap .ap')].map((z) => [z.querySelector('b').textContent, ...[...z.querySelectorAll('a')].map((a) => a.getAttribute('href'))])""")
    check('UI Übersicht: Karte „Ansprechpartner“ steht rechts ganz oben; je Ansprechpartner die Nummer und darunter die E-Mail, bei der Zentrale die allgemeine Adresse',
          pg.evaluate("document.querySelector('.crm-ku-uebersicht > .seite').firstElementChild.classList.contains('crm-ku-ap')")
          and ap_[:2] == [['Fritz Fahrer', 'mailto:fritz@musterfleischerei.example'], ['Dora Disponentin', 'tel:01765556677']]
          and ap_[-1] == ['Zentrale', 'tel:0401234567', 'mailto:einkauf@musterfleischerei.example'], ap_)
    pg.screenshot(path=os.path.join(SH, 'crm_kunde_uebersicht_1280.png'), full_page=False)
    pg.click('#ku-gekauft [data-ku-tab="kennzahlen"]'); pg.wait_for_selector('#dlg-kunde[open] [data-ku-panel="kennzahlen"]:not([hidden]) .crm-ku-kpis')
    ue = pg.inner_text('[data-ku-panel="kennzahlen"]')
    check('UI Pop-up Übersicht: Umsatz/Menge 12 Monate, Ø Preis zum Ø, letzter Kauf, Rhythmus', 'umsatz 12 monate' in ue.lower() and 'menge 12 monate' in ue.lower() and 'zum Ø aller Kunden' in ue
          and 'alle 7 Tage' in ue and 'letzter kauf' in ue.lower(), ue[:500])
    check('UI Pop-up: Monatsbalken mit Vorjahr, Top-Artikel, nicht mehr gekauft', pg.locator('.crm-ku-saeule').count() == 12 and 'top-artikel' in ue.lower() and 'nicht mehr gekauft' in ue.lower()
          and 'Artikel 40100' in ue, ue[:900])
    check('UI Pop-up: Kunde passt in den Dialog (kein seitliches Scrollen)', pg.evaluate("document.querySelector('#dlg-kunde').scrollWidth <= document.querySelector('#dlg-kunde').clientWidth + 1"))
    pg.screenshot(path=os.path.join(SH, 'crm_kunde_kennzahlen_1280.png'), full_page=False)
    pg.click('#dlg-kunde [data-schliessen]')
    pg.click('#tab-cockpit button[data-oeffnen="kccc333333333"]')
    pg.wait_for_selector('#dlg-kunde[open] #ku-gekauft .crm-ku-hinweis.minus')
    sg_ = pg.inner_text('#ku-gekauft .crm-ku-hinweis')
    check('UI Übersicht: „kauft weniger“ als eine Zeile in „Zuletzt gekauft“ – mit Vergleich wie im Cockpit', 'kauft weniger' in sg_.lower() and '−50,0 % Menge zum Vorjahr' in sg_, sg_)
    pg.click('#kunde-reiter [data-ku-tab="kennzahlen"]'); pg.wait_for_selector('[data-ku-panel="kennzahlen"]:not([hidden]) .crm-ku-hinweis.minus')
    check('UI Kennzahlen: Hinweis „kauft weniger“ oben', 'kauft weniger' in pg.inner_text('.crm-ku-hinweise').lower() and '−50,0 % Menge' in pg.inner_text('.crm-ku-hinweise'))
    pg.click('#dlg-kunde [data-schliessen]')
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    check('UI Kunden: zuerst die eigenen Kunden, Auswahl Meine Kunden · Alle · Mit Signal', pg.get_attribute('[data-k-chip="mein"]', 'aria-pressed') == 'true'
          and pg.locator('#k-tabelle tbody tr').count() == 4 and pg.is_visible('[data-k-chip="signal"]'))
    pg.click('[data-k-chip="signal"]'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 3")
    check('UI Kunden „Mit Signal“: filtert, ohne Hinweis unter dem Kundennamen', 'Bestellpause' not in pg.inner_text('#k-tabelle') and 'kauft weniger' not in pg.inner_text('#k-tabelle'))
    firmen_ = "[...document.querySelectorAll('#k-tabelle button[data-oeffnen]')].map((b) => b.textContent)"
    pg.click('[data-k-chip="alle"]'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length > 4")
    alle_ = pg.evaluate(firmen_)
    pg.click('[data-k-chip="mein"]'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 4")
    meine_ = pg.evaluate(firmen_)
    fremd_ = next(n for n in alle_ if n not in meine_)
    pg.fill('#k-suche', fremd_); pg.wait_for_function(f"[...document.querySelectorAll('#k-tabelle button[data-oeffnen]')].some((b) => b.textContent === {fremd_!r})")
    check('UI Kunden: Suche über alle Vertreter, auch bei „Meine Kunden“ (Hinweis, Auswahl „Alle“)', pg.get_attribute('[data-k-chip="alle"]', 'aria-pressed') == 'true'
          and 'Suche über alle Vertreter' in pg.inner_text('#tab-kunden .crm-titel'), (fremd_, meine_))
    pg.fill('#k-suche', ''); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 4")
    check('… Suchfeld leer: wieder „Meine Kunden“', pg.get_attribute('[data-k-chip="mein"]', 'aria-pressed') == 'true')
    pg.click('[data-k-chip="alle"]'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length > 4")
    pg.click('#k-tabelle button[data-oeffnen="kfff666666666"]'); pg.wait_for_selector('#dlg-kunde[open] #ku-gekauft .crm-ku-takt')
    gk = pg.inner_text('#ku-gekauft')
    pg.click('#kunde-reiter [data-ku-tab="kennzahlen"]'); pg.wait_for_selector('[data-ku-panel="kennzahlen"]:not([hidden]) .crm-ck-hinweis')
    ue = pg.inner_text('[data-ku-panel="kennzahlen"]')
    check('UI Pop-up, Kunde ohne eigenen Vertreter: Kennzahlen mit Hinweis statt Umsätzen und Mengen; „Zuletzt gekauft“ mit Artikeln und „neu“, ohne Zahlen', 'nur für Kunden Ihres Vertreters' in ue
          and '€' not in ue and ' kg' not in ue and '€' not in gk and ' kg' not in gk and pg.locator('#ku-gekauft .crm-ku-kaeufe .crm-pille.ok').count() == 1, (ue[:300], gk))
    pg.screenshot(path=os.path.join(SH, 'crm_popup_fremd_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.screenshot(path=os.path.join(SH, 'crm_popup_fremd_390.png')); pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#dlg-kunde [data-schliessen]')
    pg.click(f'#k-tabelle button[data-oeffnen="{INT["key"]}"]'); pg.wait_for_selector('#dlg-kunde[open] #verlauf li:not(.crm-leer)')
    reiter_ = [x.strip() for x in pg.eval_on_selector_all('#kunde-reiter [data-ku-tab]', 'b => b.map((x) => x.textContent)')]
    check('UI Pop-up Interessent (ohne Kundennummer): nur Übersicht und Kundenblatt, ohne „Zuletzt gekauft“ und Kennzahlen; Verlauf mit dem Erstgespräch',
          reiter_ == ['Übersicht', 'Kundenblatt'] and pg.locator('#ku-gekauft, [data-ku-panel="kennzahlen"]').count() == 0 and 'Erstgespräch vor Ort' in pg.inner_text('#verlauf'), reiter_)
    pg.click('#dlg-kunde [data-schliessen]')
    ctx.close()

    ctx, pg = seite('gf', 'Konto-Passwort-9', '198.51.100.32', adresse='')
    pg.wait_for_selector('[data-k-chip="signal"]')
    check('UI Kunden ohne Besuch im Cockpit: „Mit Signal“ mit allen Kunden mit Signal (Master-Recht ohne eigenen Vertreter), Cockpit nicht geladen',
          pg.text_content('[data-k-chip="signal"] b') == '4' and pg.inner_html('#tab-cockpit') == '', pg.text_content('[data-k-chip="signal"]'))
    pg.click('[data-k-chip="signal"]'); pg.wait_for_function("document.querySelectorAll('#k-tabelle tbody tr').length === 4")
    pg.click('#crm-tabs button[data-tab="cockpit"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-klappe'); kennzahlen_auf(pg)
    check('UI Master-Recht ohne eigenen Vertreter: Cockpit öffnet mit der Verkäufer-Ansicht des ersten Vertreters (Inhaber 02.12.2026)',
          pg.text_content('#tab-cockpit h1') == 'Cockpit · Vera Vertrieb' and pg.get_attribute('[data-ck-modus="vertreter"]', 'aria-pressed') == 'true'
          and pg.get_attribute('[data-ck-wahl="alle"]', 'aria-pressed') == 'false' and pg.input_value('#ck-vertreter') == '11', pg.text_content('#tab-cockpit h1'))
    pg.click('[data-ck-wahl="alle"]'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent === 'Vertrieb gesamt'")
    t = pg.inner_text('#tab-cockpit')
    check('UI Master-Cockpit: Vertrieb gesamt, Vertreter im Vergleich, auffällige Kunden, Kunden ohne Vertreter', 'Vertrieb gesamt' in t and 'vertreter im vergleich' in t.lower()
          and '11 – Vera Vertrieb' in t and 'ohne Vertreter' in t and 'auffällige kunden' in t.lower() and pg.get_attribute('[data-ck-wahl="alle"]', 'aria-pressed') == 'true', t[:600])
    kf = pg.evaluate("""() => { const k = document.querySelector('#tab-cockpit .crm-ck-kicker'); if (!k) return [null];
      const p = document.createElement('i'); p.style.color = 'var(--crm-modul)'; k.parentNode.append(p); const modul = getComputedStyle(p).color; p.remove();
      return [k.textContent, getComputedStyle(k).color, modul]; }""")
    check('UI Master-Cockpit: Überschrift „Master-Cockpit“ grau, nicht in der Modulfarbe (Modulfarbe nur an Symbolen)', kf[0] == 'Master-Cockpit' and kf[1] != kf[2], kf)
    pg.screenshot(path=os.path.join(SH, 'crm_master_cockpit_1280.png'), full_page=True)
    pg.click('#tab-cockpit .crm-ck-vergleich button[data-ck-wahl="12"]')
    pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent.includes('Tom Tour')")
    check('UI Master: „Ansicht öffnen“ zeigt die Verkäufer-Ansicht des Vertreters', 'Beispiel Catering' in pg.inner_text('#tab-cockpit') and pg.is_visible('#ck-vertreter')
          and pg.input_value('#ck-vertreter') == '12')
    pg.select_option('#ck-vertreter', '11'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent.includes('Vera Vertrieb')")
    check('UI Master: Vertreter-Auswahl; aufgeklappte Kennzahlen bleiben beim Wechsel offen', 'Probe Markt Ost' in pg.inner_text('#tab-cockpit') and pg.is_visible('#tab-cockpit .crm-ck-kpis'))
    pg.select_option('#ck-vertreter', '12'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent.includes('Tom Tour')")
    pg.click('[data-ck-wahl="alle"]'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent === 'Vertrieb gesamt'")
    pg.click('[data-ck-modus="vertreter"]'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent.startsWith('Cockpit ·')")
    check('UI Master: Umschalter Verkäufer-Ansicht – zurück zum zuletzt gewählten Vertreter (12, nicht der erste)', pg.is_visible('#ck-vertreter') and pg.input_value('#ck-vertreter') == '12')
    pg.click('[data-ck-wahl="alle"]'); pg.wait_for_function("document.querySelector('#tab-cockpit h1').textContent === 'Vertrieb gesamt'")
    pg.reload(); pg.wait_for_function("(document.querySelector('#tab-cockpit h1') || {}).textContent === 'Cockpit · Tom Tour'")
    check('UI Master: neu geöffnet wieder die Verkäufer-Ansicht – des zuletzt gewählten Vertreters, nie das Master-Cockpit', pg.input_value('#ck-vertreter') == '12'
          and pg.get_attribute('[data-ck-wahl="alle"]', 'aria-pressed') == 'false' and pg.is_hidden('#tab-cockpit .crm-ck-kpis'))
    pg.evaluate("localStorage.setItem('crm.cockpit.vertreter', '99')")
    pg.reload(); pg.wait_for_function("(document.querySelector('#tab-cockpit h1') || {}).textContent === 'Cockpit · Vera Vertrieb'")
    check('UI Master: gemerkter Vertreter, den es nicht mehr gibt → der erste Vertreter', pg.input_value('#ck-vertreter') == '11')
    ctx.close()

    ctx, pg = seite('vn', 'Weg-Kennwort-42', '198.51.100.34')
    t = pg.inner_text('#tab-cockpit')
    t = pg.inner_text('#tab-cockpit .crm-ck-kpis') + pg.inner_text('#tab-cockpit .crm-ck-heute')   # Kennzahlen und Heute dran, ohne Notizen der Aktivitäten (frei getippt)
    check('UI ohne € und kg: Kennzahlen und Heute dran ohne Beträge und Mengen', '€' not in t and not re.search(r'\d\s?(kg|t)\b', t) and 'heute dran' in t.lower() and 'heute schon kontakt' in t.lower(),
          [t[max(0, m_.start() - 40):m_.end() + 10] for m_ in re.finditer(r'€|\d\s?(kg|t)\b', t)][:5] or t[:400])
    pg.locator('#tab-cockpit button[data-oeffnen="kccc333333333"]:visible').first.click(); pg.wait_for_selector('#dlg-kunde[open] #ku-gekauft .crm-ku-takt')
    pg.click('#kunde-reiter [data-ku-tab="kennzahlen"]'); pg.wait_for_selector('[data-ku-panel="kennzahlen"]:not([hidden]) .crm-ku-kpis')
    ue = pg.inner_text('[data-ku-panel="kennzahlen"]') + pg.inner_text('#ku-gekauft')
    check('UI Pop-up ohne € und kg: keine Zahlen, Hinweis', '€' not in ue and 'ausgeblendet' in ue and 'top-artikel' in ue.lower(), ue[:400])
    ctx.close()

    ctx, pg = seite('vv', 'Editor-Zugang-77', '198.51.100.31', breite=390, thema='dark', kennzahlen=False)
    pg.screenshot(path=os.path.join(SH, 'crm_mein_cockpit_zu_390.png'), full_page=False)
    kennzahlen_auf(pg)
    bw = pg.evaluate('document.documentElement.scrollWidth')
    check('390 px dunkel: Mein Cockpit ohne seitliches Scrollen', bw <= 390, bw)
    pg.screenshot(path=os.path.join(SH, 'crm_mein_cockpit_390.png'), full_page=True)
    pg.click('#tab-cockpit .crm-ck-topklappe > summary'); pg.wait_for_selector('#tab-cockpit .crm-ck-topklappe[open]')
    check('390 px: Top-Kunden aufgeklappt ohne seitliches Scrollen', pg.evaluate('document.documentElement.scrollWidth') <= 390)
    pg.click('#tab-cockpit .crm-ck-top button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open] #ku-gekauft .crm-ku-takt')
    check('390 px: Pop-up passt in die Breite', pg.evaluate("document.querySelector('#dlg-kunde').scrollWidth <= document.querySelector('#dlg-kunde').clientWidth + 1"))
    folge_ = pg.evaluate("['#akt-form', '.crm-ku-ap', '#ku-schritt', '.crm-ku-verlauf', '#ku-gekauft'].map((s) => document.querySelector(s)).filter(Boolean).map((e) => Math.round(e.getBoundingClientRect().top))")
    check('390 px: Übersicht in einer Spalte – Ansprechpartner, nächster Schritt, Verlauf, zuletzt gekauft (ohne „CRM bearbeiten“ keine Notiz)', len(folge_) == 4 and folge_ == sorted(folge_), folge_)
    pg.screenshot(path=os.path.join(SH, 'crm_kunde_uebersicht_390.png'), full_page=False)
    pg.click('#dlg-kunde [data-schliessen]')
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle')
    pg.screenshot(path=os.path.join(SH, 'crm_kunden_karten_390.png'), full_page=False)
    ctx.close()
    ctx, pg = seite('gf', 'Konto-Passwort-9', '198.51.100.32', breite=390)
    pg.click('[data-ck-wahl="alle"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-vergleich')
    check('390 px: Master-Cockpit ohne seitliches Scrollen (Vergleich als Karten)', pg.evaluate('document.documentElement.scrollWidth') <= 390 and pg.is_hidden('.crm-ck-vergleich thead'))
    pg.screenshot(path=os.path.join(SH, 'crm_master_cockpit_390.png'), full_page=True)
    ctx.close()
    br.close()

# ── Einzelangebot beim Kunden (Kunden-Pop-up, Reiter „Angebote“; Funktionen des Angebots, Rechte einzelangebote.*) ──
for u, n, r_, p_, extra in (('ea', 'Anna Angebot', 'viewer', 'Max-Zugang-12345', {'grant': ['crm.sehen', 'einzelangebote.bearbeiten']}),
                            ('es', 'Sven Sehen', 'viewer', 'Zweiter-Zugang-4711', {'grant': ['crm.sehen', 'einzelangebote.sehen']}),
                            ('ko', 'Kai Ohne', 'viewer', 'Dritter-Zugang-4712', {'grant': ['einzelangebote.bearbeiten']})):
    st, r = A.call('user_save', {'id': '', 'name': n, 'username': u, 'role': r_, 'active': True, 'password': p_, 'mustChange': False, **extra})
    assert st == 200, r
EA = Client('198.51.100.41'); EA.call('login', {'username': 'ea', 'password': 'Max-Zugang-12345'})
ES = Client('198.51.100.42'); ES.call('login', {'username': 'es', 'password': 'Zweiter-Zugang-4711'})
KO = Client('198.51.100.43'); KO.call('login', {'username': 'ko', 'password': 'Dritter-Zugang-4712'})
st, d = EA.call('crm_start')
check('crm_start: Rechte für Einzelangebote', d['rechte']['einzel'] is True and d['rechte']['einzelBearbeiten'] is True and ES.call('crm_start')[1]['rechte']['einzelBearbeiten'] is False)
check('Einzelangebote im CRM: ohne Recht „Einzelangebote ansehen“ 403, ohne „CRM ansehen“ 403, ohne Anmeldung 401', VV.call('crm_einzel_liste&key=kaaa111111111')[0] == 403
      and KO.call('crm_einzel_liste&key=kaaa111111111')[0] == 403 and KO.call('crm_einzel_save', {'key': 'kaaa111111111', 'positions': []})[0] == 403 and N.call('crm_einzel_liste&key=kaaa111111111')[0] == 401)
st, d = EA.call('crm_einzel_liste&key=kaaa111111111')
check('Liste eines Kunden: leer, E-Mail und Portalzugang des Kunden', st == 200 and d['liste'] == [] and d['email'] == 'einkauf@musterfleischerei.example' and d['portal'] is True and d['bearbeiten'] is True, d)
check('Interessent: Einzelangebote ohne Kundenzugang (nur per E-Mail, test_crm_akquise_angebot.py); unbekannter Kunde 404', EA.call('crm_einzel_liste&key=kzzz999999999')[0] == 404
      and (lambda x: x[0] == 200 and x[1]['ohneZugang'] is True and x[1]['liste'] == [])(EA.call('crm_einzel_liste&key=' + INT['key'])) and d['ohneZugang'] is False)
st, d = EA.call('crm_einzel_artikel')
roh = json.dumps(d)
art = {a['code']: a for a in d.get('articles', [])}
check('Artikelsuche: Artikel mit Wochenpreis und Bestand, ohne Partien und Einkaufspreise', st == 200 and art.get('700002', {}).get('kg') == 120.25 and art['10000']['inOffer'] is True
      and art['10000']['stdPrice']['value'] > 0 and '"lots"' not in roh and '"ek"' not in roh and '"incoming"' not in roh, roh[:300])
check('Artikelsuche nur mit „bearbeiten“', ES.call('crm_einzel_artikel')[0] == 403)
POS = [{'code': '700002', 'name': 'Test Bald', 'qty': 25, 'price': 12.5, 'notiz': 'frisch'}, {'code': '', 'name': 'Sonderposten nach Absprache', 'qty': None, 'price': None, 'notiz': ''}]
st, r = EA.call('crm_einzel_save', {'key': 'kaaa111111111', 'kid': 'kbbb222222222', 'titel': 'Angebot KW 46', 'gueltigBis': tag(7), 'hinweis': 'Wie besprochen.', 'positions': POS})
ez = r.get('angebot', {})
check('Einzelangebot im CRM angelegt: Nummer, Kunde aus dem Pop-up (mitgeschickter Kunde ignoriert), Summe', st == 200 and re.match(r'^E-\d{4}-\d{4}$', ez.get('nr', ''))
      and ez['kid'] == 'kaaa111111111' and ez['firma'] == 'Musterfleischerei Nord GmbH' and ez['summen'] == {'kg': 25.0, 'summe': 312.5} and ez['status'] == 'entwurf', (st, r))
check('… erscheint in der Angebotsübersicht des Eingabebereichs (gleiche Daten)', any(x['id'] == ez['id'] and x['firma'] == 'Musterfleischerei Nord GmbH' for x in A.call('einzel_liste')[1]['list']))
check('… nur in der Liste dieses Kunden', [x['id'] for x in EA.call('crm_einzel_liste&key=kaaa111111111')[1]['liste']] == [ez['id']] and EA.call('crm_einzel_liste&key=kbbb222222222')[1]['liste'] == [])
check('Einzelangebot eines anderen Kunden: nicht über dessen Pop-up (404)', EA.call('crm_einzel_detail&key=kbbb222222222&id=' + ez['id'])[0] == 404
      and EA.call('crm_einzel_save', {'key': 'kbbb222222222', 'id': ez['id'], 'revision': ez['revision'], 'positions': POS})[0] == 404
      and EA.call('crm_einzel_status', {'key': 'kbbb222222222', 'id': ez['id'], 'revision': ez['revision'], 'status': 'freigegeben'})[0] == 404
      and EA.call('crm_einzel_loeschen', {'key': 'kbbb222222222', 'id': ez['id']})[0] == 404)
check('nur ansehen: Liste, Einzelangebot und PDF ja, Speichern nein', ES.call('crm_einzel_detail&key=kaaa111111111&id=' + ez['id'])[0] == 200
      and ES.call('crm_einzel_save', {'key': 'kaaa111111111', 'positions': POS})[0] == 403 and ES.call('crm_einzel_status', {'key': 'kaaa111111111', 'id': ez['id'], 'revision': 1, 'status': 'freigegeben'})[0] == 403)
st, _, pdf = ES.call('crm_einzel_pdf&key=kaaa111111111&id=' + ez['id'], raw=True)
check('PDF des Einzelangebots', st == 200 and pdf.startswith('%PDF'), (st, pdf[:20]))
for name_, pos_, code_ in (('Position ohne Bezeichnung', [{'name': '', 'qty': 1, 'price': 1}], 422), ('negative Menge', [{'name': 'X', 'qty': -2, 'price': 1}], 422),
                            ('Preis keine Zahl', [{'name': 'X', 'qty': 1, 'price': 'viel'}], 422)):
    check(f'Prüfung beim Angebot: {name_} → {code_}', EA.call('crm_einzel_save', {'key': 'kaaa111111111', 'positions': pos_})[0] == code_)
check('Änderung mit altem Stand → 409', EA.call('crm_einzel_save', {'key': 'kaaa111111111', 'id': ez['id'], 'revision': 99, 'positions': POS})[0] == 409)
st, r = EA.call('crm_einzel_status', {'key': 'kaaa111111111', 'id': ez['id'], 'revision': ez['revision'], 'status': 'freigegeben'})
check('Im Portal freigegeben (für den Kunden sichtbar)', st == 200 and r['angebot']['status'] == 'freigegeben' and r['angebot']['sichtbar'] is True, r)
expire_session(next(c.value for h in EA.http.handlers if hasattr(h, 'cookiejar') for c in h.cookiejar if c.name == 'WA_ADMIN'))   # Bestätigung beim Anmelden abgelaufen
check('E-Mail aus dem CRM verlangt die Bestätigung (Schlüssel einzel_senden)', (lambda x: x[0] == 403 and x[1].get('code') == 'confirmation_required')(EA.call('crm_einzel_senden', {'key': 'kaaa111111111', 'id': ez['id']})))
st, r = EA.call('crm_einzel_save', {'key': 'kaaa111111111', 'positions': [{'name': 'Wegwerf', 'qty': 1, 'price': 1}]})
st2, _ = EA.call('crm_einzel_loeschen', {'key': 'kaaa111111111', 'id': r['angebot']['id']})
check('Löschen im CRM', st == 200 and st2 == 200 and all(x['id'] != r['angebot']['id'] for x in A.call('einzel_liste')[1]['list']))
log = json.dumps([e for e in (dokument('protokoll/' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m')) or []) if e.get('a') == 'einzelangebot'], ensure_ascii=False)
check('Protokoll wie im Eingabebereich (angelegt, freigegeben, gelöscht)', f'Einzelangebot {ez["nr"]} für „Musterfleischerei Nord GmbH“ angelegt' in log and f'Einzelangebot {ez["nr"]} im Portal freigegeben' in log and 'gelöscht' in log, log[:300])

with sync_playwright() as p:
    br = p.chromium.launch()
    for breite in (1280, 390):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.41'}, locale='de-DE', timezone_id='Europe/Berlin')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        # erwartet: 403 „Bestätigung nötig“ beim Versand (meldet der Browser als Ladefehler)
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and '403 (Forbidden)' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'ea'); pg.fill('#pw1', 'Max-Zugang-12345'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/#kunden'); pg.wait_for_selector('#k-tabelle')
        pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#dlg-kunde[open]')
        pg.click('#kunde-reiter [data-ku-tab="angebote"]'); pg.wait_for_selector('.crm-ez-liste [data-ez-oeffnen]')
        check(f'{breite}px: Reiter „Angebote“ mit dem Einzelangebot des Kunden', ez['nr'] in pg.inner_text('[data-ku-panel="angebote"]') and 'Im Portal' in pg.inner_text('.crm-ez-liste'))
        if breite == 1280:
            pg.wait_for_selector('#ku-angebote [data-senden^="e:"]', state='attached')
            check('Karte „Angebote“ ohne Recht „Wochenangebot senden“: nur die Einzelangebote', pg.locator('#ku-angebote [data-senden="link"]').count() == 0)
        pg.click('[data-ez="neu"]'); pg.wait_for_selector('#ez-suche')
        pg.fill('#ez-suche', '700002'); pg.wait_for_selector('#ez-treffer [data-ez-treffer]')
        check(f'{breite}px: Artikelsuche mit Treffer', '700002' in pg.inner_text('#ez-treffer'))
        pg.click('#ez-treffer [data-ez-treffer="0"]'); pg.wait_for_selector('tr[data-pos="0"]')
        pg.fill('tr[data-pos="0"] [data-p="qty"]', '12,5'); pg.fill('tr[data-pos="0"] [data-p="price"]', '13,90'); pg.fill('[data-k="titel"]', f'Test UI {breite}')
        pg.wait_for_function("document.querySelector('.crm-ez-summe').textContent.includes('173,75')")
        check(f'{breite}px: Summe aus Menge × Preis (Menge mit 2 Stellen wie überall)', '12,50 kg' in pg.inner_text('.crm-ez-summe'), pg.inner_text('.crm-ez-summe'))
        # Preis mit drei Stellen: der Server rundet 1,005 auf 1,01 €/kg – die Summe vor dem Speichern zeigt schon 101,00 € (wie PDF)
        pg.fill('tr[data-pos="0"] [data-p="qty"]', '100'); pg.fill('tr[data-pos="0"] [data-p="price"]', '1,005')
        pg.wait_for_function("document.querySelector('.crm-ez-summe').textContent.includes('100,00 kg')")
        check(f'{breite}px: Summe 100 kg × 1,005 €/kg = 101,00 € wie Server und PDF', '101,00 €' in pg.inner_text('.crm-ez-summe'), pg.inner_text('.crm-ez-summe'))
        pg.fill('tr[data-pos="0"] [data-p="qty"]', '12,5'); pg.fill('tr[data-pos="0"] [data-p="price"]', '13,90')
        pg.wait_for_function("document.querySelector('.crm-ez-summe').textContent.includes('173,75')")
        if breite == 1280:
            pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#crm-toast.zeigen')
            check('Schließen mit ungespeichertem Einzelangebot: Warnung, Pop-up bleibt offen', pg.is_visible('#dlg-kunde') and 'nicht gespeichert' in pg.text_content('#crm-toast'))
        pg.click('[data-ez="speichern"]'); pg.wait_for_function("document.querySelector('.crm-ez-titel h3').textContent.startsWith('E-')")
        nr = pg.text_content('.crm-ez-titel h3')
        check(f'{breite}px: gespeichert mit Nummer', nr.startswith('E-') and any(x['nr'] == nr and x['kid'] == 'kaaa111111111' and x['titel'] == f'Test UI {breite}' for x in A.call('einzel_liste')[1]['list']), nr)
        pg.click('[data-ez-status="freigegeben"]'); pg.wait_for_selector('[data-ez-status="entwurf"]')
        check(f'{breite}px: im Portal freigegeben', 'Im Portal' in pg.inner_text('.crm-ez-kopf'))
        if breite == 390:
            check('390 px: Editor ohne seitliches Scrollen im Pop-up', pg.evaluate("document.querySelector('#dlg-kunde').scrollWidth <= document.querySelector('#dlg-kunde').clientWidth + 1"))
        pg.screenshot(path=os.path.join(SH, f'crm_einzelangebot_{breite}.png'), full_page=False)
        pg.click('[data-ez="mail"]'); pg.wait_for_selector('#dlg-senden[open]')
        check(f'{breite}px: „Per E-Mail senden“ öffnet das Fenster „Angebot senden“ mit diesem Angebot; ohne „CRM bearbeiten“ keine Notiz im Verlauf',
              nr in pg.inner_text('#senden-angebote label:has(input:checked)') and pg.is_hidden('#senden-verlauf-zeile') and pg.is_visible('#senden-format'),
              pg.inner_text('#senden-angebote'))
        expire_session(next(c['value'] for c in ctx.cookies() if c['name'].endswith('WA_ADMIN')))
        pg.click('#senden-knopf'); pg.wait_for_selector('#senden-pw-zeile:not([hidden])')
        check(f'{breite}px: E-Mail – Bestätigung mit Passwort im Fenster', 'Passwort' in pg.inner_text('#senden-meldung'))
        pg.click('#dlg-senden button.btn[data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-senden').open")
        pg.click('[data-ez="liste"]'); pg.wait_for_selector('.crm-ez-liste')
        check(f'{breite}px: zurück zur Liste – neues Angebot steht oben', nr in pg.inner_text('.crm-ez-liste li:first-child'))
        if breite == 1280:
            def ez_titel(t): return [x for x in A.call('einzel_liste')[1]['list'] if x['titel'] == t]

            def ez_neu(titel):
                pg.click('[data-ez="neu"]'); pg.wait_for_selector('#ez-suche')
                pg.click('[data-ez="frei"]'); pg.fill('tr[data-pos="0"] [data-p="name"]', 'Freie Position'); pg.fill('[data-k="titel"]', titel)
            # Antwort angehalten: Doppelklick auf „Speichern“ legt nur ein Angebot an, Eingaben sind solange gesperrt
            wartend = []
            pg.route('**/api/?action=crm_einzel_save*', lambda r: wartend.append(r))
            ez_neu('Doppelklick'); pg.dblclick('[data-ez="speichern"]')
            check('Speichern läuft: Reiter gesperrt, keine Eingabe geht verloren', len(wartend) == 1 and pg.evaluate("document.querySelector('[data-k=titel]').closest('[inert]') !== null"), len(wartend))
            wartend.pop().continue_()
            pg.wait_for_function("document.querySelector('.crm-ez-titel h3').textContent.startsWith('E-') && !document.querySelector('.crm-ez-titel').closest('[inert]')")
            check('Doppelklick auf „Speichern“: genau ein Einzelangebot', len(ez_titel('Doppelklick')) == 1, ez_titel('Doppelklick'))
            # Kundenwechsel, während gespeichert wird: das Angebot erscheint nicht beim nächsten Kunden
            pg.click('[data-ez="liste"]'); pg.wait_for_selector('.crm-ez-liste'); ez_neu('Kundenwechsel'); pg.click('[data-ez="speichern"]')
            pg.click('#dlg-kunde [data-schliessen]')
            check('Schließen warnt wieder, auch wenn vor dem Speichern schon einmal gewarnt wurde', pg.is_visible('#dlg-kunde'))
            pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#dlg-kunde', state='hidden')
            pg.locator('#k-tabelle button[data-oeffnen]:not([data-oeffnen="kaaa111111111"])').locator('visible=true').first.click(); pg.wait_for_selector('#dlg-kunde[open]')
            pg.click('#kunde-reiter [data-ku-tab="angebote"]'); pg.wait_for_selector('[data-ku-panel="angebote"] [data-ez="neu"]')
            with pg.expect_response('**/api/?action=crm_einzel_save*'):
                wartend.pop().continue_()
            pg.wait_for_load_state('networkidle')
            check('Kundenwechsel beim Speichern: Angebot bleibt beim ersten Kunden, der zweite zeigt seine Liste', pg.locator('.crm-ez-titel').count() == 0 and [x['kid'] for x in ez_titel('Kundenwechsel')] == ['kaaa111111111'],
                  (pg.inner_text('[data-ku-panel="angebote"]')[:200], ez_titel('Kundenwechsel')))
            pg.unroute('**/api/?action=crm_einzel_save*')
            for x in ez_titel('Doppelklick') + ez_titel('Kundenwechsel'):   # die Karte „Angebote“ zeigt nur die neuesten
                A.call('einzel_loeschen', {'id': x['id']})
        pg.click('#dlg-kunde [data-schliessen]'); pg.wait_for_selector('#dlg-kunde', state='hidden')
        ctx.close()
    # Notiz und Einzelangebot angefangen: auf beides einmal hinweisen, der dritte Versuch schließt und verwirft (R3A-03)
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.2'}, locale='de-DE', timezone_id='Europe/Berlin')
    pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
    pg.goto(B + '/module/crm/#kunden')
    for wie, schliessen in (('Knopf', lambda: pg.click('#dlg-kunde [data-schliessen]')), ('Escape', lambda: pg.keyboard.press('Escape'))):
        pg.wait_for_selector('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]')
        pg.click('#kunde-reiter [data-ku-tab="angebote"]'); pg.wait_for_selector('.crm-ez-liste'); leer_ = pg.locator('[data-k="titel"]').count() == 0
        pg.click('[data-ez="neu"]'); pg.fill('[data-k="titel"]', 'Nur angefangen')
        pg.click('#kunde-reiter [data-ku-tab="uebersicht"]'); pg.fill('#akt-notiz', 'Nur angefangene Notiz')
        for hinweis in ('Die Notiz ist nicht gespeichert', 'Das Einzelangebot ist nicht gespeichert'):
            schliessen(); pg.wait_for_function('t => document.querySelector("#crm-toast").textContent.startsWith(t)', arg=hinweis)
            leer_ = leer_ and pg.is_visible('#dlg-kunde')
        schliessen()
        try: pg.wait_for_selector('#dlg-kunde', state='hidden', timeout=5000)
        except Exception: pass   # die Prüfung darunter meldet den Fehler
        check(f'Notiz und Einzelangebot nicht gespeichert, Schließen mit {wie}: je ein Hinweis, dann zu – der nächste Aufruf beginnt leer (R3A-03)', leer_ and pg.is_hidden('#dlg-kunde'), pg.text_content('#crm-toast'))
        if pg.is_visible('#dlg-kunde'): break
    ctx.close()
    br.close()

# ── „Angebot senden“ in der Übersicht (Inhaber 02.12.2026): Karte „Angebote“, Fenster mit Angebot, Form und gewählten Adressen.
#    Diese Gruppe hat kein Postfach: der Versand endet mit der Meldung des Servers (erfolgreicher Versand: test_einzelangebote.py) ──
AS_RECHTE = ['crm.sehen', 'crm.bearbeiten', 'einzelangebote.bearbeiten', 'kunden.sehen', 'wochenangebot.senden', 'versand.zugang']
st, r = A.call('user_save', {'id': '', 'name': 'Anton Senden', 'username': 'as', 'role': 'viewer', 'active': True, 'password': 'Senden-Zugang-88', 'mustChange': False,
                             'grant': AS_RECHTE})
assert st == 200, r
as_id = r['user']['id']
with sync_playwright() as p:
    br = p.chromium.launch()
    for breite in (1280, 390):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.44'}, locale='de-DE', timezone_id='Europe/Berlin')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        # erwartet: 403 „Bestätigung nötig“ und 409 „Versand nicht eingerichtet“ (meldet der Browser als Ladefehler)
        pg.on('console', lambda m: fehler.append(m.text) if m.type == 'error' and '403 (Forbidden)' not in m.text and '409 (Conflict)' not in m.text else None)
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'as'); pg.fill('#pw1', 'Senden-Zugang-88'); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/#kunden'); pg.wait_for_selector('#k-tabelle')
        pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector(f'#ku-angebote [data-senden="e:{ez["id"]}"]')
        karte_ = pg.inner_text('#ku-angebote')
        if breite == 1280:
            check('Karte „Angebote“: Angebotslink des Kunden und gültige Einzelangebote, je mit „Senden“', pg.locator('#ku-angebote [data-senden="link"]').count() == 1
                  and 'Wochenangebot' in karte_ and ez['nr'] in karte_ and 1 <= pg.locator('#ku-angebote [data-senden^="e:"]').count() <= 3, karte_)
            pg.locator('#ku-angebote').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'crm_angebote_karte_1280.png'))
            pg.click(f'#ku-angebote [data-senden="e:{ez["id"]}"]'); pg.wait_for_selector('#dlg-senden[open]')
            an_ = pg.eval_on_selector_all('#senden-an input', 'x => x.map((i) => [i.value, i.checked, i.disabled])')
            check('Fenster „Angebot senden“: gewähltes Einzelangebot, Form sichtbar, Adressen des Kunden (Hauptansprechpartner vorgewählt), ohne E-Mail ausgegraut',
                  pg.is_checked(f'#senden-angebote input[value="e:{ez["id"]}"]') and pg.is_visible('#senden-format') and pg.is_visible('#senden-verlauf-zeile')
                  and an_[:2] == [['einkauf@musterfleischerei.example', False, False], ['fritz@musterfleischerei.example', True, False]] and len(an_) == 3 and an_[2][1:] == [False, True], an_)
            pg.check('#senden-an input[value="einkauf@musterfleischerei.example"]'); pg.fill('#senden-note', 'Wie am Telefon besprochen.')
            pg.screenshot(path=os.path.join(SH, 'crm_angebot_senden_1280.png'))
            expire_session(next(c['value'] for c in ctx.cookies() if c['name'].endswith('WA_ADMIN')))
            pg.click('#senden-knopf'); pg.wait_for_selector('#senden-pw-zeile:not([hidden])')
            check('Senden verlangt die Bestätigung: Passwortfeld im Fenster', 'Passwort' in pg.inner_text('#senden-meldung'))
            pg.fill('#senden-pw', 'Senden-Zugang-88'); pg.click('#senden-knopf')
            pg.wait_for_function("document.querySelector('#senden-meldung').classList.contains('fehler')")
            check('… nach dem Passwort die Meldung des Servers im Fenster (hier ohne Postfach), Eingaben bleiben', pg.evaluate("document.querySelector('#dlg-senden').open")
                  and 'nicht eingerichtet' in pg.text_content('#senden-meldung') and pg.input_value('#senden-note') == 'Wie am Telefon besprochen.'
                  and pg.is_checked('#senden-an input[value="einkauf@musterfleischerei.example"]'), pg.text_content('#senden-meldung'))
            pg.check('#senden-angebote input[value="link"]')
            check('Angebotslink gewählt: ohne Wahl der Form', pg.is_hidden('#senden-format'))
            pg.uncheck('#senden-an input[value="fritz@musterfleischerei.example"]'); pg.uncheck('#senden-an input[value="einkauf@musterfleischerei.example"]'); pg.click('#senden-knopf')
            check('ohne Empfänger: Hinweis im Fenster', 'mindestens einen Empfänger' in pg.inner_text('#senden-meldung'))
            pg.keyboard.press('Escape'); pg.wait_for_function("!document.querySelector('#dlg-senden').open")
            check('Escape schließt nur das Fenster „Angebot senden“', pg.evaluate("document.querySelector('#dlg-kunde').open"))
        else:
            pg.click('#ku-angebote [data-senden="link"]'); pg.wait_for_selector('#dlg-senden[open]')
            check('390 px: Fenster „Angebot senden“ ohne seitliches Scrollen', pg.evaluate("document.querySelector('#dlg-senden').scrollWidth <= document.querySelector('#dlg-senden').clientWidth + 1"))
            pg.screenshot(path=os.path.join(SH, 'crm_angebot_senden_390.png'))
            pg.click('#dlg-senden button.btn[data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-senden').open")
            check('390 px: Abbrechen schließt nur das Fenster', pg.evaluate("document.querySelector('#dlg-kunde').open"))
            pg.locator('#ku-angebote').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(SH, 'crm_angebote_karte_390.png'))
            # Ohne Zugang „Angebot“ (Inhaber 02.01.2027): kein PDF mit Kundenpreisen, der Link bleibt
            st, r = A.call('user_save', {'id': as_id, 'name': 'Anton Senden', 'username': 'as', 'role': 'viewer', 'active': True, 'grant': AS_RECHTE, 'deny': ['angebot.zugang']})
            assert st == 200, r
            pg.goto(B + '/admin/'); pg.goto(B + '/module/crm/#kunden'); pg.wait_for_selector('#k-tabelle')
            pg.click('#k-tabelle button[data-oeffnen="kaaa111111111"]'); pg.wait_for_selector('#ku-angebote [data-senden="link"]')
            check('ohne Zugang „Angebot“: Karte nennt nur den Link', 'PDF im Anhang' not in pg.inner_text('#ku-angebote') and 'Angebotslink ins Kundenportal' in pg.inner_text('#ku-angebote'), pg.inner_text('#ku-angebote'))
            for b_, h_ in ((1280, 900), (390, 844)):
                pg.set_viewport_size({'width': b_, 'height': h_})
                pg.click('#ku-angebote [data-senden="link"]'); pg.wait_for_selector('#dlg-senden[open]')
                check(f'… Fenster bei {b_} px: keine Wahl der Form, „PDF ansehen“ fehlt, Link gewählt', pg.is_hidden('#senden-format-w') and pg.is_hidden('#senden-pdf') and pg.is_checked('[name="senden-format-w"][value="link"]'))
                pg.screenshot(path=os.path.join(SH, f'crm_angebot_senden_link_{b_}.png'))
                pg.click('#dlg-senden button.btn[data-schliessen]'); pg.wait_for_function("!document.querySelector('#dlg-senden').open")
        ctx.close()
    br.close()

# ── „Erledigt“ gilt bis zum nächsten Termin des Anruf-Rhythmus (Durchsicht 26.12.2026) ──
bezug = heute_d if heute_d.weekday() < 6 else heute_d - dt.timedelta(days=1)   # jüngster Termin; sonntags der Samstag (Rhythmen gibt es Mo–Sa)
WTAG = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag'][bezug.weekday()]
passt, andere = ('gerade', 'ungerade') if bezug.isocalendar()[1] % 2 == 0 else ('ungerade', 'gerade')


def anruf_nach(rhythmus, am, **felder):   # Kundenblatt mit „Erledigt“ vom Tag am (None: ohne Datum wie vor dem 26.12.2026) → angezeigter Status
    dk = dokument('crm-kunden')
    e_ = {**{f: w for f, w in dk['eintraege'].get('kccc333333333', {}).items() if f != 'anrufErledigtAm'}, 'anrufStatus': 'Erledigt', 'anrufAktiv': True, 'rhythmus1': rhythmus, 'rhythmus2': '', 'wiedervorlage': '', **felder}
    if am:
        e_['anrufErledigtAm'] = am.isoformat()
    storage_write('crm-kunden', {**dk, 'eintraege': {**dk['eintraege'], 'kccc333333333': e_}})
    return next(k for k in Bb.call('crm_start')[1]['kunden'] if k['key'] == 'kccc333333333')['crm']['anrufStatus']


vortag = bezug - dt.timedelta(days=1)
lage_ = {'am Termin erledigt': anruf_nach(f'{WTAG} - wöchentlich', bezug), 'am Tag vor dem Termin': anruf_nach(f'{WTAG} - wöchentlich', vortag),
         'vor drei Wochen': anruf_nach(f'{WTAG} - wöchentlich', bezug - dt.timedelta(days=21)),
         '14-tägig, Termin dieser Woche': anruf_nach(f'{WTAG} - 14-tägig ({passt} KW)', bezug - dt.timedelta(days=7)),
         '14-tägig, andere Woche': anruf_nach(f'{WTAG} - 14-tägig ({andere} KW)', vortag),
         'zweiter Rhythmus fällig': anruf_nach('Monatlich', vortag, rhythmus2=f'{WTAG} - wöchentlich')}
check('Erledigt gilt bis zum nächsten Termin (wöchentlich, 14-tägig, „Wann 2“), danach wieder Offen', lage_ == {
    'am Termin erledigt': 'Erledigt', 'am Tag vor dem Termin': 'Offen', 'vor drei Wochen': 'Offen', '14-tägig, Termin dieser Woche': 'Offen',
    '14-tägig, andere Woche': 'Erledigt', 'zweiter Rhythmus fällig': 'Offen'}, lage_)
lage_ = [anruf_nach(rh_, am_) for rh_ in ('', 'Monatlich') for am_ in (bezug - dt.timedelta(days=60), None)]
check('… ohne Rhythmus mit festem Wochentag bleibt der Kunde erledigt', lage_ == ['Erledigt'] * 4, lage_)
check('Erledigt ohne Datum (vor dieser Fassung gespeichert): mit Rhythmus wieder Offen – niemand verschwindet für immer', anruf_nach(f'{WTAG} - wöchentlich', None) == 'Offen')
st, r = Bb.call('crm_kunde_save', {'key': 'kccc333333333', 'felder': {'anrufStatus': 'Erledigt'}})
check('… erneut „Erledigt“: gespeichert mit dem Datum von heute', st == 200 and r['kunde']['crm']['anrufStatus'] == 'Erledigt'
      and dokument('crm-kunden')['eintraege']['kccc333333333'].get('anrufErledigtAm') == heute_d.isoformat(), (st, r.get('kunde', {}).get('crm')))
with sync_playwright() as p:
    br = p.chromium.launch()

    def cockpit(user, pw, ip, breite=1280):
        ctx = br.new_context(viewport={'width': breite, 'height': 900}, extra_http_headers={'X-Forwarded-For': ip}, locale='de-DE', timezone_id='Europe/Berlin')
        pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
        pg.goto(B + '/module/crm/#cockpit'); pg.wait_for_selector('#tab-cockpit .crm-ck-heute')
        return ctx, pg

    def neu_laden(pg):
        pg.reload(); pg.wait_for_selector('#tab-cockpit .crm-ck-heute')

    dran = lambda pg: pg.locator('#tab-cockpit .crm-ck-heute > ul li').filter(has_text='Probe Markt Ost')   # noqa: E731
    ctx, pg = cockpit('vv', 'Editor-Zugang-77', '198.51.100.31')
    if heute_d.weekday() < 6:   # sonntags gibt es keinen Anruf laut Rhythmus
        check('UI: heute erledigt → nicht unter „Heute dran“', dran(pg).count() == 0)
        anruf_nach(f'{WTAG} - wöchentlich', vortag); neu_laden(pg)
        check('UI: vor dem heutigen Termin erledigt → heute wieder unter „Heute dran“ (Anruf)', dran(pg).count() == 1 and 'ANRUF' in dran(pg).inner_text().upper(), pg.inner_text('#tab-cockpit .crm-ck-heute'))
    ctx.close()

    # „Wiedervorlage am“ im Kundenblatt ohne nächsten Schritt: erinnert trotzdem (Cockpit, Startseite) und lässt sich erledigen
    anruf_nach('', heute_d, naechsterSchritt='')
    ctx, pg = cockpit('bert', 'Bearbeiter-Zugang-1', '198.51.100.4')
    check('Vorbereitung: Kunde nicht unter „Heute dran“', dran(pg).count() == 0)
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle'); pg.click('#k-tabelle [data-oeffnen="kccc333333333"]'); pg.wait_for_selector('#dlg-kunde[open] #ku-schritt')
    # schnell geschlossen und wieder geöffnet: der Browser meldet das Schließen erst danach – gespeichert wird trotzdem beim offenen Kunden
    # (die Meldungen kommen in der Reihenfolge des Schließens: ist die des zweiten, leeren Fensters da, war die erste durch)
    pg.evaluate('''() => new Promise((fertig) => { const d = document.querySelector('#dlg-kunde'), p = document.body.appendChild(document.createElement('dialog'));
      p.addEventListener('close', () => { p.remove(); fertig(); }); p.show(); d.close(); p.close();
      document.querySelector('#k-tabelle [data-oeffnen="kccc333333333"]').click(); })''')
    pg.click('#dlg-kunde [data-ku-tab="kundenblatt"]'); pg.fill('[data-blatt="wiedervorlage"]', HEUTE); pg.press('[data-blatt="wiedervorlage"]', 'Tab')
    pg.wait_for_function("document.querySelector('#blatt-status').textContent.includes('Gespeichert')")
    pg.click('#dlg-kunde [data-schliessen]'); pg.click('#crm-tabs button[data-tab="cockpit"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-heute')
    check('nur „Wiedervorlage am“ gesetzt: Kunde steht unter „Heute dran“ mit dem Text „Wiedervorlage“', dran(pg).count() == 1 and dran(pg).locator('small').inner_text() == 'Wiedervorlage'
          and dran(pg).locator('.wann').inner_text() == 'heute', pg.inner_text('#tab-cockpit .crm-ck-heute'))
    pg.screenshot(path=os.path.join(SH, 'crm_wiedervorlage_ohne_schritt_1280.png'))
    pkt = [x for x in VV.call('start_heute')[1].get('punkte', []) if 'Probe Markt Ost' in x.get('titel', '')]
    check('… auch auf der Startseite des Vertreters', len(pkt) == 1 and pkt[0]['titel'] == 'Wiedervorlage: Probe Markt Ost' and pkt[0]['art'] == 'heute', pkt)
    dran(pg).locator('.crm-firma').click(); pg.wait_for_selector('#dlg-kunde[open] #ku-schritt [data-ku-erledigt]')
    pg.screenshot(path=os.path.join(SH, 'crm_wiedervorlage_ohne_schritt_kunde_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.screenshot(path=os.path.join(SH, 'crm_wiedervorlage_ohne_schritt_390.png')); pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#ku-schritt [data-ku-erledigt]'); pg.wait_for_function("!document.querySelector('#ku-schritt [data-ku-erledigt]')")
    check('… im Kunden-Pop-up „Erledigt“: Wiedervorlage weg', next(k for k in Bb.call('crm_start')[1]['kunden'] if k['key'] == 'kccc333333333')['crm']['wiedervorlage'] == '')
    ctx.close()

    # Adresse eines Interessenten: inzwischen hat jemand anderes gespeichert – Hinweis, eigene Eingabe bleibt, nichts geht verloren
    zwei_ = Bb.call('crm_interessent_save', {'firma': 'Zwei Bearbeiter GmbH', 'ort': 'Kiel', 'vertreter': '11'})[1]['kunde']
    ctx, pg = cockpit('bert', 'Bearbeiter-Zugang-1', '198.51.100.4')
    pg.click('#crm-tabs button[data-tab="kunden"]'); pg.wait_for_selector('#k-tabelle'); pg.click(f'#k-tabelle [data-oeffnen="{zwei_["key"]}"]'); pg.wait_for_selector('#dlg-kunde[open]')
    pg.click('#dlg-kunde [data-ku-tab="kundenblatt"]'); pg.click('[data-interessent-bearbeiten]'); pg.wait_for_selector('#dlg-interessent[open]')
    assert X.call('crm_interessent_save', {**{f_: zwei_[f_] for f_ in INT_F}, 'id': zwei_['key'], 'telefon': '0431 777'})[0] == 200
    pg.fill('#int-strasse', 'Neue Str. 1'); pg.click('#interessent-form [type=submit]'); pg.wait_for_selector('#interessent-meldung.fehler')
    check('UI Interessent: Hinweis mit Name und Feld, fremde Änderung steht im Formular, eigene bleibt', 'Xena Export' in pg.inner_text('#interessent-meldung') and 'Telefon' in pg.inner_text('#interessent-meldung')
          and pg.input_value('#int-telefon') == '0431 777' and pg.input_value('#int-strasse') == 'Neue Str. 1', pg.inner_text('#interessent-meldung'))
    pg.screenshot(path=os.path.join(SH, 'crm_interessent_konflikt_1280.png'))
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.screenshot(path=os.path.join(SH, 'crm_interessent_konflikt_390.png')); pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.click('#interessent-form [type=submit]'); pg.wait_for_selector('#dlg-interessent', state='hidden')
    z_ = next(k for k in Bb.call('crm_start')[1]['kunden'] if k['key'] == zwei_['key'])
    check('… erneut gespeichert: beide Änderungen da', (z_['telefon'], z_['strasse']) == ('0431 777', 'Neue Str. 1'), z_)
    ctx.close()

    # Master-Tabelle „Vertreter im Vergleich“: „Heute dran“ und „Überfällig“ wie in der Ansicht des Vertreters – ohne heute schon
    # Erreichte und ohne Bestellpausen (die stehen unter „Signale“). Musterfleischerei und Beispiel Catering hatten heute Kontakt.
    GESTERN = (heute_d - dt.timedelta(days=1)).isoformat()
    for k_ in ('kaaa111111111', 'kbbb222222222', 'kccc333333333'):
        assert Bb.call('crm_kunde_save', {'key': k_, 'felder': {'naechsterSchritt': 'Nachfassen', 'wiedervorlage': GESTERN}})[0] == 200
    ctx, pg = cockpit('gf', 'Konto-Passwort-9', '198.51.100.32')
    pg.click('[data-ck-wahl="alle"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-vergleich')
    tab_ = {b.get_attribute('data-ck-wahl'): (z_.locator('td[data-label="Heute dran"]').inner_text(), z_.locator('td[data-label="Überfällig"]').inner_text())
            for z_ in pg.locator('.crm-ck-vergleich tbody tr').all() for b in z_.locator('[data-ck-wahl]').all()}
    pg.screenshot(path=os.path.join(SH, 'crm_master_vergleich_1280.png'), full_page=True)
    ansicht_ = {}
    for nr_ in ('11', '12'):
        pg.click(f'.crm-ck-vergleich [data-ck-wahl="{nr_}"]'); pg.wait_for_function("!document.querySelector('#tab-cockpit .crm-ck-vergleich')")
        ansicht_[nr_] = (pg.inner_text('#tab-cockpit .crm-ck-heute h3 .crm-pille'), str(pg.locator('#tab-cockpit .crm-ck-heute > ul .wann.ueber').count()))
        pg.click('[data-ck-wahl="alle"]'); pg.wait_for_selector('#tab-cockpit .crm-ck-vergleich')
    check('Master-Tabelle: „Heute dran“ und „Überfällig“ wie in der Ansicht des Vertreters (Vera 1, Tom 0 – heute schon erreichte zählen nicht)',
          {n_: tab_[n_] for n_ in ansicht_} == ansicht_ == {'11': ('1', '1'), '12': ('0', '0')}, (tab_, ansicht_))
    ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)

# Protokoll (Sicherheitsaudit run-4): Vorgänge des CRM tragen Kundenzahlen – ohne „CRM ansehen“ und ohne „Kunden ansehen“ nur als Vorgang
st, r_ = A.call('user_save', {'id': '', 'name': 'Lotte Protokoll', 'username': 'lotte', 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-56',
                              'mustChange': False, 'grant': ['protokoll.sehen']})
LO = Client('198.51.100.23'); LO.call('login', {'username': 'lotte', 'password': 'Leser-Zugang-56'})
st, r = LO.call('log'); crm_e = [e for e in r.get('entries', []) if e.get('a') == 'crm']
st2, r2 = A.call('log'); crm_a = [e for e in r2.get('entries', []) if e.get('a') == 'crm']
check('Protokoll ohne CRM- und Kundenrecht: CRM-Vorgänge maskiert (ohne Details), mit Recht vollständig', st == 200 and crm_e
      and all(e.get('masked') and e['s'] == 'Vorgang im CRM' and 'd' not in e for e in crm_e)
      and any('d' in e for e in crm_a) and not any(e.get('masked') for e in crm_a), (st, crm_e[:2]))
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
