import { esc } from "../format.js";
import { icon, glyph } from "./icon.js";
import { statDefs, fmtStat } from "./yieldReport.js";

// The national stats are buttons: each opens its report (ui/yieldReport.js, wired in main.js).
export function renderTopbar(nation) {
  const items = statDefs(nation).map((d) => {
    const ic = d.yield ? glyph(d.yield, 17) : icon(d.iconId, d.emoji, { size: 17 });
    const value = fmtStat(d, d.value);
    const tip = `${d.name}: ${d.description} Clicca per il report.`;
    return `<button type="button" class="yield" data-report="${esc(d.key)}" aria-expanded="false" aria-haspopup="dialog" aria-controls="yield-report"
      title="${esc(tip)}" aria-label="${esc(d.name)}: ${esc(value)}. Apri il report">
      <span class="ico" style="color:${esc(d.color)}">${ic}</span><span style="color:${esc(d.color)}">${esc(value)}</span><span class="caret" aria-hidden="true"></span></button>`;
  });
  const el = document.getElementById("yields");
  el.innerHTML = items.join("");
  // When the bar is too narrow for every yield, the row scrolls on its own (search and buttons always fit);
  // a fade on the right edge shows there is more.
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchOverflow(el);
  fitQuickLenses(document.getElementById("lens-quick"));
  foldLegends(document.getElementById("lens-area"));
  fitLayersMenu(document.getElementById("lens-area"));
  document.getElementById("turn").innerHTML = `Turno <b>${esc(nation.year ?? "")}</b> · ${esc(nation.vintage || "")}`;
}

const isPhone = () => matchMedia("(max-width: 700px)").matches;

// Phones: the quick-lens row keeps only the buttons that fit whole, the active lens first. The rest stay one tap
// away in the lens picker, so no button is cut by the row's edge or slides under the next one.
function fitQuickLenses(row) {
  if (!row || row.dataset.fitWatch) return;
  row.dataset.fitWatch = "1";
  let raf = 0;
  const fit = () => {
    raf = 0;
    const btns = [...row.children];
    for (const b of btns) b.classList.remove("qk-off");
    if (!isPhone()) return;
    const gap = parseFloat(getComputedStyle(row).columnGap) || 0;
    const room = row.clientWidth + 0.5;
    const width = new Map(btns.map((b) => [b, b.getBoundingClientRect().width]));
    const order = [...btns.filter((b) => b.classList.contains("active")), ...btns.filter((b) => !b.classList.contains("active"))];
    let used = 0;
    order.forEach((b, k) => {
      const w = width.get(b) + (k ? gap : 0);
      if (k && used + w > room) b.classList.add("qk-off");
      else used += w;
    });
    row.scrollLeft = 0;
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(fit); };
  // The row's width comes from the dock (flex-basis 0), never from its buttons, so hiding some cannot loop.
  if (typeof ResizeObserver === "function") new ResizeObserver(queue).observe(row);
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(row, { childList: true });
  document.fonts?.ready.then(queue);
  queue();
}

// Phones: CSS folds a legend to its title line when the map needs the room (it sets --lg-fold). A tap on a folded
// legend opens it; a tap on its title folds it again.
function foldLegends(area) {
  if (!area || area.dataset.foldWatch) return;
  area.dataset.foldWatch = "1";
  area.addEventListener("click", (e) => {
    const lg = e.target.closest(".legend");
    if (!lg || !isPhone() || e.target.closest("button, a, input, .lg-scale, .lg-cats")) return;
    if (getComputedStyle(lg).getPropertyValue("--lg-fold").trim() !== "1") return;
    if (lg.classList.contains("lg-open") && !e.target.closest(".lg-head, .omi-lg-t")) return;
    lg.classList.toggle("lg-open");
  });
}

