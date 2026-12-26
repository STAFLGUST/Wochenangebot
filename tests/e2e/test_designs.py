"""Testgruppe designs: Designs je Nutzer (Inhaber 07.12.2026) – Wahl am Konto (theme_save, Feld design), Fenster „Design wählen“
in der Seitenleiste, Wirkung auf Startseite und Modul (Farben, Schrift, Form), Hell/Dunkel-Knopf führt zu Standard bzw. Nacht
zurück, Druck in jedem Design unverändert, Kennungen in theme.js, lib/sitzung.php und designs.css stimmen überein."""
import glob
import json
import os
import re
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

from kunden_hilfe import Client, B
from umgebung import SH, storage_raw, storage_write

PW = 'Sicheres-Passwort-1'
res = []
fehler = []
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def lies(pfad):
    with open(os.path.join(WURZEL, pfad), encoding='utf-8') as f:
        return f.read()


# Hintergrund je Design (designs.css, Abschnitt 4): Zeichnung, Verlauf oder keiner
HINTERGRUND = {'standard': 'ohne', 'nacht': 'ohne', 'kontrast': 'ohne', 'cyber': 'verlauf', 'kontor': 'verlauf', 'duester': 'verlauf',
               'hafen': 'bild', 'hamburg': 'bild', 'reconquista': 'bild', 'tafel': 'bild'}
EINFACH = {**HINTERGRUND, 'duester': 'ohne'}   # „Einfache Darstellung“: Zeichnung, Raster und Linien bleiben, der Lichtschein von Düster entfällt
ZEICHNUNGEN = sorted(d for d, a in HINTERGRUND.items() if a == 'bild')


def hintergrund_art(d, wert):
    """Art des Hintergrundbilds am body; bei einer Zeichnung muss es die des Designs sein."""
    return ('bild' if f'designs/{d}.svg' in wert else 'fremdes bild') if 'url(' in wert else 'verlauf' if 'gradient' in wert else 'ohne'


# ── Kennungen an den drei Stellen gleich ──
js = re.findall(r"\{ id: '([a-z]+)', name:", lies('app/assets/theme.js'))
php = re.findall(r"'([a-z]+)'", re.search(r"const KONTO_DESIGNS = \[(.*?)\];", lies('app/api/lib/sitzung.php')).group(1))
css = lies('app/assets/designs.css')
check('theme.js: Standard und Nacht zuerst, danach die Designs des Servers in gleicher Reihenfolge; der Test kennt den Hintergrund jedes Designs', js[:2] == ['standard', 'nacht'] and js[2:] == php and php and sorted(HINTERGRUND) == sorted(js), (js, php))
check('designs.css: je Design ein Farbblock für Seite und Vorschau', all(f':root[data-design="{d}"], [data-design-vorschau="{d}"]' in css for d in php)
      and all(f'[data-design-vorschau="{d}"]' in css for d in ('standard', 'nacht')))
check('designs.css: alles außer den Schriften nur für den Bildschirm (Druck bleibt gleich)', css.count('@media screen {') == 1
      and not re.search(r'^(?!@font-face|/\*|\s|\}|@media screen).*\{', css.split('@media screen {')[0], re.M))
check('jede Schriftdatei aus designs.css liegt vor und steht im Herkunftsnachweis',
      all(os.path.exists(os.path.join(WURZEL, 'app/assets', f)) and os.path.basename(f) in lies('app/assets/fonts/HERKUNFT-Designschriften.toml') for f in re.findall(r'url\("(fonts/[^"]+)"\)', css)))
seiten = [p for p in ['dashboard/index.html', 'dashboard/abgemeldet.html', 'app/admin/index.html'] + [f'app/module/{m}/index.html' for m in sorted(os.listdir(os.path.join(WURZEL, 'app/module')))]
          if os.path.exists(os.path.join(WURZEL, p)) and 'rahmen.css' in lies(p)]
check('jede Seite mit dem Rahmen lädt designs.css als letztes Stylesheet', len(seiten) >= 13
      and all(re.findall(r'<link rel="stylesheet" href="([^"]+)">', lies(p))[-1].endswith('designs.css') for p in seiten), seiten)
