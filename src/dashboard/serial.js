// Web Serial data source (ground station over USB). Same interface as sim.js.
// STUB: assumes the ground-station firmware bridges newline-delimited JSON in the
// message shapes documented in sim.js. Not tested against hardware yet.
// Use with ?src=serial, then press CONNECT (requestPort needs a user gesture).
export class SerialSource {
  constructor({ baudRate = 115200 } = {}) { this.sim = false; this.subs = []; this.baudRate = baudRate; this.writer = null; }
  on(fn) { this.subs.push(fn); }
  start() {}

  async connect() {
    const port = await navigator.serial.requestPort();
    await port.open({ baudRate: this.baudRate });
    this.writer = port.writable.getWriter();
    this.read(port);
  }

  async read(port) {
    const reader = port.readable.pipeThrough(new TextDecoderStream()).getReader();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += value;
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i).trim();
        buf = buf.slice(i + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch { continue; }
        for (const fn of this.subs) fn(msg);
      }
    }
  }

  write(obj) { if (this.writer) this.writer.write(new TextEncoder().encode(JSON.stringify(obj) + '\n')); }
  send(msg) { this.write(msg); for (const fn of this.subs) fn({ typ: 'TX', seq: msg.seq }); }
  setCondition(key, value) { this.write({ typ: 'CFG', key, value }); }
}
