// Culture advisor ("Keeper of Wonders"): wonders by published rule (wonders.json), the Faith and Amenities lenses with
// their caveats (counties.json columns), and disasters (disasters.json: FEMA declarations, NOAA billion-dollar events).
import { esc, fin, el as mk, colorScale } from "../core/util.js";
import { int, pct, money, count3 } from "../core/fmt.js";
import { barList, shareBar, histogram } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, mapPicker, sourcesHtml } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox, focusPoint } from "../core/frame.js";

const KIND = {
  natural: { label: "Natura", color: "#6aa84f" },
  monument: { label: "Musei e monumenti", color: "#c25b9a" },
  university: { label: "Università", color: "#4a86d6" },
  landmark: { label: "Monumento simbolo", color: "#e0b54c" },
};
const RULE_TITLE = { national_park: "Parchi nazionali", park_unit: "Musei, monumenti e aree archeologiche statali", research_university: "Università della ricerca", landmark: "Monumenti simbolo" };
// wonders.json and disasters.json may still carry English rule texts and type names: these are their Italian versions.
const english = (s) => typeof s === "string" && /\b(the|of|and|is|are)\b/.test(s);
const itText = (s, it) => (typeof s === "string" && s && !english(s) ? s : it || "");
const RULE_IT = {
  national_park: "I 15 parchi nazionali più estesi tra i 26 italiani, per superficie a terra dentro il perimetro OpenStreetMap (non i perimetri ufficiali). I parchi nazionali italiani non pubblicano i visitatori: per questo sono in ordine di superficie, non di visite.",
  park_unit: "Gli 8 musei, monumenti e aree archeologiche statali con più visitatori nel 2025 (Ministero della Cultura, paganti più gratuiti), al massimo 3 per città. Contano solo i siti statali: i Musei Vaticani e i musei civici o privati non sono nella tabella.",
  research_university: "Le 20 università italiane con più fondi europei per la ricerca: il contributo UE ai loro progetti Horizon 2020 e Horizon Europe (CORDIS), al massimo 2 per città. L'Italia non pubblica la spesa in ricerca di ogni ateneo, quindi contano solo i fondi UE. Le università telematiche sono escluse; gli iscritti sono quelli USTAT 2024/2025.",
  landmark: "Scelti da questo progetto, non ordinati da un dato: 12 monumenti molto noti, tutti patrimonio UNESCO tranne il Duomo di Milano (posizione da Wikidata), al massimo uno per regione, sparsi tra i temi (città, arte, fede, preistoria, architettura rurale, costa). In ordine alfabetico; nessuno ripete un sito già scelto da un'altra regola.",
};
const DIS_TYPE_IT = {
  flood: "Alluvioni e frane", severe_storm: "Maltempo (pioggia, vento, mareggiate)", winter: "Neve, gelo e valanghe", drought: "Siccità e crisi idriche",
  earthquake: "Terremoti e vulcani", fire: "Incendi", other: "Altro (ambientale, tecnologico…)", hurricane: "Uragani",
};
const DIS_COLOR = { hurricane: "#4f9ad6", flood: "#2fa4b8", fire: "#e8774a", severe_storm: "#9a7bc9", winter: "#c9dcef", drought: "#d9a457", earthquake: "#b0703e", other: "#9a9aa8" };
const cost = (o) => o?.cost_eur ?? o?.cost_usd ?? null;

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const disastersP = app.loadData("disasters").catch(() => null); // lazy: only this advisor needs it
  const won = await app.loadData("wonders");
  const { states: stLevel, counties } = data.levels;
  const lensFaith = app.lensById?.get("faith"), lensTrad = app.lensById?.get("faith_tradition");
  const lensAmen = app.lensById?.get("amenities"), lensDis = app.lensById?.get("disasters");

  // --- headline -------------------------------------------------------------------------------------------------
  const wonders = (won?.wonders || []).map((w) => ({ ...w, key: w.id }));
  const byKind = (k) => wonders.filter((w) => w.kind === k).length;
  let adherents = null;
  if (counties) {
    let a = 0, p = 0;
    for (const r of counties.rows) if (fin(r.v.faith) && fin(r.v.population)) { a += (r.v.faith / 100) * r.v.population; p += r.v.population; }
    adherents = p ? (a / p) * 100 : null;
  }
  const tileEl = mk("div");
  el.appendChild(tileEl);
  const drawTiles = (dis) => {
    const N = won?.national || {};
    const byRule = (...ids) => wonders.filter((w) => ids.includes(w.rule)).length;
    tileEl.innerHTML = tiles([
      { label: "Meraviglie", value: int(wonders.length), sub: `${byRule("national_park")} parchi · ${byRule("park_unit")} siti statali · ${byRule("research_university")} università · ${byRule("landmark")} monumenti simbolo` },
      fin(N.park_visits)
        ? { label: "Visite ai parchi", value: count3(N.park_visits), sub: `${N.park_visits_year || ""}` }
        : { label: "Visitatori dei siti statali", value: fin(N.state_site_visitors) ? count3(N.state_site_visitors) : "–", sub: fin(N.state_site_visitors) ? `musei e monumenti statali, ${N.state_site_visitors_year || ""}` : "dato non disponibile per l'Italia" },
      dis?.noaa?.national
        ? { label: "Stati di emergenza", value: int(dis.noaa.national.events), sub: `${dis.noaa.years?.join("–") || ""} · ${money(cost(dis.noaa.national))} assegnati` }
        : { label: "Luoghi di culto", value: fin(adherents) ? adherents.toFixed(1).replace(".", ",") : "–", sub: "ogni 10.000 abitanti (OpenStreetMap)" },
    ]);
  };
  drawTiles(null);

  // --- map colour -----------------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: "terrain",
    options: [
      { value: "terrain", label: "Terreno", lens: () => null },
      ...(lensFaith ? [{ value: "faith", label: "Culto", lens: () => "faith" }] : []),
      ...(lensTrad ? [{ value: "trad", label: "Tradizione", lens: () => "faith_tradition" }] : []),
      ...(lensAmen ? [{ value: "amen", label: "Salute", lens: () => "amenities" }] : []),
      ...(lensDis ? [{ value: "dis", label: "Emergenze", lens: () => "disasters" }] : []),
    ],
  });

  // --- wonders --------------------------------------------------------------------------------------------------
  let wonderBars = [];
  const bubbles = ctx.bubbles("wonders", {
    rMax: 9, minR: 9, alpha: 0.28,
    tip: (b) => `<b>${esc(b.it.short || b.it.name)}</b><br>${esc(RULE_TITLE[b.it.rule] || b.it.kind)} n. ${b.it.rank} · ${esc(metricText(b.it))}${b.it.curated ? `<br><span class="sub">scelto a mano, non ordinato da un dato</span>` : ""}`,
    onHover: (b) => { for (const w of wonderBars) w.setHot(b ? b.key : null); },
    onClick: (b) => flyTo(b.it),
  });
  if (won && wonders.length) {
    const wBody = section(el, { title: "Meraviglie", kicker: "Ognuna scelta da una regola pubblicata", note: "Passa su una meraviglia per trovarla sulla mappa; clicca per volarci. I parchi sono in ordine di superficie, i siti statali di visitatori, le università di fondi europei per la ricerca; i siti UNESCO sono una lista scelta a mano." });
    let kind = "all";
    segmented(wBody, {
      label: "Tipo", value: kind,
      options: [{ value: "all", label: "Tutte" }, ...Object.entries(KIND).filter(([k]) => byKind(k)).map(([k, v]) => ({ value: k, label: v.label }))],
      onChange: (v) => { kind = v; drawWonders(); },
    });
    const wHost = mk("div");
    wBody.appendChild(wHost);
    function drawWonders() {
      wHost.innerHTML = "";
      wonderBars = [];
      const vis = wonders.filter((w) => kind === "all" || w.kind === kind);
      for (const rule of won.rules || []) {
        const list = vis.filter((w) => w.rule === rule.id);
        if (!list.length) continue;
        wHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(RULE_TITLE[rule.id] || rule.id)}</h4><p class="adv-note adv-rule">${esc(itText(rule.text, RULE_IT[rule.id]))}</p>`);
        const host = mk("div");
        wHost.appendChild(host);
        const val = (w) => {
          const m = w.metrics || {};
          if (w.kind === "university") return m.rd_usd ?? m.eu_grants_eur ?? null;
          return m.visits ?? (rule.id === "national_park" ? m.area_km2 : null) ?? null;
        };
        wonderBars.push(barList(host, {
          rank: !rule.curated, compact: true, ariaLabel: RULE_TITLE[rule.id] || rule.id,
          rows: list.map((w) => ({ key: w.key, label: w.short || w.name, full: w.name, sub: stLevel.byKey.get(w.state)?.name || w.state, value: val(w), text: metricText(w), color: KIND[w.kind]?.color })),
          onHover: (r) => {
            const w = r ? wonders.find((x) => x.key === r.key) : null;
            link.hover(w ? { cells: new Set(w.cells && w.cells.length ? w.cells : w.cell != null ? [w.cell] : []), label: w.short || w.name } : null);
            bubbles.setHot(w ? w.key : null);
          },
          onClick: (r) => flyTo(wonders.find((x) => x.key === r.key)),
        }));
      }
      bubbles.set(vis.filter((w) => fin(w.x) && fin(w.y)).map((w) => ({ key: w.key, x: w.x, y: w.y, value: 1, color: KIND[w.kind]?.color || "#ccc", it: w })), { vMax: 1 });
    }
    drawWonders();
    wBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Segni sulla mappa: ${Object.entries(KIND).filter(([k]) => byKind(k)).map(([, v]) => `<i class="dot" style="background:${v.color}"></i>${esc(v.label.toLowerCase())}`).join(" · ")}.</p>`);
  } else el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">Meraviglie: dato non disponibile per l'Italia.</p>`);
  function flyTo(w) {
    if (!w) return;
    if (w.cells && w.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(w.cells) });
      if (b) return frameBox(app, b, { pad: 60, maxScale: 3 });
    }
    focusPoint(app, w.x, w.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- faith ----------------------------------------------------------------------------------------------------
  let faithStates = null;
  if (counties && (lensTrad || lensFaith)) {
    const fBody = section(el, { title: "Fede", kicker: "Luoghi di culto in OpenStreetMap" });
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(lensTrad?.note || lensFaith?.note || "")}</p>`);
    // The tradition share needs a per-comune tradition column; Italy's counties.json has none, so it is skipped.
    if (lensTrad && counties.rows.some((r) => r.v.faith_tradition != null)) {
      const cats = lensTrad.categories || [];
      const catByName = new Map(cats.map((c) => [c.name, c]));
      const popBy = new Map();
      for (const r of counties.rows) {
        const c = catByName.get(r.v.faith_tradition);
        if (c && fin(r.v.population)) popBy.set(c.id, (popBy.get(c.id) || 0) + r.v.population);
      }
      fBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Residenti dei comuni dove ogni tradizione ha più luoghi di culto</h4>`);
      const tradRows = (id) => counties.rows.filter((r) => catByName.get(r.v.faith_tradition)?.id === id);
      shareBar(fBody, {
        parts: cats.map((c) => ({ key: c.id, label: c.name, value: popBy.get(c.id) || 0, color: c.color, text: `${count3(popBy.get(c.id) || 0)} abitanti` })),
        onHover: (p) => link.hover(p ? rowsHighlight(counties, tradRows(p.key), { dim: true, label: p.label }) : null),
        onClick: () => picker.set("trad"),
      });
      fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">«Più luoghi» può voler dire una maggioranza relativa piccola. Clicca per colorare la mappa per tradizione.</p>`);
    } else if (lensTrad) {
      const b = mk("button", "adv-mini");
      b.type = "button";
      b.textContent = "Colora la mappa per tradizione prevalente";
      b.addEventListener("click", () => picker.set("trad"));
      fBody.appendChild(b);
    }
    let order = "most";
    const sRow = mk("div", "adv-row");
    fBody.appendChild(sRow);
    sRow.insertAdjacentHTML("beforeend", `<span class="adv-note" style="margin:0">Regioni per luoghi di culto ogni 10.000 abitanti ≈</span>`);
    segmented(sRow, { label: "Ordine", value: order, options: [{ value: "most", label: "Più" }, { value: "fewest", label: "Meno" }], onChange: (v) => { order = v; drawFaith(); } });
    const sHost = mk("div");
    fBody.appendChild(sHost);
    const fMax = Math.max(1, ...stLevel.rows.map((r) => (fin(r.v.faith) ? r.v.faith : 0)));
    const fColor = colorScale({ type: "seq", domain: [0, fMax], ramp: lensFaith?.ramp });
    function drawFaith() {
      sHost.innerHTML = "";
      const list = stLevel.rows.filter((r) => fin(r.v.faith)).sort((a, b) => (order === "most" ? b.v.faith - a.v.faith : a.v.faith - b.v.faith)).slice(0, 10);
      if (!list.length) { sHost.innerHTML = `<p class="adv-empty">Dato non disponibile per l'Italia.</p>`; return; }
      faithStates = barList(sHost, {
        rank: true, compact: true, max: fMax, ariaLabel: "Regioni per luoghi di culto ogni 10.000 abitanti",
        rows: list.map((r) => ({ key: r.key, label: r.name, value: r.v.faith, text: r.v.faith.toFixed(1).replace(".", ","), color: fColor(r.v.faith) })),
        onHover: (x) => link.hover(x ? rowsHighlight(stLevel, [stLevel.byKey.get(x.key)], { dim: true }) : null),
        onClick: (x) => { picker.set("faith"); stLevel.focus(stLevel.byKey.get(x.key)); },
      });
    }
    drawFaith();
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">I valori delle regioni sono medie dei comuni pesate per abitanti (≈). Contano gli edifici mappati, non i fedeli.</p>`);
  }

  // --- amenities ------------------------------------------------------------------------------------------------
  let amenHist = null, amenTable = null;
  if (counties && lensAmen) {
    const aBody = section(el, { title: "Salute", kicker: "BES ISTAT, dato della provincia" });
    aBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(lensAmen.note || "")}</p><p class="adv-note">${esc(lensAmen.description || "")}</p>`);
    const rows = counties.rows.filter((r) => fin(r.v.amenities));
    const aColor = colorScale({ type: "seq", domain: lensAmen.domain || [85, 120], ramp: lensAmen.ramp });
    amenHist = histogram(aBody, {
      values: rows.map((r) => ({ key: r.key, v: r.v.amenities })), bins: 30, domain: lensAmen.domain ? [lensAmen.domain[0] - 10, lensAmen.domain[1] + 10] : undefined,
      fmt: (v) => v.toFixed(0), unitLabel: "comuni", label: "Istogramma dell'indice di salute dei comuni",
      colorOf: (v) => aColor(v), markers: [{ v: 100, label: "provincia media" }],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    amenTable = createTable(aBody, {
      caption: "Comuni per indice di salute", rank: true, maxHeight: 240, search: "Cerca un comune",
      rows: rows.filter((r) => (r.v.population || 0) >= 50000),
      columns: [
        { key: "name", label: "Comune", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "amenities", label: "Indice", value: (r) => r.v.amenities, text: (r) => r.v.amenities.toFixed(1).replace(".", ","), bar: { max: 130, color: "rgba(126,207,142,.3)" } },
        ...(rows.some((r) => fin(r.v.mhlth)) ? [{ key: "mhlth", label: "Disagio", short: "Disagio mentale", value: (r) => r.v.mhlth, text: (r) => pct(r.v.mhlth) }] : []),
        ...(rows.some((r) => fin(r.v.uninsured)) ? [{ key: "uninsured", label: "Fuori regione", short: "Ricoveri fuori regione", value: (r) => r.v.uninsured, text: (r) => pct(r.v.uninsured), title: "Ricoveri ospedalieri in un'altra regione (dato della provincia)", hideBelow: 400 }] : []),
        ...(rows.some((r) => fin(r.v.loneliness)) ? [{ key: "loneliness", label: "Solitudine", value: (r) => r.v.loneliness, text: (r) => pct(r.v.loneliness), hideBelow: 400 }] : []),
      ],
      sort: { key: "amenities", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    aBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Comuni con più di 50.000 abitanti. L'indice è della provincia: tutti i comuni di una provincia hanno lo stesso valore.</p>`);
  }

  // --- disasters (lazy) -----------------------------------------------------------------------------------------
  const dSec = section(el, { title: "Calamità", kicker: "Stati di emergenza nazionali (Protezione civile)" });
  dSec.innerHTML = `<p class="adv-loading">Leggo le delibere di emergenza…</p>`;
  const srcEl = mk("div");
  el.appendChild(srcEl);
  const drawSources = (dis) => {
    srcEl.innerHTML = sourcesHtml(data, [...(Array.isArray(won?.sources) ? won.sources : []), "osm_culto", "istat_bes", ...(Array.isArray(dis?.sources) ? dis.sources : [])], [
      `Fede: ${esc(lensFaith?.note || "conta gli edifici mappati, non i fedeli.")}`,
      `Salute: ${esc(lensAmen?.note || "dato provinciale, misura esiti di salute, non la felicità.")}`,
      "Uno stato di emergenza è un atto amministrativo del Consiglio dei ministri, non una misura dei danni; le delibere nominano regioni e province, mai i comuni, quindi un comune conta una dichiarazione anche se l'emergenza ha toccato solo una parte della sua provincia o regione.",
      "I costi sono i fondi assegnati dalle delibere (e dalle integrazioni successive) per soccorsi, servizi e lavori urgenti, in euro correnti: non sono i danni. Le cifre delle regioni lasciano fuori le emergenze dichiarate per più regioni insieme, quelle nazionali le includono: non si sommano.",
      "I parchi nazionali non pubblicano visitatori e sono in ordine di superficie; i siti statali sono in ordine di visitatori; i siti UNESCO sono una scelta editoriale.",
      "Per le università contano solo i fondi europei della ricerca (CORDIS), non i fondi nazionali né i bilanci degli atenei.",
    ]);
  };
  drawSources(null);
  let dState = null, dCounty = null;
  // The disaster records arrive after the rest of the dashboard is up (the view may be gone by then).
  disastersP.then((dis) => {
    if (!active()) return;
    if (!dis) dSec.innerHTML = `<p class="adv-empty">Calamità: dato non disponibile per l'Italia.</p>`;
    else drawDisasters(dis);
    drawTiles(dis);
    drawSources(dis);
  });

  function drawDisasters(D) {
    dSec.innerHTML = "";
    const fema = D.fema || {}, noaa = D.noaa || {};
    dSec.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">Una dichiarazione è un atto amministrativo che sblocca fondi nazionali, non una misura dei danni.</p><p class="adv-note">${esc(itText(fema.rule, "Gli stati di emergenza nazionali deliberati dal Consiglio dei ministri dal 2013 (tabelle del Dipartimento della Protezione civile), uno per delibera: proroghe e nuovi stanziamenti della stessa emergenza non contano di nuovo. Un comune eredita le dichiarazioni della sua provincia, o della sua regione quando la delibera non nomina province. Le emergenze per tutto il territorio nazionale (COVID-19, profughi ucraini, sbarchi) sono escluse."))}</p>`);
    // County rows by geoid.
    const cols = fema.counties?.columns || [];
    const ci = Object.fromEntries(cols.map((k, j) => [k, j]));
    const cRows = new Map((fema.counties?.rows || []).map((r) => [r[ci.geoid], r]));
    const types = fema.types || [];
    const nat = {};
    for (const s of Object.values(fema.states || {})) for (const [k, v] of Object.entries(s.by_type || {})) nat[k] = (nat[k] || 0) + (v || 0);
    const natTotal = Object.values(fema.states || {}).reduce((a, s) => a + (s.total || 0), 0);
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${int(natTotal)} stati di emergenza dal ${esc((fema.window || [])[0]?.slice(0, 4) || "2013")}, per tipo (contati per regione)</h4>`);
    const typeCounties = (id) => counties ? counties.rows.filter((r) => { const x = cRows.get(r.key); return x && x[ci[id]] > 0; }) : [];
    const tName = (t) => DIS_TYPE_IT[t.id] || t.name;
    shareBar(dSec, {
      parts: types.map((t) => ({ key: t.id, label: tName(t), value: nat[t.id] || 0, color: DIS_COLOR[t.id] || "#999", text: int(nat[t.id] || 0) })),
      onHover: (p) => link.hover(p ? rowsHighlight(counties, typeCounties(p.key), { dim: true, label: `Comuni con una dichiarazione: ${p.label.toLowerCase()}` }) : null),
      onClick: () => picker.set("dis"),
    });

    // States: FEMA + NOAA.
    const abbrs = [...new Set([...Object.keys(fema.states || {}), ...Object.keys(noaa.states || {})])];
    const sum = (o) => Object.values(o || {}).reduce((a, v) => a + (fin(v) ? v : 0), 0);
    const sRows = abbrs.map((a) => {
      const f = fema.states?.[a], n = noaa.states?.[a], row = stLevel.byKey.get(a);
      return { key: a, name: row?.name || a, row, fema: f?.total ?? null, nEvents: n ? sum(n.count) : null, nCost: n ? sum(n.cost_eur ?? n.cost_usd) : null, n };
    });
    const isEur = !!noaa.national && fin(noaa.national.cost_eur);
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Per regione</h4>`);
    dState = createTable(dSec, {
      caption: "Emergenze per regione", rank: true, maxHeight: 240, search: "Cerca una regione",
      rows: sRows,
      columns: [
        { key: "name", label: "Regione", align: "l", width: "minmax(0,1.4fr)", value: (r) => r.name, html: (r) => `${esc(r.name)}${r.row ? "" : ` <span class="sub">fuori mappa</span>`}` },
        { key: "fema", label: "Dichiarazioni", short: "Dichiara&shy;zioni", value: (r) => r.fema, text: (r) => (fin(r.fema) ? int(r.fema) : "–"), title: "Stati di emergenza che riguardano la regione" },
        ...(isEur ? [] : [{ key: "nEvents", label: "Eventi", value: (r) => r.nEvents, text: (r) => (fin(r.nEvents) ? int(r.nEvents) : "–") }]),
        { key: "nCost", label: "Fondi", short: isEur ? "Fondi assegnati" : "Costo", value: (r) => r.nCost, text: (r) => money(r.nCost), bar: { max: Math.max(...sRows.map((r) => r.nCost || 0), 1), color: "rgba(232,119,74,.3)" }, title: isEur ? "Fondi assegnati dalle delibere alle emergenze della sola regione (euro correnti): non i danni" : "Costo degli eventi" },
      ],
      sort: { key: "nCost", dir: "desc" },
      onHover: (r) => link.hover(r?.row ? rowsHighlight(stLevel, [r.row], { dim: true }) : null),
      onClick: (r) => { if (r.row) stLevel.focus(r.row); },
    });
    dSec.insertAdjacentHTML("beforeend", `<p class="adv-note">${esc(itText(noaa.rule, "Gli stessi stati di emergenza in ordine di fondi assegnati dal Consiglio dei ministri (delibere e integrazioni, euro correnti): soldi per la fase di emergenza, non i danni. Le cifre delle regioni lasciano fuori le emergenze dichiarate per più regioni insieme (i fondi non sono divisi per regione); quelle nazionali le includono, quindi le regioni non si sommano."))}</p>`);

    // Counties with the most declarations.
    if (counties) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">I comuni con più dichiarazioni</h4>`);
      const rows = counties.rows.filter((r) => cRows.has(r.key)).map((r) => ({ ...r, dx: cRows.get(r.key) }));
      dCounty = createTable(dSec, {
        caption: "Comuni per stati di emergenza", rank: true, maxHeight: 240, search: "Cerca un comune", rows,
        columns: [
          { key: "name", label: "Comune", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
          { key: "total", label: "Dichiarati", value: (r) => r.dx[ci.total], text: (r) => int(r.dx[ci.total]), bar: { max: Math.max(...rows.map((r) => r.dx[ci.total] || 0), 1), color: "rgba(207,106,74,.3)" } },
          { key: "top", label: "Soprattutto", align: "l", width: "minmax(0,1fr)", hideBelow: 380, value: (r) => topType(r.dx), text: (r) => { const t = types.find((x) => x.id === topType(r.dx)); return t ? tName(t).split(/[ ,(]/)[0] : "–"; } },
          { key: "last", label: "Ultima", align: "l", width: "78px", value: (r) => r.dx[ci.last_date], text: (r) => (r.dx[ci.last_date] ? String(r.dx[ci.last_date]).split("-").reverse().join("/") : "–") },
        ],
        sort: { key: "total", dir: "desc" },
        onHover: (r) => link.hover(r ? rowsHighlight(counties, [counties.byKey.get(r.key)]) : null),
        onClick: (r) => counties.focus(counties.byKey.get(r.key)),
      });
      function topType(x) {
        let best = null, bv = 0;
        for (const t of types) if ((x[ci[t.id]] || 0) > bv) { bv = x[ci[t.id]]; best = t.id; }
        return best;
      }
    }

    // The last 12 months.
    const recent = fema.recent || [];
    if (recent.length) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Dichiarati negli ultimi ${Math.round((fema.recent_days || 365) / 30)} mesi (fino al ${esc((fema.as_of || "").split("-").reverse().join("/"))})</h4>`);
      createTable(dSec, {
        caption: "Dichiarazioni recenti", maxHeight: 220, rowKey: (r) => r.disaster,
        rows: recent,
        columns: [
          { key: "date", label: "Data", align: "l", width: "78px", value: (r) => r.date, text: (r) => String(r.date || "").split("-").reverse().join("/") },
          { key: "state", label: "Regione", align: "l", width: "44px", value: (r) => r.state, text: (r) => r.state },
          { key: "type", label: "Che cosa", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.title, html: (r) => `<i class="dot" style="background:${DIS_COLOR[r.type] || "#999"}"></i>${esc(titleCase(r.title))}`, tip: (r) => `${DIS_TYPE_IT[r.type] || r.incident_type || ""} · ${titleCase(r.title)}` },
          { key: "areas", label: "Aree", value: (r) => r.areas, text: (r) => (r.statewide ? "tutta la regione" : int(r.areas)), title: "Le aree nominate dalla delibera" },
        ],
        sort: { key: "date", dir: "desc" },
        onHover: (r) => {
          if (!r) return link.hover(null);
          const rows = counties ? (r.counties || []).map((g) => counties.byKey.get(g)).filter(Boolean) : [];
          const i = stLevel.byKey.get(r.state)?.ref;
          link.hover(rows.length ? rowsHighlight(counties, rows, { dim: true, label: `${titleCase(r.title)}, ${r.state}` }) : i != null ? { states: new Set([i]), dimOthers: true, label: r.state } : null);
        },
        onClick: (r) => {
          const rows = counties ? (r.counties || []).map((g) => counties.byKey.get(g)).filter(Boolean) : [];
          const b = rows.length ? app.highlightBounds(counties.highlight(rows)) : null;
          if (b) frameBox(app, b, { pad: 50, maxScale: 2.6 });
        },
      });
    }

    // NOAA by year and the costliest events.
    const years = noaa.national?.by_year || [];
    if (years.length) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Stati di emergenza per anno, ${(noaa.years || []).join("–")}</h4>`);
      dSec.appendChild(columnChart(years, (y) => y.events, (y) => `${y.year}: ${y.events} dichiarazioni, ${money(cost(y))} assegnati`));
      const worst = noaa.national?.costliest || [];
      if (worst.length) {
        dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Le emergenze con più fondi assegnati</h4><ol class="adv-olist">${worst.map((e) => `<li><b>${esc(e.name)}</b> <span class="sub">${money(cost(e))}${e.begin ? ` · ${esc(e.begin.slice(0, 4))}` : ""}${fin(e.deaths) ? ` · ${int(e.deaths)} morti` : ""}</span></li>`).join("")}</ol>`);
      }
    }
  }

  const api = {
    onMapHover(h) {
      const owner = h.cell >= 0 ? app.w.raw.owner[h.cell] : -1;
      const sr = owner >= 0 ? stLevel.rows[owner] : null;
      faithStates?.setHot(sr ? sr.key : null);
      dState?.setHot(sr ? sr.key : null, false);
      const c = h.cell >= 0 && counties ? counties.rowAtCell(h.cell) : null;
      amenHist?.setHot(c && amenHist.binOf ? amenHist.binOf(c.v.amenities)?.i ?? null : null);
      amenTable?.setHot(c ? c.key : null, false);
      dCounty?.setHot(c ? c.key : null, false);
      if (h.item?.kind === "wonder") for (const w of wonderBars) w.setHot(h.item.data?.id ?? null);
    },
    onMapClick(ev) {
      if (ev.item?.kind !== "wonder") return false;
      flyTo(wonders.find((w) => w.id === ev.item.data?.id));
      return true;
    },
  };
  return api;

  function active() { return el.isConnected; }
}

