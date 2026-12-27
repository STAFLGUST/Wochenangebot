"""Unterangebote (Inhaber 09.12.2026, module/angebot/unterangebot.php): ein Kundenangebot mit den Artikeln eines anderen
Angebots (Basis), jeder Preis plus Aufschlag in €/kg. Schnittstelle: Stammdaten → Angebote (offers_save) mit Prüfung
(Aufschlag fehlt, außerhalb 0–100, Text, Basis keine Zeichenkette, eigene oder unbekannte Basis, Basis selbst
Unterangebot, Basis löschen, Angebot mit eigenen Artikeln), Regel „eigene Artikelliste“ erzwungen, ältere Fenster ohne
Angabe behalten die Einstellung, null hebt sie auf. Wie jede Preisänderung gilt eine Regel erst mit dem Veröffentlichen:
vorher Vorschau mit der eingestellten, Kunden mit der veröffentlichten Regel, Zeile im Modul Versand, Veröffentlichen ohne
Entwurf, danach lehnt der Server einen Bestellwunsch auf dem alten Stand ab. Auflösung: Artikel, Bezeichnungen und
Reihenfolge der Basis (ohne deren Werbung), Grund- und Zusatzpreise, Sonderposten und „statt“-Preis plus Aufschlag, „auf
Anfrage“ bleibt; Basis Wochenangebot; Kunden sehen nur Name und Preise, nie Basis oder Aufschlag (GR-002); Preisänderung
der Basis mit dem Veröffentlichen; Bestellwunsch rechnet der Server (GR-004); Wochenablage mit Regel und damaliger Basis
(GR-106); Kopieren abgelehnt; Artikelpreise-Import ohne Unterangebote, mit Hinweis. Oberfläche: Stammdaten → Angebote
(Auswahl, Aufschlag, Prüfung, Meldung), Angebotsleiste „Unterangebote“ öffnet die Vorschau mit den berechneten Preisen,
1280/390 px, keine JavaScript-Fehler. Nur Testdaten."""
import json
import sys

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client
from smtp_test import TestSmtp
from umgebung import BASE, SH, SMTP_PORT, shot, storage_raw

PW = 'Sicheres-Passwort-1'
KPW = 'Start-Kennwort-42'   # vorhandenes Test-Passwort (.gitleaks.toml)
BE, UB, UW = 'bela', 'bela-plus', 'chefs-culinar'   # UW: bestehendes Angebot „folgt dem Wochenangebot“ ohne eigene Artikel
res = []


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def doc(name):
    raw = storage_raw(name) or 'null'
    return json.loads(raw.split('\n', 1)[1] if raw.startswith('<?php') else raw)


smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
A = Client('198.51.100.61')
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200


def entwurf():
    d = A.call('draft')[1]
    return d['draft'] or d['published'], d['revision']


def definitionen():
    return {o['id']: o for o in A.call('offers')[1]['offers']}


def speichern(zeilen):
    """offers_save mit allen Kundenangeboten (zeilen ersetzt bzw. ergänzt Einträge gleicher ID, name None löscht)"""
    of = A.call('offers')[1]
    neu = {z['id']: z for z in zeilen}
    liste = [neu.pop(o['id'], o) for o in of['offers'] if o.get('art') != 'sonder'] + list(neu.values())
    return A.call('offers_save', {'rev': of['rev'], 'offers': [o for o in liste if o.get('name')]})


def artikel(oid, client=A, draft=True):
    """Aufgelöstes Angebot: (Status, Artikel nach ID, Kopf, Rohantwort)"""
    st, r, raw = client.call('offer' + ('&draft=1' if draft else '') + f'&angebot={oid}', raw=True)
    o = r.get('offer') or {}
    return st, {i['id']: i for i in o.get('items', [])}, o.get('meta', {}), raw


def wert(oid, iid, client=A, draft=True):
    return artikel(oid, client, draft)[1].get(iid, {}).get('price', {}).get('value')


