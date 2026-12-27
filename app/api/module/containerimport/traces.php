<?php
declare(strict_types=1);
/* Container-Import · EUDR: Sorgfaltserklärung (Due Diligence Statement, DDS) eines Containers an das EU-Informationssystem
   TRACES übermitteln (Auftrag des Inhabers 16.12.2026: nicht mehr von Hand abtippen; Referenz- und Verifikationsnummer
   stehen danach am Container, die Importabteilung braucht sie für die Zollanmeldung).
   Schnittstelle (Stand 16.12.2026): Operator-API V4 von TRACES, SOAP 1.1 über HTTPS mit WS-Security (UsernameToken mit
   PasswordDigest und Zeitstempel) und der Kopfzeile WebServiceClientId – gebaut nach WSDL/XSD von
   …/tracesnt/ws/EUDRDueDiligenceStatementServiceV4?wsdl (xsd=1…7) und den offiziellen Beispielen
   (https://eudr.webcloud.ec.europa.eu/tracesnt/help/eudr-documentation/operator/samples/v4/dds-samples.html).
   Genutzt: submitDds (liefert nur die Kennung, UUID), getDds (Stand, Referenz- und Verifikationsnummer), für einen
   unklaren Ausgang getDdsByInternalReference, und der Echo-Dienst (nur Testumgebung) als Verbindungstest.
   Inhalt der Erklärung: Tätigkeit IMPORT, Rolle OPERATOR, interne Referenz = Partienummer, eine Ware (Bezeichnung „ware“,
   Zolltarifnummer „hs“ aus Anhang I/Rinder, Nettomasse „mengeKg“), je einreichbarem Farmer des Abschlusses ein Erzeuger
   (Land, Name, Fläche als GeoJSON wie im Export für TRACES, base64), Geolokalisierung vertraulich.
   Zugang nur aus .env (TRACES_API_BENUTZER, TRACES_API_SCHLUESSEL, TRACES_CLIENT_ID, TRACES_URL = Testumgebung, wenn leer);
   der Schlüssel verlässt den Server nie – auch nicht zu TRACES, dorthin geht nur der Hash (PasswordDigest).
   Am Container steht das Ergebnis als „traces“ (nur erweitert, GR-006). Nur Nummern aus der Produktion kommen zusätzlich in
   „dds“ und „ddsVerifikation“ (eudr_dds_pruefen: dann von Hand nicht mehr änderbar); Nummern der Testumgebung stehen nur in
   „traces“ – sie gelten nicht für die Zollanmeldung. Aktionen: aktionen/containerimport_traces.php. */
if (!defined('WA_API')) { http_response_code(404); exit; }

/* Erlaubte Adressen: nur diese beiden – TRACES_URL mit einer anderen Adresse schaltet die Übermittlung aus */
const CI_TRACES_BASIS = ['test' => 'https://acceptance.eudr.webcloud.ec.europa.eu/tracesnt/', 'produktion' => 'https://eudr.webcloud.ec.europa.eu/tracesnt/'];
const CI_TRACES_DDS = ['pfad' => 'ws/EUDRDueDiligenceStatementServiceV4', 'ns' => 'http://ec.europa.eu/tracesnt/certificate/eudr/due-diligence-statement/v4'];
const CI_TRACES_COMMON = 'http://ec.europa.eu/tracesnt/certificate/eudr/common/v4';
const CI_TRACES_ECHO = ['pfad' => 'ws/EudrEchoService', 'ns' => 'http://ec.europa.eu/tracesnt/eudr/echo'];
const CI_TRACES_ZEITLIMIT = 60;                 // Sekunden Gesamtfrist je Aufruf
const CI_TRACES_MAX_ANTWORT = 1 << 20;          // Antworten sind klein (Kennung, Stand); mehr ist kein TRACES
const CI_TRACES_MAX_ANFRAGE = 25 * 1024 * 1024; // Grenze von TRACES für eine Erklärung samt Geodaten
const CI_TRACES_MAX_ERZEUGER = 1000;            // Grenze von TRACES je Ware
const CI_TRACES_ABSTAND = 60;                   // Sekunden zwischen zwei Statusabfragen eines Containers (Doku: nicht in hoher Folge abfragen)
const CI_TRACES_KLAERFRIST = 15 * 60;           // unklarer Ausgang: „nicht gefunden“ gibt erst so lange nach dem Senden frei (TRACES legt spät an)
const CI_TRACES_UHR = 300;                      // Spielraum für abweichende Uhren beim Vergleich mit dem Datum von TRACES (so lange gilt auch der Zeitstempel der Anfrage)
const CI_TRACES_GEO_VERTRAULICH = true;         // Geolokalisierung nicht an Abnehmer weitergeben (Entscheidung des Inhabers offen)
/* Stände, nach denen eine neue Erklärung für denselben Container möglich ist (die alte bleibt unter „frueher“) */
const CI_TRACES_NEU_MOEGLICH = ['REJECTED', 'WITHDRAWN', 'CANCELLED'];
/* Zolltarifnummern für Rinder nach Anhang I der VO (EU) 2023/1115 (Stand 12/2026, Häute und Leder gestrichen durch die
   Delegierte VO (EU) 2026/2102; gefrorene Zungen 0206 21 erst ab 30.12.2027) – vor Verwendung prüfen. Eine Nummer gilt,
   wenn sie mit einem Eintrag beginnt; die Liste ist zugleich die Auswahl im Fenster „Container“. */
