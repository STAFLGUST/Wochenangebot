import sys
from umgebung import BASE  # Testserver je Gruppe (parallel)
import json, os, re, datetime
from decimal import Decimal, ROUND_HALF_UP
from playwright.sync_api import sync_playwright
B = BASE
from umgebung import SH, FIX, REPO, WORK, XL44
from testdaten import de, preis, preise, artikel, bestand_kg
from kunden_hilfe import Client
from umgebung import storage_raw
SC = FIX + '/bestand'
XLS = SC + '/bestand.xls'
CSV = SC + '/bestand.csv'   # CSV-Ausgabe der Bestandsliste (synthetisch, Windows-1252)
res = []
def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))

master = [a for a in json.load(open(SC + '/master_stock.json')) if a[2] and a[2] > 0]
today = datetime.date.today()
lim = (today + datetime.timedelta(days=14)).isoformat()
exp_mhd = [a for a in master if a[3] and a[3] <= lim]
# Summen exakt (Dezimal) und kaufmännisch gerundet wie die Anzeige – Gleitkomma-Summen kippen sonst bei ,xx5 je nach Datum
dsum = lambda xs: sum((Decimal(str(x)) for x in xs), Decimal(0))
exp_total = dsum(a[2] for a in master)
N_ART = len(master)
fmt = lambda v: f'{Decimal(str(v)).quantize(Decimal("0.01"), ROUND_HALF_UP):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
past = [a for a in master if a[3] and a[3] < today.isoformat()]

