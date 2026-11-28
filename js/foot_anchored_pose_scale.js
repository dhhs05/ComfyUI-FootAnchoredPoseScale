import { app } from "../../scripts/app.js";

const STYLE_ID = "vfx-ausboss-pose-suite-style";

const TRACK_COLORS = [
  { id: 0, hex: "#2dd4bf", name: "Cyan" },
  { id: 1, hex: "#fb923c", name: "Orange" },
  { id: 2, hex: "#a3e635", name: "Lime" },
  { id: 3, hex: "#e879f9", name: "Magenta" },
  { id: 4, hex: "#facc15", name: "Yellow" },
];

const CSS = `
.vfx-ab-root {
  box-sizing: border-box;
  width: 100%;
  padding: 6px 2px 4px 2px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  color: #e6f1f4;
  user-select: none;
  -webkit-user-select: none;
}
.vfx-ab-card {
  background: #0f1618;
  border: 1px solid #22353b;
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
  color: #7ea0aa;
}
.vfx-ab-badge {
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  padding: 1px 7px;
  border-radius: 999px;
  background: #14424d;
  color: #5eead4;
  border: 1px solid #226675;
}
.vfx-ab-text-input {
  width: 72px;
  background: #0a1012;
  color: #f0f9fb;
  border: 1px solid #243b42;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  padding: 3px 7px;
  outline: none;
  text-align: center;
}
.vfx-ab-text-input:focus {
  border-color: #2dd4bf;
  color: #5eead4;
}
.vfx-ab-num-input {
  width: 56px;
  background: #0a1012;
  color: #5eead4;
  border: 1px solid #2dd4bf;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 700;
  padding: 1px 4px;
  outline: none;
  font-variant-numeric: tabular-nums;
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
  background: #0a1012;
  border: 1px solid #1d2e33;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.vfx-ab-scrub {
  position: relative;
  height: 23px;
  border-radius: 6px;
  background: #0a1012;
  border: 1px solid #1f3338;
  cursor: ew-resize;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
}
.vfx-ab-scrub:hover {
  border-color: #2b5966;
}
.vfx-ab-scrub-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  background: linear-gradient(90deg, #14424d 0%, #1d6f7d 100%);
  pointer-events: none;
  transition: width 0.03s linear;
}
.vfx-ab-scrub-edge {
  position: absolute;
  top: 2px;
  bottom: 2px;
  width: 2px;
  background: #5eead4;
  border-radius: 2px;
  pointer-events: none;
}
.vfx-ab-scrub-txt {
  position: relative;
  z-index: 1;
  font-size: 11px;
  font-weight: 600;
  color: #cfe4ea;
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
  border: 1px solid #22353b;
  background: #121c1f;
  color: #8daeb8;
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
  border-color: #2e6775;
  color: #d6edf2;
}
.vfx-ab-pill.active {
  background: #14424d;
  border-color: #2dd4bf;
  color: #ecfeff;
  box-shadow: inset 0 0 0 1px rgba(45, 212, 191, 0.25);
}
.vfx-ab-id-pill {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid #22353b;
  background: #0a1012;
  color: #8daeb8;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  padding: 4px 5px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.12s;
}
.vfx-ab-id-pill:hover {
  border-color: #365761;
  color: #ffffff;
}
.vfx-ab-id-pill .swatch {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
.vfx-ab-id-pill.active {
  background: #14424d;
  color: #ffffff;
}
.vfx-ab-chip {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  border: 1px solid #22353b;
  background: #0a1012;
  color: #708d96;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 6px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
}
.vfx-ab-chip:hover {
  border-color: #2e6775;
  color: #cfe4ea;
}
.vfx-ab-chip .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #3a5259;
  transition: background 0.12s, box-shadow 0.12s;
}
.vfx-ab-chip.on {
  background: #14424d;
  border-color: #2dd4bf;
  color: #ecfeff;
}
.vfx-ab-chip.on .dot {
  background: #5eead4;
  box-shadow: 0 0 6px #5eead4;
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
`;

