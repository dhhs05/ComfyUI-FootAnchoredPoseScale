import { app } from "../../scripts/app.js";

const STYLE_ID = "vfx-ausboss-pose-suite-style";

const TRACK_COLORS = [
  { id: 0, hex: "#22d3ee", name: "Cyan" },
  { id: 1, hex: "#fb923c", name: "Orange" },
  { id: 2, hex: "#a3e635", name: "Lime" },
  { id: 3, hex: "#e879f9", name: "Magenta" },
  { id: 4, hex: "#facc15", name: "Yellow" },
];

const SCRUB_DEAD_ZONE = 3;

const CSS = `
.vfx-ab-root {
  box-sizing: border-box;
  width: 100%;
  height: auto;
  flex: 0 0 auto;
  align-self: flex-start;
  border-top: 1px solid #42222b;
  padding: 6px 2px 4px 2px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  color: #e8dfe2;
  user-select: none;
  -webkit-user-select: none;
}
.vfx-ab-card {
  background: #0b0a0c;
  border: 1px solid #291c20;
  border-radius: 8px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.vfx-ab-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.vfx-ab-label {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #948389;
}
.vfx-ab-badge {
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  padding: 1px 7px;
  border-radius: 999px;
  background: #261419;
  color: #d97b8b;
  border: 1px solid #42222b;
}
.vfx-ab-badge.custom-range {
  background: #3b2a10;
  color: #fde68a;
  border-color: #eab308;
}
.vfx-ab-text-input {
  width: 72px;
  background: #070608;
  color: #faf4f5;
  border: 1px solid #291c20;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  padding: 3px 7px;
  outline: none;
  text-align: center;
}
.vfx-ab-text-input:focus {
  border-color: #b85364;
  color: #d97b8b;
}
.vfx-ab-num-input {
  position: relative;
  z-index: 2;
  width: 66px;
  background: #070608;
  color: #d97b8b;
  border: 1px solid #b85364;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  padding: 1px 5px;
  outline: none;
  text-align: right;
  font-variant-numeric: tabular-nums;
  user-select: text;
  -webkit-user-select: text;
}
.vfx-ab-hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.vfx-ab-hero-left {
  display: flex;
  flex-direction: column;
  gap: 5px;
  flex: 1;
}
.vfx-ab-svg-box {
  width: 58px;
  height: 52px;
  border-radius: 6px;
  background: #070608;
  border: 1px solid #291c20;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.vfx-ab-scrub {
  position: relative;
  height: 23px;
  border-radius: 6px;
  background: #070608;
  border: 1px solid #291c20;
  cursor: ew-resize;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
  transition: border-color 0.12s;
}
.vfx-ab-scrub:hover {
  border-color: #42222b;
}
.vfx-ab-scrub.editing {
  cursor: text;
  border-color: #b85364;
}
.vfx-ab-scrub.over-range {
  border-color: #eab308;
}
.vfx-ab-scrub-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  background: linear-gradient(90deg, #261419 0%, #42222b 100%);
  pointer-events: none;
  transition: width 0.03s linear;
}
.vfx-ab-scrub.over-range .vfx-ab-scrub-fill {
  background: linear-gradient(90deg, #261419 0%, #4a2530 70%, #856b1f 100%);
}
.vfx-ab-scrub-edge {
  position: absolute;
  top: 2px;
  bottom: 2px;
  width: 2px;
  background: #d97b8b;
  border-radius: 2px;
  pointer-events: none;
}
.vfx-ab-scrub.over-range .vfx-ab-scrub-edge {
  background: #fde047;
}
.vfx-ab-scrub-txt {
  position: relative;
  z-index: 1;
  font-size: 11px;
  font-weight: 600;
  color: #e8dfe2;
  pointer-events: none;
}
.vfx-ab-scrub-num {
  position: relative;
  z-index: 1;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: #ffffff;
  cursor: text;
  padding: 1px 4px;
  border-radius: 4px;
}
.vfx-ab-scrub-num:hover {
  background: rgba(255, 255, 255, 0.12);
}
.vfx-ab-pills {
  display: flex;
  gap: 5px;
  width: 100%;
}
.vfx-ab-pill {
  flex: 1;
  border: 1px solid #291c20;
  background: #100f11;
  color: #948389;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 6px;
  border-radius: 6px;
  cursor: pointer;
  text-align: center;
  transition: background 0.12s, color 0.12s, border-color 0.12s;
  white-space: nowrap;
}
.vfx-ab-pill:hover {
  border-color: #42222b;
  color: #e8dfe2;
}
.vfx-ab-pill.active {
  background: rgba(184, 83, 100, 0.20);
  border-color: #b85364;
  color: #faf4f5;
  box-shadow: inset 0 0 0 1px rgba(184, 83, 100, 0.25);
}
.vfx-ab-id-pill {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid #291c20;
  background: #070608;
  color: #948389;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  padding: 4px 5px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.12s;
}
.vfx-ab-id-pill:hover {
  border-color: #42222b;
  color: #ffffff;
}
.vfx-ab-id-pill .swatch {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
.vfx-ab-id-pill.active {
  background: rgba(184, 83, 100, 0.20);
  color: #faf4f5;
}
.vfx-ab-chip {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  border: 1px solid #291c20;
  background: #070608;
  color: #827278;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 6px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
}
.vfx-ab-chip:hover {
  border-color: #42222b;
  color: #e8dfe2;
}
.vfx-ab-chip .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #362229;
  transition: background 0.12s, box-shadow 0.12s;
}
.vfx-ab-chip.on {
  background: rgba(184, 83, 100, 0.20);
  border-color: #b85364;
  color: #faf4f5;
}
.vfx-ab-chip.on .dot {
  background: #d97b8b;
  box-shadow: 0 0 6px #d97b8b;
}
.vfx-ab-grid2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.vfx-ab-dim {
  opacity: 0.42;
  pointer-events: none;
}
.vfx-ab-bodymap-wrap {
  display: flex;
  align-items: stretch;
  gap: 8px;
}
.vfx-ab-bodymap-stage {
  width: 132px;
  flex-shrink: 0;
  border-radius: 7px;
  background: #070608;
  border: 1px solid #291c20;
  padding: 5px 4px 4px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: space-between;
  gap: 3px;
}
.vfx-ab-bodymap-svg {
  width: 120px;
  height: 176px;
  display: block;
  overflow: visible;
}
.vfx-zone-shape {
  fill: #161215;
  stroke: #291c20;
  stroke-width: 1.35;
  stroke-linejoin: round;
  cursor: pointer;
  transition: fill 0.11s ease, stroke 0.11s ease, filter 0.11s ease;
}
.vfx-zone-shape:hover {
  fill: #291c20;
  stroke: #7dd3fc;
}
.vfx-zone-shape.inc {
  fill: #9c4353;
  stroke: #d97b8b;
  filter: drop-shadow(0 0 3px rgba(184, 83, 100, 0.35));
}
.vfx-zone-shape.inc:hover {
  fill: #b85364;
  stroke: #e5a3af;
}
.vfx-zone-shape.pos {
  fill: #15803d;
  stroke: #4ade80;
  filter: drop-shadow(0 0 3px rgba(74, 222, 128, 0.38));
}
.vfx-zone-shape.pos:hover {
  fill: #16a34a;
  stroke: #86efac;
}
.vfx-zone-shape.neg {
  fill: #991b1b;
  stroke: #f87171;
  filter: drop-shadow(0 0 3px rgba(248, 113, 113, 0.35));
}
.vfx-zone-shape.auto-neg {
  fill: rgba(153, 27, 27, 0.36);
  stroke: #fca5a5;
  stroke-dasharray: 2.5 2;
}
.vfx-zone-shape.neg:hover {
  fill: #b91c1c;
  stroke: #fca5a5;
}
.vfx-ab-bodymap-hint {
  font-size: 9px;
  font-weight: 600;
  color: #948389;
  text-align: center;
  line-height: 1.2;
  min-height: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 122px;
}
.vfx-ab-bodymap-side {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 5px;
}
.vfx-ab-preset-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.vfx-ab-preset-btn {
  width: 100%;
  border: 1px solid #291c20;
  background: #100f11;
  color: #a8979d;
  font-size: 10.5px;
  font-weight: 600;
  padding: 5px 7px;
  border-radius: 6px;
  cursor: pointer;
  text-align: left;
  transition: background 0.12s, color 0.12s, border-color 0.12s;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.vfx-ab-preset-btn:hover {
  border-color: #42222b;
  color: #faf4f5;
  background: #171316;
}
.vfx-ab-preset-btn.active {
  background: rgba(184, 83, 100, 0.20);
  border-color: #b85364;
  color: #faf4f5;
}
.vfx-ab-legend {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 9.5px;
  font-weight: 600;
  color: #948389;
  padding-top: 2px;
}
.vfx-ab-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.vfx-ab-legend-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}
`;

function ensureStyles() {
  if (document.getElementById(STYLE_ID)) return;
  const style = document.createElement("style");
  style.id = STYLE_ID;
  style.textContent = CSS;
  document.head.appendChild(style);
}

function safeWidgets(node) {
  return Array.isArray(node?.widgets) ? node.widgets : [];
}

function findWidget(node, name) {
  return safeWidgets(node).find((item) => item && item.name === name) || null;
}

function getNodeBoundingSize(node, fallbackW = 360, fallbackH = 260) {
  try {
    if (typeof node?.getBounding === "function") {
      const b = node.getBounding();
      if (b && b.length >= 4 && Number.isFinite(b[2]) && b[2] > 0) {
        return [b[2], b[3]];
      }
    }
  } catch (_) {}
  const w = Number(node?.size?.[0]);
  const h = Number(node?.size?.[1]);
  return [
    Number.isFinite(w) && w > 0 ? w : fallbackW,
    Number.isFinite(h) && h > 0 ? h : fallbackH,
  ];
}

function removeAusBossWidget(node, widget) {
  if (!node || !widget) return;
  try {
    if (typeof node.removeWidget === "function") {
      node.removeWidget(widget);
    }
  } catch (_) {}
}

function mountAusBossDOMWidget(node, name, element, options = {}) {
  const existing = findWidget(node, name);
  if (existing) removeAusBossWidget(node, existing);
  const opts = { serialize: false, hideOnZoom: false, ...options };
  let domW = null;
  if (typeof node.addDOMWidget === "function") {
    domW = node.addDOMWidget(name, "custom", element, opts);
  } else if (typeof node.addCustomWidget === "function") {
    domW = node.addCustomWidget({
      name,
      type: "custom",
      element,
      serialize: false,
      options: opts,
      computeSize: (width) => [Math.max(320, width || 360), Number(opts.getMinHeight?.() || 220)],
      draw: () => {},
    });
  }
  if (domW) {
    domW.serialize = false;
    if (domW.options && typeof domW.options === "object") domW.options.serialize = false;
  }
  return domW;
}

function hideRealWidget(w) {
  if (!w) return;
  w._vfxHidden = true;
  w.hidden = true;
  w.computeSize = () => [0, -4];
  w.draw = () => {};
  if (w.inputEl) w.inputEl.style.display = "none";
  if (w.element) w.element.style.display = "none";
  if (w.options && typeof w.options === "object") w.options.hidden = true;
}

// Mirrors AusBoss's widgetTooltip(): pulls hover text from the hidden widget
// or the node's Python INPUT_TYPES definition so custom DOM controls show
// full hover documentation just like native widgets.
function widgetTooltip(node, name, widget = null) {
  const own = widget?.options?.tooltip ?? widget?.tooltip;
  if (typeof own === "string" && own) return own;
  const inputs = node?.constructor?.nodeData?.input;
  const spec = inputs?.required?.[name] ?? inputs?.optional?.[name];
  const text = Array.isArray(spec) ? spec[1]?.tooltip : undefined;
  return typeof text === "string" ? text : "";
}

function setWidgetValue(node, widget, val, notifyGraph = true) {
  if (!widget) return;
  const prev = widget.value;
  if (node) node._vfxInternalWidgetSet = true;
  try {
    let usedSetValue = false;
    if (typeof widget.setValue === "function") {
      try {
        widget.setValue(val, { e: null, node, canvas: app.canvas });
        usedSetValue = true;
      } catch (_) {
        try {
          widget.setValue(val);
          usedSetValue = true;
        } catch (_) {}
      }
    }
    if (!usedSetValue || widget.value !== val) {
      widget.value = val;
    }
    if (!usedSetValue && typeof widget.callback === "function") {
      try { widget.callback(val, app.canvas, node, [0, 0], null); } catch (_) {}
    }
    try { node?.onWidgetChanged?.(widget.name, val, prev, widget); } catch (_) {}
  } finally {
    if (node) node._vfxInternalWidgetSet = false;
  }
  if (notifyGraph) {
    try { node?.graph?.change?.(); } catch (_) {}
    try { app.graph?.change?.(); } catch (_) {}
  }
  try { node?.setDirtyCanvas?.(true, true); } catch (_) {}
  try { app.graph?.setDirtyCanvas?.(true, true); } catch (_) {}
}

function bindSubgraphWidgetSync(node, onExternalSync) {
  if (!node || typeof onExternalSync !== "function") return;
  for (const w of safeWidgets(node)) {
    if (!w || w.name === "ausboss_vfx_panel" || w._vfxN2SyncBound) continue;
    w._vfxN2SyncBound = true;
    const origCb = w.callback;
    w.callback = function (...args) {
      const r = typeof origCb === "function" ? origCb.apply(this, args) : undefined;
      if (!node._vfxInternalWidgetSet) {
        try { onExternalSync(); } catch (_) {}
      }
      return r;
    };
  }
}

// Mirrors AusBoss's resetUnknownValues(): when an older saved workflow loads
// into a newer node with appended inputs, ComfyUI can populate new widgets
// with "" or undefined. Reset any invalid value back to its safe default.
function sanitizeWidgets(node, fallbacks) {
  const widgets = safeWidgets(node);
  if (!widgets.length) return;
  for (const [name, fallback] of Object.entries(fallbacks)) {
    const w = findWidget(node, name);
    if (!w) continue;
    const vals = typeof w.options?.values === "function" ? w.options.values(w) : w.options?.values;
    if (Array.isArray(vals)) {
      if (!vals.includes(w.value)) setWidgetValue(node, w, fallback, false);
    } else if (typeof fallback === "boolean") {
      if (typeof w.value !== "boolean") setWidgetValue(node, w, fallback, false);
    } else if (typeof fallback === "number") {
      if (w.value === "" || w.value === null || w.value === undefined || !Number.isFinite(Number(w.value))) {
        setWidgetValue(node, w, fallback, false);
      }
    } else if (w.value === null || w.value === undefined) {
      setWidgetValue(node, w, fallback, false);
    }
  }
}

function clamp(v, min, max) {
  return Math.max(min, Math.min(max, v));
}

function parseIdSet(str) {
  const s = String(str ?? "").trim().toLowerCase();
  if (!s || s === "all" || s === "*") return new Set();
  const out = new Set();
  s.split(/[\s,;]+/).forEach((tok) => {
    const n = parseInt(tok, 10);
    if (Number.isFinite(n)) out.add(n);
  });
  return out;
}

