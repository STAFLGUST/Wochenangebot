"""Testgruppe users: Mitarbeiterzugänge – Rollen, serverseitige Rechte, Protokoll, Sperren und Zwei-Faktor-Pflicht je Nutzer."""
from umgebung import storage_raw, storage_write
from auth_helpers import read_users
from umgebung import BASE  # Testserver je Gruppe (parallel)
import sys
from versand_hilfe import veroeffentlichen
import json, os, re
from playwright.sync_api import sync_playwright
B = BASE
from umgebung import SH, FIX, REPO, WORK, XL44, wait_text, until
from testdaten import de, preis, preise, artikel, bestand_kg
DATA = os.environ['UDATA']
res = []
def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))

def login(pg, user, pw, wait=True):
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit')
    if wait: pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
def logout(pg):
    pg.click('#btn-more'); pg.click('[data-act="logout"]'); pg.wait_for_selector('#screen-auth:not([hidden])')
def set_price(pg, code, v):
    i = pg.locator(f'tr[data-id]:has(input[data-f="code"][value="{code}"]) input[data-f="price"]').first
    i.fill(v); i.press('Tab')
    pg.wait_for_function("document.querySelector('#save-state').className.includes('saved')", timeout=8000)
def api_from_page(pg, action, body):
    return pg.evaluate("""async ([action, body]) => {
        const s = await (await fetch('../api/?action=status', {credentials:'same-origin'})).json();
        const r = await fetch('../api/?action=' + action, {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json','X-CSRF-Token': s.csrf || ''}, body: JSON.stringify(body)});
        return [r.status, await r.json()];
    }""", [action, body])

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 1440, 'height': 950}, accept_downloads=True)
    a = ctx.new_page(); errs = []
    a.on('pageerror', lambda e: errs.append(str(e))); a.on('dialog', lambda d: d.accept())

    # ---- Migration bisheriges Passwort → Nutzer „admin“
    login(a, 'admin', 'Sicheres-Passwort-1')
    check('migration: old password works as user admin', True)
    check('admin.php migrated away, nutzer.php exists', storage_raw('admin') is None and storage_raw('nutzer') is not None)
    check('admin sees Nutzer + Protokoll tabs', a.locator('#vt-users').is_visible() and a.locator('#vt-log').is_visible())
    a.click('#btn-more'); check('menu shows user + role', 'Administrator' in a.inner_text('#menu-user') and 'admin' in a.inner_text('#menu-user')); a.keyboard.press('Escape')

    # ---- Nutzer anlegen
    a.click('#vt-users'); a.wait_for_selector('.utab')
    check('users list has admin', a.locator('.utab tbody tr').count() == 1)
    def add_user(uname, name, role, pw, must=True):
        a.click('#user-add'); a.wait_for_selector('#dlg-user[open]')
        vor, _, nach = name.rpartition(' ')
        a.fill('#user-body [name=vorname]', vor or name); a.fill('#user-body [name=nachname]', nach if vor else 'Test'); a.fill('#user-body [name=username]', uname)
        a.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", role)
        a.fill('#user-body [name=password]', pw)
        if not must: a.uncheck('#user-body [name=mustChange]')
        a.click('#user-body [type=submit]')
    def fertig():   # nach dem Anlegen: Abschluss-Schritt mit den Zugangsdaten, „Fertig“ schließt
        a.wait_for_selector('#user-body .us-fertig'); a.click('#user-body .dlg-foot [data-close]')
        a.wait_for_function("!document.querySelector('#dlg-user').open")
    add_user('anna', 'Anna Beispiel', 'editor', 'Start-Kennwort-123'); fertig()
    add_user('ben', 'Ben Leser', 'viewer', 'Leser-Kennwort-123', must=False); fertig()
    check('3 users listed', a.locator('.utab tbody tr').count() == 3, a.locator('.utab tbody tr').count())
    check('role badges', 'Bearbeiter' in a.inner_text('.utab') and 'Nur ansehen' in a.inner_text('.utab'))
    add_user('Anna', 'Doppelt', 'viewer', 'Irgendwas-123')
    wait_text(a, '#user-err', 'bereits vergeben'); check('duplicate username rejected', 'bereits vergeben' in a.inner_text('#user-err'), a.inner_text('#user-err'))
    a.fill('#user-body [name=username]', 'x'); a.click('#user-body [type=submit]'); wait_text(a, '#user-err', 'Benutzername')
    check('invalid username rejected', 'Benutzername' in a.inner_text('#user-err'))
    a.click('#user-body [data-uact="gen"]'); gp = a.input_value('#user-body [name=password]'); check('password suggestion', len(gp) >= 12, gp)
    a.click('#user-body .dlg-foot [data-close]'); a.wait_for_function("!document.querySelector('#dlg-user').open")
    a.screenshot(path=SH + '/users.png')
    # eigener Zugang: Rolle / aktiv gesperrt
    a.locator('.utab tbody tr:has-text("(Sie)")').click(); a.wait_for_selector('#dlg-user[open]')
    check('own role + active locked', a.locator('#user-body [name=rollen]:disabled').count() == 3 and a.locator('#user-body [name=active]').is_disabled() and a.locator('#user-body [data-uact=del]').count() == 0)
    a.click('#user-body .dlg-foot [data-close]'); a.wait_for_function("!document.querySelector('#dlg-user').open")
    r = api_from_page(a, 'user_save', {'id': a.evaluate("1") and '', 'name': 'x'})
    check('server validates role', r[0] == 422, r)

    # ---- Änderungen protokollieren (zusammengefasst)
    a.click('#vt-edit')
    set_price(a, '10601', '24,10')
    set_price(a, '10601', '24,50')
    set_price(a, '10823', '15,00')
    a.click('#vt-log'); a.wait_for_selector('.ltab')
    t = a.inner_text('#log-list')
    check('log: login entry', 'Angemeldet' in t)
    check('log: merged draft entry', t.count('Entwurf bearbeitet:') == 1 and '2 Preise geändert' in t, re.sub(r'\s+', ' ', t)[:400])
    a.locator('tr.lrow.has-d:has-text("Entwurf bearbeitet")').first.click(); a.wait_for_selector('.ctab')
    ct = a.inner_text('.ctab')
    check('details: start value → 24,50 (start value kept)', '10601' in ct and de(preis('10601')) + ' €/kg' in ct and '24,50 €/kg' in ct and '24,10' not in ct, ct)
    a.screenshot(path=SH + '/log.png')
    # Rücknahme hebt Eintrag auf
    a.click('#vt-edit'); set_price(a, '10823', de(preis('10823')))
    a.click('#vt-log'); a.wait_for_selector('.ltab'); a.locator('tr.lrow.has-d:has-text("Entwurf bearbeitet")').first.click(); a.wait_for_selector('.ctab')
    check('reverting a change removes it from entry', '10823' not in a.inner_text('.ctab') and '1 Preis geändert' in a.inner_text('#log-list'))

    logout(a)
    # ---- falsches Passwort
    login(a, 'ben', 'falsch-falsch', wait=False); a.wait_for_function("document.querySelector('#auth-err').textContent.length > 0")
    check('wrong password rejected', 'nicht korrekt' in a.inner_text('#auth-err'))

    # ---- Bearbeiter mit Pflicht-Passwortwechsel
    login(a, 'anna', 'Start-Kennwort-123', wait=False); a.wait_for_selector('#pw2-wrap:not([hidden])')
    check('must-change screen shown', 'eigenes Passwort' in a.inner_text('#auth-intro') and not a.locator('#au-user-wrap').is_visible())
    a.fill('#pw1', 'Neu-Kennwort-4567'); a.fill('#pw2', 'Neu-Kennwort-4567'); a.click('#auth-submit')
    try:
        a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
    except Exception:   # Diagnose für seltene CI-Ausreißer: Meldung und Bild festhalten
        print('FAIL must-change: editor not shown  ' + repr(a.inner_text('#auth-err')) + ' auth hidden=' + str(a.locator('#screen-auth').is_hidden()))
        a.screenshot(path=SH + '/users-mustchange-fehler.png')
        raise
    check('editor: no admin tabs', not a.locator('#vt-users').is_visible() and not a.locator('#vt-log').is_visible())
    # Veröffentlichen liegt seit 13.11.2026 im Modul Versand: Bearbeiter haben das Recht, aber ohne Modulzugang keinen Weg dorthin
    check('editor: „Drucken“ statt „Veröffentlichen“, ohne Zugang kein Verweis „Zum Versand“', a.locator('#btn-drucken').is_visible()
          and a.locator('#btn-publish').count() == 0 and a.locator('#btn-send').count() == 0 and a.locator('a.zum-versand').count() == 0)
    r = api_from_page(a, 'user_save', {'name': 'Hack', 'username': 'hack', 'role': 'admin', 'active': True, 'password': 'Hack-Hack-123'})
    check('editor cannot create users (403)', r[0] == 403, r)
    set_price(a, '10701', '29,00')
    r = api_from_page(a, 'versand_veroeffentlichen', {'revision': 0})
    check('editor without access to Versand cannot publish (403)', r[0] == 403 and r[1].get('code') == 'kein_modulzugang', r)
    _nu = read_users()   # Anna bekommt den Zugang zum Versand (wie über Verwaltung → Mitarbeiter, Ausnahme „erlauben“)
    for _u in _nu['users']:
        if _u['username'] == 'anna': _u['grant'] = ['versand.zugang']
    storage_write('nutzer', _nu)
    veroeffentlichen(a)
    a.reload(); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]'); a.wait_for_selector('#save-state a.zum-versand')
    check('editor with access: „Zum Versand“ in der Statuszeile', a.locator('#save-state a.zum-versand').count() == 1, a.inner_text('#save-state'))
    logout(a)

    # ---- Nur ansehen
    login(a, 'ben', 'Leser-Kennwort-123')
    check('viewer: inputs disabled', a.locator('tr[data-id] input[data-f="price"]').first.is_disabled() and a.locator('#m-week').is_disabled())
    check('viewer: search still usable', a.locator('#ed-q').is_enabled())
    check('viewer: no link to Versand, import hidden', a.locator('a.zum-versand').count() == 0 and a.locator('#btn-publish').count() == 0 and not a.locator('#btn-import').is_visible())
    check('viewer: read-only state shown', 'Nur Ansicht' in a.inner_text('#save-state'))
    a.locator('tr[data-id] [data-act="item"]').first.click(); a.wait_for_selector('#dlg-item[open]')
    check('viewer: item dialog read-only', a.locator('#item-body [name=price]').is_disabled() and not a.locator('#item-body [data-ia=del]').is_visible())
    a.keyboard.press('Escape')
    r = api_from_page(a, 'save_draft', {'model': {'meta': {}, 'groups': [], 'items': []}, 'revision': 0})
    check('viewer cannot save draft (403)', r[0] == 403, r)
    r = api_from_page(a, 'publish', {'model': {}})
    check('viewer cannot publish (403)', r[0] == 403, r)
    a.click('#vt-hist'); a.wait_for_selector('#hist-data')
    check('viewer can view price history', a.locator('#view-hist').is_visible())
    a.screenshot(path=SH + '/viewer.png')

    # ---- Admin deaktiviert Ben → Sitzung endet
    b = br.new_context(viewport={'width': 1440, 'height': 950}).new_page(); b.on('pageerror', lambda e: errs.append('b: ' + str(e)))
    login(b, 'admin', 'Sicheres-Passwort-1')
    b.click('#vt-users'); b.wait_for_selector('.utab'); b.locator('.utab tbody tr:has-text("Ben Leser")').click(); b.wait_for_selector('#dlg-user[open]')
    b.uncheck('#user-body [name=active]'); b.click('#user-body [type=submit]'); b.wait_for_function("!document.querySelector('#dlg-user').open"); b.wait_for_timeout(300)
    check('ben shown deactivated', 'deaktiviert' in b.locator('.utab tbody tr:has-text("Ben Leser")').inner_text(), b.inner_text('.utab'))
    # Kein Klick nötig: der Hintergrundabgleich kann die Anmeldemaske schon gezeigt haben (gewollt)
    st = a.evaluate("fetch('../api/?action=draft',{credentials:'same-origin'}).then(r=>r.status)")
    check('deactivated user session ends (401)', st == 401, st)
    logout_ok = True
    a.goto(B + '/admin/'); a.wait_for_selector('#screen-auth:not([hidden])')
    a.fill('#au-user', 'ben'); a.fill('#pw1', 'Leser-Kennwort-123'); a.click('#auth-submit'); a.wait_for_function("document.querySelector('#auth-err').textContent.length > 0")
    check('deactivated user cannot log in', 'deaktiviert' in a.inner_text('#auth-err'), a.inner_text('#auth-err'))

    # ---- Passwort für Anna neu setzen → muss ändern
    b.locator('.utab tbody tr:has-text("Anna Beispiel")').click(); b.wait_for_selector('#dlg-user[open]')
    b.fill('#user-body [name=password]', 'Reset-Kennwort-999'); b.click('#user-body [type=submit]')
    b.wait_for_selector('#user-body .us-fertig'); b.click('#user-body .dlg-foot [data-close]'); b.wait_for_function("!document.querySelector('#dlg-user').open")
    check('anna must change after reset', 'muss Passwort ändern' in b.locator('.utab tbody tr:has-text("Anna Beispiel")').inner_text())
    # letzter Admin
    r = api_from_page(b, 'user_delete', {'id': b.locator('.utab tbody tr:has-text("(Sie)")').get_attribute('data-uid')})
    check('cannot delete self', r[0] == 422, r)
    # Ben löschen – Ben war schon mit der zentralen Anmeldung verknüpft (oidcSub, wie nach der ersten Anmeldung über Keycloak):
    # die Kennung wird als gelöscht vermerkt, damit das Konto nie mit einem neuen „ben“ verknüpft (lib/oidc.php). Hier ist die
    # Kontenverwaltung nicht eingerichtet → Hinweis, dass das Konto dort bestehen bleibt (Löschen über konten.sh verwaist).
    _nu = read_users()
    for _u in _nu['users']:
        if _u['username'] == 'ben': _u['oidcSub'] = '0f0e0d0c-1111-4222-8333-944455556666'
    storage_write('nutzer', _nu)
    b.locator('.utab tbody tr:has-text("Ben Leser")').click(); b.wait_for_selector('#dlg-user[open]')
    b.click('#user-body [data-uact=del]'); b.click('#dlg-confirm [data-v="1"]')
    until(lambda: b.locator('.utab tbody tr').count() == 2)
    check('ben deleted', b.locator('.utab tbody tr').count() == 2)
    _weg = json.loads((lambda r: r.split('\n', 1)[1] if r.startswith('<?php') else r)(storage_raw('oidc-geloescht') or '{}'))
    check('verknüpfte Kennung als gelöscht vermerkt (oidc-geloescht)', '0f0e0d0c-1111-4222-8333-944455556666' in _weg, _weg)
    check('Hinweis: Konto der zentralen Anmeldung gibt keinen Zugang mehr, Löschen über konten.sh verwaist',
          'keinen Zugang mehr' in b.inner_text('#toast') and 'konten.sh verwaist' in b.inner_text('#toast'), b.inner_text('#toast'))

    # ---- Protokoll vollständig
    b.click('#vt-log'); b.wait_for_selector('.ltab')
    t = b.inner_text('#log-list')
    for label, cond in [('anna password change', 'Eigenes Passwort geändert' in t), ('publish by anna', 'veröffentlicht' in t and 'Anna Beispiel' in t),
                        ('failed login logged', 'Anmeldung fehlgeschlagen' in t and '„ben“' in t), ('user created', 'Mitarbeiter „anna“' in t),
                        ('user deleted', '„ben“ (Ben Leser) gelöscht' in t), ('deactivation logged', True)]:
        check('log: ' + label, cond)
    b.locator('tr.lrow:has-text("Mitarbeiter „ben“ geändert")').first.click(); b.wait_for_timeout(200)
    check('log details: deactivation', 'deaktiviert' in b.inner_text('#log-list'))
    b.select_option('#log-user', 'anna'); b.wait_for_timeout(200)
    names = set(x.strip() for x in b.locator('.ltab .l-user .uname').all_inner_texts())
    check('filter by user', names == {'anna'}, names)
    b.select_option('#log-user', ''); b.select_option('#log-type', 'publish'); b.wait_for_timeout(200)
    check('filter by type', b.locator('tr.lrow').count() == 1)
    b.select_option('#log-type', ''); b.fill('#log-q', '10701'); b.wait_for_timeout(300)
    check('search in details', b.locator('tr.lrow').count() >= 2, b.locator('tr.lrow').count())
    b.fill('#log-q', '')
    # Jeder Vorgang, den der Server schreibt, hat hier eine Bezeichnung (sonst steht der technische Name in der Spalte)
    _js = open(os.path.join(REPO, 'app', 'assets', 'admin-verwaltung.js'), encoding='utf-8').read()
    _label = set(re.findall(r'(\w+): ', _js.split('const ACTION_LABEL = {')[1].split('};')[0]))
    _arten = set()
    for _w, _, _dateien in os.walk(os.path.join(REPO, 'app', 'api')):
        for _f in _dateien:
            if _f.endswith('.php'): _arten |= set(re.findall(r"\baudit\('([a-z_]+)'", open(os.path.join(_w, _f), encoding='utf-8', errors='replace').read()))
    check('Protokoll: jeder Vorgang hat eine Bezeichnung', len(_arten) > 30 and not _arten - _label, _arten - _label)
    # Anmeldung über Keycloak schrieb Einzelheiten als {Name: Wert} statt als Liste: Suche und Anzeige müssen auch das lesen
    _m = 'protokoll/' + __import__('time').strftime('%Y-%m', __import__('time').gmtime())
    _roh = storage_raw(_m)
    _log = json.loads(_roh.split('\n', 1)[1] if _roh.startswith('<?php') else _roh)
    storage_write(_m, _log + [{**_log[-1], 'a': 'oidc_stufe', 's': 'Zweite Stufe angefordert (Test)', 'd': {'stufe': 'einfaktor-xyz', 'app': 'crm'}}])
    b.click('#vt-users'); b.click('#vt-log'); wait_text(b, '#log-list', 'Zweite Stufe angefordert (Test)')
    b.fill('#log-q', 'einfaktor-xyz'); wait_text(b, '#log-count', '1')
    check('Protokoll: Suche findet Einzelheiten der zentralen Anmeldung', b.locator('tr.lrow').count() == 1, b.locator('tr.lrow').count())
    b.locator('tr.lrow').first.click(); wait_text(b, '.ctab', 'einfaktor-xyz')
    check('… und zeigt sie an', 'Stufe' in b.inner_text('.ctab'), b.inner_text('.ctab'))
    b.select_option('#log-type', 'auth')
    check('… sie gehören zu „Anmeldungen“', b.locator('tr.lrow').count() == 1)
    b.select_option('#log-type', ''); b.fill('#log-q', ''); until(lambda: b.locator('tr.lrow').count() > 1)
    with b.expect_download() as dl: b.click('#log-csv')
    csv = open(dl.value.path(), encoding='utf-8-sig').read()
    check('CSV export', csv.startswith('Datum;Uhrzeit;Benutzername') and '10601' in csv and de(preis('10601')) + ' €/kg' in csv)

    # ---- Mobil
    m = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True).new_page()
    login(m, 'admin', 'Sicheres-Passwort-1')
    m.click('#vt-users'); m.wait_for_selector('.utab'); m.screenshot(path=SH + '/users-mobile.png')
    sw1 = m.evaluate('document.documentElement.scrollWidth')
    m.click('#vt-log'); m.wait_for_selector('.ltab'); m.locator('tr.lrow.has-d').first.click(); m.wait_for_timeout(200); m.screenshot(path=SH + '/log-mobile.png')
    sw2 = m.evaluate('document.documentElement.scrollWidth')
    check('mobile no h-scroll', sw1 <= 390 and sw2 <= 390, (sw1, sw2))

    # ---- Zwei-Faktor-Pflicht je Nutzer (Feld twofaPflicht; wirkt über twofa_required auf beide Anmeldewege)
    PW_CLARA = 'Pflicht-Kennwort-123'
    BOX = '#user-body [name=twofaPflicht]'
    def nutzer_roh(name):
        return next(u for u in read_users()['users'] if u['username'] == name)
    z = br.new_context(viewport={'width': 1440, 'height': 950}).new_page(); z.on('pageerror', lambda e: errs.append('z: ' + str(e))); z.on('dialog', lambda d: d.accept())
    login(z, 'admin', 'Sicheres-Passwort-1')   # frische Anmeldung: Bestätigung für user_save gültig
    z.click('#vt-users'); z.wait_for_selector('.utab')
    z.click('#user-add'); z.wait_for_selector('#dlg-user[open]')
    check('2FA-Pflicht: Häkchen beim Anlegen frei und nicht gesetzt', z.locator(BOX).is_enabled() and not z.is_checked(BOX))
    check('2FA-Pflicht: Hinweis nennt beide Anmeldewege', 'STAFL-Anmeldung' in z.inner_text('#us-2fa-hint'), z.inner_text('#us-2fa-hint'))
    z.fill('#user-body [name=vorname]', 'Clara'); z.fill('#user-body [name=nachname]', 'Pflicht'); z.fill('#user-body [name=username]', 'clara')
    z.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'editor'); z.fill('#user-body [name=password]', PW_CLARA); z.uncheck('#user-body [name=mustChange]')
    z.check(BOX); z.click('#user-body [type=submit]')
    z.wait_for_selector('#user-body .us-fertig'); z.click('#user-body .dlg-foot [data-close]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    check('2FA-Pflicht: beim Anlegen gespeichert', nutzer_roh('clara').get('twofaPflicht') is True, nutzer_roh('clara'))
    row = z.locator('.utab tbody tr:has-text("Clara Pflicht")')
    until(lambda: '2FA-Pflicht' in row.inner_text())
    z.screenshot(path=SH + '/users-2fa-pflicht-liste.png')
    check('2FA-Pflicht: Kennzeichen in der Nutzerliste', '2FA-Pflicht' in row.inner_text() and z.locator('.utab .tf-pflicht').count() == 1, row.inner_text())
    cid = nutzer_roh('clara')['id']; aid = nutzer_roh('admin')['id']

    # Bisherige Anmeldung: Einrichtung des zweiten Faktors wird erzwungen (wie bei Administratoren)
    c = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True).new_page(); c.on('pageerror', lambda e: errs.append('c: ' + str(e)))
    login(c, 'clara', PW_CLARA, wait=False); c.wait_for_selector('#auth-twofa:not([hidden]) .tf-qr svg')
    check('2FA-Pflicht: Anmeldung verlangt die Einrichtung (QR-Code)', c.locator('#screen-editor').is_hidden())
    c.screenshot(path=SH + '/users-2fa-pflicht-anmeldung-mobile.png')
    st = c.evaluate("fetch('../api/?action=status').then(r => r.json())")
    check('2FA-Pflicht: status meldet needTwofa/twofaRequired', st.get('user', {}).get('needTwofa') is True and st['user'].get('twofaRequired') is True, st.get('user'))
    r = c.evaluate("fetch('../api/?action=draft').then(async r => [r.status, await r.json()])")
    check('2FA-Pflicht: ohne zweiten Faktor keine Aktion (403)', r[0] == 403 and 'Zwei-Faktor' in r[1].get('error', ''), r)
    r = api_from_page(c, 'user_save', {'id': cid, 'name': 'Clara Pflicht', 'role': 'editor', 'active': True, 'twofaPflicht': False})
    check('2FA-Pflicht: Nutzer kann sie sich nicht selbst entfernen (403)', r[0] == 403 and nutzer_roh('clara').get('twofaPflicht') is True, r)

    # Dialog „Nutzer bearbeiten“: Häkchen gesetzt; Bildschirmfotos Desktop und 390 px
    row.click(); z.wait_for_selector('#dlg-user[open]')
    check('2FA-Pflicht: Bearbeiten zeigt Häkchen gesetzt und änderbar', z.is_checked(BOX) and z.locator(BOX).is_enabled())
    z.locator('#user-body .us-2fa').scroll_into_view_if_needed(); z.screenshot(path=SH + '/users-2fa-pflicht.png')
    z.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'admin')
    check('2FA-Pflicht: Administrator bei Einstellung „freiwillig“ – Häkchen bleibt frei, Hinweis auf STAFL-Anmeldung',
          z.locator(BOX).is_enabled() and z.is_checked(BOX) and 'Administratoren immer' in z.inner_text('#us-2fa-hint'), z.inner_text('#us-2fa-hint'))
    z.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'editor')
    z.click('#user-body .dlg-foot [data-close]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    mz = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True).new_page(); mz.on('pageerror', lambda e: errs.append('mz: ' + str(e)))
    login(mz, 'admin', 'Sicheres-Passwort-1'); mz.click('#vt-users'); mz.wait_for_selector('.utab')
    mz.locator('.utab tbody tr:has-text("Clara Pflicht")').click(); mz.wait_for_selector('#dlg-user[open]')
    mz.locator('#user-body .us-2fa').scroll_into_view_if_needed(); mz.screenshot(path=SH + '/users-2fa-pflicht-mobile.png')
    sw = mz.evaluate('document.documentElement.scrollWidth')
    check('2FA-Pflicht: Dialog 390 px ohne waagerechtes Scrollen', sw <= 390, sw)
    mz.context.close()

    # Sicherheitseinstellung verpflichtet ohnehin (Anzeige; Antwort der Schnittstelle simuliert): Häkchen gesetzt und gesperrt
    modus = {'w': 'admins'}
    def users_modus(route):
        if not modus['w']: route.fallback(); return
        resp = route.fetch(); j = resp.json(); j['twofaModus'] = modus['w']; route.fulfill(response=resp, json=j)
    z.route(re.compile(r'.*/api/\?action=users$'), users_modus)
    z.click('#vt-log'); z.wait_for_selector('.ltab'); z.click('#vt-users'); z.wait_for_selector('.utab')
    z.locator('.utab tbody tr:has-text("Clara Pflicht")').click(); z.wait_for_selector('#dlg-user[open]')
    z.uncheck(BOX); z.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'admin')
    check('2FA-Pflicht: „für Administratoren“ + Rolle Administrator → gesetzt und gesperrt',
          z.locator(BOX).is_disabled() and z.is_checked(BOX) and 'Für Administratoren' in z.inner_text('#us-2fa-hint'), z.inner_text('#us-2fa-hint'))
    z.screenshot(path=SH + '/users-2fa-pflicht-gesperrt.png')
    z.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'editor')
    check('2FA-Pflicht: zurück zu Bearbeiter → eigene Auswahl wieder da', z.locator(BOX).is_enabled() and not z.is_checked(BOX))
    z.click('#user-body .dlg-foot [data-close]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    z.locator('.utab tbody tr:has-text("(Sie)")').click(); z.wait_for_selector('#dlg-user[open]')
    check('2FA-Pflicht: eigener Administrator-Zugang gesetzt und gesperrt', z.locator(BOX).is_disabled() and z.is_checked(BOX))
    z.click('#user-body .dlg-foot [data-close]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    modus['w'] = 'all'
    z.evaluate("document.querySelector('.utab').dataset.alt = '1'")   # die bisherige Liste steht bis zur neuen Antwort noch da
    z.click('#vt-log'); z.wait_for_selector('.ltab'); z.click('#vt-users'); z.wait_for_selector('.utab:not([data-alt])')
    z.locator('.utab tbody tr:has-text("Clara Pflicht")').click(); z.wait_for_selector('#dlg-user[open]')
    check('2FA-Pflicht: „für alle Zugänge“ → auch Bearbeiter gesetzt und gesperrt',
          z.locator(BOX).is_disabled() and z.is_checked(BOX) and 'alle Zugänge' in z.inner_text('#us-2fa-hint'), z.inner_text('#us-2fa-hint'))
    z.click('#user-body [type=submit]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    check('2FA-Pflicht: gesperrtes Häkchen wird nicht gesendet – gespeicherte Pflicht bleibt', nutzer_roh('clara').get('twofaPflicht') is True)
    modus['w'] = None   # wieder die echte Antwort (Route bleibt bestehen: kein Abbruch einer laufenden Anfrage)

    # Server: eigener Zugang, ältere Oberfläche, Protokoll
    r = api_from_page(z, 'user_save', {'id': aid, 'name': 'Administrator', 'role': 'admin', 'active': True, 'twofaPflicht': True})
    check('2FA-Pflicht: eigene Pflicht nur durch anderen Administrator (403)', r[0] == 403 and not nutzer_roh('admin').get('twofaPflicht'), r)
    r = api_from_page(z, 'user_save', {'id': cid, 'vorname': 'Clara', 'nachname': 'Pflicht', 'role': 'editor', 'active': True})
    check('2FA-Pflicht: Speichern ohne Feld (ältere Oberfläche) lässt sie unverändert', r[0] == 200 and r[1]['user'].get('twofaPflicht') is True and nutzer_roh('clara').get('twofaPflicht') is True, r)

    # Administrator nimmt die Pflicht zurück (Oberfläche) → protokolliert, Anmeldung ohne zweiten Faktor wieder möglich
    z.click('#vt-log'); z.wait_for_selector('.ltab'); z.click('#vt-users'); z.wait_for_selector('.utab')
    z.locator('.utab tbody tr:has-text("Clara Pflicht")').click(); z.wait_for_selector('#dlg-user[open]')
    z.uncheck(BOX); z.click('#user-body [type=submit]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    ohne = until(lambda: '2FA-Pflicht' not in z.locator('.utab tbody tr:has-text("Clara Pflicht")').inner_text())
    check('2FA-Pflicht: entfernt (Feld gelöscht, Liste ohne Kennzeichen)', ohne and 'twofaPflicht' not in nutzer_roh('clara'), nutzer_roh('clara'))
    z.click('#vt-log'); z.wait_for_selector('.ltab')
    z.locator('tr.lrow.has-d:has-text("Mitarbeiter „clara“ geändert")').first.click(); wait_text(z, '#log-list', 'Zwei-Faktor-Pflicht')
    lt = z.inner_text('#log-list')
    check('2FA-Pflicht: Änderung im Protokoll (ja → nein)', 'Zwei-Faktor-Pflicht' in lt and 'nein' in lt, re.sub(r'\s+', ' ', lt)[:300])
    c.context.close()
    c = br.new_context(viewport={'width': 1440, 'height': 950}).new_page(); c.on('pageerror', lambda e: errs.append('c2: ' + str(e)))
    login(c, 'clara', PW_CLARA)
    check('2FA-Pflicht: ohne Pflicht Anmeldung ohne zweiten Faktor', c.locator('#screen-editor').is_visible())
    r = api_from_page(c, 'user_save', {'id': cid, 'name': 'Clara Pflicht', 'role': 'editor', 'active': True, 'twofaPflicht': True})
    check('2FA-Pflicht: Bearbeiter darf das Feld nicht setzen (403)', r[0] == 403 and 'twofaPflicht' not in nutzer_roh('clara'), r)
    # erneut verpflichtet, während Clara angemeldet ist → nächste Aktion verlangt den zweiten Faktor
    r = api_from_page(z, 'user_save', {'id': cid, 'name': 'Clara Pflicht', 'role': 'editor', 'active': True, 'twofaPflicht': True})
    check('2FA-Pflicht: per Schnittstelle gesetzt (Administrator)', r[0] == 200 and nutzer_roh('clara').get('twofaPflicht') is True, r)
    r = c.evaluate("fetch('../api/?action=draft').then(async r => [r.status, await r.json()])")
    check('2FA-Pflicht: laufende Sitzung ohne zweiten Faktor danach gesperrt (403)', r[0] == 403 and 'Zwei-Faktor' in r[1].get('error', ''), r)
    # ── Zentrale Anmeldung (lib/anmeldekonten.php): ohne Keycloak-Host und ohne Client „konten“ nur ein verständlicher Hinweis ──
    r = z.evaluate("id => fetch('../api/?action=anmeldekonto&id=' + encodeURIComponent(id)).then(async r => [r.status, await r.json()])", cid)
    check('Anmeldekonto: ohne Einrichtung „noch nicht eingerichtet“ mit Konsolenbefehl (kein Fehler 500), Neustart des Mitarbeiter-Containers (ADR-007)',
          r[0] == 200 and r[1]['konto']['eingerichtet'] is False and 'konten.sh realm-aktualisieren' in r[1]['konto'].get('hinweis', '')
          and 'docker compose up -d app-mitarbeiter' in r[1]['konto'].get('hinweis', ''), r)
    r = api_from_page(z, 'anmeldekonto_aendern', {'id': cid, 'was': 'passwort', 'passwort': 'Zentral-Kennwort-123'})
    check('Anmeldekonto ändern: ohne Einrichtung 503 mit Hinweis, nichts gespeichert', r[0] == 503 and 'realm-aktualisieren' in r[1].get('error', '')
          and 'Zentral-Kennwort-123' not in (storage_raw('nutzer') or ''), r)
    r = api_from_page(z, 'anmeldekonto_aendern', {'id': cid, 'was': 'loeschen'})
    check('Anmeldekonto ändern: unbekannte Aktion 422', r[0] == 422, r)
    r = api_from_page(z, 'anmeldekonto_aendern', {'id': aid, 'was': 'entsperren'})
    check('Anmeldekonto ändern: eigenes Konto 403', r[0] == 403, r)
    r = c.evaluate("fetch('../api/?action=anmeldekonto&id=x').then(r => r.status)")
    check('Anmeldekonto: nur Administratoren (Bearbeiterin 403)', r == 403, r)
    r = api_from_page(c, 'anmeldekonto_aendern', {'id': cid, 'was': 'entsperren'})
    check('Anmeldekonto ändern: nur Administratoren (403)', r[0] == 403, r)
    z.click('#vt-users'); z.wait_for_selector('#view-users tr[data-uid]'); z.click(f'#view-users tr[data-uid="{cid}"]'); z.wait_for_selector('#dlg-user[open]')
    check('ohne zentrale Anmeldung: Dialog wie bisher (Passwort der Anwendung, kein Abschnitt „Zentrale Anmeldung“)',
          z.locator('#user-body [name=password]').count() == 1 and z.locator('#ka').count() == 0)
    z.click('#dlg-user [data-close]')
    # ── Ältere Mitarbeiterliste: Ein inzwischen deaktivierter Zugang und entzogene Rechte kommen durch Speichern nicht zurück ──
    alt_ = z.evaluate("id => fetch('../api/?action=users').then(r => r.json()).then(j => j.users.find(u => u.id === id))", cid)
    basis_ = {'id': cid, 'name': 'Clara Pflicht', 'role': 'editor', 'twofaPflicht': True}
    r = api_from_page(z, 'user_save', {**basis_, 'active': False, 'deny': ['angebot.veroeffentlichen'], 'grant': [], 'stand': alt_['stand']})
    check('Mitarbeiter mit aktuellem Stand gespeichert', r[0] == 200 and r[1]['user']['stand'] != alt_['stand'], r)
    r = api_from_page(z, 'user_save', {**basis_, 'active': True, 'email': 'clara@example.org', 'deny': [], 'grant': [], 'stand': alt_['stand']})
    check('… mit dem alten Stand: 409, nichts geändert', r[0] == 409 and nutzer_roh('clara')['active'] is False and nutzer_roh('clara').get('deny') == ['angebot.veroeffentlichen'], (r, nutzer_roh('clara')))
    r = api_from_page(z, 'user_save', {**basis_, 'active': True, 'deny': [], 'grant': []})
    check('… ohne Stand (ältere Oberfläche) wie bisher (GR-006)', r[0] == 200 and nutzer_roh('clara')['active'] is True, r)
    z.reload(); z.wait_for_selector('#screen-editor:not([hidden]) #vt-users'); z.click('#vt-users'); z.wait_for_selector(f'#view-users tr[data-uid="{cid}"]')
    z.click(f'#view-users tr[data-uid="{cid}"]'); z.wait_for_selector('#dlg-user[open]')
    assert api_from_page(z, 'user_save', {**basis_, 'active': False})[0] == 200   # inzwischen im Modul Sicherheit deaktiviert
    z.fill('#user-body [name=email]', 'clara.neu@example.org'); z.click('#user-body [type=submit]')
    z.wait_for_function("document.querySelector('#user-err').textContent.includes('an anderer Stelle geändert')")
    check('Oberfläche: Hinweis, neue Fassung im Fenster, Zugang bleibt deaktiviert', not z.is_checked('#user-body [name=active]') and nutzer_roh('clara')['active'] is False, nutzer_roh('clara'))
    z.fill('#user-body [name=email]', 'clara.neu@example.org'); z.click('#user-body [type=submit]'); z.wait_for_function("!document.querySelector('#dlg-user').open")
    check('… erneut gespeichert: nur die E-Mail ist neu', nutzer_roh('clara')['email'] == 'clara.neu@example.org' and nutzer_roh('clara')['active'] is False, nutzer_roh('clara'))
    # ── Passwort setzen und gleich den nächsten Mitarbeiter öffnen: die Antwort gilt nicht dem Fenster des zweiten (R3D-09, zentrale Anmeldung nachgestellt) ──
    konto_ = {'eingerichtet': True, 'vorhanden': True, 'aktiv': True, 'gesperrt': False, 'email': 'x@example.org', 'verwaltbar': True}
    def status_zentral(r_):
        antwort = r_.fetch(); j = antwort.json(); j['zentral'] = True
        if j.get('user'): j['user']['zentral'] = True
        r_.fulfill(response=antwort, json=j)
    offen_ = []
    z.route('**/api/?action=status*', status_zentral)
    z.route('**/api/?action=anmeldekonto&*', lambda r_: r_.fulfill(json={'ok': True, 'konto': konto_}))
    z.route('**/api/?action=anmeldekonto_aendern', lambda r_: offen_.append(r_))
    z.reload(); z.wait_for_selector('#screen-editor:not([hidden]) #vt-users'); z.click('#vt-users'); z.wait_for_selector(f'#view-users tr[data-uid="{cid}"]')
    zweiter = z.locator(f'#view-users tr[data-uid]:not([data-uid="{cid}"]):not([data-uid="{aid}"])').first
    z.click(f'#view-users tr[data-uid="{cid}"]'); z.click('[data-ka="pw-auf"]'); z.fill('[name="ka_pw"]', 'Probe-Passwort-1234'); z.click('[data-ka="passwort"]')
    until(lambda: offen_ or z.wait_for_timeout(50), 5)
    z.click('#dlg-user [data-close]'); zweiter.click(); z.wait_for_selector('#dlg-user[open] [data-ka="pw-auf"]')
    offen_[0].fulfill(json={'ok': True, 'temporaer': True, 'konto': konto_}); z.wait_for_function("document.querySelector('#toast').textContent.includes('Passwort gesetzt')")
    check('Passwort für einen Mitarbeiter gesetzt, inzwischen ein anderer geöffnet: Hinweis mit Namen, dessen Fenster bleibt unberührt', z.inner_text('#toast').startswith('Clara')
          and z.evaluate("[document.querySelector('#ka-pw').hidden, document.querySelector('[name=ka_pw]').readOnly, document.querySelector('#ka-meldung').textContent]") == [True, False, ''], z.inner_text('#toast'))
    # ── Einmalcode ohne Pflicht: als „freiwillig“ mit Datum gekennzeichnet, mit Bestätigung entfernbar (Befund Inhaber 28.12.2026) ──
    z.click('#dlg-user [data-close]')
    konto_.update({'passwort': True, 'einmalcode': 1, 'einmalcodeSeit': '2026-11-11T09:46:00+00:00', 'zweiFaktorPflicht': False})
    offen_.clear()
    z.click(f'#view-users tr[data-uid="{cid}"]'); z.wait_for_selector('#ka-knoepfe [data-ka="einmalcode"]')
    st_ = z.inner_text('#ka-status')
    check('Einmalcode ohne 2FA-Pflicht: „eingerichtet (seit 11.11.2026) – freiwillig, wird bei jeder Anmeldung abgefragt“, Knopf „Einmalcode entfernen“',
          'Einmalcode eingerichtet (seit 11.11.2026)' in st_ and 'freiwillig' in st_ and 'Einmalcode entfernen' in z.inner_text('#ka-knoepfe'), st_)
    z.locator('#ka').scroll_into_view_if_needed(); z.screenshot(path=os.path.join(SH, 'users_einmalcode_1440.png'))
    z.set_viewport_size({'width': 390, 'height': 844}); z.locator('#ka').scroll_into_view_if_needed(); z.screenshot(path=os.path.join(SH, 'users_einmalcode_390.png'))
    check('… 390 px: kein waagerechtes Scrollen', z.evaluate("document.querySelector('#dlg-user').scrollWidth <= document.querySelector('#dlg-user').clientWidth + 1"))
    z.set_viewport_size({'width': 1440, 'height': 950})
    z.click('[data-ka="einmalcode"]'); z.wait_for_selector('#dlg-confirm[open]')
    check('… Bestätigung nennt Folgen (Passwort und Passkeys bleiben, danach nur Passwort)', 'Passwort und Passkeys bleiben' in z.inner_text('#confirm-body')
          and 'nur mit dem Passwort' in z.inner_text('#confirm-body'), z.inner_text('#confirm-body'))
    z.click('#confirm-body [data-v="0"]'); z.wait_for_function("!document.querySelector('#dlg-confirm').open")
    check('… Abbrechen: nichts geschickt', not offen_)
    z.click('[data-ka="einmalcode"]'); z.click('#dlg-confirm [data-v="1"]')
    until(lambda: offen_ or z.wait_for_timeout(50), 5)
    check('… Bestätigt: Anfrage „einmalcode“ für diesen Mitarbeiter', offen_ and offen_[0].request.post_data_json.get('was') == 'einmalcode'
          and offen_[0].request.post_data_json.get('id') == cid, offen_ and offen_[0].request.post_data)
    offen_[0].fulfill(json={'ok': True, 'entfernt': 1, 'konto': {**konto_, 'einmalcode': 0, 'einmalcodeSeit': None}})
    z.wait_for_selector('#ka-meldung.st-ok')
    for b_, h_ in ((1440, 900), (390, 844)):
        z.set_viewport_size({'width': b_, 'height': h_}); z.locator('#ka-meldung').scroll_into_view_if_needed(); z.screenshot(path=os.path.join(SH, f'users_einmalcode_entfernt_{b_}.png'))
    check('… danach: Meldung „Einmalcode entfernt“, kein Einmalcode und kein Knopf mehr', 'Einmalcode entfernt' in z.inner_text('#ka-meldung')
          and 'Einmalcode' not in z.inner_text('#ka-status') and z.locator('[data-ka="einmalcode"]').count() == 0, z.inner_text('#ka'))
    konto_.update({'einmalcode': 1, 'zweiFaktorPflicht': True})
    z.click('#dlg-user [data-close]'); z.click(f'#view-users tr[data-uid="{cid}"]'); z.wait_for_selector('#ka-knoepfe [data-ka="einmalcode"]')
    check('Einmalcode mit 2FA-Pflicht: nicht als „freiwillig“ gekennzeichnet', 'freiwillig' not in z.inner_text('#ka-status'), z.inner_text('#ka-status'))
    z.click('[data-ka="einmalcode"]'); z.wait_for_selector('#dlg-confirm[open]')
    check('… Bestätigung: Pflicht, bei der nächsten Anmeldung neu einrichten', 'Pflicht' in z.inner_text('#confirm-body'), z.inner_text('#confirm-body'))
    z.click('#confirm-body [data-v="0"]'); z.click('#dlg-user [data-close]')
    z.unroute_all()
    r = api_from_page(z, 'anmeldekonto_aendern', {'id': cid, 'was': 'einmalcode'})
    check('Einmalcode entfernen: bekannte Aktion (hier abgelehnt, weil der Zugang deaktiviert ist – nicht „Unbekannte Aktion“)',
          r[0] == 422 and 'deaktiviert' in r[1].get('error', '') and 'Unbekannte' not in r[1].get('error', ''), r)
    check('no JS errors', not errs, errs)
    br.close()
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
