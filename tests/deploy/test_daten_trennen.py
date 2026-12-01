"""Test von deploy/daten_trennen.py (ADR-007 Stufe 2: interne Dokumente aus dem gemeinsamen Datenordner) – in Wegwerf-Ordnern,
für Dateien und SQLite: Trennen, Wiederholen nach Abbruch, Schutz vor Überschreiben, Zusammenführen ohne Verlust – und dass die
Speicherschicht (app/api/storage.php) danach auf beiden Seiten richtig liest: Mitarbeiterseite alles, Kundenseite nichts Internes."""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKRIPT = REPO / 'deploy' / 'daten_trennen.py'
DB = REPO / 'deploy' / 'datenbank.py'
G = '<?php http_response_code(404); exit; ?>\n'
sys.path.insert(0, str(REPO / 'deploy'))
import daten_trennen as dt  # noqa: E402

ok_n = fail_n = 0


def check(name, cond, info=''):
    global ok_n, fail_n
    if cond: ok_n += 1; print('PASS ' + name)
    else: fail_n += 1; print('FAIL ' + name + (('  ' + str(info)) if info else ''))


def doc(root, name, value):
    p = root / (name + '.php'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(G + json.dumps(value))


def aufbau(t):
    d = t / 'daten'; d.mkdir()
    doc(d, 'angebot', {'items': [1]}); doc(d, 'kunden', {'customers': []}); doc(d, 'protokoll/2026-11', [{'a': 'kunde_login'}])
    doc(d, 'hr-personal', {'personen': [{'name': 'Test Person'}]}); doc(d, 'nutzer', {'users': []}); doc(d, 'versionen/v1', {'x': 1})
    doc(d, 'crm-kunden', {'k': 1}); doc(d, 'sicherung', {'ok': True}); doc(d, 'deployment', {'sha': 'abc'})
    (d / 'index.php').write_text('<?php http_response_code(404);'); (d / 'geo').mkdir(); (d / 'geo' / 'laender.dat.php').write_text(G + '{}')
    (d / 'dateien' / 'qs' / 'ab').mkdir(parents=True); (d / 'dateien' / 'qs' / 'ab' / 'ab12.bin').write_bytes(b'PDF-Inhalt')
    return d


def lauf(*args):
    p = subprocess.run([sys.executable, str(SKRIPT), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def baum(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob('*')) if p.is_file() and not p.name.endswith('.lock')}


def zeilen(root):
    with sqlite3.connect(root / '.sqlite/store.sqlite') as c:
        return {n: json.loads(v) for n, v in c.execute('SELECT name,payload FROM documents')}


def php(code, daten, intern=None):
    env = {k: v for k, v in os.environ.items() if k != 'WA_DATEN_INTERN'}
    if intern: env['WA_DATEN_INTERN'] = str(intern)
    pre = f"$DATA = {json.dumps(str(daten))}; require {json.dumps(str(REPO / 'app/api/storage.php'))}; "
    p = subprocess.run(['php', '-r', pre + code], capture_output=True, text=True, env=env)
    return p.stdout.strip() + p.stderr.strip()


ks = dt.kundenseite()
check('Regelwerk: Kundenseite enthält Angebot, Kunden, Protokoll; HR und Nutzer sind intern',
      not dt.ist_intern('angebot', ks) and not dt.ist_intern('kunden', ks) and not dt.ist_intern('protokoll/2026-11', dt.kundenseite(stufe=1))
      and dt.ist_intern('protokoll/2026-11', ks) and not dt.ist_intern('kundenprotokoll/2026-11', ks)
      and dt.ist_intern('hr-personal', ks) and dt.ist_intern('nutzer', ks) and dt.ist_intern('versionen/v1', ks) and not dt.ist_intern('sicherung', ks))

# Gleiche Einteilung in Python (Migration) und PHP (Anwendung) für jedes registrierte Dokument
import tomllib
namen = [d['name'].replace('/*', '/beispiel') for d in tomllib.load(open(REPO / 'regeln/datenverantwortung.toml', 'rb'))['dokument']]
namen += [d['name'][:-2] for d in tomllib.load(open(REPO / 'regeln/datenverantwortung.toml', 'rb'))['dokument'] if d['name'].endswith('/*')]   # Sperren der Gruppen
with tempfile.TemporaryDirectory() as t:
    t = Path(t); (t / 'd').mkdir(); (t / 'd' / '.daten-getrennt').write_text(str(dt.ZIELSTUFE))
    aus_php = json.loads(php(f"echo json_encode(array_map('store_bereich', {json.dumps(namen)}));", t / 'd') or '[]')
check('Einteilung in PHP und Python identisch (alle registrierten Dokumente, höchste Stufe)',
      aus_php == ['intern' if dt.ist_intern(n, ks) else 'haupt' for n in namen], [n for n, b in zip(namen, aus_php) if (b == 'intern') != dt.ist_intern(n, ks)][:5])

for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau(t); i = t / 'daten-intern'
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        vorher = baum(d); vorher_db = zeilen(d) if art == 'sqlite' else None
        code, out = lauf('pruefen', str(d), str(i))
        check(f'{art}: pruefen zeigt den Plan und ändert nichts', code == 0 and 'hr-personal' in out and baum(d) == vorher and not i.exists(), out)
        code, out = lauf('trennen', str(d), str(i))
        check(f'{art}: trennen nur mit --offline', code != 0 and '--offline' in out and baum(d) == vorher)
        code, out = lauf('trennen', str(d), str(i), '--offline')
        check(f'{art}: trennen läuft', code == 0 and 'Getrennt' in out, out)
        check(f'{art}: Kennzeichen gesetzt', (d / '.daten-getrennt').is_file() and (i / '.daten-intern').is_file())
        if art == 'dateien':
            check(f'{art}: interne Dateien verschoben, Kundenseite und Sidecars bleiben', (i / 'hr-personal.php').is_file() and (i / 'versionen/v1.php').is_file()
                  and not (d / 'hr-personal.php').exists() and not (d / 'nutzer.php').exists() and not (d / 'versionen').exists()
                  and (d / 'angebot.php').is_file() and (i / 'protokoll/2026-11.php').is_file() and not (d / 'protokoll').exists() and (d / 'sicherung.php').is_file() and (d / 'geo/laender.dat.php').is_file())
            check(f'{art}: Inhalt unverändert', (i / 'hr-personal.php').read_bytes() == vorher['hr-personal.php'])
        else:
            check(f'{art}: Datenbank geteilt – interne Zeilen nur in daten-intern', set(zeilen(i)) == {'hr-personal', 'nutzer', 'versionen/v1', 'crm-kunden', 'kundenstamm', 'angebot', 'protokoll/2026-11'}
                  and not ({'hr-personal', 'nutzer', 'crm-kunden'} & set(zeilen(d))) and {'angebot', 'kunden'} <= set(zeilen(d)) and 'protokoll/2026-11' not in zeilen(d)
                  and (i / '.sqlite-active').is_file(), (sorted(zeilen(i)), sorted(zeilen(d))))
            check(f'{art}: alte interne Datendateien ebenfalls aus dem gemeinsamen Ordner', not (d / 'hr-personal.php').exists() and (i / 'hr-personal.php').is_file())
        check(f'{art}: Dateiablage verschoben', (i / 'dateien/qs/ab/ab12.bin').read_bytes() == b'PDF-Inhalt' and not (d / 'dateien').exists())
        # Speicherschicht: Mitarbeiterseite (WA_DATEN_INTERN) liest alles, Kundenseite nichts Internes und schreibt nichts Internes
        r = php("echo json_encode([store_read('hr-personal'), store_read('angebot'), store_names('versionen')]);", d, i)
        check(f'{art}: Mitarbeiterseite liest interne und gemeinsame Dokumente', json.loads(r or 'null') == [{'personen': [{'name': 'Test Person'}]}, {'items': [1]}, ['versionen/v1']], r)
        r = php("echo json_encode([store_read('hr-personal'), store_read('angebot'), store_names('versionen'), store_mtime('nutzer')]);", d)
        check(f'{art}: Kundenseite sieht interne Dokumente nicht', json.loads(r or 'null') == [None, {'items': [1]}, [], None], r)
        r = php("try { store_write('hr-personal', ['x' => 1]); echo 'geschrieben'; } catch (StoreKeinZugang $e) { echo 'abgelehnt'; }", d)
        check(f'{art}: Kundenseite kann nichts Internes schreiben (auch nicht in den gemeinsamen Ordner)', r == 'abgelehnt' and not (d / 'hr-personal.php').exists(), r)
        r = php("with_lock('nutzer', function () { store_write('nutzer', ['users' => [1]]); }); with_lock('kunden', function () { store_write('kunden', ['customers' => [['id' => 'k2']]]); }); echo json_encode([store_read('nutzer'), store_read('kunden')]);", d, i)
        check(f'{art}: Mitarbeiterseite schreibt in beide Bereiche (mit Sperren/Transaktionen je Bereich)', json.loads(r or 'null') == [{'users': [1]}, {'customers': [{'id': 'k2'}]}], r)
        r = php("with_lock('kunden', function () { with_lock('nutzer', function () { store_write('nutzer', ['users' => [3]]); }); store_write('kunden', ['customers' => [['id' => 'k3']]]); }); echo json_encode([store_read('nutzer'), store_read('kunden'), empty($GLOBALS['store_tx'])]);", d, i)
        check(f'{art}: verschachtelte Sperren über beide Bereiche, danach keine offene Transaktion', json.loads(r or 'null') == [{'users': [3]}, {'customers': [{'id': 'k3'}]}, True], r)
        r = php("echo json_encode(store_stats());", d, i)
        check(f'{art}: Kennzahlen zählen beide Bereiche', json.loads(r or '{}').get('getrennt') is True and json.loads(r)['documents'] >= 7, r)
        r = php("echo json_encode(store_read('hr-personal'));", d, t / 'falsch')
        r2 = php("echo store_read('kunden') === null ? 'leer' : 'ok';", d, t / 'falsch')
        check(f'{art}: WA_DATEN_INTERN ohne Kennzeichen → Fehler statt leerer interner Daten (gemeinsame lesbar)', 'nicht eingerichtet' in r and 'null' not in r and r2 == 'ok', (r, r2))
        # Wiederholung nach Abbruch: Kopie liegt noch im gemeinsamen Ordner → erneutes trennen entfernt sie (nur bei gleichem Inhalt)
        if art == 'dateien':
            shutil.copy2(i / 'crm-kunden.php', d / 'crm-kunden.php')
            code, out = lauf('trennen', str(d), str(i), '--offline')
            check(f'{art}: erneutes trennen entfernt übrig gebliebene gleiche Kopien', code == 0 and not (d / 'crm-kunden.php').exists(), out)
            (d / 'crm-kunden.php').write_text(G + '{"k":99}')
            code, out = lauf('trennen', str(d), str(i), '--offline')
            check(f'{art}: abweichende Kopie → Abbruch, nichts entfernt', code == 1 and 'Abweichende' in out and (d / 'crm-kunden.php').exists())
            (d / 'crm-kunden.php').unlink()
        # Zusammenführen: alles wieder wie vorher (bis auf die Schreibproben oben)
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'{art}: zusammenführen läuft, Kennzeichen entfernt', code == 0 and not (d / '.daten-getrennt').exists() and not (i / '.daten-intern').exists(), out)
        if art == 'dateien':
            nachher = baum(d)
            erwartet = {**vorher, 'nutzer.php': nachher.get('nutzer.php'), 'kunden.php': nachher.get('kunden.php')}
            check(f'{art}: alle Dateien wieder im gemeinsamen Ordner, Inhalt gleich', nachher == erwartet and json.loads(nachher['nutzer.php'][len(G):]) == {'users': [3]},
                  sorted(set(nachher) ^ set(erwartet)))
        else:
            z = zeilen(d)
            check(f'{art}: alle Datensätze wieder in der gemeinsamen Datenbank', set(z) == set(vorher_db) and z['hr-personal'] == vorher_db['hr-personal'] and z['nutzer'] == {'users': [3]},
                  sorted(set(z) ^ set(vorher_db)))
        check(f'{art}: Dateiablage zurück, daten-intern leer', (d / 'dateien/qs/ab/ab12.bin').read_bytes() == b'PDF-Inhalt' and dt.leer(i))
        r = php("echo json_encode(store_read('hr-personal'));", d)
        check(f'{art}: nach dem Zusammenführen liest auch eine Seite ohne WA_DATEN_INTERN wieder alles', json.loads(r or 'null') == {'personen': [{'name': 'Test Person'}]}, r)
        # Schutz: Zielordner mit Daten wird nicht überschrieben
        doc(i, 'fremd', {'x': 1})
        code, out = lauf('trennen', str(d), str(i), '--offline')
        check(f'{art}: Zielordner mit Daten → Abbruch, nichts verändert', code == 1 and 'schon Daten' in out and not (d / '.daten-getrennt').exists(), out)
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'{art}: zusammenführen ohne Trennung → Abbruch', code == 1 and 'nicht getrennt' in out)