function makeScrubSlider({
  label,
  min,
  max,
  hardMin = min,
  hardMax = max,
  step,
  isInt,
  formatVal,
  getVal,
  onChange,
  tooltip = "",
}) {
  const wrap = document.createElement("div");
  wrap.className = "vfx-ab-scrub";
  const rangeHint =
    hardMax > max || hardMin < min
      ? `Drag to scrub (${min}–${max}, Shift = fine). Double-click anywhere on the bar to type a custom value (${hardMin}–${hardMax}).`
      : `Drag to scrub (${min}–${max}, Shift = fine). Double-click anywhere on the bar to type an exact value.`;
  wrap.title = tooltip ? `${tooltip}\n\n${rangeHint}` : rangeHint;

  const fill = document.createElement("div");
  fill.className = "vfx-ab-scrub-fill";
  const edge = document.createElement("div");
  edge.className = "vfx-ab-scrub-edge";
  const txt = document.createElement("span");
  txt.className = "vfx-ab-scrub-txt";
  txt.textContent = label;
  const num = document.createElement("span");
  num.className = "vfx-ab-scrub-num";
  num.title = rangeHint;

  wrap.append(fill, edge, txt, num);

  let editing = false;

  const render = (v) => {
    const val = Number.isFinite(Number(v)) ? Number(v) : min;
    const pct = clamp(((val - min) / Math.max(1e-6, max - min)) * 100, 0, 100);
    fill.style.width = `${pct}%`;
    edge.style.left = `calc(${pct}% - 2px)`;
    edge.style.display = pct > 1 ? "block" : "none";
    const isZeroOff = hardMin === 0 && val <= 1e-6;
    wrap.classList.toggle("over-range", !isZeroOff && (val > max + 1e-6 || val < min - 1e-6));
    if (!editing) {
      num.textContent = formatVal(val);
    }
  };

  const applyClientX = (clientX, shiftKey, startX, startVal) => {
    let raw;
    if (shiftKey) {
      const steps = Math.round((clientX - startX) / 6);
      raw = startVal + steps * step;
      raw = clamp(raw, hardMin, hardMax);
    } else {
      const rect = wrap.getBoundingClientRect();
      const t = clamp((clientX - rect.left) / Math.max(1, rect.width), 0, 1);
      raw = min + t * (max - min);
      raw = Math.round(raw / step) * step;
      raw = clamp(raw, min, max);
    }
    raw = isInt ? Math.round(raw) : Number(raw.toFixed(2));
    onChange(raw);
    render(raw);
  };

  const openEditor = () => {
    if (editing) return;
    editing = true;
    wrap.classList.add("editing");
    const cur = getVal();
    const inp = document.createElement("input");
    inp.type = "text";
    inp.inputMode = "decimal";
    inp.value = isInt ? String(Math.round(cur)) : String(Number(cur).toFixed(2));
    inp.className = "vfx-ab-num-input";
    inp.title = `Type any value between ${hardMin} and ${hardMax}, then press Enter`;
    num.replaceWith(inp);
    inp.focus();
    inp.select();

    let finished = false;
    const close = (save) => {
      if (finished) return;
      finished = true;
      editing = false;
      wrap.classList.remove("editing");
      if (save) {
        const cleaned = String(inp.value ?? "").replace(/[×x%fpx\s]/gi, "");
        let parsed = isInt ? parseInt(cleaned, 10) : parseFloat(cleaned);
        if (Number.isFinite(parsed)) {
          parsed = clamp(isInt ? Math.round(parsed) : Number(parsed.toFixed(2)), hardMin, hardMax);
          onChange(parsed);
        }
      }
      inp.replaceWith(num);
      render(getVal());
    };

    inp.addEventListener("pointerdown", (pe) => pe.stopPropagation());
    inp.addEventListener("mousedown", (me) => me.stopPropagation());
    inp.addEventListener("dblclick", (de) => de.stopPropagation());
    inp.addEventListener("blur", () => close(true));
    inp.addEventListener("keydown", (ke) => {
      ke.stopPropagation();
      if (ke.key === "Enter") {
        ke.preventDefault();
        close(true);
      } else if (ke.key === "Escape") {
        ke.preventDefault();
        close(false);
      }
    });
  };

  // Use a 3px dead-zone (AusBoss scrub_input pattern) so clicking or
  // double-clicking anywhere on the bar never nudges the value or blocks dblclick.
  let pointerId = null;
  let startX = 0;
  let startVal = 0;
  let dragged = false;

  wrap.addEventListener("pointerdown", (e) => {
    if (editing || e.button !== 0) return;
    e.stopPropagation();
    pointerId = e.pointerId;
    startX = e.clientX;
    startVal = getVal();
    dragged = false;
  });

  wrap.addEventListener("pointermove", (e) => {
    if (editing || pointerId === null || e.pointerId !== pointerId) return;
    if (!dragged) {
      if (Math.abs(e.clientX - startX) <= SCRUB_DEAD_ZONE) return;
      dragged = true;
      try {
        wrap.setPointerCapture(e.pointerId);
      } catch {}
    }
    e.stopPropagation();
    applyClientX(e.clientX, e.shiftKey, startX, startVal);
  });

  const endDrag = (e) => {
    if (pointerId === null || e.pointerId !== pointerId) return;
    if (dragged) {
      try {
        wrap.releasePointerCapture(e.pointerId);
      } catch {}
    }
    pointerId = null;
    dragged = false;
  };
  wrap.addEventListener("pointerup", endDrag);
  wrap.addEventListener("pointercancel", endDrag);

  wrap.addEventListener("dblclick", (e) => {
    e.stopPropagation();
    e.preventDefault();
    pointerId = null;
    dragged = false;
    openEditor();
  });

  return { el: wrap, render };
}

function makeToggleChip(label, onToggle, tooltip = "") {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "vfx-ab-chip";
  b.innerHTML = `<span class="dot"></span><span>${label}</span>`;
  if (tooltip) b.title = tooltip;
  b.addEventListener("pointerdown", (e) => e.stopPropagation());
  b.onclick = (e) => {
    e.stopPropagation();
    onToggle();
  };
  return b;
}

function buildSilhouetteSVG() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 58 52");
  svg.setAttribute("width", "58");
  svg.setAttribute("height", "52");

  const floor = document.createElementNS(ns, "line");
  floor.setAttribute("x1", "6");
  floor.setAttribute("y1", "46");
  floor.setAttribute("x2", "52");
  floor.setAttribute("y2", "46");
  floor.setAttribute("stroke", "#42222b");
  floor.setAttribute("stroke-width", "1.5");
  floor.setAttribute("stroke-dasharray", "3 2");
  svg.appendChild(floor);

  const stickGroup = (stroke, opacity) => {
    const g = document.createElementNS(ns, "g");
    g.setAttribute("stroke", stroke);
    g.setAttribute("fill", "none");
    g.setAttribute("stroke-width", "2");
    g.setAttribute("stroke-linecap", "round");
    g.setAttribute("opacity", String(opacity));
    const head = document.createElementNS(ns, "circle");
    head.setAttribute("cx", "29");
    head.setAttribute("cy", "20");
    head.setAttribute("r", "3.2");
    g.appendChild(head);
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M29 23.5 L29 35 M22.5 27 L35.5 27 M29 35 L24.5 45.5 M29 35 L33.5 45.5");
    g.appendChild(path);
    return g;
  };

  const ghost = stickGroup("#42222b", 0.55);
  const live = stickGroup("#d97b8b", 1.0);
  svg.append(ghost, live);

  const updateScale = (s) => {
    // 0.0 = passthrough (no scaling -> show exact 1.00x silhouette)
    const num = Number(s);
    const eff = !Number.isFinite(num) || num <= 0.001 ? 1.0 : num;
    const vis = clamp(eff, 0.45, 1.55);
    const tx = 29 * (1 - vis);
    const ty = 46 * (1 - vis);
    live.setAttribute("transform", `translate(${tx.toFixed(2)}, ${ty.toFixed(2)}) scale(${vis.toFixed(3)})`);
    live.setAttribute("stroke", eff > 1.605 ? "#fde047" : "#d97b8b");
  };

  return { svg, updateScale };
}

function attachAusBossTheme(nodeType, buildPanelFn, defaultSize) {
  const origOnNodeCreated = nodeType.prototype.onNodeCreated;
  nodeType.prototype.onNodeCreated = function () {
    const res = origOnNodeCreated?.apply(this, arguments);
    ensureStyles();
    this.color = "#261419";
    this.bgcolor = "#100f11";

    const { root, syncUI, minHeight } = buildPanelFn(this);
    this._vfxSyncUI = syncUI;

    const domW = mountAusBossDOMWidget(this, "ausboss_vfx_panel", root, {
      getMinHeight: () => minHeight,
    });
    this._vfxDomW = domW;
    bindSubgraphWidgetSync(this, () => {
      this._vfxSyncUI?.();
      this._vfxAutoResize?.update(false);
    });

    // Live DOM-measured interactive auto-resize (zero wasted space in LiteGraph & Nodes 2.0)
    const minW = Math.max(320, Number(defaultSize?.[0] || 360));
    let lastAutoH = 0;
    let autoRaf = 0;
    let settleT1 = 0;
    let settleT2 = 0;
    const syncDomHeight = (force = false) => {
      if (!root || !root.isConnected) return;
      const measured = Math.ceil(root.offsetHeight || root.scrollHeight || 0);
      if (measured < 60) return;
      if (!force && Math.abs(measured - lastAutoH) <= 1) return;
      lastAutoH = measured;
      const domH = measured + 4;
      const [boundW] = getNodeBoundingSize(this, minW, domH + 54);
      const curW = Math.max(boundW, minW);
      if (domW) {
        domW.computeSize = (width) => [Math.max(minW, width || curW), domH];
        if (domW.options && typeof domW.options === "object") {
          domW.options.getMinHeight = () => domH;
          domW.options.getHeight = () => domH;
          domW.options.getMaxHeight = () => domH;
        }
        domW.computedHeight = domH;
      }
      const visIn = Array.isArray(this.inputs) ? this.inputs.filter((inp) => inp && !inp.widget).length : 0;
      const visOut = Array.isArray(this.outputs) ? this.outputs.length : 0;
      const visSlots = Math.max(visIn, visOut, 1);
      const slotStart = Number(this.constructor?.slot_start_y || 0);
      const exactH = slotStart + visSlots * 20 + domH + 18;
      let targetH = exactH;
      try {
        if (typeof this.computeSize === "function") {
          const cs = this.computeSize([curW, 0]);
          if (Array.isArray(cs) && Number.isFinite(cs[1]) && cs[1] >= exactH - 12 && cs[1] <= exactH + 24) {
            targetH = Math.ceil(cs[1]);
          }
        }
      } catch (_) {}
      const curH = Number(this.size?.[1]) || 0;
      if (force || Math.abs(curH - targetH) > 2) {
        this.setSize([curW, targetH]);
        this.setDirtyCanvas?.(true, true);
        app.graph?.setDirtyCanvas?.(true, true);
        app.canvas?.setDirty?.(true, true);
      }
    };
    const scheduleAutoH = (force = false) => {
      if (autoRaf) cancelAnimationFrame(autoRaf);
      autoRaf = requestAnimationFrame(() => { autoRaf = 0; syncDomHeight(force); });
    };
    const ro = new ResizeObserver(() => scheduleAutoH(false));
    ro.observe(root);
    this._vfxAutoResize = {
      update: scheduleAutoH,
      disconnect: () => {
        if (autoRaf) cancelAnimationFrame(autoRaf);
        if (settleT1) clearTimeout(settleT1);
        if (settleT2) clearTimeout(settleT2);
        ro.disconnect();
      },
    };

    syncUI();
    syncWiredOutputsWidget(this);
    scheduleAutoH(true);
    settleT1 = setTimeout(() => scheduleAutoH(true), 60);
    settleT2 = setTimeout(() => scheduleAutoH(true), 220);
    return res;
  };

function computeActiveWiredOutputs(node) {
  const outs = node?.outputs;
  const graph = node?.graph || app?.graph;
  if (!Array.isArray(outs) || !outs.length || !graph) return "";
  const linksMap = graph.links || {};
  const allNodes = graph._nodes || graph.nodes || [];
  const getLink = (lid) => {
    if (lid === null || lid === undefined) return null;
    if (typeof linksMap.get === "function") return linksMap.get(lid) || null;
    return linksMap[lid] || linksMap[String(lid)] || null;
  };
  const getNodeById = (nid) => {
    if (typeof graph.getNodeById === "function") return graph.getNodeById(nid);
    return allNodes.find((n) => String(n?.id) === String(nid)) || null;
  };
  const hasActiveConsumerFromNode = (startNode, visited) => {
    if (!startNode) return false;
    const key = String(startNode.id);
    if (visited.has(key)) return false;
    visited.add(key);
    if (startNode.mode === 2) return false;
    const nType = String(startNode.type || startNode.comfyClass || "");
    if (nType === "SetNode") {
      const varName = String(startNode.widgets?.[0]?.value ?? startNode.widgets_values?.[0] ?? "");
      if (!varName) return true;
      for (const cand of allNodes) {
        if (!cand || cand.mode === 2) continue;
        const cType = String(cand.type || cand.comfyClass || "");
        if (cType !== "GetNode") continue;
        const cVar = String(cand.widgets?.[0]?.value ?? cand.widgets_values?.[0] ?? "");
        if (cVar !== varName) continue;
        if (hasActiveConsumerFromOutputs(cand, visited)) return true;
      }
      return false;
    }
    if (nType === "Reroute" || nType === "RerouteNode" || startNode.mode === 4) {
      return hasActiveConsumerFromOutputs(startNode, visited);
    }
    return true;
  };
  const hasActiveConsumerFromOutputs = (srcNode, visited) => {
    const srcOuts = srcNode?.outputs;
    if (!Array.isArray(srcOuts)) return false;
    for (const o of srcOuts) {
      const oLinks = o?.links;
      if (!Array.isArray(oLinks) || !oLinks.length) continue;
      for (const lid of oLinks) {
        const lk = getLink(lid);
        if (!lk) continue;
        if (hasActiveConsumerFromNode(getNodeById(lk.target_id), visited)) return true;
      }
    }
    return false;
  };
  const activeSlots = [];
  for (let slotIdx = 0; slotIdx < outs.length; slotIdx++) {
    const oLinks = outs[slotIdx]?.links;
    if (!Array.isArray(oLinks) || !oLinks.length) continue;
    const visited = new Set([String(node.id)]);
    for (const lid of oLinks) {
      const lk = getLink(lid);
      if (!lk) continue;
      if (hasActiveConsumerFromNode(getNodeById(lk.target_id), visited)) {
        activeSlots.push(slotIdx);
        break;
      }
    }
  }
  return activeSlots.length ? activeSlots.join(",") : "none";
}

function syncWiredOutputsWidget(node) {
  const w = findWidget(node, "wired_outputs");
  if (!w) return;
  hideRealWidget(w);
  const next = computeActiveWiredOutputs(node);
  if (typeof next === "string" && w.value !== next) {
    setWidgetValue(node, w, next, false);
  }
}

const origOnConfigure = nodeType.prototype.onConfigure;
  nodeType.prototype.onConfigure = function () {
    const res = origOnConfigure?.apply(this, arguments);
    this.color = "#261419";
    this.bgcolor = "#100f11";
    bindSubgraphWidgetSync(this, () => {
      this._vfxSyncUI?.();
      this._vfxAutoResize?.update(false);
    });
    this._vfxSyncUI?.();
    syncWiredOutputsWidget(this);
    this._vfxAutoResize?.update(true);
    return res;
  };

  const origOnConnectionsChange = nodeType.prototype.onConnectionsChange;
  nodeType.prototype.onConnectionsChange = function () {
    const res = origOnConnectionsChange?.apply(this, arguments);
    syncWiredOutputsWidget(this);
    this._vfxAutoResize?.update(false);
    return res;
  };

  const origOnRemoved = nodeType.prototype.onRemoved;
  nodeType.prototype.onRemoved = function () {
    this._vfxAutoResize?.disconnect?.();
    return origOnRemoved ? origOnRemoved.apply(this, arguments) : undefined;
  };
}

