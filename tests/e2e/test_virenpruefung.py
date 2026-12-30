"""Virenprüfung hochgeladener Dateien (GR-113, app/api/lib/virenpruefung.php). Der Scanner ist nachgebaut (Protokoll INSTREAM von
clamd auf AUX_PORT, WA_VIRENPRUEFUNG); mit dem echten ClamAV prüft tests/deploy/test_virenpruefung.sh dieselbe Bibliothek.
Geprüft: alle drei Wege (QM-System, Container-Import, Hausmeister) – ohne Fund gespeichert, mit Fund abgelehnt und nichts auf der
Platte; der Scanner bekommt genau die Bytes der Datei; Fund im Sicherheitszentrum (Vorfall, Zähler, Ereignisse) und als E-Mail,
derselbe Versuch meldet nicht noch einmal; nicht vollständig prüfbare Dateien abgelehnt; Scanner aus, Abbruch, unverständliche
Antwort: nichts gespeichert, bis ein Administrator die Pflicht abschaltet – dann ungeprüft gespeichert mit Vermerk, ein Fund
bleibt auch dann abgelehnt; während einer langen Prüfung laufen andere Uploads und Anfragen desselben Nutzers weiter;
Überwachung meldet eine Störung erst nach einer halben Stunde und nur einmal; Rechte; Oberfläche am PC und bei 390 px dunkel."""
import base64
import glob
import hashlib
import io
import json
import os
import socket
import struct
import subprocess
import threading
import time
import zipfile
from playwright.sync_api import sync_playwright
from containerimport_hilfe import USERS, PW, check, ende, nutzer_anlegen, container_anlegen, stand
from kunden_hilfe import B, Client
from smtp_test import TestSmtp
from umgebung import AUX_PORT, SH, SMTP_PORT, ablageordner, abwehr_bremse_loesen, shot, storage_raw, storage_write, until

# Testvirus EICAR (harmlos, von allen Virenscannern erkannt) – in zwei Teilen, damit kein Scanner diese Datei selbst meldet
EICAR = b'X5O!P%@AP[4\\PZX54(P^)7CC)7}$' + b'EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*'
SIGNATUR = 'Eicar-Test-Signature'


class Scanner:
    """Nachgebauter clamd: antwortet auf zVERSION und zINSTREAM. modus: ok | muell | abbruch | klein (nimmt höchstens 1 KB an)"""

    def __init__(self):
        self.modus, self.gesehen, self.warten, self.datum, self.sock = 'ok', [], None, time.gmtime(), None
        self.an()

    def an(self):
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('127.0.0.1', AUX_PORT)); self.sock.listen(16)
        threading.Thread(target=self._annehmen, args=(self.sock,), daemon=True).start()

    def aus(self):
        self.sock.shutdown(socket.SHUT_RDWR); self.sock.close()

    def _annehmen(self, sock):
        while True:
            try:
                c, _ = sock.accept()
            except OSError:
                return
            threading.Thread(target=self._antworten, args=(c,), daemon=True).start()

    def _antworten(self, c):
        with c, c.makefile('rb') as f:
            befehl = b''
            while (z := f.read(1)) not in (b'\0', b''):
                befehl += z
            if self.modus == 'abbruch':
                return
            if befehl == b'zVERSION':
                return c.sendall(b'ClamAV 1.5.5/28210/' + time.strftime('%a %b %d %H:%M:%S %Y', self.datum).encode() + b'\0')
            inhalt = b''
            while (n := struct.unpack('>I', f.read(4))[0]):
                inhalt += f.read(n)
                if self.modus == 'klein' and len(inhalt) > 1024:
                    return c.sendall(b'INSTREAM size limit exceeded. ERROR\0')
            self.gesehen.append(inhalt)
            if self.warten and b'LANGSAM' in inhalt:
                self.warten.wait(20)
            c.sendall(b'was soll das\0' if self.modus == 'muell' else b'stream: ' + SIGNATUR.encode() + b' FOUND\0' if EICAR in inhalt
                      else b'stream: Heuristics.Limits.Exceeded.MaxRecursion FOUND\0' if b'VERSCHACHTELT' in inhalt else b'stream: OK\0')


