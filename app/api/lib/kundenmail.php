<?php
declare(strict_types=1);
/* E-Mails an Kunden, Abmelden, Bestellwunsch-Vorlagen, Einmal-Links, Versand. Gehört dem Modul Angebot (regeln/module.toml);
   das Modul Versand sendet darüber. Wochen-Mail optional „mit Preisänderung“ (Inhaber 20.11.2026, mail_preis_wahl): Links mit
   vergleich=vorwoche (Darstellung „nur Pfeil“: vergleich=pfeil), je Angebot die Übersicht der Änderungen (angebot_vorwoche_mail, module/angebot/vorwoche.php) und der Link
   „Nur Änderungen“ (vergleich=aenderungen); ohne Schalter wie bisher. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* ---------------- E-Mail an Kunden ---------------- */
const TOKEN_DAYS = ['invite' => 7, 'reset' => 2];
function mail_settings(): array
{
    global $CFG;
    $d = store_read('mailvorlage');
    return is_array($d) ? $d + ['signature' => ''] : ['signature' => "Mit freundlichen Grüßen\n" . $CFG['company']];
}
/* $intern: E-Mail nur an Mitarbeiter → internes Postfach (ohne eigenes: Kunden-Postfach), mail_cfg_intern() */
function require_mail(bool $intern = false): array
{
    $m = $intern ? mail_cfg_intern() : mail_cfg();
    if (!$m) fail('Der E-Mail-Versand ist noch nicht eingerichtet (Zugangsdaten des Postfachs in .env auf dem Server).', 409);
    if (!mail_base_url()) fail('Die Adresse der Angebotsseite für Links fehlt (DOMAIN bzw. WA_URL in .env).', 409);
    return $m;
}
function mail_week(): ?array
{
    $o = store_read('angebot');
    $w = (int)($o['meta']['week'] ?? 0); $y = (int)($o['meta']['year'] ?? 0);
    if (!$o || $w < 1 || $y < 2000) return null;
    $mo = (new DateTimeImmutable())->setISODate($y, $w);
    return ['week' => $w, 'year' => $y, 'from' => $mo->format('d.m.'), 'to' => $mo->modify('+6 days')->format('d.m.Y'), 'publishedAt' => $o['publishedAt'] ?? null,
            'vorwoche' => is_array($o['meta']['vorwoche'] ?? null) ? ['kw' => $o['meta']['vorwoche']['kw'], 'jahr' => $o['meta']['vorwoche']['jahr']] : null];   // Vergleichswoche (Zusatz „Preisänderung“)
}
/* Links zu den Angeboten eines Kunden: [Name, Adresse, Angebots-ID]; $zusatz hängt einen Parameter an (z. B. vergleich=vorwoche) */
function mail_offer_links(array $c, string $zusatz = ''): array
{
    $base = mail_base_url();
    $out = [];
    foreach (customer_offers($c) as $id) {
        $d = offer_def($id);
        $q = array_filter([$id === OFFER_STD ? '' : 'angebot=' . rawurlencode($id), $zusatz]);
        if ($d) $out[] = [$d['name'], $base . '/' . ($q ? '?' . implode('&', $q) : ''), $id];
    }
    return $out;
}
const MAIL_PREIS_AUS = ['an' => false, 'uebersicht' => false, 'kurz' => false, 'darstellung' => 'betrag'];
/* Zusatz „Preisänderung zur Vorwoche“ eines Wochenversands (Modul Versand, Inhaber 20.11.2026): nur echte Wahrheitswerte,
   Unterpunkte nur mit eingeschaltetem Schalter; darstellung 'betrag' (▼ 2,00, Links vergleich=vorwoche) oder 'pfeil' (nur Pfeil,
   vergleich=pfeil), jeder andere Wert gilt als 'betrag'. Gilt nur für diesen Versand – gespeichert wird nichts. Einmal an der Grenze
   (aktionen/versand.php); die Funktionen dahinter erhalten nur die normalisierte Wahl. */
function mail_preis_wahl($p): array
{
    $an = is_array($p) && ($p['an'] ?? null) === true;
    return ['an' => $an, 'uebersicht' => $an && ($p['uebersicht'] ?? null) === true, 'kurz' => $an && ($p['kurz'] ?? null) === true,
            'darstellung' => $an && ($p['darstellung'] ?? null) === 'pfeil' ? 'pfeil' : 'betrag'];
}
function mail_footer(string $kind): string
{
    global $CFG;
    // „kontakt“ (03.12.2026): Empfänger ohne Kundenzugang (Interessent, Kontakt der Akquise) – einzeln von einem Mitarbeiter gesendet
    if ($kind === 'kontakt') return "Diese E-Mail hat Ihnen {$CFG['company']} persönlich gesendet. Wenn Sie keine weiteren Angebote wünschen, genügt eine kurze Antwort auf diese E-Mail.";
    return $kind === 'angebot'
        ? "Sie erhalten diese E-Mail als Kunde von {$CFG['company']}. Sie können das Wochenangebot per E-Mail jederzeit mit einem Klick abbestellen – Ihr Zugang zum Angebotsportal bleibt davon unberührt."
        : "Diese E-Mail wurde von {$CFG['company']} über das Angebotsportal versendet. Falls Sie keinen Zugang erwartet haben, können Sie sie ignorieren.";
}
/* ---------- Abmelden vom Wochenangebot ----------
   Fester Abmeldecode je Kunde: HMAC über die Kundennummer mit einem geheimen Schlüssel (wird mitgesichert,
   damit Links in alten E-Mails nach einer Wiederherstellung weiter funktionieren). Kein Login nötig. */
function abmelde_key(): string
{
    $k = store_read('abmelde-schluessel');
    $raw = is_array($k) ? base64_decode((string)($k['key'] ?? ''), true) : false;
    if (is_string($raw) && strlen($raw) === 32) return $raw;
    return with_lock('abmelde-schluessel', function () {
        $k = store_read('abmelde-schluessel');
        $raw = is_array($k) ? base64_decode((string)($k['key'] ?? ''), true) : false;
        if (is_string($raw) && strlen($raw) === 32) return $raw;
        $raw = random_bytes(32);
        store_write('abmelde-schluessel', ['key' => base64_encode($raw), 'created' => now()]);
        return $raw;
    });
}
function abmelde_token(string $kid): string
{
    return $kid . '.' . substr(rtrim(strtr(base64_encode(hash_hmac('sha256', 'abmelden|' . $kid, abmelde_key(), true)), '+/', '-_'), '='), 0, 32);
}
function abmelde_kunde(string $tok): ?array
{
    if (!preg_match('/^(k[a-f0-9]{12})\.[A-Za-z0-9_-]{32}$/', $tok, $m) || !hash_equals(abmelde_token($m[1]), $tok)) return null;
    foreach (customers_load()['customers'] as $c) if ($c['id'] === $m[1]) return $c;
    return null;
}
function abmelde_url(array $c): string { return mail_base_url() . '/#abmelden=' . (!empty($c['id']) ? abmelde_token($c['id']) : 'BEISPIEL'); }
/* Kundensatz für eine Vorschau: ohne Kennung, damit abmelde_url() den Platzhalter „BEISPIEL“ einsetzt. Der Abmeldecode gilt
   unbefristet und ohne Anmeldung – eine Vorschau darf ihn nie ausliefern; sonst ist alles wie in der echten E-Mail. */
