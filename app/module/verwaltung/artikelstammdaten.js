/* ==========================================================================
   STAFL-Plattform · Verwaltung · Ansicht „Artikelstammdaten“ im Eingabebereich
   Stammdaten je Artikelnummer: Liste mit Suche und VK-Gruppen-Filter, Fenster „Artikel“ (auch eigene Bezeichnung je Angebot) und
   „Artikel anlegen“, CSV-Import der Warenwirtschaft, Abgleich mit dem Angebotsentwurf und der Leser der Importart „stammdaten“.
   Der Editor nutzt die Stammdaten über W.stammdaten; umgekehrt kommt der Entwurf über W.stammdaten.entwurf (admin.js).
   Rechte prüft der Server.
   Wird von admin/index.html nach admin-verwaltung.js geladen (die Datei setzt W.views neu).
   ========================================================================== */
(function () {
  'use strict';
  const W = window.WA;
  const C = window.OfferCore;
  const S = window.StockCore;
  const { $, api, esc, icon, toast, confirmBox, timeOnly, plural, fold, SU, fmtInt, offerShort } = W;
  const E = W.stammdaten.entwurf;
  const nurAnsicht = () => !W.may('stammdaten.bearbeiten');
  let master = null, qTimer = null, masterLoading = null, masterQ = '', masterSaving = false, masterQueued = false, masterErr = null;
  let vkg = [], vkgMap = new Map(), masterVk = '';   // VK-Gruppen (Stammdaten → VK-Gruppen), Filter in der Artikelliste
  async function loadVkGruppen() {
    try { vkg = (await api('vkgruppen')).groups || []; } catch { vkg = []; }
    vkgMap = new Map(vkg.map((g) => [g.nr, g]));
    const dl = $('#dl-vkgruppen');
    if (dl) dl.innerHTML = vkg.map((g) => `<option value="${esc(g.nr)}">${esc(g.name)}</option>`).join('');
  }
  const vkName = (nr) => (nr && vkgMap.get(nr) ? vkgMap.get(nr).name : '');
  async function loadMaster(force) {
    if (master && !force) return master;
    if (!masterLoading) masterLoading = api('master').then((r) => { master = r.master; return master; }).finally(() => { masterLoading = null; });
    return masterLoading;
  }
  const mKey = (c) => S.normCode(c);
  function masterOf(code) { return master && code ? master.articles.find((a) => mKey(a.code) === mKey(code)) || null : null; }
  function draftByCode(m = E.modell) {
    const map = new Map();
    for (const it of (m ? m.items : [])) if (it.code) { const k = mKey(it.code); if (!map.has(k)) map.set(k, []); map.get(k).push(it); }
    return map;
  }
  const M_FIELDS = ['name', 'category', 'origin', 'condition'];
  /* Bezeichnungen je Angebot, die ein Artikel nach dem Übernehmen eines Stammsatzes e hat (reine Funktion; name = sein Basiswert
     danach). Eigene Werte eines Angebots bleiben (Inhaber 19.11.2026), eine gleich dem Basiswert fällt weg (wie auf dem Server);
     Angebote ohne eigene Bezeichnung übernehmen die des Stammsatzes, wo sie von dessen Basiswert abweicht. ausdruecklich =
     Angebote, deren Bezeichnung im Stammdaten-Fenster geändert wurde – dort gilt die neue auch über eine eigene hinweg. */
  function namenNachStamm(it, e, name, ausdruecklich = []) {
    const n = { ...(it.namen || {}) }, stamm = E.namenBekannt(e.namen) || {};
    for (const o of ausdruecklich) n[o] = stamm[o];
    for (const [o, v] of Object.entries(stamm)) if ((!n[o] || n[o] === name) && v !== e.name) n[o] = v;
    for (const o of Object.keys(n)) if (!n[o] || n[o] === name) delete n[o];
    return n;
  }
  const namenSetzen = (it, n) => { if (Object.keys(n).length) it.namen = n; else delete it.namen; };
  const differs = (e, it) => M_FIELDS.some((f) => (e[f] || '') !== (it[f] || '')) || !C.sameModel(namenNachStamm(it, e, it.name), it.namen || {});
  /* Stammdaten auf Artikel anwenden (nur eindeutige Artikelnummern) */
  function applyMasterTo(m, onlyCode) {
    if (!master || !master.articles.length) return 0;
    const by = draftByCode(m);
    let n = 0;
    for (const e of master.articles) {
      if (onlyCode && mKey(e.code) !== mKey(onlyCode)) continue;
      const list = by.get(mKey(e.code));
      if (!list || list.length !== 1 || !differs(e, list[0])) continue;
      const it = list[0];
      for (const f of M_FIELDS) it[f] = e[f] ?? null;
      namenSetzen(it, namenNachStamm(it, e, it.name));
      delete it.nameRaw;
      E.autoAttr.delete(it.id);
      n++;
    }
    return n;
  }
  /* Stammdaten an die Regeln anpassen (einmalig je Änderung der Regeln, danach ohne Wirkung) */
  function migrateMaster() {
    if (nurAnsicht() || !master || !master.articles.length || !E.modell) return 0;
    const by = draftByCode();
    const gb = new Map(E.modell.groups.map((g) => [g.id, g]));
    let n = 0;
    for (const e of master.articles) {
      const list = by.get(mKey(e.code));
      const g = list && list.length === 1 ? gb.get(list[0].groupId) : null;
      if (C.normalizeItem(e, g)) n++;
    }
    if (n) { saveMaster(); if (W.ansicht === 'master') renderMasterView(); }
    return n;
  }
  function addFromDraft() {
    const by = draftByCode();
    let n = 0;
    for (const [k, list] of by) {
      if (list.length !== 1 || masterOf(k)) continue;
      const it = list[0];
      const e = { code: it.code, name: it.name, category: it.category, origin: it.origin || null, condition: it.condition };
      const nm = E.namenBekannt(it.namen);
      if (nm) e.namen = nm;
      master.articles.push(e);
      n++;
    }
    master.articles.sort((a, b) => a.code.localeCompare(b.code, 'de', { numeric: true }));
    return n;
  }
  function setMasterState(st, msg) {
    const el = $('#ms-state');
    if (!el) return;
    el.className = 'ms-state ' + st;
    el.innerHTML = st === 'saving' ? 'Speichert …' : st === 'error' ? `Nicht gespeichert: ${esc(msg || '')} <button type="button" class="link-btn" data-ma="retry">Erneut</button>` : master && master.updatedAt ? `Gespeichert · ${esc(timeOnly(master.updatedAt))} Uhr` : '';
  }
  /* Laufendes Speichern abwarten, bevor sich die Stammdaten ändern: scheitert es an einer fremden Änderung (409), wird der aktuelle
     Stand geladen – eine schon eingetragene Änderung stünde nur noch im alten und ginge still verloren */
  const masterRuhe = async () => { while (masterSaving) await new Promise((r) => setTimeout(r, 100)); };
  /* Rückgabe: true = gespeichert, false = Fehler (bei 409 ist danach der aktuelle Stand geladen), undefined = eingereiht */
  async function saveMaster() {
    if (nurAnsicht() || !master) return false;
    if (masterSaving) { masterQueued = true; return undefined; }
    masterSaving = true;
    setMasterState('saving');
    try {
      const r = await api('master_save', { body: { rev: master.rev, articles: master.articles } });
      master.rev = r.rev; master.updatedAt = r.updatedAt; masterErr = null;
      setMasterState('saved');
      return true;
    } catch (e) {
      masterErr = e.message; setMasterState('error', e.message);
      if (e.status === 409) {   // jemand anderes hat gespeichert: aktuellen Stand laden statt endlos mit altem Stand zu scheitern
        masterErr = null;
        try { await loadMaster(true); toast('Die Stammdaten wurden inzwischen an anderer Stelle geändert – der aktuelle Stand wurde geladen. Bitte die letzte Änderung prüfen.', 8000); if (W.ansicht === 'master') renderMasterView(); } catch { /* bleibt beim Fehlerhinweis */ }
      }
      return false;
    }
    finally { masterSaving = false; if (masterQueued) { masterQueued = false; saveMaster(); } }
  }
  function offerStatus(e, by) {
    const list = by.get(mKey(e.code));
    if (!list) return '<span class="muted" title="Nicht im aktuellen Angebot">—</span>';
    if (list.length > 1) return `<span class="muted" title="Artikelnummer ${list.length}× im Angebot – wird nicht automatisch abgeglichen">${list.length}× im Angebot</span>`;
    if (differs(e, list[0])) return (E.gesperrt || nurAnsicht()) ? '<span class="m-diff">abweichend</span>' : `<button type="button" class="m-diff" data-ma="apply1" title="Angebot: ${esc(list[0].name)} · ${esc(list[0].category)} · ${esc(list[0].origin || '—')} · ${esc(C.CONDITION_LABELS[list[0].condition])} – klicken, um die Stammdaten zu übernehmen">abweichend</button>`;
    return `<span class="m-ok" title="Angebot entspricht den Stammdaten">${icon('check', 'sm')}</span>`;
  }
  async function renderMasterView() {
    const host = $('#view-master');
    if (!master) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Stammdaten werden geladen …</div>';
    try { await loadMaster(); await Promise.all([W.lager.laden().catch(() => {}), loadVkGruppen()]); } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    migrateMaster();
    if (!nurAnsicht() && !master.articles.length && E.modell && E.modell.items.length) {
      const n = addFromDraft();
      if (n) { saveMaster(); toast(`Stammdaten angelegt: ${plural(n, 'Artikel', 'Artikel')} aus dem aktuellen Angebot übernommen.`, 5000); }
    }
    const by = draftByCode();
    const dup = [...by.values()].filter((l) => l.length > 1).length;
    const missing = [...by.entries()].filter(([k, l]) => l.length === 1 && !masterOf(k)).length;
    const dev = master.articles.filter((e) => { const l = by.get(mKey(e.code)); return l && l.length === 1 && differs(e, l[0]); }).length;
    host.innerHTML = `
      <div class="st-info">
        <div><strong>Stammdaten</strong><span class="sub">Je Artikelnummer die Bezeichnung der Warenwirtschaft (auch in der MHD-Liste), die Angebotsbezeichnung – auf Wunsch je Angebot eigene –, Fleischart, Herkunft, Zustand und VK-Gruppe; gelten für neu aufgenommene Artikel und lassen sich auf den Entwurf anwenden. Artikel anklicken zum Ändern.</span></div>
        <span class="ms-state" id="ms-state"></span>
      </div>
      <div class="ed-toolbar">
        <div class="search">${icon('search')}<input id="ms-q" type="search" autocomplete="off" placeholder="Nummer, Bezeichnung, Herkunft …" aria-label="Stammdaten durchsuchen" value="${esc(masterQ)}"></div>
        <label class="select ms-vk"><span class="sr-only">VK-Gruppe</span><select id="ms-vk" aria-label="Nach VK-Gruppe filtern">${vkFilterOpts()}</select>${icon('chev', 'sm')}</label>
        <span class="ed-hint" id="ms-count"></span>
        ${nurAnsicht() ? '' : `<span class="st-actions">
          <button type="button" class="btn" data-ma="import" title="Artikelstammdaten-Export der Warenwirtschaft (CSV) einlesen: neue Artikel, Originalbezeichnung, VK-Gruppe und GTIN">${icon('upload')}CSV importieren</button><input type="file" id="ms-file" accept=".csv,text/csv,text/plain" hidden>
          <button type="button" class="btn" data-ma="from-draft"${missing ? '' : ' disabled'} title="Artikelnummern aus dem Angebot, die noch keine Stammdaten haben">${icon('plus')}Aus Angebot ergänzen${missing ? ` (${missing})` : ''}</button>
          ${E.gesperrt ? '' : `<button type="button" class="btn" data-ma="apply-all"${dev ? '' : ' disabled'} title="Abweichende Artikel im Entwurf an die Stammdaten anpassen">${icon('check')}Auf Angebot anwenden${dev ? ` (${dev})` : ''}</button>`}
          <button type="button" class="btn primary" data-ma="new">${icon('plus')}Artikel anlegen</button>
        </span>`}
      </div>
      ${dup ? `<p class="hint" style="margin:-4px 0 12px">${plural(dup, 'Artikelnummer kommt', 'Artikelnummern kommen')} im Angebot mehrfach vor (verschiedene Artikel unter einer Nummer) und ${dup === 1 ? 'wird' : 'werden'} nicht automatisch abgeglichen.</p>` : ''}
      <div id="ms-list"></div>`;
    setMasterState(masterErr ? 'error' : 'saved', masterErr);
    renderMasterList();
  }
  function vkFilterOpts() {
    const n = new Map();
    let ohne = 0;
    for (const e of master.articles) { if (e.vkGruppe) n.set(e.vkGruppe, (n.get(e.vkGruppe) || 0) + 1); else ohne++; }
    const fremd = [...n.keys()].filter((nr) => !vkgMap.has(nr));
    return `<option value="">Alle VK-Gruppen</option><option value="-"${masterVk === '-' ? ' selected' : ''}>Ohne VK-Gruppe (${fmtInt.format(ohne)})</option>`
      + vkg.map((g) => `<option value="${esc(g.nr)}"${masterVk === g.nr ? ' selected' : ''}>${esc(g.nr)} · ${esc(g.name)} (${fmtInt.format(n.get(g.nr) || 0)})</option>`).join('')
      + fremd.map((nr) => `<option value="${esc(nr)}"${masterVk === nr ? ' selected' : ''}>${esc(nr)} · nicht in der Liste (${fmtInt.format(n.get(nr))})</option>`).join('');
  }
  /* Originalbezeichnung eines Stammsatzes: Bezeichnung1 aus dem Artikelstammdaten-Import, sonst der Name der
     Bestandsliste (WinAB). Rückgabe { text, quelle } – quelle: 'import' | 'bestand' | '' (unbekannt). */
  function masterOrig(e) {
    if (e.nameWawi) return { text: e.nameWawi, quelle: 'import' };
    const st = E.bestandVon(e.code), b = st ? st.nameImport || st.name : '';
    return b ? { text: b, quelle: 'bestand' } : { text: '', quelle: '' };
  }
  /* Liste nur zum Ansehen (Vorgabe des Inhabers 03.11.2026): Klick auf einen Artikel öffnet das Pop-up zum Ändern */
  function renderMasterList() {
    const host = $('#ms-list');
    if (!host || !master) return;
    const toks = SU.woerter(masterQ);
    const list = master.articles.filter((e) => {
      if (masterVk && (masterVk === '-' ? e.vkGruppe : e.vkGruppe !== masterVk)) return false;
      if (!toks.length) return true;
      return SU.passt(toks, SU.heu(e.code, e.name, masterOrig(e).text, Object.values(e.namen || {}), e.origin, e.category, C.CONDITION_LABELS[e.condition], e.vkGruppe, vkName(e.vkGruppe), e.gtin));
    });
    $('#ms-count').textContent = `${fmtInt.format(list.length)} von ${plural(master.articles.length, 'Artikel', 'Artikeln')}${list.length > 1500 ? ' – die ersten 1.500 angezeigt, Suche oder VK-Gruppe eingrenzen' : ''}`;
    const by = draftByCode();
    const rows = list.slice(0, 1500).map((e) => {
      const o = masterOrig(e), nEig = Object.keys(E.namenBekannt(e.namen) || {}).length;
      const origHTML = o.text ? `${esc(o.text)}${o.quelle === 'bestand' ? ' <span class="m-quelle" title="Noch nicht aus dem Artikelstammdaten-Import – Name der Bestandsliste">Bestandsliste</span>' : ''}` : '<span class="muted">—</span>';
      return `<tr data-mcode="${esc(e.code)}" class="m-row">
        <td class="m-code">${esc(e.code)}</td>
        <td class="m-orig" title="${esc(o.text)}">${origHTML}</td>
        <td class="m-name"><span class="m-nm">${esc(e.name)}</span>${nEig ? `<span class="m-eigen" title="${esc(Object.entries(E.namenBekannt(e.namen)).map(([k, v]) => `${offerShort(k)}: ${v}`).join(' · '))}">${nEig === 1 ? 'eigene in 1 Angebot' : `eigene in ${nEig} Angeboten`}</span>` : ''}<div class="m-orig-sub">${o.text ? esc(o.text) : ''}</div></td>
        <td class="m-cat">${esc(e.category)}</td>
        <td class="m-origin">${e.origin ? esc(e.origin) : '<span class="muted">—</span>'}</td>
        <td class="m-cond">${esc(C.CONDITION_LABELS[e.condition] || e.condition)}</td>
        <td class="m-vk">${e.vkGruppe ? `${esc(e.vkGruppe)}<div class="m-vkname${vkName(e.vkGruppe) ? '' : ' st-warn'}" title="${esc(vkName(e.vkGruppe) || '')}">${esc(vkName(e.vkGruppe) || 'nicht in der Liste')}</div>` : '<span class="muted">—</span>'}</td>
        <td class="m-offer">${offerStatus(e, by)}</td>
        <td class="m-act"><button type="button" class="ibtn" data-ma="open" aria-label="Artikel ${esc(e.code)} ${nurAnsicht() ? 'ansehen' : 'bearbeiten'}" title="${nurAnsicht() ? 'Ansehen' : 'Bearbeiten'}">${icon('dots')}</button></td>
      </tr>`;
    }).join('');
    host.innerHTML = list.length ? `<div class="gcard"><table class="etab mtab"><thead><tr><th class="m-code">Art.-Nr.</th><th class="m-orig">Bezeichnung (Warenwirtschaft)</th><th class="m-name">Angebotsbezeichnung</th><th class="m-cat">Fleischart</th><th class="m-origin">Herkunft</th><th class="m-cond">Zustand</th><th class="m-vk">VK-Gruppe</th><th class="m-offer">Angebot</th><th class="m-act"><span class="sr-only">Öffnen</span></th></tr></thead><tbody>${rows}</tbody></table></div>`
      : `<div class="ed-empty"><h3>${master.articles.length ? 'Keine Treffer' : 'Noch keine Stammdaten'}</h3><p>${master.articles.length ? 'Suchbegriff anpassen.' : 'Mit „Aus Angebot ergänzen“ oder „Artikel anlegen“ beginnen.'}</p></div>`;
  }
  $('#view-master').addEventListener('input', (e) => {
    if (e.target.id === 'ms-q') { clearTimeout(qTimer); qTimer = setTimeout(() => { masterQ = e.target.value.trim(); renderMasterList(); }, 120); }
  });
  $('#view-master').addEventListener('change', (e) => {
    if (e.target.id === 'ms-vk') { masterVk = e.target.value; renderMasterList(); return; }
    if (e.target.id === 'ms-file' && e.target.files[0]) { const f = e.target.files[0]; e.target.value = ''; masterImportDatei(f); }
  });
  $('#view-master').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-ma]');
    const tr = e.target.closest('tr[data-mcode]');
    if (!b) { if (tr && !e.target.closest('a, button, input, select, label')) openMasterArt(tr.dataset.mcode); return; }   // ganze Zeile öffnet das Pop-up
    const a = b.dataset.ma, code = tr?.dataset.mcode;
    if (a === 'open' && code) { openMasterArt(code); return; }
    if (nurAnsicht()) return;
    if (a === 'retry') { saveMaster(); return; }
    if (a === 'import') { $('#ms-file').click(); return; }
    if (a === 'from-draft') { const n = addFromDraft(); saveMaster(); toast(`${plural(n, 'Artikel', 'Artikel')} aus dem Angebot ergänzt.`); renderMasterView(); return; }
    if ((a === 'apply-all' || a === 'apply1') && E.gesperrt) return;   // Entwurf darf nicht bearbeitet werden
    if (a === 'apply-all' || a === 'apply1') {
      const preview = E.clone(E.modell);
      const n = applyMasterTo(preview, a === 'apply1' ? code : null);
      if (!n) return;
      if (a === 'apply-all' && !(await confirmBox('Stammdaten auf das Angebot anwenden?', `${plural(n, 'Artikel', 'Artikel')} im Entwurf ${n === 1 ? 'wird' : 'werden'} an die Stammdaten angepasst (Bezeichnung, auch je Angebot, Fleischart, Herkunft, Zustand). Mit „Rückgängig“ wiederherstellbar.`, 'Anwenden'))) return;
      E.merken();
      applyMasterTo(E.modell, a === 'apply1' ? code : null);
      E.uebernommen();
      toast(`${plural(n, 'Artikel', 'Artikel')} im Entwurf nach Stammdaten angepasst – noch nicht veröffentlicht.`, 5000);
      renderMasterView();
      return;
    }
    if (a === 'new') openMasterNew();
  });

  /* ---------- Pop-up „Artikel“ der Artikelstammdaten (Auftrag des Inhabers 03.11.2026) ----------
     Originalbezeichnung der Warenwirtschaft (nur lesen; steht auch in der MHD-Liste), Angebotsbezeichnung als Basiswert,
     je Kundenangebot ein Feld für eine eigene Bezeichnung (leer = Basiswert; jedes Angebot für sich), Merkmale und VK-Gruppe.
     „Speichern“ schreibt die Stammdaten und übernimmt die geänderten Felder in den Entwurf, wenn der Artikel dort genau
     einmal steht – sichtbar für Kunden erst nach „Veröffentlichen“. */
  const dlgMA = $('#dlg-master-art');
  let maCode = null;
  function maDraftItem(code) {
    const l = draftByCode().get(mKey(code));
    return l && l.length === 1 ? l[0] : null;
  }
  function openMasterArt(code) {
    const e = masterOf(code);
    if (!e) return;
    maCode = e.code;
    const o = masterOrig(e), it = maDraftItem(e.code), l = draftByCode().get(mKey(e.code)) || [];
    const quelle = o.quelle === 'import' ? 'aus dem Artikelstammdaten-Import' : o.quelle === 'bestand' ? 'aus der Bestandsliste – mit dem nächsten Artikelstammdaten-Import (CSV) kommt die Bezeichnung der Warenwirtschaft' : 'noch nicht bekannt – kommt mit dem Artikelstammdaten-Import (CSV)';
    const imAngebot = (oid) => !!(it && E.inOffer(it, oid));
    // Abgleich mit dem Artikel im Angebotsentwurf (alle Angebote teilen ihn)
    const status = !l.length ? 'Steht in keinem Angebot.' : l.length > 1 ? `Steht ${l.length}× in den Angeboten – wird nicht automatisch abgeglichen.` : differs(e, l[0]) ? 'In den Angeboten abweichend – „Speichern“ übernimmt die geänderten Felder dorthin.' : 'In den Angeboten gleich wie hier.';
    $('#master-art-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="ma-title"><span class="ma-nr">${esc(e.code)}</span> ${esc(o.text || e.name)}</h2><p>${nurAnsicht() ? 'Nur Ansicht – Ihre Rolle erlaubt keine Änderungen.' : 'Stammdaten gelten für alle künftigen Wochen und für neu aufgenommene Artikel.'}</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body form-grid two">
        <div class="fld span2"><span>Bezeichnung (Warenwirtschaft)</span><div class="ma-orig" id="ma-orig">${o.text ? esc(o.text) : '<span class="muted">—</span>'}</div><p class="hint">Original ${esc(quelle)}. Steht so in der MHD-Liste.</p></div>
        <label class="fld span2"><span>Angebotsbezeichnung (Basiswert)</span><input name="name" value="${esc(e.name)}" maxlength="200" required autocomplete="off"><small class="hint">Gilt im Wochenangebot und in jedem Angebot ohne eigene Bezeichnung.</small></label>
        ${E.angebote.length ? `<div class="fld span2 ma-namen"><span>Bezeichnung je Angebot</span>
          ${E.angebote.filter((x) => (x.art !== 'sonder' || E.eigenName(e, x.id)) && E.waehlbar(x.id)).map((x) => `<label class="ma-nrow"><span class="ma-on">${esc(offerShort(x.id))}${it ? `<small class="${imAngebot(x.id) ? 'ma-drin' : 'muted'}">${imAngebot(x.id) ? 'im Angebot' : 'nicht im Angebot'}</small>` : ''}</span><input name="oname" data-on="${esc(x.id)}" value="${esc(E.eigenName(e, x.id))}" placeholder="${esc(e.name)}" maxlength="200" autocomplete="off" aria-label="Bezeichnung in ${esc(offerShort(x.id))}"></label>`).join('')}
          <p class="hint">Leer = Basiswert. Jedes Angebot steht für sich; ändern lässt sich die Bezeichnung auch direkt im Angebot.</p>
        </div>` : ''}
        <label class="fld"><span>Fleischart</span><select name="category">${E.CAT_OPTS(e.category)}</select></label>
        <label class="fld"><span>Zustand</span><select name="condition">${E.COND_OPTS(e.condition)}</select></label>
        <label class="fld"><span>Herkunft</span><input name="origin" value="${esc(e.origin || '')}" list="dl-origins" placeholder="nicht angegeben" maxlength="60"></label>
        <label class="fld"><span>VK-Gruppe</span><input name="vkGruppe" value="${esc(e.vkGruppe || '')}" list="dl-vkgruppen" placeholder="–" maxlength="10" autocomplete="off"><small class="hint" id="ma-vkname">${e.vkGruppe ? esc(vkName(e.vkGruppe) || 'nicht in der Liste') : ''}</small></label>
        ${e.gtin ? `<div class="fld"><span>GTIN</span><div class="ma-orig ma-gtin">${esc(e.gtin)}</div></div>` : ''}
        <p class="hint span2 ma-status">${icon('info', 'sm')}<span>${esc(status)}</span></p>
        <p class="form-err span2" id="ma-err" role="alert"></p>
      </div>
      <div class="dlg-foot">
        ${nurAnsicht() ? '<span class="spacer"></span><button type="button" class="btn" data-close>Schließen</button>' : `<span class="left"><button type="button" class="btn sm ghost" data-ma-del style="color:var(--accent)">${icon('trash', 'sm')}Löschen</button></span>
        <button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('check')}Speichern</button>`}
      </div>`;
    if (nurAnsicht()) E.lockInputs($('#master-art-body'));
    if (!dlgMA.open) dlgMA.showModal();
  }
  $('#master-art-body').addEventListener('input', (ev) => {
    const f = ev.currentTarget.elements;
    if (ev.target.name === 'name') for (const x of ev.currentTarget.querySelectorAll('[name="oname"]')) x.placeholder = C.clean(f.name.value) || '';
    if (ev.target.name === 'vkGruppe') { const nr = ev.target.value.trim(); $('#ma-vkname').textContent = nr ? vkName(nr) || 'nicht in der Liste' : ''; }
  });
  $('#master-art-body').addEventListener('click', async (ev) => {
    if (ev.target.closest('[data-close]')) { dlgMA.close(); return; }
    if (!ev.target.closest('[data-ma-del]') || nurAnsicht()) return;
    const e = masterOf(maCode);
    if (!e) return;
    if (!(await confirmBox('Stammsatz löschen?', `${esc(e.code)} · ${esc(e.name)} wird aus den Stammdaten entfernt. Das Angebot bleibt unverändert.`, 'Löschen', true))) return;
    await masterRuhe();
    master.articles = master.articles.filter((x) => mKey(x.code) !== mKey(e.code));
    dlgMA.close();
    saveMaster();
    renderMasterView();
  });
  $('#master-art-body').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (nurAnsicht()) return;
    const form = ev.currentTarget;
    await masterRuhe();
    const e = masterOf(maCode), f = form.elements, err = $('#ma-err');
    if (!e) { dlgMA.close(); return; }
    err.textContent = '';
    const typed = C.clean(f.name.value);
    if (!typed) { err.textContent = 'Die Angebotsbezeichnung darf nicht leer sein.'; f.name.focus(); return; }
    const name = typed;   // Bezeichnung ohne Einschränkung (auch mit „frisch“); der Zustand ist das eigene Feld
    const condition = f.condition.value;
    const vk = f.vkGruppe.value.trim();
    // nur eine geänderte VK-Gruppe gegen die Liste prüfen (der Import trägt auch fremde ein)
    if (vk && vk !== (e.vkGruppe || '') && (!/^[0-9A-Za-z._-]{1,10}$/.test(vk) || (vkg.length && !vkgMap.has(vk)))) { err.textContent = `Die VK-Gruppe „${vk}“ gibt es nicht. Bitte unter Stammdaten → VK-Gruppen anlegen.`; f.vkGruppe.focus(); return; }
    const neu = { ...e, name, category: f.category.value, origin: C.clean(f.origin.value) || null, condition };
    if (vk) neu.vkGruppe = vk; else delete neu.vkGruppe;
    delete neu.namen;
    for (const x of form.querySelectorAll('[name="oname"]')) E.setzeName(neu, x.dataset.on, x.value);
    const felder = [...M_FIELDS, 'vkGruppe'].filter((k) => (e[k] || '') !== (neu[k] || ''));
    const namenNeu = E.namenSig(e.namen) !== E.namenSig(neu.namen);
    if (!felder.length && !namenNeu) { window.STAFL_FENSTER?.gespeichert(dlgMA); dlgMA.close(); return; }
    const vorher = { ...e };
    for (const k of Object.keys(e)) delete e[k];
    Object.assign(e, neu);
    const btn = form.querySelector('[type=submit]');
    btn.disabled = true;
    const ok = await saveMaster();
    btn.disabled = false;
    if (!ok) {
      const noch = masterOf(vorher.code);   // nach einem Konflikt ist der aktuelle Stand geladen
      if (noch === e) { for (const k of Object.keys(e)) delete e[k]; Object.assign(e, vorher); }
      err.textContent = masterErr || 'Die Stammdaten wurden inzwischen an anderer Stelle geändert – bitte das Fenster schließen und erneut öffnen.';
      return;
    }
    // geänderte Felder auch in den Entwurf (nur, wo der Artikel genau einmal steht)
    let imEntwurf = false;
    const it = E.gesperrt ? null : maDraftItem(e.code);
    if (it) {
      const z = felder.filter((k) => M_FIELDS.includes(k) && (it[k] || '') !== (e[k] || ''));
      const ausdruecklich = namenNeu ? [...new Set([...Object.keys(vorher.namen || {}), ...Object.keys(e.namen || {})])].filter((o) => ((vorher.namen || {})[o] || '') !== ((e.namen || {})[o] || '') && E.offerDef(o)) : [];
      const namen = namenNachStamm(it, e, z.includes('name') ? e.name ?? null : it.name, ausdruecklich);
      if (z.length || !C.sameModel(namen, it.namen || {})) {
        E.merken();
        for (const k of z) it[k] = e[k] ?? null;
        namenSetzen(it, namen);
        if (z.includes('name')) delete it.nameRaw;
        E.autoAttr.delete(it.id);
        E.uebernommen();
        imEntwurf = true;
      }
    }
    window.STAFL_FENSTER?.gespeichert(dlgMA);
    dlgMA.close();
    toast(`Stammdaten für ${e.code} gespeichert${imEntwurf ? ' und in den Entwurf übernommen – für Kunden sichtbar nach „Veröffentlichen“' : ''}.`, imEntwurf ? 6000 : 3000);
    renderMasterView();
  });

  /* Artikelstammdaten-Export der Warenwirtschaft (CSV) einlesen. Übernommen werden Nummer, Bezeichnung1 (neue Artikel;
     Fleischart, Zustand und Herkunft werden aus Bezeichnung, Bezeichnung2 und VK-Gruppe vorgeschlagen), VK-Gruppe (Spalte
     „VGrp“) und GTIN. Gepflegte Bezeichnungen und Merkmale bestehender Artikel bleiben unverändert; Artikel, die nicht in der
     Datei stehen, bleiben erhalten. EK, Bestand, Umsatz und Lieferant werden bewusst nicht übernommen (keine Stammdaten). */
  const dlgMI = $('#dlg-ms-import');
  function masterAusCsv(buf) {
    const rows = W.csvZeilen(W.csvText(buf));
    if (!rows.length) throw new Error('Die Datei ist leer.');
    const kopf = rows[0].map((c) => fold(c).replace(/[^a-z0-9]/g, ''));
    const sp = (...n) => kopf.findIndex((k) => n.includes(k));
    const iNr = sp('nummer', 'artikelnummer', 'artnr'), iName = sp('bezeichnung1', 'bezeichnung'), iName2 = sp('bezeichnung2'), iVk = sp('vgrp', 'vkgruppe', 'vkgrp'), iGtin = sp('gtin', 'ean');
    if (iNr < 0 || iName < 0) throw new Error('Spalten „Nummer“ und „Bezeichnung1“ nicht gefunden. Erwartet wird der Artikelstammdaten-Export der Warenwirtschaft (Semikolon getrennt).');
    if (iVk < 0 && kopf.includes('klasse')) throw new Error('Das ist eine Gruppenliste. VK-Gruppen bitte unter Stammdaten → VK-Gruppen importieren.');
    const out = [], fehler = [], seen = new Set(), fehlerZeilen = [];   // fehlerZeilen: je Zeile für die Importzentrale
    let ohneName = 0, doppelt = 0;
    rows.slice(1).forEach((r, i) => {
      const code = (r[iNr] || '').trim();
      const name = C.clean(r[iName] || '');
      const zeile = i + 2;
      if (!code) return;
      if (!/^[0-9A-Za-z./-]{1,20}$/.test(code)) { fehler.push(code); fehlerZeilen.push({ zeile, schluessel: code, text: 'keine gültige Artikelnummer – übersprungen' }); return; }   // z. B. Kostenkonten („wek 19%“)
      if (!name || !/[A-Za-zÄÖÜäöüß]/.test(name)) { ohneName++; fehlerZeilen.push({ zeile, schluessel: code, text: 'Bezeichnung fehlt – übersprungen' }); return; }
      const k = mKey(code);
      if (seen.has(k)) { doppelt++; fehlerZeilen.push({ zeile, schluessel: code, text: 'Artikelnummer steht mehrfach in der Datei – nur die erste Zeile zählt' }); return; }
      seen.add(k);
      const vk = iVk >= 0 ? (r[iVk] || '').trim() : '', gtin = iGtin >= 0 ? (r[iGtin] || '').replace(/\s+/g, '') : '';
      out.push({ code, name, name2: iName2 >= 0 ? C.clean(r[iName2] || '') : '', vkGruppe: /^[0-9A-Za-z._-]{1,10}$/.test(vk) ? vk : '', gtin: /^\d{8,14}$/.test(gtin) ? gtin : '', zeile });
    });
    if (!out.length) throw new Error('Keine Artikel mit Nummer und Bezeichnung in der Datei gefunden.');
    return { rows: out, fehler, ohneName, doppelt, fehlerZeilen };
  }
  function masterNeuAus(r) {
    const sug = C.suggestAttributes(r.name, [vkName(r.vkGruppe), r.name2].filter(Boolean).join(' '), '');
    // Import aus der Warenwirtschaft: Bezeichnung als Vorschlag ohne „frisch“ (steht im Zustand) – von Hand bleibt sie danach frei
    const name = C.nameVorschlag(r.name);
    const e = { code: r.code, name, category: sug.category, origin: sug.origin || null, condition: sug.condition };
    if (name !== r.name && e.condition === 'unbekannt') e.condition = 'frisch';
    C.normalizeItem(e);   // Herkunft vereinheitlichen
    e.nameWawi = r.name;   // Original (Bezeichnung1), bevor „frisch“ in den Zustand wandert
    const kurz = e.name.replace(/[\s,]+(?:fri|fr)\.?$/, '');   // abgekürztes „frisch“ der Warenwirtschaft („…,Hac.Horiz.,fri“)
    if (kurz !== e.name && kurz.length > 2) { e.name = kurz; if (e.condition === 'unbekannt') e.condition = 'frisch'; }
    if (r.vkGruppe) e.vkGruppe = r.vkGruppe;
    if (r.gtin) e.gtin = r.gtin;
    return e;
  }
  /* Gelesene Zeilen mit den Stammdaten zusammenführen: neue Artikel mit vorgeschlagenen Merkmalen, bestehende nur um
     Originalbezeichnung (Bezeichnung1), VK-Gruppe und GTIN ergänzt (leere Felder in der Datei löschen nichts). Liefert auch die vollständige neue Liste –
     dieselbe Regel für den Import hier und in der Importzentrale (dort prüft und vergleicht der Server die Liste). */
  function masterZusammenfuehren(res, basis) {
    const by = new Map();
    for (const e of basis) if (!by.has(mKey(e.code))) by.set(mKey(e.code), e);
    const neu = [], ergaenzt = [];
    let gleich = 0;
    for (const r of res.rows) {
      const ent = by.get(mKey(r.code));
      if (!ent) { neu.push(masterNeuAus(r)); continue; }
      const vk = r.vkGruppe || ent.vkGruppe || '', gtin = r.gtin || ent.gtin || '', wawi = r.name || ent.nameWawi || '';
      if (vk !== (ent.vkGruppe || '') || gtin !== (ent.gtin || '') || wawi !== (ent.nameWawi || '')) ergaenzt.push({ ent, vk, gtin, wawi }); else gleich++;
    }
    const erg = new Map(ergaenzt.map((x) => [x.ent, x]));
    const articles = basis.map((e) => { const x = erg.get(e); if (!x) return e; const c = { ...e }; if (x.vk) c.vkGruppe = x.vk; if (x.gtin) c.gtin = x.gtin; if (x.wawi) c.nameWawi = x.wawi; return c; }).concat(neu);
    articles.sort((a, b) => a.code.localeCompare(b.code, 'de', { numeric: true }));
    return { neu, ergaenzt, gleich, articles };
  }
  const masterFremdeVk = (res) => {
    const fremd = new Map();
    if (vkg.length) for (const r of res.rows) if (r.vkGruppe && !vkgMap.has(r.vkGruppe)) fremd.set(r.vkGruppe, (fremd.get(r.vkGruppe) || 0) + 1);
    return fremd;
  };
  async function masterImportDatei(file) {
    let res;
    try { await loadVkGruppen(); res = masterAusCsv(await file.arrayBuffer()); } catch (ex) { toast(ex.message, 8000); return; }
    const { neu, ergaenzt, gleich } = masterZusammenfuehren(res, master.articles);
    const inDatei = new Set(res.rows.map((r) => mKey(r.code)));
    const nichtInDatei = master.articles.filter((e) => !inDatei.has(mKey(e.code))).length;
    const fremd = masterFremdeVk(res);
    const mitVk = res.rows.filter((r) => r.vkGruppe).length;
    const nix = !neu.length && !ergaenzt.length;
    const li = (l, f) => l.slice(0, 8).map(f).join('') + (l.length > 8 ? `<li class="muted">… und ${fmtInt.format(l.length - 8)} weitere</li>` : '');
    $('#ms-import-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="msi-title">Artikelstammdaten importieren</h2><p>${esc(file.name)} · ${plural(res.rows.length, 'Artikel', 'Artikel')} · ${fmtInt.format(mitVk)} mit VK-Gruppe</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        <div class="cmp-stats"><div><span>Neu</span><strong id="msi-neu">${fmtInt.format(neu.length)}</strong></div><div><span>Ergänzt</span><strong id="msi-erg">${fmtInt.format(ergaenzt.length)}</strong></div><div><span>Unverändert</span><strong id="msi-gleich">${fmtInt.format(gleich)}</strong></div></div>
        ${!vkg.length ? '<p class="hint st-warn">Die VK-Gruppen-Liste ist noch leer. Am besten zuerst unter Stammdaten → VK-Gruppen die Liste importieren – dann helfen die Gruppennamen beim Vorschlag von Fleischart, Herkunft und Zustand.</p>' : ''}
        ${neu.length ? `<h3 class="d-h"><span>Neu – Merkmale vorgeschlagen, danach in der Liste prüfbar</span></h3><ul class="kg-prev">${li(neu, (e) => `<li><span class="muted">${esc(e.code)}</span> ${esc(e.name)} <span class="muted">· ${esc(e.category)} · ${esc(C.CONDITION_LABELS[e.condition] || e.condition)}${e.origin ? ' · ' + esc(e.origin) : ''}${e.vkGruppe ? ' · ' + esc(vkName(e.vkGruppe) || 'VK ' + e.vkGruppe) : ''}</span></li>`)}</ul>` : ''}
        ${ergaenzt.length ? `<h3 class="d-h"><span>Bestehende Artikel – Originalbezeichnung, VK-Gruppe, GTIN</span></h3><ul class="kg-prev">${li(ergaenzt, (x) => `<li><span class="muted">${esc(x.ent.code)}</span> ${esc(x.ent.name)} <span class="muted">· ${esc(vkName(x.vk) || (x.vk ? 'VK ' + x.vk : ''))}</span></li>`)}</ul>` : ''}
        <p class="hint">Angebotsbezeichnung (auch je Angebot), Fleischart, Herkunft und Zustand bestehender Artikel bleiben unverändert; die Originalbezeichnung wird aus Bezeichnung1 aktualisiert.${nichtInDatei ? ` ${plural(nichtInDatei, 'Artikel steht', 'Artikel stehen')} nicht in der Datei und ${nichtInDatei === 1 ? 'bleibt' : 'bleiben'} erhalten.` : ''} EK, Bestand, Umsatz und Lieferant werden nicht übernommen.</p>
        ${fremd.size ? `<p class="hint st-warn">VK-Gruppe nicht in der Liste: ${esc([...fremd].slice(0, 8).map(([nr, n]) => `${nr} (${n})`).join(', '))}${fremd.size > 8 ? ' …' : ''} – wird trotzdem eingetragen; bitte unter Stammdaten → VK-Gruppen ergänzen.</p>` : ''}
        ${res.ohneName || res.doppelt || res.fehler.length ? `<p class="hint" id="msi-skip">Übersprungen: ${[res.ohneName ? plural(res.ohneName, 'Zeile', 'Zeilen') + ' ohne Bezeichnung' : '', res.doppelt ? `${res.doppelt}× doppelte Nummer` : '', res.fehler.length ? `${res.fehler.length}× keine gültige Artikelnummer (${esc(res.fehler.slice(0, 5).join(', '))}${res.fehler.length > 5 ? ' …' : ''})` : ''].filter(Boolean).join(' · ')}</p>` : ''}
        ${nix ? '<p class="hint">Keine Änderungen – die Stammdaten sind bereits aktuell.</p>' : ''}
        <p class="kerr" id="msi-err" role="alert"></p>
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Abbrechen</button><button type="button" class="btn primary" id="msi-ok"${nix ? ' disabled' : ''}>${icon('check')}Übernehmen</button></div>`;
    dlgMI.showModal();
    $('#msi-ok').onclick = async () => {
      $('#msi-ok').disabled = true;
      await masterRuhe();
      const vorher = master.articles;
      master.articles = masterZusammenfuehren(res, master.articles).articles;   // auf den Stand beim Klick anwenden
      if (await saveMaster() === false) {   // nach 409 ist der aktuelle Stand geladen (master ist dann schon dieser) – erneut „Übernehmen“ führt die Datei mit ihm zusammen
        const msg = masterErr || 'Die Stammdaten wurden inzwischen an anderer Stelle geändert – der aktuelle Stand ist geladen. Bitte erneut „Übernehmen“.';
        if (masterErr) { master.articles = vorher; masterErr = null; setMasterState('saved'); }
        $('#msi-err').textContent = msg; $('#msi-ok').disabled = false; return;
      }
      dlgMI.close();
      toast(`Artikelstammdaten übernommen: ${fmtInt.format(neu.length)} neu, ${fmtInt.format(ergaenzt.length)} ergänzt.`, 5000);
      renderMasterView();
    };
  }
  $('#ms-import-body').addEventListener('click', (e) => { if (e.target.closest('[data-close]')) dlgMI.close(); });

  /* Neuer Stammsatz */
  const dlgMN = $('#dlg-master-new');
  function openMasterNew(code = '') {
    $('#master-new-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="mn-title">Artikel anlegen</h2><p>Stammdaten gelten für alle künftigen Wochen und für neu aufgenommene Artikel.</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body form-grid two">
        <label class="fld"><span>Artikelnummer</span><input name="code" value="${esc(code)}" maxlength="20" required autocomplete="off"></label>
        <label class="fld"><span>Zustand</span><select name="condition">${E.COND_OPTS('frisch')}</select></label>
        <label class="fld span2"><span>Bezeichnung</span><input name="name" maxlength="200" required></label>
        <label class="fld"><span>Fleischart</span><select name="category">${E.CAT_OPTS('Rind')}</select></label>
        <label class="fld"><span>Herkunft</span><input name="origin" list="dl-origins" placeholder="nicht angegeben" maxlength="60"></label>
        <p class="form-err span2" id="mn-err" role="alert"></p>
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('plus')}Anlegen</button></div>`;
    dlgMN.showModal();
    $('#master-new-body [name="code"]').focus();
  }
  $('#master-new-body').addEventListener('change', (e) => {
    if (e.target.name !== 'code') return;
    const f = e.currentTarget.elements, st = E.bestandVon(e.target.value.trim());
    if (st && !f.name.value) {
      const winab = st.nameImport || st.name;   // Name der Bestandsliste (der Server setzt sonst die Stammdaten-Bezeichnung ein)
      const n = C.stripFrisch(winab);
      f.name.value = n;
      const sug = C.suggestAttributes(winab, '', '');
      f.category.value = sug.category; f.condition.value = sug.condition; if (sug.origin) f.origin.value = sug.origin;
    }
  });
  $('#master-new-body').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target.elements, err = $('#mn-err'), btn = e.target.querySelector('[type=submit]');
    btn.disabled = true;
    try { await stammsatzAnlegen(f, err); } finally { btn.disabled = false; }
  });
  async function stammsatzAnlegen(f, err) {
    err.textContent = '';
    await masterRuhe();
    const code = f.code.value.trim();
    if (!/^[0-9A-Za-z./-]{1,20}$/.test(code)) { err.textContent = 'Ungültige Artikelnummer.'; return; }
    if (masterOf(code)) { err.textContent = `Für ${code} gibt es bereits Stammdaten.`; return; }
    const typed = C.clean(f.name.value);
    if (!typed) { err.textContent = 'Bitte eine Bezeichnung angeben.'; return; }
    const name = typed;   // wie eingegeben (Vorschlag aus der Bestandsliste steht schon ohne „frisch“ im Feld)
    const neu = { code, name, category: f.category.value, origin: C.clean(f.origin.value) || null, condition: f.condition.value };
    master.articles.push(neu);
    master.articles.sort((x, y) => x.code.localeCompare(y.code, 'de', { numeric: true }));
    if (await saveMaster() === false) {   // nach einem Konflikt ist der aktuelle Stand geladen, der neue Stammsatz steht nicht darin
      master.articles = master.articles.filter((x) => x !== neu);
      err.textContent = masterErr || 'Die Stammdaten wurden inzwischen an anderer Stelle geändert, der aktuelle Stand ist geladen. Bitte erneut „Anlegen“.';
      return;
    }
    dlgMN.close();
    masterQ = code;
    renderMasterView();
    toast(`Stammdaten für ${code} angelegt.`);
  }

  /* Artikel-Dialog: aktuellen Artikel als Stammdaten speichern */
  async function saveItemToMaster(it) {
    if (nurAnsicht() || !it.code) return;
    try { await loadMaster(); } catch (e) { toast(e.message); return; }
    await masterRuhe();
    const ent = masterOf(it.code);
    const rec = { code: ent ? ent.code : it.code, name: it.name, category: it.category, origin: it.origin || null, condition: it.condition };
    const nm = E.namenBekannt(it.namen);   // Bezeichnungen je Angebot gehören dazu
    if (nm) rec.namen = nm; else if (ent) delete ent.namen;
    if (ent) Object.assign(ent, rec); else { master.articles.push(rec); master.articles.sort((x, y) => x.code.localeCompare(y.code, 'de', { numeric: true })); }
    const ok = await saveMaster();
    toast(ok === false ? `Nicht gespeichert: ${masterErr || 'die Stammdaten wurden inzwischen an anderer Stelle geändert – bitte erneut speichern.'}` : `Stammdaten für ${it.code} ${ent ? 'aktualisiert' : 'angelegt'}.`);
  }

  /* ---------- Anbindung an Eingabebereich und Importzentrale ---------- */
  W.views.master = renderMasterView;
  Object.assign(W.stammdaten, { laden: loadMaster, geladen: () => !!master, artikel: masterOf, vkName, anpassen: migrateMaster, ausArtikel: saveItemToMaster });
  W.importLeser.stammdaten = {
    async lesen([file]) {
      const [m] = await Promise.all([api('master'), loadVkGruppen()]);
      const basis = m.master || { rev: 0, articles: [] };
      const res = masterAusCsv(await file.arrayBuffer());
      const z = masterZusammenfuehren(res, basis.articles || []);
      const fremd = [...masterFremdeVk(res)];
      const hinweise = [];
      if (!vkg.length) hinweise.push({ stufe: 'warn', text: 'Die VK-Gruppen-Liste ist noch leer. Am besten zuerst die VK-Gruppen importieren – die Gruppennamen helfen beim Vorschlag von Fleischart, Herkunft und Zustand.' });
      if (fremd.length) hinweise.push({ stufe: 'warn', text: `VK-Gruppe nicht in der Liste: ${fremd.slice(0, 8).map(([nr, n]) => `${nr} (${n})`).join(', ')}${fremd.length > 8 ? ' …' : ''} – wird trotzdem eingetragen; bitte unter Stammdaten → VK-Gruppen ergänzen.` });
      if (z.neu.length) hinweise.push({ stufe: 'info', text: 'Neue Artikel: Fleischart, Herkunft und Zustand werden aus Bezeichnung und VK-Gruppe vorgeschlagen und lassen sich danach unter Stammdaten → Artikelstammdaten prüfen.' });
      return { daten: { rev: basis.rev || 0, articles: z.articles, zeilen: Object.fromEntries(res.rows.map((r) => [r.code, r.zeile])) }, zeilen: res.rows.length, fehler: res.fehlerZeilen, hinweise };
    },
    nachher() { master = null; },
  };
})();
