<?php
/* ==========================================================================
   Schutzzentrale: Firewall (Angriffsmuster), Sperrliste (von Hand, automatisch, Bedrohungsliste), Fallen für
   Angriffswerkzeuge, Fehlerbremse und Live-Verkehr. Läuft vor jeder API-Aktion (fw_guard in api/index.php).

   Dokumente: „firewall“ (Einstellungen), „sperrliste“ ({manuell: [...], auto: {schlüssel: {...}}}),
   „bedrohungsliste“ (Netze aus der Spamhaus-DROP-Liste), „fw_zaehler“ (Treffer/Fehler je Adresse, kurzlebig),
   „verkehr“ (letzte Anfragen, Ringpuffer). Geschrieben wird nur bei Auffälligkeiten (Treffer, Sperre, Fehler,
   Anmeldung) oder während eines vom Administrator gestarteten Mitschnitts – normale Anfragen kosten nur Lesezugriffe.
   ========================================================================== */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const FW_DEFAULTS = ['waf' => 'sperren', 'autoSperre' => true, 'treffer' => 5, 'sperrMinuten' => 60, 'fehlerLimit' => 30,
                     'feed' => false, 'lernen' => true, 'mitschnittBis' => 0, 'erlaubt' => []];
/* Nicht exportiert/importiert: Listen und Schalter, die vom einzelnen Server abhängen (Adressen, Länder) und die
   abgeschaltete Passwortbestätigung (bestaetigungAus) – eine unvertraute Datei darf keine Sicherheitskontrolle absenken;
   geändert wird sie nur über security_save, das jede Aktion einzeln protokolliert (Befund 22.11.2026). */
const FW_NICHT_UEBERTRAGEN = ['ipEnabled' => 1, 'adminIps' => 1, 'geoEnabled' => 1, 'geoMode' => 1, 'geoCountries' => 1, 'geoScope' => 1,
                              'bestaetigungAus' => 1];
/* Bezeichnungen der Felder im Protokoll (Firewall speichern und aus Datei übernehmen) */
const FW_FELD_LABEL = ['waf' => 'Firewall', 'autoSperre' => 'Automatisch sperren', 'treffer' => 'Sperren nach Treffern',
    'sperrMinuten' => 'Sperrdauer (Min.)', 'fehlerLimit' => 'Fehlerbremse (Anfragen/5 Min.)', 'feed' => 'Bedrohungsliste', 'lernen' => 'Lernende Abwehr', 'erlaubt' => 'Nie sperren'];
const FW_WAF_MODI = ['aus' => 'aus', 'protokoll' => 'nur protokollieren', 'sperren' => 'Anfrage abweisen'];
const FW_SPERR_MINUTEN = [10, 60, 360, 1440, 10080];
const FW_VERKEHR_MAX = 500;
const FW_FENSTER = 600;          // Treffer zählen 10 Minuten
const FW_FEHLER_FENSTER = 300;   // Fehlerbremse: 5 Minuten
/* Bedrohungsliste: Spamhaus DROP – von Kriminellen übernommene bzw. betriebene Netze („Don't Route Or Peer“) */
const FW_FEED_QUELLEN = ['https://www.spamhaus.org/drop/drop.txt', 'https://www.spamhaus.org/drop/dropv6.txt'];
const FW_FEED_FRIST = 40;        // Gesamtfrist je Quelle in Sekunden (abruf_text in geo.php); beide zusammen unter set_time_limit(90) der Aktion

/* Angriffsmuster: [Gruppe, Muster]. Geprüft werden Abfrageparameter und – ohne Mitarbeiter-Anmeldung – die Werte im
   JSON-Inhalt. Bewusst eindeutige Muster, damit normale Eingaben (Bemerkungen, Firmennamen) nicht abgewiesen werden. */
const FW_MUSTER = [
    ['SQL-Einschleusung', '/\bunion\b[\s\/*()]+(?:all[\s\/*]+)?select\b/i'],
    ['SQL-Einschleusung', '/\b(?:sleep|benchmark|pg_sleep|waitfor\s+delay)\s*\(\s*[\'"\d]/i'],
    ['SQL-Einschleusung', '/[\'"]\s*(?:or|and)\s+[\'"]?\d+[\'"]?\s*=\s*[\'"]?\d+/i'],
    ['SQL-Einschleusung', '/\binformation_schema\b|\bload_file\s*\(|\binto\s+(?:out|dump)file\b/i'],
    ['SQL-Einschleusung', '/;\s*(?:drop|truncate|alter)\s+table\b/i'],
    ['Skript-Einschleusung', '/<\s*script\b|<\s*iframe\b|<\s*object\b|<\s*embed\b/i'],
    ['Skript-Einschleusung', '/\bjavascript\s*:|\bvbscript\s*:/i'],
    ['Skript-Einschleusung', '/<[^>]+\bon(?:error|load|mouseover|focus|toggle|animationstart)\s*=/i'],
    ['Pfadmanipulation', '/(?:\.\.[\/\\\\]){2,}|\/etc\/(?:passwd|shadow|hosts)\b|\bproc\/self\/environ\b|\bwin\.ini\b/i'],
    ['Code-Ausführung', '/\$\{\s*jndi\s*:|\$\{\s*(?:env|sys|lower|upper)\s*:/i'],
    ['Code-Ausführung', '/\b(?:php|phar|expect|zip|glob):\/\//i'],
    ['Code-Ausführung', '/<\?php|\b(?:system|exec|passthru|shell_exec|popen|proc_open|assert)\s*\(\s*[\'"$]/i'],
    ['Code-Ausführung', '/\b(?:base64_decode|gzinflate|str_rot13)\s*\(|\beval\s*\(\s*(?:\$|base64|gz)/i'],
    ['Kopfzeilen-Einschleusung', '/[\r\n]\s*(?:set-cookie|location|content-type)\s*:/i'],
];
/* Bekannte Angriffs- und Scan-Werkzeuge (User-Agent) */
const FW_WERKZEUGE = '/\b(?:sqlmap|nikto|nmap|masscan|acunetix|nessus|openvas|wpscan|dirbuster|gobuster|feroxbuster|ffuf|zgrab|nuclei|havij|w3af|whatweb|jaeles|xsstrike|commix)\b/i';

