<?php
declare(strict_types=1);
/* Abwehrzentrale (Plattformkern, Oberfläche: Modul Sicherheit → Abwehr; docs/plattform/modul-sicherheit.md, Abschnitt 10):
   sammelt jede abgewiesene, auffällige oder fehlgeschlagene Anfrage beider Seiten an einer Stelle und lernt daraus.

   Sammeln: Am Ende jeder Anfrage ordnet abwehr_nachher() die Antwort ein (abwehr_einordnen) bzw. übernimmt, was eine Prüfung
   schon gemeldet hat (abwehr_melden). Gespeichert je Tag: „abwehr/JJJJ-MM-TT“ (Mitarbeiterseite, Postausgang) und
   „kundenabwehr/JJJJ-MM-TT“ (Kundenseite nach der Datentrennung) – Zähler je Stunde und Art, die nie verdrängt werden, und
   eine Liste der Ereignisse (gleiche zusammengefasst, bei Überlauf fallen die unwichtigsten zuerst weg). Eine Flut gleicher
   Anfragen kostet keinen Schreibvorgang je Anfrage (abwehr_buendeln).

   Lernen (abschaltbar, Firewall-Einstellung „lernen“), Dokument „abwehr-gedaechtnis“:
   - Wiederholungstäter: Wer schon gesperrt war, ist früher und länger gesperrt (ABWEHR_STEIGERUNG).
   - Netze: Werden mehrere Adressen eines Netzes gesperrt, genügen für die übrigen dort weniger Treffer.
   - Merkmale: Programmkennungen und erfundene Funktionsnamen, die mehrere gesperrte Adressen gemeinsam hatten.
   Ein gelerntes Merkmal sperrt nie allein – es verkürzt nur den Weg bis zur Sperre auf ABWEHR_SCHWELLE eigene Treffer. Weniger
   darf es nie sein, und länger als einen Tag sperrt nur ein Administrator: Mailprogramme laden Bilder ohne Herkunftsangabe – mit
   einer präparierten E-Mail ließe sich sonst der Empfänger aussperren. Aus demselben Grund gelten für Seitenaufrufe
   (Sec-Fetch-Mode: navigate, etwa ein angeklickter Link) immer nur die eingestellten Werte.
   Gewöhnliche Browser und Mailprogramme werden nie gelernt, und die Ausnahmen aus fw_erlaubt() (interne, freigegebene Adressen,
   „nie sperren“) gelten immer. Hebt ein Administrator eine Sperre auf, wird die Adresse vergessen; ein abgelehntes Merkmal bleibt abgelehnt.

   Vertrauen: „kundenabwehr/…“ und „abwehr-gedaechtnis“ kann eine übernommene Kundenseite beliebig füllen (ADR-007). Beide werden
   nur über abwehr_tag_lesen() bzw. abwehr_gedaechtnis() gelesen – Typen, Längen, Mengen und Zeiten geprüft, zu große verworfen.

   Bewerten: der Wächter (lib/abwehr-waechter.php) vergleicht laufend mit dem Üblichen und setzt die Abwehrstufe. */
if (!defined('WA_API')) { http_response_code(404); exit; }   // nur über api/index.php bzw. api/postausgang.php nutzbar

/* Arten: [Bezeichnung, Gruppe, Stufe]. Reihenfolge der Stufen beim Verdrängen: info vor warn vor bad. */
const ABWEHR_ARTEN = [
    'muster'     => ['Angriffsmuster in der Anfrage', 'angriff', 'bad'],
    'werkzeug'   => ['Angriffswerkzeug', 'angriff', 'bad'],
    'koeder'     => ['Köder: Funktion, die es nicht gibt', 'angriff', 'bad'],
    'falle'      => ['Suche nach Schwachstellen', 'angriff', 'warn'],
    'sperre'     => ['Adresse gesperrt', 'abwehr', 'warn'],
    'abgewiesen' => ['Anfrage einer gesperrten Adresse', 'abwehr', 'info'],
    'land'       => ['Ländersperre', 'abwehr', 'info'],
    'anmeldung'  => ['Anmeldung fehlgeschlagen', 'anmeldung', 'warn'],
    'bremse'     => ['Zu viele Versuche', 'anmeldung', 'warn'],
    'ip'         => ['Adresse nicht freigegeben', 'zugriff', 'warn'],
    'host'       => ['Funktion unter falscher Adresse', 'zugriff', 'warn'],
    'anonym'     => ['Interne Funktion ohne Anmeldung', 'zugriff', 'info'],
    'recht'      => ['Fehlende Berechtigung', 'zugriff', 'info'],
    'csrf'       => ['Sicherheitsprüfung der Seite fehlgeschlagen', 'zugriff', 'info'],
    'herkunft'   => ['Anfrage von einer fremden Seite', 'zugriff', 'info'],
    'anfrage'    => ['Ungültige Anfrage', 'anfrage', 'info'],
    'fehler'     => ['Interner Fehler', 'technik', 'bad'],
    'virus'      => ['Schadsoftware in einer hochgeladenen Datei', 'virus', 'bad'],   // lib/virenpruefung.php
    // vom Server gemeldet (lib/server-lage.php), nie aus einer Anfrage
    'ssh'         => ['SSH-Anmeldung am Server', 'server', 'warn'],
    'ssh_fehler'  => ['SSH-Anmeldung am Server gescheitert', 'server', 'info'],
    'sudo_fehler' => ['sudo oder su am Server gescheitert', 'server', 'warn'],
    'netzsperre'  => ['Fremde Verbindung an der Netzsperre', 'server', 'info'],
    'container'   => ['Container abgestürzt', 'server', 'bad'],
];
const ABWEHR_GRUPPEN = ['angriff' => 'Angriffe', 'abwehr' => 'Abgewehrt', 'anmeldung' => 'Anmeldung', 'zugriff' => 'Unerlaubter Zugriff',
                        'anfrage' => 'Ungültige Anfragen', 'technik' => 'Interne Fehler', 'virus' => 'Schadsoftware'];
