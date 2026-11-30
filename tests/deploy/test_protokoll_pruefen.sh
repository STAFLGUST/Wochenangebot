#!/bin/sh
# Test der Protokoll-Prüfung (deploy/protokoll-pruefen.sh, deploy/protokoll-pruefen.php, deploy/protokoll_pruefen.py; Inhaber
# 30.11.2026) – mit echtem PHP und einer Kopie der Anwendung in einem Wegwerf-Ordner; der Platzhalter für docker führt
# „compose exec … php“ lokal aus.
# Geprüft: erster Lauf hält den Stand fest (nur für root lesbar); unverändertes Protokoll bleibt in Ordnung, auch mit neuen und
# zusammengefassten Einträgen. Gemeldet werden (Ende 1, Eintrag im Protokoll, Status, Ergebnisdatei für root, Stand bleibt
# stehen, bis bestätigt): geänderter, entfernter, vertauschter, eingeschobener, vorangestellter und rückdatiert angehängter
# Eintrag, ein Wert, den JSON nicht darstellen kann (1e999), abgeschlossener Monat verändert, Dokument gelöscht, kein Array,
# Dokument eines früheren oder künftigen Monats neu aufgetaucht. Der Größenvermerk liegt in den Daten und erklärt nichts: nur
# was protokoll_kuerzen() an der Grenze wirklich verwirft (hier mit der echten Funktion der Anwendung), gilt als Hinweis –
# nie als „in Ordnung“. „bestaetigen“ hält den gesehenen Stand fest; spätere Änderungen fallen wieder auf. Ohne Container, mit
# unerwarteter Ausgabe oder unlesbarem Stand bleibt der Stand unverändert (Ende 2). Zeitabhängiges (Monatswechsel, Ablauf der
# Aufbewahrung) prüft der Abschnitt am Ende direkt an deploy/protokoll_pruefen.py.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
command -v php >/dev/null 2>&1 || { echo "übersprungen: php fehlt"; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
AUS=""; CODE=0; ANKER=""; ERG=""; MONAT=""; VORMONAT=""; VOR=""
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
mkdir -p "$T/i/deploy" "$T/app"
cp -r "$REPO/app/." "$T/app/"; rm -rf "$T/app/data"; mkdir "$T/app/data"
cp "$REPO/deploy/protokoll-pruefen.sh" "$REPO/deploy/protokoll-pruefen.php" "$REPO/deploy/protokoll_pruefen.py" "$T/i/deploy/"
printf 'DOMAIN=x\nCOMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' > "$T/i/.env"
# Platzhalter für docker: „compose exec -T -u www-data <Dienst> php -- <Modus> …“ lokal ausführen (Skript von der Eingabe)
cat > "$T/docker" <<STUB
#!/bin/sh
echo "docker \$1 \$2 \$3 \$4 \$5 \$6 \$9" >> "$T/aufrufe"
[ ! -f "$T/ohne-docker" ] || exit 1
[ ! -f "$T/unsinn" ] || { cat > /dev/null; printf 'K 20000 4194304 6\nD protokoll/2026-11 1 10\nE zzz 0 S\nENDE\n'; exit 0; }
[ ! -f "$T/abgebrochen" ] || { cat > /dev/null; printf 'K 20000 4194304 6\nD protokoll/2026-11 0 2\n'; exit 0; }
shift 6
exec env WA_APP_DIR="$T/app" "\$@"
STUB
chmod +x "$T/docker"
export DOCKER="$T/docker" WA_APP_DIR="$T/app" AUS CODE ANKER ERG MONAT VORMONAT VOR
# Hilfe: Protokoll von Hand aufbauen und verändern. PP_DOC = anderes Dokument. Einträge sind gut einen Tag alt (oder $3 Sekunden)
cat > "$T/hilf.php" <<'PHP'
<?php
const WA_API = true; const WA_CLI = true;
require getenv('WA_APP_DIR') . '/api/lib/laden.php';
$doc = getenv('PP_DOC') ?: 'protokoll/' . gmdate('Y-m');
$log = store_read($doc) ?? [];
$eintrag = fn(int $i, int $alter, string $a = 'draft') => ['t' => gmdate('Y-m-d\TH:i:s\Z', time() - $alter + $i), 'u' => 'admin', 'n' => 'Administrator', 'r' => 'admin', 'ip' => '', 'a' => $a, 's' => 'Eintrag ' . $i];
$wer = ['username' => 'admin', 'name' => 'Administrator', 'role' => 'admin'];
$n = (int)($argv[2] ?? 0);
switch ($argv[1]) {
    case 'fuellen':   $log = []; for ($i = 0; $i < $n; $i++) $log[] = $eintrag($i, (int)($argv[3] ?? 90000)); break;
    case 'gemischt':  // wie fuellen, aber jeder zehnte eine Kundenanmeldung und einer ein Kunden-Passwort (Reihenfolge des Kürzens)
        $log = []; for ($i = 0; $i < $n; $i++) $log[] = $eintrag($i, 90000, $i === 5 ? 'kunde_password' : ($i % 10 === 0 ? 'kunde_login' : 'draft')); break;
    case 'dazu':      $log[] = $eintrag(900 + count($log), (int)($argv[3] ?? 0)); break;                 // angehängt, $argv[3] Sekunden alt
    case 'vorn':      array_unshift($log, $eintrag(-1, 99000)); break;
    case 'aendern':   $log[$n]['s'] = 'gefälscht'; break;
    case 'loeschen':  array_splice($log, $n, 1); break;
    case 'tauschen':  [$log[$n], $log[$n + 1]] = [$log[$n + 1], $log[$n]]; break;
    case 'einschieben': array_splice($log, $n, 0, [$eintrag(98, 85000)]); break;
    case 'vermerk':   // Größenvermerk in genau der Form der Anwendung (gefälscht) – oder mit $argv[3] in einer anderen
        $log[] = ['t' => now(), 'u' => 'system', 'n' => 'System', 'r' => '', 'ip' => '', 'a' => 'protokoll_groesse', 'weg' => $n,
                  's' => $argv[3] ?? 'Protokoll: ' . $n . ' ältere Einträge dieses Monats wegen der Größe entfernt (höchstens ' . PROTOKOLL_EINTRAEGE_MAX . ' Einträge und ' . (int)(PROTOKOLL_BYTES_MAX / 1048576) . ' MiB)'];
        break;
    case 'roh':       // Rohdaten des Dokuments (Dateispeicher) ändern: Werte, die store_write nicht schreiben würde
        $p = store_path($doc); $r = file_get_contents($p); $neu = str_replace($argv[2], $argv[3], $r);
        if ($neu === $r) { fwrite(STDERR, "roh: nichts ersetzt\n"); exit(1); }
        file_put_contents($p, $neu); exit(0);
    case 'audit':     audit('security', (string)$argv[2], [], $wer); exit(0);
    case 'zusammen':  // fortlaufendes Bearbeiten derselben Person: audit() schreibt den letzten Eintrag fort
        audit('draft', 'Entwurf ' . $argv[2], [['k' => $argv[2], 'code' => '', 'name' => 'Artikel', 'f' => 'Preis', 'from' => '1', 'to' => '2']], $wer, true); exit(0);
    case 'weg':       store_delete($doc); exit(0);
    case 'zahl':      echo count($log), ' ', count(array_filter($log, fn($e) => ($e['a'] ?? '') === 'protokoll_pruefung')), ' ', json_encode(array_count_values(array_column($log, 'a'))), "\n"; exit(0);
    case 'status':    echo json_encode(store_read('protokoll-pruefung'), JSON_UNESCAPED_UNICODE), "\n"; $s = ''; foreach ($log as $e) if (($e['a'] ?? '') === 'protokoll_pruefung') $s = $e['s'] . ' | ' . $e['u'] . ' | ' . $e['n']; echo $s, "\n"; exit(0);
    case 'anzeige':   $x = protokoll_pruefung_stand(); echo $x['stufe'], ' | ', $x['wert'], ' | ', $x['text'], "\n"; exit(0);
}
store_write($doc, array_values($log));
PHP
h() { php "$T/hilf.php" "$@"; }
lauf() { AUS=$(cd "$T/i" && sh deploy/protokoll-pruefen.sh "$@" 2>&1) && CODE=0 || CODE=$?; }
neu() { h weg; h "${2:-fuellen}" "${1:-12}"; rm -f "$ANKER"; lauf; }   # frisches Protokoll, Stand festgehalten
ANKER="$T/i/sicherungen/protokoll-anker.json"; ERG="$T/i/sicherungen/protokoll-pruefung.txt"
MONAT=$(date -u +%Y-%m); VORMONAT=$(date -u -d "$(date -u +%Y-%m-15) -1 month" +%Y-%m)
ohnezeit() { sed 's/"t":[0-9]*,//g' "$ANKER"; }
abdruecke() { grep -o '"e":\[[^]]*\]' "$ANKER"; }

# ── Normalbetrieb ──
h fuellen 12
lauf
ok "erster Lauf: Stand festgehalten, Ende 0, Aufrufe im Dienst app-mitarbeiter als www-data (Abdruck holen, Ergebnis melden)" \
  '[ $CODE = 0 ] && [ "$AUS" = "12 Einträge in 1 Monatsdokumenten festgehalten" ] && [ "$(grep -c "^docker compose exec -T -u www-data app-mitarbeiter " "$T/aufrufe")" = 2 ] && sed -n 1p "$T/aufrufe" | grep -q " abdruck$" && sed -n 2p "$T/aufrufe" | grep -q " melden$"'
ok "Stand und Ergebnis nur für root (600, Ordner 700); der Stand hält je Eintrag einen Abdruck fest, keine Inhalte" \
  '[ "$(stat -c %a "$ANKER")" = 600 ] && [ "$(stat -c %a "$ERG")" = 600 ] && [ "$(stat -c %a "$T/i/sicherungen")" = 700 ] && grep -q "\"protokoll/$MONAT\":{\"zu\":false,\"t\":[0-9]*,\"n\":12,\"bytes\":[0-9]*,\"e\":\[\"[0-9a-f]\{32\}S\"" "$ANKER" && [ "$(grep -o "[0-9a-f]\{32\}S" "$ANKER" | wc -l)" = 12 ] && ! grep -q "Eintrag\|admin" "$ANKER" && [ -z "$(ls -A "$T/i/sicherungen" | grep -v "^protokoll-anker.json$\|^protokoll-pruefung.txt$")" ]'
ok "Ergebnisdatei für root: Zeit, Stufe und Befund" 'sed -n 1p "$ERG" | grep -q "^20[0-9T:-]*Z ok 1$" && sed -n 2p "$ERG" | grep -q "festgehalten"'
AUS=$(h status)
ok "Status für die Konfigurationsprüfung und ein Eintrag im Protokoll (System, Protokoll-Prüfung)" \
  'echo "$AUS" | sed -n 1p | grep -q "\"stufe\":\"ok\"" && echo "$AUS" | sed -n 2p | grep -q "^Protokoll-Prüfung: 12 Einträge in 1 Monatsdokumenten festgehalten | system | Protokoll-Prüfung (Server)$"'
AUS=$(h anzeige)
ok "Anzeige im Modul Sicherheit: unverändert" 'echo "$AUS" | grep -q "^ok | unverändert | zuletzt geprüft am .* Uhr · 12 Einträge"'
lauf
ok "zweiter Lauf: keine Abweichung (der Eintrag der Prüfung selbst zählt als neuer Eintrag), kein weiterer Eintrag im Protokoll" \
  '[ $CODE = 0 ] && [ "$AUS" = "13 Einträge in 1 Monatsdokumenten geprüft, keine Abweichung" ] && [ "$(h zahl | cut -d" " -f1-2)" = "13 1" ] && sed -n 1p "$ERG" | grep -q " ok 0$"'
h audit "frischer Eintrag"; h zusammen a
lauf
VOR=$(abdruecke)
ok "neue Einträge: in Ordnung; der letzte ist noch fortschreibbar und wird nicht festgehalten (14 von 15)" '[ $CODE = 0 ] && echo "$AUS" | grep -q "^15 Einträge" && [ "$(grep -o "[0-9a-f]\{32\}S" "$ANKER" | wc -l)" = 14 ]'
h zusammen b; h zusammen c
lauf
ok "… von der Anwendung zweimal fortgeschrieben (zusammengefasst): in Ordnung, festgehaltene Abdrücke unverändert" '[ $CODE = 0 ] && echo "$AUS" | grep -q "^15 Einträge" && [ "$(abdruecke)" = "$VOR" ]'
sed -i '/^COMPOSE_FILE=/d' "$T/i/.env"; : > "$T/aufrufe"; lauf
ok "ohne Ergänzungsdatei der Anmeldung: Dienst app" '[ $CODE = 0 ] && grep -q "^docker compose exec -T -u www-data app abdruck$" "$T/aufrufe"'

# ── Abweichungen ──
neu; h aendern 3; VOR=$(ohnezeit)
lauf
ok "geänderter Eintrag: Abweichung, Ende 1" '[ $CODE = 1 ] && [ "$AUS" = "Abweichung – protokoll/$MONAT: 1 frühere Einträge fehlen oder sind geändert" ]'
ok "… der Stand dieses Dokuments bleibt stehen, Ergebnisdatei für root nennt die Abweichung" '[ "$(ohnezeit | sed "s/\"stufe\":\"[a-z]*\",//")" = "$(echo "$VOR" | sed "s/\"stufe\":\"[a-z]*\",//")" ] && sed -n 1p "$ERG" | grep -q " abweichung 1$" && grep -q "fehlen oder sind geändert" "$ERG"'
AUS=$(h status)
ok "… Status Abweichung und ein Eintrag im Protokoll (löst die Benachrichtigung Sicherheitsereignisse aus)" \
  'echo "$AUS" | sed -n 1p | grep -q "\"stufe\":\"abweichung\"" && echo "$AUS" | sed -n 2p | grep -q "^Protokoll-Prüfung: Abweichung – protokoll/$MONAT: 1 frühere"'
AUS=$(h anzeige)
ok "… Anzeige im Modul Sicherheit: Abweichung (bad)" 'echo "$AUS" | grep -q "^bad | Abweichung | .* · Abweichung – protokoll/"'
lauf
ok "… bleibt bei jedem Lauf gemeldet, bis bestätigt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
lauf bestaetigen
ok "bestaetigen: jetziger Stand festgehalten, Ende 0, Eintrag im Protokoll" '[ $CODE = 0 ] && echo "$AUS" | grep -q "^Stand bestätigt: 1[0-9] Einträge in 1 Monatsdokumenten festgehalten$" && h status | sed -n 2p | grep -q "Stand bestätigt"'
lauf
ok "… danach in Ordnung" '[ $CODE = 0 ] && echo "$AUS" | grep -q "keine Abweichung"'
h aendern 7; lauf
ok "… eine spätere Änderung fällt wieder auf" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
neu; h loeschen 4; lauf
ok "entfernter Eintrag mittendrin: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
neu; h loeschen 0; lauf
ok "ältester Eintrag entfernt, Dokument weit unter der Grenze: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 älteste Einträge fehlen, ohne dass das Dokument an der Größengrenze ist"'
neu; h loeschen 0; h vermerk 1; lauf
ok "… auch mit gefälschtem Größenvermerk in genau der Form der Anwendung: der Vermerk erklärt nichts" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 älteste Einträge fehlen, ohne dass das Dokument an der Größengrenze ist"'
neu; h vermerk 1; h vermerk 2; lauf
ok "zwei Größenvermerke in einem Dokument: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "mehr als ein Größenvermerk"'
neu; h aendern 3; h vermerk 1 "Protokoll: alles in Ordnung"; lauf
ok "Vermerk in anderer Form ist ein gewöhnlicher Eintrag und deckt keine Änderung" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
neu; h tauschen 5; lauf
ok "zwei Einträge vertauscht: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "eingeschoben oder Reihenfolge geändert"'
neu; h einschieben 6; lauf
ok "Eintrag mittendrin eingeschoben: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "eingeschoben oder Reihenfolge geändert"'
neu; h vorn; lauf
ok "Eintrag an den Anfang gelegt: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "eingeschoben oder Reihenfolge geändert"'
neu; h dazu 0 200000; lauf
ok "rückdatierter Eintrag angehängt (Zeit vor der letzten Prüfung): gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Einträge mit einer Zeit vor der letzten Prüfung dazugekommen"'
neu; h dazu 0 0; lauf
ok "Gegenprobe: angehängter Eintrag mit jetziger Zeit ist ein neuer Eintrag" '[ $CODE = 0 ]'
# Wert, den JSON nicht darstellen kann (1e999 liest PHP als INF): der Abdruck muss trotzdem gelingen und jede Änderung zeigen
neu; h roh '"s":"Eintrag 3"' '"s":"Eintrag 3","x":1e999'; lauf
ok "Rohdaten: Eintrag um einen nicht darstellbaren Wert (1e999) ergänzt: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
lauf bestaetigen; h roh '"s":"Eintrag 8"' '"s":"Eintrag 8 gefälscht"'; lauf
ok "… und danach bleibt jede weitere Änderung im selben Dokument sichtbar (kein gleichbleibender Abdruck)" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 frühere Einträge fehlen oder sind geändert"'
neu; h weg; lauf
ok "laufendes Monatsdokument gelöscht: gemeldet, der Stand bleibt stehen" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: Dokument fehlt" && grep -q "\"protokoll/$MONAT\":{\"zu\":false" "$ANKER"'
neu; h roh '[{' '{"x":{'; h roh '}]' '}}'; lauf
ok "Dokument ist kein Array mehr: nicht lesbar, gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: nicht lesbar"'
neu; PP_DOC="kundenprotokoll/$MONAT" h fuellen 3 200000; lauf
ok "neues Dokument (Protokoll der Kundenseite) mit Einträgen aus der Zeit vor der letzten Prüfung: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "kundenprotokoll/$MONAT: neues Dokument mit 3 Einträgen aus der Zeit vor der letzten Prüfung"'
PP_DOC="kundenprotokoll/$MONAT" h fuellen 3 0; lauf
ok "Gegenprobe: neues Dokument der Kundenseite mit jetzigen Einträgen wird mitgeprüft" '[ $CODE = 0 ] && echo "$AUS" | grep -q "in 2 Monatsdokumenten geprüft, keine Abweichung" && grep -q "\"kundenprotokoll/$MONAT\"" "$ANKER"'
PP_DOC="kundenprotokoll/$MONAT" h weg

# ── abgeschlossene, frühere und künftige Monate ──
PP_DOC="protokoll/$VORMONAT" h fuellen 6 3000000; neu
ok "abgeschlossener Monat: als Ganzes festgehalten (zu)" '[ $CODE = 0 ] && grep -q "\"protokoll/$VORMONAT\":{\"zu\":true,\"t\":[0-9]*,\"n\":6," "$ANKER"'
PP_DOC="protokoll/$VORMONAT" h dazu 0 0; lauf
ok "… Eintrag angehängt (auch mit jetziger Zeit): gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: abgeschlossener Monat verändert (0 frühere Einträge fehlen oder sind geändert, 1 dazugekommen)"'
PP_DOC="protokoll/$VORMONAT" h fuellen 6 3000000; lauf bestaetigen; PP_DOC="protokoll/$VORMONAT" h aendern 1; lauf
ok "… Eintrag geändert: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: abgeschlossener Monat verändert (1 frühere"'
PP_DOC="protokoll/$VORMONAT" h weg; lauf
ok "… ganz gelöscht: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: Dokument fehlt"'
neu; PP_DOC="protokoll/$VORMONAT" h fuellen 4 0; lauf
ok "Dokument eines früheren Monats taucht neu auf: gemeldet – bei jedem Lauf, bis bestätigt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: Dokument eines früheren Monats neu aufgetaucht" && lauf; [ $CODE = 1 ]'
PP_DOC="protokoll/$VORMONAT" h weg
neu; PP_DOC="protokoll/2099-01" h fuellen 2; lauf
ok "Dokument eines künftigen Monats: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Dokumente künftiger Monate"'
PP_DOC="protokoll/2099-01" h weg

# ── Kürzen an der Größengrenze: mit der echten Funktion der Anwendung (protokoll_kuerzen über audit) ──
MAX=$(php -r 'const WA_API = true; const WA_CLI = true; require getenv("WA_APP_DIR") . "/api/lib/laden.php"; echo PROTOKOLL_EINTRAEGE_MAX;')
neu "$MAX" gemischt
ok "Dokument an der Grenze ($MAX Einträge): festgehalten, Kundenanmeldungen (K) und Kunden-Passwort (P) als solche erkannt" \
  '[ $CODE = 0 ] && [ "$(grep -o "[0-9a-f]\{32\}K\"" "$ANKER" | wc -l)" = $((MAX / 10)) ] && [ "$(grep -o "[0-9a-f]\{32\}P\"" "$ANKER" | wc -l)" = 1 ]'
# der Lauf hat selbst einen Eintrag geschrieben (erster Lauf) → schon er verdrängt einen (dazu kommt der Vermerk); der nächste
# Eintrag verdrängt deshalb zwei, der übernächste einen: vier
h audit "eins"; h audit "zwei"
lauf
ok "die Anwendung verdrängt die ältesten Kundenanmeldungen: Hinweis gekuerzt, Ende 0 – nie allein keine Abweichung" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "^protokoll/$MONAT: 4 älteste Einträge wegen der Größe entfernt – sonst keine Abweichung ($MAX Einträge in 1 Monatsdokumenten)$" && sed -n 1p "$ERG" | grep -q " gekuerzt 1$"'
AUS=$(h anzeige)
ok "… Anzeige im Modul Sicherheit: gekürzt (Warnung); der echte Vermerk der Anwendung zählt nicht als Eintrag" 'echo "$AUS" | grep -q "^warn | gekürzt | " && h zahl | grep -q "\"protokoll_groesse\":1"'
h audit "drei"; lauf
ok "… weiter an der Grenze: wieder Hinweis, aber kein neuer Eintrag der Prüfung (sonst verdrängte jeder Lauf selbst)" '[ $CODE = 0 ] && sed -n 1p "$ERG" | grep -q " gekuerzt 0$" && [ "$(h zahl | cut -d" " -f2)" = 2 ]'
h loeschen 1; lauf
ok "an der Grenze einen Eintrag entfernt, den das Kürzen noch nicht verwürfe (kein Kundeneintrag): gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "frühere Einträge fehlen oder sind geändert"'

# ── nicht prüfbar: Stand bleibt ──
neu; VOR=$(cat "$ANKER")
: > "$T/ohne-docker"; lauf; rm "$T/ohne-docker"
ok "Container nicht erreichbar: Ende 2, Stand unverändert, Ergebnisdatei nennt es" '[ $CODE = 2 ] && echo "$AUS" | grep -q "^nicht prüfbar: Ausgabe aus dem Container fehlt oder ist unvollständig – Stand unverändert$" && [ "$(cat "$ANKER")" = "$VOR" ] && sed -n 1p "$ERG" | grep -q " fehler 0$"'
: > "$T/abgebrochen"; lauf; rm "$T/abgebrochen"
ok "Ausgabe ohne Schlusszeile (abgebrochen – sähe sonst aus wie ein leeres Protokoll): Ende 2, Stand unverändert" '[ $CODE = 2 ] && [ "$(cat "$ANKER")" = "$VOR" ]'
: > "$T/unsinn"; lauf; rm "$T/unsinn"
ok "unerwartete Zeile in der Ausgabe: Ende 2, Stand unverändert" '[ $CODE = 2 ] && echo "$AUS" | grep -q "unerwartete Zeile" && [ "$(cat "$ANKER")" = "$VOR" ]'
echo '{"anker":"x"}' > "$ANKER"; lauf
ok "Stand auf dem Server nicht lesbar: Ende 2, nichts überschrieben, Anzeige nicht prüfbar (Warnung)" '[ $CODE = 2 ] && echo "$AUS" | grep -q "protokoll-anker.json nicht lesbar" && grep -q "^{\"anker\":\"x\"}$" "$ANKER" && h anzeige | grep -q "^warn | nicht prüfbar | "'
lauf bestaetigen
ok "… bestaetigen hält den Stand neu fest" '[ $CODE = 0 ] && grep -q "\"v\":1" "$ANKER"'
lauf unsinn
ok "falscher Aufruf: Ende 2" '[ $CODE = 2 ]'

# ── Zeitabhängiges direkt am Vergleich (deploy/protokoll_pruefen.py) ──
AUS=$(python3 - "$REPO/deploy" <<'PY' 2>&1
import sys, time
sys.path.insert(0, sys.argv[1])
import protokoll_pruefen as p
G = (20000, 4194304, 6)
T0 = int(time.mktime((2026, 11, 30, 12, 0, 0, 0, 0, 0))) - time.timezone        # 30.11.2026 12:00 UTC
e = lambda i, t, kl='S': ('%032x' % i, t, kl)
dok = lambda es: {'n': len(es), 'bytes': 100 * len(es), 'e': list(es)}
ab = lambda doks, kaputt=(), z=0: (G, doks, list(kaputt), z)
nov = [e(i, T0 - 5000 + i) for i in range(5)]
s, prot, text, stand = p.pruefen(None, ab({'protokoll/2026-11': dok(nov), 'protokoll/2026-05': dok([e(90, T0 - 15000000)])}), T0)
assert (s, prot) == ('ok', 1) and stand['dokumente']['protokoll/2026-11']['zu'] is False and stand['dokumente']['protokoll/2026-05']['zu'] is True, (s, text)
# einen Tag später, Monat gewechselt: Einträge bis Monatsende dürfen noch dazukommen, danach ist der Monat zu
T1 = T0 + 86400
nov2 = nov + [e(7, T0 + 3600)]
s, prot, text, stand = p.pruefen(stand, ab({'protokoll/2026-11': dok(nov2), 'protokoll/2026-12': dok([e(20, T1 - 60)]), 'protokoll/2026-05': dok([e(90, T0 - 15000000)])}), T1)
assert (s, prot) == ('ok', 0), text
assert stand['dokumente']['protokoll/2026-11']['zu'] is True and len(stand['dokumente']['protokoll/2026-11']['e']) == 6
assert stand['dokumente']['protokoll/2026-12']['e'] == [], 'letzter Eintrag des laufenden Monats noch fortschreibbar'
T2 = T1 + 86400
s, prot, text, _ = p.pruefen(stand, ab({'protokoll/2026-11': dok(nov2 + [e(8, T1 + 60)]), 'protokoll/2026-12': dok([e(20, T1 - 60)]), 'protokoll/2026-05': dok([e(90, T0 - 15000000)])}), T2)
assert s == 'abweichung' and 'protokoll/2026-11: abgeschlossener Monat verändert' in text, text
# Aufbewahrung abgelaufen: Mai fällt im Dezember aus der Aufbewahrung (laufender Monat minus 6 = Juni) – kein Befund; November darf nicht fehlen
s, prot, text, neu = p.pruefen(stand, ab({'protokoll/2026-11': dok(nov2), 'protokoll/2026-12': dok([e(20, T1 - 60)])}), T2)
assert s == 'ok' and 'protokoll/2026-05' not in neu['dokumente'], text
s, prot, text, neu = p.pruefen(stand, ab({'protokoll/2026-12': dok([e(20, T1 - 60)])}), T2)
assert s == 'abweichung' and 'protokoll/2026-11: Dokument fehlt' in text and 'protokoll/2026-11' in neu['dokumente'], text
# Kürzen: erst Kundenanmeldungen (K), dann Kunden-Passwörter (P), dann der Rest – nur an der Grenze und mit Vermerk
p_k = lambda es: p.pruefen({'v': 1, 't': T0, 'stufe': 'ok', 'dokumente': {'protokoll/2026-11': {'zu': False, 't': T0, 'n': 10, 'bytes': 1000,
        'e': [fp + kl for fp, _, kl in voll]}}}, ((10, 4194304, 6), {'protokoll/2026-11': dok(es)}, [], 0), T0 + 86400)
voll = [e(0, T0 - 900, 'S'), e(1, T0 - 800, 'K'), e(2, T0 - 700, 'P'), e(3, T0 - 600, 'K'), e(4, T0 - 500, 'S')]
V = ('', 0, 'V')
ohne = lambda *weg: [x for i, x in enumerate(voll) if i not in weg]
for weg, stufe in (((1,), 'gekuerzt'), ((1, 3), 'gekuerzt'), ((1, 3, 2), 'gekuerzt'), ((1, 3, 2, 0), 'gekuerzt'),
                   ((3,), 'abweichung'), ((2,), 'abweichung'), ((1, 2), 'abweichung'), ((0,), 'abweichung'), ((1, 3, 0), 'abweichung')):
    s, _, text, _ = p_k(ohne(*weg) + [V])
    assert s == stufe, (weg, s, text)
assert p_k(ohne(1))[0] == 'abweichung', 'ohne Vermerk ist Fehlendes nie ein Kürzen'
assert p_k(ohne(1) + [V, V])[0] == 'abweichung'
# gleiche Einträge (derselbe Vorgang in derselben Sekunde) sind nicht unterscheidbar: kein falscher Alarm
voll = [e(1, T0 - 800, 'K'), e(1, T0 - 800, 'K'), e(4, T0 - 500, 'S')]
assert p_k([voll[1], voll[2], V])[0] == 'gekuerzt' and p_k(voll)[0] == 'ok'
print('gut')
PY
) || true
ok "Vergleich direkt: Monatswechsel, Ablauf der Aufbewahrung, Reihenfolge des Kürzens (K, P, Rest), gleiche Einträge" '[ "$AUS" = gut ]'

echo
echo "bestanden: $PASS · fehlgeschlagen: $FAIL"
[ "$FAIL" = 0 ]