with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau(t)
    code, out = lauf('trennen', str(d), str(d / 'intern'), '--offline')
    check('daten-intern innerhalb von daten/ abgelehnt', code != 0 and 'nicht darin' in out)

# ─────────────── Trennstufe 2 (ADR-007 Stufe 2b): Kundendokument teilen, Bestand/Stammdaten/Postfächer innen ───────────────

def php_lib(code, daten, intern=None):
    """Anwendung mit allen Funktionen (lib/laden.php) gegen diesen Datenordner – Mitarbeiterseite mit intern, Kundenseite ohne."""
    env = {k: v for k, v in os.environ.items() if k not in ('WA_DATEN_INTERN', 'WA_POSTAUSGANG')}
    if intern: env['WA_DATEN_INTERN'] = str(intern)
    pre = ("define('WA_API', true); define('WA_CLI', true); require " + json.dumps(str(REPO / 'app/api/lib/laden.php')) + "; "
           f"$DATA = {json.dumps(str(daten))}; ")
    p = subprocess.run(['php', '-d', 'display_errors=stderr', '-r', pre + code], capture_output=True, text=True, env=env)
    return p.stdout.strip() + p.stderr.strip()


ks1, ks2, ks3 = dt.kundenseite(stufe=1), dt.kundenseite(stufe=2), dt.kundenseite(stufe=3)
check('Stufe 2: Bestand, Stammdaten, Postfächer, Vorlage, Benachrichtigungen erst ab Stufe 2 intern',
      all(not dt.ist_intern(n, ks1) and dt.ist_intern(n, ks2) for n in ('bestand', 'stammdaten', 'mailkonto', 'mailkonto-intern', 'mailvorlage', 'benachrichtigungen'))
      and not dt.ist_intern('kunden', ks2) and not dt.ist_intern('artikelauszug', ks2) and dt.ist_intern('kundenstamm', ks2) and dt.ist_intern('bestellung-empfaenger', ks2))
for stufe, ksx in ((1, ks1), (2, ks2), (3, ks3)):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / 'd').mkdir(); (t / 'd' / '.daten-getrennt').write_text(f'{stufe}\n')
        aus_php = json.loads(php(f"echo json_encode(array_map('store_bereich', {json.dumps(namen)}));", t / 'd') or '[]')
    check(f'Stufe {stufe}: Einteilung in PHP und Python identisch', aus_php == ['intern' if dt.ist_intern(n, ksx) else 'haupt' for n in namen],
          [n for n, b in zip(namen, aus_php) if (b == 'intern') != dt.ist_intern(n, ksx)][:5])
php_stufe = php("echo DATEN_TRENNSTUFE;", REPO / 'app')
check('Höchste Stufe gleich in Python, PHP und Regelwerk', php_stufe == str(dt.ZIELSTUFE) == '5', php_stufe)
with tempfile.TemporaryDirectory() as t:
    t = Path(t); (t / 'd').mkdir(); (t / 'd' / '.daten-getrennt').write_text('6\n')
    r = php("try { store_bereich('kunden'); echo 'gelesen'; } catch (RuntimeException $e) { echo $e->getMessage(); }", t / 'd')
check('Kennzeichen einer neueren Stufe → Fehler statt falscher Einteilung', 'zusammenfuehren' in r, r)

# Maßgeblich für die interne Seite ist das Kennzeichen in daten-intern/ (dort kann die Kundenseite nicht schreiben). Ein
# herabgesetztes oder entferntes Kennzeichen im gemeinsamen Ordner darf interne Dokumente nie dem gemeinsamen Ordner zuordnen.
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = t / 'd'; i = t / 'i'; d.mkdir(); i.mkdir()
    doc(d, 'angebot', {'items': [1]}); doc(i, 'nutzer', {'users': []}); doc(i, 'bestand', {'articles': []})
    (d / '.daten-getrennt').write_text('5\n'); (i / '.daten-intern').write_text('5\n')
    r = php("echo json_encode([store_stufe(), store_bereich('nutzer'), store_bereich('bestand'), store_read('bestand')]);", d, i)
    check('gleiche Kennzeichen: Stufe und Einteilung wie bisher', json.loads(r or 'null') == [5, 'intern', 'intern', {'articles': []}], r)
    (d / '.daten-getrennt').write_text('1\n')
    r = php("try { echo json_encode([store_bereich('bestand'), store_read('bestand')]); } catch (RuntimeException $e) { echo $e->getMessage(); }", d, i)
    check('herabgesetztes Kennzeichen im gemeinsamen Ordner → Fehler statt interner Dokumente im Ordner der Kundenseite',
          'widersprüchlich' in r and 'haupt' not in r, r)
    r = php("echo json_encode([store_stufe(), store_bereich('bestand'), store_read('bestand')]);", d)
    check('die Kundenseite liest weiter das gemeinsame Kennzeichen (Stufe 1, kein interner Ordner)', json.loads(r or 'null') == [1, 'haupt', None], r)
    (d / '.daten-getrennt').unlink()
    r = php("try { echo json_encode(store_read('nutzer')); } catch (RuntimeException $e) { echo $e->getMessage(); }", d, i)
    check('entferntes Kennzeichen im gemeinsamen Ordner → Fehler statt leerer interner Dokumente', 'widersprüchlich' in r, r)
    (d / '.daten-getrennt').write_text('5\n')
    r = php("echo json_encode(store_read('nutzer'));", d, i)
    check('wiederhergestelltes Kennzeichen: die interne Seite liest wieder', json.loads(r or 'null') == {'users': []}, r)
    (d / '.sqlite-active').write_text('1\n')   # Schalter der Speicherart im gemeinsamen Ordner: auch er gehört der Kundenseite
    r = php("try { echo json_encode(store_read('nutzer')); } catch (RuntimeException $e) { echo $e->getMessage(); }", d, i)
    check('Speicherart im gemeinsamen Ordner umgeschaltet → Fehler statt stillem Wechsel', 'Speicherart' in r, r)
    (d / '.sqlite-active').unlink()

