#!/usr/bin/env python3
"""Protokoll-Prüfung, Teil auf dem Server (Inhaber 30.11.2026) – aufgerufen von deploy/protokoll-pruefen.sh.

Frage: Ist das Protokoll der Plattform nachträglich geändert worden? Die Anwendung kann das nicht selbst beantworten –
alles, was in ihren Daten steht (auch eine Prüfsumme je Eintrag), kann jemand mit Schreibzugriff auf die Daten neu
berechnen. Deshalb liegt der Vergleichsstand außerhalb: sicherungen/protokoll-anker.json (nur root, kein Container
erreicht den Ordner, Teil der externen Kopie der Datensicherung). Er hält je Monatsdokument den Abdruck jedes einzelnen
Eintrags fest; dieses Skript vergleicht Eintrag für Eintrag mit der Ausgabe von deploy/protokoll-pruefen.php („abdruck“).

    python3 deploy/protokoll_pruefen.py <pruefen|bestaetigen> <Ordner sicherungen> < Ausgabe von „abdruck“

Ausgabe: Zeile 1 „<Stufe> <Protokoll 0|1>“ (Stufe ok, gekuerzt, abweichung oder fehler; 1 = ins Protokoll der Anwendung
eintragen), Zeile 2 der Text. Ende 0 = keine Abweichung, 1 = Abweichung, 2 = nicht prüfbar (Stand bleibt). Dieselben
zwei Zeilen stehen mit Zeit in <Ordner>/protokoll-pruefung.txt (nur root – maßgeblich, die Anzeige in der Anwendung
könnte dort jemand überschreiben).

Regeln je Monatsdokument (was beim letzten Lauf da war, muss noch da sein – in derselben Reihenfolge, davor nichts Neues):
- Ein früherer Eintrag fehlt oder ist geändert → Abweichung. Ausnahme ist nur das Kürzen an der Größengrenze
  (protokoll_kuerzen): es verwirft die ältesten Kundenanmeldungen, dann die ältesten Kunden-Passwörter, dann die ältesten
  übrigen. Genau so fehlende Einträge in einem Dokument, das mindestens halb an einer Grenze ist und einen Größenvermerk
  trägt, sind ein Hinweis („gekuerzt“, nie „ok“) – jedes andere Fehlen ist eine Abweichung.
- Neue Einträge stehen hinter den früheren und tragen eine Zeit nach dem letzten Lauf (eine Stunde Spielraum), sonst
  Abweichung (eingeschoben bzw. rückdatiert).
- Abgeschlossene Monate ändern sich gar nicht mehr; ein Dokument eines aufbewahrten Monats darf nicht verschwinden und
  keines eines früheren Monats neu auftauchen; nicht lesbare Dokumente und solche künftiger Monate sind Abweichungen.
- Nicht festgehalten wird der letzte Eintrag eines laufenden Monats, solange audit() ihn fortschreiben darf (Zusammenfassen
  fortlaufender Bearbeitung, 30 Minuten; hier eine Stunde), und der Größenvermerk (wird fortgeschrieben).
Bei einer Abweichung bleibt der Stand dieses Dokuments stehen – sie wird bei jedem Lauf gemeldet, bis „bestaetigen“ den
jetzigen Stand festhält.

Grenzen der Aussage: Was zwischen zwei Läufen geschrieben und wieder entfernt wird, sieht die Prüfung nicht; ebenso wenig
erfundene neue Einträge mit jetziger Zeit. An der Größengrenze können die ältesten Einträge unbemerkt verdrängt werden
(Hinweis „gekuerzt“). Test: tests/deploy/test_protokoll_pruefen.sh."""
import collections
import json
import os
import re
import sys
import time

SPIEL = 3600          # Sekunden Spielraum für Zeiten (Zusammenfassen 30 Minuten, Uhr, Dauer eines Laufs)
NAME = r'(?:kunden)?protokoll/\d{4}-\d{2}'


class NichtPruefbar(Exception):
    pass


def monat(t, versatz=0):
    j, m = time.gmtime(t)[:2]
    return '%04d-%02d' % tuple(a + b for a, b in zip(divmod(j * 12 + m - 1 + versatz, 12), (0, 1)))


