"""Unterangebote (Inhaber 09.12.2026, module/angebot/unterangebot.php): ein Kundenangebot mit den Artikeln eines anderen
Angebots (Basis), jeder Preis plus Aufschlag in €/kg. Schnittstelle: Stammdaten → Angebote (offers_save) mit Prüfung
(Aufschlag fehlt, außerhalb 0–100, eigene Basis, unbekannte Basis, Basis selbst Unterangebot, Basis löschen), Regel
„eigene Artikelliste“ erzwungen (Rückfall: ältere Fassungen zeigen das Angebot leer, nie mit den Preisen der Basis), ältere
Fenster ohne Angabe behalten die Einstellung, null hebt sie auf. Auflösung im Entwurf und veröffentlicht: Artikel,
Bezeichnungen, Reihenfolge und Werbung der Basis, Grund- und Zusatzpreise, Sonderposten und „statt“-Preis plus Aufschlag,
„auf Anfrage“ bleibt; Basis Wochenangebot; Kunden sehen nur Name und Preise, nie Basis oder Aufschlag (GR-002); neuer
Aufschlag wirkt sofort, Preisänderung der Basis mit dem Veröffentlichen; Bestellwunsch rechnet der Server (GR-004);
frühere Woche mit dem damaligen Aufschlag (GR-106); Kopieren abgelehnt; Artikelpreise-Import schreibt keine Preise in
Unterangebote. Oberfläche: Stammdaten → Angebote (Auswahl, Aufschlag, Bestätigung), Angebotsleiste „Unterangebote“ öffnet
die Vorschau mit den berechneten Preisen, 1280/390 px, keine JavaScript-Fehler. Nur Testdaten."""
import json
import sys

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client
from smtp_test import TestSmtp
from umgebung import BASE, SH, SMTP_PORT, shot, storage_raw

PW = 'Sicheres-Passwort-1'
KPW = 'Start-Kennwort-42'   # vorhandenes Test-Passwort (.gitleaks.toml)
BE, UB, UW = 'bela', 'bela-plus', 'woche-plus'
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


def angebote(liste, rev=None):
    """offers_save mit der ganzen Liste (ohne Sonderangebote)"""
    return A.call('offers_save', {'rev': A.call('offers')[1]['rev'] if rev is None else rev, 'offers': liste})


def liste(*zusatz, ohne=()):
    return [o for o in A.call('offers')[1]['offers'] if o.get('art') != 'sonder' and o['id'] not in ohne and o['id'] not in [z['id'] for z in zusatz]] + list(zusatz)


def sicht(oid, client=A, draft=True):
    st, r, raw = client.call('offer' + ('&draft=1' if draft else '') + f'&angebot={oid}', raw=True)
    return st, r.get('offer') or {}, raw


def preise(o):
    return {i['id']: (i['name'], i['price'], i.get('altPrices') or [], i.get('regular'), bool(i.get('sale'))) for i in o.get('items', [])}


def plus(p, a):
    return {**p, 'value': round(p['value'] + a, 4)} if p.get('status') == 'value' else p


# ---------- Testdaten: Basis „Bela“ mit eigener Artikelliste, Kundengruppen, Kunden ----------
assert A.call('kundengruppen_save', {'rev': A.call('kundengruppen')[1]['rev'], 'groups': [{'nr': '10', 'name': 'Gastronomie'}, {'nr': '20', 'name': 'Handel'}]})[0] == 200
st, r = angebote([{**o, 'fallback': 'hidden'} if o['id'] == BE else o for o in liste()])
assert st == 200, r
m, rev = entwurf()
frei = [i for i in m['items'] if i.get('code') and not i.get('variants') and not i.get('namen') and not i.get('sale')]
a, b = frei[0], frei[1]
a['variants'] = {BE: {'status': 'value', 'value': 10.0, 'alt': [{'status': 'value', 'value': 9.5, 'label': 'ab 50 kg'}]}}
a['namen'] = {BE: 'Bela-Bezeichnung A'}
b['variants'] = {BE: {'status': 'request'}}
s = {'id': 'unter-sale', 'code': None, 'name': 'Sonderposten ohne Nummer', 'category': 'Rind', 'origin': None, 'condition': 'frisch', 'groupId': a['groupId'],
     'price': {'status': 'value', 'value': 14.0}, 'altPrices': [], 'variants': {'std': {'status': 'hidden'}, BE: {'status': 'value', 'value': 12.0}}, 'sale': {'value': 9.0}}
