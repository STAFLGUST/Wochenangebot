"""Mehrere Mitarbeiter bearbeiten den Entwurf gleichzeitig: Abgleich, Konflikte, Anwesenheit, Inaktivität."""
import os
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright
from angebot_hilfe import halten, klick_auf
from kunden_hilfe import Client, B
from umgebung import SH

PW = 'Sicheres-Passwort-1'
EPW = 'Editor-Zugang-77'
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def sess_seen(cli, value=None):
    """Liest (bzw. setzt) den Zeitpunkt der letzten Aktivität in der getrennten Test-Sitzungsablage."""
    jar = next(h.cookiejar for h in cli.http.handlers if hasattr(h, 'cookiejar'))
    sid = next(c.value for c in jar if c.name == 'WA_ADMIN')
    code = 'session_id($argv[1]); session_start(); ' + (f'$_SESSION["seen"] = {value}; ' if value is not None else '') + 'echo (int)($_SESSION["seen"] ?? 0); session_write_close();'
    out = subprocess.run(['php', '-d', 'session.save_path=' + os.environ['WA_SESSION_DIR'], '-r', code, sid], check=True, capture_output=True, text=True).stdout
    return int(out.strip() or 0)


def price(m, iid):
    it = next(x for x in m['items'] if x['id'] == iid)
    return (it.get('price') or {}).get('value')


def set_price(m, iid, v):
    next(x for x in m['items'] if x['id'] == iid)['price'] = {'status': 'value', 'value': v}