function ensureStyles() {
  if (document.getElementById(STYLE_ID)) return;
  const style = document.createElement("style");
  style.id = STYLE_ID;
  style.textContent = CSS;
  document.head.appendChild(style);
}

function hideRealWidget(w) {
  if (!w || w._vfxHidden) return;
  w._vfxHidden = true;
  w.hidden = true;
  w.computeSize = () => [0, -4];
  w.draw = () => {};
  if (w.inputEl) w.inputEl.style.display = "none";
}

function setWidgetValue(node, widget, val) {
  if (!widget) return;
  widget.value = val;
  if (typeof widget.callback === "function") {
    widget.callback(val, app.canvas, node, [0, 0], null);
  }
  node.setDirtyCanvas(true, true);
  app.graph?.setDirtyCanvas(true, true);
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

function makeScrubSlider({ label, min, max, step, isInt, formatVal, getVal, onChange }) {
  const wrap = document.createElement("div");
  wrap.className = "vfx-ab-scrub";

  const fill = document.createElement("div");
  fill.className = "vfx-ab-scrub-fill";
  const edge = document.createElement("div");
  edge.className = "vfx-ab-scrub-edge";
  const txt = document.createElement("span");
  txt.className = "vfx-ab-scrub-txt";
  txt.textContent = label;
  const num = document.createElement("span");
  num.className = "vfx-ab-scrub-num";
  num.title = "Double-click to type exact value";

  wrap.append(fill, edge, txt, num);

  const render = (v) => {
    const pct = clamp(((v - min) / (max - min)) * 100, 0, 100);
    fill.style.width = `${pct}%`;
    edge.style.left = `calc(${pct}% - 2px)`;
    edge.style.display = pct > 1 ? "block" : "none";
    num.textContent = formatVal(v);
  };

  const applyClientX = (clientX) => {
    const rect = wrap.getBoundingClientRect();
    const t = clamp((clientX - rect.left) / Math.max(1, rect.width), 0, 1);
    let raw = min + t * (max - min);
    raw = Math.round(raw / step) * step;
    raw = isInt ? Math.round(raw) : Number(raw.toFixed(2));
    raw = clamp(raw, min, max);
    onChange(raw);
    render(raw);
  };

  let dragging = false;
  wrap.addEventListener("pointerdown", (e) => {
    if (e.target === num && e.detail >= 2) return;
    if (e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    dragging = true;
    wrap.setPointerCapture(e.pointerId);
    applyClientX(e.clientX);
  });
  wrap.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    e.stopPropagation();
    applyClientX(e.clientX);
  });
  const endDrag = (e) => {
    if (!dragging) return;
    dragging = false;
    try {
      wrap.releasePointerCapture(e.pointerId);
    } catch {}
  };
  wrap.addEventListener("pointerup", endDrag);
  wrap.addEventListener("pointercancel", endDrag);

  num.addEventListener("dblclick", (e) => {
    e.stopPropagation();
    const cur = getVal();
    const inp = document.createElement("input");
    inp.type = "number";
    inp.step = String(step);
    inp.min = String(min);
    inp.max = String(max);
    inp.value = String(cur);
    inp.className = "vfx-ab-num-input";
    num.replaceWith(inp);
    inp.focus();
    inp.select();

    const commit = () => {
      let parsed = isInt ? parseInt(inp.value, 10) : parseFloat(inp.value);
      if (Number.isFinite(parsed)) {
        parsed = clamp(isInt ? parsed : Number(parsed.toFixed(2)), min, max);
        onChange(parsed);
      }
      inp.replaceWith(num);
      render(getVal());
    };
    inp.addEventListener("blur", commit);
    inp.addEventListener("keydown", (ke) => {
      ke.stopPropagation();
      if (ke.key === "Enter") inp.blur();
      if (ke.key === "Escape") {
        inp.value = String(cur);
        inp.blur();
      }
    });
  });

  return { el: wrap, render };
}