m['items'].insert(0, s)
m.setdefault('meta', {}).setdefault('werbung', {})[BE] = {'titel': 'Bela-Aktion', 'artikel': [{'id': a['id']}]}
st, r = A.call('save_draft', {'model': m, 'revision': rev})
assert st == 200, r

# ---------- Stammdaten → Angebote: Prüfung ----------
NEU = {'id': UB, 'name': 'Wochenangebot Bela Plus', 'fallback': 'standard', 'gruppen': ['20'], 'basis': BE}
for name, o, text in (('ohne Aufschlag', NEU, 'Aufschlag'), ('Aufschlag negativ', {**NEU, 'aufschlag': -0.1}, 'zwischen 0'),
                      ('Aufschlag über 100 €/kg', {**NEU, 'aufschlag': 100.5}, 'zwischen 0'), ('Aufschlag als Text', {**NEU, 'aufschlag': '0,20'}, 'Aufschlag'),
                      ('eigenes Basisangebot', {**NEU, 'basis': UB, 'aufschlag': 0.2}, 'eigenes Basisangebot'),
                      ('unbekanntes Basisangebot', {**NEU, 'basis': 'gibt-es-nicht', 'aufschlag': 0.2}, 'gibt es nicht')):
    st, r = angebote(liste(o))
    check(f'Prüfung: {name} abgelehnt', st == 422 and text in r.get('error', ''), (st, r.get('error')))
st, r = angebote(liste({**NEU, 'aufschlag': 0.2}, {'id': UW, 'name': 'Wochenangebot Plus', 'gruppen': ['10'], 'basis': 'std', 'aufschlag': 0.5}))
check('Unterangebote gespeichert (Basis Bela bzw. Wochenangebot)', st == 200, r)
d = {o['id']: o for o in A.call('offers')[1]['offers']}
check('… mit Basis, Aufschlag und Regel „eigene Artikelliste“ (statt der gesendeten „standard“)', d[UB].get('basis') == BE and d[UB].get('aufschlag') == 0.2
      and d[UB]['fallback'] == 'hidden' and d[UW].get('basis') == 'std' and d[UW]['aufschlag'] == 0.5, d.get(UB))
st, r = angebote(liste({'id': 'kette', 'name': 'Kette', 'basis': UB, 'aufschlag': 0.1}))
check('Prüfung: Basis, die selbst ein Unterangebot ist, abgelehnt', st == 422 and 'selbst ein Unterangebot' in r.get('error', ''), (st, r.get('error')))
st, r = angebote(liste(ohne=(BE,)))
check('Basisangebot löschen, solange ein Unterangebot darauf zeigt: abgelehnt mit Hinweis', st in (422, 403) and ('Basisangebot von' in r.get('error', '') or r.get('code') == 'confirmation_required'), (st, r))
if st == 403:   # Löschen braucht die frische Bestätigung – danach greift die Prüfung
    assert A.call('reauth', {'password': PW})[0] == 200
    st, r = angebote(liste(ohne=(BE,)))
    check('… nach der Bestätigung: abgelehnt mit Hinweis', st == 422 and 'Basisangebot von' in r.get('error', ''), (st, r))
