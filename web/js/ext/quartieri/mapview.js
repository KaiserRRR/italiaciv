// The flat Mercator map of the Quartieri view: pan, zoom, OSM tiles underneath, the zones on top, value labels.
// Knows nothing about prices: the view hands it zones with a fill colour and the text to write inside.
import { createTiles } from "./tiles.js";
import { inside } from "./geo.js";

const FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif";
const FILL_ALPHA = 0.55;
const MAX_ZOOM = 19;
const TAP_PX = 5, DOUBLE_MS = 320;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

export function createMapView(host, { onPick, onHover }) {
  const canvas = document.createElement("canvas");
  canvas.className = "qv-canvas";
  canvas.setAttribute("role", "img");
  host.prepend(canvas);
  const ctx = canvas.getContext("2d");
  const tiles = createTiles(() => schedule());

  let W = 0, H = 0, dpr = 1;
  let cu = 0.5, cv = 0.5, zoom = 10, minZoom = 3;
  let zones = [], selected = null, hovered = null, showTiles = true, blank = false;
  let anim = null, raf = 0;

  const S = () => 256 * 2 ** zoom;
  const toScreen = (u, v) => [(u - cu) * S() + W / 2, (v - cv) * S() + H / 2];
  const toWorld = (x, y) => [cu + (x - W / 2) / S(), cv + (y - H / 2) / S()];

  function resize() {
    const r = host.getBoundingClientRect();
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = Math.max(1, Math.round(r.width));
    H = Math.max(1, Math.round(r.height));
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    schedule();
  }

  function schedule() {
    if (!raf) raf = requestAnimationFrame(frame);
  }

  function frame(now) {
    raf = 0;
    if (anim) {
      const t = Math.min(1, (now - anim.t0) / anim.ms), k = ease(t);
      cu = anim.from[0] + (anim.to[0] - anim.from[0]) * k;
      cv = anim.from[1] + (anim.to[1] - anim.from[1]) * k;
      zoom = anim.from[2] + (anim.to[2] - anim.from[2]) * k;
      if (t >= 1) anim = null;
      else schedule();
    }
    paint();
  }

  function clampView() {
    zoom = Math.min(MAX_ZOOM, Math.max(minZoom, zoom));
    cv = Math.min(1, Math.max(0, cv));
  }

  function paint() {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#e8e6e0";
    ctx.fillRect(0, 0, W, H);
    if (blank) return;
    if (showTiles) tiles.draw(ctx, cu, cv, zoom, W, H);
    const s = S();
    const left = cu - W / 2 / s, right = cu + W / 2 / s, top = cv - H / 2 / s, bottom = cv + H / 2 / s;
    const vis = zones.filter((q) => q.bbox[2] > left && q.bbox[0] < right && q.bbox[3] > top && q.bbox[1] < bottom);
    const path = (q) => {
      ctx.beginPath();
      for (const r of q.rings) {
        ctx.moveTo((r[0] - cu) * s + W / 2, (r[1] - cv) * s + H / 2);
        for (let k = 2; k < r.length; k += 2) ctx.lineTo((r[k] - cu) * s + W / 2, (r[k + 1] - cv) * s + H / 2);
        ctx.closePath();
      }
    };
    ctx.lineJoin = "round";
    ctx.globalAlpha = FILL_ALPHA;
    for (const q of vis) {
      ctx.fillStyle = q.fill;
      path(q);
      ctx.fill("evenodd");
    }
    ctx.globalAlpha = 1;
    ctx.strokeStyle = "rgba(18,26,36,.85)";
    ctx.lineWidth = 1.4;
    for (const q of vis) {
      path(q);
      ctx.stroke();
    }
    const outline = (q, casing, col, w) => {
      path(q);
      ctx.strokeStyle = casing;
      ctx.lineWidth = w + 3;
      ctx.stroke();
      ctx.strokeStyle = col;
      ctx.lineWidth = w;
      ctx.stroke();
    };
    if (hovered && hovered !== selected) outline(hovered, "rgba(18,26,36,.9)", "#ffffff", 2.2);
    if (selected) outline(selected, "rgba(18,26,36,.95)", "#fff6dc", 3.6);
    labels(vis, s);
  }

  // A label goes where the whole text box lies inside its zone (corners and edge midpoints tested), is not hidden
  // under another label, and stays in view: so a zone too small for its value stays unlabelled.
  function labels(vis, s) {
    const placed = [];
    const order = vis.filter((q) => q.label && q.text).sort((a, b) => (b === selected) - (a === selected) || b.area - a.area);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (const q of order) {
      const [sx, sy] = toScreen(q.label.u, q.label.v);
      if (q.label.r * s < 9) continue;
      ctx.font = `700 13px ${FONT}`;
      const tw = ctx.measureText(q.text).width;
      ctx.font = `600 11px ${FONT}`;
      const nw = q.short ? ctx.measureText(q.short).width : 0;
      const fits = (w, h) => {
        const x0 = sx - w / 2, x1 = sx + w / 2, y0 = sy - h / 2, y1 = sy + h / 2;
        if (x0 < 4 || y0 < 4 || x1 > W - 4 || y1 > H - 4) return false;
        if (placed.some((p) => x0 < p[2] + 3 && x1 > p[0] - 3 && y0 < p[3] + 3 && y1 > p[1] - 3)) return false;
        for (const [x, y] of [[x0, y0], [x1, y0], [x0, y1], [x1, y1], [sx, y0], [sx, y1], [x0, sy], [x1, sy]]) {
          const [u, v] = toWorld(x, y);
          if (!inside(q.rings, u, v)) return false;
        }
        return true;
      };
      const w2 = Math.max(tw, nw) + 8;
      let withName = false, w = tw + 8, h = 20;
      if (nw && fits(w2, 36)) { withName = true; w = w2; h = 36; }
      else if (!fits(w, h)) continue;
      placed.push([sx - w / 2, sy - h / 2, sx + w / 2, sy + h / 2]);
      const ty = withName ? sy - 7 : sy;
      ctx.lineWidth = 3.5;
      ctx.strokeStyle = "rgba(14,20,28,.92)";
      ctx.fillStyle = "#fff";
      ctx.font = `700 13px ${FONT}`;
      ctx.strokeText(q.text, sx, ty);
      ctx.fillText(q.text, sx, ty);
      if (withName) {
        ctx.font = `600 11px ${FONT}`;
        ctx.lineWidth = 3;
        ctx.strokeText(q.short, sx, sy + 9);
        ctx.fillText(q.short, sx, sy + 9);
      }
    }
  }

  // --- camera ---------------------------------------------------------------------------------------------------
  function flyTo(u, v, z, ms = 450) {
    z = Math.min(MAX_ZOOM, Math.max(minZoom, z));
    if (!ms) { anim = null; cu = u; cv = v; zoom = z; clampView(); schedule(); return; }
    anim = { t0: performance.now(), ms, from: [cu, cv, zoom], to: [u, v, z] };
    schedule();
  }
  function zoomFor(bbox, pad) {
    const du = Math.max(1e-9, bbox[2] - bbox[0]), dv = Math.max(1e-9, bbox[3] - bbox[1]);
    return Math.log2(Math.min((W - 2 * pad) / (du * 256), (H - 2 * pad) / (dv * 256)));
  }
  function fit(bbox, { pad = 40, ms = 0, maxZoom = 17, setMin = false } = {}) {
    const z = Math.min(maxZoom, zoomFor(bbox, pad));
    if (setMin) minZoom = Math.max(2, z - 2);
    flyTo((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2, z, ms);
  }
  // keep the world point under (x, y) fixed while the zoom changes
  function zoomAt(x, y, dz) {
    anim = null;
    const [u, v] = toWorld(x, y);
    zoom = Math.min(MAX_ZOOM, Math.max(minZoom, zoom + dz));
    const s = S();
    cu = u - (x - W / 2) / s;
    cv = v - (y - H / 2) / s;
    clampView();
    schedule();
  }
  function panBy(dx, dy) {
    anim = null;
    const s = S();
    cu -= dx / s;
    cv -= dy / s;
    clampView();
    schedule();
  }
  function zoomStep(dz, x = W / 2, y = H / 2) {
    const [u, v] = toWorld(x, y);
    const z = Math.min(MAX_ZOOM, Math.max(minZoom, (anim ? anim.to[2] : zoom) + dz));
    const s = 256 * 2 ** z;
    flyTo(u - (x - W / 2) / s, v - (y - H / 2) / s, z, 220);
  }

  // --- pointer ---------------------------------------------------------------------------------------------------
  const pick = (x, y) => {
    const [u, v] = toWorld(x, y);
    let best = null;
    for (const q of zones) {
      if (u < q.bbox[0] || u > q.bbox[2] || v < q.bbox[1] || v > q.bbox[3]) continue;
      if (inside(q.rings, u, v) && (!best || q.area < best.area)) best = q;
    }
    return best;
  };
  const pts = new Map();
  let drag = null, lastTap = null, pinch = null;
  const rel = (e) => {
    const r = canvas.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  };
  canvas.addEventListener("pointerdown", (e) => {
    const [x, y] = rel(e);
    pts.set(e.pointerId, { x, y });
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic events */ }
    anim = null;
    if (pts.size === 1) drag = { moved: 0 };
    else if (pts.size === 2) {
      const [a, b] = [...pts.values()];
      drag = { moved: 99 };
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2 };
      onHover(null, 0, 0);
    }
  });
  canvas.addEventListener("pointermove", (e) => {
    const [x, y] = rel(e);
    const p = pts.get(e.pointerId);
    if (!p) {
      if (e.pointerType === "mouse") {
        const q = pick(x, y);
        if (q !== hovered) { hovered = q; schedule(); }
        canvas.style.cursor = q ? "pointer" : "grab";
        onHover(q, x, y);
      }
      return;
    }
    const dx = x - p.x, dy = y - p.y;
    p.x = x;
    p.y = y;
    if (pinch && pts.size >= 2) {
      const [a, b] = [...pts.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y), cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2;
      if (pinch.d > 0 && d > 0) zoomAt(cx, cy, Math.log2(d / pinch.d));
      panBy(cx - pinch.cx, cy - pinch.cy);
      pinch = { d, cx, cy };
      return;
    }
    if (drag) {
      drag.moved += Math.abs(dx) + Math.abs(dy);
      if (drag.moved > TAP_PX) {
        canvas.classList.add("dragging");
        onHover(null, 0, 0);
        panBy(dx, dy);
      }
    }
  });
  const release = (e) => {
    const [x, y] = rel(e);
    pts.delete(e.pointerId);
    if (pts.size < 2) pinch = null;
    if (pts.size > 0) return;
    canvas.classList.remove("dragging");
    const tap = drag && drag.moved <= TAP_PX && e.type === "pointerup";
    drag = null;
    if (!tap) return;
    const now = performance.now();
    if (lastTap && now - lastTap.t < DOUBLE_MS && Math.hypot(x - lastTap.x, y - lastTap.y) < 14) {
      lastTap = null;
      zoomStep(1, x, y);
      return;
    }
    lastTap = { t: now, x, y };
    onPick(pick(x, y));
  };
  canvas.addEventListener("pointerup", release);
  canvas.addEventListener("pointercancel", release);
  canvas.addEventListener("pointerleave", () => {
    if (pts.size) return;
    if (hovered) { hovered = null; schedule(); }
    onHover(null, 0, 0);
  });
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const [x, y] = rel(e);
    const k = e.deltaMode === 1 ? 0.05 : e.deltaMode === 2 ? 1 : 0.0022;
    zoomAt(x, y, -e.deltaY * k);
  }, { passive: false });

  new ResizeObserver(() => resize()).observe(host);

  return {
    canvas,
    resize,
    draw: schedule,
    setZones(list) { zones = list; hovered = null; selected = null; schedule(); },
    setSelected(q) { selected = q; schedule(); },
    setShowTiles(v) { showTiles = !!v; schedule(); },
    setBlank(v) { blank = !!v; schedule(); },
    fit, flyTo, zoomStep, panBy, zoomFor,
    get zoom() { return zoom; },
    get size() { return [W, H]; },
    get view() { return [cu, cv, zoom]; },
  };
}
