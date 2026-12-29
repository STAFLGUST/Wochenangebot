"""Erfundener Betrieb für die Übungen des Moduls Lernen: Mitarbeiter, Kunden, Angebot, Bestand und Vorgänge aller Module.

Alle Namen, Nummern und Adressen sind ausgedacht. Diese Daten stehen später in den Übungen – hier deshalb nie echte eintragen
(GR-007). Tage zählen ab HEUTE, dem festen Tag des Testservers (tests/run_e2e.py, UHR). Fast alles entsteht über die echte
Schnittstelle, damit es immer zum heutigen Datenformat passt; nur Umsätze und Kunden schreibt anlegen() direkt."""
import base64
import datetime as dt
import json
import pathlib
import random
import re

from kunden_hilfe import Client
from umgebung import FIX, storage_raw, storage_write

HEUTE = dt.date(2027, 4, 13)
PASSWORT, PASSWORT_ADMIN = 'Uebung-Zugang-77', 'Sicheres-Passwort-1'
DATEIEN = pathlib.Path(__file__).parent / 'dateien'
# Benutzername: (Name, Rolle, zusätzliche Rechte)
LEUTE = {
    'lorenz': ('Vera Lorenz', 'admin', []),
    'claussen': ('Nina Claußen', 'editor', ['crm.bearbeiten', 'crm.mhd_ware', 'kunden.sehen', 'einzelangebote.sehen', 'einzelangebote.bearbeiten', 'wochenangebot.senden', 'versand.zugang']),
    'reimers': ('Tom Reimers', 'editor', ['crm.bearbeiten']),
    'petersen': ('Jens Petersen', 'viewer', ['hausmeister.bearbeiten']),
    'kroeger': ('Sabine Kröger', 'viewer', ['hausmeister.melden']),
    'albers': ('Marion Albers', 'viewer', ['hr.verwalten', 'hr.genehmigen', 'hr.uebersicht']),
    'behn': ('Tim Behn', 'viewer', ['hausmeister.melden']),
    'wulf': ('Katja Wulf', 'viewer', ['qs.freigeben', 'qs.verwalten']),
    'brandt': ('Oliver Brandt', 'viewer', ['qs.nachweis', 'qs.bearbeiten']),
    'jensen': ('Mia Jensen', 'viewer', ['marketing.bearbeiten']),
    'schroeder': ('Paul Schröder', 'viewer', ['leergut.verwalten', 'containerimport.eudr_bearbeiten', 'controlling.umsatz_sehen']),
    'vogt': ('Lena Vogt', 'viewer', ['rewe.bearbeiten']),
    'ohlsen': ('Henrik Ohlsen', 'viewer', ['rewe.verwalten', 'rewe.exportieren', 'marketing.freigeben']),
}
# Nummer: (Firma, Gruppe, Straße, PLZ, Ort, Vertreter, Ansprechpartner)
KUNDEN = {
    '20101': ('Restaurant Elbblick', '11', 'Hafenstraße 12', '20359', 'Hamburg', '11', 'Herr Baum'),
    '20102': ('Gasthaus Zur Eiche', '11', 'Dorfstraße 4', '22926', 'Ahrensburg', '11', 'Frau Eicke'),
    '20103': ('Hotel Seestern', '30', 'Strandallee 88', '23669', 'Timmendorfer Strand', '12', 'Herr Wendt'),
    '20104': ('Fleischerei Holm', '5', 'Marktplatz 3', '24103', 'Kiel', '12', 'Frau Holm'),
    '20105': ('Kantine Nordlicht', '15', 'Werftweg 1', '20457', 'Hamburg', '11', 'Herr Sommer'),
    '20106': ('Steakhaus Rindwerk', '11', 'Lange Reihe 40', '20099', 'Hamburg', '11', 'Frau Rinke'),
    '30201': ('REWE Markt Ahorn', '98', 'Ahornweg 1', '22041', 'Hamburg', '', ''),
    '30202': ('REWE Markt Birkenau', '98', 'Birkenallee 12', '22145', 'Hamburg', '', ''),
    '30203': ('REWE Markt Hafenblick', '98', 'Kaistraße 9', '20457', 'Hamburg', '', ''),
    '30204': ('REWE Markt Marktgasse', '98', 'Marktgasse 5', '23552', 'Lübeck', '', ''),
}
# Artikel des Angebots aus tests/fixtures/data-seed, die im Übungsbetrieb übrig bleiben
ARTIKEL = ['10601', '10823', '10701', '10919', '10002', '10435', '11848', '11686', '11662', '10605', '10705', '10441', '10202', '10007']


