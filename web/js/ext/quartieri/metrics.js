// The measures of the Quartieri view (income only in the comuni with MEF income by CAP) and the numbers derived from a comune's zones.
import { mid, n0, n1 } from "./names.js";

const r10 = (v) => Math.round(v / 10) * 10;
const r100 = (v) => Math.round(v / 100) * 100;

export const MISURE = ["prezzo", "affitto", "rendimento", "reddito"];
export const misureOf = (data) => (data?.income ? MISURE : MISURE.slice(0, 3));
export const MISURA = {
  prezzo: { label: "Prezzo", of: "il prezzo", unit: "€/m²", text: (v) => `${n0(r10(v))} €`, full: (v) => `${n0(r10(v))} €/m²`, hint: "di vendita" },
  affitto: { label: "Affitto", of: "l'affitto", unit: "€/m² al mese", text: (v) => `${n1(v)} €`, full: (v) => `${n1(v)} €/m² al mese`, hint: "al mese" },
  rendimento: { label: "Rendimento", of: "il rendimento", unit: "% lordo annuo", text: (v) => `${n1(v)}%`, full: (v) => `${n1(v)}%`, hint: "lordo annuo" },
  reddito: { label: "Reddito medio (stima)", short: "Reddito", of: "il reddito", unit: "€ all'anno per contribuente", text: (v) => `${n0(r100(v))} €`, full: (v) => `${n0(r100(v))} € all'anno`, hint: "all'anno per contribuente" },
};
export const INCOME_NOTE = "Stima: redditi IRPEF 2023 per CAP (MEF) riportati sulle zone con gli indirizzi OpenStreetMap. Non è un dato ufficiale per zona.";
export const NO_ESTIMATE = "stima non disponibile, perché in questa zona OpenStreetMap ha troppo pochi indirizzi con il CAP";
export const NO_VALUE = "dato non pubblicato dall'OMI per questa zona";

// Price and rent are the middle of the min-max range of the zone's reference home type; the gross yield needs both.
// The table row each value comes from: the reference home type (z.t, normal state) when it has a quotation, else
// the row that stands in for it (see measures). null when no row has one.
export function sourceRows(z) {
  const rows = z.rows || [];
  const ref = rows.find((r) => r[0] === z.t && r[1] === "NORMALE") || null;
  const pick = (own, i, j) => {
    if (mid(own)) return ref;
    const rs = rows.filter((r) => r[i] && r[j]);
    return rs.find((x) => /^abitazioni civili$/i.test(x[0])) || rs[0] || null;
  };
  return { ref, price: pick(z.b, 2, 3), rent: pick(z.r, 4, 5) };
}

export function measures(z) {
  // The reference home type of a few zones has no quotation (0-0) while another type does: take that one.
  const src = sourceRows(z);
  const other = (r, i, j) => (r ? (r[i] + r[j]) / 2 : null);
  const price = mid(z.b) ?? other(src.price, 2, 3), rent = mid(z.r) ?? other(src.rent, 4, 5);
  const r1 = (v) => Math.round(v * 10) / 10;
  return { prezzo: price ? r10(price) : price, affitto: rent ? r1(rent) : rent, rendimento: price && rent ? r1((rent * 12 * 100) / price) : null, reddito: z.w ? r100(z.w[0]) : null };
}

// min / max / sorted values per measure, and a zone's rank (1 = highest)
export function statsOf(zones) {
  const out = {};
  for (const m of MISURE) {
    const vals = zones.map((q) => q.v[m]).filter((v) => v != null).sort((a, b) => a - b);
    out[m] = { vals, min: vals[0] ?? null, max: vals.at(-1) ?? null };
  }
  return out;
}
export const rankOf = (stats, m, v) => (v == null ? null : stats[m].vals.filter((x) => x > v).length + 1);

// Position 0..1 of v among the comune's zones with a value (its quantile, equal values sharing one colour), so each
// colour covers about the same number of zones whatever the outliers; with two zones or fewer, linear min to max.
// Null when there is nothing to compare.
export function relative(stats, m, v) {
  const s = stats[m];
  if (v == null || s.min == null || s.max === s.min) return null;
  const n = s.vals.length;
  if (n <= 2) return (v - s.min) / (s.max - s.min);
  let less = 0, eq = 0;
  for (const x of s.vals) { if (x < v) less++; else if (x === v) eq++; }
  return (less + (eq - 1) / 2) / (n - 1);
}

// "+18% sul comune"; the yield is compared in points, because a percentage of a percentage reads badly
export function compare(m, v, med) {
  if (v == null || med == null) return null;
  if (m === "rendimento") {
    const d = Math.round((v - med) * 10) / 10;
    if (d === 0) return { cls: "eq", text: "come il comune" };
    return { cls: d > 0 ? "up" : "down", text: `${d > 0 ? "+" : "−"}${n1(Math.abs(d))} punti sul comune` };
  }
  const p = Math.round((v / med - 1) * 100);
  if (p === 0) return { cls: "eq", text: "come il comune" };
  return { cls: p > 0 ? "up" : "down", text: `${p > 0 ? "+" : "−"}${Math.abs(p)}% sul comune` };
}

const ordinal = (k) => `${k}ª`;
export const rankText = (k, n, m) => `${ordinal(k)} su ${n} per ${m}`;

export function example(price, rent) {
  const parts = [];
  if (price) parts.push(`circa ${n0(price * 70 >= 100000 ? Math.round((price * 70) / 1000) * 1000 : Math.round((price * 70) / 100) * 100)} €`);
  if (rent) parts.push(`affitto circa ${n0(Math.round((rent * 70) / 10) * 10)} € al mese`);
  return parts.length ? `70 m² qui: ${parts.join(", ")}` : null;
}
