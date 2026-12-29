"""Modul Lernen: jede gespeicherte Übung auf der Lernseite durchspielen (GR-112), am PC von Hand und am Handy mit „Zeig es mir“.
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

NUR = os.environ.get('WA_LERNEN_NUR', '').split()   # Anfang der Kennung, z. B. "hm-", zum schnellen Ausprobieren
FOTOS = Path(SH) / 'lernen' if 'WA_SHOTS' in os.environ else None
# Content-Security-Policy wie auf dem Server (dort aus app/.htaccess); der Testserver kennt kein .htaccess und kein https
CSP = re.search(r'Content-Security-Policy "([^"]+)"', (Path(REPO) / 'app/.htaccess').read_text(encoding='utf-8'))[1].replace('; upgrade-insecure-requests', '')


def mit_csp(route):
    a = route.fetch()
    route.fulfill(response=a, headers={**a.headers, 'content-security-policy': CSP, 'x-frame-options': 'SAMEORIGIN'})


def teil(auftraege):
    """Spielt mehrere Übungen in einem eigenen Browser und liefert je Übung (Text, Fehler oder None)."""
    out = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        for u, breite in auftraege:
            schmal = breite < 960
            k = br.new_context(viewport={'width': breite, 'height': 800}, is_mobile=schmal, has_touch=schmal, locale='de-DE', timezone_id='Europe/Berlin')
            k.route(re.compile(r'/module/lernen/(fenster\.html)?$'), mit_csp)
            auf.anmelden(k, BASE, 'admin', 'Sicheres-Passwort-1')
            out.append((f'{u["id"]}: durchgespielt bei {breite} px ({"mit „Zeig es mir“" if schmal else "von Hand"})', spielen(k.new_page(), BASE, u, not schmal, FOTOS)))
            k.close()
        br.close()
    return out


if __name__ == '__main__':
    if FOTOS: FOTOS.mkdir(parents=True, exist_ok=True)
    alle = [(u, b) for b in (1280, 390) for u in lernen.uebungen() if (b > 960 or not u.get('pc')) and (not NUR or any(u['id'].startswith(n) for n in NUR))]
    with ProcessPoolExecutor(3) as pool:
        res = [r for l in pool.map(teil, [alle[i::3] for i in range(3)]) for r in l]
    for text, fehler in res:
        print(f'FAIL {text}  {fehler[:600]}' if fehler else f'PASS {text}')
    print(f'{sum(not f for _, f in res)}/{len(res)} passed')
    sys.exit(0 if res and not any(f for _, f in res) else 1)