def veroeffentlichen():
    vs = A.call('versand_start')[1]
    st, r = A.call('versand_veroeffentlichen', {'revision': vs['aenderungen']['revision']})
    assert st == 200, r
    return A.call('draft')[1]['published']['publishedAt']


def versand_zeilen():
    return [z for z in A.call('versand_aenderungen')[1]['zeilen'] if z['name'] == 'Unterangebot']


# ---------- Testdaten: Basis „Bela“ mit eigener Artikelliste, Kundengruppen ----------
assert A.call('kundengruppen_save', {'rev': A.call('kundengruppen')[1]['rev'], 'groups': [{'nr': '10', 'name': 'Gastronomie'}, {'nr': '20', 'name': 'Handel'}]})[0] == 200
assert speichern([{**definitionen()[BE], 'fallback': 'hidden'}])[0] == 200
m, rev = entwurf()
frei = [i for i in m['items'] if i.get('code') and not i.get('variants') and not i.get('namen') and not i.get('sale')]
a, b = frei[0], frei[1]
a['variants'] = {BE: {'status': 'value', 'value': 10.0, 'alt': [{'status': 'value', 'value': 9.5, 'label': 'ab 50 kg'}]}}
a['namen'] = {BE: 'Bela-Bezeichnung A'}
b['variants'] = {BE: {'status': 'request'}}
frei[2]['price'] = {'status': 'none', 'raw': '12,50 ab 500 kg'}   # Altbestand: Zelltext, aus dem kein Preis gelesen wurde
s = {'id': 'unter-sale', 'code': None, 'name': 'Sonderposten ohne Nummer', 'category': 'Rind', 'origin': None, 'condition': 'frisch', 'groupId': a['groupId'],
     'price': {'status': 'value', 'value': 14.0}, 'altPrices': [], 'variants': {'std': {'status': 'hidden'}, BE: {'status': 'value', 'value': 12.0}}, 'sale': {'value': 9.0}}
m['items'].insert(0, s)
m.setdefault('meta', {}).setdefault('werbung', {})[BE] = {'titel': 'Bela-Aktion', 'artikel': [{'id': a['id']}]}
st, r = A.call('save_draft', {'model': m, 'revision': rev})
assert st == 200, r

# ---------- Stammdaten → Angebote: Prüfung ----------
NEU = {'id': UB, 'name': 'Wochenangebot Bela Plus', 'fallback': 'standard', 'gruppen': ['20']}
for name, u, text in (('ohne Aufschlag', {'basis': BE}, 'Aufschlag'), ('Aufschlag negativ', {'basis': BE, 'aufschlag': -0.1}, 'zwischen 0'),
                      ('Aufschlag über 100 €/kg', {'basis': BE, 'aufschlag': 100.5}, 'zwischen 0'), ('Aufschlag als Text', {'basis': BE, 'aufschlag': '0,20'}, 'Aufschlag'),
                      ('Basis keine Zeichenkette', {'basis': 7, 'aufschlag': 0.2}, 'Basisangebot'),
                      ('eigenes Basisangebot', {'basis': UB, 'aufschlag': 0.2}, 'eigenes Basisangebot'),
                      ('unbekanntes Basisangebot', {'basis': 'gibt-es-nicht', 'aufschlag': 0.2}, 'gibt es nicht')):
    st, r = speichern([{**NEU, 'unterangebot': u}])
    check(f'Prüfung: {name} abgelehnt', st == 422 and text in r.get('error', ''), (st, r.get('error')))
st, r = speichern([{**NEU, 'unterangebot': {'basis': BE, 'aufschlag': 0.2}}, {**definitionen()[UW], 'gruppen': ['10'], 'fallback': 'hidden', 'unterangebot': {'basis': 'std', 'aufschlag': 0.504}}])
check('Unterangebote gespeichert: neu (Basis Bela) und bestehendes Angebot (Basis Wochenangebot)', st == 200, r)
d = definitionen()
check('… Regel eingestellt, Aufschlag auf den Cent; neues Angebot mit eigener Artikelliste, das bestehende folgt bis zum Veröffentlichen weiter',
      d[UB].get('unterangebot') == {'basis': BE, 'aufschlag': 0.2} and d[UB]['fallback'] == 'hidden' and d[UW].get('unterangebot') == {'basis': 'std', 'aufschlag': 0.5}
      and d[UW]['fallback'] == 'standard', (d[UB], d[UW]))