check('Kundenseite und Druck laden designs.css nicht', 'designs.css' not in lies('app/index.html'))
def kontrast(schrift, grund, lagen):
    """Kontrast der Schrift gegen den Grund, über dem die Lagen (Farbe, Deckkraft) der Reihe nach liegen (Formel wie kontrast.js)."""
    for farbe, deck in lagen:
        grund = tuple(f * deck + g * (1 - deck) for f, g in zip(farbe, grund))
    a, b = (sum(w * ((v / 255 / 12.92) if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), c)) for c in (schrift, grund))
    return (max(a, b) + .05) / (min(a, b) + .05)


# Hintergrundmotive: eigene Strichzeichnungen. Beim Scrollen läuft Text, der auf dem Seitengrund steht, über die Zeichnung.
# Gefüllte Flächen sind dort Hintergrund des Texts: MOTIV nennt ihre Farben, kontrast.js misst jeden Text auch gegen sie.
# Striche sind dünn (unter 3 px) und zählen dort nicht als Fläche; damit sie nicht stören, bleibt der Nebentext des Designs
# (--r-leise) auch genau auf jedem Strich bei mindestens 4,5:1 – auf dem Grund allein und über jeder Fläche, die darunter
# liegen kann (Füllungen der Zeichnung, Lichtscheine aus designs.css). Dafür trägt jede Form Farbe und Deckkraft ausdrücklich.
# shortcut: Punkte, an denen sich zwei Striche kreuzen (wenige Pixel), sind nicht gerechnet – dafür müsste man die Zeichnung rendern.
motive = {os.path.basename(f)[:-4]: open(f, encoding='utf-8').read() for f in glob.glob(os.path.join(WURZEL, 'app/assets/designs/*.svg'))}
MOTIV, unklar, kraeftig = {}, [], []
for n, t in motive.items():
    regeln = ''.join(re.findall(rf':root\[data-design="{n}"\] body\.r \{{([^}}]*)\}}', css))   # Hintergrund des Designs (Abschnitt 4)
    flaechen = [(tuple(map(float, m[:3])), float(m[3])) for m in re.findall(r'rgba\(([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)\)', regeln)]
    farben = {k: tuple(bytes.fromhex(v)) for k, v in re.findall(r'--r-(grund|leise): #([0-9a-f]{6})', re.search(rf':root\[data-design="{n}"\], \[data-design-vorschau="{n}"\] \{{(.*?)\n\}}', css, re.S).group(1))}
    t = re.sub(r'<mask.*?</mask>', '', t, flags=re.S)   # Masken zeichnen nichts
    if re.search(r'<(?!/?(?:svg|g|path|filter|fe[A-Z]\w*)\b|!--)|\sstyle=', t): unklar.append((n, 'anderes Element als path oder style'))
    gruppe, striche = dict(re.findall(r'(stroke|fill)="([^"]+)"', (re.search(r'<g [^>]*>', t) or [''])[0])), []   # shortcut: höchstens eine Gruppe je Datei
    for form in re.findall(r'<path[^>]*>', t):
        a = dict(re.findall(r'([a-z-]+)="([^"]*)"', form))
        for art, ohne in (('fill', '#000000'), ('stroke', 'none')):   # ohne Angabe füllt SVG schwarz
            farbe = a.get(art, gruppe.get(art, ohne))
            if farbe == 'none': continue
            if not re.fullmatch(r'#[0-9a-f]{6}', farbe) or art + '-opacity' not in a or float(a.get('stroke-width', 1)) >= 3: unklar.append((n, form[:60])); continue
            lage = (tuple(bytes.fromhex(farbe[1:])), float(a[art + '-opacity']))
            if art == 'stroke': striche.append(lage)
            else: flaechen.append(lage); MOTIV.setdefault(n, []).append('rgba(%d, %d, %d, %s)' % (*lage[0], a['fill-opacity']))
    kraeftig += [(n, round(k, 2), s, f) for s in striche for f in [None] + flaechen if (k := kontrast(farben['leise'], farben['grund'], [f, s] if f else [s])) < 4.5]
check('je Design mit Zeichnung eine Datei: nur Pfade, jede Form mit Farbe und ausdrücklicher Deckkraft, Striche unter 3 px, ohne Skript und ohne fremde Adressen',
      sorted(motive) == ZEICHNUNGEN and not unklar and not [n for n, t in motive.items() if re.search(r'<script|href=|url\(\s*["\']?https?:', t)], unklar)
