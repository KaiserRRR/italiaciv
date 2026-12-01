// The full-screen Quartieri view: header (comune, measure switch, search), the map and the fixed card.
import { esc } from "../../format.js";
import { css, rampColor } from "../../color.js";
import { RAMP, title, distinctShortNames } from "./names.js";
import { decodeRings, ringsArea, ringsBBox, labelPoint } from "./geo.js";
import { createMapView } from "./mapview.js";
import { MISURE, MISURA, INCOME_NOTE, NO_ESTIMATE, NO_VALUE as NO_OMI, measures, misureOf, statsOf, relative } from "./metrics.js";
import { zoneCard, comuneCard } from "./card.js";

const DATA = new URL("../../../data/quartieri/", import.meta.url).href;
const NEUTRAL = "rgb(122,140,158)", NO_VALUE = "rgb(160,160,160)";
const ISTAT6 = /^\d{6}$/;
const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function createView({ onClose, onState, known = null }) {
  const root = document.createElement("div");
  root.className = "qv";
  root.hidden = true;
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "true");
  root.setAttribute("aria-label", "Quartieri e prezzi delle case");
  root.innerHTML = `
    <header class="qv-head">
      <button type="button" class="qv-back" data-act="close" title="Torna alla mappa (Esc)"><span aria-hidden="true">‹</span> Torna alla mappa</button>
      <div class="qv-title"><h1 class="qv-name" tabindex="-1"></h1><span class="qv-sub"></span></div>
      <div class="qv-seg" role="group" aria-label="Che cosa mostrare sulla mappa"></div>
      <div class="qv-search">
        <input type="search" class="qv-input" placeholder="Cerca un comune" aria-label="Cerca un comune" autocomplete="off" spellcheck="false"
          role="combobox" aria-expanded="false" aria-controls="qv-results" aria-autocomplete="list">
        <div class="qv-results" id="qv-results" role="listbox" hidden></div>
      </div>
    </header>
    <div class="qv-body">
      <div class="qv-map">
        <div class="qv-tip" hidden></div>
        <div class="qv-ctrl">
          <button type="button" class="qv-zoom" data-zoom="1" aria-label="Avvicina">+</button>
          <button type="button" class="qv-zoom" data-zoom="-1" aria-label="Allontana">−</button>
          <button type="button" class="qv-strade" role="switch" aria-checked="true" title="Mostra o nascondi le strade di sfondo"><i aria-hidden="true"></i>Strade</button>
        </div>
        <div class="qv-legend" aria-live="polite"></div>
        <a class="qv-attr" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a>
        <div class="qv-msg" role="status" hidden></div>
      </div>
      <aside class="qv-card" aria-label="Scheda del quartiere" aria-live="polite"></aside>
    </div>`;
  document.body.appendChild(root);

  const $ = (sel) => root.querySelector(sel);
  const el = {
    name: $(".qv-name"), sub: $(".qv-sub"), seg: $(".qv-seg"), input: $(".qv-input"), results: $(".qv-results"),
    map: $(".qv-map"), tip: $(".qv-tip"), legend: $(".qv-legend"), msg: $(".qv-msg"), card: $(".qv-card"),
    strade: $(".qv-strade"),
  };

  const st = {
    istat: null, data: null, prov: "", zones: [], stats: null, med: null, misure: MISURE.slice(0, 3), misura: "prezzo", zona: null, dir: "desc",
    token: 0, open: false, index: null, loading: false, pending: null,
  };
  const byKey = () => new Map(st.zones.map((q) => [q.key, q]));

  const map = createMapView(el.map, {
    onPick(q) {
      if (q) select(q.key);
      else if (st.zona) select(null);
    },
    onHover(q, x, y) {
      if (!q) { el.tip.hidden = true; return; }
      const v = q.v[st.misura];
      el.tip.innerHTML = `<b>${esc(q.short)}</b> · ${v == null ? (st.misura === "reddito" ? NO_ESTIMATE : "–") : MISURA[st.misura].full(v)}`;
      el.tip.hidden = false;
      const w = el.tip.offsetWidth, W = el.map.clientWidth;
      el.tip.style.left = `${Math.max(6, Math.min(W - w - 6, x + 14))}px`;
      el.tip.style.top = `${Math.max(6, y - 36)}px`;
    },
  });

  // --- data ------------------------------------------------------------------------------------------------------
  function prepare(data) {
    const shorts = distinctShortNames(data.zones);
    return data.zones.map((z, i) => {
      const rings = decodeRings(z.p).filter((r) => r.length >= 6);
      const bbox = rings.length ? ringsBBox(rings) : null;
      const name = title(z.d) || `Zona ${z.z}`;
      return {
        z, key: z.z, name, short: shorts[i] || `Zona ${z.z}`, rings, bbox, v: measures(z),
        area: rings.length ? ringsArea(rings) : 0, label: bbox ? labelPoint(rings, bbox) : null,
        fill: NO_VALUE, text: "–",
      };
    });
  }

  function recolor() {
    const m = st.misura, s = st.stats[m];
    for (const q of st.zones) {
      const v = q.v[m];
      q.text = v == null ? "–" : MISURA[m].text(v);
      const t = relative(st.stats, m, v);
      q.fill = v == null ? NO_VALUE : t == null ? NEUTRAL : css(rampColor(RAMP, t));
    }
    legend(s);
    map.draw();
  }

  function legend(s) {
    const m = st.misura, M = MISURA[m], med = st.med[m];
    const inc = m === "reddito";
    el.legend.classList.toggle("wide", inc);
    const grey = st.zones.some((q) => q.v[m] == null) ? `<div class="qv-lg-nd"><i aria-hidden="true"></i>Grigio: ${(inc ? NO_ESTIMATE : NO_OMI).replace("in questa zona", "in queste zone").replace("per questa zona", "per queste zone")}.</div>` : "";
    const extra = inc ? `${grey}<div class="qv-lg-n">${INCOME_NOTE}</div>` : grey;
    if (s.min == null) { el.legend.innerHTML = `<div class="qv-lg-t"><b>${M.label}</b></div><span class="qv-lg-s">Nessun dato in questo comune.</span>${extra}`; return; }
    const flat = s.max === s.min;
    const bar = flat ? NEUTRAL : `linear-gradient(90deg,${RAMP.map((c, k) => `${css(c)} ${(k / (RAMP.length - 1)) * 100}%`).join(",")})`;
    const ranked = s.vals.length > 2;
    const pos = flat || med == null || inc ? null : ranked ? 50 : Math.min(100, Math.max(0, ((med - s.min) / (s.max - s.min)) * 100));
    el.legend.innerHTML = `<div class="qv-lg-t"><b>${M.label}</b> <span>${M.unit}</span></div>
      <div class="qv-lg-bar" style="background:${bar}">${pos != null ? `<i style="left:${pos}%"></i>` : ""}</div>
      <div class="qv-lg-v">${flat ? `<span><small>Unico valore</small>${M.text(s.min)}</span>` : `<span><small>Minimo</small>${M.text(s.min)}</span>
        <span><small>${inc ? "Media comune" : "Mediana"}</small>${med == null ? "–" : M.text(med)}</span><span><small>Massimo</small>${M.text(s.max)}</span>`}</div>
      <div class="qv-lg-s">${st.stats[m].vals.length > 2 ? `Colori per posizione tra le zone di ${esc(st.data.name)}: ogni colore copre lo stesso numero di zone.` : `Colori relativi al comune di ${esc(st.data.name)}.`}</div>${extra}`;
  }

  // --- card ------------------------------------------------------------------------------------------------------
  function renderCard(keepScroll = false) {
    const ctx = { misure: st.misure, data: st.data, prov: st.prov, zones: st.zones, stats: st.stats, med: st.med, misura: st.misura, dir: st.dir };
    const q = st.zona && byKey().get(st.zona);
    const top = el.card.scrollTop;
    el.card.innerHTML = q ? zoneCard(ctx, q) : comuneCard(ctx);
    el.card.scrollTop = keepScroll ? top : 0;
  }

  function header() {
    el.name.textContent = st.data.name;
    const n = st.zones.length;
    const vint = String(st.data.vintage || "");
    el.sub.innerHTML = `${st.prov ? `${esc(st.prov)} · ` : ""}${n} ${n === 1 ? "zona" : "zone"} · <span class="qv-v-l">${esc(vint)}</span><span class="qv-v-s">${esc(vint.replace(/semestre/, "sem."))}</span>`;
    el.seg.hidden = false;
    el.seg.innerHTML = st.misure.map((m) =>
      `<button type="button" data-misura="${m}" aria-pressed="${m === st.misura}">${MISURA[m].short || MISURA[m].label}</button>`).join("");
    el.seg.style.setProperty("--n", st.misure.length);
    document.title = `Quartieri di ${st.data.name} · italiaciv`;
  }

  // --- actions ---------------------------------------------------------------------------------------------------
  function select(key, { fly = false, silent = false } = {}) {
    if (!st.data) return;
    const q = key ? byKey().get(key) : null;
    st.zona = q ? q.key : null;
    map.setSelected(q && q.rings.length ? q : null);
    renderCard();
    if (q && fly && q.bbox) map.fit(q.bbox, { pad: Math.min(90, Math.min(...map.size) / 5), ms: 550, maxZoom: 17 });
    if (!silent) onState();
    if (q && fly) el.card.querySelector(".qv-zone")?.focus({ preventScroll: true });
  }

  function setMisura(m, { silent = false } = {}) {
    if (!MISURA[m] || m === st.misura) return;
    if (!st.data) { st.misura = m; return; }
    if (!st.misure.includes(m)) return;
    st.misura = m;
    header();
    recolor();
    renderCard(true);
    if (!silent) onState();
  }

  function showMsg(text) {
    el.msg.textContent = text || "";
    el.msg.hidden = !text;
  }

  async function load(istat, { zona = null, misura = null } = {}) {
    const token = ++st.token;
    if (misura && MISURA[misura]) st.misura = misura;
    st.istat = istat;
    st.zona = null;
    st.loading = true;
    st.pending = zona;
    el.input.value = "";
    closeResults();
    showMsg("Carico i quartieri…");
    el.name.textContent = st.index?.[istat]?.[0] || "";
    let data;
    try {
      // Only codes in index.json have a file: an unknown code waits for the index instead of asking for a file that
      // is not there. A code known in advance (a city's principal comune) does not wait.
      let listed = st.index ? !!st.index[istat] : known?.(istat) ? true : null;
      if (listed == null) {
        const idx = await ensureIndex();
        if (token !== st.token) return;
        listed = idx ? !!idx[istat] : true;
      }
      if (!listed) throw new Error("not in the index");
      const r = await fetch(`${DATA}${istat}.json`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      data = await r.json();
    } catch (err) {
      if (token !== st.token) return;
      st.loading = false;
      st.data = null;
      st.zones = [];
      map.setZones([]);
      map.setBlank(true);
      el.map.classList.add("qv-empty");
      el.name.textContent = "Non trovato";
      el.sub.textContent = ISTAT6.test(istat) ? `Nessun comune con il codice ${istat}` : "Nessun comune con questo codice";
      el.seg.innerHTML = "";
      el.seg.hidden = true;
      el.legend.innerHTML = "";
      el.card.innerHTML = `<div class="qv-card-in"><h2 class="qv-zone">Non trovo i dati di questo comune</h2><p class="qv-hint">Il codice nell'indirizzo non corrisponde a un comune con quotazioni OMI. Cerca un comune per nome: si apre con i prezzi zona per zona.</p><button type="button" class="btn qv-open" data-act="search">Cerca un comune <span aria-hidden="true">›</span></button></div>`;
      showMsg("Cerca un comune per vedere i suoi quartieri.");
      document.title = "Quartieri · italiaciv";
      onState();
      if (err?.message !== "not in the index") console.warn(`quartieri: ${istat} failed to load`, err);
      return;
    }
    if (token !== st.token) return;
    map.setBlank(false);
    el.map.classList.remove("qv-empty");
    st.data = data;
    st.prov = st.index?.[istat]?.[1] || "";
    st.zones = prepare(data);
    st.stats = statsOf(st.zones);
    st.med = { prezzo: data.median?.b ?? null, affitto: data.median?.r ?? null, rendimento: data.median?.y ?? null, reddito: data.income?.avg ?? null };
    st.misure = misureOf(data);
    const noIncome = st.misura === "reddito" && !st.misure.includes("reddito");
    if (!st.misure.includes(st.misura)) st.misura = "prezzo";
    st.dir = "desc";
    const drawn = st.zones.filter((q) => q.rings.length).sort((a, b) => b.area - a.area);
    map.setZones(drawn);
    header();
    recolor();
    const key = zona && byKey().has(zona) ? zona : null;
    el.map.classList.toggle("qv-nogeo", !drawn.length);
    showMsg(drawn.length ? (noIncome ? `Il reddito per zona esiste solo in 41 grandi comuni: per ${data.name} mostro il prezzo.` : "") : "I contorni di questo comune non sono pubblicati: le quotazioni sono nell'elenco a destra.");
    requestAnimationFrame(() => {
      map.resize();
      const b = data.bbox;
      if (b) {
        const bb = [lonU(b[0]), latV(b[3]), lonU(b[2]), latV(b[1])];
        map.fit(bb, { pad: 36, setMin: true });
      }
      if (token !== st.token) return;
      st.loading = false;
      select(key, { fly: !!key, silent: true });
      onState();
    });
  }

  const lonU = (lon) => (lon + 180) / 360;
  const latV = (lat) => { const s = Math.sin((lat * Math.PI) / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };

  // --- search ----------------------------------------------------------------------------------------------------
  let found = [], sel = -1;
  function closeResults() {
    el.results.hidden = true;
    el.results.innerHTML = "";
    el.input.setAttribute("aria-expanded", "false");
    found = [];
    sel = -1;
  }
  function runSearch() {
    const q = norm(el.input.value);
    if (!q || !st.index) return closeResults();
    const out = [];
    for (const [istat, v] of Object.entries(st.index)) {
      const n = norm(v[0]);
      const s = n === q ? 0 : n.startsWith(q) ? 1 : (" " + n).includes(" " + q) ? 2 : n.includes(q) ? 3 : -1;
      if (s >= 0) out.push([s, v[2], istat, v]);
    }
    out.sort((a, b) => a[0] - b[0] || b[1] - a[1] || a[3][0].localeCompare(b[3][0], "it"));
    found = out.slice(0, 8);
    sel = found.length ? 0 : -1;
    el.results.innerHTML = found.length
      ? found.map((f, i) => `<div class="qv-res${i === sel ? " sel" : ""}" role="option" id="qv-r${i}" data-i="${i}" aria-selected="${i === sel}"><b>${esc(f[3][0])}</b><span>${esc(f[3][1])} · ${f[1]} ${f[1] === 1 ? "zona" : "zone"}</span></div>`).join("")
      : `<div class="qv-res none">Nessun comune con quotazioni corrisponde a “${esc(el.input.value.trim())}”</div>`;
    el.results.hidden = false;
    el.input.setAttribute("aria-expanded", "true");
  }
  function markSel() {
    el.results.querySelectorAll(".qv-res").forEach((r, i) => {
      r.classList.toggle("sel", i === sel);
      r.setAttribute("aria-selected", String(i === sel));
    });
    if (sel >= 0) el.input.setAttribute("aria-activedescendant", `qv-r${sel}`);
    el.results.querySelector(".sel")?.scrollIntoView({ block: "nearest" });
  }
  function choose(i) {
    const f = found[i];
    if (!f) return;
    closeResults();
    el.input.blur();
    root.classList.remove("qv-search-open");
    load(f[2], {});
  }
  el.input.addEventListener("input", runSearch);
  el.input.addEventListener("focus", () => { ensureIndex(); if (el.input.value) runSearch(); });
  el.input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!found.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + found.length) % found.length;
      markSel();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (found.length) choose(Math.max(0, sel));
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      if (el.input.value || !el.results.hidden) { el.input.value = ""; closeResults(); }
      else { el.input.blur(); root.classList.remove("qv-search-open"); }
    }
  });
  el.input.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== el.input) closeResults(); }, 150));
  el.results.addEventListener("pointerdown", (e) => e.preventDefault());
  el.results.addEventListener("click", (e) => {
    const r = e.target.closest(".qv-res[data-i]");
    if (r) choose(+r.dataset.i);
  });
  el.results.addEventListener("pointermove", (e) => {
    const r = e.target.closest(".qv-res[data-i]");
    if (r && +r.dataset.i !== sel) { sel = +r.dataset.i; markSel(); }
  });

  let indexLoad = null;
  function ensureIndex() {
    indexLoad ??= fetch(`${DATA}index.json`).then((r) => r.json()).then((d) => { st.index = d.comuni; if (el.input.value) runSearch(); if (st.data && !st.prov && st.index?.[st.data.istat ?? st.istat]?.[1]) { st.prov = st.index[st.data.istat ?? st.istat][1]; header(); renderCard(true); } return st.index; }, (err) => {
      indexLoad = null;
      console.warn("quartieri: index failed to load", err);
      return null;
    });
    return indexLoad;
  }

  // --- wiring ----------------------------------------------------------------------------------------------------
  root.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !root.contains(b)) return;
    if (b.dataset.misura) return setMisura(b.dataset.misura);
    if (b.dataset.zona) return select(b.dataset.zona, { fly: true });
    if (b.dataset.zoom) return map.zoomStep(+b.dataset.zoom);
    if (b === el.strade) {
      const on = el.strade.getAttribute("aria-checked") !== "true";
      el.strade.setAttribute("aria-checked", String(on));
      map.setShowTiles(on);
      return;
    }
    if (b.classList.contains("qv-search-btn")) {
      root.classList.toggle("qv-search-open");
      if (root.classList.contains("qv-search-open")) el.input.focus();
      return;
    }
    switch (b.dataset.act) {
      case "close": return onClose();
      case "comune": return select(null);
      case "search":
        root.classList.add("qv-search-open");
        el.input.focus();
        return;
      case "sort":
        st.dir = st.dir === "asc" ? "desc" : "asc";
        return renderCard(true);
    }
  });
  const searchBtn = document.createElement("button");
  searchBtn.type = "button";
  searchBtn.className = "qv-search-btn";
  searchBtn.setAttribute("aria-label", "Cerca un comune");
  searchBtn.textContent = "Cerca";
  $(".qv-head").insertBefore(searchBtn, $(".qv-seg"));

  return {
    root,
    ensureIndex,
    get open() { return st.open; },
    get state() { return { istat: st.istat, zona: st.loading ? st.pending : st.zona, misura: st.data || st.loading ? st.misura : null }; },
    get index() { return st.index; },
    show() {
      st.open = true;
      root.hidden = false;
      document.body.classList.add("qv-on");
      map.resize();
      ensureIndex();
    },
    hide() {
      st.open = false;
      root.hidden = true;
      document.body.classList.remove("qv-on");
      closeResults();
      document.title = "italiaciv — l'Italia come un gioco di strategia";
    },
    load, select, setMisura,
    focusSearch() {
      root.classList.add("qv-search-open");
      el.input.focus();
      el.input.select();
    },
    isTyping: (t) => t === el.input,
    searchOpen: () => !el.results.hidden || !!el.input.value,
    zoom: (d) => map.zoomStep(d),
    pan: (dx, dy) => map.panBy(dx, dy),
    ensureData: () => ensureIndex(),
    get zones() { return st.zones; },
    get data() { return st.data; },
    map,
  };
}
