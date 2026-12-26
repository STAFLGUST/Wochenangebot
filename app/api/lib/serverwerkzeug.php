<?php
declare(strict_types=1);
/* Grundlage der Notfallwerkzeuge, die der Betreiber auf dem Server aufruft (deploy/passwort-zuruecksetzen.php, ip-freigabe-aus.php,
   wartung-aus.php, notfall-aus.php): lädt die Funktionen der Anwendung ohne Anfrage und ohne Anmeldung und trägt jeden Eingriff
   ins Protokoll ein. Nur auf der Kommandozeile. Die Werkzeuge kommen über die Standardeingabe in den Container – dort gibt es
   deploy/ nicht, deshalb liegt das Gemeinsame hier. In Tests: DATA_DIR=<Testdaten>. */
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
const WA_API = true;
const WA_CLI = true;   // fail()/respond() werfen eine Ausnahme statt den Prozess zu beenden (lib/kern.php)
date_default_timezone_set('Europe/Berlin');
require __DIR__ . '/laden.php';
if (getenv('DATA_DIR')) $DATA = getenv('DATA_DIR');

/* Eingriff im Protokoll vermerken (je nach Art mit Benachrichtigung, wie jeder andere Vorgang). Erst nach dem Eingriff aufrufen:
   audit() fängt eigene Fehler ab, ein gestörtes Protokoll hält das Werkzeug also nie auf. */
function werkzeug_vermerk(string $art, string $text, array $aenderungen = []): void
{
    audit($art, $text, $aenderungen, ['username' => 'system', 'name' => 'Notfallwerkzeug (Server)', 'role' => '']);
}
