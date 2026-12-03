<?php
declare(strict_types=1);
/* CRM · Akquise (Inhaber 03.12.2026): Pool möglicher Kunden, aus dem sich Verkäufer Kontakte ziehen, sie bearbeiten und am
   Ende ins CRM übernehmen. Aktionen crm_akquise* in app/api/aktionen/crm.php, Oberfläche app/module/crm/akquise.js.

   Dokument crm-akquise: { liste: [Kontakt] } – ein Kontakt hat die Adressfelder eines Interessenten, dazu Website, Hinweis,
   Bereich (= Kategorie CRM_SEGMENTE), Liste (quelle) und den Stand:
     pool   noch niemandem zugeordnet (Import oder zurückgegeben)
     offen  von einem Mitarbeiter gezogen (von, vonName, gezogen) – „Meine Akquise“
     kein   kein Interesse (grund) – bleibt beim Mitarbeiter, bis er zurück in den Pool geht
   Ein Kontakt hat von Anfang an einen Schlüssel wie ein Interessent („i…“). Gezogene Kontakte nutzen damit Kundenblatt
   (crm-kunden: Ansprechpartner, Interessen, Wiedervorlage) und Verlauf (crm-aktivitaeten) des CRM unverändert – die
   Schlüsselprüfungen in crm.php kennen sie (akq_in_arbeit). „Ins CRM übernehmen“ verschiebt nur die Zeile nach
   crm-interessenten: Kundenblatt und Verlauf gehen mit, nichts wird kopiert. Solange ein Kontakt in der Akquise ist, steht er
   in keiner Liste des CRM (Kunden, Wiedervorlagen, Karte, Cockpit, Auswertung, CSV).
   Rechte (GR-103): ansehen crm.sehen (eigene Kontakte; alle mit crm.master), ziehen und bearbeiten crm.bearbeiten,
   Import crm.bearbeiten und crm.master. Alle Schreibvorgänge unter der Sperre „crm-kunden“ wie das übrige CRM. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* shortcut: Pool und gezogene Kontakte stehen in einem Dokument, jede Suche liest es ganz – gemessen mit 10 000 Kontakten
   (5,6 MB): lesen, ändern, schreiben 77 ms und 34 MB Spitze (Betrieb: memory_limit 128M); bei 20 000 schon 68 MB. Wird der
   Pool größer, gehört er in eine eigene Tabelle mit Index statt in ein Dokument. */
const AKQ_MAX = 10000;         // Kontakte in der Akquise (Pool und gezogen)
const AKQ_IMPORT_MAX = 5000;   // Zeilen je Import
const AKQ_ZIEHEN_MAX = 25;     // Kontakte, die jemand auf einmal zieht
const AKQ_POOL_ZEILEN = 50;    // Treffer, die die Poolsuche an den Browser gibt
const AKQ_STAENDE = ['pool', 'offen', 'kein'];
const AKQ_FELDER = ['firma' => [120, 'Firma'], 'ansprechpartner' => [120, 'Ansprechpartner'], 'strasse' => [120, 'Straße'], 'plz' => [10, 'PLZ'], 'ort' => [80, 'Ort'],
    'land' => [60, 'Land'], 'telefon' => [40, 'Telefon'], 'email' => [160, 'E-Mail'], 'website' => [160, 'Website'], 'hinweis' => [300, 'Hinweis']];

function akq_doc(): array
{
    $d = store_read('crm-akquise');
    return ['rev' => (int)($d['rev'] ?? 0), 'liste' => is_array($d['liste'] ?? null) ? array_values($d['liste']) : []];
}
function akq_find(array $doc, string $id): ?int
{
    foreach ($doc['liste'] as $i => $l) if ($l['id'] === $id) return $i;
    return null;
}
/* Gezogener Kontakt (Stand offen oder kein Interesse): für ihn gelten Kundenblatt und Verlauf des CRM */
function akq_in_arbeit(string $id): ?array
{
    foreach (akq_doc()['liste'] as $l) if ($l['id'] === $id) return $l['stand'] === 'pool' ? null : $l;
    return null;
}
/* Wer darf den Stand eines gezogenen Kontakts ändern: wer ihn gezogen hat oder crm.master */
function akq_eigen(array $l, array $me): void
{
    if (($l['von'] ?? '') !== $me['id'] && !may($me, 'crm.master')) fail('Diesen Kontakt bearbeitet ' . (($l['vonName'] ?? '') ?: 'ein Kollege') . '.', 403);
}

