#!/bin/sh
# Container-Updates ohne Klick (Entscheidung des Inhabers 28.12.2026): führt den täglichen Pull Request „Sicherheitsupdates“ selbst
# zusammen, sobald seine CI vollständig grün ist. Aufruf nur aus .github/workflows/sicherheitsupdates.yml:
#
#   sh .github/scripts/updates-zusammenfuehren.sh <Nummer>
#
# Zusammengeführt wird nur, was dieser Lauf selbst angelegt hat (Branch plattform/sicherheitsupdates-…, dieses Repository, Ziel main) und
# was sich von main allein in Image-Digests unterscheidet (deploy/nur_images.py aus main, nicht aus dem Pull Request). Der Server
# prüft dasselbe vor dem Einspielen noch einmal selbst. Den Branchschutz umgeht hier nichts: Die Pflicht-Prüfungen gelten auch so.
# Ende 0: zusammengeführt oder main ist weiter (morgen kommt ein neuer), 1: Abbruch, der Lauf wird rot und GitHub meldet es.
# Umgebung: GITHUB_REPOSITORY, GH_TOKEN (nur Lesen), UPDATE_TOKEN (nur zum Zusammenführen), WARTEN (Sekunden, 5400), TAKT
# (Sekunden, 30). Mit dem GITHUB_TOKEN zusammengeführt, liefe danach auf main keine CI (GitHub löst damit nichts aus). Test: tests/deploy/test_updates_zusammenfuehren.sh.
set -eu
REPO=${GITHUB_REPOSITORY:?}
NR=${1:?Nummer des Pull Requests}
fehler() { echo "::error::$1"; exit 1; }
feld() { printf '%s' "$PR" | jq -r "$1"; }

PR=$(gh api "repos/${REPO}/pulls/${NR}")
KOPF=$(feld .head.sha)
[ "$(feld .state)" = open ] || { echo "Pull Request #${NR} ist nicht mehr offen."; exit 0; }
case "$(feld .head.ref)" in plattform/sicherheitsupdates-*) ;; *) fehler "Pull Request #${NR} kommt nicht von diesem Lauf." ;; esac
[ "$(feld .head.repo.full_name)" = "$REPO" ] && [ "$(feld .base.ref)" = main ] || fehler "Pull Request #${NR} kommt aus einem anderen Repository oder zielt nicht auf main."

git fetch -q origin main "$KOPF"
IMAGES=$(python3 deploy/nur_images.py "$(git merge-base origin/main "$KOPF")" "$KOPF") || fehler "Pull Request #${NR} ändert mehr als Image-Digests: ${IMAGES}"
echo "$IMAGES"

BIS=$(( $(date +%s) + ${WARTEN:-5400} ))
while :; do
  # neuester CI-Lauf genau dieses Commits
  LAUF=$(gh api "repos/${REPO}/actions/workflows/ci.yml/runs?head_sha=${KOPF}&event=pull_request&per_page=20" \
    | jq -r '[.workflow_runs[]] | sort_by(.created_at) | last | "\(.status // "fehlt") \(.conclusion // "-")"')
  case "$LAUF" in
    "completed success") break ;;
    "completed action_required") fehler "Die CI von #${NR} wartet auf eine Freigabe (Approve workflows to run) – der Schlüssel UPDATE_TOKEN fehlt oder ist abgelaufen (docs/entwickler/08-betrieb.md)." ;;
    completed*) fehler "Die CI von #${NR} ist nicht grün (${LAUF#completed }) – nichts zusammengeführt." ;;
  esac
  [ "$(date +%s)" -lt "$BIS" ] || fehler "Die CI von #${NR} ist nicht rechtzeitig fertig geworden (${LAUF})."
  sleep "${TAKT:-30}"
done

# sha: Kam inzwischen ein weiterer Commit dazu, lehnt GitHub ab
if ERGEBNIS=$(GH_TOKEN=${UPDATE_TOKEN:?} gh api -X PUT "repos/${REPO}/pulls/${NR}/merge" -f merge_method=merge -f sha="$KOPF" 2>&1); then
  echo "Zusammengeführt: #${NR}. Der Server spielt es in der nächsten Nacht ein (deploy/server-updates.sh)."
elif git fetch -q origin main && ! git merge-base --is-ancestor origin/main "$KOPF"; then
  echo "::notice::main ist inzwischen weiter, #${NR} bleibt offen. Der nächste Lauf legt einen neuen Pull Request an."
else
  fehler "Zusammenführen von #${NR} abgelehnt: ${ERGEBNIS}"
fi
