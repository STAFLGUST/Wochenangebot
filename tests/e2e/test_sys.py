import sys
from versand_hilfe import veroeffentlichen
from umgebung import BASE  # Testserver je Gruppe (parallel)
import os, re, json, time
from playwright.sync_api import sync_playwright, expect
B = BASE
from umgebung import SH, FIX, REPO, WORK, datenordner, storage_sqlite
from testdaten import de, preis, preise, artikel, bestand_kg, excel_preis
results = []
def check(n, c, info=''):
    results.append((n, bool(c))); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(info)) if info else ''))

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 1440, 'height': 950}, accept_downloads=True)
    a = ctx.new_page(); errs = []
    a.on('pageerror', lambda e: errs.append('admin: ' + str(e)))
    a.on('dialog', lambda d: d.accept())
    pub = ctx.new_page(); pub.on('pageerror', lambda e: errs.append('pub: ' + str(e)))

    def pub_price(code):
        pub.goto(B + '/?r=' + str(time.time()) + '#ansicht=tabelle&suche=' + code); pub.wait_for_selector('tr.row, .empty')
        return pub.locator('tr.row td.c-price').first.inner_text().replace('\n', ' ') if pub.locator('tr.row').count() else None
    def wait_saved():
        a.wait_for_function("document.querySelector('#save-state').className.includes('saved') || document.querySelector('#save-state').className.includes('clean')", timeout=8000)
    def row(code):
        return a.locator(f'tr[data-id]:has(input[data-f="code"][value="{code}"])').first

    # ---------- Setup ----------
    a.goto(B + '/admin/'); a.wait_for_selector('#screen-auth:not([hidden])')
    check('setup screen shown', a.locator('#pw2-wrap').is_visible() and 'Ersteinrichtung' in a.inner_text('#auth-intro'))
    a.fill('#au-user', 'admin'); a.fill('#au-name', 'Test Admin')
    a.fill('#pw1', 'kurz'); a.fill('#pw2', 'kurz'); a.click('#auth-submit')
    check('setup: too short rejected', 'mindestens 10' in a.inner_text('#auth-err'))
    a.fill('#pw1', 'Sicheres-Passwort-1'); a.fill('#pw2', 'anders-Passwort-1'); a.click('#auth-submit')
    check('setup: mismatch rejected', 'stimmen nicht' in a.inner_text('#auth-err'))
    a.fill('#pw2', 'Sicheres-Passwort-1'); a.click('#auth-submit')
    a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
    check('editor loaded 276 rows', a.locator('tr[data-id]').count() == 276, a.locator('tr[data-id]').count())
    check('meta KW 43', a.input_value('#m-week') == '43' and a.input_value('#m-year') == '2026' and 'Mo 19.10.' in a.inner_text('#m-info'))
    check('state: no changes', 'Keine Änderungen' in a.inner_text('#save-state'), a.inner_text('#save-state'))
    a.screenshot(path=SH + '/admin-editor.png')

    # ---------- Manual price edit ----------
    inp = row('10601').locator('input[data-f="price"]'); inp.fill('24,1'); inp.press('Tab')
    wait_saved()
    check('price formatted 24,10', row('10601').locator('input[data-f="price"]').input_value() == '24,10')
    check('row marked price change + was', 'is-price' in row('10601').get_attribute('class') and 'bisher' in row('10601').inner_text())
    check('keine Änderungsleiste mehr; Aufstellung am Knopf „Veröffentlichen“', a.locator('#changes').count() == 0 and '1 Preis geändert' in (a.get_attribute('#offen-zahl, #offen-liste', 'title') or ''), a.get_attribute('#offen-zahl, #offen-liste', 'title'))
    check('draft saved state: Zahl der unveröffentlichten Änderungen, Verweis „Zum Versand“', '1 Änderung nicht veröffentlicht' in a.inner_text('#save-state')
          and a.locator('#save-state a.zum-versand').get_attribute('href') == '../module/versand/', a.inner_text('#save-state'))
    check('public unchanged before publish', pub_price('10601').startswith(de(preis('10601'))), pub_price('10601'))
    pv = ctx.new_page(); pv.goto(B + '/?vorschau=1#suche=10601'); pv.wait_for_selector('tr.row')
    check('preview shows draft', pv.locator('tr.row td.c-price').first.inner_text().startswith('24,10') and pv.locator('#preview-banner').is_visible())
    pv.close()
    # Knöpfe „Angebotsseite“ und „Vorschau“: index.html statt „../“ (auf angebot.dashboard-stafl.de leitet „/“ in den Editor um)
    check('Knopf Angebotsseite zeigt auf index.html', a.get_attribute('#btn-site', 'href') == '../index.html', a.get_attribute('#btn-site', 'href'))
    with ctx.expect_page() as neu:
        a.click('#btn-site')
    ps = neu.value; ps.wait_for_selector('tr.row')
    check('Angebotsseite öffnet die öffentliche Seite (veröffentlichter Stand, kein Editor)', ps.url.endswith('/index.html') and ps.locator('#screen-editor').count() == 0
          and ps.locator('#preview-banner').is_hidden(), ps.url)
    ps.close()
    # Vorschau: Fenster im Eingabebereich mit der echten Angebotsseite (Entwurf), kein neuer Tab
    a.click('#btn-preview'); a.wait_for_selector('#dlg-vorschau[open] #pv-stage:not(.laden)', timeout=15000)
    src = a.get_attribute('#pv-frame', 'src') or ''
    fr = a.frame_locator('#pv-frame')
    fr.locator('#list').get_by_text('24,10').first.wait_for(timeout=10000)
    check('Vorschau im Fenster: Angebotsseite mit dem Entwurf, ohne eigenen Hinweis und Rücksprung', '/index.html?vorschau=1&eingebettet=1' in src
          and fr.locator('#preview-banner').is_hidden() and fr.locator('#screen-editor').count() == 0, src)
    check('Vorschau: Fuß nennt unveröffentlichte Änderungen, „Zum Versand“ statt „Veröffentlichen“', 'noch nicht veröffentlicht' in a.inner_text('#pv-stand') and a.locator('#pv-publish').count() == 0
          and a.locator('#pv-versand').is_visible() and a.get_attribute('#pv-versand', 'href') == '../module/versand/', a.inner_text('#pv-stand'))
    check('Vorschau: „Neuer Tab“ öffnet dieselbe Vorschau als eigene Seite', a.get_attribute('#pv-tab', 'href') == '../index.html?vorschau=1')
    a.click('[data-pv-dev="mobil"]')
    w = a.locator('#pv-frame').bounding_box()['width']
    check('Vorschau: Darstellung Handy (390 px breit)', 380 <= w <= 410 and a.get_attribute('[data-pv-dev="mobil"]', 'aria-pressed') == 'true', w)
    a.screenshot(path=SH + '/admin-vorschau.png')
    a.click('[data-pv-dev="desktop"]')
    a.click('#vorschau-body [data-close]'); a.wait_for_selector('#dlg-vorschau', state='hidden')
    try: a.wait_for_function("document.querySelector('#pv-frame').getAttribute('src') === 'about:blank'", timeout=5000)
    except Exception: pass
    check('Vorschau schließen: zurück im Editor, Seite im Fenster entladen', a.locator('#view-edit').is_visible() and a.get_attribute('#pv-frame', 'src') == 'about:blank', a.get_attribute('#pv-frame', 'src'))
    a.reload(); a.wait_for_selector('tr[data-id]')
    check('draft persists after reload', row('10601').locator('input[data-f="price"]').input_value() == '24,10')

    # Enter → next row
    row('10823').locator('input[data-f="price"]').click(); row('10823').locator('input[data-f="price"]').fill('15'); a.keyboard.press('Enter'); a.wait_for_timeout(150)
    check('Enter jumps to next row price', a.evaluate("document.activeElement.closest('tr').querySelector('[data-f=code]').value") == '10701')

    # invalid price
    i2 = row('10701').locator('input[data-f="price"]'); i2.fill('abc'); i2.press('Tab'); a.wait_for_timeout(100)
    check('invalid price marked', 'invalid' in i2.get_attribute('class'))
    a.click('#offen-liste'); a.wait_for_selector('#dlg-publish[open]')
    check('Liste der Änderungen nennt den nicht lesbaren Preis; veröffentlicht wird hier nicht mehr', a.locator('#dlg-publish [data-ia="publish"]').count() == 0 and 'nicht lesbar' in a.inner_text('#dlg-publish'))
    a.click('#dlg-publish [data-close]')
    # „Zum Versand“ hält an, solange ein Preis nicht lesbar ist (im Entwurf steht dort noch der bisherige Preis)
    a.click('#save-state a.zum-versand'); a.wait_for_selector('#toast.show:has-text("nicht lesbar")')
    check('„Zum Versand“ mit nicht lesbarem Preis: Hinweis, die Seite bleibt offen', '/admin/' in a.url and '/module/versand' not in a.url and 'bitte zuerst korrigieren' in a.inner_text('#toast'), (a.url, a.inner_text('#toast')))
    i2.fill('a. Anfr.'); i2.press('Tab'); a.wait_for_timeout(100)
    check('a. Anfr. accepted', 'invalid' not in (i2.get_attribute('class') or ''))

    # add item with auto attributes
    g = a.locator('section.gcard').nth(1)
    gname = g.locator('[data-gf="name"]').input_value()
    # „Artikel in diese Gruppe“ öffnet „Artikel hinzufügen“; „Freie Position“ legt eine Zeile ohne Artikelnummer an
    g.locator('[data-act="add-item"]').click(); a.wait_for_selector('#dlg-ez-pick[open] [data-pick-extra="frei"]')
    check('Gruppe: Fenster „Artikel hinzufügen“ mit fester Zielgruppe', gname in a.inner_text('#ez-pick-body .ezp-head') and gname in a.inner_text('#ezp-anz'))
    a.click('#dlg-ez-pick [data-pick-extra="frei"]'); a.wait_for_selector('#dlg-ez-pick', state='hidden')
    a.wait_for_function("document.activeElement && document.activeElement.dataset.f === 'name'")
    nm = a.locator(':focus'); nm.fill('Färse Hochrippe Testartikel, frisch'); nm.press('Tab')
    newrow = a.locator('tr.is-new').first
    newrow.locator('input[data-f="code"]').fill('19999'); newrow.locator('input[data-f="code"]').press('Tab')
    a.locator('tr:has(input[data-f="code"][value="19999"]) input[data-f="price"]').fill('12,4'); a.locator('tr:has(input[data-f="code"][value="19999"]) input[data-f="price"]').press('Tab')
    nr = row('19999')
    check('new item auto category Rind + frisch', nr.locator('select[data-f="category"]').input_value() == 'Rind' and nr.locator('select[data-f="condition"]').input_value() == 'frisch', gname)
    check('new tag', 'neu' in nr.inner_text().lower())

    # delete via dialog + undo
    row('10202').locator('[data-act="item"]').click(); a.wait_for_selector('#dlg-item[open]')
    a.screenshot(path=SH + '/admin-item.png')
    a.click('#dlg-item [data-ia="del"]'); a.wait_for_timeout(150)
    check('item deleted', row('10202').count() == 0 and 'entfernt' in (a.get_attribute('#offen-zahl, #offen-liste', 'title') or ''))
    a.click('#btn-undo'); a.wait_for_timeout(150)
    check('undo restores item', row('10202').count() == 1)
    # delete for real another one
    row('10207').locator('[data-act="item"]').click(); a.click('#dlg-item [data-ia="del"]'); a.wait_for_timeout(100)

    # alt price via dialog
    row('10601').locator('[data-act="item"]').click(); a.click('#dlg-item [data-ia="alt-add"]'); a.wait_for_timeout(100)
    a.locator('#altlist [data-alt="label"]').last.fill('Großgebinde'); a.locator('#altlist [data-alt="label"]').last.press('Tab')
    a.locator('#altlist [data-alt="price"]').last.fill('23,90'); a.locator('#altlist [data-alt="price"]').last.press('Tab'); a.wait_for_timeout(100)
    a.click('#dlg-item button[type="submit"]')
    check('alt price chip shown', 'Großgebinde: 23,90' in row('10601').inner_text())

    # neue Gruppe (ohne eigenen Knopf): freie Position, im Artikelfenster „+ Neue Gruppe …“, Gruppe benennen
    check('kein Knopf „Gruppe“ in der Werkzeugleiste', a.locator('#btn-add-group').count() == 0)
    a.locator('section.gcard').last.locator('[data-act="add-item"]').click(); a.wait_for_selector('#dlg-ez-pick[open] [data-pick-extra="frei"]')
    a.click('#dlg-ez-pick [data-pick-extra="frei"]'); a.wait_for_selector('#dlg-ez-pick', state='hidden')
    a.wait_for_function("document.activeElement && document.activeElement.dataset.f === 'name'")
    nm = a.locator(':focus'); nm.fill('Aktions-Rumpsteak, frisch'); nm.press('Tab')
    ar = a.locator('tr[data-id]:has(input[data-f=name][value="Aktions-Rumpsteak, frisch"])')
    try: ar.wait_for(timeout=5000)   # nach dem Tabulator wird die Zeile erst gezeichnet, wenn das nächste Feld den Fokus hat
    except Exception: pass
    check('Bezeichnung bleibt wie eingegeben (auch mit „frisch“, Inhaber 05.11.2026)', ar.count() == 1, a.locator('tr.is-new input[data-f=name]').evaluate_all('e => e.map(x => x.value)'))
    ar.locator('[data-act="item"]').click(); a.wait_for_selector('#dlg-item[open]')
    a.select_option('#item-body [name=groupId]', '__neu'); a.wait_for_selector('#dlg-item', state='hidden')
    a.wait_for_function("document.activeElement && document.activeElement.dataset.gf === 'name'")
    f = a.locator(':focus'); f.fill('Wochenaktion'); f.press('Tab')
    ar.locator('input[data-f="price"]').fill('19,90'); ar.locator('input[data-f="price"]').press('Tab')
    wait_saved()
    n_wa = a.evaluate("[...document.querySelectorAll('#groups section.gcard')].filter((g) => g.querySelector('[data-gf=name]').value === 'Wochenaktion').map((g) => g.querySelectorAll('tr[data-id]').length)")
    check('neue Gruppe über den Artikeldialog angelegt und benannt', n_wa == [1], n_wa)

    # search/filter in editor – auf das erwartete Ergebnis warten statt fester Wartezeit (Filter greift verzögert)
    def sichtbar(n):
        try:
            a.wait_for_function("n => document.querySelectorAll('tr[data-id]:not(.hidden-row)').length === n", arg=n, timeout=5000)
        except Exception:
            pass
        return a.locator('tr[data-id]:not(.hidden-row)').count()
    a.fill('#ed-q', 'tomahawk')
    vis = sichtbar(2); check('editor search (2× Tomahawk)', vis == 2, vis)
    a.fill('#ed-q', ''); a.check('#only-changes')
    vis = sichtbar(5); check('only changes filter (3 Preise + 2 neu)', vis == 5, vis)
    a.uncheck('#only-changes'); a.wait_for_timeout(200)

    # publish
    a.click('#offen-liste'); a.wait_for_selector('#dlg-publish[open]')
    t = a.inner_text('#dlg-publish').lower()
    check('publish summary', 'preisänderungen (3)' in t and 'neu (2)' in t and 'entfernt (1)' in t, re.sub(r'\s+', ' ', t)[:400])
    a.screenshot(path=SH + '/admin-publish.png')
    a.click('#dlg-publish [data-close]'); veroeffentlichen(a)
    check('after publish: no changes', 'Keine Änderungen' in a.inner_text('#save-state'), a.inner_text('#save-state'))
    check('public shows new price', pub_price('10601').startswith('24,10'), pub_price('10601'))
    check('public shows alt price', '23,90' in pub_price('10601'), pub_price('10601'))
    check('public shows new item', pub_price('19999') is not None and pub_price('19999').startswith('12,40'))
    check('public shows a. Anfr.', 'auf Anfrage' in pub_price('10701'))
    check('public removed item gone', pub_price('10207') is None)
    pub.goto(B + '/?r=1#suche=rumpsteak'); pub.wait_for_selector('tr.row'); check('public new group', 'Wochenaktion' in pub.inner_text('#list'))

    # nächste Woche (KW 44) im Entwurf vorbereiten – der Excel-Import im Editor ist entfallen (Auftrag des Inhabers 04.11.2026)
    check('kein Excel-Import mehr im Editor', a.locator('#btn-import').count() == 0 and a.locator('#file-input').count() == 0)
    a.fill('#m-week', '44'); a.press('#m-week', 'Tab')
    row('10601').locator('input[data-f="price"]').fill(de(excel_preis('10601'))); row('10601').locator('input[data-f="price"]').press('Tab')
    a.wait_for_function("document.querySelector('#m-week').value === '44'")
    check('Entwurf: KW 44 vorbereitet', a.input_value('#m-week') == '44')
    pub.goto(B + '/?r=2'); pub.wait_for_selector('tr.row'); check('public KW43 still', 'KW 43' in pub.inner_text('#kw-pill'))
    wait_saved()
    veroeffentlichen(a)
    pub.goto(B + '/?r=3'); pub.wait_for_selector('tr.row'); check('public KW44 after publish', 'KW 44' in pub.inner_text('#kw-pill'), pub.inner_text('#kw-pill'))

    # versions
    a.click('#btn-more'); a.click('[data-act="versions"]'); a.wait_for_selector('#dlg-versions [data-ver]')
    n = a.locator('#dlg-versions [data-ver]').count(); check('versions listed', n == 2, n)
    a.locator('#dlg-versions [data-ver]').last.click()
    try: a.wait_for_function("document.querySelector('#m-week') && document.querySelector('#m-week').value === '43'", timeout=10000)
    except Exception: pass
    check('version loaded as draft (KW43 original)', a.input_value('#m-week') == '43' and row('19999').count() == 0)
    a.click('#btn-undo'); a.wait_for_timeout(200); check('undo version load', a.input_value('#m-week') == '44')
    wait_saved()

    # Jahreswechsel: das Jahr geht beim Wechsel der KW über Silvester mit (veröffentlicht ist KW 44/2026)
    kopf = lambda: (a.input_value('#m-week'), a.input_value('#m-year'))
    def kopfdaten(feld, wert): a.fill(feld, wert); a.press(feld, 'Tab')
    kopfdaten('#m-week', '53'); check('KW 53: Jahr bleibt', kopf() == ('53', '2026'), kopf())
    kopfdaten('#m-week', '1'); check('KW 53 → 1: Jahr springt auf 2027, Hinweis nennt die Woche', kopf() == ('1', '2027') and 'Mo 04.01. – So 10.01.2027' in a.inner_text('#m-info'), (kopf(), a.inner_text('#m-info')))
    kopfdaten('#m-week', '53'); check('KW 1 → 53: Jahr springt zurück auf 2026', kopf() == ('53', '2026'), kopf())
    kopfdaten('#m-year', '2027'); kopfdaten('#m-week', '1'); check('Jahr zuerst von Hand gesetzt: springt nicht noch einmal', kopf() == ('1', '2027'), kopf())
    kopfdaten('#m-week', '52'); kopfdaten('#m-week', '2'); check('KW 52 → 2 (Woche 1 ausgelassen): Jahr springt mit', kopf() == ('2', '2027'), kopf())
    a.click('#btn-undo'); a.wait_for_function("document.querySelector('#m-week').value === '52'")
    check('„Rückgängig“ nimmt KW und Jahr zusammen zurück', kopf() == ('52', '2026'), kopf())
    wait_saved()

    # discard draft
    row('10601').locator('input[data-f="price"]').fill('99'); row('10601').locator('input[data-f="price"]').press('Tab'); wait_saved()
    a.click('#btn-more'); a.click('[data-act="discard"]'); a.click('#dlg-confirm [data-v="1"]')
    # auf den neu gezeichneten Entwurf warten statt fest 300 ms (unter Last war der Preis sonst noch nicht zurückgesetzt)
    a.wait_for_function("([c, p]) => { const i = [...document.querySelectorAll('tr[data-id]')].find((r) => (r.querySelector('input[data-f=code]') || {}).value === c); "
                        "return i && i.querySelector('input[data-f=price]').value === p; }", arg=['10601', de(excel_preis('10601'))], timeout=10000)
    check('discard draft resets (published KW 44 price)', row('10601').locator('input[data-f="price"]').input_value() == de(excel_preis('10601')) and 'Keine Änderungen' in a.inner_text('#save-state'), (row('10601').locator('input[data-f="price"]').input_value(), a.inner_text('#save-state')))

    # security: other context without session
    other = br.new_context(); op = other.new_page()
    r = op.request.post(B + '/api/?action=save_draft', data=json.dumps({'model': {}}), headers={'Content-Type': 'application/json'})
    check('API save without login → 401', r.status == 401, r.status)
    r = op.request.post(B + '/api/?action=publish', data=json.dumps({'model': {}}), headers={'Content-Type': 'application/json'})
    check('API publish without login → 401', r.status == 401)
    r = op.request.get(B + '/data/angebot.php'); check('data file not readable', r.status == 404 and 'items' not in r.text(), r.status)
    r = op.request.get(B + '/data/nutzer.php'); check('user hashes not readable', 'hash' not in r.text() and r.status == 404, r.status)
    # nur eine vorhandene Datei sagt etwas aus: Protokoll-Monatsdatei nach UTC-Monat (protokoll.php)
    monat = 'protokoll/' + time.strftime('%Y-%m', time.gmtime())
    # (/data/ sperrt im Betrieb die .htaccess; der PHP-Testserver kennt sie nicht und prüft nur die Sperrzeile der Datei)
    if storage_sqlite() or datenordner(monat) != os.environ['UDATA']:
        print('INFO log not readable: entfällt im SQLite-Speicher bzw. bei getrennten Daten (keine Protokolldatei unter /data/)')
    else:
        f = os.path.join(os.environ['UDATA'], monat + '.php')
        eintraege = open(f, encoding='utf-8').read().split('\n', 1)[1] if os.path.isfile(f) else ''
        r = op.request.get(B + '/data/' + monat + '.php'); check('log exists and is not readable', eintraege.startswith('[{') and r.status == 404 and eintraege[:40] not in r.text(), r.status)
    r = op.request.get(B + '/api/?action=offer&draft=1'); check('draft preview needs login', r.status == 401)
    other.close()

    # CSRF: logged-in cookie but no token
    r = a.request.post(B + '/api/?action=save_draft', data=json.dumps({'model': {}}), headers={'Content-Type': 'application/json'})
    check('CSRF token required', r.status == 403, r.status)

    # change password, logout, login
    a.click('#btn-more'); a.click('[data-act="password"]')
    a.fill('#pw-form [name=current]', 'Sicheres-Passwort-1'); a.fill('#pw-form [name=password]', 'Neues-Passwort-22'); a.fill('#pw-form [name=password2]', 'Neues-Passwort-22')
    a.click('#pw-form button[type=submit]')
    try: a.wait_for_function("document.querySelector('#toast').textContent.includes('Passwort geändert')", timeout=10000)
    except Exception: pass
    check('password changed', 'Passwort geändert' in a.inner_text('#toast'))
    a.click('#btn-more'); a.click('[data-act="logout"]'); a.wait_for_selector('#screen-auth:not([hidden])')
    a.fill('#au-user', 'admin'); a.fill('#pw1', 'Sicheres-Passwort-1'); a.click('#auth-submit'); a.wait_for_function("document.querySelector('#auth-err').textContent.length > 0")
    check('old password rejected', 'nicht korrekt' in a.inner_text('#auth-err'))
    a.fill('#pw1', 'Neues-Passwort-22'); a.click('#auth-submit'); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
    check('login with new password', True)

    # mobile admin
    m = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, device_scale_factor=2); mp = m.new_page()
    mp.goto(B + '/admin/'); mp.wait_for_selector('#screen-auth:not([hidden])'); mp.fill('#au-user', 'admin'); mp.fill('#pw1', 'Neues-Passwort-22'); mp.click('#auth-submit'); mp.wait_for_selector('tr[data-id]')
    mp.screenshot(path=SH + '/admin-mobile.png'); sw = mp.evaluate('document.documentElement.scrollWidth'); check('admin mobile no h-scroll', sw <= 390, sw)
    m.close()

    check('no JS errors', not errs, errs)
    br.close()
print(f"\n{sum(1 for r in results if r[1])}/{len(results)} passed")
sys.exit(0 if all(r[1] for r in results) else 1)
