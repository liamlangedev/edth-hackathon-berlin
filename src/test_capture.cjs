// Tests for src/static/capture.js (Phase 2 acceptance): node --test src/test_capture.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { LineSplitter, toEvent, CaptureClient, MAX_LINE, CC1101_FORMAT } = require("./static/capture.js");

const encoder = new TextEncoder();

function splitInChunks(bytes, sizes) {
  const splitter = new LineSplitter();
  const records = [];
  let offset = 0;
  let i = 0;
  while (offset < bytes.length) {
    const size = sizes[i++ % sizes.length];
    records.push(...splitter.push(bytes.slice(offset, offset + size)));
    offset += size;
  }
  records.push(...splitter.end());
  return records;
}

test("1,100 short lines give identical records for every block size, UTF-8 safe", () => {
  const lines = [];
  for (let i = 0; i < 1100; i++) lines.push(`{"schemaVersion":1,"kind":"heartbeat","nodeId":"Stätiön-${i % 7}-°C-🛰","messageId":"${i}"}`);
  const bytes = encoder.encode(lines.join("\r\n") + "\n");
  const reference = splitInChunks(bytes, [bytes.length]);
  assert.equal(reference.length, 1100);
  assert.ok(reference.every((r) => r.type === "line"));
  for (const sizes of [[1], [2], [3], [7], [64], [4096], [5, 1, 13, 2, 255]]) {
    assert.deepEqual(splitInChunks(bytes, sizes), reference, `chunks ${sizes}`);
  }
  assert.equal(toEvent(reference[5]).nodeId, "Stätiön-5-°C-🛰");
});

