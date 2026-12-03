<?php
declare(strict_types=1);
/* Einzelangebote: ein Angebot für genau einen Kunden (Angebot bearbeiten → Einzelangebote).
   Dokument „einzelangebote“: { seq: {Jahr: Nummer}, list: [Einzelangebot] }.
   Einzelangebot: { id, nr (E-JJJJ-0001), kid, titel, gueltigBis, hinweis, positions: [{ code, name, qty, price, notiz, partie? }],
                    status (entwurf|freigegeben|zurueckgezogen), revision, created(By), changed(By), freigegebenAt, gesendet: [...],
                    design? (gespeichertes Design, module/angebot/design.php – setzt nur design_setzen),
                    designFreigegeben? (Schnappschuss des Layouts für den Kunden – bei Freigabe und beim Speichern eines freigegebenen
                    Einzelangebots, design_einzel_freigeben; GR-106),
                    empfaenger? (seit 03.12.2026: Empfänger ohne Kundenzugang – { firma, ansprechpartner, plz, ort },
                    Schnappschuss beim Speichern; kid ist dann kein Kunde der Stammdaten, sondern der Schlüssel des Aufrufers,
                    z. B. Interessent oder Kontakt der Akquise im CRM. Solche Angebote gehen nur per E-Mail, nie ins Portal, ohne
                    Partien; gesendet wird nur an Adressen, die der Aufrufer nennt (er kennt den Stand des Kontakts – der
                    Eingabebereich sendet sie nicht). Sie stehen im internen Dokument „einzelangebote-intern“, siehe einzel_load) }
   partie (optional, seit 13.11.2026): { lot, mhd, kg } – eine eingelagerte Partie des Bestands, die diese Position anbietet.
   Schnappschuss beim Zuordnen (GR-106): danach unverändert gespeichert, spätere Bestandsänderungen ändern das Angebot nicht.
   Freigegebene, gültige Einzelangebote sieht der Kunde im Portal als eigenes Angebot (Kennung „e-<id>“) und kann daraus
   bestellen; Preise rechnet der Server aus dem Einzelangebot (Regel 10). Den Bestand sieht der Kunde nie (GR-001) – einzige
   Ausnahme (Entscheidung des Inhabers 13.11.2026): ausdrücklich angebotene Partien zeigen ihm Charge, MHD und Menge dieses
   Schnappschusses; nie Einkaufspreise (GR-008), nie weitere Partien. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const EINZEL_STATUS = ['entwurf', 'freigegeben', 'zurueckgezogen'];
const EINZEL_MAX_POS = 300;
const EINZEL_EMPFAENGER = ['firma' => 120, 'ansprechpartner' => 120, 'plz' => 10, 'ort' => 80];   // Feld => Länge

/* Alle Einzelangebote. Die für Empfänger ohne Kundenzugang (empfaenger) braucht die Kundenseite nie – „einzelangebote“ geht
   aber als Kopie zu ihr (ADR-007): sie stehen deshalb im internen Dokument „einzelangebote-intern“ und kommen hier dazu,
   soweit dieser Server es sieht (wie kunden/kundenstamm). Geschrieben wird nur über einzel_save. */
function einzel_load(): array
{
    $d = store_read('einzelangebote');
    $list = is_array($d['list'] ?? null) ? $d['list'] : [];
    $intern = store_sichtbar('einzelangebote-intern') ? store_read('einzelangebote-intern') : null;
    $da = array_flip(array_column($list, 'id'));   // nach einem Abbruch zwischen beiden Schreibvorgängen gewinnt das veröffentlichte
    foreach (is_array($intern['list'] ?? null) ? $intern['list'] : [] as $e) if (!isset($da[$e['id']])) $list[] = $e;
    return ['seq' => is_array($d['seq'] ?? null) ? $d['seq'] : [], 'list' => $list];
}
/* Speichern (innerhalb von with_lock('einzelangebote')): Einzelangebote mit Empfänger ohne Kundenzugang ins interne Dokument,
   alle anderen samt Nummernkreis wie bisher – nie store_write('einzelangebote', …) mit der Liste aus einzel_load */
function einzel_save(array $d): void
{
    $ohne = fn($e) => isset($e['empfaenger']);
    $intern = array_values(array_filter($d['list'], $ohne));
    $d['list'] = array_values(array_filter($d['list'], fn($e) => !$ohne($e)));
    store_write('einzelangebote', $d);
    if ($intern !== (store_read('einzelangebote-intern')['list'] ?? [])) store_write('einzelangebote-intern', ['list' => $intern]);
}
function einzel_find(array $d, string $id): ?int
{
    foreach ($d['list'] as $i => $e) if (($e['id'] ?? '') === $id) return $i;
    return null;
}
function einzel_titel(array $e): string { return ($e['titel'] ?? '') !== '' ? $e['titel'] : 'Einzelangebot ' . $e['nr']; }
function einzel_gueltig(array $e): bool { return empty($e['gueltigBis']) || $e['gueltigBis'] >= date('Y-m-d'); }
function einzel_sichtbar(array $e): bool { return ($e['status'] ?? '') === 'freigegeben' && einzel_gueltig($e); }
/* Stand der Freigabe (Millisekunden, immer später als der vorige): Bestellwünsche auf einen älteren Stand werden abgewiesen */
function einzel_stand(?string $prev): string
{
    $t = (int)floor(microtime(true) * 1000);
    if ($prev && ($p = DateTimeImmutable::createFromFormat('Y-m-d\TH:i:s.v\Z', $prev, new DateTimeZone('UTC')))) $t = max($t, (int)$p->format('Uv') + 1);
    return gmdate('Y-m-d\TH:i:s', intdiv($t, 1000)) . sprintf('.%03dZ', $t % 1000);
}

/* Eingaben prüfen (Kopf und Positionen). $empfaenger: Empfänger ohne Kundenzugang vom Aufrufer (id = kid) statt eines Kunden
   der Stammdaten – gespeichert wird sein Schnappschuss (EINZEL_EMPFAENGER) */