const ABWEHR_TAGE = 30;               // Aufbewahrung der Tagesdokumente
const ABWEHR_LISTE_MAX = 400;         // Ereignisse je Tag und Seite (Zähler laufen unabhängig davon weiter)
const ABWEHR_ZUSAMMEN = 600;          // gleiche Ereignisse innerhalb von 10 Minuten zählen als eines
const ABWEHR_BUENDEL = 20;            // eine Flut gleicher Ereignisse höchstens alle 20 Sekunden schreiben …
const ABWEHR_EINZELN = 10;            // … nach den ersten 10 (nicht bei gesperrten Adressen, dort sofort)
const ABWEHR_JE_NETZ = 20;            // volle Liste: so viele Ereignisse behält ein Netz, bevor andere weichen müssen
const ABWEHR_WARTEN = 200;            // Millisekunden, die ein Ereignis höchstens auf die Datenbank wartet – sonst zählt es später mit
const ABWEHR_BYTES_MAX = 1048576;     // größere Dokumente stammen nicht von hier
const ABWEHR_FAECHER = 4096;          // Zählfächer im Zwischenspeicher (fest begrenzt, auch bei sehr vielen Adressen)

const ABWEHR_SCHWELLE = 3;            // so viele eigene Treffer braucht jede automatische Sperre mindestens (außer die Einstellung ist strenger)
const ABWEHR_STEIGERUNG = [1, 6, 24]; // Sperrdauer der 1., 2., ab der 3. Sperre als Vielfaches der eingestellten Dauer …
const ABWEHR_SPERRE_MAX = 1440;       // … höchstens ein Tag (oder die eingestellte Dauer, wenn sie länger ist)
const ABWEHR_SPERRE_HOCH = 360;       // Mindestdauer in Minuten bei Abwehrstufe „hoch“
const ABWEHR_ADRESSEN_TAGE = 90;      // so lange gilt eine Adresse als Wiederholungstäter
const ABWEHR_ADRESSEN_MAX = 4000;
const ABWEHR_NETZ_AB = 3;             // gesperrte Adressen eines Netzes (/24 bzw. /48) in 24 Stunden → Netz unter Verdacht
const ABWEHR_MERKMAL_AB = 3;          // verschiedene gesperrte Adressen mit demselben Merkmal → Merkmal wirkt
const ABWEHR_MERKMALE_MAX = 200;      // je Art
/* Köder: Namen, die Angriffswerkzeuge durchprobieren und die es hier nie gab. Sie antworten wie jede unbekannte Aktion (404). */
const ABWEHR_KOEDER = ['adminer', 'ajax_upload', 'backup', 'cmd', 'config', 'console', 'db_backup', 'db_dump', 'debug', 'download_file', 'dump', 'env',
    'eval', 'exec', 'file_upload', 'filemanager', 'get_file', 'getfile', 'graphql', 'phpinfo', 'php_info', 'readfile', 'revslider_ajax_action',
    'revslider_show_image', 'shell', 'sql', 'sqladmin', 'system', 'upload_file', 'uploadfile', 'webshell', 'wp_ajax', 'wp_login'];
const ABWEHR_GEWICHT = ['werkzeug' => 3, 'koeder' => 2];   // so viele Treffer zählt ein Ereignis (sonst 1)

/* ---------- Sammeln ---------- */

function abwehr_lernt(): bool { return !array_key_exists('lernen', fw()) || !empty(fw()['lernen']); }

