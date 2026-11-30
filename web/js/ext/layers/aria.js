// "Qualità dell'aria": the air quality monitoring stations (aria.json, built by pipeline/build/aria.py), each a dot
// coloured by how many times its latest annual mean exceeds the WHO 2021 guideline (PM2.5, else PM10, else NO2).
// Hover a station for its three pollutants against the WHO guideline and the EU limit, and the change in ten years.
// The file loads only when the switch is first turned on.
//
//   makeAriaLayers(app, on) → [dots layer (z 70, over the house-price zones, so a station answers before its zone)]
import { esc } from "../../format.js";
import { css, parseHex, rampColor } from "../../color.js";

// × the WHO guideline: 1 (green) … 2 … 4 … 6+ (deep red)
const RAMP = ["#4fb36a", "#c9d25a", "#f2b23f", "#e8743a", "#c83a3a", "#7a1f4a"].map(parseHex);
const STEPS = [1, 2, 3, 4, 5, 6];
const ORDER = ["pm25", "pm10", "no2"];

const n1 = (v) => (v == null ? "–" : String(Math.round(v * 10) / 10).replace(".", ","));
const ratioColor = (r) => rampColor(RAMP, Math.max(0, Math.min(1, (r - 1) / (STEPS[STEPS.length - 1] - 1))));
const title = (s) => (s || "").toLowerCase().replace(/(^|[\s\-'(/.])(\p{L})/gu, (m, a, c) => a + c.toUpperCase());

export function makeAriaLayers(app, on) {
  const st = { data: undefined, loading: false, ver: 0 };
  const ensure = () => {
    if (st.data !== undefined || st.loading || !on.aria) return;
    st.loading = true;
    app.loadData("aria").then((d) => {
      st.data = d || null;
      for (const s of d?.stations || []) {
        const pol = ORDER.find((p) => s[p]);
        s._pol = pol;
        s._r = pol ? s[pol][0] / d.limits[pol].who : null;
        s._rgb = s._r != null ? ratioColor(s._r) : null;
      }
      st.ver++;
      legend(!!on.aria);
      app.requestDraw();
    }, () => { st.data = null; });
  };

  const dots = {
    id: "aria", z: 70, minRpx: 2.5,
    visible: () => { ensure(); const v = !!on.aria && !!st.data?.stations?.length; legend(v); return v; },
    sig: () => `aria${st.ver}`,
    draw(ctx, vp, w, o) {
      const s = vp.s;
      // big enough to read over the map art: a coloured disc in a dark ring with a light rim
      const rp = Math.max(4, Math.min(11, o.Rpx * 0.16)), r = rp / s;
      const list = st.data.stations.filter((p) => p._rgb && p.x > vp.x0 - r && p.x < vp.x1 + r && p.y > vp.y0 - r && p.y < vp.y1 + r)
        .sort((a, b) => a._r - b._r); // the worst on top
      for (const p of list) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, r + 2.2 / s, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255,250,235,.9)";
        ctx.fill();
        ctx.beginPath();
        ctx.arc(p.x, p.y, r + 1 / s, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(10,14,18,.9)";
        ctx.fill();
        ctx.beginPath();
        ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
        ctx.fillStyle = css(p._rgb);
        ctx.fill();
      }
    },
    hit(x, y, Rpx) {
      if (!on.aria || !st.data) return null;
      const scale = (Rpx || 10) / app.w.grid.R; // css px per map unit
      const r2 = (13 / scale) ** 2;
      let best = null, bd = r2;
      for (const p of st.data.stations) {
        const d = (p.x - x) ** 2 + (p.y - y) ** 2;
        if (d < bd) { bd = d; best = p; }
      }
      return best ? { kind: "aria", data: best } : null;
    },
    tooltip(it) {
      const p = it.data, L = st.data.limits;
      const lines = [`<b>${esc(title(p.n))}</b>`,
        `<span class="muted">Stazione ${esc((p.z || "").toLowerCase())}${p.k ? `, ${esc(p.k.toLowerCase())}` : ""}</span>`];
      for (const pol of ORDER) {
        const v = p[pol];
        if (!v) continue;
        const [val, year, old] = v;
        const x = val / L[pol].who;
        const trend = old != null ? ` <span class="muted">(${n1(old)} nel ${year - 10})</span>` : "";
        lines.push(`${L[pol].label} <b>${n1(val)} µg/m³</b> nel ${year}: ${x >= 1.05 ? `${n1(x)} volte` : "entro"} il valore OMS (${L[pol].who})${val > L[pol].eu ? ", <b>sopra il limite di legge</b>" : ""}${trend}`);
      }
      lines.push(`<span class="muted">ISPRA e SNPA, medie annuali. Valore guida OMS 2021; limite UE: PM2,5 25, PM10 40, NO₂ 40 µg/m³.</span>`);
      return lines.join("<br>");
    },
  };

  let lg = null;
  function legend(show) {
    if (!lg) {
      if (!show || !st.data) return;
      lg = document.createElement("div");
      lg.className = "panel legend omi-legend";
      lg.setAttribute("role", "group");
      lg.setAttribute("aria-label", "Legenda della qualità dell'aria");
      const stops = RAMP.map((c, k) => `${css(c)} ${(k / (RAMP.length - 1)) * 100}%`).join(",");
      lg.innerHTML = `<div class="omi-lg-t"><b>Qualità dell'aria</b> <span>volte il valore guida OMS</span></div>
        <div class="omi-lg-bar" style="background:linear-gradient(90deg,${stops})"></div>
        <div class="omi-lg-ticks">${STEPS.map((v, k) => `<span style="left:${(k / (STEPS.length - 1)) * 100}%">${v === 1 ? "≤1" : v === 6 ? "6+" : v}×</span>`).join("")}</div>
        <div class="omi-lg-s">Stazioni di misura ISPRA e SNPA, ultima media annuale di PM2,5 (o PM10, o NO₂ dove manca). Valori guida OMS 2021: PM2,5 5, PM10 15, NO₂ 10 µg/m³.</div>`;
      (document.getElementById("lens-area") || document.body).prepend(lg);
    }
    if (lg.hidden === !show) return;
    lg.hidden = !show;
  }

  return [dots];
}