function einzel_clean(array $b, ?array $empfaenger = null): array
{
    $kid = is_string($empfaenger['id'] ?? $b['kid'] ?? null) ? ($empfaenger['id'] ?? $b['kid']) : '';
    $c = $empfaenger;
    if ($c === null) foreach (customers_load()['customers'] as $x) if ($x['id'] === $kid) $c = $x;
    if (!$c || $kid === '') throw new InvalidArgumentException('Bitte einen Kunden wählen.');
    $snap = null;
    if ($empfaenger !== null) {
        foreach (EINZEL_EMPFAENGER as $f => $max) $snap[$f] = s($empfaenger[$f] ?? '', $max) ?? '';
        if ($snap['firma'] === '') throw new InvalidArgumentException('Der Empfänger braucht einen Firmennamen.');
    }
    $bis = (string)($b['gueltigBis'] ?? '');
    if ($bis !== '') {
        $d = DateTimeImmutable::createFromFormat('!Y-m-d', $bis);
        if (!$d || $d->format('Y-m-d') !== $bis) throw new InvalidArgumentException('Bitte ein gültiges Datum für „gültig bis“ angeben.');
    }
    $pos = [];
    $in = is_array($b['positions'] ?? null) ? $b['positions'] : [];
    if (count($in) > EINZEL_MAX_POS) throw new InvalidArgumentException('Zu viele Positionen (höchstens ' . EINZEL_MAX_POS . ').');
    foreach ($in as $p) {
        if (!is_array($p)) continue;
        $code = s($p['code'] ?? '', 20) ?? '';
        if ($code !== '' && !preg_match('#^[0-9A-Za-z./-]+$#', $code)) throw new InvalidArgumentException('Ungültige Artikelnummer in den Positionen.');
        $name = s($p['name'] ?? null, 200, false);
        if ($name === null || $name === '') throw new InvalidArgumentException('Jede Position braucht eine Bezeichnung.');
        $price = $p['price'] ?? null;
        if ($price !== null && $price !== '') {
            if (!is_numeric($price) || (float)$price < 0 || (float)$price >= 100000) throw new InvalidArgumentException("Ungültiger Preis bei „{$name}“.");
            $price = round((float)$price, 2);
        } else $price = null;   // Preis auf Anfrage
        $qty = $p['qty'] ?? null;
        if ($qty !== null && $qty !== '') {
            if (!is_numeric($qty)) throw new InvalidArgumentException("Ungültige Menge bei „{$name}“ (0,01 bis 99.999 kg).");
            $qty = round((float)$qty, 2);   // erst runden, dann prüfen – sonst würde 0,004 als „0 kg“ gespeichert
            if ($qty <= 0 || $qty > 99999) throw new InvalidArgumentException("Ungültige Menge bei „{$name}“ (0,01 bis 99.999 kg).");
        } else $qty = null;
        $row = ['code' => $code, 'name' => $name, 'qty' => $qty, 'price' => $price, 'notiz' => s($p['notiz'] ?? '', 200) ?? ''];
        /* Partie: vom Browser zählt nur die Partienummer – MHD und Menge übernimmt der Server aus dem Bestand bzw. aus dem
           gespeicherten Schnappschuss (einzel_partien_aufloesen) */
        if (($p['partie'] ?? null) !== null) {
            $lot = is_array($p['partie']) ? s($p['partie']['lot'] ?? null, 20, false) : null;
            if ($lot === null) throw new InvalidArgumentException("Ungültige Partie bei „{$name}“.");
            if ($code === '') throw new InvalidArgumentException("Eine Partie lässt sich nur einer Position mit Artikelnummer zuordnen („{$name}“).");
            // Charge, MHD und Menge zeigt die Ausnahme von GR-001 nur dem Kunden des Angebots (Inhaber 13.11.2026)
            if ($snap !== null) throw new InvalidArgumentException("Partien lassen sich nur Kunden der Stammdaten anbieten – „{$name}“ bitte ohne Partie.");
            $row['partie'] = ['lot' => $lot];
        }
        $pos[] = $row;
    }
    return [$c, ['kid' => $kid, 'empfaenger' => $snap, 'titel' => s($b['titel'] ?? '', 120) ?? '', 'gueltigBis' => $bis !== '' ? $bis : null,
                 'hinweis' => mb_substr(trim(str_replace("\r", '', preg_replace('/[\x00-\x08\x0b-\x1f]/u', '', (string)($b['hinweis'] ?? '')) ?? '')), 0, 1000),
                 'positions' => $pos]];
}
/* ---------- Partien (Entscheidung des Inhabers 13.11.2026, GR-001 Version 2) ----------
   Eingelagerte Partien des Bestands je Artikel: code_key → Partienummer → { lot, mhd, kg }. Nur Partien mit Nummer; kommt
   eine Nummer bei einem Artikel mehrfach vor, zählen die Mengen zusammen (frühestes MHD). Nie Einkaufspreise (GR-008).
   Das Angebot ist Leser des Dokuments „bestand“ (regeln/datenverantwortung.toml) – wie die Artikelsuche einzel_artikel(). */
function einzel_bestand_partien(): array
{
    $out = [];
    foreach ((store_read('bestand')['articles'] ?? []) as $a) {
        $k = code_key((string)($a['code'] ?? ''));
        foreach (($a['lots'] ?? []) as $l) {
            $lot = (string)($l['lot'] ?? '');
            if ($lot === '') continue;
            $kg = round((float)($l['kg'] ?? 0), 3);
            $mhd = is_string($l['mhd'] ?? null) ? $l['mhd'] : null;
            if (!isset($out[$k][$lot])) { $out[$k][$lot] = ['lot' => $lot, 'mhd' => $mhd, 'kg' => $kg]; continue; }
            $x = &$out[$k][$lot];
            $x['kg'] = round($x['kg'] + $kg, 3);
            if ($mhd !== null && ($x['mhd'] === null || $mhd < $x['mhd'])) $x['mhd'] = $mhd;
            unset($x);
        }
    }
    return $out;
}
/* Partien der Positionen auflösen ($alt: bisher gespeichertes Einzelangebot oder null). Gleiche Partie desselben Artikels wie
   bisher: der gespeicherte Schnappschuss bleibt (GR-106) – auch wenn sich der Bestand inzwischen geändert hat oder die Partie
   verkauft ist. Neue Zuordnung: nur mit Recht „bestand.sehen“ (403), Partie muss zum Artikel gehören und eingelagert sein
   (422); Schnappschuss aus dem Bestand. Angebotene Menge höchstens die Menge der Partie (422); jede Partie nur einmal. */
function einzel_partien_aufloesen(array $pos, ?array $alt, array $me): array
{
    $vorher = [];
    foreach (($alt['positions'] ?? []) as $p) {
        if (is_array($p['partie'] ?? null) && ($p['partie']['lot'] ?? '') !== '') $vorher[code_key((string)$p['code']) . '|' . $p['partie']['lot']] = $p['partie'];
    }
    $bestand = null; $belegt = [];
    foreach ($pos as $i => $p) {
        if (!isset($p['partie'])) continue;
        $lot = $p['partie']['lot'];
        $schluessel = code_key($p['code']) . '|' . $lot;
        if (isset($belegt[$schluessel])) fail("Die Partie „{$lot}“ steht schon in einer anderen Position. Jede Partie lässt sich nur einmal anbieten.", 422);
        $belegt[$schluessel] = true;
        $snap = $vorher[$schluessel] ?? null;
        if ($snap === null) {
            if (!may($me, 'bestand.sehen')) fail('Partien zuordnen darf nur, wer den Bestand ansehen darf (Recht „Bestand ansehen“).', 403);
            $bestand ??= einzel_bestand_partien();
            $l = $bestand[code_key($p['code'])][$lot] ?? null;
            if ($l === null) fail("Die Partie „{$lot}“ gehört nicht zum Artikel {$p['code']} oder ist nicht mehr im Bestand.", 422);
            if (!($l['kg'] > 0)) fail("Die Partie „{$lot}“ hat keinen Bestand.", 422);
            $snap = $l;
        }
        $snap = ['lot' => (string)$snap['lot'], 'mhd' => $snap['mhd'] ?? null, 'kg' => round((float)$snap['kg'], 3)];   // nur diese Felder (nie EK)
        if ($p['qty'] !== null && $p['qty'] > $snap['kg'] + 1e-9) {
            fail('Die Menge bei „' . $p['name'] . '“ (' . de_qty($p['qty']) . ' kg) ist größer als die Partie ' . $lot . ' (' . de_qty($snap['kg']) . ' kg).', 422);
        }
        $pos[$i]['partie'] = $snap;
    }
    return $pos;
}
/* Für den Kunden angebotene Menge einer Partie-Position: eingetragene Menge, sonst die ganze Partie (Schnappschuss, auf zwei
   Stellen abgerundet – angezeigt wird nie mehr als die Partie) */
