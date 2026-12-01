// City View "Districts": the metro's real industry specialisation (districts.json, BLS QCEW) as strategy-game
// districts, plus the Encampment tier from military.json (installations + armed-forces residents).
//
//   cityDistricts(ddata, mil, id) → [district]   the metro's districts, strongest first, each with what the dock and
//                                                the map plaques need ({id, name, short, color, icon, lq, emp, …})
//   badgeOf(ddata, id) → {label, text, color, icon, district} | null | undefined   the city-type badge
//   districtsHtml(m, ddata, mil) → HTML          the section body
//   badgeHtml(m, ddata) → HTML                   the header badge
import { esc, int, pct, num } from "../../format.js";
import { compact, money } from "./fmt.js";
import { icon } from "../../ui/icon.js";
import { hasIcon } from "../../icons.js";

// Icons the district catalog names (d-*) are not drawn yet; until they are, a near icon from the set stands in,
// and canvas plaques without any icon get the letter in `mark`.
const FALLBACK = {
  campus: ["y-science", "🎓"], commercial_hub: ["i-finance", "💰"], industrial_zone: ["i-manufacturing", "🏭"],
  harbor: ["i-transportation", "⚓"], theater_square: ["i-arts", "🎭"], entertainment_complex: ["i-accommodation", "🎡"],
  aerodrome: ["i-transportation", "✈️"], government_plaza: ["i-public_admin", "🏛"], encampment: [null, "⛺"],
  aqueduct: ["i-utilities", "💧"],
};
const SHORT = {
  campus: "Campus", commercial_hub: "Finanza", industrial_zone: "Industria", harbor: "Porto", theater_square: "Teatri",
  entertainment_complex: "Svago", aerodrome: "Aeroporto", government_plaza: "Governo", encampment: "Accampamento",
  aqueduct: "Acquedotto",
};
const TIER = { garrison: "Presidio", fortress: "Fortezza" };

// Italian names of the districts and city types. districts.json may carry them already; when it still has the
// English ones (the original catalog), these take their place.
const NAME_IT = {
  campus: "Campus universitario", commercial_hub: "Centro finanziario", industrial_zone: "Zona industriale", harbor: "Porto",
  theater_square: "Piazza dei teatri", entertainment_complex: "Distretto del divertimento", aerodrome: "Aeroporto",
  government_plaza: "Piazza del governo", encampment: "Accampamento", aqueduct: "Acquedotto e diga",
};
const NAME_EN = new Set(["Campus", "Commercial hub", "Industrial zone", "Harbor", "Theater square", "Entertainment complex",
  "Aerodrome", "Government plaza", "Encampment", "Aqueduct & dam"]);