KUNDE = {'id': 'kaaaaaaaaaaaa', 'nr': '4711', 'firma': 'Test GmbH', 'ansprechpartner': 'Frau Test', 'strasse': 'Weg 1', 'plz': '20000', 'ort': 'Hamburg',
         'email': 'einkauf@test.invalid', 'telefon': '040 1', 'notiz': 'intern', 'vertreter': '7', 'gruppe': '3', 'angebote': ['standard'], 'active': True,
         'mailAngebot': True, 'login': {'username': 'test', 'hash': '$2y$x', 'active': True, 'sv': 1}, 'wawi': {'umsatz': 12345, 'kreditlimit': 5000},
         'weekly': {'week': 44}, 'created': '2026-01-01T00:00:00Z'}
KUNDE2 = {'id': 'kbbbbbbbbbbbb', 'firma': 'Ohne Mail AG', 'active': False, 'login': None}


def aufbau2(t):
    d = aufbau(t)
    doc(d, 'kunden', {'rev': 5, 'customers': [KUNDE, KUNDE2], 'updatedAt': 'x'})
    doc(d, 'bestellung', {'enabled': True, 'to': ['team@test.invalid', 'chef@test.invalid'], 'copy': True, 'updatedAt': 'y', 'updatedBy': 'admin'})
    doc(d, 'bestand', {'articles': [{'code': '0100', 'kg': 5, 'ek': 3.1, 'lots': [{'lot': 'P1'}]}, {'code': '200', 'kg': 0}]})
    doc(d, 'stammdaten', {'rev': 1, 'articles': [{'code': '0100', 'category': 'Rind', 'origin': 'DE', 'condition': 'frisch', 'gtin': '4000'}]})
    doc(d, 'mailkonto', {'host': 'smtp.test.invalid', 'passEnc': 'v2:x'}); doc(d, 'benachrichtigungen', {'events': {}})
    return d


def portal(c):
    p = {k: v for k, v in c.items() if k in dt.kunden_felder()}
    if 'email' in c: p['emailMaske'] = dt.email_maske(c['email'])
    return p


for art in ('dateien', 'sqlite'):
    for weg in ('0→2', '1→2'):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} {weg}'
            if art == 'sqlite':
                subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
            if weg == '1→2':
                code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '1')
                check(f'{w}: Stufe 1 lässt Kunden, Bestand und Postfach im gemeinsamen Ordner', code == 0 and (d / '.daten-getrennt').read_text() == '1\n'
                      and dt.dok_lesen(d, 'kunden')['customers'][0] == KUNDE and dt.dok_lesen(d, 'bestand') is not None and dt.dok_lesen(i, 'kundenstamm') is None, out)
                r = php_lib("echo json_encode([customers_load()['customers'][0]['email'] ?? null, order_settings()['to'], stock_codes()]);", d)
                check(f'{w}: auf Stufe 1 arbeitet auch die Kundenseite wie bisher (alle Kundenfelder, Empfänger, Bestand)',
                      json.loads(r or 'null') == ['einkauf@test.invalid', ['team@test.invalid', 'chef@test.invalid'], {'100': True}], r)
            code, out = lauf('pruefen', str(d), str(i), '--stufe', '2')
            check(f'{w}: pruefen nennt die Umstellung', code == 0 and 'Trennstufe' in out and 'kundenstamm' in out and 'kürzen' in out, out)
            if art == 'sqlite':   # beim Umschalten liegen gebliebene Datendateien äußerer Dokumente (datenbank.py: „originals retained“)
                check(f'{w}: pruefen nennt den Altbestand des Speicher-Umbaus', 'Reste des Speicher-Umbaus' in out and 'kunden.php' in out, out)
            code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '2')
            check(f'{w}: trennen auf Stufe 2', code == 0 and 'Stufe 2' in out and (d / '.daten-getrennt').read_text() == '2\n' and (i / '.daten-intern').read_text() == '2\n', out)
            k = dt.dok_lesen(d, 'kunden')
            check(f'{w}: gemeinsames Kundendokument nur mit Portalfeldern und gekürzter Adresse', k['rev'] == 5 and k['customers'] == [portal(KUNDE), portal(KUNDE2)]
                  and k['customers'][0]['emailMaske'] == 'e•••@test.invalid' and 'wawi' not in json.dumps(k) and 'Weg 1' not in json.dumps(k), k)
            st = dt.dok_lesen(i, 'kundenstamm')
            check(f'{w}: kundenstamm (intern) mit allen übrigen Feldern', st['customers']['kaaaaaaaaaaaa']['wawi'] == KUNDE['wawi']
                  and st['customers']['kaaaaaaaaaaaa']['email'] == KUNDE['email'] and 'login' not in st['customers']['kaaaaaaaaaaaa'], st)
            check(f'{w}: Empfänger der Bestellwünsche nur innen, außen nur ihre Anzahl', dt.dok_lesen(d, 'bestellung') == {'enabled': True, 'copy': True, 'updatedAt': 'y', 'updatedBy': 'admin', 'empfaenger': 2}
                  and dt.dok_lesen(i, 'bestellung-empfaenger')['to'] == ['team@test.invalid', 'chef@test.invalid'])
            check(f'{w}: Bestand, Stammdaten, Postfach, Benachrichtigungen in daten-intern', all(dt.dok_lesen(d, n) is None and dt.dok_lesen(i, n) is not None
                  for n in ('bestand', 'stammdaten', 'mailkonto', 'benachrichtigungen')))
            if art == 'sqlite':
                # Die Altdateien der gekürzten Dokumente hielten weiter den vollen Kundenstamm bzw. die Empfängeradressen
                check(f'{w}: Altdateien der gekürzten Dokumente aus dem gemeinsamen Ordner entfernt',
                      not (d / 'kunden.php').exists() and not (d / 'bestellung.php').exists())
                verraeter = sorted(str(q.relative_to(d)) for q in d.rglob('*.php')
                                   for txt in [q.read_text(errors='replace')] if 'Weg 1' in txt or 'chef@test.invalid' in txt or 'kreditlimit' in txt)
                check(f'{w}: keine Anschrift, Warenwirtschaft oder Empfängeradresse mehr in einer Datei des gemeinsamen Ordners', verraeter == [], verraeter)
            # Anwendung: Mitarbeiterseite liest zusammengeführt, Kundenseite nur Portalfelder
            r = php_lib("echo json_encode([customers_load()['customers'][0], order_settings()['to'], order_settings()['empfaenger'], kunden_geteilt()]);", d, i)
            v = json.loads(r or 'null') or [None]
            check(f'{w}: Mitarbeiterseite sieht den Kunden vollständig, Empfänger und Anzahl', v[0] == {**KUNDE, 'emailMaske': 'e•••@test.invalid'} and v[1:] == [['team@test.invalid', 'chef@test.invalid'], 2, True], r)
            r = php_lib("echo json_encode([customers_load()['customers'][0], order_settings()['to'], order_settings()['empfaenger'], kunden_email_anzeige(customers_load()['customers'][0])]);", d)
            check(f'{w}: Kundenseite sieht nur Portalfelder, keine Empfänger, nur deren Anzahl', json.loads(r or 'null') == [portal(KUNDE), [], 2, 'e•••@test.invalid'], r)
            # Auszug aus Bestand und Stammdaten: erzeugt die Mitarbeiterseite (bzw. der Postausgang), die Kundenseite liest nur ihn
            r = php_lib("echo json_encode([stock_codes(), artikelauszug()]);", d)
            check(f'{w}: Kundenseite ohne Auszug: kein Bestand bekannt (nichts ausverkauft)', json.loads(r or 'null') == [None, None], r)
            r = php_lib("echo json_encode([artikelauszug_aktualisieren(false), artikelauszug_aktualisieren(false)]);", d, i)
            check(f'{w}: Auszug wird erzeugt, unverändert nicht erneut', json.loads(r or 'null') == [True, False], r)
            a = dt.dok_lesen(d, 'artikelauszug')
            check(f'{w}: Auszug ohne Mengen, Partien und Einkaufspreise', a['lager'] == ['100'] and a['merkmale'] == {'100': {'category': 'Rind', 'origin': 'DE', 'condition': 'frisch'}}
                  and not any(x in json.dumps(a) for x in ('"kg"', 'ek', 'P1', 'gtin', '4000')), a)
            r = php_lib("echo json_encode([stock_codes(), sold_out(['code' => '0200']), sold_out(['code' => '0100'])]);", d)
            check(f'{w}: Kundenseite: Lagerliste aus dem Auszug', json.loads(r or 'null') == [{'100': True}, True, False], r)
            # Speichern: Mitarbeiterseite teilt, Kundenseite schreibt nur Portalfelder und lässt kundenstamm in Ruhe
            r = php_lib("with_lock('kunden', function () { $d = customers_load(); $d['customers'][0]['telefon'] = '040 2'; $d['customers'][0]['email'] = 'neu@test.invalid'; customers_save($d); }); echo 'ok';", d, i)
            k = dt.dok_lesen(d, 'kunden')['customers'][0]; st = dt.dok_lesen(i, 'kundenstamm')['customers']['kaaaaaaaaaaaa']
            check(f'{w}: Mitarbeiterseite speichert geteilt', r == 'ok' and 'telefon' not in k and k['emailMaske'] == 'n•••@test.invalid' and st['telefon'] == '040 2' and st['email'] == 'neu@test.invalid', (r, k, st))
            r = php_lib("with_lock('kunden', function () { $d = customers_load(); $d['customers'][0]['login']['sv'] = 9; customers_save($d); }); echo 'ok';", d)
            k = dt.dok_lesen(d, 'kunden')['customers'][0]; st2 = dt.dok_lesen(i, 'kundenstamm')['customers']['kaaaaaaaaaaaa']
            check(f'{w}: Kundenseite ändert nur den Zugang, Stammdaten bleiben', r == 'ok' and k['login']['sv'] == 9 and st2 == st and k['emailMaske'] == 'n•••@test.invalid', (r, k))
            r = php_lib("try { store_write('kundenstamm', ['customers' => []]); echo 'geschrieben'; } catch (StoreKeinZugang $e) { echo 'abgelehnt'; }", d)
            check(f'{w}: Kundenseite kann kundenstamm nicht schreiben', r == 'abgelehnt', r)
            r = php_lib("order_settings_speichern(['to' => ['neu@team.invalid']], 'admin'); echo json_encode([order_settings()['to'], order_settings()['empfaenger']]);", d, i)
            check(f'{w}: Empfänger ändern: innen die Adressen, außen die Anzahl', json.loads(r or 'null') == [['neu@team.invalid'], 1] and dt.dok_lesen(d, 'bestellung')['empfaenger'] == 1
                  and 'to' not in dt.dok_lesen(d, 'bestellung'), r)
            # Rest eines Abbruchs: interne Felder wieder im gemeinsamen Ordner, ein Kunde fehlt in kundenstamm → erneutes trennen bereinigt ohne Verlust
            kk = dt.dok_lesen(d, 'kunden'); kk['customers'].append({'id': 'kcccccccccccc', 'firma': 'Rest KG', 'email': 'rest@test.invalid', 'notiz': 'aus Abbruch'})
            dt.dok_schreiben(d, 'kunden', kk)
            code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '2')
            st = dt.dok_lesen(i, 'kundenstamm')['customers']
            check(f'{w}: erneutes trennen bereinigt Reste ohne Verlust', code == 0 and st.get('kcccccccccccc') == {'email': 'rest@test.invalid', 'notiz': 'aus Abbruch'}
                  and dt.dok_lesen(d, 'kunden')['customers'][2] == {'id': 'kcccccccccccc', 'firma': 'Rest KG', 'emailMaske': 'r•••@test.invalid'}, (out, st))
            code, out = lauf('pruefen', str(d), str(i), '--stufe', '2')
            check(f'{w}: danach nichts mehr zu tun', code == 0 and not [z for z in out.splitlines() if z.startswith('  ')], out)
            # Zusammenführen: alles wieder in einem Dokument und Ordner wie vor der Trennung (mit den Änderungen von eben)
            code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
            k = dt.dok_lesen(d, 'kunden')['customers']
            check(f'{w}: zusammenführen setzt das Kundendokument wieder zusammen', code == 0 and k[0] == {**KUNDE, 'telefon': '040 2', 'email': 'neu@test.invalid', 'login': {**KUNDE['login'], 'sv': 9}}
                  and k[1] == KUNDE2 and k[2] == {'id': 'kcccccccccccc', 'firma': 'Rest KG', 'email': 'rest@test.invalid', 'notiz': 'aus Abbruch'}, (out, k))
            check(f'{w}: Bestell-Einstellungen wieder mit Adressen, Auszug entfernt, daten-intern leer', dt.dok_lesen(d, 'bestellung').get('to') == ['neu@team.invalid']
                  and 'empfaenger' not in dt.dok_lesen(d, 'bestellung') and dt.dok_lesen(d, 'artikelauszug') is None and dt.dok_lesen(d, 'bestand') is not None
                  and dt.dok_lesen(d, 'kundenstamm') is None and dt.leer(i) and not (d / '.daten-getrennt').exists())
            r = php_lib("echo json_encode([customers_load()['customers'][0]['wawi'], order_settings()['to'], stock_codes()]);", d)
            check(f'{w}: danach liest die Anwendung wieder alles aus einem Ordner', json.loads(r or 'null') == [KUNDE['wawi'], ['neu@team.invalid'], {'100': True}], r)