function makeToggleChip(label, onToggle) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "vfx-ab-chip";
  b.innerHTML = `<span class="dot"></span><span>${label}</span>`;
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
  floor.setAttribute("stroke", "#2c5b66");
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

  const ghost = stickGroup("#4a6670", 0.55);
  const live = stickGroup("#5eead4", 1.0);
  svg.append(ghost, live);

  const updateScale = (s) => {
    const tx = 29 * (1 - s);
    const ty = 46 * (1 - s);
    live.setAttribute("transform", `translate(${tx.toFixed(2)}, ${ty.toFixed(2)}) scale(${s.toFixed(3)})`);
  };

  return { svg, updateScale };
}

function attachAusBossTheme(nodeType, buildPanelFn, defaultSize) {
  const origOnNodeCreated = nodeType.prototype.onNodeCreated;
  nodeType.prototype.onNodeCreated = function () {
    const res = origOnNodeCreated?.apply(this, arguments);
    ensureStyles();
    this.color = "#14424d";
    this.bgcolor = "#161f21";

    const { root, syncUI, minHeight } = buildPanelFn(this);
    this._vfxSyncUI = syncUI;

    this.addDOMWidget("ausboss_vfx_panel", "custom", root, {
      serialize: false,
      hideOnZoom: false,
      getMinHeight: () => minHeight,
    });

    syncUI();
    this.setSize(defaultSize);
    return res;
  };

  const origOnConfigure = nodeType.prototype.onConfigure;
  nodeType.prototype.onConfigure = function () {
    const res = origOnConfigure?.apply(this, arguments);
    this.color = "#14424d";
    this.bgcolor = "#161f21";
    this._vfxSyncUI?.();
    return res;
  };
}

