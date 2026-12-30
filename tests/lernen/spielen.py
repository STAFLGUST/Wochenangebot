"""Spielt eine aufgezeichnete Übung auf der Seite des Moduls Lernen durch, wie ein Mitarbeiter (Gruppe lernen_spielen)."""
KLICK, TITEL = '[data-tu={}]:not([disabled])', '''t => { const e = document.querySelector(innerWidth < 960 ? '.ln-kartekopf b' : '#ln-schritte .jetzt > b'); return !!e && e.textContent === t }'''


def spielen(seite, basis, u, von_hand, fotos=None, finger=False):
    """Spielt die Übung u durch und liefert None oder den Fehler. von_hand: selbst klicken und tippen statt „Zeig es mir“ · finger: antippen statt klicken"""
    druecken = lambda e: e.tap() if finger else e.click()
    fehler, breite, nr = [], seite.viewport_size['width'], 0

    def anfrage(a):
        # Das Fenster der Übung fragt nie den Server; nur die Lernseite selbst liest und meldet ihren Stand
        if 'action=' in a.url and 'action=lernen_' not in a.url and (a.frame.parent_frame or 'action=status' not in a.url and 'action=module_status' not in a.url):
            fehler.append('Anfrage an den Server: ' + a.url[-90:])
    seite.on('request', anfrage)
    seite.on('console', lambda m: fehler.append(m.text) if m.text.startswith('Übung:') or 'Content Security Policy' in m.text else None)
    seite.on('pageerror', lambda e: fehler.append('Fehler auf der Seite: ' + str(e)[:200]))
    seite.set_default_timeout(10000)
    tu = lambda was: druecken(seite.locator(KLICK.format(was)).filter(visible=True).first)
    try:
        seite.goto(f'{basis}/module/lernen/#uebung-{u["id"]}')
        for nr, s in enumerate(u['schritt'], 1):
            seite.wait_for_function(TITEL, arg=s['titel'])
            seite.wait_for_selector('#ln-licht.an')
            if fotos:
                seite.wait_for_timeout(500)   # nur fürs Bild: Lichtkegel fertig verschoben
                seite.screenshot(path=str(fotos / f'{u["id"]}-{breite}-{nr:02}.png'))
            ziel = seite.frame_locator('#ln-geraet iframe').locator(s['ziel']).filter(visible=True).first
            if s['art'] == 'info':
                tu('weiter')
            elif not von_hand or s['art'] in ('datei', 'wahl'):   # Dateiauswahl und Auswahlliste gehören dem Browser
                tu('zeigen')
            elif s['art'] == 'klick':
                druecken(ziel)
            else:
                ziel.fill(s['wert'] if s.get('genau') else 'Eigener Text')
                if not s.get('genau'): tu('weiter')
        seite.wait_for_selector('.ln-ende h2 >> visible=true')
        if fotos: seite.wait_for_timeout(500); seite.screenshot(path=str(fotos / f'{u["id"]}-{breite}-ende.png'))
    except Exception as e:
        if fotos: seite.screenshot(path=str(fotos / f'{u["id"]}-{breite}-fehler.png'))
        fehler.append(f'Schritt {nr} „{u["schritt"][max(0, nr - 1)]["titel"]}“: {str(e).splitlines()[0]}')
    return '; '.join(dict.fromkeys(fehler)) or None
