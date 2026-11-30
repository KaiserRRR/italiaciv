import { resourceUnit } from "../../format.js";
// City View data model: everything the city screen and its map layer show, derived from cities.json,
// nation.json, lenses.json, world.json and resources.json. Pure functions over app.data / app.w (no DOM).

// Industry → short label, district colour (the medallion behind its icon) and icon id (icons.js i-<key>).
export const INDUSTRY = {
  agriculture: { short: "Agricoltura", color: "#4f7a2a" },
  mining: { short: "Estrazione", color: "#6a5038" },
  construction: { short: "Costruzioni", color: "#8a5426" },
  manufacturing: { short: "Manifattura", color: "#9a5a22" },
  wholesale: { short: "Ingrosso", color: "#7a6420" },
  retail: { short: "Commercio e turismo", color: "#8a6a1e" },
  transportation: { short: "Logistica", color: "#3d5f73" },
  utilities: { short: "Energia e acqua", color: "#2a5f86" },
  information: { short: "Informazione", color: "#25557e" },
  finance: { short: "Finanza", color: "#7a6420" },
  real_estate: { short: "Immobiliare", color: "#6b4a2f" },
  professional: { short: "Professioni e servizi", color: "#2b4f8a" },
  management: { short: "Direzione d'impresa", color: "#4a4a7a" },
  admin: { short: "Servizi di supporto", color: "#4b5a68" },
  education: { short: "Istruzione", color: "#2a3f7a" },
  health: { short: "Sanità", color: "#7a2f2f" },
  arts: { short: "Arte e svago", color: "#5b3a7e" },
  accommodation: { short: "Ospitalità", color: "#6e3a5e" },
  other: { short: "Altri servizi", color: "#4b4b4b" },
  public_admin: { short: "Settore pubblico", color: "#3a5a4a" },
  government: { short: "Settore pubblico", color: "#3a5a4a" },
};
export const industryIcon = (k) => `i-${k === "government" ? "public_admin" : k}`;

// Land-use groups shown as a hex's "tile yield" (world.json pct keys → group). Cover ids give the map colour.
export const LAND = [
  { key: "built", label: "Costruito", icon: "l-developed", cover: 9, keys: ["developed"] },
  { key: "farm", label: "Coltivi", icon: "l-farmland", cover: 7, keys: ["crop", "pasture"] },
  { key: "forest", label: "Bosco", icon: "l-forest", cover: 3, keys: ["forest"] },
  { key: "open", label: "Terreno aperto", icon: null, cover: 4, keys: ["grass", "shrub", "wetland"] },
];

const sum = (o) => Object.values(o || {}).reduce((a, v) => a + (Number.isFinite(v) ? v : 0), 0);
// km² of one hex: world.json map_unit_km is the real km of one map unit (0.2 in the Italian edition)
const HEX_AREA = (R, unit = 1) => (3 * Math.sqrt(3) / 2) * (R * unit) ** 2;

/** Industries by jobs (occupati per settore) with location quotients vs the nation. */
export function jobIndustries(city, nation) {
  const n = nation.nation;
  const total = city.employed || sum(city.jobs) || 1;
  const nTotal = n.employed || sum(n.jobs) || 1;
  return Object.entries(city.jobs || {})
    .filter(([, v]) => Number.isFinite(v) && v > 0)
    .map(([key, jobs]) => {
      const share = jobs / total;
      const natShare = (n.jobs?.[key] || 0) / nTotal;
      return {
        key, jobs, share, natShare, lq: natShare > 0 ? share / natShare : null,
        label: nation.industries?.[key] || key, short: INDUSTRY[key]?.short || key,
        color: INDUSTRY[key]?.color || "#3a4a5e", icon: industryIcon(key),
      };
    })
    .sort((a, b) => b.jobs - a.jobs);
}