check('… Bela bleibt', BE in {o['id'] for o in A.call('offers')[1]['offers']})
alt = [{k: v for k, v in o.items() if k not in ('basis', 'aufschlag')} for o in liste()]
st, r = angebote(alt)
d = {o['id']: o for o in A.call('offers')[1]['offers']}
check('älteres Fenster ohne Angabe: Unterangebot bleibt (GR-006)', st == 200 and d[UB].get('basis') == BE and d[UB].get('aufschlag') == 0.2, d.get(UB))
gesp = doc('angebote')
ub_doc = next(o for o in gesp['offers'] if o['id'] == UB)
m, _ = entwurf()
check('Rückfall: gespeichert mit eigener Artikelliste und ohne eigene Einträge – ältere Fassungen zeigen es leer, nie mit den Preisen der Basis',
      ub_doc['fallback'] == 'hidden' and not any(UB in (i.get('variants') or {}) for i in m['items']), ub_doc)

# ---------- Auflösung im Entwurf ----------
st, basis, _ = sicht(BE)
st2, unter, raw = sicht(UB)
pb, pu = preise(basis), preise(unter)
check('Entwurf: dieselben Artikel in derselben Reihenfolge wie die Basis', st == st2 == 200 and [i['id'] for i in unter['items']] == [i['id'] for i in basis['items']] and len(pu) == 3, list(pu))
check('… Grundpreis plus Aufschlag, Bezeichnung der Basis', pu[a['id']][0] == 'Bela-Bezeichnung A' and pu[a['id']][1] == {'status': 'value', 'value': 10.2}, pu.get(a['id']))
check('… Zusatzpreise plus Aufschlag (Bezeichnung bleibt)', pu[a['id']][2] == [{'status': 'value', 'value': 9.7, 'label': 'ab 50 kg'}], pu.get(a['id']))
check('… „auf Anfrage“ bleibt', pu[b['id']][1] == {'status': 'request'}, pu.get(b['id']))
check('… Sonderposten und „statt“-Preis plus Aufschlag', pu['unter-sale'][1] == {'status': 'value', 'value': 9.2} and pu['unter-sale'][3] == 12.2 and pu['unter-sale'][4], pu.get('unter-sale'))
check('… Kopf: Name und ID des Unterangebots, Werbung der Basis', unter['meta']['offerId'] == UB and unter['meta']['offerName'] == 'Wochenangebot Bela Plus'
      and unter['meta'].get('werbung', {}).get('titel') == 'Bela-Aktion', unter['meta'])
st, w, _ = sicht(UW)
_, std, _ = sicht('std')
check('Basis Wochenangebot: alle Artikel des Wochenangebots, jeder Preis plus 0,50 €/kg', st == 200 and [i['id'] for i in w['items']] == [i['id'] for i in std['items']]
      and all(x['price'] == plus(y['price'], 0.5) for x, y in zip(w['items'], std['items'])), (len(w.get('items', [])), len(std['items'])))

# ---------- Veröffentlichen, Kunden ----------
vs = A.call('versand_start')[1]
st, r = A.call('versand_veroeffentlichen', {'revision': vs['aenderungen']['revision']})
assert st == 200, r
KUNDEN = []


def kunde(nr, gruppe):
    rev = A.call('kunden')[1]['rev']
    st, r = A.call('kunde_save', {'rev': rev, 'firma': 'Testkunde ' + nr, 'nr': nr, 'email': nr.lower() + '@example.org', 'active': True, 'gruppe': gruppe,
                                  'angebote': [], 'login': {'username': nr.lower(), 'password': KPW, 'mustChange': False, 'active': True}})
    assert st == 200, r
    c = Client('198.51.100.' + str(70 + len(KUNDEN)))
    KUNDEN.append(nr)
    assert c.call('kunde_login', {'username': nr.lower(), 'password': KPW})[0] == 200
    return c


