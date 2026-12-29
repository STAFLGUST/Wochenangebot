"""Modul Lernen: jede Übung einmal auf der echten Anwendung (GR-112, Auftrag des Inhabers 29.12.2026: „bei jedem Update muss die
ja auch geupdated werden“). Die Schritte laufen auf der echten Seite mit erfundenen Daten (tests/lernen/daten.py). Passt ein
Schritt nicht mehr oder liefert der Server andere Felder als in app/module/lernen/uebungen/, ist die Gruppe rot.
Der Testserver hat eine feste Uhr (tests/run_e2e.py, UHR). WA_LERNEN_SCHREIBEN=1 (werkzeuge/lernen.py aufzeichnen) schreibt
geänderte Aufzeichnungen neu, statt sie nur zu vergleichen. Ob sie sich durchspielen lassen, prüft die Gruppe lernen_spielen."""
import email.utils
import json
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from smtp_test import TestSmtp
from umgebung import BASE, REPO, SMTP_PORT, WORK

sys.path[:0] = [REPO + '/tests/lernen', REPO + '/werkzeuge']
import aufzeichnen as auf
import daten
import lernen

SCHREIBEN = os.environ.get('WA_LERNEN_SCHREIBEN', '')   # 1: nur geänderte Übungen · alle: auch unveränderte, z. B. nach neuen Daten
NUR = os.environ.get('WA_LERNEN_NUR', '').split()   # Anfang der Kennung, z. B. "hm-", zum schnellen Ausprobieren
REPO_ZIEL = Path(REPO) / lernen.ZIEL
SICHERUNG = Path(WORK) / 'lernen-daten'
res = []


def check(n, c, i=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)[:600]) if i and not c else ''), flush=True)


def ordner():
    return [Path(os.environ[k]) for k in ('UDATA', 'UINTERN') if os.path.isdir(os.environ.get(k, ''))]


def sichern():
    shutil.rmtree(SICHERUNG, ignore_errors=True)
    for n, o in enumerate(ordner()): shutil.copytree(o, SICHERUNG / str(n))


def zuruecksetzen():
    """Stellt den Betrieb wieder her: Jede Übung beginnt mit denselben Daten."""
    for n, o in enumerate(ordner()):
        for p in o.iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
        shutil.copytree(SICHERUNG / str(n), o, dirs_exist_ok=True)


smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
uebungen = [u for u in lernen.uebungen() if not NUR or any(u['id'].startswith(n) for n in NUR)]
daten.anlegen()
sichern()
uhr = email.utils.parsedate_to_datetime(urllib.request.urlopen(BASE + '/').headers['Date']).astimezone()
check('Testserver steht auf dem festen Tag', uhr.date() == daten.HEUTE, uhr)
versatz = int((uhr.timestamp() - time.time()) * 1000)
with sync_playwright() as p:
    br = p.chromium.launch()
    for u in uebungen:
        zuruecksetzen()
        datei = REPO_ZIEL / f'{u["id"]}.json'
        alt = json.loads(datei.read_text(encoding='utf-8')) if datei.is_file() else None
        try:
            neu = {**lernen.anzeige(u), **auf.aufzeichnen(br, BASE, u, daten.PASSWORT, versatz, alt)}
        except auf.Gescheitert as e:
            check(f'{u["id"]}: läuft auf der echten Anwendung', False, f'{e} – Schritt in {lernen.QUELLE}/{u["modul"]}.toml anpassen')
            continue
        anders = auf.vergleichen(alt, neu) if alt else 'fehlt'
        if SCHREIBEN and (SCHREIBEN == 'alle' or anders or {**alt, **lernen.anzeige(u)} != alt):   # unveränderte Übungen bleiben, wie sie sind
            datei.parent.mkdir(exist_ok=True)
            lernen.schreiben(datei, neu)
            check(f'{u["id"]}: neu aufgezeichnet, {datei.stat().st_size // 1024} KB ({anders or "Schritte oder Daten"})', True)
        else:
            check(f'{u["id"]}: läuft auf der echten Anwendung und passt zur Aufzeichnung', not anders, f'{anders} – bitte python3 werkzeuge/lernen.py aufzeichnen')
    if SCHREIBEN:
        alle = lernen.uebungen()
        lernen.schreiben(Path(REPO) / lernen.VERZEICHNIS, lernen.verzeichnis(alle))
        for f in REPO_ZIEL.glob('*.json'):
            if f.stem not in {u['id'] for u in alle}: f.unlink()

    br.close()

print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
