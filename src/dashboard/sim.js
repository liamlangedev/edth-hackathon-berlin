// Simulated data source.
//
// DATA SOURCE INTERFACE (sim.js and serial.js implement the same thing):
//   source.on(fn)              subscribe; fn(msg) is called for every inbound message
//   source.start()             begin delivering messages
//   source.send(msg)           outbound command: { typ:'WAYPOINT', dst, seq, lat, lon }  go to a position
//                                                { typ:'ABORT', dst, seq, ref }          drop the order sent as seq `ref` (and only
//                                                                                        that one), then hold / resume route
//   source.setCondition(k, v)  'starlinkOff' | 'gpsJam' | 'jammer' | 'stealth'  (boolean)
//   source.sim                 true only for the simulator
//
// Inbound messages (mirror the firmware packet types, docs/architecture.md section 1):
//   { typ:'TELEMETRY', src, role, seq, lat, lon, alt, spd, hdg, imu, batt, rssi, lqi,
//     mode, band, rtt, via:[ids GS..src], fix:'GPS'|'MESH', epe }
//   { typ:'TX',   seq }             command left the ground station
//   { typ:'ACK',  src, seq, rtt }   end-to-end acknowledgement
//   { typ:'NACK', seq }             no ACK after retries
import { SECTOR as S, RADIO as R, ROLES, JAMMERS } from './config.js';
import { toGeo, toLocal } from './geo.js';
import { routes, linkBetween } from './model.js';

// Relocation speeds [m/s]. Time-compressed (roughly x10) so a redeploy is visible in a demo.
const MOVE_SPEED = { RELAY: 150, BALLOON: 120 };

const INIT = [
  { id: 'GS-1',  role: 'GS',      x: 3000,  y: 4500,  alt: 8,   batt: null },
  { id: 'R-1',   role: 'RELAY',   x: 5200,  y: 3200,  alt: 6,   batt: 84 },
  { id: 'R-2',   role: 'RELAY',   x: 10000, y: 4000,  alt: 6,   batt: 19 },
  { id: 'R-3',   role: 'RELAY',   x: 19500, y: 6000,  alt: 6,   batt: 71 },
  { id: 'R-4',   role: 'RELAY',   x: 17000, y: 13000, alt: 6,   batt: 92 },
  { id: 'B-1',   role: 'BALLOON', x: 6500,  y: 7000,  alt: 300, batt: 66 },
  { id: 'B-2',   role: 'BALLOON', x: 15500, y: 9500,  alt: 300, batt: 58 },
  { id: 'UAV-1', role: 'UAV', alt: 120, batt: 78, spd: 38, route: [[4500, 6500], [9500, 11500], [16500, 9000], [11500, 5200]] },
  { id: 'UAV-2', role: 'UAV', alt: 140, batt: 63, spd: 44, route: [[15500, 12500], [21800, 13400], [22300, 7000], [17000, 6800]] },
  { id: 'UAV-3', role: 'UAV', alt: 110, batt: 47, spd: 33, route: [[7500, 2800], [12500, 1200], [22800, 1600], [14000, 3600]] },
];

const rnd = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

export class SimSource {
  constructor() {
    this.sim = true;
    this.subs = [];
    this.cond = { starlinkOff: true, gpsJam: false, jammer: false, stealth: false };
    this.env = { jammers: [] };
    this.tickNo = 0;
    this.units = INIT.map((u) => ({
      ...u, seq: 0, up: true, target: null, wp: 0, turn: 0, orbit: 0, hdg: 0,
      x: u.route ? u.route[0][0] : u.x, y: u.route ? u.route[0][1] : u.y,
      v: 0,
    }));
  }

  on(fn) { this.subs.push(fn); }
  emit(msg) { for (const fn of this.subs) fn(msg); }
  setCondition(k, v) {
    this.cond[k] = v;
    this.env = { jammers: this.cond.jammer ? JAMMERS : [] };
  }
  fail(id) { const u = this.byId(id); if (u) u.up = false; }   // test hook: power a node off
  stop() { clearInterval(this.timer); }                         // test hook: the source goes silent
  byId(id) { return this.units.find((u) => u.id === id); }

  start() {
    this.tick();
    this.timer = setInterval(() => this.tick(), 1000);
  }

  send(msg) {
    if (msg.typ !== 'WAYPOINT' && msg.typ !== 'ABORT') return;
    setTimeout(() => {
      this.emit({ typ: 'TX', seq: msg.seq });
      this.deliver(msg, 0);
    }, rnd(250, 450));
  }

