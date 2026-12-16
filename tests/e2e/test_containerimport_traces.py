"""Container-Import · EUDR: Sorgfaltserklärung (DDS) an TRACES übermitteln (Aktionen containerimport_traces_*,
app/api/module/containerimport/traces.php, Oberfläche app/module/containerimport/traces.js).
TRACES ist nachgebaut (SOAP-Dienst auf AUX_PORT, WA_TRACES_URL); der Zugang dieser Gruppe ist ein Testwert (tests/run_e2e.py) –
die Gruppe „containerimport“ läuft ohne Zugang und prüft, dass die Übermittlung dann aus ist.
Geprüft: Stand der Seite (eingerichtet, Testumgebung, Verbindungstest nur für Administratoren, Auswahl der Zolltarifnummern);
Rechte (nur mit „EUDR bearbeiten“, CSRF, kein GET; Verbindungstest nur Administratoren); nicht vor dem Abschluss, nicht nach
„nicht vernachlässigbar“, fehlende oder falsche Zolltarifnummer, fehlende Menge (beide einmal nachtragbar); WS-Security-Kopf
wie im Beispiel von TRACES mit Digest = Base64(SHA-1(Nonce + Created + Schlüssel)), Client-ID, SOAPAction; Aufbau der Erklärung
in der Reihenfolge der XSD (Erzeuger mit Land, Name und GeoJSON des Abschlusses); nie doppelt; Statusabfrage mit Abstand,
„in Prüfung“ und „verfügbar“ mit Referenz- und Verifikationsnummer (dann in den Feldern der Sorgfaltserklärung, von Hand nicht
mehr änderbar); Ablehnung durch TRACES und abgelehnte Anmeldung als verständliche Meldung (nichts bleibt hängen); unklarer
Ausgang (Abbruch nach dem Senden) gesperrt, bis „Status abrufen“ ihn über die interne Referenz klärt – gefunden oder frei;
neue Erklärung nach einer Ablehnung (frühere bleibt); Verbindungstest; kein Schlüssel in Antworten, Aktivitätsprotokoll und
Serverprotokoll. Oberfläche: Bereich im Reiter „Daten“ mit Umgebung, Bestätigung, gesperrtes Fenster während des Sendens,
Stand und Nummern, nur ansehen ohne Knöpfe, 390 px dunkel.
Die Anfrage einer Übermittlung liegt nach dem Lauf in tests/.arbeit/traces-anfrage.xml (zum Prüfen gegen die XSD).
Alle Namen, Nummern und Flächen sind erfunden (GR-007)."""
import base64
import hashlib
import http.server
import json
import os
import threading
import time
import uuid as uuidlib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
from containerimport_hilfe import check, ende, nutzer_anlegen, stand, container_anlegen, container, seite, reiter
from umgebung import AUX_PORT, SH, WORK, shot

BENUTZER, SCHLUESSEL, CLIENT = 'stafl-test', 'Gut-Passwort-2026', 'eudr-test'   # wie in tests/run_e2e.py
NS = {'s': 'http://schemas.xmlsoap.org/soap/envelope/', 'wsse': 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd',
      'wsu': 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd', 'base': 'http://ec.europa.eu/sanco/tracesnt/base/v4',
      'd': 'http://ec.europa.eu/tracesnt/certificate/eudr/due-diligence-statement/v4', 'c': 'http://ec.europa.eu/tracesnt/certificate/eudr/common/v4',
      'e': 'http://ec.europa.eu/tracesnt/eudr/echo'}
DIGEST = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest'
B64 = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary'
kurz = lambda el: el.tag.split('}')[1]