def login(pg, user, pw):
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit'); pg.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 1440, 'height': 950}, accept_downloads=True)
    a = ctx.new_page(); errs = []
    a.on('pageerror', lambda e: errs.append(str(e))); a.on('dialog', lambda d: d.accept())
    login(a, 'admin', 'Sicheres-Passwort-1')
    a.click('#vt-stock'); a.wait_for_selector('#view-stock .ed-empty')
    check('empty state before import', 'Noch kein Bestand' in a.inner_text('#view-stock'))
    with a.expect_file_chooser() as fc: a.click('#view-stock [data-st=import]')
    fc.value.set_files(XLS)
    a.wait_for_selector('#dlg-stock-import [data-si=apply]', timeout=20000)
    t = a.inner_text('#dlg-stock-import')
    check('import preview: all articles, date', f'ARTIKEL MIT BESTAND {N_ART} ' in re.sub(r'\s+', ' ', t).upper() and a.input_value('#si-date') == '2026-10-16', re.sub(r'\s+', ' ', t)[:300])
    check('preview mentions erfasst not counted', 'erfasst' in t and 'Etiketten' in t)
    a.screenshot(path=SH + '/stock-import.png')
    a.click('#dlg-stock-import [data-si=apply]'); a.wait_for_selector('.stab', timeout=10000)
    rows = a.locator('.stab tr.srow').count(); check('all rows', rows >= N_ART, rows)
    heads = a.locator('.stab tr.wg-h').all_inner_texts()
    check('groups in range order, first Rind frisch, last Weitere', heads[0] == 'Rindfleisch, frisch' and 'Weitere Artikel' in heads and 'Rindfleisch, gefroren' in heads, heads)
    check('subtotal per group + gaps', a.locator('.stab tr.wg-sum').count() == len(heads) and a.locator('.stab tr.wg-gap').count() == len(heads) - 1)
    tot = a.inner_text('.stab tfoot .s-kg'); check('grand total kg', tot == fmt(exp_total) + ' kg', (tot, fmt(exp_total)))
    # Summenzeile über der Tabelle: eingelagert = Summe aller Artikel (ohne Warengruppen-Summen), € = EK × Menge der Partien
    ganz = lambda v: f'{v.quantize(Decimal(1), ROUND_HALF_UP):,}'.replace(',', '.')   # noqa: E731
    alle_lots = [p for x in a.evaluate("fetch('../api/?action=stock').then(r => r.json()).then(j => j.stock.articles)") for p in x['lots']]
    ek_wert = sum((Decimal(str(p['ek'])) * Decimal(str(p['kg'])) for p in alle_lots if (p.get('ek') or 0) > 0 and p['kg'] > 0), Decimal(0))
    ein = a.eval_on_selector('#st-summe [data-summe=eingelagert]', "e => [e.querySelector('.st-s-kg').textContent, e.querySelector('.st-s-eur').textContent]")
    check('Summenzeile (alle Artikel): eingelagert kg und Einkaufswert der Partien', ein == [ganz(exp_total) + ' kg', ganz(ek_wert) + ' €'] and ek_wert > 0, (ein, ganz(exp_total), ganz(ek_wert)))
    check('headers', 'Eingelagerter' in a.locator('.stab thead').inner_text() and 'Erwartete Zugänge' in ' '.join(a.locator('.stab thead').inner_text().split()))
    # Sortierung im ersten Block: markierte zuerst, früheste oben
    first = a.locator('.stab tbody.wg').first
    cls = first.locator('tr.srow td.s-mhd').evaluate_all("els => els.map(e => [e.className.includes('mhd-'), e.textContent])")
    flags = [c[0] for c in cls]
    marked = [c[1] for c in cls if c[0]]
    iso = lambda s: s[6:10] + s[3:5] + s[0:2]   # TT.MM.JJJJ wie überall
    check('marked MHD first, earliest first', flags == sorted(flags, reverse=True) and [iso(x) for x in marked] == sorted(iso(x) for x in marked), cls[:8])
    # Preis aus Angebot
    r = a.locator('.stab tr.srow:has(td.s-code:text-is("10601"))')
    check('price uses calendar week, not draft', 'Aktuell' in r.locator('.s-vk').get_attribute('data-l'))
    check('qty two decimals + kg', re.match(r'^[\d.]+,\d\d kg$', r.locator('.s-kg').inner_text()) is not None)
    a.screenshot(path=SH + '/stock.png')
    # Kopf der Bestandskarte: „· n Tage alt“ steht in der Zeile des Datums, nicht allein in einer eigenen Zeile (Liste vom 16.10.)
    kopf = a.evaluate("""(() => { const s = document.querySelector('#view-stock .st-info strong').getBoundingClientRect(), g = document.querySelector('#view-stock .st-info .st-age');
      return g ? [Math.round(s.top), Math.round(g.getBoundingClientRect().top), g.textContent] : null; })()""")
    check('stock card: age next to the date (same line)', kopf and abs(kopf[0] - kopf[1]) <= 2 and 'Tage alt' in kopf[2], kopf)
    # Sortierung per Spaltenkopf
    def unmarked_codes():
        return first.locator('tr.srow').evaluate_all("rs => rs.filter(r => !r.querySelector('td.s-mhd').className.includes('mhd-')).map(r => +r.querySelector('td.s-code').textContent)")
    def marked_first():
        f = first.locator('tr.srow td.s-mhd').evaluate_all("els => els.map(e => e.className.includes('mhd-'))")
        return f == sorted(f, reverse=True)
    a.click('.stab th [data-ssort=code]'); a.wait_for_timeout(200); first = a.locator('.stab tbody.wg').first
    u = unmarked_codes(); check('sort Art. Nr ascending', u == sorted(u) and a.get_attribute('.stab th.s-code', 'aria-sort') == 'ascending' and marked_first())
    a.click('.stab th [data-ssort=code]'); a.wait_for_timeout(200); first = a.locator('.stab tbody.wg').first
    u = unmarked_codes(); check('sort Art. Nr descending (MHD-marked stay on top)', u == sorted(u, reverse=True) and marked_first(), u[:6])
    a.click('.stab th [data-ssort=kg]'); a.wait_for_timeout(200); first = a.locator('.stab tbody.wg').first
    kgs = first.locator('tr.srow').evaluate_all("rs => rs.filter(r => !r.querySelector('td.s-mhd').className.includes('mhd-') && !r.querySelector('td.s-kg').textContent.includes('kein')).map(r => parseFloat(r.querySelector('td.s-kg').textContent.replace(/\\./g,'').replace(',','.')))")
    check('sort Kg verfüg. (largest first)', kgs == sorted(kgs, reverse=True), kgs[:5])
    a.click('.stab th [data-ssort=kg]'); a.click('.stab th [data-ssort=kg]'); a.wait_for_timeout(200)
    check('third click resets sorting', a.locator('.stab th[aria-sort=ascending], .stab th[aria-sort=descending]').count() == 0)
    first = a.locator('.stab tbody.wg').first
    # Suche exakt
    a.fill('#st-q', 'Roastbeef'); a.wait_for_timeout(300)
    names = a.locator('.stab tr.srow td.s-name').all_inner_texts()
    check('search Roastbeef: only matching names', names and all('roastbeef' in n.lower() for n in names), names)
    a.fill('#st-q', '10601'); a.wait_for_timeout(300)
    check('search by number', a.locator('.stab tr.srow').count() == 1)
    # MHD-Sonderabfrage
    a.fill('#st-q', 'mhd'); a.wait_for_timeout(300)
    n = a.locator('.stab tr.srow').count()
    check('MHD query count', n == len(exp_mhd), (n, len(exp_mhd)))
    check('MHD query flat (no group rows)', a.locator('.stab tr.wg-h').count() == 0 and a.locator('.stab tr.wg-sum').count() == 0 and a.locator('.stab.flat').count() == 1)
    dates = [iso(x) for x in a.locator('.stab tr.srow td.s-mhd').all_inner_texts()]
    check('MHD query sorted ascending', dates == sorted(dates))
    tot = (a.inner_text('.stab tfoot .s-kg'), a.inner_text('.stab tfoot .s-mkg'))
    check('MHD query totals', tot == (fmt(dsum(x[2] for x in exp_mhd)) + ' kg', fmt(dsum(x[4] for x in exp_mhd)) + ' kg'), tot)
    if past:
        check('past MHD: skull + anthracite', a.locator('.stab td.s-mkg.mhd-past .mhd-skull').count() == len(past))
    else:
        check('no past MHD in data (skull n/a)', True)
    check('no pulsing animation', a.evaluate("[...document.querySelectorAll('.stab td')].every(td => getComputedStyle(td).animationName === 'none')"))
    a.screenshot(path=SH + '/stock-mhd.png')
    with a.expect_download() as dl: a.click('[data-st=csv]')
    csv = open(dl.value.path(), encoding='utf-8-sig').read().splitlines()
    check('CSV of MHD selection', len(csv) == len(exp_mhd) + 1 and csv[0].startswith('Art.-Nr.;Bezeichnung;Aktuell KW'), len(csv))
    with ctx.expect_page() as pp: a.click('[data-st=print]')
    pr = pp.value; pr.wait_for_load_state()
    check('print view', 'Bestand vom 16.10.2026' in pr.inner_text('h1') and pr.locator('tr.z').count() == len(exp_mhd))
    pr.close()
    a.fill('#st-q', ''); a.wait_for_timeout(200)
    # Detail
    a.locator('.stab tr.srow:has(td.s-code:text-is("10022"))').click(); a.wait_for_selector('#dlg-stock-item[open]')
    check('detail: 3 lots for 10022', a.locator('#dlg-stock-item .lottab tbody tr').count() == 3, a.locator('#dlg-stock-item .lottab tbody tr').count())
    # Summe der Partien und EK-Preis (Administrator hat das Recht „bestand.einkaufspreise“)
    lots = a.evaluate("fetch('../api/?action=stock').then(r => r.json()).then(j => j.stock.articles.find(x => x.code === '10022').lots)")
    check('EK-Preis je Partie aus der Bestandsliste übernommen', len(lots) == 3 and all(isinstance(l.get('ek'), (int, float)) and l['ek'] > 0 for l in lots), lots[:2])
    foot = a.locator('#dlg-stock-item .lottab tfoot td').all_inner_texts()
    kg_sum = fmt(dsum(l['kg'] for l in lots)) + ' kg'
    gew = sum(Decimal(str(l['ek'])) * Decimal(str(l['kg'])) for l in lots) / dsum(l['kg'] for l in lots)
    check('Summenzeile: Kolli, Kg netto, Ø EK gewichtet', len(foot) == 6 and foot[0] == 'Summe' and foot[3] == str(int(sum(l['kolli'] for l in lots))) and foot[4] == kg_sum
          and foot[5] == 'Ø ' + fmt(gew) + ' €/kg', (foot, kg_sum, fmt(gew)))
    ek1 = a.locator('#dlg-stock-item .lottab tbody tr').first.locator('td.lot-ek').inner_text()
    check('EK-Preis in der Partiezeile', ek1 == fmt(lots[0]['ek']) + ' €/kg' and a.locator('#dlg-stock-item .lottab th:text-is("EK-Preis")').count() == 1, ek1)
    # Erwartete Zugänge: dieselbe Tabelle wie die Partien (Spalte ETA statt Ankunft), Kolli und EK aus der Zeile „erfasst“
    kz = a.locator('#dlg-stock-item .zutab thead th').all_inner_texts(); kp = a.locator('#dlg-stock-item .lottab thead th').all_inner_texts()
    zz = a.locator('#dlg-stock-item .zutab tbody tr').first.locator('td').all_inner_texts()
    check('Zugänge: gleiche Spalten wie die Partien, ETA statt Ankunft', [x.upper() for x in kz] == [('ETA' if x.upper() == 'ANKUNFT' else x.upper()) for x in kp], (kz, kp))
    check('Zugang 10022: Partie, ETA, MHD „—“, Kolli 8, 150,00 kg, EK 12,50 €/kg', a.locator('#dlg-stock-item .zutab tbody tr').count() == 1
          and zz[-5:] == ['20.10.2026', '—', '8', '150,00 kg', '12,50 €/kg'], zz)
    zf = a.locator('#dlg-stock-item .zutab tfoot td').all_inner_texts()
    check('Zugänge: Summenzeile wie bei den Partien', len(zf) == len(kz) and 'Summe' in zf and '150,00 kg' in zf and 'Ø 12,50 €/kg' in zf, zf)
    titel = a.locator('#dlg-stock-item h3.d-h > span:first-child')
    check('Abschnittstitel deutlich: fett, Textfarbe, ≥ 13 px', titel.count() == 3 and titel.evaluate_all(
          "els => els.every(e => +getComputedStyle(e).fontWeight >= 700 && parseFloat(getComputedStyle(e).fontSize) >= 13 && getComputedStyle(e).color === getComputedStyle(document.body).color)"),
          titel.all_inner_texts())
    a.screenshot(path=SH + '/stock-detail.png')
    a.set_viewport_size({'width': 390, 'height': 844})
    a.wait_for_function("getComputedStyle(document.querySelector('#dlg-stock-item .lottab th.lot-ank')).display === 'none'")
    a.screenshot(path=SH + '/stock-detail-mobil.png')
    passt = a.evaluate("(() => { const w = document.querySelector('#dlg-stock-item .lot-scroll'); const d = document.querySelector('#dlg-stock-item'); return [w.scrollWidth <= w.clientWidth + 1, d.scrollWidth <= d.clientWidth + 1]; })()")
    check('Handy: Partien mit EK passen in den Dialog (Ankunft ausgeblendet)', a.evaluate('document.documentElement.scrollWidth') <= 390 and all(passt), passt)
    a.set_viewport_size({'width': 1440, 'height': 950})
    a.keyboard.press('Escape')
    # Artikel-Dialog im Angebot
    a.click('#vt-edit'); a.locator('tr[data-id]:has(input[data-f="code"][value="10601"]) [data-act="item"]').first.click()
    a.wait_for_function("document.querySelector('#item-stock') && /verfügbar|Kein/.test(document.querySelector('#item-stock').textContent)", timeout=8000)
    check('item dialog shows stock', 'verfügbar' in a.inner_text('#item-stock'), a.inner_text('#item-stock'))
    a.keyboard.press('Escape')
    # Öffentlich: keine Mengen/MHD
    o = ctx.request.get(B + '/api/?action=offer').text()
    check('public offer has no stock data', '"mhd"' not in o and '"kg"' not in o and 'lots' not in o)
    other = br.new_context()
    check('stock API needs login', other.request.get(B + '/api/?action=stock').status == 401)
    check('stock file not readable', other.request.get(B + '/data/bestand.php').status == 404)
    pub = other.new_page(); pub.goto(B + '/#suche=Roastbeef'); pub.wait_for_selector('tr.row, .empty')
    pn = pub.locator('tr.row td.c-name').all_inner_texts()
    check('public search Roastbeef: no Rippen/Tomahawk', pn and not any(('Rippen' in x or 'Tomahawk' in x) for x in pn), [x.split('\n')[0] for x in pn][:12])
    check('public page shows no MHD/kg', 'MHD' not in pub.inner_text('body') and 'verfüg' not in pub.inner_text('body'))
    other.close()
    # Protokoll
    a.click('#vt-log'); a.wait_for_selector('.ltab')
    check('log: stock import', 'Bestand übernommen' in a.inner_text('#log-list') and f'{N_ART} Artikel' in a.inner_text('#log-list'))
    # Nur ansehen
    a.click('#vt-users'); a.wait_for_selector('.utab'); a.click('#user-add'); a.wait_for_selector('#dlg-user[open]')
    a.fill('#user-body [name=vorname]', 'Lea'); a.fill('#user-body [name=nachname]', 'Leser'); a.fill('#user-body [name=username]', 'lea'); a.locator('#user-body [name=rollen]').evaluate_all("(els, v) => els.forEach((e) => { if (e.checked !== (e.value === v)) e.click(); })", 'viewer')
    a.fill('#user-body [name=password]', 'Leserin-Zugang-2'); a.uncheck('#user-body [name=mustChange]'); a.click('#user-body [type=submit]')
    a.wait_for_selector('#user-body .us-fertig'); a.click('#user-body .dlg-foot [data-close]'); a.wait_for_function("!document.querySelector('#dlg-user').open")
    v = br.new_context(viewport={'width': 1440, 'height': 950}).new_page(); v.on('pageerror', lambda e: errs.append('v: ' + str(e)))
    login(v, 'lea', 'Leserin-Zugang-2'); v.click('#vt-stock'); v.wait_for_selector('.stab')
    check('viewer sees stock, no import', v.locator('.stab tr.srow').count() >= N_ART and v.locator('[data-st=import]').count() == 0)
    vst = v.evaluate("fetch('../api/?action=stock').then(r => r.text())")
    check('Leser: keine Einkaufspreise in der Antwort', '"ek"' not in vst and '"lots"' in vst)
    v.locator('.stab tr.srow:has(td.s-code:text-is("10022"))').click(); v.wait_for_selector('#dlg-stock-item[open]')
    check('Leser: Partien mit Summe, ohne EK-Spalte', v.locator('#dlg-stock-item .lottab tfoot td').count() == 5 and v.locator('#dlg-stock-item .lottab th:text-is("EK-Preis")').count() == 0)
    check('Leser: erwartete Zugänge ohne EK-Spalte', v.locator('#dlg-stock-item .zutab tfoot td').count() == 5 and v.locator('#dlg-stock-item .zutab th:text-is("EK-Preis")').count() == 0)
    v.keyboard.press('Escape')
    rr = v.evaluate("""async () => { const s = await (await fetch('../api/?action=status')).json();
      const r = await fetch('../api/?action=stock_import', {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':s.csrf}, body: JSON.stringify({date:'2026-10-16', articles:[{code:'1',name:'x',kg:1,lots:[]}]})}); return r.status; }""")
    check('viewer cannot import stock (403)', rr == 403, rr)
    # ---------- Bezeichnung aus den Artikelstammdaten, VK-Gruppen, Spaltenfilter ----------
    A = Client('198.51.100.40'); A.call('login', {'username': 'admin', 'password': 'Sicheres-Passwort-1'})
    check('VK-Gruppen gespeichert', A.call('vkgruppen_save', {'rev': A.call('vkgruppen')[1]['rev'], 'groups': [{'nr': '1100', 'name': 'Rind frisch (Test)'}, {'nr': '1200', 'name': 'Färse (Test)'}]})[0] == 200)
    stamm = {'10000': ('Oberschale aus Stammdaten', '1100'), '10001': ('Oberschale JB aus Stammdaten', '1100'), '10002': ('Oberschale Färse aus Stammdaten', '1200')}
    roh = {x[0]: x for x in master}
    # Merkmale (Fleischart · Herkunft · Zustand, Entscheidung Inhaber 30.10.2026): ein Artikel nur mit Merkmalen (Name wie in
    # der Bestandsliste, „Dry Aged“ steht nicht im Namen) und einer ganz ohne Merkmale (Sonstiges, unbekannt, ohne Herkunft)
    im_bestand = {x['code'] for x in A.call('stock')[1]['stock']['articles']}
    frei = [c for c, x in roh.items() if c in im_bestand and c not in stamm and not any(w in x[1].lower() for w in ('oberschale', 'dry', 'schwein', 'aus stammdaten'))]
    c_dry, c_ohne = frei[0], frei[1]
    extra = [{'code': c_dry, 'name': ' '.join(roh[c_dry][1].split()), 'category': 'Schwein', 'origin': 'DE', 'condition': 'dry-aged'},
             {'code': c_ohne, 'name': ' '.join(roh[c_ohne][1].split()), 'category': 'Sonstiges', 'condition': 'unbekannt'}]
    st_, r_ = A.call('master_save', {'rev': A.call('master')[1]['master']['rev'], 'articles': [{'code': c, 'name': n, 'category': 'Rind', 'origin': 'AR', 'condition': 'frisch', 'vkGruppe': g} for c, (n, g) in stamm.items()] + extra})
    check('Artikelstammdaten gespeichert', st_ == 200, r_)
    sj = A.call('stock')[1]['stock']
    s1 = next(x for x in sj['articles'] if x['code'] == '10000')
    sx = lambda c: next(x for x in sj['articles'] if x['code'] == c)   # noqa: E731
    check('API: Merkmale aus den Stammdaten (Fleischart · Herkunft · Zustand, Sonstiges/unbekannt/leer weggelassen)', s1.get('merkmale') == 'Rind · AR · frisch'
          and sx(c_dry).get('merkmale') == 'Schwein · DE · Dry Aged' and 'nameImport' not in sx(c_dry) and 'merkmale' not in sx(c_ohne),
          [s1.get('merkmale'), sx(c_dry).get('merkmale'), sx(c_ohne).get('merkmale')])
    soll = {**{c: 'Rind · AR · frisch' for c in stamm}, c_dry: 'Schwein · DE · Dry Aged'}
    check('API: ohne Stammdatensatz keine Merkmale; Zugänge tragen dieselben Merkmale wie der Artikel', all(x.get('merkmale') == soll.get(x['code']) for x in sj['articles'] + sj['incoming']),
          [(x['code'], x.get('merkmale')) for x in sj['articles'] + sj['incoming'] if x.get('merkmale') != soll.get(x['code'])][:5])
    check('gespeicherter Bestand ohne Merkmale (nur beim Lesen ergänzt)', 'merkmale' not in storage_raw('bestand'))
    check('API: Bezeichnung und VK-Gruppe aus den Stammdaten, Name der Bestandsliste als nameImport', s1['name'] == 'Oberschale aus Stammdaten' and s1['nameImport'] == roh['10000'][1]
          and s1['vk'] == '1100' and sj['vkgruppen'] == {'1100': 'Rind frisch (Test)', '1200': 'Färse (Test)'}, {k: s1.get(k) for k in ('name', 'nameImport', 'vk')})
    check('API: ohne Stammdatensatz bleibt der Name der Bestandsliste', all(x['name'] == ' '.join(roh[x['code']][1].split()) and 'nameImport' not in x and 'vk' not in x for x in sj['articles'] if x['code'] in roh and x['code'] not in stamm))
    check('gespeicherter Bestand unverändert (Name der Bestandsliste)', roh['10000'][1] in storage_raw('bestand') and 'aus Stammdaten' not in storage_raw('bestand'))
    a.click('#vt-edit'); a.wait_for_selector('tr[data-id]'); a.click('#vt-stock'); a.wait_for_selector('.stab tr.srow')
    zeile = lambda c: a.locator(f'.stab tr.srow:has(td.s-code:text-is("{c}"))')   # noqa: E731
    name_txt = lambda c: zeile(c).locator('td.s-name').evaluate('td => td.firstChild.textContent')   # noqa: E731
    check('Liste: Bezeichnung aus den Stammdaten, Name der Bestandsliste im Hinweis', name_txt('10000') == 'Oberschale aus Stammdaten'
          and roh['10000'][1] in zeile('10000').locator('td.s-name').get_attribute('title'))
    unter = zeile('10000').locator('.s-merk').evaluate("e => { const r = document.createRange(); r.selectNodeContents(e.parentElement.firstChild); return e.getBoundingClientRect().top >= r.getBoundingClientRect().bottom - 1; }")
    check('Liste: Merkmale als zweite Zeile unter der Bezeichnung (auch im Hinweis), ohne Merkmale keine Zeile', zeile('10000').locator('.s-merk').inner_text() == 'Rind · AR · frisch' and unter
          and 'Rind · AR · frisch' in zeile('10000').locator('td.s-name').get_attribute('title') and zeile(c_dry).locator('.s-merk').inner_text() == 'Schwein · DE · Dry Aged'
          and zeile(c_ohne).locator('.s-merk').count() == 0, unter)
    a.fill('#st-q', 'dry aged'); a.wait_for_function(f"[...document.querySelectorAll('.stab tr.srow td.s-code')].some((t) => t.textContent === '{c_dry}')")
    check('Suche findet auch die Merkmale („dry aged“ steht nur in den Stammdaten)', name_txt(c_dry) == ' '.join(roh[c_dry][1].split()))
    a.fill('#st-q', '10000'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 1")
    zeile('10000').locator('td.s-name').click(); a.wait_for_selector('#dlg-stock-item[open] h2')
    check('Artikeldetail: Merkmale unter dem Titel', a.inner_text('#dlg-stock-item h2') == 'Oberschale aus Stammdaten' and a.inner_text('#dlg-stock-item .s-merk-d') == 'Rind · AR · frisch')
    a.keyboard.press('Escape'); a.wait_for_function("!document.querySelector('#dlg-stock-item').open")
    with a.expect_download() as dl: a.click('[data-st=csv]')
    zeilen_csv = open(dl.value.path(), encoding='utf-8-sig').read().splitlines()
    check('CSV: Bezeichnung mit Merkmalen („Name · Fleischart · Herkunft · Zustand“)', len(zeilen_csv) == 2 and zeilen_csv[1].split(';')[1].strip('"') == 'Oberschale aus Stammdaten · Rind · AR · frisch', zeilen_csv[1:])
    a.fill('#st-q', 'aus Stammdaten'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 3")
    a.screenshot(path=SH + '/stock-merkmale.png')
    a.emulate_media(color_scheme='dark'); a.screenshot(path=SH + '/stock-merkmale-dunkel.png'); a.emulate_media(color_scheme='light')
    a.fill('#st-q', roh['10002'][1]); a.wait_for_function("[...document.querySelectorAll('.stab tr.srow td.s-code')].some((t) => t.textContent === '10002')")
    check('Suche findet auch den Namen der Bestandsliste', name_txt('10002') == 'Oberschale Färse aus Stammdaten')
    a.fill('#st-q', ''); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length >= %d" % N_ART)
    gesamt = a.locator('.stab tr.srow').count()
    check('jede Überschrift mit Trichter (10 Spalten)', a.locator('.stab thead [data-sfilter]').count() == 10)
    # Text: Bezeichnung enthält
    a.click('.stab th [data-sfilter=name]'); a.wait_for_selector('#st-pop:not([hidden]) input[data-ff=q]')
    a.fill('#st-pop input[data-ff=q]', 'oberschale'); a.wait_for_function("document.querySelector('.stab th.s-name .st-fbtn.on')")
    namen = a.locator('.stab tr.srow td.s-name').all_inner_texts()
    check('Filter Bezeichnung: nur passende Zeilen, Trichter hervorgehoben, Leiste mit Filter', namen and all('oberschale' in n.lower() for n in namen) and len(namen) < gesamt
          and 'Art. Bezeichnung enthält „oberschale“' in a.inner_text('.st-fleiste'), len(namen))
    a.click('#st-pop [data-pop=zu]'); a.wait_for_selector('#st-pop', state='hidden')
    # Zahlenbereich: Eingelagerter Bestand ab 300 kg, Summe = gezeigte Zeilen
    a.click('.stab th [data-sfilter=kg]'); a.fill('#st-pop input[data-ff=min]', '300')
    erwart = [x for x in master if 'oberschale' in x[1].lower() and x[2] >= 300 and x[0] not in stamm] + [x for x in master if x[0] in stamm and 'oberschale' in stamm[x[0]][0].lower() and x[2] >= 300]
    a.wait_for_function(f"document.querySelectorAll('.stab tr.srow').length === {len(erwart)}")
    check('Filter Zahlenbereich (UND mit Bezeichnung), Gesamtsumme der gefilterten Zeilen', a.inner_text('.stab tfoot .s-kg') == fmt(dsum(x[2] for x in erwart)) + ' kg', (a.inner_text('.stab tfoot .s-kg'), len(erwart)))
    a.keyboard.press('Escape'); a.wait_for_selector('#st-pop', state='hidden')
    # Sortieren aus dem Fenster
    a.click('.stab th [data-sfilter=totalKg]'); a.click('#st-pop [data-pop=ab]'); a.wait_for_function("document.querySelector('.stab th.s-total-kg').getAttribute('aria-sort') === 'descending'")
    a.click('#st-pop [data-pop=zu]')
    check('Sortieren aus dem Filterfenster (absteigend)', a.get_attribute('.stab th.s-total-kg', 'aria-sort') == 'descending')
    a.screenshot(path=SH + '/stock-filter.png')
    a.click('.stab th [data-sfilter=mhd]'); a.wait_for_selector('#st-pop:not([hidden])')
    a.emulate_media(color_scheme='dark'); a.screenshot(path=SH + '/stock-filter-dunkel.png'); a.emulate_media(color_scheme='light')
    a.click('#st-pop [data-pop=zu]')
    # Filter einzeln entfernen, dann MHD-Stufe und Zugänge
    a.click('.st-fleiste [data-fweg=kg]'); a.wait_for_function("!document.querySelector('.stab th.s-kg .st-fbtn.on')")
    a.click('.st-fleiste [data-fweg="*"]'); a.wait_for_function(f"document.querySelectorAll('.stab tr.srow').length === {gesamt}")
    check('„Alle Filter entfernen“: alle Artikel, keine Leiste', a.locator('.st-fleiste').count() == 0)
    a.click('.stab th [data-sfilter=mhd]'); a.check('#st-pop input[data-ff=stufe][value="ohne"]')
    a.wait_for_function("document.querySelectorAll('.stab tr.srow').length > 0 && [...document.querySelectorAll('.stab tr.srow td.s-mhd')].every((t) => t.textContent === '—')")
    ohne = a.locator('.stab tr.srow').count()
    check('Filter MHD „ohne MHD“: nur Zeilen ohne MHD', ohne == len([x for x in master if not x[3]]) + a.evaluate("fetch('../api/?action=stock').then(r => r.json()).then(j => new Set(j.stock.incoming.map(z => z.code).filter(c => !j.stock.articles.some(x => x.code === c))).size)"), ohne)
    a.click('#st-pop [data-pop=leeren]'); a.click('#st-pop [data-pop=zu]')
    a.click('.stab th [data-sfilter=zugaenge]'); a.select_option('#st-pop select[data-ff=art]', 'mit')
    a.wait_for_function("document.querySelectorAll('.stab tr.srow').length > 0 && [...document.querySelectorAll('.stab tr.srow td.s-incoming')].every((t) => t.querySelector('[data-incoming]'))")
    check('Filter Zugänge „nur mit“: jede Zeile mit Zugängen', a.locator('.stab tr.srow').count() < gesamt)
    a.click('#st-pop [data-pop=zu]')
    with ctx.expect_page() as pp: a.click('[data-st=print]')
    pr = pp.value; pr.wait_for_load_state()
    check('Druck: gefilterte Auswahl, Filter in der Überschrift, ohne Trichter', 'Filter: Erwartete Zugänge: mit Zugängen' in pr.inner_text('h1') and pr.locator('tr.z').count() == a.locator('.stab tr.srow').count()
          and pr.locator('svg').count() == 0, pr.inner_text('h1'))
    pr.close()
    a.click('.st-fleiste [data-fweg="*"]'); a.wait_for_function(f"document.querySelectorAll('.stab tr.srow').length === {gesamt}")
    # Fenster „VK-Gruppen“
    a.click('[data-st=vk]'); a.wait_for_selector('#dlg-stock-vk[open] tbody[data-vk]')
    gr = a.eval_on_selector_all('#dlg-stock-vk tbody[data-vk]', "els => els.map((e) => [e.dataset.vk, e.querySelector('.vk-auf').textContent, e.querySelectorAll('tr.vk-a').length])")
    check('VK-Gruppen: 1100 (2 Artikel), 1200 (1), „Ohne VK-Gruppe“ zuletzt', [g[0] for g in gr] == ['1100', '1200', ''] and gr[0][2] == 2 and gr[1][2] == 1 and 'Rind frisch (Test)' in gr[0][1]
          and 'Ohne VK-Gruppe' in gr[2][1] and gr[2][2] == gesamt - 3, gr)
    kg1100 = a.inner_text('#dlg-stock-vk tbody[data-vk="1100"] tr.vk-h td.s-kg')
    check('VK-Gruppe 1100: Summe des eingelagerten Bestands', kg1100 == fmt(dsum([roh['10000'][2], roh['10001'][2]])) + ' kg', kg1100)
    check('Gesamtsumme im Fenster = Gesamtsumme der Liste', a.inner_text('#dlg-stock-vk tfoot td.s-kg') == a.inner_text('.stab tfoot .s-kg'))
    check('Gruppen zugeklappt', a.locator('#dlg-stock-vk tr.vk-a:visible').count() == 0)
    a.click('#dlg-stock-vk [data-vkauf="1100"]'); a.wait_for_function("document.querySelectorAll('#dlg-stock-vk tbody[data-vk=\"1100\"] tr.vk-a:not([hidden])').length === 2")
    check('Aufklappen zeigt die Artikel mit Bezeichnung und Merkmalen aus den Stammdaten', 'Oberschale aus Stammdaten' in a.inner_text('#dlg-stock-vk tbody[data-vk="1100"]')
          and a.locator('#dlg-stock-vk tbody[data-vk="1100"] tr.vk-a .s-merk').all_inner_texts() == ['Rind · AR · frisch'] * 2
          and a.get_attribute('#dlg-stock-vk [data-vkauf="1100"]', 'aria-expanded') == 'true')
    a.select_option('#vk-sort', 'totalKg'); a.wait_for_function("document.querySelector('#vk-sort').value === 'totalKg'")
    a.screenshot(path=SH + '/stock-vkgruppen.png')
    a.keyboard.press('Escape'); a.wait_for_function("!document.querySelector('#dlg-stock-vk').open")
    a.click('.stab th [data-sfilter=name]'); a.fill('#st-pop input[data-ff=q]', 'aus Stammdaten'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 3")
    a.keyboard.press('Escape'); a.click('[data-st=vk]'); a.wait_for_selector('#dlg-stock-vk[open] tbody[data-vk]')
    check('VK-Gruppen: nur die gefilterte Auswahl (ohne „Ohne VK-Gruppe“)', a.eval_on_selector_all('#dlg-stock-vk tbody[data-vk]', 'els => els.map((e) => e.dataset.vk)') == ['1100', '1200'])
    a.keyboard.press('Escape'); a.click('.st-fleiste [data-fweg="*"]')
    a.wait_for_function(f"document.querySelectorAll('.stab tr.srow').length === {gesamt}")
    a.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(['kein Bestand'], 'Notiz.csv'));
      document.querySelector('#view-stock').dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt })); }""")
    a.wait_for_selector('#dlg-stock-import[open] .err-box')
    check('Datei auf die Bestandsliste gezogen: Fenster für den Bestandsimport mit dieser Datei', 'Notiz.csv' in a.inner_text('#stock-import-body'), a.inner_text('#stock-import-body'))
    a.keyboard.press('Escape'); a.wait_for_function("!document.querySelector('#dlg-stock-import').open")
    # ---------- Druck: eigene Druckfassung (app/module/bestand/druck.js), abgeschottet von der Bildschirmliste (Inhaber 26.11.2026) ----------
    with ctx.expect_page() as pp: a.click('[data-st=print]')
    pr = pp.value; pr.wait_for_load_state(); pr.evaluate('document.fonts.ready')
    pr.emulate_media(media='print'); pr.set_viewport_size({'width': 1054, 'height': 740})   # A4 quer abzüglich Rand bei 96 dpi
    check('Druck: eigenes Dokument ohne Stylesheets, Knöpfe und Markup der Bildschirmliste',
          pr.locator('link[rel=stylesheet], button, .stab, .srow, [data-sfilter]').count() == 0 and pr.locator('body.bestand-druck').count() == 1)
    check('Druck: unter der Überschrift gleich die Legende (keine Zeile mit Artikelzahl, Wochen, Uhrzeit; Inhaber 27.11.2026)',
          pr.evaluate("document.querySelector('h1').nextElementSibling.className") == 'legende' and 'gedruckt' not in pr.inner_text('body'))
    check('Druck: jede Zeile ein Artikel, Gesamtsumme genau einmal am Ende (kein wiederholter Tabellenfuß)',
          pr.locator('tr.z').count() == gesamt and pr.locator('tr.gesamt').count() == 1 and pr.locator('tfoot').count() == 0
          and pr.evaluate("document.querySelector('table > tbody:last-child tr.gesamt') !== null"))
    ueber = pr.evaluate("""[...document.querySelectorAll('td, th')].filter((c) => c.scrollWidth > c.clientWidth + 1 && !c.closest('td.zu')).map((c) => c.textContent.trim()).slice(0, 5)""")
    namen = [s['name'] for s in a.evaluate("fetch('../api/index.php?action=stock').then((r) => r.json())")['mhdStufen']]
    texte = lambda seite, wo: seite.eval_on_selector_all(wo, 'els => els.map((e) => e.textContent.replace(/^\\W*(MHD )?/, ""))')
    check('MHD-Stufen: Legende am Bildschirm und im Druck mit den Namen vom Server (GR-114)',
          namen == ['abgelaufen', 'heute – 4 Tage', '5 – 7 Tage', '8 – 14 Tage'] == texte(a, '.mhd-legend > span') == texte(pr, '.legende > span'), (namen, texte(a, '.mhd-legend > span'), texte(pr, '.legende > span')))
    check('Druck: keine Zahl ragt in die Nachbarspalte, Tabelle passt auf A4 quer', not ueber and pr.evaluate("document.querySelector('table').scrollWidth <= document.body.clientWidth + 1"), ueber)
    hoch = pr.evaluate("""Math.max(0, ...[...document.querySelectorAll('tr.z')].filter((r) => !r.querySelector('td.zu span:nth-child(2)')).map((r) => r.getBoundingClientRect().height))""")
    check('Druck: Zeilen ohne mehrere Zugänge höchstens zwei Textzeilen hoch', 0 < hoch <= 36, hoch)
    pdf = pr.pdf(prefer_css_page_size=True, print_background=True); seiten = pdf.count(b'/Type /Page') - pdf.count(b'/Type /Pages')
    check(f'Druck: {gesamt} Artikel auf höchstens 16 Seiten A4 quer (vorher 37)', 0 < seiten <= 16, seiten)
    zu = pr.evaluate("[...document.querySelectorAll('td.zu span')].filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent).slice(0, 3)")
    check('Druck: Zugänge vollständig (kg, ETA, Partie nicht abgeschnitten)', not zu, zu)
    open(SH + '/stock-druck.pdf', 'wb').write(pdf); pr.close()
    # Grenzwerte direkt an der Druckfassung: lange Marke/Partie, mehrdeutiger Preis, Preis mit Zusatz, Summe über 1 Mio. kg, ohne Preisrecht
    grenz = {'nr': '99999', 'name': 'Rinderhüfte ohne Deckel, Färse, Weidehaltung, Uruguay, frisch, vakuumverpackt', 'merkmale': 'Rind · UY · frisch',
             'preis': 'mehrere', 'vorwoche': '12,5000 €/kg · ab 100 kg', 'kg': '999.999,99 kg', 'mhd': '01.12.2026', 'stufe': '0-4', 'mhdKg': '999.999,99 kg',
             'erfasst': '999.999,99 kg', 'eta': '19.12.2026', 'etaAlt': True, 'gesamt': '1.999.999,98 kg',
             'zugaenge': [{'kg': '99.999,99 kg', 'eta': '19.12.26', 'info': 'Frigorífico Rio Platense SA · Partie 12345678901234567890'}]}
    for preise in (True, False):
        html = a.evaluate("([z, p]) => WA.bestand.druck.html({ titel: 'Grenzwerte', preise: p, kw: { aktuell: 'KW 48/2026', vorwoche: 'KW 47/2026' }, flach: false, "
                          "gruppen: [{ titel: 'Rindfleisch, frisch', zeilen: [z, z], summe: { titel: 'Summe', kg: '1.999.999,98 kg', mhdKg: '1.999.999,98 kg', erfasst: '1.999.999,98 kg', gesamt: '3.999.999,96 kg' } }], "
                          "gesamt: { titel: 'Gesamtsumme', kg: '1.999.999,98 kg', mhdKg: '1.999.999,98 kg', erfasst: '1.999.999,98 kg', gesamt: '3.999.999,96 kg' } })", [grenz, preise])
        g = ctx.new_page(); g.set_viewport_size({'width': 1054, 'height': 740}); g.emulate_media(media='print'); g.set_content(html); g.evaluate('document.fonts.ready')
        ueber = g.evaluate("[...document.querySelectorAll('td, th, td.zu span')].filter((c) => c.scrollWidth > c.clientWidth + 1).map((c) => c.textContent.trim()).slice(0, 5)")
        check(f'Druck Grenzwerte ({"mit" if preise else "ohne"} Preisrecht): nichts ragt über, Partie vollständig, Spalten passen',
              not ueber and 'Partie 12345678901234567890' in g.inner_text('td.zu') and g.locator('thead th').count() == (10 if preise else 8)
              and 'Berechtigung' not in g.inner_text('body'), ueber)
        g.close()
    # ---------- Fenster „Filter“: Artikel einzeln, Gruppen (VK-Gruppe der Stammdaten), Warengruppe (Auftrag Inhaber 25.11.2026) ----------
    a.click('[data-st=filter]'); a.wait_for_selector('#dlg-stock-filter[open] [data-sfliste]')
    teile = a.eval_on_selector_all('#dlg-stock-filter section[data-sfteil]', 'els => els.map((e) => e.dataset.sfteil)')
    check('Filterfenster: Artikel, Gruppen, Warengruppe oben; Textfilter Art.-Nr./Bezeichnung nur noch am Spaltenkopf',
          teile[:3] == ['artikel', 'vkg', 'wg'] and 'code' not in teile and 'name' not in teile and a.locator('#dlg-stock-filter input[data-fk=name]').count() == 0, teile)
    gruppen = a.eval_on_selector_all('#dlg-stock-filter input[data-fk=vkg]', 'els => els.map((e) => [e.value, e.closest("label").textContent])')
    check('Gruppen: VK-Gruppen der Stammdaten mit Artikelzahl, „ohne Gruppe“ zuletzt', [g[0] for g in gruppen] == ['1100', '1200', '']
          and '1100 · Rind frisch (Test)' in gruppen[0][1] and '2 Art.' in gruppen[0][1] and 'ohne Gruppe' in gruppen[2][1], gruppen)
    a.check('#dlg-stock-filter input[data-fk=vkg][value="1100"]'); a.wait_for_function("document.querySelector('#sf-zahl').textContent === '2 Artikel'")
    check('Gruppe 1100: Liste nur mit ihren Artikeln, Leiste nennt die Gruppe', sorted(a.locator('.stab tr.srow td.s-code').all_inner_texts()) == ['10000', '10001']
          and 'Gruppen: 1100 · Rind frisch (Test)' in a.inner_text('.st-fleiste'))
    a.check('#dlg-stock-filter input[data-fk=vkg][value="1200"]'); a.wait_for_function("document.querySelector('#sf-zahl').textContent === '3 Artikel'")
    a.uncheck('#dlg-stock-filter input[data-fk=vkg][value="1100"]'); a.uncheck('#dlg-stock-filter input[data-fk=vkg][value="1200"]')
    a.wait_for_function(f"document.querySelector('#sf-zahl').textContent === '{gesamt} Artikel'")
    a.fill('#dlg-stock-filter [data-sfgsuche]', 'färse')
    check('Gruppensuche blendet nur Gruppen aus (filtert nicht)', a.locator('#dlg-stock-filter .st-fgruppen label:visible').count() == 1 and a.locator('.stab tr.srow').count() == gesamt)
    # Artikel einzeln: Suche grenzt die Liste ein; gewählte bleiben gewählt, auch wenn die Suche sie ausblendet
    a.fill('#dlg-stock-filter [data-sfsuche]', 'färse aus stammdaten')
    a.wait_for_function("document.querySelectorAll('#dlg-stock-filter [data-sfliste] input').length === 1")
    a.check('#dlg-stock-filter [data-sfliste] input[value="10002"]'); a.wait_for_function("document.querySelector('#sf-zahl').textContent === '1 Artikel'")
    a.fill('#dlg-stock-filter [data-sfsuche]', '10000'); a.wait_for_selector('#dlg-stock-filter [data-sfliste] input[value="10000"]')
    a.check('#dlg-stock-filter [data-sfliste] input[value="10000"]'); a.wait_for_function("document.querySelector('#sf-zahl').textContent === '2 Artikel'")
    check('Artikel einzeln: zwei Artikel aus zwei Suchen, Zahl „2 gewählt“, Leiste nennt die Art.-Nr.', sorted(a.locator('.stab tr.srow td.s-code').all_inner_texts()) == ['10000', '10002']
          and a.inner_text('#dlg-stock-filter [data-sfgew]') == '2 gewählt' and 'Artikel: ' in a.inner_text('.st-fleiste'))
    a.fill('#dlg-stock-filter [data-sfsuche]', ''); a.wait_for_function("document.querySelectorAll('#dlg-stock-filter [data-sfliste] input').length > 100")
    oben = a.eval_on_selector_all('#dlg-stock-filter [data-sfliste] input', 'els => els.slice(0, 3).map((e) => [e.value, e.checked])')
    check('Artikelliste: gewählte zuerst', oben[:2] == [['10000', True], ['10002', True]] and oben[2][1] is False, oben)
    a.click('#dlg-stock-filter [data-sf=artleer]'); a.wait_for_function(f"document.querySelector('#sf-zahl').textContent === '{gesamt} Artikel'")
    check('„Auswahl leeren“ hebt nur den Artikelfilter auf', 'artikel' not in a.evaluate("[...document.querySelectorAll('.st-fleiste [data-fweg]')].map((b) => b.dataset.fweg).join()"))
    # Warengruppe: Zustand aus der Warengruppe der Art.-Nr. (frisch/gefroren), Fleischart
    a.check('#dlg-stock-filter input[data-fk=wg][data-ff=zustand][value="gefroren"]')
    a.wait_for_function(f"(() => {{ const n = document.querySelectorAll('.stab tr.srow').length; return n > 0 && n < {gesamt}; }})()")
    kopf = a.locator('.stab tr.wg-h').all_inner_texts()
    check('Warengruppe „gefroren“: nur gefrorene Warengruppen', kopf and all(k.strip().endswith('gefroren') for k in kopf), kopf)
    a.check('#dlg-stock-filter input[data-fk=wg][data-ff=art][value="Rindfleisch"]')
    a.wait_for_function("[...document.querySelectorAll('.stab tr.wg-h')].map((t) => t.textContent.trim()).join() === 'Rindfleisch, gefroren'")
    check('Warengruppe Rindfleisch + gefroren, Leiste', 'Warengruppe: nur gefroren, Rindfleisch' in a.inner_text('.st-fleiste'))
    a.screenshot(path=SH + '/stock-filterfenster.png')
    a.click('#dlg-stock-filter [data-sf=leeren]'); a.wait_for_function(f"document.querySelectorAll('.stab tr.srow').length === {gesamt}")
    a.keyboard.press('Escape'); a.wait_for_function("!document.querySelector('#dlg-stock-filter').open")
    # Mobil
    m = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True).new_page()
    m.on('pageerror', lambda e: errs.append('m: ' + str(e)))
    login(m, 'admin', 'Sicheres-Passwort-1'); m.click('#vt-stock'); m.wait_for_selector('.stab'); m.wait_for_timeout(200)
    m.screenshot(path=SH + '/stock-mobile.png')
    sw = m.evaluate('document.documentElement.scrollWidth'); check('mobile no h-scroll', sw <= 390, sw)
    check('Handy: Merkmale unter der Bezeichnung sichtbar', m.locator('.stab tr.srow:has(td.s-code:text-is("10000")) .s-merk').is_visible())
    m.click('[data-st=filter]'); m.wait_for_selector('#dlg-stock-filter[open]')
    m.fill('#dlg-stock-filter [data-sfsuche]', 'aus Stammdaten'); m.wait_for_function("document.querySelectorAll('#dlg-stock-filter [data-sfliste] input').length === 3")
    m.click('#dlg-stock-filter [data-sf=treffer]'); m.wait_for_function("document.querySelector('#sf-zahl').textContent === '3 Artikel'")
    check('Handy: Filterfenster ohne waagerechtes Scrollen', m.evaluate("(() => { const d = document.querySelector('#dlg-stock-filter'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    m.screenshot(path=SH + '/stock-filter-mobil.png')
    m.click('#dlg-stock-filter .dlg-foot [data-close]'); m.wait_for_function("!document.querySelector('#dlg-stock-filter').open")
    check('Handy: Filter über den Knopf „Filter“, Zahl am Knopf', m.locator('.stab tr.srow').count() == 3 and m.inner_text('#st-fzahl') == '1')
    m.screenshot(path=SH + '/stock-merkmale-mobil.png')
    m.click('[data-st=vk]'); m.wait_for_selector('#dlg-stock-vk[open] tbody[data-vk]')
    m.screenshot(path=SH + '/stock-vkgruppen-mobil.png')
    check('Handy: VK-Gruppen ohne waagerechtes Scrollen', m.evaluate('document.documentElement.scrollWidth') <= 390
          and m.evaluate("(() => { const d = document.querySelector('#dlg-stock-vk'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    # CSV-Ausgabe der Bestandsliste (übliche Datei seit 02.11.2026) im Bestand hochladen
    a.click('#vt-stock'); a.wait_for_selector('.stab')
    with a.expect_file_chooser() as fc: a.click('#view-stock [data-st=import]')
    fc.value.set_files(CSV)
    a.wait_for_selector('#dlg-stock-import [data-si=apply]', timeout=20000)
    t = a.inner_text('#dlg-stock-import')
    check('CSV: Vorschau mit 4 Artikeln, 2.652,30 kg, 5 Partien, 2 Zugänge, anderer Status und Etiketten genannt', re.search(r'artikel mit bestand\s*4', t, re.I) and '2.652,30' in t
          and '5 Partien' in t and '2 erwartete Zugänge' in t and '„verkauft“' in t and 'Etiketten' in t, re.sub(r'\s+', ' ', t)[:400])
    check('CSV: Bestandsdatum = Tag des Hochladens (heute), nur als Info, keine Warnung', a.input_value('#si-date') == today.isoformat() and 'Tag des Hochladens' in t
          and a.locator('#dlg-stock-import .issues li.warn').count() == 0)
    a.screenshot(path=SH + '/stock-import-csv.png')
    a.fill('#si-date', '2026-11-02'); a.click('#dlg-stock-import [data-si=apply]')
    a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 4", timeout=10000)
    b = json.loads(storage_raw('bestand').split('\n', 1)[1] if storage_raw('bestand').startswith('<?php') else storage_raw('bestand'))
    hu = next(x for x in b['articles'] if x['code'] == '10601')
    check('CSV übernommen: Quelle, Datum, Artikel mit Partien (Marke, EK nur intern), Zugänge', b['source'] == 'bestand.csv' and b['date'] == '2026-11-02'
          and sorted(x['code'] for x in b['articles']) == ['00001', '10601', '10823', '60100'] and hu['kg'] == 1782.5 and hu['mhd'] == '2026-11-18'
          and hu['lots'][0]['marke'] == 'Weide Nord' and hu['lots'][0]['ek'] == 10.75 and len(b['incoming']) == 2, (b['source'], b['date'], [x['code'] for x in b['articles']]))
    check('CSV: Bezeichnung mit Anführungszeichen und Umlaut in der Liste', 'Testhüfte "Premium", frisch' in a.inner_text('.stab'))
    # ── Bestandsverlauf: Tagesstand je Übernahme (Daten des Bestands, Auswertung später im Controlling) ──
    def doc_(name):
        raw = storage_raw(name)
        return json.loads(raw.split('\n', 1)[1] if raw and raw.startswith('<?php') else raw) if raw else None
    vz = doc_('bestand-verlauf') or {}
    t2 = (vz.get('tage') or {}).get('2026-11-02', {})
    check('Verlauf: Verzeichnis mit Tagesständen (Excel 16.10., CSV 02.11.), Summen und Herkunft', '2026-10-16' in vz.get('tage', {}) and t2.get('kg') == 2652.3
          and t2.get('zugang') == 620 and t2.get('artikel') == 4 and t2.get('partien') == 5 and t2.get('ekWert') == 26687.4 and t2.get('ekKg') == 2652.3
          and t2.get('quelle') == 'bestand.csv' and t2.get('von') and list(vz['tage']) == sorted(vz['tage']), t2)
    tag = doc_('bestand-verlauf/2026-11-02') or {}
    ar = tag.get('artikel', {})
    check('Verlauf: Tagesstand je Artikel [kg, Zugang, Lagerwert zum EK, kg mit EK, Partien] und Bezeichnung', tag.get('felder') == ['kg', 'zugang', 'ekWert', 'ekKg', 'partien']
          and ar.get('10601') == [1782.5, 0, 19246.4, 1782.5, 2] and ar.get('10823') == [41.6, 120, 482.56, 41.6, 1] and ar.get('60100', [0, 0])[1] == 500
          and ar.get('00001', [None])[0] == 27.95 and tag.get('namen', {}).get('10601') == 'Testhüfte "Premium", frisch', ar)
    xls_tag = doc_('bestand-verlauf/2026-10-16') or {}
    check('Verlauf: früherer Tag bleibt erhalten (Excel-Liste vom 16.10.)', len(xls_tag.get('artikel', {})) >= N_ART and xls_tag.get('quelle') == 'bestand.xls', (len(xls_tag.get('artikel', {})), xls_tag.get('quelle')))
    VA = Client('198.51.100.77'); VA.call('login', {'username': 'admin', 'password': 'Sicheres-Passwort-1'})
    st_, _ = VA.call('stock_import', {'date': '2026-11-02', 'source': 'nochmal.csv', 'articles': [{'code': '10601', 'name': 'Testhüfte', 'kg': 10, 'mhd': None, 'mhdKg': None,
                     'lots': [{'lot': 'P1', 'kg': 10, 'ek': 9.5, 'mhd': None, 'arrival': None, 'kolli': 1, 'marke': ''}]}], 'incoming': []})
    vz2 = doc_('bestand-verlauf') or {}
    check('Verlauf: erneute Übernahme für denselben Tag ersetzt den Tagesstand (kein zweiter Eintrag)', st_ == 200 and len(vz2.get('tage', {})) == len(vz.get('tage', {}))
          and vz2['tage']['2026-11-02']['kg'] == 10 and vz2['tage']['2026-11-02']['quelle'] == 'nochmal.csv' and vz2['tage']['2026-11-02']['ekWert'] == 95
          and (doc_('bestand-verlauf/2026-11-02') or {}).get('artikel') == {'10601': [10, 0, 95, 10, 1]}, vz2.get('tage', {}).get('2026-11-02'))
    st_, _ = VA.call('stock_import', {'date': '2026-11-03', 'source': 'morgen.csv', 'articles': [{'code': '10601', 'name': 'Testhüfte', 'kg': 12, 'mhd': None, 'mhdKg': None,
                     'lots': [{'lot': 'P1', 'kg': 12, 'mhd': None, 'arrival': None, 'kolli': 1, 'marke': ''}]}], 'incoming': []})
    vz3 = doc_('bestand-verlauf') or {}
    check('Verlauf: neuer Tag kommt dazu, ohne EK-Preis Lagerwert 0', st_ == 200 and len(vz3['tage']) == len(vz2['tage']) + 1 and vz3['tage']['2026-11-03']['kg'] == 12
          and vz3['tage']['2026-11-03']['ekWert'] == 0 and vz3['tage']['2026-11-03']['ekKg'] == 0)
    check('no JS errors', not errs, errs)
    br.close()
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
