"""Abwehrzentrale (lib/abwehr.php, lib/abwehr-waechter.php, Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md §10):
Sammeln (jede Art abgewiesener Anfragen, ohne Geheimnisse, gebündelt bei einer Flut, Angriffe werden nicht verdrängt),
Lernen (Wiederholungstäter, Netze, Programmkennungen, Köder und erfundene Funktionsnamen, Vergessen beim Freigeben, Ablehnen,
Ausschalten), Wächter (Übliches, Abwehrstufe rauf und runter, Fehlalarm, Konto probiert Funktionen, neues Anmeldeland),
Rechte und Oberfläche (1280/390 px, hell/dunkel). Nur Adressen aus Dokumentationsnetzen und erfundene Namen."""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client
from umgebung import BASE, SH, _storage_raw, abwehr_bremse_loesen, storage_raw, storage_sqlite, storage_write, trennstufe, until

PW = 'Sicheres-Passwort-1'
BROWSER = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
MUSTER = 'offer&q=%3Cscript%3E'
res = []


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def doc(name):
    raw = storage_raw(name) or 'null'
    return json.loads(raw.split('\n', 1)[1] if raw.startswith('<?php') else raw)


def roh(ip, query, ua=BROWSER, data=None, kopf=None):
    req = urllib.request.Request(BASE + '/api/?action=' + query, data=data,
                                 headers={'X-Forwarded-For': ip, 'User-Agent': ua, 'Content-Type': 'application/json', **(kopf or {})})
    try:
        r = urllib.request.urlopen(req, timeout=20)
    except urllib.error.HTTPError as ex:
        r = ex
    return r.code, r.read().decode('utf-8', 'replace')


def heute():
    return 'abwehr/' + time.strftime('%Y-%m-%d', time.gmtime())


def tag():
    return doc(heute()) or {'std': {}, 'liste': []}


def ereignisse(art=None, ip=None):
    return [e for e in tag()['liste'] if (art is None or e['a'] == art) and (ip is None or e['ip'] == ip)]


def gibt(art, ip, timeout=8):
    """Das Ereignis entsteht erst nach der Antwort – darauf warten"""
    return until(lambda: ereignisse(art, ip), timeout=timeout) or []


def abgelaufen(ip):
    """Automatische Sperre als abgelaufen speichern (statt eine Stunde zu warten)"""
    L = doc('sperrliste')
    L['auto'][ip]['bis'] = int(time.time()) - 1
    storage_write('sperrliste', L)
    z = doc('fw_zaehler') or {}
    z.pop(ip, None)
    storage_write('fw_zaehler', z)


def sperren(ip, ua=BROWSER, n=5, query=MUSTER):
    for _ in range(n):
        roh(ip, query, ua)
    return until(lambda: ip in ((doc('sperrliste') or {}).get('auto') or {}), timeout=8)


def minuten(ip):
    a = doc('sperrliste')['auto'][ip]
    return round((a['bis'] - time.time()) / 60)


def lage_schreiben(lage):
    """Lage samt der daraus abgeleiteten Stufe, wie abwehr_lage_aendern()"""
    storage_write('abwehr-lage', lage)
    storage_write('abwehr-stufe', {'stufe': lage.get('stufe', 0), 'bis': lage.get('bis', 0)})


def bewerten():
    """Wächter sofort noch einmal laufen lassen (sonst höchstens einmal je Minute): Merker im Zwischenspeicher verwerfen"""
    abwehr_bremse_loesen()
    A.call('status')