/** GDP by industry (BEA CAGDP2) with shares and location quotients vs U.S. GDP shares. */
export function gdpIndustries(city, nation) {
  const g = city.gdp_by_industry;
  const ng = nation.nation.gdp_by_industry || {};
  if (!g) return [];
  // Shares of the metro's whole GDP (not of the disclosed industries only), so a withheld sector cannot inflate
  // the others.
  const total = Number.isFinite(city.gdp) && city.gdp > 0 ? city.gdp : sum(g) || 1;
  const nTotal = Number.isFinite(nation.nation.gdp) && nation.nation.gdp > 0 ? nation.nation.gdp : sum(ng) || 1;
  const est = new Set(city.gdp_estimated || []);
  const rows = Object.entries(g)
    .filter(([, v]) => Number.isFinite(v) && v > 0)
    .map(([key, value]) => {
      const share = value / total, natShare = (ng[key] || 0) / nTotal;
      return {
        key, value, share, natShare, lq: natShare > 0 ? share / natShare : null, estimated: est.has(key),
        label: key === "government" ? "Settore pubblico" : nation.industries?.[key] || key,
        short: INDUSTRY[key]?.short || key, color: INDUSTRY[key]?.color || "#3a4a5e", icon: industryIcon(key),
      };
    })
    .sort((a, b) => b.value - a.value);
  // What BEA still withholds after recovery, as its own grey row.
  const und = Number.isFinite(city.gdp_undisclosed) ? city.gdp_undisclosed
    : Object.values(g).some((v) => v == null) && Number.isFinite(city.gdp) ? Math.max(0, city.gdp - sum(g)) : 0;
  if (und > 0) {
    const missing = Object.entries(g).filter(([, v]) => v == null).map(([k]) => k);
    rows.push({
      key: "undisclosed", value: und, share: und / total, natShare: 0, lq: null, undisclosed: true, missing,
      label: "PIL non attribuito a un settore", short: "Non attribuito", color: "#4a5260", icon: "lock",
    });
  }
  return rows;
}

function landOf(w, cell) {
  if (!w.pct) return null;
  let best = null, tot = 0;
  for (const g of LAND) {
    const v = g.keys.reduce((a, k) => a + (w.pct[k]?.[cell] || 0), 0);
    tot += v;
    if (!best || v > best.share) best = { ...g, share: v };
  }
  if (!best || tot <= 0) return null;
  return { ...best, share: best.share / 100 };
}

/**
 * Everything the City View shows for one city.
 * Per footprint hex: estimated residents (lens "density" value × hex area: an estimate, not a count) and the
 * dominant land-use group with its share of the hex's land.
 */
