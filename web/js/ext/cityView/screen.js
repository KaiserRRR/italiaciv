// The city screen: a docked dashboard (a bottom sheet on phones) with the header (and its city-type badge),
// Citizens (figure rows from citizens.json), Districts (districts.json + military.json), Economy, Workforce,
// Resources and Compare. Plain HTML strings + inline SVG charts; render(el, model, handlers) fills `el`. The
// citizens and districts files load on demand (h.loadData) and fill their sections when they arrive.
import { dollars, esc, int, pct, num } from "../../format.js";
import { compact, money, popShort, yieldValue } from "./fmt.js";
import { icon, glyph } from "../../ui/icon.js";
import { css } from "../../color.js";
import { isCapital } from "../../world.js";
import { sparkline, meter, bar } from "./charts.js";
import { popSeries, rankCount, resourceValue, LAND } from "./model.js";
import { citizensHtml, mountCitizens } from "./citizens.js";
import { badgeHtml, cityDistricts, districtsHtml } from "./districts.js";
import { exactGrowth } from "../../ui/infoPanel.js";

const TABS = [
  ["citizens", "Cittadini", "pop"],
  ["districts", "Distretti", "l-developed"],
  ["economy", "Economia", "y-gold"],
  ["workforce", "Lavoro", "y-production"],
  ["resources", "Risorse", "resources"],
  ["compare", "Confronto", "layers"],
];

const signed = (g, d = 1) => (g == null ? "–" : `${g >= 0 ? "+" : "−"}${num(Math.abs(g * 100), d)}%`);
const rankCache = new WeakMap();
function countOf(cities, key) {
  let m = rankCache.get(cities);
  if (!m) rankCache.set(cities, (m = new Map()));
  if (!m.has(key)) m.set(key, rankCount(cities, key));
  return m.get(key);
}

function rankBadge(rank, of, label, tip) {
  if (rank == null) return "";
  const tier = rank <= 10 ? "gold" : rank <= 50 ? "silver" : "bronze";
  return `<div class="cv-rank ${tier}" title="${esc(tip || `${label}: ${rank}ª di ${of} città (1 = il valore più alto)`)}">
    <span class="cv-medal">#${rank}</span><span class="cv-rank-l">${esc(label)}</span></div>`;
}

function lqBadge(lq) {
  if (lq == null) return "";
  const tip = `Quoziente di localizzazione: questa quota è ${num(lq, 2)} volte quella italiana`;
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(tip)}">×${num(lq, 1)}</span>`;
}

function medallion(id, fallback, bg, size = 18) {
  return `<span class="cv-med" style="--bg:${esc(bg)}">${icon(id, fallback, { size })}</span>`;
}

// --- header --------------------------------------------------------------------------------------------------------
function header(m) {
  const c = m.city, n = m.nation.nation;
  const cities = m.cityList;
  const col = css(m.stateRGB);
  const chips = m.states.map((s) => (s.index >= 0
    ? `<button class="chip" data-state="${s.index}" title="Apri ${esc(s.name)}">${esc(s.abbr)}</button>`
    : `<span class="chip">${esc(s.abbr)}</span>`)).join("");
  const g = exactGrowth(c);
  const yrs = Array.isArray(c.growth_years) ? c.growth_years : null;
  const growth = g == null ? "" : `<span class="cv-growth ${g >= 0 ? "good" : "bad"}" title="Variazione dei residenti ${yrs ? `${yrs[0]}–${yrs[1]}` : ""} (ISTAT, al 1° gennaio). Italia: ${signed(n.growth)}">${g >= 0 ? "▲" : "▼"} ${num(Math.abs(g * 100), 1)}%${yrs ? ` <small>dal ${yrs[0]}</small>` : ""}</span>`;
  const perCap = c.gdp != null && c.population ? c.gdp / c.population : null;
  const r = c.ranks || {};
  const N = (k) => countOf(cities, k);
  return `
  <div class="sheet-grip cv-grip" aria-hidden="true"></div>
  <header class="cv-head" style="--sc:${col}">
    <div class="cv-ribbon" aria-hidden="true"></div>
    <button class="icon-btn cv-close" data-close aria-label="Chiudi la vista città (Esc)" title="Torna alla mappa (Esc)">${icon("close", "✕", { size: 13 })}</button>
    <div class="cv-kind">Vista città · Sistema locale del lavoro</div>
    <div class="cv-title">
      <div class="cv-crest" aria-hidden="true"><span>${esc(popShort(c.population))}</span></div>
      <div class="cv-tt">
        <h2 class="cv-name" tabindex="-1">${isCapital(c) ? `<span class="cv-cap" title="Capitale">★</span> ` : ""}${esc(c.name)}</h2>
        <div class="cv-full">${esc(c.full || "")}</div>
        <div class="cv-typeslot" data-ctype></div>
        ${chips ? `<div class="chips">${chips}</div>` : ""}
      </div>
    </div>
    <div class="cv-headline">
      <div class="cv-big"><span class="lbl">${icon("pop", "👥", { size: 13 })} Popolazione</span><b>${int(c.population)}</b>${growth}</div>
      <div class="cv-big"><span class="lbl">${icon("y-gold", "💰", { size: 13 })} PIL${c.gdp_year ? ` ${c.gdp_year}` : ""}</span><b>${money(c.gdp)}</b>${
        perCap != null ? `<span class="cv-sub">${money(perCap)} per abitante</span>` : ""}</div>
    </div>
    <div class="cv-ranks" aria-label="Posizione tra le ${cities.length} città">
      ${rankBadge(r.population, N("population"), "Popolazione")}
      ${rankBadge(r.gdp ?? r.gold, N(r.gdp != null ? "gdp" : "gold"), "PIL")}
      ${rankBadge(r.gdp_per_capita, N("gdp_per_capita"), "PIL / abitante")}
      ${rankBadge(r.income, N("income"), "Reddito")}
      ${rankBadge(r.growth, N("growth"), "Crescita", r.growth != null ? `Crescita dei residenti: ${r.growth}ª di ${N("growth")} (1 = la crescita più alta)` : "")}
    </div>
  </header>
  <nav class="cv-tabs" aria-label="Sezioni della vista città">
    ${TABS.map(([id, label, ic]) => `<button type="button" data-tab="${id}">${icon(ic, "•", { size: 14 })}<span>${label}</span></button>`).join("")}
  </nav>`;
}