def lesen(zeilen):
    """Ausgabe von „abdruck“ → (Grenzen, {Dokument: {n, bytes, e: [(Abdruck, Zeit, Art)]}}, [nicht lesbar], künftige)"""
    if len(zeilen) < 2 or zeilen[-1] != 'ENDE' or not (k := re.fullmatch(r'K (\d+) (\d+) (\d+)', zeilen[0])):
        raise NichtPruefbar('Ausgabe aus dem Container fehlt oder ist unvollständig')
    doks, kaputt, kuenftig, d = {}, [], 0, None
    for z in zeilen[1:-1]:
        if m := re.fullmatch(r'D (%s) (\d+) (\d+)' % NAME, z):
            d = doks[m[1]] = {'n': int(m[2]), 'bytes': int(m[3]), 'e': []}
        elif d is not None and (m := re.fullmatch(r'E (?:([0-9a-f]{32}) (\d+) ([KPS])|- 0 V)', z)):
            d['e'].append((m[1], int(m[2]), m[3]) if m[1] else ('', 0, 'V'))
        elif m := re.fullmatch(r'X (%s)' % NAME, z):
            kaputt.append(m[1])
            d = None
        elif m := re.fullmatch(r'Z (\d+)', z):
            kuenftig = int(m[1])
        else:
            raise NichtPruefbar('unerwartete Zeile in der Ausgabe aus dem Container')
    if any(d['n'] != len(d['e']) for d in doks.values()):
        raise NichtPruefbar('Ausgabe aus dem Container ist unvollständig')
    return tuple(int(x) for x in k.groups()), doks, kaputt, kuenftig


def festhalten(dok, zu, jetzt):
    """Stand eines Dokuments: alle Einträge außer Größenvermerk und (laufender Monat) noch fortschreibbarem letzten Eintrag"""
    e = dok['e']
    if not zu and e and e[-1][2] != 'V' and jetzt - SPIEL < e[-1][1] <= jetzt + 300:
        e = e[:-1]
    return {'zu': zu, 't': jetzt, 'n': dok['n'], 'bytes': dok['bytes'], 'e': [fp + kl for fp, _, kl in e if kl != 'V']}


def vergleichen(alt, dok, grenzen):
    """Früherer Stand gegen das Dokument von jetzt → (Abweichungen, Hinweis)"""
    akt = [x for x in dok['e'] if x[2] != 'V']
    fehlt = collections.Counter(alt['e']) - collections.Counter(fp + kl for fp, _, kl in akt)
    weg = sum(fehlt.values())
    if alt['zu']:
        if weg or len(akt) != len(alt['e']) or [fp + kl for fp, _, kl in akt] != alt['e']:
            return ['abgeschlossener Monat verändert (%d frühere Einträge fehlen oder sind geändert, %d dazugekommen)'
                    % (weg, len(akt) - len(alt['e']) + weg)], ''
        return [], ''
    # Fehlendes muss genau das sein, was das Kürzen verwirft: je Art die ältesten, und eine Art erst, wenn die vorige leer ist
    erwartet, davor_leer = list(alt['e']), True
    for kl in 'KPS':
        frueher = [x for x in alt['e'] if x[-1] == kl]
        zahl = sum(n for x, n in fehlt.items() if x[-1] == kl)
        if zahl and (not davor_leer or collections.Counter(frueher[:zahl]) != collections.Counter({x: n for x, n in fehlt.items() if x[-1] == kl})):
            return ['%d frühere Einträge fehlen oder sind geändert' % weg], ''
        davor_leer = davor_leer and zahl == len(frueher)
        for x in frueher[:zahl]:
            erwartet.remove(x)   # entfernt das jeweils erste Vorkommen – gleiche Einträge sind nicht unterscheidbar
    ab = []
    if [fp + kl for fp, _, kl in akt[:len(erwartet)]] != erwartet:
        return ['Einträge vor früheren eingeschoben oder Reihenfolge geändert'], ''
    hinweis = ''
    if weg:
        halb = any(d['n'] * 2 >= grenzen[0] or d['bytes'] * 2 >= grenzen[1] for d in (alt, dok))
        if halb and any(x[2] == 'V' for x in dok['e']):
            hinweis = '%d älteste Einträge wegen der Größe entfernt' % weg
        else:
            ab.append('%d älteste Einträge fehlen, ohne dass das Dokument an der Größengrenze ist' % weg)
    if alte := sum(1 for _, t, _ in akt[len(erwartet):] if t < alt['t'] - SPIEL):
        ab.append('%d Einträge mit einer Zeit vor der letzten Prüfung dazugekommen' % alte)
    return ab, hinweis