check('… noch nicht veröffentlicht: keine geltende Regel, Zeilen im Modul Versand', 'unterangebotVeroeffentlicht' not in d[UB]
      and {(z['angebot'], z['nach']) for z in versand_zeilen()} == {(UB, 'wie „Wochenangebot Bela“ +0,20 €/kg'), (UW, 'wie „Wochenangebot“ +0,50 €/kg')}, versand_zeilen())
st, r = speichern([{'id': 'kette', 'name': 'Kette', 'unterangebot': {'basis': UB, 'aufschlag': 0.1}}])
check('Prüfung: Basis, die selbst ein Unterangebot ist, abgelehnt', st == 422 and 'selbst ein Unterangebot' in r.get('error', ''), (st, r.get('error')))
st, r = speichern([{'id': BE, 'name': None}])
check('Prüfung: Basisangebot löschen, solange ein Unterangebot darauf zeigt, abgelehnt', st == 422 and 'Basisangebot von' in r.get('error', '') and BE in definitionen(), (st, r))
st, r = speichern([{**definitionen()[BE], 'unterangebot': {'basis': 'std', 'aufschlag': 0.1}}])
check('Prüfung: Angebot mit eigenen Artikeln wird kein Unterangebot (Rückfall zeigte sonst alte Preise)', st == 422 and 'eigene Artikel (3)' in r.get('error', ''), (st, r.get('error')))
st, r = speichern([{k: v for k, v in o.items() if k != 'unterangebot'} for o in definitionen().values() if o.get('art') != 'sonder'])
check('älteres Fenster ohne Angabe: Unterangebot bleibt (GR-006)', st == 200 and definitionen()[UB].get('unterangebot') == {'basis': BE, 'aufschlag': 0.2}, definitionen()[UB])

# ---------- Auflösung im Entwurf (Vorschau mit der eingestellten Regel) ----------
_, basis, _, _ = artikel(BE)
st, unter, kopf, _ = artikel(UB)
check('Vorschau: dieselben Artikel in derselben Reihenfolge wie die Basis', st == 200 and list(unter) == list(basis) and len(unter) == 3, list(unter))
check('… Grundpreis plus Aufschlag, Bezeichnung der Basis', unter[a['id']]['name'] == 'Bela-Bezeichnung A' and unter[a['id']]['price'] == {'status': 'value', 'value': 10.2}, unter.get(a['id']))
check('… Zusatzpreise plus Aufschlag (Bezeichnung bleibt)', unter[a['id']]['altPrices'] == [{'status': 'value', 'value': 9.7, 'label': 'ab 50 kg'}], unter[a['id']].get('altPrices'))
check('… „auf Anfrage“ bleibt', unter[b['id']]['price'] == {'status': 'request'}, unter.get(b['id']))
check('… Sonderposten und „statt“-Preis plus Aufschlag', unter['unter-sale']['price'] == {'status': 'value', 'value': 9.2} and unter['unter-sale'].get('regular') == 12.2
      and unter['unter-sale'].get('sale'), unter.get('unter-sale'))
check('… Kopf: Name und ID des Unterangebots, ohne die Werbung der Basis (ihre Texte können deren Preise nennen)', kopf['offerId'] == UB
      and kopf['offerName'] == 'Wochenangebot Bela Plus' and 'werbung' not in kopf and artikel(BE)[2].get('werbung', {}).get('titel') == 'Bela-Aktion', kopf)
