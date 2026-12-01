// Map-art extension: tile improvements (Interstates and major highways, railroads, ports, airports),
// military forts and restricted ground, wonders and protected land, and freight trade routes, each as a static layer
// drawn into the cached map (nothing animates; an idle map draws no frames), with a switch in the "Map" menu.
//
// Data: infrastructure.json, military.json, wonders.json and trade.json (loaded eagerly by main.js right after the
// first frame; app.loadData returns the same promise). A missing file (null) leaves its layers off and their switches
// harmless. Defaults: roads, rail, ports & airports, military and wonders on (roads, rail and hubs only from the region
// view in: see each layer's minRpx), trade routes off.
import { createModel } from "./model.js";
import { makeLayers } from "./layers.js";
import { tips } from "./tips.js";
import { makeOmiLayers } from "./omi.js";
import { makeAriaLayers } from "./aria.js";

const TOGGLES = [
  { id: "roads", label: "Strade", icon: "t-road", def: true, title: "Autostrade e strade principali (Natural Earth, come disegno della mappa)", layers: ["roads"] },
  { id: "rail", label: "Ferrovie", icon: "t-rail", def: true, title: "Linee ferroviarie principali e secondarie (Natural Earth, come disegno della mappa)", layers: ["rail"] },
  { id: "hubs", label: "Porti e aeroporti", icon: "d-harbor", def: true, title: "I porti principali per merci e gli aeroporti per passeggeri", layers: ["hubs"] },
  { id: "military", label: "Forze armate", icon: "m-army", def: true, title: "Le installazioni militari come forti, le aree più grandi come terreno interdetto", layers: ["forts", "restricted", "plates"] },
  { id: "wonders", label: "Meraviglie", icon: "w-landmark", def: true, title: "Parchi più visitati, grandi università e monumenti scelti", layers: ["wonders", "protected", "plates"] },
  { id: "omi", label: "Prezzi delle case", icon: "l-home", def: false, title: "Le zone OMI dell'Agenzia delle Entrate colorate per prezzo al m² (2026): avvicinati per i prezzi, passa sopra una zona per compravendita e affitto", layers: ["omi", "omi-labels"] },
  { id: "aria", label: "Qualità dell'aria", icon: "l-air", def: false, title: "Le stazioni di misura dell'aria (ISPRA, SNPA) colorate rispetto ai valori guida dell'OMS: passa sopra una stazione per PM2,5, PM10 e NO₂", layers: ["aria"] },
  { id: "trade", label: "Rotte commerciali", icon: "t-trade", def: false, title: "I maggiori flussi di merci su rotaia tra regioni (Eurostat, 2020)", layers: ["trade"] },
];

export function install(app) {
  const model = createModel(app.w);
  const on = Object.fromEntries(TOGGLES.map((t) => [t.id, t.def]));
  const layers = makeLayers(model, on, { tips, app });
  const trade = layers.find((l) => l.id === "trade");
  if (trade) {
    const vis = trade.visible;
    trade.visible = () => { const v = vis(); tradeLegend(v); return v; };
  }
  for (const l of [...layers, ...makeOmiLayers(app, on), ...makeAriaLayers(app, on)]) app.registerStaticLayer(l);

  for (const t of TOGGLES) {
    app.ui.addMapToggle({
      id: t.id, label: t.label, icon: t.icon, title: t.title, default: t.def,
      get: () => on[t.id],
      set: (v) => {
        on[t.id] = !!v;
        app.requestDraw();
      },
    });
  }

  const apply = (name, data) => {
    model.setData(name, data);
    app.requestDraw();
  };
  for (const name of ["infrastructure", "military", "wonders", "trade"]) {
    if (app.data[name] !== undefined) apply(name, app.data[name]);
    else app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err));
  }

  // For debugging and the gallery: the model and switches.
  app.mapArt = { model, on, layers };
}

let tradeLg = null;
function tradeLegend(show) {
  if (!tradeLg) {
    if (!show) return;
    const line = (w) => `<svg width="46" height="12" viewBox="0 0 46 12" aria-hidden="true" style="flex:none">
      <line x1="3" y1="6" x2="43" y2="6" stroke="rgba(250,241,214,.9)" stroke-width="${w * 1.5 + 2}" stroke-linecap="round"/>
      <line x1="3" y1="6" x2="43" y2="6" stroke="#d2402f" stroke-width="${w}" stroke-dasharray="${3.2 * w} ${0.9 * w}"/></svg>`;
    tradeLg = document.createElement("div");
    tradeLg.className = "panel legend omi-legend";
    tradeLg.setAttribute("role", "group");
    tradeLg.setAttribute("aria-label", "Legenda delle rotte commerciali");
    tradeLg.innerHTML = `<div class="omi-lg-t"><b>Rotte commerciali</b> <span>merci su rotaia tra regioni</span></div>
      <div style="display:flex;align-items:center;gap:6px;font-size:10.5px">${line(1.6)}<span>meno tonnellate</span>${line(4.4)}<span>più tonnellate</span></div>
      <div class="omi-lg-s">I maggiori flussi di merci su rotaia tra regioni (Eurostat, 2020): lo spessore segue le tonnellate. Passa su una linea per le tonnellate della coppia.</div>`;
    (document.getElementById("lens-area") || document.body).prepend(tradeLg);
  }
  if (tradeLg.hidden === !show) return;
  tradeLg.hidden = !show;
}
