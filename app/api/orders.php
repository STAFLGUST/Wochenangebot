<?php
/* Shared order operations for the website and future app clients. */
if (realpath((string)($_SERVER['SCRIPT_FILENAME'] ?? '')) === __FILE__) { http_response_code(404); exit; }   // nur eingebunden, nie direkt aufrufbar
const ORDER_STATES = ['neu', 'in_bearbeitung', 'bestaetigt', 'erledigt', 'storniert'];
// erlaubte Statuswechsel; ohne Folgezustand ist ein Vorgang abgeschlossen (wie ORDER_NEXT in admin-verwaltung.js)
const ORDER_NEXT = ['neu' => ['in_bearbeitung', 'storniert'], 'in_bearbeitung' => ['neu', 'bestaetigt', 'storniert'], 'bestaetigt' => ['in_bearbeitung', 'erledigt', 'storniert'], 'erledigt' => [], 'storniert' => []];
function order_request_hash(array $body): string
{
    $canonical = function ($value) use (&$canonical) {
        if (!is_array($value)) return $value;
        if (!array_is_list($value)) ksort($value);
        return array_map($canonical, $value);
    };
    return hash('sha256', json_encode($canonical(array_intersect_key($body, array_flip(['angebot','publishedAt','termin','referenz','bemerkung','positions'])))));
}
/* Startseite des Dashboards („Heute für Sie“, lib/startseite.php): für Mitarbeiter, die Bestellwünsche bearbeiten dürfen,
   die neuen (noch nicht angenommenen) und die ihnen zugewiesenen in Bearbeitung – nur Anzahlen, keine Kundendaten. */
function angebot_startseite(array $me): array
{
    if (!may($me, 'bestellungen.sehen') || !may($me, 'bestellungen.bearbeiten')) return [];
    $neu = []; $meine = 0;
    foreach (store_read('bestellungen') ?? [] as $o) {
        $w = $o['workflow'] ?? 'neu';
        if ($w === 'neu') $neu[] = ortstag((string)($o['t'] ?? ''));
        elseif (in_array($w, ['in_bearbeitung', 'bestaetigt'], true) && (string)($o['assignee'] ?? '') === (string)$me['id']) $meine++;
    }
    $out = [];
    if ($neu) {
        $n = count($neu); $erster = min($neu);
        $out[] = ['art' => 'heute', 'titel' => $n === 1 ? 'Neuer Bestellwunsch' : "$n neue Bestellwünsche", 'detail' => 'ältester vom ' . startseite_de($erster),
                  'ziel' => 'orders', 'anzahl' => $n];
    }
    if ($meine) $out[] = ['art' => 'heute', 'titel' => $meine === 1 ? 'Bestellwunsch bei Ihnen in Bearbeitung' : "$meine Bestellwünsche bei Ihnen in Bearbeitung",
                          'detail' => 'Ihnen zugewiesen', 'ziel' => 'orders', 'anzahl' => $meine];
    return $out;
}