/* Ereignis dieser Anfrage vormerken (geschrieben wird erst am Ende, nach der Antwort). $text ohne Passwörter, Tokens und Inhalte. */
function abwehr_melden(string $art, string $text = ''): void
{
    if (isset(ABWEHR_ARTEN[$art])) $GLOBALS['ABWEHR'][$art] = mb_substr($text, 0, 160);
}
/* Antwort einordnen, wenn keine Prüfung selbst gemeldet hat: Art oder null (unauffällig). $angemeldet: Mitarbeiter oder Kunde. */
function abwehr_einordnen(int $status, string $code, string $aktion, bool $angemeldet, bool $sitzung): ?string
{
    if ($status === 500) return 'fehler';
    if ($status === 429) return 'bremse';
    if ($status === 403) {
        if ($code === 'csrf') return 'csrf';
        if (in_array($code, ['confirmation_required', 'confirmation_invalid', 'reauth_required'], true)) return null;   // gewöhnliche Rückfrage
        return $angemeldet ? 'recht' : 'anonym';
    }
    if ($status === 401) return in_array($aktion, FW_ANMELDUNG, true) ? 'anmeldung' : ($sitzung ? null : 'anonym');   // mit Sitzung: nur abgelaufen
    if ($status === 410) return 'anonym';   // Funktion der Mitarbeiter auf der Kundenseite (dort stillgelegt)
    return !$angemeldet && in_array($status, [400, 404, 405, 413, 415], true) ? 'anfrage' : null;
}
/* Als Allerletztes nach der Antwort einsortieren – auch was andere Abschlussfunktionen (fw_nachher) noch melden */
function abwehr_beginnen(): void { register_shutdown_function(fn() => register_shutdown_function('abwehr_nachher')); }
/* Bei diesen Arten sagt der Funktionsname nichts aus – ohne ihn lässt sich eine Flut mit wechselnden Namen zusammenfassen */
const ABWEHR_OHNE_AKTION = ['abgewiesen', 'land', 'ip', 'herkunft', 'sperre'];
/* Fehler hier stören nie die Antwort */
function abwehr_nachher(): void
{
    try {
        $e = error_get_last();
        if ($e && in_array($e['type'], [E_ERROR, E_CORE_ERROR, E_COMPILE_ERROR, E_PARSE], true)) {
            store_rollback();   // abgebrochene Anfrage: nichts Halbes speichern
            abwehr_melden('fehler', 'Abbruch in ' . basename((string)$e['file']) . ':' . (int)$e['line']);
        }
        $aktion = (string)($GLOBALS['action'] ?? '');
        $bekannt = isset(AKTIONEN[$aktion]);
        $gemeldet = (array)($GLOBALS['ABWEHR'] ?? []);
        if (!$gemeldet) {
            [$st, $code] = $GLOBALS['ANTWORT'] ?? [(int)http_response_code(), ''];
            if ($st < 400) return;
            $art = abwehr_einordnen($st, $code, $aktion, !empty($GLOBALS['ME']) || !empty($GLOBALS['KUNDE']), sitzung_vorhanden());
            if ($art === null) return;
            $gemeldet = [$art => $bekannt || $aktion === '' ? '' : 'unbekannte Funktion'];
        }
        if (!empty($GLOBALS['store_tx'])) return;
        $ip = client_ip();
        // Kunden: Adresse nur bei fehlgeschlagener Anmeldung (wie im Protokoll zugesagt)
        $kunde = !empty($GLOBALS['KUNDE']) && empty($GLOBALS['ME']);
        $zeilen = [];
        foreach ($gemeldet as $art => $text) {
            $ohne = in_array($art, ABWEHR_OHNE_AKTION, true);
            $n = abwehr_buendeln($art . '|' . fw_key($ip), ABWEHR_BUENDEL, $ohne ? 1 : ABWEHR_EINZELN);
            if (!$n) continue;
            $z = ['a' => $art, 'ip' => $kunde && $art !== 'anmeldung' ? '' : $ip, 'q' => $ohne ? '' : ($bekannt ? $aktion : abwehr_aktion_text($aktion)), 'x' => $text, 'n' => $ohne ? $n : 1,
                'u' => $kunde ? 'kunde' : (string)($GLOBALS['ME']['username'] ?? ''), 'ua' => abwehr_klartext((string)($_SERVER['HTTP_USER_AGENT'] ?? ''), 120)];
            $zeilen[] = $z;
            if (!$ohne && $n > 1) $zeilen[] = ['q' => '', 'x' => 'weitere Anfragen dieser Adresse', 'n' => $n - 1] + $z;
        }
        if (!$zeilen) return;
        if (!abwehr_kurz_warten(abwehr_dokument(gmdate('Y-m-d')), fn() => abwehr_schreiben($zeilen)))   // beim nächsten Ereignis dieser Adresse mitzählen
            foreach ($zeilen as $z) abwehr_buendeln($z['a'] . '|' . fw_key($ip), ABWEHR_BUENDEL, 0, $z['n']);
    } catch (Throwable $ex) { store_rollback(); error_log('[wochenangebot] abwehr: ' . $ex->getMessage()); }
}
/* Schreiben nach einer abgewiesenen Anfrage: Ist die Datenbank von $dok belegt, nicht warten – false, nichts geschrieben */
function abwehr_kurz_warten(string $dok, callable $fn): bool
{
    $sql = store_mode(store_bereich($dok)) === 'sqlite' ? store_db(store_bereich($dok)) : null;
    try { $sql?->exec('PRAGMA busy_timeout=' . ABWEHR_WARTEN); $fn(); return true; }
    catch (PDOException) { return false; }   // with_lock hat schon zurückgesetzt; ein weiteres store_rollback() verwürfe vorgemerkte Warn-E-Mails
    finally { $sql?->exec('PRAGMA busy_timeout=10000'); }
}
/* Fremder Text für Speicher und Anzeige: gültiges UTF-8 ohne Steuerzeichen, begrenzt */
function abwehr_klartext(string $s, int $max): string
{
    return mb_substr(preg_replace('/[\x00-\x1f\x7f]/u', ' ', mb_scrub(substr($s, 0, 4 * $max), 'UTF-8')) ?? '', 0, $max);
}
/* Unbekannter Funktionsname für die Anzeige: nur harmlose Zeichen */
function abwehr_aktion_text(string $a): string { return mb_substr(preg_replace('/[^A-Za-z0-9_.\-]/', '', $a) ?? '', 0, 40); }