_, w, _, _ = artikel(UW)
_, std, _, _ = artikel('std')
check('Basis Wochenangebot: alle Artikel des Wochenangebots, jeder Preis plus 0,50 €/kg', list(w) == list(std) and all(
    w[i]['price'] == {**{k: v for k, v in x['price'].items() if k != 'raw'}, **({'value': round(x['price']['value'] + 0.5, 4)} if x['price'].get('status') == 'value' else {})}
    for i, x in std.items()), len(w))
check('… ohne den Zelltext des Uploads (raw = Preis der Basis, verriete den Aufschlag – GR-002)', any('raw' in x['price'] for x in std.values())
      and not any('raw' in p for x in w.values() for p in [x['price'], *x.get('altPrices', [])]) and w[frei[2]['id']]['price'] == {'status': 'none'},
      (w[frei[2]['id']], next(iter(w.values()), {})))

# ---------- Veröffentlichen, Kunden ----------
KUNDEN = []


def kunde(nr, gruppe):
    st, r = A.call('kunde_save', {'rev': A.call('kunden')[1]['rev'], 'firma': 'Testkunde ' + nr, 'nr': nr, 'email': nr.lower() + '@example.org', 'active': True, 'gruppe': gruppe,
                                  'angebote': [], 'login': {'username': nr.lower(), 'password': KPW, 'mustChange': False, 'active': True}})
    assert st == 200, r
    c = Client('198.51.100.' + str(70 + len(KUNDEN)))
    KUNDEN.append(nr)
    assert c.call('kunde_login', {'username': nr.lower(), 'password': KPW})[0] == 200
    return c


K20, K10 = kunde('U20', '20'), kunde('U10', '10')
st, vor, _, _ = artikel(UB, K20, False)
check('vor dem Veröffentlichen: neues Unterangebot für seine Kunden noch leer', st == 200 and vor == {})
_, vor10, _, _ = artikel(UW, K10, False)
check('… bestehendes Angebot bleibt für seine Kunden wie bisher (Wochenpreise, nicht leer)', len(vor10) == len(std) and vor10[a['id']]['price'] == std[a['id']]['price'], len(vor10))
pub1 = veroeffentlichen()
d = definitionen()
check('veröffentlicht: Regeln gelten, beide mit eigener Artikelliste, Modul Versand ohne offene Zeile', d[UB].get('unterangebotVeroeffentlicht') == {'basis': BE, 'aufschlag': 0.2}
      and d[UW].get('unterangebotVeroeffentlicht') == {'basis': 'std', 'aufschlag': 0.5} and d[UW]['fallback'] == 'hidden' and not versand_zeilen(), (d[UB], d[UW]))
check('… Kunde des bestehenden Angebots sieht jetzt die Wochenpreise plus 0,50 €/kg', wert(UW, a['id'], K10, False) == round(std[a['id']]['price']['value'] + 0.5, 4))
_, w10, _, _ = artikel(UW, K10, False)
check('… und nicht den Wochenpreis selbst (kein Zelltext raw im Preis mit Wert)', w10 and not any('raw' in p for x in w10.values() for p in [x['price'], *x.get('altPrices', [])]
      if p.get('status') == 'value'), next(iter(w10.values()), {}))
