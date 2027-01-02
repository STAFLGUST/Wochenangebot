# Funktionen: Plattformkern (`plattform`)

<!-- ERZEUGT von `python3 werkzeuge/doku.py erzeugen` – nicht von Hand ändern. Quelle: Funktionen und Kommentare im Code. Die CI prüft, dass diese Datei zum Code passt. -->

149 Dateien, 1520 Funktionen – in der Reihenfolge der Datei, **fett** die Abschnitte. Text = erste Aussage des Kommentars direkt über der Funktion (Python: Docstring). Übersicht aller Module: [README.md](README.md).

## `.github/scripts/apt_vorrat.py`

_Paketvorrat für die CI: heruntergeladene Debian-Pakete (.deb) zwischen Läufen aufbewahren._

- `dateiname_lesen(name)` – „paket_version_arch.deb“ (Version mit %3a statt „:“) → (paket, version, arch) oder None.
- `eintraege(text)` – Ausgabe von `apt-cache show` → {(paket, version, arch): {sha256, …}}.
- `sha256(pfad)`
- `einsetzen(ordner)`
- `sammeln(ordner)`
- `main(argv)`

## `.github/scripts/ci_nachweis.py`

_Nachweis „schon im Pull Request vollständig geprüft“ für einen Commit auf main (ci.yml, Auftrag „nachweis“)._

- `nachweis_name(tree)`
- `gh_api(pfad)`
- `auftraege_pruefen(jobs, tree)` – None, wenn die Aufträge eines Laufs eine vollständige Prüfung von `tree` belegen; sonst der Grund.
- `lauf_pruefen(lauf, repo, kopf)` – None, wenn der Lauf grundsätzlich als Nachweis in Frage kommt; sonst der Grund.
- `suchen(api, repo, sha, tree, log)` – → (Lauf oder None, Grund).
- `main(argv, api)`

## `app/api/aktionen/anmeldekonten.php`

_Aktionen: Konten der zentralen Anmeldung (Keycloak) aus Verwaltung → Mitarbeiter (nur Administratoren). anmeldekonto (lesen)_

- `anmeldekonto_nutzer(id)` – Mitarbeiterkonto zur Kennung oder 404
- `anmeldekonto_nur_temporaer(u)` – Administratoren und Konten mit Pflicht zum zweiten Faktor: Passwort nur vorübergehend setzen (muss bei der nächsten Anmeldung geändert werden) – sonst kennte …
- `anmeldekonto_zusatz(u)` – Angaben der Anwendung zum Konto: Passwort nur vorübergehend?

## `app/api/geo.php`

