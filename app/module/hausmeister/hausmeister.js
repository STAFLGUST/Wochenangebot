/* STAFL-Plattform · Modul Hausmeister – Aufgaben mit Fotos einstellen und abarbeiten (Auftrag des Inhabers 28.12.2026,
   Designvorschlag Variante A).
   Reiter: „Zu tun“ und „Erledigt“ (nur mit „bearbeiten“) · „Meine Meldungen“. Adresse: #zutun, #erledigt, #meine,
   #meine/neu (öffnet das Formular), #aufgabe/<Kennung> (öffnet die Aufgabe; „Zurück“ am Handy schließt sie wieder).
   Welche Knöpfe eine Aufgabe hat, sagt der Server je Aufgabe („moeglich“, „aenderbar“ – HM_SCHRITTE); hier stehen nur
   Beschriftungen und Reihenfolge. Alle Schritte außer „Anfangen“ laufen über ein Fenster (SCHRITTE unten).
   Ein geschlossenes Formular behält seine Eingaben und Fotos, bis es abgeschickt ist oder für etwas anderes gebraucht wird.
   Fotos: fotos.js. Kein Inline-Skript (CSP); fremde Texte nur maskiert. */
'use strict';
(() => {
  const API = '../../api/';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (n) => `<svg class="r-i" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  /* d: Antwort von hausmeister_start · erledigt: {q, anzahl, aufgaben} · a: offene Aufgabe · bild: gezeigtes Foto */
  const S = { csrf: '', d: null, reiter: '', erledigt: null, a: null, bild: 0, vonListe: false };

  /* ---------- API ---------- */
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
    if (res.status === 401) { zeigeAnmeldung(); throw new Error('Bitte erneut anmelden.'); }
    if (!res.ok || !data || !data.ok) throw new Error((data && data.error) || `Der Server antwortet gerade nicht (${res.status}).`);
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
  const zuSpaet = (a) => a.termin && a.termin < S.d.heute && S.d.stand[a.stand] !== S.d.stand.erledigt;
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
  const leer = (text) => `<p class="hm-leer">${esc(text)}</p>`;

  function zuTunHTML() {
    const ort = $('#hm-ort').value, q = $('#hm-suche').value;
    const l = S.d.zuTun.filter((a) => (!ort || a.ort === ort) && window.STAFL_SUCHE.findet(q, a.titel, a.ort, a.von, a.text, String(a.nr)));
    if (!l.length) return leer(ort || q ? 'Dazu gibt es nichts zu tun.' : 'Es gibt nichts zu tun.');
    return `<div class="hm-liste">${kopf(['Aufgabe', 'Ort', 'Wie eilig', 'Stand', 'Eingestellt'])}${Object.entries(S.d.eile).map(([id, name]) => {
      const g = l.filter((a) => a.eile === id);
      return g.length ? `<section><h2 class="${id === 'sofort' ? 'rot' : ''}">${name}</h2><ul>${g.map(zeile).join('')}</ul></section>` : '';
    }).join('')}</div>`;
  }
  function erledigtHTML() {
    if (!S.erledigt) return leer('Wird geladen …');
    const { aufgaben, anzahl } = S.erledigt;
    if (!anzahl) return leer($('#hm-suche').value ? 'Dazu ist nichts erledigt.' : 'Noch ist nichts erledigt.');
    return `<div class="hm-liste erledigt">${kopf(['Aufgabe', 'Ort', 'Erledigt', 'Eingestellt'])}<ul>${aufgaben.map(zeile).join('')}</ul></div>`
      + (aufgaben.length < anzahl ? '<button class="btn hm-mehr" type="button" id="hm-mehr">Ältere anzeigen</button>' : '');
  }
  function karte(a) {
    const paar = a.foto && a.nachher;
    const text = a.erledigt ? `${a.erledigt.von}, ${wann(a.erledigt.t)}${a.erledigt.text ? ': ' + a.erledigt.text : ''}`
      : a.grund === 'rueckfrage' && a.letzter ? `${a.letzter.von}: ${a.letzter.text}` : `${a.ort} · seit ${wann(a.t).split(',')[0]}`;
    const knopf = a.moeglich.includes('antworten') ? ['antworten', 'Antworten'] : a.moeglich.includes('oeffnen') ? ['oeffnen', 'Noch nicht in Ordnung'] : null;
    return `<article class="hm-karte"><a href="#aufgabe/${a.id}">
      ${paar ? `<div class="hm-paar"><figure><img src="${fotoUrl(a, a.foto, true)}" alt="" loading="lazy"><figcaption>Vorher</figcaption></figure><figure><img src="${fotoUrl(a, a.nachher, true)}" alt="" loading="lazy"><figcaption>Nachher</figcaption></figure></div>` : ''}
      <div class="hm-karte-text">${paar ? '' : bild(a, a.foto || a.nachher)}<div><div class="hm-karte-kopf"><h2>${esc(a.titel)}</h2>${standMarke(a)}</div><p>${esc(text)}</p></div></div></a>
      ${knopf ? `<button class="btn" type="button" data-schritt="${knopf[0]}" data-id="${a.id}">${knopf[1]}</button>` : ''}</article>`;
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
    S.reiter = REITER[S.reiter] && REITER[S.reiter]() ? S.reiter : standardReiter();
    if (S.reiter === 'erledigt') await erledigteLaden(); else S.erledigt = null;
    zeichnen();
  }

  /* ---------- Eine Aufgabe ---------- */
  const WAS = { einstellen: 'hat die Aufgabe eingestellt', anfangen: 'hat angefangen', erledigen: 'hat sie erledigt', antworten: 'hat geantwortet', oeffnen: 'hat sie wieder geöffnet',
    zurueckziehen: 'hat sie zurückgezogen', vermerk: 'hat vermerkt', aendern: 'hat geändert' };
  function eintragHTML(v, fotos) {
    const was = v.was === 'warten' ? (v.grund === 'rueckfrage' ? 'fragt' : 'wartet: ' + S.d.gruende[v.grund]) : WAS[v.was];
    return `<li><span class="hm-kuerzel" aria-hidden="true">${esc(v.von.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase())}</span>
      <div><b>${esc(v.von)}</b> ${esc(was)}<small>${wann(v.t)}</small>${v.text ? `<div class="hm-notiz">${esc(v.text)}</div>` : ''}
      ${v.fotos.length && v.was !== 'einstellen' ? `<div class="hm-streifen">${v.fotos.map((f) => fotoKnopf(f, fotos.indexOf(f))).join('')}</div>` : ''}</div></li>`;
  }
  const fotoKnopf = (f, i) => `<button type="button" data-foto="${i}" aria-current="${i === S.bild}" aria-label="Foto ${i + 1} zeigen"><img src="${fotoUrl(S.a, f, true)}" alt="" loading="lazy"></button>`;
  const KNOPF = { anfangen: 'Anfangen', warten: 'Wartet …', erledigen: 'Erledigt', antworten: 'Antworten', oeffnen: 'Noch nicht in Ordnung', vermerk: 'Vermerk oder Foto', zurueckziehen: 'Zurückziehen' };

  function aufgabeZeichnen() {
    const a = S.a, fotos = a.verlauf.flatMap((v) => v.fotos), kann = (s) => a.moeglich.includes(s);
    // Der Hauptknopf ist der nächste übliche Schritt; alles andere steht daneben
    const haupt = [a.eigen && 'antworten', a.stand === 'arbeit' && 'erledigen', 'anfangen'].find((s) => s && kann(s));
    const knopf = (s, art = '') => `<button class="btn ${art}" type="button" data-schritt="${s}">${s === 'anfangen' && a.stand === 'wartet' ? 'Weitermachen' : KNOPF[s]}</button>`;
    const marken = eileMarke(a) + standMarke(a);
    $('#au-inhalt').innerHTML = `
      <div class="dlg-head"><div class="hm-titel hm-breit-nur"><h2 id="au-titel">${esc(a.titel)}</h2>${marken}</div><h2 class="hm-schmal-nur" aria-hidden="true">${esc(a.ort)}</h2>
        <button class="btn icon ghost" type="button" data-zu aria-label="Schließen">×</button></div>
      <div class="dlg-body hm-zwei">
        ${fotos.length ? `<div class="hm-galerie"><a href="${fotoUrl(a, fotos[S.bild])}" target="_blank" rel="noopener" aria-label="Foto groß ansehen"><img src="${fotoUrl(a, fotos[S.bild])}" alt="Foto ${S.bild + 1} zur Aufgabe">${fotos.length > 1 ? `<span>Foto ${S.bild + 1} von ${fotos.length}</span>` : ''}</a>
          ${fotos.length > 1 ? `<div class="hm-streifen">${fotos.map(fotoKnopf).join('')}</div>` : ''}</div>` : ''}
        <div class="hm-angaben"><div class="hm-titel hm-schmal-nur">${marken}<h3>${esc(a.titel)}</h3></div>
          ${a.text ? `<p class="hm-text">${esc(a.text)}</p>` : ''}
          <p class="hm-wo">${esc(a.ort)}, Nr. ${a.nr}, eingestellt von ${esc(a.von)}${bis(a)}</p>
          <ol class="hm-verlauf">${a.verlauf.map((v) => eintragHTML(v, fotos)).join('')}</ol>
          ${kann('vermerk') ? `<form class="hm-schnell" id="au-schnell"><label class="hm-feld"><span>Vermerk</span><input type="text" id="au-vermerk" maxlength="2000" autocomplete="off"></label>
            <button class="btn icon" type="button" data-schritt="vermerk" aria-label="Vermerk mit Foto" title="Vermerk mit Foto">${icon('kamera')}</button><button class="btn" type="submit">Eintragen</button></form>` : ''}</div>
      </div>
      <div class="dlg-foot"><p class="hm-meldung" id="au-fehler" role="alert"></p>
        <div class="hm-links">${a.aenderbar ? '<button class="hm-link" type="button" id="au-aendern">Ändern</button>' : ''}${kann('zurueckziehen') ? '<button class="hm-link" type="button" data-schritt="zurueckziehen">Zurückziehen</button>' : ''}</div>
        ${kann('vermerk') ? knopf('vermerk', 'hm-schmal-nur') : ''}${['warten', 'antworten', 'oeffnen', 'erledigen'].filter((s) => s !== haupt && kann(s)).map((s) => knopf(s)).join('')}
        ${haupt ? knopf(haupt, 'primary') : ''}</div>`;
  }
  async function aufgabeHolen(id) { S.a = (await api('hausmeister_aufgabe', null, '&id=' + encodeURIComponent(id))).aufgabe; S.bild = 0; }
  async function aufgabeOeffnen(id) {
    try { await aufgabeHolen(id); } catch (e) { toast(e.message); history.replaceState(null, '', '#' + S.reiter); return; }
    aufgabeZeichnen();
    if (!$('#dlg-aufgabe').open) $('#dlg-aufgabe').showModal();
  }
  /* Schritt gehen; danach steht der neue Stand im Fenster und in der Liste */
  async function gehen(id, schritt, mehr = {}) {
    S.a = (await api('hausmeister_schritt', { id, schritt, ...mehr })).aufgabe;
    if ($('#dlg-aufgabe').open) aufgabeZeichnen();
    await laden();
  }

  /* ---------- Formulare ---------- */
  /* Absenden mit gesperrtem Knopf und Meldung im Fenster; $arbeit wirft bei Fehlern */
  async function absenden(form, arbeit) {
    const knopf = $('[type=submit]', form), meldung = $('.dlg-foot .hm-meldung', form), text = knopf.textContent;
    if (knopf.disabled) return;
    knopf.disabled = true; knopf.textContent = 'Wird gespeichert …'; meldung.textContent = '';
    try { await arbeit(); } catch (e) { meldung.textContent = e.message; } finally { knopf.disabled = false; knopf.textContent = text; }
  }
  async function fotoSenden(blob) {
    const daten = await new Promise((ok, nein) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1]); r.onerror = () => nein(new Error('Das Foto ließ sich nicht lesen.')); r.readAsDataURL(blob); });
    return (await api('hausmeister_foto_hochladen', { groesse: blob.size, daten })).foto;
  }
  const wahl = (name, werte, an) => Object.entries(werte).map(([id, text]) => `<label class="${id === 'sofort' ? 'rot' : ''}"><input class="sr-only" type="radio" name="${name}" value="${id}"${id === an ? ' checked' : ''}>${esc(text)}</label>`).join('');
  const gewaehlt = (name) => ($(`[name=${name}]:checked`) || {}).value || '';

  /* Schritte mit Fenster: Titel, Knopf, Textfeld (pflicht = ohne „freiwillig“), foto = Beschriftung der Fotos */
  const SCHRITTE = {
    vermerk: { titel: 'Vermerk oder Foto', knopf: 'Eintragen', text: 'Vermerk', foto: 'Fotos' },
    warten: { titel: 'Aufgabe wartet', knopf: 'Speichern', text: 'Vermerk' },
    erledigen: { titel: 'Erledigt melden', knopf: 'Erledigt melden', text: 'Vermerk', foto: 'Foto vom Ergebnis' },
    antworten: { titel: 'Rückfrage beantworten', knopf: 'Antwort senden', text: 'Ihre Antwort', pflicht: true, foto: 'Fotos' },
    oeffnen: { titel: 'Noch nicht in Ordnung', knopf: 'Wieder öffnen', text: 'Was fehlt noch?', pflicht: true, foto: 'Fotos' },
    zurueckziehen: { titel: 'Aufgabe zurückziehen', knopf: 'Zurückziehen', text: 'Vermerk' },
  };
  let fSchritt, fMelden;              // Fotobausteine der beiden Formulare (nach dem Start)
  const F = { schritt: '', melden: null, schluessel: '' };   // wofür die Formulare gerade ausgefüllt sind

  function schrittFeld() {
    const s = SCHRITTE[F.schritt.split('/')[1]], frage = gewaehlt('grund') === 'rueckfrage' && !$('#sch-grund').hidden;
    $('#sch-textname').innerHTML = frage ? `Ihre Frage an ${esc(S.a.von)}` : esc(s.text) + (s.pflicht ? '' : ' <i>freiwillig</i>');
    $('#sch-bescheid').textContent = (frage || F.schritt.endsWith('/erledigen')) && !S.a.eigen ? `${S.a.von} ${S.a.bescheid ? 'bekommt eine E-Mail.' : 'sieht es unter „Meine Meldungen“.'}` : '';
  }
  function schrittOeffnen(schritt, text = '') {
    const s = SCHRITTE[schritt], key = `${S.a.id}/${schritt}`;
    if (F.schritt !== key) { F.schritt = key; fSchritt.leeren(); $('#sch-text').value = ''; $('#sch-gruende').innerHTML = wahl('grund', S.d.gruende, ''); }
    if (text) $('#sch-text').value = text;
    $('#sch-titel').textContent = s.titel; $('#sch-aufgabe').textContent = S.a.titel; $('#sch-ok').textContent = s.knopf; $('#sch-fehler').textContent = '';
    $('#sch-grund').hidden = schritt !== 'warten';
    $('#sch-fotofeld').hidden = !s.foto; $('#sch-fotoname').textContent = s.foto || '';
    schrittFeld();
    $('#dlg-schritt').showModal();
  }
  async function schrittSenden() {
    const [id, schritt] = F.schritt.split('/');
    await gehen(id, schritt, { text: $('#sch-text').value, grund: gewaehlt('grund'), fotos: SCHRITTE[schritt].foto ? await fSchritt.fertig() : [] });
    F.schritt = '';
    $('#dlg-schritt').close();
    if (['erledigen', 'zurueckziehen'].includes(schritt) && $('#dlg-aufgabe').open) $('#dlg-aufgabe').close();
    toast({ erledigen: 'Erledigt gemeldet.', vermerk: 'Eingetragen.', antworten: 'Antwort gesendet.', oeffnen: 'Die Aufgabe ist wieder offen.', zurueckziehen: 'Zurückgezogen.', warten: 'Gespeichert.' }[schritt]);
  }

  const ANDERER = '*';   // Auswahl „Anderer Ort …“
  function meldenOrt() {
    const frei = !S.d.orte.length || $('#me-ort').value === ANDERER;
    $('#me-ort-feld').hidden = !S.d.orte.length;
    $('#me-ort-frei-feld').hidden = !frei;
    $('#me-ort-frei-name').textContent = S.d.orte.length ? 'Welcher Ort?' : 'Wo?';
    const ort = frei ? $('#me-ort-frei').value.trim() : $('#me-ort').value;
    const schon = F.melden === '' && ort ? S.d.amOrt.filter((a) => a.ort.toLowerCase() === ort.toLowerCase()) : [];
    $('#me-schon').hidden = !schon.length;
    $('#me-schon').textContent = schon.length ? `Hier schon gemeldet: ${schon.slice(0, 4).map((a) => `„${a.titel}“ (${S.d.stand[a.stand]})`).join(', ')}` : '';
    return ort;
  }
  /* Formular für eine neue Aufgabe (a = null) oder zum Ändern der Angaben einer bestehenden */
  function meldenOeffnen(a = null) {
    const fuer = a ? a.id + '/' + a.r : '';
    if (F.melden !== fuer) {
      F.melden = fuer; fMelden.leeren();
      F.schluessel = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('');
      const v = a || { titel: '', text: '', termin: '', eile: 'woche', ort: '' }, bekannt = S.d.orte.includes(v.ort);
      $('#me-was').value = v.titel; $('#me-text').value = v.text; $('#me-termin').value = v.termin;
      $('#me-mehr').open = !!(v.text || v.termin);
      $('#me-eile').innerHTML = wahl('eile', S.d.eile, v.eile);
      $('#me-ort').innerHTML = `<option value="">Bitte wählen</option>${S.d.orte.map((o) => `<option>${esc(o)}</option>`).join('')}<option value="${ANDERER}">Anderer Ort …</option>`;
      $('#me-ort').value = bekannt || !v.ort ? v.ort : ANDERER; $('#me-ort-frei').value = bekannt ? '' : v.ort;
    }
    $('#me-titel').textContent = a ? 'Aufgabe ändern' : 'Aufgabe einstellen'; $('#me-ok').textContent = a ? 'Speichern' : 'Aufgabe einstellen';
    $('#me-fotos').hidden = !!a; $('#me-fehler').textContent = '';
    meldenOrt();
    $('#dlg-melden').showModal();
  }
  async function meldenSenden() {
    const b = { titel: $('#me-was').value, ort: meldenOrt(), eile: gewaehlt('eile'), termin: $('#me-termin').value, text: $('#me-text').value };
    if (F.melden) {
      S.a = (await api('hausmeister_aendern', { id: S.a.id, r: S.a.r, ...b })).aufgabe;
      aufgabeZeichnen();
    } else {
      const { aufgabe } = await api('hausmeister_einstellen', { schluessel: F.schluessel, fotos: await fMelden.fertig(), ...b });
      toast(`Aufgabe ${aufgabe.nr} ist eingestellt.`);
    }
    F.melden = null;
    $('#dlg-melden').close();
    await laden();
  }

  /* ---------- Ereignisse ---------- */
  function route() {
    const [was, mehr] = location.hash.slice(1).split('/');
    if (was === 'aufgabe' && mehr) { aufgabeOeffnen(mehr); return; }
    if ($('#dlg-aufgabe').open) $('#dlg-aufgabe').close();
    const r = REITER[was] && REITER[was]() ? was : standardReiter();
    if (r !== S.reiter) {
      S.reiter = r; $('#hm-suche').value = ''; S.erledigt = null;
      if (r === 'erledigt') erledigteLaden().catch((e) => toast(e.message));
    }
    history.replaceState(null, '', '#' + r);
    zeichnen();
    if (mehr === 'neu') meldenOeffnen();
  }
  async function klick(e) {
    const t = e.target;
    const zu = t.closest('[data-zu]');
    if (zu) { zu.closest('dialog').close(); return; }
    const reiter = t.closest('[data-reiter]');
    if (reiter) { location.hash = reiter.dataset.reiter; return; }
    if (t.closest('.hm-zeile, .hm-karte > a')) { S.vonListe = true; return; }   // der Verweis selbst öffnet die Aufgabe (route)
    if (t.closest('#hm-neu')) { meldenOeffnen(); return; }
    if (t.closest('#hm-mehr')) { await erledigteLaden(true); return; }
    if (t.closest('#hm-orte')) { $('#or-liste').value = S.d.orte.join('\n'); $('#or-fehler').textContent = ''; $('#dlg-orte').showModal(); return; }
    if (t.closest('#au-aendern')) { meldenOeffnen(S.a); return; }
    const foto = t.closest('[data-foto]');
    if (foto) { S.bild = +foto.dataset.foto; aufgabeZeichnen(); $('.hm-galerie').scrollIntoView({ block: 'nearest' }); return; }
    const s = t.closest('[data-schritt]');
    if (!s) return;
    if (s.dataset.id) await aufgabeHolen(s.dataset.id);   // Knopf an einer Karte
    const schritt = s.dataset.schritt;
    if (schritt !== 'anfangen') { schrittOeffnen(schritt, s.closest('#au-schnell') ? $('#au-vermerk').value : ''); return; }
    s.disabled = true;
    try { await gehen(S.a.id, schritt); } catch (x) { s.disabled = false; $('#au-fehler').textContent = x.message; }
  }
  document.addEventListener('click', (e) => { klick(e).catch((x) => toast(x.message)); });
  document.addEventListener('submit', (e) => {
    e.preventDefault();
    if (e.target.id === 'au-schnell') { gehen(S.a.id, 'vermerk', { text: $('#au-vermerk').value }).catch((x) => { $('#au-fehler').textContent = x.message; }); return; }
    absenden(e.target, { schritt: schrittSenden, melden: meldenSenden, orte: async () => {
      const r = await api('hausmeister_orte_save', { rev: S.d.orteRev, orte: $('#or-liste').value.split('\n').filter((o) => o.trim()) });
      Object.assign(S.d, { orte: r.orte, orteRev: r.orteRev }); F.melden = null;
      $('#dlg-orte').close(); toast('Orte gespeichert.');
    } }[e.target.id]);
  });
  /* Die Meldung unter einem Formular gilt nur, bis jemand etwas ändert */
  document.addEventListener('input', (e) => { const m = e.target.closest('form')?.querySelector('.dlg-foot .hm-meldung'); if (m) m.textContent = ''; });
  $('#sch-gruende').addEventListener('change', schrittFeld);
  $('#me-ort').addEventListener('change', meldenOrt);
  $('#me-ort-frei').addEventListener('input', meldenOrt);
  $('#hm-ort').addEventListener('change', zeichnen);
  $('#hm-suche').addEventListener('input', () => {
    if (S.reiter !== 'erledigt') { zeichnen(); return; }
    clearTimeout(S.uhr); S.uhr = setTimeout(() => erledigteLaden().catch((e) => toast(e.message)), 250);
  });
  $('#dlg-aufgabe').addEventListener('close', () => {
    if (!location.hash.startsWith('#aufgabe/')) return;   // schon über „Zurück“ geschlossen
    if (S.vonListe) history.back(); else { history.replaceState(null, '', '#' + S.reiter); zeichnen(); }
    S.vonListe = false;
  });
  window.addEventListener('hashchange', route);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && S.d && !$('dialog[open]')) laden().catch(() => {}); });   // zurück im Fenster: Stand auffrischen

  /* ---------- Start ---------- */
  (async () => {
    const st = await fetch(API + '?action=status', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json()).catch(() => null);
    if (!st || !st.ok) { fehler((st && st.error) || 'Das Modul Hausmeister ist gerade nicht erreichbar.'); return; }
    if (!st.loggedIn) { zeigeAnmeldung(); return; }
    S.csrf = st.csrf || '';
    if (window.STAFL_THEME) window.STAFL_THEME.konto(st.user, S.csrf, API);
    try { await laden(); } catch (e) { if ($('#hm-login').hidden) fehler(e.message); return; }
    fMelden = window.STAFL_HM_FOTOS($('#me-fotos'), { max: S.d.maxFotos, senden: fotoSenden });
    fSchritt = window.STAFL_HM_FOTOS($('#sch-fotos'), { max: S.d.maxFotos, senden: fotoSenden });
    $('#hm-app').hidden = false;
    route();
  })();
})();
