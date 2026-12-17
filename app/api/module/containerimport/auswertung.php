<?php
declare(strict_types=1);
/* Container-Import · Auswertung je Lieferant, Schlachthof und Farmer und die Partie eines Containers im Bestand (Auftrag des
   Inhabers 16.12.2026: sehen, von welchem Lieferanten, Schlachthof und Farmer die Ware kommt und wie sie bei der EUDR-Prüfung
   abschneidet – Grundlage, Lieferanten nach ihrem Risiko zu steuern; dazu der Container über die Partienummer im Bestand).
   Nur lesen, nichts wird gespeichert. Gerechnet wird aus denselben Sichten wie der Stand der Seite (eudr_sendung_sicht,
   eudr_sendung_betriebe): abgeschlossene Container zählen mit dem Schnappschuss ihres Abschlusses – Risikoprofil, Farmer mit
   ihrer Bewertung von damals, Name des Schlachthofs (GR-106) –, offene mit dem aktuellen Stand.
   Bestand: nur über die Schnittstelle des Eigentümers bestand_partien() (lib/bestand.php, GR-101), nie Einkaufspreise; das
   Recht „Bestand ansehen“ prüft die Aktion (aktionen/containerimport_auswertung.php).
   Nicht verwechseln mit der Bildauswertung der Karte (app/module/containerimport/eudr-auswertung.js). */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Kurzname je Thema der Bewertung eines Farmers (eudr_betrieb_bewertung) – die häufigsten Punkte in der Sicht je Farmer */
const CI_AUSW_THEMEN = ['geo' => 'Geolokalisierung', 'entwaldung' => 'Entwaldung laut Bericht', 'gegenpruefung' => 'Eigene Gegenprüfung der Entwaldung',
    'gebiete' => 'Schutzgebiete und indigene Gebiete', 'legalitaet' => 'Legalität', 'landrechte' => 'Landrechte (LandMark)'];
const CI_AUSW_PUNKTE = 3;   // häufigste offene oder kritische Punkte je Zeile

/* Tag eines Containers für Zeitraum und Filter: Schlachtung (von), sonst der Tag, an dem er angelegt wurde */
function ci_ausw_tag(array $s): string { return $s['schlachtVon'] !== '' ? $s['schlachtVon'] : ortstag((string)($s['erstellt']['t'] ?? '')); }

/* Auswertung der Container, deren Tag im Zeitraum liegt ($von, $bis: JJJJ-MM-TT, '' = offen); archivierte nur mit $archiv.
   Liefert die Zahl der Container und Zeilen je Lieferant, je Schlachthof ('' = ohne Schlachthof) und je Farmer – die
   riskantesten zuerst (ci_ausw_ordnen). Ein Farmer zählt mit der ganzen Menge seiner Container (nicht aufgeteilt). */
function ci_auswertung(string $von, string $bis, bool $archiv): array
{
    $betriebe = array_map('eudr_betrieb_sicht', eudr_betriebe()['liste']);
    $stelle = array_flip(array_column($betriebe, 'id'));
    $hofNamen = array_column(ci_schlachthoefe()['liste'], 'name', 'id');
    $zeilen = ['lieferanten' => [], 'schlachthoefe' => [], 'farmer' => []];
    $n = 0;
    foreach (eudr_sendungen()['liste'] as $s) {
        $tag = ci_ausw_tag($s);
        if (!$s['aktiv'] && !$archiv) continue;
        if (($von !== '' || $bis !== '') && ($tag === '' || ($von !== '' && $tag < $von) || ($bis !== '' && $tag > $bis))) continue;
        $n++;
        $sicht = eudr_sendung_sicht($s, $betriebe, $hofNamen, $stelle);   // abgeschlossen: Profil und Schlachthof von damals
        $farmer = [];   // [Farmer von heute für Name und Klick, Farmer in diesem Container – abgeschlossen: Schnappschuss]
        foreach (eudr_sendung_betriebe($s, $betriebe, $stelle) as $b) $farmer[] = [isset($stelle[$b['id']]) ? $betriebe[$stelle[$b['id']]] : $b, $b];
        $befund = fn(array $b): bool => in_array('kritisch', $b['bewertung'] ?? [], true);   // Ampel rot (eudr_betrieb_sicht)
        $c = ['tag' => $tag, 'kg' => $s['mengeKg'], 'ergebnis' => $s['abschluss']['ergebnis'] ?? 'pruefung',
              'befund' => array_map(fn($f) => ci_ausw_farmer($f[0]), array_filter($farmer, fn($f) => $befund($f[1])))];
        $punkte = array_map(fn($k) => [$k['id'], $k['titel'], $k['stand']], $sicht['profil']['kriterien']);
        ci_ausw_dazu($zeilen['lieferanten'], ci_lieferant_schluessel($s), ['name' => $s['lieferant'],
            'unter' => $s['lieferantNr'] !== '' ? 'Nr. ' . $s['lieferantNr'] : 'nicht mit den Stammdaten verknüpft'], $c, $punkte);
        ci_ausw_dazu($zeilen['schlachthoefe'], $s['schlachthof'], ['id' => $s['schlachthof'], 'name' => $s['schlachthof'] !== '' ? $sicht['schlachthofName'] : '',
            'unter' => $s['schlachthof'] !== '' ? $s['lieferant'] : ''], $c, $punkte);
        foreach ($farmer as [$heute, $b]) {
            ci_ausw_dazu($zeilen['farmer'], $b['id'], ci_ausw_farmer($heute) + ['unter' => implode(' · ', array_filter([$heute['farmerNr'] ?? '', EUDR_LAENDER[$heute['land']]['name'] ?? $heute['land']]))],
                ['befund' => $befund($b) ? [ci_ausw_farmer($heute)] : []] + $c,
                array_map(fn($t, $stufe) => [$t, CI_AUSW_THEMEN[$t] ?? $t, $stufe], array_keys($b['bewertung'] ?? []), array_values($b['bewertung'] ?? [])));
        }
    }
    return ['container' => $n] + array_map('ci_ausw_ordnen', $zeilen);
}
/* Farmer für Zeilen und Befunde: Kennung (öffnet ihn), Name, eigene Nummer */
function ci_ausw_farmer(array $b): array { return ['id' => $b['id'], 'name' => $b['name'], 'nr' => $b['farmerNr'] ?? '']; }