const CI_TRACES_HS = [
    ['0201', 'Fleisch von Rindern, frisch oder gekühlt'], ['020110', '… ganze oder halbe Tierkörper'], ['020120', '… andere Teile, mit Knochen'], ['020130', '… ohne Knochen'],
    ['0202', 'Fleisch von Rindern, gefroren'], ['020210', '… ganze oder halbe Tierkörper'], ['020220', '… andere Teile, mit Knochen'], ['020230', '… ohne Knochen'],
    ['020610', 'Schlachtnebenerzeugnisse von Rindern, frisch oder gekühlt'], ['020622', 'Lebern von Rindern, gefroren'],
    ['020629', 'andere Schlachtnebenerzeugnisse von Rindern, gefroren (ohne Zungen und Lebern)'], ['160250', 'Fleisch von Rindern, zubereitet oder haltbar gemacht'],
    ['0102', 'Rinder, lebend'],
];

/* TRACES ist nicht erreichbar oder lehnt ab. art: unklar (offen, ob die Anfrage angekommen ist) | abgelehnt | nicht_gefunden */
final class CiTracesFehler extends RuntimeException
{
    public function __construct(string $text, public readonly string $art = 'abgelehnt') { parent::__construct($text); }
}

/* Zugang aus .env → [benutzer, schluessel, client, basis, umgebung] oder null (nicht eingerichtet) */
function ci_traces_zugang(): ?array
{
    $z = ['benutzer' => trim((string)getenv('TRACES_API_BENUTZER')), 'schluessel' => trim((string)getenv('TRACES_API_SCHLUESSEL')), 'client' => trim((string)getenv('TRACES_CLIENT_ID'))];
    foreach ($z as $w) if ($w === '' || strlen($w) > 200 || preg_match('/[\x00-\x1F\x7F]/', $w)) return null;
    $umgebung = array_search(rtrim(trim((string)(getenv('TRACES_URL') ?: CI_TRACES_BASIS['test'])), '/') . '/', CI_TRACES_BASIS, true);
    if ($umgebung === false) return null;
    $nachbau = (string)getenv('WA_TRACES_URL');   // nur in den Tests: nachgebautes TRACES – nie eine andere Maschine
    if ($nachbau !== '' && (parse_url($nachbau, PHP_URL_SCHEME) !== 'http' || parse_url($nachbau, PHP_URL_HOST) !== '127.0.0.1')) return null;
    return $z + ['umgebung' => $umgebung, 'basis' => $nachbau !== '' ? $nachbau : CI_TRACES_BASIS[$umgebung]];
}
/* Für den Stand der Seite: eingerichtet, Umgebung, Verbindungstest (nur Administratoren, nur Testumgebung), Auswahl der Nummern */
function ci_traces_stand(array $me): array
{
    $z = ci_traces_zugang();
    return ['eingerichtet' => $z !== null, 'umgebung' => $z['umgebung'] ?? '', 'echo' => $z !== null && $z['umgebung'] === 'test' && ($me['role'] ?? '') === 'admin', 'hs' => CI_TRACES_HS];
}