function mail_vorschau_kunde(array $c): array { unset($c['id']); return $c; }
/* Abmelden/Wiederanmelden speichern; true, wenn sich der Status geändert hat */
function abmelde_setzen(array $c, bool $ab, string $via): bool
{
    return with_lock('kunden', function () use ($c, $ab, $via) {
        $d = customers_load();
        foreach ($d['customers'] as $i => $x) if ($x['id'] === $c['id']) {
            $was = !array_key_exists('mailAngebot', $x) || !empty($x['mailAngebot']);
            if ($was === !$ab) return false;
            $d['customers'][$i]['mailAngebot'] = !$ab;
            if ($ab) $d['customers'][$i]['abgemeldet'] = ['t' => now(), 'via' => $via];
            else unset($d['customers'][$i]['abgemeldet']);
            $d['rev'] = (int)$d['rev'] + 1;
            customers_save($d);
            return true;
        }
        return false;
    });
}
function abmelde_melden(array $c, bool $ab, string $via): void
{
    global $CFG;
    $who = ['username' => 'kunde:' . ($c['login']['username'] ?? $c['id']), 'name' => $c['firma'], 'role' => 'kunde'];
    $txt = $ab ? 'Kunde hat sich vom Wochenangebot per E-Mail abgemeldet' . ($via === '1klick' ? ' (Ein-Klick im E-Mail-Programm)' : '') : 'Kunde hat sich wieder für das Wochenangebot per E-Mail angemeldet';
    audit('kunde_abmeldung', $txt, [['k' => "c{$c['id']}|mailAngebot", 'code' => $c['nr'] ?? '', 'name' => $c['firma'], 'f' => 'Wochenangebot per E-Mail', 'from' => $ab ? 'ja' : 'nein', 'to' => $ab ? 'nein' : 'ja']], $who);
    // Hinweis an uns (Empfänger laut Benachrichtigungen; ohne Angabe Antwortadresse, sonst Absender) – Fehler dabei stören den Kunden
    // nicht; geht über das interne Postfach. Kundenseite (lib/postausgang.php): nur als Auftrag ablegen, senden darf dort nichts.
    if (postausgang_warteschlange()) {
        // nur Kennung und Richtung: Firma, Nummer und Adresse liest der Postausgang aus den internen Stammdaten (ADR-007 Stufe 2b)
        if (!empty(notify_settings()['events']['abmeldung']['on'])) postausgang_ablegen('hinweis', ['kunde' => ['id' => $c['id']], 'ab' => $ab]);
        return;
    }
    abmelde_hinweis_senden($c, $ab, now());
}
/* Hinweis an das Team über eine Ab- bzw. Wiederanmeldung ($t: Zeitpunkt der Änderung, UTC).
   Höchstens POSTAUSGANG_HINWEIS_TAG Hinweise je Kunde und Tag – hier statt nur im Postausgang, damit die Grenze auf beiden
   Versandwegen gilt (ohne WA_POSTAUSGANG sendet abmelde_melden() direkt). Der Zustand ist gespeichert, nur der Hinweis entfällt. */
function abmelde_hinweis_senden(array $c, bool $ab, string $t): void
{
    $cfg = mail_cfg_intern();
    if (!$cfg || !mail_base_url()) return;
    $seit = gmdate('Y-m-d\TH:i:s', time() - 86400); $n = 0;
    foreach (store_read('mailversand') ?? [] as $e) if (($e['typ'] ?? '') === 'hinweis' && ($e['kid'] ?? '') === $c['id'] && (string)($e['t'] ?? '') >= $seit) $n++;
    if ($n >= POSTAUSGANG_HINWEIS_TAG) { error_log('[wochenangebot] Abmeldehinweis: Tagesgrenze für Kunde ' . $c['id']); return; }
    $targets = notify_targets('abmeldung');
    if (!$targets) return;
    $sub = ($ab ? 'Abmeldung' : 'Wiederanmeldung') . " Wochenangebot: {$c['firma']}";
    $body = ($ab ? "{$c['firma']} hat sich vom Wochenangebot per E-Mail abgemeldet und erhält es nicht mehr." : "{$c['firma']} möchte das Wochenangebot wieder per E-Mail erhalten.")
        . "

Kundennummer: " . (($c['nr'] ?? '') ?: '–') . "
E-Mail: " . ($c['email'] ?? '') . "
Zeit: " . date('d.m.Y, H:i', strtotime($t) ?: time()) . " Uhr

Die E-Mail-Adresse bleibt in den Stammdaten gespeichert. Einladungen und Passwort-Links können weiterhin gesendet werden.
";
    $html = mail_layout($sub, '<p style="margin:0;">' . nl2br(mail_h($body)) . '</p>', '', '');
    $jobs = array_map(function ($to) use ($sub, $body, $html) { return ['to' => $to, 'name' => '', 'subject' => $sub, 'text' => $body, 'html' => $html]; }, $targets);
    $rs = mail_send_many($cfg, $jobs);
    with_lock('mailversand', function () use ($jobs, $rs, $c) {
        $l = store_read('mailversand') ?? [];
        foreach ($jobs as $k => $j) $l[] = ['t' => now(), 'typ' => 'hinweis', 'kid' => $c['id'], 'firma' => $c['firma'], 'to' => $j['to'], 'ok' => !empty($rs[$k]['ok']), 'error' => $rs[$k]['error'] ?? '', 'by' => 'automatisch'];
        store_write('mailversand', array_slice($l, -3000));
    });
}

/* ---------- Bestellwünsche ---------- */
/* Einstellungen der Bestellfunktion. Ab Trennstufe 2 (ADR-007 Stufe 2b) stehen die Empfängeradressen nur innen
   (bestellung-empfaenger): Die Kundenseite sieht nur ihre Anzahl, der Postausgang verschickt nur an diese Adressen. */
function order_settings(): array
{
    $d = store_read('bestellung');
    $to = array_values(array_filter((array)($d['to'] ?? []), 'is_string'));
    $anzahl = count($to);
    if (store_stufe() >= 2) {
        $e = store_sichtbar('bestellung-empfaenger') ? store_read('bestellung-empfaenger') : null;   // Kundenseite: nur die Anzahl
        $to = array_values(array_filter((array)($e['to'] ?? []), 'is_string'));
        $anzahl = store_innen() ? count($to) : (int)($d['empfaenger'] ?? 0);
    }
    $frueher = store_stufe() >= 2 && isset($e) && is_array($e) ? array_values(array_filter((array)($e['frueher'] ?? []), 'is_string')) : [];
    return ['enabled' => !empty($d['enabled']), 'to' => $to, 'frueher' => $frueher, 'empfaenger' => $anzahl, 'copy' => !is_array($d) || !array_key_exists('copy', $d) || !empty($d['copy']),
            'updatedAt' => $d['updatedAt'] ?? null, 'updatedBy' => $d['updatedBy'] ?? ''];
}
/* Einstellungen speichern ($neu: enabled, copy und/oder to – fehlende bleiben). Ab Trennstufe 2: Adressen in bestellung-empfaenger,
   im gemeinsamen Dokument nur ihre Anzahl. Nur Mitarbeiterseite. */
function order_settings_speichern(array $neu, string $wer): void
{
    $doc = store_read('bestellung');
    $doc = is_array($doc) ? $doc : [];
    foreach (['enabled', 'copy'] as $k) if (array_key_exists($k, $neu)) $doc[$k] = (bool)$neu[$k];
    $doc['updatedAt'] = now(); $doc['updatedBy'] = $wer;
    if (store_stufe() >= 2) {
        $to = $neu['to'] ?? order_settings()['to'];
        // frühere Empfänger bleiben vermerkt: Aufträge älterer Bestellwünsche gehen beim Nachsenden an den Originalempfänger
        if (array_key_exists('to', $neu)) with_lock('bestellung-empfaenger', function () use ($to, $wer) {
            $alt = store_read('bestellung-empfaenger') ?? [];
            $frueher = array_values(array_unique(array_merge(array_diff((array)($alt['to'] ?? []), $to), (array)($alt['frueher'] ?? []))));
            store_write('bestellung-empfaenger', ['to' => $to, 'frueher' => array_slice(array_values(array_diff($frueher, $to)), 0, 50), 'updatedAt' => now(), 'updatedBy' => $wer]);
        });
        unset($doc['to']);
        $doc['empfaenger'] = count($to);
    } elseif (array_key_exists('to', $neu)) {
        $doc['to'] = $neu['to'];
    }
    store_write('bestellung', $doc);
}
/* Bestellfunktion nutzbar? Kundenseite (lib/postausgang.php): ob ein Postfach eingerichtet ist, meldet der Dienst „postausgang“ –
   ohne Lebenszeichen von ihm nimmt das Portal keine Bestellwünsche an (sonst blieben sie unbemerkt liegen). */