function einzel_partie_menge(array $p): float { return $p['qty'] !== null ? (float)$p['qty'] : floor((float)($p['partie']['kg'] ?? 0) * 100 + 1e-6) / 100; }
/* Partieangaben für Kunde, Druck, PDF und E-Mail: „Charge P-0002 · MHD 04.12.2026 · 25,00 kg“ */
function einzel_partie_teile(array $p, bool $mitMenge = true): array
{
    $t = ['Charge ' . $p['partie']['lot']];
    if (!empty($p['partie']['mhd'])) $t[] = 'MHD ' . date('d.m.Y', strtotime($p['partie']['mhd']));
    if ($mitMenge) $t[] = de_qty(einzel_partie_menge($p)) . ' kg';
    return $t;
}
function einzel_partie_text(array $p, bool $mitMenge = true): string { return implode(' · ', einzel_partie_teile($p, $mitMenge)); }
/* Summen (Positionen mit Menge und Preis; Partie ohne eingetragene Menge zählt mit der ganzen Partie) */
function einzel_summe(array $e): array
{
    $kg = 0.0; $sum = 0.0;
    foreach ($e['positions'] ?? [] as $p) {
        $q = $p['qty'] ?? (is_array($p['partie'] ?? null) ? einzel_partie_menge($p) : null);
        if ($q === null) continue;
        $kg += $q;
        if ($p['price'] !== null) $sum += round(round($p['price'] * 100) * $q) / 100;
    }
    return ['kg' => round($kg, 2), 'summe' => round($sum, 2)];
}
/* Kunde eines Einzelangebots: der Kunde der Stammdaten – oder der mitgespeicherte Empfänger ohne Kundenzugang (empfaenger) */
function einzel_kunde(array $e, ?array $kunden = null): ?array
{
    $kunden ??= einzel_kunden_map();
    return $kunden[$e['kid']] ?? (is_array($e['empfaenger'] ?? null) ? ['id' => $e['kid'], 'ohneZugang' => true] + $e['empfaenger'] : null);
}
/* Ansicht für den Eingabebereich (mit Kundenname) */
function einzel_view(array $e, array $kunden): array
{
    $c = einzel_kunde($e, $kunden);
    return $e + ['firma' => $c['firma'] ?? '(Kunde gelöscht)', 'kundeNr' => $c['nr'] ?? '', 'email' => $c['email'] ?? '', 'hatZugang' => !empty($c['login']['active']),
                 'sichtbar' => einzel_sichtbar($e), 'summen' => einzel_summe($e)];
}
function einzel_kunden_map(): array
{
    $m = [];
    foreach (customers_load()['customers'] as $c) $m[$c['id']] = $c;
    return $m;
}

/* ---------- Schnittstelle für Eingabebereich und CRM (regeln/datenverantwortung.toml: CRM liest und schreibt nur hierüber) ----------
   Die Aktionen einzel_* (Angebot bearbeiten → Einzelangebote) und crm_einzel_* (CRM, Kunden-Pop-up) prüfen Rechte und Kunden
   und rufen diese Funktionen auf – Anlegen, Ändern, Freigeben, Löschen und Versand gibt es so nur an einer Stelle. */

/* Liste ohne Positionen (mit Anzahl), zuletzt geändert zuerst – alle bzw. nur die eines Kunden ($kid) */
function einzel_liste(?string $kid = null): array
{
    $k = einzel_kunden_map();
    $list = [];
    foreach (einzel_load()['list'] as $e) {
        if ($kid !== null && ($e['kid'] ?? '') !== $kid) continue;
        $v = einzel_view($e, $k); $v['positionCount'] = count($e['positions']); unset($v['positions']);
        $list[] = $v;
    }
    usort($list, function ($a, $b) { return strcmp((string)$b['changed'], (string)$a['changed']); });
    return $list;
}
/* Ein Einzelangebot (Rohdaten) oder null */
function einzel_holen(string $id): ?array
{
    $d = einzel_load();
    $i = einzel_find($d, $id);
    return $i === null ? null : $d['list'][$i];
}
/* Anlegen ($b['id'] leer: neue Nummer E-JJJJ-0001) oder ändern (mit revision, sonst 409); Protokoll; Ansicht zurück.
   $empfaenger (erweitert 03.12.2026 für das CRM): Empfänger ohne Kundenzugang statt eines Kunden der Stammdaten – ['id' => Schlüssel
   des Aufrufers, 'firma', 'ansprechpartner', 'plz', 'ort']; der Aufrufer prüft, dass es ihn gibt.
   Nie aus dem Browser: die Aktionen des Eingabebereichs übergeben ihn nicht. Wird ein solches Angebot dort bearbeitet (gleiche
   kid), bleibt sein gespeicherter Empfänger; ein dort gewählter Kunde der Stammdaten ersetzt ihn. */
