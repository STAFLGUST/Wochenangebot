"""Gemeinsame Hilfe der Tests für den Eingabebereich: Anfragen anhalten, um zu prüfen, was während des Wartens geschieht."""


def halten(page, aktion):
    """Anfragen einer Aktion anhalten. Rückgabe (da, los): da() wartet, bis eine angehalten ist, los() schickt sie ab."""
    offen, muster = [], f'**/api/?action={aktion}'
    page.route(muster, lambda r: offen.append(r))

    def da():
        for _ in range(200):
            if offen:
                return
            page.wait_for_timeout(50)
        raise AssertionError('keine Anfrage: ' + aktion)

    def los():
        for r in offen:
            r.continue_()
        page.unroute(muster)
    return da, los


def klick_auf(page, stelle):
    """Klick mit der Maus auf die Mitte des Elements, auch wenn es gerade gesperrt ist (Playwrights click() wartete darauf)."""
    b = stelle.bounding_box()
    page.mouse.click(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
