#!/usr/bin/env python3
"""Übungen des Moduls Lernen (GR-112): lesen, prüfen, neu aufzeichnen.

    python3 werkzeuge/lernen.py pruefen       # Quellen, Rechte, Abdeckung und erzeugte Dateien (Teil von regeln.py pruefen)
    python3 werkzeuge/lernen.py aufzeichnen   # alle Übungen auf der Testumgebung durchspielen, geänderte neu schreiben
    python3 werkzeuge/lernen.py aufzeichnen --alle   # alle neu schreiben, z. B. nach Änderungen an tests/lernen/daten.py

Quelle: tests/lernen/uebungen/<modul>.toml (Felder: tests/lernen/LIESMICH.md) und die erfundenen Daten in tests/lernen/daten.py.
Erzeugt: app/module/lernen/uebungen/<kennung>.json (Schritte und Antworten des Servers) und app/module/lernen/verzeichnis.json."""
import json
import os
import pathlib
import re
import subprocess
import sys
import tomllib

WURZEL = pathlib.Path(__file__).resolve().parent.parent
QUELLE, ZIEL, VERZEICHNIS = "tests/lernen/uebungen", "app/module/lernen/uebungen", "app/module/lernen/verzeichnis.json"
PFLICHT = {"id", "titel", "ziel", "minuten", "rechte", "fassung", "seite", "wer", "merke", "schritt"}
FELDER = PFLICHT | {"modul", "nurAdmin", "handy", "pc", "bereich", "datei"}
ARTEN = {"info", "klick", "text", "datum", "wahl", "datei"}


def uebungen(wurzel: pathlib.Path = WURZEL) -> list[dict]:
    """Liefert alle Übungen aus den Quellen in fester Reihenfolge (Dateiname, dann Reihenfolge in der Datei)."""
    out = []
    for p in sorted((wurzel / QUELLE).glob("*.toml")):
        d = tomllib.loads(p.read_text(encoding="utf-8"))
        out += [{"modul": d.get("modul", p.stem), **u} for u in d.get("uebung", [])]
    return out


def anzeige(u: dict) -> dict:
    """Liefert den Teil einer Übung, den die Aufzeichnung unverändert aus der Quelle übernimmt."""
    return {"id": u["id"], "seite": u["seite"], "merke": u["merke"], "schritte": u["schritt"]}


def verzeichnis(liste: list[dict]) -> dict:
    """Liefert den Inhalt von verzeichnis.json: was Server und Übersicht über jede Übung wissen."""
    return {u["id"]: {"modul": u["modul"], "titel": u["titel"], "ziel": u["ziel"], "minuten": u["minuten"], "rechte": u["rechte"],
                      "nurAdmin": u.get("nurAdmin", False), "handy": u.get("handy", False), "pc": u.get("pc", False), "fassung": u["fassung"]} for u in liste}


def schreiben(pfad: pathlib.Path, inhalt: dict) -> None:
    pfad.write_text(json.dumps(inhalt, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def pruefen(wurzel: pathlib.Path, rechte: set[str], module: dict[str, bool]) -> list[str]:
    """Liefert Fehlertexte. rechte: alle Rechte der Plattform · module: Modul → braucht mindestens eine Übung"""
    fehler, liste, neu = [], [], "– bitte `python3 werkzeuge/lernen.py aufzeichnen` ausführen (GR-112)"
    for u in uebungen(wurzel):
        wo = f"Übung {u.get('id', '?')} ({QUELLE}/{u['modul']}.toml)"
        if PFLICHT - set(u) or set(u) - FELDER:
            fehler.append(f"{wo}: fehlende Felder {sorted(PFLICHT - set(u))}, unbekannte Felder {sorted(set(u) - FELDER)}")
            continue
        liste.append(u)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", u["id"]):
            fehler.append(f"{wo}: Kennung nur aus Kleinbuchstaben, Ziffern und Bindestrichen")
        if u["modul"] not in module:
            fehler.append(f"{wo}: Modul „{u['modul']}“ gibt es nicht")
        fehler += [f"{wo}: Recht „{r}“ gibt es nicht" for r in u["rechte"] if r not in rechte]
        for nr, s in enumerate(u["schritt"], 1):
            if s.get("art") not in ARTEN or not all(s.get(k) for k in ("ziel", "titel", "text")):
                fehler.append(f"{wo}, Schritt {nr}: art ({', '.join(sorted(ARTEN))}), ziel, titel und text angeben")
            if s.get("art") in ("text", "datum", "wahl") and not s.get("wert"):
                fehler.append(f"{wo}, Schritt {nr}: wert fehlt")
        datei = wurzel / ZIEL / f"{u['id']}.json"
        if not datei.is_file():
            fehler.append(f"{wo}: noch nicht aufgezeichnet {neu}")
        elif {k: v for k, v in json.loads(datei.read_text(encoding="utf-8")).items() if k in anzeige(u)} != anzeige(u):
            fehler.append(f"{wo}: Schritte geändert, Aufzeichnung veraltet {neu}")
    ids = [u["id"] for u in liste]
    fehler += [f"Übung „{i}“ gibt es mehrfach" for i in sorted({i for i in ids if ids.count(i) > 1})]
    fehler += [f"Modul {m} ist freigegeben, hat aber keine Übung ({QUELLE}/{m}.toml, GR-112)" for m, noetig in sorted(module.items()) if noetig and m not in {u["modul"] for u in liste}]
    fehler += [f"{ZIEL}/{p.name} gehört zu keiner Übung {neu}" for p in sorted((wurzel / ZIEL).glob("*.json")) if p.stem not in ids]
    v = wurzel / VERZEICHNIS
    if not v.is_file() or json.loads(v.read_text(encoding="utf-8")) != verzeichnis(liste):
        fehler.append(f"{VERZEICHNIS} passt nicht zu den Übungen {neu}")
    return fehler


if __name__ == "__main__":
    if sys.argv[1:] in (["aufzeichnen"], ["aufzeichnen", "--alle"]):
        lauf = lambda gruppe, **env: subprocess.run([sys.executable, str(WURZEL / "tests/run_e2e.py"), gruppe], env={**os.environ, "WA_RETRY": "0", **env}).returncode
        sys.exit(lauf("lernen_uebungen", WA_LERNEN_SCHREIBEN="alle" if "--alle" in sys.argv else "1") or lauf("lernen_spielen"))
    if sys.argv[1:] == ["pruefen"]:
        sys.exit(subprocess.run([sys.executable, str(WURZEL / "werkzeuge/regeln.py"), "pruefen"]).returncode)
    sys.exit(__doc__)