abwehr_bremse_loesen()   # Reste eines früheren Laufs im selben Arbeitsordner
A = Client('198.51.100.2')
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200
A.call('user_save', {'username': 'eddi', 'name': 'Eddi Editor', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
A.call('user_save', {'username': 'sina', 'name': 'Sina Sicht', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-78', 'mustChange': False,
                     'grant': ['sicherheit.sehen']})
E = Client('198.51.100.3')
assert E.call('login', {'username': 'eddi', 'password': 'Editor-Zugang-77'})[0] == 200

# ---------- Rechte ----------
AKT = {'sicherheit_abwehr_stufe': {'stufe': 1, 'stunden': 1}, 'sicherheit_abwehr_merkmal': {'art': 'ua', 'wert': 'x', 'zustand': 'aus'},
       'sicherheit_abwehr_vorfall': {'id': 'x', 'status': 'gesehen'}}
check('ohne Anmeldung gesperrt', Client('203.0.113.200').call('sicherheit_abwehr')[0] == 401
      and all(Client('203.0.113.200').call(a, d)[0] == 401 for a, d in AKT.items()))
check('Bearbeiter ohne Recht gesperrt', E.call('sicherheit_abwehr')[0] == 403 and all(E.call(a, d)[0] == 403 for a, d in AKT.items()))
S = Client('198.51.100.4')
assert S.call('login', {'username': 'sina', 'password': 'Editor-Zugang-78'})[0] == 200
sicht = S.call('sicherheit_abwehr')
check('„Sicherheit ansehen“ liest, bedient aber nicht', sicht[0] == 200 and all(S.call(a, d)[0] == 403 for a, d in AKT.items()), sicht[1].get('error'))
st, r = A.call('sicherheit_abwehr')
check('Ausgangslage: lernt, Stufe normal, sieben Gruppen, Quellen', st == 200 and r['abwehr']['lernt'] and r['abwehr']['stufe'] == 0
      and len(r['abwehr']['gruppen']) == 7 and {'Mitarbeiterseite', 'Wächter', 'Dateiprüfung', 'Protokoll-Prüfung'} <= {q['name'] for q in r['abwehr']['quellen']}, r)

# ---------- Sammeln ----------
roh('203.0.113.1', MUSTER)
roh('203.0.113.2', 'offer', ua='sqlmap/1.7.2#stable (https://sqlmap.org)')
roh('203.0.113.3', 'waf_probe&p=/wp-login.php')
roh('203.0.113.4', 'gibt_es_nicht')
roh('203.0.113.5', 'log')
roh('203.0.113.6', 'login', data=json.dumps({'username': 'admin', 'password': 'falsch-falsch'}).encode())
roh('203.0.113.7', 'offer&x=1', kopf={'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Dest': 'image'})
soll = {'203.0.113.1': 'muster', '203.0.113.2': 'werkzeug', '203.0.113.3': 'falle', '203.0.113.4': 'anfrage', '203.0.113.5': 'anonym',
        '203.0.113.6': 'anmeldung', '203.0.113.7': 'herkunft'}
ist = {ip: [e['a'] for e in gibt(a, ip)] for ip, a in soll.items()}
check('jede Art abgewiesener Anfragen landet in der Abwehrzentrale', all(ist[ip] == [a] for ip, a in soll.items()), ist)
e = E.call('user_save', {'username': 'x'})
E.csrf, c0 = 'falsch', E.csrf
E.call('save_draft', {})
E.csrf = c0
check('Mitarbeiter: fehlende Berechtigung und falsche Seitenprüfung mit Konto', any(x['u'] == 'eddi' and x['q'] == 'user_save' for x in gibt('recht', '198.51.100.3'))
      and any(x['u'] == 'eddi' for x in gibt('csrf', '198.51.100.3')), tag()['liste'][-4:])
roh('203.0.113.8', 'gibt_es_nicht&token=GEHEIMER-TOKEN&pw=GEHEIM')
gibt('anfrage', '203.0.113.8')
alles = json.dumps(tag(), ensure_ascii=False)
check('keine Passwörter, Tokens oder Parameter gespeichert', 'GEHEIM' not in alles and 'falsch-falsch' not in alles and 'token' not in alles)
roh('198.51.100.90', 'offer')
time.sleep(0.3)
check('gewöhnliche Anfragen werden nicht gespeichert', not ereignisse(ip='198.51.100.90'))
r = A.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]
check('Ereignisse: eigene Art „Abwehr“ neben dem Protokoll', r['arten'][-1]['key'] == 'abwehr' and any(x['ip'] == '203.0.113.2' for x in r['ereignisse']) and r['arten'][-1]['n'] == len(r['ereignisse']),
      (r.get('arten'), r.get('ereignisse', [])[:1]))

# ---------- Flut: gebündelt, Angriffe bleiben stehen ----------
F = '203.0.113.20'
sperren(F)
v0 = ereignisse('abgewiesen', F)
t0 = time.time()
for i in range(60):
    roh(F, f'offer&n={i}')
dauer = time.time() - t0
n = sum(x['n'] for x in ereignisse('abgewiesen', F))
check('Flut einer gesperrten Adresse: ein Eintrag, höchstens alle 20 Sekunden geschrieben', len(gibt('abgewiesen', F)) == 1 and n <= 2 + dauer / 20, (n, round(dauer, 1)))
d = tag()
t = int(time.time())
def viele(art, ip):
    return [{'t': t - 5000 + i, 's': t - 5000 + i, 'a': art, 'ip': ip(i), 'q': 'q%d' % i, 'x': '', 'n': 1, 'u': '', 'ua': ''} for i in range(399)]


alt = {'t': t - 6000, 's': t - 6000, 'a': 'muster', 'ip': '192.0.2.251', 'q': '', 'x': '', 'n': 1, 'u': '', 'ua': ''}
storage_write(heute(), {'std': d['std'], 'liste': [alt] + viele('anfrage', lambda i: '198.18.%d.1' % (i % 250))})
roh('203.0.113.21', 'noch_eine_unbekannte')
gibt('anfrage', '203.0.113.21')
check('volle Liste: harmlose Ereignisse weichen, der Angriff bleibt', len(tag()['liste']) == 400 and ereignisse('muster', '192.0.2.251') != [], len(tag()['liste']))
storage_write(heute(), {'std': d['std'], 'liste': [alt] + viele('muster', lambda i: '3fff:0:5:%x::1' % i)})
roh('203.0.113.22', 'und_noch_eine')
gibt('anfrage', '203.0.113.22')
check('… auch gegen eine Flut von Angriffen aus einem einzigen Anschluss', len(tag()['liste']) == 400 and ereignisse('muster', '192.0.2.251') != [], len(tag()['liste']))
for i in range(40):
    roh('203.0.113.23', f'durchprobiert_{i}')
e = ereignisse(ip='203.0.113.23')
check('wechselnde Funktionsnamen: höchstens zehn einzeln je 20 Sekunden', 0 < len([x for x in e if x['a'] == 'anfrage']) <= 21, len(e))
check('Zähler laufen unabhängig von der Liste weiter', sum(a.get('muster', 0) for a in tag()['std'].values()) >= 6, tag()['std'])

# ---------- Lernen: Wiederholungstäter ----------
W = '192.0.2.10'
sperren(W)
check('erste Sperre: eingestellte Dauer (1 Stunde)', 58 <= minuten(W) <= 60, minuten(W))
dauern = []
for _ in range(4):
    abgelaufen(W)
    roh(W, MUSTER)
    roh(W, MUSTER)
    zwei = roh(W, 'offer')[0]
    roh(W, MUSTER)
    until(lambda: doc('sperrliste')['auto'][W]['bis'] > time.time(), timeout=8)
    dauern.append(round(minuten(W) / 60))
check('danach genügen drei Treffer (nie weniger), jede Sperre dauert länger, höchstens einen Tag', zwei == 200 and dauern == [6, 24, 24, 24], (zwei, dauern))
check('… die Zahl der Sperren stimmt', doc('sperrliste')['auto'][W]['n'] == 5, doc('sperrliste')['auto'][W])
check('… der Grund steht dabei', 'schon 4-mal gesperrt' in doc('sperrliste')['auto'][W]['grund'], doc('sperrliste')['auto'][W])
A.call('fw_freigeben', {'ip': W})
check('Freigeben vergisst die Adresse', W not in doc('abwehr-gedaechtnis')['adr'])
for _ in range(4):
    roh(W, MUSTER)
check('… danach gilt wieder die eingestellte Zahl', roh(W, 'offer')[0] == 200)

# ---------- Lernen: Netz ----------
for i in (1, 2, 3):
    sperren(f'198.18.7.{i}')
for _ in range(3):
    roh('198.18.7.99', MUSTER)
check('drei gesperrte Adressen im selben Netz: die nächste nach drei Treffern', until(lambda: '198.18.7.99' in doc('sperrliste')['auto'], timeout=8)
      and 'Nachbaradressen' in doc('sperrliste')['auto']['198.18.7.99']['grund'], doc('sperrliste')['auto'].get('198.18.7.99'))
check('… ohne eigenen Treffer bleibt eine Adresse des Netzes frei', roh('198.18.7.100', 'offer')[0] == 200)
for _ in range(4):
    roh('198.18.8.1', MUSTER)
check('… das Nachbarnetz ist nicht betroffen', roh('198.18.8.1', 'offer')[0] == 200)

# ---------- Lernen: Programmkennung ----------
BOT = 'Schnueffler/2.%d (+http://bot.example)'
for i in (1, 2, 3):
    sperren(f'198.18.{20 + i}.1', ua=BOT % i)
m = {x['wert']: x for x in A.call('sicherheit_abwehr')[1]['abwehr']['merkmale']}
name = 'Schnueffler/# (+http://bot.example)'
check('Programmkennung dreier gesperrter Adressen gelernt (Versionen zählen nicht)', m.get(name, {}).get('wirkt') is True and m[name]['adressen'] == 3, m)
check('gewöhnlicher Browser wird nie gelernt', not any('Mozilla/5.0 (Windows' in k for k in doc('abwehr-gedaechtnis')['ua']), list(doc('abwehr-gedaechtnis')['ua']))
check('Programmkennung allein sperrt nicht', roh('198.18.30.1', 'offer', ua=BOT % 9)[0] == 200)
for _ in range(3):
    roh('198.18.30.1', MUSTER, ua=BOT % 9)
check('… mit drei eigenen Treffern', until(lambda: '198.18.30.1' in doc('sperrliste')['auto'], timeout=8), doc('sperrliste')['auto'].get('198.18.30.1'))
st, r = A.call('sicherheit_abwehr_merkmal', {'art': 'ua', 'wert': name, 'zustand': 'aus'})
for _ in range(4):
    roh('198.18.31.1', MUSTER, ua=BOT % 9)
check('abgelehnt: zählt nicht mehr und bleibt abgelehnt', st == 200 and roh('198.18.31.1', 'offer')[0] == 200 and doc('abwehr-gedaechtnis')['ua'][name]['z'] == 'aus', r.get('error'))
check('Merkmal prüfen: unbekanntes 404, falscher Zustand 422', A.call('sicherheit_abwehr_merkmal', {'art': 'ua', 'wert': 'gibt es nicht', 'zustand': 'aus'})[0] == 404
      and A.call('sicherheit_abwehr_merkmal', {'art': 'ua', 'wert': name, 'zustand': 'weg'})[0] == 422)
G = doc('abwehr-gedaechtnis')
G['ua'][BROWSER] = {'adr': ['1', '2', '3', '4'], 'e': t, 't': t, 'z': 'fest'}
storage_write('abwehr-gedaechtnis', G)
for _ in range(4):
    roh('198.18.32.1', MUSTER)
check('ein untergeschobener Browser im gemeinsamen Datenordner wirkt nicht', roh('198.18.32.1', 'offer')[0] == 200)

# ---------- Köder ----------
c = [roh('198.18.40.1', 'phpinfo') for _ in range(3)]
check('Köder antwortet wie jede unbekannte Funktion', c[0] == roh('198.18.40.9', 'gibt_es_nicht'), c[0])
check('… und sperrt nach drei Aufrufen', until(lambda: '198.18.40.1' in doc('sperrliste')['auto'], timeout=8))
for i in (1, 2, 3):
    roh(f'198.18.{50 + i}.1', 'geheime_hintertuer')
    gibt('anfrage', f'198.18.{50 + i}.1')
    sperren(f'198.18.{50 + i}.1')
check('erfundener Funktionsname dreier Angreifer wird zum Köder', 'geheime_hintertuer' in doc('abwehr-gedaechtnis')['akt'], list(doc('abwehr-gedaechtnis')['akt']))
roh('198.18.60.1', 'geheime_hintertuer')
check('… und so erkannt', gibt('koeder', '198.18.60.1') != [])
aktionen = json.loads(os.popen(f"php -r \"define('WA_API',1); require '{os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'api', 'lib', 'aktionen-liste.php')}'; echo json_encode(array_keys(AKTIONEN));\"").read())
G = doc('abwehr-gedaechtnis')
G['akt']['offer'] = {'adr': ['1', '2', '3'], 'e': t, 't': t, 'z': 'fest'}
storage_write('abwehr-gedaechtnis', G)
quelle = open(os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'api', 'lib', 'abwehr.php'), encoding='utf-8').read()
koeder = set(quelle.split('const ABWEHR_KOEDER = [')[1].split(']')[0].replace("'", '').replace('\n', '').replace(' ', '').split(','))
check('eine echte Funktion ist nie ein Köder', len(aktionen) > 300 and not koeder & {a.lower() for a in aktionen} and roh('198.18.61.1', 'offer')[0] == 200, koeder & {a.lower() for a in aktionen})