/* Zolltarifnummer für TRACES: nur Ziffern, 4 bis 10 (gerade Zahl), aus Anhang I/Rinder – sonst InvalidArgumentException */
function ci_traces_hs(string $text): string
{
    $hs = (string)preg_replace('/[\s.]+/', '', $text);
    if ($hs === '') throw new InvalidArgumentException('Für TRACES fehlt die Zolltarifnummer am Container (z. B. 0201 30 für Rindfleisch ohne Knochen, frisch oder gekühlt).');
    if (!preg_match('/^(\d\d){2,5}$/', $hs)) throw new InvalidArgumentException('Zolltarifnummer „' . mb_substr($text, 0, 20) . '“: bitte 4 bis 10 Ziffern (z. B. 0201 30).');
    foreach (CI_TRACES_HS as [$p]) if (str_starts_with($hs, $p)) return $hs;
    throw new InvalidArgumentException('Zolltarifnummer ' . $hs . ' gehört nicht zu den Rinder-Positionen nach Anhang I der EUDR (0102, 0201, 0202, 0206 10/22/29, 1602 50).');
}

/* Inhalt von SubmitDdsRequest (Reihenfolge der Elemente laut XSD) aus Container und Farmern des Abschlusses (mit Umriss) →
   [XML, gesendet]. Farmer mit fehlerhafter Geolokalisierung bleiben draußen wie im Export. InvalidArgumentException bei
   fehlenden Angaben. */
