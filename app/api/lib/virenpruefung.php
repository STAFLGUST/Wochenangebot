<?php
declare(strict_types=1);
/* Virenprüfung (Plattformkern, GR-113): prüft jede hochgeladene Datei mit ClamAV, bevor die Dateiablage sie speichert
   (Aufruf: ablage_teil in lib/dateiablage.php – der einzige Weg, auf dem Dateien von Nutzern in die Ablage kommen).

   Der Scanner läuft als eigener Dienst „virenscanner“ in einem Netz ohne Internet (deploy/anmeldung/docker-compose.anmeldung.yml,
   Einstellungen: deploy/virenpruefung/clamd.conf). Er bekommt die Datei über das Netzwerk (INSTREAM) und sieht nie den Datenordner.
   Adresse: WA_VIRENPRUEFUNG („host:port“). Ohne diese Angabe gibt es keine Prüfung – so laufen Entwicklung und Tests ohne Scanner.

   Gespeichert wird nur, was vollständig geprüft und ohne Fund ist. Abgelehnt werden:
   - ein Fund: Vorfall im Sicherheitszentrum und E-Mail an die Empfänger der Sicherheitsereignisse,
   - eine Datei, die der Scanner nicht vollständig prüfen konnte (Grenzen in clamd.conf, z. B. tief verschachtelte Archive),
   - jede Datei, solange der Scanner nicht antwortet. Nur für diesen Fall kann ein Administrator die Pflicht abschalten
     (Sicherheit → Einstellungen, virenPflicht); jede ungeprüfte Datei steht dann im Protokoll.
   Mit Kennwort verschlüsselte Dateien kann kein Scanner lesen: sie gelten als ohne Fund. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php nutzbar

const VIREN_VERBINDEN = 3;            // Sekunden bis zur Verbindung
/* Sekunden ohne Antwort. Über MaxScanTime in clamd.conf (45 s), damit der Scanner zuerst aufgibt, und unter den 60 s, nach denen
   ein vorgeschalteter Dienst die Anfrage des Browsers üblicherweise abbricht */
const VIREN_ANTWORT = 52;
const VIREN_STUECK = 262144;          // Bytes je Stück an den Scanner
const VIREN_SIGNATUREN_TAGE = 4;      // älter: Warnung. ClamAV veröffentlicht täglich, an Feiertagen auch einmal nicht
const VIREN_UEBERWACHEN = 600;        // so oft schaut die Überwachung nach (Sekunden)
const VIREN_STOERUNG_AB = 1800;       // so lange muss eine Störung dauern, bis sie gemeldet wird (Neustart und Erststart zählen nicht)

/* Der Scanner antwortet nicht oder nicht verwertbar */
final class VirenAusfall extends RuntimeException {}

function viren_adresse(): string { return trim((string)(getenv('WA_VIRENPRUEFUNG') ?: '')); }
function viren_pflicht(): bool { return !empty(sec()['virenPflicht']); }

