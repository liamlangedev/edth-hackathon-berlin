/* Serial capture core: line splitting, parsing and reliable delivery.
 *
 * Browser: loaded as a classic script, exposes window.MeshCapture.
 * Node (tests): require("./capture.js").
 * No DOM access in this file, so the rules are testable without a browser.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MeshCapture = api;
})(typeof self !== "undefined" ? self : this, function () {
  const MAX_LINE = 32768;
  const PREFIX = 200;
  const CC1101_FORMAT = "cc1101-receiver-text@c8d4a03";
  const SOUND_ACK_BASE_FORMAT = "cc1101-base-serial@9b9979b";

  /** Split a byte stream at newlines first; length limits apply per line. */
  class LineSplitter {
    constructor(maxLine = MAX_LINE) {
      this.decoder = new TextDecoder("utf-8");
      this.buffer = "";
      this.maxLine = maxLine;
      this.discard = null; // {prefix, length} while skipping an overlong line
    }

    push(bytes) {
      return this.consume(this.decoder.decode(bytes, { stream: true }));
    }

    consume(text) {
      const out = [];
      let start = 0;
      let index;
      while ((index = text.indexOf("\n", start)) >= 0) {
        const piece = text.slice(start, index);
        start = index + 1;
        if (this.discard) {
          this.discard.length += piece.length;
          out.push({ type: "overlong", prefix: this.discard.prefix, length: this.discard.length });
          this.discard = null;
          this.buffer = "";
          continue;
        }
        const line = (this.buffer + piece).replace(/\r$/, "");
        this.buffer = "";
        if (line.length > this.maxLine)
          out.push({ type: "overlong", prefix: line.slice(0, PREFIX), length: line.length });
        else if (line.trim()) out.push({ type: "line", text: line.trim() });
      }
      const rest = text.slice(start);
      if (this.discard) this.discard.length += rest.length;
      else {
        this.buffer += rest;
        if (this.buffer.length > this.maxLine) {
          this.discard = { prefix: this.buffer.slice(0, PREFIX), length: this.buffer.length };
          this.buffer = "";
        }
      }
      return out;
    }

    /** End of stream: flush the decoder and report what was left over. */
    end() {
      const out = this.consume(this.decoder.decode());
      if (this.discard) {
        out.push({ type: "overlong", prefix: this.discard.prefix, length: this.discard.length, truncated: true });
        this.discard = null;
      } else if (this.buffer.trim()) {
        out.push({ type: "incomplete", text: this.buffer.trim() });
      }
      this.buffer = "";
      return out;
    }
  }

  const CC1101_LINE =
    /^Got from node (\d+)\s+#(\d+)\s+value=(\d+)\s+RSSI=(-?\d+(?:\.\d+)?) dBm\s+LQI=(\d+)\s+received=(\d+) lost=(\d+) crcErr=(\d+)$/;

  /** Documented receiver output of hardware/cc1101-433mhz at c8d4a03. */
  function parseCc1101(line) {
    const m = CC1101_LINE.exec(line);
    if (m) {
      return {
        schemaVersion: 2,
        kind: "telemetry",
        format: CC1101_FORMAT,
        // 8-bit node id is only unique inside this radio protocol, hence the namespace
        nodeId: `cc1101:${m[1]}`,
        // counter is the wire message number; no boot id exists on the wire
        messageId: m[2],
        generatedAt: null, // transmitter has uptime only, no UTC time base
        readings: [
          { module: "sender", channel: "uptime", valueType: "numeric", value: Number(m[3]), unit: "s" },
          { module: "rx-link", channel: "rssi", valueType: "numeric", value: Number(m[4]), unit: "dBm" },
          { module: "rx-link", channel: "lqi", valueType: "raw", value: Number(m[5]) },
        ],
        receiverStats: { received: Number(m[6]), lost: Number(m[7]), crcErrors: Number(m[8]) },
        reportedPath: [],
        raw: line,
      };
    }
    if (line === "Packet damaged (CRC error)")
      return raw(line, "Funkpaket beschädigt (CRC-Fehler am Empfänger)", CC1101_FORMAT);
    const failure = /^(Radio start|Start receive|Read) failed, code (-?\d+)$/.exec(line);
    if (failure) return raw(line, `Empfänger meldet Fehler: ${failure[1]} (code ${failure[2]})`, CC1101_FORMAT);
    if (line.startsWith("CC1101 receiver ready") || line.startsWith("Check wiring"))
      return Object.assign(raw(line, null, CC1101_FORMAT), { note: "Statusmeldung des Empfängers" });
    return null;
  }

  const SOUND_ACK_REQUEST =
    /^REQUEST from node (\d{1,3})\s+sound #(\d{1,5})\s+value=(\d{1,5})\s+RSSI=(-?\d{1,3}(?:\.\d{1,2})?) dBm\s+LQI=(\d{1,3})\s+total=(\d{1,5})$/;

  /** PR #5's two base sketches share this output; this adapter only reads local USB logs. */
  function parseSoundAckBase(line) {
    const match = SOUND_ACK_REQUEST.exec(line);
    if (match) {
      const [from, counter, value, rssi, lqi, total] = match.slice(1).map(Number);
      if (from > 255 || lqi > 255 || [counter, value, total].some((number) => number > 65535))
        return raw(line, "Zähler oder Kennung außerhalb des Basis-Ausgabeformats", SOUND_ACK_BASE_FORMAT);
      return {
        schemaVersion: 2,
        kind: "telemetry",
        format: SOUND_ACK_BASE_FORMAT,
        nodeId: `cc1101-base-input:${from}`,
        messageId: match[2],
        generatedAt: null,
        readings: [
          { module: "forwarded", channel: "source-uptime", valueType: "numeric", value, unit: "s" },
          { module: "rx-link", channel: "rssi", valueType: "numeric", value: rssi, unit: "dBm" },
          { module: "rx-link", channel: "lqi", valueType: "raw", value: lqi },
        ],
        receiverStats: { requests: total },
        reportedPath: [],
        raw: line,
      };
    }
    if (line === "Base station ready. Listening for requests...")
      return Object.assign(raw(line, null, SOUND_ACK_BASE_FORMAT), { note: "Statusmeldung der Basis" });
    if (line === "Packet damaged (CRC error), no ACK sent")
      return raw(line, "Funkpaket beschädigt (CRC-Fehler an der Basis)", SOUND_ACK_BASE_FORMAT);
    if (/^Repeat of #\d{1,5} - ACK again, not counted again$/.test(line))
      return Object.assign(raw(line, null, SOUND_ACK_BASE_FORMAT), { note: "Von der Basis als Wiederholung gemeldet" });
    return null;
  }

  function raw(line, parserError, format) {
    const event = { schemaVersion: 1, kind: "raw", raw: line };
    if (parserError) event.parserError = parserError;
    if (format) event.format = format;
    return event;
  }

  /** Turn one splitter record into a source event (never throws). */
  function toEvent(record) {
    if (record.type === "overlong")
      return raw(
        record.prefix + "…",
        `Zeile zu lang (${record.length} Zeichen, Grenze ${MAX_LINE}); nur Anfang gespeichert` +
          (record.truncated ? ", Aufnahme endete in dieser Zeile" : ""),
      );
    if (record.type === "incomplete")
      return raw(record.text, "Unvollständiger Datensatz am Ende der Aufnahme (kein Zeilenende)");
    const line = record.text;
    let parsed = null;
    if (line.startsWith("{")) {
      try {
        parsed = JSON.parse(line);
      } catch {
        return raw(line, "JSON nicht lesbar");
      }
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && [1, 2].includes(parsed.schemaVersion)) {
        if (parsed.raw === undefined) parsed.raw = line;
        return parsed;
      }
      return raw(line, "JSON ohne bekanntes schemaVersion");
    }
    return parseSoundAckBase(line) || parseCc1101(line) || raw(line, "Format noch nicht zugeordnet");
  }

  /**
   * Reliable delivery of captured lines to the local API.
   * Each line gets a stable captureId; retries reuse it, so a lost response
   * never creates a second receipt. Write failures keep the original event.
   */
  class CaptureClient {
    constructor({ post, sessionId, onChange = () => {}, now = () => Date.now(), timeoutMs = 5000, maxAttempts = 6, sleep }) {
      this.post = post;
      this.sessionId = sessionId;
      this.onChange = onChange;
      this.now = now;
      this.timeoutMs = timeoutMs;
      this.maxAttempts = maxAttempts;
      this.sleep = sleep || ((ms) => new Promise((r) => setTimeout(r, ms)));
      this.seq = 0;
      this.stats = { stored: 0, replayed: 0, formatIssues: 0, rejected: 0, writeFailures: 0, conflicts: 0, pending: 0, lastStoredAt: null, lastError: null, failed: [] };
    }

    async capture(record) {
      const event = toEvent(record);
      this.seq += 1;
      const captureId = `s${this.sessionId}:${this.seq}`;
      const body = Object.assign({}, event, { sessionId: this.sessionId, captureId, hostReceivedAt: this.now() / 1000 });
      if (event.kind === "raw" && event.parserError) this.stats.formatIssues += 1;
      this.stats.pending += 1;
      this.onChange(this.stats);
      try {
        return await this.deliver(body, event);
      } finally {
        this.stats.pending -= 1;
        this.onChange(this.stats);
      }
    }

    async deliver(body, event) {
      for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
        let response;
        try {
          response = await this.post(body, this.timeoutMs);
        } catch (error) {
          // network error or timeout: outcome unknown, retry with the same captureId
          this.stats.lastError = { kind: "unknown-outcome", message: String(error.message || error), at: this.now() };
          this.stats.writeFailures += 1;
          await this.sleep(Math.min(4000, 250 * 2 ** (attempt - 1)));
          continue;
        }
        if (response.status === 200 || response.status === 201) {
          this.stats.stored += 1;
          if (response.data && response.data.replayed) this.stats.replayed += 1;
          this.stats.lastStoredAt = this.now();
          this.stats.lastError = null;
          return { outcome: "stored", row: response.data };
        }
        if (response.status === 400 && event.kind !== "raw") {
          // the structured content was rejected: keep the line itself as raw evidence
          this.stats.rejected += 1;
          return this.deliver(
            Object.assign({}, raw(body.raw || JSON.stringify(event), `Struktur abgelehnt: ${response.data?.error || "HTTP 400"}`), {
              sessionId: body.sessionId,
              captureId: `${body.captureId}:raw`,
              hostReceivedAt: body.hostReceivedAt,
            }),
            { kind: "raw" },
          );
        }
        if (response.status === 409) {
          this.stats.conflicts += 1;
          this.stats.lastError = { kind: "conflict", message: response.data?.error || "HTTP 409", at: this.now() };
          return { outcome: "conflict", error: this.stats.lastError };
        }
        if (response.status >= 500) {
          this.stats.writeFailures += 1;
          this.stats.lastError = { kind: "write-failed", message: response.data?.error || `HTTP ${response.status}`, at: this.now() };
          await this.sleep(Math.min(4000, 250 * 2 ** (attempt - 1)));
          continue;
        }
        this.stats.lastError = { kind: "rejected", message: response.data?.error || `HTTP ${response.status}`, at: this.now() };
        return { outcome: "rejected", error: this.stats.lastError };
      }
      // keep the event with its identity so nothing is silently lost
      this.stats.failed.push(body);
      return { outcome: "unsaved", body };
    }

    /** Retry events that exhausted their attempts (same captureId). */
    async retryFailed() {
      const queue = this.stats.failed.splice(0);
      const results = [];
      for (const body of queue) results.push(await this.deliver(body, body));
      return results;
    }
  }

  /** fetch-based poster with a bounded wait. */
  function fetchPoster(path) {
    return async (body, timeoutMs) => {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const response = await fetch(path, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
          signal: controller.signal,
        });
        let data = null;
        try {
          data = await response.json();
        } catch {
          data = null;
        }
        return { status: response.status, data };
      } finally {
        clearTimeout(timer);
      }
    };
  }

  return { LineSplitter, toEvent, parseCc1101, CaptureClient, fetchPoster, MAX_LINE, CC1101_FORMAT };
});