function order_enabled(): bool
{
    $o = order_settings();
    return $o['enabled'] && $o['empfaenger'] > 0 && (postausgang_warteschlange() ? postausgang_versand_bereit() : mail_cfg()) && mail_base_url();
}
function de_num(float $v, int $dec = 2): string { return number_format($v, $dec, ',', '.'); }
/* Menge immer mit 2 Nachkommastellen wie überall (12,50 kg; app/assets/format.js) */
function de_qty(float $v): string { return number_format($v, 2, ',', '.'); }
/* Mail an uns bzw. Kopie an den Kunden: [Betreff, Text, HTML] */
function mail_tpl_bestellung(array $o, bool $copy): array
{
    global $CFG;
    $c = (is_array($o['kunde'] ?? null) ? $o['kunde'] : []) + array_fill_keys(KUNDE_SCHNAPPSCHUSS, '') + ['username' => ''];
    $subject = $copy ? "Ihr Bestellwunsch {$o['nr']} – {$CFG['company']}" : "Bestellwunsch {$o['nr']} – {$c['firma']}" . ($o['week'] ? " (KW {$o['week']}/{$o['year']})" : '');
    $intro = $copy
        ? "vielen Dank für Ihren Bestellwunsch. Wir haben ihn erhalten und melden uns mit der Bestätigung bei Ihnen. Bitte beachten Sie: Erst mit unserer Bestätigung ist die Bestellung verbindlich."
        : "über das Angebotsportal ist ein neuer Bestellwunsch eingegangen.";
    $kopf = [['Bestellwunsch', $o['nr']], ['Eingang', date('d.m.Y, H:i', strtotime($o['t'])) . ' Uhr'], ['Angebot', $o['angebotName'] . ($o['week'] ? " · KW {$o['week']}/{$o['year']}" : '')]];
    if (!$copy) {
        $kopf[] = ['Kunde', $c['firma'] . ($c['nr'] ? " (Kd.-Nr. {$c['nr']})" : '')];
        if ($c['ansprechpartner']) $kopf[] = ['Ansprechpartner', $c['ansprechpartner']];
        $adr = trim(implode(', ', array_filter([$c['strasse'], trim($c['plz'] . ' ' . $c['ort'])])));
        if ($adr !== '') $kopf[] = ['Anschrift', $adr];
        if ($c['email']) $kopf[] = ['E-Mail', $c['email']];
        if ($c['telefon']) $kopf[] = ['Telefon', $c['telefon']];
        $kopf[] = ['Benutzerkennung', $c['username']];
    }
    if ($o['termin']) $kopf[] = ['Wunschtermin', date('d.m.Y', strtotime($o['termin']))];
    if ($o['referenz'] !== '') $kopf[] = ['Ihre Referenz', $o['referenz']];
    $pr = function ($p) { return $p['price'] !== null ? de_num($p['price']) . ' €/kg' : 'auf Anfrage'; };
    $sum = function ($p) { return $p['sum'] !== null ? de_num($p['sum']) . ' €' : '–'; };
    $t = ($copy ? mail_greeting($c) : 'Hallo,') . "\n\n" . $intro . "\n\n";
    foreach ($kopf as [$k, $v]) $t .= str_pad($k . ':', 18) . $v . "\n";
    $t .= "\nPositionen:\n";
    foreach ($o['positions'] as $i => $p) $t .= sprintf("%2d. %s%s – %s kg × %s = %s\n", $i + 1, $p['code'] ? $p['code'] . ' ' : '', $p['name'], de_qty($p['qty']), $pr($p), $sum($p));
    $fk = (float)($o['fracht']['kosten'] ?? 0);
    $frL = $fk > 0 ? 'Frachtanteil (unter ' . number_format((float)$o['fracht']['unter'], 0, ',', '.') . ' kg)' : '';   // Beschriftung (HTML: Betrag in eigener Spalte)
    $frT = $fk > 0 ? $frL . ': ' . de_num($fk) . ' €' : '';
    $anfr = $o['onRequest'] ? $o['onRequest'] . ($o['onRequest'] == 1 ? ' Position' : ' Positionen') . ' mit Preis auf Anfrage' : '';
    $t .= "\nGesamtmenge: " . de_qty($o['totalQty']) . " kg\nWarenwert (ca.): " . de_num($o['total']) . " €" . ($anfr !== '' ? " zzgl. {$anfr}" : '') . "\n"
        . ($fk > 0 ? $frT . "\nGesamt (ca.): " . de_num($o['total'] + $fk) . " €\n" : '');
    if ($o['bemerkung'] !== '') $t .= "\nBemerkung:\n{$o['bemerkung']}\n";
    $t .= "\nPreise laut Angebot (freibleibend, netto); abgerechnet wird nach tatsächlichem Gewicht.\n";
    if ($copy) $t .= "\n" . mail_settings()['signature'] . "\n";
    $row = function ($k, $v) { return '<tr><td style="padding:3px 12px 3px 0;color:#857c72;white-space:nowrap;vertical-align:top;">' . mail_h($k) . '</td><td style="padding:3px 0;">' . mail_h($v) . '</td></tr>'; };
    $h = '<p style="margin:0 0 14px;">' . mail_h($copy ? mail_greeting($c) : 'Hallo,') . '</p><p style="margin:0 0 14px;">' . mail_h($intro) . '</p>'
        . '<table role="presentation" cellpadding="0" cellspacing="0" style="font-size:14px;margin:0 0 16px;">' . implode('', array_map(function ($r) use ($row) { return $row($r[0], $r[1]); }, $kopf)) . '</table>';
    $th = 'style="text-align:left;padding:6px 6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;"';
    $thr = 'style="text-align:right;padding:6px 6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;"';
    $h .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:13.5px;border-collapse:collapse;"><tr><th ' . $th . '>Art.-Nr.</th><th ' . $th . '>Artikel</th><th ' . $thr . '>Menge</th><th ' . $thr . '>Preis</th><th ' . $thr . '>Summe</th></tr>';
    foreach ($o['positions'] as $p) {
        $td = 'style="padding:6px 6px;border-bottom:1px solid #eee8e1;vertical-align:top;"'; $tdr = 'style="padding:6px 6px;border-bottom:1px solid #eee8e1;text-align:right;white-space:nowrap;vertical-align:top;"';
        $h .= '<tr><td ' . $td . '>' . mail_h($p['code']) . '</td><td ' . $td . '>' . mail_h($p['name']) . ($p['group'] ? '<br><span style="font-size:11.5px;color:#857c72;">' . mail_h($p['group']) . '</span>' : '') . '</td><td ' . $tdr . '>' . de_qty($p['qty']) . ' kg</td><td ' . $tdr . '>' . mail_h($pr($p)) . '</td><td ' . $tdr . '>' . mail_h($sum($p)) . '</td></tr>';
    }
    $h .= '<tr><td colspan="2" style="padding:8px 6px;font-weight:bold;">Warenwert (ca.)</td><td style="padding:8px 6px;text-align:right;font-weight:bold;white-space:nowrap;">' . de_qty($o['totalQty']) . ' kg</td><td></td><td style="padding:8px 6px;text-align:right;font-weight:bold;white-space:nowrap;">' . de_num($o['total']) . ' €</td></tr></table>'
        . ($fk > 0 ? '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:13.5px;border-collapse:collapse;"><tr><td style="padding:4px 6px;">' . mail_h($frL) . '</td><td style="padding:4px 6px;text-align:right;white-space:nowrap;">' . de_num($fk) . ' €</td></tr><tr><td style="padding:4px 6px;font-weight:bold;">Gesamt (ca.)</td><td style="padding:4px 6px;text-align:right;font-weight:bold;white-space:nowrap;">' . de_num($o['total'] + $fk) . ' €</td></tr></table>' : '')
        . ($o['onRequest'] ? '<p style="margin:6px 0 0;font-size:12.5px;color:#857c72;">Zzgl. ' . $anfr . '.</p>' : '')
        . ($o['bemerkung'] !== '' ? '<p style="margin:14px 0 0;padding:10px 12px;background:#f7efe9;border-radius:8px;"><strong>Bemerkung:</strong><br>' . nl2br(mail_h($o['bemerkung'])) . '</p>' : '')
        . '<p style="margin:14px 0 0;font-size:12.5px;color:#857c72;">Preise laut Angebot (freibleibend, netto); abgerechnet wird nach tatsächlichem Gewicht.</p>';
    return [$subject, $t, mail_layout($subject, $h, $copy ? mail_settings()['signature'] : '', $copy ? "Diese E-Mail bestätigt den Eingang Ihres Bestellwunsches bei {$CFG['company']}." : 'Automatisch erzeugt vom Angebotsportal. Antworten gehen direkt an den Kunden.')];
}

/* Wochenangebot / Angebotslink: [Betreff, Text, HTML]. $abmelden = false (02.12.2026): ohne Abmeldelink und -knopf – für den
   Angebotslink an einen Ansprechpartner („Angebot senden“ im CRM), der Abmeldecode gälte für den ganzen Kunden */
