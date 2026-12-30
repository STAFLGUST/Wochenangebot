"""Modul Lernen: jede gespeicherte Übung auf der Lernseite durchspielen (GR-112), am PC von Hand und am Handy mit „Zeig es mir“.
WA_BROWSER=webkit,firefox (CI-Auftrag „Safari und Firefox“): von Hand auf dem iPhone (was es nur am PC gibt: am Mac) und in Firefox.
Geprüft je Übung: jedes Ziel ist zu sehen und bedienbar, das Ende wird erreicht, kein Fehler auf der Seite und keine Anfrage an
den Server – auch keine, die in der Aufzeichnung fehlt. Mit WA_SHOTS entsteht ein Bild je Schritt (rund 400 Stück)."""
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright
from umgebung import BASE, REPO, SH

sys.path[:0] = [REPO + '/tests/lernen', REPO + '/werkzeuge']
import aufzeichnen as auf
import lernen
from spielen import spielen

PC, HANDY = {'viewport': {'width': 1280, 'height': 800}}, {'viewport': {'width': 390, 'height': 800}, 'is_mobile': True, 'has_touch': True}
LAEUFE = {'chromium': [('PC', PC, True), ('Handy', HANDY, False)], 'webkit': [('Safari am iPhone', 'iPhone 14', True), ('Safari am Mac', PC, True)], 'firefox': [('Firefox am PC', PC, True)]}   # (Name, Gerät, von Hand)
BROWSER = os.environ.get('WA_BROWSER', 'chromium').split(',')
NUR = os.environ.get('WA_LERNEN_NUR', '').split()   # Anfang der Kennung, z. B. "hm-", zum schnellen Ausprobieren
FOTOS = Path(SH) / 'lernen' if 'WA_SHOTS' in os.environ else None
# Content-Security-Policy wie auf dem Server (dort aus app/.htaccess); der Testserver kennt kein .htaccess und kein https
CSP = re.search(r'Content-Security-Policy "([^"]+)"', (Path(REPO) / 'app/.htaccess').read_text(encoding='utf-8'))[1].replace('; upgrade-insecure-requests', '')


def mit_csp(route):
    a = route.fetch()
    route.fulfill(response=a, headers={**a.headers, 'content-security-policy': CSP, 'x-frame-options': 'SAMEORIGIN'})


def teil(auftraege):
    """Spielt mehrere Übungen in eigenen Browsern und liefert je Übung (Text, Fehler oder None)."""
    out, offen = [], {}
    with sync_playwright() as p:
        for u, browser, (name, geraet, von_hand) in auftraege:
            if browser not in offen: offen[browser] = getattr(p, browser).launch()
            geraet = {k: v for k, v in p.devices[geraet].items() if k != 'default_browser_type'} if isinstance(geraet, str) else geraet
            k = offen[browser].new_context(**geraet, locale='de-DE', timezone_id='Europe/Berlin')
            k.route(re.compile(r'/module/lernen/(fenster\.html)?$'), mit_csp)
            auf.anmelden(k, BASE, 'admin', 'Sicheres-Passwort-1')
            fotos = FOTOS / browser if FOTOS and browser != 'chromium' else FOTOS
            if fotos: fotos.mkdir(parents=True, exist_ok=True)
            out.append((f'{u["id"]}: durchgespielt, {name} ({"von Hand" if von_hand else "mit „Zeig es mir“"})', spielen(k.new_page(), BASE, u, von_hand, fotos, von_hand and geraet.get('has_touch', False))))
            k.close()
    return out


def noetig(u, browser, lauf):
    """Am Handy nur, was es dort gibt; Safari am Mac nur, was es am iPhone nicht gibt."""
    handy = lauf[1] is not PC
    return not u.get('pc') if handy else browser != 'webkit' or bool(u.get('pc'))


if __name__ == '__main__':
    alle = [(u, b, l) for b in BROWSER for l in LAEUFE[b] for u in lernen.uebungen() if noetig(u, b, l) and (not NUR or any(u['id'].startswith(n) for n in NUR))]
    with ProcessPoolExecutor(3) as pool:
        res = [r for l in pool.map(teil, [alle[i::3] for i in range(3)]) for r in l]
    for text, fehler in res:
        print(f'FAIL {text}  {fehler[:600]}' if fehler else f'PASS {text}')
    print(f'{sum(not f for _, f in res)}/{len(res)} passed')
    sys.exit(0 if res and not any(f for _, f in res) else 1)
