<?php
declare(strict_types=1);
/* CRM · Einzelangebot beim Kunden (Auftrag des Inhabers 01.11.2026): im Kunden-Pop-up Einzelangebote des Kunden ansehen, anlegen,
   bearbeiten, im Portal freigeben, als PDF ansehen und per E-Mail senden – wie in der Angebotsübersicht des Eingabebereichs.
   Daten und Regeln gehören dem Angebot (Dokument „einzelangebote“, lib/einzelangebote.php); das CRM ruft nur dessen Funktionen
   auf (regeln/datenverantwortung.toml). Rechte wie im Eingabebereich: einzelangebote.sehen bzw. .bearbeiten, dazu crm.sehen
   (GR-103). Der Kunde kommt immer aus dem Schlüssel des Pop-ups (nie aus dem Browser); fremde Einzelangebote gibt es hier nicht.
   Interessenten und gezogene Kontakte der Akquise (Inhaber 03.12.2026) sind Empfänger ohne Kundenzugang: ihr Einzelangebot geht
   nur per E-Mail (Liste oder PDF), nie ins Portal – das Angebot speichert dazu ihren Schnappschuss (empfaenger) in seinem
   internen Dokument, das die Kundenseite nicht sieht. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* Recht prüfen: einzelangebote.<sehen|bearbeiten> und CRM ansehen */
function crm_einzel_recht(string $art, bool $write = false): array
{
    $me = require_perm($art === 'bearbeiten' ? 'einzelangebote.bearbeiten' : 'einzelangebote.sehen', $write);
    if (!may($me, 'crm.sehen')) fail('Dafür fehlt Ihnen die Berechtigung „CRM ansehen“.', 403);
    return $me;
}
/* Empfänger eines Angebots zum Schlüssel (Einzelangebot und Angebotslink): der Kunde der Verwaltung – oder, ohne Kundenzugang
   (ohneZugang), ein Interessent bzw. gezogener Kontakt der Akquise mit den Feldern des Schnappschusses (EINZEL_EMPFAENGER).
   $schreibt: wer anlegt, ändert oder sendet – bei einem Kontakt der Akquise nur, wer ihn gezogen hat, oder crm.master (akq_eigen),
   und nie für einen abgelegten Kontakt: „Kein Interesse heißt kein Angebot“ (Inhaber 03.12.2026; abgelegt – ansehen bleibt) */
function crm_angebot_fuer($key, ?array $schreibt = null): array
{
    $k = crm_key_param($key);
    $c = crm_stammkunden()[$k] ?? null;
    if ($c) return $c;
    $l = akq_in_arbeit($k);
    $abgelegt = ($l['stand'] ?? '') === 'kein';
    if ($schreibt && $l) {
        akq_eigen($l, $schreibt);
        if ($abgelegt) fail('Der Kontakt ist als „Kein Interesse“ abgelegt – kein Angebot. Bitte zuerst wieder aufnehmen.', 422);
    }
    // dazu seine Adresse für crm_empfaenger – im Schnappschuss des Angebots steht sie nicht
    return ['id' => $k, 'ohneZugang' => true, 'abgelegt' => $abgelegt] + array_intersect_key($l ?? crm_interessent($k) ?? [], EINZEL_EMPFAENGER + ['email' => 0]);   // crm_key_param: es gibt ihn
}
/* Wochen- bzw. Kundenangebot als PDF (ansehen und senden): Es nennt die Preise des Kunden, darum nur mit Zugang zum Angebot (Inhaber
   02.01.2027, GR-002). Empfänger ohne Kundenzugang bekommen das öffentliche Wochenangebot, das darf jeder senden */
function crm_angebot_pdf_recht(array $me, array $c): void
{
    if (empty($c['ohneZugang']) && !modul_zugang_frei($me, 'angebot')) fail('Das PDF nennt Kundenpreise – dafür fehlt Ihnen der Zugang zum Bereich „Angebot“.', 403);
}
/* Einzelangebot dieses Kunden (sonst 404 – auch wenn es einem anderen Kunden gehört) */
function crm_einzel_von(array $c, $id): array
{
    $e = is_string($id) && $id !== '' ? einzel_holen($id) : null;
    if ($e === null || ($e['kid'] ?? '') !== (string)$c['id']) fail('Einzelangebot nicht gefunden.', 404);
    return $e;
}
/* Artikel für die Suche: Nummer, Name, Fleischart, Wochenpreis, im Angebot, Bestand (nur mit bestand.sehen) – ohne Partien und EK */
function crm_einzel_artikel(array $me): array
{
    $a = einzel_artikel(may($me, 'bestand.sehen'), false);
    unset($a['ek']);
    $a['articles'] = array_map(fn($x) => array_intersect_key($x, array_flip(['code', 'name', 'category', 'vk', 'stdPrice', 'inOffer', 'kg', 'totalKg', 'mhd'])), $a['articles']);
    return $a;
}
