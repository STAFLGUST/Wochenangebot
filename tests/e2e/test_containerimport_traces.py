"""Container-Import · EUDR: Sorgfaltserklärung (DDS) an TRACES übermitteln (Aktionen containerimport_traces_*,
app/api/module/containerimport/traces.php, Oberfläche app/module/containerimport/traces.js).
TRACES ist nachgebaut (SOAP-Dienst auf AUX_PORT, WA_TRACES_URL); der Zugang dieser Gruppe ist ein Testwert (tests/run_e2e.py) –
die Gruppe „containerimport“ läuft ohne Zugang und prüft, dass die Übermittlung dann aus ist.
Geprüft: Stand der Seite (eingerichtet, Testumgebung, Verbindungstest nur für Administratoren, Auswahl der Zolltarifnummern);
Rechte (nur mit „EUDR bearbeiten“, CSRF, kein GET; Verbindungstest nur Administratoren); nicht vor dem Abschluss, nicht nach
„nicht vernachlässigbar“, fehlende oder falsche Zolltarifnummer, fehlende Menge (beide einmal nachtragbar); WS-Security-Kopf
wie im Beispiel von TRACES mit Digest = Base64(SHA-1(Nonce + Created + Schlüssel)), Client-ID, SOAPAction; Aufbau der Erklärung
in der Reihenfolge der XSD (Erzeuger mit Land, Name und GeoJSON des Abschlusses); nie doppelt (auch nicht mit einer von Hand
eingetragenen Referenznummer; nur laufende Container mit Partienummer); Statusabfrage mit Abstand (auch nach einem
fehlgeschlagenen Versuch), „in Prüfung“ und „verfügbar“: Nummern der Testumgebung nur im Vorgang, nie in den Feldern der
Sorgfaltserklärung (eine von Hand eingetragene Nummer bleibt und bleibt änderbar); Ablehnung mit Fehlern laut XSD als
verständliche Meldung (nichts bleibt hängen); InternalSystemException und verlorene Antwort = unklarer Ausgang, gesperrt, bis
„Status abrufen“ ihn über die interne Referenz klärt – gefunden (auch verspätet angelegt; ältere Erklärung mit derselben
Referenz zählt nicht) oder erst 15 Minuten nach dem Senden frei; jeder Versuch mit eigener interner Referenz; Eintragsschritt
sichert die Kennung, auch wenn die Vormerkung inzwischen weg oder ersetzt ist; neue Erklärung nach einer Ablehnung (frühere
bleibt). Umstellen auf die Produktion (zweiter Server auf denselben Daten mit TRACES_URL der Produktion, Nachbau über
WA_TRACES_URL): Vorgänge der Testumgebung (vorgemerkt, eingereicht, verfügbar) blockieren nicht, Stand dort 409 mit klarer
Meldung, Nummern der Produktion in den Feldern (Datum = Ortstag, dann gesperrt); WA_TRACES_URL nur auf 127.0.0.1.
Verbindungstest; kein Schlüssel in Antworten, Aktivitätsprotokoll und Serverprotokoll. Oberfläche: Bereich im Reiter „Daten“
mit Umgebung, Bestätigung (Hinweis bei Nummer von Hand), gesperrtes Fenster während des Sendens, Testnummern gekennzeichnet und
nicht in den Feldern, Vorgang der anderen Umgebung ohne „Status abrufen“, nur ansehen ohne Knöpfe, 390 px dunkel.
Die Anfrage einer Übermittlung liegt nach dem Lauf in tests/.arbeit/traces-anfrage.xml (zum Prüfen gegen die XSD).
Alle Namen, Nummern und Flächen sind erfunden (GR-007)."""
import atexit
import base64
import hashlib
import http.server
import json
import os
import socket
import subprocess
import threading
import time
import uuid as uuidlib
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
import kunden_hilfe
from containerimport_hilfe import USERS, check, ende, nutzer_anlegen, stand, container_anlegen, container, seite, reiter
from umgebung import AUX_PORT, REPO, SH, SMTP_PORT2, WORK, _json, shot, storage_raw, storage_write, until

BENUTZER, SCHLUESSEL, CLIENT = 'stafl-test', 'Gut-Passwort-2026', 'eudr-test'   # wie in tests/run_e2e.py
NS = {'s': 'http://schemas.xmlsoap.org/soap/envelope/', 'wsse': 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd',
      'wsu': 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd', 'base': 'http://ec.europa.eu/sanco/tracesnt/base/v4',
      'd': 'http://ec.europa.eu/tracesnt/certificate/eudr/due-diligence-statement/v4', 'c': 'http://ec.europa.eu/tracesnt/certificate/eudr/common/v4',
      'e': 'http://ec.europa.eu/tracesnt/eudr/echo'}
DIGEST = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest'
B64 = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary'
kurz = lambda el: el.tag.split('}')[1]


# ---------- nachgebautes TRACES (Antworten wie in den Beispielen der Doku, Stand 16.12.2026) ----------
SPIEL = {'modus': 'ok', 'anfragen': [], 'antworten': [], 'warten': 0, 'vorher': None, 'anfang': False}   # modus: ok | ablehnen | anmeldung | abbruch (Antwort und Erklärung verloren); anfang: Suche nach interner Referenz trifft auch längere
DDS = {}   # Kennung → {'ref': interne Referenz, 'stand': analyse | fertig | abgelehnt | zurueck, 'zeit': angelegt (UTC)}