function metricText(w) {
  const m = w.metrics || {};
  if (w.kind === "university") return fin(m.rd_usd) ? `${money(m.rd_usd)} di ricerca` : fin(m.eu_grants_eur) ? `${money(m.eu_grants_eur)} di fondi UE` : "–";
  if (fin(m.visits)) return `${count3(m.visits)} visitatori`;
  if (w.kind === "natural") return fin(m.area_km2) ? `${count3(m.area_km2)} km²` : "–";
  if (m.wikidata) return fin(m.designated) ? `completato nel ${m.designated}` : "monumento";
  return fin(m.designated) ? `UNESCO dal ${m.designated}` : "patrimonio UNESCO";
}

// Only all-caps titles (the US feed) are re-cased; Italian titles already read as sentences.
const titleCase = (s) => {
  const t = String(s || "");
  if (t !== t.toUpperCase()) return t;
  return t.toLowerCase().replace(/\b([a-z])/g, (c) => c.toUpperCase()).replace(/\b(And|Of|The|In)\b/g, (w) => w.toLowerCase());
};

/** A small SVG column chart (one column per item). */
function columnChart(items, val, label) {
  const W = 400, H = 110, m = { l: 4, r: 4, t: 6, b: 18 };
  const max = Math.max(1, ...items.map(val));
  const bw = (W - m.l - m.r) / items.length;
  const div = document.createElement("div");
  div.className = "adv-hist adv-cols-chart";
  const first = items[0]?.year, last = items[items.length - 1]?.year;
  div.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" role="img" aria-label="Dichiarazioni per anno">
    ${items.map((it, i) => { const h = (val(it) / max) * (H - m.t - m.b); return `<g class="bin"><rect class="hit" x="${(m.l + i * bw).toFixed(2)}" y="${m.t}" width="${bw.toFixed(2)}" height="${H - m.t - m.b}"/><rect class="bar" x="${(m.l + i * bw + 0.4).toFixed(2)}" y="${(H - m.b - h).toFixed(2)}" width="${Math.max(0.5, bw - 0.8).toFixed(2)}" height="${h.toFixed(2)}" fill="#cf6a4a"/><title>${esc(label(it))}</title></g>`; }).join("")}
    <line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b + 0.5}" y2="${H - m.b + 0.5}" class="axis"/>
    <text x="${m.l}" y="${H - 5}" class="tick">${first ?? ""}</text><text x="${W - m.r}" y="${H - 5}" text-anchor="end" class="tick">${last ?? ""}</text>
    <text x="${m.l + 2}" y="${m.t + 9}" class="tick">massimo ${max}</text>
  </svg>`;
  return div;
}