function fw(): array
{
    global $FWS;
    if ($FWS === null) $FWS = array_merge(FW_DEFAULTS, store_read('firewall') ?? []);
    return $FWS;
}

/* Nie sperren: interne Adressen, freigegebene Adressen des Eingabebereichs und die Liste „nie sperren“ */
function fw_erlaubt(string $ip): bool
{
    if ($ip === '' || filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE) === false) return true;
    $F = fw();
    if ($F['erlaubt'] && ip_allowed($ip, $F['erlaubt'])) return true;
    $S = sec();
    return !empty($S['adminIps']) && ip_allowed($ip, $S['adminIps']);
}
/* Angemeldeter Mitarbeiter? Nur nachsehen, wenn eine Sitzung mitkommt – sonst würde für jeden anonymen Besucher eine
   Sitzung (Cookie, Datei) angelegt (sitzung_vorhanden in lib/sitzung.php). Beim Abmelden auf einem Keycloak-Host genügt die
   eigene Sitzung: current_user() verlangt nach Inaktivität eine neue Anmeldung und bräche das Abmelden ab, bevor es beginnt –
   die Anmeldung bei Keycloak bliebe bestehen (Befund 26.12.2026, vgl. Aktion logout). */
function fw_mitarbeiter(): bool
{
    global $ME;
    if ($ME) return true;
    if (!sitzung_vorhanden()) return false;
    if (oidc_modus() && ($GLOBALS['action'] ?? '') === 'logout') { start_session(); return ($_SESSION['uid'] ?? '') !== ''; }
    return (bool)current_user();
}
/* Von einer fremden Seite ausgelöst (z. B. <img src="…/wp-login.php"> oder ein Link)? Browser senden Sec-Fetch-Site;
   solche Anfragen werden abgewiesen, zählen aber nicht als Treffer – sonst könnte jede Webseite die Adresse ihrer
   Besucher (z. B. das Büro) sperren lassen. Angriffswerkzeuge senden diese Kopfzeile nicht. */
function fw_fremd(): bool
{
    $site = strtolower((string)($_SERVER['HTTP_SEC_FETCH_SITE'] ?? ''));
    return $site !== '' && $site !== 'same-origin' && $site !== 'none';
}
/* Schlüssel einer Adresse: IPv4 einzeln, IPv6 je /64 (wie bei den Anmeldeversuchen) */
function fw_key(string $ip): string
{
    $bin = @inet_pton($ip);
    // ::ffff:a.b.c.d ist eine einzelne IPv4-Adresse, kein /64-Netz – ohne diese Ausnahme (wie in client_key) fielen alle
    // so geschriebenen Adressen in den Sammelschlüssel ::/64
    if ($bin !== false && strlen($bin) === 16 && substr($bin, 0, 12) !== str_repeat("\0", 10) . "\xff\xff") return inet_ntop(substr($bin, 0, 8) . str_repeat("\0", 8)) . '/64';
    return $ip;
}
function fw_sperrliste(): array
{
    $d = store_read('sperrliste') ?? [];
    return ['manuell' => array_values((array)($d['manuell'] ?? [])), 'auto' => (array)($d['auto'] ?? []), 'meldung' => (array)($d['meldung'] ?? [])];
}
/* Gesperrt? Liefert den Grund oder null */
function fw_gesperrt(string $ip): ?string
{
    $now = time();
    $L = fw_sperrliste();
    foreach ($L['manuell'] as $e) if ((!(int)($e['bis'] ?? 0) || (int)$e['bis'] > $now) && ip_in($ip, (string)$e['ip'])) return 'von Hand gesperrt' . (($e['grund'] ?? '') !== '' ? ' (' . $e['grund'] . ')' : '');
    $a = $L['auto'][fw_key($ip)] ?? null;
    if ($a && (int)($a['bis'] ?? 0) > $now) return 'automatisch gesperrt (' . ($a['grund'] ?? 'Angriff') . ')';
    if (fw()['feed'] && fw_feed_trifft($ip)) return 'Bedrohungsliste (Spamhaus DROP)';
    return null;
}

/* Prüftext einer Anfrage: Abfrage (dekodiert) und – ohne Mitarbeiter-Anmeldung – alle Zeichenketten im JSON-Inhalt */
const FW_GEHEIM = ['password', 'current', 'password2', 'pw', 'code', 'token'];   // Passwörter/Codes nie prüfen (beliebige Zeichen erlaubt)
const FW_INHALT_MAX = 262144;   // Bytes, die ohne Mitarbeiter-Anmeldung höchstens gesendet werden (Merkliste, Bestellwunsch: wenige KB)
function fw_werte($v, array &$out, int $tiefe = 0): void
{
    if ($tiefe > 8 || count($out) > 2000) return;
    if (is_string($v)) { $out[] = $v; return; }
    if (is_array($v)) foreach ($v as $k => $x) {
        if (is_string($k)) { if (in_array(strtolower($k), FW_GEHEIM, true)) continue; $out[] = $k; }
        fw_werte($x, $out, $tiefe + 1);
    }
}
function fw_pruefen(string $text): ?string
{
    if ($text === '') return null;
    foreach (FW_MUSTER as [$gruppe, $re]) {
        $r = preg_match($re, $text);
        if ($r === 1) return $gruppe;
        if ($r === false) return $gruppe . ' (Prüfung überlastet)';   // nicht prüfbar (z. B. extrem verschachtelt) = verdächtig
    }
    return null;
}
function fw_angriff(): ?string
{
    $ua = (string)($_SERVER['HTTP_USER_AGENT'] ?? '');
    if ($ua !== '' && preg_match(FW_WERKZEUGE, $ua)) return 'Angriffswerkzeug';
    $q = (string)($_SERVER['QUERY_STRING'] ?? '');
    $teile = [$q, rawurldecode($q), rawurldecode(rawurldecode($q))];
    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST' && !fw_mitarbeiter()) {
        $raw = (string)file_get_contents('php://input', false, null, 0, FW_INHALT_MAX + 1);
        // Ohne Mitarbeiter-Anmeldung sendet keine Seite so viel: nie nur den Anfang prüfen und den Rest durchlassen. Ausnahme: eine
        // abgelaufene Sitzung beim Bestandsimport – die Aktion verlangt dann ohnehin eine neue Anmeldung
        if (strlen($raw) > FW_INHALT_MAX && !sitzung_vorhanden()) return 'Übergroßer Inhalt';
        $j = json_decode($raw, true);
        if (is_array($j)) { $w = []; fw_werte($j, $w); $teile[] = implode("\n", $w); }
        else $teile[] = $raw;
    }
    return fw_pruefen(implode("\n", $teile));
}

