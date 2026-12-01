// City View "Citizens" rows: the city's people as rows of small figures (citizens.json).
//
//   citizensHtml(m, data) → HTML      the rows (placeholders for the figure canvases)
//   mountCitizens(host, m, data)       paints the figures and wires the hover / focus read-out
//
// Each row: N figures (workforce 20, ages 10, commute 10 from the file; education and origins 10, rounded here with
// the same largest-remainder method), a caption ("each figure ≈ 72K workers"), a read-out line that a hovered or
// focused figure fills ("1 in 7 workers in San Jose is an engineer, coder or scientist (US: 1 in 14)"), and a thin
// U.S. bar for comparison. A row Census left out is said so, never drawn as zeros.
import { esc, int, pct, num } from "../../format.js";
import { compact } from "./fmt.js";
import { CATEGORY_COLOR, figureCanvas, loadPainter } from "./figures.js";

const ROWS = [
  { id: "workforce", title: "Lavoro", sub: "per professione", noun: ["occupato", "occupati"], art: "gli occupati", n: null, totalNoun: "residenti occupati" },
  { id: "age", title: "Generazioni", sub: "per età", noun: ["residente", "residenti"], art: "i residenti", n: null },
  { id: "commute", title: "Spostamenti", sub: "come i pendolari vanno al lavoro", noun: ["pendolare", "pendolari"], art: "i pendolari", n: null },
  { id: "education", title: "Istruzione", sub: "residenti di 25-64 anni", noun: ["adulto", "adulti 25-64"], art: "gli adulti di 25-64 anni", n: 10 },
  { id: "nativity", title: "Origini", sub: "dove sono nati i residenti", noun: ["residente", "residenti"], art: "i residenti", n: 10 },
];

// [singular verb phrase, plural verb phrase] per category, for "A X, 1 su 7 tra gli occupati è …" / "3 su 10 … sono …".
const PHRASE = {
  workforce: {
    executive: ["è legislatore, imprenditore o alto dirigente", "sono legislatori, imprenditori o alti dirigenti"],
    engineer: ["svolge una professione intellettuale o scientifica", "svolgono professioni intellettuali o scientifiche"],
    scholar: ["svolge una professione tecnica", "svolgono professioni tecniche"],
    healer: ["lavora nella sanità", "lavorano nella sanità"],
    service: ["lavora nel commercio, nei servizi o nelle forze armate", "lavorano nel commercio, nei servizi o nelle forze armate"],
    clerk: ["è impiegato", "sono impiegati"],
    farmer: ["lavora in agricoltura, nei boschi o nella pesca", "lavorano in agricoltura, nei boschi o nella pesca"],
    builder: ["è artigiano o operaio specializzato", "sono artigiani o operai specializzati"],
    maker: ["conduce impianti, macchinari o veicoli", "conducono impianti, macchinari o veicoli"],
    laborer: ["svolge una professione non qualificata", "svolgono professioni non qualificate"],
  },
  age: {
    child: ["ha meno di 18 anni", "hanno meno di 18 anni"],
    young: ["ha tra 18 e 34 anni", "hanno tra 18 e 34 anni"],
    midlife: ["ha tra 35 e 64 anni", "hanno tra 35 e 64 anni"],
    elder: ["ha 65 anni o più", "hanno 65 anni o più"],
  },
  commute: {
    drove_alone: ["va al lavoro in auto, alla guida", "vanno al lavoro in auto, alla guida"],
    carpool: ["va al lavoro in auto, come passeggero", "vanno al lavoro in auto, come passeggeri"],
    transit: ["prende treno, tram, metro o autobus", "prendono treno, tram, metro o autobus"],
    walk: ["va al lavoro a piedi", "vanno al lavoro a piedi"],
    other: ["va in bicicletta, in moto, in scooter o in altro modo", "vanno in bicicletta, in moto, in scooter o in altro modo"],
    home: ["lavora da casa", "lavorano da casa"],
  },
  education: {
    less_than_hs: ["ha al massimo la licenza media", "hanno al massimo la licenza media"],
    high_school: ["ha il diploma di scuola superiore", "hanno il diploma di scuola superiore"],
    some_college: ["ha frequentato l'università senza laurearsi", "hanno frequentato l'università senza laurearsi"],
    bachelors: ["ha una laurea triennale", "hanno una laurea triennale"],
    graduate: ["ha una laurea magistrale o un dottorato", "hanno una laurea magistrale o un dottorato"],
  },
  nativity: {
    born_in_state: ["è nato in Italia", "sono nati in Italia"],
    other_state: ["è nato in un'altra regione", "sono nati in un'altra regione"],
    native_abroad: ["è nato all'estero da genitori italiani", "sono nati all'estero da genitori italiani"],
    foreign_born: ["è nato all'estero", "sono nati all'estero"],
  },
};