def tag(plus=0):
    return (HEUTE + dt.timedelta(days=plus)).isoformat()


def dokument(name):
    roh = storage_raw(name)
    return json.loads(roh.split('?>\n', 1)[-1])


class Betrieb:
    """Meldet Mitarbeiter bei Bedarf an und ruft Aktionen in ihrem Namen auf."""

    def __init__(self):
        self.sitzung, self.id = {}, {}

    def __call__(self, wer, aktion, daten=None):
        pw = PASSWORT_ADMIN if wer == 'admin' else PASSWORT
        if wer not in self.sitzung:
            self.sitzung[wer] = Client(f'198.51.100.{20 + len(self.sitzung)}')
            self._ja(wer, 'login', *self.sitzung[wer].call('login', {'username': wer, 'password': pw}))
        c = self.sitzung[wer]
        code, r = c.call(aktion, daten)
        if code == 403 and r.get('code') in ('confirmation_required', 'reauth_required'):
            c.call('reauth', {'password': pw})
            code, r = c.call(aktion, daten)
        return self._ja(wer, aktion, code, r)

    @staticmethod
    def _ja(wer, aktion, code, r):
        assert code == 200, f'{aktion} ({wer}): {code} {json.dumps(r, ensure_ascii=False)[:600]}'
        return r


def anlegen():
    """Legt den ganzen Betrieb auf einem frischen Testserver an."""
    b, zufall = Betrieb(), random.Random(7)
    mitarbeiter(b)
    kunden(b)
    angebot(b)
    bestand(b, zufall)
    umsatz(b, zufall)
    crm(b)
    vorgaenge(b)
    hr(b)
    marketing(b)
    leergut(b)
    rewe(b)
    qs(b)
    container(b)
    hausmeister(b)


def mitarbeiter(b):
    abteilungen = ['Geschäftsführung', 'Verkauf', 'Buchhaltung', 'Lager', 'Produktion', 'Qualität', 'Technik']
    b('admin', 'abteilungen_save', {'rev': 0, 'groups': [{'nr': str(10 * i), 'name': n} for i, n in enumerate(abteilungen, 1)]})
    storage_write('vertreter', {'rev': 1, 'groups': [{'nr': nr, 'name': LEUTE[u][0], 'kurz': k, 'telefon': '', 'plz': '', 'ort': '', 'land': 'DE'} for nr, u, k in (('11', 'claussen', 'NC'), ('12', 'reimers', 'TR'))]})
    for u, (name, rolle, rechte) in LEUTE.items():
        b('admin', 'user_save', {'id': '', 'name': name, 'username': u, 'role': rolle, 'active': True, 'password': PASSWORT, 'mustChange': False, 'email': f'{u}@example.org',
                                 **({'grant': rechte} if rechte else {}), **({'vertreter': {'claussen': '11', 'reimers': '12'}[u]} if u in ('claussen', 'reimers') else {})})
    b.id = {x['username']: x['id'] for x in b('admin', 'users')['users']}


def kunden(b):
    b('admin', 'kundengruppen_save', {'rev': 0, 'groups': [{'nr': n, 'name': t} for n, t in (('5', 'Fleischereien'), ('11', 'Restaurants'), ('15', 'Großküchen'), ('30', 'Hotels'), ('98', 'REWE Direktanlieferung'))]})
    b('admin', 'versandarten_save', {'rev': 0, 'quelle': 'Übung', 'groups': [{'nr': '1', 'name': 'Direktlieferung'}, {'nr': '2', 'name': 'Abholung'}]})
    alt = '2026-10-01T08:00:00Z'
    storage_write('kunden', {'rev': 1, 'updatedAt': alt, 'customers': [
        {'id': f'k{i:012x}', 'nr': nr, 'gruppe': g, 'vertreter': v, 'vertreter2': '', 'firma': f, 'ansprechpartner': ap, 'strasse': s, 'plz': p, 'ort': o, 'land': '', 'email': f'kunde{nr}@example.org',
         'telefon': f'040 5550{i:03}', 'notiz': '', 'angebote': [], 'active': True, 'login': None, 'mailAngebot': g != '98', 'created': alt, 'changed': alt}
        for i, (nr, (f, g, s, p, o, v, ap)) in enumerate(KUNDEN.items())]})


