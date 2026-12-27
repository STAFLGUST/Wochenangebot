/* STAFL-Plattform · CRM · Vertrieb
   Cockpit, Kunden, Wiedervorlagen (Anruf-Rhythmus), Karte und Auswertung – nach der Vertriebs-CRM-Musterdatei. Der Reiter
   „Wiedervorlagen“ ist vorerst ausgeblendet (Inhaber 04.12.2026; die Ansicht bleibt im Code, die Adresse „#wiedervorlagen“
   öffnet das Cockpit mit „Heute dran“).
   Kunden kommen aus den Stammdaten der Verwaltung (nur lesend, außer Vertreter 2 über die Schnittstelle der Verwaltung);
   das CRM ergänzt je Kunde ein Kundenblatt (Ansprechpartner, Kategorie = Feld segment, Status Aktiv/Interessent/Inaktiv, Wann/Erledigt,
   Wiedervorlage, Kontaktpräferenz), Interessenten und den Aktivitätenverlauf; den nächsten Schritt setzt die Notiz der Übersicht.
   Potenzial, Preise/DB, Bestellmenge, nächster Schritt und Gesprächsnotiz stehen nicht mehr im Kundenblatt (Inhaber 03.12.2026;
   gespeicherte Werte bleiben, GR-006). Phase und Reiter „Pipeline“ entfallen (Inhaber 01.12.2026).
   Ansprechpartner (Inhaber 02.12.2026): Spalte „Kontakt“ in den Listen, Karten im Kundenblatt, Fenster „Ansprechpartner“, Menüs „Anrufen“ und „E-Mail“; Nummern einheitlich angezeigt (telAnzeige), Mobil an der Vorwahl erkannt.
   Cockpit (Mein Cockpit, Master-Cockpit, Kachel „MHD-Ware“ mit Recht crm.mhd_ware – der eigene Reiter entfällt, Inhaber
   01.12.2026), im Kunden-Pop-up der Reiter „Kennzahlen“ und die Karte „Zuletzt gekauft“ in cockpit.js; Reiter „Angebote“
   (Einzelangebot beim Kunden, Rechte einzelangebote.*) in einzelangebot.js.
   Alle Rechte prüft der Server bei jeder Aktion (GR-103) – ausgeblendete Knöpfe sind nur Anzeige. Das CRM öffnet mit „Kunden“
   (Inhaber 02.12.2026). Adresse „#<reiter>“ wählt den Reiter, „#kunden/neu“ öffnet zusätzlich „Neuer Interessent“ (Schnellaktion
   der Startseite des Dashboards), die alte Adresse „#mhd“ das Cockpit mit der Kachel „MHD-Ware“. „Neuer Interessent“ legt den
   Interessenten direkt im CRM an, beim gewählten Vertreter (Fenster von akquise.js, Inhaber 04.12.2026); das alte Fenster
   #dlg-interessent ändert nur noch die Adresse. Den Reiter „Akquise“ sieht nur, wer das Recht crm.master hat (Inhaber 04.12.2026).
   Nach dem Schließen des Kunden-Pop-ups bleibt die Liste, wo sie war (Inhaber 04.12.2026): Bildlauf der Seite und der Tabellen.
   Kein Inline-Skript (Content-Security-Policy), keine fremden Kartendienste: Detailkarte mit Straßen und Gebäuden vom
   eigenen Server (../../assets/detailkarte.js, OpenStreetMap), sonst zeichnet die Seite selbst (Umrisse
   ../../assets/karte.json); PLZ-Mittelpunkte plz.json, Nielsen-Gebiete nielsen.json (werkzeuge/nielsen_gebiete.py). */
