"""Testgruppe designs: Designs je Nutzer (Inhaber 07.12.2026) – Wahl am Konto (theme_save, Feld design), Fenster „Design wählen“
in der Seitenleiste, Wirkung auf Startseite und Modul (Farben, Schrift, Form), Hell/Dunkel-Knopf führt zu Standard bzw. Nacht
zurück, Druck in jedem Design unverändert, Kennungen in theme.js, lib/sitzung.php und designs.css stimmen überein."""
import os
import re
import sys

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH

PW = 'Sicheres-Passwort-1'
res = []
fehler = []
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def lies(pfad):
    with open(os.path.join(WURZEL, pfad), encoding='utf-8') as f:
        return f.read()


# ── Kennungen an den drei Stellen gleich ──
js = re.findall(r"\{ id: '([a-z]+)', name:", lies('app/assets/theme.js'))
php = re.findall(r"'([a-z]+)'", re.search(r"const KONTO_DESIGNS = \[(.*?)\];", lies('app/api/lib/sitzung.php')).group(1))
css = lies('app/assets/designs.css')
check('theme.js: Standard und Nacht zuerst, danach die Designs des Servers in gleicher Reihenfolge', js[:2] == ['standard', 'nacht'] and js[2:] == php and len(php) == 8, (js, php))
check('designs.css: je Design ein Farbblock für Seite und Vorschau', all(f':root[data-design="{d}"], [data-design-vorschau="{d}"]' in css for d in php)
      and all(f'[data-design-vorschau="{d}"]' in css for d in ('standard', 'nacht')))
check('designs.css: alles außer den Schriften nur für den Bildschirm (Druck bleibt gleich)', css.count('@media screen {') == 1
      and not re.search(r'^(?!@font-face|/\*|\s|\}|@media screen).*\{', css.split('@media screen {')[0], re.M))
check('jede Schriftdatei aus designs.css liegt vor und steht im Herkunftsnachweis',
      all(os.path.exists(os.path.join(WURZEL, 'app/assets', f)) and os.path.basename(f) in lies('app/assets/fonts/HERKUNFT-Designschriften.toml') for f in re.findall(r'url\("(fonts/[^"]+)"\)', css)))
seiten = [p for p in ['dashboard/index.html', 'dashboard/abgemeldet.html', 'app/admin/index.html'] + [f'app/module/{m}/index.html' for m in sorted(os.listdir(os.path.join(WURZEL, 'app/module')))]
          if os.path.exists(os.path.join(WURZEL, p)) and 'rahmen.css' in lies(p)]
check('jede Seite mit dem Rahmen lädt designs.css als letztes Stylesheet', len(seiten) == 13
      and all(re.findall(r'<link rel="stylesheet" href="([^"]+)">', lies(p))[-1].endswith('designs.css') for p in seiten), seiten)
check('Kundenseite und Druck laden designs.css nicht', 'designs.css' not in lies('app/index.html'))

