const $ = (id) => document.getElementById(id);
const escapeHTML = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
let state = { events: [], work: [] };
let replay = null;
let port = null;
let reader = null;
let editing = null;
const clock = (seconds) => new Date(seconds * 1000).toLocaleString("de-DE");
const showError = (error) => {
  $("error").hidden = !error;
  $("error").textContent = error ? String(error.message || error) : "";
};

async function api(path, body) {
  const response = await fetch(
    path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function currentEvents() {
  if (!replay) return state.events;
  return replay.events.slice(0, Number($("cursor").value) + 1).reverse();
}

function renderNetwork() {
  const events = currentEvents();
  const now = replay ? events[0]?.receivedAt || replay.exportedAt : Date.now() / 1000;
  const timeout = Math.max(1, Math.min(3600, Number($("timeout").value) || 15));
  const nodes = new Map();
  const edges = new Map();
  for (const row of [...events].reverse()) {
    const event = row.event;
    if (event.kind === "raw" || !event.nodeId) continue;
    const node = nodes.get(event.nodeId) || { id: event.nodeId };
    node.lastHeard = row.receivedAt;
    if (event.kind === "telemetry" && !row.duplicate) {
      const generated = event.generatedAt ? Date.parse(event.generatedAt) / 1000 : null;
      const prior = node.sample?.event.generatedAt
        ? Date.parse(node.sample.event.generatedAt) / 1000
        : null;
      if (!node.sample || generated === null || prior === null || generated >= prior)
        node.sample = row;
    }
    nodes.set(event.nodeId, node);
    const path = event.reportedPath || [];
    for (let i = 1; i < path.length; i++) {
      const from = path[i - 1],
        to = path[i];
      edges.set(JSON.stringify([from, to]), { from, to, eventId: row.id, time: row.receivedAt });
    }
  }
  $("mode").textContent = replay
    ? "REPLAY · Gespeicherter Lauf"
    : `LIVE · ${events.length ? "Empfangsprotokoll" : "Keine Daten"}`;
  $("nodeCount").textContent = nodes.size;
  $("eventCount").textContent = events.length;
  $("duplicateCount").textContent = events.filter((r) => r.duplicate).length;
  $("nodes").innerHTML = nodes.size
    ? [...nodes.values()]
        .map((node) => {
          const sample = node.sample;
          const age = sample?.event.generatedAt
            ? now - Date.parse(sample.event.generatedAt) / 1000
            : null;
          let status = "Datenalter unbekannt",
            badge = "";
          if (age !== null) {
            status = age <= timeout ? "FRESH" : "STALE";
            badge = age <= timeout ? "fresh" : "stale";
          }
          const readings = sample?.event.readings || [];
          return `<article class="node"><div class="nodeHead"><strong>${escapeHTML(node.id)}</strong><span class="badge ${badge}">${status}</span></div><p>Zuletzt gehört ${Math.max(0, Math.round(now - node.lastHeard))} s zuvor${age === null ? "" : ` · Quelldaten ${Math.max(0, Math.round(age))} s alt`}<br>${sample ? `Letzter Datensatz empfangen ${clock(sample.receivedAt)}${sample.dedupeAvailable ? "" : " · Duplikaterkennung unvollständig"}` : "Noch kein Quelldatensatz"}</p>${readings.map((r) => `<span class="reading"><small>${escapeHTML(r.name)}</small>${escapeHTML(r.value)} ${escapeHTML(r.unit)}</span>`).join("")}</article>`;
        })
        .join("")
    : '<p class="empty">Noch keine strukturierte Stationsmeldung empfangen. Rohzeilen stehen im Empfangsprotokoll.</p>';
  $("edges").innerHTML =
    [...edges.values()]
      .map(
        (edge) =>
          `<div>${escapeHTML(edge.from)} → ${escapeHTML(edge.to)} · Ereignis #${escapeHTML(edge.eventId)} · ${clock(edge.time)}</div>`,
      )
      .join("") || "Noch kein Pfad in den empfangenen Daten gemeldet.";
  drawGraph(nodes, edges);
  $("events").innerHTML =
    events
      .slice(0, 200)
      .map(
        (row) =>
          `<tr><td>${clock(row.receivedAt)}<br>#${escapeHTML(row.id)}</td><td>${escapeHTML(row.event.nodeId || "Unbekannt")}</td><td>${escapeHTML(row.event.kind)}${row.duplicate ? "<br>Duplikat" : ""}</td><td><details><summary>${escapeHTML(row.event.parserError || row.event.raw?.slice(0, 100) || row.event.messageId || "Ereignis öffnen")}</summary><pre>${escapeHTML(JSON.stringify(row, null, 2))}</pre></details></td></tr>`,
      )
      .join("") || '<tr><td colspan="4">Noch keine Ereignisse.</td></tr>';
  if (replay) $("replayTime").textContent = clock(now);
}

function drawGraph(nodes, edges) {
  const canvas = $("graph"),
    ctx = canvas.getContext("2d");
  const ids = new Set(nodes.keys());
  edges.forEach((edge) => {
    ids.add(edge.from);
    ids.add(edge.to);
  });
  const positions = new Map(
    [...ids].map((id, i) => [
      id,
      {
        x: 400 + 270 * Math.cos((i * 2 * Math.PI) / ids.size),
        y: 190 + 130 * Math.sin((i * 2 * Math.PI) / ids.size),
      },
    ]),
  );
  ctx.clearRect(0, 0, 800, 400);
  ctx.strokeStyle = "#6f9da7";
  ctx.lineWidth = 2;
  edges.forEach((edge) => {
    const a = positions.get(edge.from),
      b = positions.get(edge.to);
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
  });
  ctx.font = "16px Arial";
  ctx.textAlign = "center";
  positions.forEach((point, id) => {
    ctx.fillStyle = nodes.has(id) ? "#087a80" : "#7a8d97";
    ctx.beginPath();
    ctx.arc(point.x, point.y, 9, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#173c4b";
    ctx.fillText(id.slice(0, 32), point.x, point.y + 30);
  });
  if (!ids.size) {
    ctx.fillStyle = "#627984";
    ctx.fillText("Warte auf echte Stationsmeldungen", 400, 190);
  }
}

function renderWork() {
  $("workItems").innerHTML =
    state.work
      .map(
        (item) =>
          `<article class="workItem"><span class="badge">${item.kind === "task" ? "Aufgabe" : "Entscheidung"} · ${{ open: "Offen", active: "In Arbeit / Prüfung", done: "Erledigt / entschieden" }[item.status]}</span><h3>${escapeHTML(item.title)}</h3><p>${escapeHTML(item.owner || "Verantwortlich noch offen")}</p><p>${escapeHTML(item.notes)}</p><button data-edit="${item.id}">Bearbeiten</button></article>`,
      )
      .join("") ||
    '<p class="empty">Die erste Aufgabe oder offene Entscheidung links erfassen.</p>';
}

async function refresh() {
  try {
    state = await api("/api/state");
    renderNetwork();
    renderWork();
  } catch (error) {
    showError(error);
  }
}

document.querySelectorAll("[data-tab]").forEach((button) =>
  button.addEventListener("click", () => {
    document
      .querySelectorAll(".tab")
      .forEach((tab) => (tab.hidden = tab.id !== button.dataset.tab));
    document
      .querySelectorAll("[data-tab]")
      .forEach((tab) => tab.classList.toggle("selected", tab === button));
  }),
);
$("timeout").addEventListener("input", renderNetwork);
$("cursor").addEventListener("input", renderNetwork);
$("cancelEdit").onclick = () => {
  editing = null;
  $("workForm").reset();
  $("formTitle").textContent = "Aufgabe oder Entscheidung erfassen";
};
$("workItems").onclick = (event) => {
  const button = event.target.closest("[data-edit]");
  if (!button) return;
  editing = state.work.find((item) => item.id === Number(button.dataset.edit));
  for (const key of ["kind", "title", "owner", "status", "notes"])
    $("workForm").elements[key].value = editing[key];
  $("formTitle").textContent = "Eintrag bearbeiten";
};
$("workForm").onsubmit = async (event) => {
  event.preventDefault();
  try {
    await api("/api/work", { ...editing, ...Object.fromEntries(new FormData(event.target)) });
    $("cancelEdit").click();
    showError(null);
    await refresh();
  } catch (error) {
    showError(error);
  }
};
$("export").onclick = async () => {
  try {
    const data = await api("/api/export");
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "mesh-capture.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    showError(error);
  }
};
$("import").onchange = async (event) => {
  try {
    if (port) throw new Error("USB vor dem Öffnen eines Replays trennen.");
    const file = event.target.files[0];
    if (!file) return;
    if (file.size > 20000000) throw new Error("Replay maximal 20 MB.");
    const data = JSON.parse(await file.text());
    if (
      data.schemaVersion !== 1 ||
      !Array.isArray(data.events) ||
      !Number.isFinite(data.exportedAt)
    )
      throw new Error("Ungültiger Export.");
    for (const row of data.events) {
      if (
        !Number.isFinite(row.receivedAt) ||
        !row.event ||
        !["raw", "telemetry", "heartbeat"].includes(row.event.kind)
      )
        throw new Error("Ungültiges Replay-Ereignis.");
      if (
        row.event.reportedPath &&
        (!Array.isArray(row.event.reportedPath) ||
          row.event.reportedPath.some((id) => typeof id !== "string"))
      )
        throw new Error("Ungültige Pfadangabe.");
      if (
        row.event.readings &&
        (!Array.isArray(row.event.readings) ||
          row.event.readings.some(
            (r) => !r || typeof r.name !== "string" || !Number.isFinite(r.value),
          ))
      )
        throw new Error("Ungültige Messwerte.");
    }
    data.events.sort((a, b) => a.receivedAt - b.receivedAt || a.id - b.id);
    replay = data;
    $("cursor").max = Math.max(0, data.events.length - 1);
    $("cursor").value = $("cursor").max;
    $("replay").hidden = false;
    $("live").hidden = false;
    $("connect").disabled = true;
    showError(null);
    renderNetwork();
  } catch (error) {
    showError(error);
  } finally {
    event.target.value = "";
  }
};
$("live").onclick = () => {
  replay = null;
  $("replay").hidden = true;
  $("live").hidden = true;
  $("connect").disabled = !navigator.serial;
  renderNetwork();
};

async function captureLine(line) {
  let event;
  try {
    event = JSON.parse(line);
  } catch {
    event = null;
  }
  if (!event || typeof event !== "object" || event.schemaVersion !== 1) {
    event = {
      schemaVersion: 1,
      kind: "raw",
      raw: line,
      parserError: "Format noch nicht zugeordnet",
    };
  } else {
    event.raw = line;
  }
  try {
    await api("/api/events", event);
  } catch (error) {
    if (event.kind === "raw") throw error;
    await api("/api/events", {
      schemaVersion: 1,
      kind: "raw",
      raw: line,
      parserError: error.message,
    });
  }
}

$("connect").onclick = async () => {
  $("connect").disabled = true;
  let selected;
  try {
    const baud = Number($("baud").value);
    if (!Number.isInteger(baud) || baud <= 0) throw new Error("Gültige Baudrate eingeben.");
    selected = await navigator.serial.requestPort();
    await selected.open({ baudRate: baud });
    port = selected;
    $("disconnect").disabled = false;
    $("connection").textContent = "USB verbunden · Empfang läuft";
    showError(null);
    reader = port.readable.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      if (buffer.length > 32768)
        throw new Error("Serielle Zeile zu lang. Ausgabeformat und Baudrate prüfen.");
      let boundary;
      while ((boundary = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, boundary).trim();
        buffer = buffer.slice(boundary + 1);
        if (line) await captureLine(line);
      }
    }
    if (buffer.trim()) await captureLine(buffer.trim());
  } catch (error) {
    showError(error);
  } finally {
    if (reader) {
      reader.releaseLock();
      reader = null;
    }
    if (port) {
      try {
        await port.close();
      } catch (error) {
        showError(error);
      }
    }
    port = null;
    $("disconnect").disabled = true;
    $("connect").disabled = !!replay || !navigator.serial;
    $("connection").textContent = "USB nicht verbunden";
    await refresh();
  }
};
$("disconnect").onclick = async () => {
  if (reader) await reader.cancel();
};
if (!navigator.serial) {
  $("connect").disabled = true;
  $("serialHelp").textContent =
    "Web Serial ist hier nicht verfügbar. Dashboard in Chrome oder Edge auf localhost öffnen.";
}
refresh();
setInterval(refresh, 2000);
