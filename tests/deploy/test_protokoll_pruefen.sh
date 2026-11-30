#!/bin/sh
# Test von deploy/protokoll-pruefen.sh und deploy/protokoll-pruefen.php (Verkettung des Protokolls und Stand auf dem Server,
# Inhaber 30.11.2026) – mit echtem PHP und einer Kopie der Anwendung in einem Wegwerf-Ordner; der Platzhalter für docker
# führt „compose exec … php“ lokal aus.
# Geprüft: erster Lauf hält den Stand fest (nur für root lesbar), unverändertes Protokoll bleibt in Ordnung (auch mit neuen
# und zusammengefassten Einträgen); gemeldet werden (Ende 1, Eintrag im Protokoll, Status, Ergebnisdatei für root, Stand
# bleibt stehen): geänderter, entfernter, eingeschobener Eintrag, geändert und neu gesiegelt, ganz neu berechnete Kette,
# Einträge von vor der Verkettung geändert oder dazugelegt, abgeschlossener Monat verändert oder gelöscht.
# Angriffe über den Größenvermerk (er liegt in den Daten und ist fälschbar): ein Vermerk erklärt keine Änderung, keine neu
# berechnete Kette und keine Entfernung in einem kleinen Dokument; echte Kürzung an der Grenze gibt einen Hinweis, nie „in
# Ordnung“. „bestaetigen“ schreibt den gesehenen Stand fest – spätere Änderungen daran fallen wieder auf. Ohne Container
# oder mit unerwarteter Antwort bleibt der Stand unverändert (Ende 2).
# Die Verkettung beim Schreiben über die Anwendung prüft tests/e2e/test_protokoll.py (beide Speicherarten).
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
command -v php >/dev/null 2>&1 || { echo "übersprungen: php fehlt"; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
AUS=""; CODE=0; ANKER=""; ERG=""; MONAT=""; VORMONAT=""; VOR=""
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
mkdir -p "$T/i/deploy" "$T/app"
cp -r "$REPO/app/." "$T/app/"; rm -rf "$T/app/data"; mkdir "$T/app/data"
cp "$REPO/deploy/protokoll-pruefen.sh" "$REPO/deploy/protokoll-pruefen.php" "$T/i/deploy/"
printf 'DOMAIN=x\nCOMPOSE_FILE=docker-compose.yml:deploy/anmeldung/docker-compose.anmeldung.yml\n' > "$T/i/.env"
# Platzhalter für docker: „compose exec -T -u www-data <Dienst> php -- <Modus> <Stand>“ lokal ausführen (Skript von der Eingabe)
cat > "$T/docker" <<STUB
#!/bin/sh
echo "docker \$1 \$2 \$3 \$4 \$5 \$6" >> "$T/aufrufe"
[ ! -f "$T/ohne-docker" ] || exit 1
[ ! -f "$T/unsinn" ] || { cat > /dev/null; echo 'ZUSTAND {"anker":"x"}'; exit 0; }
shift 6
exec env WA_APP_DIR="$T/app" "\$@"
STUB
chmod +x "$T/docker"
export DOCKER="$T/docker" WA_APP_DIR="$T/app" AUS CODE ANKER ERG MONAT VORMONAT VOR
# Hilfe: Protokoll von Hand aufbauen und verändern (gleiche Funktionen wie die Anwendung). PP_DOC = anderes Dokument
cat > "$T/hilf.php" <<'PHP'
<?php
const WA_API = true; const WA_CLI = true;
require getenv('WA_APP_DIR') . '/api/lib/laden.php';
$doc = getenv('PP_DOC') ?: 'protokoll/' . gmdate('Y-m');
$log = store_read($doc) ?? [];
$eintrag = fn(int $i, int $alter, string $a = 'draft') => ['t' => gmdate('Y-m-d\TH:i:s\Z', time() - $alter + $i), 'u' => 'admin', 'n' => 'Administrator', 'r' => 'admin', 'ip' => '', 'a' => $a, 's' => 'Eintrag ' . $i];
$siegeln = function (array $l): array { foreach ($l as $i => $e) { if (($e['a'] ?? '') === 'protokoll_groesse') continue; unset($e['h'], $e['p']); $l[$i] = protokoll_siegeln($e, protokoll_vorgaenger($l, $i)); } return $l; };
$n = (int)($argv[2] ?? 0);
switch ($argv[1]) {
    case 'fuellen':   $log = []; for ($i = 0; $i < $n; $i++) $log[] = $eintrag($i, (int)($argv[3] ?? 90000)); $log = $siegeln($log); break;   // $n verkettete Einträge, gut einen Tag alt (oder $argv[3] Sekunden)
    case 'altbestand': $log = []; for ($i = 0; $i < $n; $i++) $log[] = $eintrag($i, 90000); break;                         // ohne Prüfsummen (vor der Verkettung)
    case 'dazu':      for ($i = 0; $i < $n; $i++) $log[] = protokoll_siegeln($eintrag(100 + $i, 70000), protokoll_vorgaenger($log, count($log))); break;
    case 'vorn':      array_unshift($log, $eintrag(-1, 99000)); break;                                   // erfundener Eintrag ohne Prüfsumme an den Anfang
    case 'aendern':   $log[$n]['s'] = 'gefälscht'; break;
    case 'aendern-siegeln': $log[$n]['s'] = 'gefälscht'; $log[$n]['h'] = protokoll_pruefsumme($log[$n]); break;   // nur diesen Eintrag neu gesiegelt
    case 'loeschen':  array_splice($log, $n, 1); break;
    case 'ohne':      array_splice($log, $n, 0, [$eintrag(99, 85000)]); break;                           // eingeschoben, ohne Prüfsumme
    case 'einschieben': array_splice($log, $n, 0, [$eintrag(98, 85000)]); $log = $siegeln($log); break;  // eingeschoben, Kette neu berechnet
    case 'neuketten': $log = $siegeln($log); break;
    case 'vermerk':   $log[] = ['t' => now(), 'u' => 'system', 'n' => 'System', 'r' => '', 'ip' => '', 'a' => 'protokoll_groesse', 'weg' => $n, 's' => str_repeat('x', (int)($argv[3] ?? 0))]; break;   // Größenvermerk, auf Wunsch mit Fülltext
    case 'audit':     audit('security', (string)$argv[2], [], ['username' => 'admin', 'name' => 'Administrator', 'role' => 'admin']); exit(0);
    case 'zusammen':  // fortlaufendes Bearbeiten derselben Person: audit() fasst zum letzten Eintrag zusammen und siegelt ihn neu
        foreach (['a', 'b', 'c'] as $k) audit('draft', 'Entwurf ' . $k, [['k' => $k, 'code' => '', 'name' => 'Artikel', 'f' => 'Preis', 'from' => '1', 'to' => '2']], ['username' => 'admin', 'name' => 'Administrator', 'role' => 'admin'], true);
        exit(0);
    case 'weg':       store_delete($doc); exit(0);
    case 'status':    echo json_encode(store_read('protokoll-pruefung'), JSON_UNESCAPED_UNICODE), "\n", json_encode(array_column($log, 's', 'a'), JSON_UNESCAPED_UNICODE), "\n"; exit(0);
}
store_write($doc, array_values($log));
PHP
h() { php "$T/hilf.php" "$@"; }
lauf() { AUS=$(cd "$T/i" && sh deploy/protokoll-pruefen.sh "$@" 2>&1) && CODE=0 || CODE=$?; }
neu() { h fuellen "${1:-12}"; rm -f "$ANKER"; lauf; }   # frisches Protokoll, Stand festgehalten
ANKER="$T/i/sicherungen/protokoll-anker.json"; ERG="$T/i/sicherungen/protokoll-pruefung.txt"
MONAT=$(date -u +%Y-%m); VORMONAT=$(date -u -d "$(date -u +%Y-%m-15) -1 month" +%Y-%m)
ohnezeit() { sed 's/"t":[^,}]*,//g'; }

# ── Normalbetrieb ──
h fuellen 12
lauf
ok "erster Lauf: keine Abweichung, Stand festgehalten, Aufruf im Dienst app-mitarbeiter als www-data" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "12 Einträge in 1 Monat geprüft, keine Abweichung (erster Lauf: Stand festgehalten)" && grep -q "^docker compose exec -T -u www-data app-mitarbeiter$" "$T/aufrufe"'
ok "Stand und Ergebnis nur für root (600, Ordner 700); Stand nennt Anker, Zahl der festen Einträge und Größenvermerk" \
  '[ "$(stat -c %a "$ANKER")" = 600 ] && [ "$(stat -c %a "$ERG")" = 600 ] && [ "$(stat -c %a "$T/i/sicherungen")" = 700 ] && grep -q "\"protokoll/$MONAT\":{\"t\":[0-9]*,\"fn\":0,\"fd\":\"[0-9a-f]\{64\}\",\"h\":\"[0-9a-f]\{32\}\",\"ht\":[0-9]*,\"n\":12,\"l\":0,\"weg\":0,\"gross\":false}" "$ANKER"'
ok "Ergebnisdatei für root: Zeit, Ende 0 und der Befund; Ausgabe ohne die Zeile ZUSTAND" 'head -1 "$ERG" | grep -q "Z Ende 0$" && grep -q "keine Abweichung" "$ERG" && ! echo "$AUS" | grep -q ZUSTAND'
AUS=$(h status)
ok "Status für die Konfigurationsprüfung: in Ordnung, kein Eintrag im Protokoll" 'echo "$AUS" | head -1 | grep -q "\"ok\":true" && ! echo "$AUS" | grep -q protokoll_pruefung'
VOR=$(ohnezeit < "$ANKER")
h audit "frischer Eintrag"; h zusammen
lauf
ok "neue Einträge, der letzte dreimal zusammengefasst (jünger als eine Stunde): in Ordnung, Anker bleibt beim letzten festen Eintrag" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "14 Einträge" && [ "$(ohnezeit < "$ANKER")" = "$VOR" ]'
# Ein Tag später: der letzte Lauf liegt zwei Tage zurück (Zeit im Stand zurückgestellt), seitdem kamen drei Einträge dazu
h fuellen 12 250000; rm -f "$ANKER"; lauf
sed -i "s/\"t\":[0-9]*,\"fn\"/\"t\":$(($(date +%s) - 172800)),\"fn\"/" "$ANKER"
h dazu 3
lauf
ok "Einträge seit dem letzten Lauf, inzwischen fest: in Ordnung, Zahl im Stand wächst, Anker wandert" '[ $CODE = 0 ] && grep -q "\"n\":15," "$ANKER" && [ "$(ohnezeit < "$ANKER" | sed "s/\"ht\":[0-9]*//")" != "$(echo "$VOR" | sed "s/\"ht\":[0-9]*//")" ]'
h dazu 2
lauf
ok "nachträglich eingeschobene Einträge mit alter Zeit (älter als der letzte Lauf): gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "2 Einträge nachträglich eingeschoben"'

# ── Abweichungen ──
neu; h aendern 3; VOR=$(ohnezeit < "$ANKER")
lauf
ok "geänderter Eintrag: Abweichung, Ende 1" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: 1 Eintrag nachträglich geändert" && echo "$AUS" | grep -q "bestaetigen"'
ok "… der Stand bleibt stehen, Ergebnisdatei für root nennt Ende 1" '[ "$(ohnezeit < "$ANKER")" = "$VOR" ] && head -1 "$ERG" | grep -q "Ende 1$" && grep -q "nachträglich geändert" "$ERG"'
AUS=$(h status)
ok "… Status nicht in Ordnung und ein Eintrag im Protokoll (löst die Benachrichtigung Sicherheitsereignisse aus)" \
  'echo "$AUS" | head -1 | grep -q "\"ok\":false" && echo "$AUS" | tail -1 | grep -q "\"protokoll_pruefung\":\"Protokoll-Prüfung: 1 Monatsdokument mit Abweichung"'
lauf
ok "… bleibt gemeldet, bis bestätigt (der Eintrag der Prüfung selbst stört nicht)" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag nachträglich geändert" && ! echo "$AUS" | grep -q "ohne Prüfsumme\|eingeschoben\|unterbrochen"'
neu; h loeschen 4; lauf
ok "entfernter Eintrag (ohne Größenvermerk): gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag entfernt – kein Größenvermerk"'
neu; h ohne 6; lauf
ok "eingeschobener Eintrag ohne Prüfsumme" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag ohne Prüfsumme mitten in der Kette"'
neu; h aendern-siegeln 3; lauf
ok "geändert und neu gesiegelt (Prüfsumme passt wieder): die Kette ist dahinter unterbrochen, ohne dass etwas fehlt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "an 1 Stelle unterbrochen, ohne dass dort Einträge fehlen" && ! echo "$AUS" | grep -q "Prüfsumme passt nicht"'
neu; h einschieben 5; lauf
ok "eingeschoben und ganze Kette neu berechnet: Zahl und Anker verraten es" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag nachträglich eingeschoben" && echo "$AUS" | grep -q "die Kette wurde neu berechnet"'
neu; h aendern 3; h neuketten; lauf
ok "geändert und ganze Kette neu berechnet (jede Prüfsumme stimmt): der verankerte Eintrag fehlt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "der verankerte Eintrag fehlt, ältere Einträge sind aber noch da – die Kette wurde neu berechnet"'
neu; h vorn; lauf
ok "erfundener Eintrag ohne Prüfsumme an den Anfang gelegt: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "ohne Prüfsumme mitten in der Kette"'
h weg; lauf
ok "laufendes Monatsdokument gelöscht: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: das Monatsdokument fehlt"'

# ── Einträge von vor der Verkettung und abgeschlossene Monate ──
h altbestand 5; h dazu 4; rm -f "$ANKER"; lauf
ok "Altbestand ohne Prüfsummen am Anfang: festgeschrieben (fn 5), Kette dahinter geprüft" '[ $CODE = 0 ] && grep -q "\"fn\":5,.*\"n\":4," "$ANKER"'
h aendern 2; lauf
ok "… geänderter Eintrag im Altbestand: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "festgeschriebene Einträge am Anfang geändert, entfernt oder eingeschoben"'
h altbestand 5; h dazu 4; rm -f "$ANKER"; lauf; h vorn; lauf
ok "… dazugelegter Eintrag im Altbestand: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "festgeschriebene Einträge am Anfang"'
h weg; rm -f "$ANKER"
PP_DOC="protokoll/$VORMONAT" h altbestand 6; lauf
ok "abgeschlossener Monat (hier nur Altbestand): als Ganzes festgehalten" '[ $CODE = 0 ] && grep -q "\"protokoll/$VORMONAT\":{\"zu\":\"[0-9a-f]\{64\}\"}" "$ANKER"'
PP_DOC="protokoll/$VORMONAT" h aendern 1; lauf
ok "… nachträglich verändert: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: abgeschlossener Monat nachträglich verändert"'
PP_DOC="protokoll/$VORMONAT" h weg; lauf
ok "… ganz gelöscht: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$VORMONAT: das Monatsdokument fehlt"'
rm -f "$ANKER"; h weg

# ── Der Größenvermerk liegt in den Daten: er ist kein Beleg ──
neu; h aendern-siegeln 3; h vermerk 1 2300000; lauf
ok "Änderung mit gefälschtem Größenvermerk (Dokument auf über 2 MiB aufgefüllt): bleibt Abweichung" '[ $CODE = 1 ] && echo "$AUS" | grep -q "unterbrochen, ohne dass dort Einträge fehlen"'
neu; h aendern 3; h loeschen 5; h neuketten; h vermerk 1 2300000; lauf
ok "neu berechnete Kette mit gefälschtem Größenvermerk: bleibt Abweichung (ältere Einträge sind noch da)" '[ $CODE = 1 ] && echo "$AUS" | grep -q "die Kette wurde neu berechnet"'
neu; h loeschen 4; h vermerk 1; lauf
ok "Eintrag entfernt und Größenvermerk dazu, Dokument aber weit unter der Grenze: Abweichung" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag entfernt, obwohl das Dokument weit unter der Größengrenze liegt"'
neu; h loeschen 4; h loeschen 6; h vermerk 1 2300000; lauf
ok "mehr entfernt, als der Größenvermerk nennt: Abweichung" '[ $CODE = 1 ] && echo "$AUS" | grep -q "2 Einträge entfernt (der Größenvermerk erklärt nur 1)"'
neu 10010; h loeschen 4; h loeschen 9; h vermerk 2; lauf
ok "Kürzung an der Grenze (über 10000 Einträge, Vermerk passt): Hinweis, Ende 0 – aber nie in Ordnung" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "Einträge wegen der Größe entfernt: protokoll/$MONAT: 2 Einträge entfernt – laut Größenvermerk" && grep -q "\"n\":10008,\"l\":2,\"weg\":2,\"gross\":true" "$ANKER"'
AUS=$(h status)
ok "… Status mit Hinweis (Warnung in der Konfigurationsprüfung) und Eintrag im Protokoll" 'echo "$AUS" | head -1 | grep -q "\"ok\":true" && echo "$AUS" | head -1 | grep -q "\"hinweise\":\[\"protokoll" && echo "$AUS" | tail -1 | grep -q "protokoll_pruefung"'
lauf
ok "… am nächsten Lauf ohne neue Kürzung wieder ohne Hinweis" '[ $CODE = 0 ] && echo "$AUS" | grep -q "keine Abweichung"'

# ── bestaetigen ──
h fuellen 6; h ohne 6; h ohne 7; h dazu 4; rm -f "$ANKER"; lauf   # wie nach einem Rückfall: Kette, zwei Einträge der Vorversion, Kette
ok "wie nach einem Rückfall auf die Vorversion: Einträge ohne Prüfsumme gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "2 Einträge ohne Prüfsumme mitten in der Kette"'
lauf bestaetigen
ok "bestaetigen: hingenommen (Ende 0), alles Feste festgeschrieben, Eintrag im Protokoll" '[ $CODE = 0 ] && echo "$AUS" | grep -q "bestätigt und festgeschrieben" && grep -q "\"fn\":12," "$ANKER" && h status | tail -1 | grep -q "bestätigt und festgeschrieben"'
lauf
ok "danach keine Abweichung mehr" '[ $CODE = 0 ] && echo "$AUS" | grep -q "keine Abweichung"'
h aendern 6; lauf   # (nicht „löschen und neu einschieben“: in derselben Sekunde entstünde derselbe Eintrag)
ok "… bis sich am Bestätigten etwas ändert (bestätigter Eintrag verändert): wieder gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "festgeschriebene Einträge am Anfang"'
neu; h aendern 3; h neuketten; lauf; lauf bestaetigen
ok "bestaetigen nach neu berechneter Kette: hinterlässt ebenfalls einen Eintrag im Protokoll" '[ $CODE = 0 ] && h status | tail -1 | grep -q "bestätigt und festgeschrieben"'

# ── Störungen ──
neu 5; VOR=$(cat "$ANKER")
touch "$T/ohne-docker"; lauf
ok "Container nicht erreichbar: Ende 2, Stand unverändert, Ergebnisdatei nennt es" '[ $CODE = 2 ] && echo "$AUS" | grep -q "nicht möglich" && [ "$(cat "$ANKER")" = "$VOR" ] && head -1 "$ERG" | grep -q "Ende 2$"'
rm "$T/ohne-docker"; touch "$T/unsinn"; lauf
ok "unerwartete Antwort aus dem Container: Ende 2, Stand unverändert" '[ $CODE = 2 ] && [ "$(cat "$ANKER")" = "$VOR" ]'
rm "$T/unsinn"
lauf etwas
ok "unbekannter Aufruf: Ende 2" '[ $CODE = 2 ] && echo "$AUS" | grep -q "pruefen|bestaetigen"'
echo "Protokoll-Prüfung: $PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