def angebot(b):
    """Veröffentlicht Vorwoche und Woche, legt das Kundenangebot „Gastronomie Nord“ an und beginnt den Entwurf für die nächste Woche."""
    kw = HEUTE.isocalendar().week
    d = b('admin', 'draft')
    m, rev = d['draft'] or d['published'], d['revision']
    m['items'] = list({i['code']: i for i in reversed(m['items']) if i['code'] in ARTIKEL}.values())[::-1]
    for i in m['items']:
        i['name'] = i['name'].replace(', frisch', '')
        i['origin'], i['condition'] = {'g2': 'EG', 'g6': ''}.get(i['groupId'], '4xD'), 'frisch'   # sonst vereinheitlicht der Eingabebereich beim Öffnen
        i['price'] = {'status': 'value', 'value': round(round(i['price']['value'] * 20) / 20, 2), 'raw': ''}
    m['groups'] = [g for g in m['groups'] if g['id'] in {i['groupId'] for i in m['items']}]
    b('admin', 'vkgruppen_save', {'rev': 0, 'quelle': 'Übung', 'groups': [{'nr': str(1000 + 10 * i), 'name': re.sub('[„“"]', '', g['name'])[:60]} for i, g in enumerate(m['groups'])]})
    gruppe = {g['id']: str(1000 + 10 * i) for i, g in enumerate(m['groups'])}
    b('admin', 'master_save', {'rev': b('admin', 'master')['master']['rev'], 'articles': [{'code': i['code'], 'name': i['name'], 'category': i['category'], 'origin': i['origin'], 'condition': i['condition'],
                               'vkGruppe': gruppe[i['groupId']], 'gtin': '', 'nameWawi': i['name']} for i in m['items']]})
    o = b('admin', 'offers')
    b('admin', 'offers_save', {'rev': o['rev'], 'offers': [{'id': 'gastro', 'name': 'Gastronomie Nord', 'fallback': 'std', 'gruppen': ['11', '30']}]})
    for woche in (kw - 1, kw):
        m['meta'].update(week=woche, year=2027, title=f'Freibleibendes Angebot für die KW {woche} - 2027', source='')
        for i in m['items'][::3]:
            i['price']['value'] = round(i['price']['value'] + .2, 2)
        for i in m['items'][:5]:
            i.setdefault('variants', {})['gastro'] = {'status': 'value', 'value': round(i['price']['value'] - .5, 2)}
        b('admin', 'publish', {'model': m, 'revision': rev})
        d = b('admin', 'draft')
        m, rev = d['draft'] or d['published'], d['revision']
    m['meta'].update(week=kw + 1, title=f'Freibleibendes Angebot für die KW {kw + 1} - 2027')
    m['items'][3]['price']['value'] = round(m['items'][3]['price']['value'] - 1, 2)
    b('claussen', 'save_draft', {'model': m, 'revision': b('claussen', 'draft')['revision']})


