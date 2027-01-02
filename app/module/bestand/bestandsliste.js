/* ==========================================================================
   STAFL-Plattform · Bestand · Ansicht „Bestand“ im Eingabebereich (Bestandsliste)
   Liste mit Suche, Sortierung und Spaltenfiltern, Fenster „Filter“ und „VK-Gruppen“, Artikelkarte mit Partien und erwarteten
   Zugängen (auch aus dem Angebot), „Bestand hochladen“, CSV, PDF, Druckwerte, MHD-Liste an den Verkauf und der Leser der
   Importart „bestand“. Die Bestandsdaten hält admin.js, weil auch der Angebotseditor sie braucht (W.lager). Rechte und
   sichtbare Werte (EK-Preise) prüft der Server.
   Wird von admin/index.html nach admin-verwaltung.js geladen (die Datei setzt W.views neu).
   ========================================================================== */
(function () {
  'use strict';
  const W = window.WA;
  const S = window.StockCore;
  const F = window.STAFL_FORMAT;
  const { $, api, apiPdf, esc, icon, toast, confirmBox, dateTime, plural, fold, SU, fmtNum, fmtInt, csvCell, store, priceShort, dmy, setView, may } = W;
  const B = W.lager;
  const { fmtKg, kg2, kgText, mhdShort, isoToday, mhdClass, mhdTage } = B;
  const nurAnsicht = () => !may('bestand.importieren');
  let stockQ = '', qTimer = null;

  const SKULL = '<span class="mhd-skull" title="MHD abgelaufen" aria-label="MHD abgelaufen">&#x2620;&#xFE0E;</span>';
  const mhdKgHTML = (a) => `${mhdClass(a.mhd) === 'mhd-past' ? SKULL : ''}${esc(kgText(a.mhdKg))}`;
  const isMhdQuery = (q) => fold(q).replace(/\s+/g, '') === 'mhd';

  /* Verkaufspreise der Angebotswoche (aktueller Entwurf) je Artikelnummer */
  function offerPriceMap() {
    const m = new Map();
    for (const it of (B.entwurf ? B.entwurf.items : [])) {
      if (!it.code) continue;
      const k = S.normCode(it.code);
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(it);
    }
    return m;
  }
  /* Merkmale aus den Stammdaten (Fleischart · Herkunft · Zustand, Server: bestand_merkmale()) – in der Liste als zweite Zeile
     unter der Bezeichnung, in CSV und Dialogen als „Lachs · Schwein · DE · frisch“ (wie Excel/Text der MHD-Mail) */
  const merkHTML = (a) => (a.merkmale ? `<small class="s-merk">${esc(a.merkmale)}</small>` : '');
  const bezeichnungLang = (a) => `${a.name || ''}${a.merkmale ? ' · ' + a.merkmale : ''}`;
  /* Originalbezeichnung der Warenwirtschaft (MHD-Liste; Server: bestand_originalname()) */
  const stockOrigName = (a) => a.nameOrig || a.name;
  function stockItems() {
    const m = stockMaps();
    const rows = new Map(B.stand.articles.map((a) => [S.normCode(a.code), { ...a, incoming: [] }]));
    for (const delivery of (B.stand.incoming || [])) {
      const key = S.normCode(delivery.code);
      if (!rows.has(key)) rows.set(key, { code: delivery.code, name: delivery.name, merkmale: delivery.merkmale, kg: null, mhd: null, mhdKg: null, lots: [], incoming: [] });
      rows.get(key).incoming.push(delivery);
    }
    return [...rows.values()].map((a, idx) => stockZeile(a, idx, m));
  }
  const stockMaps = () => ({ prices: S.weekPriceMap(B.preise?.current), previous: S.weekPriceMap(B.preise?.previous), offers: offerPriceMap() });
  /* Eine Zeile der Bestandsliste (auch für die Artikelkarte im Angebot): Preise, Angebot, Zugänge, Summen */
  function stockZeile(a, idx, m) {
    const key = S.normCode(a.code), price = m.prices.get(key), prevPrice = m.previous.get(key);
    a.incoming.sort((x, y) => (x.arrival || '9999').localeCompare(y.arrival || '9999'));
    return { ...a, idx, wg: S.warengruppe(a.code), offer: m.offers.get(key) || [], price, prevPrice, nextEta: naechsteEta(a.incoming),
      incomingKg: sum(a.incoming, 'kg'), totalKg: (a.kg ?? 0) + sum(a.incoming, 'kg'), cls: mhdClass(a.mhd), _hay: SU.heu(a.code, a.name, a.nameImport, a.nameOrig, a.merkmale) };
  }
  const stockPriceNumber = new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const stockWeekLabel = (which) => B.preise?.[which] ? `KW ${B.preise[which].week}/${B.preise[which].year}` : 'KW unbekannt';
  const stockPriceText = (p) => !B.preise?.allowed ? 'keine Berechtigung' : p?.status === 'ambiguous' ? 'mehrere Preisangaben' : p?.status === 'value' ? `${stockPriceNumber.format(p.value)} €/kg${p.label ? ' · ' + p.label : ''}` : p?.status === 'request' ? 'auf Anfrage' : '—';
  /* Nächste ETA der erfassten Zugänge: frühestes Ankunftsdatum ab heute; liegen alle in der Vergangenheit, das
     späteste (überfällig). Ohne Datum: null. Nur Anzeige in der Spalte „Erfasster Bestand“. */
  function naechsteEta(list) {
    const heute = new Date().toLocaleDateString('sv-SE'), etas = list.map((d) => d.arrival).filter(Boolean).sort();
    if (!etas.length) return null;
    const t = etas.find((x) => x >= heute);
    return t ? { t, alt: false } : { t: etas[etas.length - 1], alt: true };
  }
  const etaHTML = (a) => (a.nextEta ? `<small class="s-eta${a.nextEta.alt ? ' alt' : ''}" title="${a.nextEta.alt ? 'ETA überschritten – noch nicht eingelagert' : 'nächste erwartete Ankunft'}">ETA ${esc(mhdShort(a.nextEta.t))}</small>` : '');
  /* Summe in ganzen Gramm (exakt, unabhängig von der Reihenfolge) */
  const sum = (list, f) => list.reduce((t, a) => t + (Number.isFinite(a[f]) ? Math.round(a[f] * 1000) : 0), 0) / 1000;
  /* Normale Suche: Warengruppen, MHD-markierte zuerst (früheste oben), dann Artikelnummer; MHD-Abfrage: flach bis heute + mhdTage() */
  /* Sortierung per Klick auf die Spaltenüberschrift (leere Werte immer unten) */
  let stockSort = store.get('stockSort', null);   // { key, dir } oder null = Standard
  const byCode = (a, b) => a.code.localeCompare(b.code, 'de', { numeric: true });
  const vkNum = (a) => (a.price && a.price.status === 'value' ? a.price.value : null);
  const SORT_GET = { code: null, name: (a) => a.name, vk: vkNum, prev: (a) => (a.prevPrice && a.prevPrice.status === 'value' ? a.prevPrice.value : null), kg: (a) => a.kg,
    incomingKg: (a) => a.incomingKg, totalKg: (a) => a.totalKg, mhd: (a) => a.mhd, mhdKg: (a) => a.mhdKg, zugaenge: (a) => a.incoming.length || null };
  function colCompare(a, b) {
    if (!stockSort) return 0;
    const { key, dir } = stockSort;
    if (key === 'code') return dir * byCode(a, b);
    const va = SORT_GET[key](a), vb = SORT_GET[key](b);
    if (va == null || vb == null) return (va == null) - (vb == null);
    return dir * (typeof va === 'string' ? va.localeCompare(vb, 'de', { numeric: true }) : va - vb);
  }
  function stockResult(q) {
    const all = stockItems().filter(filterPasst);
    if (isMhdQuery(q)) {
      const lim = isoToday(mhdTage());
      // immer nach kürzestem MHD (Inhaber, 03.11.2026) – eine gemerkte Spaltensortierung gilt hier nicht
      const list = all.filter((a) => a.mhd && a.mhd <= lim).sort((a, b) => a.mhd.localeCompare(b.mhd) || byCode(a, b));
      return { flat: true, list, groups: null };
    }
    const toks = SU.woerter(q);
    const list = all.filter((a) => SU.passt(toks, a._hay));
    const rank = (a) => (a.cls ? 0 : 1);
    // Warengruppe → MHD-markierte zuerst (früheste oben) → gewählte Spalte → Artikelnummer
    list.sort((a, b) => a.wg.order - b.wg.order || rank(a) - rank(b) || (rank(a) === 0 ? a.mhd.localeCompare(b.mhd) : 0) || colCompare(a, b) || byCode(a, b));
    const groups = [];
    for (const a of list) { const g = groups[groups.length - 1]; if (g && g.label === a.wg.label) g.items.push(a); else groups.push({ label: a.wg.label, items: [a] }); }
    return { flat: false, list, groups };
  }
  /* ---------- Spaltenfilter (Trichter an jeder Überschrift; am Handy über den Knopf „Filter“) ----------
     Text enthält · Zahlenbereich (kg) · Preis (mit/ohne, Bereich) · MHD (Stufen wie die Legende, Zeitraum) · Zugänge (mit/ohne).
     Gelten zusätzlich zur Suche für Liste, Summen, Druck, PDF, CSV und das Fenster „VK-Gruppen“; nur für diese Sitzung. */
  let stockFilter = {};
  let sfSuche = '';   // Suche der Artikelauswahl im Fenster „Filter“ (grenzt nur die Liste zum Ankreuzen ein, filtert selbst nicht)
  const ST_SP = [
    // nur im Fenster „Filter“ (keine Spalte): einzelne Artikel, VK-Gruppe der Artikelstammdaten, Warengruppe (Art.-Nr.)
    { key: 'artikel', titel: 'Artikel', typ: 'artikel' },
    { key: 'vkg', titel: 'Gruppen', typ: 'gruppe' },
    { key: 'wg', titel: 'Warengruppe', typ: 'warengruppe' },
    { key: 'code', titel: 'Art.-Nr.', typ: 'text', ph: 'z. B. 106' },
    { key: 'name', titel: 'Art. Bezeichnung', typ: 'text', ph: 'z. B. Filet Färse' },
    { key: 'vk', titel: 'Aktueller Preis', typ: 'preis' },
    { key: 'prev', titel: 'Preis Vorwoche', typ: 'preis' },
    { key: 'kg', titel: 'Eingelagerter Bestand', typ: 'zahl' },
    { key: 'mhd', titel: 'Kürz. MHD', typ: 'mhd' },
    { key: 'mhdKg', titel: 'Menge kürz. MHD', typ: 'zahl' },
    { key: 'incomingKg', titel: 'Erfasster Bestand', typ: 'zahl' },
    { key: 'totalKg', titel: 'Gesamt verfügbar', typ: 'zahl' },
    { key: 'zugaenge', titel: 'Erwartete Zugänge', typ: 'zugang' },
  ];
  const ST_SPK = Object.fromEntries(ST_SP.map((s) => [s.key, s]));
  const mhdFilter = () => [...B.mhdStufen.map((s) => [s.cls, s.name]), ['spaeter', 'später'], ['ohne', 'ohne MHD']];
  /* „Rindfleisch, frisch“ → ['Rindfleisch', 'frisch']; Warengruppen ohne Zustand (Wurstwaren, Weitere Artikel) → [Name, ''] */
  const wgTeile = (label) => { const m = /^(.*), (frisch|gefroren)$/.exec(label); return m ? [m[1], m[2]] : [label, '']; };
  const sfVkName = (k) => (k ? `${k} · ${(B.stand.vkgruppen || {})[k] || 'VK-Gruppe ' + k}` : 'ohne Gruppe');
  const fWert = { artikel: (a) => S.normCode(a.code), vkg: (a) => a.vk || '', wg: (a) => a.wg.label, code: (a) => a.code, name: (a) => `${a.name} ${a.nameImport || ''} ${a.merkmale || ''}`, vk: (a) => a.price, prev: (a) => a.prevPrice, kg: (a) => a.kg, mhd: (a) => a.mhd,
    mhdKg: (a) => a.mhdKg, incomingKg: (a) => a.incomingKg, totalKg: (a) => a.totalKg, zugaenge: (a) => a.incoming.length };
  const preisZahl = (p) => (p && p.status === 'value' && Number.isFinite(p.value) ? p.value : null);
  const imBereich = (v, f) => (f.min == null || (v != null && v >= f.min)) && (f.max == null || (v != null && v <= f.max));
  function filterPasst(a) {
    for (const [k, f] of Object.entries(stockFilter)) {
      const typ = ST_SPK[k].typ, v = fWert[k](a);
      if (typ === 'text' && !SU.findet(f.q, String(v))) return false;
      if (typ === 'zahl' && !imBereich(v == null || !Number.isFinite(v) ? null : kg2(v), f)) return false;
      if (typ === 'preis') { const n = preisZahl(v); if ((f.art === 'mit' && n == null) || (f.art === 'ohne' && n != null) || !imBereich(n, f)) return false; }
      if (typ === 'mhd') {
        if (f.stufen && f.stufen.length && !f.stufen.includes(!a.mhd ? 'ohne' : (a.cls || 'spaeter'))) return false;
        if ((f.von && !(a.mhd && a.mhd >= f.von)) || (f.bis && !(a.mhd && a.mhd <= f.bis))) return false;
      }
      if (typ === 'zugang' && ((f.art === 'mit' && !v) || (f.art === 'ohne' && v))) return false;
      if ((typ === 'artikel' && !f.codes.includes(v)) || (typ === 'gruppe' && !f.gruppen.includes(v))) return false;
      if (typ === 'warengruppe') { const [art, zust] = wgTeile(v); if ((f.arten.length && !f.arten.includes(art)) || (f.zustand && zust !== f.zustand)) return false; }
    }
    return true;
  }
  /* Kurztext eines Filters (Leiste, Druck, PDF) */
  function filterText(k) {
    const f = stockFilter[k], s = ST_SPK[k];
    if (!f) return '';
    const zahl = (v) => fmtNum.format(v), bereich = (e) => (f.min != null && f.max != null ? `${zahl(f.min)} – ${zahl(f.max)}${e}` : f.min != null ? `ab ${zahl(f.min)}${e}` : `bis ${zahl(f.max)}${e}`);
    if (s.typ === 'text') return `${s.titel} enthält „${f.q}“`;
    if (s.typ === 'zahl') return `${s.titel} ${bereich(' kg')}`;
    if (s.typ === 'preis') return `${s.titel}: ${[f.art === 'mit' ? 'mit Preis' : f.art === 'ohne' ? 'ohne Preis' : '', f.min != null || f.max != null ? bereich(' €/kg') : ''].filter(Boolean).join(', ')}`;
    const liste = (l) => (l.length > 3 ? `${l.slice(0, 3).join(', ')} +${l.length - 3}` : l.join(', '));
    if (s.typ === 'artikel') return `Artikel: ${liste(f.codes)}`;
    if (s.typ === 'gruppe') return `Gruppen: ${liste(f.gruppen.map(sfVkName))}`;
    if (s.typ === 'warengruppe') return `${s.titel}: ${[f.zustand ? 'nur ' + f.zustand : '', liste(f.arten)].filter(Boolean).join(', ')}`;
    if (s.typ === 'mhd') return `${s.titel}: ${[(f.stufen || []).map((x) => mhdFilter().find((m) => m[0] === x)[1]).join(', '), f.von || f.bis ? `${f.von ? 'ab ' + mhdShort(f.von) : ''}${f.von && f.bis ? ' ' : ''}${f.bis ? 'bis ' + mhdShort(f.bis) : ''}` : ''].filter(Boolean).join('; ')}`;
    return `${s.titel}: ${f.art === 'mit' ? 'mit Zugängen' : 'ohne Zugänge'}`;
  }
  const filterAlle = () => Object.keys(stockFilter).map(filterText).join(' · ');
  /* Eingaben eines Filters → gespeicherter Filter (leer = kein Filter) */
  function filterLesen(k, host) {
    const s = ST_SPK[k], w = (f) => host.querySelector(`[data-fk="${k}"][data-ff="${f}"]`);
    const zahl = (f) => { const v = w(f)?.value.trim().replace(',', '.'); return v === '' || v == null || !Number.isFinite(Number(v)) ? null : Number(v); };
    let f = null;
    if (s.typ === 'text') { const q = w('q').value.trim(); if (q) f = { q }; }
    if (s.typ === 'zahl') { const min = zahl('min'), max = zahl('max'); if (min != null || max != null) f = { min, max }; }
    if (s.typ === 'preis') { const art = w('art').value, min = zahl('min'), max = zahl('max'); if (art || min != null || max != null) f = { art, min, max }; }
    if (s.typ === 'mhd') {
      const stufen = [...host.querySelectorAll(`[data-fk="${k}"][data-ff="stufe"]:checked`)].map((x) => x.value), von = w('von').value, bis = w('bis').value;
      if (stufen.length || von || bis) f = { stufen, von, bis };
    }
    if (s.typ === 'zugang') { const art = w('art').value; if (art) f = { art }; }
    const haken = (ff) => [...host.querySelectorAll(`[data-fk="${k}"][data-ff="${ff}"]`)];
    if (s.typ === 'artikel') {   // die Liste zeigt nur Treffer der Suche: nicht sichtbare gewählte Artikel bleiben gewählt
      const codes = new Set(stockFilter[k]?.codes || []);
      for (const x of haken('code')) { if (x.checked) codes.add(x.value); else codes.delete(x.value); }
      if (codes.size) f = { codes: [...codes] };
    }
    if (s.typ === 'gruppe') { const gruppen = haken('gruppe').filter((x) => x.checked).map((x) => x.value); if (gruppen.length) f = { gruppen }; }
    if (s.typ === 'warengruppe') {
      const arten = haken('art').filter((x) => x.checked).map((x) => x.value), zustand = haken('zustand').find((x) => x.checked)?.value || '';
      if (arten.length || zustand) f = { arten, zustand };
    }
    if (f) stockFilter[k] = f; else delete stockFilter[k];
  }
  /* Eingabefelder eines Filters (Fenster am Kopf und Filterdialog am Handy) */
  function filterFelder(k) {
    const s = ST_SPK[k], f = stockFilter[k] || {}, a = (ff) => `data-fk="${k}" data-ff="${ff}"`;
    const num = (ff, ph, e) => `<label class="st-fz"><span>${ph}</span><input type="number" inputmode="decimal" step="any" min="0" ${a(ff)} value="${f[ff] ?? ''}" aria-label="${esc(s.titel)} ${ph}"><em>${e}</em></label>`;
    const art = (opts) => `<select ${a('art')} aria-label="${esc(s.titel)}">${opts.map(([v, t]) => `<option value="${v}"${(f.art || '') === v ? ' selected' : ''}>${t}</option>`).join('')}</select>`;
    const haken = (ff, v, an, inhalt, cls = '') => `<label class="${cls}"><input type="checkbox" ${a(ff)} value="${esc(v)}"${an ? ' checked' : ''}>${inhalt}</label>`;
    if (s.typ === 'artikel') return `<input type="search" data-sfsuche value="${esc(sfSuche)}" placeholder="Art.-Nr. oder Bezeichnung" aria-label="Artikel suchen" autocomplete="off">
      <div class="st-fart" data-sfliste>${sfArtikelListe()}</div>
      <div class="st-fknoepfe"><button type="button" class="link-btn" data-sf="treffer">Alle Treffer wählen</button><button type="button" class="link-btn" data-sf="artleer">Auswahl leeren</button></div>`;
    if (s.typ === 'gruppe') {
      const n = new Map();
      for (const x of stockItems()) n.set(x.vk || '', (n.get(x.vk || '') || 0) + 1);
      const keys = [...n.keys()].sort((x, y) => (x === '') - (y === '') || x.localeCompare(y, 'de', { numeric: true }));
      if (keys.length === 1 && keys[0] === '') return '<p class="hint">Den Artikeln ist noch keine VK-Gruppe zugeordnet (Verwaltung → Artikelstammdaten).</p>';
      return `<input type="search" data-sfgsuche placeholder="Gruppe suchen" aria-label="Gruppe suchen" autocomplete="off">
        <div class="st-fgruppen">${keys.map((k2) => haken('gruppe', k2, (f.gruppen || []).includes(k2), `<span>${esc(sfVkName(k2))}</span><em>${fmtInt.format(n.get(k2))} Art.</em>`)).join('')}</div>`;
    }
    if (s.typ === 'warengruppe') {
      const arten = [...new Map(stockItems().sort((x, y) => x.wg.order - y.wg.order).map((x) => [wgTeile(x.wg.label)[0], 1])).keys()];
      const zust = [['', 'frisch und gefroren'], ['frisch', 'frisch'], ['gefroren', 'gefroren']];
      return `<div class="st-fstufen" role="radiogroup" aria-label="Zustand">${zust.map(([v, t]) => `<label><input type="radio" name="sf-zustand" ${a('zustand')} value="${v}"${(f.zustand || '') === v ? ' checked' : ''}>${t}</label>`).join('')}</div>
        <div class="st-fstufen">${arten.map((x) => haken('art', x, (f.arten || []).includes(x), esc(x))).join('')}</div>`;
    }
    if (s.typ === 'text') return `<input type="search" ${a('q')} value="${esc(f.q || '')}" placeholder="enthält … (${esc(s.ph)})" aria-label="${esc(s.titel)} enthält" autocomplete="off">`;
    if (s.typ === 'zahl') return `<div class="st-fzeile">${num('min', 'von', 'kg')}${num('max', 'bis', 'kg')}</div>`;
    if (s.typ === 'preis') return `${art([['', 'alle Artikel'], ['mit', 'nur mit Preis'], ['ohne', 'nur ohne Preis']])}<div class="st-fzeile">${num('min', 'von', '€/kg')}${num('max', 'bis', '€/kg')}</div>`;
    if (s.typ === 'mhd') return `<div class="st-fstufen">${mhdFilter().map(([v, t]) => `<label class="${v.startsWith('mhd-') ? v : ''}"><input type="checkbox" ${a('stufe')} value="${v}"${(f.stufen || []).includes(v) ? ' checked' : ''}>${v === 'mhd-past' ? SKULL : ''}${t}</label>`).join('')}</div>
      <div class="st-fzeile"><label class="st-fz"><span>ab</span><input type="date" ${a('von')} value="${f.von || ''}" aria-label="MHD ab"></label><label class="st-fz"><span>bis</span><input type="date" ${a('bis')} value="${f.bis || ''}" aria-label="MHD bis"></label></div>`;
    return art([['', 'alle Artikel'], ['mit', 'nur mit erwarteten Zugängen'], ['ohne', 'nur ohne erwartete Zugänge']]);
  }
  /* Fenster am Spaltenkopf: Sortieren und Filtern */
  const stPop = document.createElement('div');
  stPop.className = 'st-pop'; stPop.id = 'st-pop'; stPop.hidden = true; stPop.setAttribute('role', 'dialog');
  document.body.appendChild(stPop);
  function stPopZeigen(k, btn) {
    const s = ST_SPK[k], on = stockSort && stockSort.key === k;
    stPop.dataset.key = k;
    stPop.setAttribute('aria-label', `Sortieren und Filtern: ${s.titel}`);
    stPop.innerHTML = `<div class="st-pop-kopf"><strong>${esc(s.titel)}</strong><button type="button" class="btn icon ghost sm" data-pop="zu" aria-label="Schließen">${icon('x', 'sm')}</button></div>
      <div class="st-pop-sort"><button type="button" class="btn sm${on && stockSort.dir > 0 ? ' on' : ''}" data-pop="auf">▲ Aufsteigend</button><button type="button" class="btn sm${on && stockSort.dir < 0 ? ' on' : ''}" data-pop="ab">▼ Absteigend</button></div>
      <div class="st-pop-feld">${filterFelder(k)}</div>
      <div class="st-pop-fuss"><button type="button" class="btn sm ghost" data-pop="leeren"${stockFilter[k] ? '' : ' disabled'}>Filter entfernen</button><button type="button" class="btn sm primary" data-pop="zu">Fertig</button></div>`;
    stPop.hidden = false;
    stPopPlatz(btn);
    stPop.querySelector('input, select')?.focus();
  }
  /* Lage am Trichter der Spalte; nach dem Neuzeichnen (kürzere Liste, Seite rollt nach) neu ausrichten statt schließen */
  function stPopPlatz(btn) {
    const b = btn || $(`#st-list [data-sfilter="${stPop.dataset.key}"]`);
    if (!b) { stPopZu(false); return; }
    const r = b.getBoundingClientRect(), w = stPop.offsetWidth;
    if (r.bottom < 0 || r.top > innerHeight) { stPopZu(false); return; }
    stPop.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 8)) + 'px';
    stPop.style.top = Math.max(8, Math.min(r.bottom + 6, innerHeight - Math.min(stPop.offsetHeight, innerHeight - 16) - 8)) + 'px';
  }
  function stPopZu(fokus) {
    if (stPop.hidden) return;
    const k = stPop.dataset.key;
    stPop.hidden = true;
    if (fokus) $(`#st-list [data-sfilter="${k}"]`)?.focus();
  }
  let stFTimer = null;
  const filterNeu = (k, host, sofort) => {
    clearTimeout(stFTimer);
    stFTimer = setTimeout(() => {
      filterLesen(k, host);
      renderStockList();
      if (!stPop.hidden) stPopPlatz();
      const leer = stPop.querySelector('[data-pop="leeren"]'); if (leer && !stPop.hidden) leer.disabled = !stockFilter[k];
    }, sofort ? 0 : 200);
  };
  stPop.addEventListener('input', (e) => { const el = e.target.closest('[data-fk]'); if (el) filterNeu(el.dataset.fk, stPop, el.type === 'checkbox' || el.tagName === 'SELECT'); });
  stPop.addEventListener('click', (e) => {
    const b = e.target.closest('[data-pop]');
    if (!b) return;
    const k = stPop.dataset.key, p = b.dataset.pop;
    if (p === 'zu') { stPopZu(true); return; }
    if (p === 'leeren') { delete stockFilter[k]; renderStockList(); stPopZeigen(k, $(`#st-list [data-sfilter="${k}"]`) || b); return; }
    stockSort = { key: k, dir: p === 'auf' ? 1 : -1 };
    store.set('stockSort', stockSort);
    renderStockList();
    stPopZeigen(k, $(`#st-list [data-sfilter="${k}"]`) || b);
  });
  stPop.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); stPopZu(true); } if (e.key === 'Enter' && e.target.matches('input')) { e.preventDefault(); filterNeu(stPop.dataset.key, stPop, true); stPopZu(true); } });
  document.addEventListener('mousedown', (e) => { if (!stPop.hidden && !stPop.contains(e.target) && !e.target.closest('[data-sfilter]')) stPopZu(false); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !stPop.hidden && !stPop.contains(e.target)) stPopZu(true); });
  addEventListener('resize', () => { if (!stPop.hidden) stPopPlatz(); });
  addEventListener('scroll', () => { if (!stPop.hidden) stPopPlatz(); }, { passive: true });
  /* Alle Filter in einem Fenster (Handy: Spaltenköpfe sind ausgeblendet; am Desktop als Überblick) */
  const dlgSF = $('#dlg-stock-filter');
  /* Treffer der Artikelauswahl: gewählte zuerst, dann nach Art.-Nr.; Art.-Nr. und Bezeichnung suchen hier die Auswahlliste
     (die Textfilter beider Spalten bleiben am Spaltenkopf) */
  const sfTreffer = () => { const toks = SU.woerter(sfSuche); return stockItems().filter((x) => SU.passt(toks, x._hay)); };
  function sfArtikelListe() {
    const gew = new Set(stockFilter.artikel?.codes || []), an = (x) => gew.has(S.normCode(x.code));
    const l = sfTreffer().sort((x, y) => an(y) - an(x) || byCode(x, y));
    return l.length ? l.map((x) => `<label><input type="checkbox" data-fk="artikel" data-ff="code" value="${esc(S.normCode(x.code))}"${an(x) ? ' checked' : ''}><span class="st-fnr">${esc(x.code)}</span><span class="st-fname">${esc(x.name)}</span><em>${x.kg == null ? '—' : esc(kgText(x.kg))}</em></label>`).join('')
      : '<p class="hint">Kein Artikel gefunden.</p>';
  }
  const SF_REIHE = ['artikel', 'vkg', 'wg', 'mhd', 'kg', 'mhdKg', 'incomingKg', 'totalKg', 'zugaenge', 'vk', 'prev'];
  function openStockFilter() {
    $('#stock-filter-body').innerHTML = `<div class="dlg-head"><div><h2 id="sf-title">Filter</h2><p>Gilt für Liste, Summen, Druck, PDF, CSV und „VK-Gruppen“.</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body st-falle">${SF_REIHE.map((k) => `<section data-sfteil="${k}"><h3>${esc(ST_SPK[k].titel)}${k === 'artikel' ? `<span class="st-fgew" data-sfgew>${sfGewText()}</span>` : ''}</h3>${filterFelder(k)}</section>`).join('')}</div>
      <div class="dlg-foot"><button type="button" class="btn ghost" data-sf="leeren">Alle Filter entfernen</button><span id="sf-zahl" class="hint"></span><button type="button" class="btn primary" data-close>Fertig</button></div>`;
    sfZahl();
    dlgSF.showModal();
  }
  const sfGewText = () => { const n = stockFilter.artikel?.codes.length || 0; return n ? `${fmtInt.format(n)} gewählt` : ''; };
  const sfZahl = () => {
    const z = $('#sf-zahl'); if (z) z.textContent = `${fmtInt.format(stockResult(stockQ).list.length)} Artikel`;
    const g = dlgSF.querySelector('[data-sfgew]'); if (g) g.textContent = sfGewText();
  };
  const sfListeNeu = () => { const l = dlgSF.querySelector('[data-sfliste]'); if (l) l.innerHTML = sfArtikelListe(); };
  dlgSF.addEventListener('input', (e) => {
    if (e.target.matches('[data-sfsuche]')) { sfSuche = e.target.value; clearTimeout(stFTimer); stFTimer = setTimeout(sfListeNeu, 150); return; }
    if (e.target.matches('[data-sfgsuche]')) {
      const toks = SU.woerter(e.target.value);
      for (const l of dlgSF.querySelectorAll('.st-fgruppen label')) l.hidden = !SU.passt(toks, SU.heu(l.textContent));
      return;
    }
    const el = e.target.closest('[data-fk]');
    if (el) { clearTimeout(stFTimer); stFTimer = setTimeout(() => { filterLesen(el.dataset.fk, dlgSF); renderStockList(); sfZahl(); }, el.type === 'checkbox' || el.type === 'radio' ? 0 : 200); }
  });
  dlgSF.addEventListener('click', (e) => {
    if (e.target.closest('[data-close]')) { dlgSF.close(); return; }
    if (e.target.closest('[data-sf="leeren"]')) { stockFilter = {}; renderStockList(); openStockFilter(); return; }
    const art = e.target.closest('[data-sf="treffer"], [data-sf="artleer"]');
    if (art) {
      const codes = new Set(stockFilter.artikel?.codes || []);
      if (art.dataset.sf === 'treffer') for (const x of sfTreffer()) codes.add(S.normCode(x.code)); else codes.clear();
      if (codes.size) stockFilter.artikel = { codes: [...codes] }; else delete stockFilter.artikel;
      sfListeNeu(); renderStockList(); sfZahl();
    }
  });
  const filterLeiste = () => {
    const ks = Object.keys(stockFilter);
    return ks.length ? `<div class="st-fleiste" role="group" aria-label="Aktive Filter"><span>Filter:</span>${ks.map((k) => `<button type="button" class="st-fchip" data-fweg="${k}" title="Filter entfernen">${esc(filterText(k))}${icon('x', 'sm')}</button>`).join('')}<button type="button" class="link-btn" data-fweg="*">Alle Filter entfernen</button></div>` : '';
  };

  /* ---------- Fenster „VK-Gruppen“: aktuelle Auswahl (Suche und Filter) je VK-Gruppe der Artikelstammdaten ---------- */
  const dlgSV = $('#dlg-stock-vk');
  const vkOffen = new Set();
  let vkSort = 'nr';
  function openStockVk() {
    const res = stockResult(stockQ), namen = B.stand.vkgruppen || {};
    const gruppen = new Map();
    for (const a of res.list) { const k = a.vk || ''; if (!gruppen.has(k)) gruppen.set(k, []); gruppen.get(k).push(a); }
    const keys = [...gruppen.keys()].sort((x, y) => (x === '') - (y === '') || (vkSort === 'nr' ? x.localeCompare(y, 'de', { numeric: true })
      : sum(gruppen.get(y), vkSort) - sum(gruppen.get(x), vkSort) || x.localeCompare(y, 'de', { numeric: true })));
    const fruehestes = (l) => l.map((a) => a.mhd).filter(Boolean).sort()[0] || null;
    const zellen = (l, art) => { const m = art ? art.mhd : fruehestes(l), c = mhdClass(m);
      return `<td class="s-kg">${esc(kgText(art ? art.kg : sum(l, 'kg')))}</td><td class="s-mhd ${c}">${esc(mhdShort(m))}</td><td class="s-mkg ${c}">${esc(kgText(art ? art.mhdKg : sum(l, 'mhdKg')))}</td>`
        + `<td class="s-registered">${esc(kgText(art ? art.incomingKg : sum(l, 'incomingKg')))}</td><td class="s-total-kg">${esc(kgText(art ? art.totalKg : sum(l, 'totalKg')))}</td>`; };
    const ohneVk = gruppen.has('') && gruppen.size === 1;
    const body = keys.map((k) => {
      const l = gruppen.get(k), offen = vkOffen.has(k), titel = k ? `${k} · ${namen[k] || 'VK-Gruppe ' + k}` : 'Ohne VK-Gruppe';
      return `<tbody class="vk-g${offen ? ' offen' : ''}" data-vk="${esc(k)}"><tr class="vk-h"><th scope="rowgroup"><button type="button" class="vk-auf" data-vkauf="${esc(k)}" aria-expanded="${offen}">`
        + `<span class="vk-pfeil" aria-hidden="true">▸</span><span class="vk-titel">${esc(titel)}</span><small>${fmtInt.format(l.length)} Artikel</small></button></th>${zellen(l)}</tr>`
        + l.map((a) => `<tr class="vk-a"${offen ? '' : ' hidden'}><td><span class="vk-nr">${esc(a.code)}</span>${esc(a.name)}${merkHTML(a)}</td>${zellen([a], a)}</tr>`).join('') + '</tbody>';
    }).join('');
    $('#stock-vk-body').innerHTML = `<div class="dlg-head"><div><h2 id="sv-title">Bestand nach VK-Gruppen</h2><p>Bestand vom ${B.stand.date ? esc(dmy(B.stand.date)) : '?'} · ${fmtInt.format(res.list.length)} Artikel in ${fmtInt.format(keys.length)} ${keys.length === 1 ? 'Gruppe' : 'Gruppen'}${stockQ || Object.keys(stockFilter).length ? ' · Auswahl aus Suche und Filter' : ''} · VK-Gruppe laut Artikelstammdaten</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        ${ohneVk ? '<p class="hint">Den Artikeln ist noch keine VK-Gruppe zugeordnet (Verwaltung → Artikelstammdaten).</p>' : ''}
        <div class="vk-werkzeug"><button type="button" class="btn sm" data-vkalle="1">Alle aufklappen</button><button type="button" class="btn sm" data-vkalle="0">Alle zuklappen</button>
          <label class="vk-sort">Reihenfolge <select id="vk-sort"><option value="nr"${vkSort === 'nr' ? ' selected' : ''}>VK-Gruppe (Nummer)</option><option value="totalKg"${vkSort === 'totalKg' ? ' selected' : ''}>Gesamt verfügbar</option><option value="kg"${vkSort === 'kg' ? ' selected' : ''}>Eingelagerter Bestand</option><option value="mhdKg"${vkSort === 'mhdKg' ? ' selected' : ''}>Menge kürz. MHD</option></select></label></div>
        <div class="vk-scroll"><table class="stab vktab"><thead><tr><th class="vk-g-t">VK-Gruppe / Artikel</th><th>Eingelagerter<br>Bestand</th><th>Kürz.<br>MHD</th><th>Menge kürz.<br>MHD</th><th>Erfasster<br>Bestand</th><th>Gesamt<br>verfügbar</th></tr></thead>
        ${body}<tfoot><tr class="st-total"><td>Gesamtsumme</td>${zellen(res.list).replace(/<td class="s-mhd[^"]*">[^<]*<\/td>/, '<td class="s-mhd"></td>')}</tr></tfoot></table></div>
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Schließen</button></div>`;
    if (!dlgSV.open) dlgSV.showModal();
  }
  dlgSV.addEventListener('click', (e) => {
    if (e.target.closest('[data-close]')) { dlgSV.close(); return; }
    const auf = e.target.closest('[data-vkauf]');
    if (auf) {
      const k = auf.dataset.vkauf, tb = auf.closest('tbody'), offen = !vkOffen.has(k);
      if (offen) vkOffen.add(k); else vkOffen.delete(k);
      tb.classList.toggle('offen', offen); auf.setAttribute('aria-expanded', String(offen));
      for (const tr of tb.querySelectorAll('tr.vk-a')) tr.hidden = !offen;
      return;
    }
    const alle = e.target.closest('[data-vkalle]');
    if (alle) {
      vkOffen.clear();
      if (alle.dataset.vkalle === '1') for (const tb of dlgSV.querySelectorAll('tbody[data-vk]')) vkOffen.add(tb.dataset.vk);
      openStockVk();
    }
  });
  dlgSV.addEventListener('change', (e) => { if (e.target.id === 'vk-sort') { vkSort = e.target.value; openStockVk(); } });
  const sortTh = (key, cls, label, mhd) => {
    const f = stockFilter[key];
    if (mhd) {   // MHD-Liste: fest nach kürzestem MHD sortiert, Filter bleiben
      const fest = key === 'mhd';
      return `<th class="${cls}${f ? ' gefiltert' : ''}" aria-sort="${fest ? 'ascending' : 'none'}"><span class="st-th"><span class="sort-btn fest${fest ? ' on' : ''}"${fest ? ' title="MHD-Liste: immer nach kürzestem MHD sortiert"' : ''}>${label}<span class="sort-ind" aria-hidden="true">${fest ? '▲' : ''}</span></span>`
        + `<button type="button" class="st-fbtn${f ? ' on' : ''}" data-sfilter="${key}" aria-haspopup="dialog" aria-label="Filtern: ${esc(ST_SPK[key].titel)}${f ? ' (Filter aktiv)' : ''}" title="${f ? esc(filterText(key)) : 'Filtern'}">${icon('filter', 'sm')}</button></span></th>`;
    }
    const on = stockSort && stockSort.key === key;
    const dir = on ? (stockSort.dir > 0 ? 'ascending' : 'descending') : 'none';
    return `<th class="${cls}${f ? ' gefiltert' : ''}" aria-sort="${dir}"><span class="st-th"><button type="button" class="sort-btn${on ? ' on' : ''}" data-ssort="${key}" title="Nach ${esc(label.replace('<br>', ' '))} sortieren">${label}<span class="sort-ind" aria-hidden="true">${on ? (stockSort.dir > 0 ? '▲' : '▼') : ''}</span></button>`
      + `<button type="button" class="st-fbtn${f ? ' on' : ''}" data-sfilter="${key}" aria-haspopup="dialog" aria-label="Sortieren und Filtern: ${esc(ST_SPK[key].titel)}${f ? ' (Filter aktiv)' : ''}" title="${f ? esc(filterText(key)) : 'Sortieren und Filtern'}">${icon('filter', 'sm')}</button></span></th>`;
  };
  const stockHead = (mhd = false) => `<tr>${sortTh('code', 's-code', 'Art.-Nr.', mhd)}${sortTh('name', 's-name', 'Art. Bezeichnung', mhd)}${sortTh('vk', 's-vk', `Aktueller Preis<br>${esc(stockWeekLabel('current'))}`, mhd)}${sortTh('prev', 's-prev', `Preis Vorwoche<br>${esc(stockWeekLabel('previous'))}`, mhd)}${sortTh('kg', 's-kg', 'Eingelagerter<br>Bestand', mhd)}${sortTh('mhd', 's-mhd', 'Kürz.<br>MHD', mhd)}${sortTh('mhdKg', 's-mkg', 'Menge kürz.<br>MHD', mhd)}${sortTh('incomingKg', 's-registered', 'Erfasster<br>Bestand', mhd)}${sortTh('totalKg', 's-total-kg', 'Gesamt<br>verfügbar', mhd)}${sortTh('zugaenge', 's-incoming', 'Erwartete<br>Zugänge', mhd)}</tr>`;
  /* Bezeichnung in der Liste: normal Angebotsbezeichnung mit Merkmalen darunter; in der MHD-Liste die volle Bezeichnung der
     Warenwirtschaft ohne Merkmalzeile (Inhaber, 03.11.2026) – wie in der MHD-Mail */
  const nameZelle = (a, mhd) => (mhd
    ? `<td class="s-name s-orig" title="${esc(stockOrigName(a))}${stockOrigName(a) !== a.name ? ` – im Angebot: ${esc(a.name)}` : ''}">${esc(stockOrigName(a))}</td>`
    : `<td class="s-name" title="${esc(a.name)}${a.merkmale ? ` · ${esc(a.merkmale)}` : ''}${a.nameImport ? ` – in der Bestandsliste: ${esc(a.nameImport)}` : ''}">${esc(a.name)}${merkHTML(a)}</td>`);
  const stockRow = (a, mhd = false) => `<tr class="srow" data-sidx="${a.idx}" tabindex="0">
      <td class="s-code">${esc(a.code)}</td>${nameZelle(a, mhd)}
      <td class="s-vk" data-l="Aktuell ${esc(stockWeekLabel('current'))}">${esc(stockPriceText(a.price))}</td>
      <td class="s-prev" data-l="Vorwoche ${esc(stockWeekLabel('previous'))}">${esc(stockPriceText(a.prevPrice))}</td>
      <td class="s-kg" data-l="Eingelagerter Bestand">${a.kg == null ? '—' : esc(kgText(a.kg))}</td>
      <td class="s-mhd ${a.cls}" data-l="Kürz. MHD">${esc(mhdShort(a.mhd))}</td><td class="s-mkg ${a.cls}" data-l="Menge kürz. MHD"><span>${mhdKgHTML(a)}</span></td>
      <td class="s-registered" data-l="Erfasster Bestand"><span class="s-reg">${esc(kgText(a.incomingKg))}${etaHTML(a)}</span></td><td class="s-total-kg" data-l="Gesamt verfügbar">${esc(kgText(a.totalKg))}</td>
      <td class="s-incoming" data-l="Erwartete Zugänge">${a.incoming.length ? `<button type="button" class="btn sm" data-incoming="${a.idx}" aria-haspopup="dialog" aria-label="Erwartete Zugänge für ${esc(a.name)} anzeigen">Zugänge (${a.incoming.length})</button>` : '—'}</td></tr>`;
  const totalRow = (label, list, cls) => `<tr class="${cls}"><td colspan="4">${esc(label)}</td><td class="s-kg" data-l="Eingelagerter Bestand">${esc(kgText(sum(list, 'kg')))}</td><td class="s-mhd"></td><td class="s-mkg" data-l="Menge kürz. MHD">${esc(kgText(sum(list, 'mhdKg')))}</td><td class="s-registered" data-l="Erfasster Bestand">${esc(kgText(sum(list, 'incomingKg')))}</td><td class="s-total-kg" data-l="Gesamt verfügbar">${esc(kgText(sum(list, 'totalKg')))}</td><td class="s-incoming"></td></tr>`;
  function stockTableHTML(res) {
    const mhd = res.flat;   // flache Liste = Suche „MHD“
    const rows = (list) => list.map((a) => stockRow(a, mhd)).join('');
    let body;
    if (res.flat) body = `<tbody>${rows(res.list)}</tbody>`;
    else body = res.groups.map((g, i) => `<tbody class="wg">${i ? '<tr class="wg-gap" aria-hidden="true"><td colspan="10"></td></tr>' : ''}<tr class="wg-h"><td colspan="10">${esc(g.label)}</td></tr>${rows(g.items)}${totalRow('Summe ' + g.label, g.items, 'wg-sum')}</tbody>`).join('');
    return `<table class="stab${res.flat ? ' flat' : ''}"><thead>${stockHead(mhd)}</thead>${body}<tfoot>${totalRow('Gesamtsumme', res.list, 'st-total')}</tfoot></table>`;
  }
  const legendHTML = () => `<div class="mhd-legend" aria-label="MHD-Kennzeichnung">${B.mhdStufen.map((s) => `<span class="${s.cls}">${s.cls === 'mhd-past' ? SKULL + ' ' : ''}${s.name}</span>`).join('')}</div>`;

  async function renderStockView() {
    const host = $('#view-stock');
    if (!B.geladen) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Bestand wird geladen …</div>';
    try { await B.laden(true); } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    if (!B.stand) {
      host.innerHTML = `<div class="ed-empty"><h3>Noch kein Bestand übernommen</h3><p>Laden Sie die Bestandsliste aus WinAB hoch (z. B. „Bestand_16.10.26.XLS“). Mengen und MHD erscheinen nur hier im Eingabebereich – nie auf der öffentlichen Angebotsseite.</p>
        ${nurAnsicht() ? '' : `<div class="row-actions"><button type="button" class="btn primary" data-st="import">${icon('upload')}Bestandsliste hochladen</button></div>`}</div>`;
      return;
    }
    const age = B.stand.date ? Math.round((Date.parse(isoToday() + 'T12:00:00Z') - Date.parse(B.stand.date + 'T12:00:00Z')) / 864e5) : null;
    host.innerHTML = `
      <div class="st-info${age != null && age > 2 ? ' old' : ''}">
        <div><span class="st-kopf"><strong>Bestand vom ${B.stand.date ? esc(dmy(B.stand.date)) : 'unbekannten Datum'}</strong>${age != null && age > 2 ? ` <span class="st-age">· ${age} Tage alt</span>` : ''}</span><span class="sub">${esc(B.stand.source || '')}${B.stand.importedAt ? ` · übernommen ${esc(dateTime(B.stand.importedAt))}${B.stand.importedBy ? ' von ' + esc(B.stand.importedBy) : ''}` : ''} · Mengenstand aus dem letzten Import</span><span class="sub">Preise: gespeicherte Wochenstände des Standardangebots, €/kg (abweichende Preisbasis ausdrücklich angegeben). Eingelagert = im Lager. Erfasst = noch nicht eingetroffen. Gesamt verfügbar = eingelagerter + erfasster Bestand.</span></div>
        ${legendHTML()}
      </div>
      <div class="ed-toolbar">
        <div class="search">${icon('search')}<input id="st-q" type="search" autocomplete="off" placeholder="Nummer, Bezeichnung … oder „MHD“" aria-label="Bestand durchsuchen" value="${esc(stockQ)}"></div>
        <span class="ed-hint" id="st-count"></span>
        <span class="st-actions">
          <button type="button" class="btn" data-st="vk" title="Aktuelle Auswahl je VK-Gruppe der Artikelstammdaten (mit Summen)" aria-haspopup="dialog">${icon('list')}VK-Gruppen</button>
          <button type="button" class="btn st-filterknopf" data-st="filter" aria-haspopup="dialog">${icon('filter')}Filter<span class="st-fzahl" id="st-fzahl"></span></button>
          ${may('bestand.mhd_senden') ? `<button type="button" class="btn primary" data-st="mhdmail" title="MHD-Liste (Artikel mit MHD bis ${esc(dmy(isoToday(mhdTage())))}) per E-Mail an den Verkauf – als Bild und Excel-Datei">${icon('mail')}MHD an Verkauf</button>` : ''}
          <button type="button" class="btn" data-st="print">${icon('print')}Drucken</button>
          <button type="button" class="btn" data-st="pdf" title="PDF ohne Preise, erfassten Bestand, Gesamt verfügbar und erwartete Zugänge">${icon('file')}PDF</button>
          <button type="button" class="btn" data-st="csv">${icon('download')}CSV</button>
          ${nurAnsicht() ? '' : `<button type="button" class="btn primary" data-st="import">${icon('upload')}Bestand hochladen</button>`}
        </span>
      </div>
      <div id="st-list"></div>`;
    renderStockList();
  }
  function renderStockList() {
    const host = $('#st-list');
    if (!host || !B.stand) return;
    const res = stockResult(stockQ);
    const mq = isMhdQuery(stockQ), nf = Object.keys(stockFilter).length;
    $('#st-count').innerHTML = mq
      ? `<strong>${fmtInt.format(res.list.length)}</strong> Artikel mit MHD bis ${esc(dmy(isoToday(mhdTage())))} (früheste zuerst)${nf ? ' · gefiltert' : ''}`
      : `<strong>${fmtInt.format(res.list.length)}</strong> von ${fmtInt.format(stockItems().length)} Artikeln${nf ? ' · gefiltert' : stockQ ? '' : ' · Tipp: „MHD“ eingeben'}`;
    const fz = $('#st-fzahl'); if (fz) fz.textContent = nf ? String(nf) : '';
    // Summenzeile der angezeigten Artikel (Modul Bestand: StockCore.bestandSummen; € nur mit EK-Recht, der Server liefert sonst keinen EK)
    const summe = res.list.length ? S.summenZeileHTML(S.bestandSummen(res.list), may('bestand.einkaufspreise'), B.mhdStufen.find((s) => s.cls === 'mhd-0-4')) : '';
    host.innerHTML = summe + filterLeiste() + (res.list.length ? `<div class="gcard st-card">${stockTableHTML(res)}</div>`
      : `<div class="ed-empty"><h3>Keine Treffer</h3><p>${nf ? 'Kein Artikel passt zu Suche und Filtern.' : mq ? `Kein Artikel mit MHD in den nächsten ${mhdTage()} Tagen oder bereits abgelaufen.` : 'Kein Artikel, dessen Nummer oder Bezeichnung zum Suchbegriff passt.'}</p></div>`);
  }
  $('#view-stock').addEventListener('input', (e) => {
    if (e.target.id === 'st-q') { clearTimeout(qTimer); qTimer = setTimeout(() => { stockQ = e.target.value.trim(); renderStockList(); }, 120); }
  });
  $('#view-stock').addEventListener('click', (e) => {
    const fb = e.target.closest('[data-sfilter]');
    if (fb) { if (!stPop.hidden && stPop.dataset.key === fb.dataset.sfilter) stPopZu(false); else stPopZeigen(fb.dataset.sfilter, fb); return; }
    const weg = e.target.closest('[data-fweg]');
    if (weg) { if (weg.dataset.fweg === '*') stockFilter = {}; else delete stockFilter[weg.dataset.fweg]; stPopZu(false); renderStockList(); $('#st-q')?.focus(); return; }
    const sb = e.target.closest('[data-ssort]');
    if (sb) {
      const key = sb.dataset.ssort;
      // 1. Klick aufsteigend, 2. absteigend, 3. zurück zur Standardsortierung
      if (!stockSort || stockSort.key !== key) stockSort = { key, dir: key === 'kg' || key === 'mhdKg' ? -1 : 1 };
      else if (stockSort.dir === (key === 'kg' || key === 'mhdKg' ? -1 : 1)) stockSort = { key, dir: -stockSort.dir };
      else stockSort = null;
      store.set('stockSort', stockSort);
      renderStockList();
      $(`#st-list [data-ssort="${key}"]`)?.focus();
      return;
    }
    const b = e.target.closest('[data-st]');
    if (b) {
      const a = b.dataset.st;
      if (a === 'import') { if (!nurAnsicht()) $('#stock-file-input').click(); }
      if (a === 'print') printStock();
      if (a === 'mhdmail') mhdAnVerkauf(b);
      if (a === 'vk') openStockVk();
      if (a === 'filter') openStockFilter();
      if (a === 'pdf') stockPDF(b);
      if (a === 'csv') stockCSV();
      return;
    }
    const incoming = e.target.closest('[data-incoming]');
    if (incoming) { openStockIncoming(+incoming.dataset.incoming); return; }
    const tr = e.target.closest('tr.srow');
    if (tr) openStockItem(+tr.dataset.sidx);
  });
  $('#view-stock').addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('tr.srow')) openStockItem(+e.target.dataset.sidx); });

  /* Detail: Partien eines Artikels */
  const dlgSA = $('#dlg-stock-item');
  function openStockIncoming(idx) {
    const a = stockItems()[idx];
    if (!a) return;
    $('#stock-item-body').innerHTML = `<div class="dlg-head"><div><h2 id="sa-title">Erwartete Zugänge</h2><p>${esc(a.code)} · ${esc(bezeichnungLang(a))}</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body"><p class="hint">Status „erfasst“ · Stand ${B.stand.date ? esc(dmy(B.stand.date)) : 'unbekannt'} · noch nicht im eingelagerten Bestand enthalten.</p>${lotTableHTML(a.incoming, true)}</div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Schließen</button></div>`;
    dlgSA.showModal();
  }
  /* Partien eines Artikels mit Summe (Kolli, Kg netto) und – mit Recht „bestand.einkaufspreise“ – EK-Preis je Partie.
     In der Summenzeile steht beim EK der nach kg gewichtete Durchschnitt der Partien mit Preis. */
  const eur = (v) => F.euroKg(Math.round(v * 100) / 100);   // EK-Preis je kg
  /* zugang = erwartete Zugänge (Status „erfasst“): dieselbe Tabelle, Datumsspalte „ETA“ (auch am Handy sichtbar),
     fehlendes MHD als „—“ (meist noch nicht bekannt), Klasse zutab statt lottab */
  function lotTableHTML(lots, zugang = false, marke = null) {
    const mitEk = may('bestand.einkaufspreise');
    const dCls = zugang ? 'lot-eta' : 'lot-ank';
    const ohneMhd = zugang ? '<span class="muted">—</span>' : '<span class="muted">ohne MHD</span>';
    const datum = (l) => (l.arrival ? esc(dmy(l.arrival)) : zugang ? '<span class="muted">ETA unbekannt</span>' : '—');
    const kolli = lots.filter((l) => Number.isFinite(l.kolli));
    const ekLots = lots.filter((l) => Number.isFinite(l.ek) && l.ek > 0 && Number.isFinite(l.kg) && l.kg > 0);   // 0 = kein Preis hinterlegt
    const ekKg = ekLots.reduce((t, l) => t + Math.round(l.kg * 1000), 0);
    const ekAvg = ekKg ? ekLots.reduce((t, l) => t + l.ek * Math.round(l.kg * 1000), 0) / ekKg : null;
    const mitMarke = marke ?? lots.some((l) => l.marke);   // Bestand vor der Marken-Spalte: Spalte weglassen; im Detail für beide Tabellen gleich
    const row = (l) => `<tr>${mitMarke ? `<td class="lot-marke">${l.marke ? esc(l.marke) : '<span class="muted">—</span>'}</td>` : ''}<td class="ch-code">${esc(l.lot || '—')}${mitMarke && l.marke ? `<small class="lot-marke-sub">${esc(l.marke)}</small>` : ''}</td><td class="${dCls}">${datum(l)}</td><td class="${mhdClass(l.mhd)}">${l.mhd ? esc(dmy(l.mhd)) : ohneMhd}</td><td class="num">${l.kolli == null ? '—' : esc(fmtInt.format(l.kolli))}</td><td class="num">${esc(kgText(l.kg))}</td>${mitEk ? `<td class="num lot-ek">${Number.isFinite(l.ek) && l.ek > 0 ? esc(eur(l.ek)) : '<span class="muted">—</span>'}</td>` : ''}</tr>`;
    return `<div class="lot-scroll"><table class="etab ${zugang ? 'zutab' : 'lottab'}"><thead><tr>${mitMarke ? '<th class="lot-marke">Marke</th>' : ''}<th>Partie</th><th class="${dCls}">${zugang ? 'ETA' : 'Ankunft'}</th><th>MHD</th><th class="num">Kolli</th><th class="num">Netto</th>${mitEk ? '<th class="num" title="Einkaufspreis je kg">EK-Preis</th>' : ''}</tr></thead><tbody>
          ${lots.map(row).join('')}
        </tbody>${lots.length ? `<tfoot><tr class="lot-sum">${mitMarke ? '<td class="lot-marke"></td>' : ''}<td>Summe</td><td class="${dCls}"></td><td></td><td class="num">${kolli.length ? esc(fmtInt.format(sum(kolli, 'kolli'))) : '—'}</td><td class="num">${esc(kgText(sum(lots, 'kg')))}</td>${mitEk ? `<td class="num lot-ek" title="nach kg gewichteter Durchschnitt">${ekAvg == null ? '<span class="muted">—</span>' : 'Ø ' + esc(eur(ekAvg))}</td>` : ''}</tr></tfoot>` : ''}</table></div>
        ${mitEk && lots.length && !ekLots.length && !zugang ? '<p class="hint" style="margin:6px 0 0">EK-Preise erscheinen ab der nächsten hochgeladenen Bestandsliste (Spalte „Preis“/„EKPreis“).</p>' : ''}
        ${mitEk && ekLots.length && ekLots.length < lots.length ? `<p class="hint lot-ek-hinweis" style="margin:6px 0 0">Ø EK-Preis aus ${ekLots.length} von ${plural(lots.length, 'Partie', 'Partien')} – ${plural(lots.length - ekLots.length, 'Partie', 'Partien')} ohne Einkaufspreis ${lots.length - ekLots.length === 1 ? 'zählt' : 'zählen'} nicht mit.</p>` : ''}`;
  }
  function openStockItem(idx) {
    const a = stockItems()[idx];
    if (a) zeigeStockKarte(a);
  }
  /* Artikelkarte des Bestands – aus der Bestandsliste und aus dem Angebot (openBestandKarte) */
  function zeigeStockKarte(a) {
    const gname = (id) => (B.entwurf.groups.find((g) => g.id === id) || {}).name || '';
    const marke = a.lots.some((l) => l.marke) || a.incoming.some((d) => d.marke);   // gleiche Spalten in beiden Tabellen
    const offerTxt = a.offer.length
      ? a.offer.map((o) => `${esc(priceShort(o.price))}${o.price.label ? ' (' + esc(o.price.label) + ')' : ''} <span class="muted">· ${esc(gname(o.groupId))}</span>`).join('<br>')
      : '<span class="muted">nicht im aktuellen Angebot</span>';
    $('#stock-item-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="sa-title">${esc(a.name)}</h2>${a.merkmale ? `<p class="s-merk-d">${esc(a.merkmale)}</p>` : ''}<p>Art.-Nr. ${esc(a.code)} · ${esc(a.wg.label)} · Bestand vom ${B.stand.date ? esc(dmy(B.stand.date)) : '?'}</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        <div class="cmp-stats hstats">
          <div><span>Eingelagerter Bestand</span><strong>${a.kg == null ? '—' : esc(kgText(a.kg))}</strong></div>
          <div><span>Kürzestes MHD</span><strong class="${a.cls}">${esc(mhdShort(a.mhd))}</strong></div>
          <div><span>Menge kürz. MHD</span><strong class="${a.cls}">${mhdKgHTML(a)}</strong></div>
          <div><span>Aktuell ${esc(stockWeekLabel('current'))}</span><strong>${esc(stockPriceText(a.price))}</strong></div>
          <div><span>Vorwoche ${esc(stockWeekLabel('previous'))}</span><strong>${esc(stockPriceText(a.prevPrice))}</strong></div>
          <div><span>Erfasster Bestand</span><strong>${esc(kgText(a.incomingKg))}</strong></div><div><span>Gesamt verfügbar</span><strong>${esc(kgText(a.totalKg))}</strong></div>
        </div>
        <h3 class="d-h"><span>Erwartete Zugänge (Status „erfasst“)</span><span>${plural(a.incoming.length, 'Lieferung', 'Lieferungen')}</span></h3>
        ${a.incoming.length ? lotTableHTML(a.incoming, true, marke) : '<p class="muted" style="margin:0">keine erwarteten Zugänge</p>'}
        <h3 class="d-h"><span>Eingelagerte Partien</span><span>${plural(a.lots.length, 'Partie', 'Partien')}</span></h3>
        ${a.lots.length ? lotTableHTML(a.lots, false, marke) : '<p class="muted" style="margin:0">keine eingelagerten Partien</p>'}
        <h3 class="d-h"><span>Im Angebot (Entwurf KW ${esc(B.entwurf.meta.week || '?')})</span></h3>
        <p style="margin:0">${offerTxt}</p>
      </div>`;
    if (!dlgSA.open) dlgSA.showModal();
  }
  /* Dieselbe Karte im Angebot (Wunsch Inhaber 06.11.2026): Klick auf den Bestand oder eine freie Fläche der Artikelzeile.
     Nur mit „bestand.sehen“ (der Server prüft es beim Laden ebenso, EK-Preise nur mit „bestand.einkaufspreise“).
     Artikel ohne Bestand und ohne erwartete Zugänge zeigen die Karte mit leeren Werten. */
  async function openBestandKarte(it) {
    if (!B.karteMoeglich(it)) return;
    try { await B.laden(); } catch (e) { toast(e.message || 'Bestand konnte nicht geladen werden.', 'err'); return; }
    if (!B.stand) { toast('Es ist noch kein Bestand übernommen.'); return; }
    const key = S.normCode(it.code);
    const a = stockItems().find((x) => S.normCode(x.code) === key)
      || stockZeile({ code: it.code, name: (W.stammdaten.artikel(it.code) || {}).name || it.name, merkmale: '', kg: null, mhd: null, mhdKg: null, lots: [], incoming: [] }, -1, stockMaps());
    zeigeStockKarte(a);
  }

  /* Bestand im Artikel-Dialog des Angebots */
  async function fillItemStock(it) {
    const slot = $('#item-stock');
    if (!slot) return;
    try { await B.laden(); } catch { return; }
    if (!B.stand || !$('#item-stock')) return;
    const a = it.code && B.stand.articles.find((x) => S.normCode(x.code) === S.normCode(it.code));
    const cls = a ? mhdClass(a.mhd) : '';
    $('#item-stock').innerHTML = `<span>Bestand (Stand ${B.stand.date ? esc(mhdShort(B.stand.date)) : '?'}, nur intern)</span>` + (a
      ? `<div class="item-stock">${esc(kgText(a.kg))} verfügbar · kürz. MHD <strong class="${cls}">${esc(mhdShort(a.mhd))}</strong> · <strong class="${cls}">${mhdKgHTML(a)}</strong></div>`
      : `<div class="muted" style="font-size:13px">${it.code ? 'Kein eingelagerter Bestand zu dieser Artikelnummer.' : 'Ohne Artikelnummer kein Bestandsabgleich.'}</div>`);
  }

  /* Bestandsliste lesen (Leser des Moduls Bestand: stock-core.js) – hier und in der Importzentrale */
  async function stockAusDatei(file) {
    if (file.size > 30 * 1024 * 1024) throw new Error('Die Datei ist größer als 30 MB.');
    const r = S.parseStockWorkbook(await S.readStockWorkbook(await file.arrayBuffer(), file.name), file.name);
    if (!r.articles.length && !r.incoming.length) throw new Error('Keine eingelagerten Partien oder erwarteten Zugänge gefunden.');
    return r;
  }

  /* Bestandsliste hochladen */
  const dlgSI = $('#dlg-stock-import');
  let stockPending = null;
  $('#stock-file-input').addEventListener('change', (e) => { const f = e.target.files[0]; e.target.value = ''; if (f) stockImportFile(f); });
  async function stockImportFile(file) {
    if (nurAnsicht()) return;
    stockPending = null;
    const head = (t, sub) => `<div class="dlg-head"><div><h2 id="si-title">${t}</h2>${sub ? `<p>${sub}</p>` : ''}</div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>`;
    $('#stock-import-body').innerHTML = `${head('Bestandsliste', esc(file.name))}<div class="dlg-body"><div class="loading"><div class="spinner"></div>Datei wird gelesen …</div></div>`;
    if (!dlgSI.open) dlgSI.showModal();
    try {
      const r = await stockAusDatei(file);
      stockPending = r;
      try { await B.laden(); } catch { /* ignore */ }
      const total = sum(r.articles, 'kg');
      const other = Object.entries(r.stats.other).map(([k, v]) => `${fmtInt.format(v)} × „${esc(k)}“`).join(', ');
      const soon = r.articles.filter((a) => a.mhd && a.mhd <= isoToday(mhdTage())).length;
      $('#stock-import-body').innerHTML = `${head('Bestandsliste prüfen', esc(file.name))}
        <div class="dlg-body">
          <div class="imp-sum">
            <div><span>Artikel mit Bestand</span><strong>${fmtInt.format(r.articles.length)}</strong></div>
            <div><span>Eingelagert</span><strong>${esc(kgText(total))}</strong></div>
            <div><span>MHD ≤ ${mhdTage()} Tage</span><strong>${fmtInt.format(soon)}</strong></div>
          </div>
          <label class="fld" style="max-width:220px"><span>Bestandsdatum</span><input type="date" id="si-date" value="${esc(r.date || isoToday())}" required></label>
          <ul class="issues">
            <li class="info"><span class="lvl">Info</span><span>Berücksichtigt: ${plural(r.stats.stored, 'Partie', 'Partien')} mit Status „eingelagert“ und ${plural(r.stats.expected, 'erwarteter Zugang', 'erwartete Zugänge')} mit Status „erfasst“ (separat, nicht im Bestand).${other ? ` Nicht berücksichtigt: ${other}.` : ''}</span></li>
            ${r.stats.skipped ? `<li class="info"><span class="lvl">Info</span><span>${plural(r.stats.skipped, 'Zeile', 'Zeilen')} ohne gültige Artikelnummer oder Menge übersprungen (z. B. „Etiketten“).</span></li>` : ''}
            ${r.stats.noMhd ? `<li class="info"><span class="lvl">Info</span><span>${plural(r.stats.noMhd, 'eingelagerte Partie', 'eingelagerte Partien')} ohne MHD – ${r.stats.noMhd === 1 ? 'zählt' : 'zählen'} zur verfügbaren Menge, nicht zum kürzesten MHD.</span></li>` : ''}
            ${!r.date ? '<li class="info"><span class="lvl">Info</span><span>Bestandsdatum: heute – die Liste gilt für den Tag des Hochladens (die Datei enthält kein Datum).</span></li>' : ''}
            ${B.stand ? `<li class="info"><span class="lvl">Info</span><span>Ersetzt den bisherigen Bestand vom ${B.stand.date ? esc(dmy(B.stand.date)) : '?'} (${fmtInt.format(B.stand.articles.length)} Artikel).</span></li>` : ''}
          </ul>
          <p class="hint">Mengen und MHD sind nur im Eingabebereich sichtbar, nicht auf der öffentlichen Angebotsseite.</p>
        </div>
        <div class="dlg-foot"><button type="button" class="btn" data-si="again">Andere Datei</button><span class="spacer"></span><button type="button" class="btn" data-close>Abbrechen</button><button type="button" class="btn primary" data-si="apply">${icon('check')}Bestand übernehmen</button></div>`;
    } catch (ex) {
      $('#stock-import-body').innerHTML = `${head('Bestandsliste nicht lesbar', esc(file.name))}<div class="dlg-body"><div class="err-box">${esc(ex.message || String(ex))}</div><p class="hint">Erwartet wird die Bestandsliste aus WinAB als CSV (Semikolon getrennt) oder Excel (.xls, .xlsx) mit den Spalten Art. Nr., Bezeichnung, Status, MHD und netto.</p></div>
        <div class="dlg-foot"><button type="button" class="btn" data-close>Schließen</button><button type="button" class="btn primary" data-si="again">Andere Datei wählen</button></div>`;
    }
  }
  dlgSI.addEventListener('click', async (e) => {
    const a = e.target.closest('[data-si]')?.dataset.si;
    if (a === 'again') { $('#stock-file-input').click(); return; }
    if (a !== 'apply' || !stockPending) return;
    const date = $('#si-date').value;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) { $('#si-date').focus(); return; }
    const btn = e.target.closest('[data-si]');
    btn.disabled = true;
    try {
      const r = await api('stock_import', { body: { date, source: stockPending.source, articles: stockPending.articles, incoming: stockPending.incoming } });
      B.uebernehmen(r.stock); stockPending = null;
      dlgSI.close();
      toast(`Bestand vom ${dmy(date)} übernommen: ${plural(B.stand.articles.length, 'Artikel', 'Artikel')}.`, 5000);
      if (W.ansicht === 'stock') renderStockView(); else setView('stock');
    } catch (ex) {
      btn.disabled = false;
      $('#stock-import-body .dlg-body').insertAdjacentHTML('afterbegin', `<p class="err-box" style="margin:0 0 12px">${esc(ex.message)}</p>`);
    }
  });

  /* CSV (aktuelle Auswahl) */
  function stockCSV() {
    const res = stockResult(stockQ);
    const q = csvCell;
    const n2 = (v) => (v == null || !Number.isFinite(v) ? '' : fmtKg.format(v).replace(/\./g, ''));
    const lines = [['Art.-Nr.', 'Bezeichnung', `Aktuell ${stockWeekLabel('current')}`, `Vorwoche ${stockWeekLabel('previous')}`, 'Eingelagerter Bestand kg', 'Kürz. MHD', 'Kg kürz. MHD', 'Erfasster Bestand kg', 'Gesamt verfügbar kg', 'Erwartete Zugänge (Menge kg / ETA / Partie)', 'Warengruppe', 'Bestand vom'].map(q).join(';')];
    for (const a of res.list) lines.push([a.code, res.flat ? stockOrigName(a) : bezeichnungLang(a), stockPriceText(a.price), stockPriceText(a.prevPrice), n2(a.kg), mhdShort(a.mhd).replace('—', ''), n2(a.mhdKg), n2(a.incomingKg), n2(a.totalKg), a.incoming.map((d) => `${n2(d.kg)} kg / ${d.arrival ? dmy(d.arrival) : 'ETA unbekannt'} / ${d.lot || '—'}`).join(' | '), a.wg.label, B.stand.date ? dmy(B.stand.date) : ''].map(q).join(';'));
    const blob = new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const el = document.createElement('a');
    el.href = URL.createObjectURL(blob);
    el.download = `Bestand_${B.stand.date || isoToday()}${isMhdQuery(stockQ) ? '_MHD' : stockQ || Object.keys(stockFilter).length ? '_Auswahl' : ''}.csv`;
    document.body.appendChild(el); el.click(); el.remove();
    setTimeout(() => URL.revokeObjectURL(el.href), 2000);
  }
  /* PDF zum Weitergeben (Server, lib/bestand-pdf.php): nur Art.-Nr., Bezeichnung, eingelagerter Bestand, kürzestes MHD,
     Menge kürz. MHD – ohne Preise, erfassten Bestand, Gesamt verfügbar und Zugänge. Auswahl, Reihenfolge und Gruppen wie
     angezeigt; die Mengen nimmt der Server aus dem gespeicherten Bestand. */
  async function stockPDF(btn) {
    const res = stockResult(stockQ);
    const rows = [];
    if (res.flat) for (const a of res.list) rows.push({ c: a.code });
    else for (const g of res.groups) { rows.push({ g: g.label }); for (const a of g.items) rows.push({ c: a.code }); }
    if (btn) btn.disabled = true;
    try {
      const r = await apiPdf('stock_pdf', { rows, q: isMhdQuery(stockQ) ? '' : stockQ, mhd: isMhdQuery(stockQ), filter: filterAlle().slice(0, 160) });
      if (!r) return;
      const name = r.name || `Bestand_${B.stand.date || isoToday()}.pdf`;
      const url = URL.createObjectURL(r.blob);
      const el = document.createElement('a');
      el.href = url; el.download = name;
      document.body.appendChild(el); el.click(); el.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
      toast(`PDF „${name}“ erstellt.`);
    } catch (e) {
      toast(e.message || 'PDF konnte nicht erstellt werden.');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  /* ---------- MHD-Liste an den Verkauf (Server: stock_mhd_senden, lib/bestand-mhd.php) ----------
     Immer die Liste der Suche „MHD“ (kürzestes MHD bis heute + mhdTage(), früheste zuerst), unabhängig von der aktuellen Suche.
     Der Browser zeichnet das Bild für die E-Mail; Excel, Zahlen und Empfänger kommen vom Server. */
  const mhdListe = () => { const lim = isoToday(mhdTage()); return stockItems().filter((a) => a.mhd && a.mhd <= lim).sort((a, b) => a.mhd.localeCompare(b.mhd) || byCode(a, b)); };
  /* Bild für die E-Mail: Schrift wie in der Anwendung (14 px), Spalten knapp, damit das Bild in der E-Mail in Originalgröße
     (Breite = Rückgabe „breite“, CSS-Pixel) gut lesbar ist; gezeichnet in dreifacher Auflösung (scharf beim Vergrößern),
     bei sehr langen Listen in doppelter (Größengrenzen des Servers: lib/bestand-mhd.php). Rückgabe { bild, breite }. */
  function mhdBild(list) {
    const preise = !!B.preise?.allowed, ZH = 32, KH = 46, RAND = 18;
    const sp = [['Art.-Nr.', 80, 'l', (a) => a.code], ['Bezeichnung', 340, 'l', stockOrigName, false, (a) => a.merkmale]];   // Originalbezeichnung (Inhaber 03.11.2026)
    if (preise) sp.push([`Aktueller Preis ${stockWeekLabel('current')}`, 120, 'r', (a) => stockPriceText(a.price)], [`Preis Vorwoche ${stockWeekLabel('previous')}`, 120, 'r', (a) => stockPriceText(a.prevPrice)]);
    sp.push(['Eingelagerter Bestand', 118, 'r', (a) => kgText(a.kg)], ['Kürz. MHD', 86, 'c', (a) => mhdShort(a.mhd), true], ['Menge kürz. MHD', 124, 'r', (a) => (a.cls === 'mhd-past' ? '\u2620 ' : '') + kgText(a.mhdKg), true],
      ['Erfasster Bestand', 118, 'r', (a) => kgText(a.incomingKg)], ['Nächste ETA', 84, 'c', (a) => (a.nextEta ? mhdShort(a.nextEta.t) : '—')], ['Gesamt verfügbar', 118, 'r', (a) => kgText(a.totalKg)]);
    const breite = RAND * 2 + sp.reduce((s, c) => s + c[1], 0), kopfH = 74, hoehe = kopfH + KH + (list.length + 1) * ZH + RAND;
    const S = hoehe * 3 <= 30000 && breite * hoehe * 9 <= 32e6 ? 3 : 2;
    const cv = document.createElement('canvas'); cv.width = breite * S; cv.height = hoehe * S;
    const g = cv.getContext('2d'); g.scale(S, S);
    const FONT = '-apple-system, "Segoe UI", Roboto, Arial, sans-serif';
    g.fillStyle = '#ffffff'; g.fillRect(0, 0, breite, hoehe);
    g.fillStyle = '#1b1a18'; g.font = `700 19px ${FONT}`; g.textBaseline = 'middle';
    g.fillText(`${B.firma ? B.firma + ' · ' : ''}MHD-Liste vom ${dmy(isoToday())}`, RAND, 26);
    g.fillStyle = '#666'; g.font = `13.5px ${FONT}`;
    g.fillText(`${list.length} Artikel mit MHD bis ${dmy(isoToday(mhdTage()))} (früheste zuerst) · Bestand vom ${B.stand.date ? dmy(B.stand.date) : '?'} · intern – nicht zur Weitergabe`, RAND, 52);
    const text = (s, x, w, y, ausr) => {
      let t = String(s ?? '');
      if (g.measureText(t).width > w - 12) { while (t.length > 1 && g.measureText(t + '…').width > w - 12) t = t.slice(0, -1); t += '…'; }
      g.textAlign = ausr === 'r' ? 'right' : ausr === 'c' ? 'center' : 'left';
      g.fillText(t, ausr === 'r' ? x + w - 6 : ausr === 'c' ? x + w / 2 : x + 6, y);
    };
    // Kopfzeile (zweizeilig umbrochen)
    let x = RAND, y = kopfH;
    g.fillStyle = '#f3f1ee'; g.fillRect(RAND, y, breite - 2 * RAND, KH);
    g.fillStyle = '#1b1a18'; g.font = `700 12.5px ${FONT}`;
    for (const [t, w, ausr] of sp) {
      const worte = t.split(' '), zeilen = [];
      for (const wo of worte) { const z = zeilen[zeilen.length - 1]; if (z && g.measureText(z + ' ' + wo).width < w - 12) zeilen[zeilen.length - 1] = z + ' ' + wo; else zeilen.push(wo); }
      zeilen.slice(0, 2).forEach((z, i) => text(z, x, w, y + KH / 2 + (zeilen.length > 1 ? (i ? 8 : -8) : 0), ausr));
      x += w;
    }
    g.fillStyle = '#999'; g.fillRect(RAND, y + KH - 1, breite - 2 * RAND, 1.5);
    y += KH;
    list.forEach((a, i) => {
      x = RAND;
      for (const [, w, ausr, wert, mhd, merk] of sp) {
        const f = mhd && B.mhdStufen.find((s) => s.cls === a.cls)?.farbe;
        if (f) { g.fillStyle = f[0]; g.fillRect(x, y, w, ZH); }
        g.fillStyle = f ? f[1] : '#1b1a18'; g.font = `${f ? 700 : 400} 14px ${FONT}`;
        text(wert(a), x, w, y + ZH / 2, ausr);
        // Merkmale aus den Stammdaten grau hinter der Bezeichnung, soweit Platz ist
        const nb = merk && merk(a) ? Math.min(g.measureText(String(wert(a) ?? '')).width, w - 12) : 0, rest = w - 22 - nb;
        if (nb && rest > 30) { g.fillStyle = '#77716a'; g.font = `400 12.5px ${FONT}`; text(merk(a), x + nb + 10, rest + 12, y + ZH / 2, 'l'); }
        x += w;
      }
      g.fillStyle = '#e4e2de'; g.fillRect(RAND, y + ZH - 1, breite - 2 * RAND, 1);
      y += ZH;
    });
    // Gesamtsumme
    g.fillStyle = '#f3f1ee'; g.fillRect(RAND, y, breite - 2 * RAND, ZH);
    g.fillStyle = '#333'; g.fillRect(RAND, y, breite - 2 * RAND, 1.5);
    x = RAND; g.fillStyle = '#1b1a18'; g.font = `700 14px ${FONT}`;
    const summe = { 'Eingelagerter Bestand': 'kg', 'Menge kürz. MHD': 'mhdKg', 'Erfasster Bestand': 'incomingKg', 'Gesamt verfügbar': 'totalKg' };
    for (const [t, w, ausr] of sp) {
      if (t === 'Art.-Nr.') text('Gesamtsumme', x, 300, y + ZH / 2, 'l');
      else if (summe[t]) text(kgText(sum(list, summe[t])), x, w, y + ZH / 2, ausr);
      x += w;
    }
    // nur die Base64-Daten ohne „data:image/png;base64,“: „;base64“ hält die Firewall von bunny.net (Regel 932235) für einen
    // Shell-Befehl und blockiert die Anfrage mit 403 (25.11.2026); der Server nimmt beides (mhd_bild_pruefen)
    return { bild: cv.toDataURL('image/png').slice('data:image/png;base64,'.length), breite };
  }
  async function mhdAnVerkauf(btn) {
    const list = mhdListe();
    if (!list.length) { toast(`Kein Artikel mit MHD in den nächsten ${mhdTage()} Tagen oder bereits abgelaufen – es gibt nichts zu senden.`, 5000); return; }
    if (!(await confirmBox('MHD-Liste an den Verkauf senden?', `${esc(fmtInt.format(list.length))} Artikel mit MHD bis ${esc(dmy(isoToday(mhdTage())))} gehen als Bild in der E-Mail und als Excel-Datei im Anhang an die Empfänger, die unter Verwaltung → E-Mail → Benachrichtigungen („MHD-Liste an den Verkauf“) eingetragen sind.`, 'Senden'))) return;
    if (btn) btn.disabled = true;
    try {
      const r = await api('stock_mhd_senden', { body: { codes: list.map((a) => a.code), ...mhdBild(list) } });
      const bad = r.results.filter((x) => !x.ok);
      toast(`MHD-Liste (${fmtInt.format(r.artikel)} Artikel) gesendet an ${r.results.filter((x) => x.ok).map((x) => x.to).join(', ')}${bad.length ? ` – nicht zugestellt: ${bad.map((x) => x.to).join(', ')}` : ''}.`, 7000);
    } catch (e) {
      toast(e.message || 'MHD-Liste konnte nicht gesendet werden.', 7000);
      if (e.status === 409 && /geändert/.test(e.message || '')) { await B.laden(true); renderStockList(); }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  /* Druck (DIN A4 quer): die Druckfassung setzt app/module/bestand/druck.js – hier nur die Werte als Text, kein Bildschirm-Markup,
     damit Änderungen an der Liste den Druck nicht verschieben (Inhaber 26.11.2026) */
  const druckSumme = (titel, list) => ({ titel, kg: kgText(sum(list, 'kg')), mhdKg: kgText(sum(list, 'mhdKg')), erfasst: kgText(sum(list, 'incomingKg')), gesamt: kgText(sum(list, 'totalKg')) });
  const druckPreis = (p) => (p?.status === 'ambiguous' ? 'mehrere' : stockPriceText(p));
  const druckStufe = (cls) => (cls || '').replace(/^mhd-/, '');
  const druckZeile = (a, flach) => ({
    nr: a.code, name: flach ? stockOrigName(a) : a.name, merkmale: a.merkmale || '',
    preis: druckPreis(a.price), vorwoche: druckPreis(a.prevPrice),
    kg: a.kg == null ? '—' : kgText(a.kg), mhd: mhdShort(a.mhd), stufe: druckStufe(a.cls), mhdKg: kgText(a.mhdKg),
    erfasst: kgText(a.incomingKg), eta: a.nextEta ? mhdShort(a.nextEta.t) : '', etaAlt: !!a.nextEta?.alt, gesamt: kgText(a.totalKg),
    zugaenge: a.incoming.map((d) => ({ kg: kgText(d.kg), eta: d.arrival ? dmy(d.arrival).replace(/\.(\d\d)(\d\d)$/, '.$2') : 'ETA unbekannt', info: [d.marke, d.lot ? 'Partie ' + d.lot : ''].filter(Boolean).join(' · ') })),
  });
  function printStock() {
    if (!W.bestand.druck) { toast('Die Druckfassung ist noch nicht geladen – bitte die Seite neu laden.'); return; }
    const res = stockResult(stockQ);
    const titel = `${B.firma ? B.firma + ' · ' : ''}Bestand vom ${B.stand.date ? dmy(B.stand.date) : '?'}${isMhdQuery(stockQ) ? ` – MHD bis ${dmy(isoToday(mhdTage()))}` : stockQ ? ` – Suche „${stockQ}“` : ''}${Object.keys(stockFilter).length ? ` – Filter: ${filterAlle()}` : ''}`;
    W.bestand.druck.drucken({
      titel, stufen: B.mhdStufen.map((s) => [druckStufe(s.cls), s.name]), flach: !!res.flat, preise: !!B.preise?.allowed,
      kw: { aktuell: stockWeekLabel('current'), vorwoche: stockWeekLabel('previous') },
      gruppen: res.flat ? [{ titel: '', zeilen: res.list.map((a) => druckZeile(a, true)), summe: null }]
        : res.groups.map((g) => ({ titel: g.label, zeilen: g.items.map((a) => druckZeile(a, false)), summe: druckSumme('Summe ' + g.label, g.items) })),
      gesamt: druckSumme('Gesamtsumme', res.list),
    });
  }

  /* ---------- Anbindung an Eingabebereich und Importzentrale ---------- */
  W.views.stock = renderStockView;
  W.bestand = W.bestand || {};
  Object.assign(W.bestand, { karte: openBestandKarte, imArtikel: fillItemStock, hochladen: stockImportFile });
  W.importLeser.bestand = {
    async lesen([file]) {
      const r = await stockAusDatei(file);
      const other = Object.entries(r.stats.other).map(([k, v]) => `${fmtInt.format(v)} × „${k}“`).join(', ');
      const hinweise = [];
      if (!r.date) hinweise.push({ stufe: 'info', text: 'Bestandsdatum: heute – die Liste gilt für den Tag des Hochladens (die Datei enthält kein Datum).' });
      if (other) hinweise.push({ stufe: 'info', text: `Nicht berücksichtigt (anderer Status): ${other}.` });
      if (r.stats.skipped) hinweise.push({ stufe: 'info', text: `${plural(r.stats.skipped, 'Zeile', 'Zeilen')} ohne gültige Artikelnummer oder Menge übersprungen (z. B. „Etiketten“).` });
      if (r.stats.noMhd) hinweise.push({ stufe: 'info', text: `${plural(r.stats.noMhd, 'eingelagerte Partie', 'eingelagerte Partien')} ohne MHD – ${r.stats.noMhd === 1 ? 'zählt' : 'zählen'} zur verfügbaren Menge, nicht zum kürzesten MHD.` });
      return { daten: { articles: r.articles, incoming: r.incoming }, zeilen: r.stats.rows, fehler: [], hinweise, optionen: { datum: r.date || isoToday() } };
    },
    async nachher() { try { await B.neuLaden(); } catch { /* wird beim nächsten Öffnen geladen */ } },
  };
})();