const BADGE_IT = {
  "Tech city": "Città della tecnologia", "Silicon city": "Città della tecnologia", "Knowledge city": "Città della tecnologia",
  "Research city": "Città della tecnologia", "College town": "Città universitaria", "Finance city": "Città della finanza",
  "Finance capital": "Città della finanza", "Insurance city": "Città della finanza", "Factory town": "Città industriale",
  "Steel town": "Città industriale", "Motor city": "Città industriale", "Pharma city": "Città industriale",
  "Refinery town": "Città industriale", "Oil town": "Città industriale", "Port city": "Città portuale",
  "Arts city": "Città dell'arte", "Film capital": "Città dell'arte", "Media city": "Città dell'arte",
  "Resort city": "Città turistica", "Casino city": "Città turistica", "Air hub": "Snodo aereo", "Aerospace city": "Snodo aereo",
  "Space city": "Snodo aereo", "Government town": "Città di governo", "Seat of government": "Città di governo",
  "Military town": "Città militare", "Utility town": "Città dell'energia", "Capital city": "Capitale",
};
const BADGE_BY_DISTRICT = {
  campus: "Città della tecnologia", commercial_hub: "Città della finanza", industrial_zone: "Città industriale",
  harbor: "Città portuale", theater_square: "Città dell'arte", entertainment_complex: "Città turistica",
  aerodrome: "Snodo aereo", government_plaza: "Città di governo", encampment: "Città militare", aqueduct: "Città dell'energia",
};
const DESC_IT = {
  campus: "Università: iscritti alla sede principale (MUR USTAT) e fondi UE alla ricerca (CORDIS).",
  commercial_hub: "Servizi avanzati, finanza e imprese: i sistemi locali urbani ad alta specializzazione e plurispecializzati dell'ISTAT.",
  industrial_zone: "Manifattura: i sistemi locali del made in Italy e dell'industria pesante dell'ISTAT, per settore prevalente.",
  harbor: "Porti: merci movimentate (Eurostat, trasporto marittimo ISTAT) e sistemi locali dei porti e della cantieristica.",
  theater_square: "Cultura: musei, monumenti e aree archeologiche statali e i loro visitatori (MiC).",
  entertainment_complex: "Turismo: i sistemi locali turistici dell'ISTAT.",
  aerodrome: "Aviazione: aeroporti e passeggeri (Eurostat, arrivi più partenze).",
  government_plaza: "Governo: la sede di una regione, o di quello nazionale a Roma.",
  encampment: "Difesa: installazioni e poligoni militari nella città (OpenStreetMap, vedi il livello Forze armate).",
  aqueduct: "Acqua ed energia: grandi centrali idroelettriche e grandi invasi (JRC, grandi dighe MIT).",
};
const RULE_IT = "I distretti si basano su prove pubblicate, non sui posti di lavoro: i dati ISTAT per settore e sistema locale non erano leggibili, quindi non c'è un quoziente di localizzazione. Porto: un porto merci nella città (Eurostat). Aeroporto: almeno 1 milione di passeggeri. Campus: iscritti all'università (MUR USTAT, sede principale) pari ad almeno il 5% dei residenti, o una delle 20 università con più fondi UE alla ricerca. Piazza del governo: capoluogo di regione o Roma. Accampamento: una città con installazioni militari sulla mappa. Piazza dei teatri: siti statali con almeno 500.000 visitatori (MiC). Acquedotto e diga: una centrale idroelettrica di almeno 200 MW o invasi di almeno 50 milioni di m³. Zona industriale, Distretto del divertimento e Centro finanziario: il gruppo di specializzazione ISTAT del sistema locale. Al massimo 5 distretti per città, ordinati per la forza delle prove; il tipo di città è il gruppo di specializzazione ISTAT, Roma è la Capitale.";
const isEnglish = (s) => typeof s === "string" && /\b(the|and|of|with|their)\b/.test(s);
const descOf = (id, c) => (isEnglish(c?.description) || !c?.description ? DESC_IT[id] || c?.description || "" : c.description);
const districtName = (id, c) => (!c?.name || NAME_EN.has(c.name) ? NAME_IT[id] || c?.name || id : c.name);
function badgeLabel(b) {
  const l = b?.label;
  if (!l) return BADGE_BY_DISTRICT[b?.district] || "";
  if (BADGE_IT[l]) return BADGE_IT[l];
  return /\b(city|town|capital|hub)\b/i.test(l) ? BADGE_BY_DISTRICT[b.district] || l : l;
}

const catCache = new WeakMap();
function catalog(ddata) {
  let m = catCache.get(ddata);
  if (!m) catCache.set(ddata, (m = new Map((ddata?.catalog || []).map((c) => [c.id, c]))));
  return m;
}

export function iconFor(id, cat) {
  if (cat?.icon && hasIcon(cat.icon)) return cat.icon;
  const f = FALLBACK[id]?.[0];
  return f && hasIcon(f) ? f : null;
}

const instCache = new WeakMap();
function installationsById(mil) {
  let m = instCache.get(mil);
  if (!m) instCache.set(mil, (m = new Map((mil?.installations || []).map((i) => [i.id, i]))));
  return m;
}

/**
 * The metro's districts: districts.json entries (strongest first), with military.json's Encampment merged in (its
 * tier label; added at the end when only military.json has one).
 */
