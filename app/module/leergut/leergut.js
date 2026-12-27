/* STAFL-Plattform · Leergut – Oberfläche der Leergutkonten: Anmeldung über den Status, alle Daten aus leergut_start,
   Reiter über location.hash („#konten/<partner>“), Hell/Dunkel am Konto (theme.js).
   Ansichten: Übersicht (Fristen, offene Abschreibungen, Leergut bei Kunden mit Abholliste, Salden), Konten (nach Name
   oder Wert; Saldo wie im Palettenkonto der Spedition:
   gesamt · davon bestätigt · davon offen, Bewegungen mit laufendem Saldo), Abstimmungen, Dachser-Abschreibungen (mit
   „Dachser-Liste einlesen“: Text oder .eml, der Server liest und gleicht ab; am Konto „Kontoauszug einlesen (Excel)“),
   Bilanz zum Stichtag mit CSV und Inventur, Einstellungen (Partner, Lademittel, WinAB-Kundenbericht, Datenpaket).
   WinAB-Bericht „Lademittelbewegungen Kunden“ (.XLS): liest der Browser mit StockCore (stock-core.js), abgleichen und buchen
   macht der Server; Kundenkonten aus WinAB stehen in Übersicht und Bilanz zusammengefasst in einer Zeile.
   Eingabemasken: Bewegung buchen, Auszug erfassen/bearbeiten, Abschreibung, Inventur, Partner, Lademittel, Storno.
   Vorzeichen überall: + der Partner schuldet uns, − wir schulden dem Partner (Abgang +, Zugang −).
   Rechte prüft der Server bei jeder Aktion (GR-103); ausgeblendete Knöpfe sind nur Anzeige. Kein Inline-Skript (CSP). */
