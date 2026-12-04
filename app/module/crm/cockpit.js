/* STAFL-Plattform · CRM · Cockpit (Auftrag des Inhabers 01.11.2026): „Mein Cockpit“ je Verkäufer, Master-Cockpit mit Umschalter
   und Vertreter-Auswahl (Recht crm.master), im Kunden-Pop-up der Reiter „Kennzahlen“ (Signale, Umsatz und Menge mit Vorjahr,
   Monatsbalken, Top-Artikel, „Auffällig bei Artikeln“) und die Karte „Zuletzt gekauft“ der Übersicht (letzte Liefertage mit
   Artikeln, Inhaber 02.12.2026).
   Zahlen kommen nur über die Aktionen crm_cockpit und crm_kunde_umsatz; was der Mitarbeiter nicht sehen darf (Umsätze in €,
   Mengen in kg), liefert der Server gar nicht erst aus – fehlende Werte blendet die Seite aus. Wiedervorlagen, Anrufe
   und Aktivitäten stammen aus den Daten von crm_start (die Kachel „Verkaufschancen“ nach Phase entfällt, Inhaber 01.12.2026).
   Zwei unabhängige Spalten (Inhaber 01.12.2026) – keine Lücke unter einer kurzen Kachel. Verkäufer-Ansicht (Inhaber 04.12.2026):
   links Heute dran und Top-Kunden (immer zugeklappt), rechts MHD-Ware und Aktivitäten; die Kachel „Signale“ entfällt (Signale
   bleiben in der Kundenliste und im Kunden-Pop-up). Master: links Heute dran, MHD-Ware, Aktivitäten; rechts auffällige Kunden.
   „Heute dran“ (Inhaber 04.12.2026): oben, wer noch offen ist; unten „Heute schon Kontakt“ – Kunden der Ansicht mit einem
   Kontakt von heute (Telefonat, Besuch, E-Mail, Muster, Angebot, Bestellung; reine Notizen zählen nicht), der jüngste zuerst.
   Akquise und Bestellpausen (Inhaber 04.12.2026): Interessenten, die die Geschäftsführung aus der Akquise zugewiesen hat
   (crm_akquise_zuweisen), stehen mit „Akquise“ unter „Heute dran“, solange sie Interessent sind und ihre Wiedervorlage fällig
   ist (oder sie keine haben und noch nie angesprochen wurden); Bestellpausen stehen in einer eigenen, zugeklappten Gruppe darunter.
   Kachel „MHD-Ware“ (statt des eigenen Reiters, Recht crm.mhd_ware – ohne das Recht liefert
   der Server keine Daten): je Kunde die Artikel kurz vor Ablauf, die er in 3 Monaten gekauft hat, in den Farben der MHD-Liste;
   „Wiedervorlage“ legt für heute je Artikel „MHD-Ware anbieten: …“ an (crm_mhd_wiedervorlage, zusätzlich CRM bearbeiten).
   Erste Ansicht immer eine Verkäufer-Ansicht (Inhaber 02.12.2026): der eigene Vertreter, mit Master-Recht ohne eigenen Vertreter
   der zuletzt gewählte (in diesem Browser gemerkt), sonst der erste – das Master-Cockpit nur auf Klick. Kennzahlen-Leiste und
   Top-Kunden sind beim Öffnen der Seite zugeklappt und klappen per Klick auf (bleibt beim Neuzeichnen so).
   Wird von crm.js aufgerufen (window.STAFL_CRM_COCKPIT). */
