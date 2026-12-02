// Shared building blocks for the city and state panels (both render into #city-panel).
import { compact, dollars, esc, int, money, pct, yieldValue } from "../format.js";
import { icon, glyph } from "./icon.js";
import { riquadroSostieni } from "../ext/custodi/sostieni.js";

// Industry → a "district" glyph: SVG icons i-<key> from icons.js; these emoji are only the fallback.
export const DISTRICT_ICON = {
  agriculture: "🌾", mining: "⛏️", construction: "🏗️", manufacturing: "🏭", wholesale: "📦", retail: "🛍️",
  transportation: "🚢", utilities: "⚡", information: "📡", finance: "🏦", real_estate: "🏘️", professional: "🔬",
  management: "🏢", admin: "🗂️", education: "🎓", health: "🏥", arts: "🎭", accommodation: "🍽️", other: "🔧",
  public_admin: "🏛️",
};

const panelEl = () => document.getElementById("city-panel");

// Yield tiles; `ranks` (optional) adds "#3 of 49" under each.
export function yieldGrid(nation, yields, ranks = null, rankOf = 0) {
  return nation.yields
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      const label = y.key === "gold" ? "PIL" : y.label;
      return `<div class="yield-tile" title="${esc(y.label)}${y.key === "gold" ? " (PIL)" : ""}: ${esc(y.description || "")}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(label)}</div>
        ${r ? `<div class="rank" title="Posizione tra le ${rankOf} regioni (1 = la più grande)">${r}ª di ${rankOf}</div>` : ""}</div>`;
    })
    .join("");
}