function einzel_speichern(array $b, array $me, ?array $empfaenger = null): array
{
    $id = is_string($b['id'] ?? null) ? $b['id'] : '';
    if ($empfaenger === null && $id !== '' && ($alt = einzel_holen($id)) && is_array($alt['empfaenger'] ?? null) && ($b['kid'] ?? null) === $alt['kid']) $empfaenger = ['id' => $alt['kid']] + $alt['empfaenger'];
    [$c, $data] = einzel_clean($b, $empfaenger);
    if ($data['empfaenger'] === null) unset($data['empfaenger']);
    $e = with_lock('einzelangebote', function () use ($id, $b, $data, $me) {
        $d = einzel_load();
        $i = $id === '' ? null : einzel_find($d, $id);
        if ($id !== '' && $i === null) fail('Einzelangebot nicht gefunden.', 404);
        if ($i !== null && (!is_int($b['revision'] ?? null) || $b['revision'] !== (int)$d['list'][$i]['revision'])) fail('Das Einzelangebot wurde inzwischen geändert. Bitte neu laden.', 409);
        $data['positions'] = einzel_partien_aufloesen($data['positions'], $i === null ? null : $d['list'][$i], $me);
        if ($id === '') {
            $y = date('Y');
            $n = (int)($d['seq'][$y] ?? 0) + 1;
            $d['seq'][$y] = $n;
            $e = ['id' => bin2hex(random_bytes(5)), 'nr' => sprintf('E-%s-%04d', $y, $n)] + $data
               + ['status' => 'entwurf', 'revision' => 1, 'created' => now(), 'createdBy' => $me['name'], 'changed' => now(), 'changedBy' => $me['name'], 'freigegebenAt' => null, 'gesendet' => []];
            $d['list'][] = $e;
        } else {
            $e = $d['list'][$i];
            if (!isset($data['empfaenger'])) unset($e['empfaenger']);   // jetzt ein Kunde der Stammdaten
            $e = array_merge($e, $data, ['revision' => (int)$e['revision'] + 1, 'changed' => now(), 'changedBy' => $me['name']]);
            if ($e['status'] === 'freigegeben' && !$e['positions']) fail('Ein im Portal freigegebenes Einzelangebot braucht mindestens eine Position. Bitte zuerst die Freigabe beenden.', 422);
            if ($e['status'] === 'freigegeben') {   // Kunde sieht die Änderung sofort (auch ein inzwischen gespeichertes Design); alte Bestellstände werden abgewiesen
                $e['freigegebenAt'] = einzel_stand($e['freigegebenAt'] ?? null);
                $e = design_einzel_freigeben($e);
            }
            $d['list'][$i] = $e;
        }
        einzel_save($d);
        return $e;
    });
    $mitPartie = count(array_filter($e['positions'], fn($p) => isset($p['partie'])));
    audit('einzelangebot', "Einzelangebot {$e['nr']} für „{$c['firma']}“ " . ($id === '' ? 'angelegt' : 'gespeichert') . ' (' . count($e['positions']) . ' Positionen'
        . ($mitPartie ? ', davon ' . $mitPartie . ' mit Partie' : '') . ')');
    return einzel_view($e, einzel_kunden_map());
}
/* Status setzen: entwurf, freigegeben (Portal, braucht Positionen und Gültigkeit), zurueckgezogen; Ansicht zurück */
function einzel_status_setzen(array $b, array $me): array
{
    $status = (string)($b['status'] ?? '');
    if (!in_array($status, EINZEL_STATUS, true)) fail('Ungültiger Status.', 422);
    $e = with_lock('einzelangebote', function () use ($b, $status, $me) {
        $d = einzel_load();
        $i = einzel_find($d, (string)($b['id'] ?? ''));
        if ($i === null) fail('Einzelangebot nicht gefunden.', 404);
        $e = $d['list'][$i];
        if (!is_int($b['revision'] ?? null) || $b['revision'] !== (int)$e['revision']) fail('Das Einzelangebot wurde inzwischen geändert. Bitte neu laden.', 409);
        if ($status === 'freigegeben' && isset($e['empfaenger'])) fail('Dieses Einzelangebot geht an einen Empfänger ohne Kundenzugang – es lässt sich nur per E-Mail senden, nicht im Portal freigeben.', 422);
        if ($status === 'freigegeben' && !$e['positions']) fail('Bitte zuerst Positionen eintragen.', 422);
        if ($status === 'freigegeben' && !einzel_gueltig($e)) fail('Das Angebot ist bereits abgelaufen. Bitte „gültig bis“ anpassen.', 422);
        $e['status'] = $status;
        $e['revision'] = (int)$e['revision'] + 1;
        $e['changed'] = now(); $e['changedBy'] = $me['name'];
        if ($status === 'freigegeben') { $e['freigegebenAt'] = einzel_stand($e['freigegebenAt'] ?? null); $e = design_einzel_freigeben($e); }
        $d['list'][$i] = $e;
        einzel_save($d);
        return $e;
    });
    $txt = ['freigegeben' => 'im Portal freigegeben', 'entwurf' => 'zurück auf Entwurf gesetzt', 'zurueckgezogen' => 'zurückgezogen'][$status];
    audit('einzelangebot', "Einzelangebot {$e['nr']} $txt");
    return einzel_view($e, einzel_kunden_map());
}
/* Löschen (mit Protokoll) */
function einzel_entfernen(string $id): void
{
    $e = with_lock('einzelangebote', function () use ($id) {
        $d = einzel_load();
        $i = einzel_find($d, $id);
        if ($i === null) fail('Einzelangebot nicht gefunden.', 404);
        $e = $d['list'][$i];
        array_splice($d['list'], $i, 1);
        einzel_save($d);
        return $e;
    });
    audit('einzelangebot', "Einzelangebot {$e['nr']} gelöscht");
}
/* Per E-Mail an den Kunden ($b: id, note, format liste|pdf); Versand im Verlauf des Angebots und im Protokoll; Ansicht zurück.
   $an (erweitert 02.12.2026 für „Angebot senden“ im CRM): gewählte Adressen desselben Kunden [['email', 'name'], …] – je
   Adresse eine E-Mail mit eigener Anrede; leer = die Adresse des Kunden wie bisher. Dass jede Adresse zu diesem Kunden
   gehört, prüft der Aufrufer (crm_empfaenger). $ergebnisse: je Adresse email, name, ok, error. Fehler 502 nur, wenn keine
   E-Mail zugestellt wurde. Die Passwortbestätigung (require_perm_confirmed, Schlüssel einzel_senden) und das Postfach
   (require_mail) prüft die Aktion. $b['kid'] (CRM): das Angebot muss noch diesem Kunden gehören – die Adressen sind seine.
   Einzelangebote für Empfänger ohne Kundenzugang gehen nur an genannte Adressen ($an): ob der Kontakt ein Angebot bekommen
   darf, weiß nur der Aufrufer (CRM: „Kein Interesse heißt kein Angebot“). */
function einzel_mail(array $b, array $me, array $cfg, array $an = [], ?array &$ergebnisse = null): array
{
    $e = einzel_holen((string)($b['id'] ?? ''));
    if ($e === null || (isset($b['kid']) && $b['kid'] !== $e['kid'])) fail('Einzelangebot nicht gefunden.', 404);
    if (!$e['positions']) fail('Das Einzelangebot hat noch keine Positionen.', 422);
    if (($e['status'] ?? '') === 'zurueckgezogen') fail('Das Einzelangebot ist zurückgezogen und wird nicht mehr versendet.', 422);
    if (!einzel_gueltig($e)) fail('Das Einzelangebot ist abgelaufen. Bitte zuerst „gültig bis“ anpassen.', 422);
    $c = einzel_kunde($e);
    if (!$c) fail('Der Kunde existiert nicht mehr.', 404);
    if (!$an) {
        if (!empty($c['ohneZugang'])) fail('Dieses Einzelangebot gehört zu einem Kontakt im CRM – bitte dort über „Angebot senden“ verschicken.', 422);
        if (empty($c['email'])) fail("Für „{$c['firma']}“ ist keine E-Mail-Adresse hinterlegt.", 422);
        $an = [['email' => $c['email'], 'name' => (string)($c['ansprechpartner'] ?? '')]];
    }
    $note = mb_substr(trim((string)($b['note'] ?? '')), 0, 1000);
    $format = (string)($b['format'] ?? 'liste');
    if (!in_array($format, ['liste', 'pdf'], true)) fail('Unbekanntes Format.', 422);
    $pdf = $format === 'pdf' ? [['name' => einzel_pdf_name($e), 'type' => 'application/pdf', 'data' => einzel_pdf($e, $c)]] : null;
    $ergebnisse = mail_an_adressen($cfg, $c, $an, 'einzelangebot', function (array $cx) use ($e, $note, $format, $pdf): array {
        [$sub, $txt, $html] = mail_tpl_einzel($cx, $e, $note, $format);
        return ['to' => $cx['email'], 'name' => $cx['ansprechpartner'] ?: $cx['firma'], 'subject' => $sub, 'text' => $txt, 'html' => $html] + ($pdf ? ['anhaenge' => $pdf] : []);
    });
    $e = with_lock('einzelangebote', function () use ($e, $ergebnisse, $me, $format) {
        $d = einzel_load();
        $i = einzel_find($d, $e['id']);
        if ($i === null) return $e;
        foreach ($ergebnisse as $x) $d['list'][$i]['gesendet'][] = ['t' => now(), 'to' => $x['email'], 'by' => $me['name'], 'ok' => $x['ok'], 'format' => $format];
        $d['list'][$i]['gesendet'] = array_slice($d['list'][$i]['gesendet'], -50);
        einzel_save($d);
        return $d['list'][$i];
    });
    foreach ($ergebnisse as $x) audit('mail', "Einzelangebot {$e['nr']} an „{$c['firma']}“ ({$x['email']}) " . ($format === 'pdf' ? 'als PDF ' : '') . ($x['ok'] ? 'versendet' : 'nicht zugestellt: ' . $x['error']));
    if (!array_filter($ergebnisse, fn($x) => $x['ok'])) fail('Die E-Mail konnte nicht zugestellt werden: ' . ($ergebnisse[0]['error'] ?: 'unbekannter Fehler'), 502);
    return einzel_view($e, einzel_kunden_map());
}
/* PDF eines Einzelangebots ausliefern (Vorschau des E-Mail-Anhangs) – beendet die Anfrage */
function einzel_pdf_senden(array $e): void
{
    $pdf = einzel_pdf($e, einzel_kunde($e));
    header('Content-Type: application/pdf');
    header('Content-Disposition: inline; filename="' . einzel_pdf_name($e) . '"');
    header('Cache-Control: private, no-store');
    header('X-Content-Type-Options: nosniff');
    header('Content-Length: ' . strlen($pdf));
    echo $pdf;
    exit;
}