/* Einen Befehl an den Scanner schicken und seine Antwort liefern. $senden schreibt den Inhalt (INSTREAM). */
function viren_befehl(string $befehl, int $frist, ?callable $senden = null): string
{
    $s = @stream_socket_client('tcp://' . viren_adresse(), $nr, $text, VIREN_VERBINDEN);
    if ($s === false) throw new VirenAusfall('keine Verbindung');
    try {
        stream_set_timeout($s, $frist);
        // Bricht der Scanner die Annahme ab (Datei zu groß), scheitert das Schreiben – der Grund steht dann in seiner Antwort
        if (@fwrite($s, 'z' . $befehl . "\0") !== false && $senden) $senden($s);
        $antwort = (string)@stream_get_contents($s, 4096);
        if (!empty(stream_get_meta_data($s)['timed_out'])) throw new VirenAusfall('keine Antwort innerhalb von ' . $frist . ' Sekunden');
        if ($antwort === '') throw new VirenAusfall('Verbindung ohne Antwort beendet');
        return rtrim($antwort, "\0\r\n");
    } finally { fclose($s); }
}
/* Eine offene Datei prüfen: ['sauber', ''], ['fund', Name der Signatur] oder ['unvollstaendig', Grenze]. Sonst VirenAusfall. */
function viren_scannen($fh): array
{
    $antwort = viren_befehl('INSTREAM', VIREN_ANTWORT, function ($s) use ($fh) {
        while (($stueck = (string)fread($fh, VIREN_STUECK)) !== '') if (!viren_schreiben($s, pack('N', strlen($stueck)) . $stueck)) return;
        viren_schreiben($s, pack('N', 0));
    });
    if ($antwort === 'stream: OK') return ['sauber', ''];
    if (preg_match('/^stream: (.+) FOUND$/D', $antwort, $m))
        return str_starts_with($m[1], 'Heuristics.Limits.Exceeded') ? ['unvollstaendig', $m[1]] : ['fund', $m[1]];
    if (str_starts_with($antwort, 'INSTREAM size limit exceeded')) return ['unvollstaendig', 'StreamMaxLength'];
    throw new VirenAusfall('unerwartete Antwort: ' . abwehr_klartext($antwort, 120));
}
/* Alles schreiben (fwrite nimmt bei vollem Puffer nur einen Teil an); false, wenn die Gegenstelle nicht mehr annimmt */
function viren_schreiben($s, string $daten): bool
{
    for ($n = strlen($daten), $i = 0; $i < $n; $i += $w) {
        $w = @fwrite($s, $i === 0 ? $daten : substr($daten, $i));
        if (!$w) return false;
    }
    return true;
}

/* Hochgeladene Datei vor dem Ablegen prüfen; kehrt nur zurück, wenn sie gespeichert werden darf. $bereich: Ablagebereich des Moduls.
   Eine große Datei dauert bis zu einer Minute: Der Aufrufer hält dabei keine Sperre. */
function viren_pruefen(string $pfad, string $name, string $bereich): void
{
    if (viren_adresse() === '') return;
    if (session_status() === PHP_SESSION_ACTIVE) session_write_close();   // sonst wartet jede weitere Anfrage der Sitzung auf den Scanner
    $wo = '„' . mb_substr($name, 0, 80) . '“ (' . (MODULE[$bereich]['name'] ?? $bereich) . ')';
    try {
        $fh = @fopen($pfad, 'rb');
        if ($fh === false) throw new RuntimeException('Ablage nicht lesbar');
        try { [$ergebnis, $text] = viren_scannen($fh); } finally { fclose($fh); }
    } catch (VirenAusfall $e) {
        error_log('[wochenangebot] virenpruefung: ' . $e->getMessage());
        if (viren_pflicht()) throw new InvalidArgumentException('Die Virenprüfung antwortet gerade nicht, deshalb wurde die Datei nicht gespeichert. Bitte in ein paar Minuten erneut versuchen. Bleibt es dabei, bitte den Administrator informieren.');
        audit('virenpruefung', 'Datei ' . $wo . ' ungeprüft gespeichert: Die Virenprüfung antwortete nicht');
        return;
    }
    if ($ergebnis === 'sauber') return;
    if ($ergebnis === 'unvollstaendig') {
        audit('virenpruefung', 'Datei ' . $wo . ' abgelehnt: nicht vollständig prüfbar (' . $text . ')');
        throw new InvalidArgumentException('Die Datei ließ sich nicht vollständig auf Viren prüfen und wurde deshalb nicht gespeichert. Ein Archiv bitte entpacken und die Dateien einzeln hochladen.');
    }
    global $ME;
    $signatur = abwehr_klartext($text, 80);
    abwehr_melden('virus', $signatur . ' in ' . $wo);
    // Je Datei ein eigener Vorfall; derselbe Versuch noch einmal zählt nur weiter
    $vorfall = ['art' => 'virus:' . substr((string)hash_file('sha256', $pfad), 0, 12), 'stufe' => 0, 'titel' => 'Schadsoftware in einer hochgeladenen Datei',
        'text' => $signatur . ' in ' . $wo . ', hochgeladen von ' . (string)($ME['name'] ?? 'unbekannt') . '. Die Datei wurde nicht gespeichert. Bitte den Rechner prüfen, von dem sie kommt, und den Absender warnen.'];
    danach(fn() => abwehr_vorfall_eintragen($vorfall));   // erst nach der Antwort: die Ablehnung verwirft vorgemerkte E-Mails (store_rollback)
    throw new InvalidArgumentException('In dieser Datei wurde Schadsoftware gefunden (' . $signatur . '). Sie wurde nicht gespeichert. Bitte die Datei nicht öffnen und den Administrator informieren.');
}

