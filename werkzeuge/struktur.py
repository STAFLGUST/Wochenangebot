#!/usr/bin/env python3
"""Findet Werte im Code, die in Stammdaten oder zentrale Einstellungen gehören könnten.

struktur.py suchen --ziel .                            Bestandsaufnahme des ganzen Projekts
struktur.py suchen --ziel . --basis origin/main        Nur neue oder geänderte Zeilen
struktur.py suchen --ziel . --basis origin/main --streng   Wie oben, Ende mit Code 1 bei offenen Treffern (für die CI)
struktur.py register --ziel .                          Prüft das Stammdaten-Register

Ein Treffer ist ein Hinweis, kein Fehler. Bewusst feste Werte stehen mit Grund als [[ausnahme]] in
regeln/stammdaten.toml (GR-114). Kopie aus dem Skill programmstruktur: dort ändern, dann hierher übernehmen.
"""
import argparse
import json
import re
import signal
import subprocess
import sys
import tomllib
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

REGISTER = ("regeln/stammdaten.toml", "portal/regeln/stammdaten.toml", "docs/stammdaten.toml", "regeln/datenverantwortung.toml")
ENDUNGEN = {".php", ".phtml", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".py", ".html", ".twig", ".swift", ".rb", ".go", ".java", ".cs"}
AUSSEN = re.compile(r"(^|/)(vendor|node_modules|\.git|dist|build|\.venv|venv|tests?|fixtures|golden|docs|migrations?|migrationen|"
                    r"erzeugt|generated|demo|beispiele?|uebungen)/|\.min\.js$|\.dat\.php$|(^|/)(test_|conftest)|(test|spec|demo)\.\w+$|(^|/)demo\.")
ERZEUGT = re.compile(r"(automatisch|maschinell) erzeugt|nicht von hand|generated (by|file)|do not edit|erzeugt von werkzeuge", re.I)

TECHNIK = set("max maximum byte bytes zeichen laenge length size groesse timeout sekunden seconds ms cache puffer buffer retry port header "
              "regex muster farbe farben color colors css icon symbol spalte spalten feld felder field fields keys stil breite breiten hoehe "
              "version schema pfad path hash sql query limit seite seiten eintraege liste zeile zeilen versuche nachkommastellen fraction digits "
              "columns logged rang rank reihe praefix prefix suffix codes zeitzone zone host hosts mime types trail import schnappschuss views kopf "
              "param pdf worte syn preview vorschau".split())
SCHUTZ = set("abwehr fw firewall sperre sperren login logins session sitzung ksess token passwort password pw passkey protokoll audit geo geraet "
             "geraete integritaet viren virus sicherheit security notfall bereit bereitschaft konten anmeldung anmeldeort bericht sec koeder "
             "server abruf postausgang upload confirm".split())
ZUSTAND = set("status phase phasen state states modus mode modi rolle rollen role roles stufe stufen typ typen type art arten kind kinds "
              "ergebnis zustaende zeitraeume dimensionen berichte severity label labels".split())
FACHLISTE = set("kategorie kategorien category categories gruppe gruppen group groups kunde kunden kundengruppe kundengruppen customer customers "
                "lieferant lieferanten supplier artikel einheit einheiten unit units produkt produkte produktwelten sortiment warengruppe "
                "warengruppen lager ort orte standort standorte land laender country versandart versandarten zahlungsart zahlungsarten "
                "abteilung abteilungen anrede anreden marke marken kanal kanaele vertreter herkunft zustand conditions waehrung waehrungen "
                "currencies currency fleischart fleischarten partner bank banken feiertag feiertage firma firmen bereich bereiche werk werke "
                "maerkte markt grund gruende rechtsform rechtsformen nebenkosten fuss briefkopf absender signatur".split())