/* Wie viele gleiche Ereignisse jetzt zu speichern sind: die ersten $einzeln je Zeitraum ($sek Sekunden) sofort (1), weitere zählt
   eine kleine Datei im Zwischenspeicher und liefert sie mit dem ersten des nächsten Zeitraums nach – dazwischen 0. So beschäftigt
   eine Flut die Datenbank nicht; ungezählt bleibt höchstens ihr letzter Zeitraum. $nachtrag: nur für später vormerken. Ohne
   Zwischenspeicher (Platte voll) eine Stichprobe – nie ein Schreibvorgang je Anfrage. */
function abwehr_buendeln(string $schluessel, int $sek = ABWEHR_BUENDEL, int $einzeln = 1, int $nachtrag = 0): int
{
    static $ordner = null;
    if ($ordner === null) {
        $ordner = rtrim(sys_get_temp_dir(), '/') . '/wa-abwehr-' . substr(hash('sha256', (string)($GLOBALS['DATA'] ?? '')), 0, 12);
        if (!is_dir($ordner) && !@mkdir($ordner, 0700) && !is_dir($ordner)) $ordner = '';
    }
    $stichprobe = fn(): int => $nachtrag || random_int(1, 20) > 1 ? 0 : 20;
    if ($ordner === '') return $stichprobe();
    $k = substr(hash('sha256', $schluessel), 0, 32);
    $fh = @fopen($ordner . '/' . (hexdec(substr($k, 0, 8)) % ABWEHR_FAECHER), 'c+');
    if (!$fh) return $stichprobe();
    if (!flock($fh, LOCK_EX)) { fclose($fh); return $stichprobe(); }
    [$alt, $t, $sofort, $offen] = explode('|', (string)stream_get_contents($fh)) + ['', '0', '0', '0'];
    $jetzt = time();
    $melden = 0;
    if ($nachtrag) { if ($alt === $k) $offen = (int)$offen + $nachtrag; }
    elseif ($alt !== $k || (int)$t > $jetzt) { $melden = 1; $t = $jetzt; $sofort = 1; $offen = 0; }
    elseif ((int)$t <= $jetzt - $sek) { $melden = 1 + (int)$offen; $t = $jetzt; $sofort = 1; $offen = 0; }
    elseif ((int)$sofort < $einzeln) { $melden = 1; $sofort = (int)$sofort + 1; }
    else $offen = (int)$offen + 1;
    if ($nachtrag && $alt !== $k) { fclose($fh); return 0; }
    ftruncate($fh, 0); rewind($fh);
    $ok = fwrite($fh, implode('|', [$k, $t, $sofort, $offen]));
    fclose($fh);
    return $ok ? $melden : $stichprobe();
}

/* Tagesdokument dieser Seite (nach der Datentrennung schreibt die Kundenseite ihr eigenes, wie beim Protokoll) */
function abwehr_dokument(string $tag): string { return (store_getrennt() && !store_innen() ? 'kundenabwehr/' : 'abwehr/') . $tag; }
/* Ereignisse eintragen: Zähler der Stunde (UTC) und Liste; gleiche innerhalb von ABWEHR_ZUSAMMEN zusammenfassen.
   Nachgeholte Ereignisse (lib/abwehr-zentral.php) bringen ihre Zeit in t mit und stehen im Dokument ihres Tages. */
function abwehr_schreiben(array $zeilen): void
{
    $tage = [];
    foreach ($zeilen as $z) $tage[gmdate('Y-m-d', $z['t'] ?? time())][] = $z;
    foreach ($tage as $tag => $z) abwehr_schreiben_tag(abwehr_dokument($tag), $z);
}
function abwehr_schreiben_tag(string $name, array $zeilen): void
{
    with_lock(dirname($name), function () use ($name, $zeilen) {
        $d = abwehr_tag_lesen($name);
        if ($d === null) abwehr_aufraeumen(dirname($name), time());
        $liste = (array)($d['liste'] ?? []);
        $zahl = (array)($d['std'] ?? []);
        foreach ($zeilen as $z) {
            $jetzt = $z['t'] ?? time();
            $std = gmdate('H', $jetzt);
            $zahl[$std][$z['a']] = (int)($zahl[$std][$z['a']] ?? 0) + $z['n'];
            for ($i = count($liste) - 1, $treffer = null; $i >= 0 && $treffer === null; $i--) {
                $e = $liste[$i];
                if ((int)$e['t'] < $jetzt - ABWEHR_ZUSAMMEN) break;
                if ($e['a'] === $z['a'] && $e['ip'] === $z['ip'] && $e['q'] === $z['q'] && $e['x'] === $z['x'] && $e['u'] === $z['u']) $treffer = $i;
            }
            if ($treffer !== null) {
                $e = $liste[$treffer]; $e['n'] += $z['n']; $e['t'] = $jetzt;
                array_splice($liste, $treffer, 1);
                $liste[] = $e;   // Liste bleibt nach der letzten Zeit sortiert
            } else $liste[] = ['t' => $jetzt, 's' => $jetzt] + $z;
        }
        if (isset($zeilen[0]['t'])) usort($liste, fn($a, $b) => $a['t'] <=> $b['t']);
        store_write($name, ['std' => $zahl, 'liste' => abwehr_kuerzen($liste)]);
    });
}
/* Überlauf: zuerst die ältesten Ereignisse der Netze mit mehr als ABWEHR_JE_NETZ Einträgen, dann die ältesten unwichtigen – wer
   die Liste flutet, verdrängt sich selbst und keinen anderen Angriff */
