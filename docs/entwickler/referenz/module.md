# Referenz: Module und Oberflächen

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: regeln/module.toml. Die CI prüft, dass diese Datei zum Code passt. -->

Steckbrief eines Moduls mit Pfaden, Daten, Rechten und Regeln: `python3 werkzeuge/regeln.py modul <id>`. Wer was nutzen darf (Entwicklung/Freigabe/Wartung): `regeln/wartung.toml`.

## Angebot (`angebot`)

Wochenangebot, Kundenangebote, Einzelangebote, Kundenportal, Bestellwünsche, Preisverlauf

Agent: `angebot` · hängt ab von `plattform`, `verwaltung`, `bestand` · Testgruppen: `sys`, `frontend`, `design`, `hist`, `editor_aux`, `revert`, `gemeinsam`, `angebote`, `angebotsliste`, `einzelangebote`, `restposten`, `bestellung`, `order_management`, `order_management_ui`, `bestellung_archiv`, `order_outbox`, `order_outbox_ui`, `kunden_mail`, `web_app`, `legal_pages`, `wartung`, `sidenav`, `p0`, `fehlerpruefung`, `aufbau`, `druck`, `sonderangebote`, `angebot_design`, `angebote_getrennt`, `preisaenderung`, `unterangebote`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `angebot.kunden` Kunden-Frontend | extern | https://angebot-stafl.de/ | fertig | produktiv |
| `angebot.eingabe` Mitarbeiter-Eingabe | intern | https://angebot-stafl.de/admin/ | fertig | produktiv |

## Bestand (`bestand`)

Lagerbestände, Partien/Chargen, MHD, Warenbewegungen, Bestandsauswertungen

Agent: `bestand` · hängt ab von `plattform`, `verwaltung` · Testgruppen: `stock`, `stock_overview`, `bestand_pdf`, `master`, `mhd_mail`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `bestand.intern` Bestand | intern | https://bestand.dashboard-stafl.de/admin/ | fertig | produktiv |

## Leergut (`leergut`)

Leergutkonten je Partner: Bewegungen, Abstimmungen mit Fristen, Dachser-Abschreibungen, Inventur und Bilanz

Agent: `leergut` · hängt ab von `plattform`, `bestand`, `angebot` · Testgruppen: `leergut`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `leergut.intern` Leergut | intern | https://leergut.dashboard-stafl.de/module/leergut/ | fertig | produktiv |

## CRM (`crm`)

Ansprechpartner, Kundenbeziehungen, Aktivitäten, Vorgänge, Vertriebsinformationen

Agent: `crm` · hängt ab von `plattform`, `verwaltung`, `bestand`, `controlling`, `angebot` · Testgruppen: `crm`, `crm_akquise`, `crm_akquise_angebot`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `crm.intern` CRM | intern | https://crm.dashboard-stafl.de/module/crm/ | fertig | produktiv |

## REWE (`rewe`)

Vordisposition Dry Aged: Wochenabfrage der REWE-Märkte je Mitarbeiter, Marktakte mit Verlauf, Zuweisung und Excel für WinAB

Agent: `rewe` · hängt ab von `plattform`, `verwaltung`, `hr` · Testgruppen: `rewe`, `rewe_feiertag`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `rewe.intern` REWE | intern | https://rewe.dashboard-stafl.de/module/rewe/ | fertig | produktiv |

## Qualitätssicherung (`qs`)

QM-System nach IFS Wholesale: gelenkte Dokumente mit Freigabe, QM-Handbuch, Prüfplan mit Nachweisen und Versäumnissen, Maßnahmen

Agent: `qs` · hängt ab von `plattform`, `hr` · Testgruppen: `qs`, `qs_ablage`, `qs_eingang`, `qs_import`, `qs_vorlagen`, `qs_bericht`, `qs_verfahren`, `ablage_grenzen`, `qs_organigramm`, `qs_kapitel15`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `qs.intern` QS-Verwaltung | intern | https://qs.dashboard-stafl.de/module/qs/ | fertig | produktiv |
| `qs.portal` QS-Portal (Kunden, Lieferanten, Prüfer) | extern | https://qs-stafl.de/ | geplant | keine |

