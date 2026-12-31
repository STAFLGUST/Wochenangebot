<?php
declare(strict_types=1);
/* Benachrichtigungen an Mitarbeiter (E-Mail): welche Ereignisse an wen gehen, legt der Administrator fest.
   Ereignisse werden während der Anfrage vorgemerkt und erst nach der Antwort versendet (nach dem Speichern;
   bei einem Abbruch mit Rücksetzen verworfen). Häufige Ereignisse werden gebündelt (Pause je Ereignis). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Reihenfolge = Anzeige. 'fest': Empfänger gehören zur Bestellfunktion (an, solange sie eingeschaltet ist).
   'pause': Mindestabstand zwischen zwei E-Mails in Sekunden; dazwischen wird nur gezählt.
   'ersatz': ohne eigene Empfänger geht die E-Mail an die Antwortadresse des Postfachs (sonst den Absender);
   ohne gespeicherte Einstellung ist das Ereignis dann an (bisheriges Verhalten).
   'manuell': nur auf Knopfdruck (immer bereit, kein Schalter; versendet von der jeweiligen Aktion). */
const NOTIFY_EVENTS = [
    'bestellung' => ['label' => 'Neuer Bestellwunsch', 'text' => 'Ein angemeldeter Kunde sendet einen Bestellwunsch über das Portal (mit allen Positionen).', 'fest' => true, 'pause' => 0],
    'sicherheit' => ['label' => 'Sicherheitsereignisse', 'text' => 'Anmeldesperre nach Fehlversuchen, Administrator-Anmeldung von neuem Gerät, Passwort in Datenleck, Änderungen an Nutzern und Rollen, Zwei-Faktor, Sicherheitseinstellungen, Wartungsmodus. Automatisch gesperrte Adressen gesammelt einmal am Tag.', 'fest' => false, 'pause' => 600],
    'einkauf' => ['label' => 'Einkaufsbedarf', 'text' => 'Fehlmengen aus offenen Bestellwünschen – auf Knopfdruck im Bereich „Einkauf“ (Bearbeiter und Administratoren).', 'fest' => false, 'pause' => 0, 'manuell' => true],
    'mhd' => ['label' => 'MHD-Liste an den Verkauf', 'text' => 'Artikel mit MHD in den nächsten 14 Tagen (oder abgelaufen) – auf Knopfdruck im Bestand („MHD an Verkauf“), als Bild in der E-Mail und Excel-Datei im Anhang.', 'fest' => false, 'pause' => 0, 'manuell' => true],
    'abmeldung' => ['label' => 'Abmeldung vom Wochenangebot', 'text' => 'Ein Kunde bestellt das Wochenangebot per E-Mail ab oder wieder an.', 'fest' => false, 'pause' => 0, 'ersatz' => true],
];
const NOTIFY_MAX_TO = 5;
/* Protokoll-Vorgänge, die als Ereignis gemeldet werden */
const NOTIFY_AUDIT = ['security' => 'sicherheit', 'geraet_neu' => 'sicherheit', 'twofa' => 'sicherheit', 'user' => 'sicherheit', 'wartung' => 'sicherheit', 'setup' => 'sicherheit',
    'protokoll_pruefung' => 'sicherheit'];   // Ergebnis der täglichen Protokoll-Prüfung auf dem Server (deploy/protokoll-pruefen.sh)
/* (Abmeldungen haben eine eigene, ausführlichere E-Mail: abmelde_melden() in kundenmail.php) */

/* Gespeicherte Einstellungen: ['events' => [ereignis => ['on' => bool, 'to' => [...]]], 'updatedAt', 'updatedBy'].
   Die Empfänger der Bestellwünsche liegen weiterhin bei der Bestellfunktion (Dokument „bestellung“). */
