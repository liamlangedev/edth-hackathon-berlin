// Canvas map: offline vector backdrop, coverage grid, mesh links, unit symbols, deploy preview.
import { SECTOR as S, RADIO as R, ROLES } from './config.js';
import { covRadius, linkBetween } from './model.js';

const C = {
  bg: '#090c0d', sector: '#0d1214', grid: '#1b2529', gridMajor: '#2a383f', gridFine: '#141c1f', gridText: '#5d6c70', gridTextHi: '#8a999c',
  wood: '#101b16', water: '#1d3d50', road: '#333c40', town: '#3d474b', townText: '#465256',
  cov1: 'rgba(78,118,150,0.20)', cov2: 'rgba(64,176,168,0.25)', cov2Edge: 'rgba(110,220,205,0.28)',
  gapFill: 'rgba(214,72,60,0.10)', gapLine: 'rgba(224,78,64,0.55)',
  gain: 'rgba(233,237,234,0.22)', lossC: 'rgba(224,68,58,0.32)',
  link: '#8d9a9c', path: '#e9edea', warn: '#e6b400', bad: '#e0443a',
  frame: '#7cc4ea', frameFill: '#12303f', glyph: '#d4ecf8',
  accent: '#d9d3bd', text: '#c5cfcc', halo: '#090c0d',
};
const FONT = '"SF Mono","JetBrains Mono",Menlo,Consolas,monospace';

// Invented terrain, coordinates in km.
const TERRAIN = {
  woods: [
    [[0.5, 9.5], [2.8, 8.8], [4.6, 10.2], [4.9, 12.6], [3.1, 14.4], [0.8, 13.6]],
    [[8.2, 12.8], [10.9, 12.2], [12.0, 13.6], [11.4, 15.4], [8.9, 15.6], [7.9, 14.3]],
    [[13.8, 1.0], [16.9, 0.6], [18.6, 2.2], [17.4, 4.0], [14.6, 3.6], [13.4, 2.3]],
    [[19.6, 9.4], [22.4, 9.0], [23.4, 11.2], [21.9, 12.6], [20.0, 11.8]],
    [[7.6, 7.2], [9.6, 6.9], [10.2, 8.6], [8.6, 9.4], [7.4, 8.6]],
  ],
  river: [[14.2, 16], [13.6, 13.5], [12.4, 11.8], [12.9, 9.6], [11.8, 7.4], [12.3, 5.0], [11.2, 2.6], [11.6, 0]],
  roads: [
    [[0, 4.2], [3, 4.5], [6.9, 5.5], [12.3, 5.0], [17.1, 6.4], [24, 5.8]],
    [[6.5, 0], [6.9, 5.5], [6.3, 10.1], [7.4, 16]],
    [[12.3, 5.0], [15.2, 9.0], [17.0, 13.0], [19.5, 16]],
  ],
  towns: [['DORNE', 6.9, 5.5], ['HALVEK', 12.3, 5.0], ['ORSTA', 17.1, 6.4], ['BRENN', 6.3, 10.1], ['KALM', 17.0, 13.0]],
};

// Screen padding kept free around the sector in the fitted view (gutters + overlays).
const PAD = { l: 36, r: 12, t: 42, b: 54 };
const GUT = { l: 30, b: 18 };   // grid-label gutters, always on screen

