<?php
declare(strict_types=1);
/* STAFL-Plattform · Modul Hausmeister (Auftrag des Inhabers 28.12.2026): Mitarbeiter stellen Aufgaben mit Fotos ein, der
   Hausmeister arbeitet sie ab und vermerkt, was er getan hat (Oberfläche hausmeister.intern, Aktionen in
   app/api/aktionen/hausmeister.php).

   Eigene Dokumente:
     hausmeister-aufgaben       {rev, naechste, liste: [Aufgabe]} – alle Schreibvorgänge unter der Sperre HM_SPERRE.
                                Aufgabe: id, nr, titel, text, ort, eile (HM_EILE), termin (JJJJ-MM-TT oder leer), stand (HM_STAND),
                                grund (HM_GRUENDE, nur bei „wartet“), von {id, name}, t, r (Fassung, für „ändern“),
                                verlauf: [{t, vonId, von, was, schluessel, text?, grund?, fotos?: [Foto]}]
                                Foto: {gross, klein}, je {id, groesse, sha256} – so erkennt die Sicherung ihre Dateien (deploy/dateien_sichern.py)
     hausmeister-einstellungen  {rev, orte: [Name]}
   Der Verlauf wird nur ergänzt, nie geändert. Namen und Ort stehen darin als Schnappschuss (GR-106).

   Wer darf was, steht an einer Stelle: HM_SCHRITTE (Stand vorher → nachher, wer, was dazugehört, wer Bescheid bekommt).
   Die Oberfläche bekommt je Aufgabe nur die Liste der möglichen Schritte (hm_moeglich) und kennt selbst keine Regel.

   Geschrieben wird nur über hm_aendern(): prüfen, Fotos übernehmen, unter der Sperre erneut prüfen und speichern. Jede Änderung
   trägt den Schlüssel ihres Formulars; kommt derselbe noch einmal (Antwort verloren, doppelt getippt), ist sie schon geschehen.

   Fotos liegen in der Dateiablage des Plattformkerns (Bereich „hausmeister“), je Foto zwei Dateien: Bild und Vorschaubild; die Kennung
   des Bildes ist die des Fotos. Das
   Handy verkleinert vor dem Hochladen (app/module/hausmeister/fotos.js) – dabei entfallen Aufnahmeort und Gerätedaten. Ein
   Upload bleibt liegen, bis eine Aufgabe oder ein Vermerk ihn übernimmt (ablage_teil mit $ablegen = false); nicht
   übernommene räumt die Ablage nach 24 Stunden weg.

   Rechte (GR-103, bauen aufeinander auf): hausmeister.melden – Aufgaben einstellen, eigene verfolgen; hausmeister.bearbeiten –
   alle Aufgaben sehen und abarbeiten; hausmeister.verwalten – jede Aufgabe ändern oder zurückziehen, Orte pflegen. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const HM_SPERRE = 'hausmeister-aufgaben';
const HM_BEREICH = 'hausmeister';        // Bereich in der Dateiablage
const HM_EILE = ['sofort' => 'Sofort', 'woche' => 'Diese Woche', 'zeit' => 'Wenn Zeit ist'];   // Reihenfolge = Reihenfolge der Liste
const HM_STAND = ['offen' => 'Offen', 'arbeit' => 'In Arbeit', 'wartet' => 'Wartet', 'erledigt' => 'Erledigt', 'zurueckgezogen' => 'Zurückgezogen'];
const HM_GRUENDE = ['material' => 'Material fehlt', 'firma' => 'Fachfirma kommt', 'rueckfrage' => 'Rückfrage'];
const HM_ZU_TUN = ['offen', 'arbeit', 'wartet'];
const HM_MAX_AUFGABEN = 5000;            // shortcut: ein Dokument, bei jedem Zugriff ganz im Speicher (gemessen 69 MB von 128 MB, je 4 Einträge und 3 Fotos); darüber Erledigte je Jahr auslagern
const HM_MAX_VERLAUF = 300;              // Einträge je Aufgabe
const HM_MAX_FOTOS = 10;                 // je Aufgabe bzw. Vermerk
const HM_MAX_FOTO_BYTES = 3 * 1024 * 1024;   // ein Teil der Ablage; das Handy verkleinert auf deutlich weniger
const HM_MAX_ORTE = 200;
const HM_ERLEDIGT_SEITE = 50;            // je Aufruf: das CDN lässt höchstens 100 Aufrufe in 10 Sekunden zu, jedes Vorschaubild ist einer
const HM_MEINE_ERLEDIGT = 20;            // „Meine Meldungen“: so viele abgeschlossene

/* Schritte einer Aufgabe. von: erlaubter Stand vorher · nach: Stand nachher (null = bleibt) · wer: hausmeister (Recht
   „bearbeiten“), einsteller (wer sie eingestellt hat, oder Recht „verwalten“), beide · grund: nur, wenn sie deswegen wartet ·
   text: Pflichtangabe mit diesem Namen · mail: wer danach Bescheid bekommt */
