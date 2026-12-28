# STAFL-Plattform – Überblick

Ziel: aus dem Wochenangebotssystem schrittweise eine zentrale Mitarbeiterplattform machen – **fachlich unabhängige
Module auf gemeinsamer technischer Grundlage**, ohne Big-Bang-Umbau und ohne den Echtbetrieb von `angebot-stafl.de`
zu gefährden.

| Dokument | Inhalt |
| --- | --- |
| [bestandsaufnahme.md](bestandsaufnahme.md) | Geprüfter Ist-Zustand (Phase 0) |
| [zielarchitektur.md](zielarchitektur.md) | Module, Domains und Routing, Code-Struktur, Datenarchitektur und Datenbankstrategie, Anmeldung/SSO, Wartungskonzept, API-Konzept, Sicherheit, Entscheidungen (ADR) |
| [multi-agent.md](multi-agent.md) | Entwicklungsmodell mit parallelen KI-Agenten, Regelwerk und Werkzeug, Test- und CI-Konzept |
| [roadmap.md](roadmap.md) | Priorisierte Schritte als Pull Requests, offene Entscheidungen |
| [adr-003-domains-anmeldung.md](adr-003-domains-anmeldung.md) | Domain- und Anmeldestruktur: Subdomains, OIDC mit Keycloak, Testumgebung – angenommen |
| [adr-007-kundencontainer.md](adr-007-kundencontainer.md) | Kundenseite in eigenem Container (Prozesse, Geheimnisse, Netze; später Dienstkonto und Daten) – angenommen |
| [inbetriebnahme-versand.md](inbetriebnahme-versand.md) | Modul Versand (13.11.2026): Ablauf am Release-Tag für die neue Adresse hinter bunny.net (DNS, Zertifikat, Keycloak-Client, Zugänge), Rückfall |
| [inbetriebnahme-hausmeister.md](inbetriebnahme-hausmeister.md) | Modul Hausmeister (28.12.2026): Ablauf am Release-Tag (bunny, DNS, Zertifikat, Keycloak-Client), Rechte, Rückfall |

Maschinenlesbare Quelle aller Festlegungen ist `regeln/` (von der CI geprüft). Diese Dokumente erklären und
begründen – sie wiederholen keine Listen aus `regeln/`, damit nichts auseinanderläuft.

## Systemübersicht (Ziel)

```mermaid
flowchart LR
  subgraph Extern
    K[Kunden] --> A1[angebot-stafl.de<br/>Kunden-Frontend]
    Q[Kunden · Lieferanten · Prüfer] -.-> QS1[qs-stafl.de<br/>QS-Portal, später]
  end
  subgraph Mitarbeiter
    M[Mitarbeiter] --> D[dashboard-stafl.de<br/>Anmeldung + 8 Kacheln]
    D --> AE[Angebot-Eingabe]
    D --> B[bestand.] & C[crm.] & R[rewe.] & QI[qs.] & E[einkauf.] & V[verwaltung.<br/>inkl. /import/ und /system/]
  end
  A1 & AE & B & C & R & QI & E & V & QS1 --> API[Gemeinsamer API-Einstieg<br/>Anmeldung · Rechte · Wartung · CSRF · Protokoll]
  API --> MOD[Fachmodule<br/>app/api/module/&lt;id&gt;/]
  MOD --> S[(Gemeinsame Datenbasis<br/>ein Eigentümer je Datum)]
```

Ein Anwendungs-Image (modularer Monolith) in zwei Containern – Kundenseite und Mitarbeiter-Hosts getrennt (ADR-007) –, Caddy
davor verteilt nach Host. Kein Microservice je Modul,
keine Datenbank je Modul.

## Stand (21.10.2026)

| Baustein | Status |
| --- | --- |
| DNS + Caddy-Platzhalter (503) für dashboard-stafl.de und 7 Subdomains | **produktiv ausgerollt** (PR #62, live geprüft) |
| Regelwerk `regeln/`, Modulregister, Prüfwerkzeug `werkzeuge/regeln.py`, CI-Schritt | **gemergt** (PR #63); ohne Wirkung auf den Echtbetrieb |
| Architektur, Datenbankstrategie, Wartungskonzept, Multi-Agent-Modell | **dokumentiert** (PR #63) |
| Domain- und Anmeldestruktur (ADR-003) | **entschieden**, nicht umgesetzt |
| Dashboard, Modulverwaltung, Wartung je Oberfläche, zentrale Anmeldung, `/eingabe/` | **geplant** ([roadmap.md](roadmap.md)) |
| Fachmodule Bestand, CRM, REWE, Einkauf; QS-Fachlogik | **geplant** (QS als separates Großprojekt) |