function abwehr_kuerzen(array $liste): array
{
    $weg = count($liste) - ABWEHR_LISTE_MAX;
    if ($weg <= 0) return $liste;
    $je = [];
    foreach ($liste as $e) if ($e['ip'] !== '') $je[$n = abwehr_netz(fw_key($e['ip']))] = ($je[$n] ?? 0) + 1;
    foreach ($liste as $k => $e) {
        if ($weg <= 0) break;
        if ($e['ip'] !== '' && $je[$n = abwehr_netz(fw_key($e['ip']))] > ABWEHR_JE_NETZ) { unset($liste[$k]); $je[$n]--; $weg--; }
    }
    foreach (['info', 'warn', 'bad'] as $stufe) {
        if ($weg <= 0) break;
        foreach ($liste as $k => $e) {
            if ($weg <= 0) break;
            if ((ABWEHR_ARTEN[$e['a']][2] ?? 'info') === $stufe) { unset($liste[$k]); $weg--; }
        }
    }
    return array_values($liste);
}
function abwehr_aufraeumen(string $ordner, int $jetzt): void
{
    $grenze = gmdate('Y-m-d', $jetzt - ABWEHR_TAGE * 86400);
    foreach (store_names($ordner) as $n) if (basename($n) < $grenze) store_delete($n);
}

/* ---------- Lesen (Mitarbeiterseite: beide Seiten zusammen) ---------- */

/* Tagesdokument geprüft lesen: {std: {HH: {Art: Zahl}}, liste: [Ereignis …]} oder null. Alles Unpassende fällt weg. */
function abwehr_tag_lesen(string $name): ?array
{
    $roh = store_roh($name, store_bereich($name))[0];
    if ($roh === null) return null;
    if (strlen($roh) > ABWEHR_BYTES_MAX) { error_log('[wochenangebot] abwehr: ' . $name . ' zu groß (' . strlen($roh) . ' Bytes), nicht gelesen'); return ['std' => [], 'liste' => []]; }
    $d = json_decode($roh, true);
    $std = []; $liste = [];
    // Angaben über den Server kommen nie von der Kundenseite: Stehen sie in ihrem Dokument, hat sie jemand gefälscht
    $arten = str_starts_with($name, 'kundenabwehr/') ? array_filter(ABWEHR_ARTEN, fn($x) => $x[1] !== 'server') : ABWEHR_ARTEN;
    $zahl = fn($x): int => is_int($x) ? max(0, min(1000000, $x)) : 0;
    foreach (is_array($d['std'] ?? null) ? $d['std'] : [] as $h => $z) {
        if (!preg_match('/^(?:[01]\d|2[0-3])$/D', (string)$h) || !is_array($z)) continue;
        foreach ($arten as $a => $_) if ($n = $zahl($z[$a] ?? 0)) $std[$h][$a] = $n;
    }
    $jetzt = time();
    foreach (array_slice(is_array($d['liste'] ?? null) ? array_values($d['liste']) : [], -ABWEHR_LISTE_MAX) as $e) {
        if (!is_array($e) || !is_string($e['a'] ?? null) || !isset($arten[$e['a']]) || !is_int($e['t'] ?? null)) continue;
        if ($e['t'] < $jetzt - (ABWEHR_TAGE + 1) * 86400 || $e['t'] > $jetzt + 120) continue;
        $text = fn(string $k, int $max): string => is_string($e[$k] ?? null) ? abwehr_klartext($e[$k], $max) : '';
        $ip = $text('ip', 45);
        $liste[] = ['t' => $e['t'], 's' => is_int($e['s'] ?? null) ? max(0, min($e['t'], $e['s'])) : $e['t'], 'a' => $e['a'], 'ip' => filter_var($ip, FILTER_VALIDATE_IP) ? $ip : '',
                    'q' => $text('q', 40), 'x' => $text('x', 160), 'n' => max(1, $zahl($e['n'] ?? 1)), 'u' => $text('u', 60), 'ua' => $text('ua', 120)];
    }
    return ['std' => $std, 'liste' => $liste];
}
/* Tagesdokumente ab $seit (Unix-Zeit): [Seite, Tag, Dokument] */
function abwehr_dokumente(int $seit): array
{
    $out = [];
    for ($t = intdiv($seit, 86400) * 86400; $t <= time(); $t += 86400) {
        $tag = gmdate('Y-m-d', $t);
        foreach (['mitarbeiter' => 'abwehr/', 'kunden' => 'kundenabwehr/'] as $seite => $p) {
            $d = abwehr_tag_lesen($p . $tag);
            if ($d !== null) $out[] = [$seite, $tag, $d];
        }
    }
    return $out;
}
/* Ereignisse ab $seit, neueste zuerst, mit Seite (mitarbeiter, kunden, server), Gruppe und Stufe */
function abwehr_ereignisse(int $seit, ?array $dokumente = null): array
{
    $out = [];
    foreach ($dokumente ?? abwehr_dokumente($seit) as [$seite, , $d]) foreach ($d['liste'] as $e) {
        if ($e['t'] < $seit) continue;
        [$label, $gruppe, $stufe] = ABWEHR_ARTEN[$e['a']];
        $out[] = $e + ['seite' => $gruppe === 'server' ? 'server' : $seite, 'gruppe' => $gruppe, 'stufe' => $stufe, 'label' => $label];
    }
    usort($out, fn($a, $b) => $b['t'] <=> $a['t']);
    return $out;
}
/* Zähler je volle Stunde ab $seit: [Unix-Zeit der Stunde => [Art => Zahl]] */
function abwehr_stunden(int $seit, ?array $dokumente = null): array
{
    $out = [];
    foreach ($dokumente ?? abwehr_dokumente($seit) as [, $tag, $d]) {
        $t0 = (int)strtotime($tag . 'T00:00:00Z');
        foreach ($d['std'] as $h => $arten) {
            $t = $t0 + (int)$h * 3600;
            if ($t + 3600 <= $seit) continue;
            foreach ($arten as $a => $n) $out[$t][$a] = ($out[$t][$a] ?? 0) + $n;
        }
    }
    ksort($out);
    return $out;
}

