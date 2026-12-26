<?php
declare(strict_types=1);
/* Antworten, Eingaben, Datenprüfung */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

/* ---------------- Hilfsfunktionen ---------------- */

/* Testumgebung (test.<Domain>): nur Testdaten; E-Mails gehen in das Testpostfach statt an echte Empfänger */
function testumgebung(): bool { return getenv('WA_TESTUMGEBUNG') === '1'; }
/* Antwort des Dienstes „postausgang“ (api/postausgang.php, WA_CLI): fail()/respond() beenden dort nie den Prozess, sondern
   brechen nur den laufenden Auftrag ab (z. B. „Versand läuft bereits“) – der Dienst arbeitet die übrigen weiter ab. */
final class WaAntwort extends RuntimeException
{
    public array $daten;
    public int $status;
    public function __construct(array $daten, int $status)
    {
        parent::__construct((string)($daten['error'] ?? 'Antwort ' . $status), $status);
        $this->daten = $daten; $this->status = $status;
    }
}
function respond(array $data, int $status = 200): void
{
    if (defined('WA_CLI')) throw new WaAntwort($data, $status);
    store_commit(); // Intentional API errors may persist login-attempt counters.
    http_response_code($status);
    $GLOBALS['ANTWORT'] = [$status, (string)($data['code'] ?? '')];   // Abwehrzentrale (abwehr_nachher)
    $json = json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if (empty($GLOBALS['DANACH'])) { echo $json; exit; }
    // Unter Apache endet die Antwort sonst erst mit dem Skript: Länge nennen, Verbindung danach schließen, alles hinausschicken
    if (session_status() === PHP_SESSION_ACTIVE && !empty($_SESSION)) session_write_close();   // eine leere räumt sitzung.php weg
    if (function_exists('apache_setenv')) apache_setenv('no-gzip', '1');
    ignore_user_abort(true);
    header('Content-Length: ' . strlen($json)); header('Connection: close');
    echo $json;
    while (ob_get_level()) ob_end_flush();
    flush();
    exit;
}
/* Arbeit, auf die der Besucher nicht warten soll: läuft, wenn respond() die Antwort vollständig gesendet hat */
function danach(callable $fn): void { $GLOBALS['DANACH'] = true; register_shutdown_function($fn); }
function fail(string $msg, int $status = 400): void { respond(['ok' => false, 'error' => $msg], $status); }

function body(): array
{
    $raw = file_get_contents('php://input', false, null, 0, 6 * 1024 * 1024 + 1);
    if ($raw === false || strlen($raw) > 6 * 1024 * 1024) fail('Anfrage ist zu groß.', 413);
    $data = json_decode($raw ?: '{}', true);
    if (!is_array($data)) fail('Ungültige Anfrage.');
    return $data;
}
function now(): string { return gmdate('Y-m-d\TH:i:s\Z'); }
/* Kalendertag in Ortszeit zu einem Zeitstempel aus now() (UTC). Nie substr($t, 0, 10): das ist der UTC-Tag – kurz nach
   Mitternacht deutscher Zeit also noch der Vortag. Leer oder unlesbar → '' */
function ortstag(string $t): string { $s = $t === '' ? false : strtotime($t); return $s === false ? '' : date('Y-m-d', $s); }
/* Monat (UTC, „JJJJ-MM“) relativ zum aktuellen bzw. zu $t – unabhängig von der eingestellten Zeitzone (Monatsdateien des
   Protokolls sind nach UTC benannt; strtotime('first day of …') rechnet dagegen in Ortszeit) */
function utc_monat(int $versatz = 0, ?int $t = null): string { $t ??= time(); return gmdate('Y-m', gmmktime(0, 0, 0, (int)gmdate('n', $t) + $versatz, 1, (int)gmdate('Y', $t))); }

/* ---------------- Textsuche ---------------- */

/* Suchregel der Plattform – dieselbe wie im Browser (app/assets/suche.js, dort beschrieben): Groß-/Kleinschreibung und Akzente
   zählen nicht, Umlaute und ß auch ausgeschrieben (ae/oe/ue/ss), jedes Wort der Eingabe muss in einem der Felder vorkommen,
   reine Ziffernfolgen ab vier Stellen finden auch gegliedert geschriebene Nummern (nie über Feldgrenzen). */
