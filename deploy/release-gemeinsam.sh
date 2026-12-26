#!/bin/sh
# Gemeinsames der Skripte, die den Stand wechseln (freigabe-einspielen.sh, release-zurueck.sh, aktualisieren.sh): welche Container
# ein Codewechsel betrifft. Nur einbinden (im Installationsordner), nicht aufrufen.
COMPOSE=${WA_COMPOSE:-docker compose}
ANMELDUNG_COMPOSE=deploy/anmeldung/docker-compose.anmeldung.yml
envwert() { sed -n "s/^$1=//p" .env 2>/dev/null | head -1 | tr -d '"'"'"' '; }
anmeldung_aktiv() { envwert COMPOSE_FILE | grep -qF "$ANMELDUNG_COMPOSE"; }
# Kennt der ausgecheckte Stand den Dienst der Ergänzungsdatei? Vor ADR-007 gab es nur den Container „app“
dienst_da() { anmeldung_aktiv && grep -q "^  $1:" "$ANMELDUNG_COMPOSE" 2>/dev/null; }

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
  # shellcheck disable=SC2086  # bewusst mehrere Dienste
  [ -z "$DIENSTE" ] || $COMPOSE up -d --force-recreate $DIENSTE
}