def jetzt_utc():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def kopf_fehler(root):
    """WS-Security und WebServiceClientId wie im Beispiel von TRACES prüfen → Fehlertext oder ''"""
    sec = root.find('s:Header/wsse:Security', NS)
    if sec is None:
        return 'ohne Security'
    ut, ts = sec.find('wsse:UsernameToken', NS), sec.find('wsu:Timestamp', NS)
    pw, nonce, erstellt = ut.find('wsse:Password', NS), ut.find('wsse:Nonce', NS), ut.find('wsu:Created', NS)
    if pw.get('Type') != DIGEST or nonce.get('EncodingType') != B64:
        return 'Typ'
    if any(z in (pw.text + nonce.text) for z in ' \r\n\t'):
        return 'Leerzeichen'
    if base64.b64encode(hashlib.sha1(base64.b64decode(nonce.text) + erstellt.text.encode() + SCHLUESSEL.encode()).digest()).decode() != pw.text:
        return 'Digest'
    jetzt = datetime.now(timezone.utc)
    c, x = (datetime.strptime(ts.find(f'wsu:{k}', NS).text, '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=timezone.utc) for k in ('Created', 'Expires'))
    if abs((jetzt - c).total_seconds()) > 300 or x <= c or erstellt.text != ts.find('wsu:Created', NS).text:
        return 'Zeit'
    if ut.find('wsse:Username', NS).text != BENUTZER or root.find('s:Header/base:WebServiceClientId', NS).text != CLIENT:
        return 'Benutzer'
    return ''


def umschlag(inhalt):
    return f'<S:Envelope xmlns:S="{NS["s"]}"><S:Body>{inhalt}</S:Body></S:Envelope>'.encode()


def fault(text, detail=''):
    return umschlag(f'<S:Fault><faultcode>S:Server</faultcode><faultstring>{text}</faultstring>{detail}</S:Fault>')


def nicht_gefunden():
    return fault('Not found', f'<detail><ns5:NotFoundException xmlns:ns5="{NS["d"]}"><ns5:message>Statement not found</ns5:message></ns5:NotFoundException></detail>')


def uebersicht(u):
    d = DDS[u]
    teile = {'analyse': '<ns3:referenceNumberInfo>Under system analysis</ns3:referenceNumberInfo><ns3:status>SUBMITTED</ns3:status>',
             'fertig': '<ns3:referenceNumber>26DE7XTVCZAQ2S</ns3:referenceNumber><ns3:referenceNumberInfo>Assigned</ns3:referenceNumberInfo><ns3:verificationNumber>SFFCB4Y3</ns3:verificationNumber><ns3:status>AVAILABLE</ns3:status>',
             'abgelehnt': '<ns3:referenceNumberInfo>Rejected</ns3:referenceNumberInfo><ns3:status>REJECTED</ns3:status><ns3:rejectionReason>Geolocation &lt;b&gt;outside&lt;/b&gt; the declared country</ns3:rejectionReason>',
             'zurueck': '<ns3:referenceNumber>26DE7XTVCZAQ2S</ns3:referenceNumber><ns3:referenceNumberInfo>Withdrawn</ns3:referenceNumberInfo><ns3:verificationNumber>SFFCB4Y3</ns3:verificationNumber><ns3:status>WITHDRAWN</ns3:status>'}[d['stand']]
    return (f'<ns5:ddsOverviewList><ns3:uuid>{u}</ns3:uuid><ns3:internalReferenceNumber>{d["ref"]}</ns3:internalReferenceNumber>{teile}'
            f'<ns3:date>{d["zeit"]}</ns3:date><ns3:updatedBy>User3 User3</ns3:updatedBy><ns3:version>1</ns3:version></ns5:ddsOverviewList>')


def liste(element, uuids):
    return umschlag(f'<ns5:{element} xmlns:ns3="{NS["c"]}" xmlns:ns5="{NS["d"]}">{"".join(uebersicht(u) for u in uuids)}</ns5:{element}>')


class Traces(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def antwort(self, status, roh, art='text/xml;charset=utf-8'):
        SPIEL['antworten'].append(roh)
        self.send_response(status); self.send_header('Content-Type', art); self.send_header('Content-Length', str(len(roh))); self.end_headers(); self.wfile.write(roh)

    def do_POST(self):
        roh = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        root = ET.fromstring(roh)
        body = root.find('s:Body', NS)[0]
        a = {'pfad': self.path, 'aktion': self.headers.get('SOAPAction'), 'typ': self.headers.get('Content-Type'), 'roh': roh.decode(), 'root': root, 'was': kurz(body),
             'kopf': kopf_fehler(root)}
        SPIEL['anfragen'].append(a)
        time.sleep(SPIEL['warten'])
        if a['kopf'] or SPIEL['modus'] == 'anmeldung':   # so antwortet TRACES bei falscher Anmeldung (Doku „Troubleshooting“)
            return self.antwort(500, fault('InternalSystemException'))
        if a['was'] == 'EudrEchoRequest':
            return self.antwort(200, umschlag(f'<echo:EudrEchoResponse xmlns:echo="{NS["e"]}"><echo:status>OK</echo:status></echo:EudrEchoResponse>'))
        if a['was'] == 'SubmitDdsRequest':
            if SPIEL['modus'] == 'ablehnen':
                return self.antwort(500, fault('BusinessRulesValidationException', f'<detail><ns5:BusinessRulesValidationException xmlns:ns5="{NS["d"]}" xmlns:ns6="http://ec.europa.eu/sanco/tracesnt/error/v01">'
                                                '<ns6:Error><ns6:ID>EUDR-COMMODITIES-PRODUCER-GEO-EMPTY</ns6:ID><ns6:Message>Geolocation is empty</ns6:Message><ns6:Field>commodities[0].producers[0]</ns6:Field></ns6:Error>'
                                                '</ns5:BusinessRulesValidationException></detail>'))
            if SPIEL['modus'] == 'abbruch':   # Antwort geht verloren, die Erklärung kommt nicht an (verspätet: der Test legt sie an)
                self.close_connection = True
                return
            u = str(uuidlib.uuid4())
            DDS[u] = {'ref': body.find('d:statement/d:internalReferenceNumber', NS).text, 'stand': 'analyse', 'zeit': jetzt_utc()}
            if SPIEL['vorher']:   # gezielter Ablauf: während TRACES antwortet, ändert sich der Container
                f, SPIEL['vorher'] = SPIEL['vorher'], None
                f()
            return self.antwort(200, umschlag(f'<ns5:SubmitDdsResponse xmlns:ns3="{NS["c"]}" xmlns:ns5="{NS["d"]}"><ns5:uuid>{u}</ns5:uuid></ns5:SubmitDdsResponse>'))
        if a['was'] == 'GetDdsRequest':
            u = body.find('d:uuidList', NS).text
            return self.antwort(200, liste('GetDdsResponse', [u])) if u in DDS else self.antwort(500, nicht_gefunden())
        if a['was'] == 'GetDdsByInternalReferenceRequest':
            ref = body.find('d:internalReference', NS).text
            treffer = [u for u, d in DDS.items() if d['ref'] == ref or (SPIEL['anfang'] and d['ref'].startswith(ref))]
            return self.antwort(200, liste('GetDdsByInternalReferenceResponse', treffer)) if treffer else self.antwort(500, nicht_gefunden())
        self.antwort(500, fault('unbekannt'))


srv = http.server.ThreadingHTTPServer(('127.0.0.1', AUX_PORT), Traces)
threading.Thread(target=srv.serve_forever, daemon=True).start()

A, I, L = nutzer_anlegen()
roh_antworten = []


def rufe(client, aktion, daten=None):
    """Aktion aufrufen; die rohe Antwort wird gemerkt (kein Schlüssel darf darin stehen)"""
    st, r, roh = client.call(aktion, daten, raw=True)
    roh_antworten.append(roh)
    return st, r


def status(s, c=None, frist=15):
    """Stand abrufen; solange TRACES-Abstand (WA_TRACES_ABSTAND) nicht vorbei ist, erneut (429 ändert nichts)"""
    bis = time.time() + frist
    while True:
        st, r = rufe(c or I, 'containerimport_traces_status', {'id': s['id']})
        if st != 429 or time.time() > bis:
            return st, r
        time.sleep(0.2)


def farmer(name, x, **mehr):
    ring = [[x, -23.0], [x + 0.01, -23.0], [x + 0.01, -23.01], [x, -23.01], [x, -23.0]]
    return {'name': name, 'land': 'PY', 'geometrie': {'type': 'Polygon', 'coordinates': [ring]}, **mehr}


def abschliessen(s, ergebnis='vernachlaessigbar'):
    st, r = I.call('containerimport_eudr_sendung_abschluss', {'id': s['id'], 'rev': s['rev'], 'ergebnis': ergebnis, 'begruendung': 'Für den Test geprüft, Risiko vernachlässigbar.'})
    assert st == 200, (st, r)
    return container(r, s['partie'])


def neu(partie, **mehr):
    return container_anlegen(I, partie, betriebe=FARMER, ware='Rindfleisch, gekühlt, ohne Knochen', **mehr)


def aendern(cid, fn):
    """Gespeicherten Container direkt ändern (Zeitablauf, Zustände, die keine Aktion herstellt)"""
    doc = _json(storage_raw('containerimport-eudr-sendungen'))
    fn(next(x for x in doc['liste'] if x['id'] == cid))
    storage_write('containerimport-eudr-sendungen', doc)


def vor_minuten(cid, minuten=16):
    """Die Vormerkung eines Containers so stellen, als sei vor so vielen Minuten gesendet worden"""
    aendern(cid, lambda x: x['traces']['sendet'].update(t=(datetime.now(timezone.utc) - timedelta(minutes=minuten)).strftime('%Y-%m-%dT%H:%M:%SZ')))


def vorgang(r, partie):
    """Vorgang bei TRACES eines Containers aus einer Antwort ({} = keiner; sonst nur frühere Vorgänge oder Zahl der Versuche)"""
    t = container(r, partie).get('traces') or {}
    return t if t.get('uuid') or t.get('sendet') else {}


def ortstag(t):
    """Kalendertag in deutscher Zeit zu einem Zeitstempel des Servers (UTC) – wie ortstag() in app/api/lib/kern.php"""
    return datetime.fromisoformat(t.replace('Z', '+00:00')).astimezone().date().isoformat()


# ---------- Stand der Seite ----------
r = stand(I)
check('Stand: eingerichtet, Testumgebung, kein Verbindungstest für Bearbeiter; Auswahl der Rinder-Positionen nach Anhang I',
      r['traces']['eingerichtet'] is True and r['traces']['umgebung'] == 'test' and r['traces']['echo'] is False
      and ['020130', '… ohne Knochen'] in r['traces']['hs'] and [x[0] for x in r['traces']['hs']][:2] == ['0201', '020110'], r['traces'])
check('Verbindungstest nur für Administratoren angeboten', stand(A)['traces']['echo'] is True and stand(L)['traces']['echo'] is False)

st, r = I.call('containerimport_eudr_betriebe_save', {'sendung': '', 'betriebe': [farmer('Estancia Prueba', -57.5, erzeuger='Juan Ejemplo', kennung='PY-1'), farmer('Campo Ensayo', -57.4)]})
assert st == 200, (st, r)
FARMER = [b['id'] for b in r['betriebe']]
UMRISSE = {b['name']: b['geometrie'] for b in r['betriebe']}
t1 = neu('TR-1', hs='0201 30', mengeKg='21.000,5')

# ---------- Rechte und Voraussetzungen ----------
check('nur ansehen: 403 (übermitteln, Stand, Verbindungstest)', [L.call(x, {'id': t1['id']})[0] for x in ('containerimport_traces_einreichen', 'containerimport_traces_status', 'containerimport_traces_echo')] == [403] * 3)
csrf = I.csrf; I.csrf = ''
check('ohne CSRF: 403', I.call('containerimport_traces_einreichen', {'id': t1['id']})[0] == 403)
I.csrf = csrf
check('per GET: 405', I.call('containerimport_traces_einreichen')[0] == 405 and I.call('containerimport_traces_status')[0] == 405)
check('Verbindungstest: Bearbeiter ohne Administratorrolle 403', I.call('containerimport_traces_echo', {})[0] == 403)
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t1['id']})
check('vor dem Abschluss der Bewertung: 409', st == 409 and 'vernachlässigbar' in r.get('error', ''), (st, r))
check('unbekannter Container 404, Stand ohne Übermittlung 409', I.call('containerimport_traces_einreichen', {'id': 'gibt-es-nicht'})[0] == 404 and I.call('containerimport_traces_status', {'id': t1['id']})[0] == 409)
t3 = abschliessen(neu('TR-3', hs='0201', mengeKg=100), 'nicht_vernachlaessigbar')
check('Bewertung „nicht vernachlässigbar“: 409', I.call('containerimport_traces_einreichen', {'id': t3['id']})[0] == 409)
t2 = abschliessen(neu('TR-2', mengeKg=100))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t2['id']})
check('ohne Zolltarifnummer: 422 mit Hinweis', st == 422 and 'fehlt die Zolltarifnummer' in r.get('error', ''), (st, r))
st, r = I.call('containerimport_eudr_sendung_save', {**t2, 'hs': '0203 19'})
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t2['id']})
check('Zolltarifnummer nach dem Abschluss nachgetragen; Schweinefleisch (0203) ist kein Rind nach Anhang I: 422', st == 422 and 'Anhang I' in r.get('error', ''), (st, r))
st, r = I.call('containerimport_eudr_sendung_save', {**container(stand(I), 'TR-2'), 'hs': '0201 30', 'mengeKg': '7'})
check('nachgetragen wird nur einmal (Nummer und Menge bleiben)', container(r, 'TR-2')['hs'] == '0203 19' and container(r, 'TR-2')['mengeKg'] == 100, container(r, 'TR-2'))
t5 = abschliessen(neu('TR-5', hs='0201 30'))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t5['id']})
check('ohne Menge: 422 mit Hinweis', st == 422 and 'Nettomasse' in r.get('error', ''), (st, r))
st, r = I.call('containerimport_eudr_sendung_save', {**t5, 'mengeKg': '500'})
check('Menge nach dem Abschluss einmal nachgetragen', container(r, 'TR-5')['mengeKg'] == 500, container(r, 'TR-5').get('mengeKg'))
t7 = abschliessen(neu('TR-7', hs='0201 30', mengeKg=700, dds={'referenz': '26DE0000000007', 'datum': ''}))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t7['id']})
check('Referenznummer schon von Hand eingetragen (ohne Übermittlung): 409 mit Erklärung – sonst läge die Erklärung doppelt bei TRACES',
      st == 409 and '26DE0000000007' in r.get('error', '') and 'von Hand' in r.get('error', '') and not vorgang(stand(I), 'TR-7'), (st, r))