function mail_tpl_angebot(array $c, string $note, ?array $wk, array $preis = MAIL_PREIS_AUS, bool $abmelden = true): array
{
    global $CFG;
    $kw = $wk ? "KW {$wk['week']}/{$wk['year']}" : '';
    $subject = ($kw ? "Wochenangebot $kw" : 'Ihr Angebot') . ' – ' . $CFG['company'];
    $intro = $wk ? "unser Angebot für KW {$wk['week']} ({$wk['from']} – {$wk['to']}) ist online." : 'hier ist der Link zu Ihrem Angebot.';
    $user = $c['login']['username'] ?? '';
    $sig = mail_settings()['signature'];
    // je Angebot: Name, Link (mit Preisänderung: vergleich=vorwoche bzw. =pfeil), Link „Nur Änderungen“, Übersicht [Text, HTML]
    $kurz = $preis['kurz'] ? mail_offer_links($c, 'vergleich=aenderungen') : [];
    $zeilen = [];
    foreach (mail_offer_links($c, $preis['an'] ? 'vergleich=' . ($preis['darstellung'] === 'pfeil' ? 'pfeil' : 'vorwoche') : '') as $i => [$n, $u, $oid])
        $zeilen[] = ['name' => $n, 'url' => $u, 'kurz' => $kurz[$i][1] ?? null, 'block' => $preis['uebersicht'] ? angebot_vorwoche_mail($oid, $n) : null];
    $t = mail_greeting($c) . "\n\n" . $intro . "\n\n" . ($note !== '' ? $note . "\n\n" : '');
    foreach ($zeilen as $z) $t .= ($z['block'][0] ?? '') . "{$z['name']}:\n{$z['url']}\n" . ($z['kurz'] ? "Nur Änderungen: {$z['kurz']}\n" : '') . "\n";
    if ($user !== '') $t .= "Anmeldung mit Ihrer Benutzerkennung: $user\nPasswort vergessen? Antworten Sie einfach auf diese E-Mail.\n\n";
    $ab = $abmelden ? abmelde_url($c) : '';
    $fuss = mail_footer(empty($c['ohneZugang']) ? 'zugang' : 'kontakt');   // nur ohne Abmelden
    $t .= $sig . "\n\n-- \n" . ($abmelden ? mail_footer('angebot') . "\nVom Wochenangebot abmelden: $ab\n" : $fuss . "\n");
    $h = '<p style="margin:0 0 14px;">' . mail_h(mail_greeting($c)) . '</p><p style="margin:0 0 14px;">' . mail_h($intro) . '</p>'
        . ($note !== '' ? '<p style="margin:0 0 14px;padding:12px 14px;background:#f7efe9;border-radius:8px;">' . nl2br(mail_h($note)) . '</p>' : '');
    foreach ($zeilen as $z) $h .= ($z['block'][1] ?? '') . mail_button($z['url'], $z['name'] . ' ansehen')
        . ($z['kurz'] ? '<p style="margin:-4px 0 12px;font-size:12.5px;"><a href="' . mail_h($z['kurz']) . '" style="color:#5f574f;">Nur Änderungen ansehen</a></p>' : '');
    if ($user !== '') $h .= '<p style="margin:14px 0 0;font-size:13px;color:#4a443e;">Anmeldung mit Ihrer Benutzerkennung <strong>' . mail_h($user) . '</strong>. Passwort vergessen? Antworten Sie einfach auf diese E-Mail.</p>';
    if (!$abmelden) return [$subject, $t, mail_layout($subject, $h, $sig, $fuss)];
    $abBtn = '<p style="max-width:560px;margin:10px auto 0;text-align:center;"><a href="' . mail_h($ab) . '" style="display:inline-block;padding:7px 14px;border:1px solid #cfc6bb;border-radius:8px;color:#5f574f;font-size:12px;text-decoration:none;">Vom Wochenangebot abmelden</a></p>';
    return [$subject, $t, mail_layout($subject, $h, $sig, mail_footer('angebot'), $abBtn)];
}
/* Sonderposten eines Angebots – nur dessen Artikel und Preise: [Betreff, Text, HTML] */
function restposten_items(array $def): array
{
    $pub = store_read('angebot');
    if (!$pub) return [];
    $off = offer_resolve($pub, $def);
    return array_values(array_filter($off['items'], function ($it) { return !empty($it['sale']); }));
}
function mail_tpl_restposten(array $c, array $def, array $items, string $note): array
{
    global $CFG;
    $subject = 'Sonderposten – solange der Vorrat reicht – ' . $CFG['company'];
    $intro = 'folgende Artikel bieten wir Ihnen zum Sonderpreis an – nur solange der Vorrat reicht:';
    $url = mail_base_url() . '/' . ($def['id'] === OFFER_STD ? '' : '?angebot=' . rawurlencode($def['id']));
    $login = !empty($c['login']['active']) ? ($c['login']['username'] ?? '') : '';
    $sig = mail_settings()['signature'];
    $pr = function ($it) { return de_num((float)$it['price']['value']) . ' €/kg' . (isset($it['regular']) ? ' (statt ' . de_num((float)$it['regular']) . ' €/kg)' : ''); };
    $t = mail_greeting($c) . "\n\n" . $intro . "\n\n" . ($note !== '' ? $note . "\n\n" : '');
    foreach ($items as $it) $t .= '- ' . (($it['code'] ?? '') !== '' ? $it['code'] . ' ' : '') . $it['name'] . ': ' . $pr($it) . "\n";
    $t .= "\nPreise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.\n";
    if ($login !== '') $t .= "\nZum Angebot (Anmeldung mit Ihrer Benutzerkennung $login):\n$url\n";
    $ab = abmelde_url($c);
    $t .= "\n" . $sig . "\n\n-- \n" . mail_footer('angebot') . "\nVom Wochenangebot abmelden: $ab\n";
    $td = 'style="padding:7px 6px;border-bottom:1px solid #eee8e1;vertical-align:top;"';
    $tdr = 'style="padding:7px 6px;border-bottom:1px solid #eee8e1;text-align:right;white-space:nowrap;vertical-align:top;"';
    $th = 'style="text-align:left;padding:6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;"';
    $h = '<p style="margin:0 0 14px;">' . mail_h(mail_greeting($c)) . '</p><p style="margin:0 0 14px;">' . mail_h($intro) . '</p>'
        . ($note !== '' ? '<p style="margin:0 0 14px;padding:12px 14px;background:#f7efe9;border-radius:8px;">' . nl2br(mail_h($note)) . '</p>' : '')
        . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;border-collapse:collapse;margin:0 0 12px;"><tr><th ' . $th . '>Art.-Nr.</th><th ' . $th . '>Artikel</th><th style="text-align:right;padding:6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;">Sonderpreis</th></tr>';
    foreach ($items as $it) {
        $h .= '<tr><td ' . $td . '>' . mail_h((string)($it['code'] ?? '')) . '</td><td ' . $td . '>' . mail_h($it['name']) . '</td><td ' . $tdr . '><strong style="color:#b42318;">' . de_num((float)$it['price']['value']) . ' €/kg</strong>'
            . (isset($it['regular']) ? '<br><span style="font-size:12px;color:#857c72;text-decoration:line-through;">' . de_num((float)$it['regular']) . ' €/kg</span>' : '') . '</td></tr>';
    }
    $h .= '</table><p style="margin:0 0 14px;font-size:12.5px;color:#857c72;">Solange der Vorrat reicht. Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.</p>';
    if ($login !== '') $h .= mail_button($url, 'Zum Angebot') . '<p style="margin:8px 0 0;font-size:13px;color:#4a443e;">Anmeldung mit Ihrer Benutzerkennung <strong>' . mail_h($login) . '</strong>.</p>';
    $abBtn = '<p style="max-width:560px;margin:10px auto 0;text-align:center;"><a href="' . mail_h($ab) . '" style="display:inline-block;padding:7px 14px;border:1px solid #cfc6bb;border-radius:8px;color:#5f574f;font-size:12px;text-decoration:none;">Vom Wochenangebot abmelden</a></p>';
    return [$subject, $t, mail_layout($subject, $h, $sig, mail_footer('angebot'), $abBtn)];
}
/* Wer bekommt die Sonderposten eines Angebots? Nur Kunden, denen genau dieses Angebot freigeschaltet ist. */
function restposten_reason(array $c, string $oid): string
{
    if (!in_array($oid, customer_offers($c), true)) return 'Angebot nicht freigeschaltet';
    if (empty($c['active'])) return 'Kunde inaktiv';
    if (empty($c['email'])) return 'keine E-Mail-Adresse';
    if (array_key_exists('mailAngebot', $c) && empty($c['mailAngebot'])) return !empty($c['abgemeldet']) ? 'hat sich vom Wochenangebot abgemeldet' : 'Angebote per E-Mail nicht gewünscht';
    return '';
}
/* Einladung / Passwort zurücksetzen – eigenes Layout (mail_layout_einladung): Überschrift, Benutzerkennung, großer Knopf,
   Schritte. Der Link steht zusätzlich als Text darunter (falls der Knopf nicht funktioniert) und in der Textfassung. */
