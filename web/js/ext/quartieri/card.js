// HTML of the fixed card of the Quartieri view: the zone card and the comune card (medians and ranking).
import { esc } from "../../format.js";
import { FASCIA, n0, n1 } from "./names.js";
import { riquadroSostieni } from "../custodi/sostieni.js";
import { MISURA, INCOME_NOTE, NO_ESTIMATE, compare, rankOf, rankText, example, sourceRows } from "./metrics.js";

const NOTE = "Quotazioni indicative dell'Agenzia delle Entrate, non prezzi di vendita. Il rendimento è lordo: non toglie tasse, spese e periodi sfitti.";
const dash = "–";
const SRC_INCOME = "Reddito: Ministero dell'Economia e delle Finanze, dichiarazioni IRPEF 2023 per CAP; indirizzi © OpenStreetMap contributors.";

const rng = (a, b, f) => (a && b ? `${f(a)}–${f(b)}` : dash);
const sw = (rgb) => `<i class="qv-dot" style="background:${rgb}"></i>`;

const noEstimate = (ctx) => `${NO_ESTIMATE}${ctx.med.reddito != null ? `; media del comune ${MISURA.reddito.text(ctx.med.reddito)}` : ""}`;

function incomeLine(ctx, q) {
  const w = q.z.w;
  if (!w) return `<p class="qv-inc">Reddito: ${esc(noEstimate(ctx))}.</p>`;
  const [, cap, share] = w;
  return `<p class="qv-inc">${share < 60 ? `Stima da più CAP (prevalente ${cap}, ${share}%)` : `Stima dal CAP ${cap} (${share}% degli indirizzi della zona)`}</p>`;
}

function source(ctx, z) {
  const d = ctx.data;
  const link = z && d.url && z.l
    ? d.url.replace("{cc}", d.cc).replace("{l}", z.l).replace("{s}", d.semestre).replace("{z}", z.z) : null;
  return `<p class="qv-src">Fonte: Agenzia delle Entrate, Osservatorio del Mercato Immobiliare, ${esc(d.vintage)}${
    link ? `. <a href="${esc(link)}" target="_blank" rel="noopener">Scheda ufficiale della zona</a>` : ""}.</p>
    ${ctx.misure.includes("reddito") ? `<p class="qv-src qv-src2">${SRC_INCOME}</p>` : ""}
    <p class="qv-note">${NOTE}</p>`;
}

// the three big numbers; each one picks its measure on the map when pressed
function numbers(ctx, vals, med, withCompare) {
  return `<div class="qv-nums${ctx.misure.length > 3 ? " n4" : ""}" role="group" aria-label="Misura sulla mappa">${ctx.misure.map((m) => {
    const v = vals[m], M = MISURA[m];
    const c = withCompare ? compare(m, v, med[m]) : null;
    return `<button type="button" class="qv-num${ctx.misura === m ? " on" : ""}" data-misura="${m}" aria-pressed="${ctx.misura === m}">
      <span class="k">${M.label}</span>
      <b>${v == null ? dash : M.text(v)}</b>
      <span class="u">${{ prezzo: "al m²", affitto: "al m² al mese", rendimento: "lordo annuo", reddito: "all'anno per contribuente" }[m]}</span>
      ${c ? `<span class="cmp ${c.cls}">${c.text}</span>` : withCompare ? `<span class="cmp">&nbsp;</span>` : `<span class="cmp">${m === "reddito" ? "media" : "mediana"}</span>`}
    </button>`;
  }).join("")}</div>`;
}

