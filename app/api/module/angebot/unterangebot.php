<?php
declare(strict_types=1);
/* STAFL-Plattform · Angebot · Unterangebote (Auftrag des Inhabers 09.12.2026): ein Kundenangebot, das dieselben Artikel wie
   ein anderes Angebot (das Basisangebot) zeigt – jeder Preis um einen festen Aufschlag in €/kg höher. Gepflegt wird nur das
   Basisangebot; das Unterangebot hat keine eigenen Artikel, Preise oder Texte.

   Eintrag im Dokument „angebote“ (nur erweitert, GR-006): {id, name, fallback: 'hidden', basis: <Angebots-ID>, aufschlag: <€/kg>,
   gruppen?}. Basis ist das Wochenangebot (std) oder ein Kundenangebot, das selbst kein Unterangebot und kein Sonderangebot ist.
   Gesetzt unter Stammdaten → Angebote (offers_save, unterangebote_uebernehmen); wirkt wie die übrigen Angaben dort sofort.

   Aufgelöst nur auf dem Server in offer_resolve (lib/angebote.php → unterangebot_resolve): das Basisangebot so, wie seine
   Kunden es sehen (Artikel, Bezeichnungen, Gruppen, Reihenfolge, Werbung, Design, Empfehlungen), dann jeder Preis mit Wert
   plus Aufschlag – Grundpreis, Zusatzpreise, Sonderposten und ihr „statt“-Preis; „auf Anfrage“ und „ohne Preis“ bleiben.
   Kunden sehen nur das Ergebnis unter Name und ID des Unterangebots, nie Basis oder Aufschlag (GR-002). Bestellwünsche,
   PDF, E-Mails, Sonderposten, Vorwoche und frühere Wochen gehen alle durch offer_resolve und rechnen deshalb gleich.

   Rückfall auf eine ältere Fassung: sie kennt basis/aufschlag nicht und sieht ein Angebot mit eigener Artikelliste ohne
   eigene Einträge – das Unterangebot ist dort leer, nie mit den niedrigeren Preisen der Basis. offers_save der älteren
   Fassung behält die Felder; mit dieser Fassung gilt das Unterangebot wieder. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const UNTER_AUFSCHLAG_MAX = 100;   // €/kg – mehr ist ein Tippfehler

function unterangebot_ist($def): bool { return is_array($def) && is_string($def['basis'] ?? null) && $def['basis'] !== ''; }

/* Definition des Basisangebots oder null (fehlt, ist selbst Unter- oder Sonderangebot). Die Wochenablage gibt die damalige
   Definition mit (basisDef, module/angebot/wochen.php), sonst gilt die heutige. */
function unterangebot_basis(array $def): ?array
{
    if (!unterangebot_ist($def)) return null;
    $b = is_array($def['basisDef'] ?? null) ? $def['basisDef'] : offer_def((string)$def['basis']);
    return $b && !unterangebot_ist($b) && !sonder_ist($b) ? $b : null;
}

/* Unterangebot auflösen: Basisangebot wie für seine Kunden, jeder Preis mit Wert plus Aufschlag. Ohne gültige Basis gilt das
   Angebot wie in älteren Fassungen (eigene Artikelliste ohne Einträge = leer). */
function unterangebot_resolve(array $m, array $def, bool $ausverkauftAusblenden): array
{
    $basis = unterangebot_basis($def);
    $eigen = array_diff_key($def, ['basis' => 1, 'aufschlag' => 1, 'basisDef' => 1]);
    if (!$basis) return offer_resolve($m, ['fallback' => 'hidden'] + $eigen, $ausverkauftAusblenden);
    $a = (float)($def['aufschlag'] ?? 0);
    $plus = function (array $p) use ($a): array {
        if (($p['status'] ?? '') === 'value') $p['value'] = round((float)$p['value'] + $a, 4);
        return $p;
    };
    $r = offer_resolve($m, $basis, $ausverkauftAusblenden);
    foreach ($r['items'] as $i => $it) {
        $r['items'][$i]['price'] = $plus($it['price']);
        $r['items'][$i]['altPrices'] = array_map($plus, $it['altPrices'] ?? []);
        if (isset($it['regular'])) $r['items'][$i]['regular'] = round((float)$it['regular'] + $a, 4);
    }
    $r['meta']['offerId'] = $def['id'];
    $r['meta']['offerName'] = $def['name'];
    return $r;
}

/* Aufschlag aus der Eingabe (offers_save): Zahl 0 … UNTER_AUFSCHLAG_MAX €/kg */
function unterangebot_aufschlag($x, string $name): float
{
    if (!is_int($x) && !is_float($x)) throw new InvalidArgumentException("Bitte den Aufschlag für „{$name}“ angeben (€/kg).");
    if ($x < 0 || $x > UNTER_AUFSCHLAG_MAX) throw new InvalidArgumentException("Der Aufschlag für „{$name}“ muss zwischen 0 und " . UNTER_AUFSCHLAG_MAX . ' €/kg liegen.');
    return round((float)$x, 4);
}

/* offers_save, unter der Sperre „angebote“: basis/aufschlag der neuen Liste übernehmen und prüfen. Eine Zeile ohne „basis“
   (ältere Fenster) behält die bisherige Einstellung, basis null hebt sie auf. Unterangebote haben immer eine eigene
   Artikelliste ohne Einträge (siehe oben: Rückfall). Die Basis muss in der neuen Liste stehen – so lässt sich ein
   Basisangebot nicht löschen, solange ein Unterangebot darauf zeigt. */
function unterangebote_uebernehmen(array $list, array $old): array
{
    foreach ($list as $i => $o) {
        if (!array_key_exists('basis', $o) && unterangebot_ist($old[$o['id']] ?? null)) $list[$i] += ['basis' => $old[$o['id']]['basis'], 'aufschlag' => (float)($old[$o['id']]['aufschlag'] ?? 0)];
        if (!unterangebot_ist($list[$i])) { unset($list[$i]['basis'], $list[$i]['aufschlag']); continue; }
        $list[$i]['fallback'] = 'hidden';
    }
    $nach = array_column($list, null, 'id');
    foreach ($list as $o) {
        if (!unterangebot_ist($o)) continue;
        $b = $o['basis'];
        if ($b === $o['id']) throw new InvalidArgumentException("„{$o['name']}“ kann nicht sein eigenes Basisangebot sein.");
        if ($b === OFFER_STD) continue;
        if (!isset($nach[$b])) throw new InvalidArgumentException(isset($old[$b]) ? "„{$old[$b]['name']}“ ist das Basisangebot von „{$o['name']}“ und kann nicht gelöscht werden. Bitte dort zuerst ein anderes Basisangebot wählen."
            : "Das Basisangebot von „{$o['name']}“ gibt es nicht.");
        if (unterangebot_ist($nach[$b])) throw new InvalidArgumentException("„{$nach[$b]['name']}“ ist selbst ein Unterangebot – Basis kann nur ein Angebot mit eigenen Preisen sein ({$o['name']}).");
    }
    return $list;
}

/* Kurzer Text für das Protokoll: „eigene Preise“ bzw. „wie „Wochenangebot 1“ + 0,20 €/kg“ ($namen: ID → Name) */
function unterangebot_text(array $o, array $namen): string
{
    if (!unterangebot_ist($o)) return 'eigene Preise';
    $b = $o['basis'] === OFFER_STD ? 'Wochenangebot' : ($namen[$o['basis']] ?? $o['basis']);
    return "wie „{$b}“ + " . number_format((float)($o['aufschlag'] ?? 0), 2, ',', '.') . ' €/kg';
}