FACHZAHL = set("tage tagen days wochen weeks monate months jahre years frist fristen vorlauf satz saetze steuersatz rate rates prozent percent "
               "preis preise price kosten fee gebuehr aufschlag rabatt skonto mwst ust steuer tax zins zinsen interest schwelle schwellen "
               "threshold grenzwert gueltig gueltigkeit notice stale reminder mahn mahnung bonus provision pauschale mindestbestellwert "
               "bestellschluss uebertrag verfall".split())
# Zusammengesetzte Wörter wie Lagerorte oder Lieferfrist erkennt das Skript an der Endung.
FACHLISTE_ENDE = re.compile(r"(gruppen?|kategorien?|(?<!w)orte|einheiten|gruende|laender|maerkte|abteilungen|kanaele|marken)$")
FACHZAHL_ENDE = re.compile(r"(frist|fristen|tage|monate|preis|preise|kosten|gebuehr|pauschale|zinsen|zinssatz|steuersatz|prozent|rabatt)$")

GEWICHT = {"kontakt": "hoch", "sonderfall": "hoch", "doppelt": "hoch", "fachwert": "mittel", "auswahlliste": "mittel", "textvorlage": "mittel",
           "browserspeicher": "niedrig", "pflegeort": "info"}
TITEL = {"kontakt": "Firmen- und Kontaktangaben im Code", "sonderfall": "Feste Nummern oder Namen einzelner Kunden, Gruppen, Artikel",
         "doppelt": "Dieselbe Liste an mehreren Stellen", "fachwert": "Fachliche Zahlen (Fristen, Sätze, Schwellen)",
         "auswahlliste": "Fachliche Auswahllisten", "textvorlage": "Brief- und Mailtexte im Code",
         "browserspeicher": "Werte nur im Browser gespeichert", "pflegeort": "Seiten mit eigenen Einstellungen"}

KONSTANTE = re.compile(
    r"^[ \t]*(?:(?:export|public|private|protected|internal|final|static|readonly)[ \t]+)*"
    r"(?:(?:const|let|var|val)[ \t]+(?P<js>[A-Za-z_$][\w$]*)|define\([ \t]*['\"](?P<php>\w+)['\"][ \t]*,|(?P<gross>(?<![ \t])_?[A-ZÄÖÜ][A-ZÄÖÜ0-9_]{3,}))"
    r"[ \t]*(?::[^=\n]+?)?[ \t]*=?[ \t]*(?P<wert>[^\n]*)", re.M)
TEXTE = re.compile(r"'((?:\\.|[^'\\\n])*)'|\"((?:\\.|[^\"\\\n])*)\"")
ZAHL = re.compile(r"^(?:Decimal\()?['\"]?-?\d[\d_]*(?:[.,]\d+)?(?:['\"]?\))?['\"]?(?:\s*\*\s*\d+)*\s*[;,)]?\s*(?:(?://|#|/\*).*)?$")
MENSCHLICH = re.compile(r"^[A-ZÄÖÜ][\wäöüÄÖÜß.&/,()\- ]{2,}$|^[a-zäöü]{3,}$")
MAIL = re.compile(r"[\w.+-]{2,}@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,10}\b")
KONTAKT = re.compile(r"(?:Tel(?:efon|\.)?|Telefax|Fax|Mobil)[^\d\n<]{0,12}[(+\d][\d ()/+\-]{6,}\d|\bHRB?\s?\d{3,}|\bDE ?\d{9}\b|\bDE\d{2}(?: ?\d{4}){4} ?\d{2}\b")
PLATZHALTER = re.compile(r"placeholder|platzhalter|z\. ?B\.|example\.|beispiel|muster|DE123456789|000 ?000|1234567|@param|noreply@localhost", re.I)
VERGLEICH = re.compile(r"(?i:kunde|kd|artikel|lieferant|gruppe|vertreter|firma|partner|markt|nutzer|user|benutzer)\w*(?:\[['\"]\w+['\"]\]|\.\w+|->\w+)?['\"\]]*"
                       r"\s*(?:===?|!==?)\s*['\"](?P<wert>\d{2,}|[A-ZÄÖÜ][a-zäöüß]{3,}[^'\"]*)['\"]")