aendern(t2['id'], lambda x: x.update(aktiv=False))
code_aus = I.call('containerimport_traces_einreichen', {'id': t2['id']})
aendern(t2['id'], lambda x: x.update(aktiv=True, partie=''))
code_leer = I.call('containerimport_traces_einreichen', {'id': t2['id']})
aendern(t2['id'], lambda x: x.update(partie='TR-2'))
check('Nur laufende Container mit Partienummer (interne Referenz): archiviert bzw. ohne Partie 409', [code_aus[0], code_leer[0]] == [409, 409]
      and 'Partienummer' in code_aus[1].get('error', '') and 'Partienummer' in code_leer[1].get('error', ''), (code_aus, code_leer))
check('bis hierher ging nichts an TRACES', SPIEL['anfragen'] == [], [a['was'] for a in SPIEL['anfragen']])

# ---------- Übermitteln ----------
t1 = abschliessen(container(stand(I), 'TR-1'))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t1['id']})
s = container(r, 'TR-1')
t = s.get('traces', {})
check('Übermittelt: 200, Kennung, Bearbeiter, Testumgebung, interne Referenz = Partienummer, gesendete Angaben festgehalten',
      st == 200 and r.get('hinweis') == '' and t['uuid'] in DDS and t['status'] == '' and t['eingereicht']['von'] == 'Ina Import' and t['umgebung'] == 'test'
      and t['interneReferenz'] == 'TR-1' and t['versuch'] == 1 and 'sendet' not in t
      and t['gesendet'] == {'hs': '020130', 'kg': 21000.5, 'ware': 'Rindfleisch, gekühlt, ohne Knochen', 'erzeuger': 2, 'ausgelassen': [], 'vertraulich': True,
                            'schnappschuss': s['abschluss']['schnappschuss']['id']} and s['dds']['referenz'] == '', (st, r.get('error'), t))
a = SPIEL['anfragen'][-1]
with open(os.path.join(WORK, 'traces-anfrage.xml'), 'w', encoding='utf-8') as fh:
    fh.write(a['roh'])
check('SOAP 1.1 an den Dienst V4: Pfad, Content-Type, SOAPAction laut WSDL', a['pfad'] == '/tracesnt/ws/EUDRDueDiligenceStatementServiceV4' and a['typ'].startswith('text/xml')
      and a['aktion'] == '"http://ec.europa.eu/tracesnt/certificate/eudr/due-diligence-statement/v4/submitDds"', (a['pfad'], a['typ'], a['aktion']))
check('WS-Security wie im Beispiel: Zeitstempel, UsernameToken, Digest = Base64(SHA-1(Nonce + Created + Schlüssel)), Client-ID; der Schlüssel selbst geht nicht mit',
      a['kopf'] == '' and SCHLUESSEL not in a['roh'] and a['root'].find('s:Header/wsse:Security/wsse:UsernameToken', NS).get(f'{{{NS["wsu"]}}}Id') == 'UT-1', a['kopf'])