// ---------------------------------------------------------------------------
// Node 1 UI: PoseTrackAssignIDs
// ---------------------------------------------------------------------------
function buildTrackerPanel(node) {
  const getW = (name) => findWidget(node, name);
  const wLost = getW("max_lost_frames");
  const wMin = getW("min_track_frames");
  const wThresh = getW("match_threshold");
  const wSort = getW("sort_ids_by");
  const wReID = getW("use_color_reid");
  [wLost, wMin, wThresh, wSort, wReID].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  const card1 = document.createElement("div");
  card1.className = "vfx-ab-card";
  const lbl1 = document.createElement("span");
  lbl1.className = "vfx-ab-label";
  lbl1.textContent = "Multi-Person Tracking";
  lbl1.title = "Controls track occlusion patience, flicker filtering, and frame-to-frame matching strictness.";

  const g2 = document.createElement("div");
  g2.className = "vfx-ab-grid2";
  const sLost = makeScrubSlider({
    label: "Lost",
    min: 0,
    max: 90,
    hardMin: 0,
    hardMax: 300,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wLost?.value ?? 15),
    onChange: (v) => setWidgetValue(node, wLost, v),
    tooltip: widgetTooltip(node, "max_lost_frames", wLost),
  });
  const sMin = makeScrubSlider({
    label: "Min",
    min: 1,
    max: 60,
    hardMin: 1,
    hardMax: 120,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wMin?.value ?? 3),
    onChange: (v) => setWidgetValue(node, wMin, v),
    tooltip: widgetTooltip(node, "min_track_frames", wMin),
  });
  g2.append(sLost.el, sMin.el);

  const sThresh = makeScrubSlider({
    label: "Match Gate",
    min: 0.2,
    max: 0.95,
    step: 0.05,
    isInt: false,
    formatVal: (v) => Number(v).toFixed(2),
    getVal: () => Number(wThresh?.value ?? 0.65),
    onChange: (v) => setWidgetValue(node, wThresh, v),
    tooltip: widgetTooltip(node, "match_threshold", wThresh),
  });
  card1.append(lbl1, g2, sThresh.el);

  const card2 = document.createElement("div");
  card2.className = "vfx-ab-card";
  const lbl2 = document.createElement("span");
  lbl2.className = "vfx-ab-label";
  lbl2.textContent = "ID Ordering & Appearance Re-ID";
  lbl2.title = widgetTooltip(node, "sort_ids_by", wSort);

  const sortRow = document.createElement("div");
  sortRow.className = "vfx-ab-pills";
  const sortOpts = [
    {
      val: "largest_first",
      label: "Largest",
      tip: "Numbers the tallest average skeleton as ID 0 — best when your main hero actor is closest to camera.",
    },
    {
      val: "left_to_right",
      label: "Left → Right",
      tip: "Numbers tracked people from left edge to right edge across the frame (ID 0 leftmost).",
    },
    {
      val: "longest_first",
      label: "Longest",
      tip: "Numbers the person visible for the most frames as ID 0 — best when foreground extras walk briefly past.",
    },
  ];
  const sortBtns = sortOpts.map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSort, opt.val);
      syncUI();
    };
    sortRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const reidChip = makeToggleChip(
    "Torso Color Re-ID (Uses Images)",
    () => {
      setWidgetValue(node, wReID, !Boolean(wReID?.value));
      syncUI();
    },
    widgetTooltip(node, "use_color_reid", wReID)
  );

  card2.append(lbl2, sortRow, reidChip);
  root.append(card1, card2);

  const TRACKER_DEFAULTS = {
    max_lost_frames: 15,
    min_track_frames: 3,
    match_threshold: 0.65,
    sort_ids_by: "largest_first",
    use_color_reid: true,
  };

  const syncUI = () => {
    sanitizeWidgets(node, TRACKER_DEFAULTS);
    sLost.render(Number(wLost?.value ?? 15));
    sMin.render(Number(wMin?.value ?? 3));
    sThresh.render(Number(wThresh?.value ?? 0.65));
    const sv = String(wSort?.value ?? "largest_first");
    sortBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sv === val));
    reidChip.classList.toggle("on", Boolean(wReID?.value));
  };

  return { root, syncUI, minHeight: 196 };
}

// ---------------------------------------------------------------------------
// Node 2 UI: PoseTrackPreview
// ---------------------------------------------------------------------------
function buildPreviewPanel(node) {
  const getW = (name) => findWidget(node, name);
  const wOp = getW("opacity");
  const wSkel = getW("show_skeleton");
  const wBox = getW("show_bbox");
  const wLbl = getW("show_id_label");
  const wHl = getW("highlight_indices");
  [wOp, wSkel, wBox, wLbl, wHl].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  const card1 = document.createElement("div");
  card1.className = "vfx-ab-card";
  const lbl1 = document.createElement("span");
  lbl1.className = "vfx-ab-label";
  lbl1.textContent = "Track Overlay Display";
  lbl1.title = "Controls how color-coded track skeletons, boxes, and ID badges blend over your preview frames.";

  const sOp = makeScrubSlider({
    label: "Opacity",
    min: 0.1,
    max: 1.0,
    step: 0.05,
    isInt: false,
    formatVal: (v) => `${Math.round(Number(v) * 100)}%`,
    getVal: () => Number(wOp?.value ?? 0.75),
    onChange: (v) => setWidgetValue(node, wOp, v),
    tooltip: widgetTooltip(node, "opacity", wOp),
  });

  const chipRow = document.createElement("div");
  chipRow.className = "vfx-ab-pills";
  const cSkel = makeToggleChip(
    "Skeleton",
    () => {
      setWidgetValue(node, wSkel, !Boolean(wSkel?.value));
      syncUI();
    },
    widgetTooltip(node, "show_skeleton", wSkel)
  );
  const cBox = makeToggleChip(
    "BBox",
    () => {
      setWidgetValue(node, wBox, !Boolean(wBox?.value));
      syncUI();
    },
    widgetTooltip(node, "show_bbox", wBox)
  );
  const cLbl = makeToggleChip(
    "ID Tags",
    () => {
      setWidgetValue(node, wLbl, !Boolean(wLbl?.value));
      syncUI();
    },
    widgetTooltip(node, "show_id_label", wLbl)
  );
  chipRow.append(cSkel, cBox, cLbl);
  card1.append(lbl1, sOp.el, chipRow);

  const card2 = document.createElement("div");
  card2.className = "vfx-ab-card";
  const row2 = document.createElement("div");
  row2.className = "vfx-ab-row";
  const lbl2 = document.createElement("span");
  lbl2.className = "vfx-ab-label";
  lbl2.textContent = "Highlight Track ID";
  lbl2.title = widgetTooltip(node, "highlight_indices", wHl);

  const hlInput = document.createElement("input");
  hlInput.type = "text";
  hlInput.placeholder = "All";
  hlInput.className = "vfx-ab-text-input";
  hlInput.title = widgetTooltip(node, "highlight_indices", wHl);
  hlInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  hlInput.addEventListener("keydown", (e) => e.stopPropagation());
  hlInput.addEventListener("input", () => {
    setWidgetValue(node, wHl, hlInput.value);
    syncPills();
  });
  row2.append(lbl2, hlInput);

  const idRow = document.createElement("div");
  idRow.className = "vfx-ab-pills";
  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = "vfx-ab-id-pill";
  allBtn.textContent = "All";
  allBtn.title = "Show every tracked person at full brightness.";
  allBtn.addEventListener("pointerdown", (e) => e.stopPropagation());
  allBtn.onclick = (e) => {
    e.stopPropagation();
    setWidgetValue(node, wHl, "");
    syncUI();
  };
  idRow.appendChild(allBtn);

  const idBtns = TRACK_COLORS.slice(0, 4).map((tc) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-id-pill";
    b.innerHTML = `<span class="swatch" style="background:${tc.hex}"></span><span>${tc.id}</span>`;
    b.title = `Highlight Track ID ${tc.id} (${tc.name}) and dim all other people to 30% in the preview.`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wHl, String(tc.id));
      syncUI();
    };
    idRow.appendChild(b);
    return { ...tc, btn: b };
  });

  card2.append(row2, idRow);
  root.append(card1, card2);

  const syncPills = () => {
    const raw = String(wHl?.value ?? "").trim();
    const set = parseIdSet(raw);
    allBtn.classList.toggle("active", !raw);
    allBtn.style.borderColor = !raw ? "#b85364" : "#291c20";
    idBtns.forEach(({ id, hex, btn }) => {
      const on = set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#291c20";
    });
  };

  const PREVIEW_DEFAULTS = {
    opacity: 0.75,
    show_skeleton: true,
    show_bbox: true,
    show_id_label: true,
    highlight_indices: "",
  };

  const syncUI = () => {
    sanitizeWidgets(node, PREVIEW_DEFAULTS);
    sOp.render(Number(wOp?.value ?? 0.75));
    cSkel.classList.toggle("on", Boolean(wSkel?.value));
    cBox.classList.toggle("on", Boolean(wBox?.value));
    cLbl.classList.toggle("on", Boolean(wLbl?.value));
    hlInput.value = String(wHl?.value ?? "");
    syncPills();
  };

  return { root, syncUI, minHeight: 174 };
}