# ─────────────── Altbestand des Speicher-Umbaus: inaktive Datenbank im gemeinsamen Ordner ───────────────
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau2(t); i = t / 'daten-intern'
    subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
    subprocess.run([sys.executable, str(DB), 'rollback', str(d), '--offline'], check=True, capture_output=True)
    code, out = lauf('pruefen', str(d), str(i))
    check('inaktive Datenbank: pruefen nennt sie als Rest des Speicher-Umbaus', code == 0 and '.sqlite/store.sqlite' in out, out)
    code, out = lauf('trennen', str(d), str(i), '--offline')
    check('inaktive Datenbank im gemeinsamen Ordner: trennen bricht ab, nichts verändert', code == 1 and 'inaktive Datenbank' in out
          and not (d / '.daten-getrennt').exists() and dt.leer(i) and (d / '.sqlite/store.sqlite').is_file(), out)
    shutil.rmtree(d / '.sqlite')
    code, out = lauf('trennen', str(d), str(i), '--offline')
    check('nach dem Archivieren der inaktiven Datenbank trennt es wieder', code == 0 and (d / '.daten-getrennt').is_file(), out)

# ─────────────── Trennstufe 3 (ADR-007 Stufe 2c): Veröffentlichtes maßgeblich innen, Kundenseite nur eine Kopie ───────────────
VER = dt.veroeffentlicht()
check('Stufe 3: Angebote, Sicherheit, Firewall, Wartung, Fracht, Bestellfunktion veröffentlicht; Kunden und Protokoll nicht',
      {'angebot', 'angebote', 'einzelangebote', 'sicherheit', 'firewall', 'wartung', 'fracht', 'bestellung', 'artikelauszug', 'postausgang-stand'} <= set(VER)
      and 'kunden' not in VER and 'logins' not in VER and dt.veroeffentlicht(stufe=2) == [] and not any(dt.ist_intern(n, ks3) for n in VER))
