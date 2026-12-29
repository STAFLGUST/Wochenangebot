/* STAFL-Plattform · Modul Lernen – Übersicht der Übungen, Ablauf einer Übung und Fortschritt der Mitarbeiter (Auftrag des
   Inhabers 29.12.2026).
   Die Adresse sagt, was zu sehen ist: # (Übungen), #fortschritt, #uebung-<Kennung>.
   Welche Übungen jemand sieht und ob er den Fortschritt aller sehen darf, entscheidet der Server (lernen_start, GR-103).
   Eine Übung läuft in einem eigenen Fenster (fenster.html) auf der echten Seite des Moduls. Darin arbeitet uebung.js; beide
   Seiten sprechen nur über postMessage: Hier stehen Texte, Schritte und Lichtkegel, dort Ziele und Eingaben.
   Kein Inline-Skript (CSP); fremde Texte nur maskiert. */
'use strict';
(() => {
  const API = '../../api/';
  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tag = (t) => window.STAFL_FORMAT.datum(t);
  /* d: Antwort von lernen_start · team: Antwort von lernen_fortschritt */
  const S = { csrf: '', d: null, team: null, suche: '', reihe: 'name' };

  async function api(action, body) {
    let r, d = null;
    try {
      r = await fetch(API + '?action=' + action, { method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': S.csrf } : {}, body: body ? JSON.stringify(body) : undefined });
    } catch { throw new Error('Keine Verbindung zum Server. Bitte erneut versuchen.'); }
    try { d = await r.json(); } catch { /* keine JSON-Antwort */ }
    if (d && d.code === 'reauth_required' && String(d.anmelden).startsWith('/oidc/')) {   // Sitzung abgelaufen: neu anmelden, danach wieder hierher
      location.assign(d.anmelden + encodeURIComponent(location.href));
      return new Promise(() => {});
    }
    if (r.status === 401) { $('#ln-login').hidden = false; $('#ln-app').hidden = true; throw new Error('Bitte erneut anmelden.'); }
    if (!r.ok || !d || !d.ok) throw new Error((d && d.error) || `Der Server antwortet gerade nicht (${r.status}).`);
    return d;
  }
  function toast(text) { const t = $('#ln-toast'); t.textContent = text; t.classList.add('show'); clearTimeout(toast.uhr); toast.uhr = setTimeout(() => t.classList.remove('show'), 4000); }

  /* ---------- Bausteine ---------- */
  const symbol = (icon) => `<span class="ln-mark" data-symbol="${esc(icon)}">${window.STAFL_RAHMEN.symbol(icon)}</span>`;
  const geschafft = (s) => !!s && s.aktuell;
  const zaehlen = (stand) => { const l = Object.values(stand); return [l.filter(geschafft).length, l.length]; };
  /* Gruppen je Anwendung in der Reihenfolge des Servers: [[Kennung, Angaben, [Übungs-Kennungen]], …] */
  const gruppen = (q, ids) => Object.entries(q.module).map(([id, m]) => [id, m, ids.filter((x) => q.uebungen[x].modul === id)]).filter((g) => g[2].length);
  const dauer = (u) => (u.minuten === 1 ? '1 Minute' : `${u.minuten} Minuten`);
  const schmal = () => innerWidth < 960;
  const alleIds = () => gruppen(S.d, Object.keys(S.d.uebungen)).flatMap((g) => g[2]);
  const hierMoeglich = (id) => !S.d.uebungen[id].pc || !schmal();   // manche Funktion gibt es am Handy nicht
  const standText = (s) => (!s ? 'Offen' : s.aktuell ? '✓ ' + tag(s.t) : 'Ablauf geändert');

  /* ---------- Meine Übungen ---------- */
  function uebungenZeigen() {
    const { uebungen, stand } = S.d, ids = alleIds();
    if (!ids.length) { $('#ln-inhalt').innerHTML = '<p class="ln-leer">Zu Ihren Anwendungen gibt es noch keine Übungen.</p>'; return; }
    const offen = ids.filter((id) => !geschafft(stand[id])), n = offen.find(hierMoeglich) || ids.find(hierMoeglich) || ids[0], u = uebungen[n], [ja, alle] = zaehlen(stand);
    $('#ln-inhalt').innerHTML = `<p class="ln-vor">Hier üben Sie an den echten Seiten, aber mit erfundenen Daten. Sie können nichts kaputtmachen.</p>
      <section class="ln-weiter"><div><small>${!offen.length ? 'Alles geübt, gern noch einmal' : ja ? 'Als Nächstes' : 'Hier anfangen'} · ${esc(S.d.module[u.modul].name)}, ${dauer(u)}</small>
        <h2>${esc(u.titel)}</h2><p>${esc(u.ziel)}</p><button class="btn" type="button" data-uebung="${esc(n)}">Übung starten</button></div>
        <div class="ln-blick ${u.handy ? 'handy' : ''}" id="ln-blick" aria-hidden="true"></div></section>
      <h2 class="ln-abschnitt">Ihre Übungen <span>${ja} von ${alle} geschafft</span></h2>
      <div class="ln-module">${gruppen(S.d, ids).map(([, m, l]) => `<section class="ln-modul"><h3>${symbol(m.icon)}${esc(m.name)}</h3><ul>${l.map((id) => zeile(id)).join('')}</ul></section>`).join('')}</div>
      <p class="ln-klein">Ihren Stand sehen Sie selbst und wer das Recht „Lernfortschritt aller Mitarbeiter ansehen“ hat. Gespeichert wird nur, welche Übung Sie wann geschafft haben.</p>`;
    blickLaden(n);
  }
  function zeile(id) {
    const u = S.d.uebungen[id], s = S.d.stand[id];
    return `<li><button class="ln-zeile" type="button" data-uebung="${esc(id)}"><span><b>${esc(u.titel)}</b><small>${dauer(u)}${u.pc ? ' · nur am Computer' : ''}</small></span>
      <span class="ln-stand ${geschafft(s) ? 'ok' : s ? 'warn' : ''}">${s ? esc(standText(s)) : 'Starten'}</span></button></li>`;
  }
  /* Kleiner Blick in die nächste Übung: das echte Fenster, verkleinert und ohne Bedienung – ein Bild würde veralten */
  function blickLaden(id) {
    const ort = $('#ln-blick'), einfach = document.documentElement.dataset.darstellung === 'einfach';
    if (einfach || innerWidth < 1000) { ort.remove(); return; }
    const f = fenster(id); f.tabIndex = -1; f.inert = true;
    ort.append(f);
  }
  function fenster(id) { const f = document.createElement('iframe'); f.title = 'Anwendung zum Üben'; f.src = 'fenster.html#' + id; return f; }

  /* ---------- Fortschritt der Mitarbeiter ---------- */
  async function fortschrittZeigen() {
    if (!S.team) { $('#ln-inhalt').innerHTML = '<p class="ln-leer">Wird geladen …</p>'; S.team = await api('lernen_fortschritt'); }
    const l = S.team.mitarbeiter, fertig = l.filter((p) => { const [a, b] = zaehlen(p.uebungen); return a === b; }).length, ohne = l.filter((p) => !zaehlen(p.uebungen)[0]).length;
    $('#ln-inhalt').innerHTML = `<div class="ln-zahlen"><p><b>${l.length}</b>Mitarbeiter</p><p><b>${fertig}</b>alles geschafft</p><p><b>${ohne}</b>noch nicht angefangen</p></div>
      <div class="ln-filter"><input id="ln-suche" type="search" placeholder="Name suchen" aria-label="Name suchen" autocomplete="off" value="${esc(S.suche)}">
        <select id="ln-reihe" aria-label="Sortieren"><option value="name">Nach Name</option><option value="wenig">Wenigste zuerst</option><option value="zuletzt">Zuletzt geübt</option></select></div>
      <div class="ln-team" id="ln-team"></div>`;
    $('#ln-reihe').value = S.reihe;
    teamZeichnen();
  }
  const letzter = (p) => Object.values(p.uebungen).map((s) => (s ? s.t : '')).sort().pop() || '';
  const anteil = (p) => { const [a, b] = zaehlen(p.uebungen); return a / b; };
  function teamZeichnen() {
    const nachName = (a, b) => a.name.localeCompare(b.name, 'de');
    const reihe = { name: nachName, wenig: (a, b) => anteil(a) - anteil(b) || nachName(a, b), zuletzt: (a, b) => letzter(b).localeCompare(letzter(a)) || nachName(a, b) }[S.reihe];
    const l = S.team.mitarbeiter.filter((p) => window.STAFL_SUCHE.findet(S.suche, p.name)).sort(reihe);
    $('#ln-team').innerHTML = !l.length ? '<p class="ln-leer">Niemand gefunden.</p>' : `<div class="ln-teamkopf" aria-hidden="true"><span>Mitarbeiter</span><span>Geschafft</span><span>Zuletzt geübt</span></div><ul>${l.map((p) => {
      const [a, b] = zaehlen(p.uebungen), t = letzter(p);
      return `<li><button class="ln-teamzeile" type="button" data-person="${esc(p.id)}"><b>${esc(p.name)}</b><span class="ln-balken"><i style="width:${Math.round(a / b * 100)}%"></i></span><span class="ln-anzahl">${a} von ${b}</span><span class="ln-wann">${t ? tag(t) : 'noch nie'}</span></button></li>`;
    }).join('')}</ul>`;
  }
  function personZeigen(id) {
    const p = S.team.mitarbeiter.find((x) => x.id === id), [a, b] = zaehlen(p.uebungen);
    $('#pe-name').textContent = p.name; $('#pe-stand').textContent = `${a} von ${b} Übungen geschafft`;
    $('#pe-liste').innerHTML = gruppen(S.team, Object.keys(p.uebungen)).map(([, m, l]) => `<section class="ln-modul"><h3>${symbol(m.icon)}${esc(m.name)}</h3><ul>${l.map((x) => {
      const s = p.uebungen[x]; return `<li class="ln-zeile"><b>${esc(S.team.uebungen[x].titel)}</b><span class="ln-stand ${geschafft(s) ? 'ok' : s ? 'warn' : 'leise'}">${esc(standText(s))}</span></li>`;
    }).join('')}</ul></section>`).join('');
    $('#dlg-person').showModal();
  }

  /* ---------- Ablauf einer Übung ---------- */
  /* U: Aufzeichnung der laufenden Übung · nr: Schritt · lage: Ziel im Fenster · gut: getippter Text reicht · frei: nach dem Ende frei umsehen */
  let U = null, nr = 0, lage = null, gut = false, frei = false, mass = 1;
  const spiel = () => $('#ln-geraet iframe');
  const an = (d) => spiel().contentWindow.postMessage({ an: U.id, ...d }, location.origin);
  const amEnde = () => nr >= U.schritte.length;
  async function oeffnen(id) {
    const x = S.d.uebungen[id];
    if (!x) { location.hash = ''; return; }
    if (!hierMoeglich(id)) { toast('Diese Übung geht nur am Computer. Am Handy gibt es die Funktion nicht.'); location.hash = ''; return; }
    let a;
    try { const r = await fetch(`uebungen/${id}.json`, { credentials: 'same-origin' }); if (!r.ok) throw new Error(); a = await r.json(); } catch { toast('Die Übung ließ sich nicht laden. Bitte erneut versuchen.'); location.hash = ''; return; }
    if (location.hash !== '#uebung-' + id) return;   // inzwischen woanders
    U = { id, schritte: a.schritte, merke: a.merke, handy: x.handy, foto: !!a.datei && a.datei.name.endsWith('.jpg') }; nr = 0; lage = null; gut = false; frei = false;
    if ($('#ln-blick')) $('#ln-blick').replaceChildren();
    $('#ln-rahmen').inert = true; $('#ln-spieler').hidden = false; $('#ln-spieler').focus(); document.documentElement.classList.add('ln-uebt');
    $('#ln-modul').textContent = S.d.module[x.modul].name; $('#ln-titel').textContent = x.titel;
    if (spiel()) spiel().remove();
    $('#ln-geraet').prepend(fenster(id));
    masse(); zeichnen();
  }
  function schliessen() {
    U = null; if (spiel()) spiel().remove();
    $('#ln-spieler').hidden = true; $('#ln-rahmen').inert = false; document.documentElement.classList.remove('ln-uebt');
  }
  async function geschafftMelden(id) {
    try { S.d.stand[id] = (await api('lernen_geschafft', { id })).stand; S.team = null; } catch (e) { toast('Ihr Stand ließ sich nicht speichern: ' + e.message); }
    if (U && U.id === id) zeichnen();
  }
  function naechster() {
    nr += 1; lage = null; gut = false; licht();
    if (amEnde()) { an({ art: 'schritt', schritt: { art: 'info' } }); geschafftMelden(U.id); } else schrittSchicken();
    zeichnen();
  }
  const schrittSchicken = () => an({ art: 'schritt', schritt: { ...U.schritte[nr], nr, platz: schmal() ? 260 : 60 } });
  const HILFE = { klick: 'Zeig es mir', text: 'Für mich ausfüllen', datum: 'Für mich ausfüllen', wahl: 'Für mich auswählen' };
  function knoepfe(s) {
    if (s.art === 'info') return '<button class="btn primary" type="button" data-tu="weiter">Weiter</button>';
    if (s.art === 'datei') return `<button class="btn primary" type="button" data-tu="zeigen">${U.foto ? 'Übungsfoto' : 'Übungsdatei'} nehmen</button>`;
    return (s.art === 'text' && !s.genau ? `<button class="btn primary" type="button" data-tu="weiter" ${gut ? '' : 'disabled'}>Weiter</button>` : '') + `<button class="btn" type="button" data-tu="zeigen">${HILFE[s.art]}</button>`;
  }
  const naechsteUebung = () => alleIds().find((id) => !geschafft(S.d.stand[id]) && id !== U.id && hierMoeglich(id));
  function ende() {
    const n = naechsteUebung();
    if (frei) return '<div class="ln-ende"><h2>Frei ausprobieren</h2><p>Sehen Sie sich um. Speichern geht nur in den geführten Schritten.</p><div class="ln-knoepfe"><button class="btn primary" type="button" data-tu="zu">Zur Übersicht</button><button class="btn" type="button" data-tu="neu">Noch einmal von vorn</button></div></div>';
    return `<div class="ln-ende"><h2>Geschafft!</h2><p>So geht das auch mit echten Daten.</p><h3>Gut zu merken</h3><ul>${U.merke.map((m) => `<li>${esc(m)}</li>`).join('')}</ul><div class="ln-knoepfe">
      ${n ? '<button class="btn primary" type="button" data-tu="andere">Nächste Übung</button>' : ''}<button class="btn ${n ? '' : 'primary'}" type="button" data-tu="zu">Zur Übersicht</button><button class="btn" type="button" data-tu="frei">Frei ausprobieren</button></div></div>`;
  }
  function zeichnen() {
    const e = amEnde(), s = U.schritte[nr];
    $('#ln-schritte').hidden = e; $('#ln-ende').hidden = !e;
    if (e) $('#ln-ende').innerHTML = ende();
    else {
      $('#ln-schritte').innerHTML = U.schritte.map((x, i) => `<li data-nr="${i + 1}" class="${i < nr ? 'da' : i === nr ? 'jetzt' : ''}"${i === nr ? ' aria-current="step"' : ''}>${i === nr
        ? `<b>${esc(x.titel)}</b><p class="ln-text">${esc(x.text)}</p><div class="ln-knoepfe">${knoepfe(x)}</div>` : esc(x.titel)}</li>`).join('');
      if (!schmal()) $('#ln-schritte .jetzt').scrollIntoView({ block: 'nearest' });
    }
    $('#ln-karte').innerHTML = e ? ende() : `<div class="ln-kartekopf"><b>${esc(s.titel)}</b><small>${nr + 1} von ${U.schritte.length}</small><button class="btn icon ghost" type="button" data-tu="zu" aria-label="Übung verlassen">×</button></div><p class="ln-text">${esc(s.text)}</p><div class="ln-knoepfe">${knoepfe(s)}</div>`;
    karteLegen();
  }
  /* Fenster: am PC in voller Breite oder als Handy, bei wenig Platz verkleinert; schmal füllt es den Bildschirm */
  function masse() {
    if (!U) return;
    $('#ln-spieler').classList.toggle('schmal', schmal());
    const b = $('#ln-buehne').getBoundingClientRect(), g = $('#ln-geraet'), handy = U.handy && !schmal();
    let w = b.width, h = b.height; mass = 1;
    if (handy) { w = 390; h = 800; mass = Math.min(1, (b.height - 48) / h); } else if (!schmal()) { mass = Math.min(1, b.width / 1120); w = b.width / mass; h = b.height / mass; }
    g.classList.toggle('handy', !!handy);
    Object.assign(spiel().style, { width: w + 'px', height: h + 'px', transform: mass === 1 ? '' : `scale(${mass})` });
    Object.assign(g.style, { width: w * mass + 'px', height: h * mass + 'px' });
    licht();
  }
  function licht() {
    const l = $('#ln-licht'), g = $('#ln-geraet');
    l.classList.toggle('an', !!lage);
    if (!lage) return;
    const [x, y, w, h] = lage.map((v) => v * mass), rand = 5, x0 = Math.max(4, x - rand), y0 = Math.max(4, y - rand);
    Object.assign(l.style, { left: x0 + 'px', top: y0 + 'px', width: Math.max(0, Math.min(g.clientWidth - 4, x + w + rand) - x0) + 'px', height: Math.max(0, Math.min(g.clientHeight - 4, y + h + rand) - y0) + 'px' });
    karteLegen();
  }
  /* Die Karte liegt dort, wo das Ziel nicht ist */
  function karteLegen() {
    const k = $('#ln-karte'), hoehe = $('#ln-geraet').clientHeight;
    if (!U || !schmal() || !lage || amEnde()) { k.classList.remove('oben'); return; }
    const platz = k.offsetHeight + 20, von = lage[1], bis = Math.min(lage[1] + lage[3], hoehe);
    k.classList.toggle('oben', bis > hoehe - platz && (von > platz || von > hoehe - bis));
  }
  addEventListener('message', (ev) => {
    const d = ev.data || {};
    if (ev.origin !== location.origin || !U || d.uebung !== U.id || !spiel() || ev.source !== spiel().contentWindow) return;
    if (d.art === 'bereit' && !amEnde()) schrittSchicken();
    if (d.art === 'gescheitert') { toast('Die Übung ließ sich nicht laden. Bitte erneut versuchen.'); location.hash = ''; }
    if (d.art === 'lage' && d.nr === nr) {
      lage = d.lage; licht();
      if (d.gut !== gut) { gut = d.gut; for (const b of document.querySelectorAll('.ln-knoepfe [data-tu=weiter]')) if (U.schritte[nr].art === 'text') b.disabled = !gut; }
    }
    if (d.art === 'erledigt' && d.nr === nr) naechster();
    if (d.art === 'daneben') { const l = $('#ln-licht'); l.classList.remove('puls'); void l.offsetWidth; l.classList.add('puls'); }
    if (d.art === 'fremd') toast('Das gehört nicht zu dieser Übung. Es wurde nichts gespeichert.');
    if (d.art === 'anders') toast(`Für die Übung bitte „${U.schritte[nr].wert}“ wählen.`);
  });

  /* ---------- Ereignisse ---------- */
  const TU = {
    zeigen: () => an({ art: 'vorfuehren' }),
    weiter: () => (U.schritte[nr].art === 'info' ? naechster() : an({ art: 'weiter' })),
    neu: () => oeffnen(U.id),
    zu: () => { location.hash = ''; },
    andere: () => { const n = naechsteUebung(); location.hash = n ? 'uebung-' + n : ''; },
    frei: () => { frei = true; lage = null; licht(); an({ art: 'schritt', schritt: { art: 'frei' } }); zeichnen(); },
    'person-zu': () => $('#dlg-person').close(),
  };
  // Knöpfe der Anleitung nehmen dem Fenster den Fokus nicht weg – sonst schließt sich dort eine offene Auswahlliste
  document.addEventListener('mousedown', (ev) => { if (ev.target.closest('#ln-spieler [data-tu]')) ev.preventDefault(); });
  document.addEventListener('click', (ev) => {
    const bei = (s) => ev.target.closest(s);
    if (bei('[data-tu]')) TU[bei('[data-tu]').dataset.tu]();
    else if (bei('[data-uebung]')) location.hash = 'uebung-' + bei('[data-uebung]').dataset.uebung;
    else if (bei('[data-reiter]')) location.hash = bei('[data-reiter]').dataset.reiter === 'fortschritt' ? 'fortschritt' : '';
    else if (bei('[data-person]')) personZeigen(bei('[data-person]').dataset.person);
  });
  document.addEventListener('input', (ev) => {
    if (ev.target.id === 'ln-suche') { S.suche = ev.target.value; teamZeichnen(); }
    if (ev.target.id === 'ln-reihe') { S.reihe = ev.target.value; teamZeichnen(); }
  });
  addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && U) TU.zu(); });
  addEventListener('resize', masse);
  async function zeigen() {
    const m = location.hash.match(/^#uebung-([a-z0-9-]+)$/);
    if (m) { if (!$('#ln-inhalt').firstChild) uebungenZeigen(); await oeffnen(m[1]); return; }
    if (U) schliessen();
    const f = location.hash === '#fortschritt' && S.d.fortschritt;
    for (const b of document.querySelectorAll('[data-reiter]')) b.setAttribute('aria-selected', String((b.dataset.reiter === 'fortschritt') === f));
    if (!f) { uebungenZeigen(); return; }
    try { await fortschrittZeigen(); } catch (e) { $('#ln-inhalt').innerHTML = `<p class="ln-leer">${esc(e.message)}</p>`; }
  }
  addEventListener('hashchange', zeigen);

  (async () => {
    try {
      const st = await api('status');
      if (!st.loggedIn) { $('#ln-login').hidden = false; return; }
      S.csrf = st.csrf || '';
      window.STAFL_THEME.konto(st.user, S.csrf, API);
      S.d = await api('lernen_start');
    } catch (e) { if ($('#ln-login').hidden) { $('#ln-err').textContent = e.message; $('#ln-err').hidden = false; } return; }
    $('#ln-reiter').hidden = !S.d.fortschritt; $('#ln-app').hidden = false;
    zeigen();
  })();
})();