def pdf(text=b'', groesse=0):
    return b'%PDF-1.7\n' + text + b'\n' + b'x' * max(0, groesse - len(text) - 10)


def senden(cli, aktion, name, inhalt, teil=2 * 1024 * 1024, **mehr):
    """Datei in Teilen hochladen wie die Oberfläche → (Status, letzte Antwort)"""
    upload, nr = '', 0
    while True:
        stueck = inhalt[nr * teil:(nr + 1) * teil]
        st, r = cli.call(aktion, {**mehr, 'name': name, 'groesse': len(inhalt), 'sha256': hashlib.sha256(inhalt).hexdigest(), 'upload': upload, 'teil': nr,
                                  'daten': base64.b64encode(stueck).decode()})
        if st != 200 or r.get('fertig'):
            return st, r
        upload = r['upload']; nr += 1


qm = lambda cli, name, inhalt, **mehr: senden(cli, 'qs_datei_hochladen', name, inhalt, dokument='eingang', version='', **mehr)
abgelegt = lambda: sorted(glob.glob(os.path.join(ablageordner(), 'dateien', '*', '??', '*.bin')))
reste = lambda: glob.glob(os.path.join(ablageordner(), 'dateien', '.teile', '*'))
lies = lambda name: json.loads((storage_raw(name) or 'null').split('?>\n', 1)[-1])
protokoll = lambda art: [e for e in A.call('log')[1]['entries'] if e['a'] == art]


def vorfaelle(art):
    return [v for v in (lies('abwehr-lage') or {}).get('vorfaelle', []) if v['art'].startswith(art)]


SC = Scanner()
smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
USERS['ina'][3].extend(['qs.bearbeiten', 'hausmeister.melden'])
A, I, L = nutzer_anlegen()
c1 = container_anlegen(I, 'VIREN-1')
check('Benachrichtigung „Sicherheitsereignisse“ eingerichtet', A.call('benachrichtigung_save', {'events': {'sicherheit': {'on': True, 'to': 'it@example.org'}}})[0] == 200)
until(lambda: smtp.messages, 3)   # Meldungen zur Einrichtung der Zugänge kommen erst nach der Antwort
storage_write('benachrichtigung-stand', {}); smtp.messages.clear()   # sonst gilt noch deren Pause von zehn Minuten

# ---------- Ohne Fund: gespeichert, der Scanner hat genau diese Datei gesehen ----------
gross = pdf(b'Lieferschein', 5 * 1024 * 1024 + 123)   # drei Teile
st, r = qm(I, 'Lieferschein.pdf', gross)
check('QM-System: Datei ohne Fund gespeichert', st == 200 and r.get('fertig') and len(abgelegt()) == 1, (st, r))
check('Scanner bekam genau die Bytes der Datei, einmal am Ende', SC.gesehen == [gross], [len(x) for x in SC.gesehen])
st, r = senden(I, 'containerimport_dokument_hochladen', 'Rechnung.pdf', pdf(b'Rechnung'), sendung=c1['id'], arten=['sonst'])
check('Container-Import: Datei ohne Fund gespeichert', st == 200 and len(abgelegt()) == 2, (st, r))
JPEG = b'\xff\xd8\xff\xe0' + b'bild' * 50
foto = lambda inhalt: I.call('hausmeister_foto_hochladen', {'groesse': len(inhalt), 'daten': base64.b64encode(inhalt).decode()})
st, r = foto(JPEG)
check('Hausmeister: Foto ohne Fund angenommen', st == 200 and r.get('foto'), (st, r))
vorher, offen = abgelegt(), reste()