for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} 2→3'
        doc(d, 'sicherheit', {'idleMinutes': 30, 'pwMin': 12}); doc(d, 'firewall', {'aktiv': True})
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '2')
        code, out = lauf('pruefen', str(d), str(i), '--stufe', '3')
        check(f'{w}: pruefen nennt die veröffentlichten Dokumente', code == 0 and 'Trennstufe 2 → 3' in out and 'sicherheit' in out and 'veröffentlicht' in out, out)
        code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '3')
        check(f'{w}: trennen auf Stufe 3: maßgeblicher Stand innen, Kopie bleibt außen', code == 0 and (d / '.daten-getrennt').read_text() == '3\n'
              and dt.dok_lesen(i, 'sicherheit') == dt.dok_lesen(d, 'sicherheit') == {'idleMinutes': 30, 'pwMin': 12}
              and dt.dok_lesen(i, 'angebot') == dt.dok_lesen(d, 'angebot') == {'items': [1]} and dt.dok_lesen(i, 'kunden') is None, out)
        code, out = lauf('pruefen', str(d), str(i), '--stufe', '3')
        check(f'{w}: danach nichts mehr zu tun', code == 0 and not [z for z in out.splitlines() if z.startswith('  ')], out)
        # Mitarbeiterseite schreibt innen und legt die Kopie ab – in Transaktionen erst nach deren Abschluss, nie bei Rücksetzen
        r = php_lib("with_lock('sicherheit', function () { store_write('sicherheit', ['idleMinutes' => 20, 'pwMin' => 14]); }); echo json_encode(store_read('sicherheit'));", d, i)
        check(f'{w}: Mitarbeiterseite schreibt innen, Kopie außen gleich', json.loads(r or 'null') == {'idleMinutes': 20, 'pwMin': 14}
              and dt.dok_lesen(i, 'sicherheit') == dt.dok_lesen(d, 'sicherheit') == {'idleMinutes': 20, 'pwMin': 14}, r)
        r = php_lib("try { with_lock('sicherheit', function () { store_write('sicherheit', ['idleMinutes' => 1]); throw new RuntimeException('Abbruch'); }); } catch (RuntimeException $e) { echo $e->getMessage(); }", d, i)
        if art == 'sqlite':
            check(f'{w}: abgebrochene Änderung erreicht weder innen noch die Kopie', 'Abbruch' in r and dt.dok_lesen(d, 'sicherheit') == dt.dok_lesen(i, 'sicherheit') == {'idleMinutes': 20, 'pwMin': 14}, r)
        else:   # Dateien kennen keine Transaktion: Stand innen und Kopie bleiben gleich
            check(f'{w}: ohne Transaktion (Dateien) bleiben Stand innen und Kopie gleich', 'Abbruch' in r and dt.dok_lesen(d, 'sicherheit') == dt.dok_lesen(i, 'sicherheit') == {'idleMinutes': 1}, r)
        if art == 'dateien':   # ohne Transaktion (Dateien): die Änderung bleibt innen – die Kopie folgt beim Abgleich
            php_lib("store_write('sicherheit', ['idleMinutes' => 20, 'pwMin' => 14]); echo 1;", d, i)
        r = php_lib("store_write('wartung', ['aktiv' => false]); store_delete('wartung'); echo json_encode([store_read('wartung'), store_read('firewall')]);", d, i)
        check(f'{w}: Löschen entfernt auch die Kopie', json.loads(r or 'null') == [None, {'aktiv': True}] and dt.dok_lesen(d, 'wartung') is None and dt.dok_lesen(i, 'wartung') is None, r)
        # Kundenseite: liest die Kopie, schreiben und sperren abgelehnt
        r = php_lib("echo json_encode(store_read('sicherheit'));", d)
        check(f'{w}: Kundenseite liest die Kopie', json.loads(r or 'null') == {'idleMinutes': 20, 'pwMin': 14}, r)
        r = php_lib("$x = []; foreach (['store_write' => fn() => store_write('sicherheit', ['pwMin' => 1]), 'with_lock' => fn() => with_lock('firewall', fn() => 1), 'store_delete' => fn() => store_delete('angebot')] as $k => $f) { try { $f(); $x[$k] = 'erlaubt'; } catch (StoreKeinZugang $e) { $x[$k] = 'abgelehnt'; } } echo json_encode($x);", d)
        check(f'{w}: Kundenseite kann Veröffentlichtes nicht schreiben, sperren oder löschen', json.loads(r or 'null') == {'store_write': 'abgelehnt', 'with_lock': 'abgelehnt', 'store_delete': 'abgelehnt'}
              and dt.dok_lesen(d, 'angebot') == {'items': [1]}, r)
        # übernommene Kundenseite verändert die Kopie direkt: Mitarbeiterseite liest weiter innen, der Abgleich stellt her und meldet
        # ohne jeden Eingriff am Zeitstempel: die Einstufung „fremd“ hängt nur am Inhalt (Audit run-3,
        # storage/kopien_abgleichen-mtime-meldung-umgehbar – ein touch()/utime der Kundenseite unterdrückte die Meldung)
        dt.dok_schreiben(d, 'sicherheit', {'idleMinutes': 999, 'pwMin': 1})
        if art == 'dateien':
            os.utime(d / 'sicherheit.php', (0, 0))
        else:
            with sqlite3.connect(d / '.sqlite/store.sqlite') as c: c.execute("UPDATE documents SET mtime=0 WHERE name='sicherheit'")
        r = php_lib("echo json_encode(store_read('sicherheit'));", d, i)
        check(f'{w}: Mitarbeiterseite liest unbeirrt den internen Stand', json.loads(r or 'null') == {'idleMinutes': 20, 'pwMin': 14}, r)
        r = php_lib("echo json_encode(store_kopien_abgleichen()); echo json_encode(store_kopien_abgleichen());", d, i)
        check(f'{w}: Abgleich stellt die Kopie wieder her und meldet die fremde Änderung auch mit zurückgesetztem Zeitstempel',
              r == '{"sicherheit":true}[]' and dt.dok_lesen(d, 'sicherheit') == {'idleMinutes': 20, 'pwMin': 14}, r)
        dt.dok_loeschen(d, 'firewall')
        r = php_lib("echo json_encode(store_kopien_abgleichen());", d, i)
        check(f'{w}: gelöschte Kopie wird ebenfalls wiederhergestellt', r == '{"firewall":false}' and dt.dok_lesen(d, 'firewall') == {'aktiv': True}, r)
        # Zusammenführen: der interne Stand ersetzt die (ggf. veränderte) Kopie
        dt.dok_schreiben(d, 'sicherheit', {'idleMinutes': 999})
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'{w}: zusammenführen von Stufe 3: interner Stand gilt, daten-intern leer', code == 0 and dt.dok_lesen(d, 'sicherheit') == {'idleMinutes': 20, 'pwMin': 14}
              and dt.dok_lesen(d, 'angebot') == {'items': [1]} and dt.leer(i) and dt.dok_lesen(d, 'kunden')['customers'][0]['email'] == KUNDE['email'], out)

# ─────────────── Trennstufe 4 (ADR-007 Stufe 2d): Protokoll der Mitarbeiterseite innen, Kundenseite schreibt kundenprotokoll/* ───────────────
MONAT = time.strftime('%Y-%m', time.gmtime())
A1, A2, K1 = {'t': '1', 'a': 'user'}, {'t': '3', 'a': 'user'}, {'t': '2', 'a': 'kunde_login'}
check('Protokolle vereinen: sortiert, gleiche Einträge bleiben, ein wiederholter Lauf fügt nichts erneut hinzu',
      dt.protokoll_vereinen([A1, A2], [K1, K1]) == [A1, K1, K1, A2] and dt.protokoll_vereinen([A1, K1, K1, A2], [K1, K1]) == [A1, K1, K1, A2])
for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} 3→4'
        doc(d, 'protokoll/' + MONAT, [{'t': MONAT + '-01T08:00:00Z', 'u': 'erika', 'a': 'customers', 's': 'Kunde bearbeitet', 'd': [{'f': 'E-Mail', 'from': 'a@x.invalid', 'to': 'b@x.invalid'}]}])
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        lauf('trennen', str(d), str(i), '--offline', '--stufe', '3')
        code, out = lauf('trennen', str(d), str(i), '--offline', '--stufe', '4')
        check(f'{w}: trennen auf Stufe 4: Protokoll der Mitarbeiterseite innen', code == 0 and (d / '.daten-getrennt').read_text() == '4\n'
              and dt.dok_lesen(d, 'protokoll/' + MONAT) is None and dt.dok_lesen(i, 'protokoll/' + MONAT)[0]['u'] == 'erika', out)
        r = php_lib("audit('kunde_login', 'Kunde angemeldet', [], ['username' => 'kunde:test', 'name' => 'Test GmbH', 'role' => 'kunde']); echo json_encode([store_read('protokoll/" + MONAT + "'), protokoll_monate()]);", d)
        k = dt.dok_lesen(d, 'kundenprotokoll/' + MONAT) or []
        check(f'{w}: Kundenseite schreibt ins eigene Protokoll und sieht das der Mitarbeiterseite nicht', json.loads(r or '[1]')[0] is None
              and [e['a'] for e in k] == ['kunde_login'] and 'erika' not in json.dumps(k), (r, k))
        r = php_lib("audit('user', 'Nutzer geändert', [], ['username' => 'admin', 'name' => 'Admin', 'role' => 'admin']); echo json_encode([array_column(protokoll_monat('" + MONAT + "'), 'a'), protokoll_monate()]);", d, i)
        v = json.loads(r or 'null') or [[], []]
        check(f'{w}: Mitarbeiterseite schreibt innen und liest beide Protokolle zusammen (zeitlich sortiert)', sorted(v[0]) == ['customers', 'kunde_login', 'user'] and v[0][0] == 'customers' and v[1][:1] == [MONAT] and v[1].count(MONAT) == 1   # aktueller Monat einmal und zuerst; aufbau() legt zusätzlich protokoll/2026-11 an (ab Dezember 2026 ein zweiter Monat)
              and [e['a'] for e in dt.dok_lesen(i, 'protokoll/' + MONAT)] == ['customers', 'user'] and [e['a'] for e in dt.dok_lesen(d, 'kundenprotokoll/' + MONAT)] == ['kunde_login'], r)
        # alte Monate der Kundenseite räumt auch die Mitarbeiterseite (Aufbewahrung)
        dt.dok_schreiben(d, 'kundenprotokoll/2020-01', [{'t': '2020-01-01T00:00:00Z', 'a': 'kunde_login'}])
        php_lib("audit('user', 'Nutzer geändert', [], ['username' => 'admin', 'name' => 'Admin', 'role' => 'admin']); echo 1;", d, i)
        check(f'{w}: Aufbewahrung gilt auch für das Protokoll der Kundenseite', dt.dok_lesen(d, 'kundenprotokoll/2020-01') is None)
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        p = dt.dok_lesen(d, 'protokoll/' + MONAT) or []
        check(f'{w}: zusammenführen vereint beide Protokolle (sortiert, nichts doppelt)', code == 0 and sorted(e['a'] for e in p) == ['customers', 'kunde_login', 'protokoll_aufbewahrung', 'user', 'user'] and p == sorted(p, key=lambda e: e['t'])
              and dt.dok_namen(d, 'kundenprotokoll/') == [] and not (d / 'kundenprotokoll').exists() and dt.leer(i), (out, [e['a'] for e in p]))
        r = php_lib("echo json_encode(array_column(protokoll_monat('" + MONAT + "'), 'a'));", d)
        check(f'{w}: danach liest die Anwendung das vereinte Protokoll', sorted(json.loads(r or '[]')) == ['customers', 'kunde_login', 'protokoll_aufbewahrung', 'user', 'user'], r)

