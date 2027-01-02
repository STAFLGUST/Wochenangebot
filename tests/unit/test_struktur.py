#!/usr/bin/env python3
"""Tests für werkzeuge/struktur.py (GR-114). Aufruf: python3 tests/unit/test_struktur.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKRIPT = Path(__file__).resolve().parents[2] / "werkzeuge" / "struktur.py"


class Struktur(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ziel = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.schreiben("src/alt.php", "<?php\nconst REKLAMATION_GRUENDE = ['Menge', 'Ware', 'Termin', 'Papiere'];\n")
        self.sichern("start")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.ziel), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True, capture_output=True)

    def sichern(self, text):
        self.git("add", "-A")
        self.git("commit", "-qm", text)

    def schreiben(self, name, text):
        (self.ziel / name).parent.mkdir(parents=True, exist_ok=True)
        (self.ziel / name).write_text(text, encoding="utf-8")

    def lauf(self, *args, ziel=None):
        return subprocess.run([sys.executable, str(SKRIPT), *args, "--ziel", str(ziel or self.ziel)], capture_output=True, text=True)

    def treffer(self, name, text, *args):
        self.schreiben(name, text)
        d = json.loads(self.lauf("suchen", "--json", *args).stdout)
        return [(t["art"], t["name"]) for t in d["treffer"] if t["pfad"] == name]

    def test_findet_die_typischen_faelle(self):
        faelle = {
            "const KUNDENGRUPPEN_MARKT = ['80', '90', '91'];": ("sonderfall", "KUNDENGRUPPEN_MARKT"),
            "if ($kunde['nr'] === '10442') { $rabatt = 3; }": ("sonderfall", "10442"),
            "const QS_LAGERORTE = ['Kühlhaus', 'Trockenlager', 'Außenlager'];": ("auswahlliste", "QS_LAGERORTE"),
            "const LIEFERFRIST = 21;": ("fachwert", "LIEFERFRIST"),
            "const ANGEBOT_GUELTIG_TAGE = 14;   // Vorschlag": ("fachwert", "ANGEBOT_GUELTIG_TAGE"),
            "const RECHNUNG_STEUERSATZ = '19.00';": ("fachwert", "RECHNUNG_STEUERSATZ"),
            "$fuss = \"Telefon 040 - 98 76 54 - 0\";": ("kontakt", "Kontaktangabe"),
            "$an = 'einkauf@nordkueste-handel.de';": ("kontakt", "Kontaktangabe"),
            "$t = 'Mit freundlichen Grüßen';": ("textvorlage", "Text"),
        }
        for zeile, erwartet in faelle.items():
            self.assertIn(erwartet, self.treffer("src/neu.php", f"<?php\n{zeile}\n"), zeile)

    def test_laesst_technik_schutz_und_zustand_in_ruhe(self):
        for zeile in ("const UPLOAD_MAX_BYTE = 250;", "const LOGIN_SPERRE_TAGE = 3;", "const ABRUF_FRIST = 20;   // Sekunden",
                      "const AUFGABE_STATUS = ['offen', 'in_arbeit', 'erledigt'];", "const MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai'];",
                      "// Kontakt: einkauf@nordkueste-handel.de", "if ($kunde['art'] === 'aktiv') { return; }"):
            self.assertEqual(self.treffer("src/neu.php", f"<?php\n{zeile}\n"), [], zeile)

    def test_python_und_html(self):
        self.assertIn(("fachwert", "LEAD_DAYS"), self.treffer("core/a.py", "LEAD_DAYS = 60  # Vorlauf\n"))
        self.assertEqual(self.treffer("core/b.py", "class Band:\n    UP_TO_3_MONTHS = 0\n"), [])
        html = '<select name="grund"><option>Bruch</option><option>Fehlmenge</option><option>Temperatur</option></select>\n'
        self.assertIn(("auswahlliste", "grund"), self.treffer("web/c.html", html))

    def test_gleiche_liste_in_zwei_sprachen(self):
        self.schreiben("src/arten.php", "<?php\nconst X_ARTEN = ['rind' => 'Rind', 'kalb' => 'Kalb', 'lamm' => 'Lamm', 'wild' => 'Wild'];\n")
        self.assertIn(("doppelt", "FARBEN"), self.treffer("web/arten.js", "const FARBEN = { Rind: 'r', x: ['Rind', 'Kalb', 'Lamm', 'Wild'] };\n"))

    def test_basis_meldet_nur_neue_zeilen(self):
        self.git("switch", "-qc", "thema")
        self.assertEqual(self.lauf("suchen", "--basis", "main", "--streng").returncode, 0)
        with open(self.ziel / "src/alt.php", "a", encoding="utf-8") as f:
            f.write("const MAHN_FRIST_TAGE = 10;\n")
        for schritt in ("ungespeichert", "gespeichert"):
            r = self.lauf("suchen", "--basis", "main", "--streng")
            self.assertEqual(r.returncode, 1, schritt)
            self.assertIn("MAHN_FRIST_TAGE", r.stdout)
            self.assertNotIn("REKLAMATION_GRUENDE", r.stdout)
            self.sichern("neu") if schritt == "ungespeichert" else None

    def test_basis_gilt_auch_im_unterordner(self):
        self.schreiben("portal/lib/a.php", "<?php\n")
        self.sichern("portal")
        self.git("switch", "-qc", "thema")
        self.schreiben("portal/lib/a.php", "<?php\nconst MAHN_FRIST_TAGE = 10;\n")
        self.sichern("neu")
        self.assertEqual(self.lauf("suchen", "--basis", "main", "--streng", ziel=self.ziel / "portal").returncode, 1)

    def test_unbekannte_basis_ist_ein_fehler(self):
        r = self.lauf("suchen", "--basis", "origin/gibtsnicht", "--streng")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("gibtsnicht", r.stderr)

    def test_kopie_im_projekt_meldet_sich_nicht_selbst(self):
        self.git("switch", "-qc", "thema")
        self.schreiben("werkzeuge/struktur.py", SKRIPT.read_text(encoding="utf-8"))
        r = self.lauf("suchen", "--basis", "main", "--streng")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_ausnahme_mit_grund_macht_gruen(self):
        self.git("switch", "-qc", "thema")
        self.schreiben("src/neu.php", "<?php\nconst MAHN_FRIST_TAGE = 10;\n")
        self.schreiben("regeln/stammdaten.toml", '[[ausnahme]]\nstelle = "src/neu.php"\nname = "MAHN_FRIST_TAGE"\n'
                       'grund = "Vorgabewert, falls beim Kunden nichts steht."\nentschieden = "2027-01-02, Inhaber"\n')
        self.assertEqual(self.lauf("suchen", "--basis", "main", "--streng").returncode, 0)
        self.assertEqual(self.lauf("register").returncode, 0)

    def register(self, text):
        self.schreiben("regeln/stammdaten.toml", text)
        return self.lauf("register")

    def test_register_verlangt_genau_einen_pflegeort(self):
        eintrag = '[[stammdaten]]\nname = "{}"\nart = "auswahlliste"\neigentuemer = "qs"\nspeicher = "qs.grund"\npflege = "{}"\nhistorie = "keine"\n'
        self.assertEqual(self.register(eintrag.format("Gründe", "Stammdaten → Gründe")).returncode, 0)
        r = self.register(eintrag.format("Gründe", "Stammdaten → Gründe") + eintrag.format("Ursachen", "QS → Einstellungen"))
        self.assertIn("zwei Pflegeorte", r.stderr)
        self.assertIn("es fehlt pflege", self.register(eintrag.format("Gründe", "")).stderr)

    def test_register_meldet_veraltete_ausnahme(self):
        text = '[[ausnahme]]\nstelle = "src/alt.php"\nname = "{}"\ngrund = "Technischer Wert ohne Bezug zum Betrieb."\nentschieden = "2027-01-02, Inhaber"\n'
        self.assertEqual(self.register(text.format("REKLAMATION_GRUENDE")).returncode, 0)
        self.assertIn("nicht mehr vor", self.register(text.format("GIBT_ES_NICHT")).stderr)

    def test_vorhandenes_datenverzeichnis_wird_mitgelesen(self):
        self.schreiben("regeln/datenverantwortung.toml", '[[dokument]]\nname = "hr-einstellungen"\neigentuemer = "hr"\nart = "einstellung"\n'
                       'pflege = "Verwaltung → HR"\nhistorie = "keine"\n\n[[dokument]]\nname = "bestand"\neigentuemer = "bestand"\n')
        r = self.lauf("register")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 Einträge", r.stdout)

    def test_kaputtes_register_nennt_datei_und_stelle(self):
        r = self.register('[[stammdaten]]\nname = "A"\nname = "B"\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("regeln/stammdaten.toml ist kein gültiges TOML", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