ks = K20.call('kunde_status')[1]['kunde']['angebote']
check('Kunde der Gruppe 20: nur das Unterangebot, nur ID und Name', ks == [{'id': UB, 'name': 'Wochenangebot Bela Plus'}], ks)
st, its, _, raw = artikel(UB, K20, False)   # nach dem Veröffentlichen
check('Kunde bekommt das Unterangebot mit den Preisen plus Aufschlag', st == 200 and its.get(a['id'], {}).get('price', {}).get('value') == 10.2, (st, its.get(a['id'])))
check('… ohne Regel, Basis und Preisstruktur anderer Angebote (GR-002)', all(x not in raw for x in ('"unterangebot', '"aufschlag"', '"variants"', '"namen"', '"bela"', 'Bela-Aktion')), raw[:300])
check('… Basis „Bela“ selbst bleibt gesperrt (403)', K20.call(f'offer&angebot={BE}')[0] == 403)
check('Kunde der Gruppe 10: Unterangebot des Wochenangebots', K10.call(f'offer&angebot={UW}')[0] == 200 and K10.call(f'offer&angebot={UB}')[0] == 403)
check('nicht angemeldet: 401', Client('198.51.100.90').call(f'offer&angebot={UB}')[0] == 401)
pub = A.call('draft')[1]['published']
kw = '%04d-%02d' % (pub['meta']['year'], pub['meta']['week'])
damals = next((x for x in doc('angebot-woche/' + kw)['angebote'] if x['id'] == UB), {})
check('Wochenablage hält die veröffentlichte Regel fest (GR-106)', damals.get('unterangebotVeroeffentlicht') == {'basis': BE, 'aufschlag': 0.2}, damals)

