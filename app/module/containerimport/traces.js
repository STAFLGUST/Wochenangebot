/* STAFL-Plattform · Modul Container-Import – Sorgfaltserklärung an TRACES übermitteln (Auftrag des Inhabers 16.12.2026:
   nicht mehr von Hand in TRACES abtippen). Bereich unter den Feldern „Sorgfaltserklärung“ im Reiter „Daten“ des Fensters
   „Container“ (#sendung-traces): Umgebung (Test/Produktion), Knopf zum Übermitteln mit Bestätigung, Stand bei TRACES mit
   Referenz- und Verifikationsnummer, Knopf „Status bei TRACES abrufen“, für Administratoren der Verbindungstest.
   Was hinausgeht, baut und prüft nur der Server (app/api/module/containerimport/traces.php, Aktionen
   containerimport_traces_*); diese Datei zeigt an und löst aus. Übermitteln speichert zuerst das Fenster – gesendet wird
   der gespeicherte Stand. Nummern aus der Testumgebung stehen nur hier (als Test gekennzeichnet), nie in den Feldern der
   Sorgfaltserklärung; ein Vorgang der anderen Umgebung blockiert nichts und hat keinen Knopf „Status abrufen“.
   Hilfen über die Brücke window.STAFL_CI (Haken „fenster“). Fremde Texte nur maskiert. */