function notify_settings(): array
{
    // Kundenseite ab Trennstufe 2: Einstellungen sind intern – dann Vorgaben (der Postausgang entscheidet mit den echten)
    $d = store_sichtbar('benachrichtigungen') ? store_read('benachrichtigungen') : null;
    $ord = order_settings();
    $ev = [];
    foreach (NOTIFY_EVENTS as $k => $def) {
        if ($def['fest']) { $ev[$k] = ['on' => $ord['enabled'], 'to' => $ord['to']]; continue; }
        $e = is_array($d['events'][$k] ?? null) ? $d['events'][$k] : null;
        if ($e === null) { $ev[$k] = ['on' => !empty($def['ersatz']) || !empty($def['manuell']), 'to' => []]; continue; }
        $ev[$k] = ['on' => !empty($e['on']) || !empty($def['manuell']), 'to' => array_values(array_filter((array)($e['to'] ?? []), 'is_string'))];
    }
    return ['events' => $ev, 'updatedAt' => $d['updatedAt'] ?? null, 'updatedBy' => $d['updatedBy'] ?? ''];
}
function notify_view(): array
{
    $s = notify_settings();
    $out = [];
    $cfg = mail_cfg();
    $fallback = $cfg ? ($cfg['replyTo'] ?: $cfg['from']) : '';
    foreach (NOTIFY_EVENTS as $k => $def) $out[] = ['key' => $k, 'label' => $def['label'], 'text' => $def['text'], 'fest' => $def['fest'], 'manuell' => !empty($def['manuell']), 'ersatz' => !empty($def['ersatz']) ? $fallback : null] + $s['events'][$k];
    return ['events' => $out, 'updatedAt' => $s['updatedAt'], 'updatedBy' => $s['updatedBy'], 'max' => NOTIFY_MAX_TO];
}
/* Empfänger eines Ereignisses (leer = keine E-Mail); berücksichtigt den Ersatz (Antwortadresse) */
function notify_targets(string $ev, bool $evenIfOff = false): array
{
    $e = notify_settings()['events'][$ev] ?? null;
    if (!$e || (!$e['on'] && !$evenIfOff)) return [];
    if ($e['to'] || empty(NOTIFY_EVENTS[$ev]['ersatz'])) return $e['to'];
    $cfg = mail_cfg();
    $a = $cfg ? ($cfg['replyTo'] ?: $cfg['from']) : '';
    return $a !== '' ? [$a] : [];
}
/* Empfängerliste aus Text oder Liste prüfen (Komma, Semikolon, Leerzeichen); doppelte entfernt */
function notify_parse_to($raw, string $what): array
{
    $raw = is_array($raw) ? implode(',', array_map('strval', $raw)) : (string)$raw;
    $to = [];
    foreach (preg_split('/[\s,;]+/', $raw) as $a) {
        if ($a === '') continue;
        if (filter_var($a, FILTER_VALIDATE_EMAIL) === false) fail("„" . mb_substr($a, 0, 80) . "“ ist keine gültige E-Mail-Adresse.", 422);
        $to[strtolower($a)] = $a;
    }
    $to = array_values($to);
    if (count($to) > NOTIFY_MAX_TO) fail('Höchstens ' . NOTIFY_MAX_TO . " Empfänger für {$what}.", 422);
    return $to;
}