/* Zähler (Treffer / Fehler) je Adresse – liefert die Anzahl im Zeitfenster; $gewicht: so viele Treffer zählt dieser */
function fw_zaehlen(string $ip, string $art, int $fenster, int $gewicht = 1): int
{
    return (int)with_lock('fw_zaehler', function () use ($ip, $art, $fenster, $gewicht) {
        $now = time();
        $z = store_read('fw_zaehler') ?? [];
        foreach ($z as $k => $v) if ((int)($v['t'] ?? 0) < $now - 3600) unset($z[$k]);
        if (count($z) > 5000) { uasort($z, fn($a, $b) => (int)($b['t'] ?? 0) <=> (int)($a['t'] ?? 0)); $z = array_slice($z, 0, 4000, true); }   // älteste zuerst weg
        $k = fw_key($ip);
        $e = $z[$k] ?? ['t' => $now];
        $l = array_values(array_filter((array)($e[$art] ?? []), fn($t) => (int)$t > $now - $fenster));
        array_push($l, ...array_fill(0, max(1, $gewicht), $now));
        $F = fw();
        $e[$art] = array_slice($l, -(max((int)$F['treffer'], (int)$F['fehlerLimit']) + 5));
        $e['t'] = $now;
        $z[$k] = $e;
        store_write('fw_zaehler', $z);
        return count($l);
    });
}
/* Automatisch sperren. Per E-Mail kommt das gesammelt einmal am Tag (sperrbericht_anstossen in lib/bereitschaft.php), mit
   $v['melden'] zusätzlich sofort – für Sperren, auf die jemand reagieren soll. $v: Verdacht aus abwehr_verdacht() – Zahl der
   früheren Sperren (bestimmt die Dauer) und Gründe, warum schon weniger Treffer genügten; „fest“ = eingestellte Dauer, nichts lernen (außer mit „merken“: die Adresse) */
function fw_auto_sperren(string $ip, string $grund, array $v): void
{
    $F = fw();
    if (!$F['autoSperre'] || fw_erlaubt($ip)) return;
    $min = !empty($v['fest']) ? (int)$F['sperrMinuten'] : abwehr_sperrdauer((int)$F['sperrMinuten'], $v['n']);
    $grund .= $v['gruende'] ? ' · ' . implode(', ', $v['gruende']) : '';
    $melden = with_lock('sperrliste', function () use ($ip, $grund, $min, $v) {
        $L = fw_sperrliste();
        $now = time();
        $k = fw_key($ip);
        if (isset($L['auto'][$k]) && (int)$L['auto'][$k]['bis'] > $now) return null;   // schon gesperrt: nichts schreiben
        foreach ($L['auto'] as $kk => $a) if ((int)($a['bis'] ?? 0) < $now - 86400) unset($L['auto'][$kk]);
        $L['auto'][$k] = ['ip' => $k, 'grund' => mb_substr($grund, 0, 160), 'bis' => $now + 60 * $min, 'n' => max((int)($L['auto'][$k]['n'] ?? 0), $v['n']) + 1, 't' => now()];
        if (count($L['auto']) > 5000) $L['auto'] = array_slice($L['auto'], -5000, null, true);
        // Protokoll/Benachrichtigung höchstens einmal je Minute (bei vielen Adressen gesammelt)
        $m = $L['meldung'];
        $mehr = (int)($m['n'] ?? 0);
        if ((int)($m['t'] ?? 0) > $now - 60) { $L['meldung'] = ['t' => (int)$m['t'], 'n' => $mehr + 1]; $mehr = -1; }
        else $L['meldung'] = ['t' => $now, 'n' => 0];
        store_write('sperrliste', $L);
        return $mehr;
    });
    if ($melden === null) return;
    if ($ip === client_ip()) abwehr_melden('sperre', $grund);
    else abwehr_schreiben([['a' => 'sperre', 'ip' => $ip, 'q' => '', 'x' => $grund, 'n' => 1, 'u' => '', 'ua' => '']]);
    if (empty($v['fest']) || !empty($v['merken'])) abwehr_lernen($ip, $grund);
    $text = 'Adresse ' . fw_key($ip) . ' automatisch gesperrt (' . $grund . ', ' . fw_dauer($min) . ')';
    if (!empty($v['melden'])) notify('sicherheit', $text);
    if ($melden >= 0) audit('security', $text . ($melden ? " – seit der letzten Meldung {$melden} weitere Adresse(n) gesperrt" : ''), [], ['username' => 'firewall', 'name' => 'Firewall', 'role' => '', 'ip' => $ip, 'still' => true]);
}
function fw_dauer(int $min): string
{
    return $min >= 1440 ? intdiv($min, 1440) . ' Tag(e)' : ($min >= 120 && $min % 60 === 0 ? intdiv($min, 60) . ' Stunden' : $min . ' Minuten');
}
/* Angeklickter Link oder Bild in einer E-Mail? Dahinter steht vielleicht nur der Empfänger. Für ihn gelten immer nur die eingestellten
   Werte (FW_FEST), und er wird nicht gemerkt – sonst sperrte eine E-Mail ihn immer länger aus */
