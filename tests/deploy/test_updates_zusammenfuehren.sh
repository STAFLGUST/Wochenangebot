#!/bin/sh
# Test von .github/scripts/updates-zusammenfuehren.sh (Container-Updates ohne Klick): echtes Git mit eigenem „origin“, Ersatz für gh.
# Geprüft: führt nur den eigenen Pull Request zusammen, nur bei reinem Digest-Wechsel, nur mit grüner CI für genau diesen Commit,
# mit dem eigenen Schlüssel; wartet auf eine laufende CI; ist main weiter, bleibt er ohne Fehler offen.
set -eu
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'rm -rf "${T:?}"' EXIT
PASS=0; FAIL=0; export AUS="" CODE=0
ok() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS $1"; else FAIL=$((FAIL + 1)); echo "FAIL $1"; echo "$AUS" | sed 's/^/    /'; fi; }
g() { git -C "$T/r" -c user.name=t -c user.email=t@t "$@"; }

A=$(printf 'a%.0s' $(seq 64)); B=$(printf 'b%.0s' $(seq 64))
git init -q --bare -b main "$T/origin.git"; git clone -q "$T/origin.git" "$T/r" 2>/dev/null
g switch -q -C main; mkdir -p "$T/r/deploy" "$T/bin"; cp "$REPO/deploy/nur_images.py" "$T/r/deploy/"
echo "image: php:8.3-apache@sha256:$A" > "$T/r/docker-compose.yml"; echo '<?php echo 1;' > "$T/r/index.php"
g add -A; g commit -qm A; g push -q origin main
zweig() { g switch -q -C "$1" main; sed -i "s/$A/$B/" "$T/r/docker-compose.yml"; [ -z "${2:-}" ] || echo "$2" >> "$T/r/index.php"; g commit -qam "$1"; g push -q -f origin "$1"; g rev-parse HEAD; g switch -q main; }
GUT=$(zweig plattform/sicherheitsupdates-2026-12-29-1841 | tail -1)
CODEPR=$(zweig plattform/sicherheitsupdates-2026-12-30-1841 'echo 2;' | tail -1)

# gh-Ersatz: Pull Request und CI-Läufe aus Dateien (ci-1, ci-2 … je Abfrage, die letzte gilt weiter), schreibt das Zusammenführen mit
cat > "$T/bin/gh" <<STUB
#!/bin/sh
case "\$*" in
  *"-X PUT"*) echo "\$GH_TOKEN \$*" >> "$T/merge"; [ ! -f "$T/merge-fehler" ] || { echo "Head branch is out of date"; exit 1; }; echo '{"merged":true}' ;;
  *actions/workflows/ci.yml/runs*) echo "\$*" >> "$T/ci-abfragen"; n=\$(wc -l < "$T/ci-abfragen"); [ -f "$T/ci-\$n" ] || n=\$(ls "$T" | sed -n 's/^ci-\([0-9]*\)\$/\1/p' | sort -n | tail -1); cat "$T/ci-\$n" ;;
  *pulls/*) cat "$T/pr" ;;
  *) echo "unerwartet: gh \$*" >&2; exit 9 ;;
esac
STUB
chmod +x "$T/bin/gh"
pr() { printf '{"state":"%s","head":{"sha":"%s","ref":"%s","repo":{"full_name":"%s"}},"base":{"ref":"%s"}}' "${3:-open}" "$1" "$2" "${4:-x/y}" "${5:-main}" > "$T/pr"; }
ci() { rm -f "$T"/ci-[0-9]*; n=0; for z in "$@"; do n=$((n + 1)); printf '{"workflow_runs":[{"created_at":"2026-12-29T19:00:00Z","status":"%s","conclusion":"%s"},{"created_at":"2026-12-29T18:00:00Z","status":"completed","conclusion":"cancelled"}]}' "${z%% *}" "${z#* }" > "$T/ci-$n"; done; }
lauf() {
  rm -f "$T/merge" "$T/ci-abfragen"
  AUS=$(cd "$T/r" && PATH="$T/bin:$PATH" GITHUB_REPOSITORY=x/y GH_TOKEN=lesen UPDATE_TOKEN=eigener WARTEN="${WARTEN_TEST:-20}" TAKT=0 sh "$REPO/.github/scripts/updates-zusammenfuehren.sh" 7 2>&1) && CODE=0 || CODE=$?
}
S=plattform/sicherheitsupdates-2026-12-29-1841; export GUT CODEPR

pr "$GUT" $S; ci "queued -" "in_progress -" "completed success"; lauf
ok "nur Digests, CI wird grün: wartet und führt genau diesen Commit mit dem eigenen Schlüssel zusammen" \
  '[ $CODE = 0 ] && grep -qx "eigener api -X PUT repos/x/y/pulls/7/merge -f merge_method=merge -f sha=$GUT" "$T/merge" && [ "$(wc -l < "$T/ci-abfragen")" = 3 ] && grep -q "head_sha=$GUT" "$T/ci-abfragen"'
ci "completed failure"; lauf
ok "CI rot: nichts zusammengeführt, Lauf wird rot" '[ $CODE = 1 ] && [ ! -e "$T/merge" ] && echo "$AUS" | grep -q "nicht grün (failure)"'
ci "completed action_required"; lauf
ok "CI wartet auf Freigabe (Schlüssel fehlt oder abgelaufen): sagt es" '[ $CODE = 1 ] && [ ! -e "$T/merge" ] && echo "$AUS" | grep -q "UPDATE_TOKEN fehlt oder ist abgelaufen"'
ci "in_progress -"; WARTEN_TEST=0 lauf
ok "CI wird nicht fertig: Abbruch nach der Frist" '[ $CODE = 1 ] && [ ! -e "$T/merge" ] && echo "$AUS" | grep -q "nicht rechtzeitig"'
ci "completed success"; pr "$CODEPR" $S; lauf
ok "zusätzlich Programmcode: nie, auch mit grüner CI" '[ $CODE = 1 ] && [ ! -e "$T/merge" ] && echo "$AUS" | grep -q "mehr als Image-Digests"'
pr "$GUT" agent/fremd/thema; lauf; ok "fremder Branch: nie" '[ $CODE = 1 ] && [ ! -e "$T/merge" ]'
pr "$GUT" $S open fremd/y; lauf; ok "Pull Request aus einem fremden Repository: nie" '[ $CODE = 1 ] && [ ! -e "$T/merge" ]'
pr "$GUT" $S open x/y entwicklung; lauf; ok "anderes Ziel als main: nie" '[ $CODE = 1 ] && [ ! -e "$T/merge" ]'
pr "$GUT" $S closed; lauf; ok "schon geschlossen: nichts zu tun, kein Fehler" '[ $CODE = 0 ] && [ ! -e "$T/merge" ]'
pr "$GUT" $S; touch "$T/merge-fehler"; lauf
ok "Zusammenführen abgelehnt, main unverändert: Fehler mit Grund" '[ $CODE = 1 ] && echo "$AUS" | grep -q "abgelehnt: Head branch is out of date"'
echo '<?php echo 3;' > "$T/r/index.php"; g commit -qam weiter; g push -q origin main; lauf
ok "main ist inzwischen weiter: bleibt offen, kein Fehler" '[ $CODE = 0 ] && echo "$AUS" | grep -q "main ist inzwischen weiter"'

echo "$PASS bestanden, $FAIL fehlgeschlagen"
[ "$FAIL" = 0 ]