/* „Bestätigt“ ist eine interne Kennzeichnung und keine Auftragsbestätigung – Kunden sehen dort weiter „In Bearbeitung“. */
function order_state(array $o, bool $staff): string
{
    $w = $o['workflow'] ?? 'neu';
    return !$staff && $w === 'bestaetigt' ? 'in_bearbeitung' : $w;
}
function order_view(array $o, bool $staff): array
{
    $out = array_intersect_key($o, array_flip(['nr','t','firma','angebot','angebotName','week','year','positions','total','totalQty','onRequest','fracht','termin','referenz','bemerkung']));
    $out['workflow'] = order_state($o, $staff);
    $out['revision'] = (int)($o['revision'] ?? 1);
    if ($staff) {
        $out['mailPending'] = order_mail_offen($o);
        $out['outbox'] = order_outbox_view($o);
        $out['delivery'] = $o['status'] ?? 'neu';
        $out['deliveryError'] = $o['error'] ?? '';
        $out['assignee'] = $o['assignee'] ?? '';
        $out['note'] = $o['note'] ?? '';
        $out['history'] = $o['history'] ?? [];
        $out['kunde'] = $o['kunde'] ?? null;
        if (isset($o['archiviert'])) $out['archiviert'] = ['t' => $o['archiviert'], 'von' => $o['archiviertVon'] ?? ''];
    }
    return $out;
}
function order_receipt(array $o, bool $replayed = false): void
{
    respond(['ok' => true, 'apiVersion' => 1, 'nr' => $o['nr'], 'total' => $o['total'], 'totalQty' => $o['totalQty'],
        'positions' => count($o['positions']), 'onRequest' => $o['onRequest'], 'fracht' => $o['fracht'] ?? null, 'copy' => !empty($o['kopie']) ? ($o['kunde']['email'] ?? null) : null,
        'delivery' => $o['status'] ?? 'neu', 'replayed' => $replayed,
        // „eingegangen“ (Postausgang, lib/postausgang.php): Kopie geht in Kürze an diese Adresse (nur wenn eingeschaltet)
        // Kundenseite ab Trennstufe 2: nur die gekürzte Adresse (die volle kennt nur die Mitarbeiterseite)
        'copyPlanned' => ($o['status'] ?? '') === 'eingegangen' && order_settings()['copy'] ? (filter_var($o['kunde']['email'] ?? '', FILTER_VALIDATE_EMAIL) ? $o['kunde']['email'] : (($o['kunde']['emailMaske'] ?? '') ?: null)) : null]);
}
function order_replay(array $all, string $kid, string $key, string $hash): void
{
    if ($key === '') return;
    foreach ($all as $o) if (($o['kid'] ?? '') === $kid && ($o['requestId'] ?? '') === $key) {
        if (!hash_equals((string)($o['requestHash'] ?? ''), $hash)) fail('Diese Übermittlungskennung wurde bereits für einen anderen Bestellwunsch verwendet.', 409);
        order_receipt($o, true); // Never send another email or create another order on a retry.
    }
}
/* ---------------- Archiv (Inhaber 07.12.2026: Bestellwünsche 10 Jahre aufbewahren, archiviert) ----------------
   Abgeschlossene Vorgänge ohne offene E-Mail wandern nach bestellungen-archiv/<Jahr der Nummer> (nur Mitarbeiterseite):
   automatisch ORDER_ARCHIV_TAGE nach der letzten Änderung (Durchsicht des Postausgangs) oder per Knopf sofort – frühestens
   einen Tag nach dem Eingang, solange der Wiederholungsschutz (order_replay) und die Tagesgrenze sie noch brauchen. So wächst
   „bestellungen“ (Kundenseite, bei jedem Bestellwunsch ganz gelesen) nicht mehr ohne Grenze. Die höchste Nummer bleibt
   aktiv: aus ihr zählt die Kundenseite – auch die Vorversion – die nächste. */
const ORDER_ARCHIV_TAGE = 90;
const ORDER_ARCHIV_JAHRE = 10;   // Aufbewahrung ab Ende des Jahres
/* [Jahr, laufende Nummer] einer Vorgangsnummer B-<Jahr>-<Nummer>, sonst null */
function order_nr_teile(string $nr): ?array
{
    return preg_match('/^B-(\d{4})-(\d+)$/', $nr, $m) ? [$m[1], (int)$m[2]] : null;
}
/* E-Mails eines Vorgangs, die nicht vom Mailserver angenommen sind (wartend, laufend oder fehlgeschlagen) */
function order_mail_offen(array $o): int
{
    return count(array_filter($o['outbox'] ?? [], fn($j) => ($j['state'] ?? '') !== 'sent'));
}
function order_archiv_jahre(): array
{
    $j = array_values(array_filter(array_map('basename', store_names('bestellungen-archiv')), fn($x) => preg_match('/^\d{4}$/', $x)));
    rsort($j);
    return $j;
}
function order_archiv_lesen(string $jahr): array
{
    $d = store_read('bestellungen-archiv/' . $jahr);
    return is_array($d) && is_array($d['bestellungen'] ?? null) ? $d : ['aufbewahrenBis' => ((int)$jahr + ORDER_ARCHIV_JAHRE) . '-12-31', 'bestellungen' => []];
}
/* Archiviert alle fälligen Vorgänge ($sofort: ohne die Frist ORDER_ARCHIV_TAGE), protokolliert und gibt die Anzahl zurück.
   Zwei Schritte, jeder für sich gespeichert (die Dokumente liegen in verschiedenen Bereichen, ADR-007): erst das Archiv – ein
   Vorgang, den es schon gibt, wird durch die neuere Fassung ersetzt –, dann aus der Liste nur, was dort noch in derselben
   Revision steht. Ein Abbruch dazwischen lässt einen Vorgang doppelt stehen; der nächste Lauf räumt ihn ab. */
