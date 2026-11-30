// Italian edition: compact numbers with a decimal comma and Italian units (12,3k · 4,1 mln · 194 mld).
const dec = (x, d) => x.toFixed(d).replace(/\.0+$/, "").replace(".", ",");

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return Math.round(n / 1e9).toLocaleString("it-IT") + " mld";
  if (a >= 1e9) return dec(n / 1e9, a >= 1e11 ? 0 : 1) + " mld";
  if (a >= 1e6) return dec(n / 1e6, a >= 1e8 ? 0 : 1) + " mln";
  if (a >= 1e3) return dec(n / 1e3, a >= 1e5 ? 0 : 1) + "k";
  return String(Math.round(n));
}

// Italian edition: euros and Italian digit grouping (1.234.567). The names money/dollars stay for the callers.
export const money = (n) => (n == null ? "–" : compact(n) + " €");
export const dollars = (n) => (n == null ? "–" : Math.round(n).toLocaleString("it-IT") + " €");
export const euros = dollars;
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString("it-IT"));
export const pct = (x, d = 1) => (x == null ? "–" : (x * 100).toFixed(d).replace(".", ",") + "%");
/** A plain number with d decimals and a decimal comma. */
export const num = (x, d = 1) => (x == null || Number.isNaN(x) ? "–" : x.toFixed(d).replace(".", ","));

export function yieldValue(y, v) {
  return y.unit === "usd" || y.unit === "eur" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n >= 1e7) return Math.round(n / 1e6) + " mln";
  if (n >= 1e6) return (n / 1e6).toFixed(1).replace(".", ",") + " mln";
  return Math.round(n / 1e3) + "k";
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// Italian names and descriptions of the five yields, by key. nation.json may still carry the English ones; main.js
// applies these once at load (localizeYields), so every reader of nation.yields sees Italian text.
const SRC_JOBS = "Conti regionali Eurostat per provincia (occupati nel luogo di lavoro, ultimo anno completo), ripartiti tra i comuni per abitanti: sotto la provincia è una stima.";
export const YIELD_IT = {
  food: { label: "Cibo", description: `Occupati in agricoltura, silvicoltura e pesca (NACE A). ${SRC_JOBS}` },
  production: { label: "Produzione", description: `Occupati nell'industria (estrazione, manifattura, energia, acqua: NACE B-E) e nelle costruzioni (F). ${SRC_JOBS}` },
  gold: { label: "Oro", description: "Prodotto interno lordo a prezzi correnti, euro all'anno (Eurostat, per provincia), ripartito tra i comuni per abitanti: sotto la provincia è una stima." },
  science: { label: "Scienza", description: `Occupati in informazione e comunicazione (NACE J) e nelle attività professionali, scientifiche, tecniche e di supporto (M-N; i conti non separano la ricerca dai servizi di supporto). ${SRC_JOBS}` },
  culture: { label: "Cultura", description: `Occupati in arte, intrattenimento, divertimento e altri servizi (NACE R-U). ${SRC_JOBS}` },
};

/** Replaces English yield labels and descriptions with the Italian ones (in place; Italian text already there stays). */
export function localizeYields(nation) {
  for (const y of nation?.yields || []) {
    const it = YIELD_IT[y.key];
    if (!it) continue;
    if (!y.label || /^(Food|Production|Gold|Science|Culture)$/i.test(y.label)) y.label = it.label;
    if (!y.description || /\b(Workers|Gross domestic product|employed persons)\b/.test(y.description)) y.description = it.description;
  }
  return nation;
}

