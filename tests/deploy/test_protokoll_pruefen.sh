#!/bin/sh
# Test von deploy/protokoll-pruefen.sh und deploy/protokoll-pruefen.php (Verkettung des Protokolls und Anker auf dem Server,
# Inhaber 30.11.2026) – mit echtem PHP und einer Kopie der Anwendung in einem Wegwerf-Ordner; der Platzhalter für docker
# führt „compose exec … php“ lokal aus. Geprüft: erster Lauf setzt den Anker (nur für root lesbar), unveränderte Kette bleibt
# in Ordnung; geänderter, entfernter und eingeschobener Eintrag, neu berechnete Kette (fehlender Anker) und fehlendes
# Monatsdokument werden gemeldet (Ende 1, Eintrag im Protokoll, Status für die Konfigurationsprüfung, Anker bleibt stehen);
# „bestaetigen“ nimmt eine Abweichung hin; Kürzung wegen der Größe erklärt Lücken nur an der Grenze; ohne Container bleibt
# der Anker unverändert (Ende 2). Die Verkettung beim Schreiben über die Anwendung prüft tests/e2e/test_protokoll.py
# (beide Speicherarten).
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
command -v php >/dev/null 2>&1 || { echo "übersprungen: php fehlt"; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
AUS=""; CODE=0; ANKER=""; MONAT=""; ERSTER=""; VOR=""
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
export DOCKER="$T/docker" WA_APP_DIR="$T/app" AUS CODE ANKER MONAT ERSTER VOR
# Hilfe: Protokoll des laufenden Monats von Hand aufbauen und verändern (gleiche Funktionen wie die Anwendung)
cat > "$T/hilf.php" <<'PHP'
<?php
const WA_API = true; const WA_CLI = true;
require getenv('WA_APP_DIR') . '/api/lib/laden.php';
$doc = 'protokoll/' . gmdate('Y-m');
$log = store_read($doc) ?? [];
$eintrag = fn(int $i, int $alter) => ['t' => gmdate('Y-m-d\TH:i:s\Z', time() - $alter + $i), 'u' => 'admin', 'n' => 'Administrator', 'r' => 'admin', 'ip' => '', 'a' => 'draft', 's' => 'Eintrag ' . $i];
switch ($argv[1]) {
    case 'fuellen':   $log = []; for ($i = 0; $i < (int)$argv[2]; $i++) $log[] = protokoll_siegeln($eintrag($i, 7200), protokoll_vorgaenger($log, count($log))); break;
    case 'alt':       array_unshift($log, $eintrag(-1, 9000)); break;                                   // Eintrag von vor der Verkettung
    case 'aendern':   $log[(int)$argv[2]]['s'] = 'gefälscht'; break;
    case 'loeschen':  array_splice($log, (int)$argv[2], 1); break;
    case 'ohne':      array_splice($log, (int)$argv[2], 0, [$eintrag(99, 7000)]); break;                 // eingeschoben, ohne Prüfsumme
    case 'neuketten': foreach ($log as $i => $e) { unset($e['h'], $e['p']); $log[$i] = protokoll_siegeln($e, protokoll_vorgaenger($log, $i)); } break;
    case 'audit':     audit('security', (string)$argv[2], [], ['username' => 'admin', 'name' => 'Administrator', 'role' => 'admin']); exit(0);
    case 'weg':       store_delete($doc); exit(0);
    case 'zusammen':  // fortlaufendes Bearbeiten derselben Person: audit() fasst zum letzten Eintrag zusammen und siegelt ihn neu
        foreach (['a', 'b', 'c'] as $k) audit('draft', 'Entwurf ' . $k, [['k' => $k, 'code' => '', 'name' => 'Artikel', 'f' => 'Preis', 'from' => '1', 'to' => '2']], ['username' => 'admin', 'name' => 'Administrator', 'role' => 'admin'], true);
        exit(0);
    case 'status':    echo json_encode(store_read('protokoll-pruefung'), JSON_UNESCAPED_UNICODE), "\n", json_encode(array_column($log, 's', 'a'), JSON_UNESCAPED_UNICODE), "\n"; exit(0);
    case 'kette':     $r = protokoll_pruefen($log); unset($r['marken']); echo json_encode($r), "\n"; exit(0);
    case 'kuerzung':  // Größenvermerk und eine Lücke: einmal klein, einmal an der Grenze der Einträge
        foreach ([50, (int)(PROTOKOLL_EINTRAEGE_MAX / 2) + 10] as $n) {
            $l = []; for ($i = 0; $i < $n; $i++) $l[] = protokoll_siegeln($eintrag($i, 90000), protokoll_vorgaenger($l, count($l)));
            array_splice($l, 3, 2, [['t' => now(), 'u' => 'system', 'a' => 'protokoll_groesse', 'weg' => 2, 's' => 'x']]);
            $r = protokoll_pruefen($l); echo $n, ':', json_encode([$r['luecken'], $r['gekuerzt'], $r['kuerzung'], $r['veraendert'], $r['eintraege']]), "\n";
        }
        exit(0);
}
store_write($doc, array_values($log));
PHP
h() { php "$T/hilf.php" "$@"; }
lauf() { AUS=$(cd "$T/i" && sh deploy/protokoll-pruefen.sh "$@" 2>&1) && CODE=0 || CODE=$?; }
ANKER="$T/i/sicherungen/protokoll-anker.json"
MONAT=$(date -u +%Y-%m)

h fuellen 12
lauf
ok "erster Lauf: in Ordnung, Anker gesetzt, Aufruf im Dienst app-mitarbeiter als www-data" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "12 von 12 Einträgen in 1 Monat verkettet, keine Abweichung (erster Lauf: Anker gesetzt)" && grep -q "^docker compose exec -T -u www-data app-mitarbeiter$" "$T/aufrufe"'
ok "Anker: sicherungen/protokoll-anker.json, nur für root (600, Ordner 700), mit der Prüfsumme des letzten Eintrags" \
  '[ "$(stat -c %a "$ANKER")" = 600 ] && [ "$(stat -c %a "$T/i/sicherungen")" = 700 ] && grep -q "\"anker\":{\"protokoll/$MONAT\":\"[0-9a-f]\{32\}\"},\"bestaetigt\":{}}" "$ANKER"'
ok "Ausgabe ohne die Zeile für den Server (ZUSTAND)" '! echo "$AUS" | grep -q ZUSTAND'
ERSTER=$(cat "$ANKER")
AUS=$(h status)
ok "Status für die Konfigurationsprüfung: in Ordnung, kein Eintrag im Protokoll" 'echo "$AUS" | head -1 | grep -q "\"ok\":true" && ! echo "$AUS" | grep -q protokoll_pruefung'
h audit "frischer Eintrag"
lauf
ok "neuer, noch änderbarer Eintrag (jünger als 30 Minuten): in Ordnung, Anker bleibt beim letzten festen Eintrag" \
  '[ $CODE = 0 ] && echo "$AUS" | grep -q "13 von 13" && [ "$(sed "s/\"t\":\"[^\"]*\",//" "$ANKER")" = "$(echo "$ERSTER" | sed "s/\"t\":\"[^\"]*\",//")" ]'
h zusammen
AUS=$(h kette)
ok "Zusammenfassen fortlaufender Bearbeitung: ein Eintrag statt drei, neu gesiegelt, Kette gültig" 'echo "$AUS" | grep -q "\"eintraege\":14,\"verkettet\":14,\"alt\":0,\"ohne\":0,\"veraendert\":0,\"luecken\":0"'
h alt
lauf
ok "Einträge von vor der Verkettung am Anfang: in Ordnung (14 von 15 verkettet)" '[ $CODE = 0 ] && echo "$AUS" | grep -q "14 von 15 Einträgen"'

h aendern 3
lauf
ok "geänderter Eintrag: Abweichung, Ende 1" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: 1 Eintrag nachträglich geändert" && echo "$AUS" | grep -q "bestaetigen"'
AUS=$(h status)
ok "… Status nicht in Ordnung und ein Eintrag im Protokoll (löst die Benachrichtigung Sicherheitsereignisse aus)" \
  'echo "$AUS" | head -1 | grep -q "\"ok\":false" && echo "$AUS" | tail -1 | grep -q "\"protokoll_pruefung\":\"Protokoll-Prüfung: 1 Monatsdokument mit Abweichung"'
lauf
ok "… bleibt gemeldet, bis bestätigt (der Eintrag der Prüfung selbst ist verkettet und stört nicht)" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag nachträglich geändert" && ! echo "$AUS" | grep -q "ohne Prüfsumme\|fehlen"'
lauf bestaetigen
ok "bestaetigen: hingenommen, Ende 0, im Anker vermerkt" '[ $CODE = 0 ] && echo "$AUS" | grep -q "Stand bestätigt" && grep -q "\"bestaetigt\":{\"protokoll/$MONAT\":{\"veraendert\":1,\"ohne\":0,\"luecken\":0}}" "$ANKER"'
lauf
ok "danach wieder in Ordnung – bis etwas Neues abweicht" '[ $CODE = 0 ]'
h aendern 5
lauf
ok "zweiter geänderter Eintrag: nur der neue wird gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q ": 1 Eintrag nachträglich geändert"'

h fuellen 12; rm -f "$ANKER"; lauf
h loeschen 4
lauf
ok "entfernter Eintrag: Lücke in der Kette" '[ $CODE = 1 ] && echo "$AUS" | grep -q "an 1 Stelle fehlen Einträge"'
h fuellen 12; rm -f "$ANKER"; lauf
h ohne 6
lauf
ok "eingeschobener Eintrag ohne Prüfsumme" '[ $CODE = 1 ] && echo "$AUS" | grep -q "1 Eintrag ohne Prüfsumme mitten in der Kette"'
h fuellen 12; rm -f "$ANKER"; lauf
VOR=$(cat "$ANKER")
h loeschen 11; h neuketten
AUS=$(h kette)
ok "neu berechnete Kette sieht für sich genommen gültig aus" 'echo "$AUS" | grep -q "\"veraendert\":0,\"luecken\":0"'
lauf
ok "… fällt aber gegen den Anker auf: der verankerte Eintrag fehlt" '[ $CODE = 1 ] && echo "$AUS" | grep -q "der verankerte Eintrag fehlt"'
ok "… und der alte Anker bleibt stehen (Meldung bis zur Bestätigung)" '[ "$(sed "s/\"t\":\"[^\"]*\",//" "$ANKER")" = "$(echo "$VOR" | sed "s/\"t\":\"[^\"]*\",//")" ]'
h weg
lauf
ok "Monatsdokument entfernt: gemeldet" '[ $CODE = 1 ] && echo "$AUS" | grep -q "protokoll/$MONAT: das Monatsdokument fehlt"'

AUS=$(h kuerzung)
ok "Kürzung wegen der Größe: erklärt die Lücke nur in einem Dokument an der Grenze; der Vermerk gehört nicht zur Kette" \
  'echo "$AUS" | grep -qx "50:\[1,2,false,0,48\]" && echo "$AUS" | grep -qx "10010:\[1,2,true,0,10008\]"'

h fuellen 5; rm -f "$ANKER"; lauf; VOR=$(cat "$ANKER")
touch "$T/ohne-docker"; lauf
ok "Container nicht erreichbar: Ende 2, Anker unverändert" '[ $CODE = 2 ] && echo "$AUS" | grep -q "nicht möglich" && [ "$(cat "$ANKER")" = "$VOR" ]'
rm "$T/ohne-docker"; touch "$T/unsinn"; lauf
ok "unerwartete Antwort aus dem Container: Ende 2, Anker unverändert" '[ $CODE = 2 ] && [ "$(cat "$ANKER")" = "$VOR" ]'
rm "$T/unsinn"
lauf etwas
ok "unbekannter Aufruf: Ende 2" '[ $CODE = 2 ] && echo "$AUS" | grep -q "pruefen|bestaetigen"'
echo "Protokoll-Prüfung: $PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
