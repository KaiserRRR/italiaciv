// "Prezzi delle case": the OMI zones of the Agenzia delle Entrate (omi.json, built by pipeline/build/omi.py), each
// filled by its home sale price (€/m², the middle of the zone's min-max range for its reference home type) on the home
// lens ramp, with its outline; from the city view zoom in, the price written inside the zones big enough to hold it.
// Hover a zone for its name, band, sale and rent ranges of every home type. The file is ~10 MB, so it loads only when
// the switch is first turned on.
//
//   makeOmiLayers(app, on) → [fill layer (z 54, under roads and cities), label layer (z 69, over city tiles)]
import { esc } from "../../format.js";
import { css, rampColor } from "../../color.js";
import { RAMP, FASCIA, mid, n0, title, shortName } from "../quartieri/names.js";
import { drawBanners } from "../../render/banners.js";
import { drawPlaque } from "../../render/art/sites.js";
import { siteSize } from "./model.js";

// Colours follow the national distribution of zone prices (quantile breaks), so the cheap South and the dear North
// both show their differences; QB = the breaks, set when the data loads.
const QS = [0.02, 0.1, 0.25, 0.5, 0.75, 0.9, 0.98];
let QB = [400, 500, 650, 850, 1150, 1600, 2600];
const FILL_MIN_RPX = 7, LABEL_MIN_RPX = 34;

function tOf(v) {
  if (v <= QB[0]) return 0;
  for (let k = 1; k < QB.length; k++) if (v <= QB[k]) return (k - 1 + (v - QB[k - 1]) / (QB[k] - QB[k - 1])) / (QB.length - 1);
  return 1;
}
const priceColor = (v) => rampColor(RAMP, tOf(v));
const keyOf = (z) => `${z.c}|${z.z}`;
const range = (a, b) => (a && b ? `${n0(a)}–${n0(b)} €` : "–");

function prepare(data) {
  const zones = [];
  const vs = (data?.zones || []).map((z) => mid(z.b)).filter(Boolean).sort((a, b) => a - b);
  if (vs.length > 100) QB = QS.map((q) => Math.round(vs[Math.min(vs.length - 1, Math.floor(q * vs.length))] / 10) * 10);
  for (const z of data?.zones || []) {
    if (!z.p?.length) continue;
    const path = new Path2D();
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, best = null, bestA = 0, bestR = null;
    z.p = z.p.map((e) => {
      // integers in tenths of a map unit: the first point absolute, then deltas (omi.py)
      const r = new Float32Array(e.length);
      let x = 0, y = 0;
      for (let k = 0; k < e.length; k += 2) { x += e[k]; y += e[k + 1]; r[k] = x / 10; r[k + 1] = y / 10; }
      return r;
    });
    for (const r of z.p) {
      path.moveTo(r[0], r[1]);
      let a = 0, cx = 0, cy = 0;
      for (let k = 2; k < r.length; k += 2) path.lineTo(r[k], r[k + 1]);
      path.closePath();
      for (let k = 0; k < r.length; k += 2) {
        const x = r[k], y = r[k + 1];
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        const nx = r[(k + 2) % r.length], ny = r[(k + 3) % r.length], f = x * ny - nx * y;
        a += f; cx += (x + nx) * f; cy += (y + ny) * f;
      }
      if (Math.abs(a) > bestA && a) { bestA = Math.abs(a); best = [cx / (3 * a), cy / (3 * a)]; bestR = r; }
    }
    if (best && !inside([bestR], best[0], best[1])) best = interior(bestR, best[1]);
    const v = mid(z.b);
    zones.push({ z, path, bbox: [x0, y0, x1, y1], label: best, area: bestA / 2, v, rgb: v ? priceColor(v) : null });
  }
  return zones;
}

// Clip to the land hexes in view: the OMI outlines follow the real coast, the map's coast is made of hexes.
function clipLand(ctx, w, cells) {
  const g = w.grid, K = g.corners;
  ctx.beginPath();
  for (const i of cells || []) {
    if (w.water[i]) continue;
    const x = g.cx(i), y = g.cy(i);
    ctx.moveTo(x + K[0][0] * 1.01, y + K[0][1] * 1.01);
    for (let k = 1; k < 6; k++) ctx.lineTo(x + K[k][0] * 1.01, y + K[k][1] * 1.01);
    ctx.closePath();
  }
  ctx.clip();
}