/* Zustand für Anzeige und Überwachung: ['stufe' => ok|warn|bad|info, 'wert' => kurz, 'text' => Satz] */
function viren_stand(): array
{
    static $stand = null;   // je Anfrage einmal fragen: Konfigurationsprüfung und Einstellungen zeigen dasselbe
    return $stand ??= viren_stand_abfragen();
}
function viren_stand_abfragen(): array
{
    if (viren_adresse() === '') return ['stufe' => 'info', 'wert' => 'nicht eingerichtet', 'text' => 'hochgeladene Dateien werden nicht geprüft'];
    $folge = viren_pflicht() ? 'Dateien lassen sich solange nicht hochladen' : 'Dateien werden solange ungeprüft gespeichert';
    try {
        // „ClamAV 1.5.5/28210/Sun Dec 13 06:26:32 2026“; ohne geladene Signaturen fehlen Nummer und Datum
        $teile = explode('/', viren_befehl('VERSION', VIREN_VERBINDEN), 3);
    } catch (VirenAusfall $e) { return ['stufe' => 'bad', 'wert' => 'antwortet nicht', 'text' => $folge . ' (' . $e->getMessage() . ')']; }
    $t = strtotime(($teile[2] ?? '') . ' UTC');
    if (count($teile) < 3 || $t === false) return ['stufe' => 'bad', 'wert' => 'ohne Signaturen', 'text' => $folge];
    $alt = $t < time() - VIREN_SIGNATUREN_TAGE * 86400;
    return ['stufe' => $alt ? 'warn' : 'ok', 'wert' => $alt ? 'Signaturen veraltet' : 'aktiv',
            'text' => 'Signaturen vom ' . date('d.m.Y, H:i', $t) . ' Uhr (' . abwehr_klartext($teile[0], 40) . ')'];
}
/* Störung melden, bevor sie jemandem beim Hochladen auffällt – veraltete Signaturen fielen sonst nie auf. Angestoßen von der
   Statusabfrage angemeldeter Mitarbeiter. Dokument „virenpruefung“: {seit} während einer Störung, sonst leer. */
function viren_ueberwachen(): void
{
    if (viren_adresse() === '' || abwehr_buendeln('virenpruefung', VIREN_UEBERWACHEN) === 0) return;
    $s = viren_stand();
    $seit = (int)((store_read('virenpruefung') ?? [])['seit'] ?? 0);
    if ($s['stufe'] === 'ok') { if ($seit) with_lock('virenpruefung', fn() => store_write('virenpruefung', [])); return; }
    if (!$seit) { with_lock('virenpruefung', fn() => store_write('virenpruefung', ['seit' => time()])); return; }
    if (time() - $seit >= VIREN_STOERUNG_AB) abwehr_vorfall_eintragen(['art' => 'virenpruefung:' . $s['stufe'], 'stufe' => 0, 'titel' => 'Virenprüfung: ' . $s['wert'], 'text' => ucfirst($s['text']) . '.']);
}

/* Selbsttest für Sicherheit → System: findet der Scanner die harmlose Testdatei EICAR, und lässt er eine gewöhnliche durch?
   Die Testdatei steht hier in zwei Teilen, damit kein Virenscanner diese Datei selbst meldet. Rückgabe wie viren_scannen. */
function viren_testen(bool $testvirus): array
{
    $fh = fopen('php://temp', 'w+b');
    fwrite($fh, $testvirus ? 'X5O!P%@AP[4\PZX54(P^)7CC)7}$' . 'EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*' : 'Testdatei ohne Schadsoftware');
    rewind($fh);
    try { return viren_scannen($fh); } finally { fclose($fh); }
}