export function cityDistricts(ddata, mil, id) {
  const cat = catalog(ddata);
  const row = ddata?.cities?.[id] || null;
  const mc = mil?.cities?.[id] || null;
  const out = [];
  for (const d of row?.districts || []) {
    const c = cat.get(d.id) || {};
    const spec = d.via === "specialty" && d.sub;
    out.push({
      ...d, name: districtName(d.id, c), color: c.color || "#5a6a7a", icon: iconFor(d.id, c), emoji: FALLBACK[d.id]?.[1] || "◆",
      cat: c, subName: d.sub ? c.sub?.[d.sub] || ddata.industries?.[d.sub]?.title || d.sub : null,
      // The map plaque: a speciality-qualified district is labelled by that speciality (its own LQ is the reason).
      short: spec ? c.sub?.[d.sub] || SHORT[d.id] : SHORT[d.id] || districtName(d.id, c),
      mapLq: spec ? d.sub_lq : d.lq,
      military: d.id === "encampment" ? mc : null,
    });
  }
  if (mc && !out.some((d) => d.id === "encampment")) {
    const c = cat.get("encampment") || {};
    out.push({
      id: "encampment", name: districtName("encampment", c), color: c.color || "#8a4a3a", icon: iconFor("encampment", c), emoji: "⛺",
      cat: c, lq: null, emp: null, short: TIER[mc.tier] || "Accampamento", mapLq: null, military: mc, militaryOnly: true,
    });
  }
  for (const d of out) {
    if (d.military) d.tierLabel = TIER[d.military.tier] || d.military.tier;
  }
  return out;
}

/** The city-type badge; undefined while districts.json is loading, null when there is none. */
export function badgeOf(ddata, id) {
  if (!ddata) return ddata; // undefined (loading) or null (missing)
  const row = ddata.cities?.[id];
  if (!row) return null;
  if (!row.badge) return { label: "Economia varia", text: "Nessun distretto supera la regola: nessun gruppo di settori spicca.", color: "#6a7484", icon: null, district: null };
  const c = catalog(ddata).get(row.badge.district) || {};
  return { ...row.badge, label: badgeLabel(row.badge), color: c.color || "#6a7484", icon: iconFor(row.badge.district, c), emoji: FALLBACK[row.badge.district]?.[1] };
}

export function badgeHtml(m, ddata) {
  const b = badgeOf(ddata, m.city.id);
  if (!b) return "";
  return `<span class="cv-type${b.district ? "" : " plain"}" style="--tc:${esc(b.color)}" title="Tipo di città: ${esc(b.text || b.label)}${ddata.year ? ` (${esc(String(ddata.year))})` : ""}">
    <span class="cv-type-ic">${icon(b.icon, b.emoji || "◆", { size: 13 })}</span>${esc(b.label)}</span>`;
}

const ge = (lb) => (lb ? "≥" : "");
const signed = (x) => (x == null ? "–" : `${x >= 0 ? "+" : "−"}${num(Math.abs(x * 100), 1)}%`);

function lqTag(lq, lb, tip) {
  if (lq == null) return "";
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(tip || `Quoziente di localizzazione: ${num(lq, 2)} volte la quota nazionale di occupati`)}">×${ge(lb)}${num(lq, 1)}</span>`;
}

