<?php
/* Wird von passwort-zuruecksetzen.sh im App-Container ausgeführt (nicht über das Web erreichbar). Mit Vermerk im Protokoll. */
require is_file(__DIR__ . '/../app/api/lib/serverwerkzeug.php') ? __DIR__ . '/../app/api/lib/serverwerkzeug.php' : '/var/www/html/api/lib/serverwerkzeug.php';
[$name, $pw] = [strtolower((string)($argv[1] ?? '')), (string)($argv[2] ?? '')];
if (strlen($pw) < 10) { fwrite(STDERR, "Passwort zu kurz.\n"); exit(1); }
$neu = in_array('--neu', $argv, true);
if (!preg_match('/^[a-z0-9][a-z0-9._-]{1,31}$/', $name)) { fwrite(STDERR, "Ungültiger Benutzername.\n"); exit(1); }
$angelegt = with_lock('nutzer', function () use ($name, $pw, $neu) {
$data = store_read('nutzer');
if ($data === null && $neu) $data = ['users' => []];
if (!is_array($data) || !isset($data['users'])) throw new RuntimeException('Nutzerdaten fehlen oder sind beschädigt.');
$found = $angelegt = false;
foreach ($data['users'] as &$u) {
    if ($u['username'] !== $name) continue;
    // Mitarbeiter „ohne Anmeldung“ (Feld zugang=false, app/api/lib/nutzer.php) bleiben ohne Anmeldung: sonst entstünde ein
    // anmeldefähiges Konto, das Verwaltung, HR und QS weiter als „ohne Anmeldung“ zeigen und das die Kontenübersicht des
    // Moduls Sicherheit gar nicht auflistet – ein verdeckter Kontozustand.
    if (($u['zugang'] ?? true) === false) { fwrite(STDERR, "Nutzer \"$name\" hat keine Anmeldung (\"ohne Anmeldung\"). Anmeldung zuerst in der Verwaltung einrichten.\n"); exit(1); }
    $u['hash'] = password_hash($pw, PASSWORD_DEFAULT);
    $u['mustChange'] = true;
    $u['active'] = true;
    unset($u['totp'], $u['totpLast'], $u['recovery'], $u['passkeys'], $u['geraete']);   // Zwei-Faktor (App und Passkeys) neu einrichten, keine vertrauten Geräte
    $u['lockedUntil'] = 0; $u['failCount'] = 0;
    $u['sv'] = (int)($u['sv'] ?? 0) + 1;
    $u['changed'] = gmdate('Y-m-d\TH:i:s\Z');
    $found = true;
}
unset($u);
if (!$found && $neu) {
    $data['users'][] = ['id' => 'u' . bin2hex(random_bytes(6)), 'username' => $name, 'name' => 'Administrator', 'role' => 'admin', 'active' => true,
                        'hash' => password_hash($pw, PASSWORD_DEFAULT), 'mustChange' => true, 'sv' => 1, 'created' => gmdate('Y-m-d\TH:i:s\Z'),
                        'createdBy' => 'Server (passwort-zuruecksetzen.sh)', 'lastLogin' => null];
    $found = $angelegt = true;
}
if (!$found) {
    fwrite(STDERR, "Nutzer \"$name\" nicht gefunden (neu anlegen mit --neu). Vorhanden: " . implode(', ', array_map(function ($u) { return $u['username'] . ' (' . $u['role'] . ')'; }, $data['users'])) . "\n");
    exit(1);
}
store_write('nutzer', $data);
return $angelegt;
});
werkzeug_vermerk('security', $angelegt ? "Administrator „{$name}“ auf dem Server neu angelegt" : "Passwort von „{$name}“ auf dem Server zurückgesetzt, Zwei-Faktor-Anmeldung und Sperre aufgehoben");
echo "Passwort für \"$name\" wurde zurückgesetzt, Zwei-Faktor-Anmeldung (auch Passkeys) und Sperre aufgehoben.";