st_ = a['root'].find('s:Body/d:SubmitDdsRequest', NS)
erkl = st_.find('d:statement', NS)
ware = erkl.find('d:commodities', NS)
check('Aufbau wie in der XSD: Rolle OPERATOR, Erklärung mit interner Referenz, IMPORT, Ware, Geolokalisierung vertraulich',
      [kurz(e) for e in st_] == ['operatorRole', 'statement'] and st_.find('d:operatorRole', NS).text == 'OPERATOR'
      and [kurz(e) for e in erkl] == ['internalReferenceNumber', 'activityType', 'commodities', 'geoLocationConfidential']
      and erkl.find('d:internalReferenceNumber', NS).text == 'TR-1' and erkl.find('d:activityType', NS).text == 'IMPORT' and erkl.find('d:geoLocationConfidential', NS).text == 'true',
      [kurz(e) for e in erkl])
check('Ware: Position, Bezeichnung, Nettomasse in kg, Zolltarifnummer, je Farmer ein Erzeuger',
      [kurz(e) for e in ware] == ['position', 'descriptors', 'hsHeading', 'producers', 'producers'] and ware.find('d:descriptors/c:descriptionOfGoods', NS).text == 'Rindfleisch, gekühlt, ohne Knochen'
      and [kurz(e) for e in ware.find('d:descriptors/c:goodsMeasure', NS)] == ['netWeight'] and ware.find('d:descriptors/c:goodsMeasure/c:netWeight', NS).text == '21000.5'
      and ware.find('d:hsHeading', NS).text == '020130', [kurz(e) for e in ware])
erz = ware.findall('d:producers', NS)
geo = [json.loads(base64.b64decode(p.find('d:geometryGeojson', NS).text)) for p in erz]
check('Erzeuger: Position, Land, Name (Erzeuger, sonst Farmer), GeoJSON (base64) mit den Eigenschaften wie im Export für TRACES und dem Umriss des Abschlusses',
      [[kurz(e) for e in p] for p in erz] == [['position', 'country', 'name', 'geometryGeojson']] * 2 and [p.find('d:name', NS).text for p in erz] == ['Juan Ejemplo', 'Campo Ensayo']
      and [p.find('d:country', NS).text for p in erz] == ['PY', 'PY'] and geo[0]['type'] == 'FeatureCollection' and len(geo[0]['features']) == 1
      and geo[0]['features'][0]['properties']['ProducerName'] == 'Juan Ejemplo' and geo[0]['features'][0]['properties']['ProductionPlace'] == 'Estancia Prueba (PY-1)'
      and geo[0]['features'][0]['geometry'] == UMRISSE['Estancia Prueba'] and geo[1]['features'][0]['geometry'] == UMRISSE['Campo Ensayo'], geo[0])
anfragen = len(SPIEL['anfragen'])
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t1['id']})
check('Nie doppelt: zweites Übermitteln 409, nichts geht hinaus', st == 409 and 'bereits' in r.get('error', '') and len(SPIEL['anfragen']) == anfragen, (st, r))

# ---------- Stand abrufen ----------
st, r = rufe(I, 'containerimport_traces_status', {'id': t1['id']})
check('Stand gleich danach: 429 mit Bitte um Geduld (Abstand), nichts geht hinaus', st == 429 and 'frühestens' in r.get('error', '') and len(SPIEL['anfragen']) == anfragen, (st, r))
st, r = status(t1)
t = container(r, 'TR-1')['traces']
a = SPIEL['anfragen'][-1]
check('In Prüfung: getDds mit der Kennung, Stand eingereicht, Hinweis von TRACES, noch keine Nummern',
      st == 200 and a['was'] == 'GetDdsRequest' and a['root'].find('s:Body/d:GetDdsRequest/d:uuidList', NS).text == t['uuid'] and a['kopf'] == ''
      and a['aktion'].endswith('/getDds"') and t['status'] == 'SUBMITTED' and t['info'] == 'Under system analysis' and t['referenz'] == '' and t['abgefragt'], (st, r.get('error'), t))
# Testphase: die Importabteilung trägt die Nummer ihrer von Hand abgegebenen Erklärung ein
st, r = I.call('containerimport_eudr_sendung_save', {**container(r, 'TR-1'), 'dds': {'referenz': '26DE0000000001', 'datum': ''}, 'ddsVerifikation': 'HANDNR01'})
assert st == 200, (st, r)
DDS[t['uuid']]['stand'] = 'fertig'
st, r = status(t1)
s = container(r, 'TR-1')
t = s['traces']
check('Testumgebung verfügbar: Nummern nur im Vorgang, nie in den Feldern der Sorgfaltserklärung – die von Hand eingetragene Nummer bleibt',
      st == 200 and t['status'] == 'AVAILABLE' and t['referenz'] == '26DE7XTVCZAQ2S' and t['verifikation'] == 'SFFCB4Y3'
      and s['dds'] == {'referenz': '26DE0000000001', 'datum': ''} and s['ddsVerifikation'] == 'HANDNR01', (st, r.get('error'), s.get('dds'), s.get('ddsVerifikation')))
st, r = I.call('containerimport_eudr_sendung_save', {**s, 'dds': {'referenz': '26DE0000000011', 'datum': ''}, 'ddsVerifikation': 'HANDNR11', 'notiz': 'nach TRACES'})
check('Nummern aus der Testumgebung sperren nichts: von Hand weiter änderbar; Speichern behält die Übermittlung', st == 200 and container(r, 'TR-1')['dds']['referenz'] == '26DE0000000011'
      and container(r, 'TR-1')['ddsVerifikation'] == 'HANDNR11' and container(r, 'TR-1')['traces'] == t and container(r, 'TR-1')['notiz'] == 'nach TRACES', (st, container(r, 'TR-1').get('dds')))
st, r = I.call('containerimport_eudr_sendung_save', {**t3, 'dds': {'referenz': '26DE0000000001', 'datum': ''}, 'ddsVerifikation': 'ABCDEFGH'})
ohne = {k: v for k, v in container(r, 'TR-3').items() if k != 'ddsVerifikation'}
st, r = I.call('containerimport_eudr_sendung_save', {**ohne, 'notiz': 'ältere Seite'})
check('Ohne TRACES: Verifikationsnummer von Hand (neben „dds“); ohne das Feld (ältere Seite) bleibt sie', st == 200 and container(r, 'TR-3')['ddsVerifikation'] == 'ABCDEFGH'
      and container(r, 'TR-3')['dds'] == {'referenz': '26DE0000000001', 'datum': ''}, container(r, 'TR-3'))

# ---------- Fehler von TRACES, unklarer Ausgang ----------
t4 = abschliessen(neu('TR-4', hs='0202 30', mengeKg=1000))
SPIEL['modus'] = 'ablehnen'
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
check('TRACES lehnt mit Fehlern laut XSD ab: 502 mit verständlicher Meldung, am Container bleibt kein Vorgang hängen',
      st == 502 and 'TRACES lehnt ab: Geolocation is empty (Feld commodities[0].producers[0]) [EUDR-COMMODITIES-PRODUCER-GEO-EMPTY]' in r.get('error', '') and not vorgang(stand(I), 'TR-4'), (st, r))
SPIEL['modus'] = 'anmeldung'
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
t = vorgang(r, 'TR-4')
check('InternalSystemException (Fault ohne Fehler laut XSD, HTTP 500) gilt als unklar, nicht als Ablehnung: 200 mit Hinweis, Container gesperrt, neue interne Referenz je Versuch',
      st == 200 and 'InternalSystemException' in r.get('hinweis', '') and 'offen' in r.get('hinweis', '') and t.get('sendet') and t.get('unklar') and t['interneReferenz'] == 'TR-4/2', (st, r.get('error'), t))