// Short legend labels (the file's labels are long).
const SHORT = {
  workforce: { executive: "Dirigenti", engineer: "Intellettuali", scholar: "Tecnici", healer: "Sanità", service: "Commercio e servizi",
    clerk: "Impiegati", farmer: "Agricoltura", builder: "Artigiani e operai", maker: "Conduttori", laborer: "Non qualificati" },
  age: { child: "Sotto i 18", young: "18-34", midlife: "35-64", elder: "65+" },
  commute: { drove_alone: "Auto, guida", carpool: "Auto, passeggero", transit: "Mezzi pubblici", walk: "A piedi", other: "Bici e altro", home: "Da casa" },
  education: { less_than_hs: "Licenza media", high_school: "Diploma", some_college: "Università", bachelors: "Triennale", graduate: "Magistrale" },
  nativity: { born_in_state: "In Italia", other_state: "Altra regione", native_abroad: "Italiani all'estero", foreign_born: "All'estero" },
};

/** Largest-remainder rounding of counts into n figures (the pipeline's method, for rows without figures). */
export function largestRemainder(counts, keys, n) {
  const tot = keys.reduce((a, k) => a + (counts[k] || 0), 0);
  if (!(tot > 0)) return null;
  const raw = keys.map((k) => ((counts[k] || 0) / tot) * n);
  const out = raw.map(Math.floor);
  let left = n - out.reduce((a, v) => a + v, 0);
  const order = raw.map((v, j) => [v - Math.floor(v), j]).sort((a, b) => b[0] - a[0] || a[1] - b[1]);
  for (let k = 0; k < left; k++) out[order[k][1]]++;
  return Object.fromEntries(keys.map((k, j) => [k, out[j]]));
}

/** "1 su 7", "3 su 10", "meno di 1 su 1.000". */
export function oneIn(share) {
  if (share == null || !Number.isFinite(share)) return null;
  if (share <= 0) return { text: "nessuno", plural: false };
  if (share < 0.001) return { text: "meno di 1 su 1.000", plural: false };
  if (share >= 0.3) {
    const k = Math.round(share * 10);
    return k >= 10 ? { text: "quasi tutti", plural: true } : { text: `${k} su 10`, plural: k !== 1 };
  }
  const n = Math.round(1 / share);
  return { text: `1 su ${int(n)}`, plural: false };
}

function sentence(rowId, key, share, natShare, cityName, rd) {
  const a = oneIn(share);
  if (!a) return "";
  const ph = PHRASE[rowId]?.[key] || ["è in questo gruppo", "sono in questo gruppo"];
  const us = oneIn(natShare);
  return `A ${cityName}, ${a.text} tra ${rd.art} ${a.plural ? ph[1] : ph[0]}${us ? ` (Italia: ${us.text})` : ""}`;
}

function rowModel(rowDef, row, nat, groups, figuresN) {
  const keys = (groups[rowDef.id] || []).map((g) => g.key);
  const n = figuresN[rowDef.id] ?? rowDef.n ?? 10;
  const figs = row.figures || largestRemainder(row.counts || {}, keys, n);
  const natFigs = nat?.figures || (nat ? largestRemainder(nat.counts || {}, keys, n) : null);
  return { keys, n, figs, natFigs };
}

// Specialists by row/key from the file (ratios from unrounded shares).
function specMap(city) {
  const m = new Map();
  for (const s of city?.specialists || []) m.set(`${s.row}|${s.key}`, s);
  return m;
}