// ---------------------------------------------------------------------------
// Node 3 UI: FootAnchoredPoseAndMaskScale
// ---------------------------------------------------------------------------
function buildScalerPanel(node) {
  const getW = (name) => findWidget(node, name);
  const wSelMode = getW("selection_mode");
  const wIndices = getW("person_indices");
  const wOthers = getW("other_people");
  const wScale = getW("scale_factor");
  const wAnchor = getW("anchor_mode");
  const wSmooth = getW("temporal_smooth_radius");
  const wDilate = getW("mask_dilate_px");
  const wBody = getW("draw_body");
  const wHand = getW("draw_hand");
  const wFace = getW("draw_face");
  const wMaskAnchor = getW("mask_anchor");
  const wMaskMode = getW("mask_mode");

  [wSelMode, wIndices, wOthers, wScale, wAnchor, wSmooth, wDilate, wBody, wHand, wFace, wMaskAnchor, wMaskMode].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  // --- CARD 1: Track ID Selection & Crowd Isolation ---
  const selCard = document.createElement("div");
  selCard.className = "vfx-ab-card";

  const selHead = document.createElement("div");
  selHead.className = "vfx-ab-row";
  const selLbl = document.createElement("span");
  selLbl.className = "vfx-ab-label";
  selLbl.textContent = "Target Person Selection";
  selLbl.title = widgetTooltip(node, "selection_mode", wSelMode);

  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.title = widgetTooltip(node, "person_indices", wIndices);
  idxInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  idxInput.addEventListener("keydown", (e) => e.stopPropagation());
  idxInput.addEventListener("input", () => {
    setWidgetValue(node, wIndices, idxInput.value);
    syncIdPills();
  });
  selHead.append(selLbl, idxInput);

  const modeRow = document.createElement("div");
  modeRow.className = "vfx-ab-pills";
  const modeBtns = [
    {
      val: "track_id",
      label: "Track ID",
      tip: "Scales only the person ID(s) selected below (e.g. ID 0, ID 1, or type '0, 1' / 'all'). Most reliable after checking Pose Track Preview.",
    },
    {
      val: "auto_mask",
      label: "Auto Mask Vote",
      tip: "Runs a clip-wide majority vote against target_mask (3x torso-weighted overlap + bbox IoU) to automatically pick the matching tracked person.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, opt.val);
      syncUI();
    };
    modeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const idRow = document.createElement("div");
  idRow.className = "vfx-ab-pills";
  const idBtns = TRACK_COLORS.slice(0, 5).map((tc) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-id-pill";
    b.innerHTML = `<span class="swatch" style="background:${tc.hex}"></span><span>ID ${tc.id}</span>`;
    b.title = `Select Track ID ${tc.id} (${tc.name}) as the target to scale. Match the color badge shown in Pose Track Preview.`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, "track_id");
      setWidgetValue(node, wIndices, String(tc.id));
      syncUI();
    };
    idRow.appendChild(b);
    return { ...tc, btn: b };
  });

  const otherRow = document.createElement("div");
  otherRow.className = "vfx-ab-pills";
  const otherBtns = [
    {
      val: "only_target",
      label: "Only Target (Clean)",
      tip: "Drops every non-target person from scaled_pose_image so MiniMax / ControlNet sees only your chosen character's clean skeleton.",
    },
    {
      val: "keep_unscaled",
      label: "Keep Others 1.00×",
      tip: "Keeps all non-target people rendered at 1.00× original size while scaling only your selected target ID — useful on tight two-shots.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wOthers, opt.val);
      syncUI();
    };
    otherRow.appendChild(b);
    return { ...opt, btn: b };
  });

  selCard.append(selHead, modeRow, idRow, otherRow);

  // --- CARD 2: Height & Scale Hero Card ---
  const scaleCard = document.createElement("div");
  scaleCard.className = "vfx-ab-card";

  const heroTop = document.createElement("div");
  heroTop.className = "vfx-ab-hero-top";
  const heroLeft = document.createElement("div");
  heroLeft.className = "vfx-ab-hero-left";

  const scaleHeader = document.createElement("div");
  scaleHeader.className = "vfx-ab-row";
  const scaleLbl = document.createElement("span");
  scaleLbl.className = "vfx-ab-label";
  scaleLbl.textContent = "Height & Scale";
  scaleLbl.title = widgetTooltip(node, "scale_factor", wScale);
  const pctBadge = document.createElement("span");
  pctBadge.className = "vfx-ab-badge";
  pctBadge.title = "Height change relative to 1.00× original plate. Double-click the Scale bar to enter any custom multiplier up to 5.00×.";
  scaleHeader.append(scaleLbl, pctBadge);

  const scaleSlider = makeScrubSlider({
    label: "Scale",
    min: 0.7,
    max: 1.6,
    hardMin: 0.0,
    hardMax: 5.0,
    step: 0.01,
    isInt: false,
    formatVal: (v) => (Number(v) <= 0.001 ? "0 (Off)" : `${Number(v).toFixed(2)}×`),
    getVal: () => Number(wScale?.value ?? 1.15),
    onChange: (v) => {
      setWidgetValue(node, wScale, v);
      syncUI();
    },
    tooltip: widgetTooltip(node, "scale_factor", wScale),
  });
  heroLeft.append(scaleHeader, scaleSlider.el);

  const svgBox = document.createElement("div");
  svgBox.className = "vfx-ab-svg-box";
  svgBox.title =
    "Live foot-anchored height preview: dashed line = planted ground plane, grey = 1.00× original, teal/gold = scaled skeleton.";
  const { svg, updateScale } = buildSilhouetteSVG();
  svgBox.appendChild(svg);
  heroTop.append(heroLeft, svgBox);

  const presetRow = document.createElement("div");
  presetRow.className = "vfx-ab-pills";
  const presetBtns = [
    { val: 1.0, label: "1.00×", tip: "1.00× original height (no scaling — still isolates target person from crowds)." },
    { val: 1.1, label: "1.10×", tip: "1.10× (+10% taller, anchored at the planted foot)." },
    { val: 1.15, label: "1.15×", tip: "1.15× (+15% taller, anchored at the planted foot)." },
    { val: 1.2, label: "1.20×", tip: "1.20× (+20% taller, anchored at the planted foot). Double-click the Scale bar above to type higher values (up to 5.00×)." },
  ].map((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = p.label;
    b.title = p.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wScale, p.val);
      syncUI();
    };
    presetRow.appendChild(b);
    return { ...p, btn: b };
  });

  scaleCard.append(heroTop, presetRow);

  // --- CARD 3: Ground Anchor, Stabilization & Skeleton Channels ---
  const tuneCard = document.createElement("div");
  tuneCard.className = "vfx-ab-card";

  const tuneLbl = document.createElement("span");
  tuneLbl.className = "vfx-ab-label";
  tuneLbl.textContent = "Anchor, Mask & Skeleton";
  tuneLbl.title = widgetTooltip(node, "anchor_mode", wAnchor);

  const anchorRow = document.createElement("div");
  anchorRow.className = "vfx-ab-pills";
  const anchorBtns = [
    {
      val: "planted_ankle",
      label: "Planted Ankle",
      tip: "Anchors scaling to midpoint X and lowest ankle Y (max of left/right ankle) so feet stay planted with zero walking bounce.",
    },
    {
      val: "mask_bottom",
      label: "Mask Bottom",
      tip: "Anchors scaling to the bottom-center pixel of target_mask — best when ankles are hidden behind smoke, grass, or props.",
    },
    {
      val: "virtual_torso_waist_up",
      label: "Waist-Up",
      tip: "Projects a virtual ground plane below the hips using torso length (1.85× neck-to-hip) — best for waist-up or medium shots with legs out of frame.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wAnchor, opt.val);
      syncUI();
    };
    anchorRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const grid2 = document.createElement("div");
  grid2.className = "vfx-ab-grid2";
  const smoothSlider = makeScrubSlider({
    label: "Smooth",
    min: 0,
    max: 12,
    hardMin: 0,
    hardMax: 24,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wSmooth?.value ?? 2),
    onChange: (v) => setWidgetValue(node, wSmooth, v),
    tooltip: widgetTooltip(node, "temporal_smooth_radius", wSmooth),
  });
  const dilateSlider = makeScrubSlider({
    label: "Dilate",
    min: 0,
    max: 128,
    hardMin: 0,
    hardMax: 256,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wDilate?.value ?? 8),
    onChange: (v) => setWidgetValue(node, wDilate, v),
    tooltip: widgetTooltip(node, "mask_dilate_px", wDilate),
  });
  grid2.append(smoothSlider.el, dilateSlider.el);

  const chipRow = document.createElement("div");
  chipRow.className = "vfx-ab-pills";
  const cBody = makeToggleChip(
    "Body",
    () => {
      setWidgetValue(node, wBody, !Boolean(wBody?.value));
      syncUI();
    },
    widgetTooltip(node, "draw_body", wBody)
  );
  const cHand = makeToggleChip(
    "Hands",
    () => {
      setWidgetValue(node, wHand, !Boolean(wHand?.value));
      syncUI();
    },
    widgetTooltip(node, "draw_hand", wHand)
  );
  const cFace = makeToggleChip(
    "Face",
    () => {
      setWidgetValue(node, wFace, !Boolean(wFace?.value));
      syncUI();
    },
    widgetTooltip(node, "draw_face", wFace)
  );
  chipRow.append(cBody, cHand, cFace);

  tuneCard.append(tuneLbl, anchorRow, grid2, chipRow);

  // --- CARD 4: Mask Positioning & Output Mode ---
  const maskCard = document.createElement("div");
  maskCard.className = "vfx-ab-card";

  const maskLbl = document.createElement("span");
  maskLbl.className = "vfx-ab-label";
  maskLbl.textContent = "Mask Positioning & Output";
  maskLbl.title = widgetTooltip(node, "mask_anchor", wMaskAnchor);

  const maskAnchorRow = document.createElement("div");
  maskAnchorRow.className = "vfx-ab-pills";
  const maskAnchorBtns = [
    {
      val: "mask_center",
      label: "Mask Center",
      tip: "Scales target_mask in-place around its own center of mass — sticks 100% onto the exact face, torso, or body part it was taken from.",
    },
    {
      val: "mask_bottom",
      label: "Mask Bottom",
      tip: "Pins the exact bottom edge of target_mask (feet or waist) and grows straight upward with zero drift.",
    },
    {
      val: "pose_anchor",
      label: "Pose Anchor",
      tip: "Warps target_mask around the skeleton's ground anchor so the mask moves upward 1:1 with the scaled skeleton's taller head/shoulders.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wMaskAnchor, opt.val);
      syncUI();
    };
    maskAnchorRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const maskModeRow = document.createElement("div");
  maskModeRow.className = "vfx-ab-pills";
  const maskModeBtns = [
    {
      val: "replace_scaled",
      label: "Replace (Scaled Only)",
      tip: "Replaces the input mask cleanly with ONLY the scaled output mask — no original input mask ghost or double overlap.",
    },
    {
      val: "union_regen",
      label: "Union (Orig + Scaled)",
      tip: "Combines Original U Scaled into one regeneration mask (useful when shrinking <1.00× and repainting exposed pixels).",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wMaskMode, opt.val);
      syncUI();
    };
    maskModeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  maskCard.append(maskLbl, maskAnchorRow, maskModeRow);
  root.append(selCard, scaleCard, tuneCard, maskCard);

  const syncIdPills = () => {
    const isTrack = String(wSelMode?.value ?? "track_id") === "track_id";
    idRow.classList.toggle("vfx-ab-dim", !isTrack);
    idxInput.classList.toggle("vfx-ab-dim", !isTrack);
    const set = parseIdSet(wIndices?.value);
    idBtns.forEach(({ id, hex, btn }) => {
      const on = isTrack && set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#291c20";
    });
  };

  const SCALER_DEFAULTS = {
    selection_mode: "track_id",
    person_indices: "0",
    other_people: "only_target",
    scale_factor: 1.15,
    anchor_mode: "planted_ankle",
    temporal_smooth_radius: 2,
    mask_dilate_px: 8,
    draw_body: true,
    draw_hand: true,
    draw_face: true,
    mask_anchor: "mask_center",
    mask_mode: "replace_scaled",
  };

  const syncUI = () => {
    sanitizeWidgets(node, SCALER_DEFAULTS);
    const sm = String(wSelMode?.value || "track_id");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sm === val));
    idxInput.value = String(wIndices?.value ?? "0");
    syncIdPills();

    const om = String(wOthers?.value ?? "only_target");
    otherBtns.forEach(({ val, btn }) => btn.classList.toggle("active", om === val));

    const s = Number(wScale?.value ?? 1.15);
    const isOff = s <= 0.001;
    const deltaPct = isOff ? 0 : Math.round((s - 1.0) * 100);
    pctBadge.textContent = isOff ? "No Scale" : `${deltaPct >= 0 ? "+" : ""}${deltaPct}%`;
    pctBadge.classList.toggle("custom-range", !isOff && (s > 1.605 || s < 0.695));
    scaleSlider.render(s);
    updateScale(s);
    presetBtns.forEach(({ val, btn }) => btn.classList.toggle("active", !isOff && Math.abs(s - val) < 0.005));

    const av = String(wAnchor?.value ?? "planted_ankle");
    anchorBtns.forEach(({ val, btn }) => btn.classList.toggle("active", av === val));

    smoothSlider.render(Number(wSmooth?.value ?? 2));
    dilateSlider.render(Number(wDilate?.value ?? 8));
    cBody.classList.toggle("on", Boolean(wBody?.value));
    cHand.classList.toggle("on", Boolean(wHand?.value));
    cFace.classList.toggle("on", Boolean(wFace?.value));

    const mav = String(wMaskAnchor?.value ?? "mask_center");
    maskAnchorBtns.forEach(({ val, btn }) => btn.classList.toggle("active", mav === val));
    const mmv = String(wMaskMode?.value ?? "replace_scaled");
    maskModeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", mmv === val));
  };

  return { root, syncUI, minHeight: 454 };
}

// ---------------------------------------------------------------------------
// Node 4 UI: AnatomicalLimbSplitMask (Elbow Angle-Bisector Splitter)
// ---------------------------------------------------------------------------
function makeElbowSvgPreview() {
  const box = document.createElement("div");
  box.className = "vfx-ab-svg-box";
  box.title = "Live preview of the elbow angle-bisector crease plane: Teal = Upper Arm, Amber = Forearm, Magenta = Cosine Overlap Feather Band.";
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 60 54");
  svg.setAttribute("width", "54");
  svg.setAttribute("height", "48");

  const mk = (tag, attrs) => {
    const el = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    return el;
  };

  // Bent arm: Shoulder(14,12) -> Elbow(26,38) -> Wrist(49,26)
  const upperBone = mk("line", { x1: 14, y1: 12, x2: 26, y2: 38, stroke: "#b85364", "stroke-width": 6, "stroke-linecap": "round", opacity: "0.75" });
  const foreBone = mk("line", { x1: 26, y1: 38, x2: 49, y2: 26, stroke: "#fb923c", "stroke-width": 5.2, "stroke-linecap": "round", opacity: "0.85" });
  const featherBand = mk("line", { x1: 18, y1: 45, x2: 34, y2: 31, stroke: "#e879f9", "stroke-width": 6, "stroke-linecap": "round", opacity: "0.35" });
  const creaseLine = mk("line", { x1: 16, y1: 47, x2: 36, y2: 29, stroke: "#f0abfc", "stroke-width": 1.4, "stroke-dasharray": "2 2" });
  const dotS = mk("circle", { cx: 14, cy: 12, r: 2.6, fill: "#d97b8b" });
  const dotE = mk("circle", { cx: 26, cy: 38, r: 3.1, fill: "#ffffff", stroke: "#e879f9", "stroke-width": 1.3 });
  const dotW = mk("circle", { cx: 49, cy: 26, r: 2.4, fill: "#fb923c" });

  svg.append(upperBone, foreBone, featherBand, creaseLine, dotS, dotW, dotE);
  box.appendChild(svg);

  const update = (featherPx, shiftPx) => {
    const bw = clamp(1.5 + (Number(featherPx) / 64) * 11, 1.5, 13);
    const sh = clamp(Number(shiftPx) / 24, -4, 4);
    // Crease normal roughly points (+0.84, -0.54) from elbow into forearm
    const dx = sh * 2.2;
    const dy = -sh * 1.4;
    featherBand.setAttribute("x1", (18 + dx).toFixed(1));
    featherBand.setAttribute("y1", (45 + dy).toFixed(1));
    featherBand.setAttribute("x2", (34 + dx).toFixed(1));
    featherBand.setAttribute("y2", (31 + dy).toFixed(1));
    featherBand.setAttribute("stroke-width", bw.toFixed(1));
    featherBand.setAttribute("opacity", Number(featherPx) > 0 ? "0.38" : "0.08");
    creaseLine.setAttribute("x1", (16 + dx).toFixed(1));
    creaseLine.setAttribute("y1", (47 + dy).toFixed(1));
    creaseLine.setAttribute("x2", (36 + dx).toFixed(1));
    creaseLine.setAttribute("y2", (29 + dy).toFixed(1));
  };
  return { el: box, update };
}

function buildLimbSplitPanel(node) {
  const getW = (name) => findWidget(node, name);
  const wSelMode = getW("selection_mode");
  const wIndices = getW("person_indices");
  const wSide = getW("side");
  const wFeather = getW("elbow_feather_px");
  const wShift = getW("crease_shift_px");
  const wSmooth = getW("temporal_smooth_radius");
  const wRadius = getW("limb_radius_scale");
  const wTorso = getW("torso_handling");
  const wHand = getW("include_hand_in_forearm");

  [wSelMode, wIndices, wSide, wFeather, wShift, wSmooth, wRadius, wTorso, wHand].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  // --- CARD 1: Target Person & Arm Side ---
  const selCard = document.createElement("div");
  selCard.className = "vfx-ab-card";

  const selHead = document.createElement("div");
  selHead.className = "vfx-ab-row";
  const selLbl = document.createElement("span");
  selLbl.className = "vfx-ab-label";
  selLbl.textContent = "Target Person & Arm Side";
  selLbl.title = widgetTooltip(node, "selection_mode", wSelMode);

  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.style.width = "64px";
  idxInput.title = widgetTooltip(node, "person_indices", wIndices);
  idxInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  idxInput.addEventListener("keydown", (e) => e.stopPropagation());
  idxInput.addEventListener("input", () => {
    setWidgetValue(node, wIndices, idxInput.value);
    syncIdPills();
  });
  selHead.append(selLbl, idxInput);

  const modeRow = document.createElement("div");
  modeRow.className = "vfx-ab-pills";
  const modeBtns = [
    { val: "track_id", label: "Track ID", tip: "Split arms only for the selected Track ID from PoseTrackAssignIDs." },
    { val: "auto_mask", label: "Auto Mask Vote", tip: "Automatically pick the tracked skeleton overlapping arm_or_body_mask." },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, opt.val);
      syncUI();
    };
    modeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const idRow = document.createElement("div");
  idRow.className = "vfx-ab-pills";
  const idBtns = TRACK_COLORS.slice(0, 5).map((tc) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-id-pill";
    b.innerHTML = `<span class="swatch" style="background:${tc.hex}"></span><span>ID ${tc.id}</span>`;
    b.title = `Select Track ID ${tc.id} (${tc.name}) as the target person.`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, "track_id");
      setWidgetValue(node, wIndices, String(tc.id));
      syncUI();
    };
    idRow.appendChild(b);
    return { ...tc, btn: b };
  });

  const sideRow = document.createElement("div");
  sideRow.className = "vfx-ab-pills";
  const sideBtns = [
    { val: "both", label: "Both Arms", tip: "Split both anatomical left and right arms at their respective elbows." },
    { val: "left", label: "Left Arm", tip: "Split only the subject's anatomical left arm (COCO-18 joints 5-6-7)." },
    { val: "right", label: "Right Arm", tip: "Split only the subject's anatomical right arm (COCO-18 joints 2-3-4)." },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSide, opt.val);
      syncUI();
    };
    sideRow.appendChild(b);
    return { ...opt, btn: b };
  });

  selCard.append(selHead, modeRow, idRow, sideRow);

  // --- CARD 2: Elbow Crease & Cosine Feather Hero ---
  const creaseCard = document.createElement("div");
  creaseCard.className = "vfx-ab-card";

  const heroRow = document.createElement("div");
  heroRow.className = "vfx-ab-hero-top";

  const heroLeft = document.createElement("div");
  heroLeft.className = "vfx-ab-hero-left";

  const head2 = document.createElement("div");
  head2.className = "vfx-ab-row";
  const lbl2 = document.createElement("span");
  lbl2.className = "vfx-ab-label";
  lbl2.textContent = "Elbow Bisector & Feather";
  lbl2.title = widgetTooltip(node, "elbow_feather_px", wFeather);
  const featherBadge = document.createElement("span");
  featherBadge.className = "vfx-ab-badge";
  head2.append(lbl2, featherBadge);

  const sFeather = makeScrubSlider({
    label: "Feather",
    min: 0,
    max: 64,
    hardMin: 0,
    hardMax: 128,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wFeather?.value ?? 24),
    onChange: (v) => {
      setWidgetValue(node, wFeather, v);
      syncUI();
    },
    tooltip: widgetTooltip(node, "elbow_feather_px", wFeather),
  });

  const sShift = makeScrubSlider({
    label: "Shift",
    min: -48,
    max: 48,
    hardMin: -96,
    hardMax: 96,
    step: 1,
    isInt: true,
    formatVal: (v) => `${v > 0 ? "+" : ""}${Math.round(v)}px`,
    getVal: () => Number(wShift?.value ?? 0),
    onChange: (v) => {
      setWidgetValue(node, wShift, v);
      syncUI();
    },
    tooltip: widgetTooltip(node, "crease_shift_px", wShift),
  });

  heroLeft.append(head2, sFeather.el, sShift.el);
  const elbowSvg = makeElbowSvgPreview();
  heroRow.append(heroLeft, elbowSvg.el);

  const presetRow = document.createElement("div");
  presetRow.className = "vfx-ab-pills";
  const fPresets = [0, 16, 24, 32].map((val) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = val === 0 ? "0px Hard" : `${val}px`;
    b.title = val === 0 ? "Hard binary cut right on the elbow bisector." : `Set cosine overlap feather to ${val}px (16–32px prevents elbow seams).`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wFeather, val);
      syncUI();
    };
    presetRow.appendChild(b);
    return { val, btn: b };
  });

  creaseCard.append(heroRow, presetRow);

  // --- CARD 3: Torso Scope, Temporal Smooth & Capsule ---
  const scopeCard = document.createElement("div");
  scopeCard.className = "vfx-ab-card";

  const lbl3 = document.createElement("span");
  lbl3.className = "vfx-ab-label";
  lbl3.textContent = "Mask Scope & Stability";
  lbl3.title = widgetTooltip(node, "torso_handling", wTorso);

  const torsoRow = document.createElement("div");
  torsoRow.className = "vfx-ab-pills";
  const torsoBtns = [
    {
      val: "keep_in_upper",
      label: "Keep Torso in Upper",
      tip: "Full-body mask mode: keeps torso + shoulders + biceps in upper_arm_mask and isolates forearms/hands in forearm_mask (upper + forearm == input).",
    },
    {
      val: "arms_only",
      label: "Arms Only (Bicep/Forearm)",
      tip: "Restricts both outputs strictly to arm capsules — drops torso/chest/legs so you can expand ONLY biceps for flexed peak headroom.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wTorso, opt.val);
      syncUI();
    };
    torsoRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const grid2 = document.createElement("div");
  grid2.className = "vfx-ab-grid2";
  const sSmooth = makeScrubSlider({
    label: "Smooth",
    min: 0,
    max: 12,
    hardMin: 0,
    hardMax: 24,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wSmooth?.value ?? 2),
    onChange: (v) => setWidgetValue(node, wSmooth, v),
    tooltip: widgetTooltip(node, "temporal_smooth_radius", wSmooth),
  });
  const sRad = makeScrubSlider({
    label: "Capsule",
    min: 0.15,
    max: 1.0,
    hardMin: 0.15,
    hardMax: 1.5,
    step: 0.05,
    isInt: false,
    formatVal: (v) => `${Number(v).toFixed(2)}×`,
    getVal: () => Number(wRadius?.value ?? 0.45),
    onChange: (v) => setWidgetValue(node, wRadius, v),
    tooltip: widgetTooltip(node, "limb_radius_scale", wRadius),
  });
  grid2.append(sSmooth.el, sRad.el);

  const handChip = makeToggleChip(
    "Include Hand & Wrist in Forearm",
    () => {
      setWidgetValue(node, wHand, !Boolean(wHand?.value));
      syncUI();
    },
    widgetTooltip(node, "include_hand_in_forearm", wHand)
  );

  scopeCard.append(lbl3, torsoRow, grid2, handChip);
  root.append(selCard, creaseCard, scopeCard);

  const syncIdPills = () => {
    const isTrack = String(wSelMode?.value ?? "track_id") === "track_id";
    idRow.classList.toggle("vfx-ab-dim", !isTrack);
    idxInput.classList.toggle("vfx-ab-dim", !isTrack);
    const set = parseIdSet(wIndices?.value);
    idBtns.forEach(({ id, hex, btn }) => {
      const on = isTrack && set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#291c20";
    });
  };

  const LIMB_SPLIT_DEFAULTS = {
    selection_mode: "track_id",
    person_indices: "0",
    side: "both",
    elbow_feather_px: 24,
    crease_shift_px: 0,
    temporal_smooth_radius: 2,
    limb_radius_scale: 0.45,
    torso_handling: "keep_in_upper",
    include_hand_in_forearm: true,
  };

  const syncUI = () => {
    sanitizeWidgets(node, LIMB_SPLIT_DEFAULTS);
    const sm = String(wSelMode?.value || "track_id");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sm === val));
    idxInput.value = String(wIndices?.value ?? "0");
    syncIdPills();

    const sv = String(wSide?.value ?? "both");
    sideBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sv === val));

    const fv = Number(wFeather?.value ?? 24);
    const shv = Number(wShift?.value ?? 0);
    featherBadge.textContent = fv > 0 ? `${Math.round(fv)}px Cosine` : "Hard Cut";
    sFeather.render(fv);
    sShift.render(shv);
    elbowSvg.update(fv, shv);
    fPresets.forEach(({ val, btn }) => btn.classList.toggle("active", Math.round(fv) === val));

    const tv = String(wTorso?.value ?? "keep_in_upper");
    torsoBtns.forEach(({ val, btn }) => btn.classList.toggle("active", tv === val));
    sSmooth.render(Number(wSmooth?.value ?? 2));
    sRad.render(Number(wRadius?.value ?? 0.45));
    handChip.classList.toggle("on", Boolean(wHand?.value));
  };

  return { root, syncUI, minHeight: 404 };
}