/* Vergleichsschlüssel gegen doppelte Einträge: Firma ohne Rechtsform, Satzzeichen und Groß-/Kleinschreibung, dazu die PLZ */
function akq_norm(string $firma, string $plz): string
{
    $f = preg_replace('/\b(gmbh|mbh|co|kg|ohg|ug|ag|eg|ek|e\.k\.|gbr|e\.v\.)\b/u', ' ', mb_strtolower($firma)) ?? '';
    return (preg_replace('/[^\p{L}\p{N}]+/u', '', $f) ?? '') . '|' . ltrim(preg_replace('/\s+/', '', $plz) ?? '', '0');
}

/* Eingaben eines Kontakts prüfen (Anlegen und „Firmendaten bearbeiten“) */
function akq_pruefen(array $b, ?array $alt): array
{
    $row = [];
    foreach (AKQ_FELDER as $f => [$max, $was]) $row[$f] = $f === 'email' ? crm_email($b[$f] ?? '', $was) : crm_text($b[$f] ?? '', $max, $was);
    if (mb_strlen($row['firma']) < 2) throw new InvalidArgumentException('Bitte den Namen der Firma angeben.');
    crm_plz_pruefen($row['plz'], $row['land'], (string)($alt['plz'] ?? ''));
    $row['bereich'] = crm_wahl($b['bereich'] ?? '', CRM_SEGMENTE, 'Bereich') ?: 'Nicht zugeordnet';
    return $row;
}

/* Stufe eines gezogenen Kontakts für die Liste: neu gezogen → in Kontakt (eine Aktivität) → Angebot gesendet (Aktivität „Angebot“) */
function akq_stufen(): array
{
    $s = [];
    foreach (crm_aktivitaeten_doc()['liste'] as $a) {
        if (($a['key'][0] ?? '') !== 'i') continue;
        $s[$a['key']] = ($a['art'] === 'Angebot' || ($s[$a['key']] ?? '') === 'angebot') ? 'angebot' : 'kontakt';
    }
    return $s;
}
/* Ein Kontakt für die Oberfläche – dieselbe Form wie ein Eintrag aus crm_liste (art „akquise“), damit das Kunden-Pop-up ihn zeigt */
function akq_eintrag(array $l, array $blaetter, array $stufen): array
{
    $row = ['key' => $l['id'], 'art' => 'akquise', 'nr' => '', 'gruppe' => '', 'gruppeNr' => '', 'aktiv' => true, 'stammAktiv' => true, 'angebote' => [], 'vertreter' => '', 'vertreter2' => ''];
    foreach (AKQ_FELDER as $f => $_) $row[$f] = (string)($l[$f] ?? '');
    $row['crm'] = crm_blatt($blaetter[$l['id']] ?? null, true, true);
    $row['aktivitaeten'] = isset($stufen[$l['id']]) ? 1 : 0;
    $row['akquise'] = ['stand' => $l['stand'], 'stufe' => $stufen[$l['id']] ?? 'neu', 'bereich' => (string)($l['bereich'] ?? ''), 'quelle' => (string)($l['quelle'] ?? ''),
                       'von' => (string)($l['von'] ?? ''), 'vonName' => (string)($l['vonName'] ?? ''), 'gezogen' => (string)($l['gezogen'] ?? ''), 'grund' => (string)($l['grund'] ?? ''),
                       'gezogenAm' => ortstag((string)($l['gezogen'] ?? '')),
                       // was vorher war (kein Interesse, zurück im Pool) – die letzten drei Einträge
                       'hist' => array_map(fn($h) => ['am' => ortstag((string)($h['am'] ?? '')), 'wer' => (string)($h['wer'] ?? ''), 'was' => (string)($h['was'] ?? '')],
                                           array_slice(is_array($l['hist'] ?? null) ? $l['hist'] : [], -3))];
    return $row;
}
/* Ein gezogener Kontakt als Eintrag (nach dem Speichern an die Oberfläche zurück) – null, wenn er nicht (mehr) in Arbeit ist */
function akq_eintrag_von(string $id): ?array
{
    $l = akq_in_arbeit($id);
    return $l ? akq_eintrag($l, crm_kunden_doc()['eintraege'], akq_stufen()) : null;
}

