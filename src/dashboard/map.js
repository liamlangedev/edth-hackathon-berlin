// Canvas map: satellite imagery (online) or plain grid (offline), MGRS grid, coverage,
// mesh links, unit symbols, deploy preview. Grid north is up.
import { SECTOR as S, RADIO as R, ROLES, IMAGERY, COVERAGE as CV } from './config.js';
import { covRadius, linkBetween, jamRadius, CLS } from './model.js';
import { toGeo, toLocal } from './geo.js';

const C = {
  bg: '#090c0d', sector: '#0d1214', grid: 'rgba(255,255,255,0.055)', gridMajor: 'rgba(255,255,255,0.12)', gridFine: 'rgba(255,255,255,0.03)',
  gridText: '#5d6c70', gridTextHi: '#8a999c', casing: 'rgba(5,8,9,0.6)',
  marginal: [230, 180, 0], gapFill: 'rgba(214,72,60,0.12)', gapLine: 'rgba(232,78,64,0.62)', jamLine: 'rgba(240,60,50,0.85)',
  better: 'rgba(241,244,242,0.9)', worse: 'rgba(240,60,50,0.95)',
  link: '#9aa7a9', path: '#f1f4f2', warn: '#e6b400', bad: '#e0443a',
  frame: '#7cc4ea', frameFill: '#12303f', glyph: '#d4ecf8',
  accent: '#e3e0d2', text: '#cdd5d2', halo: '#090c0d',
};
const FONT = '"SF Mono","JetBrains Mono",Menlo,Consolas,monospace';

// Screen padding kept free around the sector in the fitted view (gutters + overlays).
const PAD = { l: 46, r: 62, t: 64, b: 100 };   // gutter, zoom buttons, coverage bar, legend + POS + SIM label
const GUT = { l: 38, b: 22 };   // grid-label gutters, always on screen (match --gl / --gb in style.css)
const SYM = 1.3;                // unit symbol scale; 1 = 25 x 17 px frame
const LBL = 12.5 * SYM + 7;     // label offset to the right of a symbol
const PICK = 30;                // pick radius [px], sized for touch
const K_MAX = 0.8;              // closest zoom [px per metre]