# ── Server ──
A = Client('198.51.100.2')
check('Administrator angemeldet', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
check('Status ohne Wahl: design leer', A.call('status')[1]['user']['design'] == '')
check('ohne Anmeldung 401', Client('198.51.100.9').call('theme_save', {'design': 'kontor'})[0] == 401)
check('unbekanntes Design 422', A.call('theme_save', {'design': 'neon'})[0] == 422 and A.call('theme_save', {'design': ['kontor']})[0] == 422
      and A.call('theme_save', {'design': 'standard'})[0] == 422)
check('jedes Design speicherbar und im Status', all(A.call('theme_save', {'design': d})[0] == 200 and A.call('status')[1]['user']['design'] == d for d in php))
check('Design und Hell/Dunkel in einem Aufruf', A.call('theme_save', {'design': 'cyber', 'theme': 'dark'})[0] == 200
      and {k: A.call('status')[1]['user'][k] for k in ('design', 'theme')} == {'design': 'cyber', 'theme': 'dark'})
check('leer = zurück zum Standard', A.call('theme_save', {'design': '', 'theme': 'light'})[0] == 200 and A.call('status')[1]['user']['design'] == '')
A.call('user_save', {'id': '', 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
E = Client('198.51.100.3'); E.call('login', {'username': 'erika', 'password': 'Editor-Zugang-77'})
check('Wahl gilt nur für das eigene Konto', E.call('theme_save', {'design': 'hafen'})[0] == 200 and A.call('status')[1]['user']['design'] == ''
      and E.call('status')[1]['user']['design'] == 'hafen')

LAGE = """() => { const r = document.documentElement, c = (el, p) => getComputedStyle(el).getPropertyValue(p).trim(), q = (s) => document.querySelector(s);
  return { design: r.getAttribute('data-design') || '', thema: r.getAttribute('data-theme') || '', grund: c(document.body, 'background-color'),
    schrift: c(document.body, 'font-family').split(',')[0].replace(/"/g, ''), kopf: q('h1') ? c(q('h1'), 'font-family').split(',')[0].replace(/"/g, '') : '',
    kachel: q('.db-tile') ? c(q('.db-tile'), 'border-top-left-radius') : '', breit: document.documentElement.scrollWidth }; }"""
KONTO = "(w) => fetch((location.pathname.includes('/module/') ? '../../' : '../') + 'api/?action=status', {cache: 'no-store'}).then(r => r.json()).then(d => d.user.design === w.d && (w.t === null || d.user.theme === w.t))"


RUHIG = "Promise.all(document.getAnimations().map((a) => a.finished.catch(() => null))).then(() => document.fonts.ready).then(() => true)"   # Übergänge und Schriften fertig


def waehlen(pg, d):
    pg.click(f'#r-design [data-design-wahl="{d}"]')
    pg.wait_for_function("(d) => document.querySelector(`#r-design [data-design-wahl='${d}']`).getAttribute('aria-pressed') === 'true'", arg=d)


with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}, color_scheme='light', extra_http_headers={'X-Forwarded-For': '198.51.100.2'}, locale='de-DE')
    pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
    pg.goto(B + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile[data-modul]'); pg.wait_for_selector('#r-design-knopf', state='attached')
    check('schmale Seitenleiste: „Design wählen“ erst in der aufgeklappten Leiste', pg.locator('#r-design-knopf').is_hidden())
    std = pg.evaluate(LAGE)
    check('ohne Wahl: Standard (kein data-design, Schrift Geist)', std['design'] == '' and std['schrift'] == 'Geist', std)

    # ── Fenster ──
    pg.hover('#r-leiste'); pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    check('Fenster zeigt zehn Designs, Standard ist gewählt', pg.locator('#r-design [data-design-wahl]').count() == 10
          and pg.get_attribute('#r-design [data-design-wahl="standard"]', 'aria-pressed') == 'true')
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-fenster.png')
    pg.mouse.click(5, 5)
    check('Klick daneben schließt das Fenster nicht', pg.locator('#r-design[open]').count() == 1)

    lagen = {}
    for d in php:
        waehlen(pg, d)
        pg.wait_for_function(KONTO, arg={'d': d, 't': None})
        pg.evaluate('document.fonts.ready')
        lagen[d] = pg.evaluate(LAGE)
    check('jedes Design setzt data-design und eine eigene Grundfarbe', all(lagen[d]['design'] == d for d in php) and len({lagen[d]['grund'] for d in php} | {std['grund']}) == 9, lagen)
    check('dunkle Designs schalten auf dunkel, helle auf hell', all(lagen[d]['thema'] == ('dark' if d in ('cyber', 'duester', 'tafel') else 'light') for d in php), lagen)
    check('eigene Schriften: Fließtext und Überschrift', lagen['kontor']['schrift'] == 'Source Sans 3' and lagen['kontor']['kopf'] == 'Source Serif 4'
          and lagen['cyber']['schrift'] == 'Chakra Petch' and lagen['hamburg']['kopf'] == 'Barlow Semi Condensed' and lagen['hafen']['schrift'] == 'IBM Plex Sans'
          and lagen['tafel']['kopf'] == 'Caveat' and lagen['reconquista']['kopf'] == 'Cinzel' and lagen['kontrast']['schrift'] == 'Atkinson Hyperlegible'
          and lagen['duester']['kopf'] == 'Space Grotesk', lagen)
    vor = pg.evaluate("(d) => { window.STAFL_THEME.design(d); return getComputedStyle(document.querySelector('.r-initialen'), '::before').borderTopLeftRadius; }", 'kontor')
    check('eckige Designs: auch Zierelemente (::before) ohne Rundung', vor == '0px', vor)
    check('eigene Formen: eckig, rund, schief', lagen['kontor']['kachel'] == '0px' and lagen['kontrast']['kachel'] == '0px' and lagen['duester']['kachel'] == '20px'
          and lagen['hafen']['kachel'] == '18px' and lagen['tafel']['kachel'].startswith('255px') and lagen['hamburg']['kachel'] == '4px', lagen)
    geladen = pg.evaluate("Promise.all(['600 16px \"Source Serif 4\"', '400 16px \"Chakra Petch\"', '700 16px Caveat', '700 16px Cinzel', '400 16px \"Atkinson Hyperlegible\"'].map((f) => document.fonts.load(f).then((r) => r.length)))")
    check('Schriftdateien werden vom eigenen Server geladen', all(n >= 1 for n in geladen), geladen)

    # Bildschirmfotos: Startseite in jedem Design
    pg.click('#r-design [data-design-zu]'); pg.wait_for_selector('#r-design', state='hidden')
    for d in php:
        pg.evaluate("(d) => window.STAFL_THEME.design(d)", d); pg.mouse.move(900, 700)
        pg.wait_for_function("!document.querySelector('.r-app').classList.contains('r-auf')")
        pg.evaluate(RUHIG); pg.screenshot(path=SH + f'/designs-{d}.png')
    pg.wait_for_function(KONTO, arg={'d': 'kontrast', 't': 'light'})

    # ── Wahl gilt nach dem Neuladen und im Modul ──
    pg.evaluate("(d) => window.STAFL_THEME.design(d)", 'reconquista'); pg.wait_for_function(KONTO, arg={'d': 'reconquista', 't': 'light'})
    pg.reload(); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    check('nach dem Neuladen: Design steht vor dem Zeichnen', pg.evaluate(LAGE)['design'] == 'reconquista')
    leiste = pg.evaluate("() => { const c = (s, p) => getComputedStyle(document.querySelector(s)).getPropertyValue(p); return [c('.r-leiste', 'background-color'), c('.r-leiste a.r-eintrag', 'color')]; }")
    check('Reconquista: purpurrote Seitenleiste mit heller Schrift', leiste == ['rgb(79, 15, 20)', 'rgb(243, 230, 200)'], leiste)
    pg.goto(B + '/module/crm/'); pg.wait_for_selector('.r-app.r-bereit')
    crm = pg.evaluate(LAGE)
    check('im Modul (CRM): dasselbe Design, Grundfarbe und Schrift', crm['design'] == 'reconquista' and crm['grund'] == 'rgb(239, 228, 204)' and crm['schrift'] == 'Alegreya Sans', crm)
    akz = pg.evaluate("getComputedStyle(document.body).getPropertyValue('--crm-akzent-ink').trim()")
    check('im Modul: Akzent des Moduls folgt dem Design (kein Bordeaux)', akz == '#8a1220', akz)
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-reconquista-crm.png')
    logo = pg.evaluate("getComputedStyle(document.querySelector('.r-leiste .r-logo')).filter")
    check('dunkle Seitenleiste im hellen Design: weißes Logo', 'invert' in logo, logo)
    pg.evaluate("(d) => window.STAFL_THEME.design(d)", 'cyber'); pg.wait_for_function(KONTO, arg={'d': 'cyber', 't': 'dark'})
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-cyber-crm.png')
    pg.goto(B + '/admin/'); pg.wait_for_selector('.r-app.r-bereit'); pg.wait_for_selector('tr[data-id], #screen-app:not([hidden])')
    check('im Eingabebereich: Design gilt, Knöpfe in dessen Farbe', pg.evaluate(LAGE)['design'] == 'cyber'
          and pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()") == '#5cecff')
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-cyber-eingabe.png')

    # ── Druck: in jedem Design wie im Standard ──
    pg.emulate_media(media='print')
    druck = pg.evaluate("() => [getComputedStyle(document.documentElement).getPropertyValue('--r-grund').trim(), getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), getComputedStyle(document.body).fontFamily.split(',')[0].replace(/\"/g, '')]")
    check('Druck: Farben und Schrift des Standards trotz gewähltem Design', druck[0] == '#f6f4f1' and druck[1] != '#5cecff' and druck[2] == 'Geist', druck)
    pg.emulate_media(media='screen')

    # ── Hell/Dunkel-Knopf führt aus einem Design zurück zu Standard bzw. Nacht ──
    pg.goto(B + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    pg.click('#db-theme'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'light'})
    lg = pg.evaluate(LAGE)
    check('Hell/Dunkel-Knopf im dunklen Design: zurück zum hellen Standard, am Konto gespeichert', lg['design'] == '' and lg['thema'] == 'light' and lg['grund'] == std['grund'], lg)
    pg.hover('#r-leiste'); pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    waehlen(pg, 'nacht'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'dark'})
    lg = pg.evaluate(LAGE)
    check('„Nacht“ ist der bisherige Nachtmodus (kein data-design, dunkel)', lg['design'] == '' and lg['thema'] == 'dark' and lg['schrift'] == 'Geist', lg)
    waehlen(pg, 'standard'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'light'})
    pg.keyboard.press('Escape'); pg.wait_for_selector('#r-design', state='hidden')

    # ── Handy; am Konto steht zum hellen Design „dunkel“ (z. B. über die Schnittstelle gesetzt): die Helligkeit des Designs gilt ──
    ctx.close()
    A.call('theme_save', {'design': 'hamburg', 'theme': 'dark'})
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, color_scheme='light', extra_http_headers={'X-Forwarded-For': '198.51.100.2'}, locale='de-DE')
    pg = ctx.new_page(); pg.on('pageerror', lambda e: fehler.append(str(e)))
    pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
    pg.fill('#au-user', 'admin'); pg.fill('#pw1', PW); pg.click('#auth-submit'); pg.wait_for_selector('#screen-auth', state='hidden')
    pg.goto(B + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    lg = pg.evaluate(LAGE)
    check('390 px: Design vom Konto übernommen (hell, wie das Design), kein waagerechtes Scrollen', lg['design'] == 'hamburg' and lg['thema'] == 'light' and lg['breit'] <= 390, lg)
    pg.screenshot(path=SH + '/designs-hamburg-mobil.png')
    pg.click('#r-menue'); pg.wait_for_selector('#r-design-knopf', state='visible'); pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    check('390 px: Fenster passt, Wahl antippbar (≥ 44 px)', pg.evaluate("document.documentElement.scrollWidth") <= 390
          and pg.evaluate("Math.min(...[...document.querySelectorAll('#r-design [data-design-wahl]')].map((b) => b.getBoundingClientRect().height))") >= 44)
    pg.screenshot(path=SH + '/designs-fenster-mobil.png')
    ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