const HM_SCHRITTE = [
    'anfangen'      => ['von' => ['offen', 'wartet'], 'nach' => 'arbeit', 'wer' => 'hausmeister'],
    'warten'        => ['von' => HM_ZU_TUN, 'nach' => 'wartet', 'wer' => 'hausmeister'],
    'erledigen'     => ['von' => HM_ZU_TUN, 'nach' => 'erledigt', 'wer' => 'hausmeister', 'mail' => 'einsteller'],
    'antworten'     => ['von' => ['wartet'], 'grund' => 'rueckfrage', 'nach' => 'offen', 'wer' => 'einsteller', 'text' => 'Ihre Antwort', 'mail' => 'hausmeister'],
    'oeffnen'       => ['von' => ['erledigt'], 'nach' => 'offen', 'wer' => 'beide', 'text' => 'Was noch fehlt', 'mail' => 'hausmeister'],
    'zurueckziehen' => ['von' => HM_ZU_TUN, 'nach' => 'zurueckgezogen', 'wer' => 'einsteller', 'mail' => 'hausmeister'],
    'vermerk'       => ['von' => [...HM_ZU_TUN, 'erledigt'], 'nach' => null, 'wer' => 'beide'],
];

/* ---------- Laden und Schreiben ---------- */
/* Felder einer späteren Fassung bleiben beim Schreiben erhalten (GR-006) */
function hm_doc(): array
{
    $d = store_read('hausmeister-aufgaben');
    $d = is_array($d) ? $d : [];
    return ['rev' => (int)($d['rev'] ?? 0), 'naechste' => max(1, (int)($d['naechste'] ?? 1)), 'liste' => is_array($d['liste'] ?? null) ? array_values($d['liste']) : []] + $d;
}
function hm_schreiben(array $d): void
{
    $d['rev']++;
    store_write('hausmeister-aufgaben', $d);
}
function hm_einstellungen(): array
{
    $d = store_read('hausmeister-einstellungen');
    $d = is_array($d) ? $d : [];
    return ['rev' => (int)($d['rev'] ?? 0), 'orte' => array_values(array_filter((array)($d['orte'] ?? []), 'is_string'))] + $d;
}

/* ---------- Eingaben ---------- */
/* Mehrzeiliger Text: Zeilenumbrüche bleiben, Steuerzeichen nicht. Zu lang wird abgelehnt, nicht still gekürzt. */
function hm_text($v, int $max, string $name, bool $pflicht = false): string
{
    $t = trim(preg_replace('/[^\P{Cc}\n]+/u', ' ', str_replace(["\r\n", "\r"], "\n", is_string($v) ? $v : '')) ?? '');
    if ($pflicht && $t === '') throw new InvalidArgumentException('Bitte ausfüllen: ' . $name . '.');
    if (mb_strlen($t) > $max) throw new InvalidArgumentException($name . ': höchstens ' . $max . ' Zeichen.');
    return $t;
}
function hm_zeilentext($v, int $max, string $name): string { return hm_text(preg_replace('/\s+/u', ' ', is_string($v) ? $v : '') ?? '', $max, $name, true); }
/* Angaben einer Aufgabe (einstellen und ändern) */
function hm_angaben(array $b): array
{
    $eile = $b['eile'] ?? null; $termin = $b['termin'] ?? '';
    if (!is_string($eile) || !isset(HM_EILE[$eile])) throw new InvalidArgumentException('Bitte angeben, wie eilig es ist.');
    if (!is_string($termin) || ($termin !== '' && (!preg_match('/^(20\d\d)-(\d\d)-(\d\d)$/D', $termin, $m) || !checkdate((int)$m[2], (int)$m[3], (int)$m[1])))) throw new InvalidArgumentException('Ungültiger Termin.');
    return ['titel' => hm_zeilentext($b['titel'] ?? '', 120, 'Was ist zu tun'), 'ort' => hm_zeilentext($b['ort'] ?? '', 60, 'Wo'),
            'eile' => $eile, 'termin' => $termin, 'text' => hm_text($b['text'] ?? '', 2000, 'Beschreibung')];
}