'use strict';
(() => {
  const NF0 = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 0 });
  const MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];
  const MON_KURZ = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'];
  const WOCHENTAGE = ['', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'];

  /* ---------- Zahlen (Umsatz in Cent, Menge in Tausendstel kg) ---------- */
  const da = (v) => v !== undefined && v !== null;
  const F = window.STAFL_FORMAT;   // Zahlen und Einheiten wie auf allen Seiten (app/assets/format.js)
  const euro = (c) => (!da(c) ? '—' : F.euroKachel(c / 100));            // Cent → 1.234,50 € (ab 100 Mio. kurz)
  const kg = (m) => (!da(m) ? '—' : F.kgSumme(m / 1000));                   // Tausendstel kg → 1.235 kg (immer kg, nie t)
  const preis = (c, m) => (!da(c) || !m ? '—' : F.euroKg(Math.round(c * 1000 / m) / 100));
  const prozent = (x) => (!da(x) ? '' : F.veraenderung(x));
  const veraend = (j, v) => (!da(j) || !da(v) || v <= 0 ? null : (j - v) / v);
  const richtung = (x) => (!da(x) ? '' : x > 0.0005 ? 'plus' : x < -0.0005 ? 'minus' : '');
  const plural = (n, eins, viele) => `${NF0.format(n)} ${n === 1 ? eins : viele}`;
  const monatName = (m) => (m ? MONATE[+m.slice(5, 7) - 1] : '');
  const tagMonat = (d) => (d ? `${d.slice(8, 10)}.${d.slice(5, 7)}.` : '');

  const K = { d: null, wahl: null, kpis: false, top: false, pausen: false, laedt: 0, laeuft: false, fehler: '', host: null, c: null, ku: new Map(), mhdAlle: false, mhdWv: new Set(),
    alle: new Set() };   // alle: Listen von „Heute dran“, die ganz aufgeklappt sind ('offen', 'kontakt')
  const MERK_VT = 'crm.cockpit.vertreter';   // localStorage: nur Bequemlichkeit, fehlt er, gilt der Standard des Servers
  const gemerkt = () => { try { return localStorage.getItem(MERK_VT); } catch { return null; } };
  const merken = (v) => { try { localStorage.setItem(MERK_VT, v); } catch { /* ohne Speicher */ } };
  const MHD_ANFANG = 8;   // so viele Kunden zeigt die Kachel „MHD-Ware“, der Rest auf Klick
  const HEUTE_ANFANG = { offen: 10, pause: 10, kontakt: 5 };   // so viele Zeilen zeigt „Heute dran“ je Liste, der Rest auf Klick
  const MHD_FARBE = { abgelaufen: 'vorbei', '0-4': 'rot', '5-7': 'orange', '8-14': 'gelb' };   // wie die MHD-Liste des Bestands

  /* ---------- Bereich der Ansicht (für Wiedervorlagen und Aktivitäten aus crm_start) ---------- */
  function imBereich(k, d) {
    if (!d || d.ansicht === 'master' || d.ansicht === 'ohne') return true;
    if (d.ansicht === 'ohne_vertreter') return !k.vertreter && !k.vertreter2;
    return k.vertreter === d.vertreter || k.vertreter2 === d.vertreter;
  }
  /* von der Geschäftsführung aus der Akquise zugewiesen (Herkunft mit „zugewiesen“), solange noch Interessent – im Cockpit „Akquise“ */
  const ausAkquise = (k) => k.art === 'interessent' && !!(k.herkunft && k.herkunft.zugewiesen) && k.crm.status === 'Interessent';
  /* Heute dran: fällige Wiedervorlagen (überfällige zuerst), Interessenten aus der Akquise, Anrufe laut Rhythmus, Bestellpausen
     (Signal des Servers; die Kachel zeigt sie in einer eigenen Gruppe) */
  function heuteDran(liste, d) {
    const c = K.c, l = [];
    for (const k of liste) {
      const akq = ausAkquise(k), t = k.crm.wiedervorlage ? c.tageBis(k.crm.wiedervorlage) : null;
      if (t !== null && t <= 0 && (k.crm.naechsterSchritt || akq)) l.push({ art: akq ? 'akq' : 'wv', k, t });
      else if (akq && !k.crm.wiedervorlage && !k.crm.letzterKontakt && !k.aktivitaeten) l.push({ art: 'akq', k, t: 0 });   // noch nie angesprochen
      else if (c.heuteAnrufen(k) && k.crm.anrufStatus !== 'Erledigt') l.push({ art: 'anruf', k });
    }
    for (const s of (d ? d.signale : [])) if (s.art === 'pause' && c.kunde(s.key)) l.push({ art: 'pause', k: c.kunde(s.key), s });
    const rang = { wv: 0, akq: 1, anruf: 2, pause: 3 };
    return l.sort((a, b) => rang[a.art] - rang[b.art] || (a.t ?? 0) - (b.t ?? 0) || a.k.firma.localeCompare(b.k.firma, 'de'));
  }
  /* Kontakt von heute: {art, at, von} aus crm_start (heuteKontakt), nach dem Speichern einer Aktivität von crm.js ergänzt */
  const kontaktHeute = (k) => (K.c.daten().heuteKontakt || {})[k.key] || null;
  /* „Heute schon Kontakt“: alle Kunden der Ansicht mit Kontakt von heute, der jüngste zuerst – dazu der wichtigste Grund, aus dem
     sie heute noch dran sind (dran ist danach sortiert); wer nicht mehr dran ist (z. B. Wiedervorlage verschoben), steht ohne Grund da */
  function schonKontakt(bereich, dran) {
    const grund = new Map();
    for (const h of dran) if (!grund.has(h.k.key)) grund.set(h.k.key, h);
    return bereich.map((k) => ({ k, a: kontaktHeute(k), h: grund.get(k.key) || null })).filter((x) => x.a)
      .sort((x, y) => y.a.at.localeCompare(x.a.at) || x.k.firma.localeCompare(y.k.firma, 'de'));
  }

  /* ---------- Laden ---------- */
  /* Erste Ansicht: null = Standard des Servers (eigener Vertreter, sonst der erste); der gemerkte nur mit Master-Recht ohne
     eigenen Vertreter und nur, solange es ihn noch gibt */
  function startWahl() {
    const D = K.c.daten(), v = gemerkt();
    if (!v || D.ich || !D.rechte.master) return null;
    return v === '_' || D.vertreter.some((x) => x.nr === v) ? v : null;
  }
  async function laden(wahl) {
    const nr = ++K.laedt;
    K.laeuft = true;
    const r = await K.c.api('crm_cockpit', null, wahl ? '&vertreter=' + encodeURIComponent(wahl) : '');
    if (nr !== K.laedt) return;
    K.laeuft = false;
    if (r.status !== 200 || !r.data.ok) K.fehler = K.c.fehlerText(r, 'Das Cockpit konnte nicht geladen werden');
    else {
      K.fehler = ''; K.d = r.data; K.wahl = wahl;
      if (r.data.rechte.master && !r.data.ich && r.data.ansicht !== 'master') merken(r.data.vertreter);   // nur dort zählt die Wahl (startWahl)
    }
    if (K.host && !K.host.hidden) rendern();
  }
  function zeichne(host, c) {
    K.host = host; K.c = c;
    if (!K.d && !K.fehler) {
      if (!K.laeuft) laden(K.wahl ?? startWahl());
      host.innerHTML = '<div class="crm-titel"><h1>Cockpit</h1><p>Wird geladen …</p></div>';
      return;
    }
    rendern();
  }

  /* ---------- Bausteine ---------- */
  function kachel(titel, wert, sub = '', x = null, cls = '') {
    const c = K.c;
    return `<div class="crm-wert crm-glas ${cls}"><span>${c.esc(titel)}</span><b title="${c.esc(wert)}">${c.esc(wert)}</b>${da(x) || sub
      ? `<small>${da(x) ? `<em class="crm-ck-d ${richtung(x)}">${c.esc(prozent(x))}</em> ` : ''}${c.esc(sub)}</small>` : ''}</div>`;
  }
  const pille = (art) => ({ wv: '<span class="crm-ck-art wv">Wiedervorlage</span>', akq: '<span class="crm-ck-art akq">Akquise</span>', anruf: '<span class="crm-ck-art anruf">Anruf</span>',
    pause: '<span class="crm-ck-art pause">Bestellpause</span>', weniger: '<span class="crm-ck-art weniger">Kauft weniger</span>',
    weg: '<span class="crm-ck-art weg">Artikel weg</span>', neu: '<span class="crm-ck-art neu">Neu</span>' })[art] || '';
  function pauseText(s) {
    return `seit ${plural(s.pause, 'Tag', 'Tagen')} nichts · sonst alle ${NF0.format(Math.round(s.abstand))} Tage${da(s.umsatzMonat) ? ` · üblich ${euro(s.umsatzMonat)} je Monat`
      : da(s.mengeMonat) ? ` · üblich ${kg(s.mengeMonat)} je Monat` : ''}`;
  }
  function wenigerText(s) {
    return `letzte 3 Monate ${prozent(s.anteil)} Menge ${s.basis === 'vorjahr' ? 'zum Vorjahr' : 'zu den 3 Monaten davor'}${s.vorAllem ? ` · vor allem ${s.vorAllem.name}` : ''}`;
  }
  function wegText(s) {
    const a = s.artikel[0];
    return `${a.name} seit ${plural(Math.round(a.pause / 7), 'Woche', 'Wochen')} nicht mehr${s.anzahl > 1 ? ` (+${s.anzahl - 1} weitere)` : ''}`;
  }
  function heuteZeile(h) {
    const c = K.c, k = h.k;
    let text = '', wann = '', cls = '';
    if (h.art === 'wv') { text = k.crm.naechsterSchritt; wann = h.t < 0 ? `überfällig ${plural(-h.t, 'Tag', 'Tage')}` : 'heute'; cls = h.t < 0 ? 'ueber' : ''; }
    if (h.art === 'akq') {   // Interessent aus der Akquise: nächster Schritt, sonst „noch nicht angesprochen“; dazu, wer ihn zugewiesen hat
      const zu = k.herkunft.zugewiesen;
      text = [k.crm.naechsterSchritt || 'noch nicht angesprochen', zu && zu.von ? `zugewiesen von ${zu.von}` : ''].filter(Boolean).join(' · ');
      wann = h.t < 0 ? `überfällig ${plural(-h.t, 'Tag', 'Tage')}` : 'heute'; cls = h.t < 0 ? 'ueber' : '';
    }
    if (h.art === 'anruf') { text = `Rhythmus: ${[k.crm.rhythmus1, k.crm.rhythmus2].filter(Boolean).join(' und ')}${k.crm.letzterKontakt ? ` · letzter Kontakt ${c.de(k.crm.letzterKontakt)}` : ''}`; wann = 'heute'; }
    if (h.art === 'pause') { text = pauseText(h.s); wann = `seit ${tagMonat(h.s.letzter)}`; cls = 'warn'; }
    return `<li class="h">${pille(h.art)}<div class="was">${c.firmaKnopf(k)}<small>${c.esc(text)}</small></div><span class="wann ${cls}">${c.esc(wann)}</span></li>`;
  }
  /* Zeile unter „Heute schon Kontakt“: Grund (sonst „Kontakt“), Kunde, was heute war und von wem, rechts Haken mit Uhrzeit */
  function kontaktZeile(x) {
    const c = K.c, k = x.k, a = x.a;
    const zeit = new Date(a.at).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
    const text = [`${a.art} um ${zeit} Uhr`, a.von ? `von ${a.von}` : '', x.h && (x.h.art === 'wv' || x.h.art === 'akq') ? k.crm.naechsterSchritt : ''].filter(Boolean).join(' · ');
    return `<li class="h kontakt">${x.h ? pille(x.h.art) : '<span class="crm-ck-art kontakt">Kontakt</span>'}<div class="was">${c.firmaKnopf(k)}<small title="${c.esc(text)}">${c.esc(text)}</small></div>`
      + `<span class="wann ok" title="heute Kontakt">${c.icon('haken')}${c.esc(zeit)}</span></li>`;
  }
  function signalZeile(s) {
    const c = K.c, k = c.kunde(s.key);
    if (!k) return '';
    let text = '', wert = '', cls = '';
    if (s.art === 'weniger') { text = wenigerText(s); wert = da(s.umsatz) ? euro(s.umsatz - s.umsatzBasis) : prozent(s.anteil); cls = 'minus'; }
    if (s.art === 'weg') { text = wegText(s); wert = `seit ${tagMonat(s.artikel[0].zuletzt)}`; }
    if (s.art === 'neu') { text = `erster Kauf ${c.de(s.erster)} · ${plural(s.kauftage, 'Lieferung', 'Lieferungen')}`; wert = da(s.umsatz) ? euro(s.umsatz) : da(s.menge) ? kg(s.menge) : 'neu'; cls = 'plus'; }
    if (s.art === 'pause') { text = pauseText(s); wert = `seit ${tagMonat(s.letzter)}`; cls = 'warn'; }
    const vt = K.d && K.d.ansicht === 'master' ? `<span class="crm-ck-vt">${c.esc(c.vName(s.vertreter) || 'ohne Vertreter')}</span>` : '';
    return `<li class="s${K.d && K.d.ansicht === 'master' ? ' mit-art' : ''}">${K.d && K.d.ansicht === 'master' ? pille(s.art) : ''}<div class="was">${c.firmaKnopf(k)}<small>${c.esc(text)}</small></div>${vt}<b class="wert ${cls}">${c.esc(wert)}</b></li>`;
  }
  /* Zwölf Monatsbalken (Umsatz, sonst Menge); der laufende Monat (bis zum Stand) heller */
  function balken(reihe) {
    const w = reihe.map((x) => (da(x.umsatz) ? x.umsatz : da(x.menge) ? x.menge : 0));
    const max = Math.max(1, ...w);
    return `<span class="crm-ck-balken" aria-hidden="true">${w.map((v, i) => `<i style="height:${Math.max(2, Math.round(Math.max(0, v) / max * 24))}px"${i === w.length - 1 ? ' class="lauf"' : ''}></i>`).join('')}</span>`;
  }
  function aktivitaeten(liste, titel) {
    const c = K.c, D = c.daten(), keys = new Set(liste.map((k) => k.key));
    const l = D.letzte.filter((a) => keys.has(a.key)).slice(0, 6);
    return `<section class="crm-karte crm-glas"><h3>${c.esc(titel)}</h3>${l.length ? `<ul class="crm-zeilen">${l.map((a) => `<li><div class="was">${c.kunde(a.key)
      ? `<button type="button" class="crm-firma" data-oeffnen="${c.esc(a.key)}">${c.esc(a.art)} · ${c.esc(c.kunde(a.key).firma)}</button>` : `<b>${c.esc(a.art)} · ${c.esc(a.firma)}</b>`}<small title="${c.esc(c.deZeit(a.at))} · ${c.esc(a.von)}${a.notiz ? ' · ' + c.esc(a.notiz) : ''}">${c.esc(c.deZeit(a.at))} · ${c.esc(a.von)}${a.notiz ? ' · ' + c.esc(a.notiz) : ''}</small></div></li>`).join('')}</ul>`
      : '<p class="crm-leer">Noch keine Aktivitäten.</p>'}</section>`;
  }

  /* ---------- Kopf mit Umschalter (Master) ---------- */
  function kopf(d, n) {
    const c = K.c, D = c.daten();
    const stand = d.stand ? `Umsatzdaten bis ${c.de(d.stand)}` : 'noch keine Umsatzdaten';
    let kicker = '', titel = 'Cockpit', sub = '';
    if (d.ansicht === 'master') { kicker = 'Master-Cockpit'; titel = 'Vertrieb gesamt'; sub = `${plural(D.vertreter.length, 'Vertreter', 'Vertreter')} · ${plural(d.kennzahlen.kunden, 'aktiver Kunde', 'aktive Kunden')} · ${stand}`; }
    else if (d.ansicht === 'ohne_vertreter') { kicker = 'Verkäufer-Ansicht'; titel = 'Kunden ohne Vertreter'; sub = `${plural(d.kennzahlen.kunden, 'aktiver Kunde', 'aktive Kunden')} · ${stand}`; }
    else if (d.ansicht === 'vertreter') {
      const eigen = d.vertreter === d.ich;
      kicker = `${eigen ? '' : 'Verkäufer-Ansicht · '}Vertreter ${d.vertreter}${c.vName(d.vertreter) !== d.vertreter ? ' · ' + c.vName(d.vertreter) : ''}`;
      titel = eigen ? 'Mein Cockpit' : `Cockpit · ${c.vName(d.vertreter)}`;
      sub = `${plural(d.kennzahlen.kunden, eigen ? 'eigener Kunde' : 'Kunde', eigen ? 'eigene Kunden' : 'Kunden')} · ${stand}`;
    } else sub = `${plural(n, 'Kunde', 'Kunden')} · Wiedervorlagen, Anrufe und Aktivitäten`;
    let wahl = '';
    if (d.rechte.master) {
      const master = d.ansicht === 'master';
      const wert = master ? '' : d.vertreter || '';
      wahl = `<div class="crm-ck-wahl"><div class="crm-seg" role="group" aria-label="Ansicht"><button type="button" data-ck-wahl="alle" aria-pressed="${master}">Master</button><button type="button" data-ck-modus="vertreter" aria-pressed="${!master}">Verkäufer-Ansicht</button></div>
        <label class="crm-ck-vtwahl"${master ? ' hidden' : ''}><span class="sr-only">Vertreter</span><select id="ck-vertreter">${D.vertreter.map((v) => `<option value="${c.esc(v.nr)}"${v.nr === wert ? ' selected' : ''}>${c.esc(v.nr)} – ${c.esc(v.name)}</option>`).join('')}<option value="_"${wert === '_' ? ' selected' : ''}>ohne Vertreter</option></select></label></div>`;
    } else if (d.ansicht === 'vertreter') wahl = '<div class="crm-ck-wahl"><button type="button" class="btn" data-ck-alle>Alle Kunden ansehen</button></div>';
    return `<div class="crm-titel crm-ck-titel"><div>${kicker ? `<span class="crm-ck-kicker">${c.esc(kicker)}</span>` : ''}<h1>${c.esc(titel)}</h1><p>${c.esc(sub)}</p></div>${wahl}</div>`;
  }

  /* ---------- Cockpit zeichnen ---------- */
  function rendern() {
    const c = K.c, D = c.daten(), d = K.d;
    if (!d) { K.host.innerHTML = `<div class="crm-titel"><h1>Cockpit</h1></div><p class="crm-fehler">${c.esc(K.fehler)}</p>`; return; }
    const bereich = D.kunden.filter((k) => imBereich(k, d));
    const dran = heuteDran(bereich, d);
    const heute = dran.filter((h) => !kontaktHeute(h.k));   // noch offen – wer heute schon Kontakt hatte, steht unten
    const offen = heute.filter((h) => h.art !== 'pause'), pausen = heute.filter((h) => h.art === 'pause');   // Bestellpausen: eigene Gruppe
    const schon = schonKontakt(bereich, dran);
    const z = d.kennzahlen, r = d.rechte, master = d.ansicht === 'master';
    const anzahl = d.signaleGesamt || {};
    let html = kopf(d, bereich.length);
    if (K.fehler) html += `<p class="crm-fehler">${c.esc(K.fehler)}</p>`;
    if (d.ansicht === 'ohne') html += `<p class="crm-ck-hinweis crm-glas">Ihnen ist noch kein Vertreter zugeordnet – darum zeigt das Cockpit alle Kunden, aber keine Umsätze. Ein Administrator ordnet ihn unter Verwaltung → Mitarbeiter → „Vertreter im CRM“ zu.</p>`;
    else if (!d.stand) html += '<p class="crm-ck-hinweis crm-glas">Noch keine Umsatzdaten importiert – Umsätze, Mengen und Signale erscheinen nach dem Import der Kundenumsatztabelle (Verwaltung → Import).</p>';
    // Kennzahlen
    const k = [];
    const wv = heute.filter((h) => h.art === 'wv'), ueber = heute.filter((h) => (h.art === 'wv' || h.art === 'akq') && h.t < 0).length;
    if (d.ansicht === 'ohne') k.push(kachel('Aktive Kunden', NF0.format(bereich.filter((x) => x.crm.status === 'Aktiv' && x.art === 'kunde').length), `${bereich.filter((x) => x.art === 'interessent').length} Interessenten`));
    else k.push(kachel(master ? 'Aktive Kunden' : d.ansicht === 'vertreter' && d.vertreter === d.ich ? 'Meine Kunden' : 'Kunden', NF0.format(z.kunden),
      d.stand ? `${NF0.format(z.mitKauf)} mit Kauf in 12 Monaten${z.neu ? ` · ${z.neu} neu` : ''}` : 'aktiv'));
    if (z && d.stand) {   // Monat und Jahr bis zum Stand der Umsatzdaten, Vorjahr bis zum selben Tag
      if (da(z.monat.umsatz)) k.push(kachel(`Umsatz ${monatName(d.monat)}`, euro(z.monat.umsatz), 'zum Vorjahr', veraend(z.monat.umsatz, z.vjMonat.umsatz)));
      if (da(z.monat.menge)) k.push(kachel(`Menge ${monatName(d.monat)}`, kg(z.monat.menge), 'zum Vorjahr', veraend(z.monat.menge, z.vjMonat.menge)));
      if (!master && da(z.jahr.umsatz)) k.push(kachel(`Umsatz ${d.stand.slice(0, 4)}`, euro(z.jahr.umsatz), 'zum Vorjahr', veraend(z.jahr.umsatz, z.vjJahr.umsatz)));
    }
    const nAkq = heute.filter((h) => h.art === 'akq').length, nAnruf = heute.filter((h) => h.art === 'anruf').length;
    const teile = [[wv.length, 'Wiedervorlage', 'Wiedervorlagen'], [nAkq, 'Akquise', 'Akquise'], [nAnruf, 'Anruf', 'Anrufe'], [pausen.length, 'Bestellpause', 'Bestellpausen']].filter((x) => x[0]).map((x) => plural(...x));
    if (schon.length) teile.push(`${NF0.format(schon.length)} schon Kontakt`);
    k.push(kachel('Heute dran', NF0.format(offen.length), master ? `${ueber} überfällig` : teile.join(' · ') || 'nichts fällig', null, ueber ? 'warn' : ''));
    if (master && d.stand) {   // Verkäufer-Ansicht ohne Kachel „Signale“ (Inhaber 04.12.2026) – Bestellpausen zählen unter „Heute dran“
      const p = d.signale.filter((s) => s.art === 'pause'), w = d.signale.filter((s) => s.art === 'weniger');
      k.push(kachel('Bestellpausen', NF0.format(anzahl.pause || 0), r.euro && p.length ? `üblich ${euro(p.reduce((a, s) => a + s.umsatzMonat, 0))} je Monat` : 'Stammkunden'));
      k.push(kachel('Kauft weniger', NF0.format(anzahl.weniger || 0), r.euro && w.length ? `${euro(w.reduce((a, s) => a + s.umsatz - s.umsatzBasis, 0))} in 3 Monaten` : '3 Monate zum Vorjahr'));
    }
    html += `<details class="crm-ck-klappe"${K.kpis ? ' open' : ''}><summary class="crm-link">${c.icon('back')}Kennzahlen</summary><div class="crm-kpis crm-ck-kpis">${k.join('')}</div></details>`;

    if (master) html += vergleich(d);
    const heuteHtml = heuteKarte(offen, pausen, schon);
    let rechts = '';
    if (master) {
      const auff = d.signale.filter((s) => s.art !== 'neu').slice();
      if (r.euro) auff.sort((a, b) => wertEuro(b) - wertEuro(a));
      rechts = `<section class="crm-karte crm-glas"><div class="crm-karte-kopf"><h3>Auffällige Kunden – alle Vertreter</h3></div><p class="crm-klein">Bestellpausen, kauft weniger, Artikel nicht mehr gekauft${r.euro ? ' · nach Umsatz' : ''}</p>
        ${auff.length ? `<ul class="crm-zeilen crm-ck-liste">${auff.slice(0, 10).map(signalZeile).join('')}</ul>` : '<p class="crm-leer">Keine Auffälligkeiten.</p>'}</section>`;
    }
    // Zwei unabhängige Spalten, damit jede Kachel direkt unter der vorigen steht
    const akt = aktivitaeten(bereich, master || d.ansicht === 'ohne' ? 'Letzte Aktivitäten' : 'Meine letzten Aktivitäten');
    let links, rechtsSp;
    if (master) {   // Master: Aktivitäten links, Hinweise rechts
      const ohne = D.kunden.filter((x) => x.art === 'kunde' && x.crm.status === 'Aktiv' && !x.vertreter && !x.vertreter2).length;
      links = [heuteHtml, mhdKarte(d), akt];
      rechtsSp = [rechts];
      if (ohne) rechtsSp.push(`<p class="crm-ck-hinweis crm-glas">${plural(ohne, 'aktiver Kunde', 'aktive Kunden')} ohne Vertreter – bitte in der Verwaltung zuordnen.</p>`);
      if (z.ohneStammsatz) rechtsSp.push(`<p class="crm-klein">${plural(z.ohneStammsatz, 'Kunde', 'Kunden')} mit Umsatz, aber ohne Kundenstammsatz – in den Summen enthalten.</p>`);
    } else {   // Verkäufer (Inhaber 04.12.2026): MHD-Ware rechts oben, wo früher „Signale“ stand
      links = [heuteHtml, d.top.length ? topKunden(d) : ''];
      rechtsSp = [mhdKarte(d), akt];
    }
    html += `<div class="crm-ck-raster"><div class="crm-ck-spalte">${links.join('')}</div><div class="crm-ck-spalte">${rechtsSp.join('')}</div></div>`;
    K.host.innerHTML = html;
  }
  /* Kachel „Heute dran“: oben, wer noch offen ist (Wiedervorlagen, Akquise, Anrufe), darunter die Gruppe „Bestellpausen“
     (zugeklappt, bleibt beim Neuzeichnen auf/zu) und „Heute schon Kontakt“ – je Liste die ersten Zeilen, der Rest auf Klick
     (der Reiter „Wiedervorlagen“ ist ausgeblendet, Inhaber 04.12.2026). Die Zahl im Kopf zählt nur die offenen ohne Pausen. */
  function heuteKarte(heute, pausen, schon) {
    const liste = (art, l, zeile) => {
      const n = HEUTE_ANFANG[art], alle = K.alle.has(art);
      return `<ul class="crm-zeilen crm-ck-liste">${(alle ? l : l.slice(0, n)).map(zeile).join('')}</ul>`
        + (l.length > n ? `<button type="button" class="btn crm-ck-mehr" data-ck-heute="${art}">${alle ? 'Weniger anzeigen' : `Alle ${NF0.format(l.length)} anzeigen`}</button>` : '');
    };
    const leer = schon.length ? 'Für heute ist niemand mehr offen.' : pausen.length ? 'Außer den Bestellpausen steht heute nichts an.' : 'Für heute steht nichts an.';
    return `<section class="crm-karte crm-glas crm-ck-heute"><div class="crm-karte-kopf"><h3>Heute dran <span class="crm-pille">${NF0.format(heute.length)}</span></h3></div>
      <p class="crm-klein">Wiedervorlagen, Akquise und Anrufe nach Rhythmus${pausen.length ? ' · Bestellpausen darunter' : ''}</p>
      ${heute.length ? liste('offen', heute, heuteZeile) : `<p class="crm-leer">${leer}</p>`}
      ${pausen.length ? `<details class="crm-ck-gruppe crm-ck-pausen"${K.pausen ? ' open' : ''}><summary><h4>Bestellpausen <span class="crm-pille warn">${NF0.format(pausen.length)}</span></h4>${K.c.icon('back')}</summary>${liste('pause', pausen, heuteZeile)}</details>` : ''}
      ${schon.length ? `<div class="crm-ck-gruppe crm-ck-schon"><h4>Heute schon Kontakt <span class="crm-pille ok">${NF0.format(schon.length)}</span></h4>${liste('kontakt', schon, kontaktZeile)}</div>` : ''}</section>`;
  }
  /* Kachel „MHD-Ware“: Kunden der Ansicht (dringendstes MHD zuerst, Reihenfolge vom Server) mit ihren Artikeln kurz vor Ablauf */
  function mhdKarte(d) {
    const m = d.mhd; if (!m) return '';
    const c = K.c, art = new Map(m.artikel.map((a) => [a.code, a])), b = c.darf();
    const kunden = m.kunden.map((x) => [x, c.kunde(x.key)]).filter(([, k]) => k);
    const zeile = ([x, k]) => {
      const marken = x.artikel.map((p) => { const a = art.get(p.code) || { name: 'Artikel ' + p.code };
        return `<span class="crm-mhd-marke ${MHD_FARBE[a.stufe] || ''}" title="${c.esc(`${a.name} (${p.code}) · ${plural(p.kaeufe, 'Kauf', 'Käufe')} in 3 Monaten, zuletzt ${c.de(p.zuletzt)}`)}">${c.esc(a.name)}${a.mhd ? ` · ${tagMonat(a.mhd)}` : ''}</span>`; }).join('');
      const wv = !b ? '' : K.mhdWv.has(x.key) ? '<span class="crm-ck-vt">Wiedervorlage ✓</span>'
        : `<button type="button" class="btn crm-ck-wv" data-ck-mhd-wv="${c.esc(x.key)}">Wiedervorlage</button>`;
      return `<li class="m"><div class="was">${c.firmaKnopf(k)}<span class="crm-ck-mhd">${marken}</span></div>${wv}</li>`;
    };
    const mehr = kunden.length - MHD_ANFANG;
    return `<section class="crm-karte crm-glas crm-ck-mhdkarte"><div class="crm-karte-kopf"><h3>MHD-Ware <span class="crm-pille">${kunden.length}</span></h3></div>
      <p class="crm-klein">Kunden, die Artikel kurz vor Ablauf in den letzten 3 Monaten gekauft haben${m.bestand ? ` · Bestand vom ${c.de(m.bestand)}` : ''}</p>
      ${kunden.length ? `<ul class="crm-zeilen crm-ck-liste">${(K.mhdAlle ? kunden : kunden.slice(0, MHD_ANFANG)).map(zeile).join('')}</ul>
        ${mehr > 0 ? `<button type="button" class="btn crm-ck-mehr" data-ck-mhd-alle>${K.mhdAlle ? 'Weniger anzeigen' : `Alle ${kunden.length} anzeigen`}</button>` : ''}`
        : `<p class="crm-leer">${m.artikel.length ? 'Keiner Ihrer Kunden hat diese Artikel zuletzt gekauft.' : 'Keine Artikel kurz vor Ablauf im Bestand.'}</p>`}</section>`;
  }
  /* Wiedervorlage für heute: je Artikel des Kunden „MHD-Ware anbieten: …“ (Text und MHD bildet der Server) */
  async function mhdWiedervorlage(knopf) {
    const key = knopf.dataset.ckMhdWv, x = K.d.mhd.kunden.find((y) => y.key === key);
    if (!x) return;
    knopf.disabled = true;
    let k = null;
    for (const p of x.artikel) {
      const r = await K.c.api('crm_mhd_wiedervorlage', { artikel: p.code, kunden: [key] });
      if (r.status !== 200 || !r.data.ok) { K.c.toast(K.c.fehlerText(r, 'Wiedervorlage nicht angelegt'), true); knopf.disabled = false; return; }
      k = r.data.kunden[0];
    }
    K.mhdWv.add(key);
    K.c.ersetze(k);
    K.c.toast('Wiedervorlage für heute angelegt.');
    K.c.neuZeichnen();
  }
  /* Wirtschaftliches Gewicht eines Signals in Cent (Master: Sortierung „Auffällige Kunden“) */
  function wertEuro(s) {
    if (s.art === 'pause') return s.umsatzMonat || 0;
    if (s.art === 'weniger') return (s.umsatzBasis || 0) - (s.umsatz || 0);
    if (s.art === 'weg') return s.artikel.reduce((a, x) => a + (x.umsatz || 0), 0) / 12;
    return 0;
  }
  function topKunden(d) {
    const c = K.c, eu = d.rechte.euro, m = d.rechte.kg;
    const kopfZ = `<div class="crm-ck-zeile kopf" role="row"><span role="columnheader">Kunde</span>${eu ? '<span role="columnheader">Umsatz</span><span role="columnheader">± VJ</span>' : ''}${m ? `<span role="columnheader">Menge</span>${eu ? '' : '<span role="columnheader">± VJ</span>'}` : ''}<span role="columnheader">12 Monate</span><span role="columnheader">Letzter Kauf</span></div>`;
    const zeilen = d.top.map((t) => {
      const k = c.kunde(t.key); if (!k) return '';
      const x = eu ? veraend(t.j365.umsatz, t.v365.umsatz) : veraend(t.j365.menge, t.v365.menge);
      const d_ = `<span role="cell" class="crm-ck-d ${richtung(x)}" data-label="± VJ">${x === null ? (eu ? (t.v365.umsatz ? '' : 'neu') : (t.v365.menge ? '' : 'neu')) : c.esc(prozent(x))}</span>`;
      return `<div class="crm-ck-zeile" role="row"><span role="cell" class="kunde">${c.firmaKnopf(k)}<small>${c.esc([t.nr, t.ort].filter(Boolean).join(' · '))}</small></span>
        ${eu ? `<span role="cell" class="zahl" data-label="Umsatz">${euro(t.j365.umsatz)}</span>${d_}` : ''}${m ? `<span role="cell" class="zahl" data-label="Menge">${kg(t.j365.menge)}</span>${eu ? '' : d_}` : ''}
        <span role="cell" class="spark" data-label="12 Monate">${balken(t.reihe)}</span><span role="cell" class="zahl" data-label="Letzter Kauf">${c.de(t.zuletzt)}</span></div>`;
    }).join('');
    const zahlen = (eu ? 2 : 0) + (m ? (eu ? 1 : 2) : 0);
    const spalten = `minmax(0, 2.2fr) ${'minmax(0, 1fr) '.repeat(zahlen)}96px minmax(0, 1fr)`;
    // immer zugeklappt (Inhaber 04.12.2026): klappt per Klick auf den Titel auf, bleibt beim Neuzeichnen offen (K.top)
    return `<section class="crm-karte crm-glas crm-ck-top"><details class="crm-ck-topklappe"${K.top ? ' open' : ''}><summary><h3>${d.vertreter === d.ich ? 'Meine Top-Kunden' : 'Top-Kunden'} <span class="crm-pille">${NF0.format(d.top.length)}</span></h3>${c.icon('back')}</summary>
      <p class="crm-klein">letzte 12 Monate (365 Tage bis zum Stand) · Klick öffnet den Kunden</p>
      <div class="crm-ck-tabelle" role="table" aria-label="Top-Kunden" style="--ck-spalten: ${spalten}">${kopfZ}${zeilen}</div></details></section>`;
  }
  function vergleich(d) {
    const c = K.c, D = c.daten(), eu = d.rechte.euro, m = d.rechte.kg;
    // Heute dran und überfällig je Vertreter (Kunden mit zwei Vertretern zählen bei beiden)
    const je = {};
    const zu = (k) => { const v = [k.vertreter, k.vertreter2].filter(Boolean); return v.length ? [...new Set(v)] : ['_']; };
    for (const k of D.kunden) {
      const wvT = k.crm.naechsterSchritt && k.crm.wiedervorlage ? c.tageBis(k.crm.wiedervorlage) : Infinity;
      const dran = wvT <= 0 || (c.heuteAnrufen(k) && k.crm.anrufStatus !== 'Erledigt');
      for (const v of zu(k)) { je[v] = je[v] || { heute: 0, ueber: 0 }; if (dran) je[v].heute++; if (wvT < 0) je[v].ueber++; }
    }
    const zeilen = d.vergleich.map((v) => {
      const x = je[v.nr] || { heute: 0, ueber: 0 };
      const s = v.signale, nSig = s.weniger + s.weg + s.pause;
      const dx = eu ? veraend(v.monat.umsatz, v.vjMonat.umsatz) : m ? veraend(v.monat.menge, v.vjMonat.menge) : null;
      return `<tr><td class="name"><b>${c.esc(v.nr === '_' ? 'ohne Vertreter' : `${v.nr} – ${v.name}`)}</b></td><td class="zahl" data-label="Kunden">${v.kunden}</td>
        ${eu ? `<td class="zahl" data-label="Umsatz">${euro(v.monat.umsatz)}</td>` : ''}${eu || m ? `<td class="zahl crm-ck-d ${richtung(dx)}" data-label="± VJ">${c.esc(prozent(dx))}</td>` : ''}${m ? `<td class="zahl" data-label="Menge">${kg(v.monat.menge)}</td>` : ''}
        <td class="zahl" data-label="Heute dran">${x.heute + s.pause}</td><td class="zahl${x.ueber ? ' crm-ueber' : ''}" data-label="Überfällig">${x.ueber}</td><td class="zahl" data-label="Signale">${nSig ? `<span class="crm-pille warn" title="${s.pause} Pausen · ${s.weniger} weniger · ${s.weg} Artikel weg">${nSig}</span>` : '0'}</td>
        <td class="knopf"><button type="button" class="btn" data-ck-wahl="${c.esc(v.nr)}">Ansicht öffnen</button></td></tr>`;
    }).join('');
    return `<section class="crm-karte crm-glas crm-ck-vergleich"><div class="crm-karte-kopf"><h3>Vertreter im Vergleich</h3></div>
      <p class="crm-klein">${d.stand ? `${c.esc(monatName(d.monat))} ${d.monat.slice(0, 4)} bis ${tagMonat(d.stand)} zum Vorjahr · ` : ''}Kunden mit zwei Vertretern zählen bei beiden</p>
      <div class="crm-tabelle-rahmen"><table class="crm-tabelle crm-ck-karten"><thead><tr><th>Vertreter</th><th class="zahl">Kunden</th>${eu ? '<th class="zahl">Umsatz</th>' : ''}${eu || m ? '<th class="zahl">± VJ</th>' : ''}${m ? '<th class="zahl">Menge</th>' : ''}<th class="zahl">Heute dran</th><th class="zahl">Überfällig</th><th class="zahl">Signale</th><th></th></tr></thead>
      <tbody>${zeilen || '<tr><td colspan="9" class="crm-leer">Keine Vertreter in den Stammdaten.</td></tr>'}</tbody></table></div></section>`;
  }

  /* ---------- Bedienung ---------- */
  document.addEventListener('click', (e) => {
    const w = e.target.closest('[data-ck-wahl]');
    if (w && K.c) { laden(w.dataset.ckWahl); return; }
    if (e.target.closest('[data-ck-modus="vertreter"]') && K.d && K.d.ansicht === 'master') { laden(startWahl()); return; }   // null: Standard des Servers
    if (e.target.closest('[data-ck-alle]') && K.c) { K.c.kundenAlle(); return; }
    const wv = e.target.closest('[data-ck-mhd-wv]');
    if (wv && K.d && K.d.mhd) { mhdWiedervorlage(wv); return; }
    if (e.target.closest('[data-ck-mhd-alle]') && K.d) { K.mhdAlle = !K.mhdAlle; rendern(); return; }
    const hl = e.target.closest('[data-ck-heute]');
    if (hl && K.d) {   // „Alle … anzeigen“ unter „Heute dran“; danach bleibt der Fokus auf dem Knopf
      const art = hl.dataset.ckHeute;
      if (!K.alle.delete(art)) K.alle.add(art);
      rendern();
      const neu = K.host.querySelector(`[data-ck-heute="${art}"]`); if (neu) neu.focus({ preventScroll: true });
    }
  });
  document.addEventListener('change', (e) => { if (e.target.id === 'ck-vertreter' && K.c) laden(e.target.value); });
  // Kennzahlen und Top-Kunden auf/zu bleiben beim Neuzeichnen (anderer Vertreter, Pop-up geschlossen) – „toggle“ steigt nicht
  // auf, darum in der Capture-Phase
  document.addEventListener('toggle', (e) => {
    const cl = e.target.classList;
    if (cl && cl.contains('crm-ck-klappe')) K.kpis = e.target.open;
    if (cl && cl.contains('crm-ck-topklappe')) K.top = e.target.open;
    if (cl && cl.contains('crm-ck-pausen')) K.pausen = e.target.open;
  }, true);

  /* ================= Kunden-Pop-up: „Zuletzt gekauft“ (Übersicht) und Reiter „Kennzahlen“ – ein Abruf für beide ================= */
  /* ziel.gekauft: leere Karte der Übersicht, ziel.kennzahlen: Reiter – beide füllt nur diese Datei (laden, Fehler, Zahlen) */
  async function umsatz(key, c, ziel) {
    K.c = c;
    const alt = K.ku.get(key);
    if (alt) umsatzZeichnen(ziel, alt);
    else { ziel.kennzahlen.innerHTML = '<p class="crm-leer">Umsätze werden geladen …</p>'; ziel.gekauft.innerHTML = gekauftKopf('') + '<p class="crm-leer">Wird geladen …</p>'; }
    const r = await c.api('crm_kunde_umsatz', null, '&key=' + encodeURIComponent(key));
    if (!ziel.kennzahlen.isConnected || c.offen() !== key) return;
    if (r.status !== 200 || !r.data.ok) {
      const f = `<p class="crm-fehler">${c.esc(c.fehlerText(r, 'Umsätze nicht geladen'))}</p>`;
      ziel.kennzahlen.innerHTML = f;
      ziel.gekauft.innerHTML = gekauftKopf('') + f;
      return;
    }
    K.ku.set(key, r.data);
    umsatzZeichnen(ziel, r.data);
  }
  function umsatzZeichnen(ziel, u) {
    ziel.gekauft.innerHTML = gekauft(u);
    kennzahlen(ziel.kennzahlen, u);
  }
  const tagKurz = (d) => `${WOCHENTAGE[new Date(d + 'T12:00:00').getDay() || 7].slice(0, 2)} ${tagMonat(d)}`;
  /* Signale des Kunden als Hinweis (Reiter „Kennzahlen“ ausführlich, „Zuletzt gekauft“ eine Zeile) */
  const SIGNAL = { pause: ['warn', 'Bestellpause'], weniger: ['minus', 'Kauft weniger'], neu: ['plus', 'Neu dabei'] };
  const hinweis = (art, html) => `<div class="crm-ku-hinweis ${SIGNAL[art][0]}"><b>${SIGNAL[art][1]}</b><span>${html}</span></div>`;
  const gekauftKopf = (stand) => `<div class="crm-ku-teilkopf"><h3>Zuletzt gekauft</h3>${stand ? `<span class="crm-klein">Stand ${K.c.esc(tagMonat(stand))}</span>` : ''}</div>`;
  /* „Zuletzt gekauft“: letzter Kauf mit Rhythmus, das wichtigste Signal als eine Zeile, die letzten Liefertage mit ihren
     Artikeln (nur Namen – keine Beträge oder Mengen, Controlling kundenbild_kunde) */
  function gekauft(u) {
    const c = K.c, x = u.kunde, kopf = gekauftKopf(u.stand);
    if (!u.stand) return kopf + '<p class="crm-leer">Noch keine Umsatzdaten importiert.</p>';
    if (!x || !x.zuletzt) return kopf + `<p class="crm-leer">Keine Käufe in den Umsatzdaten (bis ${c.de(u.stand)}).</p>`;
    const rh = x.rhythmus;
    const takt = [da(rh.abstand) ? `im Schnitt alle ${NF0.format(Math.round(rh.abstand))} Tage` : '', rh.wochentage.length ? `meist ${rh.wochentage.map((w) => WOCHENTAGE[w].slice(0, 2)).join(' und ')}` : ''].filter(Boolean).join(', ');
    const s = x.signale.find((y) => SIGNAL[y.art]);
    const sig = !s ? '' : hinweis(s.art, c.esc(s.art === 'pause' ? pauseText(s) : s.art === 'weniger' ? wenigerText(s) : `erster Kauf am ${c.de(s.erster)}`));
    const tage = x.letzteKaeufe.map((d) => `<li><span class="datum">${c.esc(tagKurz(d.datum))}</span><span>${d.artikel.map((a) => c.esc(a.name) + (a.neu ? ' <span class="crm-pille ok">neu</span>' : '')).join(', ')}</span></li>`).join('');
    return `${kopf}<p class="crm-ku-takt">Letzter Kauf <b>${c.esc(tagKurz(x.zuletzt))}</b>${takt ? ' · ' + c.esc(takt) : ''}</p>
      ${sig}${tage ? `<ul class="crm-ku-kaeufe">${tage}</ul>` : ''}
      <button type="button" class="crm-link" data-ku-tab="kennzahlen">Alle Artikel und Zahlen unter Kennzahlen</button>`;
  }
  /* Reiter „Kennzahlen“: Hinweise, Kacheln, Monatsbalken mit Vorjahr, Top-Artikel, „Auffällig bei Artikeln“ */
  function kennzahlen(host, u) {
    const c = K.c, r = u.rechte, x = u.kunde;
    const teile = [];
    if (!u.stand) teile.push('<p class="crm-ck-hinweis">Noch keine Umsatzdaten importiert.</p>');
    else if (u.fremd) teile.push('<p class="crm-ck-hinweis">Umsätze und Mengen zeigen die Kennzahlen nur für Kunden Ihres Vertreters – für alle Kunden mit dem Recht „CRM: Master-Cockpit“.</p>');
    else if (!x) teile.push(`<p class="crm-ck-hinweis">Keine Umsätze für diesen Kunden in den Umsatzdaten (bis ${c.de(u.stand)}).</p>`);
    if (x) {
      // Hinweise: Bestellpause, kauft weniger, neu
      const hin = [];
      for (const s of x.signale) {
        if (s.art === 'pause') hin.push(hinweis('pause', `Seit <b>${plural(s.pause, 'Tag', 'Tagen')}</b> nichts gekauft – sonst im Schnitt alle ${NF0.format(Math.round(s.abstand))} Tage${x.rhythmus.wochentage.length ? ` (meist ${x.rhythmus.wochentage.map((w) => WOCHENTAGE[w]).join(' und ')})` : ''}.`));
        if (s.art === 'weniger') hin.push(hinweis('weniger', `Letzte 3 Monate <b>${c.esc(prozent(s.anteil))} Menge</b> ${s.basis === 'vorjahr' ? 'zum Vorjahr' : 'zu den 3 Monaten davor'}${s.vorAllem ? `, vor allem ${c.esc(s.vorAllem.name)}` : ''}.`));
        if (s.art === 'neu') hin.push(hinweis('neu', `Erster Kauf am ${c.de(s.erster)} · ${plural(s.kauftage, 'Lieferung', 'Lieferungen')}.`));
      }
      if (hin.length) teile.push(`<div class="crm-ku-hinweise">${hin.join('')}</div>`);
      // Kennzahlen
      const kz = [];
      if (da(x.w.j365.umsatz)) kz.push(kachel('Umsatz 12 Monate', euro(x.w.j365.umsatz), 'zum Vorjahr', veraend(x.w.j365.umsatz, x.w.v365.umsatz)));
      if (da(x.w.j365.menge)) kz.push(kachel('Menge 12 Monate', kg(x.w.j365.menge), 'zum Vorjahr', veraend(x.w.j365.menge, x.w.v365.menge)));
      if (da(x.w.j365.umsatz) && da(x.w.j365.menge)) kz.push(kachel('Ø Preis', preis(x.w.j365.umsatz, x.w.j365.menge), da(x.preisniveau) ? 'zum Ø aller Kunden' : '', da(x.preisniveau) ? x.preisniveau : null));
      const vor = x.zuletzt ? -c.tageBis(x.zuletzt) : null;
      kz.push(kachel('Letzter Kauf', x.zuletzt ? c.de(x.zuletzt) : '—', vor === null ? '' : vor === 0 ? 'heute' : `vor ${plural(vor, 'Tag', 'Tagen')}`, null, x.signale.some((s) => s.art === 'pause') ? 'warn' : ''));
      kz.push(kachel('Rhythmus', da(x.rhythmus.abstand) ? `alle ${NF0.format(Math.round(x.rhythmus.abstand))} Tage` : '—', `${plural(x.rhythmus.kauftage, 'Liefertag', 'Liefertage')} in 12 Monaten`));
      teile.push(`<div class="crm-kpis crm-ku-kpis">${kz.join('')}</div>`);
      // Monatsbalken (Umsatz, sonst Menge) mit Vorjahr
      const feld = r.euro ? 'umsatz' : r.kg ? 'menge' : null;
      if (feld) {
        const max = Math.max(1, ...x.monate.flatMap((mo) => [mo.jetzt[feld] || 0, mo.vj[feld] || 0]));
        teile.push(`<div class="crm-ku-monate"><div class="crm-ku-monate-kopf"><b>${feld === 'umsatz' ? 'Umsatz' : 'Menge'} je Monat</b><span class="crm-ku-legende"><i class="jetzt"></i>letzte 12 Monate<i class="vj"></i>Vorjahr</span></div>
          <div class="crm-ku-saeulen" role="img" aria-label="${feld === 'umsatz' ? 'Umsatz' : 'Menge'} je Monat mit Vorjahr">${x.monate.map((mo, i) => {
            const j = Math.max(0, mo.jetzt[feld] || 0), v = Math.max(0, mo.vj[feld] || 0), f = feld === 'umsatz' ? euro : kg;
            return `<div class="crm-ku-saeule" title="${c.esc(`${MON_KURZ[+mo.monat.slice(5, 7) - 1]} ${mo.monat.slice(0, 4)}: ${f(j)} · Vorjahr ${f(v)}`)}"><div class="spur"><i class="jetzt${i === x.monate.length - 1 ? ' lauf' : ''}" style="height:${Math.round(j / max * 100)}%"></i><i class="vj" style="height:${Math.round(v / max * 100)}%"></i></div><span>${MON_KURZ[+mo.monat.slice(5, 7) - 1]}</span></div>`;
          }).join('')}</div></div>`);
      }
      // Top-Artikel und Auffälliges
      teile.push(`<div class="crm-ku-raster"><section class="crm-ku-teil">${artikelTabelle(x, r)}</section><section class="crm-ku-teil">${auffaellig(x)}</section></div>`);
    }
    if (u.stand) teile.push(`<p class="crm-klein crm-ku-fuss">Umsatzdaten der Warenwirtschaft bis ${c.de(u.stand)}${r.euro || r.kg ? '' : ' · Umsätze und Mengen sind für Ihren Zugang ausgeblendet'}.</p>`);
    host.innerHTML = teile.join('');
  }
  function artikelTabelle(x, r) {
    const c = K.c, eu = r.euro, m = r.kg;
    if (!x.artikel.length) return '<h3>Top-Artikel</h3><p class="crm-leer">Keine Artikel in den letzten 12 Monaten.</p>';
    const kopfZ = `<tr><th>Artikel</th>${m ? '<th class="zahl">Menge</th>' : ''}${eu ? '<th class="zahl">Umsatz</th>' : ''}${eu && m ? '<th class="zahl">Ø Preis</th>' : ''}${eu || m ? '<th class="zahl">± VJ</th>' : ''}<th class="zahl">Zuletzt</th></tr>`;
    const zeilen = x.artikel.map((a) => {
      const dx = eu ? veraend(a.j365.umsatz, a.v365.umsatz) : m ? veraend(a.j365.menge, a.v365.menge) : null;
      const neu = eu ? !a.v365.umsatz : m ? !a.v365.menge : false;
      const p = eu && m && a.j365.menge ? a.j365.umsatz * 10 / a.j365.menge : null;
      const abw = da(p) && a.preisAlle ? (p * 100 - a.preisAlle) / a.preisAlle : null;
      return `<tr><td class="name"><b>${c.esc(a.name)}</b><small>${c.esc([a.nr, a.fleischart].filter(Boolean).join(' · '))}</small></td>${m ? `<td class="zahl" data-label="Menge">${kg(a.j365.menge)}</td>` : ''}${eu ? `<td class="zahl" data-label="Umsatz">${euro(a.j365.umsatz)}</td>` : ''}
        ${eu && m ? `<td class="zahl" data-label="Ø Preis">${preis(a.j365.umsatz, a.j365.menge)}${da(abw) ? `<small class="crm-ck-d ${richtung(abw)}" title="zum Ø Preis aller Kunden">${c.esc(prozent(abw))} zum Ø</small>` : ''}</td>` : ''}
        ${eu || m ? `<td class="zahl crm-ck-d ${neu ? 'plus' : richtung(dx)}" data-label="± VJ">${neu ? 'neu' : c.esc(prozent(dx))}</td>` : ''}<td class="zahl" data-label="Zuletzt">${a.zuletzt ? c.esc(tagMonat(a.zuletzt)) : '—'}</td></tr>`;
    }).join('');
    return `<div class="crm-ku-teilkopf"><h3>Top-Artikel</h3><span class="crm-klein">letzte 12 Monate${x.artikelGesamt > x.artikel.length ? ` · ${x.artikel.length} von ${x.artikelGesamt}` : ''}</span></div>
      <div class="crm-tabelle-rahmen crm-ku-artikel"><table class="crm-tabelle crm-ck-karten"><thead>${kopfZ}</thead><tbody>${zeilen}</tbody></table></div>`;
  }
  function auffaellig(x) {
    const c = K.c, a = x.auffaellig;
    const gruppe = (titel, cls, l, text) => (l.length ? `<div class="crm-ku-auff ${cls}"><h4>${titel}</h4>${l.map((e) => `<div><b>${c.esc(e.name)}${e.anteil !== undefined ? ` ${c.esc(prozent(e.anteil))}` : ''}</b><small>${c.esc(text(e))}</small></div>`).join('')}</div>` : '');
    const html = gruppe('Nicht mehr gekauft', 'weg', a.weg, (e) => `zuletzt ${tagMonat(e.zuletzt)} · sonst alle ${NF0.format(Math.round(e.abstand))} Tage${da(e.menge) ? ` · 12 Monate ${kg(e.menge)}` : da(e.umsatz) ? ` · 12 Monate ${euro(e.umsatz)}` : ''}`)
      + gruppe('Kauft weniger', 'minus', a.weniger, (e) => `letzte 3 Monate${da(e.menge) ? ` ${kg(e.menge)} statt ${kg(e.mengeBasis)}` : da(e.umsatz) ? ` ${euro(e.umsatz)} statt ${euro(e.umsatzBasis)}` : ''} ${e.basis === 'vorjahr' ? 'zum Vorjahr' : 'zu den 3 Monaten davor'}`)
      + gruppe('Neu', 'plus', a.neu, (e) => `seit ${c.de(e.erster)} · ${plural(e.kauftage, 'Lieferung', 'Lieferungen')}${da(e.menge) ? ` · ${kg(e.menge)}` : ''}`);
    return `<div class="crm-ku-teilkopf"><h3>Auffällig bei Artikeln</h3></div>${html || '<p class="crm-leer">Nichts Auffälliges – die Artikel laufen wie üblich.</p>'}`;
  }

  window.STAFL_CRM_COCKPIT = {
    zeichne, umsatz,
    neu() { K.d = null; K.fehler = ''; K.ku.clear(); },
    vergessen(key) { K.ku.delete(key); },
    ansicht: () => K.d,
  };
})();