// --- citizens ------------------------------------------------------------------------------------------------------
function citizens(m) {
  const c = m.city, n = m.nation.nation;
  const series = popSeries(c);
  const ch = series.length >= 2 ? series.at(-1).value / series[0].value - 1 : null;
  // sub: the small line beside the value; by default the Italian value, left out when there is none. A figure
  // Italy does not have (null) gives no row at all.
  const row = (ic, fb, label, v, us, fmt, better, max, sub = us != null ? `Italia ${fmt(us)}` : "", tick = us) => v == null ? "" : `
    <div class="cv-stat">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${v == null ? "–" : fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
      ${meter(v, tick, max ?? Math.max(v || 0, us || 0) * 1.35, better)}
    </div>`;
  // Employed: no national figure to set beside a count, so the share of residents (and the Italian share).
  const empShare = c.employed != null && c.population > 0 ? c.employed / c.population : null;
  const usEmpShare = n.employed != null && n.population > 0 ? n.employed / n.population : null;
  const empSub = empShare == null ? ""
    : `${pct(empShare)} dei residenti${usEmpShare != null ? ` · Italia ${pct(usEmpShare)}` : ""}`;
  const multi = m.tiles.length > 1;
  const tilesNote = multi
    ? `Sulla mappa ogni esagono della città mostra i <b>residenti stimati</b> (≈, densità dei comuni × area dell'esagono, una stima) e
       l'<b>uso del suolo prevalente</b> (quota della terra dell'esagono)${m.residentsSum > 0
        ? `. Insieme ${/^(8|11|8\d|8\d\d)$/.test(String(m.tiles.length)) ? "gli" : "i"} ${m.tiles.length} esagoni contano circa ${compact(m.residentsSum)} persone secondo questa stima` : ""}.`
    : `Questa città sta in un solo esagono della mappa (circa ${compact(m.hexArea)} km²), mostrato col suo centro.`;
  return `
  <section class="cv-sec" id="cv-citizens" data-sec="citizens" aria-labelledby="cv-h-citizens">
    <h3 id="cv-h-citizens">${icon("pop", "👥", { size: 15 })}Cittadini</h3>
    <div class="cv-citizens" data-citizens>${citizensHtml(m, undefined)}</div>
    <h4 class="cv-h4">Popolazione</h4>
    <div class="cv-card">
      <div class="cv-card-h"><span>Popolazione ${series.length ? `${series[0].year}–${series.at(-1).year}` : ""}</span>${
        ch != null ? `<span class="${ch >= 0 ? "good" : "bad"}">${signed(ch)}</span>` : ""}</div>
      ${sparkline(series, { fmt: (v) => popShort(v), title: `Popolazione di ${c.name} per anno` })}
      <p class="cv-note">Residenti al 1° gennaio (ISTAT), nei confini di oggi del sistema locale del lavoro.</p>
    </div>
    <div class="cv-stats">
      ${row("pop", "👥", "Occupati nel luogo di lavoro", c.employed, null, int, null, c.population, empSub, usEmpShare != null ? usEmpShare * c.population : null)}
      ${row("unemployment", "😐", "Disoccupazione", c.unemployment, n.unemployment, (x) => pct(x), "low")}
      ${row("unemployment", "💼", "Tasso di occupazione 25-64", c.employment_rate, n.employment_rate, (x) => pct(x), "high", 1)}
      ${row("l-income-eur", "💶", "Reddito per contribuente", c.median_income, n.median_income, dollars, "high")}
      ${row("l-homeownership", "🔑", "Affitto (€/m² al mese, OMI 2026)", c.median_rent, n.median_rent, (x) => `${num(x, 2)} €/m²`, null)}
      ${row("l-home", "🏠", "Valore delle case (€/m², OMI 2026)", c.home_value, n.home_value, (x) => `${dollars(x)}/m²`, null)}
      ${row(null, "⚖️", "Peso dell'affitto (affitto ÷ reddito)", c.rent_burden, n.rent_burden, (x) => pct(x), "low")}
    </div>
    <div class="cv-legend-tiles">${tileLegend(m)}<p>${tilesNote}</p></div>
    <h4 class="cv-h4">Comuni del sistema <span class="muted">(${(c.counties || []).length})</span></h4>
    <div class="cv-counties" data-counties><p class="muted cv-note">Caricamento dei comuni…</p></div>
  </section>`;
}