/* ---------- Wer darf was ---------- */
/* Der angemeldete Mitarbeiter mit seinen Rechten im Modul – einmal je Anfrage ermittelt, „$ich“ in allen Funktionen unten */
function hm_ich(array $me): array
{
    return ['id' => (string)$me['id'], 'name' => (string)$me['name'], 'bearbeiten' => may($me, 'hausmeister.bearbeiten'), 'verwalten' => may($me, 'hausmeister.verwalten')];
}
/* Ablehnen, auch unter der Sperre: die Aktionsdatei macht daraus die Antwort. code: damit kann die Oberfläche etwas tun */
function hm_ablehnen(string $meldung, int $status, string $code = ''): never
{
    throw new WaAntwort(['ok' => false, 'error' => $meldung] + array_filter(['code' => $code]), $status);
}
function hm_darf(array $a, array $ich, string $wer): bool
{
    $einsteller = $a['von']['id'] === $ich['id'] || $ich['verwalten'];
    return match ($wer) { 'einsteller' => $einsteller, 'hausmeister' => $ich['bearbeiten'], 'beide' => $einsteller || $ich['bearbeiten'] };
}
/* Passt der Schritt zum Stand der Aufgabe? */
function hm_passt(array $a, string $schritt): bool
{
    $s = HM_SCHRITTE[$schritt];
    return in_array($a['stand'], $s['von'], true) && (!isset($s['grund']) || $a['grund'] === $s['grund']);
}
function hm_moeglich(array $a, array $ich): array
{
    return array_values(array_filter(array_keys(HM_SCHRITTE), fn($s) => hm_darf($a, $ich, HM_SCHRITTE[$s]['wer']) && hm_passt($a, $s)));
}
/* Angaben ändern: wer sie eingestellt hat, solange niemand angefangen hat; mit „verwalten“, solange sie zu tun ist */
function hm_aenderbar(array $a, array $ich): bool
{
    return $ich['verwalten'] ? in_array($a['stand'], HM_ZU_TUN, true) : $a['stand'] === 'offen' && $a['von']['id'] === $ich['id'];
}
/* Stelle einer Aufgabe in der Liste; fremde Aufgaben ohne „bearbeiten“ gibt es für den Aufrufer nicht (404) */
function hm_stelle(array $d, array $ich, $id): int
{
    foreach ($d['liste'] as $i => $a) if ($a['id'] === $id && hm_darf($a, $ich, 'beide')) return $i;
    hm_ablehnen('Aufgabe nicht gefunden.', 404);
}
function hm_holen(array $d, array $ich, $id): array { return $d['liste'][hm_stelle($d, $ich, $id)]; }

