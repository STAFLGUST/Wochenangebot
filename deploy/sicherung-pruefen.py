"""Prüft eine entpackte Datensicherung: jede Datendatei muss gültiges JSON enthalten. Gibt die Anzahl fehlerhafter Dateien aus.

daten/ ist im Container beschreibbar: nur echte Dateien werden geöffnet. Sonderdateien (z. B. eine FIFO, deren Öffnen endlos
wartet) zählen als fehlerhaft; Verweise meldet dateien_sichern.py als nicht lesbar (nur Warnung)."""
import json, os, stat, sys, sqlite3
from pathlib import Path
from datenbank import validate

GUARD = "<?php http_response_code(404); exit; ?>\n"
bad = 0
for root, _, files in os.walk(sys.argv[1]):
    for name in files:
        if not name.endswith('.php') or name == 'index.php':
            continue
        pfad = os.path.join(root, name)
        art = os.lstat(pfad).st_mode
        if not stat.S_ISREG(art):
            bad += not stat.S_ISLNK(art)
            continue
        try:
            with open(pfad, encoding='utf-8') as fh:
                text = fh.read()
            if text.startswith(GUARD):
                text = text[len(GUARD):]
            json.loads(text)
        except Exception:
            bad += 1
root = Path(sys.argv[1])
if (root / '.sqlite-active').exists():
    try:
        uri = (root / '.sqlite/store.sqlite').resolve().as_uri() + '?mode=ro'
        with sqlite3.connect(uri, uri=True) as db:
            validate(db)
    except (OSError, ValueError, sqlite3.Error):
        bad += 1
print(bad)
