/* ==========================================================================
   Wochenangebot – Eingabebereich, Importzentrale (Verwaltung → Import, Roadmap 10b)
   Ein Ablauf für alle Importe: Importart wählen → Datei wählen → Vorschau → übernehmen → Ergebnis.
   Welche Importarten es gibt und wer sie nutzen darf, sagt der Server (Aktion import_arten, Registrierung beim
   Daten-Eigentümer). Die Datei liest der Leser des Eigentümers (window.WA.importLeser – aus admin.js bzw.
   admin-verwaltung.js, dieselben Leser wie beim Import an Ort und Stelle); hier wird nur einheitlich geprüft, ob Dateityp,
   Kodierung und Inhalt überhaupt passen. Vorschau und Übernahme macht der Server (import_pruefen, import_uebernehmen).
   Große Dateien (Importart „inTeilen“): Der Leser liefert zusätzlich Teile; die Vorschau nennt die nötigen, die werden vor
   der Übernahme einzeln geschickt (import_teil) – jede Anfrage bleibt klein, übernommen wird erst mit import_uebernehmen.
   Liste: Gruppen nach Bereich (Stammdaten, Angebot und Bestand, Personal, Controlling), je Import eine Zeile (Kurztext „kurz“).
   Klick auf einen Import klappt darunter sein Ablagefenster auf (Datei hineinziehen oder auswählen, Beschreibung, Format);
   immer nur eines offen. Drag & Drop: Datei auf eine Zeile oder ins offene Fenster → dieser Import; auf eine Vorschau
   gezogen → ersetzt die Datei desselben Imports.
   Eigene Darstellung: Liefert die Vorschau „details“ und hat der Eigentümer eine Darstellung registriert
   (window.WA.importDarstellung[art] = { html(ctx), binden(root, ctx) }), zeigt sie die Vorschau statt Zahlen und Zeilen;
   Optionen vom Typ „liste“ setzt nur sie (ctx.setzen → neue Vorschau, die bisherige bleibt bis dahin abgeblendet stehen).
   Kopf, Optionen, Fuß und Übernahme bleiben einheitlich; „fuss“ und „knopf“ der Vorschau beschriften den Fuß.
   Exporte: Dateien für andere Programme (heute: Preise für WinAB) stehen als letzte Gruppe „Export“ in derselben Liste.
   Der Eigentümer meldet sie an (window.WA.importExporte[id] = { name, kurz, beschreibung, format, recht, start() }) und
   erzeugt die Datei selbst; die Zentrale zeigt nur die Zeile (mit allen Rechten aus „recht“, wie bei den Importarten Fachrecht
   und Modulzugang des Eigentümers) und sperrt den Knopf, solange start() läuft.
   Vertrag: docs/plattform/schnittstellen/import.md
   ========================================================================== */
