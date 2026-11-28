// Static configuration. All modelling assumptions live here, not in the UI.

// Fictional sector. Local frame: x east / y north in metres from the SW corner.
// lat0/lon0 only anchor the wire format (TELEMETRY carries lat/lon); terrain is invented.
export const SECTOR = {
  name: 'SECTOR KESTREL',
  gzd: '33U', sq: 'VT',      // MGRS-like prefix (not a real MGRS conversion)
  e0: 40000, n0: 20000,      // false easting / northing of the SW corner [m]
  w: 24000, h: 16000,        // sector size [m]
  cell: 1000,                // coverage cell size [m]
  lat0: 52.0, lon0: 13.0,
};

// Link-budget assumptions (bare CC1101, 868 MHz, 38.4 kbit/s GFSK).
//   rssi = txDbm + 2*antGainDb - (pl1m + 10*n*log10(d_m))
//   n    = mean of the two endpoints' site exponents:
//          airborne (alt >= airborneAlt, clear Fresnel zone)  -> nAir
//          ground-sited (low mast, clutter in the near field) -> nGround
// Resulting ranges at covMargin: air-air 6.9 km, ground-air 3.1 km, ground-ground 1.6 km.
export const RADIO = {
  txDbm: 10,
  antGainDb: 2,
  pl1m: 31.2,          // free-space loss at 1 m, 868 MHz [dB]
  nAir: 2.0,
  nGround: 2.4,
  airborneAlt: 100,    // [m AGL]
  sens: -104,          // RX sensitivity at 38.4 kbit/s [dBm]
  covMargin: 10,       // fade margin required to call a cell "covered" [dB]
  goodMargin: 6,       // link drawn green at or above this margin [dB]
  minMargin: 2,        // below this the link is not used by the mesh [dB]
  refRxAlt: 120,       // coverage is computed for a UAV at this altitude [m AGL]
  ttl: 4,              // max hops (managed flooding TTL)
};

export const ROLES = {
  GS:      { label: 'GND STN',   relay: true,  deployable: false },
  RELAY:   { label: 'GND RELAY', relay: true,  deployable: true  },
  BALLOON: { label: 'BLN RELAY', relay: true,  deployable: true  },
  UAV:     { label: 'UAV',       relay: false, deployable: true  },
};
export const ROLE_ORDER = ['GS', 'RELAY', 'BALLOON', 'UAV'];

// Dashboard thresholds.
export const UI = {
  staleMs: 6000,          // no TELEMETRY for this long -> LOST
  staleStealthMs: 16000,  // static nodes report every 5 s in stealth
  lowBatt: 20,            // [%] caution
  critBatt: 10,           // [%] fault
  highLoss: 15,           // [%]
  lossWindow: 60,         // packets
};