function mail_tpl_zugang(array $c, string $url, string $purpose, int $exp): array
{
    global $CFG;
    $inv = $purpose === 'invite';
    $subject = $inv ? "Ihr Zugang zum Angebotsportal von {$CFG['company']}" : "Passwort für Ihren Zugang neu festlegen – {$CFG['company']}";
    $until = date('d.m.Y, H:i', $exp) . ' Uhr';
    $user = $c['login']['username'];
    $ueberschrift = $inv ? 'Willkommen im Angebotsportal' : 'Neues Passwort festlegen';
    $bestellen = order_enabled();
    $intro = $inv
        ? 'für Sie ist ein Zugang zu unserem Angebotsportal eingerichtet. Dort sehen Sie jederzeit Ihr aktuelles Angebot' . ($bestellen ? ' und können Bestellwünsche direkt an uns senden.' : '.')
        : "für Ihren Zugang zu unserem Angebotsportal wurde ein neues Passwort angefordert. Ihr bisheriges Passwort gilt weiter, bis Sie ein neues festlegen.";
    $knopf = $inv ? 'Passwort festlegen' : 'Neues Passwort festlegen';
    $gueltig = "Der Link ist bis $until gültig und kann nur einmal verwendet werden.";
    $schritte = $inv
        ? ['Persönliches Passwort festlegen (mindestens 10 Zeichen) – danach sind Sie gleich angemeldet.', "Später auf der Angebotsseite über „Kunden-Login“ mit der Benutzerkennung „{$user}“ anmelden.", $bestellen ? 'Angebot ansehen, Artikel merken und Bestellwünsche senden.' : 'Angebot ansehen und Artikel auf die Merkliste setzen.']
        : [];
    $sig = mail_settings()['signature'];
    $t = mail_greeting($c) . "\n\n" . $intro . "\n\nIhre Benutzerkennung: $user\n\n" . ($inv ? 'Bitte legen Sie über den folgenden Link Ihr persönliches Passwort fest. ' : 'Bitte legen Sie über den folgenden Link ein neues Passwort fest. ')
        . $gueltig . "\n\n" . $url . "\n\n"
        . ($schritte ? "So geht es weiter:\n" . implode("\n", array_map(function ($i, $x) { return ($i + 1) . '. ' . $x; }, array_keys($schritte), $schritte)) . "\n\n" : '')
        . $sig . "\n\n-- \n" . mail_footer('zugang') . "\n";
    $h = '<p style="margin:0 0 12px;">' . mail_h(mail_greeting($c)) . '</p>'
        . '<p style="margin:0;">' . mail_h($intro) . '</p>'
        . mail_feld('Ihre Benutzerkennung', $user)
        . mail_button_gross($url, $knopf)
        . '<p style="margin:0 0 6px;font-size:13px;color:#4a443e;">' . mail_h($gueltig) . '</p>'
        . '<p style="margin:0;font-size:12px;color:#857c72;">Falls der Knopf nicht funktioniert, diesen Link in den Browser kopieren:<br><span style="word-break:break-all;">' . mail_h($url) . '</span></p>';
    return [$subject, $t, mail_layout_einladung($subject, 'Angebotsportal', $ueberschrift, $h, $sig, mail_footer('zugang'), $schritte)];
}
/* Einmal-Link erzeugen (gespeichert wird nur der Hash) */
function kunde_token_new(string $kid, string $purpose): array
{
    $tok = rtrim(strtr(base64_encode(random_bytes(32)), '+/', '-_'), '=');
    $exp = time() + 86400 * TOKEN_DAYS[$purpose];
    $c = with_lock('kunden', function () use ($kid, $tok, $exp, $purpose) {
        $d = customers_load();
        foreach ($d['customers'] as $i => $x) if ($x['id'] === $kid && !empty($x['login'])) {
            $d['customers'][$i]['login']['token'] = ['h' => hash('sha256', $tok), 'exp' => $exp, 'p' => $purpose, 't' => now()];
            customers_save($d);
            return $d['customers'][$i];
        }
        return null;
    });
    if (!$c) fail('Kunde oder Zugang nicht gefunden.', 404);
    return [$tok, $exp, $c];
}
function kunde_by_token(string $tok): ?array
{
    if (!preg_match('/^[A-Za-z0-9_-]{40,64}$/', $tok)) return null;
    $h = hash('sha256', $tok);
    foreach (customers_load()['customers'] as $c) {
        $t = $c['login']['token'] ?? null;
        if ($t && hash_equals((string)$t['h'], $h) && (int)$t['exp'] > time() && !empty($c['active']) && !empty($c['login']['active'])) return $c;
    }
    return null;
}
/* Testumgebung: Nachrichten nur speichern (Testpostfach, die letzten 100) – nie an echte Empfänger */
function testpost_ablegen(array $cfg, array $jobs): array
{
    with_lock('testpostfach', function () use ($cfg, $jobs) {
        $l = store_read('testpostfach') ?? [];
        foreach ($jobs as $j) $l[] = ['t' => now(), 'to' => (string)($j['to'] ?? ''), 'from' => (string)($cfg['from'] ?? ''), 'subject' => (string)($j['subject'] ?? ''),
                                      'text' => (string)($j['text'] ?? ''), 'html' => (string)($j['html'] ?? ''),
                                      'anhaenge' => array_map(fn($a) => ['name' => (string)$a['name'], 'bytes' => strlen((string)$a['data'])], $j['anhaenge'] ?? [])];
        store_write('testpostfach', array_slice($l, -100));
    });
    $res = [];
    foreach ($jobs as $k => $j) $res[$k] = ['ok' => true];
    return $res;
}
/* Mehrere Nachrichten über eine Verbindung; Ergebnis je Auftrag */
function mail_send_many(array $cfg, array $jobs): array
{
    // Notfallmodus (lib/notfall.php): kein Versand – außer Benachrichtigungen an die eingetragenen Empfänger (notify_send)
    if (function_exists('notfall_mail_gesperrt') && notfall_mail_gesperrt()) return array_map(function () { return ['ok' => false, 'error' => NOTFALL_MAIL_TEXT]; }, $jobs);
    if (testumgebung()) return testpost_ablegen($cfg, $jobs);
    $smtp = new Smtp($cfg);
    $res = [];
    try {
        foreach ($jobs as $k => $j) {
            try {
                $smtp->send($j['to'], mail_build($cfg, $j['to'], $j['name'] ?? '', $j['subject'], $j['text'], $j['html'], $j['headers'] ?? [], $j['anhaenge'] ?? []));
                $res[$k] = ['ok' => true];
            } catch (RuntimeException $e) {
                $res[$k] = ['ok' => false, 'error' => $e->getMessage()];
                if (preg_match('/Verbindung|Anmeldung|Verschlüssel|nicht bereit|Begrüßung|nur an einen Server|entschlüsselt/', $e->getMessage())) {
                    foreach ($jobs as $k2 => $x) if (!isset($res[$k2])) $res[$k2] = ['ok' => false, 'error' => $e->getMessage()];
                    break;
                }
            }
        }
    } finally { $smtp->close(); }
    return $res;
}
/* Versand an Kunden vermerken (letzte E-Mail, Wochenversand) und ins Versandprotokoll schreiben */
function mail_record(array $entries, ?array $wk = null): void
{
    global $ME;
    with_lock('kunden', function () use ($entries, $wk) {
        $d = customers_load(); $kunde = false;
        foreach ($d['customers'] as $i => $c) foreach ($entries as $e) if ($e['kid'] === $c['id']) {
            $d['customers'][$i]['mailLast'] = ['typ' => $e['typ'], 't' => now(), 'ok' => $e['ok'], 'to' => $e['to']];
            if ($e['ok'] && $e['typ'] === 'woche' && $wk) $d['customers'][$i]['weekly'] = ['week' => $wk['week'], 'year' => $wk['year'], 't' => now()];
            $kunde = true;
        }
        if ($kunde) customers_save($d);   // Empfänger ohne Kundenzugang (kein Kunde der Stammdaten): nur das Versandprotokoll
    });
    with_lock('mailversand', function () use ($entries, $ME) {
        $l = store_read('mailversand') ?? [];
        foreach ($entries as $e) $l[] = ['t' => now(), 'typ' => $e['typ'], 'kid' => $e['kid'], 'firma' => $e['firma'], 'to' => $e['to'], 'ok' => $e['ok'], 'error' => $e['error'] ?? '', 'by' => $ME['name'] ?? ''];
        store_write('mailversand', array_slice($l, -3000));
    });
}
const MAIL_TYP = ['woche' => 'Wochenangebot', 'angebot' => 'Angebotslink', 'invite' => 'Einladung', 'reset' => 'Passwort-Link', 'test' => 'Testmail', 'hinweis' => 'Hinweis Abmeldung', 'bestellung' => 'Bestellwunsch', 'bestellkopie' => 'Kopie Bestellwunsch', 'restposten' => 'Sonderposten', 'benachrichtigung' => 'Benachrichtigung', 'einkauf' => 'Einkaufsbedarf', 'einzelangebot' => 'Einzelangebot', 'zugang' => 'Zugangsdaten Mitarbeiter'];
function mail_job_for(array $c, string $typ, string $note = '', ?array $wk = null, array $preis = MAIL_PREIS_AUS): array
{
    if (empty($c['email'])) throw new InvalidArgumentException("Für „{$c['firma']}“ ist keine E-Mail-Adresse hinterlegt.");
    [$sub, $txt, $html] = mail_tpl_angebot($c, $note, $wk, $preis);
    // Ein-Klick-Abmeldung im E-Mail-Programm (RFC 8058) – erwartet u. a. von Gmail/Yahoo bei regelmäßigen Sendungen
    $one = mail_base_url() . '/api/?action=abmelden1&t=' . rawurlencode(abmelde_token($c['id']));
    return ['to' => $c['email'], 'name' => $c['ansprechpartner'] ?: $c['firma'], 'subject' => $sub, 'text' => $txt, 'html' => $html,
            'headers' => ['List-Unsubscribe' => '<' . $one . '>', 'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click']];
}
/* ---------------- Versand an Kunden (Schnittstelle des Angebots) ----------------
   Eine Stelle für die bisherigen Aktionen kunden_rundmail / kunden_restposten / restposten_info (ältere Fenster, Tests) und das
   Modul Versand (versand_empfaenger, versand_senden). Rechte und Bestätigung prüft der Aufrufer (GR-103). */