def bestand(b, zufall):
    """Lädt drei Bestandslisten hoch, die letzte von heute. Entrecôte läuft bald ab."""
    preise = {i['code']: (i['name'], i['price']['value']) for i in b('admin', 'draft')['published']['items']}
    for vor in (14, 7, 0):
        artikel = []
        for n, (code, (name, preis)) in enumerate(preise.items()):
            partien = [{'lot': f'P-{4100 + n * 3 + l}', 'marke': '', 'arrival': tag(-vor - 3 - l), 'mhd': tag(5 + l * 9 if code == '10701' else 16 + n + l * 6), 'kolli': 6 + n, 'kg': round(zufall.uniform(60, 320), 1),
                        'ek': round(preis * .86, 2)} for l in range(1 + n % 2 + (code == '10701'))]
            artikel.append({'code': code, 'name': name, 'kg': round(sum(p['kg'] for p in partien), 1), 'mhd': partien[0]['mhd'], 'mhdKg': partien[0]['kg'], 'lots': partien})
        kommt = [{'code': c, 'name': preise[c][0], 'lot': f'Z-{700 + i}', 'marke': '', 'arrival': tag(3 + i * 2), 'mhd': None, 'kolli': 20, 'kg': 600.0, 'ek': None} for i, c in enumerate(('10601', '10919'))]
        b('admin', 'stock_import', {'date': tag(-vor), 'source': f'Partieliste_{HEUTE - dt.timedelta(days=vor):%d%m%Y}.csv', 'articles': artikel, 'incoming': kommt})


