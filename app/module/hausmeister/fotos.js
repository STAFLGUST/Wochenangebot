/* STAFL-Plattform · Modul Hausmeister – Fotos auswählen, verkleinern und hochladen (Baustein für die Fenster „Aufgabe
   einstellen“ und „Vermerk“, genutzt von hausmeister.js).
   Am Handy zwei Knöpfe: „Foto aufnehmen“ öffnet gleich die Kamera, „Aus der Galerie“ nimmt mehrere auf einmal; am Computer nur
   die Dateiauswahl. Jedes Foto wird auf dem Gerät auf höchstens KANTE Pixel verkleinert und neu als JPEG gespeichert – das
   spart Datenvolumen, und Aufnahmeort und Gerätedaten bleiben auf dem Gerät. Hochgeladen wird schon während des Ausfüllens,
   ein Foto nach dem anderen; scheitert das Hochladen, bleibt es mit „Erneut“ stehen. Die verkleinerten Bilder bleiben bis zum
   Speichern im Speicher, damit sie sich notfalls noch einmal hochladen lassen. */
'use strict';
(() => {
  const KANTE = 1600, KANTE_KLEIN = 320;         // längste Seite in Pixeln: Bild und Vorschaubild
  const MAX_BYTES = 2.8 * 1024 * 1024;           // unter der Grenze des Servers (HM_MAX_FOTO_BYTES)
  const icon = (n) => `<svg class="r-i" aria-hidden="true"><use href="#i-${n}"/></svg>`;

  async function lesen(datei) {
    const img = new Image();
    img.src = URL.createObjectURL(datei);
    try { await img.decode(); } catch { throw new Error('Dieses Bild lässt sich hier nicht lesen (z. B. HEIC). Bitte als JPEG wählen oder neu aufnehmen.'); }
    finally { URL.revokeObjectURL(img.src); }
    return img;
  }
  function jpeg(img, kante, guete) {
    const f = Math.min(1, kante / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(img.naturalWidth * f)); c.height = Math.max(1, Math.round(img.naturalHeight * f));
    const x = c.getContext('2d');
    x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height);   // JPEG kennt keine Durchsicht (Bildschirmfotos als PNG)
    x.imageSmoothingQuality = 'high'; x.drawImage(img, 0, 0, c.width, c.height);
    return new Promise((ok, nein) => { c.toBlob((b) => (b ? ok(b) : nein(new Error('Das Foto ließ sich nicht verkleinern.'))), 'image/jpeg', guete); });
  }
  async function verkleinern(datei) {
    const img = await lesen(datei);
    let gross = await jpeg(img, KANTE, .82);
    if (gross.size > MAX_BYTES) gross = await jpeg(img, KANTE, .55);
    return { gross, klein: await jpeg(img, KANTE_KLEIN, .75) };
  }

  /* Baustein in $ort zeichnen. senden(blob) lädt eine Datei hoch und liefert ihre Kennung (wirft bei Fehlern).
     Rückgabe: leeren() · fertig() wartet auf laufende Fotos und liefert [{gross, klein}] (wirft, wenn eines fehlt) ·
     erneut() lädt alle noch einmal hoch (auf dem Server weggeräumt)
     Stand eines Fotos: laeuft · da · fehler (Hochladen gescheitert) · kaputt (nicht lesbar) */
  window.STAFL_HM_FOTOS = (ort, { max, senden }) => {
    let fotos = [], schlange = Promise.resolve();
    ort.className = 'hm-fotos';
    ort.innerHTML = `<div class="hm-fotoknoepfe">
        <label class="hm-fotoknopf kamera"><input class="sr-only" type="file" accept="image/*" capture="environment">${icon('kamera')}Foto aufnehmen</label>
        <label class="hm-fotoknopf"><input class="sr-only" type="file" accept="image/*" multiple>${icon('galerie')}<span class="finger">Aus der Galerie</span><span class="maus">Fotos auswählen</span></label>
      </div><ul class="hm-vorschau"></ul><p class="hm-meldung" role="alert"></p>`;
    const liste = ort.querySelector('ul'), meldung = ort.querySelector('.hm-meldung');

    function zeichnen() {
      liste.replaceChildren(...fotos.map((f, i) => {
        const li = document.createElement('li');
        li.className = f.stand;
        if (f.bild) { const img = document.createElement('img'); img.src = f.bild; img.alt = `Foto ${i + 1}`; li.append(img); }
        if (f.stand === 'laeuft') li.insertAdjacentHTML('beforeend', '<span class="hm-laeuft" role="status"><span class="sr-only">wird hochgeladen</span></span>');
        if (f.stand === 'fehler') li.insertAdjacentHTML('beforeend', '<button type="button" class="hm-erneut">Erneut</button>');
        li.insertAdjacentHTML('beforeend', `<button type="button" class="hm-weg" aria-label="Foto ${i + 1} entfernen">×</button>`);
        li.querySelector('.hm-weg').onclick = () => entfernen(f);
        const erneut = li.querySelector('.hm-erneut');
        if (erneut) erneut.onclick = () => einreihen(f);
        return li;
      }));
    }
    function entfernen(f) {
      if (f.bild) URL.revokeObjectURL(f.bild);
      fotos = fotos.filter((x) => x !== f);
      meldung.textContent = ''; zeichnen();
      ort.dispatchEvent(new Event('input', { bubbles: true }));   // wie jede andere Eingabe im Formular
    }
    async function hochladen(f) {
      if (!fotos.includes(f)) return;   // inzwischen entfernt
      try {
        if (!f.daten) {
          try { f.daten = await verkleinern(f.datei); } catch (e) { f.stand = 'kaputt'; meldung.textContent = e.message; zeichnen(); return; }
          f.datei = null; f.bild = URL.createObjectURL(f.daten.klein); zeichnen();
        }
        f.gross ||= await senden(f.daten.gross);
        f.klein ||= await senden(f.daten.klein);
        f.stand = 'da';
      } catch (e) { f.stand = 'fehler'; meldung.textContent = e.message; }
      zeichnen();
    }
    function einreihen(f) {
      f.stand = 'laeuft'; meldung.textContent = ''; zeichnen();
      schlange = schlange.then(() => hochladen(f));
    }
    ort.addEventListener('change', (e) => {
      const neu = [...e.target.files]; e.target.value = '';   // dasselbe Bild lässt sich danach erneut wählen
      const platz = max - fotos.length;
      for (const datei of neu.slice(0, platz)) { const f = { datei }; fotos.push(f); einreihen(f); }
      if (neu.length > platz) meldung.textContent = `Höchstens ${max} Fotos auf einmal.`;
    });

    return {
      leeren() { [...fotos].forEach(entfernen); },
      erneut() { for (const f of fotos) { f.gross = f.klein = ''; einreihen(f); } },
      async fertig() {
        await schlange;
        if (fotos.some((f) => f.stand === 'kaputt')) throw new Error('Ein Foto lässt sich nicht lesen. Bitte mit × entfernen.');
        if (fotos.some((f) => f.stand !== 'da')) throw new Error('Ein Foto ist noch nicht hochgeladen. Bitte „Erneut“ antippen oder das Foto entfernen.');
        return fotos.map(({ gross, klein }) => ({ gross, klein }));
      },
    };
  };
})();