/* ---------- Sichten ---------- */
function hm_fotos(array $verlauf): array { return array_merge(...array_values(array_map(fn($v) => $v['fotos'] ?? [], $verlauf))); }
/* Letzter Eintrag im Verlauf, der $passt erfüllt, oder null */
function hm_letzter(array $a, callable $passt): ?array
{
    foreach (array_reverse($a['verlauf']) as $v) if ($passt($v)) return $v;
    return null;
}
/* Zeile einer Liste: ohne Verlauf, mit letztem Text und den Fotos für vorher und nachher */
function hm_zeile(array $a, array $ich): array
{
    $erledigt = $a['stand'] === 'erledigt' ? hm_letzter($a, fn($v) => $v['was'] === 'erledigen') : null;
    $letzter = hm_letzter($a, fn($v) => ($v['text'] ?? '') !== '');
    return ['id' => $a['id'], 'nr' => $a['nr'], 'titel' => $a['titel'], 'ort' => $a['ort'], 'eile' => $a['eile'], 'termin' => $a['termin'], 'stand' => $a['stand'], 'grund' => $a['grund'],
            'von' => $a['von']['name'], 't' => $a['t'], 'text' => mb_strimwidth($a['text'], 0, 160, '…'),
            'foto' => hm_fotos(array_filter($a['verlauf'], fn($v) => $v['was'] !== 'erledigen'))[0]['gross']['id'] ?? '', 'nachher' => $erledigt['fotos'][0]['gross']['id'] ?? '',
            'erledigt' => $erledigt ? ['t' => $erledigt['t'], 'von' => $erledigt['von'], 'text' => $erledigt['text'] ?? ''] : null,
            'letzter' => $letzter ? ['von' => $letzter['von'], 'text' => mb_strimwidth($letzter['text'], 0, 160, '…')] : null,
            'eigen' => $a['von']['id'] === $ich['id'], 'moeglich' => hm_moeglich($a, $ich)];
}
function hm_voll(array $a, array $ich): array
{
    return ['text' => $a['text'], 'r' => $a['r'], 'aenderbar' => hm_aenderbar($a, $ich), 'bescheid' => hm_bescheid($a, $ich),
            'verlauf' => array_map(fn($v) => ['fotos' => array_map(fn($f) => $f['gross']['id'], $v['fotos'] ?? [])] + array_intersect_key($v, ['t' => 1, 'von' => 1, 'was' => 1, 'text' => 1, 'grund' => 1]), $a['verlauf'])] + hm_zeile($a, $ich);
}
/* Zu tun: nach Eile, dann mit Termin zuerst, dann die ältesten */
function hm_zu_tun(array $d): array
{
    $reihe = array_flip(array_keys(HM_EILE));
    $l = array_values(array_filter($d['liste'], fn($a) => in_array($a['stand'], HM_ZU_TUN, true)));
    usort($l, fn($a, $b) => [$reihe[$a['eile']], $a['termin'] ?: '9999', $a['nr']] <=> [$reihe[$b['eile']], $b['termin'] ?: '9999', $b['nr']]);
    return $l;
}
/* Erledigte, die zuletzt erledigten zuerst; mit Suche nach der Suchregel der Plattform */
function hm_erledigte(array $d, string $suche = ''): array
{
    $l = array_values(array_filter($d['liste'], fn($a) => $a['stand'] === 'erledigt' && ($suche === '' || such_passt($suche, [$a['titel'], $a['ort'], $a['von']['name'], $a['text'], (string)$a['nr']]))));
    $wann = fn($a) => [hm_letzter($a, fn($v) => $v['was'] === 'erledigen')['t'], $a['nr']];
    usort($l, fn($a, $b) => $wann($b) <=> $wann($a));
    return $l;
}
/* Eigene Meldungen: Rückfragen zuerst, dann was zu tun ist (neueste oben), dann die zuletzt erledigten */
function hm_meine(array $d, array $ich): array
{
    $d['liste'] = array_values(array_filter($d['liste'], fn($a) => $a['von']['id'] === $ich['id']));
    $offen = array_values(array_filter($d['liste'], fn($a) => in_array($a['stand'], HM_ZU_TUN, true)));
    usort($offen, fn($a, $b) => [$b['grund'] === 'rueckfrage', $b['nr']] <=> [$a['grund'] === 'rueckfrage', $a['nr']]);
    return [...$offen, ...array_slice(hm_erledigte($d), 0, HM_MEINE_ERLEDIGT)];
}
/* Was am selben Ort schon gemeldet ist, als Hinweis beim Einstellen – auch über fremde Aufgaben, deshalb nur Titel und Stand */
function hm_am_ort(array $d, string $ort): array
{
    $gleich = fn(string $o): string => mb_strtolower(trim($o));
    $l = array_filter(hm_zu_tun($d), fn($a) => $gleich($a['ort']) === $gleich($ort));
    return array_values(array_map(fn($a) => ['titel' => $a['titel'], 'stand' => $a['stand']], $l));
}
function hm_start(array $ich): array
{
    $d = hm_doc(); $e = hm_einstellungen();
    $zeilen = fn(array $l) => array_map(fn($a) => hm_zeile($a, $ich), $l);
    return ['heute' => date('Y-m-d'), 'bearbeiten' => $ich['bearbeiten'], 'verwalten' => $ich['verwalten'],
            'eile' => HM_EILE, 'stand' => HM_STAND, 'gruende' => HM_GRUENDE, 'maxFotos' => HM_MAX_FOTOS, 'orte' => $e['orte'], 'orteRev' => $e['rev'],
            'zuTun' => $ich['bearbeiten'] ? $zeilen(hm_zu_tun($d)) : null, 'meine' => $zeilen(hm_meine($d, $ich))];
}