(function () {
  'use strict';
  const W = window.WA;
  const { $, api, esc, icon, toast, plural, fmtInt, may, setView } = W;

  /* Nur für die Anzeige des Menüpunkts (die Rechte prüft der Server je Importart, GR-103): Rechte der registrierten
     Importarten. Der Test „importzentrale“ prüft, dass die Liste zu import_arten passt. */
  const RECHTE = ['kunden.bearbeiten', 'stammdaten.bearbeiten', 'bestand.importieren', 'preisverlauf.bearbeiten', 'angebot.bearbeiten', 'hr.verwalten',
    'controlling.umsatz_importieren', 'controlling.arbeitszeit_importieren'];
  W.importExporte = W.importExporte || {};   // Exporte der Eigentümer (z. B. module/angebot/winab-export.js)
  const exporte = () => Object.entries(W.importExporte).filter(([, x]) => x.recht.every(may));
  W.importSichtbar = () => RECHTE.some((p) => may(p)) || exporte().length > 0;

  const maxBytes = (art) => (art.maxMb || 30) * 1024 * 1024;   // je Importart (Server: maxMb, Standard 30 MB)
  /* Kennung eines Importlaufs mit Teilen: 32 Hex-Zeichen, zufällig */
  const neueKennung = () => [...crypto.getRandomValues(new Uint8Array(16))].map((x) => x.toString(16).padStart(2, '0')).join('');
  const ART_LABEL = { neu: 'Neu', geaendert: 'Geändert', entfaellt: 'Entfällt', fehler: 'Fehler' };
  const SCHRITTE = ['Importart', 'Datei', 'Vorschau', 'Ergebnis'];
  let arten = null;        // Importarten des Nutzers (Server)
  let lauf = null;         // { art, dateien, quelle, gelesen, optionen, vorschau, ergebnis, schritt, fehler, filter, busy, aktualisiert, darst }
  W.importDarstellung = W.importDarstellung || {};   // Darstellungen der Eigentümer (z. B. admin-preisimport.js)
  let offen = '';          // Importart mit aufgeklapptem Ablagefenster (Liste)
  const view = () => $('#view-importe');

  /* ---------- Einheitliche Vorprüfung der Datei (Dateityp, Kodierung, leer) – vor dem Leser des Eigentümers ---------- */
  const endung = (name) => ((/\.([a-z0-9]+)$/i.exec(name) || [])[1] || '').toLowerCase();
  const istZip = (b) => b[0] === 0x50 && b[1] === 0x4b;
  const istOle = (b) => b[0] === 0xd0 && b[1] === 0xcf && b[2] === 0x11 && b[3] === 0xe0;
  const istBiff = (b) => b.length > 2 && [0x09, 0x0209, 0x0409, 0x0809].includes(b[0] | (b[1] << 8));
  function utf16(b) {
    if ((b[0] === 0xff && b[1] === 0xfe) || (b[0] === 0xfe && b[1] === 0xff)) return true;
    let nul = 0;
    for (let i = 0; i < b.length; i++) if (b[i] === 0) nul++;
    return b.length > 16 && nul / b.length > 0.2;
  }
  const typText = (art) => art.dateien.map((d) => '.' + d).join(', ');
  async function dateiPruefen(art, file) {
    const ext = endung(file.name);
    if (!art.dateien.includes(ext)) throw new Error(`Falsche Datei: „${file.name}“ – erwartet wird ${art.kodierung || typText(art)}.`);
    if (file.size === 0) throw new Error(`Die Datei „${file.name}“ ist leer.`);
    if (file.size > maxBytes(art)) throw new Error(`Die Datei „${file.name}“ ist größer als ${art.maxMb || 30} MB.`);
    const kopf = new Uint8Array(await file.slice(0, 4096).arrayBuffer());
    if (ext === 'csv') {
      if (istZip(kopf) || istOle(kopf)) throw new Error(`Falsche Datei: „${file.name}“ ist eine Excel-Datei, erwartet wird CSV (${art.kodierung}). In Excel „Speichern unter → CSV (Trennzeichen-getrennt)“ wählen.`);
      if (utf16(kopf)) throw new Error(`Falsche Kodierung: „${file.name}“ ist als UTF-16 („Unicode-Text“) gespeichert. Erwartet: ${art.kodierung}. Bitte als „CSV (Trennzeichen-getrennt)“ oder „CSV UTF-8“ speichern.`);
      if (kopf.includes(0)) throw new Error(`Falsche Datei: „${file.name}“ ist keine Textdatei (CSV).`);
      const text = new TextDecoder('windows-1252').decode(await file.arrayBuffer());
      if (!/[^\s﻿ï»¿;"]/.test(text)) throw new Error(`Die Datei „${file.name}“ ist leer.`);
    } else if (ext === 'xls') {
      if (!istOle(kopf) && !istBiff(kopf) && !istZip(kopf)) throw new Error(`Falsche Datei: „${file.name}“ ist keine Excel-Datei (${art.kodierung}).`);
    } else if (!istZip(kopf)) {
      throw new Error(`Falsche Datei: „${file.name}“ ist keine Excel-Arbeitsmappe (${art.kodierung}). Ältere .xls-Dateien bitte in Excel als „Excel-Arbeitsmappe (.xlsx)“ speichern.`);
    }
  }

  /* ---------- Darstellung ---------- */
  function schritte(n) {
    return `<ol class="imp-schritte" aria-label="Ablauf">${SCHRITTE.map((s, i) => `<li${i === n ? ' aria-current="step"' : i < n ? ' class="fertig"' : ''}>${s}</li>`).join('')}</ol>`;
  }
  /* Gruppen der Liste nach dem Eigentümer der Daten (unbekannte Bereiche: eigene Gruppe mit ihrem Namen) */
  const GRUPPE = { verwaltung: 'Stammdaten', bestand: 'Angebot und Bestand', angebot: 'Angebot und Bestand', hr: 'Personal', controlling: 'Controlling' };
  const formatName = (art) => [art.dateien.includes('csv') ? 'CSV' : '', art.dateien.some((d) => d !== 'csv') ? 'Excel' : ''].filter(Boolean).join(' / ');
  const darfAblegen = (art) => art.verfuegbar && art.ablauf === 'zentrale';
  function zeileHTML(a) {
    const auf = offen === a.id && darfAblegen(a);
    const knopf = !a.verfuegbar ? `<span class="st-warn">${a.wartung ? 'Pausiert: Wartungsarbeiten' : 'Nicht verfügbar'}</span>`
      : a.ablauf === 'editor' ? `<button type="button" class="btn sm imp-editor" data-imp-editor="${esc(a.id)}" aria-label="Im Angebotseditor öffnen: ${esc(a.name)}"><span class="imp-knopftext">Im Angebotseditor</span>${icon('link', 'sm')}</button>`
      : `<button type="button" class="btn sm${auf ? ' imp-auf' : ''}" data-imp-waehlen="${esc(a.id)}" aria-expanded="${auf}" aria-controls="imp-f-${esc(a.id)}"
           aria-label="${auf ? 'Schließen' : (a.mehrere ? 'Dateien' : 'Datei') + ' wählen'}: ${esc(a.name)}">${icon(auf ? 'up' : 'upload', 'sm')}<span class="imp-knopftext">${auf ? 'Schließen' : a.mehrere ? 'Dateien wählen' : 'Datei wählen'}</span></button>
         <input type="file" hidden data-imp-datei="${esc(a.id)}" accept="${esc(a.dateien.map((d) => '.' + d).join(','))}"${a.mehrere ? ' multiple' : ''}>`;
    const fenster = auf ? `<div class="imp-fenster" id="imp-f-${esc(a.id)}" role="group" aria-label="${esc(a.name)}: Datei ablegen">
        <div class="imp-ablage">${icon('upload')}
          <b>${a.mehrere ? 'Dateien' : 'Datei'} hierher ziehen</b>
          <span>oder <button type="button" class="btn sm primary" data-imp-auswahl="${esc(a.id)}">${a.mehrere ? 'Dateien auswählen' : 'Datei auswählen'}</button></span>
          <small>${esc(a.beschreibung)} · ${esc(a.kodierung || typText(a))}${a.mehrere ? ' · mehrere Dateien möglich' : ''}${a.bestaetigung ? ' · Übernahme mit Passwortbestätigung' : ''}</small>
        </div></div>` : '';
    return `<div class="imp-art${auf ? ' offen' : ''}" data-art="${esc(a.id)}"${darfAblegen(a) ? ' data-ablage="1"' : ''}>
        <div class="imp-zeile"><div class="imp-text"><h3>${esc(a.name)}${a.bestaetigung ? `<span class="imp-schloss" title="Übernahme mit Passwortbestätigung" role="img" aria-label="Übernahme mit Passwortbestätigung">${icon('lock', 'sm')}</span>` : ''}</h3>
          <p title="${esc(a.beschreibung)}">${esc(a.kurz || a.beschreibung)}</p></div>
        <span class="imp-format" title="${esc(a.kodierung || typText(a))}${a.mehrere ? ' · mehrere Dateien möglich' : ''}">${formatName(a)}</span>
        <div class="imp-aktion">${knopf}</div></div>${fenster}
      </div>`;
  }
  /* Zeile eines Exports: wie ein Import, aber ohne Ablagefenster – der Knopf lädt die Datei des Eigentümers herunter */
  const exportHTML = ([id, x]) => `<div class="imp-art" data-export="${esc(id)}">
        <div class="imp-zeile"><div class="imp-text"><h3>${esc(x.name)}</h3><p title="${esc(x.beschreibung)}">${esc(x.kurz)}</p></div>
        <span class="imp-format">${esc(x.format)}</span>
        <div class="imp-aktion"><button type="button" class="btn sm" data-imp-export="${esc(id)}" aria-label="Herunterladen: ${esc(x.name)}">${icon('download', 'sm')}<span class="imp-knopftext">Herunterladen</span></button></div></div>
      </div>`;
  /* Ablagefenster auf- bzw. zuklappen (immer nur eines offen) */
  function umschalten(id) {
    offen = offen === id ? '' : id;
    renderListe();
    const z = offen && view().querySelector(`.imp-art[data-art="${offen}"]`);
    if (z) { z.scrollIntoView({ block: 'nearest' }); z.querySelector('[data-imp-auswahl]')?.focus(); }
    else view().querySelector(`[data-imp-waehlen="${id}"]`)?.focus();
  }
  function renderListe() {
    const h = view(), ex = exporte();
    if (!arten.length && !ex.length) { h.innerHTML = '<div class="ed-empty"><h3>Keine Importe verfügbar</h3><p>Für Importe fehlt Ihnen die Berechtigung. Bitte an einen Administrator wenden.</p></div>'; return; }
    const gruppen = new Map();
    for (const a of arten) {
      const g = GRUPPE[a.eigentuemer] || a.eigentuemerName;
      if (!gruppen.has(g)) gruppen.set(g, []);
      gruppen.get(g).push(a);
    }
    h.innerHTML = `${arten.length ? '<p class="imp-intro">Import anklicken und die Datei hineinziehen oder auswählen – die Vorschau zeigt vor dem Übernehmen, was neu ist, sich ändert oder entfällt. Jede Übernahme steht im Protokoll.</p>' : ''}
      <div class="imp-liste">${[...gruppen].map(([g, liste]) => `<section class="imp-gruppe" aria-labelledby="imp-g-${esc(liste[0].id)}">
        <h2 id="imp-g-${esc(liste[0].id)}">${esc(g)}</h2>${liste.map(zeileHTML).join('')}</section>`).join('')}
        ${ex.length ? `<section class="imp-gruppe" aria-labelledby="imp-g-export"><h2 id="imp-g-export">Export</h2>${ex.map(exportHTML).join('')}</section>` : ''}</div>
      ${arten.some((a) => a.bestaetigung) ? `<p class="imp-hinweis">${icon('lock', 'sm')}Übernahme mit Passwortbestätigung</p>` : ''}`;
  }

  function kopf(titel) {
    const l = lauf;
    const datei = l.dateien.length === 1 ? l.dateien[0].name : plural(l.dateien.length, 'Datei', 'Dateien');
    return `<div class="imp-kopf"><div><h2 id="imp-titel">${esc(l.art.name)} importieren</h2><p>${esc(datei)}${l.gelesen ? ` · ${plural(l.gelesen.zeilen, 'Eintrag', 'Einträge')} gelesen` : ''}${titel ? ' · ' + esc(titel) : ''}</p></div>
      <button type="button" class="btn sm ghost" data-imp="liste">${icon('undo', 'sm')}Alle Importe</button></div>`;
  }
  function optionenHTML() {
    const ops = lauf.art.optionen.filter((o) => o.typ !== 'liste');   // „liste“ setzt die Darstellung des Eigentümers
    if (!ops.length) return '';
    return `<div class="imp-optionen">${ops.map((o) => o.typ === 'datum'
      ? `<label class="fld sm"><span>${esc(o.label)}</span><input type="date" data-imp-opt="${esc(o.id)}" value="${esc(lauf.optionen[o.id] || '')}"${o.pflicht ? ' required' : ''}></label>`
      : o.typ === 'auswahl'   // feste Werte des Eigentümers (z. B. Angebotswoche)
        ? `<label class="fld sm imp-auswahl"><span>${esc(o.label)}</span><select data-imp-opt="${esc(o.id)}">${(o.werte || []).map((w) => `<option value="${esc(w.wert)}"${w.wert === lauf.optionen[o.id] ? ' selected' : ''}>${esc(w.text)}</option>`).join('')}</select></label>`
        : `<label class="check"><input type="checkbox" data-imp-opt="${esc(o.id)}"${lauf.optionen[o.id] ? ' checked' : ''}> ${esc(o.label)}</label>`).join('')}</div>`;
  }
  /* Zeilen der Vorschau: Fehler aus dem Leser (Datei) + Ergebnis des Servers */
  function alleZeilen() {
    const lf = (lauf.gelesen.fehler || []).map((f) => ({ art: 'fehler', zeile: f.zeile ?? null, schluessel: f.schluessel || '', name: f.datei || '', text: f.text }));
    return lf.concat(lauf.vorschau.zeilen).sort((a, b) => (a.art === 'fehler' && b.art === 'fehler' ? (a.zeile ?? 1e9) - (b.zeile ?? 1e9) : 0));
  }
  function zahlen() {
    const z = { ...lauf.vorschau.zahlen };
    z.fehler += (lauf.gelesen.fehler || []).length;
    return z;
  }
  function zahlenHTML(z, ids) {
    return `<div class="imp-zahlen">${['neu', 'geaendert', 'entfaellt', 'fehler'].map((k) => `<div class="${k}${z[k] ? ' hat' : ''}"><span>${ART_LABEL[k]}</span><strong${ids ? ` id="imp-${k}"` : ''}>${fmtInt.format(z[k])}</strong></div>`).join('')}</div>
      <p class="imp-gleich">${fmtInt.format(z.unveraendert)} unverändert</p>`;
  }
  function zeilenHTML() {
    const alle = alleZeilen();
    const f = lauf.filter;
    const list = f === 'alle' ? alle : alle.filter((x) => x.art === f);
    const gekuerzt = lauf.vorschau.zeilenGesamt > lauf.vorschau.zeilen.length;
    const zaehl = (k) => alle.filter((x) => x.art === k).length;
    const seg = `<div class="seg txt imp-filter" role="group" aria-label="Zeilen filtern">${['alle', 'neu', 'geaendert', 'entfaellt', 'fehler'].map((k) => `<button type="button" data-imp-filter="${k}" aria-pressed="${f === k}">${k === 'alle' ? 'Alle' : ART_LABEL[k]}${k === 'alle' ? '' : ` ${zaehl(k)}`}</button>`).join('')}</div>`;
    if (!alle.length) return '';
    return `${seg}<div class="gcard"><table class="etab imp-tab"><thead><tr><th class="imp-z">Zeile</th><th class="imp-a">Änderung</th><th>Eintrag</th></tr></thead><tbody id="imp-zeilen">${list.length ? list.map((x) => `
        <tr data-imp-art="${x.art}"><td class="imp-z">${x.zeile != null ? fmtInt.format(x.zeile) : '—'}</td><td class="imp-a"><span class="imp-badge ${x.art}">${ART_LABEL[x.art]}</span></td>
        <td>${x.schluessel ? `<span class="imp-k">${esc(x.schluessel)}</span>` : ''}${esc(x.name)}${x.text ? `<div class="sub">${esc(x.text)}</div>` : ''}</td></tr>`).join('')
      : '<tr><td colspan="3" class="imp-leer">Keine Zeilen in dieser Auswahl.</td></tr>'}</tbody></table></div>
      ${gekuerzt ? `<p class="hint">Angezeigt werden die ersten ${fmtInt.format(lauf.vorschau.zeilen.length)} von ${fmtInt.format(lauf.vorschau.zeilenGesamt)} geänderten oder fehlerhaften Zeilen; die Zahlen oben zählen alle.</p>` : ''}`;
  }
  function hinweiseHTML(list) {
    return list.length ? `<ul class="issues imp-hinweise">${list.map((x) => `<li class="${x.stufe === 'warn' ? 'warn' : 'info'}"><span class="lvl">${x.stufe === 'warn' ? 'Prüfen' : 'Info'}</span><span>${esc(x.text)}</span></li>`).join('')}</ul>` : '';
  }
  /* Eigene Darstellung des Eigentümers für diese Vorschau (nur mit „details“) und was sie bekommt */
  const darstellung = (l) => (l.vorschau && l.vorschau.details && W.importDarstellung[l.art.id]) || null;
  function kontext(l) {
    return { details: l.vorschau.details, vorschau: l.vorschau, optionen: l.optionen, zustand: l.darst || (l.darst = {}), zahlen: zahlen(),
      fehler: alleZeilen().filter((x) => x.art === 'fehler'), leserHinweise: l.gelesen.hinweise || [], hinweiseHTML, aktualisiert: !!l.aktualisiert,
      setzen: (id, wert) => { if (lauf !== l || l.busy) return; l.optionen[id] = wert; pruefen(true, true); } };
  }
  function renderLauf() {
    const l = lauf, h = view();
    if (l.schritt === 'lesen' || (l.schritt === 'vorschau' && !l.vorschau)) {
      h.innerHTML = `${schritte(l.schritt === 'lesen' ? 1 : 2)}${kopf()}<div class="loading" role="status"><div class="spinner"></div>${l.schritt === 'lesen' ? 'Datei wird gelesen …' : 'Abgleich mit den gespeicherten Daten …'}</div>`;
      return;
    }
    if (l.schritt === 'fehler') {
      h.innerHTML = `${schritte(l.gelesen ? 2 : 1)}${kopf()}${l.gelesen ? optionenHTML() : ''}<div class="err-box" id="imp-fehler" role="alert">${esc(l.fehler)}</div>
        <p class="hint">Es wurde nichts übernommen.</p>
        <div class="imp-fuss"><button type="button" class="btn" data-imp="liste">Abbrechen</button><button type="button" class="btn primary" data-imp="andere">${icon('upload')}Andere Datei wählen</button></div>`;
      return;
    }
    if (l.schritt === 'fertig') {
      const z = { ...l.ergebnis.zahlen };
      z.fehler += (l.gelesen.fehler || []).length;
      const ziel = l.art.ansicht && l.art.ansicht !== 'importe' ? $('#vt-' + l.art.ansicht) : null;
      h.innerHTML = `${schritte(3)}${kopf()}
        <div class="imp-ergebnis" id="imp-ergebnis" role="status">
          <div class="sec-card ok"><span class="sec-dot"></span><div><strong>Import übernommen</strong><span>${esc(l.ergebnis.fuss ? [l.ergebnis.fuss, z.fehler ? `${fmtInt.format(z.fehler)} fehlerhafte Zeilen nicht übernommen` : ''].filter(Boolean).join(' · ')
            : [`${fmtInt.format(z.neu)} neu`, `${fmtInt.format(z.geaendert)} geändert`, `${fmtInt.format(z.entfaellt)} entfallen`, z.fehler ? `${fmtInt.format(z.fehler)} fehlerhafte Zeilen nicht übernommen` : ''].filter(Boolean).join(' · '))}</span>
            <em>Im Protokoll eingetragen${may('protokoll.sehen') ? ' (Verwaltung → Protokoll)' : ''}.</em></div></div>
          ${zahlenHTML(z, false)}
          <div class="imp-fuss">${ziel && !ziel.hidden ? `<button type="button" class="btn" data-imp="ansicht">${esc(ziel.textContent.trim())} öffnen</button>` : ''}<span class="sp"></span><button type="button" class="btn primary" data-imp="liste">Weiteren Import</button></div>
        </div>`;
      return;
    }
    // Vorschau (eigene Darstellung des Eigentümers oder einheitlich: Zahlen, Hinweise, Zeilen)
    const z = zahlen();
    const nix = !z.neu && !z.geaendert && !z.entfaellt;
    const d = darstellung(l);
    let inhalt = '', ctx = null;
    if (d) {
      try { ctx = kontext(l); inhalt = d.html(ctx); } catch (ex) { console.warn('Importdarstellung', ex); ctx = null; }   // dann einheitlich
    }
    if (!ctx) inhalt = `${zahlenHTML(z, true)}${hinweiseHTML((l.gelesen.hinweise || []).concat(l.vorschau.hinweise))}${zeilenHTML()}`;
    const v = l.vorschau;
    const text = nix ? 'Keine Änderungen – die Daten sind bereits aktuell.'
      : `${v.fuss ? `<strong>Übernehmen:</strong> ${esc(v.fuss)}.` : `Übernommen werden die neuen, geänderten und entfallenden Einträge${z.fehler ? '; Zeilen mit Fehler werden übersprungen' : ''}.`}${v.fuss && z.fehler ? ' Zeilen mit Fehler werden übersprungen.' : ''}${l.art.bestaetigung ? ' Zum Übernehmen fragt der Eingabebereich nach Ihrem Passwort.' : ''}`;
    h.innerHTML = `${schritte(2)}${kopf()}${optionenHTML()}
      <div class="imp-inhalt"${l.aktualisiert ? ' aria-busy="true"' : ''}>${inhalt}</div>
      <div class="imp-fuss${v.fuss ? ' mit-text' : ''}">
        <p class="hint" id="imp-fusstext">${text}</p>
        <p class="kerr" id="imp-err" role="alert"></p>
        <button type="button" class="btn" data-imp="liste">Abbrechen</button><button type="button" class="btn" data-imp="andere">Andere Datei</button><span class="sp"></span>
        <button type="button" class="btn primary" id="imp-ok" data-imp="ok"${nix || l.busy || l.aktualisiert ? ' disabled' : ''}>${icon('check')}${esc(v.knopf || 'Übernehmen')}</button>
      </div>`;
    if (ctx && d.binden) { try { d.binden(h, ctx); } catch (ex) { console.warn('Importdarstellung', ex); } }
    sperren(l);
  }
  /* Übernahme läuft: Optionen gesperrt. Schreibt der Server schon, auch „Abbrechen“, „Andere Datei“ und „Alle Importe“ – sie
     brächen nichts mehr ab, der Import würde trotzdem übernommen. */
  function sperren(l) {
    if (l.busy) for (const x of view().querySelectorAll('[data-imp-opt], [data-imp="ok"]')) x.disabled = true;
    if (l.schreibt) for (const x of view().querySelectorAll('[data-imp]')) x.disabled = true;
  }

  /* ---------- Ablauf ---------- */
  function datenAnfrage() {
    return { art: lauf.art.id, daten: lauf.gelesen.daten, quelle: lauf.quelle, optionen: lauf.optionen, ...(lauf.upload ? { upload: lauf.upload } : {}) };
  }
  /* Teile, die die Vorschau für die Übernahme verlangt, einzeln schicken (Fortschritt im Knopf) */
  async function teileSenden(l, btn) {
    const liste = (l.vorschau && l.vorschau.teile) || [];
    const vorrat = (l.gelesen && l.gelesen.teile) || {};
    for (let i = 0; i < liste.length; i++) {
      const k = liste[i];
      if (!(k in vorrat)) throw Object.assign(new Error(`Teil „${k}“ fehlt in der gelesenen Datei. Bitte die Datei erneut wählen.`), { status: 422 });
      btn.textContent = `Übertrage ${i + 1} von ${liste.length} …`;
      await api('import_teil', { body: { art: l.art.id, upload: l.upload, schluessel: k, daten: vorrat[k], quelle: l.quelle } });
      if (lauf !== l) return false;
    }
    return true;
  }
  async function lesen() {
    const l = lauf;
    l.schritt = 'lesen'; l.gelesen = null; l.vorschau = null; renderLauf();
    try {
      for (const f of l.dateien) await dateiPruefen(l.art, f);
      const leser = W.importLeser && W.importLeser[l.art.id];
      if (!leser) throw new Error('Für diese Importart ist im Eingabebereich kein Leser geladen. Bitte die Seite neu laden.');
      l.gelesen = await leser.lesen(l.dateien);
      for (const o of l.art.optionen) {
        if (o.id in l.optionen) continue;
        const v = l.gelesen.optionen && o.id in l.gelesen.optionen ? l.gelesen.optionen[o.id] : (o.standard ?? (o.typ === 'schalter' ? false : o.typ === 'liste' ? [] : ''));
        l.optionen[o.id] = Array.isArray(v) ? [...v] : v;
      }
    } catch (ex) {
      if (lauf !== l) return;
      l.schritt = 'fehler'; l.fehler = ex.message || String(ex); renderLauf(); return;
    }
    if (lauf === l) await pruefen();
  }
  /* sanft: Option aus der eigenen Darstellung geändert – die bisherige Vorschau bleibt abgeblendet stehen (kein Springen,
     Übernehmen gesperrt), bis die neue da ist; bei schnellem Umschalten gilt nur die letzte Anfrage. */
  async function pruefen(nochmal = true, sanft = false) {
    const l = lauf;
    const fehlt = l.art.optionen.find((o) => o.pflicht && (!l.optionen[o.id] || (Array.isArray(l.optionen[o.id]) && !l.optionen[o.id].length)));
    const nr = l.pruefNr = (l.pruefNr || 0) + 1;
    sanft = sanft && !!l.vorschau && l.schritt === 'vorschau';
    l.schritt = 'vorschau';
    if (sanft) l.aktualisiert = true; else { l.vorschau = null; l.aktualisiert = false; }
    if (fehlt) { l.schritt = 'fehler'; l.aktualisiert = false; l.fehler = `Bitte „${fehlt.label}“ angeben.`; renderLauf(); return; }
    renderLauf();
    try {
      const r = await api('import_pruefen', { body: datenAnfrage() });
      if (lauf !== l || l.pruefNr !== nr) return;
      l.vorschau = r; l.aktualisiert = false;
      if (!sanft) l.filter = 'alle';
    } catch (ex) {
      if (lauf !== l || l.pruefNr !== nr) return;
      l.aktualisiert = false;
      if (ex.status === 409 && nochmal) { await lesen(); return; }   // Stand hat sich geändert (z. B. Stammdaten): neu lesen
      l.schritt = 'fehler'; l.fehler = ex.message; renderLauf(); return;
    }
    renderLauf();
    if (!sanft) view().scrollIntoView({ block: 'start' });
  }
  async function uebernehmen(btn) {
    const l = lauf;
    l.busy = true; sperren(l);
    try {
      if (l.art.inTeilen && !(await teileSenden(l, btn))) return;
      if (l.art.inTeilen) btn.textContent = 'Wird übernommen …';
      l.schreibt = true; sperren(l);
      const r = await api('import_uebernehmen', { body: { ...datenAnfrage(), stand: l.vorschau.stand } });
      if (lauf !== l) return;
      l.ergebnis = r; l.schritt = 'fertig'; l.busy = l.schreibt = false;
      const z = r.zahlen;
      toast(`${l.art.name}: ${fmtInt.format(z.neu)} neu, ${fmtInt.format(z.geaendert)} geändert, ${fmtInt.format(z.entfaellt)} entfallen.`, 5000);
      try { await W.importLeser[l.art.id].nachher?.(); } catch { /* Ansicht lädt beim nächsten Öffnen neu */ }
      renderLauf();
    } catch (ex) {
      l.busy = l.schreibt = false;
      if (lauf !== l) return;
      if (ex.status === 409) { toast(ex.message + ' Die Vorschau wurde neu geladen.', 7000); await lesen(); return; }
      renderLauf();   // Knöpfe wieder frei, auch nach abgelaufener Anmeldung
      const e = $('#imp-err'); if (e && !ex.wartung && ex.status !== 401) e.textContent = ex.message;
    }
  }
  function starten(art, files) {
    if (!files.length) return;
    offen = '';
    lauf = { art, dateien: art.mehrere ? files : files.slice(0, 1), quelle: files.length === 1 ? files[0].name : files.map((f) => f.name).join(', ').slice(0, 200),
      optionen: {}, gelesen: null, vorschau: null, ergebnis: null, schritt: 'lesen', filter: 'alle', busy: false, upload: art.inTeilen ? neueKennung() : '' };
    lesen();
  }
  function zurListe() { lauf = null; render(); }

  /* ---------- Drag & Drop: auf einen Import oder in sein Ablagefenster ziehen ---------- */
  function ablegen(files, art) {
    if (!files.length) return;
    if (!art) { toast(offen ? 'Bitte die Datei ins Ablagefenster ziehen.' : 'Bitte die Datei auf einen Import ziehen – oder den Import anklicken.', 5000); return; }
    starten(art, files);   // falsche Dateien meldet die Vorprüfung im Ablauf
  }
  const mitDateien = (e) => !!e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files');
  function ziehenAus() {
    view().classList.remove('imp-ziehen');
    view().querySelectorAll('.imp-ueber').forEach((x) => x.classList.remove('imp-ueber'));
  }

  async function render() {
    const h = view();
    if (lauf) { renderLauf(); return; }
    if (!arten) h.innerHTML = '<div class="loading" style="justify-content:center;padding:48px 0"><div class="spinner"></div>Importe werden geladen …</div>';
    try { arten = (await api('import_arten')).arten; } catch (e) { if (!e.wartung) h.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; return; }
    if (!lauf) renderListe();
  }

  const host = view();
  host.addEventListener('click', (e) => {
    const w = e.target.closest('[data-imp-waehlen]');
    if (w) { umschalten(w.dataset.impWaehlen); return; }
    const au = e.target.closest('[data-imp-auswahl]');
    if (au) { host.querySelector(`input[data-imp-datei="${au.dataset.impAuswahl}"]`).click(); return; }
    /* Klick auf die Zeile selbst (nicht auf Knöpfe, Links oder ins Fenster): wie der Knopf */
    const zl = !lauf && e.target.closest('.imp-zeile');
    if (zl && !e.target.closest('button, a, input')) {
      const z = zl.closest('.imp-art[data-ablage]');
      if (z) { umschalten(z.dataset.art); return; }
    }
    const xb = e.target.closest('[data-imp-export]');
    if (xb) {
      xb.disabled = true;   // Knopf gesperrt, solange der Eigentümer die Datei erzeugt (start() meldet Fehler selbst)
      Promise.resolve(W.importExporte[xb.dataset.impExport]?.start()).finally(() => { xb.disabled = false; });
      return;
    }
    const ed = e.target.closest('[data-imp-editor]');
    if (ed) {
      const a = arten.find((x) => x.id === ed.dataset.impEditor);
      setView(a.ansicht);
      return;
    }
    const fb = e.target.closest('[data-imp-filter]');
    if (fb && lauf) { lauf.filter = fb.dataset.impFilter; renderLauf(); return; }
    const b = e.target.closest('[data-imp]');
    if (!b) return;
    const act = b.dataset.imp;
    if (act === 'liste') { zurListe(); return; }
    if (act === 'andere' && lauf) { const art = lauf.art; lauf = null; offen = ''; renderListe(); host.querySelector(`input[data-imp-datei="${art.id}"]`)?.click(); return; }
    if (act === 'ok' && lauf && lauf.vorschau && !lauf.aktualisiert) { uebernehmen(b); return; }
    if (act === 'ansicht' && lauf) { const v = lauf.art.ansicht; lauf = null; setView(v); }
  });
  host.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && offen && !lauf) { e.preventDefault(); umschalten(offen); }
  });
  host.addEventListener('change', (e) => {
    const inp = e.target.closest('input[data-imp-datei]');
    if (inp) {
      const files = [...inp.files]; inp.value = '';
      const art = arten.find((x) => x.id === inp.dataset.impDatei);
      if (art && files.length) starten(art, files);
      return;
    }
    const o = e.target.closest('[data-imp-opt]');
    if (o && lauf && lauf.gelesen) {
      lauf.optionen[o.dataset.impOpt] = o.type === 'checkbox' ? o.checked : o.value;
      pruefen();
    }
  });

  /* Ziehen über der Liste: Ablagefläche hervorheben, Import unter dem Zeiger markieren; im Ablauf (Vorschau, Fehler,
     Ergebnis) ersetzt eine abgelegte Datei die bisherige Datei desselben Imports. Während Lesen/Übernahme: nichts. */
  host.addEventListener('dragover', (e) => {
    if (!mitDateien(e)) return;
    e.preventDefault();
    const frei = !lauf || (!lauf.busy && lauf.schritt !== 'lesen');
    e.dataTransfer.dropEffect = frei ? 'copy' : 'none';
    if (!frei) return;
    host.classList.add('imp-ziehen');
    const ziel = lauf ? null : e.target.closest('.imp-art[data-ablage]');
    host.querySelectorAll('.imp-ueber').forEach((x) => { if (x !== ziel) x.classList.remove('imp-ueber'); });
    if (ziel) ziel.classList.add('imp-ueber');
  });
  /* Neben die Liste fallen gelassen (Seitenleiste, Kopf): der Browser soll die Datei nicht öffnen und die Seite verlassen */
  for (const typ of ['dragover', 'drop']) {
    window.addEventListener(typ, (e) => {
      if (!mitDateien(e) || host.offsetParent === null || host.contains(e.target)) return;
      e.preventDefault(); e.dataTransfer.dropEffect = 'none';
    });
  }
  host.addEventListener('dragleave', (e) => { if (!e.relatedTarget || !host.contains(e.relatedTarget)) ziehenAus(); });
  host.addEventListener('drop', (e) => {
    if (!mitDateien(e)) return;
    e.preventDefault();
    ziehenAus();
    const files = [...e.dataTransfer.files];
    if (!files.length) return;
    if (lauf) { if (!lauf.busy && lauf.schritt !== 'lesen') { const art = lauf.art; lauf = null; starten(art, files); } return; }
    const zeile = e.target.closest('.imp-art[data-ablage]');
    ablegen(files, arten.find((x) => x.id === (zeile ? zeile.dataset.art : offen)) || null);   // neben eine Zeile: ins offene Fenster
  });

  W.views.importe = render;   // Ansicht „importe“ (nicht „import“: #vt-import ist der Importknopf der Vertreter)
})();