/* Reiter „Akquise“: die gezogenen Kontakte (eigene; mit crm.master alle), Größe des Pools und Übernahmen dieses Monats */
function akq_start(array $me): array
{
    $master = may($me, 'crm.master');
    $blaetter = crm_kunden_doc()['eintraege']; $stufen = akq_stufen();
    $kontakte = []; $pool = 0;
    foreach (akq_doc()['liste'] as $l) {
        if ($l['stand'] === 'pool') { $pool++; continue; }
        if ($master || ($l['von'] ?? '') === $me['id']) $kontakte[] = akq_eintrag($l, $blaetter, $stufen);
    }
    usort($kontakte, fn($a, $b) => strnatcasecmp($a['firma'], $b['firma']) ?: strcmp($a['key'], $b['key']));
    $monat = date('Y-m'); $ueb = ['meine' => 0, 'alle' => 0];
    foreach (crm_interessenten_doc()['liste'] as $i) {
        if (!str_starts_with((string)($i['akquise']['uebernommen'] ?? ''), $monat)) continue;
        $ueb['alle']++;
        if (($i['akquise']['vonId'] ?? '') === $me['id']) $ueb['meine']++;
    }
    return ['ok' => true, 'ich' => $me['id'], 'master' => $master, 'importieren' => $master && may($me, 'crm.bearbeiten'), 'pool' => $pool,
            'uebernommen' => $master ? $ueb : ['meine' => $ueb['meine']], 'kontakte' => $kontakte];
}

/* Poolsuche nach der Suchregel der Plattform (such_passt) in Firma, Ort, PLZ, Ansprechpartner, Telefon, Hinweis; dazu Bereich,
   PLZ-Anfang, Liste und „nur mit Telefon“. Antwort: höchstens AKQ_POOL_ZEILEN Treffer, die Zahl aller Treffer, Treffer je Bereich (ohne den
   Bereichsfilter – für die Auswahl) und die Listen im Pool */
function akq_pool(array $q): array
{
    $suche = crm_text($q['q'] ?? '', 80, 'Suche');
    $bereich = crm_wahl($q['bereich'] ?? '', CRM_SEGMENTE, 'Bereich');
    $plz = is_string($q['plz'] ?? null) && preg_match('/^\d{1,5}$/', $q['plz']) ? $q['plz'] : '';
    $quelle = crm_text($q['quelle'] ?? '', 80, 'Liste');
    $tel = ($q['tel'] ?? false) === true;
    $treffer = []; $jeBereich = []; $quellen = []; $pool = 0;
    foreach (akq_doc()['liste'] as $l) {
        if ($l['stand'] !== 'pool') continue;
        $pool++;
        $qn = (string)($l['quelle'] ?? '');
        if ($qn !== '') $quellen[$qn] = ($quellen[$qn] ?? 0) + 1;
        if ($quelle !== '' && $qn !== $quelle) continue;
        if ($plz !== '' && !str_starts_with((string)$l['plz'], $plz)) continue;
        if ($tel && trim((string)$l['telefon']) === '') continue;
        if (!such_passt($suche, [$l['firma'], $l['ort'], $l['plz'], $l['ansprechpartner'], $l['telefon'], $l['hinweis'] ?? ''])) continue;
        $b = (string)($l['bereich'] ?? 'Nicht zugeordnet');
        $jeBereich[$b] = ($jeBereich[$b] ?? 0) + 1;
        if ($bereich === '' || $b === $bereich) $treffer[] = $l;
    }
    usort($treffer, fn($a, $b) => strnatcasecmp($a['firma'], $b['firma']) ?: strcmp($a['id'], $b['id']));
    ksort($quellen, SORT_NATURAL | SORT_FLAG_CASE);
    $zeilen = [];
    foreach (array_slice($treffer, 0, AKQ_POOL_ZEILEN) as $l) {
        $hist = is_array($l['hist'] ?? null) ? $l['hist'] : [];
        $zuletzt = $hist ? $hist[count($hist) - 1] : null;   // schon einmal in der Akquise gewesen
        $zeilen[] = ['id' => $l['id'], 'firma' => $l['firma'], 'plz' => $l['plz'], 'ort' => $l['ort'], 'telefon' => $l['telefon'], 'bereich' => (string)($l['bereich'] ?? ''),
                     'quelle' => (string)($l['quelle'] ?? ''), 'vorher' => $zuletzt ? ['was' => (string)$zuletzt['was'], 'am' => ortstag((string)$zuletzt['am']), 'wer' => (string)$zuletzt['wer']] : null];
    }
    return ['ok' => true, 'pool' => $pool, 'treffer' => count($treffer), 'zeilen' => $zeilen, 'bereiche' => (object)$jeBereich, 'quellen' => (object)$quellen];
}