/* ---------- Fotos ---------- */
/* Einen Upload annehmen; er bleibt liegen, bis hm_fotos_uebernehmen() ihn braucht. Nur JPEG: so liefert es die Oberfläche. */
function hm_foto_hochladen(array $ich, array $b): array
{
    if (!is_int($b['groesse'] ?? null) || $b['groesse'] > HM_MAX_FOTO_BYTES) throw new InvalidArgumentException('Das Foto ist zu groß.');
    $r = ablage_teil(HM_BEREICH, $ich['id'], [], ['name' => 'foto.jpg', 'upload' => '', 'teil' => 0, 'daten' => $b['daten'] ?? null, 'groesse' => $b['groesse']], false);
    if (!$r['fertig']) { ablage_upload_verwerfen($r['upload']); throw new InvalidArgumentException('Das Foto kam nicht vollständig an. Bitte erneut versuchen.'); }
    return ['foto' => $r['upload']];
}
/* Hochgeladene Fotos in die Ablage übernehmen: [{gross, klein}] mit den Kennungen der Uploads → [Foto]. Erst wenn alle da sind,
   wird der erste übernommen; fehlt einer (nach 24 Stunden weggeräumt), lädt die Oberfläche sie erneut hoch („fotos_fehlen“). */
function hm_fotos_uebernehmen(array $ich, $v): array
{
    if ($v === null) return [];
    if (!is_array($v) || !array_is_list($v) || count($v) > HM_MAX_FOTOS) throw new InvalidArgumentException('Höchstens ' . HM_MAX_FOTOS . ' Fotos auf einmal.');
    foreach ($v as $f) foreach (['gross', 'klein'] as $art) {
        if (!is_string($f[$art] ?? null)) throw new InvalidArgumentException('Ungültiges Foto.');
        if (ablage_fertiger_upload(HM_BEREICH, $ich['id'], $f[$art]) === null) hm_ablehnen('Ein Foto ist nicht mehr auf dem Server. Bitte erneut senden.', 422, 'fotos_fehlen');
    }
    $da = [];
    try {
        foreach ($v as $i => $f) foreach (['gross', 'klein'] as $art)
            $da[$i][$art] = array_intersect_key(ablage_fertig_ablegen(HM_BEREICH, $ich['id'], $f[$art])['datei'], ['id' => 1, 'groesse' => 1, 'sha256' => 1]);
    } catch (Throwable $e) {
        hm_fotos_entfernen($da);
        throw $e;
    }
    return $da;
}
/* Nur für Fotos, deren Änderung nicht gespeichert wurde */
function hm_fotos_entfernen(array $fotos): void
{
    foreach ($fotos as $f) foreach ($f as $datei) ablage_entfernen(HM_BEREICH, $datei['id']);
}

/* ---------- Schreiben ---------- */
/* Aufgabe, an der $ich mit diesem Schlüssel schon etwas geändert hat, oder null */
function hm_schon(array $d, array $ich, string $schluessel): ?array
{
    foreach ($d['liste'] as $a) foreach ($a['verlauf'] as $v) if ($v['schluessel'] === $schluessel && $v['vonId'] === $ich['id']) return $a;
    return null;
}
/* Der einzige Weg, Aufgaben zu ändern. $fn(&$d, $eintrag) ändert das Dokument, liefert die Aufgabe und lehnt ab, was nicht (mehr)
   geht; $eintrag(was, text, grund) baut den Eintrag für den Verlauf. $fn läuft zweimal: zuerst zur Probe, damit eine Ablehnung
   keine Fotos verbraucht, dann unter der Sperre. Rückgabe [Aufgabe, neu?] – false, wenn dieselbe Änderung schon gespeichert ist. */