(() => {
  'use strict';
  const C = window.STAFL_CI;
  const { S, $, esc, marke, api, uebernehmen, toast } = C;
  const F = window.STAFL_FORMAT;
  const UMGEBUNG = { test: ['Testumgebung', 'warn'], produktion: ['Produktion', 'rot'] };
  const STATUS = { SUBMITTED: ['eingereicht', 'warn'], AVAILABLE: ['verfügbar', 'ok'], REJECTED: ['abgelehnt', 'rot'], WITHDRAWN: ['zurückgezogen', 'rot'], CANCELLED: ['storniert', 'rot'],
    ARCHIVED: ['archiviert', ''], GROUPED: ['gruppiert', ''], OBSOLETE: ['überholt', ''], SUSPENDED: ['ausgesetzt', 'warn'], UPDATED: ['aktualisiert', ''] };
  const NEU_MOEGLICH = ['REJECTED', 'WITHDRAWN', 'CANCELLED'];   // wie CI_TRACES_NEU_MOEGLICH in traces.php
  const umgebung = (u) => UMGEBUNG[u] || [u, ''];

  /* Eine Übermittlung (die aktuelle oder eine frühere) */
  function vorgang(t) {
    const [st, kl] = t.uuid ? (STATUS[t.status] || [t.status || 'eingereicht – Stand noch nicht abgerufen', 'warn']) : t.unklar ? ['Ausgang unklar', 'warn'] : ['wird übermittelt', 'warn'];
    const g = t.gesendet || {}, wer = t.eingereicht || t.sendet;
    const zeilen = [
      t.referenz && `${t.umgebung === 'produktion' ? '' : 'Nummern der Testumgebung (nicht für die Zollanmeldung): '}Referenznummer <strong class="ci-zahlen">${esc(t.referenz)}</strong> · Verifikationsnummer <strong class="ci-zahlen">${esc(t.verifikation)}</strong>`,
      t.info && esc(t.info), t.ablehnung && `Ablehnungsgrund: ${esc(t.ablehnung)}`, t.mitteilung && `Mitteilung der Behörde: ${esc(t.mitteilung)}`, t.unklar && esc(t.unklar),
      wer && `<span class="ci-leise">${t.eingereicht ? 'Übermittelt' : 'Gesendet'} am ${F.datumZeit(wer.t)} von ${esc(wer.von)} · interne Referenz ${esc(t.interneReferenz)}</span>`,
      g.hs && `<span class="ci-leise">Zolltarifnummer ${esc(g.hs)} · ${F.kg(g.kg)} · ${g.erzeuger} Erzeuger${g.ausgelassen.length ? ` (ohne ${g.ausgelassen.map(esc).join(', ')}: Fläche fehlerhaft)` : ''} · Geolokalisierung ${g.vertraulich ? 'vertraulich' : 'für Abnehmer sichtbar'}</span>`,
      t.uuid && `<span class="ci-leise">Kennung bei TRACES ${esc(t.uuid)}${t.abgefragt ? ` · Stand abgerufen am ${F.datumZeit(t.abgefragt)}` : ''}</span>`,
    ].filter(Boolean);
    const andere = t.umgebung !== (S.d.traces || {}).umgebung;   // Umgebung nur nennen, wenn der Server inzwischen anders eingestellt ist
    return `<div class="ci-traces-vorgang"><div class="ci-traces-kopf">${marke(st, kl)}${andere ? marke(...umgebung(t.umgebung)) : ''}</div>${zeilen.map((z) => `<p class="ci-klein">${z}</p>`).join('')}</div>`;
  }

  function zeichnen(s) {
    const el = $('#sendung-traces');
    if (!el) return;
    const T = S.d.traces || { eingerichtet: false }, t = s.traces || {}, darf = S.d.rechte.bearbeiten;
    const aktiv = !!(t.uuid || t.sendet), hier = aktiv && t.umgebung === T.umgebung, bereit = s.abschluss?.ergebnis === 'vernachlaessigbar';
    // ein Vorgang der Testumgebung blockiert die andere Umgebung nicht, einer der Produktion immer (ci_traces_einreichbar)
    const neu = !aktiv || (!hier && t.umgebung !== 'produktion') || (!!t.uuid && NEU_MOEGLICH.includes(t.status));
    const [umg, umgKlasse] = umgebung(T.umgebung);
    const knoepfe = [
      darf && T.eingerichtet && bereit && neu ? `<button class="ci-knopf" type="button" id="traces-frage">${aktiv ? 'Neue Erklärung' : 'An TRACES'} übermitteln (${esc(umg)})</button>` : '',
      darf && T.eingerichtet && hier ? '<button class="ci-knopf" type="button" id="traces-status">Status bei TRACES abrufen</button>' : '',
      T.echo ? '<button class="ci-knopf klein" type="button" id="traces-echo">Verbindung testen</button>' : '',
    ].join('');
    el.innerHTML = `<div class="ci-traces">
      <p class="ci-traces-kopf"><strong>Übermittlung an TRACES</strong>${T.eingerichtet ? marke(umg, umgKlasse) : ''}</p>
      ${T.umgebung === 'test' ? '<p class="ci-klein ci-leise">Testumgebung: Nummern von dort gelten nicht für die Zollanmeldung und kommen nicht in die Felder oben.</p>' : ''}
      ${aktiv ? vorgang(t) : ''}
      ${!T.eingerichtet ? '<p class="ci-klein ci-leise">Auf dem Server nicht eingerichtet (Zugangsdaten fehlen) – die Nummern lassen sich oben von Hand eintragen.</p>'
        : aktiv && !hier ? `<p class="ci-klein ci-leise">Diese Erklärung liegt in der ${esc(umgebung(t.umgebung)[0])} – der Server ist inzwischen auf die ${esc(umg)} eingestellt, ihr Stand lässt sich hier nicht mehr abrufen.${neu ? '' : ' Solange sie gilt, lässt sich der Container nicht erneut übermitteln.'}</p>`
        : !aktiv && !bereit ? '<p class="ci-klein ci-leise">Übermitteln lässt sich, sobald die Bewertung mit „Risiko vernachlässigbar“ abgeschlossen ist.</p>'
        : t.uuid && !t.referenz && !neu ? '<p class="ci-klein ci-leise">Die Referenznummer vergibt TRACES nach seiner Prüfung – laut TRACES frühestens eine Stunde nach dem Übermitteln nachsehen.</p>' : ''}
      ${knoepfe ? `<p class="ci-traces-knoepfe">${knoepfe}<span id="traces-laeuft" class="ci-klein ci-leise" aria-live="polite"></span></p>` : ''}
      <div class="ci-traces-frage" id="traces-bestaetigen" hidden></div>
      ${t.frueher?.length ? `<details class="ci-traces-frueher"><summary class="ci-klein">Frühere Übermittlungen (${t.frueher.length})</summary>${t.frueher.map(vorgang).join('')}</details>` : ''}
    </div>`;
  }

  /* Bestätigung vor dem Übermitteln: was hinausgeht (Werte des Fensters – es wird vorher gespeichert) */
  function fragen() {
    const s = C.sendung($('#sendung-inhalt').dataset.id), f = (n) => ($(`#sendung-inhalt [name=${n}]`) || {}).value || '';
    const farmer = s.abschluss.betriebe.filter((b) => b.stand !== 'fehler').length, umg = umgebung(S.d.traces.umgebung)[0];
    const box = $('#traces-bestaetigen'), nr = f('d_referenz').trim(), hand = !!nr && !C.nummerVonTraces(nr, s.traces);   // von Hand – wie ci_traces_einreichbar
    box.innerHTML = hand ? `<p><strong>Am Container steht schon die Referenznummer ${esc(nr)}.</strong></p>
      <p class="ci-klein">Sie wurde von Hand eingetragen – die Erklärung liegt also schon bei TRACES; eine Übermittlung würde sie doppelt einreichen.
      Ist die Nummer falsch, sie zuerst im Feld „Referenznummer“ löschen und speichern.</p>
      <p class="ci-traces-knoepfe"><button class="ci-knopf" type="button" id="traces-abbrechen">Schließen</button></p>`
      : `<p><strong>Sorgfaltserklärung jetzt an TRACES (${esc(umg)}) übermitteln?</strong></p>
      <p class="ci-klein">Einfuhr · Ware „${esc(f('ware') || s.ware)}“ · Zolltarifnummer ${esc(f('hs') || '—')} · ${esc(f('mengeKg') || '—')} kg · ${farmer} Farmer mit Fläche aus dem Abschluss · Geolokalisierung vertraulich.
      Der Container wird vorher gespeichert. Danach lässt sich die Erklärung hier nicht mehr ändern.</p>
      <p class="ci-traces-knoepfe"><button class="ci-knopf primaer" type="button" id="traces-senden">Jetzt übermitteln</button><button class="ci-knopf" type="button" id="traces-abbrechen">Abbrechen</button></p>`;
    box.hidden = false;
    $(hand ? '#traces-abbrechen' : '#traces-senden').focus();
  }

  /* Während eines Aufrufs (bis rund eine Minute) ist das Fenster gesperrt; Schließen geht weiter */
  async function gesperrt(text, aufruf) {
    const teile = ['#sendung-inhalt .dlg-body', '#sendung-inhalt .dlg-foot'].map((sel) => $(sel)).filter(Boolean);
    teile.forEach((el) => { el.inert = true; });
    const l = $('#traces-laeuft');
    if (l) l.textContent = text;
    try { return await aufruf(); } finally { teile.forEach((el) => { el.inert = false; }); const l2 = $('#traces-laeuft'); if (l2) l2.textContent = ''; }
  }
  /* Neuen Stand im offenen Fenster zeigen, ohne andere Eingaben zu verwerfen: Bereich neu, Nummern von TRACES (nur Produktion) in die Felder */
  function zeigen(id) {
    if (!$('#dlg-sendung').open || $('#sendung-inhalt').dataset.id !== id) return;
    const s = C.sendung(id);
    zeichnen(s);
    if (s.traces?.referenz && s.traces.umgebung === 'produktion') for (const [k, v] of [['referenz', s.dds.referenz], ['verifikation', s.ddsVerifikation], ['datum', s.dds.datum]]) { const f = $(`#sendung-inhalt [name=d_${k}]`); if (f) { f.value = v || ''; f.disabled = true; } }
  }

  async function senden() {
    const id = $('#sendung-inhalt').dataset.id;
    if (!await C.sendungSpeichern()) return;   // öffnet das Fenster neu
    const r = await gesperrt('Wird an TRACES übermittelt …', () => api('containerimport_traces_einreichen', { id }));
    if (!uebernehmen(r, 'Die Erklärung konnte nicht übermittelt werden')) return;
    toast(r.data.hinweis || 'An TRACES übermittelt. Die Referenznummer folgt, sobald TRACES sie vergibt.', !!r.data.hinweis);
    zeigen(id);
  }
  async function status() {
    const id = $('#sendung-inhalt').dataset.id;
    const r = await gesperrt('TRACES wird gefragt …', () => api('containerimport_traces_status', { id }));
    if (!uebernehmen(r, 'Der Stand bei TRACES konnte nicht abgerufen werden')) return;
    const t = C.sendung(id).traces || {};
    toast(r.data.frei ? 'TRACES hat die Erklärung nicht erhalten – sie kann neu übermittelt werden.' : !t.referenz ? 'Stand bei TRACES abgerufen – noch keine Referenznummer.'
      : t.umgebung === 'produktion' ? `Referenznummer ${t.referenz} übernommen.` : `Testnummer ${t.referenz} abgerufen (Testumgebung – nicht in die Felder übernommen).`);
    zeigen(id);
  }
  async function echo() {
    const r = await gesperrt('Verbindung wird getestet …', () => api('containerimport_traces_echo', {}));
    if (r.status === 401) { C.zeigeAnmeldung(); return; }
    const gut = r.status === 200 && r.data.ok;
    toast(gut ? `Verbindung zu TRACES (Testumgebung) in Ordnung – Antwort „${r.data.status}“.` : C.fehlerText(r, 'Der Verbindungstest ist fehlgeschlagen'), !gut);
  }

  C.haken.fenster.push(zeichnen);
  document.addEventListener('click', (e) => {
    const k = e.target.closest('#traces-frage, #traces-abbrechen, #traces-senden, #traces-status, #traces-echo');
    if (!k) return;
    if (k.id === 'traces-frage') fragen();
    else if (k.id === 'traces-abbrechen') $('#traces-bestaetigen').hidden = true;
    else if (k.id === 'traces-senden') senden();
    else if (k.id === 'traces-status') status();
    else echo();
  });
})();