function order_archivieren(bool $sofort, ?array $wer = null): int
{
    $all = store_read('bestellungen') ?? [];   // Auswahl ohne Sperre: der Postausgang ruft dies alle 10 Minuten auf
    $letzte = null;
    foreach ($all as $o) if (($t = order_nr_teile((string)($o['nr'] ?? ''))) && (!$letzte || $t > $letzte)) $letzte = $t;   // [Jahr, Nummer] der Reihe nach
    $grenze = time() - ORDER_ARCHIV_TAGE * 86400;
    $weg = [];
    foreach ($all as $o) {
        $t = order_nr_teile((string)($o['nr'] ?? ''));
        if (!$t || $t === $letzte || (ORDER_NEXT[$o['workflow'] ?? 'neu'] ?? null) !== [] || order_mail_offen($o)) continue;
        if (strtotime((string)($o['t'] ?? '')) > time() - 86400) continue;
        $h = $o['history'] ?? [];
        if (!$sofort && strtotime((string)($h ? end($h)['t'] : $o['t'])) > $grenze) continue;
        $weg[$t[0]][$o['nr']] = $o;
    }
    if (!$weg) return 0;
    $von = $wer['name'] ?? (current_user()['name'] ?? '');
    foreach ($weg as $jahr => $liste) with_lock('bestellungen-archiv', function () use ($jahr, $liste, $von) {
        $d = order_archiv_lesen((string)$jahr);
        $d += ['jahr' => (int)$jahr];
        $stelle = array_flip(array_column($d['bestellungen'], 'nr'));
        foreach ($liste as $nr => $o) {
            $o += ['archiviert' => now(), 'archiviertVon' => $von];
            if (isset($stelle[$nr])) $d['bestellungen'][$stelle[$nr]] = $o; else $d['bestellungen'][] = $o;
        }
        store_write('bestellungen-archiv/' . $jahr, $d);
    });
    $rev = [];
    foreach ($weg as $liste) foreach ($liste as $nr => $o) $rev[$nr] = (int)($o['revision'] ?? 1);
    $n = with_lock('bestellungen', function () use ($rev) {
        $all = store_read('bestellungen') ?? [];
        $rest = array_values(array_filter($all, fn($o) => ($rev[(string)($o['nr'] ?? '')] ?? null) !== (int)($o['revision'] ?? 1)));
        if (count($rest) !== count($all)) store_write('bestellungen', $rest);
        return count($all) - count($rest);
    });
    if ($n) audit('bestellung', $n . ' abgeschlossene Bestellwünsche archiviert', [], $wer);
    return $n;
}