'use strict';
(() => {
  const API = '../../api/';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const SU = window.STAFL_SUCHE;   // gemeinsame Suchregel (assets/suche.js): Umlaute auch ausgeschrieben, mehrere Wörter, Nummern
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const TABS = ['uebersicht', 'konten', 'abstimmungen', 'abschreibungen', 'bilanz', 'einstellungen'];
  const KURZ = { e2: 'E2', h1: 'H1', eu: 'EUR', haken: 'Haken', e1: 'E1', be2: 'Blaue E2', kuebel: 'Kübel' };
  const S = { csrf: '', d: null, pmap: new Map(), kmap: new Map(), konto: {}, tab: 'uebersicht', kontoId: '', kunde: '', alleBew: false, toast: 0, paket: null, bilanz: null, edit: {} };

  /* ---------- Aufruf der API: wirft nie, liefert { status, data, json } ---------- */
  async function api(action, body, query = '') {
    let res;
    try {
      res = await fetch(API + '?action=' + action + query, {
        method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': S.csrf } : {}, body: body ? JSON.stringify(body) : undefined,
      });
    } catch { return { status: 0, data: {}, json: false }; }
    let data = null;
    try { data = await res.json(); } catch { /* keine JSON-Antwort */ }
    return { status: res.status, data: data || {}, json: data !== null };
  }
  const fehlerText = (r, fallback) => (r.data && r.data.error) || (r.status === 0 ? 'Keine Verbindung zum Server.' : `${fallback} (${r.status}).`);
  function toast(text, fehlerhaft = false) {
    const t = $('#lg-toast');
    t.textContent = text; t.className = 'lg-toast zeigen' + (fehlerhaft ? ' fehler' : '');
    clearTimeout(S.toast); S.toast = setTimeout(() => { t.className = 'lg-toast'; }, fehlerhaft ? 4500 : 2400);
  }
  function fehler(text) { $('#lg-login').hidden = true; $('#lg-app').hidden = true; $('#lg-err').hidden = false; $('#lg-err').textContent = text; }
  function zeigeAnmeldung() { $$('dialog[open]').forEach((d) => d.close()); $('#lg-login').hidden = false; $('#lg-app').hidden = true; $('#lg-user').hidden = true; }
  const initialen = (name) => { const t = String(name || '').trim().split(/[\s.\-_]+/).filter(Boolean); return (t.length > 1 ? t[0][0] + t[1][0] : (t[0] || '?').slice(0, 2)).toLocaleUpperCase('de-DE'); };

  /* ---------- Formate ---------- */
  const obj = (m) => (m && typeof m === 'object' && !Array.isArray(m) ? m : {});   // PHP liefert leere Zuordnungen als []
  const zahl = (n) => window.STAFL_FORMAT.zahl(n, 0, 2);   // echtes Minus wie überall (format.js)
  const vz = (n) => (n > 0 ? '+' + zahl(n) : n < 0 ? '−' + zahl(-n) : '0');
  const vzKlasse = (n) => (n > 0 ? 'lg-plus' : n < 0 ? 'lg-minus' : 'lg-null');
  const vzHtml = (n) => `<span class="${vzKlasse(n)}">${vz(n)}</span>`;
  const datum = (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : '');
  const zeitpunkt = (t) => { const d = new Date(t); return isNaN(d) ? '' : window.STAFL_FORMAT.datumZeit(d); };   // 02.11.2026, 14:05 wie überall
  const euro = (n) => window.STAFL_FORMAT.euro(n);   // 1.234,50 € / −2.355,00 € wie überall
  const lm = (id) => (S.d.lademittel.find((l) => l.id === id) || { id, name: id, wert: null });
  const kurz = (id) => KURZ[id] || lm(id).kurz || lm(id).name;   // feste Kürzel, sonst Kurzbezeichnung aus WinAB
  const sortiertLm = (ids) => S.d.lademittel.map((l) => l.id).filter((id) => ids.has(id));
  /* Mengen „E2 +12 · H1 −3“ (nur Werte ≠ 0) */
  function mengen(m, { vorzeichen = true, leer = '—' } = {}) {
    const e = Object.entries(obj(m)).filter(([, n]) => n);
    if (!e.length) return `<span class="lg-null">${leer}</span>`;
    const ids = sortiertLm(new Set(e.map(([k]) => k)));
    return `<span class="lg-mengen">${ids.map((id) => { const n = obj(m)[id]; return `<span><small>${esc(kurz(id))}</small>${vorzeichen ? vzHtml(n) : zahl(n)}</span>`; }).join('')}</span>`;
  }
  /* Ganze Zahl aus einer Eingabe („1.200“, „−15“); '' → 0, ungültig → NaN. Punkte nur als Tausenderpunkte in Dreiergruppen wie im
     Server (lg_zahltext): „1.5“ und „2.50“ sind keine Stückzahlen. */
  function ganz(v) {
    let t = String(v ?? '').trim().replace(/\s/g, '').replace(/[−–]/g, '-');
    if (t === '') return 0;
    if (/^[+-]?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, '');
    return /^[+-]?\d{1,7}$/.test(t) ? parseInt(t, 10) : NaN;
  }
  const delta = (b) => { const d = {}; for (const [k, n] of Object.entries(obj(b.abgang))) d[k] = (d[k] || 0) + n; for (const [k, n] of Object.entries(obj(b.zugang))) d[k] = (d[k] || 0) - n; return d; };
  function saldoBis(bewegungen, stichtag) {
    const s = {};
    for (const b of bewegungen) { if (b.storno || (stichtag && b.datum > stichtag)) continue; for (const [k, n] of Object.entries(delta(b))) s[k] = (s[k] || 0) + n; }
    for (const k of Object.keys(s)) if (!s[k]) delete s[k];
    return s;
  }
  const minus = (a, b) => { const d = { ...obj(a) }; for (const [k, n] of Object.entries(obj(b))) d[k] = (d[k] || 0) - n; for (const k of Object.keys(d)) if (!d[k]) delete d[k]; return d; };
  const leerMap = (m) => !Object.values(obj(m)).some((n) => n);
  const statusChip = (st, liste) => `<span class="lg-chip s-${esc(st)}">${esc((liste || {})[st] || st)}</span>`;
  function fristChip(a) {
    if (a.status === 'widersprochen') return '<span class="lg-chip rot">Widersprochen</span>';
    if (a.status !== 'offen') return statusChip(a.status, S.d.abstStatus);
    if (!a.fristBis) return '<span class="lg-chip">ohne Frist</span>';
    const t = a.restTage;
    const text = t < 0 ? `${-t} ${-t === 1 ? 'Tag' : 'Tage'} drüber` : t === 0 ? 'heute' : t === 1 ? 'morgen' : `noch ${t} Tage`;
    return `<span class="lg-chip ${esc(a.ampel)}" title="Frist bis ${esc(datum(a.fristBis))}">${text}</span>`;
  }
  const partnerName = (id) => (S.pmap.get(id) || { name: '(unbekannt)' }).name;
  const mehrereFirmen = () => new Set(S.d.partner.map((p) => p.mandant)).size > 1;
  const partnerSub = (p) => [S.d.arten[p.art] || p.art, mehrereFirmen() ? S.d.mandanten[p.mandant] : ''].filter(Boolean).join(' · ');
  const nachName = (a, b) => String(a.name).localeCompare(String(b.name), 'de', { sensitivity: 'base' });
  const darf = (r) => !!(S.d && S.d.rechte && S.d.rechte[r]);
  const istWinab = (p) => !!(p && p.quelle === 'winab' && p.art === 'kunde');   // beim WinAB-Import angelegtes Kundenkonto (Lieferantenkonten einzeln)
  const tageBis = (iso) => (iso ? Math.max(0, Math.round((Date.parse(S.d.heute + 'T12:00:00Z') - Date.parse(iso + 'T12:00:00Z')) / 86400000)) : null);
  /* Leergut bei Kunden: Konten der Art Kunde mit Saldo, nach Wert. „Ohne Rückgabe seit“ nur, wenn der Kunde uns schuldet:
     letzte Rückgabe, ohne Rückgabe die erste Lieferung (gleiche Regel wie die Abholliste des Servers). */
  function kundenLeergut() {
    return S.d.partner.filter((p) => p.art === 'kunde' && !leerMap(obj(S.kmap.get(p.id)?.saldo))).map((p) => {
      const k = S.kmap.get(p.id), s = obj(k.saldo);
      const stueck = Object.values(s).reduce((a, n) => a + (n > 0 ? n : 0), 0);
      const seit = stueck > 0 && !k.rueckgabeUnbekannt ? (k.letzteRueckgabe || k.ersteAbgabe || '') : '';
      return { p, k, saldo: s, stueck, euro: euroVon(s), seit, tage: tageBis(seit) };
    }).sort((a, b) => (b.euro.betrag - a.euro.betrag) || (b.stueck - a.stueck) || nachName(a.p, b.p));
  }
  const rueckgabeChip = (z) => (z.tage === null ? '' : `<span class="lg-chip ${z.tage >= 60 ? 'rot' : z.tage >= 30 ? 'gelb' : 'gruen'}" title="${z.k.letzteRueckgabe ? 'seit der letzten Rückgabe' : 'noch nie zurückgegeben – seit der ersten Lieferung'}">${z.tage === 0 ? 'heute' : `seit ${zahl(z.tage)} ${z.tage === 1 ? 'Tag' : 'Tagen'}`}</span>`);

  /* Rückweg zum Dashboard auf der echten Adresse */
  if (/(^|\.)dashboard-stafl\.de$/.test(location.hostname)) $('#lg-zurueck').href = 'https://dashboard-stafl.de/';


  /* ---------- Reiter ---------- */
  function zeigeTab(tab, teil = '') {
    if (!TABS.includes(tab) || (tab === 'einstellungen' && !darf('verwalten'))) tab = 'uebersicht';
    S.tab = tab;
    $$('#lg-tabs [role="tab"]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
    $$('.lg-tab').forEach((x) => { x.hidden = x.dataset.tab !== tab; });
    if (tab === 'konten' && teil) zeigeKonto(teil);
    else if (tab === 'konten' && S.kontoId) history.replaceState(null, '', '#konten/' + S.kontoId);
    else history.replaceState(null, '', '#' + tab);
    if (tab === 'bilanz') ladeBilanz();
  }
  $('#lg-tabs').addEventListener('click', (ev) => { const b = ev.target.closest('[role="tab"]'); if (b) zeigeTab(b.dataset.tab); });
  window.addEventListener('hashchange', () => {   // Zurück-Knopf und Links mit #…
    if (!S.d) return;
    const [tab, teil] = location.hash.slice(1).split('/');
    if (tab !== S.tab || (teil && teil !== S.kontoId)) zeigeTab(tab || 'uebersicht', teil || '');
  });
  document.addEventListener('click', (ev) => {
    const g = ev.target.closest('[data-gehe]');
    if (g) { ev.preventDefault(); zeigeTab(g.dataset.gehe, g.dataset.teil || ''); window.scrollTo({ top: 0 }); }
  });

  /* ---------- Daten ---------- */
  function setzeDaten(d) {
    S.d = d;
    S.pmap = new Map(d.partner.map((p) => [p.id, p]));
    S.kmap = new Map(d.konten.map((k) => [k.id, k]));
    S.konto = {};
  }
  async function neuLaden() {
    const r = await api('leergut_start');
    if (r.status === 401) { zeigeAnmeldung(); return false; }
    if (r.status !== 200 || !r.data.ok) { toast(fehlerText(r, 'Aktualisieren fehlgeschlagen'), true); return false; }
    setzeDaten(r.data); renderAlles(); return true;
  }
  async function kontoLaden(id) {
    if (S.konto[id]) return S.konto[id];
    const stand = S.konto, r = await api('leergut_konto', null, '&partner=' + encodeURIComponent(id));
    if (r.status === 401) { zeigeAnmeldung(); return null; }
    if (S.konto !== stand) return kontoLaden(id);   // inzwischen neu geladen: die Antwort kann älter sein als der Stand der Seite
    if (r.status !== 200 || !r.data.ok) { toast(fehlerText(r, 'Konto konnte nicht geladen werden'), true); return null; }
    S.konto[id] = r.data;
    return r.data;
  }
  function renderAlles() {
    $('#lg-tabs [data-tab="einstellungen"]').hidden = !darf('verwalten');
    $('#lg-schnell').hidden = !darf('bearbeiten') || !S.d.partner.some((p) => p.aktiv);
    $('#lg-d-neu').hidden = !darf('bearbeiten');
    $('#lg-d-dachser').hidden = !darf('bearbeiten');
    $('#lg-i-neu').hidden = !darf('bearbeiten');
    renderUebersicht(); renderKontoliste(); renderAbstimmungen(); renderAbschreibungen(); renderInventur();
    if (darf('verwalten')) renderEinstellungen();
    if (S.kontoId && S.pmap.has(S.kontoId)) zeigeKonto(S.kontoId, false);
    if (S.tab === 'bilanz') ladeBilanz();
  }

  /* ---------- Übersicht ---------- */
  function renderUebersicht() {
    const d = S.d;
    $('#lg-u-leer').hidden = !d.leer;
    if (d.leer && darf('verwalten')) $('#lg-u-leer p').innerHTML = 'Partner einzeln anlegen oder alle auf einmal aus dem Datenpaket der bisherigen Excel-Liste übernehmen: <a href="#einstellungen" data-gehe="einstellungen">Einstellungen</a>.';
    const offen = d.abstimmungen.filter((a) => a.status === 'offen');
    const drueber = offen.filter((a) => a.ampel === 'rot').length;
    const wider = d.abstimmungen.filter((a) => a.status === 'widersprochen').length;
    const abOffen = d.abschreibungen.filter((x) => x.status === 'offen');
    const abSumme = {}; abOffen.forEach((x) => { for (const [k, n] of Object.entries(obj(x.menge))) abSumme[k] = (abSumme[k] || 0) + n; });
    const aktiv = d.partner.filter((p) => p.aktiv).length;
    const mitSaldo = d.konten.filter((k) => !leerMap(k.saldo)).length;
    $('#lg-u-kpis').innerHTML = `
      <div class="lg-kpi"><span>Leergutkonten</span><b>${zahl(aktiv)}</b><small>${zahl(mitSaldo)} mit offenem Saldo</small></div>
      <div class="lg-kpi${drueber ? ' warn' : ''}"><span>Offene Auszüge</span><b>${zahl(offen.length)}</b><small>${drueber ? `${zahl(drueber)} mit abgelaufener Frist` : 'keine Frist abgelaufen'}</small></div>
      <div class="lg-kpi"><span>Widersprochen</span><b>${zahl(wider)}</b><small>in Klärung mit dem Partner</small></div>
      <div class="lg-kpi"><span>Abschreibungen offen</span><b>${zahl(abOffen.length)}</b><small>${leerMap(abSumme) ? 'nichts zu prüfen' : Object.entries(abSumme).map(([k, n]) => `${esc(kurz(k))} ${zahl(n)}`).join(' · ')}</small></div>`;

    // Fristen: offene nach Restzeit, dann widersprochene
    const liste = d.abstimmungen.filter((a) => a.status === 'offen' || a.status === 'widersprochen')
      .sort((a, b) => (a.status === b.status ? 0 : a.status === 'offen' ? -1 : 1) || ((a.fristBis ? a.restTage : 9999) - (b.fristBis ? b.restTage : 9999)) || String(b.stichtag).localeCompare(a.stichtag));
    $('#lg-u-fristen').innerHTML = liste.length ? `<ul class="lg-fristen">${liste.slice(0, 12).map((a) => `<li><button type="button" class="lg-frist" data-abst="${esc(a.id)}">
        <span class="lg-tage">${fristChip(a)}</span>
        <span><b>${esc(partnerName(a.partner))}</b><span class="lg-sub">Auszug zum ${esc(datum(a.stichtag))}${a.fristBis ? ' · Frist ' + esc(datum(a.fristBis)) : ''}</span></span>
        <span>${leerMap(a.differenz) ? '<span class="lg-chip gruen">keine Differenz</span>' : mengen(a.differenz)}</span></button></li>`).join('')}</ul>
        ${liste.length > 12 ? `<p class="lg-fussnote"><a href="#abstimmungen" data-gehe="abstimmungen">${zahl(liste.length - 12)} weitere unter Abstimmungen</a></p>` : ''}`
      : '<p class="lg-leerzeile">Keine offenen Auszüge – alle Abstimmungen erledigt.</p>';

    // Offene Abschreibungen je Kunde
    const jeKunde = new Map();
    abOffen.forEach((x) => { const k = jeKunde.get(x.empfaenger) || { n: 0, m: {} }; k.n++; for (const [id, n] of Object.entries(obj(x.menge))) k.m[id] = (k.m[id] || 0) + n; jeKunde.set(x.empfaenger, k); });
    const kunden = [...jeKunde.entries()].sort((a, b) => b[1].n - a[1].n);
    $('#lg-u-abschr').innerHTML = kunden.length ? `<table class="lg-tabelle lg-karten"><thead><tr><th>Kunde</th><th class="lg-zahl">Fälle</th><th>Menge</th></tr></thead><tbody>
        ${kunden.slice(0, 8).map(([name, k]) => `<tr class="lg-klick" data-kunde="${esc(name)}"><td class="lg-name lg-voll">${esc(name)}</td><td class="lg-zahl" data-label="Fälle">${zahl(k.n)}</td><td data-label="Menge">${mengen(k.m, { vorzeichen: false })}</td></tr>`).join('')}</tbody></table>`
      : '<p class="lg-leerzeile">Keine offenen Abschreibungen.</p>';

    // Leergut bei Kunden: die zehn mit dem höchsten Wert
    const kl = kundenLeergut();
    $('#lg-u-kunden-panel').hidden = !kl.length;
    if (kl.length) {
      const offenK = kl.filter((z) => z.stueck > 0), wert = offenK.reduce((a, z) => a + z.euro.betrag, 0), lange = offenK.filter((z) => z.tage >= 60).length;
      $('#lg-u-kunden-sum').textContent = `${zahl(offenK.length)} ${offenK.length === 1 ? 'Kunde hat' : 'Kunden haben'} Leergut von uns im Wert von ${euro(Math.round(wert * 100) / 100)}`
        + (lange ? ` · ${zahl(lange)} seit mindestens 60 Tagen ohne Rückgabe.` : '.') + ' Nur bewertete Lademittel zählen zum Wert.'
        + (kl.some((z) => z.k.rueckgabeUnbekannt) ? ' Letzte Rückgabe „unbekannt“: den WinAB-Bericht unter Einstellungen noch einmal wählen.' : '');
      $('#lg-u-kunden').innerHTML = `<table class="lg-tabelle lg-karten"><thead><tr><th>Kunde</th><th>Saldo</th><th class="lg-zahl">Wert</th><th>Letzte Lieferung</th><th>Letzte Rückgabe</th></tr></thead><tbody>
        ${kl.slice(0, 10).map((z) => `<tr class="lg-klick" data-konto="${esc(z.p.id)}"><td class="lg-voll"><span class="lg-name">${esc(z.p.name)}</span>${z.p.kundenNr ? `<span class="lg-sub">WinAB-Kd. ${esc(z.p.kundenNr)}</span>` : ''}</td>
          <td data-label="Saldo">${mengen(z.saldo)}</td><td class="lg-zahl" data-label="Wert">${z.euro.betrag ? euro(z.euro.betrag) + (z.euro.vollstaendig ? '' : '*') : '—'}</td>
          <td data-label="Letzte Lieferung">${z.k.letzteAbgabe ? esc(datum(z.k.letzteAbgabe)) : '<span class="lg-null">—</span>'}</td>
          <td data-label="Letzte Rückgabe">${z.k.rueckgabeUnbekannt ? '<span class="lg-null" title="Den WinAB-Bericht unter Einstellungen noch einmal wählen – dann zählen auch Rückgaben aus reinem Tausch.">unbekannt</span>'
            : z.k.letzteRueckgabe ? esc(datum(z.k.letzteRueckgabe)) : '<span class="lg-null">noch nie</span>'} ${rueckgabeChip(z)}</td></tr>`).join('')}</tbody></table>
        ${kl.length > 10 ? `<p class="lg-fussnote">${zahl(kl.length - 10)} weitere unter „Alle Kunden“ und in der Abholliste.</p>` : ''}`;
    }

    // Salden je Konto (Kundenkonten aus WinAB zusammengefasst in einer Zeile)
    const konten = d.partner.filter((p) => !istWinab(p) && (p.aktiv || !leerMap(obj(S.kmap.get(p.id)?.saldo)))).sort(nachName);
    const wk = d.partner.filter(istWinab), wSaldo = {};
    let wMit = 0;
    wk.forEach((p) => { const s = obj(S.kmap.get(p.id)?.saldo); if (!leerMap(s)) wMit++; for (const [k, n] of Object.entries(s)) wSaldo[k] = (wSaldo[k] || 0) + n; });
    const ids = new Set(Object.keys(wSaldo).filter((k) => wSaldo[k]));
    konten.forEach((p) => Object.keys(obj(S.kmap.get(p.id)?.saldo)).forEach((k) => ids.add(k)));
    if (!ids.size) { ids.add('e2'); ids.add('h1'); }
    const lms = sortiertLm(ids);
    const summe = {};
    const zeilen = konten.map((p) => {
      const k = S.kmap.get(p.id) || {}; const s = obj(k.saldo); const la = k.letzteAbstimmung;
      lms.forEach((id) => { summe[id] = (summe[id] || 0) + (s[id] || 0); });
      return `<tr class="lg-klick" data-konto="${esc(p.id)}"><td class="lg-voll"><span class="lg-name">${esc(p.name)}</span><span class="lg-sub">${esc(partnerSub(p))}</span></td>
        ${lms.map((id) => `<td class="lg-zahl lg-mobil-weg">${s[id] ? vzHtml(s[id]) : '<span class="lg-null">·</span>'}</td>`).join('')}
        <td class="lg-nur-mobil" data-label="Saldo">${mengen(s, { leer: 'ausgeglichen' })}</td>
        <td data-label="Letzte Abstimmung">${la ? `${esc(datum(la.stichtag))} ${statusChip(la.status, d.abstStatus)}` : '<span class="lg-null">—</span>'}</td>
        <td data-label="Differenz laut Partner">${la ? (leerMap(la.differenz) ? '<span class="lg-null">keine</span>' : mengen(la.differenz)) : ''}</td></tr>`;
    });
    if (wk.length) {
      lms.forEach((id) => { summe[id] = (summe[id] || 0) + (wSaldo[id] || 0); });
      zeilen.push(`<tr class="lg-klick" data-kunden="1"><td class="lg-voll"><span class="lg-name">Kunden aus WinAB</span><span class="lg-sub">${zahl(wMit)} von ${zahl(wk.length)} Kundenkonten mit Saldo</span></td>
        ${lms.map((id) => `<td class="lg-zahl lg-mobil-weg">${wSaldo[id] ? vzHtml(wSaldo[id]) : '<span class="lg-null">·</span>'}</td>`).join('')}
        <td class="lg-nur-mobil" data-label="Saldo">${mengen(wSaldo, { leer: 'ausgeglichen' })}</td><td data-label="Letzte Abstimmung"><span class="lg-null">—</span></td><td></td></tr>`);
    }
    $('#lg-u-salden').innerHTML = konten.length || wk.length ? `<table class="lg-tabelle lg-karten"><thead><tr><th>Konto</th>${lms.map((id) => `<th class="lg-zahl">${esc(kurz(id))}</th>`).join('')}<th>Letzte Abstimmung</th><th>Differenz laut Partner</th></tr></thead>
      <tbody>${zeilen.join('')}</tbody><tfoot><tr><td class="lg-voll">Summe aller Konten</td>${lms.map((id) => `<td class="lg-zahl lg-mobil-weg">${vzHtml(summe[id] || 0)}</td>`).join('')}<td class="lg-nur-mobil lg-voll">${mengen(summe, { leer: 'ausgeglichen' })}</td><td></td><td></td></tr></tfoot></table>`
      : '<p class="lg-leerzeile">Noch keine Konten.</p>';
  }
  $('#lg-u-fristen').addEventListener('click', (ev) => { const b = ev.target.closest('[data-abst]'); if (b) oeffneAuszug({ id: b.dataset.abst }); });
  const zeigeKunden = () => { $('#lg-k-art').value = 'kunde'; $('#lg-k-sort').value = 'wert'; renderKontoliste(); zeigeTab('konten'); window.scrollTo({ top: 0 }); };
  $('#lg-u-kunden').addEventListener('click', (ev) => { const r = ev.target.closest('[data-konto]'); if (r) zeigeTab('konten', r.dataset.konto); });
  $('#lg-u-kunden-alle').addEventListener('click', () => zeigeKunden());
  $('#lg-u-kunden-csv').addEventListener('click', () => ladeCsv({ liste: 'kunden' }, `Leergut-Kunden_${S.d.heute}.csv`));
  $('#lg-u-salden').addEventListener('click', (ev) => { if (ev.target.closest('[data-kunden]')) { zeigeKunden(); return; } const r = ev.target.closest('[data-konto]'); if (r) zeigeTab('konten', r.dataset.konto); });
  $('#lg-u-abschr').addEventListener('click', (ev) => { const r = ev.target.closest('[data-kunde]'); if (r) { S.kunde = r.dataset.kunde; $('#lg-d-status').value = 'offen'; renderAbschreibungen(); zeigeTab('abschreibungen'); } });

  /* ---------- Konten ---------- */
  function fuelleFilter() {
    const art = $('#lg-k-art'), firma = $('#lg-k-firma');
    const a = art.value, f = firma.value;
    art.innerHTML = '<option value="">Alle Arten</option>' + Object.entries(S.d.arten).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('');
    firma.innerHTML = '<option value="">Alle Firmen</option>' + Object.entries(S.d.mandanten).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('');
    art.value = a; firma.value = f;
    firma.hidden = !mehrereFirmen();
  }
  function renderKontoliste() {
    fuelleFilter();
    const q = SU.woerter($('#lg-k-suche').value);
    const art = $('#lg-k-art').value, firma = $('#lg-k-firma').value, inaktiv = $('#lg-k-inaktiv').checked, nachWert = $('#lg-k-sort').value === 'wert';
    const wert = (p) => euroVon(obj(S.kmap.get(p.id)?.saldo)).betrag;
    const liste = S.d.partner.filter((p) => (inaktiv || p.aktiv) && (!art || p.art === art) && (!firma || p.mandant === firma)
      && SU.passt(q, SU.heu(p.name, p.kontoNr, p.kundenNr, p.lieferantNr, p.lieferantNrWeitere || [], p.lieferanten, p.ansprechpartner)))
      .sort((a, b) => (nachWert ? wert(b) - wert(a) : 0) || nachName(a, b));
    $('#lg-k-liste').innerHTML = liste.length ? liste.map((p) => {
      const k = S.kmap.get(p.id) || {};
      const punkt = k.ueberfaellig ? 'rot' : k.abstimmungenOffen ? 'gelb' : '';
      return `<li class="${p.aktiv ? '' : 'lg-inaktiv'}"><button type="button" data-konto="${esc(p.id)}" aria-current="${p.id === S.kontoId}">
        <span class="lg-name">${esc(p.name)}</span><span class="lg-punkt ${punkt}" title="${punkt === 'rot' ? 'Frist abgelaufen' : punkt ? 'Auszug offen' : ''}"></span>
        ${mengen(k.saldo, { leer: 'ausgeglichen' })}${nachWert && wert(p) ? `<span class="lg-listwert">${euro(wert(p))}</span>` : ''}</button></li>`;
    }).join('') : '<li class="lg-leerzeile">Kein Konto gefunden.</li>';
  }
  ['#lg-k-suche', '#lg-k-art', '#lg-k-firma', '#lg-k-inaktiv', '#lg-k-sort'].forEach((s) => $(s).addEventListener('input', renderKontoliste));
  $('#lg-k-liste').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-konto]');
    if (!b) return;
    zeigeKonto(b.dataset.konto);
    if (matchMedia('(max-width: 860px)').matches) $('#lg-k-detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  const kontoLms = (p, bewegungen) => {
    const ids = new Set(p.lademittel || []);
    Object.keys(obj(S.kmap.get(p.id)?.saldo)).forEach((k) => ids.add(k));
    (bewegungen || []).forEach((b) => Object.keys(delta(b)).forEach((k) => ids.add(k)));
    return sortiertLm(ids);
  };
  /* Lademittelbestand laut WinAB-Stammdaten (Zähler der Warenwirtschaft, Stück aller Lademittel, ganze WinAB-Geschichte) neben der
     Summe des Kontos – nur zum Vergleich: weicht ab, wenn das Konto auch Buchungen vor WinAB bzw. ein „WinAB-Belege ab“ hat oder in WinAB korrigiert wurde */
  const winabBestand = (pid, ko) => {
    const b = obj(S.d.winabBestand)[pid];
    if (!Array.isArray(b) || !b.length) return '';
    const summe = Object.values(obj(ko.saldo)).reduce((a, x) => a + (Number(x) || 0), 0);
    const werte = b.length === 1 ? vz(b[0][1]) : b.map(([nr, z]) => `${esc(nr)}: ${vz(z)}`).join(' · ');
    return `<span class="lg-winab-bestand" title="Zähler der Warenwirtschaft (Stammdaten): Stück aller Lademittel über die ganze WinAB-Geschichte – nur zum Vergleich">WinAB-Lademittelbestand ${werte} · Konto zusammen ${vz(summe)}</span>`;
  };
  async function zeigeKonto(id, hash = true) {
    if (!S.pmap.has(id)) return;
    if (S.kontoId !== id) S.alleBew = false;
    S.kontoId = id;
    if (hash && S.tab === 'konten') history.replaceState(null, '', '#konten/' + id);
    $$('#lg-k-liste [data-konto]').forEach((b) => b.setAttribute('aria-current', String(b.dataset.konto === id)));
    const box = $('#lg-k-detail');
    if (!S.konto[id] && box.dataset.konto !== id) box.innerHTML = '<p class="lg-leer-text lg-glas">Konto wird geladen …</p>';   // beim Aktualisieren alten Stand stehen lassen
    const k = await kontoLaden(id);
    if (!k || S.kontoId !== id) return;
    const p = k.partner, ko = S.kmap.get(id) || {}, lms = kontoLms(p, k.bewegungen);
    const best = ko.bestaetigt, la = ko.letzteAbstimmung;
    const meta = [`<span class="lg-chip">${esc(S.d.arten[p.art] || p.art)}</span>`, `<span class="lg-chip firma">${esc(S.d.mandanten[p.mandant] || p.mandant)}</span>`,
      p.aktiv ? '' : '<span class="lg-chip">inaktiv</span>', p.kontoNr ? `<span>Konto-Nr. ${esc(p.kontoNr)}</span>` : '', p.kundenNr ? `<span>WinAB-Kd. ${esc(p.kundenNr)}</span>` : '',
      p.lieferantNr || (p.lieferantNrWeitere || []).length ? `<span>WinAB-Lief. ${esc([p.lieferantNr, ...(p.lieferantNrWeitere || [])].filter(Boolean).join(', '))}${p.winabAb ? ` ab ${esc(datum(p.winabAb))}` : ''}${p.wareneingangTausch ? ' · Tausch zählt' : ''}</span>` : '',
      obj(S.d.versand)[p.id] ? `<span>Versandart ${esc(obj(S.d.versand)[p.id])}</span>` : '',
      winabBestand(p.id, ko),
      p.fristTage ? `<span>Widerspruch binnen ${zahl(p.fristTage)} Tagen</span>` : '<span>ohne Widerspruchsfrist</span>',
      p.ansprechpartner ? `<span>${esc(p.ansprechpartner)}</span>` : '',
      p.email ? `<a href="mailto:${esc(p.email.replace(/\s/g, ''))}">${esc(p.email)}</a>` : ''].filter(Boolean).join('');
    const knoepfe = [
      darf('bearbeiten') && p.aktiv ? `<button class="btn primary sm" type="button" data-k-aktion="bewegung"><svg class="i" aria-hidden="true"><use href="#i-plus"/></svg>Bewegung</button>` : '',
      darf('bearbeiten') ? `<button class="btn sm" type="button" data-k-aktion="auszug"><svg class="i" aria-hidden="true"><use href="#i-dokument"/></svg>Auszug erfassen</button>` : '',
      p.email ? `<a class="btn sm" href="${esc(saldoMail(p, ko))}"><svg class="i" aria-hidden="true"><use href="#i-mail"/></svg>Saldo anfragen</a>` : '',
      darf('verwalten') && p.aktiv ? `<button class="btn sm" type="button" data-k-aktion="kontoauszug"><svg class="i" aria-hidden="true"><use href="#i-upload"/></svg>Kontoauszug einlesen (Excel)</button>` : '',
      darf('verwalten') ? `<button class="btn sm ghost" type="button" data-k-aktion="partner"><svg class="i" aria-hidden="true"><use href="#i-stift"/></svg>Partner</button>` : ''].join('');
    const karten = lms.map((lid) => {
      const g = obj(ko.saldo)[lid] || 0, b = best ? (obj(best.saldo)[lid] || 0) : null, o = obj(ko.offenSeitBestaetigung)[lid] || 0;
      const w = lm(lid).wert;
      const lp = la && la.saldo !== null ? (obj(la.saldo)[lid] || 0) : null;
      return `<section class="lg-saldo lg-glas"><h3>${esc(lm(lid).name)}</h3><span class="lg-gross ${vzKlasse(g)}">${vz(g)}</span>
        ${w !== null && w !== undefined && g ? `<span class="lg-wert">${euro(g * w)} · ${euro(w)} je Stück</span>` : ''}
        <dl><dt>davon bestätigt${best ? ' (' + esc(datum(best.stichtag)) + ')' : ''}</dt><dd>${b === null ? '—' : vzHtml(b)}</dd>
        <dt>davon offen</dt><dd>${vzHtml(o)}</dd>
        ${lp !== null ? `<dt>laut Partner (${esc(datum(la.stichtag))})</dt><dd>${vzHtml(lp)}</dd>` : ''}</dl></section>`;
    }).join('');
    box.dataset.konto = id;
    box.innerHTML = `
      <section class="lg-kontokopf lg-glas"><div><h2>${esc(p.name)}</h2><div class="lg-meta">${meta}</div>
        ${p.lieferanten ? `<p class="lg-notiz">Lieferanten über dieses Konto: ${esc(p.lieferanten)}</p>` : ''}${p.notiz ? `<p class="lg-notiz">${esc(p.notiz)}</p>` : ''}</div>
        <div class="lg-knopfreihe">${knoepfe}</div></section>
      <div class="lg-salden">${karten || '<p class="lg-leer-text lg-glas">Noch keine Bewegungen.</p>'}</div>
      <p class="lg-hilfe">„Bestätigt“ ist unser Saldo bis zum Stichtag des letzten bestätigten Auszugs, „offen“ alles danach. + der Partner schuldet uns · − wir schulden dem Partner.</p>
      <section class="lg-panel lg-glas"><div class="lg-panelkopf"><h2>Abstimmungen</h2></div>${abstTabelle(k.abstimmungen, false)}</section>
      <section class="lg-panel lg-glas"><div class="lg-panelkopf"><h2>Bewegungen</h2><span class="lg-hilfe">${((n) => `${zahl(n)} ${n === 1 ? 'Buchung' : 'Buchungen'}`)(k.bewegungen.filter((b) => !b.storno).length)}${ko.letzteBewegung ? ', zuletzt am ' + esc(datum(ko.letzteBewegung)) : ''}</span></div>${bewegungsTabelle(k, lms)}</section>`;
  }
  function saldoMail(p, ko) {
    const s = obj(ko.saldo);
    const zeilen = kontoLms(p, []).map((id) => { const n = s[id] || 0; return `${lm(id).name}: ${n === 0 ? 'ausgeglichen' : zahl(Math.abs(n)) + ' Stück ' + (n > 0 ? 'zu unseren Gunsten' : 'zu Ihren Gunsten')}`; });
    const heute = datum(S.d.heute);
    const text = `Guten Tag,\n\nnach unserer Buchhaltung beträgt der Leergutsaldo zum ${heute}:\n\n${zeilen.join('\n')}\n\nBitte bestätigen Sie uns den Saldo oder senden Sie uns Ihren Kontoauszug.\n\nMit freundlichen Grüßen\n${S.d.name || ''}\nStandard-Fleisch`;
    return `mailto:${p.email.replace(/\s/g, '')}?subject=${encodeURIComponent('Leergutsaldo zum ' + heute + (p.kontoNr ? ' – Konto ' + p.kontoNr : ''))}&body=${encodeURIComponent(text)}`;
  }
  function bewegungsTabelle(k, lms) {
    if (!k.bewegungen.length) return '<p class="lg-leerzeile">Noch keine Bewegungen auf diesem Konto.</p>';
    const lauf = {}; const zeilen = [];
    for (const b of k.bewegungen) {
      const d = delta(b);
      if (!b.storno) for (const [id, n] of Object.entries(d)) lauf[id] = (lauf[id] || 0) + n;
      zeilen.push({ b, d, stand: { ...lauf } });
    }
    zeilen.reverse();
    const zeigen = S.alleBew ? zeilen : zeilen.slice(0, 150);
    const html = zeigen.map(({ b, d, stand }) => `<tr class="${b.storno ? 'lg-storniert' : ''}">
        <td data-label="Datum">${esc(datum(b.datum))}</td><td data-label="Art">${esc(S.d.typen[b.typ] || b.typ)}${b.quelle === 'import' ? '<span class="lg-sub">aus Excel</span>' : ''}</td>
        <td class="lg-voll">${b.beleg ? `<b>${esc(b.beleg)}</b> ` : ''}${esc(b.text)}${b.storno ? `<span class="lg-sub lg-ohne-strich">storniert von ${esc(b.storno.von)}: ${esc(b.storno.grund)}</span>` : ''}</td>
        ${lms.map((id) => `<td class="lg-zahl${d[id] ? '' : ' lg-mobil-weg'}" data-label="${esc(kurz(id))}">${d[id] ? vzHtml(d[id]) + `<span class="lg-sub">= ${vz(stand[id] || 0)}</span>` : '<span class="lg-null">·</span>'}</td>`).join('')}
        <td class="lg-zahl lg-ohne-strich">${!b.storno && darf('bearbeiten') ? `<button class="btn sm ghost" type="button" data-storno="${esc(b.id)}">Stornieren</button>` : ''}</td></tr>`).join('');
    return `<div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten"><thead><tr><th>Datum</th><th>Art</th><th>Beleg / Text</th>${lms.map((id) => `<th class="lg-zahl">${esc(kurz(id))}<small>Bewegung · Saldo</small></th>`).join('')}<th></th></tr></thead><tbody>${html}</tbody></table></div>
      ${zeilen.length > zeigen.length ? `<div class="lg-knopfreihe"><button class="btn sm" type="button" data-k-aktion="alle">Alle ${zahl(zeilen.length)} Bewegungen zeigen</button></div>` : ''}`;
  }
  $('#lg-k-detail').addEventListener('click', (ev) => {
    const a = ev.target.closest('[data-k-aktion]'), st = ev.target.closest('[data-storno]'), ab = ev.target.closest('[data-abst]');
    if (st) { oeffneStorno(st.dataset.storno); return; }
    if (ab) { oeffneAuszug({ id: ab.dataset.abst }); return; }
    if (!a) return;
    if (a.dataset.kAktion === 'bewegung') oeffneBewegung(S.kontoId);
    if (a.dataset.kAktion === 'auszug') oeffneAuszug({ partner: S.kontoId });
    if (a.dataset.kAktion === 'partner') oeffnePartner(S.kontoId);
    if (a.dataset.kAktion === 'kontoauszug') $('#ka-datei').click();
    if (a.dataset.kAktion === 'alle') { S.alleBew = true; zeigeKonto(S.kontoId, false); }
  });

  /* ---------- Abstimmungen ---------- */
  function abstTabelle(liste, mitPartner) {
    if (!liste.length) return '<p class="lg-leerzeile">Keine Abstimmungen.</p>';
    return `<div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten"><thead><tr>${mitPartner ? '<th>Partner</th>' : ''}<th>Stichtag</th><th>Eingang</th><th>Frist</th><th>Saldo laut Partner</th><th>Unser Saldo</th><th>Differenz</th><th>Status</th></tr></thead><tbody>
      ${liste.map((a) => `<tr class="lg-klick" data-abst="${esc(a.id)}">${mitPartner ? `<td class="lg-voll"><span class="lg-name">${esc(partnerName(a.partner))}</span>${a.quelle ? `<span class="lg-sub">${esc(a.quelle)}</span>` : ''}</td>` : ''}
        <td data-label="Stichtag">${esc(datum(a.stichtag))}</td><td data-label="Eingang">${esc(datum(a.eingang)) || '—'}</td>
        <td data-label="Frist">${a.fristBis ? esc(datum(a.fristBis)) + (a.status === 'offen' ? ' ' + fristChip(a) : '') : '—'}</td>
        <td data-label="Laut Partner">${mengen(a.saldo, { leer: 'ausgeglichen' })}</td><td data-label="Unser Saldo">${mengen(a.eigenJetzt, { leer: 'ausgeglichen' })}</td>
        <td data-label="Differenz">${leerMap(a.differenz) ? '<span class="lg-chip gruen">keine</span>' : mengen(a.differenz)}</td>
        <td data-label="Status">${statusChip(a.status, S.d.abstStatus)}</td></tr>`).join('')}</tbody></table></div>`;
  }
  function renderAbstimmungen() {
    const sel = $('#lg-a-partner'), v = sel.value;
    const mit = [...new Set(S.d.abstimmungen.map((a) => a.partner))].map((id) => S.pmap.get(id)).filter(Boolean).sort(nachName);
    sel.innerHTML = '<option value="">Alle Partner</option>' + mit.map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('');
    sel.value = mit.some((p) => p.id === v) ? v : '';
    const st = $('#lg-a-status').value;
    const liste = S.d.abstimmungen.filter((a) => (!st || a.status === 'offen' || a.status === 'widersprochen') && (!sel.value || a.partner === sel.value))
      .sort((a, b) => (st ? ((a.fristBis ? a.restTage ?? 9999 : 9999) - (b.fristBis ? b.restTage ?? 9999 : 9999)) : 0) || String(b.stichtag).localeCompare(a.stichtag) || partnerName(a.partner).localeCompare(partnerName(b.partner), 'de'));
    $('#lg-a-liste').innerHTML = liste.length ? abstTabelle(liste, true) : `<p class="lg-leerzeile">${st ? 'Keine offenen oder widersprochenen Auszüge.' : 'Noch keine Abstimmungen erfasst.'}</p>`;
  }
  ['#lg-a-status', '#lg-a-partner'].forEach((s) => $(s).addEventListener('input', renderAbstimmungen));
  $('#lg-a-liste').addEventListener('click', (ev) => { const r = ev.target.closest('[data-abst]'); if (r) oeffneAuszug({ id: r.dataset.abst }); });

  /* ---------- Abschreibungen ---------- */
  const abWert = (m) => { let e = 0, voll = true; for (const [k, n] of Object.entries(obj(m))) { const w = lm(k).wert; if (w === null || w === undefined) voll = false; else e += n * w; } return { e, voll }; };
  function renderAbschreibungen() {
    const st = $('#lg-d-status').value, q = SU.woerter($('#lg-d-suche').value);
    const basis = S.d.abschreibungen.filter((x) => !st || x.status === st);
    const jeKunde = new Map(); basis.forEach((x) => jeKunde.set(x.empfaenger, (jeKunde.get(x.empfaenger) || 0) + 1));
    if (S.kunde && !jeKunde.has(S.kunde)) S.kunde = '';
    const kunden = [...jeKunde.entries()].sort((a, b) => b[1] - a[1]);
    $('#lg-d-kunden').innerHTML = kunden.length > 1 ? `<div class="lg-kunden" role="group" aria-label="Nach Kunde filtern">${kunden.slice(0, 14).map(([k, n]) => `<button type="button" data-kunde="${esc(k)}" aria-pressed="${k === S.kunde}">${esc(k)} <b>${zahl(n)}</b></button>`).join('')}</div>` : '';
    const liste = basis.filter((x) => (!S.kunde || x.empfaenger === S.kunde) && SU.passt(q, SU.heu(x.empfaenger, x.empfaengerNr, x.ort, x.sendung, x.rechnung, x.notiz)))
      .sort((a, b) => String(b.zugestellt).localeCompare(a.zugestellt));
    const summe = {}; liste.forEach((x) => { for (const [k, n] of Object.entries(obj(x.menge))) summe[k] = (summe[k] || 0) + n; });
    const sw = abWert(summe);
    $('#lg-d-liste').innerHTML = liste.length ? `<table class="lg-tabelle lg-karten"><thead><tr><th>Zugestellt</th><th>Empfänger</th><th>Sendung</th><th>Menge</th><th class="lg-zahl">Wert</th><th>Status</th><th>WinAB</th></tr></thead><tbody>
      ${liste.map((x) => { const w = abWert(x.menge); return `<tr class="${darf('bearbeiten') ? 'lg-klick' : ''}" data-abschr="${esc(x.id)}">
        <td data-label="Zugestellt">${esc(datum(x.zugestellt))}</td><td class="lg-voll"><span class="lg-name">${esc(x.empfaenger)}</span><span class="lg-sub">${esc([x.empfaengerNr, x.ort].filter(Boolean).join(' · '))}</span></td>
        <td data-label="Sendung">${esc(x.sendung) || '—'}</td><td data-label="Menge">${mengen(x.menge, { vorzeichen: false })}</td>
        <td class="lg-zahl" data-label="Wert">${w.e ? euro(w.e) : '—'}</td><td data-label="Status">${statusChip(x.status, S.d.abschrStatus)}</td><td data-label="WinAB">${esc(x.rechnung) || '—'}</td></tr>`; }).join('')}</tbody>
      <tfoot><tr><td class="lg-voll">${zahl(liste.length)} ${liste.length === 1 ? 'Fall' : 'Fälle'}</td><td></td><td></td><td data-label="Menge">${mengen(summe, { vorzeichen: false })}</td><td class="lg-zahl" data-label="Wert">${sw.e ? euro(sw.e) : '—'}</td><td></td><td></td></tr></tfoot></table>`
      : `<p class="lg-leerzeile">${st === 'offen' ? 'Keine offenen Abschreibungen.' : 'Keine Abschreibungen gefunden.'}</p>`;
  }
  ['#lg-d-status', '#lg-d-suche'].forEach((s) => $(s).addEventListener('input', renderAbschreibungen));
  $('#lg-d-kunden').addEventListener('click', (ev) => { const b = ev.target.closest('[data-kunde]'); if (b) { S.kunde = S.kunde === b.dataset.kunde ? '' : b.dataset.kunde; renderAbschreibungen(); } });
  $('#lg-d-liste').addEventListener('click', (ev) => { const r = ev.target.closest('[data-abschr]'); if (r && darf('bearbeiten')) oeffneAbschreibung(r.dataset.abschr); });
  $('#lg-d-neu').addEventListener('click', () => oeffneAbschreibung(''));

  /* Dachser-Liste einlesen: Text der Mail oder .eml → Vorschau (Server liest und gleicht ab) → übernehmen */
  const gleicheMengen = (a, b) => { const x = obj(a), y = obj(b); return Object.keys({ ...x, ...y }).every((k) => (x[k] || 0) === (y[k] || 0)); };
  function dachserZuruecksetzen() { S.dachser = null; S.dlLauf = {}; $('#dl-uebernehmen').disabled = true; $('#dl-vorschau').innerHTML = ''; $('#dl-meldung').textContent = ''; $('#dl-meldung').className = 'lg-meldung'; }
  $('#lg-d-dachser').addEventListener('click', () => { $('#dl-text').value = ''; $('#dl-dateiname').textContent = ''; dachserZuruecksetzen(); oeffne($('#dlg-dachser')); $('#dl-text').focus(); });
  $('#dl-text').addEventListener('input', () => { $('#dl-dateiname').textContent = ''; dachserZuruecksetzen(); });
  $('#dl-datei').addEventListener('change', async (ev) => {
    const f = ev.target.files[0]; ev.target.value = '';
    if (!f) return;
    dachserZuruecksetzen();
    if (f.size > 2 * 1024 * 1024) { $('#dl-meldung').textContent = 'Die Datei ist zu groß (höchstens 2 MB).'; return; }
    const b = new Uint8Array(await f.arrayBuffer());
    let t;
    try { t = new TextDecoder('utf-8', { fatal: true }).decode(b); } catch { t = new TextDecoder('windows-1252').decode(b); }
    $('#dl-text').value = t; $('#dl-dateiname').textContent = f.name;
    dachserPruefen();
  });
  async function dachserPruefen() {
    const text = $('#dl-text').value, m = $('#dl-meldung');
    dachserZuruecksetzen();
    if (!text.trim()) { m.textContent = 'Bitte zuerst den Text der Mail einfügen oder die Mail als Datei wählen.'; return; }
    $('#dl-pruefen').disabled = true;
    const lauf = S.dlLauf, r = await api('leergut_dachser_import', { text, vorschau: true });
    $('#dl-pruefen').disabled = false;
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (S.dlLauf !== lauf) return;   // Text inzwischen geändert: das Ergebnis gilt nicht mehr
    if (r.status !== 200 || !r.data.ok) { m.textContent = fehlerText(r, 'Die Liste konnte nicht geprüft werden'); return; }
    const d = r.data;
    if (d.fehler.length) { $('#dl-vorschau').innerHTML = `<p class="lg-meldung">${zahl(d.fehler.length)} unlesbare Zeilen – nichts übernommen:</p><ul class="lg-fehlerliste">${d.fehler.map((x) => `<li>Zeile ${zahl(x.zeile)}: ${esc(x.text)}</li>`).join('')}</ul>`; return; }
    if (d.text) $('#dl-text').value = d.text;   // gespeicherte Mail (.eml): lesbarer Text statt Mailquelltext
    const z = d.zahlen, lmName = (id) => esc(kurz(id));
    const kacheln = [['zeilen', z.zeilen, 'Zeilen in der Liste'], ['sendungen', z.sendungen, 'Sendungen'], ['neu', z.neu, 'Neu'], ['ergaenzt', z.ergaenzt, 'Ergänzt'],
      ['schon', z.schon, 'Schon erfasst'], ['abweichend', z.abweichend, 'Andere Menge']];
    const saldoOk = !leerMap(d.saldo) && gleicheMengen(d.summe, d.saldo);
    $('#dl-vorschau').innerHTML = `<div class="lg-vorschau">${kacheln.map(([k, n, t]) => `<div data-z="${k}"><b>${zahl(n)}</b><span>${t}</span></div>`).join('')}</div>
      <p class="lg-wsumme">Summe der Liste${d.per ? ' per ' + esc(datum(d.per)) : ''}: ${mengen(d.summe, { vorzeichen: false })}
        ${leerMap(d.saldo) ? '<span class="lg-chip">ohne Saldo laut Dachser</span>' : saldoOk ? '<span class="lg-chip gruen">stimmt mit dem Saldo laut Dachser überein</span>'
          : `<span class="lg-chip rot">Saldo laut Dachser: ${esc(Object.entries(d.saldo).map(([k, n]) => kurz(k) + ' ' + zahl(n)).join(' · '))}</span>`}</p>
      ${z.ignoriert ? `<p class="lg-hinweis">${zahl(z.ignoriert)} ${z.ignoriert === 1 ? 'neuer Fall' : 'neue Fälle'} bei REWE nur mit H1 – laut Leitfaden „Nicht zu beachten“.</p>` : ''}
      ${d.doppelt.length ? `<p class="lg-meldung">Mehrfach in der Liste – Dachser rechnet sie mehrfach ab, ggf. widersprechen:</p><ul class="lg-fehlerliste">${d.doppelt.map((x) => `<li>Sendung ${esc(x.sendung)} (${esc(x.empfaenger)}): ${lmName(x.lm)}</li>`).join('')}</ul>` : ''}
      ${d.abweichend.length ? `<p class="lg-meldung">Andere Menge als erfasst – nicht geändert, bitte prüfen:</p><ul class="lg-fehlerliste">${d.abweichend.map((x) => `<li>Sendung ${esc(x.sendung)} (${esc(x.empfaenger)}): erfasst ${lmName(x.lm)} ${zahl(x.erfasst)}, laut Dachser ${zahl(x.dachser)}</li>`).join('')}</ul>` : ''}
      ${Object.keys(obj(d.unbekannt)).length ? `<p class="lg-meldung">Nicht übernommen, weil das Packmittel im Modul fehlt: ${esc(Object.entries(d.unbekannt).map(([k, n]) => `${k} (${zahl(n)})`).join(', '))}.</p>` : ''}`;
    if (!z.neu && !z.ergaenzt) { m.className = 'lg-meldung ok'; m.textContent = 'Alles schon erfasst – es gibt nichts Neues.'; return; }
    S.dachser = d.text || text; $('#dl-uebernehmen').disabled = false;
  }
  $('#dl-pruefen').addEventListener('click', dachserPruefen);
  $('#dl-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (!S.dachser) return;
    const knopf = $('#dl-uebernehmen'), m = $('#dl-meldung');
    knopf.disabled = true;
    const r = await api('leergut_dachser_import', { text: S.dachser });
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { knopf.disabled = false; m.className = 'lg-meldung'; m.textContent = fehlerText(r, 'Übernehmen fehlgeschlagen'); return; }
    const z = r.data.zahlen;
    $('#dlg-dachser').close();
    toast(`Dachser-Liste übernommen: ${zahl(z.neu)} neu, ${zahl(z.ergaenzt)} ergänzt`);
    await neuLaden();
  });

  /* ---------- Kontoauszug aus Excel einlesen (Packmittel-Konto eines Partners, z. B. DACHSER) ----------
     Blatt „Pro Tag“: je Tag bekommen (= Zugang) und mitgegeben (= Abgang) je Packmittel. Blatt „Stand Monatsende“: „Stand laut …“
     je Monat und „Stand vorher“ des ersten Monats als Auszüge. Der Browser liest, der Server gleicht ab (Vorschau, dann Übernehmen). */
  const MONATE = ['januar', 'februar', 'märz', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'dezember'];
  const monatsNr = (t) => MONATE.indexOf(normName(t).replace('maerz', 'märz')) + 1;
  const spaltenName = (c) => String.fromCharCode(65 + c);   // die Listen haben weit weniger als 26 Spalten
  /* Lademittel zu einer Beschriftung („Fleischkästen (E2)“, „Euro-Paletten“): nur gleicher Name, Kurzname oder Kennung (Klammerinhalt
     oder ganze Beschriftung, auch ohne Mehrzahl-„n“/„en“) und genau ein aktives Lademittel – keine Teilübereinstimmung, die still das falsche trifft. */
  function lmNachKopf(text) {
    const t = String(text ?? '').trim(), klammer = (t.match(/\(([^)]+)\)\s*$/) || [])[1];
    const kandidaten = new Set();
    for (const n of [klammer, t].map(normName).filter(Boolean)) [n, n.replace(/en$/, ''), n.replace(/n$/, '')].filter(Boolean).forEach((x) => kandidaten.add(x));
    const treffer = S.d.lademittel.filter((x) => x.aktiv && [x.id, x.kurz, x.name].some((k) => k && kandidaten.has(normName(k))));
    if (!treffer.length) throw new Error(`Das Packmittel „${t}“ gibt es im Modul nicht (oder es ist abgeschaltet). Bitte unter Einstellungen anlegen oder umbenennen.`);
    if (treffer.length > 1) throw new Error(`Das Packmittel „${t}“ ist nicht eindeutig: ${treffer.map((x) => x.name).join(', ')}. Bitte die Beschriftung in der Datei genauer fassen.`);
    return treffer[0].id;
  }
  const monatsende = (jahr, monat, zurueck = 0) => new Date(Date.UTC(jahr, monat - zurueck, 0)).toISOString().slice(0, 10);   // Tag 0 des Folgemonats
  /* Monatszelle → [Monat, Jahr oder 0]: Datum (Seriennummer oder Date), „August 2026“ oder nur „August“ */
  function monatZelle(v) {
    const iso = v instanceof Date ? v.toISOString().slice(0, 10) : typeof v === 'number' ? window.StockCore.toDate(v, true) : '';
    if (iso) return [+iso.slice(5, 7), +iso.slice(0, 4)];
    const t = String(v ?? '').trim().match(/^([A-Za-zÄÖÜäöü]+)\.?(?:\s+(\d{4}))?$/), m = t ? monatsNr(t[1]) : 0;
    return m ? [m, t[2] ? +t[2] : 0] : [0, 0];
  }
  function leseKonto(sheets, datei, partner) {
    const blatt = (re) => sheets.find((x) => re.test(x.name));
    const tag = blatt(/pro\s*tag/i), stand = blatt(/monatsende/i);
    if (!tag) throw new Error('In der Datei fehlt das Blatt „Pro Tag“.');
    const g = tag.grid, kopf = g.findIndex((z) => z && normName(z[0]) === 'datum');
    if (kopf < 0 || !g[kopf + 1]) throw new Error('Im Blatt „Pro Tag“ fehlt die Kopfzeile mit „Datum“ und den Packmitteln darunter.');
    const spalten = [], belegt = new Map();   // [Spalte, Seite, Lademittel]; „Seite|Lademittel“ → Spalte
    let seite = '';
    for (let c = 2; c < Math.max(g[kopf].length, g[kopf + 1].length); c++) {
      const k = normName(g[kopf][c]);
      if (k) {   // verbundene Überschrift: gilt für die Spalten bis zur nächsten
        seite = k.includes('bekommen') ? 'zugang' : k.includes('mitgegeben') ? 'abgang' : '';
        if (!seite) throw new Error(`Die Überschrift „${g[kopf][c]}“ ist weder „bekommen“ noch „mitgegeben“.`);
      }
      const name = g[kopf + 1][c];
      if (name === undefined || name === '') continue;
      if (!seite) throw new Error(`Das Packmittel „${name}“ (Spalte ${spaltenName(c)}) steht unter keiner Überschrift „bekommen“ oder „mitgegeben“.`);
      const lid = lmNachKopf(name), schluessel = `${seite}|${lid}`;
      if (belegt.has(schluessel)) throw new Error(`„${lm(lid).name}“ steht zweimal unter „${seite === 'zugang' ? 'bekommen' : 'mitgegeben'}“ (Spalten ${spaltenName(belegt.get(schluessel))} und ${spaltenName(c)}).`);
      belegt.set(schluessel, c);
      spalten.push([c, seite, lid]);
    }
    if (!spalten.some((x) => x[1] === 'zugang') || !spalten.some((x) => x[1] === 'abgang')) throw new Error('Im Blatt „Pro Tag“ fehlen die Spalten „bekommen“ und „mitgegeben“.');
    const bewegungen = [], zeilen = [], alleTage = [];
    for (let r = kopf + 2; r < g.length; r++) {
      const d = window.StockCore.toDate((g[r] || [])[0], true);   // Monats- und Summenzeilen haben kein Datum in Spalte A
      if (!d) continue;
      alleTage.push(d);
      const b = { datum: d, zugang: {}, abgang: {} };
      for (const [c, s, lid] of spalten) {
        const v = g[r][c], n = v === undefined || v === '' ? 0 : Number(v);
        if (!Number.isInteger(n)) throw new Error(`Zeile ${r + 1}: „${v}“ ist keine ganze Zahl.`);
        if (n) b[s][lid] = n;
      }
      if (Object.keys(b.zugang).length || Object.keys(b.abgang).length) { bewegungen.push(b); zeilen.push(r + 1); }
    }
    if (!alleTage.length) throw new Error('Im Blatt „Pro Tag“ stehen keine Tage mit Datum.');
    const staende = new Map(), setze = (stichtag, lid, n) => {
      if (!staende.has(stichtag)) staende.set(stichtag, {});
      if (lid in staende.get(stichtag)) throw new Error(`Im Blatt „Stand Monatsende“ steht der Stand von „${lm(lid).name}“ zum ${datum(stichtag)} zweimal.`);
      staende.get(stichtag)[lid] = n;
    };
    if (stand) {
      const h = stand.grid.findIndex((z) => z && normName(z[0]) === 'packmittel' && normName(z[1]) === 'monat');
      const iV = h < 0 ? -1 : stand.grid[h].findIndex((x) => normName(x) === 'standvorher'), iL = h < 0 ? -1 : stand.grid[h].findIndex((x) => normName(x).startsWith('standlaut'));
      if (h < 0 || iV < 0 || iL < 0) throw new Error('Im Blatt „Stand Monatsende“ fehlen die Überschriften „Packmittel“, „Monat“, „Stand vorher“ und „Stand laut …“.');
      const zahlOderNull = (v) => (v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));
      // Monate der Tageszeilen (und der Monat davor für „Stand vorher“): ein Monat ohne Jahr muss in genau einem Jahr davon liegen
      const sortiert = [...alleTage].sort(), ersterTag = sortiert[0], letzterTag = sortiert[sortiert.length - 1];
      const monate = new Set(), ab = +ersterTag.slice(0, 4) * 12 + +ersterTag.slice(5, 7) - 2, bis = +letzterTag.slice(0, 4) * 12 + +letzterTag.slice(5, 7) - 1;
      for (let i = ab; i <= bis; i++) monate.add(`${Math.floor(i / 12)}-${i % 12 + 1}`);
      const jahr = (m, j, zelle) => {
        if (j) return j;
        const moegliche = [...monate].map((x) => x.split('-').map(Number)).filter(([, mm]) => mm === m).map(([jj]) => jj);
        if (moegliche.length !== 1) throw new Error(`Im Blatt „Stand Monatsende“ ist nicht klar, zu welchem Jahr der Monat „${String(zelle).trim()}“ gehört. Bitte den Monat mit Jahr eintragen, z. B. „August ${ersterTag.slice(0, 4)}“.`);
        return moegliche[0];
      };
      const ersterMonat = new Set(), lids = new Set();
      for (const z of stand.grid.slice(h + 1)) {
        const [m, j] = z ? monatZelle(z[1]) : [0, 0];
        if (!m) continue;   // Leer- und Hinweiszeilen
        const lid = lmNachKopf(z[0]), y = jahr(m, j, z[1]);
        lids.add(lid);
        if (!ersterMonat.has(lid)) { ersterMonat.add(lid); const v = zahlOderNull(z[iV]); if (v !== null) setze(monatsende(y, m, 1), lid, v); }
        const l = zahlOderNull(z[iL]);
        if (l !== null) setze(monatsende(y, m), lid, l);
      }
      for (const [stichtag, s] of staende) for (const lid of lids) {
        if (!(lid in s)) throw new Error(`Zum ${datum(stichtag)} fehlt der Stand von „${lm(lid).name}“ im Blatt „Stand Monatsende“ (leer oder eine Formel ohne gespeicherten Wert – Datei in Excel öffnen, speichern und erneut wählen).`);
      }
    }
    const abstimmungen = [...staende].sort((a, b) => a[0].localeCompare(b[0])).map(([stichtag, saldo]) => ({ stichtag, saldo }));
    return { zeilen, body: { partner, datei, bewegungen, abstimmungen } };
  }
  const KA_QUELLEN = { hand: 'von Hand', winab: 'WinAB', import: 'Datenpaket', konto: 'Kontoauszug' };
  const KA_AUSZUG = { neu: ['gruen', 'wird angelegt'], da: ['', 'schon da'], abweichend: ['rot', 'weicht ab – nicht geändert'], zukunft: ['', 'liegt in der Zukunft – nicht angelegt'] };
  const KA_KACHEL = { neu: 'Neue Tage (werden gebucht)', gleich: 'Schon gebucht', abweichend: 'Andere Menge (nicht gebucht)', storniert: 'Storniert (nicht erneut gebucht)', vorBeginn: 'Vor dem Beginn (nicht gebucht)',
    tageGleich: 'Tage gleich', tageAbweichend: 'Tage abweichend', abstimmungenNeu: 'Neue Monatsstände', abstimmungenDa: 'Monatsstände schon da',
    abstimmungenAbweichend: 'Monatsstände weichen ab', abstimmungenZukunft: 'Monatsstände in der Zukunft' };
  /* Alles, was der Modus des Kontos (ergaenzen | vergleich, vom Server) in der Oberfläche entscheidet – sonst fragt nichts nach dem Modus */
  const KA_MODUS = {
    ergaenzen: {
      hilfe: 'Nur Ergänzung: Tage ohne Buchung werden neu gebucht. Gleiche, abweichende, stornierte und Tage bis zum Beginn des Kontos werden übersprungen und nur gemeldet, Vorhandenes wird nicht geändert. Die Datei bleibt im Browser.',
      knopf: 'Übernehmen', nichtsNeu: 'Alles schon erfasst – es gibt nichts Neues.',
      toast: (z) => `Kontoauszug übernommen: ${zahl(z.neu)} neue Tage, ${zahl(z.abstimmungenNeu)} Monatsstände`,
      kacheln: ['neu', 'abstimmungenNeu', 'gleich', 'abweichend', 'storniert', 'vorBeginn', 'abstimmungenDa', 'abstimmungenAbweichend', 'abstimmungenZukunft'], immer: ['neu', 'abstimmungenNeu'],
      konto: { wer: 'danach', spalten: [['Konto vorher', 'vorher'], ['Konto danach', 'nachher']] }, tagesabgleich: false,
    },
    vergleich: {
      hilfe: 'Dieses Konto wird aus WinAB bzw. der Dachser-Liste geführt. Tagesbewegungen werden nicht gebucht, sondern mit unseren Buchungen verglichen. Übernommen werden nur die Monatsstände als Auszüge.',
      knopf: 'Monatsstände übernehmen', nichtsNeu: 'Alle Monatsstände sind schon erfasst – es gibt nichts zu übernehmen.',
      toast: (z) => `Monatsstände übernommen: ${zahl(z.abstimmungenNeu)} neu, keine Tage gebucht`,
      kacheln: ['tageGleich', 'tageAbweichend', 'abstimmungenNeu', 'abstimmungenDa', 'abstimmungenAbweichend', 'abstimmungenZukunft'], immer: ['tageGleich', 'tageAbweichend', 'abstimmungenNeu', 'abstimmungenDa', 'abstimmungenAbweichend'],
      konto: { wer: 'bei uns', spalten: [['bei uns', 'nachher']] }, tagesabgleich: true,
    },
  };
  function zeigeKontoauszug(d) {   // nur die Vorschau zeichnen; den Zustand (Übernehmen) setzt der Aufrufer
    const m = KA_MODUS[d.modus], k = d.konto, ta = d.tagesabgleich, v = { ...d.zahlen, ...ta };
    const ids = sortiertLm(new Set([...Object.keys(obj(k.vorher)), ...Object.keys(obj(k.nachher)), ...Object.keys(obj(k.auszug))]));
    const kacheln = m.kacheln.filter((n) => v[n] || m.immer.includes(n)).map((n) => [n, v[n], KA_KACHEL[n] + (n === 'tageAbweichend' ? ` (nur Datei ${zahl(v.nurDatei)} · nur bei uns ${zahl(v.nurWir)})` : '')]);
    const tagesabgleich = !m.tagesabgleich ? '' : `<h3 class="lg-w-titel">Tagesabgleich</h3><p class="lg-hilfe" id="ka-zeitraum">Zeitraum der Datei: ${esc(datum(ta.von))} bis ${esc(datum(ta.bis))}.</p>${ta.zeilen.length
      ? `<p class="lg-hilfe">Nur Tage mit Unterschied. Differenz = laut Datei − bei uns; „laufend“ ist die Summe der Differenzen seit Beginn des Zeitraums.</p>
        <div class="lg-tabelle-wrap lg-scroll"><table class="lg-tabelle lg-karten" id="ka-tagesabgleich"><thead><tr><th>Datum</th><th>laut Datei</th><th>bei uns</th><th>Differenz</th><th>laufend</th></tr></thead><tbody>${ta.zeilen.map((x) => `<tr>
          <td data-label="Datum">${esc(datum(x.datum))}</td><td data-label="laut Datei">${mengen(x.datei, { leer: '0' })}</td><td data-label="bei uns">${mengen(x.wir, { leer: '0' })}</td>
          <td data-label="Differenz">${mengen(x.diff)}</td><td data-label="laufend">${mengen(x.lauf, { leer: '0' })}</td></tr>`).join('')}</tbody>
          <tfoot><tr><td data-label="Datum">Summe</td><td></td><td></td><td data-label="Differenz">${mengen(ta.summe, { leer: '0' })}</td><td></td></tr></tfoot></table></div>
        <div class="lg-knopfreihe"><button class="btn sm" type="button" id="ka-csv">Als CSV herunterladen</button></div>`
      : '<p class="lg-hilfe" id="ka-tage-gleich">Alle Tage stimmen mit unseren Buchungen überein.</p>'}`;
    const spalten = [...m.konto.spalten.map(([titel, feld]) => [titel, k[feld]]), ...(k.auszug ? [['laut Datei', k.auszug]] : [])];
    const stimmt = k.auszug && gleicheMengen(k.nachher, k.auszug);
    const beide = (x) => `${mengen(x.zugang, { vorzeichen: false, leer: '0' })} bekommen · ${mengen(x.abgang, { vorzeichen: false, leer: '0' })} mitgegeben`;
    const tage = (l) => l.slice(0, 20).map(datum).join(', ') + (l.length > 20 ? ` und ${zahl(l.length - 20)} weitere` : '');
    $('#ka-vorschau').innerHTML = `<div class="lg-vorschau">${kacheln.map(([n, w, t]) => `<div data-z="${n}"><b>${zahl(w)}</b><span>${t}</span></div>`).join('')}</div>
      ${d.zahlen.vorBeginn ? `<p class="lg-hilfe" id="ka-beginn">${zahl(d.zahlen.vorBeginn)} ${d.zahlen.vorBeginn === 1 ? 'Tag' : 'Tage'} bis ${esc(datum(d.beginn))} nicht gebucht – das Konto ist bis dahin schon geführt (Anfangsbestand, Datenpaket oder bestätigter Auszug).</p>` : ''}
      ${d.storniert.length ? `<p class="lg-hilfe" id="ka-storniert">Bewusst storniert und deshalb nicht erneut gebucht: ${esc(tage(d.storniert))}.</p>` : ''}
      ${d.abweichend.length ? `<p class="lg-meldung">An diesen Tagen steht schon etwas anderes im Konto – nicht geändert, bitte prüfen:</p>
        <div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="ka-abweichend"><thead><tr><th>Tag</th><th>im Konto</th><th>laut Datei</th></tr></thead><tbody>${d.abweichend.map((x) => `<tr>
          <td data-label="Tag">${esc(datum(x.datum))}</td><td data-label="im Konto">${beide(x.bisher)}</td><td data-label="laut Datei">${beide(x.datei)}</td></tr>`).join('')}</tbody></table></div>` : ''}
      ${d.andere.length ? `<p class="lg-meldung">Diese Buchungen liegen zwischen den Tagen der Datei, aber an Tagen, die nicht in der Datei stehen – möglicherweise doppelt auf verschobenem Datum. Nichts geändert, bitte prüfen:</p>
        <div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="ka-andere"><thead><tr><th>Tag</th><th>Art</th><th>bekommen</th><th>mitgegeben</th></tr></thead><tbody>${d.andere.map((x) => `<tr>
          <td data-label="Tag">${esc(datum(x.datum))}</td><td data-label="Art">${esc(S.d.typen[x.typ] || x.typ)}<span class="lg-sub">${esc(KA_QUELLEN[x.quelle] || x.quelle)}</span></td>
          <td data-label="bekommen">${mengen(x.zugang, { vorzeichen: false, leer: '0' })}</td><td data-label="mitgegeben">${mengen(x.abgang, { vorzeichen: false, leer: '0' })}</td></tr>`).join('')}</tbody></table></div>` : ''}
      ${tagesabgleich}
      ${d.auszuege.length ? `<h3 class="lg-w-titel">Monatsstände</h3><div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="ka-auszuege"><thead><tr><th>Stichtag</th><th>laut Datei</th><th>im Modul</th><th>Ergebnis</th></tr></thead><tbody>${d.auszuege.map((x) => `<tr>
          <td data-label="Stichtag">${esc(datum(x.stichtag))}</td><td data-label="laut Datei">${mengen(x.datei, { leer: '0' })}</td><td data-label="im Modul">${x.modul ? mengen(x.modul, { leer: '0' }) : '—'}</td>
          <td data-label="Ergebnis"><span class="lg-chip ${KA_AUSZUG[x.art][0]}">${KA_AUSZUG[x.art][1]}</span></td></tr>`).join('')}</tbody></table></div>` : ''}
      ${ids.length ? `<h3 class="lg-w-titel">Konto${k.stichtag ? ' zum ' + esc(datum(k.stichtag)) : ''}</h3>
        ${k.auszug ? `<p><span class="lg-chip ${stimmt ? 'gruen' : 'rot'}">${m.konto.wer} ${stimmt ? 'gleich dem Stand laut Datei' : 'weicht vom Stand laut Datei ab'}</span></p>` : ''}
        <div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="ka-konto"><thead><tr><th>Packmittel</th>${spalten.map(([titel]) => `<th>${titel}</th>`).join('')}</tr></thead><tbody>${ids.map((id) => `<tr>
          <td data-label="Packmittel">${esc(lm(id).name)}</td>${spalten.map(([titel, saldo]) => `<td data-label="${titel}">${vzHtml(obj(saldo)[id] || 0)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : ''}`;
  }
  $('#ka-datei').addEventListener('change', async (ev) => {
    const f = ev.target.files[0]; ev.target.value = '';
    if (!f) return;
    const partner = S.kontoId, meldung = $('#ka-meldung'), hilfe = $('#ka-hilfe'), knopf = $('#ka-uebernehmen'), lauf = S.kaLauf = {};
    S.kontoauszug = null; knopf.disabled = true; knopf.textContent = 'Übernehmen'; $('#ka-vorschau').innerHTML = '';
    hilfe.hidden = true; hilfe.textContent = '';   // erst die geprüfte Vorschau sagt, welcher Modus gilt
    $('#ka-kopf').textContent = `${partnerName(partner)} · ${f.name}`;
    oeffne($('#dlg-kontoauszug'));
    meldung.className = 'lg-meldung'; meldung.textContent = '';
    let st;
    try {
      if (f.size > 20 * 1024 * 1024) throw new Error('Die Datei ist zu groß (höchstens 20 MB).');
      const b = new Uint8Array(await f.arrayBuffer());
      if (b[0] !== 0x50 || b[1] !== 0x4b) throw new Error('Bitte eine Excel-Datei im Format .xlsx wählen.');
      st = leseKonto(await window.StockCore.readStockWorkbook(b.buffer, f.name), f.name, partner);
    } catch (e) { if (S.kaLauf === lauf) meldung.textContent = e && e.message ? e.message : 'Die Datei konnte nicht gelesen werden.'; return; }
    const r = await api('leergut_konto_import', { ...st.body, vorschau: true });
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (S.kaLauf !== lauf) return;   // inzwischen andere Datei oder anderes Konto gewählt
    if (r.status !== 200 || !r.data.ok) { meldung.textContent = fehlerText(r, 'Die Datei konnte nicht geprüft werden'); return; }
    if ((r.data.fehler || []).length) {
      const wo = (x) => (x.teil === 'bewegungen' ? `Blatt „Pro Tag“, Zeile ${zahl(st.zeilen[x.zeile - 1])}` : `Stand Monatsende, ${datum((st.body.abstimmungen[x.zeile - 1] || {}).stichtag)}`);
      $('#ka-vorschau').innerHTML = `<p class="lg-meldung">${zahl(r.data.fehler.length)} Fehler in der Datei – nichts übernommen:</p><ul class="lg-fehlerliste">${r.data.fehler.map((x) => `<li>${esc(wo(x))}: ${esc(x.text)}</li>`).join('')}</ul>`;
      return;
    }
    const m = KA_MODUS[r.data.modus];
    hilfe.textContent = m.hilfe; hilfe.hidden = false; knopf.textContent = m.knopf;
    zeigeKontoauszug(r.data);
    S.kontoauszug = { ...st, modus: r.data.modus };
    if (!r.data.zahlen.neu && !r.data.zahlen.abstimmungenNeu) { meldung.className = 'lg-meldung ok'; meldung.textContent = m.nichtsNeu; return; }
    knopf.disabled = false;
  });
  $('#ka-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const st = S.kontoauszug, knopf = $('#ka-uebernehmen'), meldung = $('#ka-meldung');
    if (!st || knopf.disabled) return;
    knopf.disabled = true;
    const r = await api('leergut_konto_import', { ...st.body, modus: st.modus });   // der Server lehnt ab, wenn sich der Modus seit der Vorschau geändert hat
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { knopf.disabled = false; meldung.className = 'lg-meldung'; meldung.textContent = fehlerText(r, 'Übernehmen fehlgeschlagen'); return; }
    S.kontoauszug = null;
    $('#dlg-kontoauszug').close();
    toast(KA_MODUS[r.data.modus].toast(r.data.zahlen));
    await neuLaden();
  });

  $('#ka-vorschau').addEventListener('click', (ev) => {
    if (ev.target.closest('#ka-csv') && S.kontoauszug) ladeCsv({ ...S.kontoauszug.body, liste: 'tagesabgleich' }, `Leergut-Tagesabgleich_${S.d.heute}.csv`);
  });

  /* ---------- Bilanz und Inventur ---------- */
  async function ladeBilanz() {
    const feld = $('#lg-b-tag');
    if (!feld.value) feld.value = S.d.heute;
    const tag = feld.value;
    if (tag < '2000') return;   // die Jahreszahl wird noch getippt (0002, 0020 …)
    const r = await api('leergut_bilanz', null, '&stichtag=' + encodeURIComponent(tag));
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (tag !== feld.value) return;   // inzwischen anderer Stichtag gewählt
    if (r.status !== 200 || !r.data.ok) { $('#lg-b-tabelle').innerHTML = `<p class="lg-meldung">${esc(fehlerText(r, 'Bilanz konnte nicht berechnet werden'))}</p>`; return; }
    const b = S.bilanz = r.data.bilanz;
    const ids = new Set(); b.zeilen.forEach((z) => Object.keys(obj(z.saldo)).forEach((k) => ids.add(k))); Object.keys(obj(b.bestand)).forEach((k) => ids.add(k));
    if (!ids.size) { ids.add('e2'); ids.add('h1'); }
    const lms = sortiertLm(ids), mehr = mehrereFirmen();
    const zelle = (m, id) => { const n = obj(m)[id] || 0; return `<td class="lg-zahl lg-mobil-weg">${n ? vzHtml(n) : '<span class="lg-null">·</span>'}</td>`; };
    const mobil = (m) => `<td class="lg-nur-mobil" data-label="Saldo">${mengen(m, { leer: 'ausgeglichen' })}</td>`;
    const zeile = (titel, m, e, cls = 'lg-summe') => `<tr class="${cls}"><td class="lg-voll" colspan="2">${titel}</td>${lms.map((id) => zelle(m, id)).join('')}${mobil(m)}<td class="lg-zahl" data-label="Wert">${euro(e.betrag)}${e.vollstaendig ? '' : '*'}</td><td></td></tr>`;
    const einzeln = b.zeilen.filter((z) => !istWinab(S.pmap.get(z.partner))), wz = {};
    b.zeilen.filter((z) => istWinab(S.pmap.get(z.partner))).forEach((z) => {
      const g = wz[z.mandant] = wz[z.mandant] || { partner: '', kunden: true, name: '', n: 0, art: 'kunde', mandant: z.mandant, saldo: {}, abstimmung: null };
      g.n++; for (const [k, n] of Object.entries(obj(z.saldo))) g.saldo[k] = (g.saldo[k] || 0) + n;
    });
    Object.values(wz).forEach((g) => { g.name = `Kunden aus WinAB (${zahl(g.n)} Konten)`; g.euro = euroVon(g.saldo); einzeln.push(g); });
    const nach = einzeln.sort((x, y) => (x.mandant === y.mandant ? 0 : x.mandant === 'standard' ? -1 : 1) || String(x.name).localeCompare(y.name, 'de'));
    let html = '', letzte = null;
    for (const z of nach) {
      if (mehr && z.mandant !== letzte) {
        if (letzte !== null) html += zeile('Summe ' + esc(S.d.mandanten[letzte]), b.jeMandant[letzte], euroVon(b.jeMandant[letzte]));
        html += `<tr class="lg-gruppe"><td class="lg-voll" colspan="${lms.length + 4}"><b>${esc(S.d.mandanten[z.mandant] || z.mandant)}</b></td></tr>`;
        letzte = z.mandant;
      }
      html += `<tr class="lg-klick" ${z.kunden ? 'data-kunden="1"' : `data-konto="${esc(z.partner)}"`}><td class="lg-voll"><span class="lg-name">${esc(z.name)}</span></td><td data-label="Art">${esc(S.d.arten[z.art] || z.art)}</td>
        ${lms.map((id) => zelle(z.saldo, id)).join('')}${mobil(z.saldo)}<td class="lg-zahl" data-label="Wert">${z.euro.betrag ? euro(z.euro.betrag) + (z.euro.vollstaendig ? '' : '*') : '—'}</td>
        <td data-label="Letzte Abstimmung">${z.abstimmung ? esc(datum(z.abstimmung.stichtag)) + ' ' + statusChip(z.abstimmung.status, S.d.abstStatus) : '<span class="lg-null">—</span>'}</td></tr>`;
    }
    if (mehr && letzte !== null) html += zeile('Summe ' + esc(S.d.mandanten[letzte]), b.jeMandant[letzte], euroVon(b.jeMandant[letzte]));
    html += zeile('Summe aller Konten', b.summe, b.euro.konten);
    if (b.inventur) html += zeile(`Eigener Bestand (Inventur ${esc(datum(b.inventur.stichtag))})`, b.bestand, b.euro.bestand);
    html += zeile('<b>Gesamt</b>', b.gesamt, b.euro.gesamt);
    $('#lg-b-tabelle').innerHTML = b.zeilen.length || b.inventur ? `<p class="lg-hilfe">Stichtag ${esc(datum(b.stichtag))}</p><table class="lg-tabelle lg-karten"><thead><tr><th>Konto</th><th>Art</th>${lms.map((id) => `<th class="lg-zahl">${esc(kurz(id))}</th>`).join('')}<th class="lg-zahl">Wert</th><th>Letzte Abstimmung</th></tr></thead><tbody>${html}</tbody></table>`
      : '<p class="lg-leerzeile">Zum Stichtag gibt es noch keine Salden.</p>';
    const ohneWert = S.d.lademittel.filter((l) => ids.has(l.id) && (l.wert === null || l.wert === undefined)).map((l) => l.name);
    $('#lg-b-fuss').textContent = `Bewertung: ${S.d.lademittel.filter((l) => l.wert !== null && l.wert !== undefined).map((l) => `${l.name} ${euro(l.wert)}`).join(', ') || 'keine Werte hinterlegt'}.`
      + (ohneWert.length ? ` * ohne Wert: ${ohneWert.join(', ')}.` : '') + (b.inventur ? '' : ' Für den eigenen Bestand fehlt eine Inventur bis zum Stichtag.');
  }
  const euroVon = (m) => { let e = 0, v = true; for (const [k, n] of Object.entries(obj(m))) { const w = lm(k).wert; if (w === null || w === undefined) v = false; else e += n * w; } return { betrag: Math.round(e * 100) / 100, vollstaendig: v }; };
  $('#lg-b-tag').addEventListener('change', ladeBilanz);
  $('#lg-b-tabelle').addEventListener('click', (ev) => { if (ev.target.closest('[data-kunden]')) { zeigeKunden(); return; } const r = ev.target.closest('[data-konto]'); if (r) zeigeTab('konten', r.dataset.konto); });
  /* CSV vom Server (Bilanz oder Abholliste) herunterladen – der Server vermerkt es im Protokoll */
  async function ladeCsv(body, dateiname) {
    let res;
    try {
      res = await fetch(API + '?action=leergut_export', { method: 'POST', credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': S.csrf }, body: JSON.stringify(body) });
    } catch { toast('Keine Verbindung zum Server.', true); return; }
    if (res.status === 401) { zeigeAnmeldung(); return; }
    if (!res.ok) { let d = {}; try { d = await res.json(); } catch { /* keine JSON-Antwort */ } toast(d.error || `CSV konnte nicht erstellt werden (${res.status}).`, true); return; }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(await res.blob()); a.download = dateiname;
    document.body.append(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
  }
  $('#lg-b-csv').addEventListener('click', () => { const tag = $('#lg-b-tag').value || S.d.heute; ladeCsv({ stichtag: tag }, `Leergut-Bilanz_${tag}.csv`); });
  function renderInventur() {
    const liste = [...S.d.inventur].sort((a, b) => String(b.stichtag).localeCompare(a.stichtag));
    $('#lg-i-liste').innerHTML = liste.length ? `<table class="lg-tabelle lg-karten"><thead><tr><th>Stichtag</th><th>Positionen</th><th>Bestand</th><th>Notiz</th></tr></thead><tbody>
      ${liste.map((i) => { const s = {}; i.positionen.forEach((p) => { for (const [k, n] of Object.entries(obj(p.werte))) s[k] = (s[k] || 0) + n; });
        return `<tr class="${darf('bearbeiten') ? 'lg-klick' : ''}" data-inventur="${esc(i.id)}"><td class="lg-name" data-label="Stichtag">${esc(datum(i.stichtag))}</td>
        <td data-label="Positionen">${i.positionen.map((p) => esc(p.name)).join(', ')}</td><td data-label="Bestand">${mengen(s, { vorzeichen: false })}</td><td data-label="Notiz">${esc(i.notiz)}</td></tr>`; }).join('')}</tbody></table>`
      : '<p class="lg-leerzeile">Noch keine Inventur erfasst.</p>';
  }
  $('#lg-i-liste').addEventListener('click', (ev) => { const r = ev.target.closest('[data-inventur]'); if (r && darf('bearbeiten')) oeffneInventur(r.dataset.inventur); });
  $('#lg-i-neu').addEventListener('click', () => oeffneInventur(''));

  /* ---------- Einstellungen ---------- */
  function renderEinstellungen() {
    const nWinab = S.d.partner.filter(istWinab).length;
    $('#lg-e-kunden-zeile').hidden = !nWinab; $('#lg-e-kunden-text').textContent = `Kundenkonten aus WinAB zeigen (${zahl(nWinab)})`;
    const liste = S.d.partner.filter((p) => $('#lg-e-kunden').checked || !istWinab(p)).sort((a, b) => (a.aktiv === b.aktiv ? 0 : a.aktiv ? -1 : 1) || nachName(a, b));
    $('#lg-e-partner').innerHTML = liste.length ? `<table class="lg-tabelle lg-karten"><thead><tr><th>Name</th><th>Art</th><th>Firma</th><th class="lg-zahl">Frist</th><th>E-Mail</th><th>Lademittel</th><th></th></tr></thead><tbody>
      ${liste.map((p) => `<tr class="lg-klick" data-partner="${esc(p.id)}"><td class="lg-voll"><span class="lg-name">${esc(p.name)}</span>${p.kontoNr || p.kundenNr || p.lieferantNr ? `<span class="lg-sub">${[p.kontoNr ? 'Konto-Nr. ' + esc(p.kontoNr) : '', p.kundenNr ? 'WinAB-Kd. ' + esc(p.kundenNr) : '', p.lieferantNr ? 'WinAB-Lief. ' + esc(p.lieferantNr) : ''].filter(Boolean).join(' · ')}</span>` : ''}</td>
        <td data-label="Art">${esc(S.d.arten[p.art] || p.art)}</td><td data-label="Firma">${esc(S.d.mandanten[p.mandant] || p.mandant)}</td>
        <td class="lg-zahl" data-label="Frist">${p.fristTage ? zahl(p.fristTage) + ' Tage' : '—'}</td><td data-label="E-Mail">${esc(p.email) || '—'}</td>
        <td data-label="Lademittel">${(p.lademittel || []).map((id) => esc(kurz(id))).join(', ')}</td><td>${p.aktiv ? '' : '<span class="lg-chip">inaktiv</span>'}</td></tr>`).join('')}</tbody></table>`
      : '<p class="lg-leerzeile">Noch keine Partner – einzeln anlegen oder das Datenpaket übernehmen.</p>';
    if (!$('#lg-e-lm tr[data-id=""]') && !$$('#lg-e-lm [data-f]').some(lmGeaendert)) zeigeLademittel(S.d.lademittel);   // Lademittel in Arbeit bleiben stehen
  }
  const lmGeaendert = (i) => (i.type === 'checkbox' ? i.checked !== i.defaultChecked : i.value !== i.defaultValue);
  /* Lademittel zeichnen; eigene, noch nicht gespeicherte Eingaben und neue Zeilen bleiben. S.lmStand = Stand, auf dem die Eingaben beruhen */
  function zeigeLademittel(liste) {
    const tb = $('#lg-e-lm'), eigene = $$('tr:not([data-id=""]) [data-f]', tb).filter(lmGeaendert), neu = $$('tr[data-id=""]', tb);
    S.lmStand = liste;
    tb.innerHTML = liste.map((l) => lmZeile(l)).join('');
    eigene.forEach((i) => {
      const f = $(`tr[data-id="${CSS.escape(i.closest('tr').dataset.id)}"] [data-f="${i.dataset.f}"]`, tb);
      if (f) { f.value = i.value; f.checked = i.checked; }
    });
    tb.append(...neu);
  }
  const lmZeile = (l) => `<tr data-id="${esc(l.id || '')}"><td data-label="Bezeichnung"><input class="lg-eingabe" data-f="name" maxlength="40" value="${esc(l.name || '')}" aria-label="Bezeichnung"></td>
    <td data-label="Kurzbez."><input class="lg-eingabe lg-kurz" data-f="kurz" maxlength="8" value="${esc(l.kurz || '')}" aria-label="Kurzbezeichnung"></td>
    <td data-label="WinAB-Nr."><input class="lg-eingabe lg-kurz" data-f="winabNr" inputmode="numeric" maxlength="4" value="${esc(l.winabNr || '')}" aria-label="Nummer in WinAB" placeholder="–"></td>
    <td class="lg-zahl" data-label="Wert je Stück (€)"><input class="lg-eingabe" data-f="wert" inputmode="decimal" maxlength="10" value="${l.wert === null || l.wert === undefined ? '' : esc(Number(l.wert).toFixed(2).replace('.', ','))}" aria-label="Wert je Stück in Euro" placeholder="ohne Wert"></td>
    <td data-label="Aktiv"><input type="checkbox" data-f="aktiv" ${l.aktiv !== false ? 'checked' : ''} aria-label="aktiv"></td></tr>`;
  $('#lg-e-partner-neu').addEventListener('click', () => oeffnePartner(''));
  $('#lg-e-kunden').addEventListener('change', renderEinstellungen);
  $('#lg-e-partner').addEventListener('click', (ev) => { const r = ev.target.closest('[data-partner]'); if (r) oeffnePartner(r.dataset.partner); });
  $('#lg-e-lm-plus').addEventListener('click', () => { $('#lg-e-lm').insertAdjacentHTML('beforeend', lmZeile({ name: '', wert: null, aktiv: true })); $('#lg-e-lm tr:last-child input').focus(); });
  $('#lg-e-lm-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const lademittel = $$('#lg-e-lm tr').map((tr) => ({ ...(tr.dataset.id ? { id: tr.dataset.id } : {}), name: $('[data-f="name"]', tr).value.trim(), kurz: $('[data-f="kurz"]', tr).value.trim(),
      winabNr: $('[data-f="winabNr"]', tr).value.trim(), wert: $('[data-f="wert"]', tr).value.trim(), aktiv: $('[data-f="aktiv"]', tr).checked }))
      .filter((l) => l.id || l.name);
    const d = await senden(ev.target, 'leergut_lademittel_save', { lademittel, vorher: S.lmStand });
    if (d) { $('#lg-e-lm').innerHTML = ''; zeigeLademittel(d.lademittel); toast('Lademittel gespeichert'); await neuLaden(); }
  });

  /* Datenpaket: Datei lesen → Vorschau prüfen → übernehmen */
  $('#lg-e-datei').addEventListener('change', async (ev) => {
    const f = ev.target.files[0], m = $('#lg-e-import-meldung');
    S.paket = null; $('#lg-e-vorschau').innerHTML = ''; $('#lg-e-import-knoepfe').hidden = true; m.textContent = ''; m.className = 'lg-meldung';
    if (!f) return;
    $('#lg-e-dateiname').textContent = f.name;
    if (f.size > 5.5 * 1024 * 1024) { m.textContent = 'Die Datei ist zu groß (höchstens 5,5 MB).'; return; }
    let paket;
    try { paket = JSON.parse(await f.text()); } catch { m.textContent = 'Die Datei ist kein gültiges Datenpaket (JSON).'; return; }
    const r = await api('leergut_import', { paket, vorschau: true });
    ev.target.value = '';
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { m.textContent = fehlerText(r, 'Das Datenpaket konnte nicht geprüft werden'); return; }
    const z = r.data.zahlen, fe = r.data.fehler || [];
    const teile = { partner: 'Partner', bewegungen: 'Bewegungen', abstimmungen: 'Abstimmungen', abschreibungen: 'Abschreibungen', inventur: 'Inventuren', lademittel: 'Lademittel' };
    $('#lg-e-vorschau').innerHTML = `<div class="lg-vorschau">${Object.entries(teile).map(([k, v]) => `<div><b>${zahl(z[k] || 0)}</b><span>${v}</span></div>`).join('')}</div>
      ${fe.length ? `<p class="lg-meldung">${zahl(fe.length)} Fehler – das Paket wird erst übernommen, wenn alle behoben sind:</p><ul class="lg-fehlerliste">${fe.map((x) => `<li>${esc(teile[x.teil] || x.teil)}, Eintrag ${zahl(x.zeile)}: ${esc(x.text)}</li>`).join('')}</ul>` : ''}`;
    if (fe.length) return;
    S.paket = paket;
    $('#lg-e-import-knoepfe').hidden = false;
    $('#lg-e-ersetzen-zeile').hidden = r.data.leer;
    $('#lg-e-ersetzen').checked = false;
    $('#lg-e-uebernehmen').disabled = !r.data.leer;
    m.className = 'lg-meldung ok';
    m.textContent = r.data.leer ? 'Das Paket ist fehlerfrei und kann übernommen werden.' : 'Das Paket ist fehlerfrei. Im Modul sind schon Daten – sie werden beim Übernehmen vollständig ersetzt.';
    if (r.data.abgebrochen) { m.className = 'lg-meldung'; m.textContent = 'Die letzte Übernahme eines Datenpakets wurde abgebrochen, die Daten sind nur teilweise ersetzt. Bitte das Paket erneut übernehmen.'; }
  });
  $('#lg-e-ersetzen').addEventListener('change', (ev) => { $('#lg-e-uebernehmen').disabled = !ev.target.checked; });
  $('#lg-e-uebernehmen').addEventListener('click', async (ev) => {
    if (!S.paket) return;
    const m = $('#lg-e-import-meldung');
    ev.target.disabled = true;
    const r = await api('leergut_import', { paket: S.paket, ersetzen: $('#lg-e-ersetzen').checked });
    ev.target.disabled = false;
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { m.className = 'lg-meldung'; m.textContent = fehlerText(r, 'Übernehmen fehlgeschlagen'); return; }
    S.paket = null; $('#lg-e-import-knoepfe').hidden = true; $('#lg-e-vorschau').innerHTML = ''; $('#lg-e-dateiname').textContent = 'Keine Datei gewählt'; m.textContent = '';
    const z = r.data.zahlen;
    toast(`Übernommen: ${zahl(z.partner)} Partner, ${zahl(z.bewegungen)} Bewegungen, ${zahl(z.abstimmungen)} Abstimmungen`);
    S.kontoId = '';
    await neuLaden();
    zeigeTab('uebersicht');
  });

  /* ---------- WinAB-Bericht „Lademittelbewegungen Kunden“ (.XLS) ----------
     Der Browser liest den Bericht (StockCore, wie die Bestandsliste) und erkennt die Zeilen an ihrem Inhalt, nicht an
     festen Spalten: Kopf je Kunde und Lademittel („Lademittel“, Nr., Name), Bewegungen (Kd.-Nr., Name, Belegnr.,
     Belegart, Datum TTMMJJJJ, Zugang/Abgang, Menge), Summenzeilen, Berichtsdatum und Auswertungszeitraum.
     Übernommen werden Lieferscheine, Gutschriften und Rechnungen. Sammelrechnungen wiederholen die Lieferscheine,
     Offerten bewegen nichts, Karton ist kein Leergut. Den Abgleich (neu, gleich, geändert, ausgeglichen) macht der Server. */
  const WINAB_ARTEN = ['Lieferschein', 'Gutschrift', 'Rechnung'];
  const WINAB_AB_STANDARD = '2026-01-01';   // Kundenkonten aus WinAB beginnen seit 29.10.2026 mit diesem Tag (Bericht 2026)
  const normName = (t) => String(t || '').toLowerCase().replace(/[^a-z0-9äöüß]+/g, '');
  /* Lademittel des Berichts → Modul: zuerst über die WinAB-Nummer (Stammdaten), sonst über den Namen. Inaktive Lademittel
     (z. B. Karton – kein Leergut) und Karton ohne Lademittel im Modul werden nicht übernommen ('-'). */
  function winabLm(name, nr) {
    const perNr = nr !== undefined && nr !== null && nr !== '' ? S.d.lademittel.find((l) => l.winabNr && String(l.winabNr) === String(nr)) : null;
    if (perNr) return perNr.aktiv === false ? '-' : perNr.id;
    const n = normName(name);
    if (n.includes('karton')) return '-';
    const gleich = S.d.lademittel.find((l) => normName(l.name) === n);
    if (gleich) return gleich.id;
    const id = n.startsWith('e2') ? 'e2' : n.startsWith('e1') ? 'e1' : n.startsWith('h1') ? 'h1' : n.includes('europalette') ? 'eu'
      : n.includes('kübel') || n.includes('kuebel') ? 'kuebel' : n.includes('haken') ? 'haken' : '';
    return id && S.d.lademittel.some((l) => l.id === id) ? id : '';
  }
  function winabDatum(v) {
    let j, m, t;
    if (typeof v === 'number' && Number.isInteger(v) && v >= 1010000 && v <= 31129999) { const s = String(v).padStart(8, '0'); [t, m, j] = [s.slice(0, 2), s.slice(2, 4), s.slice(4)]; }
    else { const x = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(String(v ?? '').trim()); if (!x) return ''; [, t, m, j] = x; }
    const d = new Date(Date.UTC(+j, +m - 1, +t));
    return d.getUTCFullYear() === +j && d.getUTCMonth() === +m - 1 && d.getUTCDate() === +t ? d.toISOString().slice(0, 10) : '';
  }
  function leseWinab(sheets, datei) {
    const kunden = new Map(), belege = new Map(), lmNamen = new Map(), fehlerListe = [];
    const daten = new Map();   // je Kunde: erste/letzte Lieferung und letzte Rückgabe laut Bericht – auch aus reinem Tausch
    const info = { zeilen: 0, sammel: 0, karton: 0, andere: {}, unbekannt: {}, ohneBeleg: 0, ohneWirkung: 0, sammelwert: [] };
    let titel = false, stand = '', von = '', bis = '', block = null;
    const fehlerhaft = (i, text) => { if (fehlerListe.length < 20) fehlerListe.push(`Zeile ${i + 1}: ${text}`); };
    for (const sh of sheets) sh.grid.forEach((r, i) => {
      const z = [];
      (r || []).forEach((v) => { if (typeof v === 'string') { v = v.replace(/\s+/g, ' ').trim(); if (v) z.push(v); } else if (typeof v === 'number') z.push(v); });
      if (!z.length) return;
      if (z.includes('Lademittelbewegungen Kunden')) titel = true;
      const dz = z.find((v) => typeof v === 'string' && /^Datum:\s*\d/.test(v));
      if (dz && !stand) stand = winabDatum(dz.replace(/^Datum:\s*/, ''));
      const iA = z.indexOf('Auswertungszeitraum');
      if (iA >= 0) { von = winabDatum(z[iA + 1]); const iB = z.indexOf('bis', iA); bis = iB > 0 ? winabDatum(z[iB + 1]) : ''; return; }
      if (z.includes('Bewegungsart')) return;   // Spaltenkopf
      const iS = z.indexOf('Summe');
      if (iS >= 0 && z[iS + 1] === 'Lademittel') { if (!block && !kunden.size) info.sammelwert.push({ nr: z[iS + 2], wert: typeof z[iS + 3] === 'number' ? z[iS + 3] : 0 }); block = null; return; }
      const iL = z.indexOf('Lademittel'), iK = z.findIndex((v) => typeof v === 'number');
      if (iL > 0 && typeof z[iL + 1] === 'number' && iK >= 0 && iK < iL) {
        const kd = String(z[iK]), name = z.slice(iK + 1, iL).filter((v) => typeof v === 'string').join(' ');
        if (!/^\d{1,12}$/.test(kd)) { fehlerhaft(i, 'Kundennummer nicht lesbar'); block = null; return; }
        lmNamen.set(z[iL + 1], String(z[iL + 2] || ''));
        block = { kd, nr: z[iL + 1], lm: winabLm(z[iL + 2], z[iL + 1]), lmName: String(z[iL + 2] || 'Lademittel ' + z[iL + 1]) };
        if (!kunden.get(kd)) kunden.set(kd, name);
        return;
      }
      const iB = z.findIndex((v) => v === 'Zugang' || v === 'Abgang');
      if (iB < 3) return;   // Hinweise, Seitenköpfe
      info.zeilen++;
      const menge = z[iB + 1], tag = winabDatum(z[iB - 1]), art = String(z[iB - 2]), kd = String(z[iK]);
      if (!block) { fehlerhaft(i, 'Bewegung ohne Kopfzeile „Lademittel“'); return; }
      if (kd !== block.kd) { fehlerhaft(i, `Kundennummer ${kd} passt nicht zur Kopfzeile (${block.kd})`); return; }
      if (typeof menge !== 'number' || !Number.isInteger(menge)) { fehlerhaft(i, 'Menge nicht lesbar'); return; }
      if (!tag) { fehlerhaft(i, 'Datum nicht lesbar'); return; }
      if (/^sammel/i.test(art)) { info.sammel++; return; }
      if (!WINAB_ARTEN.includes(art)) { info.andere[art] = (info.andere[art] || 0) + 1; return; }
      if (block.lm === '-') { info.karton++; return; }
      if (!block.lm) { info.unbekannt[block.lmName] = (info.unbekannt[block.lmName] || 0) + 1; return; }
      const bn = iB - 3 > iK ? z[iB - 3] : '';
      if (bn === '' || typeof bn !== 'number') { info.ohneBeleg++; return; }
      const dt = daten.get(kd) || { ersteLieferung: '', letzteLieferung: '', letzteRueckgabe: '' };
      if (z[iB] === 'Abgang') { if (!dt.ersteLieferung || tag < dt.ersteLieferung) dt.ersteLieferung = tag; if (tag > dt.letzteLieferung) dt.letzteLieferung = tag; }
      else if (tag > dt.letzteRueckgabe) dt.letzteRueckgabe = tag;
      daten.set(kd, dt);
      const key = `${kd}|${art}|${bn}`;
      const b = belege.get(key) || { kd, art, beleg: String(bn), datum: tag, abgang: {}, zugang: {} };
      if (tag < b.datum) b.datum = tag;
      const seite = z[iB] === 'Abgang' ? b.abgang : b.zugang;
      seite[block.lm] = (seite[block.lm] || 0) + Math.abs(menge);
      belege.set(key, b);
    });
    if (!titel) throw new Error('Das ist nicht der WinAB-Bericht „Lademittelbewegungen Kunden“.');
    if (!von || !bis) throw new Error('Der Auswertungszeitraum am Ende des Berichts fehlt – bitte den vollständigen Bericht verwenden.');
    if (fehlerListe.length) throw new Error('Der Bericht hat nicht das erwartete Format. ' + fehlerListe.slice(0, 5).join(' · '));
    if (stand && stand < bis) bis = stand;   // WinAB nennt „bis 31.12.2078“; gebucht ist bis zum Berichtsdatum
    const liste = [];
    for (const b of belege.values()) {
      for (const s of [b.abgang, b.zugang]) for (const k of Object.keys(s)) if (!s[k]) delete s[k];
      if (leerMap(delta(b))) info.ohneWirkung++; else liste.push(b);
    }
    info.sammelwert = info.sammelwert.map((x) => ({ name: lmNamen.get(x.nr) || 'Lademittel ' + x.nr, wert: x.wert }));
    return { bericht: { datei: String(datei || '').slice(0, 120), von, bis, datum: stand }, kunden: [...kunden].map(([nr, name]) => ({ nr, name: name || 'Kunde ' + nr, ...(daten.get(nr) || {}) })), belege: liste, info };
  }
  /* ---------- WinAB-Datei „Lademittelbewegungen komplett“ (.CSV) ----------
     Spalten (Kopfzeile, Semikolon, Windows-1252): Lademittel (Nr.), Datum, Kunde, Lieferant, Menge, Bewegungsart (Abgang/
     Zugang), Belegnummer, Belegart, Bezeichnung. Zeilen mit Kunde sind Kundenbelege (eine zusätzlich genannte Lieferantennummer
     zählt dort nicht), Zeilen nur mit Lieferant sind Lieferantenbelege (z. B. Wareneingänge).
     Je Beleg (Kunde bzw. Lieferant, Belegart, Belegnr.) und Lademittel werden die Mengen mit Vorzeichen summiert –
     Korrekturzeilen mit Minus (WinAB bis 2023) heben sich so auf; was danach auf einer Seite negativ ist, zählt zur anderen.
     Gesendet werden alle Kunden und Lieferanten der Datei (Kunden für Lieferung und Rückgabe), die Kundenbelege mit Wirkung
     auf den Saldo ab „Übernehmen ab“ und die Lieferantenbelege mit Leergut (auch reiner Tausch – ob der WinAB-Tausch beim
     Wareneingang zählt, entscheidet der Server je Konto) ab dem frühesten „WinAB-Belege ab“ der Lieferantenkonten. */
  function csvZeilen(text) {
    const out = [];
    let zeile = [], feld = '', inQ = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (inQ) { if (c === '"') { if (text[i + 1] === '"') { feld += '"'; i++; } else inQ = false; } else feld += c; continue; }
      if (c === '"') inQ = true;
      else if (c === ';') { zeile.push(feld); feld = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; zeile.push(feld); feld = ''; if (zeile.length > 1 || zeile[0] !== '') out.push(zeile); zeile = []; }
      else feld += c;
    }
    if (feld !== '' || zeile.length) { zeile.push(feld); out.push(zeile); }
    return out;
  }
  function leseWinabCsv(buf, datei) {
    let text;
    try { text = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (e) { text = new TextDecoder('windows-1252').decode(buf); }
    const zeilen = csvZeilen(text.replace(/^﻿/, ''));
    const kopf = (zeilen[0] || []).map((v) => normName(v));
    const sp = (n) => kopf.indexOf(n);
    const iL = sp('lademittel'), iD = sp('datum'), iK = sp('kunde'), iF = sp('lieferant'), iM = sp('menge'), iB = sp('bewegungsart'), iN = sp('belegnummer'), iA = sp('belegart'), iX = sp('bezeichnung');
    if ([iL, iD, iK, iF, iM, iB, iN, iA].some((i) => i < 0)) throw new Error('Das ist nicht die WinAB-Datei „Lademittelbewegungen“ – erwartet werden die Spalten Lademittel, Datum, Kunde, Lieferant, Menge, Bewegungsart, Belegnummer und Belegart.');
    const info = { zeilen: 0, sammel: 0, karton: 0, andere: {}, unbekannt: {}, ohneBeleg: 0, ohnePartner: 0, korrektur: 0, ohneWirkung: 0, sammelwert: [] };
    const fehlerListe = [], kunden = new Map(), lieferanten = new Map(), belege = new Map(), lmCache = new Map();
    let dateiVon = '', bis = '';
    const fehlerhaft = (i, t) => { if (fehlerListe.length < 20) fehlerListe.push(`Zeile ${i + 1}: ${t}`); };
    for (let i = 1; i < zeilen.length; i++) {
      const r = zeilen[i];
      if (r.length < kopf.length - 1) { if (r.join('').trim()) fehlerhaft(i, 'zu wenige Spalten'); continue; }
      info.zeilen++;
      const tag = winabDatum(r[iD]), menge = Number(String(r[iM]).trim().replace(/\./g, '').replace(',', '.'));
      const kd = String(r[iK] || '').trim(), lf = String(r[iF] || '').trim(), art = String(r[iA] || '').trim(), ba = String(r[iB] || '').trim(), bn = String(r[iN] || '').trim();
      if (!tag) { fehlerhaft(i, 'Datum nicht lesbar'); continue; }
      if (String(r[iM]).trim() === '' || menge === 0) { info.ohneBeleg++; continue; }
      if (!Number.isInteger(menge)) { fehlerhaft(i, 'Menge nicht lesbar'); continue; }
      if (ba !== 'Abgang' && ba !== 'Zugang') { fehlerhaft(i, 'Bewegungsart weder Abgang noch Zugang'); continue; }
      if ((kd && !/^\d{1,12}$/.test(kd)) || (lf && !/^\d{1,12}$/.test(lf))) { fehlerhaft(i, 'Kunden- oder Lieferantennummer nicht lesbar'); continue; }
      if (!dateiVon || tag < dateiVon) dateiVon = tag;
      if (tag > bis) bis = tag;
      if (/^sammel/i.test(art)) { info.sammel++; continue; }
      if (!WINAB_ARTEN.includes(art)) { info.andere[art || '–'] = (info.andere[art || '–'] || 0) + 1; continue; }
      const nr = String(r[iL] || '').trim(), bez = iX >= 0 ? String(r[iX] || '').trim() : '';
      if (!lmCache.has(nr)) lmCache.set(nr, winabLm(bez, nr));
      const lm = lmCache.get(nr);
      if (lm === '-') { info.karton++; continue; }
      if (!lm) { const n = bez || 'Lademittel ' + nr; info.unbekannt[n] = (info.unbekannt[n] || 0) + 1; continue; }
      if (!kd && !lf) { info.ohnePartner++; continue; }
      if (!bn) { info.ohneBeleg++; continue; }
      if (menge < 0) info.korrektur++;
      if (kd) {   // Kundenbeleg; Lieferung/Rückgabe unten aus den saldierten Belegen
        if (!kunden.has(kd)) kunden.set(kd, { ersteLieferung: '', letzteLieferung: '', letzteRueckgabe: '' });
      } else {
        const x = lieferanten.get(lf) || { ls: new Set() };
        if (art === 'Lieferschein') x.ls.add('L|' + bn);
        lieferanten.set(lf, x);
      }
      const key = kd ? `${kd}|${art}|${bn}` : `L:${lf}|${art}|${bn}`;
      const b = belege.get(key) || { ...(kd ? { kd } : { lf }), art, beleg: bn, datum: tag, netto: {} };
      if (tag < b.datum) b.datum = tag;
      const n = b.netto[lm] || { ab: 0, zu: 0 };
      if (ba === 'Abgang') n.ab += menge; else n.zu += menge;
      b.netto[lm] = n;
      belege.set(key, b);
    }
    if (fehlerListe.length) throw new Error('Die Datei hat nicht das erwartete Format. ' + fehlerListe.slice(0, 5).join(' · '));
    if (!bis) throw new Error('In der Datei stehen keine Lademittelbewegungen.');
    const mitWirkung = [];
    for (const b of belege.values()) {
      const abgang = {}, zugang = {};
      for (const [lm, { ab, zu }] of Object.entries(b.netto)) {   // je Seite ab 0: negative Mengen zählen zur Gegenseite
        const a = Math.max(ab, 0) + Math.max(-zu, 0), z = Math.max(zu, 0) + Math.max(-ab, 0);
        if (a) abgang[lm] = a;
        if (z) zugang[lm] = z;
      }
      const x = { ...(b.kd ? { kd: b.kd } : { lf: b.lf }), art: b.art, beleg: b.beleg, datum: b.datum, abgang, zugang };
      if (b.kd) {   // Lieferung und Rückgabe je Kunde – auch aus reinem Tausch, nicht aus stornierten Zeilen
        const k = kunden.get(b.kd), ab = !leerMap(abgang), zu = !leerMap(zugang);
        if (ab) { if (!k.ersteLieferung || b.datum < k.ersteLieferung) k.ersteLieferung = b.datum; if (b.datum > k.letzteLieferung) k.letzteLieferung = b.datum; }
        if (zu && b.datum > k.letzteRueckgabe) k.letzteRueckgabe = b.datum;
      }
      if (b.kd ? leerMap(delta(x)) : leerMap(abgang) && leerMap(zugang)) info.ohneWirkung++; else mitWirkung.push(x);
    }
    return { quelle: 'csv', datei: String(datei || '').slice(0, 120), dateiVon, bis, kunden, lieferanten, belege: mitWirkung, info };
  }
  /* Was an den Server geht: CSV ab „Übernehmen ab“ (Belege davor nur gezählt), Bericht (.XLS) unverändert */
  function winabAnfrage(w, ab, zuordnung, aeltere = false) {
    if (w.quelle !== 'csv') return { bericht: w.bericht, kunden: w.kunden, belege: w.belege };
    const von = ab < w.dateiVon ? w.dateiVon : ab;
    // Lieferantenbelege der ganzen Datei: ab wann sie je Konto zählen („WinAB-Belege ab“, Ende der Excel-Liste, sonst „von“), entscheidet der Server
    const lfVon = w.dateiVon;
    return { bericht: { datei: w.datei, von, bis: w.bis, datum: w.bis, dateiVon: w.dateiVon, lfVon, quelle: 'csv', aeltereStornieren: !!aeltere },
      kunden: [...w.kunden].map(([nr, k]) => ({ nr, ersteLieferung: k.ersteLieferung, letzteLieferung: k.letzteLieferung, letzteRueckgabe: k.letzteRueckgabe })),
      lieferanten: [...w.lieferanten].map(([nr, x]) => ({ nr, lieferscheine: x.ls.size })),
      belege: w.belege.filter((b) => b.datum >= (b.kd ? von : lfVon)), zuordnung };
  }
  function winabVorher(w, ab) {   // Belege mit Wirkung vor „Übernehmen ab“ (nur CSV): Anzahl und Saldo der Kunden
    const s = {}; let n = 0;
    if (w.quelle === 'csv') for (const b of w.belege) if (b.datum < ab && b.kd) { n++; for (const [k, v] of Object.entries(delta(b))) s[k] = (s[k] || 0) + v; }
    return { n, saldo: s };
  }
  function zeigeWinabVorschau(st, r, abHinweis) {
    const w = st.w, z = r.zahlen, inf = w.info, csv = w.quelle === 'csv';
    const anz = (n, eins, mehr) => (n ? `${zahl(n)} ${n === 1 ? eins : mehr}` : '');
    const weg = [anz(inf.sammel, 'Zeile aus Sammelrechnungen', 'Zeilen aus Sammelrechnungen'), anz(inf.karton, 'Kartonzeile', 'Kartonzeilen'),
      ...Object.entries(inf.andere).map(([a, n]) => `${zahl(n)} × ${a}`), anz(inf.ohneBeleg, 'Zeile ohne Belegnr. oder Menge', 'Zeilen ohne Belegnr. oder Menge'),
      anz(inf.ohnePartner, 'Zeile ohne Kunde und Lieferant', 'Zeilen ohne Kunde und Lieferant'),
      anz(inf.ohneWirkung, 'Beleg ohne Wirkung', 'Belege ohne Wirkung') + (inf.ohneWirkung ? ' (gleich viel abgegeben wie zurückgenommen)' : '')].filter(Boolean);
    const unb = Object.entries(inf.unbekannt);
    const req = winabAnfrage(w, st.ab, st.zuordnung, st.aeltere);
    const kacheln = [['kunden', req.kunden.length, csv ? 'Kunden in der Datei' : 'Kunden im Bericht'], ['belege', req.belege.length, 'Belege zum Abgleich'],
      ['neuKd', z.kunden, 'Neue Kundenkonten'], ['neu', z.neu, 'Neue Belege'], ['gleich', z.gleich, 'Unverändert'], ['geaendert', z.geaendert, 'Geändert'], ['ausgeglichen', z.ausgeglichen, 'Ausgeglichen']];
    const vorher = winabVorher(w, req.bericht.von);
    const lief = r.lieferanten || [];
    const partnerWahl = S.d.partner.filter((p) => p.art !== 'kunde' && !p.lieferantNr && !(p.lieferantNrWeitere || []).length).sort(nachName);
    const zuordnungZeile = (x) => {
      const kopf = `<td data-label="Lieferanten-Nr."><b>${esc(x.nr)}</b>${x.name ? `<span class="lg-sub">${esc(x.name)}</span>` : ''}</td>
        <td data-label="Versandart">${x.versandart ? esc(x.versandart) : '<span class="lg-hilfe">—</span>'}</td>
        <td class="lg-zahl" data-label="Lieferscheine mit Leergut">${zahl(x.lieferscheine)}</td><td class="lg-zahl" data-label="Belege mit Wirkung">${x.belege ? zahl(x.belege) : '—'}</td>`;
      const wahl = st.zuordnung[x.nr] || '';
      if (x.partner && !wahl) return `<tr data-lf-zeile="${esc(x.nr)}">${kopf}<td data-label="Konto">${esc(x.partner.name)}</td></tr>`;
      const vor = x.vorschlag ? partnerWahl.find((p) => p.id === x.vorschlag) : null;   // Name passt zum Lieferantenstamm
      return `<tr data-lf-zeile="${esc(x.nr)}">${kopf}<td data-label="Konto"><select class="lg-eingabe" data-lf="${esc(x.nr)}" aria-label="Konto für WinAB-Nr. ${esc(x.nr)}">
        <option value="">nicht übernehmen</option>${vor ? `<option value="${esc(vor.id)}"${wahl === vor.id ? ' selected' : ''}>${esc(vor.name)} (Vorschlag)</option>` : ''}<option value="neu"${wahl === 'neu' ? ' selected' : ''}>Neues Konto anlegen${x.name ? ` („${esc(x.name)}“)` : ''}</option>
        ${partnerWahl.filter((p) => p !== vor).map((p) => `<option value="${esc(p.id)}"${wahl === p.id ? ' selected' : ''}>${esc(p.name)}</option>`).join('')}</select>
        ${x.belege && !wahl ? `<span class="lg-sub">${mengen(x.saldo, { leer: '' })} – nicht gebucht</span>` : ''}</td></tr>`;
    };
    $('#lg-w-vorschau').innerHTML = `${csv ? `<div class="lg-w-ab"><label>Übernehmen ab<input type="date" class="lg-eingabe" id="lg-w-ab" min="${esc(w.dateiVon)}" max="${esc(w.bis)}" value="${esc(req.bericht.von)}"></label>
        <span class="lg-hilfe">Datei vom ${esc(datum(w.dateiVon))} bis ${esc(datum(w.bis))}. Salden der Konten beginnen mit diesem Tag; Lieferung und Rückgabe je Kunde gelten aus der ganzen Datei. Konten mit Excel-Liste beginnen nach deren letzter Buchung, Konten mit „WinAB-Belege ab“ an diesem Tag.</span></div>
        ${abHinweis ? `<p class="lg-meldung" id="lg-w-ab-meldung" role="alert">${esc(abHinweis)}</p>` : ''}
        <label class="lg-check lg-w-aeltere"><input type="checkbox" id="lg-w-aeltere"${st.aeltere ? ' checked' : ''}> Schon gebuchte WinAB-Belege vor „Übernehmen ab“ stornieren (Konten ohne Excel-Liste und ohne eigenes „WinAB-Belege ab“)</label>` : ''}
      <div class="lg-vorschau">${kacheln.map(([k, n, t]) => `<div data-z="${k}"><b>${zahl(n)}</b><span>${t}</span></div>`).join('')}</div>
      <p class="lg-hinweis">${csv ? `WinAB-Datei bis ${esc(datum(w.bis))}` : `Bericht vom ${esc(datum(w.bericht.datum || w.bericht.bis))}`} · übernommen wird der Zeitraum ${esc(datum(req.bericht.von))} bis ${esc(datum(req.bericht.bis))}.${weg.length ? ' Weggelassen: ' + esc(weg.join(', ')) + '.' : ''}${inf.korrektur ? ` ${esc(anz(inf.korrektur, 'Korrekturzeile', 'Korrekturzeilen'))} mit Minus verrechnet.` : ''}</p>
      ${vorher.n ? `<p class="lg-hinweis" id="lg-w-vorher">Vor dem ${esc(datum(req.bericht.von))}: ${anz(vorher.n, 'Kundenbeleg', 'Kundenbelege')} mit Wirkung (${mengen(vorher.saldo, { leer: 'ausgeglichen' })}) – nicht übernommen. Für die ganze Geschichte „Übernehmen ab“ auf den ${esc(datum(w.dateiVon))} setzen.</p>` : ''}
      ${unb.length ? `<p class="lg-meldung">Nicht übernommen, weil das Lademittel im Modul fehlt: ${esc(unb.map(([n, c]) => `${n} (${zahl(c)} Zeilen)`).join(', '))}. Unter „Lademittel“ anlegen und die Datei erneut wählen.</p>` : ''}
      ${z.vorBeginnStorniert ? `<p class="lg-meldung" id="lg-w-vorbeginn">${zahl(z.vorBeginnStorniert)} schon ${z.vorBeginnStorniert === 1 ? 'gebuchter WinAB-Beleg liegt' : 'gebuchte WinAB-Belege liegen'} vor dem Beginn ${z.vorBeginnStorniert === 1 ? 'seines' : 'ihres'} Kontos (Ende der Excel-Liste, „WinAB-Belege ab“${st.aeltere ? ' bzw. „Übernehmen ab“' : ''}) und ${z.vorBeginnStorniert === 1 ? 'wird' : 'werden'} storniert.</p>` : ''}
      ${z.geaendert || z.ausgeglichen ? `<p class="lg-meldung">${zahl(z.geaendert + z.ausgeglichen)} schon übernommene Belege werden storniert${z.geaendert ? ' und neu gebucht' : ''}, weil WinAB sie geändert hat oder sie nicht mehr in der Datei stehen. Die Datei deshalb immer für alle Lademittel ziehen.</p>` : ''}
      ${z.daten ? `<p class="lg-hinweis">Letzte Lieferung und Rückgabe laut WinAB (auch aus reinem Tausch) für ${zahl(z.daten)} ${z.daten === 1 ? 'Kundenkonto' : 'Kundenkonten'} aktualisiert.</p>` : ''}
      <p class="lg-wsumme">Saldo aller Kundenkonten aus WinAB danach (${zahl(z.konten)} mit Saldo): ${mengen(r.summe, { leer: 'ausgeglichen' })}</p>
      ${excelAbgleich(z, r.abweichend || [])}
      ${stornierteBelege(z, r.storniert || [])}
      ${lief.length ? `<h3 class="lg-w-titel">Lieferanten aus WinAB</h3>
        <p class="lg-hilfe">Lieferantenbelege (Zeilen ohne Kunde, z. B. Wareneingänge) werden nur auf zugeordnete Konten gebucht. Die Nummer bleibt am Konto – künftige Dateien ordnen von selbst zu. Namen und Versandart aus Verwaltung → Stammdaten → Lieferanten. Beim Wareneingang zählt der Zugang: WinAB bucht dort fast immer einen Tausch, die Warenannahme tauscht aber nicht (am Konto änderbar: „Tausch laut WinAB zählt“).</p>
        ${z.tausch ? `<p class="lg-hinweis" id="lg-w-tausch">${zahl(z.tausch)} ${z.tausch === 1 ? 'Wareneingang' : 'Wareneingänge'} mit Tausch laut WinAB – gezählt wird der Zugang.</p>` : ''}
        ${z.vorStart ? `<p class="lg-hinweis">${zahl(z.vorStart)} ${z.vorStart === 1 ? 'Beleg liegt' : 'Belege liegen'} vor dem Beginn ${z.vorStart === 1 ? 'seines' : 'ihres'} Kontos („WinAB-Belege ab“, Ende der Excel-Liste bzw. „Übernehmen ab“) – nicht gebucht.</p>` : ''}
        <div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="lg-w-lief"><thead><tr><th>Lieferant</th><th>Versandart</th><th class="lg-zahl">Lieferscheine mit Leergut (Datei)</th><th class="lg-zahl">Belege mit Wirkung</th><th>Konto</th></tr></thead>
        <tbody>${lief.map(zuordnungZeile).join('')}</tbody></table></div>
        ${z.ohneKonto ? `<p class="lg-meldung">${zahl(z.ohneKonto)} ${z.ohneKonto === 1 ? 'Lieferantenbeleg wird' : 'Lieferantenbelege werden'} nicht gebucht, weil kein Konto zugeordnet ist.</p>` : ''}
        ${leerMap(r.summeLieferanten) ? '' : `<p class="lg-wsumme">Saldo der zugeordneten Lieferantenkonten danach: ${mengen(r.summeLieferanten)}</p>`}` : ''}
      ${inf.sammelwert.length ? `<p class="lg-hinweis">Nur zur Information – Gesamtwert oben im WinAB-Bericht (WinAB-Vorzeichen, Minus = mehr an Kunden abgegeben als zurückgenommen): ${esc(inf.sammelwert.map((x) => `${x.name} ${vz(x.wert)}`).join(' · '))}</p>` : ''}`;
  }
  /* Abgleich mit der Excel-Liste: bis zur letzten Excel-Buchung eines Kontos gilt die Excel-Liste. WinAB-Belege, die dort schon
     stehen, werden nicht doppelt gebucht (früher doppelt gebuchte storniert); am selben Tag mit anderer Menge: nicht gebucht, zum Prüfen gelistet */
  function excelAbgleich(z, abw) {
    if (!z.inExcel && !z.abweichend && !z.nurWinab) return '';
    return `<h3 class="lg-w-titel">Abgleich mit der Excel-Liste</h3>
      <p class="lg-hilfe">Konten, deren „WinAB-Belege ab“ vor dem Ende ihrer Excel-Liste liegt: WinAB-Belege aus dieser Zeit werden nur gebucht, wenn sie in der Excel-Liste fehlen.</p>
      <ul class="lg-w-excel" id="lg-w-excel">
        ${z.inExcel ? `<li><b>${zahl(z.inExcel)}</b> ${z.inExcel === 1 ? 'Beleg steht' : 'Belege stehen'} schon in der Excel-Liste (gleiche Menge, höchstens 3 Tage auseinander) – nicht doppelt gebucht.</li>` : ''}
        ${z.doppeltStorniert ? `<li><b>${zahl(z.doppeltStorniert)}</b> früher doppelt ${z.doppeltStorniert === 1 ? 'gebuchter Beleg wird' : 'gebuchte Belege werden'} storniert.</li>` : ''}
        ${z.nurWinab ? `<li><b>${zahl(z.nurWinab)}</b> ${z.nurWinab === 1 ? 'Beleg fehlt' : 'Belege fehlen'} in der Excel-Liste – ${z.nurWinab === 1 ? 'wird' : 'werden'} gebucht („fehlt in der Excel-Liste“).</li>` : ''}
        ${z.abweichend ? `<li><b>${zahl(z.abweichend)}</b> ${z.abweichend === 1 ? 'Beleg weicht' : 'Belege weichen'} am selben Tag von der Excel-Liste ab – nicht gebucht, bitte prüfen (Unterschied bei Bedarf als Korrektur buchen):</li>` : ''}
      </ul>
      ${abw.length ? `<div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="lg-w-abweichend"><thead><tr><th>Konto</th><th>Datum</th><th>WinAB-Beleg</th><th>laut WinAB</th><th>laut Excel-Liste</th></tr></thead>
        <tbody>${abw.map((x) => `<tr><td data-label="Konto">${esc(x.name)}</td><td data-label="Datum">${esc(datum(x.datum))}</td><td data-label="WinAB-Beleg">${esc(x.beleg)}</td>
          <td data-label="laut WinAB">${mengen(x.winab, { leer: '0' })}</td><td data-label="laut Excel-Liste">${mengen(x.excel, { leer: '0' })}${x.excelBeleg ? `<span class="lg-sub">${esc(x.excelBeleg)}</span>` : ''}</td></tr>`).join('')}</tbody></table></div>` : ''}`;
  }
  /* Von Hand stornierte WinAB-Belege: bleiben storniert, auch wenn sie weiter in der Datei stehen */
  function stornierteBelege(z, liste) {
    if (!z.storniert) return '';
    return `<h3 class="lg-w-titel">Von Hand storniert</h3>
      <p class="lg-hilfe">${zahl(z.storniert)} ${z.storniert === 1 ? 'Beleg der Datei ist' : 'Belege der Datei sind'} am Konto von Hand storniert und ${z.storniert === 1 ? 'wird' : 'werden'} nicht wieder gebucht.</p>
      <div class="lg-tabelle-wrap"><table class="lg-tabelle lg-karten" id="lg-w-storniert"><thead><tr><th>Konto</th><th>Datum</th><th>WinAB-Beleg</th><th>laut WinAB</th><th>storniert</th></tr></thead>
        <tbody>${liste.map((x) => `<tr><td data-label="Konto">${esc(x.name)}</td><td data-label="Datum">${esc(datum(x.datum))}</td><td data-label="WinAB-Beleg">${esc(x.beleg)}</td>
          <td data-label="laut WinAB">${mengen(x.winab, { leer: '0' })}</td><td data-label="storniert">${mengen(x.gebucht, { leer: '0' })}<span class="lg-sub">${esc(x.grund)}</span></td></tr>`).join('')}</tbody></table></div>`;
  }
  /* Vorschau beim Server anfragen (Abgleich ohne Speichern) – nach Dateiwahl, „Übernehmen ab“ und Zuordnung. Es zählt nur die
     letzte Anfrage; solange ein Datum getippt wird, zeichnet keine Antwort das Feld neu (das Verlassen des Feldes prüft wieder) */
  async function winabPruefen(fokus, abHinweis = '') {
    const st = S.winabStand, m = $('#lg-w-meldung');
    if (!st) return;
    const nr = st.nr = (st.nr || 0) + 1;
    $('#lg-w-knoepfe').hidden = true;
    m.className = 'lg-meldung ok'; m.textContent = 'Abgleich wird geprüft …';
    const r = await api('leergut_winab_import', { ...winabAnfrage(st.w, st.ab, st.zuordnung, st.aeltere), vorschau: true });
    if (S.winabStand !== st || st.nr !== nr || st.tippt) return;
    if (r.status === 401) { zeigeAnmeldung(); return; }
    m.className = 'lg-meldung'; m.textContent = '';
    if (r.status !== 200 || !r.data.ok) { m.textContent = fehlerText(r, 'Die Datei konnte nicht geprüft werden'); return; }
    if ((r.data.fehler || []).length) {
      $('#lg-w-vorschau').innerHTML = `<p class="lg-meldung">${zahl(r.data.fehler.length)} Fehler – nichts übernommen:</p><ul class="lg-fehlerliste">${r.data.fehler.map((x) => `<li>Beleg ${zahl(x.zeile)}: ${esc(x.text)}</li>`).join('')}</ul>`;
      return;
    }
    zeigeWinabVorschau(st, r.data, abHinweis);
    if (fokus) $(fokus)?.focus();
    const z = r.data.zahlen;
    if (!z.kunden && !z.lieferantenNeu && !z.neu && !z.geaendert && !z.ausgeglichen && !z.doppeltStorniert && !z.vorBeginnStorniert && !z.daten && !Object.keys(st.zuordnung).length) {
      m.className = 'lg-meldung ok'; m.textContent = 'Alles schon übernommen – es gibt nichts Neues.'; return;
    }
    $('#lg-w-knoepfe').hidden = false;
  }
  /* „Übernehmen ab“: beim Tippen meldet der Browser nach jeder Ziffer eine Änderung – geprüft wird erst mit Enter oder beim Verlassen des Feldes.
     Ein Tag außerhalb der Datei gilt nicht („26“ ist das Jahr 0026 und hieße sonst: alles ab Dateibeginn buchen) */
  function winabAb(fokus) {
    const st = S.winabStand, f = $('#lg-w-ab');
    st.tippt = false;
    if (f.value && f.validity.valid) { st.ab = f.value; winabPruefen(fokus); return; }
    f.value = st.ab;
    winabPruefen(fokus, `Datum nicht übernommen, es bleibt beim ${datum(st.ab)}. Möglich ist ${datum(st.w.dateiVon)} bis ${datum(st.w.bis)}, das Jahr bitte vierstellig eingeben.`);
  }
  $('#lg-w-vorschau').addEventListener('keydown', (ev) => {
    if (ev.target.id !== 'lg-w-ab' || !S.winabStand) return;
    if (ev.key !== 'Enter') { if (/^(\d|Arrow(Up|Down)|Backspace|Delete)$/.test(ev.key)) S.winabStand.tippt = true; } else if (S.winabStand.tippt) winabAb('#lg-w-ab');
  });
  $('#lg-w-vorschau').addEventListener('focusout', (ev) => { if (ev.target.id === 'lg-w-ab' && S.winabStand && S.winabStand.tippt) winabAb(); });
  $('#lg-w-vorschau').addEventListener('change', (ev) => {
    const st = S.winabStand;
    if (!st) return;
    if (ev.target.id === 'lg-w-ab') { if (!st.tippt) winabAb('#lg-w-ab'); return; }   // im Kalender gewählt
    if (ev.target.id === 'lg-w-aeltere') { st.aeltere = ev.target.checked; winabPruefen('#lg-w-aeltere'); return; }
    const lf = ev.target.dataset.lf;
    if (lf === undefined) return;
    if (ev.target.value) st.zuordnung[lf] = ev.target.value; else delete st.zuordnung[lf];
    winabPruefen(`#lg-w-vorschau [data-lf="${lf}"]`);
  });
  $('#lg-w-datei').addEventListener('change', async (ev) => {
    const f = ev.target.files[0], m = $('#lg-w-meldung'), lauf = S.winabLauf = {};
    S.winabStand = null; $('#lg-w-vorschau').innerHTML = ''; $('#lg-w-knoepfe').hidden = true; m.textContent = ''; m.className = 'lg-meldung';
    if (!f) return;
    $('#lg-w-dateiname').textContent = f.name;
    ev.target.value = '';
    if (f.size > 150 * 1024 * 1024) { m.textContent = 'Die Datei ist zu groß (höchstens 150 MB).'; return; }
    let w;
    try {
      const b = new Uint8Array(await f.arrayBuffer());
      if (b[0] === 0x50 && b[1] === 0x4b) throw new Error('Bitte die Datei so verwenden, wie WinAB sie speichert (.CSV oder .XLS) – .xlsx wird hier nicht gelesen.');
      const anfang = new TextDecoder('latin1').decode(b.subarray(0, 300)).replace(/^\u00ef\u00bb\u00bf/, '');
      const istXls = !(/^"?[A-Za-zÄÖÜäöü]/.test(anfang) && anfang.split(/\r?\n/)[0].includes(';'));   // sonst altes Excel-Format (Bericht „… Kunden“)
      if (istXls) { if (f.size > 40 * 1024 * 1024) throw new Error('Der Bericht ist zu groß (höchstens 40 MB).'); w = leseWinab(await window.StockCore.readStockWorkbook(b.buffer), f.name); w.quelle = 'xls'; }
      else w = leseWinabCsv(b, f.name);
    } catch (e) { if (S.winabLauf === lauf) m.textContent = e && e.message ? e.message : 'Die Datei konnte nicht gelesen werden.'; return; }
    if (S.winabLauf !== lauf) return;   // inzwischen andere Datei gewählt
    if (!w.belege.length && !(w.quelle === 'csv' ? w.kunden.size : w.kunden.length)) { m.textContent = 'In der Datei stehen keine Lademittelbewegungen.'; return; }
    const ab = w.quelle === 'csv' ? (WINAB_AB_STANDARD < w.dateiVon || WINAB_AB_STANDARD > w.bis ? w.dateiVon : WINAB_AB_STANDARD) : '';
    S.winabStand = { w, ab, zuordnung: {} };
    await winabPruefen();
  });
  // Drücken der Maustaste verlässt das Datumsfeld und prüft neu – der Klick gilt nur der Vorschau, die beim Drücken zu sehen war
  let gedrueckt = 0;
  $('#lg-w-uebernehmen').addEventListener('mousedown', () => { gedrueckt = S.winabStand?.nr; });
  $('#lg-w-uebernehmen').addEventListener('click', async (ev) => {
    const st = S.winabStand, m = $('#lg-w-meldung');
    if (!st || (ev.detail && gedrueckt !== st.nr)) return;   // detail 0: Tastatur
    ev.target.disabled = true;
    const r = await api('leergut_winab_import', winabAnfrage(st.w, st.ab, st.zuordnung, st.aeltere));
    ev.target.disabled = false;
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { m.className = 'lg-meldung'; m.textContent = fehlerText(r, 'Übernehmen fehlgeschlagen'); return; }
    S.winabStand = null; $('#lg-w-knoepfe').hidden = true; $('#lg-w-vorschau').innerHTML = ''; $('#lg-w-dateiname').textContent = 'Keine Datei gewählt';
    const z = r.data.zahlen;
    m.className = 'lg-meldung ok';
    m.textContent = `Übernommen: ${zahl(z.kunden)} neue Kundenkonten${z.lieferantenNeu ? `, ${zahl(z.lieferantenNeu)} ${z.lieferantenNeu === 1 ? 'neues Lieferantenkonto' : 'neue Lieferantenkonten'}` : ''}, ${zahl(z.neu)} neue Belege, ${zahl(z.geaendert)} geändert, ${zahl(z.ausgeglichen)} ausgeglichen${z.doppeltStorniert ? `, ${zahl(z.doppeltStorniert)} doppelte storniert` : ''}${z.vorBeginnStorniert ? `, ${zahl(z.vorBeginnStorniert)} vor dem Beginn des Kontos storniert` : ''}.`;
    toast('WinAB-Lademittelbewegungen übernommen');
    await neuLaden();
  });

  /* ---------- Eingabemasken: gemeinsame Hilfen ---------- */
  $$('.lg-dialog').forEach((dlg) => dlg.addEventListener('click', (ev) => { if (ev.target.closest('[data-schliessen]')) dlg.close(); }));
  function oeffne(dlg) { $$('.lg-meldung', dlg).forEach((m) => { m.textContent = ''; }); $$('[aria-invalid]', dlg).forEach((x) => x.removeAttribute('aria-invalid')); dlg.showModal(); }
  async function senden(form, action, body) {
    const knopf = form.querySelector('[type="submit"]'), m = form.querySelector('.lg-meldung');
    m.textContent = ''; m.className = 'lg-meldung';
    knopf.disabled = true;
    const r = await api(action, body);
    knopf.disabled = false;
    if (r.status === 200 && r.data.ok) return r.data;
    if (r.status === 401) { zeigeAnmeldung(); return null; }
    m.textContent = fehlerText(r, 'Speichern fehlgeschlagen');
    if (r.status === 409 && r.data.code === 'konflikt') await neuLaden();
    if (r.data.lademittel) zeigeLademittel(r.data.lademittel);   // von jemand anderem geändert: neuer Stand mit den eigenen Eingaben
    return null;
  }
  /* Mengen aus Eingaben mit data-lm (und optional data-seite) einsammeln; ungültige markieren */
  function sammle(inputs, negativ) {
    const m = {}; let ok = true;
    inputs.forEach((x) => {
      const n = ganz(x.value);
      const falsch = Number.isNaN(n) || (!negativ && n < 0);
      if (falsch) x.setAttribute('aria-invalid', 'true'); else x.removeAttribute('aria-invalid');
      if (falsch) ok = false; else if (n) m[x.dataset.lm] = (m[x.dataset.lm] || 0) + n;
    });
    return ok ? m : null;
  }
  const partnerOptionen = (auswahl, nurAktiv) => [...S.d.partner].filter((p) => !nurAktiv || p.aktiv || p.id === auswahl).sort((a, b) => (a.aktiv === b.aktiv ? 0 : a.aktiv ? -1 : 1) || nachName(a, b))
    .map((p) => `<option value="${esc(p.id)}"${p.id === auswahl ? ' selected' : ''}>${esc(p.name)}${p.aktiv ? '' : ' (inaktiv)'}</option>`).join('');
  const aktiveLm = () => S.d.lademittel.filter((l) => l.aktiv !== false).map((l) => l.id);
  const optionen = (liste, wahl) => Object.entries(liste).map(([k, v]) => `<option value="${esc(k)}"${k === wahl ? ' selected' : ''}>${esc(v)}</option>`).join('');
  function nachSpeichern(text, partner) {
    toast(text);
    neuLaden().then(() => { if (partner && S.tab === 'konten') zeigeKonto(partner, false); });
  }

  /* ---------- Bewegung buchen ---------- */
  function oeffneBewegung(partner) {
    const sel = $('#bw-partner');
    const wahl = partner && S.pmap.get(partner)?.aktiv ? partner : (S.tab === 'konten' && S.pmap.get(S.kontoId)?.aktiv ? S.kontoId : '');
    sel.innerHTML = (wahl ? '' : '<option value="">Partner wählen …</option>') + partnerOptionen(wahl, true);
    $('#bw-datum').value = S.d.heute; $('#bw-typ').innerHTML = optionen(S.d.typen, 'bewegung');
    $('#bw-beleg').value = ''; $('#bw-text').value = ''; $('#bw-alle').checked = false; $('#bw-mengen').innerHTML = '';
    bwZeilen();
    oeffne($('#dlg-bewegung'));
    (wahl ? $('#bw-datum') : sel).focus();
  }
  function bwZeilen() {
    const p = S.pmap.get($('#bw-partner').value);
    const alt = {}; $$('#bw-mengen input').forEach((x) => { if (x.value) alt[x.dataset.seite + x.dataset.lm] = x.value; });
    let ids = $('#bw-alle').checked || !p ? aktiveLm() : kontoLms(p, []).filter((id) => aktiveLm().includes(id) || obj(S.kmap.get(p.id)?.saldo)[id]);
    if (!ids.length) ids = aktiveLm();
    $('#bw-mengen').innerHTML = ids.map((id) => `<tr><td class="lg-voll lg-name">${esc(lm(id).name)}</td>
      <td class="lg-zahl" data-label="Abgang"><input class="lg-eingabe" data-lm="${esc(id)}" data-seite="a" inputmode="numeric" maxlength="9" value="${esc(alt['a' + id] || '')}" aria-label="Abgang ${esc(lm(id).name)}"></td>
      <td class="lg-zahl" data-label="Zugang"><input class="lg-eingabe" data-lm="${esc(id)}" data-seite="z" inputmode="numeric" maxlength="9" value="${esc(alt['z' + id] || '')}" aria-label="Zugang ${esc(lm(id).name)}"></td>
      <td class="lg-zahl" data-label="Saldo danach" data-danach="${esc(id)}"></td></tr>`).join('');
    bwDanach();
  }
  function bwDanach() {
    const s = obj(S.kmap.get($('#bw-partner').value)?.saldo);
    $$('#bw-mengen [data-danach]').forEach((td) => {
      const id = td.dataset.danach;
      const a = ganz($(`#bw-mengen [data-seite="a"][data-lm="${CSS.escape(id)}"]`).value), z = ganz($(`#bw-mengen [data-seite="z"][data-lm="${CSS.escape(id)}"]`).value);
      td.innerHTML = Number.isNaN(a) || Number.isNaN(z) ? '<span class="lg-null">?</span>' : vzHtml((s[id] || 0) + a - z);
    });
  }
  $('#bw-partner').addEventListener('change', bwZeilen);
  $('#bw-alle').addEventListener('change', bwZeilen);
  $('#bw-mengen').addEventListener('input', bwDanach);
  $('#lg-neu-bewegung').addEventListener('click', () => oeffneBewegung(''));
  $('#bw-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const m = $('#bw-meldung');
    const abgang = sammle($$('#bw-mengen [data-seite="a"]'), false), zugang = sammle($$('#bw-mengen [data-seite="z"]'), false);
    if (!$('#bw-partner').value) { m.textContent = 'Bitte einen Partner wählen.'; return; }
    if (!abgang || !zugang) { m.textContent = 'Bitte nur ganze Stückzahlen ohne Vorzeichen eintragen.'; return; }
    if (leerMap(abgang) && leerMap(zugang)) { m.textContent = 'Bitte mindestens eine Menge bei Abgang oder Zugang eintragen.'; return; }
    const partner = $('#bw-partner').value;
    const d = await senden(ev.target, 'leergut_bewegung_save', { partner, datum: $('#bw-datum').value, typ: $('#bw-typ').value, beleg: $('#bw-beleg').value, text: $('#bw-text').value, abgang, zugang });
    if (!d) return;
    $('#dlg-bewegung').close();
    nachSpeichern('Bewegung gebucht – ' + partnerName(partner), partner);
  });

  /* ---------- Stornieren ---------- */
  function oeffneStorno(id) {
    const b = (S.konto[S.kontoId]?.bewegungen || []).find((x) => x.id === id);
    if (!b) return;
    S.edit.storno = b;
    $('#st-text').innerHTML = `${esc(partnerName(b.partner))}, ${esc(datum(b.datum))} (${esc(S.d.typen[b.typ] || b.typ)})${b.beleg ? ', Beleg ' + esc(b.beleg) : ''}: ${mengen(delta(b))}`;
    $('#st-grund').value = '';
    oeffne($('#dlg-storno')); $('#st-grund').focus();
  }
  $('#st-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (!$('#st-grund').value.trim()) { $('#st-meldung').textContent = 'Bitte einen Grund angeben.'; return; }
    const b = S.edit.storno;
    const d = await senden(ev.target, 'leergut_bewegung_storno', { id: b.id, grund: $('#st-grund').value });
    if (!d) return;
    $('#dlg-storno').close();
    nachSpeichern('Bewegung storniert', b.partner);
  });

  /* ---------- Auszug (Abstimmung) erfassen / bearbeiten ---------- */
  async function oeffneAuszug({ id = '', partner = '' }) {
    const a = id ? S.d.abstimmungen.find((x) => x.id === id) : null;
    if (id && !a) return;
    const nurLesen = !darf('bearbeiten');
    S.edit.auszug = a;
    const wahl = a ? a.partner : (partner || (S.tab === 'konten' ? S.kontoId : ''));
    $('#az-titel').textContent = a ? `Auszug ${partnerName(a.partner)} zum ${datum(a.stichtag)}` : 'Auszug erfassen';
    $('#az-partner').innerHTML = (wahl ? '' : '<option value="">Partner wählen …</option>') + partnerOptionen(wahl, !a);
    $('#az-partner').disabled = !!a;
    $('#az-stichtag').value = a ? a.stichtag : S.d.heute;
    $('#az-eingang').value = a ? a.eingang : S.d.heute;
    $('#az-frist').value = a ? a.fristBis : '';
    $('#az-status').innerHTML = optionen(S.d.abstStatus, a ? a.status : 'offen');
    $('#az-quelle').value = a ? a.quelle : ''; $('#az-notiz').value = a ? a.notiz : '';
    $('#az-verlauf').innerHTML = a ? [...(a.verlauf || [])].reverse().map((v) => `<li>${esc(zeitpunkt(v.t))} · ${esc(v.von)}: ${esc(v.was)}</li>`).join('')
      + (a.herkunft === 'import' ? '<li>aus der bisherigen Excel-Liste übernommen</li>' : '') : '';
    $$('#az-form input, #az-form select, #az-form textarea').forEach((x) => { if (x.id !== 'az-partner') x.disabled = nurLesen; });
    $('#az-form [type="submit"]').hidden = nurLesen; $('#az-umkehren').hidden = nurLesen;
    await azZeilen(a ? obj(a.saldo) : {});
    oeffne($('#dlg-auszug'));
  }
  async function azZeilen(werte) {
    const pid = $('#az-partner').value, p = S.pmap.get(pid);
    const alt = {}; $$('#az-mengen input').forEach((x) => { if (x.value) alt[x.dataset.lm] = x.value; });
    const quelle = werte || alt;
    const ids = new Set(p ? kontoLms(p, []) : ['e2', 'h1']); Object.keys(quelle).forEach((k) => ids.add(k));
    $('#az-mengen').innerHTML = sortiertLm(ids).map((id) => `<tr><td class="lg-voll lg-name">${esc(lm(id).name)}</td>
      <td class="lg-zahl" data-label="Laut Partner"><input class="lg-eingabe" data-lm="${esc(id)}" inputmode="text" maxlength="10" value="${esc(werte ? (werte[id] ? String(werte[id]) : '') : (alt[id] || ''))}" aria-label="Saldo laut Partner ${esc(lm(id).name)}" placeholder="0"></td>
      <td class="lg-zahl" data-label="Unser Saldo" data-eigen="${esc(id)}"></td><td class="lg-zahl" data-label="Differenz" data-diff="${esc(id)}"></td></tr>`).join('');
    if (p) await kontoLaden(pid);
    azRechnen();
  }
  function azRechnen() {
    const pid = $('#az-partner').value, k = S.konto[pid];
    const eigen = k ? saldoBis(k.bewegungen, $('#az-stichtag').value) : {};
    $$('#az-mengen [data-eigen]').forEach((td) => {
      const id = td.dataset.eigen, n = ganz($(`#az-mengen input[data-lm="${CSS.escape(id)}"]`).value), e = eigen[id] || 0;
      td.innerHTML = k ? vzHtml(e) : '<span class="lg-null">—</span>';
      const diff = $(`#az-mengen [data-diff="${CSS.escape(id)}"]`);
      diff.innerHTML = Number.isNaN(n) ? '<span class="lg-null">?</span>' : !k ? '' : n - e ? vzHtml(n - e) : '<span class="lg-chip gruen">keine</span>';
    });
    const p = S.pmap.get(pid), ein = $('#az-eingang').value;
    $('#az-frist-hilfe').textContent = !$('#az-frist').value && p && p.fristTage && ein
      ? `leer = automatisch ${datum(new Date(Date.parse(ein + 'T12:00:00Z') + p.fristTage * 86400000).toISOString().slice(0, 10))} (Eingang + ${p.fristTage} Tage)` : '';
  }
  $('#az-partner').addEventListener('change', () => azZeilen(null));
  ['#az-stichtag', '#az-eingang', '#az-frist'].forEach((s) => $(s).addEventListener('input', azRechnen));
  $('#az-mengen').addEventListener('input', azRechnen);
  $('#az-umkehren').addEventListener('click', () => {
    $$('#az-mengen input').forEach((x) => { const n = ganz(x.value); if (!Number.isNaN(n) && n) x.value = String(-n); });
    azRechnen();
  });
  $('#lg-neu-auszug').addEventListener('click', () => oeffneAuszug({}));
  $('#az-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const a = S.edit.auszug, partner = a ? a.partner : $('#az-partner').value;
    if (!partner) { $('#az-meldung').textContent = 'Bitte einen Partner wählen.'; return; }
    const saldo = sammle($$('#az-mengen input'), true);
    if (!saldo) { $('#az-meldung').textContent = 'Bitte nur ganze Stückzahlen eintragen (mit − für „wir schulden dem Partner“).'; return; }
    const body = { partner, stichtag: $('#az-stichtag').value, eingang: $('#az-eingang').value, fristBis: $('#az-frist').value, saldo, status: $('#az-status').value, quelle: $('#az-quelle').value, notiz: $('#az-notiz').value };
    if (a) { body.id = a.id; body.rev = a.rev; }
    const d = await senden(ev.target, 'leergut_abstimmung_save', body);
    if (!d) return;
    $('#dlg-auszug').close();
    const x = d.abstimmung;
    nachSpeichern(`Auszug gespeichert – ${S.d.abstStatus[x.status] || x.status}${leerMap(x.differenz) ? ', keine Differenz' : ''}`, partner);
  });

  /* ---------- Dachser-Abschreibung ---------- */
  function oeffneAbschreibung(id) {
    const x = id ? S.d.abschreibungen.find((y) => y.id === id) : null;
    if (id && !x) return;
    S.edit.abschr = x;
    $('#ds-titel').textContent = x ? `Abschreibung ${x.empfaenger}` : 'Abschreibung erfassen';
    $('#ds-empfaenger').value = x ? x.empfaenger : ''; $('#ds-nr').value = x ? x.empfaengerNr : ''; $('#ds-ort').value = x ? x.ort : '';
    $('#ds-auftrag').value = x ? x.auftrag : ''; $('#ds-zugestellt').value = x ? x.zugestellt : ''; $('#ds-sendung').value = x ? x.sendung : '';
    $('#ds-grund').value = x ? x.grund : 'Abschreibung lt. Empfänger';
    $('#ds-status').innerHTML = optionen(S.d.abschrStatus, x ? x.status : 'offen');
    $('#ds-rechnung').value = x ? x.rechnung : ''; $('#ds-notiz').value = x ? x.notiz : '';
    const werte = x ? obj(x.menge) : {};
    const ids = new Set(aktiveLm().filter((l) => ['e2', 'h1', 'eu'].includes(l) || lm(l).wert !== null)); Object.keys(werte).forEach((k) => ids.add(k));
    $('#ds-mengen').innerHTML = sortiertLm(ids).map((l) => `<label>${esc(lm(l).name)}<input class="lg-eingabe" data-lm="${esc(l)}" inputmode="numeric" maxlength="9" value="${werte[l] ? esc(String(werte[l])) : ''}"></label>`).join('');
    $('#ds-verlauf').innerHTML = x ? [...(x.verlauf || [])].reverse().map((v) => `<li>${esc(zeitpunkt(v.t))} · ${esc(v.von)}: ${esc(v.was)}</li>`).join('') : '';
    dsWert();
    oeffne($('#dlg-abschr'));
    $('#ds-empfaenger').focus();
  }
  function dsWert() {
    const m = {}; $$('#ds-mengen input').forEach((i) => { const n = ganz(i.value); if (n > 0) m[i.dataset.lm] = n; });
    const w = abWert(m);
    $('#ds-wert').textContent = w.e ? `Wert bei Berechnung an den Kunden: ${euro(w.e)}${w.voll ? '' : ' (ohne Lademittel ohne Wert)'}.` : '';
  }
  $('#ds-mengen').addEventListener('input', dsWert);
  $('#ds-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const menge = sammle($$('#ds-mengen input'), false);
    if (!menge) { $('#ds-meldung').textContent = 'Bitte nur ganze Stückzahlen ohne Vorzeichen eintragen.'; return; }
    const x = S.edit.abschr;
    const body = { empfaenger: $('#ds-empfaenger').value, empfaengerNr: $('#ds-nr').value, ort: $('#ds-ort').value, auftrag: $('#ds-auftrag').value, zugestellt: $('#ds-zugestellt').value,
      sendung: $('#ds-sendung').value, grund: $('#ds-grund').value, menge, status: $('#ds-status').value, rechnung: $('#ds-rechnung').value, notiz: $('#ds-notiz').value };
    if (x) { body.id = x.id; body.rev = x.rev; }
    const d = await senden(ev.target, 'leergut_abschreibung_save', body);
    if (!d) return;
    $('#dlg-abschr').close();
    nachSpeichern('Abschreibung gespeichert – ' + (S.d.abschrStatus[d.abschreibung.status] || ''));
  });

  /* ---------- Inventur ---------- */
  const INV_VORLAGE = ['Lager (WinAB-Inventur)', 'Unbenutzte Kisten', 'Bei Abholern'];
  let invLms = [];
  function oeffneInventur(id) {
    const x = id ? S.d.inventur.find((y) => y.id === id) : null;
    if (id && !x) return;
    S.edit.inventur = x;
    $('#iv-titel').textContent = x ? `Inventur zum ${datum(x.stichtag)}` : 'Inventur erfassen';
    $('#iv-stichtag').value = x ? x.stichtag : S.d.heute;
    $('#iv-notiz').value = x ? x.notiz : '';
    const ids = new Set(aktiveLm().filter((l) => ['e2', 'h1'].includes(l) || lm(l).wert !== null));
    (x ? x.positionen : []).forEach((p) => Object.keys(obj(p.werte)).forEach((k) => ids.add(k)));
    invLms = sortiertLm(ids);
    $('#iv-kopf').innerHTML = `<tr><th>Position</th>${invLms.map((l) => `<th class="lg-zahl">${esc(kurz(l))}</th>`).join('')}<th></th></tr>`;
    $('#iv-zeilen').innerHTML = (x ? x.positionen : INV_VORLAGE.map((name) => ({ name, werte: {} }))).map(ivZeile).join('');
    oeffne($('#dlg-inventur'));
  }
  const ivZeile = (p) => `<tr><td class="lg-voll"><input class="lg-eingabe" data-f="name" maxlength="60" value="${esc(p.name)}" aria-label="Position"></td>
    ${invLms.map((l) => `<td class="lg-zahl" data-label="${esc(kurz(l))}"><input class="lg-eingabe" data-lm="${esc(l)}" inputmode="numeric" maxlength="9" value="${obj(p.werte)[l] ? esc(String(obj(p.werte)[l])) : ''}" aria-label="${esc(lm(l).name)}"></td>`).join('')}
    <td><button class="btn sm ghost" type="button" data-weg aria-label="Position entfernen">×</button></td></tr>`;
  $('#iv-plus').addEventListener('click', () => { if ($$('#iv-zeilen tr').length < 12) $('#iv-zeilen').insertAdjacentHTML('beforeend', ivZeile({ name: '', werte: {} })); });
  $('#iv-zeilen').addEventListener('click', (ev) => { const b = ev.target.closest('[data-weg]'); if (b && $$('#iv-zeilen tr').length > 1) b.closest('tr').remove(); });
  $('#iv-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    let ok = true;
    const positionen = $$('#iv-zeilen tr').map((tr) => { const werte = sammle($$('[data-lm]', tr), false); if (!werte) ok = false; return { name: $('[data-f="name"]', tr).value.trim(), werte: werte || {} }; })
      .filter((p) => p.name || !leerMap(p.werte));
    if (!ok) { $('#iv-meldung').textContent = 'Bitte nur ganze Stückzahlen ohne Vorzeichen eintragen.'; return; }
    const x = S.edit.inventur;
    const body = { stichtag: $('#iv-stichtag').value, positionen, notiz: $('#iv-notiz').value };
    if (x) { body.id = x.id; body.rev = x.rev; }
    const d = await senden(ev.target, 'leergut_inventur_save', body);
    if (!d) return;
    $('#dlg-inventur').close();
    nachSpeichern('Inventur gespeichert');
  });

  /* ---------- Partner ---------- */
  function oeffnePartner(id) {
    const p = id ? S.pmap.get(id) : null;
    if (id && !p) return;
    S.edit.partner = p;
    $('#pa-titel').textContent = p ? `Partner ${p.name}` : 'Partner anlegen';
    $('#pa-name').value = p ? p.name : ''; $('#pa-art').innerHTML = optionen(S.d.arten, p ? p.art : 'lieferant');
    $('#pa-firma').innerHTML = optionen(S.d.mandanten, p ? p.mandant : 'standard');
    $('#pa-konto').value = p ? p.kontoNr : ''; $('#pa-kdnr').value = p ? (p.kundenNr || '') : ''; $('#pa-lfnr').value = p ? (p.lieferantNr || '') : ''; $('#pa-frist').value = p ? (p.fristTage || '') : '14';
    $('#pa-email').value = p ? p.email : ''; $('#pa-ansprech').value = p ? p.ansprechpartner : ''; $('#pa-lieferanten').value = p ? p.lieferanten : '';
    $('#pa-notiz').value = p ? p.notiz : ''; $('#pa-aktiv').checked = p ? !!p.aktiv : true;
    $('#pa-lfweitere').value = p ? (p.lieferantNrWeitere || []).join(', ') : ''; $('#pa-winab-ab').value = p ? (p.winabAb || '') : ''; $('#pa-tausch').checked = p ? !!p.wareneingangTausch : false;
    const gewaehlt = new Set(p ? p.lademittel : ['e2', 'h1']);
    $('#pa-lm').innerHTML = S.d.lademittel.filter((l) => l.aktiv !== false || gewaehlt.has(l.id)).map((l) => `<label class="lg-check"><input type="checkbox" value="${esc(l.id)}"${gewaehlt.has(l.id) ? ' checked' : ''}> ${esc(l.name)}</label>`).join('');
    oeffne($('#dlg-partner'));
    $('#pa-name').focus();
  }
  $('#pa-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const p = S.edit.partner;
    const body = { name: $('#pa-name').value, art: $('#pa-art').value, mandant: $('#pa-firma').value, kontoNr: $('#pa-konto').value, kundenNr: $('#pa-kdnr').value.trim(), lieferantNr: $('#pa-lfnr').value.trim(), fristTage: $('#pa-frist').value.trim(),
      email: $('#pa-email').value, ansprechpartner: $('#pa-ansprech').value, lieferanten: $('#pa-lieferanten').value, notiz: $('#pa-notiz').value,
      lademittel: $$('#pa-lm input:checked').map((x) => x.value), aktiv: $('#pa-aktiv').checked,
      lieferantNrWeitere: $('#pa-lfweitere').value, winabAb: $('#pa-winab-ab').value, wareneingangTausch: $('#pa-tausch').checked };
    if (p) { body.id = p.id; body.rev = p.rev; }
    const d = await senden(ev.target, 'leergut_partner_save', body);
    if (!d) return;
    $('#dlg-partner').close();
    nachSpeichern('Partner gespeichert – ' + d.partner.name, d.partner.id);
  });

  /* ---------- Start ---------- */
  async function laden() {
    const st = await api('status');
    if (st.status === 401 && !st.json) { zeigeAnmeldung(); return; }   // zentrale Sitzung abgelaufen (Webserver)
    if (st.status === 403 && st.data.code === 'reauth_required' && typeof st.data.anmelden === 'string' && st.data.anmelden.startsWith('/oidc/')) {
      location.assign(st.data.anmelden + encodeURIComponent(location.href)); return;
    }
    if (st.status === 403 && st.data.error) { fehler(st.data.error); return; }
    if (st.status !== 200 || !st.data.loggedIn) { zeigeAnmeldung(); return; }
    S.csrf = st.data.csrf || '';
    if (window.STAFL_THEME) window.STAFL_THEME.konto(st.data.user, S.csrf, API);
    const name = st.data.user ? (st.data.user.name || st.data.user.username || '') : '';
    $('#lg-user').hidden = false; $('#lg-user-name').textContent = name; $('#lg-initialen').textContent = initialen(name);
    const r = await api('leergut_start');
    if (r.status === 404) { fehler('Das Leergut ist für Sie noch nicht freigegeben.'); return; }
    if (r.status === 503) { fehler(r.data.error || 'Das Leergut wird gerade gewartet.'); return; }
    if (r.status === 403) { fehler(r.data.error || 'Dafür fehlt Ihnen die Berechtigung.'); return; }
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (r.status !== 200 || !r.data.ok) { fehler(fehlerText(r, 'Das Leergut konnte nicht geladen werden')); return; }
    setzeDaten(r.data);
    $('#lg-login').hidden = true; $('#lg-app').hidden = false;
    const [tab, teil] = location.hash.slice(1).split('/');
    if (tab === 'konten' && teil) S.kontoId = teil;
    renderAlles();
    zeigeTab(tab || 'uebersicht', teil || '');
  }
  document.addEventListener('DOMContentLoaded', () => { laden().catch(() => fehler('Keine Verbindung zum Server.')); });
})();