// ---------------------------------------------------------------------------
// Shared 14-Zone Interactive Anatomical Body-Map SVG (Nodes 5 & 6)
// ---------------------------------------------------------------------------
const ALL_BODY_ZONES = [
  "head",
  "neck",
  "chest",
  "abs",
  "l_upper_arm",
  "r_upper_arm",
  "l_forearm",
  "r_forearm",
  "l_hand",
  "r_hand",
  "l_thigh",
  "r_thigh",
  "l_calf",
  "r_calf",
];

const ZONE_ALIASES_JS = {
  torso: ["chest", "abs"],
  upper_arms: ["l_upper_arm", "r_upper_arm"],
  biceps: ["l_upper_arm", "r_upper_arm"],
  forearms: ["l_forearm", "r_forearm"],
  hands: ["l_hand", "r_hand"],
  arms: ["l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"],
  full_arms: ["l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm", "l_hand", "r_hand"],
  thighs: ["l_thigh", "r_thigh"],
  calves: ["l_calf", "r_calf"],
  legs: ["l_thigh", "r_thigh", "l_calf", "r_calf"],
  upper_body: ["chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"],
  no_head_hands: ["neck", "chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm", "l_thigh", "r_thigh", "l_calf", "r_calf"],
  all: ALL_BODY_ZONES,
};

const ZONE_ADJACENCY_JS = {
  head: ["neck", "chest"],
  neck: ["head", "chest", "l_upper_arm", "r_upper_arm"],
  chest: ["neck", "abs", "l_upper_arm", "r_upper_arm", "head"],
  abs: ["chest", "l_thigh", "r_thigh", "l_forearm", "r_forearm"],
  l_upper_arm: ["chest", "neck", "l_forearm", "abs"],
  r_upper_arm: ["chest", "neck", "r_forearm", "abs"],
  l_forearm: ["l_upper_arm", "l_hand", "chest", "abs"],
  r_forearm: ["r_upper_arm", "r_hand", "chest", "abs"],
  l_hand: ["l_forearm", "l_thigh", "abs"],
  r_hand: ["r_forearm", "r_thigh", "abs"],
  l_thigh: ["abs", "r_thigh", "l_calf", "l_hand"],
  r_thigh: ["abs", "l_thigh", "r_calf", "r_hand"],
  l_calf: ["l_thigh", "r_calf"],
  r_calf: ["r_thigh", "l_calf"],
};

// Viewer-facing silhouette: Subject's anatomical Right (r_*) on Viewer Left,
// Subject's anatomical Left (l_*) on Viewer Right.
const BODY_MAP_SHAPES = [
  { id: "head", short: "Head", tip: "Head & Face", tag: "ellipse", attrs: { cx: 65, cy: 18, rx: 11.5, ry: 13.5 } },
  { id: "neck", short: "Neck", tip: "Neck & Collar", tag: "rect", attrs: { x: 59.5, y: 32.5, width: 11, height: 8.5, rx: 3 } },
  { id: "chest", short: "Chest", tip: "Upper Torso / Chest / Pecs", tag: "path", attrs: { d: "M 44 41.5 Q 65 37.5 86 41.5 L 82 69 Q 65 71.5 48 69 Z" } },
  { id: "abs", short: "Abs", tip: "Midriff / Abs / Waist", tag: "path", attrs: { d: "M 48.5 71 Q 65 73.5 81.5 71 L 83 99 Q 65 104 47 99 Z" } },
  { id: "r_upper_arm", short: "R Upper Arm", tip: "Subject's Right Upper Arm / Bicep (Viewer Left)", tag: "path", attrs: { d: "M 42 42 Q 35 43.5 32 50 L 25 73 Q 31 77 37 74 L 44 52 Z" } },
  { id: "l_upper_arm", short: "L Upper Arm", tip: "Subject's Left Upper Arm / Bicep (Viewer Right)", tag: "path", attrs: { d: "M 88 42 Q 95 43.5 98 50 L 105 73 Q 99 77 93 74 L 86 52 Z" } },
  { id: "r_forearm", short: "R Forearm", tip: "Subject's Right Forearm (Viewer Left)", tag: "path", attrs: { d: "M 25 76 Q 31 79 36 76 L 29 103 Q 24 106 19 103 Z" } },
  { id: "l_forearm", short: "L Forearm", tip: "Subject's Left Forearm (Viewer Right)", tag: "path", attrs: { d: "M 105 76 Q 99 79 94 76 L 101 103 Q 106 106 111 103 Z" } },
  { id: "r_hand", short: "R Hand", tip: "Subject's Right Hand & Wrist (Viewer Left)", tag: "path", attrs: { d: "M 19 106 Q 24 108 28 106 L 27 119 Q 22 123 16 119 L 15 111 Z" } },
  { id: "l_hand", short: "L Hand", tip: "Subject's Left Hand & Wrist (Viewer Right)", tag: "path", attrs: { d: "M 111 106 Q 106 108 102 106 L 103 119 Q 108 123 114 119 L 115 111 Z" } },
  { id: "r_thigh", short: "R Thigh", tip: "Subject's Right Thigh (Viewer Left)", tag: "path", attrs: { d: "M 47 102 Q 55 105.5 63.5 103 L 60 142 Q 53 145 46 142 Z" } },
  { id: "l_thigh", short: "L Thigh", tip: "Subject's Left Thigh (Viewer Right)", tag: "path", attrs: { d: "M 83 102 Q 75 105.5 66.5 103 L 70 142 Q 77 145 84 142 Z" } },
  { id: "r_calf", short: "R Calf", tip: "Subject's Right Calf & Foot (Viewer Left)", tag: "path", attrs: { d: "M 46.5 145 Q 53 148 59.5 145 L 57 184 Q 50 189 44 185 Z" } },
  { id: "l_calf", short: "L Calf", tip: "Subject's Left Calf & Foot (Viewer Right)", tag: "path", attrs: { d: "M 83.5 145 Q 77 148 70.5 145 L 73 184 Q 80 189 86 185 Z" } },
];

function parseZoneSet(str) {
  const s = String(str ?? "").trim().toLowerCase();
  const out = new Set();
  if (!s || s === "none") return out;
  s.split(/[\s,;]+/).forEach((tok) => {
    if (!tok) return;
    if (ZONE_ALIASES_JS[tok]) {
      ZONE_ALIASES_JS[tok].forEach((z) => out.add(z));
    } else if (ALL_BODY_ZONES.includes(tok)) {
      out.add(tok);
    }
  });
  return out;
}

function serializeZoneSet(set) {
  return ALL_BODY_ZONES.filter((z) => set.has(z)).join(",");
}

function setsEqual(a, b) {
  if (a.size !== b.size) return false;
  for (const v of a) {
    if (!b.has(v)) return false;
  }
  return true;
}

function makeInteractiveBodyMap({ mode, onClickZone, onRightClickZone }) {
  const stage = document.createElement("div");
  stage.className = "vfx-ab-bodymap-stage";

  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 130 194");
  svg.setAttribute("class", "vfx-ab-bodymap-svg");

  const mk = (tag, attrs) => {
    const el = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    return el;
  };

  // Subtle R / L anatomical orientation markers (facing viewer)
  const lblR = mk("text", { x: 8, y: 15, fill: "#522a35", "font-size": 9, "font-weight": 700, "font-family": "Inter, sans-serif" });
  lblR.textContent = "R";
  const titleR = mk("title", {});
  titleR.textContent = "Viewer Left = Subject's Anatomical Right (r_*)";
  lblR.appendChild(titleR);

  const lblL = mk("text", { x: 116, y: 15, fill: "#522a35", "font-size": 9, "font-weight": 700, "font-family": "Inter, sans-serif" });
  lblL.textContent = "L";
  const titleL = mk("title", {});
  titleL.textContent = "Viewer Right = Subject's Anatomical Left (l_*)";
  lblL.appendChild(titleL);

  svg.append(lblR, lblL);

  const defaultHint = mode === "tristate" ? "LMB:+/−/Off · RMB:−" : "Click zones to toggle";
  const hint = document.createElement("div");
  hint.className = "vfx-ab-bodymap-hint";
  hint.textContent = defaultHint;

  const shapeEls = {};
  BODY_MAP_SHAPES.forEach((spec) => {
    const el = mk(spec.tag, spec.attrs);
    el.setAttribute("class", "vfx-zone-shape");
    const t = mk("title", {});
    t.textContent =
      mode === "tristate"
        ? `${spec.tip}\nLeft-click: Positive (+) → Negative (−) → Off\nRight-click: Toggle Negative (−)`
        : `${spec.tip}\nClick to Include / Exclude from selected_mask`;
    el.appendChild(t);

    el.addEventListener("pointerdown", (e) => e.stopPropagation());
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      onClickZone(spec.id);
    });
    if (mode === "tristate" && onRightClickZone) {
      el.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        e.stopPropagation();
        onRightClickZone(spec.id);
      });
    }
    el.addEventListener("mouseenter", () => {
      hint.textContent = spec.short;
    });
    el.addEventListener("mouseleave", () => {
      hint.textContent = defaultHint;
    });

    svg.appendChild(el);
    shapeEls[spec.id] = el;
  });

  stage.append(svg, hint);

  const renderStates = (primarySet, negativeSet = null, autoNegSet = null) => {
    for (const [id, el] of Object.entries(shapeEls)) {
      el.classList.remove("inc", "pos", "neg", "auto-neg");
      if (mode === "tristate") {
        if (primarySet.has(id)) el.classList.add("pos");
        else if (negativeSet && negativeSet.has(id)) el.classList.add("neg");
        else if (autoNegSet && autoNegSet.has(id)) el.classList.add("auto-neg");
      } else {
        if (primarySet.has(id)) el.classList.add("inc");
      }
    }
  };

  return { el: stage, renderStates };
}

