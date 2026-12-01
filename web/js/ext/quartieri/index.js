// Quartieri: a full-screen, flat view of one comune's OMI zones (prices, rents, gross yield and, in 41 comuni, estimated income) over street tiles.
//
//   * Opens from the city panel button, a click on a zone of the "Prezzi delle case" layer, or the top search.
//   * Esc or "Torna alla mappa" leaves it. URL: #view=quartieri&comune=015146&zona=B12&misura=prezzo
//   * Data: web/data/quartieri/{istat}.json per comune and index.json (pipeline/build/quartieri.py), fetched on demand.
import { createView } from "./view.js";
import { MISURA } from "./metrics.js";
import { registerView } from "../viewKey.js";

const MODE = "quartieri";
const CSS_HREF = new URL("../../../css/quartieri.css", import.meta.url).href;
const ISTAT = /^\d{6}$/;

function injectCss() {
  if (document.getElementById("quartieri-css")) return Promise.resolve();
  const l = document.createElement("link");
  l.id = "quartieri-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  const done = new Promise((resolve) => {
    l.onload = l.onerror = () => resolve();
    setTimeout(resolve, 1500);
  });
  document.head.appendChild(l);
  return done;
}

export async function install(app) {
  await injectCss();
  const view = createView({
    onClose: () => { flyBack = true; app.setMode(null); },
    onState: () => app.hash.soon(),
    known: (istat) => (app.data.cities || []).some((c) => c.principal === istat),
  });
  const active = () => app.mode === MODE;

  // Leaving with the button or Esc lands on the comune's city when the map was not already close to it (a direct link
  // opens over the whole of Italy) or when another comune was chosen inside the view. A URL change (Back) keeps its
  // own camera.
  const CITY_SCALE = 0.8; // main.js focusCity
  let flyBack = false, entered = null;
  function cityOf(istat) {
    const cities = app.data.cities || [];
    return cities.find((c) => c.principal === istat) || cities.find((c) => (c.counties || []).includes(istat)) || null;
  }
  function landOnComune(istat) {
    const city = cityOf(istat);
    if (!city || city.cell == null) return;
    if (entered && entered.istat === istat && entered.scale >= CITY_SCALE) return;
    const g = app.w.grid;
    app.flyTo(g.cx(city.cell), g.cy(city.cell), Math.max(app.cam.scale, CITY_SCALE), 700);
  }

  // Keys while the view is open: the map underneath must not move or switch lenses. Typing in the view's own search
  // box is left alone; "/" and Ctrl+K focus that box instead of the top bar's.
  const onKey = (e) => {
    if (e.key === "Escape") return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      e.stopPropagation();
      view.focusSearch();
      return;
    }
    if (view.isTyping(e.target)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target instanceof HTMLElement && e.target.closest("button, a, [role=option]") && (e.key === "Enter" || e.key === " ")) return;
    if (e.key === "Tab") return;
    const k = e.key;
    if (k === "/") view.focusSearch();
    else if (k === "+" || k === "=") view.zoom(1);
    else if (k === "-" || k === "_") view.zoom(-1);
    else if (k === "ArrowLeft") view.pan(80, 0);
    else if (k === "ArrowRight") view.pan(-80, 0);
    else if (k === "ArrowUp") view.pan(0, 80);
    else if (k === "ArrowDown") view.pan(0, -80);
    else if (k.length !== 1) return;
    e.preventDefault();
    e.stopPropagation();
  };

  app.registerMode(MODE, {
    enter(p) {
      entered = { istat: p.istat, scale: app.cam.scale };
      flyBack = false;
      view.show();
      view.load(p.istat, { zona: p.zona, misura: p.misura });
      window.addEventListener("keydown", onKey, true);
      requestAnimationFrame(() => view.root.querySelector(".qv-name")?.focus({ preventScroll: true }));
    },
    exit() {
      window.removeEventListener("keydown", onKey, true);
      const istat = view.state.istat, back = flyBack && !!view.data;
      flyBack = false;
      view.hide();
      if (back) landOnComune(istat);
    },
    onEscape() {
      flyBack = true;
      return false;
    },
  });

  function open(istat, { zona = null, misura = null } = {}) {
    istat = String(istat || "");
    if (!ISTAT.test(istat)) return false;
    if (active()) view.load(istat, { zona, misura });
    else app.setMode(MODE, { istat, zona, misura });
    return true;
  }

  // The comune whose zones stand for a local labour system: its principal comune, else the one with most zones.
  async function openForCity(city) {
    const idx = (await view.ensureIndex()) || {};
    const codes = [city.principal, ...(city.counties || [])].filter((c) => c && idx[c]);
    if (!codes.length) {
      app.ui.toast?.("Per questa città non ci sono quotazioni OMI");
      return false;
    }
    const best = idx[codes[0]] && codes[0] === city.principal ? codes[0] : codes.sort((a, b) => idx[b][2] - idx[a][2])[0];
    return open(best);
  }

  // URL: #view=quartieri&comune=…&zona=…&misura=…
  const hv = (k) => app.hash.value(k);
  registerView(app, MODE, {
    get: () => (active() ? MODE : null),
    set(v) {
      if (v === MODE) {
        const istat = hv("comune");
        if (!ISTAT.test(istat || "")) return;
        if (!active()) open(istat, { zona: hv("zona"), misura: hv("misura") });
        else if (view.state.istat !== istat) view.load(istat, { zona: hv("zona"), misura: hv("misura") });
      } else if (active()) app.setMode(null);
    },
  });
  app.hash.register("comune", {
    get: () => (active() ? view.state.istat : null),
    set(v) { if (active() && ISTAT.test(v || "") && v !== view.state.istat) view.load(v, { zona: hv("zona"), misura: hv("misura") }); },
  });
  app.hash.register("zona", {
    get: () => (active() ? view.state.zona : null),
    set(v) { if (active() && (v || null) !== view.state.zona) view.select(v || null, { fly: !!v, silent: true }); },
  });
  app.hash.register("misura", {
    get: () => (active() ? view.state.misura : null),
    set(v) { if (active() && MISURA[v]) view.setMisura(v, { silent: true }); },
  });

  app.quartieri = {
    open, openForCity,
    ensureIndex: () => view.ensureIndex(),
    index: () => view.index,
    get isOpen() { return active(); },
  };
}
