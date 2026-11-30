// Military advisor ("General"): DoD installations and ranges (MIRTA), troops by state (DMDC), defense dollars by state
// (OLDCC), garrison metros, and veterans and armed-forces residents by county (ACS, counties.json).
import { esc, fin, el as mk } from "../core/util.js";
import { int, pct, money, count3, dollars } from "../core/fmt.js";
import { stackedBars, sizeLegend, swatchLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, chips, segmented, mapPicker, sourcesHtml } from "../core/view.js";
import { rowsHighlight, extendData } from "../core/data.js";
import { countyLens, stateLens } from "../core/lenses.js";
import { frameBox, focusPoint } from "../core/frame.js";

// Original colours per component (branch hues; reserve = lighter, Guard = gold tones).
const COMP_COLOR = {
  army: "#7d9a46", navy: "#3f6fc2", air_force: "#6fb3e0", marines: "#c24a3e",
  army_reserve: "#a8bd78", navy_reserve: "#8aa6db", air_force_reserve: "#a9d3ee", marine_reserve: "#e08f86",
  army_guard: "#d6b04a", air_guard: "#e6cf86", other: "#9a9aa8", carabinieri: "#c24a3e", allied: "#d6b04a",
  esercito: "#7d9a46", marina: "#3f6fc2", aeronautica: "#6fb3e0", carabinieri: "#c24a3e", interforze: "#d6b04a", altro: "#9a9aa8",
};
const COMP_NAME_IT = {
  army: "Esercito Italiano", navy: "Marina Militare (con le Capitanerie di porto)", air_force: "Aeronautica Militare", carabinieri: "Arma dei Carabinieri",
  allied: "Forze statunitensi e NATO", other: "Altro o non indicato (anche Guardia di Finanza e poligoni interforze)",
};
const COMP_SHORT = {
  allied: "USA e NATO",
  army: "Esercito", navy: "Marina", air_force: "Aeronautica", marines: "Marines", army_reserve: "Ris. Esercito", navy_reserve: "Ris. Marina",
  air_force_reserve: "Ris. Aeronautica", marine_reserve: "Ris. Marines", army_guard: "Guardia Nazionale", air_guard: "Guardia aerea", other: "Altro",
  esercito: "Esercito", marina: "Marina", aeronautica: "Aeronautica", carabinieri: "Carabinieri", interforze: "Interforze", altro: "Altro",
};
// Groups of components for the quick buttons; a group with none of its components in military.json is not shown.
const COMP_GROUPS = [
  { id: "active", label: "Forze armate italiane", ids: ["army", "navy", "air_force", "marines", "esercito", "marina", "aeronautica", "carabinieri", "interforze"] },
  { id: "allied", label: "USA e NATO", ids: ["allied"] },
  { id: "reserve", label: "Riserva", ids: ["army_reserve", "navy_reserve", "air_force_reserve", "marine_reserve"] },
  { id: "guard", label: "Guardia Nazionale", ids: ["army_guard", "air_guard"] },
  { id: "other", label: "Altro", ids: ["other", "altro"] },
];
const TIER_LABEL = { major: "Grande", base: "Base", site: "Sito" };
const AREA_CAP = 150; // km²: circles stop growing here (the largest Italian site is about 130 km²)
const STEEL_RAMP = ["#141b26", "#2a3a52", "#46627f", "#6f91ad", "#a9c3d6", "#eef4f8"];
const SPEND_RAMP = ["#1b1410", "#3e2a1c", "#6e4626", "#a66f34", "#d9a457", "#f8e2a6"];

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  await extendData(data, ["military"]);
  const mil = app.data.military;
  if (!mil) {
    el.innerHTML = `<p class="adv-empty pad">Dato non disponibile per l'Italia: le basi, i poligoni e le cifre della difesa non sono ancora sulla mappa, quindi il Generale non ha niente da riferire.</p>`;
    return {};
  }
  const { states: stLevel, metros, counties } = data.levels;
  const comps = (mil.components || []).map((c) => ({ ...c, name: COMP_NAME_IT[c.id] || String(c.name || c.id).replace(/\s*\([^)]*\)\s*$/, ""), color: COMP_COLOR[c.id] || "#9a9aa8", short: COMP_SHORT[c.id] || c.name }));
  const compById = new Map(comps.map((c) => [c.id, c]));
  const insts = (mil.installations || []).map((it, i) => ({ ...it, key: it.id || String(i) }));
  const instByKey = new Map(insts.map((it) => [it.key, it]));
  const nat = mil.national || {};
  const vint = mil.vintage && typeof mil.vintage === "object" ? mil.vintage : {};
  // military.json's notes may still be in English: those are replaced by the Italian text written here for them.
  const english = (s) => /\b(the|of|and|is|are)\b/.test(s);
  const txt = (v, it = "") => (typeof v === "string" && v && !english(v) ? v : it);
  const IT = {
    tier: "In Italia non si pubblica il personale delle singole basi, quindi la taglia viene dalla superficie: «grande» è un sito di Esercito, Marina, Aeronautica o USA/NATO con almeno 10 km² di terreno militare dentro il perimetro OpenStreetMap, o una delle poche basi di bandiera scelte da questo progetto (arsenali, principali basi USA); «base» è ogni altro sito di almeno 0,25 km²; «sito» tutto il resto, compresi i punti senza perimetro.",
    encampment: "In Italia non si pubblica il numero di militari per luogo di residenza o di lavoro. Una città ha un accampamento quando un sito grande o una base di Esercito, Marina, Aeronautica o USA/NATO sta in uno dei suoi comuni, o un poligono copre uno dei suoi esagoni, e quei siti fanno almeno 1 km² di terreno militare. Fortezza quando quel terreno è almeno l'1% della superficie della città, presidio altrimenti; navale quando pesano di più i siti della Marina.",
    ranges: "I 30 perimetri militari più estesi (per superficie a terra, almeno 5 km²), disegnati come zone interdette. Un esagono vale circa 65 km², quindi i perimetri piccoli sono disegnati più grandi di quello che sono.",
    caveats: "Siti, perimetri e forze armate vengono da OpenStreetMap, mappato da volontari, non da un registro ufficiale: alcuni siti mancano, molte caserme non dicono quale forza le usa e i perimetri possono essere approssimativi. Le stazioni dei Carabinieri compaiono spesso come terreno militare.",
  };
  const stateIdx = (abbr) => stLevel.byKey.get(abbr)?.ref ?? null;
  const stateName = (abbr) => stLevel.byKey.get(abbr)?.name || STATE_NAMES[abbr] || abbr;
  const instCells = (it) => (it.cells && it.cells.length ? it.cells : it.cell != null ? [it.cell] : []);
  // cell → the installation boundaries covering it (largest first), for map → dashboard.
  const cellInst = new Map();
  for (const it of insts) for (const c of it.cells || []) if (!cellInst.has(c)) cellInst.set(c, it);
  const cellRange = new Map();
  for (const r of mil.ranges || []) for (const c of r.cells || []) if (!cellRange.has(c)) cellRange.set(c, r);

  const st = { comps: new Set(comps.map((c) => c.id)), tier: "big", state: null };

  // --- headline -------------------------------------------------------------------------------------------------
  const P = nat.personnel || {}, S = nat.spending || {};
  const NA = "dato non disponibile per l'Italia";
  const headTiles = [
    { label: "Installazioni", value: int(insts.length), sub: txt(vint.installations) || "siti sulla mappa" },
    fin(P.active?.total) ? { label: "Militari in servizio", value: count3(P.active?.total), sub: fin(P.guard_reserve?.total) ? `+ ${count3(P.guard_reserve?.total)} riservisti` : "", color: "#a9c3d6" } : { label: "Militari in servizio", value: "–", sub: NA },
    fin(S.total ?? S.total_eur) ? { label: "Spesa per la difesa", value: money(S.total ?? S.total_eur), sub: `${fin(S.pct_gdp) ? `${pct(S.pct_gdp)} del PIL` : ""}${S.year ? ` · ${S.year}` : ""}` } : { label: "Spesa per la difesa", value: "–", sub: NA },
  ];
  if (!fin(P.active?.total) && insts.length) headTiles[1] = { label: "Terreno militare", value: `${count3(insts.reduce((a, it) => a + (fin(it.area_km2) ? it.area_km2 : 0), 0))} km²`, sub: "dentro i perimetri mappati", color: "#a9c3d6" };
  el.insertAdjacentHTML("beforeend", tiles(headTiles) + `<p class="adv-callout">Per le singole basi non si pubblicano i numeri del personale: la mappa le dimensiona con la superficie dentro il loro perimetro.${fin(S.total_eur) && !fin(S.total) ? ` La spesa è quella nazionale delle amministrazioni pubbliche per la difesa (Eurostat, COFOG 02); per regione non è pubblicata, come il personale.` : ""}</p>`);

  // --- map colour -----------------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const hasAF = !!counties?.field("armed_forces_pct");
  const hasPerRes = Object.values(mil.states || {}).some((s) => fin(s?.spending?.per_resident));
  const afLens = () => countyLens(data, "armed_forces_pct", {
    name: "Militari residenti", emoji: "🎖️", ramp: STEEL_RAMP,
    description: "Militari in servizio tra i residenti, per comune, contati dove vivono. Ogni esagono prende il comune al suo centro.",
  });
  const perResLens = () => stateLens(data, "def-per-resident", (abbr) => mil.states?.[abbr]?.spending?.per_resident ?? null, {
    name: "Spesa per la difesa per abitante", emoji: "💶", format: "usd", unit: "€ per abitante", ramp: SPEND_RAMP, source: "",
    description: `Contratti, contributi e stipendi della Difesa per abitante, per regione${txt(vint.spending) ? ` (${txt(vint.spending)})` : ""}.`,
  });
  mapPicker(ctx, mapRow, {
    value: "terrain",
    options: [
      { value: "terrain", label: "Terreno", lens: () => null },
      ...(app.lensById?.get("veterans") ? [{ value: "veterans", label: "Pensioni di guerra", lens: () => "veterans" }] : []),
      ...(hasAF ? [{ value: "af", label: "Militari residenti", lens: afLens }] : []),
      ...(hasPerRes ? [{ value: "dollars", label: "€ per abitante", lens: perResLens }] : []),
    ],
  });

  // --- installations --------------------------------------------------------------------------------------------
  const iBody = section(el, {
    title: "Installazioni", kicker: esc(txt(vint.installations)),
    note: `Ogni sito militare attivo sulla mappa: l'area del cerchio segue la superficie dentro il perimetro (fino a ${int(AREA_CAP)} km²; i siti senza perimetro sono punti). ${esc(txt(mil.rules?.tier, IT.tier))}`,
  });
  const counts = new Map();
  for (const it of insts) counts.set(it.component, (counts.get(it.component) || 0) + 1);
  const compChips = chips(iBody, {
    label: "Forze armate",
    items: comps.filter((c) => counts.get(c.id)).map((c) => ({ key: c.id, label: c.short, color: c.color, count: counts.get(c.id) })),
    onChange: (on) => { st.comps = on; apply(); },
  });
  const qRow = mk("div", "adv-row");
  const groupsHere = COMP_GROUPS.filter((g) => g.ids.some((id) => counts.get(id)));
  qRow.innerHTML = (groupsHere.length > 1 ? groupsHere.map((g) => `<button type="button" class="adv-mini" data-g="${g.id}">${esc(g.label)}</button>`).join("") : "") + `<button type="button" class="adv-mini" data-g="all">Tutte</button>`;
  iBody.appendChild(qRow);
  qRow.addEventListener("click", (e) => {
    const g = e.target.closest("[data-g]")?.dataset.g;
    if (!g) return;
    st.comps = g === "all" ? new Set(comps.map((c) => c.id)) : new Set(COMP_GROUPS.find((x) => x.id === g).ids);
    compChips.set(st.comps);
    apply();
  });
  const tRow = mk("div", "adv-row");
  iBody.appendChild(tRow);
  segmented(tRow, {
    label: "Taglia", value: st.tier,
    options: [{ value: "major", label: "Grandi" }, { value: "big", label: "Grandi e basi" }, { value: "all", label: "Tutti i siti" }],
    onChange: (v) => { st.tier = v; apply(); },
  });
  const stateChip = mk("div", "adv-row adv-filterbar");
  iBody.appendChild(stateChip);
  stateChip.addEventListener("click", (e) => { if (e.target.closest("[data-clear-state]")) setState(null); });
  const legend = mk("div");
  legend.innerHTML = sizeLegend([10, 50, AREA_CAP], (v) => 14 * Math.sqrt(v / AREA_CAP), (v) => `${int(v)} km²`, "Area del cerchio = superficie dentro il perimetro");
  iBody.appendChild(legend);
  const instTable = createTable(iBody, {
    caption: "Installazioni militari", search: "Cerca installazioni, regioni", rank: true, maxHeight: 280,
    searchText: (r) => `${r.name} ${r.state} ${compById.get(r.component)?.name || ""}`,
    columns: [
      { key: "name", label: "Installazione", align: "l", width: "minmax(0,1.9fr)", value: (r) => r.name, html: (r) => `<i class="dot" style="background:${esc(compById.get(r.component)?.color || "#999")}"></i>${esc(r.name)}${r.joint ? ` <span class="sub">interforze</span>` : ""}`, tip: (r) => `${r.name} · ${compById.get(r.component)?.name || r.component || ""}${r.status && r.status !== "act" ? ` · ${STATUS[r.status] || r.status}` : ""}` },
      { key: "component", label: "Forza armata", align: "l", width: "minmax(0,.9fr)", hideBelow: 400, value: (r) => compById.get(r.component)?.short, text: (r) => compById.get(r.component)?.short || r.component || "–" },
      { key: "tier", label: "Taglia", align: "l", width: "52px", value: (r) => ({ major: 0, base: 1, site: 2 })[r.tier], text: (r) => TIER_LABEL[r.tier] || r.tier || "–" },
      { key: "state", label: "Regione", align: "l", width: "48px", value: (r) => r.state, text: (r) => r.state || "–" },
      { key: "area", label: "Superficie", width: "minmax(0,.8fr)", value: (r) => r.area_km2, text: (r) => (fin(r.area_km2) ? `${count3(r.area_km2)} km²` : "–"), title: "Superficie dentro il perimetro (vuoto: perimetro non pubblicato)" },
    ],
    rows: [], sort: { key: "area", dir: "desc" },
    onHover: (r) => {
      link.hover(r ? { cells: new Set(instCells(r)), label: r.name } : null);
      bubbles.setHot(r ? r.key : null);
    },
    onClick: (r) => flyTo(r),
  });
  function flyTo(r) {
    if (r.cells && r.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(r.cells) });
      if (b) return frameBox(app, b, { pad: 60, maxScale: 3 });
    }
    focusPoint(app, r.x, r.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3)));
  }

  // --- by state -------------------------------------------------------------------------------------------------
  const sBody = section(el, {
    title: mil.national?.personnel == null && !Object.values(mil.states || {}).some((s) => s?.spending) ? "Le installazioni per regione" : "Militari e spesa per regione",
    note: mil.national?.personnel == null && !Object.values(mil.states || {}).some((s) => s?.spending)
      ? "Militari e spesa per regione non sono pubblicati in Italia: qui le installazioni e il terreno militare (OpenStreetMap) di ogni regione. Clicca una regione per il dettaglio e per filtrare le basi."
      : `Personale per regione di servizio${txt(vint.personnel) ? ` (${esc(txt(vint.personnel))})` : ""}; spesa per luogo di esecuzione${txt(vint.spending) ? ` (${esc(txt(vint.spending))})` : ""}. Clicca una regione per il dettaglio e per filtrare le basi.`,
  });
  const sCtl = mk("div", "adv-row");
  sBody.appendChild(sCtl);
  let metric = "troops", showAll = false;
  const metricOpts = [{ value: "troops", label: "Militari" }, { value: "dollars", label: "Euro" }, { value: "perres", label: "Per abitante" }, { value: "gdp", label: "% del PIL" }, { value: "inst", label: "Installazioni" }, { value: "land", label: "Terreno militare" }];
  const allBtn = mk("button", "adv-mini");
  allBtn.type = "button";
  sCtl.appendChild(allBtn);
  allBtn.addEventListener("click", () => { showAll = !showAll; drawStates(); });
  const sHost = mk("div");
  sBody.appendChild(sHost);
  const sLegend = mk("div");
  sBody.appendChild(sLegend);
  const detail = mk("div", "adv-detail");
  sBody.appendChild(detail);
  let stacks = null;
  const METRICS = {
    troops: {
      keys: [{ key: "active", label: "In servizio", color: "#6f91ad" }, { key: "guard", label: "Riservisti", color: "#d6b04a" }, { key: "civ", label: "Civili della Difesa", color: "#9a9aa8" }],
      parts: (s) => ({ active: s.personnel?.active?.total, guard: s.personnel?.guard_reserve?.total, civ: s.personnel?.civilian?.total }),
      total: (s) => s.personnel?.total, fmt: count3,
    },
    dollars: {
      keys: [{ key: "contracts", label: "Contratti", color: "#d9a457" }, { key: "payroll", label: "Stipendi", color: "#6f91ad" }, { key: "grants", label: "Contributi", color: "#8fcbb8" }],
      parts: (s) => ({ contracts: s.spending?.contracts, payroll: s.spending?.payroll, grants: s.spending?.grants }),
      total: (s) => s.spending?.total, fmt: money,
    },
    perres: { keys: [{ key: "v", label: "€ per abitante", color: "#d9a457" }], parts: (s) => ({ v: s.spending?.per_resident }), total: (s) => s.spending?.per_resident, fmt: dollars },
    gdp: { keys: [{ key: "v", label: "Quota del PIL della regione", color: "#c46a4f" }], parts: (s) => ({ v: s.spending?.pct_gdp }), total: (s) => s.spending?.pct_gdp, fmt: (v) => pct(v) },
    inst: { keys: [{ key: "maj", label: "Grandi", color: "#6f91ad" }, { key: "rest", label: "Altri siti", color: "#9a9aa8" }], parts: (s) => ({ maj: s.major, rest: fin(s.installations) ? s.installations - (s.major || 0) : null }), total: (s) => s.installations, fmt: int },
    land: { keys: [{ key: "v", label: "Terreno militare (km²)", color: "#c46a4f" }], parts: (s) => ({ v: s.land_km2 }), total: (s) => s.land_km2, fmt: (v) => `${count3(v)} km²` },
  };
  const milStates = Object.entries(mil.states || {}).filter(([, s]) => s);
  // Only the measures military.json has a figure for (Italy may publish none of them by region).
  const metricsHere = metricOpts.filter((o) => milStates.some(([, s]) => fin(METRICS[o.value].total(s))));
  if (metricsHere.length) {
    metric = metricsHere[0].value;
    segmented(sCtl, { label: "Misura", value: metric, options: metricsHere, onChange: (v) => { metric = v; drawStates(); } });
  } else {
    sBody.closest(".adv-sec").hidden = true;
  }
  function drawStates() {
    const M = METRICS[metric];
    const rows = milStates
      .map(([abbr, s]) => ({ key: abbr, label: stateName(abbr), sub: stateIdx(abbr) == null ? "fuori mappa" : "", parts: M.parts(s), total: M.total(s), text: M.fmt(M.total(s)) }))
      .filter((r) => fin(r.total))
      .sort((a, b) => b.total - a.total);
    const shown = showAll ? rows : rows.slice(0, 15);
    allBtn.textContent = showAll ? "Prime 15" : `Tutte e ${rows.length}`;
    allBtn.hidden = rows.length <= 15;
    sHost.innerHTML = "";
    stacks = stackedBars(sHost, {
      rows: shown, keys: M.keys, fmt: (v) => M.fmt(v), ariaLabel: "Difesa per regione",
      onHover: (x) => {
        if (!x) return link.hover(null);
        const i = stateIdx(x.row.key);
        link.hover(i != null ? { states: new Set([i]), dimOthers: true, label: x.row.label } : null);
      },
      onClick: (x) => setState(st.state === x.row.key ? null : x.row.key, true),
    });
    if (st.state) stacks.setSelected(st.state);
    sLegend.innerHTML = M.keys.length > 1 ? swatchLegend(M.keys) : "";
  }

  function drawDetail() {
    const abbr = st.state;
    const s = abbr ? mil.states?.[abbr] : null;
    if (!abbr) { detail.innerHTML = ""; return; }
    const nInst = insts.filter((it) => it.state === abbr).length;
    if (!s) {
      detail.innerHTML = `<div class="adv-card-detail"><h4 class="adv-h4">${esc(stateName(abbr))}</h4>${tiles([{ label: "Installazioni", value: int(nInst), sub: "siti nella regione" }])}<p class="adv-note">Militari e spesa per la difesa: dato non disponibile per l'Italia.</p></div>`;
      return;
    }
    const p = s.personnel, sp = s.spending;
    const branch = p ? [["Esercito", p.active?.army ?? p.active?.esercito], ["Marina", p.active?.navy ?? p.active?.marina], ["Aeronautica", p.active?.air_force ?? p.active?.aeronautica], ["Carabinieri", p.active?.carabinieri], ["Marines", p.active?.marines], ["Guardia costiera", p.active?.coast_guard]] : [];
    detail.innerHTML = `<div class="adv-card-detail">
      <h4 class="adv-h4">${esc(stateName(abbr))}</h4>
      ${tiles([
        { label: "In servizio", value: p ? int(p.active?.total) : "–", sub: p ? (fin(p.guard_reserve?.total) ? `${int(p.guard_reserve?.total)} riservisti` : "") : "non pubblicato in Italia" },
        { label: "Spesa per la difesa", value: sp ? money(sp.total) : "–", sub: sp ? [fin(sp.pct_gdp) ? `${pct(sp.pct_gdp)} del PIL` : "", fin(sp.per_resident) ? `${dollars(sp.per_resident)}/abitante` : ""].filter(Boolean).join(" · ") : "non pubblicata in Italia" },
        { label: "Installazioni", value: int(nInst), sub: fin(s.land_km2) ? `${count3(s.land_km2)} km² di terreno militare` : "siti nella regione" },
      ])}
      ${p && branch.some(([, v]) => fin(v) && v > 0) ? `<p class="adv-note"><b>In servizio per forza armata:</b> ${branch.filter(([, v]) => fin(v) && v > 0).map(([k, v]) => `${esc(k)} ${int(v)}`).join(" · ")}${fin(p.civilian?.total) ? `. Civili della Difesa: ${int(p.civilian?.total)}` : ""}.</p>` : ""}
      ${sp && (fin(sp.contracts) || fin(sp.payroll) || fin(sp.grants)) ? `<p class="adv-note"><b>Dove vanno i soldi:</b> contratti ${money(sp.contracts)}, stipendi ${money(sp.payroll)}, contributi ${money(sp.grants)}.</p>` : ""}
      ${sp?.top_vendors?.length ? `<p class="adv-note"><b>Primi fornitori:</b> ${sp.top_vendors.map((v) => `${esc(v.name)} ${money(v.contracts)}`).join(" · ")}</p>` : ""}
      ${sp?.top_counties?.length ? `<h4 class="adv-h4">Contratti per comune</h4><div class="adv-chiplist">${sp.top_counties.map((c, i) => `<button type="button" class="adv-mini" data-county="${i}"${c.county ? "" : " disabled title=\"Comune non sulla mappa\""}>${esc(c.name)} <b>${money(c.contracts)}</b></button>`).join("")}</div>` : ""}
    </div>`;
    detail.querySelectorAll("[data-county]").forEach((b) => {
      const c = sp.top_counties[+b.dataset.county];
      const row = c.county ? counties?.byKey.get(c.county) : null;
      if (!row) return;
      b.addEventListener("pointerenter", () => link.hover(rowsHighlight(counties, [row])));
      b.addEventListener("pointerleave", () => link.hover(null));
      b.addEventListener("click", () => counties.focus(row));
    });
  }

  // --- garrisons ------------------------------------------------------------------------------------------------
  const gBody = section(el, {
    title: "Città di presidio",
    note: `${esc(txt(mil.rules?.encampment) || txt(mil.rule, IT.encampment))}`,
  });
  const garrisons = Object.entries(mil.cities || {}).map(([id, c]) => ({ ...c, key: id, row: metros.byKey.get(id) })).filter((g) => g.row);
  const hasShare = garrisons.some((g) => fin(g.share));
  const hasLand = garrisons.some((g) => fin(g.land_share));
  const gTable = createTable(gBody, {
    caption: "Città di presidio", rank: true, maxHeight: 250, search: "Cerca una città",
    searchText: (g) => g.row.name,
    columns: [
      { key: "name", label: "Città", align: "l", width: "minmax(0,1.8fr)", value: (g) => g.row.name, html: (g) => `${esc(g.row.name)} <span class="sub">${esc(g.row.sub)}</span>`, tip: (g) => `${g.row.name}: ${(g.installations || []).map((id) => instByKey.get(id)?.name || id).join(", ")}` },
      { key: "tier", label: "Rango", align: "l", width: "minmax(0,.8fr)", value: (g) => (g.tier === "fortress" ? 0 : 1), text: (g) => `${g.tier === "fortress" ? "Fortezza" : "Presidio"}${g.naval ? " ⚓" : ""}` },
      ...(hasShare ? [
        { key: "af", label: "In divisa", value: (g) => g.armed_forces, text: (g) => count3(g.armed_forces), title: "Militari residenti (dove vivono)" },
        { key: "share", label: "Quota", value: (g) => g.share, text: (g) => pct(g.share), title: "Quota dei residenti in servizio", bar: { max: Math.max(...garrisons.map((g) => g.share || 0), 0.01), color: "rgba(135,150,171,.35)" } },
      ] : hasLand ? [
        { key: "land", label: "Terreno", value: (g) => g.land_km2, text: (g) => (fin(g.land_km2) ? `${count3(g.land_km2)} km²` : "–"), title: "Terreno militare dei siti che contano" },
        { key: "lshare", label: "Quota", value: (g) => g.land_share, text: (g) => pct(g.land_share), title: "Quota della superficie della città", bar: { max: Math.max(...garrisons.map((g) => g.land_share || 0), 0.01), color: "rgba(135,150,171,.35)" } },
      ] : [
        { key: "n", label: "Installazioni", value: (g) => (g.installations || []).length, text: (g) => int((g.installations || []).length) },
      ]),
    ],
    rows: garrisons, sort: { key: hasShare ? "share" : hasLand ? "lshare" : "n", dir: "desc" },
    onHover: (g) => link.hover(g ? rowsHighlight(metros, [g.row]) : null),
    onClick: (g) => metros.focus(g.row),
  });
  if (garrisons.some((g) => g.naval)) gBody.insertAdjacentHTML("beforeend", `<p class="adv-note">⚓ navale: le installazioni della Marina della città pesano più di quelle delle altre forze armate (una grande installazione conta 4, una base 1).</p>`);
  if (!garrisons.length) gBody.closest(".adv-sec").hidden = true;

  // --- ranges ---------------------------------------------------------------------------------------------------
  const rBody = section(el, { title: "Poligoni e zone interdette", note: esc(txt(mil.rules?.ranges, IT.ranges)) });
  const ranges = (mil.ranges || []).map((r) => ({ ...r, key: r.id }));
  if (!ranges.length) rBody.closest(".adv-sec").hidden = true;
  const rTable = createTable(rBody, {
    caption: "I poligoni più grandi", rank: true, maxHeight: 240,
    columns: [
      { key: "name", label: "Poligono", align: "l", width: "minmax(0,2fr)", value: (r) => r.name, html: (r) => `<i class="dot" style="background:${esc(compById.get(r.component)?.color || "#999")}"></i>${esc(r.name)}` },
      { key: "state", label: "Regione", align: "l", width: "48px", value: (r) => r.state, text: (r) => r.state || "–" },
      { key: "area", label: "Superficie", width: "minmax(0,.9fr)", value: (r) => r.area_km2, text: (r) => (fin(r.area_km2) ? `${count3(r.area_km2)} km²` : "–"), bar: { max: Math.max(...ranges.map((r) => r.area_km2 || 0), 1), color: "rgba(194,74,62,.3)" } },
    ],
    rows: ranges, sort: { key: "area", dir: "desc" },
    onHover: (r) => link.hover(r ? { cells: new Set(r.cells || []), dimOthers: true, color: "#f09a7f", label: r.name } : null),
    onClick: (r) => { const b = app.highlightBounds({ cells: new Set(r.cells || []) }); if (b) frameBox(app, b, { pad: 60, maxScale: 2.6 }); },
  });

  // --- veterans -------------------------------------------------------------------------------------------------
  const vBody = section(el, {
    title: "Veterani e militari residenti",
    note: "Veterani e militari in servizio, contati dove vivono. Le quote di regioni e città sono somme dei conteggi ÷ somme delle basi dei loro comuni.",
  });
  // Italy has no veterans figure by comune: the whole section stays hidden until some level has one.
  const hasVets = ["states", "metros", "counties"].some((k) => data.levels[k]?.rows.some((r) => fin(r.v.veterans_pct)));
  if (!hasVets) vBody.closest(".adv-sec").hidden = true;
  let vLevel = "states";
  const vCtl = mk("div", "adv-row");
  vBody.appendChild(vCtl);
  segmented(vCtl, {
    label: "Luoghi", value: vLevel,
    options: [{ value: "states", label: "Regioni" }, { value: "metros", label: "Città" }, ...(counties ? [{ value: "counties", label: "Comuni" }] : [])],
    onChange: (v) => { vLevel = v; vTable.setRows(vRows()); },
  });
  const vRows = () => data.levels[vLevel].rows.filter((r) => fin(r.v.veterans_pct) && (vLevel !== "counties" || (r.v.population || 0) >= 10000));
  const vTable = createTable(vBody, {
    caption: "Veterani e militari", rank: true, maxHeight: 260, search: "Cerca un luogo", empty: "Dato non disponibile per l'Italia.",
    columns: [
      { key: "name", label: "Luogo", align: "l", width: "minmax(0,1.7fr)", value: (r) => r.name, html: (r) => `${esc(r.name)}${r.level !== "states" && r.sub ? ` <span class="sub">${esc(r.sub)}</span>` : ""}` },
      { key: "veterans", label: "Veterani", value: (r) => r.v.veterans, text: (r) => count3(r.v.veterans) },
      { key: "veterans_pct", label: "Quota", value: (r) => r.v.veterans_pct, text: (r) => pct(r.v.veterans_pct), bar: { max: 0.2, color: "rgba(135,150,171,.35)" }, title: "Veterani tra i residenti adulti" },
      { key: "armed_forces_pct", label: "In divisa", value: (r) => r.v.armed_forces_pct, text: (r) => pct(r.v.armed_forces_pct), title: "Militari in servizio tra i residenti" },
    ],
    rows: vRows(), sort: { key: "veterans_pct", dir: "desc" },
    onHover: (r) => link.hover(r ? rowsHighlight(data.levels[vLevel], [r]) : null),
    onClick: (r) => data.levels[vLevel].focus(r),
  });
  vBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Solo i comuni con più di 10.000 abitanti (le stime dei comuni piccoli sono instabili).</p>`);

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, Array.isArray(mil.sources) ? mil.sources : [], [
    esc(txt(mil.caveats, IT.caveats)),
    "La taglia delle installazioni viene dalla superficie del perimetro, mai dal personale: un poligono «grande» può avere poche persone, un comando piccolo molte.",
    "Militari e spesa per la difesa per regione non sono pubblicati come per gli Stati Uniti: dove mancano, le sezioni non compaiono.",
  ].filter(Boolean)));

  // --- map ------------------------------------------------------------------------------------------------------
  const bubbles = ctx.bubbles("bases", {
    rMax: 14, minR: 2.6, alpha: 0.6,
    tip: (b) => {
      const it = b.it, c = compById.get(it.component);
      return `<b>${esc(it.name)}</b><br>${esc(c?.name || it.component || "")} · ${esc(TIER_LABEL[it.tier] || it.tier || "")}${fin(it.area_km2) ? ` · ${count3(it.area_km2)} km²` : ""}${it.state ? ` · ${esc(it.state)}` : ""}${it.status && it.status !== "act" ? `<br><span class="sub">${esc(STATUS[it.status] || it.status)}</span>` : ""}`;
    },
    onHover: (b) => {
      instTable.setHot(b ? b.key : null);
      link.hover(b && b.it.cells?.length ? { cells: new Set(b.it.cells), noBeacon: true } : null);
    },
    onClick: (b) => { instTable.setHot(b.key); flyTo(b.it); },
  });

  function visible() {
    return insts.filter((it) => st.comps.has(it.component) && (st.tier === "all" || it.tier === "major" || (st.tier === "big" && it.tier === "base")) && (!st.state || it.state === st.state));
  }
  function setState(abbr, fly = false) {
    st.state = abbr;
    stacks?.setSelected(abbr);
    if (!abbr) stacks?.setSelected(null);
    apply();
    drawDetail();
    const i = abbr ? stateIdx(abbr) : null;
    if (i != null && fly) {
      const b = app.highlightBounds({ states: new Set([i]) });
      if (b) frameBox(app, b, { pad: 30, maxScale: 2.6 });
    }
  }
  function apply() {
    const vis = visible();
    instTable.setRows(vis);
    bubbles.set(vis.map((it) => ({ key: it.key, x: it.x, y: it.y, value: fin(it.area_km2) ? Math.min(AREA_CAP, it.area_km2) : 0, color: compById.get(it.component)?.color || "#999", it })), { vMax: AREA_CAP });
    const i = st.state ? stateIdx(st.state) : null;
    link.base(i != null ? { states: new Set([i]), dimOthers: true } : null);
    stateChip.innerHTML = st.state
      ? `<span class="adv-fchip">Regione: <b>${esc(stateName(st.state))}</b> · ${int(vis.length)} siti<button type="button" data-clear-state aria-label="Togli il filtro della regione">✕</button></span>`
      : "";
  }
  if (metricsHere.length) drawStates();
  apply();

  return {
    onMapHover(h) {
      const owner = h.cell >= 0 ? app.w.raw.owner[h.cell] : -1;
      const abbr = owner >= 0 ? stLevel.rows[owner]?.key : null;
      stacks?.setHot(abbr || null);
      const r = h.cell >= 0 ? cellRange.get(h.cell) : null;
      rTable.setHot(r ? r.id : null, !!r);
      // A fort or range drawn by the map-art layer names its record; otherwise the boundary under the pointer.
      const inst = h.item?.kind === "fort" ? instByKey.get(h.item.data?.id) : h.cell >= 0 ? cellInst.get(h.cell) : null;
      if (inst) instTable.setHot(inst.key);
      if (h.item?.kind === "range") rTable.setHot(h.item.data?.id ?? null);
      const m = h.cell >= 0 ? metros.rowAtCell(h.cell) : null;
      gTable.setHot(m && mil.cities?.[m.key] ? m.key : null, false);
      const vr = h.cell >= 0 ? data.levels[vLevel]?.rowAtCell(h.cell) : null;
      vTable.setHot(vr ? vr.key : null, false);
    },
    onMapClick(ev) {
      const fort = ev.item?.kind === "fort" ? instByKey.get(ev.item.data?.id) : null;
      if (fort) { instTable.setHot(fort.key); flyTo(fort); return true; }
      // A click on a state (not a city) filters the General's view to it; a second click clears it.
      if (ev.city || ev.state == null) return false;
      const abbr = stLevel.rows[ev.state]?.key;
      if (!abbr) return false;
      setState(st.state === abbr ? null : abbr);
      return true;
    },
    onEscape() {
      if (st.state) { setState(null); return true; }
      return false;
    },
  };
}

const STATUS = { act: "Attiva", semi: "Semi-attiva", care: "In custodia" };
const STATE_NAMES = {};