function such_norm(string $t): string
{
    static $ZEICHEN = ['ä' => 'a', 'ö' => 'o', 'ü' => 'u', 'ß' => 'ss', 'œ' => 'oe', 'æ' => 'ae', 'ø' => 'o', 'é' => 'e', 'è' => 'e', 'ê' => 'e', 'ë' => 'e',
        'á' => 'a', 'à' => 'a', 'â' => 'a', 'ã' => 'a', 'å' => 'a', 'ó' => 'o', 'ò' => 'o', 'ô' => 'o', 'õ' => 'o', 'í' => 'i', 'ì' => 'i', 'î' => 'i', 'ï' => 'i',
        'ú' => 'u', 'ù' => 'u', 'û' => 'u', 'ç' => 'c', 'ñ' => 'n', 'ý' => 'y', 'š' => 's', 'ž' => 'z', 'č' => 'c', 'ł' => 'l'];
    return str_replace(['ae', 'oe', 'ue', 'ss'], ['a', 'o', 'u', 's'], strtr(mb_strtolower($t), $ZEICHEN));
}
/* true, wenn jedes Wort der Eingabe in den Feldern vorkommt (leere Eingabe passt immer) */
function such_passt(string $eingabe, array $felder): bool
{
    $w = preg_split('/\s+/u', such_norm($eingabe), -1, PREG_SPLIT_NO_EMPTY) ?: [];
    if (!$w) return true;
    $h = such_norm(implode(' │ ', array_filter(array_map('strval', $felder), fn($f) => $f !== '')));
    $k = null;
    foreach ($w as $t) {
        if (str_contains($h, $t)) continue;
        $z = str_replace(['.', '/', '(', ')', '-'], '', $t);
        if (!preg_match('/^\d{4,}$/', $z)) return false;
        $k ??= preg_replace('#(\d)[\s./()\-]+(?=\d)#u', '$1', $h) ?? $h;
        if (!str_contains($k, $z)) return false;
    }
    return true;
}

/* ---------------- Datenprüfung ---------------- */

/* Eingabe einer Zahl lesbar für is_numeric: deutscher Text „1.234,5“ → „1234.5“, „0,5“ → „0.5“; Punkte gelten nur in
   Dreiergruppen nach einer Ziffer 1–9 als Tausendertrenner („0.500“ bleibt 0,5). Leer → null, keine Zeichenkette → unverändert.
   Gemeinsame Lesehilfe (Container-Import, Kalkulation, CRM). */
function zahl_text_de($v)
{
    if (!is_string($v)) return $v;
    if ($v === '') return null;
    $v = str_replace([' ', "\u{a0}"], '', trim($v));
    if (preg_match('/^[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/', $v)) $v = str_replace('.', '', $v);
    return str_replace(',', '.', $v);
}
function s($v, int $max, bool $allowEmpty = true): ?string
{
    if ($v === null) return null;
    if (!is_string($v) && !is_int($v) && !is_float($v)) return null;
    $v = trim(preg_replace('/\s+/u', ' ', (string)$v) ?? '');
    if (!$allowEmpty && $v === '') return null;
    return mb_substr($v, 0, $max);
}
function clean_price($p, string $where): array
{
    if (!is_array($p)) throw new InvalidArgumentException("Preisangabe fehlt ($where).");
    $st = $p['status'] ?? '';
    if (!in_array($st, PRICE_STATUS, true)) throw new InvalidArgumentException("Ungültiger Preisstatus ($where).");
    $out = ['status' => $st];
    if ($st === 'value') {
        $v = $p['value'] ?? null;
        if (!is_int($v) && !is_float($v)) throw new InvalidArgumentException("Preis fehlt ($where).");
        $v = (float)$v;
        if ($v < 0 || $v >= 100000) throw new InvalidArgumentException("Preis außerhalb des gültigen Bereichs ($where).");
        $out['value'] = round($v, 4);
    }
    $raw = s($p['raw'] ?? null, 60);
    if ($raw !== null && $raw !== '') $out['raw'] = $raw;
    $label = s($p['label'] ?? null, 40);
    if ($label !== null && $label !== '') $out['label'] = $label;
    return $out;
}