// claimPointer(e): return true to take a pointer gesture (e.g. dragging an AO handle); the map then does not pan.
export function createMap(canvas, { onView = () => {}, canDblZoom = () => true, claimPointer = () => false } = {}) {
  const ctx = canvas.getContext('2d');
  // View: k = px per metre, (ox, oy) = screen position of the sector's NW corner.
  let W = 0, H = 0, dpr = 1, k = 1, ox = 0, oy = 0, kFit = 1, fitted = true, hatch = null, hatchBase = null, crossHatch = null, stipple = [], last = null;
  let bounds = { x0: 0, y0: 0, x1: S.w, y1: S.h };   // what FIT shows (the AO)

  const sx = (x) => ox + x * k;
  const sy = (y) => oy + (S.h - y) * k;
  const toWorld = (px, py) => ({ x: (px - ox) / k, y: S.h - (py - oy) / k });

  function fit() {
    fitted = true;
    k = kFit;
    ox = PAD.l + (W - PAD.l - PAD.r - (bounds.x1 - bounds.x0) * k) / 2 - bounds.x0 * k;
    oy = PAD.t + (H - PAD.t - PAD.b - (bounds.y1 - bounds.y0) * k) / 2 - (S.h - bounds.y1) * k;
    changed();
  }
  // Keep the viewport centre inside the sector so the map cannot be lost off screen.
  function clamp() {
    const c = toWorld(W / 2, H / 2);
    const cx = Math.max(Math.min(0, bounds.x0), Math.min(Math.max(S.w, bounds.x1), c.x));
    const cy = Math.max(Math.min(0, bounds.y0), Math.min(Math.max(S.h, bounds.y1), c.y));
    ox += (c.x - cx) * k; oy -= (c.y - cy) * k;
  }
  function changed() { if (last) render(last); onView(); }
  function panBy(dx, dy) { fitted = false; ox += dx; oy += dy; clamp(); changed(); }
  function zoomAt(px, py, f) {
    const w = toWorld(px, py);
    const nk = Math.max(kMin(), Math.min(K_MAX, k * f));
    if (nk === k) return;
    fitted = false; k = nk;
    ox = px - w.x * k; oy = py - (S.h - w.y) * k;
    clamp(); changed();
  }
  function zoomBy(f) { zoomAt((W + GUT.l) / 2, (H - GUT.b) / 2, f); }
  function centerOn(x, y) { fitted = false; ox = (W + GUT.l) / 2 - x * k; oy = (H - GUT.b) / 2 - (S.h - y) * k; clamp(); changed(); }

  const fitK = (b) => Math.min((W - PAD.l - PAD.r) / (b.x1 - b.x0), (H - PAD.t - PAD.b) / (b.y1 - b.y0));
  const calcFit = () => { kFit = Math.min(K_MAX, fitK(bounds)); };
  // Zooming out always reaches a view of the whole sector, however small the AO is.
  const kMin = () => Math.min(kFit, fitK({ x0: Math.min(0, bounds.x0), y0: Math.min(0, bounds.y0), x1: Math.max(S.w, bounds.x1), y1: Math.max(S.h, bounds.y1) })) * 0.5;
  // The view only refits when asked to. Otherwise it is at most panned so that the new bounds are
  // on screen (the operator did not ask for a different scale).
  function setBounds(b, refit) { bounds = b; if (!W) return; calcFit(); if (refit) fit(); else ensureVisible(b); }
  function ensureVisible(b) {
    const x0 = sx(b.x0), x1 = sx(b.x1), y0 = sy(b.y1), y1 = sy(b.y0);
    const L = PAD.l, T = PAD.t, Rt = W - PAD.r, B = H - PAD.b;
    let dx = 0, dy = 0;
    if (x1 - x0 <= Rt - L) dx = x0 < L ? L - x0 : x1 > Rt ? Rt - x1 : 0;
    if (y1 - y0 <= B - T) dy = y0 < T ? T - y0 : y1 > B ? B - y1 : 0;
    if (dx || dy) { fitted = false; ox += dx; oy += dy; changed(); }
  }

  function resize() {
    const r = canvas.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const c = W ? toWorld(W / 2, H / 2) : null;
    dpr = window.devicePixelRatio || 1;
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    calcFit();
    const pattern = (color, cross) => {
      const p = document.createElement('canvas'); p.width = p.height = 8 * dpr;
      const pc = p.getContext('2d'); pc.scale(dpr, dpr);
      pc.strokeStyle = color; pc.lineWidth = 1;
      pc.beginPath(); pc.moveTo(-2, 10); pc.lineTo(10, -2); pc.moveTo(-2, 2); pc.lineTo(2, -2); pc.moveTo(6, 10); pc.lineTo(10, 6);
      if (cross) { pc.moveTo(-2, -2); pc.lineTo(10, 10); pc.moveTo(6, -2); pc.lineTo(10, 2); pc.moveTo(-2, 6); pc.lineTo(2, 10); }
      pc.stroke();
      return ctx.createPattern(p, 'repeat');
    };
    hatch = pattern(C.gapLine, false); crossHatch = pattern(C.jamLine, true); hatchBase = pattern('rgba(200,208,205,0.38)', false);
    // Marginal cells: a sparse yellow stipple instead of a wash, so the imagery stays readable.
    stipple = [0.45, 0.7, 1].map((a, i) => {
      const p = document.createElement('canvas'); p.width = p.height = 8 * dpr;
      const pc = p.getContext('2d'); pc.scale(dpr, dpr);
      pc.fillStyle = `rgba(${C.marginal},${a})`; pc.fillRect(1, 1, 1.5, 1.5); if (i === 2) pc.fillRect(5, 5, 1.5, 1.5);
      return ctx.createPattern(p, 'repeat');
    });
    if (fitted || !c) fit();
    else { ox = W / 2 - c.x * k; oy = H / 2 - (S.h - c.y) * k; clamp(); changed(); }
  }
  new ResizeObserver(resize).observe(canvas);

  // Pan (drag), zoom (wheel / pinch / double-click). A drag over 4 px is a pan, not a click.
  let drag = null, dragged = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    dragged = false;
    if (claimPointer(e)) return;
    drag = { x: e.clientX, y: e.clientY, ox, oy, moved: false };
    dragged = false;
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) <= 4) return;
    drag.moved = true; dragged = true; fitted = false;
    canvas.style.cursor = 'grabbing';
    ox = drag.ox + dx; oy = drag.oy + dy; clamp(); changed();
  });
  const endDrag = () => { drag = null; canvas.style.cursor = ''; };
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect();
    const dy = e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY;
    zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0018)));
  }, { passive: false });
  canvas.addEventListener('dblclick', (e) => {
    const r = canvas.getBoundingClientRect();
    if (!canDblZoom(e.clientX - r.left, e.clientY - r.top)) return;
    zoomAt(e.clientX - r.left, e.clientY - r.top, e.shiftKey ? 0.5 : 2);
  });
  // True once after a pan, so the click that ends a drag is not taken as select/deploy.
  const consumeDrag = () => { const d = dragged; dragged = false; return d; };

  // ---- satellite imagery (Web Mercator tiles warped onto the UTM-aligned view) ----
  // Tile source: null until the app has decided between the local cache and the online service,
  // so no request leaves the machine before that.
  let tileSrc = null;
  function setTileSource(src) { tileSrc = src; tiles.clear(); lastOk = lastFail = 0; queueRedraw(); }
  const tiles = new Map();
  let lastOk = 0, lastFail = 0, redrawQueued = false;
  const queueRedraw = () => { if (redrawQueued) return; redrawQueued = true; requestAnimationFrame(() => { redrawQueued = false; if (last) render(last); onView(); }); };
  function getTile(z, x, y, load) {
    const key = `${z}/${x}/${y}`;
    let t = tiles.get(key);
    // A failed tile is retried with backoff (2 s, 4 s, ... 60 s), so imagery comes back by itself.
    if (load && (!t || (t.failed && Date.now() >= t.retryAt))) {
      const fails = t ? t.fails : 0;
      t = { img: new Image(), ok: false, failed: false, fails, retryAt: 0 };
      const rec = t;
      rec.img.onload = () => { rec.ok = true; rec.fails = 0; lastOk = Date.now(); queueRedraw(); };
      rec.img.onerror = () => { rec.failed = true; rec.fails++; rec.retryAt = Date.now() + Math.min(60000, 1000 * 2 ** rec.fails); lastFail = Date.now(); queueRedraw(); };
      rec.img.src = tileSrc.url(z, x, y);
      tiles.set(key, t);
      if (tiles.size > 600) for (const k of tiles.keys()) { tiles.delete(k); if (tiles.size <= 450) break; }
    }
    return t;
  }
  const tileLon = (x, z) => (x / 2 ** z) * 360 - 180;
  const tileLat = (y, z) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / 2 ** z))) * 180) / Math.PI;
  const tileScreen = (x, y, z) => { const l = toLocal(tileLat(y, z), tileLon(x, z)); return [sx(l.x), sy(l.y)]; };

  function imageryLayer(night) {
    const mid = toGeo((W / 2 - ox) / k, S.h - (H / 2 - oy) / k);
    if (!tileSrc) return;
    const z = Math.max(tileSrc.minZoom, Math.min(tileSrc.maxZoom, Math.round(Math.log2(156543.03392 * Math.cos((mid.lat * Math.PI) / 180) * k))));
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, drawn = 0;
    for (const [px, py] of [[0, 0], [W, 0], [0, H], [W, H]]) {
      const w = toWorld(px, py), g = toGeo(w.x, w.y);
      const tx = ((g.lon + 180) / 360) * 2 ** z, ty = ((1 - Math.asinh(Math.tan((g.lat * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z;
      x0 = Math.min(x0, tx); x1 = Math.max(x1, tx); y0 = Math.min(y0, ty); y1 = Math.max(y1, ty);
    }
    for (let ty = Math.floor(y0); ty <= Math.floor(y1); ty++) {
      for (let tx = Math.floor(x0); tx <= Math.floor(x1); tx++) {
        // Use the tile itself, or the nearest loaded ancestor while it is still loading.
        let t = getTile(z, tx, ty, true), d = 0;
        while ((!t || !t.ok) && d < 4 && z - d > tileSrc.minZoom) { d++; t = getTile(z - d, tx >> d, ty >> d, false); }
        if (!t || !t.ok) continue;
        drawn++;
        const [ax, ay] = tileScreen(tx, ty, z), [bx, by] = tileScreen(tx + 1, ty, z), [cx, cy] = tileScreen(tx, ty + 1, z);
        const n = 256 / 2 ** d, u = (tx - ((tx >> d) << d)) * n, v = (ty - ((ty >> d) << d)) * n;
        ctx.setTransform((dpr * (bx - ax)) / 256, (dpr * (by - ay)) / 256, (dpr * (cx - ax)) / 256, (dpr * (cy - ay)) / 256, dpr * ax, dpr * ay);
        ctx.drawImage(t.img, u, v, n, n, 0, 0, 256.6, 256.6);
      }
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (drawn) {   // muted and darkened, so the symbols carry the picture
      ctx.globalCompositeOperation = 'saturation'; ctx.fillStyle = `rgba(128,128,128,${IMAGERY.desaturate})`; ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = 'source-over';
      ctx.fillStyle = `rgba(6,9,10,${night ? IMAGERY.dimNight : IMAGERY.dim})`; ctx.fillRect(0, 0, W, H);
    }
  }
  // 'offline' while the most recent tile request failed, 'ok' once one has loaded since, else 'loading'.
  const satStatus = () => (lastFail > lastOk ? 'offline' : lastOk ? 'ok' : 'loading');

  function label(txt, x, y, color, size = 11, align = 'left', back = false) {
    ctx.font = `${size}px ${FONT}`; ctx.textAlign = align; ctx.textBaseline = 'middle';
    if (back) {
      const w = ctx.measureText(txt).width;
      const x0 = align === 'right' ? x - w : x;
      ctx.fillStyle = 'rgba(9,12,13,0.86)'; ctx.fillRect(Math.round(x0) - 3, Math.round(y - size / 2) - 2, Math.ceil(w) + 6, size + 3);
      ctx.fillStyle = color; ctx.fillText(txt, x, y); return;
    }
    ctx.lineWidth = 3; ctx.strokeStyle = C.halo; ctx.lineJoin = 'round';
    ctx.strokeText(txt, x, y); ctx.fillStyle = color; ctx.fillText(txt, x, y);
  }

  // A line with a dark casing so it reads on imagery.
  function seg(x1, y1, x2, y2, color, width, dash = [], alpha = 1) {
    ctx.lineCap = 'butt'; ctx.setLineDash(dash);
    ctx.globalAlpha = alpha; ctx.strokeStyle = C.casing; ctx.lineWidth = width + 2;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    ctx.globalAlpha = 1; ctx.setLineDash([]);
  }

  function backdrop(sat, night) {
    ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
    if (sat) imageryLayer(night);
    else { ctx.fillStyle = C.sector; ctx.fillRect(sx(0), sy(S.h), S.w * k, S.h * k); }
  }

  // A quiet picture at rest: areas are flat, low-contrast fills with one thin outline where the
  // class changes, not a checkerboard of cells.
  //   good               nothing
  //   marginal           faint yellow tint
  //   no link (baseline) dark veil
  //   link lost since    red hatch          } the only patterns, because they are the exceptions
  //   jammed             red cross-hatch    }
  function coverageLayer(cov, preview, baseCls) {
    const g = cov.grid, c = g.cell, show = preview || cov;
    const marg = new Path2D(), veil = new Path2D(), lost = new Path2D(), jam = new Path2D(), better = new Path2D(), worse = new Path2D();
    const edge = new Path2D(), edgeMarg = new Path2D(), edgeLost = new Path2D();
    const key = (x, y) => Math.round(x / c) * 100003 + Math.round(y / c);
    const at = new Map();
    for (let i = 0; i < g.n; i++) at.set(key(g.xs[i], g.ys[i]), i);
    // 0 no link (baseline), 1 marginal, 2 good, 3 link lost since the baseline
    const kind = (i) => (show.cls[i] === CLS.NONE ? (baseCls && baseCls[i] !== CLS.NONE ? 3 : 0) : show.cls[i] === CLS.MARGINAL ? 1 : 2);
    const border = (a, b, x1, y1, x2, y2) => {
      if (a === b) return;
      const p = a === 3 || b === 3 ? edgeLost : (a === 0) !== (b === 0) ? edge : edgeMarg;
      p.moveTo(x1, y1); p.lineTo(x2, y2);
    };
    for (let i = 0; i < g.n; i++) {
      // Snapped to whole pixels so neighbouring cells meet without seams.
      const x0 = Math.round(sx(g.xs[i])), x1 = Math.round(sx(g.xs[i] + c)), y0 = Math.round(sy(g.ys[i] + c)), y1 = Math.round(sy(g.ys[i]));
      if (x0 > W || y0 > H || x1 < 0 || y1 < 0) continue;
      const kd = kind(i);
      (kd === 0 ? veil : kd === 1 ? marg : kd === 3 ? lost : null)?.rect(x0, y0, x1 - x0, y1 - y0);
      if (show.jam[i]) jam.rect(x0, y0, x1 - x0, y1 - y0);
      const r = at.get(key(g.xs[i] + c, g.ys[i])), u = at.get(key(g.xs[i], g.ys[i] + c));
      if (r != null) border(kd, kind(r), x1 + 0.5, y0, x1 + 0.5, y1);
      if (u != null) border(kd, kind(u), x0, y0 + 0.5, x1, y0 + 0.5);
      if (preview && show.cls[i] !== cov.cls[i]) (show.cls[i] > cov.cls[i] ? better : worse).rect(x0 + 1.5, y0 + 1.5, x1 - x0 - 3, y1 - y0 - 3);
    }
    ctx.fillStyle = 'rgba(4,6,7,0.40)'; ctx.fill(veil);
    ctx.fillStyle = `rgba(${C.marginal},0.085)`; ctx.fill(marg);
    ctx.fillStyle = C.gapFill; ctx.fill(lost);
    // Anchor the patterns to the map, not the screen, so they do not crawl while panning.
    const hx = ((ox % 8) + 8) % 8, hy = ((oy % 8) + 8) % 8;
    for (const [pat, path] of [[hatch, lost], [crossHatch, jam]]) {
      ctx.save(); ctx.clip(path); ctx.translate(hx, hy); ctx.fillStyle = pat; ctx.fillRect(-hx, -hy, W + 8, H + 8); ctx.restore();
    }
    ctx.lineWidth = 1;
    ctx.strokeStyle = 'rgba(255,255,255,0.22)'; ctx.stroke(edge);
    ctx.strokeStyle = `rgba(${C.marginal},0.30)`; ctx.stroke(edgeMarg);
    ctx.strokeStyle = 'rgba(232,78,64,0.75)'; ctx.stroke(edgeLost);
    // Deploy preview: cells that would get better (white) or worse (red).
    ctx.strokeStyle = C.better; ctx.stroke(better); ctx.strokeStyle = C.worse; ctx.stroke(worse);
  }

  function polygon(pts, close) {
    ctx.beginPath();
    pts.forEach((p, i) => (i ? ctx.lineTo(sx(p.x), sy(p.y)) : ctx.moveTo(sx(p.x), sy(p.y))));
    if (close) ctx.closePath();
  }
  // Area of operations outline, and the polygon being drawn by the SET AO tool.
  // AO being edited: outline, square vertex handles, small midpoint handles (drag to insert a
  // vertex) and a move handle at the centre. Red while the shape is not acceptable.
  function aoEditLayer(ed) {
    const col = ed.invalid ? C.bad : C.accent, pts = ed.pts;
    polygon(pts, true);
    ctx.fillStyle = ed.invalid ? 'rgba(224,68,58,0.10)' : 'rgba(227,224,210,0.05)'; ctx.fill();
    ctx.strokeStyle = C.casing; ctx.lineWidth = 4; ctx.stroke();
    ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke();
    pts.forEach((p, i) => {             // midpoint of the edge after vertex i
      const q = pts[(i + 1) % pts.length], mx = Math.round((sx(p.x) + sx(q.x)) / 2), my = Math.round((sy(p.y) + sy(q.y)) / 2);
      ctx.fillStyle = C.halo; ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.globalAlpha = 0.85;
      ctx.beginPath(); ctx.rect(mx - 5.5, my - 5.5, 11, 11); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(mx - 3, my); ctx.lineTo(mx + 3, my); ctx.moveTo(mx, my - 3); ctx.lineTo(mx, my + 3); ctx.stroke();
      ctx.globalAlpha = 1;
    });
    const c = pts.reduce((a, p) => ({ x: a.x + p.x / pts.length, y: a.y + p.y / pts.length }), { x: 0, y: 0 });
    const cx = Math.round(sx(c.x)), cy = Math.round(sy(c.y));
    ctx.fillStyle = C.halo; ctx.strokeStyle = col; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(cx, cy, 12, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath();
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      ctx.moveTo(cx, cy); ctx.lineTo(cx + dx * 8, cy + dy * 8);
      ctx.moveTo(cx + dx * 8 - dx * 3 - dy * 3, cy + dy * 8 - dy * 3 - dx * 3); ctx.lineTo(cx + dx * 8, cy + dy * 8); ctx.lineTo(cx + dx * 8 - dx * 3 + dy * 3, cy + dy * 8 - dy * 3 + dx * 3);
    }
    ctx.stroke();
    pts.forEach((p, i) => {
      const x = Math.round(sx(p.x)), y = Math.round(sy(p.y)), on = i === ed.sel;
      ctx.fillStyle = on ? col : C.halo; ctx.strokeStyle = col; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.rect(x - 8, y - 8, 16, 16); ctx.fill(); ctx.stroke();
      if (on) { ctx.strokeStyle = C.halo; ctx.lineWidth = 1; ctx.strokeRect(x - 5.5, y - 5.5, 11, 11); }
    });
    if (ed.sel != null && pts[ed.sel]) label(`${ed.sel + 1}/${pts.length}`, sx(pts[ed.sel].x) + 14, sy(pts[ed.sel].y) - 16, col, 12, 'left', true);
  }

  function aoLayer(sc) {
    if (sc.aoEdit) { aoEditLayer(sc.aoEdit); return; }
    const d = sc.aoDraw;
    if (sc.ao.length >= 3) {
      polygon(sc.ao, true);
      ctx.setLineDash(d ? [4, 4] : []); ctx.globalAlpha = d ? 0.5 : 1;
      ctx.strokeStyle = C.casing; ctx.lineWidth = 3.5; ctx.stroke();
      ctx.strokeStyle = C.path; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.setLineDash([]); ctx.globalAlpha = 1;
      if (!d) { const t = sc.ao.reduce((a, p) => (p.y > a.y || (p.y === a.y && p.x < a.x) ? p : a)); label('AO', sx(t.x) + 7, sy(t.y) + 12, C.path, 13, 'left', true); }
    }
    if (!d) return;
    const pts = d.hover ? [...d.pts, d.hover] : d.pts;
    if (pts.length) {
      polygon(pts, false);
      ctx.strokeStyle = C.casing; ctx.lineWidth = 3.5; ctx.stroke();
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5; ctx.stroke();
      if (pts.length >= 3) { ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(sx(pts[pts.length - 1].x), sy(pts[pts.length - 1].y)); ctx.lineTo(sx(pts[0].x), sy(pts[0].y)); ctx.stroke(); ctx.setLineDash([]); }
    }
    d.pts.forEach((p, i) => { ctx.fillStyle = C.halo; ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.rect(sx(p.x) - (i ? 3 : 5), sy(p.y) - (i ? 3 : 5), i ? 6 : 10, i ? 6 : 10); ctx.fill(); ctx.stroke(); });
  }

  // Jammers: hostile (red diamond) marker and the zone where they cost CV.jamDegrade dB or more.
  // Jammers are an assessment injected by the simulator, not a detection: suspect affiliation
  // (dashed hostile frame) and a soft band for the estimated reach instead of a hard edge.
  function jammerLayer(sc) {
    for (const j of sc.env.jammers) {
      const px = Math.round(sx(j.x)), py = Math.round(sy(j.y)), r = jamRadius(j) * k;
      const g = ctx.createRadialGradient(px, py, r * 0.72, px, py, r * 1.28);
      g.addColorStop(0, 'rgba(224,68,58,0)'); g.addColorStop(0.5, 'rgba(224,68,58,0.30)'); g.addColorStop(1, 'rgba(224,68,58,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(px, py, r * 1.28, 0, Math.PI * 2); ctx.arc(px, py, r * 0.72, 0, Math.PI * 2, true); ctx.fill();
      ctx.fillStyle = '#3a0f0c'; ctx.strokeStyle = C.bad; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(px, py - 15); ctx.lineTo(px + 15, py); ctx.lineTo(px, py + 15); ctx.lineTo(px - 15, py); ctx.closePath(); ctx.fill();
      ctx.setLineDash([4, 3]); ctx.stroke(); ctx.setLineDash([]);
      ctx.strokeStyle = '#ffd9d5'; ctx.lineWidth = 1.4; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.moveTo(px - 7, py + 2); ctx.lineTo(px - 3, py - 3); ctx.lineTo(px, py + 3); ctx.lineTo(px + 3, py - 3); ctx.lineTo(px + 7, py + 2); ctx.stroke();
      label(`${j.id} JAMMER`, px + 21, py - 8, C.bad, 13, 'left', true);
      label('SIM INJECT \u00b7 ASSESSED', px + 21, py + 9, C.bad, 12, 'left', true);
      label(`REACH ~${(jamRadius(j) / 1000).toFixed(1)} KM`, px + 21, py + 25, C.bad, 12, 'left', true);
    }
  }

  // MGRS grid across the whole view: 1 km lines, plus 100 m lines when zoomed in.
  const gridStep = () => (k * 100 >= 30 ? 100 : 1000);
  const span = (lo, hi, step) => { const out = []; for (let m = Math.ceil(lo / step) * step; m <= hi; m += step) out.push(m); return out; };
  function gridLayer() {
    const step = gridStep(), a = toWorld(0, H), b = toWorld(W, 0);
    ctx.lineWidth = 1;
    const style = (v) => (v % 10000 === 0 ? C.gridMajor : v % 1000 === 0 ? (step === 100 ? C.gridMajor : C.grid) : C.gridFine);
    for (const e of span(S.e0 + a.x, S.e0 + b.x, step)) {
      const x = Math.round(sx(e - S.e0)) + 0.5;
      ctx.strokeStyle = style(e); ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (const n of span(S.n0 + a.y, S.n0 + b.y, step)) {
      const y = Math.round(sy(n - S.n0)) + 0.5;
      ctx.strokeStyle = style(n); ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
  }

  // Grid labels live in fixed gutters (left, bottom) so they stay readable when panned or zoomed.
  // MGRS numbering: 2 digits name a 1 km line, 3 digits a 100 m line.
  function gutterLayer(night) {
    const step = gridStep(), a = toWorld(0, H), b = toWorld(W, 0);
    ctx.fillStyle = night ? '#040403' : C.bg; ctx.fillRect(0, 0, GUT.l, H); ctx.fillRect(0, H - GUT.b, W, GUT.b);
    ctx.strokeStyle = '#2a383f'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(GUT.l + 0.5, 0); ctx.lineTo(GUT.l + 0.5, H - GUT.b + 0.5); ctx.lineTo(W, H - GUT.b + 0.5); ctx.stroke();
    const every = step === 100 ? (k * 100 >= 60 ? 1 : 2) : k * 1000 >= 64 ? 1 : k * 1000 >= 28 ? 2 : 5;
    const txt = (v) => (step === 100 ? String(Math.floor(v / 100) % 1000).padStart(3, '0') : String(Math.floor(v / 1000) % 100).padStart(2, '0'));
    ctx.font = `12px ${FONT}`; ctx.textBaseline = 'middle';
    ctx.textAlign = 'center';
    for (const e of span(S.e0 + a.x, S.e0 + b.x, step * every)) {
      const x = sx(e - S.e0); if (x < GUT.l + 12 || x > W - 10) continue;
      ctx.fillStyle = night ? '#6b6257' : e % 1000 === 0 ? C.gridTextHi : C.gridText; ctx.fillText(txt(e), x, H - GUT.b / 2 + 1);
    }
    ctx.textAlign = 'right';
    for (const n of span(S.n0 + a.y, S.n0 + b.y, step * every)) {
      const y = sy(n - S.n0); if (y < 8 || y > H - GUT.b - 6) continue;
      ctx.fillStyle = night ? '#6b6257' : n % 1000 === 0 ? C.gridTextHi : C.gridText; ctx.fillText(txt(n), GUT.l - 5, y);
    }
  }

  // Management by exception: a healthy link is neutral and solid; weak is yellow and dashed,
  // lost is red and dotted, so the states differ by pattern as well as by hue.
  const WEAK_DASH = [7, 4];
  const qColor = (m, path) => (m >= R.goodMargin ? (path ? C.path : C.link) : C.warn);

  function linksLayer(sc) {
    const P = (u) => [sx(u.x), sy(u.y)];
    if (sc.layers.links) {
      for (const l of sc.links) {
        const a = sc.byId.get(l.a), b = sc.byId.get(l.b);
        // Healthy links stay in the background; a marginal one is what should catch the eye.
        const ok = l.margin >= R.goodMargin;
        seg(...P(a), ...P(b), qColor(l.margin), 1, ok ? [] : WEAK_DASH, ok ? 0.3 : 0.9);
      }
    }
    // Lost units: red dashed line from the last relay that heard them.
    for (const u of sc.units) {
      if (u.status !== 'LOST' || u.via.length < 2) continue;
      const a = sc.byId.get(u.via[u.via.length - 2]); if (!a) continue;
      seg(...P(a), ...P(u), C.bad, 1.5, [3, 5]);
    }
    // Active paths GS -> ... -> UAV (or -> selected unit); dotted while the mesh is only on standby.
    for (const p of sc.paths) {
      for (let i = 1; i < p.ids.length; i++) {
        const a = sc.byId.get(p.ids[i - 1]), b = sc.byId.get(p.ids[i]);
        if (!a || !b) continue;
        const l = linkBetween(a, b, sc.env);
        const ok = l.margin >= R.goodMargin;
        seg(...P(a), ...P(b), ok && !p.sel ? C.link : qColor(l.margin, true), p.sel ? 2 : ok ? 1 : 1.5, !ok ? WEAK_DASH : sc.meshPrimary ? [] : [2, 5], p.sel ? 1 : ok ? 0.55 : 0.95);
        if (p.sel) label(`${Math.round(l.rssi)}`, (sx(a.x) + sx(b.x)) / 2 + 6, (sy(a.y) + sy(b.y)) / 2 - 8, qColor(l.margin, true), 12, 'left', true);
      }
    }
  }

  // APP-6 style friendly frames: rectangle (ground), arched open-bottom frame (air).
  function symbol(u, px, py, { planned = false, dim = false } = {}) {
    const air = u.role === 'BALLOON' || u.role === 'UAV';
    ctx.save(); ctx.translate(Math.round(px), Math.round(py)); ctx.scale(SYM, SYM);
    ctx.globalAlpha = dim ? 0.45 : 1;
    ctx.lineWidth = 1.5 / SYM * 1.2; ctx.strokeStyle = C.frame; ctx.fillStyle = planned ? 'rgba(18,48,63,0.35)' : C.frameFill;
    ctx.lineJoin = 'miter';
    if (planned) ctx.setLineDash([4, 3]);
    ctx.beginPath();
    if (air) { ctx.moveTo(-12, 9); ctx.lineTo(-12, -1); ctx.bezierCurveTo(-12, -13, 12, -13, 12, -1); ctx.lineTo(12, 9); }
    else ctx.rect(-12.5, -8.5, 25, 17);
    ctx.fill(); ctx.stroke(); ctx.setLineDash([]);
    ctx.strokeStyle = C.glyph; ctx.lineWidth = 1.25; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.beginPath();
    // Icons after MIL-STD-2525D, drawn by hand (approximations, not the standard's vector set).
    if (u.role === 'GS') {           // signal: flash from the upper-left to the lower-right corner
      ctx.moveTo(-12.5, -8.5); ctx.lineTo(6, 1.8); ctx.lineTo(-6, -1.8); ctx.lineTo(12.5, 8.5);
    } else if (u.role === 'RELAY') { // radio relay: signal flash through a circle
      ctx.arc(0, 0, 5, 0, Math.PI * 2);
      ctx.moveTo(-10.5, -7); ctx.lineTo(4.6, 1.4); ctx.lineTo(-4.6, -1.4); ctx.lineTo(10.5, 7);
    } else if (u.role === 'BALLOON') { // air 110700, tethered lighter than air: envelope, basket, tether
      ctx.ellipse(0, -3.4, 4.4, 3.5, 0, 0, Math.PI * 2);
      ctx.rect(-1.4, 1.2, 2.8, 2.2);
      ctx.moveTo(0, 3.4); ctx.quadraticCurveTo(1, 7, 6, 8);
    } else {                         // air 110300, unmanned aircraft: flattened V
      ctx.moveTo(-8, -2); ctx.lineTo(0, 3.5); ctx.lineTo(8, -2); ctx.lineTo(0, 0.5); ctx.closePath();
      ctx.fillStyle = C.glyph; ctx.fill();
    }
    ctx.stroke();
    ctx.restore();
  }

  // ---- unit layout: stacked symbols fan out on hover / selection, labels avoid symbols and each other ----
  const HW = 12.5 * SYM, HH = 8.5 * SYM, CLUSTER = 30;
  const SEVERITY = { OK: 0, STALE: 0, DEGRADED: 1, LOST: 2 };
  let placed = [], fanKey = null;
  function layout(sc) {
    const items = sc.units.map((u) => ({ u, tx: sx(u.x), ty: sy(u.y), x: sx(u.x), y: sy(u.y), fan: false, out: null }));
    const root = items.map((_, i) => i);
    const find = (i) => (root[i] === i ? i : (root[i] = find(root[i])));
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      if (Math.hypot(items[i].tx - items[j].tx, items[i].ty - items[j].ty) < CLUSTER) root[find(i)] = find(j);
    }
    const groups = new Map();
    items.forEach((it, i) => { const r = find(i); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(it); });
    let hovered = null;
    for (const g of groups.values()) {
      if (g.length < 2) continue;
      const cx = g.reduce((a, it) => a + it.tx, 0) / g.length, cy = g.reduce((a, it) => a + it.ty, 0) / g.length;
      const key = g.map((it) => it.u.id).sort().join(','), R = Math.max(40, g.length * 13);
      const near = sc.hover && Math.hypot(sc.hover.px - cx, sc.hover.py - cy) < (fanKey === key ? R + 44 : PICK);
      if (near) hovered = key;
      if (!near && !g.some((it) => it.u.id === sc.selId)) { for (const it of g) it.pile = g; continue; }
      g.sort((a, b) => a.u.id.localeCompare(b.u.id, 'en', { numeric: true }));
      g.forEach((it, n) => {
        const a = -Math.PI / 2 + (n * 2 * Math.PI) / g.length;
        it.x = cx + R * Math.cos(a); it.y = cy + R * Math.sin(a) * 0.8; it.fan = true; it.out = [Math.cos(a), Math.sin(a)];
      });
    }
    fanKey = hovered;
    for (const it of items) it.detail = it.u.id === sc.selId || (sc.hover && Math.hypot(sc.hover.px - it.x, sc.hover.py - it.y) < PICK);
    // Worst status is drawn last, i.e. on top; the selected unit above everything.
    items.sort((a, b) => (a.u.id === sc.selId) - (b.u.id === sc.selId) || SEVERITY[a.u.status] - SEVERITY[b.u.status]);
    return items;
  }

  // Label block: callsign, secondary line (AGL / EST), and a link-status chip
  // (filled = new, outline = acknowledged), the same language as the unit list.
  // Only the callsign at rest; height / position estimate are added for the selected or hovered
  // unit, and a status chip whenever there is an issue.
  function blockOf(u, detail) {
    const lost = u.status === 'LOST', stale = u.status === 'STALE';
    const lines = [{ t: u.id, size: 13, col: lost ? C.bad : u.status === 'DEGRADED' ? C.warn : C.text }];
    const sub = stale ? 'NO DATA' : u.fix === 'MESH' && !lost ? `EST \u00b1${u.epe}m` : (u.role === 'UAV' || u.role === 'BALLOON') && !lost ? `${u.alt}m AGL` : '';
    if (sub && (detail || stale)) lines.push({ t: sub, size: 12, col: '#a3b0b2' });
    if (lost || u.status === 'DEGRADED') lines.push({ t: lost ? 'LOST' : u.reason, size: 12, chip: lost ? C.bad : C.warn, known: u.known });
    let w = 0;
    for (const l of lines) { ctx.font = `${l.size}px ${FONT}`; l.w = ctx.measureText(l.t).width + (l.chip ? 8 : 0); w = Math.max(w, l.w); }
    return { lines, w: Math.ceil(w) + 6, h: lines.length * 16 + 2 };
  }
  function pileBlock(pile) {
    const worst = pile.reduce((a, it) => (SEVERITY[it.u.status] > SEVERITY[a.u.status] ? it : a)).u;
    const n = pile.filter((it) => it.u.status === worst.status).length;
    const lines = [{ t: `${pile.length} UNITS`, size: 13, col: C.text }];
    if (worst.status === 'LOST' || worst.status === 'DEGRADED') {
      lines.push({ t: `${n > 1 ? `${n} ` : ''}${worst.status === 'LOST' ? 'LOST' : worst.reason}`, size: 12, chip: worst.status === 'LOST' ? C.bad : C.warn, known: pile.every((it) => it.u.status === 'OK' || it.u.known) });
    }
    let w = 0;
    for (const l of lines) { ctx.font = `${l.size}px ${FONT}`; l.w = ctx.measureText(l.t).width + (l.chip ? 8 : 0); w = Math.max(w, l.w); }
    return { lines, w: Math.ceil(w) + 6, h: lines.length * 16 + 2 };
  }
  const hits = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  function placeLabels(items) {
    const symbols = items.map((it) => [it.x - HW - 3, it.y - HH - 3, it.x + HW + 3, it.y + HH + 3]);
    const taken = [];
    // Highest priority first: selected, then worst status.
    for (const it of [...items].reverse()) {
      // A collapsed pile gets one label ("3 UNITS" + its worst status); members are named when fanned out.
      if (it.pile && it.pile.labelled) { it.label = null; continue; }
      if (it.pile) it.pile.labelled = true;
      const b = it.pile ? pileBlock(it.pile) : blockOf(it.u, it.detail), own = items.indexOf(it), gap = 7;
      const cand = [];
      for (const far of [0, 26, 52]) {
        const dx = HW + gap + far, dy = HH + 5 + far;
        cand.push([it.x + dx, it.y - b.h / 2], [it.x - dx - b.w, it.y - b.h / 2], [it.x + HW * 0.4 + far, it.y - dy - b.h], [it.x + HW * 0.4 + far, it.y + dy],
          [it.x - b.w - HW * 0.4 - far, it.y - dy - b.h], [it.x - b.w - HW * 0.4 - far, it.y + dy]);
      }
      if (it.out) cand.unshift([it.x + it.out[0] * (HW + gap) + (it.out[0] < -0.3 ? -b.w : it.out[0] < 0.3 ? -b.w / 2 : 0), it.y + it.out[1] * (HH + gap + 6) + (it.out[1] < -0.3 ? -b.h : it.out[1] < 0.3 ? -b.h / 2 : 0)]);
      let pick = cand[0], n = 0;
      for (let c = 0; c < cand.length; c++) {
        const r = [cand[c][0], cand[c][1], cand[c][0] + b.w, cand[c][1] + b.h];
        if (r[0] < GUT.l + 2 || r[2] > W - 2 || r[1] < 2 || r[3] > H - GUT.b - 2) continue;
        if (symbols.some((s, i) => i !== own && !(it.pile && it.pile.includes(items[i])) && hits(r, s)) || taken.some((t) => hits(r, t))) continue;
        pick = cand[c]; n = c; break;
      }
      it.label = { x: pick[0], y: pick[1], b, leader: n >= (it.out ? 3 : 2) };
      taken.push([pick[0], pick[1], pick[0] + b.w, pick[1] + b.h]);
    }
  }
  function drawLabel(it) {
    if (!it.label) return;
    const { x, y, b, leader } = it.label;
    if (leader) {   // label moved away from its symbol: tie them together
      const lx = Math.max(x, Math.min(x + b.w, it.x)), ly = Math.max(y, Math.min(y + b.h, it.y));
      seg(it.x, it.y, lx, ly, C.text, 1, [], 0.7);
    }
    ctx.fillStyle = 'rgba(9,12,13,0.72)'; ctx.fillRect(Math.round(x), Math.round(y), b.w, b.h);
    ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    b.lines.forEach((l, i) => {
      const ly = Math.round(y) + 9 + i * 16;
      ctx.font = `${l.size}px ${FONT}`;
      if (l.chip) {
        const rx = Math.round(x) + 2.5, ry = ly - 7.5;
        ctx.strokeStyle = ctx.fillStyle = l.chip; ctx.lineWidth = 1;
        if (l.known) ctx.strokeRect(rx, ry, l.w, 14); else ctx.fillRect(rx - 0.5, ry - 0.5, l.w + 1, 15);
        ctx.fillStyle = l.known ? l.chip : '#100c02'; ctx.fillText(l.t, rx + 4, ly);
      } else { ctx.fillStyle = l.col; ctx.fillText(l.t, Math.round(x) + 3, ly); }
    });
  }

  function unitsLayer(sc) {
    placed = layout(sc);
    placeLabels(placed);
    // Fanned-out symbols keep a tie to where the unit really is.
    for (const it of placed) {
      if (!it.fan) continue;
      seg(it.tx, it.ty, it.x, it.y, C.text, 1, [], 0.8);
      ctx.fillStyle = C.text; ctx.beginPath(); ctx.arc(it.tx, it.ty, 2.5, 0, Math.PI * 2); ctx.fill();
    }
    for (const it of placed) {
      const u = it.u, px = it.x, py = it.y;
      const lost = u.status === 'LOST', stale = u.status === 'STALE';
      if (u.fix === 'MESH' && !lost) {   // position is a trilateration estimate
        ctx.strokeStyle = C.frame; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.arc(it.tx, it.ty, Math.max(u.epe * k, 16), 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
      }
      if (u.spd > 1 && !lost) {          // velocity leader
        const a = (u.hdg * Math.PI) / 180, len = 14 + Math.min(u.spd, 60) * 0.3, r0 = HW + 2;
        ctx.strokeStyle = C.frame; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(px + Math.sin(a) * r0, py - Math.cos(a) * r0); ctx.lineTo(px + Math.sin(a) * (r0 + len), py - Math.cos(a) * (r0 + len)); ctx.stroke();
      }
      if (sc.selId === u.id && ROLES[u.role].relay && !lost) {
        ctx.strokeStyle = C.accent; ctx.lineWidth = 1; ctx.globalAlpha = 0.7;
        ctx.beginPath(); ctx.arc(it.tx, it.ty, covRadius(u) * k, 0, Math.PI * 2); ctx.stroke(); ctx.globalAlpha = 1;
      }
      symbol(u, px, py, { dim: lost || stale });
      if (lost) {                        // broken link: the unit is not answering
        ctx.strokeStyle = C.halo; ctx.lineWidth = 5; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(px - HW + 3, py + HH - 3); ctx.lineTo(px + HW - 3, py - HH + 3); ctx.stroke();
        ctx.strokeStyle = C.bad; ctx.lineWidth = 2.5; ctx.stroke(); ctx.lineCap = 'butt';
      }
      if (sc.selId === u.id) {           // selection brackets
        ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5;
        const bx = HW + 6, by = HH + 6, t = 6; ctx.beginPath();
        for (const [qx, qy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
          ctx.moveTo(px + qx * bx, py + qy * (by - t)); ctx.lineTo(px + qx * bx, py + qy * by); ctx.lineTo(px + qx * (bx - t), py + qy * by);
        }
        ctx.stroke();
      }
    }
    for (const it of placed) drawLabel(it);
  }

  function ordersLayer(sc) {
    // Confirmed orders still being executed: planned position + track line.
    for (const o of sc.orders) {
      const u = sc.byId.get(o.unitId); if (!u) continue;
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1; ctx.setLineDash([2, 4]);
      ctx.beginPath(); ctx.moveTo(sx(u.x), sy(u.y)); ctx.lineTo(sx(o.x), sy(o.y)); ctx.stroke(); ctx.setLineDash([]);
      symbol(u, sx(o.x), sy(o.y), { planned: true });
      if (o.state === 'UNCONFIRMED') label('ORDER UNCONFIRMED — UNIT LOST', sx(o.x) + LBL, sy(o.y) - 7, C.warn, 13, 'left', true);
      else label(`${u.id} ORDER`, sx(o.x) + LBL, sy(o.y) - 7, C.accent, 12, 'left', true);
    }
    const d = sc.deploy; if (!d) return;
    const pt = d.pt || d.hover; const u = d.unitId && sc.byId.get(d.unitId);
    if (!pt) return;
    const px = sx(pt.x), py = sy(pt.y);
    if (u) {
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1; ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.moveTo(sx(u.x), sy(u.y)); ctx.lineTo(px, py); ctx.stroke();
      if (ROLES[u.role].relay) { ctx.beginPath(); ctx.arc(px, py, covRadius(u) * k, 0, Math.PI * 2); ctx.stroke(); }
      ctx.setLineDash([]);
      symbol(u, px, py, { planned: true });
      label(`${u.id} PLAN`, px + LBL, py - 7, C.accent, 13, 'left', true);
      if (d.delta) label(d.delta, px + LBL, py + 10, d.delta[0] === '+' ? C.path : d.delta[0] === '\u00b1' ? C.text : C.bad, 12, 'left', true);
    } else {
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(px - 9, py); ctx.lineTo(px + 9, py); ctx.moveTo(px, py - 9); ctx.lineTo(px, py + 9); ctx.stroke();
    }
    if (d.pt) { ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5; ctx.strokeRect(px - 3, py + 8.5 * SYM + 6.5, 6, 6); }
  }

  function render(sc) {
    last = sc;
    if (!W) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    backdrop(sc.layers.sat, sc.night);
    if (sc.layers.cov && sc.cov) coverageLayer(sc.cov, sc.deploy && sc.deploy.cov, sc.baseCls);
    gridLayer();
    aoLayer(sc);
    jammerLayer(sc);
    linksLayer(sc);
    ordersLayer(sc);
    unitsLayer(sc);
    if (sc.night) {   // low-luminance: scale every pixel down, slightly warm; hues are kept
      ctx.globalCompositeOperation = 'multiply'; ctx.fillStyle = IMAGERY.nightTint; ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = 'source-over';
    }
    gutterLayer(sc.night);
  }

  // Picks at the drawn position (fanned out or not); among stacked symbols the top one wins.
  function pick(px, py) {
    let best = null, bd = PICK;
    for (const it of placed) { const d = Math.hypot(it.x - px, it.y - py); if (d <= bd + 0.5) { bd = Math.min(bd, d); best = it.u; } }
    return best;
  }

  resize();
  return {
    render, toWorld, pick, resize, fit, panBy, zoomBy, centerOn, consumeDrag, setBounds, setTileSource, ensureVisible,
    toScreen: (x, y) => ({ x: sx(x), y: sy(y) }),
    scale: () => k, gridStep, zoom: () => k / kFit, satStatus,
    debugPlaced: () => placed.map((p) => ({ id: p.u.id, x: p.x, y: p.y, fan: p.fan })),
  };
}