function hm_aendern(array $ich, array $b, callable $fn): array
{
    $schluessel = $b['schluessel'] ?? null;
    if (!is_string($schluessel) || !preg_match('/^[0-9a-f]{32}$/D', $schluessel)) throw new InvalidArgumentException('Ungültige Anfrage.');
    $fotos = [];
    $eintrag = function (string $was, string $text = '', string $grund = '') use ($ich, $schluessel, &$fotos): array {
        return ['t' => now(), 'vonId' => $ich['id'], 'von' => $ich['name'], 'was' => $was, 'schluessel' => $schluessel] + array_filter(['text' => $text, 'grund' => $grund, 'fotos' => $fotos]);
    };
    $d = hm_doc();
    if ($a = hm_schon($d, $ich, $schluessel)) return [$a, false];
    $fn($d, $eintrag);
    $fotos = hm_fotos_uebernehmen($ich, $b['fotos'] ?? null);
    $neu = false;
    try {
        $a = with_lock(HM_SPERRE, function () use ($ich, $schluessel, $fn, $eintrag, &$neu): array {
            $d = hm_doc();
            if ($a = hm_schon($d, $ich, $schluessel)) return $a;
            $a = $fn($d, $eintrag);
            hm_schreiben($d);
            $neu = true;
            return $a;
        });
    } finally {
        if (!$neu) hm_fotos_entfernen($fotos);
    }
    return [$a, $neu];
}
function hm_einstellen(array $ich, array $b): array
{
    $angaben = hm_angaben($b);
    return hm_aendern($ich, $b, function (array &$d, callable $eintrag) use ($ich, $angaben): array {
        if (count($d['liste']) >= HM_MAX_AUFGABEN) hm_ablehnen('Die Liste der Aufgaben ist voll. Bitte an den Administrator wenden.', 422);
        return $d['liste'][] = ['id' => bin2hex(random_bytes(8)), 'nr' => $d['naechste']++] + $angaben
            + ['stand' => 'offen', 'grund' => '', 'von' => ['id' => $ich['id'], 'name' => $ich['name']], 't' => now(), 'r' => 1, 'verlauf' => [$eintrag('einstellen')]];
    });
}
/* Einen Schritt aus HM_SCHRITTE gehen */
function hm_schritt(array $ich, array $b): array
{
    $schritt = $b['schritt'] ?? null; $grund = '';
    if (!is_string($schritt) || !isset(HM_SCHRITTE[$schritt])) throw new InvalidArgumentException('Unbekannter Schritt.');
    $s = HM_SCHRITTE[$schritt];
    if ($schritt === 'warten') {
        $grund = $b['grund'] ?? null;
        if (!is_string($grund) || !isset(HM_GRUENDE[$grund])) throw new InvalidArgumentException('Bitte angeben, worauf die Aufgabe wartet.');
    }
    $pflicht = $s['text'] ?? ($grund === 'rueckfrage' ? 'Ihre Frage' : null);
    $text = hm_text($b['text'] ?? '', 2000, $pflicht ?? 'Vermerk', $pflicht !== null);
    if ($schritt === 'vermerk' && $text === '' && empty($b['fotos'])) throw new InvalidArgumentException('Bitte etwas eintragen oder ein Foto hinzufügen.');
    return hm_aendern($ich, $b, function (array &$d, callable $eintrag) use ($ich, $b, $schritt, $s, $grund, $text): array {
        $a = &$d['liste'][hm_stelle($d, $ich, $b['id'] ?? null)];
        if (!hm_darf($a, $ich, $s['wer'])) hm_ablehnen('Dafür fehlt Ihnen bei dieser Aufgabe die Berechtigung.', 403);
        if (!hm_passt($a, $schritt)) hm_ablehnen('Die Aufgabe hat inzwischen einen anderen Stand (' . HM_STAND[$a['stand']] . ').', 409);
        if (count($a['verlauf']) >= HM_MAX_VERLAUF) hm_ablehnen('Zu dieser Aufgabe gibt es schon sehr viele Einträge. Bitte eine neue Aufgabe einstellen.', 422);
        if ($s['nach'] !== null) { $a['stand'] = $s['nach']; $a['grund'] = $grund; }
        $a['verlauf'][] = $eintrag($schritt, $text, $grund);
        return $a;
    });
}
/* Angaben ändern; im Verlauf steht, welche. r: Fassung, die der Nutzer vor sich hatte */
function hm_angaben_aendern(array $ich, array $b): array
{
    $neu = hm_angaben($b);
    return hm_aendern($ich, ['fotos' => null] + $b, function (array &$d, callable $eintrag) use ($ich, $b, $neu): array {
        $a = &$d['liste'][hm_stelle($d, $ich, $b['id'] ?? null)];
        if (!hm_aenderbar($a, $ich)) hm_ablehnen('Diese Aufgabe lässt sich nicht mehr ändern. Bitte einen Vermerk eintragen.', 409);
        if (($b['r'] ?? null) !== $a['r']) hm_ablehnen('Die Angaben wurden inzwischen geändert. Nochmals „Speichern“ ersetzt sie durch Ihre.', 409);
        $namen = ['titel' => 'Aufgabe', 'ort' => 'Ort', 'eile' => 'Eile', 'termin' => 'Termin', 'text' => 'Beschreibung'];
        $was = array_intersect_key($namen, array_diff_assoc($neu, array_intersect_key($a, $neu)));
        if (!$was) hm_ablehnen('Es wurde nichts geändert.', 422);
        $a = array_replace($a, $neu, ['r' => $a['r'] + 1]);
        $a['verlauf'][] = $eintrag('aendern', implode(', ', $was));
        return $a;
    });
}
/* Orte ersetzen: Reihenfolge wie eingegeben, jeder Name einmal. Aufgaben behalten ihren Ort. */
function hm_orte_speichern(array $b): array
{
    if (!is_array($b['orte'] ?? null) || count($b['orte']) > HM_MAX_ORTE) throw new InvalidArgumentException('Höchstens ' . HM_MAX_ORTE . ' Orte.');
    $orte = [];
    foreach ($b['orte'] as $o) { $o = hm_zeilentext($o, 60, 'Ort'); $orte[mb_strtolower($o)] ??= $o; }
    $r = with_lock('hausmeister-einstellungen', function () use ($b, $orte) {
        $e = hm_einstellungen();
        if (($b['rev'] ?? null) !== $e['rev']) return null;
        $e = ['rev' => $e['rev'] + 1, 'orte' => array_values($orte)] + $e;
        store_write('hausmeister-einstellungen', $e);
        return $e;
    });
    return $r ?? hm_ablehnen('Die Orte wurden inzwischen geändert. Bitte neu öffnen.', 409);
}