/* Kontakte aus dem Pool ziehen: nur was noch im Pool ist – inzwischen von jemand anderem gezogene werden genannt, nicht gezogen */
function akq_ziehen($ids, array $me): array
{
    if (!is_array($ids) || !array_is_list($ids) || !$ids) fail('Bitte mindestens einen Kontakt auswählen.', 422);
    if (count($ids) > AKQ_ZIEHEN_MAX) fail('Höchstens ' . AKQ_ZIEHEN_MAX . ' Kontakte auf einmal.', 422);
    $ids = array_flip(array_filter($ids, 'is_string'));
    [$gezogen, $weg] = with_lock('crm-kunden', function () use ($ids, $me) {
        $doc = akq_doc(); $gezogen = []; $weg = [];
        foreach ($doc['liste'] as $i => $l) {
            if (!isset($ids[$l['id']])) continue;
            if ($l['stand'] !== 'pool') { $weg[] = $l['firma']; continue; }
            $doc['liste'][$i] = array_merge($l, ['stand' => 'offen', 'von' => $me['id'], 'vonName' => $me['name'], 'gezogen' => now(), 'grund' => '']);
            $gezogen[] = $l['id'];
        }
        if ($gezogen) crm_schreiben('crm-akquise', $doc);
        return [$gezogen, $weg];
    });
    if ($gezogen) audit('crm', 'CRM: Akquise – ' . count($gezogen) . (count($gezogen) === 1 ? ' Kontakt' : ' Kontakte') . ' aus dem Pool gezogen');
    return ['ok' => true, 'kontakte' => array_values(array_filter(array_map('akq_eintrag_von', $gezogen))), 'vergeben' => $weg];
}

/* Kontakt anlegen (gehört gleich dem Anlegenden – oder mit „pool“ in den Pool) oder die Firmendaten eines gezogenen Kontakts
   ändern (wer ihn gezogen hat oder crm.master) */
function akq_speichern(array $b, array $me): array
{
    $id = is_string($b['id'] ?? null) ? $b['id'] : '';
    $insPool = $id === '' && ($b['pool'] ?? false) === true;
    $res = with_lock('crm-kunden', function () use ($b, $id, $insPool, $me) {
        $doc = akq_doc();
        $i = $id === '' ? null : akq_find($doc, $id);
        if ($id !== '' && $i === null) fail('Kontakt nicht gefunden.', 404);
        if ($i === null && count($doc['liste']) >= AKQ_MAX) fail('Zu viele Kontakte in der Akquise (höchstens ' . AKQ_MAX . ').', 422);
        $alt = $i === null ? null : $doc['liste'][$i];
        if ($alt !== null) { if ($alt['stand'] === 'pool') fail('Kontakt nicht gefunden.', 404); akq_eigen($alt, $me); }
        $row = akq_pruefen($b, $alt);
        if ($alt === null) {
            $row = ['id' => crm_id('i')] + $row + ['quelle' => 'Von Hand angelegt', 'hist' => [], 'erstellt' => now(), 'erstelltVon' => $me['name']]
                 + ($insPool ? ['stand' => 'pool', 'von' => '', 'vonName' => '', 'gezogen' => '', 'grund' => '']
                             : ['stand' => 'offen', 'von' => $me['id'], 'vonName' => $me['name'], 'gezogen' => now(), 'grund' => '']);
            $doc['liste'][] = $row + ['geaendert' => now(), 'geaendertVon' => $me['name']];
        } else {
            $doc['liste'][$i] = array_merge($alt, $row, ['geaendert' => now(), 'geaendertVon' => $me['name']]);
        }
        crm_schreiben('crm-akquise', $doc);
        return ['id' => $alt['id'] ?? $row['id'], 'neu' => $alt === null];
    });
    audit('crm', $res['neu'] ? 'CRM: Akquise – Kontakt angelegt' : 'CRM: Akquise – Firmendaten geändert');
    return ['ok' => true, 'kontakt' => akq_eintrag_von($res['id']), 'pool' => $insPool];
}