# ─────────────── Trennstufe 5 (ADR-007 Stufe 2e): Zähler, Anmeldeversuche und Live-Verkehr je Seite ───────────────
check('Stufe 5: Anmeldeversuche, Benutzernamen, Firewall-Zähler, Verkehr je Seite', dt.je_seite() == ['anmeldenamen', 'fw_zaehler', 'logins', 'verkehr']
      and dt.je_seite(stufe=4) == [] and not any(dt.ist_intern(n, dt.kundenseite()) for n in dt.je_seite()))
check('je Seite vereinen: Listen zeitlich, Schlüssel zusammen', dt.je_seite_vereinen([{'t': 3}], [{'t': 1}, {'t': 2}]) == [{'t': 1}, {'t': 2}, {'t': 3}]
      and dt.je_seite_vereinen({'a': 1}, {'b': 2}) == {'a': 1, 'b': 2})
for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} 4→5'
        doc(d, 'verkehr', [{'t': 100, 'ip': '198.51.100.9', 'u': 'erika', 'q': 'action=hr_personal'}])
        doc(d, 'logins', {'m|198.51.100.9': {'ip': '198.51.100.9', 'n': 3, 'bereich': 'mitarbeiter', 't': 100}})
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        lauf('trennen', str(d), str(i), '--offline', '--stufe', '4')
        code, out = lauf('trennen', str(d), str(i), '--offline')
        check(f'{w}: trennen auf Stufe 5: bisherige Zähler und Verkehr innen, außen beginnt die Kundenseite neu', code == 0 and (d / '.daten-getrennt').read_text() == '5\n'
              and dt.dok_lesen(d, 'verkehr') is None and dt.dok_lesen(d, 'logins') is None and dt.dok_lesen(i, 'verkehr')[0]['u'] == 'erika', out)
        code, out = lauf('pruefen', str(d), str(i))
        check(f'{w}: danach nichts mehr zu tun', code == 0 and not [z for z in out.splitlines() if z.startswith('  ')], out)
        r = php_lib("store_write('verkehr', [['t' => 200, 'ip' => '203.0.113.5', 'u' => '', 'q' => 'action=offer']]); store_write('logins', ['k|203.0.113.5' => ['ip' => '203.0.113.5', 'n' => 1, 'bereich' => 'kunde', 't' => 200]]); echo json_encode([store_read('verkehr'), store_read('logins')]);", d)
        v = json.loads(r or 'null') or [None, None]
        check(f'{w}: Kundenseite schreibt und liest nur ihre eigenen Zähler und ihren Verkehr', [e['ip'] for e in v[0]] == ['203.0.113.5'] and list(v[1]) == ['k|203.0.113.5']
              and 'erika' not in r and dt.dok_lesen(i, 'verkehr')[0]['u'] == 'erika', r)
        r = php_lib("store_write('verkehr', array_merge(store_read('verkehr') ?? [], [['t' => 300, 'ip' => '198.51.100.9', 'u' => 'erika', 'q' => 'action=log']])); echo json_encode([array_column(fw_verkehr_alle(), 't'), array_keys(logins_alle()), store_aussen_lesen('verkehr') !== null]);", d, i)
        check(f'{w}: Mitarbeiterseite schreibt innen und sieht beide Seiten zusammen', json.loads(r or 'null') == [[100, 200, 300], ['m|198.51.100.9', 'k|203.0.113.5'], True]
              and [e['t'] for e in dt.dok_lesen(i, 'verkehr')] == [100, 300] and [e['t'] for e in dt.dok_lesen(d, 'verkehr')] == [200], r)
        r = php_lib("store_aussen_aendern('logins', function (array $a) { unset($a['k|203.0.113.5']); return $a; }); echo json_encode(array_keys(logins_alle()));", d, i)
        check(f'{w}: Mitarbeiterseite hebt eine Sperre der Kundenseite auf', json.loads(r or 'null') == ['m|198.51.100.9'] and dt.dok_lesen(d, 'logins') in ([], {}), (r, dt.dok_lesen(d, 'logins')))
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'{w}: zusammenführen vereint beide Seiten', code == 0 and [e['t'] for e in dt.dok_lesen(d, 'verkehr')] == [100, 200, 300]
              and 'm|198.51.100.9' in dt.dok_lesen(d, 'logins') and dt.leer(i), out)

# ─────────────── Wie im Betrieb: von Stufe 1 (seit 04.11.2026) in einem Schritt auf die höchste Stufe und zurück ───────────────
for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} 1→{dt.ZIELSTUFE}'
        doc(d, 'protokoll/' + MONAT, [{'t': MONAT + '-01T08:00:00Z', 'u': 'erika', 'a': 'customers', 's': 'Kunde bearbeitet'}])
        doc(d, 'verkehr', [{'t': 100, 'ip': '198.51.100.9', 'u': 'erika', 'q': 'action=log'}]); doc(d, 'sicherheit', {'idleMinutes': 30})
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        lauf('trennen', str(d), str(i), '--offline', '--stufe', '1')
        vorher = {n: dt.dok_lesen(d, n) or dt.dok_lesen(i, n) for n in ('kunden', 'bestellung', 'bestand', 'stammdaten', 'mailkonto', 'protokoll/' + MONAT, 'verkehr', 'sicherheit', 'angebot', 'hr-personal')}
        code, out = lauf('trennen', str(d), str(i), '--offline')
        aussen = json.dumps({n: dt.dok_lesen(d, n) for n in ('kunden', 'bestellung', 'bestand', 'stammdaten', 'mailkonto', 'protokoll/' + MONAT, 'verkehr')})
        check(f'{w}: ein Schritt auf die höchste Stufe; außen nichts Internes mehr', code == 0 and (d / '.daten-getrennt').read_text() == f'{dt.ZIELSTUFE}\n'
              and not any(x in aussen for x in ('einkauf@test.invalid', 'Weg 1', 'kreditlimit', 'team@test.invalid', '"ek"', 'smtp.test.invalid', 'erika'))
              and dt.dok_lesen(i, 'sicherheit') == dt.dok_lesen(d, 'sicherheit') == {'idleMinutes': 30}, (out, aussen[:300]))
        r = php_lib("echo json_encode([customers_load()['customers'][0]['email'], order_settings()['to'], array_column(protokoll_monat('" + MONAT + "'), 'u'), array_column(fw_verkehr_alle(), 'u'), store_read('sicherheit')]);", d, i)
        check(f'{w}: Mitarbeiterseite sieht alles wie vorher', json.loads(r or 'null') == ['einkauf@test.invalid', ['team@test.invalid', 'chef@test.invalid'], ['erika'], ['erika'], {'idleMinutes': 30}], r)
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        nachher = {n: dt.dok_lesen(d, n) for n in vorher}
        check(f'{w}: zusammenführen: alles wieder wie auf Stufe 0 (ohne Verlust)', code == 0 and nachher == vorher and dt.leer(i) and not (d / '.daten-getrennt').exists(),
              (out, [n for n in vorher if nachher[n] != vorher[n]]))

# ─────────────── Abbruch beim Aufräumen des Zusammenführens (daten/ schon ohne Kennzeichen, daten-intern noch markiert) ───────────────
# Erneutes zusammenfuehren vollendet ohne Verlust; ohne Vermerk (Kennzeichen von außen entfernt) repariert es nichts automatisch.
def abbrechen(name, ab):
    """dt.<name> scheitert ab dem ab-ten Aufruf wie ein Abbruch (Strom, SSH); liefert die Rücknahme."""
    echt, n = getattr(dt, name), [0]
    def f(*a, **k):
        n[0] += 1
        if n[0] >= ab:
            raise OSError('Abbruch (Test)')
        return echt(*a, **k)
    setattr(dt, name, f)
    return lambda: setattr(dt, name, echt)


