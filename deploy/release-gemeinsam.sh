#!/bin/sh
# Gemeinsames der Skripte, die den Stand wechseln (freigabe-einspielen.sh, release-zurueck.sh, aktualisieren.sh): Sperre, Vermerk
# des laufenden Wechsels, Status und welche Container ein Codewechsel betrifft. Nur einbinden (im Installationsordner), nicht aufrufen.
#
# .release-sperre  flock: nie wechseln zwei Skripte gleichzeitig den Stand, auch nicht während daten-trennen.sh oder
#                  datenbank-umschalten.sh die Anwendung angehalten hat
# .release-laeuft  Vermerk „<alt> <neu> <vor|zurueck> <Image 0|1> <Release-Lauf>“, vom Codewechsel bis zum geprüften Ende. Findet ihn
#                  ein späterer Lauf vor, brach der Wechsel ab (Neustart, Stromausfall, Docker-Fehler) und wird wiederholt:
#                  „vor“ = <neu> einspielen und prüfen, „zurueck“ = Rückfall auf <alt>. Jeder Schritt verträgt die Wiederholung.
# Beide nur root. Ältere Stände kennen sie nicht und lassen sie liegen (vermerk_lesen verwirft Überholtes). Der Vermerk wird vom
# Skript des anderen Stands gelesen: Felder nur hinten ergänzen.
VERMERK=.release-laeuft
COMPOSE=${WA_COMPOSE:-docker compose}
ANMELDUNG_COMPOSE=deploy/anmeldung/docker-compose.anmeldung.yml
envwert() { sed -n "s/^$1=//p" .env 2>/dev/null | head -1 | tr -d '"'"'"' '; }
anmeldung_aktiv() { envwert COMPOSE_FILE | grep -qF "$ANMELDUNG_COMPOSE"; }
# Kennt der ausgecheckte Stand den Dienst der Ergänzungsdatei? Vor ADR-007 gab es nur den Container „app“
dienst_da() { anmeldung_aktiv && grep -q "^  $1:" "$ANMELDUNG_COMPOSE" 2>/dev/null; }

sperren() { exec 8>.release-sperre; flock "$@" 8; }   # -n oder -w <Sekunden>; hält bis zum Ende des Skripts

vermerken() { # alt neu vor|zurueck image(0|1) [lauf]; sicher auf der Platte, bevor sich etwas ändert (Stromausfall)
  printf '%s %s %s %s %s\n' "$1" "$2" "$3" "$4" "${5:-}" > "$VERMERK.tmp" && sync "$VERMERK.tmp" && mv -f "$VERMERK.tmp" "$VERMERK" && sync .
}
vermerk_lesen() { # nur unter der Sperre; setzt V_ALT V_NEU V_RICHTUNG V_BILD V_LAUF; 1 = nichts nachzuholen
  [ -f "$VERMERK" ] || return 1
  # shellcheck disable=SC2034  # die übrigen Felder lesen die einbindenden Skripte
  read -r V_ALT V_NEU V_RICHTUNG V_BILD V_LAUF < "$VERMERK" || true
  # Überholt, wenn inzwischen ein älteres Skript weitergearbeitet hat: anderer Stand aktiv, oder .release-vorher ist jünger
  # (ein Release wurde danach erfolgreich abgeschlossen)
  if grep -qxE '[0-9a-f]{40} [0-9a-f]{40} (vor|zurueck) [01] [0-9]*' "$VERMERK" && [ -z "$(find .release-vorher -newer "$VERMERK" 2>/dev/null)" ]; then
    case "$(git rev-parse HEAD)" in
      "$V_ALT"|"$V_NEU") rm -f .git/index.lock; return 0 ;;   # Rest eines hart abgebrochenen git reset, sonst scheitert jeder weitere
    esac
  fi
  rm -f "$VERMERK"; return 1
}

# Neue Commits holen, mit Frist: eine Gegenstelle, die annimmt und nie antwortet, hielte sonst jeden weiteren Lauf auf. Ohne die
# Sperre (8>&-), denn git räumt danach manchmal im Hintergrund auf und hielte sie weiter
abholen() { timeout "${WA_FRIST:-300}" git fetch -q origin main 8>&- || { echo "Abruf von GitHub gescheitert oder ohne Antwort – nächster Versuch beim nächsten Lauf"; exit 1; }; }

# Commit nicht erneut automatisch einspielen. Sperrt .release-abgelehnt schon einen neueren (z. B. nach einem automatischen
# Rückfall), bleibt diese Sperre: sonst spielte der nächste Lauf ihn wieder ein. Immer genau eine Zeile (ältere Stände lesen sie so)
nicht_erneut() { git merge-base --is-ancestor "$1" "$(cat .release-abgelehnt 2>/dev/null || true)" 2>/dev/null || echo "$1" > .release-abgelehnt; }

status() { # ok sha vorher lauf meldung – nur Anzeige (Modul Sicherheit)
  # daten/ ist im Container beschreibbar: Datei außerhalb anlegen und nur per Umbenennen ersetzen (folgt keinem Verweis)
  ST_TMP=$(mktemp .status.XXXXXX) || return 0
  printf '%s\n{"t":"%s","ok":%s,"sha":"%s","vorher":"%s","lauf":"%s","meldung":"%s"}' '<?php http_response_code(404); exit; ?>' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "$3" "$4" "$5" > "$ST_TMP"
  chown 33:33 "$ST_TMP" 2>/dev/null || true; chmod 644 "$ST_TMP"; mv -fT "$ST_TMP" daten/deployment.php || rm -f "$ST_TMP"
}

# Nach dem Codewechsel die Container neu erstellen, die ihn sonst nicht bemerken: alle bei geänderter Container-Konfiguration;
# sonst alle mit dem Anwendungs-Image, wenn es neu ist, und den Container, der eine geänderte Datei einzeln einbindet (er sähe
# weiter die alte Fassung). Keycloak und seine Datenbank laufen dann weiter
container_erneuern() { # von nach image(0|1)
  GEAENDERT=$(git diff --name-only "$1" "$2") || return 1
  geaendert() { printf '%s\n' "$GEAENDERT" | grep -qxE "$1"; }
  if geaendert 'Caddyfile|docker-compose\.yml|deploy/anmeldung/docker-compose\.anmeldung\.yml'; then $COMPOSE up -d --force-recreate; return; fi
  DIENSTE=""
  if [ "$3" = 1 ] || geaendert 'deploy/anmeldung/kunde-(php\.ini|apache\.conf)'; then DIENSTE=app; fi
  if [ "$3" = 1 ] || geaendert 'deploy/anmeldung/apache-oidc\.conf'; then
    if dienst_da app-mitarbeiter; then DIENSTE="$DIENSTE app-mitarbeiter"; else DIENSTE=app; fi
  fi
  if [ "$3" = 1 ] && dienst_da postausgang; then DIENSTE="$DIENSTE postausgang"; fi
  # Virenprüfung: beide Dienste lesen ihre Einstellungen nur beim Start
  if geaendert 'deploy/virenpruefung/.*' && dienst_da virenscanner; then DIENSTE="$DIENSTE virenscanner virensignaturen"; fi
  # shellcheck disable=SC2086  # bewusst mehrere Dienste
  [ -z "$DIENSTE" ] || $COMPOSE up -d --force-recreate $DIENSTE
}
