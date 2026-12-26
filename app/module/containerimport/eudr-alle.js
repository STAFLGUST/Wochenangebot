/* STAFL-Plattform · Modul Container-Import – Kasten „Alle Farmer auf einmal“ im Reiter „Prüfung“ eines Containers
   (Auftrag des Inhabers 16.12.2026: weniger Klicks in der Prüfung, Daten aktuell halten).
   Sobald der Reiter sichtbar ist, gleicht die Seite jeden Farmer ohne gültige Prüfung der Landrechte mit LandMark ab
   (containerimport_eudr_landmark: Daten auf dem eigenen Server, nichts geht hinaus). Whisp (FAO) startet nur auf Knopfdruck,
   für alle Farmer mit Umriss ohne gültige Prüfung der Entwaldung – dabei gehen deren Umrisse an Whisp
   (containerimport_eudr_whisp, Abfrage und Deutung über die Brücke). „Alle eindeutigen Vorschläge übernehmen“ zeigt die
   Einträge zur Bestätigung und trägt sie ein (containerimport_eudr_gegenpruefung mit „liste“, je Aufruf JE_AUFRUF, jeder Eintrag
   mit der Kennung der geprüften Fläche – der Server lehnt ab, wenn sich ein Umriss inzwischen geändert hat). Kein Vorschlag, kein
   Eintrag: Grenzlagen, fehlende Daten und unklare Ergebnisse bleiben beim Bearbeiter (Formular darunter).
   Was als geprüft gilt, entscheidet der Server (bewertung je Farmer: gültig sind Prüfungen jünger als S.d.pruefungMonate am
   heutigen Umriss); diese Datei zeigt nur an und schlägt vor. Ergebnisse gelten nur im Browser, solange derselbe Container
   gewählt ist (lauf), und nur für den Umriss, an dem sie entstanden sind (flaeche). Hilfen über die Brücke window.STAFL_CI
   (containerimport.js lädt zuerst), Haken „pruefung“. Fremde Texte nur maskiert. */
