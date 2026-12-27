/* ==========================================================================
   Wochenangebot – Eingabebereich
   Bearbeitet einen Entwurf auf dem Server (automatisch gespeichert).
   Erst „Veröffentlichen“ macht die Änderungen auf der öffentlichen Seite sichtbar.
   ========================================================================== */
(function () {
  'use strict';

  const C = window.OfferCore;
  const API = '../api/';

  /* ---------- Hilfen ---------- */
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ESC[c]);
  const icon = (n, cls = '') => `<svg class="i ${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  /* Zahlen und Einheiten wie auf allen Seiten (app/assets/format.js); Preise mindestens 2 Nachkommastellen, mehr nur, wenn
     der Preis sie wirklich hat (Eingabe erlaubt bis 4) – nie still runden */
  const F = window.STAFL_FORMAT;
  const fmtNum = new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const fmtInt = new Intl.NumberFormat('de-DE');
  const plural = (n, one, many) => `${fmtInt.format(n)} ${n === 1 ? one : many}`;
  const clone = (o) => JSON.parse(JSON.stringify(o));
  /* CSV-Zelle: Trennzeichen maskieren und Formel-Injection verhindern (=, +, -, @ am Anfang) */
  const csvCell = (v) => {
    const t = F.csvText(v);
    return /[;"\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
  };
  const uid = (p) => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const dmy = (iso) => { const [y, m, d] = iso.split('-'); return `${d}.${m}.${y}`; };
  const dm = (iso) => { const [, m, d] = iso.split('-'); return `${d}.${m}.`; };
  const dateTime = (iso) => (iso ? new Date(iso).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '');
  const timeOnly = (iso) => (iso ? new Date(iso).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) : '');
  const FOLD = { 'ä': 'a', 'ö': 'o', 'ü': 'u', 'ß': 's', 'é': 'e', 'è': 'e', 'ê': 'e', 'á': 'a', 'à': 'a', 'ó': 'o', 'ô': 'o', 'í': 'i', 'ú': 'u', 'ç': 'c', 'ñ': 'n', 'œ': 'o' };
  const fold = (s) => String(s ?? '').toLowerCase().replace(/[^\u0000-\u007f]/g, (c) => FOLD[c] ?? c);   // Vergleich von Namen und Spaltenköpfen
  const ausschreiben = (s) => String(s ?? '').toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss');   // Umlaute für Kennungen (Benutzername, Angebotskennung)
  const glatt = (x) => Math.round(Number(x.toPrecision(15)));   // runden nach Glätten der Binärdarstellung: 104,4999… → 105 wie PHP round()
  const SU = window.STAFL_SUCHE;   // alle Suchfelder: eine Regel (assets/suche.js) – Umlaute auch ausgeschrieben, mehrere Wörter, Nummern
  const store = {
    get(k, d) { try { const v = localStorage.getItem('wochenangebot.' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem('wochenangebot.' + k, JSON.stringify(v)); } catch { /* ignore */ } },
  };

  function priceToInput(p) {
    if (!p) return '';
    if (p.status === 'value') return fmtNum.format(p.value);
    if (p.status === 'request') return 'a. Anfr.';
    return '';
  }
  const priceShort = (p) => (p.status === 'value' ? fmtNum.format(p.value) + ' €/kg' : p.status === 'request' ? 'auf Anfrage' : 'ohne Preis');
  function inputToPrice(v, label) {
    const p = C.parsePrice(v);
    if (p.invalid) return null;
    const out = { status: p.status };
    if (p.status === 'value') out.value = p.value;
    if (p.status !== 'value' && p.raw) out.raw = p.raw;
    if (label) out.label = label;
    return out;
  }

  /* ---------- Zustand ---------- */
  let csrf = null;
  let company = '';
  let model = null;          // Entwurf (wird bearbeitet)
  let published = null;      // veröffentlichter Stand
  let pubStand = null;       // dessen Zeitpunkt (publishedAt) – ändert er sich, hat jemand im Modul Versand veröffentlicht
  let revision = 0;
  let base = null;           // zuletzt mit dem Server abgeglichener Stand (Grundlage für den Abgleich)
  let editors = [];          // andere Mitarbeiter, die gerade im Eingabebereich sind
  let savedAt = null;
  let diff = null;
  let undoStack = [];
  const invalid = new Map(); // Artikel-ID → ungültiger Preistext
  const autoAttr = new Set();// neue Artikel: Attribute folgen der Bezeichnung
  let filterQ = '', onlyChanges = false;
  const auxStand = { stock: undefined, prev: undefined };   // Bestand/Vorwoche beim letzten Zeichnen (loadAux)
  /* Mehrere Angebote: Standard („Wochenangebot“) + Kundenangebote mit eigenen Preisen je Artikel (it.variants[id]) */
  const OSTD = 'std';
  let offers = [], offersRev = 0, stdPublic = true;
  let curOffer = store.get('angebot', OSTD);
  const offerDef = (id) => offers.find((o) => o.id === id) || null;
  const offerName = (id) => (id === OSTD ? 'Wochenangebot' : (offerDef(id) || {}).name || id);
  const ohneWochenangebot = (n) => n.replace(/^Wochenangebot[\s–-]*/i, '') || n;
  const offerShort = (id) => (id === OSTD ? 'Wochenangebot' : ohneWochenangebot(offerName(id)));
  const knownOffer = (id) => id === OSTD || !!offerDef(id);
  /* Unterangebot (Server: module/angebot/unterangebot.php): Artikel des Basisangebots, jeder Preis plus Aufschlag – keine eigenen
     Einträge, deshalb im Editor nicht wählbar (Klick öffnet die Vorschau, die der Server rechnet). Eingestellt unter Stammdaten →
     Angebote (o.unterangebot = {basis, aufschlag}), für die Kunden gültig ab dem Veröffentlichen */
  const basisVon = (id) => ((offerDef(id) || {}).unterangebot || {}).basis || null;
  const waehlbar = (id) => knownOffer(id) && !basisVon(id);
  const fmtAufschlag = (a) => '+' + fmtNum.format(+a || 0) + ' €/kg';
  /* Sonderangebote (Reiter „Sonderangebote“, app/module/angebot/sonderangebote.js; Server module/angebot/sonderangebote.php):
     Angebote mit eigener Artikelliste für Kundengruppen mit Gültigkeit – im Editor wie Kundenangebote, aber nicht unter
     Stammdaten → Angebote und nie direkt beim Kunden. Stand heute wie sonder_status auf dem Server (Anzeige; maßgeblich ist der Server). */
  const istSonder = (id) => (offerDef(id) || {}).art === 'sonder';
  const kundenAngebote = () => offers.filter((o) => o.art !== 'sonder');
  function sonderZeitraum(o) {
    const g = (o && o.gueltig) || {};
    if (g.modus === 'kw' && g.kw && g.jahr) { const r = C.isoWeekRange(g.kw, g.jahr); return { von: r.start, bis: r.end }; }
    return g.modus === 'zeitraum' && g.von && g.bis ? { von: g.von, bis: g.bis } : null;
  }
  function sonderStand(o) {
    const z = sonderZeitraum(o), heute = new Date().toLocaleDateString('sv-SE');
    if (!z) return 'abgelaufen';
    if (o.beendet) return 'beendet';
    return heute < z.von ? 'geplant' : heute > z.bis ? 'abgelaufen' : 'laeuft';
  }
  const SONDER_STAND = { laeuft: 'läuft', geplant: 'geplant', beendet: 'beendet', abgelaufen: 'abgelaufen' };
  /* Gültigkeit kurz: „KW 48/2026“ bzw. „17.11.–21.11.2026“ */
  function sonderText(o) {
    const z = sonderZeitraum(o), g = (o && o.gueltig) || {};
    if (!z) return '';
    if (g.modus === 'kw') return `KW ${g.kw}/${g.jahr}`;
    return (z.von.slice(0, 4) === z.bis.slice(0, 4) ? dmy(z.von).slice(0, 6) : dmy(z.von)) + '–' + dmy(z.bis);
  }
  /* In Auswahllisten (Angebotsleiste, Übernehmen, Vorschau): alle außer abgelaufenen/beendeten Sonderangeboten – das gewählte immer */
  const angebotZeigen = (o) => o.art !== 'sonder' || o.id === curOffer || ['laeuft', 'geplant'].includes(sonderStand(o));
  /* Wirksamer Preis eines Artikels in einem Angebot; null = dort ausgeblendet */
  /* Ausgeblendet in einem Angebot (Auge) – auch im Wochenangebot (variants.std = {status: 'hidden'}) */
  const isHid = (it, oid) => !!(it && it.variants && it.variants[oid] && it.variants[oid].status === 'hidden');
  /* Sonderposten ohne Bestand werden in allen Angeboten automatisch ausgeblendet (wie auf dem Server) */
  const soldOut = (it) => !!(stock && it.code && !stockOf(it.code));
  function effPrice(it, oid) {
    if (oid === OSTD) return isHid(it, OSTD) ? null : it.price || { status: 'none' };
    const v = it.variants && it.variants[oid];
    if (v) return v.status === 'hidden' ? null : v.status === 'value' ? { status: 'value', value: v.value } : { status: 'request' };
    const d = offerDef(oid);
    return d && d.fallback === 'hidden' ? null : (it.price || { status: 'none' });
  }
  function variantShort(v, oid) {
    if (oid === OSTD) return v && v.status === 'hidden' ? 'nicht enthalten' : 'enthalten';
    if (!v) return ownList(oid) ? 'nicht enthalten' : 'Standardpreis';
    if (v.status === 'hidden') return ownList(oid) ? 'nicht enthalten' : 'ausgeblendet';
    return v.status === 'value' ? fmtNum.format(v.value) + ' €/kg' : 'auf Anfrage';
  }
  const ownCount = (oid) => (model ? model.items.filter((i) => i.variants && i.variants[oid] && i.variants[oid].status !== 'hidden').length : 0);
  /* Jedes Angebot hat seine eigene Artikelliste (alle Artikel liegen gemeinsam im Entwurf, wie auf dem Server in offer_resolve):
     Wochenangebot = alle außer variants.std „hidden“ · Kundenangebot mit eigener Artikelliste (Regel „hidden“, Standard für
     neue Angebote) = nur Artikel mit eigenem Eintrag · Kundenangebot „folgt dem Wochenangebot“ (Regel „standard“, bisher) =
     alle außer dort ausgeblendet. Hinzufügen und Entfernen ändert nur das gewählte Angebot. */
  const ownList = (oid) => oid !== OSTD && (offerDef(oid) || {}).fallback === 'hidden';
  const followsStd = (oid) => oid !== OSTD && knownOffer(oid) && !ownList(oid);
  function inOffer(it, oid) {
    if (oid === OSTD) return !isHid(it, OSTD);
    const v = it.variants && it.variants[oid];
    if (ownList(oid)) return !!v && v.status !== 'hidden';
    return !(v && v.status === 'hidden');
  }
  const memberCount = (oid) => (model ? model.items.filter((i) => inOffer(i, basisVon(oid) || oid)).length : 0);
  const offersOf = (it) => [OSTD, ...offers.map((o) => o.id)].filter((oid) => inOffer(it, oid));
  const dropEmptyVariants = (it) => { if (it.variants && !Object.keys(it.variants).length) delete it.variants; };
  /* In ein Angebot aufnehmen; p = Preis ({status, value?}) oder null (Preis bleibt, in eigener Liste „auf Anfrage“) */
  function aufnehmen(it, oid, p) {
    if (oid === OSTD) {
      if (it.variants) { delete it.variants[OSTD]; dropEmptyVariants(it); }
      if (p) it.price = { ...p, ...(it.price && it.price.label ? { label: it.price.label } : {}) };
      return;
    }
    it.variants = it.variants || {};
    if (p && p.status !== 'none') {
      const v = it.variants[oid], alt = v && v.status !== 'hidden' && v.alt && v.alt.length ? v.alt : null;   // Zusatzpreise des Angebots bleiben
      it.variants[oid] = { ...(p.status === 'value' ? { status: 'value', value: p.value } : { status: 'request' }), ...(alt ? { alt } : {}) };
    } else if (ownList(oid)) { const v = it.variants[oid]; if (!v || v.status === 'hidden') it.variants[oid] = { status: 'request' }; }
    else if (it.variants[oid] && it.variants[oid].status === 'hidden') delete it.variants[oid];   // folgt dem Wochenangebot: Standardpreis
    dropEmptyVariants(it);
  }
  /* Empfehlung gilt nur, wo sie gesetzt wurde: kommt ein Artikel mit Empfehlung neu in ein Angebot, steht er dort auf
     „keine Empfehlung“ (sonst übernähme er den Grundwert) */
  function empfehlungNichtUebernehmen(it, oid) {
    const s = it.sale;
    if (!s || (typeof s.value !== 'number' && !s.mark) || (s.offers && s.offers[oid])) return;
    s.offers = { ...(s.offers || {}), [oid]: { status: 'none' } };
  }
  /* Neuer Artikel nur für dieses Angebot: im Wochenangebot und in Angeboten, die ihm folgen, nicht enthalten */
  function nurIn(it, oid) {
    if (oid === OSTD) return;
    it.variants = it.variants || {};
    it.variants[OSTD] = { status: 'hidden' };
    for (const o of offers) if (o.id !== oid && followsStd(o.id) && !it.variants[o.id]) it.variants[o.id] = { status: 'hidden' };
  }
  /* Aus einem Angebot entfernen. Steht der Artikel danach in keinem Angebot mehr, wird er gelöscht (Rückgabe true). */
  function entfernen(it, oid) {
    if (oid === OSTD || followsStd(oid)) { it.variants = it.variants || {}; it.variants[oid] = { status: 'hidden' }; }
    else if (it.variants) { delete it.variants[oid]; dropEmptyVariants(it); }
    setzeGruppe(it, oid, '');   // ein veralteter Eintrag hielte die Gruppe am Leben und blockierte „Gruppe entfernen“
    invalid.delete(it.id + '|' + oid);
    if (offersOf(it).length) return false;
    model.items.splice(model.items.indexOf(it), 1);
    invalid.delete(it.id);
    return true;
  }
  /* Angebote, in denen der Artikel ausdrücklich steht: Wochenangebot, eigene Artikellisten und Angebote, die dem
     Wochenangebot folgen, nur mit eigenem Preis (sonst folgen sie dem Wochenangebot und zählen nicht extra) */
  const explizit = (it) => offersOf(it).filter((o) => !followsStd(o) || !!(it.variants && it.variants[o] && it.variants[o].status !== 'hidden'));
  /* „auch in …“: andere Angebote, in denen der Artikel steht (Merkmale gelten dort ebenso) */
  const otherOffers = (it) => explizit(it).filter((o) => o !== curOffer);
  /* Bezeichnung je Angebot (Auftrag des Inhabers 03.11.2026): it.name ist der Basiswert (Wochenangebot und jedes Angebot
     ohne eigene Bezeichnung), it.namen[<Kundenangebot>] eine eigene Bezeichnung nur dort – jedes Angebot für sich. Gleiches
     Feld in den Artikelstammdaten (Vorgabe für künftige Wochen). Aufgelöst wird auf dem Server (offer_resolve). */
  const eigenName = (x, oid) => (oid !== OSTD && x && x.namen && x.namen[oid]) || '';
  const nameIn = (it, oid) => eigenName(it, oid) || it.name;
  /* nur Einträge bestehender Kundenangebote; null, wenn keiner */
  function namenBekannt(n) {
    const o = {};
    for (const [k, v] of Object.entries(n || {})) if (k !== OSTD && offerDef(k) && v) o[k] = v;
    return Object.keys(o).length ? o : null;
  }
  const namenSig = (n) => { const o = namenBekannt(n); return o ? Object.keys(o).sort().map((k) => k + '=' + o[k]).join('|') : ''; };
  /* eigene Bezeichnung setzen; leer oder gleich dem Basiswert = keine eigene */
  function setzeName(x, oid, text) {
    const t = C.clean(text || '');
    x.namen = x.namen || {};
    if (!t || t === x.name) delete x.namen[oid]; else x.namen[oid] = t;
    if (!Object.keys(x.namen).length) delete x.namen;
  }
  /* Angebotsgruppe je Angebot (Auftrag des Inhabers 17.11.2026), gleiches Muster: it.groupId ist der Basiswert (Wochenangebot
     und jedes Angebot ohne eigene Gruppe), it.gruppen[<Kundenangebot>] eine eigene Gruppe nur dort. Die Reihenfolge darin ordnet
     it.stellen (inReihenfolge). Nicht in den Artikelstammdaten – sie kennen die Gruppen des Entwurfs nicht.
     Regel: im Kontext eines Angebots immer gruppeIn(it, oid); it.groupId nur für den Basiswert (Wochenangebot,
     Stammdaten-Vorschläge, Zurücknehmen, Export, Kategorien). */
  const eigenGruppe = (it, oid) => { const g = oid !== OSTD && it.gruppen && it.gruppen[oid]; return g && gById(g) ? g : ''; };
  const gruppeIn = (it, oid) => eigenGruppe(it, oid) || it.groupId;
  /* Gruppen, die ein Artikel benutzt (Basiswert und eigene je Angebot): solche Gruppen bleiben erhalten */
  const gruppenVon = (it) => [it.groupId, ...Object.values(it.gruppen || {})];
  /* eigene Gruppe setzen; leer oder gleich dem Basiswert = keine eigene */
  function setzeGruppe(it, oid, gid) {
    it.gruppen = it.gruppen || {};
    if (!gid || gid === it.groupId) delete it.gruppen[oid]; else it.gruppen[oid] = gid;
    if (!Object.keys(it.gruppen).length) delete it.gruppen;
  }
  /* Eigene Gruppen, die dem Basiswert gleichen oder die es nicht mehr gibt, fallen weg (wie auf dem Server, clean_model) –
     sonst zählte der Entwurf Änderungen, die der Server nicht speichert */
  function gruppenBereinigen() {
    for (const it of model.items) for (const [o, g] of Object.entries(it.gruppen || {})) if (g === it.groupId || !gById(g)) setzeGruppe(it, o, '');
  }
  /* Jedes Angebot für sich (Inhaber 19.11.2026): Bezeichnung, Angebotsgruppen und Preise eines Angebots ändern kein anderes.
     Eigenständig sind das Wochenangebot und jedes Angebot mit eigener Artikelliste (auch Sonderangebote); Angebote, die dem
     Wochenangebot folgen, gehören bis zu ihrer Umstellung zu ihm. familie(oid) = das eigenständige Angebot, zu dem oid gehört. */
  const familie = (oid) => (ownList(oid) ? oid : OSTD);
  /* Bezeichnung (feld 'name') bzw. Angebotsgruppe ('gruppe') eines Artikels im gewählten Angebot oid setzen. Steht der Artikel
     auch in einem anderen Angebot, wird es im Kundenangebot dessen eigener Wert. Im Wochenangebot (oder wenn er nur hier steht)
     ändert sich der Basiswert; vorher behält jedes Angebot mit eigener Artikelliste, das ihn bisher nutzte, den alten Wert als
     eigenen (direkt gesetzt – setzeName/setzeGruppe verwerfen einen Wert gleich dem Basiswert). Ausdrückliche Felder anderer
     Angebote (Artikelfenster, data-on) und das Leeren in der Zeile setzen direkt über setzeName/setzeGruppe. */
  const JE = { name: { eigen: eigenName, setze: setzeName, je: 'namen', basis: 'name' }, gruppe: { eigen: eigenGruppe, setze: setzeGruppe, je: 'gruppen', basis: 'groupId' } };
  const eigenerWert = (it, oid) => oid !== OSTD && offersOf(it).some((o) => o !== oid);   // im Kundenangebot gilt ein eigener Wert
  function setzeJeAngebot(it, oid, feld, wert) {
    const { eigen, setze, je, basis } = JE[feld], alt = it[basis];
    if (eigenerWert(it, oid)) { setze(it, oid, wert); return; }
    if (alt !== wert) for (const o of offersOf(it)) if (o !== oid && ownList(o) && !eigen(it, o)) it[je] = { ...(it[je] || {}), [o]: alt };
    if (oid !== OSTD) setze(it, oid, '');
    it[basis] = wert;
    for (const o of Object.keys(it[je] || {})) if (it[je][o] === wert) setze(it, o, '');   // gleich dem Basiswert = kein eigener (wie clean_model)
  }
  const alleAngebote = () => [OSTD, ...offers.map((o) => o.id)];
  /* Gruppen trennen, bevor das Angebot oid eine Gruppe ändert (Name, Bereich, VK-Gruppe, Reihenfolge; nur = Gruppen-IDs): Nutzt
     eine andere Familie die Gruppe mit, bekommt ein Kundenangebot eine eigene Kopie direkt hinter dem Original (so bleibt
     jede Reihenfolge) und seine Artikel zeigen über it.gruppen darauf; die anderen bleiben unberührt. Ändert das
     Wochenangebot, behält es das Original und jede andere Familie bekommt ihre Kopie. Nicht beim Verschieben eines Artikels
     (das ändert nur dessen Gruppe im Angebot). Im selben Rückgängig-Schritt aufrufen. Rückgabe: Map(alte → neue Gruppe) für oid. */
  function gruppenTrennen(nur, oid = curOffer) {
    const f = familie(oid), alle = alleAngebote(), nutzer = new Map();
    for (const it of model.items) for (const o of alle) {
      if (!inOffer(it, o)) continue;
      const g = gruppeIn(it, o);
      if (!nur.has(g)) continue;
      if (!nutzer.has(g)) nutzer.set(g, new Set());
      nutzer.get(g).add(familie(o));
    }
    const fuer = new Map(), kopien = new Map(), zu = new Map();   // fuer: '<Familie>|<Gruppe>' → Kopie
    for (const g of model.groups) {
      const n = nutzer.get(g.id);
      if (!n || n.size < 2 || !n.has(f)) continue;
      const neu = (f === OSTD ? [...n].filter((x) => x !== OSTD) : [f]).map((x) => { const k = { ...clone(g), id: uid('g') }; fuer.set(x + '|' + g.id, k.id); return k; });
      kopien.set(g.id, neu);
      if (f !== OSTD) zu.set(g.id, neu[0].id);
    }
    if (!fuer.size) return zu;
    model.groups.splice(0, model.groups.length, ...model.groups.flatMap((g) => [g, ...(kopien.get(g.id) || [])]));
    for (const it of model.items) for (const o of alle) {
      const k = inOffer(it, o) && fuer.get(familie(o) + '|' + gruppeIn(it, o));
      if (k) it.gruppen = { ...(it.gruppen || {}), [o]: k };
    }
    return zu;
  }
  /* Neu aufgenommene Artikel eines Angebots mit eigener Artikelliste: hat es schon eine Gruppe gleichen Namens (etwa eine
     getrennte Kopie), kommen sie dorthin – sonst stünde dieselbe Überschrift zweimal im Angebot */
  function inEigeneGruppen(oid, neu) {
    if (!ownList(oid) || !neu.length) return;
    const ids = new Set(neu.map((i) => i.id)), name = new Map();
    for (const it of model.items) if (!ids.has(it.id) && inOffer(it, oid)) { const g = gById(gruppeIn(it, oid)); if (g && !name.has(g.name)) name.set(g.name, g.id); }
    for (const it of neu) { const g = gById(gruppeIn(it, oid)), z = g && name.get(g.name); if (z && z !== g.id) setzeJeAngebot(it, oid, 'gruppe', z); }
  }
  /* Gruppen eines Angebots (Auswahl im Artikelfenster): die seiner Artikel – bzw. seiner Familie */
  function gruppenDes(oid) {
    const f = familie(oid), alle = [OSTD, ...offers.map((o) => o.id)].filter((o) => familie(o) === f), ids = new Set();
    for (const it of model.items) for (const o of alle) if (inOffer(it, o)) ids.add(gruppeIn(it, o));
    return model.groups.filter((g) => ids.has(g.id));
  }
  /* Reihenfolge der Artikel je Angebot (Inhaber 19.11.2026): it.stellen[<Angebot mit eigener Artikelliste>] = Stelle des Artikels
     dort (ganze Zahl). Jeder Artikel eines solchen Angebots hat eine (stellenErgaenzen) – so hängt kein Kundenangebot an der
     gemeinsamen Stelle in model.items, die nur das Wochenangebot und Angebote, die ihm folgen, ordnet. Regel: OfferCore.angebotsFolge. */
  const inReihenfolge = (items, oid) => C.angebotsFolge(items, model.groups, oid, (it) => gruppeIn(it, oid));
  const folge = (oid) => inReihenfolge(model.items.filter((it) => inOffer(it, oid)), oid);
  /* Reihenfolge im Angebot oid (eigene Artikelliste) festlegen: liste zuerst, übrige Artikel des Angebots dahinter wie bisher */
  function stellenSetzen(oid, liste) {
    const da = new Set(liste);
    [...liste, ...folge(oid).filter((it) => !da.has(it))].forEach((it, k) => { it.stellen = { ...(it.stellen || {}), [oid]: k }; });
  }
  /* Artikel it im Angebot oid (eigene Artikelliste) hinter nach stellen, ohne nach ans Ende seiner Gruppe dort – nur dort */
  function einreihen(oid, it, nach = null) {
    if (!ownList(oid)) return;
    const l = folge(oid).filter((x) => x !== it);
    const k = nach ? l.indexOf(nach) : l.map((x) => gruppeIn(x, oid)).lastIndexOf(gruppeIn(it, oid));
    l.splice(k < 0 ? l.length : k + 1, 0, it);
    stellenSetzen(oid, l);
  }
  /* Stellen wie auf dem Server (angebotsstellen_clean): nur Angebote mit eigener Artikelliste, nur ihre Artikel, ganze Zahlen.
     Fehlende Stellen kommen hinter die bisherigen, in der bisherigen Reihenfolge – die Reihenfolge ändert sich dadurch nie, und
     Änderungsliste, Protokoll und Versand vergleichen nur die aufgelöste Reihenfolge. Läuft vor jedem Umordnen der gemeinsamen
     Stelle (changed, loadOffers) – auf dem Entwurf und gleich auf dem Stand des Servers (base, Abgleich in pullOnce), sonst
     speicherte der Abgleich einen Entwurf nur wegen der ergänzten Stellen. Unbekannte Angebote bleiben bis zu ihrer
     Bereinigung (ohneGeloeschte). */
  function stellenErgaenzen(m = model) {
    if (!m) return;
    for (const it of m.items) {
      if (!it.stellen) continue;
      for (const [o, v] of Object.entries(it.stellen)) if (!Number.isInteger(v) || (knownOffer(o) && !(ownList(o) && inOffer(it, o)))) delete it.stellen[o];
      if (!Object.keys(it.stellen).length) delete it.stellen;
    }
    for (const { id: o } of offers) {
      if (!ownList(o)) continue;
      const l = C.angebotsFolge(m.items.filter((it) => inOffer(it, o)), [], o, () => null);   // nur nach Stelle (ohne Gruppen)
      let max = -1;
      for (const it of l) if (it.stellen && Number.isInteger(it.stellen[o])) max = Math.max(max, it.stellen[o]);
      for (const it of l) if (!(it.stellen && Number.isInteger(it.stellen[o]))) it.stellen = { ...(it.stellen || {}), [o]: ++max };
    }
  }
  const vChanges = () => (diff && diff.variantChanged ? diff.variantChanged.filter((c) => knownOffer(c.offer)) : []);
  const sChanges = () => (diff && diff.saleChanged ? diff.saleChanged : []);
  const saleText = (sl) => {
    if (!sl || (typeof sl.value !== 'number' && !sl.mark)) return 'keine Empfehlung';
    const ex = Object.entries(sl.offers || {}).map(([o, x]) => `${offerShort(o)}: ${x.status === 'none' ? 'keine' : x.status === 'mark' ? 'ohne Preis' : fmtNum.format(x.value)}`);
    return `${typeof sl.value === 'number' ? fmtNum.format(sl.value) + ' €/kg' : 'ohne Preisänderung'}${ex.length ? ' (' + ex.join(', ') + ')' : ''}`;
  };

  /* Werbung je Angebot (model.meta.werbung[<Angebot>] = {titel, text?, artikel: [{id, text?}], weitere?: [{titel, text?,
     artikel}]}): bis zu zwei Werbungen, die erste in den Feldern des Eintrags, die zweite in „weitere“ (Kundenseite: rechts
     daneben). Fenster in admin-werbung.js. Gilt nur für das eigene Angebot; der Server liefert je Angebot nur den eigenen
     Eintrag aus (offer_resolve). */
  const WERB_MAX = 12, WERB_BLOECKE = 2;
  const werbungVon = (oid, m = model) => (m && m.meta && m.meta.werbung && m.meta.werbung[oid]) || null;
  /* Werbungen eines Eintrags als Liste (ohne „weitere“ im Block) und zurück zu einem Eintrag (leere fallen weg) */
  const werbOhneWeitere = (b) => { const r = { ...b }; delete r.weitere; return r; };
  const werbAlle = (e) => (e ? [e, ...(Array.isArray(e.weitere) ? e.weitere : [])].map(werbOhneWeitere) : []);
  const werbBloecke = (e) => werbAlle(e).filter((b) => Array.isArray(b.artikel) && b.artikel.length);
  const werbEintrag = (bl) => { const l = bl.filter((b) => b && b.artikel && b.artikel.length).slice(0, WERB_BLOECKE); return !l.length ? null : l.length > 1 ? { ...l[0], weitere: l.slice(1) } : l[0]; };
  const werbArtikelZahl = (e) => werbBloecke(e).reduce((n, b) => n + b.artikel.length, 0);
  const werbAn = (it, oid = curOffer) => werbBloecke(werbungVon(oid)).some((b) => b.artikel.some((a) => a.id === it.id));
  /* Artikel, die nicht mehr im Angebot stehen, fallen aus dessen Werbung (unbekannte Angebote prüft der Server) */
  function werbungBereinigen() {
    const w = model && model.meta.werbung;
    if (!w) return;
    const byId = new Map(model.items.map((i) => [i.id, i]));
    for (const oid of Object.keys(w)) {
      if (!knownOffer(oid)) continue;
      const e = werbEintrag(werbAlle(w[oid]).map((b) => ({ ...b, artikel: (b.artikel || []).filter((a) => { const it = byId.get(a.id); return it && inOffer(it, oid); }) })));
      if (e) w[oid] = e; else delete w[oid];
    }
    if (!Object.keys(w).length) delete model.meta.werbung;
  }
  /* Angebote, deren Werbung vom veröffentlichten Stand abweicht */
  const wChanges = () => {
    if (!published || !model) return [];
    const a = (published.meta && published.meta.werbung) || {}, b = model.meta.werbung || {};
    return [...new Set([...Object.keys(a), ...Object.keys(b)])].filter((oid) => knownOffer(oid) && !C.sameModel(a[oid], b[oid]));
  };
  /* Weicht der Aufbau (Reihenfolge der Gruppen, Bereich je Gruppe, Gruppe und Reihenfolge der Artikel)
     von der veröffentlichten Fassung ab? Verglichen werden nur Gruppen mit Artikeln, die es veröffentlicht und im Entwurf mit
     gleichem Namen gibt, und Artikel, die es in beiden gibt (neue/entfernte zeigen „Neu“/„Entfernt“). Die Reihenfolge wird
     je Angebot verglichen – Wochenangebot und jedes Angebot mit eigenen Gruppen (it.gruppen): dort kann sie sich auch ändern,
     wenn sie im Wochenangebot gleich bleibt. Artikel, deren eigene Gruppe dort geändert ist, zählen als „Bearbeitet“, nicht
     hier. Gleiche Regel auf dem Server: angebot_aufbau_geaendert (app/api/lib/angebote.php). */
  function aufbauGeaendert() {
    if (!published || !model) return false;
    const pg = new Map(published.groups.map((g) => [g.id, g.name])), used = new Set(model.items.flatMap(gruppenVon));
    const mg = new Map(model.groups.filter((g) => used.has(g.id)).map((g) => [g.id, g.name]));
    const sig = (gs, other) => gs.filter((g) => other.get(g.id) === g.name).map((g) => g.id + '\u0001' + (g.section || '')).join('\u0002');
    if (sig(published.groups, mg) !== sig(model.groups.filter((g) => used.has(g.id)), pg)) return true;
    // Artikel in Angebotsreihenfolge (OfferCore.angebotsFolge); in einem Angebot mit eigener Artikelliste nur die, die in beiden
    // Ständen dort stehen (aufgenommene und entfernte zeigen „Angebotspreis“, nicht „Aufbau“)
    const eigen = (it, oid) => (it.gruppen && it.gruppen[oid]) || '';
    const reihe = (m, other, oid) => {
      const vergleichbar = (it) => other.has(it.id) && eigen(other.get(it.id), oid) === eigen(it, oid)
        && (!ownList(oid) || (inOffer(it, oid) && inOffer(other.get(it.id), oid)));
      const gruppe = (it) => eigen(it, oid) || it.groupId;
      return C.angebotsFolge(m.items.filter(vergleichbar), m.groups, oid, gruppe).map((it) => it.id + '@' + gruppe(it)).join('\u0002');
    };
    const pi = new Map(published.items.map((i) => [i.id, i])), mi = new Map(model.items.map((i) => [i.id, i]));
    const oids = new Set([OSTD, ...[published, model].flatMap((m) => m.items.flatMap((it) => [...Object.keys(it.gruppen || {}), ...Object.keys(it.stellen || {})]))]);
    return [...oids].some((oid) => (oid === OSTD || knownOffer(oid)) && reihe(published, mi, oid) !== reihe(model, pi, oid));   // gelöschte Angebote zählen nicht
  }
  /* Artikel neu ordnen: ziel = Map(Gruppen-ID → Artikel-IDs in gewünschter Reihenfolge) für die „Anker“ (z. B. alle Artikel des
     gewählten Angebots); jeder Anker kommt in die Gruppe aus ziel. Andere Artikel bleiben in ihrer Basisgruppe hinter dem letzten
     Anker davor, dessen Basisgruppe das ist und bleibt (ein Anker, der nur in diesem Angebot dort steht, zieht sie nicht mit –
     sonst änderte sich die Reihenfolge im Wochenangebot). Geändert werden nur die Plätze der Artikel dieser Gruppen in
     model.items (je Gruppe zählt nur die Reihenfolge, OfferCore.enrichOffer). Rückgabe: false, wenn ziel nicht aufgeht (dann
     bleibt alles unverändert).
     oid = Angebot, aus dessen Sicht geordnet wird: wechselt ein Anker die Gruppe, gilt das nur dort (setzeJeAngebot); ein Angebot
     mit eigener Artikelliste ordnet nur seine Reihenfolge (it.stellen), sonst die gemeinsame Stelle in model.items;
     oid = null (Zurücknehmen): Basiswert direkt. */
  function artikelOrdnen(ziel, oid = null) {
    const zu = new Map(), byId = new Map(model.items.map((it) => [it.id, it]));
    for (const [g, ids] of ziel) for (const id of ids) { if (!byId.has(id) || zu.has(id)) return false; zu.set(id, g); }
    if (oid !== null && ownList(oid)) {   // eigene Artikelliste: Gruppe und Reihenfolge nur in diesem Angebot (it.stellen)
      for (const [id, g] of zu) { const it = byId.get(id); if (gruppeIn(it, oid) !== g) setzeJeAngebot(it, oid, 'gruppe', g); }
      stellenSetzen(oid, [...zu.keys()].map((id) => byId.get(id)));
      return true;
    }
    const kette = new Map(), vorn = new Map(), letzter = new Map();   // gemeinsame Stelle: Wochenangebot und Angebote, die ihm folgen
    for (const it of model.items) {
      if (zu.has(it.id)) { if (zu.get(it.id) === it.groupId) letzter.set(it.groupId, it.id); continue; }
      const a = letzter.get(it.groupId), m = a ? kette : vorn, k = a || it.groupId;
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(it);
    }
    const gruppe = (it) => (zu.has(it.id) ? zu.get(it.id) : it.groupId);
    const neu = model.items.slice();
    for (const [g, ids] of ziel) {
      const plaetze = [];
      model.items.forEach((it, i) => { if (gruppe(it) === g) plaetze.push(i); });
      const liste = [...(vorn.get(g) || []), ...ids.flatMap((id) => [byId.get(id), ...(kette.get(id) || [])])];
      if (liste.length !== plaetze.length) return false;
      plaetze.forEach((p, k) => { neu[p] = liste[k]; });
    }
    for (const [id, g] of zu) { const it = byId.get(id); if (oid === null) it.groupId = g; else if (gruppeIn(it, oid) !== g) setzeJeAngebot(it, oid, 'gruppe', g); }
    model.items.splice(0, model.items.length, ...neu);
    return true;
  }
  /* Gruppen neu ordnen: „anker“ (IDs) kommen in die Reihenfolge „reihe“; jede andere Gruppe bleibt hinter ihrem Anker davor
     (Gruppen, die im gewählten Angebot nicht vorkommen, wandern mit ihrem Vorgänger) */
  function gruppenOrdnen(anker, reihe) {
    const vor = [], kette = new Map();
    let k = null;
    for (const g of model.groups) { if (anker.has(g.id)) kette.set(g.id, (k = [g])); else if (k) k.push(g); else vor.push(g); }
    return [...vor, ...reihe.flatMap((id) => kette.get(id) || [])];
  }

  /* ---------- API ---------- */
  async function api(action, opts = {}) {
    const headers = { 'X-CSRF-Token': csrf || '' };
    if (opts.body) headers['Content-Type'] = 'application/json';
    let res;
    try {
      res = await fetch(API + '?action=' + action + (opts.query || ''), {
        method: opts.body ? 'POST' : 'GET', credentials: 'same-origin', headers, body: opts.body ? JSON.stringify(opts.body) : undefined, cache: 'no-store',
      });
    } catch {
      throw Object.assign(new Error('Keine Verbindung zum Server.'), { status: 0 });
    }
    let data = null;
    try { data = await res.json(); } catch { /* keine JSON-Antwort */ }
    if (res.status === 401 && !['login', 'login_2fa', 'setup', 'change_password', 'passkey_login_begin', 'passkey_login'].includes(action)) {
      showAuth('expired');
      throw Object.assign(new Error('Sitzung abgelaufen – bitte erneut anmelden.'), { status: 401 });
    }
    // Alter Eingabebereich stillgelegt (angebot-stafl.de/admin/): Hinweis und weiter zum neuen Eingabebereich
    // Kein Modulzugang (Rolle, lib/rechte.php): „seite“ = die ganze Seite ist gesperrt (Hinweis mit Rückweg zum
    // Dashboard); seite:false = nur diese Aktion eines fremden Moduls, dann bleibt die Seite stehen und der Aufrufer
    // zeigt den Fehler (z. B. Preisverlauf im Bestandsbereich)
    if (res.status === 403 && data?.code === 'kein_modulzugang') {
      if (data.seite !== false) zeigeKeinZugang(data.name);
      throw Object.assign(new Error(data.error || 'Kein Zugang zu diesem Bereich.'), { status: 403 });
    }
    if (res.status === 410 && data?.code === 'umgezogen') {
      zeigeUmgezogen(data.ziel);
      throw Object.assign(new Error(data.error || 'Der Eingabebereich ist umgezogen.'), { status: 410 });
    }
    if (res.status === 503 && data?.wartung && data.bereich) {
      showEingabeWartung(data);
      throw Object.assign(new Error(data.error || 'Wartungsarbeiten.'), { status: 503, wartung: true });
    }
    // Zentrale Anmeldung (Keycloak-Host): Bestätigung durch erneute Anmeldung bei Keycloak.
    // Schreibende Aktionen (Speichern, Passwort setzen …): Anmeldung in einem eigenen Fenster, danach dieselbe Anfrage noch
    // einmal – Dialog und Eingaben bleiben erhalten. Sonst (Seitenaufbau, Abfragen) wie bisher: ganze Seite zur Anmeldung.
    if (res.status === 403 && data?.code === 'reauth_required' && typeof data.anmelden === 'string' && data.anmelden.startsWith('/oidc/')) {
      const versuch = opts.reauthVersuch || 0;
      if (opts.body && versuch < 3) {
        await bestaetigenPerFenster(data.anmelden, versuch > 0);
        return api(action, { ...opts, reauthVersuch: versuch + 1 });
      }
      try { if (unsaved()) await saveNow(); } catch { /* Entwurf bleibt lokal erhalten */ }
      location.assign(data.anmelden + encodeURIComponent(location.href));
      throw Object.assign(new Error(data.error || 'Bitte erneut anmelden.'), { status: 403 });
    }
    if (res.status === 403 && data?.code === 'confirmation_required' && !opts.confirmationRetry) {
      await confirmAdminAction();
      return api(action, { ...opts, confirmationRetry: true });
    }
    if (!res.ok || !data || !data.ok) {
      const msg = data && data.error ? data.error : res.status === 404 && !data ? 'API nicht gefunden – liegt der Ordner „api“ auf dem Server und ist PHP aktiv?' : `Serverfehler (${res.status}).`;
      throw Object.assign(new Error(msg), { status: res.status, code: data?.code });
    }
    return data;
  }

  /* Bestätigung auf Keycloak-Hosts ohne Seitenwechsel: Hinweis-Dialog, Anmeldung in einem eigenen Fenster (Klick = Nutzergeste,
     kein Popup-Blocker), Rücksprung auf admin/bestaetigt.html meldet sich per BroadcastChannel, postMessage bzw. localStorage
     (alle nur gleicher Ursprung); kommt keine davon an, genügt das Schließen des Fensters. Danach wiederholt api() die Anfrage –
     ob bestätigt ist, entscheidet allein der Server.
     Blockiertes Fenster: Anmeldung wie bisher in diesem Fenster (Eingaben im offenen Dialog gehen dann verloren). */
  let fensterBestaetigung = null;
  function bestaetigenPerFenster(adresse, erneut) {
    if (fensterBestaetigung) return fensterBestaetigung;
    fensterBestaetigung = new Promise((resolve, reject) => {
      const d = $('#dlg-reauth-kc'), st = $('#rkc-status'), auf = $('#rkc-auf'), weiter = $('#rkc-weiter'), hier = $('#rkc-hier');
      let fertig = false, kanal = null;
      const ziel = new URL('bestaetigt.html', location.href).href;
      const ende = (fehler) => {
        if (fertig) return;
        fertig = true;
        window.removeEventListener('message', onNachricht); window.removeEventListener('storage', onSpeicher);
        try { if (kanal) kanal.close(); } catch { /* ohne BroadcastChannel */ }
        d.removeEventListener('close', onClose);
        auf.onclick = weiter.onclick = hier.onclick = null;
        if (d.open) d.close();
        fensterBestaetigung = null;
        if (fehler) reject(fehler); else resolve();
      };
      // Ein „close“ des vorigen Durchgangs kann erst eintreffen, wenn der Dialog für die Wiederholung schon wieder offen ist –
      // dann nicht als Abbruch werten (sonst schlösse sich der Hinweis „noch nicht angekommen“ sofort wieder).
      const onClose = () => { if (!d.open) ende(Object.assign(new Error('Bestätigung abgebrochen. Die Änderung wurde nicht ausgeführt.'), { status: 403 })); };
      const onNachricht = (e) => { if (e.origin === location.origin && e.data && e.data.typ === 'stafl-bestaetigt') ende(); };
      const onSpeicher = (e) => { if (e.key === 'stafl-bestaetigung' && e.newValue) ende(); };
      try { kanal = new BroadcastChannel('stafl-bestaetigung'); kanal.onmessage = (e) => { if (e.data && e.data.typ === 'stafl-bestaetigt') ende(); }; } catch { /* älterer Browser */ }
      window.addEventListener('message', onNachricht); window.addEventListener('storage', onSpeicher);
      st.className = 'rkc-st' + (erneut ? ' st-warn' : '');
      st.textContent = erneut ? 'Die Bestätigung ist noch nicht angekommen. Bitte im Anmeldefenster anmelden – danach geht es hier automatisch weiter.' : '';
      weiter.hidden = !erneut; hier.hidden = true;
      auf.textContent = erneut ? 'Anmeldefenster erneut öffnen' : 'Jetzt bestätigen';
      auf.onclick = () => {
        let w = null;
        try { w = window.open(adresse + encodeURIComponent(ziel), 'stafl-bestaetigung', 'popup,width=520,height=760'); } catch { w = null; }
        if (!w) {
          st.className = 'rkc-st st-warn';
          st.textContent = 'Das Anmeldefenster wurde vom Browser blockiert. Bitte Pop-ups für diese Seite erlauben – oder hier im Fenster anmelden (die Eingaben im offenen Dialog gehen dann verloren).';
          hier.hidden = false;
          return;
        }
        st.className = 'rkc-st';
        st.textContent = 'Bitte im neuen Fenster anmelden. Danach schließt es sich, und Ihre Änderung wird hier automatisch ausgeführt.';
        weiter.hidden = false;
        // Rückfall, falls keine der drei Meldungen ankommt: Schließt sich das Fenster, wird die Anfrage wiederholt – ob bestätigt
        // ist, entscheidet der Server (sonst erscheint dieser Hinweis mit „noch nicht angekommen“ erneut).
        const wache = setInterval(() => {
          if (fertig) clearInterval(wache);
          else if (w.closed) { clearInterval(wache); ende(); }
        }, 500);
      };
      weiter.onclick = () => ende();   // selbst weiter: der Server prüft die Bestätigung erneut
      hier.onclick = async () => {
        try { if (unsaved()) await saveNow(); } catch { /* Entwurf bleibt lokal erhalten */ }
        location.assign(adresse + encodeURIComponent(location.href));
      };
      d.addEventListener('close', onClose);
      d.showModal();
      auf.focus();
    });
    return fensterBestaetigung;
  }

  /* Passwort nur für die Bestätigung übertragen, nicht speichern oder erneut mitsenden. */
  let adminConfirmation = null;
  function confirmAdminAction() {
    if (adminConfirmation) return adminConfirmation;
    adminConfirmation = new Promise((resolve, reject) => {
      const d = $('#dlg-reauth'), form = $('#reauth-form'), input = $('#reauth-password');
      const err = $('#reauth-error'), btn = $('#reauth-submit');
      let settled = false;
      form.reset(); err.textContent = ''; btn.disabled = false;
      const finish = (error = null) => {
        if (settled) return;
        settled = true;
        d.removeEventListener('close', onClose);
        if (d.open) d.close();
        form.reset(); form.onsubmit = null;
        adminConfirmation = null;
        if (error) reject(error); else resolve();
      };
      const onClose = () => finish(new Error('Bestätigung abgebrochen. Die Änderung wurde nicht ausgeführt.'));
      d.addEventListener('close', onClose);
      form.onsubmit = async (e) => {
        e.preventDefault();
        if (btn.disabled) return;
        btn.disabled = true; err.textContent = '';
        const password = input.value;
        input.value = '';
        try {
          await api('reauth', { body: { password } });
          finish();
        } catch (ex) {
          if (settled) return;
          if (ex.status === 401) { finish(ex); return; }
          err.textContent = ex.message;
          btn.disabled = false; input.focus();
        }
      };
      d.showModal(); input.focus();
    });
    return adminConfirmation;
  }

  /* ---------- Toast ---------- */
  let toastTimer;
  function toast(msg, ms = 3200) {
    const t = $('#toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), ms);
  }

  /* ---------- Bestätigungsdialog ---------- */
  function confirmBox(title, text, okLabel = 'OK', danger = false) {
    return new Promise((resolve) => {
      const d = $('#dlg-confirm');
      $('#confirm-body').innerHTML = `<div class="dlg-head"><div><h2 id="cf-title">${esc(title)}</h2></div></div>
        <div class="dlg-body"><p style="margin:0;color:var(--text-2)">${text}</p></div>
        <div class="dlg-foot"><button type="button" class="btn" data-v="0">Abbrechen</button><button type="button" class="btn primary" data-v="1">${esc(okLabel)}</button></div>`;
      if (danger) $('#confirm-body .btn.primary').style.cssText = '';
      const done = (v) => { d.removeEventListener('close', onClose); if (d.open) d.close(); resolve(v); };
      const onClose = () => done(false);
      d.addEventListener('close', onClose);
      $('#confirm-body').onclick = (e) => { const b = e.target.closest('[data-v]'); if (b) done(b.dataset.v === '1'); };
      d.showModal();
      // Bei Löschen, Verwerfen u. Ä. steht der Fokus auf „Abbrechen“ – ein versehentliches Enter löst nichts aus
      const gefaehrlich = danger || /lösch|entfern|verwerf|zurücksetz|sperr|beend|deaktiv|widerruf|überschreib/i.test(okLabel);
      $(gefaehrlich ? '#confirm-body [data-v="0"]' : '#confirm-body .btn.primary').focus();
    });
  }

  /* Neu zeichnen, ohne einen Klick zu verlieren: Wer nach einer Eingabe direkt woanders hinklickt, löst mit dem Drücken der
     Maustaste erst „change“ aus. Würde der Knopf da schon ersetzt, käme der Klick nirgends an – deshalb wartet das Zeichnen
     bis nach dem Loslassen. Eine Auswahlliste meldet das Loslassen nicht zuverlässig und klappte beim Ersetzen wieder zu – dort
     wartet es bis zur Auswahl, zum Verlassen oder zum nächsten Klick. Genauso bei der Tabulatortaste: Das nächste Feld bekommt
     erst den Fokus, dann wird gezeichnet. Rechtsklick wartet nie. */
  let maus = false, auswahl = null, tabulator = false;
  const wartend = new Map();   // Schlüssel → Auftrag; je Schlüssel zählt der letzte
  function nachKlick(schluessel, fn) { if (maus || tabulator) wartend.set(schluessel, fn); else { wartend.delete(schluessel); fn(); } }
  function mausLos() {
    maus = tabulator = false;
    if (!wartend.size) return;
    setTimeout(() => mitFokus(() => { const l = [...wartend.values()]; wartend.clear(); for (const fn of l) fn(); }), 0);
  }
  document.addEventListener('mousedown', (e) => { maus = e.button === 0; auswahl = maus ? e.target.closest('select') : null; }, true);
  for (const t of ['mouseup', 'dragend', 'contextmenu']) document.addEventListener(t, () => { if (!auswahl) mausLos(); }, true);
  for (const t of ['change', 'focusout']) document.addEventListener(t, (e) => { if (auswahl && e.target === auswahl) { auswahl = null; mausLos(); } }, true);
  document.addEventListener('keydown', (e) => { if (e.key === 'Tab') { tabulator = true; setTimeout(mausLos, 0); } }, true);
  window.addEventListener('blur', () => { if (!auswahl) mausLos(); });
  /* fn zeichnet neu; Fokus und Schreibmarke bleiben im selben Feld bzw. Knopf (Kopfdaten, Artikelzeile, Gruppenkopf, Angebotssuche) */
  function mitFokus(fn) {
    const a = document.activeElement || document.body, z = a.closest('tr[data-id], [data-gid]');
    const art = ['f', 'gf', 'act'].find((k) => a.dataset[k]);
    const feld = a.id ? '#' + CSS.escape(a.id) : z && art ? `${z.dataset.id ? `tr[data-id="${CSS.escape(z.dataset.id)}"]` : `[data-gid="${CSS.escape(z.dataset.gid)}"]`} [data-${art}="${CSS.escape(a.dataset[art])}"]` : null;
    let sel = null; try { sel = [a.selectionStart, a.selectionEnd]; } catch { /* kein Textfeld */ }
    fn();
    if (document.activeElement === a) return;
    const n = feld && $(feld);
    if (n) { n.focus(); try { if (sel && sel[0] != null) n.setSelectionRange(sel[0], sel[1]); } catch { /* kein Textfeld */ } }
  }

  /* Ansicht sperren, solange fn auf den Server wartet: die Antwort zeichnet sie neu – ein Klick träfe bis dahin eine Zeile des
     alten Stands, und Eingaben während des Speicherns gingen still verloren */
  async function gesperrt(host, fn) {
    const a = document.activeElement;
    host.inert = true;   // nimmt dem Feld darin den Fokus
    try { return await fn(); } finally {
      host.inert = false;
      if (document.activeElement === document.body && a && host.contains(a)) a.focus({ preventScroll: true });
    }
  }

  /* ======================= Anmeldung ======================= */
  const ROLE_RANK = { viewer: 1, editor: 2, admin: 3 };
  const ROLE_LABEL = { viewer: 'Nur ansehen', editor: 'Bearbeiter', admin: 'Administrator' };
  let me = null;                                   // angemeldeter Nutzer
  const can = (role) => !!me && ROLE_RANK[me.role] >= ROLE_RANK[role];
  /* Bereiche und das Recht, das sie sichtbar macht (ohne Eintrag: alle; ADMIN_VIEWS: nur Administratoren) */
  const VIEW_PERM = { einzel: 'einzelangebote.sehen', sonder: 'angebot.zugang', hist: 'preisverlauf.sehen', stock: 'bestand.sehen', einkauf: 'einkauf.sehen', master: 'stammdaten.sehen', orders: 'bestellungen.sehen', kunden: 'kunden.sehen', gruppen: 'stammdaten.sehen', vkgruppen: 'stammdaten.sehen', kategorien: 'stammdaten.sehen', angebote: 'angebote.verwalten', vertreter: 'stammdaten.sehen', versandarten: 'stammdaten.sehen', lieferanten: 'stammdaten.sehen', abteilungen: 'stammdaten.sehen', auswertung: 'auswertung.sehen', log: 'protokoll.sehen', mail: '', users: '', rollen: '', importe: '', urlaub: 'hr.verwalten' };
  /* Verwaltung unter eigener Adresse (verwaltung.dashboard-stafl.de): nur ihre Bereiche – Anzeige, die Rechte prüft der Server */
  /* Angebot unter der zentralen Anmeldung (angebot.dashboard-stafl.de): Angebotsbereiche ohne Verwaltung und ohne die
     Bestandsliste (die Bestandsdaten im Angebotseditor bleiben). Bestand (bestand.dashboard-stafl.de): nur die Bestandsliste
     mit Bestandsimport. Ohne Bereich (bisheriger Zugang angebot-stafl.de/admin/) bleibt alles sichtbar. */
  const BEREICH_VIEWS = {
    'verwaltung.verwaltung': ['master', 'vkgruppen', 'kategorien', 'kunden', 'gruppen', 'vertreter', 'versandarten', 'lieferanten', 'abteilungen', 'importe', 'auswertung', 'mail', 'users', 'rollen', 'urlaub', 'log'],
    'angebot.eingabe': ['orders', 'edit', 'einzel', 'sonder', 'hist', 'einkauf', 'angebote'],
    'bestand.intern': ['stock'],
    'verwaltung.import': ['importe'],
  };
  /* Überschrift je Bereich ohne Angebotsaktionen in der Kopfzeile (Regel body.bereich-verwaltung in admin.css) */
  const BEREICH_KOPF = { 'verwaltung.verwaltung': 'Verwaltung', 'bestand.intern': 'Bestand', 'verwaltung.import': 'Import' };
  /* Kachel „Import“ (verwaltung…/import/ → /admin/?ansicht=importe&nur=import): auf dem Verwaltungs-Host nur die
     Importzentrale – Nutzer, Protokoll, System usw. erscheinen nur über die Kachel „Verwaltung“. Die Adresse
     kann den Bereich nur weiter einschränken, nie erweitern; die Rechte prüft weiter der Server (GR-103). */
  const NUR_IMPORT = (() => { try { return new URLSearchParams(location.search).get('nur') === 'import'; } catch { return false; } })();
  function bereich() {
    const b = me && me.bereich;
    // Nur Modulzugang „Import“ (ohne „Verwaltung“): auf dem Verwaltungs-Host nur die Importzentrale (Server: modul_host_frei)
    const nurImport = NUR_IMPORT || (b === 'verwaltung.verwaltung' && !may('verwaltung.zugang') && may('import.zugang'));
    return b === 'verwaltung.verwaltung' && nurImport ? 'verwaltung.import' : b;
  }
  /* Startansicht aus der Adresse (#importe oder ?ansicht=importe, z. B. verwaltung…/import/) – nur erlaubte Ansichten */
  function startAnsicht() {
    let v = '';
    try { v = decodeURIComponent(location.hash.slice(1)) || new URLSearchParams(location.search).get('ansicht') || ''; } catch { v = ''; }
    if (v === 'sec' && can('admin')) { location.assign(SICHERHEIT_SYSTEM); return ''; }   // alte Adresse von Verwaltung → System
    return VIEWS.includes(v) && viewAllowed(v) ? v : '';
  }
  function viewAllowed(v) {
    const nur = BEREICH_VIEWS[bereich()];
    if (nur && !nur.includes(v)) return false;
    if (['mail', 'rollen'].includes(v)) return can('admin');   // System (Betrieb, Wartung, Module) und Sicherheit: Modul Sicherheit
    if (v === 'users') return can('admin') || (may('hr.verwalten') && may('hr.zugang'));   // Mitarbeiter: Administratoren alles, Personalstelle die HR-Angaben
    if (v === 'urlaub') return may('hr.verwalten') && may('hr.zugang');   // HR-Aktionen verlangen auch den Modulzugang HR (Server: GR-103)
    if (v === 'gruppen' || v === 'vertreter' || v === 'versandarten') return may('stammdaten.sehen') || may('kunden.sehen');
    if (v === 'importe') return !!(window.WA && window.WA.importSichtbar && window.WA.importSichtbar());   // Importzentrale (admin-import.js)
    return !VIEW_PERM[v] || may(VIEW_PERM[v]);
  }
  /* Einzelrecht (Administrator: alle) – die verbindliche Prüfung macht der Server */
  const may = (p) => !!me && (me.role === 'admin' || (me.perms || []).includes(p));
  let ro = true;                                   // Nur-Ansicht (Entwurf bearbeiten)
  let roHist = true, roStock = true, roMaster = true; // Nur-Ansicht je Bereich
  let authMode = 'login';
  let loginPw = '';                                // nur für den Pflicht-Passwortwechsel direkt nach der Anmeldung
  let authCtx = null;                              // { prevUser, expired } während einer laufenden Anmeldung
  let authMethods = [];                            // zweiter Schritt: 'totp' und/oder 'passkey'
  function showAuth(mode) {
    authMode = mode;
    $('#screen-auth').hidden = false;
    if (mode !== 'expired' && !(authCtx && authCtx.expired)) $('#screen-editor').hidden = true;
    const setup = mode === 'setup', newpw = mode === 'newpw', code = mode === 'code', tf = mode === 'twofa', pk = mode === 'passkey';
    $('#auth-intro').textContent = setup
      ? 'Ersteinrichtung: Legen Sie den ersten Administrator-Zugang an (Passwort mindestens 10 Zeichen). Weitere Nutzer legen Sie danach unter „Nutzer“ an.'
      : newpw ? (me && me.mustChangeGrund === 'datenleck' ? `Hallo ${me.name}, Ihr bisheriges Passwort ist in bekannten Datenlecks aufgetaucht und gilt deshalb als unsicher. Bitte legen Sie jetzt ein neues Passwort fest.` : `Hallo ${me ? me.name : ''}, bitte legen Sie jetzt ein eigenes Passwort fest.`)
        : code ? 'Bitte den 6-stelligen Code aus Ihrer Authenticator-App eingeben – oder einen Ihrer Wiederherstellungscodes.'
          : pk ? 'Bitte bestätigen Sie die Anmeldung mit Ihrem Passkey – per Fingerabdruck, Gesicht oder PIN Ihres Geräts.'
          : tf ? `Hallo ${me ? me.name : ''}, für Ihren Zugang ist die Zwei-Faktor-Anmeldung vorgeschrieben. Bitte richten Sie sie jetzt ein.`
            : mode === 'expired' ? 'Ihre Sitzung ist abgelaufen. Bitte erneut anmelden – Ihre Änderungen bleiben erhalten.'
              : 'Bitte melden Sie sich mit Ihrem Benutzernamen an.';
    const hideUser = newpw || code || tf || pk;
    $('#au-user-wrap').hidden = hideUser;
    $('#au-user').required = !hideUser;
    $('#au-name-wrap').hidden = !setup;
    $('#pw1').closest('label').hidden = code || tf || pk;
    $('#pw1').required = !(code || tf || pk);
    $('#pw2-wrap').hidden = !(setup || newpw);
    $('#au-code-wrap').hidden = !code;
    $('#au-code').required = code;
    $('#auth-twofa').hidden = !tf;
    $('#auth-submit').hidden = tf;
    $('#pw1-lbl').textContent = newpw ? 'Neues Passwort' : 'Passwort';
    $('#pw1').autocomplete = setup || newpw ? 'new-password' : 'current-password';
    $('#auth-submit').textContent = setup ? 'Zugang anlegen' : newpw ? 'Passwort speichern' : code ? 'Bestätigen' : pk ? 'Mit Passkey bestätigen' : 'Anmelden';
    // Passkey: Anmeldung ohne Benutzername, statt des Codes oder statt der Authenticator-App einrichten
    $('#auth-passkey').hidden = !(PK_OK && (mode === 'login' || mode === 'expired' || tf || (code && authMethods.includes('passkey'))));
    $('#auth-passkey span').textContent = code ? 'Stattdessen Passkey verwenden' : tf ? 'Stattdessen Passkey einrichten' : 'Mit Passkey anmelden';
    $('#auth-err').textContent = '';
    $('#pw1').value = ''; $('#pw2').value = ''; $('#au-code').value = '';
    if (mode === 'expired' && me) $('#au-user').value = me.username;
    $('#screen-auth').classList.toggle('overlay', mode === 'expired' || !!(authCtx && authCtx.expired));
    if (tf) {
      // Einrichtung braucht das aktuelle Passwort (direkt nach der Anmeldung bekannt, nach dem Neuladen erneut abfragen)
      if (loginPw) renderTwofaSetup($('#auth-twofa'), () => finishLogin(), loginPw);
      else {
        $('#auth-twofa').innerHTML = `<div class="fld"><span>Aktuelles Passwort</span><input type="password" id="tf-pw-login" autocomplete="current-password"></div>
          <button type="button" class="btn primary wide" id="tf-pw-weiter">Weiter</button>`;
        const weiter = () => { const v = $('#tf-pw-login').value; if (!v) return; loginPw = v; renderTwofaSetup($('#auth-twofa'), () => finishLogin(), v); };
        $('#tf-pw-weiter').addEventListener('click', weiter);
        $('#tf-pw-login').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); weiter(); } });
      }
    }
    setTimeout(() => (code ? $('#au-code') : pk ? $('#auth-submit') : (newpw || $('#au-user').value) ? $('#pw1') : $('#au-user')).focus(), 30);
  }
  async function afterLogin(r, pw) {
    csrf = r.csrf;
    me = r.user;
    if (r.recoveryLeft != null) toast(`Mit Wiederherstellungscode angemeldet – noch ${r.recoveryLeft} Codes übrig. Bei Bedarf unter „Zwei-Faktor-Anmeldung“ neu einrichten.`, 8000);
    if (me.mustChange) { loginPw = pw; showAuth('newpw'); return; }
    if (me.needTwofa) { loginPw = pw; showAuth('twofa'); return; }   // nur bis zur Einrichtung des zweiten Faktors
    loginPw = '';   // nach erfolgreicher Anmeldung nicht im Speicher behalten
    await finishLogin();
  }
  async function finishLogin() {
    loginPw = '';
    const ctx = authCtx || {};
    authCtx = null;
    $('#screen-auth').classList.remove('overlay');
    if (ctx.expired && model && ctx.prevUser === me.id) { $('#screen-auth').hidden = true; $('#screen-editor').hidden = false; applyRole(); if (!ro) saveNow(); }
    else if (ctx.prevUser && ctx.prevUser !== me.id) location.replace(location.pathname);   // anderer Nutzer: ohne Daten des vorigen neu starten
    else await openEditor();
  }
  $('#auth-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (authMode === 'twofa') { $('#auth-twofa [data-tf="enable"]')?.click(); return; }
    if (authMode === 'passkey') { passkeyLogin(true); return; }
    const pw = $('#pw1').value;
    const err = $('#auth-err');
    err.textContent = '';
    if (authMode === 'setup' || authMode === 'newpw') {
      if (pw.length < 10) { err.textContent = 'Das Passwort muss mindestens 10 Zeichen lang sein.'; return; }
      if (pw !== $('#pw2').value) { err.textContent = 'Die beiden Passwörter stimmen nicht überein.'; return; }
    }
    $('#auth-submit').disabled = true;
    try {
      if (authMode === 'newpw') {
        const r = await api('change_password', { body: { current: loginPw, password: pw } });
        loginPw = '';
        me = r.user;
        toast('Passwort gespeichert.');
        if (me.needTwofa) showAuth('twofa'); else await finishLogin();
        return;
      }
      if (authMode === 'code') {
        const r = await api('login_2fa', { body: { code: $('#au-code').value.trim() } });
        await afterLogin(r, loginPw);
        return;
      }
      authCtx = { prevUser: me && me.id, expired: authMode === 'expired' };
      const r = await api(authMode === 'setup' ? 'setup' : 'login', { body: { username: $('#au-user').value.trim(), name: $('#au-name').value.trim(), password: pw } });
      if (r.need2fa) {
        loginPw = pw; authMethods = r.methods || ['totp']; showAuth(authMethods.includes('totp') ? 'code' : 'passkey');
        // Zugang gesperrt (z. B. nach fremden Fehlversuchen): mit Authenticator-App oder Passkey geht es trotzdem weiter
        if (r.gesperrtBis) $('#auth-intro').textContent = `Dieser Zugang ist wegen zu vieler Fehlversuche bis ${r.gesperrtBis} Uhr gesperrt. Mit dem Code aus Ihrer Authenticator-App (oder einem Wiederherstellungscode) können Sie sich trotzdem anmelden – mit Passkey über „Mit Passkey anmelden“ auf der Anmeldeseite. Sonst: bitte bis dahin warten oder einen Administrator bitten, den Zugang zu entsperren.`;
        return;
      }
      await afterLogin(r, pw);
    } catch (ex) {
      err.textContent = ex.message;
      if (authMode === 'code' && /Anmeldung ist abgelaufen|erneut anmelden/i.test(ex.message)) setTimeout(() => showAuth(authCtx && authCtx.expired ? 'expired' : 'login'), 1800);
    } finally {
      $('#auth-submit').disabled = false;
    }
  });

  /* Zwei-Faktor einrichten (Anmeldeschirm und Dialog) */
  async function renderTwofaSetup(host, onDone, password = '') {
    host.innerHTML = '<div class="loading"><div class="spinner"></div>Wird vorbereitet …</div>';
    let r;
    try { r = await api('twofa_begin', { body: { password } }); } catch (ex) {
      if (ex.status === 422 && host.id === 'auth-twofa') { loginPw = ''; showAuth('twofa'); $('#auth-err').textContent = ex.message; return; }   // falsches Passwort: erneut fragen
      host.innerHTML = `<div class="err-box">${esc(ex.message)}</div>`; return;
    }
    let svg = '';
    try { const q = window.qrcode(0, 'M'); q.addData(r.uri); q.make(); svg = q.createSvgTag({ cellSize: 4, margin: 2, scalable: true }); } catch { svg = ''; }
    host.innerHTML = `<div class="tf-setup">
        <ol class="tf-steps"><li>Authenticator-App auf dem Handy öffnen (z. B. Microsoft Authenticator, Google Authenticator oder 2FAS) und diesen QR-Code scannen.</li><li>Den 6-stelligen Code aus der App hier eingeben.</li></ol>
        <div class="tf-qr" aria-label="QR-Code für die Authenticator-App">${svg}</div>
        <details class="tf-manual"><summary>QR-Code lässt sich nicht scannen?</summary><p>In der App „Schlüssel manuell eingeben“ wählen und diesen Schlüssel eintragen:</p><code class="tf-secret">${esc(r.secret.replace(/(.{4})/g, '$1 ').trim())}</code></details>
        <label class="fld"><span>Code aus der App</span><input data-tf="code" inputmode="numeric" autocomplete="one-time-code" maxlength="7" placeholder="123456"></label>
        <p class="form-err" data-tf="err" role="alert"></p>
        <button type="button" class="btn primary wide" data-tf="enable">Bestätigen und einschalten</button>
      </div>`;
    const input = host.querySelector('[data-tf="code"]');
    setTimeout(() => input.focus(), 30);
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); host.querySelector('[data-tf="enable"]').click(); } });
    host.querySelector('[data-tf="enable"]').addEventListener('click', async (e) => {
      const btn = e.currentTarget, er = host.querySelector('[data-tf="err"]');
      er.textContent = '';
      btn.disabled = true;
      try {
        const res = await api('twofa_enable', { body: { code: input.value.trim() } });
        me = res.user;
        showRecovery(host, res.recovery, onDone);
      } catch (ex) { er.textContent = ex.message; btn.disabled = false; input.select(); }
    });
  }
  function showRecovery(host, codes, onDone) {
    const txt = `Wiederherstellungscodes – Wochenangebot ${company} (${me.username})\nJeder Code funktioniert genau einmal, falls das Handy nicht verfügbar ist.\n\n${codes.join('\n')}\n`;
    host.innerHTML = `<div class="tf-setup">
        <p class="tf-ok">${icon('check')} Zwei-Faktor-Anmeldung ist eingeschaltet.</p>
        <p class="hint" style="margin:0">Bewahren Sie diese <strong>Wiederherstellungscodes</strong> sicher auf (ausdrucken oder im Passwort-Manager). Jeder Code funktioniert einmal, falls Ihr Handy nicht verfügbar ist. Sie werden nur jetzt angezeigt.</p>
        <div class="tf-codes">${codes.map((c) => `<code>${esc(c)}</code>`).join('')}</div>
        <div class="row-actions" style="justify-content:flex-start"><button type="button" class="btn sm" data-tf="copy">${icon('copy', 'sm')}Kopieren</button><button type="button" class="btn sm" data-tf="dl">${icon('download', 'sm')}Als Datei speichern</button></div>
        <label class="check"><input type="checkbox" data-tf="ack"> Ich habe die Codes sicher aufbewahrt.</label>
        <button type="button" class="btn primary wide" data-tf="done" disabled>Weiter</button>
      </div>`;
    host.querySelector('[data-tf="ack"]').addEventListener('change', (e) => { host.querySelector('[data-tf="done"]').disabled = !e.target.checked; });
    host.querySelector('[data-tf="copy"]').addEventListener('click', async () => { try { await navigator.clipboard.writeText(txt); toast('Codes kopiert.'); } catch { toast('Kopieren nicht möglich – bitte als Datei speichern.'); } });
    host.querySelector('[data-tf="dl"]').addEventListener('click', () => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([txt], { type: 'text/plain;charset=utf-8' }));
      a.download = `Wiederherstellungscodes_${me.username}.txt`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    });
    host.querySelector('[data-tf="done"]').addEventListener('click', () => onDone());
  }
  /* Menü: eigene Zwei-Faktor-Anmeldung verwalten */
  function openTwofaDialog() {
    const d = $('#dlg-twofa');
    const head = `<div class="dlg-head"><div><h2 id="tf-title">Zwei-Faktor-Anmeldung</h2><p>Zusätzlich zum Passwort wird bei der Anmeldung ein Code aus einer Authenticator-App abgefragt.</p></div><button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>`;
    const done = () => { d.close(); toast('Zwei-Faktor-Anmeldung ist eingeschaltet.'); applyRole(); };
    if (!me.twofa) {
      $('#twofa-body').innerHTML = `${head}<div class="dlg-body" id="tf-host"><form id="tf-start"><label class="fld"><span>Aktuelles Passwort eingeben</span><input type="password" id="tf-pw0" autocomplete="current-password" required></label>
        <button type="submit" class="btn primary">Weiter</button></form></div>`;
      d.showModal();
      $('#tf-start').addEventListener('submit', (e) => { e.preventDefault(); renderTwofaSetup($('#tf-host'), done, $('#tf-pw0').value); });
      setTimeout(() => $('#tf-pw0').focus(), 30);
      return;
    }
    $('#twofa-body').innerHTML = `${head}<div class="dlg-body" id="tf-host">
        <p class="tf-ok">${icon('check')} Eingeschaltet für <strong>${esc(me.username)}</strong>.</p>
        ${me.twofaRequired ? `<p class="hint">Für Ihren Zugang ist die Zwei-Faktor-Anmeldung vorgeschrieben${me.passkeys ? ' – Ihre Passkeys erfüllen sie auch ohne Authenticator-App' : ''}.</p>` : ''}
        <div class="row-actions" style="justify-content:flex-start">
          <button type="button" class="btn" data-tfd="renew">Neu einrichten (neues Handy / neue Codes)</button>
          ${me.twofaRequired && !me.passkeys ? '' : '<button type="button" class="btn" data-tfd="off" style="color:var(--accent)">Ausschalten</button>'}
        </div>
        <div id="tf-off" hidden><label class="fld"><span>Aktuelles Passwort eingeben</span><input type="password" id="tf-pw" autocomplete="current-password"></label><p class="form-err" id="tf-err"></p><button type="button" class="btn primary" data-tfd="off-go">Ausschalten</button></div>
      </div>`;
    d.showModal();
  }
  $('#dlg-twofa').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-tfd]');
    if (!b) return;
    const a = b.dataset.tfd;
    if (a === 'renew' || a === 'off') {
      $('#tf-off').hidden = false;
      const go = $('#tf-off button');
      go.dataset.tfd = a === 'renew' ? 'renew-go' : 'off-go';
      go.textContent = a === 'renew' ? 'Neu einrichten' : 'Ausschalten';
      $('#tf-pw').focus();
    }
    if (a === 'renew-go') renderTwofaSetup($('#tf-host'), () => { $('#dlg-twofa').close(); toast('Zwei-Faktor-Anmeldung neu eingerichtet.'); }, $('#tf-pw').value);
    if (a === 'off-go') {
      try { const r = await api('twofa_disable', { body: { password: $('#tf-pw').value } }); me = r.user; $('#dlg-twofa').close(); toast('Zwei-Faktor-Anmeldung ausgeschaltet.'); }
      catch (ex) { $('#tf-err').textContent = ex.message; }
    }
  });

  /* ======================= Passkeys (WebAuthn) ======================= */
  const PK_OK = !!(window.PublicKeyCredential && navigator.credentials && navigator.credentials.create);
  const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const unb64u = (t) => Uint8Array.from(atob(t.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((t.length + 3) % 4)), (c) => c.charCodeAt(0));
  const pkIds = (l) => (l || []).map((c) => ({ ...c, id: unb64u(c.id) }));
  function pkError(ex) {
    if (ex && (ex.name === 'NotAllowedError' || ex.name === 'AbortError')) return 'Abgebrochen.';
    if (ex && ex.name === 'InvalidStateError') return 'Dieser Passkey ist auf diesem Gerät bereits eingerichtet.';
    if (ex && ex.name === 'SecurityError') return 'Passkeys sind unter dieser Adresse nicht möglich.';
    if (ex && ex.status !== undefined) return ex.message;
    return 'Der Passkey konnte nicht verwendet werden.';
  }
  /* Neuen Passkey einrichten (immer mit aktuellem Passwort) */
  async function passkeyRegister(password, name) {
    const o = (await api('passkey_begin', { body: { password } })).options;
    const cred = await navigator.credentials.create({ publicKey: { ...o, challenge: unb64u(o.challenge), user: { ...o.user, id: unb64u(o.user.id) }, excludeCredentials: pkIds(o.excludeCredentials) } });
    const r = cred.response;
    const res = await api('passkey_register', { body: { id: cred.id, clientDataJSON: b64u(r.clientDataJSON), attestationObject: b64u(r.attestationObject), transports: r.getTransports ? r.getTransports() : [], name } });
    me = res.user;
    return res;
  }
  /* Anmelden mit Passkey: ohne Benutzername oder (second) als zweiter Schritt nach dem Passwort */
  async function passkeyLogin(second) {
    const err = $('#auth-err'), btns = [$('#auth-submit'), $('#auth-passkey')];
    err.textContent = '';
    if (!PK_OK) { err.textContent = 'Dieser Browser unterstützt keine Passkeys.'; return; }
    btns.forEach((b) => { b.disabled = true; });
    try {
      if (!second) authCtx = { prevUser: me && me.id, expired: authMode === 'expired' };
      const o = (await api('passkey_login_begin', { body: { second } })).options;
      const cred = await navigator.credentials.get({ publicKey: { ...o, challenge: unb64u(o.challenge), allowCredentials: pkIds(o.allowCredentials) } });
      const r = cred.response;
      const res = await api('passkey_login', { body: { id: cred.id, clientDataJSON: b64u(r.clientDataJSON), authenticatorData: b64u(r.authenticatorData), signature: b64u(r.signature), userHandle: r.userHandle ? b64u(r.userHandle) : null } });
      await afterLogin(res, '');
    } catch (ex) {
      err.textContent = pkError(ex);
      if (second && /Anmeldung ist abgelaufen|erneut anmelden/i.test(ex.message || '')) setTimeout(() => showAuth(authCtx && authCtx.expired ? 'expired' : 'login'), 1800);
    } finally {
      btns.forEach((b) => { b.disabled = false; });
    }
  }
  $('#auth-passkey').addEventListener('click', async () => {
    if (authMode !== 'twofa') { passkeyLogin(authMode === 'code'); return; }
    const err = $('#auth-err'), b = $('#auth-passkey');
    err.textContent = ''; b.disabled = true;
    if (!loginPw) { err.textContent = 'Bitte zuerst oben das aktuelle Passwort eingeben und „Weiter“ wählen.'; b.disabled = false; return; }
    try { await passkeyRegister(loginPw, ''); toast('Passkey eingerichtet.'); await finishLogin(); } catch (ex) { err.textContent = pkError(ex); } finally { b.disabled = false; }
  });
  /* Menü: eigene Passkeys verwalten */
  let pkList = [], pkMax = 10, pkDel = null;
  const pkHead = `<div class="dlg-head"><div><h2 id="pk-title">Passkeys</h2><p>Anmelden ohne Passwort – mit Fingerabdruck, Gesichtserkennung oder der PIN Ihres Geräts. Ein Passkey gilt auch als zweiter Faktor.</p></div><button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>`;
  async function openPasskeyDialog() {
    $('#passkeys-body').innerHTML = `${pkHead}<div class="dlg-body"><div class="loading"><div class="spinner"></div>Wird geladen …</div></div>`;
    $('#dlg-passkeys').showModal();
    try { const r = await api('passkey_list'); pkList = r.passkeys; pkMax = r.max; pkDel = null; renderPasskeys(); }
    catch (ex) { $('#passkeys-body .dlg-body').innerHTML = `<div class="err-box">${esc(ex.message)}</div>`; }
  }
  function renderPasskeys() {
    const del = pkDel && pkList.find((p) => p.ref === pkDel);
    const full = pkList.length >= pkMax;
    const rows = pkList.map((p) => `<li class="pk-item${p.ref === pkDel ? ' sel' : ''}">
        <div class="pk-main"><input class="pk-name" data-pkname="${esc(p.ref)}" value="${esc(p.name)}" maxlength="60" aria-label="Name des Passkeys">
          <span class="sub">Hinzugefügt ${esc(dateTime(p.created))} · ${p.lastUsed ? 'zuletzt verwendet ' + esc(dateTime(p.lastUsed)) : 'noch nicht verwendet'}</span></div>
        <button type="button" class="btn sm ghost pk-del" data-pkdel="${esc(p.ref)}" aria-label="Passkey „${esc(p.name)}“ entfernen">${icon('trash', 'sm')}<span>Entfernen</span></button></li>`).join('');
    const addOff = !del && (full || !PK_OK);
    $('#passkeys-body').innerHTML = `${pkHead}<div class="dlg-body">
        ${pkList.length ? `<ul class="pk-list">${rows}</ul>` : '<p class="hint" style="margin:0">Noch kein Passkey eingerichtet.</p>'}
        <form class="pk-form" id="pk-form">
          <h3 class="pk-h">${del ? `Passkey „${esc(del.name)}“ entfernen` : 'Passkey hinzufügen'}</h3>
          ${del ? '' : !PK_OK ? '<p class="hint" style="margin:0">Dieser Browser unterstützt keine Passkeys.</p>' : full ? `<p class="hint" style="margin:0">Es sind höchstens ${pkMax} Passkeys möglich. Bitte zuerst einen entfernen.</p>`
            : '<label class="fld"><span>Name <small class="muted">(optional)</small></span><input name="name" maxlength="60" placeholder="z. B. Laptop Büro" autocomplete="off"></label>'}
          ${addOff ? '' : '<label class="fld"><span>Aktuelles Passwort</span><input name="password" type="password" autocomplete="current-password" required></label>'}
          <p class="form-err" id="pk-err" role="alert"></p>
          ${addOff ? '' : `<div class="pk-actions">${del ? '<button type="button" class="btn" data-pkcancel>Abbrechen</button>' : ''}<button type="submit" class="btn primary" id="pk-submit">${del ? 'Entfernen' : 'Passkey hinzufügen'}</button></div>`}
        </form></div>`;
  }
  $('#dlg-passkeys').addEventListener('click', (e) => {
    const d = e.target.closest('[data-pkdel]');
    if (d) { pkDel = d.dataset.pkdel; renderPasskeys(); $('#pk-form [name="password"]').focus(); return; }
    if (e.target.closest('[data-pkcancel]')) { pkDel = null; renderPasskeys(); }
  });
  $('#dlg-passkeys').addEventListener('change', async (e) => {
    const ref = e.target.dataset.pkname;
    if (!ref) return;
    const name = e.target.value.trim();
    const old = pkList.find((p) => p.ref === ref);
    if (!name) { e.target.value = old ? old.name : ''; return; }
    try { pkList = (await api('passkey_rename', { body: { ref, name } })).passkeys; toast('Name gespeichert.'); }
    catch (ex) { $('#pk-err').textContent = ex.message; }
  });
  $('#dlg-passkeys').addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.dataset.pkname) { e.preventDefault(); e.target.blur(); } });
  $('#dlg-passkeys').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target, err = $('#pk-err'), btn = $('#pk-submit'), d = $('#dlg-passkeys');
    const pwIn = $('[name="password"]', f), nameIn = $('[name="name"]', f);
    const password = pwIn ? pwIn.value : '';
    err.textContent = ''; btn.disabled = true; d.dataset.busy = '1';
    try {
      if (pkDel) {
        const name = (pkList.find((p) => p.ref === pkDel) || {}).name || '';
        const r = await api('passkey_delete', { body: { ref: pkDel, password } });
        me = r.user; pkList = r.passkeys; pkDel = null;
        toast(`Passkey „${name}“ entfernt.`);
      } else {
        const r = await passkeyRegister(password, nameIn ? nameIn.value.trim() : '');
        pkList = r.passkeys;
        toast('Passkey hinzugefügt.');
      }
      renderPasskeys();
    } catch (ex) {
      err.textContent = pkError(ex);
      btn.disabled = false;
      if (pwIn) { pwIn.value = ''; pwIn.focus(); }
    } finally { delete d.dataset.busy; }
  });

  /* Rolle auf die Oberfläche anwenden */
  function applyRole() {
    ro = !may('angebot.bearbeiten');
    roHist = !may('preisverlauf.bearbeiten'); roStock = !may('bestand.importieren'); roMaster = !may('stammdaten.bearbeiten');
    document.body.classList.toggle('ro', ro);
    document.body.classList.toggle('ro-hist', roHist);   // Preisverlauf hochladen/löschen hängt am eigenen Recht, nicht am Entwurfsrecht
    document.body.classList.toggle('is-admin', can('admin'));
    for (const v of VIEWS) $('#vt-' + v).hidden = !viewAllowed(v);
    const kopf = (me && BEREICH_KOPF[bereich()]) || '';
    document.body.classList.toggle('bereich-verwaltung', !!kopf);   // keine Angebotsaktionen in der Kopfzeile
    document.body.classList.toggle('bereich-bestand', bereich() === 'bestand.intern');
    document.body.classList.toggle('bereich-import', bereich() === 'verwaltung.import');   // eine Ansicht: ohne Seitenleiste
    $('#topbar h1').textContent = kopf || 'Eingabebereich';
    document.title = kopf ? kopf + ' · STAFL' : 'Wochenangebot · Eingabebereich';
    /* Rückweg zum Dashboard nur unter der zentralen Anmeldung; die Adresse kommt vom Server (nur https) */
    const dash = me && me.zentral && /^https:\/\/[^/\s"'<>]+\/[^\s"'<>]*$/.test(me.dashboard || '') ? me.dashboard : '';
    $('#btn-dashboard').hidden = !dash;
    if (dash) $('#btn-dashboard').href = dash;
    $('#side-admin').hidden = !['importe', 'auswertung', 'mail', 'users', 'rollen', 'urlaub', 'log'].some(viewAllowed);
    $('#side-stamm').hidden = !['master', 'vkgruppen', 'kategorien', 'angebote', 'kunden', 'gruppen', 'vertreter', 'versandarten', 'lieferanten', 'abteilungen'].some(viewAllowed);
    $('#menu-user').innerHTML = me ? `<strong>${esc(me.name)}</strong><span>${esc(me.username)} · ${esc(me.rollenName || ROLE_LABEL[me.role] || '')}</span>` : '';
    if (!viewAllowed(currentView)) setView(VIEWS.find(viewAllowed) || 'edit');
  }
  /* Nur-Ansicht: Eingabefelder sperren (Suche/Filter bleiben bedienbar) */
  function lockInputs(root) {
    if (!ro || !root) return;
    for (const el of root.querySelectorAll('input, select, textarea')) {
      if (el.closest('.ed-toolbar') || el.closest('.keep-enabled')) continue;
      el.disabled = true;
    }
  }

  /* ======================= Editor laden ======================= */
  function emptyModel() {
    const d = new Date();
    const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    const day = t.getUTCDay() || 7;
    t.setUTCDate(t.getUTCDate() + 4 - day);
    const y = t.getUTCFullYear();
    const week = Math.ceil(((t - Date.UTC(y, 0, 1)) / 86400000 + 1) / 7);
    return { meta: { week, year: y, notice: 'Freibleibendes Angebot' }, sections: [], groups: [], items: [] };
  }
  function strip(m) {
    const c = clone(m);
    delete c.savedAt; delete c.savedBy; delete c.publishedAt; delete c.rev; delete c.issues;
    c.items.forEach((i) => { i.altPrices = i.altPrices || []; });
    return c;
  }
  /* ======================= Angebotskategorien (Stammdaten der Verwaltung, Inhaber 05.11.2026) =======================
     Sind Kategorien angelegt, bestimmen sie den Aufbau aller Angebote: Reihenfolge der Kategorien, darin der VK-Gruppen;
     Abschnitt einer Angebotsgruppe = Kategorie ihrer VK-Gruppe (OfferCore.nachKategorien, bei jeder Änderung). Ohne
     Kategorien bleibt die Reihenfolge von Hand wie bisher. Gepflegt werden sie unter Verwaltung → Angebotskategorien
     (app/module/verwaltung/angebotskategorien.js), gelesen über die Aktion „angebotskategorien“. */
  let kategorien = null, kategorienVk = [], kategorienOhne = new Set();
  const kategorienAktiv = () => !!(kategorien && kategorien.length);
  const vkVonArtikel = (code) => { const e = masterOf(code); return (e && e.vkGruppe) || (awDaten && awDaten.vkVon.get(S.normCode(code))) || ''; };
  function nachKategorienOrdnen() {
    // Stammdaten nicht geladen und die VK-Gruppe einer Gruppe noch nicht gemerkt: nicht ordnen, sonst fiele sie aus ihrer Kategorie
    const unbekannt = !master && !awDaten && !!model && model.groups.some((g) => !g.vk);
    if (ro || !model || !kategorienAktiv() || unbekannt) { kategorienOhne = new Set(); return false; }
    const r = C.nachKategorien(model, kategorien, vkVonArtikel);
    kategorienOhne = new Set(r.ohne);
    return r.changed;
  }
  /* Kategorien holen und den Entwurf danach ordnen; Rückgabe: ob der Entwurf neu geordnet wurde (still: ohne Hinweis) */
  async function kategorienLaden(opts = {}) {
    let r;
    try { r = await api('angebotskategorien'); } catch { return false; }   // ohne Recht oder bei Fehler: Reihenfolge bleibt von Hand
    const warAktiv = kategorienAktiv();
    kategorien = Array.isArray(r.kategorien) ? r.kategorien : [];
    kategorienVk = Array.isArray(r.vk) ? r.vk : [];
    if (ro || !model) return false;
    if (kategorienAktiv() && !master) await ladeArtikelwahl().catch(() => {});   // ohne Recht auf die Stammdaten: VK-Gruppen der Artikel aus der Artikelauswahl
    if (nachKategorienOrdnen()) {
      if (!saveNote) saveNote = { type: 'kategorien' };
      changed({ render: true });
      if (!opts.still) toast('Angebot nach den Angebotskategorien geordnet (Stammdaten). Zum Übernehmen veröffentlichen.', 6000);
      return true;
    }
    // Gruppenköpfe nur neu zeichnen, wenn Kategorien gelten oder galten (Auswahl der VK-Gruppe statt „Bereich“) – sonst
    // ändert sich nichts, und ein Neuzeichnen bei jedem Öffnen kostete Zeit (Gruppen mit content-visibility: auto)
    if (currentView === 'edit' && (warAktiv || kategorienAktiv())) renderGroups();
    return false;
  }
  /* VK-Gruppe einer Angebotsgruppe wählen (Gruppenkopf, nur mit Angebotskategorien): Nummer · Name → Kategorie */
  function vkOptionen(cur) {
    const katVon = new Map();
    for (const k of kategorien || []) for (const v of k.vk || []) katVon.set(String(v), k.name);
    const liste = kategorienVk.slice();
    if (cur && !liste.some((x) => x.nr === cur)) liste.push({ nr: cur, name: '' });
    liste.sort((a, b) => a.nr.localeCompare(b.nr, 'de', { numeric: true }));
    return '<option value="">VK-Gruppe wählen …</option>' + liste.map((x) => `<option value="${esc(x.nr)}"${x.nr === cur ? ' selected' : ''}>${esc(x.nr)}${x.name ? ' · ' + esc(x.name) : ''}${katVon.has(x.nr) ? ' → ' + esc(katVon.get(x.nr)) : ' (ohne Kategorie)'}</option>`).join('');
  }
  /* Vorschlag für die Stammdaten-Ansicht (Schnittstelle W.angebot): heutige Abschnitte des Angebots als Kategorien in ihrer
     Reihenfolge, darin die VK-Gruppen der Gruppen bzw. ihrer Artikel in der Reihenfolge des Angebots; jede VK-Gruppe nur einmal. */
  function kategorienVorschlag() {
    if (!model || !model.groups.length) return null;
    const out = [], byName = new Map(), vergeben = new Set();
    for (const g of model.groups) {
      const sec = C.clean(g.section || '');
      if (!sec) continue;
      let k = byName.get(sec.toLowerCase());
      if (!k) { k = { name: sec, vk: [] }; byName.set(sec.toLowerCase(), k); out.push(k); }
      const vks = g.vk ? [String(g.vk)] : [];
      for (const it of model.items) if (it.groupId === g.id && it.code) { const v = String(vkVonArtikel(it.code) || ''); if (v && !vks.includes(v)) vks.push(v); }
      for (const v of vks) if (!vergeben.has(v)) { vergeben.add(v); k.vk.push(v); }
    }
    return out;
  }

  /* Merkmale vereinheitlichen: Herkunft als Kürzel, unbekannter Zustand aus „frisch“ in der Bezeichnung – die Bezeichnung bleibt unverändert */
  function normalizeNames(m) {
    const gb = new Map(m.groups.map((g) => [g.id, g]));
    let n = 0;
    for (const it of m.items) if (C.normalizeItem(it, gb.get(it.groupId))) n++;
    return n;
  }
  /* Wartung des Eingabebereichs: Mitarbeiter ohne Administratorrechte sehen nur den Wartungshinweis (der Server weist
     ihre Aktionen mit 503 ab, lib/module.php); Administratoren arbeiten weiter und sehen einen Hinweis. */
  let wartungEingabe = null;
  function showEingabeWartung(w) {
    $('#ew-text').textContent = w.error || w.message || 'Der Eingabebereich wird gerade gewartet. Bitte versuchen Sie es später erneut.';
    const bis = w.until ? new Date(w.until).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';
    $('#ew-bis').hidden = !bis; $('#ew-bis').textContent = bis ? `Voraussichtlich wieder verfügbar ab ${bis} Uhr.` : '';
    $('#screen-editor').hidden = true; $('#screen-auth').hidden = true; $('#screen-wartung').hidden = false;
  }
  document.addEventListener('click', async (e) => {
    if (e.target.closest('#ew-retry')) location.reload();
    if (e.target.closest('#ew-logout')) { try { await api('logout', { body: {} }); } catch { /* ignore */ } location.reload(); }
  });

  /* Wartungsmodus: Hinweis für alle Mitarbeiter oben im Eingabebereich. Verwaltet werden Wartung, Module und Freigaben seit
     27.10.2026 im Modul Sicherheit, Reiter System (vorher Verwaltung → System; die alte Adresse #sec leitet dorthin). */
  const SICHERHEIT_SYSTEM = (/(^|\.)dashboard-stafl\.de$/.test(location.hostname) ? 'https://sicherheit.dashboard-stafl.de/module/sicherheit/' : '../module/sicherheit/') + '#system';
  /* Importzentrale (Artikelpreise, Stammdaten, …): auf der zentralen Anmeldung unter verwaltung…/import/, sonst Ansicht „importe“ */
  const IMPORTZENTRALE = /(^|\.)dashboard-stafl\.de$/.test(location.hostname) ? 'https://verwaltung.dashboard-stafl.de/import/' : '?ansicht=importe';
  let wartungSt = null;
  const wartungBis = (w) => (w && w.until ? ` · voraussichtlich bis ${new Date(w.until).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })} Uhr` : '');
  function renderWartungBanner() {
    const b = $('#adm-wartung');
    if (!b) return;
    const ew = wartungEingabe && !wartungEingabe.geplant;
    b.hidden = !wartungSt && !ew;
    const teile = [];
    if (ew) teile.push(`<strong>Eingabebereich in Wartung</strong> – nur Administratoren können gerade arbeiten${esc(wartungBis(wartungEingabe))}.`);
    if (wartungSt) teile.push(`<strong>Wartungsmodus aktiv</strong> – Kunden sehen auf der Angebotsseite nur einen Wartungshinweis${esc(wartungBis(wartungSt))}.`);
    if (!b.hidden) b.innerHTML = `${icon('info', 'sm')}<span>${teile.join('<br>')}</span>${can('admin') ? `<a class="btn sm" data-wartung="goto" href="${esc(SICHERHEIT_SYSTEM)}">Verwalten</a>` : ''}`;
  }
  async function refreshWartung() {
    try {
      const st = await api('status');
      wartungSt = st.wartung || null; wartungEingabe = st.wartungEingabe || null;
      if (st.eingabeGesperrt) showEingabeWartung({ error: (st.wartungEingabe && st.wartungEingabe.message) || '', until: st.wartungEingabe && st.wartungEingabe.until });
    } catch { /* Hinweis später */ }
    renderWartungBanner();
  }

  async function openEditor() {
    // Erst wenn alle Skripte geladen sind: Ansichten der übrigen Skripte (z. B. Importzentrale, admin-import.js) melden sich
    // beim Laden an – kam die Antwort des Servers schneller, fehlten sie bei Rechten und Startansicht (Befund CI 05.11.2026:
    // …/import/ nach erstmaliger Anmeldung landete im Angebot statt in der Importzentrale)
    await seiteGeladen();
    if (window.STAFL_THEME && me) window.STAFL_THEME.konto(me, csrf, '../api/');   // Hell/Dunkel am Konto (theme.js) – gilt auf jedem Host
    if (me && me.modulzugang === false) { zeigeKeinZugang(me.modulName || ''); return; }   // Rolle ohne Zugang zu diesem Bereich
    refreshWartung();
    // Entwurf und Kundenpreise nur mit Modulzugang Angebot (Server: require_modulzugang) – sonst leerer Stand, kein Abgleich
    const mitAngebot = may('angebot.zugang');
    const d = mitAngebot ? await api('draft') : { published: null, draft: null, revision: 0 };
    published = d.published ? strip(d.published) : null;
    pubStand = d.published ? d.published.publishedAt || null : null;
    model = d.draft ? strip(d.draft) : published ? clone(published) : emptyModel();
    base = clone(model);
    revision = d.revision || 0;
    savedAt = d.draftSavedAt;
    $('#screen-editor').hidden = false;
    $('#screen-auth').hidden = true;
    undoStack = [];
    invalid.clear();
    applyRole();
    await loadOffers().catch(() => {});
    renderAll();
    setSaveState(d.draft ? 'saved' : 'clean');
    loadAux();
    if (ro) loadMaster().catch(() => {});
    if (!ro) {
      const n = normalizeNames(model);
      if (n) { saveNote = { type: 'cleanup', count: n }; changed({ render: true }); toast(`${plural(n, 'Artikel', 'Artikel')} vereinheitlicht (Herkunft als Kürzel, Zustand „frisch“). Zum Übernehmen veröffentlichen.`, 7000); }
      loadMaster().then(() => migrateMaster()).catch(() => {}).then(() => kategorienLaden());   // VK-Gruppen der Artikel aus den Stammdaten
    }
    const start = startAnsicht();
    if (start) currentView = start;
    if (currentView !== 'edit') setView(currentView);
    if (mitAngebot) startSync();
  }

  /* ======================= Speichern ======================= */
  let saveTimer = null, saving = false, queued = false, saveError = null;
  function setSaveState(st, msg) { lastSaveState = [st, msg]; if (maus && !auswahl) nachKlick('stand', renderSaveState); else renderSaveState(); }
  function renderSaveState() {
    const [st, msg] = lastSaveState;
    const el = $('#save-state');
    el.className = 'save-state ' + st;
    const hasChanges = !!diff && !!model && pendingCount() > 0;   // dieselbe Zählung wie die Zahl in der Statuszeile (auch Angebotspreise, Empfehlungen, Werbung, Aufbau)
    let text;
    if (ro) text = `${icon('lock', 'sm')} Nur Ansicht – ${hasChanges ? 'Entwurf mit unveröffentlichten Änderungen' : 'keine offenen Änderungen'}`;
    else if (st === 'pending' || st === 'saving') text = 'Speichert …';
    else if (st === 'error') text = `Nicht gespeichert: ${esc(msg || saveError || '')} <button type="button" class="link-btn" data-act="retry-save">Erneut versuchen</button>`;
    else if (!hasChanges && !published) text = 'Noch nichts veröffentlicht';
    else if (!hasChanges) text = 'Keine Änderungen gegenüber der veröffentlichten Fassung' + (zumVersand('Zum Versand') ? ' · ' + zumVersand('Zum Versand') : '');
    else text = `Entwurf gespeichert${savedAt ? ' · ' + timeOnly(savedAt) + ' Uhr' : ''} · ${offenHTML()}`;
    el.innerHTML = `<span class="dot"></span><span>${text}</span>${editorsHTML()}`;
  }
  /* Veröffentlichen und Versand liegen seit 13.11.2026 im Modul Versand (app/module/versand/). Im Eingabebereich steht nur noch
     die Zahl der unveröffentlichten Änderungen; wer Zugang zum Versand hat, kommt von hier dorthin.
     AENDERUNGSLISTE_IM_ANGEBOT = true macht die Zahl wieder zum Knopf, der die Liste der Änderungen mit „Rückgängig“ je Zeile
     öffnet (openPublish, ohne „Jetzt veröffentlichen“) – vom Inhaber am 13.11.2026 nicht gewählt, deshalb aus. */
  const AENDERUNGSLISTE_IM_ANGEBOT = false;
  const VERSAND = /(^|\.)dashboard-stafl\.de$/.test(location.hostname) ? 'https://versand.dashboard-stafl.de/' : '../module/versand/';
  const zumVersand = (text) => (may('versand.zugang') ? `<a class="link-btn zum-versand" href="${VERSAND}" title="Veröffentlichen und an Kunden senden: im Modul Versand">${text} →</a>` : '');
  function offenHTML() {
    const n = pendingCount();
    const zahl = !published ? 'noch nicht veröffentlicht' : `${plural(n, 'Änderung', 'Änderungen')} nicht veröffentlicht`;
    const info = AENDERUNGSLISTE_IM_ANGEBOT && published && !ro ? `<button type="button" class="link-btn" id="offen-liste" title="${esc(offenHinweis || 'Liste der Änderungen ansehen')}">${zahl}</button>` : `<strong id="offen-zahl"${offenHinweis ? ` title="${esc(offenHinweis)}"` : ''}>${zahl}</strong>`;
    const link = zumVersand('Zum Versand');
    return info + (link ? ' · ' + link : '');
  }
  let lastSaveState = ['clean'];   // maßgeblich – die Statuszeile zeigt ihn beim Klicken erst nach dem Loslassen
  function editorsHTML() {
    if (!editors.length) return '';
    const names = editors.map((e) => e.name).filter(Boolean);
    const shown = names.slice(0, 3).join(', ') + (names.length > 3 ? ` und ${names.length - 3} weitere` : '');
    return `<span class="editors" title="Ebenfalls gerade im Eingabebereich: ${esc(names.join(', '))}">${icon('users', 'sm')}Auch hier: ${esc(shown)}</span>`;
  }
  function changed(opts = {}) {
    if (ro) return;
    stellenErgaenzen();   // vor dem Umordnen der gemeinsamen Stelle: neu aufgenommene Artikel bekommen ihre Stelle
    if (nachKategorienOrdnen()) opts = { ...opts, render: true };   // Aufbau nach Angebotskategorien (falls angelegt)
    werbungBereinigen();
    gruppenBereinigen();
    diff = C.diffOffers(published, model);
    if (opts.render) nachKlick('gruppen', renderGroups); else if (opts.row) nachKlick('zeile ' + opts.row, () => updateRow(opts.row));
    nachKlick('leisten', () => { renderMhd(); renderOfferBar(); });
    if (prevKey !== `${model.meta.year}-${model.meta.week}`) loadPrev().then(refreshAux, () => {});
    renderChanges();
    renderMetaInfo();
    updatePublishBtn();
    setSaveState('pending');
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveNow, 700);
  }
  let saveNote = null;       // Hinweis für das Protokoll (Version geladen, Stammdaten angewendet)
  async function saveNow() {
    clearTimeout(saveTimer);
    if (ro || !model) return;
    if (saving) { queued = true; return; }
    saving = true;
    setSaveState('saving');
    const note = saveNote;
    const sent = clone(model);
    try {
      const r = await api('save_draft', { body: { model: sent, revision, note } });
      if (saveNote === note) saveNote = null;
      revision = r.revision;
      base = sent;
      savedAt = r.savedAt;
      saveError = null;
      conflictTries = 0;
      setSaveState(C.sameModel(base, model) ? 'saved' : 'pending');
      if (!C.sameModel(base, model) && !queued) { clearTimeout(saveTimer); saveTimer = setTimeout(saveNow, 700); }   // während des Speicherns geändert (z. B. ergänzte Stellen): nachspeichern
      if (pendingRemote) renderRemote();
    } catch (e) {
      if (e.status === 409 && conflictTries < 3) {
        // Jemand anderes hat inzwischen gespeichert: dessen Stand übernehmen, eigene Änderungen darauf anwenden, erneut speichern
        conflictTries++;
        try { await pullRemote(); queued = true; } catch (e2) { saveError = e2.message; setSaveState('error', e2.message); }
      } else {
        saveError = e.message;
        if (e.status !== 401) setSaveState('error', e.message);
      }
    } finally {
      saving = false;
      if (queued) { queued = false; saveNow(); }
    }
  }
  const unsaved = () => saving || saveTimer && lastSaveState[0] === 'pending' || !!saveError;
  /* Entwurf sicher gespeichert – oder Fehler (Export für WinAB: nie einen älteren Stand als „Entwurf“ ausgeben). Anders als
     saveNow() wartet es auf ein laufendes Speichern und meldet Scheitern; die letzte Eingabe im Feld zählt mit. */
  async function entwurfGespeichert() {
    const a = document.activeElement;
    if (a && a.matches && a.matches('.in')) a.dispatchEvent(new Event('change', { bubbles: true }));
    for (let i = 0; i < 3 && unsaved(); i++) {
      await saveNow();
      while (saving) await new Promise((r) => setTimeout(r, 100));   // auch ein danach angestoßenes Speichern (queued)
    }
    if (unsaved()) throw new Error(`Der Entwurf ist nicht gespeichert${saveError ? ` (${saveError})` : ''} – bitte im Angebot prüfen und erneut versuchen.`);
    return revision;
  }
  let conflictTries = 0;

  /* ======================= Gemeinsames Bearbeiten =======================
     Alle paar Sekunden: Stand des Entwurfs abfragen. Haben andere gespeichert, werden deren Änderungen
     übernommen und mit den eigenen zusammengeführt (je Feld, je Artikel, je Kundenpreis). */
  let syncTimer = null, pendingRemote = null, pulling = false, pullPromise = null;
  const savePending = () => saving || queued || lastSaveState[0] === 'pending';
  function startSync() {
    clearInterval(syncTimer);
    syncTimer = setInterval(syncTick, 8000);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) syncTick(); });
  async function syncTick() {
    if (!model || !csrf || document.hidden || $('#screen-editor').hidden || !$('#screen-auth').hidden) return;
    if (pendingRemote) renderRemote();
    let d;
    try { d = await api('draft_ping', { body: {} }); } catch { return; }
    const ed = d.editors || [];
    if (JSON.stringify(ed) !== JSON.stringify(editors)) { editors = ed; setSaveState(...lastSaveState); }
    if ((d.offersRev || 0) !== offersRev) { try { await loadOffers(); renderOfferBar(); renderRemote([]); } catch { /* später */ } }
    if (d.revision !== revision && !savePending() && !pulling) pullRemote().catch(() => {});
  }
  /* Laufenden Abgleich abwarten und danach frisch holen – wer gerade einen Konflikt auflöst,
     braucht den Stand nach der fremden Speicherung, nicht den eines älteren Abrufs. */
  async function pullRemote() {
    while (pullPromise) { try { await pullPromise; } catch { /* weiter mit frischem Abruf */ } }
    pulling = true;
    pullPromise = pullOnce();
    try { return await pullPromise; } finally { pullPromise = null; pulling = false; }
  }
  async function pullOnce() {
    {
      const d = await api('draft', { query: '&bg=1' });
      const theirs = d.draft ? strip(d.draft) : d.published ? strip(d.published) : emptyModel();
      if (!ro) stellenErgaenzen(theirs);   // wie base: ergänzte Stellen sind keine eigene Änderung
      published = d.published ? strip(d.published) : null;
      // neu veröffentlicht (im Modul Versand oder in einem anderen Fenster): Preisverlauf beim nächsten Öffnen neu laden
      const stand = d.published ? d.published.publishedAt || null : null;
      if (stand !== pubStand) { pubStand = stand; hist = null; }
      const r = C.mergeModels(base, model, theirs);
      base = theirs;
      revision = d.revision || 0;
      savedAt = d.draftSavedAt;
      if (r.changed) {
        model = r.model;
        for (const id of r.removed) invalid.delete(id);
        undoStack = []; $('#btn-undo').disabled = true;
      }
      renderRemote(r.remoteItems);
      const who = d.draftSavedBy || 'Jemand anderes';
      if (r.conflicts.length) {
        const c = r.conflicts[0];
        toast(c.field === 'deleted'
          ? `„${c.name}“ wurde ${c.by === 'mine' ? 'von Ihnen' : 'von ' + who} gelöscht – die Änderung daran entfällt.`
          : `${who} hat „${c.name}“ ebenfalls geändert – Ihre Eingabe gilt${r.conflicts.length > 1 ? ` (${r.conflicts.length} Felder)` : ''}.`, 7000);
      } else if (r.changed) {
        toast(`Änderungen von ${who} übernommen.`);
      }
      if (!ro && !C.sameModel(base, model)) {
        setSaveState('pending');
        clearTimeout(saveTimer);
        saveTimer = setTimeout(saveNow, 700);
      } else if (!saving) setSaveState(d.draft ? 'saved' : 'clean');
      return r;
    }
  }
  /* Neu zeichnen, ohne eine angefangene Eingabe zu zerstören */
  function editingNow() {
    const a = document.activeElement;
    if ($('dialog[open]')) return true;
    return !!(a && a.closest && a.closest('#screen-editor') && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.value !== a.defaultValue);
  }
  function renderRemote(ids) {
    if (ids) pendingRemote = [...new Set([...(pendingRemote || []), ...ids])];
    if (!pendingRemote || editingNow()) return;
    if (maus) { nachKlick('fremd', renderRemote); return; }
    const hit = pendingRemote;
    pendingRemote = null;
    mitFokus(() => {
      renderMeta();
      diff = C.diffOffers(published, model);
      renderOfferBar();
      renderGroups();
      renderMhd();
      renderChanges();
      updatePublishBtn();
    });
    for (const id of hit) {
      const row = $(`tr[data-id="${CSS.escape(id)}"]`);
      if (row) { row.classList.add('remote-hit'); setTimeout(() => row.classList.remove('remote-hit'), 2600); }
    }
  }
  document.addEventListener('focusout', () => setTimeout(() => { if (pendingRemote) renderRemote(); }, 60));
  document.addEventListener('close', () => setTimeout(() => { if (pendingRemote) renderRemote(); }, 0), true);
  window.addEventListener('beforeunload', (e) => { if (model && unsaved()) { e.preventDefault(); e.returnValue = ''; } });

  /* ---------- Rückgängig ---------- */
  function pushUndo() {
    undoStack.push(JSON.stringify(model));
    if (undoStack.length > 50) undoStack.shift();
    $('#btn-undo').disabled = false;
  }
  function undo() {
    if (ro || !undoStack.length) return;
    model = JSON.parse(undoStack.pop());
    invalid.clear();
    $('#btn-undo').disabled = !undoStack.length;
    renderMeta();
    changed({ render: true });
    toast('Letzte Änderung rückgängig gemacht.');
  }

  /* ======================= Darstellung ======================= */
  const gById = (id) => model.groups.find((g) => g.id === id);
  const iById = (id) => model.items.find((i) => i.id === id);
  function metaChanged() {
    if (!published) return false;
    const a = published.meta, b = model.meta;
    return a.week !== b.week || a.year !== b.year || (a.notice || '') !== (b.notice || '');
  }

  function renderAll() {
    $$('[data-company]').forEach((el) => { el.textContent = company; el.hidden = !company; });
    renderMeta();
    diff = C.diffOffers(published, model);
    renderOfferBar();
    renderGroups();
    renderMhd();
    renderChanges();
    updatePublishBtn();
  }

  function renderMeta() {
    $('#m-week').value = model.meta.week ?? '';
    $('#m-year').value = model.meta.year ?? '';
    $('#m-notice').value = model.meta.notice || '';
    for (const id of ['#m-week', '#m-year', '#m-notice']) $(id).disabled = ro;
    renderMetaInfo();
  }
  function renderMetaInfo() {
    const m = model.meta;
    let txt = '';
    if (m.week && m.year && m.week >= 1 && m.week <= 53) {
      const r = C.isoWeekRange(m.week, m.year);
      txt = `Angebotswoche: <strong>Mo ${dm(r.start)} – So ${dmy(r.end)}</strong>`;
    } else txt = '<span style="color:var(--accent)">Bitte Kalenderwoche und Jahr angeben.</span>';
    if (published && published.meta.week) txt += ` · Veröffentlicht ist KW ${esc(published.meta.week)}/${esc(published.meta.year)}`;
    $('#m-info').innerHTML = txt;
    // Datalists
    const origins = new Set(C.ORIGIN_CODES);
    model.items.forEach((i) => { if (i.origin) origins.add(i.origin); });
    $('#dl-origins').innerHTML = [...origins].map((o) => `<option value="${esc(o)}">`).join('');
    const secs = [...new Set(model.groups.map((g) => g.section).filter(Boolean))];
    $('#dl-sections').innerHTML = secs.map((s) => `<option value="${esc(s)}">`).join('');
  }

  /* Unveröffentlichte Änderungen: Zahl am Knopf „Veröffentlichen“, Aufstellung als Hinweis beim Darüberfahren
     (die Leiste über dem Editor entfällt; die Einzelheiten zeigt der Dialog „Veröffentlichen“) */
  /* Unveröffentlichte Änderungen: die Zahl steht in der Statuszeile (offenHTML), die Aufstellung als Hinweis beim Darüberfahren;
     die Einzelheiten zeigt das Modul Versand */
  let offenHinweis = '';
  function renderChanges() {
    if (!model || !published) { offenHinweis = ''; return; }
    const vAll = vChanges(), sc = sChanges();
    const vh = vAll.filter((c) => c.offer === OSTD), vc = vAll.filter((c) => c.offer !== OSTD);
    const parts = [];
    if (metaChanged()) parts.push('Kopfdaten geändert');
    if (diff.priceChanged.length) parts.push(`${diff.priceChanged.length} Preis${diff.priceChanged.length === 1 ? '' : 'e'} geändert`);
    if (diff.added.length) parts.push(`${diff.added.length} neu`);
    if (diff.changed.length) parts.push(`${diff.changed.length} bearbeitet`);
    if (diff.removed.length) parts.push(`${diff.removed.length} entfernt`);
    if (vc.length) parts.push(`${vc.length} Angebotspreis${vc.length === 1 ? '' : 'e'} geändert`);
    if (vh.length) parts.push(`${vh.length} im Wochenangebot hinzugefügt/entfernt`);
    if (sc.length) parts.push(`${sc.length} Empfehlung${sc.length === 1 ? '' : 'en'} geändert`);
    if (wChanges().length) parts.push('Werbung geändert');
    if (aufbauGeaendert()) parts.push('Aufbau geändert');
    offenHinweis = parts.length ? 'Unveröffentlichte Änderungen: ' + parts.join(' · ') : '';
  }
  // diff ist nur ein Zwischenspeicher von diffOffers(published, model) – fehlt er noch (z. B. Importzentrale vor dem ersten
  // Zeichnen des Editors), hier berechnen statt abzubrechen
  const pendingCount = () => (!model ? 0 : !published ? model.items.length : (diff = diff || C.diffOffers(published, model)).added.length + diff.removed.length + diff.priceChanged.length + diff.changed.length + vChanges().length + sChanges().length + wChanges().length + (metaChanged() ? 1 : 0) + (aufbauGeaendert() ? 1 : 0));
  /* früher Zahl am Knopf „Veröffentlichen“: jetzt die Zahl in der Statuszeile (nur wenn dort gerade der gespeicherte Stand steht) */
  function updatePublishBtn() {
    if (lastSaveState[0] === 'saved' || lastSaveState[0] === 'clean') setSaveState(lastSaveState[0], lastSaveState[1]);
  }

  const CAT_OPTS = (sel) => C.CATEGORY_ORDER.map((c) => `<option${c === sel ? ' selected' : ''}>${esc(c)}</option>`).join('');
  const COND_OPTS = (sel) => C.CONDITIONS.map((c) => `<option value="${c}"${c === sel ? ' selected' : ''}>${esc(C.CONDITION_LABELS[c])}</option>`).join('');

  function rowState(it) {
    if (diff.added.includes(it.id)) return 'is-new';
    if (sChanges().some((c) => c.id === it.id)) return 'is-price';
    if (curOffer !== OSTD) {
      if (vChanges().some((c) => c.id === it.id && c.offer === curOffer)) return 'is-price';
      const d = offerDef(curOffer);
      if (diff.priceChanged.includes(it.id) && !(it.variants && it.variants[curOffer]) && !(d && d.fallback === 'hidden')) return 'is-price';
      return diff.changed.includes(it.id) ? 'is-edit' : '';
    }
    if (diff.priceChanged.includes(it.id)) return 'is-price';
    if (diff.changed.includes(it.id) || vChanges().some((c) => c.id === it.id && c.offer === OSTD)) return 'is-edit';
    return '';
  }
  function matchesFilter(it) {
    if (onlyChanges && !rowState(it)) return false;
    if (!filterQ) return true;
    return SU.findet(filterQ, it.code, it.name, Object.values(it.namen || {}), it.origin, it.category, C.CONDITION_LABELS[it.condition]);
  }
  function wasHTML(it, st, before = diff.before[it.id]) {
    return st === 'is-price' && before ? `<span class="was" title="Veröffentlichter Preis">bisher <s>${esc(priceShort(before.price))}</s></span>` : '';
  }
  function altsHTML(it) {
    return (it.altPrices || []).length ? `<div class="alts">${it.altPrices.map((p) => `<button type="button" data-act="item" title="Zusatzpreis bearbeiten">${esc(p.label)}: ${esc(priceShort(p))}</button>`).join('')}</div>` : '';
  }
  function rowHTML(it) {
    const st = rowState(it);
    const bad = invalid.has(it.id);
    const before = diff.before[it.id];
    const was = wasHTML(it, st, before);
    const label = it.price.label ? `<span class="was">${esc(it.price.label)}</span>` : '';
    const alts = altsHTML(it);
    const auch = followsStd(curOffer) ? [] : otherOffers(it);   // folgt dem Wochenangebot: alles gilt dort ohnehin gemeinsam
    const werb = werbAn(it);
    // Kundenangebot: das Feld bearbeitet die Bezeichnung nur in diesem Angebot (leer = Basiswert aus dem Wochenangebot).
    // Steht der Artikel nur hier (ohne eigene Bezeichnung), ist seine Bezeichnung der Basiswert selbst.
    const eig = eigenName(it, curOffer), kd = !!eig || eigenerWert(it, curOffer);
    const nameFeld = kd
      ? `<input class="in e-nm${eig ? ' e-nm-eigen' : ''}" data-f="oname" value="${esc(eig || it.name)}" placeholder="${esc(it.name)}" aria-label="Bezeichnung in ${esc(offerShort(curOffer))}" title="${eig ? `Eigene Bezeichnung in „${esc(offerShort(curOffer))}“ – Basiswert: ${esc(it.name)}. Leeren = Basiswert.` : `Bezeichnung nur in „${esc(offerShort(curOffer))}“ ändern – die anderen Angebote bleiben unverändert.`}" maxlength="200">${eig ? `<span class="e-eigen" title="Eigene Bezeichnung in „${esc(offerShort(curOffer))}“ – Basiswert: ${esc(it.name)}">eigene</span>` : ''}`
      : `<input class="in e-nm" data-f="name" value="${esc(it.name)}" aria-label="Bezeichnung" maxlength="200">`;
    return `<tr data-id="${esc(it.id)}" class="${st}${werb ? ' e-werb' : ''}${bestandKarteMoeglich(it) ? ' e-karte' : ''}${matchesFilter(it) ? '' : ' hidden-row'}">
      <td class="e-code"><input class="in mono" data-f="code" value="${esc(it.code || '')}" placeholder="—" aria-label="Artikelnummer" maxlength="20"></td>
      <td class="e-name"><div class="e-nmrow">${nameFeld}${st === 'is-new' ? '<span class="newtag">neu</span>' : ''}${werb ? `<button type="button" class="werbtag" data-act="werbung" title="Wird auf der Angebotsseite oben beworben – Werbung bearbeiten">${icon('megaphone', 'sm')}Werbung</button>` : ''}</div>
        <div class="e-attr">${it.code ? `<span class="e-codem">${esc(it.code)}</span>` : ''}<select class="in chip" data-f="category" aria-label="Fleischart">${CAT_OPTS(it.category)}</select><input class="in chip" data-f="origin" value="${esc(it.origin || '')}" list="dl-origins" placeholder="Herkunft" aria-label="Herkunft" maxlength="60" size="${Math.max(6, Math.min(16, (it.origin || 'Herkunft').length + 1))}"><select class="in chip" data-f="condition" aria-label="Zustand">${COND_OPTS(it.condition)}</select>${auch.length ? `<span class="e-auch" title="Steht auch in: ${esc(auch.map(offerShort).join(', '))} – Merkmale gelten dort ebenso, Bezeichnung und Gruppe lassen sich je Angebot anpassen">auch in ${auch.length === 1 ? esc(offerShort(auch[0])) : auch.length + ' weiteren'}</span>` : ''}</div></td>
      ${prevCellHTML(it)}
      ${curOffer === OSTD ? stdCellHTML(it, bad, label, was, alts) : variantCellHTML(it, st)}
      ${stockCellHTML(it)}
      <td class="e-act"><button type="button" class="ibtn e-rm" data-act="remove" aria-label="${esc(it.name)} aus diesem Angebot entfernen" title="Aus „${esc(offerShort(curOffer))}“ entfernen – andere Angebote bleiben unverändert">${icon('trash', 'sm')}</button><button type="button" class="ibtn" data-act="item" aria-label="Details zu ${esc(it.name)}" title="Details, Zusatzpreise, verschieben, entfernen">${icon('dots')}</button></td>
    </tr>`;
  }
  function saleBtnHTML(it) {
    const a = stockOf(it.code), hot = !it.sale && a && mhdClass(a.mhd);
    return `<button type="button" class="vtog sale${it.sale ? ' on' : hot ? ' hot' : ''}" data-act="sale" title="${it.sale ? 'Empfehlung bearbeiten' : hot ? `Kurzes MHD (${esc(mhdShort(a.mhd))}) – als Empfehlung hervorheben, optional mit Preis` : 'Als Empfehlung hervorheben (optional mit Empfehlungspreis)'}" aria-label="Empfehlung">${icon('tag', 'sm')}</button>`;
  }
  function saleTagHTML(it) {
    if (!it.sale) return '';
    const e = C.empfehlungFor(it, curOffer);
    if (!e) return '<span class="sale-tag off">keine Empfehlung in diesem Angebot</span>';
    if (e.preis == null) return '<button type="button" class="sale-tag mark" data-act="sale" title="Empfehlung ohne Preisänderung – Artikel wird hervorgehoben">Empfehlung</button>';
    const out = soldOut(it);
    return `<button type="button" class="sale-tag${out ? ' out' : ''}" data-act="sale" title="${out ? 'Kein Bestand mehr – wird in allen Angeboten automatisch ausgeblendet' : 'Empfehlung mit Preis – solange der Vorrat reicht'}">${out ? 'ohne Bestand · ausgeblendet' : 'Empfehlung ' + esc(F.euroKg(e.preis))}</button>`;
  }
  function stdCellHTML(it, bad, label, was, alts) {
    return `<td class="e-price e-var std">${label}<div class="vrow"><input class="in num${bad ? ' invalid' : ''}" data-f="price" value="${esc(bad ? invalid.get(it.id) : priceToInput(it.price))}" placeholder="ohne Preis" aria-label="Preis in Euro je kg" inputmode="decimal">${saleBtnHTML(it)}</div>${saleTagHTML(it)}${was}${alts}</td>`;
  }
  /* Preis in einem Kundenangebot: eigene Artikelliste = immer eigener Preis (oder „a. Anfr.“);
     folgt dem Wochenangebot = leer heißt Standardpreis */
  function variantCellHTML(it, st) {
    const v = it.variants && it.variants[curOffer];
    const key = it.id + '|' + curOffer;
    const bad = invalid.has(key);
    const own = !!v && v.status !== 'hidden';
    const val = bad ? invalid.get(key) : own ? priceToInput(effPrice(it, curOffer)) : '';
    const ph = ownList(curOffer) ? 'Preis' : 'Std. ' + (priceToInput(it.price) || 'ohne Preis');
    const ch = st === 'is-price' && vChanges().find((c) => c.id === it.id && c.offer === curOffer);
    const was = ch ? `<span class="was" title="Veröffentlichter Preis in diesem Angebot">bisher <s>${esc(variantShort(ch.from, curOffer))}</s></span>` : '';
    return `<td class="e-price e-var${own ? ' own' : ''}"><div class="vrow"><input class="in num${bad ? ' invalid' : ''}" data-f="vprice" value="${esc(val)}" placeholder="${esc(ph)}" aria-label="Preis ${esc(offerShort(curOffer))} in Euro je kg" inputmode="decimal">`
      + `${saleBtnHTML(it)}</div>${saleTagHTML(it)}${was}</td>`;
  }
  function updateRow(id) {
    const find = () => $(`tr[data-id="${CSS.escape(id)}"]`);
    let tr = find();
    const it = iById(id);
    if (!tr || !it) return;
    const ae = document.activeElement;
    const focusF = ae && tr.contains(ae) ? ae.dataset.f : null;
    if (focusF) { ae.blur(); tr = find(); if (!tr) return; } // blur kann ein weiteres „change“ auslösen
    const tmp = document.createElement('tbody');
    tmp.innerHTML = rowHTML(it);
    const nr = tmp.firstElementChild;
    tr.replaceWith(nr);
    lockInputs(nr);
    if (focusF) nr.querySelector(`[data-f="${focusF}"]`)?.focus();
  }

  /* Gruppen mit Artikeln des gewählten Angebots in dessen Reihenfolge (Stelle in model.groups) */
  const sichtbareGruppen = () => { const ids = new Set(model.items.filter((i) => inOffer(i, curOffer)).map((i) => gruppeIn(i, curOffer))); return model.groups.filter((g) => ids.has(g.id)); };
  function renderWerbungBtn() {
    const e = werbungVon(curOffer), n = $('#werb-n');
    if (!n) return;
    n.hidden = !e;
    n.textContent = e ? String(werbArtikelZahl(e)) + (werbBloecke(e).length > 1 ? ' · 2×' : '') : '';
    $('#btn-werbung').classList.toggle('on', !!e);
    aufbauKnopf();
  }
  function renderGroups() {
    renderWerbungBtn();
    // Leistung: auf Hosts ohne Angebotseditor (Bestand, Verwaltung) die Artikelliste (~10 000 Elemente) nie aufbauen –
    // sie wäre dort nur versteckt (Ansicht „edit“ nicht erlaubt, setView leitet um); Preise und Bestand nutzen das Modell
    if (!viewAllowed('edit')) return;
    const host = $('#groups');
    const mem = folge(curOffer);
    if (!mem.length) {
      const leer = !model.items.length && curOffer === OSTD;
      host.innerHTML = `<div class="ed-empty">${icon('box', 'ed-empty-i')}<h3>${leer ? 'Noch keine Artikel' : 'Noch keine Artikel in diesem Angebot'}</h3>
        <p>${leer ? 'Fügen Sie Artikel hinzu. Preise der Warenwirtschaft kommen über Verwaltung → Import („Artikelpreise“).' : 'Jedes Angebot hat seine eigene Liste. Artikel aus dem Wochenangebot oder anderen Angeboten erscheinen hier nur, wenn Sie sie hinzufügen.'}</p>
        <div class="row-actions"><button type="button" class="btn primary" data-act="add-art">${icon('plus')}Artikel hinzufügen</button>${leer ? '' : `<button type="button" class="btn" data-act="copy">${icon('copy')}Aus einem anderen Angebot übernehmen …</button>`}</div></div>`;
      host.classList.toggle('no-stock', !stock);
      host.classList.toggle('no-prev', !prevWeek);
      auxGemerkt();
      return;
    }
    const vis = sichtbareGruppen();
    const kat = kategorienAktiv();
    let out = '', sec = null;
    vis.forEach((g, gi) => {
      const items = mem.filter((i) => gruppeIn(i, curOffer) === g.id);
      const visible = items.filter(matchesFilter);
      const hide = (filterQ || onlyChanges) && !visible.length;
      const ohneKat = kat && kategorienOhne.has(g.id);
      const abschnitt = ohneKat ? '\u0000ohne' : g.section || '';
      if (abschnitt !== sec) { sec = abschnitt; if (ohneKat) out += '<h2 class="gsec gsec-ohne">Ohne Angebotskategorie</h2>'; else if (sec) out += `<h2 class="gsec">${esc(sec)}</h2>`; }
      const vk = g.vk ? `VK-Gruppe ${esc(g.vk)}${vkLabel(g.vk) ? ' · ' + esc(vkLabel(g.vk)) : ''}` : '';
      // mit Angebotskategorien: Abschnitt und Reihenfolge kommen aus den Stammdaten – statt „Bereich“ und ↑/↓ die VK-Gruppe der Gruppe
      const unter = kat
        ? `<select class="in g-sec g-vksel" data-gf="vk" aria-label="VK-Gruppe der Angebotsgruppe (bestimmt Kategorie und Reihenfolge)">${vkOptionen(g.vk || '')}</select>${ohneKat ? '<span class="g-vk g-kat-ohne">keiner Angebotskategorie zugeordnet – VK-Gruppe wählen oder unter Verwaltung → Angebotskategorien zuordnen</span>' : ''}`
        : `<input class="in g-sec" data-gf="section" value="${esc(g.section || '')}" list="dl-sections" placeholder="Bereich (optional)" aria-label="Bereich" maxlength="200">${vk ? `<span class="g-vk">${vk}</span>` : ''}`;
      out += `<section class="gcard" data-gid="${esc(g.id)}"${hide ? ' hidden' : ''}>
        <div class="ghead">
          <div class="g-t"><input class="in g-name" data-gf="name" value="${esc(g.name)}" aria-label="Name der Angebotsgruppe" maxlength="200">
            <div class="g-sub">${unter}</div></div>
          <span class="g-actions">
            ${kat ? '' : `<button type="button" class="ibtn" data-act="g-up" aria-label="Gruppe nach oben"${gi === 0 ? ' disabled' : ''}>${icon('up')}</button>
            <button type="button" class="ibtn" data-act="g-down" aria-label="Gruppe nach unten"${gi === vis.length - 1 ? ' disabled' : ''}>${icon('down')}</button>`}
            <button type="button" class="ibtn danger" data-act="g-del" aria-label="Gruppe aus diesem Angebot entfernen" title="Alle Artikel der Gruppe aus „${esc(offerShort(curOffer))}“ entfernen">${icon('trash')}</button>
          </span>
        </div>
        <table class="etab"><thead><tr>
          <th class="e-code">Art.-Nr.</th><th class="e-name">Artikel</th>${auxHeadHTML()}<th class="e-act"><span class="sr-only">Aktionen</span></th>
        </tr></thead><tbody>${items.map(rowHTML).join('')}</tbody></table>
        <div class="gfoot"><button type="button" class="btn ghost" data-act="add-item">${icon('plus')}Artikel in diese Gruppe</button></div>
      </section>`;
    });
    host.innerHTML = out;
    host.classList.toggle('no-stock', !stock);
    host.classList.toggle('no-prev', !prevWeek);
    bereicheZeigen(host);
    lockInputs(host);
    auxGemerkt();
  }
  /* Bereichsüberschrift nur, wenn mindestens eine ihrer Gruppen sichtbar ist (Suche, „Nur Änderungen“) */
  function bereicheZeigen(host) {
    let kopf = null, sichtbar = false;
    for (const el of host.children) {
      if (el.matches('h2.gsec')) { if (kopf) kopf.hidden = !sichtbar; kopf = el; sichtbar = false; }
      else if (el.matches('section.gcard') && !el.hidden) sichtbar = true;
    }
    if (kopf) kopf.hidden = !sichtbar;
  }
  /* Leistung: Suche und „Nur Änderungen“ blenden vorhandene Zeilen und Gruppen nur aus/ein, statt den Editor
     (~12 000 Elemente) neu zu zeichnen. Ergebnis wie renderGroups (matchesFilter, leere Gruppen bei aktivem Filter aus). */
  function filterAnwenden() {
    const host = $('#groups');
    if (!model || !model.groups.length || !host.querySelector('section.gcard')) { renderGroups(); return; }
    const idx = new Map(model.items.map((i) => [i.id, i]));
    const aktiv = !!(filterQ || onlyChanges);
    for (const sec of host.querySelectorAll(':scope > section.gcard')) {
      let treffer = 0;
      for (const tr of sec.querySelectorAll('tbody > tr[data-id]')) {
        const it = idx.get(tr.dataset.id);
        const ok = !it || matchesFilter(it);
        tr.classList.toggle('hidden-row', !ok);
        if (ok) treffer++;
      }
      sec.hidden = aktiv && !treffer;
    }
    bereicheZeigen(host);
  }
  /* ======================= Bearbeiten ======================= */
  function applyField(it, f, el) {
    const v = el.value;
    if (f === 'code') { const c = v.trim(); it.code = c || null; el.value = c; }
    else if (f === 'name') {
      const typed = C.clean(v);
      if (!typed) { el.value = nameIn(it, curOffer); toast('Die Bezeichnung darf nicht leer sein.'); return false; }
      const n = typed;   // Bezeichnung ohne Einschränkung, auch mit „frisch“ (Inhaber 05.11.2026) – der Zustand bleibt eigenes Feld
      el.value = n;
      if (it.condition === 'unbekannt' && C.stripFrisch(n) !== n) it.condition = 'frisch';
      const basis = it.name;
      setzeJeAngebot(it, curOffer, 'name', n);   // im Kundenangebot mit Artikel auch anderswo: eigene Bezeichnung
      if (it.name !== basis) delete it.nameRaw;
      if (autoAttr.has(it.id)) { const g = gById(it.groupId); Object.assign(it, C.suggestAttributes(n, g ? g.name : '', g ? g.section : '')); }
    } else if (f === 'oname') {   // eigene Bezeichnung in einem Kundenangebot (Zeile: das gewählte, Artikel-Dialog: data-on)
      const oid = el.dataset.on || curOffer;
      if (oid === OSTD || !offerDef(oid)) return false;
      setzeName(it, oid, v);
      el.value = el.dataset.on ? eigenName(it, oid) : nameIn(it, oid);   // Zeile zeigt leer den Basiswert, der Dialog bleibt leer
    } else if (f === 'category') it.category = v;
    else if (f === 'condition') it.condition = v;
    else if (f === 'origin') it.origin = C.clean(v) || null;
    else if (f === 'vprice') {
      const key = it.id + '|' + curOffer, t = v.trim();
      if (!t && ownList(curOffer)) {   // eigene Artikelliste: leer hieße „nicht im Angebot“ – entfernen geht über die Mülltonne der Zeile
        invalid.delete(key);
        el.value = priceToInput(effPrice(it, curOffer));
        el.classList.remove('invalid');
        toast('Bitte einen Preis oder „a. Anfr.“ eingeben. Zum Entfernen aus diesem Angebot: Mülltonne am Zeilenende.', 5000);
        return false;
      }
      if (!t) {
        invalid.delete(key);
        if (it.variants) delete it.variants[curOffer];
      } else {
        const p = inputToPrice(t);
        if (!p || p.status === 'none') { invalid.set(key, v); el.classList.add('invalid'); toast('Preis nicht lesbar – bitte z. B. 23,30 oder „a. Anfr.“ eingeben' + (ownList(curOffer) ? '.' : '; leer = Standardpreis.')); return 'invalid'; }
        invalid.delete(key);
        aufnehmen(it, curOffer, p);
      }
      if (it.variants && !Object.keys(it.variants).length) delete it.variants;
    }
    else if (f === 'price') {
      const p = inputToPrice(v, it.price.label);
      if (!p) { invalid.set(it.id, v); el.classList.add('invalid'); toast('Preis nicht lesbar – bitte z. B. 23,30 oder „a. Anfr.“ eingeben.'); return 'invalid'; }
      invalid.delete(it.id);
      it.price = p;
    }
    if (f === 'category' || f === 'origin' || f === 'condition') autoAttr.delete(it.id);
    return true;
  }

  $('#groups').addEventListener('change', (e) => {
    const el = e.target;
    if (!el.isConnected) return;
    const tr = el.closest('tr[data-id]');
    if (tr && el.dataset.f) {
      const it = iById(tr.dataset.id);
      if (!it) return;
      const snapshot = JSON.stringify(model);
      const r = applyField(it, el.dataset.f, el);
      if (r === false) return;
      if (JSON.stringify(model) !== snapshot) { undoStack.push(snapshot); $('#btn-undo').disabled = false; }
      if (r === 'invalid') { updatePublishBtn(); return; }
      changed({ row: it.id });
      return;
    }
    const gcard = el.closest('[data-gid]');
    if (gcard && el.dataset.gf) {
      let g = gById(gcard.dataset.gid);
      if (followsStd(curOffer)) { el.value = g[el.dataset.gf] || ''; toast(`„${offerShort(curOffer)}“ folgt dem Wochenangebot – Gruppen bitte dort ändern.`, 5000); return; }
      const v = C.clean(el.value);
      if (el.dataset.gf === 'name' && !v) { el.value = g.name; toast('Die Gruppe braucht einen Namen.'); return; }
      pushUndo();
      g = gById(gruppenTrennen(new Set([g.id])).get(g.id) || g.id);   // gemeinsam genutzt: dieses Angebot bekommt eine eigene
      gcard.dataset.gid = g.id;   // weitere Eingaben in derselben Karte (ohne Neuzeichnen) treffen die Kopie
      if (el.dataset.gf === 'vk') { if (v) g.vk = v; else delete g.vk; } else g[el.dataset.gf] = v;
      changed({ render: el.dataset.gf === 'section' || el.dataset.gf === 'vk' });
      renderMetaInfo();
    }
  });

  /* Enter springt in die gleiche Spalte der nächsten Zeile – schnelle Preiseingabe */
  $('#groups').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !e.target.matches('input.in[data-f]')) return;
    e.preventDefault();
    const f = e.target.dataset.f;
    const all = $$(`tr[data-id]:not(.hidden-row) input[data-f="${f}"]`).filter((x) => x.offsetParent);
    const i = all.indexOf(e.target);
    e.target.dispatchEvent(new Event('change', { bubbles: true }));
    const next = all[i + (e.shiftKey ? -1 : 1)];
    setTimeout(() => { const n = next && $(`tr[data-id="${CSS.escape(next.closest('tr').dataset.id)}"] input[data-f="${f}"]`); if (n) { n.focus(); n.select(); } }, 0);
  });

  /* Neue (freie) Position im gewählten Angebot – in anderen Angeboten erscheint sie nicht */
  function newItem(groupId, after) {
    const g = gById(groupId);
    const it = { id: uid('n'), code: null, name: 'Neuer Artikel', ...C.suggestAttributes('', g ? g.name : '', g ? g.section : ''), groupId, price: { status: 'none' }, altPrices: [] };
    if (curOffer !== OSTD) { nurIn(it, curOffer); it.variants[curOffer] = { status: 'request' }; }
    if (after) {
      const idx = model.items.indexOf(after);
      model.items.splice(idx + 1, 0, it);
    } else {
      let idx = -1;
      model.items.forEach((x, i) => { if (gruppeIn(x, curOffer) === groupId) idx = i; });
      if (idx < 0) {
        const gi = model.groups.findIndex((x) => x.id === groupId);
        idx = model.items.findIndex((x) => model.groups.findIndex((y) => y.id === x.groupId) > gi) - 1;   // Basiswert: die Liste steht in der Reihenfolge der Basisgruppen
        if (idx < -1) idx = model.items.length - 1;
      }
      model.items.splice(idx + 1, 0, it);
    }
    einreihen(curOffer, it, after);   // eigene Artikelliste: auch in deren Reihenfolge hinter after bzw. ans Ende der Gruppe
    autoAttr.add(it.id);
    return it;
  }

  $('#groups').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-act]');
    if (!b) {   // freie Fläche einer Artikelzeile (nicht in Feldern, Knöpfen, Preis- und Aktionsspalte, kein markierter Text): Artikelkarte des Bestands
      const zeile = e.target.closest('tr[data-id]');
      if (zeile && !e.target.closest('input, select, textarea, button, a, label, .e-price, .e-act') && !String(window.getSelection() || '')) openBestandKarte(iById(zeile.dataset.id));
      return;
    }
    const act = b.dataset.act;
    const gcard = b.closest('[data-gid]');
    let g = gcard && gById(gcard.dataset.gid);
    const tr = b.closest('tr[data-id]');
    if (act === 'item' && tr) { openItem(tr.dataset.id); return; }
    if (act === 'bestand' && tr) { openBestandKarte(iById(tr.dataset.id)); return; }
    if (act === 'werbung') { openWerbung(); return; }
    if (ro) return;
    if (act === 'sale' && tr) { openSale(tr.dataset.id); return; }
    if (act === 'remove' && tr) { ausAngebot(tr.dataset.id); return; }
    if (act === 'add-art') { openArtikelwahl(); return; }
    if (act === 'copy') { openCopy(); return; }
    if (!g) return;
    if (act === 'add-item') { openArtikelwahl({ gruppe: g.id }); return; }
    if ((act === 'g-up' || act === 'g-down') && followsStd(curOffer)) { toast(`„${offerShort(curOffer)}“ folgt dem Wochenangebot – Gruppen bitte dort ordnen.`, 5000); return; }
    if (act === 'g-up' || act === 'g-down') {
      // getauscht wird mit der benachbarten Gruppe dieses Angebots; gemeinsam genutzte Gruppen werden vorher getrennt
      const vis = sichtbareGruppen(), k = vis.indexOf(g);
      let o = vis[act === 'g-up' ? k - 1 : k + 1];
      if (!o) return;
      pushUndo();
      const zu = gruppenTrennen(new Set([g.id, o.id]));   // Kopien stehen direkt hinter dem Original: Tauschen ändert kein anderes Angebot
      [g, o] = [g, o].map((x) => gById(zu.get(x.id) || x.id));
      const i1 = model.groups.indexOf(g), i2 = model.groups.indexOf(o);
      [model.groups[i1], model.groups[i2]] = [model.groups[i2], model.groups[i1]];
      changed({ render: true });
      $(`[data-gid="${CSS.escape(g.id)}"] [data-act="${act}"]`)?.focus();
    } else if (act === 'g-del') {
      const mem = model.items.filter((i) => gruppeIn(i, curOffer) === g.id && inOffer(i, curOffer));
      const nur = mem.filter((i) => !offersOf(i).some((o) => o !== curOffer)).length;   // auch Angebote, die dem Wochenangebot folgen, behalten den Artikel (entfernen)
      if (mem.length && !(await confirmBox('Gruppe aus diesem Angebot entfernen?', `Die ${plural(mem.length, 'Artikel', 'Artikel')} der Gruppe „${esc(g.name)}“ werden aus „${esc(offerName(curOffer))}“ entfernt.${nur ? ` ${plural(nur, 'Artikel steht', 'Artikel stehen')} in keinem anderen Angebot und ${nur === 1 ? 'wird' : 'werden'} gelöscht.` : ''} Andere Angebote bleiben unverändert.`, 'Entfernen', true))) return;
      // der Abgleich kann den Entwurf während der Rückfrage ersetzt haben: Artikel und Gruppe über ihre ID neu holen
      const weg = mem.map((i) => iById(i.id)).filter((i) => i && gruppeIn(i, curOffer) === g.id && inOffer(i, curOffer));
      pushUndo();
      for (const it of weg) entfernen(it, curOffer);
      if (!model.items.some((i) => gruppenVon(i).includes(g.id))) model.groups = model.groups.filter((x) => x.id !== g.id);   // nicht, solange ein anderes Angebot sie benutzt
      changed({ render: true });
      toast(`Gruppe „${g.name}“ aus „${offerShort(curOffer)}“ entfernt – mit „Rückgängig“ wiederherstellbar.`);
    }
  });
  /* Artikel aus dem gewählten Angebot entfernen (andere Angebote bleiben unverändert) */
  function ausAngebot(id) {
    const it = iById(id);
    if (!it || ro) return;
    pushUndo();
    const weg = entfernen(it, curOffer);
    changed({ render: true });
    toast(weg ? `„${it.name}“ entfernt und gelöscht – er stand in keinem anderen Angebot. Mit „Rückgängig“ wiederherstellbar.`
      : `„${it.name}“ aus „${offerShort(curOffer)}“ entfernt – andere Angebote bleiben unverändert.`, 5000);
  }

  /* Kopfdaten */
  /* KW und Jahr sind zwei Felder, gemeint ist eine Woche: Wechselt die KW über Silvester (53 → 1 oder zurück), geht das Jahr mit.
     Nicht, wenn die Woche schon auf der richtigen Seite der veröffentlichten liegt – dann wurde das Jahr zuerst geändert. */
  function jahrMitziehen(alt, neu) {
    const m = model.meta, v = published && published.meta;
    if (!alt || !neu || !m.year || Math.abs(neu - alt) <= 26) return;
    const danach = v && v.week ? m.year * 100 + neu > v.year * 100 + v.week : neu > alt;
    if (neu < alt && !danach) m.year += 1;
    else if (neu > alt && danach) m.year -= 1;
  }
  for (const [id, f] of [['#m-week', 'week'], ['#m-year', 'year'], ['#m-notice', 'notice']]) {
    $(id).addEventListener('change', (e) => {
      pushUndo();
      if (f === 'notice') model.meta.notice = C.clean(e.target.value);
      else {
        const n = parseInt(e.target.value, 10), alt = model.meta[f]; model.meta[f] = Number.isInteger(n) ? n : null;
        if (f === 'week') { jahrMitziehen(alt, model.meta.week); $('#m-year').value = model.meta.year ?? ''; }
        if (model.meta.title) model.meta.title = C.titelMitKw(model.meta);   // Titel aus dem Import nennt sonst die alte KW
      }
      changed();
    });
  }

  /* Suche / Filter im Editor */
  let qTimer;
  $('#ed-q').addEventListener('input', (e) => { clearTimeout(qTimer); qTimer = setTimeout(() => { filterQ = e.target.value.trim(); filterAnwenden(); }, 120); });
  $('#only-changes').addEventListener('change', (e) => { onlyChanges = e.target.checked; filterAnwenden(); });
  $('#ed-q').addEventListener('input', () => setTimeout(renderMhd, 150));

  /* ======================= Artikel-Dialog ======================= */
  const dlgItem = $('#dlg-item');
  let itemId = null, itemAlt = '';   // itemAlt: Zusatzpreise, wie das Fenster sie zeigt (zusatzpreiseAktuell)
  function openItem(id) {
    const it = iById(id);
    if (!it) return;
    itemId = id;
    // Bezeichnung und Gruppe oben gelten im gewählten Angebot (Kundenangebot: setzeJeAngebot); Auswahl nur mit dessen Gruppen
    const hier = curOffer !== OSTD, gHier = gruppeIn(it, curOffer), ihre = gruppenDes(curOffer);
    const groups = (ihre.some((g) => g.id === gHier) ? ihre : [...ihre, gById(gHier)].filter(Boolean)).map((g) => `<option value="${esc(g.id)}"${g.id === gHier ? ' selected' : ''}>${esc(g.name)}</option>`).join('')
      + (ro ? '' : '<option value="__neu">+ Neue Gruppe …</option>');
    const sameGroup = folge(curOffer).filter((i) => gruppeIn(i, curOffer) === gHier);
    const pos = sameGroup.indexOf(it);
    const inStd = inOffer(it, OSTD), drin = offersOf(it), eigen = explizit(it);
    const kundIn = drin.filter((o) => o !== OSTD && o !== curOffer);   // weitere Kundenangebote mit diesem Artikel: dort eigene Bezeichnung und Gruppe
    const im = hier ? ` in „${esc(offerShort(curOffer))}“` : kundIn.length ? ' (Basiswert)' : '';
    $('#item-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="it-title">Artikel bearbeiten</h2><p>${it.cell ? `Aus Excel-Zelle ${esc(it.cell)} · ` : ''}Änderungen werden sofort in den Entwurf übernommen.</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body form-grid two">
        <label class="fld"><span>Artikelnummer</span><input name="code" value="${esc(it.code || '')}" maxlength="20" autocomplete="off"></label>
        <label class="fld"><span>Angebotsgruppe${im}</span><select name="groupId">${groups}</select></label>
        <label class="fld span2"><span>Bezeichnung${im}</span><input name="name" value="${esc(nameIn(it, curOffer))}" maxlength="200" required autocomplete="off"></label>
        ${kundIn.length ? `<div class="fld span2 it-namen"><span>${hier ? 'Bezeichnung und Gruppe in weiteren Angeboten' : 'Bezeichnung und Gruppe je Angebot'}</span>
          <p class="hint">Gilt nur im jeweiligen Angebot – leeres Feld bzw. „wie Basiswert“ = Basiswert (Wochenangebot).</p>
          ${kundIn.map((o) => `<div class="it-nrow"><span>${esc(offerShort(o))}</span><input name="oname" data-on="${esc(o)}" value="${esc(eigenName(it, o))}" placeholder="${esc(it.name)}" maxlength="200" autocomplete="off" aria-label="Bezeichnung in ${esc(offerShort(o))}"><select name="ogroup" data-on="${esc(o)}"${eigenGruppe(it, o) ? ' class="eigen"' : ''} aria-label="Angebotsgruppe in ${esc(offerShort(o))}"><option value="">wie Basiswert (${esc(gById(it.groupId)?.name || '')})</option>${gruppenDes(o).map((g) => `<option value="${esc(g.id)}"${g.id === eigenGruppe(it, o) ? ' selected' : ''}>${esc(g.name)}</option>`).join('')}</select></div>`).join('')}
        </div>` : ''}
        <label class="fld"><span>Fleischart</span><select name="category">${CAT_OPTS(it.category)}</select></label>
        <label class="fld"><span>Zustand</span><select name="condition">${COND_OPTS(it.condition)}</select></label>
        <label class="fld"><span>Herkunft</span><input name="origin" value="${esc(it.origin || '')}" list="dl-origins" placeholder="nicht angegeben" maxlength="60"></label>
        ${hier ? `<p class="hint span2">Der Preis in „${esc(offerShort(curOffer))}“ steht in der Zeile (Spalte Preis) und gilt nur dort.</p>` : ''}
        ${hier && zusatzpreise(it, curOffer) ? `<div class="fld span2"><span>Zusatzpreise in „${esc(offerShort(curOffer))}“ (z. B. Flugware)</span>
          <div class="altlist" id="altlist">${zusatzpreise(it, curOffer).map((p, k) => altRow(p, k)).join('')}</div>
          <div><button type="button" class="btn sm ghost" data-ia="alt-add">${icon('plus', 'sm')}Zusatzpreis</button></div>
        </div>` : ''}
        ${inStd && !hier ? `<label class="fld"><span>Preis <span class="einh">€/kg</span></span><input name="price" value="${esc(invalid.get(it.id) ?? priceToInput(it.price))}" placeholder="ohne Preis" inputmode="decimal"></label>
        <label class="fld"><span>Bezeichnung des Preises (optional)</span><input name="priceLabel" value="${esc(it.price.label || '')}" placeholder="z. B. Schiffsware" maxlength="40"></label>
        <div class="fld span2"><span>Zusatzpreise im Wochenangebot (z. B. Flugware)</span>
          <div class="altlist" id="altlist">${(it.altPrices || []).map((p, k) => altRow(p, k)).join('')}</div>
          <div><button type="button" class="btn sm ghost" data-ia="alt-add">${icon('plus', 'sm')}Zusatzpreis</button></div>
        </div>` : ''}
        <p class="hint span2 it-in" id="item-in">${icon('list', 'sm')} Enthalten in: <strong>${esc(drin.map(offerShort).join(', ') || 'keinem Angebot')}</strong>${drin.length > 1 ? ' – Merkmale gelten in allen diesen Angeboten, Bezeichnung und Gruppe lassen sich je Angebot anpassen.' : ''}</p>
        <div class="fld span2" id="item-stock"></div>
        <div class="fld span2" id="item-hist"></div>
        <p class="form-err span2" id="item-err" role="alert"></p>
      </div>
      <div class="dlg-foot">
        <span class="left">
          <button type="button" class="btn sm ghost" data-ia="up"${pos <= 0 ? ' disabled' : ''}>${icon('up', 'sm')}Nach oben</button>
          <button type="button" class="btn sm ghost" data-ia="down"${pos >= sameGroup.length - 1 ? ' disabled' : ''}>${icon('down', 'sm')}Nach unten</button>
          <button type="button" class="btn sm ghost" data-ia="dup">${icon('copy', 'sm')}Duplizieren</button>
          ${it.code ? `<button type="button" class="btn sm ghost" data-ia="to-master" title="Bezeichnung (auch je Angebot), Fleischart, Herkunft und Zustand als Stammdaten für ${esc(it.code)} speichern">${icon('check', 'sm')}Als Stammdaten speichern</button>` : ''}
          ${inOffer(it, curOffer) && drin.length > 1 ? `<button type="button" class="btn sm ghost" data-ia="remove" style="color:var(--accent)" title="Nur aus diesem Angebot entfernen – andere Angebote bleiben unverändert">${icon('x', 'sm')}Aus „${esc(offerShort(curOffer))}“ entfernen</button>` : ''}
          <button type="button" class="btn sm ghost" data-ia="del" style="color:var(--accent)" title="${eigen.length > 1 ? 'Aus allen Angeboten löschen' : 'Artikel löschen'}">${icon('trash', 'sm')}${eigen.length > 1 ? 'In allen Angeboten löschen' : 'Löschen'}</button>
        </span>
        <button type="submit" class="btn primary">Fertig</button>
      </div>`;
    if (ro) {
      lockInputs($('#item-body'));
      $('#it-title').textContent = 'Artikel';
      $('#item-body .dlg-head p').textContent = 'Nur Ansicht – Ihre Rolle erlaubt keine Änderungen.';
    }
    itemAlt = altBild(it);
    if (!dlgItem.open) dlgItem.showModal();
    fillItemStock(it);
    fillItemHistory(it);
  }
  /* Zusatzpreise im Angebot oid: Wochenangebot it.altPrices, Kundenangebot die seines eigenen Preises (variants[<id>].alt,
     Inhaber 19.11.2026 – jedes Angebot für sich); null = kein eigener Preis dort */
  function zusatzpreise(it, oid) {
    if (oid === OSTD) return it.altPrices || [];
    const v = it.variants && it.variants[oid];
    return v && v.status !== 'hidden' ? v.alt || [] : null;
  }
  function zusatzpreiseSetzen(it, oid, l) {
    if (oid === OSTD) it.altPrices = l;
    else if (l.length) it.variants[oid].alt = l;
    else delete it.variants[oid].alt;
  }
  const altBild = (it) => JSON.stringify((zusatzpreise(it, curOffer) || []).map((p) => [p.label || '', priceToInput(p)]));
  /* Die Zeilen der Zusatzpreise zählen nur durch: hat jemand anderes sie bei offenem Fenster geändert, träfe die Zeile einen
     anderen Preis – dann das Fenster neu zeichnen statt etwas Falsches zu ändern oder zu löschen */
  function zusatzpreiseAktuell(it) {
    if (altBild(it) === itemAlt) return true;
    openItem(it.id);
    toast('Die Zusatzpreise wurden inzwischen anderswo geändert – das Fenster zeigt den aktuellen Stand. Bitte noch einmal.', 6000);
    return false;
  }
  const altRow = (p, k) => `<div class="altrow" data-k="${k}"><input data-alt="label" value="${esc(p.label || '')}" placeholder="Bezeichnung, z. B. Flugware" maxlength="40" aria-label="Bezeichnung des Zusatzpreises"><input data-alt="price" value="${esc(priceToInput(p))}" placeholder="Preis €/kg" inputmode="decimal" aria-label="Zusatzpreis"><button type="button" class="ibtn danger" data-ia="alt-del" aria-label="Zusatzpreis entfernen">${icon('trash')}</button></div>`;

  dlgItem.addEventListener('change', (e) => {
    const it = iById(itemId);
    if (!it) return;
    const el = e.target, err = $('#item-err');
    err.textContent = '';
    const snap = JSON.stringify(model);
    if (el.name === 'price') {
      const r = applyField(it, 'price', el);
      el.classList.toggle('invalid', r === 'invalid');
      if (r === 'invalid') { err.textContent = 'Preis nicht lesbar – z. B. 23,30, „a. Anfr.“ oder leer.'; return; }
    } else if (el.name === 'priceLabel') {
      const l = C.clean(el.value);
      if (l) it.price.label = l; else delete it.price.label;
    } else if (el.name === 'groupId') {   // Gruppe im gewählten Angebot (setzeJeAngebot) – die Zielgruppe selbst ändert sich nicht
      let ziel = el.value;
      if (ziel === '__neu') {   // neue Angebotsgruppe (nur dieses Angebots) direkt hinter der bisherigen; Name in der Gruppenüberschrift ändern
        const alt = gById(gruppeIn(it, curOffer));
        const g = { id: uid('g'), name: 'Neue Gruppe', section: alt ? alt.section || '' : '' };
        model.groups.splice(alt ? model.groups.indexOf(alt) + 1 : model.groups.length, 0, g);
        ziel = g.id;
        neueGruppe = g.id;
      }
      const basis = it.groupId;
      setzeJeAngebot(it, curOffer, 'gruppe', ziel);
      if (ownList(curOffer)) einreihen(curOffer, it);   // ans Ende der neuen Gruppe – nur in diesem Angebot
      else if (it.groupId !== basis) {   // Basiswert geändert: ans Ende der neuen Gruppe
        model.items.splice(model.items.indexOf(it), 1);
        let last = -1;
        model.items.forEach((x, i) => { if (x.groupId === it.groupId) last = i; });
        model.items.splice(last + 1, 0, it);
      }
    } else if (el.name === 'ogroup') {   // eigene Gruppe in einem Kundenangebot; die Stelle in der gemeinsamen Reihenfolge bleibt
      if (!offerDef(el.dataset.on)) return;
      setzeGruppe(it, el.dataset.on, el.value);
    } else if (el.dataset.alt) {
      if (!zusatzpreiseAktuell(it)) return;
      const k = +el.closest('.altrow').dataset.k, l = zusatzpreise(it, curOffer);
      const ap = l && l[k];
      if (!ap) return;
      if (el.dataset.alt === 'label') ap.label = C.clean(el.value) || 'Weiterer Preis';
      else {
        const p = inputToPrice(el.value, ap.label);
        if (!p) { el.classList.add('invalid'); err.textContent = 'Zusatzpreis nicht lesbar.'; return; }
        el.classList.remove('invalid');
        l[k] = p;
      }
      itemAlt = altBild(it);
    } else if (el.name) {
      if (applyField(it, el.name, el) === false) return;
      if (el.name === 'name' && autoAttr.has(it.id)) {
        dlgItem.querySelector('[name="category"]').value = it.category;
        dlgItem.querySelector('[name="condition"]').value = it.condition;
        dlgItem.querySelector('[name="origin"]').value = it.origin || '';
      }
      if (el.name === 'name') for (const o of dlgItem.querySelectorAll('[name="oname"]')) { o.placeholder = it.name; o.value = eigenName(it, o.dataset.on); }   // Basiswert geändert
    }
    if (JSON.stringify(model) !== snap) { undoStack.push(snap); $('#btn-undo').disabled = false; }
    changed({ render: true });
    for (const o of dlgItem.querySelectorAll('[name="ogroup"]')) {   // Basiswert geändert oder eigene Gruppe gleich dem Basiswert
      o.options[0].textContent = `wie Basiswert (${gById(it.groupId)?.name || ''})`;
      o.value = eigenGruppe(it, o.dataset.on);
      o.classList.toggle('eigen', !!o.value);
    }
    if (neueGruppe) {
      const gid = neueGruppe; neueGruppe = null;
      dlgItem.close();
      const inp = $(`[data-gid="${CSS.escape(gid)}"] [data-gf="name"]`);
      if (inp) { inp.scrollIntoView({ block: 'center', behavior: 'smooth' }); inp.focus(); inp.select(); }
      toast('Neue Gruppe angelegt – jetzt den Namen eingeben.');
    }
  });
  let neueGruppe = null;
  dlgItem.addEventListener('click', async (e) => {
    if (e.target.closest('[data-close]')) { dlgItem.close(); return; }
    const b = e.target.closest('[data-ia]');
    if (!b) return;
    if (ro && b.dataset.ia !== 'hist-open') return;
    const it = iById(itemId);
    if (!it) return;
    const a = b.dataset.ia;
    if (a === 'alt-add') {
      const l = zusatzpreise(it, curOffer);
      if (!l) return;
      if (l.length >= 5) { toast('Maximal 5 Zusatzpreise.'); return; }
      pushUndo();
      zusatzpreiseSetzen(it, curOffer, [...l, { status: 'none', label: 'Weiterer Preis' }]);
      changed({ render: true });
      openItem(it.id);
      $$('#altlist [data-alt="label"]').pop()?.select();
    } else if (a === 'alt-del') {
      if (!zusatzpreiseAktuell(it)) return;
      pushUndo();
      zusatzpreiseSetzen(it, curOffer, zusatzpreise(it, curOffer).filter((_, k) => k !== +b.closest('.altrow').dataset.k));
      changed({ render: true });
      openItem(it.id);
    } else if (a === 'up' || a === 'down') {
      const l = folge(curOffer), same = l.filter((i) => gruppeIn(i, curOffer) === gruppeIn(it, curOffer));
      const k = same.indexOf(it);
      const other = same[a === 'up' ? k - 1 : k + 1];
      if (!other) return;
      pushUndo();
      // nur dieser Artikel wandert (vor bzw. hinter den Nachbarn): ein Tausch der Plätze verschöbe den Nachbarn in dessen
      // Basisgruppe, wenn beide nur in diesem Angebot in derselben Gruppe stehen. Eigene Artikelliste: nur dort (it.stellen)
      const wandern = (liste) => { liste.splice(liste.indexOf(it), 1); liste.splice(liste.indexOf(other) + (a === 'down' ? 1 : 0), 0, it); };
      if (ownList(curOffer)) { wandern(l); stellenSetzen(curOffer, l); } else wandern(model.items);
      changed({ render: true });
      openItem(it.id);
    } else if (a === 'to-master') {
      saveItemToMaster(it);
    } else if (a === 'dup') {
      pushUndo();
      const copy = Object.assign(clone(it), { id: uid('n') });
      delete copy.cell; delete copy.nameRaw;
      if (ownList(curOffer)) {   // Kopie nur in diesem Angebot: mit seiner Bezeichnung, Gruppe und seinem Preis als Basis
        Object.assign(copy, { name: nameIn(it, curOffer), groupId: gruppeIn(it, curOffer), variants: { [curOffer]: clone(it.variants[curOffer]) } });
        delete copy.namen; delete copy.gruppen; delete copy.stellen;
        nurIn(copy, curOffer);
      } else {   // Wochenangebot (und Angebote, die ihm folgen): nicht in Angeboten mit eigener Artikelliste
        for (const o of offers) if (ownList(o.id)) for (const f of ['variants', 'namen', 'gruppen', 'stellen']) if (copy[f]) { delete copy[f][o.id]; if (!Object.keys(copy[f]).length) delete copy[f]; }
      }
      model.items.splice(model.items.indexOf(it) + 1, 0, copy);
      einreihen(curOffer, copy, it);
      changed({ render: true });
      openItem(copy.id);
      toast('Artikel dupliziert – jetzt die Kopie bearbeiten.');
    } else if (a === 'remove') {
      dlgItem.close();
      ausAngebot(it.id);
    } else if (a === 'del') {
      const eig = explizit(it);
      if (eig.length > 1 && !(await confirmBox('In allen Angeboten löschen?', `„${esc(it.name)}“ steht in ${eig.length} Angeboten (${esc(eig.map(offerShort).join(', '))}) und wird aus allen entfernt.`, 'Löschen', true))) return;
      dlgItem.close();
      if (!iById(it.id)) { toast(`„${it.name}“ wurde inzwischen schon gelöscht.`); return; }
      pushUndo();
      model.items = model.items.filter((i) => i.id !== it.id);   // über die ID: der Abgleich kann den Entwurf während der Rückfrage ersetzt haben
      invalid.delete(it.id);
      changed({ render: true });
      toast(`„${it.name}“ gelöscht – mit „Rückgängig“ wiederherstellbar.`);
    }
  });
  $('#item-body').addEventListener('submit', (e) => { e.preventDefault(); dlgItem.close(); });

  /* Datei auf die Seite gezogen: in der Bestandsliste der Bestandsimport; sonst nichts (der Browser soll die Datei nicht
     öffnen und die Seite verlassen). Der frühere Excel-Import des Wochenangebots ist entfallen (Auftrag des Inhabers
     04.11.2026) – Artikelpreise kommen über Verwaltung → Import. */
  window.addEventListener('dragover', (e) => { if ([...(e.dataTransfer?.types || [])].includes('Files')) e.preventDefault(); });
  window.addEventListener('drop', (e) => {
    const f = e.dataTransfer?.files?.[0];
    if (!f || !model) return;
    e.preventDefault();
    if (currentView === 'stock' && !roStock) stockImportFile(f);
  });

  /* ======================= Angebote (Standard + Kundenangebote) ======================= */
  async function loadOffers() {
    const r = await api('offers');
    const bisher = model && knownOffer(curOffer) ? offerName(curOffer) : '';
    offers = r.offers || [];
    offersRev = r.rev || 0;
    stdPublic = r.stdPublic !== false;
    const weg = !waehlbar(curOffer) && bisher;
    // gewähltes Angebot anderswo gelöscht: angefangene Eingabe und offene Fenster der Angebotsansicht gehören noch dazu, sie dürfen nie im
    // Wochenangebot landen. Fenster anderer Ansichten (Sonderangebote, Stammdaten …) haben mit dem gewählten Angebot nichts zu tun
    if (weg && currentView === 'edit') { document.activeElement?.blur(); for (const d of $$('dialog[open]')) d.close(); }
    if (!waehlbar(curOffer)) curOffer = OSTD;
    if (!ro) { stellenErgaenzen(); stellenErgaenzen(base); }   // auch für einen Entwurf ohne Stellen und neue Angebote mit eigener Artikelliste
    if (weg) { renderOfferBar(); renderGroups(); renderMhd(); toast(`„${weg}“ gibt es nicht mehr – gewählt ist jetzt das Wochenangebot.`, 7000); }
  }
  /* Adresse der Angebotsseite auf diesem Host (Angebotsseite, Vorschau, Kundenangebot). Ausdrücklich index.html statt „../“:
     Auf den Hosts der zentralen Anmeldung (angebot.dashboard-stafl.de) leitet der Webserver „/“ in den Eingabebereich um
     (RedirectMatch ^/$ /admin/) – „../“ öffnete dort wieder den Editor. Gleicher Host = gleiche Mitarbeitersitzung, damit
     Vorschau und Kundenangebote wie bisher funktionieren. */
  function angebotsseite(abfrage) { return '../index.html' + (abfrage || ''); }
  /* Angebote links (auf schmalen Bildschirmen als Auswahl oben): Wochenangebot und Kundenangebote mit Artikelzahl */
  let obOpen = false, obQ = '';
  function renderOfferBar() {
    const host = $('#offer-bar');
    if (!host || !model) return;
    host.hidden = false;
    const tab = (id) => {
      const n = memberCount(id), sel = id === curOffer;
      const sub = id === OSTD ? (stdPublic ? 'Angebotsseite für alle' : 'nur nach Anmeldung') : followsStd(id) ? 'folgt dem Wochenangebot'
        : istSonder(id) ? `${sonderText(offerDef(id))} · ${SONDER_STAND[sonderStand(offerDef(id))]}` : '';
      return `<button type="button" role="tab" data-offer="${esc(id)}" aria-selected="${sel}" class="ob-o${id === OSTD ? ' std' : ''}${followsStd(id) ? ' folgt' : ''}${istSonder(id) ? ' sonder st-' + sonderStand(offerDef(id)) : ''}" data-hay="${esc(SU.heu(offerName(id)))}"><span class="ob-n">${esc(offerShort(id))}${sub ? `<small>${esc(sub)}</small>` : ''}</span><small class="ob-z" title="${esc(plural(n, 'Artikel', 'Artikel'))}">${fmtInt.format(n)}</small></button>`;
    };
    const kund = kundenAngebote().filter((o) => !basisVon(o.id)), unter = kundenAngebote().filter((o) => basisVon(o.id)), sonder = offers.filter((o) => o.art === 'sonder' && angebotZeigen(o));
    const unterKnopf = (o) => `<button type="button" class="ob-o" data-ob="unter" data-uid="${esc(o.id)}" data-hay="${esc(SU.heu(o.name))}" title="Unterangebot – Vorschau mit den berechneten Preisen öffnen"><span class="ob-n">${esc(offerShort(o.id))}<small>${esc(fmtAufschlag(o.unterangebot.aufschlag))} · ${esc(offerShort(o.unterangebot.basis))}</small></span><small class="ob-z">${fmtInt.format(memberCount(o.id))}</small></button>`;
    host.innerHTML = `<button type="button" class="ob-cur" data-ob="toggle" aria-expanded="${obOpen}"><span class="ob-n"><small>${curOffer === OSTD ? 'Öffentliches Angebot' : istSonder(curOffer) ? 'Sonderangebot' : 'Kundenangebot'}</small>${esc(offerShort(curOffer))}</span><small class="ob-z">${fmtInt.format(memberCount(curOffer))}</small>${icon('chev', 'ob-chev')}</button>
      <div class="ob-list${obOpen ? ' open' : ''}">
        <div class="ob-h"><span>Angebote</span><small>${fmtInt.format(kund.length + unter.length + sonder.length + 1)}</small></div>
        ${kund.length + unter.length + sonder.length > 6 ? `<div class="search ob-q">${icon('search')}<input id="ob-q" type="search" autocomplete="off" placeholder="Angebot suchen" aria-label="Angebot suchen" value="${esc(obQ)}"></div>` : ''}
        <div class="ob-sec">Öffentlich</div>
        <div class="ob-tabs" role="tablist" aria-orientation="vertical" aria-label="Öffentliches Angebot">${tab(OSTD)}</div>
        ${kund.length ? `<div class="ob-sec">Kundenangebote</div><div class="ob-tabs" role="tablist" aria-orientation="vertical" aria-label="Kundenangebote">${kund.map((o) => tab(o.id)).join('')}</div>` : ''}
        ${unter.length ? `<div class="ob-sec">Unterangebote</div><div class="ob-tabs">${unter.map(unterKnopf).join('')}</div>` : ''}
        ${sonder.length ? `<div class="ob-sec">Sonderangebote</div><div class="ob-tabs ob-sonder" role="tablist" aria-orientation="vertical" aria-label="Sonderangebote">${sonder.map((o) => tab(o.id)).join('')}</div>` : ''}
        ${may('angebote.verwalten') ? `<button type="button" class="btn sm ghost ob-manage" data-ob="manage">${icon('list', 'sm')}Angebote verwalten</button>` : ''}
      </div>`;
    obFilter();
    const site = $('#btn-site');
    if (site) site.href = angebotsseite(curOffer !== OSTD ? '?angebot=' + encodeURIComponent(curOffer) : '');
    renderOfferHead();
  }
  /* Angebotsauswahl ab 901 px unter den Bereichen der Seitenleiste (Wunsch des Inhabers, 03.11.2026), schmal wie bisher
     als Auswahl über dem Angebot. Nur das Element wandert – Ereignisse und Inhalt bleiben dieselben. */
  const obLinks = matchMedia('(min-width: 901px)');
  function offerBarPlatzieren() {
    const ob = $('#offer-bar'), nav = $('.side-nav'), lay = $('.ed-layout');
    if (!ob || !nav || !lay) return;
    if (obLinks.matches) { if (ob.parentElement !== nav) nav.append(ob); } else if (ob.parentElement !== lay) lay.prepend(ob);
    document.body.classList.toggle('ob-links', obLinks.matches);
  }
  obLinks.addEventListener('change', offerBarPlatzieren);
  offerBarPlatzieren();
  function obFilter() {
    const toks = SU.woerter(obQ);
    for (const b of $$('#offer-bar .ob-o')) b.hidden = !SU.passt(toks, b.dataset.hay);
  }
  /* Kopf des gewählten Angebots: Art, Name, Artikelliste, Anzahl, Aktionen; Hinweis bei „folgt dem Wochenangebot“ */
  function renderOfferHead() {
    const el = $('#offer-head');
    if (!el || !model) return;
    const n = memberCount(curOffer);
    const so = istSonder(curOffer) ? offerDef(curOffer) : null;
    const pill = curOffer === OSTD ? `<span class="oh-pill std">${stdPublic ? 'öffentlich ohne Anmeldung' : 'nur nach Anmeldung'}</span>`
      : so ? `<span class="oh-pill sonder st-${sonderStand(so)}" title="Gültigkeit · Stand heute (Kunden der Kundengruppen sehen es nur, solange es läuft, und erst nach dem Veröffentlichen)">${esc(sonderText(so))} · ${esc(SONDER_STAND[sonderStand(so)])}</span>`
      : ownList(curOffer) ? '<span class="oh-pill own" title="Enthält nur die Artikel, die hier hinzugefügt wurden – andere Angebote beeinflussen es nicht">Eigene Artikelliste</span>'
        : '<span class="oh-pill folgt" title="Zeigt alle Artikel des Wochenangebots, ohne eigenen Preis mit dem Wochenpreis">Folgt dem Wochenangebot</span>';
    const acts = [];
    if (may('sonderposten.senden') && may('versand.zugang')) acts.push(`<a class="btn sm ghost" data-ob="restposten" href="${VERSAND}" title="Sonderposten dieses Angebots per E-Mail an dessen Kunden senden – im Modul Versand (Liste „Angebote dieser Woche“)">${icon('mail', 'sm')}Sonderposten senden</a>`);
    if (!ro) acts.push(`<button type="button" class="btn sm ghost" data-ob="copy" title="Artikel und Preise aus einem anderen Angebot übernehmen">${icon('copy', 'sm')}Aus anderem Angebot</button>`);
    if (darfKopieren()) acts.push(`<button type="button" class="btn sm ghost" data-ob="kopieren" title="Dieses Angebot als neues Kundenangebot kopieren – mit Preisen, Bezeichnungen, Empfehlungen und Werbung, ohne Kunden">${icon('copy', 'sm')}Kopieren</button>`);
    if (so && viewAllowed('sonder')) acts.push(`<button type="button" class="btn sm ghost" data-ob="sonder" title="Name, Kundengruppen und Gültigkeit im Reiter „Sonderangebote“">${icon('calendar', 'sm')}Gültigkeit und Gruppen</button>`);
    el.innerHTML = `<div class="oh-t"><h2 id="oh-name">${esc(offerName(curOffer))}</h2>
        <div class="oh-m"><span class="oh-art">${curOffer === OSTD ? 'Öffentliches Angebot' : so ? 'Sonderangebot' : 'Kundenangebot'}</span>${pill}<span class="oh-n">${plural(n, 'Artikel', 'Artikel')}</span></div></div>
      ${acts.length ? `<div class="oh-act">${acts.join('')}</div>` : ''}
      ${followsStd(curOffer) ? `<div class="oh-folgt">${icon('info', 'sm')}<span><strong>Folgt dem Wochenangebot:</strong> Artikel des Wochenangebots erscheinen hier automatisch (ohne eigenen Preis mit dem Wochenpreis). Mit einer eigenen Artikelliste enthält das Angebot nur noch die Artikel, die Sie hier hinzufügen – andere Angebote beeinflussen es dann nicht mehr.</span>${may('angebote.verwalten') && !ro ? '<button type="button" class="btn sm" data-ob="umstellen">Auf eigene Artikelliste umstellen</button>' : ''}</div>` : ''}`;
  }
  function setOffer(id) {
    if (!waehlbar(id)) return;
    obOpen = false;
    if (id === curOffer) { renderOfferBar(); return; }
    if (document.activeElement && document.activeElement.matches('.in')) document.activeElement.dispatchEvent(new Event('change', { bubbles: true }));
    curOffer = id;
    store.set('angebot', id);
    renderOfferBar();
    renderGroups();
    renderMhd();
  }
  async function obAktion(b) {
    const a = b.dataset.ob;
    if (a === 'toggle') { obOpen = !obOpen; renderOfferBar(); if (obOpen) $(`#offer-bar [data-offer="${CSS.escape(curOffer)}"]`)?.focus(); return; }
    if (a === 'manage') openOffers();
    if (a === 'copy') openCopy();
    if (a === 'kopieren') kopieOeffnen(curOffer);
    if (a === 'umstellen') umstellen(curOffer);
    if (a === 'sonder' && window.WA.angebot.sonder.bearbeiten) window.WA.angebot.sonder.bearbeiten(curOffer);   // sonderangebote.js
    if (a === 'unter') { obOpen = false; renderOfferBar(); openVorschau(b.dataset.uid); }
  }
  $('#offer-bar').addEventListener('click', (e) => {
    const t = e.target.closest('[data-offer]');
    if (t) { setOffer(t.dataset.offer); return; }
    const b = e.target.closest('[data-ob]');
    if (b) obAktion(b);
  });
  $('#offer-head').addEventListener('click', (e) => { const b = e.target.closest('[data-ob]'); if (b) obAktion(b); });
  $('#offer-bar').addEventListener('input', (e) => { if (e.target.id === 'ob-q') { obQ = e.target.value; obFilter(); } });
  $('#offer-bar').addEventListener('keydown', (e) => {
    if (!e.target.matches('[data-offer]') || !['ArrowUp', 'ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    const tabs = $$('#offer-bar [data-offer]').filter((x) => !x.hidden), i = tabs.indexOf(e.target);
    const n = tabs[(i + (e.key === 'ArrowDown' ? 1 : tabs.length - 1)) % tabs.length];
    if (n) { setOffer(n.dataset.offer); $(`#offer-bar [data-offer="${CSS.escape(n.dataset.offer)}"]`)?.focus(); }
  });
  /* „Folgt dem Wochenangebot“ → eigene Artikelliste (wirkt sofort für die Kunden des Angebots; Recht angebote.verwalten) */
  async function umstellen(oid) {
    if (!followsStd(oid) || !may('angebote.verwalten')) return;
    if (ofDirty) { toast('Bitte zuerst die Änderungen unter „Angebote verwalten“ speichern oder verwerfen.', 6000); return; }
    const eigen = (m) => (m ? m.items.filter((i) => { const v = i.variants && i.variants[oid]; return v && v.status !== 'hidden'; }).length : 0);
    const n = eigen(model), pub = eigen(published);
    if (!(await confirmBox('Auf eigene Artikelliste umstellen?', `„${esc(offerName(oid))}“ enthält danach nur noch Artikel mit eigenem Preis – ${n ? `im Entwurf ${plural(n, 'Artikel', 'Artikel')}` : '<strong>derzeit keine, das Angebot startet leer</strong>'}. Kunden dieses Angebots sehen das <strong>sofort</strong> (veröffentlicht: ${plural(pub, 'Artikel', 'Artikel')}). Danach Artikel hinzufügen oder aus einem anderen Angebot übernehmen und veröffentlichen.`, 'Umstellen', true))) return;
    try {
      const list = kundenAngebote().map((o) => ({ id: o.id, name: o.name, fallback: o.id === oid || o.fallback === 'hidden' ? 'hidden' : 'standard', gruppen: o.gruppen || [] }));
      const r = await api('offers_save', { body: { rev: offersRev, offers: list } });
      offers = r.offers; offersRev = r.rev; stdPublic = r.stdPublic !== false;
      ofReset();
      diff = C.diffOffers(published, model);
      renderOfferBar(); renderGroups(); renderMhd(); renderChanges(); updatePublishBtn();
      toast(`„${offerShort(oid)}“ hat jetzt eine eigene Artikelliste.`, 5000);
    } catch (ex) { toast(ex.message, 7000); }
  }
  /* Kundenangebot kopieren (Inhaber 13.11.2026): Fenster in app/module/angebot/kopieren.js, Arbeit auf dem Server
     (offer_kopieren, module/angebot/kopieren.php). Hier nur Daten fürs Fenster und der Ablauf: eigene Eingaben speichern,
     kopieren (bei fremder Änderung neuen Stand holen und einmal wiederholen), Angebotsliste und Entwurf übernehmen, das neue
     Angebot im Editor wählen. Rechte: angebote.verwalten und angebot.bearbeiten (prüft der Server). */
  const darfKopieren = () => !ro && may('angebote.verwalten') && !!(window.WA && window.WA.angebot && window.WA.angebot.kopie && window.WA.angebot.kopie.oeffnen);
  function kopieOeffnen(oid) {
    if (!darfKopieren() || !knownOffer(oid)) return;
    if (ofDirty) { toast('Bitte zuerst die Änderungen unter Stammdaten → Angebote speichern oder verwerfen.', 6000); return; }
    window.WA.angebot.kopie.oeffnen(oid);
  }
  function kopieDaten(oid) {
    const items = model ? model.items : [];
    return { quelle: oid, name: offerName(oid), std: oid === OSTD, folgt: followsStd(oid), artikel: memberCount(oid),
      namen: oid === OSTD ? 0 : items.filter((i) => i.namen && i.namen[oid]).length, werbung: !!werbungVon(oid),
      vergeben: ['Wochenangebot', ...offers.map((o) => o.name)] };
  }
  async function kopieAusfuehren(oid, name) {
    if (ofDirty) throw new Error('Bitte zuerst die Änderungen unter Stammdaten → Angebote speichern oder verwerfen.');
    let r = null;
    for (let versuch = 0; !r; versuch++) {
      if (unsaved()) await saveNow();
      try { r = await api('offer_kopieren', { body: { quelle: oid, name, rev: offersRev, revision } }); }
      catch (e) {
        if (e.status !== 409 || versuch) throw e;
        await loadOffers(); await pullRemote();   // inzwischen anderswo geändert: neuen Stand holen, einmal wiederholen
      }
    }
    offers = r.offers; offersRev = r.rev; stdPublic = r.stdPublic !== false;
    ofReset();
    try { await pullRemote(); } catch { /* der Hintergrundabgleich holt den Entwurf nach */ }
    if (currentView !== 'edit') setView('edit');
    setOffer(r.id);
    diff = C.diffOffers(published, model);
    renderGroups(); renderMhd(); renderChanges(); updatePublishBtn(); setSaveState(...lastSaveState);
    return r;
  }

  /* Stammdaten → Angebote: anlegen, umbenennen, Regel für Artikel ohne eigenen Preis, Kundengruppen, löschen (Administrator).
     Kunden einer zugeordneten Kundengruppe sehen das Angebot ohne eigene Freischaltung (Server: customer_offers). */
  let offerEdit = null, ofDirty = false, ofKg = [], ofKunden = null, ofPick = null;
  const slug = (t) => {
    const x = fold(ausschreiben(t)).replace(/^wochenangebot\s*/, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32) || 'angebot';
    return /^e-/.test(x) || /^\d+$/.test(x) ? `angebot-${x}`.slice(0, 40) : x;   // „e-…“ gehört Einzelangeboten, reine Zahlen gehen in JSON-Schlüsseln kaputt
  };
  function openOffers() { setView('angebote'); }
  function ofReset() {
    offerEdit = kundenAngebote().map((o) => ({ ...o, gruppen: [...(o.gruppen || [])], unterangebot: o.unterangebot ? { ...o.unterangebot } : null }));   // Sonderangebote: eigener Reiter; Kopien, damit „Verwerfen“ wirkt
    offerEdit.stdPublic = stdPublic;
    offerEdit.rev = offersRev;   // Stand beim Beginn der Bearbeitung – sonst würde ein zwischendurch geladener Stand fremde Änderungen überschreiben
    ofDirty = false;
  }
  async function renderOffersView() {
    const host = $('#view-angebote');
    if (!offerEdit) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Angebote werden geladen …</div>';
    try {
      const [, g, k] = await gesperrt(host, () => Promise.all([ofDirty ? null : loadOffers(), api('kundengruppen').catch(() => ({ groups: [] })), may('kunden.sehen') ? api('kunden').catch(() => null) : null]));
      ofKg = g.groups || []; ofKunden = k ? k.customers : null;
    } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    if (!ofDirty) ofReset();
    renderOffersBody();
  }
  const kgName = (nr) => (ofKg.find((g) => g.nr === nr) || {}).name || '';
  /* Kundengruppe → Angebot (Stand der Eingabe); jede Gruppe gehört zu höchstens einem Angebot */
  const ofGruppeBei = (nr, ausser) => offerEdit.find((o, i) => i !== ausser && (o.gruppen || []).includes(nr));
  /* Wochenangebot: direkt angehakt oder automatisch (Gruppe ohne eigenes Angebot und kein Angebot direkt freigeschaltet –
     wie customer_offers_gruppe in lib/kunden.php, Inhaber 04.12.2026) */
  function ofKundenZahl(id, gruppen) {
    if (!ofKunden) return null;
    if (id === OSTD) return ofKunden.filter((c) => (c.angeboteDirekt || c.angebote || []).includes(OSTD) || (c.gruppe && !ofGruppeBei(c.gruppe, -1) && !(c.angeboteDirekt || []).length)).length;
    return ofKunden.filter((c) => (c.angeboteDirekt || c.angebote || []).includes(id) || (c.gruppe && gruppen.includes(c.gruppe))).length;
  }
  function ofChips(gruppen, key) {
    const edit = may('angebote.verwalten');
    return `<div class="of-chips">${gruppen.length ? gruppen.map((nr) => `<span class="of-chip${kgName(nr) ? '' : ' fremd'}" title="${esc(kgName(nr) || 'Kundengruppe nicht mehr vorhanden')}">${esc(nr)} · ${esc(kgName(nr) || 'nicht vorhanden')}</span>`).join('') : '<span class="muted">keine</span>'}
      ${edit ? `<button type="button" class="btn sm ghost" data-ofa="gruppen" data-ofk="${esc(key)}">${icon('users', 'sm')}${gruppen.length ? 'Ändern' : 'Zuordnen'}</button>` : ''}</div>`;
  }
  function renderOffersBody(err = '') {
    const host = $('#view-angebote');
    const admin = may('angebote.loeschen'), edit = may('angebote.verwalten');
    const kz = (id, gr) => { const n = ofKundenZahl(id, gr); return n === null ? '<span class="muted">—</span>' : fmtInt.format(n); };
    host.innerHTML = `
      <div class="st-info"><div><strong>Angebote</strong><span class="sub">Jedes Angebot hat seine eigene Artikelliste: unter „Angebot bearbeiten“ das Angebot wählen und Artikel hinzufügen oder entfernen – andere Angebote bleiben unverändert. Angebote mit „Folgt dem Wochenangebot“ (bisherige Einstellung) zeigen dagegen alle Artikel des Wochenangebots. Ein Unterangebot zeigt die Artikel eines anderen Angebots, jeder Preis plus Aufschlag in €/kg – gepflegt wird nur das Basisangebot, die Preise rechnet der Server; neue Unterangebote und Aufschläge gelten nach dem Veröffentlichen (Modul Versand). Kundenangebote sind nur nach Anmeldung sichtbar, nie auf der öffentlichen Seite. Jede Kundengruppe lässt sich genau einem Angebot zuordnen; ihre Kunden sehen dieses Angebot automatisch. Kundengruppen ohne eigenes Angebot bekommen automatisch das Wochenangebot – aber nur Kunden, bei denen kein Angebot direkt angehakt ist. Beim Kunden direkt freigeschaltete Angebote kommen jeweils hinzu; Kunden ohne Kundengruppe sehen nur diese.</span></div>
        <span class="ms-state${ofDirty ? ' saving' : ''}" id="of-state">${ofDirty ? 'Nicht gespeichert' : ''}</span></div>
      <div class="gcard of-card"><table class="etab oftab"><thead><tr><th>Angebot</th><th>Kundengruppen</th><th class="of-fb">Artikelliste</th><th class="num-s">Artikel</th><th class="num-s">Kunden</th><th class="act"></th></tr></thead><tbody>
        <tr class="of-std" data-ofk="std"><td><strong>Wochenangebot</strong><div class="sub">Standard · ${offerEdit.stdPublic ? 'öffentlich ohne Anmeldung' : 'nur für angemeldete Kunden'}</div>
          ${admin ? `<label class="check of-pub"><input type="checkbox" data-ofa-pub${offerEdit.stdPublic ? ' checked' : ''}> Öffentlich ohne Anmeldung sichtbar</label>` : ''}</td>
          <td><span class="sub of-auto">${ofKg.length ? `alle übrigen Kundengruppen (${fmtInt.format(ofKg.filter((g) => !ofGruppeBei(g.nr, -1)).length)} von ${fmtInt.format(ofKg.length)})` : 'Kundengruppen ohne eigenes Angebot'}</span></td><td class="of-fb"><span class="sub">–</span></td><td class="num-s" data-l="Artikel">${fmtInt.format(memberCount(OSTD))}</td><td class="num-s" data-l="Kunden">${kz(OSTD, [])}</td><td class="act">${kopierKnopf({ id: OSTD, name: 'Wochenangebot' })}</td></tr>
        ${offerEdit.map((o, i) => `<tr data-oi="${i}" data-ofk="${i}"><td><input class="in" data-of="name" value="${esc(o.name)}" maxlength="80" aria-label="Name des Angebots"${edit ? '' : ' disabled'}></td>
          <td>${ofChips(o.gruppen, String(i))}</td>
          <td class="of-fb">${ofArtZelle(o, i, edit)}</td>
          <td class="num-s" data-l="Artikel">${o.isNew && !o.unterangebot ? '<span class="sub">neu</span>' : fmtInt.format(ofZahl(o))}</td>
          <td class="num-s" data-l="Kunden">${o.isNew ? kz('', o.gruppen) : kz(o.id, o.gruppen)}</td>
          <td class="act">${kopierKnopf(o)}${admin || o.isNew ? `<button type="button" class="ibtn danger" data-ofa="del" aria-label="Angebot ${esc(o.name)} löschen" title="${o.isNew ? 'Entfernen' : 'Löschen'}">${icon('trash')}</button>` : ''}</td></tr>`).join('')}
      </tbody></table></div>
      ${edit && offerEdit.some((o) => o.fallback !== 'hidden' && !o.unterangebot) ? `<div class="notice of-folgt">${icon('info', 'sm')}<span>${plural(offerEdit.filter((o) => o.fallback !== 'hidden' && !o.unterangebot).length, 'Angebot folgt', 'Angebote folgen')} noch dem Wochenangebot. Mit eigener Artikelliste enthält ein Angebot nur noch Artikel mit eigenem Preis – Angebote ohne eigene Preise starten leer.</span><button type="button" class="btn sm" data-ofa="alle-eigen">Alle auf eigene Artikelliste umstellen</button></div>` : ''}
      ${offerEdit.stdPublic && offerEdit.some((o) => o.unterangebot && o.unterangebot.basis === OSTD) ? `<div class="notice">${icon('info', 'sm')}<span>Das Wochenangebot ist öffentlich: Kunden eines Unterangebots davon sehen ohne Anmeldung auch die Wochenpreise und können daraus bestellen. Für getrennte Preise „Öffentlich ohne Anmeldung sichtbar“ ausschalten oder ein Kundenangebot als Basis wählen.</span></div>` : ''}
      ${edit ? `<div class="of-actions"><button type="button" class="btn" data-ofa="add">${icon('plus')}Angebot hinzufügen</button><span class="sp"></span>
        <button type="button" class="btn" data-ofa="reset"${ofDirty ? '' : ' disabled'}>Verwerfen</button><button type="button" class="btn primary" data-ofa="save"${ofDirty ? '' : ' disabled'}>${icon('check')}Speichern</button></div>` : ''}
      <p class="form-err" id="of-err" role="alert">${esc(err)}</p>
      <p class="hint">${ofKunden ? 'Kunden = direkt freigeschaltet oder über eine zugeordnete Kundengruppe (Stand der Eingabe, vor dem Speichern).' : ''} Kundengruppen pflegen: Stammdaten → Kundengruppen; Gruppe eines Kunden: Stammdaten → Kunden.${ro ? '' : ` Artikelpreise der Warenwirtschaft importieren: <a href="${esc(IMPORTZENTRALE)}" id="of-preise-link">Verwaltung → Import</a>.`}</p>`;
  }
  /* „Kopieren“ je Angebot (nur gespeicherte Angebote; mit ungespeicherten Änderungen erst speichern – Hinweis beim Klick) */
  const kopierKnopf = (o) => (darfKopieren() && !o.isNew && !o.unterangebot ? `<button type="button" class="ibtn" data-ofa="kopieren" data-ofid="${esc(o.id)}" aria-label="Angebot ${esc(o.name)} kopieren" title="Kopieren – als neues Kundenangebot mit Preisen, Bezeichnungen, Empfehlungen und Werbung, ohne Kunden">${icon('copy')}</button>` : '');
  /* Spalte „Artikelliste“: eigene Liste, folgt dem Wochenangebot oder Unterangebot (Wert „basis:<ID>“) mit Feld „Aufschlag“.
     Basis: Wochenangebot und gespeicherte Kundenangebote, die selbst kein Unterangebot sind – die eingestellte immer. Ein
     Angebot mit eigenen Artikeln wird kein Unterangebot (der Server lehnt es ab): die Wahl ist dort gesperrt. */
  function ofArtZelle(o, i, edit) {
    const u = o.unterangebot, eigen = !o.isNew && !u && ownCount(o.id) > 0;
    const basen = [{ id: OSTD, name: 'Wochenangebot' }, ...offerEdit.filter((x, k) => k !== i && !x.isNew && !x.unterangebot)];
    if (u && !basen.some((b) => b.id === u.basis)) basen.push({ id: u.basis, name: u.basis });
    const opt = (v, text, sel, attr = '') => `<option value="${esc(v)}"${sel ? ' selected' : ''}${attr}>${esc(text)}</option>`;
    return `<select class="in" data-of="fallback" aria-label="Artikelliste"${edit ? '' : ' disabled'}>${opt('hidden', 'Eigene Artikelliste', !u && o.fallback === 'hidden')}${opt('standard', 'Folgt dem Wochenangebot', !u && o.fallback !== 'hidden')}
      ${basen.map((b) => opt('basis:' + b.id, `Unterangebot von „${ohneWochenangebot(b.name)}“`, u && u.basis === b.id, eigen ? ' disabled title="Hat eigene Artikel – Unterangebot nur für neue oder leere Angebote"' : ` title="${esc(b.name)}"`)).join('')}</select>
      ${u ? `<label class="of-auf"><span>Aufschlag</span><input class="in" type="number" data-of="aufschlag" value="${esc(u.aufschlag ?? '')}" min="0" max="100" step="0.01" inputmode="decimal" placeholder="0,20" aria-label="Aufschlag in €/kg für ${esc(o.name)}"${edit ? '' : ' disabled'}><span>€/kg</span></label>` : ''}`;
  }
  /* Artikelzahl einer Zeile; Unterangebot: die seines Basisangebots (Stand der Eingabe) */
  function ofZahl(o) {
    const b = o.unterangebot && o.unterangebot.basis;
    if (!b) return ofArtikel(o.id, o.fallback);
    const x = offerEdit.find((y) => y.id === b);
    return b === OSTD ? memberCount(OSTD) : x ? ofArtikel(x.id, x.fallback) : 0;
  }
  /* Artikel eines Angebots mit der (noch nicht gespeicherten) Regel aus der Eingabe */
  function ofArtikel(id, fallback) {
    if (!model) return 0;
    return model.items.filter((i) => { const v = i.variants && i.variants[id]; return fallback === 'hidden' ? !!v && v.status !== 'hidden' : !(v && v.status === 'hidden'); }).length;
  }
  function ofMark() { ofDirty = true; const s = $('#of-state'); if (s) { s.textContent = 'Nicht gespeichert'; s.className = 'ms-state saving'; } for (const b of $$('#view-angebote [data-ofa="save"], #view-angebote [data-ofa="reset"]')) b.disabled = false; }
  const ofGruppenVon = (key) => offerEdit[+key].gruppen;
  /* Kundengruppen wählen */
  const dlgOfG = $('#dlg-of-gruppen');
  function openOfGruppen(key) {
    const name = offerEdit[+key].name;
    ofPick = { key, sel: new Set(ofGruppenVon(key)), q: '' };
    const nKunden = (nr) => (ofKunden ? ofKunden.filter((c) => c.gruppe === nr).length : null);
    const fremd = [...ofPick.sel].filter((nr) => !ofKg.some((g) => g.nr === nr));
    const belegt = (nr) => (ofPick.sel.has(nr) ? null : ofGruppeBei(nr, +key));
    $('#of-gruppen-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="ofg-title">Kundengruppen für „${esc(name)}“</h2><p>Kunden dieser Gruppen sehen das Angebot nach der Anmeldung automatisch. Gruppen, die schon einem anderen Angebot zugeordnet sind, sind gesperrt.</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        ${ofKg.length ? `<div class="search">${icon('search')}<input id="ofg-q" type="search" autocomplete="off" placeholder="Gruppe finden: Nummer, Bezeichnung …" aria-label="Kundengruppen suchen"></div>
        <div class="ofg-bar"><span class="sub" id="ofg-n"></span><button type="button" class="link-btn" data-ofg="none">Keine</button></div>
        <ul class="ofg-list">${[...ofKg, ...fremd.map((nr) => ({ nr, name: 'nicht mehr vorhanden', fremd: true }))].map((g) => `<li data-hay="${esc(SU.heu(g.nr, g.name))}"${belegt(g.nr) ? ' class="belegt"' : ''}><label class="check"><input type="checkbox" value="${esc(g.nr)}"${ofPick.sel.has(g.nr) ? ' checked' : ''}${belegt(g.nr) ? ' disabled' : ''}> <span class="muted">${esc(g.nr)}</span> ${esc(g.name)}${nKunden(g.nr) ? ` <small class="muted">· ${plural(nKunden(g.nr), 'Kunde', 'Kunden')}</small>` : ''}${belegt(g.nr) ? ` <small class="ofg-bei">bei „${esc(belegt(g.nr).name)}“</small>` : ''}</label></li>`).join('')}</ul>`
          : '<p class="hint">Noch keine Kundengruppen angelegt – bitte zuerst unter Stammdaten → Kundengruppen importieren.</p>'}
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Abbrechen</button><button type="button" class="btn primary" data-ofg="ok"${ofKg.length ? '' : ' disabled'}>${icon('check')}Übernehmen</button></div>`;
    ofgCount();
    dlgOfG.showModal();
    const q = $('#ofg-q'); if (q) q.focus();
  }
  function ofgCount() { const n = $('#ofg-n'); if (n) n.textContent = `${plural(ofPick.sel.size, 'Gruppe', 'Gruppen')} gewählt`; }
  $('#of-gruppen-body').addEventListener('input', (e) => {
    if (e.target.id !== 'ofg-q') return;
    const toks = SU.woerter(e.target.value);
    for (const li of $$('#of-gruppen-body .ofg-list li')) li.hidden = !SU.passt(toks, li.dataset.hay);
  });
  $('#of-gruppen-body').addEventListener('change', (e) => {
    if (e.target.type !== 'checkbox') return;
    if (e.target.checked) ofPick.sel.add(e.target.value); else ofPick.sel.delete(e.target.value);
    ofgCount();
  });
  $('#of-gruppen-body').addEventListener('click', (e) => {
    if (e.target.closest('[data-close]')) { dlgOfG.close(); return; }
    const a = e.target.closest('[data-ofg]')?.dataset.ofg;
    if (a === 'none') { ofPick.sel.clear(); for (const x of $$('#of-gruppen-body .ofg-list input:not(:disabled)')) x.checked = false; ofgCount(); return; }
    if (a === 'ok') {
      const list = [...ofPick.sel].sort((x, y) => x.localeCompare(y, 'de', { numeric: true }));
      offerEdit[+ofPick.key].gruppen = list;
      dlgOfG.close(); ofMark(); renderOffersBody();
    }
  });
  const ofFeld = (o, el) => { if (el.dataset.of === 'aufschlag') o.unterangebot.aufschlag = el.value; else o[el.dataset.of] = el.value; ofMark(); };
  $('#view-angebote').addEventListener('input', (e) => {
    const tr = e.target.closest('[data-oi]');
    if (tr && e.target.dataset.of) ofFeld(offerEdit[+tr.dataset.oi], e.target);
  });
  $('#view-angebote').addEventListener('change', (e) => {
    if (e.target.matches('[data-ofa-pub]')) { offerEdit.stdPublic = e.target.checked; ofMark(); renderOffersBody(); return; }
    const tr = e.target.closest('[data-oi]');
    if (tr && e.target.dataset.of === 'fallback') {   // Artikelliste oder Unterangebot (Wert „basis:<ID>“)
      const o = offerEdit[+tr.dataset.oi], v = e.target.value;
      if (v.startsWith('basis:')) { o.unterangebot = { basis: v.slice(6), aufschlag: o.unterangebot ? o.unterangebot.aufschlag : '' }; o.fallback = 'hidden'; } else { o.unterangebot = null; o.fallback = v; }
      ofMark(); renderOffersBody();
      if (o.unterangebot) $(`#view-angebote tr[data-oi="${tr.dataset.oi}"] [data-of="aufschlag"]`)?.focus();
      return;
    }
    if (tr && e.target.dataset.of) ofFeld(offerEdit[+tr.dataset.oi], e.target);
  });
  $('#view-angebote').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-ofa]');
    if (!b) return;
    const a = b.dataset.ofa;
    if (a === 'gruppen') { openOfGruppen(b.dataset.ofk); return; }
    if (a === 'kopieren') { kopieOeffnen(b.dataset.ofid); return; }
    if (a === 'reset') { ofReset(); renderOffersBody(); return; }
    if (a === 'alle-eigen') {
      for (const o of offerEdit) o.fallback = 'hidden';
      ofMark(); renderOffersBody();
      return;
    }
    if (a === 'add') {
      offerEdit.push({ id: '', name: 'Wochenangebot ', fallback: 'hidden', gruppen: [], isNew: true });
      ofMark(); renderOffersBody();
      const inp = $$('#view-angebote [data-of="name"]').pop(); inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length);
      return;
    }
    if (a === 'del') {
      const i = +b.closest('[data-oi]').dataset.oi, o = offerEdit[i];
      if (!o.isNew) {
        const n = ownCount(o.id);
        if (!(await confirmBox('Angebot löschen?', `„${esc(o.name)}“ wird beim Speichern gelöscht${n ? ` – mit ${plural(n, 'Artikel', 'Artikeln')} mit eigenem Preis` : ''}. Das lässt sich nicht rückgängig machen.`, 'Löschen', true))) return;
      }
      offerEdit.splice(i, 1);
      ofMark(); renderOffersBody();
      return;
    }
    if (a === 'save') {
      // Umstellung auf eigene Artikelliste wirkt sofort für die Kunden: vorher zeigen, was dann im Angebot steht
      const um = offerEdit.filter((o) => !o.isNew && !o.unterangebot && o.fallback === 'hidden' && (offerDef(o.id) || {}).fallback !== 'hidden');
      if (um.length) {
        const zeile = (o) => { const n = ofArtikel(o.id, 'hidden'); return `• ${esc(o.name)}: ${n ? plural(n, 'Artikel', 'Artikel') : '<strong>leer</strong>'}`; };
        if (!(await confirmBox('Auf eigene Artikelliste umstellen?', `Diese Angebote enthalten danach nur noch Artikel mit eigenem Preis (Stand Entwurf):<br>${um.map(zeile).join('<br>')}<br>Kunden sehen die Umstellung <strong>sofort</strong> nach dem Speichern. Artikel fügen Sie danach unter „Angebot bearbeiten“ hinzu und veröffentlichen.`, 'Speichern', true))) return;
      }
      const used = new Set(offers.map((o) => o.id));   // auch Sonderangebote: deren IDs sind vergeben
      const list = offerEdit.map((o) => {
        let id = o.id;
        if (!id) { const base = slug(o.name); id = base; let k = 2; while (used.has(id) || id === OSTD) id = `${base}-${k++}`; used.add(id); }
        return { id, name: C.clean(o.name), fallback: o.fallback === 'hidden' ? 'hidden' : 'standard', gruppen: o.gruppen || [], unterangebot: o.unterangebot ? { basis: o.unterangebot.basis, aufschlag: o.unterangebot.aufschlag === '' ? null : +o.unterangebot.aufschlag } : null };   // leer: der Server meldet es
      });
      b.disabled = true;
      try {
        const body = { rev: offerEdit.rev, offers: list };
        if (may('angebote.loeschen')) body.stdPublic = !!offerEdit.stdPublic;
        const r = await gesperrt($('#view-angebote'), () => api('offers_save', { body }));
        const dropped = angeboteUebernehmen(r);
        ofReset();
        const offen = r.offers.some((o) => JSON.stringify(o.unterangebot || null) !== JSON.stringify(o.unterangebotVeroeffentlicht || null));
        toast('Angebote gespeichert.' + (offen ? ' Unterangebote gelten nach dem Veröffentlichen (Modul Versand).' : ''), offen ? 6000 : undefined);
        if (dropped) changed({ render: true });
        renderOffersBody();
      } catch (ex) { b.disabled = false; renderOffersBody(ex.message); }
    }
  });

  /* Neue Angebotsliste vom Server übernehmen (offers_save, Sonderangebote anlegen/löschen): Einträge gelöschter Angebote fallen aus
     dem Entwurf (Preise, Bezeichnungen, Gruppen, Empfehlungen; der Server verwirft sie beim nächsten Speichern ohnehin). true = Entwurf geändert */
  function angeboteUebernehmen(r) {
    offers = r.offers; offersRev = r.rev; stdPublic = r.stdPublic !== false;
    const gone = new Set([OSTD, ...offers.map((o) => o.id)]);
    let dropped = false;
    // Schlüssel gelöschter Angebote aus x[feld] entfernen; ein leeres Objekt fällt weg
    const ohneGeloeschte = (x, feld) => {
      if (!x || !x[feld]) return;
      for (const k of Object.keys(x[feld])) if (!gone.has(k)) { delete x[feld][k]; dropped = true; }
      if (!Object.keys(x[feld]).length) delete x[feld];
    };
    for (const it of model ? model.items : []) {
      for (const feld of ['variants', 'namen', 'gruppen', 'stellen']) ohneGeloeschte(it, feld);
      ohneGeloeschte(it.sale, 'offers');
    }
    if (model && model.meta.werbung) for (const k of Object.keys(model.meta.werbung)) if (!gone.has(k)) { delete model.meta.werbung[k]; dropped = true; }
    if (model && model.meta.werbung && !Object.keys(model.meta.werbung).length) delete model.meta.werbung;
    if (!waehlbar(curOffer)) curOffer = OSTD;
    if (model) { diff = C.diffOffers(published, model); renderOfferBar(); renderGroups(); renderChanges(); updatePublishBtn(); }
    return dropped;
  }

  /* Artikelpreise der Warenwirtschaft (CSV „Artikelpreise“: Preis-Art; Kundengruppe; Artikel; Preis) – Leser der Importart
     „angebot_preise“ der Importzentrale (Verwaltung → Import, IMPORT_LESER unten). Zuordnung zu den Angeboten, Vorschau und
     Übernahme in den Entwurf macht der Server (module/angebot/import.php). Zeilen ohne Preis werden übersprungen,
     unlesbare Preise sind Fehlerzeilen. */
  function preiseAusCsv(buf) {
    const rows = window.WA.csvZeilen(window.WA.csvText(buf));
    if (!rows.length) throw new Error('Die Datei ist leer.');
    const kopf = rows[0].map((c) => fold(c).replace(/[^a-z0-9]/g, ''));
    const sp = (...n) => kopf.findIndex((k) => n.includes(k));
    const iArt = sp('artikel', 'artikelnummer', 'nummer'), iGr = sp('kundengruppe', 'gruppe'), iPr = sp('preis', 'vk', 'vkpreis');
    if (iArt < 0 || iPr < 0 || iGr < 0) throw new Error('Spalten „Kundengruppe“, „Artikel“ und „Preis“ nicht gefunden. Erwartet wird die Artikelpreis-Liste der Warenwirtschaft (Preis-Art; Kundengruppe; Artikel; Preis).');
    const preise = [], fehler = [];
    let leer = 0;
    rows.slice(1).forEach((r, i) => {
      const code = (r[iArt] || '').trim(), gruppe = (r[iGr] || '').trim(), roh = (r[iPr] || '').trim();
      if (!code) return;
      if (!roh) { leer++; return; }
      const p = C.parsePrice(roh);
      if (p.status !== 'value') { fehler.push({ zeile: i + 2, schluessel: code, text: `Preis „${roh}“ nicht lesbar – nicht übernommen` }); return; }
      preise.push({ zeile: i + 2, code, gruppe, preis: p.value });
    });
    if (!preise.length) throw new Error('Keine Preise in der Datei gefunden.');
    return { preise, leer, fehler };
  }

  /* Aus anderem Angebot übernehmen: Artikel und Preise eines anderen Angebots in das gewählte Angebot,
     optional mit Auf-/Abschlag. Nimmt die Artikel in dieses Angebot auf; das Quellangebot bleibt unverändert.
     Welche Artikel: Liste des Quellangebots mit Häkchen und Suche (13.11.2026, Sonderangebote) – für ein Sonderangebot ist
     zunächst nichts gewählt (meist nur wenige Artikel), sonst alle (bisheriges Verhalten). */
  const dlgCopy = $('#dlg-offer-copy');
  let ocWahl = new Set(), ocQ = '';
  const ocQuelle = (src) => model.items.filter((it) => { const p = effPrice(it, src); return p && (p.status === 'value' || p.status === 'request'); });
  function ocListe(src, neu) {
    const l = inReihenfolge(ocQuelle(src), src);
    if (neu) { ocWahl = istSonder(curOffer) ? new Set() : new Set(l.map((it) => it.id)); ocQ = ''; const q = $('#oc-q'); if (q) q.value = ''; }
    const gName = new Map(model.groups.map((g) => [g.id, g.name])), toks = SU.woerter(ocQ);
    let letzte = null;
    const zeilen = l.map((it) => {
      const g = gName.get(gruppeIn(it, src)) || '', p = effPrice(it, src), hier = inOffer(it, curOffer);
      const kopf = g !== letzte ? `<li class="oc-g">${esc(g)}</li>` : '';
      letzte = g;
      return `${kopf}<li data-hay="${esc(SU.heu(it.code, nameIn(it, src), g))}"><label class="check"><input type="checkbox" value="${esc(it.id)}"${ocWahl.has(it.id) ? ' checked' : ''}><span class="oc-nr">${esc(it.code || '—')}</span><span class="oc-nm">${esc(nameIn(it, src))}${hier ? ' <small class="muted">· schon hier</small>' : ''}</span><span class="oc-p">${esc(priceShort(p))}</span></label></li>`;
    });
    $('#oc-list').innerHTML = zeilen.join('') || '<li class="oc-leer">Dieses Angebot enthält keine Artikel mit Preis.</li>';
    for (const li of $$('#oc-list li[data-hay]')) li.hidden = !SU.passt(toks, li.dataset.hay);
    for (const li of $$('#oc-list li.oc-g')) { let n = li.nextElementSibling, sicht = false; while (n && !n.classList.contains('oc-g')) { if (!n.hidden) sicht = true; n = n.nextElementSibling; } li.hidden = !sicht; }
    ocZahl(l.length);
  }
  function ocZahl(n) {
    const z = $('#oc-n'); if (z) z.textContent = `${fmtInt.format(ocWahl.size)} von ${fmtInt.format(n ?? ocQuelle($('#offer-copy-body [name=src]').value).length)} gewählt`;
    const b = $('#offer-copy-body button[type=submit]'); if (b) b.disabled = !ocWahl.size;
  }
  function openCopy() {
    if (ro) return;
    const ids = [OSTD, ...offers.filter((o) => angebotZeigen(o) && waehlbar(o.id)).map((o) => o.id)].filter((id) => id !== curOffer);
    if (!ids.length) { toast('Es gibt kein weiteres Angebot.'); return; }
    $('#offer-copy-body').innerHTML = `<div class="dlg-head"><div><h2 id="oc-title">Aus anderem Angebot übernehmen</h2><p>Ziel: <strong>${esc(offerName(curOffer))}</strong>. Übernommene Artikel stehen danach mit eigenem Preis in diesem Angebot und lassen sich einzeln ändern oder entfernen. Das andere Angebot bleibt unverändert.</p></div><button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body form-grid two">
        <label class="fld"><span>Aus Angebot</span><select name="src">${ids.map((id) => `<option value="${esc(id)}">${esc(offerName(id))} (${fmtInt.format(memberCount(id))})</option>`).join('')}</select></label>
        <label class="fld"><span>Auf-/Abschlag in %</span><input name="pct" type="number" step="0.5" value="0" inputmode="decimal"></label>
        <label class="fld"><span>Runden auf</span><select name="round"><option value="0.01">0,01 €</option><option value="0.05" selected>0,05 €</option><option value="0.1">0,10 €</option></select></label>
        <label class="fld"><span>Vorhandene Preise</span><select name="mode"><option value="empty">nur Artikel, die hier fehlen${curOffer === OSTD ? '' : ' oder keinen eigenen Preis haben'}</option><option value="all">auch hier vorhandene überschreiben</option></select></label>
        <div class="span2 so-feld oc-art"><span class="so-lbl">Artikel <small id="oc-n"></small></span>
          <div class="oc-bar"><div class="search">${icon('search')}<input id="oc-q" type="search" autocomplete="off" placeholder="Artikel finden: Nummer, Bezeichnung, Gruppe …" aria-label="Artikel des Quellangebots suchen"></div>
            <button type="button" class="link-btn" data-oc="alle">Alle</button><button type="button" class="link-btn" data-oc="keine">Keine</button></div>
          <ul class="oc-list" id="oc-list" aria-label="Artikel des Quellangebots"></ul></div>
        <p class="hint span2">Gerundet wird nur mit Auf-/Abschlag – ohne werden die Preise unverändert übernommen. „Auf Anfrage“ wird übernommen, Artikel ohne Preis werden übersprungen. Mit „Rückgängig“ lässt sich die Übernahme zurücknehmen.</p>
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('copy')}Übernehmen</button></div>`;
    ocListe(ids[0], true);
    dlgCopy.showModal();
  }
  $('#offer-copy-body').addEventListener('change', (e) => {
    if (e.target.name === 'src') { ocListe(e.target.value, true); return; }
    if (e.target.closest('#oc-list') && e.target.type === 'checkbox') { if (e.target.checked) ocWahl.add(e.target.value); else ocWahl.delete(e.target.value); ocZahl(); }
  });
  $('#offer-copy-body').addEventListener('input', (e) => { if (e.target.id === 'oc-q') { ocQ = e.target.value; ocListe($('#offer-copy-body [name=src]').value, false); } });
  $('#offer-copy-body').addEventListener('click', (e) => {
    const a = e.target.closest('[data-oc]')?.dataset.oc;
    if (!a) return;
    // Alle/Keine wirken auf die sichtbaren (gefundenen) Artikel
    for (const x of $$('#oc-list li[data-hay]:not([hidden]) input')) { x.checked = a === 'alle'; if (x.checked) ocWahl.add(x.value); else ocWahl.delete(x.value); }
    ocZahl();
  });
  $('#offer-copy-body').addEventListener('submit', (e) => {
    e.preventDefault();
    const f = e.target.elements, src = f.src.value, pct = Number(String(f.pct.value).replace(',', '.')) || 0, step = Number(f.round.value), all = f.mode.value === 'all';
    if (Math.abs(pct) > 50) { toast('Auf-/Abschlag bitte zwischen −50 und +50 %.'); return; }
    if (!ocWahl.size) { toast('Bitte mindestens einen Artikel wählen.'); return; }
    pushUndo();
    let n = 0;
    const neuHier = [];
    for (const it of model.items) {
      if (!ocWahl.has(it.id)) continue;
      const p = effPrice(it, src);   // null = nicht im Quellangebot
      if (!p || (p.status !== 'value' && p.status !== 'request')) continue;
      const hier = inOffer(it, curOffer), eigen = curOffer === OSTD ? hier : !!(it.variants && it.variants[curOffer] && it.variants[curOffer].status !== 'hidden');
      if (eigen && !all) continue;
      // ohne Auf-/Abschlag unverändert kopieren; Quotient vor dem Runden glätten: 5,50 € −5 % / 0,05 ergibt binär 104,4999… statt 104,5 (wie rundeWieServer in frontend.js)
      const np = p.status === 'value' ? { status: 'value', value: pct ? Math.round(glatt(p.value * (1 + pct / 100) / step) * step * 100) / 100 : p.value } : { status: 'request' };
      if (!hier) { empfehlungNichtUebernehmen(it, curOffer); neuHier.push(it); }
      aufnehmen(it, curOffer, np);
      invalid.delete(it.id + '|' + curOffer);
      n++;
    }
    inEigeneGruppen(curOffer, neuHier);
    dlgCopy.close();
    changed({ render: true });
    toast(n ? `${plural(n, 'Artikel', 'Artikel')} aus „${offerShort(src)}“ übernommen${pct ? ` (${F.veraenderung(pct / 100)})` : ''}.` : 'Keine Artikel übernommen.');
  });

  /* ======================= Vorschau =======================
     Fenster im Eingabebereich mit der echten Angebotsseite (iframe, gleiche Adresse, ?vorschau=1&eingebettet=1): Entwurf
     des gewählten Angebots genau so, wie Kunden ihn nach dem Veröffentlichen sehen. Angebot und Darstellung (Computer/
     Handy) umschaltbar; Schließen führt zurück in den Editor. Die Seite liest den gespeicherten Entwurf (vorher speichern). */
  const dlgPv = $('#dlg-vorschau');
  let pvOffer = OSTD, pvDev = store.get('vorschauGeraet', 'desktop') === 'mobil' ? 'mobil' : 'desktop';
  const pvUrl = (oid, tab) => angebotsseite('?vorschau=1' + (tab ? '' : '&eingebettet=1') + (oid !== OSTD ? '&angebot=' + encodeURIComponent(oid) : '') + (tab ? '' : '&t=' + Date.now()));
  function pvFuss() {
    const n = pendingCount();
    $('#pv-stand').innerHTML = n ? `<span class="pv-dot"></span>${published ? plural(n, 'Änderung', 'Änderungen') + ' noch nicht veröffentlicht' : 'Noch nichts veröffentlicht'}`
      : 'Keine unveröffentlichten Änderungen – entspricht der veröffentlichten Fassung';
    const b = $('#pv-versand');
    if (b) b.hidden = !n || ro;
  }
  function pvLaden() {
    const st = $('#pv-stage');
    st.className = 'pv-stage ' + pvDev;
    st.classList.add('laden');
    const f = $('#pv-frame');
    f.src = pvUrl(pvOffer);
    $('#pv-tab').href = pvUrl(pvOffer, true);
    for (const b of $$('#vorschau-body [data-pv-dev]')) b.setAttribute('aria-pressed', b.dataset.pvDev === pvDev);
  }
  async function openVorschau(oid) {
    if (!model) return;
    pvOffer = knownOffer(oid) ? oid : OSTD;
    if (document.activeElement && document.activeElement.matches('.in')) document.activeElement.dispatchEvent(new Event('change', { bubbles: true }));
    const ids = [OSTD, ...offers.filter((o) => angebotZeigen(o) || o.id === pvOffer).map((o) => o.id)];
    $('#vorschau-body').innerHTML = `
      <div class="dlg-head pv-head">
        <div class="pv-t"><h2 id="pv-title">Vorschau</h2><p>Entwurf · so sehen Kunden das Angebot nach dem Veröffentlichen</p></div>
        <label class="pv-sel"><span class="sr-only">Angebot</span><select id="pv-offer" aria-label="Angebot für die Vorschau">${ids.map((id) => `<option value="${esc(id)}"${id === pvOffer ? ' selected' : ''}>${esc(offerName(id))} (${fmtInt.format(memberCount(id))})</option>`).join('')}</select></label>
        <div class="seg pv-dev" role="group" aria-label="Darstellung"><button type="button" data-pv-dev="desktop" aria-pressed="${pvDev === 'desktop'}">${icon('monitor', 'sm')}Computer</button><button type="button" data-pv-dev="mobil" aria-pressed="${pvDev === 'mobil'}">${icon('phone', 'sm')}Handy</button></div>
        <a class="btn sm ghost pv-tab" id="pv-tab" href="#" target="_blank" rel="noopener" title="Vorschau in einem eigenen Tab öffnen">${icon('link', 'sm')}Neuer Tab</a>
        <button class="btn icon ghost" type="button" data-close aria-label="Vorschau schließen">${icon('x')}</button>
      </div>
      <div class="pv-main"><div class="pv-stage ${pvDev} laden" id="pv-stage"><iframe id="pv-frame" title="Vorschau der Angebotsseite"></iframe><div class="pv-laden"><div class="spinner"></div>Vorschau wird geladen …</div></div></div>
      <div class="dlg-foot pv-foot"><span class="pv-stand" id="pv-stand"></span><span class="spacer"></span>
        <button type="button" class="btn" id="pv-drucken" title="Diese Vorschau drucken oder als PDF speichern (Angebotsansicht)">${icon('print')}Drucken</button>
        <button type="button" class="btn" data-close>Zurück zum Editor</button>
        ${may('versand.zugang') ? `<a class="btn primary" id="pv-versand" href="${VERSAND}" hidden title="Veröffentlichen und an Kunden senden: im Modul Versand">${icon('send')}Zum Versand</a>` : ''}</div>`;
    $('#pv-frame').addEventListener('load', () => { const st = $('#pv-stage'); if (st) st.classList.remove('laden'); });
    pvFuss();
    if (!dlgPv.open) dlgPv.showModal();
    if (unsaved()) { $('#pv-stand').textContent = 'Speichert den Entwurf …'; try { await saveNow(); } catch { /* Hinweis im Speicherstand */ } pvFuss(); }
    pvLaden();
  }
  $('#vorschau-body').addEventListener('change', (e) => { if (e.target.id === 'pv-offer') { pvOffer = e.target.value; pvLaden(); } });
  $('#vorschau-body').addEventListener('click', (e) => {
    const d = e.target.closest('[data-pv-dev]');
    if (d) { pvDev = d.dataset.pvDev; store.set('vorschauGeraet', pvDev); $('#pv-stage').classList.toggle('mobil', pvDev === 'mobil'); $('#pv-stage').classList.toggle('desktop', pvDev !== 'mobil'); for (const b of $$('#vorschau-body [data-pv-dev]')) b.setAttribute('aria-pressed', b.dataset.pvDev === pvDev); return; }
    if (e.target.closest('#pv-drucken')) { try { $('#pv-frame').contentWindow.print(); } catch { toast('Die Vorschau ist noch nicht geladen.'); } return; }   // druckt nur die Vorschau (ihre Druckfassung), nicht den Eingabebereich
  });
  dlgPv.addEventListener('close', () => { const f = $('#pv-frame'); if (f) f.src = 'about:blank'; });

  /* ======================= Liste der unveröffentlichten Änderungen =======================
     Veröffentlicht wird im Modul Versand. Dieses Fenster zeigt nur noch die Änderungen mit „Rückgängig“ je Zeile und ist
     ausgeschaltet (AENDERUNGSLISTE_IM_ANGEBOT, siehe offenHTML) – der Knopf dazu erscheint dann in der Statuszeile. */
  const dlgPublish = $('#dlg-publish');
  function openPublish() {
    if (!AENDERUNGSLISTE_IM_ANGEBOT || ro) return;
    const v = C.validateModel(model);
    if (invalid.size) v.errors.unshift(`${plural(invalid.size, 'Preis ist', 'Preise sind')} nicht lesbar – bitte korrigieren (rot markiert).`);
    const before = new Map(Object.entries(diff.before));
    const byId = new Map(model.items.map((i) => [i.id, i]));
    const list = (ids, fn, max = 12) => {
      const arr = ids.map((x) => (typeof x === 'string' ? byId.get(x) : x)).filter(Boolean);
      return `<ul class="plist">${arr.slice(0, max).map(fn).join('')}${arr.length > max ? `<li><span>… und ${arr.length - max} weitere</span><span></span></li>` : ''}</ul>`;
    };
    const sec = (title, html) => `<h3 class="d-h"><span>${title}</span></h3>${html}`;
    // je Angebot, in dem die Bearbeitung liegt, ein eigenes „Rückgängig“ (jedes Angebot für sich)
    const rvBearbeitet = (o, it) => { const b = o ? bearbeitetIn(o, it) : [], l = b.length ? b : [OSTD]; return l.map((oid) => rv('changed', it.id + '|' + oid, l.length > 1 ? offerShort(oid) : '')).join(''); };
    const rv = (kind, id, wo = '') => `<button type="button" class="btn sm ghost rv-btn" data-rv="${kind}" data-rid="${esc(id)}" title="Diese Änderung${wo ? ` in „${esc(wo)}“` : ''} zurücknehmen">${icon('undo', 'sm')}Rückgängig${wo ? ` <small>${esc(wo)}</small>` : ''}</button>`;
    let body = '';
    if (v.errors.length) body += sec('Bitte zuerst korrigieren', `<ul class="plist">${v.errors.map((e) => `<li class="err"><span>${esc(e)}</span><span></span></li>`).join('')}</ul>`);
    if (!published) body += `<p class="notice">Erste Veröffentlichung: ${plural(model.items.length, 'Artikel', 'Artikel')} in ${plural(model.groups.length, 'Gruppe', 'Gruppen')}.</p>`;
    else {
      if (metaChanged()) body += sec('Kopfdaten', `<ul class="plist"><li><span>KW ${esc(published.meta.week)}/${esc(published.meta.year)} → KW ${esc(model.meta.week)}/${esc(model.meta.year)}</span><span>${esc(model.meta.notice || '')}</span>${rv('meta', 'meta')}</li></ul>`);
      if (diff.priceChanged.length) body += sec(`Preisänderungen (${diff.priceChanged.length})`, list(diff.priceChanged, (it) => `<li><span>${esc(it.code || '—')} · ${esc(it.name)}</span><span>${esc(priceShort(before.get(it.id).price))} → <strong>${esc(priceShort(it.price))}</strong></span>${rv('price', it.id)}</li>`, 50));
      if (diff.added.length) body += sec(`Neu (${diff.added.length})`, list(diff.added, (it) => `<li><span>${esc(it.code || '—')} · ${esc(it.name)}</span><span>${esc(inOffer(it, OSTD) ? priceShort(it.price) : 'nur in ' + (offersOf(it).map(offerShort).join(', ') || 'keinem Angebot'))}</span>${rv('added', it.id)}</li>`, 50));
      if (diff.changed.length) body += sec(`Bearbeitet (${diff.changed.length})`, list(diff.changed, (it) => `<li><span>${esc(it.code || '—')} · ${esc(it.name)}${changedFields(before.get(it.id), it)}</span><span>${esc(gById(it.groupId)?.name || '')}</span>${rvBearbeitet(before.get(it.id), it)}</li>`, 50));
      if (diff.removed.length) body += sec(`Entfernt (${diff.removed.length})`, list(diff.removed, (it) => `<li><span>${esc(it.code || '—')} · ${esc(it.name)}</span><span>${esc(priceShort(it.price))}</span>${rv('removed', it.id)}</li>`, 50));
      const vc = vChanges();
      if (vc.length) body += sec(`Angebotspreise (${vc.length})`, `<ul class="plist">${vc.slice(0, 80).map((c) => { const it = byId.get(c.id); return it ? `<li><span><b class="ob-tag">${esc(offerShort(c.offer))}</b> ${esc(it.code || '—')} · ${esc(it.name)}</span><span>${esc(variantShort(c.from, c.offer))} → <strong>${esc(variantShort(c.to, c.offer))}</strong></span>${rv('variant', c.id + '|' + c.offer)}</li>` : ''; }).join('')}${vc.length > 80 ? `<li><span>… und ${vc.length - 80} weitere</span><span></span></li>` : ''}</ul>`);
      const sc = sChanges();
      if (sc.length) body += sec(`Empfehlungen (${sc.length})`, `<ul class="plist">${sc.slice(0, 80).map((c) => { const it = byId.get(c.id); return it ? `<li><span>${esc(it.code || '—')} · ${esc(it.name)}</span><span>${esc(saleText(c.from))} → <strong>${esc(saleText(c.to))}</strong></span>${rv('sale', c.id)}</li>` : ''; }).join('')}</ul>`);
      const wc = wChanges();
      if (wc.length) body += sec(`Werbung (${wc.length})`, `<ul class="plist">${wc.map((oid) => { const w = werbungVon(oid); return `<li><span><b class="ob-tag">${esc(offerShort(oid))}</b> ${w ? esc(werbBloecke(w).map((b, i) => b.titel || (i ? window.WA.werbung.TITEL2 : window.WA.werbung.TITEL)).join(' · ')) : 'Werbung beendet'}</span><span>${w ? esc(plural(werbArtikelZahl(w), 'Artikel', 'Artikel')) : ''}</span>${rv('werbung', oid)}</li>`; }).join('')}</ul>`);
      const ab = aufbauGeaendert();   // Reihenfolge/Bereiche (Knopf „Editor“, ↑/↓); mit Angebotskategorien ordnen die Stammdaten
      if (ab) body += sec('Aufbau', `<ul class="plist"><li><span>Reihenfolge der Bereiche, Gruppen oder Artikel geändert</span><span>Zurücknehmen gilt für alle Angebote</span>${kategorienAktiv() ? '' : rv('aufbau', 'aufbau')}</li></ul>`);
      if (!metaChanged() && !diff.priceChanged.length && !diff.added.length && !diff.changed.length && !diff.removed.length && !vc.length && !sc.length && !wc.length && !ab) body += '<p class="notice">Keine Änderungen gegenüber der veröffentlichten Fassung.</p>';
    }
    if (v.warnings.length) body += `<p class="hint">${v.warnings.map(esc).join('<br>')}</p>`;
    $('#publish-body').innerHTML = `<div class="dlg-head"><div><h2 id="pub-title">Unveröffentlichte Änderungen</h2><p>Einzelne Änderungen lassen sich hier zurücknehmen. Veröffentlicht wird im Modul Versand.</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">${body}</div>
      <div class="dlg-foot"><span class="left">${zumVersand('Zum Versand')}</span><button type="button" class="btn" data-close>Schließen</button></div>`;
    dlgPublish.showModal();
  }
  const FIELD_LABEL = { code: 'Art.-Nr.', name: 'Bezeichnung', category: 'Fleischart', origin: 'Herkunft', condition: 'Zustand' };
  function changedFields(o, it) {
    if (!o) return '';
    const f = Object.keys(FIELD_LABEL).filter((k) => (o[k] || '') !== (it[k] || '')).map((k) => `${FIELD_LABEL[k]}: ${o[k] || '—'} → ${it[k] || '—'}`);
    // Bezeichnung und Gruppe je Angebot (wie die Änderungsliste des Servers, changes_between)
    for (const [feld, titel, text] of [['namen', 'Bezeichnung', (v) => v], ['gruppen', 'Gruppe', (v) => (gById(v) || published.groups.find((g) => g.id === v) || {}).name || v]]) {
      const a = o[feld] || {}, b = it[feld] || {};
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) if (a[k] !== b[k]) f.push(`${titel} ${offerShort(k)}: ${a[k] ? text(a[k]) : 'wie Basis'} → ${b[k] ? text(b[k]) : 'wie Basis'}`);
    }
    return f.length ? `<span class="rv-f">${f.map(esc).join(' · ')}</span>` : '';
  }
  /* Angebote, in denen eine Bearbeitung (Zeile „Bearbeitet“) liegt (o = veröffentlicht, it = Entwurf): Stammfelder und
     Basiswerte zählen für das Wochenangebot, ein Kundenangebot zählt, wenn es eine andere Bezeichnung oder Gruppe zeigt als
     veröffentlicht. Hält ein Kundenangebot beim Ändern des Basiswerts nur seinen bisherigen Wert fest, zählt es nicht. */
  const gruppeVeroeffentlicht = (o, oid) => (o.gruppen && o.gruppen[oid]) || o.groupId;
  function bearbeitetIn(o, it) {
    const out = Object.keys(FIELD_LABEL).some((k) => (o[k] || '') !== (it[k] || '')) || o.groupId !== it.groupId ? [OSTD] : [];
    for (const oid of new Set([...Object.keys(o.namen || {}), ...Object.keys(it.namen || {}), ...Object.keys(o.gruppen || {}), ...Object.keys(it.gruppen || {})])) {
      if (knownOffer(oid) && oid !== OSTD && (nameIn(o, oid) !== nameIn(it, oid) || gruppeVeroeffentlicht(o, oid) !== gruppeIn(it, oid))) out.push(oid);
    }
    return out;
  }
  /* Eine einzelne Änderung gegenüber der veröffentlichten Fassung zurücknehmen */
  function revertChange(kind, id) {
    if (kind === 'aufbau') {   // gemeinsame Gruppen wieder in veröffentlichter Reihenfolge und mit ihrem Bereich, neue bleiben hinter ihrem Vorgänger
      const pub = published.groups.filter((g) => model.groups.some((x) => x.id === g.id && x.name === g.name));
      const ordnung = gruppenOrdnen(new Set(pub.map((g) => g.id)), pub.map((g) => g.id));
      model.groups.splice(0, model.groups.length, ...ordnung);
      for (const g of pub) gById(g.id).section = g.section || '';
      // Artikel, die es in beiden gibt: wieder in ihrer veröffentlichten Gruppe (falls vorhanden) und Reihenfolge
      const da = new Set(model.items.map((i) => i.id)), ziel = new Map();
      for (const it of published.items) if (da.has(it.id) && gById(it.groupId)) { if (!ziel.has(it.groupId)) ziel.set(it.groupId, []); ziel.get(it.groupId).push(it.id); }
      artikelOrdnen(ziel, null);   // Zurücknehmen: Basiswert direkt
      // Dazu die gemeinsamen Artikel über alle Gruppen in veröffentlichter Reihenfolge: mit eigenen Gruppen je Angebot
      // (it.gruppen) zählt sie auch zwischen Artikeln verschiedener Basisgruppen. Neue bleiben hinter ihrem Vorgänger der Gruppe.
      const stelle = new Map(published.items.map((it, i) => [it.id, i])), letzter = new Map(), kette = new Map(), vorn = [];
      for (const it of model.items) {
        if (stelle.has(it.id)) { letzter.set(it.groupId, it.id); kette.set(it.id, [it]); } else (kette.get(letzter.get(it.groupId)) || vorn).push(it);
      }
      model.items.splice(0, model.items.length, ...vorn, ...[...kette].sort((a, b) => stelle.get(a[0]) - stelle.get(b[0])).flatMap((x) => x[1]));
      // Reihenfolge je Angebot wie veröffentlicht; Artikel ohne veröffentlichte Stelle bekommen eine dahinter (stellenErgaenzen)
      const pubStellen = new Map(published.items.map((it) => [it.id, it.stellen]));
      for (const it of model.items) { const st = pubStellen.get(it.id); if (st) it.stellen = clone(st); else delete it.stellen; }
      return;
    }
    if (kind === 'meta') { const w = model.meta.werbung; model.meta = clone(published.meta); if (w) model.meta.werbung = w; else delete model.meta.werbung; return; }   // Werbung getrennt
    if (kind === 'werbung') {
      const p = werbungVon(id, published), w = model.meta.werbung = model.meta.werbung || {};
      if (p) w[id] = clone(p); else delete w[id];
      if (!Object.keys(w).length) delete model.meta.werbung;
      return;
    }
    if (kind === 'sale') {
      const it = model.items.find((x) => x.id === id), c = sChanges().find((x) => x.id === id);
      if (!it || !c) return;
      if (c.from) it.sale = clone(c.from); else delete it.sale;
      return;
    }
    if (kind === 'variant') {
      const [iid, oid] = id.split('|');
      const it = model.items.find((x) => x.id === iid), c = vChanges().find((x) => x.id === iid && x.offer === oid);
      if (!it || !c) return;
      if (c.from) { it.variants = it.variants || {}; it.variants[oid] = clone(c.from); } else if (it.variants) { delete it.variants[oid]; if (!Object.keys(it.variants).length) delete it.variants; }
      invalid.delete(iid + '|' + oid);
      return;
    }
    const pub = published.items;
    if (kind === 'added') { const i = model.items.findIndex((x) => x.id === id); if (i >= 0) model.items.splice(i, 1); invalid.delete(id); return; }
    if (kind === 'price' || kind === 'changed') {
      const [iid, oid] = id.split('|');   // Bearbeitung: Artikel|Angebot, in dem sie liegt (rvBearbeitet)
      const it = model.items.find((x) => x.id === iid), o = diff.before[iid];
      if (!it || !o) return;
      if (kind === 'price') { it.price = clone(o.price); it.altPrices = clone(o.altPrices || []); if ('priceText' in o) it.priceText = o.priceText; }
      else if (oid === OSTD) {   // Wochenangebot: Stammfelder und Basiswerte (gelten auch in Angeboten ohne eigenen Wert)
        for (const k of Object.keys(FIELD_LABEL)) it[k] = o[k] ?? null;
        if ('nameRaw' in o) it.nameRaw = o.nameRaw;
        if (gById(o.groupId)) it.groupId = o.groupId;
        for (const k of Object.keys(it.namen || {})) if (it.namen[k] === it.name) setzeName(it, k, '');   // festgehaltener Wert = wieder der Basiswert
      } else if (knownOffer(oid)) {   // Kundenangebot: zeigt wieder Bezeichnung und Gruppe wie veröffentlicht
        setzeName(it, oid, nameIn(o, oid));
        const g = gruppeVeroeffentlicht(o, oid);
        setzeGruppe(it, oid, gById(g) ? g : '');
      }
      invalid.delete(iid);
      return;
    }
    if (kind === 'removed') {
      const o = pub.find((x) => x.id === id);
      if (!o) return;
      if (!model.groups.some((g) => g.id === o.groupId)) {
        const g = published.groups.find((x) => x.id === o.groupId);
        if (g) model.groups.push(clone(g));
      }
      const copy = clone(o);
      if (model.items.some((x) => x.id === copy.id)) copy.id = uid('n');
      // hinter den nächsten veröffentlichten Vorgänger derselben Gruppe einsortieren
      let at = -1;
      for (let i = pub.indexOf(o) - 1; i >= 0 && at < 0; i--) if (pub[i].groupId === o.groupId) at = model.items.findIndex((x) => x.id === pub[i].id);
      if (at >= 0) model.items.splice(at + 1, 0, copy);
      else { const f = model.items.findIndex((x) => x.groupId === copy.groupId); if (f >= 0) model.items.splice(f, 0, copy); else model.items.push(copy); }
    }
  }
  function revertText(kind, id) {
    if (kind === 'sale') {
      const it = model.items.find((x) => x.id === id), c = sChanges().find((x) => x.id === id);
      return ['Empfehlung zurücknehmen?', `Die Empfehlung von „${esc(it ? (it.code ? it.code + ' · ' : '') + it.name : id)}“ wird von <strong>${esc(saleText(c && c.to))}</strong> wieder auf <strong>${esc(saleText(c && c.from))}</strong> gesetzt.`];
    }
    if (kind === 'variant') {
      const [iid, oid] = id.split('|');
      const it = model.items.find((x) => x.id === iid), c = vChanges().find((x) => x.id === iid && x.offer === oid);
      return ['Angebotspreis zurücknehmen?', `Der Preis von „${esc(it ? (it.code ? it.code + ' · ' : '') + it.name : iid)}“ im Angebot <strong>${esc(offerName(oid))}</strong> wird von <strong>${esc(variantShort(c && c.to, oid))}</strong> wieder auf <strong>${esc(variantShort(c && c.from, oid))}</strong> gesetzt.`];
    }
    const iid = id.split('|')[0];   // Bearbeitung: Artikel|Angebot
    const it = model.items.find((x) => x.id === iid) || published.items.find((x) => x.id === iid);
    const nm = it ? `„${esc(it.code ? it.code + ' · ' : '')}${esc(it.name)}“` : '';
    const o = diff.before[iid];
    if (kind === 'aufbau') return ['Aufbau zurücknehmen?', 'Reihenfolge und Bereiche der Gruppen sowie Gruppe und Reihenfolge der Artikel werden wieder auf den veröffentlichten Stand gesetzt (gilt für alle Angebote).'];
    if (kind === 'werbung') return ['Werbung zurücknehmen?', `Die Werbung im Angebot <strong>${esc(offerName(id))}</strong> wird wieder auf den veröffentlichten Stand gesetzt.`];
    if (kind === 'meta') return ['Kopfdaten zurücksetzen?', `Kalenderwoche und Hinweis werden wieder auf den veröffentlichten Stand gesetzt (KW ${esc(published.meta.week)}/${esc(published.meta.year)}).`];
    if (kind === 'price') return ['Preisänderung zurücknehmen?', `Der Preis von ${nm} wird von <strong>${esc(priceShort(it.price))}</strong> wieder auf <strong>${esc(priceShort(o.price))}</strong> gesetzt.`];
    if (kind === 'added') return ['Neuen Artikel entfernen?', `${nm} wird wieder aus dem Entwurf entfernt.`];
    if (kind === 'changed') {
      const oid = id.split('|')[1], n = o && nameIn(o, oid);
      return ['Bearbeitung zurücknehmen?', `${nm} wird in <strong>${esc(offerName(oid))}</strong> wieder auf den veröffentlichten Stand gesetzt${n && n !== nameIn(it, oid) ? ` (Bezeichnung „${esc(n)}“)` : ''}${oid === OSTD ? ' – Art.-Nr. und Merkmale gelten in allen Angeboten' : ''}; andere Angebote behalten ihre Bezeichnung und Gruppe.`];
    }
    return ['Artikel wiederherstellen?', `${nm} wird wieder in den Entwurf aufgenommen – mit dem zuletzt veröffentlichten Preis ${esc(priceShort(it.price))}.`];
  }
  dlgPublish.addEventListener('click', async (e) => {
    if (e.target.closest('[data-close]')) { dlgPublish.close(); return; }
    const r = e.target.closest('[data-rv]');
    if (r) {
      const [title, text] = revertText(r.dataset.rv, r.dataset.rid);
      if (!(await confirmBox(title, `${text}<br><br>Die Änderung ist danach aus dem Entwurf entfernt; veröffentlicht wird sie erst mit „Jetzt veröffentlichen“.`, 'Ja, rückgängig machen', true))) return;
      pushUndo();
      revertChange(r.dataset.rv, r.dataset.rid);
      changed({ render: true });
      openPublish();
      toast('Änderung zurückgenommen.');
      return;
    }
  });

  /* ======================= Versionen ======================= */
  const dlgVer = $('#dlg-versions');
  async function openVersions() {
    $('#versions-body').innerHTML = `<div class="dlg-head"><div><h2 id="ver-title">Frühere Veröffentlichungen</h2><p>Eine Version kann als Entwurf geladen, geprüft und erneut veröffentlicht werden.</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body"><div class="loading"><div class="spinner"></div>Wird geladen …</div></div>`;
    dlgVer.showModal();
    try {
      const r = await api('versions');
      const cur = published ? `<li><div><div class="v-t">KW ${esc(published.meta.week)}/${esc(published.meta.year)} · aktuell online</div><div class="v-s">${plural(published.items.length, 'Artikel', 'Artikel')}</div></div><span class="v-s">aktuell</span></li>` : '';
      $('#versions-body .dlg-body').innerHTML = r.versions.length || cur
        ? `<ul class="vlist">${cur}${r.versions.map((v) => `<li><div><div class="v-t">KW ${esc(v.week ?? '?')}/${esc(v.year ?? '?')}</div><div class="v-s">${plural(v.items, 'Artikel', 'Artikel')} · veröffentlicht ${esc(dateTime(v.publishedAt))} Uhr${v.source ? ' · ' + esc(v.source) : ''}</div></div>${ro ? '' : `<button type="button" class="btn sm" data-ver="${esc(v.id)}">Als Entwurf laden</button>`}</li>`).join('')}</ul>`
        : '<p class="notice">Noch keine früheren Veröffentlichungen.</p>';
    } catch (e) {
      $('#versions-body .dlg-body').innerHTML = `<div class="err-box">${esc(e.message)}</div>`;
    }
  }
  dlgVer.addEventListener('click', async (e) => {
    if (e.target.closest('[data-close]')) { dlgVer.close(); return; }
    const b = e.target.closest('[data-ver]');
    if (!b) return;
    try {
      const r = await api('version', { query: '&id=' + encodeURIComponent(b.dataset.ver) });
      if (ro) return;
      pushUndo();
      model = strip(r.model);
      normalizeNames(model);
      saveNote = { type: 'version' };
      invalid.clear(); autoAttr.clear();
      dlgVer.close();
      renderMeta();
      changed({ render: true });
      toast('Version als Entwurf geladen – zum Übernehmen veröffentlichen.', 5000);
    } catch (ex) { toast(ex.message); }
  });

  /* ======================= Menü & Kopf ======================= */
  const menuBtn = $('#btn-more'), menu = $('#menu-more');
  const setMenu = (open) => { menu.hidden = !open; menuBtn.setAttribute('aria-expanded', open); if (open) menu.querySelector('button').focus(); };
  menuBtn.addEventListener('click', () => setMenu(menu.hidden));
  document.addEventListener('click', (e) => { if (!menu.hidden && !e.target.closest('#menu-more, #btn-more')) setMenu(false); });
  menu.addEventListener('keydown', (e) => {
    const items = $$('button', menu), i = items.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
    if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
    if (e.key === 'Escape') { setMenu(false); menuBtn.focus(); }
  });
  menu.addEventListener('click', async (e) => {
    const a = e.target.closest('[data-act]')?.dataset.act;
    if (!a) return;
    setMenu(false);
    if (a === 'versions') openVersions();
    if (a === 'open-site') window.open(angebotsseite(curOffer !== OSTD ? '?angebot=' + encodeURIComponent(curOffer) : ''), '_blank', 'noopener');
    if (a === 'twofa') openTwofaDialog();
    if (a === 'passkeys') openPasskeyDialog();
    if (a === 'password') { $('#pw-form').reset(); $('#pw-err').textContent = ''; $('#dlg-password').showModal(); }
    if (a === 'discard') {
      if (ro) return;
      if (!(await confirmBox('Entwurf verwerfen?', published ? 'Alle unveröffentlichten Änderungen werden verworfen. Der Entwurf entspricht danach wieder der veröffentlichten Fassung.' : 'Der gesamte Entwurf wird gelöscht.', 'Verwerfen', true))) return;
      try {
        clearTimeout(saveTimer);
        while (saving || pulling) await new Promise((res) => setTimeout(res, 100));
        queued = false;
        let r;
        try { r = await api('discard_draft', { body: { revision } }); } catch (ex) {
          if (ex.status !== 409) throw ex;
          await pullRemote().catch(() => {});
          toast(ex.message + ' Die Änderungen sind übernommen – bitte prüfen und bei Bedarf erneut verwerfen.', 8000);
          return;
        }
        pushUndo();
        model = published ? clone(published) : emptyModel();
        stellenErgaenzen();
        base = clone(model);
        revision = r.revision ?? 0; savedAt = null; invalid.clear(); autoAttr.clear();
        renderAll();
        setSaveState('clean');
        toast('Entwurf verworfen.');
      } catch (ex) { toast(ex.message); }
    }
    if (a === 'logout') {
      if (unsaved()) await saveNow();
      let r = null;
      try { r = await api('logout', { body: {} }); } catch { /* ignore */ }
      // Zentrale Anmeldung (Keycloak-Host): auch dort abmelden; sonst Seite neu laden – zwischengespeicherte Daten
      // (Bestand, Kunden, Stammdaten …) gehören nicht dem nächsten Nutzer
      if (r && typeof r.abmelden === 'string' && r.abmelden.startsWith('/oidc/')) location.replace(r.abmelden);
      else location.replace(location.pathname);
    }
  });

  $('#pw-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const err = $('#pw-err');
    if (f.get('password') !== f.get('password2')) { err.textContent = 'Die neuen Passwörter stimmen nicht überein.'; return; }
    try {
      const r = await api('change_password', { body: { current: f.get('current'), password: f.get('password') } });
      me = r.user;
      $('#dlg-password').close();
      toast('Passwort geändert.');
    } catch (ex) { err.textContent = ex.message; }
  });

  $('#btn-undo').addEventListener('click', undo);
  /* Direkt nach einer Eingabe geklickt: erst speichern, dann wechseln – im Modul Versand stünde sonst noch der alte Preis */
  async function nachSpeichernZu(adresse) {
    try { await entwurfGespeichert(); location.assign(adresse); } catch (ex) { toast(ex.message, 7000); }
  }
  /* „Zum Versand“ mit einem nicht lesbaren Preis im Fenster: Der Entwurf enthält dann noch den bisherigen Preis – veröffentlicht
     würde etwas anderes, als hier steht. Früher sperrte das der Dialog „Veröffentlichen“; jetzt hält der Verweis an. */
  document.addEventListener('click', (e) => {
    const ziel = e.target.closest('a.zum-versand, #pv-versand');
    if (!ziel) return;
    for (const k of invalid.keys()) { const [id, oid] = k.split('|'); if (!iById(id) || (oid && !knownOffer(oid))) invalid.delete(k); }   // Artikel oder Angebot inzwischen gelöscht
    if (!invalid.size) {
      if (unsaved() && !(e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); nachSpeichernZu(ziel.href); }
      return;
    }
    e.preventDefault();
    toast(`${plural(invalid.size, 'Preis ist', 'Preise sind')} nicht lesbar – bitte zuerst korrigieren (rot markiert). Im Entwurf steht dort noch der bisherige Preis.`, 7000);
  });
  $('#save-state').addEventListener('click', (e) => { if (e.target.closest('#offen-liste')) { if (document.activeElement && document.activeElement.matches('.in, .fld input')) document.activeElement.blur(); setTimeout(openPublish, 0); } });
  $('#btn-preview').addEventListener('click', () => openVorschau(curOffer));
  $('#save-state').addEventListener('click', (e) => { if (e.target.closest('[data-act="retry-save"]')) saveNow(); });
  /* Dialoge schließen per Escape oder [data-close] („Abbrechen“, Kreuz) – nie per Klick daneben (theme.js, alle Seiten) und
     nicht, solange gespeichert wird (data-busy). Fenster mit Eingaben (data-fest, z. B. „Nutzer anlegen“): Wurde etwas
     eingetippt und noch nicht gespeichert, schließt Escape erst beim zweiten Mal – das erste zeigt einen Hinweis (Escape
     schließt sonst leicht versehentlich, z. B. beim Zuklappen einer Auswahlliste). „Abbrechen“ und Kreuz schließen sofort. */
  for (const d of $$('dialog')) {
    d.addEventListener('input', (e) => { if (d.dataset.fest !== undefined && e.target.matches('textarea, select, input:not([type=checkbox]):not([type=radio])')) d.dataset.geaendert = '1'; });
    d.addEventListener('close', () => { delete d.dataset.geaendert; delete d.dataset.warnung; });
    const darfZu = (perEscape) => {
      if (d.dataset.busy) return false;
      if (!perEscape || d.dataset.fest === undefined || !d.dataset.geaendert || d.dataset.warnung) return true;
      d.dataset.warnung = '1';
      toast('Die Eingaben sind noch nicht gespeichert – erneut Escape verwirft sie.');
      return false;
    };
    d.addEventListener('click', (e) => { if (e.target.closest('[data-close]') && d.id !== 'dlg-confirm' && darfZu()) d.close(); });
    d.addEventListener('cancel', (e) => { if (!darfZu(true)) e.preventDefault(); });
  }

  document.addEventListener('keydown', (e) => {
    const inField = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z' && !inField && !$('dialog[open]') && model && currentView === 'edit') { e.preventDefault(); undo(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && model && !ro) { e.preventDefault(); if (document.activeElement.matches('.in')) document.activeElement.dispatchEvent(new Event('change', { bubbles: true })); saveNow(); }
  });

  /* Kopfhöhe; ersetzt eine Sperrmeldung die Seite (Ländersperre, Fehler), gibt es keine Kopfleiste mehr */
  const setH = () => document.documentElement.style.setProperty('--header-h', ($('#topbar')?.offsetHeight || 0) + 'px');
  if ('ResizeObserver' in window && $('#topbar')) new ResizeObserver(setH).observe($('#topbar'));

  /* ======================= Preisverlauf ======================= */
  let hist = null;            // { weeks, series, dup }
  let histLoading = null;
  let histQ = '', histOnlyChanged = false, histSort = 'offer';
  /* Zeitraum: Anzahl Kalenderwochen zurück ab der neuesten Woche */
  const RANGES = [['1W', 1, '1 Woche'], ['1M', 4, '1 Monat'], ['3M', 13, '3 Monate'], ['6M', 26, '6 Monate'], ['12M', 52, '12 Monate'], ['Alle', Infinity, 'gesamter Zeitraum']];
  let histRange = RANGES.some((r) => r[0] === store.get('histRange', '3M')) ? store.get('histRange', '3M') : '3M';
  let currentView = 'edit';

  const nk = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9äöüß]+/g, '');
  const wkLabel = (w) => `KW ${w.week}`;   // Achse des Diagramms (kurz); im Text immer wkLong
  const wkLong = (w) => `KW ${w.week}/${w.year}`;
  const numVal = (p) => (p && p.price && p.price.status === 'value' ? p.price.value : null);
  const centVal = (p) => { const v = numVal(p); return v == null ? null : glatt(v * 100) / 100; };   // Preisverlauf auf Cent wie Anzeige und Bestellung (gespeichert bis 4 Stellen)
  const histPreis = (p) => (p.status === 'value' ? F.euroKg(p.value) : priceShort(p));
  const fmtDelta = (d) => F.differenz(d, '€/kg', 2, 2);

  /* Artikel-Schlüssel über alle Wochen: Artikelnummer; bei mehrfach vergebenen Nummern zusätzlich Bezeichnung + Gruppe */
  function seriesKey(it, dup) {
    if (it.code && !dup.has(it.code)) return 'c:' + it.code;
    return 'n:' + (it.code || '') + '|' + nk(C.stripFrisch(it.name)) + '|' + nk(it.group);
  }
  function buildHistory(weeks) {
    weeks = weeks.slice().sort((a, b) => a.year * 100 + a.week - (b.year * 100 + b.week));
    for (const w of weeks) w.ord = Math.round(Date.parse(C.isoWeekRange(w.week, w.year).start) / (7 * 864e5));
    const dup = new Set();
    for (const w of weeks) {
      const c = new Map();
      for (const it of w.items) if (it.code) c.set(it.code, (c.get(it.code) || 0) + 1);
      for (const [k, n] of c) if (n > 1) dup.add(k);
    }
    const map = new Map();
    weeks.forEach((w, wi) => {
      w.items.forEach((it, ii) => {
        const key = seriesKey(it, dup);
        let s = map.get(key);
        if (!s) { s = { key, code: it.code, points: new Array(weeks.length).fill(null) }; map.set(key, s); }
        if (s.points[wi]) return;
        s.points[wi] = it;
        s.name = it.name; s.group = it.group; s.category = it.category; s.order = ii; s.lastWi = wi;
      });
    });
    const L = weeks.length - 1;
    const series = [...map.values()].map((s) => {
      s.vals = s.points.map(centVal);
      const nums = s.vals.filter((v) => v != null);
      s.min = nums.length ? Math.min(...nums) : null;
      s.max = nums.length ? Math.max(...nums) : null;
      s.avg = nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null;
      s.weeksCount = s.points.filter(Boolean).length;
      s.inLatest = !!s.points[L];
      s.cur = s.inLatest ? s.points[L] : null;
      s.delta = L > 0 && s.vals[L] != null && s.vals[L - 1] != null ? Number((s.vals[L] - s.vals[L - 1]).toFixed(4)) : null;
      let changes = 0, last = null;
      for (const v of s.vals) { if (v == null) continue; if (last != null && v !== last) changes++; last = v; }
      s.changes = changes;
      s.hay = SU.heu(s.code, s.name, s.group, s.category);
      return s;
    });
    return { weeks, series, dup };
  }
  /* Wochen-Indizes im gewählten Zeitraum */
  function rangeIdx(H) {
    const L = H.weeks.length - 1;
    if (L < 0) return [];
    const back = (RANGES.find((r) => r[0] === histRange) || RANGES[2])[1];
    const from = H.weeks[L].ord - back;
    const idx = [];
    H.weeks.forEach((w, i) => { if (w.ord >= from) idx.push(i); });
    return idx;
  }
  /* Kennzahlen eines Artikels im Zeitraum */
  function statsFor(s, idx) {
    const vals = idx.map((i) => s.vals[i]);
    const nums = vals.filter((v) => v != null);
    const L = idx[idx.length - 1];
    let firstI = null;
    for (const i of idx) if (s.vals[i] != null) { firstI = i; break; }
    const last = s.vals[L];
    let changes = 0, prev = null;
    for (const v of vals) { if (v == null) continue; if (prev != null && v !== prev) changes++; prev = v; }
    return {
      vals,
      min: nums.length ? Math.min(...nums) : null,
      max: nums.length ? Math.max(...nums) : null,
      avg: nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null,
      weeksCount: idx.filter((i) => s.points[i]).length,
      delta: last != null && firstI != null && firstI !== L ? Number((last - s.vals[firstI]).toFixed(4)) : null,
      deltaFrom: firstI,
      changes,
    };
  }
  const rangeSeg = () => `<div class="seg txt" role="group" aria-label="Zeitraum">${RANGES.map(([k, , t]) => `<button type="button" data-hrange="${k}" aria-pressed="${histRange === k}" title="${t}">${k}</button>`).join('')}</div>`;
  function setRange(k) { histRange = k; store.set('histRange', k); }

  async function loadHistory(force) {
    if (hist && !force) return hist;
    if (!histLoading) histLoading = api('history_data').then((r) => { hist = buildHistory(r.weeks); return hist; }).finally(() => { histLoading = null; });
    return histLoading;
  }

  /* Mini-Verlauf */
  function sparkSVG(vals, w = 132, h = 30) {
    const nums = vals.filter((v) => v != null);
    if (!nums.length) return `<svg class="spark" width="${w}" height="${h}" aria-hidden="true"></svg>`;
    const lo = Math.min(...nums), hi = Math.max(...nums), pad = 4;
    const n = vals.length;
    const x = (i) => (n === 1 ? w / 2 : pad + (i * (w - 2 * pad)) / (n - 1));
    const y = (v) => (hi === lo ? h / 2 : h - pad - ((v - lo) * (h - 2 * pad)) / (hi - lo));
    let d = '', pen = false;
    vals.forEach((v, i) => { if (v == null) { pen = false; return; } d += (pen ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1) + ' '; pen = true; });
    let li = vals.length - 1; while (li >= 0 && vals[li] == null) li--;
    return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><path d="${d}"/><circle cx="${x(li).toFixed(1)}" cy="${y(vals[li]).toFixed(1)}" r="2.6"/></svg>`;
  }

  /* Ansicht umschalten */
  const VIEWS = ['orders', 'edit', 'einzel', 'sonder', 'hist', 'stock', 'einkauf', 'master', 'vkgruppen', 'kategorien', 'angebote', 'kunden', 'gruppen', 'vertreter', 'versandarten', 'lieferanten', 'abteilungen', 'importe', 'auswertung', 'mail', 'users', 'rollen', 'urlaub', 'log'];
  const ADMIN_VIEWS = ['mail', 'users', 'rollen'];
  /* Aktiven Eintrag in der Seitenleiste sichtbar halten: am Computer scrollt die Leiste senkrecht (mehr Einträge als
     Bildschirmhöhe), schmal ist sie eine waagerechte Spur. Nur die Leiste selbst wird verschoben, nie die Seite. */
  function navSichtbar(btn) {
    if (!btn) return;
    for (const box of [btn.closest('.side-tabs'), btn.closest('.side-nav')]) {
      if (!box) continue;
      const b = btn.getBoundingClientRect(), c = box.getBoundingClientRect();
      if (box.scrollHeight > box.clientHeight + 1) {
        if (b.top < c.top) box.scrollTop -= c.top - b.top + 12;
        else if (b.bottom > c.bottom) box.scrollTop += b.bottom - c.bottom + 12;
      }
      if (box.scrollWidth > box.clientWidth + 1) {
        if (b.left < c.left) box.scrollLeft -= c.left - b.left + 24;
        else if (b.right > c.right) box.scrollLeft += b.right - c.right + 24;
      }
    }
  }
  function setView(v) {
    if (!viewAllowed(v)) v = viewAllowed('edit') ? 'edit' : (VIEWS.find(viewAllowed) || 'edit');
    currentView = v;
    for (const k of VIEWS) {
      $('#vt-' + k).setAttribute('aria-selected', k === v);
      $('#view-' + k).hidden = k !== v;
    }
    navSichtbar($('#vt-' + v));
    document.body.classList.toggle('in-hist', v === 'hist');
    document.body.classList.toggle('in-other', v !== 'edit');
    document.body.classList.toggle('in-einzel', v === 'einzel');
    document.body.classList.toggle('in-sonder', v === 'sonder');
    if (v === 'edit' && model) loadAux();
    if (v === 'hist') renderHistView();
    if (v === 'stock') renderStockView();
    if (v === 'master') renderMasterView();
    if (v === 'angebote') renderOffersView();
    if (v === 'users' && window.WA.views.users) window.WA.views.users();
    if (v === 'rollen' && window.WA.views.rollen) window.WA.views.rollen();   // Rollen und Rechte (admin-rollen.js)
    if (v === 'urlaub' && window.WA.views.urlaub) window.WA.views.urlaub();
    if (v === 'orders' && window.WA.views.orders) window.WA.views.orders();
    if (v === 'einkauf' && window.WA.views.einkauf) window.WA.views.einkauf();
    if (v === 'kunden' && window.WA.views.kunden) window.WA.views.kunden();
    if (v === 'gruppen' && window.WA.views.gruppen) window.WA.views.gruppen();
    if (v === 'vkgruppen' && window.WA.views.vkgruppen) window.WA.views.vkgruppen();
    if (v === 'kategorien' && window.WA.views.kategorien) window.WA.views.kategorien();   // Angebotskategorien (app/module/verwaltung/angebotskategorien.js)
    if (v === 'vertreter' && window.WA.views.vertreter) window.WA.views.vertreter();
    if (v === 'versandarten' && window.WA.views.versandarten) window.WA.views.versandarten();   // Versandarten und Lieferanten (admin-verwaltung.js)
    if (v === 'lieferanten' && window.WA.views.lieferanten) window.WA.views.lieferanten();
    if (v === 'abteilungen' && window.WA.views.abteilungen) window.WA.views.abteilungen();   // Abteilungen (admin-verwaltung.js)
    if (v === 'einzel' && window.WA.views.einzel) window.WA.views.einzel();
    if (v === 'sonder' && window.WA.views.sonder) window.WA.views.sonder();   // Sonderangebote (app/module/angebot/sonderangebote.js)
    if (v === 'importe' && window.WA.views.importe) window.WA.views.importe();   // Importzentrale (admin-import.js)
    if (v === 'auswertung' && window.WA.views.auswertung) window.WA.views.auswertung();
    if (v === 'mail' && window.WA.views.mail) window.WA.views.mail();
    if (v === 'log' && window.WA.views.log) window.WA.views.log();
  }
  for (const k of VIEWS) $('#vt-' + k).addEventListener('click', () => setView(k));
  window.addEventListener('hashchange', () => { const v = me && startAnsicht(); if (v) setView(v); });

  async function renderHistView() {
    const host = $('#view-hist');
    if (!hist) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Preisverlauf wird geladen …</div>';
    try { await loadHistory(); } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    const H = hist;
    host.innerHTML = `
      ${H.weeks.length < 2 ? `<div class="notice hist-empty"><p>Für einen Verlauf werden mindestens zwei Wochen benötigt. Laden Sie frühere Angebotslisten hoch – mehrere Dateien auf einmal sind möglich. Jede Veröffentlichung wird ab jetzt automatisch übernommen.</p><button type="button" class="btn primary" id="hist-upload">${icon('upload')}Alte Angebote hochladen</button></div>` : ''}
      <div class="ed-toolbar">
        <div class="search">${icon('search')}<input id="hist-q" type="search" autocomplete="off" placeholder="Artikel finden: Nummer, Bezeichnung, Gruppe …" aria-label="Artikel im Preisverlauf suchen" value="${esc(histQ)}"></div>
        ${rangeSeg()}
        <label class="check"><input type="checkbox" id="hist-only"${histOnlyChanged ? ' checked' : ''}> Nur mit Preisänderung im Zeitraum</label>
        <label class="select"><span class="sr-only">Sortierung</span><select id="hist-sort">
          ${[['offer', 'Angebotsreihenfolge'], ['up', 'Größte Erhöhung'], ['down', 'Größte Senkung'], ['changes', 'Häufigste Änderungen'], ['code', 'Artikelnummer'], ['name', 'Bezeichnung']].map(([v, l]) => `<option value="${v}"${histSort === v ? ' selected' : ''}>${l}</option>`).join('')}
        </select>${icon('chev', 'sm')}</label>
        <span class="ed-hint" id="hist-count"></span>
      </div>
      <div id="hist-list"></div>`;
    $('#hist-data span').innerHTML = `Daten<em> · ${esc(plural(H.weeks.length, 'Woche', 'Wochen'))}</em>`;
    if (dlgHD.open) renderHistData();
    renderHistList();
  }
  function renderHistList() {
    const H = hist;
    const host = $('#hist-list');
    if (!host) return;
    if (!H.weeks.length) { host.innerHTML = ''; $('#hist-count').textContent = ''; return; }
    const toks = SU.woerter(histQ);
    const idx = rangeIdx(H);
    const st = new Map(H.series.map((s) => [s, statsFor(s, idx)]));
    let list = H.series.filter((s) => {
      const x = st.get(s);
      return x.weeksCount > 0 && (!histOnlyChanged || x.changes > 0) && SU.passt(toks, s.hay);
    });
    const L = H.weeks.length - 1;
    const by = {
      offer: (a, b) => (b.inLatest - a.inLatest) || (b.lastWi - a.lastWi) || a.order - b.order,
      up: (a, b) => (st.get(b).delta ?? -Infinity) - (st.get(a).delta ?? -Infinity),
      down: (a, b) => (st.get(a).delta ?? Infinity) - (st.get(b).delta ?? Infinity),
      changes: (a, b) => st.get(b).changes - st.get(a).changes || (b.inLatest - a.inLatest),
      code: (a, b) => (!a.code) - (!b.code) || String(a.code || '').localeCompare(String(b.code || ''), 'de', { numeric: true }),
      name: (a, b) => a.name.localeCompare(b.name, 'de'),
    };
    list.sort(by[histSort] || by.offer);
    $('#hist-count').textContent = `${plural(list.length, 'Artikel', 'Artikel')} · ${wkLong(H.weeks[idx[0]])} – ${wkLong(H.weeks[L])}`;
    const rows = list.map((s) => {
      const x = st.get(s);
      const cur = s.cur ? histPreis(s.cur.price) : '';
      const d = x.delta;
      return `<tr data-skey="${esc(s.key)}" tabindex="0">
        <td class="h-code">${esc(s.code || '—')}</td>
        <td class="h-name"><div class="nm">${esc(s.name)}</div><div class="sub">${esc(s.group)}${s.inLatest ? '' : ` · <span class="gone">nicht mehr im Angebot (zuletzt ${esc(wkLong(H.weeks[s.lastWi]))})</span>`}</div></td>
        <td class="h-spark">${sparkSVG(x.vals)}</td>
        <td class="h-cur num">${s.inLatest ? esc(cur) : '<span class="muted">—</span>'}</td>
        <td class="h-delta num">${d == null ? '<span class="muted">—</span>' : d === 0 ? '<span class="muted">±0,00 €/kg</span>' : `<span class="delta ${d > 0 ? 'up' : 'down'}" title="gegenüber ${esc(wkLong(H.weeks[x.deltaFrom]))}">${fmtDelta(d)}</span>`}</td>
        <td class="h-range num">${x.min == null ? '<span class="muted">—</span>' : x.min === x.max ? F.euroKg(x.min) : `${fmtNum.format(x.min)} – ${fmtNum.format(x.max)} €/kg`}</td>
        <td class="h-weeks num">${x.weeksCount}</td>
      </tr>`;
    }).join('');
    host.innerHTML = list.length ? `<div class="gcard"><table class="etab htab"><thead><tr>
        <th class="h-code">Art.-Nr.</th><th class="h-name">Bezeichnung</th><th class="h-spark">Verlauf</th><th class="h-cur num">Aktuell</th><th class="h-delta num" title="Aktueller Preis gegenüber dem ersten Preis im gewählten Zeitraum">Änderung ${esc(histRange === 'Alle' ? '' : histRange)}</th><th class="h-range num">Spanne</th><th class="h-weeks num">Wochen</th>
      </tr></thead><tbody>${rows}</tbody></table></div>`
      : '<div class="ed-empty"><h3>Keine Artikel gefunden</h3><p>Suchbegriff oder Filter anpassen.</p></div>';
  }
  $('#view-hist').addEventListener('input', (e) => {
    if (e.target.id === 'hist-q') { clearTimeout(qTimer); qTimer = setTimeout(() => { histQ = e.target.value.trim(); renderHistList(); }, 120); }
  });
  $('#view-hist').addEventListener('change', (e) => {
    if (e.target.id === 'hist-only') { histOnlyChanged = e.target.checked; renderHistList(); }
    if (e.target.id === 'hist-sort') { histSort = e.target.value; renderHistList(); }
  });
  $('#view-hist').addEventListener('click', async (e) => {
    if (e.target.closest('#hist-upload')) { $('#hist-file-input').click(); return; }
    const rb = e.target.closest('[data-hrange]');
    if (rb) {
      setRange(rb.dataset.hrange);
      for (const b of $$('#view-hist [data-hrange]')) b.setAttribute('aria-pressed', b.dataset.hrange === histRange);
      renderHistList();
      return;
    }
    const tr = e.target.closest('tr[data-skey]');
    if (tr) openSeries(tr.dataset.skey);
  });
  $('#view-hist').addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('tr[data-skey]')) openSeries(e.target.dataset.skey); });

  /* ---------- Daten: gespeicherte Wochen verwalten ---------- */
  const dlgHD = $('#dlg-hist-data');
  const dShort = (iso) => { const [, m, d] = iso.split('-'); return `${d}.${m}.`; };
  const savedShort = (iso) => (iso ? F.datumZeit(iso) : '');   // 16.10.2026, 11:03 wie überall
  function renderHistData() {
    const H = hist;
    const rows = H.weeks.slice().reverse().map((w) => {
      const r = C.isoWeekRange(w.week, w.year);
      const items = w.items || [];
      const priced = items.filter((it) => it.price && it.price.status === 'value').length;
      const pub = w.origin !== 'Import';
      return `<tr>
        <td class="hd-wk">${esc(wkLong(w))}</td>
        <td class="hd-range">${esc(dShort(r.start))}–${esc(dShort(r.end))}</td>
        <td class="num">${fmtInt.format(items.length)}</td>
        <td class="num hd-priced">${fmtInt.format(priced)}</td>
        <td class="hd-src"><span class="hd-orig${pub ? ' pub' : ''}">${pub ? 'Veröffentlichung' : 'Import'}</span>${w.source ? `<div class="sub" title="${esc(w.source)}">${esc(w.source)}</div>` : ''}</td>
        <td class="hd-saved" title="${esc(dateTime(w.savedAt))}">${esc(savedShort(w.savedAt))}</td>
        <td class="hd-act"><button type="button" class="btn icon ghost sm" data-hdel="${esc(w.id)}" aria-label="${esc(wkLong(w))} aus dem Preisverlauf entfernen" title="Woche entfernen">${icon('trash')}</button></td>
      </tr>`;
    }).join('');
    const first = H.weeks[0], last = H.weeks[H.weeks.length - 1];
    $('#hist-data-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="hd-title">Daten im Preisverlauf</h2><p>${H.weeks.length ? `${plural(H.weeks.length, 'Woche', 'Wochen')} · ${esc(wkLong(first))} – ${esc(wkLong(last))}. Jede Veröffentlichung wird automatisch übernommen; eine erneut hochgeladene Woche ersetzt die vorhandene.` : 'Noch keine Wochen gespeichert.'}</p></div>
        <button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">${H.weeks.length ? `<table class="etab hdtab"><thead><tr><th>Woche</th><th class="hd-range">Zeitraum</th><th class="num">Artikel</th><th class="num hd-priced">mit Preis</th><th class="hd-src">Herkunft</th><th class="hd-saved">Gespeichert</th><th class="hd-act"><span class="sr-only">Aktion</span></th></tr></thead><tbody>${rows}</tbody></table>` : ''}</div>
      <div class="dlg-foot"><button type="button" class="btn" data-hd="upload">${icon('upload')}Alte Angebote hochladen</button><span class="spacer"></span><button type="button" class="btn" data-close>Schließen</button></div>`;
  }
  $('#hist-data').addEventListener('click', () => { if (!hist) return; renderHistData(); dlgHD.showModal(); });
  dlgHD.addEventListener('click', async (e) => {
    if (e.target.closest('[data-close]')) { dlgHD.close(); return; }
    if (e.target.closest('[data-hd="upload"]')) { dlgHD.close(); $('#hist-file-input').click(); return; }
    const del = e.target.closest('[data-hdel]');
    if (!del || roHist) return;
    const w = hist.weeks.find((x) => x.id === del.dataset.hdel);
    if (!w || !(await confirmBox('Woche entfernen?', `${esc(wkLong(w))} wird aus dem Preisverlauf entfernt. Die Excel-Datei kann jederzeit erneut hochgeladen werden.`, 'Entfernen', true))) return;
    try { await api('history_delete', { body: { id: w.id } }); prevKey = ''; await loadHistory(true); renderHistView(); toast(`${wkLong(w)} entfernt.`); } catch (ex) { toast(ex.message); }
  });

  /* ---------- Detail: Diagramm + Wochentabelle ---------- */
  const dlgSeries = $('#dlg-series');
  function chartSVG(s, weeks, vals) {
    const W = 680, H = 240, l = 52, r = 34, t = 14, b = 34;
    const nums = vals.filter((v) => v != null);
    if (!nums.length) return '<p class="notice">In keiner Woche mit Preis.</p>';
    const vmin = Math.min(...nums), vmax = Math.max(...nums);
    const span0 = vmax - vmin || Math.max(0.5, vmax * 0.05);
    const raw = (span0 * 1.3) / 4, mag = 10 ** Math.floor(Math.log10(raw));
    const stepY = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((x) => x >= raw);
    let lo = Math.max(0, Math.floor((vmin - span0 * 0.15) / stepY) * stepY);
    let hi = Math.ceil((vmax + span0 * 0.15) / stepY) * stepY;
    if (hi === lo) hi = lo + stepY;
    const n = weeks.length;
    const x = (i) => (n === 1 ? (l + W - r) / 2 : l + (i * (W - l - r)) / (n - 1));
    const y = (v) => t + ((hi - v) * (H - t - b)) / (hi - lo);
    let grid = '';
    for (let v = lo; v <= hi + stepY / 1e6; v += stepY) {
      const yy = y(v).toFixed(1);
      grid += `<line class="gl" x1="${l}" x2="${W - r}" y1="${yy}" y2="${yy}"/><text class="yl" x="${l - 8}" y="${yy}" dy="0.32em" text-anchor="end">${fmtNum.format(Math.round(v * 100) / 100)}</text>`;
    }
    const step = Math.max(1, Math.ceil(n / 10));
    let xl = '';
    weeks.forEach((w, i) => { if (i % step === 0 || i === n - 1) xl += `<text class="xl" x="${x(i).toFixed(1)}" y="${H - 10}" text-anchor="middle">${esc(wkLabel(w))}</text>`; });
    let d = '', pen = false, dots = '';
    vals.forEach((v, i) => {
      if (v == null) { pen = false; return; }
      d += (pen ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1) + ' ';
      pen = true;
      dots += `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="3.6"><title>${esc(wkLong(weeks[i]))}: ${fmtNum.format(v)} €/kg</title></circle>`;
    });
    return `<svg class="hchart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Preisverlauf ${esc(s.name)}">${grid}${xl}<path class="ln" d="${d}"/>${dots}</svg>`;
  }
  async function openSeries(key) {
    await loadHistory();
    const s = hist.series.find((x) => x.key === key);
    if (!s) return;
    const idx = rangeIdx(hist);
    const W = idx.map((i) => hist.weeks[i]);
    const x = statsFor(s, idx);
    const cur = s.inLatest ? s.cur : null;
    let prev = null;
    for (let i = idx[0] - 1; i >= 0; i--) if (s.vals[i] != null) { prev = s.vals[i]; break; }
    const rows = [];
    idx.forEach((wi) => {
      const w = hist.weeks[wi];
      const i = wi;
      const p = s.points[i];
      const v = s.vals[i];
      const ch = v != null && prev != null ? v - prev : null;
      if (v != null) prev = v;
      rows.push(`<tr${p ? '' : ' class="muted"'}><td>${esc(wkLong(w))}</td><td class="num">${p ? esc(histPreis(p.price)) : 'nicht im Angebot'}</td>
        <td class="num">${ch == null || Math.abs(ch) < 1e-9 ? '' : `<span class="delta ${ch > 0 ? 'up' : 'down'}">${fmtDelta(ch)}</span>`}</td>
        <td>${p && p.name !== s.name ? esc(p.name) : ''}${p && (p.altPrices || []).length ? `<span class="muted"> ${p.altPrices.map((a) => esc((a.label || '') + ': ' + priceShort(a))).join(' · ')}</span>` : ''}</td>
        <td class="muted">${p && p.group !== s.group ? esc(p.group) : ''}</td></tr>`);
    });
    $('#series-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="ser-title">${esc(s.name)}</h2><p>${[s.code && 'Art.-Nr. ' + esc(s.code), s.group && esc(s.group), !s.inLatest && 'nicht mehr im Angebot'].filter(Boolean).join(' · ')}</p></div>
        <button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        <div class="ser-range">${rangeSeg()}<span class="muted">${esc(wkLong(W[0]))} – ${esc(wkLong(W[W.length - 1]))}${x.delta ? ` · Änderung <span class="delta ${x.delta > 0 ? 'up' : 'down'}">${fmtDelta(x.delta)}</span>` : ''}</span></div>
        <div class="cmp-stats hstats">
          <div><span>Aktuell</span><strong>${cur ? esc(histPreis(cur.price)) : '—'}</strong></div>
          <div><span>Tiefster</span><strong>${F.euroKg(x.min)}</strong></div>
          <div><span>Höchster</span><strong>${F.euroKg(x.max)}</strong></div>
          <div><span>Durchschnitt</span><strong>${x.avg != null ? F.euroKg(Math.round(x.avg * 100) / 100) : '—'}</strong></div>
        </div>
        ${chartSVG(s, W, x.vals)}
        <h3 class="d-h"><span>Wochenwerte</span><span>${plural(x.weeksCount, 'Woche', 'Wochen')} im Angebot · ${plural(x.changes, 'Preisänderung', 'Preisänderungen')}</span></h3>
        <table class="etab wtab"><thead><tr><th>Woche</th><th class="num">Preis</th><th class="num">Änderung</th><th>Abweichende Bezeichnung / Zusatzpreise</th><th>Gruppe</th></tr></thead>
        <tbody>${rows.reverse().join('')}</tbody></table>
      </div>`;
    dlgSeries.dataset.skey = key;
    if (!dlgSeries.open) dlgSeries.showModal();
  }
  dlgSeries.addEventListener('click', (e) => {
    const rb = e.target.closest('[data-hrange]');
    if (!rb) return;
    setRange(rb.dataset.hrange);
    openSeries(dlgSeries.dataset.skey);
    if (currentView === 'hist' && $('#hist-list')) {
      for (const b of $$('#view-hist [data-hrange]')) b.setAttribute('aria-pressed', b.dataset.hrange === histRange);
      renderHistList();
    }
  });

  /* Verlauf im Artikel-Dialog des Editors */
  async function fillItemHistory(it) {
    const slot = $('#item-hist');
    if (!slot) return;
    slot.innerHTML = '<span>Preisverlauf</span><div class="muted" style="font-size:13px">wird geladen …</div>';
    let H;
    try { H = await loadHistory(); } catch { slot.innerHTML = ''; return; }
    if (!$('#item-hist') || itemId !== it.id) return;
    const g = gById(it.groupId);
    const key = seriesKey({ code: it.code, name: it.name, group: g ? g.name : '' }, H.dup);
    const s = H.series.find((x) => x.key === key);
    if (!s || s.weeksCount < 1) { slot.innerHTML = '<span>Preisverlauf</span><div class="muted" style="font-size:13px">Noch keine Werte aus früheren Wochen.</div>'; return; }
    const x = statsFor(s, rangeIdx(H));
    const rl = (RANGES.find((r) => r[0] === histRange) || RANGES[2])[2];
    slot.innerHTML = `<span>Preisverlauf · ${esc(rl)}</span><div class="item-hist">${sparkSVG(x.vals, 160, 34)}
      <div class="ih-txt">${plural(x.weeksCount, 'Woche', 'Wochen')}${x.min != null ? ` · ${fmtNum.format(x.min)} – ${fmtNum.format(x.max)} €/kg` : ''}${x.delta ? ` · Änderung <span class="delta ${x.delta > 0 ? 'up' : 'down'}">${fmtDelta(x.delta)}</span>` : ''}</div>
      <button type="button" class="btn sm ghost" data-ia="hist-open" data-skey="${esc(s.key)}">${icon('chart', 'sm')}Verlauf öffnen</button></div>`;
  }
  dlgItem.addEventListener('click', (e) => {
    const b = e.target.closest('[data-ia="hist-open"]');
    if (!b) return;
    dlgItem.close();
    setView('hist');
    openSeries(b.dataset.skey);
  });

  /* ---------- Alte Angebote hochladen (mehrere Dateien) ---------- */
  /* Eine Angebotsliste als Woche lesen (Angebotsleser offer-core.js) – hier und in der Importzentrale */
  async function histAusDatei(file) {
    if (!/\.(xlsx|xlsm)$/i.test(file.name)) throw new Error('keine .xlsx-Datei');
    const m = C.parseOfferWorkbook(await C.xlsxReadWorkbook(await file.arrayBuffer()), file.name);
    if (!m.items.length) throw new Error('keine Artikel gefunden');
    const gn = new Map(m.groups.map((g) => [g.id, g.name]));
    const items = m.items.map((it) => {
      const row = { code: it.code, name: it.name, group: gn.get(it.groupId) || '', category: it.category, price: it.price };
      if (it.altPrices && it.altPrices.length) row.altPrices = it.altPrices;
      return row;
    });
    return { items, week: m.meta.week, year: m.meta.year, warn: m.issues.filter((x) => x.level === 'warn').length };
  }
  const dlgHI = $('#dlg-hist-import');
  let hiEntries = [];
  $('#hist-file-input').addEventListener('change', (e) => { const files = [...e.target.files]; e.target.value = ''; if (files.length) histImportFiles(files); });
  async function histImportFiles(files) {
    if (roHist) return;
    const base = dlgHI.open ? hiEntries.filter((en) => en.status !== 'gespeichert') : [];
    const added = files.map((f) => ({ file: f, status: 'lesen' }));
    hiEntries = base.concat(added);
    renderHistImport();
    if (!dlgHI.open) dlgHI.showModal();
    try { await loadHistory(); } catch { /* Liste ggf. leer */ }
    for (const en of added) {
      try {
        Object.assign(en, await histAusDatei(en.file));
        en.status = 'ok';
      } catch (ex) { en.status = 'fehler'; en.error = ex.message; }
      renderHistImport();
    }
  }
  function hiFlags() {
    const seen = new Map();
    hiEntries.forEach((en, i) => {
      en.dupOf = null;
      if (en.status !== 'ok' || !en.week || !en.year) return;
      const id = `${en.year}-${String(en.week).padStart(2, '0')}`;
      en.id = id;
      if (seen.has(id)) hiEntries[seen.get(id)].dupOf = i;
      seen.set(id, i);
      en.exists = !!(hist && hist.weeks.some((w) => w.id === id));
    });
  }
  function renderHistImport() {
    hiFlags();
    const ready = hiEntries.filter((en) => en.status === 'ok' && en.week && en.year && en.dupOf == null);
    const rows = hiEntries.map((en, i) => {
      let st;
      if (en.status === 'lesen') st = '<span class="muted">wird gelesen …</span>';
      else if (en.status === 'fehler') st = `<span class="st-err">${esc(en.error)}</span>`;
      else if (en.status === 'gespeichert') st = '<span class="st-ok">übernommen</span>';
      else if (!en.week || !en.year) st = '<span class="st-err">KW/Jahr eintragen</span>';
      else if (en.dupOf != null) st = '<span class="st-warn">doppelt – spätere Datei zählt</span>';
      else if (en.exists) st = '<span class="st-warn">ersetzt vorhandene Woche</span>';
      else st = `<span class="st-ok">neu</span>${en.warn ? ` <span class="muted">· ${en.warn} Hinweis${en.warn === 1 ? '' : 'e'}</span>` : ''}`;
      const editable = en.status === 'ok';
      return `<tr data-i="${i}"><td class="hi-file" title="${esc(en.file.name)}">${esc(en.file.name)}</td>
        <td data-l="KW"><input class="in num" data-hf="week" type="number" min="1" max="53" value="${esc(en.week ?? '')}" aria-label="Kalenderwoche"${editable ? '' : ' disabled'}></td>
        <td data-l="Jahr"><input class="in num" data-hf="year" type="number" min="2000" max="2100" value="${esc(en.year ?? '')}" aria-label="Jahr"${editable ? '' : ' disabled'}></td>
        <td class="num" data-l="Artikel">${en.items ? fmtInt.format(en.items.length) : ''}</td><td class="hi-st">${st}</td></tr>`;
    }).join('');
    const busy = hiEntries.some((en) => en.status === 'lesen' || en.status === 'speichert');
    $('#hist-import-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="hi-title">Alte Angebote hochladen</h2><p>Jede Datei wird als eine Woche im Preisverlauf gespeichert. Kalenderwoche und Jahr werden aus der Tabelle oder dem Dateinamen erkannt und lassen sich hier korrigieren. Das aktuelle Angebot bleibt unverändert.</p></div>
        <button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body"><table class="etab hitab"><thead><tr><th>Datei</th><th class="num">KW</th><th class="num">Jahr</th><th class="num">Artikel</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>
        <p class="hint" id="hi-progress"></p></div>
      <div class="dlg-foot"><button type="button" class="btn" data-hi="more">Weitere Dateien</button><span class="spacer"></span><button type="button" class="btn" data-close>Schließen</button>
        <button type="button" class="btn primary" data-hi="save"${ready.length && !busy ? '' : ' disabled'}>${icon('check')}${ready.length === 1 ? '1 Woche übernehmen' : `${ready.length} Wochen übernehmen`}</button></div>`;
  }
  dlgHI.addEventListener('change', (e) => {
    const tr = e.target.closest('tr[data-i]');
    if (!tr || !e.target.dataset.hf) return;
    const n = parseInt(e.target.value, 10);
    hiEntries[+tr.dataset.i][e.target.dataset.hf] = Number.isInteger(n) ? n : null;
    renderHistImport();
  });
  dlgHI.addEventListener('click', async (e) => {
    if (e.target.closest('[data-close]')) { dlgHI.close(); return; }
    const a = e.target.closest('[data-hi]')?.dataset.hi;
    if (a === 'more') { $('#hist-file-input').click(); return; }
    if (a !== 'save') return;
    const todo = hiEntries.filter((en) => en.status === 'ok' && en.week && en.year && en.dupOf == null && en.week >= 1 && en.week <= 53);
    let done = 0, failed = 0;
    for (const en of todo) {
      en.status = 'speichert';
      $('#hi-progress').textContent = `Speichere ${done + failed + 1} von ${todo.length} …`;
      try { await api('history_import', { body: { week: en.week, year: en.year, source: en.file.name, items: en.items } }); en.status = 'gespeichert'; done++; }
      catch (ex) { en.status = 'fehler'; en.error = ex.message; failed++; }
    }
    prevKey = '';
    try { await loadHistory(true); } catch { /* ignore */ }
    renderHistImport();
    $('#hi-progress').textContent = `${plural(done, 'Woche', 'Wochen')} übernommen${failed ? `, ${failed} fehlgeschlagen` : ''}.`;
    if (currentView === 'hist') renderHistView(); else setView('hist');
    toast(`${plural(done, 'Woche', 'Wochen')} in den Preisverlauf übernommen.`);
  });
  window.addEventListener('drop', (e) => {
    if (currentView !== 'hist' || !model || roHist) return;
    const files = [...(e.dataTransfer?.files || [])];
    if (files.length) { e.preventDefault(); e.stopImmediatePropagation(); histImportFiles(files); }
  }, true);

  /* ======================= Bestand (Mengen, MHD – nur im Eingabebereich) ======================= */
  const S = window.StockCore;
  let stockPrices = null;
  let stock = null, stockLoaded = false, stockLoading = null, stockQ = '';
  const fmtKg = new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  /* kaufmännisch auf 0,01 kg runden – über ganze Gramm, damit ,xx5 nicht durch Gleitkomma-Reste nach unten kippt */
  const kg2 = (v) => { const g = Math.round(v * 1000); return (g < 0 ? -Math.round(-g / 10) : Math.round(g / 10)) / 100; };
  const kgText = (v) => (v == null || !Number.isFinite(v) ? '—' : fmtKg.format(kg2(v)) + ' kg');
  const mhdShort = (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : '—');   // Datum TT.MM.JJJJ wie überall
  function isoToday(plus = 0) {
    const d = new Date();
    d.setHours(12, 0, 0, 0);
    d.setDate(d.getDate() + plus);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }
  /* MHD-Kennzeichnung relativ zum heutigen Datum */
  function mhdClass(iso) {
    if (!iso) return '';
    const days = Math.round((Date.parse(iso + 'T12:00:00Z') - Date.parse(isoToday() + 'T12:00:00Z')) / 864e5);
    if (days < 0) return 'mhd-past';
    if (days <= 4) return 'mhd-0-4';
    if (days <= 7) return 'mhd-5-7';
    if (days <= 14) return 'mhd-8-14';
    return '';
  }
  const SKULL = '<span class="mhd-skull" title="MHD abgelaufen" aria-label="MHD abgelaufen">&#x2620;&#xFE0E;</span>';
  const mhdKgHTML = (a) => `${mhdClass(a.mhd) === 'mhd-past' ? SKULL : ''}${esc(kgText(a.mhdKg))}`;
  const isMhdQuery = (q) => fold(q).replace(/\s+/g, '') === 'mhd';

  async function loadStock(force) {
    if (stockLoaded && !force) return stock;
    if (!stockLoading) stockLoading = api('stock').then((r) => { stock = r.stock || null; stockPrices = r.prices || null; stockLoaded = true; return stock; }).finally(() => { stockLoading = null; });
    return stockLoading;
  }
  /* Verkaufspreise der Angebotswoche (aktueller Entwurf) je Artikelnummer */
  function offerPriceMap() {
    const m = new Map();
    for (const it of (model ? model.items : [])) {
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
    const rows = new Map(stock.articles.map((a) => [S.normCode(a.code), { ...a, incoming: [] }]));
    for (const delivery of (stock.incoming || [])) {
      const key = S.normCode(delivery.code);
      if (!rows.has(key)) rows.set(key, { code: delivery.code, name: delivery.name, merkmale: delivery.merkmale, kg: null, mhd: null, mhdKg: null, lots: [], incoming: [] });
      rows.get(key).incoming.push(delivery);
    }
    return [...rows.values()].map((a, idx) => stockZeile(a, idx, m));
  }
  const stockMaps = () => ({ prices: S.weekPriceMap(stockPrices?.current), previous: S.weekPriceMap(stockPrices?.previous), offers: offerPriceMap() });
  /* Eine Zeile der Bestandsliste (auch für die Artikelkarte im Angebot): Preise, Angebot, Zugänge, Summen */
  function stockZeile(a, idx, m) {
    const key = S.normCode(a.code), price = m.prices.get(key), prevPrice = m.previous.get(key);
    a.incoming.sort((x, y) => (x.arrival || '9999').localeCompare(y.arrival || '9999'));
    return { ...a, idx, wg: S.warengruppe(a.code), offer: m.offers.get(key) || [], price, prevPrice, nextEta: naechsteEta(a.incoming),
      incomingKg: sum(a.incoming, 'kg'), totalKg: (a.kg ?? 0) + sum(a.incoming, 'kg'), cls: mhdClass(a.mhd), _hay: SU.heu(a.code, a.name, a.nameImport, a.nameOrig, a.merkmale) };
  }
  const stockPriceNumber = new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const stockWeekLabel = (which) => stockPrices?.[which] ? `KW ${stockPrices[which].week}/${stockPrices[which].year}` : 'KW unbekannt';
  const stockPriceText = (p) => !stockPrices?.allowed ? 'keine Berechtigung' : p?.status === 'ambiguous' ? 'mehrere Preisangaben' : p?.status === 'value' ? `${stockPriceNumber.format(p.value)} €/kg${p.label ? ' · ' + p.label : ''}` : p?.status === 'request' ? 'auf Anfrage' : '—';
  /* Nächste ETA der erfassten Zugänge: frühestes Ankunftsdatum ab heute; liegen alle in der Vergangenheit, das
     späteste (überfällig). Ohne Datum: null. Nur Anzeige in der Spalte „Erfasster Bestand“. */
  function naechsteEta(list) {
    const heute = new Date().toLocaleDateString('sv-SE'), etas = list.map((d) => d.arrival).filter(Boolean).sort();
    if (!etas.length) return null;
    const t = etas.find((x) => x >= heute);
    return t ? { t, alt: false } : { t: etas[etas.length - 1], alt: true };
  }
  const etaHTML = (a) => (a.nextEta ? `<small class="s-eta${a.nextEta.alt ? ' alt' : ''}" title="${a.nextEta.alt ? 'ETA überschritten – noch nicht eingelagert' : 'nächste erwartete Ankunft'}">ETA ${esc(mhdShort(a.nextEta.t))}</small>` : '');
  const vkText = (p) => (!p ? '—' : p.status === 'value' ? fmtNum.format(p.value) + ' €' : p.status === 'request' ? 'a. Anfr.' : '—');
  /* Summe in ganzen Gramm (exakt, unabhängig von der Reihenfolge) */
  const sum = (list, f) => list.reduce((t, a) => t + (Number.isFinite(a[f]) ? Math.round(a[f] * 1000) : 0), 0) / 1000;
  /* Normale Suche: Warengruppen, MHD-markierte zuerst (früheste oben), dann Artikelnummer; MHD-Abfrage: flach bis heute + 14 Tage */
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
      const lim = isoToday(14);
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
  const MHD_STUFEN = [['mhd-past', 'abgelaufen'], ['mhd-0-4', 'heute – 4 Tage'], ['mhd-5-7', '5 – 7 Tage'], ['mhd-8-14', '8 – 14 Tage'], ['spaeter', 'später'], ['ohne', 'ohne MHD']];
  /* „Rindfleisch, frisch“ → ['Rindfleisch', 'frisch']; Warengruppen ohne Zustand (Wurstwaren, Weitere Artikel) → [Name, ''] */
  const wgTeile = (label) => { const m = /^(.*), (frisch|gefroren)$/.exec(label); return m ? [m[1], m[2]] : [label, '']; };
  const sfVkName = (k) => (k ? `${k} · ${(stock.vkgruppen || {})[k] || 'VK-Gruppe ' + k}` : 'ohne Gruppe');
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
    if (s.typ === 'mhd') return `${s.titel}: ${[(f.stufen || []).map((x) => MHD_STUFEN.find((m) => m[0] === x)[1]).join(', '), f.von || f.bis ? `${f.von ? 'ab ' + mhdShort(f.von) : ''}${f.von && f.bis ? ' ' : ''}${f.bis ? 'bis ' + mhdShort(f.bis) : ''}` : ''].filter(Boolean).join('; ')}`;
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
    if (s.typ === 'mhd') return `<div class="st-fstufen">${MHD_STUFEN.map(([v, t]) => `<label class="${v.startsWith('mhd-') ? v : ''}"><input type="checkbox" ${a('stufe')} value="${v}"${(f.stufen || []).includes(v) ? ' checked' : ''}>${v === 'mhd-past' ? SKULL : ''}${t}</label>`).join('')}</div>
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
    const res = stockResult(stockQ), namen = stock.vkgruppen || {};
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
    $('#stock-vk-body').innerHTML = `<div class="dlg-head"><div><h2 id="sv-title">Bestand nach VK-Gruppen</h2><p>Bestand vom ${stock.date ? esc(dmy(stock.date)) : '?'} · ${fmtInt.format(res.list.length)} Artikel in ${fmtInt.format(keys.length)} ${keys.length === 1 ? 'Gruppe' : 'Gruppen'}${stockQ || Object.keys(stockFilter).length ? ' · Auswahl aus Suche und Filter' : ''} · VK-Gruppe laut Artikelstammdaten</p></div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>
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
  const legendHTML = () => `<div class="mhd-legend" aria-label="MHD-Kennzeichnung"><span class="mhd-past">${SKULL} abgelaufen</span><span class="mhd-0-4">heute – 4 Tage</span><span class="mhd-5-7">5 – 7 Tage</span><span class="mhd-8-14">8 – 14 Tage</span></div>`;

  async function renderStockView() {
    const host = $('#view-stock');
    if (!stockLoaded) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Bestand wird geladen …</div>';
    try { await loadStock(true); } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    if (!stock) {
      host.innerHTML = `<div class="ed-empty"><h3>Noch kein Bestand übernommen</h3><p>Laden Sie die Bestandsliste aus WinAB hoch (z. B. „Bestand_16.10.26.XLS“). Mengen und MHD erscheinen nur hier im Eingabebereich – nie auf der öffentlichen Angebotsseite.</p>
        ${roStock ? '' : `<div class="row-actions"><button type="button" class="btn primary" data-st="import">${icon('upload')}Bestandsliste hochladen</button></div>`}</div>`;
      return;
    }
    const age = stock.date ? Math.round((Date.parse(isoToday() + 'T12:00:00Z') - Date.parse(stock.date + 'T12:00:00Z')) / 864e5) : null;
    host.innerHTML = `
      <div class="st-info${age != null && age > 2 ? ' old' : ''}">
        <div><span class="st-kopf"><strong>Bestand vom ${stock.date ? esc(dmy(stock.date)) : 'unbekannten Datum'}</strong>${age != null && age > 2 ? ` <span class="st-age">· ${age} Tage alt</span>` : ''}</span><span class="sub">${esc(stock.source || '')}${stock.importedAt ? ` · übernommen ${esc(dateTime(stock.importedAt))}${stock.importedBy ? ' von ' + esc(stock.importedBy) : ''}` : ''} · Mengenstand aus dem letzten Import</span><span class="sub">Preise: gespeicherte Wochenstände des Standardangebots, €/kg (abweichende Preisbasis ausdrücklich angegeben). Eingelagert = im Lager. Erfasst = noch nicht eingetroffen. Gesamt verfügbar = eingelagerter + erfasster Bestand.</span></div>
        ${legendHTML()}
      </div>
      <div class="ed-toolbar">
        <div class="search">${icon('search')}<input id="st-q" type="search" autocomplete="off" placeholder="Nummer, Bezeichnung … oder „MHD“" aria-label="Bestand durchsuchen" value="${esc(stockQ)}"></div>
        <span class="ed-hint" id="st-count"></span>
        <span class="st-actions">
          <button type="button" class="btn" data-st="vk" title="Aktuelle Auswahl je VK-Gruppe der Artikelstammdaten (mit Summen)" aria-haspopup="dialog">${icon('list')}VK-Gruppen</button>
          <button type="button" class="btn st-filterknopf" data-st="filter" aria-haspopup="dialog">${icon('filter')}Filter<span class="st-fzahl" id="st-fzahl"></span></button>
          ${may('bestand.mhd_senden') ? `<button type="button" class="btn primary" data-st="mhdmail" title="MHD-Liste (Artikel mit MHD bis ${esc(dmy(isoToday(14)))}) per E-Mail an den Verkauf – als Bild und Excel-Datei">${icon('mail')}MHD an Verkauf</button>` : ''}
          <button type="button" class="btn" data-st="print">${icon('print')}Drucken</button>
          <button type="button" class="btn" data-st="pdf" title="PDF ohne Preise, erfassten Bestand, Gesamt verfügbar und erwartete Zugänge">${icon('file')}PDF</button>
          <button type="button" class="btn" data-st="csv">${icon('download')}CSV</button>
          ${roStock ? '' : `<button type="button" class="btn primary" data-st="import">${icon('upload')}Bestand hochladen</button>`}
        </span>
      </div>
      <div id="st-list"></div>`;
    renderStockList();
  }
  function renderStockList() {
    const host = $('#st-list');
    if (!host || !stock) return;
    const res = stockResult(stockQ);
    const mq = isMhdQuery(stockQ), nf = Object.keys(stockFilter).length;
    $('#st-count').innerHTML = mq
      ? `<strong>${fmtInt.format(res.list.length)}</strong> Artikel mit MHD bis ${esc(dmy(isoToday(14)))} (früheste zuerst)${nf ? ' · gefiltert' : ''}`
      : `<strong>${fmtInt.format(res.list.length)}</strong> von ${fmtInt.format(stockItems().length)} Artikeln${nf ? ' · gefiltert' : stockQ ? '' : ' · Tipp: „MHD“ eingeben'}`;
    const fz = $('#st-fzahl'); if (fz) fz.textContent = nf ? String(nf) : '';
    // Summenzeile der angezeigten Artikel (Modul Bestand: StockCore.bestandSummen; € nur mit EK-Recht, der Server liefert sonst keinen EK)
    const summe = res.list.length ? S.summenZeileHTML(S.bestandSummen(res.list), may('bestand.einkaufspreise')) : '';
    host.innerHTML = summe + filterLeiste() + (res.list.length ? `<div class="gcard st-card">${stockTableHTML(res)}</div>`
      : `<div class="ed-empty"><h3>Keine Treffer</h3><p>${nf ? 'Kein Artikel passt zu Suche und Filtern.' : mq ? 'Kein Artikel mit MHD in den nächsten 14 Tagen oder bereits abgelaufen.' : 'Kein Artikel, dessen Nummer oder Bezeichnung zum Suchbegriff passt.'}</p></div>`);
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
      if (a === 'import') { if (!roStock) $('#stock-file-input').click(); }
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
      <div class="dlg-body"><p class="hint">Status „erfasst“ · Stand ${stock.date ? esc(dmy(stock.date)) : 'unbekannt'} · noch nicht im eingelagerten Bestand enthalten.</p>${lotTableHTML(a.incoming, true)}</div>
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
    const gname = (id) => (model.groups.find((g) => g.id === id) || {}).name || '';
    const marke = a.lots.some((l) => l.marke) || a.incoming.some((d) => d.marke);   // gleiche Spalten in beiden Tabellen
    const offerTxt = a.offer.length
      ? a.offer.map((o) => `${esc(priceShort(o.price))}${o.price.label ? ' (' + esc(o.price.label) + ')' : ''} <span class="muted">· ${esc(gname(o.groupId))}</span>`).join('<br>')
      : '<span class="muted">nicht im aktuellen Angebot</span>';
    $('#stock-item-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="sa-title">${esc(a.name)}</h2>${a.merkmale ? `<p class="s-merk-d">${esc(a.merkmale)}</p>` : ''}<p>Art.-Nr. ${esc(a.code)} · ${esc(a.wg.label)} · Bestand vom ${stock.date ? esc(dmy(stock.date)) : '?'}</p></div>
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
        <h3 class="d-h"><span>Im Angebot (Entwurf KW ${esc(model.meta.week || '?')})</span></h3>
        <p style="margin:0">${offerTxt}</p>
      </div>`;
    if (!dlgSA.open) dlgSA.showModal();
  }
  /* Dieselbe Karte im Angebot (Wunsch Inhaber 06.11.2026): Klick auf den Bestand oder eine freie Fläche der Artikelzeile.
     Nur mit „bestand.sehen“ (der Server prüft es beim Laden ebenso, EK-Preise nur mit „bestand.einkaufspreise“).
     Artikel ohne Bestand und ohne erwartete Zugänge zeigen die Karte mit leeren Werten. */
  function bestandKarteMoeglich(it) { return !!(it && it.code && may('bestand.sehen')); }
  async function openBestandKarte(it) {
    if (!bestandKarteMoeglich(it)) return;
    try { await loadStock(); } catch (e) { toast(e.message || 'Bestand konnte nicht geladen werden.', 'err'); return; }
    if (!stock) { toast('Es ist noch kein Bestand übernommen.'); return; }
    const key = S.normCode(it.code);
    const a = stockItems().find((x) => S.normCode(x.code) === key)
      || stockZeile({ code: it.code, name: (masterOf(it.code) || {}).name || it.name, merkmale: '', kg: null, mhd: null, mhdKg: null, lots: [], incoming: [] }, -1, stockMaps());
    zeigeStockKarte(a);
  }

  /* Bestand im Artikel-Dialog des Angebots */
  async function fillItemStock(it) {
    const slot = $('#item-stock');
    if (!slot) return;
    try { await loadStock(); } catch { return; }
    if (!stock || !$('#item-stock')) return;
    const a = it.code && stock.articles.find((x) => S.normCode(x.code) === S.normCode(it.code));
    const cls = a ? mhdClass(a.mhd) : '';
    $('#item-stock').innerHTML = `<span>Bestand (Stand ${stock.date ? esc(mhdShort(stock.date)) : '?'}, nur intern)</span>` + (a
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
    if (roStock) return;
    stockPending = null;
    const head = (t, sub) => `<div class="dlg-head"><div><h2 id="si-title">${t}</h2>${sub ? `<p>${sub}</p>` : ''}</div><button type="button" class="btn icon ghost" data-close aria-label="Schließen">${icon('x')}</button></div>`;
    $('#stock-import-body').innerHTML = `${head('Bestandsliste', esc(file.name))}<div class="dlg-body"><div class="loading"><div class="spinner"></div>Datei wird gelesen …</div></div>`;
    if (!dlgSI.open) dlgSI.showModal();
    try {
      const r = await stockAusDatei(file);
      stockPending = r;
      try { await loadStock(); } catch { /* ignore */ }
      const total = sum(r.articles, 'kg');
      const other = Object.entries(r.stats.other).map(([k, v]) => `${fmtInt.format(v)} × „${esc(k)}“`).join(', ');
      const soon = r.articles.filter((a) => a.mhd && a.mhd <= isoToday(14)).length;
      $('#stock-import-body').innerHTML = `${head('Bestandsliste prüfen', esc(file.name))}
        <div class="dlg-body">
          <div class="imp-sum">
            <div><span>Artikel mit Bestand</span><strong>${fmtInt.format(r.articles.length)}</strong></div>
            <div><span>Eingelagert</span><strong>${esc(kgText(total))}</strong></div>
            <div><span>MHD ≤ 14 Tage</span><strong>${fmtInt.format(soon)}</strong></div>
          </div>
          <label class="fld" style="max-width:220px"><span>Bestandsdatum</span><input type="date" id="si-date" value="${esc(r.date || isoToday())}" required></label>
          <ul class="issues">
            <li class="info"><span class="lvl">Info</span><span>Berücksichtigt: ${plural(r.stats.stored, 'Partie', 'Partien')} mit Status „eingelagert“ und ${plural(r.stats.expected, 'erwarteter Zugang', 'erwartete Zugänge')} mit Status „erfasst“ (separat, nicht im Bestand).${other ? ` Nicht berücksichtigt: ${other}.` : ''}</span></li>
            ${r.stats.skipped ? `<li class="info"><span class="lvl">Info</span><span>${plural(r.stats.skipped, 'Zeile', 'Zeilen')} ohne gültige Artikelnummer oder Menge übersprungen (z. B. „Etiketten“).</span></li>` : ''}
            ${r.stats.noMhd ? `<li class="info"><span class="lvl">Info</span><span>${plural(r.stats.noMhd, 'eingelagerte Partie', 'eingelagerte Partien')} ohne MHD – ${r.stats.noMhd === 1 ? 'zählt' : 'zählen'} zur verfügbaren Menge, nicht zum kürzesten MHD.</span></li>` : ''}
            ${!r.date ? '<li class="info"><span class="lvl">Info</span><span>Bestandsdatum: heute – die Liste gilt für den Tag des Hochladens (die Datei enthält kein Datum).</span></li>' : ''}
            ${stock ? `<li class="info"><span class="lvl">Info</span><span>Ersetzt den bisherigen Bestand vom ${stock.date ? esc(dmy(stock.date)) : '?'} (${fmtInt.format(stock.articles.length)} Artikel).</span></li>` : ''}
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
      stock = r.stock; stockLoaded = true; stockPending = null; stockIdxFor = null;
      refreshAux();
      dlgSI.close();
      toast(`Bestand vom ${dmy(date)} übernommen: ${plural(stock.articles.length, 'Artikel', 'Artikel')}.`, 5000);
      if (currentView === 'stock') renderStockView(); else setView('stock');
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
    for (const a of res.list) lines.push([a.code, res.flat ? stockOrigName(a) : bezeichnungLang(a), stockPriceText(a.price), stockPriceText(a.prevPrice), n2(a.kg), mhdShort(a.mhd).replace('—', ''), n2(a.mhdKg), n2(a.incomingKg), n2(a.totalKg), a.incoming.map((d) => `${n2(d.kg)} kg / ${d.arrival ? dmy(d.arrival) : 'ETA unbekannt'} / ${d.lot || '—'}`).join(' | '), a.wg.label, stock.date ? dmy(stock.date) : ''].map(q).join(';'));
    const blob = new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const el = document.createElement('a');
    el.href = URL.createObjectURL(blob);
    el.download = `Bestand_${stock.date || isoToday()}${isMhdQuery(stockQ) ? '_MHD' : stockQ || Object.keys(stockFilter).length ? '_Auswahl' : ''}.csv`;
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
      const r = await fetch(API + '?action=stock_pdf', { method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf || '' }, body: JSON.stringify({ rows, q: isMhdQuery(stockQ) ? '' : stockQ, mhd: isMhdQuery(stockQ), filter: filterAlle().slice(0, 160) }) });
      if (r.status === 401) { showAuth('expired'); return; }
      if (!r.ok || !(r.headers.get('Content-Type') || '').includes('application/pdf')) {
        let msg = `PDF konnte nicht erstellt werden (${r.status}).`;
        try { const j = await r.json(); if (j.error) msg = j.error; } catch { /* keine JSON-Antwort */ }
        throw new Error(msg);
      }
      const name = (/filename="([^"]+)"/.exec(r.headers.get('Content-Disposition') || '') || [])[1] || `Bestand_${stock.date || isoToday()}.pdf`;
      const url = URL.createObjectURL(await r.blob());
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
     Immer die Liste der Suche „MHD“ (kürzestes MHD bis heute + 14 Tage, früheste zuerst), unabhängig von der aktuellen Suche.
     Der Browser zeichnet das Bild für die E-Mail; Excel, Zahlen und Empfänger kommen vom Server. */
  const mhdListe = () => { const lim = isoToday(14); return stockItems().filter((a) => a.mhd && a.mhd <= lim).sort((a, b) => a.mhd.localeCompare(b.mhd) || byCode(a, b)); };
  const MHD_FARBE = { 'mhd-past': ['#d9d6d2', '#1f1d1a'], 'mhd-0-4': ['#fbe0dd', '#8f1d14'], 'mhd-5-7': ['#fde7d3', '#7a3209'], 'mhd-8-14': ['#fbf0c9', '#6b4a05'] };
  /* Bild für die E-Mail: Schrift wie in der Anwendung (14 px), Spalten knapp, damit das Bild in der E-Mail in Originalgröße
     (Breite = Rückgabe „breite“, CSS-Pixel) gut lesbar ist; gezeichnet in dreifacher Auflösung (scharf beim Vergrößern),
     bei sehr langen Listen in doppelter (Größengrenzen des Servers: lib/bestand-mhd.php). Rückgabe { bild, breite }. */
  function mhdBild(list) {
    const preise = !!stockPrices?.allowed, ZH = 32, KH = 46, RAND = 18;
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
    g.fillText(`${company ? company + ' · ' : ''}MHD-Liste vom ${dmy(isoToday())}`, RAND, 26);
    g.fillStyle = '#666'; g.font = `13.5px ${FONT}`;
    g.fillText(`${list.length} Artikel mit MHD bis ${dmy(isoToday(14))} (früheste zuerst) · Bestand vom ${stock.date ? dmy(stock.date) : '?'} · intern – nicht zur Weitergabe`, RAND, 52);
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
        const f = mhd && MHD_FARBE[a.cls];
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
    if (!list.length) { toast('Kein Artikel mit MHD in den nächsten 14 Tagen oder bereits abgelaufen – es gibt nichts zu senden.', 5000); return; }
    if (!(await confirmBox('MHD-Liste an den Verkauf senden?', `${esc(fmtInt.format(list.length))} Artikel mit MHD bis ${esc(dmy(isoToday(14)))} gehen als Bild in der E-Mail und als Excel-Datei im Anhang an die Empfänger, die unter Verwaltung → E-Mail → Benachrichtigungen („MHD-Liste an den Verkauf“) eingetragen sind.`, 'Senden'))) return;
    if (btn) btn.disabled = true;
    try {
      const r = await api('stock_mhd_senden', { body: { codes: list.map((a) => a.code), ...mhdBild(list) } });
      const bad = r.results.filter((x) => !x.ok);
      toast(`MHD-Liste (${fmtInt.format(r.artikel)} Artikel) gesendet an ${r.results.filter((x) => x.ok).map((x) => x.to).join(', ')}${bad.length ? ` – nicht zugestellt: ${bad.map((x) => x.to).join(', ')}` : ''}.`, 7000);
    } catch (e) {
      toast(e.message || 'MHD-Liste konnte nicht gesendet werden.', 7000);
      if (e.status === 409 && /geändert/.test(e.message || '')) { await loadStock(true); renderStockList(); }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  /* Druck (DIN A4 quer): die Druckfassung setzt app/module/bestand/druck.js – hier nur die Werte als Text, kein Bildschirm-Markup,
     damit Änderungen an der Liste den Druck nicht verschieben (Inhaber 26.11.2026) */
  const druckSumme = (titel, list) => ({ titel, kg: kgText(sum(list, 'kg')), mhdKg: kgText(sum(list, 'mhdKg')), erfasst: kgText(sum(list, 'incomingKg')), gesamt: kgText(sum(list, 'totalKg')) });
  const druckPreis = (p) => (p?.status === 'ambiguous' ? 'mehrere' : stockPriceText(p));
  const druckZeile = (a, flach) => ({
    nr: a.code, name: flach ? stockOrigName(a) : a.name, merkmale: a.merkmale || '',
    preis: druckPreis(a.price), vorwoche: druckPreis(a.prevPrice),
    kg: a.kg == null ? '—' : kgText(a.kg), mhd: mhdShort(a.mhd), stufe: (a.cls || '').replace(/^mhd-/, ''), mhdKg: kgText(a.mhdKg),
    erfasst: kgText(a.incomingKg), eta: a.nextEta ? mhdShort(a.nextEta.t) : '', etaAlt: !!a.nextEta?.alt, gesamt: kgText(a.totalKg),
    zugaenge: a.incoming.map((d) => ({ kg: kgText(d.kg), eta: d.arrival ? dmy(d.arrival).replace(/\.(\d\d)(\d\d)$/, '.$2') : 'ETA unbekannt', info: [d.marke, d.lot ? 'Partie ' + d.lot : ''].filter(Boolean).join(' · ') })),
  });
  function printStock() {
    if (!window.WA?.bestand?.druck) { toast('Die Druckfassung ist noch nicht geladen – bitte die Seite neu laden.'); return; }
    const res = stockResult(stockQ);
    const titel = `${company ? company + ' · ' : ''}Bestand vom ${stock.date ? dmy(stock.date) : '?'}${isMhdQuery(stockQ) ? ` – MHD bis ${dmy(isoToday(14))}` : stockQ ? ` – Suche „${stockQ}“` : ''}${Object.keys(stockFilter).length ? ` – Filter: ${filterAlle()}` : ''}`;
    window.WA.bestand.druck.drucken({
      titel, flach: !!res.flat, preise: !!stockPrices?.allowed,
      kw: { aktuell: stockWeekLabel('current'), vorwoche: stockWeekLabel('previous') },
      gruppen: res.flat ? [{ titel: '', zeilen: res.list.map((a) => druckZeile(a, true)), summe: null }]
        : res.groups.map((g) => ({ titel: g.label, zeilen: g.items.map((a) => druckZeile(a, false)), summe: druckSumme('Summe ' + g.label, g.items) })),
      gesamt: druckSumme('Gesamtsumme', res.list),
    });
  }

  /* ======================= Angebot: Vorwoche, Bestand ======================= */
  let prevWeek = null, prevKey = '', prevMap = new Map();
  let stockIdx = new Map(), stockIdxFor = null;
  async function loadPrev() {
    if (!model) return;
    const key = `${model.meta.year}-${model.meta.week}`;
    if (key === prevKey) return;
    prevKey = key;
    let r;
    try { r = await api('history_prev', { query: `&week=${encodeURIComponent(model.meta.week || '')}&year=${encodeURIComponent(model.meta.year || '')}` }); } catch (e) {
      if (prevKey === key) prevKey = '';   // sonst fehlte die Vorwoche nach einem Netzfehler bis zum Neuladen der Seite
      throw e;
    }
    if (prevKey !== key) return;
    prevWeek = r.week;
    prevMap = new Map();
    for (const it of (prevWeek ? prevWeek.items : [])) {
      if (!it.code) continue;
      const k = S.normCode(it.code);
      if (!prevMap.has(k)) prevMap.set(k, []);
      prevMap.get(k).push(it);
    }
  }
  async function loadAux() {
    await Promise.all([may('bestand.sehen') ? loadStock().catch(() => {}) : Promise.resolve(), loadPrev().catch(() => {})]);
    // Leistung: Bestand und Vorwoche unverändert seit dem letzten Zeichnen → keine ~550 Zellen neu (nur Leiste „Kurzes MHD“)
    if (auxStand.stock === stock && auxStand.prev === prevWeek) { renderMhd(); return; }
    refreshAux();
  }
  /* Stand von Bestand/Vorwoche, mit dem der Editor zuletzt gezeichnet wurde (renderGroups, refreshAux) */
  function auxGemerkt() { auxStand.stock = stock; auxStand.prev = prevWeek; }
  function stockOf(code) {
    if (!stock || !code) return null;
    if (stockIdxFor !== stock) { stockIdx = new Map(stock.articles.map((a) => [S.normCode(a.code), a])); stockIdxFor = stock; }
    return stockIdx.get(S.normCode(code)) || null;
  }
  function prevOf(it) {
    const list = it.code ? prevMap.get(S.normCode(it.code)) : null;
    if (!list || !list.length) return null;
    const n = fold(C.stripFrisch(it.name));
    return list.find((x) => fold(C.stripFrisch(x.name)) === n) || list.find((x) => x.price && x.price.status === 'value') || list[0];
  }
  const prevLabel = () => (prevWeek ? `KW ${prevWeek.week}/${prevWeek.year}` : '');   // KW 42/2026 wie überall
  function auxHeadHTML() {
    return `<th class="e-prev" title="Preis aus dem Preisverlauf${prevWeek ? ' (KW ' + esc(prevWeek.week) + '/' + esc(prevWeek.year) + ')' : ''}">Vorwoche <span class="einh">€/kg</span><small>${esc(prevLabel())}</small></th>`
      + `<th class="e-price">Preis <span class="einh">€/kg</span><small>${istSonder(curOffer) ? esc(sonderText(offerDef(curOffer))) : `KW ${esc(model && model.meta.week || '')}${model && model.meta.year ? '/' + esc(model.meta.year) : ''}`}${curOffer !== OSTD ? ' · ' + esc(offerShort(curOffer)) : ''}</small></th>`   // Sonderangebot: dessen Gültigkeit
      + `<th class="e-stock" title="Verfügbarer Bestand (eingelagert)${stock && stock.date ? ' · Stand ' + esc(dmy(stock.date)) : ''}">Bestand <span class="einh">kg</span><small>${stock && stock.date ? 'Stand ' + esc(mhdShort(stock.date)) : ''}</small></th>`;
  }
  function prevCellHTML(it) {
    const h = prevOf(it);
    const pp = h ? effPrice(h, curOffer) : null;   // Vorwochenpreis in diesem Angebot (Preisverlauf enthält die Angebotspreise)
    const p = pp ? { price: pp } : null;
    const t = !p ? '—' : p.price.status === 'value' ? fmtNum.format(p.price.value) : p.price.status === 'request' ? 'a. Anfr.' : '—';
    const cur = effPrice(it, curOffer) || { status: 'none' }, pv = p && p.price.status === 'value' ? p.price.value : null;
    const d = pv != null && cur.status === 'value' ? Math.round((cur.value - pv) * 1000) / 1000 : null;
    const delta = d ? `<span class="pdelta ${d > 0 ? 'up' : 'down'}">${d > 0 ? '+' : '−'}${fmtNum.format(Math.abs(d))}</span>` : '';
    return `<td class="e-prev${p ? '' : ' none'}" title="${p ? esc(`Preis ${prevLabel()}: ${priceShort(p.price)}`) : 'In der Vorwoche nicht im Angebot'}">${esc(t)}${delta}</td>`;
  }
  function stockCellHTML(it) {
    const a = stockOf(it.code);
    if (!a && !it.code) return '<td class="e-stock none" title="Ohne Artikelnummer kein Bestandsabgleich">—</td>';
    // Wert als Knopf: öffnet die Artikelkarte des Bestands (Partien, MHD, erwartete Zugänge)
    const karte = (inhalt, title, aria) => (bestandKarteMoeglich(it)
      ? `<button type="button" class="e-bst" data-act="bestand" title="${esc(title)} – Partien und Zugänge anzeigen" aria-label="${esc(aria)}, Partien und Zugänge von ${esc(it.name)} anzeigen">${inhalt}</button>`
      : `<span title="${esc(title)}">${inhalt}</span>`);
    if (!a) {
      const t = `Kein verfügbarer Bestand${stock && stock.date ? ' (Bestand vom ' + dmy(stock.date) + ')' : ''}`;
      return `<td class="e-stock none">${karte(`<span class="nostock" title="${esc(t)}" aria-label="Kein verfügbarer Bestand">0,00</span>`, t, 'Kein verfügbarer Bestand')}</td>`;
    }
    const cls = mhdClass(a.mhd);
    const title = `${kgText(a.kg)} verfügbar · kürz. MHD ${mhdShort(a.mhd)}${a.mhdKg != null ? ' (' + kgText(a.mhdKg) + ')' : ''}`;
    return `<td class="e-stock">${karte(`${cls ? `<span class="mhd-dot ${cls}" aria-hidden="true"></span>` : ''}${esc(fmtKg.format(a.kg))}`, title, `Bestand ${kgText(a.kg)}, kürzestes MHD ${mhdShort(a.mhd)}`)}</td>`;
  }
  /* Spalten nach dem Laden von Bestand/Vorwoche aktualisieren, ohne Eingabefelder neu zu zeichnen */
  function refreshAux() {
    if (!model) return;
    const host = $('#groups');
    auxGemerkt();
    host.classList.toggle('no-stock', !stock);
    host.classList.toggle('no-prev', !prevWeek);
    for (const tr of $$('thead tr', host)) {
      $$('th.e-prev, th.e-price, th.e-stock', tr).forEach((th) => th.remove());
      const tmp = document.createElement('tr');
      tmp.innerHTML = auxHeadHTML();
      tr.querySelector('th.e-act').before(...tmp.children);
    }
    for (const tr of $$('tr[data-id]', host)) {
      const it = iById(tr.dataset.id);
      if (!it) continue;
      const tmp = document.createElement('tr');
      tmp.innerHTML = prevCellHTML(it) + stockCellHTML(it);
      const [pc, sc] = [...tmp.children];
      tr.querySelector('td.e-prev').replaceWith(pc);
      tr.querySelector('td.e-stock').replaceWith(sc);
      const sb = tr.querySelector('.vtog.sale');
      if (sb) { const t2 = document.createElement('div'); t2.innerHTML = saleBtnHTML(it) + saleTagHTML(it); sb.replaceWith(t2.firstElementChild); const tag = tr.querySelector('.sale-tag'); if (tag && t2.firstElementChild) tag.replaceWith(t2.firstElementChild); }
    }
    renderMhd();
  }

  /* Artikel des Entwurfs je Artikelnummer (Leiste „Kurzes MHD“, Artikel hinzufügen). Die frühere Leiste „Bestand ohne
     Preis“ ist entfallen (Wunsch des Inhabers, 03.11.2026); die Leiste „Kurzes MHD“ ist beim Öffnen immer zugeklappt. */
  const poolByCode = () => { const m = new Map(); for (const it of model.items) if (it.code) { const k = S.normCode(it.code); if (!m.has(k)) m.set(k, []); m.get(k).push(it); } return m; };

  /* ======================= Artikel hinzufügen (Fenster wie im Einzelangebot) =======================
     Artikel aus Stammdaten und Bestand (Server: angebot_artikel), nach VK-Gruppe. Die Angebotsgruppe ergibt sich aus der
     VK-Gruppe des Artikels: Gruppe mit dieser VK-Gruppe → gleichnamige Gruppe → Gruppe, in der die meisten Artikel dieser
     VK-Gruppe stehen → neue Gruppe. Aufgenommen wird nur ins gewählte Angebot; andere Angebote bleiben unverändert. */
  const awZustand = { grp: null, nurBestand: false, nurAngebot: false };   // „nur mit Bestand“ nicht vorausgewählt (Inhaber, 03.11.2026)
  let awDaten = null, awFest = null;
  async function ladeArtikelwahl() {
    if (awDaten && awDaten.stock === stock && Date.now() - awDaten.t < 120000) return awDaten;
    const r = await api('angebot_artikel');
    awDaten = { t: Date.now(), stock, articles: r.articles || [], bestand: r.bestand, angebot: r.angebot,
      vk: new Map((r.vkGruppen || []).map((g) => [g.nr, g])), vkVon: new Map((r.articles || []).map((a) => [S.normCode(a.code), a.vk || ''])) };
    return awDaten;
  }
  const vkLabel = (nr) => vkName(nr) || (awDaten && awDaten.vk.get(nr) ? awDaten.vk.get(nr).name || '' : '');
  /* Ziel-Angebotsgruppe eines Artikels (anlegen = fehlende Gruppe neu anlegen, sonst nur Name für die Anzeige) */
  function zielGruppe(a, anlegen) {
    if (awFest && gById(awFest)) return gById(awFest);
    const vorh = (model.items.find((x) => x.code && S.normCode(x.code) === S.normCode(a.code)) || null);
    if (vorh && gById(vorh.groupId)) return gById(vorh.groupId);   // schon im Entwurf (anderes Angebot): Gruppe bleibt
    const vk = a.vk || '';
    let g = null;
    if (vk) {
      g = model.groups.find((x) => x.vk === vk) || null;
      const nm = fold(vkLabel(vk));
      if (!g && nm) g = model.groups.find((x) => fold(x.name) === nm) || null;
      if (!g && awDaten) {
        const n = new Map();
        for (const it of model.items) if (it.code && awDaten.vkVon.get(S.normCode(it.code)) === vk) n.set(it.groupId, (n.get(it.groupId) || 0) + 1);
        const best = [...n].sort((x, y) => y[1] - x[1])[0];
        if (best) g = gById(best[0]) || null;
      }
      if (g) return g;
      const name = vkLabel(vk) || `VK-Gruppe ${vk}`;
      if (!anlegen) return { name: name + ' (neue Gruppe)', neu: true };
      g = { id: uid('g'), name, section: '', vk };
      model.groups.push(g);
      return g;
    }
    // ohne VK-Gruppe: Gruppe mit der nächstliegenden Artikelnummer derselben Warengruppe, sonst „Weitere Artikel“
    const n = Number(a.code), wg = S.warengruppe(a.code).order;
    let best = null, dist = Infinity;
    if (/^\d+$/.test(String(a.code))) for (const it of model.items) {
      if (!it.code || !/^\d+$/.test(it.code) || S.warengruppe(it.code).order !== wg) continue;
      const d = Math.abs(Number(it.code) - n);
      if (d < dist) { dist = d; best = it.groupId; }
    }
    if (best && gById(best)) return gById(best);
    g = model.groups.find((x) => fold(x.name) === 'weitere artikel') || null;
    if (g) return g;
    if (!anlegen) return { name: 'Weitere Artikel (neue Gruppe)', neu: true };
    g = { id: uid('g'), name: 'Weitere Artikel', section: '' };
    model.groups.push(g);
    return g;
  }
  /* Preise aus der Artikelauswahl lesen: Map(key → Preis | null) oder Fehlertext */
  function preiseLesen(liste, preise, K) {
    const ps = new Map();
    for (const a of liste) {
      const t = String(preise.get(K(a.code)) || '').trim();
      if (!t) { ps.set(K(a.code), null); continue; }
      const p = inputToPrice(t);
      if (!p) return `Preis bei ${a.code} nicht lesbar – z. B. 12,50 oder „a. Anfr.“.`;
      ps.set(K(a.code), p.status === 'none' ? null : p);
    }
    return ps;
  }
  /* Artikel der Auswahl in das gewählte Angebot aufnehmen (andere Angebote bleiben unverändert): steht der Artikel schon
     in einem anderen Angebot, wird dieser Eintrag aufgenommen, sonst neu angelegt (Gruppe aus der VK-Gruppe).
     Rückgabe: Map(key → Artikel-ID) */
  function artikelAufnehmen(liste, ps, K) {
    const std = curOffer === OSTD, pool = poolByCode();   // erst hier: bei offenem Fenster kann der Abgleich den Entwurf ersetzen
    const ids = new Map();
    for (const a of liste) {
      const p = ps.get(K(a.code));
      const vorh = (pool.get(S.normCode(a.code)) || []).find((x) => !inOffer(x, curOffer));
      if (vorh) {   // steht schon in einem anderen Angebot; „Artikel in diese Gruppe“ gilt dann nur für dieses Angebot
        empfehlungNichtUebernehmen(vorh, curOffer); aufnehmen(vorh, curOffer, p);
        if (!std && awFest && gById(awFest)) setzeGruppe(vorh, curOffer, awFest);
        ids.set(K(a.code), vorh.id); continue;
      }
      const g = zielGruppe(a, true);
      const m = masterOf(a.code);
      // gepflegte Stammdaten-Bezeichnung unverändert, sonst Vorschlag aus der Bestandsliste (ohne „frisch“, Marke Fleischmeister)
      const name = m && C.clean(m.name) ? C.clean(m.name) : C.nameVorschlag(C.clean(a.name || a.code), g);
      const it = { id: uid('n'), code: a.code, name, ...C.suggestAttributes(name, g.name, g.section || ''), groupId: g.id, price: std && p ? p : { status: 'none' }, altPrices: [] };
      const quelle = m || a;
      if (C.CATEGORY_ORDER.includes(quelle.category)) it.category = quelle.category;
      if (C.CONDITIONS.includes(quelle.condition)) it.condition = quelle.condition;
      if (quelle.origin) it.origin = quelle.origin;
      let at = -1;
      model.items.forEach((x, i) => { if (gruppeIn(x, curOffer) === g.id) at = i; });
      model.items.splice(at < 0 ? model.items.length : at + 1, 0, it);
      if (!std) { nurIn(it, curOffer); aufnehmen(it, curOffer, p); }
      ids.set(K(a.code), it.id);
    }
    if (!(awFest && gById(awFest))) inEigeneGruppen(curOffer, [...ids.values()].map(iById));
    return ids;
  }
  async function openArtikelwahl(opt = {}) {
    if (ro || !model) return;
    awFest = opt.gruppe || null;
    let d;
    try { d = await ladeArtikelwahl(); } catch (ex) { toast(ex.message, 6000); return; }
    const K = window.WA.artikelwahl.key;
    const pool = poolByCode();
    const art = new Map();
    const eintrag = (a, items) => {
      const stdIt = items.find((i) => inOffer(i, OSTD));
      return { ...a, name: (items[0] && items[0].name) || a.name, name0: a.name, stdPrice: stdIt ? stdIt.price : null, inOffer: !!stdIt };
    };
    for (const a of d.articles) art.set(K(a.code), eintrag(a, pool.get(S.normCode(a.code)) || []));
    for (const items of pool.values()) {   // Artikelnummern nur im Entwurf (ohne Stammdaten und Bestand)
      const it = items[0];
      if (!art.has(K(it.code))) art.set(K(it.code), eintrag({ code: it.code, name: it.name, category: it.category, origin: it.origin, condition: it.condition, vk: null, ...(d.bestand ? { kg: 0, incomingKg: 0, totalKg: 0, mhd: null, lots: [], incoming: [] } : {}) }, items));
    }
    const drin = () => { const out = new Set(); for (const it of model.items) if (it.code && inOffer(it, curOffer)) out.add(K(it.code)); return out; };
    const fest = awFest && gById(awFest);
    const std = curOffer === OSTD;
    const vorschlag = (a) => {
      if (!std && a.stdPrice && (a.stdPrice.status === 'value' || a.stdPrice.status === 'request')) return priceToInput(a.stdPrice);
      const h = prevOf({ code: a.code, name: a.name });
      const pp = h ? effPrice(h, curOffer) : null;
      if (pp && (pp.status === 'value' || pp.status === 'request')) return priceToInput(pp);
      const vorh = (pool.get(S.normCode(a.code)) || [])[0];
      return std && vorh && vorh.price && vorh.price.status !== 'none' ? priceToInput(vorh.price) : '';
    };
    window.WA.artikelwahl.oeffnen({
      artikel: art, meta: { bestand: d.bestand, angebot: { week: model.meta.week }, ek: false, vk: d.vk }, zustand: awZustand,
      titel: 'Artikel hinzufügen',
      subHTML: `in <strong>${esc(offerName(curOffer))}</strong> · nur in diesem Angebot${fest ? ` · Gruppe „${esc(fest.name)}“` : ''}`,
      drin, drinText: 'schon enthalten', angebotText: std ? null : 'nur im Wochenangebot',
      preis: { titel: 'Preis hier', vorschlag, platzhalter: () => (std ? 'ohne Preis' : 'a. Anfr.') },
      ziel: (a) => zielGruppe(a, false).name,
      zielHinweis: fest ? `Alle markierten Artikel kommen in die Gruppe „${fest.name}“. Andere Angebote bleiben unverändert.` : 'Die Gruppe kommt automatisch aus der VK-Gruppe des Artikels. Andere Angebote bleiben unverändert.',
      okVerb: 'übernehmen', okLeer: 'Übernehmen',
      extra: [{ id: 'frei', label: 'Freie Position', icon: 'plus' }],
      vorauswahl: opt.code ? [opt.code] : [], q: opt.code || '',
      onExtra(id) {
        if (id !== 'frei') return;
        window.WA.artikelwahl.schliessen();
        pushUndo();
        const vis = sichtbareGruppen();
        const g = (fest && gById(fest.id)) || (awZustand.grp && awZustand.grp !== '*' && awZustand.grp !== '–' ? zielGruppe({ code: '', vk: awZustand.grp }, true) : vis[vis.length - 1]) || zielGruppe({ code: '' }, true);
        const it = newItem(g.id);
        changed({ render: true });
        const inp = $(`tr[data-id="${CSS.escape(it.id)}"] input.e-nm`);
        if (inp) { inp.scrollIntoView({ block: 'center', behavior: 'smooth' }); inp.focus(); inp.select(); }
      },
      uebernehmen(liste, preise) {
        const ps = preiseLesen(liste, preise, K);
        if (typeof ps === 'string') return ps;
        pushUndo();
        const neu = [...artikelAufnehmen(liste, ps, K).values()];
        changed({ render: true });
        const first = neu.map((id) => $(`tr[data-id="${CSS.escape(id)}"]`)).find(Boolean);
        if (first) first.scrollIntoView({ block: 'center', behavior: 'smooth' });
        for (const id of neu) { const tr = $(`tr[data-id="${CSS.escape(id)}"]`); if (tr) { tr.classList.add('remote-hit'); setTimeout(() => tr.classList.remove('remote-hit'), 2600); } }
        toast(`${plural(neu.length, 'Artikel', 'Artikel')} in „${offerShort(curOffer)}“ übernommen – andere Angebote bleiben unverändert.`, 5000);
        return true;
      },
    });
  }
  $('#btn-add-art').addEventListener('click', () => openArtikelwahl());
  /* Werbung schalten: Artikel des gewählten Angebots (in der Reihenfolge des Editors) an admin-werbung.js übergeben */
  /* Artikel eines Angebots für das Fenster „Werbung schalten“ (Reihenfolge wie im Editor) */
  function werbKandidaten(oid) {
    return inReihenfolge(model.items.filter((it) => inOffer(it, oid)), oid)
      .map((it) => {
        const sv = C.saleFor(it, oid), p = effPrice(it, oid);
        return { id: it.id, code: it.code || '', name: nameIn(it, oid), merkmale: [it.origin, it.condition !== 'unbekannt' ? C.CONDITION_LABELS[it.condition] : ''].filter(Boolean).join(' · '),
          preis: sv != null ? 'Empfehlung ' + fmtNum.format(sv) + ' €/kg' : p ? priceShort(p) : '' };
      });
  }
  /* Artikelauswahl für die Werbung (gemeinsames Fenster admin-artikelwahl.js): Filter „nur in diesem Angebot“ nicht
     vorausgewählt (Inhaber 05.11.2026), Bestand sichtbar, aber ohne Filter; beworbene Artikel vorausgewählt. Artikel, die noch nicht im Angebot stehen
     (Filter aus), werden mit Preis aufgenommen wie bei „Artikel hinzufügen“. fertig(ids, artikel) gibt die Auswahl zurück. */
  const werbZustand = { grp: '*', nurBestand: false, nurAngebot: false };
  async function werbungAuswahl(oid, ids, fertig) {
    if (ro || oid !== curOffer) return;
    let d;
    try { d = await ladeArtikelwahl(); } catch (ex) { toast(ex.message, 6000); return; }
    awFest = null;
    Object.assign(werbZustand, { grp: '*', nurAngebot: false, nurBestand: false });   // jedes Mal: alle Gruppen, ohne Filter („nur in …“ nicht vorausgewählt)
    const K = window.WA.artikelwahl.key, std = oid === OSTD;
    const pool = poolByCode();
    const ohneNr = (it) => '~' + it.id;   // Positionen ohne Artikelnummer: eigener Schlüssel, ohne angezeigte Nummer
    const byIdM = new Map(model.items.map((i) => [i.id, i]));
    const imAngebot = () => {              // Schlüssel → Artikel im Angebot (beworbene zuerst)
      const m = new Map();
      for (const id of ids) { const it = iById(id); if (it && inOffer(it, oid)) m.set(K(it.code || ohneNr(it)), it.id); }
      for (const it of model.items) if (inOffer(it, oid)) { const k = K(it.code || ohneNr(it)); if (!m.has(k)) m.set(k, it.id); }
      return m;
    };
    const idVon = imAngebot();
    const leer = d.bestand ? { kg: 0, incomingKg: 0, totalKg: 0, mhd: null, lots: [], incoming: [] } : {};
    const art = new Map();
    const eintrag = (a, items) => {
      const hier = idVon.get(K(a.code)), it = hier && byIdM.get(hier), stdIt = items.find((i) => inOffer(i, OSTD));
      return { ...a, name: (it && it.name) || (items[0] && items[0].name) || a.name, stdPrice: stdIt ? stdIt.price : null, inOffer: !!it, hier: it ? effPrice(it, oid) : null };
    };
    for (const a of d.articles) art.set(K(a.code), eintrag(a, pool.get(S.normCode(a.code)) || []));
    for (const items of pool.values()) {   // Artikelnummern nur im Entwurf (ohne Stammdaten und Bestand)
      const it = items[0];
      if (!art.has(K(it.code))) art.set(K(it.code), eintrag({ code: it.code, name: it.name, category: it.category, origin: it.origin, condition: it.condition, vk: null, ...leer }, items));
    }
    for (const it of model.items) if (!it.code && inOffer(it, oid)) {
      art.set(K(ohneNr(it)), { code: ohneNr(it), nr: '', name: it.name, category: it.category, origin: it.origin, condition: it.condition, vk: null, ...leer, stdPrice: inOffer(it, OSTD) ? it.price : null, inOffer: true, hier: effPrice(it, oid) });
    }
    const vorschlag = (a) => {
      if (!std && a.stdPrice && (a.stdPrice.status === 'value' || a.stdPrice.status === 'request')) return priceToInput(a.stdPrice);
      const h = prevOf({ code: a.code, name: a.name });
      const pp = h ? effPrice(h, oid) : null;
      return pp && (pp.status === 'value' || pp.status === 'request') ? priceToInput(pp) : '';
    };
    window.WA.artikelwahl.oeffnen({
      artikel: art, meta: { bestand: d.bestand, angebot: { week: model.meta.week }, ek: false, vk: d.vk }, zustand: werbZustand,
      titel: 'Artikel für die Werbung',
      subHTML: `Werbung in <strong>${esc(offerName(oid))}</strong> · höchstens ${WERB_MAX} Artikel · Reihenfolge und Hinweise danach im Fenster „Werbung schalten“`,
      drin: () => new Set(), angebotText: `nur in „${offerShort(oid)}“`,
      preis: { titel: 'Preis hier', fest: (a) => (!a.inOffer ? null : !a.hier ? '' : a.hier.status === 'value' ? F.euroKg(a.hier.value) : a.hier.status === 'request' ? 'auf Anfrage' : '—'), vorschlag, platzhalter: () => (std ? 'ohne Preis' : 'a. Anfr.') },
      fussText: 'Artikel, die noch nicht im Angebot stehen, werden mit dem Preis aufgenommen.',
      max: WERB_MAX, maxText: `Höchstens ${WERB_MAX} Artikel in der Werbung – bitte Auswahl verkleinern.`,
      okVerb: 'übernehmen', okLeer: 'Übernehmen', leerText: 'Artikel markieren, die beworben werden sollen.',
      vorauswahl: ids.map((id) => { const it = byIdM.get(id); return it ? it.code || ohneNr(it) : null; }).filter(Boolean),
      uebernehmen(liste, preise) {
        if (oid !== curOffer) return true;
        const da = imAngebot(), neuL = liste.filter((a) => !a.inOffer && !da.has(K(a.code)));   // Stand beim Übernehmen
        const ps = preiseLesen(neuL, preise, K);
        if (typeof ps === 'string') return ps;
        let neu = new Map();
        if (neuL.length) {
          pushUndo();
          neu = artikelAufnehmen(neuL, ps, K);
          changed({ render: true });
          toast(`${plural(neuL.length, 'Artikel', 'Artikel')} in „${offerShort(oid)}“ aufgenommen – andere Angebote bleiben unverändert.`, 5000);
        }
        // Reihenfolge: bisher beworbene zuerst (wie gehabt), dann die neu markierten in der Reihenfolge der Auswahl
        const aus = liste.map((a) => da.get(K(a.code)) || neu.get(K(a.code))).filter(Boolean);
        fertig([...ids.filter((id) => aus.includes(id)), ...aus.filter((id) => !ids.includes(id))], werbKandidaten(oid));
        return true;
      },
    });
  }
  function openWerbung() {
    if (!model || !window.WA.werbung) return;
    const oid = curOffer;
    const bild = (e) => JSON.stringify(werbBloecke(e).map((b) => [b.titel || '', b.text || '', b.artikel.map((a) => [a.id, a.text || ''])]));
    const vorher = bild(werbungVon(oid));
    window.WA.werbung.oeffnen({
      angebot: offerShort(oid), eintrag: werbungVon(oid), artikel: werbKandidaten(oid), max: WERB_MAX, ro,
      auswaehlen: (ids, fertig) => werbungAuswahl(oid, ids, fertig),
      async uebernehmen(e) {
        const jetzt = bild(werbungVon(oid));
        if (jetzt !== vorher && jetzt !== bild(e) && !(await confirmBox('Werbung inzwischen geändert', `Jemand anderes hat die Werbung in „${esc(offerShort(oid))}“ geändert, während das Fenster offen war. Ihre Fassung ersetzt sie; „Abbrechen“ behält die andere.`, 'Überschreiben', true))) return;
        if (ro || oid !== curOffer) return;
        if (!e && !werbungVon(oid)) return;
        pushUndo();
        const w = model.meta.werbung = model.meta.werbung || {};
        if (e) w[oid] = e; else delete w[oid];
        if (!Object.keys(w).length) delete model.meta.werbung;
        changed({ render: true });
        toast(e ? `${werbBloecke(e).length > 1 ? '2 Werbungen' : 'Werbung'} für „${offerShort(oid)}“ übernommen (${plural(werbArtikelZahl(e), 'Artikel', 'Artikel')}) – für Kunden sichtbar nach „Veröffentlichen“.` : `Werbung für „${offerShort(oid)}“ beendet – wirksam nach „Veröffentlichen“.`, 5000);
      },
    });
  }
  $('#btn-werbung').addEventListener('click', openWerbung);

  /* ======================= Aufbau des Angebots (Knopf „Editor“, Fenster app/module/angebot/aufbau.js) =======================
     Reihenfolge der Gruppen, ihr Bereich (g.section) und die Gruppe der Artikel gelten nur für das gewählte Angebot (Inhaber
     19.11.2026): gemeinsam genutzte Gruppen werden vorher getrennt (gruppenTrennen), die Gruppen des Angebots tauschen nur
     ihre Plätze in model.groups, ein Artikel wechselt die Gruppe über setzeJeAngebot. Die Reihenfolge der Artikel ordnet ein
     Angebot mit eigener Artikelliste nur für sich (it.stellen, artikelOrdnen).
     Gespeichert wird über den Entwurf (save_draft mit Revision, Recht angebot.bearbeiten auf dem Server). Kundenangebot „folgt
     dem Wochenangebot“: nur ansehen; mit Angebotskategorien ordnen die Stammdaten Bereiche und Gruppen, Artikel bleiben änderbar. */
  function aufbauSperre() {
    if (followsStd(curOffer)) return { art: 'folgt', text: `„${offerName(curOffer)}“ folgt dem Wochenangebot und übernimmt dessen Aufbau. Ändern Sie die Reihenfolge im Wochenangebot.` };
    if (kategorienAktiv()) return { art: 'kategorien', text: 'Bereiche und Gruppen ordnen die Angebotskategorien der Stammdaten (Verwaltung → Angebotskategorien). Die Artikel lassen sich hier verschieben.' };
    return null;
  }
  /* Knopf „Editor“: nur mit Bearbeitungsrecht; ohne eigenen Aufbau gekennzeichnet (Fenster nur zum Ansehen) */
  function aufbauKnopf() {
    const b = $('#btn-aufbau'), s = !ro && model ? aufbauSperre() : null;
    if (!b) return;
    b.hidden = ro || !model;   // nur wer das Angebot bearbeiten darf (der Server prüft beim Speichern dasselbe Recht)
    const d = $('#btn-design'); if (d) d.hidden = b.hidden;   // Knopf „Design“ (app/module/angebot/design.js): dasselbe Recht
    b.classList.toggle('gesperrt', !!s && s.art === 'folgt');
    b.title = s ? (s.art === 'folgt' ? 'Nur ansehen: ' : '') + s.text : 'Aufbau des Angebots: Reihenfolge der Bereiche, Gruppen und Artikel festlegen';
  }
  /* Gruppen des gewählten Angebots in Angebotsreihenfolge mit ihren Artikeln (nur die dieses Angebots); stand = Reihenfolge,
     Bereiche und Artikel je Gruppe (Vergleich beim Übernehmen) */
  function aufbauDaten() {
    const art = new Map();
    for (const it of folge(curOffer)) { const g = gruppeIn(it, curOffer); if (!art.has(g)) art.set(g, []); art.get(g).push({ id: it.id, code: it.code || '', name: nameIn(it, curOffer), eigen: !!eigenGruppe(it, curOffer) }); }
    const gruppen = sichtbareGruppen().map((g) => ({ id: g.id, name: g.name, bereich: g.section || '', n: (art.get(g.id) || []).length, artikel: art.get(g.id) || [] }));
    return { angebot: offerName(curOffer), std: curOffer === OSTD, sperre: aufbauSperre(), gruppen,
      stand: JSON.stringify(gruppen.map((g) => [g.id, g.bereich, g.artikel.map((a) => a.id)])) };
  }
  /* neu = [{id, bereich, artikel: [Artikel-IDs]}] in der gewünschten Reihenfolge (alle Gruppen und Artikel des Angebots);
     stand = aufbauDaten().stand beim Öffnen. Erst eigene Speicherungen abwarten und den Stand des Servers holen: hat jemand
     anderes den Aufbau inzwischen geändert, wird nichts übernommen ({konflikt, wer, daten}). Sonst wie jede Änderung:
     Rückgängig, Entwurf sofort speichern (Notiz „aufbau“ fürs Protokoll). */
  async function aufbauUebernehmen(neu, stand) {
    if (ro || !model) return { fehler: 'Sie dürfen dieses Angebot nicht bearbeiten.' };
    let wer = '';
    const ruhe = async () => { for (let i = 0; i < 150 && (saving || queued || pulling); i++) await new Promise((r) => setTimeout(r, 100)); };
    try {
      clearTimeout(saveTimer);
      if (!saving && savePending()) await saveNow();
      await ruhe();
      const d = await api('draft_ping', { body: {} });
      wer = d.savedBy || '';
      if (d.revision !== revision) await pullRemote();
    } catch (e) { return { fehler: e.message || String(e) }; }
    if (saveError) return { fehler: 'Der Entwurf ist nicht gespeichert: ' + saveError };
    const jetzt = aufbauDaten(), sp = jetzt.sperre;
    if (sp && sp.art === 'folgt') return { konflikt: true, grund: 'folgt', daten: jetzt };
    if (jetzt.stand !== stand) return { konflikt: true, grund: 'stand', wer, daten: jetzt };
    neu = Array.isArray(neu) ? neu : [];
    const ids = new Set(jetzt.gruppen.map((g) => g.id)), reihe = neu.map((x) => x && x.id);
    const alleArt = new Set(jetzt.gruppen.flatMap((g) => g.artikel.map((a) => a.id))), artNeu = neu.flatMap((x) => (Array.isArray(x.artikel) ? x.artikel : []));
    if (reihe.length !== ids.size || new Set(reihe).size !== ids.size || !reihe.every((id) => ids.has(id))
      || artNeu.length !== alleArt.size || new Set(artNeu).size !== alleArt.size || !artNeu.every((id) => alleArt.has(id))) return { fehler: 'Der Aufbau ist unvollständig – bitte das Fenster neu öffnen.' };
    const bereich = new Map(neu.map((x) => [x.id, C.clean(x.bereich || '')]));
    // Gruppen des Angebots tauschen nur ihre Plätze in model.groups – Gruppen anderer Angebote bleiben, wo sie sind
    const plaetze = (anker, folge) => { const out = model.groups.slice(); let k = 0; model.groups.forEach((g, i) => { if (anker.has(g.id)) out[i] = gById(folge[k++]); }); return out; };
    const ordnung = plaetze(ids, reihe);
    const gruppenNeu = JSON.stringify(ordnung.map((g) => [g.id, bereich.has(g.id) ? bereich.get(g.id) : g.section || '']));
    const gruppenAlt = JSON.stringify(model.groups.map((g) => [g.id, g.section || '']));
    if (sp && sp.art === 'kategorien' && gruppenNeu !== gruppenAlt) return { konflikt: true, grund: 'kategorien', daten: jetzt };   // Gruppen ordnen dann die Stammdaten
    const artAlt = new Map(jetzt.gruppen.map((g) => [g.id, JSON.stringify(g.artikel.map((a) => a.id))]));
    const artGeaendert = neu.some((x) => JSON.stringify(x.artikel) !== artAlt.get(x.id));
    if (gruppenNeu === gruppenAlt && !artGeaendert) return { ok: true, unveraendert: true };
    const vorher = JSON.stringify(model);
    // Reihenfolge oder Bereiche der Gruppen geändert: gemeinsam genutzte Gruppen des Angebots vorher trennen. Ein verschobener
    // Artikel wechselt nur hier die Gruppe (artikelOrdnen → setzeJeAngebot), die Gruppe selbst ändert sich dabei nicht.
    const platz = new Map(model.groups.map((g, i) => [g.id, i]));   // nur Gruppen trennen, deren Platz oder Bereich sich ändert
    const anders = new Set(ordnung.filter((g, i) => platz.get(g.id) !== i || (bereich.has(g.id) && bereich.get(g.id) !== (g.section || ''))).map((g) => g.id));
    const zu = anders.size ? gruppenTrennen(anders) : new Map();
    const nid = (id) => zu.get(id) || id;
    if (artGeaendert && !artikelOrdnen(new Map(neu.map((x) => [nid(x.id), x.artikel])), curOffer)) { model = JSON.parse(vorher); return { fehler: 'Die Artikel ließen sich nicht ordnen – bitte das Fenster neu öffnen.' }; }
    undoStack.push(vorher);
    if (undoStack.length > 50) undoStack.shift();
    $('#btn-undo').disabled = false;
    model.groups.splice(0, model.groups.length, ...plaetze(new Set([...ids].map(nid)), reihe.map(nid)));
    for (const [id, b] of bereich) gById(nid(id)).section = b;
    saveNote = { type: 'aufbau' };
    changed({ render: true });
    await saveNow();
    await ruhe();   // nach einem Konflikt (409) läuft die Wiederholung ohne await weiter
    return { ok: true, gespeichert: !saveError };
  }

  /* ======================= Empfehlung (früher „Sonderpreis“; mit Preis: Sonderposten solange der Vorrat reicht) =======================
     Empfehlung je Artikel: Grundwert (Empfehlungspreis oder ohne Preisänderung) für die Angebote, je Angebot änderbar
     (wie oben / eigener Preis / ohne Preisänderung / keine). Neu gesetzt gilt sie nur im gerade bearbeiteten Angebot –
     alle anderen Angebote mit dem Artikel stehen auf „keine Empfehlung“. Mit Preis sehen Kunden den bisherigen Preis
     durchgestrichen und der Artikel wird ohne Bestand ausgeblendet; ohne Preis wird er nur hervorgehoben. */
  const dlgSale = $('#dlg-sale');
  let saleId = null, saleAlt = '';   // saleAlt: Empfehlung beim Öffnen (saleAktuell)
  const EMPF_MODI = [['base', 'wie oben'], ['own', 'eigener Preis'], ['mark', 'ohne Preisänderung'], ['none', 'keine Empfehlung']];
  /* Auswahl einer Zeile im Empfehlungsfenster aus der Empfehlung sl (it.sale); eine neue Empfehlung gilt nur im gerade
     bearbeiteten Angebot, sonst „keine Empfehlung“ */
  function empfModus(sl, oid) {
    const s = sl && (typeof sl.value === 'number' || sl.mark) ? sl : null, o = s && s.offers && s.offers[oid];
    return !s ? (oid === curOffer ? 'base' : 'none') : !o ? 'base' : o.status === 'none' ? 'none' : o.status === 'mark' ? 'mark' : 'own';
  }
  function openSale(id) {
    const it = iById(id);
    if (!it) return;
    saleId = id; saleAlt = JSON.stringify(it.sale || null);
    const sl = it.sale && (typeof it.sale.value === 'number' || it.sale.mark) ? it.sale : null, a = stockOf(it.code), cls = a ? mhdClass(a.mhd) : '';
    const ids = offersOf(it).sort((x, y) => (y === curOffer) - (x === curOffer));   // gerade bearbeitetes Angebot zuerst
    const rows = ids.map((oid) => {
      const o = sl && sl.offers && sl.offers[oid], mode = empfModus(sl, oid);
      const norm = effPrice(it, oid);
      return `<tr data-soid="${esc(oid)}"${oid === curOffer ? ' class="sp-akt"' : ''}><td>${esc(offerShort(oid))}${oid === curOffer ? ' <small class="muted">(dieses Angebot)</small>' : ''}</td><td class="sp-norm">${norm ? esc(priceShort(norm)) : '—'}</td>
        <td><select class="in" data-sm aria-label="Empfehlung ${esc(offerShort(oid))}">${EMPF_MODI.map(([v, t]) => `<option value="${v}"${mode === v ? ' selected' : ''}>${t}</option>`).join('')}</select></td>
        <td class="sp-own"><input class="in num" data-sv inputmode="decimal" value="${mode === 'own' ? esc(fmtNum.format(o.value)) : ''}" placeholder="€/kg" aria-label="Eigener Empfehlungspreis ${esc(offerShort(oid))}"${mode === 'own' ? '' : ' hidden'}></td></tr>`;
    }).join('');
    const stockLine = !it.code ? `<p class="notice k-pend">${icon('info', 'sm')}<span>Ohne Artikelnummer ist kein Bestandsabgleich möglich – mit Empfehlungspreis wird der Artikel dann nicht automatisch ausgeblendet.</span></p>`
      : !stock ? '' : !a ? `<p class="notice k-pend">${icon('info', 'sm')}<span>Laut Bestand vom ${esc(dmy(stock.date || ''))} ist <strong>kein Bestand</strong> vorhanden – mit Empfehlungspreis wird der Artikel in allen Angeboten automatisch ausgeblendet.</span></p>` : '';
    $('#sale-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="sp-title">Empfehlung</h2><p>${esc(it.code || '—')} · ${esc(it.name)}${a ? ` · ${esc(kgText(a.kg))} verfügbar · kürz. MHD <span class="${cls}">${esc(mhdShort(a.mhd))}</span>` : ''}</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body">
        ${stockLine}
        <label class="fld sp-base"><span>Empfehlungspreis <span class="einh">€/kg</span> <small class="muted">(optional – leer: nur hervorheben, Preis bleibt)</small></span><input name="value" inputmode="decimal" value="${sl && typeof sl.value === 'number' ? esc(fmtNum.format(sl.value)) : ''}" placeholder="leer = ohne Preisänderung"></label>
        <table class="etab sptab"><thead><tr><th>Angebot</th><th class="sp-norm">Normalpreis</th><th>Empfehlung</th><th></th></tr></thead><tbody>${rows}</tbody></table>
        <p class="hint">Gilt nur in den Angeboten, die den Artikel enthalten (oben aufgeführt). <strong>Mit Preis:</strong> Kunden sehen „Sonderposten – solange der Vorrat reicht“ und den bisherigen Preis durchgestrichen; ist laut Bestandsliste kein Bestand mehr da, wird der Artikel automatisch ausgeblendet. <strong>Ohne Preis:</strong> der Artikel wird nur hervorgehoben (Kennzeichen „Empfehlung“). Wirksam nach dem Veröffentlichen.</p>
        <p class="form-err" id="sp-err" role="alert"></p>
      </div>
      <div class="dlg-foot">${sl ? `<span class="left"><button type="button" class="btn ghost danger" data-sp="remove">${icon('trash', 'sm')}Empfehlung entfernen</button></span>` : ''}<button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('check')}Übernehmen</button></div>`;
    if (!dlgSale.open) dlgSale.showModal();
    $('#sale-body [name="value"]').focus();
  }
  /* Hat jemand anderes die Empfehlung bei offenem Fenster geändert, zeigt es den neuen Stand – sonst überschriebe „Übernehmen“ sie still */
  function saleAktuell(it) {
    if (JSON.stringify(it.sale || null) === saleAlt) return true;
    openSale(it.id);
    $('#sp-err').textContent = 'Die Empfehlung wurde inzwischen von jemand anderem geändert. Die neue Fassung ist geladen – bitte prüfen und erneut übernehmen.';
    return false;
  }
  $('#sale-body').addEventListener('change', (e) => {
    if (!e.target.matches('[data-sm]')) return;
    const inp = e.target.closest('tr').querySelector('[data-sv]');
    inp.hidden = e.target.value !== 'own';
    if (!inp.hidden) inp.focus();
  });
  $('#sale-body').addEventListener('click', (e) => {
    if (e.target.closest('[data-close]')) { dlgSale.close(); return; }
    if (!e.target.closest('[data-sp="remove"]') || ro) return;
    const it = iById(saleId);
    if (!it || !saleAktuell(it)) return;
    pushUndo();
    // nur in diesem Angebot entfernen – andere Angebote behalten ihre Empfehlung (Inhaber 19.11.2026)
    it.sale.offers = { ...(it.sale.offers || {}), [curOffer]: { status: 'none' } };
    if (!offersOf(it).some((o) => C.empfehlungFor(it, o))) delete it.sale;
    dlgSale.close();
    changed({ row: it.id });
    toast(`Empfehlung in „${offerShort(curOffer)}“ entfernt (wirksam nach dem Veröffentlichen).`);
  });
  $('#sale-body').addEventListener('submit', (e) => {
    e.preventDefault();
    const it = iById(saleId);
    if (!it || ro || !saleAktuell(it)) return;
    const err = (m) => { $('#sp-err').textContent = m; };
    const t = e.target.elements.value.value.trim();
    const base = t ? C.parsePrice(t) : null;
    if (base && (base.status !== 'value' || base.invalid)) { err('Empfehlungspreis nicht lesbar – z. B. 9,90, oder leer lassen (ohne Preisänderung).'); return; }
    const offersOut = {};
    let aktiv = 0;
    for (const tr of $$('#sale-body tr[data-soid]')) {
      const oid = tr.dataset.soid, mode = tr.querySelector('[data-sm]').value;
      if (mode !== 'none') aktiv++;
      if (mode === 'none' || mode === 'mark') offersOut[oid] = { status: mode };
      if (mode === 'own') {
        const p = C.parsePrice(tr.querySelector('[data-sv]').value);
        if (p.status !== 'value' || p.invalid) { err(`Eigener Empfehlungspreis für „${offerShort(oid)}“ fehlt oder ist nicht lesbar.`); return; }
        offersOut[oid] = { value: p.value };
      }
    }
    if (!aktiv) { err('In keinem Angebot ausgewählt – mindestens ein Angebot auf „wie oben“ stellen oder „Empfehlung entfernen“.'); return; }
    pushUndo();
    const alt = it.sale;
    it.sale = { ...(base ? { value: base.value } : { mark: true }), ...(Object.keys(offersOut).length ? { offers: offersOut } : {}), since: (it.sale && it.sale.since) || isoToday() };
    // „wie oben“ in einem anderen, nicht angefassten Angebot: ein geänderter Empfehlungspreis oben ändert es nicht – es behält seine
    for (const tr of $$('#sale-body tr[data-soid]')) {
      const oid = tr.dataset.soid, e0 = C.empfehlungFor({ sale: alt }, oid);
      if (oid === curOffer || empfModus(alt, oid) !== 'base' || tr.querySelector('[data-sm]').value !== 'base' || C.sameModel(e0, C.empfehlungFor(it, oid))) continue;
      it.sale.offers = { ...(it.sale.offers || {}), [oid]: !e0 ? { status: 'none' } : e0.preis == null ? { status: 'mark' } : { value: e0.preis } };
    }
    dlgSale.close();
    changed({ row: it.id });
    toast(`Empfehlung ${base ? fmtNum.format(base.value) + ' €/kg' : 'ohne Preisänderung'} für „${it.name}“ gesetzt – wirksam nach dem Veröffentlichen.`, 5000);
  });

  /* Liste: Artikel mit kurzem oder überschrittenem MHD (Farbskala der Bestandsliste), bezogen auf das gewählte Angebot */
  let mhdOpen = false;
  function mhdList() {
    if (!stock || !model) return [];
    const byCode = poolByCode();
    return stock.articles.filter((a) => mhdClass(a.mhd)).map((a) => ({ a, items: (byCode.get(S.normCode(a.code)) || []).filter((x) => inOffer(x, curOffer)), cls: mhdClass(a.mhd) }))
      .sort((x, y) => x.a.mhd.localeCompare(y.a.mhd) || x.a.code.localeCompare(y.a.code, 'de', { numeric: true }));
  }
  function renderMhd() {
    const host = $('#mhd-panel');
    if (!host) return;
    if (!stock || !model) { host.hidden = true; return; }
    const all = mhdList();
    const toks = SU.woerter(filterQ);
    const list = toks.length ? all.filter((x) => SU.passt(toks, SU.heu(x.a.code, x.a.name, x.items.map((i) => i.name)))) : all;
    const withSale = all.filter((x) => x.items.some((i) => C.empfehlungFor(i, curOffer))).length;
    host.hidden = false;
    const rows = list.map((x) => {
      const it = x.items[0];
      const cur = it ? effPrice(it, curOffer) : null, emp = it ? C.empfehlungFor(it, curOffer) : null, sp = emp ? emp.preis : null;
      return `<tr data-mcode="${esc(x.a.code)}"${it ? ` data-mid="${esc(it.id)}"` : ''}>
        <td class="np-code">${esc(x.a.code)}</td><td class="np-name">${esc(it ? it.name : x.a.name)}${!it ? ' <span class="muted">(nicht in diesem Angebot)</span>' : ''}</td>
        <td class="np-kg">${esc(kgText(x.a.kg))}</td><td class="np-mhd"><span class="${x.cls}">${esc(mhdShort(x.a.mhd))}</span></td>
        <td class="np-prev">${it ? (cur ? esc(priceShort(cur)) : '<span class="muted">ohne Preis</span>') : '—'}</td>
        <td class="np-prev">${sp != null ? `<strong class="sp-val">${esc(F.euroKg(sp))}</strong>` : emp ? '<span class="sp-val">ohne Preis</span>' : '—'}</td>
        <td class="np-act">${ro ? '' : it
          ? `<button type="button" class="btn sm${it.sale ? '' : ' primary'}" data-mp="sale">${icon('tag', 'sm')}${it.sale ? 'Empfehlung ändern' : 'Empfehlung'}</button>`
          : `<button type="button" class="btn sm" data-mp="add">${icon('plus', 'sm')}Ins Angebot</button>`}</td>
      </tr>`;
    }).join('');
    host.innerHTML = `<div class="np-card mhd-card${mhdOpen ? ' open' : ''}">
      <button type="button" class="np-head" data-mp="toggle" aria-expanded="${mhdOpen}">
        <span class="np-badge">${fmtInt.format(all.length)}</span>
        <span class="np-tt"><span class="np-title">Kurzes MHD – Sonderposten</span>
        <span class="np-sub">MHD überschritten oder in höchstens 14 Tagen · ${plural(withSale, 'Artikel', 'Artikel')} mit Empfehlung in „${esc(offerShort(curOffer))}“ · mit Preis ohne Bestand automatisch ausgeblendet</span></span>
        ${icon('chev', 'np-chev')}
      </button>
      ${mhdOpen ? (list.length ? `<div class="np-body"><table class="etab nptab"><thead><tr><th class="np-code">Art.-Nr.</th><th class="np-name">Bezeichnung</th><th class="np-kg">Verfügbar</th><th class="np-mhd">Kürz. MHD</th><th class="np-prev">Preis</th><th class="np-prev">Empfehlung</th><th class="np-act"><span class="sr-only">Aktion</span></th></tr></thead><tbody>${rows}</tbody></table></div>`
        : `<p class="np-empty">${all.length ? 'Kein Treffer zur Suche.' : 'Keine Artikel mit kurzem oder überschrittenem MHD im Bestand.'}</p>`) : ''}
    </div>`;
    for (const s of host.querySelectorAll('.np-sub')) s.title = s.textContent;   // eingeklappt gekürzt: voller Text im Tooltip
  }
  $('#mhd-panel').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mp]');
    if (!b) return;
    if (b.dataset.mp === 'toggle') { mhdOpen = !mhdOpen; renderMhd(); return; }
    const tr = b.closest('tr[data-mcode]');
    if (!tr || ro) return;
    if (b.dataset.mp === 'sale' && tr.dataset.mid) openSale(tr.dataset.mid);
    if (b.dataset.mp === 'add') openArtikelwahl({ code: tr.dataset.mcode });
  });

  /* ======================= Stammdaten (je Artikelnummer) ======================= */
  let master = null, masterLoading = null, masterQ = '', masterTimer = null, masterSaving = false, masterQueued = false, masterErr = null;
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
  function draftByCode(m = model) {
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
    const n = { ...(it.namen || {}) }, stamm = namenBekannt(e.namen) || {};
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
      autoAttr.delete(it.id);
      n++;
    }
    return n;
  }
  /* Stammdaten an die Regeln anpassen (einmalig je Änderung der Regeln, danach ohne Wirkung) */
  function migrateMaster() {
    if (roMaster || !master || !master.articles.length || !model) return 0;
    const by = draftByCode();
    const gb = new Map(model.groups.map((g) => [g.id, g]));
    let n = 0;
    for (const e of master.articles) {
      const list = by.get(mKey(e.code));
      const g = list && list.length === 1 ? gb.get(list[0].groupId) : null;
      if (C.normalizeItem(e, g)) n++;
    }
    if (n) { saveMaster(); if (currentView === 'master') renderMasterView(); }
    return n;
  }
  function addFromDraft() {
    const by = draftByCode();
    let n = 0;
    for (const [k, list] of by) {
      if (list.length !== 1 || masterOf(k)) continue;
      const it = list[0];
      const e = { code: it.code, name: it.name, category: it.category, origin: it.origin || null, condition: it.condition };
      const nm = namenBekannt(it.namen);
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
  function masterChanged() { clearTimeout(masterTimer); setMasterState('saving'); masterTimer = setTimeout(saveMaster, 700); }
  /* Rückgabe: true = gespeichert, false = Fehler (bei 409 ist danach der aktuelle Stand geladen), undefined = eingereiht */
  async function saveMaster() {
    clearTimeout(masterTimer);
    if (roMaster || !master) return false;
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
        try { await loadMaster(true); toast('Die Stammdaten wurden inzwischen an anderer Stelle geändert – der aktuelle Stand wurde geladen. Bitte die letzte Änderung prüfen.', 8000); if (currentView === 'master') renderMasterView(); } catch { /* bleibt beim Fehlerhinweis */ }
      }
      return false;
    }
    finally { masterSaving = false; if (masterQueued) { masterQueued = false; saveMaster(); } }
  }
  function offerStatus(e, by) {
    const list = by.get(mKey(e.code));
    if (!list) return '<span class="muted" title="Nicht im aktuellen Angebot">—</span>';
    if (list.length > 1) return `<span class="muted" title="Artikelnummer ${list.length}× im Angebot – wird nicht automatisch abgeglichen">${list.length}× im Angebot</span>`;
    if (differs(e, list[0])) return (ro || roMaster) ? '<span class="m-diff">abweichend</span>' : `<button type="button" class="m-diff" data-ma="apply1" title="Angebot: ${esc(list[0].name)} · ${esc(list[0].category)} · ${esc(list[0].origin || '—')} · ${esc(C.CONDITION_LABELS[list[0].condition])} – klicken, um die Stammdaten zu übernehmen">abweichend</button>`;
    return `<span class="m-ok" title="Angebot entspricht den Stammdaten">${icon('check', 'sm')}</span>`;
  }
  async function renderMasterView() {
    const host = $('#view-master');
    if (!master) host.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Stammdaten werden geladen …</div>';
    try { await loadMaster(); await Promise.all([loadStock().catch(() => {}), loadVkGruppen()]); } catch (e) { host.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    migrateMaster();
    if (!roMaster && !master.articles.length && model && model.items.length) {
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
        ${roMaster ? '' : `<span class="st-actions">
          <button type="button" class="btn" data-ma="import" title="Artikelstammdaten-Export der Warenwirtschaft (CSV) einlesen: neue Artikel, Originalbezeichnung, VK-Gruppe und GTIN">${icon('upload')}CSV importieren</button><input type="file" id="ms-file" accept=".csv,text/csv,text/plain" hidden>
          <button type="button" class="btn" data-ma="from-draft"${missing ? '' : ' disabled'} title="Artikelnummern aus dem Angebot, die noch keine Stammdaten haben">${icon('plus')}Aus Angebot ergänzen${missing ? ` (${missing})` : ''}</button>
          ${ro ? '' : `<button type="button" class="btn" data-ma="apply-all"${dev ? '' : ' disabled'} title="Abweichende Artikel im Entwurf an die Stammdaten anpassen">${icon('check')}Auf Angebot anwenden${dev ? ` (${dev})` : ''}</button>`}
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
    const st = stockOf(e.code), b = st ? st.nameImport || st.name : '';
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
      const o = masterOrig(e), nEig = Object.keys(namenBekannt(e.namen) || {}).length;
      const origHTML = o.text ? `${esc(o.text)}${o.quelle === 'bestand' ? ' <span class="m-quelle" title="Noch nicht aus dem Artikelstammdaten-Import – Name der Bestandsliste">Bestandsliste</span>' : ''}` : '<span class="muted">—</span>';
      return `<tr data-mcode="${esc(e.code)}" class="m-row">
        <td class="m-code">${esc(e.code)}</td>
        <td class="m-orig" title="${esc(o.text)}">${origHTML}</td>
        <td class="m-name"><span class="m-nm">${esc(e.name)}</span>${nEig ? `<span class="m-eigen" title="${esc(Object.entries(namenBekannt(e.namen)).map(([k, v]) => `${offerShort(k)}: ${v}`).join(' · '))}">${nEig === 1 ? 'eigene in 1 Angebot' : `eigene in ${nEig} Angeboten`}</span>` : ''}<div class="m-orig-sub">${o.text ? esc(o.text) : ''}</div></td>
        <td class="m-cat">${esc(e.category)}</td>
        <td class="m-origin">${e.origin ? esc(e.origin) : '<span class="muted">—</span>'}</td>
        <td class="m-cond">${esc(C.CONDITION_LABELS[e.condition] || e.condition)}</td>
        <td class="m-vk">${e.vkGruppe ? `${esc(e.vkGruppe)}<div class="m-vkname${vkName(e.vkGruppe) ? '' : ' st-warn'}" title="${esc(vkName(e.vkGruppe) || '')}">${esc(vkName(e.vkGruppe) || 'nicht in der Liste')}</div>` : '<span class="muted">—</span>'}</td>
        <td class="m-offer">${offerStatus(e, by)}</td>
        <td class="m-act"><button type="button" class="ibtn" data-ma="open" aria-label="Artikel ${esc(e.code)} ${roMaster ? 'ansehen' : 'bearbeiten'}" title="${roMaster ? 'Ansehen' : 'Bearbeiten'}">${icon('dots')}</button></td>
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
    if (roMaster) return;
    if (a === 'retry') { saveMaster(); return; }
    if (a === 'import') { $('#ms-file').click(); return; }
    if (a === 'from-draft') { const n = addFromDraft(); saveMaster(); toast(`${plural(n, 'Artikel', 'Artikel')} aus dem Angebot ergänzt.`); renderMasterView(); return; }
    if ((a === 'apply-all' || a === 'apply1') && ro) return;   // Entwurf darf nicht bearbeitet werden
    if (a === 'apply-all' || a === 'apply1') {
      const preview = clone(model);
      const n = applyMasterTo(preview, a === 'apply1' ? code : null);
      if (!n) return;
      if (a === 'apply-all' && !(await confirmBox('Stammdaten auf das Angebot anwenden?', `${plural(n, 'Artikel', 'Artikel')} im Entwurf ${n === 1 ? 'wird' : 'werden'} an die Stammdaten angepasst (Bezeichnung, auch je Angebot, Fleischart, Herkunft, Zustand). Mit „Rückgängig“ wiederherstellbar.`, 'Anwenden'))) return;
      pushUndo();
      applyMasterTo(model, a === 'apply1' ? code : null);
      saveNote = { type: 'master' };
      changed({ render: true });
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
    const imAngebot = (oid) => !!(it && inOffer(it, oid));
    // Abgleich mit dem Artikel im Angebotsentwurf (alle Angebote teilen ihn)
    const status = !l.length ? 'Steht in keinem Angebot.' : l.length > 1 ? `Steht ${l.length}× in den Angeboten – wird nicht automatisch abgeglichen.` : differs(e, l[0]) ? 'In den Angeboten abweichend – „Speichern“ übernimmt die geänderten Felder dorthin.' : 'In den Angeboten gleich wie hier.';
    $('#master-art-body').innerHTML = `
      <div class="dlg-head"><div><h2 id="ma-title"><span class="ma-nr">${esc(e.code)}</span> ${esc(o.text || e.name)}</h2><p>${roMaster ? 'Nur Ansicht – Ihre Rolle erlaubt keine Änderungen.' : 'Stammdaten gelten für alle künftigen Wochen und für neu aufgenommene Artikel.'}</p></div>
        <button class="btn icon ghost" type="button" data-close aria-label="Schließen">${icon('x')}</button></div>
      <div class="dlg-body form-grid two">
        <div class="fld span2"><span>Bezeichnung (Warenwirtschaft)</span><div class="ma-orig" id="ma-orig">${o.text ? esc(o.text) : '<span class="muted">—</span>'}</div><p class="hint">Original ${esc(quelle)}. Steht so in der MHD-Liste.</p></div>
        <label class="fld span2"><span>Angebotsbezeichnung (Basiswert)</span><input name="name" value="${esc(e.name)}" maxlength="200" required autocomplete="off"><small class="hint">Gilt im Wochenangebot und in jedem Angebot ohne eigene Bezeichnung.</small></label>
        ${offers.length ? `<div class="fld span2 ma-namen"><span>Bezeichnung je Angebot</span>
          ${offers.filter((x) => (x.art !== 'sonder' || eigenName(e, x.id)) && waehlbar(x.id)).map((x) => `<label class="ma-nrow"><span class="ma-on">${esc(offerShort(x.id))}${it ? `<small class="${imAngebot(x.id) ? 'ma-drin' : 'muted'}">${imAngebot(x.id) ? 'im Angebot' : 'nicht im Angebot'}</small>` : ''}</span><input name="oname" data-on="${esc(x.id)}" value="${esc(eigenName(e, x.id))}" placeholder="${esc(e.name)}" maxlength="200" autocomplete="off" aria-label="Bezeichnung in ${esc(offerShort(x.id))}"></label>`).join('')}
          <p class="hint">Leer = Basiswert. Jedes Angebot steht für sich; ändern lässt sich die Bezeichnung auch direkt im Angebot.</p>
        </div>` : ''}
        <label class="fld"><span>Fleischart</span><select name="category">${CAT_OPTS(e.category)}</select></label>
        <label class="fld"><span>Zustand</span><select name="condition">${COND_OPTS(e.condition)}</select></label>
        <label class="fld"><span>Herkunft</span><input name="origin" value="${esc(e.origin || '')}" list="dl-origins" placeholder="nicht angegeben" maxlength="60"></label>
        <label class="fld"><span>VK-Gruppe</span><input name="vkGruppe" value="${esc(e.vkGruppe || '')}" list="dl-vkgruppen" placeholder="–" maxlength="10" autocomplete="off"><small class="hint" id="ma-vkname">${e.vkGruppe ? esc(vkName(e.vkGruppe) || 'nicht in der Liste') : ''}</small></label>
        ${e.gtin ? `<div class="fld"><span>GTIN</span><div class="ma-orig ma-gtin">${esc(e.gtin)}</div></div>` : ''}
        <p class="hint span2 ma-status">${icon('info', 'sm')}<span>${esc(status)}</span></p>
        <p class="form-err span2" id="ma-err" role="alert"></p>
      </div>
      <div class="dlg-foot">
        ${roMaster ? '<span class="spacer"></span><button type="button" class="btn" data-close>Schließen</button>' : `<span class="left"><button type="button" class="btn sm ghost" data-ma-del style="color:var(--accent)">${icon('trash', 'sm')}Löschen</button></span>
        <button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('check')}Speichern</button>`}
      </div>`;
    if (roMaster) lockInputs($('#master-art-body'));
    if (!dlgMA.open) dlgMA.showModal();
  }
  $('#master-art-body').addEventListener('input', (ev) => {
    const f = ev.currentTarget.elements;
    if (ev.target.name === 'name') for (const x of ev.currentTarget.querySelectorAll('[name="oname"]')) x.placeholder = C.clean(f.name.value) || '';
    if (ev.target.name === 'vkGruppe') { const nr = ev.target.value.trim(); $('#ma-vkname').textContent = nr ? vkName(nr) || 'nicht in der Liste' : ''; }
  });
  $('#master-art-body').addEventListener('click', async (ev) => {
    if (ev.target.closest('[data-close]')) { dlgMA.close(); return; }
    if (!ev.target.closest('[data-ma-del]') || roMaster) return;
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
    if (roMaster) return;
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
    for (const x of form.querySelectorAll('[name="oname"]')) setzeName(neu, x.dataset.on, x.value);
    const felder = [...M_FIELDS, 'vkGruppe'].filter((k) => (e[k] || '') !== (neu[k] || ''));
    const namenNeu = namenSig(e.namen) !== namenSig(neu.namen);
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
    const it = ro ? null : maDraftItem(e.code);
    if (it) {
      const z = felder.filter((k) => M_FIELDS.includes(k) && (it[k] || '') !== (e[k] || ''));
      const ausdruecklich = namenNeu ? [...new Set([...Object.keys(vorher.namen || {}), ...Object.keys(e.namen || {})])].filter((o) => ((vorher.namen || {})[o] || '') !== ((e.namen || {})[o] || '') && offerDef(o)) : [];
      const namen = namenNachStamm(it, e, z.includes('name') ? e.name ?? null : it.name, ausdruecklich);
      if (z.length || !C.sameModel(namen, it.namen || {})) {
        pushUndo();
        for (const k of z) it[k] = e[k] ?? null;
        namenSetzen(it, namen);
        if (z.includes('name')) delete it.nameRaw;
        autoAttr.delete(it.id);
        saveNote = { type: 'master' };
        changed({ render: true });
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
    const rows = window.WA.csvZeilen(window.WA.csvText(buf));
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
      clearTimeout(masterTimer);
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
        <label class="fld"><span>Zustand</span><select name="condition">${COND_OPTS('frisch')}</select></label>
        <label class="fld span2"><span>Bezeichnung</span><input name="name" maxlength="200" required></label>
        <label class="fld"><span>Fleischart</span><select name="category">${CAT_OPTS('Rind')}</select></label>
        <label class="fld"><span>Herkunft</span><input name="origin" list="dl-origins" placeholder="nicht angegeben" maxlength="60"></label>
        <p class="form-err span2" id="mn-err" role="alert"></p>
      </div>
      <div class="dlg-foot"><button type="button" class="btn" data-close>Abbrechen</button><button type="submit" class="btn primary">${icon('plus')}Anlegen</button></div>`;
    dlgMN.showModal();
    $('#master-new-body [name="code"]').focus();
  }
  $('#master-new-body').addEventListener('change', (e) => {
    if (e.target.name !== 'code') return;
    const f = e.currentTarget.elements, st = stockOf(e.target.value.trim());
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
    if (roMaster || !it.code) return;
    try { await loadMaster(); } catch (e) { toast(e.message); return; }
    await masterRuhe();
    const ent = masterOf(it.code);
    const rec = { code: ent ? ent.code : it.code, name: it.name, category: it.category, origin: it.origin || null, condition: it.condition };
    const nm = namenBekannt(it.namen);   // Bezeichnungen je Angebot gehören dazu
    if (nm) rec.namen = nm; else if (ent) delete ent.namen;
    if (ent) Object.assign(ent, rec); else { master.articles.push(rec); master.articles.sort((x, y) => x.code.localeCompare(y.code, 'de', { numeric: true })); }
    const ok = await saveMaster();
    toast(ok === false ? `Nicht gespeichert: ${masterErr || 'die Stammdaten wurden inzwischen an anderer Stelle geändert – bitte erneut speichern.'}` : `Stammdaten für ${it.code} ${ent ? 'aktualisiert' : 'angelegt'}.`);
  }

  /* ======================= Schnittstelle für admin-verwaltung.js ======================= */
  /* Leser für die Importzentrale (admin-import.js): die Dateien liest weiter der Leser des Daten-Eigentümers, der hier
     schon für den Import an Ort und Stelle läuft. lesen(dateien) → { daten (an den Server), zeilen, fehler, hinweise,
     optionen }; nachher() leert zwischengespeicherte Stände nach der Übernahme. Vertrag: docs/plattform/schnittstellen/import.md */
  const IMPORT_LESER = {
    stammdaten: {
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
    },
    bestand: {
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
      async nachher() { try { await loadStock(true); stockIdxFor = null; refreshAux(); } catch { /* wird beim nächsten Öffnen geladen */ } },
    },
    preisverlauf: {
      async lesen(files) {
        const wochen = [], fehler = [];
        for (const f of files) {
          try { const w = await histAusDatei(f); wochen.push({ datei: f.name, week: w.week ?? null, year: w.year ?? null, items: w.items }); }
          catch (ex) { fehler.push({ datei: f.name, text: ex.message }); }
        }
        if (!wochen.length) throw new Error(fehler.length === 1 ? `${fehler[0].datei}: ${fehler[0].text}` : 'Keine der Dateien ließ sich als Angebotsliste lesen.');
        return { daten: { wochen }, zeilen: wochen.length, fehler, hinweise: [] };
      },
      nachher() { hist = null; prevKey = ''; },   // Preisverlauf und Vorwochenpreise beim nächsten Öffnen neu laden
    },
    angebot_preise: {
      async lesen([file]) {
        const r = preiseAusCsv(await file.arrayBuffer());
        const hinweise = r.leer ? [{ stufe: 'info', text: `${plural(r.leer, 'Zeile', 'Zeilen')} ohne Preis übersprungen.` }] : [];
        return { daten: { preise: r.preise }, zeilen: r.preise.length + r.fehler.length + r.leer, fehler: r.fehler, hinweise };
      },
      // Entwurf und Angebote neu holen, falls der Angebotseditor in dieser Seite geladen ist (sonst beim nächsten Öffnen)
      async nachher() { if (model) { try { await loadOffers(); await pullRemote(); } catch { /* der Hintergrundabgleich holt es nach */ } } },
    },
  };

  window.WA = {
    importLeser: IMPORT_LESER,
    $, $$, api, esc, icon, toast, confirmBox, gesperrt, dateTime, timeOnly, plural, fold, SU, fmtNum, fmtInt, csvCell, ROLE_LABEL, offerName, offerShort, ausschreiben, glatt,
    loadOffers, pendingCount, setView, renderWartungBanner, wartungBis, OSTD, may,
    // offers: Kundenangebote (Freischaltung beim Kunden, Verwaltung) – Sonderangebote gelten nur über Kundengruppen (sonderangebote)
    get me() { return me; }, get offers() { return kundenAngebote(); }, get stdPublic() { return stdPublic; },
    get sonderangebote() { return offers.filter((o) => o.art === 'sonder'); },
    get wartungSt() { return wartungSt; }, set wartungSt(v) { wartungSt = v; },
    get wartungEingabe() { return wartungEingabe; }, set wartungEingabe(v) { wartungEingabe = v; },
    views: {},
    // Angebotskategorien (app/module/verwaltung/angebotskategorien.js): Vorschlag aus dem Angebot; nach dem Speichern neu ordnen
    angebot: { kategorienVorschlag, kategorienGeaendert: () => kategorienLaden({ still: true }),
      // Aufbau des Angebots (app/module/angebot/aufbau.js): Daten fürs Fenster, Übernehmen über den Entwurf
      aufbau: { daten: () => (model ? aufbauDaten() : null), uebernehmen: aufbauUebernehmen },
      // Design des Angebots (app/module/angebot/design.js setzt „oeffnen“): gewähltes Angebot, Namen seiner Bereiche und Gruppen
      design: { oeffnen: null, angebot: () => (model ? { angebot: curOffer, name: offerName(curOffer) } : null),
        namen: () => { const gs = model ? sichtbareGruppen() : []; return { bereiche: [...new Set(gs.map((g) => g.section).filter(Boolean))], gruppen: gs.map((g) => ({ name: g.name, bereich: g.section || '' })) }; },
        adresse: (oid) => pvUrl(oid || OSTD) },
      // Kundenangebot kopieren (app/module/angebot/kopieren.js setzt „oeffnen“): Daten fürs Fenster, Kopieren über den Server
      kopie: { oeffnen: null, daten: kopieDaten, ausfuehren: kopieAusfuehren },
      // Drucken (app/module/angebot/druck.js): Adresse der Vorschau des gewählten Angebots; vorher den Entwurf speichern.
      // adresseFuer(Angebot, Entwurf?): Adresse der Angebotsseite für ein beliebiges Angebot – Entwurf (Vorschau) oder veröffentlichter Stand
      // Sonderangebote (app/module/angebot/sonderangebote.js): Liste vom Server übernehmen, im Editor öffnen, Artikelzahl im Entwurf;
      // bearbeiten() trägt sonderangebote.js ein (Knopf „Gültigkeit und Gruppen“ im Kopf des Angebots)
      sonder: { uebernehmen: (r) => { if (angeboteUebernehmen(r)) changed({ render: true }); }, artikel: (id) => memberCount(id),
        oeffnen(id) { if (!knownOffer(id)) return false; setView('edit'); setOffer(id); return true; }, bearbeiten: null,
        stand: sonderStand, text: sonderText },
      druck: { adresse: () => (model ? pvUrl(curOffer) : ''), name: () => offerName(curOffer),
        adresseFuer: (oid, entwurf) => (entwurf ? pvUrl(oid || OSTD) : angebotsseite('?' + (oid && oid !== OSTD ? 'angebot=' + encodeURIComponent(oid) + '&' : '') + 't=' + Date.now())),
        async bereit() { const a = document.activeElement; if (a && a.matches && a.matches('.in')) a.dispatchEvent(new Event('change', { bubbles: true })); if (unsaved()) await saveNow(); } },
      // Export für WinAB (app/module/angebot/winab-export.js): Woche des Entwurfs und des veröffentlichten Stands („KW n/JJJJ“ oder
      // leer), Zahl offener Änderungen; gespeichert() speichert sicher und liefert die Revision des Entwurfs (sonst Fehler)
      winab: { gespeichert: entwurfGespeichert,
        wochen: () => ({ entwurf: model && model.meta.week && model.meta.year ? wkLong(model.meta) : '',
          veroeffentlicht: published && published.meta.week && published.meta.year ? wkLong(published.meta) : '' }) } },
  };

  /* Höhe der Kopfleiste für die links angeheftete Navigation */
  try {
    const tb = $('#topbar');
    const setH = () => document.documentElement.style.setProperty('--topbar-h', tb.offsetHeight + 'px');
    new ResizeObserver(setH).observe(tb); setH();
  } catch { /* ältere Browser: fester Wert aus CSS */ }

  /* Alter Eingabebereich stillgelegt: nur ein Hinweis mit Verweis, danach Weiterleitung (Adresse vom Server, nur https) */
  function zeigeUmgezogen(ziel) {
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', () => zeigeUmgezogen(ziel), { once: true }); return; }   // erst nach allen Skripten (siehe seiteGeladen)
    const url = /^https:\/\/[^/\s"'<>]+\/[^\s"'<>]*$/.test(ziel || '') ? ziel : 'https://angebot.dashboard-stafl.de/admin/';
    document.title = 'Eingabebereich umgezogen';
    document.body.className = 'adm umgezogen';
    document.body.innerHTML = `<main class="auth"><div class="auth-card"><img src="../assets/logo-standard-fleisch-kopf.png" width="428" height="96" alt="Standard-Fleisch" style="display:block;height:30px;width:134px;max-width:none;object-fit:contain">
      <h1 style="margin:14px 0 6px;font-size:20px">Der Eingabebereich ist umgezogen</h1>
      <p class="auth-intro">Mitarbeiter melden sich jetzt zentral über das Mitarbeiter-Dashboard an. Sie werden gleich weitergeleitet.</p>
      <p><a class="btn primary" id="umgezogen-weiter" href="${esc(url)}" style="text-decoration:none">Zum neuen Eingabebereich</a></p></div></main>`;
    setTimeout(() => location.replace(url), 1500);
  }

  /* Kein Modulzugang (Rolle ohne „<modul>.zugang“): der Server sperrt alle Aktionen dieses Bereichs; hier nur der Hinweis */
  function zeigeKeinZugang(name) {
    const dash = me && /^https:\/\/[^/\s"'<>]+\/[^\s"'<>]*$/.test(me.dashboard || '') ? me.dashboard : '';
    if ($('#kein-zugang')) return;
    document.title = 'Kein Zugang · STAFL';
    document.body.classList.add('kein-zugang');
    // Seite nur verdecken, nicht ersetzen: laufende Abläufe (Anmeldeformular, Hintergrundabgleich) greifen weiter auf ihre Elemente zu
    for (const el of document.body.children) el.hidden = true;
    document.body.insertAdjacentHTML('beforeend', `<main class="auth"><div class="auth-card" id="kein-zugang"><img src="../assets/logo-standard-fleisch-kopf.png" width="428" height="96" alt="Standard-Fleisch" style="display:block;height:30px;width:134px;max-width:none;object-fit:contain">
      <h1 style="margin:14px 0 6px;font-size:20px">Kein Zugang${name ? ' zu „' + esc(name) + '“' : ''}</h1>
      <p class="auth-intro">Ihre Rolle hat für diesen Bereich keinen Zugang. Wenn Sie ihn brauchen, wenden Sie sich bitte an einen Administrator.</p>
      ${dash ? `<p><a class="btn primary" href="${esc(dash)}" style="text-decoration:none">Zum Dashboard</a></p>` : ''}</div></main>`);
  }

  /* ======================= Start ======================= */
  /* Die Seite erst ersetzen, wenn alle Skripte geladen sind: die übrigen Skripte (admin-verwaltung.js, admin-artikelwahl.js …)
     binden sich beim Laden an Elemente des Eingabebereichs – kam die Antwort des Servers schneller, fehlten diese Elemente
     und es gab JavaScript-Fehler (Befund 03.11.2026, Gruppe stilllegung unter Last). */
  const seiteGeladen = () => (document.readyState === 'loading' ? new Promise((r) => document.addEventListener('DOMContentLoaded', r, { once: true })) : Promise.resolve());
  (async function boot() {
    try {
      const s = await api('status');
      if (s.umgezogen) { await seiteGeladen(); zeigeUmgezogen(s.umgezogen); return; }
      company = s.company || '';
      document.body.classList.toggle('is-test', !!s.testumgebung);   // Kennzeichen „Testumgebung“
      $$('[data-company]').forEach((el) => { el.textContent = company; el.hidden = !company; });
      if (s.setupRequired) { showAuth('setup'); return; }
      if (s.setupLocked) throw Object.assign(new Error('Es ist kein Zugang vorhanden oder die Nutzerdaten sind nicht lesbar. Eine Ersteinrichtung im Browser ist aus Sicherheitsgründen gesperrt – bitte den Zugang auf dem Server wiederherstellen (deploy/passwort-zuruecksetzen.sh).'), { status: 403 });
      if (!s.loggedIn) { showAuth('login'); return; }
      csrf = s.csrf;
      me = s.user;
      if (me.mustChange) { try { await api('logout', { body: {} }); } catch { /* ignore */ } me = null; showAuth('login'); return; }
      if (me.needTwofa) { showAuth('twofa'); return; }
      await openEditor();
    } catch (e) {
      await seiteGeladen();
      document.body.innerHTML = `<main class="auth"><div class="auth-card"><h1 style="margin:0;font-size:18px">Eingabebereich nicht erreichbar</h1><p class="auth-intro">${esc(e.message)}</p>${e.status === 403 ? '' : '<p class="auth-intro">Die Seite muss über den Webserver aufgerufen werden, PHP muss aktiv sein.</p>'}</div></main>`;
    }
  })();
})();
