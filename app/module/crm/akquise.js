/* STAFL-Plattform · CRM · Akquise (Inhaber 03.12.2026)
   Reiter „Akquise“: mögliche Kunden gewinnen – aus dem Pool ziehen, bearbeiten, ins CRM übernehmen. Seit 04.12.2026 (Inhaber)
   das Werkzeug der Geschäftsführung: Reiter nur mit „CRM: Master-Cockpit“ (crm.js blendet ihn sonst aus, der Server prüft
   jede Aktion). Sie gibt Kontakte an Verkäufer („An Verkäufer geben“ im Pool-Fenster und in der Leiste eines Kontakts,
   crm_akquise_zuweisen): die werden sofort Interessenten des Vertreters mit Wiedervorlage heute – im Cockpit des Verkäufers
   unter „Heute dran“ mit dem Kennzeichen „Akquise“ (cockpit.js).
   - Liste „Meine Akquise“ (mit crm.master auch „Team“) nach Dringlichkeit: heute dran (Wiedervorlage fällig oder neu gezogen),
     die nächsten 7 Tage, später; dazu „Kein Interesse“. Zahlen darüber: Pool, gezogen, in Kontakt, Angebot gesendet, übernommen –
     wie im Cockpit beim Öffnen zugeklappt („Kennzahlen“, Inhaber 03.12.2026).
   - Fenster „Aus dem Pool“ (#dlg-akq-pool): Suche auf dem Server (crm_akquise_pool, der Pool kann groß sein), Bereiche
     zum Antippen, PLZ-Anfang, Liste, „nur mit Telefon“; gewählte Kontakte einem Verkäufer zuweisen oder selbst ziehen –
     einzeln (öffnet den Kontakt) oder mehrere auf einmal.
   - „Neu anlegen“ / „Firmendaten bearbeiten“ (#dlg-akq-kontakt; dasselbe Fenster als „Neuer Interessent“ über den Knopf
     „Interessent“ der Kundenliste, crm.js neuerInteressent – für jeden mit „CRM bearbeiten“: legt den Interessenten mit
     Vertreter direkt im CRM an, crm_akquise_save mit „crm“) und „Importieren“ (#dlg-akq-import: Excel, erstes Tabellenblatt
     als Raster an den Server – Spalten erkennen und Doppelte prüfen macht nur der Server; erst Vorschau, dann übernehmen).
   - Ein gezogener Kontakt öffnet sich im Kunden-Pop-up von crm.js (art „akquise“): Notizen, Wiedervorlage, Ansprechpartner
     und Interessen wie bei jedem Kunden. Diese Datei liefert dafür die Leiste über der Übersicht (Stand, „Ins CRM übernehmen“,
     „Kein Interesse“, „Zurück in den Pool“).
   Die Kontakte stehen in der Datenhaltung von crm.js (CK.ersetze, CK.alle – art „akquise“), hier nichts doppelt. Rechte prüft der Server
   (app/api/module/crm/akquise.php). Wird von crm.js aufgerufen (window.STAFL_CRM_AKQUISE) mit dessen Hilfsfunktionen (CK). */