// ---------------------------------------------------------------------------
// Node 1 UI: PoseTrackAssignIDs
// ---------------------------------------------------------------------------
function buildTrackerPanel(node) {
  const getW = (name) => node.widgets?.find((w) => w.name === name);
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

  const g2 = document.createElement("div");
  g2.className = "vfx-ab-grid2";
  const sLost = makeScrubSlider({
    label: "Lost",
    min: 0,
    max: 90,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wLost?.value ?? 15),
    onChange: (v) => setWidgetValue(node, wLost, v),
  });
  const sMin = makeScrubSlider({
    label: "Min",
    min: 1,
    max: 60,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wMin?.value ?? 3),
    onChange: (v) => setWidgetValue(node, wMin, v),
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
  });
  card1.append(lbl1, g2, sThresh.el);

  const card2 = document.createElement("div");
  card2.className = "vfx-ab-card";
  const lbl2 = document.createElement("span");
  lbl2.className = "vfx-ab-label";
  lbl2.textContent = "ID Ordering & Appearance Re-ID";

  const sortRow = document.createElement("div");
  sortRow.className = "vfx-ab-pills";
  const sortOpts = [
    { val: "largest_first", label: "Largest" },
    { val: "left_to_right", label: "Left → Right" },
    { val: "longest_first", label: "Longest" },
  ];
  const sortBtns = sortOpts.map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
    b.addEventListener("pointerdown", (e) => e.stopPropagation());
    b.onclick = (e) => {
      e.stopPropagation();
      setWidgetValue(node, wSort, opt.val);
      syncUI();
    };
    sortRow.appendChild(b);
    return { ...opt, btn: b };
  });

  const reidChip = makeToggleChip("Torso Color Re-ID (Uses Images)", () => {
    setWidgetValue(node, wReID, !Boolean(wReID?.value));
    syncUI();
  });

  card2.append(lbl2, sortRow, reidChip);
  root.append(card1, card2);

  const syncUI = () => {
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
  const getW = (name) => node.widgets?.find((w) => w.name === name);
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

  const sOp = makeScrubSlider({
    label: "Opacity",
    min: 0.1,
    max: 1.0,
    step: 0.05,
    isInt: false,
    formatVal: (v) => `${Math.round(Number(v) * 100)}%`,
    getVal: () => Number(wOp?.value ?? 0.75),
    onChange: (v) => setWidgetValue(node, wOp, v),
  });

  const chipRow = document.createElement("div");
  chipRow.className = "vfx-ab-pills";
  const cSkel = makeToggleChip("Skeleton", () => {
    setWidgetValue(node, wSkel, !Boolean(wSkel?.value));
    syncUI();
  });
  const cBox = makeToggleChip("BBox", () => {
    setWidgetValue(node, wBox, !Boolean(wBox?.value));
    syncUI();
  });
  const cLbl = makeToggleChip("ID Tags", () => {
    setWidgetValue(node, wLbl, !Boolean(wLbl?.value));
    syncUI();
  });
  chipRow.append(cSkel, cBox, cLbl);
  card1.append(lbl1, sOp.el, chipRow);

  const card2 = document.createElement("div");
  card2.className = "vfx-ab-card";
  const row2 = document.createElement("div");
  row2.className = "vfx-ab-row";
  const lbl2 = document.createElement("span");
  lbl2.className = "vfx-ab-label";
  lbl2.textContent = "Highlight Track ID";

  const hlInput = document.createElement("input");
  hlInput.type = "text";
  hlInput.placeholder = "All";
  hlInput.className = "vfx-ab-text-input";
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
    allBtn.style.borderColor = !raw ? "#2dd4bf" : "#22353b";
    idBtns.forEach(({ id, hex, btn }) => {
      const on = set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#22353b";
    });
  };

  const syncUI = () => {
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
  const getW = (name) => node.widgets?.find((w) => w.name === name);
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

  [wSelMode, wIndices, wOthers, wScale, wAnchor, wSmooth, wDilate, wBody, wHand, wFace].forEach(hideRealWidget);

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

  const idxInput = document.createElement("input");
  idxInput.type = "text";
  idxInput.className = "vfx-ab-text-input";
  idxInput.title = "Track ID(s), e.g. 1 or 0,1";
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
    { val: "track_id", label: "Track ID" },
    { val: "auto_mask", label: "Auto Mask Vote" },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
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
    { val: "only_target", label: "Only Target (Clean)" },
    { val: "keep_unscaled", label: "Keep Others 1.00×" },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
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
  const pctBadge = document.createElement("span");
  pctBadge.className = "vfx-ab-badge";
  scaleHeader.append(scaleLbl, pctBadge);

  const scaleSlider = makeScrubSlider({
    label: "Scale",
    min: 0.7,
    max: 1.6,
    step: 0.01,
    isInt: false,
    formatVal: (v) => `${Number(v).toFixed(2)}×`,
    getVal: () => Number(wScale?.value ?? 1.15),
    onChange: (v) => {
      setWidgetValue(node, wScale, v);
      syncUI();
    },
  });
  heroLeft.append(scaleHeader, scaleSlider.el);

  const svgBox = document.createElement("div");
  svgBox.className = "vfx-ab-svg-box";
  const { svg, updateScale } = buildSilhouetteSVG();
  svgBox.appendChild(svg);
  heroTop.append(heroLeft, svgBox);

  const presetRow = document.createElement("div");
  presetRow.className = "vfx-ab-pills";
  const presetBtns = [
    { val: 1.0, label: "1.00×" },
    { val: 1.1, label: "1.10×" },
    { val: 1.15, label: "1.15×" },
    { val: 1.2, label: "1.20×" },
  ].map((p) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = p.label;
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

  const anchorRow = document.createElement("div");
  anchorRow.className = "vfx-ab-pills";
  const anchorBtns = [
    { val: "planted_ankle", label: "Planted Ankle" },
    { val: "mask_bottom", label: "Mask Bottom" },
    { val: "virtual_torso_waist_up", label: "Waist-Up" },
  ].map((opt) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vfx-ab-pill";
    b.textContent = opt.label;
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
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}f`,
    getVal: () => Number(wSmooth?.value ?? 2),
    onChange: (v) => setWidgetValue(node, wSmooth, v),
  });
  const dilateSlider = makeScrubSlider({
    label: "Dilate",
    min: 0,
    max: 128,
    step: 1,
    isInt: true,
    formatVal: (v) => `${Math.round(v)}px`,
    getVal: () => Number(wDilate?.value ?? 8),
    onChange: (v) => setWidgetValue(node, wDilate, v),
  });
  grid2.append(smoothSlider.el, dilateSlider.el);

  const chipRow = document.createElement("div");
  chipRow.className = "vfx-ab-pills";
  const cBody = makeToggleChip("Body", () => {
    setWidgetValue(node, wBody, !Boolean(wBody?.value));
    syncUI();
  });
  const cHand = makeToggleChip("Hands", () => {
    setWidgetValue(node, wHand, !Boolean(wHand?.value));
    syncUI();
  });
  const cFace = makeToggleChip("Face", () => {
    setWidgetValue(node, wFace, !Boolean(wFace?.value));
    syncUI();
  });
  chipRow.append(cBody, cHand, cFace);

  tuneCard.append(tuneLbl, anchorRow, grid2, chipRow);
  root.append(selCard, scaleCard, tuneCard);

  const syncIdPills = () => {
    const isTrack = String(wSelMode?.value ?? "track_id") === "track_id";
    idRow.classList.toggle("vfx-ab-dim", !isTrack);
    idxInput.classList.toggle("vfx-ab-dim", !isTrack);
    const set = parseIdSet(wIndices?.value);
    idBtns.forEach(({ id, hex, btn }) => {
      const on = isTrack && set.has(id);
      btn.classList.toggle("active", on);
      btn.style.borderColor = on ? hex : "#22353b";
    });
  };

  const syncUI = () => {
    const sm = String(wSelMode?.value ?? "track_id");
    modeBtns.forEach(({ val, btn }) => btn.classList.toggle("active", sm === val));
    idxInput.value = String(wIndices?.value ?? "0");
    syncIdPills();

    const om = String(wOthers?.value ?? "only_target");
    otherBtns.forEach(({ val, btn }) => btn.classList.toggle("active", om === val));

    const s = Number(wScale?.value ?? 1.15);
    const deltaPct = Math.round((s - 1.0) * 100);
    pctBadge.textContent = `${deltaPct >= 0 ? "+" : ""}${deltaPct}%`;
    scaleSlider.render(s);
    updateScale(s);
    presetBtns.forEach(({ val, btn }) => btn.classList.toggle("active", Math.abs(s - val) < 0.005));

    const av = String(wAnchor?.value ?? "planted_ankle");
    anchorBtns.forEach(({ val, btn }) => btn.classList.toggle("active", av === val));

    smoothSlider.render(Number(wSmooth?.value ?? 2));
    dilateSlider.render(Number(wDilate?.value ?? 8));
    cBody.classList.toggle("on", Boolean(wBody?.value));
    cHand.classList.toggle("on", Boolean(wHand?.value));
    cFace.classList.toggle("on", Boolean(wFace?.value));
  };

  return { root, syncUI, minHeight: 374 };
}

// ---------------------------------------------------------------------------
// Register Extension for All 3 Nodes
// ---------------------------------------------------------------------------
app.registerExtension({
  name: "PoseTrackScale.AusBossUI.Suite",

  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name === "PoseTrackAssignIDs") {
      attachAusBossTheme(nodeType, buildTrackerPanel, [330, 290]);
    } else if (nodeData.name === "PoseTrackPreview") {
      attachAusBossTheme(nodeType, buildPreviewPanel, [330, 275]);
    } else if (nodeData.name === "FootAnchoredPoseAndMaskScale") {
      attachAusBossTheme(nodeType, buildScalerPanel, [365, 495]);
    }
  },
});