/* ---------- Bescheid geben ---------- */
/* Aktive Mitarbeiter mit Anmeldung und gültiger E-Mail-Adresse */
function hm_erreichbar(?array $u): bool
{
    return $u !== null && !empty($u['active']) && nutzer_hat_zugang($u) && filter_var($u['email'] ?? '', FILTER_VALIDATE_EMAIL) !== false;
}
function hm_nutzer(string $id): ?array { $l = users_load(); $i = user_find($l, $id); return $i === null ? null : $l[$i]; }
/* Die Hausmeister: wer „bearbeiten“ ausdrücklich hat. Administratoren haben jedes Recht und bekämen sonst jede Meldung. */
function hm_hausmeister(): array
{
    return array_values(array_filter(users_load(), fn($u) => may($u, 'hausmeister.bearbeiten') && ($u['role'] !== 'admin' || in_array('hausmeister.bearbeiten', (array)($u['grant'] ?? []), true))));
}
/* Bekommt der Einsteller eine E-Mail, wenn $ich die Aufgabe erledigt? (Anzeige) */
function hm_bescheid(array $a, array $ich): bool
{
    return $a['von']['id'] !== $ich['id'] && mail_cfg_intern() !== null && hm_erreichbar(hm_nutzer($a['von']['id']));
}
/* E-Mail nach der Antwort senden; der Aufrufer wartet nicht auf das Postfach. $ich bekommt nie eine Mail über das eigene Tun. */
function hm_mail(array $an, array $ich, array $a, string $ueberschrift, string $text): void
{
    $cfg = mail_cfg_intern();
    $an = array_filter($an, fn($u) => hm_erreichbar($u) && (string)$u['id'] !== $ich['id']);
    if ($cfg === null || !$an) return;
    $url = MODULE['hausmeister']['oberflaechen']['intern']['adresse'] . '#aufgabe/' . $a['id'];
    $betreff = "$ueberschrift: {$a['titel']}";
    $absatz = $text === '' ? '' : "{$ich['name']}: $text";
    $html = '<p style="margin:0 0 12px;"><b>' . mail_h($a['titel']) . '</b><br>' . mail_h($a['ort']) . '</p>'
        . ($absatz === '' ? '' : '<p style="margin:0 0 12px;">' . nl2br(mail_h($absatz)) . '</p>') . mail_button_gross($url, 'Aufgabe öffnen');
    $fuss = 'Diese E-Mail kommt automatisch aus dem Modul Hausmeister der STAFL-Plattform.';
    $jobs = array_map(fn($u) => ['to' => $u['email'], 'name' => $u['name'], 'subject' => $betreff, 'text' => implode("\n\n", array_filter(["$ueberschrift", "{$a['titel']}\n{$a['ort']}", $absatz, $url, "-- \n$fuss"])),
        'html' => mail_layout_einladung($betreff, 'Hausmeister', $ueberschrift, $html, '', $fuss)], array_values($an));
    danach(function () use ($cfg, $jobs) {
        try {
            foreach (mail_send_many($cfg, $jobs) as $r) if (empty($r['ok'])) error_log('[wochenangebot] Hausmeister-Mail: ' . ($r['error'] ?? 'Versandfehler'));
        } catch (Throwable $e) {
            error_log('[wochenangebot] Hausmeister-Mail: ' . $e->getMessage());
        }
    });
}
function hm_mail_neu(array $a, array $ich): void
{
    if ($a['eile'] === 'sofort') hm_mail(hm_hausmeister(), $ich, $a, 'Neue eilige Aufgabe', $a['text']);
}
function hm_mail_schritt(array $a, array $ich, string $schritt): void
{
    $e = end($a['verlauf']);
    $rueckfrage = ($e['grund'] ?? '') === 'rueckfrage';
    $an = $rueckfrage ? 'einsteller' : (HM_SCHRITTE[$schritt]['mail'] ?? '');
    if ($an === '') return;
    // Bescheid an den Hausmeister, der zuletzt daran war – hat noch niemand angefangen, erfährt er es aus der Liste
    $id = $an === 'einsteller' ? $a['von']['id'] : (hm_letzter($a, fn($v) => (HM_SCHRITTE[$v['was']]['wer'] ?? '') === 'hausmeister')['vonId'] ?? '');
    $titel = $rueckfrage ? 'Rückfrage zu Ihrer Aufgabe' : ['erledigen' => 'Erledigt', 'antworten' => 'Antwort auf Ihre Rückfrage', 'oeffnen' => 'Noch nicht in Ordnung', 'zurueckziehen' => 'Aufgabe zurückgezogen'][$schritt];
    hm_mail([hm_nutzer($id)], $ich, $a, $titel, $e['text'] ?? '');
}