/* ---------- Portal ---------- */
/* Für den Kunden sichtbare Einzelangebote (freigegeben, noch gültig) */
function einzel_fuer_kunde(array $c): array
{
    return array_values(array_filter(einzel_load()['list'], function ($e) use ($c) { return ($e['kid'] ?? '') === $c['id'] && einzel_sichtbar($e); }));
}
function einzel_von_kennung(string $oid): ?array
{
    if (!preg_match('/^e-([a-f0-9]{10})$/', $oid, $m)) return null;
    $d = einzel_load();
    $i = einzel_find($d, $m[1]);
    return $i === null ? null : $d['list'][$i];
}
/* Angebotsmodell wie offer_resolve() – nur Name, Merkmale und Preis, kein Bestand. Angebotene Partie (Ausnahme GR-001):
   partie = { lot, mhd, kg } aus dem gespeicherten Schnappschuss, kg = angebotene Menge (einzel_partie_menge) – nie EK,
   nie die Größe der Partie, wenn weniger angeboten wird. Design: für den Kunden der Schnappschuss der Freigabe, mit $entwurf
   (Mitarbeiter: Vorschau, Drucken) das gespeicherte Design */
function einzel_model(array $e, bool $entwurf = false): array
{
    $master = [];
    if (!store_sichtbar('stammdaten')) {   // Kundenseite ab Trennstufe 2: Merkmale aus dem Auszug (lib/bestand.php)
        foreach ((artikelauszug()['merkmale'] ?? []) as $k => $m) if (is_array($m)) $master[(string)$k] = $m;
    } else {
        foreach ((store_read('stammdaten')['articles'] ?? []) as $a) $master[code_key((string)$a['code'])] = $a;
    }
    $pub = store_read('angebot');   // Merkmale (Fleischart, Herkunft, Zustand) ergänzend aus dem Wochenangebot, nie dessen Preise
    if ($pub) foreach ($pub['items'] ?? [] as $it) {
        $k = code_key((string)($it['code'] ?? ''));
        if ($k === '' || isset($master[$k])) continue;
        $master[$k] = ['category' => $it['category'] ?? null, 'origin' => $it['origin'] ?? null, 'condition' => $it['condition'] ?? null];
    }
    $gid = 'e1';
    $items = [];
    foreach ($e['positions'] as $i => $p) {
        $m = $p['code'] !== '' ? ($master[code_key($p['code'])] ?? null) : null;
        $it = ['id' => 'p' . ($i + 1), 'code' => $p['code'], 'name' => $p['name'] . ($p['notiz'] !== '' ? ' – ' . $p['notiz'] : ''),
               'category' => in_array($m['category'] ?? '', CATEGORIES, true) ? $m['category'] : 'Sonstiges', 'origin' => $m['origin'] ?? null,
               'condition' => in_array($m['condition'] ?? '', CONDITIONS, true) ? $m['condition'] : 'unbekannt', 'groupId' => $gid,
               'price' => $p['price'] !== null ? ['status' => 'value', 'value' => $p['price']] : ['status' => 'request'], 'altPrices' => []];
        if (is_array($p['partie'] ?? null)) $it['partie'] = ['lot' => (string)$p['partie']['lot'], 'mhd' => $p['partie']['mhd'] ?? null, 'kg' => round(einzel_partie_menge($p), 2)];
        $items[] = $it;
    }
    $titel = einzel_titel($e);
    return ['meta' => ['title' => $titel . (!empty($e['gueltigBis']) ? ' – gültig bis ' . date('d.m.Y', strtotime($e['gueltigBis'])) : ''), 'notice' => 'Einzelangebot',
                       'offerId' => 'e-' . $e['id'], 'offerName' => $titel, 'einzel' => true, 'nr' => $e['nr'], 'gueltigBis' => $e['gueltigBis'] ?? null,
                       'kunde' => einzel_kunde($e)['firma'] ?? '', 'hinweis' => (string)($e['hinweis'] ?? '')]   // Hinweis an den Kunden (Bildschirm und Druck)
                     + (($ds = $entwurf ? design_einzel($e) : ($e['designFreigegeben'] ?? null)) && is_array($ds) ? ['design' => $ds] : []),   // nur Layout (module/angebot/design.php)
            'sections' => [], 'groups' => [['id' => $gid, 'name' => $titel, 'section' => '']], 'items' => $items,
            'publishedAt' => (string)($e['freigegebenAt'] ?? $e['changed'] ?? '')];
}

/* ---------- Artikelsuche im Eingabebereich ---------- */
/* Alle bekannten Artikel: Stammdaten (mit Merkmalen und VK-Gruppe), Bestand (eingelagert, erfasst, gesamt; je Partie und
   je erwarteter Lieferung) und Preis im Wochenangebot. Einkaufspreise je Partie nur mit $mitEk („bestand.einkaufspreise“).
   VK-Gruppen: Nummer, Bezeichnung (Stammdaten → VK-Gruppen) und Anzahl Artikel – nur Gruppen, die vorkommen. */