/* Ereignis vormerken; versendet wird nach der Antwort (notify_flush) */
function notify(string $ev, string $title, array $facts = []): void
{
    if (!isset(NOTIFY_EVENTS[$ev]) || NOTIFY_EVENTS[$ev]['fest'] || !empty(NOTIFY_EVENTS[$ev]['manuell'])) return;
    if (empty($GLOBALS['notify_queue'])) {
        $GLOBALS['notify_queue'] = [];
        if (empty($GLOBALS['notify_registered'])) { $GLOBALS['notify_registered'] = true; register_shutdown_function('notify_flush'); }
    }
    if (count($GLOBALS['notify_queue']) < 20) $GLOBALS['notify_queue'][] = ['ev' => $ev, 'title' => $title, 'facts' => $facts, 't' => now()];
}
/* Aus dem Protokoll: passende Vorgänge als Ereignis melden (Wer, IP, Änderungen) */
function notify_from_audit(string $a, string $s, array $d, ?array $who): void
{
    $ev = NOTIFY_AUDIT[$a] ?? null;
    if (!$ev || !empty($who['still'])) return;   // still: nur Protokoll – der Aufrufer meldet selbst oder gesammelt (fw_auto_sperren)
    // Was nach außen geht, entscheidet dieselbe Quelle wie für Leser des Protokolls (protokoll_maskieren in lib/protokoll.php).
    // Empfänger einer Benachrichtigung haben keine geprüften Rechte, darum gilt der Leser ohne Rechte: bei Kundenvorgängen also
    // ohne IP-Adresse (die der Protokolleintrag selbst nicht speichert), ohne Namen des Kundenzugangs und ohne Änderungsliste.
    // Meldungen der Abwehrzentrale stehen im Wortlaut da: Ohne Adresse und Anlass wäre die Warnung wertlos.
    $w = is_array($who) ? $who : [];
    $e = protokoll_maskieren([['a' => $a, 's' => $s, 'r' => (string)($w['role'] ?? ''), 'ip' => (string)($w['ip'] ?? client_ip()),
                              'n' => (string)($w['name'] ?? ''), 'u' => (string)($w['username'] ?? ''), 'd' => $d]], [], true)[0];
    $ch = is_array($e['d'] ?? null) ? $e['d'] : [];
    $facts = [];
    if (($e['n'] ?? '') !== '') $facts[] = ['Durch', $e['n'] . (($e['u'] ?? '') !== '' ? " ({$e['u']})" : '')];
    if (($e['ip'] ?? '') !== '') $facts[] = ['IP-Adresse', $e['ip']];
    foreach (array_slice($ch, 0, 8) as $c) {
        if (!is_array($c)) continue;
        $f = trim((string)($c['name'] ?? '') . ' · ' . (string)($c['f'] ?? ''), ' ·');
        $facts[] = [$f !== '' ? $f : 'Änderung', trim((string)($c['from'] ?? '') . ' → ' . (string)($c['to'] ?? ''), ' →')];
    }
    if (count($ch) > 8) $facts[] = ['…', (count($ch) - 8) . ' weitere Änderungen (siehe Protokoll)'];
    notify($ev, (string)$e['s'], $facts);
}