# Kundenverwaltung ohne Modulzugang Angebot: Liste der Angebote für die Zuordnung, ohne Basis und Aufschlag
assert A.call('user_save', {'id': '', 'name': 'Kai Kunden', 'username': 'kai', 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-55', 'mustChange': False})[0] == 200
kai = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == 'kai')
assert A.call('user_save', {'id': kai, 'name': 'Kai Kunden', 'role': 'viewer', 'active': True, 'grant': ['verwaltung.zugang', 'kunden.sehen'], 'deny': ['angebot.zugang']})[0] == 200
V = Client('198.51.100.62')
assert V.call('login', {'username': 'kai', 'password': 'Leser-Zugang-55'})[0] == 200
st, r, raw = V.call('offers', raw=True)
check('Angebotsliste ohne Modulzugang Angebot: Name und Kundengruppen, kein Aufschlag, keine Basis', st == 200
      and next((o for o in r['offers'] if o['id'] == UB), None) == {'id': UB, 'name': 'Wochenangebot Bela Plus', 'fallback': 'hidden', 'gruppen': ['20']} and 'aufschlag' not in raw and 'unterangebot' not in raw, raw[:600])

# ---------- Aufschlag ändern: gilt erst mit dem Veröffentlichen ----------
check('Aufschlag auf 0,35 €/kg geändert', speichern([{**definitionen()[UB], 'unterangebot': {'basis': BE, 'aufschlag': 0.35}}])[0] == 200)
check('… Kunde sieht weiter den veröffentlichten Preis, Vorschau den neuen', wert(UB, a['id'], K20, False) == 10.2 and wert(UB, a['id']) == 10.35)
check('… Zeile im Modul Versand: +0,20 → +0,35 €/kg', [(z['angebot'], z['von'], z['nach']) for z in versand_zeilen()] == [(UB, 'wie „Wochenangebot Bela“ +0,20 €/kg', 'wie „Wochenangebot Bela“ +0,35 €/kg')], versand_zeilen())
assert A.call('bestell_settings_save', {'enabled': True, 'to': 'orders@example.org', 'copy': False})[0] == 200
best = {'angebot': UB, 'publishedAt': pub1, 'positions': [{'id': a['id'], 'qty': 2, 'price': 0.01}], 'requestId': 'unter-bestellung-0001'}


def bestellung(daten):
    st, r = K20.call('kunde_bestellung', daten)
    return st, next((x for x in doc('bestellungen') if x.get('nr') == r.get('nr')), {}) if st == 200 else r


st, o1 = bestellung(best)
check('… Bestellwunsch dazwischen: Preis mit dem veröffentlichten Aufschlag (10,20), nicht mit dem gespeicherten', st == 200 and o1['positions'][0]['price'] == 10.2, (st, o1))
pub2 = veroeffentlichen()
check('veröffentlicht ohne Entwurf: Kunde sieht 10,35', pub2 != pub1 and wert(UB, a['id'], K20, False) == 10.35)
check('Bestellwunsch auf dem Stand vor dem neuen Aufschlag: abgelehnt (409)', bestellung({**best, 'requestId': 'unter-bestellung-0002'})[0] == 409)

# ---------- Damalige Basis in der Wochenablage ----------
assert speichern([{**definitionen()[BE], 'fallback': 'standard'}])[0] == 200
st, r = A.call(f'angebot_woche&woche={kw}&angebot={UB}')
alt_w = {i['id']: i for i in (r.get('offer') or {}).get('items', [])}
check('Wochenablage: Basis heute auf „folgt dem Wochenangebot“ (Kunden sehen das sofort: mehr Artikel) – die Woche zeigt weiter die damalige Basis (3 Artikel, 10,35)',
      st == 200 and len(alt_w) == 3 and alt_w[a['id']]['price']['value'] == 10.35 and len(artikel(UB, K20, False)[1]) > 3, (st, len(alt_w)))
assert speichern([{**definitionen()[BE], 'fallback': 'hidden'}])[0] == 200

# ---------- Preisänderung der Basis: mit dem Veröffentlichen ----------
m, rev = entwurf()
ia = next(i for i in m['items'] if i['id'] == a['id'])
ia['variants'][BE]['value'] = 11.0
ia['variants'][UB] = {'status': 'value', 'value': 1.0}   # wie aus einem veralteten Fenster oder einem Entwurf aus einer älteren Version
assert A.call('save_draft', {'model': m, 'revision': rev})[0] == 200
check('Preis der Basis im Entwurf geändert: Kunde sieht weiter den veröffentlichten Stand, Vorschau 11,35', wert(UB, a['id'], K20, False) == 10.35 and wert(UB, a['id']) == 11.35)
pub3 = veroeffentlichen()
check('… nach dem Veröffentlichen folgt das Unterangebot der Basis', wert(UB, a['id'], K20, False) == 11.35)
check('… Einträge unter der ID des Unterangebots nimmt das Veröffentlichen heraus (Rückfall zeigte sie sonst)', not any(UB in (i.get('variants') or {}) for i in doc('angebot')['items']))
st, o1 = bestellung({**best, 'publishedAt': pub3, 'requestId': 'unter-bestellung-0003'})
check('Bestellwunsch aus dem Unterangebot: Preis Basis plus Aufschlag (nicht vom Browser, GR-004)', st == 200 and o1.get('angebot') == UB
      and o1['positions'][0]['price'] == 11.35 and o1['total'] == 22.7, (st, o1))

# ---------- Kopieren, Preisimport, Aufheben ----------
st, r = A.call('offer_kopieren', {'quelle': UB, 'name': 'Kopie Plus', 'rev': A.call('offers')[1]['rev'], 'revision': entwurf()[1]})
check('Unterangebot kopieren: abgelehnt mit Hinweis auf das Basisangebot', st == 422 and 'Basisangebot' in r.get('error', ''), (st, r))
zl = [{'zeile': 2, 'code': a['code'], 'gruppe': '20', 'preis': 44.0}]
pr = A.call('import_pruefen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': []}})[1]
check('Artikelpreise-Import: Hinweis auf die Kundengruppe des Unterangebots', any('Kundengruppen von Unterangeboten: 20' in h['text'] for h in pr.get('hinweise', [])), pr.get('hinweise'))
st, r = A.call('import_uebernehmen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': []}, 'stand': pr['stand']})
if st == 403 and r.get('code') == 'confirmation_required':
    assert A.call('reauth', {'password': PW})[0] == 200
    st, r = A.call('import_uebernehmen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': []}, 'stand': pr['stand']})
check('… keine Preise im Unterangebot', st == 200 and not any(UB in (i.get('variants') or {}) for i in entwurf()[0]['items']), (st, r))
st, r = speichern([{**definitionen()[UW], 'unterangebot': None}])
d = definitionen()[UW]
check('unterangebot null hebt die Regel auf: Vorschau leer, Kunden bis zum Veröffentlichen weiter mit dem Unterangebot', st == 200 and 'unterangebot' not in d
      and d.get('unterangebotVeroeffentlicht') and artikel(UW)[1] == {} and len(artikel(UW, K10, False)[1]) > 3, d)