'use strict';
(() => {
  const API = '../../api/';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const SU = window.STAFL_SUCHE;   // gemeinsame Suchregel (assets/suche.js): Umlaute auch ausgeschrieben, mehrere Wörter, Nummern
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (n) => `<svg class="i" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  const TAGE = ['montag', 'dienstag', 'mittwoch', 'donnerstag', 'freitag', 'samstag', 'sonntag'];
  const SEITE = 200;   // Zeilen je Abschnitt in den Tabellen („Weitere anzeigen“)
  let csrf = '';
  const S = {
    d: null, tab: 'kunden', byKey: new Map(), signale: new Set(),   // Start mit „Kunden“ (Inhaber 02.12.2026)
    kunden: { q: '', segment: '', vertreter: '', vertreter2: '', angebot: '', wv1: '', wv2: '', termin: '', status: 'offen', mein: false, signal: false, n: SEITE },
    wv: { q: '', vertreter: '', termin: 'alle', wann: [], n: SEITE, reihenfolge: null },
    karte: { ja: true, nein: false, gebiet: '', gebiete: false, suche: '' },
  };

  async function api(action, body, query = '') {
    let res;
    try {
      res = await fetch(API + '?action=' + action + query, {
        method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf } : {}, body: body ? JSON.stringify(body) : undefined,
      });
    } catch { return { status: 0, data: {}, json: false }; }   // keine Verbindung: Aufrufer zeigen „Keine Verbindung zum Server.“
    let data = null;
    try { data = await res.json(); } catch { /* keine JSON-Antwort */ }
    return { status: res.status, data: data || {}, json: data !== null };
  }
  const fehlerText = (r, fallback) => (r.data && r.data.error) || (r.status === 0 ? 'Keine Verbindung zum Server.' : `${fallback} (${r.status}).`);
  let toastZeit = 0;
  function toast(text, fehler = false) {
    const t = $('#crm-toast');
    t.textContent = text; t.className = 'crm-toast zeigen' + (fehler ? ' fehler' : '');
    clearTimeout(toastZeit); toastZeit = setTimeout(() => { t.className = 'crm-toast'; }, fehler ? 4200 : 2200);
  }

  /* ---------- Datum, Zahlen, Namen ---------- */
  const de = (s) => s ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)}` : '—';
  const F = window.STAFL_FORMAT;   // Zahlen und Einheiten wie auf allen Seiten (app/assets/format.js)
  const deZeit = (s) => { const d = new Date(s); return isNaN(d) ? '' : F.datumZeit(d); };
  const heute = () => S.d.heute;
  const wochentag = () => (new Date(heute() + 'T12:00:00').getDay() + 6) % 7;   // Mo = 0 … So = 6
  const tageBis = (iso) => { if (!iso) return Infinity; const a = new Date(iso + 'T12:00:00'), b = new Date(heute() + 'T12:00:00'); return Math.round((a - b) / 86400000); };
  const vName = (nr) => { if (!nr) return ''; const v = S.d.vertreter.find((x) => x.nr === nr); return v ? v.name : nr; };
  const initialen = (name) => { const t = String(name || '').trim().split(/[\s.\-_]+/).filter(Boolean); return (t.length > 1 ? t[0][0] + t[1][0] : (t[0] || '?').slice(0, 2)).toLocaleUpperCase('de-DE'); };
  const darf = () => !!(S.d && S.d.rechte.bearbeiten);
  /* Vorwahl und Rufnummer einer gespeicherten Nummer: die erste Zifferngruppe mit 0 vor einem Leerzeichen, „/“ oder „-“; die
     Rufnummer ohne Gliederung, eine Durchwahl mit Bindestrich bleibt („8104-12“). null: keine solche Vorwahl (international,
     0049, Text) oder ein zweites „/“ (zwei Nummern in einem Feld) – dann bleibt die Eingabe stehen */
  function telTeile(n) {
    const m = /^(0[1-9]\d*)\s*[\s/-]\s*(\d[\d\s-]*)$/.exec(String(n || '').trim().replace(/\s+/g, ' '));
    return m ? [m[1], m[2].replace(/\s+-\s+|\s+/g, '')] : null;
  }
  const vierer = (nr) => { const [n, ...dw] = nr.split('-'); return n.replace(/(\d{4})(?=\d)/g, '$1 ') + (dw.length ? '-' + dw.join('-') : ''); };
  /* Telefonnummern überall gleich zeigen, gespeichert bleibt die Eingabe: Vorwahl, dann die Rufnummer in Viererblöcken von links
     – leichter ins Telefon einzutippen (Inhaber 02.12.2026): „0172 - 630 15 60“ → „0172 6301 560“, „040 7654321-21“ →
     „040 7654 321-21“. Ohne erkennbare Vorwahl die Eingabe, nur „ - “ wird zum Leerzeichen. */
  function telAnzeige(n) {
    const t = telTeile(n);
    return t ? t[0] + ' ' + vierer(t[1]) : String(n || '').trim().replace(/\s+/g, ' ').replace(/\s+-\s+/g, ' ');
  }
  const telZiffern = (n) => String(n || '').replace(/[^\d+]/g, '');   // für tel:-Links und zum Vergleichen
  /* Mobilnummer an der Vorwahl erkennen (015x, 016x, 017x, auch +49 / 0049) – entscheidet nur die Beschriftung */
  const istMobil = (n) => /^(?:(?:\+|00)490?|0)1[5-7]/.test(telZiffern(n));
  /* Zwei Nummern in einem Feld („… / …“) dürfen zwischen den Nummern umbrechen, eine Nummer nie (.tel-teil) */
  const telLink = (n) => `<a href="tel:${esc(telZiffern(n))}">${telAnzeige(n).split(' / ').map((t) => `<span class="tel-teil">${esc(t)}</span>`).join(' / ')}</a>`;
  /* Ansprechpartner eines Kunden: die des Kundenblatts (i = Stelle; der erste ist der Hauptansprechpartner, haupt), danach
     Namen aus den Stammdaten bzw. der Adresse des Interessenten (stamm), die im Kundenblatt nicht schon stehen – nur Name */
  function kontaktListe(k) {
    const crm = k.crm.kontakte.map((p, i) => ({ ...p, i, haupt: i === 0 }));
    const da = new Set(crm.map((p) => String(p.name || '').trim().toLocaleLowerCase('de')));
    const stamm = new Map();
    for (const n of String(k.ansprechpartner || '').split(/[,;\n]+/).map((x) => x.trim()).filter(Boolean)) {
      const s = n.toLocaleLowerCase('de');
      if (!da.has(s) && !stamm.has(s)) stamm.set(s, { name: n, stamm: true });
    }
    return [...crm, ...stamm.values()];
  }
  /* Nummern eines Ansprechpartners mit Art („Mobil“ an der Vorwahl, sonst „Telefon“), doppelte einmal */
  const nummern = (p) => [...new Set([p.telefon, p.telefon2].map((x) => String(x || '').trim()).filter(Boolean))].map((nr) => ({ nr, art: istMobil(nr) ? 'Mobil' : 'Telefon' }));
  /* Alle Nummern eines Kunden mit Inhaber: Zentrale, dann je Ansprechpartner (Hauptansprechpartner zuerst); gleiche Ziffern
     einmal, die erste gewinnt (Menü „Anrufen“, Suche, Cockpit) */
  function anrufNummern(k) {
    const l = [...(k.telefon ? [{ nr: k.telefon, wer: 'Zentrale', art: '' }] : []),
      ...kontaktListe(k).flatMap((p) => nummern(p).map((x) => ({ nr: x.nr, wer: p.name || 'Ansprechpartner', art: x.art + (p.haupt ? ' · Hauptansprechpartner' : '') })))];
    return l.filter((x, j) => l.findIndex((y) => telZiffern(y.nr) === telZiffern(x.nr)) === j);
  }
  const telefone = (k) => anrufNummern(k).map((x) => x.nr);
  /* Namen aller Ansprechpartner mit Funktion (Suche der Wiedervorlagen) */
  const namen = (k) => kontaktListe(k).map((p) => (p.name || '') + (p.funktion ? ` (${p.funktion})` : ''));
  const nrZeile = (art, nr) => `<div class="crm-nr"><span class="art">${esc(art)}</span>${telLink(nr)}</div>`;
  /* Spalte „Kontakt“ (Kundenliste, Wiedervorlagen): Zentrale, Hauptansprechpartner mit seinen eigenen Nummern, weitere als
     Hinweis – jede Nummer steht bei ihrem Besitzer (vorher zwei unabhängige Spalten, Inhaber 02.12.2026) */
  function kontaktZelle(k) {
    const l = kontaktListe(k), h = l[0], rest = l.slice(1);
    const haupt = h ? `<div class="haupt"><div class="person"><b>${esc(h.name || 'Ohne Namen')}</b>${h.funktion ? `<span class="gedaempft"> · ${esc(h.funktion)}</span>` : ''}</div>${nummern(h).map((x) => nrZeile(x.art, x.nr)).join('')}</div>` : '';
    const weitere = rest.length ? `<div class="gedaempft">+${rest.length} ${rest.length === 1 ? 'weiterer' : 'weitere'}: ${esc(rest.slice(0, 2).map((p) => p.name || 'ohne Namen').join(', '))}${rest.length > 2 ? ' …' : ''}</div>` : '';
    const leer = h ? '' : `<div class="gedaempft">Kein Ansprechpartner${darf() ? ` · <button type="button" class="crm-link" data-kontakt-ergaenzen="${esc(k.key)}">ergänzen</button>` : ''}</div>`;
    return `<div class="crm-kontaktzelle">${k.telefon ? nrZeile('Zentrale', k.telefon) : ''}${haupt}${weitere}${leer}</div>`;
  }
  /* Spalte „Angebot“: wirksame Angebote aus der Verwaltung (nur Namen); Interessenten haben keine (Inhaber 02.12.2026) */
  const angebotZelle = (k) => (k.art === 'interessent' ? '<span class="gedaempft">—</span>'
    : k.angebote.map((a) => `<div>${esc(a)}</div>`).join('') || '<span class="gedaempft">ohne Angebot</span>');
  const anschrift = (k) => [k.strasse, [k.plz, k.ort].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const firmaKnopf = (k) => `<button type="button" class="crm-firma" data-oeffnen="${esc(k.key)}">${esc(k.firma || 'Ohne Firmenname')}</button>`;
  const opts = (liste, wert_, leer = '', text = (v) => v) => (leer !== null ? `<option value="">${esc(leer)}</option>` : '') + liste.map((v) => `<option value="${esc(v)}"${v === wert_ ? ' selected' : ''}>${esc(text(v))}</option>`).join('');
  /* „Donnerstag - 14-tägig (gerade KW)“ → „Do, gerade KW“: in der Spalte „Wann“ bleibt die richtige Woche lesbar; gespeichert wird der volle Text */
  const rhythmusKurz = (r) => r.replace(/^(\S\S)\S* - /, '$1, ').replace(/14-tägig \((.+)\)/, '$1');
  const vOpts = (wert_, leer = 'Alle Vertreter') => `<option value="">${esc(leer)}</option>` + S.d.vertreter.map((v) => `<option value="${esc(v.nr)}"${v.nr === wert_ ? ' selected' : ''}>${esc(v.name)}</option>`).join('');

  /* Anruf-Rhythmus: in wie vielen Tagen ist der nächste Termin? (wöchentlich, 14-tägig gerade/ungerade KW; „Monatlich“ ohne Tag) */
  function kw(d) { const x = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); x.setUTCDate(x.getUTCDate() + 4 - (x.getUTCDay() || 7)); const y = new Date(Date.UTC(x.getUTCFullYear(), 0, 1)); return Math.ceil(((x - y) / 86400000 + 1) / 7); }
  function naechsterAnruf(r) {
    const v = String(r || '').toLowerCase(), tag = TAGE.findIndex((t) => v.includes(t));
    if (tag < 0) return Infinity;
    const h = new Date(heute() + 'T12:00:00'), delta = (tag - wochentag() + 7) % 7;
    const gerade = v.includes('ungerade') ? 1 : (v.includes('gerade') ? 0 : -1);
    for (let o = delta; o <= delta + 14; o += 7) { const d = new Date(h); d.setDate(h.getDate() + o); if (gerade < 0 || kw(d) % 2 === gerade) return o; }
    return Infinity;
  }
  const heuteAnrufen = (k) => k.crm.anrufAktiv && (naechsterAnruf(k.crm.rhythmus1) === 0 || naechsterAnruf(k.crm.rhythmus2) === 0);
  /* Termin-Filter: „heute“ und „offen“ nach dem Anruf-Rhythmus, die übrigen nach dem Datum der Wiedervorlage */
  function terminPasst(k, w) {
    const t = tageBis(k.crm.wiedervorlage), hat = !!k.crm.wiedervorlage;
    switch (w) {
      case 'heute': return heuteAnrufen(k);
      case 'offen': return k.crm.anrufAktiv && k.crm.anrufStatus !== 'Erledigt' && !!(k.crm.rhythmus1 || k.crm.rhythmus2);
      case 'ueber': return hat && t < 0;
      case 'wv-heute': return hat && t === 0;
      case 'woche': return hat && t >= 0 && t <= 6 - wochentag();   // heute bis Sonntag
      case 'kuenftig': return hat && t > 0;
      case 'ohne': return !hat;
      default: return true;
    }
  }
  const faellig = () => S.d.kunden.filter((k) => k.crm.wiedervorlage && tageBis(k.crm.wiedervorlage) <= 0);

  /* ---------- Kopf, Anmeldung, Thema ---------- */
  function fehler(text) { $('#crm-login').hidden = true; $('#crm-app').hidden = true; $('#crm-err').hidden = false; $('#crm-err').textContent = text; }
  function zeigeAnmeldung(ziel) {
    if (ziel) $('#crm-login a').setAttribute('href', ziel);
    $('#crm-login').hidden = false; $('#crm-app').hidden = true; $('#crm-user').hidden = true;
  }
  // Im Echtbetrieb führt das Logo zum Dashboard unter der zentralen Anmeldung, sonst zum Dashboard dieses Servers
  const ECHT = /(^|\.)dashboard-stafl\.de$/.test(location.hostname);
  if (ECHT) $('#crm-zurueck').href = 'https://dashboard-stafl.de/';
  const verwaltungKunden = () => (ECHT ? 'https://verwaltung.dashboard-stafl.de/admin/' : '../../admin/') + '#kunden';

  /* ---------- Reiter ---------- */
  function zeigeTab(tab) {
    S.tab = tab;
    for (const b of $$('#crm-tabs button')) b.setAttribute('aria-selected', String(b.dataset.tab === tab));
    const leiste = $('#crm-tabs'), an = $('#crm-tabs [aria-selected="true"]');   // am Handy: der gewählte Reiter in die Mitte der Leiste
    if (an) leiste.scrollLeft = an.offsetLeft - leiste.offsetLeft - (leiste.clientWidth - an.offsetWidth) / 2;
    for (const p of $$('.crm-tab')) p.hidden = p.id !== 'tab-' + tab;
    try { history.replaceState(null, '', '#' + tab); } catch { /* egal */ }
    zeichne();
  }
  $('#crm-tabs').addEventListener('click', (e) => { const b = e.target.closest('button[data-tab]'); if (b) zeigeTab(b.dataset.tab); });
  /* Neu zeichnen, ohne dass die Liste springt (Inhaber 04.12.2026): Bildlauf der Seite und der Tabellen im offenen Reiter
     bleibt – für alles, was die Liste hinter dem Kunden-Pop-up neu zeichnet (Schließen, Ansprechpartner, Adresse). Filter
     und Reiterwechsel zeichnen ohne amOrt und beginnen oben. */
  function amOrt(neu) {
    const panel = $('#tab-' + S.tab), y = scrollY, lauf = $$('.crm-tabelle-rahmen', panel).map((el) => el.scrollTop);
    neu();
    $$('.crm-tabelle-rahmen', panel).forEach((el, i) => { if (lauf[i]) el.scrollTop = lauf[i]; });
    if (scrollY !== y) scrollTo(scrollX, y);
  }
  function zeichne() {
    const n = faellig().length;
    $('#crm-faellig').hidden = !n; $('#crm-faellig').textContent = n || '';
    ({ cockpit, kunden, wiedervorlagen, akquise, karte, auswertung })[S.tab]();
  }

  /* ---------- Daten ---------- */
  function setzeDaten(d) {
    S.d = d;
    S.byKey = new Map(d.kunden.map((k) => [k.key, k]));
    $('#crm-export').hidden = !d.rechte.exportieren;
  }
  /* Eintrag nach dem Speichern ersetzen (Server liefert den ganzen Eintrag zurück) */
  function ersetze(k) {
    if (!k) return;
    S.byKey.set(k.key, k);
    if (k.art === 'akquise') return;   // Kontakte der Akquise führt akquise.js – in den Listen des CRM stehen sie nicht
    const i = S.d.kunden.findIndex((x) => x.key === k.key);
    if (i >= 0) S.d.kunden[i] = k; else { S.d.kunden.push(k); S.d.kunden.sort((x, y) => x.firma.localeCompare(y.firma, 'de')); }
  }
  /* vorher: Stand der Ansprechpartner beim Öffnen – der Server lehnt mit 409 ab, wenn jemand sie inzwischen geändert hat;
     die Basis steht dann auf seiner Fassung, die Liste wird neu gezeigt */
  async function speichereFelder(key, felder, vorher = null) {
    const r = await api('crm_kunde_save', vorher ? { key, felder, vorher } : { key, felder });
    const neu = (r.status === 200 || r.status === 409) ? r.data.kunde : null;
    if (neu) { ersetze(neu); if (basis.key === key) for (const f of Object.keys(vorher || {})) basis[f] = neu.crm[f]; }
    if (r.status === 409 && neu && vorher && 'kontakte' in vorher) kontakteNeuZeichnen(neu);
    if (r.status !== 200) { toast(fehlerText(r, 'Speichern fehlgeschlagen'), true); return null; }
    return neu;
  }

  /* ---------- Cockpit (cockpit.js): Mein Cockpit, Master-Cockpit ---------- */
  function kpi(titel, w, zusatz = '', cls = '') { return `<div class="crm-wert crm-glas ${cls}"><span>${esc(titel)}</span><b>${esc(w)}</b>${zusatz ? `<small>${esc(zusatz)}</small>` : ''}</div>`; }
  /* Hilfsfunktionen des CRM für cockpit.js (Cockpit, Kennzahlen und „Zuletzt gekauft“ im Kunden-Pop-up), einzelangebot.js, senden.js,
     akquise.js und interessen.js */
  const CK = { api, esc, icon, toast, fehlerText, de, deZeit, vName, firmaKnopf, tageBis, heuteAnrufen, darf, ersetze, neuZeichnen: () => zeichne(),
    anrufNummern, telZiffern, opts, alle: () => S.byKey.values(), vergessen: (key) => S.byKey.delete(key),   // akquise.js
    daten: () => S.d, kunde: (key) => S.byKey.get(key), heute: () => S.d.heute, offen: () => offenKey, zeigeTab,
    mailAdressen, kontaktListe, oeffne, neueAktivitaet,   // senden.js
    senden: (id) => window.STAFL_CRM_SENDEN.oeffnen(offenKey, 'e:' + id, CK),   // „Per E-Mail senden“ im Reiter „Angebote“
    einzelListe: (key, l) => { if (window.STAFL_CRM_SENDEN) window.STAFL_CRM_SENDEN.liste(key, l); },
    kundenAlle: () => { Object.assign(S.kunden, { mein: false, vertreter: '', vertreter2: '', signal: false, n: SEITE }); zeigeTab('kunden'); } };
  function cockpit() {
    if (window.STAFL_CRM_COCKPIT) window.STAFL_CRM_COCKPIT.zeichne($('#tab-cockpit'), CK);
    else $('#tab-cockpit').innerHTML = '<p class="crm-fehler">Das Cockpit konnte nicht geladen werden.</p>';
  }
  /* Akquise (akquise.js): Pool möglicher Kunden, „Meine Akquise“, Übernahme ins CRM */
  function akquise() {
    if (window.STAFL_CRM_AKQUISE) window.STAFL_CRM_AKQUISE.zeichne($('#tab-akquise'), CK);
    else $('#tab-akquise').innerHTML = '<p class="crm-fehler">Die Akquise konnte nicht geladen werden.</p>';
  }

  /* ---------- Kunden ---------- */
  /* Status-Filter: „offen“ = Aktive und Interessenten (Standard), „alle“, sonst genau dieser Status */
  const STATUS_FILTER = [['offen', 'Aktive und Interessenten'], ['Aktiv', 'Nur aktive'], ['Interessent', 'Nur Interessenten'], ['Inaktiv', 'Nur inaktive'], ['alle', 'Alle']];
  const TERMIN_FILTER = [['', 'Termin'], ['ueber', 'Wiedervorlage überfällig'], ['wv-heute', 'Wiedervorlage heute'], ['woche', 'Wiedervorlage diese Woche'],
    ['kuenftig', 'Wiedervorlage künftig'], ['ohne', 'ohne Termin']];
  const statusPasst = (k) => S.kunden.status === 'alle' || (S.kunden.status === 'offen' ? k.crm.status !== 'Inaktiv' : k.crm.status === S.kunden.status);
  const istMein = (k) => k.vertreter === S.d.ich || k.vertreter2 === S.d.ich;
  /* Filter „Wiedervorlage 1/2“ je Rhythmus (Inhaber 02.12.2026): '+' mit, '-' ohne, sonst genau dieser Rhythmus */
  const wvPasst = (r, w) => (w === '+' ? !!r : w === '-' ? !r : r === w);
  /* Filter „Angebot“: '-' = Kunden ohne Angebot (Interessenten haben keine und zählen nicht), sonst Angebotsname */
  const angebotPasst = (k, a) => (a === '-' ? k.art !== 'interessent' && !k.angebote.length : k.angebote.includes(a));
  /* Wer sucht, sucht über alle Vertreter: „Meine Kunden“ und die Vertreter-Auswahl ruhen, solange etwas im Suchfeld
     steht (Inhaber 02.12.2026); die übrigen Filter gelten weiter */
  const sucheAktiv = () => SU.woerter(S.kunden.q).length > 0;
  function kundenListe() {
    const f = S.kunden, q = SU.woerter(f.q), sig = f.signal ? S.signale : null, vt = !q.length;
    return S.d.kunden.filter((k) => {
      if (!statusPasst(k)) return false;
      if (sig && !sig.has(k.key)) return false;
      if (vt && f.mein && !istMein(k)) return false;
      if (f.segment && k.crm.segment !== f.segment) return false;
      if (vt && f.vertreter && k.vertreter !== f.vertreter) return false;
      if (vt && f.vertreter2 && (f.vertreter2 === '-' ? k.vertreter2 : k.vertreter2 !== f.vertreter2)) return false;
      if (f.angebot && !angebotPasst(k, f.angebot)) return false;
      if (f.wv1 && !wvPasst(k.crm.rhythmus1, f.wv1)) return false;
      if (f.wv2 && !wvPasst(k.crm.rhythmus2, f.wv2)) return false;
      if (f.termin && !terminPasst(k, f.termin)) return false;
      return SU.passt(q, suchText(k));
    });
  }
  /* Vertreter 2 direkt in der Liste: Interessenten mit „CRM bearbeiten“, Kunden der Verwaltung zusätzlich mit „Kunden bearbeiten“ */
  const v2Aenderbar = (k) => darf() && (k.art === 'interessent' || !!S.d.rechte.stammdaten);
  function v2Zelle(k) {
    if (!v2Aenderbar(k)) return k.vertreter2 ? `<div class="gedaempft">Vertreter 2: ${esc(vName(k.vertreter2))}</div>` : '';
    return `<label class="crm-zweit">Vertreter 2<select class="crm-v2" data-v2-key="${esc(k.key)}" aria-label="Vertreter 2 ${esc(k.firma)}">${vOpts(k.vertreter2, '– kein Vertreter 2 –')}</select></label>`;
  }
  /* Wann (Anruf-Rhythmus der Wiedervorlage) und darunter „Wiedervorlage 2“ (zweiter Rhythmus) – beide direkt in der Liste
     änderbar (Inhaber 02.12.2026) */
  function wannZelle(k) {
    if (!darf()) return (k.crm.rhythmus1 ? esc(k.crm.rhythmus1) : '<span class="gedaempft">—</span>') + (k.crm.rhythmus2 ? `<div class="gedaempft">Wiedervorlage 2: ${esc(k.crm.rhythmus2)}</div>` : '');
    return `<select data-feld="rhythmus1" data-key="${esc(k.key)}" aria-label="Wann ${esc(k.firma)}" title="${esc(k.crm.rhythmus1 || '')}">${opts(S.d.rhythmen, k.crm.rhythmus1, 'nicht festgelegt', rhythmusKurz)}</select>`
      + `<label class="crm-zweit">Wiedervorlage 2<select data-feld="rhythmus2" data-key="${esc(k.key)}" aria-label="Wiedervorlage 2 ${esc(k.firma)}" title="${esc(k.crm.rhythmus2 || '')}">${opts(S.d.rhythmen, k.crm.rhythmus2, 'nicht festgelegt', rhythmusKurz)}</select></label>`;
  }
  /* Durchsuchbarer Text eines Kunden (Kundenliste und Kartensuche), zwischengespeichert bis zum nächsten Laden */
  function suchText(k) {
    if (!k._suche) k._suche = SU.heu(k.firma, k.nr, k.gruppe, k.gruppeNr ? 'KG ' + k.gruppeNr : '', k.plz, k.ort, k.email, k.telefon, k.ansprechpartner, vName(k.vertreter), vName(k.vertreter2),
      k.crm.kontakte.flatMap((p) => [p.name, p.funktion, p.telefon, p.telefon2, p.email]), k.crm.interessen.flatMap((x) => [...x.b, x.t]));   // auch „Interessiert sich für“
    return k._suche;
  }
  /* Auswahl „Meine Kunden · Alle · Mit Signal“ – eigene Funktion, weil die Signale nach dem Start nachkommen (signaleLaden) */
  function kundenChips() {
    const f = S.kunden, ich = S.d.ich, mein = f.mein && !sucheAktiv();
    const nMein = ich ? S.d.kunden.filter((k) => statusPasst(k) && istMein(k)).length : 0;
    return `<div class="crm-chips" role="group" aria-label="Auswahl">${ich ? `<button type="button" data-k-chip="mein" aria-pressed="${mein && !f.signal}">Meine Kunden <b>${nMein}</b></button>` : ''}
      <button type="button" data-k-chip="alle" aria-pressed="${!mein && !f.signal}">Alle <b>${S.d.kunden.filter(statusPasst).length}</b></button>
      ${S.signale.size ? `<button type="button" data-k-chip="signal" aria-pressed="${f.signal}">Mit Signal <b>${S.signale.size}</b></button>` : ''}</div>`;
  }
  /* Kunden mit Signal im eigenen Bereich (eigener Vertreter, mit Master-Recht sonst alle) – nach dem Start nachgeladen, damit
     die Liste nicht auf die Umsatzdaten wartet; ersetzt dann nur die Auswahl, nicht die Tabelle (Fokus bleibt) */
  async function signaleLaden() {
    const r = await api('crm_signale');
    if (r.status !== 200 || !r.data.ok) return;   // ohne Signale fehlt nur die Auswahl „Mit Signal“
    S.signale = new Set(r.data.keys);
    const c = S.tab === 'kunden' && $('#tab-kunden .crm-chips');
    if (c) c.outerHTML = kundenChips();
  }
  function kunden() {
    const f = S.kunden, liste = kundenListe(), b = darf();
    const host = $('#tab-kunden'), suche = sucheAktiv();
    const angebote = [...new Set(S.d.kunden.flatMap((k) => k.angebote))].sort((a, c) => a.localeCompare(c, 'de'));
    const wahl = (w, t, wert_) => `<option value="${esc(w)}"${w === wert_ ? ' selected' : ''}>${esc(t)}</option>`;
    const wvWahl = (id, titel, w) => `<select id="${id}" aria-label="${titel}">${wahl('', titel, w)}${wahl('+', 'mit ' + titel, w)}${wahl('-', 'ohne ' + titel, w)}${S.d.rhythmen.map((r) => wahl(r, r, w)).join('')}</select>`;
    const fokus = document.activeElement && document.activeElement.id === 'k-suche' ? document.activeElement.selectionStart : null;
    host.innerHTML = `
      <div class="crm-titel"><h1>Kunden</h1><p>${liste.length} von ${S.d.kunden.length}${suche && (f.mein || f.vertreter || f.vertreter2) ? ' · Suche über alle Vertreter' : ''} · Stammdaten aus der Verwaltung, Kundenblatt im CRM</p>
        ${b ? `<button type="button" class="btn primary" data-neu-interessent>${icon('plus')}Interessent</button>` : ''}</div>
      ${kundenChips()}
      <div class="crm-leiste">
        <label class="crm-suche"><span class="sr-only">Suchen</span>${icon('search')}<input type="search" id="k-suche" value="${esc(f.q)}" placeholder="Firma, Kundennummer, Kundengruppe, Ort, Ansprechpartner, Telefon, Interesse …"></label>
        <select id="k-status" aria-label="Status">${STATUS_FILTER.map(([w, t]) => `<option value="${w}"${f.status === w ? ' selected' : ''}>${t}</option>`).join('')}</select>
        <select id="k-vertreter" aria-label="Vertreter 1">${vOpts(f.vertreter, 'Vertreter 1')}</select>
        <select id="k-vertreter2" aria-label="Vertreter 2">${vOpts(f.vertreter2, 'Vertreter 2').replace('</option>', `</option>${wahl('-', 'ohne Vertreter 2', f.vertreter2)}`)}</select>
        <select id="k-angebot" aria-label="Angebot">${wahl('', 'Angebot', f.angebot)}${wahl('-', 'ohne Angebot', f.angebot)}${angebote.map((a) => wahl(a, a, f.angebot)).join('')}</select>
        <select id="k-segment" aria-label="Kategorie">${opts(S.d.segmente, f.segment, 'Kategorie')}</select>
        ${wvWahl('k-wv1', 'Wiedervorlage 1', f.wv1)}${wvWahl('k-wv2', 'Wiedervorlage 2', f.wv2)}
        <select id="k-termin" aria-label="Termin der Wiedervorlage">${TERMIN_FILTER.map(([w, t]) => wahl(w, t, f.termin)).join('')}</select>
      </div>
      <div class="crm-tabelle-rahmen crm-glas crm-karten-rahmen"><table class="crm-tabelle crm-karten" id="k-tabelle">
        <thead><tr><th>Kunde</th><th>Kontakt</th><th>Vertreter</th><th>Angebot</th><th>Kategorie</th><th>Status</th><th>Wiedervorlage</th></tr></thead>
        <tbody>${liste.slice(0, f.n).map((k) => `<tr class="${k.aktiv ? '' : 'aus'}">
          <td class="kunde">${firmaKnopf(k)} ${k.art === 'interessent' ? '<span class="crm-pille info">Interessent</span>' : ''}<div class="gedaempft">${k.nr ? 'KN ' + esc(k.nr) + ' · ' : ''}${esc(anschrift(k) || 'Anschrift fehlt')}</div></td>
          <td class="kontakt" data-label="Kontakt">${kontaktZelle(k)}</td>
          <td class="nw vt" data-label="Vertreter">${vName(k.vertreter) ? esc(vName(k.vertreter)) : '<span class="gedaempft">—</span>'}${v2Zelle(k)}</td>
          <td class="angebot" data-label="Angebot">${angebotZelle(k)}</td>
          <td data-label="Kategorie">${b ? `<select data-feld="segment" data-key="${esc(k.key)}" aria-label="Kategorie ${esc(k.firma)}">${opts(S.d.segmente, k.crm.segment, null)}</select>` : esc(k.crm.segment)}</td>
          <td data-label="Status">${b ? `<select data-feld="status" data-key="${esc(k.key)}" aria-label="Status ${esc(k.firma)}">${opts(S.d.status, k.crm.status, null)}</select>` : esc(k.crm.status)}</td>
          <td class="wann" data-label="Wiedervorlage">${wannZelle(k)}</td>
        </tr>`).join('') || '<tr><td colspan="7" class="crm-leer">Keine Kunden gefunden.</td></tr>'}</tbody></table>
        ${liste.length > f.n ? `<div class="crm-mehr"><button type="button" class="btn" data-mehr="kunden">Weitere ${Math.min(SEITE, liste.length - f.n)} anzeigen (${liste.length - f.n} übrig)</button></div>` : ''}
      </div>`;
    if (fokus !== null) { const i = $('#k-suche'); i.focus(); i.setSelectionRange(fokus, fokus); }
  }
  let suchZeit = 0;
  document.addEventListener('input', (e) => {
    if (e.target.id === 'k-suche') { S.kunden.q = e.target.value; S.kunden.n = SEITE; clearTimeout(suchZeit); suchZeit = setTimeout(kunden, 150); }
    if (e.target.id === 'wv-suche') { S.wv.q = e.target.value; S.wv.n = SEITE; clearTimeout(suchZeit); suchZeit = setTimeout(() => wiedervorlagen(true), 150); }
    if (e.target.id === 'km-suche') { S.karte.suche = e.target.value; suchTreffer(true); }
  });

  /* ---------- Wiedervorlagen (Anrufliste) ---------- */
  function wvReihenfolge() {
    // Einmal je Aufruf festgelegt, damit Zeilen beim Bearbeiten nicht springen: aktiv vor inaktiv, offen vor erledigt, nächster Anruf zuerst
    const sort = S.d.kunden.slice().sort((a, b) => (a.crm.anrufAktiv === b.crm.anrufAktiv ? 0 : a.crm.anrufAktiv ? -1 : 1)
      || ((a.crm.anrufStatus === 'Erledigt') - (b.crm.anrufStatus === 'Erledigt'))
      || (naechsterAnruf(a.crm.rhythmus1) - naechsterAnruf(b.crm.rhythmus1)) || (naechsterAnruf(a.crm.rhythmus2) - naechsterAnruf(b.crm.rhythmus2))
      || a.firma.localeCompare(b.firma, 'de'));
    S.wv.reihenfolge = sort.map((k) => k.key);
  }
  function wvListe() {
    if (!S.wv.reihenfolge) wvReihenfolge();
    const bekannt = new Set(S.wv.reihenfolge);
    for (const k of S.d.kunden) if (!bekannt.has(k.key)) S.wv.reihenfolge.push(k.key);
    const f = S.wv, q = SU.woerter(f.q);
    return S.wv.reihenfolge.map((key) => S.byKey.get(key)).filter((k) => {
      if (!k) return false;
      if (f.vertreter && k.vertreter !== f.vertreter && k.vertreter2 !== f.vertreter) return false;
      if (f.wann.length && !f.wann.includes(k.crm.rhythmus1 || '__ohne__')) return false;
      if (!terminPasst(k, f.termin)) return false;
      return SU.passt(q, SU.heu(k.firma, k.nr, k.ort, namen(k), telefone(k)));
    });
  }
  function wiedervorlagen(nurTabelle = false) {
    const f = S.wv, b = darf(), liste = wvListe();
    const rh = ['', ...S.d.rhythmen];
    const alleWann = [...new Set(S.d.kunden.map((k) => k.crm.rhythmus1 || '__ohne__'))].sort((x, y) => (x === '__ohne__' ? -1 : y === '__ohne__' ? 1 : x.localeCompare(y, 'de')));
    const sel = (k, feld, liste_, aria, cls = '') => b ? `<select data-feld="${feld}" data-key="${esc(k.key)}" class="${cls}" aria-label="${esc(aria)} ${esc(k.firma)}">${liste_}</select>` : '';
    const zeile = (k) => {
      const st = k.crm.anrufStatus, ak = k.crm.anrufAktiv ? 'Ja' : 'Nein';
      return `<tr class="${k.crm.anrufAktiv ? '' : 'aus'}">
        <td class="aktiv" data-label="Aktiv">${b ? sel(k, 'anrufAktiv', `<option value="Ja"${ak === 'Ja' ? ' selected' : ''}>Ja</option><option value="Nein"${ak === 'Nein' ? ' selected' : ''}>Nein</option>`, 'Aktiv', 'st-' + ak) : esc(ak)}</td>
        <td class="kunde">${firmaKnopf(k)}${k.art === 'interessent' ? ' <span class="crm-pille info">Interessent</span>' : ''}${k.nr ? `<div class="gedaempft">KN ${esc(k.nr)}</div>` : ''}${k.crm.naechsterSchritt ? `<div class="gedaempft${tageBis(k.crm.wiedervorlage) < 0 ? ' crm-ueber' : ''}">${esc(k.crm.naechsterSchritt)}${k.crm.wiedervorlage ? ' · ' + de(k.crm.wiedervorlage) : ''}</div>` : ''}</td>
        <td class="kontakt" data-label="Kontakt">${kontaktZelle(k)}</td>
        <td class="m-aus l-aus">${esc(k.angebote.join(', ') || '—')}</td>
        <td class="nw m-aus">${esc(vName(k.vertreter) || '—')}${k.vertreter2 ? `<div class="gedaempft">${esc(vName(k.vertreter2))}</div>` : ''}</td>
        <td class="wann" data-label="Wann / Wann 2">${b ? sel(k, 'rhythmus1', opts(rh.slice(1), k.crm.rhythmus1, '— Wann —'), 'Wann') + sel(k, 'rhythmus2', opts(rh.slice(1), k.crm.rhythmus2, '— Wann 2 —'), 'Wann 2')
          : esc(k.crm.rhythmus1 || '—') + (k.crm.rhythmus2 ? `<div class="gedaempft">${esc(k.crm.rhythmus2)}</div>` : '')}</td>
        <td class="erledigt" data-label="Erledigt">${b ? sel(k, 'anrufStatus', opts(S.d.anruf, st, null), 'Erledigt', 'st-' + st) : `<span class="crm-pille ${st === 'Erledigt' ? 'ok' : st === 'Nochmal' ? 'warn' : 'fehler'}">${esc(st)}</span>`}</td>
      </tr>`;
    };
    const tabelle = `<table class="crm-tabelle crm-karten" id="wv-tabelle"><thead><tr><th>Aktiv</th><th>Kunde</th><th>Kontakt</th><th class="m-aus l-aus">Angebot</th><th class="m-aus">Vertreter</th><th>Wann / Wann 2</th><th>Erledigt</th></tr></thead>
      <tbody>${liste.slice(0, f.n).map(zeile).join('') || '<tr><td colspan="7" class="crm-leer">Keine Kunden für diese Auswahl.</td></tr>'}</tbody></table>
      ${liste.length > f.n ? `<div class="crm-mehr"><button type="button" class="btn" data-mehr="wv">Weitere ${Math.min(SEITE, liste.length - f.n)} anzeigen (${liste.length - f.n} übrig)</button></div>` : ''}`;
    if (nurTabelle && $('#wv-rahmen')) { $('#wv-rahmen').innerHTML = tabelle; $('#wv-anzahl').textContent = `${liste.length} von ${S.d.kunden.length} Kunden`; return; }
    const offenDetails = $('#wv-wann') && $('#wv-wann').open;
    $('#tab-wiedervorlagen').innerHTML = `
      <div class="crm-titel"><h1>Wiedervorlagen</h1><p id="wv-anzahl">${liste.length} von ${S.d.kunden.length} Kunden</p></div>
      <div class="crm-leiste">
        <label class="crm-suche"><span class="sr-only">Suchen</span>${icon('search')}<input type="search" id="wv-suche" value="${esc(f.q)}" placeholder="Firma, Ansprechpartner, Telefon …"></label>
        <select id="wv-termin" aria-label="Termin">
          ${[['alle', 'Alle Kunden'], ['heute', 'Heute anrufen'], ['offen', 'Anruf offen (mit Rhythmus)'], ['ueber', 'Wiedervorlage überfällig'], ['wv-heute', 'Wiedervorlage heute'], ['kuenftig', 'Wiedervorlage künftig']]
            .map(([v, l]) => `<option value="${v}"${f.termin === v ? ' selected' : ''}>${l}</option>`).join('')}
        </select>
        <details class="crm-mehrfach" id="wv-wann" data-menue${offenDetails ? ' open' : ''}><summary>${f.wann.length ? `Wann: ${f.wann.length} gewählt` : 'Wann: alle'}</summary>
          <div class="optionen"><button type="button" class="btn" id="wv-wann-alle">Alle Wann-Werte zeigen</button>
          ${alleWann.map((w) => `<label><input type="checkbox" data-wann value="${esc(w)}"${f.wann.includes(w) ? ' checked' : ''}><span>${w === '__ohne__' ? '— nicht festgelegt —' : esc(w)}</span></label>`).join('')}</div></details>
        <select id="wv-vertreter" aria-label="Vertreter">${vOpts(f.vertreter)}</select>
        ${b ? '<button type="button" class="btn" id="wv-neu-sortieren" title="Liste neu nach dem nächsten Anruf ordnen">Neu ordnen</button>' : ''}
      </div>
      <div class="crm-tabelle-rahmen crm-glas crm-karten-rahmen" id="wv-rahmen">${tabelle}</div>
      <p class="crm-klein" style="margin-top:10px">Änderungen werden sofort gespeichert. Die Reihenfolge bleibt beim Bearbeiten stehen – „Neu ordnen“ sortiert nach dem nächsten Anruf.</p>`;
  }

  /* ---------- Karte (eigene Zeichnung, Web-Mercator wie die Auswertung der Verwaltung) ---------- */
  const px = (lon) => (lon + 180) * 100;
  const py = (lat) => { const l = Math.max(-85, Math.min(85, lat)) * Math.PI / 180; return (180 - Math.log(Math.tan(Math.PI / 4 + l / 2)) * 180 / Math.PI) * 100; };
  const STAEDTE = [['Hamburg', 53.55, 10.0], ['Berlin', 52.52, 13.405], ['München', 48.137, 11.575], ['Köln', 50.937, 6.96], ['Frankfurt', 50.11, 8.682],
    ['Hannover', 52.375, 9.732], ['Bremen', 53.079, 8.802], ['Kiel', 54.323, 10.123], ['Leipzig', 51.34, 12.375], ['Stuttgart', 48.776, 9.177], ['Nürnberg', 49.452, 11.077], ['Dortmund', 51.514, 7.468]];
  let geo = null, geoLaden = null, vb = null, voll = null, kmPunkte = [], detail = null, adr = null, adrZeit = 0;
  let kmLagen = {}, kmProGebiet = {}, zielNachZeichnen = null;
  function ladeGeo() {
    if (geo) return Promise.resolve(geo);
    if (!geoLaden) {
      const json = (url, fehler) => fetch(url).then((r) => { if (!r.ok) throw new Error(fehler); return r.json(); });
      geoLaden = Promise.all([json('../../assets/karte.json', 'Karte nicht geladen'), json('plz.json', 'Postleitzahlen nicht geladen'), json('nielsen.json', 'Nielsen-Gebiete nicht geladen')])
        .then(([k, p, n]) => {
          // kleinste Gebiete zuerst (Berlin liegt innerhalb von Nielsen VI)
          const flaeche = (f) => (f.properties.rahmen[2] - f.properties.rahmen[0]) * (f.properties.rahmen[3] - f.properties.rahmen[1]);
          n.features.sort((a, b) => flaeche(a) - flaeche(b));
          geo = { karte: k, plz: p.plz, nielsen: n };
          return geo;
        }).finally(() => { geoLaden = null; });
    }
    return geoLaden;
  }
  /* Genaue Lage der Anschriften (crm_karte: Adressverzeichnis auf dem Server, OpenStreetMap) – höchstens einmal pro Minute
     neu; fehlt das Verzeichnis oder schlägt der Abruf fehl, bleibt es beim Mittelpunkt der Postleitzahl */
  async function ladeAdressen() {
    if (adr && Date.now() - adrZeit < 60000) return adr;
    try {
      const r = await api('crm_karte');
      if (r.status === 200 && r.data.ok) { adr = { punkte: r.data.punkte || {}, stand: r.data.stand }; adrZeit = Date.now(); }
    } catch (e) { /* ohne genaue Lage weiter */ }
    return adr || { punkte: {}, stand: null };
  }
  /* PLZ eines Kunden für die Karte: nur Deutschland (5-stellig; 4-stellig ohne Land = führende 0 fehlt) */
  function kartenPlz(k) {
    const land = String(k.land || '').trim().toLowerCase(), p = String(k.plz || '').replace(/\D/g, '');
    if (land && !['d', 'de', 'deu', 'deutschland', 'germany'].includes(land)) return '';
    if (p.length === 5) return p;
    if (p.length === 4 && !land) return '0' + p;
    return '';
  }
  /* ---------- Nielsen-Gebiete (Bundesländer zusammengefasst, nielsen.json) ---------- */
  const NIELSEN_ORDNUNG = ['I', 'II', 'IIIa', 'IIIb', 'IV', 'V', 'VI', 'VII'];
  const NIELSEN_FARBEN = { I: '#4a76a8', II: '#8b5c9e', IIIa: '#b97a26', IIIb: '#2f8a80', IV: '#64862a', V: '#b23b48', VI: '#527b98', VII: '#94643a' };
  function imRing(lon, lat, ring) {
    let drin = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if ((yi > lat) !== (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) drin = !drin;
    }
    return drin;
  }
  function inFlaeche(lon, lat, g) {
    return (g.type === 'Polygon' ? [g.coordinates] : g.coordinates).some((p) => imRing(lon, lat, p[0]) && !p.slice(1).some((loch) => imRing(lon, lat, loch)));
  }
  const gebietSpeicher = new Map();
  /* Nielsen-Gebiet eines Punkts; knapp außerhalb der vereinfachten Grenzen (Küste, Grenzorte) das nächstgelegene */
  function gebietVon(lon, lat) {
    const sk = lon.toFixed(4) + ',' + lat.toFixed(4);
    if (gebietSpeicher.has(sk)) return gebietSpeicher.get(sk);
    let g = '';
    for (const f of geo.nielsen.features) {
      const [x1, y1, x2, y2] = f.properties.rahmen;
      if (lon >= x1 && lon <= x2 && lat >= y1 && lat <= y2 && inFlaeche(lon, lat, f.geometry)) { g = f.properties.id; break; }
    }
    if (!g && lon > 5 && lon < 16 && lat > 47 && lat < 55.2) {
      let best = Infinity; const c = Math.cos(lat * Math.PI / 180);
      for (const f of geo.nielsen.features) {
        const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
        for (const p of polys) for (const [x, y] of p[0]) { const d = ((x - lon) * c) ** 2 + (y - lat) ** 2; if (d < best) { best = d; g = f.properties.id; } }
      }
      if (best > 0.25) g = '';   // weiter als ca. 50 km: nicht in Deutschland
    }
    gebietSpeicher.set(sk, g);
    return g;
  }
  const gebietName = (id) => { const f = geo.nielsen.features.find((x) => x.properties.id === id); return f ? `${f.properties.name} · ${f.properties.kurz}` : ''; };

  /* Lage eines Kunden: genaue Anschrift (Hausnummer bzw. Straße), sonst Mittelpunkt der PLZ, sonst null */
  function kundenLage(k, lagen) {
    const a = lagen[k.key];
    if (Array.isArray(a) && isFinite(a[0]) && isFinite(a[1])) {
      const lat = +a[0], lon = +a[1];
      return { id: 'a' + lat.toFixed(5) + ',' + lon.toFixed(5), lat, lon, genau: a[2] === 'h' ? 'haus' : 'strasse' };
    }
    const p = kartenPlz(k), c = p && geo.plz[p];
    return c ? { id: p, lat: c[0] / 1000, lon: c[1] / 1000, genau: 'plz' } : null;
  }
  /* Punkte der Karte: gleiche Lage = ein Punkt. id: „a<Breite>,<Länge>“ bzw. die PLZ; genau: 'haus' | 'strasse' | 'plz'.
     proGebiet zählt alle Kunden der Auswahl aktiv/inaktiv je Nielsen-Gebiet, auch wenn ein Gebiet gewählt ist */
  function kartenPunkte(lagen) {
    const m = new Map(); let ohne = 0;
    const zahl = { haus: 0, strasse: 0, plz: 0 }, proGebiet = {};
    for (const k of S.d.kunden) {
      if ((k.aktiv && !S.karte.ja) || (!k.aktiv && !S.karte.nein)) continue;
      const l = kundenLage(k, lagen);
      if (!l) { ohne++; continue; }
      const g = gebietVon(l.lon, l.lat);
      proGebiet[g] = (proGebiet[g] || 0) + 1;
      if (S.karte.gebiet && g !== S.karte.gebiet) continue;
      zahl[l.genau]++;
      if (!m.has(l.id)) {
        const titel = l.genau === 'plz' ? `${l.id} ${k.ort}` : anschrift(k);
        m.set(l.id, { plz: l.id, lat: l.lat, lon: l.lon, x: px(l.lon), y: py(l.lat), genau: l.genau, gebiet: g, titel, liste: [] });
      }
      m.get(l.id).liste.push(k);
    }
    return { punkte: [...m.values()].sort((a, b) => b.liste.length - a.liste.length), ohne, zahl, proGebiet };
  }
  /* Flächen für die Karte: alle Gebiete (Schalter) bzw. nur das gewählte, mit Farbe und Beschriftung „Nielsen I · 12 Kunden“ */
  const dunkelModus = () => { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; };
  /* Farbe heller mischen (dunkle Darstellung: Beschriftung und Linien gut lesbar) */
  const heller = (hex, f) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - f) + 255 * f).toString(16).padStart(2, '0')).join('');
  function gebietsFlaechen(proGebiet) {
    const g = S.karte.gebiet, dunkel = dunkelModus();
    return { type: 'FeatureCollection', features: geo.nielsen.features.filter((f) => S.karte.gebiete || f.properties.id === g).map((f) => {
      const n = proGebiet[f.properties.id] || 0;
      return { type: 'Feature', geometry: f.geometry, properties: { id: f.properties.id, farbe: dunkel ? heller(NIELSEN_FARBEN[f.properties.id] || '#5b7fa6', 0.35) : (NIELSEN_FARBEN[f.properties.id] || '#5b7fa6'), hervor: f.properties.id === g,
        beschriftung: f.properties.beschriftung, text: `${f.properties.name}\n${n} ${n === 1 ? 'Kunde' : 'Kunden'}` } };
    }) };
  }
  /* Gebiete als SVG-Pfade der eigenen Zeichnung (gleiche Projektion wie die Punkte) */
  function gebietsPfade(sammlung) {
    const ring = (r) => 'M' + r.map(([x, y]) => `${px(x).toFixed(1)} ${py(y).toFixed(1)}`).join('L') + 'Z';
    return sammlung.features.map((f) => {
      const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
      return `<path class="gebiet${f.properties.hervor ? ' hervor' : ''}" data-gebiet="${esc(f.properties.id)}" d="${polys.map((p) => p.map(ring).join('')).join('')}" style="--g:${f.properties.farbe}"/>`;
    }).join('');
  }
  function seitenVerhaeltnis(b) {
    const svg = $('#km-svg'); const r = svg && svg.clientWidth > 0 && svg.clientHeight > 0 ? svg.clientWidth / svg.clientHeight : 1.4;
    let [x, y, w, h] = b;
    if (w / h < r) { const nw = h * r; x -= (nw - w) / 2; w = nw; } else { const nh = w / r; y -= (nh - h) / 2; h = nh; }
    return [x, y, w, h];
  }
  async function karte() {
    const host = $('#tab-karte');
    if (!geo) host.innerHTML = '<div class="crm-titel"><h1>Karte</h1><p>Karte wird geladen …</p></div>';
    let lagen;
    try { [, lagen] = await Promise.all([ladeGeo(), ladeAdressen()]); } catch (e) { host.innerHTML = `<p class="crm-fehler">${esc(e.message)}</p>`; return; }
    if (S.tab !== 'karte') return;
    kmLagen = lagen.punkte;
    const { punkte, ohne, zahl, proGebiet } = kartenPunkte(lagen.punkte);
    kmProGebiet = proGebiet;
    const flaechen = gebietsFlaechen(proGebiet);
    const gesamt = Object.values(proGebiet).reduce((a, b) => a + b, 0);
    const gebietOptionen = [`<option value="">Alle Nielsen-Gebiete (${gesamt})</option>`].concat(geo.nielsen.features.slice().sort((a, b) => NIELSEN_ORDNUNG.indexOf(a.properties.id) - NIELSEN_ORDNUNG.indexOf(b.properties.id))
      .map((f) => `<option value="${esc(f.properties.id)}"${S.karte.gebiet === f.properties.id ? ' selected' : ''}>${esc(f.properties.name)} · ${esc(f.properties.kurz)} (${proGebiet[f.properties.id] || 0})</option>`)).join('');
    // Kartenausschnitt der Detailkarte beim Neuzeichnen (z. B. Filter aktiv/inaktiv) behalten
    const kamera = detail ? { center: detail.map.getCenter(), zoom: detail.map.getZoom() } : null;
    if (detail) { detail.entfernen(); detail = null; }
    kmPunkte = punkte;
    const n = punkte.reduce((s, p) => s + p.liste.length, 0);
    host.innerHTML = `
      <div class="crm-titel"><h1>Kunden auf der Karte</h1><p>${n} Kunden an ${punkte.length} ${zahl.haus + zahl.strasse ? 'Orten' : 'Postleitzahlen'}${ohne ? ` · ${ohne} ohne Kartenpunkt (Ausland oder PLZ fehlt)` : ''}</p></div>
      <div class="crm-leiste">
        <div class="crm-suche km-suche"><label><span class="sr-only">Kunde auf der Karte suchen</span>${icon('search')}<input type="search" id="km-suche" value="${esc(S.karte.suche)}" placeholder="Kunde suchen: Firma, Kundennummer, Ort …" autocomplete="off" aria-controls="km-treffer"></label>
          <div class="km-treffer" id="km-treffer" role="listbox" aria-label="Treffer" hidden></div></div>
        <select id="km-gebiet" aria-label="Nielsen-Gebiet">${gebietOptionen}</select>
        <label class="crm-check"><input type="checkbox" id="km-gebiete"${S.karte.gebiete ? ' checked' : ''}> Gebiete zeigen</label>
        <label class="crm-check"><input type="checkbox" id="km-ja"${S.karte.ja ? ' checked' : ''}> aktive Kunden</label><label class="crm-check"><input type="checkbox" id="km-nein"${S.karte.nein ? ' checked' : ''}> inaktive Kunden</label></div>
      <section class="crm-karte-flaeche crm-glas" aria-label="Karte der Kunden">
        <svg id="km-svg" role="img" aria-label="Karte: ${punkte.length} Orte mit Kunden"><g id="km-land">${geo.karte.laender.map((d) => `<path d="${d}"/>`).join('')}</g><g id="km-flaechen">${gebietsPfade(flaechen)}</g><g id="km-ref"></g><g id="km-flaechen-text"></g><g id="km-pts"></g></svg>
        <div class="crm-zoom" role="group" aria-label="Kartenausschnitt">
          <button type="button" class="crm-rund" data-km="in" aria-label="Vergrößern">${icon('plus')}</button>
          <button type="button" class="crm-rund" data-km="aus" aria-label="Verkleinern">${icon('minus')}</button>
          <button type="button" class="crm-rund" data-km="alle" aria-label="Alle Kunden zeigen">${icon('fit')}</button>
        </div>
        <div class="crm-pop" id="km-pop" hidden></div>
      </section>
      <p class="crm-klein" id="km-fuss" style="margin-top:10px">${kartenGenauigkeit(zahl, lagen.stand)} Karte: Natural Earth; Postleitzahlen: WZB plz_geocoord (Apache 2.0); Nielsen-Gebiete nach Bundesländern (Grenzen Natural Earth, vereinfacht).</p>`;
    $('#km-pts').innerHTML = punkte.map((p) => {
      const aus = p.liste.every((k) => !k.aktiv);
      return `<g class="pt${aus ? ' aus' : ''}" data-plz="${esc(p.plz)}" tabindex="0" role="button" aria-label="${esc(p.titel)}: ${p.liste.length} Kunden"><title>${esc(p.titel)} – ${esc(p.liste.slice(0, 4).map((k) => k.firma).join(', '))}${p.liste.length > 4 ? ' …' : ''}</title><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" data-n="${p.liste.length}"/>${p.liste.length > 1 ? `<text x="${p.x.toFixed(1)}" y="${p.y.toFixed(1)}">${p.liste.length > 99 ? '99+' : p.liste.length}</text>` : ''}</g>`;
    }).join('');
    $('#km-pts')._punkte = punkte;
    $('#km-flaechen')._flaechen = flaechen;
    if (S.karte.suche) suchTreffer(false);
    if (await detailkarteZeigen(punkte, kamera, flaechen)) { if (zielNachZeichnen) zielNachZeichnen(); return; }
    voll = seitenVerhaeltnis([px(5.2), py(55.4), px(15.8) - px(5.2), py(47) - py(55.4)]);
    vb = voll.slice();
    if (punkte.length) {
      const xs = punkte.map((p) => p.x), ys = punkte.map((p) => p.y);
      let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const minW = 500; if (x1 - x0 < minW) { const c = (x0 + x1) / 2; x0 = c - minW / 2; x1 = c + minW / 2; } if (y1 - y0 < minW * .6) { const c = (y0 + y1) / 2; y0 = c - minW * .3; y1 = c + minW * .3; }
      const pw = (x1 - x0) * .18, ph = (y1 - y0) * .18; vb = seitenVerhaeltnis([x0 - pw, y0 - ph, x1 - x0 + 2 * pw, y1 - y0 + 2 * ph]);
    }
    if (S.karte.gebiet) gebietZeigen(S.karte.gebiet); else kartenAusschnitt();
    if (zielNachZeichnen) zielNachZeichnen();
  }
  /* Detailkarte (Straßen, Gebäude) statt eigener Zeichnung, wenn die Kartendatei auf dem Server liegt und der Browser
     WebGL kann – sonst bleibt die Übersichtskarte. Punkte, Hinweisfeld und Knöpfe bleiben gleich. */
  async function detailkarteZeigen(punkte, kamera, flaechen) {
    if (!window.STAFLKarte || !(await window.STAFLKarte.verfuegbar())) return false;
    const svg = $('#km-svg');
    if (S.tab !== 'karte' || !svg) return false;
    const div = document.createElement('div');
    div.id = 'km-detail'; div.className = 'km-detail'; div.setAttribute('role', 'region'); div.setAttribute('aria-label', svg.getAttribute('aria-label'));
    svg.replaceWith(div);
    try {
      detail = await window.STAFLKarte.erstellen(div, {
        punkte: punkte.map((p) => ({ id: p.plz, lon: p.lon, lat: p.lat, n: p.liste.length, aus: p.liste.every((k) => !k.aktiv) })),
        farbe: 'gruen', beiKlick: (plz) => kartenPop(plz), beiLeerklick: () => kartenPopZu(),
      });
    } catch (e) { div.innerHTML = `<p class="crm-fehler">Karte nicht geladen: ${esc(e.message)}</p>`; return true; }
    if (!div.isConnected) { detail.entfernen(); detail = null; return true; }   // Ansicht inzwischen gewechselt
    detail.setzeGebiete(flaechen);
    if (kamera) detail.map.jumpTo(kamera); else if (S.karte.gebiet) gebietZeigen(S.karte.gebiet); else detail.passend();
    const fuss = $('#km-fuss');
    if (fuss) fuss.textContent = fuss.textContent.replace('Karte: Natural Earth;', 'Karte: © OpenStreetMap-Mitwirkende, Protomaps;');
    return true;
  }
  /* Hinweis unter der Karte: wie genau die Punkte liegen */
  function kartenGenauigkeit(zahl, stand) {
    if (!stand) return 'Punkte sind Mittelpunkte der Postleitzahl, keine Hausadressen.';
    const teile = [];
    if (zahl.haus) teile.push(`${zahl.haus} auf Hausnummer genau`);
    if (zahl.strasse) teile.push(`${zahl.strasse} an der Straße (Hausnummer nicht gefunden)`);
    if (zahl.plz) teile.push(`${zahl.plz} am Mittelpunkt der Postleitzahl`);
    return `Kunden: ${teile.join(', ') || 'keine'}. Anschriften: OpenStreetMap-Adressverzeichnis auf dem eigenen Server (Stand ${esc(de(stand.erzeugt))}).`;
  }
  function kartenPopZu() {
    const pop = $('#km-pop'); if (pop) pop.hidden = true;
    for (const p of $$('#km-pts .pt')) p.classList.remove('sel');
    if (detail) detail.markiere(null);
  }
  function kartenAusschnitt() {
    const svg = $('#km-svg'); if (!svg || !vb) return;
    const maxW = (voll ? voll[2] : 1100) * 2.2;
    if (vb[2] > maxW) { const f = maxW / vb[2]; vb = [vb[0] + vb[2] * (1 - f) / 2, vb[1] + vb[3] * (1 - f) / 2, vb[2] * f, vb[3] * f]; }
    if (vb[2] < 20) { const f = 20 / vb[2]; vb = [vb[0] - vb[2] * (f - 1) / 2, vb[1] - vb[3] * (f - 1) / 2, vb[2] * f, vb[3] * f]; }
    svg.setAttribute('viewBox', vb.map((v) => v.toFixed(2)).join(' '));
    const s = vb[2] / Math.max(1, svg.clientWidth);
    for (const c of $$('#km-pts circle')) { const n = +c.dataset.n; c.setAttribute('r', ((n > 1 ? 8 : 5.5) + Math.min(10, Math.sqrt(n) * 1.5)) * s); }
    for (const t of $$('#km-pts text')) t.setAttribute('font-size', 10 * s);
    const pts = $('#km-pts')._punkte || [];
    const fl = $('#km-flaechen') && $('#km-flaechen')._flaechen;
    const marken = (fl ? fl.features : []).map((f) => ({ x: px(f.properties.beschriftung[0]), y: py(f.properties.beschriftung[1]) + 7 * s }));
    const frei = (x, y) => !pts.some((p) => Math.abs(p.x - x) < 60 * s && Math.abs(p.y - y) < 14 * s) && !marken.some((m) => Math.abs(m.x - x) < 75 * s && Math.abs(m.y - y) < 22 * s);
    $('#km-ref').innerHTML = STAEDTE.filter(([, lat, lon]) => frei(px(lon) + 26 * s, py(lat))).map(([n, lat, lon]) => `<circle cx="${px(lon)}" cy="${py(lat)}" r="${2 * s}"/><text x="${px(lon) + 5 * s}" y="${py(lat) + 3.5 * s}" font-size="${11 * s}">${n}</text>`).join('');
    $('#km-flaechen-text').innerHTML = fl ? fl.features.map((f) => {
      const [lon, lat] = f.properties.beschriftung, [name, anzahl] = f.properties.text.split('\n'), x = px(lon).toFixed(1);
      return `<text x="${x}" y="${py(lat).toFixed(1)}" font-size="${12 * s}" stroke-width="${3 * s}" style="--g:${f.properties.farbe}"><tspan x="${x}">${esc(name)}</tspan><tspan x="${x}" dy="1.2em">${esc(anzahl)}</tspan></text>`;
    }).join('') : '';
  }
  /* Ausschnitt eines Nielsen-Gebiets (Detailkarte bzw. eigene Zeichnung) */
  function gebietZeigen(id) {
    const f = geo.nielsen.features.find((x) => x.properties.id === id); if (!f) return;
    const [x1, y1, x2, y2] = f.properties.rahmen;
    if (detail) { detail.rahmen([x1, y1, x2, y2]); return; }
    const w = px(x2) - px(x1), h = py(y1) - py(y2);
    vb = seitenVerhaeltnis([px(x1) - w * .06, py(y2) - h * .06, w * 1.12, h * 1.12]);
    kartenAusschnitt();
  }
  /* Schalter „Gebiete zeigen“: Flächen neu, ohne die Karte neu aufzubauen */
  function gebieteAktualisieren() {
    const fl = gebietsFlaechen(kmProGebiet), g = $('#km-flaechen');
    if (g) { g.innerHTML = gebietsPfade(fl); g._flaechen = fl; }
    if (detail) detail.setzeGebiete(fl); else kartenAusschnitt();
  }
  /* ---------- Kundensuche auf der Karte ---------- */
  function suchTreffer(zeigen = true) {
    const box = $('#km-treffer'); if (!box) return;
    const q = SU.woerter(S.karte.suche);
    if (S.karte.suche.trim().length < 2) { box.hidden = true; box.innerHTML = ''; return; }
    const liste = S.d.kunden.filter((k) => SU.passt(q, suchText(k))).slice(0, 8);
    box.innerHTML = liste.length ? liste.map((k) => `<button type="button" role="option" class="km-treffer-zeile" data-km-kunde="${esc(k.key)}"><b>${esc(k.firma)}</b><small>${[k.nr ? 'KN ' + k.nr : '', [k.plz, k.ort].filter(Boolean).join(' '), k.art === 'interessent' ? 'Interessent' : '', k.aktiv ? '' : 'inaktiv'].filter(Boolean).map(esc).join(' · ')}</small></button>`).join('')
      : '<p class="crm-leer">Kein Kunde gefunden.</p>';
    box.hidden = !zeigen;
  }
  /* Gefundenen Kunden zeigen: Filter so stellen, dass er sichtbar ist, hinzoomen, Infokarte öffnen */
  function zeigeKunde(key) {
    const k = S.d.kunden.find((x) => x.key === key); if (!k) return;
    const box = $('#km-treffer'); if (box) box.hidden = true;
    const l = kundenLage(k, kmLagen);
    if (!l) { toast(`${k.firma}: kein Kartenpunkt (Ausland oder PLZ fehlt).`, true); return; }
    let neu = false;
    if (!k.aktiv && !S.karte.nein) { S.karte.nein = true; neu = true; }
    if (k.aktiv && !S.karte.ja) { S.karte.ja = true; neu = true; }
    if (S.karte.gebiet && S.karte.gebiet !== gebietVon(l.lon, l.lat)) { S.karte.gebiet = ''; neu = true; }
    const hin = () => {
      zielNachZeichnen = null;
      if (detail) detail.map.easeTo({ center: [l.lon, l.lat], zoom: l.genau === 'haus' ? 16.5 : l.genau === 'strasse' ? 15 : 12, duration: 500 });
      else { const w = l.genau === 'plz' ? 60 : 30; vb = seitenVerhaeltnis([px(l.lon) - w / 2, py(l.lat) - w * .3, w, w * .6]); kartenAusschnitt(); }
      kartenPop(l.id, key);
    };
    if (neu) { zielNachZeichnen = hin; karte(); } else hin();
  }
  function kartenZoom(f, cx, cy) {
    const [x, y, w, h] = vb;
    if (cx === undefined) { cx = x + w / 2; cy = y + h / 2; }
    vb = [cx - (cx - x) * f, cy - (cy - y) * f, w * f, h * f];
    kartenAusschnitt();
  }
  function kartenPos(ev) { const svg = $('#km-svg'), r = svg.getBoundingClientRect(); return [vb[0] + (ev.clientX - r.left) / r.width * vb[2], vb[1] + (ev.clientY - r.top) / r.height * vb[3]]; }
  function kartenPop(plz, kundeKey = '') {
    const p = kmPunkte.find((x) => x.plz === plz); if (!p) return;
    for (const g of $$('#km-pts .pt')) g.classList.toggle('sel', g.dataset.plz === plz);
    if (detail) detail.markiere(plz);
    const pop = $('#km-pop');
    const genau = p.genau === 'strasse' ? '<small class="km-genau">an der Straße – Hausnummer nicht gefunden</small>' : p.genau === 'plz' && adr && adr.stand ? '<small class="km-genau">Mittelpunkt der Postleitzahl</small>' : '';
    const gebiet = p.gebiet ? `<small class="km-genau">${esc(gebietName(p.gebiet))}</small>` : '';
    pop.innerHTML = `<h3><span>${esc(p.titel)}${genau}${gebiet}</span><button type="button" class="crm-rund klein" data-km="zu" aria-label="Schließen">${icon('x')}</button></h3>
      <ul>${p.liste.map((k) => `<li${k.key === kundeKey ? ' class="treffer"' : ''}>${firmaKnopf(k)}<small>${k.nr ? 'KN ' + esc(k.nr) + ' · ' : ''}${esc(vName(k.vertreter) || 'ohne Vertreter')}${k.aktiv ? '' : ' · inaktiv'}</small></li>`).join('')}</ul>`;
    pop.hidden = false;
  }
  let ziehen = null;
  document.addEventListener('pointerdown', (e) => {
    const svg = e.target.closest('#km-svg'); if (!svg || e.button !== 0) return;
    if (e.target.closest('.pt')) return;
    ziehen = { x: e.clientX, y: e.clientY, vb: vb.slice(), bewegt: false, id: e.pointerId };
    svg.setPointerCapture(e.pointerId); svg.classList.add('ziehen');
  });
  document.addEventListener('pointermove', (e) => {
    if (!ziehen || e.pointerId !== ziehen.id) return;
    const svg = $('#km-svg'), r = svg.getBoundingClientRect();
    const dx = (e.clientX - ziehen.x) / r.width * ziehen.vb[2], dy = (e.clientY - ziehen.y) / r.height * ziehen.vb[3];
    if (Math.abs(e.clientX - ziehen.x) + Math.abs(e.clientY - ziehen.y) > 3) ziehen.bewegt = true;
    vb = [ziehen.vb[0] - dx, ziehen.vb[1] - dy, ziehen.vb[2], ziehen.vb[3]];
    $('#km-svg').setAttribute('viewBox', vb.map((v) => v.toFixed(2)).join(' '));
  });
  document.addEventListener('pointerup', (e) => { if (!ziehen || e.pointerId !== ziehen.id) return; const svg = $('#km-svg'); if (svg) svg.classList.remove('ziehen'); ziehen = null; kartenAusschnitt(); });
  document.addEventListener('wheel', (e) => { if (!e.target.closest('#km-svg')) return; e.preventDefault(); const [cx, cy] = kartenPos(e); kartenZoom(e.deltaY > 0 ? 1.2 : 1 / 1.2, cx, cy); }, { passive: false });

  /* ---------- Auswertung ---------- */
  function auswertung() {
    const K = S.d.kunden;
    const proV = S.d.vertreter.map((v) => {
      const l = K.filter((k) => k.vertreter === v.nr || k.vertreter2 === v.nr);
      return { name: v.name, kunden: l.length, aktiv: l.filter((k) => k.crm.status === 'Aktiv').length, akt: l.reduce((n, k) => n + k.aktivitaeten, 0) };
    });
    const ohne = K.filter((k) => !k.vertreter && !k.vertreter2);
    if (ohne.length) proV.push({ name: 'Ohne Vertreter', kunden: ohne.length, aktiv: ohne.filter((k) => k.crm.status === 'Aktiv').length, akt: ohne.reduce((n, k) => n + k.aktivitaeten, 0) });
    const seg = S.d.segmente.map((s) => [s, K.filter((k) => k.crm.segment === s).length]).filter((x) => x[1]);
    const segMax = Math.max(1, ...seg.map((x) => x[1]));
    const art = Object.entries(S.d.statistik.jeArt).filter((x) => x[1]);
    const artMax = Math.max(1, ...art.map((x) => x[1]));
    $('#tab-auswertung').innerHTML = `
      <div class="crm-titel"><h1>Auswertung</h1><p>Bestand und Aktivitäten je Vertreter und Kategorie.</p></div>
      <div class="crm-kpis">
        ${kpi('Aktivitäten gesamt', S.d.statistik.gesamt)}
        ${kpi('Letzte 30 Tage', S.d.statistik.tage30)}
        ${kpi('Interessenten', K.filter((k) => k.crm.status === 'Interessent').length)}
        ${kpi('Ohne Kategorie', K.filter((k) => k.crm.segment === 'Nicht zugeordnet').length, 'Kategorie im Kundenblatt prüfen')}
        ${kpi('Ohne Wann', K.filter((k) => k.aktiv && !k.crm.rhythmus1 && !k.crm.rhythmus2).length, 'aktive Kunden ohne Anruf-Rhythmus')}
      </div>
      <div class="crm-raster">
        <section class="crm-karte crm-glas"><h3>Bestand nach Vertreter</h3>
          <div class="crm-tabelle-rahmen" style="max-height:none"><table class="crm-tabelle"><thead><tr><th>Vertreter</th><th>Kunden</th><th>davon aktiv</th><th>Aktivitäten</th></tr></thead>
          <tbody>${proV.map((v) => `<tr><td>${esc(v.name)}</td><td>${v.kunden}</td><td>${v.aktiv}</td><td>${v.akt}</td></tr>`).join('') || '<tr><td colspan="4" class="crm-leer">Keine Vertreter in den Stammdaten.</td></tr>'}</tbody></table></div>
        </section>
        <section class="crm-karte crm-glas"><h3>Kategorien</h3>
          ${seg.map(([s, n]) => `<div class="crm-balken"><span>${esc(s)}</span><div class="spur"><i style="width:${Math.max(3, n / segMax * 100)}%"></i></div><b>${n}</b></div>`).join('')}
          <p class="crm-klein">Kunden aus den Stammdaten sind zunächst „Nicht zugeordnet“.</p>
        </section>
        <section class="crm-karte crm-glas"><h3>Aktivitäten nach Art</h3>
          ${art.length ? art.map(([a, n]) => `<div class="crm-balken"><span>${esc(a)}</span><div class="spur"><i style="width:${Math.max(3, n / artMax * 100)}%"></i></div><b>${n}</b></div>`).join('') : '<p class="crm-leer">Noch keine Aktivitäten protokolliert.</p>'}
        </section>
      </div>`;
  }

  /* ---------- Kundenblatt ---------- */
  let offenKey = '';
  let basis = {};   // Ansprechpartner, wie sie im offenen Kundenblatt stehen (für die Konfliktprüfung beim Speichern)
  const relTag = (iso) => { if (!iso) return ''; const t = tageBis(iso); return ({ 0: 'heute', 1: 'morgen', [-1]: 'gestern' })[t] ?? (t > 0 ? `in ${t} Tagen` : `vor ${-t} Tagen`); };
  const schalterText = (an) => (an ? 'Ja, anrufen' : 'Nein');
  function feld(label, name, k, typ = 'text', attr = '') {   // Datum mit Abstand zu heute darunter („in 6 Tagen“); attr: feste Zusatzattribute
    return `<label>${esc(label)}<input type="${typ}" data-blatt="${name}" value="${esc(k.crm[name] ?? '')}"${attr}${darf() ? '' : ' disabled'}>${typ === 'date' ? `<small class="crm-relativ" aria-hidden="true">${relTag(k.crm[name])}</small>` : ''}</label>`;
  }
  function auswahl(label, name, k, liste, leer = null) {
    return `<label>${esc(label)}<select data-blatt="${name}"${darf() ? '' : ' disabled'}>${opts(liste, k.crm[name], leer)}</select></label>`;
  }
  const schalter = (k) => `<label class="crm-schalter">In der Wiedervorlage<span><input type="checkbox" role="switch" data-blatt="anrufAktiv"${k.crm.anrufAktiv ? ' checked' : ''}${darf() ? '' : ' disabled'}><b aria-hidden="true">${schalterText(k.crm.anrufAktiv)}</b></span></label>`;
  const gruppe = (titel, spalten, ...felder) => `<div class="crm-vgruppe"><h4>${titel}</h4><div class="${['crm-felder', spalten].filter(Boolean).join(' ')}">${felder.join('')}</div></div>`;
  /* Ansprechpartner im Kundenblatt als Karten: nur was hinterlegt ist, Nummern mit Art und anklickbar; Namen aus den Stammdaten
     als eigene Karte (übernehmbar). Bearbeitet wird im Fenster „Ansprechpartner“ (kontaktDialog), nicht in der Karte. */
  function kontaktKarten(k) {
    const b = darf(), l = kontaktListe(k);
    if (!l.length) return '<p class="crm-leer">Noch kein Ansprechpartner hinterlegt.</p>';
    return l.map((p) => {
      const haupt = !!p.haupt, name = p.name || 'Ohne Namen';
      const wege = [...nummern(p).map((x) => `<a class="weg" href="tel:${esc(telZiffern(x.nr))}">${icon(x.art === 'Mobil' ? 'mobil' : 'phone')}<span class="art">${x.art}</span><span>${esc(telAnzeige(x.nr))}</span></a>`),
        ...(p.email ? [`<a class="weg" href="mailto:${esc(p.email)}">${icon('mail')}<span class="art">E-Mail</span><span>${esc(p.email)}</span></a>`] : [])];
      const zusatz = p.stamm ? `<small>Name ${k.art === 'kunde' ? 'aus den Stammdaten der Verwaltung' : k.art === 'akquise' ? 'aus den Firmendaten' : 'aus der Adresse des Interessenten'}</small>` : `<small>${p.funktion ? esc(p.funktion) : 'Funktion nicht hinterlegt'}</small>`;
      const leer = p.stamm ? (b ? `<button type="button" class="crm-link" data-kontakt-uebernehmen="${esc(p.name)}">Nummer und E-Mail im CRM ergänzen</button>` : '')
        : `<p>Keine Nummer und keine E-Mail hinterlegt.</p>${b ? `<button type="button" class="crm-link" data-kontakt-bearbeiten="${p.i}">Kontakt ergänzen</button>` : ''}`;
      return `<article class="crm-kkarte${haupt ? ' haupt' : ''}">
        <div class="kopf"><span class="ini" aria-hidden="true">${esc(initialen(name))}</span>
          <div class="wer"><b>${esc(name)}</b>${haupt ? `<span class="crm-pille haupt">${icon('stern')}Hauptansprechpartner</span>` : ''}${p.stamm ? '<span class="crm-pille">Stammdaten</span>' : ''}${zusatz}</div>
          ${b && !p.stamm ? `<button type="button" class="crm-rund klein" data-kontakt-bearbeiten="${p.i}" aria-label="${esc(name)} bearbeiten">${icon('stift')}</button>` : ''}</div>
        ${wege.length ? `<div class="wege">${wege.join('')}</div>` : leer}
        ${p.notiz ? `<p class="crm-kk-notiz">${esc(p.notiz)}</p>` : ''}
        ${b && !p.stamm && !p.haupt ? `<button type="button" class="crm-link" data-kontakt-haupt="${p.i}">${icon('stern')}Zum Hauptansprechpartner machen</button>` : ''}
      </article>`;
    }).join('');
  }
  /* Kopf des Kunden-Pop-ups: eine Nummer als Knopf, mehrere als Menü „Anrufen“ (Zentrale, dann die Ansprechpartner) */
  /* Knöpfe „Anrufen“ und „E-Mail“ im Kopf des Kunden-Pop-ups: ein Ziel direkt als Link, mehrere als Menü mit Namen.
     l: [{ href, wer, art, text, knopf }] – knopf = Beschriftung, wenn es nur ein Ziel gibt */
  function kopfMenue(cls, ico, titel, l) {
    if (!l.length) return '';
    if (l.length === 1) return `<a class="btn ${cls}" href="${esc(l[0].href)}" title="${esc(l[0].wer + ': ' + l[0].text)}">${icon(ico)}<span>${esc(l[0].knopf || titel)}</span></a>`;
    return `<details class="crm-kopfmenue ${cls}" data-menue><summary class="btn">${icon(ico)}<span>${titel}</span></summary><div class="menue">
      ${l.map((x) => `<a href="${esc(x.href)}"><span><b>${esc(x.wer)}</b>${x.art ? `<small>${esc(x.art)}</small>` : ''}</span><span class="nr">${esc(x.text)}</span></a>`).join('')}</div></details>`;
  }
  const anrufenKnopf = (k) => kopfMenue('crm-anrufen', 'phone', 'Anrufen', anrufNummern(k).map((x) => ({ href: 'tel:' + telZiffern(x.nr), wer: x.wer, art: x.art, text: telAnzeige(x.nr), knopf: telAnzeige(x.nr) })));
  /* Adressen des Kunden: allgemeine Adresse der Stammdaten, dann jeder Ansprechpartner mit Adresse (Inhaber 02.12.2026); gleiche
     Adresse einmal, die erste gewinnt – Menü „E-Mail“ und Fenster „Angebot senden“ (der Server prüft dieselbe Liste, crm_empfaenger) */
  function mailAdressen(k) {
    const l = [...(k.email ? [{ mail: k.email, wer: 'Allgemein', art: '' }] : []),
      ...kontaktListe(k).filter((p) => p.email).map((p) => ({ mail: p.email, wer: p.name || 'Ansprechpartner', haupt: p.haupt, art: [p.funktion, p.haupt ? 'Hauptansprechpartner' : ''].filter(Boolean).join(' · ') }))]
      .map((x) => ({ ...x, mail: String(x.mail).trim() }));
    return l.filter((x, j) => l.findIndex((y) => y.mail.toLowerCase() === x.mail.toLowerCase()) === j);
  }
  /* „E-Mail“ öffnet das E-Mail-Programm (mailto:) */
  const mailKnopf = (k) => kopfMenue('crm-mail', 'mail', 'E-Mail', mailAdressen(k).map((x) => ({ href: 'mailto:' + x.mail, wer: x.wer, art: x.art, text: x.mail })));
  function stammdaten(k) {
    const dd = (t, v, weit = false) => `<div${weit ? ' class="weit"' : ''}><dt>${esc(t)}</dt><dd>${v || '<span class="crm-gedaempft">—</span>'}</dd></div>`;
    const adr = [k.strasse, [k.plz, k.ort].filter(Boolean).join(' '), k.land].filter(Boolean).map(esc).join('<br>');
    // Website als Link: ohne Schema mit https:// (der Server lässt nur http(s) bzw. Adressen ohne Schema zu)
    const netz = (w) => w ? `<a href="${esc(/^https?:\/\//i.test(w) ? w : 'https://' + w)}" target="_blank" rel="noopener noreferrer">${esc(w)}</a>` : '';
    const kontakt = `${dd('Anschrift', adr, true)}${dd('Zentrale', k.telefon ? telLink(k.telefon) : '')}`;
    const mail = dd('E-Mail', k.email ? `<a href="mailto:${esc(k.email)}">${esc(k.email)}</a>` : '', true);
    // Kontakt der Akquise: Firmendaten statt Stammdaten (noch ohne Kundennummer, Vertreter und Angebot)
    if (k.art === 'akquise') return `<dl class="crm-stamm">${kontakt}${dd('Bereich', esc(k.akquise.bereich))}${mail}${dd('Website', netz(k.website), true)}
      ${dd('Liste', esc(k.akquise.quelle), true)}${k.hinweis ? dd('Hinweis', esc(k.hinweis), true) : ''}</dl>`;
    // Website aus dem Kundenblatt (Feld „Website“ unter Vertrieb → Kontakt, Inhaber 04.12.2026); bei aus der Akquise übernommenen
    // Interessenten ohne eigenen Eintrag liefert der Server die Website der Akquise
    const web = k.crm.website ? dd('Website', netz(k.crm.website), true) : '';
    // aus der Akquise übernommener Interessent: Hinweis und Herkunft stehen weiter dabei
    const herkunft = k.herkunft ? `${k.hinweis ? dd('Hinweis', esc(k.hinweis), true) : ''}
      ${dd('Herkunft', esc(['Akquise', k.herkunft.quelle, k.herkunft.zugewiesen ? `zugewiesen von ${k.herkunft.zugewiesen.von || '–'} am ${de(k.herkunft.zugewiesen.am)}` : k.herkunft.uebernommen ? 'übernommen ' + de(k.herkunft.uebernommen) : ''].filter(Boolean).join(' · ')), true)}
      ${k.herkunft.hist.length && window.STAFL_CRM_AKQUISE ? dd('Vorher in der Akquise', window.STAFL_CRM_AKQUISE.vorgeschichte(k.herkunft.hist, CK), true) : ''}
      ${k.herkunft.standorte.length && window.STAFL_CRM_AKQUISE ? dd('Standorte', window.STAFL_CRM_AKQUISE.standorte(k.herkunft.standorte, CK), true) : ''}` : '';
    // Ansprechpartner der Stammdaten stehen als Karte unter „Ansprechpartner“
    return `<dl class="crm-stamm">
      ${dd('Kundennummer', esc(k.nr))}${dd('Kundengruppe', esc(k.gruppe))}${dd('Vertreter', esc(vName(k.vertreter)))}${dd('Vertreter 2', esc(vName(k.vertreter2)))}
      ${kontakt}${dd('Angebote', esc(k.angebote.join(', ')))}
      ${mail}${web}${herkunft}
    </dl>`;
  }
  /* Reiter „Kundenblatt“ (Entwurf des Inhabers 03.12.2026): links Vertrieb in Gruppen und die Ansprechpartner, rechts die
     Stammdaten (aktiv/inaktiv laut Verwaltung) bzw. die Adresse des Interessenten */
  function kundenblattHtml(k) {
    const b = darf(), rh = S.d.rhythmen, offen = '— nicht festgelegt —', kunde = k.art === 'kunde', akq = k.art === 'akquise';
    const kopf = akq ? `<h3>Firmendaten</h3>${b ? '<button type="button" class="btn" data-akq-bearbeiten>Bearbeiten</button>' : ''}` : kunde ? `<h3>Stammdaten</h3><span class="crm-pille ${k.stammAktiv ? 'ok' : 'warn'}" title="In der Verwaltung"><span class="sr-only">In der Verwaltung </span>${k.stammAktiv ? 'aktiv' : 'inaktiv'}</span>`
      : `<h3>Adresse des Interessenten</h3>${b ? '<button type="button" class="btn" data-interessent-bearbeiten>Adresse bearbeiten</button>' : ''}`;
    const fuss = kunde ? `<p class="crm-klein">Pflege in der Verwaltung${S.d.rechte.stammdaten ? ` · <a href="${esc(verwaltungKunden())}" target="_blank" rel="noopener">Kunden öffnen ${icon('extern')}</a>` : ''}</p>` : '';
    return `<div class="crm-ku-blatt">
      <div class="haupt">
        <section class="crm-ku-karte crm-vertrieb">
          <div class="crm-vertrieb-kopf"><h3>Vertrieb</h3><span class="crm-status" id="blatt-status">${b ? 'Wird beim Verlassen eines Feldes gespeichert.' : 'Nur ansehen – zum Bearbeiten fehlt das Recht „CRM bearbeiten“.'}</span></div>
          ${akq ? '' : gruppe('Einordnung', 'zwei', auswahl('Kategorie', 'segment', k, S.d.segmente), auswahl('Status', 'status', k, S.d.status))
            + gruppe('Anrufen', 'zwei', auswahl('Wann', 'rhythmus1', k, rh, offen), auswahl('Wann 2', 'rhythmus2', k, rh, offen), auswahl('Erledigt', 'anrufStatus', k, S.d.anruf), schalter(k))}
          ${gruppe('Termine', 'drei-gleich', feld('Wiedervorlage am', 'wiedervorlage', k, 'date'), feld('Letzter Kontakt', 'letzterKontakt', k, 'date'), akq ? '' : feld('Letzter Auftrag', 'letzterAuftrag', k, 'date'))}
          ${akq ? gruppe('Kontakt', '', feld('Kontaktpräferenz', 'praeferenz', k))
            : gruppe('Kontakt', 'zwei', feld('Kontaktpräferenz', 'praeferenz', k), feld('Website', 'website', k, 'text', ' inputmode="url" maxlength="160" autocomplete="off" placeholder="z. B. www.beispiel.de"'))}
        </section>
        <section class="crm-abschnitt">
          <div class="crm-abschnitt-kopf"><h3>Ansprechpartner</h3>${b ? `<button type="button" class="btn" data-kontakt-neu>${icon('plus')}Ansprechpartner</button>` : ''}</div>
          <div class="crm-kkarten" id="kontakte">${kontaktKarten(k)}</div>
        </section>
      </div>
      <aside class="crm-ku-stamm"><div class="crm-abschnitt-kopf">${kopf}</div>${stammdaten(k)}${fuss}</aside>
    </div>`;
  }
  /* Kunden-Pop-up mit den Reitern Übersicht (neue Notiz, Verlauf, nächster Schritt, zuletzt gekauft, Ansprechpartner – für jeden
     Kunden), Kennzahlen (Umsätze und Signale, cockpit.js – nur Kunden mit Kundennummer), Kundenblatt (Stammdaten,
     Ansprechpartner, Vertrieb) und Angebote. Der frühere Reiter „Verlauf“ steht in der Übersicht (Inhaber 02.12.2026). */
  const KU_REITER = [['uebersicht', 'Übersicht'], ['kennzahlen', 'Kennzahlen'], ['kundenblatt', 'Kundenblatt'], ['angebote', 'Angebote']];
  let kuTab = 'uebersicht';
  let verlauf = [];   // Verlauf des offenen Kunden (ladeVerlauf)
  const mitUmsatz = (k) => k.art === 'kunde' && !!k.nr && !!window.STAFL_CRM_COCKPIT;
  const mitAngeboten = () => !!S.d.rechte.einzel && !!window.STAFL_CRM_EINZEL;   // auch Interessenten und Kontakte der Akquise (nur per E-Mail)
  const reiterDa = (k, id) => (id !== 'kennzahlen' || mitUmsatz(k)) && (id !== 'angebote' || mitAngeboten());
  function kuReiter(k) {
    return KU_REITER.filter(([id]) => reiterDa(k, id))
      .map(([id, name]) => `<button type="button" role="tab" data-ku-tab="${id}" aria-selected="${id === kuTab}">${name}</button>`).join('');
  }
  function kuTabZeigen(tab) {
    const k = S.byKey.get(offenKey);
    if (!k || !reiterDa(k, tab)) tab = 'uebersicht';   // ausgeblendeter Reiter (z. B. Rechte inzwischen geändert)
    kuTab = tab;
    for (const b of $$('#kunde-reiter [data-ku-tab]')) b.setAttribute('aria-selected', String(b.dataset.kuTab === tab));
    for (const p of $$('#kunde-inhalt [data-ku-panel]')) p.hidden = p.dataset.kuPanel !== tab;
    $('#kunde-inhalt').scrollTop = 0;
    if (tab === 'angebote') window.STAFL_CRM_EINZEL.zeichne($('#kunde-inhalt [data-ku-panel="angebote"]'), offenKey, CK);
  }
  async function oeffne(key, tab) {
    const k = S.byKey.get(key); if (!k) return;
    const entwurf = offenKey === key ? notizEntwurf() : null;   // derselbe Kunde neu gezeichnet (Erledigt, Verschieben …): Notiz behalten
    if (tab) kuTab = tab; else if (offenKey !== key) kuTab = 'uebersicht';
    offenKey = key;
    basis = { key, kontakte: k.crm.kontakte };
    const akq = k.art === 'akquise' ? k.akquise : null, bereich = akq ? akq.bereich : k.crm.segment;
    $('#kunde-kicker').textContent = [akq ? 'Akquise' : k.art === 'interessent' ? 'Interessent' : (k.nr ? 'Kunde ' + k.nr : 'Kunde'), bereich !== 'Nicht zugeordnet' ? bereich : '', akq ? '' : k.crm.status].filter((x, i, alle) => x && alle.indexOf(x) === i).join(' · ');
    $('#kunde-titel').textContent = k.firma || 'Kunde';
    $('#kunde-sub').textContent = [anschrift(k), akq ? (akq.vonName ? 'gezogen von ' + akq.vonName : '') : vName(k.vertreter) ? 'Vertreter ' + vName(k.vertreter) : 'ohne Vertreter',
      k.crm.geaendert ? `zuletzt geändert ${deZeit(k.crm.geaendert)} von ${k.crm.geaendertVon}` : ''].filter(Boolean).join(' · ');
    kopfAktionen(k);
    $('#kunde-reiter').innerHTML = kuReiter(k);
    $('#kunde-inhalt').innerHTML = `
      <div data-ku-panel="uebersicht" class="crm-ku-panel" role="tabpanel" hidden>${uebersichtHtml(k)}</div>
      ${mitUmsatz(k) ? '<div data-ku-panel="kennzahlen" class="crm-ku-panel" role="tabpanel" hidden></div>' : ''}
      <div data-ku-panel="kundenblatt" class="crm-ku-panel" role="tabpanel" hidden>${kundenblattHtml(k)}</div>
      <div data-ku-panel="angebote" class="crm-ku-panel" role="tabpanel" hidden></div>`;
    kuTabZeigen(kuTab);
    notizZurueck(entwurf);
    const dlg = $('#dlg-kunde');
    if (!dlg.open) dlg.showModal();
    ladeVerlauf(key);
    if (window.STAFL_CRM_SENDEN) window.STAFL_CRM_SENDEN.laden(key, CK);   // Karte „Angebote“: Einzelangebote des Kunden
    if (mitUmsatz(k)) window.STAFL_CRM_COCKPIT.umsatz(key, CK, { gekauft: $('#ku-gekauft'), kennzahlen: $('#kunde-inhalt [data-ku-panel="kennzahlen"]') });
  }
  function kopfAktionen(k) {
    $('#kunde-aktionen').innerHTML = anrufenKnopf(k) + mailKnopf(k)
      + (darf() ? `<button type="button" class="btn primary" data-ku-tab="uebersicht" data-ku-fokus="#akt-notiz">${icon('plus')}<span>Notiz</span></button>` : '');
  }

  /* ---------- Übersicht im Kunden-Pop-up (Inhaber 02.12.2026: Gesprächsnotizen zuerst, Statistik im Reiter „Kennzahlen“) ----------
     links „Neue Notiz“ (immer offen, Art per Knopf, Wiedervorlage klappt beim Schreiben auf) und der Verlauf (neueste zuerst),
     rechts nächster Schritt, „Zuletzt gekauft“ (cockpit.js, nur Kunden mit Kundennummer) und Ansprechpartner */
  const ARTEN_VORN = ['Telefonat', 'Besuch', 'E-Mail', 'Notiz'];   // die häufigsten zuerst, die übrigen dahinter
  const ART_ICON = { Telefonat: 'phone', 'E-Mail': 'mail', Besuch: 'pin', 'Muster/Probe': 'box', Angebot: 'notiz', Bestellung: 'korb', Notiz: 'notiz' };
  const VERLAUF_ANFANG = 5;   // so viele Einträge zeigt der Verlauf, der Rest auf Klick
  const NOTIZ_FELDER = ['akt-art', 'akt-notiz', 'akt-naechster', 'akt-faellig'];
  const notizEntwurf = () => ($('#akt-form') ? NOTIZ_FELDER.map((id) => $('#' + id).value) : null);
  function notizZurueck(w) {
    if (!w || !$('#akt-form') || !w.slice(1).some((x) => x.trim())) return;
    NOTIZ_FELDER.forEach((id, i) => { $('#' + id).value = w[i]; });
    for (const b of $$('[data-akt-art]')) b.setAttribute('aria-pressed', String(b.dataset.aktArt === w[0]));
    $('#akt-form').classList.add('offen');
  }
  const plusTage = (iso, n) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
  function uebersichtHtml(k) {
    return `${k.art === 'akquise' && window.STAFL_CRM_AKQUISE ? window.STAFL_CRM_AKQUISE.leiste(k, CK) : ''}<div class="crm-ku-uebersicht">
      <div class="haupt">${darf() ? notizForm(k) : ''}
        <section class="crm-ku-verlauf"><div class="crm-ku-teilkopf"><h3>Verlauf</h3><span class="crm-klein" id="verlauf-zahl"></span></div>
          <div id="ku-bedarf">${bedarfHtml(k)}</div>
          <ul class="crm-verlauf" id="verlauf"><li class="crm-leer">Verlauf wird geladen …</li></ul>
          <button type="button" class="btn crm-ku-mehr" id="verlauf-mehr" hidden></button>
        </section></div>
      <div class="seite">${ansprechpartner(k)}${naechsterSchritt(k)}${window.STAFL_CRM_INTERESSEN ? window.STAFL_CRM_INTERESSEN.karte(k, CK) : ''}${window.STAFL_CRM_SENDEN ? window.STAFL_CRM_SENDEN.karte(k, CK) : ''}${mitUmsatz(k) ? '<section class="crm-ku-karte crm-ku-gekauft" id="ku-gekauft"></section>' : ''}</div>
    </div>`;
  }
  /* Wiedervorlage schnell: morgen, nächster Freitag (heute Freitag: in einer Woche), in 1 oder 2 Wochen – Datum steht am Knopf */
  function schnellWv() {
    const h = heute(), fr = (12 - new Date(h + 'T12:00:00').getDay()) % 7 || 7;
    return [[1, 'Morgen'], [fr, 'Freitag'], [7, '1 Woche'], [14, '2 Wochen']].map(([n, t]) => `<button type="button" data-wv="${plusTage(h, n)}">${t}</button>`).join('');
  }
  const ersetztText = (k) => (k.crm.naechsterSchritt ? `Ein neuer nächster Schritt ersetzt „${k.crm.naechsterSchritt}“.` : '');
  function notizForm(k) {
    const arten = [...ARTEN_VORN.filter((a) => S.d.arten.includes(a)), ...S.d.arten.filter((a) => !ARTEN_VORN.includes(a))];
    return `<form class="crm-ku-karte crm-notiz" id="akt-form" novalidate>
      <div class="crm-notiz-kopf"><h3>Neue Notiz</h3><div class="crm-notiz-arten" role="group" aria-label="Art">${arten.map((a, i) => `<button type="button" data-akt-art="${esc(a)}" aria-pressed="${i === 0}">${esc(a)}</button>`).join('')}</div></div>
      <input type="hidden" id="akt-art" value="${esc(arten[0])}">
      <textarea id="akt-notiz" maxlength="2000" rows="2" aria-label="Notiz" placeholder="Was wurde besprochen? Einfach lostippen …"></textarea>
      <div class="crm-notiz-mehr">
        <div class="crm-notiz-wv"><label>Nächster Schritt<input type="text" id="akt-naechster" maxlength="160" placeholder="z. B. Angebot nachfassen"></label><label>Wiedervorlage am<input type="date" id="akt-faellig"></label></div>
        <div class="crm-notiz-schnell" role="group" aria-label="Wiedervorlage schnell setzen">${schnellWv()}</div>
        <p class="crm-klein" id="akt-ersetzt"${ersetztText(k) ? '' : ' hidden'}>${esc(ersetztText(k))}</p>
        <div class="crm-notiz-fuss"><p class="crm-meldung" id="akt-meldung" role="status"></p><button type="submit" class="btn primary" id="akt-speichern">Speichern</button></div>
      </div></form>`;
  }
  /* „Bedarf & Absprachen“: alte Gesprächsnotiz (Feld notiz) oben im Verlauf, nur noch lesend – das Feld im Kundenblatt entfällt
     (Inhaber 03.12.2026) */
  const bedarfHtml = (k) => (k.crm.notiz ? `<div class="crm-ku-bedarf"><div class="kopf"><b>Bedarf &amp; Absprachen</b></div><p>${esc(k.crm.notiz)}</p></div>` : '');
  function naechsterSchritt(k) {
    const b = darf(), s = k.crm.naechsterSchritt;
    const t = k.crm.wiedervorlage ? tageBis(k.crm.wiedervorlage) : null;
    const rh = [k.crm.rhythmus1, k.crm.rhythmus2].filter(Boolean).join(' und ');
    return `<section class="crm-ku-karte" id="ku-schritt"><h3>Nächster Schritt</h3>${s || t !== null ? `<b class="crm-ku-schritt">${esc(s || 'Wiedervorlage')}</b>` : '<p class="crm-leer">Kein nächster Schritt geplant.</p>'}
      <small class="crm-klein">${k.crm.wiedervorlage ? `<span class="${t < 0 ? 'crm-ueber' : ''}">Wiedervorlage ${de(k.crm.wiedervorlage)}</span>` : ''}${k.crm.wiedervorlage && rh ? ' · ' : ''}${rh ? 'Rhythmus: ' + esc(rh) : ''}</small>
      ${b && (s || t !== null) ? `<div class="crm-knoepfe"><button type="button" class="btn" data-ku-erledigt>Erledigt</button><button type="button" class="btn" data-ku-verschieben>Verschieben</button></div>
        <div class="crm-ku-verschieben" hidden><label>Neue Wiedervorlage<input type="date" id="ku-wv" value="${esc(plusTage(k.crm.wiedervorlage && t > 0 ? k.crm.wiedervorlage : heute(), 7))}"></label><button type="button" class="btn primary" data-ku-wv-speichern>Übernehmen</button></div>` : ''}</section>`;
  }
  /* Ansprechpartner wie im Kundenblatt (Hauptansprechpartner zuerst, jede Nummer bei ihrem Besitzer), dann die Zentrale;
     Nummern als Link, keine runden Knöpfe (Inhaber 02.12.2026) */
  /* Karte „Ansprechpartner“ – in der rechten Spalte immer zuoberst (Inhaber 03.12.2026); je Person die Nummern und darunter die
     E-Mail, bei der Zentrale die allgemeine Adresse */
  function ansprechpartner(k) {
    const wege = (p) => nummern(p).map((x) => (x.art === 'Mobil' ? '<small>Mobil</small> ' : '') + telLink(x.nr)).join(' · ');
    const zeile = (name, zusatz, w, mail, notiz = '') => `<div class="ap"><b>${esc(name)}</b>${zusatz ? `<small>${esc(zusatz)}</small>` : ''}${w ? `<span>${w}</span>` : ''}${
      mail ? `<span><a href="mailto:${esc(mail)}">${esc(mail)}</a></span>` : ''}${notiz ? `<small class="crm-kk-notiz">${esc(notiz)}</small>` : ''}</div>`;
    const html = kontaktListe(k).slice(0, 3).map((p) => zeile(p.name || 'Ohne Namen', [p.funktion, p.haupt ? 'Hauptansprechpartner' : ''].filter(Boolean).join(' · '), wege(p), p.email, p.notiz)).join('')
      + (k.telefon || k.email ? zeile('Zentrale', '', k.telefon ? telLink(k.telefon) : '', k.email) : '');
    return `<section class="crm-ku-karte crm-ku-ap"><h3>Ansprechpartner</h3>${html || '<p class="crm-leer">Keine Ansprechpartner hinterlegt.</p>'}
      ${k.crm.praeferenz ? `<small class="crm-klein">${esc(k.crm.praeferenz)}</small>` : ''}<button type="button" class="crm-link" data-ku-tab="kundenblatt">Alle im Kundenblatt</button></section>`;
  }
  /* Übersicht nach Änderungen im Kundenblatt: Karten aus k.crm neu – die angefangene Notiz bleibt stehen */
  function uebersichtNeu(k) {
    if (!k || offenKey !== k.key || !$('#ku-schritt')) return;
    $('#ku-bedarf').innerHTML = bedarfHtml(k);
    $('#ku-schritt').outerHTML = naechsterSchritt(k);
    $('#kunde-inhalt .crm-ku-ap').outerHTML = ansprechpartner(k);
    const e = $('#akt-ersetzt'); if (e) { e.textContent = ersetztText(k); e.hidden = !e.textContent; }
  }
  /* Nach dem Speichern von Ansprechpartnern: Karten, Menüs „Anrufen“ und „E-Mail“, Übersicht und die Liste dahinter neu zeigen */
  function kontakteNeuZeichnen(k) {
    if (offenKey === k.key && $('#kontakte')) { $('#kontakte').innerHTML = kontaktKarten(k); kopfAktionen(k); uebersichtNeu(k); }
    amOrt(() => { if (S.tab === 'kunden') kunden(); else if (S.tab === 'wiedervorlagen') wiedervorlagen(true); });
  }

  /* ---------- Fenster „Ansprechpartner“ (anlegen, ändern, entfernen, Hauptansprechpartner) ----------
     Gespeichert wird die ganze Liste mit dem Stand beim Öffnen („vorher“): hat jemand anderes inzwischen gespeichert, lehnt
     der Server mit 409 ab, die Karten zeigen seine Fassung und die Eingaben bleiben im Fenster. Der bearbeitete Eintrag wird
     an seinem Inhalt wiedergefunden, nicht an der Stelle – ist er inzwischen geändert oder entfernt, wird nichts überschrieben.
     Telefon 1 und 2 (Felder telefon/telefon2, GR-006) je mit eigenem Feld für die Vorwahl; eine geänderte Nummer wird als
     „Vorwahl Rufnummer“ gespeichert, eine unveränderte bleibt, wie sie war. Eine Nummer bleibt in ihrem Feld (bis 02.12.2026
     wanderte eine Mobilnummer nach „Mobil“). Notiz je Ansprechpartner (notiz). */
  const KT_FELDER = ['name', 'funktion', 'telefon', 'telefon2', 'email', 'notiz'];
  const KT_TEL = [['telefon', 'Telefon 1'], ['telefon2', 'Telefon 2']];
  const gleicherKontakt = (a, b) => KT_FELDER.every((f) => (a[f] || '') === (b[f] || ''));
  // ktTel: je Nummer Vorwahl und Rufnummer beim Öffnen und die gespeicherte Fassung; ktLaeuft: höchstens ein Speichern zur Zeit
  let ktOrig = null, ktTel = {}, ktLaeuft = false;
  function kontaktDialog(i = null, vorlage = {}) {
    const k = S.byKey.get(offenKey); if (!k) return;
    const p = i === null ? null : basis.kontakte[i];   // Stand der Karten (offenes Kundenblatt), nicht der zuletzt geladene
    if (i !== null && !p) return;
    ktOrig = p;
    const w = { ...(p || vorlage) };
    for (const f of KT_FELDER) $('#kt-' + f).value = w[f] || '';
    for (const [f] of KT_TEL) {
      const t = telTeile(w[f]), vw = t ? t[0] : '', nr = t ? vierer(t[1]) : (w[f] || '');
      $('#kt-' + f + '-vw').value = vw; $('#kt-' + f).value = nr; ktTel[f] = [vw, nr, w[f] || ''];
    }
    $('#kontakt-titel').textContent = p ? 'Ansprechpartner bearbeiten' : 'Neuer Ansprechpartner';
    $('#kontakt-kunde').textContent = k.firma;
    const hk = $('#kt-haupt');
    hk.checked = p ? i === 0 : !basis.kontakte.length;
    if (p) delete hk.dataset.vorschlag; else hk.dataset.vorschlag = '1';   // Vorschlag: nach einem Konflikt neu bestimmt, bis jemand ihn ändert
    $('#kt-entfernen').hidden = !p; $('#kt-entfernen').textContent = 'Entfernen'; delete $('#kt-entfernen').dataset.sicher;
    $('#kontakt-meldung').textContent = ''; $('#kontakt-meldung').className = 'crm-meldung';
    $('#dlg-kontakt').showModal();
    $('#kt-name').focus();
  }
  function ktMeldung(text) { const m = $('#kontakt-meldung'); m.className = 'crm-meldung fehler'; m.textContent = text; }
  /* Liste mit „vorher“ speichern, höchstens ein Aufruf zur Zeit */
  async function kontakteSpeichern(liste, vorher) {
    ktLaeuft = true; $('#kt-speichern').disabled = $('#kt-entfernen').disabled = true;
    try { return await speichereFelder(offenKey, { kontakte: liste }, { kontakte: vorher }); } finally { ktLaeuft = false; $('#kt-speichern').disabled = $('#kt-entfernen').disabled = false; }
  }
  /* Nach dem Speichern: Karten neu, Fokus auf „+ Ansprechpartner“ – der Knopf, der das Fenster geöffnet hat, ist mit den Karten weg */
  function kontakteGespeichert(k, text) { kontakteNeuZeichnen(k); $('[data-kontakt-neu]')?.focus(); toast(text); }
  async function speichereKontakt(entfernen = false) {
    if (ktLaeuft) return;
    const vorher = basis.kontakte, liste = vorher.map((x) => ({ ...x }));
    let i = ktOrig ? liste.findIndex((x) => gleicherKontakt(x, ktOrig)) : -1;
    if ((ktOrig || entfernen) && i < 0) { ktMeldung('Dieser Ansprechpartner wurde inzwischen geändert oder entfernt. Bitte das Fenster schließen und neu öffnen.'); return; }
    if (entfernen) liste.splice(i, 1);
    else {
      const neu = Object.fromEntries(KT_FELDER.map((f) => [f, $('#kt-' + f).value.trim()]));
      if (!neu.name) { ktMeldung('Bitte einen Namen eintragen.'); $('#kt-name').focus(); return; }
      for (const [f, name] of KT_TEL) {
        const vw = $('#kt-' + f + '-vw').value.replace(/\s+/g, ''), nr = $('#kt-' + f).value.trim(), [vw0, nr0, alt] = ktTel[f];
        if (vw === vw0 && nr === nr0) { neu[f] = alt; continue; }   // unverändert – auch eine ältere Nummer ohne Vorwahl bleibt speicherbar
        const [fehler, feld] = vw && !/^(0\d{1,6}|\+\d{2,8})$/.test(vw) ? ['Die Vorwahl bitte nur aus Ziffern, mit 0 oder + am Anfang (z. B. 040 oder 0172).', '-vw']
          : vw && !nr ? ['Bitte die Rufnummer zur Vorwahl eintragen.', '']
          : vw && /^[0+]/.test(nr) ? ['Die Vorwahl steht schon im eigenen Feld – bitte die Rufnummer ohne Vorwahl eintragen.', '']
          : nr && !vw && !/^[0+]/.test(nr) ? ['Bitte die Vorwahl eintragen.', '-vw'] : [''];
        if (fehler) { ktMeldung(`${name}: ${fehler}`); $('#kt-' + f + feld).focus(); return; }
        neu[f] = [vw, nr].filter(Boolean).join(' ');
      }
      if (i < 0) { liste.push(neu); i = liste.length - 1; } else liste[i] = neu;
      if ($('#kt-haupt').checked && i > 0) liste.unshift(...liste.splice(i, 1));
      else if (!$('#kt-haupt').checked && i === 0 && liste.length > 1) liste.splice(1, 0, liste.shift());
    }
    const k = await kontakteSpeichern(liste, vorher);
    if (!k) {
      if (basis.kontakte !== vorher) {
        if ($('#kt-haupt').dataset.vorschlag) $('#kt-haupt').checked = !basis.kontakte.length;
        ktMeldung('Nicht gespeichert – die Ansprechpartner wurden inzwischen geändert. Die Karten zeigen jetzt die neue Fassung; erneut „Speichern“ übernimmt Ihre Eingaben.');
      } else ktMeldung('Nicht gespeichert – bitte Eingaben prüfen.');
      return;
    }
    $('#dlg-kontakt').close();
    kontakteGespeichert(k, entfernen ? 'Ansprechpartner entfernt.' : 'Ansprechpartner gespeichert.');
  }
  async function hauptKontakt(i) {
    const liste = basis.kontakte.slice();
    if (ktLaeuft || !(i > 0 && i < liste.length)) return;
    liste.unshift(...liste.splice(i, 1));
    const k = await kontakteSpeichern(liste, basis.kontakte);
    if (k) kontakteGespeichert(k, 'Hauptansprechpartner geändert.');
  }
  async function ladeVerlauf(key) {
    const r = await api('crm_verlauf', null, '&key=' + encodeURIComponent(key));
    if (offenKey !== key || !$('#verlauf')) return;
    if (r.status !== 200) { $('#verlauf').innerHTML = `<li class="crm-leer">${esc(fehlerText(r, 'Verlauf nicht geladen'))}</li>`; return; }
    verlauf = r.data.aktivitaeten;
    verlaufZeigen(false);
  }
  /* Verlauf der Übersicht: die neuesten VERLAUF_ANFANG Einträge, „Ältere anzeigen“ zeigt alle */
  function verlaufZeigen(alle) {
    const l = verlauf, mehr = $('#verlauf-mehr');
    $('#verlauf-zahl').textContent = l.length ? `${l.length} ${l.length === 1 ? 'Eintrag' : 'Einträge'} · neueste zuerst` : '';
    $('#verlauf').innerHTML = l.length ? (alle ? l : l.slice(0, VERLAUF_ANFANG)).map(verlaufZeile).join('')
      : `<li class="crm-leer">Noch keine Notizen${darf() ? ' – die erste schreiben Sie oben unter „Neue Notiz“' : ''}.</li>`;
    mehr.hidden = alle || l.length <= VERLAUF_ANFANG;
    mehr.textContent = `Ältere anzeigen · ${l.length - VERLAUF_ANFANG} weitere`;
  }
  const verlaufZeile = (a) => `<li><span class="ico" aria-hidden="true">${icon(ART_ICON[a.art] || 'notiz')}</span><div class="text"><div class="kopf"><b>${esc(a.art)}</b><span class="wer">${esc(a.von)}</span><time>${esc(deZeit(a.at))}</time></div>${a.notiz ? `<p>${esc(a.notiz)}</p>` : ''}${a.naechster ? `<span class="crm-ku-wv">${icon('kalender')}${a.faellig ? `Wiedervorlage ${esc(de(a.faellig))}: ` : 'Nächster Schritt: '}${esc(a.naechster)}</span>` : ''}</div></li>`;
  function blattStatus(text, art = '') { const s = $('#blatt-status'); if (s) { s.textContent = text; s.className = 'crm-status ' + art; } }
  /* Datum mit unvollständigem Jahr: beim Tippen von 2027 meldet der Browser auch 0002, 0020 und 0202, „27“ bleibt 0027 */
  const jahrFehlt = (el) => el.type === 'date' && el.value !== '' && el.value < '2000';
  // Feld verlassen und das Jahr ist unvollständig: gespeichert wurde nichts, das Feld zeigt wieder den gespeicherten Tag
  document.addEventListener('focusout', (e) => {
    const el = e.target, k = S.byKey.get(offenKey);
    if (!k || !el.matches('[data-blatt]') || !jahrFehlt(el)) return;
    el.value = k.crm[el.dataset.blatt] ?? '';
    blattStatus('Nicht gespeichert – bitte das Jahr vierstellig eingeben.', 'fehler');
  });
  /* Änderung eines Feldes im Kundenblatt speichern */
  document.addEventListener('change', async (e) => {
    const el = e.target;
    if (el.id === 'kt-haupt') { delete el.dataset.vorschlag; return; }   // bewusst gewählt: bleibt auch nach einem Konflikt
    if (el.matches('[data-blatt]') && offenKey) {
      const name = el.dataset.blatt, schalt = el.type === 'checkbox', key = offenKey;   // Schalter: anrufAktiv
      if (jahrFehlt(el)) { blattStatus(''); return; }
      blattStatus('Wird gespeichert …');
      const k = await speichereFelder(key, { [name]: schalt ? el.checked : el.value });
      if (offenKey !== key) return;   // inzwischen anderer Kunde offen
      uebersichtNeu(S.byKey.get(key));
      const stamm = name === 'website' && k && $('#kunde-inhalt .crm-stamm');   // Website steht verlinkt in den Stammdaten rechts
      if (stamm) stamm.outerHTML = stammdaten(k);
      if (k) blattStatus('Gespeichert.', 'ok');
      else {
        blattStatus('Nicht gespeichert – bitte Eingabe prüfen.', 'fehler');
        const alt = S.byKey.get(key); if (!alt) return;
        if (schalt) el.checked = !!alt.crm[name]; else el.value = alt.crm[name] ?? '';
      }
      const zusatz = el.nextElementSibling;   // <small> unter dem Datum, <b> am Schalter
      if (zusatz) zusatz.textContent = schalt ? schalterText(el.checked) : relTag(el.value);
      return;
    }
    // Vertreter 2 in der Kundenliste (Kunden der Verwaltung: über deren Schnittstelle)
    if (el.matches('select[data-v2-key]')) {
      const key = el.dataset.v2Key;
      const r = await api('crm_vertreter2', { key, vertreter2: el.value });
      if (r.status !== 200) { toast(fehlerText(r, 'Speichern fehlgeschlagen'), true); const alt = S.byKey.get(key); if (alt) el.value = alt.vertreter2; return; }
      ersetze(r.data.kunde); toast('Vertreter 2 gespeichert.');
      return;
    }
    // Auswahl direkt in einer Tabelle (Kunden, Wiedervorlage)
    if (el.matches('select[data-feld][data-key]')) {
      const name = el.dataset.feld; let v = el.value;
      if (name === 'anrufAktiv') v = v === 'Ja';
      const k = await speichereFelder(el.dataset.key, { [name]: v });
      if (!k) { const alt = S.byKey.get(el.dataset.key); if (alt) el.value = name === 'anrufAktiv' ? (alt.crm.anrufAktiv ? 'Ja' : 'Nein') : alt.crm[name]; return; }
      if (el.className.startsWith('st-')) el.className = 'st-' + el.value;
      el.closest('tr') && name === 'anrufAktiv' && el.closest('tr').classList.toggle('aus', !k.crm.anrufAktiv);
      el.closest('tr') && name === 'status' && S.tab === 'kunden' && el.closest('tr').classList.toggle('aus', !k.aktiv);
      toast('Gespeichert.');
      const n = faellig().length; $('#crm-faellig').hidden = !n; $('#crm-faellig').textContent = n || '';
      return;
    }
    // Filter
    const f = { 'k-status': ['kunden', 'status'], 'k-segment': ['kunden', 'segment'], 'k-vertreter': ['kunden', 'vertreter'], 'k-vertreter2': ['kunden', 'vertreter2'],
      'k-angebot': ['kunden', 'angebot'], 'k-wv1': ['kunden', 'wv1'], 'k-wv2': ['kunden', 'wv2'], 'k-termin': ['kunden', 'termin'],
      'wv-termin': ['wv', 'termin'], 'wv-vertreter': ['wv', 'vertreter'] }[el.id];
    if (f) { S[f[0]][f[1]] = el.value; S[f[0]].n = SEITE; f[0] === 'kunden' ? kunden() : wiedervorlagen(true); return; }
    if (el.matches('[data-wann]')) { S.wv.wann = $$('[data-wann]:checked').map((x) => x.value); S.wv.n = SEITE; $('#wv-wann summary').textContent = S.wv.wann.length ? `Wann: ${S.wv.wann.length} gewählt` : 'Wann: alle'; wiedervorlagen(true); return; }
    if (el.id === 'km-ja' || el.id === 'km-nein') { S.karte[el.id === 'km-ja' ? 'ja' : 'nein'] = el.checked; karte(); }
    if (el.id === 'km-gebiet') { S.karte.gebiet = el.value; if (detail) { detail.entfernen(); detail = null; } karte(); }   // neuer Ausschnitt: das Gebiet
    if (el.id === 'km-gebiete') { S.karte.gebiete = el.checked; gebieteAktualisieren(); }
  });

  /* Neue Aktivität in den Daten der Seite (Cockpit „letzte Aktivitäten“, Statistik) */
  function neueAktivitaet(a) {
    S.d.letzte.unshift(a); S.d.letzte = S.d.letzte.slice(0, 30);
    // Cockpit „Heute schon Kontakt“: wie crm_start – reine Notizen zählen nicht
    if (a.art !== 'Notiz') { S.d.heuteKontakt = S.d.heuteKontakt || {}; S.d.heuteKontakt[a.key] = { art: a.art, at: a.at, von: a.von }; }
    S.d.statistik.gesamt++; S.d.statistik.tage30++; S.d.statistik.jeArt[a.art] = (S.d.statistik.jeArt[a.art] || 0) + 1;
  }

  /* „Neue Notiz“: nächster Schritt, Wiedervorlage und Speichern klappen auf, sobald jemand ins Feld geht */
  document.addEventListener('focusin', (e) => { const f = e.target.closest && e.target.closest('#akt-form'); if (f) f.classList.add('offen'); });
  /* Notiz (Aktivität) speichern */
  document.addEventListener('submit', async (e) => {
    if (e.target.id === 'akt-form') {
      e.preventDefault();
      const m = $('#akt-meldung'), key = offenKey;
      const b = { key, art: $('#akt-art').value, notiz: $('#akt-notiz').value, naechster: $('#akt-naechster').value, faellig: $('#akt-faellig').value };
      const knopf = $('#akt-speichern');
      knopf.disabled = true;
      const r = await api('crm_aktivitaet', b);
      knopf.disabled = false;
      const offen = offenKey === key;   // sonst inzwischen geschlossen oder anderer Kunde offen: nicht zurückspringen
      if (r.status !== 200 && !offen) { toast(`Notiz bei „${(S.byKey.get(key) || { firma: 'Kunde' }).firma}“ nicht gespeichert: ${fehlerText(r, 'Speichern fehlgeschlagen')}`, true); return; }
      if (r.status !== 200) { m.className = 'crm-meldung fehler'; m.textContent = fehlerText(r, 'Speichern fehlgeschlagen'); return; }
      ersetze(r.data.kunde);
      if (r.data.kunde && r.data.kunde.art !== 'akquise') neueAktivitaet(r.data.aktivitaet);   // Kontakte der Akquise zählen im Cockpit nicht mit
      toast('Notiz gespeichert.');
      if (!offen) { if (!offenKey) amOrt(zeichne); return; }
      e.target.reset(); kuWarnung.clear();   // gespeichert: nicht als Entwurf in die neu gezeichnete Übersicht übernehmen
      oeffne(key);
      return;
    }
    if (e.target.id === 'interessent-form') { e.preventDefault(); speichereInteressent(); }
    if (e.target.id === 'kontakt-form') { e.preventDefault(); speichereKontakt(); }
  });

  /* ---------- Interessent ---------- */
  /* Knopf „Interessent“ und Schnellaktion „#kunden/neu“ (Inhaber 04.12.2026): Fenster „Neuer Interessent“ von akquise.js –
     der Interessent steht danach in der Kundenliste beim gewählten Vertreter (Prüfung „gibt es schon“ wie in der Akquise).
     Ohne akquise.js das alte Fenster. */
  function neuerInteressent() {
    if (window.STAFL_CRM_AKQUISE) window.STAFL_CRM_AKQUISE.neu(CK);
    else interessentDialog();
  }
  const INT_FELDER =['firma', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'telefon', 'email', 'vertreter', 'vertreter2'];
  const intStand = (k) => Object.fromEntries(INT_FELDER.map((f) => [f, k[f]]));
  let intVorher = null;   // Angaben beim Öffnen: der Server erkennt daran, dass inzwischen jemand anderes gespeichert hat
  function interessentDialog(k = null) {
    const d = $('#dlg-interessent');
    d.dataset.id = k ? k.key : ''; intVorher = k && intStand(k);
    $('#interessent-titel').textContent = k ? 'Interessent bearbeiten' : 'Neuer Interessent';
    $('#int-vertreter').innerHTML = vOpts(k ? k.vertreter : '', '— kein Vertreter —');
    $('#int-vertreter2').innerHTML = vOpts(k ? k.vertreter2 : '', '— kein Vertreter —');
    for (const f of INT_FELDER) if (!f.startsWith('vertreter')) $('#int-' + f).value = k ? k[f] : '';
    $('#interessent-meldung').textContent = ''; $('#interessent-meldung').className = 'crm-meldung';
    d.showModal();
    $('#int-firma').focus();
  }
  async function speichereInteressent() {
    const d = $('#dlg-interessent'), b = { id: d.dataset.id || '', ...(intVorher ? { vorher: intVorher } : {}) };
    for (const f of INT_FELDER) b[f] = $('#int-' + f).value;
    const r = await api('crm_interessent_save', b);
    if (r.status === 409 && r.data.kunde) {   // fremde Änderungen ins Formular, eigene Eingaben bleiben stehen
      ersetze(r.data.kunde);
      const neu = intStand(r.data.kunde);
      for (const f of INT_FELDER) if (b[f] === intVorher[f]) $('#int-' + f).value = neu[f];
      intVorher = neu;
    }
    if (r.status !== 200) { const m = $('#interessent-meldung'); m.className = 'crm-meldung fehler'; m.textContent = fehlerText(r, 'Speichern fehlgeschlagen'); return; }
    ersetze(r.data.kunde);
    d.close();
    toast(b.id ? 'Interessent gespeichert.' : 'Interessent angelegt.');
    amOrt(zeichne);
    oeffne(r.data.kunde.key);
  }

  /* ---------- Klicks ---------- */
  document.addEventListener('click', async (e) => {
    const t = e.target;
    const o = t.closest('[data-oeffnen]'); if (o) { oeffne(o.dataset.oeffnen); return; }
    const kt = t.closest('[data-ku-tab]');
    if (kt) { kuTabZeigen(kt.dataset.kuTab); const f = kt.dataset.kuFokus && $(kt.dataset.kuFokus); if (f) f.focus(); return; }
    const ar = t.closest('[data-akt-art]');
    if (ar) { for (const x of $$('[data-akt-art]')) x.setAttribute('aria-pressed', String(x === ar)); $('#akt-art').value = ar.dataset.aktArt; $('#akt-notiz').focus(); return; }
    const wp = t.closest('[data-wv]');
    if (wp) { $('#akt-faellig').value = wp.dataset.wv; if (!$('#akt-naechster').value.trim()) $('#akt-naechster').focus(); return; }
    if (t.closest('#verlauf-mehr')) { verlaufZeigen(true); return; }
    if (t.closest('[data-ku-erledigt]')) {
      const key = offenKey, k = await speichereFelder(key, { naechsterSchritt: '', wiedervorlage: '' });
      if (k) { toast('Nächster Schritt erledigt.'); if (offenKey === key) oeffne(key); }
      return;
    }
    if (t.closest('[data-ku-verschieben]')) { const v = $('.crm-ku-verschieben'); if (v) { v.hidden = !v.hidden; if (!v.hidden) $('#ku-wv').focus(); } return; }
    if (t.closest('[data-ku-wv-speichern]')) {
      const d = $('#ku-wv').value; if (!d) return;
      const key = offenKey, k = await speichereFelder(key, { wiedervorlage: d });
      if (k) { toast('Wiedervorlage verschoben.'); if (offenKey === key) oeffne(key); }
      return;
    }
    const chip = t.closest('[data-k-chip]');
    if (chip) {
      const w = chip.dataset.kChip;
      Object.assign(S.kunden, { signal: w === 'signal', mein: w === 'mein', n: SEITE }, w === 'alle' ? { vertreter: '', vertreter2: '' } : {});
      kunden(); return;
    }
    const g = t.closest('[data-gehe]'); if (g) { if (g.dataset.termin) { S.wv.termin = g.dataset.termin; S.wv.n = SEITE; } zeigeTab(g.dataset.gehe); return; }
    if (t.closest('[data-neu-interessent]')) { neuerInteressent(); return; }
    if (t.closest('[data-interessent-bearbeiten]')) { interessentDialog(S.byKey.get(offenKey)); return; }
    const mehr = t.closest('[data-mehr]'); if (mehr) { if (mehr.dataset.mehr === 'kunden') { S.kunden.n += SEITE; kunden(); } else { S.wv.n += SEITE; wiedervorlagen(true); } return; }
    if (t.closest('[data-schliessen]')) { if (t.closest('#dlg-kunde') && !kuSchliessenOk()) return; t.closest('dialog').close(); return; }
    if (t.closest('[data-kontakt-neu]')) { kontaktDialog(); return; }
    const kb = t.closest('[data-kontakt-bearbeiten]'); if (kb) { kontaktDialog(Number(kb.dataset.kontaktBearbeiten)); return; }
    const ku = t.closest('[data-kontakt-uebernehmen]'); if (ku) { kontaktDialog(null, { name: ku.dataset.kontaktUebernehmen }); return; }
    const kh = t.closest('[data-kontakt-haupt]'); if (kh) { hauptKontakt(Number(kh.dataset.kontaktHaupt)); return; }
    const ke = t.closest('[data-kontakt-ergaenzen]'); if (ke) { await oeffne(ke.dataset.kontaktErgaenzen, 'kundenblatt'); kontaktDialog(); return; }
    if (t.closest('#kt-entfernen')) {
      const kn = $('#kt-entfernen');
      if (!kn.dataset.sicher) { kn.dataset.sicher = '1'; kn.textContent = 'Wirklich entfernen?'; return; }   // zweiter Klick entfernt – nicht der eines Doppelklicks
      if (e.detail < 2) speichereKontakt(true);
      return;
    }
    if (t.id === 'wv-wann-alle') { for (const c of $$('[data-wann]')) c.checked = false; S.wv.wann = []; $('#wv-wann summary').textContent = 'Wann: alle'; wiedervorlagen(true); return; }
    if (t.closest('#wv-neu-sortieren')) { wvReihenfolge(); wiedervorlagen(true); toast('Nach dem nächsten Anruf geordnet.'); return; }
    const treffer = t.closest('[data-km-kunde]');
    if (treffer) { zeigeKunde(treffer.dataset.kmKunde); return; }
    if (!t.closest('.km-suche')) { const box = $('#km-treffer'); if (box) box.hidden = true; }
    const km = t.closest('[data-km]');
    if (km) {
      const a = km.dataset.km;
      if (a === 'zu') { kartenPopZu(); return; }
      if (detail) { if (a === 'in') detail.zoom(1); else if (a === 'aus') detail.zoom(-1); else if (a === 'alle') detail.passend(); return; }
      if (a === 'in') kartenZoom(1 / 1.6); else if (a === 'aus') kartenZoom(1.6); else if (a === 'alle') { vb = voll.slice(); kartenAusschnitt(); }
      return;
    }
    const pt = t.closest('#km-pts .pt'); if (pt) { kartenPop(pt.dataset.plz); return; }
    if (t.closest('#crm-export')) { exportieren(); }
  });
  document.addEventListener('keydown', (e) => { const pt = e.target.closest && e.target.closest('#km-pts .pt'); if (pt && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); kartenPop(pt.dataset.plz); } });
  // Kartensuche: Enter zeigt den ersten Treffer, Pfeil runter/hoch wandert durch die Treffer, Escape schließt die Liste
  document.addEventListener('keydown', (e) => {
    const inSuche = e.target.id === 'km-suche', zeile = e.target.closest && e.target.closest('.km-treffer-zeile');
    if (!inSuche && !zeile) return;
    const zeilen = $$('#km-treffer .km-treffer-zeile');
    if (e.key === 'Escape') { $('#km-treffer').hidden = true; $('#km-suche').focus(); return; }
    if (inSuche && e.key === 'Enter') { e.preventDefault(); suchTreffer(true); const z = $('#km-treffer .km-treffer-zeile'); if (z) zeigeKunde(z.dataset.kmKunde); return; }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault(); if (!zeilen.length) return;
      const i = zeile ? zeilen.indexOf(zeile) : -1, j = e.key === 'ArrowDown' ? Math.min(zeilen.length - 1, i + 1) : i - 1;
      if (j < 0) $('#km-suche').focus(); else zeilen[j].focus();
    }
  });
  /* Kunden-Pop-up schließen: ein ungespeichertes Einzelangebot erst nach einem zweiten Versuch verwerfen */
  const kuWarnung = new Set();   // worauf schon hingewiesen wurde – ist auf alles hingewiesen, schließt der nächste Versuch trotzdem
  function kuSchliessenOk() {
    const n = $('#akt-notiz'), ez = window.STAFL_CRM_EINZEL, ezOffen = ez && ez.ungespeichert();
    if (n && n.value.trim() && !kuWarnung.has('notiz')) {   // angefangene Notiz: erst nach Hinweis verwerfen
      kuWarnung.add('notiz'); kuTabZeigen('uebersicht'); n.focus();
      toast('Die Notiz ist nicht gespeichert – erneut schließen verwirft sie.', true);
      return false;
    }
    if (ezOffen && !kuWarnung.has('angebot')) {
      kuWarnung.add('angebot'); kuTabZeigen('angebote');
      toast('Das Einzelangebot ist nicht gespeichert – erneut schließen verwirft die Änderungen.', true);
      return false;
    }
    if (ezOffen) ez.verwerfen();
    kuWarnung.clear();
    return true;
  }
  $('#dlg-kunde').addEventListener('cancel', (e) => { if (!kuSchliessenOk()) e.preventDefault(); });
  // Wer nach dem Hinweis weiterarbeitet, wird beim nächsten Schließen wieder gewarnt
  for (const art of ['input', 'click']) $('#dlg-kunde').addEventListener(art, (e) => { if (!e.target.closest('[data-schliessen]')) kuWarnung.clear(); });
  // Nach dem Schließen des Kundenblatts die aktuelle Ansicht mit den neuen Werten zeichnen
  /* Pop-up zu: die Liste dahinter neu zeichnen, ohne dass sie springt (amOrt). Der Browser hat den Fokus beim Schließen schon
     auf den Knopf gesetzt, der das Pop-up geöffnet hat – das Neuzeichnen ersetzt ihn, darum bekommt der neue Knopf an derselben
     Stelle den Fokus (Tastatur), ohne die Liste zu verschieben */
  $('#dlg-kunde').addEventListener('close', () => {
    const key = offenKey, panel = $('#tab-' + S.tab);
    offenKey = '';
    const knoepfe = () => (key ? $$(`[data-oeffnen="${CSS.escape(key)}"]`, panel) : []);
    const welcher = knoepfe().indexOf(document.activeElement);
    amOrt(zeichne);
    const b = welcher >= 0 && knoepfe()[welcher];
    if (b) b.focus({ preventScroll: true });
  });
  addEventListener('resize', () => { if (S.tab === 'karte' && vb) { vb = seitenVerhaeltnis(vb); kartenAusschnitt(); } });

  async function exportieren() {
    try {
      const res = await fetch(API + '?action=crm_export', { method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: '{}' });
      if (!res.ok) { let t = ''; try { t = (await res.json()).error; } catch { /* kein JSON */ } throw new Error(t || `Export fehlgeschlagen (${res.status}).`); }
      const name = ((res.headers.get('Content-Disposition') || '').match(/filename="([^"]+)"/) || [])[1] || 'CRM.csv';
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement('a'), { href: url, download: name });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      toast(`${name} wurde heruntergeladen.`);
    } catch (err) { toast(err.message || String(err), true); }
  }

  /* ---------- Start ---------- */
  async function laden() {
    const st = await api('status');
    if (st.status === 401 && !st.json) { zeigeAnmeldung('./'); return; }
    if (st.status === 403 && st.data.code === 'reauth_required' && typeof st.data.anmelden === 'string' && st.data.anmelden.startsWith('/oidc/')) {
      location.assign(st.data.anmelden + encodeURIComponent(location.href)); return;
    }
    if (st.status === 403 && st.data.error) { fehler(st.data.error); return; }
    if (st.status !== 200 || !st.data.loggedIn) { zeigeAnmeldung(); return; }
    csrf = st.data.csrf || '';
    if (window.STAFL_THEME) window.STAFL_THEME.konto(st.data.user, csrf, API);   // Hell/Dunkel am Konto (theme.js)
    const name = st.data.user ? (st.data.user.name || st.data.user.username || '') : '';
    $('#crm-user').hidden = false; $('#crm-user-name').textContent = name; $('#crm-initialen').textContent = initialen(name);
    const r = await api('crm_start');
    if (r.status === 404) { fehler('Das CRM ist für Sie noch nicht freigegeben.'); return; }
    if (r.status === 503) { fehler(r.data.error || 'Das CRM wird gerade gewartet.'); return; }
    if (r.status === 403) { fehler(r.data.error || 'Dafür fehlt Ihnen die Berechtigung.'); return; }
    if (r.status === 401) { zeigeAnmeldung(r.json ? '' : './'); return; }
    if (r.status !== 200 || !r.data.ok) { fehler(fehlerText(r, 'Das CRM konnte nicht geladen werden')); return; }
    setzeDaten(r.data);
    // Reiter „Akquise“ nur mit dem Recht crm.master (Inhaber 04.12.2026; Anzeige – der Server prüft jede Akquise-Aktion)
    $('#crm-tabs [data-tab="akquise"]').hidden = !r.data.rechte.master;
    S.kunden.mein = !!r.data.ich;   // Verkäufer: Kundenliste zuerst mit seinen Kunden (Vertreter oder Vertreter 2; Auswahl „Alle“ daneben)
    $('#crm-login').hidden = true; $('#crm-app').hidden = false;
    // alte Adressen: „#mhd“ (Kachel im Cockpit) und „#wiedervorlagen“ (Reiter vorerst ausgeblendet, Inhaber 04.12.2026)
    const [h, aktion] = location.hash.slice(1).split('/'), tab = h === 'mhd' || h === 'wiedervorlagen' ? 'cockpit' : h;
    zeigeTab($(`#crm-tabs button[data-tab="${CSS.escape(tab)}"]:not([hidden])`) ? tab : 'kunden');
    signaleLaden();
    if (window.STAFL_CRM_AKQUISE && r.data.rechte.master) window.STAFL_CRM_AKQUISE.start(CK);   // Zahl „heute dran“ am Reiter
    // Schnellaktion der Startseite („…/#kunden/neu“): Fenster „Neuer Interessent“ gleich öffnen – nur mit Recht zum
    // Bearbeiten (Anzeige; beim Speichern prüft der Server). zeigeTab hat die Adresse schon auf „#kunden“ gekürzt.
    if (aktion === 'neu' && darf()) neuerInteressent();
    // Zurück von der Bestätigung bei Keycloak („Angebot senden“): Kunden-Pop-up und Fenster mit denselben Angaben wieder öffnen
    if (window.STAFL_CRM_SENDEN) window.STAFL_CRM_SENDEN.fortsetzen(CK).catch(() => toast('Das Fenster „Angebot senden“ ließ sich nicht wieder öffnen.', true));
  }
  /* Seite über Nacht offen: „heute“ und „Heute dran“ kommen vom Server. Wer am neuen Tag zurückkommt, bekommt sie neu – nie über
     ein offenes Fenster hinweg, dort können Eingaben stehen */
  const tagBerlin = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Berlin' }).format(new Date());
  const geladenAm = tagBerlin();
  const neuerTag = () => { if (!document.hidden && tagBerlin() !== geladenAm && !$('dialog[open]')) location.reload(); };
  document.addEventListener('visibilitychange', neuerTag);
  window.addEventListener('focus', neuerTag);
  laden().catch(() => fehler('Keine Verbindung zum Server.'));
})();