// Italian names, unit labels and notes of the resource types, by id. resources.json may still carry English text;
// main.js applies these once at load (localizeResources). The `unit` codes stay as they are (code compares them);
// `unit_label` is what the interface prints.
const RES_SRC_JRC = "Potenza installata dei gruppi elencati da ENTSO-E, raccolti dal JRC (dati di circa il 2019): mancano gli impianti aperti dopo, e quelli chiusi o convertiti da allora possono comparire ancora.";
const RES_SRC_UNMIG = "Il valore è la produzione della concessione nell'anno (UNMIG); l'icona sta al centro della concessione, quelle in mare sull'esagono di costa più vicino. Una concessione è un'area amministrativa, non il contorno del giacimento.";
export const RESOURCE_IT = {
  hydro: { name: "Centrale idroelettrica", description: `Centrali idroelettriche (a bacino o ad acqua fluente) di almeno 50 MW. Il valore è la potenza della centrale. ${RES_SRC_JRC}` },
  coal_plant: { name: "Centrale a carbone", description: `Centrali con almeno 300 MW a carbone. Il valore è la potenza dell'intera centrale. ${RES_SRC_JRC}` },
  gas_plant: { name: "Centrale a gas", description: `Centrali con almeno 400 MW a gas naturale. Il valore è la potenza dell'intera centrale. ${RES_SRC_JRC}` },
  geothermal: { name: "Campo geotermico", description: `Potenza geotermica, mostrata dove un esagono somma almeno 40 MW. ${RES_SRC_JRC}` },
  pumped_storage: { name: "Centrale di pompaggio", description: `Centrali di pompaggio di almeno 100 MW: batterie della rete fatte di due bacini. ${RES_SRC_JRC}` },
  wind: { name: "Parco eolico", description: `Potenza eolica, mostrata dove un esagono somma almeno 50 MW. Il JRC elenca i parchi italiani senza coordinate: ognuno sta al centro del comune a cui si riferisce il nome; quelli senza un comune riconoscibile sono esclusi. ${RES_SRC_JRC}` },
  solar: { name: "Parco solare", description: `Fotovoltaico di grande taglia, mostrato dove un esagono somma almeno 20 MW. Ci sono solo i pochi grandi parchi elencati da ENTSO-E: il solare sui tetti e i piccoli impianti a terra, quasi tutto il solare italiano, non ci sono. ${RES_SRC_JRC}` },
  oil: { name: "Petrolio (concessione)", unit_label: "t/anno", description: `Concessioni di coltivazione che hanno prodotto almeno 10.000 tonnellate di greggio nell'anno. ${RES_SRC_UNMIG}` },
  gas: { name: "Gas naturale (concessione)", unit_label: "mln Sm³/anno", description: `Concessioni di coltivazione che hanno prodotto almeno 10 milioni di metri cubi standard di gas nell'anno. ${RES_SRC_UNMIG}` },
  reservoir: { name: "Grande invaso", unit_label: "mln m³", description: "Grandi dighe sotto vigilanza nazionale con un invaso di almeno 20 milioni di m³ (volume di progetto, legge 584/1994, MIT), posizionate col registro AINOP. È il volume di progetto, non l'acqua invasata oggi; le dighe che regolano i laghi naturali contano il volume regolato del lago." },
};
const UNIT_IT = { "t/yr": "t/anno", "million Sm³/yr": "mln Sm³/anno", "million m³": "mln m³", employees: "addetti" };
export const resourceUnit = (t) => t?.unit_label || UNIT_IT[t?.unit] || t?.unit || "";
const USE_IT = { Irrigation: "Irrigazione", Hydroelectric: "Idroelettrico", "Drinking water": "Acqua potabile", Industrial: "Industriale", "Flood control": "Laminazione delle piene", "Use not stated": "Uso non indicato" };
function detailIt(d) {
  if (typeof d !== "string") return d;
  return d
    .replace(/^(\d+) units?\b/, (_, n) => `${n} ${n === "1" ? "gruppo" : "gruppi"}`)
    .replace(/^(\d+) plants incl\. /, "$1 impianti, tra cui ")
    .replace(/^Production concession /, "Concessione di coltivazione ")
    .replace(/^([A-Za-z ]+); dam ([\d.]+) m high/, (_, u, h) => `${USE_IT[u] || u}; diga alta ${h.replace(".", ",")} m`)
    .replace(/, online (\d{4})/, ", in servizio dal $1")
    .replace(/, built (\d{4})/, ", costruita nel $1")
    .replace(/\bother fuels?:/i, "altri combustibili:");
}
/** Italian names and notes for resources.json (in place). */
export function localizeResources(res) {
  if (!res?.types) return res;
  for (const t of res.types) {
    const it = RESOURCE_IT[t.id];
    if (!it) continue;
    if (!t.name || /^[\x00-\x7F]+$/.test(t.name)) t.name = it.name;
    if (!t.description || /\b(the|of|at least)\b/.test(t.description)) t.description = it.description;
    if (it.unit_label) t.unit_label = it.unit_label;
  }
  for (const i of res.items || []) if (i.detail) i.detail = detailIt(i.detail);
  return res;
}
