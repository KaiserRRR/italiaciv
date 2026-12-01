// The advisors' data model: three "levels" (states, metros, counties) of rows with typed fields, plus the links
// between rows and the hex map (row → highlight, cell → row). Built once from app.data (counties.json optional).
//
//   level = {id, label, noun, rows: [row], fields: [field], field(key), value(row, key),
//            highlight(rows, opts) → app.state.highlight, rowAtCell(cell) → row | null, focus(row), byKey: Map}
//   row   = {key, name, sub, level, ref, v: {fieldKey: value}}
//   field = {key, label, format, unit, higher_is, source, description, lens?, group, derived?}
import { fin, ratio } from "./util.js";
import { frameBox } from "./frame.js";

const COUNTY_LENS = {
  density: "density", income: "income", home_value: "home", poverty: "poverty", median_age: "age", foreign_born: "foreign_born",
  bachelors: "bachelors", broadband: "broadband", commute: "commute", homeownership: "homeownership", uninsured: "uninsured",
  forest: "forest", developed: "developed",
  // county lenses: Religion Census, CDC PLACES wellbeing (id amenities), FEMA disasters, ACS veterans
  faith: "faith", faith_tradition: "faith_tradition", amenities: "amenities", disasters: "disasters", veterans_pct: "veterans",
};
// County measures we can roll up to states and metros as population-weighted means.
const ROLLUP = ["density", "poverty", "median_age", "foreign_born", "bachelors", "broadband", "commute", "homeownership", "uninsured", "faith", "amenities"];
// Rolled-up means that only approximate the area's true value (a median, a mean of rates or of an index).
const APPROX = new Set(["median_age", "commute", "faith", "amenities"]);
// County counts summed to states and metros, with their share recomputed from the implied denominators
// (count ÷ share = the county's base population), so the area's share is exact, not a mean of county shares.
const SUMS = [["veterans", "veterans_pct"], ["armed_forces", "armed_forces_pct"]];
const LAND_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"];
export const LAND_LABEL = {
  forest: "Bosco", crop: "Coltivi", pasture: "Pascoli e foraggere", grass: "Prati e praterie", shrub: "Macchia e arbusti", wetland: "Zone umide", developed: "Costruito",
};
// Italian labels and descriptions of the counties.json columns (the file may still carry English ones).
const COUNTY_IT = {
  geoid: ["Codice ISTAT", "Codice ISTAT del comune, sei cifre (PRO_COM_T)."],
  name: ["Comune", "Nome del comune."],
  state: ["Regione", "Regione (sigla)."],
  population: ["Abitanti", "Residenti al 1° gennaio (ISTAT)."],
  land_km2: ["Superficie", "Superficie del comune dai confini ISTAT."],
  density: ["Densità", "Residenti ÷ superficie."],
  income: ["Reddito per contribuente", "Reddito complessivo dichiarato ÷ numero di contribuenti (MEF, IRPEF)."],
  median_age: ["Età mediana", "Età mediana dei residenti (ISTAT)."],
  over65: ["Over 65", "Residenti con 65 anni o più (ISTAT)."],
  foreign_born: ["Residenti stranieri", "Residenti con cittadinanza straniera (ISTAT)."],
  growth: ["Variazione dei residenti", "Residenti oggi ÷ residenti cinque anni prima − 1 (vuoto per i comuni nati da fusioni nel frattempo)."],
  forest: ["Bosco", "Quota di copertura arborea, media sugli esagoni del comune (ESA WorldCover)."],
  crop: ["Coltivi", "Quota di terreni coltivati, media sugli esagoni del comune (ESA WorldCover)."],
  developed: ["Costruito", "Quota di suolo costruito, media sugli esagoni del comune (ESA WorldCover)."],
  cbsa: ["Sistema locale del lavoro", "Codice del sistema locale del lavoro (SLL 2021) a cui appartiene il comune."],
  cell: ["Esagono", "L'esagono che contiene il centro del comune."],
  poverty: ["Basso reddito", "Persone in famiglie a basso reddito equivalente (indicatori comunali ISTAT 2023, DIS3)."],
  bachelors: ["Laureati 25-64", "Residenti di 25-64 anni con una laurea (indicatori comunali ISTAT 2023, CON7)."],
  employment_rate: ["Tasso di occupazione 25-64", "Occupati tra i residenti di 25-64 anni (indicatori comunali ISTAT 2023, DIS4)."],
  broadband: ["Copertura in fibra", "Famiglie raggiunte dalla fibra fino a casa (AGCOM)."],
  commute: ["Tempo per andare al lavoro", "Minuti medi per andare al lavoro, stimati dalle classi di durata del censimento 2011."],
  home_value: ["Valore delle case", "Quotazione media OMI delle abitazioni, €/m², 1° semestre 2026."],
  rent: ["Affitto", "Quotazione media OMI degli affitti di abitazioni, €/m² al mese, 1° semestre 2026."],
  uninsured: ["Ricoveri in un'altra regione", "Ricoveri ospedalieri fuori dalla regione di residenza (dato della provincia, BES ISTAT)."],
  amenities: ["Indice di salute", "Indice di salute della provincia (BES ISTAT; 100 = provincia media), vedi la lente Salute."],
  faith: ["Luoghi di culto", "Luoghi di culto mappati in OpenStreetMap ogni 10.000 abitanti."],
  gdp: ["PIL (stima)", "PIL della provincia ripartito per abitanti (Eurostat NUTS 3): una stima."],
  homeownership: ["Case di proprietà", "Famiglie che vivono in una casa di proprietà (censimento 2011 per comune; dato provinciale 2021 dove manca)."],
};
const UNIT_IT = {
  people: "persone", "people / km²": "abitanti / km²", "€ per taxpayer": "€ per contribuente", years: "anni", "share of residents": "quota dei residenti",
  "change over five years": "variazione in cinque anni", "share of land": "quota del territorio", "share of people": "quota delle persone",
  "share of residents 25-64": "quota dei residenti di 25-64 anni", "share of households": "quota delle famiglie", "minutes, one way": "minuti, solo andata",
  "€/m² per month": "€/m² al mese", "share of hospital stays": "quota dei ricoveri", "index (100 = average province)": "indice (100 = provincia media)",
  "per 10,000 residents": "ogni 10.000 abitanti", euro: "euro",
};
export const countyField = (f) => {
  const it = COUNTY_IT[f.key];
  return { ...f, label: it ? it[0] : f.label, description: it ? it[1] : f.description, unit: f.unit ? UNIT_IT[f.unit] || f.unit : f.unit };
};
export const LAND_COLOR = {
  forest: "#3f7a3a", crop: "#d2c457", pasture: "#93b852", grass: "#b9b06a", shrub: "#c9a874", wetland: "#4f9a86", developed: "#9a8f9e",
};
export { LAND_KEYS };