PFLEGE = re.compile(r"role=[\"']tab[\"'][^>]*data-\w+=[\"']einstellungen|<h[1-3][^>]*>\s*(?:Einstellungen|Stammdaten)|^\s*@\w*(?:page|route)\w*\([\"']/?einstellungen", re.I)
KALENDER = set("Januar Februar März April Mai Juni Juli August September Oktober November Dezember Jan Feb Mär Apr Jun Jul Aug Sep Okt Nov Dez "
               "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag Mo Di Mi Do Fr Sa So".split())
BRIEF = re.compile(r"Sehr geehrte|Mit freundlichen Gr|Freundliche Grüße|Kind regards|Yours sincerely")
KOMMENTAR = re.compile(r"^\s*(//|#(?!\[)|\*|/\*|<!--|\"\"\"|''')")


@dataclass
class Treffer:
    art: str
    pfad: str
    zeile: int
    name: str
    auszug: str
    hinweis: str = ""
    entschieden: str = ""

    @property
    def gewicht(self):
        return GEWICHT[self.art]


def git(ziel, *args):
    return subprocess.run(["git", "-C", str(ziel), *args], capture_output=True, text=True)


def dateien(ziel):
    lauf = git(ziel, "ls-files", "-co", "--exclude-standard")
    namen = lauf.stdout.splitlines() if lauf.returncode == 0 else [str(p.relative_to(ziel)) for p in ziel.rglob("*") if p.is_file()]
    return sorted(n for n in namen if Path(n).suffix.lower() in ENDUNGEN and not AUSSEN.search(n)
                  and Path(n).name != Path(__file__).name and (ziel / n).is_file())


def neue_zeilen(ziel, basis):
    """Liefert je Datei die Zeilennummern, die gegenüber dem gemeinsamen Stand mit basis neu sind."""
    gemeinsam = git(ziel, "merge-base", basis, "HEAD")
    if gemeinsam.returncode:
        sys.exit(f"Git kennt „{basis}“ nicht oder es fehlt der gemeinsame Verlauf: {gemeinsam.stderr.strip()}")
    neu, pfad = defaultdict(set), None
    for z in git(ziel, "diff", "-U0", "--no-color", "--relative", gemeinsam.stdout.strip()).stdout.splitlines():
        if z.startswith("+++ "):
            pfad = z[6:] if z.startswith("+++ b/") else None
        elif z.startswith("@@") and pfad:
            start, _, anzahl = re.search(r"\+(\d+)(,(\d+))?", z).groups()
            neu[pfad].update(range(int(start), int(start) + int(anzahl if anzahl is not None else 1)))
    for n in git(ziel, "ls-files", "-o", "--exclude-standard").stdout.splitlines():
        neu[n] = None  # ganze Datei ist neu
    return neu


def worte(name):
    name = re.sub(r"([a-zäöü0-9])([A-ZÄÖÜ])", r"\1_\2", name).lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        name = name.replace(a, b)
    return set(re.split(r"[_$\W]+", name)) - {""}


def wert_lesen(text, start):
    """Liest ab start bis zur schließenden Klammer, höchstens 4000 Zeichen. Ohne Klammer bis zum Zeilenende."""
    zeile = text[start:text.find("\n", start) if "\n" in text[start:] else len(text)]
    auf = re.match(r"\s*(?:new Set\(|new Map\(|frozenset\(|set\(|Object\.freeze\()?\s*[\[({]", zeile)
    if not auf:
        return zeile
    tiefe, i, ende, anfuehrung = 0, start, min(len(text), start + 4000), None
    while i < ende:
        c = text[i]
        if anfuehrung:
            if c == "\\":
                i += 1
            elif c == anfuehrung:
                anfuehrung = None
        elif c in "'\"`":
            anfuehrung = c
        elif c in "[({":
            tiefe += 1
        elif c in "])}":
            tiefe -= 1
            if tiefe == 0:
                return text[start:i + 1]
        i += 1
    return text[start:ende]