function einzel_artikel(bool $mitBestand, bool $mitEk = false): array
{
    $by = [];
    $put = function (string $code, string $name) use (&$by) {
        $k = code_key($code);
        if (!isset($by[$k])) $by[$k] = ['code' => $code, 'name' => $name, 'category' => null, 'origin' => null, 'condition' => null, 'vk' => null, 'stdPrice' => null, 'inOffer' => false];
        elseif ($by[$k]['name'] === '' && $name !== '') $by[$k]['name'] = $name;
        return $k;
    };
    foreach ((store_read('stammdaten')['articles'] ?? []) as $a) {
        if (($a['code'] ?? '') === '') continue;
        $k = $put((string)$a['code'], (string)($a['name'] ?? ''));
        $by[$k]['category'] = $a['category'] ?? null; $by[$k]['condition'] = $a['condition'] ?? null; $by[$k]['origin'] = $a['origin'] ?? null;
        $by[$k]['vk'] = ($a['vkGruppe'] ?? '') !== '' ? (string)$a['vkGruppe'] : null;
    }
    $pub = store_read('angebot');
    if ($pub) {
        foreach (offer_resolve($pub, offer_def(OFFER_STD))['items'] as $it) {
            if (($it['code'] ?? '') === '') continue;
            $k = $put((string)$it['code'], (string)$it['name']);
            $by[$k]['name'] = (string)$it['name'];   // Bezeichnung wie im Angebot
            $by[$k]['inOffer'] = true;
            if ($by[$k]['stdPrice'] === null) $by[$k]['stdPrice'] = $it['price'];
            foreach (['category', 'origin', 'condition'] as $f) $by[$k][$f] = $by[$k][$f] ?? ($it[$f] ?? null);
        }
    }
    $st = store_read('bestand');
    if ($mitBestand && $st) {
        $inc = [];
        foreach ($st['incoming'] ?? [] as $z) {
            $k = $put((string)$z['code'], (string)($z['name'] ?? ''));
            $inc[$k][] = ['lot' => (string)($z['lot'] ?? ''), 'arrival' => $z['arrival'] ?? null, 'kg' => round((float)$z['kg'], 3)];
        }
        $lots = [];
        foreach ($st['articles'] ?? [] as $a) {
            $k = $put((string)$a['code'], (string)$a['name']);
            $by[$k]['kg'] = (float)$a['kg']; $by[$k]['mhd'] = $a['mhd'] ?? null;
            foreach ($a['lots'] ?? [] as $l) {
                $e = ['lot' => (string)($l['lot'] ?? ''), 'arrival' => $l['arrival'] ?? null, 'mhd' => $l['mhd'] ?? null, 'kolli' => $l['kolli'] ?? null, 'kg' => round((float)($l['kg'] ?? 0), 3)];
                if ($mitEk) $e['ek'] = $l['ek'] ?? null;
                $lots[$k][] = $e;
            }
        }
        foreach ($by as $k => $a) {
            $by[$k]['kg'] = round($a['kg'] ?? 0.0, 3);
            $by[$k]['incomingKg'] = round(array_sum(array_column($inc[$k] ?? [], 'kg')), 3);
            $by[$k]['totalKg'] = round($by[$k]['kg'] + $by[$k]['incomingKg'], 3);
            $by[$k]['mhd'] = $a['mhd'] ?? null;
            $by[$k]['lots'] = $lots[$k] ?? [];
            $by[$k]['incoming'] = $inc[$k] ?? [];
        }
    }
    $out = array_values($by);
    usort($out, function ($a, $b) { return strnatcasecmp($a['code'], $b['code']); });
    $namen = [];
    foreach (gruppen_load('vkgruppen')['groups'] as $g) $namen[code_key($g['nr'])] = $g['name'];
    $vk = [];
    foreach ($out as $a) if ($a['vk'] !== null) {
        $vk[$a['vk']] = $vk[$a['vk']] ?? ['nr' => $a['vk'], 'name' => $namen[code_key($a['vk'])] ?? null, 'anzahl' => 0];
        $vk[$a['vk']]['anzahl']++;
    }
    $vk = array_values($vk);
    usort($vk, function ($a, $b) { return strnatcasecmp($a['nr'], $b['nr']); });
    return ['articles' => $out, 'vkGruppen' => $vk, 'ek' => $mitBestand && $mitEk,
            'bestand' => $mitBestand && $st ? ['date' => $st['date'] ?? null] : null,
            'angebot' => $pub ? ['publishedAt' => $pub['publishedAt'] ?? null, 'week' => $pub['meta']['week'] ?? null, 'year' => $pub['meta']['year'] ?? null] : null];
}

/* ---------- PDF im Design der Angebotsansicht (A4 quer, drei Spalten) ---------- */
/* Wie die Druckliste der Angebotsseite: Logo und Titel, Blöcke mit Kopfzeile „€/kg“, Zebrastreifen, Seitenzahlen, am
   Seitenfuß die Fußzeile des Briefbogens (Einstellung „Fußzeile im Druck“).
   Nur Positionen, Preise, Mengen und Hinweise; bei angebotenen Partien deren Charge, MHD und Menge (Schnappschuss, GR-001
   Ausnahme) – nie der Bestand, weitere Partien oder Einkaufspreise (GR-001, GR-008). */
