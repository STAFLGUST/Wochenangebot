<?php
declare(strict_types=1);
/* Aktionen: Modul Container-Import – Sorgfaltserklärung eines Containers an TRACES übermitteln, ihren Stand abrufen und die
   Verbindung testen (Auftrag des Inhabers 16.12.2026; Aufbau und Versand in app/api/module/containerimport/traces.php).
   Eingebunden am Ende von aktionen/containerimport.php, dessen Helfer eudr_bearbeiter hier gilt.
   Rechte (GR-103): übermitteln und Stand abrufen mit containerimport.eudr_bearbeiten (POST, CSRF), Verbindungstest nur
   Administratoren. Nie doppelt einreichen: unter der Sperre der Container wird vorgemerkt („sendet“), außerhalb gesendet
   (SQLite: die Sperre gilt der ganzen Datenbank), danach unter der Sperre das Ergebnis eingetragen. Bleibt offen, ob TRACES
   die Erklärung bekommen hat (Abbruch, Zeitlimit), bleibt die Vormerkung – „Stand abrufen“ sucht dann über die interne
   Referenz und gibt den Container erst frei, wenn TRACES sie nicht kennt. */
if (!defined('WA_API')) { http_response_code(404); exit; }

/* Zugang oder 503; Sitzung freigeben, damit weitere Anfragen nicht warten, solange TRACES antwortet */
function ci_traces_bereit(): array
{
    $z = ci_traces_zugang();
    if (!$z) fail('Die Übermittlung an TRACES ist nicht eingerichtet (Zugangsdaten fehlen in .env).', 503);
    return $z;
}
function ci_traces_umgebung_name(string $u): string { return $u === 'produktion' ? 'Produktion' : 'Testumgebung'; }