## Einkauf (`einkauf`)

Lieferanten, Einkaufsbestellungen, Bedarfsplanung, Einkaufspreise, Wareneingänge, Liefertermine

Agent: `einkauf` · hängt ab von `plattform`, `verwaltung`, `bestand` · Testgruppen: `einkauf`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `einkauf.intern` Einkauf | intern | https://einkauf.dashboard-stafl.de/ | geplant | keine |

## Container-Import (`containerimport`)

Import von Ware aus Drittländern: Container (Lieferant, Partie-, Akten- und Containernummer, Stand) mit ihren Farmern; EUDR (Geolokalisierung, Risikoprofil, GeoJSON für TRACES); später Schlachthöfe, Tracking, Verzollung, Dokumente

Agent: `containerimport` · hängt ab von `plattform`, `qs`, `verwaltung`, `bestand` · Testgruppen: `containerimport`, `containerimport_whisp`, `containerimport_schlachthof`, `containerimport_tracking`, `containerimport_hafen`, `containerimport_farmer`, `containerimport_geodaten`, `containerimport_kalkulation`, `containerimport_dokumente`, `containerimport_visec`, `containerimport_landmark`, `containerimport_auswertung`, `containerimport_traces`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `containerimport.intern` Container-Import | intern | https://container-import.dashboard-stafl.de/module/containerimport/ | fertig | produktiv |

## Import (`import`)

Zentrale Importoberfläche für Artikel, Bestände, Preise, Kunden, Lieferanten

Agent: `verwaltung` · Teil von `verwaltung` · hängt ab von `verwaltung`

## HR (`hr`)

Personal: Urlaubsverwaltung – Urlaubsanspruch, Urlaubsanträge, Genehmigung, Vertretung, Abwesenheitskalender

Agent: `hr` · hängt ab von `plattform`, `verwaltung` · Testgruppen: `hr`, `hr_uebersicht`, `hr_geburtstag`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `hr.intern` HR | intern | https://hr.dashboard-stafl.de/module/hr/ | fertig | produktiv |

## Marketing (`marketing`)

Redaktionsplan für Social Media: Inhalte planen, produzieren, freigeben und veröffentlichen; Kampagnen; später CMS für Website-Inhalte

Agent: `marketing` · hängt ab von `plattform`, `verwaltung` · Testgruppen: `marketing`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `marketing.intern` Marketing | intern | https://marketing.dashboard-stafl.de/module/marketing/ | fertig | produktiv |

## Controlling (`controlling`)

Kennzahlen, Auswertungen und Berichte für Geschäftsführung und Bereiche: Umsatzstatistik, Bestandsverlauf, Arbeitszeit; geplant OP-Konten, Liquidität

Agent: `controlling` · hängt ab von `plattform`, `verwaltung`, `bestand` · Testgruppen: `controlling`, `controlling_umsatzdaten`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `controlling.intern` Controlling | intern | https://controlling.dashboard-stafl.de/module/controlling/ | fertig | produktiv |

## Hausmeister (`hausmeister`)

Aufgaben für den Hausmeister mit Fotos einstellen und abarbeiten: Stand, Vermerke, Rückfragen, Verlauf

Agent: `hausmeister` · hängt ab von `plattform` · Testgruppen: `hausmeister`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `hausmeister.intern` Hausmeister | intern | https://hausmeister.dashboard-stafl.de/module/hausmeister/ | fertig | produktiv |

## Versand (`versand`)

Wochenangebot und Kundenangebote veröffentlichen und per E-Mail an Kunden senden (Wochenangebot, Sonderposten), Verlauf

Agent: `versand` · hängt ab von `plattform`, `angebot`, `verwaltung` · Testgruppen: `versand`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `versand.intern` Versand | intern | https://versand.dashboard-stafl.de/module/versand/ | fertig | produktiv |