function einzel_pdf(array $e, ?array $c): string
{
    global $CFG;
    require_once __DIR__ . '/pdf.php';
    $pdf = new Pdf();
    $W = $pdf->w; $H = $pdf->h;
    $ML = 28.35; $MT = 25.5; $MB = 34; $GAP = 16; $K = 3;
    $colW = ($W - 2 * $ML - ($K - 1) * $GAP) / $K;
    $wCode = 38; $wPrice = 52; $wName = $colW - $wCode - $wPrice - 8;
    $LH = 10.4; $FS = 8.6;
    $titel = einzel_titel($e);
    $bis = !empty($e['gueltigBis']) ? date('d.m.Y', strtotime($e['gueltigBis'])) : '';
    $firma = $c['firma'] ?? '';
    $stand = date('d.m.Y', strtotime((string)($e['freigegebenAt'] ?? $e['changed'] ?? 'now')) ?: time());   // wie die Angebotsseite: Stand des Angebots, nicht Druckdatum
    // Text auf eine Breite kürzen (mit „…“) – lange Titel, Firmen oder Artikelnummern laufen sonst über Spalten und Seitenrand
    $fit = function (string $t, float $size, float $max, bool $bold = false): string {
        if (Pdf::width($t, $size, $bold) <= $max) return $t;
        while ($t !== '' && Pdf::width($t . '…', $size, $bold) > $max) $t = mb_substr($t, 0, -1);
        return rtrim($t) . '…';
    };

    // Bausteine: Kopf eines Blocks, Zeilen, Abschlusstexte
    $rows = [];
    foreach ($e['positions'] as $i => $p) {
        $name = $p['name'] . ($p['notiz'] !== '' ? ' – ' . $p['notiz'] : '');
        $lines = Pdf::wrap($name, $FS, $wName);
        $eigen = Pdf::width($p['code'], $FS) > $wCode - 6;   // lange (freie) Artikelnummer: eigene Zeile über der Bezeichnung statt Überlappung
        // Zeile unter der Bezeichnung: angebotene Partie (Charge, MHD, Menge) bzw. nur die Menge
        $sub = isset($p['partie']) ? Pdf::wrap(einzel_partie_text($p), 7.4, $colW - $wCode - 4) : ($p['qty'] !== null ? ['Menge ' . de_qty($p['qty']) . ' kg'] : []);
        $h = 4.6 + (count($lines) + ($eigen ? 1 : 0)) * $LH + count($sub) * 9;
        $rows[] = ['t' => 'row', 'p' => $p, 'lines' => $lines, 'sub' => $sub, 'h' => $h, 'z' => $i % 2 === 0, 'eigen' => $eigen];
    }
    $tail = [];
    $su = einzel_summe($e);
    if ($su['summe'] > 0) $tail[] = ['Warenwert (ca.): ' . de_num($su['summe']) . ' € bei ' . de_qty($su['kg']) . ' kg', true];
    if (($e['hinweis'] ?? '') !== '') foreach (explode("\n", $e['hinweis']) as $l) $tail[] = [$l, false];
    $tail[] = ['Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.', false];
    foreach (fracht_hinweis() as $l) $tail[] = [$l, false];
    $tailLines = [];
    foreach ($tail as [$t, $b]) foreach (Pdf::wrap($t, 8, $colW, $b) as $l) $tailLines[] = [$l, $b];
    $tailH = 10 + count($tailLines) * 10.5;

    // Spalten füllen: Seite 1 mit Kopf, kurze Angebote nicht künstlich auf drei Spalten verteilen
    $headH = 58;
    $top = fn(int $page) => $MT + ($page === 0 ? $headH : 0);
    $total = array_sum(array_column($rows, 'h'));
    $ziel = max(170, $total / $K + 30);
    // Fußzeile des Briefbogens (module/angebot/druck.php) wie im Druck der Angebotsseite: auf jeder Seite oder nur auf der
    // letzten – der Platz dafür wird freigehalten ($fussAuf sagt, welche Seiten sie tragen)
    require_once dirname(__DIR__) . '/module/angebot/druck.php';
    $fuss = druck_fuss();
    $fussH = druck_fuss_pdf_hoehe($fuss, $W - 2 * $ML);
    $setzen = function (int $seiten) use ($rows, $tailH, $K, $top, $H, $MB, $ziel, $fuss, $fussH): array {
        $bottom = fn(int $page) => $H - $MB - ($fussH > 0 && ($fuss['modus'] === 'jede' || $page >= $seiten - 1) ? $fussH + 6 : 0);
        $pages = [[[]]]; $pg = 0; $col = 0; $y = $top(0) + 18;
        $neueSpalte = function () use (&$pages, &$pg, &$col, &$y, $K, $top) {
            $col++;
            if ($col >= $K) { $pages[] = [[]]; $pg++; $col = 0; } else $pages[$pg][$col] = [];
            $y = $top($pg) + 18;   // Platz für den Blockkopf
        };
        foreach ($rows as $r) {
            if ($pages[$pg][$col] && $y + $r['h'] > ($pg === 0 && count($pages) === 1 ? min($bottom(0), $top(0) + 18 + $ziel) : $bottom($pg))) $neueSpalte();
            $pages[$pg][$col][] = $r + ['y' => $y];
            $y += $r['h'];
        }
        if ($y + $tailH > $bottom($pg)) $neueSpalte();
        $pages[$pg][$col][] = ['t' => 'tail', 'y' => $y + 8];
        return $pages;
    };
    // „nur letzte Seite“: welche Seite die letzte ist, steht erst nach dem Satz fest – Seitenzahl annehmen und prüfen.
    // Passt alles nur ohne Fußzeile auf eine Seite weniger, gilt der vorige Versuch (dessen letzte Seite hält den Platz frei).
    $pages = null;
    for ($n = 1; $n <= 200; $n++) {
        $versuch = $setzen($n);
        if (count($versuch) < $n && $pages !== null) break;
        $pages = $versuch;
        if (count($versuch) === $n) break;
    }

    $n = count($pages);
    foreach ($pages as $pi => $cols) {
        if ($pi > 0) $pdf->addPage();
        if ($pi === 0) {
            $lh = $pdf->jpeg(__DIR__ . '/druck-logo.jpg', $ML, $MT, 135);
            $tx = $ML + 135 + 16;
            $pdf->text($tx, $MT + 19, $fit($titel, 15, $W - $ML - $tx, true), 15, true);
            $sub = 'Angebot ' . $e['nr'] . ($firma !== '' ? ' für ' . $firma : '') . ($bis !== '' ? ' · gültig bis ' . $bis : '') . ' · Stand ' . $stand . ' · Preise in € je kg';
            $pdf->text($tx, $MT + 34, $fit($sub, 8.6, $W - $ML - $tx), 8.6, false, '#555555');
            $pdf->line($ML, $MT + max($lh, 40) + 8, $W - $ML, $MT + max($lh, 40) + 8, 1.4, '#8c1d2c');
        }
        foreach ($cols as $ci => $items) {
            if (!$items) continue;
            $x = $ML + $ci * ($colW + $GAP);
            $hasRows = (bool)array_filter($items, fn($i) => $i['t'] === 'row');
            if ($hasRows) {
                $hy = $top($pi) + 11;
                $cont = $pi > 0 || $ci > 0;
                $pdf->text($x + 3, $hy, $fit($titel, 9.2, $colW - 60 - ($cont ? Pdf::width(' (Forts.)', 9.2, true) : 0), true) . ($cont ? ' (Forts.)' : ''), 9.2, true);
                $pdf->text($x + $colW - 4, $hy, '€/kg', 8, true, '#111111', 'r');
                $pdf->line($x, $hy + 4.5, $x + $colW, $hy + 4.5, 1.1);
            }
            foreach ($items as $it) {
                if ($it['t'] === 'tail') {
                    $ty = $it['y'];
                    foreach ($tailLines as [$l, $b]) { $ty += 10.5; $pdf->text($x + 3, $ty, $l, 8, $b, $b ? '#111111' : '#444444'); }
                    continue;
                }
                $p = $it['p']; $ry = $it['y'];
                if ($it['z']) $pdf->rect($x, $ry, $colW, $it['h'], '#f1f1ee');
                $by = $ry + 3 + $LH - 2.2;
                $pdf->text($x + 3, $by, $it['eigen'] ? $fit($p['code'], $FS, $colW - $wPrice - 8) : $p['code'], $FS);
                if ($it['eigen']) $by += $LH;
                foreach ($it['lines'] as $li => $l) $pdf->text($x + $wCode, $by + $li * $LH, $l, $FS);
                foreach ($it['sub'] as $si => $sl) $pdf->text($x + $wCode, $by + count($it['lines']) * $LH - 1 + $si * 9, $sl, 7.4, false, '#555555');
                if ($p['price'] !== null) $pdf->text($x + $colW - 4, $by, de_num((float)$p['price']), $FS + .2, true, '#111111', 'r');
                else $pdf->text($x + $colW - 4, $by, 'auf Anfrage', 7.4, false, '#666666', 'r');
            }
        }
        if ($fussH > 0 && ($fuss['modus'] === 'jede' || $pi === $n - 1)) druck_fuss_pdf($pdf, $fuss, $ML, $H - $MB - $fussH + 8, $W - 2 * $ML);
        $fy = $H - 16;
        $kopfNr = str_contains($titel, (string)$e['nr']) ? $titel : 'Angebot ' . $e['nr'] . ' · ' . $titel;   // Nummer nur einmal
        $pdf->text($ML, $fy, $fit(($CFG['company'] ?? '') . ' · ' . $kopfNr . ' · Preise in € je kg', 7, $W - 2 * $ML - 70), 7, false, '#777777');
        $pdf->text($W - $ML, $fy, 'Seite ' . ($pi + 1) . ' von ' . $n, 7, false, '#777777', 'r');
    }
    return $pdf->output('Angebot ' . $e['nr'] . ' – ' . $titel);
}
function plural_de(int $n, string $eins, string $viele): string { return $n . ' ' . ($n === 1 ? $eins : $viele); }
function einzel_pdf_name(array $e): string { return 'Angebot_' . preg_replace('/[^A-Za-z0-9-]/', '', $e['nr']) . '.pdf'; }

