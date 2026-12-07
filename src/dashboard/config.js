// Static configuration. All modelling assumptions live here, not in the UI.

// Simulated scenario area. Real terrain: former Jueterbog training area, Brandenburg (DE).
// Local frame: x east / y north in metres from the SW corner, aligned to the UTM / MGRS grid.
export const SECTOR = {
  name: 'SECTOR KESTREL',
  zone: 33,                  // UTM zone (northern hemisphere)
  e0: 351000, n0: 5758000,   // UTM easting / northing of the SW corner [m]  -> MGRS 33U UT 51 58
  w: 24000, h: 16000,        // area the simulation plays in [m]
};

// Base map imagery (online only; the grid map is the offline fallback).
export const IMAGERY = {
  url: (z, x, y) => `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${z}/${y}/${x}`,
  local: (z, x, y) => `tiles/${z}/${x}/${y}.jpg`,   // cache written by tools/fetch_tiles.py
  attribution: 'Imagery \u00a9 Esri, Maxar, Earthstar Geographics, and the GIS User Community',
  minZoom: 6, maxZoom: 18,
  dim: 0.56,                 // dark overlay so symbols and coverage stay legible
  dimNight: 0.72,            // ... in night mode
  desaturate: 0.55,          // 0 = full colour, 1 = grey
  nightTint: 'rgb(150,134,118)', // the whole map is multiplied by this in night mode
};

// Link-budget assumptions (bare CC1101, 868 MHz, 38.4 kbit/s GFSK).
//   rssi = txDbm + 2*antGainDb - (pl1m + 10*n*log10(d_m))
//   n    = mean of the two endpoints' site exponents:
//          airborne (alt >= airborneAlt, clear Fresnel zone)  -> nAir
//          ground-sited (low mast, clutter in the near field) -> nGround
// Resulting ranges at goodMargin: balloon-balloon 10.9 km, balloon-ground 4.7 km, ground-ground 2.3 km;
// towards a UAV (uavLossDb included): balloon 5.5 km good / 8.7 km usable, ground relay 2.5 / 3.8 km.
export const RADIO = {
  txDbm: 10,
  antGainDb: 2,
  pl1m: 31.2,          // free-space loss at 1 m, 868 MHz [dB]
  nAir: 2.0,
  nGround: 2.4,
  airborneAlt: 100,    // [m AGL]
  sens: -104,          // RX sensitivity at 38.4 kbit/s [dBm]
  goodMargin: 6,       // link drawn green at or above this margin [dB]
  minMargin: 2,        // below this the link is not used by the mesh [dB]
  refRxAlt: 120,       // coverage is computed for a UAV at this altitude [m AGL]
  uavLossDb: 6,        // extra loss on any link to a UAV: antenna orientation while banking, airframe shadowing [dB]
  ttl: 4,              // max hops (managed flooding TTL)
};

// Coverage prediction thresholds, per AO cell (see model.js coverage()).
export const COVERAGE = {
  // Same thresholds as the mesh itself, so the map and the unit list agree: a UAV in a clear cell
  // has a healthy link, in a yellow cell it shows WEAK LINK, in a red cell it is lost.
  goodMargin: RADIO.goodMargin, // predicted link margin >= this: good, drawn without tint [dB]
  minMargin: RADIO.minMargin,   // >= this: marginal, yellow; below: no link, red hatch [dB]
  jamDegrade: 3,               // a cell losing at least this much to a jammer is drawn as jammed [dB]
  cellSizes: [250, 500, 1000], // selectable cell size [m]
  defaultCell: 500,
};

// Simulated jammers (ground based, broadband). inbandEirpDbm is the part of the jammer power
// that falls into our receive bandwidth; n is its path-loss exponent towards our receivers.
// With these numbers one jammer costs >= 3 dB out to about 2.4 km and >= 13 dB inside 1 km.
export const JAM = { cnrDb: 8 };   // carrier-to-noise ratio the receiver needs over the jamming [dB]
export const JAMMERS = [
  { id: 'JAM-1', x: 13200, y: 6800, inbandEirpDbm: 10, n: 2.6 },
];

export const ROLES = {
  GS:      { label: 'GND STN',   relay: true,  deployable: false },
  RELAY:   { label: 'GND RELAY', relay: true,  deployable: true  },
  BALLOON: { label: 'BLN RELAY', relay: true,  deployable: true  },
  UAV:     { label: 'UAV',       relay: false, deployable: true  },
};
// Live feed to bridge/cot_bridge.py (only while FEED is on).
export const FEED = { url: 'http://localhost:5191/snapshot', periodMs: 1000, staleS: 15 };

export const ROLE_ORDER = ['GS', 'RELAY', 'BALLOON', 'UAV'];

// Dashboard thresholds.
export const UI = {
  staleMs: 6000,          // no TELEMETRY for this long -> LOST
  staleStealthMs: 16000,  // static nodes report every 5 s in stealth
  lowBatt: 20,            // [%] caution
  critBatt: 10,           // [%] fault
  highLoss: 15,           // [%]
  lossWindow: 60,         // packets
  ageWarnMs: 2000,        // a unit row shows its data age once it is older than this
  ageWarnStealthMs: 6500, // ... for static nodes in stealth (they report every 5 s)
  hbWarnMs: 3000,         // source heartbeat: caution when the last message is older than this
  alarmOnDelayMs: 2000,   // a caution must persist this long before it raises an alarm
  tagOnMs: 2000,          // a caution must be present this long before a unit is tagged with it ...
  tagOffMs: 4000,         // ... and absent this long before the tag goes (no flicker)
  animFps: 12,            // map redraw rate while units are moving (positions are interpolated)
  armCovDrop: 2,          // a deploy must be armed when predicted coverage falls by this many points or more
  aoNudgeM: 25,           // EDIT AO: arrow keys move the selected point this far (Shift: 10x) [m]
  alarmRows: 3,           // alarm rows shown before "+N MORE"
  covDropWarn: 5,         // predicted coverage this many points under the baseline: caution
  covDropBad: 15,         // ... this many: red
  covDropClear: 3,        // alarm clears when the drop is back under this (hysteresis)
};