switch ($action) {
        /* Erklärung eines Containers („id“) einreichen. Nur nach Abschluss mit „Risiko vernachlässigbar“, aus den Farmern des
           Abschlusses (Schnappschuss mit Umrissen, GR-106). Antwort: neuer Stand; „hinweis“, wenn der Ausgang unklar ist. */
        case 'containerimport_traces_einreichen': {
            $me = eudr_bearbeiter();
            $z = ci_traces_bereit();
            $id = body()['id'] ?? '';
            [, $s] = eudr_holen(eudr_sendungen(), $id);
            ci_traces_einreichbar($s);
            $t = $s['traces'] ?? null;
            $frueher = [...($t['frueher'] ?? []), ...(!empty($t['uuid']) ? [array_diff_key($t, ['frueher' => 1])] : [])];   // abgelehnte o. ä. Erklärung bleibt sichtbar
            $ref = $s['partie'] . ($frueher ? '/' . (count($frueher) + 1) : '');   // je Versuch eindeutig: so findet „Stand abrufen“ genau diesen
            [$rumpf, $gesendet] = ci_traces_erklaerung($s, eudr_schnappschuss_betriebe($s['abschluss']), $ref);   // fehlende Angaben: 422
            $merkmal = fn(array $x) => [$x['abschluss'], $x['hs'], $x['mengeKg'], $x['ware'], $x['partie'], $x['traces'] ?? null];
            with_lock(EUDR_SPERRE, function () use ($id, $s, $merkmal, $z, $ref, $frueher, $gesendet, $me) {
                $doc = eudr_sendungen();
                [$i, $jetzt] = eudr_holen($doc, $id);
                if ($merkmal($jetzt) !== $merkmal($s)) fail('Der Container wurde inzwischen geändert oder schon übermittelt – bitte neu laden.', 409);
                $doc['liste'][$i]['traces'] = ['umgebung' => $z['umgebung'], 'interneReferenz' => $ref, 'sendet' => eudr_wer($me), 'gesendet' => $gesendet] + ($frueher ? ['frueher' => $frueher] : []);
                eudr_sendungen_schreiben($doc);
            });
            if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
            $name = eudr_container_name($s) . '“ an TRACES (' . ci_traces_umgebung_name($z['umgebung']) . ')';
            audit('containerimport', 'EUDR: Sorgfaltserklärung des Containers „' . $name . ' gesendet (' . $gesendet['erzeuger'] . ' Erzeuger)');   // vor dem Versand
            try {
                $p = ci_traces_rufen($z, CI_TRACES_DDS, 'submitDds', 'dds', $rumpf);
                $uuid = ci_traces_uuid($p->evaluate('string(/s:Envelope/s:Body/d:SubmitDdsResponse/d:uuid)'));
                if ($uuid === '') throw new CiTracesFehler('TRACES hat keine Kennung der Erklärung zurückgegeben.', 'unklar');
                $f = null;
            } catch (CiTracesFehler $e) { $f = $e; $uuid = ''; }
            with_lock(EUDR_SPERRE, function () use ($id, $uuid, $f, $me) {
                $doc = eudr_sendungen();
                [$i, $jetzt] = eudr_holen($doc, $id);
                if ($uuid !== '') $jetzt['traces'] = ['uuid' => $uuid, 'status' => '', 'eingereicht' => eudr_wer($me)] + array_diff_key($jetzt['traces'], ['sendet' => 1]);
                elseif ($f->art === 'unklar') $jetzt['traces']['unklar'] = $f->getMessage();
                else $jetzt = ci_traces_verwerfen($jetzt);
                $doc['liste'][$i] = $jetzt;
                eudr_sendungen_schreiben($doc);
            });
            audit('containerimport', 'EUDR: Sorgfaltserklärung des Containers „' . $name . ($uuid !== '' ? ' eingereicht (Kennung ' . $uuid . ')' : ($f->art === 'unklar' ? ': Ausgang unklar' : ': abgelehnt')));
            if ($f && $f->art !== 'unklar') fail($f->getMessage(), 502);
            respond(['ok' => true, 'id' => $id, 'hinweis' => $f ? $f->getMessage() . ' Ob TRACES die Erklärung erhalten hat, ist offen – bitte in einigen Minuten „Status bei TRACES abrufen“.' : ''] + eudr_stand());
        }

        /* Stand der Erklärung eines Containers („id“) bei TRACES abrufen und eintragen: Stand, Referenz- und Verifikationsnummer,
           Hinweis zur Referenznummer, Ablehnungsgrund, Mitteilung der Behörde. Höchstens einmal je CI_TRACES_ABSTAND. Bei
           unklarem Ausgang einer Übermittlung über die interne Referenz: gefunden → eingetragen, nicht gefunden → frei. */
        case 'containerimport_traces_status': {
            $me = eudr_bearbeiter();
            $z = ci_traces_bereit();
            $id = body()['id'] ?? '';
            [, $s] = eudr_holen(eudr_sendungen(), $id);
            $t = $s['traces'] ?? null;
            if (empty($t['uuid']) && empty($t['sendet'])) fail('Für diesen Container ist nichts bei TRACES eingereicht.', 409);
            if ($t['umgebung'] !== $z['umgebung']) fail('Die Erklärung liegt in der ' . ci_traces_umgebung_name($t['umgebung']) . ' von TRACES, der Server ist auf die ' . ci_traces_umgebung_name($z['umgebung']) . ' eingestellt.', 409);
            $seit = time() - strtotime($t['abgefragt'] ?? $t['eingereicht']['t'] ?? $t['sendet']['t']);
            if (empty($t['uuid']) && empty($t['unklar']) && $seit <= CI_TRACES_ZEITLIMIT + 10) fail('Die Übermittlung läuft noch – bitte gleich noch einmal.', 409);
            $abstand = getenv('WA_TRACES_ABSTAND') === false ? CI_TRACES_ABSTAND : (int)getenv('WA_TRACES_ABSTAND');   // WA_TRACES_ABSTAND nur in den Tests
            if ($seit < $abstand) fail('TRACES bittet, nicht in kurzer Folge nachzufragen – bitte frühestens in ' . ($abstand - $seit) . ' Sekunden erneut.', 429);
            if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
            $u = null; $frei = false;
            try {
                if (!empty($t['uuid'])) $p = ci_traces_rufen($z, CI_TRACES_DDS, 'getDds', 'dds', '<dds:GetDdsRequest><dds:uuidList>' . $t['uuid'] . '</dds:uuidList></dds:GetDdsRequest>');
                else $p = ci_traces_rufen($z, CI_TRACES_DDS, 'getDdsByInternalReference', 'dds', '<dds:GetDdsByInternalReferenceRequest><dds:internalReference>'
                    . htmlspecialchars($t['interneReferenz'], ENT_XML1 | ENT_QUOTES, 'UTF-8') . '</dds:internalReference></dds:GetDdsByInternalReferenceRequest>');
                $liste = array_map(fn($o) => ci_traces_uebersicht($p, $o), iterator_to_array($p->query('/s:Envelope/s:Body/*/d:ddsOverviewList')));
                $liste = array_values(array_filter($liste, fn($x) => $x['uuid'] !== '' && (empty($t['uuid']) || $x['uuid'] === $t['uuid'])));
                usort($liste, fn($a, $b) => strcmp($b['datum'], $a['datum']));   // mehrere zur Referenz: die jüngste
                $u = $liste[0] ?? null;
                $frei = !$u && empty($t['uuid']);
                if (!$u && !$frei) throw new CiTracesFehler('TRACES kennt die Erklärung ' . $t['uuid'] . ' nicht (mehr).');
            } catch (CiTracesFehler $e) {
                if ($e->art !== 'nicht_gefunden' || !empty($t['uuid'])) fail($e->getMessage(), 502);
                $frei = true;
            }
            with_lock(EUDR_SPERRE, function () use ($id, $t, $u, $frei, $me) {
                $doc = eudr_sendungen();
                [$i, $jetzt] = eudr_holen($doc, $id);
                $kenn = fn($x) => [$x['uuid'] ?? '', $x['sendet'] ?? null];   // derselbe Vorgang – ein neuerer Stand derselben Erklärung darf überschrieben werden
                if ($kenn($jetzt['traces'] ?? []) !== $kenn($t)) fail('Der Vorgang bei TRACES wurde inzwischen von jemand anderem geändert – bitte neu laden.', 409);
                if ($frei) $jetzt = ci_traces_verwerfen($jetzt);
                else {
                    if (empty($jetzt['traces']['uuid'])) $jetzt['traces'] = ['uuid' => $u['uuid'], 'eingereicht' => $jetzt['traces']['sendet']] + array_diff_key($jetzt['traces'], ['sendet' => 1, 'unklar' => 1]);
                    $jetzt = ci_traces_uebernehmen($jetzt, $u);
                }
                $doc['liste'][$i] = $jetzt;
                eudr_sendungen_schreiben($doc);
            });
            audit('containerimport', 'EUDR: Stand der Sorgfaltserklärung des Containers „' . eudr_container_name($s) . '“ bei TRACES abgerufen: '
                . ($frei ? 'nicht eingegangen, Container wieder frei' : ($u['status'] ?: 'ohne Stand') . ($u['referenz'] !== '' ? ', Referenznummer ' . $u['referenz'] : '')));
            respond(['ok' => true, 'id' => $id, 'frei' => $frei] + eudr_stand());
        }

        /* Verbindungstest mit dem Echo-Dienst von TRACES (gibt es nur in der Testumgebung): prüft Anmeldung, Kopfzeilen und Netz */
        case 'containerimport_traces_echo': {
            require_auth(true, 'admin');
            require_modulzugang('containerimport', true);
            $z = ci_traces_bereit();
            if ($z['umgebung'] !== 'test') fail('Den Verbindungstest bietet TRACES nur in der Testumgebung an.', 409);
            if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
            try { $p = ci_traces_rufen($z, CI_TRACES_ECHO, 'testEcho', 'echo', '<echo:EudrEchoRequest><echo:query>STAFL-Plattform</echo:query></echo:EudrEchoRequest>'); }
            catch (CiTracesFehler $e) { fail($e->getMessage(), 502); }
            $p->registerNamespace('e', CI_TRACES_ECHO['ns']);
            $status = ci_visec_text(trim($p->evaluate('string(/s:Envelope/s:Body/e:EudrEchoResponse/e:status)')), 100);
            audit('containerimport', 'EUDR: Verbindung zu TRACES (Testumgebung) getestet: ' . ($status !== '' ? $status : 'ohne Antwort'));
            respond(['ok' => true, 'status' => $status]);
        }
}