anfragen = len(SPIEL['anfragen'])
st, r = status(t4)
check('Stand abrufen, solange die Anmeldung abgelehnt wird: 502 mit Hinweis, Container bleibt gesperrt', st == 502 and 'Anmeldung' in r.get('error', '') and vorgang(stand(I), 'TR-4').get('sendet'), (st, r))
st, r = rufe(I, 'containerimport_traces_status', {'id': t4['id']})
check('Der Abstand zählt auch den fehlgeschlagenen Versuch: gleich danach 429, nichts geht hinaus', st == 429 and len(SPIEL['anfragen']) == anfragen + 1, (st, r, len(SPIEL['anfragen']) - anfragen))
SPIEL['modus'] = 'ok'
check('Ausgang unklar: erneut übermitteln 409', I.call('containerimport_traces_einreichen', {'id': t4['id']})[0] == 409)
st, r = status(t4)
a = SPIEL['anfragen'][-1]
check('Klärung über die interne Referenz: TRACES kennt sie nicht, aber noch keine 15 Minuten seit dem Senden → 409 „noch nicht“, Container bleibt gesperrt',
      st == 409 and 'noch nicht' in r.get('error', '') and '15 Minuten' in r.get('error', '') and a['was'] == 'GetDdsByInternalReferenceRequest'
      and a['root'].find('s:Body/d:GetDdsByInternalReferenceRequest/d:internalReference', NS).text == 'TR-4/2' and vorgang(stand(I), 'TR-4').get('sendet'), (st, r))
vor_minuten(t4['id'])
st, r = status(t4)
check('… 15 Minuten nach dem Senden immer noch unbekannt → wieder frei (die Zahl der Versuche bleibt)',
      st == 200 and r.get('frei') is True and not vorgang(r, 'TR-4') and container(r, 'TR-4')['traces'] == {'versuch': 2}, (st, r.get('error'), container(r, 'TR-4').get('traces')))
alt_u = str(uuidlib.uuid4())
DDS[alt_u] = {'ref': 'TR-4/3', 'stand': 'fertig', 'zeit': '2026-01-05T08:00:00.000Z'}   # von Hand in TRACES angelegt, lange vor dem Senden
SPIEL['modus'] = 'abbruch'
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
t = vorgang(r, 'TR-4')
check('Antwort geht verloren: 200 mit Hinweis „offen“, Container gesperrt; nach einem Versuch ohne Kennung wieder eine neue interne Referenz',
      st == 200 and 'offen' in r.get('hinweis', '') and t.get('sendet') and t.get('unklar') and not t.get('uuid') and t['interneReferenz'] == 'TR-4/3', (st, r.get('error'), t))
SPIEL['modus'] = 'ok'
st, r = status(t4)
check('Eine ältere Erklärung mit derselben internen Referenz (vor dem Senden angelegt) zählt nicht: 409 „noch nicht“', st == 409 and 'noch nicht' in r.get('error', '')
      and vorgang(stand(I), 'TR-4').get('sendet'), (st, r))
spaet = str(uuidlib.uuid4())
DDS[spaet] = {'ref': 'TR-4/3', 'stand': 'analyse', 'zeit': jetzt_utc()}   # TRACES legt die Erklärung verspätet an
st, r = status(t4)
t = vorgang(r, 'TR-4')
check('Verspätet angelegt: der nächste Abruf findet sie über die interne Referenz und trägt Kennung und Stand ein',
      st == 200 and r.get('frei') is False and t['uuid'] == spaet and t['status'] == 'SUBMITTED' and t['eingereicht']['von'] == 'Ina Import'
      and 'sendet' not in t and 'unklar' not in t, (st, r.get('error'), t))
DDS[spaet]['stand'] = 'abgelehnt'
st, r = status(t4)
t = container(r, 'TR-4')['traces']
check('Abgelehnt: Stand und Grund von TRACES (als Text), keine Nummern', st == 200 and t['status'] == 'REJECTED' and t['ablehnung'] == 'Geolocation <b>outside</b> the declared country' and t['referenz'] == '', t)
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
t2_ = container(r, 'TR-4')['traces']
check('Nach der Ablehnung: neue Erklärung mit eigener interner Referenz, die abgelehnte bleibt unter „frueher“',
      st == 200 and t2_['uuid'] != t['uuid'] and t2_['interneReferenz'] == 'TR-4/4' and [f['status'] for f in t2_['frueher']] == ['REJECTED'] and t2_['frueher'][0]['uuid'] == spaet, (st, r.get('error'), t2_))

# ---------- Eintragsschritt: die Vormerkung ist nicht mehr die eigene ----------
t8 = abschliessen(neu('TR-8', hs='0201 30', mengeKg=800))
SPIEL['vorher'] = lambda: aendern(t8['id'], lambda x: x.pop('traces', None))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t8['id']})
t = vorgang(r, 'TR-8')
check('Vormerkung während des Sendens verschwunden: die Kennung wird trotzdem gesichert (Vorgang mit Umgebung, interner Referenz und Gesendetem)',
      st == 200 and t.get('uuid') in DDS and DDS[t['uuid']]['ref'] == 'TR-8' and t['umgebung'] == 'test' and t['interneReferenz'] == 'TR-8' and t['gesendet']['hs'] == '020130'
      and 'sendet' not in t and not t.get('frueher'), (st, r.get('error'), t))
anderer = {'umgebung': 'produktion', 'uuid': str(uuidlib.uuid4()), 'status': 'SUBMITTED', 'interneReferenz': 'TR-5', 'eingereicht': {'t': '2026-12-16T08:00:00Z', 'von': 'Ina Import'}}
SPIEL['vorher'] = lambda: aendern(t5['id'], lambda x: x.update(traces=dict(anderer)))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t5['id']})
t = vorgang(r, 'TR-5')
check('Vormerkung während des Sendens durch einen anderen Vorgang ersetzt: eigene Kennung als neuer Vorgang, der andere unter „frueher“',
      st == 200 and t['uuid'] in DDS and DDS[t['uuid']]['ref'] == 'TR-5' and t['umgebung'] == 'test' and t['interneReferenz'] == 'TR-5' and t['frueher'] == [anderer]
      and t['versuch'] >= 2, (st, r.get('error'), t))
DDS[vorgang(stand(I), 'TR-8')['uuid']]['stand'] = 'fertig'
st, r = status(t8)
s = container(r, 'TR-8')
check('Testumgebung verfügbar ohne Nummer von Hand: Felder der Sorgfaltserklärung bleiben leer', st == 200 and s['traces']['status'] == 'AVAILABLE' and s['traces']['referenz'] == '26DE7XTVCZAQ2S'
      and s['dds'] == {'referenz': '', 'datum': ''} and s.get('ddsVerifikation', '') == '', (st, r.get('error'), s.get('dds')))
t9 = abschliessen(neu('TR-9', hs='0201 30', mengeKg=900))
SPIEL['modus'] = 'abbruch'
rufe(I, 'containerimport_traces_einreichen', {'id': t9['id']})
SPIEL['modus'] = 'ok'

# ---------- Verbindungstest ----------
st, r = rufe(A, 'containerimport_traces_echo', {})
a = SPIEL['anfragen'][-1]
check('Verbindungstest (Administrator): Echo-Dienst mit WS-Security, Antwort OK', st == 200 and r.get('status') == 'OK' and a['pfad'] == '/tracesnt/ws/EudrEchoService'
      and a['aktion'] == '"http://ec.europa.eu/tracesnt/eudr/echo"' and a['kopf'] == '' and a['root'].find('s:Body/e:EudrEchoRequest/e:query', NS).text, (st, r, a['pfad']))
SPIEL['modus'] = 'anmeldung'
st, r = rufe(A, 'containerimport_traces_echo', {})
check('Verbindungstest mit abgelehnter Anmeldung: 502 mit Hinweis auf die Zugangsdaten', st == 502 and 'Anmeldung' in r.get('error', ''), (st, r))
SPIEL['modus'] = 'ok'

protokoll = json.dumps(A.call('log')[1], ensure_ascii=False)
check('Protokoll: Übermittlung, Ergebnis, Stand und Verbindungstest vermerkt', 'Sorgfaltserklärung des Containers „TR-1“ an TRACES (Testumgebung) gesendet (2 Erzeuger)' in protokoll
      and 'eingereicht (Kennung ' in protokoll and 'Referenznummer 26DE7XTVCZAQ2S' in protokoll and ': abgelehnt' in protokoll and 'Verbindung zu TRACES (Testumgebung) getestet: OK' in protokoll
      and 'Ausgang unklar (interne Referenz TR-4/2)' in protokoll and 'abgerufen: noch nicht gefunden' in protokoll and 'nicht eingegangen, Container wieder frei' in protokoll, protokoll[:300])