'use strict';
(() => {
  const SPAETER_AB = 7;          // Wiedervorlage in mehr als so vielen Tagen: Abschnitt „Später“
  const ZIEHEN_MAX = 25;         // wie der Server (AKQ_ZIEHEN_MAX)
  const IMPORT_ZEILEN = 5000, IMPORT_SPALTEN = 30;
  const FELDER = ['firma', 'ansprechpartner', 'strasse', 'plz', 'ort', 'land', 'telefon', 'email', 'website', 'hinweis'];
  const STUFEN = { neu: ['Neu gezogen', 'info'], kontakt: ['In Kontakt', 'warn'], angebot: ['Angebot gesendet', 'ok'] };
  const GRUPPEN = [['heute', 'Heute dran'], ['woche', 'In den nächsten 7 Tagen'], ['spaeter', 'Später und ohne Termin']];
  const IMPORT_ART = { neu: ['neu', 'ok'], doppelt: ['doppelt in der Datei', ''], vorhanden: ['schon in der Akquise', ''], kunde: ['schon Kunde oder Interessent', 'warn'], fehler: ['ohne Firma', 'fehler'] };
  const SU = window.STAFL_SUCHE;
  const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
  const zahlDe = (n) => Number(n || 0).toLocaleString('de-DE');
  let C = null, esc = null;
  /* d: Antwort von crm_akquise (ich, master, importieren, pool, uebernommen) – die Kontakte selbst hält crm.js */
  const A = { d: null, laedt: null, fehler: '', ansicht: 'meine', q: '', bereich: '', stufe: '', spaeter: false, kpis: false };
  const P = { q: '', bereich: '', plz: '', quelle: '', tel: false, wahl: new Map(), nr: 0, d: null, laeuft: false, vt: '' };   // Fenster „Aus dem Pool“ (wahl: Schlüssel → gewählte Zeile, vt: Verkäufer)
  let imp = null;   // Import: { grid, vorschau }

  function mit(CK) { C = CK; esc = CK.esc; }
  /* Auswahl der Verkäufer (Vertreter der Verwaltung) */
  const vertreterOpts = (wahl, leer) => `<option value="">${esc(leer)}</option>` + C.daten().vertreter.map((v) => `<option value="${esc(v.nr)}"${v.nr === wahl ? ' selected' : ''}>${esc(v.nr + ' – ' + v.name)}</option>`).join('');
  const vertreterName = (nr) => (C.daten().vertreter.find((v) => v.nr === nr) || { name: nr }).name;
  const kontakte = () => [...C.alle()].filter((k) => k.art === 'akquise');
  function laden() {
    A.laedt = A.laedt || C.api('crm_akquise').then((r) => {
      if (r.status !== 200 || !r.data.ok) { A.laedt = null; A.fehler = C.fehlerText(r, 'Die Akquise konnte nicht geladen werden'); return; }
      for (const k of kontakte()) C.vergessen(k.key);   // neu geladen: was inzwischen weg ist (übernommen, zurück im Pool), verschwindet
      A.d = r.data; A.fehler = '';
      r.data.kontakte.forEach(C.ersetze);
      zahl();
    });
    return A.laedt;
  }
  /* Der Server kennt den Kontakt nicht mehr (ein Kollege mit Master-Recht hat ihn zurückgelegt oder übernommen): neu laden */
  function veraltet() {
    A.d = A.laedt = null;
    if ($('#dlg-kunde').open) $('#dlg-kunde').close();   // zeichnet neu – und lädt dabei
    else C.neuZeichnen();
    C.toast('Den Kontakt gibt es in der Akquise nicht mehr – die Liste ist neu geladen.', true);
  }
  const mein = (k) => k.akquise.von === A.d.ich;
  const eigen = (k) => C.darf() && !!A.d && (mein(k) || A.d.master);   // Stand ändern: wer gezogen hat oder crm.master
  /* Dringlichkeit eines offenen Kontakts: Wiedervorlage fällig oder noch nie angesprochen → heute */
  function gruppeVon(k) {
    if (!k.crm.wiedervorlage) return k.akquise.stufe === 'neu' ? 'heute' : 'spaeter';
    const t = C.tageBis(k.crm.wiedervorlage);
    return t <= 0 ? 'heute' : t <= SPAETER_AB ? 'woche' : 'spaeter';
  }
  /* Zahl am Reiter: eigene Kontakte, die heute dran sind */
  function zahl() {
    const z = $('#crm-akq-zahl'); if (!z || !A.d) return;
    const n = kontakte().filter((k) => k.akquise.stand === 'offen' && mein(k) && gruppeVon(k) === 'heute').length;
    z.hidden = !n; z.textContent = n || '';
  }
  function suchText(k) {
    if (!k._akq) k._akq = SU.heu(k.firma, k.plz, k.ort, k.ansprechpartner, k.telefon, k.email, k.hinweis, k.akquise.bereich, k.akquise.quelle, k.akquise.vonName, k.crm.naechsterSchritt,
      k.crm.kontakte.flatMap((p) => [p.name, p.funktion, p.telefon, p.telefon2, p.email]), k.crm.interessen.flatMap((x) => [...x.b, x.t]));
    return k._akq;
  }

  /* ---------- Reiter ---------- */
  function zeile(k) {
    const a = k.akquise, [stufe, cls] = STUFEN[a.stufe] || STUFEN.neu;
    const t = k.crm.wiedervorlage ? C.tageBis(k.crm.wiedervorlage) : null;
    const wann = t === null ? '' : `<div class="${t < 0 ? 'crm-ueber' : 'gedaempft'}">${t === 0 ? 'heute' : t === 1 ? 'morgen' : t < 0 ? 'überfällig seit ' + C.de(k.crm.wiedervorlage) : C.de(k.crm.wiedervorlage)}</div>`;
    const schritt = k.crm.naechsterSchritt ? `<b>${esc(k.crm.naechsterSchritt)}</b>${wann}`
      : a.stand === 'offen' && a.stufe === 'neu' ? `<b>Erstkontakt</b>${wann || '<div class="gedaempft">noch offen</div>'}` : wann || '<span class="gedaempft">kein Termin</span>';
    const tel = C.anrufNummern(k)[0], mail = C.mailAdressen(k)[0];
    const wo = [k.ort, a.bereich !== 'Nicht zugeordnet' ? a.bereich : '', mein(k) ? '' : a.vonName].filter(Boolean).join(' · ');
    return `<tr>
      <td class="kunde">${C.firmaKnopf(k)}<div class="gedaempft">${esc(wo || 'Ort fehlt')}</div></td>
      <td class="int" data-label="Interessiert sich für">${window.STAFL_CRM_INTERESSEN.pillen(k, C) || '<span class="gedaempft">Noch nichts eingetragen</span>'}</td>
      <td data-label="Stand">${a.stand === 'kein' ? `<span class="crm-pille">Kein Interesse</span>${a.grund ? `<div class="gedaempft">${esc(a.grund)}</div>` : ''}` : `<span class="crm-pille ${cls}">${stufe}</span>`}</td>
      <td class="nw" data-label="Letzter Kontakt">${k.crm.letzterKontakt ? C.de(k.crm.letzterKontakt) : '<span class="gedaempft">—</span>'}</td>
      <td class="schritt" data-label="Nächster Schritt">${schritt}</td>
      <td class="wege">${tel ? `<a class="crm-rund klein" href="tel:${esc(C.telZiffern(tel.nr))}" title="${esc(tel.wer + ': ' + tel.nr)}" aria-label="${esc(k.firma)} anrufen">${C.icon('phone')}</a>` : ''}${
        mail ? `<a class="crm-rund klein" href="mailto:${esc(mail.mail)}" title="${esc(mail.wer + ': ' + mail.mail)}" aria-label="E-Mail an ${esc(k.firma)}">${C.icon('mail')}</a>` : ''}</td>
    </tr>`;
  }
  /* Was der Reiter zeigt: Kontakte der Ansicht (basis = offene der Ansicht für die Zahlen), gefiltert und nach Wiedervorlage geordnet */
  function sicht() {
    const alle = kontakte(), offen = alle.filter((k) => k.akquise.stand === 'offen'), kein = alle.filter((k) => k.akquise.stand === 'kein');
    if (A.ansicht === 'team' && !A.d.master) A.ansicht = 'meine';
    const basis = A.ansicht === 'team' ? offen : offen.filter(mein), gezeigt = A.ansicht === 'kein' ? kein : basis;
    const q = SU.woerter(A.q);
    const liste = gezeigt.filter((k) => (!A.bereich || k.akquise.bereich === A.bereich) && (!A.stufe || A.ansicht === 'kein' || k.akquise.stufe === A.stufe) && SU.passt(q, suchText(k)))
      .sort((x, y) => (x.crm.wiedervorlage || '9').localeCompare(y.crm.wiedervorlage || '9') || x.firma.localeCompare(y.firma, 'de'));
    return { offen, kein, basis, gezeigt, liste, filter: q.length > 0 || !!A.bereich || !!A.stufe };
  }
  function zeichne(host, CK) {
    mit(CK);
    if (!A.d) {
      host.innerHTML = `<div class="crm-titel"><h1>Akquise</h1></div>${A.fehler ? `<p class="crm-fehler">${esc(A.fehler)}</p><p><button type="button" class="btn" data-akq-neu-laden>Erneut laden</button></p>` : '<p class="crm-leer">Wird geladen …</p>'}`;
      if (!A.fehler) laden().then(() => { if (!host.hidden) zeichne(host, CK); });
      return;
    }
    zahl();
    const b = C.darf(), { offen, kein, basis, gezeigt, liste, filter } = sicht(), team = A.ansicht === 'team';
    const stufeN = (s) => basis.filter((k) => k.akquise.stufe === s).length;
    const ueb = team ? A.d.uebernommen.alle : A.d.uebernommen.meine;
    const monat = new Date(C.heute() + 'T12:00:00').toLocaleDateString('de-DE', { month: 'long' });
    const wert = (titel, n, klein, cls = '') => `<div class="crm-wert crm-glas ${cls}"><span>${titel}</span><b>${zahlDe(n)}</b><small>${klein}</small></div>`;
    const seg = (id, name, n) => `<button type="button" data-akq-ansicht="${id}" aria-pressed="${A.ansicht === id}">${name} · ${zahlDe(n)}</button>`;
    let zeilen;
    if (A.ansicht === 'kein') zeilen = liste.length ? `<tbody>${liste.map(zeile).join('')}</tbody>` : '';
    else {
      const nachGruppe = { heute: [], woche: [], spaeter: [] };
      for (const k of liste) nachGruppe[gruppeVon(k)].push(k);
      const vorn = nachGruppe.heute.length + nachGruppe.woche.length;
      zeilen = GRUPPEN.map(([id, name]) => {
        const l = nachGruppe[id];
        if (!l.length) return '';
        const zu = id === 'spaeter' && !A.spaeter && !filter && vorn > 0;   // „Später“ erst auf Klick – außer es gibt nichts Dringenderes
        return `<tbody><tr class="crm-akq-gruppe"><th colspan="6" scope="rowgroup">${zu ? `<button type="button" class="crm-link" data-akq-spaeter>${name} · ${l.length} anzeigen</button>` : `${name} <b>${l.length}</b>`}</th></tr>${zu ? '' : l.map(zeile).join('')}</tbody>`;
      }).join('');
    }
    const leer = gezeigt.length ? 'Kein Kontakt passt zu Suche und Auswahl.'
      : A.ansicht === 'kein' ? 'Kein Kontakt mit „kein Interesse“.'
      : A.d.pool ? `Noch kein Kontakt gezogen – im Pool warten ${zahlDe(A.d.pool)}.` : 'Der Pool ist leer – eine Liste importieren oder einen Kontakt von Hand anlegen.';
    const fokus = document.activeElement && document.activeElement.id === 'akq-suche' ? document.activeElement.selectionStart : null;
    host.innerHTML = `
      <div class="crm-titel"><h1>Akquise</h1><p>Mögliche Kunden gewinnen: aus dem Pool an Verkäufer geben oder selbst ziehen, bearbeiten, ins CRM übernehmen.</p>
        ${b ? `<div class="crm-akq-knoepfe">${A.d.importieren ? `<button type="button" class="btn" data-akq-import>${C.icon('upload')}Importieren</button>` : ''}
          <button type="button" class="btn" data-akq-neu>${C.icon('plus')}Neu anlegen</button>
          <button type="button" class="btn primary" data-akq-pool-oeffnen>${C.icon('search')}Aus dem Pool</button></div>` : ''}</div>
      <details class="crm-akq-klappe"${A.kpis ? ' open' : ''}><summary class="crm-link">${C.icon('back')}Kennzahlen</summary><div class="crm-kpis crm-akq-kpis">
        ${wert('Pool', A.d.pool, 'noch niemandem zugeordnet')}
        ${wert(team ? 'Team in der Akquise' : 'Meine Akquise', basis.length, team ? 'von allen gezogen' : 'von mir gezogen', 'akzent')}
        ${wert('In Kontakt', stufeN('kontakt'), 'mindestens eine Notiz')}
        ${wert('Angebot gesendet', stufeN('angebot'), 'per E-Mail oder Notiz „Angebot“')}
        ${wert('Ins CRM übernommen', ueb, 'im ' + monat)}
      </div></details>
      <div class="crm-leiste">
        <div class="crm-seg" role="group" aria-label="Ansicht">${seg('meine', 'Meine Akquise', offen.filter(mein).length)}${A.d.master ? seg('team', 'Team', offen.length) : ''}${seg('kein', 'Kein Interesse', kein.length)}</div>
        <label class="crm-suche"><span class="sr-only">Suchen</span>${C.icon('search')}<input type="search" id="akq-suche" value="${esc(A.q)}" placeholder="Firma, Ort, Ansprechpartner, Interesse …"></label>
        <select id="akq-bereich" aria-label="Bereich">${C.opts(C.daten().segmente, A.bereich, 'Bereich')}</select>
        ${A.ansicht === 'kein' ? '' : `<select id="akq-stufe" aria-label="Stand"><option value="">Stand</option>${Object.entries(STUFEN).map(([id, [name]]) => `<option value="${id}"${A.stufe === id ? ' selected' : ''}>${name}</option>`).join('')}</select>`}
      </div>
      <div class="crm-tabelle-rahmen crm-glas crm-karten-rahmen"><table class="crm-tabelle crm-karten crm-akq-tabelle" id="akq-tabelle">
        <thead><tr><th>Kontakt</th><th>Interessiert sich für</th><th>Stand</th><th>Letzter Kontakt</th><th>Nächster Schritt</th><th><span class="sr-only">Anrufen und E-Mail</span></th></tr></thead>
        ${zeilen || `<tbody><tr><td colspan="6" class="crm-leer">${esc(leer)}</td></tr></tbody>`}</table></div>`;
    if (fokus !== null) { const i = $('#akq-suche'); i.focus(); i.setSelectionRange(fokus, fokus); }
  }
  const neuZeichnen = () => { zahl(); C.neuZeichnen(); };

  /* Frühere Runden in der Akquise als Text („kein Interesse: zu klein (03.12.2026, Vera Vertrieb)“) – Leiste und Kundenblatt */
  const vorgeschichte = (hist, CK) => hist.map((h) => CK.esc(`${h.was} (${[CK.de(h.am), h.wer].filter(Boolean).join(', ')})`)).join(' · ');

  /* Standorte eines zusammengefassten Kontakts (Leiste und Kundenblatt): aufklappbare Liste mit Anschrift und Telefon */
  const standorte = (liste, CK) => (liste.length ? `<details class="crm-akq-standorte"><summary>${liste.length} ${liste.length === 1 ? 'weiterer Standort' : 'weitere Standorte'}</summary><ul>${
    liste.map((s) => `<li><b>${CK.esc(s.firma)}</b> ${CK.esc([s.strasse, [s.plz, s.ort].filter(Boolean).join(' '), s.ansprechpartner].filter(Boolean).join(' · '))}${
      s.telefon ? ` · <a href="tel:${CK.esc(CK.telZiffern(s.telefon))}">${CK.esc(s.telefon)}</a>` : ''}${s.email ? ` · <a href="mailto:${CK.esc(s.email)}">${CK.esc(s.email)}</a>` : ''}${s.hinweis ? ` · ${CK.esc(s.hinweis)}` : ''}</li>`).join('')}</ul></details>` : '');

  /* ---------- Leiste über der Übersicht eines Kontakts (Kunden-Pop-up) ---------- */
  function leiste(k, CK) {
    mit(CK);
    const a = k.akquise, darf = eigen(k), i = { neu: 0, kontakt: 1, angebot: 2 }[a.stufe] ?? 0;
    const schritte = ['Gezogen', 'In Kontakt', 'Angebot gesendet', 'Ins CRM übernommen'].map((t, j) => `<li class="${j < i ? 'fertig' : ''}"${j === i ? ' aria-current="step"' : ''}>
      <span class="nr" aria-hidden="true">${j < i ? C.icon('haken') : j + 1}</span><span>${t}${j === 0 && a.gezogenAm ? `<small>${C.de(a.gezogenAm)}</small>` : ''}</span></li>`).join('');
    const vorher = a.hist.length ? `<p class="crm-klein">Vorher in der Akquise: ${vorgeschichte(a.hist, CK)}</p>` : '';
    // öffnet das Fenster „Angebot senden“ (senden.js, data-senden) mit dem Wochenangebot vorgewählt
    const angebot = window.STAFL_CRM_SENDEN && window.STAFL_CRM_SENDEN.kannLink(k, C) ? `<button type="button" class="btn" data-senden="link">${C.icon('senden')}Angebot senden</button>` : '';
    const knoepfe = !darf ? '' : a.stand === 'kein'
      ? '<button type="button" class="btn primary" data-akq-offen>Wieder aufnehmen</button><button type="button" class="btn" data-akq-zurueck>Zurück in den Pool</button>'
      : `<button type="button" class="btn primary" data-akq-uebernehmen>Ins CRM übernehmen</button>${angebot}<button type="button" class="btn" data-akq-kein>Kein Interesse</button><button type="button" class="btn" data-akq-zurueck>Zurück in den Pool</button>`;
    // An Verkäufer geben (Inhaber 04.12.2026): wird Interessent des gewählten Vertreters, mit Wiedervorlage heute
    const geben = darf ? `<div class="crm-akq-zuweisen"><label>An Verkäufer geben<select id="akq-an">${vertreterOpts(P.vt, '— Verkäufer wählen —')}</select></label>
      <button type="button" class="btn" data-akq-an>Zuweisen</button></div>` : '';
    return `<section class="crm-akq-leiste" id="akq-leiste" aria-label="Akquise">
      ${a.stand === 'kein' ? `<p class="crm-akq-kein"><b>Kein Interesse</b>${a.grund ? ' · ' + esc(a.grund) : ''}</p>` : `<ol class="crm-akq-schritte" aria-label="Stand in der Akquise">${schritte}</ol>`}
      ${knoepfe ? `<div class="crm-knoepfe">${knoepfe}</div>` : ''}${geben}
      <div class="crm-akq-grund" hidden><label>Grund (freiwillig)<input type="text" id="akq-grund" maxlength="160" autocomplete="off" placeholder="z. B. fester Lieferant, zu klein, kein Bedarf"></label><button type="button" class="btn primary" data-akq-kein-ok>Ablegen</button></div>
      ${a.stand === 'offen' && darf ? '<p class="crm-klein">„Ins CRM übernehmen“ macht aus dem Kontakt einen Interessenten unter „Kunden“ – Notizen, Ansprechpartner und Interessen bleiben.</p>' : ''}${vorher}${standorte(a.standorte, CK)}
    </section>`;
  }
  /* Zweiter Klick bestätigt (wie „Entfernen“ beim Ansprechpartner) */
  function sicher(kn, frage, e) { if (kn.dataset.sicher) return e.detail < 2; kn.dataset.sicher = '1'; kn.textContent = frage; return false; }
  async function standSetzen(key, stand, grund = '') {
    const r = await C.api('crm_akquise_stand', { id: key, stand, grund });
    if (r.status === 404) { veraltet(); return; }
    if (r.status !== 200) { C.toast(C.fehlerText(r, 'Speichern fehlgeschlagen'), true); return; }
    if (stand === 'pool') {
      A.d.pool++; C.vergessen(key);
      $('#dlg-kunde').close();   // zeichnet die Liste neu
      C.toast('Zurück im Pool.');
      return;
    }
    C.ersetze(r.data.kontakt);
    C.toast(stand === 'kein' ? 'Als „kein Interesse“ abgelegt.' : 'Wieder aufgenommen.');
    C.oeffne(key);
  }
  async function uebernehmen(key) {
    const k = C.kunde(key), meiner = !!k && mein(k);
    const r = await C.api('crm_akquise_uebernehmen', { id: key });
    if (r.status === 404) { veraltet(); return; }
    if (r.status !== 200) { C.toast(C.fehlerText(r, 'Übernehmen fehlgeschlagen'), true); return; }
    if (meiner) A.d.uebernommen.meine++;
    if ('alle' in A.d.uebernommen) A.d.uebernommen.alle++;
    C.ersetze(r.data.kunde);   // jetzt Interessent: steht in der Kundenliste
    C.toast('Ins CRM übernommen – steht jetzt als Interessent unter „Kunden“.');
    C.oeffne(key);
  }
  /* An Verkäufer geben: die Kontakte werden Interessenten des Vertreters (Antwort: ihre Einträge der Kundenliste) – aus dem
     Pool-Fenster (mehrere) oder aus der Leiste eines Kontakts (einer, danach als Interessent geöffnet) */
  async function zuweisen(ids, vt, ausLeiste) {
    if (!vt) { (ausLeiste ? (t) => C.toast(t, true) : poolMeldung)('Bitte zuerst den Verkäufer wählen.'); return; }
    if (P.laeuft) return;
    P.laeuft = true; if (!ausLeiste) poolMeldung('');
    const r = await C.api('crm_akquise_zuweisen', { ids, vertreter: vt });
    P.laeuft = false;
    if (r.status === 409 && !ausLeiste) { poolMeldung(C.fehlerText(r, 'Ein Kontakt ist nicht mehr im Pool.')); P.wahl.clear(); poolSuchen(); poolFuss(); return; }
    if (r.status === 409 || r.status === 404) { veraltet(); return; }
    if (r.status !== 200) { const t = C.fehlerText(r, 'Zuweisen fehlgeschlagen'); if (ausLeiste) C.toast(t, true); else poolMeldung(t); return; }
    P.vt = vt;
    const n = r.data.kunden.length, ausPool = ids.filter((id) => P.wahl.has(id)).length;
    r.data.kunden.forEach(C.ersetze);   // jetzt Interessenten: stehen in der Kundenliste und im Cockpit des Verkäufers
    if (A.d) { A.d.pool = Math.max(0, A.d.pool - ausPool); if ('alle' in A.d.uebernommen) A.d.uebernommen.alle += n; }
    for (const id of ids) P.wahl.delete(id);
    C.toast(`${n === 1 ? 'Kontakt' : n + ' Kontakte'} an ${vertreterName(vt)} gegeben – im Cockpit unter „Heute dran“.`);
    if (ausLeiste) { C.oeffne(ids[0]); return; }
    $('#dlg-akq-pool').close();
    neuZeichnen();
  }

  /* ---------- Fenster „Aus dem Pool“ (zuweisen oder ziehen) ---------- */
  function poolMeldung(t) { const m = $('#akq-pool-meldung'); m.textContent = t; m.className = 'crm-meldung' + (t ? ' fehler' : ''); }
  /* Fuß des Fensters nach der Auswahl: „Ziehen“ und – mit „Master-Cockpit“, wie der Import – die Pflege des Pools: ab einem
     gewählten Kontakt löschen, ab zwei zusammenfassen */
  function poolFuss() {
    const n = P.wahl.size, kn = $('#akq-pool-ziehen'), zu = $('#akq-pool-zuweisen');
    kn.disabled = !n; kn.textContent = n ? `${n} ${n === 1 ? 'Kontakt' : 'Kontakte'} ziehen` : 'Ziehen';
    zu.disabled = !n || !P.vt; zu.textContent = n ? `${n} ${n === 1 ? 'Kontakt' : 'Kontakte'} zuweisen` : 'Zuweisen';
    $('#akq-pool-pflege').hidden = !n || !A.d.importieren;
    $('#akq-pool-haupt-zeile').hidden = $('#akq-pool-zusammen').hidden = n < 2;
    const haupt = $('#akq-pool-haupt').value;
    $('#akq-pool-haupt').innerHTML = [...P.wahl].map(([id, z]) => `<option value="${esc(id)}"${id === haupt ? ' selected' : ''}>${esc([z.firma, [z.plz, z.ort].filter(Boolean).join(' ')].filter(Boolean).join(' · '))}</option>`).join('');
    for (const [id, text] of [['#akq-pool-zusammen', 'Zusammenfassen'], ['#akq-pool-weg', 'Löschen']]) { delete $(id).dataset.sicher; $(id).textContent = text; }   // geänderte Auswahl: neu bestätigen
  }
  /* Gewählte Kontakte zusammenfassen bzw. löschen – zweiter Klick bestätigt; danach die Liste neu */
  async function poolPflegen(kn, aktion, e) {
    const n = P.wahl.size, ids = [...P.wahl.keys()], haupt = $('#akq-pool-haupt').value;
    if (P.laeuft || !sicher(kn, aktion === 'loeschen' ? `${n} ${n === 1 ? 'Kontakt' : 'Kontakte'} endgültig löschen?` : `${n} Kontakte zu einem zusammenfassen?`, e)) return;
    poolMeldung(''); P.laeuft = true;
    const r = await C.api('crm_akquise_' + aktion, aktion === 'loeschen' ? { ids } : { ids, haupt });
    P.laeuft = false;
    if (r.status === 200) C.toast(aktion === 'loeschen' ? `${n} ${n === 1 ? 'Kontakt' : 'Kontakte'} aus dem Pool gelöscht.` : `${n} Kontakte zusammengefasst – es bleibt „${P.wahl.get(haupt).firma}“.`);
    else poolMeldung(C.fehlerText(r, 'Das hat nicht geklappt'));
    if (r.status === 200 || r.status === 409) { P.wahl.clear(); poolSuchen(); }   // 409: ein Kontakt ist nicht mehr im Pool
    poolFuss();
  }
  function poolOeffnen() {
    Object.assign(P, { q: '', bereich: '', plz: '', quelle: '', tel: false, kunde: false, d: null }); P.wahl.clear();
    $('#akq-pool-q').value = ''; $('#akq-pool-plz').value = ''; $('#akq-pool-tel').checked = $('#akq-pool-kunde').checked = false;
    $('#akq-pool-kunde-zeile').hidden = !A.d.importieren;   // Pflege des Pools, wie Zusammenfassen und Löschen
    $('#akq-pool-vertreter').innerHTML = vertreterOpts(P.vt, '— Verkäufer wählen —');
    $('#akq-pool-liste').innerHTML = '<p class="crm-leer">Wird geladen …</p>';
    poolMeldung(''); poolFuss();
    $('#dlg-akq-pool').showModal();
    $('#akq-pool-q').focus();
    poolSuchen();
  }
  async function poolSuchen() {
    const nr = ++P.nr;
    const r = await C.api('crm_akquise_pool', { q: P.q, bereich: P.bereich, plz: P.plz, quelle: P.quelle, tel: P.tel, kunde: P.kunde });
    if (nr !== P.nr) return;   // eine neuere Suche läuft schon
    if (r.status !== 200) { $('#akq-pool-liste').innerHTML = `<p class="crm-leer">${esc(C.fehlerText(r, 'Die Suche ist fehlgeschlagen'))}</p>`; return; }
    P.d = r.data; A.d.pool = r.data.pool;
    poolZeichnen();
  }
  function poolZeichnen() {
    const d = P.d, b = C.darf(), chip = document.activeElement && document.activeElement.closest('[data-akq-pb]');
    $('#akq-pool-sub').textContent = d.pool ? `${zahlDe(d.pool)} mögliche Kunden, noch niemandem zugeordnet.` : 'Der Pool ist leer.';
    const summe = Object.values(d.bereiche).reduce((x, y) => x + y, 0);
    $('#akq-pool-bereiche').innerHTML = `<button type="button" data-akq-pb="" aria-pressed="${!P.bereich}">Alle <b>${zahlDe(summe)}</b></button>`
      + C.daten().segmente.filter((s) => d.bereiche[s] || s === P.bereich).map((s) => `<button type="button" data-akq-pb="${esc(s)}" aria-pressed="${P.bereich === s}">${esc(s)} <b>${zahlDe(d.bereiche[s] || 0)}</b></button>`).join('');
    if (chip) $$('#akq-pool-bereiche [data-akq-pb]').find((x) => x.dataset.akqPb === P.bereich)?.focus();   // Tastatur: der gewählte Bereich behält den Fokus
    $('#akq-pool-quelle').innerHTML = '<option value="">Alle Listen</option>' + Object.entries(d.quellen).map(([n, z]) => `<option value="${esc(n)}"${n === P.quelle ? ' selected' : ''}>${esc(n)} (${zahlDe(z)})</option>`).join('');
    $('#akq-pool-treffer').textContent = `${zahlDe(d.treffer)} Treffer${d.treffer > d.zeilen.length ? ` · die ersten ${d.zeilen.length}` : ''}`;
    $('#akq-pool-alle').hidden = !P.kunde || !d.zeilen.length;
    $('#akq-pool-liste').innerHTML = d.zeilen.map((z) => {
      const vorher = z.kunde ? `Schon Kunde: ${z.kunde.firma} (${z.kunde.grund})` : z.vorher ? `War schon in der Akquise: ${z.vorher.was} (${C.de(z.vorher.am)})` : z.quelle;
      return `<div class="crm-akq-pz">${b ? `<input type="checkbox" id="pz-${esc(z.id)}" data-akq-wahl="${esc(z.id)}"${P.wahl.has(z.id) ? ' checked' : ''}>` : ''}
        <label for="pz-${esc(z.id)}"><b>${esc(z.firma)}</b><small>${esc([[z.plz, z.ort].filter(Boolean).join(' '), z.bereich !== 'Nicht zugeordnet' ? z.bereich : '', z.telefon, z.standorteZahl ? `${z.standorteZahl} ${z.standorteZahl === 1 ? 'weiterer Standort' : 'weitere Standorte'}` : ''].filter(Boolean).join(' · ') || 'ohne Anschrift')}</small></label>
        <span class="neben${z.vorher || z.kunde ? ' vorher' : ''}">${esc(vorher)}</span>
        ${b ? `<button type="button" class="btn" data-akq-zieh="${esc(z.id)}" aria-label="${esc(z.firma)} ziehen">Ziehen</button>` : ''}</div>`;
    }).join('') || `<p class="crm-leer">${P.kunde ? 'Kein Kontakt im Pool ist schon Kunde oder Interessent.' : d.pool ? 'Kein Kontakt im Pool passt zu Suche und Auswahl.' : 'Im Pool ist noch kein Kontakt – eine Liste importieren oder Kontakte von Hand anlegen.'}</p>`;
    if (b) $('#akq-pool-liste').insertAdjacentHTML('beforeend', '<p class="crm-klein crm-akq-nicht-dabei">Nicht dabei? <button type="button" class="crm-link" data-akq-neu>Neu anlegen</button></p>');
  }
  async function ziehen(ids, oeffnen) {
    if (P.laeuft) return;   // zweiter Klick, solange der erste läuft
    poolMeldung(''); P.laeuft = true;
    const r = await C.api('crm_akquise_ziehen', { ids });
    P.laeuft = false;
    if (r.status !== 200) { poolMeldung(C.fehlerText(r, 'Ziehen fehlgeschlagen')); return; }
    const neu = r.data.kontakte;
    neu.forEach(C.ersetze);
    for (const id of ids) P.wahl.delete(id);
    if (r.data.vergeben.length || !neu.length) {   // inzwischen von jemand anderem gezogen (oder nicht mehr im Pool): Fenster bleibt offen, Liste neu
      poolMeldung(r.data.vergeben.length ? `Inzwischen von jemand anderem gezogen: ${r.data.vergeben.join(', ')}.` : 'Diese Kontakte sind nicht mehr im Pool.');
      poolFuss(); poolSuchen(); neuZeichnen();
      return;
    }
    A.d.pool = Math.max(0, A.d.pool - neu.length);
    $('#dlg-akq-pool').close();
    A.ansicht = 'meine';
    neuZeichnen();
    C.toast(neu.length === 1 ? 'Kontakt gezogen.' : `${neu.length} Kontakte gezogen.`);
    if (oeffnen && neu[0]) C.oeffne(neu[0].key);
  }

  /* ---------- Fenster „Neuer Kontakt“ / „Firmendaten bearbeiten“ ----------
     ausKunden: geöffnet mit dem Knopf „Interessent“ der Kundenliste bzw. „#kunden/neu“ – Titel „Neuer Interessent“ mit der
     Wahl des Vertreters (Vorgabe: der eigene); seit 04.12.2026 (Inhaber) kommt er direkt als Interessent ins CRM und öffnet sich */
  const stand = (k) => ({ ...Object.fromEntries(FELDER.map((f) => [f, k[f]])), bereich: k.akquise.bereich });
  let vorher = null;   // Angaben beim Öffnen: der Server erkennt daran, dass inzwischen jemand anderes gespeichert hat
  function kontaktDialog(k = null, ausKunden = false) {
    const d = $('#dlg-akq-kontakt');
    vorher = k && stand(k);
    d.dataset.id = k ? k.key : '';
    d.dataset.herkunft = !k && ausKunden ? 'kunden' : '';
    $('#akq-kontakt-titel').textContent = k ? 'Firmendaten bearbeiten' : ausKunden ? 'Neuer Interessent' : 'Neuer Kontakt';
    $('#aq-kunden-hinweis').hidden = !d.dataset.herkunft;
    for (const f of FELDER) $('#aq-' + f).value = k ? k[f] : '';
    $('#aq-bereich').innerHTML = C.opts(C.daten().segmente, k ? k.akquise.bereich : 'Nicht zugeordnet', null);
    $('#aq-pool-zeile').hidden = !!k || !!d.dataset.herkunft; $('#aq-pool').checked = false;
    $('#aq-vertreter-zeile').hidden = !d.dataset.herkunft;
    if (d.dataset.herkunft) $('#aq-vertreter').innerHTML = vertreterOpts(C.daten().ich || '', '— kein Vertreter —');
    doppeltZurueck();
    if ($('#dlg-akq-pool').open) $('#dlg-akq-pool').close();
    d.showModal();
    $('#aq-firma').focus();
  }
  /* Hinweis „gibt es schon“ zurücknehmen (Fenster geöffnet, Firma oder PLZ geändert): der Server prüft beim Speichern neu */
  function doppeltZurueck() {
    const d = $('#dlg-akq-kontakt'), m = $('#akq-meldung');
    delete d.dataset.trotzdem; m.textContent = ''; m.className = 'crm-meldung';
    $('#aq-speichern').textContent = 'Speichern';
  }
  async function kontaktSpeichern() {
    const d = $('#dlg-akq-kontakt'), id = d.dataset.id || '', m = $('#akq-meldung');
    const insCrm = !id && d.dataset.herkunft === 'kunden';
    const b = { id, bereich: $('#aq-bereich').value, pool: !id && !insCrm && $('#aq-pool').checked, trotzdem: !!d.dataset.trotzdem, ...(insCrm ? { crm: true, vertreter: $('#aq-vertreter').value } : {}) };
    for (const f of FELDER) b[f] = $('#aq-' + f).value;
    if (id) b.vorher = vorher;
    $('#aq-speichern').disabled = true;
    const r = await C.api('crm_akquise_save', b);
    $('#aq-speichern').disabled = false;
    if (r.status === 409 && r.data.code === 'doppelt') {   // die Firma gibt es schon: Hinweis, der nächste Klick legt sie trotzdem an
      d.dataset.trotzdem = '1'; m.className = 'crm-meldung fehler'; m.textContent = r.data.error + ' Wenn es eine andere Firma ist: „Trotzdem anlegen“.';
      $('#aq-speichern').textContent = 'Trotzdem anlegen';
      return;
    }
    if (r.status === 409 && r.data.kontakt) {   // fremde Änderungen ins Formular, eigene Eingaben bleiben stehen
      C.ersetze(r.data.kontakt);
      const neu = stand(r.data.kontakt);
      for (const f of [...FELDER, 'bereich']) if (b[f] === vorher[f]) $('#aq-' + f).value = neu[f];
      vorher = neu;
    }
    if (r.status !== 200) { m.className = 'crm-meldung fehler'; m.textContent = C.fehlerText(r, 'Speichern fehlgeschlagen'); return; }
    d.close();
    if (insCrm) {   // gleich Interessent im CRM: steht in der Kundenliste, öffnet sich
      C.ersetze(r.data.kunde);
      C.toast('Interessent angelegt.');
      C.neuZeichnen();
      C.oeffne(r.data.kunde.key);
      return;
    }
    if (r.data.pool) { if (A.d) A.d.pool++; C.toast('Kontakt in den Pool gelegt.'); neuZeichnen(); return; }
    C.ersetze(r.data.kontakt);
    C.toast(id ? 'Firmendaten gespeichert.' : 'Kontakt angelegt.');
    if (!id) A.ansicht = 'meine';
    neuZeichnen();
    C.oeffne(r.data.kontakt.key, id ? 'kundenblatt' : undefined);
  }

  /* ---------- Fenster „Liste in den Pool importieren“ ---------- */
  function impMeldung(t, art = 'fehler') { const m = $('#akq-import-meldung'); m.textContent = t; m.className = 'crm-meldung' + (t ? ' ' + art : ''); }
  function impZurueck() {   // Datei, Name oder Bereich geändert: die Vorschau gilt nicht mehr
    if (imp) imp.vorschau = null;
    $('#aq-vorschau').innerHTML = ''; impMeldung('');
    const kn = $('#aq-import-knopf'); kn.textContent = 'Prüfen'; kn.disabled = false;
  }
  function importDialog() {
    imp = { grid: null, vorschau: null };
    $('#aq-datei').value = ''; $('#aq-quelle').value = '';
    $('#aq-imp-bereich').innerHTML = C.opts(C.daten().segmente, 'Nicht zugeordnet', null);
    impZurueck();
    $('#dlg-akq-import').showModal();
  }
  async function dateiLesen(f) {
    imp.grid = null; impZurueck();
    if (!f) return;
    try {
      const blatt = (await window.OfferCore.xlsxReadWorkbook(await f.arrayBuffer()))[0];
      if (blatt.grid.length > IMPORT_ZEILEN + 1) throw new Error(`Die Datei hat mehr als ${zahlDe(IMPORT_ZEILEN)} Zeilen – bitte die Liste teilen.`);
      imp.grid = blatt.grid.map((z) => Array.from({ length: Math.min(z.length, IMPORT_SPALTEN) }, (_, i) => z[i] ?? null));
      if (!$('#aq-quelle').value.trim()) $('#aq-quelle').value = f.name.replace(/\.xlsx$/i, '').slice(0, 80);
    } catch (err) { impMeldung(err.message || 'Die Datei ließ sich nicht lesen – bitte eine Excel-Datei (.xlsx) wählen.'); }
  }
  async function importieren() {
    if (!imp.grid) { impMeldung('Bitte zuerst eine Excel-Datei (.xlsx) wählen.'); return; }
    const uebernehmen = !!imp.vorschau, kn = $('#aq-import-knopf');
    kn.disabled = true;
    const r = await C.api('crm_akquise_import', { grid: imp.grid, quelle: $('#aq-quelle').value, bereich: $('#aq-imp-bereich').value, uebernehmen });
    kn.disabled = false;
    if (r.status !== 200) { impMeldung(C.fehlerText(r, 'Der Import ist fehlgeschlagen')); return; }
    const z = r.data.zahlen;
    if (uebernehmen) {
      $('#dlg-akq-import').close();
      A.d.pool += z.neu;
      C.toast(`${zahlDe(z.neu)} ${z.neu === 1 ? 'Kontakt' : 'Kontakte'} in den Pool importiert.`);
      neuZeichnen();
      return;
    }
    imp.vorschau = r.data;
    const zeilen = [...r.data.zeilen].sort((x, y) => (x.art === 'neu') - (y.art === 'neu'));   // Übersprungenes zuerst: das will man prüfen
    const teile = [['vorhanden', 'schon in der Akquise'], ['kunde', 'schon Kunde oder Interessent'], ['doppelt', 'doppelt in der Datei'], ['fehler', 'ohne Firma']].filter(([f]) => z[f]).map(([f, t]) => `${zahlDe(z[f])} ${t}`);
    $('#aq-vorschau').innerHTML = `<p class="crm-akq-zahlen"><b>${zahlDe(z.neu)} neu</b>${teile.length ? ' · übersprungen: ' + esc(teile.join(', ')) : ''}</p>
      <p class="crm-klein">Erkannte Spalten: ${esc(r.data.spalten.join(', '))}</p>
      <ul class="crm-akq-vorschau">${zeilen.map((x) => { const [t, cls] = IMPORT_ART[x.art]; return `<li><span class="crm-gedaempft">Zeile ${x.zeile}</span><b>${esc(x.firma || '—')}</b><span>${esc(x.ort)}</span><span class="crm-pille ${cls}">${t}</span>${x.gleich ? `<small>gleicht: ${esc(x.gleich.firma)} – ${esc(x.gleich.grund)}</small>` : ''}</li>`; }).join('')}</ul>
      ${Object.values(z).reduce((x, y) => x + y, 0) > zeilen.length ? '<p class="crm-klein">Gezeigt werden die übersprungenen Zeilen und die ersten neuen.</p>' : ''}`;
    kn.textContent = z.neu ? `${zahlDe(z.neu)} ${z.neu === 1 ? 'Kontakt' : 'Kontakte'} übernehmen` : 'Nichts zu übernehmen';
    kn.disabled = !z.neu;
  }

  /* ---------- Klicks und Eingaben ---------- */
  document.addEventListener('click', (e) => {
    if (!C) return;
    const t = e.target, hat = (s) => t.closest(s);
    const an = hat('[data-akq-ansicht]');
    if (an) { A.ansicht = an.dataset.akqAnsicht; C.neuZeichnen(); return; }
    if (hat('[data-akq-neu-laden]')) { A.fehler = ''; C.neuZeichnen(); return; }
    if (hat('[data-akq-spaeter]')) { A.spaeter = true; C.neuZeichnen(); return; }
    if (hat('[data-akq-pool-oeffnen]')) { poolOeffnen(); return; }
    if (hat('[data-akq-neu]')) { kontaktDialog(); return; }
    if (hat('[data-akq-import]')) { importDialog(); return; }
    if (hat('[data-akq-bearbeiten]')) { const k = C.kunde(C.offen()); if (k && k.art === 'akquise') kontaktDialog(k); return; }
    const pb = hat('[data-akq-pb]');
    if (pb) { P.bereich = pb.dataset.akqPb; poolSuchen(); return; }
    const zieh = hat('[data-akq-zieh]');
    if (zieh) { ziehen([zieh.dataset.akqZieh], true); return; }
    if (hat('#akq-pool-alle')) { for (const z of P.d.zeilen) if (P.wahl.size < ZIEHEN_MAX) P.wahl.set(z.id, z);
      poolMeldung(P.d.zeilen.some((z) => !P.wahl.has(z.id)) ? `Höchstens ${ZIEHEN_MAX} Kontakte auf einmal.` : ''); poolZeichnen(); poolFuss(); return; }
    if (hat('#akq-pool-ziehen')) { ziehen([...P.wahl.keys()], false); return; }
    if (hat('#akq-pool-zuweisen')) { zuweisen([...P.wahl.keys()], P.vt, false); return; }
    const pf = hat('[data-akq-pflege]');
    if (pf) { poolPflegen(pf, pf.dataset.akqPflege, e); return; }
    const key = C.offen();
    if (!key || !hat('#akq-leiste')) return;
    if (hat('[data-akq-kein]')) { const g = $('.crm-akq-grund'); g.hidden = !g.hidden; if (!g.hidden) $('#akq-grund').focus(); return; }
    if (hat('[data-akq-kein-ok]')) { standSetzen(key, 'kein', $('#akq-grund').value); return; }
    if (hat('[data-akq-offen]')) { standSetzen(key, 'offen'); return; }
    const zur = hat('[data-akq-zurueck]');
    if (zur) { if (sicher(zur, 'Wirklich zurück in den Pool?', e)) standSetzen(key, 'pool'); return; }
    const ueb = hat('[data-akq-uebernehmen]');
    if (ueb && sicher(ueb, 'Jetzt ins CRM übernehmen?', e)) uebernehmen(key);
    if (hat('[data-akq-an]')) zuweisen([key], $('#akq-an').value, true);
  });
  let listenZeit = 0, poolZeit = 0;
  document.addEventListener('input', (e) => {
    if (!C) return;
    const el = e.target;
    if (el.id === 'akq-suche') { A.q = el.value; clearTimeout(listenZeit); listenZeit = setTimeout(() => C.neuZeichnen(), 150); }
    if (el.id === 'akq-pool-q' || el.id === 'akq-pool-plz') { P.q = $('#akq-pool-q').value; P.plz = $('#akq-pool-plz').value.trim(); clearTimeout(poolZeit); poolZeit = setTimeout(poolSuchen, 200); }
    if ((el.id === 'aq-firma' || el.id === 'aq-plz') && $('#dlg-akq-kontakt').dataset.trotzdem) doppeltZurueck();
    if (el.id === 'aq-quelle' && imp && imp.vorschau) impZurueck();
  });
  document.addEventListener('toggle', (e) => { if (e.target.classList && e.target.classList.contains('crm-akq-klappe')) A.kpis = e.target.open; }, true);   // bleibt beim Neuzeichnen, wie es ist
  document.addEventListener('change', (e) => {
    if (!C) return;
    const el = e.target;
    if (el.id === 'akq-bereich') { A.bereich = el.value; C.neuZeichnen(); }
    if (el.id === 'akq-stufe') { A.stufe = el.value; C.neuZeichnen(); }
    if (el.id === 'akq-pool-quelle') { P.quelle = el.value; poolSuchen(); }
    if (el.id === 'akq-pool-tel') { P.tel = el.checked; poolSuchen(); }
    if (el.id === 'akq-pool-vertreter') { P.vt = el.value; poolMeldung(''); poolFuss(); }
    if (el.id === 'akq-pool-kunde') { P.kunde = el.checked; P.wahl.clear(); $('#akq-pool-alle').hidden = true; poolFuss(); poolSuchen(); }   // „Alle auswählen“ erst wieder mit der neuen Liste
    if (el.matches('[data-akq-wahl]')) {
      const id = el.dataset.akqWahl;
      if (el.checked && P.wahl.size >= ZIEHEN_MAX) { el.checked = false; poolMeldung(`Höchstens ${ZIEHEN_MAX} Kontakte auf einmal.`); return; }
      if (el.checked) P.wahl.set(id, P.d.zeilen.find((x) => x.id === id)); else P.wahl.delete(id);
      poolMeldung(''); poolFuss();
    }
    if (el.id === 'aq-datei') dateiLesen(el.files[0]);
    if (el.id === 'aq-imp-bereich' && imp && imp.vorschau) impZurueck();
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.id === 'akq-grund') { e.preventDefault(); standSetzen(C.offen(), 'kein', e.target.value); } });
  document.addEventListener('submit', (e) => {
    if (e.target.id === 'akq-form') { e.preventDefault(); kontaktSpeichern(); }
    if (e.target.id === 'akq-import-form') { e.preventDefault(); importieren(); }
  });

  window.STAFL_CRM_AKQUISE = { start: (CK) => { mit(CK); return laden(); }, neu: (CK) => { mit(CK); kontaktDialog(null, true); }, zeichne, leiste, vorgeschichte, standorte };
})();