/* Inhalt einer Benachrichtigung: [Betreff, Text, HTML] */
function notify_mail(string $ev, array $items, int $skipped, bool $test = false): array
{
    global $CFG;
    $def = NOTIFY_EVENTS[$ev];
    $first = $items[0];
    $subject = '[' . $CFG['company'] . '] ' . $def['label'] . ': ' . mb_substr($first['title'], 0, 120) . (count($items) > 1 ? ' (+' . (count($items) - 1) . ')' : '');
    $base = mail_base_url();
    $t = "Hallo,\n\n" . ($test ? "dies ist eine Test-Benachrichtigung. So sieht eine E-Mail zum Ereignis „{$def['label']}“ aus.\n" : "im Angebotsportal ist Folgendes passiert:\n");
    $h = '<p style="margin:0 0 14px;">Hallo,</p><p style="margin:0 0 14px;">' . mail_h($test ? "dies ist eine Test-Benachrichtigung. So sieht eine E-Mail zum Ereignis „{$def['label']}“ aus." : 'im Angebotsportal ist Folgendes passiert:') . '</p>';
    foreach ($items as $it) {
        $when = date('d.m.Y, H:i', strtotime($it['t'])) . ' Uhr';
        $t .= "\n" . $it['title'] . "\n" . str_pad('Zeit:', 18) . $when . "\n";
        foreach ($it['facts'] as [$k, $v]) $t .= str_pad(mb_substr($k, 0, 40) . ':', 18) . $v . "\n";
        $rows = '<tr><td style="padding:3px 12px 3px 0;color:#777777;white-space:nowrap;vertical-align:top;">Zeit</td><td style="padding:3px 0;">' . mail_h($when) . '</td></tr>';
        foreach ($it['facts'] as [$k, $v]) $rows .= '<tr><td style="padding:3px 12px 3px 0;color:#777777;vertical-align:top;">' . mail_h(mb_substr($k, 0, 40)) . '</td><td style="padding:3px 0;">' . mail_h(mb_substr((string)$v, 0, 300)) . '</td></tr>';
        $h .= '<p style="margin:16px 0 6px;font-weight:bold;">' . mail_h($it['title']) . '</p><table role="presentation" cellpadding="0" cellspacing="0" style="font-size:14px;">' . $rows . '</table>';
    }
    if ($skipped > 0) {
        $t .= "\nSeit der letzten Benachrichtigung gab es {$skipped} weitere Ereignisse dieser Art (siehe Protokoll).\n";
        $h .= '<p style="margin:16px 0 0;padding:2px 0 2px 16px;border-left:1px solid #b8151a;font-style:italic;">Seit der letzten Benachrichtigung gab es ' . $skipped . ' weitere Ereignisse dieser Art – Details im Protokoll.</p>';
    }
    $ziel = alter_zugang_aus() ? eingabe_adresse() : ($base ? $base . '/admin/' : '');   // alter Zugang stillgelegt: neuer Eingabebereich
    if ($ziel) { $t .= "\nEingabebereich: {$ziel}\n"; $h .= '<p style="margin:16px 0 0;"><a href="' . mail_h($ziel) . '" style="color:#b8151a;">Eingabebereich öffnen</a></p>'; }
    $foot = 'Automatisch erzeugt vom Angebotsportal. Einstellbar unter Verwaltung → E-Mail → Benachrichtigungen.';
    $t .= "\n" . $foot . "\n";
    return [$subject, $t, mail_layout($subject, $h, '', $foot)];
}
/* An die Empfänger eines Ereignisses senden und im Versandprotokoll vermerken; Ergebnis je Empfänger.
   $inhalt: fertige E-Mail [Betreff, Text, HTML] statt der Ereignisliste (z. B. Wochenbericht des Moduls Sicherheit). */
function notify_send(string $ev, array $to, array $items, int $skipped, bool $test, string $by, ?array $inhalt = null): array
{
    $cfg = mail_cfg_intern();   // Benachrichtigungen gehen nur an Mitarbeiter: internes Postfach
    if (!$cfg || !$to) return [];
    [$subject, $text, $html] = $inhalt ?? notify_mail($ev, $items, $skipped, $test);
    $jobs = [];
    foreach ($to as $a) $jobs[] = ['to' => $a, 'name' => '', 'subject' => $subject, 'text' => $text, 'html' => $html];
    // Benachrichtigungen gehen auch im Notfallmodus raus (nur an die eingetragenen Empfänger, lib/notfall.php)
    $GLOBALS['NOTFALL_MAIL_FREI'] = true;
    try { $res = mail_send_many($cfg, $jobs); } finally { $GLOBALS['NOTFALL_MAIL_FREI'] = false; }
    with_lock('mailversand', function () use ($jobs, $res, $by, $ev) {
        $l = store_read('mailversand') ?? [];
        foreach ($jobs as $k => $j) $l[] = ['t' => now(), 'typ' => 'benachrichtigung', 'kid' => '', 'firma' => NOTIFY_EVENTS[$ev]['label'], 'to' => $j['to'], 'ok' => !empty($res[$k]['ok']), 'error' => $res[$k]['error'] ?? '', 'by' => $by];
        store_write('mailversand', array_slice($l, -3000));
    });
    $out = [];
    foreach ($jobs as $k => $j) $out[] = ['to' => $j['to'], 'ok' => !empty($res[$k]['ok']), 'error' => $res[$k]['error'] ?? ''];
    return $out;
}
/* Nach der Antwort: vorgemerkte Ereignisse je Art bündeln, Pause beachten, versenden. Fehler nie nach außen.
   Kundenseite (WA_POSTAUSGANG=warteschlange, lib/postausgang.php): nur als Auftrag ablegen – senden darf dort nichts. */