const FW_FEST = ['gruende' => [], 'n' => 0, 'fest' => true];
function fw_opfer(): bool
{
    return strtolower((string)($_SERVER['HTTP_SEC_FETCH_MODE'] ?? '')) === 'navigate'
        || (in_array($_SERVER['REQUEST_METHOD'] ?? '', ['GET', 'HEAD'], true) && abwehr_mailprogramm((string)($_SERVER['HTTP_USER_AGENT'] ?? '')));
}
/* Treffer zählen und bei genügend sperren. $art: Ereignisart der Abwehrzentrale (lib/abwehr.php) */
function fw_treffer(string $ip, string $art, string $grund): void
{
    abwehr_melden($art, $grund);
    if (fw_erlaubt($ip) || fw_fremd() || fw_mitarbeiter()) return;   // fremde Seite oder angemeldeter Mitarbeiter: nicht zählen
    // Fallen auch sonst mit den eingestellten Werten, aber gemerkt: Dort suchen Scanner nach Schwachstellen, und aus ihnen soll die Abwehr lernen
    $opfer = fw_opfer();
    $v = $opfer || $art === 'falle' ? ['schwelle' => max(1, (int)fw()['treffer']), 'merken' => !$opfer] + FW_FEST : abwehr_verdacht($ip);
    abwehr_kurz_warten('fw_zaehler', function () use ($ip, $art, $grund, $v, $opfer) {
        if (fw_zaehlen($ip, 'h', FW_FENSTER, $opfer ? 1 : ABWEHR_GEWICHT[$art] ?? 1) >= $v['schwelle']) fw_auto_sperren($ip, $grund, $v);
    });
}

/* Live-Verkehr: Ringpuffer der letzten Anfragen. Parameter mit Schlüsseln/Tokens werden unkenntlich gemacht. */
function fw_verkehr(array $e): void
{
    try {
        $mal = (int)($e['n'] ?? 1);
        $q = (string)($_SERVER['QUERY_STRING'] ?? '');
        $q = preg_replace('/(^|&)(t|token|k|key|code|sig|z)=[^&]*/i', '$1$2=…', $q);
        $ip = client_ip();
        $u = fw_mitarbeiter() ? ($GLOBALS['ME'] ?? null) : null;
        $row = ['t' => time(), 'ip' => $ip, 'm' => substr((string)($_SERVER['REQUEST_METHOD'] ?? ''), 0, 7), 'q' => mb_substr((string)$q, 0, 160),
                'st' => (int)($e['st'] ?? http_response_code()), 'why' => mb_substr((string)($e['why'] ?? ''), 0, 120),
                'ua' => mb_substr((string)($_SERVER['HTTP_USER_AGENT'] ?? ''), 0, 120), 'u' => $u ? $u['username'] : ''];
        if (function_exists('geo_country') && ($cc = @geo_country($ip))) $row['cc'] = $cc;
        if ($mal > 1) $row['n'] = $mal;
        abwehr_kurz_warten('verkehr', fn() => with_lock('verkehr', function () use ($row, $mal) {
            $v = store_read('verkehr') ?? [];
            // gleiche gesperrte Adresse innerhalb einer Minute: nur zählen statt jede Anfrage einzeln speichern
            $hit = null;
            if ($row['why'] !== '') for ($i = count($v) - 1; $i >= max(0, count($v) - 30); $i--) {
                if ($v[$i]['t'] < $row['t'] - 60) break;
                if ($v[$i]['ip'] === $row['ip'] && $v[$i]['why'] === $row['why']) { $hit = $i; break; }
            }
            if ($hit !== null) { $v[$hit]['n'] = (int)($v[$hit]['n'] ?? 1) + $mal; $v[$hit]['t'] = $row['t']; }
            else $v[] = $row;
            if (count($v) > FW_VERKEHR_MAX) $v = array_slice($v, -FW_VERKEHR_MAX);
            store_write('verkehr', $v);
        }));
    } catch (Throwable $ex) { error_log('[wochenangebot] verkehr: ' . $ex->getMessage()); }
}

/* Vor jeder Aktion */
function fw_guard(string $action): void
{
    $ip = client_ip();
    if ($action === 'waf_probe') return;   // Falle: eigene Aktion
    // Angemeldete Mitarbeiter kommen trotz Sperre der Adresse durch (z. B. Büro über eine fremde Seite gesperrt) – sie können
    // die Sperre so selbst aufheben; ihre Anmeldung prüft Passwort, Zwei-Faktor und ggf. die IP-Freigabe weiterhin
    if (!fw_erlaubt($ip) && !fw_mitarbeiter() && ($grund = fw_gesperrt($ip)) !== null) {
        abwehr_melden('abgewiesen', $grund);
        // Eine Flut von einer gesperrten Adresse kostet keinen Schreibvorgang je Anfrage: gesammelt eintragen
        if ($n = abwehr_buendeln('verkehr|' . fw_key($ip) . '|' . $grund)) fw_verkehr(['st' => 403, 'why' => 'Gesperrt: ' . $grund, 'n' => $n]);
        header('Retry-After: 600');
        fail('Der Zugriff von Ihrer Internetadresse ist vorübergehend gesperrt.', 403);
    }
    $F = fw();
    if ($F['waf'] !== 'aus' && ($gruppe = fw_angriff()) !== null) {
        // „nie sperren“ und interne Adressen: durchlassen, aber festhalten – ein befallener Rechner im Büro soll auffallen
        $block = $F['waf'] === 'sperren' && !fw_erlaubt($ip);
        fw_verkehr(['st' => $block ? 403 : 0, 'why' => 'Firewall: ' . $gruppe . ($block ? '' : ' (nur protokolliert)')]);
        fw_treffer($ip, $gruppe === 'Angriffswerkzeug' ? 'werkzeug' : 'muster', $gruppe);
        if ($block) fail('Die Anfrage wurde von der Firewall abgewiesen.', 403);
    }
    // Köder (lib/abwehr.php): Funktionen, die es hier nie gab – die Antwort bleibt die jeder unbekannten Aktion
    if ($F['waf'] !== 'aus' && !isset(AKTIONEN[$action]) && !fw_erlaubt($ip) && abwehr_koeder($action)) {
        fw_verkehr(['st' => 404, 'why' => 'Falle: Funktion ' . abwehr_aktion_text($action)]);
        fw_treffer($ip, 'koeder', 'Köder ' . abwehr_aktion_text($action));
        return;   // schon gezählt, nicht noch einmal als fehlerhafte Anfrage
    }
    register_shutdown_function('fw_nachher', $action);
}
/* Nach jeder Aktion: Fehlerbremse, Anmeldungen und Mitschnitt im Live-Verkehr */
const FW_ANMELDUNG = ['login', 'login_2fa', 'kunde_login', 'passkey_login'];
function fw_nachher(string $action): void
{
    try {
        $st = (int)http_response_code();
        $F = fw();
        $ip = client_ip();
        // 410: unbekannte Funktion auf der Kundenseite (bekannte ruft auch ein alter Reiter des früheren Eingabebereichs noch auf)
        $fehler = (in_array($st, [400, 404, 405, 415], true) || ($st === 410 && !isset(AKTIONEN[$action]))) && !fw_mitarbeiter();
        $grenze = abwehr_fehlergrenze((int)$F['fehlerLimit']);
        if ($fehler && $grenze > 0 && !fw_erlaubt($ip) && !fw_fremd()) abwehr_kurz_warten('fw_zaehler', function () use ($ip, $grenze) {
            if (fw_zaehlen($ip, 'e', FW_FEHLER_FENSTER) >= $grenze) fw_auto_sperren($ip, 'zu viele fehlerhafte Anfragen', fw_opfer() ? FW_FEST : ['gruende' => []] + abwehr_verdacht($ip));
        });
        if (in_array($action, FW_ANMELDUNG, true)) {
            // Versuche während der Anmeldebremse (429) gesammelt eintragen – sonst schreibt jede Anfrage einer Flut
            $n = $st === 429 ? abwehr_buendeln('anmeldung|' . fw_key($ip)) : 1;
            if ($n) fw_verkehr(['st' => $st, 'why' => $st === 200 ? 'Anmeldung' : 'Anmeldung fehlgeschlagen', 'n' => $n]);
        }
        elseif ((int)$F['mitschnittBis'] > time() || $fehler) fw_verkehr(['st' => $st, 'why' => $fehler ? 'Fehlerhafte Anfrage' : '']);
    } catch (Throwable $ex) { error_log('[wochenangebot] firewall: ' . $ex->getMessage()); }
}