/* ---------- Startseite des Dashboards („Heute für Sie“) ---------- */
/* Hausmeister: eilige Aufgaben und solche mit nahem Termin · Einsteller: Rückfragen zu eigenen Aufgaben */
function hm_startseite(array $me): array
{
    $ich = hm_ich($me); $out = [];
    foreach (hm_zu_tun(hm_doc()) as $a) {
        $ziel = 'aufgabe/' . $a['id'];
        if ($a['grund'] === 'rueckfrage' && $a['von']['id'] === $ich['id']) { $out[] = ['art' => 'heute', 'titel' => 'Rückfrage beantworten: ' . $a['titel'], 'detail' => $a['ort'], 'ziel' => $ziel]; continue; }
        if (!$ich['bearbeiten'] || $a['stand'] === 'wartet') continue;
        $art = $a['termin'] === '' ? '' : startseite_art(startseite_tage($a['termin']));
        if ($art === '' && $a['eile'] === 'sofort') $art = 'heute';
        if ($art !== '') $out[] = ['art' => $art, 'titel' => $a['titel'], 'detail' => $a['ort'] . ($a['termin'] === '' ? '' : ' · bis ' . startseite_de($a['termin'])), 'datum' => $a['termin'], 'ziel' => $ziel];
    }
    return $out;
}