# ---------- WA_TRACES_URL nur auf diesem Rechner ----------
def zugang(**env):
    """ci_traces_zugang() mit diesen Umgebungsvariablen (PHP auf der Kommandozeile, Testzugang)"""
    code = 'define("WA_API", 1); require $argv[1]; echo json_encode(ci_traces_zugang());'
    p_ = subprocess.run(['php', '-r', code, '--', os.path.join(REPO, 'app/api/module/containerimport/traces.php')], capture_output=True, text=True, timeout=30,
                        env={'PATH': os.environ['PATH'], 'TRACES_API_BENUTZER': BENUTZER, 'TRACES_API_SCHLUESSEL': SCHLUESSEL, 'TRACES_CLIENT_ID': CLIENT, **env})
    return json.loads(p_.stdout or 'false')


z = [zugang(WA_TRACES_URL=u) for u in ('http://example.org/tracesnt/', 'http://127.0.0.1:9@example.org/', 'https://127.0.0.1:9/', 'http://127.0.0.1:9/tracesnt/')]
check('WA_TRACES_URL (nur Tests) nur für http://127.0.0.1 – sonst aus; ohne sie die Testumgebung von TRACES', z[:3] == [None] * 3 and z[3]['basis'] == 'http://127.0.0.1:9/tracesnt/'
      and zugang()['basis'] == 'https://acceptance.eudr.webcloud.ec.europa.eu/tracesnt/' and zugang()['umgebung'] == 'test' and zugang(TRACES_URL='https://example.org/') is None, z)

# ---------- Datum von TRACES: mit und ohne Zeitzone ----------
def nach_senden(paare):
    """ci_traces_nach_senden(datum, sendet) je Paar (PHP auf der Kommandozeile, deutsche Zeit wie der Server)"""
    code = 'define("WA_API", 1); date_default_timezone_set("Europe/Berlin"); require $argv[1]; echo json_encode(array_map(fn($p) => ci_traces_nach_senden($p[0], $p[1]), json_decode($argv[2], true)));'
    p_ = subprocess.run(['php', '-r', code, '--', os.path.join(REPO, 'app/api/module/containerimport/traces.php'), json.dumps(paare)], capture_output=True, text=True, timeout=30, env={'PATH': os.environ['PATH']})
    return json.loads(p_.stdout or 'null')


g = '2026-12-16T10:00:00Z'
check('Datum von TRACES: mit Zeitzone 5 Minuten Spielraum; ohne Zeitzone (UTC ohne „Z“ möglich) wird die eigene Erklärung nicht übersehen; nur Tag; Tage davor zählen nicht',
      nach_senden([['2026-12-16T10:00:01.123Z', g], ['2026-12-16T09:50:00Z', g], ['2026-12-16T10:00:01.123', g], ['2026-12-16T10:00:01+01:00', g],
                   ['2026-12-16', g], ['2026-12-15T10:00:00', g], ['2026-12-15', g]]) == [True, False, True, False, True, False, False])

# ---------- Suche über die interne Referenz trifft nur genau diese ----------
tp = abschliessen(neu('TR-P', hs='0201 30', mengeKg=100))
SPIEL['modus'] = 'abbruch'
rufe(I, 'containerimport_traces_einreichen', {'id': tp['id']})
SPIEL['modus'] = 'ok'
fremd_u = str(uuidlib.uuid4())
DDS[fremd_u] = {'ref': 'TR-P0', 'stand': 'fertig', 'zeit': jetzt_utc()}   # Erklärung einer anderen Partie, nach dem Senden angelegt
SPIEL['anfang'] = True
vor_minuten(tp['id'])
st, r = status(tp)
check('Findet die Suche eine Erklärung mit längerer interner Referenz (anderer Partie): nicht übernommen, Container nach der Klärfrist frei',
      st == 200 and r.get('frei') is True and not vorgang(r, 'TR-P') and fremd_u not in json.dumps(container(r, 'TR-P')), (st, r.get('error'), container(r, 'TR-P').get('traces')))
SPIEL['anfang'] = False

# ---------- Umstellen auf die Produktion: zweiter Server auf denselben Daten ----------
# TRACES_URL der Produktion, gesendet wird aber nur an den Nachbau (WA_TRACES_URL ausdrücklich gesetzt, nie geerbt). Port: in dieser Gruppe ohne Mail frei.
PROD = 'https://eudr.webcloud.ec.europa.eu/tracesnt/'
umgebung2 = {**{k: v for k, v in os.environ.items() if not k.startswith('MAIL_') and k not in ('WA_URL', 'DOMAIN')}, 'TRACES_API_BENUTZER': BENUTZER, 'TRACES_API_SCHLUESSEL': SCHLUESSEL,
             'TRACES_CLIENT_ID': CLIENT, 'TRACES_URL': PROD, 'WA_TRACES_URL': f'http://127.0.0.1:{AUX_PORT}/tracesnt/', 'WA_TRACES_ABSTAND': '2'}
