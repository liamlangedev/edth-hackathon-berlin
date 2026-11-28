# Dashboard

Operator UI (simulated data). Run: `cd src/dashboard && python3 -m http.server 5190`, then open http://localhost:5190 in Chrome.

- Data comes from `sim.js`; `serial.js` (`?src=serial`) is an untested Web Serial stub with the same interface. Modelling assumptions and thresholds are in `config.js`.
- Deploy: `D` (or DEPLOY, or right-click the map) → pick unit (`1`–`9`, chip, or list) → click the map or type an MGRS reference in TO → SEND (reads back unit and target). If the preview shows no link or less coverage, ARM first. `Esc` cancels; ABORT ORDER in the unit row recalls a sent order.
- Alarms: red above yellow, newest first; `K` acknowledges the top one, `Shift+K` the ones shown (three rows, `+N MORE` opens the rest). An alarm stays until it has cleared and been acknowledged. ACK is the operator's acknowledgement; radio delivery of an order reads DELIVERED / NOT DELIVERED.
- Coverage baseline: what the AO should have with every known unit online and no jamming. Cells without a link in the baseline are hatched grey, cells lost since are red. Acknowledging the coverage alarm does not change the baseline; SET BASELINE does.
- AO: `A` (or SET AO) → click the corner points or type them as MGRS → `Enter`, double-click or the first point closes it; CLEAR AO removes it. Coverage is rated only inside the AO; it is kept in the browser (localStorage).
- Map: drag to pan, wheel / pinch / double-click to zoom, `+` `-`, arrow keys, `F` to fit the AO. Double-click a unit in the list to centre on it. Satellite imagery (Esri World Imagery) needs internet; offline the plain MGRS grid map is shown.
- Night mode: `N` (or NIGHT in the top bar) switches to a low-luminance display; red and yellow keep their meaning.
- Export: EXPORT downloads units, AO and coverage as CoT XML (TAK), GeoJSON or KML.
- Live feed to TAK: `python3 src/dashboard/bridge/cot_bridge.py`, then switch FEED on. Units go out as CoT on UDP multicast 239.2.3.1:6969 (ATAK / WinTAK on the same network pick them up) and the latest picture is at http://localhost:5191/feed.geojson. `--iface <local IP>` picks the network interface, `--help` lists the rest. Simulated data is not transmitted unless the page is opened with `?simfeed=1`; it then goes out with `SIM-` prefixed UIDs and callsigns. CoT `time` is when a unit was last heard, `hae` is 9999999 (unknown; height above ground is in the remarks), a lost unit is sent once more and then goes stale.