/* Warum bekommt ein Kunde die Wochen-Mail nicht? '' = er bekommt sie */
function wochenmail_grund(array $c): string
{
    if (empty($c['active'])) return 'Kunde inaktiv';
    if (empty($c['email'])) return 'keine E-Mail-Adresse';
    if (empty($c['login']['active'])) return 'kein aktiver Zugang';
    if (!customer_offers($c)) return 'kein Angebot freigeschaltet';
    if (array_key_exists('mailAngebot', $c) && empty($c['mailAngebot'])) return !empty($c['abgemeldet']) ? 'hat sich vom Wochenangebot abgemeldet' : 'Wochenangebot per E-Mail nicht gewünscht';
    return '';
}
/* Angebotslink wie kunde_mail „angebot“ an gewählte Adressen eines Kunden – Schnittstelle für „Angebot senden“ im CRM
   (Inhaber 02.12.2026). $an: [['email', 'name'], …], vom Aufrufer gegen die Adressen dieses Kunden geprüft (crm_empfaenger);
   Rechte und Bestätigung prüft der Aufrufer. Je Adresse eine E-Mail mit eigener Anrede; 422, wenn der Kunde den Angebotslink
   nicht bekommen kann (wochenmail_grund – auch nach Abmeldung vom Wochenangebot). Ergebnis je Adresse: email, name, ok, error.
   Erweitert 03.12.2026: $c kann ein Empfänger ohne Kundenzugang sein (['id', 'firma', 'ohneZugang' => true, …] – im CRM ein
   Interessent oder Kontakt der Akquise; Kunden der Stammdaten tragen das Feld nie). Er bekommt den Link zum öffentlichen
   Wochenangebot – nur solange es öffentlich ist (std_public), nie ein Kundenangebot (GR-002), ohne Benutzerkennung und Abmeldelink. */
function angebotslink_senden(array $cfg, array $c, array $an, string $note): array
{
    if (!$an) fail('Bitte mindestens einen Empfänger wählen.', 422);
    $oeffentlich = !empty($c['ohneZugang']);
    if ($oeffentlich) {
        if (!std_public()) fail('Das Wochenangebot ist nicht öffentlich – ohne Kundenzugang lässt sich der Link nicht öffnen.', 422);
        $c = ['angebote' => [OFFER_STD], 'gruppe' => '', 'login' => null] + $c;
    } else {
        // Grund mit der gewählten Adresse prüfen: eine fehlende Adresse in den Stammdaten ist hier kein Hindernis
        $g = wochenmail_grund(['email' => (string)$an[0]['email']] + $c);
        if ($g !== '') fail("Für „{$c['firma']}“ ist das nicht möglich: $g.", 422);
    }
    $note = mb_substr(trim($note), 0, 1000);
    $wk = mail_week();
    $stamm = $oeffentlich ? '' : mb_strtolower(trim((string)($c['email'] ?? '')));   // öffentlich: nie die Fassung mit Abmelden des Kunden
    $out = mail_an_adressen($cfg, $c, $an, 'angebot', function (array $cx) use ($note, $wk, $stamm): array {
        if (mb_strtolower($cx['email']) === $stamm) return mail_job_for($cx, 'angebot', $note, $wk);   // wie bisher, mit Abmelden
        [$sub, $txt, $html] = mail_tpl_angebot($cx, $note, $wk, MAIL_PREIS_AUS, false);   // Ansprechpartner: ohne Abmelden des ganzen Kunden
        return ['to' => $cx['email'], 'name' => $cx['ansprechpartner'] ?: $cx['firma'], 'subject' => $sub, 'text' => $txt, 'html' => $html];
    });
    foreach ($out as $x) audit('mail', MAIL_TYP['angebot'] . " an „{$c['firma']}“ ({$x['email']}) " . ($x['ok'] ? 'gesendet' : 'nicht zugestellt: ' . $x['error']));
    if (!array_filter($out, fn($x) => $x['ok'])) fail('Die E-Mail konnte nicht zugestellt werden: ' . ($out[0]['error'] ?: 'unbekannter Fehler'), 502);
    return $out;
}
/* Wochenangebot als PDF (Inhaber 04.12.2026: „Angebot senden“ im CRM schickt das PDF statt des Links): kurze E-Mail mit
   persönlicher Nachricht, die Angebote des Kunden als PDF im Anhang (angebot_pdf_kunde, module/angebot/pdf.php), ohne Link.
   Abmelden wie beim Angebotslink nur in der E-Mail an die Adresse des Kunden ($abmelden), nie an einen Ansprechpartner (gälte
   für den ganzen Kunden) und nie ohne Kundenzugang. [Betreff, Text, HTML] */
function mail_tpl_angebot_pdf(array $c, string $note, array $anhaenge, ?array $wk, bool $abmelden = false): array
{
    global $CFG;
    $subject = ($wk ? "Wochenangebot KW {$wk['week']}/{$wk['year']}" : 'Ihr Angebot') . ' – ' . $CFG['company'];
    $namen = array_column($anhaenge, 'titel');
    $was = count($namen) === 1 ? 'unser ' . $namen[0] : 'unsere Angebote';
    $intro = 'anbei erhalten Sie ' . $was . ($wk ? " für KW {$wk['week']} ({$wk['from']} – {$wk['to']})" : '') . ' als PDF.';
    $sig = mail_settings()['signature'];
    $ab = $abmelden ? abmelde_url($c) : '';
    $fuss = $abmelden ? mail_footer('angebot') : mail_footer(empty($c['ohneZugang']) ? 'zugang' : 'kontakt');
    $liste = implode(', ', array_column($anhaenge, 'name'));
    $t = mail_greeting($c) . "\n\n" . $intro . "\n\n" . ($note !== '' ? $note . "\n\n" : '') . 'Anhang: ' . $liste . "\n\n"
       . "Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.\n\n" . $sig . "\n\n-- \n" . $fuss . "\n"
       . ($abmelden ? "Vom Wochenangebot abmelden: $ab\n" : '');
    $h = '<p style="margin:0 0 14px;">' . mail_h(mail_greeting($c)) . '</p><p style="margin:0 0 14px;">' . mail_h($intro) . '</p>'
        . ($note !== '' ? '<p style="margin:0 0 14px;padding:12px 14px;background:#f7efe9;border-radius:8px;">' . nl2br(mail_h($note)) . '</p>' : '')
        . '<p style="margin:0 0 14px;padding:10px 14px;border:1px solid #e6e0d8;border-radius:8px;">Anhang: <strong>' . mail_h($liste) . '</strong></p>'
        . '<p style="margin:0 0 14px;font-size:12.5px;color:#857c72;">Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.</p>';
    if (!$abmelden) return [$subject, $t, mail_layout($subject, $h, $sig, $fuss)];
    $abBtn = '<p style="max-width:560px;margin:10px auto 0;text-align:center;"><a href="' . mail_h($ab) . '" style="display:inline-block;padding:7px 14px;border:1px solid #cfc6bb;border-radius:8px;color:#5f574f;font-size:12px;text-decoration:none;">Vom Wochenangebot abmelden</a></p>';
    return [$subject, $t, mail_layout($subject, $h, $sig, $fuss, $abBtn)];
}
/* Wochenangebot als PDF an gewählte Adressen eines Kunden – Schnittstelle für „Angebot senden“ im CRM (Inhaber 04.12.2026),
   Gegenstück zu angebotslink_senden mit denselben Regeln: $an vom Aufrufer gegen die Adressen dieses Kunden geprüft, Rechte und
   Bestätigung prüft der Aufrufer, je Adresse eine E-Mail mit eigener Anrede. Anhänge: angebot_pdf_kunde (Grund 422, wenn der
   Kunde es nicht bekommen kann; ohne Kundenzugang nur das öffentliche Wochenangebot). Ergebnis je Adresse: email, name, ok, error. */
