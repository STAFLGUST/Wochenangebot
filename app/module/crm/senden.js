/* STAFL-Plattform · CRM · Angebot senden (Kunden-Pop-up, Inhaber 02.12.2026)
   Karte „Angebote“ der Übersicht (Angebotslink des Kunden und gültige Einzelangebote, je „Senden“) und das Fenster „Angebot per
   E-Mail senden“ (#dlg-senden in index.html) – auch für „Per E-Mail senden“ im Reiter „Angebote“ (einzelangebot.js). Schickt das
   Wochenangebot (crm_angebot_senden – seit 04.12.2026 vorgewählt als PDF im Anhang, wahlweise als Link; Vorschau
   crm_angebot_pdf) oder ein Einzelangebot (crm_einzel_senden, Liste oder PDF) an gewählte Adressen dieses
   Kunden: die allgemeine Adresse der Stammdaten und Ansprechpartner mit E-Mail – Rechte und Adressen prüft der Server
   (crm_empfaenger). Interessenten und Kontakte der Akquise (Inhaber 03.12.2026) haben keinen Kundenzugang: oben steht für sie
   das öffentliche Wochenangebot (PDF oder Link zur Angebotsseite), Einzelangebote gehen nur per E-Mail. Bestätigung wie bei jedem Kundenversand: Passwort, auf dem Keycloak-Host erneute Anmeldung; danach öffnet
   die Seite das Fenster mit denselben Angaben wieder (sessionStorage, keine Geheimnisse). Wird von crm.js aufgerufen
   (window.STAFL_CRM_SENDEN) mit dessen Hilfsfunktionen (CK). */
