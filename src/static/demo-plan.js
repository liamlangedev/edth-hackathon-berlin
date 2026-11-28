/* Weather context and measured link-test calculator for the operator workflow. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  function trafficEstimate(sentPackets, receivedPackets, durationSeconds, payloadBytes = "") {
    const sent = Number(sentPackets), received = Number(receivedPackets), duration = Number(durationSeconds), bytes = Number(payloadBytes);
    if ([sentPackets, receivedPackets, durationSeconds].some((v) => v === "") ||
        !Number.isInteger(sent) || sent <= 0 || !Number.isInteger(received) || received < 0 || received > sent ||
        !Number.isFinite(duration) || duration <= 0) return null;
    return { deliveryPercent: received / sent * 100,
      payloadBytesPerSecond: payloadBytes === "" ? null : (Number.isFinite(bytes) && bytes >= 0 ? received * bytes / duration : null) };
  }

  function renderTraffic() {
    const sent = $("demoSent").value, received = $("demoReceived").value;
    const duration = $("demoDuration").value, bytes = $("demoPayloadBytes").value;
    const out = $("demoTrafficResult"), warning = $("demoTrafficWarning");
    const result = trafficEstimate(sent, received, duration, bytes);
    if (!result) {
      out.textContent = "Noch keine gültige Messung";
      warning.textContent = sent !== "" && received !== "" && Number(received) > Number(sent)
        ? "Fehler: Empfangszahl ist größer als die gesendete Paketanzahl."
        : "Gesendet, empfangen und Dauer aus demselben Messlauf eintragen.";
      return;
    }
    out.textContent = `${result.deliveryPercent.toFixed(1)} % Paketquote (${received}/${sent})` +
      (result.payloadBytesPerSecond === null ? " · Nutzdatenrate nicht berechnet (Nutzlastgröße fehlt)" : ` · ${result.payloadBytesPerSecond.toFixed(2)} B/s angegebene Nutzdaten`);
    warning.textContent = "Nur für den eingetragenen Punkt-zu-Punkt-Lauf; keine Mesh-Kapazität.";
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { trafficEstimate }; return; }

  async function loadWeather() {
    const out = $("demoWeatherContext");
    const lat = Number($("demoWeatherLat").value), lon = Number($("demoWeatherLon").value);
    if (!Number.isFinite(lat) || Math.abs(lat) > 90 || !Number.isFinite(lon) || Math.abs(lon) > 180) {
      out.textContent = "Koordinate ungültig; Breite muss −90…90 und Länge −180…180 sein.";
      return;
    }
    out.textContent = "Lade aktuelle Vorhersage …";
    try {
      const res = await fetch(`/api/weather-context?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const p = data.provenance || {};
      const rows = data.hours.slice(0, 6).map((hour) => {
        const levels = Object.entries(hour.levels || {}).filter(([, x]) => Number.isFinite(x.speed_ms) && Number.isFinite(x.from_deg));
        const surface = levels.find(([level]) => level === "1000") || levels.find(([level]) => level === "925") || levels[0];
        if (!surface) return `<li>${esc(hour.time)}: kein vollständiger Höhenwindwert</li>`;
        return `<li>${esc(hour.time)} · ${surface[0]} hPa: ${surface[1].speed_ms.toFixed(1)} m/s aus ${Math.round(surface[1].from_deg)}°</li>`;
      }).join("");
      out.innerHTML = `<strong>VORHERSAGE — KEINE LOKALE MESSUNG</strong><br>Quelle: ${esc(p.source)} · Modell: ${esc(p.model)} · abgerufen: ${esc(p.retrievedAt)}<br>Koordinate: ${Number(data.latitude).toFixed(3)}, ${Number(data.longitude).toFixed(3)} · Profilhöhe: ${Number(data.elevation).toFixed(0)} m<br><ul>${rows}</ul>`;
    } catch (error) {
      out.textContent = `Aktuelle Vorhersage nicht verfügbar: ${error.message}. Keine alten Beispieldaten als „heute“ verwenden.`;
    }
  }

  async function loadRecordedProfile() {
    const out = $("demoWindContext"), name = $("demoWindProfile").value;
    out.textContent = "Lade aufgezeichnetes Modellprofil …";
    try {
      const res = await fetch(`/api/wind/profile?profile=${encodeURIComponent(name)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const p = data.provenance || {};
      out.innerHTML = `<strong>AUFGEZEICHNETE MODELLVORHERSAGE — KEINE MESSUNG</strong><br>${esc(name)} · ${esc(p.source)} / ${esc(p.model)} · Profil-Abrufzeit: ${esc(p.retrievedAt)}<br>${data.hours.length} Stunden, ${esc((data.levels || []).join(", "))} hPa.`;
    } catch (error) { out.textContent = `Beispielprofil nicht verfügbar: ${error.message}`; }
  }

  async function initProfiles() {
    try {
      const res = await fetch("/api/profiles"), data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const select = $("demoWindProfile");
      select.innerHTML = data.profiles.map((p) => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("");
      select.value = data.default || data.profiles[0]?.name || "";
      if (select.value) await loadRecordedProfile();
    } catch (error) { $("demoWindContext").textContent = `Profil-Liste nicht verfügbar: ${error.message}`; }
  }

  for (const id of ["demoSent", "demoReceived", "demoDuration", "demoPayloadBytes"]) $(id).addEventListener("input", renderTraffic);
  $("demoWeatherReload").addEventListener("click", loadWeather);
  $("demoWindReload").addEventListener("click", loadRecordedProfile);
  $("demoWindProfile").addEventListener("change", loadRecordedProfile);
  document.querySelectorAll("[data-go-tab]").forEach((button) => button.addEventListener("click", () => { location.hash = button.dataset.goTab; }));
  renderTraffic();
  window.demoPlanShown = initProfiles;
})();