function angebot_pdf_mail(array $cfg, array $c, array $an, string $note): array
{
    if (!$an) fail('Bitte mindestens einen Empfänger wählen.', 422);
    require_once dirname(__DIR__) . '/module/angebot/pdf.php';
    $anhaenge = angebot_pdf_kunde($c);
    $note = mb_substr(trim($note), 0, 1000);
    $wk = mail_week();
    $dateien = array_map(fn($x) => array_intersect_key($x, ['name' => 1, 'type' => 1, 'data' => 1]), $anhaenge);
    $stamm = empty($c['ohneZugang']) ? mb_strtolower(trim((string)($c['email'] ?? ''))) : '';   // Adresse des Kunden: mit Abmelden wie beim Link
    $out = mail_an_adressen($cfg, $c, $an, 'angebot', function (array $cx) use ($note, $wk, $anhaenge, $dateien, $stamm): array {
        $ab = $stamm !== '' && mb_strtolower($cx['email']) === $stamm;
        [$sub, $txt, $html] = mail_tpl_angebot_pdf($cx, $note, $anhaenge, $wk, $ab);
        $job = ['to' => $cx['email'], 'name' => $cx['ansprechpartner'] ?: $cx['firma'], 'subject' => $sub, 'text' => $txt, 'html' => $html, 'anhaenge' => $dateien];
        if ($ab) $job['headers'] = ['List-Unsubscribe' => '<' . mail_base_url() . '/api/?action=abmelden1&t=' . rawurlencode(abmelde_token($cx['id'])) . '>',
                                    'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click'];
        return $job;
    });
    foreach ($out as $x) audit('mail', "Wochenangebot als PDF an „{$c['firma']}“ ({$x['email']}) " . ($x['ok'] ? 'gesendet' : 'nicht zugestellt: ' . $x['error']));
    if (!array_filter($out, fn($x) => $x['ok'])) fail('Die E-Mail konnte nicht zugestellt werden: ' . ($out[0]['error'] ?: 'unbekannter Fehler'), 502);
    return $out;
}
/* Eine E-Mail je Adresse desselben Kunden senden und im Versandprotokoll vermerken (Angebotslink, Einzelangebot). $job baut den
   Auftrag für $cx = der Kunde mit E-Mail und Ansprechpartner der Adresse (Anrede je Empfänger). Ergebnis je Adresse in derselben
   Reihenfolge: email, name, ok, error. Zugestellte zuletzt vermerkt, damit „letzte E-Mail“ beim Kunden einen Erfolg zeigt. */
function mail_an_adressen(array $cfg, array $c, array $an, string $typ, callable $job): array
{
    $an = array_values($an);
    @set_time_limit(120);
    $res = mail_send_many($cfg, array_map(fn($r) => $job(['email' => $r['email'], 'ansprechpartner' => $r['name']] + $c), $an));
    $out = array_map(fn($i) => ['email' => $an[$i]['email'], 'name' => $an[$i]['name'], 'ok' => $res[$i]['ok'], 'error' => $res[$i]['error'] ?? ''], array_keys($an));
    $folge = $out;
    usort($folge, fn($x, $y) => $x['ok'] <=> $y['ok']);   // stabil: erst nicht zugestellte, dann zugestellte
    mail_record(array_map(fn($x) => ['kid' => $c['id'], 'firma' => $c['firma'], 'to' => $x['email'], 'typ' => $typ, 'ok' => $x['ok'], 'error' => $x['error']], $folge));
    return $out;
}
/* Empfänger als Zeile der Liste: nur, was die Auswahl braucht (keine Anschrift, keine Zugangsdaten) */
function versand_kunde_zeile(array $c, string $grund, ?array $wk = null): array
{
    $w = is_array($c['weekly'] ?? null) ? $c['weekly'] : null;
    return ['id' => (string)$c['id'], 'firma' => (string)$c['firma'], 'nr' => (string)($c['nr'] ?? ''), 'email' => (string)($c['email'] ?? ''),
            'angebote' => array_values(array_map('strval', customer_offers($c))), 'grund' => $grund,
            'passwort' => !empty($c['login']['hash']),
            'wochenmail' => $w ? ['week' => (int)($w['week'] ?? 0), 'year' => (int)($w['year'] ?? 0), 't' => (string)($w['t'] ?? '')] : null,
            'gesendet' => $wk && $w && (int)($w['week'] ?? 0) === (int)$wk['week'] && (int)($w['year'] ?? 0) === (int)$wk['year'] ? (string)($w['t'] ?? '') : ''];
}
/* Empfänger des Wochenangebots: woche (mail_week oder null), empfaenger (bekommen die Mail), ausgeschlossen (mit Grund) */
function wochenmail_empfaenger(): array
{
    $wk = mail_week();
    $ok = []; $aus = [];
    foreach (customers_load()['customers'] as $c) {
        $g = wochenmail_grund($c);
        if ($g === '') $ok[] = versand_kunde_zeile($c, '', $wk); else $aus[] = versand_kunde_zeile($c, $g, $wk);
    }
    $nach = fn($a, $b) => strcasecmp($a['firma'], $b['firma']);
    usort($ok, $nach); usort($aus, $nach);
    return ['woche' => $wk, 'empfaenger' => $ok, 'ausgeschlossen' => $aus];
}
/* Wochenangebot an höchstens 20 Kunden senden (ein Teil): Ergebnis je Kunden-ID in der Reihenfolge von $ids.
   $week/$year müssen zur veröffentlichten Woche passen (sonst 409 – inzwischen wurde neu veröffentlicht). */