# ---------- nachgebautes TRACES (Antworten wie in den Beispielen der Doku, Stand 16.12.2026) ----------
SPIEL = {'modus': 'ok', 'anfragen': [], 'antworten': [], 'warten': 0}   # modus: ok | ablehnen | anmeldung | abbruch | abbruch_angekommen
DDS = {}   # Kennung → {'ref': interne Referenz, 'stand': analyse | fertig | abgelehnt}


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
             'abgelehnt': '<ns3:referenceNumberInfo>Rejected</ns3:referenceNumberInfo><ns3:status>REJECTED</ns3:status><ns3:rejectionReason>Geolocation &lt;b&gt;outside&lt;/b&gt; the declared country</ns3:rejectionReason>'}[d['stand']]
    return (f'<ns5:ddsOverviewList><ns3:uuid>{u}</ns3:uuid><ns3:internalReferenceNumber>{d["ref"]}</ns3:internalReferenceNumber>{teile}'
            f'<ns3:date>2026-12-16T09:55:01.000Z</ns3:date><ns3:updatedBy>User3 User3</ns3:updatedBy><ns3:version>1</ns3:version></ns5:ddsOverviewList>')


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
            u = str(uuidlib.uuid4())
            if SPIEL['modus'] != 'abbruch':
                DDS[u] = {'ref': body.find('d:statement/d:internalReferenceNumber', NS).text, 'stand': 'analyse'}
            if SPIEL['modus'].startswith('abbruch'):   # Antwort geht verloren
                self.close_connection = True
                return
            return self.antwort(200, umschlag(f'<ns5:SubmitDdsResponse xmlns:ns3="{NS["c"]}" xmlns:ns5="{NS["d"]}"><ns5:uuid>{u}</ns5:uuid></ns5:SubmitDdsResponse>'))
        if a['was'] == 'GetDdsRequest':
            u = body.find('d:uuidList', NS).text
            return self.antwort(200, liste('GetDdsResponse', [u])) if u in DDS else self.antwort(500, nicht_gefunden())
        if a['was'] == 'GetDdsByInternalReferenceRequest':
            treffer = [u for u, d in DDS.items() if d['ref'] == body.find('d:internalReference', NS).text]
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


def status(s, frist=15):
    """Stand abrufen; solange TRACES-Abstand (WA_TRACES_ABSTAND) nicht vorbei ist, erneut (429 ändert nichts)"""
    bis = time.time() + frist
    while True:
        st, r = rufe(I, 'containerimport_traces_status', {'id': s['id']})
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
check('bis hierher ging nichts an TRACES', SPIEL['anfragen'] == [], [a['was'] for a in SPIEL['anfragen']])