def umsatz(b, zufall):
    """Schreibt Umsätze seit Januar 2026 im Format des Imports (app/api/module/controlling)."""
    preise = {i['code']: i['price']['value'] for i in b('admin', 'draft')['published']['items']}
    codes, monate, t = ARTIKEL[:8], {}, dt.date(2026, 1, 2)
    while t < HEUTE:
        for n, (nr, k) in enumerate(KUNDEN.items()):
            if k[1] == '98' or t.weekday() != n % 5 or (nr == '20102' and t > HEUTE - dt.timedelta(days=40)):   # Gasthaus Zur Eiche bestellt seit Wochen nicht
                continue
            for c in codes[n % 3:n % 3 + 3]:
                kg = round(zufall.uniform(12, 45) * (1.1 if t.year > 2026 else 1), 1)
                euro = int(kg * preise[c] * zufall.uniform(94, 102))
                monate.setdefault(t.strftime('%Y-%m'), []).append([t.day, nr, c, max(1, int(kg // 15)), int(kg * 1000), euro, int(euro * .86), euro, 1, 1])
        t += dt.timedelta(days=1)
    kopf = {}
    for mo, z in monate.items():
        z.sort()
        storage_write('controlling-umsatzdaten/' + mo, {'monat': mo, 'hash': '0' * 64, 'zeilen': z})
        kopf[mo] = {'hash': '0' * 64, 'zeilen': len(z), 'pos': len(z), 'umsatz': sum(x[5] for x in z), 'menge': sum(x[4] for x in z), 'posOhne': 0, 'kunden': len({x[1] for x in z}), 'artikel': len({x[2] for x in z}),
                    'ersterTag': z[0][0], 'letzterTag': z[-1][0]}
    storage_write('controlling-umsatzdaten', {'rev': 1, 'monate': kopf, 'kunden': sorted({x[1] for z in monate.values() for x in z}), 'artikel': sorted({x[2] for z in monate.values() for x in z}),
                                              'importe': [{'t': tag() + 'T05:10:00Z', 'vonName': 'Vera Lorenz', 'quelle': 'Umsatz_2027.csv', 'zeitraum': ['2026-01-02', tag(-1)]}]})


def crm(b):
    segment = {'11': 'Gastronomie', '30': 'Gastronomie', '15': 'Catering', '5': 'Fleischerei'}
    kid = {k['nr']: k['id'] for k in dokument('kunden')['customers']}
    for n, (nr, (_, g, *_, v, ap)) in enumerate((x for x in KUNDEN.items() if x[1][1] != '98')):
        b({'11': 'claussen', '12': 'reimers'}[v], 'crm_kunde_save', {'key': kid[nr], 'felder': {'segment': segment[g], 'rhythmus1': ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag'][n % 5] + ' - wöchentlich',
          'kontakte': [{'name': ap, 'funktion': 'Küchenchef' if g != '5' else 'Inhaber', 'telefon': f'040 5550{n:03}', 'email': f'kunde{nr}@example.org', 'notiz': ''}], 'praeferenz': 'vormittags anrufen'}})
    for nr, wer, art, notiz, tage, schritt in (('20101', 'claussen', 'Telefonat', 'Karte für Mai besprochen, Roastbeef läuft gut.', 0, 'Angebot nachfassen'), ('20106', 'claussen', 'Besuch', 'Neuer Küchenchef, möchte Dry Aged probieren.', 0, 'Probe zusagen'),
                                               ('20105', 'claussen', 'Telefonat', 'Ab Mai größere Mengen.', 6, 'Wochenmengen abstimmen'), ('20103', 'reimers', 'Telefonat', 'Belegung gut, braucht mehr Filet.', 0, 'Filet anbieten')):
        b(wer, 'crm_aktivitaet', {'key': kid[nr], 'art': art, 'notiz': notiz, 'naechster': schritt, 'faellig': tag(tage)})
    d = dokument('crm-aktivitaeten')   # die Gespräche waren letzte Woche, sonst hieße es überall „heute schon Kontakt“
    storage_write('crm-aktivitaeten', {**d, 'liste': [{**x, 'at': tag(-7) + x['at'][10:]} for x in d['liste']]})


def vorgaenge(b):
    """Gibt zwei Kunden einen Zugang und lässt sie über das Portal bestellen."""
    b('admin', 'bestell_settings_save', {'enabled': True, 'to': 'verkauf@example.org', 'copy': False})
    kid = {k['nr']: k for k in dokument('kunden')['customers']}
    for nr, mengen in (('20101', (2, 3)), ('20106', (1, 4))):
        k = kid[nr]
        b('admin', 'kunde_save', {'rev': b('admin', 'kunden')['rev'], 'id': k['id'], 'firma': k['firma'], 'nr': nr, 'email': k['email'], 'active': True, 'angebote': ['gastro'], 'ansprechpartner': k['ansprechpartner'],
                                  'login': {'username': 'kunde' + nr, 'password': 'Kantine-Kennwort-5', 'mustChange': False, 'active': True}})
        c = Client('198.51.100.' + nr[-2:])
        b._ja(nr, 'kunde_login', *c.call('kunde_login', {'username': 'kunde' + nr, 'password': 'Kantine-Kennwort-5'}))
        o = c.call('offer&angebot=gastro')[1]['offer']
        b._ja(nr, 'kunde_bestellung', *c.call('kunde_bestellung', {'angebot': 'gastro', 'publishedAt': o['publishedAt'], 'positions': [{'id': i['id'], 'qty': q} for i, q in zip(o['items'], mengen)], 'referenz': '', 'requestId': f'uebung-{nr}-0000000001'}))


def hr(b):
    rev = b('admin', 'mitarbeiter_hr')['rev']
    for n, (u, abteilung) in enumerate({'albers': '30', 'claussen': '20', 'reimers': '20', 'behn': '40', 'schroeder': '40', 'petersen': '40', 'kroeger': '50', 'wulf': '60', 'brandt': '60', 'jensen': '20', 'vogt': '20', 'ohlsen': '20', 'lorenz': '10'}.items(), 1):
        for jahr, rest in ((2026, 0), (2027, n % 4)):
            rev = b('admin', 'mitarbeiter_hr_save', {'nutzer': b.id[u], 'rev': rev, 'abteilungNr': abteilung, 'pos': n, 'jahr': jahr, 'anspruch': 30 if n % 3 else 28, 'uebertrag': rest, 'eintritt': f'{2005 + n}-04-01', 'personalnummer': str(1000 + n)})['rev']
    for u, von, bis, vertretung in (('petersen', '2027-04-22', '2027-04-23', 'behn'), ('schroeder', '2027-05-10', '2027-05-14', 'behn'), ('claussen', '2027-06-07', '2027-06-11', 'reimers')):
        b(u, 'hr_antrag', {'von': von, 'bis': bis, 'vertretung': b.id[vertretung], 'ueberziehen': True})
    for wer in ('behn', 'albers'):   # haben ihr Jahr geplant und noch fünf Tage frei
        for von, bis in (('2027-07-26', '2027-08-13'), ('2027-10-04', '2027-10-08'), ('2027-12-27', '2027-12-30')):
            b('lorenz', 'hr_eintrag_save', {'person': b.id[wer], 'art': 'U', 'von': von, 'bis': bis})
    for e in b('albers', 'hr_offen')['offen']:
        if 'Petersen' in json.dumps(e, ensure_ascii=False):
            b('albers', 'hr_entscheiden', {'id': e['id'], 'entscheidung': 'genehmigt'})


def marketing(b):
    e = b('jensen', 'marketing_start')['einstellungen']
    erster = {k: e[k][0]['id'] for k in ('formate', 'saeulen', 'marken', 'kanaele')}
    for titel, tage, stufen in (('Reel: So reift ein Dry-Aged-Rücken', 2, ['freigabe']), ('Karussell: Fünf Tipps fürs Schmoren', 6, ['produktion']), ('Hinter den Kulissen: Zerlegung am Morgen', 9, ['planung'])):
        x = b('jensen', 'marketing_beitrag_save', {'felder': {'titel': titel, 'veroeffentlichung': tag(tage) + 'T18:00', 'format': erster['formate'], 'saeule': erster['saeulen'], 'marke': erster['marken'], 'kanaele': [erster['kanaele']],
              'verantwortlich': b.id['jensen'], 'text': 'Vier Wochen Geduld, dann beginnt der Genuss.', 'hashtags': '#dryaged', 'checkliste': [{'text': 'Skript', 'erledigt': True}, {'text': 'Dreh', 'erledigt': 'freigabe' in stufen}]}})['beitrag']
        for s in stufen:
            b('jensen', 'marketing_beitrag_save', {'id': x['id'], 'felder': {}, 'status': s})


def leergut(b):
    bewegung = lambda partner, vor, beleg, ab, zu: {'partner': partner, 'datum': tag(-vor), 'typ': 'bewegung', 'abgang': ab, 'zugang': zu, 'beleg': beleg}
    b('schroeder', 'leergut_import', {'ersetzen': True, 'paket': {'format': 'stafl-leergut', 'version': 1, 'erstellt': tag(), 'hinweis': 'Übung',
      'lademittel': [{'id': 'e2', 'name': 'E2-Kiste', 'wert': 5.5}, {'id': 'h1', 'name': 'H1-Palette', 'wert': 36}, {'id': 'eu', 'name': 'Europalette', 'wert': None}],
      'partner': [{'schluessel': 'spedition', 'name': 'Spedition Nord', 'art': 'spedition', 'mandant': 'standard', 'fristTage': 14, 'lademittel': ['e2', 'h1']}, {'schluessel': 'kuehlhaus', 'name': 'Kühlhaus Hafen', 'art': 'kuehlhaus', 'mandant': 'standard', 'fristTage': 14, 'lademittel': ['e2', 'h1']}],
      'bewegungen': [{'partner': 'spedition', 'datum': '2027-02-28', 'typ': 'anfang', 'abgang': {'e2': 400, 'h1': 20}, 'zugang': {}, 'text': 'Anfangsbestand'}, bewegung('spedition', 25, 'LS-5512', {'e2': 320, 'h1': 18}, {'e2': 250, 'h1': 14}),
                     bewegung('spedition', 18, 'LS-5538', {'e2': 160, 'h1': 8}, {'e2': 180, 'h1': 10}), bewegung('spedition', 5, 'LS-5561', {'e2': 280, 'h1': 12}, {'e2': 300, 'h1': 14}), bewegung('kuehlhaus', 8, 'LS-5549', {'e2': 90, 'h1': 6}, {})],
      'abstimmungen': [{'partner': 'spedition', 'stichtag': '2027-03-31', 'eingang': tag(-4), 'saldo': {'e2': 450, 'h1': 22}, 'status': 'offen', 'quelle': 'Packmittelkonto März'}], 'abschreibungen': [], 'inventur': []}})


def rewe(b):
    woche = lambda t: '%d-%02d' % t.isocalendar()[:2]
    wochen = [woche(HEUTE - dt.timedelta(weeks=i)) for i in range(9, -1, -1)]
    maerkte = []
    for i, nr in enumerate(k for k, x in KUNDEN.items() if x[1] == '98'):
        name, _, strasse, plz, ort, *_ = KUNDEN[nr]
        maerkte.append({'kdNr': nr, 'reweNr': str(40000001 + i), 'name': name, 'strasse': strasse, 'plz': plz, 'ort': ort, 'region': 'Nord', 'kauf': 'regelmaessig', 'telefon': f'040 5551{i:02}0', 'hinweis': 'Möchte viel Marmorierung' if not i else '',
                        'ansprechpartner': [{'name': ['Frau Lindner', 'Herr Okur', 'Frau Paulsen', 'Herr Vass'][i], 'rolle': 'Metzgerei'}], 'zustaendig': [{'ab': '2026-01', 'liste': 'Liste B' if i == 3 else 'Liste A'}],
                        'lieferweg': [{'ab': '2026-01', 'id': 'lager' if i % 2 else 'direkt'}], 'wochen': {w: {'s': 'bestellt', 'm': {'rb': 1 + (i + n) % 2}} if (i + n) % 3 else {'s': 'kein'} for n, w in enumerate(wochen)}, 'notizen': []})
    b('ohlsen', 'rewe_import', {'ersetzen': True, 'zuordnung': {'Liste A': b.id['vogt'], 'Liste B': b.id['ohlsen']}, 'paket': {'format': 'stafl-rewe', 'version': 1, 'erstellt': tag(), 'hinweis': 'Übung', 'maerkte': maerkte,
      'lieferwege': [{'id': 'lager', 'name': 'Zentrallager Nord', 'art': 'lager', 'bestellschluss': 'Freitag früh der Vorwoche'}, {'id': 'direkt', 'name': 'Direktbelieferung', 'art': 'direkt'}]}})
    b('ohlsen', 'rewe_stamm_save', {'artikel': [{**x, 'nr': str(10621 + i)} for i, x in enumerate(b('ohlsen', 'rewe_start')['artikel'])]})


def qs(b):
    fassung = lambda nr, datum: {'nr': nr, 'datum': datum, 'erstellt': 'OB', 'geprueft': 'KW', 'freigegeben': 'GF'}
    b('admin', 'qs_import', {'paket': {'format': 'stafl-qs', 'version': 1, 'hinweis': 'Übung',
      'kapitel': [{'id': i, 'titel': t, 'zustaendig': 'KW', 'vertreter': 'OB'} for i, t in (('1.4', 'Qualitätssicherung'), ('2.1', 'Wareneingang'), ('4.1', 'Hygiene und Reinigung'))],
      'personen': [{'id': 'KW', 'name': 'Katja Wulf', 'funktion': 'QMB'}, {'id': 'OB', 'name': 'Oliver Brandt', 'funktion': 'Stellv. QMB'}, {'id': 'GF', 'name': 'Vera Lorenz', 'funktion': 'Geschäftsführung'}],
      'dokumente': [{'nr': '1.4-A01', 'kapitel': '1.4', 'art': 'A', 'titel': 'Probenahme', 'versionen': [fassung(1, '2026-06-20')]}, {'nr': '2.1-A03', 'kapitel': '2.1', 'art': 'A', 'titel': 'Annahme von Frischfleisch', 'versionen': [fassung(1, '2026-09-08')]},
                    {'nr': '4.1-A01', 'kapitel': '4.1', 'art': 'A', 'titel': 'Reinigungsplan Produktion', 'versionen': [fassung(1, '2026-08-03')]}],
      'handbuch': [{'kapitel': '4.1', 'nr': '1.0', 'titel': 'Reinigung', 'text': 'Gereinigt wird nach Plan. Die Kontrolle erfolgt vor Arbeitsbeginn.'}],
      'pruefungen': [{'kapitel': '4.1', 'titel': 'Reinigungskontrolle Kühlhaus', 'beschreibung': 'täglich nach der Reinigung', 'intervall': 'arbeitstaeglich', 'start': tag(), 'sollwert': 'Sichtbar sauber', 'massnahme': 'Nachreinigen', 'zustaendig': 'OB'},
                     {'kapitel': '1.4', 'titel': 'Thermometer kalibrieren', 'beschreibung': 'alle Einstechthermometer', 'intervall': 'quartal', 'start': '2027-04-01', 'sollwert': 'Abweichung höchstens 0,5 °C', 'massnahme': 'Thermometer sperren', 'zustaendig': 'OB'}],
      'massnahmen': []}})
    kuerzel = {'KW': 'wulf', 'OB': 'brandt', 'GF': 'lorenz'}
    b('wulf', 'qs_stamm_save', {'personen': [{**p, 'mitarbeiter': b.id[kuerzel[p['id']]]} for p in b('wulf', 'qs_start')['personen']]})
    neu = b('brandt', 'qs_dokument_save', {'kapitel': '4.1', 'art': 'F', 'nr': '4.1-F02', 'titel': 'Reinigungsnachweis Kühlhaus', 'zustaendig': 'KW', 'vertreter': 'OB', 'ablage': 'QM/4.1/Reinigungsnachweis.docx'})['dokument']
    b('brandt', 'qs_version_schritt', {'dokument': neu['id'], 'rev': neu['rev'], 'schritt': 'einreichen'})


def container(b):
    b('admin', 'lieferanten_save', {'rev': 0, 'quelle': 'Übung', 'groups': [{'nr': '70012', 'name': 'Frigorifico Beispiel S.A.', 'kurz': 'FRIGOBSP', 'ort': 'Montevideo'}, {'nr': '70020', 'name': 'Carnes del Sur Ltda.', 'kurz': 'CARNESUR', 'ort': 'Montevideo'}]})
    for partie, lieferant, stand, kg, fahrt in (('P-270401', '70012', 'unterwegs', '24500', {'schiff': 'Beispiel Express', 'etd': tag(-20), 'eta': tag(6)}), ('P-270402', '70020', 'gekauft', '22800', {'etd': tag(12), 'eta': tag(38)})):
        neu = b('schroeder', 'containerimport_eudr_sendung_save', {'id': '', 'rev': 0, 'partie': partie, 'akte': '', 'stand': stand, 'nummer': '', 'lieferantNr': lieferant, 'lieferant': '', 'land': 'UY', 'ware': 'Rindfleisch, gekühlt, ohne Knochen', 'hs': '0201',
          'mengeKg': kg, 'container': '', 'schlachtVon': '', 'schlachtBis': '', 'lose': '', 'betriebe': [], 'notiz': '', 'nachweis': {'erklaerung': '', 'rueckverfolgung': 'offen', 'haltung': 'offen', 'legalitaet': 'offen'}, 'dds': {'referenz': '', 'datum': ''}})
        s = next(x for x in neu['sendungen'] if x['partie'] == partie)
        b('schroeder', 'containerimport_tracking_save', {'id': s['id'], 'rev': s['rev'], 'reederei': '', 'bl': '', 'abgangshafen': 'Montevideo', 'zielhafen': 'Hamburg', **fahrt})


def hausmeister(b):
    b('lorenz', 'hausmeister_orte_save', {'rev': 0, 'orte': ['Kühlraum 1', 'Kühlraum 2', 'Rampe 3', 'Sozialraum EG', 'Treppenhaus', 'Hof']})
    nr = iter(range(1, 99))

    def foto(wer, name):
        roh = (DATEIEN / name).read_bytes()
        return b(wer, 'hausmeister_foto_hochladen', {'groesse': len(roh), 'daten': base64.b64encode(roh).decode()})['foto']

    def neu(wer, titel, ort, eile, text='', bild=''):
        return b(wer, 'hausmeister_einstellen', {'schluessel': f'{next(nr):032x}', 'titel': titel, 'ort': ort, 'eile': eile, 'termin': '', 'text': text, 'fotos': [{'gross': foto(wer, bild), 'klein': foto(wer, bild)}] if bild else []})['aufgabe']['id']
    lampe = neu('kroeger', 'Lampe flackert', 'Treppenhaus', 'woche')
    b('petersen', 'hausmeister_schritt', {'schluessel': f'{next(nr):032x}', 'id': lampe, 'schritt': 'warten', 'fotos': [], 'grund': 'rueckfrage', 'text': 'Welche genau, unten oder im 1. Stock?'})
    neu('kroeger', 'Wasserhahn tropft', 'Sozialraum EG', 'woche', 'Am Spülbecken links.', 'wasserhahn.jpg')
    neu('behn', 'Thermometer zeigt nichts an', 'Kühlraum 2', 'woche')