/* Ergebnis eines gezogenen Kontakts: „kein“ Interesse (mit Grund), zurück in den „pool“, oder wieder „offen“ (aufnehmen).
   Kundenblatt und Verlauf bleiben am Kontakt – wer ihn später wieder zieht, sieht, was war (hist); nur der nächste Schritt
   mit seiner Wiedervorlage entfällt, damit ein abgelegter Kontakt niemanden mehr erinnert. */
function akq_stand_setzen(array $b, array $me): array
{
    $id = is_string($b['id'] ?? null) ? $b['id'] : '';
    $stand = crm_wahl($b['stand'] ?? '', AKQ_STAENDE, 'Stand', false);
    $grund = $stand === 'kein' ? crm_text($b['grund'] ?? '', 160, 'Grund') : '';
    $was = with_lock('crm-kunden', function () use ($id, $stand, $grund, $me) {
        $doc = akq_doc(); $i = akq_find($doc, $id);
        if ($i === null || $doc['liste'][$i]['stand'] === 'pool') fail('Kontakt nicht gefunden.', 404);
        $l = $doc['liste'][$i];
        akq_eigen($l, $me);
        if ($l['stand'] === $stand) return null;
        $vorGrund = (string)($l['grund'] ?? '');
        $was = ['pool' => ($l['stand'] === 'kein' ? 'kein Interesse' . ($vorGrund !== '' ? " ($vorGrund)" : '') . ', ' : '') . 'zurück in den Pool',
                'kein' => 'kein Interesse' . ($grund !== '' ? ": $grund" : ''), 'offen' => 'wieder aufgenommen'][$stand];
        $kb = crm_kunden_doc();
        if ($stand !== 'offen' && (($kb['eintraege'][$id]['naechsterSchritt'] ?? '') !== '' || ($kb['eintraege'][$id]['wiedervorlage'] ?? '') !== '')) {
            $kb['eintraege'][$id] = array_merge($kb['eintraege'][$id], ['naechsterSchritt' => '', 'wiedervorlage' => '']);
            crm_schreiben('crm-kunden', $kb);
        }
        $l['hist'] = array_slice([...(is_array($l['hist'] ?? null) ? $l['hist'] : []), ['am' => now(), 'wer' => $me['name'], 'was' => $was]], -20);
        $doc['liste'][$i] = array_merge($l, ['stand' => $stand, 'grund' => $grund, 'geaendert' => now(), 'geaendertVon' => $me['name']],
                                        $stand === 'pool' ? ['von' => '', 'vonName' => '', 'gezogen' => ''] : []);
        crm_schreiben('crm-akquise', $doc);
        return $was;
    });
    if ($was !== null) audit('crm', 'CRM: Akquise – Kontakt: ' . ['pool' => 'zurück in den Pool', 'kein' => 'kein Interesse', 'offen' => 'wieder aufgenommen'][$stand]);   // ohne den Grund (Freitext)
    return ['ok' => true, 'kontakt' => akq_eintrag_von($id)];
}

/* Ins CRM übernehmen: die Zeile wird Interessent (gleicher Schlüssel – Kundenblatt, Interessen, Ansprechpartner und Verlauf
   bleiben), Vertreter = der des Mitarbeiters, der den Kontakt gezogen hat; der Bereich wird die Kategorie des Kundenblatts.
   Wiederholbar: steht der Kontakt nach einem Abbruch schon bei den Interessenten, wird er nur noch aus der Akquise genommen. */
