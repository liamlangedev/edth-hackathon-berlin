/* Browser UI of the local sensor-trial platform.
 *
 * All knowledge state comes from the server summary (one evaluation logic);
 * this file only displays it. Ages are advanced client-side for display only.
 */
(() => {
  "use strict";

  // ------------------------------------------------------------------ helpers
  const $ = (id) => document.getElementById(id);
  const escapeHTML = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const h = escapeHTML;
  const known = (v) => v !== null && v !== undefined;

  const clock = (s) => (known(s) ? new Date(s * 1000).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "medium" }) : "unbekannt");
  const clockTime = (s) => (known(s) ? new Date(s * 1000).toLocaleTimeString("de-DE") : "unbekannt");
  const num = (v, digits = 3) => (known(v) ? Number(v).toLocaleString("de-DE", { maximumFractionDigits: digits }) : "–");

  function relAge(seconds) {
    if (!known(seconds) || !Number.isFinite(seconds)) return "unbekannt";
    const s = Math.max(0, Math.round(seconds));
    if (s < 120) return `${s} s`;
    if (s < 7200) return `${Math.floor(s / 60)} min ${s % 60} s`;
    if (s < 172800) return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`;
    return `${Math.floor(s / 86400)} d ${Math.floor((s % 86400) / 3600)} h`;
  }
  const pad = (n) => String(n).padStart(2, "0");
  function toLocalInput(epoch) {
    if (!known(epoch) || !Number.isFinite(epoch)) return "";
    const d = new Date(epoch * 1000);
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  }
  const isoToLocalInput = (iso) => (iso ? toLocalInput(Date.parse(iso) / 1000) : "");
  function localInputToISO(value) {
    if (!value) return null;
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? null : d.toISOString();
  }
  const toEpoch = (v) => (typeof v === "number" ? v : v ? Date.parse(v) / 1000 : null);
  const numOrNull = (value) => (value === "" || value === null || value === undefined ? null : Number(value));

  /** Age that keeps growing between polls: <span class="age" data-t="epoch">. */
  const age = (t) => (known(t) ? `<span class="age" data-t="${h(t)}"></span>` : "unbekannt");
  const evButtons = (ids) =>
    (ids || []).map((id) => `<button type="button" class="ev" data-event="${h(id)}" title="Ereignis ${h(id)} öffnen">#${h(id)}</button>`).join(" ");
  const badge = (cls, text) => `<span class="badge ${cls}">${h(text)}</span>`;

  const OUTCOME = { met: ["ok", "erfüllt"], not_met: ["bad", "nicht erfüllt"], unknown: ["unk", "unbekannt"] };
  const outcomeBadge = (o) => (OUTCOME[o] ? badge(OUTCOME[o][0], OUTCOME[o][1]) : badge("", "nicht gezählt"));
  const FRESH = { fresh: ["ok", "aktuell"], stale: ["bad", "veraltet"], "time-unknown": ["unk", "Zeit unbekannt"], missing: ["bad", "kein Wert"] };
  const STATUS = { ok: "ok", error: "Fehler", disconnected: "nicht angeschlossen", unknown: "unbekannt" };
  const SOURCE = { manual: "manuell eingetragen", survey: "vermessen", reported: "von Station gemeldet", "external-estimate": "externe Schätzung" };
  const TIME_QUALITY = {
    reported: "von Quelle gemeldet", ahead: "geht vor (zweifelhaft)", unknown: "unbekannt", invalid: "nicht lesbar",
    "implausible-future": "unplausibel (Zukunft)", "implausible-past": "unplausibel (Vergangenheit)", stated: "angegeben", "receive-time": "Empfangszeit als Ersatz",
  };
  const RULES = {
    "expected-silent": "Erwartete Station stumm",
    "channel-stale": "Messkanal veraltet oder ohne Wert",
    "channel-status": "Station meldet Kanalstatus",
    "source-time-unknown": "Quellzeit unbekannt",
    "source-time-doubtful": "Quellzeit zweifelhaft",
    "identity-conflict": "Identitätskonflikt",
    "unexpected-source": "Unerwartete Quelle",
    "capture-gap": "Erfassungslücke",
    "position-outdated": "Position veraltet",
    "link-historical": "Verbindung nur historisch belegt",
  };
  const MODE = { live: "LIVE", test: "TEST", archive: "ARCHIV", historical: "ARCHIV" };
  const TABS = ["uebersicht", "karte", "hinweise", "protokoll", "ergebnis", "lauf", "aufgaben", "messung", "uebergabe"];
  const readOnly = (run) => !run || run.mode === "archive" || run.mode === "historical";

  function store(key, value) {
    try {
      if (value === undefined) return localStorage.getItem(key);
      localStorage.setItem(key, value);
    } catch {
      /* storage is a convenience only */
    }
    return null;
  }

  // ------------------------------------------------------------------ state
  const S = {
    runs: [], activeRunId: null, runId: null, at: null, summary: null, fetchedMs: 0, lastOkMs: 0,
    serverDown: false, serverError: "", tab: "uebersicht", selected: null, linkSel: null, clusterSel: null,
    activeCapture: null, mapInfo: null, polls: 0,
  };
  const J = { rows: [], nextBefore: null, matching: 0, baseMatching: 0, newCount: 0, filters: { q: "", station: "", kind: "" }, loaded: false, error: "" };
  const C = { runId: null, versions: [], base: null, draft: null, viewing: null, conflict: "" };
  const W = { items: [], editing: null, history: {}, loaded: false };
  const D = { runs: [], current: null, busy: false };
  const H = { markdown: "", runId: null, createdMs: 0 };
  const M = { items: [], selectedId: null, loaded: false, loading: false, error: "" };
  const cap = { state: "idle", port: null, reader: null, session: null, client: null, stats: null, aliveTimer: null, note: "", userStop: false, endReason: null, runName: "" };
  let map = null;
  let pollSeq = 0;
  let appliedSeq = 0;

  const run = () => S.runs.find((r) => r.id === S.runId) || (S.summary && S.summary.run) || null;
  const activeRun = () => S.runs.find((r) => r.id === S.activeRunId) || null;

  /** Display clock: the chosen time, or server time advanced by local elapsed time. */
  function effNow() {
    if (S.at !== null) return S.at;
    if (S.summary) return S.summary.at + (Date.now() - S.fetchedMs) / 1000;
    return Date.now() / 1000;
  }

  // ------------------------------------------------------------------ api
  async function api(path, { body, timeout = 8000, rawBody, headers } = {}) {
    const controller = new AbortController();
    const timer = timeout ? setTimeout(() => controller.abort(), timeout) : null;
    try {
      const options = { signal: controller.signal };
      if (body !== undefined || rawBody !== undefined) {
        options.method = "POST";
        options.headers = Object.assign({ "Content-Type": "application/json" }, headers || {});
        options.body = rawBody !== undefined ? rawBody : JSON.stringify(body);
      }
      let response;
      try {
        response = await fetch(path, options);
      } catch (error) {
        const failure = new Error(error.name === "AbortError" ? "Server antwortet nicht (Zeitlimit überschritten)" : "Server nicht erreichbar");
        failure.status = 0;
        throw failure;
      }
      let data = null;
      try {
        data = await response.json();
      } catch {
        data = null;
      }
      if (!response.ok) {
        const failure = new Error((data && data.error) || `HTTP ${response.status}`);
        failure.status = response.status;
        throw failure;
      }
      return data;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  function showError(error) {
    $("error").hidden = !error;
    $("errorText").textContent = error ? String(error.message || error) : "";
  }
  let noticeTimer = null;
  function showNotice(text) {
    $("notice").hidden = !text;
    $("notice").textContent = text || "";
    clearTimeout(noticeTimer);
    if (text) noticeTimer = setTimeout(() => ($("notice").hidden = true), 9000);
  }

  // ------------------------------------------------------------------ keyed DOM update
  /** Replace a region only when its HTML changed; keep open details, typed text, focus and scroll. */
  function patch(el, html, force) {
    if (el._html === html) return false;
    const active = document.activeElement;
    if (!force && active && el.contains(active) && /^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName)) return false;
    const open = [...el.querySelectorAll("details[open][data-k]")].map((d) => d.dataset.k);
    const kept = {};
    el.querySelectorAll("[data-keep]").forEach((input) => (kept[input.dataset.keep] = input.value));
    const focusKey = active && el.contains(active) ? active.dataset.fk : null;
    const scroll = el.scrollTop;
    el.innerHTML = html;
    el._html = html;
    for (const d of el.querySelectorAll("details[data-k]")) if (open.includes(d.dataset.k)) d.open = true;
    el.querySelectorAll("[data-keep]").forEach((input) => {
      if (kept[input.dataset.keep] !== undefined) input.value = kept[input.dataset.keep];
    });
    if (focusKey) {
      const target = [...el.querySelectorAll("[data-fk]")].find((n) => n.dataset.fk === focusKey);
      if (target) target.focus({ preventScroll: true });
    }
    el.scrollTop = scroll;
    tick(el);
    return true;
  }

  function tick(root) {
    const now = effNow();
    for (const node of (root || document).querySelectorAll(".age")) {
      const text = relAge(now - Number(node.dataset.t));
      if (node.textContent !== text) node.textContent = text;
    }
  }

  // ------------------------------------------------------------------ runs and polling
  async function loadRuns() {
    const data = await api("/api/runs", { timeout: 4000 });
    S.runs = data.runs;
    S.activeRunId = data.activeRunId;
    if (!S.runs.some((r) => r.id === S.runId)) {
      const preferred = S.activeRunId || (S.runs.length ? S.runs[S.runs.length - 1].id : null);
      if (preferred !== S.runId) selectRun(preferred, true);
    }
    renderRunSelect();
  }

  function selectRun(id, quiet) {
    S.runId = id;
    S.summary = null;
    S.selected = null;
    S.linkSel = null;
    S.clusterSel = null;
    const target = S.runs.find((r) => r.id === id);
    S.at = target && readOnly(target) && known(target.endedAt) ? target.endedAt : null;
    Object.assign(J, { rows: [], nextBefore: null, matching: 0, baseMatching: 0, newCount: 0, loaded: false, error: "" });
    Object.assign(C, { runId: null, versions: [], base: null, draft: null, viewing: null, conflict: "" });
    Object.assign(H, { markdown: "", runId: null });
    W.loaded = false;
    if (map) {
      map.fitted = false;
      map.signature = "";
    }
    if (!quiet) {
      renderRunSelect();
      render();
      pollSummary();
      onTabShown();
    }
  }

  async function pollSummary() {
    if (!S.runId) return render();
    const seq = ++pollSeq;
    const runId = S.runId;
    const at = S.at;
    try {
      const data = await api(`/api/runs/${runId}/summary${at !== null ? `?at=${encodeURIComponent(at)}` : ""}`, { timeout: 4000 });
      // an older or superseded answer must never replace a newer view
      if (seq < appliedSeq || runId !== S.runId || at !== S.at) return;
      appliedSeq = seq;
      S.summary = data;
      S.summaryViewAt = at;
      S.fetchedMs = S.lastOkMs = Date.now();
      S.serverDown = false;
    } catch (error) {
      if (seq < appliedSeq || runId !== S.runId || at !== S.at) return;
      S.serverDown = true;
      S.serverError = error.message;
    }
    render();
  }

  async function pollLoop() {
    S.polls += 1;
    try {
      if (S.polls % 5 === 1) await loadRuns().catch(() => {});
      await pollSummary();
      if (S.activeRunId && S.activeRunId !== S.runId && S.polls % 3 === 0) {
        api(`/api/runs/${S.activeRunId}/summary`, { timeout: 4000 })
          .then((data) => {
            S.activeCapture = { runId: data.run.id, name: data.run.name, sessions: data.capture.activeSessions, lastStoredAt: data.capture.lastStoredAt };
            renderHeader();
          })
          .catch(() => {});
      }
      if (S.tab === "protokoll") checkJournal();
      if (S.tab === "aufgaben" && S.polls % 5 === 0) loadWork();
      if (S.tab === "messung" && S.polls % 5 === 0) loadMeasurements();
    } finally {
      setTimeout(pollLoop, 2000);
    }
  }

  function render() {
    renderHeader();
    renderTimeBar();
    const s = S.summary;
    const open = s ? s.hints.length : 0;
    $("hintCount").textContent = s ? String(open) : "";
    $("hintCount").title = s ? `${open} offene Hinweise` : "";
    patch($("stationIds"), s ? s.stations.map((st) => `<option value="${h(st.id)}"></option>`).join("") : "");
    if (S.tab === "uebersicht") renderOverview();
    if (S.tab === "karte") renderMapTab();
    if (S.tab === "hinweise") renderHints();
    if (S.tab === "ergebnis") renderResult();
    if (S.tab === "messung") renderMeasurement();
    if (S.tab === "lauf") renderRunTab();
    tick();
  }

  // ------------------------------------------------------------------ header
  function renderRunSelect() {
    const html = S.runs.length
      ? S.runs
          .slice()
          .reverse()
          .map((r) => {
            const marks = [MODE[r.mode] || r.mode];
            if (readOnly(r)) marks.push("schreibgeschützt");
            else if (known(r.endedAt)) marks.push("beendet");
            if (r.active) marks.push("aktiv");
            return `<option value="${r.id}">#${r.id} ${h(r.name)} (${h(marks.join(", "))})</option>`;
          })
          .join("")
      : '<option value="">Noch kein Lauf vorhanden</option>';
    const select = $("runSelect");
    if (select._html !== html && document.activeElement !== select) {
      select.innerHTML = html;
      select._html = html;
    }
    if (S.runId) select.value = String(S.runId);
  }

  function renderHeader() {
    const r = run();
    const pill = $("mode");
    let text = "Kein Lauf";
    let cls = "none";
    if (r) {
      if (readOnly(r)) {
        text = `ARCHIV · ${r.name}`;
        cls = "archive";
      } else if (S.at !== null) {
        text = `RÜCKBLICK · ${clock(S.at)}`;
        cls = "past";
      } else {
        text = (MODE[r.mode] || r.mode) + (known(r.endedAt) ? " · beendet" : "");
        cls = r.mode;
      }
    }
    pill.textContent = text;
    pill.className = `pill mode-${cls}`;

    const notes = [];
    if (r && readOnly(r)) notes.push("Nur lesen. Hinweise werden berechnet, aber nicht gespeichert.");
    if (r && !readOnly(r) && S.at !== null) notes.push("Vergangener Zeitpunkt. Hinweise werden berechnet, aber nicht gespeichert.");
    // an open session without a recent sign of life is not presented as running
    const wall = Date.now() / 1000;
    const liveElsewhere =
      S.activeCapture && S.activeCapture.runId !== S.runId &&
      S.activeCapture.sessions.some((x) => wall - Math.max(x.lastAliveAt || 0, x.lastStoredAt || 0, x.startedAt) <= 30);
    if (liveElsewhere) notes.push(`Live-Aufnahme läuft weiter in ${S.activeCapture.name}`);
    else if (cap.state === "connected" && cap.session && cap.session.runId !== S.runId) notes.push(`Live-Aufnahme läuft weiter in ${cap.runName}`);
    else if (cap.state === "connected" && S.at !== null) notes.push("Live-Aufnahme läuft weiter.");
    $("modeNote").hidden = !notes.length;
    $("modeNote").textContent = notes.join(" ");

    const link = $("exportLink");
    if (r) {
      link.href = `/api/runs/${r.id}/export${$("exportWork").checked ? "?work=1" : ""}`;
      link.textContent = `Export: ${r.name}`;
      link.classList.remove("disabled");
    } else {
      link.removeAttribute("href");
      link.textContent = "Export";
      link.classList.add("disabled");
    }

    // stale banner: last confirmed state stays visible, ages keep growing
    const banner = $("staleBanner");
    banner.hidden = !S.serverDown;
    if (S.serverDown)
      banner.textContent = S.lastOkMs
        ? `Stand von ${new Date(S.lastOkMs).toLocaleTimeString("de-DE")} – Server antwortet nicht. Die Anzeige zeigt den letzten bestätigten Stand; Altersangaben laufen weiter. (${S.serverError})`
        : `Server antwortet nicht – noch kein bestätigter Stand. (${S.serverError})`;
    renderCapture();
  }

  function renderCapture() {
    const s = S.summary;
    const stats = cap.stats;
    const facts = [];
    const usb = usbState();
    facts.push(["USB an diesem Fenster", `<span class="state state-${usb.cls}">${h(usb.text)}</span>${usb.detail ? `<small>${h(usb.detail)}</small>` : ""}`]);

    const sessions = S.activeCapture && S.activeCapture.runId !== S.runId ? S.activeCapture.sessions : s ? s.capture.activeSessions : [];
    const sessionRun = S.activeCapture && S.activeCapture.runId !== S.runId ? ` (Lauf ${S.activeCapture.name})` : "";
    facts.push([
      "Aktive Sitzungen",
      sessions.length
        ? sessions.map((x) => `#${h(x.id)} ${h(x.adapter)}, ${h(x.lines)} Zeilen<small>Lebenszeichen vor ${age(Math.max(x.lastAliveAt || 0, x.lastStoredAt || 0, x.startedAt))}</small>`).join("") + h(sessionRun)
        : "keine",
    ]);
    const lastStored = s ? s.capture.lastStoredAt : null;
    facts.push(["Letzter gespeicherter Eingang", known(lastStored) ? `${h(clock(lastStored))}<small>vor ${age(lastStored)}</small>` : "noch keiner in diesem Lauf"]);
    if (stats) {
      const unsaved = stats.failed.length;
      facts.push([
        "Zustellung dieses Fensters",
        `gespeichert ${h(stats.stored)}, ausstehend ${h(stats.pending)}<small>Schreibfehler ${h(stats.writeFailures)}, Formatprobleme ${h(stats.formatIssues)}, abgelehnt ${h(stats.rejected)}, Konflikte ${h(stats.conflicts)}</small>`,
      ]);
      facts.push([
        "Ungespeicherte Ereignisse",
        unsaved
          ? `<span class="state state-bad">${unsaved} nicht gespeichert</span> <button type="button" id="retryFailed">Erneut senden</button>${cap.state !== "connected" ? ' <button type="button" id="dropFailed">Verwerfen</button>' : ""}`
          : "keine",
      ]);
    } else {
      facts.push(["Zustellung dieses Fensters", "keine Aufnahme in diesem Fenster"]);
    }
    facts.push([
      "Letzte bestätigte Serverabfrage",
      S.lastOkMs ? `${h(new Date(S.lastOkMs).toLocaleTimeString("de-DE"))}${S.serverDown ? '<small class="warnText">seitdem keine Antwort</small>' : ""}` : "noch keine",
    ]);
    patch($("captureFacts"), facts.map(([k, v]) => `<div class="fact"><span>${h(k)}</span><div>${v}</div></div>`).join(""));
    tick($("captureFacts"));

    const target = activeRun();
    const viewingReadOnly = readOnly(run());
    const help = $("serialHelp");
    let helpText = "";
    let canConnect = cap.state !== "connected" && cap.state !== "connecting";
    if (!navigator.serial) {
      helpText = "Web Serial ist in diesem Browser nicht verfügbar. Das Dashboard in Chrome oder Edge unter localhost öffnen, um per USB aufzunehmen.";
      canConnect = false;
    } else if (viewingReadOnly) {
      helpText = "Im Archiv ist keine Aufnahme möglich. Zum Aufnehmen einen Live- oder Testlauf wählen.";
      canConnect = false;
    } else if (!target) {
      helpText = "Kein aktiver Live- oder Testlauf. Unter „Lauf“ einen Lauf anlegen oder aktivieren.";
      canConnect = false;
    } else if (cap.state === "connected") {
      helpText = `Aufnahme läuft in Lauf „${cap.runName}“, Sitzung #${cap.session ? cap.session.id : "?"}.`;
    } else {
      helpText = `Aufnahme geht in den aktiven Lauf „${target.name}“ (${MODE[target.mode]}).`;
    }
    if (cap.stats && cap.stats.failed.length && cap.state !== "connected") helpText += " Die Sitzung bleibt offen, bis die ungespeicherten Ereignisse nachgesendet oder verworfen sind.";
    help.textContent = helpText;
    $("connect").disabled = !canConnect || !!(cap.stats && cap.stats.failed.length && cap.state !== "connected");
    $("disconnect").disabled = cap.state !== "connected";
    $("adapter").disabled = $("baud").disabled = cap.state === "connected" || cap.state === "connecting";
  }

  function usbState() {
    if (!navigator.serial) return { cls: "off", text: "nicht verfügbar", detail: "Web Serial fehlt in diesem Browser" };
    const stats = cap.stats;
    if (cap.state === "connecting") return { cls: "off", text: "Verbindung wird aufgebaut" };
    if (cap.state === "connected") {
      const error = stats && stats.lastError;
      if ((stats && stats.failed.length) || (error && (error.kind === "write-failed" || error.kind === "unknown-outcome")))
        return {
          cls: "bad",
          text: "Schreibfehler",
          detail: `ausstehend ${stats.pending}, ungespeichert ${stats.failed.length}${error ? `, letzter Fehler ${error.kind}: ${error.message}` : ""}`,
        };
      if (error) return { cls: "warn", text: "verbunden – Empfang läuft", detail: `letzter Fehler ${error.kind}: ${error.message}` };
      return { cls: "ok", text: "verbunden – Empfang läuft" };
    }
    if (cap.state === "interrupted") return { cls: "bad", text: "Verbindung unterbrochen", detail: cap.note };
    return { cls: "off", text: "nicht verbunden", detail: cap.note };
  }

  // ------------------------------------------------------------------ time of view
  let atTimer = null;
  function setAt(value, immediate) {
    S.at = value;
    if (S.tab === "karte") renderMapExport();
    clearTimeout(atTimer);
    renderHeader();
    renderTimeBar();
    tick();
    atTimer = setTimeout(pollSummary, immediate ? 0 : 150);
  }

  function renderTimeBar() {
    const r = run();
    const slider = $("atSlider");
    const input = $("atInput");
    const disabled = !r;
    slider.disabled = input.disabled = $("atNow").disabled = disabled;
    if (!r) return;
    const now = S.summary ? S.summary.serverTime + (Date.now() - S.fetchedMs) / 1000 : Date.now() / 1000;
    const min = Math.floor(r.startedAt);
    const max = Math.max(min + 1, Math.ceil(known(r.endedAt) ? r.endedAt : now));
    slider.min = String(min);
    slider.max = String(max);
    if (S.at === null) slider.value = String(max);
    else if (document.activeElement !== slider) slider.value = String(Math.round(S.at));
    if (document.activeElement !== input) input.value = toLocalInput(S.at === null ? now : S.at);
    $("atNow").classList.toggle("selected", S.at === null);
    $("atEnd").hidden = !known(r.endedAt);
    $("atEnd").classList.toggle("selected", known(r.endedAt) && S.at === r.endedAt);
    const acceptance = S.summary && S.summary.config.acceptanceAt;
    $("atAcceptance").hidden = !acceptance;
    if (acceptance) $("atAcceptance").classList.toggle("selected", S.at === toEpoch(acceptance));
    $("atLabel").textContent =
      S.at === null
        ? known(r.endedAt)
          ? `Jetzt. Der Lauf endete ${clock(r.endedAt)}.`
          : "Jetzt, läuft mit."
        : `${clock(S.at)}, ${relAge(S.at - r.startedAt)} nach Laufbeginn`;
  }

  // ------------------------------------------------------------------ overview
  function stationStateText(st) {
    if (st.expectation && st.expectation.notYetDue) return "noch nicht fällig";
    if (st.state === "never-heard") return "nie gehört";
    const heard = known(st.lastHeardAt) ? `zuletzt gehört vor ${age(st.lastHeardAt)}` : "noch kein eigener Empfang";
    return st.state === "unexpected" ? `unerwartet / nicht zugeordnet, ${heard}` : heard;
  }

  function filteredStations() {
    const s = S.summary;
    if (!s) return [];
    const q = $("stSearch").value.trim().toLowerCase();
    const expected = $("stExpected").value;
    const state = $("stState").value;
    const result = $("stResult").value;
    return s.stations.filter((st) => {
      if (expected === "expected" && !st.expected) return false;
      if (expected === "unexpected" && st.expected) return false;
      const notDue = !!(st.expectation && st.expectation.notYetDue);
      if (state === "not-due" && !notDue) return false;
      if (state === "heard" && !known(st.lastHeardAt)) return false;
      if (state === "never-heard" && known(st.lastHeardAt)) return false;
      if (result && (!st.result || st.result.outcome !== result)) return false;
      if (q) {
        const hay = [st.id, ...(st.rawIds || []), st.expectation && st.expectation.role, st.expectation && st.expectation.owner].join(" ").toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderOverview() {
    const s = S.summary;
    if (!s) {
      patch($("totals"), `<p class="empty">${S.runId ? "Lade Stand …" : "Noch kein Lauf. Unter „Lauf“ einen Lauf anlegen oder oben ein Log öffnen."}</p>`);
      patch($("stationList"), "");
      patch($("stationDetail"), "");
      return;
    }
    const r = s.result;
    const assumption = s.config.defaults.maxAgeIsAssumption;
    patch(
      $("totals"),
      `<div class="totalsMain"><strong>${h(r.met)} von ${h(r.denominator)}</strong> erwarteten Stationen erfüllt</div>
       <div class="totalsChips">
         <span class="chip bad"><b>${h(r.notMet)}</b> nicht erfüllt</span>
         <span class="chip unk"><b>${h(r.unknown)}</b> unbekannt</span>
         <span class="chip">Stand ${h(clock(s.at))}</span>
         <span class="chip">Kriterienfassung v${h(s.configVersion)}</span>
         <span class="chip">Regeln ${h(s.ruleVersion)}</span>
         <span class="chip">${h(s.eventCount)} Ereignisse im Lauf</span>
         ${assumption ? `<span class="chip assume">Altersgrenze ${h(num(s.config.defaults.maxAgeS))} s ist eine Arbeitsannahme</span>` : ""}
       </div>
       <div class="unexpected">${
         r.unexpected.length
           ? `<b>Unerwartete Quellen, nicht mitgezählt:</b> ${r.unexpected.map((id) => `<button type="button" class="linkish" data-station="${h(id)}">${h(id)}</button>`).join(" ")}`
           : "Keine unerwarteten Quellen beobachtet."
       }</div>`,
    );

    const list = filteredStations();
    if (!S.selected && s.stations.length) S.selected = (list[0] || s.stations[0]).id;
    patch(
      $("stationList"),
      list.length
        ? list
            .map(
              (st) => `<button type="button" class="stationRow${st.id === S.selected ? " selected" : ""}" data-station="${h(st.id)}" data-fk="st-${h(st.id)}" aria-pressed="${st.id === S.selected}">
                <span class="stId">${h(st.id)}</span>
                <span class="stBadges">${st.expected ? outcomeBadge(st.result && st.result.outcome) : badge("unexp", "unerwartet")}</span>
                <span class="stState">${stationStateText(st)}</span>
                <span class="stMeta">${h((st.expectation && [st.expectation.role, st.expectation.owner].filter(Boolean).join(", ")) || (st.expected ? "" : "nicht im Sollbestand"))}</span>
              </button>`,
            )
            .join("")
        : `<p class="empty">${s.stations.length ? "Kein Treffer für diese Filter." : "Weder erwartete noch beobachtete Stationen. Unter „Lauf“ den Sollbestand erfassen."}</p>`,
    );
    renderStationDetail();
  }

  function sampleValue(sample, channel) {
    if (sample.status !== "ok") return badge("bad", `Status: ${STATUS[sample.status] || sample.status}`);
    if (sample.valueType === "boolean") {
      const meaning = channel.descriptor && channel.descriptor.meaning;
      return `<b>${sample.value ? "ja" : "nein"}</b> <span class="muted">${h(meaning || "Bedeutung nicht beschrieben")}</span>`;
    }
    if (sample.valueType === "raw") return `<b>Rohwert ${h(num(sample.value, 6))}</b>`;
    return `<b>${h(num(sample.value, 6))}</b> ${sample.unit ? h(sample.unit) : '<span class="warnText">Einheit unbelegt</span>'}`;
  }

  function channelHTML(ch) {
    const fresh = FRESH[ch.freshness] || ["", ch.freshness];
    const dated = ch.lastDated;
    const last = ch.lastReceived;
    const lines = [];
    if (dated && last && dated.eventId !== last.eventId) {
      lines.push(`<div class="sample"><span class="sampleLabel">letzter datierter Wert</span>${sampleValue(dated, ch)} <span class="muted">Quellzeit ${h(clock(dated.sourceTime))}, vor ${age(dated.sourceTime)}</span> ${evButtons([dated.eventId])}</div>`);
      lines.push(`<div class="sample"><span class="sampleLabel">zuletzt empfangen (${known(last.sourceTime) ? "ältere Quellzeit" : "Zeit unbekannt"})</span>${sampleValue(last, ch)} <span class="muted">empfangen ${h(clock(last.receivedAt))}, ${known(last.sourceTime) ? `Quellzeit ${h(clock(last.sourceTime))}` : "Datenalter unbekannt"}</span> ${evButtons([last.eventId])}</div>`);
    } else if (dated) {
      lines.push(`<div class="sample"><span class="sampleLabel">letzter datierter Wert</span>${sampleValue(dated, ch)} <span class="muted">Quellzeit ${h(clock(dated.sourceTime))}, vor ${age(dated.sourceTime)}</span> ${evButtons([dated.eventId])}</div>`);
    } else if (last) {
      lines.push(`<div class="sample"><span class="sampleLabel">zuletzt empfangen (Zeit unbekannt)</span>${sampleValue(last, ch)} <span class="muted">empfangen ${h(clock(last.receivedAt))}, Datenalter unbekannt</span> ${evButtons([last.eventId])}</div>`);
    } else {
      lines.push('<div class="sample muted">Noch kein Wert empfangen.</div>');
    }
    const d = ch.descriptor;
    const meta = [
      ch.expected ? "gefordert" : "zusätzlich beobachtet",
      `Altersgrenze ${num(ch.maxAgeS)} s${ch.maxAgeIsAssumption ? " (Arbeitsannahme)" : ""}`,
    ];
    if (ch.expectedUnit) meta.push(`erwartete Einheit ${ch.expectedUnit}`);
    if (ch.units && ch.units.length > 1) meta.push(`mehrere Einheiten gesehen: ${ch.units.map((u) => u ?? "ohne").join(", ")}`);
    return `<div class="channel">
      <div class="channelHead"><span class="channelKey">${h(ch.key)}</span>${badge(fresh[0], fresh[1])}</div>
      ${lines.join("")}
      <div class="channelMeta">${h(meta.join(" · "))}</div>
      <div class="channelMeta">${
        d
          ? `Beschreibung: ${h(d.meaning || "ohne Text")} · Typ ${h(d.valueType || "numeric")}${d.unit ? `, Einheit ${h(d.unit)}` : ""} · Modul ${h(d.moduleType)} · Profil ${h(d.profileVersion)}`
          : '<span class="warnText">Beschreibung fehlt</span>'
      }</div>
    </div>`;
  }

  function positionHTML(st) {
    const p = st.position;
    if (!p) return '<p class="muted">Keine Position bekannt. Die Station steht in der Liste „Stationen ohne Position“.</p>';
    const where = known(p.lat) ? `${num(p.lat, 6)}, ${num(p.lon, 6)}` : `Gebiet: ${p.area}`;
    return `<p><b>${h(where)}</b> ${badge(p.knowledge === "current" ? "ok" : "bad", p.knowledge === "current" ? "Kenntnis aktuell" : "Kenntnis veraltet")}</p>
      <p class="muted">Herkunft: ${h(SOURCE[p.source] || p.source)} · Genauigkeit: ${known(p.accuracyM) ? `±${h(num(p.accuracyM))} m` : "unbekannt"} · beobachtet ${h(clock(p.observedAt))} (vor ${age(p.observedAt)}, Zeitangabe: ${h(TIME_QUALITY[p.observedAtQuality] || p.observedAtQuality || "unbekannt")})${p.note ? ` · ${h(p.note)}` : ""} ${p.eventId ? evButtons([p.eventId]) : ""}</p>
      <p class="muted">${h(st.positionHistoryCount)} Positionsbeobachtung(en) bis zu diesem Zeitpunkt.</p>`;
  }

  function hintsOf(id) {
    return (S.summary ? S.summary.hints : []).filter((x) => x.subject === id || x.subject.startsWith(`${id}:`));
  }

  function renderStationDetail() {
    const s = S.summary;
    const st = s && s.stations.find((x) => x.id === S.selected);
    if (!st) return patch($("stationDetail"), '<p class="empty">Links eine Station wählen.</p>');
    const e = st.expectation;
    const caps = st.capabilities;
    const hints = hintsOf(st.id);
    const html = `
      <div class="panelHead">
        <h2>${h(st.id)}</h2>
        <div>${st.expected ? outcomeBadge(st.result && st.result.outcome) : badge("unexp", "unerwartet / nicht zugeordnet")}</div>
      </div>
      <p class="stateLine">${stationStateText(st)}</p>
      <div class="controls">
        <button type="button" data-journal-station="${h(st.id)}">Im Protokoll zeigen</button>
        ${st.position && known(st.position.lat) ? '<button type="button" data-goto="karte">Auf Karte zeigen</button>' : `<button type="button" data-pos-station="${h(st.id)}">Position eintragen</button>`}
      </div>
      <h3>Erwartung</h3>
      ${
        e
          ? `<dl class="kv"><dt>Rolle</dt><dd>${h(e.role || "nicht angegeben")}</dd><dt>Zuständig</dt><dd>${h(e.owner || "offen")}</dd>
             ${e.expectedFrom ? `<dt>Erwartet ab</dt><dd>${h(clock(Date.parse(e.expectedFrom) / 1000))}${e.notYetDue ? " (noch nicht fällig)" : ""}</dd>` : ""}
             ${e.expectedUntil ? `<dt>Erwartet bis</dt><dd>${h(clock(Date.parse(e.expectedUntil) / 1000))}</dd>` : ""}
             ${e.notes ? `<dt>Notiz</dt><dd>${h(e.notes)}</dd>` : ""}</dl>`
          : '<p class="muted">Nicht im Sollbestand. Diese Quelle zählt nicht für das Ergebnis.</p>'
      }
      ${st.rawIds && st.rawIds.length > 1 ? `<p class="warnText">Mehrere Schreibweisen der Kennung empfangen: ${st.rawIds.map((x) => `<code>${h(JSON.stringify(x))}</code>`).join(", ")}</p>` : ""}
      <h3>Empfang</h3>
      <dl class="kv">
        <dt>Erster Empfang</dt><dd>${known(st.firstHeardAt) ? h(clock(st.firstHeardAt)) : "nie"}</dd>
        <dt>Letzter eigener Empfang</dt><dd>${known(st.lastHeardAt) ? `${h(clock(st.lastHeardAt))}, vor ${age(st.lastHeardAt)} ${evButtons([st.lastHeardEventId])}` : "nie"}</dd>
        <dt>Letzter Eingang inkl. Kopien</dt><dd>${known(st.lastReceiptAt) ? `${h(clock(st.lastReceiptAt))} <span class="muted">(eine weitergereichte Kopie verjüngt die Quelle nicht)</span>` : "keiner"}</dd>
        <dt>Letzter Heartbeat</dt><dd>${known(st.lastHeartbeatAt) ? `${h(clock(st.lastHeartbeatAt))}, vor ${age(st.lastHeartbeatAt)}` : "keiner"}</dd>
        <dt>Eingänge</dt><dd>${h(st.receiptCount)}, davon ${h(st.duplicateCount)} Duplikate</dd>
        ${st.conflictEventIds.length ? `<dt>Konflikte</dt><dd>${evButtons(st.conflictEventIds)}</dd>` : ""}
        ${st.timeUnknownEventIds.length ? `<dt>Ohne Quellzeit</dt><dd>${evButtons(st.timeUnknownEventIds)}</dd>` : ""}
      </dl>
      <h3>Messkanäle</h3>
      ${st.channels.length ? st.channels.map(channelHTML).join("") : '<p class="muted">Keine Messkanäle gefordert oder beobachtet.</p>'}
      <h3>Fähigkeiten</h3>
      ${
        caps
          ? `<dl class="kv"><dt>Profilversion</dt><dd>${h(caps.profileVersion)}</dd><dt>Firmware</dt><dd>${h(caps.firmware || "nicht angegeben")}</dd>
             <dt>Herkunft</dt><dd>${caps.origin === "device" ? "vom Gerät übertragen" : `Import (${h(caps.origin)})`} ${evButtons([caps.eventId])}</dd>
             <dt>Module</dt><dd>${caps.modules.map((m) => `${h(m.module)} (${h(m.type)}): ${m.channels.map((c) => h(c.channel)).join(", ")}`).join("<br>")}</dd></dl>`
          : '<p class="muted">Keine Fähigkeitsbeschreibung empfangen. Kanäle erscheinen ohne Beschreibung.</p>'
      }
      <h3>Kriterien</h3>
      ${st.result ? criteriaTable(st.result.criteria) : '<p class="muted">Keine Kriterien: Quelle ist nicht im Sollbestand.</p>'}
      <h3>Position</h3>
      ${positionHTML(st)}
      <h3>Hinweise zu dieser Station</h3>
      ${
        hints.length
          ? `<ul class="plain">${hints.map((x) => `<li><b>${h(RULES[x.rule] || x.rule)}</b> (${h(x.subject)}): ${h(x.trigger)} ${evButtons(x.evidence)}</li>`).join("")}</ul><button type="button" data-goto="hinweise">Alle Hinweise öffnen</button>`
          : '<p class="muted">Keine offenen Hinweise.</p>'
      }`;
    patch($("stationDetail"), html);
  }

  function criteriaTable(criteria) {
    return `<table class="criteria"><thead><tr><th class="cCrit">Kriterium</th><th class="cOut">Ergebnis</th><th>Begründung</th><th class="cEv">Beleg</th></tr></thead><tbody>${criteria
      .map((c) => `<tr><td>${h(c.criterion)}</td><td>${outcomeBadge(c.outcome)}</td><td>${h(c.reason)}</td><td>${evButtons(c.evidence) || '<span class="muted">kein Ereignis</span>'}</td></tr>`)
      .join("")}</tbody></table>`;
  }

  function selectStation(id) {
    S.selected = id;
    if (S.tab === "uebersicht") renderOverview();
    if (S.tab === "karte") renderMapTab();
    tick();
  }

  // ------------------------------------------------------------------ map tab
  function ensureMap() {
    if (map || !window.MeshMap) return;
    map = window.MeshMap.create($("map"), {
      onStation: (id) => {
        S.clusterSel = null;
        selectStation(id);
      },
      onLink: (from, to) => {
        S.linkSel = JSON.stringify([from, to]);
        S.clusterSel = null;
        renderMapTab();
      },
      onCluster: (ids) => {
        S.clusterSel = ids;
        S.linkSel = null;
        renderMapTab();
      },
    });
    api("/api/map")
      .then((info) => {
        S.mapInfo = info;
        if (S.tab === "karte") renderMapTab();
      })
      .catch((error) => {
        S.mapInfo = { available: false, reason: `Kartenauskunft nicht abrufbar: ${error.message}` };
        if (S.tab === "karte") renderMapTab();
      });
    loadDrift();
  }

  function driftForMap() {
    const cur = D.current;
    if (!cur) return null;
    const points = (cur.result.track && cur.result.track.track) || [];
    const stride = Math.max(1, Math.ceil(points.length / 1500));
    const track = points.filter((_, i) => i % stride === 0 || i === points.length - 1).map((p) => [p.lat, p.lon]);
    const req = cur.request || {};
    const plan = cur.result.plan;
    return {
      label: cur.result.label,
      track,
      launch: track[0] || (known(req.launchLat) ? [req.launchLat, req.launchLon] : null),
      end: track.length ? track[track.length - 1] : null,
      target: known(req.targetLat) && known(req.targetLon) ? [req.targetLat, req.targetLon] : null,
      candidates: plan ? plan.candidates.slice(0, 5).map((c) => ({ lat: c.end_lat, lon: c.end_lon, label: `Ende bei Start Std. ${c.start_hour}` })) : [],
    };
  }

  function renderMapExport() {
    const isTest = run()?.mode === "test";
    const s = S.summary;
    const ready = isTest && s?.run?.id === S.runId && S.summaryViewAt === S.at;
    $("mapExport").hidden = !isTest;
    $("mapExportDownload").disabled = !ready;
    $("mapExportStatus").textContent = ready
      ? `Kartenstand: ${clock(s.at)}. Koordinaten vor Weitergabe prüfen.`
      : "Warte auf den gewählten Kartenstand …";
    return ready ? s : null;
  }

  async function downloadMapSnapshot() {
    const s = renderMapExport();
    if (!s) return;
    try {
      const data = await api(`/api/runs/${s.run.id}/map.geojson?at=${encodeURIComponent(s.at)}`);
      if (data?.type !== "FeatureCollection") throw new Error("Kein gültiger Kartenexport empfangen");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/geo+json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `testkarte-${s.run.id}.geojson`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      showError(`Kartenexport fehlgeschlagen: ${error.message}`);
    }
  }

  function renderMapTab() {
    ensureMap();
    renderMapExport();
    const s = S.summary;
    const stations = s ? s.stations : [];
    const info = S.mapInfo;
    patch(
      $("mapBgState"),
      !info
        ? ""
        : info.available
          ? `<p class="hintText">Kartenhintergrund: ${h(info.source)} · Lizenz: ${h(info.license)}${info.attribution ? ` · ${h(info.attribution)}` : ""}</p>`
          : `<div class="banner warn"><b>Kartenhintergrund fehlt – Koordinatengitter ohne Hintergrund.</b> ${h(info.reason)}</div>`,
    );
    const positioned = stations.filter((st) => st.position && known(st.position.lat) && known(st.position.lon));
    if (map) {
      map.setData({
        background: info,
        selected: S.selected,
        showLinks: $("layerLinks").checked,
        showDrift: $("layerDrift").checked,
        drift: driftForMap(),
        links: s ? s.links.map((l) => ({ from: l.from, to: l.to, current: l.current, evidenceCount: l.evidenceCount })) : [],
        stations: positioned.map((st) => {
          const p = st.position;
          const outcome = st.result ? st.result.outcome : "unexpected";
          const parts = [st.result ? OUTCOME[outcome][1] : "unerwartet", p.knowledge === "current" ? "Position aktuell" : `Position veraltet (${relAge(p.ageS)} alt)`];
          if (p.source === "reported") parts.push("gemeldet");
          if (p.source === "external-estimate") parts.push("Schätzung");
          if (known(p.accuracyM)) parts.push(`±${num(p.accuracyM)} m`);
          return { id: st.id, lat: p.lat, lon: p.lon, outcome, knowledge: p.knowledge, source: p.source, accuracyM: known(p.accuracyM) ? p.accuracyM : null, sub: parts.join(", ") };
        }),
      });
    }
    patch(
      $("mapLegend"),
      `<span><svg viewBox="0 0 16 16" class="lg"><circle cx="8" cy="8" r="6" class="lgMet"/></svg> erfüllt</span>
       <span><svg viewBox="0 0 16 16" class="lg"><rect x="2" y="2" width="12" height="12" class="lgNot"/></svg> nicht erfüllt</span>
       <span><svg viewBox="0 0 16 16" class="lg"><rect x="3" y="3" width="10" height="10" transform="rotate(45 8 8)" class="lgUnk"/></svg> unbekannt</span>
       <span><svg viewBox="0 0 16 16" class="lg"><path d="M8 1 L15 14 L1 14 z" class="lgUnexp"/></svg> unerwartet</span>
       <span><svg viewBox="0 0 16 16" class="lg"><circle cx="8" cy="8" r="6" class="lgOld"/></svg> Position veraltet: hohl, gestrichelt</span>
       <span><svg viewBox="0 0 26 16" class="lg wide"><line x1="1" y1="8" x2="25" y2="8" class="lgLink"/></svg> Verbindung aktuell belegt</span>
       <span><svg viewBox="0 0 26 16" class="lg wide"><line x1="1" y1="8" x2="25" y2="8" class="lgLinkOld"/></svg> historisch</span>
       <span><svg viewBox="0 0 26 16" class="lg wide"><line x1="1" y1="8" x2="25" y2="8" class="lgDrift"/></svg> Driftspur (Modell, keine Messung)</span>`,
    );

    // selected station, link or cluster
    const chosen = stations.find((st) => st.id === S.selected);
    let detail = chosen
      ? `<p class="mapSelected">Ausgewählt: <b>${h(chosen.id)}</b> ${chosen.expected ? outcomeBadge(chosen.result && chosen.result.outcome) : badge("unexp", "unerwartet")} <span class="muted">${stationStateText(chosen)}</span> <button type="button" class="small" data-goto="uebersicht">Details in der Übersicht</button></p>`
      : "";
    const stationLine = detail;
    detail = "";
    if (S.clusterSel) {
      detail = `<div class="banner info">An diesem Punkt liegen mehrere Stationen: ${S.clusterSel.map((id) => `<button type="button" class="linkish" data-station="${h(id)}">${h(id)}</button>`).join(" ")} <button type="button" data-close-detail>Schließen</button></div>`;
    } else if (S.linkSel && s) {
      const [from, to] = JSON.parse(S.linkSel);
      const link = s.links.find((l) => l.from === from && l.to === to);
      if (link)
        detail = `<div class="banner info"><b>${h(link.from)} → ${h(link.to)}</b> ${badge(link.current ? "ok" : "unk", link.current ? "aktuell belegt" : "historisch")}
          gemeldet ${h(clock(link.firstSeenAt))} bis ${h(clock(link.lastSeenAt))}, Beobachter ${h(link.observer || "unbekannt")}.
          Belege${link.evidenceCount > link.eventIds.length ? ` (letzte ${link.eventIds.length} von ${link.evidenceCount})` : ` (${link.evidenceCount})`}: ${evButtons(link.eventIds)}
          <button type="button" data-close-detail>Schließen</button></div>`;
    }
    patch($("linkDetail"), stationLine + detail);

    const posIds = new Set(positioned.map((st) => st.id));
    patch(
      $("linkList"),
      s && s.links.length
        ? `<table><thead><tr><th>Verbindung</th><th>Stand</th><th>Belege</th><th>Zuletzt gemeldet</th><th>Beobachter</th><th></th></tr></thead><tbody>${s.links
            .map((l) => {
              const missing = [l.from, l.to].filter((id) => !posIds.has(id));
              return `<tr><td>${h(l.from)} → ${h(l.to)}${missing.length ? `<br><span class="muted">nicht auf der Karte: Position von ${h(missing.join(", "))} fehlt</span>` : ""}</td>
                <td>${badge(l.current ? "ok" : "unk", l.current ? "aktuell belegt" : "historisch")}</td><td>${h(l.evidenceCount)}</td>
                <td>${h(clock(l.lastSeenAt))}</td><td>${h(l.observer || "unbekannt")}</td>
                <td><button type="button" data-link="${h(JSON.stringify([l.from, l.to]))}" data-fk="ln-${h(l.from)}-${h(l.to)}">Belege zeigen</button></td></tr>`;
            })
            .join("")}</tbody></table>`
        : '<p class="muted">In den empfangenen Daten wurde noch kein Pfad gemeldet.</p>',
    );

    const without = stations.filter((st) => !posIds.has(st.id));
    patch(
      $("noPosition"),
      without.length
        ? `<ul class="plain">${without
            .map(
              (st) => `<li><button type="button" class="linkish" data-station="${h(st.id)}" data-fk="np-${h(st.id)}">${h(st.id)}</button>
                ${st.expected ? outcomeBadge(st.result && st.result.outcome) : badge("unexp", "unerwartet")}
                <span class="muted">${st.position && st.position.area ? `nur Gebiet: ${h(st.position.area)}` : "Position unbekannt"}</span>
                <button type="button" class="small" data-pos-station="${h(st.id)}">eintragen</button></li>`,
            )
            .join("")}</ul>`
        : `<p class="muted">${stations.length ? "Alle Stationen haben eine Koordinate." : "Keine Stationen im Lauf."}</p>`,
    );

    const ro = readOnly(run());
    for (const field of $("posForm").elements) field.disabled = ro;
    if (ro) $("posState").textContent = "Archivierte Läufe sind schreibgeschützt.";
    else if ($("posState").textContent === "Archivierte Läufe sind schreibgeschützt.") $("posState").textContent = "";
    renderDrift();
  }

  function startPick(text, apply) {
    ensureMap();
    if (!map) return;
    $("mapPickState").hidden = false;
    $("mapPickState").innerHTML = `${h(text)} <button type="button" id="pickCancel">Abbrechen</button>`;
    $("map").scrollIntoView({ block: "center", behavior: "smooth" });
    map.pick((lat, lon) => {
      $("mapPickState").hidden = true;
      apply(Number(lat.toFixed(6)), Number(lon.toFixed(6)));
    });
  }

  // ------------------------------------------------------------------ drift (model layer)
  async function loadDrift() {
    try {
      const [profiles, runs] = await Promise.all([api("/api/profiles"), api("/api/drift-runs")]);
      const select = $("driftProfile");
      const value = select.value;
      select.innerHTML =
        '<option value="">Live-Vorhersage (Netz)</option>' +
        profiles.profiles
          .map((p) => `<option value="${h(p.name)}" data-lat="${h(p.latitude)}" data-lon="${h(p.longitude)}">Aufgezeichnet: ${h(p.name)} (${h((p.provenance && p.provenance.model) || "Modell unbekannt")}, ${h(p.hours)} h ab ${h(p.firstHour || "?")})</option>`)
          .join("");
      select.value = value;
      D.runs = runs.driftRuns;
    } catch (error) {
      $("driftState").textContent = `Profile oder frühere Modellläufe nicht abrufbar: ${error.message}`;
    }
    if (S.tab === "karte") renderDrift();
  }

  function renderDrift() {
    const cur = D.current;
    let html = '<p class="muted">Noch keine Spur gewählt. Startpunkt eintragen oder auf der Karte klicken und „Drift modellieren“ wählen.</p>';
    if (cur) {
      const r = cur.result;
      const p = r.provenance || {};
      const points = (r.track && r.track.track) || [];
      const end = points[points.length - 1];
      const plan = r.plan;
      html = `
        <div class="modelHead"><span class="modelBadge">${h(r.label || "MODELLED — NOT A MEASUREMENT")}</span> <span class="muted">Modelllauf #${h(cur.id)}${known(cur.createdAt) ? `, gerechnet ${h(clock(cur.createdAt))}` : ""}</span></div>
        ${r.fallback && r.fallback.used ? `<div class="banner warn"><b>Offline: aufgezeichnetes Profil ${h(r.fallback.profile)} verwendet</b> – ${h(r.fallback.reason)}</div>` : ""}
        ${(r.warnings || []).map((w) => `<div class="banner warn">${h(w)}</div>`).join("")}
        <dl class="kv">
          <dt>Windprofil</dt><dd>${r.profileSource === "live" ? "Live-Vorhersage aus dem Netz" : "aufgezeichnetes Profil"}${cur.request && cur.request.profile ? ` (${h(cur.request.profile)})` : ""}</dd>
          <dt>Quelle</dt><dd>${h(p.source || "unbekannt")}</dd>
          <dt>Modell</dt><dd>${h(p.model || "unbekannt")}</dd>
          <dt>Abgerufen</dt><dd>${p.retrievedAt ? `${h(clock(toEpoch(p.retrievedAt)))} <span class="muted">(${h(p.retrievedAt)})</span>` : "unbekannt"}</dd>
          ${p.note ? `<dt>Hinweis der Quelle</dt><dd>${h(p.note)}</dd>` : ""}
          <dt>Profilort</dt><dd>${r.profileLocation ? `${h(num(r.profileLocation[0], 4))}, ${h(num(r.profileLocation[1], 4))}` : "unbekannt"}</dd>
          <dt>Spur</dt><dd>${points.length ? `${h(points.length)} Punkte über ${h(relAge(end.t_s))}; modelliertes Ende ${h(num(end.lat, 5))}, ${h(num(end.lon, 5))} in ${h(num(end.height_m, 0))} m Höhe` : "keine Punkte"}</dd>
        </dl>
        ${
          plan
            ? `<h3>Mögliche Startzeiten für das Ziel</h3>
               <table><thead><tr><th>Startzeit (Profilstunde)</th><th>Modellierter Fehlabstand</th><th>Breite bei angenommenem Fehler</th></tr></thead><tbody>${plan.candidates
                 .slice()
                 .sort((a, b) => a.miss_m - b.miss_m)
                 .map((c) => `<tr><td>${h(c.start_time)} (Stunde ${h(c.start_hour)})</td><td>${h(num(c.miss_m / 1000, 1))} km</td><td>${h(num(c.miss_band_m[0] / 1000, 1))}–${h(num(c.miss_band_m[1] / 1000, 1))} km</td></tr>`)
                 .join("")}</tbody></table>
               <p class="hintText">${h(plan.assumption || "")}</p>`
            : '<p class="muted">Kein Ziel angegeben, daher keine Startzeiten.</p>'
        }`;
    }
    patch($("driftResult"), html);
    patch(
      $("driftRuns"),
      D.runs.length
        ? `<ul class="plain">${D.runs
            .map((d) => {
              const q = d.request || {};
              return `<li><button type="button" class="linkish${cur && cur.id === d.id ? " selected" : ""}" data-drift="${h(d.id)}" data-fk="dr-${h(d.id)}">#${h(d.id)} ${h(clock(d.createdAt))}</button>
                <span class="muted">${h(q.mode || "float")}, ${h(q.floatLevel || 850)} hPa, ${h(num(q.hours))} h, ${q.profile ? h(q.profile) : d.result && d.result.profileSource === "recorded" ? "aufgezeichnet (Rückfall)" : "Live-Vorhersage"}</span></li>`;
            })
            .join("")}</ul>`
        : '<p class="muted">Noch keine Modellläufe gespeichert.</p>',
    );
  }

  async function submitDrift(event) {
    event.preventDefault();
    if (D.busy) return;
    const f = event.target.elements;
    const body = {
      launchLat: Number(f.launchLat.value), launchLon: Number(f.launchLon.value),
      mode: f.mode.value, floatLevel: Number(f.floatLevel.value), hours: Number(f.hours.value),
      riseMetersPerMinute: Number(f.riseMetersPerMinute.value), startHour: Number(f.startHour.value),
      windError: Number(f.windError.value), directionErrorDeg: Number(f.directionErrorDeg.value),
      profile: f.profile.value || null, allowFallback: true,
    };
    if ((f.targetLat.value === "") !== (f.targetLon.value === "")) {
      $("driftState").textContent = "Für ein Ziel beide Koordinaten angeben oder beide leer lassen.";
      return;
    }
    if (f.targetLat.value !== "") {
      body.targetLat = Number(f.targetLat.value);
      body.targetLon = Number(f.targetLon.value);
    }
    D.busy = true;
    $("driftSubmit").disabled = true;
    $("driftState").textContent = body.profile ? "Rechne …" : "Rufe Live-Vorhersage ab und rechne …";
    try {
      const result = await api("/api/drift-runs", { body, timeout: 60000 });
      D.current = { id: result.id, createdAt: Date.now() / 1000, request: body, result };
      $("driftState").textContent = "Modelllauf gespeichert. Die Spur ist eine Modellausgabe, keine Messung.";
      $("layerDrift").checked = true;
      await loadDrift();
      renderMapTab();
      if (map) map.fit();
    } catch (error) {
      $("driftState").textContent = `Modelllauf fehlgeschlagen: ${error.message}`;
    } finally {
      D.busy = false;
      $("driftSubmit").disabled = false;
    }
  }

  // ------------------------------------------------------------------ hints
  function subjectLabel(x) {
    const gap = /^gap@(\d+)$/.exec(x.subject);
    if (gap) return `Aufnahme ab ${clock(Number(gap[1]))}`;
    return x.subject.replace("->", " → ");
  }

  function hintHTML(x) {
    const life = x.lifecycle;
    const key = `${x.rule}|${x.subject}`;
    const acks = (life && life.acks) || [];
    const history = (life && life.history) || [];
    return `<article class="hint">
      <div class="hintHead"><strong>${h(subjectLabel(x))}</strong> ${badge("bad", "offen")} ${acks.length ? badge("seen", `gesehen von ${acks[acks.length - 1].by}, weiter offen`) : ""}</div>
      <p class="trigger">${h(x.trigger)}</p>
      <dl class="kv">
        <dt>Grenzwert</dt><dd>${x.threshold ? h(x.threshold) : "keiner"}</dd>
        <dt>Seit</dt><dd>${known(x.since) ? `${h(clock(x.since))}, vor ${age(x.since)}` : "unbekannt"}</dd>
        <dt>Offene Information</dt><dd>${h(x.openInfo)}</dd>
        <dt>Prüfschritt</dt><dd><b>${h(x.step)}</b></dd>
        <dt>Belege</dt><dd>${evButtons(x.evidence) || "keine Ereignisbelege"}</dd>
        <dt>Regel</dt><dd>${h(x.rule)}, ${h(x.ruleVersion)}</dd>
      </dl>
      ${
        life
          ? `<details data-k="hl-${h(key)}"><summary>Verlauf (${history.length}) und Bestätigungen (${acks.length})</summary>
              <ul class="plain">${history.map((e) => `<li>${h(clock(e.at))}: ${h(e.change)}${e.trigger ? ` – ${h(e.trigger)}` : ""}${e.note ? ` – „${h(e.note)}“` : ""}</li>`).join("")}</ul>
              <p class="muted">Erstmals gesehen ${h(clock(life.firstSeenAt))}, zuletzt bestätigt durch Auswertung ${h(clock(life.lastSeenAt))}.</p>
            </details>
            <form class="ackForm" data-ack="${h(life.id)}">
              <label>Gesehen von<input name="by" required maxlength="200" data-keep="ackby-${h(key)}" value="${h(store("meshAuthor") || "")}" /></label>
              <label>Notiz<input name="note" maxlength="2000" data-keep="acknote-${h(key)}" /></label>
              <button type="submit" data-fk="ack-${h(key)}">Als gesehen bestätigen</button>
              <span class="muted">Der Hinweis bleibt offen, bis neue Daten ihn beheben.</span>
            </form>`
          : '<p class="muted">Rückblick oder Archiv: Der Hinweis ist berechnet, aber nicht gespeichert. Bestätigen ist hier nicht möglich.</p>'
      }
    </article>`;
  }

  function renderHints(force) {
    const s = S.summary;
    if (!s) return patch($("hints"), '<p class="empty">Lade Stand …</p>');
    const groups = new Map();
    for (const x of s.hints) {
      if (!groups.has(x.rule)) groups.set(x.rule, []);
      groups.get(x.rule).push(x);
    }
    patch(
      $("hints"),
      s.hints.length
        ? [...groups.entries()]
            .map(([rule, list]) => `<section class="hintGroup"><h3>${h(RULES[rule] || rule)} <span class="count">${list.length}</span></h3>${list.map(hintHTML).join("")}</section>`)
            .join("")
        : '<p class="empty">Keine offenen Hinweise zu diesem Zeitpunkt.</p>',
      force,
    );
    patch(
      $("resolvedHints"),
      s.resolvedHints.length
        ? s.resolvedHints
            .map((x) => {
              const data = x.data || {};
              return `<article class="hint resolved">
                <div class="hintHead"><strong>${h(subjectLabel(x))}</strong> ${badge("ok", "durch neue Daten behoben")} <span class="muted">${h(RULES[x.rule] || x.rule)}</span></div>
                <p class="trigger">Letzter Auslöser: ${h(data.trigger || "nicht gespeichert")}</p>
                <p class="muted">Offen von ${h(clock(x.firstSeenAt))} bis ${h(clock(x.resolvedAt))}. ${x.acks.length ? `Gesehen von ${h(x.acks.map((a) => a.by).join(", "))}.` : "Nie von einer Person bestätigt."} ${evButtons(data.evidence)}</p>
                <details data-k="hr-${h(x.id)}"><summary>Verlauf (${x.history.length})</summary><ul class="plain">${x.history.map((e) => `<li>${h(clock(e.at))}: ${h(e.change)}${e.note ? ` – „${h(e.note)}“` : ""}</li>`).join("")}</ul></details>
              </article>`;
            })
            .join("")
        : '<p class="muted">Noch kein Hinweis wurde durch neue Daten behoben.</p>',
    );
  }

  // ------------------------------------------------------------------ journal
  function journalQuery(extra) {
    const params = new URLSearchParams(extra);
    for (const key of ["q", "station", "kind"]) if (J.filters[key]) params.set(key, J.filters[key]);
    return `/api/runs/${S.runId}/journal?${params}`;
  }

  function eventSummary(row) {
    const e = row.event;
    if (e.parserError) return `Parserhinweis: ${e.parserError}`;
    if (e.kind === "raw") return (e.note ? `${e.note}: ` : "") + (e.raw || "").slice(0, 120);
    if (e.kind === "capabilities") return `Fähigkeiten, Profil ${e.profileVersion}`;
    const readings = (e.readings || []).map((r) => {
      const name = r.channel || r.name;
      if (r.status && r.status !== "ok") return `${name}: ${STATUS[r.status] || r.status}`;
      return `${name}=${r.value}${r.unit ? ` ${r.unit}` : ""}`;
    });
    const path = e.reportedPath && e.reportedPath.length ? ` · Pfad ${e.reportedPath.join(" → ")}` : "";
    return (readings.join(", ") || (e.kind === "heartbeat" ? "Heartbeat ohne Messwert" : "ohne Messwert")) + path;
  }

  function journalRow(row) {
    const e = row.event;
    const marks = [];
    if (row.duplicate) marks.push(badge("unk", "Duplikat"));
    if (row.conflict) marks.push(badge("bad", "Konflikt"));
    if (e.kind === "telemetry" && !known(row.sourceTime)) marks.push(badge("unk", "Quellzeit unbekannt"));
    if (row.timeQuality === "ahead") marks.push(badge("unk", "Quellzeit geht vor"));
    return `<tr><td class="mono">#${h(row.id)}</td><td>${h(clock(row.receivedAt))}</td><td>${e.nodeId ? h(e.nodeId) : '<span class="muted">keine</span>'}</td>
      <td>${h(e.kind)} ${marks.join(" ")}</td>
      <td><details data-k="ev-${h(row.id)}"><summary>${h(eventSummary(row))}</summary><pre>${h(JSON.stringify(row, null, 2))}</pre></details></td></tr>`;
  }

  function renderJournal() {
    patch(
      $("journal"),
      J.rows.length
        ? J.rows.map(journalRow).join("")
        : `<tr><td colspan="5" class="empty">${J.error ? h(J.error) : J.loaded ? "Keine Ereignisse für diese Auswahl." : "Lade …"}</td></tr>`,
    );
    const filtered = J.filters.q || J.filters.station || J.filters.kind;
    $("journalInfo").textContent = J.loaded
      ? `${J.rows.length} von ${J.matching} ${filtered ? "passenden " : ""}Ereignissen geladen, neueste zuerst. Das Protokoll zeigt immer den ganzen Lauf, unabhängig vom Betrachtungszeitpunkt.`
      : "";
    $("journalOlder").hidden = !J.nextBefore;
    $("journalNew").hidden = !J.newCount;
    $("journalNew").textContent = `${J.newCount} neue${J.newCount === 1 ? "s Ereignis" : " Ereignisse"} – anzeigen`;
  }

  async function loadJournal(older) {
    if (!S.runId) return;
    const runId = S.runId;
    try {
      const data = await api(journalQuery(older && J.nextBefore ? { limit: 100, before: J.nextBefore } : { limit: 100 }));
      if (runId !== S.runId) return;
      if (older) J.rows = J.rows.concat(data.events);
      else {
        J.rows = data.events;
        J.baseMatching = data.matching;
        J.newCount = 0;
      }
      J.matching = data.matching;
      J.nextBefore = data.nextBefore;
      J.loaded = true;
      J.error = "";
    } catch (error) {
      J.error = `Protokoll nicht abrufbar: ${error.message}`;
      J.loaded = true;
    }
    renderJournal();
  }

  /** New receipts are announced, not inserted, so the examined rows do not move. */
  async function checkJournal() {
    if (!S.runId || !J.loaded) return;
    const runId = S.runId;
    try {
      const data = await api(journalQuery({ limit: 1 }), { timeout: 4000 });
      if (runId !== S.runId) return;
      const fresh = Math.max(0, data.matching - J.baseMatching);
      if (fresh && !J.rows.length) return loadJournal();
      if (fresh !== J.newCount) {
        J.newCount = fresh;
        renderJournal();
      }
    } catch {
      /* the stale banner already reports an unreachable server */
    }
  }

  async function openEvent(id) {
    const dialog = $("eventDialog");
    $("eventDialogTitle").textContent = `Ereignis #${id}`;
    $("eventDialogBody").innerHTML = '<p class="muted">Lade …</p>';
    if (!dialog.open) dialog.showModal();
    try {
      const row = await api(`/api/events/${encodeURIComponent(id)}`);
      const e = row.event;
      $("eventDialogBody").innerHTML = `
        ${row.runId !== S.runId ? `<div class="banner warn">Dieses Ereignis gehört zu Lauf #${h(row.runId)}, nicht zum geöffneten Lauf.</div>` : ""}
        <dl class="kv">
          <dt>Quelle</dt><dd>${e.nodeId ? h(e.nodeId) : "keine Kennung (Rohzeile)"}</dd>
          <dt>Typ</dt><dd>${h(e.kind)}${row.duplicate ? ` ${badge("unk", "Duplikat")}` : ""}${row.conflict ? ` ${badge("bad", "Konflikt")}` : ""}</dd>
          <dt>Empfangen</dt><dd>${h(clock(row.receivedAt))}</dd>
          <dt>Gespeichert</dt><dd>${h(clock(row.storedAt))}</dd>
          <dt>Quellzeit</dt><dd>${known(row.sourceTime) ? h(clock(row.sourceTime)) : "unbekannt"} (${h(TIME_QUALITY[row.timeQuality] || row.timeQuality || "unbekannt")})</dd>
          <dt>Erfassung</dt><dd>Sitzung ${known(row.sessionId) ? `#${h(row.sessionId)}` : "unbekannt"}, Erfassungs-ID ${h(row.captureId || "keine")}, Weg ${h(row.origin || "unbekannt")}</dd>
          <dt>Duplikaterkennung</dt><dd>${row.dedupeAvailable ? "möglich (Kennung vollständig)" : "nicht möglich (bootId oder messageId fehlt)"}</dd>
          ${e.parserError ? `<dt>Parserhinweis</dt><dd class="warnText">${h(e.parserError)}</dd>` : ""}
        </dl>
        ${e.raw ? `<h3>Rohzeile</h3><pre>${h(e.raw)}</pre>` : ""}
        <h3>Gespeicherter Datensatz</h3><pre>${h(JSON.stringify(row, null, 2))}</pre>`;
    } catch (error) {
      $("eventDialogBody").innerHTML = `<div class="banner error">Ereignis #${h(id)} nicht abrufbar: ${h(error.message)}</div>`;
    }
  }

  // ------------------------------------------------------------------ result
  function renderResult() {
    const s = S.summary;
    if (!s) return patch($("result"), '<p class="empty">Lade Stand …</p>');
    const r = s.result;
    const start = s.run.startedAt;
    const since = (t) => (known(t) ? `${relAge(t - start)} nach Laufbeginn (${clock(t)})` : "nicht belegt");
    const effort = r.effort || {};
    const expected = s.stations.filter((st) => st.result);
    const html = `
      <section class="panel">
        <div class="panelHead"><h2>Ergebnis gegen den Sollbestand</h2>${badge(r.complete ? "ok" : "unk", r.complete ? "Abnahme vollständig" : "Abnahme nicht vollständig")}</div>
        <div class="resultGrid">
          <div class="figure"><strong>${h(r.met)} / ${h(r.denominator)}</strong><span>erfüllt (Zähler / Nenner)</span></div>
          <div class="figure"><strong>${h(r.notMet)}</strong><span>nicht erfüllt</span></div>
          <div class="figure"><strong>${h(r.unknown)}</strong><span>unbekannt</span></div>
          <div class="figure"><strong>${h(r.unexpected.length)}</strong><span>unerwartete Quellen, nicht gezählt</span></div>
        </div>
        ${r.denominator === 0 ? '<p class="warnText">Kein Sollbestand erfasst. Ohne erwartete Stationen gibt es kein Ergebnis gegen einen Nenner.</p>' : ""}
        ${r.denominator > 0 && r.met === 0 ? '<p class="warnText">Keine Station erfüllt derzeit die Kriterien. Das ist ein gültiges Ergebnis, kein Anzeigefehler.</p>' : ""}
        <dl class="kv">
          <dt>Bewertet zum Zeitpunkt</dt><dd>${h(clock(r.at))}</dd>
          <dt>Kriterienfassung</dt><dd>v${h(r.criteriaVersion)}, Regeln ${h(s.ruleVersion)}</dd>
          <dt>Abnahmezeitpunkt</dt><dd>${known(r.acceptanceAt) ? h(clock(toEpoch(r.acceptanceAt))) : "nicht festgelegt"}</dd>
          <dt>Erste nutzbare Station</dt><dd>${h(since(r.firstUsableAt))}</dd>
          <dt>Alle Stationen nutzbar</dt><dd>${h(since(r.allUsableAt))}</dd>
          <dt>Unerwartete Quellen</dt><dd>${r.unexpected.length ? h(r.unexpected.join(", ")) : "keine"}</dd>
          ${s.config.defaults.maxAgeIsAssumption ? `<dt>Altersgrenze</dt><dd>${h(num(s.config.defaults.maxAgeS))} s als Arbeitsannahme, noch nicht mit dem Nutzer vereinbart</dd>` : ""}
        </dl>
      </section>
      <section class="panel">
        <h2>Aufwand</h2>
        <dl class="kv">
          <dt>Vorbereitung</dt><dd>${known(effort.prepHours) ? `${h(num(effort.prepHours))} h` : "nicht erfasst"}</dd>
          <dt>Personenstunden</dt><dd>${known(effort.personHours) ? `${h(num(effort.personHours))} h` : "nicht erfasst"}</dd>
          <dt>Ausgaben</dt><dd>${known(effort.costEUR) ? `${h(num(effort.costEUR, 2))} EUR` : "nicht erfasst"}</dd>
          <dt>Kosten je erfüllter Station</dt><dd>${known(effort.costEUR) && r.met > 0 ? `${h(num(effort.costEUR / r.met, 2))} EUR` : "nicht berechenbar"}</dd>
          <dt>Notizen</dt><dd>${h(effort.notes || "keine")}</dd>
        </dl>
      </section>
      <section class="panel">
        <h2>Kriterien je Station</h2>
        ${
          expected.length
            ? expected
                .map(
                  (st) => `<div class="resultStation">
                    <div class="hintHead"><button type="button" class="linkish" data-station="${h(st.id)}" data-goto="uebersicht" data-fk="rs-${h(st.id)}">${h(st.id)}</button> ${outcomeBadge(st.result.outcome)}
                      <span class="muted">erstmals nutzbar: ${h(since(st.result.firstUsableAt))}</span></div>
                    ${criteriaTable(st.result.criteria)}</div>`,
                )
                .join("")
            : '<p class="empty">Keine erwarteten Stationen in dieser Kriterienfassung.</p>'
        }
      </section>`;
    patch($("result"), html);
  }

  // ------------------------------------------------------------------ run tab
  function renderRunTab() {
    const s = S.summary;
    const r = run();
    if (!r) {
      patch($("runInfo"), '<p class="empty">Noch kein Lauf. Unten einen Lauf anlegen.</p>');
      patch($("sessions"), "");
      return;
    }
    const ro = readOnly(r);
    patch(
      $("runInfo"),
      `<dl class="kv">
        <dt>Name</dt><dd>#${h(r.id)} ${h(r.name)}</dd>
        <dt>Zweck</dt><dd>${h(r.purpose || "nicht angegeben")}</dd>
        <dt>Modus</dt><dd>${h(MODE[r.mode] || r.mode)}${ro ? ", schreibgeschützt" : ""}${r.active ? ", aktiver Lauf für neue Aufnahmen" : ""}</dd>
        <dt>Beginn</dt><dd>${h(clock(r.startedAt))}</dd>
        <dt>Ende</dt><dd>${known(r.endedAt) ? h(clock(r.endedAt)) : "läuft"}</dd>
        <dt>Herkunft</dt><dd>${h(r.origin || "unbekannt")}</dd>
        ${r.notes ? `<dt>Notiz</dt><dd>${h(r.notes)}</dd>` : ""}
        <dt>Ereignisse</dt><dd>${h(s ? s.eventCount : r.eventCount)}</dd>
      </dl>
      <div class="controls">
        ${!ro && !known(r.endedAt) ? '<button type="button" id="runEnd" data-fk="runEnd">Lauf beenden</button>' : ""}
        ${!ro && !known(r.endedAt) && !r.active ? '<button type="button" id="runActivate" data-fk="runActivate">Als aktiven Lauf setzen</button>' : ""}
      </div>`,
    );
    if (s) {
      const c = s.capture;
      patch(
        $("sessions"),
        `${c.coverageKnown ? "" : '<p class="warnText">Keine Sitzungsdaten: Ob in diesem Lauf lückenlos aufgenommen wurde, ist nicht belegt.</p>'}
         ${
           s.sessions.length
             ? `<div class="tableWrap"><table><thead><tr><th>Sitzung</th><th>Adapter</th><th>Beginn</th><th>Ende</th><th>Zeilen</th><th>Letzter Eingang</th></tr></thead><tbody>${s.sessions
                 .map(
                   (x) => `<tr><td>#${h(x.id)}</td><td>${h(x.adapter)}${x.baud ? `<br><span class="muted">${h(x.baud)} Baud</span>` : ""}</td><td>${h(clock(x.startedAt))}</td>
                     <td>${known(x.endedAt) ? `${h(clock(x.endedAt))}<br><span class="muted">${h(x.endReason || "")}</span>` : badge("ok", "offen")}</td><td>${h(x.lines)}</td><td>${known(x.lastStoredAt) ? h(clock(x.lastStoredAt)) : "keiner"}</td></tr>`,
                 )
                 .join("")}</tbody></table></div>`
             : '<p class="muted">Keine Erfassungssitzung in diesem Lauf.</p>'
         }
         <h3>Zeitspannen ohne belegte Erfassung</h3>
         ${
           c.gaps.length
             ? `<ul class="plain">${c.gaps.map((g) => `<li>${h(clock(g.start))} bis ${known(g.end) ? `${h(clock(g.end))} (${h(relAge(g.end - g.start))})` : "jetzt, offen"}</li>`).join("")}</ul>`
             : `<p class="muted">${c.coverageKnown ? "Keine Lücke bis zum Betrachtungszeitpunkt." : "Nicht bestimmbar."}</p>`
         }`,
      );
    }
    if (C.runId !== S.runId) loadConfig();
    else renderConfigState();
  }

  async function loadConfig() {
    const runId = S.runId;
    if (!runId) return;
    C.runId = runId;
    try {
      const data = await api(`/api/runs/${runId}`);
      if (runId !== S.runId) return;
      const latest = data.configVersions[data.configVersions.length - 1];
      C.versions = data.configVersions;
      C.base = latest.version;
      C.draft = JSON.parse(JSON.stringify(latest.config));
      C.viewing = null;
      C.conflict = "";
      renderConfigEditor();
      renderConfigState();
    } catch (error) {
      C.runId = null;
      patch($("cfgState"), `<div class="banner error">Konfiguration nicht abrufbar: ${h(error.message)}</div>`, true);
    }
  }

  function renderConfigState() {
    const s = S.summary;
    const r = run();
    const newer = s && C.base !== null && s.configVersions.length && s.configVersions[s.configVersions.length - 1].version > C.base;
    $("cfgVersion").textContent = C.base !== null ? `Bearbeitet wird Fassung v${C.base}` : "";
    const parts = [];
    if (readOnly(r)) parts.push('<div class="banner info">Dieser Lauf ist schreibgeschützt. Die Kriterien lassen sich ansehen, aber nicht ändern.</div>');
    if (newer) parts.push('<div class="banner warn">Es gibt inzwischen eine neuere Fassung. Vor dem Speichern „Gespeicherte Fassung neu laden“ wählen; eigene Eingaben gehen dabei verloren.</div>');
    if (C.conflict) parts.push(`<div class="banner error">${h(C.conflict)} „Gespeicherte Fassung neu laden“ wählen und die Änderung erneut eintragen.</div>`);
    patch($("cfgState"), parts.join(""), true);
    $("cfgSave").disabled = readOnly(r);
    patch(
      $("cfgHistory"),
      C.versions.length
        ? C.versions
            .slice()
            .reverse()
            .map(
              (v) => `<details data-k="cv-${h(v.version)}"><summary><b>v${h(v.version)}</b> ${h(clock(v.createdAt))} · ${h(v.author || "ohne Namen")} · ${h(v.reason || "ohne Grund")}</summary>
                ${configReadable(v.config)}</details>`,
            )
            .join("")
        : '<p class="muted">Noch nicht geladen.</p>',
    );
  }

  function configReadable(cfg) {
    const stations = cfg.expectedStations || [];
    return `<div class="cfgView">
      <p>${stations.length} erwartete Station(en). Standard: Altersgrenze ${h(num(cfg.defaults.maxAgeS))} s${cfg.defaults.maxAgeIsAssumption ? " (Arbeitsannahme)" : ""}, Stille ab ${h(num(cfg.defaults.silenceS))} s.
      Ortsanforderung: ${cfg.location && cfg.location.required ? `ja${known(cfg.location.maxAccuracyM) ? `, ≤ ${h(num(cfg.location.maxAccuracyM))} m` : ""}${known(cfg.location.maxAgeS) ? `, höchstens ${h(num(cfg.location.maxAgeS))} s alt` : ""}` : "nein"}.
      Abnahmezeitpunkt: ${cfg.acceptanceAt ? h(clock(Date.parse(cfg.acceptanceAt) / 1000)) : "nicht festgelegt"}.</p>
      ${
        stations.length
          ? `<table><thead><tr><th>Station</th><th>Rolle</th><th>Zuständig</th><th>Geforderte Messkanäle</th></tr></thead><tbody>${stations
              .map(
                (st) => `<tr><td>${h(st.id)}</td><td>${h(st.role)}</td><td>${h(st.owner)}</td><td>${
                  st.channels.map((c) => `${h(c.module)}/${h(c.channel)}${c.unit ? ` [${h(c.unit)}]` : ""}${known(c.maxAgeS) ? ` ≤ ${h(num(c.maxAgeS))} s` : ""}`).join("<br>") || "keine"
                }</td></tr>`,
              )
              .join("")}</tbody></table>`
          : ""
      }
      <details data-k="cvraw-${h(JSON.stringify(cfg).length)}-${h(stations.length)}"><summary>Als JSON</summary><pre>${h(JSON.stringify(cfg, null, 2))}</pre></details>
    </div>`;
  }

  function renderConfigEditor() {
    const cfg = C.draft;
    if (!cfg) return;
    const ro = readOnly(run());
    const input = (f, value, extra = "") => `<input data-f="${f}" value="${h(value ?? "")}" ${extra} />`;
    const html = `<fieldset ${ro ? "disabled" : ""}>
      <legend>Erwartete Stationen</legend>
      ${
        cfg.expectedStations.length
          ? cfg.expectedStations
              .map(
                (st, i) => `<div class="cfgStation" data-st="${i}">
                  <div class="cfgRow">
                    <label>Kennung${input("id", st.id, 'required maxlength="200"')}</label>
                    <label>Rolle${input("role", st.role, 'maxlength="200"')}</label>
                    <label>Zuständig${input("owner", st.owner, 'maxlength="200"')}</label>
                    <label>Erwartet ab${input("expectedFrom", isoToLocalInput(st.expectedFrom), 'type="datetime-local" step="1"')}</label>
                    <label>Erwartet bis${input("expectedUntil", isoToLocalInput(st.expectedUntil), 'type="datetime-local" step="1"')}</label>
                    <button type="button" data-act="rmStation" aria-label="Station ${h(st.id || i + 1)} entfernen">Station entfernen</button>
                  </div>
                  <label>Notizen${input("notes", st.notes, 'maxlength="2000"')}</label>
                  <table class="cfgChannels"><thead><tr><th>Modul</th><th>Messkanal</th><th>Einheit</th><th>Max. Alter (s)</th><th></th></tr></thead><tbody>
                    ${st.channels
                      .map(
                        (c, j) => `<tr data-ch="${j}">
                          <td>${input("module", c.module, 'aria-label="Modul" placeholder="-" maxlength="200"')}</td>
                          <td>${input("channel", c.channel, 'aria-label="Messkanal" required maxlength="200"')}</td>
                          <td>${input("unit", c.unit, 'aria-label="Einheit" placeholder="offen" maxlength="40"')}</td>
                          <td>${input("maxAgeS", c.maxAgeS, 'aria-label="Maximales Alter in Sekunden" type="number" step="any" min="0.001" placeholder="Standard"')}</td>
                          <td><button type="button" data-act="rmChannel" aria-label="Messkanal entfernen">Entfernen</button></td></tr>`,
                      )
                      .join("")}
                  </tbody></table>
                  <button type="button" data-act="addChannel">Messkanal hinzufügen</button>
                </div>`,
              )
              .join("")
          : '<p class="muted">Noch keine erwartete Station. Ohne Sollbestand gibt es kein Ergebnis gegen einen Nenner.</p>'
      }
      <button type="button" data-act="addStation">Station hinzufügen</button>
    </fieldset>
    <fieldset ${ro ? "disabled" : ""}>
      <legend>Standardgrenzen</legend>
      <div class="cfgRow">
        <label>Altersgrenze je Messkanal (s)${input("d.maxAgeS", cfg.defaults.maxAgeS, 'type="number" step="any" min="0.001" required')}</label>
        <label>Station gilt als stumm nach (s)${input("d.silenceS", cfg.defaults.silenceS, 'type="number" step="any" min="0.001" required')}</label>
      </div>
      <label class="check"><input type="checkbox" data-f="d.assume" ${cfg.defaults.maxAgeIsAssumption ? "checked" : ""} /> Arbeitsannahme: Die Altersgrenze ist noch nicht mit dem Nutzer vereinbart</label>
    </fieldset>
    <fieldset ${ro ? "disabled" : ""}>
      <legend>Ortsanforderung</legend>
      <label class="check"><input type="checkbox" data-f="l.required" ${cfg.location && cfg.location.required ? "checked" : ""} /> Jede erwartete Station braucht eine aktuelle Position</label>
      <div class="cfgRow">
        <label>Höchste zulässige Ungenauigkeit (m)${input("l.maxAccuracyM", cfg.location ? cfg.location.maxAccuracyM : "", 'type="number" step="any" min="0" placeholder="keine Vorgabe"')}</label>
        <label>Position höchstens alt (s)${input("l.maxAgeS", cfg.location ? cfg.location.maxAgeS : "", 'type="number" step="any" min="1" placeholder="3600"')}</label>
      </div>
    </fieldset>
    <fieldset ${ro ? "disabled" : ""}>
      <legend>Abnahme und Aufwand</legend>
      <div class="cfgRow">
        <label>Abnahmezeitpunkt${input("acceptanceAt", isoToLocalInput(cfg.acceptanceAt), 'type="datetime-local" step="1"')}</label>
        <label>Vorbereitung (h)${input("e.prepHours", cfg.effort.prepHours, 'type="number" step="any" min="0"')}</label>
        <label>Personenstunden${input("e.personHours", cfg.effort.personHours, 'type="number" step="any" min="0"')}</label>
        <label>Ausgaben (EUR)${input("e.costEUR", cfg.effort.costEUR, 'type="number" step="any" min="0"')}</label>
      </div>
      <label>Notizen zum Aufwand${input("e.notes", cfg.effort.notes, 'maxlength="8000"')}</label>
    </fieldset>
    <fieldset ${ro ? "disabled" : ""}>
      <legend>Rollen</legend>
      ${cfg.roles
        .map(
          (role, i) => `<div class="cfgRow" data-role="${i}">
            <label>Rolle${input("name", role.name, 'required maxlength="200"')}</label>
            <label>Person${input("person", role.person, 'maxlength="200"')}</label>
            <button type="button" data-act="rmRole">Rolle entfernen</button></div>`,
        )
        .join("")}
      <button type="button" data-act="addRole">Rolle hinzufügen</button>
    </fieldset>`;
    $("cfgEditor").innerHTML = html;
  }

  /** Read the editor back into the draft (the DOM is the source while editing). */
  function collectConfig() {
    const root = $("cfgEditor");
    if (!C.draft || !root.firstChild) return C.draft;
    const val = (scope, f) => {
      const node = scope.querySelector(`[data-f="${f}"]`);
      return node ? node.value.trim() : "";
    };
    const cfg = C.draft;
    cfg.expectedStations = [...root.querySelectorAll("[data-st]")].map((node) => ({
      id: val(node, "id"),
      role: val(node, "role"),
      owner: val(node, "owner"),
      expectedFrom: localInputToISO(val(node, "expectedFrom")),
      expectedUntil: localInputToISO(val(node, "expectedUntil")),
      notes: val(node, "notes"),
      channels: [...node.querySelectorAll("[data-ch]")].map((row) => ({
        module: val(row, "module") || "-",
        channel: val(row, "channel"),
        unit: val(row, "unit") || null,
        maxAgeS: numOrNull(val(row, "maxAgeS")),
      })),
    }));
    cfg.defaults = {
      maxAgeS: Number(val(root, "d.maxAgeS")),
      silenceS: Number(val(root, "d.silenceS")),
      maxAgeIsAssumption: root.querySelector('[data-f="d.assume"]').checked,
    };
    const accuracy = numOrNull(val(root, "l.maxAccuracyM"));
    const posAge = numOrNull(val(root, "l.maxAgeS"));
    const required = root.querySelector('[data-f="l.required"]').checked;
    cfg.location = required || accuracy !== null || posAge !== null ? { required, maxAccuracyM: accuracy, maxAgeS: posAge } : null;
    cfg.acceptanceAt = localInputToISO(val(root, "acceptanceAt"));
    cfg.effort = {
      prepHours: numOrNull(val(root, "e.prepHours")),
      personHours: numOrNull(val(root, "e.personHours")),
      costEUR: numOrNull(val(root, "e.costEUR")),
      notes: val(root, "e.notes"),
    };
    cfg.roles = [...root.querySelectorAll("[data-role]")].map((node) => ({ name: val(node, "name"), person: val(node, "person") }));
    return cfg;
  }

  function configAction(button) {
    const cfg = collectConfig();
    const stationNode = button.closest("[data-st]");
    const st = stationNode ? cfg.expectedStations[Number(stationNode.dataset.st)] : null;
    const act = button.dataset.act;
    if (act === "addStation") cfg.expectedStations.push({ id: "", role: "", owner: "", expectedFrom: null, expectedUntil: null, channels: [], notes: "" });
    if (act === "rmStation") cfg.expectedStations.splice(Number(stationNode.dataset.st), 1);
    if (act === "addChannel") st.channels.push({ module: "-", channel: "", unit: null, maxAgeS: null });
    if (act === "rmChannel") st.channels.splice(Number(button.closest("[data-ch]").dataset.ch), 1);
    if (act === "addRole") cfg.roles.push({ name: "", person: "" });
    if (act === "rmRole") cfg.roles.splice(Number(button.closest("[data-role]").dataset.role), 1);
    renderConfigEditor();
    if (act === "addStation") {
      const nodes = $("cfgEditor").querySelectorAll("[data-st]");
      nodes[nodes.length - 1].querySelector('[data-f="id"]').focus();
    }
  }

  async function saveConfig(event) {
    event.preventDefault();
    const form = event.target;
    const config = collectConfig();
    rememberAuthor(form.elements.author.value);
    $("cfgSave").disabled = true;
    try {
      const result = await api(`/api/runs/${S.runId}/config`, {
        body: { config, reason: form.elements.reason.value, author: form.elements.author.value, baseVersion: C.base },
      });
      form.elements.reason.value = "";
      showNotice(`Kriterienfassung v${result.version} gespeichert. Frühere Fassungen bleiben einsehbar.`);
      showError(null);
      await loadConfig();
      await loadRuns().catch(() => {});
      pollSummary();
    } catch (error) {
      if (error.status === 409) {
        C.conflict = error.message;
        renderConfigState();
      } else showError(`Kriterien nicht gespeichert: ${error.message}`);
    } finally {
      $("cfgSave").disabled = readOnly(run());
    }
  }

  // ------------------------------------------------------------------ work
  const WORK_STATUS = { open: "Offen", active: "In Arbeit / Prüfung", done: "Erledigt / entschieden" };

  async function loadWork() {
    try {
      const data = await api(S.runId ? `/api/work?run=${S.runId}` : "/api/work");
      W.items = data.work;
      W.loaded = true;
    } catch (error) {
      if (!W.loaded) W.items = [];
    }
    renderWork();
  }

  function renderWork() {
    const r = run();
    const select = $("workRun");
    const options = [`<option value="">Kein Laufbezug</option>`];
    if (r) options.unshift(`<option value="${r.id}">Geöffneter Lauf: #${r.id} ${h(r.name)}</option>`);
    if (W.editing && W.editing.runId && (!r || W.editing.runId !== r.id)) options.push(`<option value="${h(W.editing.runId)}">Lauf #${h(W.editing.runId)}</option>`);
    const html = options.join("");
    if (select._html !== html) {
      const value = select.value;
      select.innerHTML = html;
      select._html = html;
      if ([...select.options].some((o) => o.value === value)) select.value = value;
    }
    const field = (label, text) => (text ? `<p><span class="sampleLabel">${label}</span>${h(text)}</p>` : "");
    patch(
      $("workItems"),
      W.items.length
        ? W.items
            .map((item) => {
              const past = W.history[item.id];
              return `<article class="workItem${W.editing && W.editing.id === item.id ? " editing" : ""}">
                <div class="hintHead">${badge("", item.kind === "task" ? "Aufgabe" : "Entscheidung")} ${badge(item.status === "done" ? "ok" : item.status === "active" ? "unk" : "bad", WORK_STATUS[item.status])}
                  <span class="muted">v${h(item.version)}${item.runId ? ` · Lauf #${h(item.runId)}` : " · ohne Laufbezug"}</span></div>
                <h3>${h(item.title)}</h3>
                <p><span class="sampleLabel">Verantwortlich</span>${h(item.owner || "noch offen")}${item.station ? ` · Station <button type="button" class="linkish" data-station="${h(item.station)}" data-goto="uebersicht">${h(item.station)}</button>` : ""}</p>
                ${field("Begründung", item.notes)}${field("Beleg", item.evidence)}${field("Nächster Prüfschritt", item.nextStep)}${field("Erneut prüfen, wenn", item.recheck)}
                <div class="controls"><button type="button" data-edit="${h(item.id)}" data-fk="we-${h(item.id)}">Bearbeiten</button></div>
                <details data-k="wh-${h(item.id)}" data-history="${h(item.id)}"><summary>Frühere Fassungen${item.version > 1 ? ` (${item.version - 1})` : ""}</summary>
                  ${
                    past === undefined
                      ? '<p class="muted">Wird beim Öffnen geladen.</p>'
                      : past.length
                        ? `<ul class="plain">${past
                            .slice()
                            .reverse()
                            .map((v) => `<li><b>v${h(v.version)}</b>, ersetzt ${h(clock(v.replacedAt))}. Grund: ${h(v.reason || "nicht angegeben")}<br><span class="muted">${h(WORK_STATUS[v.status] || v.status)} · ${h(v.title)} · ${h(v.owner || "ohne Verantwortlichen")}${v.notes ? ` · ${h(v.notes)}` : ""}</span></li>`)
                            .join("")}</ul>`
                        : '<p class="muted">Keine früheren Fassungen.</p>'
                  }
                </details>
              </article>`;
            })
            .join("")
        : '<p class="empty">Noch nichts erfasst. Links die erste Aufgabe oder offene Entscheidung eintragen.</p>',
    );
  }

  function resetWorkForm() {
    W.editing = null;
    $("workForm").reset();
    $("workFormTitle").textContent = "Aufgabe oder Entscheidung erfassen";
    $("workReasonLabel").hidden = true;
    $("workState").textContent = "";
    renderWork();
    if (S.runId) $("workRun").value = String(S.runId);
  }

  function editWork(id) {
    const item = W.items.find((x) => x.id === Number(id));
    if (!item) return;
    W.editing = item;
    renderWork();
    const f = $("workForm").elements;
    for (const key of ["kind", "title", "owner", "status", "notes", "evidence", "nextStep", "recheck", "station"]) f[key].value = item[key] || "";
    f.runId.value = item.runId ? String(item.runId) : "";
    f.reason.value = "";
    $("workFormTitle").textContent = `Eintrag bearbeiten (v${item.version})`;
    $("workReasonLabel").hidden = false;
    $("workState").textContent = item.kind === "decision" ? "Bei einer Entscheidung ist der Grund der Änderung Pflicht. Die frühere Fassung bleibt erhalten." : "Die frühere Fassung bleibt erhalten.";
    f.title.focus();
  }

  async function saveWork(event) {
    event.preventDefault();
    const f = event.target.elements;
    const body = {
      kind: f.kind.value, title: f.title.value, status: f.status.value, owner: f.owner.value, notes: f.notes.value,
      evidence: f.evidence.value, nextStep: f.nextStep.value, recheck: f.recheck.value,
      runId: f.runId.value ? Number(f.runId.value) : null, station: f.station.value.trim() || null, reason: f.reason.value.trim(),
    };
    if (W.editing) {
      body.id = W.editing.id;
      body.version = W.editing.version;
      if ((W.editing.kind === "decision" || body.kind === "decision") && !body.reason) {
        $("workState").textContent = "Bitte den Grund der Änderung angeben. Ohne Grund wird eine Entscheidung nicht überschrieben.";
        f.reason.focus();
        return;
      }
    }
    try {
      const saved = await api("/api/work", { body });
      delete W.history[saved.id];
      showNotice(`Eintrag gespeichert (v${saved.version}).`);
      resetWorkForm();
      await loadWork();
    } catch (error) {
      $("workState").textContent =
        error.status === 409
          ? "Nicht gespeichert: Der Eintrag wurde in einem anderen Fenster geändert. Eingaben notieren, „Zurücksetzen“ wählen und den Eintrag erneut bearbeiten."
          : `Nicht gespeichert: ${error.message}`;
      if (error.status === 409) loadWork();
    }
  }

  // ------------------------------------------------------------------ measurement
  const MV = () => window.MeshMeasurement;

  async function loadMeasurements() {
    if (M.loading) return;
    M.loading = true;
    try {
      const data = await api("/api/measurements?limit=10", { timeout: 8000 });
      M.items = data.measurements || [];
      if (!M.items.some((item) => item.id === M.selectedId)) M.selectedId = null;
      M.error = "";
    } catch (error) {
      M.error = error.message;
    } finally {
      M.loaded = true;
      M.loading = false;
      if (S.tab === "messung") renderMeasurement();
    }
  }

  function measurementTable(payload) {
    const rows = (payload.runs || []).map((run) => {
      const c = run.capture || {};
      const s = run.store || {};
      const badgeBlock = MV().verdictBadge(run);
      return `<tr>
        <td>${h(run.profile || "?")}</td>
        <td>${h(run.repeat)}</td>
        <td>${h(run.pattern === "burst" ? "Schübe" : "gleichmäßig")}</td>
        <td>${h(c.offered)}</td>
        <td>${h(c.confirmed)}</td>
        <td>${h(s.stored)}</td>
        <td>${h(s.missingIds)}</td>
        <td>${h(MV().ms(c.deadlineMs ?? payload.parameters?.deadlineMs))}</td>
        <td>${known(c.hitRatePct) ? `${h(MV().pct(c.hitRatePct))} %` : "unbekannt"}</td>
        <td>${h(MV().ms(c.startDelayMs && c.startDelayMs.p95))}</td>
        <td>${h(MV().ms(c.ackMs && c.ackMs.p95))}</td>
        <td>${h(MV().ms(c.sojournMs && c.sojournMs.p95))}</td>
        <td>${badge(badgeBlock.cls, badgeBlock.label)}</td>
      </tr>`;
    });
    return `<div class="tableWrap"><table>
      <thead><tr><th>Profil</th><th>Wdh.</th><th>Muster</th><th>angeboten</th><th>bestätigt</th>
      <th>gespeichert</th><th>fehlend</th><th>Frist (ms)</th><th>Fristquote</th><th>Start p95 ms</th><th>ACK p95 ms</th>
      <th>Sollzeit p95 ms</th><th>Urteil</th></tr></thead>
      <tbody>${rows.join("")}</tbody></table></div>`;
  }

  function simulationBlocks(payload) {
    const sim = payload.simulation || {};
    const parts = [];
    const worker = sim.blockedWorker;
    if (worker && worker.free && worker.blocked) {
      parts.push(`<h2>Blockierter Worker (Simulation)</h2>
        <p class="muted">${h(worker.label || "Simulation")}</p>
        <div class="tableWrap"><table><thead><tr><th>Fall</th><th>ACK p95 (ms)</th>
        <th>max. Startverzug (ms)</th><th>Fristquote</th><th>verspätet</th></tr></thead><tbody>
        <tr><td>kein Block</td><td>${h(MV().ms(worker.free.ackP95Ms))}</td><td>${h(MV().ms(worker.free.maxBacklogMs))}</td>
        <td>${h(MV().pct(worker.free.hitRatePct))} %</td><td>${h(worker.free.late)}</td></tr>
        <tr><td>ein Worker blockiert</td><td>${h(MV().ms(worker.blocked.ackP95Ms))}</td><td>${h(MV().ms(worker.blocked.maxBacklogMs))}</td>
        <td>${h(MV().pct(worker.blocked.hitRatePct))} %</td><td>${h(worker.blocked.late)}</td></tr>
        </tbody></table></div>`);
    }
    const fair = sim.fairness;
    if (fair && Array.isArray(fair.rows)) {
      const rows = fair.rows.map((row) => `<tr><td>${h(row.policy)}</td><td>${h(row.quantumBytes)}</td>
        <td>${h(MV().pct(row.hitRatePct))} %</td><td>${h(MV().ms(row.queueLatencyMs && row.queueLatencyMs.p95))}</td>
        <td>${h(MV().pct(row.sources && row.sources.laut && row.sources.laut.hitRatePct))} %</td>
        <td>${h(MV().pct(row.sources && row.sources.leise && row.sources.leise.hitRatePct))} %</td>
        <td>${h(row.dropped)}</td></tr>`).join("");
      parts.push(`<h2>Faire Warteschlange (Simulation)</h2>
        <p class="muted">${h(fair.label || "Simulation")}</p>
        <div class="tableWrap"><table><thead><tr><th>Verfahren</th><th>Quantum (B)</th>
        <th>Fristquote</th><th>p95 Wartezeit (ms)</th><th>laut</th><th>leise</th><th>zusammengelegt</th>
        </tr></thead><tbody>${rows}</tbody></table></div>`);
    }
    return parts.join("");
  }

  function renderMeasurement(force = false) {
    const target = $("measurement");
    if (!target) return;
    const warning = M.error ? `<p class="warnText" role="status">Aktualisierung fehlgeschlagen: ${h(M.error)}</p>` : "";
    if (M.error && !M.items.length) return patch(target, `<section class="panel"><h2>Messung</h2>${warning}</section>`);
    if (!M.loaded) return patch(target, '<p class="empty">Lade Messungen …</p>');
    if (!M.items.length) {
      return patch(target, `<section class="panel">
        <h2>Messung</h2>
        <p class="empty">Noch kein Messergebnis hinterlegt. Der synthetische Lasttest schreibt seinen Lauf hierher:</p>
        <pre class="cmd">python3 src/loadtest.py --matrix --repeat 3 --duration 60 --workers 4 \
  --publish http://127.0.0.1:8765</pre>
        <p class="muted">Gemessen werden Startverzug, HTTP-Bestätigung und Sollzeit ab geplanter Zeit auf einer monotonen Uhr.
        Das ist Softwarelast am Laptop, kein Funk-, Sensor- oder Hardwarenachweis.</p>
      </section>`);
    }
    const item = M.items.find((candidate) => candidate.id === M.selectedId) || M.items[0];
    const payload = item.measurement || {};
    const history = M.items.length > 1 ? `<div class="measurementHistory">
      <label for="measurementSelect">Messreihe</label>
      <select id="measurementSelect" data-fk="measurement-select">
        <option value=""${M.selectedId === null ? " selected" : ""}>Neueste Messung automatisch anzeigen</option>
        ${M.items.map((entry) => {
          const count = entry.measurement.runs.length;
          return `<option value="${h(entry.id)}"${M.selectedId === entry.id ? " selected" : ""}>#${h(entry.id)} · ${h(clock(entry.createdAt))} · ${h(count)} ${count === 1 ? "Lauf" : "Läufe"}</option>`;
        }).join("")}
      </select>
    </div>` : "";
    const simulations = simulationBlocks(payload);
    const block = MV().summarize(payload);
    const device = payload.device || {};
    const parameters = payload.parameters || {};
    const withUnit = (value, unit, format = MV().ms) => known(value) ? `${format(value)} ${unit}` : "unbekannt";
    const ages = block.channels
      ? `<div class="figure"><strong>${h(withUnit(block.ageP95, "s"))}</strong><span>Höchstes Datenalter-p95 über die Läufe</span></div>`
      : "";
    const html = `
      <section class="panel">
        <div class="panelHead"><h2>Messung #${h(item.id)}</h2><span class="badge seen">SYNTHETISCH</span></div>
        ${history}
        ${warning}
        <p class="muted">${h(payload.label || item.label || "")} · ${h(MV().issuedAgo(item.createdAt, (S.summary ? S.summary.serverTime + (Date.now() - S.fetchedMs) / 1000 : Date.now() / 1000) * 1000))}
          · Commit <code>${h(payload.commit || "unbekannt")}</code></p>
        <p class="warnText">Softwarelast auf Loopback. Kein Funk, kein Sensor, keine Reichweite und keine Anzeigelatenz gemessen.</p>
        <div class="resultGrid">
          <div class="figure"><strong>${h(withUnit(block.minHitRatePct, "%", MV().pct))}</strong><span>Niedrigste Fristquote je Lauf</span></div>
          <div class="figure"><strong class="nowrap">${h(MV().count(block.stored))} / ${h(MV().count(block.offered))}</strong><span>gespeichert / angeboten</span></div>
          <div class="figure"><strong>${h(block.missingIds)}</strong><span>fehlende IDs nach dem Nachlauf</span></div>
          <div class="figure"><strong>${h(withUnit(block.maxStartShownP95, "ms"))}</strong><span>Startverzug: höchstes p95</span></div>
          <div class="figure"><strong>${h(withUnit(block.maxAckP95, "ms"))}</strong><span>HTTP-Bestätigung: höchstes p95</span></div>
          <div class="figure"><strong>${h(withUnit(block.maxSojournP95, "ms"))}</strong><span>Sollzeit bis Bestätigung: höchstes p95</span></div>
          ${ages}
        </div>
        <dl class="kv">
          <dt>Läufe</dt><dd>${h(block.runs)} · ${h(block.verdicts.met)} erfüllt, ${h(block.verdicts.failed)} nicht erfüllt, ${h(block.verdicts.point)} Messpunkte</dd>
          <dt>Profile</dt><dd>${h(block.profiles.join(" · "))}</dd>
          <dt>Muster</dt><dd>${h(block.patterns.map((p) => (p === "burst" ? "Schübe" : "gleichmäßig")).join(", "))}</dd>
          <dt>Parameter</dt><dd>${h(parameters.durationS)} s Messfenster, ${h(parameters.workers)} Worker, Frist ${h(parameters.deadlineMs)} ms, Nachlauf ${h(parameters.drainS)} s</dd>
          <dt>Gerät</dt><dd>${h(device.platform || "unbekannt")}, ${h(device.cpus)} CPUs, Python ${h(device.python || "?")}</dd>
          <dt>Datenalter</dt><dd>${h(block.dated)} Kanäle mit Quellzeit, ${h(block.unknownAge)} ohne (unbekannt), ${h(block.missingValues)} ohne Wert, ${h(block.staleValues)} veraltet</dd>
          <dt>Demo-Schwelle</dt><dd>bei ${h(MV().THRESHOLD_RATE)} Events/s mindestens ${h(MV().THRESHOLD_HIT_PCT)} % in der Frist und keine fehlende ID</dd>
        </dl>
        <h2>Läufe</h2>
        ${measurementTable(payload)}
      </section>
      ${simulations ? `<section class="panel">${simulations}</section>` : ""}`;
    patch(target, html, force);
  }

  // ------------------------------------------------------------------ handover
  function markdownToHTML(markdown) {
    const inline = (text) => h(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    const out = [];
    let list = false;
    for (const line of markdown.split("\n")) {
      const item = /^- (.*)$/.exec(line);
      if (item) {
        if (!list) out.push("<ul>");
        list = true;
        out.push(`<li>${inline(item[1])}</li>`);
        continue;
      }
      if (list) out.push("</ul>");
      list = false;
      if (line.startsWith("## ")) out.push(`<h3>${inline(line.slice(3))}</h3>`);
      else if (line.startsWith("# ")) out.push(`<h2>${inline(line.slice(2))}</h2>`);
      else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
    }
    if (list) out.push("</ul>");
    return out.join("");
  }

  async function loadHandover() {
    if (!S.runId) return patch($("handover"), '<p class="empty">Noch kein Lauf.</p>');
    const runId = S.runId;
    patch($("handover"), '<p class="muted">Erstelle Bericht …</p>');
    try {
      const data = await api(`/api/runs/${runId}/handover`, { timeout: 15000 });
      if (runId !== S.runId) return;
      H.markdown = data.markdown;
      H.runId = runId;
      patch($("handover"), `<p class="muted noPrint">Stand des Berichts: ${h(new Date().toLocaleString("de-DE"))}. Er ändert sich erst mit „Neu erstellen“.</p>${markdownToHTML(data.markdown)}`);
    } catch (error) {
      H.markdown = "";
      patch($("handover"), `<div class="banner error">Übergabebericht nicht abrufbar: ${h(error.message)}</div>`);
    }
  }

  // ------------------------------------------------------------------ USB capture
  function captureChanged() {
    renderCapture();
  }

  async function endSessionIfDone() {
    if (!cap.session || cap.state === "connected") return;
    if (cap.stats && cap.stats.failed.length) return; // keep the session open so the events can still be stored
    const session = cap.session;
    cap.session = null;
    clearInterval(cap.aliveTimer);
    try {
      await api(`/api/sessions/${session.id}/end`, { body: { reason: cap.endReason || "Vom Nutzer getrennt" } });
    } catch (error) {
      cap.note += ` Sitzungsende nicht bestätigt: ${error.message}.`;
    }
    captureChanged();
    pollSummary();
  }

  async function connectSerial() {
    const target = activeRun();
    if (!navigator.serial || !target || readOnly(run())) return;
    const adapter = $("adapter").value.trim();
    const baud = Number($("baud").value);
    if (!adapter) return showError("Bitte einen Adapternamen eintragen.");
    if (!Number.isInteger(baud) || baud <= 0) return showError("Bitte eine gültige Baudrate eintragen.");
    cap.state = "connecting";
    cap.note = "";
    cap.userStop = false;
    cap.endReason = null;
    captureChanged();
    let port = null;
    try {
      port = await navigator.serial.requestPort();
    } catch {
      cap.state = "idle";
      cap.note = "Kein Port gewählt.";
      return captureChanged();
    }
    try {
      cap.session = await api("/api/sessions", { body: { adapter, baud, runId: target.id } });
    } catch (error) {
      cap.state = "idle";
      cap.note =
        error.status === 409
          ? `Nicht verbunden: Ein anderes Fenster nimmt den Adapter „${adapter}“ bereits auf. Dort trennen oder einen anderen Adapternamen verwenden. (${error.message})`
          : `Sitzung konnte nicht angelegt werden: ${error.message}`;
      showError(cap.note);
      return captureChanged();
    }
    cap.runName = target.name;
    try {
      await port.open({ baudRate: baud });
    } catch (error) {
      cap.state = "interrupted";
      cap.note = `Port konnte nicht geöffnet werden: ${error.message}`;
      cap.endReason = `Lesefehler: ${cap.note}`;
      cap.stats = null;
      await endSessionIfDone();
      return captureChanged();
    }
    const session = cap.session;
    const splitter = new MeshCapture.LineSplitter();
    const client = new MeshCapture.CaptureClient({
      post: MeshCapture.fetchPoster("/api/events"),
      sessionId: session.id,
      onChange: (stats) => {
        cap.stats = stats;
        captureChanged();
      },
    });
    cap.client = client;
    cap.stats = client.stats;
    cap.port = port;
    cap.state = "connected";
    showError(null);
    cap.aliveTimer = setInterval(async () => {
      try {
        await api(`/api/sessions/${session.id}/alive`, { body: {}, timeout: 4000 });
      } catch (error) {
        if (error.status === 409 || error.status === 404) {
          cap.note = "Die Sitzung wurde serverseitig beendet (zum Beispiel weil der Lauf beendet wurde).";
          cap.endReason = "Sitzung serverseitig beendet";
          if (cap.reader) cap.reader.cancel().catch(() => {});
          else clearInterval(cap.aliveTimer);
        }
      }
    }, 5000);
    captureChanged();

    let failure = null;
    try {
      cap.reader = port.readable.getReader();
      while (true) {
        const { value, done } = await cap.reader.read();
        if (done) break;
        for (const record of splitter.push(value)) await client.capture(record);
      }
    } catch (error) {
      failure = error;
    }
    try {
      for (const record of splitter.end()) await client.capture(record);
    } catch (error) {
      failure = failure || error;
    }
    if (cap.reader) {
      try {
        cap.reader.releaseLock();
      } catch {
        /* already released */
      }
      cap.reader = null;
    }
    try {
      await port.close();
    } catch {
      /* a vanished device cannot be closed */
    }
    cap.port = null;
    if (failure) {
      cap.state = "interrupted";
      cap.note = `Lesefehler: ${failure.message || failure}`;
      cap.endReason = cap.endReason || cap.note;
    } else if (cap.userStop) {
      cap.state = "idle";
      cap.note = "Vom Nutzer getrennt.";
      cap.endReason = cap.endReason || "Vom Nutzer getrennt";
    } else {
      cap.state = "interrupted";
      cap.note = cap.note || "Der Datenstrom des Geräts endete.";
      cap.endReason = cap.endReason || "Lesefehler: Datenstrom des Geräts endete";
    }
    await endSessionIfDone();
    captureChanged();
  }

  async function retryFailed() {
    if (!cap.client) return;
    await cap.client.retryFailed();
    cap.stats = cap.client.stats;
    await endSessionIfDone();
    captureChanged();
  }

  // ------------------------------------------------------------------ tabs
  function showTab(name, keepHash) {
    if (!TABS.includes(name)) name = "uebersicht";
    S.tab = name;
    $("timeBar").hidden = name === "messung";
    for (const id of TABS) $(`tab-${id}`).hidden = id !== name;
    document.querySelectorAll("#tabs [data-tab]").forEach((button) => {
      const on = button.dataset.tab === name;
      button.classList.toggle("selected", on);
      button.setAttribute("aria-current", on ? "page" : "false");
    });
    if (!keepHash) history.replaceState(null, "", `#${name}`);
    render();
    onTabShown();
  }

  function onTabShown() {
    if (S.tab === "protokoll") {
      renderJournal();
      if (!J.loaded) loadJournal();
    }
    if (S.tab === "aufgaben") {
      renderWork();
      if (!W.editing && S.runId && !$("workForm").elements.title.value) $("workRun").value = String(S.runId);
      loadWork();
    }
    if (S.tab === "uebergabe" && H.runId !== S.runId) loadHandover();
    if (S.tab === "messung") loadMeasurements();
    if (S.tab === "karte" && map) map.render();
  }

  function rememberAuthor(name) {
    if (!name || !name.trim()) return;
    store("meshAuthor", name.trim());
    document.querySelectorAll("[data-author]").forEach((input) => {
      if (!input.value) input.value = name.trim();
    });
  }

  // ------------------------------------------------------------------ events
  function bind() {
    $("tabs").addEventListener("click", (event) => {
      const button = event.target.closest("[data-tab]");
      if (button) showTab(button.dataset.tab);
    });
    window.addEventListener("hashchange", () => showTab(location.hash.slice(1), true));
    $("errorClose").addEventListener("click", () => showError(null));
    $("runSelect").addEventListener("change", (event) => {
      if (event.target.value) selectRun(Number(event.target.value));
    });
    $("exportWork").addEventListener("change", renderHeader);
    $("exportLink").addEventListener("click", (event) => {
      if (!S.runId) event.preventDefault();
    });
    $("importLabel").addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        $("import").click();
      }
    });
    $("import").addEventListener("change", async (event) => {
      const file = event.target.files[0];
      event.target.value = "";
      if (!file) return;
      showNotice(`Lese „${file.name}“ ein …`);
      try {
        const result = await api("/api/import", {
          rawBody: file,
          timeout: 0,
          headers: { "X-File-Name": file.name.replace(/[^\x20-\x7e]/g, "_").slice(0, 120) },
        });
        await loadRuns();
        selectRun(result.runId);
        showError(null);
        showNotice(`„${file.name}“ als schreibgeschütztes Archiv geöffnet: ${result.events} Ereignisse, ${result.sessions ?? 0} Sitzungen, ${result.positions ?? 0} Positionen${result.legacy ? " (altes Exportformat)" : ""}.`);
      } catch (error) {
        showNotice("");
        showError(`Import von „${file.name}“ fehlgeschlagen: ${error.message}`);
      }
    });

    // time of view
    $("atNow").addEventListener("click", () => setAt(null, true));
    $("atEnd").addEventListener("click", () => {
      const r = run();
      if (r && known(r.endedAt)) setAt(r.endedAt, true);
    });
    $("atAcceptance").addEventListener("click", () => {
      const iso = S.summary && S.summary.config.acceptanceAt;
      if (iso) setAt(toEpoch(iso), true);
    });
    $("atSlider").addEventListener("input", (event) => {
      const r = run();
      const value = Number(event.target.value);
      setAt(r && !known(r.endedAt) && value >= Number(event.target.max) ? null : value);
    });
    $("atInput").addEventListener("change", (event) => {
      const value = Date.parse(event.target.value);
      if (Number.isFinite(value)) setAt(value / 1000, true);
    });

    // overview filters
    for (const id of ["stSearch", "stExpected", "stState", "stResult"]) $(id).addEventListener("input", () => S.tab === "uebersicht" && renderOverview());

    // global delegated actions
    document.addEventListener("click", (event) => {
      const t = event.target;
      const ev = t.closest("[data-event]");
      if (ev) return openEvent(ev.dataset.event);
      const station = t.closest("[data-station]");
      if (station) {
        S.selected = station.dataset.station;
        S.clusterSel = null;
        const go = station.dataset.goto;
        if (go) showTab(go);
        else if (S.tab === "karte" && !station.closest("#map")) {
          renderMapTab();
          showTab("uebersicht");
        } else selectStation(S.selected);
        return;
      }
      const go = t.closest("[data-goto]");
      if (go) return showTab(go.dataset.goto);
      const js = t.closest("[data-journal-station]");
      if (js) {
        J.filters = { q: "", station: js.dataset.journalStation, kind: "" };
        const f = $("journalFilter").elements;
        f.q.value = "";
        f.station.value = J.filters.station;
        f.kind.value = "";
        J.loaded = false;
        J.rows = [];
        return showTab("protokoll");
      }
      const pos = t.closest("[data-pos-station]");
      if (pos) {
        showTab("karte");
        $("posForm").elements.station.value = pos.dataset.posStation;
        $("posForm").elements.lat.focus();
        return;
      }
      const link = t.closest("[data-link]");
      if (link) {
        S.linkSel = link.dataset.link;
        S.clusterSel = null;
        renderMapTab();
        $("linkDetail").scrollIntoView({ block: "nearest" });
        return;
      }
      if (t.closest("[data-close-detail]")) {
        S.linkSel = S.clusterSel = null;
        return renderMapTab();
      }
      const drift = t.closest("[data-drift]");
      if (drift) {
        D.current = D.runs.find((d) => d.id === Number(drift.dataset.drift)) || null;
        $("layerDrift").checked = true;
        renderMapTab();
        if (map) map.fit();
        return;
      }
      const edit = t.closest("[data-edit]");
      if (edit) return editWork(edit.dataset.edit);
      const act = t.closest("[data-act]");
      if (act) return configAction(act);
      if (t.id === "retryFailed") return retryFailed();
      if (t.id === "dropFailed") {
        if (confirm(`${cap.stats.failed.length} ungespeicherte Ereignisse endgültig verwerfen und die Sitzung beenden?`)) {
          cap.endReason = `${cap.endReason || "Getrennt"}; ${cap.stats.failed.length} Ereignisse ungespeichert verworfen`;
          cap.stats.failed.length = 0;
          endSessionIfDone();
        }
        return;
      }
      if (t.id === "pickCancel") {
        if (map) map.cancelPick();
        $("mapPickState").hidden = true;
        return;
      }
      if (t.id === "runEnd") {
        const r = run();
        if (r && confirm(`Lauf „${r.name}“ beenden? Offene Erfassungssitzungen werden geschlossen. Das lässt sich nicht rückgängig machen.`))
          api(`/api/runs/${r.id}/end`, { body: {} })
            .then(() => loadRuns())
            .then(() => {
              showNotice(`Lauf „${r.name}“ beendet.`);
              pollSummary();
            })
            .catch((error) => showError(`Lauf nicht beendet: ${error.message}`));
        return;
      }
      if (t.id === "runActivate") {
        const r = run();
        if (r)
          api(`/api/runs/${r.id}/activate`, { body: {} })
            .then(() => loadRuns())
            .then(() => {
              showNotice(`„${r.name}“ ist jetzt der aktive Lauf für neue Aufnahmen.`);
              render();
            })
            .catch((error) => showError(`Lauf nicht aktiviert: ${error.message}`));
      }
    });

    document.addEventListener("submit", async (event) => {
      const ack = event.target.closest("[data-ack]");
      if (!ack) return;
      event.preventDefault();
      const by = ack.elements.by.value;
      try {
        await api(`/api/hints/${ack.dataset.ack}/ack`, { body: { by, note: ack.elements.note.value } });
        rememberAuthor(by);
        ack.elements.note.value = "";
        showNotice("Als gesehen vermerkt. Der Hinweis bleibt offen, bis neue Daten ihn beheben.");
        if (document.activeElement) document.activeElement.blur();
        await pollSummary();
        renderHints(true);
      } catch (error) {
        showError(`Bestätigung nicht gespeichert: ${error.message}`);
      }
    });

    // map
    $("layerLinks").addEventListener("change", renderMapTab);
    $("layerDrift").addEventListener("change", renderMapTab);
    $("mapExportDownload").addEventListener("click", downloadMapSnapshot);
    $("posPick").addEventListener("click", () =>
      startPick("Auf die Karte klicken, um die Koordinate zu übernehmen.", (lat, lon) => {
        const f = $("posForm").elements;
        f.lat.value = lat;
        f.lon.value = lon;
        f.lat.focus();
      }),
    );
    $("driftPickLaunch").addEventListener("click", () =>
      startPick("Auf die Karte klicken, um den Startpunkt des Modells zu setzen.", (lat, lon) => {
        const f = $("driftForm").elements;
        f.launchLat.value = lat;
        f.launchLon.value = lon;
      }),
    );
    $("driftPickTarget").addEventListener("click", () =>
      startPick("Auf die Karte klicken, um das Ziel des Modells zu setzen.", (lat, lon) => {
        const f = $("driftForm").elements;
        f.targetLat.value = lat;
        f.targetLon.value = lon;
      }),
    );
    $("driftProfile").addEventListener("change", (event) => {
      const option = event.target.selectedOptions[0];
      const f = $("driftForm").elements;
      if (option && option.dataset.lat && f.launchLat.value === "" && f.launchLon.value === "") {
        f.launchLat.value = option.dataset.lat;
        f.launchLon.value = option.dataset.lon;
        $("driftState").textContent = "Startpunkt mit dem Profilort vorbelegt. Bitte prüfen oder ändern.";
      }
    });
    $("driftForm").addEventListener("submit", submitDrift);
    $("posForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const f = event.target.elements;
      const hasLat = f.lat.value !== "";
      const hasLon = f.lon.value !== "";
      if (hasLat !== hasLon) return ($("posState").textContent = "Breite und Länge gehören zusammen: beide angeben oder beide leer lassen.");
      if (!hasLat && !f.area.value.trim()) return ($("posState").textContent = "Entweder Koordinaten oder ein benanntes Gebiet angeben.");
      const body = { runId: S.runId, station: f.station.value, source: f.source.value, note: f.note.value, author: f.author.value };
      if (hasLat) {
        body.lat = Number(f.lat.value); // 0 is a valid coordinate
        body.lon = Number(f.lon.value);
      }
      if (f.area.value.trim()) body.area = f.area.value.trim();
      if (f.accuracyM.value !== "") body.accuracyM = Number(f.accuracyM.value);
      const observed = localInputToISO(f.observedAt.value);
      if (observed) body.observedAt = observed;
      try {
        await api("/api/positions", { body });
        rememberAuthor(f.author.value);
        $("posState").textContent = `Position für ${f.station.value} gespeichert.`;
        for (const key of ["lat", "lon", "area", "accuracyM", "observedAt", "note"]) f[key].value = "";
        await pollSummary();
      } catch (error) {
        $("posState").textContent = `Nicht gespeichert: ${error.message}`;
      }
    });

    // journal
    $("journalFilter").addEventListener("submit", (event) => {
      event.preventDefault();
      const f = event.target.elements;
      J.filters = { q: f.q.value.trim(), station: f.station.value.trim(), kind: f.kind.value };
      loadJournal();
    });
    $("journalReset").addEventListener("click", () => {
      $("journalFilter").reset();
      J.filters = { q: "", station: "", kind: "" };
      loadJournal();
    });
    $("journalOlder").addEventListener("click", () => loadJournal(true));
    $("journalNew").addEventListener("click", () => loadJournal());
    $("eventLookup").addEventListener("submit", (event) => {
      event.preventDefault();
      openEvent(event.target.elements.id.value);
    });
    $("eventDialogClose").addEventListener("click", () => $("eventDialog").close());
    $("eventDialog").addEventListener("click", (event) => {
      if (event.target === $("eventDialog")) $("eventDialog").close();
    });

    // run
    $("runForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const f = event.target.elements;
      const body = { name: f.name.value, purpose: f.purpose.value, mode: f.mode.value, author: f.author.value };
      if (f.copyConfig.checked && S.summary) body.config = S.summary.config;
      try {
        const created = await api("/api/runs", { body });
        rememberAuthor(f.author.value);
        event.target.reset();
        rememberAuthor(store("meshAuthor"));
        await loadRuns();
        selectRun(created.id);
        showError(null);
        showNotice(`Lauf „${created.name}“ angelegt und aktiv. Als Nächstes den Sollbestand erfassen.`);
      } catch (error) {
        showError(`Lauf nicht angelegt: ${error.message}`);
      }
    });
    $("cfgForm").addEventListener("submit", saveConfig);
    $("cfgReload").addEventListener("click", loadConfig);

    // work
    $("workForm").addEventListener("submit", saveWork);
    $("workCancel").addEventListener("click", resetWorkForm);
    $("workItems").addEventListener(
      "toggle",
      async (event) => {
        const details = event.target;
        if (!details.open || !details.dataset || !details.dataset.history) return;
        const id = details.dataset.history;
        if (W.history[id] !== undefined) return;
        try {
          W.history[id] = (await api(`/api/work/${id}/history`)).history;
        } catch {
          return;
        }
        renderWork();
      },
      true,
    );

    // measurement history
    $("measurement").addEventListener("change", (event) => {
      if (event.target.id !== "measurementSelect") return;
      M.selectedId = event.target.value ? Number(event.target.value) : null;
      renderMeasurement(true);
    });

    // handover
    $("handoverReload").addEventListener("click", loadHandover);
    $("handoverPrint").addEventListener("click", () => window.print());
    $("handoverSave").addEventListener("click", () => {
      if (!H.markdown) return showError("Noch kein Bericht geladen.");
      const url = URL.createObjectURL(new Blob([H.markdown], { type: "text/markdown;charset=utf-8" }));
      const link = document.createElement("a");
      const r = run();
      link.href = url;
      link.download = `uebergabe-lauf-${S.runId}-${(r ? r.name : "lauf").replace(/[^A-Za-z0-9_-]+/g, "-").slice(0, 60)}.md`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });

    // capture
    $("connect").addEventListener("click", connectSerial);
    $("disconnect").addEventListener("click", () => {
      cap.userStop = true;
      if (cap.reader) cap.reader.cancel().catch(() => {});
    });
    window.addEventListener("pagehide", () => {
      if (!cap.session) return;
      try {
        fetch(`/api/sessions/${cap.session.id}/end`, {
          method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reason: "Fenster geschlossen" }),
        });
      } catch {
        /* the server expires a silent session by itself */
      }
    });
  }

  // ------------------------------------------------------------------ start
  async function start() {
    bind();
    rememberAuthor(store("meshAuthor"));
    setInterval(() => {
      tick();
      if (S.at === null) renderTimeBar();
    }, 1000);
    try {
      await loadRuns();
    } catch (error) {
      S.serverDown = true;
      S.serverError = error.message;
    }
    showTab(location.hash.slice(1) || "uebersicht", true);
    pollLoop();
  }
  start();
})();