/* Falle: typische Pfade von Angriffswerkzeugen (wp-login.php, .env, phpMyAdmin …) leitet Caddy hierher */
function fw_falle(): void
{
    $ip = client_ip();
    $p = mb_substr(preg_replace('/[^\x20-\x7e]/', '', (string)($_GET['p'] ?? '')), 0, 80);
    if (fw_erlaubt($ip)) abwehr_melden('falle', 'Suche nach Schwachstellen (' . ($p !== '' ? $p : 'Pfad') . ')');   // nie sperren, aber festhalten
    elseif (($grund = fw_gesperrt($ip)) !== null) abwehr_melden('abgewiesen', $grund);   // schon gesperrt: nur zählen, sonst gälte das 404 als „Ungültige Anfrage“
    else {
        fw_verkehr(['st' => 404, 'why' => 'Falle: ' . ($p !== '' ? $p : 'unbekannter Pfad')]);
        fw_treffer($ip, 'falle', 'Suche nach Schwachstellen (' . ($p !== '' ? $p : 'Pfad') . ')');
    }
    http_response_code(404);
    header('Content-Type: text/plain; charset=utf-8');
    header('Cache-Control: no-store');
    echo 'Nicht gefunden.';
    exit;
}

/* Bedrohungsliste herunterladen und prüfen (nur öffentliche Netze, keine eigenen/freigegebenen Adressen).
   Wie die übrigen Abrufe nach außen (geo.php): Gesamtfrist je Quelle, Mengengrenze, höchstens eine Weiterleitung. Ersetzt
   wird die gespeicherte Liste nur, wenn alle Quellen geantwortet haben und das Ergebnis plausibel vollständig ist – sonst
   wäre die Teilmenge einer Quelle still der neue Stand (abruf_vollstaendig). */
function fw_feed_laden(): array
{
    $ctx = stream_context_create(['http' => ['timeout' => 30, 'user_agent' => 'Wochenangebot', 'follow_location' => 1, 'max_redirects' => 1], 'ssl' => ['verify_peer' => true]]);
    $netze = [];
    $ok = 0;
    foreach (FW_FEED_QUELLEN as $url) {
        $t = abruf_text($url, $ctx, microtime(true) + FW_FEED_FRIST, 2000000);
        if ($t === false) continue;
        $ok++;
        foreach (preg_split('/\R/', $t) as $z) {
            $c = trim(explode(';', $z, 2)[0]);
            if ($c === '' || !valid_cidr($c) || strpos($c, '/') === false) continue;
            [$net, $bits] = explode('/', $c);
            if ((int)$bits < (strpos($net, ':') !== false ? 19 : 8)) continue;   // unplausibel große Netze nie übernehmen
            if (filter_var($net, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE) === false) continue;
            $netze[] = $c;
        }
    }
    if ($ok < count(FW_FEED_QUELLEN)) throw new RuntimeException('Die Bedrohungsliste konnte nicht vollständig geladen werden.');
    if (!abruf_vollstaendig(count($netze), 50, fw_feed_info()['anzahl'] ?? null)) throw new RuntimeException('Die Bedrohungsliste ist unvollständig.');
    return fw_feed_speichern($netze, 'Spamhaus DROP');
}
/* Bedrohungsliste vor einem gesperrten Abschnitt holen (fw_save, fw_import, fw_vorlage_anwenden). Der Abruf gehört nie in
   ein with_lock: im SQLite-Betrieb ist das eine bereichsweite Transaktion, und bis zu 2 × 30 s Netzwartezeit darin würden
   jeden anderen Schreiber des Bereichs nach PRAGMA busy_timeout abweisen. Fehler bleiben hier stumm – der gesperrte
   Abschnitt entscheidet an fw_feed_info(), was daraus folgt (Befund 22.11.2026). */