'use strict';
(() => {
  const MERK = 'crm.angebot.senden';
  const L = { key: '', liste: [] };   // Einzelangebote des offenen Kunden (crm_einzel_liste; der Reiter „Angebote“ meldet seine)
  let C = null, offenFuer = '';
  const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];

  /* Der Angebotslink (Recht „Wochenangebot senden“ mit Zugang „Versand“): beim Kunden der Verwaltung seine Angebote im Portal,
     sonst das Wochenangebot – solange es öffentlich ist, lässt es sich ohne Kundenzugang öffnen */
  /* Kein Interesse heißt kein Angebot (Inhaber 03.12.2026): ein abgelegter Kontakt der Akquise wird erst wieder aufgenommen */
  const abgelegt = (k) => k.art === 'akquise' && k.akquise.stand === 'kein';
  /* Das PDF eines Kunden nennt seine Preise: nur mit Zugang zum Angebot, sonst bleibt der Link (der Server prüft es) */
  const mitPdf = (k) => k.art !== 'kunde' || C.daten().rechte.angebotPdf !== false;
  function linkZeile(k) {
    const d = C.daten(), kunde = k.art === 'kunde';
    if (abgelegt(k) || !d.rechte.angebotSenden || !(kunde ? k.angebote.length : d.wochenangebotOeffentlich)) return [];
    return [{ wahl: 'link', nr: '', zuletzt: '', senden: true, titel: kunde ? k.angebote.join(', ') : 'Wochenangebot',
      sub: kunde ? (mitPdf(k) ? 'PDF im Anhang oder Angebotslink ins Kundenportal' : 'Angebotslink ins Kundenportal') : 'PDF oder Link zur öffentlichen Angebotsseite – ohne Anmeldung' }];
  }
  /* Was sich senden lässt – Karte und Fenster zeigen dieselbe Liste: der Angebotslink zuoberst und die gültigen Einzelangebote
     (senden mit „Einzelangebote bearbeiten“) */
  function zumSenden(k) {
    const r = C.daten().rechte, h = C.heute();
    const link = linkZeile(k);
    const ez = L.key === k.key ? L.liste.filter((e) => e.status !== 'zurueckgezogen' && e.positionCount > 0 && (!e.gueltigBis || e.gueltigBis >= h)) : [];
    return [...link, ...ez.map((e) => {
      const g = (e.gesendet || []).filter((x) => x.ok).pop();
      return { wahl: 'e:' + e.id, titel: 'Einzelangebot', nr: e.nr, senden: !!r.einzelBearbeiten && !abgelegt(k),
        sub: [e.titel, `${e.positionCount} ${e.positionCount === 1 ? 'Position' : 'Positionen'}`, e.gueltigBis ? 'gültig bis ' + C.de(e.gueltigBis) : ''].filter(Boolean).join(' · '),
        zuletzt: g ? `zuletzt gesendet ${C.deZeit(g.t)} an ${g.to}` : '' };
    })];
  }
  const mitEinzel = () => !!C.daten().rechte.einzel;
  const titel = (a) => C.esc(a.titel) + (a.nr ? ` <span class="nr">${C.esc(a.nr)}</span>` : '');   // die Nummer bricht nie um

  /* ---------- Karte „Angebote“ der Übersicht ---------- */
  function inhalt(k) {
    const l = zumSenden(k);
    const zeilen = [...l.filter((a) => a.wahl === 'link'), ...l.filter((a) => a.wahl !== 'link').slice(0, 3)]   // höchstens 3 Einzelangebote, alle im Reiter
      .map((a) => `<div class="zeile"><div><b>${titel(a)}</b><small>${C.esc(a.sub)}</small>${a.zuletzt ? `<small>${C.esc(a.zuletzt)}</small>` : ''}</div>
        ${a.senden ? `<button type="button" class="btn" data-senden="${C.esc(a.wahl)}">${C.icon('senden')}<span>Senden</span></button>` : ''}</div>`).join('');
    const leer = abgelegt(k) ? 'Kein Interesse – kein Angebot. Zum Senden den Kontakt wieder aufnehmen.' : mitEinzel() && L.key !== k.key ? 'Wird geladen …' : 'Kein gültiges Angebot zum Senden.';
    return `<div class="crm-ku-teilkopf"><h3>Angebote</h3>${mitEinzel() ? '<button type="button" class="crm-link" data-ku-tab="angebote">Alle</button>' : ''}</div>
      ${zeilen || `<p class="crm-leer">${leer}</p>`}`;
  }
  function karteNeu() {
    const k = C && C.kunde(C.offen()), h = $('#ku-angebote');
    if (k && h) h.innerHTML = inhalt(k);
  }
  /* Einzelangebote laden – beim Öffnen eines anderen Kunden oder nach einem Versand ($neu) */
  async function laden(key, neu = false) {
    const k = C.kunde(key);
    if (!k || !mitEinzel() || (!neu && L.key === key)) return;
    const r = await C.api('crm_einzel_liste', null, '&key=' + encodeURIComponent(key));
    if (C.offen() !== key) return;
    Object.assign(L, { key, liste: r.status === 200 && r.data.ok ? r.data.liste : [] });
    karteNeu();
  }

  /* ---------- Fenster „Angebot per E-Mail senden“ ---------- */
  function meldung(t, art = 'fehler') { const m = $('#senden-meldung'); m.textContent = t; m.className = 'crm-meldung' + (t ? ' ' + art : ''); }
  async function oeffnen(k, wahl, vorher = null) {
    if (wahl.startsWith('e:') && !L.liste.some((e) => 'e:' + e.id === wahl)) await laden(k.key, true);   // eben im Reiter angelegt
    const ang = zumSenden(k).filter((a) => a.senden);
    if (!ang.length) { C.toast('Kein Angebot zum Senden.', true); return; }
    const da = ang.some((a) => a.wahl === wahl), w = da ? wahl : vorher ? '' : ang[0].wahl;   // nach der Bestätigung nie still ein anderes
    const adr = C.mailAdressen(k), ohne = C.kontaktListe(k).filter((p) => !p.email && !p.stamm);
    const an = new Set(vorher ? vorher.an : [(adr.find((x) => x.haupt) || adr[0] || {}).mail]);   // vorgewählt: Hauptansprechpartner, sonst die erste Adresse
    offenFuer = k.key;
    $('#senden-kunde').textContent = [k.firma, k.nr ? 'Kunde ' + k.nr : ''].filter(Boolean).join(' · ');
    $('#senden-angebote').innerHTML = ang.map((a) => `<label class="crm-senden-wahl"><input type="radio" name="senden-angebot" value="${C.esc(a.wahl)}"${a.wahl === w ? ' checked' : ''}><span><b>${titel(a)}</b><small>${C.esc(a.sub)}</small></span></label>`).join('');
    $('#senden-an').innerHTML = (adr.map((x) => `<label class="crm-senden-an"><input type="checkbox" value="${C.esc(x.mail)}"${an.has(x.mail) ? ' checked' : ''}><span><span><b>${C.esc(x.wer)}</b>${x.art ? ` <small>${C.esc(x.art)}</small>` : ''}</span><small>${C.esc(x.mail)}</small></span></label>`).join('')
      + ohne.map((p) => `<div class="crm-senden-an aus"><input type="checkbox" disabled aria-label="${C.esc(p.name || 'Ansprechpartner')}: keine E-Mail-Adresse"><span><span><b>${C.esc(p.name || 'Ohne Namen')}</b> <small>keine E-Mail-Adresse – im Kundenblatt ergänzen</small></span></span></div>`).join(''))
      || '<p class="crm-leer">Für diesen Kunden ist keine E-Mail-Adresse hinterlegt – bitte im Kundenblatt beim Ansprechpartner ergänzen.</p>';
    const fmt = vorher && typeof vorher.format === 'string' ? vorher.format : '';   // Form beim Zurückkommen von der Bestätigung
    for (const x of $$('[name="senden-format"]')) x.checked = x.value === (['liste', 'pdf'].includes(fmt) && w.startsWith('e:') ? fmt : 'liste');
    for (const x of $$('[name="senden-format-w"]')) x.checked = x.value === (!mitPdf(k) || (fmt === 'link' && w === 'link') ? 'link' : 'pdf');   // Wochenangebot: PDF vorgewählt
    $('#senden-format-w').hidden = !mitPdf(k);
    $('#senden-pdf').href = '../../api/?action=crm_angebot_pdf&key=' + encodeURIComponent(k.key);
    $('#senden-note').value = vorher ? String(vorher.note || '') : '';
    $('#senden-verlauf-zeile').hidden = !C.darf(); $('#senden-verlauf').checked = vorher ? !!vorher.verlauf : true;
    $('#senden-pw-zeile').hidden = true; $('#senden-pw').value = '';
    meldung(vorher && !da ? 'Das gewählte Angebot ist nicht mehr gültig – bitte ein Angebot wählen.'
      : vorher && vorher.revision !== stand(w) ? 'Das Einzelangebot wurde inzwischen geändert. Bitte im Reiter „Angebote“ prüfen, dann erneut senden.' : '');
    $('#dlg-senden').showModal();
  }
  /* Stand eines gewählten Einzelangebots, wie ihn diese Seite kennt (Wochenangebot: keiner) */
  const stand = (wahl) => (L.liste.find((e) => 'e:' + e.id === wahl) || {}).revision;
  async function senden() {
    const knopf = $('#senden-knopf');
    const w = { key: offenFuer, wahl: ($('[name="senden-angebot"]:checked') || {}).value || '', an: $$('#senden-an input:checked').map((x) => x.value),
      note: $('#senden-note').value, verlauf: C.darf() && $('#senden-verlauf').checked, format: '' };
    w.revision = stand(w.wahl);
    if (!w.wahl) { meldung('Bitte ein Angebot wählen.'); return; }
    if (!w.an.length) { meldung('Bitte mindestens einen Empfänger wählen.'); return; }
    const einzel = w.wahl.startsWith('e:');
    w.format = einzel ? ($('[name="senden-format"]:checked') || {}).value || 'liste' : ($('[name="senden-format-w"]:checked') || {}).value || 'pdf';
    knopf.disabled = true;
    try {
      if (!$('#senden-pw-zeile').hidden) {
        const pr = await C.api('reauth', { password: $('#senden-pw').value });
        if (pr.status !== 200) { meldung(C.fehlerText(pr, 'Passwort nicht bestätigt')); $('#senden-pw').value = ''; $('#senden-pw').focus(); return; }
      }
      const r = await C.api(einzel ? 'crm_einzel_senden' : 'crm_angebot_senden',
        { key: w.key, an: w.an, note: w.note, verlauf: w.verlauf, format: w.format, ...(einzel ? { id: w.wahl.slice(2), revision: w.revision } : {}) });
      if (r.status === 409 && r.data.code === 'konflikt') {   // jemand anders hat das Angebot geändert: neuen Stand laden, gesendet wird erst nach einem zweiten Klick
        await laden(w.key, true);
        if (window.STAFL_CRM_EINZEL) await window.STAFL_CRM_EINZEL.neu(w.key);   // erst die neue Fassung im Reiter, dann der Hinweis darauf
        meldung(`${C.fehlerText(r, 'E-Mail nicht gesendet')} Bitte im Reiter „Angebote“ prüfen, dann erneut senden.`);
        return;
      }
      if (r.status === 403 && r.data.code === 'reauth_required' && typeof r.data.anmelden === 'string' && r.data.anmelden.startsWith('/oidc/')) {
        try { sessionStorage.setItem(MERK, JSON.stringify(w)); } catch { /* ohne Speicher: danach erneut auswählen */ }
        location.assign(r.data.anmelden + encodeURIComponent(location.href));
        return;
      }
      if (r.status === 403 && r.data.code === 'confirmation_required') {
        $('#senden-pw-zeile').hidden = false; meldung('Bitte bestätigen Sie den Versand mit Ihrem Passwort.', 'ok'); $('#senden-pw').focus();
        return;
      }
      if (r.status !== 200 || !r.data.ok) { meldung(C.fehlerText(r, 'E-Mail nicht gesendet')); return; }
      $('#dlg-senden').close();
      const erg = r.data.ergebnisse || [], wer = (x) => x.name || x.email, nicht = erg.filter((x) => !x.ok);
      C.toast(nicht.length ? `Gesendet an ${erg.filter((x) => x.ok).map(wer).join(', ')} – nicht zugestellt an ${nicht.map(wer).join(', ')}.`
        : `${einzel ? 'Einzelangebot' : w.format === 'pdf' ? 'Wochenangebot als PDF' : 'Angebotslink'} an ${erg.map(wer).join(', ')} gesendet.`, nicht.length > 0);
      if (r.data.kunde) C.ersetze(r.data.kunde);
      if (r.data.aktivitaet) C.neueAktivitaet(r.data.aktivitaet);
      if (C.offen() === w.key) {
        await C.oeffne(w.key);   // Verlauf und Kopf neu, eine angefangene Notiz bleibt
        await laden(w.key, true);   // „zuletzt gesendet“
        if (window.STAFL_CRM_EINZEL) window.STAFL_CRM_EINZEL.neu(w.key);
      }
    } finally { knopf.disabled = false; }
  }
  document.addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('[data-senden]');
    const k = b && C && C.kunde(C.offen());
    if (k) oeffnen(k, b.dataset.senden);
  });
  document.addEventListener('submit', (e) => { if (e.target.id === 'senden-form') { e.preventDefault(); senden(); } });

  window.STAFL_CRM_SENDEN = {
    /* Karte der Übersicht (leer ohne Rechte); laden() holt die Einzelangebote des Kunden nach */
    karte(k, c) {
      C = c;
      return linkZeile(k).length || mitEinzel()
        ? `<section class="crm-ku-karte crm-ku-angebote" id="ku-angebote">${inhalt(k)}</section>` : '';
    },
    /* Lässt sich diesem Kunden bzw. Kontakt der Angebotslink senden? (Knopf in der Leiste der Akquise) */
    kannLink(k, c) { C = c; return linkZeile(k).length > 0; },
    laden(key, c) { C = c; laden(key); },
    /* Der Reiter „Angebote“ hat seine Liste neu geladen: dieselbe Liste für Karte und Fenster */
    liste(key, l) { if (C && C.offen() === key) { Object.assign(L, { key, liste: l }); karteNeu(); } },
    oeffnen(key, wahl, c) { C = c; const k = c.kunde(key); if (k) oeffnen(k, wahl); },
    /* Zurück von der Bestätigung bei Keycloak: Kunden-Pop-up und Fenster mit denselben Angaben (gesendet wird erneut per Klick) */
    async fortsetzen(c) {
      C = c;
      let w = null;
      try { w = JSON.parse(sessionStorage.getItem(MERK) || 'null'); sessionStorage.removeItem(MERK); } catch { /* ohne Speicher */ }
      if (!w || typeof w.key !== 'string' || !Array.isArray(w.an) || typeof w.wahl !== 'string') return;
      if (!c.kunde(w.key) && window.STAFL_CRM_AKQUISE) await window.STAFL_CRM_AKQUISE.start(c);   // Kontakt der Akquise: seine Liste lädt noch
      const k = c.kunde(w.key);
      if (!k) return;
      await c.oeffne(w.key);
      await laden(w.key, true);
      await oeffnen(k, w.wahl, w);
    },
  };
})();