  deliver(msg, attempt) {
    const u = this.byId(msg.dst);
    const rt = u && u.up ? routes(this.units, this.env).get(u.id) : null;
    if (!rt) {
      if (attempt >= 2) { this.emit({ typ: 'NACK', seq: msg.seq }); return; }
      setTimeout(() => this.deliver(msg, attempt + 1), 2000);
      return;
    }
    const rtt = this.rtt(rt.path.length - 1);
    setTimeout(() => {
      // An abort that arrives after a newer order must not cancel the newer one.
      if (msg.typ === 'ABORT') { if (msg.ref == null || msg.ref === u.orderSeq) u.target = null; } else { u.target = toLocal(msg.lat, msg.lon); u.orderSeq = msg.seq; }
      this.emit({ typ: 'ACK', src: u.id, seq: msg.seq, rtt });
    }, 500 + rtt);
  }

  // Per hop: ~12 ms airtime + 0..25 ms forwarding jitter + processing, both directions.
  rtt(hops) { let t = 0; for (let i = 0; i < hops * 2; i++) t += 12 + rnd(0, 25) + 4; return Math.round(t); }

  move(u) {
    u.v = 0;
    if (u.role === 'UAV') {
      let tgt;
      if (u.target) {
        const d = Math.hypot(u.target.x - u.x, u.target.y - u.y);
        if (d < 400) {                 // on station: loiter
          u.orbit += u.spd / 250;
          tgt = { x: u.target.x + 250 * Math.cos(u.orbit), y: u.target.y + 250 * Math.sin(u.orbit) };
        } else tgt = u.target;
      } else {
        const w = u.route[u.wp];
        if (Math.hypot(w[0] - u.x, w[1] - u.y) < u.spd) { u.wp = (u.wp + 1) % u.route.length; u.turn = 3; }
        tgt = { x: u.route[u.wp][0], y: u.route[u.wp][1] };
      }
      this.step(u, tgt, u.spd);
    } else if (u.target) {
      this.step(u, u.target, MOVE_SPEED[u.role] || 0);
      if (Math.hypot(u.target.x - u.x, u.target.y - u.y) < 1) u.target = null;
    }
  }

  step(u, tgt, spd) {
    const dx = tgt.x - u.x, dy = tgt.y - u.y, d = Math.hypot(dx, dy);
    if (d < 1e-6) return;
    const s = Math.min(spd, d);
    u.x = clamp(u.x + (dx / d) * s, 0, S.w);
    u.y = clamp(u.y + (dy / d) * s, 0, S.h);
    u.hdg = (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;
    u.v = s;
  }

  tick() {
    this.tickNo++;
    for (const u of this.units) {
      if (!u.up) continue;
      this.move(u);
      if (u.batt != null) u.batt = Math.max(0, u.batt - (u.role === 'UAV' ? 0.03 : u.role === 'BALLOON' ? 0.012 : 0.006));
    }
    const rts = routes(this.units, this.env);
    for (const u of this.units) {
      if (!u.up) continue;
      const moving = u.v > 0.5;
      if (this.cond.stealth && !moving && u.role !== 'GS' && this.tickNo % 5) continue; // event-driven only
      u.seq++;
      const rt = rts.get(u.id);
      if (!rt) continue;
      const hops = rt.path.length - 1;
      // Packet error rate per hop rises as the fade margin shrinks.
      let ok = 1;
      for (let i = 1; i < rt.path.length; i++) {
        const m = linkBetween(this.byId(rt.path[i - 1]), this.byId(rt.path[i]), this.env).margin;
        ok *= 1 - Math.min(0.9, 0.003 + 0.5 * Math.exp(-m / 1.8));
      }
      if (hops && Math.random() > ok) continue;

      const lastMargin = hops ? rt.lastMargin : 40;
      let x = u.x, y = u.y, fix = 'GPS', epe = 5;
      if (this.cond.gpsJam && u.role === 'UAV') {   // mesh trilateration estimate
        epe = Math.round(rnd(90, 180));
        x += rnd(-epe, epe) * 0.6; y += rnd(-epe, epe) * 0.6; fix = 'MESH';
      }
      const g = toGeo(x, y);
      let imu = 'STATIC';
      if (u.role === 'UAV') imu = u.turn-- > 0 ? 'HI-DYN' : 'MOVING';
      else if (moving) imu = 'MOVING';
      else if (u.role === 'BALLOON' && Math.random() < 0.08) imu = 'SWAY';
      this.emit({
        typ: 'TELEMETRY', src: u.id, role: u.role, seq: u.seq,
        lat: g.lat, lon: g.lon,
        alt: Math.round(u.alt + (ROLES[u.role].relay && u.role !== 'BALLOON' ? 0 : rnd(-3, 3))),
        spd: Math.round(u.v), hdg: Math.round(u.hdg), imu,
        batt: u.batt == null ? null : Math.round(u.batt),
        rssi: hops ? Math.round(rt.lastRssi + rnd(-1.5, 1.5)) : null,
        lqi: hops ? Math.round(clamp(52 + lastMargin * 4 + rnd(-2, 2), 0, 99)) : null,
        mode: lastMargin < R.goodMargin ? 'NB 1K2' : 'STD 38K4',
        band: '868',
        rtt: hops ? this.rtt(hops) : 0,
        via: rt.path, fix, epe,
      });
    }
  }
}
