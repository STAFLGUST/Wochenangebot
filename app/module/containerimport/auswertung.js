/* STAFL-Plattform · Modul Container-Import – Ansicht „Auswertung“ und Bereich „Im Bestand“ im Fenster „Container“ (Auftrag des
   Inhabers 16.12.2026: je Lieferant, Schlachthof und Farmer sehen, woher die Ware kommt und wie sie bei der EUDR-Prüfung
   abschneidet – Grundlage, Lieferanten nach ihrem Risiko zu steuern; dazu die Partie des Containers im Bestand).
   Nicht verwechseln mit eudr-auswertung.js (Bildauswertung der Karte).
   Ansicht: gegliedert je Lieferant, je Schlachthof oder je Farmer, Zeitraum nach dem Schlachtdatum (ohne: Tag der Anlage).
   Gerechnet wird nur auf dem Server (containerimport_auswertung, abgeschlossene Container mit ihrem Schnappschuss); diese
   Datei zeigt an. Neu geholt wird bei anderem Filter und nach jedem neuen Stand der Seite (S.d). Klick auf einen Lieferanten
   oder Schlachthof führt zur Liste der Container mit seinem Namen als Suche, auf einen Farmer zum Fenster „Farmer“
   (data-betrieb, Hörer in containerimport.js).
   Bestand: der Haken „fenster“ hängt unter die Daten eines gespeicherten Containers den Bereich „Im Bestand“
   (containerimport_bestand; das Recht „Bestand ansehen“ prüft der Server, ohne es steht nur ein Hinweis da).
   Hilfen und Zustand über die Brücke window.STAFL_CI (containerimport.js lädt zuerst). Fremde Texte nur maskiert. */