function wochenmail_senden(array $cfg, array $ids, string $note, int $week, int $year, array $preis = MAIL_PREIS_AUS): array
{
    $wk = mail_week();
    if (!$wk) fail('Es ist noch kein Angebot veröffentlicht.', 409);
    if ($week !== $wk['week'] || $year !== $wk['year']) fail('Inzwischen wurde ein anderes Angebot veröffentlicht. Bitte den Versand neu öffnen.', 409);
    $ids = array_slice(array_values(array_filter($ids, 'is_string')), 0, 20);
    $note = mb_substr(trim($note), 0, 1000);
    $jobs = []; $res = []; $map = [];
    foreach (customers_load()['customers'] as $c) {
        if (!in_array($c['id'], $ids, true)) continue;
        $map[$c['id']] = $c;
        $why = wochenmail_grund($c);
        if ($why !== '') { $res[$c['id']] = ['ok' => false, 'error' => $why, 'skipped' => true]; continue; }
        $jobs[$c['id']] = mail_job_for($c, 'woche', $note, $wk, $preis);
    }
    @set_time_limit(180);
    ignore_user_abort(true);
    $res = $res + ($jobs ? mail_send_many($cfg, $jobs) : []);
    $entries = [];
    foreach ($res as $id => $r) if (empty($r['skipped'])) $entries[] = ['kid' => $id, 'firma' => $map[$id]['firma'], 'to' => $map[$id]['email'], 'typ' => 'woche', 'ok' => $r['ok'], 'error' => $r['error'] ?? ''];
    if ($entries) mail_record($entries, $wk);
    $okN = count(array_filter($res, function ($r) { return $r['ok']; }));
    $bad = array_filter($res, function ($r) { return !$r['ok'] && empty($r['skipped']); });
    if ($res) audit('mail', "Wochenangebot KW {$wk['week']}/{$wk['year']}" . ($preis['an'] ? ' mit Preisänderung' : '') . " an $okN Kunden versendet" . ($bad ? ' (' . count($bad) . ' nicht zugestellt)' : ''),
        array_map(function ($id) use ($res, $map) { $r = $res[$id]; return ['k' => "c$id|woche", 'code' => $map[$id]['nr'] ?? '', 'name' => $map[$id]['firma'], 'f' => 'Wochenangebot', 'from' => '', 'to' => ($map[$id]['email'] ?? '') . ($r['ok'] ? '' : ' – ' . $r['error'])] + (empty($r['skipped']) ? [] : ['skip' => true]); }, array_keys($res)));
    $out = [];
    foreach ($ids as $id) $out[] = ['id' => $id] + ($res[$id] ?? ['ok' => false, 'error' => 'Kunde nicht gefunden']);
    return $out;
}
/* Sonderposten eines Angebots: Artikel (wie veröffentlicht), Empfänger (nur Kunden dieses Angebots, GR-005) mit Grund, Stand */
function sonderposten_empfaenger(array $def): array
{
    $pub = store_read('angebot');
    $items = array_map(function ($it) { return ['id' => $it['id'], 'code' => $it['code'] ?? '', 'name' => $it['name'], 'price' => (float)$it['price']['value'], 'regular' => $it['regular'] ?? null]; }, restposten_items($def));
    $rec = [];
    foreach (customers_load()['customers'] as $c) {
        if (!in_array($def['id'], customer_offers($c), true)) continue;
        $rec[] = ['id' => $c['id'], 'firma' => $c['firma'], 'nr' => $c['nr'] ?? '', 'email' => $c['email'] ?? '', 'reason' => restposten_reason($c, $def['id'])];
    }
    usort($rec, function ($a, $b) { return strcasecmp($a['firma'], $b['firma']); });
    return ['offer' => ['id' => $def['id'], 'name' => $def['name']], 'publishedAt' => $pub['publishedAt'] ?? null, 'items' => $items, 'recipients' => $rec];
}
/* Sonderposten an höchstens 200 Kunden des Angebots senden (ein Teil): Ergebnis je Kunden-ID. $publishedAt muss zum
   veröffentlichten Stand passen (sonst 409). */
function sonderposten_senden(array $cfg, array $def, array $ids, string $note, string $publishedAt): array
{
    $pub = store_read('angebot');
    if (!$pub || $publishedAt !== (string)($pub['publishedAt'] ?? '')) fail('Inzwischen wurde neu veröffentlicht. Bitte den Versand neu öffnen und die Sonderposten prüfen.', 409);
    $items = restposten_items($def);
    if (!$items) fail('In diesem Angebot sind keine Sonderposten veröffentlicht (oder alle ohne Bestand).', 409);
    $ids = array_slice(array_values(array_filter($ids, 'is_string')), 0, 200);
    $note = mb_substr(trim($note), 0, 1000);
    $jobs = []; $res = []; $map = [];
    foreach (customers_load()['customers'] as $c) {
        if (!in_array($c['id'], $ids, true)) continue;
        $map[$c['id']] = $c;
        $why = restposten_reason($c, $def['id']);
        if ($why !== '') { $res[$c['id']] = ['ok' => false, 'error' => $why, 'skipped' => true]; continue; }
        [$sub, $txt, $html] = mail_tpl_restposten($c, $def, $items, $note);
        $one = mail_base_url() . '/api/?action=abmelden1&t=' . rawurlencode(abmelde_token($c['id']));
        $jobs[$c['id']] = ['to' => $c['email'], 'name' => ($c['ansprechpartner'] ?? '') ?: $c['firma'], 'subject' => $sub, 'text' => $txt, 'html' => $html,
                           'headers' => ['List-Unsubscribe' => '<' . $one . '>', 'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click']];
    }
    @set_time_limit(300);
    ignore_user_abort(true);
    $res = $res + ($jobs ? mail_send_many($cfg, $jobs) : []);
    $entries = [];
    foreach ($res as $id => $r) if (empty($r['skipped'])) $entries[] = ['kid' => $id, 'firma' => $map[$id]['firma'], 'to' => $map[$id]['email'], 'typ' => 'restposten', 'ok' => $r['ok'], 'error' => $r['error'] ?? ''];
    if ($entries) mail_record($entries);
    $okN = count(array_filter($res, function ($r) { return $r['ok']; }));
    $bad = array_filter($res, function ($r) { return !$r['ok'] && empty($r['skipped']); });
    if ($res) audit('mail', "Sonderposten {$def['name']} (" . count($items) . " Artikel) an $okN Kunden versendet" . ($bad ? ' (' . count($bad) . ' nicht zugestellt)' : ''),
        array_map(function ($id) use ($res, $map) { $r = $res[$id]; return ['k' => "c$id|restposten", 'code' => $map[$id]['nr'] ?? '', 'name' => $map[$id]['firma'], 'f' => 'Sonderposten', 'from' => '', 'to' => ($map[$id]['email'] ?? '') . ($r['ok'] ? '' : ' – ' . $r['error'])] + (empty($r['skipped']) ? [] : ['skip' => true]); }, array_keys($res)));
    $out = [];
    foreach ($ids as $id) $out[] = ['id' => $id] + ($res[$id] ?? ['ok' => false, 'error' => 'Kunde nicht gefunden']);
    return $out;
}
/* Obergrenzen für das Sitzungsregister der Kunden (jede Anfrage eines angemeldeten Kunden liest es vollständig, also darf
   es nicht beliebig wachsen). Ohne Grenze bliebe jede Anmeldung bis zum Ende der Leerlaufzeit stehen, und ein einziger
   Zugang könnte durch wiederholtes Anmelden die Anfragen aller anderen Kunden verlangsamen.
   KSESS_MAX_ZUGANG ist die wichtige Grenze: ein Zugang verdrängt nur eigene Sitzungen (wie GERAET_MAX bei den vertrauten
   Geräten). KSESS_MAX ist nur das Netz darunter (wie ANMELDEORT_MAX bei den Anmeldeorten) und liegt weit über dem, was im
   Betrieb gleichzeitig anfällt. Verdrängt wird immer die am längsten nicht benutzte Sitzung; sie ist danach abgemeldet. */
const KSESS_MAX_ZUGANG = 10;     // gleichzeitige Sitzungen je Kundenzugang (die zuletzt benutzten bleiben)
const KSESS_MAX = 5000;          // Sitzungen aller Kunden zusammen

/* Register auf die Obergrenzen kürzen: erst je Zugang, dann insgesamt (die zuletzt benutzten bleiben) */
function ksess_begrenzen(array $r, string $kid): array
{
    $eigen = array_filter($r, fn($v) => is_array($v) && (string)($v['kid'] ?? '') === $kid);
    if (count($eigen) > KSESS_MAX_ZUGANG) {
        uasort($eigen, fn($a, $b) => (int)($a['seen'] ?? 0) <=> (int)($b['seen'] ?? 0));
        foreach (array_slice(array_keys($eigen), 0, count($eigen) - KSESS_MAX_ZUGANG) as $k) unset($r[$k]);
    }
    if (count($r) > KSESS_MAX) {
        uasort($r, fn($a, $b) => (int)($b['seen'] ?? 0) <=> (int)($a['seen'] ?? 0));
        $r = array_slice($r, 0, KSESS_MAX, true);
    }
    return $r;
}

/* Kunde anmelden (nach Passwortprüfung oder Einmal-Link) */
function kunde_sign_in(array $c, string $via = 'passwort'): void
{
    session_regenerate_id(true);
    kunde_clear();
    $_SESSION['kid'] = $c['id'];
    $_SESSION['ksv'] = (int)($c['login']['sv'] ?? 0);
    $_SESSION['kseen'] = time();
    $_SESSION['kcsrf'] = bin2hex(random_bytes(32));
    with_lock('kundensitzungen', function () use ($c) {
        $r = ksess_prune(store_read('kundensitzungen') ?? []);
        $sid = bin2hex(random_bytes(12));
        $r[$sid] = ['kid' => $c['id'], 'ip' => client_ip(), 'ua' => mb_substr((string)($_SERVER['HTTP_USER_AGENT'] ?? ''), 0, 240), 'created' => now(), 'seen' => time()];
        $r = ksess_begrenzen($r, (string)$c['id']);
        store_write('kundensitzungen', $r);
        $_SESSION['ksid'] = $sid;
    });
    $GLOBALS['KUNDE'] = $c;
    anmeldeort_record($c, $via);
}
