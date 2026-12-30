"""Fenster (<dialog>) aller Seiten: Jedes geöffnete Fenster zeigt seinen Inhalt, bei 1280 und 390 px. Anlass: Im Container-Import und in der
Suche war der Inhalt in Safari auf fast nichts zusammengefallen (30.12.2026), in Chromium nicht.
Geöffnet wird jedes Fenster, das im Dokument steht; leere bekommen einen Beispielinhalt. Dazu die Suche (Strg+K).
WA_BROWSER=webkit,firefox (CI-Auftrag „Safari und Firefox“) prüft dasselbe dort, ohne Angabe Chromium. Nur erfundene Testdaten."""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from umgebung import BASE, REPO

sys.path.insert(0, os.path.join(REPO, 'tests', 'lernen'))
from aufzeichnen import anmelden

SEITEN = ['/', '/admin/', '/dashboard/', *sorted(f'/module/{p.parent.name}/' for p in Path(REPO, 'app/module').glob('*/index.html'))]
# Liefert (Zahl der Fenster, zusammengefallene). Zusammengefallen: Beispielinhalt von 420 px nicht zu sehen, oder ein Bereich zum Scrollen ist
# selbst fast ohne Höhe
MESSEN = '''async () => {
  const beispiel = '<div class="dlg-head"><h2>Titel</h2></div><div class="dlg-body"><div style="height:420px">Inhalt</div></div><div class="dlg-foot"><button class="btn">Speichern</button></div>', schlecht = [];
  const alle = [...document.querySelectorAll('dialog')];
  for (const d of alle) {
    for (const x of document.querySelectorAll('dialog[open]')) x.close();
    const innen = d.querySelector('form, .dlg, [id$=inhalt]') || d, leer = !d.textContent.trim() || !innen.children.length;
    if (leer) innen.innerHTML = beispiel;
    d.showModal();
    await new Promise((r) => { requestAnimationFrame(() => requestAnimationFrame(r)); });
    const eng = [...d.querySelectorAll('*')].filter((e) => { const s = getComputedStyle(e); return /auto|scroll/.test(s.overflowY) && e.clientHeight < 60 && e.scrollHeight > e.clientHeight + 40 && s.visibility !== 'hidden'; });
    const hoehe = Math.round(d.getBoundingClientRect().height);
    if (eng.length || (leer && hoehe < 420)) schlecht.push(`${d.id || d.className}: ${hoehe} px`);
  }
  return [alle.length, schlecht]; }'''
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:400]) if i and not c else ''))


with sync_playwright() as p:
    for browser in os.environ.get('WA_BROWSER', 'chromium').split(','):
        br = getattr(p, browser).launch()
        for breite in (1280, 390):
            k = br.new_context(viewport={'width': breite, 'height': 800}, locale='de-DE', timezone_id='Europe/Berlin')
            anmelden(k, BASE, 'admin', 'Sicheres-Passwort-1')
            for seite in SEITEN:
                pg = k.new_page()
                pg.goto(BASE + seite); pg.wait_for_function("document.body.innerText.trim().length > 40")   # aufgebaut; die Fenster stehen im Dokument
                zahl, schlecht = pg.evaluate(MESSEN)
                check(f'{browser} {breite}px {seite}: {zahl} Fenster zeigen ihren Inhalt', not schlecht, schlecht)
                pg.close()
            pg = k.new_page()
            pg.goto(BASE + '/dashboard/'); pg.wait_for_selector('#db-grid .db-tile')
            pg.keyboard.press('Control+k'); pg.wait_for_selector('.r-palette[open] .r-palette-treffer')
            liste = pg.evaluate("document.querySelector('.r-palette-liste').clientHeight")
            check(f'{browser} {breite}px: Suche (Strg+K) zeigt mehrere Treffer untereinander', liste > 200, f'{liste} px')
            k.close()
        br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