(() => {
  'use strict';
  const C = window.STAFL_CI;
  const { S, $, esc, marke, tag, api, archivSchalter, fehlerText, zeigeAnmeldung, fokusBehalten } = C;
  const F = window.STAFL_FORMAT;
  /* je: Gliederung; zeitraum: Schlüssel aus zeitraeume(); daten: Antwort zu frage und dem Stand der Seite stand */
  const A = { je: 'lieferanten', zeitraum: '', daten: null, frage: '', stand: null, nr: 0 };
  const JE = [['lieferanten', 'je Lieferant', 'Lieferant'], ['schlachthoefe', 'je Schlachthof', 'Schlachthof'], ['farmer', 'je Farmer', 'Farmer']];
  const ERGEBNIS = [['nicht_vernachlaessigbar', 'nicht vernachlässigbar', 'rot'], ['vernachlaessigbar', 'vernachlässigbar', 'ok'], ['pruefung', 'in Prüfung', '']];

  /* Wählbare Zeiträume ab dem Tag des Servers: [Schlüssel, Text, von, bis] */
  function zeitraeume() {
    const h = S.d.heute, j = Number(h.slice(0, 4));
    const vor = (monate) => {   // gleicher Tag vor n Monaten, am Monatsende begrenzt (31.05. → 28./29.02.)
      const [y, m, d] = h.split('-').map(Number), ende = new Date(Date.UTC(y, m - 1 - monate + 1, 0)).getUTCDate();
      return new Date(Date.UTC(y, m - 1 - monate, Math.min(d, ende))).toISOString().slice(0, 10);
    };
    return [['', 'Alle Zeiträume', '', ''], ['3', 'Letzte 3 Monate', vor(3), ''], ['12', 'Letzte 12 Monate', vor(12), ''],
      [String(j), `Jahr ${j}`, `${j}-01-01`, `${j}-12-31`], [String(j - 1), `Jahr ${j - 1}`, `${j - 1}-01-01`, `${j - 1}-12-31`]];
  }

  function sicht() {
    const [, , von, bis] = zeitraeume().find((z) => z[0] === A.zeitraum) || zeitraeume()[0];
    const frage = `&von=${von}&bis=${bis}${S.archiv ? '&archiv=1' : ''}`;
    if (A.frage !== frage || A.stand !== S.d || (A.daten && A.daten.fehler)) laden(frage);   // läuft schon dieselbe Frage zum selben Stand: nur zeichnen
    inhalt();
  }
  async function laden(frage) {
    const nr = ++A.nr;
    Object.assign(A, { frage, stand: S.d, daten: null });
    const r = await api('containerimport_auswertung', null, frage);
    if (nr !== A.nr) return;   // inzwischen neu gefragt (anderer Filter oder neuer Stand): nur die jüngste Antwort zählt
    if (r.status === 401) { zeigeAnmeldung(); return; }
    A.daten = r.status === 200 && r.data.ok ? r.data : { fehler: fehlerText(r, 'Die Auswertung konnte nicht geladen werden') };
    if (S.reiter === 'eudr' && S.sicht === 'auswertung') fokusBehalten(inhalt);
  }

  function inhalt() {
    const d = A.daten;
    $('#ci-inhalt').innerHTML = `<div class="ci-suchzeile">
        <div class="ci-legende" role="group" aria-label="Auswertung gliedern">${JE.map(([k, t]) => `<button class="ci-chip" type="button" id="ci-aw-${k}" data-ausw-je="${k}" aria-pressed="${A.je === k}">${t}</button>`).join('')}</div>
        <select id="ci-aw-zeitraum" aria-label="Zeitraum">${zeitraeume().map(([k, t]) => `<option value="${k}"${k === A.zeitraum ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>
        ${d && !d.fehler ? `<span class="ci-klein ci-leise" id="ci-aw-summe">${d.container === 1 ? '1 Container' : `${d.container} Container`}</span>` : ''}</div>
      <div class="r-karte">${tabelle()}</div>${archivSchalter()}
      <p class="ci-klein ci-leise">Zeitraum nach dem Schlachtdatum (ohne Schlachtdatum: Tag der Anlage). Abgeschlossene Container zählen mit dem Stand beim Abschluss, offene mit dem heutigen. Ein Farmer trägt die Menge seiner ganzen Container. Rot: eine Bewertung „nicht vernachlässigbar“, ein Farmer mit Befund oder ein kritischer Punkt; gelb: offene Punkte oder noch in Prüfung.</p>`;
  }
  function tabelle() {
    const d = A.daten;
    if (!d) return '<p class="ci-leer">Auswertung wird gerechnet …</p>';
    if (d.fehler) return `<p class="ci-leer">${esc(d.fehler)}</p>`;
    const zeilen = d[A.je], farmer = A.je === 'farmer';
    if (!zeilen.length) return `<p class="ci-leer">${d.container ? 'Diesen Containern ist noch kein Farmer zugeordnet.' : 'Keine Container in diesem Zeitraum.'}</p>`;
    return `<table class="ci-tab" id="ci-auswertung"><thead><tr><th scope="col">${JE.find((x) => x[0] === A.je)[2]}</th><th scope="col">Container</th><th scope="col" class="ci-r">Menge</th>
      <th scope="col">Bewertung</th><th scope="col">Häufigste offene Punkte</th>${farmer ? '' : '<th scope="col">Farmer mit Befund</th>'}</tr></thead><tbody>${zeilen.map(zeile).join('')}</tbody></table>`;
  }
  function zeile(z) {
    const farmer = A.je === 'farmer';
    const ziel = farmer ? ` data-betrieb="${esc(z.id)}" tabindex="0"` : z.name ? ` data-ausw-suche="${esc(z.name)}" tabindex="0"` : '';
    const zeit = !z.von ? '' : z.von === z.bis ? tag(z.von) : `${tag(z.von)} – ${tag(z.bis)}`;
    const bewertung = ERGEBNIS.filter(([k]) => z.ergebnis[k]).map(([k, t, kl]) => marke(`${z.ergebnis[k]} ${t}`, kl)).join(' ');
    const punkte = z.punkte.map((p) => `<span class="ci-unter">${esc(p.titel)}: ${[p.kritisch && `${p.kritisch}× kritisch`, p.offen && `${p.offen}× offen`].filter(Boolean).join(', ')}</span>`).join('');
    const befund = z.befund.slice(0, 3).map((f) => `<button class="ci-knopf klein" type="button" data-betrieb="${esc(f.id)}" title="${esc(f.nr)}">${esc(f.name)}</button>`).join(' ')
      + (z.befund.length > 3 ? ` <span class="ci-leise">und ${z.befund.length - 3} weitere</span>` : '');
    return `<tr${ziel}>
      <td><span class="ci-name"><i class="ci-ampel ${z.ampel}" aria-hidden="true"></i>${esc(z.name || 'ohne Schlachthof')}</span><span class="ci-unter">${esc(z.unter)}</span></td>
      <td data-t="Container"><span class="ci-zahlen">${z.container}</span><span class="ci-unter">${zeit}</span></td>
      <td data-t="Menge" class="ci-r ci-zahlen"><span>${z.kg || !z.ohneMenge ? F.kgSumme(z.kg) : '—'}</span>${z.ohneMenge ? `<span class="ci-unter">${z.ohneMenge} ohne Menge</span>` : ''}</td>
      <td data-t="Bewertung">${bewertung}</td>
      <td data-t="Häufigste Punkte">${punkte || '<span class="ci-leise">keine</span>'}</td>
      ${farmer ? '' : `<td data-t="Farmer mit Befund">${befund || '<span class="ci-leise">keiner</span>'}</td>`}</tr>`;
  }

  /* ---------- Partie im Bestand (Reiter „Daten“ im Fenster „Container“) ---------- */
  async function bestandZeigen(s) {
    const daten = $('#st-daten');
    if (!daten || !s.partie) return;
    daten.insertAdjacentHTML('beforeend', '<section id="sendung-bestand" aria-live="polite"><h3 class="ci-h">Im Bestand</h3><p class="ci-klein ci-leise">Bestandsliste wird durchsucht …</p></section>');
    const el = $('#sendung-bestand');
    const r = await api('containerimport_bestand', null, '&sendung=' + encodeURIComponent(s.id));
    if (!el.isConnected) return;   // Fenster inzwischen geschlossen oder neu aufgebaut
    if (r.status === 401) { zeigeAnmeldung(); return; }
    const d = r.data;
    el.innerHTML = `<h3 class="ci-h">Im Bestand${d.stand ? ` <span class="ci-leise">· Bestandsliste vom ${tag(d.stand.datum || d.stand.uebernommen)}</span>` : ''}</h3>`
      + (r.status === 403 ? '<p class="ci-klein ci-leise">Den Bestand sieht nur, wer Zugang zum Bereich „Bestand“ hat und „Bestand ansehen“ darf.</p>'
        : r.status !== 200 || !d.ok ? `<p class="ci-klein">${esc(fehlerText(r, 'Der Bestand konnte nicht nachgesehen werden'))}</p>` : bestandHtml(d));
  }
  function bestandHtml(d) {
    if (!d.stand) return '<p class="ci-klein ci-leise">Es ist noch keine Bestandsliste übernommen.</p>';
    if (!d.treffer.length) return `<p class="ci-klein">Partie ${esc(d.partie)} steht nicht in der Bestandsliste – noch nicht erfasst, schon verkauft oder in WinAB anders geschrieben.</p>`;
    const summe = (st) => d.treffer.filter((p) => p.status === st).reduce((a, p) => a + p.kg, 0);
    const ein = summe('eingelagert'), erw = summe('erwartet');
    return `<p class="ci-klein">Partie ${esc(d.partie)}: ${[ein && `${F.kg(ein)} eingelagert`, erw && `${F.kg(erw)} erwartet`].filter(Boolean).join(' · ') || F.kg(0)}</p>
      <ul class="ci-pruefungen" id="bestand-treffer">${d.treffer.map((p) => `<li>${marke(p.status, p.status === 'eingelagert' ? 'ok' : '')}<span><strong>${esc(p.code)} · ${esc(p.name)}</strong>
        <span class="ci-unter">${[`Partie ${esc(p.lot)}`, F.kg(p.kg), p.kolli !== null && `${F.zahl(p.kolli)} Kolli`, p.mhd && `MHD ${tag(p.mhd)}`, p.arrival && `Ankunft ${tag(p.arrival)}`, p.marke && `Marke ${esc(p.marke)}`].filter(Boolean).join(' · ')}</span></span></li>`).join('')}</ul>`;
  }

  C.sichten.auswertung = sicht;
  C.haken.fenster.push(bestandZeigen);
  document.addEventListener('click', (e) => {
    const t = e.target;
    const je = t.closest('[data-ausw-je]');
    if (je) { A.je = je.dataset.auswJe; fokusBehalten(inhalt); return; }
    if (t.closest('[data-betrieb]')) return;   // Farmer öffnet containerimport.js
    const z = t.closest('[data-ausw-suche]');
    if (z) { S.suche.sendungen = z.dataset.auswSuche; S.sicht = 'sendungen'; C.reiter[S.reiter](); }
  });
  document.addEventListener('change', (e) => { if (e.target.id === 'ci-aw-zeitraum') { A.zeitraum = e.target.value; fokusBehalten(sicht); } });
})();
