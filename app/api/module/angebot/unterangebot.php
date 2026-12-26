<?php
declare(strict_types=1);
/* STAFL-Plattform · Angebot · Unterangebote (Auftrag des Inhabers 09.12.2026): ein Kundenangebot, das dieselben Artikel wie
   ein anderes Angebot (das Basisangebot) zeigt – jeder Preis um einen festen Aufschlag in €/kg höher. Gepflegt wird nur das
   Basisangebot; das Unterangebot hat keine eigenen Artikel, Preise oder Texte.

   Eintrag im Dokument „angebote“ (nur erweitert, GR-006); fallback wird mit der Regel 'hidden' – beim Veröffentlichen, damit
   ein bisher „folgendes“ Angebot seinen Kunden bis dahin nicht leer erscheint:
     unterangebot: {basis: <Angebots-ID>, aufschlag: <€/kg>}                – eingestellt unter Stammdaten → Angebote
     unterangebotVeroeffentlicht: {basis, aufschlag}                         – gilt für die Kunden, gesetzt beim Veröffentlichen
   Wie jede Preisänderung gilt eine neue oder geänderte Regel erst mit dem Veröffentlichen (Modul Versand: Zeile unter
   „Angebotspreise“): sonst nähme ein Bestellwunsch auf dem alten Stand den neuen Preis an (die Prüfung von publishedAt sähe
   nichts), die Wochenablage und der Vergleich zur Vorwoche kennten den Aufschlag nicht, und das Recht zum Veröffentlichen
   wäre umgangen. Die veröffentlichte Regel steht bewusst in der Definition, nicht im veröffentlichten Angebot: Ältere
   Fassungen geben das Angebotsmodell fast ungefiltert an Kunden weiter, die Definitionen nie.
   Basis ist das Wochenangebot (std) oder ein Kundenangebot, das selbst kein Unter- oder Sonderangebot ist.

   Aufgelöst nur auf dem Server in offer_resolve (lib/angebote.php → unterangebot_resolve): das Basisangebot so, wie seine
   Kunden es sehen (Artikel, Bezeichnungen, Gruppen, Reihenfolge, Design, Empfehlungen), dann jeder Preis mit Wert plus
   Aufschlag – Grundpreis, Zusatzpreise, Sonderposten und ihr „statt“-Preis; „auf Anfrage“ und „ohne Preis“ bleiben. Ohne
   die Werbung der Basis: ihre Texte können deren Preise nennen. Kunden sehen das Ergebnis unter Name und ID des
   Unterangebots, nie Basis oder Aufschlag (GR-002). Bestellwunsch, PDF, E-Mails, Sonderposten, Vorwoche und frühere Wochen
   gehen alle durch offer_resolve und rechnen deshalb gleich. Ein Angebot wird nur Unterangebot, solange es keine eigenen
   Artikel hat (unterangebote_pruefen; der Editor lässt Unterangebote nicht wählen) – so ist ein Unterangebot auf einer älteren
   Fassung (Rückfall) leer, nie mit den Preisen der Basis; was danach doch an Einträgen in den Entwurf kommt (Entwurf aus
   einer älteren Version, veraltetes Fenster), nimmt das Veröffentlichen heraus (unterangebote_bereinigen). Im Dateibetrieb
   bleibt die neue Regel stehen, wenn das Veröffentlichen danach scheitert; in SQLite setzt die Transaktion beides zurück. Ausnahme Vorschau mit Vergleich zur Vorwoche: Den Vergleich
   stempelt das Veröffentlichen mit den geltenden Regeln – ein noch nicht veröffentlichtes Unterangebot zeigt dort bis dahin die
   Änderungen des Wochenangebots. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const UNTER_AUFSCHLAG_MAX = 100;   // €/kg – mehr ist ein Tippfehler

/* Regel {basis, aufschlag} einer Definition: die veröffentlichte, mit $eingestellt die unter Stammdaten eingestellte */
function unterangebot_regel($def, bool $eingestellt = false): ?array
{
    $r = is_array($def) ? ($def[$eingestellt ? 'unterangebot' : 'unterangebotVeroeffentlicht'] ?? null) : null;
    return is_array($r) && is_string($r['basis'] ?? null) && $r['basis'] !== '' ? $r : null;
}