export function buildModel(app, city) {
  const { w } = app;
  const { nation, cities, resources, lenses } = app.data;
  const grid = w.grid;
  const N = cities.length;
  const owner = w.raw.owner;
  const stateIdx = city.cell != null ? owner[city.cell] : -1;
  const stateRGB = w.stateColor[stateIdx] || [201, 164, 92];

  const footprint = (Array.isArray(city.footprint) && city.footprint.length ? city.footprint : [city.cell])
    .filter((c) => c != null && c >= 0);
  const mask = new Set(footprint);

  // Resource sites of the metro (resources.json items tagged with this cbsa), biggest first per type.
  const items = resources?.items || [];
  const typeById = new Map((resources?.types || []).map((t) => [t.id, t]));
  const sites = [];
  items.forEach((it, index) => {
    if (it.cbsa === city.id) sites.push({ item: it, index, type: typeById.get(it.type) || null });
  });
  const catRank = { energy: 0, mineral: 1, agri: 2 };
  sites.sort((a, b) => (catRank[a.type?.category] ?? 3) - (catRank[b.type?.category] ?? 3)
    || (b.item.value ?? 0) - (a.item.value ?? 0));
  const siteCells = new Map(); // cell -> [site]
  for (const s of sites) {
    if (s.item.cell == null) continue;
    if (!siteCells.has(s.item.cell)) siteCells.set(s.item.cell, []);
    siteCells.get(s.item.cell).push(s);
  }

  // Per-hex tile yields.
  const density = lenses?.lenses?.find((l) => l.id === "density");
  const area = HEX_AREA(grid.R, w.raw.map_unit_km ?? 1);
  const tiles = footprint.map((cell) => {
    const d = density?.values?.[cell];
    return {
      cell, x: grid.cx(cell), y: grid.cy(cell),
      residents: Number.isFinite(d) ? d * area : null,
      land: landOf(w, cell),
      isCity: cell === city.cell,
    };
  });

  // Industries (ACS) and GDP by industry (BEA). The map's districts are the real ones from districts.json (BLS
  // QCEW), placed by placeDistricts() once that file arrives; until then there are none.
  const inds = jobIndustries(city, nation);
  const gdpInds = gdpIndustries(city, nation);
  // District plaques go on footprint hexes near the centre that have no resource site and no other city; the rest
  // (small metros) sit in a row inside the city's own hex.
  const cx = grid.cx(city.cell), cy = grid.cy(city.cell);
  // The city's banner stands over the hexes just north of it, so those come after the other near hexes.
  const R = grid.R;
  const cost = (c) => {
    const dx = grid.cx(c) - cx, dy = grid.cy(c) - cy;
    return Math.hypot(dx, dy) + (dy < -0.5 * R && dy > -3.2 * R && Math.abs(dx) < 3 * R ? 3 * R : 0);
  };
  const free = footprint
    .filter((c) => c !== city.cell && !siteCells.has(c) && !w.cityByCell.has(c))
    .sort((a, b) => cost(a) - cost(b) || a - b);

  // Bounding box of the footprint (km).
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const c of footprint) {
    const x = grid.cx(c), y = grid.cy(c);
    x0 = Math.min(x0, x - grid.R); x1 = Math.max(x1, x + grid.R);
    y0 = Math.min(y0, y - grid.R); y1 = Math.max(y1, y + grid.R);
  }

  const peers = (city.peers || []).map((id) => app.cityById.get(id)).filter(Boolean);
  const states = (city.states || []).map((abbr) => {
    const i = w.raw.states.findIndex((s) => s.abbr === abbr);
    return { abbr, index: i, name: i >= 0 ? (app.data.states?.[i]?.name || w.raw.states[i].name) : abbr };
  });
  const residentsSum = tiles.reduce((a, t) => a + (t.residents || 0), 0);

  return {
    city, N, nation, stateIdx, grid, hexArea: area, stateRGB, states, footprint, mask, tiles, residentsSum,
    // the map layer's sites (ports, airports, bases, wonders), read when the districts are placed: their files may
    // arrive after the model is built
    mapArt: () => app.mapArt?.model || null,
    sites, siteCells, inds, gdpInds, free, districts: [], placed: [], inCity: [],
    bbox: Number.isFinite(x0) ? { x0, y0, x1, y1 } : null,
    peers,
  };
}

/**
 * Put the metro's districts on the map. A district tied to a real place (districts.json `at`, map km: the port, the
 * airport, the main base, the museum, the university, the dam) stands on that place: on the glyph the map layer
 * already draws for it (ext/layers/model.js, which keeps glyphs off the city tile and leans ports toward the water),
 * else on the point itself. Only districts with no place (the ISTAT speciality, the regional capital) take the free
 * footprint hexes nearest the centre, at schematic positions; the rest go in a row inside the city's own hex.
 * list = [{id, short, mapLq, color, icon, at, …}] (districts.js cityDistricts). Sets m.districts, m.placed
 * ({…d, cell, pos?}) and m.inCity; the map layer reads them on its next frame.
 */