def pruefen(stand, abdruck, jetzt):
    """→ (Stufe, Protokoll 0|1, Text, neuer Stand). stand = None: erster Lauf bzw. „bestaetigen“ (nichts zu vergleichen)."""
    grenzen, doks, kaputt, kuenftig = abdruck
    alt = stand['dokumente'] if stand else {}
    neu, ab, hinweise = {}, [], []
    for name in sorted(set(doks) | set(alt) | set(kaputt)):
        m = name[-7:]
        d, a, mein = doks.get(name), alt.get(name), []
        if d is None:
            if name in kaputt:
                mein.append('nicht lesbar')
            elif m >= monat(jetzt + 3 * SPIEL, -grenzen[2]):
                mein.append('Dokument fehlt')
            else:
                continue                      # Aufbewahrung abgelaufen: audit() hat es gelöscht
        else:
            if sum(1 for x in d['e'] if x[2] == 'V') > 1:
                mein.append('mehr als ein Größenvermerk')
            if a is not None:
                x, h = vergleichen(a, d, grenzen)
                mein += x
                if h:
                    hinweise.append(name + ': ' + h)
            elif stand:
                if m < monat(stand['t']):
                    mein.append('Dokument eines früheren Monats neu aufgetaucht')
                elif alte := sum(1 for _, t, kl in d['e'] if kl != 'V' and t < stand['t'] - SPIEL):
                    mein.append('neues Dokument mit %d Einträgen aus der Zeit vor der letzten Prüfung' % alte)
        if mein:
            ab.append(name + ': ' + ', '.join(mein))
            if a is not None:
                neu[name] = a                 # Stand bleibt stehen, bis „bestaetigen“ ihn ersetzt
        else:
            neu[name] = festhalten(d, m < monat(jetzt - SPIEL), jetzt)
    if kuenftig:
        ab.append('%d Dokumente künftiger Monate' % kuenftig)
    zahl = '%d Einträge in %d Monatsdokumenten' % (sum(d['n'] for d in doks.values()), len(doks))
    kurz = lambda liste: '; '.join(liste[:6]) + (' und %d weitere' % (len(liste) - 6) if len(liste) > 6 else '')
    if ab:
        stufe, prot, text = 'abweichung', 1, 'Abweichung – ' + kurz(ab)
    elif hinweise:   # ins Protokoll nur beim Wechsel: an der Grenze verdrängte sonst jeder Lauf mit seinem Eintrag den nächsten
        stufe, prot, text = 'gekuerzt', int((stand or {}).get('stufe') != 'gekuerzt'), kurz(hinweise) + ' – sonst keine Abweichung (' + zahl + ')'
    else:
        stufe, prot, text = 'ok', int(not stand), zahl + (' geprüft, keine Abweichung' if stand else ' festgehalten')
    return stufe, prot, text, {'v': 1, 't': jetzt, 'stufe': stufe, 'dokumente': neu}


def schreiben(pfad, text):
    """Nur für root lesbar und in einem Zug ersetzt"""
    tmp = pfad + '.tmp'
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_NOFOLLOW', 0), 0o600), 'w', encoding='utf-8') as f:
        f.write(text)
    os.chmod(tmp, 0o600)
    os.replace(tmp, pfad)


def main(argv):
    if len(argv) != 3 or argv[1] not in ('pruefen', 'bestaetigen'):
        print('Aufruf: protokoll_pruefen.py <pruefen|bestaetigen> <Ordner sicherungen> < Ausgabe von „abdruck“', file=sys.stderr)
        return 2
    datei, ergebnis = os.path.join(argv[2], 'protokoll-anker.json'), os.path.join(argv[2], 'protokoll-pruefung.txt')
    jetzt = int(time.time())
    try:
        abdruck = lesen(sys.stdin.read().splitlines())
        stand = None
        if argv[1] == 'pruefen' and os.path.lexists(datei):
            try:
                with open(datei, encoding='utf-8') as f:
                    stand = json.load(f)
                if stand.get('v') != 1 or not all(isinstance(d['e'], list) and isinstance(d['t'] + d['n'] + d['bytes'], int) and isinstance(d['zu'], bool)
                                                  for d in stand['dokumente'].values()) or not isinstance(stand['t'], int):
                    raise ValueError
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                raise NichtPruefbar('Stand sicherungen/protokoll-anker.json nicht lesbar – mit der externen Kopie vergleichen, dann „bestaetigen“')
        stufe, prot, text, neu = pruefen(stand, abdruck, jetzt)
        if argv[1] == 'bestaetigen':
            prot, text = 1, 'Stand bestätigt: ' + text
        schreiben(datei, json.dumps(neu, separators=(',', ':')) + '\n')
    except NichtPruefbar as x:
        stufe, prot, text = 'fehler', 0, 'nicht prüfbar: %s – Stand unverändert' % x
    kopf = '%s %d' % (stufe, prot)
    schreiben(ergebnis, '%s %s\n%s\n' % (time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(jetzt)), kopf, text))
    print(kopf)
    print(text)
    return {'abweichung': 1, 'fehler': 2}.get(stufe, 0)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