/* Definition, mit der der Entwurf aufgelöst wird (Vorschau, Artikelzahl im Modul Versand): die eingestellte Regel gilt als
   veröffentlicht, ebenso die des Basisangebots (basisDef) – eine Basis, deren Regel aufgehoben, aber noch veröffentlicht ist,
   hat im Entwurf schon eigene Preise (sonst bliebe die Vorschau leer) */
function unterangebot_entwurf(array $def): array
{
    $mit = function (array $d): array {
        unset($d['unterangebotVeroeffentlicht']);
        return ($r = unterangebot_regel($d, eingestellt: true)) ? $d + ['unterangebotVeroeffentlicht' => $r] : $d;
    };
    $def = $mit($def);
    $r = unterangebot_regel($def);
    if ($r && ($b = offer_def($r['basis']))) $def['basisDef'] = $mit($b);
    return $def;
}

/* Definition des Basisangebots oder null (ist selbst Unter- oder Sonderangebot). basisDef: die damalige aus der Wochenablage
   (module/angebot/wochen.php) bzw. die des Entwurfs. Fehlt die Basis inzwischen, gilt sie als Angebot mit eigener
   Artikelliste – ihre Einträge stehen im Modell, bis es neu veröffentlicht wird. */
function unterangebot_basis(array $def, array $r): ?array
{
    $b = is_array($def['basisDef'] ?? null) ? $def['basisDef'] : (offer_def($r['basis']) ?? ['id' => $r['basis'], 'name' => $r['basis'], 'fallback' => 'hidden']);
    return unterangebot_regel($b) || sonder_ist($b) ? null : $b;
}

/* Unterangebot auflösen: Basisangebot wie für seine Kunden, jeder Preis mit Wert plus Aufschlag. Ohne gültige Basis wie in
   älteren Fassungen (eigene Artikelliste ohne Einträge = leer). */
function unterangebot_resolve(array $m, array $def, array $r, bool $ausverkauftAusblenden): array
{
    $basis = unterangebot_basis($def, $r);
    if (!$basis) return offer_resolve($m, ['fallback' => 'hidden'] + array_diff_key($def, ['unterangebotVeroeffentlicht' => 1, 'basisDef' => 1]), $ausverkauftAusblenden);
    $a = (float)$r['aufschlag'];
    $plus = function (array $p) use ($a): array {
        unset($p['raw']);   // Zelltext des Uploads = Preis der Basis; verriete den Aufschlag (GR-002), auch bei „ohne Preis“
        if (($p['status'] ?? '') === 'value') $p['value'] = round((float)$p['value'] + $a, 4);
        return $p;
    };
    $res = offer_resolve($m, $basis, $ausverkauftAusblenden);
    foreach ($res['items'] as $i => $it) {
        $res['items'][$i]['price'] = $plus($it['price']);
        $res['items'][$i]['altPrices'] = array_map($plus, $it['altPrices'] ?? []);
        if (isset($it['regular'])) $res['items'][$i]['regular'] = round((float)$it['regular'] + $a, 4);
    }
    unset($res['meta']['werbung']);
    $res['meta']['offerId'] = $def['id'];
    $res['meta']['offerName'] = $def['name'];
    return $res;
}