def literale(wert):
    return [a or b for a, b in TEXTE.findall(wert)]


def kurz(text, laenge=110):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= laenge else text[:laenge - 1] + "…"


def konstante_einordnen(name, wert):
    """Liefert (Art, Hinweis) oder (None, Grund der Auslassung)."""
    w = worte(name)
    liste = w & FACHLISTE or any(FACHLISTE_ENDE.search(x) for x in w)
    zahl = w & FACHZAHL or any(FACHZAHL_ENDE.search(x) for x in w)
    texte = literale(wert)
    if w & SCHUTZ:
        return None, "Schutzwert"
    if len([t for t in texte if t in KALENDER]) >= 5:
        return None, "Kalendernamen"
    if name != name.upper() and (not re.match(r"\s*[\[{]", wert) or re.search(r"\bawait\b|=>|\(", wert)):
        return None, ""
    nummern = [t for t in texte if re.fullmatch(r"[A-Z]{0,3}-?\d{1,8}", t)]
    if liste and len(nummern) >= 2 and len(nummern) >= 0.8 * len(texte):
        return "sonderfall", f"{len(nummern)} feste Nummern"
    if ZAHL.match(wert.strip()):
        if zahl and not w & TECHNIK and not re.search(r"Sekunden|seconds|\* ?(?:60|3600)\b", wert):
            return "fachwert", ""
        return None, "technische Zahl"
    if zahl and not w & TECHNIK and re.match(r"\s*[\[({]", wert) and len(re.findall(r"(?<![\w#])\d+(?:\.\d+)?(?!\w)", wert)) >= 2 and len(texte) < 40:
        return "fachwert", "mehrere Werte"
    lesbar = [t for t in texte if MENSCHLICH.match(t)]
    if liste and not w & TECHNIK and len(lesbar) >= 3:
        return "auswahlliste", f"{len(lesbar)} Einträge"
    if w & ZUSTAND:
        return None, "Programmzustand"
    return None, ""


def datei_pruefen(name, text, listen, ausgelassen):
    treffer = []
    zeilen = text.splitlines()
    nr = lambda pos: text.count("\n", 0, pos) + 1
    for m in KONSTANTE.finditer(text):
        bez = m["js"] or m["php"] or m["gross"]
        if KOMMENTAR.match(m[0]) or not m["wert"].strip():
            continue
        wert = wert_lesen(text, m.start("wert"))
        art, hinweis = konstante_einordnen(bez, wert)
        if art:
            treffer.append(Treffer(art, name, nr(m.start("wert")), bez, kurz(f"{bez} = {wert}"), hinweis))
        elif hinweis:
            ausgelassen[hinweis] += 1
        lesbar = frozenset(t for t in literale(wert) if re.match(r"^[A-ZÄÖÜ][a-zäöüß]", t) and len(t) < 40)
        if len(lesbar - KALENDER) >= 4 and not worte(bez) & SCHUTZ:
            listen.append((lesbar, name, nr(m.start("wert")), bez))
    if name.endswith((".html", ".twig", ".js", ".ts", ".php", ".vue")):
        for m in re.finditer(r"<select\b[^>]*>(.*?)</select>", text, re.S):
            fest = [o for o in re.findall(r"<option[^>]*>\s*([^<$\{]+?)\s*</option>", m[1]) if MENSCHLICH.match(o)]
            if len(fest) >= 3 and "${" not in m[1]:
                feld = re.search(r"(?:name|id)=[\"']([\w-]+)", m[0])
                treffer.append(Treffer("auswahlliste", name, nr(m.start()), feld[1] if feld else "select", kurz("Auswahl: " + ", ".join(fest)), f"{len(fest)} Einträge"))
    for i, z in enumerate(zeilen, 1):
        if KOMMENTAR.match(z) or len(z) > 5000:
            continue
        ohne_kommentar = re.sub(r"\s(//|#) .*$", "", z)
        if not PLATZHALTER.search(ohne_kommentar):
            m = MAIL.search(ohne_kommentar) or KONTAKT.search(ohne_kommentar)
            if m and not re.search(r"\.(png|svg|jpg|css|js)$", m[0]):
                treffer.append(Treffer("kontakt", name, i, "Kontaktangabe", kurz(ohne_kommentar[max(0, m.start() - 20):m.end() + 20])))
        m = VERGLEICH.search(ohne_kommentar)
        if m:
            treffer.append(Treffer("sonderfall", name, i, m["wert"], kurz(ohne_kommentar[max(0, m.start() - 5):m.end() + 30]), "Vergleich mit festem Wert"))
        if BRIEF.search(ohne_kommentar):
            treffer.append(Treffer("textvorlage", name, i, "Text", kurz(ohne_kommentar)))
        if "localStorage.setItem(" in z:
            treffer.append(Treffer("browserspeicher", name, i, "localStorage", kurz(z), "nur für Ansichten einzelner Nutzer zulässig"))
        if PFLEGE.search(z) and not any(t.art == "pflegeort" for t in treffer):
            treffer.append(Treffer("pflegeort", name, i, "Einstellungen", kurz(z)))
    return treffer