function notify_flush(): void
{
    $q = $GLOBALS['notify_queue'] ?? [];
    $GLOBALS['notify_queue'] = [];
    if (!$q) return;
    try {
        if (!empty($GLOBALS['store_tx'])) return;   // nicht gespeichert → nichts melden
        if (postausgang_warteschlange()) {
            // Empfänger kann erst der Dienst bestimmen (Ersatzadresse aus dem Postfach); hier nur eingeschaltete Ereignisse – ab
            // Trennstufe 2 sieht die Kundenseite die Einstellungen nicht mehr (intern): dann prüft nur der Dienst (notify_targets)
            if (store_sichtbar('benachrichtigungen')) $q = array_values(array_filter($q, fn($it) => !empty(notify_settings()['events'][$it['ev']]['on'])));
            if ($q) postausgang_ablegen('benachrichtigung', ['items' => $q]);
            return;
        }
        // Mailserver nicht erreichbar: Sicherheitsereignisse holt der Dienst „postausgang“ nach, wenn es ihn gibt
        $offen = array_values(array_filter(notify_verarbeiten($q, true), fn($it) => $it['ev'] === 'sicherheit'));
        if ($offen && (int)(postausgang_stand()['t'] ?? 0) > time() - POSTAUSGANG_BEREIT) postausgang_ablegen('benachrichtigung', ['items' => $offen]);
    } catch (Throwable $e) {
        error_log('[wochenangebot] Benachrichtigung: ' . $e->getMessage());
    }
}
/* Ereignisse versenden (am Ende einer Anfrage oder im Dienst „postausgang“): je Art bündeln, Pause beachten. Liefert die Ereignisse,
   die sicher niemanden erreicht haben (Mailserver nicht erreichbar oder lehnt ab) – für sie hat die Pause nicht begonnen. */
function notify_verarbeiten(array $q, bool $nachAntwort = false): array
{
    $by = $offen = [];
    foreach ($q as $it) if (is_array($it) && isset(NOTIFY_EVENTS[$it['ev'] ?? '']) && notify_targets($it['ev'])) $by[$it['ev']][] = $it;
    if (!$by || !mail_cfg_intern()) return [];
    if ($nachAntwort && function_exists('fastcgi_finish_request')) fastcgi_finish_request();
    ignore_user_abort(true);
    foreach ($by as $ev => $items) {
        $pause = (int)NOTIFY_EVENTS[$ev]['pause'];
        [$skipped, $last] = with_lock('benachrichtigung-stand', function () use ($ev, $items, $pause) {
            $st = store_read('benachrichtigung-stand') ?? [];
            $e = is_array($st[$ev] ?? null) ? $st[$ev] : ['last' => 0, 'skipped' => 0];
            if ($pause > 0 && (int)$e['last'] > time() - $pause) {
                $e['skipped'] = (int)$e['skipped'] + count($items);
                $st[$ev] = $e; store_write('benachrichtigung-stand', $st);
                return [-1, 0];
            }
            $n = (int)$e['skipped'];
            $st[$ev] = ['last' => time(), 'skipped' => 0]; store_write('benachrichtigung-stand', $st);
            return [$n, (int)$e['last']];
        });
        if ($skipped < 0) continue;
        $res = notify_send($ev, notify_targets($ev), $items, $skipped, false, 'Benachrichtigung');
        if (!$res || array_filter($res, fn($x) => $x['ok'] || !postausgang_nicht_zugestellt($x['error']))) continue;
        with_lock('benachrichtigung-stand', function () use ($ev, $skipped, $last) {
            $st = store_read('benachrichtigung-stand') ?? [];
            $st[$ev] = ['last' => $last, 'skipped' => $skipped + (int)($st[$ev]['skipped'] ?? 0)]; store_write('benachrichtigung-stand', $st);
        });
        array_push($offen, ...$items);
    }
    return $offen;
}
