/* Kontrastmessung für die Tests (Gruppe designs): Schriftfarbe gegen die tatsächliche Fläche dahinter, durchscheinende
   Flächen verrechnet. Gemessen wird jedes sichtbare Element mit eigenem Text, dazu Eingabefelder (ihr Wert und ihr Platzhalter).
   Ergebnis: { funde: Stellen unter 4,5:1 (große Schrift 3:1), je Art einmal; ohne: Arten, deren Fläche ein Bild ist und sich
   hier nicht messen lässt }. Auf einem Verlauf zählt die ungünstigste seiner Farben. Am Seitengrund (body) zählen die Farben
   seiner Verläufe und dazu die gefüllten Flächen der Zeichnung des Designs: Die Zeichnung selbst lässt sich hier nicht
   auslesen, der Aufrufer nennt deshalb ihre Farben (motiv: Liste von Farben mit Deckkraft).
   shortcut: Lagen des Seitengrunds zählen einzeln, nicht übereinander (Lichtschein unter Rasterlinie unter Fläche) – dafür
   müsste man wissen, wo sie sich decken; nachrüsten, wenn ein Design kräftigere Lagen bekommt.
   shortcut: Die dünnen Striche der Zeichnungen zählen hier nicht als Fläche hinter dem Text; ihre Deckkraft begrenzt
   test_designs.py (Nebentext bleibt auch auf dem Strich bei 4,5:1). Farbige Kleinschrift kann auf einem Strich darunter liegen.
   shortcut: Text aus ::before/::after, Text in SVG und Text auf Bildern wird nicht gemessen – dafür bräuchte es Bildpunkte
   aus einem Bildschirmfoto; nachrüsten, wenn dort Fehler auftauchen. */
(motiv) => {
  // jede Farbschreibweise des Browsers (rgb, color(srgb …), oklch …) über eine Zeichenfläche in rot/grün/blau/Deckkraft
  const stift = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), gemerkt = new Map();
  const zahl = (c) => {
    if (!gemerkt.has(c)) { stift.clearRect(0, 0, 1, 1); stift.fillStyle = '#000'; stift.fillStyle = c; stift.fillRect(0, 0, 1, 1); const d = stift.getImageData(0, 0, 1, 1).data; gemerkt.set(c, { r: d[0], g: d[1], b: d[2], a: d[3] / 255 }); }
    return gemerkt.get(c);
  };
  const ueber = (o, u) => ({ r: o.r * o.a + u.r * (1 - o.a), g: o.g * o.a + u.g * (1 - o.a), b: o.b * o.a + u.b * (1 - o.a), a: 1 });
  const hell = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  // Mögliche Flächen hinter einem Element: von innen nach außen, bis eine Lage deckt. Ein Verlauf zählt mit jeder seiner
  // Farben (gemessen wird gegen die ungünstigste); ein Bild (url) lässt sich nicht messen (null) – außer am Seitengrund,
  // dort stehen dafür die Farben des Motivs. Der Verlauf am Rahmen .r-app malt nur den Streifen der Seitenleiste
  // (rahmen.css), die ihre eigene Fläche hat. Bei select ist das Bild nur der Pfeil.
  const FARBE = /rgba?\([^)]*\)|color\([^)]*\)|oklch\([^)]*\)|oklab\([^)]*\)|#[0-9a-f]{3,8}\b/gi;
  const stufenVon = (bild) => [...new Set(bild.match(FARBE) || [])].map((c) => [zahl(c)]);
  const flaechen = (el) => {
    const lagen = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e), farbe = zahl(cs.backgroundColor);
      let stufen = [];
      if (e === document.body) stufen = [[], ...stufenVon(cs.backgroundImage), ...(motiv || []).map((c) => [zahl(c)])];
      else if (cs.backgroundImage !== 'none' && !e.matches('html, .r-app, select')) {
        if (cs.backgroundImage.includes('url(')) return null;
        stufen = stufenVon(cs.backgroundImage);
      }
      lagen.push({ farbe, stufen });
      if (farbe.a === 1 || (stufen.length && stufen.every((st) => st.length && st[0].a === 1))) break;
    }
    let gruende = [{ r: 255, g: 255, b: 255, a: 1 }];
    for (let i = lagen.length - 1; i >= 0; i--) {
      gruende = gruende.map((g) => ueber(lagen[i].farbe, g));
      if (lagen[i].stufen.length) gruende = gruende.flatMap((g) => lagen[i].stufen.map((st) => st.reduce((u, c) => ueber(c, u), g))).slice(0, 96);
    }
    return gruende;
  };
  const funde = new Map(), ohne = new Set();
  const name = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).join('.') : '');
  const messen = (el, farbwert, text, zusatz) => {
    const cs = getComputedStyle(el), gruende = flaechen(el), art = name(el) + zusatz;
    if (!gruende) { ohne.add(art); return; }
    let deck = 1; for (let e = el; e; e = e.parentElement) deck *= parseFloat(getComputedStyle(e).opacity);
    const f0 = zahl(farbwert);
    let k = Infinity, grund = null;
    for (const g of gruende) {
      const a = hell(ueber({ ...f0, a: f0.a * deck }, g)), b = hell(g), wert = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      if (wert < k) { k = wert; grund = g; }
    }
    const px = parseFloat(cs.fontSize), gross = px >= 24 || (px >= 18.66 && parseInt(cs.fontWeight, 10) >= 700);
    if (k < (gross ? 3 : 4.5) && !funde.has(art)) funde.set(art, { art, k: Math.round(k * 100) / 100, farbe: farbwert, grund: `rgb(${Math.round(grund.r)}, ${Math.round(grund.g)}, ${Math.round(grund.b)})`, text: text.slice(0, 40) });
  };
  for (const el of document.querySelectorAll('body *')) {
    if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) || el.closest('[aria-hidden="true"], .sr-only, [disabled], [aria-disabled="true"]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    if (el.matches('input:not([type=checkbox], [type=radio], [type=range], [type=color], [type=file], [type=hidden]), textarea, select')) {
      messen(el, getComputedStyle(el).color, el.value || '(Wert)', ' Wert');
      if (el.placeholder) messen(el, getComputedStyle(el, '::placeholder').color, el.placeholder, ' Platzhalter');
      continue;
    }
    const text = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(' ');
    if (text) messen(el, getComputedStyle(el).color, text, '');
  }
  return { funde: [...funde.values()], ohne: [...ohne] };
}