function tileLegend(m) {
  const counts = new Map();
  for (const t of m.tiles) if (t.land) counts.set(t.land.key, (counts.get(t.land.key) || 0) + 1);
  return `<div class="cv-tl">${LAND.filter((g) => counts.has(g.key)).map((g) =>
    `<span class="cv-tl-i"><i style="background:${esc(m.landColor(g.key))}"></i>${esc(g.label)} <small>${counts.get(g.key)} esagon${counts.get(g.key) === 1 ? "o" : "i"}</small></span>`).join("")}</div>`;
}

export function countiesTable(m, data) {
  const c = m.city;
  if (!data || !Array.isArray(data.rows)) return `<p class="muted cv-note">Tabella dei comuni non disponibile.</p>`;
  const col = Object.fromEntries(data.columns.map((k, j) => [k, j]));
  const want = new Set(c.counties || []);
  const rows = data.rows.filter((r) => want.has(r[col.geoid])).sort((a, b) => (b[col.population] || 0) - (a[col.population] || 0));
  if (!rows.length) return `<p class="muted cv-note">Nessun comune per questa città.</p>`;
  const maxPop = rows[0][col.population] || 1;
  const show = rows.slice(0, 8);
  return `<div class="cv-ctable" role="table" aria-label="Comuni del sistema">
    <div class="cv-cr cv-cr-h" role="row"><span role="columnheader">Comune</span><span role="columnheader">Abitanti</span><span role="columnheader">/km²</span><span role="columnheader" title="Reddito per contribuente">Reddito</span></div>
    ${show.map((r) => `<div class="cv-cr" role="row">
      <span role="cell" class="cv-cn">${esc(r[col.name])} <small>${esc(r[col.state])}</small>${bar(r[col.population] / maxPop, "var(--sc, #c9a45c)")}</span>
      <span role="cell">${compact(r[col.population])}</span><span role="cell">${r[col.density] != null ? int(r[col.density]) : "–"}</span>
      <span role="cell">${money(r[col.income])}</span></div>`).join("")}
    ${rows.length > show.length ? `<p class="muted cv-note">e altri ${rows.length - show.length}.</p>` : ""}
    <p class="cv-note">Abitanti: ${data.vintage ? esc(data.vintage) : "ISTAT"}. Reddito per contribuente: MEF, IRPEF 2023.</p>
  </div>`;
}

// --- districts -----------------------------------------------------------------------------------------------------
function districts(m) {
  return `
  <section class="cv-sec" id="cv-districts" data-sec="districts" aria-labelledby="cv-h-districts">
    <h3 id="cv-h-districts">${icon("l-developed", "🏙", { size: 15 })}Distretti</h3>
    <div data-districts>${districtsHtml(m, undefined, null)}</div>
  </section>`;
}

