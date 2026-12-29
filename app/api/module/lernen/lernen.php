<?php
declare(strict_types=1);
/* STAFL-Plattform · Modul Lernen (Auftrag des Inhabers 29.12.2026): geführte Übungen an den echten Seiten der Anwendungen mit
   erfundenen Daten (Oberfläche lernen.intern auf dem Host des Dashboards, Aktionen in app/api/aktionen/lernen.php).

   Der Server kennt von einer Übung nur den Eintrag im Verzeichnis (app/module/lernen/verzeichnis.json, erzeugt aus
   tests/lernen/uebungen/). Schritte und aufgezeichnete Antworten lädt der Browser als Datei; sie enthalten nur erfundene Daten.

   Eigenes Dokument:
     lernen-stand  {rev, stand: {<Mitarbeiter-ID>: {<Übung>: {t, fassung}}}} – nur der letzte Abschluss je Übung. Versuche,
                   Fehler und Dauer werden bewusst nicht gespeichert.
   fassung: Steigt die Fassung einer Übung, hat sich der Ablauf im Modul geändert. Ein älterer Abschluss zählt dann nicht mehr.

   Rechte (GR-103): lernen.ueben – eigene Übungen und eigener Stand; lernen.fortschritt – Stand aller Mitarbeiter. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Liefert alle Übungen: Kennung => {modul, titel, ziel, minuten, rechte, nurAdmin, handy, pc, fassung} */
function ln_verzeichnis(): array
{
    static $liste = null;
    if ($liste === null) {
        $d = json_decode((string)file_get_contents(dirname(__DIR__, 3) . '/module/lernen/verzeichnis.json'), true);
        $liste = is_array($d) ? $d : [];
    }
    return $liste;
}

/* Liefert Name und Symbol der Anwendungen, zu denen es Übungen gibt, in der Reihenfolge der Seitenleiste */
function ln_module(array $uebungen): array
{
    $m = array_intersect_key(MODULE, array_flip(array_column($uebungen, 'modul')));
    uasort($m, fn($a, $b) => ($a['reihenfolge'] ?? 0) <=> ($b['reihenfolge'] ?? 0));   // Dashboard ohne Reihenfolge: zuerst
    return array_map(fn($x) => ['name' => $x['name'], 'icon' => $x['icon'] ?? 'start'], $m);
}

/* Liefert die Übungen zu Anwendungen und Rechten, die der Mitarbeiter hat. $rollen: rights_roles(), wenn viele geprüft werden */
function ln_uebungen_fuer(array $u, ?array $rollen = null): array
{
    $perms = user_perms($u, $rollen);
    if (!in_array('lernen.ueben', $perms, true)) return [];
    return array_filter(ln_verzeichnis(), fn($x) => (!$x['nurAdmin'] || ($u['role'] ?? '') === 'admin')
        && modul_zugang_frei($u, $x['modul'], $perms) && !array_diff($x['rechte'], $perms));
}

function ln_stand(): array
{
    $d = store_read('lernen-stand');
    $d = is_array($d) ? $d : [];
    return ['rev' => (int)($d['rev'] ?? 0), 'stand' => is_array($d['stand'] ?? null) ? $d['stand'] : []] + $d;
}

/* Liefert je Übung, wann sie geschafft wurde und ob das noch der heutige Ablauf ist (null = noch nicht geschafft) */
function ln_abschluesse(array $uebungen, array $stand): array
{
    $out = [];
    foreach ($uebungen as $id => $x) {
        $s = $stand[$id] ?? null;
        $out[$id] = is_array($s) ? ['t' => (string)($s['t'] ?? ''), 'aktuell' => (int)($s['fassung'] ?? 0) >= $x['fassung']] : null;
    }
    return $out;
}

/* Vermerkt eine geschaffte Übung am eigenen Stand */
function ln_geschafft(array $me, string $id): array
{
    $u = ln_uebungen_fuer($me)[$id] ?? null;
    if ($u === null) fail('Diese Übung gibt es nicht. Bitte die Seite neu laden.', 404);
    return with_lock('lernen-stand', function () use ($me, $id, $u) {
        $d = ln_stand();
        $d['stand'] = array_intersect_key($d['stand'], array_flip(array_column(users_load(), 'id')));   // gelöschte Mitarbeiter
        $d['stand'][$me['id']][$id] = ['t' => now(), 'fassung' => $u['fassung']];
        $d['rev']++;
        store_write('lernen-stand', $d);
        return ['t' => $d['stand'][$me['id']][$id]['t'], 'aktuell' => true];
    });
}

/* Liefert den Fortschritt aller Mitarbeiter mit Anmeldung, auch derer, die noch nichts geübt haben */
function ln_fortschritt(): array
{
    $stand = ln_stand()['stand']; $rollen = rights_roles(); $out = [];
    foreach (users_load() as $u) {
        if (empty($u['active']) || !nutzer_hat_zugang($u) || !($x = ln_uebungen_fuer($u, $rollen))) continue;
        $out[] = ['id' => (string)$u['id'], 'name' => (string)$u['name'], 'uebungen' => ln_abschluesse($x, (array)($stand[$u['id']] ?? []))];
    }
    return $out;
}