function fw_feed_vorladen(bool $gewuenscht): void
{
    if (!$gewuenscht || fw_feed_info()) return;
    try { fw_feed_laden(); } catch (Throwable $e) { error_log('[wochenangebot] bedrohungsliste: ' . $e->getMessage()); }
}
function fw_feed_speichern(array $netze, string $quelle): array
{
    $S = sec();
    $eigen = array_merge((array)$S['adminIps'], (array)fw()['erlaubt'], [client_ip()]);
    $netze = array_values(array_unique(array_filter($netze, function ($c) use ($eigen) {
        $net = explode('/', $c)[0];
        foreach ($eigen as $e) if ($e !== '' && (ip_in(explode('/', $e)[0], $c) || ip_in($net, $e))) return false;   // nie sich selbst sperren
        return true;
    })));
    $d = ['quelle' => $quelle, 'stand' => now(), 'anzahl' => count($netze), 'netze' => array_slice($netze, 0, 50000)];
    store_write('bedrohungsliste', $d + fw_feed_index($d['netze']));
    return ['quelle' => $quelle, 'stand' => $d['stand'], 'anzahl' => $d['anzahl']];
}
/* Schneller Index der Bedrohungsliste für die Prüfung vor jeder Anfrage: IPv4 als sortierte, zusammengefasste Bereiche
   (gepackt: Anfang/Ende je 4 Byte, base64) für eine binäre Suche; IPv6 (wenige Netze) als Liste. Steht im selben Dokument
   wie die Liste (zusätzliche Felder v4/v6/n4): Schreibt eine ältere Version die Liste neu, fehlt der Index und wird neu
   gebaut – er kann nie zu einer anderen Liste gehören. Ältere Versionen ignorieren die Felder. */
function fw_feed_index(array $netze): array
{
    $r = []; $v6 = [];
    foreach ($netze as $c) {
        $p = explode('/', (string)$c, 2);
        if (strpos($p[0], ':') !== false) { $v6[] = $c; continue; }
        $a = ip2long($p[0]);
        if ($a === false) continue;
        $bits = isset($p[1]) ? max(0, min(32, (int)$p[1])) : 32;
        $mask = $bits === 0 ? 0 : ((0xFFFFFFFF << (32 - $bits)) & 0xFFFFFFFF);
        $start = $a & $mask;
        $r[] = [$start, $start | (~$mask & 0xFFFFFFFF)];
    }
    usort($r, fn($x, $y) => $x[0] <=> $y[0]);
    $m = [];
    foreach ($r as [$a, $b]) {
        $k = count($m) - 1;
        if ($k >= 0 && $a <= $m[$k][1] + 1) $m[$k][1] = max($m[$k][1], $b); else $m[] = [$a, $b];
    }
    $bin = '';
    foreach ($m as [$a, $b]) $bin .= pack('NN', $a, $b);
    return ['v4' => base64_encode($bin), 'v6' => $v6, 'n4' => count($m)];
}
/* Steht die Adresse auf der Bedrohungsliste? Mit Index binäre Suche; ohne Index (Liste einer älteren Version) wie bisher */
function fw_feed_trifft(string $ip): bool
{
    $x = store_read('bedrohungsliste');
    if (!is_array($x) || empty($x['netze'])) return false;
    if (!isset($x['v4'])) {
        // Liste ohne Index (von einer älteren Version geladen): einmal nachbauen, bis dahin wie bisher prüfen
        // (scheitert das Speichern, höchstens einmal je Minute erneut versuchen)
        $merk = rtrim(sys_get_temp_dir(), '/') . '/wa-bl-index-' . substr(hash('sha256', (string)($GLOBALS['DATA'] ?? '')), 0, 12);
        if (@filemtime($merk) > time() - 60) return ip_allowed($ip, (array)$x['netze']);
        try {
            with_lock('bedrohungsliste', function () {
                $f = store_read('bedrohungsliste');
                if (is_array($f) && !empty($f['netze']) && !isset($f['v4'])) store_write('bedrohungsliste', $f + fw_feed_index((array)$f['netze']));
            });
        } catch (Throwable $e) { @touch($merk); error_log('[wochenangebot] bedrohungsliste-index: ' . $e->getMessage()); }
        return ip_allowed($ip, (array)$x['netze']);
    }
    if (strpos($ip, ':') !== false) return !empty($x['v6']) && ip_allowed($ip, (array)$x['v6']);
    $a = ip2long($ip);
    $bin = base64_decode((string)$x['v4'], true);
    if ($a === false || !is_string($bin) || $bin === '') return false;
    $lo = 0; $hi = intdiv(strlen($bin), 8) - 1;
    while ($lo <= $hi) {
        $mid = ($lo + $hi) >> 1;
        $s = unpack('N', $bin, $mid * 8)[1]; $e = unpack('N', $bin, $mid * 8 + 4)[1];
        if ($a < $s) $hi = $mid - 1; elseif ($a > $e) $lo = $mid + 1; else return true;
    }
    return false;
}
function fw_feed_info(): ?array
{
    $f = store_read('bedrohungsliste');
    return $f ? ['quelle' => $f['quelle'] ?? '', 'stand' => $f['stand'] ?? null, 'anzahl' => (int)($f['anzahl'] ?? 0)] : null;
}
/* Bedrohungsliste eingeschaltet, aber noch nie oder vor über einem Tag geladen (Auffrischen: fw_feed_auffrischen) */
function fw_feed_veraltet(): bool
{
    if (empty(fw()['feed'])) return false;
    $f = fw_feed_info();
    return !$f || strtotime((string)$f['stand']) < time() - 86400;
}