function akq_uebernehmen($id, array $me): string
{
    $id = is_string($id) ? $id : '';
    with_lock('crm-kunden', function () use ($id, $me) {
        $doc = akq_doc(); $i = akq_find($doc, $id);
        if ($i === null || $doc['liste'][$i]['stand'] !== 'offen') fail('Kontakt nicht gefunden.', 404);
        $l = $doc['liste'][$i];
        akq_eigen($l, $me);
        $int = crm_interessenten_doc();
        if (!in_array($id, array_column($int['liste'], 'id'), true)) {
            if (count($int['liste']) >= CRM_MAX_INTERESSENTEN) fail('Zu viele Interessenten (höchstens ' . CRM_MAX_INTERESSENTEN . ').', 422);
            $vt = '';
            foreach (users_load() as $u) if (($u['id'] ?? '') === ($l['von'] ?? '')) $vt = (string)($u['vertreter'] ?? '');
            $row = ['id' => $id];
            foreach (CRM_INTERESSENT_FELDER as $f => $_) $row[$f] = (string)($l[$f] ?? '');
            $row['vertreter'] = in_array($vt, array_column(crm_vertreter(), 'nr'), true) ? $vt : '';
            $int['liste'][] = $row + ['aktiv' => true, 'website' => (string)($l['website'] ?? ''), 'hinweis' => (string)($l['hinweis'] ?? ''),
                'akquise' => ['quelle' => (string)($l['quelle'] ?? ''), 'gezogen' => (string)($l['gezogen'] ?? ''), 'von' => (string)($l['vonName'] ?? ''), 'vonId' => (string)($l['von'] ?? ''), 'uebernommen' => date('Y-m-d')],
                'erstellt' => $l['erstellt'] ?? now(), 'erstelltVon' => $l['erstelltVon'] ?? $me['name'], 'geaendert' => now(), 'geaendertVon' => $me['name']];
            crm_schreiben('crm-interessenten', $int);
            $kb = crm_kunden_doc();
            if (($l['bereich'] ?? '') !== '' && empty($kb['eintraege'][$id]['segment'])) {
                $kb['eintraege'][$id] = array_merge($kb['eintraege'][$id] ?? [], ['segment' => $l['bereich'], 'geaendert' => now(), 'geaendertVon' => $me['name']]);
                crm_schreiben('crm-kunden', $kb);
            }
        }
        array_splice($doc['liste'], $i, 1);
        crm_schreiben('crm-akquise', $doc);
    });
    audit('crm', 'CRM: Akquise – Kontakt ins CRM übernommen (Interessent)');
    return $id;
}

/* ---------- Import einer Liste (Excel, erstes Tabellenblatt als Raster vom Browser) ----------
   Die Kopfzeile bestimmt die Spalten (Firma ist Pflicht). Übersprungen wird, was schon da ist: doppelt in der Datei, schon in
   der Akquise, schon Kunde oder Interessent (Firma ohne Rechtsform + PLZ). Vorschau und Übernahme rechnen gleich. */
const AKQ_SPALTEN = ['firma' => '/^(firma|firmenname|name|unternehmen|betrieb)/u', 'ansprechpartner' => '/^(ansprechpartner|kontakt|inhaber)/u',
    'strasse' => '/^(stra(ß|ss)e|str\.?$|adresse|anschrift)/u', 'plz' => '/^(plz|postleitzahl)/u', 'ort' => '/^(ort|stadt)/u', 'land' => '/^land/u',
    'telefon' => '/^(telefon|tel\.?$|phone)/u', 'email' => '/^(e-?mail|mail)/u', 'website' => '/^(website|webseite|web$|homepage|internet|url)/u',
    'hinweis' => '/^(hinweis|notiz|bemerkung|info)/u', 'bereich' => '/^(bereich|kategorie|branche|segment)/u'];