test("an overlong line has an explained outcome and does not swallow its neighbours", () => {
  const long = "x".repeat(MAX_LINE + 10);
  const bytes = encoder.encode(`first\n${long}\nlast\n`);
  for (const sizes of [[bytes.length], [1000], [7]]) {
    const records = splitInChunks(bytes, sizes);
    assert.deepEqual(records.map((r) => r.type), ["line", "overlong", "line"]);
    assert.equal(records[1].length, MAX_LINE + 10);
    assert.equal(records[2].text, "last");
    const event = toEvent(records[1]);
    assert.equal(event.kind, "raw");
    assert.match(event.parserError, /Zeile zu lang \(32778 Zeichen/);
    assert.ok(event.raw.length < 300);
  }
});

test("the length check applies per line, not to a buffer of many short lines", () => {
  const many = Array.from({ length: 2000 }, (_, i) => `line-${i}-${"y".repeat(20)}`).join("\n") + "\n";
  const records = splitInChunks(encoder.encode(many), [many.length]);
  assert.equal(records.length, 2000);
  assert.ok(records.every((r) => r.type === "line"));
});

test("a record cut off at the end of the stream is reported as incomplete", () => {
  const records = splitInChunks(encoder.encode('{"schemaVersion":1,"kind":"heartbeat"\nGot from node 1  #6'), [9]);
  assert.equal(records.length, 2);
  assert.equal(toEvent(records[0]).parserError, "JSON nicht lesbar");
  const last = toEvent(records[1]);
  assert.equal(records[1].type, "incomplete");
  assert.match(last.parserError, /Unvollständiger Datensatz/);
});

test("documented CC1101 receiver output (fixture, not a capture) is parsed without invented facts", () => {
  const fixture = fs.readFileSync(path.join(__dirname, "..", "data", "fixtures", "cc1101-receiver-documented.txt"));
  const events = splitInChunks(fixture, [11]).map(toEvent);
  const [ready, got, crc, failed] = events;
  assert.equal(ready.kind, "raw");
  assert.equal(ready.parserError, undefined);
  assert.equal(got.kind, "telemetry");
  assert.equal(got.format, CC1101_FORMAT);
  assert.equal(got.nodeId, "cc1101:1");
  assert.equal(got.messageId, "64");
  assert.equal(got.bootId, undefined, "no boot id exists on the wire");
  assert.equal(got.generatedAt, null, "uptime is no UTC time");
  assert.deepEqual(got.readings.map((r) => [r.module, r.channel, r.value, r.unit ?? null]), [
    ["sender", "uptime", 67, "s"],
    ["rx-link", "rssi", -67.5, "dBm"],
    ["rx-link", "lqi", 14, null],
  ]);
  assert.deepEqual(got.receiverStats, { received: 50, lost: 0, crcErrors: 0 });
  assert.match(crc.parserError, /CRC/);
  assert.match(failed.parserError, /Radio start \(code -2\)/);
  // the Python contract accepts exactly these events
  const script = "import json,sys; sys.path.insert(0,'src'); import domain; [domain.validate_event(e) for e in json.load(sys.stdin)]; print('ok')";
  const out = execFileSync("python", ["-c", script], { input: JSON.stringify(events), cwd: path.join(__dirname, "..") });
  assert.equal(out.toString().trim(), "ok");
});

test("new CC1101 base output keeps the immediate input and unknown source time", () => {
  const fixture = fs.readFileSync(path.join(__dirname, "..", "data", "fixtures", "cc1101-base-serial-synthetic.txt"));
  const events = splitInChunks(fixture, [1, 7, 31]).map(toEvent);
  const [ready, got, repeat, crc] = events;
  assert.equal(ready.note, "Statusmeldung der Basis");
  assert.equal(got.kind, "telemetry");
  assert.equal(got.format, "cc1101-base-serial@9b9979b");
  assert.equal(got.nodeId, "cc1101-base-input:2");
  assert.equal(got.messageId, "50");
  assert.equal(got.generatedAt, null);
  assert.equal(got.bootId, undefined);
  assert.deepEqual(got.reportedPath, []);
  assert.deepEqual(got.readings.map((r) => [r.module, r.channel, r.value, r.unit ?? null]), [
    ["forwarded", "source-uptime", 125, "s"],
    ["rx-link", "rssi", -24.75, "dBm"],
    ["rx-link", "lqi", 14, null],
  ]);
  assert.deepEqual(got.receiverStats, { requests: 14 });
  assert.match(got.raw, /^REQUEST from node 2/);
  assert.equal(repeat.kind, "raw");
  assert.match(repeat.note, /Wiederholung/);
  assert.equal(crc.kind, "raw");
  assert.match(crc.parserError, /CRC/);
  const script = "import json,sys; sys.path.insert(0,'src'); import domain; [domain.validate_event(e) for e in json.load(sys.stdin)]; print('ok')";
  const out = execFileSync("python", ["-c", script], { input: JSON.stringify(events), cwd: path.join(__dirname, "..") });
  assert.equal(out.toString().trim(), "ok");
});

test("malformed or out-of-range base input is kept as raw evidence", () => {
  const line = "REQUEST from node 256  sound #50  value=125  RSSI=-24.75 dBm  LQI=14   total=14";
  assert.equal(toEvent({ type: "line", text: line }).kind, "raw");
  assert.equal(toEvent({ type: "line", text: line.replace("256", "2").replace("125", "65536") }).kind, "raw");
  assert.equal(toEvent({ type: "line", text: line.replace("  total=14", "") }).kind, "raw");
});

test("unknown text and foreign JSON stay raw evidence", () => {
  assert.equal(toEvent({ type: "line", text: "hello" }).parserError, "Format noch nicht zugeordnet");
  assert.equal(toEvent({ type: "line", text: '{"a":1}' }).parserError, "JSON ohne bekanntes schemaVersion");
  const v2 = toEvent({ type: "line", text: '{"schemaVersion":2,"kind":"heartbeat","nodeId":"n"}' });
  assert.equal(v2.kind, "heartbeat");
  assert.equal(v2.raw, '{"schemaVersion":2,"kind":"heartbeat","nodeId":"n"}');
});

function fakeServer({ failFirst = 0, loseResponses = 0, reject = false } = {}) {
  const rows = new Map();
  const calls = [];
  let failures = failFirst;
  let lost = loseResponses;
  return {
    rows,
    calls,
    post: async (body) => {
      calls.push(body);
      if (failures > 0) {
        failures -= 1;
        return { status: 503, data: { error: "Database unavailable; event was not acknowledged" } };
      }
      if (reject && body.kind !== "raw") return { status: 400, data: { error: "reading.value must be finite and numeric" } };
      const prior = rows.get(body.captureId);
      if (prior && JSON.stringify(prior) !== JSON.stringify(body)) return { status: 409, data: { error: "conflict" } };
      const replayed = Boolean(prior);
      rows.set(body.captureId, body);
      if (lost > 0) {
        lost -= 1;
        throw new Error("network: response lost after commit");
      }
      return { status: replayed ? 200 : 201, data: { id: rows.size, replayed } };
    },
  };
}

const record = { type: "line", text: '{"schemaVersion":1,"kind":"telemetry","nodeId":"S","bootId":"b","messageId":"1","readings":[]}' };
const noSleep = async () => {};

test("a lost response after commit is retried with the same capture id and stored once", async () => {
  const server = fakeServer({ loseResponses: 1 });
  const client = new CaptureClient({ post: server.post, sessionId: 3, sleep: noSleep, now: () => 1700000000000 });
  const result = await client.capture(record);
  assert.equal(result.outcome, "stored");
  assert.equal(server.rows.size, 1);
  assert.equal(server.calls.length, 2);
  assert.equal(server.calls[0].captureId, server.calls[1].captureId);
  assert.equal(client.stats.replayed, 1);
});

test("a database write failure keeps the valid message and its identity", async () => {
  const server = fakeServer({ failFirst: 2 });
  const client = new CaptureClient({ post: server.post, sessionId: 4, sleep: noSleep });
  const result = await client.capture(record);
  assert.equal(result.outcome, "stored");
  const stored = [...server.rows.values()][0];
  assert.equal(stored.kind, "telemetry", "a storage failure must not turn a valid message into a raw line");
  assert.equal(stored.messageId, "1");
  assert.equal(client.stats.writeFailures, 2);
});

test("exhausted retries keep the event queued for a later retry with the same id", async () => {
  const server = fakeServer({ failFirst: 10 });
  const client = new CaptureClient({ post: server.post, sessionId: 5, sleep: noSleep, maxAttempts: 3 });
  const result = await client.capture(record);
  assert.equal(result.outcome, "unsaved");
  assert.equal(client.stats.failed.length, 1);
  assert.equal(client.stats.lastError.kind, "write-failed");
  const id = client.stats.failed[0].captureId;
  const server2 = fakeServer();
  client.post = server2.post;
  const retried = await client.retryFailed();
  assert.equal(retried[0].outcome, "stored");
  assert.ok(server2.rows.has(id));
});

test("a structurally rejected message is kept as raw evidence with a derived id", async () => {
  const server = fakeServer({ reject: true });
  const client = new CaptureClient({ post: server.post, sessionId: 6, sleep: noSleep });
  const result = await client.capture(record);
  assert.equal(result.outcome, "stored");
  const [stored] = [...server.rows.values()];
  assert.equal(stored.kind, "raw");
  assert.match(stored.parserError, /Struktur abgelehnt/);
  assert.match(stored.captureId, /:raw$/);
  assert.equal(client.stats.rejected, 1);
});

test("two captured lines get distinct capture ids even with identical content", async () => {
  const server = fakeServer();
  const client = new CaptureClient({ post: server.post, sessionId: 7, sleep: noSleep });
  await client.capture(record);
  await client.capture(record);
  assert.equal(server.rows.size, 2, "two real receptions are two receipts");
});