// One "value ▲ US value" row. higherIsGood: true / false / null (neutral).
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood) {
  let cmp = "";
  if (v != null && nv != null && nv !== 0) {
    const ratio = v / nv;
    const cls = Math.abs(ratio - 1) < 0.03 || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    // Within 3% of the U.S. value reads as level: no arrow, no colour (the colour uses the same band).
    const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}">${arrow} Italia ${fmt(nv)}</span>`;
  }
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${esc(label)}</span><span><b>${fmt(v)}</b>${cmp}</span></div>`;
}

// Italian edition: rows only for the figures Italy has (a row of dashes says nothing).
export function amenities(o, n) {
  const perM2 = (x) => (x == null ? "–" : `${dollars(x)}/m²`);
  const rentM2 = (x) => (x == null ? "–" : `${x.toFixed(2).replace(".", ",")} €/m²`);
  const mins = (x) => (x == null ? "–" : `${x.toFixed(0)} min`);
  const rows = [
    ["unemployment", "😐", "Disoccupazione", o.unemployment, n.unemployment, (x) => pct(x), false],
    ["unemployment", "💼", "Tasso di occupazione 25-64", o.employment_rate, n.employment_rate, (x) => pct(x), true],
    ["l-income-eur", "💶", "Reddito per contribuente", o.median_income, n.median_income, dollars, true],
    ["l-poverty", "🥣", "Persone in famiglie a basso reddito", o.low_income, n.low_income, (x) => pct(x), false],
    ["l-home", "🏠", "Valore delle case (OMI 2026)", o.home_value, n.home_value, perM2, null],
    ["l-homeownership", "🔑", "Affitto al mese (OMI 2026)", o.median_rent, n.median_rent, rentM2, false],
    ["l-degrees", "🎓", "Laureati 25-64 (2023)", o.graduates, n.graduates, (x) => pct(x), true],
    ["l-broadband", "📡", "Famiglie raggiunte dalla fibra", o.broadband, n.broadband, (x) => pct(x), true],
    ["l-commute", "🚗", "Tempo per andare al lavoro (2011)", o.commute, n.commute, mins, false],
    ["l-over65", "🧓", "Over 65", o.over65, n.over65, (x) => pct(x), null],
    ["l-foreign-born", "🌍", "Residenti stranieri", o.foreign_born, n.foreign_born, (x) => pct(x), null],
  ];
  return rows.filter((r) => r[3] != null).map((r) => statRow(...r)).join("");
}

export const hasYields = (y) => !!y && Object.values(y).some((v) => v != null);
export const hasJobs = (o) => !!o?.jobs && Object.values(o.jobs).some((v) => v > 0);

// Workforce by industry with location quotients vs. the nation ("specialisation"). limit = max rows (0 = all).
export function industries(o, nation, limit = 0) {
  const n = nation.nation;
  const total = o.employed || 1;
  const nTotal = n.employed || 1;
  let rows = Object.entries(o.jobs || {})
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1]);
  if (limit) rows = rows.slice(0, limit);
  if (!rows.length) return `<p class="muted">Nessun dato sui settori.</p>`;
  const maxShare = rows[0][1] / total;
  return rows
    .map(([k, v]) => {
      const share = v / total;
      const nShare = (n.jobs?.[k] || 0) / nTotal;
      const lq = nShare > 0 ? share / nShare : 1;
      const lqT = lq.toFixed(1).replace(".", ",");
      const tip = `Quota di occupati ${lqT}× quella nazionale`;
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${lqT}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${lqT}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${icon(`i-${k}`, DISTRICT_ICON[k] || "•")}</span>
        <span>${esc(nation.industries?.[k] || k)}${badge}</span><span class="n">${compact(v)} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
}

export const gdpRow = (o) =>
  o.gdp != null
    ? `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}PIL${o.gdp_year ? ` (${o.gdp_year})` : ""}</span><span><b>${money(o.gdp)}</b>${
        o.population ? `<span class="cmp">${money(o.gdp / o.population)} per abitante</span>` : ""}</span></div>`
    : "";

// " · ▲ 3.4% since 2021" from growth / growth_years (cities and states), compared with the U.S. in the tooltip.
// Empty when growth is missing (null means "not measured", never zero).
// The change between the growth years, from the yearly series when it has both ends (growth itself is stored rounded
// to four decimals, so rounding it again to one decimal can differ from the series' own figure), else growth.
export function exactGrowth(o) {
  const yrs = Array.isArray(o?.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const s = o?.pop_series;
  if (yrs && s && Number.isFinite(s[yrs[0]]) && Number.isFinite(s[yrs[1]]) && s[yrs[0]] > 0) return s[yrs[1]] / s[yrs[0]] - 1;
  return Number.isFinite(o?.growth) ? o.growth : null;
}

export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  o = { ...o, growth: exactGrowth(o) };
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const p = (g) => `${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toFixed(1).replace(".", ",")}%`;
  const period = yrs ? `${yrs[0]}–${yrs[1]}` : "negli ultimi anni";
  const us = Number.isFinite(n?.growth) ? ` (Italia ${p(n.growth)})` : "";
  const tip = `Variazione dei residenti ${period} (ISTAT, 1° gennaio): ${p(o.growth)}${us}`;
  const cls = o.growth >= 0 ? "good" : "bad";
  if (Math.abs(o.growth) < 0.0005) return ` · <span class="growth" title="${esc(tip)}">≈ 0,0%${yrs ? ` dal ${yrs[0]}` : ""}</span>`;
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} ${Math.abs(o.growth * 100).toFixed(1).replace(".", ",")}%${
    yrs ? ` <span class="since">dal ${yrs[0]}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> abitanti${o.employed != null ? ` · <span title="Occupati nel luogo di lavoro (Eurostat, conti regionali)">${int(o.employed)} occupati</span>` : ""}${extra}</div>`;

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${spec.kind === "state" ? "Regione" : "Città"}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="Chiudi il pannello (Esc)" title="Chiudi (Esc)">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${spec.kind === "state" ? "Regione" : "Città"}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    ${riquadroSostieni(spec.kind === "state" ? "regione" : "citta")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>Almanacco ›</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
