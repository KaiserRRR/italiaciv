// Shared by the "Prezzi delle case" layer (layers/omi.js) and the Quartieri view: zone names, bands, the colour ramp
// and Italian number formats (1.300 · 3,9).
import { parseHex } from "../../color.js";

// cheap → dear: cool blue to hot red, so a glance tells the dear zones from the cheap ones
export const RAMP = ["#3d6fb0", "#3fa3b8", "#6fc38c", "#e3d55e", "#f2953f", "#d8423b"].map(parseHex);
export const FASCIA = { B: "Centro", C: "Semicentro", D: "Periferia", E: "Suburbio", R: "Zona rurale" };

export const mid = (r) => (r && r[0] && r[1] ? (r[0] + r[1]) / 2 : null);
export const n0 = (v) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
export const n1 = (v) => (Math.round(v * 10) / 10).toFixed(1).replace(".", ",");

const ROMAN = /^(ii|iii|iv|vii|viii|ix|xi|xii|xiii|xiv|xv|xvi|xvii|xviii|xix|xx|xxi|xxii|xxiii|xxiv|xxv|xxvi|xxvii|xxviii|xxix|xxx)$/;
const ACCENTED = { universita: "università", liberta: "libertà", citta: "città", sanita: "sanità", unita: "unità", trinita: "trinità", carita: "carità", maesta: "maestà" };
// OMI descriptions come in capitals with office shorthand: "P.ZZA PLEBISCITO", "QUART. MURAT", "CARLO EMANUELE II",
// "NERVI TU.A" (a micro-zone code), "PIANURA E39" (the zone code again).
export const title = (s) => (s || "").replace(/\bC\.\s*Storico\b/gi, "Centro Storico").toLowerCase().replace(/`/g, "'")
  .replace(/\bp\.\s*zza\b/g, "piazza").replace(/\bquart\.\s*/g, "quartiere ").replace(/\bquartire\b/g, "quartiere")
  .replace(/\bv\.\s*le\b/g, "viale").replace(/\bdelim\s*:\s*/g, "")
  .replace(/\s+[a-z]{1,3}\.[a-z]\.?(?=$|\s*[,;)\-])/g, "").replace(/\s+[a-z]\d{1,2}(?=$|\s*[,;)\-])/g, "")
  .replace(/([aeiou])'(?=$|[\s,;:)\-])/g, (m, v) => "àèìòù"["aeiou".indexOf(v)])
  .replace(/\b(universita|liberta|citta|sanita|unita|trinita|carita|maesta)\b/g, (w) => ACCENTED[w])
  .replace(/\bd\s+(?=[aeiou])/g, "d'").replace(/\bxx sett\b\.?/g, "xx settembre").replace(/\s*-\s*/g, " - ")
  .replace(/\s*([:,;])\s*/g, "$1 ").replace(/(,\s*){2,}/g, ", ").replace(/\s*\(\s*/g, " (").replace(/\s*\)/g, ")").replace(/\.(?=\p{L}{2})/gu, ". ")
  .replace(/(^|[\s\-'(/.])(\p{L})/gu, (m, a, c) => a + c.toUpperCase())
  .replace(/(?<=\s)(Di|Da|Del|Dello|Della|Dei|Degli|Delle|E|In|Al|Alla|Ai|Alle|Sul|Sulla|Per|Con|A|Ad|Tra|Fra|Dal|Dalla|Nel|Nella|Ed)(?=\s)/g, (w) => w.toLowerCase())
  .replace(/(?<=\s)D'(?=\p{L})/gu, "d'")
  .replace(/\p{L}+/gu, (w) => (ROMAN.test(w.toLowerCase()) ? w.toUpperCase() : w))
  .replace(/\s+/g, " ").replace(/^[\s,;:\-]+|[\s,;:\-]+$/g, "").trim();

const clip = (t) => (t.length > 44 ? `${t.slice(0, 43)}…` : t);
// the readable parts of a description, in order: "Centro Storico - Duomo, Brera" → ["Centro Storico", "Duomo", "Brera"]
export const nameParts = (s) => title(s).split(/ - |, | \(|: /).map((x) => x.replace(/\)$/, "").trim()).filter((x) => x.length > 2);
export const shortName = (s) => clip(nameParts(s)[0] || title(s));

// Short names of a comune's zones, made distinct: a zone whose name another zone shares takes the next part of its
// description that is free, else keeps the name and adds the zone code.
export function distinctShortNames(zones) {
  const first = zones.map((z) => shortName(z.d));
  const count = new Map();
  for (const n of first) count.set(n, (count.get(n) || 0) + 1);
  const taken = new Set(first.filter((n) => count.get(n) === 1));
  return zones.map((z, i) => {
    if (count.get(first[i]) === 1) return first[i];
    for (const part of nameParts(z.d).slice(1)) {
      const c = clip(part);
      if (!taken.has(c)) { taken.add(c); return c; }
    }
    return clip(`${first[i]} ${z.z}`);
  });
}