# ---------- Fund: überall abgelehnt, nichts bleibt liegen ----------
MELDUNG = 'Schadsoftware gefunden (' + SIGNATUR + ')'
for name, tun in {'QM-System': lambda: qm(I, 'Bewerbung.pdf', pdf(EICAR)),
                  'QM-System, Fund erst im letzten Teil': lambda: qm(I, 'Bewerbung lang.pdf', gross + EICAR),
                  'QM-System, Ordner-Import': lambda: senden(I, 'qs_datei_hochladen', 'Import.pdf', pdf(EICAR + b' '), dokument='', version='', sammeln=True, herkunft='QM/Import.pdf'),
                  'Container-Import': lambda: senden(I, 'containerimport_dokument_hochladen', 'Rechnung 2.pdf', pdf(b'R2' + EICAR), sendung=c1['id'], arten=['sonst']),
                  'Hausmeister': lambda: foto(JPEG + EICAR)}.items():
    st, r = tun()
    check(f'{name}: Datei mit Schadsoftware abgelehnt, mit verständlicher Meldung', st == 422 and MELDUNG in r.get('error', '') and 'nicht gespeichert' in r['error'], (st, r))
check('Nach den Ablehnungen liegt nichts Neues in der Ablage und kein Rest unter .teile', abgelegt() == vorher and reste() == offen, (abgelegt(), reste()))
check('Container-Import: abgelehnte Datei steht nicht am Container', [d['name'] for d in I.call('containerimport_dokumente&sendung=' + c1['id'])[1]['dokDateien']] == ['Rechnung.pdf'])

# ---------- Meldung im Sicherheitszentrum und per E-Mail ----------
until(lambda: len(vorfaelle('virus:')) == 5)   # eingetragen nach der Antwort
v = vorfaelle('virus:')
check('Je Datei ein Vorfall mit Signatur, Dateiname, Anwendung und Person', len(v) == 5 and all(SIGNATUR in x['text'] and 'Ina Import' in x['text'] for x in v)
      and any('„Bewerbung.pdf“ (' in x['text'] for x in v) and any('Container-Import' in x['text'] for x in v), [x['text'] for x in v])
check('Vorfälle stehen im Protokoll', len([e for e in protokoll('security') if 'Schadsoftware' in e['s']]) == 5, protokoll('security')[:2])
check('E-Mail an die Empfänger der Sicherheitsereignisse', until(lambda: any('Schadsoftware' in m['subject'] + m['text'] for m in smtp.messages)), ([m['subject'] for m in smtp.messages], lies('benachrichtigung-stand'), lies('mailversand')))
qm(I, 'Bewerbung.pdf', pdf(EICAR))
until(lambda: any(x['n'] == 2 for x in vorfaelle('virus:')))
v2 = vorfaelle('virus:')
check('Derselbe Versuch noch einmal: derselbe Vorfall zählt weiter, keine neue Meldung', len(v2) == 5 and max(x['n'] for x in v2) == 2 and len([e for e in protokoll('security') if 'Schadsoftware' in e['s']]) == 5, [(x['n'], x['text'][:40]) for x in v2])
ab = A.call('sicherheit_abwehr')[1]['abwehr']
g = next((x for x in ab['gruppen'] if x['key'] == 'virus'), {})
check('Abwehr: eigene Zahl „Schadsoftware“', g.get('label') == 'Schadsoftware' and g.get('h24') == 6, g)
check('Ein Fund sperrt weder die Adresse noch hebt er die Abwehrstufe', ab['stufe'] == 0 and I.call('qs_start')[0] == 200, ab['stufe'])

# ---------- Nicht vollständig prüfbar ----------
puffer = io.BytesIO()
with zipfile.ZipFile(puffer, 'w', zipfile.ZIP_STORED) as z:
    z.writestr('a.txt', 'VERSCHACHTELT')
st, r = qm(I, 'Archiv.zip', puffer.getvalue())
check('Nicht vollständig prüfbares Archiv abgelehnt, mit Ausweg', st == 422 and 'nicht vollständig' in r.get('error', '') and 'entpacken' in r['error'], (st, r))
SC.modus = 'klein'
st, r = qm(I, 'Riesig.pdf', pdf(b'gross', 3 * 1024 * 1024))
check('Größer als der Scanner annimmt: abgelehnt, kein Hängenbleiben', st == 422 and 'nicht vollständig' in r.get('error', ''), (st, r))
SC.modus = 'ok'
check('Beides im Protokoll, ohne Vorfall', len(protokoll('virenpruefung')) == 2 and len(vorfaelle('virus:')) == 5, protokoll('virenpruefung'))
check('Auch davon bleibt nichts liegen', abgelegt() == vorher and reste() == offen, reste())

