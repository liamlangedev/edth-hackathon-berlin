// Canvas map: offline vector backdrop, coverage grid, mesh links, unit symbols, deploy preview.
import { SECTOR as S, RADIO as R, ROLES } from './config.js';
import { covRadius, linkBetween } from './model.js';

const C = {
  bg: '#090c0d', sector: '#0d1214', grid: '#1b2529', gridMajor: '#26333a', gridText: '#5d6c70',
  wood: '#101b16', water: '#1d3d50', road: '#333c40', town: '#4a555a', townText: '#566367',
  cov1: 'rgba(96,150,170,0.10)', cov2: 'rgba(96,150,170,0.24)',
  gapFill: 'rgba(214,72,60,0.07)', gapLine: 'rgba(214,72,60,0.42)',
  gain: 'rgba(92,190,110,0.30)', lossC: 'rgba(214,72,60,0.30)',
  ok: '#58b368', warn: '#e0a030', bad: '#dc4c3f',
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

export function createMap(canvas) {
  const ctx = canvas.getContext('2d');
  let W = 0, H = 0, dpr = 1, k = 1, ox = 0, oy = 0, hatch = null, last = null;

  const sx = (x) => ox + x * k;
  const sy = (y) => oy + (S.h - y) * k;
  const toWorld = (px, py) => ({ x: (px - ox) / k, y: S.h - (py - oy) / k });

  function resize() {
    const r = canvas.getBoundingClientRect();
    dpr = window.devicePixelRatio || 1;
    W = r.width; H = r.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    const padL = 30, padB = 50, padT = 44, padR = 10;
    k = Math.min((W - padL - padR) / S.w, (H - padT - padB) / S.h);
    ox = padL + (W - padL - padR - S.w * k) / 2;
    oy = padT + (H - padT - padB - S.h * k) / 2;
    const p = document.createElement('canvas'); p.width = p.height = 8 * dpr;
    const pc = p.getContext('2d'); pc.scale(dpr, dpr);
    pc.strokeStyle = C.gapLine; pc.lineWidth = 1;
    pc.beginPath(); pc.moveTo(-2, 10); pc.lineTo(10, -2); pc.moveTo(-2, 2); pc.lineTo(2, -2); pc.moveTo(6, 10); pc.lineTo(10, 6); pc.stroke();
    hatch = ctx.createPattern(p, 'repeat');
    if (last) render(last);
  }
  new ResizeObserver(resize).observe(canvas);

  const poly = (pts, close) => {
    ctx.beginPath();
    pts.forEach(([x, y], i) => (i ? ctx.lineTo(sx(x * 1000), sy(y * 1000)) : ctx.moveTo(sx(x * 1000), sy(y * 1000))));
    if (close) ctx.closePath();
  };

  function label(txt, x, y, color, size = 11, align = 'left') {
    ctx.font = `${size}px ${FONT}`; ctx.textAlign = align; ctx.textBaseline = 'middle';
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
        if (n === 0) {
          ctx.fillStyle = C.gapFill; ctx.fillRect(x, y, cs, cs);
          ctx.fillStyle = hatch; ctx.fillRect(x, y, cs, cs);
        } else {
          ctx.fillStyle = n >= 2 ? C.cov2 : C.cov1; ctx.fillRect(x, y, cs, cs);
        }
        if (preview) {   // cells that change state if the order is confirmed
          const was = cov.cells[i] > 0, will = n > 0;
          if (was !== will) { ctx.fillStyle = will ? C.gain : C.lossC; ctx.fillRect(x, y, cs, cs); }
        }
      }
    }
  }

  function gridLayer() {
    ctx.lineWidth = 1;
    const cols = S.w / S.cell, rows = S.h / S.cell;
    for (let c = 0; c <= cols; c++) {
      const x = Math.round(sx(c * S.cell)) + 0.5;
      ctx.strokeStyle = c % 5 === 0 ? C.gridMajor : C.grid;
      ctx.beginPath(); ctx.moveTo(x, sy(S.h)); ctx.lineTo(x, sy(0)); ctx.stroke();
    }
    for (let r = 0; r <= rows; r++) {
      const y = Math.round(sy(r * S.cell)) + 0.5;
      ctx.strokeStyle = r % 5 === 0 ? C.gridMajor : C.grid;
      ctx.beginPath(); ctx.moveTo(sx(0), y); ctx.lineTo(sx(S.w), y); ctx.stroke();
    }
    ctx.strokeStyle = '#3a4a51'; ctx.strokeRect(Math.round(sx(0)) + 0.5, Math.round(sy(S.h)) + 0.5, Math.round(S.w * k), Math.round(S.h * k));
    ctx.font = `10px ${FONT}`; ctx.fillStyle = C.gridText; ctx.textBaseline = 'middle';
    ctx.textAlign = 'center';
    for (let c = 0; c < cols; c++) ctx.fillText(String((S.e0 / 1000 + c) % 100).padStart(2, '0'), sx((c + 0.5) * S.cell), sy(0) + 11);
    ctx.textAlign = 'right';
    for (let r = 0; r < rows; r++) ctx.fillText(String((S.n0 / 1000 + r) % 100).padStart(2, '0'), sx(0) - 7, sy((r + 0.5) * S.cell));
  }

  function townsLayer() {
    for (const [name, x, y] of TERRAIN.towns) {
      const px = sx(x * 1000), py = sy(y * 1000);
      ctx.fillStyle = C.town; ctx.fillRect(px - 3, py - 3, 6, 6);
      ctx.font = `10px ${FONT}`; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillStyle = C.townText; ctx.fillText(name, px + 7, py + 9);
    }
  }

  const qColor = (m) => (m >= R.goodMargin ? C.ok : C.warn);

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
    // Active paths GS -> ... -> UAV (or -> selected unit).
    for (const p of sc.paths) {
      const solid = sc.meshPrimary;
      for (let i = 1; i < p.ids.length; i++) {
        const a = sc.byId.get(p.ids[i - 1]), b = sc.byId.get(p.ids[i]);
        if (!a || !b) continue;
        const l = linkBetween(a, b);
        ctx.strokeStyle = qColor(l.margin);
        ctx.lineWidth = p.sel ? 3 : 2;
        ctx.globalAlpha = p.sel ? 1 : 0.8;
        ctx.setLineDash(solid ? [] : [7, 5]);
        ctx.beginPath(); ctx.moveTo(sx(a.x), sy(a.y)); ctx.lineTo(sx(b.x), sy(b.y)); ctx.stroke();
        ctx.setLineDash([]); ctx.globalAlpha = 1;
        if (p.sel) label(`${Math.round(l.rssi)}`, (sx(a.x) + sx(b.x)) / 2 + 6, (sy(a.y) + sy(b.y)) / 2 - 8, qColor(l.margin), 10);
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
      label(u.id, px + 17, py - 4, col, 11);
      const sub = lost ? 'LOST' : u.fix === 'MESH' ? `EST ±${u.epe}m` : (u.role === 'UAV' || u.role === 'BALLOON') ? `${u.alt}m` : '';
      if (sub) label(sub, px + 17, py + 8, lost ? C.bad : C.gridText, 9.5);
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
      label(`${u.id} PLAN`, px + 17, py - 4, C.accent, 11);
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
    if (sc.layers.terrain) townsLayer();
    linksLayer(sc);
    ordersLayer(sc);
    unitsLayer(sc);
  }

  function pick(px, py, units) {
    let best = null, bd = 18;
    for (const u of units) { const d = Math.hypot(sx(u.x) - px, sy(u.y) - py); if (d < bd) { bd = d; best = u; } }
    return best;
  }

  resize();
  return { render, toWorld, pick, resize, toScreen: (x, y) => ({ x: sx(x), y: sy(y) }) };
}