function districtCard(d, row, ddata, mil) {
  const nat = ddata?.national || {};
  const c = d.cat || {};
  const lb = !!d.lower_bound;
  const supTip = lb ? ` Il dato manca in parte per ${d.suppressed} comun${d.suppressed === 1 ? "e" : "i"} del sistema, quindi è un minimo.` : "";
  const facts = [];
  if (d.emp != null) {
    facts.push(`<div><span>Addetti</span><b>${ge(lb)}${compact(d.emp)}</b><small>${d.share != null ? `${pct(d.share, 1)} della città` : ""}</small></div>`);
  }
  if (d.avg_pay != null) {
    facts.push(`<div><span>Paga media</span><b>${money(d.avg_pay)}</b><small>${row?.avg_pay != null ? `città ${money(row.avg_pay)}` : ""}</small></div>`);
  }
  if (d.evidence) facts.push(`<div class="cv-dc-ev" style="grid-column:1/-1"><span>Prova</span><b style="font-weight:600">${esc(d.evidence)}</b></div>`);
  if (d.strength != null && d.via !== "evidence") {
    facts.push(`<div title="Addetti in più rispetto alla norma nazionale: addetti − addetti ÷ quoziente (così si ordinano i distretti)"><span>Sopra la norma</span><b>${ge(lb)}${compact(Math.max(0, d.strength))}</b><small>addetti</small></div>`);
  }
  let spec = "";
  if (d.sub && d.subName) {
    // the speciality's own withheld flag (districts.json sub_lower_bound; older files: the top-industries row)
    const slb = d.sub_lower_bound ?? !!(row?.top || []).find((t) => t.naics === d.sub)?.lower_bound;
    spec = `<p class="cv-dc-sub">${d.via === "specialty" ? "Entra grazie a" : d.via === "evidence" ? "Specializzazione" : "Specialità più forte"}: <b>${esc(d.subName)}</b> ${lqTag(d.sub_lq, slb, slb ? `Quoziente di localizzazione: almeno ${num(d.sub_lq, 2)} volte la quota nazionale (il dato manca in parte, quindi è un minimo)` : undefined)}${
      d.sub_emp != null ? ` <small>${ge(slb)}${compact(d.sub_emp)} addetti</small>` : ""}${
      d.via === "specialty" && d.lq != null ? `<br><small>I settori del distretto nel loro insieme sono ${num(d.lq, 2)} volte la quota nazionale; questa specialità da sola supera la regola.</small>` : ""}</p>`;
  }
  let milHtml = "";
  if (d.military) {
    const mc = d.military;
    const inst = installationsById(mil);
    const names = (mc.installations || []).map((i) => inst.get(i)?.name).filter(Boolean);
    milHtml = `<div class="cv-dc-mil">
      <p><b>${esc(d.tierLabel)}</b>${mc.naval ? " (navale)" : ""}${mc.armed_forces != null ? `: ${int(mc.armed_forces)} residenti nelle forze armate${mc.share != null ? `, ${pct(mc.share, mc.share < 0.01 ? 2 : 1)} dei residenti` : ""}`
        : mc.land_km2 != null ? `: ${mc.land_km2 < 10 ? num(mc.land_km2, 1) : int(mc.land_km2)} km² di terreno militare${mc.land_share != null ? `, ${pct(mc.land_share, mc.land_share < 0.01 ? 2 : 1)} della superficie della città` : ""} (OpenStreetMap; il personale non è pubblicato in Italia)` : ""}.</p>
      ${names.length ? `<p class="cv-dc-inst">${names.slice(0, 5).map((n) => `<span>${esc(n)}</span>`).join("")}${
        mc.installation_count > Math.min(5, names.length) ? `<small>e altre ${mc.installation_count - Math.min(5, names.length)}</small>` : ""}</p>` : ""}
    </div>`;
  }
  const caveat = c.caveat ? `<p class="cv-dc-cav">${esc(c.caveat)}</p>` : "";
  const title = d.militaryOnly ? `${esc(d.name)} · ${esc(d.tierLabel)}` : d.military ? `${esc(d.name)} · ${esc(d.tierLabel)}` : esc(d.name);
  return `<div class="cv-dc" style="--dc:${esc(d.color)}" title="${esc(descOf(d.id, c))}${esc(supTip)}">
    <div class="cv-dc-h"><span class="cv-dc-hex">${icon(d.icon, d.emoji, { size: 18 })}</span>
      <div class="cv-dc-t"><b>${title}</b><small>${esc(descOf(d.id, c))}</small></div>
      ${d.lq != null ? lqTag(d.lq, lb, `Quoziente di localizzazione: la quota di occupati della città in questi settori è ${num(d.lq, 2)} volte quella nazionale.${supTip}`) : ""}</div>
    ${facts.length ? `<div class="cv-dc-f">${facts.join("")}</div>` : ""}
    ${spec}${milHtml}${caveat}
  </div>`;
}

function topTable(row, ddata) {
  const top = row?.top || [];
  if (!top.length) return "";
  const max = Math.max(...top.map((t) => t.lq || 0), 1);
  const hasPay = top.some((t) => t.avg_pay != null), hasYear = top.some((t) => t.oty_pct != null);
  return `<h4 class="cv-h4">Settori più specializzati <span class="muted">per quoziente di localizzazione</span></h4>
  <div class="cv-top${hasPay || hasYear ? "" : " cv-top-3"}" role="table" aria-label="Settori più specializzati">
    <div class="cv-top-r cv-top-hd" role="row"><span role="columnheader">Settore</span><span role="columnheader">Addetti</span><span role="columnheader">×ITA</span>${hasPay ? `<span role="columnheader">Paga</span>` : ""}${hasYear ? `<span role="columnheader">1 anno</span>` : ""}</div>
    ${top.map((t) => {
      const title = ddata.industries?.[t.naics]?.title || `ATECO ${t.naics}`;
      const lb = !!t.lower_bound;
      return `<div class="cv-top-r" role="row" title="${esc(title)} (${esc(t.naics)})${lb ? `. Un minimo: il dato manca per ${t.suppressed} comun${t.suppressed === 1 ? "e" : "i"} del sistema.` : ""}">
        <span role="cell" class="cv-top-n">${esc(title)}<i style="width:${((Math.log(1 + (t.lq || 0)) / Math.log(1 + max)) * 100).toFixed(1)}%"></i></span>
        <span role="cell">${ge(lb)}${compact(t.emp)}</span>
        <span role="cell"><b>${t.lq != null ? `${ge(lb)}${num(t.lq, 1)}` : "–"}</b></span>
        ${hasPay ? `<span role="cell">${money(t.avg_pay)}</span>` : ""}
        ${hasYear ? `<span role="cell" class="${t.oty_pct == null ? "" : t.oty_pct >= 0 ? "good" : "bad"}">${signed(t.oty_pct)}</span>` : ""}</div>`;
    }).join("")}
  </div>`;
}