/* Regel aus der Eingabe (offers_save): Basis als Text, Aufschlag 0 … UNTER_AUFSCHLAG_MAX €/kg auf den Cent */
function unterangebot_clean($v, string $name): array
{
    if (!is_array($v) || !is_string($v['basis'] ?? null) || $v['basis'] === '') throw new InvalidArgumentException("Bitte das Basisangebot für „{$name}“ wählen.");
    $x = $v['aufschlag'] ?? null;
    if (!is_int($x) && !is_float($x)) throw new InvalidArgumentException("Bitte den Aufschlag für „{$name}“ angeben (€/kg).");
    if ($x < 0 || $x > UNTER_AUFSCHLAG_MAX) throw new InvalidArgumentException("Der Aufschlag für „{$name}“ muss zwischen 0 und " . UNTER_AUFSCHLAG_MAX . ' €/kg liegen.');
    return ['basis' => $v['basis'], 'aufschlag' => round((float)$x, 2)];
}

/* offers_save, unter der Sperre „angebote“, nach der Übernahme der Felder aus der alten Fassung (eine Zeile ohne
   „unterangebot“ behält es so, null hebt es auf): prüft und bereinigt. Abgelehnt: eigene, fehlende oder verkettete Basis – so
   lässt sich ein Basisangebot auch nicht löschen, solange ein Unterangebot darauf zeigt, eingestellt oder veröffentlicht (die
   Kunden sähen sonst bis zum nächsten Veröffentlichen ein leeres Angebot) – und ein Angebot mit eigenen Artikeln,
   das erst jetzt Unterangebot wird. fallback: 'hidden', sobald die Regel gilt (neue Angebote gleich); bis dahin die gespeicherte
   Einstellung, auch gegen ältere Fenster (die rev steigt beim Veröffentlichen nicht). */
function unterangebote_pruefen(array $list, array $old): array
{
    $nach = array_column($list, null, 'id');
    $modell = null;
    foreach ($list as $i => $o) {
        $r = unterangebot_regel($o, eingestellt: true);
        $pb = unterangebot_regel($o)['basis'] ?? OFFER_STD;
        if (isset($old[$pb]) && !isset($nach[$pb]) && $pb !== ($r['basis'] ?? null)) throw new InvalidArgumentException("„{$old[$pb]['name']}“ ist für die Kunden noch das Basisangebot von „{$o['name']}“. Bitte zuerst das Angebot veröffentlichen, dann löschen.");
        if (!$r) { unset($list[$i]['unterangebot']); continue; }
        $list[$i]['fallback'] = unterangebot_regel($o) || !isset($old[$o['id']]) ? 'hidden' : ($old[$o['id']]['fallback'] ?? 'standard');
        $b = $r['basis'];
        if ($b === $o['id']) throw new InvalidArgumentException("„{$o['name']}“ kann nicht sein eigenes Basisangebot sein.");
        if ($b !== OFFER_STD && !isset($nach[$b])) throw new InvalidArgumentException(isset($old[$b]) ? "„{$old[$b]['name']}“ ist das Basisangebot von „{$o['name']}“ und kann nicht gelöscht werden. Bitte dort zuerst ein anderes Basisangebot wählen."
            : "Das Basisangebot von „{$o['name']}“ gibt es nicht.");
        if ($b !== OFFER_STD && unterangebot_regel($nach[$b], eingestellt: true)) throw new InvalidArgumentException("„{$nach[$b]['name']}“ ist selbst ein Unterangebot – Basis von „{$o['name']}“ kann nur ein Angebot mit eigenen Preisen sein.");
        if (unterangebot_regel($old[$o['id']] ?? null, eingestellt: true)) continue;
        $modell = $modell ?? (store_read('entwurf') ?? store_read('angebot') ?? []);
        $n = count(array_filter($modell['items'] ?? [], fn($it) => ($it['variants'][$o['id']]['status'] ?? 'hidden') !== 'hidden'));
        if ($n) throw new InvalidArgumentException("„{$o['name']}“ hat eigene Artikel ($n). Ein Unterangebot rechnet alles aus seinem Basisangebot – bitte ein neues Angebot anlegen oder hier zuerst die Artikel entfernen.");
    }
    return $list;
}

