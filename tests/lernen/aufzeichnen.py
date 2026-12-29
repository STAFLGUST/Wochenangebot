"""Spielt eine Übung auf der echten Anwendung durch und merkt sich alle Antworten des Servers (Gruppe lernen_uebungen).

Vergleich mit dem Stand im Repository: nicht Wert für Wert (Kennungen und Uhrzeiten wechseln), sondern nach der Form – welche
Aktionen die Seite aufruft und welche Felder die Antworten haben. Ändert ein Modul das, muss neu aufgezeichnet werden (GR-112)."""
import base64
import datetime as dt
import json
import pathlib
import re
import time

DATEIEN = pathlib.Path(__file__).parent / 'dateien'
UHR = """(() => { const U = Date, plus = %d; window.Date = class extends U { constructor(...a) { if (a.length) super(...a); else super(U.now() + plus); }
  static now() { return U.now() + plus; } }; })();"""


class Gescheitert(Exception):
    """Ein Schritt ging nicht: Die Übung passt nicht mehr zum Modul."""


def anmelden(kontext, basis, benutzer, passwort):
    r = kontext.request
    csrf = r.get(basis + '/api/?action=status').json().get('csrf', '')
    a = r.post(basis + '/api/?action=login', data=json.dumps({'username': benutzer, 'password': passwort}),
               headers={'Content-Type': 'application/json', 'X-CSRF-Token': csrf})
    if a.status != 200:
        raise Gescheitert(f'Anmeldung {benutzer}: {a.status} {a.text()[:200]}')


def aufzeichnen(browser, basis, u, passwort, versatz_ms, alt=None, fotos=None):
    """Spielt die Übung u durch und liefert ihre Antworten. versatz_ms: Uhr des Testservers minus eigene Uhr · alt: gespeicherte
    Aufzeichnung; ihre Anfragen wartet der Lauf am Ende ab, auch wenn die Maschine gerade langsam ist"""
    handy, zeit = u.get('handy', False), dt.datetime.fromtimestamp(time.time() + versatz_ms / 1000).astimezone()
    k = browser.new_context(viewport={'width': 390 if handy else 1180, 'height': 780}, is_mobile=handy, has_touch=handy, locale='de-DE', timezone_id='Europe/Berlin')
    k.add_init_script(UHR % versatz_ms)
    anmelden(k, basis, u['wer'], passwort)
    seite, antworten, stand, fehler, netz = k.new_page(), [], [0], [], {'offen': 0, 'zuletzt': 0}
    seite.set_default_timeout(8000)
    seite.on('pageerror', lambda e: fehler.append(str(e)[:200]))

    def weiter(route):
        if '_ping' in route.request.url: return route.continue_()   # „bin noch da“: kommt nach der Uhr und gehört zu keinem Schritt
        netz['offen'] += 1
        try: beantworten(route)
        finally: netz['offen'] -= 1; netz['zuletzt'] = time.monotonic()

    def beantworten(route):
        anfrage = route.request
        e = {'a': re.search(r'[?&]action=(\w+)', anfrage.url)[1], 'q': anfrage.url[anfrage.url.index('?'):], 'z': stand[0]}
        if anfrage.method == 'POST':
            stand[0] += 1
            e['w'] = 1
            try: e['b'] = json.loads(anfrage.post_data or 'null', object_hook=lambda d: {x: '' if isinstance(w, str) and len(w) > 2000 else w for x, w in d.items()})   # ohne Fotos
            except ValueError: e['b'] = None
        a = route.fetch()
        e['s'], typ = a.status, a.headers.get('content-type', '').split(';')[0]
        antworten.append(e)
        if typ != 'application/json':
            e['r'], e['typ'] = base64.b64encode(a.body()).decode(), typ
            return route.fulfill(response=a)
        e['r'] = a.json()
        if e['a'] == 'status' and u.get('bereich') and e['r'].get('user'):   # der gemeinsame Eingabebereich zeigt sich wie auf der eigenen Adresse des Moduls
            e['r']['user'].update(zentral=True, bereich=u['bereich'], dashboard='#', twofa=True, modulzugang=True, modulName='')
        route.fulfill(response=a, json=e['r'])
    seite.route(re.compile(r'[?&]action='), weiter)
    try:
        seite.goto(basis + '/' + u['seite'])
        if not handy: seite.mouse.move(700, 770)   # nicht über der Seitenleiste
        ruhe(seite, netz)
        for nr, s in enumerate(u['schritt'], 1):
            ziel = seite.locator(s['ziel']).filter(visible=True).first
            try:
                ziel.wait_for()
                if fotos: seite.screenshot(path=str(fotos / f'{u["id"]}-{nr:02}.png'))
                if s['art'] == 'klick': ziel.click()
                elif s['art'] == 'datei': ziel.locator('input[type=file]').last.set_input_files(str(DATEIEN / u['datei']))
                elif s['art'] in ('text', 'datum'): ziel.fill(s['wert']); ziel.press('Tab')
                elif s['art'] == 'wahl': ziel.select_option(label=s['wert'])
                ruhe(seite, netz)
            except Exception as ex:
                if fotos: seite.screenshot(path=str(fotos / f'{u["id"]}-fehler.png'))
                raise Gescheitert(f'Schritt {nr} „{s["titel"]}“ ({s["ziel"]}): {str(ex).splitlines()[0]}') from ex
        ruhe(seite, netz, 1.2 if u['seite'].startswith('admin/') else .3)   # der Eingabebereich speichert Entwürfe mit Verzögerung
        ende = time.monotonic() + 8
        while alt and set(je_aktion(alt)) - set(je_aktion({'antworten': antworten})) and time.monotonic() < ende: seite.wait_for_timeout(100)
        schlecht = [f'{e["a"]} {e["s"]} {str(e["r"].get("error"))[:120]}' for e in antworten if e['s'] >= 400 and isinstance(e['r'], dict)]
        if schlecht or fehler: raise Gescheitert(f'Der Server lehnt ab oder die Seite hat Fehler: {schlecht + fehler}')
    finally:
        seite.unroute_all(behavior='ignoreErrors')   # was die Seite jetzt noch fragt, gehört nicht mehr zur Übung
        k.close()
    for e in antworten:
        if not e.get('typ') and 'csrf' in e['r']: e['r']['csrf'] = 'uebung'
    d = {'zeit': zeit.isoformat(timespec='seconds'), 'antworten': antworten}
    if u.get('datei'):
        d['datei'] = {'name': u['datei'], 'inhalt': base64.b64encode((DATEIEN / u['datei']).read_bytes()).decode()}
    return d