/** The Districts section body. ddata: districts.json (undefined while loading, null when missing). */
export function districtsHtml(m, ddata, mil) {
  if (ddata === undefined) return `<p class="muted cv-note">Caricamento dei distretti…</p>`;
  if (!ddata) return `<p class="muted cv-note">I distretti non sono ancora disponibili per l'Italia.</p>`;
  const id = m.city.id;
  const row = ddata.cities?.[id] || null;
  const list = cityDistricts(ddata, mil, id);
  const b = badgeOf(ddata, id);
  let lead;
  if (!row) {
    lead = `<p class="cv-lead">Per i comuni di ${esc(m.city.name)} non ci sono occupati per settore, quindi la città non ha distretti.</p>`;
  } else {
    const cnt = row.counties ? ` in ${row.counties[0]} comun${row.counties[0] === 1 ? "e" : "i"} su ${row.counties[1]}` : "";
    lead = row.emp == null
      ? `<p class="cv-lead">${b?.district ? `<b class="cv-type-l" style="--tc:${esc(b.color)}">${esc(b.label)}</b> · ${esc(b.text || "")}. ` : ""}${
        row.group_name ? `Gruppo di specializzazione ISTAT: ${esc(row.group_name)}.` : ""}</p>`
      : `<p class="cv-lead">${b?.district ? `<b class="cv-type-l" style="--tc:${esc(b.color)}">${esc(b.label)}</b> · ${esc(b.text || "")}. ` : ""}${
      int(row.emp)} addetti delle imprese contati${esc(cnt)}${row.avg_pay != null ? `, paga media ${money(row.avg_pay)}${ddata.national?.avg_pay != null ? ` (Italia ${money(ddata.national.avg_pay)})` : ""}` : ""}.</p>`;
  }
  const cards = list.length
    ? `<div class="cv-dcs">${list.map((d) => districtCard(d, row, ddata, mil)).join("")}</div>`
    : row ? `<p class="muted cv-note">Qui nessun distretto supera la regola: gli occupati della città sono distribuiti come quelli italiani.</p>` : "";
  const milRule = mil?.rule && list.some((d) => d.military) ? `<p><b>Livello dell'accampamento</b>: ${esc(mil.rule)}</p>` : "";
  return `${lead}
    ${cards}
    ${topTable(row, ddata)}
    <div class="cv-schematic">
      <p><b>◆ Sulla mappa</b> ogni distretto è una targa su un esagono della città. Porti, aeroporti, università, basi e dighe stanno sull'esagono libero più vicino al luogo vero; gli altri (specializzazione ISTAT, capoluogo) vicino al centro, in posizione schematica.</p>
    </div>
    <details class="cv-more cv-rule"><summary>Come si scelgono i distretti</summary>
      <p>${esc(isEnglish(ddata.rule?.text) ? RULE_IT : ddata.rule?.text || "")}</p>${isEnglish(mil?.rule) ? "" : milRule}
    </details>
    <p class="cv-note">${esc(ddata.vintage || "")}.${list.some((d) => d.lq != null) ? " ×N = quoziente di localizzazione; ≥ = un minimo (il dato manca per qualche comune)." : ""}${
      mil && list.some((d) => d.military) ? ` Livello dell'accampamento: ${esc(typeof mil.vintage === "object" ? Object.values(mil.vintage).filter((v) => typeof v === "string").join("; ") : mil.vintage || "")}.` : ""}</p>`;
}