_Länderzuordnung von IP-Adressen (für Ländersperren) Datenquelle: ip-location-db „geo-whois-asn-country“ (CC0 / Public Domain) Binärformat laender.dat.php (beginnt mit einer PHP-Sperre, damit die Datei im Browser …_

- `geo_file()` – aktuelle Datenbank: heruntergeladenes Update (Datenordner) vor mitgelieferter Fassung
- `geo_info()`
- `geo_country(ip)` – ISO-Ländercode einer IP-Adresse oder null (privat/unbekannt)
- `geo_inc8(b)` – 8-Byte-Wert + 1 (für zusammenhängende Bereiche)
- `geo_build(in4, in6, out, date)` – CSV (start,ende,Land) → Binärdatei; benachbarte Bereiche desselben Landes werden zusammengefasst
- `geo_download(out)` – neueste Länderdaten herunterladen und in den Datenordner schreiben

## `app/api/lib/abruf.php`

_Abrufe nach außen: gemeinsamer Standard für jeden Abruf fremder Dienste (Länderdaten geo.php, Ortsdaten ort.php, Bedrohungsliste lib/firewall.php, Datenleck-Prüfung lib/nutzer.php, Hafen Hamburg und Whisp im Modul …_

- `stream_open(pfad, modus, opt, ge)`
- `stream_read(n)`
- `stream_eof()`
- `stream_stat()`
- `stream_set_option(o, a, b)`
- `abruf_frist_strom(fh, ende, max, was)` – Offenen Strom hinter Gesamtfrist ($ende: Zeitpunkt aus microtime) und Mengengrenze legen: gelesen wird aus dem Rückgabewert, der ursprüngliche Strom bleibt …
- `abruf_text(url, ctx, ende, max)` – Antwort eines Abrufs vollständig lesen – statt file_get_contents, dessen „timeout“ ebenfalls nur je Lesevorgang gilt.
- `abruf_vollstaendig(neu, min, alt)` – Ist eine heruntergeladene Liste plausibel vollständig und darf den bisherigen Bestand ersetzen?
- `abruf_http(url, kopfzeilen, frist, maxByte, methode, inhalt)`
- `abruf_lesen(s, n)` – Höchstens $n Byte aus einem Strom lesen; weniger heißt: die Gegenstelle hat vorher aufgehört (oder die Frist lief ab)

## `app/api/lib/abwehr-waechter.php`

_Wächter der Abwehrzentrale (Plattformkern): bewertet die gesammelten Ereignisse (lib/abwehr.php) höchstens einmal je Minute – aufgerufen vom Dienst „postausgang“ (läuft rund um die Uhr) und von der Statusabfrage …_

- `abwehr_lage()`
- `abwehr_lage_aendern(fn)` – Lage ändern (unter Sperre) und die Stufe für beide Seiten nachziehen
- `abwehr_ueblich(stunden, jetzt)` – Übliche Stundenwerte je Gruppe: 95-%-Wert der vollen Stunden (Stunden ohne Ereignis zählen als 0)
- `abwehr_summe(arten, gruppe)`
- `abwehr_letzte_stunde(stunden, jetzt)` – Mengen je Art der gleitenden letzten 60 Minuten: laufende Stunde ganz, die vorige anteilig
- `abwehr_grenze(gruppe, ueblich, faktor)` – Grenze einer Gruppe je Stunde: das Dreifache des Üblichen, mindestens ABWEHR_MINDEST und höchstens das Zehnfache davon – wer langsam steigert, verschiebt das …
- `abwehr_anlaesse(ereignisse, jeStunde, lage)` – Anlässe aus den Ereignissen der letzten 15 Minuten und den Mengen der letzten 60 Minuten: [{art, stufe, titel, text, adr[]}]; Stufe 0 = nur melden
- `abwehr_faktor(lage, gruppe)`
- `abwehr_hinweise(ereignisse, lage)` – Anlässe ohne Einfluss auf die Stufe: Mitarbeiterkonto probiert gesperrte Funktionen, gehäufte interne Fehler
- `abwehr_vorfall(lage, x, jetzt)` – Vorfall eintragen oder fortschreiben; true = neu (dann melden)
- `abwehr_vorfall_eintragen(x)`
- `abwehr_waechter(immer)` – Ein Durchgang.
- `abwehr_anstossen()` – Aus der Statusabfrage angemeldeter Mitarbeiter und vor jeder Seite der Anmeldung: Ereignisse der zentralen Anmeldung holen und bewerten – beides gebremst, …
- `abwehr_stufe_setzen(l, stufe, bis, grund, von, jetzt)`

**Anmeldungen der Mitarbeiter: bekannte Länder**

- `abwehr_anmeldung(u)` – Nach jeder neuen Sitzung (sign_in): Land merken; ein neues Land bei einem Konto mit bekanntem Verlauf melden.

**Übersicht und Bedienung (Modul Sicherheit; der Aufrufer prüft die Rechte)**

- `abwehr_quellen(dokumente)` – Quellen des Sicherheitszentrums: was liefert, zuletzt wann, und was fehlt
- `abwehr_uebersicht(me)`
- `abwehr_art_lernt(art)` – Lernt dieser Anlass aus „Fehlalarm“?
- `abwehr_vorfall_bewerten(me, id, status)` – Vorfall bewerten (Administrator): gesehen oder Fehlalarm – ein Fehlalarm verdoppelt die Grenze dieses Anlasses für 30 Tage (abwehr_art_lernt)
- `abwehr_merkmal_setzen(art, wert, zustand)` – Gelerntes Merkmal bestätigen (fest), ablehnen (aus) oder wieder selbst lernen lassen (auto)
- `abwehr_stufe_von_hand(me, stufe, stunden)` – Abwehrstufe von Hand (Administrator): für eine Stunde bis einen Tag festhalten – auch „normal“; so lange meldet der Wächter nur

## `app/api/lib/abwehr-zentral.php`

_Zentrale Anmeldung (Keycloak) im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 11)_

- `abwehr_zentral_abholen()`
- `abwehr_zentral_ab(s, jetzt)` – Lesestand eines Stroms: bis (so weit ist gelesen), gesehen (Kennungen ab der Stelle, auf die der nächste Abruf zurückgreift), voll (es war mehr da, als ein …
- `abwehr_zentral_weiter(s, gelesen, ganz, jetzt)` – Gelesene Ereignisse (älteste zuerst) gegen den Lesestand halten: [neue Ereignisse, neuer Lesestand]
- `abwehr_zentral_fehlversuch(x)` – Ein Fehlversuch auf der Anmeldeseite.
- `abwehr_zentral_lesen(pfad, ab, arten)` – Ereignisse ab $ab (Millisekunden): [älteste zuerst und nur mit den Feldern, die gebraucht werden, alle gelesen?]
- `abwehr_zentral_eintragen(neu, jetzt)` – Neue Ereignisse der Mitarbeiter: Protokoll und Abwehrzentrale, danach die Adressen bewerten, von denen sie kamen
- `abwehr_zentral_protokoll(versuche)` – Fehlversuche ins Protokoll, höchstens ABWEHR_ZENTRAL_TAG Einträge am Tag; gezählt und bewertet werden sie immer alle.
- `abwehr_zentral_adresse(ip, zeilen, jetzt)` – Eine Adresse (IPv6: das /64 des Anschlusses) bewerten, $zeilen: ihre Anmeldungen und Fehlversuche [Zeit, Art, wer, neu?].
- `abwehr_zentral_verwaltung(neu)` – Änderungen an Keycloak, die nicht über den Client der Anwendung liefen (Serverkonsole, Verwaltungskonto): je Abruf ein Eintrag
- `abwehr_zentral_quelle()` – Stand für „Was hier zusammenläuft“: [Stufe, Text, Zeit] oder null ohne zentrale Anmeldung

## `app/api/lib/abwehr.php`

_Abwehrzentrale (Plattformkern, Oberfläche_

**Sammeln**

- `abwehr_lernt()`
- `abwehr_melden(art, text)` – Ereignis dieser Anfrage vormerken (geschrieben wird erst am Ende, nach der Antwort).
- `abwehr_einordnen(status, code, aktion, angemeldet, sitzung)` – Antwort einordnen, wenn keine Prüfung selbst gemeldet hat: Art oder null (unauffällig).
- `abwehr_beginnen()` – Als Allerletztes nach der Antwort einsortieren – auch was andere Abschlussfunktionen (fw_nachher) noch melden
- `abwehr_nachher()` – Fehler hier stören nie die Antwort
- `abwehr_kurz_warten(dok, fn)` – Schreiben nach einer abgewiesenen Anfrage: Ist die Datenbank von $dok belegt, nicht warten – false, nichts geschrieben
- `abwehr_klartext(s, max)` – Fremder Text für Speicher und Anzeige: gültiges UTF-8 ohne Steuerzeichen, begrenzt
- `abwehr_aktion_text(a)` – Unbekannter Funktionsname für die Anzeige: nur harmlose Zeichen
- `abwehr_buendeln(schluessel, sek, einzeln, nachtrag)` – Wie viele gleiche Ereignisse jetzt zu speichern sind: die ersten $einzeln je Zeitraum ($sek Sekunden) sofort (1), weitere zählt eine kleine Datei im …
- `abwehr_dokument(tag)` – Tagesdokument dieser Seite (nach der Datentrennung schreibt die Kundenseite ihr eigenes, wie beim Protokoll)
- `abwehr_schreiben(zeilen)` – Ereignisse eintragen: Zähler der Stunde (UTC) und Liste; gleiche innerhalb von ABWEHR_ZUSAMMEN zusammenfassen.
- `abwehr_schreiben_tag(name, zeilen)`
- `abwehr_kuerzen(liste)` – Überlauf: zuerst die ältesten Ereignisse der Netze mit mehr als ABWEHR_JE_NETZ Einträgen, dann die ältesten unwichtigen – wer die Liste flutet, verdrängt …
- `abwehr_aufraeumen(ordner, jetzt)`

**Lesen (Mitarbeiterseite: beide Seiten zusammen)**

- `abwehr_tag_lesen(name)` – Tagesdokument geprüft lesen: {std: {HH: {Art: Zahl}}, liste: [Ereignis …]} oder null.
- `abwehr_dokumente(seit)` – Tagesdokumente ab $seit (Unix-Zeit): [Seite, Tag, Dokument]
- `abwehr_ereignisse(seit, dokumente)` – Ereignisse ab $seit, neueste zuerst, mit Seite (mitarbeiter, kunden, server), Gruppe und Stufe
- `abwehr_stunden(seit, dokumente)` – Zähler je volle Stunde ab $seit: [Unix-Zeit der Stunde => [Art => Zahl]]

**Lernen**

- `abwehr_gedaechtnis()` – Gedächtnis, geprüft gelesen: adr {Schlüssel: {n, e, t, g}} · ua / akt {Kennung: {adr[], e, t, z}} mit z = auto \| fest \| aus
- `abwehr_netz(schluessel, v6)` – Netz einer Adresse: IPv4 /24, IPv6 /48 (ein Rechenzentrum, ein Anbieterbereich) bzw. /56 (ein Anschluss)
- `abwehr_ua_merkmal(ua)` – Programmkennung (User-Agent) als lernbares Merkmal: Versionsnummern zählen nicht.
- `abwehr_mailprogramm(ua)` – Mailprogramm nach seiner Kennung?
- `abwehr_aktion_merkmal(a)`
- `abwehr_merkmal_wirkt(m)` – Wirkt ein Merkmal?
- `abwehr_koeder(aktion)` – Köder oder gelernter erfundener Name?
- `abwehr_verdacht(ip)` – Verdacht gegen eine Adresse: wie viele Treffer bis zur Sperre genügen (nie unter ABWEHR_SCHWELLE), warum, und wie oft sie schon gesperrt war
- `abwehr_sperrdauer(basis, bisher)` – Sperrdauer in Minuten: eingestellte Dauer, bei weiteren Sperren derselben Adresse länger – höchstens ein Tag
- `abwehr_lernen(ip, grund)` – Nach einer automatischen Sperre: Adresse, Programmkennung und die zuvor probierten erfundenen Namen merken.
- `abwehr_vergessen(G, jetzt)` – Aufräumen: Adressen nach ABWEHR_ADRESSEN_TAGE, unbestätigte Merkmale ebenso; Obergrenzen (älteste zuerst weg)
- `abwehr_adresse_vergessen(bereich)` – Ein Administrator hebt eine Sperre auf: Adresse(n) vergessen – auch alle eines freigegebenen Bereichs

**Abwehrstufe**

- `abwehr_stufe(neu)` – Wirksame Stufe 0–2 laut Wächter bzw. Administrator; ohne Lernen und nach Ablauf normal, auch wenn der Wächter gerade nicht läuft.
- `abwehr_fehlergrenze(soll)` – Fehlerbremse: Grenze je 5 Minuten, bei erhöhter Stufe strenger (0 = ausgeschaltet bleibt ausgeschaltet)

## `app/api/lib/adressen.php`

_Adressen → Koordinaten auf dem eigenen Server (Plattformkern, genutzt von der CRM-Karte) Schlägt Straße + Hausnummer + PLZ/Ort in einem Adressverzeichnis aus OpenStreetMap nach (ODbL; erzeugt von …_

**Schreibweisen (wie deploy/karte/adressen.py)**

- `adressen_klein(s)`
- `adressen_norm_text(s)`
- `adressen_norm_strasse(s)`
- `adressen_norm_nr(s)`
- `adressen_norm_plz(s)`
- `adressen_teilen(feld)` – Straßenfeld der Stammdaten („Hauptstr. 12 a“, „Am Markt 3-5“) → [Straße, Hausnummer]; ohne Nummer: [Straße, '']

**Verzeichnis**

- `adressen_pfad()`
- `adressen_db()` – Verbindung (nur lesend) oder null, wenn die Datei fehlt oder ein unbekanntes Format hat
- `adressen_stand()` – Stand des Verzeichnisses für die Oberfläche: ['adressen' => n, 'erzeugt' => 'JJJJ-MM-TT'] oder null
- `adressen_punkt(strasseFeld, plz, ort)` – Koordinate einer Anschrift: ['lat' => …, 'lon' => …, 'genau' => 'haus'\|'strasse'] oder null (unbekannt/keine Datei)

## `app/api/lib/anmeldekonten.php`

_Konten der zentralen Anmeldung (Keycloak, Realm „mitarbeiter“) aus der Verwaltung steuern – EIN Passwort für alles._

- `konten_ist_admin(u)` – Administrator der Anwendung?
- `konten_nur_konsole_text(u)` – Hinweis, wenn Keycloak dem Client ein Konto nicht freigibt (403 bzw. access.manage = false)
- `konten_verboten(st, u)` – 403 von Keycloak bei einer Änderung → verständlicher Fehler (sonst nichts)
- `__construct(meldung, status)`
- `konten_einstellung()` – Einstellungen: Adresse von Keycloak im internen Netz (Betrieb http://keycloak:8080) und Geheimnis des Clients
- `konten_eingerichtet()`
- `konten_http(methode, url, inhalt, kopf)` – Eine Anfrage an Keycloak: [Status, JSON\|null, Kopfzeilen].
- `konten_token()` – Zugangstoken des Clients „konten“ (client_credentials), nur im Speicher dieser Anfrage
- `konten_api(methode, pfad, daten)` – Aufruf der Verwaltungsschnittstelle des Realms: $pfad relativ zu /admin/realms/<realm>/.
- `konten_finden(u)` – Keycloak-Konto zum Mitarbeiterkonto: [Konto\|null, Hinweis, Altkonto\|null].
- `konten_status(u)` – Zustand für die Verwaltung (nur lesen)
- `konten_gruppe_da()` – Gibt es die Gruppe „anwendungskonten“ (Realm auf Stand 16)?
- `konten_in_gruppe(sub)` – Steht das Keycloak-Konto (sub) in der Gruppe „anwendungskonten“, darf es also die Verwaltung der Anwendung ändern? true/false; null = nicht feststellbar …
- `konten_pflicht(u)` – Vorhandenes Konto oder Fehler (für schreibende Funktionen)
- `konten_pflicht_aenderbar(u)` – Wie konten_pflicht, für Änderungen: Administratorkonten ändert ab Stand 16 nur die Serverkonsole – die Anwendung verweigert es selbst, auch solange Keycloak …
- `konten_min_laenge()` – Mindestlänge für Passwörter der zentralen Anmeldung: Einstellung „Passwörter mindestens … Zeichen“, nie unter 12 (Grundwert des Realms).
- `konten_passwort_meldung(j)` – Richtlinienfehler von Keycloak (Passwort) auf Deutsch
- `konten_startpasswort()` – Gut vorlesbares Startpasswort wie konten.sh (mindestens 16 Zeichen in Vierergruppen, ohne 0/O/1/l/I), immer mit Groß- und Kleinbuchstaben und Ziffer – …
- `konten_passwort(u, passwort, temporaer)` – Passwort setzen; $temporaer = bei der nächsten Anmeldung ändern.
- `konten_abmelden(u)` – Alle Sitzungen des Mitarbeiters beenden (SR-106: nach neuem Passwort oder entferntem Einmalcode).
- `konten_entsperren(u)` – Sperre nach Fehlversuchen aufheben (und ein in Keycloak gesperrtes Konto wieder aktivieren, wie konten.sh entsperren)
- `konten_einmalcode_entfernen(u)` – Einmalcode (TOTP) entfernen – z. B. ungewollt eingerichtet (vor dem 02.12.2026 verlangte Keycloak ihn bei der ersten Anmeldung) oder Telefon verloren.
- `konten_link(u)` – Mail mit Link zum Passwort-Festlegen (72 Stunden, nur „Passwort aktualisieren“)
- `konten_anlegen(u)` – Fehlendes Konto anlegen (Benutzername, Name, E-Mail aus dem Mitarbeiterkonto) und verknüpfen.
- `konten_entfernen(u)` – Mitarbeiter gelöscht (Aktion user_delete, nach dem Löschen aufgerufen): Konto in der zentralen Anmeldung mitlöschen – sonst bliebe es bestehen und ein später …

## `app/api/lib/benachrichtigung.php`

_Benachrichtigungen an Mitarbeiter (E-Mail): welche Ereignisse an wen gehen, legt der Administrator fest._

- `notify_settings()` – Gespeicherte Einstellungen: ['events' => [ereignis => ['on' => bool, 'to' => [...]]], 'updatedAt', 'updatedBy'].
- `notify_view()`
- `notify_targets(ev, evenIfOff)` – Empfänger eines Ereignisses (leer = keine E-Mail); berücksichtigt den Ersatz (Antwortadresse)
- `notify_parse_to(raw, what)` – Empfängerliste aus Text oder Liste prüfen (Komma, Semikolon, Leerzeichen); doppelte entfernt
- `notify(ev, title, facts)` – Ereignis vormerken; versendet wird nach der Antwort (notify_flush)
- `notify_from_audit(a, s, d, who)` – Aus dem Protokoll: passende Vorgänge als Ereignis melden (Wer, IP, Änderungen)
- `notify_mail(ev, items, skipped, test)` – Inhalt einer Benachrichtigung: [Betreff, Text, HTML]
- `notify_send(ev, to, items, skipped, test, by, inhalt)` – An die Empfänger eines Ereignisses senden und im Versandprotokoll vermerken; Ergebnis je Empfänger.
- `notify_flush()` – Nach der Antwort: vorgemerkte Ereignisse je Art bündeln, Pause beachten, versenden.
- `notify_verarbeiten(q, nachAntwort)` – Ereignisse versenden (am Ende einer Anfrage oder im Dienst „postausgang“): je Art bündeln, Pause beachten.

## `app/api/lib/bereitschaft.php`

_Bereitschaft für den Ernstfall (Oberfläche_

- `bereit_dok()`
- `bereit_aendern(fn)` – Ändern unter Sperre: $fn(array &$d) – Rückgabe von $fn wird weitergereicht

**Leitfaden**

- `leitfaden()`
- `leitfaden_speichern(me, b)` – Speichern (Administrator).
- `leitfaden_haken_fuer(seit)` – Abgehakte Schritte eines Notfalls (Schlüssel: Beginn des Notfalls)
- `leitfaden_haken(me, b)` – Schritt im laufenden Notfall abhaken bzw. zurücknehmen ($b: schritt, erledigt)

**Probealarm**

- `bereit_proben()`
- `probe_pruefung()` – Bereitschaftsprüfung: [{k, stufe ok\|warn\|bad\|info, titel, text, hinweis}]
- `probe_ausloesen(me)` – Probealarm auslösen ($me: sicherheit.notfall oder Administrator).
- `probe_sicht(p, sehen)` – Probealarm für die Auslieferung: ohne „Sicherheit ansehen“ (nur „Notfall auslösen“) die Prüfpunkte nur mit Titel und Stufe – ihr Text nennt Administratoren …
- `probe_liste(sehen)`
- `probe_offen(me)` – Offener Probealarm für $me (jünger als 24 Stunden, nicht selbst ausgelöst, noch nicht bestätigt)
- `probe_quittieren(me, id)` – „Probealarm gesehen“: Reaktionszeit vermerken
- `bereit_dauer(s)`

**Wochenbericht**

- `bericht_einstellungen()`
- `bericht_anzeige()` – Anzeige für das Modul: Einstellungen, Empfänger, nächster automatischer Versand
- `bericht_naechster(e)` – Nächster automatischer Versand (Ortszeit, ISO 8601): in dieser Woche schon vermerkt → eine Woche später, sonst der Berichtstag dieser Woche bzw. – wenn der …
- `bericht_speichern(me, b)`
- `bericht_daten()` – Inhalt des Berichts (letzte 7 Tage) – Abschnitte mit Zeilen [Bezeichnung, Wert, Stufe] und Listen; eine Quelle für E-Mail und Modul
- `bereit_link(reiter)` – Adresse der Sicherheitszentrale für Links in E-Mails (Modulregister; nie aus der Anfrage)
- `bereit_mail(titel, einleitung, abschnitte, reiter)` – E-Mail im Stil der Benachrichtigungen: [Betreff, Text, HTML].
- `bericht_senden(me, auto)` – Bericht senden ($me = null: automatischer Versand).
- `bericht_vermerken(e)`
- `bericht_anstossen()` – Automatischer Versand: von der Statusabfrage angemeldeter Mitarbeiter aufgerufen (api status).

**Tagesmeldung über automatische Sperren**

- `sperrbericht_anstossen(jetzt)` – Einmal am Tag alle Sperren seit der letzten Meldung bis gestern Mitternacht (Ortszeit) in einer E-Mail – nur wenn es welche gab und die …
- `sperrbericht_mail(von, bis)` – Inhalt der Tagesmeldung: [Betreff, Text, HTML] oder null ohne Sperren.

## `app/api/lib/bestand-mhd.php`

_Modul Bestand · MHD-Liste an den Verkauf: dieselbe Liste wie die Suche „MHD“ im Bestand (kürzestes MHD bis heute + 14 Tage, früheste zuerst), als Excel-Datei (ohne PHP-Erweiterung „zip“, unkomprimiertes ZIP) und …_

- `mhd_stufe(mhd, heute)` – Kennung der MHD-Stufe, leer ohne MHD oder später als MHD_TAGE
- `mhd_preise(woche)` – Wochenpreis je Artikelnummer wie S.weekPriceMap: bei widersprüchlichen Angaben „mehrere Preisangaben“
- `mhd_preis_text(p)`
- `mhd_liste(st, mitPreisen, jetzt)` – Die MHD-Liste: [heute, bis, zeilen[{code, name, kg, mhd, mhdKg, stufe, erfasst, gesamt, eta, preis, vorwoche}], preise(bool), wochen] „name“ ist die …
- `mhd_liste_ohne_preise(jetzt)` – Schnittstelle für andere Module (GR-101; Leser „crm“ in regeln/datenverantwortung.toml, CRM-Reiter „MHD-Ware“): die heutige MHD-Liste ohne Preise und …

**Excel (Office Open XML, ein Blatt)**

- `mhd_xlsx(l, titel)`
- `mhd_png_vollstaendig(png)` – Vollständigkeit eines PNG: Der Puffer besteht ausschließlich aus gültigen Blöcken (Länge, Typ aus vier Buchstaben, CRC), beginnt mit IHDR, endet mit IEND und …
- `mhd_bild_pruefen(b64)` – Bild der Liste aus dem Browser prüfen (nur PNG; der Browser zeichnet in drei- oder zweifacher Auflösung).
- `mhd_mail(l, png, notiz, me, st, breite)` – E-Mail an den Verkauf: Text, HTML mit eingebettetem Bild (cid), Excel im Anhang.

## `app/api/lib/dateiablage.php`

_Dateiablage der Plattform (neben der Speicherschicht): hochgeladene Dateien eines Moduls (z._

**Pfade und Namen**

- `ablage_wurzel()`
- `ablage_bereich(bereich)`
- `ablage_pfad(bereich, id)`
- `ablage_neue_id()`
- `ablage_mb(bytes)`
- `ablage_dateiname(v)` – Dateiname für Anzeige und Download: ohne Pfad, Steuer- und unter Windows verbotene Zeichen, höchstens 150 Zeichen, Endung bleibt erhalten.
- `ablage_art(name)` – Endung → Art (Schlüssel in ABLAGE_ARTEN) oder Ausnahme
- `ablage_inhalt_passt(pfad, art)` – Passt der Dateikopf zur Endung?
- `ablage_zip_pruefen(pfad)` – Namen eines ZIP-Archivs gegen ABLAGE_GESPERRT prüfen, ohne zu entpacken (auch Zip64); wirft bei gesperrter Endung, mehr als ABLAGE_ZIP_EINTRAEGE_MAX …
- `ablage_zip_felder(z)` – Zusatzfelder eines ZIP-Kopfes → [Kennung => [Inhalt, …]]; null, wenn ein Feld abgeschnitten ist (wie bei Python) oder es mehr als ABLAGE_ZIP_FELDER_MAX sind

**Hochladen in Teilen**

- `ablage_teile_ordner()`
- `ablage_aufraeumen(nutzerId)` – Vor einem neuen Upload von $nutzerId (unter der Sperre in ablage_teil): unvollständige Uploads nach ABLAGE_UPLOAD_STUNDEN entfernen und von $nutzerId nur …
- `ablage_teil(bereich, nutzerId, ziel, b, ablegen)` – Einen Teil annehmen.
- `ablage_fertiger_upload(bereich, nutzerId, upload)` – Angaben eines fertigen Uploads, der noch auf ablage_fertig_ablegen() wartet – oder null (abgelaufen, schon übernommen, fremd)
- `ablage_fertig_ablegen(bereich, nutzerId, upload)` – Fertigen Upload (ablage_teil mit $ablegen = false) in die Ablage übernehmen – nur für den Nutzer, der ihn hochgeladen hat.
- `ablage_platz_reicht(frei, groesse)`
- `ablage_upload_verwerfen(upload)`

**Lesen, Ablegen, Kopieren, Entfernen, Ausliefern**

- `ablage_lesen(bereich, id)` – Inhalt lesen (z. B. eine Vorlage zum Ausfüllen) oder null, wenn die Datei fehlt oder größer als ABLAGE_LESEN_MAX ist
- `ablage_ablegen(bereich, inhalt)` – Vom Server erzeugten Inhalt (z. B. eine ausgefüllte Vorlage) als neue Datei ablegen: ['id', 'groesse', 'sha256']
- `ablage_kopieren(bereich, id, sha256)` – Datei unter neuer Kennung ablegen (z. B. in eine neue Version): ['id', 'groesse', 'sha256'] oder null, wenn sie fehlt.
- `ablage_entfernen(bereich, id)`
- `ablage_disposition(name)` – Content-Disposition mit ASCII-Ersatz und UTF-8-Namen (RFC 6266/5987)
- `ablage_senden(bereich, id, name, mime)` – Datei als Download senden und beenden; fehlt sie, 404 (JSON)
- `ablage_bild_senden(bereich, id, mime)` – Bild für die Anzeige in der Seite (<img>) senden und beenden.

**ZIP-Export (Methode „stored“)**

- `ablage_zip_pfad(teil)`
- `ablage_zip_senden(dateiname, eintraege)`
- `ablage_zip_ende(anzahl, verzLaenge, verzStart)` – Ende des Verzeichnisses; ab 65535 Einträgen bzw. 4 GB (Länge oder Beginn des Verzeichnisses) davor das Zip64-Ende und der Verweis darauf.

## `app/api/lib/diagnose.php`

_Sicherheit für IT-Administratoren_

- `sec_log_entries(days)` – Protokolleinträge der letzten $days Tage (Monatsdateien)
- `sec_timeline(entries)` – Verlauf der letzten 14 Tage je Tag: fehlgeschlagene Anmeldungen (Mitarbeiter/Kunden), Passwortbestätigung, Ländersperre
- `sec_top_ips(entries)` – Auffällige Adressen (7 Tage): fehlgeschlagene Anmeldungen je IP mit Land und versuchten Benutzernamen
- `sicherung_extern_stand()` – Externe Kopie der Datensicherung (deploy/sicherung-extern.sh, Dokument sicherung-extern): Stufe, Kurzwert und Text – eine Quelle für die Karte im Reiter …
- `protokoll_pruefung_stand()` – Protokoll-Prüfung (deploy/protokoll-pruefen.sh, Dokument protokoll-pruefung): Stufe, Kurzwert und Text für die Konfigurationsprüfung.
- `betrieb_daten(me)` – Betriebszustand (Modul Sicherheit: Reiter System und Lagebild): Wartung, Sicherung, Bereitstellung, Datenablage, Speicher, E-Mail-Versand, Bestellwünsche, …
- `sec_config_checks(users)` – Konfigurationsprüfung (serverseitig sichtbar): [bereich, stufe ok\|warn\|bad\|info, titel, befund, empfehlung]
- `sec_diag(check)` – Nur lesende Diagnosen; Ergebnis: ['ok' => bool, 'items' => [[label, wert, stufe]], 'ms' => int]
- `sec_export_csv(days, me)` – Sicherheitsprotokoll als CSV (Semikolon, UTF-8 mit BOM) – Kundendaten nur für Leser mit dem Recht „Kunden ansehen“ (heute nur die Administratoraktion …

**Modul Sicherheit: Lagebild, Ereignisse, privilegierte Konten (nur lesend; Aufrufer prüfen die Rechte)**

- `sec_ereignis_art(a)`
- `sec_ereignisse(tage, art, q, max, me)` – Sicherheitsereignisse der letzten $tage Tage, neueste zuerst; Filter Art und Suchtext (Beschreibung, Benutzer, Name, IP).
- `sec_abwehr_zeilen(tage, me)` – Ereignisse der Abwehrzentrale in der Form der Protokolleinträge (mit eigener Stufe).
- `sec_lagebild(me)` – Lagebild: Kennzahlen, Verlauf, auffällige Adressen, Konfigurationsprüfung, Dateiprüfung, letzte Ereignisse
- `sec_ungenutzt(tage, users)`
- `sec_konten()`

## `app/api/lib/firewall.php`

_Schutzzentrale: Firewall (Angriffsmuster), Sperrliste (von Hand, automatisch, Bedrohungsliste), Fallen für Angriffswerkzeuge, Fehlerbremse und Live-Verkehr._

- `fw()`
- `fw_erlaubt(ip)` – Nie sperren: interne Adressen, freigegebene Adressen des Eingabebereichs und die Liste „nie sperren“
- `fw_mitarbeiter()` – Angemeldeter Mitarbeiter?
- `fw_fremd()` – Von einer fremden Seite ausgelöst (z. B. <img src="…/wp-login.php"> oder ein Link)?
- `fw_key(ip)` – Schlüssel einer Adresse: IPv4 einzeln, IPv6 je /64 (wie bei den Anmeldeversuchen)
- `fw_sperrliste()`
- `fw_gesperrt(ip)` – Gesperrt? Liefert den Grund oder null
- `fw_werte(v, out, tiefe)`
- `fw_pruefen(text)`
- `fw_angriff()`
- `fw_zaehlen(ip, art, fenster, gewicht)` – Zähler (Treffer / Fehler) je Adresse – liefert die Anzahl im Zeitfenster; $gewicht: so viele Treffer zählt dieser
- `fw_auto_sperren(ip, grund, v)` – Automatisch sperren.
- `fw_dauer(min)`
- `fw_opfer()`
- `fw_treffer(ip, art, grund)` – Treffer zählen und bei genügend sperren.
- `fw_verkehr(e)` – Live-Verkehr: Ringpuffer der letzten Anfragen.
- `fw_guard(action)` – Vor jeder Aktion
- `fw_nachher(action)`
- `fw_falle()` – Falle: typische Pfade von Angriffswerkzeugen (wp-login.php, .env, phpMyAdmin …) leitet Caddy hierher
- `fw_feed_laden()` – Bedrohungsliste herunterladen und prüfen (nur öffentliche Netze, keine eigenen/freigegebenen Adressen).
- `fw_feed_vorladen(gewuenscht)` – Bedrohungsliste vor einem gesperrten Abschnitt holen (fw_save, fw_import, fw_vorlage_anwenden).
- `fw_feed_speichern(netze, quelle)`
- `fw_feed_index(netze)` – Schneller Index der Bedrohungsliste für die Prüfung vor jeder Anfrage: IPv4 als sortierte, zusammengefasste Bereiche (gepackt: Anfang/Ende je 4 Byte, base64) …
- `fw_feed_trifft(ip)` – Steht die Adresse auf der Bedrohungsliste?
- `fw_feed_info()`
- `fw_feed_veraltet()` – Bedrohungsliste eingeschaltet, aber noch nie oder vor über einem Tag geladen (Auffrischen: fw_feed_auffrischen)
- `fw_clean(b, old)` – Einstellungen prüfen (Firewall)
- `fw_vorlage_anwenden(k, me, notfall)` – Vorlage anwenden (Aktion fw_vorlage, Notfallmodus lib/notfall.php): Sicherheits- und Firewall-Einstellungen speichern.
- `fw_status(filter)` – Übersicht für die Ansicht „Schutz“
- `fw_verkehr_alle()` – Live-Verkehr beider Seiten (Mitarbeiterseite ab Trennstufe 5: eigener Ringpuffer innen und der der Kundenseite), zeitlich sortiert
- `fw_zahlen(sekunden)` – Zahlen für einen Zeitraum (Sekunden; Lagebild 24 h, Wochenbericht 7 Tage), auf volle Stunden gerundet
- `fw_je_stunde(ab)` – Je voller Stunde ab $ab: Angriffsmuster, abgewiesene Anfragen, fehlgeschlagene Anmeldungen.
- `fw_stunden()` – Verlauf der letzten 24 Stunden je Stunde (älteste zuerst, letzte = laufende Stunde): Angriffsmuster und abgewiesene Anfragen gesperrter Adressen – für das …
- `fw_verkehr_liste(filter, seit)`

## `app/api/lib/geraete.php`

_Vertraute Geräte: Nach einer erfolgreichen Anmeldung merkt sich der Browser eine zufällige Kennung (Cookie, nur für den Server lesbar); gespeichert wird beim Zugang nur deren Prüfsumme._

- `geraet_cookie_name()` – Name des Cookies: über HTTPS „__Host-WA_GERAET“ – eine Subdomain oder ein Angreifer im Netz kann es so nicht setzen
- `geraet_token()` – Kennung aus dem Cookie (nur das Format wird geprüft)
- `geraet_hash(t)`
- `geraete_gueltig(acc)` – Gültige (nicht verfallene) Geräte eines Zugangs
- `geraet_vertraut(acc)` – Ist dieser Browser für den Zugang vertraut (und hat noch Versuche)?
- `geraet_fehlversuch(acc, i)` – Fehlversuch auf einem vertrauten Gerät während einer Sperre zählen
- `geraet_name(ua)` – Kurzer Gerätename für die Anzeige („Chrome · Windows“)
- `geraet_merken(acc, neu)` – Nach einer erfolgreichen Anmeldung: Gerät merken bzw. auffrischen und das Cookie (neu) setzen.
- `geraete_zuruecksetzen(acc, alle)` – Nur das aktuelle Gerät behalten (eigener Passwortwechsel) bzw. alle entfernen ($alle)
- `geraete_public(acc)` – Anzeige in der Verwaltung (ohne Prüfsummen)
- `geraet_neu_melden(u, neu)` – Sicherheitsereignis, wenn sich ein Administrator von einem Gerät anmeldet, das für seinen Zugang noch nicht bekannt war (nicht beim allerersten gemerkten …

## `app/api/lib/herkunft.php`

_Herkunftsprüfung im API-Einstieg (GR-109, ADR-003 §1)_

- `herkunft_eigene()`
- `herkunft_fremd(aktion, method)` – Grund der Abweisung oder null, wenn die Anfrage von der eigenen Seite stammt
- `herkunft_pruefen(aktion, method)` – Abweisen, ohne die Firewall zu belasten: eine fremde Seite darf ihre Besucher nicht sperren lassen (vgl. fw_fremd)
- `host_eigene_seite(oberflaeche)` – Aktion ↔ Host (GR-109, ADR-003 §3): Auf einem Keycloak-Host meldet der Webserver seine Oberfläche (SetEnv WA_OBERFLAECHE, nie aus Kopfzeilen).
- `host_nur_grundaktionen(host)` – Hosts ohne Fachaktionen: das Dashboard (dashboard-stafl.de) braucht nur Status, Modulübersicht, Darstellung und Abmelden – dazu seine eigenen Aktionen der …
- `host_fremd(aktion)` – true, wenn die Aktion auf diesem Host nicht angeboten wird
- `oberflaeche_host(oberflaeche)` – Host, auf dem eine Oberfläche liegt: ihr eigener – oder der im Register genannte (Feld „host“), z. B. liegt das Lernmodul auf dem Host des Dashboards
- `host_pruefen(aktion)`

## `app/api/lib/integritaet.php`

_Dateiprüfung (wie ein Datei-Scanner gegen Schadcode): vergleicht die Programmdateien mit der Prüfliste der freigegebenen Fassung (integritaet-liste.php, beim Einspielen aus dem freigegebenen Commit erzeugt von …_

- `integritaet_nur_sperre(t)` – Nur sperrende Zugriffsregeln (.htaccess im Datenordner und im Datenbankordner): jede Zeile ist leer, Kommentar, „Require all denied“, „Deny from all“, „Order …
- `integritaet_proxy_ok(t)`
- `integritaet_art(pfad)` – Dateiart für die Musterprüfung (null = nicht durchsuchen, z. B. Bilder)
- `integritaet_muster(text, art)` – Muster in einem Text: [Bezeichnungen, höchste Stufe]
- `integritaet_liste()`
- `integritaet_pruefen()` – Eine vollständige Prüfung; Ergebnis ohne Dateiinhalte
- `integritaet_komponenten(root)` – Komponenten mit Version und Stand der Sicherheitsupdates (ohne Abfrage im Internet)
- `integritaet_vendor(dir)` – .{js,css} und nannte darum allein qrcode.js.
- `integritaet_herkunft(datei)` – Herkunftsanker der Fremddateien (assets/vendor/HERKUNFT.toml): Pfad => [name, fassung, quelle, sha256].
- `integritaet_neu(prev, r)` – Neue Befunde (kritisch/Warnung) gegenüber dem vorigen Lauf
- `integritaet_lauf(auto, me)` – Prüfung ausführen, speichern (letzter Lauf + kurzer Verlauf) und bei neuen Befunden benachrichtigen
- `integritaet_stand(autoErlaubt)` – Gespeicherter Stand; ist der letzte Lauf älter als 24 Stunden, wird höchstens einmal am Tag automatisch geprüft

## `app/api/lib/kern.php`

_Antworten, Eingaben, Datenprüfung_

**Hilfsfunktionen**

- `testumgebung()` – Testumgebung (test.<Domain>): nur Testdaten; E-Mails gehen in das Testpostfach statt an echte Empfänger
- `__construct(daten, status)`
- `respond(data, status)`
- `danach(fn)` – Arbeit, auf die der Besucher nicht warten soll: läuft, wenn respond() die Antwort vollständig gesendet hat
- `fail(msg, status)`
- `body()`
- `now()`
- `ortstag(t)` – Kalendertag in Ortszeit zu einem Zeitstempel aus now() (UTC).
- `utc_monat(versatz, t)` – Monat (UTC, „JJJJ-MM“) relativ zum aktuellen bzw. zu $t – unabhängig von der eingestellten Zeitzone (Monatsdateien des Protokolls sind nach UTC benannt; …

**Textsuche**

- `such_norm(t)` – Suchregel der Plattform – dieselbe wie im Browser (app/assets/suche.js, dort beschrieben): Groß-/Kleinschreibung und Akzente zählen nicht, Umlaute und ß auch …
- `such_passt(eingabe, felder)` – true, wenn jedes Wort der Eingabe in den Feldern vorkommt (leere Eingabe passt immer)

**Datenprüfung**

- `zahl_text_de(v)` – Eingabe einer Zahl lesbar für is_numeric: deutscher Text „1.234,5“ → „1234.5“, „0,5“ → „0.5“; Punkte gelten nur in Dreiergruppen nach einer Ziffer 1–9 als …
- `s(v, max, allowEmpty)`
- `clean_price(p, where)`

## `app/api/lib/module.php`

_Modulzustand zur Laufzeit: wer darf welche Oberfläche nutzen (GR-102)? Grundlage ist ausschließlich die erzeugte Liste lib/module-liste.php (Modulregister regeln/module.toml und Entscheidungstabelle regeln/wartung.toml)._

- `modul_freigabe_zulaessig(entwicklung, freigabe)`
- `modul_entscheiden(lage)` – Erste passende Zeile der Entscheidungstabelle.
- `modul_person(u, ziel, freigabe)` – Rolle für die Tabelle (Hinweis zu Regel 4/7 in regeln/wartung.toml): - Testfreigabe: nur eingetragene Tester haben Zugang; Administratoren nur, wenn sie sich …

**Freigabe und Tester zur Laufzeit (Modulverwaltung, Roadmap 5)**

- `modul_dok(neu)` – Dokument „module“ einmal je Anfrage lesen (die Übersicht fragt jede Oberfläche ab); nach eigenem Schreiben neu laden
- `modul_freigabe_aenderbar(o)`
- `modul_freigabe(modul, oberflaeche)`
- `modul_tester(ziel)`
- `modul_freigabe_setzen(ziel, b, me)` – Freigabe setzen ($me: bestätigter Administrator).
- `modul_tester_setzen(ziel, b, me)` – Tester einer Oberfläche festlegen: nur aktive Mitarbeiterkonten; wirkt nur bei Freigabe „test“.

**Wartung je Oberfläche (GR-107)**

- `modul_laufzeit()`
- `modul_wartung_eintrag(modul, oberflaeche)` – Gespeicherte Wartung einer Oberfläche (auch geplante), sonst null
- `modul_wartung(modul, oberflaeche)` – Wirksame Wartung (aktiv und Beginn erreicht)
- `modul_betrieb(modul, oberflaeche)`
- `modul_verlauf_eintragen(eintrag)` – Eintrag in den Verlauf (Dokument „module“) – für alle Oberflächen einschließlich angebot.kunden
- `modul_text(s, max)`
- `modul_zeit(s, feld)`
- `modul_wartung_setzen(ziel, b, me)` – Wartung einer Oberfläche setzen oder beenden ($me: bestätigter Administrator).
- `modul_durchsetzen(aktion)` – Durchsetzung im API-Einstieg (index.php): Aktionen einer Oberfläche, die für den Nutzer gerade nicht zugänglich ist, laufen nicht.
- `modul_wartung_weitere(aktion)` – Weitere Oberflächen, deren Wartung für diese Aktion gilt (siehe modul_durchsetzen)
- `modul_wartung_antwort(modul, oberflaeche)`
- `modul_zustand(modul, oberflaeche, u)`
- `modul_wartung_anzeige(modul, oberflaeche, u)` – Angaben zu einer (auch geplanten) Wartung für die Anzeige; Grund und Urheber nur für Administratoren
- `modul_uebersicht(u)` – Übersicht für das Dashboard und die Modulverwaltung (Aktion module_status, nur angemeldete Mitarbeiter).
- `modul_verwaltung_angaben(modul, oberflaeche, o)` – Angaben für die Modulverwaltung (nur Administratoren): Herkunft der Freigabe, mögliche Werte, Tester mit Namen

## `app/api/lib/notfall.php`

_Notfallmodus (Oberfläche_

- `notfall_dok(neu)` – Gespeicherter Zustand (je Anfrage einmal gelesen; nach Änderungen mit $neu = true)
- `notfall()`
- `notfall_aktiv()`
- `notfall_kundentext(n)`
- `notfall_wartung(modul, oberflaeche)` – Wartungseintrag einer Oberfläche im Notfall (für modul_wartung_eintrag): jede sperrbare interne Oberfläche
- `kunden_wartung_ausnahme(u)` – Wer trotz Wartung der Angebotsseite die Kundenfunktionen nutzt: angemeldete Mitarbeiter (GR-009) – im Notfall nur Administratoren
- `notfall_mail_gesperrt()` – E-Mail-Versand gesperrt?
- `notfall_anzeige(u)` – Anzeige für Status, Dashboard und Modul: alle sehen „aktiv seit“; Grund, Urheber und Wirkung nur Administratoren und Inhaber von …
- `notfall_verlauf()` – Verlauf der letzten Notfälle – ohne die Schnappschüsse „vorher“/„nachher“: die bleiben am Eintrag gespeichert (Rückweg), gehen aber nie in eine Antwort (sie …
- `notfall_wirkungen()` – Wirkungen als Text (eine Quelle für Oberfläche und Benachrichtigung) und aktuelle Zahlen zur Vorschau
- `notfall_rollen()`
- `notfall_ausloesen(me, b)` – Auslösen. $b: grund (Pflicht), wort (= NOTFALL), kundentext, firewall (Standard an), admins (nur Administratoren: auch andere Administratorsitzungen …
- `notfall_beenden(me, b)` – Beenden (Administrator).
- `notfall_rueck_felder(dok)` – Felder, die die Vorlage „Notfall“ überhaupt setzt – nur sie darf das Beenden zurücknehmen.
- `notfall_nachher(d)` – Vom Notfall geschriebener Stand.
- `notfall_rueck_einstellungen(d)` – Rückweg feldbezogen (nur innerhalb von with_lock(NOTFALL_DOK) aufrufen; jedes der beiden Dokumente wird zusätzlich unter seiner eigenen Sperre gelesen und …
- `notfall_ende(wer, einstellungenZurueck, notiz)` – Gemeinsamer Abschluss (auch für das Server-Werkzeug deploy/notfall-aus.php, das dieselbe Funktion aufruft)
- `notfall_benachrichtigen(titel, facts)` – Sofortige Benachrichtigung nach der Antwort – ohne Bündelpause, auch wenn das Ereignis ausgeschaltet ist, solange Empfänger eingetragen sind (ein Notfall …

## `app/api/lib/nutzer.php`

_Mitarbeiter-Zugänge und Passwortregeln_

**Nutzer**

- `users_load()` – Nutzerliste; bisherige Einzel-Passwort-Installation wird einmalig zum Nutzer „admin“
- `users_save(users)`
- `user_find(users, id)`
- `nutzer_hat_zugang(u)` – Mitarbeiter ohne Anmeldung (z. B. Lager): gehört zur Mitarbeiterliste (Urlaubsplanung), kann sich aber nicht anmelden – immer deaktiviert, unbrauchbares …
- `user_public(u)`
- `nutzer_stand(u)` – Prüfwert über alles, was „Mitarbeiter bearbeiten“ überschreibt.
- `nutzer_vertreter(v, alt)` – Vertreter eines Mitarbeiters (Feld „vertreter“, CRM „Mein Cockpit“: seine Kunden = Vertreter oder Vertreter 2): Nummer aus Stammdaten → Vertreter oder leer.
- `setup_allowed()` – Ersteinrichtung im Browser nur auf einem wirklich leeren System – nie, wenn Nutzerdaten vorhanden, aber nicht lesbar sind, und nie auf dem Produktivserver …
- `dummy_kosten(hashes)`
- `dummy_verify(pw, hashes)`
- `anmeldung_angleichen()`
- `login_failure(u)`
- `ghost_lock(scope, name, fail, neu)` – Fehlversuche für unbekannte Benutzernamen wie bei echten Zugängen zählen: gleiche Sperrmeldung nach gleich vielen Versuchen, damit die Antwort nicht verrät, …
- `active_admins(users)`
- `nutzer_deaktivieren(me, id, grund)` – Zugang eines Mitarbeiters deaktivieren (Modul Sicherheit → ungenutzte Konten; gleiche Wirkung wie „aktiv“ abwählen in Verwaltung → Mitarbeiter): nicht der …
- `benutzername_vorschlag(vorname, nachname, belegt)` – Benutzername aus Vor- und Nachname: „vorname-nachname“, klein, Umlaute als ae/oe/ue/ss, Akzente ohne Zeichen, Leerzeichen und Sonderzeichen werden zu „-“; …
- `mitarbeiter_ohne_zugang_anlegen(vorname, nachname, me)` – Mitarbeiter ohne Anmeldung anlegen (Schnittstelle für Module, z. B. HR-Übernahme der Urlaubsplanung).
- `nutzer_person(b, neu)` – Name, Vorname, Nachname und E-Mail eines Nutzers aus der Anfrage.
- `clean_username(v)`
- `check_password(pw, username)`
- `pw_datenleck(pw)`
- `pw_datenleck_vorab(pw)` – Vorab (vor dem Sperren der Nutzer-/Kundendaten) prüfen, damit die Anfrage beim Dienst keine anderen Anmeldungen aufhält
- `pw_datenleck_status(ok)` – Letztes Ergebnis merken (Konfigurationsprüfung zeigt, ob der Dienst erreichbar war); Fehler stören nicht
- `pw_leak_bei_anmeldung(pw, acc, merker)` – Bei der Anmeldung: bestehendes Passwort einmal je Passwort prüfen (Merker = Prüfwert des gespeicherten Hashes).
- `mail_tpl_nutzer(u, startPw, note)` – E-Mail an einen Mitarbeiter mit seinen Zugangsdaten (Verwaltung → Nutzer).

## `app/api/lib/oidc.php`

_Mitarbeiteranmeldung über Keycloak (ADR-003, GR-110) – Roadmap 7b, vorerst nur in CI und lokaler Testumgebung._

- `oidc_modus()`
- `alter_zugang_aus()` – Bisheriger Eingabebereich mit eigener Anmeldung (angebot-stafl.de/admin/) stillgelegt (Entscheidung Inhaber 23.10.2026): WA_EIGENE_ANMELDUNG=aus (Betrieb: …
- `notzugang_host()` – Host des Notzugangs: eigener Apache-Host in app-mitarbeiter (deploy/anmeldung/apache-oidc.conf, Port 8090), den Docker nur auf 127.0.0.1 des Servers …
- `eigene_anmeldung_stillgelegt()` – Gilt für diese Anfrage: Host ohne zentrale Anmeldung und alter Zugang aus
- `eingabe_adresse()` – Neuer Eingabebereich (Hinweis, Weiterleitung, Verweise in Mails) – nur https-Adressen
- `oidc_einstellung(name)` – Einstellung des Webservers (SetEnv) bzw. des Prozesses – nie aus Kopfzeilen (die heißen HTTP_…)
- `oidc_identitaet()` – Vom Webserver geprüfte Identität oder null
- `oidc_zweiter_faktor(id)` – Anmeldestärke: Den zweiten Faktor verlangen wir nur von Konten, für die er vorgeschrieben ist: Administratoren immer, übrige nach Sicherheitseinstellung bzw. …
- `oidc_stufe_ok(id, u)`
- `oidc_stufe_adresse()` – Anmeldung mit zweitem Faktor bei Keycloak anfordern (zweite Stufe; fehlt er, richtet der Mitarbeiter ihn dort ein)
- `oidc_konto(id)` – Mitarbeiterkonto zur Identität; ohne aktives Konto 403 (nicht 401 – sonst meldete der Browser sich endlos neu an)
- `oidc_admin_konto_pruefen(u, id, neu)` – Administratoren nie mit einem Keycloak-Konto, das die Verwaltung der Anwendung ändern darf (Gruppe „anwendungskonten“, Stand 16, ADR-007 Stufe 1b): sonst …
- `oidc_aktiv(u)`
- `oidc_geloescht()` – Kennungen (sub) der Keycloak-Konten gelöschter Mitarbeiter → Zeitpunkt (Dokument „oidc-geloescht“, nur wachsend und klein).
- `oidc_geloescht_merken(sub)`
- `oidc_nutzer()` – Angemeldeter Mitarbeiter auf einem Keycloak-Host.

**Leerlauf über alle Adressen (seit 04.11.2026)**

- `oidc_aktiv_schluessel(id)`
- `oidc_aktivitaet()`
- `oidc_leerlauf(id)` – Abgelaufen?
- `oidc_aktivitaet_merken(id)`
- `oidc_anmeldung_merken(u, authTime)` – Letzte Anmeldung am Mitarbeiterkonto (lastLogin) = Anmeldezeitpunkt bei Keycloak (auth_time) – für „letzte Anmeldung“ und ungenutzte Konten (Modul Sicherheit).

**Ablauf und Beenden von Sitzungen auf Keycloak-Hosts**

- `oidc_abmeldungen()`
- `oidc_abmeldung_merken(sids, uids)` – Beendete Sitzungen vermerken (Keycloak-sid bzw. Mitarbeiter-Kennungen)
- `oidc_ende_zeit(id, u)` – Zeitpunkt, bis zu dem eine Anmeldung bei Keycloak nicht mehr genügt, und Grund ('inaktiv' \| 'beendet'); 0 = keiner
- `oidc_erneuern(u, grund, ende, authTime)` – Erneute Anmeldung bei Keycloak verlangen; Schutz vor Endlosschleifen wie bei der zweiten Stufe (3 in 10 Minuten)
- `oidc_sitzung_vermerken(regSid, kcSid)` – Keycloak-Sitzung (sid) am Eintrag im Sitzungsregister vermerken – für „Sitzung beenden“
- `oidc_gesehen()` – Sitzungsregister aktuell halten (Anzeige „zuletzt aktiv“, Adresse) – wie bei der bisherigen Anmeldung
- `oidc_abmelde_adresse()` – Abmelden auf einem Keycloak-Host: eigene Sitzung beenden; der Browser meldet sich danach über das Modul bei Keycloak ab (beendet die zentrale Sitzung, …
- `oidc_neu_anmelden_adresse()` – Erneute Anmeldung bei Keycloak statt eigener Passwortabfrage (ADR-003: max_age=0).
- `oidc_neu_anmelden()`

## `app/api/lib/passkey.php`

_Passkeys (WebAuthn) für Mitarbeiter-Zugänge – ohne Fremdbibliothek._

- `b64u_enc(bin)`
- `b64u_dec(s)`
- `has_passkeys(u)`
- `has_second_factor(u)` – Zweiter Faktor vorhanden: Authenticator-App oder mindestens ein Passkey
- `passkey_ref(pk)` – Kurzer Verweis für die Oberfläche (statt der Credential-ID)
- `passkey_public(u)`
- `passkey_host()` – Relying Party = aufgerufener Host ohne Port (keine IP-Adressen – WebAuthn erlaubt sie nicht)
- `passkey_rp_id()`
- `passkey_origin()`

**Minimaler CBOR-Leser (RFC 8949): Zahlen, Byte-/Textfolgen, Listen, Maps, einfache Werte**

- `cbor_decode(data, pos, depth)`
- `cbor_need(data, pos, n)`
- `cbor_half(h)`

**Schlüssel: COSE → PEM**

- `der_len(n)`
- `der(tag, body)`
- `der_uint(bin)`
- `pem_public(spki)`
- `cose_to_pem(k)` – Liefert [alg, PEM]; nur ES256 (P-256) und RS256

**Authenticator-Daten**

- `passkey_auth_data(ad, attested)` – Prüft rpIdHash und die Flags UP + UV; mit $attested zusätzlich AT und liest Credential-ID und Schlüssel
- `passkey_client_data(raw, type, challenge)` – clientDataJSON: Art, Anfrage (Challenge) und Herkunft prüfen
- `passkey_challenge(kind, extra)` – Neue Anfrage (Challenge) in der Sitzung ablegen: $kind = 'pkReg' \| 'pkAuth'
- `passkey_take(kind)` – Anfrage einmalig entnehmen (gilt 5 Minuten)
- `passkey_create_options(u, challenge)` – Optionen für navigator.credentials.create()
- `passkey_verify_registration(b, challenge)` – Registrierung prüfen; liefert den zu speichernden Eintrag (ohne Name)
- `passkey_signature_ok(pk, authData, clientDataRaw, sig)` – Signatur einer Anmeldung prüfen (Daten bereits auf Herkunft/Challenge geprüft)
- `passkey_get_options(challenge, u)` – Optionen für navigator.credentials.get(); ohne Nutzer: auffindbare Schlüssel (leere allowCredentials)
- `passkey_name(v, u)` – Name eines Passkeys (Vorgabe „Passkey N“)

## `app/api/lib/pdf.php`

_Schlanker PDF-Erzeuger (ohne Fremdbibliothek)_

- `__construct(w, h)`
- `addPage()`
- `pageCount()`
- `enc(s)` – UTF-8 → Windows-1252 (nicht darstellbare Zeichen werden „?“)
- `width(s, size, bold)`
- `wrap(s, size, max, bold)` – Zeilenumbruch nach Wörtern; zu lange Wörter werden hart getrennt
- `esc(t)`
- `col(hex)`
- `y(y)`
- `text(x, y, s, size, bold, color, align)` – Text an Grundlinie y; align: l, r (x = rechter Rand)
- `rect(x, y, w, h, fill)`
- `line(x1, y1, x2, y2, lw, color)`
- `jpeg(file, x, y, w)` – JPEG einbinden (Breite in pt; Höhe aus dem Seitenverhältnis); liefert die Höhe
- `output(title)`

## `app/api/lib/postausgang.php`

_Postausgang von innen (ADR-007, Zielarchitektur Kundenseite Regel 4)_

- `postausgang_nicht_zugestellt(fehler)`
- `postausgang_wiederholbar(j)`
- `postausgang_warteschlange()` – Kundenseite: Aufträge nur ablegen, nie selbst senden
- `postausgang_ablegen(art, daten)` – Auftrag ablegen.
- `postausgang_liste()`
- `postausgang_kuerzen(liste)`
- `postausgang_stand()` – Stand des Dienstes: Lebenszeichen und ob ein Postfach eingerichtet ist (die Kundenseite kann das selbst nicht prüfen)
- `postausgang_versand_bereit()`
- `postausgang_lauf(jetzt)` – Ein Durchgang des Dienstes: fällige Aufträge abarbeiten, Lebenszeichen schreiben, gelegentlich alle Vorgänge prüfen.
- `postausgang_durchsicht(r)` – Durchsicht: Vorgänge mit offenen Versandaufträgen ohne Auftrag in der Liste (z. B. Abbruch zwischen Speichern und Ablegen).
- `postausgang_ausfuehren(a)`
- `postausgang_ereignisse(items)` – Ereignisse der Kundenseite: nur Sicherheitsereignisse (Anmeldesperre, Datenleck …), Texte gekürzt – Empfänger bestimmen die internen Einstellungen …
- `postausgang_hinweis(a)` – Abmeldehinweis: Kunde aus den internen Stammdaten (nur die Kennung kommt aus dem Auftrag); nur wenn die Änderung dort auch gespeichert ist.
- `postausgang_bestellung(nr, versuche)` – Bestellwunsch: offene Versandaufträge senden; sicher nicht zugestellte nach POSTAUSGANG_WIEDERHOLEN erneut versuchen.
- `postausgang_anlauf(a)` – Vor dem Versand eines Auftrags zählen, zum wievielten Mal er begonnen wird: Bricht der Dienst dabei ab, zählt nur dieser Auftrag, nicht die übrigen fälligen
- `postausgang_abhaken(a, sekunden)` – Auftrag aus der Liste nehmen; mit $sekunden kommt er nach dieser Zeit erneut dran

## `app/api/lib/protokoll.php`

_Protokoll, Änderungstexte, Anmeldeversuche_

**Protokoll**

- `protokoll_verwerfen(log, n)` – $n Einträge verwerfen: zuerst die ältesten gelungenen Kundenanmeldungen, dann die ältesten selbst gesetzten Kunden-Passwörter, dann die ältesten übrigen; der …
- `protokoll_kuerzen(log)` – Monatsdokument auf die Grenzen bringen: Einträge verwerfen (protokoll_verwerfen) und das im Dokument vermerken (ein Eintrag je Monat, er wird fortgeschrieben …
- `protokoll_kundenseite()` – Getrenntes Protokoll (ADR-007 Stufe 2d, ab Trennstufe 4): Die Kundenseite (ohne internen Ordner) schreibt ihre Einträge in „kundenprotokoll/JJJJ-MM“ im …
- `protokoll_beide()`
- `protokoll_monat(m)` – Einträge eines Monats (zeitlich sortiert) – auf der Mitarbeiterseite ab Trennstufe 4 beide Protokolle zusammen
- `protokoll_details(d)` – Einzelheiten eines Eintrags sind immer eine Liste von Änderungen {k, code, name, f, from, to}.
- `protokoll_grenze(jetzt)` – Ältester aufbewahrter Monat (JJJJ-MM): laufender Monat minus PROTOKOLL_MONATE
- `protokoll_monate()` – Monate des Protokolls, die aufbewahrt werden (neueste zuerst) – Protokollansicht bietet nur diese an
- `protokoll_aufraeumen()` – Monatsdokumente vor der Grenze löschen; liefert die entfernten Monate (aufsteigend).
- `protokoll_maskieren(entries, me, abwehr)`
- `audit(a, s, d, who, merge)`
- `price_text(p)`
- `sale_text(sale)`
- `variant_text(v, oid)`
- `alts_text(alts)`
- `changes_between(a, b)` – Änderungen zwischen zwei Ständen als Liste {k, code, name, f, from, to}
- `changes_merge(old, new)` – Neue Änderungen in einen bestehenden Eintrag einarbeiten: Ausgangswert bleibt, Endwert wird aktualisiert
- `changes_summary(d)`
- `proxy_adressen_merken(name, adr, familie)` – Zuletzt aufgelöste Adressen eines Proxy-Namens (im Datenordner, sonst im Temp-Ordner; nur vom Server selbst geschrieben, getrennt nach IPv4/IPv6).
- `trusted_proxy(ip)`
- `client_ip()`
- `client_key()` – Schlüssel für Fehlversuche: IPv4 je Adresse, IPv6 je /64-Netz (ein Anschluss hat meist ein ganzes /64 – sonst könnte man durch Wechseln der Adresse beliebig …
- `logins_alle()` – Fehlversuche und Sperren beider Seiten (Mitarbeiterseite ab Trennstufe 5: eigene innen und die der Kundenseite) – für Übersichten
- `attempts_key(bereich)` – Bereiche: 'mitarbeiter' (Anmeldung im Eingabebereich), 'kunde' (Kunden-Login mit Passwort), 'kundelink' (Links aus Kunden-E-Mails: ein schon benutzter oder …
- `attempts_wer(name)`
- `attempts_check(bereich)`
- `attempts_record(ok, bereich, name)` – $name: Benutzername des Versuchs ('' = ohne Namen, z. B. Einmal-Links – wird nie durch eine Anmeldung zurückgenommen)

## `app/api/lib/rechte.php`

_Nutzerrechte: was eine Rolle bzw. ein einzelner Nutzer im Eingabebereich sehen und tun darf._

**Rechtekatalog: PERMS + Modulzugang je Kachel**

- `perms_katalog()`
- `recht_modul(key)` – Modul eines Rechts: Zuordnung aus regeln/berechtigungen.toml (erzeugt: RECHTE_MODUL), sonst Präfix „<modul>.“

**Rollen**

- `rollen_dok(neu)`
- `rollen_eigene()`
- `rolle_existiert(id)`
- `rolle_name(id)`
- `rolle_stand(id, roles)` – Stand einer Rolle (Name, Beschreibung, Rechte): Die Seite schickt ihn beim Speichern zurück – hat inzwischen jemand anders dieselbe Rolle geändert, lehnt …
- `user_rollen(u)` – Alle Rollen eines Mitarbeiters (bekannte, ohne Doppelte); Administrator nur als Hauptrolle
- `rollen_text(u)`
- `rights_roles()` – Rechte je Rolle (Standardrollen gespeichert oder Standard, dazu die eigenen Rollen).
- `rights_clean(list)`
- `rights_close(perms)` – Voraussetzungen ergänzen (wer bearbeiten darf, darf auch sehen)
- `user_perms(u, roles)` – Wirksame Rechte eines Nutzers: alle Rollen + erlaubt − verboten (Administrator: alle)
- `may(u, perm)`
- `require_perm(perm, write)`
- `require_perm_confirmed(perm, key)` – Wie require_admin_confirmation, aber für ein Recht statt der Administratorrolle.

**Modulzugang durchsetzen (GR-103: serverseitig, nicht über die Kachel)**

- `modul_zugang_frei(u, modul, perms)`
- `require_modulzugang(modul, write)` – Angemeldet UND Modulzugang „<modul>.zugang“ – unabhängig vom Host der Anfrage (GR-103).
- `modul_host_frei(u, modul)`
- `anfrage_modul(aktion)` – Modul der Oberfläche dieser Anfrage: der Host (Webserver: WA_OBERFLAECHE, nie aus Kopfzeilen) – sonst die Oberfläche der Aktion, außer dem gemeinsamen …
- `modul_zugang_durchsetzen(aktion)` – Geprüft werden zwei Module: das des Hosts (anfrage_modul) und das der Aktion selbst – dessen Daten sie liest und schreibt.
- `rights_catalog()`
- `rollen_liste(roles, users)` – Rollenübersicht für die Verwaltung (Administrator): Rechte, Name, Anzahl Mitarbeiter
- `rechte_module()` – Module für die Rechte-Übersicht: Kachel-Module in Dashboard-Reihenfolge, dazu „plattform“ für Rechte ohne Modul
- `rechte_schreiben(roles, kat, me)` – Dokument „rechte“ schreiben: Revision hochzählen und ein Speichern auf veraltetem Lesestand ablehnen – wie gruppen_speichern.
- `rechte_rev()`

## `app/api/lib/server-lage.php`

_Server im Sicherheitszentrum (Plattformkern, docs/plattform/modul-sicherheit.md Abschnitt 12)_

- `server_meldung_lesen(roh, jetzt)` – Meldung prüfen: {Wort: [Angaben je Zeile], ungueltig: Zahl der verworfenen Zeilen} oder null, wenn sie unvollständig ist
- `server_meldung_eintragen(m, jetzt)` – Geprüfte Meldung eintragen.
- `server_neu(l, was, tage, jetzt)` – Zum ersten Mal gesehen – oder nach mehr als $tage Tagen wieder?
- `server_lage()`
- `server_zahl(n, eins, viele)`
- `server_werkzeug(modus)` – Aufruf vom Server (deploy/server-ereignisse.sh): „melden“ liest die Meldung von der Standardeingabe, „aus“ vergisst den Server.
- `server_karte(stunden)` – Karte „Server“ im Reiter „Abwehr“: {stufe, wert, zeilen[{stufe, text}], befehl}.
- `server_luecken(l)` – Was in den Meldungen fehlt oder veraltet ist – die Karte sagt dann nicht „in Ordnung“
- `server_quelle()` – Stand für „Was hier zusammenläuft“: [Stufe, Text, Zeit] – hier zählt nur, ob die Meldungen vollständig ankommen

## `app/api/lib/serverwerkzeug.php`

_Grundlage der Notfallwerkzeuge, die der Betreiber auf dem Server aufruft (deploy/passwort-zuruecksetzen.php, ip-freigabe-aus.php, wartung-aus.php, notfall-aus.php): lädt die Funktionen der Anwendung ohne Anfrage und …_

- `werkzeug_vermerk(art, text, aenderungen)` – Eingriff im Protokoll vermerken (je nach Art mit Benachrichtigung, wie jeder andere Vorgang).

## `app/api/lib/sicherheit.php`

_Sicherheitseinstellungen, Länder-/IP-Sperre, Zwei-Faktor, Sitzungsregister, Wartungsmodus_

**Sicherheitseinstellungen**

- `bestaetigung_noetig(key)`
- `bestaetigung_sekunden()` – Wie lange eine Passwortbestätigung gilt (Sekunden)
- `bestaetigung_katalog()`
- `sec()`
- `geo_land_unbekannt(ip)` – Öffentliche Adresse, für die die Länderdatenbank kein Land kennt (interne Adressen und fehlende Datenbank: false)
- `geo_blocked(ip, S)` – Ländersperre: Land, wegen dem diese Adresse nach den Einstellungen $S gesperrt ist (ISO-Code, GEO_UNBEKANNT = ohne erkennbares Land), sonst null.
- `geo_count(cc)`
- `ip_in(ip, cidr)`
- `ip_allowed(ip, list)`
- `valid_cidr(c)`
- `twofa_required(u)` – Pflicht zum zweiten Faktor: nach Sicherheitseinstellung (off\|admins\|all) oder einzeln vom Administrator gesetzt (Nutzerfeld twofaPflicht, optional – fehlt …
- `sec_zweiter_faktor_sicher(u)` – Zweiter Faktor sicher: eigener Faktor am Konto, oder Keycloak-Konto, für das die Anwendung ihn bei jeder Anmeldung verlangt (oidc_stufe_ok: Administratoren …
- `is_https()`

**Zwei-Faktor (TOTP, RFC 6238)**

- `b32_encode(bin)`
- `b32_decode(s)`
- `totp_at(secret, step)`
- `totp_check(secret, code, last)` – Liefert den verwendeten Zeitschritt oder null; jeder Code gilt nur einmal
- `recovery_codes()`
- `rc_hash(c)`

**Sitzungsregister**

- `sess_prune(list)`
- `sess_register(u)`
- `sess_remove(match)`

**Wartungsmodus**

- `wartung()` – Wirksame Wartung der Angebotsseite: im Notfallmodus (lib/notfall.php) immer – mit dessen neutralem Kundenhinweis, ohne Urheber („notfall“ = true) –, sonst …
- `wartung_gespeichert()` – Von Hand eingeschaltete Wartung (Dokument „wartung“) – unabhängig vom Notfallmodus, bleibt nach dessen Ende bestehen
- `sec_clean(b, old, me)` – Sicherheitseinstellungen prüfen und vollständig zurückgeben (Speichern, Vorlagen, Import) – $me = handelnder Administrator

## `app/api/lib/sitzung.php`

_Mitarbeiter-Sitzung, Rollen, Passwortbestätigung, CSRF_

**Sitzung**

- `sitzung_cookie_name()`
- `sitzung_vorhanden()` – Liegt überhaupt eine Sitzung vor – läuft schon eine oder legt der Browser eine Kennung im Cookie vor (wie start_session() sie liest)?
- `start_session()`
- `bg_request()` – Automatische Abfragen im Hintergrund (Abgleich mit anderen Bearbeitern) zählen nicht als Aktivität – die Abmeldung nach Inaktivität bleibt wirksam.
- `current_user()`
- `require_auth(write, role)`
- `sign_in(u)`
- `me_payload(u)`
- `user_update(id, fn)` – Nutzer innerhalb der Sperre ändern und speichern
- `mark_admin_confirmed(u)`
- `confirmation_locked(u)`
- `require_admin_confirmation(key)` – $key: Aktion im Katalog BESTAETIGUNG (lib/sicherheit.php) – ist die Bestätigung abgeschaltet, genügt die Administrator-Anmeldung
- `confirm_password(me, password, invalidStatus)` – Gemeinsame, kontoweite Bremse für Passwortbestätigungen; nie durch neue Sitzungen zurücksetzen.
- `keep_current_session(u)` – Nach Änderungen am zweiten Faktor nur die bestätigende Sitzung behalten.
- `require_csrf()` – CSRF-Token der Kopfzeile gegen das der Sitzung; 403 mit code „csrf“ (wertet derzeit keine Oberfläche aus – das QS-Organigramm holt nach jedem 403 einmal ein …

## `app/api/lib/startseite.php`

_Startseite des Dashboards (Gestaltung „C2“)_

- `startseite_tage(datum, heute)` – Hilfen für die Anbieter der Module: Tage von heute bis zu einem Datum und die Gruppe eines Punkts
- `startseite_art(tage, vorlauf)` – '' = (noch) kein Punkt für die Startseite
- `startseite_de(datum)` – Kurzform eines Datums für Texte: „06.11.“
- `startseite_module(me)` – Module mit nutzbarer Kachel (wie die Kacheln des Dashboards: Modulzugang, Freigabe, Wartung)
- `startseite_punkt(p, modul)`
- `startseite_heute(me)`
- `startseite_vergleich(a, b)` – Überfällig vor heute vor demnächst; innerhalb nach Datum (ohne Datum zuletzt), dann Reihenfolge der Module
- `startseite_zuletzt(me, module)` – Eigene letzte Änderungen aus dem Protokoll (laufender und vorheriger Monat), je Text nur die neueste
- `startseite_aktionen(me, module)`
- `startseite_favoriten_pruefen(liste)` – Favoriten prüfen: nur Module mit Kachel, ohne Doppelte, höchstens STARTSEITE_FAVORITEN_MAX; null = zurück zum Standard

## `app/api/lib/virenpruefung.php`

_Virenprüfung (Plattformkern, GR-113): prüft jede hochgeladene Datei mit ClamAV, bevor die Dateiablage sie speichert (Aufruf: ablage_teil in lib/dateiablage.php – der einzige Weg, auf dem Dateien von Nutzern in die …_

- `viren_adresse()`
- `viren_pflicht()`
- `viren_befehl(befehl, frist, senden)` – Einen Befehl an den Scanner schicken und seine Antwort liefern.
- `viren_scannen(fh)` – Eine offene Datei prüfen: ['sauber', ''], ['fund', Name der Signatur] oder ['unvollstaendig', Grenze].
- `viren_schreiben(s, daten)` – Alles schreiben (fwrite nimmt bei vollem Puffer nur einen Teil an); false, wenn die Gegenstelle nicht mehr annimmt
- `viren_pruefen(pfad, name, bereich)` – Hochgeladene Datei vor dem Ablegen prüfen; kehrt nur zurück, wenn sie gespeichert werden darf.
- `viren_stand()` – Zustand für Anzeige und Überwachung: ['stufe' => ok\|warn\|bad\|info, 'wert' => kurz, 'text' => Satz]
- `viren_stand_abfragen()`
- `viren_ueberwachen()` – Störung melden, bevor sie jemandem beim Hochladen auffällt – veraltete Signaturen fielen sonst nie auf.
- `viren_testen(testvirus)` – Selbsttest für Sicherheit → System: findet der Scanner die harmlose Testdatei EICAR, und lässt er eine gewöhnliche durch?

## `app/api/lib/xlsx.php`

_Excel-Dateien (Office Open XML) ohne PHP-Erweiterung „zip“ – das Produktions-Image hat sie nicht._

- `zip_unkomprimiert(dateien)` – ZIP-Archiv aus [Name => Inhalt], unkomprimiert (Methode „stored“) und ohne Zeitstempel: gleiche Inhalte ergeben dieselbe Datei
- `xl_spalte(n)` – Spaltenbuchstaben zur Spalte ab 0: 0 → A, 25 → Z, 26 → AA
- `xl_text(t)` – Text für eine Zelle: maskiert, Steuerzeichen entfernt (in XML nicht erlaubt)

## `app/api/mail.php`

_E-Mail-Versand über einen SMTP-Server (z._

- `env_str(k)`

**Verschlüsselung des gespeicherten Postfach-Passworts**

- `mail_key_datei()` – Eigener Ordner für den Schlüssel (WA_GEHEIM_DIR, ADR-007): nur in app-mitarbeiter und im Dienst „postausgang“ eingebunden, nicht in der Kundenseite – die …
- `mail_key(create, ort)` – $ort: 'geheim' (eigener Ordner), 'daten' (bisheriger Ort im Datenordner) oder '' (kein Schlüssel)
- `mail_bindung(a)` – Bindung an das Postfach (Format v2, ADR-007): Das verschlüsselte Passwort gilt nur für denselben Server, Port, dieselbe Verschlüsselung und denselben …
- `mail_encrypt(plain, konto)`
- `mail_decrypt(enc, konto)`
- `mail_account(konto)`
- `mail_cfg_aus_konto(a, source)` – Versanddaten aus einem gespeicherten Postfach (Passwort entschlüsselt; passError, wenn das nicht geht)
- `mail_konto_view(a)` – Anzeige eines gespeicherten Postfachs für die Verwaltung – nie das Passwort, nur ob eines gespeichert ist
- `mail_cfg_intern()` – Versand für interne E-Mails (nur an Mitarbeiter): eigenes Postfach, sonst das Kunden-Postfach (oder null)
- `mail_cfg()` – Mail-Konfiguration oder null, wenn der Versand nicht eingerichtet ist
- `mail_base_url()` – Basisadresse der Angebotsseite für Links in E-Mails – nie aus dem Host-Header der Anfrage
- `mail_clean_header(s)`
- `mail_enc_header(s)`
- `mail_addr(email, name)`
- `mail_build(cfg, to, toName, subject, text, html, extra, anhaenge)` – Vollständige Nachricht (Text + HTML), optional mit Anhängen [{name, type, data, cid?}] (dann multipart/mixed); mit 'cid' eingebettet (multipart/related, im …
- `__construct(cfg)`
- `err(m)`
- `read()`
- `cmd(c, ok, what)`
- `ctx()`
- `open()`
- `connect()`
- `send(to, message)`
- `close()`

**Vorlagen**

- `mail_h(s)`
- `mail_logo_anhang(html)` – Logo als eingebettetes Bild, wenn das HTML es nutzt (mail_build hängt es dann selbst an)
- `mail_rahmen_html(title, bereich, ueberschrift, bodyHtml, signature, footer, footHtml, zusatz)`
- `mail_layout(title, bodyHtml, signature, footer, footHtml)`
- `mail_layout_einladung(title, bereich, ueberschrift, bodyHtml, signature, footer, schritte)` – Einladungen, Passwort-Links und interne Mails: dazu Bereich (unter dem Briefkopf), Überschrift und kurze Schritte, nummeriert untereinander (auch auf …
- `mail_button_gross(url, label)` – Großer Knopf (Einladung, Portal-Link): kantig, Serifenschrift
- `mail_feld(label, wert)` – Hervorgehobene Angabe (z. B. Benutzerkennung)
- `mail_button(url, label)`
- `mail_greeting(c)`

## `app/api/storage.php`

_Shared persistence for HTTP and maintenance tools._

**Speicherbereiche (ADR-007 Stufe 2)**

- `store_stufe()` – Trennstufe (Inhalt von daten-intern/.daten-intern, sonst daten/.daten-getrennt): 0 = nicht getrennt, 1 = interne Dokumente getrennt (Stufe 2a), 2 = …
- `store_getrennt()`
- `store_bereich(name)`
- `store_intern_pfad()` – Eingerichteter interner Datenordner aus der Umgebung (ohne Prüfung des Kennzeichens; '' = Kundenseite)
- `store_ordner(bereich)` – Ordner eines Bereichs; Kundenseite (kein WA_DATEN_INTERN) → StoreKeinZugang für „intern“
- `store_innen()` – Sieht dieser Server die internen Dokumente?

**Veröffentlichte Dokumente (ADR-007 Stufe 2c, ab Trennstufe 3)**

- `store_veroeffentlicht(name)`
- `store_schreibschutz(name)`
- `store_kopie(name)` – Kopie im gemeinsamen Ordner auf den internen Stand bringen – in einer laufenden Transaktion erst nach deren Abschluss (dann mit dem Stand nach dem Abschluss, …
- `store_kopien_schreiben()`
- `store_roh(name, bereich)` – Gespeicherter Inhalt (JSON-Text) und Zeitstempel eines Dokuments in einem bestimmten Bereich – ohne Einteilung nach Seite
- `store_roh_schreiben(name, bereich, json)`
- `store_kopien_abgleichen()` – Postausgang (und Mitarbeiterseite): alle Kopien mit dem internen Stand vergleichen und abweichende wiederherstellen.

**Je Seite getrennte Dokumente (ADR-007 Stufe 2e, ab Trennstufe 5)**

- `store_je_seite(name)`
- `store_aussen_lesen(name)` – Mitarbeiterseite: Dokument der Kundenseite (null bis Trennstufe 5 – dann gibt es nur eines, das store_read schon liefert)
- `store_aussen_aendern(name, fn)` – Mitarbeiterseite: Dokument der Kundenseite unter deren Sperre ändern ($fn bekommt den Inhalt und liefert den neuen)
- `store_sichtbar(name)` – Kann dieser Server das Dokument lesen?
- `store_spur(name)` – Prüfhilfe (nur Tests, WA_SPUR_INTERN=1): Kundenseite fragt ein internes Dokument an – ins Serverprotokoll.
- `store_path(name)`
- `store_mode(bereich)`
- `store_db(bereich)`
- `store_sql(name)`
- `store_read(name)`
- `store_read_gemerkt(name)` – Lesen mit Merken für die Dauer einer Anfrage – nur für kleine, selten geänderte Dokumente, die Schleifen über alle Kunden je Kunde mehrfach brauchen …
- `store_write(name, data)`
- `store_delete(name)`
- `store_mtime(name)`
- `store_names(prefix)`
- `store_commit(bereich)` – Offene Transaktionen je Bereich ($GLOBALS['store_tx'] = ['haupt' => true, …]; leer = keine)
- `store_rollback(bereich)`
- `store_beitreten(b)` – Schreiben in einen Bereich ohne eigene Transaktion, während in einem anderen eine läuft (z. B. Veröffentlichen: Entwurf innen, Angebot bis Trennstufe 2 …
- `with_lock(name, fn)`
- `with_lock_in(b, name, fn)` – Sperre bzw. Transaktion eines Dokuments in einem bestimmten Bereich (with_lock wählt den Bereich nach der Einteilung).
- `store_sperre_in(b, name, fn)`
- `store_stats()` – Kennzahlen für die Übersicht im Eingabebereich (beide Bereiche, soweit diese Seite sie sieht)

## `app/assets/admin-rollen.js`

_Wochenangebot – Eingabebereich, Verwaltung → Rollen und Rechte (nur Administratoren) Eigene Rollen anlegen, umbenennen, kopieren und löschen; je Rolle und Modul eine Stufe (Kein Zugang · Ansehen · Bearbeiten · Voll), …_

**Module und Stufen**

- `stufeVon(set, mid)` – Stufe eines Moduls aus einer Rechteliste; „angepasst“, wenn sie keiner Stufe entspricht (sensible Rechte zählen nicht), „nurzugang“, wenn nur die Kachel …
- `stufeSetzen(mid, st)`

**Entwurf**

- `neuerEntwurf(id, kopie)`
- `aenderungen()`

**Bausteine**

- `stufenHTML(m, gross)`
- `listeHTML()`
- `kopfHTML()`
- `blickHTML(aktiv)`
- `zeilenHTML(aktiv)`
- `rechtHTML(p, m)` – Ein Recht: Schalter, Bezeichnung, Erklärung (falls im Katalog), Voraussetzung, Vorschau-Bild
- `detailHTML(m)`

**Rollen vergleichen**

- `vergleichHTML()`

**Zeichnen**

- `aktivesModul()`
- `zeichnen()`
- `neuZeichnen(fokus, ersatz)` – Neu zeichnen und den Fokus auf dem bedienten Element halten (Tastatur, Bildschirmleser)
- `standAktualisieren()`
- `weiterOhneSpeichern()`
- `laden(id)`
- `nachKonflikt()` – Jemand anders hat diese Rolle inzwischen geändert (409) oder gelöscht (404): neuen Stand laden, die eigenen Änderungen bleiben.

## `app/assets/detailkarte.js`

_STAFL-Plattform – Detailkarte (Straßen, Gebäude, Ortsnamen) vom eigenen Server Gemeinsame Kartenkomponente für die CRM-Karte und die Auswertung der Verwaltung._

- `webgl()`
- `verfuegbar(karte)` – Kartendatei vorhanden?
- `skript(src)`
- `laden()`
- `stil(art, karte, raster)` – Stil der Karte.
- `geojson(punkte)`
- `erstellen(el, opt)`

## `app/assets/format.js`

_Zahlen, Beträge, Mengen, Prozente und Datum – EIN Format für alle Seiten der Plattform (Auftrag des Inhabers 02.11.2026_

- `nf(min, max)`
- `wert(v)`
- `runden(n, stellen)` – Kaufmännisch runden wie der Server (PHP round): 12,345 → 12,35, auch wenn die Binärzahl knapp darunter liegt
- `glatt(x)` – Ganzzahl wie PHP round() auf dem Server, z. B. Cent: erst die Binärdarstellung glätten (1,005 × 100 = 100,4999… → 101), halbe Werte von der Null weg (−100,5 …
- `zahl(v, min, max)` – Zahl mit min…max Nachkommastellen, echtes Minus; -0 wird 0
- `mitEinheit(s, einheit)`
- `euro(v)`
- `euroKachel(v)`
- `euroKg(v)`
- `kg(v)`
- `kgSumme(v)`
- `prozent(anteil)` – Anteil als Bruch (0,123 → 12,3 %)
- `vorzeichen(n, s)`
- `veraenderung(anteil)` – Veränderung als Bruch (0,123 → +12,3 %)
- `pp(anteil)` – Differenz zweier Anteile in Prozentpunkten (0,012 → +1,2 Pp)
- `differenz(v, einheit, min, max)` – Differenz mit Vorzeichen in einer Einheit (z. B. Preisänderung: +0,50 €/kg)
- `alsDatum(d)`
- `datum(d)`
- `datumZeit(d)`
- `csvText(v)` – CSV-Text: was Excel als Formel liest (=, +, @, Tab, „-“ außer einer reinen Zahl wie „-12,5“), beginnt mit einem Apostroph (CSV-Injection) – Anführungszeichen …
- `kw(woche, jahr)`

## `app/assets/rahmen.js`

_STAFL-Plattform · Gemeinsamer Rahmen_

- `ziel(k, alle, host)` – Ziel eines Eintrags bzw. einer Kachel.
- `art(m)` – frei = nutzbar (Verweis); aus = Wartung oder abgeschaltet ohne Zugang; bald = noch nicht freigegeben
- `sichtbar(module)` – Sichtbare Module in der Reihenfolge des Registers (wie die Kacheln des Dashboards)
- `initialen(name)` – Initialen: erste Buchstaben der ersten beiden Namensteile („Erika Editor“ → „EE“)
- `eintrag(m, alle, host, aktiv)`
- `gruppe(titel, liste)`
- `menue(auf, fokus)`
- `designFenster()` – Fenster „Design wählen“ (Inhaber 07.12.2026): Vorschau je Design, ein Klick stellt um und speichert am Konto (theme.js: STAFL_THEME.design).
- `aufklappen(auf, sofort)`
- `feststellen(fest, merken)`
- `leisteBinden(nav)` – Ereignisse einmal je Leiste (zeichnen() kann mehrfach laufen)
- `mobilkopf(start)` – Kopfzeile am Handy (nur unter 900 px sichtbar): Menüknopf und Logo; einmal je Seite
- `startKnopf(start, aktiv, modul)` – „Start“ im Kopf der Seiten aus den Bausteinen des Rahmens (.r-seitenkopf, z. B. Versand, Container-Import): derselbe Knopf .stafl-zurueck wie auf allen …
- `zeichnen(o)` – Leiste zeichnen. o.module Liste aus module_status (data.module) o.aktiv 'start' oder die Modul-ID der Seite o.nutzer Konto aus status (name, rollenName) …
- `entfernen()` – Leiste entfernen (z. B. nach dem Abmelden): Seite wieder ohne Rahmen
- `holen(action, body, csrf)`
- `selbst(wunsch)`
- `zahlen(z)` – Zahlen offener Punkte je Anwendung an den Einträgen der Leiste (nur Dashboard): {crm: {offen: 3, ueberfaellig: 1}, …}. Rot, wenn etwas überfällig ist; in der …
- `suche(liste)` – Suche: Dialog mit Eingabefeld und Trefferliste (Tastatur: ↑ ↓ Enter; Escape oder Kreuz schließt, ein Klick daneben nicht).
- `sucheDialog()`
- `sucheZeigen()`
- `sucheOeffnen()`

## `app/assets/suche.js`

_Textsuche – EINE Regel für alle Suchfelder der Plattform (Prüfung der Suchfunktionen, Auftrag des Inhabers 10.11.2026)._

- `passt(suche, text)`

## `app/assets/theme.js`

_Erscheinungsbild vor dem ersten Zeichnen anwenden (Design, Hell/Dunkel, einfache Darstellung – ohne Inline-Skript, wegen Content-Security-Policy) und gemeinsames Verhalten aller Seiten_

- `lesen(k)`
- `schreiben(k, v)`
- `softwareGrafik()` – Zeichnet der Browser ohne Grafikkarte?
- `automatisch()`
- `anwenden()`
- `staflEintrag(id)`
- `staflDesign(id)`
- `zaehlt(d, t)`
- `zeigen()`
- `frei(d)` – Gespeichert: Seiten, deren Fenster nach erfolgreichem Speichern offen bleibt, melden das (STAFL_FENSTER.gespeichert); Abschicken allein zählt nicht – schlägt …
- `oben()`
- `start()`
- `setzen(wert)`
- `merken(felder)` – felder: { theme } und/oder { design } – ein Aufruf, damit Helligkeit und Design am Konto nie auseinanderlaufen
- `designSetzen(id)`
- `dunkel()`
- `pruefen(el)`
- `anmelden()`
- `start()`

## `deploy/anmeldung/theme/stafl/login/resources/js/stafl-otp.js`

_STAFL-Plattform – Einmalcode-Felder der Anmeldeseite (Felder mit data-stafl-otp_

- `nurZiffern(wert)`
- `bereinigen(feld)`
- `einrichten(feld)`
- `einmalAbsenden(form)` – Jedes Anmeldeformular nur einmal absenden.
- `freigeben(form)` – Keycloaks Vorlage sperrt beim Absenden auch den Knopf selbst (onsubmit) – beides zurücknehmen
- `start()`

## `deploy/bereitstellen.py`

_Bereitstellung eines Stands_

- `version(inhalt)`
- `ausgeliefert(rel)` – Gehört die Datei (Pfad unter app/) zur Prüfliste?
- `ist_seite(rel)`
- `ziel(seite, pfad)` – Pfad einer Einbindung relativ zu app/ (wie im Browser aufgelöst).
- `stempeln(seite, inhalt, dateien, fehlend)` – HTML-Seite mit Versionsnummern aus dem Inhalt der eingebundenen Dateien (fehlt eine Datei: ohne Nummer).
- `ersetzen(m)`
- `ohne_versionen(inhalt)`
- `bereitstellung(dateien)` – dateien: Pfad unter app/ → Inhalt (wie im Commit).
- `php_text(s)`
- `liste_php(liste, quelle)`
- `schreibpfad(wurzel, rel)` – Schreibziel unterhalb von wurzel – die Pfade entstehen rein lexikalisch (Prüfliste, Dashboard-Seiten), ein Verzeichnis-Verweis im eingespielten Stand darf …
- `schreiben(pfad, inhalt, modus)` – Atomar ersetzen (Apache liest nie eine halb geschriebene Datei); lesbar für den Webserver.
- `lesen(pfad)`

**Quelle: Git-Objekte des Commits (Server)**

- `git(*args, eingabe)`
- `commit_dateien(commit, ordner)` – Pfad unter <ordner>/ → Inhalt aller normalen Dateien des Commits (ohne Verweise und Untermodule).
- `server(nur_pruefen)`

**Quelle: Ordner (Testkopie, CI-Prüfung)**

- `ordner_dateien(app)`
- `verzeichnis(app, quelle)` – Kopie eines app/-Ordners bereitstellen: Seiten stempeln, Prüfliste schreiben (wie auf dem Server).
- `main(argv)`

## `deploy/cdn_netzsperre.py`

_Netzsperre am Server_

- `erlaubt(a)`
- `jetzt()`
- `zeit(text)`
- `iso(t)`
- `pruefe_liste(roh, familie)` – Antwort von bunny (JSON-Liste) → sortierte gültige öffentliche Adressen der Familie 4 oder 6. ValueError bei kaputter Antwort.
- `zusammenfuehren(bisher, neu, t, haltetage)` – bisher {Adresse: zuletzt gesehen} + neue Adressen → (Ergebnis, Anzahl neu, Anzahl entfallen).
- `netze(adressen)` – Adressen → zusammengefasste Netze (für die nft-Menge mit flags interval).
- `lesen(pfad)`
- `schreiben(pfad, d)`
- `holen(url)`
- `nutzbar(d)`
- `abrufen(pfad, quelle4, quelle6)`
- `faellig(pfad, stunden)`
- `menge(name, typ, eintraege)`
- `regelwerk(modus, schnittstelle, netze4, netze6)`
- `regelwerk_aus_liste(pfad, modus, schnittstelle)`
- `bericht(pfad, zeilen)`
- `main(argv)`

## `deploy/dateien_sichern.py`

_Inkrementelle Sicherung der Dateiablage (dateien/<bereich>/<xx>/<id>.bin, lib/dateiablage.php) für deploy/sichern.sh._

- `dateien(wurzel)` – relativer Pfad → lstat der regulären Dateien mit gültigem Namen; folgt keinem Verweis, fehlender Ordner = leer
- `staende(ziel)`
- `gleich(a, b)`
- `vorlage(ziel, zeit)` – neuester festgeschriebener Stand vor <zeit>; ein Stand mit späterer Zeit (vorgestellte Uhr) dient nie als Vorlage
- `plan(ablage, ziel, zeit)` – je Datei der Ablage: (relativer Pfad, lstat, gleiche Datei im vorigen Stand zum Verlinken oder None = kopieren)
- `bedarf(ablage, ziel, zeit)`
- `kopieren(quelle, z)` – frische Kopie (eigene Inode); False, wenn die Quelle inzwischen gelöscht ist
- `aufbauen(ablage, ziel, zeit)` – <zeit>.tmp ergänzen; gibt die Dateien der Ablage zurück, die jetzt im Stand liegen (relativer Pfad → lstat)
- `verweise(daten)` – ({id → (Dokument, groesse oder None, sha256 oder '')}, [nicht lesbare Dokumente]) aus einem Datenordner oder einer entpackten Sicherung.
- `lauf(x, dok)`
- `sha256(p)`
- `je_id(liste)`
- `kurz(ids)`
- `schreiben(quelle, ablage, rel)` – im Kindprozess: quelle (Sicherung, nur root lesbar) als neue Datei ablage/rel anlegen.
- `zurueckholen(ziel)` – Jede Datei aus sicherungen/.dateien-fehlend, die im neuesten Stand liegt, als eigene Datei (nie ein fester Verweis in die Sicherung) in die Ablage …
- `pruefen(ablage, ziel, zeit, daten)` – Ergänzt <zeit>.tmp mit einer neuen Auflistung der Ablage und bringt jede Datei, auf die die Sicherung verweist, in den Stand (Tabelle in …
- `passt(p, g)`
- `belegt(staende_liste)` – Bytes aller Stände, fest verlinkte Dateien einmal; die Inode kommt aus dem Verzeichnis, stat nur bei einer neuen (bei 150 Ständen mit je 15.000 Dateien sonst …
- `lauf(ordner)`
- `abschliessen(ziel, zeit, zustand)`
- `fehlende(ablage, daten)`
- `zeit(wert)`
- `main()`

## `deploy/daten_trennen.py`

_Daten trennen (ADR-007 Stufe 2): interne Dokumente aus daten/ in daten-intern/ verschieben – bzw. zurückführen._

- `regeln_laden(regeln)`
- `kundenseite(regeln, stufe)` – Dokumente im gemeinsamen Ordner bei dieser Trennstufe: (Namen, Präfixe aus Mustern „name/*“) – alle anderen sind intern.
- `veroeffentlicht(regeln, stufe)` – Veröffentlichte Dokumente dieser Stufe: maßgeblich innen, im gemeinsamen Ordner eine Kopie (wie DATEN_VEROEFFENTLICHT).
- `je_seite(regeln, stufe)` – Je Seite getrennte Dokumente dieser Stufe (wie DATEN_JE_SEITE): außen die der Kundenseite, innen die der Mitarbeiterseite.
- `je_seite_vereinen(a, b)` – Beide Fassungen eines je Seite getrennten Dokuments zusammen: Listen zeitlich (höchstens 500, wie der Ringpuffer), sonst Schlüssel.
- `kunden_felder(regeln)`
- `ist_intern(name, ks)` – Wie store_bereich() in app/api/storage.php: Sidecars und Dokumente der Kundenseite bleiben im gemeinsamen Ordner.
- `stufe_lesen(haupt)`

**Dokumente lesen und schreiben (Dateien oder SQLite, wie app/api/storage.php)**

- `sqlite_aktiv(root)`
- `dok_lesen(root, name)`
- `json_text(wert)`
- `ordner_nofollow(root, rel)` – Zielordner für rel unterhalb von root anlegen bzw. prüfen, ohne je einem Verweis zu folgen – dieselbe Regel wie db.write_nofollow() für die Datei selbst, nur …
- `dok_schreiben(root, name, wert)`
- `dok_namen(root, praefix)` – Dokumente unter einem Präfix (z. B. kundenprotokoll/) in beiden Speicherarten
- `protokoll_vereinen(alt, neu)` – Einträge beider Protokolle eines Monats zeitlich sortiert.
- `dok_loeschen(root, name)`

**Teilung des Kundendokuments und der Bestell-Einstellungen (Stufe 2)**

- `email_maske(e)` – Wie kunden_email_maske() in app/api/lib/kunden.php: erstes Zeichen, Punkte, Domain.
- `kunden_teilen(kunden, felder, stamm)` – kunden (alle Felder) → (kunden mit Portalfeldern, kundenstamm).
- `kunden_zusammen(kunden, stamm)` – Umkehrung von kunden_teilen: Portalfelder aus kunden, übrige Felder aus kundenstamm; emailMaske entfällt.
- `hat_interne_felder(kunden, felder)`

**Plan**

- `altbestand(haupt, ks)` – Reste des Speicher-Umbaus im gemeinsamen Ordner (ADR-007 Stufe 2b: dort liegt nichts, was die Kundenseite nicht braucht): frühere Datendateien äußerer …
- `rest_dateien(root, ks)` – Zwischendateien interner Dokumente im gemeinsamen Ordner: <name>.php.neu, <name>.php.kopie (Abbruch dieses Werkzeugs) und <name>.php.<hex>.tmp (abgebrochener …
- `altdatei_entfernen(root, name)` – Im SQLite-Betrieb blieb die frühere Datendatei beim Umschalten liegen.
- `interne_dateien(root, ks)` – Datendateien (*.php) interner Dokumente im Ordner – im SQLite-Modus auch übrig gebliebene alte Dateien.
- `ablage_dateien(root)`
- `interne_zeilen(root, ks)`
- `leer(intern)` – Zielordner ohne Daten (Kennzeichen, Sperrdateien und leere Ordner sind erlaubt).
- `kopieren(quelle, ziel, rel)`
- `ordner_aufraeumen(root, rels)`
- `db_anlegen(ziel, zeilen)` – Neue Datenbank im Zielordner mit genau diesen Zeilen (wie datenbank.py migrate: erst komplett, dann aktiv).
- `db_ergaenzen(ziel, zeilen)` – Zeilen in die vorhandene Datenbank des Zielordners übernehmen (Hochstufen) und vergleichen.
- `kennzeichen(p, stufe)`
- `umstellung_planen(haupt, intern, regeln, stufe, ziel)` – Neue interne Dokumente aus dem gemeinsamen Ordner: {Name: Inhalt}.
- `bereinigung_noetig(haupt, regeln, intern)` – Kundendokument mit internen Feldern oder bestellung mit Adressen – außen bzw. (ab Stufe 3 maßgeblich) innen.
- `plan(haupt, intern, regeln, ziel)`

**Trennen und Zusammenführen**

- `trennen(haupt, intern, regeln, ziel)`
- `bereinigen(haupt, intern, regeln)` – Ab Stufe 2: kunden auf die Portalfelder kürzen, bestellung ohne Adressen.
- `zusammenfuehren(haupt, intern, regeln)`
- `ohne_vergleich(regeln)` – Interne Dokumente, die beim Zusammenführen nicht kopiert, sondern vereint bzw. ersetzt werden.
- `interne_kopien(intern, ohne)` – Datendateien in daten-intern, die unverändert nach daten/ zurückgehen (ohne Dateiablage, Kennzeichen und ohne).
- `aufraeumen(haupt, intern, regeln, stufe, zeilen, fortgesetzt)` – 4. Schritt des Zusammenführens: interne Kopien und den Auszug der Kundenseite entfernen, Kennzeichen zuletzt.
- `main()`

## `deploy/datenbank.py`

_Offline migration/rollback and online SQLite backup._

- `write_nofollow(path, data, mode)` – Write a staging file without ever following a symbolic link planted under that name. daten/ is mounted writable in the application containers (ADR-007): a …
- `document_path(relative)` – True for a data file that belongs in the database: not a dot path, geo/, index.php or a sidecar.
- `documents(root)`
- `validate(db)`
- `connect(root)`
- `open_lock(root)` – Open (create) the shared lock file .storage.lock for flock without following a link: as root, open('a') on a link planted there would create any empty file …
- `migrate(root)`
- `rollback(root)`
- `legacy_files(root)` – Old data files after the switch to SQLite: same selection as documents(), never read by the application.
- `_sha(p)`
- `legacy(root, archive)` – List old data files or move them into a checked archive (never deletes before the archive is verified).
- `snapshot(root, target)`
- `main()`

## `deploy/karte/adressen.py`

_Adressverzeichnis für die CRM-Karte aus OpenStreetMap (ODbL)_

- `norm_text(s)` – Kleinbuchstaben, Umlaute ausgeschrieben, nur a–z und 0–9 (für Orte).
- `norm_strasse(s)` – Wie norm_text, „str.“/„str“ am Wortende wird „strasse“ (Hauptstr. = Hauptstraße = Haupt-Straße).
- `norm_nr(s)` – Hausnummer: Kleinbuchstaben ohne Leerzeichen, nur Ziffern, Buchstaben, - und / (12 A → 12a).
- `norm_plz(s)`
- `nummern(roh)` – Mehrere Hausnummern an einem Objekt („12;14“, „12, 14“) einzeln; Bereiche („12-14“) bleiben ganz.
- `__init__(arbeit)`
- `schluessel(tags)` – (plz, ort, strasse, [nummern]) aus den addr:*-Angaben oder None (ohne Straße bzw. ohne PLZ und Ort).
- `punkt(k, lat, lon)`
- `weg(k, n0, n1)`
- `knoten(i, lat, lon)`
- `fertig(ziel, quelle)`
- `aus_osm(quelle, z)` – Zwei Durchläufe über die OSM-Datei (pyosmium); Filter laufen in C++, Python sieht nur Adressen und deren Eckpunkte.
- `aus_json(quelle, z)` – Testdaten: Liste von {strasse, nr, plz, ort, lat, lon} (wie addr:* in OpenStreetMap).
- `main(argv)`

## `deploy/karte/landmark.py`

_LandMark-Daten (Land indigener Völker und lokaler Gemeinschaften, landmarkmap.org, CC BY 4.0) für den Abgleich der Farmer im Container-Import_

- `text(v, n)`
- `__init__(arbeit)`
- `aufnehmen(rec, ebene, art, ringe_grad)` – rec: Eigenschaften wie in LandMark; ringe_grad: Liste von Ringen [(Länge, Breite), …] in Grad.
- `schreiben()`
- `fertig(ziel, quellen)`
- `umrechner(prj)` – Koordinatensystem aus der .prj-Datei: Funktion (x, y) → (Länge, Breite) in Grad.
- `aus_shapefile(basis, z)`
- `aus_zip(paket, arbeit, z)` – Shapefiles eines Pakets entpacken (flach, nur bekannte Endungen) und einlesen.
- `aus_json(quelle, z)` – Testdaten: GeoJSON-FeatureCollection in Grad; properties wie in LandMark (iso_code, name, layer, …).
- `main(argv)`

## `deploy/nur_images.py`

_Unterscheiden sich zwei Commits nur in den Digests festgelegter Container-Images? Grundlage der automatischen Container-Updates (Entscheidung des Inhabers 28.12.2026)_

- `git(*a)`
- `geaendert(alt, neu)` – [(Datei, Blob alt, Blob neu)]; ValueError, wenn etwas anderes als der Inhalt einer Datei geändert ist
- `images(alt, neu)` – {(name:fassung, Digest alt): Digest neu}; ValueError mit dem Grund, wenn mehr geändert ist
- `main(argv)`

## `deploy/protokoll-pruefen.php`

_Protokoll-Prüfung, Teil im Container (Server-Werkzeug zu deploy/protokoll-pruefen.sh, Inhaber 30.11.2026)._

- `pp_zu_gross(n)` – Gespeicherte Größe über dem Vierfachen der Grenze des Protokolls?
- `pp_vermerk(e)`

## `deploy/protokoll_pruefen.py`

_Protokoll-Prüfung, Teil auf dem Server (Inhaber 30.11.2026) – aufgerufen von deploy/protokoll-pruefen.sh._

- `monat(t, versatz)`
- `lesen(zeilen)` – Ausgabe von „abdruck“ → (Grenzen, {Dokument: {n, bytes, e: [(Abdruck, Zeit, Art)]}}, [nicht lesbar], künftige)
- `festhalten(dok, zu, jetzt)` – Stand eines Dokuments: alle Einträge außer dem Größenvermerk und (laufender Monat) den jüngsten am Ende – audit() darf den letzten fortschreiben oder beim …
- `vergleichen(alt, dok, grenzen, jetzt)` – Früherer Stand gegen das Dokument von jetzt → (Abweichungen, Hinweis)
- `pruefen(stand, abdruck, jetzt)` – → (Stufe, Protokoll 0\|1, Text, neuer Stand, Abweichungen). stand = None: erster Lauf (nichts zu vergleichen).
- `schreiben(pfad, text)` – Nur für root lesbar und in einem Zug ersetzt
- `stand_lesen(datei)`
- `main(argv)`

## `deploy/server_ereignisse.py`

_Server-Ereignisse sammeln, Teil auf dem Server – aufgerufen von deploy/server-ereignisse.sh (als root, im Installationsordner). python3 deploy/server_ereignisse.py STAND NEUER_STAND > Meldung Liest, was seit STAND (JSON_

- `befehl(args, frist, erlaubt)` – Ausgabe eines Werkzeugs oder None, wenn es fehlt, scheitert oder zu lange braucht
- `adresse(text)`
- `name(text, laenge)`
- `journal(zeiger)` – ([(Kennung, Text, Zeit)], neuer Zeiger, lesbar?, noch mehr da?).
- `anmeldungen(eintraege)`
- `container(alt)` – Neuer Stand {seit, neustarts: {Kennung: Zahl}} oder None, wenn Docker nicht antwortet.
- `netzsperre(alt)` – Neuer Zählerstand; None ohne Netzsperre.
- `zustand()`
- `serverpruefung()` – Lief die Prüfung bis zum Ende?
- `main(alt_pfad, neu_pfad)`

## `tests/deploy/github_stub.py`

_Minimaler Ersatz für die GitHub-API im Deploy-Test: liefert Release- und CI-Läufe aus einer Zustandsdatei._

- `log_message(*a)`
- `do_GET()`

## `tests/deploy/test_cdn.py`

_bunny.net vor dem Server (Caddyfile, Abschnitt „cdn“) mit echtem Caddy in der Fassung des Betriebs._

- `check(name, ok, info)`

**statisch**

**Verhalten mit echtem Caddy**

- `docker(*args, pruefen)`
- `caddy_start(kennung, umgebung, netzwerk, port)`
- `ip(name)`
- `abruf(ziel, pfad, kopf)` – Abruf aus dem Besucher-Container (öffentliche Adresse): (Status, Antwortköpfe, Inhalt).
- `vom_server(kopf)`

## `tests/deploy/test_cdn_netzsperre.py`

_Netzsperre für bunny.net (deploy/cdn_netzsperre.py)_

- `check(name, ok, info)`
- `doku4(n, start)` – n verschiedene IPv4-Adressen aus den drei Dokumentationsnetzen.
- `laeufer()`

## `tests/deploy/test_dashboard_domains.py`

_Dashboard-Hosts: Modul-Hosts bleiben 503-Platzhalter bis zur Freigabe (GR-105); die Hosts der zentralen Anmeldung (ADR-003, Inbetriebnahme Schritt 6) führen nur zu Zielen, die es ausschließlich mit der …_

- `site(kopf)`

## `tests/deploy/test_daten_trennen.py`

_Test von deploy/daten_trennen.py (ADR-007 Stufe 2: interne Dokumente aus dem gemeinsamen Datenordner) – in Wegwerf-Ordnern, für Dateien und SQLite_

- `check(name, cond, info)`
- `doc(root, name, value)`
- `aufbau(t)`
- `lauf(*args)`
- `baum(root)`
- `zeilen(root)`
- `php(code, daten, intern)`

**Trennstufe 2 (ADR-007 Stufe 2b): Kundendokument teilen, Bestand/Stammdaten/Postfächer innen**

- `php_lib(code, daten, intern)` – Anwendung mit allen Funktionen (lib/laden.php) gegen diesen Datenordner – Mitarbeiterseite mit intern, Kundenseite ohne.
- `aufbau2(t)`
- `portal(c)`

**Altbestand des Speicher-Umbaus: inaktive Datenbank im gemeinsamen Ordner**

**Trennstufe 3 (ADR-007 Stufe 2c): Veröffentlichtes maßgeblich innen, Kundenseite nur eine Kopie**

**Trennstufe 4 (ADR-007 Stufe 2d): Protokoll der Mitarbeiterseite innen, Kundenseite schreibt kundenprotokoll/**

**Trennstufe 5 (ADR-007 Stufe 2e): Zähler, Anmeldeversuche und Live-Verkehr je Seite**

**Wie im Betrieb: von Stufe 1 (seit 04.11.2026) in einem Schritt auf die höchste Stufe und zurück**

**Abbruch beim Aufräumen des Zusammenführens (daten/ schon ohne Kennzeichen, daten-intern noch markiert)**

- `abbrechen(name, ab)` – dt.<name> scheitert ab dem ab-ten Aufruf wie ein Abbruch (Strom, SSH); liefert die Rücknahme.
- `f(*a, **k)`

## `tests/deploy/test_datenbank.py`

_Real PHP/SQLite, independent SQL inspection, migration failure and restore tests._

- `check(name, condition)`
- `command(root, action, *args)`
- `php(root, code)`

## `tests/deploy/test_fallen.py`

_Falle für Angriffswerkzeuge (Caddyfile, Abschnitt „falle“) mit echtem Caddy in der Fassung des Betriebs und dem unveränderten Caddyfile (nur ohne Zertifikate, Ziele auf eine Nachbildung der Anwendung umgeleitet, die …_

- `check(name, ok, info)`
- `redirect_request(*a, **k)`
- `abruf(host, pfad)` – (Status, Ziel, Pfad beim Ziel, Host beim Ziel, X-Forwarded-For)
- `gefangen(host, pfad)`

## `tests/deploy/test_images.py`

_Container-Images fest über Digest (Sicherheitsdurchsicht 26.10.2026, Befund 12): jedes fremde Image in den Compose-Dateien und im Dockerfile ist mit @sha256 festgelegt – ein Release holt so nie unbemerkt eine andere …_

- `images(pfad)`

## `tests/deploy/test_nur_images.py`

_Test von deploy/nur_images.py_

- `check(name, bedingung, info)`
- `git(*a)`
- `schreiben(name, inhalt)`
- `fall(tun)` – (Ende, Ausgabe) für einen Commit mit genau dieser Änderung
- `beide(neu)`

## `tests/deploy/test_zwischenspeichern.py`

_Browser-Zwischenspeicher (Caddyfile, Abschnitt „zwischenspeichern“) mit echtem Caddy in der Fassung des Betriebs._

- `check(name, ok, info)`
- `bloecke()` – Kopfzeile → Inhalt aller Blöcke der obersten Ebene (Sites und Abschnitte).

**statisch: Abschnitt und Zuordnung**

- `import_von(kopf)`

**Verhalten mit echtem Caddy**

- `redirect_request(*a, **k)`
- `hostport(p)`
- `abruf(basis, pfad, kopf)`
- `csp(pfad)`

## `tests/e2e/angebot_hilfe.py`

_Gemeinsame Hilfe der Tests für den Eingabebereich_

- `halten(page, aktion)` – Anfragen einer Aktion anhalten.
- `da()`
- `los()`
- `klick_auf(page, stelle)` – Klick mit der Maus auf die Mitte des Elements, auch wenn es gerade gesperrt ist (Playwrights click() wartete darauf).

## `tests/e2e/auth_helpers.py`

_HTTP-Client und Zeitsteuerung ausschließlich für isolierte Testdaten/Sitzungen._

- `__init__(ip)`
- `call(action, data, csrf)`
- `login(username, password)`
- `expire()`
- `expire_session(sid)`
- `read_users()`
- `expire_confirmation_lock()`

## `tests/e2e/druck_fingerabdruck.py`

_Fingerabdruck des Angebotsdrucks (Inhaber 26.11.2026_

- `vergleich(alt, neu, lage)` – Abweichungen in Alltagssprache (leer = gleich); lage=False: nur Kennzahlen und Stile
- `__init__(datei, check)`
- `nehmen(pg, variante, medium_zurueck)`
- `pruefen(browser)`

## `tests/e2e/kunden_hilfe.py`

_HTTP-Client mit eigener Sitzung für API-Tests (IP über X-Forwarded-For, wie hinter dem eigenen Proxy)._

- `__init__(ip)`
- `call(action, data, raw)`

## `tests/e2e/qs_hilfe.py`

_Gemeinsame Hilfen der Tests zur Dokumentenablage des QM-Systems (test_qs_eingang.py, test_qs_import.py)_

- `check(n, c, i)`
- `ende()`
- `pdf(text)`
- `docx_w(text)` – Word-Datei mit Absatz und Textstück (wie Word), damit Platzhalter erkannt werden
- `blob_pfad(did)`
- `blobs()` – Kennungen aller Dateien der QS-Ablage auf der Platte
- `speicher(name)`
- `hochladen(cli, dok, ver, name, inhalt, extra)`
- `roh(cli, query)`
- `nutzer(nutzer_liste, ip_ab)` – Administrator anmelden, Nutzer (Name, Anzeigename, Rolle, Passwort, Rechte) anlegen und anmelden: (Admin, {Name: Client}, {Name: Kennung})
- `fuellen(cli, n, ziel, praefix)` – n aktive Einträge ohne Datei in qs-ablage – nur zum Erreichen einer Grenze; die Zahlen zählt danach der Server neu
- `leeren(cli, praefix)` – Füllung wieder entfernen; den letzten Eintrag löscht der Server im Eingang – dabei zählt er neu (auch wenn die Zahlen noch „voll“ sagen)
- `neu_zaehlen(cli)` – qs-ablage-zahlen neu zählen lassen wie im Betrieb: eine Datei in den Eingang legen und wieder löschen (jedes Schreiben zählt neu)
- `anmelden(br, user, pw, ip, breite, thema, hoehe)` – Browser anmelden und das QM-System („Dokumente“) öffnen; Fehler der Seite landen in fehler
- `text(pg, sel)`
- `ohne_scrollen(pg, dlg)`

## `tests/e2e/smtp_test.py`

_Kleiner Test-Mailserver für die Ende-zu-Ende-Tests (nimmt Nachrichten an und hält sie im Speicher)._

- `__init__(port, user, password, mode, cert, key, vorweg)`
- `_loop()`
- `_session(c)`
- `close()`

## `tests/e2e/test_ablage_grenzen.py`

_Dateiablage des Plattformkerns (app/api/lib/dateiablage.php)_

- `check(n, c, i)`
- `hochladen(cli, dok, ver, name, inhalt, groesse)` – In Teilen hochladen wie die Oberfläche: (Status, letzte Antwort)
- `roh(cli, query, timeout)`
- `box(typ, inhalt)`
- `zip_mit(eintraege, stored)`
- `xlsx(text, fuellung)` – Excel-Datei mit Platzhalter in sharedStrings; fuellung = Bytes eines ungepackten Bildes (macht die Datei groß)
- `pdf(text)`
- `zip64(daten)` – Ende des Verzeichnisses als Zip64 mit Höchstwerten im klassischen Ende, wie es Packer ab 65535 Einträgen bzw. 4 GB schreiben
- `dok(did)`
- `sitzung_frei(query)` – Läuft ein Download (Antwort noch nicht gelesen), antwortet eine weitere Anfrage derselben Sitzung trotzdem
- `beginnen(name)`
- `offene(nutzer)`

## `tests/e2e/test_admin_confirmation.py`

_Sensible Aktionen, kontoweite Bestätigungsbremse und Dateisperren über echte HTTP-Anfragen._

- `check(name, condition)`
- `snapshot()`

## `tests/e2e/test_admin_confirmation_ui.py`

_Abgelaufene Admin-Freigabe im Browser_

- `check(name, value, info)`
- `sicherheit()`
- `kunde_save(route)`
- `kunde_anlegen(firma)`

## `tests/e2e/test_aktionsregister.py`

_Aktionsregister (regeln/aktionen/*.toml → app/api/lib/aktionen-liste.php) wirkt im API-Einstieg für jede Aktion._

- `check(n, c, i)`
- `anfrage(action, methode, typ, daten)`

## `tests/e2e/test_anmeldebremse.py`

_Fehlversuchsbremse je Adresse (lib/protokoll.php), Abmelden mit CSRF und Bedrohungsliste ohne Nebenwirkung beim Lesen. - Eine erfolgreiche Anmeldung nimmt nur die Fehlversuche für denselben Namen zurück (eigene …_

- `doc(name)`
- `check(n, c, i)`

## `tests/e2e/test_anmeldeseite.py`

_Testgruppe anmeldeseite_

- `check(n, c, i)`
- `sicherheit(**w)`
- `pruefen(ip, kopf)`

## `tests/e2e/test_auth_hardening.py`

_Direkte HTTP-Regressionen_

- `check(name, condition)`
- `__init__(ip)`
- `call(action, data)`
- `login()`
- `code(secret)`

## `tests/e2e/test_benachrichtigung.py`

_Benachrichtigungen an Mitarbeiter_

- `check(n, c, i)`
- `doc(name)`
- `mails_to(addr)`

## `tests/e2e/test_bestaetigung.py`

_Sicherheit (Modul) → Einstellungen → Passwortbestätigung: je Aktion einstellbar, ob das Passwort verlangt wird; feste Aktionen (Zugänge, Rechte, Sicherheit, Postfach) immer mit Bestätigung; Gültigkeitsdauer …_

- `check(n, c, i)`
- `bestaetigt_vor(cl, sekunden)` – Passwortbestätigung dieser Sitzung auf „vor <sekunden> Sekunden“ setzen (simulierter Zeitablauf).
- `sec_doc()`

## `tests/e2e/test_bestellung_archiv.py`

_Testgruppe bestellung_archiv_

- `check(n, c, i)`
- `doc(name)`
- `nummern(name)`
- `aendern(nrs, **felder)`
- `ohne_archivvermerk(o)`
- `abschliessen(nr, ziel)`

## `tests/e2e/test_datentrennung.py`

_Testgruppe datentrennung (ADR-007 Stufe 2): getrennte Daten wie im Betrieb._

- `check(n, c, i)`
- `doc(name)`
- `interne_im_gemeinsamen_ordner()` – Interne Dokumente, die (fälschlich) im gemeinsamen Ordner liegen – als Datei oder Datenbankzeile
- `roh_v(ordner, name)` – Dokument direkt aus einem Ordner (je Seite getrennte Dokumente liegen in beiden)
- `spur()`
- `call(action, data, raw)`
- `dienst()`

**Ausgangslage nach dem Trennen**

**Mitarbeiterseite: arbeitet mit beiden Ordnern**

**Kundenseite: alle Kundenfunktionen ohne interne Dokumente**

**Postausgang verschickt (Versandprotokoll intern)**

**Stufe 2: Teilung, Empfänger und Inhalt nur von innen**

**Stufe 3: Veröffentlichtes maßgeblich innen, außen nur eine Kopie**

- `roh(ordner, name)`
- `aussen_schreiben(name, wert)`

## `tests/e2e/test_designs.py`

_Testgruppe designs: Designs je Nutzer (Inhaber 07.12.2026) – Wahl am Konto (theme_save, Feld design), Fenster „Design wählen“ in der Seitenleiste, Wirkung auf Startseite und Modul (Farben, Schrift, Form), …_

- `check(n, c, i)`
- `lies(pfad)`
- `hintergrund_art(d, wert)` – Art des Hintergrundbilds am body; bei einer Zeichnung muss es die des Designs sein.
- `kontrast(schrift, grund, lagen)` – Kontrast der Schrift gegen den Grund, über dem die Lagen (Farbe, Deckkraft) der Reihe nach liegen (Formel wie kontrast.js).
- `waehlen(pg, d)`
- `messen(s, erste_ansicht)`

## `tests/e2e/test_einheit.py`

_Einheitliches Erscheinungsbild aller Mitarbeiter-Oberflächen (Dashboard, Eingabebereich auf den Bereichs-Hosts Angebot, Verwaltung, Bestand, alle Modulseiten – HR, CRM, Controlling, Leergut, Marketing, QS, REWE, …_

- `check(n, c, i)`
- `neue_seite(breite, dunkel)`
- `als_bereich(pg, bereich)`
- `umleiten(route)`

## `tests/e2e/test_fenster.py`

_Fenster (<dialog>) aller Seiten_

- `check(n, c, i)`

## `tests/e2e/test_geo.py`

_Testgruppe geo: Ländersperre im Modul Sicherheit (Einstellungen → Ländersperre, Dialog) – Länderliste nach Kontinenten, Schnellauswahl (Kontinente, EU, EWR, DACH, Nachbarn, NATO, G7, BRICS), Suche, …_

- `check(n, c, i)`
- `login(pg, user, pw)`
- `post(pg, action, body, headers)`
- `get(pg, action, headers)`
- `settings(pg)`
- `geo_dialog(pg)`
- `ja(pg)`

## `tests/e2e/test_geo_ip.py`

_Testgruppe geo_ip: IP-Suche der Ländersperre (Modul Sicherheit, Dialog Ländersperre) – IPv4/IPv6 einem Land zuordnen, Hinweise, nur für Administratoren._

- `check(n, c, i)`

## `tests/e2e/test_geraete.py`

_Vertraute Geräte: Ein Browser, auf dem sich ein Zugang schon erfolgreich angemeldet hat, kommt auch während einer fremd ausgelösten Kontosperre mit dem richtigen Passwort durch (Mitarbeiter mit und ohne Zwei-Faktor, …_

- `check(n, c, i)`
- `doc(name)`
- `totp(secret, step)`
- `jar(c)`
- `kennung(c)`
- `gleicher_browser(c, ip)` – Neuer Client (neue Sitzung, andere Adresse) mit der Gerätekennung des Browsers c – wie nach dem Schließen des Browsers
- `mit_kennung(c, wert, ip)`
- `nutzer(name)`
- `nutzer_setzen(name, **kw)`
- `kunde(uname)`
- `kunde_setzen(uname, **kw)`
- `versuche(name, n, netz, aktion)`

**Mitarbeiter ohne zweiten Faktor**

**Mitarbeiter mit Authenticator-App**

**Administrator: Meldung bei neuem Gerät**

- `meldungen()`

## `tests/e2e/test_herkunft.py`

_Herkunftsprüfung im API-Einstieg (GR-109, lib/herkunft.php): nur Anfragen von der eigenen Seite. `Sec-Fetch-Site` same-site/cross-site → 403 (auch von Nachbar-Subdomains wie test.angebot-stafl.de); bei Anfragen außer …_

- `check(n, c, i)`
- `mit(cl, **kopf)` – Kopfzeilen für die nächsten Anfragen des Clients setzen (None entfernt).
- `roh(action, method, kopf, daten)`
- `do_GET()`
- `log_message(*a)`

## `tests/e2e/test_integritaet.py`

_Dateiprüfung (Sicherheit → Dateiprüfung)_

- `check(n, c, i)`
- `doc(name)`
- `run(c)`
- `by_path(r)`
- `mails(word)`

## `tests/e2e/test_mail_intern.py`

_Postfach für interne E-Mails (z._

- `check(n, c, i)`
- `neu(server, n0)`

## `tests/e2e/test_mhd_mail.py`

_Bestand → „MHD an Verkauf“: die MHD-Liste (Suche „MHD“: kürzestes MHD bis heute + 14 Tage) per E-Mail an die Empfänger der Benachrichtigung „MHD-Liste an den Verkauf“ – Bild der Liste eingebettet (cid), Excel-Datei …_

- `check(n, c, i)`
- `png(w, h)` – Kleines gültiges PNG (weiß) ohne Zusatzbibliotheken.
- `chunk(t, d)`
- `teil(msg, typ)`

**Rechte und Prüfungen**

**Versand**

**Oberfläche**

- `anmelden(page, user, pw)`

## `tests/e2e/test_modul_wartung.py`

_Wartung je Oberfläche (GR-107)_

- `check(n, c, i)`
- `eingabe(cl)`
- `kopf(cl, action)` – Kopfzeilen einer Antwort mit der Sitzung des Clients (auch bei Fehlerstatus).

## `tests/e2e/test_module_status.py`

_Modulzustand zur Laufzeit (GR-102)_

- `check(n, c, i)`
- `nach_id(module)`
- `ob(m, oid)`

## `tests/e2e/test_modulverwaltung.py`

_Modulverwaltung (Roadmap 5, GR-102)_

- `check(n, c, i)`
- `ob(cl, ziel)`
- `kachel(cl, modul)`
- `fehler(b, wort)` – ── Grenzen ──

## `tests/e2e/test_nutzer_anlegen.py`

_Verwaltung → Nutzer anlegen_

- `check(n, c, i)`
- `doc(name)`

## `tests/e2e/test_oidc_dashboard.py`

_Dashboard-Host (dashboard-stafl.de): nur Grundaktionen (lib/herkunft.php, host_nur_grundaktionen, GR-109)._

- `check(n, c, i)`

## `tests/e2e/test_oidc_kern.py`

_Zentrale Anmeldung – Verhalten der Anwendung ohne Keycloak (lib/oidc.php, GR-110)._

- `check(n, c, i)`
- `php(code)`
- `anfrage(cookie, sub, kc, token, vor)` – Schreibende Anfrage (require_auth(true)) eines Keycloak-Hosts mit Sitzungs-Cookie, Identität und CSRF-Kopfzeile
- `neues_token(a, alt)`

## `tests/e2e/test_passkeys.py`

_Passkeys (WebAuthn) für Mitarbeiter-Zugänge._

- `check(n, c, i)`
- `b64u(b)`
- `unb64u(s)`
- `sha(b)`
- `totp(secret, step)`
- `doc(name)`
- `user(name)`
- `log()`
- `logged(a, text, who)`
- `set_user(name, **kw)`
- `session_set(sid, php)`

**CBOR (nur Kodieren) und Software-Authenticator**

- `_head(m, n)`
- `cbor(v)`
- `__init__(alg)`
- `id()`
- `sign(data)`
- `register(opts, origin, rp, flags, typ, challenge, fmt, cose, name)`
- `assertion(opts, origin, rp, flags, typ, challenge, count, handle, bad_sig)`
- `__init__(ip, app)` – app: sendet die Kennzeichnung der früheren App („X-WA-Client: app“), die keine Wirkung mehr haben darf.
- `call(action, data)`
- `login(name, pw)`
- `cookie()`
- `pk_login(key, second, **kw)`
- `pk_register(key, password, **kw)`

**Browser-Hilfen**

- `vauth(pg)`
- `login(pg, name, pw, wait)`
- `logout(pg)`
- `post(pg, action, body)`
- `get(pg, action)`
- `status(pg)`
- `confirm(pg)`
- `open_pk(pg)`
- `no_overflow(pg, sel)`

## `tests/e2e/test_passwortpruefung.py`

_Datenleck-Prüfung der Passwörter („Pwned Passwords“, nachgebauter Dienst auf AUX_PORT): standardmäßig aus; eingeschaltet werden betroffene Passwörter beim Festlegen abgelehnt (Mitarbeiter, Kunden), bestehende bei der …_

- `check(n, c, i)`
- `doc(name)`
- `do_GET()`
- `log_message(*a)`
- `protokoll()`
- `nutzer(name)`

## `tests/e2e/test_postausgang.py`

_Testgruppe postausgang_

- `check(n, c, i)`
- `doc(name)`
- `call(action, data, raw)`
- `dienst(env)` – Ein Durchgang des Dienstes postausgang (wie im Container: eigener Prozess je Durchgang)
- `faellig_machen()`

**Bestellfunktion nur mit Lebenszeichen des Dienstes**

**Bestellwunsch: nur abgelegt, dann vom Dienst verschickt**

**Postfach gestört: erneute Versuche, Kopie erst nach der Team-Mail**

- `unklar(data)`

**Durchsicht: Vorgang mit offenem Auftrag, aber ohne Eintrag in der Warteschlange**

**Archiv (Inhaber 07.12.2026): die Durchsicht archiviert Vorgänge, die seit 90 Tagen abgeschlossen sind**

**Anzeigename in Adresskopfzeilen (Sicherheitsaudit run-4): ein Kundenname wie „a@x, Rest“ wird nie zur zweiten Adresse**

**Durchsicht bricht ab (Sicherheitsaudit run-4): der Dienst setzt sich nicht fest, die Bestellfunktion bleibt an**

- `faellig_durchsicht()` – Speichergrenze = gemessener Bedarf eines vollen Durchgangs + 8 MB, „bestellungen“ um rund 30 MB aufgebläht: die Durchsicht endet mit einem nicht abfangbaren …

**Oberfläche: Quittung im Kundenportal (Desktop und 390 px)**

**Benachrichtigung (Anmeldesperre auf der Kundenseite)**

- `meldung(titel, **mehr)`

## `tests/e2e/test_protokoll.py`

_Aufbewahrung und Grenzen des Aktivitätsprotokolls (lib/protokoll.php, PROTOKOLL_MONATE = 6; Inhaber 25.10.2026)._

- `check(n, c, i)`
- `monat(zurueck)`

**Grenzen des Monatsdokuments: Ringpuffer und Byte-Grenze (Befund 22.11.2026)**

- `fuellen(n, text)`
- `protokoll()`

## `tests/e2e/test_rechte.py`

_Nutzerrechte: Rechte je Rolle (einstellbar) und Ausnahmen je Nutzer (erlauben/verbieten)._

- `check(n, c, i)`
- `login(user, pw)`
- `page(user, password, w)`
- `modul(m)`

## `tests/e2e/test_rollen.py`

_Rollen und Rechte: eigene Rollen (anlegen, umbenennen, kopieren, löschen), Modulzugang „<modul>.zugang“ je Rolle, mehrere Rollen je Mitarbeiter, Standardrollen unverändert, Durchsetzung auf dem Server (GR-103), …_

> Testdaten: Vertreter 11 Vera Vertrieb, 12 Tom Tour (Stammdaten → Vertreter); nur synthetische Daten.

- `check(n, c, i)`
- `dokument(name)`
- `anmelden(user, pw)`

**Katalog und Standard**

**Eigene Rolle anlegen**

**Rolle zuordnen**

**Mehrere Rollen**

**CRM: Master-Cockpit, Umsätze in €, Mengen in kg (Auftrag des Inhabers 01.11.2026)**

**Vertreter im CRM am Mitarbeiter (Feld „vertreter“)**

**Standardrolle ändern, Modulzugang entziehen**

**Kopieren, Löschen, Protokoll**

**Gleichzeitiges Speichern: veralteter Lesestand wird abgelehnt (Dokument „rechte“)**

**Mitarbeiter „ohne Anmeldung“ kann sich nie anmelden (auch mit von außen gesetztem Passwort)**

- `seite(user, password, w, ziel)`
- `fremde_rolle(rid, **neu)` – ein zweiter Administrator speichert inzwischen: eine andere Rolle stört nicht, dieselbe wird nicht still überschrieben

## `tests/e2e/test_rollen_host.py`

_Modulzugang je Host: der Testserver meldet sich wie bestand.dashboard-stafl.de (WA_OBERFLAECHE=bestand.intern)._

- `check(n, c, i)`

## `tests/e2e/test_schutz.py`

_Schutzzentrale (Verwaltung → Schutz)_

- `check(n, c, i)`
- `doc(name)`
- `roh(ip, query, ua, data)`
- `bestaetigung_ablaufen(cl)`

**Rechte**

**Falle → automatische Sperre**

**Benachrichtigung: Sperren gesammelt einmal am Tag, alles andere sofort**

- `mails(teil)`
- `tagesmeldung(tage, stunde)` – Anstoßen wie Dienst und Statusabfrage, zur Uhrzeit $stunde (Ortszeit) in $tage Tagen

**von fremden Seiten ausgelöst: abweisen, aber nicht zählen**

- `fremd(ip, query)`

## `tests/e2e/test_security.py`

_Testgruppe security: Zwei-Faktor-Anmeldung, Wiederherstellungscodes, Sitzungen, IP-Freigabe und Content-Security-Policy._

- `check(n, c, i)`
- `totp(secret, step)`
- `next_step()`
- `login(pg, user, pw, wait)`
- `post(pg, action, body, headers)`
- `add_csp(route)`
- `modul_tab(t)`
- `dialog_ja()`

## `tests/e2e/test_sicherheit_druck.py`

_Sicherheit, Druck und Formatierung_

- `de_datum(iso)` – Datum eines gespeicherten UTC-Zeitstempels in deutscher Zeit (wie Server und Browser es anzeigen).
- `check(n, c, i)`
- `doc(name)`
- `sid_of(cl, name)`
- `session_set(sid, php)`
- `headers(cl, action)`
- `pdf_inhalt(data)`

**Zwei-Faktor: Ersteinrichtung**

**Kein Browser-Cache für angemeldete Antworten**

**Keine internen Importangaben im ausgelieferten Angebot**

**Kunde: Passwort raten begrenzt**

- `kunde(username, firma, angebote, gruppe)`

**Bestell-E-Mail: Betreff mit Jahr, „Warenwert (ca.)“**

**Einzelangebot-PDF: lange Texte**

- `drucken(pg, layout, grouped, scope)`

## `tests/e2e/test_sicherheit_freigaben.py`

_Freigegebene Sicherheitsänderungen_

- `check(n, c, i)`
- `doc(name)`
- `totp(secret, step)`

**Besucher-IP nur vom eigenen Proxy**

**Fehlversuche je IPv6-/64**

**Sperre für unbekannte Namen wie für echte Zugänge**

- `versuche(name, n, start, aktion)`

**gesperrter Zugang mit zweitem Faktor**

- `zweifaktor(name, ip)`
- `nutzer(name)`
- `dauer(name, netz)`

## `tests/e2e/test_sicherheit_it.py`

_Sicherheit für IT-Administratoren_

- `check(n, c, i)`
- `put_raw(name, payload)` – Absichtlich beschädigten Datensatz ablegen (bzw. mit None entfernen) – nur für die Diagnose-Prüfung.

**Lagebild und Konfiguration**

- `pp()` – Protokoll-Prüfung (deploy/protokoll-pruefen.sh schreibt das Dokument protokoll-pruefung; Inhaber 30.11.2026)
- `zeit(stunden)`

## `tests/e2e/test_sitzung_cookie.py`

_Sitzungs-Cookie mit Präfix __Host- über HTTPS (GR-108, ADR-003 Befund B-1)._

- `check(n, c, i)`
- `roh(action, data, https, cookies, csrf, ip, extra)` – Eine Anfrage; Rückgabe: Status, JSON, Liste der Set-Cookie-Zeilen, Kopfzeilen.
- `cookie(zeilen, name)` – Wert und Attribute (klein geschrieben) des zuletzt gesetzten Cookies „name“, sonst (None, '').
- `sitzungen()`
- `wie_https(ctx)` – Origin der API-Anfragen wie hinter Caddy (https://…) – Chromium setzt ihn selbst, daher über route umschreiben.
- `umschreiben(route)`

## `tests/e2e/test_stilllegung.py`

_Alter Eingabebereich stillgelegt (WA_EIGENE_ANMELDUNG=aus, lib/oidc.php): auf dem Host ohne zentrale Anmeldung (angebot-stafl.de) gibt es keine Mitarbeiteranmeldung und keine Mitarbeiteraktionen mehr; die Kundenseite …_

- `check(n, c, i)`

## `tests/e2e/test_storage.py`

_Publication persists consistently; injected storage failures never report success._

- `check(name, condition)`
- `state()`

## `tests/e2e/test_testumgebung.py`

_Testumgebung (WA_TESTUMGEBUNG=1)_

- `check(n, c, i)`

## `tests/e2e/test_users.py`

_Testgruppe users: Mitarbeiterzugänge – Rollen, serverseitige Rechte, Protokoll, Sperren und Zwei-Faktor-Pflicht je Nutzer._

- `check(n, c, i)`
- `login(pg, user, pw, wait)`
- `logout(pg)`
- `set_price(pg, code, v)`
- `api_from_page(pg, action, body)`
- `add_user(uname, name, role, pw, must)`
- `fertig()`
- `nutzer_roh(name)`
- `users_modus(route)`
- `status_zentral(r_)`

## `tests/e2e/testdaten.py`

_Erwartungswerte aus den erfundenen Testdaten (tests/fixtures) – statt fest eingetragener Zahlen._

- `de(v)` – 23.3 → '23,30' (deutsches Zahlenformat wie in der Oberfläche).
- `angebot(seed)`
- `artikel(code, seed)`
- `preis(code, seed)`
- `preise(seed)`
- `bestand_kg(code)`
- `excel_preis(code, datei)` – Preis eines Artikels in einer Test-Angebotsliste (Muster: Art.-Nr. \| Bezeichnung \| Preis).

## `tests/e2e/umgebung.py`

_Gemeinsame Pfade für die Ende-zu-Ende-Tests (gesetzt vom Testlauf tests/run_e2e.py)._

- `_trennung()` – (Modul deploy/daten_trennen.py, Trennstufe aus dem Kennzeichen) bei getrennten Testdaten, sonst None
- `datenordner(name)` – Ordner eines Dokuments: nach der Datentrennung liegen interne Dokumente in UINTERN; veröffentlichte (Stufe 3) und je Seite getrennte (Stufe 5) liest die …
- `trennstufe()` – Trennstufe der Testdaten (0 = nicht getrennt)
- `ablageordner()` – Ordner mit der Dateiablage dateien/ (QS-Dateien): nach der Datentrennung immer innen
- `_kunden_geteilt()` – Kundendokument geteilt (ab Stufe 2: Portalfelder in kunden, übrige in kundenstamm) und der Testserver sieht beide Teile
- `_json(raw)`
- `storage_raw(name)` – Inspect actual persisted state, without going through the application API.
- `_storage_raw(data, name)`
- `storage_sqlite()`
- `storage_write(name, value)` – Gespeichertes Dokument direkt ändern (Testvorbereitung, z. B. Zeitablauf simulieren).
- `_storage_write(data, name, value)`
- `storage_docs(prefix)` – Alle gespeicherten Geschäftsdokumente {Name: Inhalt} – unabhängig von der Speicherart.
- `__init__(name)`
- `__enter__()`
- `__exit__(*exc)`
- `wait_text(page, selector, text, timeout)` – Wartet, bis ein Element den Text enthält (statt fester Wartezeit); wirft nicht – die Prüfung danach meldet den Fehler.
- `abwehr_bremse_loesen()` – Zwischenspeicher der Abwehrzentrale dieses Testservers leeren (abwehr_buendeln in lib/abwehr.php) – statt zu warten, bis Wächter und Abrufe wieder laufen …
- `until(cond, timeout, step)` – Wartet, bis cond() wahr ist (Python-seitig, z. B. Anzahl von Elementen); gibt das letzte Ergebnis zurück.
- `shot(target, path, tries)` – Bildschirmfoto für die Sichtprüfung; ein gerade neu gezeichnetes Element wird erneut versucht (kein Testfehler).

## `tests/e2e/versand_hilfe.py`

_Hilfe für Tests des Eingabebereichs: veröffentlichen, seit das Veröffentlichen im Modul Versand liegt (13.11.2026)._

- `veroeffentlichen(pg, timeout, warten)` – Entwurf der offenen Seite des Eingabebereichs veröffentlichen; gibt [Status, Antwort] zurück

## `tests/oidc/postfach.py`

_Kleiner Test-Mailserver für die Keycloak-Prüfungen (nimmt Nachrichten an, hält sie im Speicher)._

- `__init__(port, user, password)`
- `_annehmen()`
- `_sitzung(c)`
- `an(adresse)`
- `schliessen()`

## `tests/oidc/test_oidc.py`

_Anmeldung über Keycloak (Roadmap 7b, ADR-003, GR-108/GR-110) – Prüfungen gegen die Testumgebung aus umgebung.sh._

- `check(n, c, i)`
- `totp_zaehler(geheim, zaehler)` – Einmalcode wie Keycloak (HmacSHA1, 6 Stellen, 30 s; Schlüssel = Bytes des gespeicherten Geheimnisses).
- `totp(geheim, versatz)` – Noch nie eingegebener, gültiger Einmalcode (aktueller oder nächster Zeitschritt; Keycloak lässt ±1 Schritt zu).
- `redirect_request(*a, **k)`
- `anfrage(url, method, daten, kopf, folgen, jar)`
- `__init__()`
- `call(action, data, _erneut)`
- `protokoll_roh()` – Einträge des Protokolls (Dateispeicher der Testumgebung, aktueller Monat).
- `nutzer_roh()`
- `_frisch(daten)`
- `_kh(json_)`
- `_uid(n)`
- `kc_token()`
- `_ablauf()` – Zustand wie im Betrieb nachstellen: nur die Passwort-Abfrage meldet ihre Anmeldemethode (amr), Einmalcode und Passkey nicht – so hatte „… \| while read“ mit …
- `design_setzen(*args)`
- `realm_jetzt()`
- `anmeldeseite()` – Anmeldeseite von Keycloak wie ein Browser (Weiterleitung vom Dashboard).
- `_r_werte(text, dunkel)`
- `client_attribute(cid, **attr)` – Attribute eines Clients in Keycloak ändern (Testvorbereitung über die lokale Verwaltungsschnittstelle).
- `bestaetigung_abgelaufen(ctx, host)` – Nachgestellt: die Bestätigung sensibler Aktionen ist abgelaufen (sonst 5 Minuten warten) – PHP-Sitzungsdatei.
- `bestaetigung_stand(ctx, host)` – Zeitpunkt der letzten Bestätigung in der PHP-Sitzung (Diagnose; 0 = abgelaufen).
- `anmelden(pg, wer, otp)`
- `fehlversuch_abstand()` – Keycloak sperrt 60 s, wenn zwei Fehlversuche weniger als 1 s (quickLoginCheckMilliSeconds) auseinanderliegen – der Test wartet daher bis 1,2 s nach dem …
- `otp_eingeben(pg, wer)` – Einmalcode eingeben – immer ein noch nicht verwendeter Code (totp), daher ohne Fehlversuch.
- `eigene_seite(pg)`
- `karte_bereit(seite, sel, timeout)` – Wartet, bis die Detailkarte in `sel` fertig gezeichnet ist (data-karte="bereit": Stil, Kacheln, keine Bewegung).
- `kekse(ctx, host)`
- `do_GET()`
- `do_POST()`
- `log_message(*a)`
- `konten(*args)`
- `env_datei()`
- `vtoken_bf()`
- `vtoken()` – Freiwillig eingerichteter Einmalcode (wie über „Konto“ auf der Anmeldeseite): wird danach immer abgefragt
- `warte_mail(adresse, anzahl)`
- `kc_mitglied(n)` – ── Stand 16 (ADR-007 Stufe 1b): Gruppe anwendungskonten abgleichen – Konten der Mitarbeiter ohne Administratorrolle ──
- `doc_roh(name)` – Abmelden nach Inaktivität gilt über alle Adressen zusammen (04.11.2026): letzte Aktivität je Anmeldung bei Keycloak im Dokument oidc-aktivitaet.
- `kim_inaktiv(sekunden)`
- `php_sitzung_ruht(host, sekunden)`
- `anmelde_link_vergessen()` – ── Passwort vergessen (Stand 14, konten.sh passwort-vergessen; Inhaber 03.11.2026): Link per Mail an die hinterlegte Adresse, eigener Ablauf ohne „Reset OTP“ …
- `ablauf_datei()`
- `lauf(alias, ebene)`
- `vergessen_anfordern(p_, wer)`
- `link_aus(m_)`
- `geloescht_roh()`

## `tests/regeln/test_regeln.py`

_Tests für werkzeuge/regeln.py: das echte Regelwerk ist stimmig, und typische Verstöße werden erkannt._

- `__init__()`
- `erzeugen()`
- `erzeugen_module()`
- `schreiben(pfad, text)`
- `ersetzen(pfad, alt, neu)`
- `fehler()`
- `entfernen()`
- `setUp()`
- `tearDown()`
- `assertFehler(teiltext)`
- `setUp()`
- `quelle(text)`
- `aufzeichnen()`
- `fehler(module)`

## `tests/run_e2e.py`

_Startet für jede Testgruppe einen frischen PHP-Server mit Testdaten und führt die Ende-zu-Ende-Tests aus. python3 tests/run_e2e.py # alle Gruppen (parallel, WA_JOBS Gruppen gleichzeitig) python3 tests/run_e2e.py …_

- `gewicht(name)`
- `teil_lesen(text)` – „k/n“ (1 ≤ k ≤ n) → (k, n); sonst ValueError.
- `teile(namen, n)` – Verteilt die Gruppen auf n Teile mit möglichst gleicher Laufzeit (längste zuerst in den leichtesten Teil).
- `wait_port(port, up, timeout)`
- `admin_file(data)`
- `sqlite_test_seed(data)` – Windows-only fresh test fixture; production migration still runs on Linux/CI.
- `ports(slot)` – Webserver, Hilfsserver, Test-Mailserver 1 und 2 eines Arbeitsplatzes.
- `run(name)`
- `liste_im_angebot_einschalten(app)`
- `register_anpassen(app, aenderungen)`
- `run_in(name, slot)`
- `karte_test()` – Adressverzeichnis und LandMark-Daten der Tests aus tests/fixtures/karte (deploy/karte/adressen.py und landmark.py mit --json, ohne pyosmium und pyshp).
- `main()`
- `worker(items)`

## `tests/unit/dateiablage.php`

_Reine Funktionen und Tabellen der Dateiablage (app/api/lib/dateiablage.php) ohne Server_

- `check(name, ok)`
- `eocd(ende)`

## `tests/unit/dateiablage_zip.php`

_Hilfsskript für tests/unit/test_dateiablage_zip.py zu app/api/lib/dateiablage.php._

- `store_ordner(bereich)`
- `store_getrennt()`

## `tests/unit/speicher_gemerkt.php`

_Gemerktes Lesen der Speicherschicht (store_read_gemerkt in app/api/storage.php), ohne Server, in der Speicherart des Datenordners (Dateien oder SQLite – tests/unit/test_speicher_gemerkt.py prüft beide): innerhalb …_

- `check(name, ok, wert)`
- `fremd_schreiben(d)` – Ein anderer Prozess (wie eine zweite Anfrage) schreibt das Dokument

## `tests/unit/test_adressen.py`

_Adressverzeichnis der CRM-Karte_

- `check(name, ok, info)`
- `php(eingabe, db)`

## `tests/unit/test_apt_vorrat.py`

_Paketvorrat der CI (.github/scripts/apt_vorrat.py) mit nachgebautem apt-cache. python3 tests/unit/test_apt_vorrat.py Prüft: nur Pakete mit passender SHA-256 aus der (signierten) Paketliste werden übernommen; …_

- `ok(name, cond, info)`

## `tests/unit/test_ci_nachweis.py`

_Nachweis „schon im Pull Request vollständig geprüft“ (.github/scripts/ci_nachweis.py) mit nachgebauter GitHub-API. python3 tests/unit/test_ci_nachweis.py Prüft_

- `ok(name, cond, info)`
- `jobs(tree, **abweichung)`
- `lauf(id_, kopf, **x)`
- `welt(eltern, tree, pulls, laeufe, auftraege)`
- `api_aus(w)`
- `api(pfad)`
- `suche(w, tree, sha)`
- `wackelig(p, _api)`
- `merken(p, _api)`

## `tests/unit/test_dateiablage_zip.py`

_ZIP-Export der Dateiablage (app/api/lib/dateiablage.php, ablage_zip_senden) über die Grenzen des klassischen ZIP-Formats: kleines Archiv ohne Zip64-Felder; Versatz über 4 GB (18 Dateien zu 250 MB, als Lücken-Dateien …_

- `check(n, c, i)`
- `export(wurzel, eintraege, ziel, nach_erstem_teil)` – ZIP über das Hilfsskript erzeugen; lange Nullfolgen als Lücke schreiben (die Testdateien bestehen fast nur aus Nullen). nach_erstem_teil läuft, sobald das …
- `unzip_test(ziel)` – Info-ZIP unzip -t: 0 nur ohne Warnung (z. B. „mismatching local filename“)
- `pruefen(*pfade)` – ablage_zip_pruefen über das Hilfsskript: je Datei „ok“ oder die Meldung; jede PHP-Warnung lässt den Test scheitern
- `lokal(name, daten, extra)`
- `zentral(name, daten, versatz, extra)`
- `ende(anzahl, laenge, start, kommentar)`
- `archiv(eintraege, anzahl, extra, lokal_extra, lokal_name)` – eintraege: [(name, daten)]; anzahl: Zahl im Ende-Satz (Standard: richtig); extra/lokal_extra/lokal_name: {Nummer: Wert}
- `unicode_pfad(echt, angezeigt)`
- `datei(i, inhalt, groesse)`
- `zipfile_bytes(eintraege, kommentar)` – ── Prüfung beim Hochladen: echte Archive anderer Packer werden angenommen ──
- `seek(*a)`

## `tests/unit/test_doku.py`

_Werkzeug der Entwickler-Dokumentation (werkzeuge/doku.py)_

- `ok(name, cond, info)`

**Abschnitt Detail**

**Laden**

- `methode(a, *rest, **kw)` – Methode mit Docstring.
- `hilfe(x)` – Docstring über mehrere Zeilen.
- `git(*a)`

## `tests/unit/test_images_aktualisieren.py`

_Sicherheitsupdates der Container-Images (werkzeuge/images_aktualisieren.py) – ohne Netz, mit Digests aus einer Datei. python3 tests/unit/test_images_aktualisieren.py Prüft an einer Kopie der echten Dateien_

- `ok(name, cond, info)`
- `kopie()`
- `lauf(*args)`

## `tests/unit/test_landmark.py`

_LandMark-Abgleich im Container-Import_

- `check(name, ok, info)`
- `bauen(ziel, *quellen, json_modus)`
- `info(db)`
- `merc(lon, lat)`
- `paket(ziel, prj, ohne, geloescht, name)` – Testdaten als Shapefile-Paket wie bei LandMark: Flächen und Orte getrennt, Web-Mercator, im Unterordner shp/. geloescht: Nummer eines Flächensatzes, der in …
- `abgleich(db, *farmen)` – farmen: GeoJSON-Geometrie (Paraguay) oder {'g': Geometrie, 'land', 'name', 'lage', 'budget', 'flaeche'}
- `mehrfach(*geometrien)`
- `quadrat(x, y, km)` – Quadrat mit Nordwestecke x/y und Kantenlänge km (Länge nach der Breite umgerechnet).
- `namen(a)`

## `tests/unit/test_run_e2e_teile.py`

_Aufteilung der E2E-Testgruppen auf CI-Aufträge (tests/run_e2e.py_

- `ok(name, cond, info)`

## `tests/unit/test_struktur.py`

_Tests für werkzeuge/struktur.py (GR-114)._

- `setUp()`
- `git(*args)`
- `sichern(text)`
- `schreiben(name, text)`
- `lauf(*args, ziel)`
- `treffer(name, text, *args)`
- `register(text)`

## `werkzeuge/asset_versionen.py`

_Einbindungen der Skripte und Stylesheets in den HTML-Seiten unter app/ und dashboard/ prüfen._

- `seiten()` – (Pfad wie im Browser relativ zur App-Wurzel, Datei): Seiten unter app/ und des Dashboards (/dashboard/ neben app/)
- `main()`

## `werkzeuge/doku.py`

_Nachschlageteil der Entwickler-Dokumentation aus dem Code erzeugen und prüfen (nur Python-Standardbibliothek). python3 werkzeuge/doku.py erzeugen docs/entwickler/referenz/*.md neu schreiben python3 werkzeuge/doku.py …_

- `md(text)` – Text für Markdown-Tabellen: Senkrechtstriche maskieren, Zeilenumbrüche entfernen.

**Kopfkommentare**

- `kopfkommentar(pfad)` – Erste Aussage des Kopfkommentars einer Datei ('' = keiner).
- `_hash_kommentar(zeilen)`
- `_erste_aussage(roh)`
- `braucht_kopf(pfad)`

**API**

- `pruefungen_im_code(wurzel)` – Aktion → (Datei, [Prüfungen]) aus den case-Blöcken der Aktionsdateien.
- `api_md(rw)`

**Rechte**

- `perms_aus_code(wurzel)`
- `rechte_md(rw)`

**Daten, Module, Dateien**

- `daten_md(rw)`
- `module_md(rw)`
- `dateien_md(rw, liste)`

**Funktionen**

- `_kurz(roh)` – Erste Aussage eines Funktionskommentars (bis zum ersten Satzende, Abkürzungen wie „bzw.“ zählen nicht), höchstens FUNK_TEXT_MAX Zeichen.
- `_parameter(sprache, zeilen, i, start)` – Parameternamen ohne Typen und Vorgaben, dazu der Index der Zeile mit der schließenden Klammer.
- `_kommentar_davor(zeilen, i, sprache)` – Kommentar direkt über Zeile i (Block- oder Zeilenkommentar); der Kopfkommentar der Datei zählt nicht.
- `_docstring(zeilen, j)` – Docstring in der Zeile nach der Signatur (Python).
- `funktionen(pfad)` – Abschnitte ('abschnitt', Text) und Funktionen ('funktion', Name, Parameter, Text) einer Datei in Reihenfolge.
- `testdaten_absatz(pfad)` – Absatz „Testdaten:“ aus dem Kopfkommentar einer Testdatei ('' = keiner).
- `funktionen_md(rw, liste)` – Je Modul eine Datei funktionen/<modul>.md und eine Übersicht funktionen/README.md.
- `alle(rw)`
- `main(argv)`

## `werkzeuge/images_aktualisieren.py`

_Sicherheitsupdates der Container-Images: festgelegte Digests auf den neuesten Stand derselben Fassung bringen._

- `dateien(wurzel)` – Textdateien des Repositorys (git ls-files, sonst Ordner durchsuchen).
- `fundstellen(wurzel)` – {(name, tag): {digest: [Datei:Zeile, …]}} aller festgelegten Images
- `registry(name)` – (Registry-Adresse, Repository) – Docker Hub für Namen ohne eigene Registry, offizielle Images unter library/
- `_anfrage(url, methode, token, accept, versuche)` – Eine Anfrage; bei „zu viele Anfragen“ (429) oder Serverfehler kurz warten und erneut versuchen
- `_token(www_auth)` – Anonymes Lese-Token nach den Angaben aus WWW-Authenticate (Bearer realm, service, scope)
- `_mit_token(url, methode, accept, tokens, schluessel)`
- `digest_holen(name, tag, tokens)`
- `fassungen_holen(name, tag, tokens, grenze)` – Fassungen (Tags) derselben Reihe wie `tag` – über die gefilterten Schnittstellen von Docker Hub bzw. quay.io (wenige Anfragen statt tausender Tags), sonst …
- `neuere_fassungen(tag, alle)` – Neuere Fassungen derselben Reihe: gleiche Haupt- und Nebenversion, gleicher Zusatz (z. B. 26.8.1 → 26.8.2, 3.12.14-bookworm → 3.12.15-bookworm, v1.31.2 → …
- `main(argv)`

## `werkzeuge/integritaet.py`

_Prüfliste der Dateiprüfung (app/api/lib/integritaet-liste.php): prüfen, dass sie NICHT im Repository steht._

- `git(*args)`
- `main()`

## `werkzeuge/ip_adressen.py`

_Echte öffentliche IPv4-Adressen im Repository finden (GR-007, AGENTS.md Regel 5)._

- `zu_melden(wert)` – Öffentliche IPv4-Adresse (nicht privat, reserviert, Dokumentation, Mehrfachversand) und nicht erlaubt?
- `dateien()`
- `selbsttest()`
- `main()`

## `werkzeuge/karte_auszug.py`

_Kleiner Ausschnitt aus einer Protomaps-Basiskarte (PMTiles, OpenStreetMap-Daten, ODbL) – für Testdaten und lokale Vorschau der Detailkarte._

- `lade(url, start, laenge)`
- `entpacken(daten, art)`
- `kacheln(lon1, lat1, lon2, lat2, z)`
- `xy(lon, lat)`
- `main()`
- `eintrag(tid)`

## `werkzeuge/lernen.py`

_Übungen des Moduls Lernen (GR-112): lesen, prüfen, neu aufzeichnen. python3 werkzeuge/lernen.py pruefen # Quellen, Rechte, Abdeckung und erzeugte Dateien (Teil von regeln.py pruefen) python3 werkzeuge/lernen.py …_

- `uebungen(wurzel)` – Liefert alle Übungen aus den Quellen in fester Reihenfolge (Dateiname, dann Reihenfolge in der Datei).
- `anzeige(u)` – Liefert den Teil einer Übung, den die Aufzeichnung unverändert aus der Quelle übernimmt.
- `verzeichnis(liste)` – Liefert den Inhalt von verzeichnis.json: was Server und Übersicht über jede Übung wissen.
- `schreiben(pfad, inhalt)`
- `pruefen(wurzel, rechte, module)` – Liefert Fehlertexte. rechte: alle Rechte der Plattform · module: Modul → braucht mindestens eine Übung

## `werkzeuge/lokal.py`

_Lokaler Entwicklungsserver mit Testdaten – wie ein Testserver der E2E-Suite, aber zum Ausprobieren im Browser. python3 werkzeuge/lokal.py http://127.0.0.1:8080 mit Testdaten (tests/fixtures/data-seed) python3 …_

- `main(argv)`

## `werkzeuge/nielsen_gebiete.py`

_Nielsen-Gebiete für die CRM-Karte (app/module/crm/nielsen.json) aus den Bundesländern von Natural Earth erzeugen._

- `runden(geo)`
- `r(c)`
- `main()`

## `werkzeuge/qs_ablage_leser.py`

_QM-System: „dateien“ an Ordnern und externen Dokumenten nur in den vier Lesern von app/api/module/qs/ablage.php lesen._

- `funde(wurzel)`

## `werkzeuge/realm_produktion.py`

_Realm „mitarbeiter“ für den Betrieb aus dem geprüften Test-Realm erzeugen (eine Quelle, kein Auseinanderlaufen). python3 werkzeuge/realm_produktion.py # schreibt deploy/anmeldung/realm-mitarbeiter.json python3 …_

- `ersetzen(wert)`
- `erzeugen()`
- `main()`

## `werkzeuge/regeln.py`

_Regelwerk der STAFL-Plattform prüfen und Änderungsfolgen ermitteln (nur Python-Standardbibliothek). python3 werkzeuge/regeln.py pruefen Alle Prüfungen (CI); Ausgang 1 bei Fehlern python3 werkzeuge/regeln.py betroffen …_

**Laden**

- `modulliste()`
- `modul(mid)`
- `modul_ids()`
- `f(text)`
- `w(text)`
- `laden(wurzel)`
- `toml(name)`

**Dateien und Pfadmuster**

- `dateien(wurzel)` – Versionierte Dateien (git ls-files); ohne Git: alle Dateien außer .git und Arbeitsordnern.
- `muster_regex(muster)`
- `passt(muster, pfad)`
- `genauigkeit(muster)` – Exakte Pfade schlagen Muster; sonst gewinnt das längere Muster ohne Platzhalter.
- `eigentuemer(rw, pfad, geplant)` – (modul_id, muster) des genauesten passenden Musters; bei Gleichstand verschiedener Module: Fehlerhinweis.
- `koordination(rw, pfad)`

**Code lesen**

- `dokumentname(name, folgt_verkettung, ist_names)`
- `speicherzugriffe(wurzel, liste)` – Pfad → {'schreibt': set, 'liest': set} für PHP-Dateien unter app/ und deploy/.
- `dokument_eintrag(rw, name)`
- `perms_aus_code(wurzel)`
- `testgruppen_aus_code(wurzel)`
- `ci_schritte(wurzel)`
- `caddy_hosts(wurzel)` – (alle Hosts der dashboard-Domain, Hosts im 503-Platzhalterblock)
- `host(adresse)`

**Zustandsmodell**

- `freigabe_zulaessig(wartung, entwicklung, freigabe)`
- `entscheiden(wartung, lage)` – Erste passende Zeile der Entscheidungstabelle (regeln/wartung.toml, [[regel]]).
- `alle_lagen(wartung)`

**Prüfungen**

- `pruefe_module(rw)`
- `tief(n, weg)`
- `pruefe_pfade(rw, liste)`
- `pruefe_daten(rw, liste)`
- `pruefe_rechte(rw)`
- `test_verweis_ok(rw, t, gruppen, schritte)`
- `pruefe_tests(rw)`
- `pruefe_katalog(rw)`
- `pruefe_wartung(rw)`
- `pruefe_caddy(rw)`

**Speicherbereiche (ADR-007 Stufe 2)**

- `kundenseite_dokumente(rw)` – Dokumente der Kundenseite: (genaue Namen, Präfixe aus Mustern „name/*“) – alle anderen sind intern.
- `ab_stufe_dokumente(rw)` – Interne bzw. veröffentlichte Dokumente, die erst mit einer späteren Trennstufe umziehen: Name → Stufe (ohne Muster „name/*“).
- `ab_stufe_praefixe(rw)` – Wie ab_stufe_dokumente für Muster „name/*“: Präfix „name/“ → Stufe.
- `je_seite_dokumente(rw)` – Je Seite getrennte Dokumente: Kundenseite außen, Mitarbeiterseite innen, gleicher Name (Stufe 2e).
- `veroeffentlicht_dokumente(rw)` – Veröffentlichte Dokumente: Mitarbeiterseite schreibt und liest innen, die Kundenseite liest eine Kopie im gemeinsamen Ordner.
- `kunden_felder(rw)` – Felder eines Kunden, die ab Trennstufe 2 im gemeinsamen Ordner bleiben (Portal); alle übrigen liegen in kundenstamm.
- `bereiche_php(rw)`

**Aktionsregister**

- `aktionen_im_code(wurzel)` – Aktionen, die der Server tatsächlich bearbeitet: switch-Zweige in app/api/aktionen/*.php, Vergleiche mit $action dort sowie die Listen in orders_action() …
- `aktionen_tabelle(rw)` – Aktion → Eigenschaften mit Standardwerten; doppelte Einträge meldet pruefe_aktionen.
- `php_wert(v)`
- `aktionen_php(rw)`
- `php_ausdruck(v, einzug)` – Python-Wert als PHP-Ausdruck (Listen, Tabellen, Text, Zahl, Wahrheitswert, null) – stabil sortiert nach Eingabe.
- `kachel_ziel(m)`
- `module_php(rw)` – Laufzeitfassung des Modulregisters (ohne Code-Pfade, Agenten oder Hinweise) und der Entscheidungstabelle.
- `pruefe_aktionen(rw)`
- `pruefe_fremddateien(rw, liste)` – Jede Datei unter app/assets/vendor/ hat einen Herkunftsanker mit passender Prüfsumme (HERKUNFT.toml).
- `pruefe_uebungen(rw)` – Jede freigegebene Anwendung hat eine Übung, und die erzeugten Dateien passen zu ihren Quellen (GR-112, werkzeuge/lernen.py).
- `pruefen(rw)`

**Änderungsfolgen**

- `geaenderte_dateien(wurzel, basis)`
- `git(*args)`
- `nur_doku(pfad)`
- `folgen(rw, liste)`
- `folgen_text(e)`
- `steckbrief(rw, mid)`

**Aufruf**

- `main(argv)`

## `werkzeuge/struktur.py`

_Findet Werte im Code, die in Stammdaten oder zentrale Einstellungen gehören könnten. struktur.py suchen --ziel ._

- `gewicht()`
- `git(ziel, *args)`
- `dateien(ziel)`
- `neue_zeilen(ziel, basis)` – Liefert je Datei die Zeilennummern, die gegenüber dem gemeinsamen Stand mit basis neu sind.
- `worte(name)`
- `wert_lesen(text, start)` – Liest ab start bis zur schließenden Klammer, höchstens 4000 Zeichen.
- `literale(wert)`
- `kurz(text, laenge)`
- `konstante_einordnen(name, wert)` – Liefert (Art, Hinweis) oder (None, Grund der Auslassung).
- `datei_pruefen(name, text, listen, ausgelassen)`
- `doppelte(listen)` – Meldet Listen, die in verschiedenen Dateien zu mindestens 80 % gleich sind.
- `register_lesen(ziel, pfade)`
- `suchen(a)`
- `register(a)`
- `main()`

## `werkzeuge/testdaten_erzeugen.py`

_Erzeugt Preise, Mengen und Termine der Testdaten unter tests/fixtures frei erfunden – ohne jeden Bezug zu echten Werten (GR-007). python3 werkzeuge/testdaten_erzeugen.py [--ordner tests/fixtures] Das Skript liest von …_

- `h(*teile)`
- `preis(artikel, woche)` – Erfundener Verkaufspreis in €/kg, auf 5 Cent: Grundpreis 4 bis 36 €, ab der ältesten Woche einzelne Änderungen.
- `flugpreis(artikel, woche)`
- `schluessel(code, name)`
- `angebot_xlsx(pfad)`
- `preisfelder(pfad)` – Liest einen Datenstand: (Dokument, [(Preisfeld, erfundener Wert)]).
- `abweichungen(pfad)` – Anzahl der Preise eines Datenstands, die nicht aus diesem Skript stammen (0 = alles erfunden).
- `datenstand(pfad)`
- `tag(d)`
- `partie(code, name, n)` – Eine erfundene Partie: {Spalte: Wert} (Aufbau der Bestandsliste siehe bestand_xls).
- `bestand_xls(pfad)` – WinAB-Partieliste: Spalten 1 Art.-Nr., 4 Bezeichnung, 6 EK-Gruppe, 8 VK-Gruppe, 9 Status, 12 Ankunft, 14 Partie, 16 MHD, 18 Kolli, 21 netto kg, 22 EK-Preis.
- `ddmmyyyy(v)`
- `referenz(pfad)` – Referenzauswertung (unabhängig von der App): je Artikel Summe kg der eingelagerten Zeilen, frühestes MHD und kg am frühesten MHD.
- `main()`