# ---------- Übermitteln ----------
t1 = abschliessen(container(stand(I), 'TR-1'))
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t1['id']})
s = container(r, 'TR-1')
t = s.get('traces', {})
check('Übermittelt: 200, Kennung, Bearbeiter, Testumgebung, interne Referenz = Partienummer, gesendete Angaben festgehalten',
      st == 200 and r.get('hinweis') == '' and t['uuid'] in DDS and t['status'] == '' and t['eingereicht']['von'] == 'Ina Import' and t['umgebung'] == 'test'
      and t['interneReferenz'] == 'TR-1' and 'sendet' not in t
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
DDS[t['uuid']]['stand'] = 'fertig'
st, r = status(t1)
s = container(r, 'TR-1')
t = s['traces']
check('Verfügbar: Referenz- und Verifikationsnummer am Container und in den Feldern der Sorgfaltserklärung (Datum = Tag der Übermittlung)',
      st == 200 and t['status'] == 'AVAILABLE' and t['referenz'] == '26DE7XTVCZAQ2S' and t['verifikation'] == 'SFFCB4Y3'
      and s['dds'] == {'referenz': '26DE7XTVCZAQ2S', 'datum': t['eingereicht']['t'][:10]} and s['ddsVerifikation'] == 'SFFCB4Y3', (st, r.get('error'), s.get('dds')))
st, r = I.call('containerimport_eudr_sendung_save', {**s, 'dds': {'referenz': 'VON-HAND', 'datum': ''}, 'ddsVerifikation': 'XXXXX', 'notiz': 'nach TRACES'})
check('Von TRACES vergebene Nummern lassen sich von Hand nicht überschreiben; Speichern behält die Übermittlung', st == 200 and container(r, 'TR-1')['dds'] == s['dds'] and container(r, 'TR-1')['ddsVerifikation'] == 'SFFCB4Y3'
      and container(r, 'TR-1')['traces'] == t and container(r, 'TR-1')['notiz'] == 'nach TRACES', (st, container(r, 'TR-1').get('dds')))
st, r = I.call('containerimport_eudr_sendung_save', {**t3, 'dds': {'referenz': '26DE0000000001', 'datum': ''}, 'ddsVerifikation': 'ABCDEFGH'})
ohne = {k: v for k, v in container(r, 'TR-3').items() if k != 'ddsVerifikation'}
st, r = I.call('containerimport_eudr_sendung_save', {**ohne, 'notiz': 'ältere Seite'})
check('Ohne TRACES: Verifikationsnummer von Hand (neben „dds“); ohne das Feld (ältere Seite) bleibt sie', st == 200 and container(r, 'TR-3')['ddsVerifikation'] == 'ABCDEFGH'
      and container(r, 'TR-3')['dds'] == {'referenz': '26DE0000000001', 'datum': ''}, container(r, 'TR-3'))

# ---------- Fehler von TRACES ----------
t4 = abschliessen(neu('TR-4', hs='0202 30', mengeKg=1000))
for modus, text in (('ablehnen', 'TRACES lehnt ab: Geolocation is empty (Feld commodities[0].producers[0]) [EUDR-COMMODITIES-PRODUCER-GEO-EMPTY]'), ('anmeldung', 'Anmeldung')):
    SPIEL['modus'] = modus
    st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
    check(f'TRACES {modus}: 502 mit verständlicher Meldung, am Container bleibt nichts hängen', st == 502 and text in r.get('error', '') and not container(stand(I), 'TR-4').get('traces'), (st, r))
SPIEL['modus'] = 'abbruch'
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
t = container(r, 'TR-4').get('traces', {})
check('Antwort geht verloren: 200 mit Hinweis „offen“, Container gesperrt (sendet, unklar)', st == 200 and 'offen' in r.get('hinweis', '') and t.get('sendet') and t.get('unklar') and not t.get('uuid'), (st, r.get('error'), t))
SPIEL['modus'] = 'ok'
check('Ausgang unklar: erneut übermitteln 409', I.call('containerimport_traces_einreichen', {'id': t4['id']})[0] == 409)
st, r = status(t4)
a = SPIEL['anfragen'][-1]
check('Stand klärt über die interne Referenz: TRACES kennt sie nicht → wieder frei', st == 200 and r.get('frei') is True and a['was'] == 'GetDdsByInternalReferenceRequest'
      and a['root'].find('s:Body/d:GetDdsByInternalReferenceRequest/d:internalReference', NS).text == 'TR-4' and not container(r, 'TR-4').get('traces'), (st, r.get('error')))
SPIEL['modus'] = 'abbruch_angekommen'
rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
SPIEL['modus'] = 'ok'
st, r = status(t4)
t = container(r, 'TR-4')['traces']
check('Antwort verloren, Erklärung aber angekommen: Stand findet sie über die interne Referenz und trägt Kennung und Stand ein',
      st == 200 and r.get('frei') is False and t['uuid'] in DDS and DDS[t['uuid']]['ref'] == 'TR-4' and t['status'] == 'SUBMITTED' and t['eingereicht']['von'] == 'Ina Import'
      and 'sendet' not in t and 'unklar' not in t, (st, r.get('error'), t))
DDS[t['uuid']]['stand'] = 'abgelehnt'
st, r = status(t4)
t = container(r, 'TR-4')['traces']
check('Abgelehnt: Stand und Grund von TRACES (als Text), keine Nummern', st == 200 and t['status'] == 'REJECTED' and t['ablehnung'] == 'Geolocation <b>outside</b> the declared country' and t['referenz'] == '', t)
st, r = rufe(I, 'containerimport_traces_einreichen', {'id': t4['id']})
t2_ = container(r, 'TR-4')['traces']
check('Nach der Ablehnung: neue Erklärung mit eigener interner Referenz, die abgelehnte bleibt unter „frueher“',
      st == 200 and t2_['uuid'] != t['uuid'] and t2_['interneReferenz'] == 'TR-4/2' and [f['status'] for f in t2_['frueher']] == ['REJECTED'] and t2_['frueher'][0]['uuid'] == t['uuid'], (st, r.get('error'), t2_))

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
      and 'eingereicht (Kennung ' in protokoll and 'Referenznummer 26DE7XTVCZAQ2S' in protokoll and ': abgelehnt' in protokoll and 'Verbindung zu TRACES (Testumgebung) getestet: OK' in protokoll, protokoll[:300])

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
    p.click('#sendung-inhalt .ci-zu'); p.wait_for_function("!document.querySelector('#dlg-sendung').open")
    DDS[container(stand(I), 'TR-4')['traces']['uuid']]['stand'] = 'fertig'
    p.click(f'[data-sendung="{t4["id"]}"]'); p.wait_for_function(f"document.querySelector('#sendung-inhalt').dataset.id === '{t4['id']}'"); reiter(p, 'daten')
    check('Frühere (abgelehnte) Übermittlung sichtbar, Grund maskiert', 'Frühere Übermittlungen (1)' in p.inner_text('#sendung-traces') and p.locator('#sendung-traces b').count() == 0)
    p.fill('[name=notiz]', 'ungespeichert')
    p.click('#traces-status'); p.wait_for_function("document.querySelector('[name=d_referenz]').value === '26DE7XTVCZAQ2S'")
    check('Status abrufen: Nummern in den Feldern (gesperrt), Stand verfügbar, andere Eingaben bleiben',
          p.input_value('[name=d_verifikation]') == 'SFFCB4Y3' and p.is_disabled('[name=d_referenz]') and 'verfügbar' in p.inner_text('#sendung-traces') and p.input_value('[name=notiz]') == 'ungespeichert')
    p.context.close()

    m = seite(br, 'lea', errs, fremd, {'width': 390, 'height': 844}, 'dark')
    m.click(f'[data-sendung="{t1["id"]}"]'); m.wait_for_selector('#dlg-sendung[open]'); reiter(m, 'daten')
    text = m.inner_text('#sendung-traces')
    check('Nur ansehen: Stand und Nummern, keine Knöpfe', '26DE7XTVCZAQ2S' in text and 'verfügbar' in text and m.locator('#sendung-traces button').count() == 0
          and m.input_value('[name=d_verifikation]') == 'SFFCB4Y3', text)
    m.locator('#sendung-traces').scroll_into_view_if_needed(); shot(m, os.path.join(SH, 'containerimport-traces-390-dunkel.png'))
    check('390 px: kein waagerechtes Scrollen im Bereich', m.evaluate("(() => { const d = document.querySelector('#sendung-traces'); return d.scrollWidth <= d.clientWidth + 1; })()"))
    m.context.close()
    br.close()
check('Keine JavaScript-Fehler', not errs, errs)
check('Die Seite rief TRACES nie selbst ab', not [u for u in fremd if 'traces' in u.lower() or 'europa.eu' in u], fremd)

with open(os.path.join(WORK, 'php-containerimport_traces.log'), encoding='utf-8', errors='replace') as fh:
    serverlog = fh.read()
check('Der Schlüssel steht in keiner Antwort, nicht im Protokoll und nicht im Serverprotokoll',
      not any(SCHLUESSEL in x for x in roh_antworten) and SCHLUESSEL not in json.dumps(stand(I)) and SCHLUESSEL not in protokoll and SCHLUESSEL not in serverlog)
ende()