/* ---------- Lernen ---------- */

/* Gedächtnis, geprüft gelesen: adr {Schlüssel: {n, e, t, g}} · ua / akt {Kennung: {adr[], e, t, z}} mit z = auto | fest | aus */
function abwehr_gedaechtnis(): array
{
    $roh = store_roh('abwehr-gedaechtnis', store_bereich('abwehr-gedaechtnis'))[0];
    $d = $roh === null || strlen($roh) > ABWEHR_BYTES_MAX ? [] : json_decode($roh, true);
    $G = ['adr' => [], 'ua' => [], 'akt' => []];
    $jetzt = time();
    $zeit = fn($x): int => is_int($x) && $x > 0 && $x <= $jetzt + 120 ? $x : 0;
    foreach (['adr' => ABWEHR_ADRESSEN_MAX, 'ua' => ABWEHR_MERKMALE_MAX, 'akt' => ABWEHR_MERKMALE_MAX] as $art => $max) {
        foreach (array_slice(is_array($d[$art] ?? null) ? $d[$art] : [], 0, 2 * $max, true) as $k => $x) {
            $k = (string)$k;
            if (!is_array($x) || !($t = $zeit($x['t'] ?? 0))) continue;
            $e = $zeit($x['e'] ?? 0) ?: $t;
            if ($art === 'adr') {
                if (strlen($k) > 49 || @inet_pton(explode('/', $k)[0]) === false) continue;
                $G['adr'][$k] = ['n' => is_int($x['n'] ?? null) ? max(1, min(1000, $x['n'])) : 1, 'e' => $e, 't' => $t, 'g' => is_string($x['g'] ?? null) ? abwehr_klartext($x['g'], 80) : ''];
            } elseif ($k === ($art === 'ua' ? abwehr_ua_merkmal($k) : abwehr_aktion_merkmal($k)) && $k !== '') {
                $adr = array_values(array_filter(is_array($x['adr'] ?? null) ? $x['adr'] : [], fn($a) => is_string($a) && strlen($a) <= 49));
                $G[$art][$k] = ['adr' => array_slice(array_unique($adr), -20), 'e' => $e, 't' => $t, 'z' => in_array($x['z'] ?? '', ['fest', 'aus'], true) ? $x['z'] : 'auto'];
            }
        }
    }
    return $G;
}
/* Netz einer Adresse: IPv4 /24, IPv6 /48 (ein Rechenzentrum, ein Anbieterbereich) bzw. /56 (ein Anschluss) */
function abwehr_netz(string $schluessel, int $v6 = 48): string
{
    $bin = @inet_pton(explode('/', $schluessel)[0]);
    if ($bin === false) return '';
    return strlen($bin) === 4 ? inet_ntop(substr($bin, 0, 3) . "\0") . '/24' : inet_ntop(substr($bin, 0, intdiv($v6, 8)) . str_repeat("\0", 16 - intdiv($v6, 8))) . '/' . $v6;
}
/* Programmkennung (User-Agent) als lernbares Merkmal: Versionsnummern zählen nicht. Gewöhnliche Browser, Mailprogramme und
   Suchmaschinen: ''.
   Geprüft beim Lernen und bei jeder Anwendung – was im gemeinsamen Datenordner steht, gilt nie ungeprüft. */