def ruhe(seite, netz, still=.3):
    """Wartet, bis keine Anfrage mehr läuft und still Sekunden lang keine neue kam. netz: laufende Anfragen und Zeitpunkt der
    letzten Antwort. Höchstens 8 Sekunden: Manche Seite fragt laufend nach."""
    seite.evaluate('() => new Promise((r) => requestAnimationFrame(() => setTimeout(r)))')   # die Seite hat den Schritt verarbeitet
    ab = time.monotonic()
    while time.monotonic() < ab + 8 and (netz['offen'] or time.monotonic() < max(ab, netz['zuletzt']) + still):
        seite.wait_for_timeout(50)


# ---------- Vergleich ----------
JE_NACH_TRENNUNG = {'emailMaske'}   # liefert der Server nur bei getrennten Daten (ADR-007, app/api/lib/kunden.php); die Seiten zeigen es nicht


def form(x):
    """Liefert den Aufbau eines Werts: Felder und Arten, ohne die Werte selbst."""
    if isinstance(x, dict):
        # Verzeichnisse mit wechselnden Kennungen als Schlüssel zählen wie eine Liste
        if x and all(re.fullmatch(r'[a-z]?[0-9a-f]{8,}|\d[\d.-]*', str(k)) for k in x): return form(list(x.values()))
        return {k: form(v) for k, v in x.items() if k not in JE_NACH_TRENNUNG}
    if isinstance(x, list):
        g = None
        for e in x: g = vereinen(g, form(e))
        return [g]
    return None if x is None else 'zahl' if isinstance(x, (int, float)) and not isinstance(x, bool) else type(x).__name__


def vereinen(a, b):
    if a is None or b is None: return a if b is None else b
    if isinstance(a, dict) and isinstance(b, dict): return {k: vereinen(a.get(k), b.get(k)) for k in {**a, **b}}
    if isinstance(a, list) and isinstance(b, list): return [vereinen(a[0], b[0])]
    return a


def unterschied(a, b, wo=''):
    """Liefert die erste Abweichung der Form a (heute) von b (Aufzeichnung) als Text oder None. Leere Werte passen zu allem."""
    if a is None or b is None: return None
    if type(a) is not type(b) or (isinstance(a, str) and a != b): return f'{wo}: {a if isinstance(a, str) else type(a).__name__} statt {b if isinstance(b, str) else type(b).__name__}'
    if isinstance(a, list): return unterschied(a[0], b[0], wo + '[]')
    if isinstance(a, dict):
        for k in {**a, **b}:
            if k not in a: return f'{wo}.{k} fehlt'
            if k not in b: return f'{wo}.{k} ist neu'
            if t := unterschied(a[k], b[k], f'{wo}.{k}'): return t
    return None


def je_aktion(d):
    out = {}
    for e in d['antworten']:
        s = (e['a'], bool(e.get('w')))
        out[s] = vereinen(out.get(s), form(e['r']) if not e.get('typ') else 'datei')
    return out


def vergleichen(alt, neu):
    """Liefert die erste Abweichung zwischen gespeicherter und frischer Aufzeichnung oder None."""
    a, b = je_aktion(alt), je_aktion(neu)
    if set(a) != set(b): return f'andere Anfragen: {sorted(x for x, _ in set(a) ^ set(b))}'
    return next((t for s in a if (t := unterschied(b[s], a[s], s[0]))), None)