// ---------------------------------------------------------------------------
// Node 5 UI: AnatomicalBodyZoneMask (14-Zone Full-Body Partitioner)
// ---------------------------------------------------------------------------
function buildBodyZonePanel(node) {
  const getW = (name) => findWidget(node, name);
  const wSelMode = getW("selection_mode");
  const wIndices = getW("person_indices");
  const wIncZones = getW("include_zones");
  const wFeather = getW("joint_feather_px");
  const wSmooth = getW("temporal_smooth_radius");
  const wExpand = getW("zone_expand_px");
  const wBicepExtra = getW("upper_arm_extra_px");
  const wPartMode = getW("partition_mode");
  const wLimbGuard = getW("occluding_limb_guard");
  const wSurfFilter = getW("surface_filter");
  const wSkinTol = getW("skin_tolerance");

  [
    wSelMode,
    wIndices,
    wIncZones,
    wFeather,
    wSmooth,
    wExpand,
    wBicepExtra,
    wPartMode,
    wLimbGuard,
    wSurfFilter,
    wSkinTol,
  ].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  // --- CARD 1: Target Person ---
  const selCard = document.createElement("div");
  selCard.className = "vfx-ab-card";

  const selHead = document.createElement("div");
  selHead.className = "vfx-ab-row";
  const selLbl = document.createElement("span");
  selLbl.className = "vfx-ab-label";
  selLbl.textContent = "Target Person";
  selLbl.title = widgetTooltip(node, "selection_mode", wSelMode);

  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.style.width = "64px";
  idxInput.title = widgetTooltip(node, "person_indices", wIndices);
  idxInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  idxInput.addEventListener("keydown", (e) => e.stopPropagation());
  idxInput.addEventListener("input", () => {
    setWidgetValue(node, wIndices, idxInput.value);
    syncIdPills();
  });
  selHead.append(selLbl, idxInput);

  const modeRow = document.createElement("div");
  modeRow.className = "vfx-ab-pills";
  const modeBtns = [
    { val: "track_id", label: "Track ID", tip: "Partition body zones for the selected Track ID from PoseTrackAssignIDs." },
    { val: "auto_mask", label: "Auto Mask Vote", tip: "Automatically pick the tracked skeleton best matching body_mask." },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, opt.val);
      syncUI();
    };
    modeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const idRow = document.createElement("div");
  idRow.className = "vfx-ab-pills";
  const idBtns = TRACK_COLORS.slice(0, 5).map((tc) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-id-pill";
    b.innerHTML = `<span class="swatch" style="background:${tc.hex}"></span><span>ID ${tc.id}</span>`;
    b.title = `Select Track ID ${tc.id} (${tc.name}) as the target person.`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, "track_id");
      setWidgetValue(node, wIndices, String(tc.id));
      syncUI();
    };
    idRow.appendChild(b);
    return { ...tc, btn: b };
  });

  selCard.append(selHead, modeRow, idRow);

  // --- CARD 2: Interactive 14-Zone Body-Map ---
  const mapCard = document.createElement("div");
  mapCard.className = "vfx-ab-card";

  const mapHead = document.createElement("div");
  mapHead.className = "vfx-ab-row";
  const mapLbl = document.createElement("span");
  mapLbl.className = "vfx-ab-label";
  mapLbl.textContent = "14-Zone Anatomical Body Map";
  mapLbl.title = widgetTooltip(node, "include_zones", wIncZones);
  const countBadge = document.createElement("span");
  countBadge.className = "vfx-ab-badge";
  mapHead.append(mapLbl, countBadge);

  const bodyMap = makeInteractiveBodyMap({
    mode: "binary",
    onClickZone: (zoneId) => {
      const s = parseZoneSet(wIncZones?.value);
      if (s.has(zoneId)) s.delete(zoneId);
      else s.add(zoneId);
      setWidgetValue(node, wIncZones, serializeZoneSet(s));
      syncUI();
    },
  });

  const mapWrap = document.createElement("div");
  mapWrap.className = "vfx-ab-bodymap-wrap";

  const sideCol = document.createElement("div");
  sideCol.className = "vfx-ab-bodymap-side";

  const presetCol = document.createElement("div");
  presetCol.className = "vfx-ab-preset-col";

  const ZONE_PRESETS = [
    {
      label: "Torso + Biceps",
      zones: ["chest", "abs", "l_upper_arm", "r_upper_arm"],
      tip: "Hero physique pass: Chest + Abs + Left/Right Upper Arms (holds out head, forearms, hands, and legs).",
    },
    {
      label: "Upper Body",
      zones: ["chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"],
      tip: "Full upper body: Chest + Abs + both Upper Arms & Forearms (holds out head, hands, and legs).",
    },
    {
      label: "Biceps Only",
      zones: ["l_upper_arm", "r_upper_arm"],
      tip: "Isolates ONLY Left & Right Upper Arms — ideal for localized bicep-peak dilation or separate arm pass.",
    },
    {
      label: "No Head / Hands",
      zones: ["neck", "chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm", "l_thigh", "r_thigh", "l_calf", "r_calf"],
      tip: "Full body minus Head & Hands — locks actor identity and fingers while regenerating the body.",
    },
    {
      label: "All 14 Zones",
      zones: ALL_BODY_ZONES,
      tip: "Selects all 14 body zones.",
    },
    {
      label: "Clear",
      zones: [],
      tip: "Clears all selected zones so you can click individual body parts from scratch.",
    },
  ];

  const presetBtns = ZONE_PRESETS.map((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-preset-btn";
    b.textContent = p.label;
    b.title = p.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wIncZones, serializeZoneSet(new Set(p.zones)));
      syncUI();
    };
    presetCol.appendChild(b);
    return { set: new Set(p.zones), btn: b };
  });

  const legend = document.createElement("div");
  legend.className = "vfx-ab-legend";
  legend.innerHTML =
    `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:#d97b8b"></span>Include</span>` +
    `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:#291c20"></span>Holdout</span>`;

  sideCol.append(presetCol, legend);
  mapWrap.append(bodyMap.el, sideCol);
  mapCard.append(mapHead, mapWrap);

  // --- CARD 3: Joint Seams & Per-Zone Headroom ---
  const tuneCard = document.createElement("div");
  tuneCard.className = "vfx-ab-card";

  const tuneLbl = document.createElement("span");
  tuneLbl.className = "vfx-ab-label";
  tuneLbl.textContent = "Joint Seams & Bicep Headroom";
  tuneLbl.title = widgetTooltip(node, "joint_feather_px", wFeather);

  const gridA = document.createElement("div");
  gridA.className = "vfx-ab-grid2";
  const sFeather = makeScrubSlider({
    label: "Feather",
    min: 0,
    max: 64,
    hardMin: 0,
    hardMax: 128,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wFeather?.value ?? 24),
    onChange: (v) => setWidgetValue(node, wFeather, v),
    tooltip: widgetTooltip(node, "joint_feather_px", wFeather),
  });
  const sSmooth = makeScrubSlider({
    label: "Smooth",
    min: 0,
    max: 12,
    hardMin: 0,
    hardMax: 24,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wSmooth?.value ?? 2),
    onChange: (v) => setWidgetValue(node, wSmooth, v),
    tooltip: widgetTooltip(node, "temporal_smooth_radius", wSmooth),
  });
  gridA.append(sFeather.el, sSmooth.el);

  const gridB = document.createElement("div");
  gridB.className = "vfx-ab-grid2";
  const sExpand = makeScrubSlider({
    label: "Expand",
    min: -32,
    max: 32,
    hardMin: -64,
    hardMax: 64,
    step: 1,
    isInt: true,
    formatVal: (v) => `${v > 0 ? "+" : ""}${Math.round(v)}px`,
    getVal: () => Number(wExpand?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wExpand, v),
    tooltip: widgetTooltip(node, "zone_expand_px", wExpand),
  });
  const sBicep = makeScrubSlider({
    label: "Bicep Extra",
    min: 0,
    max: 60,
    hardMin: 0,
    hardMax: 96,
    step: 1,
    isInt: true,
    formatVal: (v) => `+${Math.round(v)}px`,
    getVal: () => Number(wBicepExtra?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wBicepExtra, v),
    tooltip: widgetTooltip(node, "upper_arm_extra_px", wBicepExtra),
  });
  gridB.append(sExpand.el, sBicep.el);

  const partRow = document.createElement("div");
  partRow.className = "vfx-ab-pills";
  const partBtns = [
    {
      val: "soft_partition",
      label: "Soft Partition (Unity)",
      tip: "Exact partition of unity across all visible zones: selected_mask + excluded_mask == body_mask (zero gaps).",
    },
    {
      val: "capsule_isolated",
      label: "Capsule Isolated",
      tip: "Restricts selected_mask strictly inside the included zones' geometric capsules.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wPartMode, opt.val);
      syncUI();
    };
    partRow.appendChild(b);
    return { ...opt, btn: b };
  });

  tuneCard.append(tuneLbl, gridA, gridB, partRow);

  // --- CARD 4: Occlusion Guard & Surface Filter (Skin vs. Clothing / Arm Guards) ---
  const surfCard = document.createElement("div");
  surfCard.className = "vfx-ab-card";

  const surfHead = document.createElement("div");
  surfHead.className = "vfx-ab-row";
  const surfLbl = document.createElement("span");
  surfLbl.className = "vfx-ab-label";
  surfLbl.textContent = "Occlusion Guard & Surface";
  surfLbl.title = widgetTooltip(node, "surface_filter", wSurfFilter);

  const limbGuardBtn = document.createElement("button");
  limbGuardBtn.type = "button";
  limbGuardBtn.className = "vfx-ab-pill";
  limbGuardBtn.style.flex = "0 0 auto";
  limbGuardBtn.style.padding = "3px 8px";
  limbGuardBtn.textContent = "FG Hand/Limb Guard";
  limbGuardBtn.title = widgetTooltip(node, "occluding_limb_guard", wLimbGuard);
  limbGuardBtn.addEventListener("pointerdown", (e) => e.stopPropagation());
  limbGuardBtn.onclick = (e) => {
    e.stopPropagation();
    setWidgetValue(node, wLimbGuard, !Boolean(wLimbGuard?.value));
    syncUI();
  };
  surfHead.append(surfLbl, limbGuardBtn);

  const surfRow = document.createElement("div");
  surfRow.className = "vfx-ab-pills";
  const surfBtns = [
    {
      val: "all_pixels",
      label: "All (Skin+Cloth)",
      tip: "Keep all pixels inside body_mask for selected zones (bare skin + clothing + arm guards).",
    },
    {
      val: "bare_skin_only",
      label: "Bare Skin",
      tip: "Auto-calibrates skin color from the actor's face/neck to keep ONLY bare skin and send arm guards / garments to excluded_mask (requires images wired).",
    },
    {
      val: "clothing_gear_only",
      label: "Cloth / Gear",
      tip: "Isolates ONLY clothing, arm guards, or accessories inside selected zones and sends bare skin to excluded_mask (requires images wired).",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSurfFilter, opt.val);
      syncUI();
    };
    surfRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const sSkinTol = makeScrubSlider({
    label: "Skin Tolerance",
    min: 0.1,
    max: 1.0,
    hardMin: 0.1,
    hardMax: 1.0,
    step: 0.05,
    isInt: false,
    formatVal: (v) => Number(v).toFixed(2),
    getVal: () => Number(wSkinTol?.value ?? 0.5),
    onChange: (v) => setWidgetValue(node, wSkinTol, v),
    tooltip: widgetTooltip(node, "skin_tolerance", wSkinTol),
  });

  surfCard.append(surfHead, surfRow, sSkinTol.el);
  root.append(selCard, mapCard, tuneCard, surfCard);

  const syncIdPills = () => {
    const isTrack = String(wSelMode?.value ?? "track_id") === "track_id";
    idRow.classList.toggle("vfx-ab-dim", !isTrack);
    idxInput.classList.toggle("vfx-ab-dim", !isTrack);
    const set = parseIdSet(wIndices?.value);
    idBtns.forEach(({ id, hex, btn }) => {
      const on = isTrack && set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#291c20";
    });
  };

  const BODY_ZONE_DEFAULTS = {
    selection_mode: "track_id",
    person_indices: "0",
    include_zones: "chest,abs,l_upper_arm,r_upper_arm",
    joint_feather_px: 24,
    temporal_smooth_radius: 2,
    zone_expand_px: 0,
    upper_arm_extra_px: 0,
    partition_mode: "soft_partition",
    occluding_limb_guard: true,
    surface_filter: "all_pixels",
    skin_tolerance: 0.5,
  };

  const syncUI = () => {
    sanitizeWidgets(node, BODY_ZONE_DEFAULTS);
    const sm = String(wSelMode?.value || "track_id");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sm === val));
    idxInput.value = String(wIndices?.value ?? "0");
    syncIdPills();

    const incSet = parseZoneSet(wIncZones?.value);
    countBadge.textContent = `${incSet.size} / 14 Zones`;
    bodyMap.renderStates(incSet);
    presetBtns.forEach(({ set, btn }) => btn.classList.toggle("active", setsEqual(incSet, set)));

    sFeather.render(Number(wFeather?.value ?? 24));
    sSmooth.render(Number(wSmooth?.value ?? 2));
    sExpand.render(Number(wExpand?.value ?? 0));
    sBicep.render(Number(wBicepExtra?.value ?? 0));

    const hasUpperArm = incSet.has("l_upper_arm") || incSet.has("r_upper_arm");
    sBicep.el.classList.toggle("vfx-ab-dim", !hasUpperArm);

    const pm = String(wPartMode?.value || "soft_partition");
    partBtns.forEach(({ val, btn }) => btn.classList.toggle("active", pm === val));

    const guardOn = Boolean(wLimbGuard?.value ?? true);
    limbGuardBtn.classList.toggle("active", guardOn);
    limbGuardBtn.textContent = guardOn ? "FG Hand Guard: ON" : "FG Hand Guard: OFF";

    const sf = String(wSurfFilter?.value || "all_pixels");
    surfBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sf === val));
    sSkinTol.render(Number(wSkinTol?.value ?? 0.5));
    sSkinTol.el.classList.toggle("vfx-ab-dim", sf === "all_pixels");
  };

  return { root, syncUI, minHeight: 545 };
}

