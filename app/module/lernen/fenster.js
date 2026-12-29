/* STAFL-Plattform · Modul Lernen – Fenster einer Übung: lädt die Aufzeichnung (#<Übung>) und die echte Seite des Moduls und
   schreibt sie an ihre eigene Adresse in dieses Fenster, mit uebung.js als erstem Skript. So laufen Aussehen und Skripte des
   Moduls unverändert, und jede Änderung am Modul steht sofort auch in der Übung (GR-112).
   Die Adresse ändert sich vor dem Schreiben, damit Verweise (../../assets/…, #…) wie auf der echten Seite gelten.
   document.write führt nur Skripte des eigenen Hosts aus (Content-Security-Policy). */
'use strict';
(async () => {
  const hier = location.pathname, id = location.hash.slice(1), skript = document.getElementById('uebung-skript').href;
  const laden = async (url) => { const r = await fetch(url, { credentials: 'same-origin' }); if (!r.ok) throw new Error(url); return r; };
  try {
    if (!/^[a-z0-9-]+$/.test(id)) throw new Error('Kennung');
    const aufnahme = await (await laden(`uebungen/${id}.json`)).json();
    const seite = new URL(aufnahme.seite, new URL('../../', location.href));
    const html = await (await laden(seite.pathname)).text();
    window.AUFNAHME = aufnahme;
    history.replaceState(null, '', seite.pathname + `?uebung=${id}` + seite.hash);
    document.open();
    document.write(html.replace(/<head>/i, `<head><script src="${skript}"></script>`));
    document.close();
  } catch { parent.postMessage({ uebung: id, art: 'gescheitert', hier }, location.origin); }
})();