srv2 = subprocess.Popen(['php', '-d', 'session.save_path=' + os.environ['WA_SESSION_DIR'], '-S', f'127.0.0.1:{SMTP_PORT2}'], cwd=os.path.dirname(os.environ['UDATA']), env=umgebung2,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
atexit.register(srv2.terminate)


def offen(port):
    with socket.socket() as so:
        return so.connect_ex(('127.0.0.1', port)) == 0


until(lambda: offen(SMTP_PORT2), 10)


class Produktion(kunden_hilfe.Client):
    """Client gegen den zweiten Server (eingestellt auf die Produktion von TRACES)"""
    def call(self, action, data=None, raw=False):
        api, kunden_hilfe.API = kunden_hilfe.API, f'http://127.0.0.1:{SMTP_PORT2}/api/?action='
        try:
            return super().call(action, data, raw)
        finally:
            kunden_hilfe.API = api


P = Produktion('198.51.100.30')
check('Zweiter Server: Anmeldung, eingestellt auf die Produktion (ohne Verbindungstest)', P.call('login', {'username': 'ina', 'password': USERS['ina'][2]})[0] == 200
      and stand(P)['traces']['umgebung'] == 'produktion' and stand(P)['traces']['echo'] is False, stand(P).get('traces', {}).get('umgebung'))
anfragen = len(SPIEL['anfragen'])
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': t1['id']})
check('Produktion: Referenznummer von Hand (neben einem Vorgang der Testumgebung) → 409, nichts geht hinaus', st == 409 and 'von Hand' in r.get('error', '') and len(SPIEL['anfragen']) == anfragen, (st, r))
st, r = rufe(P, 'containerimport_traces_status', {'id': t1['id']})
check('Produktion: Stand eines Vorgangs der Testumgebung → 409 mit klarer Meldung statt Sackgasse', st == 409 and 'Testumgebung von TRACES' in r.get('error', '')
      and 'nicht mehr abrufen' in r.get('error', '') and 'in der Produktion übermitteln' in r.get('error', '') and len(SPIEL['anfragen']) == anfragen, (st, r))
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': t9['id']})
t = vorgang(r, 'TR-9')
check('Produktion: offene Vormerkung der Testumgebung blockiert nicht – Erklärung in der Produktion, die Vormerkung unter „frueher“',
      st == 200 and t['umgebung'] == 'produktion' and t['uuid'] in DDS and t['interneReferenz'] == 'TR-9/2' and [(f['umgebung'], bool(f.get('sendet'))) for f in t['frueher']] == [('test', True)], (st, r.get('error'), t))
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': t8['id']})
t = vorgang(r, 'TR-8')
check('Produktion: verfügbare Erklärung der Testumgebung blockiert nicht', st == 200 and t['umgebung'] == 'produktion' and t['interneReferenz'] == 'TR-8/2'
      and [(f['umgebung'], f['status']) for f in t['frueher']] == [('test', 'AVAILABLE')], (st, r.get('error'), t))
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': t5['id']})
t = vorgang(r, 'TR-5')
check('Produktion: eingereichte Erklärung der Testumgebung blockiert nicht', st == 200 and t['umgebung'] == 'produktion' and t['interneReferenz'] == 'TR-5/3'
      and [f['umgebung'] for f in t['frueher']] == ['produktion', 'test'], (st, r.get('error'), t))
check('Produktion: gleich noch einmal → 409 (nie doppelt)', rufe(P, 'containerimport_traces_einreichen', {'id': t5['id']})[0] == 409)
DDS[t['uuid']]['stand'] = 'fertig'
st, r = status(t5, P)
s = container(r, 'TR-5')
t = s['traces']
check('Produktion verfügbar: Referenz- und Verifikationsnummer in den Feldern der Sorgfaltserklärung (Datum = Tag der Übermittlung in deutscher Zeit)',
      st == 200 and t['status'] == 'AVAILABLE' and s['dds'] == {'referenz': '26DE7XTVCZAQ2S', 'datum': ortstag(t['eingereicht']['t'])} and s['ddsVerifikation'] == 'SFFCB4Y3', (st, r.get('error'), s.get('dds')))
st, r = P.call('containerimport_eudr_sendung_save', {**s, 'dds': {'referenz': 'VON-HAND', 'datum': ''}, 'ddsVerifikation': 'XXXXX', 'notiz': 'nach TRACES'})
check('Von TRACES in der Produktion vergebene Nummern lassen sich von Hand nicht überschreiben; Speichern behält die Übermittlung', st == 200 and container(r, 'TR-5')['dds'] == s['dds']
      and container(r, 'TR-5')['ddsVerifikation'] == 'SFFCB4Y3' and container(r, 'TR-5')['traces'] == t and container(r, 'TR-5')['notiz'] == 'nach TRACES', (st, container(r, 'TR-5').get('dds')))
st, r = rufe(I, 'containerimport_traces_status', {'id': t5['id']})
check('Zurück auf dem Server der Testumgebung: Stand eines Vorgangs der Produktion → 409 mit klarer Meldung', st == 409 and 'Produktion von TRACES' in r.get('error', ''), (st, r))
anfragen = len(SPIEL['anfragen'])
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t5['id']})
check('Nie doppelt über Umstellen: auf dem Server der Testumgebung blockiert die Erklärung der Produktion jede neue Übermittlung (409), nichts geht hinaus',
      st == 409 and 'in der Produktion eingereicht' in r.get('error', '') and 'auf die Produktion stellen' in r.get('error', '') and len(SPIEL['anfragen']) == anfragen
      and vorgang(stand(I), 'TR-5')['umgebung'] == 'produktion', (st, r))
tu = abschliessen(neu('TR-U', hs='0201 30', mengeKg=100))
SPIEL['modus'] = 'abbruch'
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': tu['id']})
SPIEL['modus'] = 'ok'
st2, r2 = rufe(I, 'containerimport_traces_einreichen', {'id': tu['id']})
check('Unklare Übermittlung in der Produktion: auch auf dem Server der Testumgebung gesperrt (409), sie bleibt der aktuelle Vorgang',
      st == 200 and st2 == 409 and 'noch unklar' in r2.get('error', '') and vorgang(stand(I), 'TR-U').get('sendet') and vorgang(stand(I), 'TR-U')['umgebung'] == 'produktion', (st, st2, r2))

