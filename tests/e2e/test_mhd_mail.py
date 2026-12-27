"""Bestand → „MHD an Verkauf“: die MHD-Liste (Suche „MHD“: kürzestes MHD bis heute + 14 Tage) per E-Mail an die Empfänger der
Benachrichtigung „MHD-Liste an den Verkauf“ – Bild der Liste eingebettet (cid), Excel-Datei im Anhang. Rechte, Prüfungen
(Empfänger, Liste geändert, Bild), Inhalt der Excel-Datei aus dem gespeicherten Bestand, Versandprotokoll, Oberfläche
1440/390 px. Datumsangaben relativ zu heute; nur Test-Mailserver, keine echten E-Mails."""
import base64
import datetime as dt
import io
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib

from playwright.sync_api import sync_playwright

from kunden_hilfe import Client, B
from smtp_test import TestSmtp
from umgebung import SH, SMTP_PORT, storage_raw, until

PW = 'Sicheres-Passwort-1'
res = []


def check(n, c, i=''):
    res.append(bool(c))
    print(('PASS ' if c else 'FAIL ') + n + (('  ' + str(i)) if i else ''))


def png(w=300, h=120):
    """Kleines gültiges PNG (weiß) ohne Zusatzbibliotheken."""
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b'\xff' * (w * 3) for _ in range(h))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def teil(msg, typ):
    return [p for p in msg.walk() if p.get_content_type() == typ]


heute = dt.date.today()
tag = lambda n: (heute + dt.timedelta(days=n)).isoformat()   # noqa: E731
ARTIKEL = [
    {'code': '700001', 'name': 'Test Abgelaufen', 'kg': 40.0, 'mhd': tag(-2), 'mhdKg': 15.5, 'lots': []},
    {'code': '700002', 'name': 'Test Bald', 'kg': 120.25, 'mhd': tag(3), 'mhdKg': 60.0, 'lots': []},
    {'code': '700003', 'name': 'Test Zwei Wochen <b>fett</b>\uffff', 'kg': 80.0, 'mhd': tag(10), 'mhdKg': 80.0, 'lots': []},
    {'code': '700004', 'name': 'Test Später', 'kg': 300.0, 'mhd': tag(30), 'mhdKg': 300.0, 'lots': []},
    {'code': '700005', 'name': 'Test Ohne MHD', 'kg': 50.0, 'lots': []},
]
ZUGANG = [{'code': '700002', 'name': 'Test Bald', 'kg': 25.5, 'arrival': tag(2), 'lot': 'Z-1'}]
IN_LISTE = ['700001', '700002', '700003']

smtp = TestSmtp(SMTP_PORT, password='Test-Postfach-1')
A = Client('198.51.100.2')
check('admin login', A.call('login', {'username': 'admin', 'password': PW})[0] == 200)
check('Bestand mit MHD relativ zu heute übernommen', A.call('stock_import', {'date': heute.isoformat(), 'source': 'Test-MHD.xls', 'articles': ARTIKEL, 'incoming': ZUGANG})[0] == 200)
A.call('user_save', {'id': '', 'name': 'Erika Editor', 'username': 'erika', 'role': 'editor', 'active': True, 'password': 'Editor-Zugang-77', 'mustChange': False})
A.call('user_save', {'id': '', 'name': 'Lea Leser', 'username': 'lea', 'role': 'viewer', 'active': True, 'password': 'Leser-Zugang-77', 'mustChange': False})
E = Client('198.51.100.3'); E.call('login', {'username': 'erika', 'password': 'Editor-Zugang-77'})
V = Client('198.51.100.4'); V.call('login', {'username': 'lea', 'password': 'Leser-Zugang-77'})
BILD = base64.b64encode(png()).decode()
GUT = {'codes': IN_LISTE, 'bild': 'data:image/png;base64,' + BILD}