// Phones: when the map layers menu (#map-layers-pop, added by app/api.js) is squeezed, cut it to a whole number of
// rows so none is shown in half, snap its scrolling to the rows and fade the edges below the sticky title
// (.ml-less) and at the bottom (.ml-more) while rows hide past them.
function fitLayersMenu(area) {
  if (!area || area.dataset.layersWatch) return;
  area.dataset.layersWatch = "1";
  let pop = null, raf = 0, step = 0, settle = 0, touching = false;
  const fade = () => {
    if (!pop) return;
    const on = isPhone() && step > 0;
    pop.classList.toggle("ml-less", on && pop.scrollTop > 1);
    pop.classList.toggle("ml-more", on && pop.scrollTop < pop.scrollHeight - pop.clientHeight - 1);
  };
  // CSS snapping already rests on a row; this catches engines or gestures that stop in between.
  const rest = () => {
    settle = 0;
    if (!pop || !step || touching) return;
    const max = pop.scrollHeight - pop.clientHeight;
    const to = Math.min(max, Math.round(pop.scrollTop / step) * step);
    if (Math.abs(to - pop.scrollTop) > 0.5) pop.scrollTo({ top: to, behavior: "smooth" });
  };
  const onScroll = () => {
    fade();
    clearTimeout(settle);
    settle = setTimeout(rest, 180);
  };
  const fit = () => {
    raf = 0;
    if (!pop || pop.hidden) return;
    pop.style.maxHeight = "";
    pop.style.scrollPaddingTop = "";
    step = 0;
    const rows = [...pop.querySelectorAll(".ml-row")];
    if (isPhone() && rows.length > 1 && pop.scrollHeight > pop.clientHeight + 1) {
      const top = pop.getBoundingClientRect().top + pop.clientTop - pop.scrollTop;
      const start = rows[0].getBoundingClientRect().top - top;
      step = rows[1].getBoundingClientRect().top - rows[0].getBoundingClientRect().top;
      const n = Math.max(1, Math.floor((pop.clientHeight - start + 0.5) / step));
      pop.style.maxHeight = `${pop.offsetHeight - pop.clientHeight + start + n * step}px`;
      pop.style.scrollPaddingTop = `${start}px`;
      pop.style.setProperty("--ml-start", `${start}px`);
    }
    fade();
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(fit); };
  const ro = typeof ResizeObserver === "function" ? new ResizeObserver(queue) : null;
  const mo = typeof MutationObserver === "function" ? new MutationObserver(queue) : null;
  const attach = () => {
    const p = area.querySelector(":scope > .map-layers-pop");
    if (!p || p === pop) return;
    pop = p;
    ro?.observe(pop);
    mo?.observe(pop, { childList: true, attributes: true, attributeFilter: ["hidden"] });
    pop.addEventListener("scroll", onScroll, { passive: true });
    pop.addEventListener("touchstart", () => { touching = true; }, { passive: true });
    const lift = () => { touching = false; clearTimeout(settle); settle = setTimeout(rest, 180); };
    pop.addEventListener("touchend", lift, { passive: true });
    pop.addEventListener("touchcancel", lift, { passive: true });
    queue();
  };
  ro?.observe(area);
  if (typeof MutationObserver === "function") new MutationObserver(attach).observe(area, { childList: true });
  attach();
}

// On phones the yields row scrolls sideways. Mark which ends have more to show (.more-l / .more-r) so CSS can fade
// them: without a cue the last value looks cut off.
function watchOverflow(bar) {
  if (!bar || bar.dataset.overflowWatch) return;
  bar.dataset.overflowWatch = "1";
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = bar.scrollWidth - bar.clientWidth;
    bar.classList.toggle("more-l", max > 1 && bar.scrollLeft > 1);
    bar.classList.toggle("more-r", max > 1 && bar.scrollLeft < max - 1);
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(update); };
  bar.addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", queue);
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(queue);
    ro.observe(bar);
    for (const child of bar.children) ro.observe(child);
  }
  // Extensions add top-bar buttons later.
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(bar, { childList: true, subtree: true });
  queue();
}