# ---------- Basis löschen, die für die Kunden noch gilt ----------
ALT, FP = 'edeka', 'edeka-plus'   # ALT: folgt dem Wochenangebot – seine Artikel stehen nicht als Einträge im Modell
assert ALT in definitionen() and definitionen()[ALT].get('fallback') == 'standard', definitionen()
assert speichern([{'id': FP, 'name': 'Wochenangebot Edeka Plus', 'gruppen': ['10'], 'unterangebot': {'basis': ALT, 'aufschlag': 1.0}}, {**definitionen()[UW], 'gruppen': []}])[0] == 200
veroeffentlichen()
gilt = artikel(FP, K10, False)[1]
st, r = speichern([{**definitionen()[FP], 'unterangebot': {'basis': 'std', 'aufschlag': 1.0}}])
check('Basis umgestellt, noch nicht veröffentlicht: Kunde sieht weiter den veröffentlichten Stand', st == 200 and len(gilt) > 3 and artikel(FP, K10, False)[1] == gilt, (st, r, len(gilt)))
st, r = speichern([{'id': ALT, 'name': None}])
check('… die bisherige Basis lässt sich noch nicht löschen (Hinweis „zuerst veröffentlichen“), Kunde sieht weiter alle Artikel',
      st == 422 and 'veröffentlichen' in r.get('error', '') and ALT in definitionen() and artikel(FP, K10, False)[1] == gilt, (st, r, len(artikel(FP, K10, False)[1])))
veroeffentlichen()
st, r = speichern([{'id': ALT, 'name': None}])
check('… nach dem Veröffentlichen gelöscht, Kunde sieht die Artikel der neuen Basis', st == 200 and ALT not in definitionen() and len(artikel(FP, K10, False)[1]) > 3, (st, r))

