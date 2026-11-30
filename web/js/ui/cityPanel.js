import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel, hidePanel, hasYields, hasJobs } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's states as links to their state panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="Apri ${esc(w.raw.states[i].name)}">${esc(abbr)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  const growth = growthSpan(city, n);

  showPanel({
    kind: "city",
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="Capitale">★</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growth),
    sections: [
      ctx.onQuartieri && { title: "Case", html: `<button type="button" class="btn qv-open" data-quartieri>Quartieri e prezzi delle case <span aria-hidden="true">›</span></button><p class="muted">Prezzi, affitti e rendimento zona per zona nel comune principale di questa città (Agenzia delle Entrate).</p>` },
      hasYields(city.yields) && { title: "Rese", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: "Indicatori · confronto con l'Italia", html: amenities(city, n) + gdpRow(city) },
      hasJobs(city) && { title: "Settori · dove lavorano", html: industries(city, nation) },
      { title: "Comuni", html: `<p class="muted">${(city.counties || []).length} comuni${city.principal ? "" : ""}. Il sistema locale del lavoro raggruppa i comuni legati dagli spostamenti quotidiani casa-lavoro (ISTAT, censimento 2021).</p>` },
    ].filter(Boolean),
    foot: `Fonti: ${esc(nation.vintage)}; redditi: MEF, dichiarazioni IRPEF 2023; sistemi locali del lavoro: ISTAT 2021.`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelector("[data-quartieri]")?.addEventListener("click", () => ctx.onQuartieri(city));
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