NAMEN = ('kunden', 'bestellung', 'bestand', 'stammdaten', 'mailkonto', 'protokoll/' + MONAT, 'verkehr', 'sicherheit', 'angebot', 'hr-personal', 'nutzer', 'crm-kunden')
KP = {'t': MONAT + '-02T09:00:00Z', 'a': 'kunde_login'}
for art in ('dateien', 'sqlite'):
    # ablage_dateien: 2. Aufruf = Beginn des Aufräumens (gleich nach dem Kennzeichen); dok_loeschen: nach dem Entfernen der internen Kopien
    for stelle, name, ab in (('gleich nach dem Umschalten', 'ablage_dateien', 2), ('mitten im Aufräumen', 'dok_loeschen', 1)):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art}, Abbruch {stelle}'
            doc(d, 'protokoll/' + MONAT, [{'t': MONAT + '-01T08:00:00Z', 'u': 'erika', 'a': 'customers'}])
            doc(d, 'verkehr', [{'t': 100, 'ip': '198.51.100.9', 'u': 'erika', 'q': 'action=log'}]); doc(d, 'sicherheit', {'idleMinutes': 30})
            if art == 'sqlite':
                subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
            vorher = {n: dt.dok_lesen(d, n) for n in NAMEN}
            vorher['protokoll/' + MONAT] = vorher['protokoll/' + MONAT] + [KP]
            lauf('trennen', str(d), str(i), '--offline')
            dt.dok_schreiben(d, 'kundenprotokoll/' + MONAT, [KP])   # die Kundenseite hat seit der Trennung protokolliert
            ruecknahme = abbrechen(name, ab)
            try:
                dt.zusammenfuehren(d.resolve(), i.resolve(), dt.REGELN)
            except OSError:
                pass
            finally:
                ruecknahme()
            check(f'{w}: Testvoraussetzung – daten/ ohne Kennzeichen, daten-intern markiert, Vermerk gesetzt',
                  not (d / '.daten-getrennt').exists() and (i / '.daten-intern').is_file() and (i / '.zusammengefuehrt').is_file())
            r = php_lib("try { store_read('nutzer'); echo 'gelesen'; } catch (RuntimeException $e) { echo $e->getMessage(); }", d, i)
            check(f'{w}: Mitarbeiterseite liest in diesem Zustand nicht still falsch', 'widersprüchlich' in r, r)
            code, out = lauf('pruefen', str(d), str(i))
            check(f'{w}: pruefen nennt den Abbruch und den Weg', code == 0 and 'erneut zusammenfuehren' in out, out)
            code, out = lauf('trennen', str(d), str(i), '--offline')
            check(f'{w}: trennen verweigert (sonst löschte ein späteres zusammenfuehren getrennte Daten)', code == 1 and 'erst erneut zusammenfuehren' in out
                  and (i / '.zusammengefuehrt').is_file() and not (d / '.daten-getrennt').exists(), out)
            code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
            nachher = {n: dt.dok_lesen(d, n) for n in NAMEN}
            check(f'{w}: erneutes zusammenfuehren vollendet ohne Verlust', code == 0 and nachher == vorher and dt.leer(i)
                  and 'fortgesetzt' in out and 'Datensätze' not in out and not (d / '.daten-getrennt').exists() and dt.dok_namen(d, 'kundenprotokoll/') == [] and dt.dok_lesen(d, 'kundenstamm') is None,
                  (out, [n for n in vorher if nachher[n] != vorher[n]]))
            r = php_lib("echo json_encode([store_stufe(), store_read('hr-personal'), customers_load()['customers'][0]['email']]);", d, i)
            check(f'{w}: danach liest die Mitarbeiterseite alles aus daten/', r.startswith('[') and json.loads(r) == [0, vorher['hr-personal'], KUNDE['email']], r)
            code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
            check(f'{w}: dritter Aufruf: nichts mehr zusammenzuführen', code == 1 and 'nicht getrennt' in out, out)
            code, out = lauf('trennen', str(d), str(i), '--offline')
            check(f'{w}: danach wieder trennbar', code == 0 and (i / '.daten-intern').is_file() and not (i / '.zusammengefuehrt').exists(), out)
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau2(t); i = t / 'daten-intern'
    lauf('trennen', str(d), str(i), '--offline')
    (d / '.daten-getrennt').unlink()   # von außen entfernt (daten/ ist im Kundencontainer beschreibbar), kein Vermerk
    davor = (baum(d), baum(i))
    code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
    check('Kennzeichen in daten/ ohne Vermerk entfernt: zusammenfuehren repariert nicht automatisch, nichts geändert',
          code == 1 and 'Nicht automatisch reparieren' in out and (baum(d), baum(i)) == davor, out)
# Abbruch zwischen Vermerk und Umschalten: beide Kennzeichen stehen, die Anwendung läuft getrennt weiter und speichert innen eine
# neue Fassung. Erneutes zusammenfuehren darf sie nicht beim Aufräumen löschen (Fortsetzung nur ohne Kennzeichen in daten/).
for art, meldung in (('dateien', 'Datei gibt es in beiden Ordnern mit verschiedenem Inhalt'), ('sqlite', 'Datensatz in beiden Datenbanken mit verschiedenem Inhalt')):
    for geaendert in (True, False):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art}, Abbruch nach dem Vermerk' + (', innen geändert' if geaendert else '')
            if art == 'sqlite':
                subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
            vorher = {n: dt.dok_lesen(d, n) for n in NAMEN}
            lauf('trennen', str(d), str(i), '--offline')
            ruecknahme = abbrechen('aufraeumen', 1)
            try:
                dt.zusammenfuehren(d.resolve(), i.resolve(), dt.REGELN)
            except OSError:
                pass
            finally:
                ruecknahme()
            check(f'{w}: Testvoraussetzung – beide Kennzeichen und der Vermerk stehen',
                  (d / '.daten-getrennt').is_file() and (i / '.daten-intern').is_file() and (i / '.zusammengefuehrt').is_file())
            neu = {'personen': [{'name': 'nach dem Abbruch gespeichert'}]}
            if geaendert:
                dt.dok_schreiben(i, 'hr-personal', neu)
            code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
            if geaendert:
                check(f'{w}: erneutes zusammenfuehren bricht mit Meldung ab, die neue Fassung bleibt, getrennt wie zuvor',
                      code == 1 and meldung in out and dt.dok_lesen(i, 'hr-personal') == neu
                      and (d / '.daten-getrennt').is_file() and (i / '.daten-intern').is_file(), out)
            else:
                nachher = {n: dt.dok_lesen(d, n) for n in NAMEN}
                check(f'{w}: erneutes zusammenfuehren vollendet über den vergleichenden Weg ohne Verlust',
                      code == 0 and nachher == vorher and dt.leer(i) and not (d / '.daten-getrennt').exists(),
                      (out, [n for n in vorher if nachher[n] != vorher[n]]))

# ─────────────── Wie auf dem Server am 05.11.2026: Stufe 1 → 5 in einem Schritt, danach gleicht der Postausgang die Kopien ab ───────────────
# Das veröffentlichte Dokument bestellung entsteht innen aus dem Original – es darf dort keine Empfängeradressen behalten, sonst bringt
# der Abgleich sie in die Kopie zurück (und die Kundenseite sieht 0 Empfänger: Bestellfunktion aus).
for art in ('dateien', 'sqlite'):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau2(t); i = t / 'daten-intern'; w = f'{art} 1→{dt.ZIELSTUFE} mit Abgleich'
        doc(d, 'verkehr', [{'t': 100, 'ip': '198.51.100.9', 'u': 'erika', 'q': 'action=log'}])
        if art == 'sqlite':
            subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        lauf('trennen', str(d), str(i), '--offline', '--stufe', '1')
        code, out = lauf('trennen', str(d), str(i), '--offline')
        innen = dt.dok_lesen(i, 'bestellung')
        check(f'{w}: Plan beschriftet Zähler/Verkehr als je Seite (nicht als veröffentlicht)', 'verkehr (je Seite' in out and 'verkehr (veröffentlicht' not in out, out[-600:])
        check(f'{w}: bestellung innen ohne Adressen, mit Anzahl', code == 0 and isinstance(innen, dict) and 'to' not in innen and innen.get('empfaenger') == 2
              and innen.get('enabled') is True, (out[-300:], innen))
        r = php_lib("echo json_encode(store_kopien_abgleichen());", d, i)   # wie der Postausgang alle 5 Sekunden
        aussen = dt.dok_lesen(d, 'bestellung')
        check(f'{w}: nach dem Abgleich außen weiter ohne Adressen, Anzahl 2', isinstance(aussen, dict) and 'to' not in aussen and aussen.get('empfaenger') == 2, (r, aussen))
        r = php_lib("echo json_encode(order_settings()['empfaenger']);", d)
        check(f'{w}: Kundenseite sieht 2 Empfänger (Bestellfunktion bleibt an)', r == '2', r)
        r = php_lib("echo json_encode(order_settings()['to']);", d, i)
        check(f'{w}: Mitarbeiterseite kennt die Adressen (bestellung-empfaenger)', json.loads(r or 'null') == ['team@test.invalid', 'chef@test.invalid'], r)
        code, out = lauf('pruefen', str(d), str(i), '--offline')
        check(f'{w}: Status danach ohne „kürzen“', code == 0 and 'kürzen' not in out, out)
        # Reparatur eines Servers, der mit dem fehlerhaften Stand getrennt hat: Adressen innen und außen, keine Anzahl
        kaputt = {'enabled': True, 'to': ['team@test.invalid', 'chef@test.invalid'], 'copy': True, 'updatedAt': 'y', 'updatedBy': 'admin'}
        dt.dok_schreiben(i, 'bestellung', kaputt); dt.dok_schreiben(d, 'bestellung', kaputt)
        code, out = lauf('pruefen', str(d), str(i), '--offline')
        meldet = 'kürzen' in out
        code, out = lauf('trennen', str(d), str(i), '--offline')
        php_lib("store_kopien_abgleichen();", d, i)
        check(f'{w}: erneutes „trennen“ repariert den Stand des fehlerhaften Werkzeugs (Status meldet es vorher)', meldet and code == 0
              and all('to' not in dt.dok_lesen(r, 'bestellung') and dt.dok_lesen(r, 'bestellung').get('empfaenger') == 2 for r in (d, i))
              and php_lib("echo json_encode(order_settings()['empfaenger']);", d) == '2', out[-300:])