# ---------- Rechte und Prüfungen ----------
check('ohne Anmeldung 401', Client('198.51.100.9').call('stock_mhd_senden', GUT)[0] == 401)
check('Leser ohne Recht „MHD-Liste senden“ → 403', V.call('stock_mhd_senden', GUT)[0] == 403)
katalog = A.call('rechte')[1]['catalog']
check('Recht im Katalog (Bestand, Standard: Bearbeiter, setzt „Bestand ansehen“ voraus)', any(p['key'] == 'bestand.mhd_senden' and p['default'] == ['editor'] and p['requires'] == ['bestand.sehen'] for p in katalog))
code, r = E.call('stock_mhd_senden', GUT)
check('ohne Empfänger → 409 mit Hinweis auf die Verwaltung', code == 409 and 'Benachrichtigungen' in r.get('error', ''), r)
st = A.call('mail_status')[1]
ev = next((e for e in st['notify']['events'] if e['key'] == 'mhd'), None)
check('Benachrichtigung „MHD-Liste an den Verkauf“ in der Verwaltung (auf Knopfdruck)', ev and ev['manuell'] is True and ev['label'] == 'MHD-Liste an den Verkauf', ev)
check('Empfänger speichern', A.call('benachrichtigung_save', {'events': {'mhd': {'to': 'verkauf@example.org, leitung@example.org'}}})[0] == 200)
check('Bearbeiter darf die Empfänger nicht ändern', E.call('benachrichtigung_save', {'events': {'mhd': {'to': 'x@example.org'}}})[0] == 403)
code, r = E.call('stock_mhd_senden', {**GUT, 'codes': IN_LISTE[:2]})
check('Liste weicht vom Bestand ab → 409 (neu laden)', code == 409 and 'neu laden' in r.get('error', ''), r)
check('Artikel außerhalb der 14 Tage zählt als Abweichung', E.call('stock_mhd_senden', {**GUT, 'codes': IN_LISTE + ['700004']})[0] == 409)
check('ohne Bild → 422', E.call('stock_mhd_senden', {'codes': IN_LISTE})[0] == 422)
check('kein PNG → 422', E.call('stock_mhd_senden', {'codes': IN_LISTE, 'bild': base64.b64encode(b'GIF89a' + b'x' * 200).decode()})[0] == 422)
check('PNG zu klein → 422', E.call('stock_mhd_senden', {'codes': IN_LISTE, 'bild': base64.b64encode(png(20, 10)).decode()})[0] == 422)
check('kein Base64 → 422', E.call('stock_mhd_senden', {'codes': IN_LISTE, 'bild': '%%%'})[0] == 422)
# Der Anhang geht aus dem internen Postfach an den Verkauf: geprüft wird der ganze Puffer, nicht nur der PNG-Kopf –
# sonst gingen hinter einem gültigen Kopf nahezu beliebige Bytes als „image/png“ mit hinaus.
gut_ = png()
bild_ = lambda b: {'codes': IN_LISTE, 'bild': base64.b64encode(b).decode()}   # noqa: E731
check('gültiges PNG mit angehängten Fremdbytes → 422', E.call('stock_mhd_senden', bild_(gut_ + b'A' * 4096))[0] == 422)
check('nur Signatur und IHDR (kein Bildinhalt) → 422', E.call('stock_mhd_senden', bild_(gut_[:8 + 25]))[0] == 422)
check('zweites IEND angehängt → 422', E.call('stock_mhd_senden', bild_(gut_ + gut_[-12:]))[0] == 422)
check('PNG mit kaputter Blockprüfsumme → 422', E.call('stock_mhd_senden', bild_(gut_[:-1] + bytes([gut_[-1] ^ 0xff])))[0] == 422)