/** The Citizens rows. data = citizens.json (or null / undefined while loading). */
export function citizensHtml(m, data) {
  const c = m.city;
  if (data === undefined) return `<p class="muted cv-note">Caricamento dei cittadini…</p>`;
  if (!data || !data.cities) return `<p class="muted cv-note">I dati sui cittadini non sono disponibili.</p>`;
  const row0 = data.cities[c.id];
  if (!row0) {
    return `<p class="muted cv-note">Per ${esc(c.name)} non ci sono dati sui cittadini (${esc(data.vintage || "")}).</p>`;
  }
  const nat = data.national || {};
  const groups = data.groups || {};
  const specs = specMap(row0);
  const label = Object.fromEntries(Object.entries(groups).map(([r, gs]) => [r, Object.fromEntries(gs.map((g) => [g.key, g.label]))]));

  // Headline: median age, degrees, foreign-born, and the "great person" call-out (the strongest specialist).
  const med = row0.age?.median, usMed = nat.age?.median;
  const ba = row0.education?.bachelors_plus, usBa = nat.education?.bachelors_plus;
  // The pipeline falls back to the 2023 comune indicators (no master's split) where the 2024 census is missing.
  const eduCensus = !!row0.education?.counts && "graduate" in row0.education.counts;
  const fb = row0.nativity?.foreign_born ?? row0.nativity?.shares?.foreign_born;
  const usFb = nat.nativity?.foreign_born ?? nat.nativity?.shares?.foreign_born;
  const chip = (v, us, fmt, lbl, tip) => (v == null ? "" : `<div class="cv-cz-chip" title="${esc(tip)}"><b>${fmt(v)}</b><span>${esc(lbl)}</span>${us != null ? `<small>Italia ${fmt(us)}</small>` : ""}</div>`);
  // Without the census split the one "bachelors" count holds every degree: it cannot be set against the
  // national share of first-level degrees alone.
  const top = (row0.specialists || []).find((s) => s.ratio >= (data.rule?.specialist_high ?? 1.5) && (eduCensus || s.row !== "education"));
  // Only the rows the file has (the Italian file may carry fewer than the original five).
  const rowDefs = ROWS.filter((r) => !data.rows || r.id in data.rows || r.id in row0);
  const topRow = rowDefs.find((r) => r.id === top?.row);
  const great = top && topRow ? `<div class="cv-great" style="--fc:${esc(CATEGORY_COLOR[top.row]?.[top.key] || "#c9a45c")}">
      <span class="cv-great-fig" data-great="${esc(top.row)}|${esc(top.key)}" aria-hidden="true"></span>
      <div><small>Cittadini che spiccano</small><b>${esc(label[top.row]?.[top.key] || top.key)}</b>
      <span>${pct(top.share, 1)} de${topRow.art.startsWith("gli") ? "gli" : "i"} ${esc(topRow.noun[1])} qui, ${pct(top.national, 1)} in Italia: ${num(top.ratio, 1)} volte la quota italiana.</span></div></div>` : "";

  const rows = rowDefs.map((rd) => {
    const row = row0[rd.id];
    const head = `<div class="cv-cz-h"${data.rows?.[rd.id] ? ` title="${esc(data.rows[rd.id])}"` : ""}><b>${esc(rd.title)}</b><span>${esc(rd.sub)}</span></div>`;
    if (!row) {
      return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}
        <p class="muted cv-note">Per ${esc(c.name)} questo dato non c'è, quindi la riga resta vuota.</p></div>`;
    }
    const { keys, n, figs, natFigs } = rowModel(rd, row, nat[rd.id], groups, data.figures || {});
    const merged = rd.id === "education" && !eduCensus;
    const nameOf = (k) => (merged && k === "bachelors" ? "Laurea, tutti i titoli" : label[rd.id]?.[k] || k);
    const shortOf = (k) => (merged && k === "bachelors" ? "Laurea" : SHORT[rd.id]?.[k] || k);
    const natShare = (k) => (merged && k === "bachelors" ? nat.education?.bachelors_plus : nat[rd.id]?.shares?.[k]);
    if (!figs) return `<div class="cv-cz-row missing" data-row="${rd.id}">${head}<p class="muted cv-note">Nessun conteggio per questa riga.</p></div>`;
    const per = row.total / n;
    const cells = [];
    for (const k of keys) {
      for (let j = 0; j < (figs[k] || 0); j++) {
        const sp = merged ? null : specs.get(`${rd.id}|${k}`);
        const mark = sp ? (sp.ratio >= 1 ? "up" : "down") : "";
        // One tab stop per category (its first figure), not one per figure.
        cells.push(`<span class="cv-fig${mark ? ` ${mark}` : ""}" tabindex="${j ? -1 : 0}" role="img" data-k="${esc(k)}" aria-label="${esc(nameOf(k))}"></span>`);
      }
    }
    // Legend: every category, with its share, the Italian share and a chevron for specialists. Categories that
    // round to no figure are still listed (greyed), so nothing silently disappears.
    const legend = keys.map((k) => {
      const sh = row.shares?.[k], us = natShare(k);
      const sp = merged ? null : specs.get(`${rd.id}|${k}`);
      const chev = sp ? `<em class="${sp.ratio >= 1 ? "up" : "down"}" title="${num(sp.ratio, 1)} volte la quota italiana">${sp.ratio >= 1 ? "▲" : "▼"}</em>` : "";
      return `<span class="cv-cz-k${figs[k] ? "" : " zero"}" data-k="${esc(k)}" title="${esc(nameOf(k))}: ${sh != null ? pct(sh, 1) : "–"}${us != null ? ` (Italia ${pct(us, 1)})` : ""}${figs[k] ? "" : ". Arrotondata, non fa nessuna figura."}"><i style="background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}"></i>${esc(shortOf(k))} <small>${sh != null ? pct(sh, 0) : "–"}</small>${chev}</span>`;
    }).join("");
    // Italian comparison bar (shares), aligned with the figures' order.
    const usBar = nat[rd.id]?.shares ? `<div class="cv-cz-us" title="Composizione in Italia, stesso ordine"><span>ITA</span><div>${keys.map((k) => {
      const s = nat[rd.id].shares[k] || 0;
      return s > 0 ? `<i style="flex:${s};background:${esc(CATEGORY_COLOR[rd.id]?.[k] || "#888")}" title="${esc(SHORT[rd.id]?.[k] || k)}: ${pct(s, 1)} in Italia"></i>` : "";
    }).join("")}</div></div>` : "";
    const cap = `Ogni figura ≈ ${compact(per)} ${rd.noun[1]} · ${compact(row.total)}${rd.totalNoun ? ` ${rd.totalNoun}` : ""} in tutto${rd.n && !row.figures ? " · arrotondato qui" : ""}`;
    const extra = rd.id === "age" && med != null ? ` · età mediana ${num(med, 1)}${usMed != null ? ` (Italia ${num(usMed, 1)})` : ""}` : "";
    return `<div class="cv-cz-row" data-row="${rd.id}" style="--n:${n}">${head}
      <div class="cv-figs" role="group" aria-label="${esc(rd.title)}: ${keys.filter((k) => figs[k]).map((k) => `${figs[k]} su ${n} ${SHORT[rd.id]?.[k] || k}`).join(", ")}">${cells.join("")}</div>
      ${usBar}
      <div class="cv-cz-out" aria-live="polite" data-default="${esc(cap + extra)}">${esc(cap + extra)}</div>
      <div class="cv-cz-legend">${legend}</div>
    </div>`;
  }).join("");

  const unreliable = row0.reliable === false
    ? `<p class="cv-warn">Città piccola: qui i margini di errore sono ampi, leggi queste figure come indicative.</p>` : "";
  return `
    <div class="cv-cz-top">
      ${chip(med, usMed, (v) => num(v, 1), "età mediana", "Età mediana dei residenti (ISTAT, 1° gennaio)")}
      ${chip(ba, usBa, (v) => pct(v, 0), `laureati 25-64, ${eduCensus ? 2024 : 2023}`, eduCensus
        ? "Residenti di 25-64 anni con una laurea o un titolo superiore (ISTAT, censimento permanente 2024). Il pannello della città usa gli indicatori comunali ISTAT 2023, per questo il valore può differire di poco."
        : "Residenti di 25-64 anni con una laurea o un titolo superiore (indicatori comunali ISTAT 2023).")}
      ${chip(fb, usFb, (v) => pct(v, 0), "nati all'estero", "Residenti nati in un altro paese (censimento 2021, quota della provincia)")}
    </div>
    ${great}
    ${unreliable}
    <div class="cv-cz${row0.reliable === false ? " unreliable" : ""}">${rows}</div>
    <p class="cv-note">${esc(data.vintage || "")}. ${esc(data.rule?.text || "Le figure sono arrotondate col metodo dei resti più grandi, così ogni riga torna esatta.")} Passa sopra o tocca una figura per la sua quota. ▲▼ = almeno ${num(data.rule?.specialist_high ?? 1.5, 1)} volte o al massimo ${num(data.rule?.specialist_low ?? 0.67, 2)} volte la quota italiana.</p>`;
}

/** Paint the figure canvases and wire the read-outs. */
export function mountCitizens(host, m, data) {
  if (!host || !data?.cities?.[m.city.id]) return;
  const row0 = data.cities[m.city.id];
  const nat = data.national || {};
  const dpr = Math.min(3, Math.max(1, Math.round((devicePixelRatio || 1) * 2) / 2));
  const paintAll = () => {
    host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
      const rid = rowEl.dataset.row;
      rowEl.querySelectorAll(".cv-fig").forEach((el) => {
        const src = figureCanvas(rid, el.dataset.k, 36, dpr);
        const cv = document.createElement("canvas");
        cv.width = src.width;
        cv.height = src.height;
        cv.getContext("2d").drawImage(src, 0, 0);
        el.replaceChildren(cv);
      });
    });
    const g = host.querySelector("[data-great]");
    if (g) {
      const [rid, k] = g.dataset.great.split("|");
      const src = figureCanvas(rid, k, 36, dpr);
      const cv = document.createElement("canvas");
      cv.width = src.width;
      cv.height = src.height;
      cv.getContext("2d").drawImage(src, 0, 0);
      g.replaceChildren(cv);
    }
  };
  paintAll();
  // Once the citizen painter (render/art/people.js) loads, repaint the figures.
  loadPainter().then(() => { if (host.isConnected) paintAll(); });

  host.querySelectorAll(".cv-cz-row[data-row]").forEach((rowEl) => {
    const rid = rowEl.dataset.row;
    const rd = ROWS.find((r) => r.id === rid);
    const row = row0[rid];
    const out = rowEl.querySelector(".cv-cz-out");
    if (!rd || !row || !out) return;
    const show = (k) => {
      rowEl.querySelectorAll("[data-k]").forEach((el) => el.classList.toggle("lit", el.dataset.k === k));
      rowEl.classList.toggle("focus", !!k);
      if (!k) {
        out.textContent = out.dataset.default;
        out.classList.remove("on");
        return;
      }
      const sh = row.shares?.[k], us = nat[rid]?.shares?.[k];
      out.innerHTML = `${esc(sentence(rid, k, sh, us, m.city.name, rd))}<small>${sh != null ? pct(sh, 1) : "–"} qui${us != null ? ` · ${pct(us, 1)} in Italia` : ""}${row.counts?.[k] != null ? ` · ≈${compact(row.counts[k])} persone` : ""}</small>`;
      out.classList.add("on");
    };
    let pinned = null;
    rowEl.addEventListener("pointerover", (e) => {
      const el = e.target.closest("[data-k]");
      if (el && rowEl.contains(el)) show(el.dataset.k);
    });
    rowEl.addEventListener("pointerleave", () => show(pinned));
    rowEl.addEventListener("focusin", (e) => {
      const el = e.target.closest("[data-k]");
      if (el) show(el.dataset.k);
    });
    rowEl.addEventListener("focusout", () => show(pinned));
    // A tap pins the category (phones have no hover); another tap on it lets go.
    rowEl.addEventListener("click", (e) => {
      const el = e.target.closest("[data-k]");
      if (!el) return;
      pinned = pinned === el.dataset.k ? null : el.dataset.k;
      show(pinned);
    });
  });
}