# ---------- Lange Prüfung hält niemanden auf ----------
SC.warten = threading.Event()
erg = {}
t = threading.Thread(target=lambda: erg.update(lang=qm(I, 'Video.pdf', pdf(b'LANGSAM'))))
t.start()
until(lambda: any(b'LANGSAM' in x for x in SC.gesehen))
t0 = time.time()
A.call('user_save', {'id': '', 'name': 'Zoe Zweit', 'username': 'zoe', 'role': 'editor', 'active': True, 'password': 'Zweiter-Zugang-77', 'mustChange': False})
zid = next(u['id'] for u in A.call('users')[1]['users'] if u['username'] == 'zoe')
A.call('user_save', {'id': zid, 'name': 'Zoe Zweit', 'role': 'editor', 'active': True, 'grant': ['qs.bearbeiten'], 'deny': []})
Z = Client('198.51.100.30'); Z.call('login', {'username': 'zoe', 'password': 'Zweiter-Zugang-77'})
st, r = qm(Z, 'Kurz.pdf', pdf(b'kurz'))
st2, _ = I.call('qs_start')
check('Während einer langen Prüfung: anderer Upload und andere Anfrage derselben Sitzung laufen durch', st == 200 and r.get('fertig') and st2 == 200 and t.is_alive() and time.time() - t0 < 15, (st, st2, t.is_alive()))
SC.warten.set(); t.join(30); SC.warten = None
check('Danach ist auch die lange geprüfte Datei gespeichert', erg['lang'][0] == 200 and erg['lang'][1].get('fertig') and len(abgelegt()) == len(vorher) + 2, erg)

# ---------- Scanner gestört: nichts wird ungeprüft gespeichert ----------
vorher = abgelegt()
for modus, name in {'aus': 'Scanner aus', 'abbruch': 'Verbindung ohne Antwort', 'muell': 'unverständliche Antwort'}.items():
    SC.aus() if modus == 'aus' else setattr(SC, 'modus', modus)
    st, r = qm(I, 'Plan.pdf', pdf(b'Plan'))
    check(f'{name}: Datei nicht gespeichert, mit verständlicher Meldung', st == 422 and 'Virenprüfung antwortet gerade nicht' in r.get('error', '') and abgelegt() == vorher, (st, r))
    if modus == 'aus':
        s = A.call('security_status')[1]
        check('Einstellungen und Prüfliste zeigen die Störung', s['viren']['stufe'] == 'bad' and s['viren']['wert'] == 'antwortet nicht' and any(c['title'] == 'Virenprüfung' and c['level'] == 'bad' for c in s['config']), s['viren'])
        d = A.call('security_diag', {'check': 'viren'})[1]['result']
        check('Diagnose meldet die Störung', not d['ok'] and len(d['items']) == 1, d)
        SC.an()
SC.modus = 'ok'

# ---------- Pflicht abschalten: nur Administrator, nur für den Ausfall ----------
S = A.call('security_status')[1]['settings']
check('Pflicht ist ab Werk an', S['virenPflicht'] is True, S)
check('Einstellung nur für Administratoren', I.call('security_save', {**S, 'virenPflicht': False})[0] == 403 and L.call('security_diag', {'check': 'viren'})[0] == 403)
check('Ältere Oberfläche ohne das Feld ändert nichts', A.call('security_save', {k: x for k, x in S.items() if k != 'virenPflicht'})[1]['settings']['virenPflicht'] is True)
A.call('reauth', {'password': PW})
st, r = A.call('security_save', {**S, 'virenPflicht': False})
check('Abschalten steht im Protokoll', st == 200 and r['settings']['virenPflicht'] is False and any('Virenprüfung' in json.dumps(e.get('d', []), ensure_ascii=False) for e in protokoll('security')), (st, r))
SC.modus = 'abbruch'
st, r = qm(I, 'Notfallplan.pdf', pdf(b'Notfallplan'))
check('Ohne Pflicht während der Störung: gespeichert und als ungeprüft vermerkt', st == 200 and len(abgelegt()) == len(vorher) + 1 and any('„Notfallplan.pdf“' in e['s'] and 'ungeprüft' in e['s'] for e in protokoll('virenpruefung')), (st, r, protokoll('virenpruefung')[:1]))
SC.modus = 'ok'
check('Ohne Pflicht: Schadsoftware wird weiter abgelehnt', qm(I, 'Doch.pdf', pdf(b'doch' + EICAR))[0] == 422)
A.call('security_save', {**S, 'virenPflicht': True})

