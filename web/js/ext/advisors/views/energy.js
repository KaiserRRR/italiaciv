// Energy & Resources advisor: the mapped power sites, mines and oil & gas plays.
import { esc, fin } from "../core/util.js";
import { fmtValue, mw, int, count3 } from "../core/fmt.js";
import { barList, shareBar, stackedBars, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, chips, sourcesHtml } from "../core/view.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { glyph } from "../../../ui/icon.js";
import { resourceUnit } from "../../../format.js";

const GROUPS = [
  { id: "thermal", label: "Centrali", types: ["nuclear", "coal_plant", "gas_plant", "geothermal"] },
  { id: "water", label: "Idroelettrico", types: ["hydro", "pumped_storage"] },
  { id: "renew", label: "Eolico, solare e batterie", types: ["wind", "solar", "battery"] },
  { id: "mines", label: "Miniere e cave", types: ["coal_mine", "gold", "copper", "iron", "silver", "platinum", "molybdenum", "lead_zinc", "rare_earths", "uranium", "marble", "quarry",
    "feldspar", "marl", "bentonite", "salt", "kaolin", "talc", "fluorite", "olivine", "clay"] },
  { id: "plays", label: "Petrolio e gas", types: ["oil", "gas"] },
  { id: "reserv", label: "Grandi invasi", types: ["reservoir"] },
];

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const res = app.data.resources;
  if (!res) {
    el.innerHTML = `<p class="adv-empty pad">Dato non disponibile per l'Italia: le risorse (centrali, miniere, giacimenti) non sono ancora sulla mappa.</p>`;
    return {};
  }
  const types = res.types;
  const typeById = new Map(types.map((t) => [t.id, t]));
  const items = res.items.map((it, i) => ({ ...it, idx: i, key: String(i) }));
  const nat = res.summary?.national || {};
  const isMW = (t) => typeById.get(t)?.unit === "MW";
  const mwTypes = types.filter((t) => t.unit === "MW");
  const states = app.data.states || [];
  const stateIdx = new Map(states.map((s, i) => [s.abbr, i]));
  // Draw groups in GROUPS order, plus any type the groups do not list.
  const listed = new Set(GROUPS.flatMap((g) => g.types));
  const groups = GROUPS.map((g) => ({ ...g, types: g.types.filter((t) => typeById.has(t)) })).filter((g) => g.types.length);
  const extra = types.filter((t) => !listed.has(t.id)).map((t) => t.id);
  if (extra.length) groups.push({ id: "other", label: "Altro", types: extra });

  const st = { on: new Set(types.map((t) => t.id)), min: 0, state: null };
  ctx.setShowResources(true);

  // --- headline -------------------------------------------------------------------------------------------------
  const totalMW = mwTypes.reduce((a, t) => a + (nat[t.id]?.value || 0), 0);
  const sites = mwTypes.reduce((a, t) => a + (nat[t.id]?.count || 0), 0);
  const top = el.appendChild(document.createElement("div"));
  top.innerHTML = tiles([
    { label: "Potenza sulla mappa", value: mw(totalMW), sub: `${int(sites)} impianti` },
    groups.some((g) => g.id === "mines")
      ? { label: "Miniere e cave", value: int(groups.find((g) => g.id === "mines").types.reduce((a, t) => a + (nat[t]?.count || 0), 0)), sub: "miniere attive, una per sito" }
      : { label: "Grandi invasi", value: int(nat.reservoir?.count || 0), sub: fin(nat.reservoir?.value) ? `${int(nat.reservoir.value)} mln m³ di progetto` : "dighe sopra i 20 mln m³" },
    { label: "Petrolio e gas", value: int((nat.oil?.count || 0) + (nat.gas?.count || 0)), sub: "concessioni in produzione" },
  ]) + `<p class="adv-callout">${esc(/^Totals of the mapped/.test(res.summary?.note || "") || !res.summary?.note
    ? "Totali dei soli siti sulla mappa: ogni tipo ha una soglia di taglia (vedi la sua descrizione), quindi non sono la potenza o la produzione completa di una regione o dell'Italia. Petrolio e gas sono la produzione dell'anno delle concessioni sulla mappa; gli invasi sono volumi di progetto."
    : res.summary.note)}</p>`;

  // --- national mix ---------------------------------------------------------------------------------------------
  const mixBody = section(el, { title: "Il mix energetico nazionale", kicker: "Impianti sulla mappa, sopra le soglie", note: "La potenza degli impianti sulla mappa, per tipo. Gli impianti piccoli non sono disegnati, quindi questa <b>non</b> è tutta la potenza installata del paese: mostra dove stanno i grandi impianti e con che cosa vanno." });
  const mixParts = mwTypes.map((t) => ({ key: t.id, label: t.name, value: nat[t.id]?.value || 0, color: t.color, text: mw(nat[t.id]?.value), icon: glyph(t, 14) })).sort((a, b) => b.value - a.value);
  const mixHover = (p) => {
    if (!p) { link.hover(null); bubbles.setSelected(null); return; }
    const set = new Set(visible().filter((it) => it.type === p.key).map((it) => it.idx));
    link.hover({ resources: set, dimOthers: true });
    bubbles.setSelected(new Set(visible().filter((it) => it.type === p.key).map((it) => it.key)));
  };
  const solo = (typeId) => {
    const only = st.on.size === 1 && st.on.has(typeId);
    st.on = only ? new Set(types.map((t) => t.id)) : new Set([typeId]);
    typeChips.set(st.on);
    apply();
  };
  shareBar(mixBody, { parts: mixParts, legend: false, onHover: mixHover, onClick: (p) => solo(p.key) });
  const mixBars = barList(mixBody, {
    rows: mixParts.map((p) => ({ ...p, sub: `${int(nat[p.key]?.count || 0)} impianti` })),
    onHover: mixHover, onClick: (p) => solo(p.key), ariaLabel: "Potenza sulla mappa per tipo",
  });

  // --- filters --------------------------------------------------------------------------------------------------
  const fBody = section(el, { title: "Filtra la mappa", note: "Accendi e spegni i tipi (Alt-clic per mostrarne uno solo). La mappa attenua il terreno e disegna ogni impianto come un cerchio grande quanto la sua potenza." });
  const typeChips = chips(fBody, {
    label: "Tipi di risorsa",
    items: groups.flatMap((g) => g.types.map((t) => {
      const ty = typeById.get(t);
      return { key: t, label: ty.name.replace(/ \((shale play|giacimento)\)/, ""), color: ty.color, icon: glyph(ty, 13), count: nat[t]?.count ?? null };
    })),
    onChange: (on) => { st.on = on; apply(); },
  });
  const quick = document.createElement("div");
  quick.className = "adv-row";
  quick.innerHTML = groups.map((g) => `<button type="button" class="adv-mini" data-g="${g.id}">${esc(g.label)}</button>`).join("") +
    `<button type="button" class="adv-mini" data-g="all">Tutti</button><button type="button" class="adv-mini" data-g="none">Nessuno</button>`;
  fBody.appendChild(quick);
  quick.addEventListener("click", (e) => {
    const g = e.target.closest("[data-g]")?.dataset.g;
    if (!g) return;
    st.on = g === "all" ? new Set(types.map((t) => t.id)) : g === "none" ? new Set() : new Set(groups.find((x) => x.id === g).types);
    typeChips.set(st.on);
    apply();
  });
  const slider = document.createElement("div");
  slider.className = "adv-slider";
  slider.innerHTML = `<label><span>Taglia minima</span><input type="range" min="0" max="3000" step="100" value="0" aria-label="Potenza minima degli impianti in MW"><b>Qualsiasi</b></label>
    <p class="adv-note adv-min-note" hidden>Miniere e giacimenti sono nascosti finché c'è un minimo: non si misurano in MW.</p>`;
  fBody.appendChild(slider);
  const range = slider.querySelector("input");
  range.addEventListener("input", () => {
    st.min = +range.value;
    slider.querySelector("b").textContent = st.min ? `≥ ${int(st.min)} MW` : "Qualsiasi";
    slider.querySelector(".adv-min-note").hidden = !st.min;
    apply();
  });
  const stateChip = document.createElement("div");
  stateChip.className = "adv-row adv-filterbar";
  fBody.appendChild(stateChip);
  stateChip.addEventListener("click", (e) => { if (e.target.closest("[data-clear-state]")) setState(null); });
  const legendBox = document.createElement("div");
  fBody.appendChild(legendBox);

  // --- top sites ------------------------------------------------------------------------------------------------
  const tBody = section(el, { title: "Siti", note: "Ogni sito sulla mappa che passa i filtri. Passaci sopra per trovarlo sulla mappa; clicca per volarci." });
  const sizeSort = (r) => (isMW(r.type) && fin(r.value) ? r.value : null);
  const table = createTable(tBody, {
    caption: "Siti delle risorse sulla mappa",
    search: "Cerca siti, regioni, gestori",
    searchText: (r) => `${r.name} ${r.state || ""} ${r.detail || ""} ${typeById.get(r.type)?.name || ""}`,
    rank: true,
    columns: [
      { key: "name", label: "Sito", align: "l", width: "minmax(0,1.7fr)", value: (r) => r.name, html: (r) => `<span class="ic">${glyph(typeById.get(r.type), 13)}</span>${esc(r.name)}` },
      { key: "type", label: "Tipo", align: "l", width: "minmax(0,1fr)", value: (r) => typeById.get(r.type)?.name, text: (r) => typeById.get(r.type)?.name.replace(/ \((shale play|giacimento)\)/, "") || r.type },
      { key: "state", label: "Regione", align: "l", width: "52px", value: (r) => r.state, text: (r) => r.state || "–" },
      { key: "value", label: "Taglia", width: "minmax(0,.95fr)", value: sizeSort, text: (r) => sizeText(r), title: "Ordina per potenza (MW; le altre unità vanno in fondo)" },
    ],
    rows: [],
    sort: { key: "value", dir: "desc" },
    maxHeight: 300,
    onHover: (r) => {
      link.hover(r ? { resources: new Set([r.idx]), dimOthers: true, label: r.name } : null);
      bubbles.setHot(r ? r.key : null);
    },
    onClick: (r) => flyTo(r),
  });
  function sizeText(r) {
    const t = typeById.get(r.type);
    if (!fin(r.value)) return "–";
    if (t?.unit === "MW") return mw(r.value);
    if (t?.unit === "employees" || t?.unit === "addetti") return `${int(r.value)} addetti`;
    if (t?.unit === "t/yr" || /tons|tonnellate/.test(t?.unit || "")) return `${count3(r.value)} t/anno`;
    if (/km/.test(t?.unit || "")) return `${count3(r.value)} km²`;
    if (resourceUnit(t)) return `${fmtValue("float", r.value)} ${resourceUnit(t)}`;
    return fmtValue("float", r.value);
  }
  function flyTo(r) {
    focusPoint(app, r.x, r.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- per state ------------------------------------------------------------------------------------------------
  const sBody = section(el, { title: "Potenza per regione", note: "La potenza sulla mappa di ogni regione, per tipo. Clicca una regione per filtrare tutto su di lei; cliccala di nuovo per togliere il filtro." });
  const stateRows = states
    .map((s, i) => {
      // states.json has no energy block for Italy: the per-region MW come from resources.json's summary.
      const sum = res.summary?.states?.[s.abbr] || {};
      const parts = s.energy?.by_type || Object.fromEntries(mwTypes.filter((t) => fin(sum[t.id]?.value)).map((t) => [t.id, sum[t.id].value]));
      const total = s.energy?.total || Object.values(parts).reduce((a, v) => a + (fin(v) ? v : 0), 0);
      return { key: s.abbr, label: s.name, idx: i, parts, total, text: mw(total) };
    })
    .filter((r) => r.total > 0)
    .sort((a, b) => b.total - a.total);
  const stacks = stackedBars(sBody, {
    rows: stateRows, keys: mwTypes.map((t) => ({ key: t.id, label: t.name, color: t.color })), fmt: (v) => mw(v),
    ariaLabel: "Potenza sulla mappa per regione",
    onHover: (x) => {
      if (!x) return link.hover(null);
      const sIdx = x.row.idx;
      const set = x.part ? new Set(items.filter((it) => it.state === x.row.key && it.type === x.part).map((it) => it.idx)) : undefined;
      link.hover({ states: new Set([sIdx]), resources: set, dimOthers: true, label: x.part ? `${x.row.label}: ${typeById.get(x.part)?.name || x.part}` : x.row.label });
    },
    onClick: (x) => setState(st.state === x.row.key ? null : x.row.key, true),
  });
  const withPower = new Set(stateRows.map((r) => r.key));
  const noPower = states.filter((s) => !withPower.has(s.abbr)).map((s) => s.name);
  if (!stateRows.length) sBody.insertAdjacentHTML("beforeend", `<p class="adv-empty">Dato non disponibile per l'Italia: la potenza per regione non è ancora calcolata.</p>`);
  else if (noPower.length) sBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Nessun impianto sulla mappa: ${esc(noPower.join(", "))}.</p>`);

  // --- explainer ------------------------------------------------------------------------------------------------
  const eBody = section(el, { title: "Che cosa vogliono dire i simboli", note: "Ogni tipo di risorsa, la soglia che un sito deve superare per finire sulla mappa e da dove viene il dato." });
  eBody.innerHTML = groups.map((g) => `<h4 class="adv-h4">${esc(g.label)}</h4>${g.types.map((t) => {
    const ty = typeById.get(t);
    const s = nat[t] || {};
    const src = data.source(ty.source);
    const total = fin(s.value) ? (ty.unit === "MW" ? mw(s.value) : `${count3(s.value)} ${resourceUnit(ty)}`) : /^km²/.test(ty.unit || "") ? "aree non sommabili" : "";
    return `<div class="adv-explain" style="--cc:${esc(ty.color)}"><span class="ic">${glyph(ty, 22)}</span><div>
      <b>${esc(ty.name)}</b> <span class="sub">${int(s.count || 0)} sulla mappa${total ? ` · ${esc(total)}` : ""} · misurati in ${esc(resourceUnit(ty))}</span>
      <p>${esc(ty.description)}</p><span class="src">Fonte: ${esc(src ? `${src.title} (${src.vintage || src.publisher})` : ty.source)}</span></div></div>`;
  }).join("")}`).join("");

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [...new Set(types.map((t) => t.source).filter(Boolean))], [
    "Sono disegnati solo i siti sopra la soglia del loro tipo, quindi i totali <b>non</b> sono la potenza della regione o del paese.",
    "La potenza è quella installata (MW), non l'elettricità prodotta: un parco solare da 1.000 MW produce in un anno molto meno di una centrale termica da 1.000 MW.",
    "Miniere, cave e giacimenti si misurano in altre unità (addetti, produzione, superficie): non si sommano ai MW.",
    "Un sito conta nella regione in cui è registrato; qualche sito di confine cade in un esagono di un'altra regione.",
  ]));

  // --- map ------------------------------------------------------------------------------------------------------
  const bubbles = ctx.bubbles("sites", {
    rMax: 24,
    tip: (b) => {
      const it = b.it, t = typeById.get(it.type);
      return `<b>${esc(it.name)}</b><br>${esc(t.name)} · <b>${esc(mw(it.value))}</b>${it.state ? ` · ${esc(it.state)}` : ""}${it.detail ? `<br><span class="sub">${esc(it.detail)}</span>` : ""}`;
    },
    onHover: (b) => table.setHot(b ? b.key : null),
    onClick: (b) => { table.setHot(b.key); flyTo(b.it); },
  });

  function visible() {
    return items.filter((it) => st.on.has(it.type) && (!st.min || (isMW(it.type) && fin(it.value) && it.value >= st.min)) && (!st.state || it.state === st.state));
  }

  function setState(abbr, fly = false) {
    st.state = abbr;
    stacks.setSelected(abbr);
    apply();
    if (abbr && fly) {
      const b = app.highlightBounds({ states: new Set([stateIdx.get(abbr)]) });
      if (b) frameBox(app, b, { pad: 30, maxScale: 2.6 });
    }
  }

  function apply() {
    const typesOn = st.min ? new Set([...st.on].filter(isMW)) : st.on;
    const all = typesOn.size === types.length && !st.min;
    ctx.setResourceFilter(all ? null : { types: new Set(typesOn), minValue: st.min || undefined });
    const vis = visible();
    table.setRows(vis);
    const mwVis = vis.filter((it) => isMW(it.type) && fin(it.value));
    const vMax = Math.max(1, ...items.filter((it) => isMW(it.type) && fin(it.value)).map((it) => it.value));
    bubbles.set(mwVis.map((it) => ({ key: it.key, x: it.x, y: it.y, value: it.value, color: typeById.get(it.type).color, it })), { vMax });
    const sIdx = st.state ? stateIdx.get(st.state) : null;
    link.base({ dimOthers: true, states: sIdx != null ? new Set([sIdx]) : undefined });
    stateChip.innerHTML = st.state
      ? `<span class="adv-fchip">Regione: <b>${esc(states[sIdx]?.name || st.state)}</b> · ${int(vis.length)} siti<button type="button" data-clear-state aria-label="Togli il filtro della regione">✕</button></span>`
      : "";
    const r = (v) => 24 * Math.sqrt(v / vMax);
    legendBox.innerHTML = sizeLegend([250, 1000, 4000].filter((v) => v <= vMax * 1.2), r, (v) => `${int(v)} MW`, "Area del cerchio = potenza");
    mixBars.setSelected(st.on.size === 1 ? [...st.on][0] : null);
  }
  apply();

  return {
    onMapHover(h) {
      if (h.resource) {
        const it = items[res.items.indexOf(h.resource)];
        if (it) table.setHot(it.key);
      }
    },
    onEscape() {
      if (st.state) { setState(null); return true; }
      return false;
    },
    destroy() {},
  };
}
