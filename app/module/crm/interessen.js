/* STAFL-Plattform · CRM · „Interessiert sich für“ (Inhaber 03.12.2026)
   Was einem Kunden, Interessenten oder Kontakt der Akquise wichtig ist – ohne Artikel: ein Interesse besteht aus Bausteinen
   (z. B. Rind · Südamerika · Kugel) und einem freien Hinweis (Menge, Rhythmus, Preisvorstellung). Karte in der Übersicht des
   Kunden-Pop-ups und das Fenster „Interesse eintragen“ (#dlg-interesse in index.html): lostippen, bekannte Bausteine werden
   beim Leerzeichen übernommen, eigene Stichwörter mit Enter oder Komma; darunter die Bausteine zum Antippen. Vorschläge kommen
   vom Server (crm_start: bausteine – Grundliste und unter „Weitere“ alles, was schon einmal eingetragen wurde). Gespeichert
   wird das Feld interessen des Kundenblatts (crm_kunde_save, mit dem Stand beim Öffnen gegen gleichzeitiges Bearbeiten).
   Wird von crm.js aufgerufen (window.STAFL_CRM_INTERESSEN) mit dessen Hilfsfunktionen (CK). */
'use strict';
(() => {
  const MAX_BAUSTEINE = 8, MAX_ZEICHEN = 40;    // je Interesse bzw. Baustein, wie der Server (crm_interessen)
  const GRUPPE_ZEIGT = 30;    // Knöpfe je Gruppe im Fenster – der Rest findet sich beim Tippen
  const SU = window.STAFL_SUCHE;
  const $ = (s) => document.querySelector(s);
  let C = null;
  let E = null;   // offenes Fenster: { key, i (Stelle in der Liste, null = neu), b: [Bausteine], basis (Liste beim Öffnen) }

  const gruppen = () => C.daten().bausteine || {};
  const alle = () => Object.values(gruppen()).flat();
  const gleich = (a, b) => SU.norm(a) === SU.norm(b);
  const hat = (w) => E.b.some((x) => gleich(x, w));
  const text = (x) => x.b.join(' · ') || x.t;

  /* Kurzform für Listen (Akquise): die ersten Interessen als Marken, der Rest als Zahl */
  function pillen(k, CK, n = 2) {
    const l = k.crm.interessen;
    return l.slice(0, n).map((x) => `<span class="crm-int-pille">${CK.esc(text(x))}</span>`).join('') + (l.length > n ? `<span class="crm-gedaempft">+${l.length - n}</span>` : '');
  }

  /* ---------- Karte der Übersicht ---------- */
  function karte(k, CK) {
    C = CK;
    const b = C.darf();
    const zeilen = k.crm.interessen.map((x, i) => `<div class="crm-int-zeile"><div class="was"><div class="crm-int-b">${x.b.map((w) => `<span class="crm-bs">${C.esc(w)}</span>`).join('')}</div>${x.t ? `<small>${C.esc(x.t)}</small>` : ''}</div>
      ${b ? `<button type="button" class="crm-rund klein" data-interesse="${i}" aria-label="Interesse „${C.esc(text(x))}“ bearbeiten">${C.icon('stift')}</button>` : ''}</div>`).join('');
    return `<section class="crm-ku-karte crm-int" id="ku-interessen"><div class="crm-ku-teilkopf"><h3>Interessiert sich für</h3>${b ? `<button type="button" class="crm-link" data-interesse="neu">${C.icon('plus')}Interesse</button>` : ''}</div>
      ${zeilen || `<p class="crm-leer">Noch nichts eingetragen${b ? ' – z. B. „Rind · Südamerika · Kugel“' : ''}.</p>`}</section>`;
  }
  function karteNeu(k) { const h = $('#ku-interessen'); if (h && C.offen() === k.key) h.outerHTML = karte(k, C); }

  /* ---------- Fenster „Interesse eintragen“ ---------- */
  function meldung(t) { const m = $('#interesse-meldung'); m.textContent = t; m.className = 'crm-meldung' + (t ? ' fehler' : ''); }
  function oeffnen(i) {
    const k = C.kunde(C.offen());
    const x = k && (i === null ? { b: [], t: '' } : k.crm.interessen[i]);
    if (!x) return;
    E = { key: k.key, i, b: x.b.slice(), basis: k.crm.interessen };
    $('#interesse-titel').textContent = i === null ? 'Interesse eintragen' : 'Interesse bearbeiten';
    $('#interesse-kunde').textContent = k.firma;
    $('#ie-wort').value = ''; $('#ie-hinweis').value = x.t;
    const weg = $('#ie-entfernen'); weg.hidden = i === null; weg.textContent = 'Entfernen'; delete weg.dataset.sicher;
    meldung('');
    zeichne();
    $('#dlg-interesse').showModal();
    $('#ie-wort').focus();
  }
  /* Vorschläge zur Eingabe: gleich geschriebene zuerst, dann Wortanfang, dann Wortmitte (Suchregel der Plattform) */
  function treffer(t) {
    const n = SU.norm(t);
    if (!n) return [];
    const l = alle().filter((w) => !hat(w)).map((w) => [w, SU.norm(w)]).filter(([, x]) => x.includes(n));
    const rang = (x) => (x === n ? 0 : x.startsWith(n) ? 1 : 2);
    return l.sort((a, b) => rang(a[1]) - rang(b[1])).slice(0, 6).map(([w]) => w);
  }
  const gruppeVon = (w) => (Object.entries(gruppen()).find(([, l]) => l.includes(w)) || [''])[0];
  function vorschlag() {
    const t = $('#ie-wort').value.trim(), l = treffer(t), v = $('#ie-vorschlag');
    const eigen = t && !t.includes(',') && !hat(t) && !l.some((w) => gleich(w, t));
    v.hidden = !l.length && !eigen;
    v.innerHTML = l.map((w, j) => `<button type="button" data-ie-nimm="${C.esc(w)}"><b>${C.esc(w)}</b><small>${C.esc(gruppeVon(w))}</small>${j === 0 ? '<kbd>Enter</kbd>' : ''}</button>`).join('')
      + (eigen ? `<button type="button" data-ie-nimm="${C.esc(t)}"><span>„${C.esc(t)}“ als eigenes Stichwort</span>${l.length ? '<kbd>Komma</kbd>' : '<kbd>Enter</kbd>'}</button>` : '');
  }
  function zeichne() {
    $('#ie-chips').innerHTML = E.b.map((w, j) => `<span class="crm-bs an">${C.esc(w)}<button type="button" data-ie-weg="${j}" aria-label="${C.esc(w)} entfernen">×</button></span>`).join('');
    $('#ie-gruppen').innerHTML = Object.entries(gruppen()).map(([name, l]) => `<div class="crm-ie-gruppe" role="group" aria-label="${C.esc(name)}"><h3>${C.esc(name)}</h3><div>${
      l.slice(0, GRUPPE_ZEIGT).map((w) => `<button type="button" data-ie-b="${C.esc(w)}" aria-pressed="${hat(w)}">${C.esc(w)}</button>`).join('')}</div></div>`).join('');
    vorschlag();
  }
  /* Baustein übernehmen – in der Schreibweise der Liste, wenn es ihn dort gibt; false, wenn er nicht passt (Interesse voll, zu lang) */
  function nimm(w) {
    w = String(w).trim().replace(/\s+/g, ' ');
    if (!w || hat(w)) return true;
    if (w.length > MAX_ZEICHEN) { meldung(`Ein Baustein hat höchstens ${MAX_ZEICHEN} Zeichen – den Rest bitte in den Hinweis darunter.`); return false; }
    if (E.b.length >= MAX_BAUSTEINE) { meldung(`Höchstens ${MAX_BAUSTEINE} Bausteine je Interesse – den Rest bitte in den Hinweis darunter.`); return false; }
    E.b.push(alle().find((x) => gleich(x, w)) || w);
    meldung('');
    return true;
  }
  /* Eingabe am Komma teilen: jedes Stück wird ein Baustein. Was nicht mehr passt, bleibt im Feld stehen; false = etwas blieb übrig */
  function teilen(letztesAuch = false) {
    const f = $('#ie-wort'), teile = f.value.split(','), rest = letztesAuch ? [] : [teile.pop()];
    while (teile.length && nimm(teile[0])) teile.shift();
    f.value = [...teile, ...rest].join(',').trimStart();
    zeichne();
    return !teile.length;
  }
  function eingabeLeeren() { $('#ie-wort').value = ''; zeichne(); $('#ie-wort').focus(); }

  async function speichern(entfernen = false) {
    const rest = $('#ie-wort').value.trim(), t = $('#ie-hinweis').value.trim();
    if (!entfernen && rest) { if (!nimm(rest)) return; $('#ie-wort').value = ''; zeichne(); }   // Angefangenes nicht verlieren
    if (!entfernen && !E.b.length && !t) { meldung('Bitte mindestens einen Baustein oder einen Hinweis eintragen.'); return; }
    const liste = E.basis.slice();
    if (entfernen) liste.splice(E.i, 1); else if (E.i === null) liste.push({ b: E.b, t }); else liste[E.i] = { b: E.b, t };
    const key = E.key;
    $('#ie-speichern').disabled = true;
    const r = await C.api('crm_kunde_save', { key, felder: { interessen: liste }, vorher: { interessen: E.basis } });
    $('#ie-speichern').disabled = false;
    const neu = (r.status === 200 || r.status === 409) ? r.data.kunde : null;
    if (neu) { C.ersetze(neu); karteNeu(neu); }
    if (r.status === 409 && neu) {   // jemand hat die Interessen inzwischen geändert: seine Fassung steht jetzt in der Karte
      $('#dlg-interesse').close();
      C.toast(C.fehlerText(r, 'Speichern fehlgeschlagen'), true);
      return;
    }
    if (r.status !== 200) { meldung(C.fehlerText(r, 'Speichern fehlgeschlagen')); return; }
    const g = gruppen();   // eigene Stichwörter gleich als Vorschlag anbieten – bis zum nächsten Laden, dann liefert sie der Server (crm_bausteine)
    for (const w of E.b) if (!alle().some((x) => gleich(x, w))) (g.Weitere = g.Weitere || []).push(w);
    $('#dlg-interesse').close();
    C.toast(entfernen ? 'Interesse entfernt.' : 'Interesse gespeichert.');
  }

  document.addEventListener('click', (e) => {
    if (!C) return;
    const t = e.target, o = t.closest('[data-interesse]');
    if (o) { oeffnen(o.dataset.interesse === 'neu' ? null : Number(o.dataset.interesse)); return; }
    if (!E || !t.closest('#dlg-interesse')) return;
    const weg = t.closest('[data-ie-weg]'), b = t.closest('[data-ie-b]'), n = t.closest('[data-ie-nimm]');
    if (weg) { E.b.splice(Number(weg.dataset.ieWeg), 1); meldung(''); eingabeLeeren(); return; }
    if (b) {
      const w = b.dataset.ieB, i = E.b.findIndex((x) => gleich(x, w));
      if (i >= 0) { E.b.splice(i, 1); meldung(''); } else if (!nimm(w)) return;
      zeichne();
      [...document.querySelectorAll('#ie-gruppen [data-ie-b]')].find((x) => x.dataset.ieB === w)?.focus();   // Tastatur: der Knopf behält den Fokus
      return;
    }
    if (n) { if (nimm(n.dataset.ieNimm)) eingabeLeeren(); return; }
    if (t.closest('#ie-entfernen')) {
      const kn = $('#ie-entfernen');
      if (!kn.dataset.sicher) { kn.dataset.sicher = '1'; kn.textContent = 'Wirklich entfernen?'; return; }   // zweiter Klick entfernt – nicht der eines Doppelklicks
      if (e.detail < 2) speichern(true);
    }
  });
  document.addEventListener('input', (e) => {
    if (e.target.id !== 'ie-wort' || !E) return;
    const v = e.target.value;
    if (v.includes(',')) { teilen(); return; }
    // Leerzeichen nach einem bekannten Baustein übernimmt ihn – außer ein längerer beginnt genauso („Dry“ → „Dry Aged“)
    const t = v.trim(), n = SU.norm(t);
    if (/\s$/.test(v) && t && alle().some((w) => SU.norm(w) === n) && !alle().some((w) => SU.norm(w).startsWith(n + ' '))) { if (nimm(t)) e.target.value = ''; zeichne(); return; }
    vorschlag();
  });
  document.addEventListener('keydown', (e) => {
    if (e.target.id !== 'ie-wort' || !E) return;
    const t = e.target.value.trim();
    if (e.key === 'Backspace' && !e.target.value && E.b.length) { E.b.pop(); meldung(''); zeichne(); return; }
    if (e.key !== 'Enter') return;
    e.preventDefault();   // Enter übernimmt den ersten Vorschlag bzw. das eigene Stichwort; im leeren Feld speichert es
    if (!t) { speichern(); return; }
    if (t.includes(',')) { teilen(true); return; }
    if (nimm(treffer(t)[0] || t)) eingabeLeeren();
  });
  document.addEventListener('submit', (e) => { if (e.target.id === 'interesse-form') { e.preventDefault(); if (E) speichern(); } });

  window.STAFL_CRM_INTERESSEN = { karte, pillen };
})();