function abwehr_ua_merkmal(string $ua): string
{
    $ua = trim(preg_replace('/[^\x20-\x7e]/', '', $ua) ?? '');
    if ($ua === '' || $ua === '(ohne Angabe)') return '(ohne Angabe)';
    if (preg_match('~^Mozilla/5\.0 \((?:Windows|Macintosh|X11|iPhone|iPad|iPod|Linux|Android)[^)]*\).*(?:Gecko|WebKit)~', $ua)) return '';
    if (abwehr_mailprogramm($ua) || preg_match('/Googlebot|bingbot|DuckDuckBot|Applebot|ImageProxy|YahooMailProxy/i', $ua)) return '';
    return mb_substr(preg_replace('/\d+(?:\.\d+)*/', '#', $ua) ?? '', 0, 80);
}
/* Mailprogramm nach seiner Kennung? Apple Mail nennt sich nicht, seiner Kennung fehlt nur das „Safari“ des Browsers */
function abwehr_mailprogramm(string $ua): bool
{
    return preg_match('~Outlook|Microsoft Office|ms-?office|Thunderbird|AppleMail|\bMail\b|AppleWebKit/[\d.]+ \(KHTML, like Gecko\)(?: Mobile/\w+)?$~i', trim($ua)) === 1;
}
function abwehr_aktion_merkmal(string $a): string
{
    return !isset(AKTIONEN[$a]) && preg_match('/^[A-Za-z][A-Za-z0-9_\-]{2,39}$/D', $a) ? strtolower($a) : '';
}
/* Wirkt ein Merkmal? Von Hand bestätigt immer, abgelehnt nie, sonst ab genügend verschiedenen Adressen */
function abwehr_merkmal_wirkt(?array $m): bool
{
    if (!$m || ($m['z'] ?? '') === 'aus') return false;
    return ($m['z'] ?? '') === 'fest' || count((array)($m['adr'] ?? [])) >= ABWEHR_MERKMAL_AB;
}
/* Köder oder gelernter erfundener Name? */
function abwehr_koeder(string $aktion): bool
{
    $a = abwehr_aktion_merkmal($aktion);
    if ($a === '') return false;
    return in_array($a, ABWEHR_KOEDER, true) || (abwehr_lernt() && abwehr_merkmal_wirkt(abwehr_gedaechtnis()['akt'][$a] ?? null));
}
/* Verdacht gegen eine Adresse: wie viele Treffer bis zur Sperre genügen (nie unter ABWEHR_SCHWELLE), warum, und wie oft sie schon
   gesperrt war */
function abwehr_verdacht(string $ip): array
{
    $soll = max(1, (int)fw()['treffer']);
    $v = ['schwelle' => $soll, 'gruende' => [], 'n' => 0];
    if (!abwehr_lernt()) return $v;
    $wenig = min($soll, ABWEHR_SCHWELLE);
    if ($stufe = abwehr_stufe()) { $v['schwelle'] = $wenig; $v['gruende'][] = 'Abwehrstufe ' . ABWEHR_STUFEN[$stufe]; }
    $G = abwehr_gedaechtnis();
    $k = fw_key($ip);
    if (($G['adr'][$k]['t'] ?? 0) > time() - ABWEHR_ADRESSEN_TAGE * 86400) {
        $v['n'] = $G['adr'][$k]['n'];
        $v['schwelle'] = $wenig; $v['gruende'][] = 'schon ' . ($v['n'] === 1 ? 'einmal' : $v['n'] . '-mal') . ' gesperrt';
    }
    $netz = abwehr_netz($k, 56); $imNetz = 0;
    foreach ($G['adr'] as $kk => $a) if ($a['t'] > time() - 86400 && (string)$kk !== $k && abwehr_netz((string)$kk, 56) === $netz) $imNetz++;
    if ($imNetz >= ABWEHR_NETZ_AB) { $v['schwelle'] = $wenig; $v['gruende'][] = $imNetz . ' Nachbaradressen gesperrt'; }
    $ua = abwehr_ua_merkmal((string)($_SERVER['HTTP_USER_AGENT'] ?? ''));
    if ($ua !== '' && abwehr_merkmal_wirkt($G['ua'][$ua] ?? null)) { $v['schwelle'] = $wenig; $v['gruende'][] = 'Programm „' . $ua . '“ von früheren Angriffen bekannt'; }
    return $v;
}
/* Sperrdauer in Minuten: eingestellte Dauer, bei weiteren Sperren derselben Adresse länger – höchstens ein Tag */
function abwehr_sperrdauer(int $basis, int $bisher): int
{
    $min = max($basis, min(ABWEHR_SPERRE_MAX, $basis * (ABWEHR_STEIGERUNG[$bisher] ?? ABWEHR_STEIGERUNG[count(ABWEHR_STEIGERUNG) - 1])));
    return abwehr_stufe() >= 2 ? max($min, ABWEHR_SPERRE_HOCH) : $min;
}
/* Nach einer automatischen Sperre: Adresse, Programmkennung und die zuvor probierten erfundenen Namen merken. Gilt die Sperre
   nicht der Adresse dieser Anfrage (Fund an der zentralen Anmeldung), nur die Adresse. */