# ─────────────── Ein Vorgang über beide Datenbanken: ganz oder gar nicht (with_lock_in, store_beitreten) ───────────────
# Mitarbeiterseite mit getrennten Daten in SQLite: zwei Datenbanken. Die äußerste Sperre schließt beide gemeinsam ab – wie mit
# gemeinsamen Daten bleibt ein abgebrochener Vorgang ganz ungespeichert (vorher: der äußere Teil blieb schon gespeichert).
for stufe in (1, dt.ZIELSTUFE):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau(t); i = t / 'daten-intern'; w = f'sqlite Stufe {stufe}'
        subprocess.run([sys.executable, str(DB), 'migrate', str(d), '--offline'], check=True, capture_output=True)
        lauf('trennen', str(d), str(i), '--offline', '--stufe', str(stufe))
        lesen = "echo json_encode([store_read('entwurf'), store_read('kunden'), empty($GLOBALS['store_tx'])]);"
        r = php("try { with_lock('entwurf', function () { store_write('entwurf', ['x' => 1]); "
                "with_lock('kunden', function () { store_write('kunden', ['customers' => [], 'neu' => 1]); }); "
                "throw new RuntimeException('Abbruch'); }); } catch (RuntimeException $e) { } " + lesen, d, i)
        check(f'{w}: Abbruch nach abgeschlossener innerer Sperre im anderen Bereich → beide unverändert', json.loads(r or 'null') == [None, {'customers': []}, True], r)
        r = php("try { with_lock('entwurf', function () { store_write('entwurf', ['x' => 1]); store_write('kunden', ['customers' => [], 'neu' => 1]); "
                "throw new RuntimeException('Abbruch'); }); } catch (RuntimeException $e) { } " + lesen, d, i)
        check(f'{w}: Abbruch nach Schreiben in den anderen Bereich ohne eigene Sperre → beide unverändert', json.loads(r or 'null') == [None, {'customers': []}, True], r)
        r = php("with_lock('entwurf', function () { store_write('entwurf', ['x' => 1]); "
                "try { with_lock('kunden', function () { store_write('kunden', ['customers' => [], 'neu' => 1]); throw new RuntimeException('innen'); }); } "
                "catch (RuntimeException $e) { } }); " + lesen, d, i)
        check(f'{w}: abgefangener Fehler der inneren Sperre setzt nur deren Bereich zurück', json.loads(r or 'null') == [{'x': 1}, {'customers': []}, True], r)
        r = php("with_lock('entwurf', function () { store_write('entwurf', ['x' => 2]); store_write('kunden', ['customers' => [], 'neu' => 2]); }); " + lesen, d, i)
        check(f'{w}: erfolgreicher Vorgang speichert in beiden, danach keine offene Transaktion', json.loads(r or 'null') == [{'x': 2}, {'customers': [], 'neu': 2}, True], r)
        check(f'{w}: Entwurf liegt innen, Kunden außen', 'entwurf' in zeilen(i) and 'entwurf' not in zeilen(d) and 'kunden' in zeilen(d) and 'kunden' not in zeilen(i))

# ─────────────── Verweise als Ordnername, Reste eines Abbruchs (daten/ ist im Container beschreibbar) ───────────────
# Wie tests/deploy/test_sichern.sh und test_postfach_schluessel.sh: ein dort angelegter Verweis darf dieses als root
# laufende Werkzeug nie aus den beiden Datenordnern herausschreiben lassen – auch nicht als Ordnername.
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau(t); i = t / 'daten-intern'; (t / 'opfer').mkdir()
    i.mkdir(); os.symlink(t / 'opfer', i / 'protokoll')
    code, out = lauf('trennen', str(d), str(i), '--offline')
    check('trennen: Verweis als Ordnername in daten-intern → Abbruch, nichts außerhalb angelegt',
          code == 1 and 'Verweis als Ordnername' in out and not any((t / 'opfer').iterdir())
          and (d / 'protokoll/2026-11.php').is_file(), out)
    shutil.rmtree(i)
    code, out = lauf('trennen', str(d), str(i), '--offline')
    check('trennen: Gegenprobe ohne Verweis läuft wie bisher', code == 0 and (i / 'protokoll/2026-11.php').is_file(), out)

for ordner in ('protokoll', 'dateien'):   # Dokument-Unterordner und Dateiablage
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); d = aufbau(t); i = t / 'daten-intern'; (t / 'opfer').mkdir()
        subprocess.run([sys.executable, str(SKRIPT), 'trennen', str(d), str(i), '--offline'], check=True, capture_output=True)
        os.symlink(t / 'opfer', d / ordner)
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'zusammenführen: Verweis als Ordnername {ordner}/ in daten/ → Abbruch, nichts außerhalb angelegt',
              code == 1 and 'Verweis als Ordnername' in out and not any((t / 'opfer').iterdir())
              and (i / 'protokoll/2026-11.php').is_file() and (i / 'dateien/qs/ab/ab12.bin').is_file(), out)
        (d / ordner).unlink()
        code, out = lauf('zusammenfuehren', str(d), str(i), '--offline')
        check(f'zusammenführen: Gegenprobe ohne Verweis ({ordner}/) läuft wie bisher',
              code == 0 and (d / 'protokoll/2026-11.php').is_file() and (d / 'dateien/qs/ab/ab12.bin').read_bytes() == b'PDF-Inhalt', out)

# Sperrdatei als Verweis (daten/ ist im Container beschreibbar): root legt das Ziel auf dem Wirt nie an
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau(t); i = t / 'daten-intern'
    (d / '.storage.lock').symlink_to(t / 'wirt-nologin')
    ergebnisse = [lauf(befehl, str(d), str(i), *extra) for befehl, extra in (('pruefen', ()), ('trennen', ('--offline',)))]
    check('Sperrdatei als Verweis: pruefen und trennen brechen ab, Ziel nicht angelegt, nichts getrennt',
          all(code == 1 for code, _ in ergebnisse) and not (t / 'wirt-nologin').exists() and not (d / '.daten-getrennt').exists(), ergebnisse)

# Zwischendateien eines abgebrochenen Schreibvorgangs: sie tragen den vollen Inhalt und dürfen nicht im gemeinsamen Ordner bleiben
with tempfile.TemporaryDirectory() as t:
    t = Path(t); d = aufbau(t); i = t / 'daten-intern'
    for name in ('hr-personal.php.neu', 'nutzer.php.kopie', 'protokoll/2026-11.php.a1b2c3.tmp', 'angebot.php.neu'):
        (d / name).write_text(G + '{"geheim":1}')
    code, out = lauf('pruefen', str(d), str(i))
    check('pruefen nennt die Zwischendateien interner Dokumente (eingerückt, damit die Vorprüfung nicht „nichts zu tun“ meldet)',
          code == 0 and all(n in out for n in ('hr-personal.php.neu', 'nutzer.php.kopie', '2026-11.php.a1b2c3.tmp'))
          and 'angebot.php.neu' not in out, out)
    code, out = lauf('trennen', str(d), str(i), '--offline')
    check('trennen entfernt die Zwischendateien interner Dokumente, die der Kundenseite bleiben unberührt',
          code == 0 and not (d / 'hr-personal.php.neu').exists() and not (d / 'nutzer.php.kopie').exists()
          and not (d / 'protokoll').exists() and (d / 'angebot.php.neu').is_file(), out)

print(f'{ok_n}/{ok_n + fail_n} passed')
sys.exit(0 if fail_n == 0 else 1)