/* Kurzer Text einer Regel: „wie „Bela“ +0,20 €/kg“, ohne Regel „eigene Preise“ ($namen: ID → Name) */
function unterangebot_text(?array $r, array $namen): string
{
    if (!$r) return 'eigene Preise';
    $b = $r['basis'] === OFFER_STD ? 'Wochenangebot' : ($namen[$r['basis']] ?? $r['basis']);
    return "wie „{$b}“ +" . number_format((float)$r['aufschlag'], 2, ',', '.') . ' €/kg';
}

/* Noch nicht veröffentlichte Regeln – Zeilen der Änderungsliste (angebot_aenderungen, Modul Versand) unter „Angebotspreise“ */
function unterangebot_aenderungen(): array
{
    $offers = offers_load()['offers'];
    $namen = array_column($offers, 'name', 'id');
    $z = [];
    foreach ($offers as $o) {
        $alt = unterangebot_regel($o); $neu = unterangebot_regel($o, eingestellt: true);
        if ($alt == $neu) continue;
        $z[] = ['art' => 'angebotspreis', 'angebot' => (string)$o['id'], 'code' => '', 'name' => 'Unterangebot', 'von' => unterangebot_text($alt, $namen),
                'nach' => unterangebot_text($neu, $namen), 'zusatz' => ''];
    }
    return $z;
}

/* Beim Veröffentlichen (angebot_veroeffentlichen, unter der Sperre „entwurf“, vor Design-Schnappschuss und Vorwoche): die
   eingestellten Regeln gelten ab jetzt, Unterangebote haben dann eine eigene Artikelliste (ohne Einträge). Gibt die Zeilen
   fürs Protokoll zurück („Name: wie „Basis“ +0,20 €/kg“). */
function unterangebote_veroeffentlichen(): array
{
    return with_lock('angebote', function () {
        $z = unterangebot_aenderungen();
        if (!$z) return [];
        $cur = offers_load();
        foreach ($cur['offers'] as $i => $o) {
            unset($cur['offers'][$i]['unterangebotVeroeffentlicht']);
            if ($r = unterangebot_regel($o, eingestellt: true)) $cur['offers'][$i] = ['unterangebotVeroeffentlicht' => $r, 'fallback' => 'hidden'] + $cur['offers'][$i];
        }
        store_write('angebote', $cur);   // ohne neue rev: offers_save übernimmt die Felder unter der Sperre aus dem gespeicherten Stand
        $namen = array_column($cur['offers'], 'name', 'id');
        return array_map(fn($x) => ($namen[$x['angebot']] ?? $x['angebot']) . ': ' . $x['nach'], $z);
    });
}

/* Beim Veröffentlichen, nach unterangebote_veroeffentlichen: Einträge der Unterangebote aus dem Modell nehmen – sie gälten
   sonst nach einem Rückfall auf eine ältere Fassung oder, ohne Zeile im Modul Versand, sobald die Regel aufgehoben wird */
function unterangebote_bereinigen(array $model): array
{
    $weg = [];
    foreach (offers_load()['offers'] as $o) if (unterangebot_regel($o)) $weg[(string)$o['id']] = true;
    if (!$weg) return $model;
    $ohne = function (array $x, string $f) use ($weg): array {
        if (!is_array($x[$f] ?? null)) return $x;
        $x[$f] = array_diff_key($x[$f], $weg);
        if (!$x[$f]) unset($x[$f]);
        return $x;
    };
    foreach ($model['items'] as $i => $it) {
        foreach (['variants', 'namen', 'gruppen', 'stellen'] as $f) $it = $ohne($it, $f);
        if (is_array($it['sale'] ?? null)) $it['sale'] = $ohne($it['sale'], 'offers');
        $model['items'][$i] = $it;
    }
    $model['meta'] = $ohne($model['meta'], 'werbung');
    return $model;
}
