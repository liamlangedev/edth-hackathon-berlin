# Dashboard

Operator UI (simulated data). Run: `cd src/dashboard && python3 -m http.server 5190`, then open http://localhost:5190 in Chrome.

- Data comes from `sim.js`; `serial.js` (`?src=serial`) is an untested Web Serial stub with the same interface. Modelling assumptions are in `config.js`.
- Deploy: `D` (or DEPLOY, or right-click the map) → pick unit (`1`–`9`, chip, or list) → click map → `Enter` to confirm, `Esc` to cancel.
- Map: drag to pan, wheel / pinch / double-click to zoom, `+` `-`, arrow keys, `F` to fit the sector. Double-click a unit in the list to centre on it.