(() => {
  'use strict';
  const C = window.STAFL_CI;
  const { S, $, esc, marke, api, uebernehmen, toast, fehlerText, betrieb, befundMarke, PRUEFUNG } = C;
  const GLEICHZEITIG = { landmark: 1, whisp: 2 };   // so viele Abfragen laufen nebeneinander: LandMark rechnet auf dem eigenen Server, Whisp wartet meist auf die FAO
  const QUELLEN = { landmark: { name: 'LandMark', thema: 'landrechte' }, whisp: { name: 'Whisp', thema: 'gegenpruefung' } };   // thema = Schlüssel in b.bewertung
  const JE_AUFRUF = 200;   // so viele Gegenprüfungen nimmt der Server auf einmal an (EUDR_MAX_UEBERNAHME), je Aufruf alle oder keine
  let lauf = null;   // { id: Container, landmark: Map(Farmer → Ergebnis), whisp: Map, bestaetigen, abbruch }

  const offenBei = (b, q) => b.bewertung[QUELLEN[q].thema] === 'offen';   // noch keine gültige Prüfung zu diesem Thema
  const ergebnis = (l, q, b) => { const e = l[q].get(b.id); return e && e.flaeche === b.flaecheKennung ? e : null; };   // nur zum heutigen Umriss
  const aktiv = (l) => lauf === l && $('#dlg-sendung').open && $('#sendung-inhalt').dataset.id === l.id;
  const farmer = (s) => s.betriebe.map(betrieb).filter(Boolean);

  /* Arbeit für eine Liste, höchstens n zugleich, solange weiter() gilt (Fenster offen, derselbe Container) */
  async function abarbeiten(liste, n, weiter, arbeit) {
    const rest = [...liste];
    await Promise.all(Array.from({ length: Math.min(n, rest.length) }, async () => {
      while (rest.length && weiter()) await arbeit(rest.shift());
    }));
  }

  async function landmarkEiner(l, b) {
    const flaeche = (betrieb(b.id) || b).flaecheKennung;   // Stand beim Abruf, nicht beim Einreihen
    const r = await api('containerimport_eudr_landmark', null, '&id=' + encodeURIComponent(b.id), false);
    if (lauf !== l) return;
    const d = r.data;
    l.landmark.set(b.id, r.status !== 200 ? { flaeche, fehler: fehlerText(r, 'gerade nicht möglich') }
      : !d.stand ? { flaeche, fehlt: true }
        : { flaeche, vorschlag: d.vorschlag, grund: d.grundText || (d.unvollstaendig ? 'nicht vollständig geprüft' : ''), text: d.text, stand: d.stand });
    zeigen();
  }
  async function whispEiner(l, b) {
    const flaeche = b.flaecheKennung;
    l.whisp.set(b.id, { flaeche, laeuft: true }); zeigen();
    const r = await C.whispAbfragen(b.id, (prozent) => { if (lauf === l) { l.whisp.set(b.id, { flaeche, laeuft: true, prozent }); zeigen(); } }, () => aktiv(l));
    if (lauf !== l) return;
    if (r.status === 200 && r.data.fertig) {
      const { e } = await C.whispDeuten(r.data.ergebnis);
      l.whisp.set(b.id, { flaeche, vorschlag: e.vorschlag, verlust: e.verlustHa, text: e.text, grund: e.vorschlag ? '' : 'bitte selbst beurteilen' });
    } else if (!aktiv(l)) l.whisp.delete(b.id);   // Fenster zu: beim nächsten Mal neu starten
    else {
      if (r.status === 503 || r.status === 429) l.abbruch = true;   // Schlüssel abgelehnt oder gedrosselt (whisp.php): die übrigen scheiterten genauso
      l.whisp.set(b.id, { flaeche, fehler: r.status === 200 ? 'dauert ungewöhnlich lange' : fehlerText(r, 'nicht möglich') });
    }
    zeigen();
  }
  async function whispAlle() {
    const l = lauf, s = l && C.sendung(l.id);
    if (!s) return;
    l.abbruch = false;
    const liste = farmer(s).filter((b) => whispFehlt(l, b));
    liste.forEach((b) => l.whisp.set(b.id, { flaeche: b.flaecheKennung, laeuft: true }));
    zeigen();
    await abarbeiten(liste, GLEICHZEITIG.whisp, () => aktiv(l) && !l.abbruch, (b) => whispEiner(l, b));
    for (const b of liste) if ((l.whisp.get(b.id) || {}).laeuft) l.whisp.delete(b.id);   // nicht mehr gestartet
    zeigen();
  }
  const whispFehlt = (l, b) => b.geometrie.type !== 'Point' && offenBei(b, 'whisp') && (!ergebnis(l, 'whisp', b) || ergebnis(l, 'whisp', b).fehler);

  /* Eindeutige Vorschläge für Farmer ohne gültige Prüfung zum Thema: [[Farmer, Quelle, Ergebnis]] */
  const vorschlaege = (l, bs) => bs.flatMap((b) => Object.keys(QUELLEN).map((q) => [b, q, ergebnis(l, q, b)])).filter(([b, q, e]) => e && e.vorschlag && offenBei(b, q));

  /* Genau die Liste eintragen, die zur Bestätigung stand (l.bestaetigen) – später eintreffende Ergebnisse nicht */
  async function alleEintragen() {
    const l = lauf;
    if (!l || !l.bestaetigen) return;
    const liste = l.bestaetigen.map(([b, q, e]) => ({ id: b.id, portal: q, datum: S.d.heute, ergebnis: e.vorschlag, verlustHa: e.verlust ?? null, bemerkung: e.text, flaeche: e.flaeche }));
    l.bestaetigen = null; zeigen();
    if (!liste.length) return;
    for (let n = 0; n < liste.length; n += JE_AUFRUF) {
      const r = await api('containerimport_eudr_gegenpruefung', { liste: liste.slice(n, n + JE_AUFRUF) });
      const bisher = n ? `${n} von ${liste.length} Gegenprüfungen eingetragen. ` : '', text = 'Die Vorschläge konnten nicht eingetragen werden';
      if (r.status === 409 && await C.laden(true)) { C.sendungPruefungNeu(); toast(bisher + fehlerText(r, text), true); return; }
      if (!uebernehmen(r, text)) { if (n && r.status !== 401) { C.sendungPruefungNeu(); toast(bisher + fehlerText(r, text), true); } else zeigen(); return; }
    }
    toast(liste.length === 1 ? 'Gegenprüfung eingetragen.' : `${liste.length} Gegenprüfungen eingetragen.`);
    C.sendungPruefungNeu();
  }

  function zelle(l, b, q) {
    if (!offenBei(b, q)) { const st = PRUEFUNG[b.bewertung[QUELLEN[q].thema]]; return `${marke(st[0], st[1])} <small>eingetragen</small>`; }
    const e = ergebnis(l, q, b);
    if (!e) return q === 'whisp' && b.geometrie.type === 'Point' ? '<small>nur ein Punkt – Whisp braucht einen Umriss</small>' : `<small>${q === 'whisp' ? 'nicht abgefragt' : 'wartet …'}</small>`;
    if (e.laeuft) return `<small>läuft${e.prozent ? ` (${e.prozent} %)` : ''} …</small>`;
    if (e.fehlt) return '<small>Daten auf dem Server noch nicht geladen</small>';
    if (e.fehler) return `${marke('nicht möglich', 'warn')} <small>${esc(e.fehler)}</small>`;
    return `${e.vorschlag ? `${befundMarke(e.vorschlag)} <small>Vorschlag</small>` : marke('kein Vorschlag', 'warn')}${e.grund ? ` <small>${esc(e.grund)}</small>` : ''}`;
  }

  function zeigen() {
    const el = $('#sendung-alle'), l = lauf, s = l && C.sendung(l.id);
    if (!el || !s || $('#sendung-inhalt').dataset.id !== l.id) return;
    const bs = farmer(s);
    if (!bs.length) { el.innerHTML = ''; return; }
    const darf = S.d.rechte.bearbeiten, liste = vorschlaege(l, bs), fehlen = bs.filter((b) => whispFehlt(l, b)), fest = l.bestaetigen;
    const laeuft = (q) => bs.some((b) => (ergebnis(l, q, b) || {}).laeuft);
    const stand = bs.map((b) => (ergebnis(l, 'landmark', b) || {}).stand).find(Boolean);
    const lm = bs.filter((b) => offenBei(b, 'landmark')), lmFertig = lm.filter((b) => { const e = ergebnis(l, 'landmark', b); return e && !e.laeuft; }).length;
    el.innerHTML = `<h4 class="ci-alle-titel">Alle Farmer auf einmal</h4>
      <p class="ci-klein ci-leise">LandMark prüft der eigene Server von selbst${lm.length ? ` (${lmFertig} von ${lm.length})` : ''}. Whisp nur auf Knopfdruck – dabei gehen die Umrisse (ohne Namen) an die FAO. Eingetragen wird erst nach Bestätigung; eine Prüfung gilt ${S.d.pruefungMonate} Monate und nur für den geprüften Umriss.</p>
      ${stand && stand.alt ? C.landmarkAltHtml(stand) : ''}
      <table class="ci-alle-tabelle"><thead><tr><th scope="col">Farmer</th><th scope="col">Landrechte (LandMark)</th><th scope="col">Entwaldung (Whisp)</th></tr></thead>
        <tbody>${bs.map((b) => `<tr data-alle="${esc(b.id)}"><td><button type="button" class="ci-link" data-gp-farmer="${esc(b.id)}" title="Darunter einzeln prüfen"><i class="ci-ampel ${b.ampel}" aria-hidden="true"></i>${esc(b.name)}</button></td>
          <td data-titel="LandMark" data-quelle="landmark">${zelle(l, b, 'landmark')}</td><td data-titel="Whisp" data-quelle="whisp">${zelle(l, b, 'whisp')}</td></tr>`).join('')}</tbody></table>
      ${darf ? `<div class="ci-alle-knoepfe">
        ${S.d.rechte.whisp && fehlen.length ? `<button class="ci-knopf klein" type="button" id="alle-whisp"${laeuft('whisp') ? ' disabled' : ''}>${fehlen.length === 1 ? 'Whisp für 1 Farmer starten' : `Whisp für ${fehlen.length} Farmer starten`}</button>` : ''}
        ${liste.length && !fest ? `<button class="ci-knopf klein primaer" type="button" id="alle-nehmen">Alle eindeutigen Vorschläge übernehmen (${liste.length})</button>` : ''}
      </div>
      ${fest ? `<div class="ci-alle-bestaetigen" role="group" aria-label="Übernahme bestätigen"><p><strong>Diese ${fest.length === 1 ? 'Gegenprüfung wird' : `${fest.length} Gegenprüfungen werden`} mit heutigem Datum eingetragen:</strong></p>
        <ul>${fest.map(([b, q, e]) => `<li>${esc(b.name)} · ${QUELLEN[q].name}: ${befundMarke(e.vorschlag)}</li>`).join('')}</ul>
        <button class="ci-knopf klein primaer" type="button" id="alle-ja">Jetzt eintragen</button> <button class="ci-knopf klein" type="button" id="alle-nein">Abbrechen</button></div>` : ''}` : ''}`;
  }

  /* Haken „pruefung“ (gpZeigen): beim Zeigen des Reiters und nach jeder Prüfung. Für einen anderen Container neu beginnen;
     LandMark für Farmer ohne gültige Prüfung und ohne Ergebnis zum heutigen Umriss nachholen. */
  function pruefung(s) {
    if (s.abschluss || !$('#sendung-alle')) return;
    if (!lauf || lauf.id !== s.id) lauf = { id: s.id, landmark: new Map(), whisp: new Map(), bestaetigen: null, abbruch: false };
    const l = lauf, neu = farmer(s).filter((b) => offenBei(b, 'landmark') && !ergebnis(l, 'landmark', b) && !(l.landmark.get(b.id) || {}).laeuft);
    neu.forEach((b) => l.landmark.set(b.id, { flaeche: b.flaecheKennung, laeuft: true }));
    zeigen();
    if (!neu.length) return;
    abarbeiten(neu, GLEICHZEITIG.landmark, () => aktiv(l), (b) => landmarkEiner(l, b)).then(() => {
      neu.filter((b) => (l.landmark.get(b.id) || {}).laeuft).forEach((b) => l.landmark.delete(b.id));   // Fenster zwischendurch zu: beim Zeigen neu
      if (aktiv(l)) pruefung(C.sendung(l.id));   // nachholen, was inzwischen offen ist oder einen anderen Umriss hat
    });
  }

  C.haken.pruefung.push(pruefung);
  document.addEventListener('click', (e) => {
    const t = e.target;
    if (t.closest('#alle-whisp')) { whispAlle(); return; }
    if (t.closest('#alle-nehmen')) {
      const s = C.sendung(lauf.id), liste = s ? vorschlaege(lauf, farmer(s)) : [];
      lauf.bestaetigen = liste.length ? liste : null; zeigen();
      const ja = $('#alle-ja'); if (ja) ja.focus();
      return;
    }
    if (t.closest('#alle-nein')) { lauf.bestaetigen = null; zeigen(); return; }
    if (t.closest('#alle-ja')) alleEintragen();
  });
  // Farmer in der Tabelle gewählt (das Wählen selbst macht containerimport.js und baut dabei den Kasten neu): zur Prüfung darunter
  document.addEventListener('click', (e) => { if (e.target.closest('#sendung-alle [data-gp-farmer]')) requestAnimationFrame(() => { const gp = $('#sendung-gp'); if (gp) gp.scrollIntoView({ block: 'start', behavior: 'smooth' }); }); }, true);
})();