# ---------- Diagnose und Überwachung ----------
d = A.call('security_diag', {'check': 'viren'})[1]['result']
check('Diagnose: Signaturen, Testvirus erkannt, gewöhnliche Datei ohne Fund', d['ok'] and [x['level'] for x in d['items']] == ['ok'] * 3 and 'Signaturen vom' in d['items'][0]['value'], d)
APP = os.path.dirname(os.environ['UDATA'])


def ueberwachen(adresse=f'127.0.0.1:{AUX_PORT}'):
    """Ein Durchgang der Überwachung wie nach der Statusabfrage, ohne die Bremse von zehn Minuten"""
    abwehr_bremse_loesen()
    p = subprocess.run(['php', '-r', 'const WA_API = true; const WA_CLI = true; $_SERVER["REMOTE_ADDR"] = "127.0.0.1"; require $argv[1] . "/api/lib/laden.php"; viren_ueberwachen(); $GLOBALS["notify_queue"] = [];', '--', APP],
                       capture_output=True, text=True, env={**os.environ, 'WA_VIRENPRUEFUNG': adresse, 'WA_POSTAUSGANG': 'warteschlange'})
    assert p.returncode == 0 and not p.stdout, (p.stdout, p.stderr)


tot = '127.0.0.1:9'
ueberwachen()
check('Überwachung: alles in Ordnung – kein Vermerk', not lies('virenpruefung'), lies('virenpruefung'))
ueberwachen(tot)
check('Überwachung: Störung bemerkt, aber noch nicht gemeldet (Neustart)', lies('virenpruefung')['seit'] > time.time() - 60 and not vorfaelle('virenpruefung'))
storage_write('virenpruefung', {'seit': int(time.time()) - 1900})
ueberwachen(tot); ueberwachen(tot)
v = vorfaelle('virenpruefung:bad')
check('Überwachung: nach einer halben Stunde ein Vorfall, wiederholt nur gezählt', len(v) == 1 and v[0]['n'] == 2 and 'antwortet nicht' in v[0]['titel'] and len([e for e in protokoll('security') if 'Virenprüfung: antwortet nicht' in e['s']]) == 1, v)
ueberwachen()
check('Überwachung: Störung vorbei, Vermerk gelöscht', not lies('virenpruefung'), lies('virenpruefung'))
SC.datum = time.gmtime(time.time() - 6 * 86400)
check('Alte Signaturen: Warnung', A.call('security_status')[1]['viren']['wert'] == 'Signaturen veraltet')
storage_write('virenpruefung', {'seit': int(time.time()) - 1900}); ueberwachen()
check('Alte Signaturen: Vorfall', [('Signaturen veraltet' in x['titel'], x['text'][:14]) for x in vorfaelle('virenpruefung:warn')] == [(True, 'Signaturen vom')], vorfaelle('virenpruefung'))
SC.datum = time.gmtime()

