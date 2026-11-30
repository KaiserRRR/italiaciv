// Knowledge advisor: degrees, broadband and the Science yield.
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { scienceLens } from "../core/lenses.js";

const METRO_MIN = 250000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const nation = app.data.nation;
  const { metros, counties } = data.levels;
  const sci = nation.yields?.find((y) => y.key === "science");
  const usSci = n.yields?.science;
  const usShare = ratio(usSci, n.employed);
  const wavg = (k) => {
    if (!counties) return null;
    let a = 0, w = 0;
    for (const r of counties.rows) if (fin(r.v[k]) && fin(r.v.population)) { a += r.v[k] * r.v.population; w += r.v.population; }
    return w ? a / w : null;
  };

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "Occupati della scienza", value: count3(usSci), sub: `${pct(usShare)} degli occupati`, color: sci?.color },
    { label: "Laureati", value: pct(fin(n.graduates) ? n.graduates : wavg("bachelors")), sub: "residenti di 25-64 anni" },
    { label: "Fibra", value: pct(fin(n.broadband) ? n.broadband : wavg("broadband")), sub: "famiglie raggiunte" },
  ]));

  // --- the map: degrees by default (the scatter's x axis), or the Science yield's share by metro ----------------
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: counties ? "bachelors" : "science",
    options: [
      ...(counties ? [{ value: "bachelors", label: "Laureati", lens: () => "bachelors" }] : []),
      { value: "science", label: "Scienza", lens: () => scienceLens(data) },
      ...(counties ? [{ value: "broadband", label: "Fibra", lens: () => "broadband" }] : []),
      { value: "terrain", label: "Terreno", lens: () => null },
    ],
  });

  // --- science yield --------------------------------------------------------------------------------------------
  const sBody = section(el, { title: "La resa Scienza", note: `${esc(sci?.description || "Occupati in informazione e comunicazione e nelle attività professionali, scientifiche e tecniche.")} Per la classifica delle quote, solo le città con più di ${count3(METRO_MIN)} abitanti.` });
  const sHost = document.createElement("div");
  let mode = "share";
  segmented(sBody, { label: "Classifica per", value: mode, options: [{ value: "share", label: "Quota di occupati" }, { value: "abs", label: "Più occupati" }], onChange: (v) => { mode = v; drawSci(); } });
  const sMap = document.createElement("button");
  sMap.type = "button";
  sMap.className = "adv-mini";
  sMap.textContent = "Colora la mappa per occupati della scienza";
  sMap.addEventListener("click", () => picker.set("science"));
  sBody.querySelector(".adv-seg")?.after(sMap);
  sBody.appendChild(sHost);
  const share = (r) => ratio(r.v.y_science, r.v.employed);
  function drawSci() {
    sHost.innerHTML = "";
    const list = mode === "abs" ? topBy(metros.rows, (r) => r.v.y_science, { n: 12 }) : topBy(metros.rows, share, { n: 12, min: METRO_MIN });
    barList(sHost, {
      rank: true, ariaLabel: "Le città della scienza",
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: mode === "abs" ? pct(share(x.r)) : `×${(share(x.r) / usShare).toFixed(2).replace(".", ",")} l'Italia`, value: x.v, text: mode === "abs" ? count3(x.v) : pct(x.v), color: sci?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
      onClick: (r) => metros.focus(r.row),
    });
  }
  drawSci();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">Il file dei comuni non è disponibile, quindi mancano i grafici per comune.</p>`);
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["eurostat_conti"], []));
    return {};
  }

  // --- degrees vs income ----------------------------------------------------------------------------------------
  const dBody = section(el, { title: "Laurea e reddito", note: "La quota di residenti di 25-64 anni con una laurea rispetto al reddito per contribuente; il colore è la copertura in fibra. Trascina per selezionare; passa sulla mappa per ritrovare un luogo." });
  const dCtl = document.createElement("div");
  dCtl.className = "adv-row";
  dBody.appendChild(dCtl);
  let level = "counties";
  segmented(dCtl, { label: "Luoghi", value: level, options: [{ value: "counties", label: "Comuni" }, { value: "metros", label: "Città" }], onChange: (v) => { level = v; drawDeg(); } });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const bbDom = robustDomain(counties.rows.map((r) => r.v.broadband), 0.02) || [0.3, 0.95];
  const bbColor = colorScale({ type: "seq", domain: bbDom, ramp: RAMPS.seq });
  const scatter = createScatter(dBody, {
    height: 300, points: [],
    x: { label: "Laureati 25-64", fmt: (v) => fmtShort("pct", v) },
    y: { label: "Reddito per contribuente", fmt: money, log: true },
    size: { label: "Abitanti", fmt: count3, max: 14, min: 1.4 },
    color: (c) => bbColor(c), colorLabel: "Fibra", colorFmt: (v) => pct(v),
    onHover: (p) => link.hover(p ? rowsHighlight(lv(), [p.row]) : null),
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> ${level === "counties" ? "comuni" : "città"} · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} abitanti ${frameBtn()}<button type="button" class="adv-mini" data-clear>Azzera</button>` : "";
    },
  });
  dBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: bbDom, fmt: (v) => fmtShort("pct", v), label: "Famiglie raggiunte dalla fibra" }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  dBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  function drawDeg() {
    clearSel();
    const rows = lv().rows;
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: r.v.bachelors, y: inc(r), s: r.v.population, c: r.v.broadband, label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
  }
  drawDeg();

  // --- broadband ------------------------------------------------------------------------------------------------
  const bBody = section(el, { title: "Chi resta senza fibra", note: "I comuni per quota di famiglie raggiunte dalla fibra fino a casa (AGCOM). Passa su una barra per contornare quei comuni." });
  const bHost = document.createElement("div");
  bBody.appendChild(bHost);
  const bbHist = histogram(bHost, {
    values: counties.rows.map((r) => ({ key: r.key, v: r.v.broadband })), bins: 30, domain: [0, 1], height: 120,
    fmt: (v) => fmtShort("pct", v), unitLabel: "comuni", label: "Istogramma della copertura in fibra dei comuni",
    colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.seq })(t),
    onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
  });
  createTable(bBody, {
    caption: "Fibra nei comuni", rank: true, maxHeight: 240, search: "Cerca un comune",
    rows: counties.rows.filter((r) => fin(r.v.broadband)),
    columns: [
      { key: "name", label: "Comune", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "population", label: "Abitanti", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
      { key: "broadband", label: "Fibra", value: (r) => r.v.broadband, text: (r) => pct(r.v.broadband), bar: { max: 1, color: "rgba(74,134,214,.4)" } },
      { key: "bachelors", label: "Laureati", value: (r) => r.v.bachelors, text: (r) => pct(r.v.bachelors) },
    ],
    sort: { key: "broadband", dir: "asc" },
    onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
    onClick: (r) => counties.focus(r),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["eurostat_conti", "istat_indicatori", "agcom_bbmap", "mef_irpef"], [
    "Gli occupati della scienza vengono dai conti regionali Eurostat per provincia (dove si lavora), ripartiti tra i comuni per abitanti: due città della stessa provincia hanno la stessa quota, e i settori sono interi (conta anche l'addetto di uno studio, non il ricercatore di un ospedale).",
    "I laureati e la fibra sono dati per comune; i valori delle città qui sono medie dei loro comuni pesate per abitanti.",
    "La mappa della scienza colora solo le città (sistemi locali del lavoro); gli esagoni grigi stanno fuori.",
    "La fibra misura le famiglie raggiunte dalla rete fino a casa (AGCOM), non chi ha davvero un abbonamento né la velocità.",
    ...(data.countiesOffMap ? [`${int(data.countiesOffMap)} dei comuni più piccoli sono più piccoli di un esagono: selezionarli non contorna niente sulla mappa.`] : []),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? lv().rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      bbHist.setHot(c ? bbHist.binOf(c.v.broadband)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