## Lernen (`lernen`)

Geführte Übungen an den echten Seiten aller Anwendungen mit erfundenen Daten, eigener Lernstand, Fortschritt der Mitarbeiter

Agent: `lernen` · hängt ab von `plattform`, `angebot`, `bestand`, `leergut`, `crm`, `rewe`, `qs`, `containerimport`, `import`, `hr`, `marketing`, `controlling`, `hausmeister`, `versand`, `verwaltung`, `sicherheit`, `dashboard` · Testgruppen: `lernen`, `lernen_uebungen`, `lernen_spielen`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `lernen.intern` Lernen | intern | https://dashboard-stafl.de/module/lernen/ | fertig | produktiv |

## Verwaltung (`verwaltung`)

Stammdaten, Import, Benutzer, Berechtigungen, Geschäftsregeln, E-Mail, Protokoll

Agent: `verwaltung` · hängt ab von `plattform` · Testgruppen: `kunden`, `kundengruppen`, `vkgruppen`, `angebotskategorien`, `vertreter`, `lieferanten`, `abteilungen`, `kundenimport`, `auswertung`, `master`, `importzentrale`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `verwaltung.verwaltung` Verwaltung | intern | https://verwaltung.dashboard-stafl.de/admin/ | fertig | produktiv |
| `verwaltung.import` Importzentrale | intern | https://verwaltung.dashboard-stafl.de/import/ | fertig | produktiv |

## Sicherheit (`sicherheit`)

Lagebild, Notfallmodus, Firewall und Sperren, Anmeldung und Sitzungen, Dateiprüfung, Sicherheitsereignisse, Einstellungen, privilegierte Konten und System (Betrieb, Wartung, Module)

Agent: `sicherheit` · hängt ab von `plattform` · Testgruppen: `sicherheit_modul`, `notfall`, `sicherheit_bereitschaft`, `abwehr`, `abwehr_zentral`, `server_ereignisse`, `virenpruefung`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `sicherheit.intern` Sicherheit | intern | https://sicherheit.dashboard-stafl.de/module/sicherheit/ | fertig | produktiv |

## Dashboard (`dashboard`)

Zentraler Einstieg: Anmeldung, Startseite (Favoriten, Heute für Sie, Schnellaktionen, Zuletzt bearbeitet), Modulstatus, Abmeldung

Agent: `dashboard` · hängt ab von `plattform` · Testgruppen: `dashboard`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `dashboard.start` Mitarbeiter-Dashboard | intern | https://dashboard-stafl.de/ | fertig | produktiv |

## Plattformkern (`plattform`)

Anmeldung, Sitzungen, Rechte, Sicherheit, Speicherschicht, E-Mail, Protokoll, Betrieb, CI und Regelwerk

Agent: `plattform` · Testgruppen: `einheit`, `designs`, `rollen`, `rollen_host`, `stilllegung`, `anmeldeseite`, `users`, `nutzer_anlegen`, `auth_hardening`, `security`, `passkeys`, `geraete`, `passwortpruefung`, `admin_confirmation`, `admin_confirmation_ui`, `bestaetigung`, `geo`, `geo_ip`, `schutz`, `sicherheit_it`, `sicherheit_freigaben`, `sicherheit_druck`, `integritaet`, `storage`, `benachrichtigung`, `mail_intern`, `postausgang`, `datentrennung`, `rechte`, `testumgebung`, `sitzung_cookie`, `herkunft`, `modulverwaltung`, `oidc_kern`, `oidc_dashboard`, `anmeldebremse`, `aktionsregister`, `module_status`, `modul_wartung`, `protokoll`, `ablage_grenzen`, `fenster`

| Oberfläche | Art | Adresse | Entwicklung | Freigabe |
| --- | --- | --- | --- | --- |
| `plattform.anmeldung` Zentrale Mitarbeiteranmeldung (Keycloak, ADR-003) | intern | https://login.dashboard-stafl.de/ | fertig | produktiv |
