/* STAFL-Plattform · Modul Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Auftrag des Inhabers 28.12.2026,
   Designvorschlag Variante A).
   Reiter: „Zu tun“ und „Erledigt“ (nur mit „bearbeiten“) · „Meine Meldungen“.
   Die Adresse sagt, was auf dem Bildschirm steht (zeigen): #zutun, #erledigt, #meine · #<reiter>/neu, #<reiter>/orte (Formular
   darüber) · #aufgabe/<Kennung> · #aufgabe/<Kennung>/<Schritt> bzw. /aendern (Formular über der Aufgabe). „Zurück“ am Handy
   schließt deshalb immer nur das oberste Fenster.
   Gespeichert wird nur über speichern(). Ein ausgefülltes Formular ist ein Vorgang (vorgang): Es behält Eingaben, Fotos und seinen
   Schlüssel, bis es gespeichert ist – auch wenn das Fenster zwischendurch zu war.
   Welche Knöpfe eine Aufgabe hat, sagt der Server je Aufgabe („moeglich“, „aenderbar“ – HM_SCHRITTE); hier stehen nur
   Beschriftungen und Reihenfolge. Fotos: fotos.js. Kein Inline-Skript (CSP); fremde Texte nur maskiert. */
'use strict';
(() => {
  const API = '../../api/';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (n) => `<svg class="r-i" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  const SEITE = 50;   // so viele Aufgaben auf einmal: jede Zeile lädt ein Vorschaubild
  /* d: Antwort von hausmeister_start · erledigt: {anzahl, aufgaben} · zeilen: so viele von „Zu tun“ · a: offene Aufgabe · bild: gezeigtes Foto */
  const S = { csrf: '', d: null, reiter: '', erledigt: null, zeilen: SEITE, a: null, bild: 0 };

  /* ---------- API ---------- */
  /* Wirft bei jedem Fehler; der Fehler trägt status und code der Antwort */
  async function api(action, body, query = '') {
    let res;
    try {
      res = await fetch(API + '?action=' + action + query, {
        method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': S.csrf } : {}, body: body ? JSON.stringify(body) : undefined,
      });
    } catch { throw new Error('Keine Verbindung zum Server. Bitte erneut versuchen.'); }
    let data = null;
    try { data = await res.json(); } catch { /* keine JSON-Antwort */ }
    if (data && data.code === 'reauth_required' && String(data.anmelden).startsWith('/oidc/')) {   // Sitzung abgelaufen: neu anmelden, danach wieder hierher
      location.assign(data.anmelden + encodeURIComponent(location.href));
      return new Promise(() => {});   // die Seite wird gerade verlassen
    }
    if (res.status === 401) { zeigeAnmeldung(); throw new Error('Bitte erneut anmelden.'); }
    if (!res.ok || !data || !data.ok) throw Object.assign(new Error((data && data.error) || `Der Server antwortet gerade nicht (${res.status}).`), { status: res.status, code: data && data.code });
    return data;
  }
  function toast(text) {
    const t = $('#hm-toast');
    t.textContent = text; t.classList.add('show');
    clearTimeout(toast.uhr); toast.uhr = setTimeout(() => t.classList.remove('show'), 4000);
  }
  function fehler(text) { $('#hm-app').hidden = true; $('#hm-err').hidden = false; $('#hm-err').textContent = text; }
  function zeigeAnmeldung() { $$('dialog[open]').forEach((d) => d.close()); $('#hm-login').hidden = false; $('#hm-app').hidden = true; }

  /* ---------- Bausteine ---------- */
  const tagOrt = (d) => window.STAFL_FORMAT.datum(d);   // TT.MM.JJJJ in deutscher Zeit
  const kurz = (d) => (d.endsWith('.' + S.d.heute.slice(0, 4)) ? d.slice(0, 6) : d);   // Jahr nur, wenn es nicht das laufende ist
  function wann(t) {
    const [tag, uhr] = window.STAFL_FORMAT.datumZeit(t).split(', ');
    const gestern = new Date(S.d.heute + 'T12:00:00'); gestern.setDate(gestern.getDate() - 1);
    return `${tag === tagOrt(S.d.heute) ? 'heute' : tag === tagOrt(gestern) ? 'gestern' : kurz(tag)}, ${uhr}`;
  }
  const marke = (text, art = '') => `<span class="hm-marke ${art}">${esc(text)}</span>`;
  const STANDFARBE = { offen: 'offen', arbeit: 'ok', wartet: 'warn', erledigt: 'ok', zurueckgezogen: '' };
  const standMarke = (a) => marke(a.grund ? S.d.gruende[a.grund] : S.d.stand[a.stand], STANDFARBE[a.stand]);
  const eileMarke = (a) => marke(S.d.eile[a.eile], a.eile === 'sofort' ? 'rot' : '');
  const zuSpaet = (a) => a.termin && a.termin < S.d.heute && ['offen', 'arbeit', 'wartet'].includes(a.stand);
  const bis = (a) => (a.termin ? `<small class="${zuSpaet(a) ? 'rot' : ''}">bis ${kurz(tagOrt(a.termin))}</small>` : '');
  const fotoUrl = (a, foto, klein) => `${API}?action=hausmeister_foto&id=${a.id}&foto=${foto}${klein ? '&klein=1' : ''}`;
  const bild = (a, foto = a.foto) => (foto ? `<img class="hm-bild" src="${fotoUrl(a, foto, true)}" alt="" loading="lazy">` : `<span class="hm-bild leer">${icon('kamera')}</span>`);

  /* ---------- Listen ---------- */
  const REITER = { zutun: () => S.d.bearbeiten, erledigt: () => S.d.bearbeiten, meine: () => true };
  const standardReiter = () => (S.d.bearbeiten ? 'zutun' : 'meine');

  function zeile(a) {
    const unter = a.grund === 'rueckfrage' && a.letzter ? `${a.letzter.von} fragt: ${a.letzter.text}` : a.erledigt ? a.erledigt.text : a.text;
    const wannKurz = a.erledigt ? wann(a.erledigt.t).split(',')[0] : a.termin ? 'bis ' + kurz(tagOrt(a.termin)) : wann(a.t).split(',')[0];
    const spalten = a.erledigt
      ? `<span>${esc(a.erledigt.von)}<small>${wann(a.erledigt.t)}</small></span>`
      : `<span>${eileMarke(a)}${bis(a)}</span><span class="hm-sp-stand">${standMarke(a)}</span>`;
    return `<li><a class="hm-zeile" href="#aufgabe/${a.id}">
      <span class="hm-was">${bild(a, a.nachher || a.foto)}<span><b>${esc(a.titel)}</b>${unter ? `<small class="hm-lang">${esc(unter)}</small>` : ''}<small class="hm-klein ${zuSpaet(a) ? 'rot' : ''}">${esc(a.ort)} · ${wannKurz}</small></span></span>
      <span>${esc(a.ort)}</span>${spalten}<span>${esc(a.von)}<small>${wann(a.t)}</small></span></a></li>`;
  }
  const kopf = (namen) => `<div class="hm-kopf" aria-hidden="true">${namen.map((n) => `<span>${n}</span>`).join('')}</div>`;
  const mehrKnopf = (text) => `<button class="btn hm-mehr" type="button" id="hm-mehr">${text}</button>`;
  const leer = (text) => `<p class="hm-leer">${esc(text)}</p>`;

  function zuTunHTML() {
    const ort = $('#hm-ort').value, q = $('#hm-suche').value;
    const l = S.d.zuTun.filter((a) => (!ort || a.ort === ort) && window.STAFL_SUCHE.findet(q, a.titel, a.ort, a.von, a.text, String(a.nr)));
    if (!l.length) return leer(ort || q ? 'Dazu gibt es nichts zu tun.' : 'Es gibt nichts zu tun.');
    return `<div class="hm-liste">${kopf(['Aufgabe', 'Ort', 'Wie eilig', 'Stand', 'Eingestellt'])}${Object.entries(S.d.eile).map(([id, name]) => {
      const g = l.slice(0, S.zeilen).filter((a) => a.eile === id);
      return g.length ? `<section><h2 class="${id === 'sofort' ? 'rot' : ''}">${name}</h2><ul>${g.map(zeile).join('')}</ul></section>` : '';
    }).join('')}</div>${l.length > S.zeilen ? mehrKnopf('Weitere anzeigen') : ''}`;
  }
  function erledigtHTML() {
    if (!S.erledigt) return leer('Wird geladen …');
    const { aufgaben, anzahl } = S.erledigt;
    if (!anzahl) return leer($('#hm-suche').value ? 'Dazu ist nichts erledigt.' : 'Noch ist nichts erledigt.');
    return `<div class="hm-liste erledigt">${kopf(['Aufgabe', 'Ort', 'Erledigt', 'Eingestellt'])}<ul>${aufgaben.map(zeile).join('')}</ul></div>`
      + (aufgaben.length < anzahl ? mehrKnopf('Ältere anzeigen') : '');
  }
  function karte(a) {
    const paar = a.foto && a.nachher;
    const text = a.erledigt ? `${a.erledigt.von}, ${wann(a.erledigt.t)}${a.erledigt.text ? ': ' + a.erledigt.text : ''}`
      : a.grund === 'rueckfrage' && a.letzter ? `${a.letzter.von}: ${a.letzter.text}` : `${a.ort} · seit ${wann(a.t).split(',')[0]}`;
    const knopf = a.moeglich.includes('antworten') ? ['antworten', 'Antworten'] : a.moeglich.includes('oeffnen') ? ['oeffnen', 'Noch nicht in Ordnung'] : null;
    return `<article class="hm-karte"><a href="#aufgabe/${a.id}">
      ${paar ? `<div class="hm-paar"><figure><img src="${fotoUrl(a, a.foto, true)}" alt="" loading="lazy"><figcaption>Vorher</figcaption></figure><figure><img src="${fotoUrl(a, a.nachher, true)}" alt="" loading="lazy"><figcaption>Nachher</figcaption></figure></div>` : ''}
      <div class="hm-karte-text">${paar ? '' : bild(a, a.foto || a.nachher)}<div><div class="hm-karte-kopf"><h2>${esc(a.titel)}</h2>${standMarke(a)}</div><p>${esc(text)}</p></div></div></a>
      ${knopf ? `<button class="btn" type="button" data-ziel="#aufgabe/${a.id}/${knopf[0]}">${knopf[1]}</button>` : ''}</article>`;
  }
  const meineHTML = () => (S.d.meine.length ? `<div class="hm-karten">${S.d.meine.map(karte).join('')}</div>` : leer('Sie haben noch nichts gemeldet.'));

  function zeichnen() {
    const sichtbar = Object.keys(REITER).filter((r) => REITER[r]());
    $('#hm-reiter').hidden = sichtbar.length < 2;
    for (const b of $$('#hm-reiter button')) { b.hidden = !sichtbar.includes(b.dataset.reiter); b.setAttribute('aria-selected', String(b.dataset.reiter === S.reiter)); }
    $('#hm-zahl').textContent = S.d.zuTun ? S.d.zuTun.length : '';
    $('#hm-orte').hidden = !S.d.verwalten;
    $('#hm-filter').hidden = S.reiter === 'meine';
    const sel = $('#hm-ort'), ort = sel.value;
    const orte = [...new Set((S.d.zuTun || []).map((a) => a.ort))].sort((a, b) => a.localeCompare(b, 'de'));
    sel.innerHTML = `<option value="">Alle Orte</option>${orte.map((o) => `<option>${esc(o)}</option>`).join('')}`;
    sel.value = orte.includes(ort) ? ort : '';
    sel.hidden = S.reiter !== 'zutun';
    $('#hm-inhalt').innerHTML = { zutun: zuTunHTML, erledigt: erledigtHTML, meine: meineHTML }[S.reiter]();
  }
  /* Erledigte vom Server: neue Suche von vorn, sonst die nächsten anhängen */
  async function erledigteLaden(weiter = false) {
    const q = $('#hm-suche').value, bisher = weiter ? S.erledigt.aufgaben : [];
    const r = await api('hausmeister_erledigt', null, `&q=${encodeURIComponent(q)}&ab=${bisher.length}`);
    if (q !== $('#hm-suche').value) return;   // inzwischen weitergetippt
    S.erledigt = { anzahl: r.anzahl, aufgaben: [...bisher, ...r.aufgaben] };
    if (S.reiter === 'erledigt') zeichnen();
  }
  async function laden() {
    S.d = await api('hausmeister_start');
    if (S.reiter === 'erledigt') await erledigteLaden();
    zeichnen();
  }

  /* ---------- Speichern ---------- */
  /* Ein ausgefülltes Formular. key sagt, wofür; daten werden beim Speichern mitgeschickt. Mit seinem Schlüssel erkennt der Server ein
     zweites Absenden desselben Formulars (Antwort verloren gegangen, doppelt getippt) und speichert nicht noch einmal. */
  const V = {};
  function vorgang(form, key, daten = {}) {
    if (V[form] && V[form].key === key) return false;   // schon angefangen: Eingaben stehen noch da
    V[form] = { key, daten: { ...daten, schluessel: [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('') } };
    return true;
  }
  /* Der einzige Weg zu speichern: sperrt solange das Fenster (auch × und Escape), lädt auf dem Server fehlende Fotos einmal nach und
     frischt danach die Liste auf. Rückgabe: Antwort oder null – dann steht die Meldung im Fenster und nichts ist verloren. */
  async function speichern(dlg, action, daten, fotos = null) {
    const meldung = $('.dlg-foot .hm-meldung', dlg);
    if (dlg.dataset.busy) return null;
    dlg.dataset.busy = '1'; meldung.textContent = 'Wird gespeichert …';
    const senden = async () => api(action, fotos ? { ...daten, fotos: await fotos.fertig() } : daten);
    try {
      const r = await senden().catch((e) => { if (e.code !== 'fotos_fehlen') throw e; fotos.erneut(); return senden(); });
      meldung.textContent = '';
      laden().catch(() => toast('Gespeichert. Die Liste ließ sich gerade nicht auffrischen.'));
      return r;
    } catch (e) {
      meldung.textContent = e.message;
      if (e.status === 409) await auffrischen();
      return null;
    } finally { delete dlg.dataset.busy; zeigen(); }
  }
  /* Jemand war schneller: neuen Stand holen, Eingaben behalten */
  async function auffrischen() {
    try {
      if (S.a) { S.a = (await api('hausmeister_aufgabe', null, '&id=' + S.a.id)).aufgabe; aufgabeZeichnen(true); }
      await laden();
    } catch { /* die Meldung zum Speichern steht schon da */ }
  }

  /* ---------- Eine Aufgabe ---------- */
  const WAS = { einstellen: 'hat die Aufgabe eingestellt', anfangen: 'hat angefangen', erledigen: 'hat sie erledigt', antworten: 'hat geantwortet', oeffnen: 'hat sie wieder geöffnet',
    zurueckziehen: 'hat sie zurückgezogen', vermerk: 'hat vermerkt', aendern: 'hat geändert' };
  const alleFotos = () => S.a.verlauf.flatMap((v) => v.fotos);
  const fotoKnopf = (f, i) => `<button type="button" data-foto="${i}" aria-current="${i === S.bild}" aria-label="Foto ${i + 1} zeigen"><img src="${fotoUrl(S.a, f, true)}" alt="" loading="lazy"></button>`;
  function eintragHTML(v) {
    const was = v.was === 'warten' ? (v.grund === 'rueckfrage' ? 'fragt' : 'wartet: ' + S.d.gruende[v.grund]) : WAS[v.was];
    return `<li><span class="hm-kuerzel" aria-hidden="true">${esc(v.von.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase())}</span>
      <div><b>${esc(v.von)}</b> ${esc(was)}<small>${wann(v.t)}</small>${v.text ? `<div class="hm-notiz">${esc(v.text)}</div>` : ''}
      ${v.fotos.length && v.was !== 'einstellen' ? `<div class="hm-streifen">${v.fotos.map((f) => fotoKnopf(f, alleFotos().indexOf(f))).join('')}</div>` : ''}</div></li>`;
  }
  function galerieHTML() {
    const fotos = alleFotos(), gross = fotoUrl(S.a, fotos[S.bild]);
    return `<a href="${gross}" target="_blank" rel="noopener" aria-label="Foto groß ansehen"><img src="${gross}" alt="Foto ${S.bild + 1} zur Aufgabe">${fotos.length > 1 ? `<span>Foto ${S.bild + 1} von ${fotos.length}</span>` : ''}</a>
      ${fotos.length > 1 ? `<div class="hm-streifen">${fotos.map(fotoKnopf).join('')}</div>` : ''}`;
  }
  function fotoZeigen(i) {
    S.bild = i;
    $('.hm-galerie').innerHTML = galerieHTML();
    for (const b of $$('#dlg-aufgabe [data-foto]')) b.setAttribute('aria-current', String(+b.dataset.foto === i));
    $('.hm-galerie').scrollIntoView({ block: 'nearest' });
  }
  const KNOPF = { anfangen: 'Anfangen', warten: 'Wartet …', erledigen: 'Erledigt', antworten: 'Antworten', oeffnen: 'Noch nicht in Ordnung', vermerk: 'Vermerk oder Foto', zurueckziehen: 'Zurückziehen' };

  function aufgabeZeichnen(mitMeldung = false) {
    const a = S.a, kann = (s) => a.moeglich.includes(s), meldung = mitMeldung && $('#au-fehler') ? $('#au-fehler').textContent : '';
    // Wer gefragt ist, antwortet – ein bloßer Vermerk ließe die Aufgabe weiter warten
    const gefragt = a.eigen && kann('antworten'), schnell = gefragt ? 'antworten' : 'vermerk';
    // Der Hauptknopf ist der nächste übliche Schritt; alles andere steht daneben
    const haupt = [gefragt && 'antworten', a.stand === 'arbeit' && 'erledigen', 'anfangen'].find((s) => s && kann(s));
    const knopf = (s, art = '') => `<button class="btn ${art}" type="button" ${s === 'anfangen' ? 'id="au-anfangen"' : `data-ziel="#aufgabe/${a.id}/${s}"`}>${s === 'anfangen' && a.stand === 'wartet' ? 'Weitermachen' : KNOPF[s]}</button>`;
    const marken = eileMarke(a) + standMarke(a);
    S.bild = Math.min(S.bild, Math.max(0, alleFotos().length - 1));
    vorgang('schnell', a.id + '/' + schnell, { id: a.id, schritt: schnell });
    $('#au-inhalt').innerHTML = `
      <div class="dlg-head"><div class="hm-titel hm-breit-nur"><h2 id="au-titel">${esc(a.titel)}</h2>${marken}</div><h2 class="hm-schmal-nur" aria-hidden="true">${esc(a.ort)}</h2>
        <button class="btn icon ghost" type="button" data-zu aria-label="Schließen">×</button></div>
      <div class="dlg-body hm-zwei">
        ${alleFotos().length ? `<div class="hm-galerie">${galerieHTML()}</div>` : ''}
        <div class="hm-angaben"><div class="hm-titel hm-schmal-nur">${marken}<h3>${esc(a.titel)}</h3></div>
          ${a.text ? `<p class="hm-text">${esc(a.text)}</p>` : ''}
          <p class="hm-wo">${esc(a.ort)}, Nr. ${a.nr}, eingestellt von ${esc(a.von)}${bis(a)}</p>
          <ol class="hm-verlauf">${a.verlauf.map(eintragHTML).join('')}</ol>
          ${kann(schnell) ? `<form class="hm-schnell" id="au-schnell" data-ohne-warnung><label class="hm-feld"><span>${gefragt ? 'Ihre Antwort' : 'Vermerk'}</span><input type="text" id="au-text" maxlength="2000" autocomplete="off" value="${esc(V.schnell.text)}"></label>
            <button class="btn icon" type="button" data-ziel="#aufgabe/${a.id}/${schnell}" aria-label="Mit Foto" title="Mit Foto">${icon('kamera')}</button><button class="btn" type="submit">${gefragt ? 'Antworten' : 'Eintragen'}</button></form>` : ''}</div>
      </div>
      <div class="dlg-foot"><p class="hm-meldung" id="au-fehler" role="alert">${esc(meldung)}</p>
        <div class="hm-links">${a.aenderbar ? `<button class="hm-link" type="button" data-ziel="#aufgabe/${a.id}/aendern">Ändern</button>` : ''}${kann('zurueckziehen') ? `<button class="hm-link" type="button" data-ziel="#aufgabe/${a.id}/zurueckziehen">Zurückziehen</button>` : ''}</div>
        ${kann('vermerk') && !gefragt ? knopf('vermerk', 'hm-schmal-nur') : ''}${['warten', 'antworten', 'oeffnen', 'erledigen'].filter((s) => s !== haupt && kann(s)).map((s) => knopf(s)).join('')}
        ${haupt ? knopf(haupt, 'primary') : ''}</div>`;
  }
  /* Aufgabe holen und zeigen; bis sie da ist, steht schon ihr Titel aus der Liste. false: nicht (mehr) gefragt */
  async function aufgabeOeffnen(id) {
    const dlg = $('#dlg-aufgabe');
    if (S.a && S.a.id === id && dlg.open) return true;
    const zeile = [...(S.d.zuTun || []), ...S.d.meine, ...(S.erledigt ? S.erledigt.aufgaben : [])].find((a) => a.id === id);
    S.a = null; S.bild = 0;
    $('#au-inhalt').innerHTML = `<div class="dlg-head"><h2 id="au-titel">${esc(zeile ? zeile.titel : 'Aufgabe')}</h2><button class="btn icon ghost" type="button" data-zu aria-label="Schließen">×</button></div><p class="hm-laedt" role="status">Wird geladen …</p>`;
    if (!dlg.open) dlg.showModal();
    let a = null;
    try { a = (await api('hausmeister_aufgabe', null, '&id=' + encodeURIComponent(id))).aufgabe; } catch (e) { if (teile()[1] === id) { toast(e.message); zurListe(); } return false; }
    if (teile()[0] !== 'aufgabe' || teile()[1] !== id) return false;   // inzwischen geschlossen oder eine andere geöffnet
    S.a = a; aufgabeZeichnen();
    return true;
  }
  /* Nach jedem gespeicherten Schritt: neuer Stand ins Fenster */
  function uebernehmen(r, text) {
    if (teile()[0] === 'aufgabe' && teile()[1] === r.aufgabe.id) { S.a = r.aufgabe; aufgabeZeichnen(); }
    if (!r.neu) toast('Das war schon gespeichert.'); else if (text) toast(text);
  }
  async function anfangen() {
    vorgang('anfangen', S.a.id + '/' + S.a.verlauf.length, { id: S.a.id, schritt: 'anfangen' });
    const r = await speichern($('#dlg-aufgabe'), 'hausmeister_schritt', V.anfangen.daten);
    if (r) uebernehmen(r, '');   // der neue Stand steht im Fenster
  }
  async function schnellSenden() {
    const v = V.schnell, r = await speichern($('#dlg-aufgabe'), 'hausmeister_schritt', { ...v.daten, text: v.text || '' });
    if (r) { V.schnell = null; uebernehmen(r, v.daten.schritt === 'antworten' ? 'Antwort gesendet.' : 'Eingetragen.'); }
  }

  /* ---------- Formulare ---------- */
  async function fotoSenden(blob) {
    const daten = await new Promise((ok, nein) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1]); r.onerror = () => nein(new Error('Das Foto ließ sich nicht lesen.')); r.readAsDataURL(blob); });
    return (await api('hausmeister_foto_hochladen', { groesse: blob.size, daten })).foto;
  }
  let fSchritt, fMelden;              // Fotobausteine der beiden Formulare (nach dem Start)
  const wahl = (name, werte, an) => Object.entries(werte).map(([id, text]) => `<label class="${id === 'sofort' ? 'rot' : ''}"><input class="sr-only" type="radio" name="${name}" value="${id}"${id === an ? ' checked' : ''}>${esc(text)}</label>`).join('');
  const gewaehlt = (name) => ($(`[name=${name}]:checked`) || {}).value || '';
  /* Formular schließen, wenn es noch dasteht (am Handy kann man mit „Zurück“ schneller sein) */
  const fertig = (adresse, weiter = zurueck) => { if (location.hash === adresse) weiter(); };

  /* Schritte mit Fenster: Titel, Knopf, Textfeld (pflicht = ohne „freiwillig“), foto = Beschriftung der Fotos, danach = Hinweis */
  const SCHRITTE = {
    vermerk: { titel: 'Vermerk oder Foto', knopf: 'Eintragen', text: 'Vermerk', foto: 'Fotos', danach: 'Eingetragen.' },
    warten: { titel: 'Aufgabe wartet', knopf: 'Speichern', text: 'Vermerk', danach: 'Gespeichert.' },
    erledigen: { titel: 'Erledigt melden', knopf: 'Erledigt melden', text: 'Vermerk', foto: 'Foto vom Ergebnis', danach: 'Erledigt gemeldet.' },
    antworten: { titel: 'Rückfrage beantworten', knopf: 'Antwort senden', text: 'Ihre Antwort', pflicht: true, foto: 'Fotos', danach: 'Antwort gesendet.' },
    oeffnen: { titel: 'Noch nicht in Ordnung', knopf: 'Wieder öffnen', text: 'Was fehlt noch?', pflicht: true, foto: 'Fotos', danach: 'Die Aufgabe ist wieder offen.' },
    zurueckziehen: { titel: 'Aufgabe zurückziehen', knopf: 'Zurückziehen', text: 'Vermerk', danach: 'Zurückgezogen.' },
  };
  function schrittFeld() {
    const schritt = V.schritt.daten.schritt, s = SCHRITTE[schritt], frage = schritt === 'warten' && gewaehlt('grund') === 'rueckfrage';
    $('#sch-textname').innerHTML = frage ? `Ihre Frage an ${esc(S.a.von)}` : esc(s.text) + (s.pflicht ? '' : ' <i>freiwillig</i>');
    $('#sch-bescheid').textContent = (frage || schritt === 'erledigen') && !S.a.eigen ? `${S.a.von} ${S.a.bescheid ? 'bekommt eine E-Mail.' : 'sieht es unter „Meine Meldungen“.'}` : '';
  }
  function schrittOeffnen(schritt) {
    const s = SCHRITTE[schritt];
    if (vorgang('schritt', `${S.a.id}/${schritt}`, { id: S.a.id, schritt })) { fSchritt.leeren(); $('#sch-text').value = ''; $('#sch-gruende').innerHTML = wahl('grund', S.d.gruende, ''); }
    if (V.schnell && V.schnell.text && V.schnell.daten.schritt === schritt) {   // im Schnellfeld angefangen, jetzt mit Foto
      $('#sch-text').value = V.schnell.text; V.schnell.text = $('#au-text').value = '';
    }
    $('#sch-titel').textContent = s.titel; $('#sch-aufgabe').textContent = S.a.titel; $('#sch-ok').textContent = s.knopf; $('#sch-fehler').textContent = '';
    $('#sch-grund').hidden = schritt !== 'warten';
    $('#sch-fotofeld').hidden = !s.foto; $('#sch-fotoname').textContent = s.foto || '';
    schrittFeld();
    $('#dlg-schritt').showModal();
  }
  async function schrittSenden() {
    const { schritt } = V.schritt.daten, adresse = location.hash;
    const r = await speichern($('#dlg-schritt'), 'hausmeister_schritt', { ...V.schritt.daten, text: $('#sch-text').value, grund: gewaehlt('grund') }, SCHRITTE[schritt].foto ? fSchritt : null);
    if (!r) return;
    V.schritt = null;
    uebernehmen(r, SCHRITTE[schritt].danach);
    fertig(adresse, ['erledigen', 'zurueckziehen'].includes(schritt) ? zurListe : zurueck);
  }

  const ANDERER = '*';   // Auswahl „Anderer Ort …“
  function meldenOrt() {
    const frei = !S.d.orte.length || $('#me-ort').value === ANDERER;
    $('#me-ort-feld').hidden = !S.d.orte.length;
    $('#me-ort-frei-feld').hidden = !frei;
    $('#me-ort-frei-name').textContent = S.d.orte.length ? 'Welcher Ort?' : 'Wo?';
    return frei ? $('#me-ort-frei').value.trim() : $('#me-ort').value;
  }
  /* Hinweis gegen Doppelmeldungen: was am gewählten Ort schon gemeldet ist */
  async function schonGemeldet() {
    const ort = meldenOrt();
    let l = [];
    if (ort && !V.melden.daten.id) try { l = (await api('hausmeister_am_ort', null, '&ort=' + encodeURIComponent(ort))).aufgaben; } catch { /* nur ein Hinweis */ }
    if (ort !== meldenOrt()) return;
    $('#me-schon').hidden = !l.length;
    $('#me-schon').textContent = l.length ? `Hier schon gemeldet: ${l.slice(0, 4).map((a) => `„${a.titel}“ (${S.d.stand[a.stand]})`).join(', ')}` : '';
  }
  /* Formular für eine neue Aufgabe (a = null) oder zum Ändern der Angaben einer bestehenden */
  function meldenOeffnen(a = null) {
    if (vorgang('melden', a ? a.id : 'neu', a ? { id: a.id } : {})) {
      const v = a || { titel: '', text: '', termin: '', eile: 'woche', ort: '' }, bekannt = S.d.orte.includes(v.ort);
      fMelden.leeren();
      $('#me-was').value = v.titel; $('#me-text').value = v.text; $('#me-termin').value = v.termin;
      $('#me-mehr').open = !!(v.text || v.termin);
      $('#me-eile').innerHTML = wahl('eile', S.d.eile, v.eile);
      $('#me-ort').innerHTML = `<option value="">Bitte wählen</option>${S.d.orte.map((o) => `<option>${esc(o)}</option>`).join('')}<option value="${ANDERER}">Anderer Ort …</option>`;
      $('#me-ort').value = bekannt || !v.ort ? v.ort : ANDERER; $('#me-ort-frei').value = bekannt ? '' : v.ort;
      if (a) V.melden.daten.r = a.r;
    }
    $('#me-titel').textContent = a ? 'Aufgabe ändern' : 'Aufgabe einstellen'; $('#me-ok').textContent = a ? 'Speichern' : 'Aufgabe einstellen';
    $('#me-fotos').hidden = !!a; $('#me-fehler').textContent = '';
    schonGemeldet();
    $('#dlg-melden').showModal();
  }
  async function meldenSenden() {
    const v = V.melden, neu = !v.daten.id, adresse = location.hash;
    const r = await speichern($('#dlg-melden'), neu ? 'hausmeister_einstellen' : 'hausmeister_aendern',
      { ...v.daten, titel: $('#me-was').value, ort: meldenOrt(), eile: gewaehlt('eile'), termin: $('#me-termin').value, text: $('#me-text').value }, neu ? fMelden : null);
    if (!r) { if (!neu && S.a) v.daten.r = S.a.r; return; }   // nach „inzwischen geändert“ gilt der neue Stand, den man jetzt vor sich hat
    V.melden = null;
    if (neu) toast(`Aufgabe ${r.aufgabe.nr} ist eingestellt.`); else uebernehmen(r, 'Geändert.');
    fertig(adresse);
  }

  let orteRev = 0;
  function orteOeffnen() { orteRev = S.d.orteRev; $('#or-liste').value = S.d.orte.join('\n'); $('#or-fehler').textContent = ''; $('#dlg-orte').showModal(); }
  async function orteSenden() {
    const adresse = location.hash;
    if (!await speichern($('#dlg-orte'), 'hausmeister_orte_save', { rev: orteRev, orte: $('#or-liste').value.split('\n').filter((o) => o.trim()) })) return;
    V.melden = null;   // die Auswahl im Formular neu aufbauen
    toast('Orte gespeichert.'); fertig(adresse);
  }

  /* ---------- Adresse ---------- */
  const teile = () => location.hash.slice(1).split('/');
  /* Fenster, die laut Adresse offen sind, von unten nach oben */
  function ebenen() {
    const [was, zwei, drei] = teile();
    if (was === 'aufgabe') return ['dlg-aufgabe', ...(drei === 'aendern' ? ['dlg-melden'] : drei ? ['dlg-schritt'] : [])];
    return { neu: ['dlg-melden'], orte: ['dlg-orte'] }[zwei] || [];
  }
  /* Jedes geöffnete Fenster ist ein Eintrag im Verlauf des Browsers; tiefe zählt sie ab der Liste */
  const tiefe = () => (history.state && history.state.tiefe) || 0;
  function gehe(adresse) { history.pushState({ tiefe: tiefe() + 1 }, '', adresse); zeigen(); }
  function ersetze(adresse) { history.replaceState(history.state, '', adresse); zeigen(); }
  /* Oberstes Fenster schließen. Ohne eigenen Eintrag davor (Adresse aus einer E-Mail) tritt die Ebene darunter an ihre Stelle. */
  function zurueck() {
    if (tiefe()) { history.back(); return; }
    ersetze(ebenen().length > 1 ? '#aufgabe/' + teile()[1] : '#' + S.reiter);
  }
  async function zurListe() {
    if (tiefe()) await new Promise((ok) => { window.addEventListener('popstate', ok, { once: true }); history.go(-tiefe()); });
    if (ebenen().length) ersetze('#' + S.reiter);
  }
  /* Bildschirm an die Adresse angleichen – solange gespeichert wird, erst danach (speichern) */
  async function zeigen() {
    if ($('dialog[data-busy]')) return;
    const [was, zwei, drei] = teile(), soll = ebenen();
    for (const d of $$('dialog[open]').reverse()) if (!soll.includes(d.id)) d.close();
    if (was === 'aufgabe') {
      if (!await aufgabeOeffnen(zwei) || !drei || $('#' + soll[1]).open) return;
      if (drei === 'aendern' && S.a.aenderbar) meldenOeffnen(S.a);
      else if (SCHRITTE[drei] && S.a.moeglich.includes(drei)) schrittOeffnen(drei);
      else ersetze('#aufgabe/' + zwei);   // geht inzwischen nicht mehr
      return;
    }
    const r = REITER[was] && REITER[was]() ? was : standardReiter();
    if (r !== was) history.replaceState(history.state, '', '#' + r);
    if (r !== S.reiter) {
      S.reiter = r; S.erledigt = null; S.zeilen = SEITE; $('#hm-suche').value = '';
      if (r === 'erledigt') erledigteLaden().catch((e) => toast(e.message));
    }
    zeichnen();
    if (zwei === 'neu' && !$('#dlg-melden').open) meldenOeffnen();
    if (zwei === 'orte' && S.d.verwalten && !$('#dlg-orte').open) orteOeffnen();
  }

  /* ---------- Ereignisse ---------- */
  document.addEventListener('click', (e) => {
    const t = e.target, bei = (s) => t.closest(s);
    if (bei('[data-zu]')) { const d = bei('dialog'); if (!d.dataset.busy) d.close(); return; }
    if (bei('[data-ziel]')) { if (!bei('dialog[data-busy]')) gehe(bei('[data-ziel]').dataset.ziel); return; }
    if (bei('.hm-zeile, .hm-karte > a')) { if (!e.ctrlKey && !e.metaKey && !e.shiftKey) { e.preventDefault(); gehe(bei('a').getAttribute('href')); } return; }
    if (bei('[data-reiter]')) { ersetze('#' + bei('[data-reiter]').dataset.reiter); return; }
    if (bei('#hm-neu')) { gehe(`#${S.reiter}/neu`); return; }
    if (bei('#hm-orte')) { gehe(`#${S.reiter}/orte`); return; }
    if (bei('#hm-mehr')) { if (S.reiter === 'erledigt') erledigteLaden(true).catch((x) => toast(x.message)); else { S.zeilen += SEITE; zeichnen(); } return; }
    if (bei('[data-foto]')) { fotoZeigen(+bei('[data-foto]').dataset.foto); return; }
    if (bei('#au-anfangen')) anfangen();
  });
  document.addEventListener('submit', (e) => { e.preventDefault(); ({ 'au-schnell': schnellSenden, schritt: schrittSenden, melden: meldenSenden, orte: orteSenden }[e.target.id])(); });
  for (const d of $$('dialog')) {
    d.addEventListener('cancel', (e) => { if (d.dataset.busy) e.preventDefault(); });   // Escape nicht, solange gespeichert wird
    d.addEventListener('close', () => { if (ebenen().includes(d.id)) zurueck(); });     // mit × oder Escape geschlossen: Adresse nachziehen
  }
  window.addEventListener('popstate', zeigen);
  document.addEventListener('input', (e) => {
    if (e.target.id === 'au-text') V.schnell.text = e.target.value;
    const d = e.target.closest('dialog:not([data-busy])'), m = d && $('.dlg-foot .hm-meldung', d);
    if (m) m.textContent = '';   // die Meldung gilt nur, bis jemand etwas ändert
  });
  $('#sch-gruende').addEventListener('change', schrittFeld);
  for (const id of ['#me-ort', '#me-ort-frei']) $(id).addEventListener('input', () => { meldenOrt(); $('#me-schon').hidden = true; clearTimeout(S.ortUhr); S.ortUhr = setTimeout(schonGemeldet, 250); });
  $('#hm-ort').addEventListener('change', zeichnen);
  $('#hm-suche').addEventListener('input', () => {
    if (S.reiter !== 'erledigt') { zeichnen(); return; }
    clearTimeout(S.uhr); S.uhr = setTimeout(() => erledigteLaden().catch((e) => toast(e.message)), 250);
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && S.d && !$('dialog[open]')) laden().catch(() => {}); });   // zurück im Fenster: Stand auffrischen

  /* ---------- Start ---------- */
  (async () => {
    try {
      const st = await api('status');
      if (!st.loggedIn) { zeigeAnmeldung(); return; }
      S.csrf = st.csrf || '';
      if (window.STAFL_THEME) window.STAFL_THEME.konto(st.user, S.csrf, API);
      S.d = await api('hausmeister_start');
    } catch (e) { if ($('#hm-login').hidden) fehler(e.message); return; }
    fMelden = window.STAFL_HM_FOTOS($('#me-fotos'), { max: S.d.maxFotos, senden: fotoSenden });
    fSchritt = window.STAFL_HM_FOTOS($('#sch-fotos'), { max: S.d.maxFotos, senden: fotoSenden });
    S.reiter = standardReiter();   // unter einer direkt geöffneten Aufgabe
    zeichnen(); $('#hm-app').hidden = false;
    zeigen();
  })();
})();