check('Zeichnungen blass: Nebentext bleibt auf jedem Strich bei mindestens 4,5:1, auch über Füllung oder Lichtschein', not kraeftig, kraeftig)
# Hell und Dunkel gibt es nur noch als Design (Inhaber 07.12.2026): keine Seite hat einen eigenen Knopf, nur theme.js setzt data-theme
skripte = [f for f in glob.glob(os.path.join(WURZEL, 'app/assets/*.js')) + glob.glob(os.path.join(WURZEL, 'app/module/*/*.js')) + glob.glob(os.path.join(WURZEL, 'dashboard/*.js'))
           if not f.endswith('theme.js')]
check('kein Hell/Dunkel-Knopf auf irgendeiner Seite', not [p for p in seiten + ['app/index.html'] if re.search(r'id="[a-z]+-theme"|data-act="theme"', lies(p))]
      and not [f for f in skripte if re.search(r"setAttribute\('data-theme'|dataset\.theme\s*=", open(f, encoding='utf-8').read())])
check('Seiten für Kunden sind fest hell (nur Standard)', all('<html lang="de" data-theme="light">' in lies(p) for p in
      ('app/index.html', 'app/datenschutz/index.html', 'app/impressum/index.html', 'app/kontakt/index.html')))
# Akzent, Nebentext und Fokus jedes Moduls müssen in der Ableitung stehen – sonst bleibt dort die Farbe des Standards
modulfarben = sorted({f'--{m[0]}-{m[1]}' for f in glob.glob(os.path.join(WURZEL, 'app/module/*/*.css'))
                      for m in re.findall(r'--([a-z]+)-(akzent(?:-ink)?|accent|muted|fokus|focus)\s*:', open(f, encoding='utf-8').read())})
ableitung = re.search(r'^:root\[data-design\]:not\(#_\) body \{\n(.*?)\n\}', css, re.S | re.M).group(1)
check('designs.css leitet Akzent, Nebentext und Fokus aller Module ab', modulfarben and all(v + ':' in ableitung for v in modulfarben), [v for v in modulfarben if v + ':' not in ableitung])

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

# Kennung, die diese Fassung nicht kennt (Stand einer neueren Fassung nach einem Rückfall, GR-006): gilt als Standard, bleibt gespeichert
nutzer = json.loads(storage_raw('nutzer').split('?>\n', 1)[-1])
for u in nutzer['users']:
    if u['username'] == 'erika': u['design'] = 'zukunft'
storage_write('nutzer', nutzer)
check('unbekannte Kennung am Konto: Status leer', E.call('status')[1]['user']['design'] == '')
E.call('theme_save', {'leiste': 'fest'})
bleibt = [u.get('design') for u in json.loads(storage_raw('nutzer').split('?>\n', 1)[-1])['users'] if u['username'] == 'erika']
check('… und bleibt beim Speichern anderer Einstellungen erhalten', bleibt == ['zukunft'], bleibt)

LAGE = """() => { const r = document.documentElement, c = (el, p) => getComputedStyle(el).getPropertyValue(p).trim(), q = (s) => document.querySelector(s);
  return { design: r.getAttribute('data-design') || '', thema: r.getAttribute('data-theme') || '', grund: c(document.body, 'background-color'),
    schrift: c(document.body, 'font-family').split(',')[0].replace(/"/g, ''), kopf: q('h1') ? c(q('h1'), 'font-family').split(',')[0].replace(/"/g, '') : '',
    kachel: q('.db-tile') ? c(q('.db-tile'), 'border-top-left-radius') : '', breit: document.documentElement.scrollWidth }; }"""
KONTO = "(w) => fetch((location.pathname.includes('/module/') ? '../../' : '../') + 'api/?action=status', {cache: 'no-store'}).then(r => r.json()).then(d => d.user.design === w.d && (w.t === null || d.user.theme === w.t))"


SEITEN = ['/' + p.removeprefix('app/').removesuffix('index.html') for p in seiten if p.endswith('/index.html')]   # jede Seite mit dem Rahmen
KONTRAST = lies('tests/e2e/kontrast.js')
OHNE_HOECHSTENS = 0   # Arten von Text auf einem Bild, die kontrast.js nicht messen kann (Verläufe misst es mit)
# Übergänge und Schriften fertig (Endlos-Animationen wie Ladekreisel werden nie fertig – nicht abwarten)
OHNE_BEWEGUNG = '*, *::before, *::after { transition: none !important; animation: none !important; }'   # Farben beim Umstellen sofort am Ziel
# Design ohne Neuladen und ohne Speichern umstellen – nur die Attribute, wie theme.js sie setzt (geprüft weiter unten gegen STAFL_THEME.design)
UMSTELLEN = """(d) => { const r = document.documentElement, e = STAFL_THEME.designs.find((x) => x.id === d);
  if (d === 'standard' || d === 'nacht') r.removeAttribute('data-design'); else r.setAttribute('data-design', d);
  r.setAttribute('data-theme', e.dunkel ? 'dark' : 'light'); return [r.getAttribute('data-design') || '', r.getAttribute('data-theme')]; }"""