// ---------------------------------------------------------------------------
// Node 6 UI: PoseToSectionalPoints (Tier 3 — Auto Best-Frame SeC-4B Seeder)
// ---------------------------------------------------------------------------
function buildSectionalPointsPanel(node) {
  const getW = (name) => findWidget(node, name);
  const wSelMode = getW("selection_mode");
  const wIndices = getW("person_indices");
  const wPosZones = getW("positive_zones");
  const wNegZones = getW("negative_zones");
  const wFrameMode = getW("frame_select_mode");
  const wManualFrame = getW("manual_frame_idx");
  const wPtsPerZone = getW("points_per_zone");
  const wClearance = getW("min_clearance_px");
  const wBboxPad = getW("bbox_pad_px");
  const wAutoNeg = getW("auto_negative_mode");

  [wSelMode, wIndices, wPosZones, wNegZones, wFrameMode, wManualFrame, wPtsPerZone, wClearance, wBboxPad, wAutoNeg].forEach(
    hideRealWidget
  );

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  // --- CARD 1: Target Person ---
  const selCard = document.createElement("div");
  selCard.className = "vfx-ab-card";

  const selHead = document.createElement("div");
  selHead.className = "vfx-ab-row";
  const selLbl = document.createElement("span");
  selLbl.className = "vfx-ab-label";
  selLbl.textContent = "Target Person";
  selLbl.title = widgetTooltip(node, "selection_mode", wSelMode);

  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.style.width = "64px";
  idxInput.title = widgetTooltip(node, "person_indices", wIndices);
  idxInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  idxInput.addEventListener("keydown", (e) => e.stopPropagation());
  idxInput.addEventListener("input", () => {
    setWidgetValue(node, wIndices, idxInput.value);
    syncIdPills();
  });
  selHead.append(selLbl, idxInput);

  const modeRow = document.createElement("div");
  modeRow.className = "vfx-ab-pills";
  const modeBtns = [
    { val: "track_id", label: "Track ID", tip: "Generate SeC-4B seed points for the selected Track ID from PoseTrackAssignIDs." },
    { val: "auto_mask", label: "Auto Mask Vote", tip: "Automatically pick the tracked skeleton matching optional target_mask." },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, opt.val);
      syncUI();
    };
    modeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const idRow = document.createElement("div");
  idRow.className = "vfx-ab-pills";
  const idBtns = TRACK_COLORS.slice(0, 5).map((tc) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-id-pill";
    b.innerHTML = `<span class="swatch" style="background:${tc.hex}"></span><span>ID ${tc.id}</span>`;
    b.title = `Select Track ID ${tc.id} (${tc.name}) as the target person.`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSelMode, "track_id");
      setWidgetValue(node, wIndices, String(tc.id));
      syncUI();
    };
    idRow.appendChild(b);
    return { ...tc, btn: b };
  });

  selCard.append(selHead, modeRow, idRow);

  // --- CARD 2: Interactive 3-State (+ / - / Off) Body-Map ---
  const mapCard = document.createElement("div");
  mapCard.className = "vfx-ab-card";

  const mapHead = document.createElement("div");
  mapHead.className = "vfx-ab-row";
  const mapLbl = document.createElement("span");
  mapLbl.className = "vfx-ab-label";
  mapLbl.textContent = "SeC-4B Seed Zones (+ / −)";
  mapLbl.title = widgetTooltip(node, "positive_zones", wPosZones);
  const pnBadge = document.createElement("span");
  pnBadge.className = "vfx-ab-badge";
  mapHead.append(mapLbl, pnBadge);

  const commitPosNeg = (posSet, negSet) => {
    // Positive wins if any zone overlaps
    for (const z of posSet) negSet.delete(z);
    setWidgetValue(node, wPosZones, serializeZoneSet(posSet));
    setWidgetValue(node, wNegZones, serializeZoneSet(negSet));
    syncUI();
  };

  const bodyMap = makeInteractiveBodyMap({
    mode: "tristate",
    onClickZone: (zoneId) => {
      const pos = parseZoneSet(wPosZones?.value);
      const neg = parseZoneSet(wNegZones?.value);
      if (pos.has(zoneId)) {
        pos.delete(zoneId);
        neg.add(zoneId);
      } else if (neg.has(zoneId)) {
        neg.delete(zoneId);
      } else {
        pos.add(zoneId);
      }
      commitPosNeg(pos, neg);
    },
    onRightClickZone: (zoneId) => {
      const pos = parseZoneSet(wPosZones?.value);
      const neg = parseZoneSet(wNegZones?.value);
      if (neg.has(zoneId)) {
        neg.delete(zoneId);
      } else {
        pos.delete(zoneId);
        neg.add(zoneId);
      }
      commitPosNeg(pos, neg);
    },
  });

  const mapWrap = document.createElement("div");
  mapWrap.className = "vfx-ab-bodymap-wrap";

  const sideCol = document.createElement("div");
  sideCol.className = "vfx-ab-bodymap-side";

  const presetCol = document.createElement("div");
  presetCol.className = "vfx-ab-preset-col";

  const SEED_PRESETS = [
    {
      label: "Torso+Biceps (+)",
      pos: ["chest", "abs", "l_upper_arm", "r_upper_arm"],
      neg: ["head", "l_forearm", "r_forearm", "l_hand", "r_hand", "l_thigh", "r_thigh"],
      tip: "Positive (+): Chest, Abs, Upper Arms. Negative (−): Head, Forearms, Hands, Thighs.",
    },
    {
      label: "Upper Body (+)",
      pos: ["chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"],
      neg: ["head", "l_hand", "r_hand", "l_thigh", "r_thigh"],
      tip: "Positive (+): Torso + Full Arms. Negative (−): Head, Hands, Thighs.",
    },
    {
      label: "Biceps Only (+)",
      pos: ["l_upper_arm", "r_upper_arm"],
      neg: ["head", "chest", "abs", "l_forearm", "r_forearm"],
      tip: "Positive (+): Both Upper Arms only. Negative (−): Head, Torso, Forearms.",
    },
    {
      label: "Full Body (+)",
      pos: ALL_BODY_ZONES,
      neg: [],
      tip: "Positive (+) across all 14 body zones, no negative points (full-actor SeC-4B track).",
    },
    {
      label: "No Head/Hands (+)",
      pos: ["chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm", "l_thigh", "r_thigh", "l_calf", "r_calf"],
      neg: ["head", "l_hand", "r_hand"],
      tip: "Positive (+): Entire body except head/hands. Negative (−): Head and both Hands.",
    },
    {
      label: "Clear All",
      pos: [],
      neg: [],
      tip: "Clears all Positive (+) and Negative (−) zones.",
    },
  ];

  const presetBtns = SEED_PRESETS.map((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-preset-btn";
    b.textContent = p.label;
    b.title = p.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      commitPosNeg(new Set(p.pos), new Set(p.neg));
    };
    presetCol.appendChild(b);
    return { pos: new Set(p.pos), neg: new Set(p.neg), btn: b };
  });

  const legend = document.createElement("div");
  legend.className = "vfx-ab-legend";
  legend.innerHTML =
    `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:#4ade80"></span>+ Pos</span>` +
    `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:#f87171"></span>− Neg</span>` +
    `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:rgba(248,113,113,0.45);border:1px dashed #fca5a5;"></span>Auto−</span>`;

  sideCol.append(presetCol, legend);
  mapWrap.append(bodyMap.el, sideCol);
  mapCard.append(mapHead, mapWrap);

  // --- CARD 3: Auto-Best Frame & Point Density ---
  const seedCard = document.createElement("div");
  seedCard.className = "vfx-ab-card";

  const seedLbl = document.createElement("span");
  seedLbl.className = "vfx-ab-label";
  seedLbl.textContent = "Best-Frame Selection & SeC-4B Spacing";
  seedLbl.title = widgetTooltip(node, "frame_select_mode", wFrameMode);

  const frameRow = document.createElement("div");
  frameRow.className = "vfx-ab-pills";
  const frameBtns = [
    {
      val: "auto_best_uncrossed",
      label: "Auto Best Uncrossed",
      tip: "Scans every frame and picks the sharpest uncrossed pose (high confidence + max (+)/(−) limb separation + lowest motion blur). Set SeC-4B tracking_direction = bidirectional!",
    },
    {
      val: "manual_frame",
      label: "Manual Frame",
      tip: "Places points strictly on manual_frame_idx below.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wFrameMode, opt.val);
      syncUI();
    };
    frameRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const gridA = document.createElement("div");
  gridA.className = "vfx-ab-grid2";
  const sManualF = makeScrubSlider({
    label: "Frame",
    min: 0,
    max: 300,
    hardMin: 0,
    hardMax: 99999,
    step: 1,
    isInt: true,
    formatVal: (v) => `#${Math.round(v)}`,
    getVal: () => Number(wManualFrame?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wManualFrame, v),
    tooltip: widgetTooltip(node, "manual_frame_idx", wManualFrame),
  });
  const sPtsZone = makeScrubSlider({
    label: "Pts / Zone",
    min: 1,
    max: 4,
    hardMin: 1,
    hardMax: 4,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}pt`,
    getVal: () => Number(wPtsPerZone?.value ?? 2),
    onChange: (v) => setWidgetValue(node, wPtsPerZone, v),
    tooltip: widgetTooltip(node, "points_per_zone", wPtsPerZone),
  });
  gridA.append(sManualF.el, sPtsZone.el);

  const gridB = document.createElement("div");
  gridB.className = "vfx-ab-grid2";
  const sClear = makeScrubSlider({
    label: "Clearance",
    min: 0,
    max: 96,
    hardMin: 0,
    hardMax: 200,
    step: 2,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wClearance?.value ?? 24),
    onChange: (v) => setWidgetValue(node, wClearance, v),
    tooltip: widgetTooltip(node, "min_clearance_px", wClearance),
  });
  const sBboxPad = makeScrubSlider({
    label: "BBox Pad",
    min: 0,
    max: 128,
    hardMin: 0,
    hardMax: 256,
    step: 4,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wBboxPad?.value ?? 28),
    onChange: (v) => setWidgetValue(node, wBboxPad, v),
    tooltip: widgetTooltip(node, "bbox_pad_px", wBboxPad),
  });
  gridB.append(sClear.el, sBboxPad.el);

  const autoNegLbl = document.createElement("span");
  autoNegLbl.className = "vfx-ab-label";
  autoNegLbl.style.marginTop = "2px";
  autoNegLbl.textContent = "Auto Nearby Negatives (Anti-Bleed)";
  autoNegLbl.title = widgetTooltip(node, "auto_negative_mode", wAutoNeg);

  const autoNegRow = document.createElement("div");
  autoNegRow.className = "vfx-ab-pills";
  const autoNegBtns = [
    {
      val: "adjacent_zones",
      label: "Nearby Auto −",
      tip: "Automatically adds red (−) points on neighboring body zones + joint creases + nearby actors so SeC-4B doesn't bleed into chest/torso/hands.",
    },
    {
      val: "all_unselected",
      label: "All Other −",
      tip: "Treats every unselected body zone as negative (−) holdout for maximum limb isolation.",
    },
    {
      val: "manual_only",
      label: "Manual Only",
      tip: "Emits negative points ONLY on red (−) zones you clicked manually.",
    },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wAutoNeg, opt.val);
      syncUI();
    };
    autoNegRow.appendChild(b);
    return { ...opt, btn: b };
  });

  seedCard.append(seedLbl, frameRow, gridA, gridB, autoNegLbl, autoNegRow);
  root.append(selCard, mapCard, seedCard);

  const syncIdPills = () => {
    const isTrack = String(wSelMode?.value ?? "track_id") === "track_id";
    idRow.classList.toggle("vfx-ab-dim", !isTrack);
    idxInput.classList.toggle("vfx-ab-dim", !isTrack);
    const set = parseIdSet(wIndices?.value);
    idBtns.forEach(({ id, hex, btn }) => {
      const on = isTrack && set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#291c20";
    });
  };

  const SECTIONAL_PTS_DEFAULTS = {
    selection_mode: "track_id",
    person_indices: "0",
    positive_zones: "chest,abs,l_upper_arm,r_upper_arm",
    negative_zones: "head,l_forearm,r_forearm,l_hand,r_hand,l_thigh,r_thigh",
    frame_select_mode: "auto_best_uncrossed",
    manual_frame_idx: 0,
    points_per_zone: 2,
    min_clearance_px: 24,
    bbox_pad_px: 28,
    auto_negative_mode: "adjacent_zones",
  };

  const syncUI = () => {
    sanitizeWidgets(node, SECTIONAL_PTS_DEFAULTS);
    const sm = String(wSelMode?.value || "track_id");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sm === val));
    idxInput.value = String(wIndices?.value ?? "0");
    syncIdPills();

    const posSet = parseZoneSet(wPosZones?.value);
    const negSet = parseZoneSet(wNegZones?.value);
    for (const z of posSet) negSet.delete(z);

    const anm = String(wAutoNeg?.value || "adjacent_zones");
    autoNegBtns.forEach(({ val, btn }) => btn.classList.toggle("active", anm === val));
    const autoNegSet = new Set();
    if (posSet.size > 0) {
      if (anm === "adjacent_zones") {
        for (const z of posSet) {
          for (const nb of ZONE_ADJACENCY_JS[z] || []) {
            if (!posSet.has(nb) && !negSet.has(nb)) autoNegSet.add(nb);
          }
        }
      } else if (anm === "all_unselected") {
        for (const z of ALL_BODY_ZONES) {
          if (!posSet.has(z) && !negSet.has(z)) autoNegSet.add(z);
        }
      }
    }

    const totalNeg = negSet.size + autoNegSet.size;
    pnBadge.textContent = autoNegSet.size > 0
      ? `+${posSet.size} / −${totalNeg} (${autoNegSet.size} Auto)`
      : `+${posSet.size} / −${negSet.size} Zones`;
    bodyMap.renderStates(posSet, negSet, autoNegSet);
    presetBtns.forEach(({ pos, neg, btn }) => btn.classList.toggle("active", setsEqual(posSet, pos) && setsEqual(negSet, neg)));

    const fm = String(wFrameMode?.value || "auto_best_uncrossed");
    frameBtns.forEach(({ val, btn }) => btn.classList.toggle("active", fm === val));
    sManualF.el.classList.toggle("vfx-ab-dim", fm !== "manual_frame");

    sManualF.render(Number(wManualFrame?.value ?? 0));
    sPtsZone.render(Number(wPtsPerZone?.value ?? 2));
    sClear.render(Number(wClearance?.value ?? 24));
    sBboxPad.render(Number(wBboxPad?.value ?? 28));
  };

  return { root, syncUI, minHeight: 515 };
}

// ---------------------------------------------------------------------------
// Node 7 UI: GNMBodyVolumetricGuide (GNM Body v4 Target-Physique & 14-Zone 3D)
// ---------------------------------------------------------------------------
function buildGnmBodyGuidePanel(node) {
  const getW = (name) => findWidget(node, name);
  const wMode = getW("render_mode");
  const wSelMode = getW("selection_mode");
  const wIndices = getW("person_indices");
  const wScale = getW("scale_factor");
  const wShoulders = getW("shoulder_width");
  const wVTaper = getW("torso_v_taper");
  const wArms = getW("arm_thickness");
  const wPc1 = getW("body_build_pc1");
  const wPc2 = getW("body_build_pc2");
  const wLegs = getW("leg_length");
  const wZones = getW("selected_zones");
  const wOrbit = getW("orbit_frames");
  const wFov = getW("camera_fov_deg");
  const wMatchRes = getW("match_input_resolution");
  const wOutW = getW("output_width");
  const wOutH = getW("output_height");
  const wCustomRot = getW("custom_rotations_json");

  [
    wMode,
    wSelMode,
    wIndices,
    wScale,
    wShoulders,
    wVTaper,
    wArms,
    wPc1,
    wPc2,
    wLegs,
    wZones,
    wOrbit,
    wFov,
    wMatchRes,
    wOutW,
    wOutH,
    wCustomRot,
  ].forEach(hideRealWidget);

  const root = document.createElement("div");
  root.className = "vfx-ab-root";

  // --- CARD 1: Render Mode + Ground-Planted Scale Hero ---
  const modeCard = document.createElement("div");
  modeCard.className = "vfx-ab-card";

  const modeHead = document.createElement("div");
  modeHead.className = "vfx-ab-row";
  const modeLbl = document.createElement("span");
  modeLbl.className = "vfx-ab-label";
  modeLbl.textContent = "GNM Body v4 · 3D Render Mode";
  modeLbl.title = widgetTooltip(node, "render_mode", wMode);
  const scaleBadge = document.createElement("span");
  scaleBadge.className = "vfx-ab-badge";
  scaleBadge.title = widgetTooltip(node, "scale_factor", wScale);
  modeHead.append(modeLbl, scaleBadge);

  const modeRow = document.createElement("div");
  modeRow.className = "vfx-ab-pills";
  const modeBtns = [
    { val: "match_pose_track", label: "Pose Track", tip: "Retargets GNM Body per frame to tracked pose_keypoint with feet strictly ground-planted." },
    { val: "turntable_4view_sheet", label: "4-View Sheet", tip: "Renders a 4-panel Front / Left / Back / Right (0/90/180/270°) reference sheet." },
    { val: "turntable_360_orbit", label: "360° Orbit", tip: "Renders a smooth 360° spinning turntable sequence (orbit_frames)." },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.title = opt.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wMode, opt.val);
      syncUI();
    };
    modeRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const heroTop = document.createElement("div");
  heroTop.className = "vfx-ab-hero-top";
  const heroLeft = document.createElement("div");
  heroLeft.className = "vfx-ab-hero-left";

  const sScale = makeScrubSlider({
    label: "Planted Scale",
    min: 0.70,
    max: 1.50,
    hardMin: 0.50,
    hardMax: 2.00,
    step: 0.01,
    isInt: false,
    formatVal: (v) => `${Number(v).toFixed(2)}×`,
    getVal: () => Number(wScale?.value ?? 1.0),
    onChange: (v) => {
      setWidgetValue(node, wScale, v);
      syncUI();
    },
    tooltip: widgetTooltip(node, "scale_factor", wScale),
  });

  const scalePresetRow = document.createElement("div");
  scalePresetRow.className = "vfx-ab-pills";
  const scalePresetBtns = [0.90, 1.00, 1.15, 1.25].map((sv) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = `${sv.toFixed(2)}×`;
    b.title = `Set ground-planted stature scale to ${sv.toFixed(2)}× (feet locked at y = 0).`;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wScale, sv);
      syncUI();
    };
    scalePresetRow.appendChild(b);
    return { val: sv, btn: b };
  });
  heroLeft.append(sScale.el, scalePresetRow);

  const svgBox = document.createElement("div");
  svgBox.className = "vfx-ab-svg-box";
  svgBox.title = "Live ground-planted stature preview (dashed = 1.00× floor baseline, crimson = scaled height).";
  const sil = buildSilhouetteSVG();
  svgBox.appendChild(sil.svg);

  heroTop.append(heroLeft, svgBox);
  modeCard.append(modeHead, modeRow, heroTop);

  // --- CARD 2: Target-Physique Decoupled Sliders (61 skel_* + 100 body_*) ---
  const physCard = document.createElement("div");
  physCard.className = "vfx-ab-card";

  const physHead = document.createElement("div");
  physHead.className = "vfx-ab-row";
  const physLbl = document.createElement("span");
  physLbl.className = "vfx-ab-label";
  physLbl.textContent = "Target-Physique Sculpt (Zero Joint Shift)";
  physLbl.title = "Combines per-bone skel_* proportions with zero-joint-shift body_* soft-tissue modes.";
  const resetPhysBtn = document.createElement("button");
  resetPhysBtn.type = "button";
  resetPhysBtn.className = "vfx-ab-pill";
  resetPhysBtn.style.flex = "0 0 auto";
  resetPhysBtn.style.padding = "2px 8px";
  resetPhysBtn.style.fontSize = "10px";
  resetPhysBtn.textContent = "Reset";
  resetPhysBtn.title = "Reset all physique proportions back to neutral 0.00.";
  resetPhysBtn.addEventListener("pointerdown", (e) => e.stopPropagation());
  resetPhysBtn.onclick = (e) => {
    e.stopPropagation();
    [wShoulders, wVTaper, wArms, wPc1, wPc2, wLegs].forEach((w) => setWidgetValue(node, w, 0.0));
    syncUI();
  };
  physHead.append(physLbl, resetPhysBtn);

  const fmtSigned = (v) => `${Number(v) >= 0 ? "+" : ""}${Number(v).toFixed(2)}`;
  const pGrid1 = document.createElement("div");
  pGrid1.className = "vfx-ab-grid2";
  const sShoulders = makeScrubSlider({
    label: "Shoulders",
    min: -2.0, max: 2.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wShoulders?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wShoulders, v),
    tooltip: widgetTooltip(node, "shoulder_width", wShoulders),
  });
  const sVTaper = makeScrubSlider({
    label: "V-Taper",
    min: -2.0, max: 2.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wVTaper?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wVTaper, v),
    tooltip: widgetTooltip(node, "torso_v_taper", wVTaper),
  });
  pGrid1.append(sShoulders.el, sVTaper.el);

  const pGrid2 = document.createElement("div");
  pGrid2.className = "vfx-ab-grid2";
  const sArms = makeScrubSlider({
    label: "Arm Bulk",
    min: -2.0, max: 2.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wArms?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wArms, v),
    tooltip: widgetTooltip(node, "arm_thickness", wArms),
  });
  const sLegs = makeScrubSlider({
    label: "Leg Len",
    min: -2.0, max: 2.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wLegs?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wLegs, v),
    tooltip: widgetTooltip(node, "leg_length", wLegs),
  });
  pGrid2.append(sArms.el, sLegs.el);

  const pGrid3 = document.createElement("div");
  pGrid3.className = "vfx-ab-grid2";
  const sPc1 = makeScrubSlider({
    label: "Build PC1",
    min: -3.0, max: 3.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wPc1?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wPc1, v),
    tooltip: widgetTooltip(node, "body_build_pc1", wPc1),
  });
  const sPc2 = makeScrubSlider({
    label: "Build PC2",
    min: -3.0, max: 3.0, step: 0.05, isInt: false,
    formatVal: fmtSigned,
    getVal: () => Number(wPc2?.value ?? 0),
    onChange: (v) => setWidgetValue(node, wPc2, v),
    tooltip: widgetTooltip(node, "body_build_pc2", wPc2),
  });
  pGrid3.append(sPc1.el, sPc2.el);

  physCard.append(physHead, pGrid1, pGrid2, pGrid3);

  // --- CARD 3: 3D Z-Buffered 14-Zone Anatomical Body Map ---
  const mapCard = document.createElement("div");
  mapCard.className = "vfx-ab-card";

  const mapHead = document.createElement("div");
  mapHead.className = "vfx-ab-row";
  const mapLbl = document.createElement("span");
  mapLbl.className = "vfx-ab-label";
  mapLbl.textContent = "3D Z-Buffered 14-Zone Mask";
  mapLbl.title = widgetTooltip(node, "selected_zones", wZones);
  const zBadge = document.createElement("span");
  zBadge.className = "vfx-ab-badge";
  zBadge.title = "Selected zones rendered into selected_zone_mask with automatic 3D foreground limb occlusion carve-out.";
  mapHead.append(mapLbl, zBadge);

  const bodyMap = makeInteractiveBodyMap({
    mode: "include",
    onClickZone: (zoneId) => {
      const zSet = parseZoneSet(wZones?.value);
      if (zSet.has(zoneId)) zSet.delete(zoneId);
      else zSet.add(zoneId);
      setWidgetValue(node, wZones, serializeZoneSet(zSet));
      syncUI();
    },
  });

  const mapWrap = document.createElement("div");
  mapWrap.className = "vfx-ab-bodymap-wrap";

  const sideCol = document.createElement("div");
  sideCol.className = "vfx-ab-bodymap-side";
  const presetCol = document.createElement("div");
  presetCol.className = "vfx-ab-preset-col";

  const GNM_ZONE_PRESETS = [
    { label: "Torso + Biceps", zones: ["chest", "abs", "l_upper_arm", "r_upper_arm"], tip: "Select Chest, Abs, and Upper Arms — crossing forearms/hands automatically carve out via Z-buffer!" },
    { label: "Upper Body", zones: ["chest", "abs", "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"], tip: "Select Torso and full Arms (excludes Head, Hands, and Legs)." },
    { label: "Full Body", zones: ALL_BODY_ZONES, tip: "Select all 14 anatomical body zones." },
    { label: "Head + Neck", zones: ["head", "neck"], tip: "Isolate Head and Neck with 3D shoulder/hand foreground carve-out." },
    { label: "Arms Only", zones: ["l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm", "l_hand", "r_hand"], tip: "Isolate both Arms and Hands." },
    { label: "Legs Only", zones: ["l_thigh", "r_thigh", "l_calf", "r_calf"], tip: "Isolate Thighs and Calves." },
  ];

  const presetBtns = GNM_ZONE_PRESETS.map((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-preset-btn";
    b.textContent = p.label;
    b.title = p.tip;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wZones, serializeZoneSet(new Set(p.zones)));
      syncUI();
    };
    presetCol.appendChild(b);
    return { set: new Set(p.zones), btn: b };
  });

  const zHint = document.createElement("div");
  zHint.className = "vfx-ab-legend";
  zHint.innerHTML = `<span class="vfx-ab-legend-item"><span class="vfx-ab-legend-dot" style="background:#d97b8b"></span>3D Z-Buffer Carve</span>`;
  sideCol.append(presetCol, zHint);
  mapWrap.append(bodyMap.el, sideCol);
  mapCard.append(mapHead, mapWrap);

  // --- CARD 4: Target Person & Camera / Resolution ---
  const camCard = document.createElement("div");
  camCard.className = "vfx-ab-card";

  const camHead = document.createElement("div");
  camHead.className = "vfx-ab-row";
  const camLbl = document.createElement("span");
  camLbl.className = "vfx-ab-label";
  camLbl.textContent = "Track Target · Camera & Canvas";
  camLbl.title = widgetTooltip(node, "camera_fov_deg", wFov);
  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.style.width = "54px";
  idxInput.title = widgetTooltip(node, "person_indices", wIndices);
  idxInput.addEventListener("pointerdown", (e) => e.stopPropagation());
  idxInput.addEventListener("keydown", (e) => e.stopPropagation());
  idxInput.addEventListener("input", () => setWidgetValue(node, wIndices, idxInput.value));
  camHead.append(camLbl, idxInput);

  const chipRow = document.createElement("div");
  chipRow.className = "vfx-ab-pills";
  const cAutoMask = makeToggleChip(
    "Auto Mask Vote",
    () => {
      const next = String(wSelMode?.value) === "auto_mask" ? "track_id" : "auto_mask";
      setWidgetValue(node, wSelMode, next);
      syncUI();
    },
    widgetTooltip(node, "selection_mode", wSelMode)
  );
  const cMatchRes = makeToggleChip(
    "Match Input Res",
    () => {
      setWidgetValue(node, wMatchRes, !Boolean(wMatchRes?.value));
      syncUI();
    },
    widgetTooltip(node, "match_input_resolution", wMatchRes)
  );
  chipRow.append(cAutoMask, cMatchRes);

  const cGrid1 = document.createElement("div");
  cGrid1.className = "vfx-ab-grid2";
  const sFov = makeScrubSlider({
    label: "FOV",
    min: 20, max: 85, step: 1, isInt: false,
    formatVal: (v) => `${Math.round(v)}°`,
    getVal: () => Number(wFov?.value ?? 42),
    onChange: (v) => setWidgetValue(node, wFov, v),
    tooltip: widgetTooltip(node, "camera_fov_deg", wFov),
  });
  const sOrbit = makeScrubSlider({
    label: "Orbit",
    min: 4, max: 120, step: 1, isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wOrbit?.value ?? 16),
    onChange: (v) => setWidgetValue(node, wOrbit, v),
    tooltip: widgetTooltip(node, "orbit_frames", wOrbit),
  });
  cGrid1.append(sFov.el, sOrbit.el);

  const cGrid2 = document.createElement("div");
  cGrid2.className = "vfx-ab-grid2";
  const sW = makeScrubSlider({
    label: "Width",
    min: 256, max: 2048, hardMin: 256, hardMax: 4096, step: 8, isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wOutW?.value ?? 1024),
    onChange: (v) => setWidgetValue(node, wOutW, v),
    tooltip: widgetTooltip(node, "output_width", wOutW),
  });
  const sH = makeScrubSlider({
    label: "Height",
    min: 256, max: 2048, hardMin: 256, hardMax: 4096, step: 8, isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wOutH?.value ?? 1024),
    onChange: (v) => setWidgetValue(node, wOutH, v),
    tooltip: widgetTooltip(node, "output_height", wOutH),
  });
  cGrid2.append(sW.el, sH.el);

  camCard.append(camHead, chipRow, cGrid1, cGrid2);
  root.append(modeCard, physCard, mapCard, camCard);

  const GNM_BODY_DEFAULTS = {
    render_mode: "match_pose_track",
    selection_mode: "track_id",
    person_indices: "0",
    scale_factor: 1.0,
    shoulder_width: 0.0,
    torso_v_taper: 0.0,
    arm_thickness: 0.0,
    body_build_pc1: 0.0,
    body_build_pc2: 0.0,
    leg_length: 0.0,
    selected_zones: "chest,abs,l_upper_arm,r_upper_arm",
    orbit_frames: 16,
    camera_fov_deg: 42.0,
    match_input_resolution: true,
    output_width: 1024,
    output_height: 1024,
    custom_rotations_json: "",
  };

  const syncUI = () => {
    sanitizeWidgets(node, GNM_BODY_DEFAULTS);
    const rm = String(wMode?.value || "match_pose_track");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", rm === val));

    const sc = Number(wScale?.value ?? 1.0);
    scaleBadge.textContent = `${sc.toFixed(2)}×`;
    sScale.render(sc);
    sil.updateScale(sc);
    scalePresetBtns.forEach(({ val, btn }) => btn.classList.toggle("active", Math.abs(sc - val) < 0.005));

    sShoulders.render(Number(wShoulders?.value ?? 0));
    sVTaper.render(Number(wVTaper?.value ?? 0));
    sArms.render(Number(wArms?.value ?? 0));
    sLegs.render(Number(wLegs?.value ?? 0));
    sPc1.render(Number(wPc1?.value ?? 0));
    sPc2.render(Number(wPc2?.value ?? 0));

    const zSet = parseZoneSet(wZones?.value);
    zBadge.textContent = `${zSet.size}/14 Zones`;
    bodyMap.renderStates(zSet);
    presetBtns.forEach(({ set, btn }) => btn.classList.toggle("active", setsEqual(zSet, set)));

    const isPose = rm === "match_pose_track";
    const isOrbit = rm === "turntable_360_orbit";
    const matchRes = Boolean(wMatchRes?.value);
    idxInput.value = String(wIndices?.value ?? "0");
    idxInput.classList.toggle("vfx-ab-dim", !isPose || String(wSelMode?.value) === "auto_mask");
    cAutoMask.classList.toggle("on", String(wSelMode?.value) === "auto_mask");
    cAutoMask.classList.toggle("vfx-ab-dim", !isPose);
    cMatchRes.classList.toggle("on", matchRes);
    cMatchRes.classList.toggle("vfx-ab-dim", !isPose);
    sOrbit.el.classList.toggle("vfx-ab-dim", !isOrbit);
    cGrid2.classList.toggle("vfx-ab-dim", isPose && matchRes);

    sFov.render(Number(wFov?.value ?? 42));
    sOrbit.render(Number(wOrbit?.value ?? 16));
    sW.render(Number(wOutW?.value ?? 1024));
    sH.render(Number(wOutH?.value ?? 1024));
  };

  return { root, syncUI, minHeight: 610 };
}

// ---------------------------------------------------------------------------
// Register Extension for All 7 Nodes
// ---------------------------------------------------------------------------
const _POSE_LAZY_NODES = new Set([
  "FootAnchoredPoseAndMaskScale",
  "AnatomicalLimbSplitMask",
  "AnatomicalBodyZoneMask",
]);

app.registerExtension({
  name: "PoseTrackScale.AusBossUI.Suite",

  async setup() {
    if (app && typeof app.graphToPrompt === "function" && !app._poseTrackWiredOutputsHooked) {
      app._poseTrackWiredOutputsHooked = true;
      const origGtp = app.graphToPrompt.bind(app);
      app.graphToPrompt = async function (...args) {
        try {
          const all = app?.graph?._nodes || app?.graph?.nodes || [];
          for (const n of all) {
            const t = String(n?.comfyClass || n?.type || "");
            if (_POSE_LAZY_NODES.has(t)) syncWiredOutputsWidget(n);
          }
        } catch {}
        return await origGtp(...args);
      };
    }
  },

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name === "PoseTrackAssignIDs") {
      attachAusBossTheme(nodeType, buildTrackerPanel, [330, 290]);
    } else if (nodeData.name === "PoseTrackPreview") {
      attachAusBossTheme(nodeType, buildPreviewPanel, [330, 275]);
    } else if (nodeData.name === "FootAnchoredPoseAndMaskScale") {
      attachAusBossTheme(nodeType, buildScalerPanel, [375, 575]);
    } else if (nodeData.name === "AnatomicalLimbSplitMask") {
      attachAusBossTheme(nodeType, buildLimbSplitPanel, [375, 520]);
    } else if (nodeData.name === "AnatomicalBodyZoneMask") {
      attachAusBossTheme(nodeType, buildBodyZonePanel, [385, 690]);
    } else if (nodeData.name === "PoseToSectionalPoints") {
      attachAusBossTheme(nodeType, buildSectionalPointsPanel, [385, 685]);
    } else if (nodeData.name === "GNMBodyVolumetricGuide") {
      attachAusBossTheme(nodeType, buildGnmBodyGuidePanel, [395, 680]);
    }
  },
});
