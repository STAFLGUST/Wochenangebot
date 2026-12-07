/* Kontrastmessung für die Tests: jedes sichtbare Element mit eigenem Text – Schriftfarbe gegen die tatsächliche Fläche
   dahinter (durchscheinende Flächen verrechnet). Liefert Stellen unter 4,5:1 (große Schrift 3:1), je Art einmal. */
() => {
  // jede Farbschreibweise des Browsers (rgb, color(srgb …), oklch …) über eine Zeichenfläche in rot/grün/blau/Deckkraft
  const stift = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), gemerkt = new Map();
  const zahl = (c) => {
    if (!gemerkt.has(c)) { stift.clearRect(0, 0, 1, 1); stift.fillStyle = '#000'; stift.fillStyle = c; stift.fillRect(0, 0, 1, 1); const d = stift.getImageData(0, 0, 1, 1).data; gemerkt.set(c, { r: d[0], g: d[1], b: d[2], a: d[3] / 255 }); }
    const m = gemerkt.get(c);
    return m.a ? { r: m.r, g: m.g, b: m.b, a: m.a } : { r: 0, g: 0, b: 0, a: 0 };
  };
  const ueber = (o, u) => ({ r: o.r * o.a + u.r * (1 - o.a), g: o.g * o.a + u.g * (1 - o.a), b: o.b * o.a + u.b * (1 - o.a), a: 1 });
  const hell = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const flaeche = (el) => {   // Flächen von innen nach außen, bis eine deckt; Verläufe/Bilder: nicht messbar
    const lagen = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage !== 'none' && e !== document.documentElement && e !== document.body) return null;
      const c = zahl(cs.backgroundColor);
      if (c.a > 0) { lagen.push(c); if (c.a === 1) break; }
    }
    let grund = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = lagen.length - 1; i >= 0; i--) grund = ueber(lagen[i], grund);
    return grund;
  };
  const funde = new Map();
  for (const el of document.querySelectorAll('body *')) {
    if (!el.checkVisibility || !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const text = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(' ');
    if (!text || el.closest('[aria-hidden="true"], .sr-only, [disabled], [aria-disabled="true"]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const cs = getComputedStyle(el), grund = flaeche(el);
    if (!grund) continue;
    let deck = 1; for (let e = el; e; e = e.parentElement) deck *= parseFloat(getComputedStyle(e).opacity);
    const f0 = zahl(cs.color), farbe = ueber({ ...f0, a: f0.a * deck }, grund);
    const a = hell(farbe), b = hell(grund), k = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const px = parseFloat(cs.fontSize), gross = px >= 24 || (px >= 18.66 && parseInt(cs.fontWeight, 10) >= 700);
    if (k >= (gross ? 3 : 4.5)) continue;
    const art = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).join('.') : '');
    const eltern = el.parentElement ? el.parentElement.tagName.toLowerCase() + (typeof el.parentElement.className === 'string' && el.parentElement.className ? '.' + el.parentElement.className.trim().split(/\s+/)[0] : '') : '';
    if (!funde.has(art)) funde.set(art, { art, eltern, k: Math.round(k * 100) / 100, farbe: cs.color, grund: `rgb(${Math.round(grund.r)}, ${Math.round(grund.g)}, ${Math.round(grund.b)})`, text: text.slice(0, 40) });
  }
  return [...funde.values()];
}
