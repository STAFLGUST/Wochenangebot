/* STAFL-Plattform · Sicherheit – Reiter „Abwehr“ (Abwehrzentrale, app/api/lib/abwehr.php und abwehr-waechter.php):
   Abwehrstufe, Vorfälle mit Bewertung, Mengen je Gruppe gegen das Übliche, Zustand des Servers, gelernte Merkmale und Wiederholungstäter, Quellen.
   Zeigt an und löst aus; gerechnet, gelernt und geprüft wird nur auf dem Server (GR-103). Hilfen über die Brücke
   window.STAFL_SIC (sicherheit.js, das vor dieser Datei lädt). Texte vom Server – auch Angaben von Angreifern – nur maskiert. */
(() => {
  'use strict';
  const { S, $, esc, icon, zahl, plural, land, sekZeit, punkt, karte, leer, block, dialog, dialogZu, dKopf, dFuss, aufruf, api, lauf, toast } = window.STAFL_SIC;
  const STUFE = [['Normal', 'Sperren nach den eingestellten Werten'], ['Erhöht', 'Sperre schon nach drei Treffern'], ['Hoch', 'nach drei Treffern, mindestens sechs Stunden']];
  const KLASSE = ['ok', 'warn', 'bad'];
  const ZUSTAND = { fest: ['bestätigt', 'bad'], aus: ['abgelehnt', ''] };
  const host = $('#tab-abwehr');
  let A = null;

  const zustand = (m) => {
    const [text, art] = ZUSTAND[m.zustand] || (m.wirkt ? ['wirkt', 'warn'] : [`${m.adressen} von ${A.merkmalAb} Adressen`, 'info']);
    return `<span class="sic-pille ${art}">${esc(text)}</span>`;
  };
  function stufeHtml() {
    const s = A.stufe;
    const lage = !A.lernt ? 'Die lernende Abwehr ist ausgeschaltet. Es gelten nur die festen Firewall-Einstellungen.'
      : A.hand ? `Von ${esc(A.von)} gesetzt bis ${esc(sekZeit(A.hand))} Uhr. So lange ändert sich die Stufe nicht von selbst.`
      : s ? `${esc(A.grund)}. Endet ${esc(sekZeit(A.bis))} Uhr, wenn nichts Neues dazukommt.` : 'Kein Anlass. Bei einem Angriff steigt die Stufe von selbst und fällt nach einer Stunde Ruhe zurück.';
    return `<section class="sic-block sic-glas ab-stufe ${A.lernt ? KLASSE[s] : ''}" aria-label="Abwehrstufe">
      <div class="sic-bkopf"><h3>Abwehrstufe</h3>${S.rechte.admin && A.lernt ? '<button type="button" class="btn sm" data-ab="stufe">Stufe setzen …</button>' : ''}</div>
      <ol class="ab-skala">${STUFE.map(([n, t], i) => `<li class="${KLASSE[i]}${A.lernt && i === s ? ' an' : ''}"${A.lernt && i === s ? ' aria-current="true"' : ''}><strong>${n}</strong><span>${t}</span></li>`).join('')}</ol>
      <p class="sic-hinweis">${lage}</p></section>`;
  }
  const vorfall = (v) => `<li class="ab-vorfall${v.status === 'neu' ? ' neu' : ''}">${punkt(KLASSE[v.stufe] === 'ok' ? 'warn' : KLASSE[v.stufe])}
      <div><strong>${esc(v.titel)}</strong><p>${esc(v.text)}</p>
        <span class="sub">${esc(sekZeit(v.t))} Uhr${v.n > 1 ? ` · ${zahl(v.n)}-mal seit ${esc(sekZeit(v.s))} Uhr` : ''}${v.adr.length ? ` · <span class="mono-s">${v.adr.slice(0, 3).map(esc).join(', ')}</span>` : ''}${v.wer ? ` · ${v.status === 'fehlalarm' ? 'Fehlalarm' : 'gesehen'} (${esc(v.wer)})` : ''}</span></div>
      ${S.rechte.admin && v.status === 'neu' ? `<div class="sic-knoepfe"><button type="button" class="btn sm" data-ab="gesehen" data-id="${esc(v.id)}">Gesehen</button><button type="button" class="btn sm" data-ab="fehlalarm" data-id="${esc(v.id)}">Fehlalarm</button></div>` : ''}</li>`;

  // Zustand des Servers: Karte über die ganze Breite unter den Mengen
  const serverHtml = (s) => karte(s.stufe, 'Server', esc(s.wert), `${s.zeilen.map((z) => `<span class="ab-zeile">${s.befehl ? '' : punkt(z.stufe)}<span>${esc(z.text)}</span></span>`).join('')}${s.befehl ? `<code class="ab-befehl">${esc(s.befehl)}</code>` : ''}`);

  function zeichnen() {
    const gruppen = A.gruppen.map((g) => karte((g.grenze && g.h1 >= g.grenze) || (['technik', 'virus'].includes(g.key) && g.h24) ? 'warn' : 'ok', g.label, zahl(g.h24),
      `in 24 Stunden<br>${zahl(g.t7)} in 7 Tagen<br>${zahl(g.h1)} in der letzten Stunde${g.grenze ? `, auffällig ab ${zahl(g.grenze)}` : ''}`));
    const merkmale = A.merkmale.map((m, i) => `<tr class="${S.rechte.admin ? 'sic-klick' : ''}"${S.rechte.admin ? ` data-merkmal="${i}" tabindex="0"` : ''}><td><div class="sic-nm mono-s">${esc(m.wert)}</div><div class="sub">${esc(m.name)}</div></td><td class="num-s">${zahl(m.adressen)}</td><td>${zustand(m)}</td></tr>`).join('');
    const taeter = A.wiederholung.map((t) => `<tr><td class="mono-s">${esc(t.ip)}${t.cc ? `<div class="sub">${esc(land(t.cc))}</div>` : ''}</td><td class="num-s">${zahl(t.n)}</td><td>${esc(t.grund)}<div class="sub">${esc(sekZeit(t.zuletzt))} Uhr</div></td>${S.rechte.admin ? `<td class="act"><button type="button" class="btn sm" data-ab="sperren" data-ip="${esc(t.ip)}">Sperren …</button></td>` : ''}</tr>`).join('');
    const quellen = A.quellen.map((q) => `<tr><td class="lv-h">${punkt(q.stufe)}</td><td>${esc(q.name)}</td><td>${esc(q.text)}</td><td class="num-s">${q.t ? esc(sekZeit(Date.parse(q.t) / 1000)) : '—'}</td></tr>`).join('');
    const offen = A.vorfaelle.filter((v) => v.status === 'neu').length;
    host.innerHTML = `${stufeHtml()}
      <div class="sic-karten ab-gruppen">${gruppen.join('')}${serverHtml(A.server)}</div>
      ${block(`Vorfälle${offen ? ` <span class="sic-pille warn">${zahl(offen)} offen</span>` : ''}`, A.vorfaelle.length ? `<ul class="ab-vorfaelle">${A.vorfaelle.map(vorfall).join('')}</ul>` : leer('Bisher ist nichts Ungewöhnliches aufgefallen.'))}
      <div class="sic-zwei">
        ${block('Gelernte Merkmale', merkmale ? `<div class="sic-tabrahmen"><table class="sic-tabelle"><thead><tr><th>Merkmal</th><th class="num-s">Adressen</th><th>Zustand</th></tr></thead><tbody>${merkmale}</tbody></table></div>
          <p class="sic-hinweis">Ein Merkmal sperrt nie allein: Wer es trägt, ist schon nach drei eigenen Treffern gesperrt. Gewöhnliche Browser und Mailprogramme werden nicht gelernt.</p>` : leer('Noch nichts gelernt. Gelernt wird aus gesperrten Adressen.'))}
        ${block(`Mehrfach gesperrt <span class="sub">${plural(A.adressenGemerkt, 'Adresse', 'Adressen')} gemerkt</span>`, taeter ? `<div class="sic-tabrahmen"><table class="sic-tabelle"><thead><tr><th>Adresse</th><th class="num-s">Sperren</th><th>Zuletzt wegen</th>${S.rechte.admin ? '<th><span class="sr-only">Aktion</span></th>' : ''}</tr></thead><tbody>${taeter}</tbody></table></div>
          <p class="sic-hinweis">Automatisch wird höchstens einen Tag gesperrt. Länger sperren Sie von Hand.</p>`
          : leer('Keine Adresse wurde mehr als einmal gesperrt.'))}
      </div>
      ${block('Was hier zusammenläuft', `<div class="sic-tabrahmen"><table class="sic-tabelle"><thead><tr><th class="lv-h"><span class="sr-only">Zustand</span></th><th>Quelle</th><th>Stand</th><th class="num-s">zuletzt</th></tr></thead><tbody>${quellen}</tbody></table></div>
        <p class="sic-hinweis">Aufbewahrt werden die Ereignisse ${zahl(A.tage)} Tage. Einzeln stehen sie unter „Ereignisse“, Art „Abwehr“.</p>`, '<button type="button" class="btn sm" data-ab="ereignisse">Ereignisse ansehen</button>')}`;
  }
  async function laden() {
    if (!A) host.innerHTML = '<div class="sic-laden"><span class="sic-spinner"></span>Abwehr wird geladen …</div>';
    A = (await api('sicherheit_abwehr')).abwehr;
    zeichnen();
  }
  const uebernehmen = (r) => { A = r.abwehr; zeichnen(); };

  function stufeDialog() {
    dialog(`${dKopf('Abwehrstufe setzen', 'gilt sofort für alle Seiten')}<div class="sic-dinhalt">
        <div class="sic-felder zwei"><label class="sic-feld">Stufe<select id="ab-stufe">${STUFE.map(([n], i) => `<option value="${i}"${i === (A.stufe || 1) ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
          <label class="sic-feld">Dauer<select id="ab-stunden">${[1, 4, 12, 24].map((h) => `<option value="${h}">${h === 1 ? '1 Stunde' : h === 24 ? '1 Tag' : h + ' Stunden'}</option>`).join('')}</select></label></div>
        <p class="sic-hinweis">Kunden und Mitarbeiter arbeiten unverändert weiter. Schneller gesperrt werden nur Adressen, die Angriffsmuster senden oder nach Schwachstellen suchen.</p></div>
      ${dFuss('<button type="button" class="btn" data-d="zu">Abbrechen</button><button type="submit" class="btn primary">Setzen</button>')}`,
    { handler: async (a) => {
      if (a !== 'submit') return;
      uebernehmen(await aufruf('sicherheit_abwehr_stufe', { body: { stufe: +$('#ab-stufe').value, stunden: +$('#ab-stunden').value } }));
      dialogZu(); toast(`Abwehrstufe: ${STUFE[A.stufe][0]}.`);
    } });
  }
  function merkmalDialog(m) {
    const knopf = (z, text, art = '') => (m.zustand === z ? '' : `<button type="button" class="btn ${art}" data-d="${z}">${text}</button>`);
    dialog(`${dKopf(m.wert, esc(m.name))}<div class="sic-dinhalt"><dl class="sic-dl">
        <dt>Zustand</dt><dd>${zustand(m)}</dd><dt>Gesperrte Adressen</dt><dd>${zahl(m.adressen)}</dd><dt>Zuletzt</dt><dd>${esc(sekZeit(m.zuletzt))} Uhr</dd></dl>
        <p class="sic-hinweis">${m.art === 'ua' ? 'Diese Programmkennung hatten mehrere gesperrte Adressen gemeinsam. Lehnen Sie sie ab, wenn ein eigenes Programm so heißt, zum Beispiel eine Überwachung.' : 'Diese Funktion gibt es hier nicht. Gesperrte Adressen haben sie trotzdem aufgerufen.'}</p></div>
      ${dFuss(`<button type="button" class="btn" data-d="zu">Schließen</button>${knopf('auto', 'Wieder selbst lernen')}${knopf('aus', 'Ablehnen')}${knopf('fest', 'Bestätigen', 'primary')}`)}`,
    { fokus: '.sic-dfuss [data-d="zu"]', handler: async (z) => {
      if (!['auto', 'aus', 'fest'].includes(z)) return;
      uebernehmen(await aufruf('sicherheit_abwehr_merkmal', { body: { art: m.art, wert: m.wert, zustand: z } }));
      dialogZu(); toast({ auto: 'Das Merkmal lernt wieder selbst.', aus: 'Abgelehnt. Das Merkmal zählt nicht mehr.', fest: 'Bestätigt.' }[z]);
    } });
  }
  host.addEventListener('click', (e) => {
    const m = e.target.closest('[data-merkmal]');
    if (m) { merkmalDialog(A.merkmale[+m.dataset.merkmal]); return; }
    const b = e.target.closest('[data-ab]');
    if (!b) return;
    if (b.dataset.ab === 'stufe') stufeDialog();
    if (b.dataset.ab === 'sperren') window.STAFL_SIC.sperrDialog(b.dataset.ip);
    if (b.dataset.ab === 'ereignisse') window.STAFL_SIC.ereignisseZeigen('abwehr');
    if (b.dataset.ab === 'gesehen' || b.dataset.ab === 'fehlalarm') lauf(b, async () => {
      const lernt = (A.vorfaelle.find((v) => v.id === b.dataset.id) || {}).lernt;
      uebernehmen(await api('sicherheit_abwehr_vorfall', { body: { id: b.dataset.id, status: b.dataset.ab } }));
      toast(b.dataset.ab === 'gesehen' ? 'Als gesehen vermerkt.' : `Als Fehlalarm vermerkt.${lernt ? ' Dieser Anlass meldet sich 30 Tage lang erst bei doppelter Menge.' : ''}`);
    });
  });
  host.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('[data-merkmal]')) merkmalDialog(A.merkmale[+e.target.dataset.merkmal]); });
  window.STAFL_SIC.LADEN.abwehr = laden;
})();