# ---------- Versand ----------
# MHD-Liste mit der Originalbezeichnung der Warenwirtschaft (Inhaber 03.11.2026): Bezeichnung1 aus dem Artikelstammdaten-
# Import, sonst der Name der Bestandsliste – nie die Angebotsbezeichnung; Merkmale aus den Stammdaten dahinter
check('Stammdaten mit Angebotsbezeichnung und Originalbezeichnung gespeichert', A.call('master_save', {'rev': A.call('master')[1]['master']['rev'], 'articles': [
      {'code': '700001', 'name': 'Abgelaufen fürs Angebot', 'category': 'Schwein', 'origin': None, 'condition': 'frisch'},
      {'code': '700002', 'name': 'Bald aus Stammdaten', 'nameWawi': 'Bald Original WinAB', 'category': 'Rind', 'origin': 'AR', 'condition': 'frisch'}]})[0] == 200)
st = A.call('stock')[1]['stock']
a2 = next(x for x in st['articles'] if x['code'] == '700002'); a1 = next(x for x in st['articles'] if x['code'] == '700001')
check('Bestandsliste: Angebotsbezeichnung angezeigt, Originalbezeichnung als nameOrig', a2['name'] == 'Bald aus Stammdaten' and a2.get('nameOrig') == 'Bald Original WinAB'
      and a1['name'] == 'Abgelaufen fürs Angebot' and a1.get('nameOrig') == 'Test Abgelaufen', (a1, a2))
n0 = len(smtp.messages)
code, r = E.call('stock_mhd_senden', {**GUT, 'codes': list(reversed(IN_LISTE))})
check('gesendet (Reihenfolge der Nummern egal), Ergebnis je Empfänger', code == 200 and r['artikel'] == 3 and [x['to'] for x in r['results']] == ['verkauf@example.org', 'leitung@example.org']
      and all(x['ok'] for x in r['results']), r)
until(lambda: len(smtp.messages) >= n0 + 2)
neu = smtp.messages[n0:]
check('je Empfänger eine E-Mail', sorted(m['to'][0] for m in neu) == ['leitung@example.org', 'verkauf@example.org'])
m = neu[0]
msg = m['msg']
check('Betreff: MHD-Liste mit Datum und Anzahl', re.match(r'MHD-Liste vom \d\d\.\d\d\.\d{4}: 3 Artikel mit MHD bis', m['subject']), m['subject'])
bilder = [b for b in teil(msg, 'image/png') if b['Content-ID'] != '<firmenlogo>']   # das eingebettete Firmenlogo im Briefkopf zählt nicht mit
check('Bild eingebettet (multipart/related, Content-ID, inline) und im HTML verwendet', len(bilder) == 1 and bilder[0]['Content-ID'] == '<mhd-liste>'
      and bilder[0].get_content_disposition() == 'inline' and 'cid:mhd-liste' in m['html'] and teil(msg, 'multipart/related'))
