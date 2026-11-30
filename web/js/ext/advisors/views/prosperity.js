// Prosperity & Housing advisor: income vs home values, poverty, rents and unemployment.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

const METRO_MIN = 250000;
const BIG_METRO = 500000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;

  const hasUnemp = fin(n.unemployment) || metros.rows.some((r) => fin(r.v.unemployment));
  const m2 = (inc, home) => (fin(inc) && fin(home) && home > 0 ? inc / home : null);
  const m2txt = (v) => (fin(v) ? `${v.toFixed(1).replace(".", ",")} m²` : "–");
  el.insertAdjacentHTML("beforeend", tiles([
    { label: "Reddito per contribuente", value: dollars(n.median_income), sub: "MEF, IRPEF 2023" },
    { label: "Valore delle case", value: fin(n.home_value) ? `${dollars(n.home_value)}/m²` : "–", sub: fin(m2(n.median_income, n.home_value)) ? `un anno di reddito = ${m2txt(m2(n.median_income, n.home_value))}` : "OMI 2026" },
    hasUnemp
      ? { label: "Disoccupazione", value: pct(n.unemployment), sub: "Censimento permanente ISTAT 2024, 25-64 anni" }
      : { label: "Occupazione 25-64", value: pct(n.employment_rate), sub: "ISTAT 2023" },
  ]));

  // --- income vs home value -------------------------------------------------------------------------------------
  const aBody = section(el, { title: "Quanto costa una casa", note: "Il valore delle case (€/m², OMI 1° semestre 2026) rispetto al reddito per contribuente (MEF 2023). Le linee tratteggiate segnano 40, 20 e 10 m² comprati con un anno di reddito: sopra, la casa è più difficile da permettersi. Trascina un rettangolo per selezionare luoghi; passa sulla mappa per ritrovarne uno qui." });
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  let level = counties ? "counties" : "metros";
  segmented(aCtl, { label: "Luoghi", value: level, options: [...(counties ? [{ value: "counties", label: "Comuni" }] : []), { value: "metros", label: "Città" }], onChange: (v) => { level = v; drawAfford(); } });
  for (const [id, label] of [["income", "Lente del reddito"], ["home", "Lente del valore delle case"]]) {
    const b = lensButton(app, id, label);
    if (b) aCtl.appendChild(b);
  }
  // Italian edition: home values are €/m², so affordability is the m² a year of income buys (fewer = dearer).
  const ratioDomain = [5, 40];
  const ratioColor = colorScale({ type: "seq", domain: ratioDomain, log: true, ramp: RAMPS.seq });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const ratioOf = (r) => m2(inc(r), r.v.home_value);
  const scatter = createScatter(aBody, {
    height: 310, points: [],
    x: { label: "Reddito per contribuente", fmt: money, log: true },
    y: { label: "Valore delle case (€/m²)", fmt: money, log: true },
    size: { label: "Abitanti", fmt: count3, max: 14, min: 1.4 },
    refLines: [{ k: 1 / 40, label: "40 m²" }, { k: 1 / 20, label: "20 m²" }, { k: 1 / 10, label: "10 m²" }],
    color: (c) => ratioColor(c), colorLabel: "m² per un anno di reddito", colorFmt: (v) => m2txt(+v),
    onHover: (p) => { link.hover(p ? rowsHighlight(lv(), [p.row]) : null); affTable.setHot(p ? p.key : null, false); },
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      affTable.setSelected(set);
      selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> ${level === "counties" ? "comuni selezionati" : "città selezionate"} · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} abitanti ${frameBtn()}<button type="button" class="adv-mini" data-clear>Azzera</button>` : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: ratioDomain, log: true, fmt: (v) => `${Math.round(v)} m²`, label: "m² di casa per un anno di reddito" }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); affTable.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  aBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Dove la casa pesa di più (meno m² per un anno di reddito)</h4>`);
  const affTable = createTable(aBody, {
    caption: "Casa e reddito", rank: true, maxHeight: 260, rows: [], search: "Cerca un luogo",
    columns: [
      { key: "name", label: "Luogo", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "inc", label: "Reddito", value: inc, text: (r) => money(inc(r)) },
      { key: "home", label: "€/m²", value: (r) => r.v.home_value, text: (r) => dollars(r.v.home_value) },
      { key: "ratio", label: "m²", title: "m² di casa comprati con un anno di reddito", value: (r) => ratioOf(r), html: (r) => fin(ratioOf(r)) ? `<span class="dot" style="background:${ratioColor(ratioOf(r))}"></span>${m2txt(ratioOf(r))}` : "–" },
    ],
    sort: { key: "ratio", dir: "asc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(lv(), [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => lv().focus(r),
  });
  function drawAfford() {
    clearSel();
    const rows = lv().rows.filter((r) => fin(ratioOf(r)));
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: inc(r), y: r.v.home_value, s: r.v.population, c: ratioOf(r), label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
    affTable.setRows(rows);
  }
  drawAfford();

  // --- poverty --------------------------------------------------------------------------------------------------
  let povHist = null;
  if (counties) {
    const pBody = section(el, { title: "Basso reddito", note: "I comuni per quota di persone in famiglie a basso reddito equivalente (indicatori comunali ISTAT 2023). Passa su una barra per contornare quei comuni; la tabella li elenca tutti." });
    const pCtl = document.createElement("div");
    pCtl.className = "adv-row";
    pBody.appendChild(pCtl);
    const lb = lensButton(app, "poverty", "Lente del basso reddito");
    if (lb) pCtl.appendChild(lb);
    const pHost = document.createElement("div");
    pBody.appendChild(pHost);
    const usPov = (() => {
      let a = 0, w = 0;
      for (const r of counties.rows) if (fin(r.v.poverty) && fin(r.v.population)) { a += r.v.poverty * r.v.population; w += r.v.population; }
      return w ? a / w : null;
    })();
    povHist = histogram(pHost, {
      values: counties.rows.map((r) => ({ key: r.key, v: r.v.poverty, w: r.v.population })), bins: 30, domain: [0, 0.6], height: 120,
      fmt: (v) => fmtShort("pct", v), unitLabel: "comuni", label: "Istogramma della quota di basso reddito nei comuni",
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(t),
      markers: fin(usPov) ? [{ v: usPov, label: `Italia ${pct(usPov)}` }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const povTable = createTable(pBody, {
      caption: "Basso reddito nei comuni", rank: true, maxHeight: 240, rows: counties.rows.filter((r) => fin(r.v.poverty)), search: "Cerca un comune",
      columns: [
        { key: "name", label: "Comune", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "population", label: "Abitanti", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
        { key: "poverty", label: "Basso reddito", value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 0.6, color: "rgba(232,119,74,.4)" } },
        { key: "income", label: "Reddito", value: (r) => r.v.income, text: (r) => money(r.v.income) },
      ],
      sort: { key: "poverty", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    ctx.cleanup(() => povTable.destroy());
  }

  // --- rent -----------------------------------------------------------------------------------------------------
  // Italy has no rent-to-income ratio: the section ranks the OMI rents (€/m² a month) instead.
  const hasBurden = metros.rows.some((r) => fin(r.v.rent_burden));
  const rentKey = hasBurden ? "rent_burden" : "median_rent";
  const rentFmt = (v) => (hasBurden ? pct(v) : fin(v) ? `${v.toFixed(2).replace(".", ",")} €/m²` : "–");
  const rBody = section(el, hasBurden
    ? { title: "Peso dell'affitto per città", note: `Affitto × 12 ÷ reddito, per le città con più di ${count3(METRO_MIN)} abitanti.` }
    : { title: "Gli affitti per città", note: `Affitto medio delle abitazioni, €/m² al mese (quotazioni OMI, 1° semestre 2026), per le città con più di ${count3(METRO_MIN)} abitanti. Il reddito accanto aiuta a leggerlo.` });
  const rentRows = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: hasBurden ? `${rentFmt(x.r.v.median_rent)}` : `reddito ${money(x.r.v.median_income)}`, value: x.v, text: rentFmt(x.v), row: x.r }));
  const rOpts = { onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null), onClick: (r) => metros.focus(r.row) };
  const hi = topBy(metros.rows, (r) => r.v[rentKey], { n: 10, min: METRO_MIN });
  const lo = topBy(metros.rows, (r) => r.v[rentKey], { n: 5, min: METRO_MIN, asc: true });
  if (hi.length) {
    const rmax = Math.max(...hi.map((x) => x.v));
    rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${hasBurden ? "I più pesanti" : "I più cari"}</h4>`);
    barList(rBody, { ...rOpts, rows: rentRows(hi), max: rmax, ariaLabel: "Affitti più cari" });
    rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${hasBurden ? "I più leggeri" : "I meno cari"}</h4>`);
    barList(rBody, { ...rOpts, rows: rentRows(lo), max: rmax, ariaLabel: "Affitti meno cari" });
  } else rBody.insertAdjacentHTML("beforeend", `<p class="adv-empty">Dato non disponibile per l'Italia.</p>`);

  // --- unemployment ---------------------------------------------------------------------------------------------
  // Without the census download the section falls back to the employment rate 25-64 (higher = better).
  const uKey = hasUnemp ? "unemployment" : "employment_rate";
  const uNat = n[uKey];
  const uBody = section(el, hasUnemp
    ? { title: "Disoccupazione", note: `Residenti di 25-64 anni in cerca di lavoro ÷ forze di lavoro (censimento permanente ISTAT 2024). Città con più di ${count3(BIG_METRO)} abitanti.` }
    : { title: "Occupazione", note: `Occupati tra i residenti di 25-64 anni (indicatori comunali ISTAT 2023; il tasso di disoccupazione non è disponibile per l'Italia a questo livello). Città con più di ${count3(BIG_METRO)} abitanti.` });
  const uHost = document.createElement("div");
  let uLevel = "states";
  segmented(uBody, { label: "Aree", value: uLevel, options: [{ value: "states", label: "Regioni" }, { value: "metros", label: "Grandi città" }], onChange: (v) => { uLevel = v; drawU(); } });
  uBody.appendChild(uHost);
  function drawU() {
    uHost.innerHTML = "";
    const lvU = uLevel === "states" ? states : metros;
    const min = uLevel === "states" ? 0 : BIG_METRO;
    const high = topBy(lvU.rows, (r) => r.v[uKey], { n: 8, min });
    const low = topBy(lvU.rows, (r) => r.v[uKey], { n: 8, min, asc: true });
    if (!high.length) { uHost.innerHTML = `<p class="adv-empty">Dato non disponibile per l'Italia.</p>`; return; }
    const max = Math.max(...high.map((x) => x.v));
    const up = hasUnemp ? "bad" : "good", down = hasUnemp ? "good" : "bad";
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: uLevel === "metros" ? x.r.sub : "", value: x.v, text: pct(x.v), tone: !fin(uNat) ? null : x.v > uNat * 1.03 ? up : x.v < uNat * 0.97 ? down : null, row: x.r }));
    const o = { max, onHover: (r) => link.hover(r ? rowsHighlight(lvU, [r.row]) : null), onClick: (r) => lvU.focus(r.row) };
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Il più alto</h4>`);
    barList(uHost, { ...o, rows: mk(high) });
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Il più basso</h4>`);
    barList(uHost, { ...o, rows: mk(low) });
  }
  drawU();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["mef_irpef", "omi_geopoi", "cruscotto_istat", "istat_indicatori"], [
    "Il reddito è la media per contribuente delle dichiarazioni IRPEF (MEF, anno d'imposta 2023), non il reddito delle famiglie: chi non dichiara non è contato.",
    "I valori delle case e gli affitti sono le quotazioni OMI del 1° semestre 2026 (abitazioni civili, valore centrale della forbice), in €/m², mediate sulle zone di ogni comune: sono stime dell'Agenzia delle Entrate, non prezzi di vendita.",
    "Il basso reddito è la quota di persone in famiglie sotto la soglia di reddito equivalente usata dall'ISTAT, la stessa in tutta Italia: non tiene conto del costo della vita locale.",
    ...(data.countiesOffMap ? [`${int(data.countiesOffMap)} dei comuni più piccoli sono più piccoli di un esagono: selezionarli non contorna niente sulla mappa.`] : []),
  ]));

  return {
    onMapHover(h) {
      const l = lv();
      const r = h.cell >= 0 ? l.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      affTable.setHot(r ? r.key : null);
      if (povHist && counties) {
        const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
        povHist.setHot(c ? povHist.binOf(c.v.poverty)?.i ?? null : null);
      }
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
