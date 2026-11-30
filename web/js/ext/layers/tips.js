// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it (freight values are model estimates; bases have no published headcount; the
// trade arc is a drawing aid; curated landmarks are an editorial pick). The source line is read from the data file
// (its vintage / rules) when it has one.
import { esc, compact, int, pct } from "../../format.js";
import { FORT_KINDS, fortKind, WONDER_KINDS } from "../../render/art/sites.js";
import { MODE_STYLE } from "../../render/art/improvements.js";

const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");
const dec = (x, d) => x.toFixed(d).replace(".", ",");

function eur(n) {
  if (n == null || !Number.isFinite(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e9) return `${dec(n / 1e9, a >= 1e10 ? 1 : 2)} miliardi di €`;
  if (a >= 1e6) return `${dec(n / 1e6, 1)} milioni di €`;
  return `${int(n)} €`;
}

// Fallback names when the data file does not name the kind itself.
const HUB_NAME = { L: "Grande scalo", M: "Scalo medio", S: "Scalo piccolo", N: "Scalo minore" };
const PORT_TYPE = { coastal: "Porto marittimo", great_lakes: "Porto lacustre", lake: "Porto lacustre", inland: "Porto fluviale" };
const FORT_IT = {
  army: "Esercito", navy: "Marina militare", air: "Aeronautica militare", marines: "Fanteria di marina",
  guard: "Carabinieri", air_guard: "Guardia costiera", reserve: "Riserva", other: "Sito della difesa",
};
const WONDER_IT = {
  natural: "Meraviglia naturale", university: "Grande università", landmark: "Monumento", monument: "Monumento",
  recreation: "Parco", coastal: "Costa protetta",
};
// Italian notes for the wonders rules (wonders.json writes them in English).
const RULE_IT = {
  national_park: "I 15 parchi nazionali più grandi dei 26 italiani, per superficie dentro il confine OpenStreetMap: i parchi non pubblicano visitatori, quindi sono ordinati per estensione.",
  park_unit: "I musei, monumenti e aree archeologiche statali più visitati nel 2025 (Ministero della Cultura, paganti più gratuiti), al massimo 3 per città.",
  research_university: "Le 20 università italiane con più fondi UE alla ricerca (Horizon 2020 e Horizon Europe, CORDIS), al massimo 2 per città.",
  landmark: "Monumenti simbolo scelti a mano (siti UNESCO e il Duomo di Milano), non ordinati dai dati: al massimo uno per regione.",
};
const UNIT_IT = {
  "State museum": "Museo statale", "State monument": "Monumento statale", "State archaeological area": "Area archeologica statale",
};
const MODE_IT = {
  truck: "Strada", rail: "Ferrovia", water: "Nave", air: "Aereo", multiple: "Più modi", pipeline: "Condotta", other: "Altro",
};
// A source line from the file: its vintage for this layer (a string, or {layer: string}).
function vintageOf(file, key) {
  const v = file?.vintage;
  if (!v) return "";
  if (typeof v === "string") return v;
  return typeof v[key] === "string" ? v[key] : "";
}

export const tips = {
  port(p, m) {
    const yr = p.year ?? "";
    const lines = [
      `<b>${esc(p.name)}</b> ${muted(`${esc(PORT_TYPE[p.type] || "Porto")}${p.state ? `, ${esc(p.state)}` : ""}`)}`,
    ];
    if (p.rank != null || p.tons != null) lines.push(`${p.rank != null ? `${esc(p.rank)}° per merci · ` : ""}<b>${num(p.tons)}</b> tonnellate${yr ? ` (${esc(yr)})` : ""}`);
    if (p.foreign != null || p.domestic != null) lines.push(`Estero ${num(p.foreign)} · nazionale ${num(p.domestic)}`);
    if (p.imports != null || p.exports != null) lines.push(`Sbarchi ${num(p.imports)} · imbarchi ${num(p.exports)}`);
    if (p.containers_teu != null) lines.push(`${num(p.containers_teu)} TEU di container`);
    if (p.passengers != null) lines.push(`<b>${num(p.passengers)}</b> passeggeri`);
    const src = vintageOf(m?.data?.infrastructure, "ports");
    lines.push(muted(`${src ? `${esc(src)}. ` : ""}Disegnato al centro dell'area portuale.`));
    return lines.join("<br>");
  },
  airport(a, m) {
    const infra = m?.data?.infrastructure;
    const lines = [`<b>${esc(a.id)} · ${esc(a.name)}</b> ${muted(esc([a.city, a.state].filter(Boolean).join(", ")))}`];
    lines.push(a.hub ? esc(infra?.hubs?.[a.hub] || HUB_NAME[a.hub] || a.hub) : "Aeroporto solo merci");
    const pax = a.passengers ?? a.enplanements;
    const prev = a.passengers_prev ?? a.enplanements_prev;
    if (pax != null) {
      let ch = "";
      if (prev > 0 && a.year) {
        const r = pax / prev - 1;
        ch = ` (${sign(r)}${dec(Math.abs(r * 100), 1)}% sul ${a.year - 1})`;
      }
      lines.push(`<b>${num(pax)}</b> passeggeri${a.year ? ` nel ${esc(a.year)}` : ""}${ch} ${muted("(arrivi più partenze)")}`);
    }
    if (a.cargo_tonnes != null) lines.push(`Merci ${num(a.cargo_tonnes)} t`);
    else if (a.cargo_t != null) lines.push(`Merci ${num(a.cargo_t)} t`);
    else if (a.cargo_lbs != null) lines.push(`Merci ${num(a.cargo_lbs * 0.4536 / 1000)} t`);
    const src = vintageOf(infra, "airports");
    if (src) lines.push(muted(esc(src)));
    return lines.join("<br>");
  },
  fort(f, m) {
    const comp = m.data.military?.components?.find((c) => c.id === f.component);
    const kind = fortKind(f.component);
    const name = comp?.name?.replace(/\s*\([^)]*\)\s*$/, "") || FORT_IT[kind] || FORT_KINDS[kind]?.name || "Sito della difesa";
    const tier = { major: "Grande installazione", base: "Base", site: "Sito" }[f.tier] || "";
    const status = { act: "", semi: " · semi-attiva", care: " · in custodia" }[f.status] ?? "";
    const lines = [
      `<b>${esc(f.name)}</b> ${muted(esc(f.state || ""))}`,
      `${esc(name)}${f.joint ? " · base interforze" : ""}${tier ? ` · ${esc(tier)}` : ""}${esc(status)}`,
    ];
    if (f.area_km2 != null) lines.push(`Superficie ${int(f.area_km2)} km²`);
    const src = vintageOf(m.data.military, "installations");
    lines.push(muted(`${src ? `${esc(src)}. ` : ""}Dati OpenStreetMap, non un registro ufficiale. Le dimensioni seguono la superficie: in Italia il personale per base non è pubblicato.`));
    return lines.join("<br>");
  },
  range(r, m) {
    const comp = m.data.military?.components?.find((c) => c.id === r.component);
    return [
      `<b>${esc(r.name)}</b> ${muted(esc(r.state || ""))}`,
      `Area interdetta${comp?.name ? ` · ${esc(comp.name.replace(/\s*\([^)]*\)\s*$/, ""))}` : ""}${r.area_km2 != null ? ` · ${int(r.area_km2)} km²` : ""}`,
      muted("Una delle aree militari più grandi, disegnata sugli esagoni che copre."),
    ].join("<br>");
  },
  wonder(x, m) {
    const k = WONDER_IT[x.kind] || WONDER_KINDS[x.kind]?.name || "Meraviglia";
    const mt = x.metrics || {};
    const lines = [`<b>${esc(x.name)}</b> ${muted(esc([x.state].filter(Boolean).join("")))}`];
    if (x.kind === "university") {
      const grants = mt.eu_grants_eur ?? null;
      lines.push(`${esc(k)}${x.rank != null && grants != null ? ` · ${esc(x.rank)}ª per fondi UE alla ricerca` : ""}`);
      if (grants != null) lines.push(`Fondi UE <b>${eur(grants)}</b> ${muted("(Horizon 2020 e Horizon Europe, CORDIS)")}`);
      if (mt.enrollment != null) lines.push(`${int(mt.enrollment)} iscritti${mt.enrollment_year ? ` (a.a. ${esc(mt.enrollment_year)}/${esc(+mt.enrollment_year + 1)})` : ""}`);
    } else if (x.curated) {
      lines.push(`${esc(k)} · scelto a mano (non ordinato dai dati)`);
      if (x.listed_as && x.listed_as !== x.name) lines.push(muted(esc(x.listed_as)));
      if (mt.visits != null) lines.push(`${num(mt.visits)} visitatori${mt.year ? ` (${esc(mt.year)})` : ""}`);
      if (mt.wikidata) { if (mt.note) lines.push(esc(mt.note)); }
      else if (mt.designated) lines.push(`Patrimonio UNESCO dal ${esc(mt.designated)}`);
    } else {
      const by = mt.visits != null ? "visitatori" : mt.area_km2 != null ? "superficie" : "";
      const unit = UNIT_IT[mt.unit_type] || mt.unit_type || k;
      lines.push(`${esc(unit)}${x.rank != null && by ? ` · ${esc(x.rank)}° per ${by}` : ""}`);
      if (mt.visits != null) lines.push(`<b>${num(mt.visits)}</b> visitatori${mt.year ? ` nel ${esc(mt.year)}` : ""}${mt.paying != null && mt.free != null ? ` ${muted(`(${num(mt.paying)} paganti, ${num(mt.free)} gratuiti)`)}` : ""}`);
      if (mt.area_km2 != null) lines.push(`${int(mt.area_km2)} km²`);
    }
    if (RULE_IT[x.rule]) lines.push(muted(RULE_IT[x.rule]));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const t = m.data.trade || {};
    const a = rt.a?.short || rt.a?.name || r.a, b = rt.b?.short || rt.b?.name || r.b;
    const modes = Object.entries(r.modes || {}).filter(([, v]) => v >= 0.05).sort((p, q) => q[1] - p[1])
      .map(([k, v]) => `${esc(MODE_IT[k] || MODE_STYLE[k]?.label || k)} ${Math.round(v * 100)}%`).join(" · ");
    const com = t.commodities?.[r.top_commodity];
    const value = r.value_meur ?? r.value_musd;
    const lines = [
      `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`rotta commerciale n. ${esc(r.rank)}`)}`,
    ];
    const vol = [r.tons_k != null ? `<b>${int(r.tons_k)} kt</b> di merci all'anno` : "", value != null ? `${eur(value * 1e6)}` : ""].filter(Boolean).join(", ");
    if (vol) lines.push(`${vol}${t.year ? ` (${esc(t.year)})` : ""}`);
    if (modes) lines.push(modes);
    if (r.dist_km != null) lines.push(`${int(r.dist_km)} km tra le due città`);
    if (com) lines.push(`Merce principale: ${esc(com)}`);
    for (const z of [rt.a, rt.b]) {
      const g = z?.road_goods, gn = g && t.commodities?.[g.top];
      if (gn) lines.push(muted(`Su strada in ${esc(z.short || z.name)}: ${esc(gn)} (${pct(g.share, 0)})`));
    }
    lines.push(muted(`${t.vintage && typeof t.vintage === "string" ? `${esc(t.vintage)}. ` : ""}Merci caricate in una regione e scaricate nell'altra, le due direzioni sommate. La linea tra le due città segue la ferrovia della mappa dove può: è un aiuto al disegno, non il percorso vero delle merci.`));
    return lines.join("<br>");
  },
};
