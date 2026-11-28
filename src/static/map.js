/* Geographic station map: plain SVG, no dependencies, works offline.
 *
 * Exposes window.MeshMap.create(container, handlers). The map only draws what
 * it is given; it holds no measured state of its own. The drift track is a
 * separate, visibly distinct model layer.
 */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const M_PER_DEG = 111320;
  const CLUSTER_PX = 30;
  const K_MIN = 1.5;
  const K_MAX = 4e6;

  function el(name, attrs, text) {
    const node = document.createElementNS(NS, name);
    for (const key in attrs || {}) if (attrs[key] !== null && attrs[key] !== undefined) node.setAttribute(key, attrs[key]);
    if (text !== undefined) node.textContent = text;
    return node;
  }

  const STEPS = [0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 45, 90];
  function gridStep(spanDeg, lines) {
    for (const step of STEPS) if (spanDeg / step <= lines) return step;
    return 90;
  }
  function decimals(step) {
    return step >= 1 ? 0 : Math.min(4, Math.ceil(-Math.log10(step) - 1e-9));
  }
  function niceDistance(maxMetres) {
    let best = 1;
    for (let exp = 0; exp < 8; exp++) for (const base of [1, 2, 5]) if (base * 10 ** exp <= maxMetres) best = base * 10 ** exp;
    return best;
  }
  function formatDistance(m) {
    return m >= 1000 ? `${(m / 1000).toLocaleString("de-DE")} km` : `${m.toLocaleString("de-DE")} m`;
  }
  function formatDeg(value, digits, pos, neg) {
    return `${Math.abs(value).toLocaleString("de-DE", { minimumFractionDigits: digits, maximumFractionDigits: digits })}° ${value < 0 ? neg : pos}`;
  }

  class MapView {
    constructor(container, handlers) {
      this.container = container;
      this.handlers = handlers || {};
      this.data = { stations: [], links: [], drift: null, selected: null, background: null };
      this.signature = "";
      this.view = { lat: 0, lon: 0, k: 2, cos: 1 };
      this.fitted = false;
      this.pickCallback = null;
      this.dragging = false;
      this.justDragged = false;

      this.svg = el("svg", { class: "mapSvg", role: "group", "aria-label": "Karte der Stationen" });
      container.appendChild(this.svg);
      const controls = document.createElement("div");
      controls.className = "mapControls";
      for (const [label, title, action] of [
        ["+", "Hineinzoomen", () => this.zoomBy(1.6)],
        ["−", "Herauszoomen", () => this.zoomBy(1 / 1.6)],
        ["Einpassen", "Alle Stationen und die Driftspur einpassen", () => this.fit()],
      ]) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.title = title;
        button.setAttribute("aria-label", title);
        button.addEventListener("click", action);
        controls.appendChild(button);
      }
      container.appendChild(controls);

      this.svg.addEventListener("pointerdown", (event) => this.startDrag(event));
      this.svg.addEventListener("wheel", (event) => this.wheel(event), { passive: false });
      this.svg.addEventListener(
        "click",
        (event) => {
          if (this.justDragged) {
            this.justDragged = false;
            event.stopPropagation();
            return;
          }
          if (this.pickCallback) {
            event.stopPropagation();
            const [lat, lon] = this.unproject(...this.local(event));
            const callback = this.pickCallback;
            this.cancelPick();
            callback(lat, lon);
          }
        },
        true,
      );
      if (typeof ResizeObserver === "function") new ResizeObserver(() => this.render()).observe(container);
    }

    size() {
      return [Math.max(200, this.container.clientWidth), Math.max(200, this.container.clientHeight)];
    }
    local(event) {
      const box = this.svg.getBoundingClientRect();
      return [event.clientX - box.left, event.clientY - box.top];
    }
    project(lat, lon) {
      const [w, h] = this.size();
      return [w / 2 + (lon - this.view.lon) * this.view.k * this.view.cos, h / 2 - (lat - this.view.lat) * this.view.k];
    }
    unproject(x, y) {
      const [w, h] = this.size();
      return [this.view.lat - (y - h / 2) / this.view.k, this.view.lon + (x - w / 2) / (this.view.k * this.view.cos)];
    }

    /** Every coordinate the current data wants to show. */
    points() {
      const out = [];
      for (const s of this.data.stations) out.push([s.lat, s.lon]);
      const drift = this.data.drift;
      if (drift) {
        for (const p of drift.track || []) out.push(p);
        for (const p of [drift.launch, drift.target]) if (p) out.push(p);
      }
      return out;
    }

    fit(points, minSpan = 0.002) {
      let pts = points || this.points();
      const bg = this.data.background;
      if (!pts.length && bg && bg.available) pts = [[bg.bounds.south, bg.bounds.west], [bg.bounds.north, bg.bounds.east]];
      const [w, h] = this.size();
      if (!pts.length) {
        this.view = { lat: 0, lon: 0, k: Math.min(w / 360, h / 180), cos: 1 };
        this.fitted = false;
        return this.render();
      }
      const lats = pts.map((p) => p[0]);
      const lons = pts.map((p) => p[1]);
      const south = Math.min(...lats), north = Math.max(...lats), west = Math.min(...lons), east = Math.max(...lons);
      const lat = (south + north) / 2;
      const cos = Math.max(0.2, Math.cos((lat * Math.PI) / 180));
      const spanLat = Math.max(north - south, minSpan);
      const spanLon = Math.max(east - west, minSpan / cos);
      const k = Math.min((w * 0.72) / (spanLon * cos), (h * 0.72) / spanLat);
      this.view = { lat, lon: (west + east) / 2, k: Math.max(K_MIN, Math.min(K_MAX, k)), cos };
      this.fitted = true;
      this.render();
    }

    zoomBy(factor, x, y) {
      const [w, h] = this.size();
      const px = x === undefined ? w / 2 : x;
      const py = y === undefined ? h / 2 : y;
      const [lat, lon] = this.unproject(px, py);
      this.view.k = Math.max(K_MIN, Math.min(K_MAX, this.view.k * factor));
      // keep the point under the cursor where it is
      this.view.lat = lat + (py - h / 2) / this.view.k;
      this.view.lon = lon - (px - w / 2) / (this.view.k * this.view.cos);
      this.render();
    }

    wheel(event) {
      event.preventDefault();
      const [x, y] = this.local(event);
      this.zoomBy(Math.exp(-event.deltaY * 0.0015), x, y);
    }

    startDrag(event) {
      if (event.button !== 0) return;
      const start = [event.clientX, event.clientY];
      const origin = { lat: this.view.lat, lon: this.view.lon };
      let moved = false;
      const move = (e) => {
        const dx = e.clientX - start[0];
        const dy = e.clientY - start[1];
        if (!moved && Math.hypot(dx, dy) < 4) return;
        moved = true;
        this.dragging = true;
        this.svg.classList.add("dragging");
        this.view.lat = origin.lat + dy / this.view.k;
        this.view.lon = origin.lon - dx / (this.view.k * this.view.cos);
        this.render();
      };
      const up = () => {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        window.removeEventListener("pointercancel", up);
        this.svg.classList.remove("dragging");
        if (moved) {
          this.dragging = false;
          this.justDragged = true;
          setTimeout(() => (this.justDragged = false), 50);
          if (this.pending) this.setData(this.pending);
        }
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
      window.addEventListener("pointercancel", up);
    }

    pick(callback) {
      this.pickCallback = callback;
      this.svg.classList.add("picking");
    }
    cancelPick() {
      this.pickCallback = null;
      this.svg.classList.remove("picking");
    }

    setData(data) {
      if (this.dragging) {
        this.pending = data;
        return;
      }
      this.pending = null;
      const signature = JSON.stringify(data);
      if (signature === this.signature) return;
      this.signature = signature;
      this.data = data;
      if (!this.fitted && this.points().length) return this.fit();
      this.render();
    }

    activate(node, label, action) {
      node.setAttribute("tabindex", "0");
      node.setAttribute("role", "button");
      node.setAttribute("aria-label", label);
      node.addEventListener("click", action);
      node.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          action(event);
        }
      });
    }

    render() {
      const [w, h] = this.size();
      const svg = this.svg;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
      svg.setAttribute("width", w);
      svg.setAttribute("height", h);
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const defs = el("defs");
      for (const [id, cls] of [["arrowCurrent", "arrow current"], ["arrowHistoric", "arrow historic"]]) {
        const marker = el("marker", { id, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" });
        marker.appendChild(el("path", { d: "M0 0 L10 5 L0 10 z", class: cls }));
        defs.appendChild(marker);
      }
      svg.appendChild(defs);
      svg.appendChild(el("rect", { x: 0, y: 0, width: w, height: h, class: "mapGround" }));
      this.drawBackground(w, h);
      this.drawGrid(w, h);
      this.drawAccuracy();
      this.drawLinks();
      this.drawDrift(w, h);
      this.drawMarkers();
      this.drawScale(w, h);
      const bg = this.data.background;
      if (bg && !bg.available) {
        svg.appendChild(el("text", { x: 12, y: 22, class: "mapMissing" }, "Kartenhintergrund fehlt – Koordinatengitter ohne Hintergrund"));
      }
    }

    drawBackground() {
      const bg = this.data.background;
      if (!bg || !bg.available) return;
      const [x1, y1] = this.project(bg.bounds.north, bg.bounds.west);
      const [x2, y2] = this.project(bg.bounds.south, bg.bounds.east);
      const image = el("image", { x: x1, y: y1, width: Math.max(1, x2 - x1), height: Math.max(1, y2 - y1), preserveAspectRatio: "none", class: "mapImage" });
      image.setAttribute("href", bg.url);
      this.svg.appendChild(image);
    }

    drawGrid(w, h) {
      const [north, west] = this.unproject(0, 0);
      const [south, east] = this.unproject(w, h);
      const stepLat = gridStep(north - south, 7);
      const stepLon = gridStep(east - west, 9);
      const group = el("g", { class: "grid" });
      const dLat = decimals(stepLat);
      const dLon = decimals(stepLon);
      for (let lat = Math.ceil(south / stepLat) * stepLat; lat <= north; lat += stepLat) {
        if (lat < -90 || lat > 90) continue;
        const y = this.project(lat, 0)[1];
        group.appendChild(el("line", { x1: 0, y1: y, x2: w, y2: y }));
        group.appendChild(el("text", { x: 6, y: y - 4 }, formatDeg(lat, dLat, "N", "S")));
      }
      for (let lon = Math.ceil(west / stepLon) * stepLon; lon <= east; lon += stepLon) {
        if (lon < -180 || lon > 180) continue;
        const x = this.project(0, lon)[0];
        group.appendChild(el("line", { x1: x, y1: 0, x2: x, y2: h }));
        group.appendChild(el("text", { x: x + 4, y: h - 8 }, formatDeg(lon, dLon, "O", "W")));
      }
      this.svg.appendChild(group);
    }

    drawScale(w, h) {
      const metresPerPx = M_PER_DEG / this.view.k;
      const distance = niceDistance(metresPerPx * 150);
      const px = distance / metresPerPx;
      const group = el("g", { class: "scale" });
      const x = w - px - 16;
      const y = h - 30;
      group.appendChild(el("rect", { x: x - 8, y: y - 18, width: px + 16, height: 28, class: "scaleBox" }));
      group.appendChild(el("path", { d: `M${x} ${y - 5} V${y} H${x + px} V${y - 5}` }));
      group.appendChild(el("text", { x: x + px / 2, y: y - 6, "text-anchor": "middle" }, formatDistance(distance)));
      this.svg.appendChild(group);
    }

    drawAccuracy() {
      const group = el("g", { class: "accuracy" });
      for (const s of this.data.stations) {
        if (s.accuracyM === null || s.accuracyM === undefined) continue;
        const radius = (s.accuracyM / M_PER_DEG) * this.view.k;
        if (radius < 3) continue;
        const [x, y] = this.project(s.lat, s.lon);
        group.appendChild(el("circle", { cx: x, cy: y, r: radius }));
      }
      this.svg.appendChild(group);
    }

    drawLinks() {
      if (!this.data.showLinks) return;
      const byId = new Map(this.data.stations.map((s) => [s.id, s]));
      const group = el("g", { class: "links" });
      for (const link of this.data.links) {
        const a = byId.get(link.from);
        const b = byId.get(link.to);
        if (!a || !b) continue;
        let [x1, y1] = this.project(a.lat, a.lon);
        let [x2, y2] = this.project(b.lat, b.lon);
        const length = Math.hypot(x2 - x1, y2 - y1);
        if (length < 28) continue; // endpoints share a cluster at this zoom
        const ux = (x2 - x1) / length;
        const uy = (y2 - y1) / length;
        x1 += ux * 12; y1 += uy * 12; x2 -= ux * 13; y2 -= uy * 13;
        const g = el("g", { class: `link ${link.current ? "current" : "historic"}` });
        g.appendChild(el("line", { x1, y1, x2, y2, class: "linkLine", "marker-end": `url(#${link.current ? "arrowCurrent" : "arrowHistoric"})` }));
        g.appendChild(el("line", { x1, y1, x2, y2, class: "linkHit" }));
        if (!link.current) g.appendChild(el("text", { x: (x1 + x2) / 2, y: (y1 + y2) / 2 - 6, "text-anchor": "middle", class: "linkLabel" }, "historisch"));
        const label = `Gemeldete Verbindung ${link.from} nach ${link.to}, ${link.current ? "aktuell belegt" : "historisch"}, ${link.evidenceCount} Belege`;
        g.appendChild(el("title", {}, label));
        this.activate(g, label, () => this.handlers.onLink && this.handlers.onLink(link.from, link.to));
        group.appendChild(g);
      }
      this.svg.appendChild(group);
    }

    drawDrift(w, h) {
      const drift = this.data.drift;
      if (!drift || !this.data.showDrift) return;
      const group = el("g", { class: "drift" });
      const track = (drift.track || []).map((p) => this.project(p[0], p[1]));
      if (track.length > 1) group.appendChild(el("polyline", { points: track.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "), class: "driftTrack" }));
      for (const c of drift.candidates || []) {
        const [x, y] = this.project(c.lat, c.lon);
        group.appendChild(el("circle", { cx: x, cy: y, r: 4, class: "driftCandidate" }));
        group.appendChild(el("text", { x: x + 7, y: y + 4, class: "driftSmall" }, c.label));
      }
      const mark = (point, text, shape) => {
        if (!point) return;
        const [x, y] = this.project(point[0], point[1]);
        if (shape === "cross") group.appendChild(el("path", { d: `M${x - 7} ${y - 7} L${x + 7} ${y + 7} M${x - 7} ${y + 7} L${x + 7} ${y - 7}`, class: "driftMark" }));
        else if (shape === "triangle") group.appendChild(el("path", { d: `M${x} ${y - 8} L${x + 7} ${y + 6} L${x - 7} ${y + 6} z`, class: "driftMark" }));
        else group.appendChild(el("rect", { x: x - 6, y: y - 6, width: 12, height: 12, class: "driftMark", transform: `rotate(45 ${x} ${y})` }));
        group.appendChild(el("text", { x: x + 11, y: y - 8, class: "driftText" }, text));
      };
      mark(drift.launch, "Start (Modell)", "triangle");
      mark(drift.end, "Ende der Spur (Modell)", "diamond");
      mark(drift.target, "Ziel (Vorgabe)", "cross");
      const label = drift.label || "MODELLED — NOT A MEASUREMENT";
      const width = label.length * 7.4 + 20;
      group.appendChild(el("rect", { x: 10, y: h - 56, width, height: 24, rx: 3, class: "driftBadge" }));
      group.appendChild(el("text", { x: 10 + width / 2, y: h - 39, "text-anchor": "middle", class: "driftBadgeText" }, label));
      this.svg.appendChild(group);
    }

    drawMarkers() {
      const clusters = [];
      for (const s of this.data.stations) {
        const [x, y] = this.project(s.lat, s.lon);
        const home = clusters.find((c) => Math.hypot(c.x - x, c.y - y) < CLUSTER_PX);
        if (home) home.members.push(s);
        else clusters.push({ x, y, members: [s] });
      }
      const group = el("g", { class: "markers" });
      for (const cluster of clusters) {
        if (cluster.members.length > 1) {
          const g = el("g", { class: `cluster${cluster.members.some((m) => m.id === this.data.selected) ? " selected" : ""}` });
          g.appendChild(el("circle", { cx: cluster.x, cy: cluster.y, r: 16 }));
          g.appendChild(el("text", { x: cluster.x, y: cluster.y + 5, "text-anchor": "middle", class: "clusterCount" }, String(cluster.members.length)));
          g.appendChild(el("text", { x: cluster.x, y: cluster.y + 32, "text-anchor": "middle", class: "markerSub" }, `${cluster.members.length} Stationen`));
          const label = `${cluster.members.length} Stationen: ${cluster.members.map((m) => m.id).join(", ")}. Klicken zum Hineinzoomen.`;
          g.appendChild(el("title", {}, label));
          this.activate(g, label, () => this.openCluster(cluster.members));
          group.appendChild(g);
          continue;
        }
        const s = cluster.members[0];
        const { x, y } = cluster;
        const classes = ["marker", `outcome-${s.outcome}`, `knowledge-${s.knowledge}`, `source-${s.source}`];
        if (s.id === this.data.selected) classes.push("selected");
        const g = el("g", { class: classes.join(" ") });
        if (s.id === this.data.selected) g.appendChild(el("circle", { cx: x, cy: y, r: 15, class: "selRing" }));
        if (s.outcome === "met") g.appendChild(el("circle", { cx: x, cy: y, r: 8, class: "shape" }));
        else if (s.outcome === "not_met") g.appendChild(el("rect", { x: x - 7.5, y: y - 7.5, width: 15, height: 15, class: "shape" }));
        else if (s.outcome === "unknown") g.appendChild(el("rect", { x: x - 7, y: y - 7, width: 14, height: 14, class: "shape", transform: `rotate(45 ${x} ${y})` }));
        else g.appendChild(el("path", { d: `M${x} ${y - 9} L${x + 9} ${y + 7} L${x - 9} ${y + 7} z`, class: "shape" }));
        g.appendChild(el("text", { x: x + 14, y: y - 1, class: "markerId" }, s.id));
        g.appendChild(el("text", { x: x + 14, y: y + 13, class: "markerSub" }, s.sub));
        g.appendChild(el("title", {}, `${s.id}: ${s.sub}`));
        this.activate(g, `Station ${s.id}: ${s.sub}`, () => this.handlers.onStation && this.handlers.onStation(s.id));
        group.appendChild(g);
      }
      this.svg.appendChild(group);
    }

    openCluster(members) {
      const lats = members.map((m) => m.lat);
      const lons = members.map((m) => m.lon);
      const spread = Math.max(Math.max(...lats) - Math.min(...lats), (Math.max(...lons) - Math.min(...lons)) * this.view.cos);
      // members that sit on the same spot can never be separated by zooming
      if (spread * K_MAX < CLUSTER_PX * 2 || this.view.k >= K_MAX) {
        if (this.handlers.onCluster) this.handlers.onCluster(members.map((m) => m.id));
        return;
      }
      this.fit(members.map((m) => [m.lat, m.lon]), 1e-7);
    }
  }

  window.MeshMap = { create: (container, handlers) => new MapView(container, handlers) };
})();