function abwehr_lernen(string $ip, string $grund): void
{
    if (!abwehr_lernt()) return;
    $k = fw_key($ip);
    $jetzt = time();
    $merkmale = $ip !== client_ip() ? [] : ['ua' => [abwehr_ua_merkmal((string)($_SERVER['HTTP_USER_AGENT'] ?? ''))], 'akt' => [abwehr_aktion_merkmal((string)($GLOBALS['action'] ?? ''))]];
    foreach ((abwehr_tag_lesen(abwehr_dokument(gmdate('Y-m-d', $jetzt))) ?? [])['liste'] ?? [] as $e)
        if ($e['ip'] === $ip && in_array($e['a'], ['anfrage', 'anonym', 'koeder'], true)) $merkmale['akt'][] = abwehr_aktion_merkmal($e['q']);
    with_lock('abwehr-gedaechtnis', function () use ($k, $grund, $jetzt, $merkmale) {
        $G = abwehr_gedaechtnis();
        $a = $G['adr'][$k] ?? ['n' => 0, 'e' => $jetzt];
        if ((int)($a['t'] ?? $jetzt) < $jetzt - ABWEHR_ADRESSEN_TAGE * 86400) $a = ['n' => 0, 'e' => $jetzt];
        $G['adr'][$k] = ['n' => (int)$a['n'] + 1, 'e' => (int)$a['e'], 't' => $jetzt, 'g' => mb_substr($grund, 0, 80)];
        foreach ($merkmale as $art => $werte) foreach (array_slice(array_unique(array_filter($werte)), 0, 10) as $w) {
            if ($art === 'akt' && in_array($w, ABWEHR_KOEDER, true)) continue;   // ist schon ein fester Köder
            $m = $G[$art][$w] ?? ['adr' => [], 'e' => $jetzt, 'z' => 'auto'];
            $m['adr'] = array_slice(array_values(array_unique([...(array)$m['adr'], $k])), -20);
            $m['t'] = $jetzt;
            $G[$art][$w] = $m;
        }
        store_write('abwehr-gedaechtnis', abwehr_vergessen($G, $jetzt));
    });
}
/* Aufräumen: Adressen nach ABWEHR_ADRESSEN_TAGE, unbestätigte Merkmale ebenso; Obergrenzen (älteste zuerst weg) */
function abwehr_vergessen(array $G, int $jetzt): array
{
    $grenze = $jetzt - ABWEHR_ADRESSEN_TAGE * 86400;
    foreach (['adr' => ABWEHR_ADRESSEN_MAX, 'ua' => ABWEHR_MERKMALE_MAX, 'akt' => ABWEHR_MERKMALE_MAX] as $art => $max) {
        $G[$art] = array_filter($G[$art], fn($x) => ($x['z'] ?? 'auto') !== 'auto' || (int)($x['t'] ?? 0) > $grenze);
        if (count($G[$art]) > $max) { uasort($G[$art], fn($a, $b) => (int)($b['t'] ?? 0) <=> (int)($a['t'] ?? 0)); $G[$art] = array_slice($G[$art], 0, $max, true); }
    }
    return $G;
}
/* Ein Administrator hebt eine Sperre auf: Adresse(n) vergessen – auch alle eines freigegebenen Bereichs */
function abwehr_adresse_vergessen(string $bereich): void
{
    $passt = fn(string $k): bool => $k === $bereich || ip_in(explode('/', $k)[0], $bereich);
    with_lock('abwehr-gedaechtnis', function () use ($passt) {
        $G = abwehr_gedaechtnis();
        $n = count($G['adr']);
        $G['adr'] = array_filter($G['adr'], fn($k) => !$passt((string)$k), ARRAY_FILTER_USE_KEY);
        if (count($G['adr']) !== $n) store_write('abwehr-gedaechtnis', $G);
    });
    with_lock('abwehr-zentral', function () use ($passt) {   // auch die Fehlversuche der letzten Minuten an der zentralen Anmeldung
        $d = store_read('abwehr-zentral') ?? [];
        $f = array_values(array_filter((array)($d['fenster'] ?? []), fn($z) => !$passt((string)$z[1])));
        if (count($f) !== count((array)($d['fenster'] ?? []))) store_write('abwehr-zentral', ['fenster' => $f] + $d);
    });
}

/* ---------- Abwehrstufe ---------- */

const ABWEHR_STUFEN = ['normal', 'erhöht', 'hoch'];
/* Wirksame Stufe 0–2 laut Wächter bzw. Administrator; ohne Lernen und nach Ablauf normal, auch wenn der Wächter gerade nicht
   läuft. Dokument „abwehr-stufe“ {stufe, bis}: nur das liest auch die Kundenseite (Kopie), Vorfälle und Konten nie. */
function abwehr_stufe(bool $neu = false): int
{
    static $d = null;
    if ($neu || $d === null) $d = store_read('abwehr-stufe') ?? [];
    return abwehr_lernt() && (int)($d['bis'] ?? 0) > time() ? max(0, min(2, (int)($d['stufe'] ?? 0))) : 0;
}
/* Fehlerbremse: Grenze je 5 Minuten, bei erhöhter Stufe strenger (0 = ausgeschaltet bleibt ausgeschaltet) */
function abwehr_fehlergrenze(int $soll): int
{
    if ($soll <= 0 || !abwehr_lernt()) return $soll;
    return max(min(5, $soll), intdiv($soll, 1 + abwehr_stufe()));
}
