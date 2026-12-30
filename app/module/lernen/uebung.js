/* STAFL-Plattform · Modul Lernen – Übungsschicht: läuft im Fenster einer Übung vor den Skripten der echten Modulseite
   (fenster.js). Drei Aufgaben:
   1. Abschotten: Jede Anfrage bekommt die aufgezeichnete Antwort (window.AUFNAHME.antworten). An den Server geht nichts, auch
      nichts aus dem Speicher des Browsers dieser Adresse. Was nicht aufgezeichnet ist, lehnt die Schicht ab.
   2. Zeit: Die Uhr steht auf dem Tag der Aufzeichnung. So stimmen Fristen, „heute“ und die Auswahl von Tagen auf Dauer.
   3. Führen: Die Schicht meldet der Lernseite (lernen.js), wo das Ziel des Schritts liegt und wann er erledigt ist. Auf Wunsch
      führt sie ihn vor. Außerhalb des Ziels bewirkt ein Klick während der Führung nichts.
   Eine Antwort: {a: Aktion, q: Adresszeile, s: Status, r: Inhalt, typ?: Dateiart (Inhalt dann base64), w?: 1 = speichert,
   b?: gesendete Daten, z: so viele Speichervorgänge lagen davor}. */
'use strict';
(() => {
  const A = window.AUFNAHME, melden = (art, d = {}) => parent.postMessage({ uebung: A.id, art, ...d }, location.origin);

  /* ---------- Speicher des Browsers: leer bis auf das eigene Design; der einmalige Hinweis des Dashboards in Firefox
     (Startseite) gilt als erledigt, sonst läge er über der Übung ---------- */
  const DESIGN = ['wochenangebot.theme', 'stafl.design', 'stafl.darstellung'], eigen = {};
  for (const k of DESIGN) { try { eigen[k] = localStorage.getItem(k); } catch { eigen[k] = null; } }
  function speicher(start) {
    const m = new Map(start);
    return { getItem: (k) => m.get(String(k)) ?? null, setItem: (k, v) => { m.set(String(k), String(v)); }, removeItem: (k) => { m.delete(String(k)); },
      clear: () => m.clear(), key: (i) => [...m.keys()][i] ?? null, get length() { return m.size; } };
  }
  Object.defineProperty(window, 'localStorage', { value: speicher([['stafl.startseite', '{"erledigt":true}'], ...Object.entries(eigen).filter(([, v]) => v !== null)]) });
  Object.defineProperty(window, 'sessionStorage', { value: speicher([]) });
  const wert = (k) => { try { return JSON.parse(eigen[k] || '""') || ''; } catch { return ''; } };

  /* ---------- Zeit ---------- */
  const Uhr = Date, jetzt = Uhr.now(), beginn = Uhr.parse(A.zeit), nun = () => beginn + Uhr.now() - jetzt;
  window.Date = class extends Uhr { constructor(...a) { if (a.length) super(...a); else super(nun()); } static now() { return nun(); } };

  /* ---------- Anfragen ---------- */
  let gespeichert = 0;                 // so viele Speichervorgänge der Aufzeichnung sind durch
  const ersatz = [];                   // [aufgezeichneter, selbst getippter Text]: gilt für alle späteren Antworten
  const innen = (s) => JSON.stringify(s).slice(1, -1);
  function antwort(e) {
    if (e.typ) return new Response(Uint8Array.from(atob(e.r), (c) => c.charCodeAt(0)), { status: e.s, headers: { 'Content-Type': e.typ } });
    let r = e.r;
    if (e.a === 'status' && r.user) r = { ...r, user: { ...r.user, theme: wert(DESIGN[0]), design: wert(DESIGN[1]), darstellung: wert(DESIGN[2]) } };
    let t = JSON.stringify(r);
    for (const [alt, neu] of ersatz) t = t.split(innen(alt)).join(innen(neu));
    return new Response(t, { status: e.s, headers: { 'Content-Type': 'application/json' } });
  }
  function abgleich(alt, neu) {
    if (typeof alt === 'string' && typeof neu === 'string') { if (alt !== neu && alt.length > 2 && alt.length < 2000 && neu) ersatz.push([alt, neu]); return; }
    if (alt && neu && typeof alt === 'object' && typeof neu === 'object') for (const k of Object.keys(alt)) if (k in neu) abgleich(alt[k], neu[k]);
  }
  /* Lesen: die letzte Antwort zu genau dieser Adresse, die zum Stand passt – sonst irgendeine Antwort dieser Aktion */
  function gelesen(aktion, q) {
    const alle = A.antworten.filter((e) => !e.w && e.a === aktion), genau = alle.filter((e) => e.q === q), l = genau.length ? genau : alle;
    return l.filter((e) => e.z <= gespeichert).pop() || l[0];
  }
  function gesendet(aktion, body) {
    const alle = A.antworten.filter((e) => e.w && e.a === aktion);
    if (alle.length && /_pruefen$|_vorschau$/.test(aktion)) return alle.find((e) => JSON.stringify(e.b) === body) || alle[alle.length - 1];   // fragt nur nach
    const e = alle.find((x) => x.z >= gespeichert);
    if (!e) return aktion === 'theme_save' ? { a: aktion, s: 200, r: { ok: true } } : null;
    try { abgleich(e.b, JSON.parse(body)); } catch { /* keine Texte */ }
    gespeichert = e.z + 1;
    return e;
  }
  const echt = window.fetch.bind(window), FEST = /\.(js|css|json|svg|png|jpg|webp|woff2)$/;   // feste Dateien des Moduls lädt es wirklich
  window.fetch = async (ziel, o = {}) => {
    const u = new URL(typeof ziel === 'string' ? ziel : ziel.url || ziel, location.href), aktion = u.searchParams.get('action');
    if (!aktion && u.origin === location.origin && (o.method || 'GET') === 'GET') return FEST.test(u.pathname) ? echt(ziel, o) : new Response('', { status: 404 });
    if (/_ping$/.test(aktion)) return new Response('', { status: 503 });   // „bin noch da“ – kommt nach der Uhr und gehört zu keinem Schritt
    await new Promise((r) => { setTimeout(r, 60); });
    const e = (o.method || 'GET') === 'GET' ? gelesen(aktion, u.search) : gesendet(aktion, o.body);
    if (e) return antwort(e);
    melden('fremd');
    console.warn('Übung: nicht aufgezeichnet', aktion);   // die Prüfung (tests/lernen/spielen.py) wertet das als Fehler
    return new Response(JSON.stringify({ ok: false, error: 'Das gehört nicht zu dieser Übung.' }), { status: 409, headers: { 'Content-Type': 'application/json' } });
  };
  window.XMLHttpRequest = class { constructor() { throw new Error('In der Übung nicht verfügbar'); } };
  navigator.sendBeacon = () => true;
  window.open = () => { melden('fremd'); return null; };

  /* Bilder der Schnittstelle: schon vor dem Einsetzen ersetzen – sonst fragt der Browser den Server */
  const LEER = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';
  function bild(adresse) { const u = new URL(adresse, location.href), e = gelesen(u.searchParams.get('action'), u.search); return e && e.typ ? `data:${e.typ};base64,${e.r}` : LEER; }
  const ohneAbruf = (h) => (typeof h === 'string' && h.includes('action=') ? h.replace(/(<img[^>]*\ssrc=")([^"]*action=[^"]*)"/g, (_, v, s) => `${v}${bild(s.replace(/&amp;/g, '&'))}"`) : h);
  const html = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML'), einfuegen = Element.prototype.insertAdjacentHTML;
  Object.defineProperty(Element.prototype, 'innerHTML', { ...html, set(h) { html.set.call(this, ohneAbruf(h)); } });
  Element.prototype.insertAdjacentHTML = function einsetzen(ort, h) { einfuegen.call(this, ort, ohneAbruf(h)); };
  const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
  Object.defineProperty(HTMLImageElement.prototype, 'src', { ...src, set(s) { src.set.call(this, String(s).includes('action=') ? bild(s) : s); } });

  /* ---------- Führung ---------- */
  const warten = (ms) => new Promise((r) => { setTimeout(r, ms); });
  let s = null, fertig = false, zeigtVor = null,   // zeigtVor: Schritt, der gerade vorgeführt wird
    letzte = '', beginnt = 0;
  const TIPPEN = ['text', 'datum'];
  const sichtbar = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
  const ziel = () => (s && s.ziel ? [...document.querySelectorAll(s.ziel)].find(sichtbar) : null);
  const feld = () => { const e = ziel(); return e && (e.matches('input,select,textarea') ? e : e.querySelector('input,select,textarea')); };
  const inhalt = (f) => (f.matches('select') ? (f.selectedOptions[0] || {}).text || '' : f.value).trim();
  const stimmt = () => { const f = feld(); if (!f) return false; if (s.genau) return inhalt(f) === s.wert; return s.art === 'wahl' ? f.value !== '' : inhalt(f).length > 2; };
  function erledigt(n) { if (s !== n || fertig) return; fertig = true; melden('erledigt', { nr: n.nr }); }
  async function abschliessen(n) {
    const f = feld();
    if (f) { f.dispatchEvent(new Event('change', { bubbles: true })); f.blur(); }
    await warten(250); erledigt(n);
  }
  function hinholen(e) {
    const r = e.getBoundingClientRect();
    if (r.top >= 60 && r.bottom <= innerHeight - s.platz && r.left >= 0 && (r.right <= innerWidth || r.width > innerWidth)) return;   // schmal: Reiter liegen oft rechts außerhalb
    e.scrollIntoView({ block: r.height > innerHeight * 0.6 ? 'start' : 'center', inline: r.width > innerWidth ? 'start' : 'center', behavior: 'instant' });
    const n = e.getBoundingClientRect();
    if (Math.abs(n.top - r.top) < 2 && Math.abs(n.left - r.left) < 2) beginnt = 1;   // mehr geht nicht
  }
  function takt() {
    if (s && s.art !== 'frei') {
      const e = ziel(), gut = TIPPEN.includes(s.art) && stimmt();
      if (e) { if (!beginnt) beginnt = Uhr.now(); if (Uhr.now() - beginnt < 1600) hinholen(e); }   // erst da, dann verschiebt nachgeladener Inhalt es noch
      if (gut && s.genau && !fertig && zeigtVor !== s && !s.wartet) { s.wartet = true; const n = s; setTimeout(() => abschliessen(n), 400); }
      const r = e && e.getBoundingClientRect(), lage = r ? [r.left, r.top, r.width, r.height].map(Math.round) : null, k = JSON.stringify([s.nr, lage, gut]);
      if (k !== letzte) { letzte = k; melden('lage', { nr: s.nr, lage, gut }); }
    }
    requestAnimationFrame(takt);
  }
  const imZiel = (t) => t instanceof Element && !!s.ziel && !!t.closest(s.ziel);
  const halt = (ev) => { if (ev.cancelable) ev.preventDefault(); ev.stopImmediatePropagation(); };
  for (const art of ['pointerdown', 'mousedown', 'touchend', 'click']) addEventListener(art, (ev) => {
    if (s && s.art === 'frei') {
      const a = ev.target instanceof Element && ev.target.closest('a[href]');
      if (art === 'click' && a && !a.getAttribute('href').startsWith('#')) { halt(ev); melden('fremd'); }
      return;
    }
    if (!s || s.art === 'info' || fertig || !imZiel(ev.target)) { halt(ev); if (art === 'click') melden('daneben'); return; }
    if (art === 'click' && s.art === 'klick') { const n = s; setTimeout(() => erledigt(n), 60); }
  }, true);
  addEventListener('keydown', (ev) => {
    if (!s || s.art === 'frei') return;
    if (ev.key === 'Enter' && TIPPEN.includes(s.art) && !ev.target.matches('textarea')) { halt(ev); if (stimmt()) abschliessen(s); return; }
    if (ev.key === 'Escape' || ((ev.ctrlKey || ev.metaKey) && ev.key === 'k') || (ev.key === 'Enter' && !imZiel(ev.target))) halt(ev);
  }, true);
  addEventListener('submit', (ev) => { if (s && !['klick', 'frei'].includes(s.art)) halt(ev); }, true);
  addEventListener('change', () => {
    if (!s || !['wahl', 'datei'].includes(s.art)) return;
    const n = s; setTimeout(() => { if (n.art === 'datei' || stimmt()) erledigt(n); else melden('anders'); }, 60);
  }, true);

  const setzen = (f, v) => { Object.getOwnPropertyDescriptor(Object.getPrototypeOf(f), 'value').set.call(f, v); f.dispatchEvent(new Event('input', { bubbles: true })); };
  async function vorfuehren() {
    const e = ziel(), n = s;
    if (!e || fertig || zeigtVor === n) return;
    zeigtVor = n;
    try {
      if (n.art === 'klick') { e.focus({ preventScroll: true }); e.click(); return; }   // manche Liste öffnet sich beim Hineinklicken
      if (n.art === 'datei') {
        const f = [...e.querySelectorAll('input[type=file]')].pop(), d = new DataTransfer(), b = Uint8Array.from(atob(A.datei.inhalt), (c) => c.charCodeAt(0));
        d.items.add(new File([b], A.datei.name, { type: A.datei.name.endsWith('.jpg') ? 'image/jpeg' : 'text/csv' }));
        f.files = d.files; f.dispatchEvent(new Event('change', { bubbles: true })); return;
      }
      const f = feld();
      if (n.art === 'text') {
        f.focus({ preventScroll: true });
        for (let i = 1; i <= n.wert.length; i += 1) { setzen(f, n.wert.slice(0, i)); await warten(Math.min(35, 900 / n.wert.length)); }
      } else setzen(f, f.matches('select') ? ([...f.options].find((o) => o.text.trim() === n.wert) || f).value : n.wert);
      await abschliessen(n);
    } finally { if (zeigtVor === n) zeigtVor = null; }
  }
  addEventListener('message', (ev) => {
    const d = ev.data || {};
    if (ev.origin !== location.origin || ev.source !== parent || d.an !== A.id) return;
    if (d.art === 'schritt') { s = d.schritt; fertig = false; letzte = ''; beginnt = 0; }
    if (d.art === 'vorfuehren' && s) vorfuehren();
    if (d.art === 'weiter' && s) abschliessen(s);
  });
  addEventListener('load', () => { document.documentElement.style.background = 'var(--r-grund)'; melden('bereit'); takt(); });
})();