K20, K10 = kunde('U20', '20'), kunde('U10', '10')
ks = K20.call('kunde_status')[1]['kunde']['angebote']
check('Kunde der Gruppe 20: nur das Unterangebot, nur ID und Name', ks == [{'id': UB, 'name': 'Wochenangebot Bela Plus'}], ks)
st, o, raw = sicht(UB, K20, draft=False)
check('Kunde bekommt das Unterangebot mit den Preisen plus Aufschlag', st == 200 and preise(o)[a['id']][1]['value'] == 10.2, (st, preise(o).get(a['id'])))
check('… ohne Basis, Aufschlag und Preisstruktur anderer Angebote (GR-002)', all(x not in raw for x in ('"basis"', '"aufschlag"', '"variants"', '"namen"', '"bela"')), raw[:300])
check('… Basis „Bela“ selbst bleibt gesperrt (403)', K20.call(f'offer&angebot={BE}')[0] == 403)
check('Kunde der Gruppe 10: Unterangebot des Wochenangebots', K10.call(f'offer&angebot={UW}')[0] == 200 and K10.call(f'offer&angebot={UB}')[0] == 403)
check('nicht angemeldet: 401', Client('198.51.100.90').call(f'offer&angebot={UB}')[0] == 401)
pub = A.call('draft')[1]['published']
kw = '%04d-%02d' % (pub['meta']['year'], pub['meta']['week'])
ablage = doc('angebot-woche/' + kw)
check('Wochenablage hält Basis und Aufschlag fest (GR-106)', next((x for x in ablage['angebote'] if x['id'] == UB), {}).get('aufschlag') == 0.2, ablage.get('angebote'))

# ---------- Aufschlag ändern: sofort; Basis ändern: mit dem Veröffentlichen ----------
st, r = angebote([{**o, 'aufschlag': 0.35} if o['id'] == UB else o for o in liste()])
check('Aufschlag auf 0,35 €/kg geändert', st == 200, r)
check('… Kunde sieht den neuen Preis sofort', preise(sicht(UB, K20, draft=False)[1])[a['id']][1]['value'] == 10.35)
st, r = A.call(f'angebot_woche&woche={kw}&angebot={UB}')
alt_w = next((i for i in (r.get('offer') or {}).get('items', []) if i['id'] == a['id']), {})
check('frühere Woche zeigt den damaligen Aufschlag (0,20 €/kg)', st == 200 and alt_w.get('price', {}).get('value') == 10.2, (st, alt_w.get('price')))
m, rev = entwurf()
next(i for i in m['items'] if i['id'] == a['id'])['variants'][BE]['value'] = 11.0
assert A.call('save_draft', {'model': m, 'revision': rev})[0] == 200
check('Preis der Basis im Entwurf geändert: Kunde sieht weiter den veröffentlichten Stand', preise(sicht(UB, K20, draft=False)[1])[a['id']][1]['value'] == 10.35)
check('… Vorschau des Unterangebots folgt dem Entwurf', preise(sicht(UB)[1])[a['id']][1]['value'] == 11.35)
vs = A.call('versand_start')[1]
assert A.call('versand_veroeffentlichen', {'revision': vs['aenderungen']['revision']})[0] == 200
check('… nach dem Veröffentlichen folgt das Unterangebot der Basis', preise(sicht(UB, K20, draft=False)[1])[a['id']][1]['value'] == 11.35)

# ---------- Bestellwunsch: Preis vom Server ----------
assert A.call('bestell_settings_save', {'enabled': True, 'to': 'orders@example.org', 'copy': False})[0] == 200
pub = A.call('draft')[1]['published']
st, r = K20.call('kunde_bestellung', {'angebot': UB, 'publishedAt': pub['publishedAt'], 'positions': [{'id': a['id'], 'qty': 2, 'price': 0.01}], 'requestId': 'unter-bestellung-0001'})
o1 = next((x for x in doc('bestellungen') if x.get('nr') == r.get('nr')), {}) if st == 200 else {}
check('Bestellwunsch aus dem Unterangebot: Preis Basis plus Aufschlag (nicht vom Browser, GR-004)', st == 200 and o1.get('angebot') == UB
      and o1['positions'][0]['price'] == 11.35 and o1['total'] == 22.7, (st, r, o1.get('positions')))