function orders_action(string $action): bool
{
    $c = null;
    $customer = in_array($action, ['kunde_bestellungen', 'kunde_bestellung_detail'], true);
    if (!$customer && !in_array($action, ['bestellungen', 'bestellung', 'bestellung_save', 'bestellung_mail_retry', 'bestellungen_archivieren'], true)) return false;
    header('Cache-Control: private, no-store');
    if ($customer) {
        $c = current_customer();
        if (!$c) fail('Bitte anmelden.', 401);
        if (!empty($c['login']['mustChange'])) fail('Bitte zuerst ein eigenes Passwort festlegen.', 403);
    } else $me = in_array($action, ['bestellung_save', 'bestellung_mail_retry', 'bestellungen_archivieren'], true) ? require_perm('bestellungen.bearbeiten', true) : require_perm('bestellungen.sehen');
    if ($action === 'bestellungen_archivieren') {
        if ((body()['confirm'] ?? false) !== true) fail('Ausdrückliche Bestätigung erforderlich.', 422);
        respond(['ok' => true, 'anzahl' => order_archivieren(true)]);
    }
    if ($action === 'bestellung_mail_retry') {
        $b = body();
        if (!is_string($b['nr'] ?? null) || !is_string($b['jobId'] ?? null) || !is_int($b['attempts'] ?? null) || ($b['confirm'] ?? false) !== true) fail('Versandauftrag und ausdrückliche Bestätigung erforderlich.', 422);
        $o = order_outbox_send($b['nr'], $b['jobId'], $b['attempts'], $me['name'], true);
        audit('bestellung', 'E-Mail-Versand geprüft/erneut versucht: ' . $o['nr']);
        respond(['ok'=>true, 'order'=>order_view($o, true)]);
    }
    if ($action === 'bestellung_save') {
        $b = body();
        foreach (['nr','workflow','assignee','note'] as $field) if (!is_string($b[$field] ?? null)) fail('Ungültiges Feld: ' . $field, 422);
        $result = with_lock('bestellungen', function () use ($b, $me) {
            $all = store_read('bestellungen') ?? [];
            foreach ($all as $i => $o) if ($o['nr'] === (string)($b['nr'] ?? '')) {
                if (!is_int($b['revision'] ?? null) || $b['revision'] !== (int)($o['revision'] ?? 1)) fail('Der Bestellwunsch wurde inzwischen geändert. Bitte neu laden.', 409);
                $state = (string)($b['workflow'] ?? '');
                $from = $o['workflow'] ?? 'neu';
                if (!in_array($state, ORDER_STATES, true) || ($state !== $from && !in_array($state, ORDER_NEXT[$from] ?? [], true))) fail('Dieser Statuswechsel ist nicht möglich.', 422);
                $assignee = (string)($b['assignee'] ?? '');
                // nur eine geänderte Zuweisung prüfen: ein inzwischen deaktivierter Bearbeiter darf den Vorgang nicht blockieren
                if ($assignee !== '' && $assignee !== (string)($o['assignee'] ?? '')) {
                    $valid = false;
                    foreach (users_load() as $u) if ($u['id'] === $assignee && !empty($u['active']) && may($u, 'bestellungen.bearbeiten')) $valid = true;
                    if (!$valid) fail('Bitte einen aktiven Bearbeiter wählen.', 422);
                }
                $note = trim((string)($b['note'] ?? ''));
                if (mb_strlen($note) > 2000) fail('Interne Notiz ist zu lang (höchstens 2.000 Zeichen).', 422);
                $o['workflow'] = $state; $o['assignee'] = $assignee; $o['note'] = $note;
                $o['revision'] = (int)($o['revision'] ?? 1) + 1;
                $o['history'][] = ['t'=>now(), 'by'=>$me['name'], 'from'=>$from, 'to'=>$state, 'assignee'=>$assignee, 'note'=>$note];
                $all[$i] = $o; store_write('bestellungen', $all);
                return order_view($o, true);
            }
            fail('Bestellwunsch nicht gefunden.', 404);
        });
        audit('bestellung', 'Bestellwunsch ' . $result['nr'] . ': ' . $result['workflow']);
        respond(['ok'=>true, 'apiVersion'=>1, 'order'=>$result]);
    }
    // Archiv eines Jahres (nur Mitarbeiter, nur lesen)
    $jahr = (string)($_GET['archiv'] ?? '');
    if ($jahr !== '' && ($customer || !preg_match('/^\d{4}$/', $jahr))) fail('Ungültiges Archiv.', 422);
    $archiv = $jahr === '' ? null : order_archiv_lesen($jahr);
    $all = array_values(array_filter($archiv ? $archiv['bestellungen'] : (store_read('bestellungen') ?? []), fn($o) => !$customer || ($o['kid'] ?? '') === $c['id']));
    if (in_array($action, ['bestellung','kunde_bestellung_detail'], true)) {
        foreach ($all as $o) if ($o['nr'] === (string)($_GET['nr'] ?? '')) respond(['ok'=>true,'apiVersion'=>1,'order'=>order_view($o, !$customer)]);
        fail('Bestellwunsch nicht gefunden.', 404);
    }
    $q = mb_substr(trim((string)($_GET['q'] ?? '')), 0, 100);   // Suchregel der Plattform (such_passt, lib/kern.php)
    $state = (string)($_GET['workflow'] ?? '');
    if ($state !== '' && !in_array($state, ORDER_STATES, true)) fail('Ungültiger Status.', 422);
    $all = array_values(array_filter(array_reverse($all), fn($o) => ($state === '' || order_state($o, !$customer) === $state) && such_passt($q, [$o['nr'], $o['firma'], $o['referenz'] ?? '', $o['kunde']['nr'] ?? ''])));
    $offset = max(0, min(1000000, (int)($_GET['offset'] ?? 0))); $limit = max(1, min(100, (int)($_GET['limit'] ?? 25)));
    $rows = array_map(fn($o) => order_view($o, !$customer), array_slice($all, $offset, $limit));
    // List responses omit position arrays; detail endpoint delivers the immutable snapshot.
    foreach ($rows as &$row) { $row['positionCount'] = count($row['positions'] ?? []); unset($row['positions'], $row['history'], $row['note'], $row['kunde'], $row['outbox']); } unset($row);
    $out = ['ok'=>true,'apiVersion'=>1,'orders'=>$rows,'total'=>count($all),'offset'=>$offset,'limit'=>$limit];
    if (!$customer) $out += ['archivJahre' => order_archiv_jahre(), 'archivTage' => ORDER_ARCHIV_TAGE, 'aufbewahrenBis' => $archiv['aufbewahrenBis'] ?? null];
    if (!$customer) $out['assignees'] = array_values(array_map(fn($u) => ['id'=>$u['id'],'name'=>$u['name']], array_filter(users_load(), fn($u) => !empty($u['active']) && may($u, 'bestellungen.bearbeiten'))));
    respond($out);
}