/* Einstellungen prüfen (Firewall) */
function fw_clean(array $b, array $old): array
{
    $waf = (string)($b['waf'] ?? $old['waf']);
    if (!isset(FW_WAF_MODI[$waf])) throw new InvalidArgumentException('Unbekannte Firewall-Einstellung.');
    $min = (int)($b['sperrMinuten'] ?? $old['sperrMinuten']);
    if (!in_array($min, FW_SPERR_MINUTEN, true)) throw new InvalidArgumentException('Ungültige Sperrdauer.');
    $erlaubt = [];
    foreach (array_slice(is_array($b['erlaubt'] ?? null) ? $b['erlaubt'] : (array)$old['erlaubt'], 0, 50) as $c) {
        $c = trim((string)$c);
        if ($c === '') continue;
        if (!valid_cidr($c)) throw new InvalidArgumentException("„{$c}“ ist keine gültige IP-Adresse oder kein gültiger Bereich.");
        $erlaubt[] = $c;
    }
    $mit = array_key_exists('mitschnittMinuten', $b) ? (int)$b['mitschnittMinuten'] : null;
    if ($mit !== null && !in_array($mit, [0, 15, 60], true)) throw new InvalidArgumentException('Ungültige Dauer für den Mitschnitt.');
    return ['waf' => $waf, 'autoSperre' => (bool)($b['autoSperre'] ?? $old['autoSperre']),
            'treffer' => max(1, min(50, (int)($b['treffer'] ?? $old['treffer']))), 'sperrMinuten' => $min,
            'fehlerLimit' => max(0, min(500, (int)($b['fehlerLimit'] ?? $old['fehlerLimit']))),
            'feed' => (bool)($b['feed'] ?? $old['feed']), 'lernen' => (bool)($b['lernen'] ?? $old['lernen']),
            'mitschnittBis' => $mit === null ? (int)$old['mitschnittBis'] : ($mit ? time() + 60 * $mit : 0),
            'erlaubt' => $erlaubt];
}

/* Vorlagen für die Sicherheitseinstellungen (Sicherheit + Firewall). Nicht enthalten: Listen (Adressen, Länder). */
const FW_VORLAGEN = [
    'standard' => ['label' => 'Standard', 'text' => 'Ausgewogen für den Alltag: Firewall weist Angriffe ab, automatische Sperre nach 5 Treffern für 1 Stunde, Zwei-Faktor für Administratoren.',
        'sec' => ['twofa' => 'admins', 'pwMin' => 10, 'pwComplex' => false, 'idleMinutes' => 480, 'lockAfter' => 10, 'lockMinutes' => 15],
        'fw' => ['waf' => 'sperren', 'autoSperre' => true, 'treffer' => 5, 'sperrMinuten' => 60, 'fehlerLimit' => 30]],
    'streng' => ['label' => 'Streng', 'text' => 'Mehr Schutz: Zwei-Faktor für alle, längere Passwörter mit Datenleck-Prüfung, kürzere Sitzungen, Sperre nach 3 Treffern für einen Tag, Bedrohungsliste an.',
        'sec' => ['twofa' => 'all', 'pwMin' => 12, 'pwComplex' => true, 'pwLeak' => true, 'idleMinutes' => 60, 'lockAfter' => 5, 'lockMinutes' => 60],
        'fw' => ['waf' => 'sperren', 'autoSperre' => true, 'treffer' => 3, 'sperrMinuten' => 1440, 'fehlerLimit' => 20, 'feed' => true]],
    'notfall' => ['label' => 'Notfall (laufender Angriff)', 'text' => 'Für akute Angriffe: Sperre schon nach dem ersten Treffer für 7 Tage, sehr kurze Sitzungen, Mitschnitt aller Anfragen für 60 Minuten. Tipp: vorher die Büro-Adresse unter „nie sperren“ eintragen.',
        'sec' => ['twofa' => 'all', 'pwMin' => 12, 'pwComplex' => true, 'pwLeak' => true, 'idleMinutes' => 30, 'lockAfter' => 3, 'lockMinutes' => 240],
        'fw' => ['waf' => 'sperren', 'autoSperre' => true, 'treffer' => 1, 'sperrMinuten' => 10080, 'fehlerLimit' => 10, 'feed' => true, 'mitschnittMinuten' => 60]],
];

/* Vorlage anwenden (Aktion fw_vorlage, Notfallmodus lib/notfall.php): Sicherheits- und Firewall-Einstellungen speichern.
   $notfall = true: fehlt dem Auslösenden selbst der zweite Faktor, bleibt die Zwei-Faktor-Pflicht unverändert, statt abzubrechen
   (ein Notfall darf daran nicht scheitern). Liefert neue Einstellungen, Namen und Hinweistext für das Protokoll. */
function fw_vorlage_anwenden(string $k, array $me, bool $notfall = false): array
{
    $V = FW_VORLAGEN[$k] ?? null;
    if (!$V) throw new InvalidArgumentException('Unbekannte Vorlage.');
    fw_feed_vorladen(!empty($V['fw']['feed']));   // Netzabruf vor die Sperre, nie in sie hinein
    // Lesen, Prüfen und Schreiben beider Dokumente unter ihrer Sperre, immer in derselben Reihenfolge (erst sicherheit, dann
    // firewall): sonst schreibt dieser Weg eine gleichzeitige Härtung (z. B. deploy/ip-freigabe-aus.php) still wieder zurück.
    [$newS, $newF, $hinweis] = with_lock('sicherheit', function () use ($V, $me, $notfall) {
        return with_lock('firewall', function () use ($V, $me, $notfall) {
            $GLOBALS['SEC'] = null; $GLOBALS['FWS'] = null;   // Stand unter der Sperre frisch lesen, nicht aus dem Zwischenspeicher
            $oldS = sec();
            $hinweis = '';
            try { $newS = sec_clean(array_merge($oldS, $V['sec']), $oldS, $me); }
            catch (InvalidArgumentException $e) {
                if (!$notfall) throw $e;
                $newS = sec_clean(array_merge($oldS, array_diff_key($V['sec'], ['twofa' => 1])), $oldS, $me);
                $hinweis = ' (Zwei-Faktor-Pflicht unverändert: eigener Zugang ohne zweiten Faktor)';
            }
            $newF = fw_clean($V['fw'], fw());
            if ($newF['feed'] && !fw_feed_info()) $newF['feed'] = false;   // ohne Verbindung: Vorlage trotzdem anwenden
            store_write('sicherheit', $newS); $GLOBALS['SEC'] = $newS;
            store_write('firewall', $newF); $GLOBALS['FWS'] = $newF;
            return [$newS, $newF, $hinweis];
        });
    });
    if (!empty($V['fw']['feed']) && !$newF['feed']) $hinweis .= ' (Bedrohungsliste nicht erreichbar – aus)';
    return ['sec' => $newS, 'fw' => $newF, 'label' => $V['label'], 'hinweis' => $hinweis];
}