check('Bild unverändert übernommen', bilder and bilder[0].get_content() == png())
xl = [p for p in msg.walk() if p.get_content_type() == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
check('Excel-Datei im Anhang', len(xl) == 1 and xl[0].get_content_disposition() == 'attachment' and re.match(r'MHD-Liste_\d{4}-\d\d-\d\d\.xlsx', xl[0].get_filename() or ''), [p.get_content_type() for p in msg.walk()])
z = zipfile.ZipFile(io.BytesIO(xl[0].get_content()))
check('Excel: gültiges Paket (Arbeitsmappe, Blatt, Formate)', {'[Content_Types].xml', 'xl/workbook.xml', 'xl/worksheets/sheet1.xml', 'xl/styles.xml'} <= set(z.namelist()) and z.testzip() is None)
blatt = z.read('xl/worksheets/sheet1.xml').decode()
try:
    xml_ok = ET.fromstring(blatt) is not None
except ET.ParseError as e:
    xml_ok = False; print(e)
check('Excel: mit in XML verbotenem Zeichen im Artikelnamen (U+FFFF aus kopiertem Text) weiter lesbar', xml_ok and 'fett&lt;/b&gt;\ufffd' in blatt)
codes = re.findall(r'<t xml:space="preserve">(70000\d)</t>', blatt)
check('Excel: genau die MHD-Liste, früheste zuerst (ohne MHD in 30 Tagen, ohne Artikel ohne MHD)', codes == IN_LISTE, codes)
check('Excel: Name sicher (kein HTML), Mengen als Zahlen, Summen als Formel', '&lt;b&gt;fett&lt;/b&gt;' in blatt and '<v>120.25</v>' in blatt and '<v>25.5</v>' in blatt and '<f>SUM(' in blatt)
check('Excel: Kopf mit Preisen der Wochen (Absender darf Preisverlauf sehen) und ETA', 'Aktueller Preis KW' in blatt and 'Nächste ETA' in blatt and 'Erfasster Bestand' in blatt)
check('Originalbezeichnung in Excel und Text (nicht die Angebotsbezeichnung)', 'Bald Original WinAB' in blatt and 'Bald Original WinAB' in m['text']
      and 'Bald aus Stammdaten' not in m['text'] and 'Bald aus Stammdaten' not in blatt and 'Test Bald' not in m['text'])
check('ohne Originalbezeichnung im Stammsatz: Name der Bestandsliste', 'Test Abgelaufen' in m['text'] and 'Abgelaufen fürs Angebot' not in m['text'])
check('Excel und Text: Merkmale aus den Stammdaten hinter der Bezeichnung („Name · Fleischart · Herkunft · Zustand“)', 'Bald Original WinAB · Rind · AR · frisch' in blatt
      and 'Bald Original WinAB · Rind · AR · frisch' in m['text'])
check('Text: Liste und Hinweis auf den Anhang', '700002' in m['text'] and 'Excel-Datei im Anhang' in m['text'] and 'davon 1 bereits abgelaufen' in m['text'])
check('über das interne Postfach (ohne eigenes: Kunden-Postfach, angebot@)', m['from'] == 'angebot@example.org')
check('Versandprotokoll: Typ „mhd“ je Empfänger', storage_raw('mailversand').count('"typ":"mhd"') + storage_raw('mailversand').count('"typ": "mhd"') == 2)
code, r, raw = A.call('log', raw=True)
check('Protokoll: MHD-Liste gesendet', 'MHD-Liste (3 Artikel) an den Verkauf gesendet an verkauf@example.org' in raw)
check('ohne Breitenangabe (ältere Oberfläche): Bild höchstens 1100 px wie bisher', 'width="1100"' in m['html'] and 'max-width:1100px' in m['html'])
n0 = len(smtp.messages)
code, r = E.call('stock_mhd_senden', {**GUT, 'breite': 99999})
until(lambda: len(smtp.messages) >= n0 + 2)
check('Breite außerhalb 600–2000 px wird ignoriert (1100 px)', code == 200 and 'width="1100"' in smtp.messages[n0]['html'], code)
n0 = len(smtp.messages)
code, r = E.call('stock_mhd_senden', {'codes': IN_LISTE, 'breite': 1344, 'bild': base64.b64encode(png(6000, 60)).decode()})
until(lambda: len(smtp.messages) >= n0 + 2)
check('Bild bis 6000 px breit (dreifache Auflösung), Anzeigebreite aus der Oberfläche', code == 200 and 'width="1344"' in smtp.messages[n0]['html']
      and 'max-width:1344px' in smtp.messages[n0]['html'], code)
check('Bild breiter als 6000 px → 422', E.call('stock_mhd_senden', {'codes': IN_LISTE, 'bild': base64.b64encode(png(6001, 60)).decode()})[0] == 422)

# ---------- Oberfläche ----------
with sync_playwright() as p:
    br = p.chromium.launch()
    errs = []

    def anmelden(page, user, pw):
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(B + '/admin/'); page.wait_for_selector('#screen-auth:not([hidden])')
        page.fill('#au-user', user); page.fill('#pw1', pw); page.click('#auth-submit')
        page.wait_for_selector('#screen-editor:not([hidden])')
        page.click('#vt-stock'); page.wait_for_selector('.stab')

    a = br.new_page(viewport={'width': 1440, 'height': 950})
    anmelden(a, 'erika', 'Editor-Zugang-77')
    knopf = a.locator('[data-st=mhdmail]')
    check('Knopf „MHD an Verkauf“ links vor „Drucken“, im Design von „Bestand hochladen“', knopf.count() == 1 and 'MHD an Verkauf' in knopf.inner_text()
          and a.evaluate("document.querySelector('[data-st=mhdmail]').nextElementSibling.dataset.st") == 'print'
          and a.evaluate("document.querySelector('[data-st=mhdmail]').className") == a.evaluate("document.querySelector('[data-st=import]').className") == 'btn primary')
    # Suche „MHD“ (Inhaber 03.11.2026): immer nach kürzestem MHD – auch mit gemerkter Spaltensortierung –, volle Bezeichnung
    # der Warenwirtschaft ohne Merkmalzeile darunter; normale Liste weiter mit Angebotsbezeichnung und Merkmalen
    a.click('.stab [data-ssort="name"]'); a.click('.stab [data-ssort="name"]')   # Bezeichnung absteigend merken
    a.wait_for_function("document.querySelector('.stab th.s-name').getAttribute('aria-sort') === 'descending'")
    z1 = a.locator('.stab tr.srow:has(td.s-code:text-is("700001")) td.s-name')
    check('normale Liste: Angebotsbezeichnung mit Merkmalen darunter', 'Abgelaufen fürs Angebot' in z1.inner_text() and z1.locator('.s-merk').inner_text() == 'Schwein · frisch', z1.inner_text())
    a.fill('#st-q', 'MHD'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 3")
    zeilen = a.eval_on_selector_all('.stab tr.srow', 'e => e.map(x => [x.querySelector(".s-code").textContent, x.querySelector(".s-name").textContent.trim(), !!x.querySelector(".s-merk")])')
    check('MHD-Liste: immer nach kürzestem MHD, trotz gemerkter Sortierung nach Bezeichnung', [z[0] for z in zeilen] == IN_LISTE, zeilen)
    check('MHD-Liste: volle Bezeichnung der Warenwirtschaft, keine Merkmalzeile', [z[1] for z in zeilen] == ['Test Abgelaufen', 'Bald Original WinAB', 'Test Zwei Wochen <b>fett</b>\uffff']
          and not any(z[2] for z in zeilen), zeilen)
    check('MHD-Liste: Kopf zeigt die feste Sortierung, Spalten nicht umsortierbar, Filter bleiben', a.get_attribute('.stab th.s-mhd', 'aria-sort') == 'ascending'
          and a.locator('.stab [data-ssort]').count() == 0 and a.locator('.stab [data-sfilter]').count() == 10)
    a.screenshot(path=os.path.join(SH, 'mhd-mail-1440.png'))
    n0 = len(smtp.messages)
    gesendet = []
    a.on('request', lambda q: gesendet.append(q.post_data or '') if 'stock_mhd_senden' in q.url else None)
    knopf.click(); a.wait_for_selector('#dlg-confirm[open]')
    check('Rückfrage nennt Anzahl und Empfänger-Einstellung', '3 Artikel' in a.inner_text('#confirm-body') and 'Benachrichtigungen' in a.inner_text('#confirm-body'))
    a.click('#confirm-body [data-v="1"]')
    a.wait_for_function("document.querySelector('#toast').textContent.includes('gesendet an')")
    check('Rückmeldung mit Empfängern', 'verkauf@example.org' in a.inner_text('#toast'), a.inner_text('#toast'))
    # Die Firewall von bunny.net (Regel 932235, Unix Command Injection) blockiert jede Anfrage mit „;base64“ – also ohne data-URL senden
    check('Anfrage enthält kein „;base64“ (sonst 403 der Firewall), Bild als reine Base64-Daten', len(gesendet) == 1 and ';base64' not in gesendet[0]
          and json.loads(gesendet[0])['bild'].startswith('iVBORw0KGgo'), [g[:80] for g in gesendet])
    until(lambda: len(smtp.messages) >= n0 + 2)
    bild = teil(smtp.messages[n0]['msg'], 'image/png')[0].get_content()
    with open(os.path.join(SH, 'mhd-mail-bild.png'), 'wb') as f:
        f.write(bild)
    breite, hoehe = struct.unpack('>II', bild[16:24])
    # Ansicht der E-Mail: Bild in Originalgröße wie in der Anwendung, im schmalen Fenster verkleinert
    html = smtp.messages[n0]['html']
    w = re.search(r'<img src="cid:mhd-liste"[^>]*? width="(\d+)"', html)
    w = int(w.group(1)) if w else 0
    check('Bild aus der Oberfläche: PNG in dreifacher Auflösung, Höhe passt zu 3 Zeilen', bild[:8] == b'\x89PNG\r\n\x1a\n' and 1000 <= w <= 1400 and breite == 3 * w and 600 <= hoehe <= 1000, (w, breite, hoehe))
    check('E-Mail: feste Breite in Pixeln (Outlook), sonst höchstens Originalgröße', f'max-width:{w}px' in html and 'width:100%' in html, html[:300])
    ansicht = br.new_page(viewport={'width': 1440, 'height': 950})
    ansicht.set_content(html.replace('cid:mhd-liste', 'data:image/png;base64,' + base64.b64encode(bild).decode()))
    ansicht.wait_for_function("document.querySelector('img[alt^=MHD]').complete && document.querySelector('img[alt^=MHD]').naturalWidth > 0")
    ansicht.screenshot(path=os.path.join(SH, 'mhd-mail-ansicht-1440.png'))
    check('E-Mail bei 1440 px: Bild in Originalgröße (Schrift so groß wie in der Anwendung)', abs(ansicht.evaluate("document.querySelector('img[alt^=MHD]').getBoundingClientRect().width") - w) < 1)
    ansicht.set_viewport_size({'width': 390, 'height': 844})
    check('E-Mail bei 390 px: Bild passt in die Breite', ansicht.evaluate("document.querySelector('img[alt^=MHD]').getBoundingClientRect().right") <= 390
          and ansicht.evaluate('document.documentElement.scrollWidth') <= 390)
    ansicht.screenshot(path=os.path.join(SH, 'mhd-mail-ansicht-390.png'))
    ansicht.close()
    # Gleiche Liste unabhängig von der aktuellen Suche
    a.fill('#st-q', 'Test Später'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 1")
    n0 = len(smtp.messages)
    knopf.click(); a.wait_for_selector('#dlg-confirm[open]')
    check('andere Suche: trotzdem die MHD-Liste (3 Artikel)', '3 Artikel' in a.inner_text('#confirm-body'))
    a.click('#confirm-body [data-v="0"]')
    a.set_viewport_size({'width': 390, 'height': 844})
    a.fill('#st-q', 'MHD'); a.wait_for_function("document.querySelectorAll('.stab tr.srow').length === 3")
    a.screenshot(path=os.path.join(SH, 'mhd-mail-390.png'))
    check('390 px: kein waagerechtes Scrollen', a.evaluate('document.documentElement.scrollWidth') <= 390)
    v = br.new_page(viewport={'width': 1440, 'height': 950})
    anmelden(v, 'lea', 'Leser-Zugang-77')
    check('Leser: kein Knopf', v.locator('[data-st=mhdmail]').count() == 0)
    check('keine JavaScript-Fehler', not errs, errs)
    br.close()

smtp.close()
print(f"{sum(res)}/{len(res)} passed")
sys.exit(0 if all(res) else 1)