# ---------- Kopieren, Preisimport, Aufheben ----------
st, r = A.call('offer_kopieren', {'quelle': UB, 'name': 'Kopie Plus', 'rev': A.call('offers')[1]['rev'], 'revision': entwurf()[1]})
check('Unterangebot kopieren: abgelehnt mit Hinweis auf das Basisangebot', st == 422 and 'Basisangebot' in r.get('error', ''), (st, r))
zl = [{'zeile': 2, 'code': a['code'], 'gruppe': '20', 'preis': 44.0}]
pr = A.call('import_pruefen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': ['20']}})[1]
st, r = A.call('import_uebernehmen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': ['20']}, 'stand': pr['stand']})
if st == 403 and r.get('code') == 'confirmation_required':
    assert A.call('reauth', {'password': PW})[0] == 200
    st, r = A.call('import_uebernehmen', {'art': 'angebot_preise', 'daten': {'preise': zl}, 'optionen': {'gruppen': ['20']}, 'stand': pr['stand']})
m, _ = entwurf()
check('Artikelpreise-Import: keine Preise im Unterangebot, kein neues Angebot für seine Kundengruppe', st == 200 and not any(UB in (i.get('variants') or {}) for i in m['items'])
      and sum(1 for o in A.call('offers')[1]['offers'] if '20' in (o.get('gruppen') or [])) == 1, (st, r))
st, r = angebote([{**o, 'basis': None} if o['id'] == UW else o for o in liste()])
d = {o['id']: o for o in A.call('offers')[1]['offers']}
check('basis null hebt das Unterangebot auf (wieder eigene Artikelliste, leer)', st == 200 and 'basis' not in d[UW] and 'aufschlag' not in d[UW]
      and sicht(UW)[1].get('items') == [], d.get(UW))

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
            zeile = pg.locator(f'#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Bela Plus"])')
            check('Stammdaten: Unterangebot mit Wahl „Unterangebot von „Bela““ und Aufschlag', zeile.locator('[data-of=fallback]').input_value() == 'basis:' + BE
                  and zeile.locator('[data-of=aufschlag]').input_value() == '0.35', zeile.locator('[data-of=fallback]').input_value())
            check('… ohne „Kopieren“, Artikelzahl der Basis', zeile.locator('[data-ofa=kopieren]').count() == 0 and zeile.locator('td.num-s').first.inner_text().strip() == '3')
            neu = pg.locator('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Plus"])')
            neu.locator('[data-of=fallback]').select_option('basis:std')
            pg.wait_for_selector('#view-angebote tr[data-oi]:has([data-of=name][value="Wochenangebot Plus"]) [data-of=aufschlag]')
            check('Wahl eines Basisangebots zeigt das Feld „Aufschlag“ (Fokus darin)', pg.evaluate("document.activeElement && document.activeElement.dataset.of === 'aufschlag'"))
            neu.locator('[data-of=aufschlag]').fill('0.25')
            shot(pg.locator('#view-angebote'), f'{SH}/unterangebote-stammdaten.png')
            pg.click('#view-angebote [data-ofa=save]'); pg.wait_for_selector('#dlg-confirm[open]')
            t = pg.inner_text('#dlg-confirm')
            check('Speichern fragt nach: Preise ändern sich sofort, mit Basis und Aufschlag', 'sofort' in t and 'Wochenangebot Plus' in t and '+0,25 €/kg' in t, t)
            pg.click('#dlg-confirm [data-v="1"]'); pg.wait_for_selector('#toast.show:has-text("Angebote gespeichert")')
            d = {o['id']: o for o in A.call('offers')[1]['offers']}
            check('… gespeichert: Basis Wochenangebot, 0,25 €/kg', d[UW].get('basis') == 'std' and d[UW].get('aufschlag') == 0.25, d.get(UW))
            pg.click('#vt-edit')
            pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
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
        check(f'{breite} px: Klick öffnet die Vorschau des Unterangebots (nicht den Editor)', pg.input_value('#pv-offer') == UB and pg.evaluate("localStorage.getItem('angebot') || ''") != UB)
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