function akq_import(array $b, array $me, bool $uebernehmen): array
{
    $grid = $b['grid'] ?? null;
    if (!is_array($grid) || !array_is_list($grid) || count($grid) < 2) fail('Die Datei enthält keine Zeilen unter der Kopfzeile.', 422);
    if (count($grid) > AKQ_IMPORT_MAX + 1) fail('Höchstens ' . AKQ_IMPORT_MAX . ' Zeilen je Import – bitte die Liste teilen.', 422);
    $quelle = crm_text($b['quelle'] ?? '', 80, 'Name der Liste');
    if ($quelle === '') fail('Bitte einen Namen für die Liste angeben (z. B. „Gastro Nord 12/2026“).', 422);
    $standard = crm_wahl($b['bereich'] ?? '', CRM_SEGMENTE, 'Bereich') ?: 'Nicht zugeordnet';
    // Zelle als Text: Zeilenumbrüche und mehrfache Leerzeichen zu einem Leerzeichen, Steuerzeichen entfernt (wie crm_text)
    $zelle = fn($v) => is_scalar($v) ? trim(preg_replace(['/\s+/u', '/[\x00-\x1F\x7F]/u'], [' ', ''], (string)$v) ?? '') : '';
    $spalten = [];
    foreach (is_array($grid[0]) ? $grid[0] : [] as $i => $kopf) {
        $k = mb_strtolower($zelle($kopf));
        foreach (AKQ_SPALTEN as $f => $muster) if (!isset($spalten[$f]) && $k !== '' && preg_match($muster, $k)) { $spalten[$f] = $i; break; }
    }
    if (!isset($spalten['firma'])) fail('In der ersten Zeile fehlt die Spalte „Firma“. Erkannt werden: Firma, Straße, PLZ, Ort, Land, Telefon, E-Mail, Ansprechpartner, Bereich, Website, Hinweis.', 422);
    $segment = [];
    foreach (CRM_SEGMENTE as $s) $segment[mb_strtolower($s)] = $s;

    return with_lock('crm-kunden', function () use ($grid, $spalten, $zelle, $segment, $standard, $quelle, $uebernehmen, $me) {
        $doc = akq_doc();
        $da = [];   // Vergleichsschlüssel → woher bekannt
        foreach ($doc['liste'] as $l) $da[akq_norm($l['firma'], $l['plz'])] = 'vorhanden';
        foreach (customers_load()['customers'] as $c) if (is_array($c)) $da[akq_norm((string)($c['firma'] ?? ''), (string)($c['plz'] ?? ''))] = 'kunde';
        foreach (crm_interessenten_doc()['liste'] as $c) $da[akq_norm($c['firma'], $c['plz'])] = 'kunde';
        $zahlen = ['neu' => 0, 'doppelt' => 0, 'vorhanden' => 0, 'kunde' => 0, 'fehler' => 0];
        $zeilen = []; $neu = [];
        foreach (array_slice($grid, 1) as $n => $z) {
            $row = [];
            foreach (AKQ_FELDER as $f => [$max]) $row[$f] = mb_substr(isset($spalten[$f]) && is_array($z) ? $zelle($z[$spalten[$f]] ?? '') : '', 0, $max);
            if (implode('', $row) === '') continue;   // Leerzeile
            // Excel liest Postleitzahlen als Zahl: „1067“ ist in Deutschland 01067
            if (preg_match('/^\d{4}$/', $row['plz']) && in_array(mb_strtolower($row['land']), ['', 'deutschland', 'de', 'germany'], true)) $row['plz'] = '0' . $row['plz'];
            if ($row['email'] !== '' && filter_var($row['email'], FILTER_VALIDATE_EMAIL) === false) $row['email'] = '';
            $art = 'neu';
            if (mb_strlen($row['firma']) < 2) $art = 'fehler';
            else { $key = akq_norm($row['firma'], $row['plz']); $art = $da[$key] ?? 'neu'; $da[$key] ??= 'doppelt'; }
            $zahlen[$art]++;
            if (count($zeilen) < 30) $zeilen[] = ['zeile' => $n + 2, 'art' => $art, 'firma' => $row['firma'], 'ort' => trim($row['plz'] . ' ' . $row['ort'])];
            if ($art !== 'neu') continue;
            $b = isset($spalten['bereich']) && is_array($z) ? ($segment[mb_strtolower($zelle($z[$spalten['bereich']] ?? ''))] ?? $standard) : $standard;
            $neu[] = ['id' => crm_id('i')] + $row + ['bereich' => $b, 'quelle' => $quelle, 'stand' => 'pool', 'von' => '', 'vonName' => '', 'gezogen' => '', 'grund' => '', 'hist' => [],
                      'erstellt' => now(), 'erstelltVon' => $me['name'], 'geaendert' => now(), 'geaendertVon' => $me['name']];
        }
        if (count($doc['liste']) + count($neu) > AKQ_MAX) fail('Damit wären es mehr als ' . AKQ_MAX . ' Kontakte in der Akquise.', 422);
        if ($uebernehmen && $neu) {
            $doc['liste'] = array_merge($doc['liste'], $neu);
            crm_schreiben('crm-akquise', $doc);
            audit('crm', 'CRM: Akquise – Liste „' . $quelle . '“ importiert (' . count($neu) . ' neue Kontakte)');
        }
        return ['ok' => true, 'uebernommen' => $uebernehmen && (bool)$neu, 'zahlen' => $zahlen, 'zeilen' => $zeilen,
                'spalten' => array_map(fn($f) => AKQ_FELDER[$f][1] ?? 'Bereich', array_keys($spalten))];   // erkannte Spalten mit ihrem Namen
    });
}
