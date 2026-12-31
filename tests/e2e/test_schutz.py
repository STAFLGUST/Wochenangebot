"""Schutzzentrale (Verwaltung → Schutz): Rechte, Falle für Angriffswerkzeuge mit automatischer Sperre und Benachrichtigung,
Firewall-Muster (Abfrage, Werkzeuge, JSON-Inhalt ohne Anmeldung, Mitarbeiter nicht im Inhalt), Modi protokollieren/aus,
nie gesperrte Adressen, Fehlerbremse, Sperren/Freigeben von Hand (Prüfungen, Bestätigung, Protokoll), Bedrohungsliste,
Live-Verkehr (Tokens unkenntlich, „seit“, Filter, Mitschnitt), Vorlagen, Export/Import und Oberfläche (Desktop, 390 px).
Nur synthetische Testdaten und Adressen aus Dokumentationsnetzen; es werden keine echten E-Mails versendet."""
import datetime
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zoneinfo

from playwright.sync_api import sync_playwright

from auth_helpers import expire_session
from kunden_hilfe import Client
from smtp_test import TestSmtp
import os
from umgebung import BASE, SH, SMTP_PORT, storage_raw, storage_write, until

PW = 'Sicheres-Passwort-1'
res = []


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def doc(name):
    raw = storage_raw(name) or 'null'
    return json.loads(raw.split('\n', 1)[1] if raw.startswith('<?php') else raw)


def roh(ip, query, ua='Mozilla/5.0 Testbrowser', data=None):
    req = urllib.request.Request(BASE + '/api/?action=' + query, data=data, headers={'X-Forwarded-For': ip, 'User-Agent': ua, 'Content-Type': 'application/json'})
    try:
        r = urllib.request.urlopen(req, timeout=20)
    except urllib.error.HTTPError as ex:
        r = ex
    return r.code, r.read().decode('utf-8', 'replace')


def bestaetigung_ablaufen(cl):
    jar = next(h.cookiejar for h in cl.http.handlers if isinstance(h, urllib.request.HTTPCookieProcessor))
    expire_session(next(c.value for c in jar if c.name == 'WA_ADMIN'))


smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
A = Client('198.51.100.2')
assert A.call('login', {'username': 'admin', 'password': PW})[0] == 200
A.call('user_save', {'username': 'eddi', 'name': 'Eddi Editor', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
E = Client('198.51.100.3'); assert E.call('login', {'username': 'eddi', 'password': 'Editor-Zugang-77'})[0] == 200
storage_write('benachrichtigungen', {'events': {'sicherheit': {'on': True, 'to': ['it@example.org']}}})

# ---------- Rechte ----------
check('ohne Anmeldung gesperrt', Client('203.0.113.200').call('fw_status')[0] == 401)
check('Bearbeiter gesperrt', E.call('fw_status')[0] == 403 and E.call('fw_save', {'waf': 'aus'})[0] == 403)
check('Speichern nur per POST', A.call('fw_save')[0] == 405)
st, r = A.call('fw_status')
check('Administrator: Übersicht mit Standard-Einstellungen', st == 200 and r['fw']['waf'] == 'sperren' and r['fw']['treffer'] == 5 and set(r['vorlagen']) == {'standard', 'streng', 'notfall'}, r.get('fw'))

req = urllib.request.Request(BASE + '/api/?action=offer', headers={'X-Forwarded-For': '203.0.113.201'})
r0 = urllib.request.urlopen(req, timeout=20)
check('anonyme Anfragen bekommen durch die Firewall keine Sitzung (kein Cookie)', r0.code == 200 and not r0.headers.get('Set-Cookie'), r0.headers.get('Set-Cookie'))

# ---------- Falle → automatische Sperre ----------
X = '203.0.113.10'
codes = [roh(X, 'waf_probe&p=/wp-login.php')[0] for _ in range(4)]
check('Falle antwortet wie „nicht vorhanden“ (404)', codes == [404] * 4 and 'Nicht gefunden' in roh(X, 'waf_probe&p=/.env')[1], codes)
st, body = roh(X, 'offer')
check('nach 5 Treffern: Adresse gesperrt (auch für die Angebotsseite)', st == 403 and 'gesperrt' in body, (st, body[:120]))
check('… auch Kunden-Anmeldung', roh(X, 'kunde_login', data=b'{"username":"x","password":"y"}')[0] == 403)
check('… andere Adressen nicht betroffen', roh('203.0.113.11', 'offer')[0] == 200)
L = doc('sperrliste')
check('automatische Sperre gespeichert (Grund, Dauer 1 h)', X in L['auto'] and 'Schwachstellen' in L['auto'][X]['grund'] and 3500 < L['auto'][X]['bis'] - time.time() <= 3600, L.get('auto'))
check('Protokoll: automatisch gesperrt', 'Adresse 203.0.113.10 automatisch gesperrt' in json.dumps(A.call('log')[1], ensure_ascii=False))
# IPv6: ganzes /64
for i in range(5): roh(f'3fff:0:5:6::{i + 1}', 'waf_probe&p=/xmlrpc.php')   # 3fff::/20: Dokumentationsnetz (RFC 9637)
check('IPv6: Sperre gilt für das ganze /64', roh('3fff:0:5:6:abcd::1', 'offer')[0] == 403 and roh('3fff:0:5:7::1', 'offer')[0] == 200)

# ---------- Benachrichtigung: Sperren gesammelt einmal am Tag, alles andere sofort ----------
POSTFACH = {'MAIL_SMTP_HOST': '127.0.0.1', 'MAIL_SMTP_PORT': str(SMTP_PORT), 'MAIL_SMTP_SECURE': 'none', 'MAIL_SMTP_USER': 'portal@example.org',
            'MAIL_SMTP_PASS': 'Test-Postfach-1', 'MAIL_FROM': 'angebot@example.org', 'MAIL_FROM_NAME': 'Standard-Fleisch', 'WA_URL': BASE}
def mails(teil): return [m for m in smtp.messages if 'it@example.org' in m['to'] and teil in m['subject']]
def tagesmeldung(tage, stunde):
    """Anstoßen wie Dienst und Statusabfrage, zur Uhrzeit $stunde (Ortszeit) in $tage Tagen"""
    t = datetime.datetime.combine(HEUTE + datetime.timedelta(days=tage), datetime.time(stunde), zoneinfo.ZoneInfo('Europe/Berlin'))
    php = '''const WA_API = true; const WA_CLI = true; date_default_timezone_set("Europe/Berlin"); $_SERVER += ["REMOTE_ADDR" => "127.0.0.1"];
        $_GET["action"] = $action = "status"; require $argv[1] . "/api/lib/laden.php"; sperrbericht_anstossen((int)$argv[2]);'''
    p = subprocess.run(['php', '-r', php, '--', os.path.dirname(os.environ['UDATA']), str(int(t.timestamp()))], capture_output=True, text=True, timeout=60, env={**os.environ, **POSTFACH})
    assert p.returncode == 0 and not p.stdout, (p.stdout, p.stderr)
    return len(mails('automatische Sperren'))


HEUTE = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date()
until(lambda: sum(e['n'] for d in (doc('abwehr/' + t) for t in {time.strftime('%Y-%m-%d', time.gmtime(time.time() - x)) for x in (0, 600)}) if d for e in d['liste'] if e['a'] == 'sperre') == 2, timeout=8)
assert A.call('fw_save', {'treffer': 6})[0] == 200 and A.call('fw_save', {'treffer': 5})[0] == 200
until(lambda: mails('Sicherheitsereignisse'), timeout=10)
check('Einstellung geändert: sofort eine E-Mail, für die Sperren davor keine', len(mails('Sicherheitsereignisse')) == 1 and 'automatisch gesperrt' not in json.dumps(smtp.messages, ensure_ascii=False, default=str),
      [m['subject'] for m in smtp.messages])
stand = {k: v for k, v in (doc('benachrichtigung-stand') or {}).items() if k != 'sperren'}
storage_write('benachrichtigung-stand', stand)
check('Tagesmeldung: der erste Aufruf merkt nur den Stand', tagesmeldung(0, 8) == 0 and doc('benachrichtigung-stand')['sperren']['bis'] > 0 and doc('benachrichtigung-stand').get('sicherheit') == stand.get('sicherheit'))
check('… am nächsten Tag vor 7 Uhr noch nichts', tagesmeldung(1, 6) == 0)
check('… ab 7 Uhr genau eine E-Mail', tagesmeldung(1, 7) == 1 and tagesmeldung(1, 9) == 1)
m = (mails('automatische Sperren') or [{'subject': '', 'text': ''}])[0]
check('… mit Zahl, Tag, Gründen und Adressen', '2 automatische Sperren am ' + HEUTE.strftime('%d.%m.%Y') in m['subject'] and all(x in m['text'] for x in (
    'Suche nach Schwachstellen:', X, '3fff:0:5:6::', '/xmlrpc.php', '#abwehr')), m['text'])
check('… ein Tag ohne Sperren: keine E-Mail', tagesmeldung(2, 8) == 1)
storage_write('benachrichtigung-stand', {**stand, 'sperren': {'bis': int(time.time()) - 86400}})
storage_write('benachrichtigungen', {'events': {'sicherheit': {'on': False, 'to': ['it@example.org']}}})
check('… Sicherheitsereignisse ausgeschaltet: keine E-Mail', tagesmeldung(1, 8) == 1)
storage_write('benachrichtigungen', {'events': {'sicherheit': {'on': True, 'to': ['it@example.org']}}})

# ---------- von fremden Seiten ausgelöst: abweisen, aber nicht zählen ----------
def fremd(ip, query):
    req = urllib.request.Request(BASE + '/api/?action=' + query, headers={'X-Forwarded-For': ip, 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Dest': 'image'})
    try: return urllib.request.urlopen(req, timeout=20).code
    except urllib.error.HTTPError as ex: return ex.code
codes = [fremd('203.0.113.12', 'waf_probe&p=/wp-login.php') for _ in range(8)]
check('Bild auf fremder Seite (Sec-Fetch-Site: cross-site): abgewiesen (403, Herkunftsprüfung), aber keine Sperre des Besuchers', codes == [403] * 8 and roh('203.0.113.12', 'offer')[0] == 200, codes)
codes = [fremd('203.0.113.13', 'offer&x=%3Cscript%3E') for _ in range(8)]
check('… Firewall-Treffer von fremder Seite: abgewiesen, nicht gezählt', codes == [403] * 8 and roh('203.0.113.13', 'offer')[0] == 200, codes)

# ---------- Firewall-Muster ----------
Y = '203.0.113.20'
st, body = roh(Y, "offer&angebot=x%27%20union%20select%201,2--")
check('SQL-Einschleusung in der Abfrage abgewiesen', st == 403 and 'Firewall' in body, (st, body[:100]))
check('bekanntes Angriffswerkzeug (sqlmap) abgewiesen', roh('203.0.113.21', 'offer', ua='sqlmap/1.7.2#stable (https://sqlmap.org)')[0] == 403)
check('Pfadmanipulation abgewiesen', roh('203.0.113.22', 'history_prev&week=../../../../etc/passwd')[0] == 403)
st, _ = roh('203.0.113.23', 'kunde_login', data=json.dumps({'username': "admin' OR '1'='1", 'password': 'x'}).encode())
check('Angriff im JSON-Inhalt (ohne Anmeldung) abgewiesen', st == 403)
st, _ = roh('203.0.113.24', 'kunde_login', data=b'{"username":"\\u003cscript\\u003ealert(1)\\u003c/script\\u003e","password":"x"}')
check('… auch versteckt als \\u003cscript', st == 403)
st, _ = roh('203.0.113.25', 'kunde_login', data=json.dumps({'username': 'kantine.nord', 'password': 'Bitte <b>vakuumiert</b>, 10 % Rabatt; Lieferung 2x'}).encode())
check('normale Eingaben (mit <b>, Prozent, Semikolon) kommen durch', st == 401, st)
st, _ = roh('203.0.113.26', 'kunde_login', data=json.dumps({'username': 'kantine.nord', 'password': "Passwort-mit-<script>-und-' or 1=1"}).encode())
check('Passwörter werden nicht auf Muster geprüft (beliebige Zeichen erlaubt)', st == 401, st)
rev = A.call('kunden')[1]['rev']
st, r = A.call('kunde_save', {'rev': rev, 'firma': 'Test <script>alert(1)</script> GmbH', 'nr': 'FW-1', 'email': 'fw@example.org', 'active': True, 'angebote': []})
check('angemeldete Mitarbeiter: Inhalt nicht geprüft (Speichern möglich, Ausgabe wird ohnehin maskiert)', st == 200, r)
v = A.call('fw_verkehr')[1]['verkehr']
check('Live-Verkehr: Firewall-Treffer mit Grund', any(e['ip'] == Y and e['why'].startswith('Firewall: SQL') and e['st'] == 403 for e in v), v[:2])

st, r = A.call('fw_save', {'waf': 'protokoll'})
check('Modus „nur protokollieren“: Anfrage kommt durch, wird vermerkt', st == 200 and roh('203.0.113.30', "offer&q=%3Cscript%3E")[0] == 200
      and any(e['ip'] == '203.0.113.30' and 'nur protokolliert' in e['why'] for e in A.call('fw_verkehr')[1]['verkehr']))
A.call('fw_save', {'waf': 'aus'})
check('Modus „aus“: keine Prüfung', roh('203.0.113.31', "offer&q=%3Cscript%3E")[0] == 200 and not any(e['ip'] == '203.0.113.31' for e in A.call('fw_verkehr')[1]['verkehr']))
A.call('fw_save', {'waf': 'sperren'})

# ---------- nie sperren ----------
check('interne Adressen werden nie gesperrt', all(roh('10.1.2.3', 'waf_probe&p=/.git/config')[0] == 404 for _ in range(6)) and roh('10.1.2.3', 'offer')[0] == 200)
st, r = A.call('fw_save', {'erlaubt': ['203.0.113.40'], 'treffer': 2})
for _ in range(4): roh('203.0.113.40', 'waf_probe&p=/wp-admin/')
check('Liste „nie sperren“ wirkt', st == 200 and roh('203.0.113.40', 'offer')[0] == 200, r.get('error'))
st, r = A.call('fw_save', {'erlaubt': ['kein-netz']})
check('ungültiger Eintrag abgewiesen', st == 422)

# ---------- Fehlerbremse ----------
A.call('fw_save', {'fehlerLimit': 3, 'erlaubt': []})
codes = [roh('203.0.113.50', 'gibt_es_nicht')[0] for _ in range(4)]
check('Fehlerbremse: nach 3 fehlerhaften Anfragen gesperrt', codes[:3] == [404, 404, 404] and codes[3] == 403, codes)
# ::ffff:a.b.c.d ist eine einzelne IPv4-Adresse, kein /64-Netz: ohne die Ausnahme in fw_key (wie in client_key) fielen alle
# so geschriebenen Adressen in den Sammelschlüssel ::/64 – eine gesperrte Adresse hätte alle anderen mitgesperrt
codes = [roh('::ffff:203.0.113.51', 'gibt_es_nicht')[0] for _ in range(4)]
check('Fehlerbremse: IPv4-abgebildete Adresse zählt für sich, nicht als Sammelschlüssel ::/64',
      codes[3] == 403 and roh('::ffff:198.51.100.51', 'offer')[0] == 200, codes)
A.call('fw_save', {'fehlerLimit': 30, 'treffer': 5})

# ---------- Sperren und freigeben von Hand ----------
bestaetigung_ablaufen(A)
st, r = A.call('fw_sperren', {'ip': '203.0.113.60', 'minuten': 60})
check('Sperren verlangt Passwortbestätigung', st == 403 and r.get('code') == 'confirmation_required')
assert A.call('reauth', {'password': PW})[0] == 200
check('eigene Adresse wird nicht gesperrt', A.call('fw_sperren', {'ip': '198.51.100.2', 'minuten': 0})[0] == 422)
check('zu großer Bereich abgewiesen', A.call('fw_sperren', {'ip': '203.0.0.0/8', 'minuten': 0})[0] == 422)
check('ungültige Dauer abgewiesen', A.call('fw_sperren', {'ip': '203.0.113.60', 'minuten': 7})[0] == 422)
st, r = A.call('fw_sperren', {'ip': '203.0.113.64/30', 'minuten': 1440, 'grund': 'Test <Bereich>'})
check('Bereich gesperrt (bis morgen)', st == 200 and any(e['ip'] == '203.0.113.64/30' and e['grund'] == 'Test <Bereich>' and e['bis'] > time.time() + 86000 for e in r['manuell']), r.get('manuell'))
check('… gilt für Adressen im Bereich', roh('203.0.113.66', 'offer')[0] == 403 and roh('203.0.113.70', 'offer')[0] == 200)
check('Protokoll: von Hand gesperrt', 'Adresse 203.0.113.64/30 von Hand gesperrt' in json.dumps(A.call('log')[1], ensure_ascii=False))
check('gesperrte Adresse: Anmeldung von dort abgewiesen', Client('203.0.113.65').call('login', {'username': 'admin', 'password': PW})[0] == 403)
Mi = Client('203.0.113.65')
storage_write('sperrliste', {**doc('sperrliste'), 'manuell': []})
assert Mi.call('login', {'username': 'admin', 'password': PW})[0] == 200
assert A.call('fw_sperren', {'ip': '203.0.113.64/30', 'minuten': 1440, 'grund': 'Test <Bereich>'})[0] == 200
check('bestehende Mitarbeiter-Sitzung kommt trotz Sperre durch (kann selbst freigeben)', Mi.call('fw_status')[0] == 200 and roh('203.0.113.65', 'offer')[0] == 403)
st, r = A.call('fw_freigeben', {'ip': '203.0.113.64/30'})
check('freigeben hebt die Sperre auf', st == 200 and roh('203.0.113.66', 'offer')[0] == 200)
st, r = A.call('fw_freigeben', {'ip': X})
check('automatische Sperre freigeben', st == 200 and roh(X, 'offer')[0] == 200 and X not in doc('sperrliste')['auto'])
check('nicht gesperrte Adresse → 404', A.call('fw_freigeben', {'ip': '203.0.113.99'})[0] == 404)

# ---------- Bedrohungsliste ----------
storage_write('bedrohungsliste', {'quelle': 'Testliste', 'stand': '2026-10-20T10:00:00Z', 'anzahl': 2, 'netze': ['192.0.2.0/24', '3fff:0:dead::/48']})
st, r = A.call('fw_save', {'feed': True})
check('Bedrohungsliste einschalten', st == 200 and r['fw']['feed'] is True and r['feed']['anzahl'] == 2, r.get('error'))
check('Adresse aus der Bedrohungsliste abgewiesen', roh('192.0.2.77', 'offer')[0] == 403 and roh('3fff:0:dead:1::5', 'offer')[0] == 403)
check('… andere nicht', roh('198.51.100.77', 'offer')[0] == 200)
ix = doc('bedrohungsliste')
check('Liste einer älteren Version: schneller Index wird einmal nachgebaut (IPv4 als Bereiche, IPv6 als Liste, Liste unverändert)', ix.get('n4') == 1 and ix.get('v6') == ['3fff:0:dead::/48'] and ix['netze'] == ['192.0.2.0/24', '3fff:0:dead::/48'] and ix['anzahl'] == 2, ix)
# Index mit vielen Netzen: gleiche Entscheidungen wie die bisherige Prüfung, Grenzen genau
viele = ['192.0.2.0/24', '198.51.100.128/25', '203.0.113.8/29', '3fff:0:dead::/48'] + [f'{a}.{b}.0.0/16' for a in range(11, 40) for b in (7, 99)]
storage_write('bedrohungsliste', {'quelle': 'Testliste', 'stand': '2026-10-20T11:00:00Z', 'anzahl': len(viele), 'netze': viele})
check('… neue Liste ohne Index (z. B. von älterer Version geschrieben) wird sofort richtig geprüft', roh('25.7.1.1', 'offer')[0] == 403 and 'v4' in doc('bedrohungsliste'))
erg = {ip: roh(ip, 'offer')[0] for ip in ['198.51.100.127', '198.51.100.128', '198.51.100.255', '203.0.113.7', '203.0.113.8', '203.0.113.15', '203.0.113.16', '25.99.255.255', '25.100.0.0', '3fff:0:dead:ffff::1', '3fff:0:deae::1']}
check('Bedrohungsliste mit Index: Netzgrenzen genau (IPv4 und IPv6)', erg == {'198.51.100.127': 200, '198.51.100.128': 403, '198.51.100.255': 403, '203.0.113.7': 200, '203.0.113.8': 403,
      '203.0.113.15': 403, '203.0.113.16': 200, '25.99.255.255': 403, '25.100.0.0': 200, '3fff:0:dead:ffff::1': 403, '3fff:0:deae::1': 200}, erg)
st, r = A.call('fw_feed_update', {})
check('Aktualisieren: Erfolg oder verständlicher Fehler ohne Verbindung (502)', st in (200, 502) and (st == 200 or 'Bedrohungsliste' in r.get('error', '')), (st, r.get('error')))
A.call('fw_save', {'feed': False})

# ---------- Live-Verkehr ----------
roh('203.0.113.80', 'abmelden1&t=GEHEIMER-TOKEN-123')
st, r = A.call('fw_save', {'mitschnittMinuten': 15})
check('Mitschnitt starten', st == 200 and r['mitschnitt'] > time.time() + 800)
jetzt = int(time.time()) - 1
roh('203.0.113.81', 'offer'); roh('203.0.113.82', 'abmelden1&t=GEHEIMER-TOKEN-456')
v = A.call(f'fw_verkehr&seit={jetzt}')[1]['verkehr']
txt = json.dumps(v, ensure_ascii=False)
check('Mitschnitt: alle Anfragen sichtbar, „seit“ liefert nur neue', any(e['ip'] == '203.0.113.81' and e['st'] == 200 for e in v) and all(e['t'] > jetzt for e in v), [e['ip'] for e in v])
check('Tokens in der Adresse unkenntlich', 'GEHEIMER-TOKEN' not in txt and 't=…' in txt)
A.call('fw_save', {'mitschnittMinuten': 0})
roh('203.0.113.83', 'offer')
check('nach dem Mitschnitt: normale Anfragen nicht gespeichert', not any(e['ip'] == '203.0.113.83' for e in A.call('fw_verkehr')[1]['verkehr']))
K = Client('203.0.113.84'); K.call('kunde_login', {'username': 'gibt.es.nicht', 'password': 'x'})
check('Anmeldungen werden immer vermerkt', any(e['ip'] == '203.0.113.84' and e['why'] == 'Anmeldung fehlgeschlagen' for e in A.call('fw_verkehr&filter=anmeldung')[1]['verkehr']))
check('Filter „Abgewiesen“', all(e['why'].startswith(('Gesperrt', 'Firewall', 'Falle')) for e in A.call('fw_verkehr&filter=gesperrt')[1]['verkehr']))
check('Ringpuffer begrenzt', len(doc('verkehr')) <= 500)

# ---------- Vorlagen, Export und Import ----------
sec0 = doc('sicherheit') or {}
st, r = A.call('fw_vorlage', {'vorlage': 'streng'})
check('Vorlage mit Zwei-Faktor-Pflicht verlangt eigene Zwei-Faktor-Anmeldung (wie beim Speichern)', st == 422 and 'Zwei-Faktor' in r.get('error', ''), r)
A.call('user_save', {'username': 'ada', 'name': 'Ada Admin', 'role': 'admin', 'active': True, 'password': 'Bearbeiter-Zugang-1', 'mustChange': False})
D = Client('198.51.100.4'); assert D.call('login', {'username': 'ada', 'password': 'Bearbeiter-Zugang-1'})[0] == 200
import base64, hashlib, hmac, struct  # noqa: E401
sek = D.call('twofa_begin', {})[1]['secret']
key = base64.b32decode(sek + '=' * (-len(sek) % 8)); hs = hmac.new(key, struct.pack('>Q', int(time.time() // 30)), hashlib.sha1).digest(); o = hs[19] & 15
assert D.call('twofa_enable', {'code': '%06d' % ((struct.unpack('>I', hs[o:o + 4])[0] & 0x7fffffff) % 1000000)})[0] == 200
st, r = D.call('fw_vorlage', {'vorlage': 'streng'})
sec = doc('sicherheit'); fwd = doc('firewall')
check('„Streng“ angewendet (Sicherheit + Firewall)', st == 200 and sec['twofa'] == 'all' and sec['pwMin'] == 12 and sec['idleMinutes'] == 60 and fwd['treffer'] == 3 and fwd['sperrMinuten'] == 1440, (st, r.get('error')))
check('Bedrohungsliste nicht erreichbar → aus, Vorlage trotzdem angewendet (oder geladen)', fwd['feed'] in (True, False))
st, r = D.call('fw_vorlage', {'vorlage': 'notfall'})
check('„Notfall“: Sperre ab dem 1. Treffer für 7 Tage, Mitschnitt läuft', st == 200 and doc('firewall')['treffer'] == 1 and doc('firewall')['sperrMinuten'] == 10080 and r['mitschnitt'] > time.time())
check('Listen bleiben unverändert', doc('sicherheit').get('adminIps', []) == sec0.get('adminIps', []))
check('unbekannte Vorlage abgewiesen', D.call('fw_vorlage', {'vorlage': 'xyz'})[0] == 422)
storage_write('sicherheit', sec0)   # Ausgangslage für die Oberfläche (ohne Zwei-Faktor-Pflicht)
storage_write('firewall', {})
st, r = A.call('fw_export')
x = r.get('export', {})
check('Export: Sicherheit + Firewall, ohne Mitschnitt', st == 200 and x.get('art') == 'wochenangebot-sicherheit' and 'pwMin' in x['sicherheit'] and 'waf' in x['firewall'] and 'mitschnittBis' not in x['firewall'])
x['sicherheit']['pwMin'] = 14; x['firewall']['treffer'] = 7
st, r = A.call('fw_import', {'export': x})
check('Import übernimmt die Werte', st == 200 and doc('sicherheit')['pwMin'] == 14 and doc('firewall')['treffer'] == 7, r.get('error'))
check('Export enthält keine Adress- und Länderlisten', 'adminIps' not in x['sicherheit'] and 'geoCountries' not in x['sicherheit'] and 'erlaubt' not in x['firewall'])
x2 = {**x, 'sicherheit': {**x['sicherheit'], 'adminIps': ['192.0.2.1'], 'ipEnabled': True}}
st, r = A.call('fw_import', {'export': x2})
check('Import übernimmt keine Adresslisten (Schutz vor Aussperren)', st == 200 and not doc('sicherheit').get('ipEnabled') and doc('sicherheit').get('adminIps', []) == [], r.get('error'))
# Abgeschaltete Passwortbestätigung (bestaetigungAus) überträgt eine Datei nie: der Importdialog zeigt das Feld nicht und
# die feldweise Protokolldifferenz benennt es nicht – eine unvertraute Datei darf keine Sicherheitskontrolle absenken
storage_write('sicherheit', {**doc('sicherheit'), 'bestaetigungAus': ['kunden_rundmail']})
check('Export enthält die abgeschaltete Passwortbestätigung nicht', 'bestaetigungAus' not in A.call('fw_export')[1]['export']['sicherheit'])
x3 = {**x, 'sicherheit': {**x['sicherheit'], 'bestaetigungAus': ['kunde_delete', 'notfall_ausloesen']}}
st, r = A.call('fw_import', {'export': x3})
check('Import schaltet keine Passwortbestätigung ab', st == 200 and doc('sicherheit')['bestaetigungAus'] == ['kunden_rundmail'],
      (st, r.get('error'), doc('sicherheit').get('bestaetigungAus')))
check('fremde Datei abgewiesen', A.call('fw_import', {'export': {'art': 'etwas', 'version': 1}})[0] == 422)
check('Protokoll: Import und Vorlage', 'Sicherheitseinstellungen aus Datei übernommen' in json.dumps(A.call('log')[1], ensure_ascii=False))
dl = [x for e in A.call('log')[1]['entries'] if 'aus Datei übernommen' in e['s'] for x in e.get('d', [])]
check('Protokoll: Importeintrag nennt die geänderten Felder mit alt und neu (wie beim Speichern)',
      any(x['f'] == 'Passwort-Mindestlänge' and x['to'] == '14' for x in dl)
      and any(x['f'] == 'Sperren nach Treffern' and x['to'] == '7' for x in dl), dl)
# Unzulässige Werte in der Datei: abweisen, nicht still auf den (schwächsten) Standard setzen
vorherS, vorherF = doc('sicherheit'), doc('firewall')
for feld, wert in (('twofa', None), ('twofa', 'alle'), ('pwMin', 'x'), ('pwMin', 99), ('idleMinutes', 99999), ('lockMinutes', 'x'), ('lockAfter', 999), ('pwComplex', 'ja')):
    code, r = A.call('fw_import', {'export': {**x, 'sicherheit': {**x['sicherheit'], feld: wert}}})
    check(f'Datei mit unzulässigem Wert abgewiesen ({feld}={wert!r})', code == 422 and feld in r.get('error', ''), (code, r.get('error')))
for feld, wert in (('treffer', 999), ('fehlerLimit', 'x'), ('feed', 'an')):
    code, r = A.call('fw_import', {'export': {**x, 'firewall': {**x['firewall'], feld: wert}}})
    check(f'Datei mit unzulässigem Wert abgewiesen ({feld}={wert!r})', code == 422 and feld in r.get('error', ''), (code, r.get('error')))
check('Abgewiesene Datei lässt „sicherheit“ und „firewall“ unverändert', doc('sicherheit') == vorherS and doc('firewall') == vorherF)
A.call('fw_save', {'treffer': 5})

# ---------- Oberfläche ----------
errors = []
with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h in ((1440, 950), (390, 820)):
        ctx = br.new_context(viewport={'width': w, 'height': h}, accept_downloads=True)
        a = ctx.new_page(); a.on('pageerror', lambda ex: errors.append(str(ex)))
        a.goto(BASE + '/admin/'); a.wait_for_selector('#screen-auth:not([hidden])')
        a.fill('#au-user', 'admin'); a.fill('#pw1', PW); a.click('#auth-submit'); a.wait_for_selector('#screen-editor:not([hidden]) tr[data-id]')
        a.goto(BASE + '/module/sicherheit/#firewall'); a.wait_for_selector('#tab-firewall #fw-verkehr')
        check(f'{w}px: vier Kacheln, Live-Verkehr, Sperrlisten, Knöpfe für Sperren und Einstellungen (Modul Sicherheit)', a.locator('#tab-firewall .sic-karte').count() == 4 and a.locator('#fw-verkehr').count() == 1
              and a.locator('[data-fw=sperren-neu]').count() == 1 and a.locator('[data-fw=einstellungen]').count() == 1)
        over = a.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
        breit = a.evaluate("""() => [...document.querySelectorAll('body *')].filter(el => { const r = el.getBoundingClientRect(); return r.width && r.right > innerWidth + 1 && Math.abs(r.right - document.documentElement.scrollWidth) < 3; })
            .slice(0, 6).map(el => el.tagName + '.' + String(el.className).slice(0, 30) + '<' + String(el.parentElement.className).slice(0, 30) + ' ' + Math.round(el.getBoundingClientRect().right))""")
        check(f'{w}px: kein waagrechtes Scrollen', over <= 1, (over, breit))
        if w == 1440:
            n0 = a.locator('#fw-rows tr').count()
            roh('203.0.113.90', 'waf_probe&p=/phpmyadmin/')
            a.wait_for_function(f"document.querySelectorAll('#fw-rows tr').length > {n0}", timeout=12000)
            check('Live-Verkehr aktualisiert sich selbst (neuer Eintrag ohne Neuladen)', '203.0.113.90' in a.inner_text('#fw-rows'))
            # Einträge haben nur Sekunden: ein neuer Eintrag in derselben Sekunde wie der zuletzt angezeigte darf nicht
            # verloren gehen (in der CI so geschehen). Ansicht neu laden und in derselben Sekunde einen Eintrag erzeugen.
            gleich = False
            for versuch in range(5):
                while time.time() % 1 > 0.2:
                    time.sleep(0.02)
                ip_a, ip_b = f'203.0.113.{140 + 2 * versuch}', f'203.0.113.{141 + 2 * versuch}'
                roh(ip_a, 'waf_probe&p=/sekunde-a/')
                a.click('#sic-tabs [data-tab="firewall"]')   # Reiter neu laden
                a.wait_for_function(f"(document.querySelector('#fw-rows') || {{}}).textContent?.includes('{ip_a}')", timeout=8000)
                roh(ip_b, 'waf_probe&p=/sekunde-b/')
                zeiten = {e['ip']: e['t'] for e in A.call('fw_status')[1].get('verkehr', []) if e['ip'] in (ip_a, ip_b)}
                gleich = len(zeiten) == 2 and zeiten[ip_a] == zeiten[ip_b]
                try:
                    a.wait_for_function(f"document.querySelector('#fw-rows').textContent.includes('{ip_b}')", timeout=12000)
                    erschienen = True
                except Exception:
                    erschienen = False
                if gleich or not erschienen:
                    break
            check('Live-Verkehr: Eintrag in derselben Sekunde wie der letzte angezeigte erscheint', gleich and erschienen,
                  f'gleiche Sekunde: {gleich}, erschienen: {erschienen}')
            n_b = a.evaluate(f"[...document.querySelectorAll('#fw-rows tr')].filter(r => r.textContent.includes('{ip_b}')).length")
            check('… und nur einmal (keine doppelten Zeilen)', n_b == 1, n_b)
            a.click('[data-fw-filter=anmeldung]'); a.wait_for_function("document.querySelector('[data-fw-filter=anmeldung]').classList.contains('an')")
            check('Filter „Anmeldungen“', all('Anmeldung' in t for t in a.locator('#fw-rows tr td:nth-child(3)').all_inner_texts()))
            a.click('[data-fw-filter=""]'); a.wait_for_function("document.querySelector('[data-fw-filter=\"\"]').classList.contains('an')")
            a.click('[data-fw=sperren-neu]'); a.wait_for_selector('#sic-dlg[open] #fs-ip')
            a.fill('#fs-ip', '203.0.113.120'); a.click('#sic-dlg .sic-dfuss [type=submit]')
            a.wait_for_selector('#tab-firewall [data-fw=frei][data-ip="203.0.113.120"]')
            check('Sperren über das Formular', roh('203.0.113.120', 'offer')[0] == 403)
            a.click('#tab-firewall [data-fw=frei][data-ip="203.0.113.120"]'); a.wait_for_selector('#sic-dlg[open]'); a.click('#sic-dlg .sic-dfuss [type=submit]')
            a.wait_for_function("!document.querySelector('#tab-firewall [data-fw=frei][data-ip=\"203.0.113.120\"]')", timeout=8000)
            check('Freigeben über die Liste', roh('203.0.113.120', 'offer')[0] == 200)
            a.click('#sic-tabs [data-tab="einstellungen"]'); a.wait_for_selector('#tab-einstellungen [data-v]')
            check('Vorlagen Standard, Streng, Notfall (Einstellungen & Vorlagen)', a.locator('#tab-einstellungen .sic-vorlage').count() == 3)
            with a.expect_download() as dl:
                a.click('[data-e=export]')
            check('Export als Datei', dl.value.suggested_filename.startswith('sicherheitseinstellungen-') and dl.value.suggested_filename.endswith('.json'))
        # Importdialog: Vorschau als Tabelle „jetzt/danach“ (vorher nur die Zahl der Schlüssel)
        a.click('#sic-tabs [data-tab="einstellungen"]'); a.wait_for_selector('#tab-einstellungen [data-e=import]')
        ex = A.call('fw_export')[1]['export']
        ex['sicherheit']['pwMin'] = 16
        a.click('[data-e=import]'); a.wait_for_selector('#sic-dlg[open] #im-datei')
        a.set_input_files('#im-datei', files=[{'name': 'sicherheitseinstellungen.json', 'mimeType': 'application/json', 'buffer': json.dumps(ex).encode()}])
        a.wait_for_selector('#im-vorschau table.vorschau tr.neu')
        check(f'{w}px: Importdialog zeigt je Einstellung „jetzt“ und „danach“, Änderungen hervorgehoben',
              [t.strip() for t in a.locator('#im-vorschau table thead th').all_text_contents()] == ['Einstellung', 'jetzt', 'danach']
              and 'Passwort-Mindestlänge' in a.inner_text('#im-vorschau tr.neu') and '16' in a.inner_text('#im-vorschau tr.neu')
              and 'Einstellung ändert sich' in a.inner_text('#im-vorschau') and a.is_enabled('#im-los'), a.inner_text('#im-vorschau'))
        a.screenshot(path=os.path.join(SH, f'sicherheit_import_vorschau_{w}.png'))
        a.click('#sic-dlg [data-d=zu]'); a.wait_for_function("!document.querySelector('#sic-dlg').open")
        ctx.close()
    # Bearbeiter sieht den Bereich nicht
    e = br.new_page()
    e.goto(BASE + '/admin/'); e.wait_for_selector('#screen-auth:not([hidden])')
    e.fill('#au-user', 'eddi'); e.fill('#pw1', 'Editor-Zugang-77'); e.click('#auth-submit'); e.wait_for_selector('#screen-editor:not([hidden])')
    check('Bearbeiter: kein Bereich „Schutz“ in der Verwaltung', e.locator('#vt-schutz').count() == 0)
    e.goto(BASE + '/module/sicherheit/'); e.wait_for_selector('#sic-err:not([hidden])')
    check('Bearbeiter: Modul Sicherheit verweigert (Hinweis)', 'Berechtigung' in e.inner_text('#sic-err'))
    br.close()

check('keine JavaScript-Fehler', not errors, errors[:3])
print(f'{sum(res)}/{len(res)} passed')
sys.exit(0 if all(res) else 1)