export function zoneCard(ctx, q) {
  const z = q.z, med = ctx.med, n = ctx.zones.filter((x) => x.v[ctx.misura] != null).length;
  const single = ctx.zones.length === 1;
  const ranks = ctx.misure.map((m) => [m, rankOf(ctx.stats, m, q.v[m]), ctx.stats[m].vals.length]);
  const cur = ranks.find((r) => r[0] === ctx.misura);
  // The highlighted row is the one the numbers above come from: the reference type, or the row standing in for it.
  const src = sourceRows(z);
  const used = src.price || src.rent || src.ref;
  const rows = (z.rows || []).map((r) => {
    const ref = r === used;
    return `<tr${ref ? ' class="ref"' : ""}><th scope="row">${esc(r[0])}${r[1] !== "NORMALE" ? ` <small>${esc(r[1].toLowerCase())}</small>` : ""}</th>
      <td>${rng(r[2], r[3], n0)}</td><td>${rng(r[4], r[5], n1)}</td></tr>`;
  }).join("");
  const ex = example(q.v.prezzo, q.v.affitto);
  return `<div class="qv-card-in">
    <button type="button" class="qv-link" data-act="comune">‹ Tutte le zone di ${esc(ctx.data.name)}</button>
    <p class="qv-kind">${esc(FASCIA[z.f] || z.f)} · zona OMI ${esc(z.z)}</p>
    <h2 class="qv-zone" tabindex="-1">${esc(q.name)}</h2>
    ${numbers(ctx, q.v, med, !single)}
    ${single ? `<p class="qv-rank">Unica zona di ${esc(ctx.data.name)}: niente confronto con altre zone.</p>`
      : `<p class="qv-rank">${cur[1] ? `<b>${rankText(cur[1], n, ctx.misura)}</b>` : `<b>${MISURA[ctx.misura].label}: dato non disponibile</b>`}<span class="muted">${
        ranks.filter((r) => r[0] !== ctx.misura && r[1]).map((r) => ` · ${rankText(r[1], r[2], r[0])}`).join("")}</span></p>`}
    ${ctx.misura === "reddito" ? incomeLine(ctx, q) : ""}
    ${ex ? `<p class="qv-ex">${ex}</p>` : ""}
    ${rows ? `<h3>Tutte le tipologie</h3>
    <table class="qv-table"><thead><tr><th scope="col">Tipologia</th><th scope="col">Vendita €/m²</th><th scope="col">Affitto €/m² al mese</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="qv-hint">${used && used !== src.ref
      ? `La tipologia di riferimento, ${esc(z.t)}, non ha quotazioni: il valore in alto è quello di ${esc(used[0])}${used[1] !== "NORMALE" ? ` (stato ${esc(used[1].toLowerCase())})` : ""}, in evidenza, usato anche per i colori.`
      : `In evidenza la tipologia di riferimento (${esc(z.t)}): è quella usata per i numeri in alto e per i colori.`}</p>` : ""}
    ${riquadroSostieni("zona")}
    ${source(ctx, z)}
  </div>`;
}

export function comuneCard(ctx) {
  const m = ctx.misura, M = MISURA[m];
  const list = [...ctx.zones].sort((a, b) => {
    const x = a.v[m], y = b.v[m];
    if (x == null || y == null) return (x == null) - (y == null);
    return ctx.dir === "asc" ? x - y : y - x;
  });
  const rows = list.map((q, i) => `<li><button type="button" class="qv-row" data-zona="${esc(q.key)}">
    <span class="r">${q.v[m] == null || list.length === 1 ? "" : ctx.dir === "asc" ? ctx.stats[m].vals.filter((x) => x < q.v[m]).length + 1 : rankOf(ctx.stats, m, q.v[m])}</span>${sw(q.fill)}<span class="n"><b>${esc(q.short)}</b><small>${esc(FASCIA[q.z.f] || q.z.f)} · ${esc(q.z.z)}</small>${
      m === "reddito" && q.v[m] == null ? `<small class="nd">stima non disponibile</small>` : ""}</span>
    <span class="v">${q.v[m] == null ? dash : M.text(q.v[m])}</span></button></li>`).join("");
  return `<div class="qv-card-in">
    <p class="qv-kind">${esc(ctx.data.name)}${ctx.prov ? ` · ${esc(ctx.prov)}` : ""}</p>
    <h2 class="qv-zone" tabindex="-1">${ctx.zones.length === 1 ? "1 zona" : `${ctx.zones.length} zone`} di quotazione</h2>
    <p class="qv-hint">${m === "reddito" ? "Reddito medio stimato per zona; in alto la media del comune." : "Valori mediani del comune."} Scegli una zona sulla mappa o nell'elenco.${m === "reddito" ? `<span class="qv-hint-n">${INCOME_NOTE}</span>` : ""}</p>
    ${numbers(ctx, ctx.med, ctx.med, false)}
    ${ctx.zones.length > 1 ? `<div class="qv-list-head"><h3>Classifica per ${m}</h3>
      <button type="button" class="qv-sort" data-act="sort" aria-label="Ordine della classifica">${ctx.dir === "asc" ? "Dal più basso ▴" : "Dal più alto ▾"}</button></div>` : ""}
    <ol class="qv-list">${rows}</ol>
    ${riquadroSostieni("comune")}
    ${source(ctx, null)}
  </div>`;
}