/* Einen Container in die Zeile $schluessel zählen. $kopf (Name …) gilt vom zuletzt gezählten Container – die Liste wächst am
   Ende, das ist also der jüngste. $punkte: [Kennung, Titel, Stand] – gezählt werden nur offene und kritische. */
function ci_ausw_dazu(array &$zeilen, string $schluessel, array $kopf, array $c, array $punkte): void
{
    $z = $kopf + ($zeilen[$schluessel] ?? ['container' => 0, 'kg' => 0.0, 'ohneMenge' => 0, 'von' => '', 'bis' => '',
        'ergebnis' => ['vernachlaessigbar' => 0, 'nicht_vernachlaessigbar' => 0, 'pruefung' => 0], 'punkte' => [], 'befund' => []]);
    $z['container']++;
    if ($c['kg'] === null) $z['ohneMenge']++; else $z['kg'] += $c['kg'];
    if ($c['tag'] !== '') { $z['von'] = $z['von'] === '' ? $c['tag'] : min($z['von'], $c['tag']); $z['bis'] = max($z['bis'], $c['tag']); }
    $z['ergebnis'][$c['ergebnis']]++;
    foreach ($punkte as [$id, $titel, $stand]) {
        if ($stand !== 'kritisch' && $stand !== 'offen') continue;
        $z['punkte'][$id] ??= ['id' => $id, 'titel' => $titel, 'kritisch' => 0, 'offen' => 0];
        $z['punkte'][$id][$stand]++;
    }
    foreach ($c['befund'] as $f) $z['befund'][$f['id']] = $f;
    $zeilen[$schluessel] = $z;
}

/* Zeilen für die Antwort: Ampel (rot: eine Bewertung „nicht vernachlässigbar“, ein Farmer mit Befund oder ein kritischer
   Punkt; gelb: offene Punkte oder Container in Prüfung; sonst grün), die häufigsten Punkte, sortiert nach Risiko – nicht
   vernachlässigbar, Farmer mit Befund, kritische Punkte, dann die meisten Container und der Name. */
function ci_ausw_ordnen(array $zeilen): array
{
    $aus = [];
    foreach ($zeilen as $z) {
        $p = array_values($z['punkte']);
        $kritisch = array_sum(array_column($p, 'kritisch'));
        usort($p, fn($a, $b) => ($b['kritisch'] + $b['offen']) <=> ($a['kritisch'] + $a['offen']) ?: $b['kritisch'] <=> $a['kritisch'] ?: strcmp($a['titel'], $b['titel']));
        $e = $z['ergebnis'];
        $ampel = $e['nicht_vernachlaessigbar'] || $z['befund'] || $kritisch ? 'rot' : ($p || $e['pruefung'] ? 'gelb' : 'gruen');
        $aus[] = ['ampel' => $ampel, 'kg' => round($z['kg'], 3), 'punkte' => array_slice($p, 0, CI_AUSW_PUNKTE), 'befund' => array_values($z['befund']), '_kritisch' => $kritisch] + $z;
    }
    usort($aus, fn($a, $b) => [$b['ergebnis']['nicht_vernachlaessigbar'], count($b['befund']), $b['_kritisch'], $b['container'], mb_strtolower($a['name'])]
        <=> [$a['ergebnis']['nicht_vernachlaessigbar'], count($a['befund']), $a['_kritisch'], $a['container'], mb_strtolower($b['name'])]);
    return array_map(fn($z) => array_diff_key($z, ['_kritisch' => 1]), $aus);
}

/* Partie eines Containers im Bestand: alle Zeilen der Bestandsliste mit derselben Partienummer, verglichen wie alle Nummern
   des Moduls (ci_nummer_norm: ohne Rücksicht auf Groß- und Kleinschreibung, Leerzeichen, Punkte und Striche; führende Nullen
   zählen). Die Bestandsliste ist der verfügbare Stand aus WinAB: eine verkaufte Partie steht nicht mehr darin, Lagerorte
   kennt sie nicht. */
function ci_bestand_partie(string $partie): array
{
    $k = ci_nummer_norm($partie);
    ['stand' => $stand, 'partien' => $partien] = bestand_partien();
    return ['partie' => $partie, 'stand' => $stand, 'treffer' => $k === '' ? [] : array_values(array_filter($partien, fn($p) => ci_nummer_norm($p['lot']) === $k))];
}