export function createMap(canvas, { onView = () => {} } = {}) {
  const ctx = canvas.getContext('2d');
  // View: k = px per metre, (ox, oy) = screen position of the sector's NW corner.
  let W = 0, H = 0, dpr = 1, k = 1, ox = 0, oy = 0, kFit = 1, fitted = true, hatch = null, last = null;

  const sx = (x) => ox + x * k;
  const sy = (y) => oy + (S.h - y) * k;
  const toWorld = (px, py) => ({ x: (px - ox) / k, y: S.h - (py - oy) / k });

  function fit() {
    fitted = true;
    k = kFit;
    ox = PAD.l + (W - PAD.l - PAD.r - S.w * k) / 2;
    oy = PAD.t + (H - PAD.t - PAD.b - S.h * k) / 2;
    changed();
  }
  // Keep the viewport centre inside the sector so the map cannot be lost off screen.
  function clamp() {
    const c = toWorld(W / 2, H / 2);
    const cx = Math.max(0, Math.min(S.w, c.x)), cy = Math.max(0, Math.min(S.h, c.y));
    ox += (c.x - cx) * k; oy -= (c.y - cy) * k;
  }
  function changed() { if (last) render(last); onView(); }
  function panBy(dx, dy) { fitted = false; ox += dx; oy += dy; clamp(); changed(); }
  function zoomAt(px, py, f) {
    const w = toWorld(px, py);
    const nk = Math.max(kFit * 0.5, Math.min(kFit * 16, k * f));
    if (nk === k) return;
    fitted = false; k = nk;
    ox = px - w.x * k; oy = py - (S.h - w.y) * k;
    clamp(); changed();
  }
  function zoomBy(f) { zoomAt((W + GUT.l) / 2, (H - GUT.b) / 2, f); }
  function centerOn(x, y) { fitted = false; ox = (W + GUT.l) / 2 - x * k; oy = (H - GUT.b) / 2 - (S.h - y) * k; clamp(); changed(); }

  function resize() {
    const r = canvas.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const c = W ? toWorld(W / 2, H / 2) : null;
    dpr = window.devicePixelRatio || 1;
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    kFit = Math.min((W - PAD.l - PAD.r) / S.w, (H - PAD.t - PAD.b) / S.h);
    const p = document.createElement('canvas'); p.width = p.height = 8 * dpr;
    const pc = p.getContext('2d'); pc.scale(dpr, dpr);
    pc.strokeStyle = C.gapLine; pc.lineWidth = 1;
    pc.beginPath(); pc.moveTo(-2, 10); pc.lineTo(10, -2); pc.moveTo(-2, 2); pc.lineTo(2, -2); pc.moveTo(6, 10); pc.lineTo(10, 6); pc.stroke();
    hatch = ctx.createPattern(p, 'repeat');
    if (fitted || !c) fit();
    else { ox = W / 2 - c.x * k; oy = H / 2 - (S.h - c.y) * k; clamp(); changed(); }
  }
  new ResizeObserver(resize).observe(canvas);

  // Pan (drag), zoom (wheel / pinch / double-click). A drag over 4 px is a pan, not a click.
  let drag = null, dragged = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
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
    zoomAt(e.clientX - r.left, e.clientY - r.top, e.shiftKey ? 0.5 : 2);
  });
  // True once after a pan, so the click that ends a drag is not taken as select/deploy.
  const consumeDrag = () => { const d = dragged; dragged = false; return d; };

  const poly = (pts, close) => {
    ctx.beginPath();
    pts.forEach(([x, y], i) => (i ? ctx.lineTo(sx(x * 1000), sy(y * 1000)) : ctx.moveTo(sx(x * 1000), sy(y * 1000))));
    if (close) ctx.closePath();
  };

  function label(txt, x, y, color, size = 11, align = 'left', back = false) {
    ctx.font = `${size}px ${FONT}`; ctx.textAlign = align; ctx.textBaseline = 'middle';
    if (back) {
      const w = ctx.measureText(txt).width;
      ctx.fillStyle = 'rgba(9,12,13,0.86)'; ctx.fillRect(Math.round(x) - 3, Math.round(y - size / 2) - 2, Math.ceil(w) + 6, size + 3);
      ctx.fillStyle = color; ctx.fillText(txt, x, y); return;
    }
    ctx.lineWidth = 3; ctx.strokeStyle = C.halo; ctx.lineJoin = 'round';
    ctx.strokeText(txt, x, y); ctx.fillStyle = color; ctx.fillText(txt, x, y);
  }

  function backdrop(layers) {
    ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = C.sector; ctx.fillRect(sx(0), sy(S.h), S.w * k, S.h * k);
    if (layers.terrain) {
      ctx.save(); ctx.beginPath(); ctx.rect(sx(0), sy(S.h), S.w * k, S.h * k); ctx.clip();
      ctx.fillStyle = C.wood; for (const w of TERRAIN.woods) { poly(w, true); ctx.fill(); }
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      ctx.strokeStyle = C.road; ctx.lineWidth = 1.25; for (const r of TERRAIN.roads) { poly(r); ctx.stroke(); }
      ctx.strokeStyle = C.water; ctx.lineWidth = 3.5; poly(TERRAIN.river); ctx.stroke();
      ctx.restore();
    }
  }

  function coverageLayer(cov, preview) {
    const cs = S.cell * k;
    for (let r = 0; r < cov.rows; r++) {
      for (let c = 0; c < cov.cols; c++) {
        const i = r * cov.cols + c;
        const n = preview ? preview.cells[i] : cov.cells[i];
        const x = sx(c * S.cell), y = sy((r + 1) * S.cell);
        if (x > W || y > H || x + cs < 0 || y + cs < 0) continue;
        if (n === 0) {
          ctx.fillStyle = C.gapFill; ctx.fillRect(x, y, cs, cs);
          // Anchor the hatch to the map, not the screen, so it does not crawl while panning.
          const hx = ((ox % 8) + 8) % 8, hy = ((oy % 8) + 8) % 8;
          ctx.save(); ctx.translate(hx, hy); ctx.fillStyle = hatch; ctx.fillRect(x - hx, y - hy, cs, cs); ctx.restore();
        } else {
          ctx.fillStyle = n >= 2 ? C.cov2 : C.cov1; ctx.fillRect(x, y, cs, cs);
          if (n >= 2) { ctx.fillStyle = C.cov2Edge; ctx.fillRect(x + cs / 2 - 1.5, y + cs / 2 - 1.5, 3, 3); }
        }
        if (preview) {   // cells that change state if the order is confirmed
          const was = cov.cells[i] > 0, will = n > 0;
          if (was !== will) { ctx.fillStyle = will ? C.gain : C.lossC; ctx.fillRect(x, y, cs, cs); }
        }
      }
    }
  }

  // Grid: 1 km lines, plus 100 m lines when zoomed in. Lines stay inside the sector.
  const gridStep = () => (k * 100 >= 30 ? 100 : 1000);
  function gridLayer() {
    const step = gridStep();
    const x0 = Math.round(sx(0)), x1 = Math.round(sx(S.w)), y0 = Math.round(sy(S.h)), y1 = Math.round(sy(0));
    ctx.lineWidth = 1;
    const style = (m) => (m % 5000 === 0 ? C.gridMajor : m % 1000 === 0 ? (step === 100 ? C.gridMajor : C.grid) : C.gridFine);
    for (let m = 0; m <= S.w; m += step) {
      const x = Math.round(sx(m)) + 0.5; if (x < -1 || x > W + 1) continue;
      ctx.strokeStyle = style(m); ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke();
    }
    for (let m = 0; m <= S.h; m += step) {
      const y = Math.round(sy(m)) + 0.5; if (y < -1 || y > H + 1) continue;
      ctx.strokeStyle = style(m); ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
    }
    ctx.strokeStyle = '#3a4a51'; ctx.strokeRect(x0 + 0.5, y0 + 0.5, x1 - x0, y1 - y0);
  }

  // Grid labels live in fixed gutters (left, bottom) so they stay readable when panned or zoomed.
  // 2 digits name a 1 km line, 3 digits a 100 m line.
  function gutterLayer() {
    const step = gridStep();
    ctx.fillStyle = C.bg; ctx.fillRect(0, 0, GUT.l, H); ctx.fillRect(0, H - GUT.b, W, GUT.b);
    ctx.strokeStyle = C.gridMajor; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(GUT.l + 0.5, 0); ctx.lineTo(GUT.l + 0.5, H - GUT.b + 0.5); ctx.lineTo(W, H - GUT.b + 0.5); ctx.stroke();
    const every = step === 100 ? 1 : k * 1000 >= 26 ? 1 : k * 1000 >= 13 ? 2 : 5;
    const txt = (base, m) => {
      const v = base + m;
      return step === 100 ? String(Math.floor(v / 100) % 1000).padStart(3, '0') : String(Math.floor(v / 1000) % 100).padStart(2, '0');
    };
    ctx.font = `10px ${FONT}`; ctx.textBaseline = 'middle';
    ctx.textAlign = 'center';
    for (let m = 0; m <= S.w; m += step * every) {
      const x = sx(m); if (x < GUT.l + 10 || x > W - 8) continue;
      ctx.fillStyle = m % 1000 === 0 ? C.gridTextHi : C.gridText; ctx.fillText(txt(S.e0, m), x, H - GUT.b / 2 + 1);
    }
    ctx.textAlign = 'right';
    for (let m = 0; m <= S.h; m += step * every) {
      const y = sy(m); if (y < 8 || y > H - GUT.b - 6) continue;
      ctx.fillStyle = m % 1000 === 0 ? C.gridTextHi : C.gridText; ctx.fillText(txt(S.n0, m), GUT.l - 5, y);
    }
  }

  // Town names give way to unit symbols and labels: try four placements, else drop the name.
  function townsLayer(units) {
    const boxes = units.map((u) => { const px = sx(u.x), py = sy(u.y); return [px - 20, py - 18, px + 84, py + 18]; });
    ctx.font = `10px ${FONT}`; ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
    for (const [name, x, y] of TERRAIN.towns) {
      const px = sx(x * 1000), py = sy(y * 1000), w = ctx.measureText(name).width;
      ctx.fillStyle = C.town; ctx.fillRect(px - 3, py - 3, 6, 6);
      for (const [dx, dy] of [[7, 9], [-w - 7, 9], [7, -9], [-w - 7, -9]]) {
        const r = [px + dx, py + dy - 6, px + dx + w, py + dy + 6];
        if (boxes.some((b) => r[0] < b[2] && r[2] > b[0] && r[1] < b[3] && r[3] > b[1])) continue;
        ctx.fillStyle = C.townText; ctx.fillText(name, px + dx, py + dy);
        break;
      }
    }
  }

  // Management by exception: a healthy link is neutral, only weak (yellow) and lost (red) carry colour.
  const qColor = (m, path) => (m >= R.goodMargin ? (path ? C.path : C.link) : C.warn);

  function linksLayer(sc) {
    ctx.lineCap = 'butt';
    if (sc.layers.links) {
      ctx.lineWidth = 1; ctx.globalAlpha = 0.5;
      for (const l of sc.links) {
        const a = sc.byId.get(l.a), b = sc.byId.get(l.b);
        ctx.strokeStyle = qColor(l.margin);
        ctx.beginPath(); ctx.moveTo(sx(a.x), sy(a.y)); ctx.lineTo(sx(b.x), sy(b.y)); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    // Lost units: red dashed line from the last relay that heard them.
    for (const u of sc.units) {
      if (u.status !== 'LOST' || u.via.length < 2) continue;
      const a = sc.byId.get(u.via[u.via.length - 2]); if (!a) continue;
      ctx.strokeStyle = C.bad; ctx.lineWidth = 1.5; ctx.setLineDash([3, 5]);
      ctx.beginPath(); ctx.moveTo(sx(a.x), sy(a.y)); ctx.lineTo(sx(u.x), sy(u.y)); ctx.stroke(); ctx.setLineDash([]);
    }
    // Active paths GS -> ... -> UAV (or -> selected unit).
    for (const p of sc.paths) {
      const solid = sc.meshPrimary;
      for (let i = 1; i < p.ids.length; i++) {
        const a = sc.byId.get(p.ids[i - 1]), b = sc.byId.get(p.ids[i]);
        if (!a || !b) continue;
        const l = linkBetween(a, b);
        ctx.strokeStyle = qColor(l.margin, true);
        ctx.lineWidth = p.sel ? 2.5 : 1.5;
        ctx.globalAlpha = p.sel ? 1 : 0.75;
        ctx.setLineDash(solid ? [] : [7, 5]);
        ctx.beginPath(); ctx.moveTo(sx(a.x), sy(a.y)); ctx.lineTo(sx(b.x), sy(b.y)); ctx.stroke();
        ctx.setLineDash([]); ctx.globalAlpha = 1;
        if (p.sel) label(`${Math.round(l.rssi)}`, (sx(a.x) + sx(b.x)) / 2 + 6, (sy(a.y) + sy(b.y)) / 2 - 8, qColor(l.margin, true), 10, 'left', true);
      }
    }
  }

  // APP-6 style friendly frames: rectangle (ground), arched open-bottom frame (air).
  function symbol(u, px, py, { planned = false, dim = false } = {}) {
    const air = u.role === 'BALLOON' || u.role === 'UAV';
    ctx.save(); ctx.translate(Math.round(px), Math.round(py));
    ctx.globalAlpha = dim ? 0.45 : 1;
    ctx.lineWidth = 1.5; ctx.strokeStyle = C.frame; ctx.fillStyle = planned ? 'rgba(18,48,63,0.35)' : C.frameFill;
    ctx.lineJoin = 'miter';
    if (planned) ctx.setLineDash([4, 3]);
    ctx.beginPath();
    if (air) { ctx.moveTo(-12, 9); ctx.lineTo(-12, -1); ctx.bezierCurveTo(-12, -13, 12, -13, 12, -1); ctx.lineTo(12, 9); }
    else ctx.rect(-12.5, -8.5, 25, 17);
    ctx.fill(); ctx.stroke(); ctx.setLineDash([]);
    ctx.strokeStyle = C.glyph; ctx.lineWidth = 1.4; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.beginPath();
    if (u.role === 'GS') {           // signal: zigzag corner to corner, with mast tick
      ctx.moveTo(-8, 5); ctx.lineTo(-1, -3); ctx.lineTo(1, 3); ctx.lineTo(8, -5);
    } else if (u.role === 'RELAY') { // radio relay: circle with zigzag
      ctx.arc(0, 0, 5, 0, Math.PI * 2);
      ctx.moveTo(-9, 2); ctx.lineTo(-2, -2); ctx.lineTo(2, 2); ctx.lineTo(9, -2);
    } else if (u.role === 'BALLOON') { // tethered balloon
      ctx.arc(0, -2.5, 3.6, 0, Math.PI * 2); ctx.moveTo(0, 1.1); ctx.lineTo(0, 7);
    } else {                         // UAV: shallow wing chevron
      ctx.moveTo(-8, -2); ctx.lineTo(0, 3.5); ctx.lineTo(8, -2); ctx.lineTo(0, 0.5); ctx.closePath();
    }
    ctx.stroke();
    ctx.restore();
  }

  function unitsLayer(sc) {
    for (const u of sc.units) {
      const px = sx(u.x), py = sy(u.y);
      const lost = u.status === 'LOST';
      if (u.fix === 'MESH' && !lost) {   // position is a trilateration estimate
        ctx.strokeStyle = C.frame; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.arc(px, py, Math.max(u.epe * k, 16), 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
      }
      if (u.spd > 1 && !lost) {          // velocity leader
        const a = (u.hdg * Math.PI) / 180, len = 14 + Math.min(u.spd, 60) * 0.3;
        ctx.strokeStyle = C.frame; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(px + Math.sin(a) * 12, py - Math.cos(a) * 12); ctx.lineTo(px + Math.sin(a) * (12 + len), py - Math.cos(a) * (12 + len)); ctx.stroke();
      }
      if (sc.selId === u.id && ROLES[u.role].relay && !lost) {
        ctx.strokeStyle = C.accent; ctx.lineWidth = 1; ctx.globalAlpha = 0.7;
        ctx.beginPath(); ctx.arc(px, py, covRadius(u) * k, 0, Math.PI * 2); ctx.stroke(); ctx.globalAlpha = 1;
      }
      symbol(u, px, py, { dim: lost });
      if (u.status !== 'OK') {           // status pip on the frame corner
        ctx.fillStyle = lost ? C.bad : C.warn; ctx.fillRect(Math.round(px) - 16, Math.round(py) - 13, 6, 6);
        ctx.strokeStyle = C.halo; ctx.lineWidth = 1; ctx.strokeRect(Math.round(px) - 16.5, Math.round(py) - 13.5, 7, 7);
      }
      if (sc.selId === u.id) {           // selection brackets
        ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5;
        const bx = 18, by = 15, t = 5; ctx.beginPath();
        for (const [qx, qy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
          ctx.moveTo(px + qx * bx, py + qy * (by - t)); ctx.lineTo(px + qx * bx, py + qy * by); ctx.lineTo(px + qx * (bx - t), py + qy * by);
        }
        ctx.stroke();
      }
      const col = lost ? C.bad : u.status === 'DEGRADED' ? C.warn : C.text;
      label(u.id, px + 18, py - 5, col, 11, 'left', true);
      const sub = lost ? 'LOST' : u.fix === 'MESH' ? `EST ±${u.epe}m` : (u.role === 'UAV' || u.role === 'BALLOON') ? `${u.alt}m` : '';
      if (sub) label(sub, px + 18, py + 8, lost ? C.bad : '#8b999c', 9.5, 'left', true);
    }
  }

  function ordersLayer(sc) {
    // Confirmed orders still being executed: planned position + track line.
    for (const o of sc.orders) {
      const u = sc.byId.get(o.unitId); if (!u) continue;
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1; ctx.setLineDash([2, 4]);
      ctx.beginPath(); ctx.moveTo(sx(u.x), sy(u.y)); ctx.lineTo(sx(o.x), sy(o.y)); ctx.stroke(); ctx.setLineDash([]);
      symbol(u, sx(o.x), sy(o.y), { planned: true });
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
      label(`${u.id} PLAN`, px + 18, py - 5, C.accent, 11, 'left', true);
    } else {
      ctx.strokeStyle = C.accent; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(px - 9, py); ctx.lineTo(px + 9, py); ctx.moveTo(px, py - 9); ctx.lineTo(px, py + 9); ctx.stroke();
    }
    if (d.pt) { ctx.strokeStyle = C.accent; ctx.lineWidth = 1.5; ctx.strokeRect(px - 2.5, py + 14.5, 5, 5); }
  }

  function render(sc) {
    last = sc;
    if (!W) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    backdrop(sc.layers);
    if (sc.layers.cov) coverageLayer(sc.cov, sc.deploy && sc.deploy.cov);
    gridLayer();
    if (sc.layers.terrain) townsLayer(sc.units);
    linksLayer(sc);
    ordersLayer(sc);
    unitsLayer(sc);
    gutterLayer();
  }

  function pick(px, py, units) {
    let best = null, bd = 18;
    for (const u of units) { const d = Math.hypot(sx(u.x) - px, sy(u.y) - py); if (d < bd) { bd = d; best = u; } }
    return best;
  }

  resize();
  return {
    render, toWorld, pick, resize, fit, panBy, zoomBy, centerOn, consumeDrag,
    toScreen: (x, y) => ({ x: sx(x), y: sy(y) }),
    scale: () => k, gridStep, zoom: () => k / kFit,
  };
}