A = Client('198.51.100.2')
check('admin login', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
A.call('user_save', {'id': '', 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'password': EPW, 'mustChange': False})
E = Client('198.51.100.3')
check('editor login', E.call('login', {'username': 'erika', 'password': EPW})[0] == 200)
ADMIN_NAME = A.call('status')[1]['user']['name']

d = A.call('draft')[1]
m0 = d['published']; r0 = d['revision']
ids = [x['id'] for x in m0['items'] if (x.get('price') or {}).get('status') == 'value']
I1, I2, I3, I4, I5, I6 = ids[:6]

# --- API: Revisionen, Konflikt, Anwesenheit
ma = dict(m0); set_price(ma, I1, 11.11)
code, r = A.call('save_draft', {'model': ma, 'revision': r0})
check('first save ok', code == 200 and r['revision'] == r0 + 1, (code, r))
r1 = r['revision']
code, r = E.call('save_draft', {'model': m0, 'revision': r0})
check('stale save rejected (409) naming who saved', code == 409 and r.get('conflict') is True and r['revision'] == r1 and ADMIN_NAME in r['error'], (code, r))
d = E.call('draft')[1]
check('draft names who saved last', d['draftSavedBy'] == ADMIN_NAME and d['revision'] == r1)
check('stored draft carries savedBy', d['draft'].get('savedBy') == ADMIN_NAME)
check('ping: needs login', Client('198.51.100.9').call('draft_ping', {})[0] == 401)
check('ping: needs CSRF token (POST + JSON)', E.call('draft_ping')[0] in (403, 405, 415))
A.call('draft_ping', {})
code, p = E.call('draft_ping', {})
check('ping: revision and who else is here', code == 200 and p['revision'] == r1 and [x['name'] for x in p['editors']] == [ADMIN_NAME], p)
check('ping: own name not listed, others are', [x['name'] for x in A.call('draft_ping', {})[1]['editors']] == ['Erika Editor'])

# --- Hintergrundabfragen verlängern die Sitzung nicht (Abmeldung nach Inaktivität bleibt wirksam)
old = int(time.time()) - 600
sess_seen(E, old)
E.call('draft_ping', {}); E.call('draft_ping', {})
check('background ping keeps idle timer', sess_seen(E) == old, sess_seen(E))
E.http.open(urllib.request.Request(B + '/api/?action=draft&bg=1', headers={'X-Forwarded-For': E.ip}))
check('background draft fetch keeps idle timer', sess_seen(E) == old)
E.call('draft')
check('normal request counts as activity', sess_seen(E) > old)

# --- Veröffentlichen/Verwerfen prüfen die Revision; veraltete Fenster legen den Entwurf nicht neu an
# (seit 13.11.2026 braucht die Aktion publish zusätzlich den Modulzugang „Versand“ – Erika als Bearbeiterin hat ihn nicht)
code, r = E.call('publish', {'model': m0, 'revision': r0})
check('publish without access to Versand rejected (403)', code == 403 and 'Versand' in r.get('error', ''), (code, r))
code, r = A.call('publish', {'model': m0, 'revision': r0})
check('publish with stale revision rejected', code == 409, code)
code, r = A.call('publish', {'model': ma, 'revision': r1})
check('publish with current revision ok', code == 200 and r['revision'] == r1 + 1, (code, r))
r2 = r['revision']
code, r = E.call('save_draft', {'model': m0, 'revision': r1})
check('old window cannot recreate draft after publish', code == 409 and 'veröffentlicht' in r['error'], (code, r))
d = E.call('draft')[1]
check('after publish: no draft, revision kept', d['draft'] is None and d['revision'] == r2)
code, r = E.call('save_draft', {'model': d['published'], 'revision': r2})
check('new draft continues revision', code == 200 and r['revision'] == r2 + 1)
code, r = A.call('discard_draft', {'revision': r2})
check('discard with stale revision rejected', code == 409)
code, r = A.call('discard_draft', {'revision': r2 + 1})
check('discard with current revision ok', code == 200 and r['revision'] == r2 + 2)
REV = r['revision']

# --- Oberfläche: zwei Personen gleichzeitig
with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs = []

    def open_editor(user, password):
        ctx = br.new_context(viewport={'width': 1440, 'height': 950})
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', password); pg.click('#auth-submit')
        pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        return pg

    def sync(pg):
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_timeout(900)

    def pin(pg, iid):
        return pg.locator(f'tr[data-id="{iid}"] input[data-f="price"]')

    def wait_saved(pg):
        pg.wait_for_function("document.querySelector('#save-state').classList.contains('saved')", timeout=10000)

    a = open_editor('admin', PW)
    e = open_editor('erika', EPW)
    sync(a); sync(e)
    check('presence shown in editor', 'Auch hier' in e.inner_text('#save-state') and ADMIN_NAME in e.inner_text('#save-state'), e.inner_text('#save-state'))

    # beide ändern verschiedene Artikel
    pin(a, I2).fill('22,22'); pin(a, I2).press('Enter'); wait_saved(a)
    pin(e, I3).fill('33,33'); pin(e, I3).press('Enter'); wait_saved(e)
    sync(a); sync(e)
    check('editor sees admin change', pin(e, I2).input_value() == '22,22', pin(e, I2).input_value())
    check('admin sees editor change', pin(a, I3).input_value() == '33,33', pin(a, I3).input_value())
    srv = A.call('draft')[1]['draft']
    check('server draft holds both changes', price(srv, I2) == 22.22 and price(srv, I3) == 33.33)

    # gleichzeitiges Speichern ohne vorherigen Abgleich (409 → zusammenführen → erneut speichern)
    d = A.call('draft')[1]; m = d['draft']; set_price(m, I4, 44.44)
    check('api save in between', A.call('save_draft', {'model': m, 'revision': d['revision']})[0] == 200)
    pin(e, I5).fill('55,55'); pin(e, I5).press('Enter'); wait_saved(e)
    srv = A.call('draft')[1]['draft']
    check('conflicting save merged: both kept', price(srv, I4) == 44.44 and price(srv, I5) == 55.55, (price(srv, I4), price(srv, I5)))
    check('merged value visible without reload', pin(e, I4).input_value() == '44,44')

    # angefangene Eingabe bleibt beim Abgleich erhalten
    pin(e, I6).click(); pin(e, I6).fill('66,66')
    d = A.call('draft')[1]; m = d['draft']; set_price(m, I1, 12.34)
    A.call('save_draft', {'model': m, 'revision': d['revision']})
    sync(e)
    check('typing not interrupted by remote change', pin(e, I6).input_value() == '66,66' and e.evaluate("document.activeElement.dataset.f") == 'price')
    pin(e, I6).press('Tab'); e.wait_for_timeout(300); wait_saved(e)
    e.wait_for_timeout(300)
    srv = A.call('draft')[1]['draft']
    check('after leaving field: own and remote change saved', price(srv, I6) == 66.66 and price(srv, I1) == 12.34, (price(srv, I6), price(srv, I1)))
    check('remote change then shown', pin(e, I1).input_value() == '12,34', pin(e, I1).input_value())

    # Veröffentlichen (seit 13.11.2026 im Modul Versand), während jemand anderes noch gespeichert hat: Wer veröffentlicht, hat die
    # Liste der Änderungen zu einem Stand geprüft (Revision). Speichert Erika danach im Eingabebereich, lehnt der Server ab (409)
    # und nichts wird veröffentlicht; mit dem neuen Stand klappt es. Die Oberfläche dazu prüft die Gruppe „versand“.
    gesehen = A.call('versand_start')[1]['aenderungen']['revision']
    pin(e, I2).fill('23,45'); pin(e, I2).press('Enter'); wait_saved(e)
    code, r = A.call('versand_veroeffentlichen', {'revision': gesehen})
    check('publish conflict explained', code == 409 and r.get('conflict') and 'Erika Editor' in r.get('error', '') and A.call('draft')[1]['draft'] is not None, (code, r))
    e.screenshot(path=SH + '/gemeinsam-konflikt.png')
    code, r = A.call('versand_veroeffentlichen', {'revision': A.call('versand_start')[1]['aenderungen']['revision']})
    check('publish with the current revision ok', code == 200, (code, r))
    pub_items = A.call('draft')[1]['published']['items']
    pv = {x['id']: (x.get('price') or {}).get('value') for x in pub_items}
    check('second publish includes everyone\'s changes', pv.get(I2) == 23.45 and pv.get(I6) == 66.66 and pv.get(I4) == 44.44, {k: pv.get(k) for k in (I2, I4, I6)})
    for pg in (a, e):   # offene Fenster des Eingabebereichs übernehmen die Veröffentlichung mit ihrem Abgleich
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_function("/Keine Änderungen gegenüber der veröffentlichten Fassung/.test(document.querySelector('#save-state').textContent)", timeout=15000)
    check('other windows follow publication (no stale draft)', A.call('draft')[1]['draft'] is None and 'Keine Änderungen' in a.inner_text('#save-state')
          and 'Keine Änderungen' in e.inner_text('#save-state') and e.locator('a.zum-versand').count() == 0 and a.locator('#save-state a.zum-versand').count() == 1, a.inner_text('#save-state'))
    a.screenshot(path=SH + '/gemeinsam.png')

    # --- Rückfrage oder Fenster offen, während jemand anderes speichert: der Abgleich ersetzt den Entwurf im Browser. Was danach
    # bestätigt wird, muss trotzdem genau den gewählten Artikel treffen (R2B-01, R2B-02)
    def liste(c=A):
        d = c.call('draft')[1]
        return d, d['draft'] or d['published']

    def stand():
        return {x['id']: x for x in liste()[1]['items']}

    def fremd(aendern):
        """Erika speichert über ihre eigene Sitzung; das Fenster des Administrators übernimmt es beim nächsten Abgleich."""
        d, m = liste(E); aendern(m)
        code, r = E.call('save_draft', {'model': m, 'revision': d['revision']})
        assert code == 200, r
        abgleich('Änderungen von Erika Editor übernommen')

    def abgleich(meldung):
        a.evaluate("document.querySelector('#toast').textContent = ''")
        a.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        a.wait_for_function('t => document.querySelector("#toast").textContent.includes(t)', arg=meldung, timeout=15000)

    def angebote_setzen(aendern):
        o = A.call('offers')[1]
        l = aendern([{'id': x['id'], 'name': x['name'], 'fallback': 'hidden', 'gruppen': x.get('gruppen') or []} for x in o['offers']])
        code, r = A.call('offers_save', {'rev': o['rev'], 'offers': l})
        assert code == 200, r

    def eigener_preis(oid, ids):
        d, m = liste()
        for it in m['items']:
            if it['id'] in ids:
                it.setdefault('variants', {})[oid] = {'status': 'value', 'value': 5.55}
        assert A.call('save_draft', {'model': m, 'revision': d['revision']})[0] == 200

    # Kundenangebote, die dem Wochenangebot folgen, behalten die Artikel: „werden gelöscht“ wäre falsch (R2B-14)
    a.locator('#groups section.gcard').nth(2).locator('[data-act="g-del"]').click(); a.wait_for_selector('#dlg-confirm[open]')
    frage = a.inner_text('#confirm-body p')
    check('group question does not announce a deletion that will not happen', any(o['fallback'] == 'standard' for o in A.call('offers')[1]['offers']) and 'entfernt' in frage and 'gelöscht' not in frage, frage)
    a.click('#confirm-body [data-v="0"]'); a.wait_for_selector('#dlg-confirm', state='hidden')

    ANDERER = I6
    angebote_setzen(lambda l: l + [{'id': 'kiosk', 'name': 'Kiosk', 'fallback': 'hidden', 'gruppen': []}, {'id': 'markt', 'name': 'Markt', 'fallback': 'hidden', 'gruppen': []}])
    for oid in ('kiosk', 'markt'):
        eigener_preis(oid, {I1, I2})
    a.reload(); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]'); wait_saved(a)

    # Preis tippen und direkt woanders hinklicken: der erste Klick wirkt, die Eingabe bleibt (R2B-11)
    def tippen_und_klicken(iid, wert, ziel):
        pin(a, iid).click(); a.keyboard.press('Control+A'); a.keyboard.type(wert)
        ziel = a.locator(ziel); ziel.scroll_into_view_if_needed(); b = ziel.bounding_box()
        a.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2); a.mouse.down(); a.mouse.up()

    zeile = lambda iid: f'tr[data-id="{iid}"] '
    tippen_und_klicken(I3, '31,01', zeile(I3) + '[data-act="sale"]')
    check('first click after typing opens the recommendation window', a.locator('#dlg-sale[open]').count() == 1)
    a.click('#sale-body [data-close]')
    tippen_und_klicken(I3, '31,02', zeile(I3) + 'input[data-f="name"]')
    a.wait_for_function("iid => { const x = document.activeElement; return x.isConnected && x.dataset.f === 'name' && x.closest('tr').dataset.id === iid; }", arg=I3)
    a.keyboard.press('End'); a.keyboard.type('X'); a.keyboard.press('Enter')
    tippen_und_klicken(I3, '31,03', '[data-offer="markt"]')
    check('first click after typing switches the offer', a.inner_text('#oh-name') == 'Markt')
    a.click('[data-offer="std"]'); wait_saved(a)
    tippen_und_klicken(I3, '31,04', zeile(I3) + 'select[data-f="condition"]'); a.wait_for_timeout(150)
    check('select of the same row keeps the first click after typing', a.evaluate("(() => { const x = document.activeElement; return [x.isConnected, x.dataset.f, x.closest('tr')?.dataset.id]; })()") == [True, 'condition', I3])
    a.keyboard.press('Escape')
    a.evaluate("window.__halt = (e) => { if (e.target.closest('a.zum-versand')) { window.__versand = 1; e.preventDefault(); } }; window.addEventListener('click', window.__halt)")
    tippen_und_klicken(I3, '31,05', '#save-state a.zum-versand')
    check('first click after typing reaches the link to the shipping module', a.evaluate('window.__versand') == 1)
    a.evaluate("window.removeEventListener('click', window.__halt)")
    # Tabulator nach einer Änderung: weiter zum nächsten Feld derselben Zeile, nicht zurück an den Anfang
    ziele = []
    for wert in (None, '31,03'):
        pin(a, I3).click()
        if wert:
            a.keyboard.press('Control+A'); a.keyboard.type(wert)
        a.keyboard.press('Tab')
        a.wait_for_timeout(100)   # das verschobene Zeichnen ist dann durch
        ziele.append(a.evaluate("(() => { const x = document.activeElement; return [x.tagName, x.dataset.act || x.dataset.f || '', x.closest('tr')?.dataset.id || '']; })()"))
    check('Tab after a change moves on like without one', ziele[0] == ziele[1] and ziele[0][2] == I3, ziele)
    wait_saved(a)
    n = stand()[I3]
    check('typed prices and name kept', price(liste()[1], I3) == 31.03 and n['name'].endswith('X') and pin(a, I3).input_value() == '31,03', (n['price'], n['name']))

    # nicht lesbarer Preis eines Artikels, der danach gelöscht wird, hält „Zum Versand“ nicht auf Dauer auf
    a.click('[data-offer="markt"]'); f = a.locator(f'tr[data-id="{I1}"] input[data-f="vprice"]'); f.fill('abc'); f.press('Enter')
    a.click('a.zum-versand >> nth=0'); check('unreadable price stops the way to the dispatch module', 'nicht lesbar' in a.inner_text('#toast') and '/versand' not in a.url)
    a.click('[data-offer="std"]')

    vorher = stand()
    a.click(f'tr[data-id="{I1}"] [data-act="item"]'); a.click('#item-body [data-ia="del"]'); a.wait_for_selector('#dlg-confirm[open]')
    fremd(lambda m: set_price(m, ANDERER, 71.01))
    a.click('#confirm-body [data-v="1"]'); a.wait_for_selector(f'tr[data-id="{I1}"]', state='detached'); wait_saved(a)
    weg = set(vorher) - set(stand())
    check('delete confirmed after a foreign save removes exactly the chosen article', weg == {I1}, [vorher[i]['name'] for i in weg])
    check('foreign save kept', price(liste()[1], ANDERER) == 71.01)
    halt = a.evaluate("""() => { const l = document.querySelector('a.zum-versand'); let h = null; window.addEventListener('click', (e) => { h = e.defaultPrevented; e.preventDefault(); }, { once: true }); l.click(); return h; }""")
    check('deleted article no longer blocks the way to the dispatch module', halt is False, halt)

    vorher = stand()
    karte = a.locator('#groups section.gcard').nth(2)
    gid = karte.get_attribute('data-gid'); gruppe = {x.get_attribute('data-id') for x in karte.locator('tr[data-id]').all()}
    fremde_wahl = next(i for i in vorher if i not in gruppe and (vorher[i].get('price') or {}).get('status') == 'value')
    karte.locator('[data-act="g-del"]').click(); a.wait_for_selector('#dlg-confirm[open]')
    fremd(lambda m: set_price(m, fremde_wahl, 72.02))
    a.click('#confirm-body [data-v="1"]'); a.wait_for_selector(f'section[data-gid="{gid}"]', state='detached'); wait_saved(a)
    weg = set(vorher) - set(stand())
    check('group removed after a foreign save: only its own articles', weg == gruppe, [vorher[i]['name'] for i in weg ^ gruppe])

    # Artikel hinzufügen: Auswahl und Preis kommen an, obwohl der Entwurf bei offenem Fenster ersetzt wurde
    d, m = liste()
    codes = [x.get('code') for x in m['items']]
    nur = next(x for x in m['items'] if x.get('code') and codes.count(x['code']) == 1 and x['id'] not in (I2, ANDERER))
    nur.setdefault('variants', {}).update({'std': {'status': 'hidden'}, 'kiosk': {'status': 'value', 'value': 8.0}})
    assert A.call('save_draft', {'model': m, 'revision': d['revision']})[0] == 200
    abgleich('übernommen')
    a.click('#btn-add-art'); a.wait_for_selector('#ezp-q'); a.fill('#ezp-q', nur['code'])
    a.check(f'[data-sel="{nur["code"]}"]'); a.fill(f'[data-preis="{nur["code"]}"]', '11,11')
    fremd(lambda m: set_price(m, ANDERER, 73.03))
    a.click('#ezp-ok'); a.wait_for_selector(f'tr[data-id="{nur["id"]}"]'); wait_saved(a)
    n = stand()[nur['id']]
    check('article picker adopts selection and price after a foreign save', (n.get('variants') or {}).get('std') is None and price(liste()[1], nur['id']) == 11.11, (n.get('price'), n.get('variants')))
    check('no second copy of the article', sum(1 for x in stand().values() if x.get('code') == nur['code']) == 1)

    # Zusatzpreise: die Zeilen im Fenster zählen nur durch – nie einen anderen Zusatzpreis löschen
    fremd(lambda m: next(x for x in m['items'] if x['id'] == I2).update(altPrices=[{'status': 'value', 'value': 1.1, 'label': 'Schiff'}, {'status': 'value', 'value': 2.2, 'label': 'Flug'}]))
    a.click(f'tr[data-id="{I2}"] [data-act="item"]'); a.wait_for_selector('#altlist .altrow')
    fremd(lambda m: next(x for x in m['items'] if x['id'] == I2).update(altPrices=[{'status': 'value', 'value': 2.2, 'label': 'Flug'}]))
    a.locator('#altlist [data-ia="alt-del"]').first.click()
    a.wait_for_function("document.querySelectorAll('#altlist .altrow').length === 1")
    check('stale extra-price row deletes nothing, window shows the current state', a.input_value('#altlist [data-alt="label"]') == 'Flug' and 'inzwischen' in a.inner_text('#toast')
          and [p['label'] for p in stand()[I2]['altPrices']] == ['Flug'], a.inner_text('#toast'))
    a.click('#item-body [data-close]')

    # Empfehlung und Werbung: das Fenster überschreibt eine fremde Änderung nicht still mit seinem alten Stand
    a.click(f'tr[data-id="{I2}"] [data-act="sale"]'); a.wait_for_selector('#dlg-sale[open]'); a.fill('#sale-body [name="value"]', '9,99')
    fremd(lambda m: next(x for x in m['items'] if x['id'] == I2).update(sale={'value': 3.33, 'since': '2026-10-01'}))
    a.click('#sale-body [type="submit"]'); a.wait_for_function("document.querySelector('#sp-err').textContent.includes('inzwischen') || !document.querySelector('#dlg-sale').open")
    check('recommendation changed meanwhile: shown, not overwritten', a.input_value('#sale-body [name="value"]') == '3,33' and stand()[I2]['sale']['value'] == 3.33, a.inner_text('#sp-err'))
    a.fill('#sale-body [name="value"]', '4,44'); a.click('#sale-body [type="submit"]'); a.wait_for_selector('#dlg-sale', state='hidden'); wait_saved(a)
    check('second click applies it', stand()[I2]['sale']['value'] == 4.44)
    werbung = lambda *ids_, titel='Alt': (lambda m: m['meta'].update(werbung={'std': {'titel': titel, 'artikel': [{'id': i} for i in ids_]}}))
    fremd(werbung(I2))
    a.click('#btn-werbung'); a.fill('#wb-titel', 'Von mir')
    fremd(werbung(I2, I3, titel='Von Erika'))
    a.click('[data-wa="ok"]'); a.wait_for_selector('#dlg-confirm[open]'); a.click('#confirm-body [data-v="0"]'); a.wait_for_selector('#dlg-confirm', state='hidden')
    check('advertising changed meanwhile: question, "Abbrechen" keeps the other version', liste()[1]['meta']['werbung']['std']['titel'] == 'Von Erika')
    a.click('#btn-werbung'); a.fill('#wb-titel', 'Von mir'); a.click('[data-wa="ok"]'); a.wait_for_selector('#dlg-werbung', state='hidden'); wait_saved(a)
    w = liste()[1]['meta']['werbung']['std']
    check('unchanged advertising is applied without a question', w['titel'] == 'Von mir' and [x['id'] for x in w['artikel']] == [I2, I3], w)

    # Stammdaten: läuft noch ein Speichern, das an einer fremden Änderung scheitert, geht die nächste Änderung nicht still verloren
    def stammsatz(code, name):
        r = A.call('master')[1]['master']
        l = [x for x in r['articles'] if x['code'] != code] + [{'code': code, 'name': name, 'category': 'Rind', 'origin': None, 'condition': 'frisch'}]
        assert A.call('master_save', {'rev': r['rev'], 'articles': l})[0] == 200
    code2 = stand()[I2]['code']
    stammsatz(code2, 'Stamm alt'); stammsatz('99990', 'Fremd eins')
    a.reload(); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]'); wait_saved(a)
    a.click('#vt-master'); a.wait_for_selector(f'#ms-list tr[data-mcode="{code2}"]'); a.click('#vt-edit')
    stammsatz('99991', 'Fremd zwei')
    da, los = halten(a, 'master_save')
    a.click(f'tr[data-id="{I3}"] [data-act="item"]'); a.click('#item-body [data-ia="to-master"]'); da(); a.click('#item-body [data-close]')
    a.click('#vt-master'); a.click(f'#ms-list tr[data-mcode="{code2}"] .m-code'); a.fill('#master-art-body [name="name"]', 'Stamm neu'); a.click('#master-art-body [type="submit"]')
    los(); a.wait_for_function("!document.querySelector('#dlg-master-art').open || document.querySelector('#ma-err').textContent")
    name = next(x['name'] for x in A.call('master')[1]['master']['articles'] if x['code'] == code2)
    check('master data change during a failing save: saved, or the window says it is not', (name == 'Stamm neu') == (a.locator('#dlg-master-art[open]').count() == 0), (name, a.locator('#dlg-master-art[open]').count()))
    if a.locator('#dlg-master-art[open]').count(): a.click('#master-art-body [data-close]')
    a.click('#vt-edit'); wait_saved(a)

    # gewähltes Kundenangebot wird anderswo gelöscht: angefangener Preis und offene Rückfrage gelten nie dem Wochenangebot
    alt = price(liste()[1], I2)
    a.click('[data-offer="kiosk"]'); f = a.locator(f'tr[data-id="{I2}"] input[data-f="vprice"]'); f.click(); f.fill('1,11')
    angebote_setzen(lambda l: [x for x in l if x['id'] != 'kiosk'])
    abgleich('gibt es nicht mehr')
    a.keyboard.press('Enter'); a.wait_for_selector(f'tr[data-id="{I2}"] input[data-f="price"]'); wait_saved(a)
    check('customer price typed while the offer was deleted never becomes the public price', price(liste()[1], I2) == alt and pin(a, I2).input_value().replace(',', '.') == f'{alt:.2f}', (alt, price(liste()[1], I2)))
    a.click('[data-offer="markt"]'); a.locator('#groups [data-act="g-del"]').first.click(); a.wait_for_selector('#dlg-confirm[open]')
    vorher = stand()
    angebote_setzen(lambda l: [x for x in l if x['id'] != 'markt'])
    abgleich('gibt es nicht mehr')
    check('open question closes with the deleted offer', a.locator('dialog[open]').count() == 0 and a.inner_text('#oh-name') == 'Wochenangebot')
    versteckt = lambda st: {i for i, x in st.items() if ((x.get('variants') or {}).get('std') or {}).get('status') == 'hidden'}
    check('weekly offer untouched', set(stand()) == set(vorher) and versteckt(stand()) == versteckt(vorher))

    # … aber ein Fenster einer anderen Ansicht gehört nicht zum gewählten Angebot und bleibt offen
    angebote_setzen(lambda l: l + [{'id': 'halle', 'name': 'Halle', 'fallback': 'hidden', 'gruppen': []}]); sync(a)
    a.click('[data-offer="halle"]'); a.click('#vt-sonder'); a.click('#so-neu'); a.wait_for_selector('#dlg-sonder[open]'); a.fill('#so-name', 'Aktion Januar')
    angebote_setzen(lambda l: [x for x in l if x['id'] != 'halle'])
    abgleich('gibt es nicht mehr')
    check('dialog of another view survives', a.locator('#dlg-sonder[open]').count() == 1 and a.input_value('#so-name') == 'Aktion Januar')
    a.click('#dlg-sonder [data-close]'); a.click('#vt-edit')

    # Stammdaten → Angebote: ein Klick, solange die Liste neu lädt, träfe die Zeile der alten Liste; Eingaben beim Speichern gingen verloren
    a.evaluate("WA.setView('angebote')"); a.wait_for_selector('#view-angebote:not([inert]) tr[data-oi]'); a.evaluate("WA.setView('edit')")
    angebote_setzen(lambda l: l[1:])
    da, los = halten(a, 'offers')
    a.evaluate("WA.setView('angebote')"); da()
    klick_auf(a, a.locator('#view-angebote tr[data-oi] [data-ofa="del"]').nth(1))
    check('offer list is locked while reloading', a.locator('#dlg-confirm[open]').count() == 0)
    los(); a.wait_for_selector('#view-angebote:not([inert]) tr[data-oi]')
    namen = lambda: [x.input_value() for x in a.locator('#view-angebote [data-of="name"]').all()]
    server = lambda: [x['name'] for x in A.call('offers')[1]['offers']]
    check('list shows the current offers', namen() == server(), (namen(), server()))
    a.fill('#view-angebote [data-of="name"] >> nth=0', 'Neuer Name')
    da, los = halten(a, 'offers_save')
    a.click('#view-angebote [data-ofa="save"]'); da()
    klick_auf(a, a.locator('#view-angebote [data-of="name"]').nth(1)); a.keyboard.type('XX')
    waehrend = namen()   # angenommen und danach verworfen wäre ein stiller Verlust
    los(); a.wait_for_function("document.querySelector('#toast').textContent.includes('Angebote gespeichert')")
    check('nothing typed during saving gets lost silently', namen() == server() and server()[0] == 'Neuer Name' and not any('XX' in x for x in waehrend), (waehrend, server()))
    check('no page errors', not errs, errs[:3])
    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
