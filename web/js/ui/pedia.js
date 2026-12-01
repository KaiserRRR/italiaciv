// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc, resourceUnit } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";
import { sostieniAttivo, linkSostieni } from "../ext/custodi/sostieni.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energia", mineral: "Minerali", agri: "Acqua e agricoltura" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const fileSize = (b) => (!b ? "–" : b < 50000 ? `${Math.max(1, Math.round(b / 1000)).toLocaleString("it-IT")} kB` : `${(b / 1e6).toFixed(1).replace(".", ",")} MB`);
  const lensScale = (l) => {
    if (l.format === "category") return `Categorie: ${(l.categories || []).map((c) => c.name).join(", ")} · ${esc(l.unit)}`;
    const v = (x) => (l.format === "pct" ? `${(x * 100).toLocaleString("it-IT", { maximumFractionDigits: 1 })}%` : x.toLocaleString("it-IT"));
    return `Scala: ${l.scale === "log" ? "logaritmica" : "lineare"}, da ${v(l.domain[0])} a ${v(l.domain[1])} · ${esc(l.unit)}`;
  };
  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "Questa mappa": () => `
      ${h2("pedia", "📖", "Questa mappa")}
      <p>È l'Italia vera, disegnata come un gioco di strategia. Niente è inventato: ogni esagono, città e numero viene
      da dati pubblici, elencati sotto <i>Fonti</i>.</p>
      <h4>Come è fatta</h4>
      <p>L'Italia è proiettata (conica equivalente di Albers) e tagliata in ${data.world.grid.cols}×${data.world.grid.rows}
      esagoni, ciascuno largo ${(data.world.grid.radius * 2 * (data.world.map_unit_km ?? 1)).toLocaleString("it-IT")} km da vertice a vertice. Ogni
      esagono appartiene alla regione e al comune che ne coprono la parte maggiore. Il terreno viene dalle quote
      misurate dentro l'esagono, la copertura del suolo dalle immagini satellitari.</p>
      <p><b>Le città</b> sono i 515 sistemi locali del lavoro ISTAT del 2021: gruppi di comuni legati dagli spostamenti
      quotidiani casa-lavoro, come le aree metropolitane americane. Prendono il nome del comune principale e i loro
      numeri valgono per tutto il sistema, non solo per il capoluogo: per questo Roma supera i 4 milioni.</p>
      <p>italiaciv è un progetto di <a href="https://www.linkedin.com/in/robertoruggeri/" target="_blank" rel="noopener">Roberto Ruggeri</a>. Nasce da <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a>
      di Andrej Karpathy (licenza MIT), che ha disegnato così gli Stati Uniti, e lo estende: 20 lenti in più, la vista
      «Quartieri» con prezzi, affitti e redditi zona per zona, la qualità dell'aria. Dove un dato americano non ha un equivalente italiano aperto, la mappa usa il
      più vicino e lo dice nella sua descrizione; dove non c'è nulla, il dato manca invece di essere inventato.</p>
      <h4>Contribuire</h4>
      <p>La mappa è gratuita e il codice è aperto. Se un numero non torna o manca un dato,
      <a href="https://github.com/KaiserRRR/italiaciv/issues/new" target="_blank" rel="noopener">segnala un errore</a>; per aggiungere una fonte o
      una lente, il codice e le istruzioni sono <a href="https://github.com/KaiserRRR/italiaciv" target="_blank" rel="noopener">su GitHub</a>.</p>
      ${sostieniAttivo() ? `<p>Aggiorno la mappa nel tempo libero: se ti è utile, puoi ${linkSostieni("sostenere il progetto", "almanacco")}.</p>` : ""}
      <h4>Comandi</h4>
      <p>Trascina o frecce / WASD per spostarti · rotella, +/– o doppio clic per lo zoom · clic su una città o su una
      regione per selezionarla (un secondo clic sulla città apre la vista città) · / o Ctrl K per cercare · L per scorrere le lenti · ? per tutti i comandi · Esc per chiudere.</p>
      <p>La barra degli indirizzi contiene sempre il link a ciò che stai guardando (lente, selezione e vista): usa
      <i>Condividi</i> per copiarlo o per scaricare un'immagine.</p>`,
    Rese: () => `
      ${h2("y-production", "⚙️", "Rese")}
      <p>Le rese del gioco sono misure vere. Cibo, produzione, scienza e cultura contano gli <i>occupati</i> in alcuni
      settori, dove lavorano; l'<b>oro è il PIL</b>. In Italia questi numeri esistono ufficialmente per provincia
      (${esc(data.nation.gdp_vintage || "conti regionali Eurostat")}): ogni comune riceve la quota della sua provincia
      in proporzione ai residenti, e una città somma i suoi comuni. Sono quindi stime sotto la provincia.</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>Indicatori di città e regioni</h4>
      <p><b>Reddito per contribuente</b> = reddito complessivo dichiarato ai fini IRPEF ÷ numero di contribuenti (MEF,
      anno d'imposta 2023). <b>Tasso di occupazione</b>, <b>basso reddito</b> e <b>laureati</b> vengono dagli indicatori
      comunali ISTAT 2023; <b>valore delle case</b> e <b>affitti</b> dalle quotazioni OMI del 1° semestre 2026 in €/m²; <b>fibra</b>
      da AGCOM; il <b>tempo per andare al lavoro</b> dal censimento 2011. <b>Over 65</b> e <b>residenti stranieri</b> sono
      quote dei residenti al 1° gennaio 2025 (ISTAT). Accanto a ogni valore c'è quello dell'Italia intera. La
      <b>disoccupazione</b> viene dal censimento permanente ISTAT 2024 e riguarda i residenti di 25-64 anni.</p>`,
    Risorse: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", "Risorse")}<p class="muted">Questa versione dei dati non ha risorse.</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⛏️", "Risorse")}
      <p>Le risorse segnano le centrali elettriche più grandi, le concessioni di petrolio e gas, i grandi invasi e le miniere
      attive, negli esagoni dove si trovano. Compaiono solo i siti importanti: la soglia di ogni tipo è nella sua descrizione
      (le miniere sono tutte quelle del registro ISPRA, una per sito). Da
      lontano un esagono mostra la risorsa più importante; avvicinandosi se ne vedono di più. <b>R</b> le mostra o le
      nasconde.</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>Tipo</th><th>Che cosa conta</th><th>Siti</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">valore in ${esc(resourceUnit(t))}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">Fonte: ${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    Regioni: () => `
      ${h2("terrain", "🗺️", "Regioni")}
      <p>Clicca un esagono senza città per aprire la sua regione. I numeri di una regione sono la somma dei suoi comuni
      (${esc(data.nation.vintage)}), non delle sue città: contano anche le aree rurali.</p>
      <p>Le <b>posizioni</b> confrontano le 20 regioni; 1 è la più grande. Un sistema locale del lavoro che attraversa un
      confine regionale compare in ogni regione che tocca, con i numeri dell'intero sistema.</p>`,
    Terreno: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "Terreno")}
      <p>Ogni esagono fa la media delle quote ETOPO1 al suo interno (circa 25 punti). Il rilievo viene dalla quota media e
      dalla rugosità (deviazione standard) di quei punti; l'ombreggiatura dalle differenze di quota con gli esagoni vicini,
      con la luce da nord-ovest.</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} Copertura del suolo</h4>
      <p>Il colore di base di ogni esagono è il gruppo di copertura prevalente (ESA WorldCover 2021, circa 400 punti per
      esagono). I simboli piccoli mostrano il resto: gli alberi crescono con la quota di bosco, campi, canne, arbusti e
      ciuffi d'erba segnano coltivi, zone umide, macchia e prati.</p>
      <table>${t.cover.filter((x) => x.id > 0 && !/^(Not used|Non usato)/.test(x.rule || "")).map(row).join("")}</table>
      <h4>Rilievo</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} Acque</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>Oltre confine</h4>
      <p class="muted">Le terre straniere (Francia, Svizzera, Austria, Slovenia, Croazia, i Balcani, Malta, la Tunisia, e
      dentro l'Italia San Marino e la Città del Vaticano) sono velate: sono lì per contesto e non sono mappate nel dettaglio.</p>`;
    },
    Lenti: () => `
      ${h2("layers", "▤", "Lenti")}
      <p>Le lenti ricolorano la mappa secondo una misura, costruita dai dati dei comuni (${esc(data.lenses.vintage)}). Ogni
      esagono è campionato in circa 30 punti: un comune che ne copre una parte si assume copra quella quota
      dell'esagono, e i suoi residenti si distribuiscono di conseguenza. I comuni troppo piccoli per un punto vanno
      nell'esagono che contiene il loro centro. Le altre misure sono medie dei comuni dell'esagono pesate sui residenti.</p>
      <p>La legenda mostra quanti esagoni cadono su ogni valore. Passa o trascina sulla legenda per vedere solo
      quell'intervallo sulla mappa.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}${l.note ? `<br><i>${esc(l.note)}</i>` : ""}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${lensScale(l)}${
            l.higher_is === "good" ? " · più alto è meglio" : l.higher_is === "bad" ? " · più alto è peggio" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    Fonti: () => `
      ${h2("pedia", "📖", "Fonti")}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">sito</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${fileSize(f.bytes)}</td></tr>`).join("")}</table>`).join("")}`,
  };
  // Names other modules (and old links) use for the pages.
  const ALIAS = { "About this map": "Questa mappa", Yields: "Rese", States: "Regioni", Terrain: "Terreno", Lenses: "Lenti", Resources: "Risorse", Sources: "Fonti" };

  const show = (name) => {
    name = ALIAS[name] || name;
    if (!pages[name]) name = "Questa mappa";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">Almanacco</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "Questa mappa") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