/* Übersicht für die Ansicht „Schutz“ */
function fw_status(string $filter = ''): array
{
    $now = time();
    $L = fw_sperrliste();
    $auto = array_values(array_filter($L['auto'], fn($a) => (int)($a['bis'] ?? 0) > $now));
    usort($auto, fn($a, $b) => strcmp((string)$b['t'], (string)$a['t']));
    $manuell = array_values(array_filter($L['manuell'], fn($e) => !(int)($e['bis'] ?? 0) || (int)$e['bis'] > $now));
    $z = fw_zahlen(86400);
    $F = fw();
    return ['fw' => $F, 'modi' => FW_WAF_MODI, 'sperrMinuten' => FW_SPERR_MINUTEN, 'vorlagen' => array_map(fn($x) => ['label' => $x['label'], 'text' => $x['text'], 'werte' => ['sec' => $x['sec'], 'fw' => $x['fw']]], FW_VORLAGEN),
            'zahlen' => ['angriffe' => $z['angriffe'], 'abgewiesen' => $z['abgewiesen'], 'anmeldungFehl' => $z['anmeldungFehl'], 'gesperrteAdressen' => count($auto) + count($manuell)],
            'manuell' => $manuell, 'auto' => array_slice($auto, 0, 300), 'autoGesamt' => count($auto), 'feed' => fw_feed_info(),
            'meineIp' => client_ip(), 'mitschnitt' => (int)$F['mitschnittBis'] > $now ? (int)$F['mitschnittBis'] : 0,
            'verkehr' => fw_verkehr_liste($filter, 0)];
}
/* Live-Verkehr beider Seiten (Mitarbeiterseite ab Trennstufe 5: eigener Ringpuffer innen und der der Kundenseite), zeitlich sortiert */
function fw_verkehr_alle(): array
{
    $v = store_read('verkehr') ?? [];
    if ($k = store_aussen_lesen('verkehr')) {
        $v = array_merge($v, $k);
        usort($v, fn($a, $b) => (int)($a['t'] ?? 0) <=> (int)($b['t'] ?? 0));
    }
    return $v;
}
/* Zahlen für einen Zeitraum (Sekunden; Lagebild 24 h, Wochenbericht 7 Tage), auf volle Stunden gerundet */
function fw_zahlen(int $sekunden): array
{
    $out = ['angriffe' => 0, 'abgewiesen' => 0, 'anmeldungFehl' => 0];
    foreach (fw_je_stunde(time() - $sekunden) as $h) foreach ($out as $k => $n) $out[$k] = $n + $h[$k];
    return $out;
}
/* Je voller Stunde ab $ab: Angriffsmuster, abgewiesene Anfragen, fehlgeschlagene Anmeldungen. Maßgeblich sind die Stundenzähler der
   Abwehrzentrale – der Live-Verkehr fasst nur FW_VERKEHR_MAX Einträge und wird bei einem Angriff oder im Mitschnitt in Minuten
   überschrieben. Er zählt nur, wo er mehr weiß: in Stunden vor der ersten Aufzeichnung der Zähler. */
function fw_je_stunde(int $ab): array
{
    $leer = ['angriffe' => 0, 'abgewiesen' => 0, 'anmeldungFehl' => 0];
    $ring = []; $zahl = [];
    foreach (fw_verkehr_alle() as $e) {
        $t = (int)($e['t'] ?? 0);
        if ($t <= $ab) continue;
        $w = (string)($e['why'] ?? '');
        $k = strpos($w, 'Firewall:') === 0 || strpos($w, 'Falle:') === 0 ? 'angriffe' : (strpos($w, 'Gesperrt:') === 0 ? 'abgewiesen' : ($w === 'Anmeldung fehlgeschlagen' ? 'anmeldungFehl' : ''));
        if ($k === '') continue;
        $h = intdiv($t, 3600) * 3600;
        $ring[$h] ??= $leer;
        $ring[$h][$k] += (int)($e['n'] ?? 1);
    }
    foreach (abwehr_stunden($ab) as $h => $arten) $zahl[$h] = ['angriffe' => abwehr_summe($arten, 'angriff'), 'abgewiesen' => (int)($arten['abgewiesen'] ?? 0), 'anmeldungFehl' => (int)($arten['anmeldung'] ?? 0)];
    $out = [];
    foreach (array_unique([...array_keys($ring), ...array_keys($zahl)]) as $h) foreach ($leer as $k => $_) $out[$h][$k] = max($ring[$h][$k] ?? 0, $zahl[$h][$k] ?? 0);
    return $out;
}
/* Verlauf der letzten 24 Stunden je Stunde (älteste zuerst, letzte = laufende Stunde): Angriffsmuster und abgewiesene
   Anfragen gesperrter Adressen – für das Lagebild (Modul Sicherheit) */
function fw_stunden(): array
{
    // volle Uhrstunden wie die Beschriftung im Lagebild (volle UTC-Stunden sind zugleich volle Stunden deutscher Zeit)
    $ab = intdiv(time(), 3600) * 3600 - 23 * 3600;
    $je = fw_je_stunde($ab - 1);
    $out = [];
    for ($i = 0; $i < 24; $i++) $out[] = ['angriffe' => $je[$ab + $i * 3600]['angriffe'] ?? 0, 'abgewiesen' => $je[$ab + $i * 3600]['abgewiesen'] ?? 0];
    return $out;
}
function fw_verkehr_liste(string $filter, int $seit): array
{
    $v = array_reverse(fw_verkehr_alle());
    $out = [];
    foreach ($v as $e) {
        if ($seit && (int)$e['t'] <= $seit) break;
        $w = (string)($e['why'] ?? '');
        if ($filter === 'gesperrt' && strpos($w, 'Gesperrt:') !== 0 && strpos($w, 'Firewall:') !== 0 && strpos($w, 'Falle:') !== 0) continue;
        if ($filter === 'anmeldung' && strpos($w, 'Anmeldung') !== 0) continue;
        if ($filter === 'fehler' && (int)$e['st'] < 400) continue;
        $out[] = $e;
        if (count($out) >= 200) break;
    }
    return $out;
}