RUHIG = "Promise.all(document.getAnimations().filter((a) => !a.effect || a.effect.getComputedTiming().iterations !== Infinity).map((a) => a.finished.catch(() => null))).then(() => document.fonts.ready).then(() => true)"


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

    # Hintergrund je Design (Inhaber 08.12.2026): Zeichnung oder Verlauf am body; Standard, Nacht und Kontrast ohne. In der
    # „Einfachen Darstellung“ bleiben Zeichnung, Raster und Zeilenlinien, die weichen Lichtscheine entfallen (app.css: keine
    # weichen Farbflächen für Remote-Desktop) – Düster hat dort also keinen. Die Darstellung steht danach wie vorher.
    BILD_AM_BODY = "(einfach) => { const r = document.documentElement, vorher = r.getAttribute('data-darstellung'); if (einfach) r.setAttribute('data-darstellung', 'einfach'); else r.removeAttribute('data-darstellung'); const b = getComputedStyle(document.body).backgroundImage; if (vorher) r.setAttribute('data-darstellung', vorher); else r.removeAttribute('data-darstellung'); return b; }"
    bilder = {}
    for d in HINTERGRUND:
        pg.evaluate(UMSTELLEN, d)
        bilder[d] = [pg.evaluate(BILD_AM_BODY, False), pg.evaluate(BILD_AM_BODY, True)]
    falsch = {d: [b[:70] for b in paar] for d, paar in bilder.items()
              if [hintergrund_art(d, b) for b in paar] != [HINTERGRUND[d], EINFACH[d]] or 'radial-gradient' in paar[1]}
    check('jedes Design hat seinen Hintergrund; „Einfache Darstellung“: Zeichnung, Raster und Linien bleiben, kein Lichtschein; Standard, Nacht und Kontrast ohne', not falsch, falsch)
    geliefert = pg.evaluate("""(bs) => Promise.all(bs.map((b) => fetch(b.match(/url\\(["']?([^"')]+)/)[1]).then((r) => [r.status, (r.headers.get('content-type') || '').split(';')[0]])))""",
                            [bilder[d][0] for d in ZEICHNUNGEN])
    check('die Zeichnungen werden vom eigenen Server geliefert', geliefert == [[200, 'image/svg+xml']] * len(ZEICHNUNGEN), geliefert)

    # Bildschirmfotos: Startseite in jedem Design
    pg.click('#r-design [data-design-zu]'); pg.wait_for_selector('#r-design', state='hidden')
    gesetzt = {}   # Attribute, die theme.js je Design setzt – Maßstab für das Umstellen ohne Neuladen weiter unten
    for d in php:
        pg.evaluate("(d) => window.STAFL_THEME.design(d)", d); pg.mouse.move(900, 700)
        gesetzt[d] = pg.evaluate("[document.documentElement.getAttribute('data-design') || '', document.documentElement.getAttribute('data-theme')]")
        pg.wait_for_function(KONTO, arg={'d': d, 't': None})   # je Wahl abwarten: Speicheraufrufe kommen sonst in beliebiger Reihenfolge an
        pg.wait_for_function("!document.querySelector('.r-app').classList.contains('r-auf')")
        pg.evaluate(RUHIG); pg.screenshot(path=SH + f'/designs-{d}.png')
    pg.evaluate("window.STAFL_THEME.design('cyber')")
    pg.wait_for_function(KONTO, arg={'d': 'cyber', 't': 'dark'})
    # Vorschau im Fenster erbt nichts vom gewählten Design (Hamburg: kursiv, Versalien)
    pg.evaluate("(d) => window.STAFL_THEME.design(d)", 'hamburg'); pg.wait_for_function(KONTO, arg={'d': 'hamburg', 't': 'light'})
    pg.hover('#r-leiste'); pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    stil = pg.evaluate("() => { const c = getComputedStyle(document.querySelector('[data-design-vorschau=\"kontor\"] .r-design-bild-karte')); return [c.fontStyle, c.textTransform]; }")
    check('Vorschau „Kontor“ bei gewähltem Hamburg: nicht kursiv, keine Versalien', stil == ['normal', 'none'], stil)
    suche = pg.evaluate("() => { const c = getComputedStyle(document.querySelector('.r-suche')); return [c.backgroundColor, c.color]; }")
    check('Hamburg: Suchknopf in der dunklen Seitenleiste dunkel mit heller Schrift', suche[0] == 'rgb(31, 36, 45)' and suche[1] != suche[0], suche)
    pg.click('#r-design [data-design-zu]'); pg.wait_for_selector('#r-design', state='hidden')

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
    adm = pg.evaluate("() => { const b = getComputedStyle(document.body), r = getComputedStyle(document.documentElement), v = (c, n) => c.getPropertyValue(n).trim(); const z = document.createElement('span'); z.className = 'ctl-ua-zahl'; document.body.appendChild(z); const zahl = getComputedStyle(z).backgroundColor; z.remove(); return { akzent: v(b, '--accent') === v(r, '--d-akz'), flaeche: v(b, '--surface') === v(r, '--r-flaeche'), text: v(b, '--text') === v(r, '--r-text'), zahl: zahl }; }")
    check('im Eingabebereich: Akzent, Flächen und Text des Designs gelten am body (nicht die Werte von Nacht)', pg.evaluate(LAGE)['design'] == 'cyber' and adm['akzent'] and adm['flaeche'] and adm['text'], adm)
    check('weiße Schrift auf Akzentfläche: im dunklen Design die dunklere Fläche', adm['zahl'] == 'rgb(8, 96, 112)', adm)
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-cyber-eingabe.png')

    # ── Druck: in jedem Design wie im Standard ──
    pg.emulate_media(media='print')
    druck = pg.evaluate("() => [getComputedStyle(document.documentElement).getPropertyValue('--r-grund').trim(), getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), getComputedStyle(document.body).fontFamily.split(',')[0].replace(/\"/g, '')]")
    check('Druck: Farben und Schrift des Standards trotz gewähltem Design', druck[0] == '#f6f4f1' and druck[1] != '#5cecff' and druck[2] == 'Geist', druck)
    pg.emulate_media(media='screen')

    # ── Hell und Dunkel nur noch als Design: „Standard“ führt aus einem dunklen Design zurück zum hellen Stand ──
    pg.goto(B + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    pg.hover('#r-leiste'); pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    waehlen(pg, 'standard'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'light'})
    lg = pg.evaluate(LAGE)
    check('„Standard“ aus einem dunklen Design: heller Standard, am Konto gespeichert', lg['design'] == '' and lg['thema'] == 'light' and lg['grund'] == std['grund'], lg)
    waehlen(pg, 'nacht'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'dark'})
    lg = pg.evaluate(LAGE)
    check('„Nacht“ ist der bisherige Nachtmodus (kein data-design, dunkel)', lg['design'] == '' and lg['thema'] == 'dark' and lg['schrift'] == 'Geist', lg)
    waehlen(pg, 'standard'); pg.wait_for_function(KONTO, arg={'d': '', 't': 'light'})
    pg.keyboard.press('Escape'); pg.wait_for_selector('#r-design', state='hidden')

    # ── unbekannte Kennung in diesem Browser (z. B. nach einem Rückfall auf eine ältere Fassung): Standard, kein Fehler ──
    pg.evaluate("localStorage.setItem('stafl.design', JSON.stringify('zukunft'))"); pg.reload(); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    check('unbekannte Kennung im Browser: kein data-design', pg.evaluate(LAGE)['design'] == '')

    # ── Jede Seite, jeder Reiter, jedes Design: das Design bleibt beim Seitenwechsel, und jeder Text ist lesbar (Inhaber 07.12.2026) ──
    # Gemessen wird die Schriftfarbe gegen die Fläche dahinter (kontrast.js, mindestens 4,5:1, große Schrift 3:1). Das Design
    # wird je Reiter ohne Neuladen umgestellt (nur die Attribute, wie theme.js sie setzt) – sonst dauerte der Lauf zu lange.
    A.call('theme_save', {'design': 'hamburg', 'theme': 'light'})
    alle = [d['id'] for d in pg.evaluate('STAFL_THEME.designs')]
    schwach, ohne, verloren, ausgelassen, abweichend, ohne_bild, reiter_gesamt = {}, set(), [], [], [], [], 0

    def messen(s, erste_ansicht=False):
        for d in alle:
            if pg.evaluate(UMSTELLEN, d) != gesetzt.get(d, ['', 'dark' if d == 'nacht' else 'light']): abweichend.append(d)
            if erste_ansicht and HINTERGRUND[d] != 'ohne' and hintergrund_art(d, pg.evaluate('getComputedStyle(document.body).backgroundImage')) != HINTERGRUND[d]: ohne_bild.append(f'{s} [{d}]')
            m = pg.evaluate(KONTRAST, MOTIV.get(d, []))
            ohne.update(f"{s} {a}" for a in m['ohne'])
            for f in m['funde']:
                schwach.setdefault(f"{s} {f['art']} [{d}]", (f['k'], f['farbe'], f['grund'], f['text']))

    # Bausteine, die ohne Daten nicht auf der Seite stehen (Marken, zurückgenommene Karten, Zähler): als Probe mit den Klassen des Moduls
    PROBEN = {
        '/module/leergut/': '<div class="lg-panel lg-glas"><span class="lg-chip gruen">keine</span><span class="lg-chip s-offen">Offen</span><span class="lg-plus">+12</span><span class="lg-minus">−7</span><table class="lg-tabelle"><thead><tr><th>Abgang<small>wir geben ab</small></th></tr></thead></table></div>',
        '/module/qs/': '<div class="qm-spalte blass"><h2>Wirksam <small>1</small></h2><span class="qm-sub">Ursache</span><span class="qm-chip">bis 31.03.2026</span></div><div class="qm-panel qm-glas"><span class="qm-chip gelb">Offen</span><i class="qm-pm abw">!</i>'
                       '<table class="qm-tabelle"><thead><tr><th>Monat<small>2026</small></th></tr></thead></table><div class="vf-systeme"><button type="button" class="vf-system aus"><b>Altes Archiv</b><span>außer Betrieb</span></button></div></div>',
        '/module/controlling/': '<div class="ctl-panel ctl-glas"><span class="ctl-ua-zahl">3</span><div class="ctl-seg klein"><button type="button" aria-pressed="false">Neu <span class="ctl-ua-nurzahl">1</span></button></div></div>',
        '/module/marketing/': '<div class="mkt-karte mkt-glas"><div class="mkt-kal-tag"><button type="button" class="mkt-chip st-idee"><time>10:00</time><span class="t">Reel</span><span class="k">In</span></button></div><p class="mkt-hinweis">KI-erzeugte Bilder kennzeichnen.</p></div>',
    }
    for s in SEITEN:
        # wie ein anderer Host (eigener Browser-Speicher je Subdomain): nichts gemerkt – das Design kommt allein vom Konto
        pg.evaluate("localStorage.removeItem('stafl.design'); localStorage.removeItem('wochenangebot.theme')")
        pg.goto(B + s)
        try:
            pg.wait_for_function("document.documentElement.getAttribute('data-design') === 'hamburg' && document.documentElement.getAttribute('data-theme') === 'light' && !!document.querySelector('.r-leiste a')", timeout=8000)
        except PlaywrightTimeout:
            verloren.append(s); continue
        pg.add_style_tag(content=OHNE_BEWEGUNG)
        pg.evaluate(RUHIG); messen(s, erste_ansicht=True)
        if s in PROBEN:
            pg.evaluate("(h) => { const p = document.createElement('div'); p.id = 'probe'; p.innerHTML = h; document.querySelector('.r-inhalt main, .r-inhalt').prepend(p); }", PROBEN[s])
            pg.evaluate(RUHIG); messen(s + ' Probe'); pg.evaluate("document.querySelector('#probe').remove()")
        reiter, i = pg.locator('[role="tab"]:visible'), 0
        while i < min(reiter.count(), 40):   # die Zahl ändert sich mit der Ansicht (Unterreiter kommen und gehen) – je Klick neu zählen
            try:
                reiter.nth(i).click(timeout=2000)
                reiter_gesamt += 1
                pg.evaluate(RUHIG); messen(s)
            except PlaywrightTimeout:
                ausgelassen.append(f'{s} Reiter {i}')
            i += 1
    # Aufgeklappte Seitenleiste: Name, Rolle und Gruppentitel stehen nur dort – in jedem Design lesbar, Name und Rolle je in einer Zeile.
    # Steht vor den Prüfungen weiter unten, weil messen() in „schwach“ schreibt.
    pg.goto(B + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile[data-modul]')
    pg.add_style_tag(content=OHNE_BEWEGUNG)
    pg.hover('#r-leiste'); pg.wait_for_selector('#r-nutzer-name', state='visible'); pg.evaluate(RUHIG)
    messen('Seitenleiste offen')
    umbrochen = []
    for d in alle:
        pg.evaluate(UMSTELLEN, d); pg.evaluate(RUHIG)   # die Schrift des Designs muss geladen sein, sonst misst man die Ersatzschrift
        zeilen = pg.evaluate("['#r-nutzer-name', '#r-rolle'].map((s) => { const e = document.querySelector(s); return Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight)); })")
        if zeilen != [1, 1]: umbrochen.append((d, zeilen))
        if d in ('reconquista', 'hamburg', 'standard'): pg.locator('#r-leiste').screenshot(path=SH + f'/designs-leiste-{d}.png')
    check('Seitenleiste unten: Name und Rolle passen in jedem Design in eine Zeile', not umbrochen, umbrochen)
    check('das gewählte Design gilt auf jeder Seite, auch ohne gemerkte Wahl im Browser (Startseite, Eingabebereich, alle Module)', not verloren, verloren)
    check('Umstellen im Test setzt dieselben Attribute wie STAFL_THEME.design', not abweichend, sorted(set(abweichend)))
    check('der Hintergrund des Designs kommt auf jeder Seite an (kein Modul setzt dem body einen eigenen)', not ohne_bild, ohne_bild[:12])
    check(f'jeder Reiter ließ sich öffnen ({reiter_gesamt} Reiter auf {len(SEITEN)} Seiten)', reiter_gesamt >= 40 and not ausgelassen, ausgelassen)
    check(f'jeder Text in jedem Design lesbar ({len(SEITEN)} Seiten, {reiter_gesamt} Reiter, {len(alle)} Designs)', not schwach, list(schwach.items())[:60])
    print('nicht messbar (Fläche ist Verlauf oder Bild):', len(ohne), sorted(ohne)[:40])
    with open(SH + '/designs-kontrast.json', 'w', encoding='utf-8') as f:   # alle Funde zum Nachlesen (in der CI als Artefakt)
        json.dump({'schwach': schwach, 'ohne': sorted(ohne)}, f, ensure_ascii=False, indent=1)
    check('nur wenige Stellen sind nicht messbar (Text auf Verlauf oder Bild)', len(ohne) <= OHNE_HOECHSTENS, len(ohne))
    pg.goto(B + '/module/hr/'); pg.wait_for_selector('#hr-app:not([hidden])')
    for d in ('kontor', 'reconquista'):   # angehobene Schrifthöhe: nichts ragt hinaus
        pg.evaluate(UMSTELLEN, d); pg.evaluate(RUHIG)
        check(f'HR in „{d}“: kein waagerechtes Scrollen', pg.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'))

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
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-hamburg-mobil.png')
    for d in ('kontor', 'tafel', 'hafen'):   # Hintergründe bei 390 px ansehen: Randlinie, Rind und Hafen neben dem Inhalt
        pg.evaluate(UMSTELLEN, d); pg.evaluate(RUHIG); pg.screenshot(path=SH + f'/designs-{d}-mobil.png')
    pg.evaluate(UMSTELLEN, 'hamburg')
    pg.click('#r-menue'); pg.wait_for_selector('#r-design-knopf', state='visible'); pg.evaluate(RUHIG)
    pg.screenshot(path=SH + '/designs-menue-mobil.png')
    check('390 px: geöffnetes Menü lesbar (Name, Rolle, „Design wählen“)', not pg.evaluate(KONTRAST)['funde'], pg.evaluate(KONTRAST)['funde'][:4])
    pg.click('#r-design-knopf'); pg.wait_for_selector('#r-design[open]')
    check('390 px: Fenster passt, Wahl antippbar (≥ 44 px)', pg.evaluate("document.documentElement.scrollWidth") <= 390
          and pg.evaluate("Math.min(...[...document.querySelectorAll('#r-design [data-design-wahl]')].map((b) => b.getBoundingClientRect().height))") >= 44)
    pg.evaluate(RUHIG); pg.screenshot(path=SH + '/designs-fenster-mobil.png')
    ctx.close()
    br.close()

check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