def doppelte(listen):
    """Meldet Listen, die in verschiedenen Dateien zu mindestens 80 % gleich sind."""
    treffer = []
    for i, (a, pa, za, na) in enumerate(listen):
        andere = [f"{pb}:{zb} ({nb})" for j, (b, pb, zb, nb) in enumerate(listen) if j != i and pb != pa and len(a & b) >= 0.8 * len(a | b)]
        if andere:
            treffer.append(Treffer("doppelt", pa, za, na, kurz(f"{na}: " + ", ".join(sorted(a))), "auch in " + ", ".join(andere[:4])))
    return treffer


def register_lesen(ziel, pfade):
    eintraege, ausnahmen, gelesen = [], [], []
    for p in pfade or REGISTER:
        if not (ziel / p).is_file():
            if pfade:
                sys.exit(f"Register {p} fehlt.")
            continue
        try:
            d = tomllib.loads((ziel / p).read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as fehler:
            sys.exit(f"Register {p} ist kein gültiges TOML: {fehler}")
        gelesen.append(p)
        eintraege += [e | {"_datei": p} for e in d.get("stammdaten", [])]
        eintraege += [e | {"_datei": p, "speicher": e.get("name")} for e in d.get("dokument", []) if e.get("pflege")]
        ausnahmen += [e | {"_datei": p} for e in d.get("ausnahme", [])]
    return eintraege, ausnahmen, gelesen


def suchen(a):
    ziel = Path(a.ziel).resolve()
    neu = neue_zeilen(ziel, a.basis) if a.basis else None
    _, ausnahmen, _ = register_lesen(ziel, a.register)
    listen, treffer, ausgelassen, geprueft = [], [], defaultdict(int), 0
    for n in dateien(ziel):
        text = (ziel / n).read_text(encoding="utf-8", errors="replace")
        if ERZEUGT.search(text[:1500]):
            ausgelassen["Datei mit erzeugtem Code"] += 1
            continue
        geprueft += 1
        treffer += datei_pruefen(n, text, listen, ausgelassen)
    treffer += doppelte(listen)
    if neu is not None:
        treffer = [t for t in treffer if t.pfad in neu and (neu[t.pfad] is None or t.zeile in neu[t.pfad])]
    for t in treffer:
        for x in ausnahmen:
            if x.get("stelle") == t.pfad and x.get("name") in (t.name, "*"):
                t.entschieden = x.get("grund", "")
    offen = [t for t in treffer if not t.entschieden]
    ernst = [t for t in offen if t.gewicht in ("hoch", "mittel")]
    if a.json:
        print(json.dumps({"geprueft": geprueft, "ausgelassen": ausgelassen, "treffer": [asdict(t) | {"gewicht": t.gewicht} for t in treffer]},
                         ensure_ascii=False, indent=1))
    else:
        print(f"{geprueft} Dateien geprüft, {len(offen)} Hinweise offen, {len(treffer) - len(offen)} als Ausnahme entschieden.")
        for art in GEWICHT:
            gruppe = [t for t in offen if t.art == art]
            if not gruppe:
                continue
            print(f"\n## {TITEL[art]} ({len(gruppe)}, {GEWICHT[art]})")
            for t in gruppe[:a.hoechstens]:
                print(f"- {t.pfad}:{t.zeile} {t.auszug}" + (f"  [{t.hinweis}]" if t.hinweis else ""))
            if len(gruppe) > a.hoechstens:
                print(f"- … {len(gruppe) - a.hoechstens} weitere, alle mit --hoechstens {len(gruppe)}")
        if ausgelassen:
            print("\nNicht gemeldet: " + ", ".join(f"{n} × {g}" for g, n in sorted(ausgelassen.items(), key=lambda p: -p[1])))
    sys.exit(1 if a.streng and ernst else 0)


def register(a):
    ziel = Path(a.ziel).resolve()
    eintraege, ausnahmen, gelesen = register_lesen(ziel, a.register)
    if not gelesen:
        sys.exit("Kein Register gefunden.")
    fehler, speicher, namen = [], {}, set()
    for e in eintraege:
        wo = f"{e['_datei']}: {e.get('name', '?')}"
        fehlt = [f for f in ("name", "art", "eigentuemer", "speicher", "pflege", "historie") if not str(e.get(f, "")).strip()]
        if fehlt:
            fehler.append(f"{wo}: es fehlt {', '.join(fehlt)}")
        if e.get("art") not in ("stammdaten", "auswahlliste", "einstellung", "fachregel"):
            fehler.append(f"{wo}: art muss stammdaten, auswahlliste, einstellung oder fachregel sein")
        if e.get("name") in namen:
            fehler.append(f"{wo}: Name doppelt")
        namen.add(e.get("name"))
        alt = speicher.setdefault(e.get("speicher"), e)
        if alt is not e and alt.get("pflege") != e.get("pflege"):
            fehler.append(f"{wo}: Speicher „{e.get('speicher')}“ hat zwei Pflegeorte: {alt.get('pflege')} und {e.get('pflege')}")
    for x in ausnahmen:
        wo = f"{x['_datei']}: Ausnahme {x.get('stelle', '?')} {x.get('name', '?')}"
        if len(str(x.get("grund", ""))) < 15 or not x.get("entschieden"):
            fehler.append(f"{wo}: grund (ein Satz) oder entschieden (Datum, wer) fehlt")
        datei = ziel / str(x.get("stelle", ""))
        if not datei.is_file():
            fehler.append(f"{wo}: Datei gibt es nicht mehr")
        elif x.get("name") not in ("*", "Kontaktangabe", "Text", "localStorage") and str(x.get("name")) not in datei.read_text(encoding="utf-8", errors="replace"):
            fehler.append(f"{wo}: Name kommt in der Datei nicht mehr vor")
    if fehler:
        sys.exit("Register fehlerhaft:\n- " + "\n- ".join(fehler))
    print(f"Register in Ordnung: {len(eintraege)} Einträge, {len(ausnahmen)} Ausnahmen aus {', '.join(gelesen)}.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    u = p.add_subparsers(dest="befehl", required=True)
    for name, funktion in (("suchen", suchen), ("register", register)):
        b = u.add_parser(name)
        b.set_defaults(funktion=funktion)
        b.add_argument("--ziel", default=".")
        b.add_argument("--register", action="append", help="Pfad im Projekt, mehrfach möglich")
        if name == "suchen":
            b.add_argument("--basis")
            b.add_argument("--streng", action="store_true")
            b.add_argument("--json", action="store_true")
            b.add_argument("--hoechstens", type=int, default=25)
    a = p.parse_args()
    a.funktion(a)


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # „| head“ darf die Ausgabe abbrechen
    main()