function ci_traces_erklaerung(array $s, array $bs, string $interneReferenz): array
{
    $x = fn($t) => htmlspecialchars((string)$t, ENT_XML1 | ENT_QUOTES | ENT_DISALLOWED, 'UTF-8');
    $hs = ci_traces_hs($s['hs']);
    if ($s['mengeKg'] === null || $s['mengeKg'] <= 0) throw new InvalidArgumentException('Für TRACES fehlt die Nettomasse („Menge netto (kg)“ am Container).');
    if (trim($s['ware']) === '') throw new InvalidArgumentException('Für TRACES fehlt die Bezeichnung der Ware am Container.');
    $erzeuger = ''; $n = 0; $ausgelassen = [];
    foreach ($bs as $b) {
        if ($b['stand'] === 'fehler') { $ausgelassen[] = $b['name']; continue; }
        $geo = json_encode(eudr_geojson([$b])['geojson'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
        $erzeuger .= '<dds:producers><dds:position>' . ++$n . '</dds:position><dds:country>' . $x($b['land']) . '</dds:country><dds:name>'
            . $x(mb_substr($b['erzeuger'] !== '' ? $b['erzeuger'] : $b['name'], 0, 500)) . '</dds:name><dds:geometryGeojson>' . base64_encode($geo) . '</dds:geometryGeojson></dds:producers>';
    }
    if ($n === 0) throw new InvalidArgumentException('Der Abschluss nennt keinen Farmer mit einreichbarer Fläche – ohne Geolokalisierung nimmt TRACES die Erklärung nicht an.');
    if ($n > CI_TRACES_MAX_ERZEUGER) throw new InvalidArgumentException('TRACES nimmt höchstens ' . CI_TRACES_MAX_ERZEUGER . ' Erzeuger je Ware an.');
    $kg = rtrim(rtrim(number_format((float)$s['mengeKg'], 6, '.', ''), '0'), '.');
    $xml = '<dds:SubmitDdsRequest><dds:operatorRole>OPERATOR</dds:operatorRole><dds:statement>'
        . '<dds:internalReferenceNumber>' . $x($interneReferenz) . '</dds:internalReferenceNumber><dds:activityType>IMPORT</dds:activityType>'
        . '<dds:commodities><dds:position>1</dds:position><dds:descriptors><eudrCommon:descriptionOfGoods>' . $x(mb_substr(trim($s['ware']), 0, 150)) . '</eudrCommon:descriptionOfGoods>'
        . '<eudrCommon:goodsMeasure><eudrCommon:netWeight>' . $kg . '</eudrCommon:netWeight></eudrCommon:goodsMeasure></dds:descriptors>'
        . '<dds:hsHeading>' . $hs . '</dds:hsHeading>' . $erzeuger . '</dds:commodities>'
        . '<dds:geoLocationConfidential>' . (CI_TRACES_GEO_VERTRAULICH ? 'true' : 'false') . '</dds:geoLocationConfidential></dds:statement></dds:SubmitDdsRequest>';
    return [$xml, ['hs' => $hs, 'kg' => (float)$s['mengeKg'], 'ware' => mb_substr(trim($s['ware']), 0, 150), 'erzeuger' => $n, 'ausgelassen' => $ausgelassen,
        'vertraulich' => CI_TRACES_GEO_VERTRAULICH, 'schnappschuss' => $s['abschluss']['schnappschuss']['id'] ?? '']];
}

/* Kopf mit WS-Security wie im Beispiel von TRACES: Zeitstempel (5 Minuten gültig) und UsernameToken mit
   PasswordDigest = Base64(SHA-1(Nonce + Created + Schlüssel)) – OASIS UsernameToken Profile 1.0, Nonce als Rohbytes; Base64
   ohne Zeilenumbruch (sonst lehnt TRACES ohne Begründung ab, Doku „Troubleshooting“) */
function ci_traces_kopf(array $z): string
{
    $jetzt = new DateTimeImmutable('now', new DateTimeZone('UTC'));
    $erstellt = $jetzt->format('Y-m-d\TH:i:s.v\Z');
    $nonce = random_bytes(16);
    $x = fn($t) => htmlspecialchars($t, ENT_XML1 | ENT_QUOTES | ENT_DISALLOWED, 'UTF-8');
    return '<soapenv:Header><wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">'
        . '<wsu:Timestamp wsu:Id="TS-1"><wsu:Created>' . $erstellt . '</wsu:Created><wsu:Expires>' . $jetzt->modify('+5 minutes')->format('Y-m-d\TH:i:s.v\Z') . '</wsu:Expires></wsu:Timestamp>'
        . '<wsse:UsernameToken wsu:Id="UT-1"><wsse:Username>' . $x($z['benutzer']) . '</wsse:Username>'
        . '<wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">' . base64_encode(sha1($nonce . $erstellt . $z['schluessel'], true)) . '</wsse:Password>'
        . '<wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">' . base64_encode($nonce) . '</wsse:Nonce>'
        . '<wsu:Created>' . $erstellt . '</wsu:Created></wsse:UsernameToken></wsse:Security>'
        . '<base:WebServiceClientId>' . $x($z['client']) . '</base:WebServiceClientId></soapenv:Header>';
}

/* Eine Operation aufrufen ($dienst: CI_TRACES_DDS oder CI_TRACES_ECHO, $operation: Name laut WSDL, $rumpf: Inhalt des Body,
   $praefix: Kürzel des Namensraums) → XPath der Antwort (Präfixe s, d, c). Wirft CiTracesFehler. Hinaus geht nur an die
   Adresse aus ci_traces_zugang, ohne Weiterleitungen (abruf_http). */
function ci_traces_rufen(array $z, array $dienst, string $operation, string $praefix, string $rumpf): DOMXPath
{
    $aktion = $dienst === CI_TRACES_ECHO ? CI_TRACES_ECHO['ns'] : $dienst['ns'] . '/' . $operation;   // soapAction laut WSDL
    $xml = '<?xml version="1.0" encoding="UTF-8"?><soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:base="http://ec.europa.eu/sanco/tracesnt/base/v4"'
        . ' xmlns:' . $praefix . '="' . $dienst['ns'] . '"' . ($dienst === CI_TRACES_DDS ? ' xmlns:eudrCommon="' . CI_TRACES_COMMON . '"' : '') . '>'
        . ci_traces_kopf($z) . '<soapenv:Body>' . $rumpf . '</soapenv:Body></soapenv:Envelope>';
    if (strlen($xml) > CI_TRACES_MAX_ANFRAGE) throw new CiTracesFehler('Die Erklärung ist zu groß für TRACES (höchstens 25 MB samt Umrissen).');
    $a = abruf_http($z['basis'] . $dienst['pfad'], ['User-Agent: STAFL-Plattform (Container-Import)', 'Content-Type: text/xml; charset=utf-8', 'SOAPAction: "' . $aktion . '"', 'Accept: text/xml'],
        CI_TRACES_ZEITLIMIT, CI_TRACES_MAX_ANTWORT, 'POST', $xml);
    if ($a['fehler'] !== '' || $a['status'] === 0) throw new CiTracesFehler('TRACES ist gerade nicht erreichbar oder hat nicht rechtzeitig geantwortet.', 'unklar');
    if (in_array($a['status'], [401, 403], true)) throw new CiTracesFehler('TRACES hat die Anmeldung abgelehnt (HTTP ' . $a['status'] . '). Bitte Benutzername, Authentifizierungsschlüssel und Client-ID in .env prüfen.');
    $d = new DOMDocument();
    if (stripos($a['roh'], '<!DOCTYPE') !== false || !@$d->loadXML($a['roh'], LIBXML_NONET)) {   // keine DTD: keine Entitäten von außen
        error_log('[containerimport] TRACES antwortet mit HTTP ' . $a['status'] . ' ohne SOAP');
        throw new CiTracesFehler('TRACES hat unerwartet geantwortet (HTTP ' . $a['status'] . ').', 'unklar');
    }
    $p = new DOMXPath($d);
    foreach (['s' => 'http://schemas.xmlsoap.org/soap/envelope/', 'd' => CI_TRACES_DDS['ns'], 'c' => CI_TRACES_COMMON] as $k => $ns) $p->registerNamespace($k, $ns);
    $fault = $p->query('/s:Envelope/s:Body/s:Fault')->item(0);
    if ($fault) {   // sicher abgelehnt nur mit Fehlern laut XSD (Error); InternalSystemException und 5xx ohne sie: offen, ob angekommen
        $art = $p->query('detail/*[local-name()="NotFoundException"]', $fault)->length ? 'nicht_gefunden'
            : ($p->query('detail//*[local-name()="Error"]', $fault)->length ? 'abgelehnt'
            : ($a['status'] >= 500 || trim($p->evaluate('string(faultstring)', $fault)) === 'InternalSystemException' ? 'unklar' : 'abgelehnt'));
        throw new CiTracesFehler(ci_traces_fehlertext($p, $fault), $art);
    }
    if ($a['status'] !== 200 || !$p->query('/s:Envelope/s:Body')->length) throw new CiTracesFehler('TRACES hat unerwartet geantwortet (HTTP ' . $a['status'] . ').', 'unklar');
    return $p;
}
/* Verständliche Meldung aus einem SOAP-Fault: je Fehler Text, Feld und Kennung (Error laut XSD), sonst die Meldung des Fehlers
   oder faultstring. Fremder Text ohne Steuerzeichen und gekürzt. */
function ci_traces_fehlertext(DOMXPath $p, DOMNode $fault): string
{
    $t = fn(string $q, DOMNode $n) => ci_visec_text(trim($p->evaluate('string(' . $q . ')', $n)), 300);
    $fehler = [];
    foreach ($p->query('detail//*[local-name()="Error"]', $fault) as $e) {
        if (count($fehler) === 5) break;
        $feld = $t('*[local-name()="Field"]', $e); $id = $t('*[local-name()="ID"]', $e);
        $fehler[] = $t('*[local-name()="Message"]', $e) . ($feld !== '' ? " (Feld $feld)" : '') . ($id !== '' ? " [$id]" : '');
    }
    if (!$fehler && ($m = $t('detail//*[local-name()="message" or local-name()="errorMessage"]', $fault)) !== '') $fehler[] = $m;
    $kurz = $t('faultstring', $fault);
    if (!$fehler && $kurz === 'InternalSystemException')
        return 'TRACES hat die Anfrage ohne Begründung abgewiesen (InternalSystemException) – meist ist die Anmeldung falsch: Benutzername, Authentifizierungsschlüssel, Client-ID oder die Uhrzeit des Servers prüfen.';
    return 'TRACES lehnt ab: ' . ($fehler ? implode(' · ', $fehler) : ($kurz !== '' ? $kurz : 'ohne Begründung')) . '.';
}

/* Kennung einer Erklärung (UUID) prüfen; sonst '' */
function ci_traces_uuid(string $v): string { return preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i', trim($v)) ? strtolower(trim($v)) : ''; }

/* Übersicht einer Erklärung aus getDds/getDdsByInternalReference (OverviewType) → Felder für „traces“ am Container */
function ci_traces_uebersicht(DOMXPath $p, DOMNode $o): array
{
    $t = fn(string $feld, int $max) => ci_visec_text(trim($p->evaluate('string(c:' . $feld . ')', $o)), $max);
    $status = strtoupper($t('status', 40));
    return ['uuid' => ci_traces_uuid($t('uuid', 40)), 'status' => preg_match('/^[A-Z_]{1,40}$/', $status) ? $status : '',
        'referenz' => preg_match('/^[A-Z0-9]{1,14}$/', $r = strtoupper($t('referenceNumber', 20))) ? $r : '', 'verifikation' => preg_match('/^[A-Z0-9]{5,35}$/', $v = strtoupper($t('verificationNumber', 40))) ? $v : '',
        'info' => $t('referenceNumberInfo', 300), 'ablehnung' => $t('rejectionReason', 1000), 'mitteilung' => $t('communicationToOperator/c:content', 1000), 'zeit' => $t('date', 40),
        'interneReferenz' => $t('internalReferenceNumber', 60)];
}
/* Hat TRACES diese Erklärung (Datum aus der Übersicht) erst nach dem Senden ($sendet, now()) angelegt? Voller Zeitpunkt mit
   Spielraum für die Uhren; ohne Uhrzeit der Tag (UTC); ohne Zeitzone (xs:dateTime erlaubt das, das Format von TRACES ist
   ungeprüft) mit 14 Stunden Spielraum – sonst fiele die eigene Erklärung bei UTC-Angaben heraus und würde nach der Klärfrist
   doppelt eingereicht. Ältere Erklärungen mit derselben internen Referenz (z. B. von Hand in TRACES angelegt) zählen nicht;
   die Referenz ist je Versuch eindeutig (ci_traces_neuer_versuch). */
function ci_traces_nach_senden(string $datum, string $sendet): bool
{
    $d = strtotime($datum); $s = strtotime($sendet);
    if ($d === false || $s === false) return false;
    if (strlen($datum) <= 10) return $datum >= gmdate('Y-m-d', $s);
    return $d >= $s - (preg_match('/(Z|[+-]\d{2}:?\d{2})$/i', trim($datum)) ? CI_TRACES_UHR : 14 * 3600 + CI_TRACES_UHR);
}

/* Hat „traces“ einen Vorgang (vorgemerkt oder mit Kennung)? Sonst stehen dort nur frühere Vorgänge und die Zahl der Versuche. */
function ci_traces_vorgang(?array $t): bool { return !empty($t['uuid']) || !empty($t['sendet']); }
/* Hat TRACES in der Produktion diese Referenznummer vergeben (aktueller oder früherer Vorgang)? Dann ist sie in „dds“ nicht von
   Hand änderbar (eudr_dds_pruefen); jede andere Nummer dort ist von Hand eingetragen. Verglichen ohne Rücksicht auf die
   Schreibweise (ci_nummer_norm). Wie nummerVonTraces in containerimport.js. */
function ci_traces_nummer_vergeben(string $nr, ?array $t): bool
{
    $n = ci_nummer_norm($nr);
    foreach ([$t ?? [], ...($t['frueher'] ?? [])] as $v) if ($n !== '' && ($v['umgebung'] ?? '') === 'produktion' && ci_nummer_norm($v['referenz'] ?? '') === $n) return true;
    return false;
}

/* Darf dieser Container jetzt in dieser Umgebung eingereicht werden? Sonst fail (409). Ein Vorgang der Testumgebung (auch
   vorgemerkt oder schon mit Nummern) blockiert die Produktion nicht – er wandert beim Einreichen nach „frueher“. Ein Vorgang der
   Produktion blockiert immer, auch wenn der Server inzwischen auf die Testumgebung steht (sonst: Produktion → Test → Produktion
   = zweite echte Erklärung). Eine von Hand eingetragene Referenznummer (nicht von TRACES in der Produktion vergeben) blockiert
   immer: die Erklärung liegt dann schon dort. */
function ci_traces_einreichbar(array $s, string $umgebung): void
{
    if (!($s['aktiv'] ?? true) || ($s['partie'] ?? '') === '') fail('Übermitteln lässt sich nur ein laufender Container mit Partienummer (sie ist die interne Referenz bei TRACES).', 409);
    if (($s['abschluss']['ergebnis'] ?? '') !== 'vernachlaessigbar') fail('Übermitteln lässt sich erst, wenn die Bewertung mit „Risiko vernachlässigbar“ abgeschlossen ist.', 409);
    $t = $s['traces'] ?? [];
    $nr = $s['dds']['referenz'] ?? '';
    if ($nr !== '' && !ci_traces_nummer_vergeben($nr, $t))
        fail('Am Container steht schon die Referenznummer ' . $nr . ' (von Hand eingetragen) – die Erklärung liegt also schon bei TRACES; eine Übermittlung würde sie doppelt einreichen. Ist die Nummer falsch, sie zuerst im Feld „Referenznummer“ löschen und speichern.', 409);
    $fremd = ($t['umgebung'] ?? '') !== $umgebung;
    if (!ci_traces_vorgang($t) || ($fremd && ($t['umgebung'] ?? '') !== 'produktion')) return;
    $klaeren = $fremd ? ' Zur Klärung den Server wieder auf die Produktion stellen.' : '';
    if (!empty($t['sendet'])) fail($fremd ? 'Eine Übermittlung in der Produktion ist noch unklar – solange lässt sich der Container nicht erneut übermitteln.' . $klaeren
        : 'Die Erklärung wird gerade übermittelt oder ihr Ausgang ist unklar – bitte „Status bei TRACES abrufen“.', 409);
    if (!in_array($t['status'] ?? '', CI_TRACES_NEU_MOEGLICH, true)) fail('Für diesen Container ist bereits eine Erklärung bei TRACES' . ($fremd ? ' in der Produktion' : '') . ' eingereicht.' . $klaeren, 409);
}
/* Neuer Versuch: Nummer (jeder Versuch zählt, auch ohne Kennung – so bleibt die interne Referenz eindeutig, selbst wenn TRACES
   die Erklärung eines abgebrochenen Versuchs spät anlegt) und frühere Vorgänge samt dem bisherigen → [versuch, frueher] */
function ci_traces_neuer_versuch(?array $t): array
{
    $frueher = [...($t['frueher'] ?? []), ...(ci_traces_vorgang($t) ? [array_diff_key($t, ['frueher' => 1, 'versuch' => 1])] : [])];
    return [max((int)($t['versuch'] ?? 0), count($frueher)) + 1, $frueher];
}

/* Ergebnis einer Statusabfrage am Container eintragen. Nur in der Produktion mit Referenznummer auch in „dds“ (Datum = Tag
   der Übermittlung in Ortszeit) und „ddsVerifikation“ – Nummern der Testumgebung nie: sie gelten nicht für die Zollanmeldung */
function ci_traces_uebernehmen(array $s, array $u): array
{
    $s['traces'] = ['status' => $u['status'], 'referenz' => $u['referenz'], 'verifikation' => $u['verifikation'], 'info' => $u['info'], 'ablehnung' => $u['ablehnung'],
        'mitteilung' => $u['mitteilung'], 'zeit' => $u['zeit'], 'abgefragt' => now()] + $s['traces'];   // zeit: Datum laut TRACES, wie geliefert
    if ($u['referenz'] === '' || $s['traces']['umgebung'] !== 'produktion') return $s;
    if (!in_array($u['status'], CI_TRACES_NEU_MOEGLICH, true))
        return ['dds' => ['referenz' => $u['referenz'], 'datum' => ortstag($s['traces']['eingereicht']['t'] ?? now())], 'ddsVerifikation' => $u['verifikation']] + $s;
    // zurückgezogen, storniert oder abgelehnt: die Nummer gilt nicht mehr für die Zollanmeldung – aus den Feldern nehmen (steht weiter am Vorgang)
    if (($s['dds']['referenz'] ?? '') === $u['referenz']) $s = ['dds' => ['referenz' => '', 'datum' => ''], 'ddsVerifikation' => ''] + $s;
    return $s;
}
/* Nach einer Übermittlung ohne Erklärung bei TRACES: der Vorgang zählt nicht; frühere Vorgänge und die Zahl der Versuche bleiben */
function ci_traces_verwerfen(array $s): array
{
    $s['traces'] = array_intersect_key($s['traces'] ?? [], ['frueher' => 1, 'versuch' => 1]) ?: null;
    return $s;
}
