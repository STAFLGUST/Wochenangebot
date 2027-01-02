"""Angebotsliste (Standardansicht der Angebotsseite): Aufbau wie die gedruckte Liste – Abschnitte, Gruppen in Spalten,
Nr. · Bezeichnung · € / Kg. Tabelle und Karten bleiben über die Auswahl erreichbar (auch per Link)."""
import re as _re
import sys
from playwright.sync_api import sync_playwright
from testdaten import de, preis
from umgebung import BASE as B, SH, storage_raw, storage_write

res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs = []
    pg = br.new_page(viewport={'width': 1440, 'height': 1000}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B + '/'); pg.wait_for_selector('.al tr.row')
    check('default view is the offer list', pg.is_visible('.al') and pg.get_attribute('#modebar [data-mode=angebot]', 'aria-checked') == 'true' and pg.is_hidden('#view-seg') and not pg.is_visible('table.grid'))
    check('title like the printed list', 'Freibleibendes Angebot für die KW 43 - 2026' in pg.inner_text('.al-head'))
    # Gemeldet 05.11.2026: Titel aus dem früheren Import nannte die alte KW („KW 43“ im Angebot der KW 45) –
    # die Überschrift nimmt immer die Woche des Angebots
    import json as _jt
    _raw = storage_raw('angebot'); _doc = _jt.loads(_raw[_raw.index('{'):])
    storage_write('angebot', dict(_doc, meta=dict(_doc['meta'], week=45)))
    _kw = br.new_page(viewport={'width': 1440, 'height': 1000}); _kw.on('pageerror', lambda e: errs.append(str(e)))   # eigene Seite (eigener Service Worker)
    _kw.goto(B + '/?r=kw'); _kw.wait_for_selector('.al tr.row')
    _kopf = _kw.inner_text('.al-head')
    check('title follows the offer week, not the imported title (KW 45 instead of 43)', 'Freibleibendes Angebot für die KW 45 - 2026' in _kopf and 'KW 43' not in _kopf, _kopf)
    _kw.close(); storage_write('angebot', _doc)
    check('sections as headings', pg.locator('.al-st').count() == 4 and 'Eigene Zerlegung' in pg.locator('.al-st').first.inner_text(), pg.locator('.al-st').count())
    check('section bars carry no article count any more (owner 18.11.2026): only the heading',
          not _re.search(r'\d+ Artikel', ' '.join(pg.locator('.al-st:not(.werb-st)').all_inner_texts())) and pg.locator('.al-st:not(.werb-st) > span').count() == 0, pg.locator('.al-st').first.inner_text())
    check('one block per group, every article exactly once', pg.locator('.al-grp').count() >= 30 and pg.locator('.al tr.row').count() == 276
          and len(set(pg.eval_on_selector_all('.al tr.row', 'rs => rs.map(r => r.dataset.id)'))) == 276, (pg.locator('.al-grp').count(), pg.locator('.al tr.row').count()))
    check('group header with €/kg over the price column and a rule', '€/kg' in pg.locator('.al-h .al-eh').first.inner_text()
          and pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.al-h th')).borderBottomWidth)") >= 1)
    check('brand in quotes highlighted', pg.locator('.al-h .al-brand').first.inner_text() == '„Fleischmeister“')
    row = pg.locator('.al tr.row').first
    check('row: number, name, price without unit', row.locator('.c-code').inner_text() == '10601' and 'Roastbeef' in row.locator('.c-name').inner_text() and row.locator('.c-price').inner_text() == de(preis('10601')),
          row.inner_text())
    check('price on request shown as a. Anfr.', pg.locator('.al .c-price', has_text='a. Anfr.').count() >= 4)
    krone = pg.locator('.al tr.row', has_text='30090')
    check('labelled price lands in its column (Schiffsware)', krone.locator('.c-price').nth(0).inner_text() == '' and krone.locator('.c-price').nth(1).inner_text() == 'a. Anfr.', krone.inner_text())
    check('several price columns get their labels (e.g. Flugware/Schiffsware)', pg.locator('.al-sub').count() >= 1 and pg.locator('.al-sub th').filter(has_text='Flugware').count() >= 1)
    check('striped rows', pg.evaluate("getComputedStyle(document.querySelector('.al tbody tr:nth-child(1) td')).backgroundColor") != pg.evaluate("getComputedStyle(document.querySelector('.al tbody tr:nth-child(2) td')).backgroundColor"))
    check('three blocks side by side in every section', all(n == 3 for n in pg.eval_on_selector_all('.al-cols', 'cs => cs.map(c => c.querySelectorAll(":scope > .al-col").length)')))
    hs = pg.evaluate("[...document.querySelectorAll('.al-sec')[1].querySelectorAll('.al-col')].map(c => c.getBoundingClientRect().height)")
    check('columns balanced (similar height)', max(hs) - min(hs) <= max(hs) * 0.25, [round(h) for h in hs])
    xs = pg.evaluate("[...document.querySelectorAll('.al-sec:first-of-type tr.row')].map(r => { const p = r.querySelectorAll('td.c-price'); return Math.round(p[p.length - 1].getBoundingClientRect().right); })")
    check('prices right-aligned on one edge per block', len(set(xs)) == 3, sorted(set(xs)))
    codes = pg.evaluate("[...document.querySelectorAll('.al-sec:first-of-type tr.row td.c-code')].map(td => Math.round(td.getBoundingClientRect().left))")
    check('numbers left-aligned on one edge per block', len(set(codes)) == 3, sorted(set(codes)))
    flush = pg.evaluate("""[...document.querySelectorAll('.al-grp')].slice(0, 6).map(g => {
      const h = g.querySelector('.al-h th'), c = g.querySelector('tr.row td.c-code');
      const hl = h.getBoundingClientRect().left + parseFloat(getComputedStyle(h).paddingLeft), cl = c.getBoundingClientRect().left + parseFloat(getComputedStyle(c).paddingLeft);
      return Math.abs(hl - cl) < 1.5 && Math.abs(g.getBoundingClientRect().left - c.getBoundingClientRect().left) < 1.5; })""")
    check('article numbers flush left under the group heading', all(flush), flush)
    hh = pg.evaluate("[...document.querySelectorAll('.al-sec')[0].querySelectorAll('.al-gt')].map(e => e.getBoundingClientRect().height)")
    check('group headings on one line at 1440 px', max(hh) < 21, [round(h) for h in hh])
    check('article numbers in black', pg.evaluate("getComputedStyle(document.querySelector('.al td.c-code')).color") in ('rgb(11, 11, 11)', 'rgb(0, 0, 0)'))
    check('offer view uses the full width (no side panel)', pg.is_hidden('.merk') and pg.locator('.al').bounding_box()['width'] > 1300)
    note = pg.inner_text('.al .al-note')
    check('note under the offer: price terms, minimum weight, freight, contact', 'netto' in note and '300 kg' in note and '30,00 €' in note and '35,00 €' in note and 'Telefon' in note, note)
    check('logo in the list header', pg.locator('.al-head img.al-logo').count() == 1 and pg.evaluate("document.querySelector('.al-logo').naturalWidth") > 0)
    pg.screenshot(path=SH + '/angebotsliste.png')
    pg.screenshot(path=SH + '/angebotsliste-ganz.png', full_page=True)
    # Bedienung bleibt: Details, Merkliste
    row.locator('.name-btn').click(); pg.wait_for_selector('#dlg-detail[open]')
    check('name opens the detail view', 'Roastbeef' in pg.inner_text('#detail-body'))
    pg.keyboard.press('Escape'); pg.wait_for_selector('#dlg-detail', state='hidden')
    row.hover(); row.locator('.star').click()
    check('star adds to the watch list', pg.inner_text('#fav-count') == '1' and row.locator('.star').get_attribute('aria-pressed') == 'true')
    # Suche filtert, Gruppen ohne Treffer verschwinden
    pg.fill('#q', 'Entrecote'); pg.wait_for_function("document.querySelectorAll('.al tr.row').length < 50")
    n = pg.locator('.al tr.row').count()
    check('search filters rows and empty groups disappear', 0 < n < 50 and pg.locator('.al-grp').count() <= n and all('ntrecote' in t for t in pg.locator('.al .c-name').all_inner_texts()), n)
    pg.fill('#q', ''); pg.wait_for_function("document.querySelectorAll('.al tr.row').length === 276")
    pg.select_option('#sort', 'price-asc'); pg.wait_for_selector('.al-h:has-text("sortiert nach Preis")')
    check('other sort order: one sorted list over three blocks', pg.locator('.al-grp').count() == 3 and pg.locator('.al-cont').count() == 2 and pg.locator('.al tr.row').count() == 276)
    pg.select_option('#sort', 'offer-asc'); pg.wait_for_selector('.al-st')
    # Tabelle und Karten über die Auswahl, per Link wiederherstellbar
    pg.click('#modebar [data-mode=liste]'); pg.wait_for_selector('table.grid')
    check('note also in the order view', pg.locator('#list .list-note').count() == 1)
    # der gewählte Schalter füllt sich mit einem kurzen Übergang (0,12 s): auf den Endzustand warten statt mitten im Übergang zu messen
    gefuellt = True
    try:
        pg.wait_for_function("!['rgba(0, 0, 0, 0)', 'rgb(255, 255, 255)'].includes(getComputedStyle(document.querySelector('#modebar [aria-checked=true]')).backgroundColor) && !document.querySelector('#modebar [aria-checked=true]').getAnimations().length", timeout=5000)
    except Exception:
        gefuellt = False
    check('switch: "Bestellansicht", prominent and active state filled', 'Bestellansicht' in pg.inner_text('#modebar') and gefuellt, pg.evaluate("getComputedStyle(document.querySelector('#modebar [aria-checked=true]')).backgroundColor"))
    check('order view without ordering explains why', pg.is_visible('#order-hint') and len(pg.inner_text('#order-hint')) > 20)
    check('table view still available', pg.is_visible('table.grid thead') and not pg.is_visible('.al') and 'ansicht=tabelle' in pg.url)
    p2 = br.new_page(viewport={'width': 1440, 'height': 900}); p2.goto(pg.url); p2.wait_for_selector('table.grid tr.row')
    check('link keeps the table view', p2.get_attribute('.seg [data-view=table]', 'aria-pressed') == 'true'); p2.close()
    pg.click('.seg [data-view=cards]'); pg.wait_for_selector('.card')
    check('card view still available', 'ansicht=karten' in pg.url)
    pg.click('#modebar [data-mode=angebot]'); pg.wait_for_selector('.al')
    check('back to the offer list, no view parameter', 'ansicht' not in pg.url)
    p3 = br.new_page(viewport={'width': 1440, 'height': 900}); p3.goto(B + '/#ansicht=karten'); p3.wait_for_selector('.card')
    check('old card links keep working', p3.is_visible('.card')); p3.close()
    # Breiten
    t = br.new_page(viewport={'width': 1024, 'height': 900}); t.goto(B + '/'); t.wait_for_selector('.al tr.row')
    check('1024 px: still three blocks side by side', t.locator('.al').get_attribute('data-k') == '3' and t.locator('.al-sec').first.locator('.al-col').count() == 3)
    t.screenshot(path=SH + '/angebotsliste-1024.png'); t.close()
    m = br.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); m.on('pageerror', lambda e: errs.append(str(e)))
    m.goto(B + '/'); m.wait_for_selector('.al tr.row')
    check('mobile: one column, no horizontal scroll', m.locator('.al-sec').first.locator('.al-col').count() == 1 and m.evaluate('document.documentElement.scrollWidth') <= 390, m.evaluate('document.documentElement.scrollWidth'))
    m.evaluate("window.scrollTo(0, document.querySelector('.al').getBoundingClientRect().top + scrollY - 70)")
    m.screenshot(path=SH + '/angebotsliste-390.png')
    d = br.new_page(viewport={'width': 1440, 'height': 1000}, color_scheme='dark'); d.goto(B + '/'); d.wait_for_selector('.al tr.row')
    d.screenshot(path=SH + '/angebotsliste-dunkel.png'); d.close()
    # Export: Angebotsliste A4 quer als Standard
    e = br.new_page(viewport={'width': 1440, 'height': 900}); e.on('pageerror', lambda x: errs.append(str(x)))
    e.goto(B + '/'); e.wait_for_selector('.al tr.row')
    e.click('#btn-print'); e.wait_for_selector('#dlg-print[open]')
    check('export: offer list (A4 landscape) is the default layout', e.is_checked('#dlg-print input[name=layout][value=liste]'))
    e.click('#dlg-print [data-close]')
    e.evaluate("window.dispatchEvent(new Event('beforeprint'))")   # wie Strg+P: Standard-Layout
    pages = e.locator('#print-root .pl-page').count()
    # Druckfassung (assets/angebot-druck.js): fortlaufend gefüllte Seiten statt einer Seite je Abschnitt, jede Zeile hat genau drei Spalten
    zeilen3 = e.eval_on_selector_all('#print-root .al-band', "bs => bs.map(b => [...b.querySelectorAll(':scope > .al-sec > .al-cols > .al-col')].length)")
    check('export: pages filled continuously (fewer pages than before), three columns in every row', 2 <= pages <= 4 and zeilen3 and all(n == 3 for n in zeilen3), (pages, zeilen3))
    check('export: logo on every page (smaller on the following pages)', e.locator('#print-root img.al-logo').count() == pages
          and all(e.locator('#print-root .pl-page').nth(i).locator('img.al-logo').count() == 1 for i in range(pages)))
    check('export: note on the last page', e.locator('#print-root .pl-page').last.locator('.pl-hinweis').count() == 1 and e.locator('#print-root .pl-hinweis').count() == 1)
    check('export: every article once', e.locator('#print-root tr.row').count() == 276 and e.locator('#print-root .star, #print-root .qty').count() == 0)
    e.emulate_media(media='print')
    pdf = e.pdf(prefer_css_page_size=True, print_background=True)
    open(SH + '/angebotsliste-export.pdf', 'wb').write(pdf)
    boxes = [tuple(float(v) for v in m_.groups()) for m_ in _re.finditer(rb'/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)', pdf)]
    check('export PDF is landscape', boxes and all(w > h for w, h in boxes), boxes[:2])
    check('export fits: one PDF page per laid-out page', len(boxes) == pages, (len(boxes), pages))
    e.close()
    # Erweiterbar: sehr viele Artikel in einem Abschnitt – Druck verteilt über mehrere Seiten, nichts läuft über
    import json as _json
    raw = storage_raw('angebot'); doc = _json.loads(raw[raw.index('{'):])
    extra = []
    for n in range(1, 7):
        for it in [i for i in doc['items'] if i['groupId'] == 'g1']:
            extra.append(dict(it, id=f"{it['id']}x{n}", code=str(int(it['code']) + 1000 * n) if it.get('code') else None, name=it['name'].replace(', frisch', '') + f' Fleischmeister, Zuschnitt {n}'))
    pos = max(k for k, i in enumerate(doc['items']) if i['groupId'] == 'g1') + 1
    doc['items'][pos:pos] = extra
    storage_write('angebot', doc)
    total = 276 + len(extra)
    x = br.new_page(viewport={'width': 1440, 'height': 900}); x.on('pageerror', lambda q: errs.append(str(q)))
    x.goto(B + '/?r=gross'); x.wait_for_selector('.al tr.row')
    names = x.evaluate("[...document.querySelector('.al-band .al-sec').querySelectorAll('td.c-name')].map(c => c.innerText)")
    check('brand left out of article names under a "Fleischmeister" heading', not any('Fleischmeister' in n for n in names) and any('Zuschnitt 1' in n for n in names), [n for n in names if 'Fleischmeister' in n][:3])
    x.fill('#q', 'Fleischmeister Zuschnitt'); x.wait_for_function(f"document.querySelectorAll('.al tr.row').length >= {len(extra)} && document.querySelectorAll('.al tr.row').length < {total}")
    check('search still finds the full name', x.locator('.al tr.row').count() >= len(extra))
    x.fill('#q', ''); x.wait_for_function(f"document.querySelectorAll('.al tr.row').length === {total}")
    ngr = len({i['groupId'] for i in doc['items']})
    check('large offer on screen: every article once, every group exactly one block', x.locator('.al tr.row').count() == total and x.locator('.al-grp').count() == ngr, (x.locator('.al tr.row').count(), x.locator('.al-grp').count(), ngr))
    # Inhaber 05.11.2026: ein Block steht immer vollständig untereinander – auch die große Gruppe wird nicht geteilt
    g1n = len([i for i in doc['items'] if i['groupId'] == 'g1'])
    check('large offer: no block split on screen (no „Forts.“), big group complete in one column', x.locator('#list .al-cont').count() == 0
          and max(x.eval_on_selector_all('.al-grp', 'gs => gs.map(g => g.querySelectorAll("tr.row").length)')) == g1n, g1n)
    spalten = x.evaluate("[...document.querySelectorAll('.al-band')].map(b => [...b.querySelectorAll(':scope > .al-sec')].reduce((a, s) => a + s.querySelectorAll(':scope > .al-cols > .al-col').length, 0))")
    check('large offer: at most three columns per row', spalten and max(spalten) <= 3, spalten)
    x.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    pages = x.locator('#print-root .pl-page').count()
    # nur die Gruppe, die allein höher ist als eine Seite, wird im Druck geteilt (Gruppenkopf mit „Forts.“)
    geteilt = x.eval_on_selector_all('#print-root .al-grp', "gs => gs.filter(g => g.querySelector('.al-cont')).map(g => g.querySelector('.al-gt').firstChild.textContent.trim())")
    check('large offer export: all articles, only the group taller than a page continues („Forts.“)', pages >= 3 and x.locator('#print-root tr.row').count() == total and len(geteilt) >= 1 and len(set(geteilt)) == 1, (pages, geteilt))
    x.emulate_media(media='print')
    pdf = x.pdf(prefer_css_page_size=True, print_background=True)
    n_pdf = len(_re.findall(rb'/Type\s*/Page[^s]', pdf))
    check('large offer export: nothing overflows (PDF pages = laid-out pages)', n_pdf == pages, (n_pdf, pages))
    x.close()
    # Gemeldet 05.11.2026 (Angebot Bela): Blöcke liefen mit „Forts.“ in die Nachbarspalte, Platz blieb leer. Jetzt: jeder Block
    # vollständig in einer Spalte; kleine Abschnitte nebeneinander, wenn das Platz spart (Rindfleisch/Schwein/Geflügel + Paraguay)
    vorlage = doc['items'][0]
    def art(n, gid, nr):
        return dict(vorlage, id=f'b{gid}{nr}', code=str(90000 + n), name=f'Testartikel {gid} {nr}', groupId=gid, price={'status': 'value', 'value': 9.9, 'raw': '9.9'}, altPrices=[])
    gruppen = [('gA1', 'Färse HV, 4 x D, frisch', 'Eigene Zerlegung, Marke "Fleischmeister"', 1), ('gA2', 'Färse HV, EG, frisch', 'Eigene Zerlegung, Marke "Fleischmeister"', 2),
               ('gB1', 'Rindfleisch, EU & Deutschland, frisch', '', 2), ('gB2', 'Schweinefleisch, frisch', '', 7), ('gB3', 'Geflügel, frisch', '', 7),
               ('gC1', 'Paraguay, frisch', 'Südamerika & Neuseeland, frisch', 7)]
    items, n = [], 0
    for gid, _, _, anz in gruppen:
        for k in range(anz): n += 1; items.append(art(n, gid, k))
    klein = dict(doc, groups=[{'id': g, 'name': nm, 'section': sec} for g, nm, sec, _ in gruppen], items=items,
                 sections=['Eigene Zerlegung, Marke "Fleischmeister"', 'Südamerika & Neuseeland, frisch'])
    storage_write('angebot', klein)
    y = br.new_page(viewport={'width': 1440, 'height': 1000}); y.on('pageerror', lambda q: errs.append(str(q)))
    y.goto(B + '/?r=bela'); y.wait_for_selector('.al tr.row')
    check('small offer: every block complete in one column (no „Forts.“)', y.locator('#list .al-cont').count() == 0 and y.locator('.al-grp').count() == 6
          and y.eval_on_selector_all('.al-grp', 'gs => gs.map(g => g.querySelectorAll("tr.row").length)') == [1, 2, 2, 7, 7, 7],
          y.eval_on_selector_all('.al-grp', 'gs => gs.map(g => g.querySelectorAll("tr.row").length)'))
    zeilen = y.evaluate("[...document.querySelectorAll('.al-band')].map(b => [...b.querySelectorAll(':scope > .al-sec')].map(s => s.querySelectorAll(':scope > .al-cols > .al-col').length))")
    check('small offer: space used – Paraguay next to Rind/Schwein/Geflügel (2 + 1 columns), Eigene Zerlegung in its own row', zeilen == [[2], [2, 1]], zeilen)
    oben = y.evaluate("[...document.querySelectorAll('.al-band')[1].querySelectorAll('.al-grp')].map(g => Math.round(g.getBoundingClientRect().top))")
    check('small offer: blocks of a row start level (placeholder for the section without a name)', len(set([oben[0], oben[-1]])) == 1 and y.locator('.al-st-leer').count() == 1, oben)
    y.screenshot(path=SH + '/angebotsliste-klein.png', full_page=True)
    y.close(); storage_write('angebot', doc)
    check('no page errors', not errs, errs[:3])
    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