# ---------- Oberfläche ----------
errs = []
with sync_playwright() as p:
    br = p.chromium.launch()

    def oeffnen(user, pw, ziel, bereit, vp, schema='light'):
        ctx = br.new_context(viewport=vp, color_scheme=schema)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(B + '/admin/'); pg.wait_for_selector('#screen-auth:not([hidden])')
        pg.fill('#au-user', user); pg.fill('#pw1', pw); pg.click('#auth-submit'); pg.wait_for_selector('#screen-editor:not([hidden])')
        pg.goto(B + ziel); pg.wait_for_selector(bereit)
        return pg

    pc = {'width': 1280, 'height': 900}
    pg = oeffnen('admin', PW, '/module/sicherheit/#einstellungen', '#e-viren', pc)
    karte = pg.inner_text('#e-viren')
    check('Einstellungen: Karte „Virenprüfung“ mit Zustand', 'aktiv' in karte and 'Signaturen vom' in karte and 'Hochladen gesperrt' in karte, karte)
    shot(pg, f'{SH}/viren-einstellungen.png')
    pg.click('[data-e="e-viren"]'); pg.wait_for_selector('#vi-pflicht')
    shot(pg, f'{SH}/viren-dialog.png')
    pg.uncheck('#vi-pflicht'); pg.click('#sic-dlg button[type="submit"]')
    pg.wait_for_selector('#sic-dlg input[type="password"], #e-viren strong')
    if pg.query_selector('#sic-dlg input[type="password"]'):
        pg.fill('#sic-dlg input[type="password"]', PW); pg.click('#sic-dlg button[type="submit"]')
    pg.wait_for_function("document.querySelector('#e-viren').textContent.includes('ungeprüft gespeichert')")
    check('Pflicht im Dialog abgeschaltet, Karte hebt es hervor', A.call('security_status')[1]['settings']['virenPflicht'] is False)
    A.call('security_save', {**S, 'virenPflicht': True})
    pg.click('#sic-tabs [data-tab="system"]'); pg.click('[data-diag="viren"]'); pg.wait_for_selector('[data-res="viren"]')
    check('System: „Virenprüfung testen“ zeigt das Ergebnis', 'Testvirus' in pg.inner_text('[data-res="viren"]') and 'erkannt' in pg.inner_text('[data-res="viren"]'), pg.inner_text('[data-res="viren"]'))
    shot(pg.locator('#sy-diagnose'), f'{SH}/viren-diagnose.png')
    pg.click('#sic-tabs [data-tab="abwehr"]'); pg.wait_for_selector('.ab-gruppen')
    check('Abwehr: Karte und Vorfälle zeigen den Fund', 'Schadsoftware' in pg.inner_text('.ab-gruppen') and 'Bewerbung.pdf' in pg.inner_text('.ab-vorfaelle'))
    shot(pg, f'{SH}/viren-abwehr.png')
    qs = oeffnen('ina', USERS['ina'][2], '/module/qs/#dokumente', '#qm-app:not([hidden])', pc)
    qs.click('#qm-d-eingang'); qs.wait_for_selector('#dlg-eingang[open] #ei-drop')
    with qs.expect_file_chooser() as fc:
        qs.click('#ei-drop')
    fc.value.set_files([{'name': 'Verseucht.pdf', 'mimeType': 'application/pdf', 'buffer': pdf(b'ui' + EICAR)}, {'name': 'Gut.pdf', 'mimeType': 'application/pdf', 'buffer': pdf(b'gut')}])
    qs.wait_for_selector('.qm-laden .fehler')
    check('QM-System: Grund steht bei der Datei, die andere wird abgelegt', 'Schadsoftware gefunden' in qs.inner_text('.qm-laden .fehler') and until(lambda: any(d['name'] == 'Gut.pdf' for d in I.call('qs_eingang')[1]['dateien'])), qs.inner_text('.qm-laden'))
    shot(qs, f'{SH}/viren-qm.png')
    for ziel, bereit, name in (('/module/sicherheit/#einstellungen', '#e-viren', 'einstellungen'), ('/module/sicherheit/#abwehr', '.ab-gruppen', 'abwehr')):
        h = oeffnen('admin', PW, ziel, bereit, {'width': 390, 'height': 844}, 'dark')
        check(f'390 px dunkel, {name}: nichts ragt heraus', h.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        h.locator(bereit).scroll_into_view_if_needed(); shot(h, f'{SH}/viren-{name}-390.png')
    br.close()
check('keine JavaScript-Fehler', not errs, errs)
smtp.close(); ende()