// A point inside a ring whose centroid falls outside it (a crescent, an L): the middle of the widest span of the
// horizontal line through the centroid.
function interior(r, y) {
  const xs = [];
  for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
    const xi = r[i], yi = r[i + 1], xj = r[j], yj = r[j + 1];
    if ((yi > y) !== (yj > y)) xs.push(((xj - xi) * (y - yi)) / (yj - yi) + xi);
  }
  xs.sort((a, b) => a - b);
  let best = null, bw = 0;
  for (let k = 0; k + 1 < xs.length; k += 2) if (xs[k + 1] - xs[k] > bw) { bw = xs[k + 1] - xs[k]; best = [(xs[k] + xs[k + 1]) / 2, y]; }
  return best;
}

function inside(rings, x, y) {
  let c = false;
  for (const r of rings) {
    for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
      const xi = r[i], yi = r[i + 1], xj = r[j], yj = r[j + 1];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
  }
  return c;
}

export function makeOmiLayers(app, on) {
  const st = { data: undefined, zones: [], ver: 0, loading: false };
  const ensure = () => {
    if (st.data !== undefined || st.loading || !on.omi) return;
    st.loading = true;
    app.loadData("omi").then((d) => {
      st.data = d || null;
      st.zones = prepare(d);
      st.byKey = new Map(st.zones.map((q) => [keyOf(q.z), q]));
      st.ver++;
      app.requestDraw();
    }, () => { st.data = null; });
  };
  st.hi = null;
  st.hov = null;
  st.byKey = new Map();
  app.omiMap = {
    // the City view's zone list: hover lights a zone up on the map, click frames it
    highlight(key) { if (st.hi !== key) { st.hi = key; app.requestDraw(); } },
    focus(key) {
      const q = st.byKey.get(key);
      if (!q) return;
      const b = q.bbox, pad = (b[2] - b[0] + b[3] - b[1]) * 0.6 + 4;
      app.fitBounds(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad, { ms: 650 });
    },
  };
  // The city banners are drawn over this cached layer every frame, so a price label under one would be hidden. Lay
  // them out for the live camera, as main.js will, in a 1×1 canvas (bannerFocus.js does the same), and return their
  // boxes in this canvas's css px. Share images and the idle warm-up of other zooms get none.
  const probe = document.createElement("canvas");
  probe.width = probe.height = 1;
  const pctx = probe.getContext("2d");
  const bannerBoxes = (o) => {
    const cam = app.cam;
    if (o.snapshot || !cam?.view || !app.state || Math.abs(cam.scale / o.s - 1) > 1e-3) return [];
    pctx.setTransform(o.dpr || 1, 0, 0, o.dpr || 1, 0, 0);
    const hits = drawBanners(pctx, cam, app.w, app.state, app.data?.nation?.yields || [], app.data?.nation);
    const v = cam.view();
    const [ox, oy] = o.toScreen(v.x0, v.y0);
    return hits.map((h) => [h.x + ox - 4, h.y + oy - 8, h.x + ox + h.w + 4, h.y + oy + h.h + 8]); // + the pointer
  };
  // The ports, airports, forts and wonders drawn under this layer (layers.js, via app.mapArt), and the name plates
  // of the forts and wonders (same spot and size as layers.js plaques()), in css px: the labels keep off them.
  const siteBoxes = (ctx, vp, o) => {
    const out = [];
    const scale = Math.min(1.2, 0.85 + o.Rpx / 200), pad = 90 / vp.s;
    for (const l of app.mapArt?.layers || []) {
      if (!["hubs", "forts", "wonders"].includes(l.id) || typeof l.list !== "function" || (l.visible && !l.visible())) continue;
      for (const it of l.list(o.Rpx)) {
        if (it.x < vp.x0 - pad || it.x > vp.x1 + pad || it.y < vp.y0 - pad || it.y > vp.y1 + pad) continue;
        const [sx, sy] = o.toScreen(it.x, it.y);
        const size = siteSize(it, o.Rpx);
        out.push([sx - size / 2, sy - size / 2, sx + size / 2, sy + size / 2]);
        const plate = l.id === "wonders" || (l.id === "forts" && o.Rpx >= 60 && it.tier === "major");
        const text = plate ? it.data?.short || it.data?.name : "";
        if (text) out.push(drawPlaque(ctx, text, sx, sy + size * 0.42, { scale, measureOnly: true }));
      }
    }
    return out;
  };
  const view = (vp) => st.zones.filter((q) => q.bbox[2] > vp.x0 && q.bbox[0] < vp.x1 && q.bbox[3] > vp.y0 && q.bbox[1] < vp.y1);
  const commune = (code) => st.data?.names?.[code] || null;

  const fill = {
    id: "omi", z: 54, minRpx: FILL_MIN_RPX,
    visible: () => { ensure(); const v = !!on.omi && st.zones.length > 0; legend(v); return v; },
    sig: () => `omi${st.ver}`,
    draw(ctx, vp, w, o) {
      const s = vp.s;
      const list = view(vp);
      clipLand(ctx, w, o.cells);
      ctx.globalAlpha = o.lens ? 0.4 : 0.66;
      for (const q of list) {
        if (!q.rgb) continue;
        ctx.fillStyle = css(q.rgb);
        ctx.fill(q.path, "evenodd");
      }
      ctx.globalAlpha = 1;
      ctx.lineJoin = "round";
      ctx.strokeStyle = "rgba(255,250,235,.55)";
      ctx.lineWidth = Math.max(0.6, Math.min(1.4, o.Rpx * 0.025)) / s;
      for (const q of list) ctx.stroke(q.path);
    },
  };

  const labels = {
    // on top of everything (z 69): the zones over the city tiles, the outline of the zone under the pointer or picked
    // in the City view list, the price labels; and the hit test, so a zone answers even under a city tile
    id: "omi-labels", z: 69, minRpx: FILL_MIN_RPX,
    visible: () => !!on.omi && st.zones.length > 0,
    sig: () => `omil${st.ver}|${st.hi}|${st.hov}`,
    hit(x, y) {
      if (!on.omi) return null;
      let found = null;
      for (const q of st.zones) {
        const b = q.bbox;
        if (x < b[0] || x > b[2] || y < b[1] || y > b[3]) continue;
        if (inside(q.z.p, x, y)) { found = q; break; }
      }
      // the zone under the pointer is outlined on the map, so you see where it ends
      const key = found ? keyOf(found.z) : null;
      if (key !== st.hov) { st.hov = key; app.requestDraw(); }
      return found ? { kind: "omi", data: found } : null;
    },
    click(it) {
      const z = it?.data?.z;
      if (!z || !app.quartieri) return false;
      app.quartieri.open(z.c, { zona: z.z });
      return true;
    },
    tooltip(it) {
      const q = it.data, z = q.z;
      const name = commune(z.c);
      const lines = [
        `<b>${esc(title(z.d) || `Zona ${z.z}`)}</b>`,
        `<span class="muted">${esc(name ? `${name} · ` : "")}${esc(FASCIA[z.f] || z.f)} · zona OMI ${esc(z.z)}</span>`,
      ];
      if (q.v) lines.push(`Compravendita <b>${range(z.b[0], z.b[1])}/m²</b> <span class="muted">(${esc(z.t.toLowerCase())})</span>`);
      if (z.r?.[0]) lines.push(`Affitto <b>${z.r[0].toFixed(1).replace(".", ",")}–${z.r[1].toFixed(1).replace(".", ",")} €/m² al mese</b>`);
      const others = (z.rows || []).filter((r) => !(r[0] === z.t && r[1] === "NORMALE"));
      if (others.length) {
        lines.push(`<span class="muted">${others.slice(0, 5).map((r) =>
          `${esc(r[0])} ${esc(r[1].toLowerCase())}: ${range(r[2], r[3])}/m²`).join("<br>")}</span>`);
      }
      lines.push(`<span class="muted">Agenzia delle Entrate, ${esc(st.data?.vintage || "OMI")}. Quotazioni indicative, non prezzi di vendita.</span>`);
      if (app.quartieri) lines.push(`<span class="muted">Clicca per aprire i quartieri di ${esc(name || "questo comune")}</span>`);
      return lines.join("<br>");
    },
    draw(ctx, vp, w, o) {
      const s = vp.s;
      // the city art hides the zones under it: show them through, lighter, on the city tiles
      const cityCells = (o.cells || []).filter((i) => w.cityByCell?.has(i));
      if (cityCells.length) {
        ctx.save();
        clipLand(ctx, { grid: w.grid, water: [] }, cityCells);
        ctx.globalAlpha = 0.38;
        for (const q of view(vp)) {
          if (!q.rgb) continue;
          ctx.fillStyle = css(q.rgb);
          ctx.fill(q.path, "evenodd");
        }
        ctx.globalAlpha = 1;
        ctx.strokeStyle = "rgba(255,250,235,.7)";
        ctx.lineWidth = 1 / s;
        for (const q of view(vp)) ctx.stroke(q.path);
        ctx.restore();
      }
      const hv = st.hov && st.byKey.get(st.hov);
      if (hv && hv.z.c && (!st.hi || st.hi !== st.hov)) {
        ctx.lineJoin = "round";
        ctx.strokeStyle = "rgba(8,12,16,.9)";
        ctx.lineWidth = 5 / s;
        ctx.stroke(hv.path);
        ctx.strokeStyle = "#fff6dc";
        ctx.lineWidth = 2.2 / s;
        ctx.stroke(hv.path);
      }
      if (o.Rpx < LABEL_MIN_RPX) return;
      const fs = Math.round(Math.max(10, Math.min(12, o.Rpx * 0.14)));
      const H = fs + 8;
      const W = (vp.x1 - vp.x0) * s, Hs = (vp.y1 - vp.y0) * s;
      o.screen();
      const placed = [...bannerBoxes(o), ...siteBoxes(ctx, vp, o)];
      ctx.font = `700 ${fs}px system-ui, sans-serif`;
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      const hq = st.hi && st.byKey.get(st.hi);
      if (hq) { // the zone hovered in the City view list
        o.world();
        ctx.lineJoin = "round";
        ctx.strokeStyle = "rgba(8,12,16,.9)";
        ctx.lineWidth = 6 / s;
        ctx.stroke(hq.path);
        ctx.strokeStyle = "#ffe27a";
        ctx.lineWidth = 3 / s;
        ctx.stroke(hq.path);
        o.screen();
      }
      const list = view(vp).filter((q) => q.v && q.label).sort((a, b) => (hq === b) - (hq === a) || b.area - a.area);
      for (const q of list) {
        const price = `${n0(q.v >= 1000 ? Math.round(q.v / 50) * 50 : Math.round(q.v / 10) * 10)} €`;
        const named = `${shortName(q.z.d)} · ${price}`;
        // the name when the zone has room for it, else the price alone; never a label the zone cannot hold
        let txt = named, tw = ctx.measureText(named).width;
        if (q !== hq && q.area * s * s < (tw + H + 4) * H * 2.2) { txt = price; tw = ctx.measureText(price).width; }
        const cw = tw + H + 4;
        if (q !== hq && q.area * s * s < cw * H * 2.2) continue;
        const [lx, ly] = q.label;
        const cell = w.grid.cellAt(lx, ly);
        if (q !== hq && (cell == null || cell < 0 || w.water[cell] || w.cityByCell?.has(cell))) continue;
        const [sx, sy] = o.toScreen(lx, ly);
        const x0 = sx - cw / 2, y0 = sy - H / 2;
        if (x0 < 2 || y0 < 2 || x0 + cw > W - 2 || y0 + H > Hs - 2) continue;
        if (placed.some((r) => x0 < r[2] + 4 && x0 + cw + 4 > r[0] && y0 < r[3] + 3 && y0 + H + 3 > r[1])) continue;
        placed.push([x0, y0, x0 + cw, y0 + H]);
        ctx.fillStyle = "rgba(14,20,26,.88)";
        ctx.beginPath();
        ctx.roundRect(x0, y0, cw, H, H / 2);
        ctx.fill();
        ctx.strokeStyle = q === hq ? "#ffe27a" : "rgba(255,250,235,.35)";
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillStyle = css(q.rgb);
        ctx.beginPath();
        ctx.arc(x0 + H / 2, sy, H * 0.27, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#fff6dc";
        ctx.fillText(txt, x0 + H - 1, sy + 0.5);
      }
    },
  };

  // A legend panel beside the lens legend while the layer is on: the ramp, its ticks and the source.
  let lg = null;
  function legend(show) {
    if (!lg) {
      if (!show) return;
      lg = document.createElement("div");
      lg.className = "panel legend omi-legend";
      lg.setAttribute("role", "group");
      lg.setAttribute("aria-label", "Legenda dei prezzi delle case");
      const stops = RAMP.map((c, k) => `${css(c)} ${(k / (RAMP.length - 1)) * 100}%`).join(",");
      const pos = (v) => tOf(v) * 100;
      const TICKS = [QB[0], QB[2], QB[3], QB[4], QB[6]];
      lg.innerHTML = `<div class="omi-lg-t"><b>Prezzi delle case</b> <span>€/m², compravendita</span></div>
        <div class="omi-lg-bar" style="background:linear-gradient(90deg,${stops})"></div>
        <div class="omi-lg-ticks">${TICKS.map((v) => `<span style="left:${pos(v)}%">${n0(v)}${v === TICKS[TICKS.length - 1] ? "+" : ""}</span>`).join("")}</div>
        <div class="omi-lg-s">Zone OMI dell'Agenzia delle Entrate, 1° semestre 2026: ogni colore copre lo stesso numero di zone in Italia. Passa su una zona per nome, affitti e dettagli.</div>`;
      (document.getElementById("lens-area") || document.body).prepend(lg);
    }
    if (lg.hidden === !show) return;
    lg.hidden = !show;
  }

  return [fill, labels];
}