# ---------- Ausnahmen gelten immer ----------
for _ in range(6):
    roh('10.1.2.3', MUSTER)
check('interne Adresse: nie gesperrt, aber festgehalten', roh('10.1.2.3', 'offer')[0] == 200 and gibt('muster', '10.1.2.3') != [])
st, _ = roh('198.18.62.1', 'kunde_login', data=b'{"username":"' + b'a' * 300000 + b'"}')
check('übergroßer Inhalt ohne Anmeldung wird abgewiesen', st == 403, st)

# ---------- Wächter: Stufe ----------
lage_schreiben({})
storage_write('sperrliste', {'manuell': [], 'auto': {}, 'meldung': {}})
storage_write('abwehr-gedaechtnis', {})
storage_write(heute(), {'std': {}, 'liste': []})
bewerten()
check('ohne Anlass bleibt die Stufe normal', A.call('sicherheit_abwehr')[1]['abwehr']['stufe'] == 0)
for i in range(5):
    roh(f'198.19.{i}.1', MUSTER)
    gibt('muster', f'198.19.{i}.1')
bewerten()
L = until(lambda: (doc('abwehr-lage') or {}).get('stufe') == 1 and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('fünf angreifende Netze in 15 Minuten: Stufe „erhöht“ für eine Stunde, Vorfall', L.get('stufe') == 1 and 3500 < L['bis'] - time.time() <= 3601 and L['vorfaelle'][0]['art'] == 'angriff', L)
check('… im Protokoll und damit in der Benachrichtigung', 'Abwehrstufe erhöht' in json.dumps(A.call('log')[1], ensure_ascii=False))
for _ in range(3):
    roh('198.19.50.1', MUSTER)
check('… jetzt genügen drei Treffer', until(lambda: '198.19.50.1' in doc('sperrliste')['auto'], timeout=8), doc('sperrliste')['auto'])
check('… Kunden und Mitarbeiter arbeiten weiter', roh('198.51.100.91', 'offer')[0] == 200 and A.call('status')[0] == 200 and E.call('draft')[0] == 200)
for i in range(5, 16):
    roh(f'198.19.{i}.1', MUSTER)
    gibt('muster', f'198.19.{i}.1')
bewerten()
L = until(lambda: doc('abwehr-lage').get('stufe') == 2 and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('fünfzehn Netze: Stufe „hoch“, derselbe Vorfall fortgeschrieben', L['stufe'] == 2 and len([v for v in L['vorfaelle'] if v['art'] == 'angriff']) == 1 and L['vorfaelle'][0]['n'] >= 2, L)
for _ in range(2):
    roh('198.19.51.1', MUSTER)
check('… zwei Treffer sperren auch jetzt nicht', roh('198.19.51.1', 'offer')[0] == 200)
roh('198.19.51.1', MUSTER)
check('… drei sperren für mindestens sechs Stunden', until(lambda: '198.19.51.1' in doc('sperrliste')['auto'], timeout=8) and 358 <= minuten('198.19.51.1') <= 360, doc('sperrliste')['auto'].get('198.19.51.1'))
for _ in range(4):
    roh('198.19.52.1', 'waf_probe&p=/wp-login.php', kopf={'Sec-Fetch-Site': 'none', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'})
check('angeklickter Link (Seitenaufruf): auch bei „hoch“ gilt die eingestellte Zahl', roh('198.19.52.1', 'offer')[0] == 200)
roh('198.19.52.1', 'waf_probe&p=/wp-login.php', kopf={'Sec-Fetch-Site': 'none', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'})
check('… und die eingestellte Dauer, gemerkt wird nichts', until(lambda: '198.19.52.1' in doc('sperrliste')['auto'], timeout=8) and minuten('198.19.52.1') <= 60 and '198.19.52.1' not in doc('abwehr-gedaechtnis')['adr'],
      doc('sperrliste')['auto'].get('198.19.52.1'))
# Bilder in einer E-Mail: Mailprogramme rufen sie ohne Sec-Fetch-Angaben ab, auch wenn die Adresse schon einmal gesperrt war
storage_write('abwehr-gedaechtnis', {'adr': {'198.19.53.1': {'n': 4, 'e': int(time.time()), 't': int(time.time()), 'g': 'Test'}}})
for _ in range(4):
    roh('198.19.53.1', 'waf_probe&p=/wp-login.php')
check('Falle: vier Bilder einer E-Mail sperren auch eine schon einmal gesperrte Adresse nicht', '198.19.53.1' not in doc('sperrliste')['auto'])
roh('198.19.53.1', 'waf_probe&p=/wp-login.php')
check('… fünf: eingestellte Dauer, nicht länger als beim ersten Mal', until(lambda: '198.19.53.1' in doc('sperrliste')['auto'], timeout=8) and minuten('198.19.53.1') <= 60, minuten('198.19.53.1'))
# … und auch dann nicht, wenn das Bild auf ein Angriffsmuster oder einen Köder zeigt
for i, (programm, q) in enumerate((('Mozilla/4.0 (compatible; ms-office; MSOffice 16)', MUSTER), ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148', 'phpinfo'))):
    ip = f'198.19.54.{i + 1}'
    storage_write('abwehr-gedaechtnis', {'adr': {ip: {'n': 4, 'e': int(time.time()), 't': int(time.time()), 'g': 'Test'}}})
    for _ in range(4):
        roh(ip, q, programm)
    check(f'Mailprogramm lädt vier Bilder ({q[:7]}): nicht gesperrt, auch wenn die Adresse schon einmal gesperrt war', roh(ip, 'offer', programm)[0] == 200 and ip not in doc('sperrliste')['auto'])
    roh(ip, q, programm)
    check('… fünf: eingestellte Dauer, gemerkt wird nichts', until(lambda: ip in doc('sperrliste')['auto'], timeout=8) and minuten(ip) <= 60 and doc('abwehr-gedaechtnis')['adr'][ip]['n'] == 4, doc('abwehr-gedaechtnis'))
# … auch nicht über die Bremse für fehlerhafte Anfragen: Bilder, die auf erfundene Funktionen zeigen
storage_write('abwehr-gedaechtnis', {'adr': {'198.19.54.3': {'n': 4, 'e': int(time.time()), 't': int(time.time()), 'g': 'Test'}}})
for i in range(60):
    if roh('198.19.54.3', f'bild{i}', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)')[0] == 403:
        break
check('Bilder auf erfundene Funktionen: höchstens die eingestellte Dauer, gemerkt wird nichts', until(lambda: '198.19.54.3' in doc('sperrliste')['auto'], timeout=8)
      and minuten('198.19.54.3') <= 60 and doc('abwehr-gedaechtnis')['adr']['198.19.54.3']['n'] == 4, (doc('sperrliste')['auto'].get('198.19.54.3'), doc('abwehr-gedaechtnis')))
storage_write('abwehr-gedaechtnis', {})
for i in range(3):
    sperren(f'198.19.{55 + i}.1', 'Fallenwerk/3.1', query='waf_probe&p=/wp-login.php')
G = until(lambda: (g := doc('abwehr-gedaechtnis')) and len(g['adr']) == 3 and g, timeout=8) or doc('abwehr-gedaechtnis')
check('aus Fallen lernt die Abwehr Adressen und Programm eines Scanners', len(G['adr']) == 3 and len(G['ua'].get('Fallenwerk/#', {}).get('adr', [])) == 3, G)
storage_write('abwehr-gedaechtnis', {})
check('beide Seiten erfahren nur Stufe und Ablauf', set(doc('abwehr-stufe')) == {'stufe', 'bis'} and doc('abwehr-stufe')['stufe'] == 2, doc('abwehr-stufe'))
check('… Vorfälle und Konten bleiben innen', trennstufe() < 3 or _storage_raw(os.environ['UDATA'], 'abwehr-lage') is None)
v = doc('abwehr-lage')['vorfaelle'][0]
lage_schreiben({**doc('abwehr-lage'), 'vorfaelle': [v, {**v, 'id': 'alt', 't': int(time.time()) - 190 * 86400}]})
check('Vorfälle verfallen nach sechs Monaten', [x['id'] for x in A.call('sicherheit_abwehr')[1]['abwehr']['vorfaelle']] == [v['id']])
lage_schreiben({**doc('abwehr-lage'), 'bis': int(time.time()) - 1})
storage_write(heute(), {'std': {}, 'liste': []})
check('abgelaufen: sofort wieder normal, auch ohne Wächter', A.call('sicherheit_abwehr')[1]['abwehr']['stufe'] == 0)
bewerten()
check('… der Wächter hält das Ende fest', until(lambda: doc('abwehr-lage').get('stufe') == 0, timeout=8) and doc('abwehr-lage')['verlauf'][0]['stufe'] == 0, doc('abwehr-lage').get('verlauf'))

# ---------- Wächter: Übliches und Fehlalarm ----------
std = time.gmtime()
gestern = [time.gmtime(time.time() - d * 86400) for d in range(1, 8)]
davor = time.strftime('%Y-%m-%d %H', time.gmtime(time.time() - 3600))   # ohne die vorige Stunde: Sie zählt anteilig zur laufenden, kurz nach Mitternacht wäre das die letzte von gestern
for g in gestern:
    tag_ = time.strftime('%Y-%m-%d', g)
    storage_write('abwehr/' + tag_, {'std': {f'{h:02d}': {'anfrage': 40} for h in range(24) if f'{tag_} {h:02d}' != davor}, 'liste': []})
lage_schreiben({})
storage_write(heute(), {'std': {time.strftime('%H', std): {'anfrage': 110}}, 'liste': []})
bewerten()
L = until(lambda: (doc('abwehr-lage') or {}).get('ueblich') and doc('abwehr-lage'), timeout=8) or {}
check('Übliches gelernt: 40 je Stunde; 110 sind noch nicht auffällig (Grenze 120)', L.get('ueblich', {}).get('anfrage') == 40 and not L.get('vorfaelle'), L)
storage_write(heute(), {'std': {time.strftime('%H', time.gmtime()): {'anfrage': 170}}, 'liste': []})
bewerten()
L = until(lambda: doc('abwehr-lage').get('vorfaelle') and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('170 sind auffällig: Vorfall, aber Mengen allein heben die Stufe nie', not L.get('stufe') and L['vorfaelle'][0]['art'] == 'anfrage', L)
st, r = A.call('sicherheit_abwehr_vorfall', {'id': L['vorfaelle'][0]['id'], 'status': 'fehlalarm'})
g = next(x for x in r['abwehr']['gruppen'] if x['key'] == 'anfrage')
check('Fehlalarm: Grenze der Gruppe verdoppelt', st == 200 and g['grenze'] == 240 and r['abwehr']['vorfaelle'][0]['status'] == 'fehlalarm' and r['abwehr']['vorfaelle'][0]['lernt'] is True, (st, g))
A.call('sicherheit_abwehr_vorfall', {'id': L['vorfaelle'][0]['id'], 'status': 'fehlalarm'})
check('… ein zweites Mal ändert nichts', next(x for x in A.call('sicherheit_abwehr')[1]['abwehr']['gruppen'] if x['key'] == 'anfrage')['grenze'] == 240)
lage_schreiben({**doc('abwehr-lage'), 'stufe': 0, 'bis': 0, 'vorfaelle': []})
bewerten()
time.sleep(0.3)
check('… dieselbe Menge löst danach nichts mehr aus', doc('abwehr-lage')['vorfaelle'] == [], doc('abwehr-lage'))
check('Bewerten: unbekannter Vorfall 404, falscher Wert 422', A.call('sicherheit_abwehr_vorfall', {'id': 'nix', 'status': 'gesehen'})[0] == 404
      and A.call('sicherheit_abwehr_vorfall', {'id': 'nix', 'status': 'egal'})[0] == 422)

# ---------- Hinweise auf Konten ----------
storage_write(heute(), {'std': {}, 'liste': []})
for a in ('user_save', 'fw_status', 'log', 'backup_list', 'security_save', 'sicherheit_konten', 'sicherheit_abwehr', 'fw_verkehr', 'sicherheit_ereignisse', 'users'):
    E.call(a, {} if a.endswith('save') else None)
bewerten()
L = until(lambda: any(v['art'] == 'konto:eddi' for v in doc('abwehr-lage')['vorfaelle']) and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('Konto probiert viele gesperrte Funktionen: Vorfall ohne Stufe', any(v['art'] == 'konto:eddi' for v in L['vorfaelle']) and not L.get('stufe'),
      (L['vorfaelle'], sorted({e['q'] for e in ereignisse('recht')})))
check('… das Konto wird nicht gesperrt', E.call('draft')[0] == 200)
storage_write('abwehr-konten', {})
for ip in ('2.160.0.1', '2.160.0.2'):
    Client(ip).call('login', {'username': 'eddi', 'password': 'Editor-Zugang-77'})
check('zwei Anmeldungen aus Deutschland: kein Vorfall', not any(v['art'].startswith('land:') for v in doc('abwehr-lage')['vorfaelle']))
Client('1.0.1.1').call('login', {'username': 'eddi', 'password': 'Editor-Zugang-77'})
check('Anmeldung aus einem neuen Land: Vorfall mit beiden Ländern', any(v['art'] == 'land:eddi:CN' and 'DE' in v['text'] for v in doc('abwehr-lage')['vorfaelle']), doc('abwehr-lage')['vorfaelle'])
v = next(v for v in A.call('sicherheit_abwehr')[1]['abwehr']['vorfaelle'] if v['art'] == 'land:eddi:CN')
A.call('sicherheit_abwehr_vorfall', {'id': v['id'], 'status': 'fehlalarm'})
check('„Fehlalarm“ ohne Menge (neues Land): als Fehlalarm vermerkt, keine Grenze gelernt und keine versprochen', v['lernt'] is False and 'land:eddi:CN' not in (doc('abwehr-lage').get('faktor') or {})
      and next(x for x in doc('abwehr-lage')['vorfaelle'] if x['id'] == v['id'])['status'] == 'fehlalarm', v)
k = doc('abwehr-konten')
check('gespeichert nur Land und Tag', all(set(v) <= {'DE', 'CN'} and all(len(x) == 10 for x in v.values()) for v in k.values()), k)

# ---------- Stufe von Hand, Ausschalten ----------
st, r = A.call('sicherheit_abwehr_stufe', {'stufe': 2, 'stunden': 4})
check('Stufe von Hand: hoch für vier Stunden', st == 200 and r['abwehr']['stufe'] == 2 and 14300 < r['abwehr']['bis'] - time.time() <= 14401, r)
check('ungültige Stufe und Dauer abgewiesen', A.call('sicherheit_abwehr_stufe', {'stufe': 3, 'stunden': 1})[0] == 422 and A.call('sicherheit_abwehr_stufe', {'stufe': 1, 'stunden': 99})[0] == 422)
for i in range(15):
    roh(f'198.19.{100 + i}.1', MUSTER)
    gibt('muster', f'198.19.{100 + i}.1')
A.call('sicherheit_abwehr_stufe', {'stufe': 0, 'stunden': 1})
bewerten()
L = until(lambda: any(v['art'] == 'angriff' for v in doc('abwehr-lage')['vorfaelle']) and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('von Hand auf „normal“: der Wächter meldet, ändert die Stufe aber bis zum Ablauf nicht', any(v['art'] == 'angriff' for v in L['vorfaelle']) and L['stufe'] == 0 and A.call('sicherheit_abwehr')[1]['abwehr']['hand'], L.get('stufe'))
v = next(v for v in L['vorfaelle'] if v['art'] == 'angriff')
A.call('sicherheit_abwehr_vorfall', {'id': v['id'], 'status': 'fehlalarm'})
lage_schreiben({**doc('abwehr-lage'), 'hand': 0, 'bis': 0, 'vorfaelle': []})
bewerten()
L = until(lambda: doc('abwehr-lage')['vorfaelle'] and doc('abwehr-lage'), timeout=8) or doc('abwehr-lage')
check('„Fehlalarm“ verdoppelt auch die Grenze für angreifende Netze (15 → nur noch „erhöht“)', L['stufe'] == 1, L['stufe'])
A.call('sicherheit_abwehr_stufe', {'stufe': 2, 'stunden': 4})
storage_write('abwehr-gedaechtnis', {'adr': {'198.19.70.1': {'n': 3, 'e': t, 't': t, 'g': 'Test'}}})
A.call('fw_save', {'lernen': False})
for _ in range(4):
    roh('198.19.70.1', MUSTER)
r = A.call('sicherheit_abwehr')[1]['abwehr']
check('ausgeschaltet: nur die festen Einstellungen gelten, auch die gesetzte Stufe nicht', r['lernt'] is False and r['stufe'] == 0 and roh('198.19.70.1', 'offer')[0] == 200, r['stufe'])
check('… Stufe setzen dann nicht möglich', A.call('sicherheit_abwehr_stufe', {'stufe': 1, 'stunden': 1})[0] == 409)
check('… gesammelt wird weiter', gibt('muster', '198.19.70.1') != [])
A.call('fw_save', {'lernen': True})
check('eingeschaltet steht im Protokoll', 'Lernende Abwehr' in json.dumps(A.call('log')[1], ensure_ascii=False))

# ---------- Eine einzelne Adresse kann die Abwehr nicht umlenken ----------
lage_schreiben({})
storage_write(heute(), {'std': {}, 'liste': []})
c = [roh('198.19.200.1', 'user_save')[0] for _ in range(45)]
check('Durchprobieren schreibender Funktionen (405) wird gebremst und gesperrt', c[0] == 405 and c[-1] == 403 and '198.19.200.1' in doc('sperrliste')['auto'], c)
for i in range(70):
    roh('198.19.201.1', 'kunde_merkliste')
for i in range(20):
    roh('3fff:0:77:%x::1' % i, MUSTER)
for i in range(15):
    roh(f'198.19.{210 + i}.1', 'kunde_login', data=json.dumps({'username': f'kunde{i}', 'password': 'falsch-falsch'}).encode())
bewerten()
time.sleep(0.3)
L = doc('abwehr-lage')
check('eine Adresse mit vielen Anfragen, ein Anschluss mit zwanzig Netzen und fünfzehn vertippte Kunden: Stufe bleibt normal', not L.get('stufe'), L)

# ---------- Gefälschte Einträge der Kundenseite ----------
def protokoll_zahl():
    return len(A.call('log')[1]['entries'])


KT = 'kundenabwehr/' + time.strftime('%Y-%m-%d', time.gmtime())
STD = time.strftime('%H', time.gmtime())
n0 = protokoll_zahl()
storage_write(KT, {'std': {}, 'liste': [{'t': int(time.time()), 's': 1, 'a': 'recht', 'ip': '198.18.1.1', 'q': f'f{j}', 'x': '', 'n': 1, 'u': f'konto{i}', 'ua': ''} for i in range(50) for j in range(8)]})
bewerten()
time.sleep(0.3)
check('erfundene Mitarbeiterkonten der Kundenseite: kein Vorfall, kein Protokolleintrag', not any(v['art'].startswith('konto:') for v in doc('abwehr-lage').get('vorfaelle', [])) and protokoll_zahl() == n0, protokoll_zahl() - n0)
e = {'t': int(time.time()), 's': 1, 'a': 'muster', 'ip': '198.18.1.1', 'q': 'x', 'x': 'y', 'n': 1, 'u': '', 'ua': ''}
gift = {
    'Art als Feld': (KT, {'std': {}, 'liste': [{**e, 'a': ['muster']}]}),
    'Felder fehlen': (KT, {'std': {}, 'liste': [{'t': e['t'], 'a': 'muster'}, 5, None, 'x']}),
    'Felder als Listen': (KT, {'std': {}, 'liste': [{**e, 'ip': [1], 'x': {'a': 1}, 'u': 7, 'ua': None, 'n': 'viele'}]}),
    'Zeit unmöglich': (KT, {'std': {}, 'liste': [{**e, 't': 99999999999999999}, {**e, 't': 'gestern'}, {**e, 't': -5}]}),
    'Zähler übergroß': (KT, {'std': {STD: {'muster': 9223372036854775807, 'falle': 9223372036854775807}, 'xx': 1, '99': {'muster': 1}}, 'liste': []}),
    'Text statt Liste': (KT, {'std': 'x', 'liste': 'y'}),
    'zu groß': (KT, {'std': {}, 'liste': [{**e, 'x': 'A' * 1000} for _ in range(3000)]}),
    'Merkmal als Text': ('abwehr-gedaechtnis', {'ua': {'Boeser/#': 'x'}, 'akt': 'x', 'adr': {'198.18.1.1': 'x', 'kein-netz': {'n': 1, 't': 1}}}),
    'Merkmal mit fremdem Zustand': ('abwehr-gedaechtnis', {'ua': {'Boeser/#': {'adr': {'a': [1]}, 't': e['t'], 'e': 'x', 'z': 'constructor'}}, 'adr': {'198.18.1.1': {'n': 'x', 't': e['t'], 'g': [1]}}}),
}
for was, (name_, inhalt) in gift.items():
    storage_write(name_, inhalt)
    st = {a: A.call(a)[0] for a in ('sicherheit_lage', 'sicherheit_abwehr', 'sicherheit_ereignisse&art=abwehr', 'sicherheit_bericht')}
    c = [roh('198.19.230.1', MUSTER)[0] for _ in range(2)]
    check(f'unbrauchbarer Eintrag ({was}): Sicherheitszentrum und Firewall arbeiten weiter', set(st.values()) == {200} and c == [403, 403], (st, c))
    storage_write(name_, {})
bewerten()

# ---------- Wer sieht was ----------
storage_write(heute(), {'std': {}, 'liste': [{**e, 'a': 'bremse', 'q': 'kunde_login', 'ip': '198.18.9.9', 'ua': 'Kundenbrowser'}, {**e, 'ip': '198.18.9.8'}]})
z = {x['ip'] for x in S.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]['ereignisse']}
za = {x['ip'] for x in A.call('sicherheit_ereignisse&tage=1&art=abwehr')[1]['ereignisse']}
check('ohne „Kunden ansehen“: Adresse bei Kundenvorgängen leer, bei Angriffen sichtbar', '198.18.9.9' not in z and '198.18.9.8' in z and {'198.18.9.9', '198.18.9.8'} <= za, (z, za))

# ---------- Gesperrte Adresse in der Falle ----------
sperren('198.18.81.1', query='waf_probe&p=/wp-login.php', n=15)
gibt('abgewiesen', '198.18.81.1')
check('Falle: weitere Anfragen einer gesperrten Adresse zählen als abgewiesen, nicht als „Ungültige Anfrage“',
      ereignisse('sperre', '198.18.81.1') and ereignisse('abgewiesen', '198.18.81.1') and not ereignisse('anfrage', '198.18.81.1'), [(e['a'], e['n']) for e in ereignisse(ip='198.18.81.1')])

# ---------- Benachrichtigung ----------
php = '''const WA_API = true; const WA_CLI = true; $_SERVER += ["REMOTE_ADDR" => "127.0.0.1"]; $_GET["action"] = $action = "status"; require $argv[1] . "/api/lib/laden.php";
    abwehr_vorfall_eintragen(["art" => "probe", "stufe" => 1, "titel" => "Probe", "text" => "Anmeldung von 203.0.113.99", "adr" => []]);
    echo json_encode($GLOBALS["notify_queue"]); $GLOBALS["notify_queue"] = [];'''
mail = subprocess.run(['php', '-r', php, '--', os.path.dirname(os.environ['UDATA'])], capture_output=True, text=True, env={**os.environ, 'WA_POSTAUSGANG': 'warteschlange'})
check('Warn-E-Mail nennt Anlass und Adresse, nicht nur „Meldung der Abwehrzentrale“', any('Abwehr: Probe' in x['title'] and '203.0.113.99' in x['title'] for x in json.loads(mail.stdout or '[]')), (mail.stdout[-400:], mail.stderr[-300:]))

# ---------- Belegte Datenbank ----------
if storage_sqlite():
    import sqlite3
    innen = os.environ['UINTERN'] if trennstufe() else os.environ['UDATA']
    with sqlite3.connect(innen + '/.sqlite/store.sqlite', isolation_level=None) as db:
        db.execute('BEGIN IMMEDIATE')
        dauer = {}
        for q in ('log', 'user_save', 'gibt_es_nicht', MUSTER):   # 401, 405, 410, Angriffsmuster
            t0 = time.time()
            st = roh('198.18.80.1', q)[0]
            dauer[q[:20]] = (st, round(time.time() - t0, 1))
        php = '''const WA_API = true; const WA_CLI = true; $_SERVER += ["REMOTE_ADDR" => "127.0.0.1", "HTTP_X_FORWARDED_FOR" => "198.18.80.2", "REQUEST_METHOD" => "POST"];
            $_GET["action"] = $action = "kunde_login"; require $argv[1] . "/api/lib/laden.php"; notify("sicherheit", "Anmeldesperre nach 5 Fehlversuchen", [["IP-Adresse", "198.18.80.2"]]);
            $n = count($GLOBALS["notify_queue"]); http_response_code(429); fw_nachher("kunde_login"); echo $n, " ", count($GLOBALS["notify_queue"]); $GLOBALS["notify_queue"] = [];'''
        mail = subprocess.run(['php', '-r', php, '--', os.path.dirname(os.environ['UDATA'])], capture_output=True, text=True, env={**os.environ, 'WA_POSTAUSGANG': 'warteschlange'})
        db.execute('ROLLBACK')
    check('… und vorgemerkte Warn-E-Mails gehen dabei nicht verloren', mail.stdout.strip() == '1 1', (mail.stdout[-300:], mail.stderr[-300:]))
    check('abgewiesene Anfragen warten nicht auf eine belegte Datenbank', all(d < 3 for _, d in dauer.values()) and dauer[MUSTER[:20]][0] == 403, dauer)

# ---------- Oberfläche ----------
lage_schreiben({'ueblich': {'angriff': 12, 'anmeldung': 3, 'zugriff': 8, 'anfrage': 40}, 'gelernt': int(time.time()), 'geprueft': int(time.time()), 'stufe': 1, 'bis': int(time.time()) + 3000,
              'seit': int(time.time()) - 600, 'grund': 'Angriff von mehreren Seiten', 'von': 'automatisch', 'verlauf': [], 'vorfaelle': [
                  {'id': 'v1', 'art': 'angriff', 'stufe': 1, 'titel': 'Angriff von mehreren Seiten', 'text': '7 verschiedene Netze haben <b>in 15 Minuten</b> nach Schwachstellen gesucht.', 'adr': ['198.18.7.1', '198.18.7.2'], 's': t - 900, 't': t, 'n': 4, 'status': 'neu'},
                  {'id': 'v2', 'art': 'anfrage', 'stufe': 1, 'titel': 'Ungewöhnlich viele Ereignisse: Ungültige Anfragen', 'text': '170 in einer Stunde, üblich sind bis zu 40.', 'adr': [], 's': t - 90000, 't': t - 90000, 'n': 1, 'status': 'gesehen', 'wer': 'Admin'}]})
storage_write('abwehr-gedaechtnis', {'adr': {'198.18.7.1': {'n': 4, 'e': t, 't': t, 'g': 'Suche nach Schwachstellen (/wp-login.php)'}, '3fff:0:5:6::/64': {'n': 2, 'e': t, 't': t, 'g': 'SQL-Einschleusung'}},
              'ua': {name: {'adr': ['1', '2', '3'], 'e': t, 't': t, 'z': 'auto'}, 'Pruefer/#': {'adr': ['1'], 'e': t, 't': t, 'z': 'auto'}},
              'akt': {'geheime_hintertuer': {'adr': ['1', '2', '3'], 'e': t, 't': t, 'z': 'fest'}}})
fehler = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h, dunkel in ((1280, 900, False), (1280, 900, True), (390, 820, False)):
        ctx = br.new_context(viewport={'width': w, 'height': h}, color_scheme='dark' if dunkel else 'light')
        a = ctx.new_page()
        a.on('pageerror', lambda ex: fehler.append(str(ex)))
        a.goto(BASE + '/admin/')
        a.wait_for_selector('#screen-auth:not([hidden])')
        a.fill('#au-user', 'admin'); a.fill('#pw1', PW); a.click('#auth-submit')
        a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        a.goto(BASE + '/module/sicherheit/#abwehr')
        a.wait_for_selector('#tab-abwehr .ab-stufe')
        art = f'{w}px{" dunkel" if dunkel else ""}'
        check(f'{art}: Stufe, sieben Gruppen und Server, Vorfälle, Merkmale, Wiederholungstäter, Quellen', a.inner_text('.ab-skala li.an strong') == 'Erhöht' and a.locator('.ab-gruppen .sic-karte').count() == 8
              and a.locator('.ab-vorfall').count() == 2 and a.locator('[data-merkmal]').count() == 3 and '4' in a.inner_text('#tab-abwehr'))
        check(f'{art}: Text eines Vorfalls wird maskiert', a.locator('.ab-vorfall b').count() == 0 and '<b>' in a.inner_text('.ab-vorfall >> nth=0'))
        check(f'{art}: kein waagrechtes Scrollen', a.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') <= 1)
        a.screenshot(path=os.path.join(SH, f'sicherheit_abwehr_{w}{"_dunkel" if dunkel else ""}.png'), full_page=True)
        if w == 1280 and not dunkel:
            a.click('[data-merkmal="0"]'); a.wait_for_selector('#sic-dlg[open]')
            a.screenshot(path=os.path.join(SH, 'sicherheit_abwehr_merkmal.png'))
            a.click('#sic-dlg [data-d=aus]'); a.wait_for_function("!document.querySelector('#sic-dlg').open")
            check('Merkmal ablehnen über die Oberfläche', until(lambda: 'aus' in [x['z'] for x in [*doc('abwehr-gedaechtnis')['ua'].values(), *doc('abwehr-gedaechtnis')['akt'].values()]], timeout=8))
            a.click('[data-ab=stufe]'); a.wait_for_selector('#sic-dlg[open] #ab-stufe')
            a.select_option('#ab-stufe', '2'); a.click('#sic-dlg .sic-dfuss [type=submit]')
            a.wait_for_function("(document.querySelector('.ab-skala li.an strong') || {}).textContent === 'Hoch'")
            check('Stufe setzen über die Oberfläche', doc('abwehr-lage')['stufe'] == 2 and doc('abwehr-lage')['von'] != 'automatisch')
            a.click('[data-ab=gesehen]'); a.wait_for_function("!document.querySelector('[data-ab=gesehen]')")
            check('Vorfall als gesehen vermerkt', doc('abwehr-lage')['vorfaelle'][0]['status'] == 'gesehen')
            a.click('[data-ab=ereignisse]'); a.wait_for_selector('#tab-ereignisse table tbody tr')
            check('„Ereignisse ansehen“ öffnet die Liste mit der Art „Abwehr“', a.locator('#sic-tabs [data-tab=ereignisse][aria-selected=true]').count() == 1)
            a.click('#sic-tabs [data-tab=lage]'); a.wait_for_selector('.ab-lagezeile')
            check('Lagebild nennt die Abwehrstufe', 'Abwehrstufe hoch' in a.inner_text('.ab-lagezeile'), a.inner_text('.ab-lagezeile'))
            a.screenshot(path=os.path.join(SH, 'sicherheit_abwehr_lagebild.png'))
            a.click('.ab-lagezeile'); a.wait_for_selector('#sic-tabs [data-tab=abwehr][aria-selected=true]')
            a.click('#sic-tabs [data-tab=firewall]'); a.wait_for_selector('[data-fw=einstellungen]'); a.click('[data-fw=einstellungen]')
            a.wait_for_selector('#sic-dlg[open] [name=lernen]')
            check('Schalter „Lernende Abwehr“ in den Firewall-Einstellungen', a.is_checked('#sic-dlg [name=lernen]'))
            a.screenshot(path=os.path.join(SH, 'sicherheit_abwehr_einstellung.png'))
            A.call('sicherheit_abwehr_stufe', {'stufe': 1, 'stunden': 1})
            L = doc('abwehr-lage'); L['vorfaelle'][0]['status'] = 'neu'; lage_schreiben(L)
        ctx.close()
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}, extra_http_headers={'X-Forwarded-For': '198.51.100.4'})
    a = ctx.new_page()
    a.on('pageerror', lambda ex: fehler.append(str(ex)))
    a.goto(BASE + '/admin/'); a.wait_for_selector('#screen-auth:not([hidden])')
    a.fill('#au-user', 'sina'); a.fill('#pw1', 'Editor-Zugang-78'); a.click('#auth-submit'); a.wait_for_selector('#screen-auth', state='hidden')
    a.goto(BASE + '/module/sicherheit/#abwehr'); a.wait_for_selector('#tab-abwehr .ab-stufe')
    check('nur „ansehen“: keine Knöpfe zum Ändern', a.locator('#tab-abwehr [data-ab=stufe], #tab-abwehr [data-ab=gesehen], #tab-abwehr [data-merkmal]').count() == 0)
    br.close()
check('keine JavaScript-Fehler', not fehler, fehler)
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