# ---------- Oberfläche ----------
with sync_playwright() as p:
    br = p.chromium.launch()
    for breite in (1280, 390):
        pg = br.new_page(viewport={'width': breite, 'height': 900})
        fehler = []
        pg.on('pageerror', lambda e: fehler.append(str(e)))
        pg.goto(BASE + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        if breite == 1280:
            pg.click('#vt-angebote'); pg.wait_for_selector('#view-angebote:not([hidden]) tr[data-oi]')
            zeile = pg.locator('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Bela Plus"])')
            check('Stammdaten: Unterangebot mit Wahl „Unterangebot von „Bela““ und Aufschlag', zeile.locator('[data-of=fallback]').input_value() == 'basis:' + BE
                  and zeile.locator('[data-of=aufschlag]').input_value() == '0.35', zeile.locator('[data-of=fallback]').input_value())
            if breite > 600:   # Desktop: das Auswahlfeld zeigt einen Winkel (sonst sieht es wie Text aus)
                check('Stammdaten: Auswahl „Artikelliste“ mit Winkel auch auf dem Desktop', 'svg' in zeile.locator('[data-of=fallback]').evaluate("e => getComputedStyle(e).backgroundImage"))
            check('… ohne „Kopieren“, Artikelzahl der Basis', zeile.locator('[data-ofa=kopieren]').count() == 0 and zeile.locator('td.num-s').first.inner_text().strip() == '3')
            zeile.locator('[data-of=aufschlag]').fill('0.5'); pg.click('#view-angebote [data-ofa=reset]')
            pg.wait_for_selector('#view-angebote [data-ofa=reset][disabled]')
            check('Aufschlag geändert und „Verwerfen“: wieder 0,35, nichts gespeichert', zeile.locator('[data-of=aufschlag]').input_value() == '0.35'
                  and definitionen()[UB]['unterangebot']['aufschlag'] == 0.35)
            bela = pg.locator('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Bela"])')
            check('Angebot mit eigenen Artikeln: „Unterangebot von …“ gesperrt', bela.locator('option[value="basis:std"]').is_disabled())
            neu = pg.locator('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Chefs Culinar"])')
            neu.locator('[data-of=fallback]').select_option('basis:std')
            pg.wait_for_selector('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Chefs Culinar"]) [data-of=aufschlag]')
            check('Wahl eines Basisangebots zeigt das Feld „Aufschlag“ (Fokus darin)', pg.evaluate("document.activeElement && document.activeElement.dataset.of === 'aufschlag'"))
            pg.click('#view-angebote [data-ofa=save]')
            pg.wait_for_selector('#of-err:has-text("Aufschlag")')
            check('Speichern ohne Aufschlag: Hinweis des Servers, nichts gespeichert', 'Wochenangebot Chefs Culinar' in pg.inner_text('#of-err') and 'unterangebot' not in definitionen()[UW])
            neu.locator('[data-of=aufschlag]').fill('0.25')
            check('öffentliches Wochenangebot als Basis: Hinweis auf die Wochenpreise', 'öffentlich' in pg.inner_text('#view-angebote .notice:has-text("Unterangebots")'))
            shot(pg.locator('#view-angebote'), f'{SH}/unterangebote-stammdaten.png')
            pg.click('#view-angebote [data-ofa=save]'); pg.wait_for_selector('#toast.show:has-text("Angebote gespeichert")')
            check('… gespeichert mit Hinweis „gilt nach dem Veröffentlichen“: Basis Wochenangebot, 0,25 €/kg', 'Veröffentlichen' in pg.inner_text('#toast')
                  and definitionen()[UW].get('unterangebot') == {'basis': 'std', 'aufschlag': 0.25}, definitionen()[UW])
            pg.click('#vt-edit'); pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        else:   # 390 px: Stammdaten → Angebote mit dem Feld „Aufschlag“ ansehen
            pg.evaluate("document.querySelector('#vt-angebote').click()"); pg.wait_for_selector('#view-angebote:not([hidden]) [data-of=aufschlag]')
            zeile = pg.locator('#view-angebote tr[data-oi]:has([data-of=aufschlag])').first
            zeile.scroll_into_view_if_needed(); shot(zeile, f'{SH}/unterangebote-stammdaten-390.png')
            pg.evaluate("document.querySelector('#vt-edit').click()"); pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        knopf = pg.locator(f'#offer-bar [data-ob=unter][data-uid="{UB}"]')
        if not knopf.is_visible():
            pg.click('#offer-bar [data-ob=toggle]')
        knopf.wait_for()
        check(f'{breite} px: Angebotsleiste mit Abschnitt „Unterangebote“, Aufschlag und Basis', 'Unterangebote' in pg.text_content('#offer-bar')
              and '+0,35 €/kg · Bela' in knopf.text_content() and knopf.locator('.ob-z').text_content() == '3', knopf.text_content())
        shot(pg.locator('#offer-bar'), f'{SH}/unterangebote-leiste-{breite}.png')
        knopf.click()
        pg.wait_for_selector('#dlg-vorschau[open] #pv-frame')
        check(f'{breite} px: Klick öffnet die Vorschau des Unterangebots, nicht den Editor', pg.input_value('#pv-offer') == UB
              and pg.evaluate("localStorage.getItem('wochenangebot.angebot')") != json.dumps(UB))
        fr = pg.frame_locator('#pv-frame')
        fr.locator(f'[data-id="{a["id"]}"]').first.wait_for(timeout=20000)
        check(f'{breite} px: Vorschau zeigt den berechneten Preis (11,35)', '11,35' in fr.locator(f'[data-id="{a["id"]}"]').first.inner_text(), fr.locator(f'[data-id="{a["id"]}"]').first.inner_text())
        shot(pg, f'{SH}/unterangebote-vorschau-{breite}.png')
        check(f'{breite} px: keine JavaScript-Fehler', not fehler, fehler)
        pg.close()
    br.close()

smtp.close()
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