# ---------- Oberfläche ----------
t6 = abschliessen(neu('TR-6', hs='0201 30', mengeKg=18000))
with sync_playwright() as pw:
    br = pw.chromium.launch()
    errs, fremd = [], []
    p = seite(br, 'ina', errs, fremd)
    p.click(f'[data-sendung="{t6["id"]}"]'); p.wait_for_selector('#dlg-sendung[open]'); reiter(p, 'daten')
    text = p.inner_text('#sendung-traces')
    check('Bereich im Reiter „Daten“: Umgebung sichtbar, Knopf mit Umgebung, kein Verbindungstest für Bearbeiter',
          'Testumgebung' in text and p.inner_text('#traces-frage') == 'An TRACES übermitteln (Testumgebung)' and p.locator('#traces-echo').count() == 0, text)
    check('Zolltarifnummer mit Auswahl der Rinder-Positionen', p.get_attribute('#sendung-inhalt [name=hs]', 'list') == 'ci-hs' and p.locator('#ci-hs option[value="020130"]').count() == 1)
    p.click('#traces-frage')
    check('Bestätigung nennt, was hinausgeht', p.is_visible('#traces-bestaetigen') and '18000 kg' in p.inner_text('#traces-bestaetigen') and '2 Farmer' in p.inner_text('#traces-bestaetigen'), p.inner_text('#traces-bestaetigen'))
    p.click('#traces-abbrechen')
    check('Abbrechen: nichts gesendet', p.is_hidden('#traces-bestaetigen') and not container(stand(I), 'TR-6').get('traces'))
    p.fill('[name=notiz]', 'vor dem Übermitteln')
    p.click('#traces-frage')
    p.locator('#traces-bestaetigen').scroll_into_view_if_needed(); shot(p, os.path.join(SH, 'containerimport-traces-bestaetigen-1280.png'))
    SPIEL['warten'] = 2.1   # länger als der Abstand der Statusabfrage (WA_TRACES_ABSTAND): TR-4 darf danach wieder abgefragt werden
    p.click('#traces-senden')
    p.wait_for_function("document.querySelector('#traces-laeuft') && document.querySelector('#traces-laeuft').textContent.includes('übermittelt')")
    check('Während der Übermittlung ist das Fenster gesperrt', p.evaluate("document.querySelector('#sendung-inhalt .dlg-body').inert"))
    p.wait_for_function("document.querySelector('#sendung-traces').innerText.includes('Übermittelt am')")
    SPIEL['warten'] = 0
    s = container(stand(I), 'TR-6')
    check('Übermittelt: vorher gespeichert, Stand im Bereich, Knopf zum Übermitteln weg, Abrufen da', s['notiz'] == 'vor dem Übermitteln' and s['traces']['uuid'] in DDS
          and p.locator('#traces-frage').count() == 0 and p.is_visible('#traces-status') and not p.evaluate("document.querySelector('#sendung-inhalt .dlg-body').inert"), p.inner_text('#sendung-traces'))
    p.locator('#sendung-traces').scroll_into_view_if_needed(); shot(p, os.path.join(SH, 'containerimport-traces-1280.png'))
    def oeffnen(c):
        if p.locator('#dlg-sendung[open]').count():
            p.click('#sendung-inhalt .ci-zu'); p.wait_for_function("!document.querySelector('#dlg-sendung').open")
        p.click(f'[data-sendung="{c["id"]}"]'); p.wait_for_function(f"document.querySelector('#sendung-inhalt').dataset.id === '{c['id']}'"); reiter(p, 'daten')
    DDS[vorgang(stand(I), 'TR-4')['uuid']]['stand'] = 'fertig'
    oeffnen(t4)
    check('Frühere (abgelehnte) Übermittlung sichtbar, Grund maskiert', 'Frühere Übermittlungen (1)' in p.inner_text('#sendung-traces') and p.locator('#sendung-traces b').count() == 0)
    p.fill('[name=notiz]', 'ungespeichert')
    p.click('#traces-status'); p.wait_for_function("document.querySelector('#sendung-traces').innerText.includes('verfügbar')")
    text = p.inner_text('#sendung-traces')
    check('Status abrufen in der Testumgebung: Nummern nur im Bereich, als Test gekennzeichnet; Felder leer und änderbar; andere Eingaben bleiben',
          'Nummern der Testumgebung (nicht für die Zollanmeldung)' in text and '26DE7XTVCZAQ2S' in text and 'gelten nicht für die Zollanmeldung' in text
          and p.input_value('[name=d_referenz]') == '' and p.is_enabled('[name=d_referenz]') and p.input_value('[name=notiz]') == 'ungespeichert', text)
    p.locator('#sendung-traces').scroll_into_view_if_needed(); shot(p, os.path.join(SH, 'containerimport-traces-testnummern-1280.png'))
    oeffnen(t7)
    p.click('#traces-frage')
    check('Nummer von Hand: die Bestätigung weist darauf hin und bietet kein Übermitteln an', 'schon die Referenznummer 26DE0000000007' in p.inner_text('#traces-bestaetigen')
          and 'doppelt' in p.inner_text('#traces-bestaetigen') and p.locator('#traces-senden').count() == 0, p.inner_text('#traces-bestaetigen'))
    oeffnen(t5)
    text = p.inner_text('#sendung-traces')
    check('Vorgang der Produktion auf dem Server der Testumgebung: Umgebung genannt, Hinweis, kein „Status abrufen“; Nummern der Produktion in den Feldern (gesperrt)',
          'Produktion' in text and 'nicht mehr abrufen' in text and p.locator('#traces-status').count() == 0 and p.input_value('[name=d_referenz]') == '26DE7XTVCZAQ2S'
          and p.is_disabled('[name=d_referenz]') and p.input_value('[name=d_verifikation]') == 'SFFCB4Y3', text)
    p.locator('#sendung-traces').scroll_into_view_if_needed(); shot(p, os.path.join(SH, 'containerimport-traces-andere-umgebung-1280.png'))
    p.context.close()

    m = seite(br, 'lea', errs, fremd, {'width': 390, 'height': 844}, 'dark')
    m.click(f'[data-sendung="{t1["id"]}"]'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'daten')
    text = m.inner_text('#sendung-traces')
    check('Nur ansehen: Stand und Testnummern (gekennzeichnet), keine Knöpfe; in den Feldern die Nummern von Hand', '26DE7XTVCZAQ2S' in text and 'verfügbar' in text and 'Testumgebung' in text
          and m.locator('#sendung-traces button').count() == 0 and m.input_value('[name=d_referenz]') == '26DE0000000011' and m.input_value('[name=d_verifikation]') == 'HANDNR11', text)
    m.locator('#sendung-traces').scroll_into_view_if_needed(); shot(m, os.path.join(SH, 'containerimport-traces-390-dunkel.png'))
    check('390 px: kein waagerechtes Scrollen im Bereich', m.evaluate("(() => { const d = document.querySelector('#sendung-traces'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    m.context.close()
    br.close()
check('Keine JavaScript-Fehler', not errs, errs)

# Zurückgezogene Erklärung der Produktion: ihre Nummer gilt nicht mehr für die Zollanmeldung – aus den Feldern, neue Übermittlung möglich
fenster = container(stand(I), 'TR-5')   # ein anderer Bearbeiter hat das Fenster schon offen
DDS[vorgang(stand(I), 'TR-5')['uuid']]['stand'] = 'zurueck'
st, r = status(t5, P)
s5 = container(r, 'TR-5')
check('Produktion zurückgezogen: Stand WITHDRAWN mit Nummer am Vorgang, Felder der Sorgfaltserklärung geleert',
      st == 200 and s5['traces']['status'] == 'WITHDRAWN' and s5['traces']['referenz'] == '26DE7XTVCZAQ2S' and s5['dds'] == {'referenz': '', 'datum': ''} and s5['ddsVerifikation'] == '', (st, r.get('error'), s5.get('dds')))
st, r = I.call('containerimport_eudr_sendung_save', {**fenster, 'notiz': 'nur die Notiz'})
b5 = container(r, 'TR-5')
check('Zurückgezogene Nummer kommt über ein vorher geöffnetes Fenster nicht zurück, die Notiz wird gespeichert',
      fenster['dds']['referenz'] == '26DE7XTVCZAQ2S' and st == 200 and b5['notiz'] == 'nur die Notiz' and b5['dds'] == {'referenz': '', 'datum': ''} and b5['ddsVerifikation'] == '', (st, r.get('error'), b5.get('dds')))
with sync_playwright() as pw:   # von Hand in Kleinbuchstaben: ebenfalls nicht, und die Seite sagt es
    br = pw.chromium.launch()
    p = seite(br, 'ina', errs, fremd)
    p.click('#ci-sendungen tr:has-text("TR-5")'); p.wait_for_selector('#dlg-sendung[open]')
    p.fill('#dlg-sendung [name=d_referenz]', '26de 7xtvczaq2s'); p.click('#dlg-sendung .dlg-foot button[type=submit]')
    p.wait_for_function("document.querySelector('#ci-toast').textContent.startsWith('Container gespeichert')")
    b5 = container(stand(I), 'TR-5')
    check('Zurückgezogene Nummer von Hand in anderer Schreibweise eingetragen: nicht übernommen, die Meldung nennt sie', b5['dds'] == {'referenz': '', 'datum': ''}
          and '26de 7xtvczaq2s' in p.inner_text('#ci-toast') and 'zurückgezogenen Erklärung' in p.inner_text('#ci-toast'), (b5['dds'], p.inner_text('#ci-toast')))
    shot(p, os.path.join(SH, 'containerimport-traces-zurueckgezogen-1280.png'))
    p.context.close(); br.close()
st, r = I.call('containerimport_eudr_sendung_save', {**b5, 'dds': {'referenz': '26DE0000000055', 'datum': ''}, 'ddsVerifikation': 'HAND55'})
h5 = container(r, 'TR-5')
check('Nach dem Zurückziehen lässt sich eine andere Nummer von Hand eintragen und wieder löschen', st == 200 and h5['dds']['referenz'] == '26DE0000000055' and h5['ddsVerifikation'] == 'HAND55'
      and container(I.call('containerimport_eudr_sendung_save', {**h5, 'dds': {'referenz': '', 'datum': ''}, 'ddsVerifikation': ''})[1], 'TR-5')['dds'] == {'referenz': '', 'datum': ''}, (st, r.get('error'), h5.get('dds')))
st, r = rufe(P, 'containerimport_traces_einreichen', {'id': t5['id']})
t = vorgang(r, 'TR-5')
check('Nach dem Zurückziehen: neue Erklärung in der Produktion möglich, die zurückgezogene unter „frueher“', st == 200 and t['umgebung'] == 'produktion' and t['interneReferenz'] == 'TR-5/4'
      and t['frueher'][-1]['status'] == 'WITHDRAWN', (st, r.get('error'), t))
# Zeichen, die in XML nicht vorkommen dürfen (U+FFFF aus einer kopierten Zeile), machten die ganze Erklärung unlesbar
z = abschliessen(container_anlegen(I, 'TR-Z', betriebe=FARMER, ware='Rindfleisch\uffff & <Knochen>', hs='0201 30', mengeKg=10))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': z['id']})
text = SPIEL['anfragen'][-1]['root'].find('.//c:descriptionOfGoods', NS).text
check('In XML verbotene Zeichen in der Ware werden ersetzt, die Erklärung kommt lesbar an', st == 200 and r.get('hinweis') == '' and text == 'Rindfleisch\ufffd & <Knochen>', (st, r.get('error'), r.get('hinweis'), text))
check('Die Seite rief TRACES nie selbst ab', not [u for u in fremd if 'traces' in u.lower() or 'europa.eu' in u], fremd)

with open(os.path.join(WORK, 'php-containerimport_traces.log'), encoding='utf-8', errors='replace') as fh:
    serverlog = fh.read()
check('Der Schlüssel steht in keiner Antwort, nicht im Protokoll und nicht im Serverprotokoll',
      not any(SCHLUESSEL in x for x in roh_antworten) and SCHLUESSEL not in json.dumps(stand(I)) and SCHLUESSEL not in protokoll and SCHLUESSEL not in serverlog)
ende()