const SITE_LIST = { harbor: ["ports"], aerodrome: ["airports"], encampment: ["installations"], theater_square: ["wonders"], campus: ["wonders"] };
const BADGE_SPOTS = [[0.3, -0.36], [-0.3, -0.36], [0.5, 0.3], [-0.5, 0.3], [0, -0.95], [0, 0.75]];
export function placeDistricts(m, list) {
  const ds = (list || []).map((d) => ({ ...d, lq: d.mapLq ?? null }));
  m.districts = ds;
  m.placed = [];
  m.inCity = [];
  const g = m.grid, art = m.mapArt ? m.mapArt() : null;
  const busy = new Set((art?.wonders || []).map((x) => x.drawCell ?? x.cell));
  const cellAt = (x, y) => (g?.cellAt ? g.cellAt(x, y) : -1);
  const rest = [];
  for (const d of ds) {
    if (!g || !Array.isArray(d.at)) { rest.push(d); continue; }
    const [ax, ay] = d.at;
    let site = null, bd = Infinity;
    for (const key of SITE_LIST[d.id] || []) {
      for (const it of art?.[key] || []) {
        const dx = (it.data?.x ?? NaN) - ax, dy = (it.data?.y ?? NaN) - ay, dd = Math.hypot(dx, dy);
        if (dd < bd) { bd = dd; site = it; }
      }
    }
    const onGlyph = site && bd <= 0.6 * g.R && Number.isFinite(site.x);
    // a university without its own glyph is only known by its comune (the centre point): no real place to stand on;
    // likewise a bare point inside the city's own tile, which the city art covers
    if (!onGlyph && (d.id === "campus" || cellAt(ax, ay) === m.city.cell)) { rest.push(d); continue; }
    const [px, py] = onGlyph ? [site.x, site.y] : [ax, ay];
    // the plaque sits on a corner of the glyph, like a badge, so the glyph itself stays visible; the first corner
    // not taken by another plaque (two sites close together, e.g. Genoa's university and airport)
    let pos = null;
    for (const [ox, oy] of BADGE_SPOTS) {
      const q = [px + ox * g.R, py + oy * g.R];
      if (!m.placed.some((o) => o.pos && Math.hypot(o.pos[0] - q[0], o.pos[1] - q[1]) < 0.8 * g.R)) { pos = q; break; }
    }
    pos ??= [px + BADGE_SPOTS[0][0] * g.R, py + BADGE_SPOTS[0][1] * g.R];
    const cell = onGlyph ? site.drawCell ?? site.cell : cellAt(ax, ay);
    if (cell != null && cell >= 0) busy.add(cell);
    m.placed.push({ ...d, cell: cell ?? null, pos, onSite: true });
  }
  const left = m.free.filter((c) => !busy.has(c));
  for (const d of rest) {
    const cell = left.shift();
    if (cell != null) m.placed.push({ ...d, cell });
    else m.inCity.push(d);
  }
}

/** Population series [{year, value}] from pop_series (null years dropped). */
export function popSeries(city) {
  const s = city.pop_series;
  if (!s || typeof s !== "object") return [];
  return Object.entries(s)
    .filter(([, v]) => Number.isFinite(v))
    .map(([y, v]) => ({ year: +y, value: v }))
    .sort((a, b) => a.year - b.year);
}

/** How many cities have a non-null rank for this key (the "of N"). */
export function rankCount(cities, key) {
  let n = 0;
  for (const c of cities) if (c.ranks?.[key] != null) n++;
  return n;
}

/** A resource value with its unit, short ("3.9 GW", "878 jobs"). */
export function resourceValue(item, type, compact) {
  const v = item.value;
  if (!Number.isFinite(v)) return "";
  const u = type?.unit || "";
  if (u === "MW") return v >= 1000 ? `${(v / 1000).toFixed(v >= 10000 ? 0 : 1).replace(".", ",")} GW` : `${Math.round(v)} MW`;
  if (u === "employees") return `${compact(v)} addetti`;
  if (/tons/.test(u) || u === "t/yr") return `${compact(v)} t/anno`;
  if (/km²/.test(u)) return `${compact(v)} km² di giacimento`;
  return `${compact(v)} ${resourceUnit(type)}`.trim();
}