export function buildData(app) {
  const { cities = [], states = [], nation = {}, counties, resources, sources = [] } = app.data;
  const w = app.w;
  const grid = w.grid;
  const owner = w.raw.owner;
  const countyOf = w.raw.county || [];
  const n = grid.size;

  // --- cell indexes ---------------------------------------------------------------------------------------------
  const stateCells = new Map();
  const countyCells = new Map();
  for (let i = 0; i < n; i++) {
    const o = owner[i];
    if (!(o >= 0)) continue;
    if (!stateCells.has(o)) stateCells.set(o, []);
    stateCells.get(o).push(i);
    const c = countyOf[i];
    if (c >= 0) {
      if (!countyCells.has(c)) countyCells.set(c, []);
      countyCells.get(c).push(i);
    }
  }
  // cell → metro: footprints, smaller metros first so a bigger metro's majority wins; then every city's own cell.
  const cellMetro = new Map();
  for (let k = cities.length - 1; k >= 0; k--) for (const cell of cities[k].footprint || []) cellMetro.set(cell, cities[k]);
  for (const c of cities) if (c.cell != null) cellMetro.set(c.cell, c);

  const srcTitle = new Map(sources.map((s) => [s.id, s]));
  const nat = nation.nation || {};
  const vintage = nation.vintage || "ISTAT";
  const countyVintage = counties?.vintage || "ISTAT";

  // --- fields ---------------------------------------------------------------------------------------------------
  const F = (key, label, format, o = {}) => ({ key, label, format, unit: o.unit || null, higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null, group: o.group || "Economia", derived: !!o.derived });
  const econFields = (src) => [
    F("population", "Abitanti", "int", { unit: "persone", source: src, group: "Popolazione", description: `Residenti (${vintage}).`, lens: "density" }),
    F("growth", "Variazione", "signed", { unit: "variazione dei residenti", higher_is: "neutral", source: "istat_popolazione", group: "Popolazione", description: `Variazione dei residenti ${(nat.growth_years || []).join("–")} (ISTAT, residenti al 1° gennaio, confini di oggi).` }),
    F("gdp", "PIL", "money", { unit: "€ all'anno", source: "eurostat_conti", description: `${nation.gdp_vintage || "Eurostat"}: PIL a prezzi correnti, contato dove si lavora; sotto la provincia è ripartito per abitanti (stima).` }),
    F("gdp_pc", "PIL per abitante", "usd", { unit: "€ per abitante", higher_is: "good", source: "eurostat_conti", description: "PIL ÷ residenti (anno del PIL ÷ anno della popolazione)." }),
    F("median_income", "Reddito per contribuente", "usd", { unit: "€ per contribuente", higher_is: "good", source: "mef_irpef", group: "Benessere", description: "Reddito complessivo IRPEF dichiarato ÷ contribuenti (MEF, anno d'imposta 2023).", lens: "income" }),
    F("median_rent", "Affitto", "usd", { unit: "€/m² al mese, OMI 2026", source: "omi_geopoi", group: "Benessere", description: "Quotazione media OMI degli affitti di abitazioni civili, €/m² al mese (1° semestre 2026)." }),
    F("home_value", "Valore delle case", "usd", { unit: "€/m², OMI 2026", source: "omi_geopoi", group: "Benessere", description: "Quotazione media OMI delle abitazioni civili, €/m² (1° semestre 2026).", lens: "home" }),
    F("affordability", "m² per un anno di reddito", "float", { unit: "m² di casa", higher_is: "good", group: "Benessere", description: "Reddito per contribuente ÷ valore di un m² di casa: quanti metri quadrati compra un anno di reddito (case OMI 2026, redditi 2023).", derived: true }),
    F("rent_burden", "Affitto ÷ reddito", "pct", { unit: "affitto × 12 ÷ reddito", higher_is: "bad", source: src, group: "Benessere", description: "Affitto annuo ÷ reddito." }),
    F("unemployment", "Disoccupazione", "pct", { unit: "in cerca di lavoro ÷ forze di lavoro", higher_is: "bad", source: "cruscotto_istat", group: "Benessere", description: "Residenti di 25-64 anni in cerca di lavoro ÷ forze di lavoro (censimento permanente ISTAT 2024)." }),
    F("employment_rate", "Tasso di occupazione 25-64", "pct", { unit: "quota dei residenti di 25-64 anni", higher_is: "good", source: "istat_indicatori", group: "Benessere", description: "Occupati tra i residenti di 25-64 anni (indicatori comunali ISTAT 2023)." }),
    F("low_income", "Basso reddito", "pct", { unit: "quota delle persone", higher_is: "bad", source: "istat_indicatori", group: "Benessere", description: "Persone in famiglie a basso reddito equivalente (indicatori comunali ISTAT 2023)." }),
    F("over65", "Over 65", "pct", { unit: "quota dei residenti", source: "istat_popolazione", group: "Popolazione", description: "Residenti con 65 anni o più (ISTAT)." }),
    F("employed", "Occupati", "int", { unit: "occupati, dove lavorano", source: "eurostat_conti", description: `Occupati nel luogo di lavoro (${nation.gdp_vintage || "Eurostat"}); sotto la provincia ripartiti per abitanti (stima).` }),
    ...(nation.yields || []).filter((y) => y.unit !== "usd" && y.unit !== "eur").map((y) => F(`y_${y.key}`, `Occupati: ${y.label}`, "int", { unit: "occupati", source: "eurostat_conti", group: "Rese", description: y.description })),
  ];
  const rollupFields = () => counties ? [...ROLLUP.map((k) => {
    const f = counties.fields.find((x) => x.key === k);
    if (!f) return null;
    const approx = APPROX.has(k);
    const fi = countyField(f);
    return F(k, fi.label + (approx ? " ≈" : ""), f.format, {
      unit: fi.unit, higher_is: f.higher_is, source: f.source || "istat_popolazione", group: groupOf(k), lens: COUNTY_LENS[k],
      description: k === "density" ? `Residenti ÷ superficie, sommati sui comuni del sistema (${countyVintage}).`
        : `${fi.description} Media dei comuni pesata per abitanti${approx ? " (un'approssimazione: non è il dato dell'area)" : ""}.`,
      derived: true,
    });
  }), ...SUMS.flatMap(([n, p]) => {
    const fn0 = counties.fields.find((x) => x.key === n), fp0 = counties.fields.find((x) => x.key === p);
    const fn = fn0 && countyField(fn0), fp = fp0 && countyField(fp0);
    if (!fn || !fp) return [];
    return [
      F(n, fn.label, fn.format, { unit: fn.unit, source: fn.source, group: groupOf(n), description: `${fn.description} Somma sui comuni del sistema (${countyVintage}).`, derived: true }),
      F(p, fp.label, fp.format, { unit: fp.unit, source: fp.source, group: groupOf(p), lens: COUNTY_LENS[p], description: `${fp.description} Somma dei conteggi sui comuni del sistema ÷ la somma delle loro popolazioni di riferimento (${countyVintage}).`, derived: true }),
    ];
  })].filter(Boolean) : [];

  // --- roll-ups from counties -------------------------------------------------------------------------------------
  const roll = { states: new Map(), metros: new Map() };
  const cRows = [];
  if (counties) {
    const col = Object.fromEntries(counties.columns.map((k, j) => [k, j]));
    counties.rows.forEach((r, i) => cRows.push({ r, i }));
    const add = (map, key, r) => {
      if (key == null) return;
      let a = map.get(key);
      if (!a) map.set(key, (a = { pop: 0, land: 0, s: {}, wt: {}, n: {}, d: {}, dn: {}, dp: {}, zp: {} }));
      const pop = r[col.population];
      if (fin(pop)) a.pop += pop;
      if (fin(r[col.land_km2])) a.land += r[col.land_km2];
      for (const k of ROLLUP) {
        if (k === "density") continue;
        const v = r[col[k]];
        if (fin(v) && fin(pop) && pop > 0) {
          a.s[k] = (a.s[k] || 0) + v * pop;
          a.wt[k] = (a.wt[k] || 0) + pop;
        }
      }
      for (const [n, p] of SUMS) {
        if (col[n] == null) continue;
        const c = r[col[n]], s = col[p] != null ? r[col[p]] : null;
        if (!fin(c)) continue;
        a.n[n] = (a.n[n] || 0) + c;
        // A county with a zero count (share 0) has no implied base: it is estimated from its population at the
        // base-to-population ratio of the other counties (if every county is zero the share stays null, not 0).
        if (fin(s) && s > 0) {
          a.d[n] = (a.d[n] || 0) + c / s;
          a.dn[n] = (a.dn[n] || 0) + c;
          if (fin(pop)) a.dp[n] = (a.dp[n] || 0) + pop;
        } else if (c === 0 && fin(pop)) a.zp[n] = (a.zp[n] || 0) + pop;
      }
    };
    for (const { r } of cRows) {
      add(roll.states, r[col.state], r);
      add(roll.metros, r[col.cbsa], r);
    }
  }
  const rolled = (map, key) => {
    const a = map.get(key);
    const out = {};
    if (!a) return out;
    out.density = a.land > 0 ? a.pop / a.land : null;
    out.land_km2 = a.land || null;
    for (const k of ROLLUP) if (k !== "density") out[k] = a.wt[k] ? a.s[k] / a.wt[k] : null;
    for (const [n, p] of SUMS) {
      out[n] = a.n[n] ?? null;
      const zeroBase = a.zp[n] && a.dp[n] ? (a.zp[n] * a.d[n]) / a.dp[n] : 0;
      out[p] = a.d[n] > 0 ? a.dn[n] / (a.d[n] + zeroBase) : null;
    }
    return out;
  };

  const econValues = (o) => ({
    population: o.population ?? null,
    growth: o.growth ?? null,
    gdp: o.gdp ?? o.yields?.gold ?? null,
    gdp_pc: ratio(o.gdp ?? o.yields?.gold, o.population),
    median_income: o.median_income ?? null,
    median_rent: o.median_rent ?? null,
    home_value: o.home_value ?? null,
    affordability: ratio(o.median_income, o.home_value),
    rent_burden: o.rent_burden ?? null,
    unemployment: o.unemployment ?? null,
    employed: o.employed ?? null,
    employment_rate: o.employment_rate ?? null,
    low_income: o.low_income ?? null,
    over65: o.over65 ?? null,
    ...Object.fromEntries((nation.yields || []).filter((y) => y.unit !== "usd" && y.unit !== "eur").map((y) => [`y_${y.key}`, o.yields?.[y.key] ?? null])),
  });

  // --- resources by place ---------------------------------------------------------------------------------------
  const items = resources?.items || [];
  const typeById = new Map((resources?.types || []).map((t) => [t.id, t]));
  const mwByMetro = new Map();
  items.forEach((it) => {
    if (typeById.get(it.type)?.unit !== "MW" || !fin(it.value) || !it.cbsa) return;
    mwByMetro.set(it.cbsa, (mwByMetro.get(it.cbsa) || 0) + it.value);
  });

  // Mapped MW per region from resources.json's summary when states.json has no energy block (Italian edition).
  const stateMW = (abbr) => {
    const sum = resources?.summary?.states?.[abbr];
    if (!sum) return null;
    let t = 0, any = false;
    for (const [id, x] of Object.entries(sum)) if (typeById.get(id)?.unit === "MW" && fin(x?.value)) { t += x.value; any = true; }
    return any ? t : null;
  };
  // --- states ---------------------------------------------------------------------------------------------------
  const stateRows = (Array.isArray(states) ? states : []).map((s, idx) => ({
    key: s.abbr, name: s.name, sub: s.abbr, level: "states", ref: idx,
    v: {
      name: s.name, abbr: s.abbr, ...econValues(s), ...rolled(roll.states, s.abbr),
      ...Object.fromEntries(LAND_KEYS.map((k) => [`land_${k}`, s.land?.[k] ?? null])),
      energy_mw: s.energy ? s.energy.total : stateMW(s.abbr),
    },
  }));
  const landFields = LAND_KEYS.map((k) => F(`land_${k}`, LAND_LABEL[k], "pct", { unit: "quota del territorio", source: "worldcover", group: "Territorio", description: `Quota del territorio: ${LAND_LABEL[k].toLowerCase()} (ESA WorldCover, media sugli esagoni dell'area).`, lens: k === "forest" ? "forest" : k === "developed" ? "developed" : null }));
  const energyField = F("energy_mw", "Potenza sulla mappa", "mw", { unit: "MW degli impianti mappati", source: "", group: "Energia", description: "Potenza degli impianti disegnati come risorse (ogni tipo sopra la sua soglia di taglia): non è tutta la potenza installata." });
  const states_ = makeLevel({
    id: "states", label: "Regioni", noun: "regione",
    rows: stateRows,
    fields: [F("name", "Regione", "text", { group: "Nome" }), ...econFields("istat_popolazione"), ...rollupFields(), F("land_km2", "Superficie", "km2", { unit: "km²", source: "istat_confini", group: "Territorio", derived: true }), ...landFields, energyField],
    highlight: (rows) => ({ states: new Set(rows.map((r) => r.ref)) }),
    rowAtCell: (cell, byKey) => (owner[cell] >= 0 ? stateRows[owner[cell]] || null : null),
    focus: (row) => app.selectState(row.ref, { fly: true }),
    cellsOf: (row) => stateCells.get(row.ref) || [],
  });

  // --- metros ---------------------------------------------------------------------------------------------------
  const metroRows = cities.map((c) => ({
    key: c.id, name: c.name, sub: (c.states || []).join("–"), level: "metros", ref: c,
    v: {
      name: c.name, states: (c.states || []).join("–"), kind: c.metro === false ? "Piccola" : "Grande",
      ...econValues(c), ...rolled(roll.metros, c.id), energy_mw: items.length ? mwByMetro.get(c.id) ?? 0 : null,
    },
  }));
  const metroByCity = new Map(metroRows.map((r) => [r.ref, r]));
  const metros = makeLevel({
    id: "metros", label: "Città", noun: "città",
    rows: metroRows,
    fields: [F("name", "Città", "text", { group: "Nome", description: "Sistema locale del lavoro ISTAT 2021, col nome del comune che lo guida." }), F("states", "Regioni", "text", { group: "Nome" }), F("kind", "Taglia", "text", { group: "Nome", description: "Grande: sistema locale del lavoro con almeno 100.000 abitanti; piccola: sotto." }), ...econFields("istat_popolazione"), ...rollupFields(), F("land_km2", "Superficie", "km2", { unit: "km²", source: "istat_confini", group: "Territorio", derived: true }), energyField],
    highlight: (rows, o = {}) => {
      const cells = new Set();
      for (const r of rows) for (const c of r.ref.footprint || [r.ref.cell]) cells.add(c);
      return { cells, cities: rows.length <= (o.ringMax ?? 30) ? new Set(rows.map((r) => r.key)) : undefined };
    },
    rowAtCell: (cell) => { const c = cellMetro.get(cell); return c ? metroByCity.get(c) : null; },
    focus: (row) => app.selectCity(row.ref, { fly: true }),
    cellsOf: (row) => row.ref.footprint || [row.ref.cell],
  });

  // --- counties ---------------------------------------------------------------------------------------------------
  let counties_ = null;
  if (counties) {
    const cols = counties.columns;
    const cityName = new Map(cities.map((c) => [c.id, c.name]));
    // counties.json carries the faith_tradition category id; tables and filters read better with its name.
    const tradName = new Map((app.lensById?.get("faith_tradition")?.categories || []).map((c) => [c.id, c.name]));
    const countyRows = cRows.map(({ r, i }) => {
      const v = {};
      cols.forEach((k, j) => (v[k] = r[j]));
      v.metro = v.cbsa ? cityName.get(v.cbsa) || null : null;
      if (v.faith_tradition != null) v.faith_tradition = tradName.get(v.faith_tradition) || v.faith_tradition;
      return { key: v.geoid, name: shortCounty(v.name), full: v.name, sub: v.state, level: "counties", ref: i, v };
    });
    // counties.json rows follow world.json counties; map by geoid anyway in case they ever diverge.
    const worldIdx = new Map((w.raw.counties || []).map((c, k) => [c.geoid, k]));
    for (const row of countyRows) row.ref = worldIdx.get(row.key) ?? row.ref;
    const rowByWorld = new Map(countyRows.map((r) => [r.ref, r]));
    // Counties smaller than a hex own no cell: counties.json `cell` (the hex nearest the county's centre) stands in.
    const cellsOfRow = (r) => countyCells.get(r.ref) || (Number.isInteger(r.v.cell) ? [r.v.cell] : []);
    const fields = counties.fields.filter((f) => f.key !== "cbsa" && f.key !== "geoid" && f.key !== "cell").map((f) => ({
      ...((fi) => F(f.key, fi.label, f.format, { unit: fi.unit, higher_is: f.higher_is, source: f.source, description: fi.description, lens: COUNTY_LENS[f.key], group: groupOf(f.key) }))(countyField(f)),
    }));
    fields.splice(2, 0, F("metro", "Città", "text", { group: "Nome", description: "La città (sistema locale del lavoro ISTAT 2021) a cui appartiene il comune." }));
    counties_ = makeLevel({
      id: "counties", label: "Comuni", noun: "comune",
      rows: countyRows, fields,
      highlight: (rows) => {
        const cells = new Set();
        for (const r of rows) for (const c of cellsOfRow(r)) cells.add(c);
        return { cells };
      },
      rowAtCell: (cell) => (countyOf[cell] >= 0 ? rowByWorld.get(countyOf[cell]) || null : null),
      focus: (row) => {
        let cells = cellsOfRow(row);
        // A county smaller than a hex owns no cell: frame its metro instead, or open its state.
        if (!cells.length && row.v.cbsa) cells = cities.find((c) => c.id === row.v.cbsa)?.footprint || [];
        if (!cells.length) return app.selectState(row.v.state, { fly: true });
        let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        for (const c of cells) {
          const x = grid.cx(c), y = grid.cy(c);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        const R = grid.R * 6;
        frameBox(app, { x0: x0 - R, y0: y0 - R, x1: x1 + R, y1: y1 + R }, { pad: 24, maxScale: 2.4 });
      },
      cellsOf: (row) => cellsOfRow(row),
    });
  }

  const countiesOffMap = counties_ ? counties_.rows.filter((r) => !counties_.cellsOf(r).length).length : 0; // no hex, not even a stand-in
  return {
    app, nation, nat, vintage, countyVintage, countiesOffMap,
    levels: { states: states_, metros, counties: counties_ },
    stateCells, countyCells, cellMetro, metroByCity,
    items, typeById,
    source: (id) => srcTitle.get(id) || null,
  };
}

/** Short names for tables and chart labels (US county suffixes; Italian comune names pass through unchanged). */
export function shortCounty(name) {
  return String(name || "").replace(/ County$/, " Co.").replace(/ Parish$/, " Par.");
}

function groupOf(k) {
  if (["population", "density", "median_age", "foreign_born", "growth", "over65"].includes(k)) return "Popolazione";
  if (["income", "home_value", "rent", "poverty", "homeownership", "employment_rate"].includes(k)) return "Benessere";
  if (["bachelors", "broadband"].includes(k)) return "Conoscenza";
  if (["commute"].includes(k)) return "Vita quotidiana";
  if (["forest", "crop", "pasture", "developed", "land_km2"].includes(k)) return "Territorio";
  if (["name", "state", "metro"].includes(k)) return "Nome";
  if (["faith", "faith_tradition"].includes(k)) return "Fede";
  if (["amenities", "mhlth", "loneliness", "uninsured"].includes(k)) return "Salute";
  if (["disasters"].includes(k)) return "Rischi";
  if (["veterans", "veterans_pct", "armed_forces", "armed_forces_pct"].includes(k)) return "Difesa";
  if (["gdp"].includes(k)) return "Economia";
  return "Altro";
}

function makeLevel(def) {
  // A number column with no value in any row (e.g. unemployment, which Italy does not publish here) is left out.
  def.fields = def.fields.filter((f) => f.format === "text" || def.rows.some((r) => r.v[f.key] != null));
  // The comuni's "poverty" rolled up to an area repeats the area's own "low_income" (the same ISTAT indicator): one
  // column, the area's own value, with the lens of the other. Row values keep both keys.
  const low = def.fields.find((f) => f.key === "low_income"), pov = def.fields.find((f) => f.key === "poverty");
  if (low && pov) {
    low.lens ??= pov.lens;
    def.fields = def.fields.filter((f) => f !== pov);
  }
  const fieldByKey = new Map(def.fields.map((f) => [f.key, f]));
  const byKey = new Map(def.rows.map((r) => [r.key, r]));
  return {
    ...def,
    byKey,
    field: (k) => fieldByKey.get(k) || null,
    value: (row, k) => row.v[k] ?? null,
    numericFields: () => def.fields.filter((f) => f.format !== "text"),
    /** Add fields after the fact (optional files that load on demand); a key already present is skipped. */
    addFields(list) {
      for (const f of list) {
        if (fieldByKey.has(f.key)) continue;
        def.fields.push(f);
        fieldByKey.set(f.key, f);
      }
    },
  };
}

// --- fields from files that load on demand ------------------------------------------------------------------------
// extendData(data, names) loads the named files (military, districts, citizens) through app.loadData and adds their
// columns to the levels once per data model. Missing files (null) add nothing. Returns the loaded files by name.
const F4 = (key, label, format, o = {}) => ({ key, label, format, unit: o.unit || null, higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null, group: o.group || "Altro", derived: !!o.derived });

export async function extendData(data, names) {
  const app = data.app;
  const files = Object.fromEntries(await Promise.all(names.map(async (n) => [n, await app.loadData(n).catch(() => null)])));
  data.extended ??= new Set();
  for (const n of names) {
    if (data.extended.has(n) || !files[n]) continue;
    data.extended.add(n);
    try {
      if (n === "military") extendMilitary(data, files[n]);
      if (n === "districts") extendDistricts(data, files[n]);
      if (n === "citizens") extendCitizens(data, files[n]);
    } catch (err) {
      console.error(`consiglieri: impossibile aggiungere le colonne di ${n}`, err);
    }
  }
  return files;
}

function extendMilitary(data, mil) {
  const { states, metros } = data.levels;
  const v = mil.vintage || {};
  const instBy = (k) => {
    const m = new Map();
    for (const it of mil.installations || []) if (it[k]) m.set(it[k], (m.get(it[k]) || 0) + 1);
    return m;
  };
  const byState = instBy("state"), byMetro = instBy("cbsa");
  const src = { personnel: "", spending: "" };
  const vs = (k) => (typeof v[k] === "string" ? v[k] : mil.vintage && typeof mil.vintage === "string" ? mil.vintage : "");
  const paren = (t) => (t ? ` (${t})` : "");
  states.addFields([
    F4("mil_active", "Militari in servizio", "int", { unit: "persone, per regione di servizio", source: src.personnel, group: "Difesa", description: `Militari in servizio attivo per regione${paren(vs("personnel"))}.` }),
    F4("mil_guard_reserve", "Riservisti", "int", { unit: "persone", source: src.personnel, group: "Difesa", description: `Riservisti per regione${paren(vs("personnel"))}.` }),
    F4("mil_civilian", "Civili della Difesa", "int", { unit: "persone", source: src.personnel, group: "Difesa", description: `Dipendenti civili della Difesa per regione${paren(vs("personnel"))}.` }),
    F4("def_spending", "Spesa per la difesa", "money", { unit: "€ all'anno", source: src.spending, group: "Difesa", description: `Contratti, contributi e stipendi della Difesa nella regione${paren(vs("spending"))}.` }),
    F4("def_per_resident", "Spesa per la difesa per abitante", "usd", { unit: "€ per abitante", source: src.spending, group: "Difesa", description: `Spesa per la difesa ÷ residenti${paren(vs("spending"))}.` }),
    F4("def_pct_gdp", "Spesa per la difesa sul PIL", "pct", { unit: "del PIL della regione", source: src.spending, group: "Difesa", description: `Spesa per la difesa ÷ PIL della regione${paren(vs("spending"))}.` }),
    F4("installations", "Installazioni", "int", { unit: "siti", source: "", group: "Difesa", description: `Installazioni militari nella regione${paren(vs("installations"))}. Le dimensioni non sono confrontabili: un sito può essere un ufficio o un poligono.` }),
  ]);
  for (const r of states.rows) {
    const s = mil.states?.[r.key];
    const p = s?.personnel, sp = s?.spending;
    Object.assign(r.v, {
      mil_active: p?.active?.total ?? null, mil_guard_reserve: p?.guard_reserve?.total ?? null, mil_civilian: p?.civilian?.total ?? null,
      def_spending: sp?.total ?? null, def_per_resident: sp?.per_resident ?? null, def_pct_gdp: sp?.pct_gdp ?? null,
      installations: s ? byState.get(r.key) || 0 : null,
    });
  }
  metros.addFields([
    F4("encampment", "Presidio", "text", { source: "", group: "Difesa", description: `Fortezza o presidio quando la città supera la regola dell'accampamento; vuoto altrimenti. ${typeof (mil.rules?.encampment || mil.rule) === "string" ? mil.rules?.encampment || mil.rule : ""}` }),
    F4("installations", "Installazioni", "int", { unit: "siti", source: "", group: "Difesa", description: `Installazioni militari che cadono nei comuni della città${paren(vs("installations"))}. Le dimensioni non sono confrontabili.` }),
  ]);
  for (const r of metros.rows) {
    const c = mil.cities?.[r.key];
    r.v.encampment = c ? (c.tier === "fortress" ? "Fortezza" : "Presidio") + (c.naval ? " (navale)" : "") : null;
    r.v.installations = byMetro.get(r.key) || 0;
  }
}

// Italian names of the district catalog (districts.json may still carry the English ones).
const DISTRICT_IT = {
  campus: "Campus universitario", commercial_hub: "Centro finanziario", industrial_zone: "Zona industriale", harbor: "Porto",
  theater_square: "Piazza dei teatri", entertainment_complex: "Distretto del divertimento", aerodrome: "Aeroporto",
  government_plaza: "Piazza del governo", encampment: "Accampamento", aqueduct: "Acquedotto e diga",
};
const DISTRICT_RULE_IT = "I distretti si basano su prove pubblicate, non sui posti di lavoro (i dati ISTAT per settore e sistema locale non erano leggibili): porto = un porto merci, aeroporto = almeno 1 milione di passeggeri, campus = iscritti pari ad almeno il 5% dei residenti o tra le 20 università con più fondi UE, governo = capoluogo di regione o Roma, accampamento = città con installazioni militari, teatri = siti statali con almeno 500.000 visitatori, acquedotto = idroelettrico di almeno 200 MW o invasi di almeno 50 milioni di m³; industria, turismo e servizi = gruppo di specializzazione ISTAT del sistema locale.";
const looksEnglish = (s) => typeof s === "string" && /\b(the|of|and|is|are|when)\b/.test(s);

function extendDistricts(data, d) {
  const { metros, counties } = data.levels;
  const cat = new Map((d.catalog || []).map((c) => [c.id, { ...c, name: DISTRICT_IT[c.id] || c.name }]));
  const vint = typeof d.vintage === "string" && d.vintage ? d.vintage : "ISTAT";
  const lb = (x) => (x?.lower_bound ? " (almeno)" : "");
  const ruleText = typeof d.rule?.text === "string" && !looksEnglish(d.rule.text) ? d.rule.text : DISTRICT_RULE_IT;
  const cities = Object.values(d.cities || {});
  const any = (f) => cities.some((c) => f(c) != null && (typeof f(c) !== "number" || Number.isFinite(f(c))));
  metros.addFields([
    F4("city_type", "Tipo di città", "text", { source: "istat_sll", group: "Distretti", description: `Il distintivo della città: prende il nome dal distretto più forte (${vint}). Vuoto: nessun distretto supera la regola.` }),
    F4("districts", "Distretti", "text", { source: "istat_sll", group: "Distretti", description: `I distretti per cui la città si qualifica, dal più forte. ${ruleText}` }),
    F4("n_districts", "Numero di distretti", "int", { source: "istat_sll", group: "Distretti", description: "Quanti distretti superano la regola (fino a 5)." }),
    ...(any((c) => c.group_name) ? [F4("istat_group", "Gruppo ISTAT", "text", { source: "istat_sll", group: "Distretti", description: "Il gruppo di specializzazione produttiva del sistema locale del lavoro (ISTAT 2021)." })] : []),
    F4("district_evidence", "Prova del distretto più forte", "text", { source: "istat_sll", group: "Distretti", description: "Il dato pubblicato che qualifica il distretto più forte (un porto, un aeroporto, un ateneo, un gruppo ISTAT...)." }),
    ...(any((c) => c.emp) ? [F4("qcew_jobs", "Occupati (distretti)", "int", { unit: "occupati, dove lavorano", source: "istat_sll", group: "Distretti", description: `Occupati nel luogo di lavoro, sommati sui comuni del sistema (${vint}).` })] : []),
    ...(any((c) => c.avg_pay) ? [F4("qcew_pay", "Retribuzione media", "usd", { unit: "€ per occupato all'anno", source: "istat_sll", group: "Distretti", description: `Retribuzione media annua per occupato (${vint}).` })] : []),
    ...(any((c) => c.top?.[0]?.lq) ? [
      F4("top_industry", "Settore più specializzato", "text", { source: "istat_sll", group: "Distretti", description: "Il settore con il quoziente di localizzazione più alto (e almeno 1.000 occupati)." }),
      F4("top_lq", "Il suo quoziente di localizzazione", "lq", { unit: "× la quota nazionale di occupati", source: "istat_sll", group: "Distretti", description: "La quota degli occupati della città nel settore ÷ la sua quota in Italia." }),
    ] : []),
  ]);
  for (const r of metros.rows) {
    const c = d.cities?.[r.key];
    const top = c?.top?.[0];
    const first = c?.districts?.[0];
    Object.assign(r.v, {
      city_type: c?.badge?.label ?? null,
      districts: c ? (c.districts || []).map((x) => cat.get(x.id)?.name || x.id).join(", ") || null : null,
      n_districts: c ? (c.districts || []).length : null,
      istat_group: c?.group_name ?? null,
      district_evidence: typeof first?.evidence === "string" ? first.evidence : null,
      qcew_jobs: c?.emp ?? null, qcew_pay: c?.avg_pay ?? null,
      top_industry: top ? `${d.industries?.[top.naics]?.title || top.naics}${lb(top)}` : null,
      top_lq: top?.lq ?? null,
    });
  }
  if (counties && d.counties && Object.keys(d.counties).length) {
    counties.addFields([
      F4("districts", "Distretti", "text", { source: "istat_sll", group: "Distretti", description: `I distretti per cui il comune si qualifica, dal più forte (${vint}).` }),
    ]);
    for (const r of counties.rows) {
      const c = d.counties[r.key];
      r.v.districts = c ? (c.districts || []).map((x) => cat.get(x[0])?.name || x[0]).join(", ") || null : null;
    }
  }
}

// Citizens: a few telling shares of each row of citizens.json (the City View draws the whole mix as person icons).
// Only the categories citizens.json actually has become columns (Italy has fewer rows and different ones).
const CZ = [
  ["workforce", "executive", "Dirigenti e imprenditori"], ["workforce", "engineer", "Professioni intellettuali e scientifiche"], ["workforce", "scholar", "Professioni tecniche"],
  ["workforce", "clerk", "Impiegati"], ["workforce", "service", "Commercio e servizi"], ["workforce", "farmer", "Agricoltori e pescatori"],
  ["workforce", "builder", "Artigiani e operai specializzati"], ["workforce", "maker", "Conduttori di impianti e conducenti"], ["workforce", "laborer", "Professioni non qualificate"],
  ["workforce", "healer", "Professioni sanitarie"],
  ["age", "child", "Sotto i 18"], ["age", "young", "Giovani adulti (18-34)"], ["age", "elder", "Anziani (65+)"],
  ["commute", "drove_alone", "In auto, alla guida"], ["commute", "transit", "Mezzi pubblici"], ["commute", "walk", "A piedi"], ["commute", "home", "Da casa"],
  ["education", "less_than_hs", "Al massimo licenza media"], ["education", "graduate", "Titoli post-laurea"],
  ["nativity", "born_in_state", "Nati in Italia"], ["nativity", "foreign_born", "Nati all'estero"],
];
function extendCitizens(data, cz) {
  const { metros } = data.levels;
  const vint = typeof cz.vintage === "string" && cz.vintage ? cz.vintage : "ISTAT";
  const label = new Map(Object.entries(cz.groups || {}).flatMap(([row, list]) => list.map((g) => [`${row}.${g.key}`, g.label])));
  const cz_ = CZ.filter(([row, key]) => label.has(`${row}.${key}`));
  const rowDesc = cz.rows || {};
  const grp = { workforce: "Cittadini: lavoro", age: "Cittadini: età", commute: "Cittadini: spostamenti", education: "Cittadini: istruzione", nativity: "Cittadini: origine" };
  const lc = (t) => t.charAt(0).toLowerCase() + t.slice(1);
  const hasMedian = Object.values(cz.cities || {}).some((c) => Number.isFinite(c?.age?.median));
  const hasDegree = Object.values(cz.cities || {}).some((c) => Number.isFinite(c?.education?.bachelors_plus));
  metros.addFields([
    ...cz_.map(([row, key, lbl]) => F4(`cz_${key}`, lbl, "pct", {
      unit: `quota: ${lc(rowDesc[row] || row)}`, source: "istat_popolazione", group: grp[row],
      description: `${label.get(`${row}.${key}`) || lbl}: quota sul totale della riga «${lc(rowDesc[row] || row)}» (${vint}).${row === "commute" ? " Quote dei pendolari, non di tutti i residenti." : ""}`,
    })),
    ...(hasMedian ? [F4("cz_median_age", "Età mediana", "years", { unit: "anni", source: "istat_popolazione", group: grp.age, description: `Età mediana dei residenti della città (${vint}): il dato dell'area, non la media dei comuni.` })] : []),
    ...(hasDegree ? [F4("cz_degree", "Laurea o più (25-64)", "pct", { unit: "dei residenti di 25-64 anni", source: "istat_indicatori", group: grp.education, description: `Residenti di 25-64 anni con laurea o titolo superiore (${vint}).` })] : []),
    F4("cz_specialist", "Cittadino che spicca di più", "text", { source: "istat_popolazione", group: "Cittadini", description: `La categoria più sovrarappresentata rispetto alla quota nazionale (almeno 1,5 volte). ${typeof cz.rule?.text === "string" ? cz.rule.text : ""}` }),
  ]);
  for (const r of metros.rows) {
    const c = cz.cities?.[r.key];
    for (const [row, key] of cz_) r.v[`cz_${key}`] = c?.[row]?.shares?.[key] ?? null;
    if (hasMedian) r.v.cz_median_age = c?.age?.median ?? null;
    if (hasDegree) r.v.cz_degree = c?.education?.bachelors_plus ?? null;
    const sp = (c?.specialists || []).find((s) => s.ratio >= 1);
    r.v.cz_specialist = sp ? `${label.get(`${sp.row}.${sp.key}`) || sp.key} ×${sp.ratio.toFixed(1).replace(".", ",")}${c.reliable === false ? " (stima grezza)" : ""}` : null;
  }
}

/** The highlight for a set of rows of one level, with defaults (gold outline, other land dimmed when asked). */
export function rowsHighlight(level, rows, opts = {}) {
  if (!level || !rows || !rows.length) return null;
  const one = rows.length === 1 ? rows[0] : null;
  const label = opts.label ?? (one ? (one.level === "states" ? one.name : `${one.full || one.name}${one.sub ? `, ${one.sub}` : ""}`) : "");
  return { ...level.highlight(rows, opts), dimOthers: !!opts.dim, color: opts.color, label };
}