/* ---------- E-Mail an den Kunden ---------- */
/* $format: „liste“ = Positionen als Tabelle in der E-Mail (bisher), „pdf“ = kurze Nachricht, Angebot als PDF im Anhang */
function mail_tpl_einzel(array $c, array $e, string $note, string $format = 'liste'): array
{
    $pdf = $format === 'pdf';
    global $CFG;
    $titel = einzel_titel($e);
    $subject = "Ihr Angebot {$e['nr']} – {$CFG['company']}";
    $bis = !empty($e['gueltigBis']) ? date('d.m.Y', strtotime($e['gueltigBis'])) : '';
    $intro = $pdf ? 'anbei erhalten Sie unser Angebot ' . $e['nr'] . ' als PDF' . ($bis !== '' ? " (gültig bis $bis)" : '') . '.'
                  : 'gerne bieten wir Ihnen an' . ($bis !== '' ? " (gültig bis $bis)" : '') . ':';
    $sig = mail_settings()['signature'];
    $login = !empty($c['login']['active']) ? ($c['login']['username'] ?? '') : '';
    $url = mail_base_url() . '/?angebot=e-' . $e['id'];
    $pr = function ($p) { return $p['price'] !== null ? de_num((float)$p['price']) . ' €/kg' : 'Preis auf Anfrage'; };
    $su = einzel_summe($e);
    $nrZusatz = str_contains($titel, (string)$e['nr']) ? '' : " ({$e['nr']})";   // Nummer nur einmal (Standardtitel enthält sie schon)
    $t = mail_greeting($c) . "\n\n" . $intro . "\n\n" . ($note !== '' ? $note . "\n\n" : '') . "$titel$nrZusatz\n";
    if ($pdf) $t .= 'Anhang: ' . einzel_pdf_name($e) . ' (' . plural_de(count($e['positions']), 'Position', 'Positionen') . ")\n";
    else foreach ($e['positions'] as $p) $t .= '- ' . ($p['code'] !== '' ? $p['code'] . ' ' : '') . $p['name'] . ($p['notiz'] !== '' ? ' (' . $p['notiz'] . ')' : '') . ': ' . $pr($p)
        . (isset($p['partie']) ? ', ' . einzel_partie_text($p) : ($p['qty'] !== null ? ', ' . de_qty($p['qty']) . ' kg' : '')) . "\n";
    if ($su['summe'] > 0 && !$pdf) $t .= "\nWarenwert (ca.): " . de_num($su['summe']) . " €\n";
    if ($e['hinweis'] !== '') $t .= "\n" . $e['hinweis'] . "\n";
    $t .= "\nPreise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.\n";
    if ($login !== '' && einzel_sichtbar($e)) $t .= "\nIm Angebotsportal (Anmeldung mit Ihrer Benutzerkennung $login):\n$url\n";
    $fuss = mail_footer(empty($c['ohneZugang']) ? 'zugang' : 'kontakt');
    $t .= "\n" . $sig . "\n\n-- \n" . $fuss . "\n";
    $td = 'style="padding:7px 6px;border-bottom:1px solid #eee8e1;vertical-align:top;"';
    $tdr = 'style="padding:7px 6px;border-bottom:1px solid #eee8e1;text-align:right;white-space:nowrap;vertical-align:top;"';
    $th = 'style="text-align:left;padding:6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;"';
    $thr = 'style="text-align:right;padding:6px;border-bottom:2px solid #e6e0d8;font-size:12px;color:#857c72;"';
    $h = '<p style="margin:0 0 14px;">' . mail_h(mail_greeting($c)) . '</p><p style="margin:0 0 14px;">' . mail_h($intro) . '</p>'
        . ($note !== '' ? '<p style="margin:0 0 14px;padding:12px 14px;background:#f7efe9;border-radius:8px;">' . nl2br(mail_h($note)) . '</p>' : '')
        . '<p style="margin:0 0 8px;font-weight:600;">' . mail_h($titel) . ($nrZusatz !== '' ? ' <span style="color:#857c72;font-weight:400;">(' . mail_h($e['nr']) . ')</span>' : '') . '</p>';
    if ($pdf) $h .= '<p style="margin:0 0 14px;padding:10px 14px;border:1px solid #e6e0d8;border-radius:8px;">Anhang: <strong>' . mail_h(einzel_pdf_name($e)) . '</strong>' . ' <span style="color:#857c72;">· '
        . mail_h(plural_de(count($e['positions']), 'Position', 'Positionen')) . '</span></p>';
    else {
    $h .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;border-collapse:collapse;margin:0 0 12px;"><tr><th ' . $th . '>Art.-Nr.</th><th ' . $th . '>Artikel</th><th ' . $thr . '>Menge</th><th ' . $thr . '>Preis</th></tr>';
    foreach ($e['positions'] as $p) {
        $menge = isset($p['partie']) ? einzel_partie_menge($p) : $p['qty'];
        $h .= '<tr><td ' . $td . '>' . mail_h($p['code']) . '</td><td ' . $td . '>' . mail_h($p['name']) . ($p['notiz'] !== '' ? '<br><span style="font-size:12px;color:#857c72;">' . mail_h($p['notiz']) . '</span>' : '')
            . (isset($p['partie']) ? '<br><span style="font-size:12px;color:#4a443e;">' . implode(' · ', array_map(fn($t) => '<span style="white-space:nowrap;">' . mail_h($t) . '</span>', einzel_partie_teile($p, false))) . '</span>' : '') . '</td><td ' . $tdr . '>'
            . ($menge !== null ? mail_h(de_qty($menge)) . ' kg' : '') . '</td><td ' . $tdr . '><strong>' . mail_h($pr($p)) . '</strong></td></tr>';
    }
    $h .= '</table>' . ($su['summe'] > 0 ? '<p style="margin:0 0 12px;text-align:right;">Warenwert (ca.): <strong>' . mail_h(de_num($su['summe'])) . ' €</strong></p>' : '');
    }
    $h .= ($e['hinweis'] !== '' ? '<p style="margin:0 0 14px;">' . nl2br(mail_h($e['hinweis'])) . '</p>' : '')
        . '<p style="margin:0 0 14px;font-size:12.5px;color:#857c72;">Preise freibleibend, netto; abgerechnet wird nach tatsächlichem Gewicht.</p>';
    if ($login !== '' && einzel_sichtbar($e)) $h .= mail_button($url, 'Angebot im Portal ansehen') . '<p style="margin:8px 0 0;font-size:13px;color:#4a443e;">Anmeldung mit Ihrer Benutzerkennung <strong>' . mail_h($login) . '</strong>.</p>';
    return [$subject, $t, mail_layout($subject, $h, $sig, $fuss)];
}