// --- economy -------------------------------------------------------------------------------------------------------
function economy(m) {
  const c = m.city, nat = m.nation, n = nat.nation;
  const r = c.ranks || {};
  const cities = m.cityList;
  const perCap = c.gdp != null && c.population ? c.gdp / c.population : null;
  const usPerCap = n.gdp && n.population ? n.gdp / n.population : null;
  const yields = nat.yields.map((y) => {
    const v = c.yields?.[y.key];
    const rk = r[y.key];
    return `<div class="cv-yield" style="--yc:${esc(y.color)}" title="${esc(y.label)}: ${esc(y.description || "")}">
      <div class="ico">${glyph(y, 20)}</div><div class="val">${yieldValue(y, v)}</div>
      <div class="lbl">${esc(y.key === "gold" ? "PIL" : y.label)}</div>
      ${rk != null ? `<div class="rk">#${rk} <small>di ${countOf(cities, y.key)}</small></div>` : ""}</div>`;
  }).join("");
  const gi = m.gdpInds;
  const maxShare = gi.length ? Math.max(...gi.map((d) => Math.max(d.share, d.natShare))) : 1;
  const gdpRow = (d) => d.undisclosed
    ? `<div class="cv-ind und" title="Una parte del PIL non è attribuita a un settore: ${esc(d.missing.map((k) => nat.industries?.[k] || k).join(", ") || "più settori")}. È il PIL della città meno quello di tutti i settori noti.">
      <span class="cv-ind-ic" style="--bg:${esc(d.color)}">${icon(d.icon, "?", { size: 13 })}</span>
      <span class="cv-ind-n">${esc(d.short)}</span>
      <span class="cv-ind-v">${money(d.value)} <small>${pct(d.share, 0)}</small></span>
      ${bar(d.share / maxShare, "#7c8494", 0)}
    </div>`
    : `<div class="cv-ind" title="${esc(d.label)}: ${money(d.value)} (${pct(d.share)} del PIL della città; Italia ${pct(d.natShare)})${d.estimated ? ". Stima: il PIL della provincia ripartito tra i comuni per abitanti." : ""}">
      <span class="cv-ind-ic" style="--bg:${esc(d.color)}">${icon(d.icon, "•", { size: 13 })}</span>
      <span class="cv-ind-n">${esc(d.short)}${lqBadge(d.lq)}</span>
      <span class="cv-ind-v">${d.estimated ? "≈" : ""}${money(d.value)} <small>${pct(d.share, 0)}</small></span>
      ${bar(d.share / maxShare, d.lq != null && d.lq >= 1.25 ? "#9fd76a" : "#c9a45c", d.natShare / maxShare)}
    </div>`;
  return `
  <section class="cv-sec" id="cv-economy" data-sec="economy" aria-labelledby="cv-h-economy">
    <h3 id="cv-h-economy">${icon("y-gold", "💰", { size: 15 })}Economia</h3>
    <div class="cv-gdp">
      <div><span class="lbl">PIL${c.gdp_year ? ` (${c.gdp_year})` : ""}</span><b>${money(c.gdp)}</b>${r.gdp != null ? `<small>#${r.gdp} di ${countOf(cities, "gdp")}</small>` : ""}</div>
      <div><span class="lbl">PIL per abitante</span><b>${money(perCap)}</b>${
        usPerCap ? `<small class="${perCap >= usPerCap ? "good" : "bad"}">Italia ${money(usPerCap)}</small>` : ""}</div>
      <div><span class="lbl">Quota del PIL italiano</span><b>${c.gdp != null && n.gdp ? pct(c.gdp / n.gdp, 2) : "–"}</b><small>${pct(c.population / n.population, 2)} degli abitanti</small></div>
    </div>
    <h4 class="cv-h4">Rese <span class="muted">posizione tra le città</span></h4>
    <div class="cv-yields">${yields}</div>
    <h4 class="cv-h4">PIL per settore <span class="muted">tacca = quota italiana</span></h4>
    ${gi.length ? `<div class="cv-inds">${gi.slice(0, 8).map(gdpRow).join("")}</div>
      ${gi.length > 8 ? `<details class="cv-more"><summary>Tutti i settori (${gi.length})</summary><div class="cv-inds">${gi.slice(8).map(gdpRow).join("")}</div></details>` : ""}`
      : `<p class="muted cv-note">Nessuna ripartizione per settore per questa città.</p>`}
    <p class="cv-note">${esc(nat.gdp_vintage || "Eurostat, conti regionali")}, euro correnti, contati dove si lavora; le quote sono del PIL totale della città. ×N = quota del settore nel PIL della città rispetto alla sua quota nel PIL italiano.${
      gi.some((d) => d.estimated) ? " ≈ = stima: sotto la provincia il PIL è ripartito tra i comuni per abitanti." : ""}${
      gi.some((d) => d.undisclosed) ? " Non attribuito = PIL che i conti non assegnano a un settore." : ""}</p>
    <h4 class="cv-h4">Quanto costa casa <span class="muted">zone OMI del comune di ${esc(m.city.display_name || m.city.name)}</span></h4>
    <div data-omi><button type="button" class="cv-omi-load" data-omi-load>Mostra i prezzi per zona (Agenzia delle Entrate, 2026)</button></div>
  </section>`;
}

// --- house prices by OMI zone (omi.json, loaded when asked: ~10 MB) ---------------------------------------------------
const FASCIA_IT = { B: "Centro", C: "Semicentro", D: "Periferia", E: "Suburbio", R: "Rurale" };
// OMI names come in capitals with backticks for apostrophes and loose dashes ("CENTRO STORICO -SANT`AMBROGIO")
const omiTitle = (s) => (s || "").toLowerCase().replace(/`/g, "'").replace(/\s*-\s*/g, " - ")
  .replace(/\s*([:,;])\s*/g, "$1 ").replace(/\s*\(\s*/g, " (").replace(/\s*\)/g, ")").replace(/\.(?=\p{L}{2})/gu, ". ")
  .replace(/(^|[\s\-'(/.])(\p{L})/gu, (m, a, c) => a + c.toUpperCase())
  .replace(/(?<=\s)(Di|Da|Del|Dello|Della|Dei|Degli|Delle|E|In|Al|Alla|Ai|Alle|Sul|Sulla|Per|Con)(?=\s)/g, (w) => w.toLowerCase())
  .replace(/\s+/g, " ").trim();
const eu = (v) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
const omiNorm = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[`'’]/g, " ").replace(/\s+/g, " ");
const omiMid = (r) => (r && r[0] && r[1] ? (r[0] + r[1]) / 2 : null);
function omiHtml(m, data) {
  if (!data) return `<p class="muted cv-note">Prezzi per zona non disponibili.</p>`;
  const code = m.city.principal;
  const zs = (data.zones || []).filter((z) => z.c === code && omiMid(z.b)).sort((a, b) => omiMid(b.b) - omiMid(a.b));
  if (!zs.length) return `<p class="muted cv-note">Nessuna zona OMI con quotazioni per questo comune.</p>`;
  const top = Math.max(...zs.map((z) => z.b[1]));
  const url = (z) => (data.url || "").replace("{cc}", z.cc).replace("{l}", z.l).replace("{s}", data.semestre).replace("{z}", z.z);
  const row = (z) => `<div class="cv-omi-row" data-omi-zone="${esc(`${z.c}|${z.z}`)}" data-q="${esc(omiNorm(`${z.d} ${FASCIA_IT[z.f] || ""} ${z.z}`))}" title="${esc(omiTitle(z.d))}: clicca per vederla sulla mappa">
      <span class="cv-omi-f f-${esc(z.f)}">${esc(FASCIA_IT[z.f] || z.f)}</span>
      <a class="cv-omi-n" href="${esc(url(z))}" target="_blank" rel="noopener">${esc(omiTitle(z.d))}</a>
      <span class="cv-omi-v">${eu(z.b[0])}–${eu(z.b[1])} €/m²${z.r?.[0] ? `<small>affitto ${z.r[0].toFixed(1).replace(".", ",")}–${z.r[1].toFixed(1).replace(".", ",")} €/m² al mese</small>` : ""}</span>
      <span class="cv-omi-bar"><i style="left:${(100 * z.b[0] / top).toFixed(1)}%;width:${Math.max(1.5, 100 * (z.b[1] - z.b[0]) / top).toFixed(1)}%"></i></span>
    </div>`;
  const mids = zs.map((z) => omiMid(z.b)).sort((a, b) => a - b);
  const med = mids[Math.floor(mids.length / 2)];
  return `<div class="cv-omi-sum"><div><span class="lbl">Zona più cara</span><b>${eu(omiMid(zs[0].b))} €/m²</b><small>${esc(omiTitle(zs[0].d))}</small></div>
      <div><span class="lbl">Zona mediana</span><b>${eu(med)} €/m²</b><small>${zs.length} zone</small></div>
      <div><span class="lbl">Zona più economica</span><b>${eu(omiMid(zs[zs.length - 1].b))} €/m²</b><small>${esc(omiTitle(zs[zs.length - 1].d))}</small></div></div>
    <label class="cv-omi-find"><span>Cerca la tua zona</span><input type="search" data-omi-find placeholder="una via, una piazza, un quartiere…" autocomplete="off"></label>
    <p class="cv-omi-none muted cv-note" hidden>Nessuna zona con questo nome: le zone OMI citano le vie e i luoghi principali, prova con un altro.</p>
    <div class="cv-omi">${zs.slice(0, 10).map(row).join("")}</div>
    ${zs.length > 10 ? `<details class="cv-more"><summary>Tutte le zone (${zs.length})</summary><div class="cv-omi">${zs.slice(10).map(row).join("")}</div></details>` : ""}
    <p class="cv-note">Agenzia delle Entrate, Osservatorio del Mercato Immobiliare, ${esc(data.vintage || "")}: intervallo minimo-massimo per abitazioni civili in stato normale (o il tipo più comune nella zona). Quotazioni indicative, non prezzi di vendita. Clicca una riga per vedere la zona sulla mappa; il nome apre la scheda ufficiale.</p>`;
}

// --- workforce -----------------------------------------------------------------------------------------------------
function workforce(m) {
  const cards = m.inds.map((d) => {
    const spec = d.lq != null && d.lq >= 1.25;
    return `<div class="cv-bld${spec ? " spec" : ""}" title="${esc(d.label)}: ${int(d.jobs)} occupati (${pct(d.share)}; Italia ${pct(d.natShare)})">
      ${medallion(d.icon, "•", d.color, 17)}
      <div class="cv-bld-t"><span class="cv-bld-n">${esc(d.short)}</span>
        <span class="cv-bld-v">${compact(d.jobs)} <small>${pct(d.share, 1)}</small></span></div>
      ${lqBadge(d.lq)}
    </div>`;
  }).join("");
  return `
  <section class="cv-sec" id="cv-workforce" data-sec="workforce" aria-labelledby="cv-h-workforce">
    <h3 id="cv-h-workforce">${icon("y-production", "⚙️", { size: 15 })}Lavoro</h3>
    <p class="cv-lead">${/^(8|11(\.|$))/.test(int(m.city.employed)) ? "Gli" : "I"} ${int(m.city.employed)} occupati nel luogo di lavoro della città, per settore. <span class="cv-lq hi">×N</span> confronta la quota di occupati di un settore con quella italiana.</p>
    <div class="cv-blds">${cards || `<p class="muted cv-note">Nessun dato sui settori.</p>`}</div>
    <p class="cv-note">${esc(m.nation.gdp_vintage || m.nation.vintage)}: occupati nel luogo di lavoro, per provincia, ripartiti tra i comuni per abitanti (una stima). I distretti della città sono in Distretti.</p>
  </section>`;
}

// --- resources -----------------------------------------------------------------------------------------------------
function resources(m) {
  const list = m.sites.map((s, k) => {
    const t = s.type;
    const val = resourceValue(s.item, t, compact);
    return `<button type="button" class="cv-site" data-site="${k}" title="Vai a ${esc(s.item.name)}">
      <span class="cv-med" style="--bg:${esc(t?.color || "#3a4a5e")}">${glyph(t, 16)}</span>
      <span class="cv-site-t"><b>${esc(s.item.name)}</b><small>${esc(t?.name || s.item.type)}${s.item.state ? ` · ${esc(s.item.state)}` : ""}</small>
        ${s.item.detail ? `<small class="cv-site-d">${esc(s.item.detail)}</small>` : ""}</span>
      <span class="cv-site-v">${esc(val)}<i aria-hidden="true">›</i></span>
    </button>`;
  }).join("");
  const cats = {};
  for (const s of m.sites) cats[s.type?.category || "other"] = (cats[s.type?.category || "other"] || 0) + 1;
  const mw = m.sites.filter((s) => s.type?.unit === "MW").reduce((a, s) => a + (s.item.value || 0), 0);
  const summary = m.sites.length
    ? `<p class="cv-lead">${m.sites.length} sit${m.sites.length === 1 ? "o" : "i"} sulla mappa${
      mw ? ` · ${mw >= 1000 ? `${num(mw / 1000, 1)} GW` : `${Math.round(mw)} MW`} di potenza installata sulla mappa` : ""}. Clicca un sito per andarci.</p>`
    : `<p class="muted cv-note">Nessun sito di risorse sulla mappa in questa città. Sono mappati solo i siti grandi (ogni tipo ha una soglia).</p>`;
  return `
  <section class="cv-sec" id="cv-resources" data-sec="resources" aria-labelledby="cv-h-resources">
    <h3 id="cv-h-resources">${icon("resources", "⛏️", { size: 15 })}Risorse</h3>
    ${summary}
    <div class="cv-sites">${list}</div>
    ${m.sites.length ? `<p class="cv-note">Siti col centro dell'esagono in uno dei comuni della città. Solo i siti sulla mappa, non tutta la capacità della città.</p>` : ""}
  </section>`;
}

// --- compare -------------------------------------------------------------------------------------------------------
const COMPARE = {
  size: [
    ["Popolazione", (c) => c.population, (v) => popShort(v)],
    ["PIL / abitante", (c) => (c.gdp != null && c.population ? c.gdp / c.population : null), money],
    ["Reddito", (c) => c.median_income, money],
    ["Crescita", (c) => exactGrowth(c), (v) => signed(v)],
  ],
  housing: [
    ["Case €/m²", (c) => c.home_value, (v) => int(v)],
    ["Affitto €/m²", (c) => c.median_rent, (v) => num(v, 2)],
    ["Peso affitto", (c) => c.rent_burden, (v) => pct(v, 0)],
    ["Disoccupati", (c) => c.unemployment, (v) => pct(v)],
    ["Occupati 25-64", (c) => c.employment_rate, (v) => pct(v, 0)],
    ["Laureati", (c) => c.graduates, (v) => pct(v, 0)],
  ],
};

export function compareTable(m, set = "size") {
  const rows = [m.city, ...m.peers];
  // Columns Italy has no figure for (every row null) are left out.
  const cols = (COMPARE[set] || COMPARE.size).filter(([, f]) => rows.some((c) => f(c) != null));
  const max = cols.map(([, f]) => Math.max(...rows.map((c) => Math.abs(f(c) ?? 0))) || 1);
  return `<div class="cv-cmp" role="table" aria-label="${esc(m.city.name)} e le città simili">
    <div class="cv-cmp-r cv-cmp-h" role="row"><span role="columnheader">Città</span>${cols.map(([l]) => `<span role="columnheader">${esc(l)}</span>`).join("")}</div>
    ${rows.map((c, k) => `<div class="cv-cmp-r${k === 0 ? " me" : ""}" role="row">
      <span role="cell">${k === 0 ? `<b class="cv-cmp-n">${esc(c.name)}</b>` : `<button type="button" class="cv-cmp-n" data-peer="${esc(c.id)}" title="Apri ${esc(c.full || c.name)} nella vista città">${esc(c.name)}</button>`}<small>${esc((c.states || []).join("–"))}</small></span>
      ${cols.map(([, f, fmt], j) => {
        const v = f(c);
        const col = v != null && v < 0 ? "#f08a6a" : k === 0 ? "#ecd08e" : "#8fa6bd";
        return `<span role="cell"><em>${v == null ? "–" : esc(fmt(v))}</em>${bar(v == null ? 0 : Math.abs(v) / max[j], col)}</span>`;
      }).join("")}
    </div>`).join("")}
  </div>`;
}

function compare(m) {
  return `
  <section class="cv-sec" id="cv-compare" data-sec="compare" aria-labelledby="cv-h-compare">
    <h3 id="cv-h-compare">${icon("layers", "⚖️", { size: 15 })}Confronto</h3>
    <p class="cv-lead">Le ${m.peers.length} città più vicine per popolazione. Clicca un nome per aprirla.</p>
    <div class="cv-seg" role="group" aria-label="Indicatori">
      <button type="button" data-set="size" aria-pressed="true">Dimensione e ricchezza</button>
      <button type="button" data-set="housing" aria-pressed="false">Casa e lavoro</button>
    </div>
    <div data-compare>${compareTable(m, "size")}</div>
  </section>`;
}

function footer(m) {
  const nat = m.nation;
  return `<div class="cv-foot">Fonti: ${esc(nat.vintage)}${nat.gdp_vintage ? `; PIL e occupati: ${esc(nat.gdp_vintage)}` : ""}; reddito per
    contribuente MEF, IRPEF 2023; case e affitti OMI 1° semestre 2026; uso del suolo ESA WorldCover 2021. Le posizioni sono tra tutte le ${m.cityList.length} città (sistemi locali del lavoro) della mappa.
    <a href="#" data-pedia>Almanacco ›</a></div>`;
}

/**
 * Fill the dock. handlers: {onClose, onState(idx), onPeer(id), onSite(site), onSiteHover(site|null), onPedia,
 * loadCounties() → Promise<counties.json|null>, loadData(name) → Promise<data|null>, onDistricts(list)} (the
 * metro's districts once districts.json is in, for the map plaques).
 */
/**
 * Scrolls the dock to a section (its tab id, e.g. "districts"). Citizens and districts arrive later and change the
 * heights above, so the section is re-aligned as they do, for up to 4 s or until the user scrolls themselves.
 */
export function goToSection(el, id) {
  const sec = el?.querySelector(`[data-sec="${id}"]`);
  if (!sec) return false;
  const align = () => {
    const nav = el.querySelector(".cv-tabs");
    el.scrollTop = Math.max(0, sec.offsetTop - (nav?.offsetHeight || 0) - 4);
    el.onscroll?.(); // the tab spy (a scroll event is not always sent for a programmatic jump)
  };
  align();
  let ro = null;
  const stop = () => {
    ro?.disconnect();
    ro = null;
    for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.removeEventListener(t, stop);
  };
  for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.addEventListener(t, stop, { passive: true });
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => { if (sec.isConnected) align(); else stop(); });
    for (const c of el.children) ro.observe(c);
  }
  setTimeout(stop, 4000);
  return true;
}

export function render(el, m, h) {
  el.classList.add("cv-dock");
  el.style.setProperty("--sc", css(m.stateRGB));
  el.innerHTML = header(m) + citizens(m) + districts(m) + economy(m) + workforce(m) + resources(m) + compare(m) + footer(m);
  el.scrollTop = 0;

  el.querySelector("[data-close]").onclick = () => h.onClose();
  el.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => h.onState(+b.dataset.state)));
  el.querySelector("[data-pedia]").onclick = (e) => { e.preventDefault(); h.onPedia(); };

  // Sites: hover lights the hex on the map, click flies there.
  el.querySelectorAll("[data-site]").forEach((b) => {
    const s = m.sites[+b.dataset.site];
    b.onclick = () => h.onSite(s);
    b.onmouseenter = b.onfocus = () => h.onSiteHover(s);
    b.onmouseleave = b.onblur = () => h.onSiteHover(null);
  });

  // Compare: metric sets and peer links (delegated, the table is re-rendered).
  const cmp = el.querySelector("[data-compare]");
  el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-set]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cmp.innerHTML = compareTable(m, b.dataset.set);
  }));
  cmp.addEventListener("click", (e) => {
    const b = e.target.closest("[data-peer]");
    if (b) h.onPeer(b.dataset.peer);
  });

  // Tabs scroll to their section; the active tab follows the scroll position.
  const nav = el.querySelector(".cv-tabs");
  const tabs = [...el.querySelectorAll("[data-tab]")];
  const secs = tabs.map((t) => el.querySelector(`[data-sec="${t.dataset.tab}"]`));
  tabs.forEach((t, k) => (t.onclick = () => {
    const top = secs[k].offsetTop - nav.offsetHeight - 4;
    el.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const spy = () => {
    const y = el.scrollTop + nav.offsetHeight + 24;
    let k = 0;
    secs.forEach((s, j) => { if (s.offsetTop <= y) k = j; });
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) k = secs.length - 1;
    tabs.forEach((t, j) => t.classList.toggle("on", j === k));
  };
  el.onscroll = spy;
  spy();

  // Citizens and districts arrive with their files (each loaded once, on demand).
  const czHost = el.querySelector("[data-citizens]");
  Promise.resolve(h.loadData?.("citizens")).then((data) => {
    if (!czHost.isConnected) return;
    czHost.innerHTML = citizensHtml(m, data ?? null);
    mountCitizens(czHost, m, data);
  }, () => { if (czHost.isConnected) czHost.innerHTML = citizensHtml(m, null); });
  const dHost = el.querySelector("[data-districts]");
  const typeSlot = el.querySelector("[data-ctype]");
  Promise.all([h.loadData?.("districts"), Promise.resolve(h.loadData?.("military")).catch(() => null)]).then(([dd, mil]) => {
    if (!dHost.isConnected) return;
    dHost.innerHTML = districtsHtml(m, dd ?? null, mil ?? null);
    typeSlot.innerHTML = badgeHtml(m, dd ?? null);
    h.onDistricts?.(dd ? cityDistricts(dd, mil, m.city.id) : []);
  }, () => { if (dHost.isConnected) dHost.innerHTML = districtsHtml(m, null, null); });

  // House prices by OMI zone: the file is big, so it loads on request; the map layer turns on with it.
  const omiHost = el.querySelector("[data-omi]");
  omiHost.querySelector("[data-omi-load]").onclick = () => {
    omiHost.innerHTML = `<p class="muted cv-note">Carico le zone OMI…</p>`;
    h.onOmi?.();
    Promise.resolve(h.loadData?.("omi")).then((d) => {
      if (!omiHost.isConnected) return;
      omiHost.innerHTML = omiHtml(m, d ?? null);
      // search: rows whose zone names the street or place typed; the first match lights up on the map
      const find = omiHost.querySelector("[data-omi-find]");
      if (find) {
        find.oninput = () => {
          const q = omiNorm(find.value).trim();
          const rows = [...omiHost.querySelectorAll("[data-omi-zone]")];
          const words = q.split(" ").filter(Boolean);
          let first = null;
          for (const r of rows) {
            const hit = !words.length || words.every((w) => r.dataset.q.includes(w));
            r.hidden = !hit;
            if (hit && words.length && !first) first = r;
          }
          const more = omiHost.querySelector("details.cv-more");
          if (more && words.length) more.open = true;
          omiHost.querySelector(".cv-omi-none").hidden = !words.length || !!first;
          h.omiMap?.()?.highlight(first ? first.dataset.omiZone : null);
          if (first) h.omiMap?.()?.focus(first.dataset.omiZone);
        };
      }
      // a row lights its zone up on the map; a click (not on the link to the official sheet) frames it
      for (const r of omiHost.querySelectorAll("[data-omi-zone]")) {
        r.onmouseenter = () => h.omiMap?.()?.highlight(r.dataset.omiZone);
        r.onmouseleave = () => h.omiMap?.()?.highlight(null);
        r.onclick = (e) => { if (!e.target.closest("a")) h.omiMap?.()?.focus(r.dataset.omiZone); };
      }
    }, () => { if (omiHost.isConnected) omiHost.innerHTML = omiHtml(m, null); });
  };

  // Member counties arrive with counties.json (loaded once, on demand).
  const host = el.querySelector("[data-counties]");
  Promise.resolve(h.loadCounties()).then((data) => {
    if (host.isConnected) host.innerHTML = countiesTable(m, data);
  }, () => { if (host.isConnected) host.innerHTML = `<p class="muted cv-note">Tabella dei comuni non disponibile.</p>`; });
}
