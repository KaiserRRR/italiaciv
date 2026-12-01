// Controls cheat-sheet: keyboard and mouse on computers, gestures on touch screens.
import { icon } from "../ui/icon.js";
import { sostieniAttivo, linkSostieni } from "../ext/custodi/sostieni.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["Muoversi", [
    [["Trascina", "←↑→↓", "WASD"], "Sposta la mappa"],
    [["Rotella", "+", "–"], "Ingrandisci e rimpicciolisci"],
    [["Doppio clic"], "Ingrandisci un punto"],
    [["Due dita"], "Pizzica per lo zoom, trascina per spostare"],
    [["Minimappa"], "Clicca o trascina per saltare"],
  ]],
  ["Esplorare", [
    [["Clic su città"], "Seleziona la città (di nuovo: vista città)"],
    [["Clic sulla terra"], "Apri la regione"],
    [["/", `${MOD} K`], "Cerca città e regioni"],
    [["L", "Shift L"], "Lente successiva / precedente"],
    [["Legenda"], "Passa o trascina sulla scala per vedere solo quell'intervallo"],
    [["R"], "Mostra o nascondi le risorse"],
  ]],
  ["Pannelli", [
    [["?"], "Questo aiuto"],
    [["Esc"], "Chiude aiuto, ricerca, Almanacco, poi il pannello"],
  ]],
];

const TOUCH_ROWS = [
  ["Muoversi", [
    [["Trascina con un dito"], "Sposta la mappa"],
    [["Pizzica con due dita"], "Ingrandisci e rimpicciolisci"],
    [["Tocca due volte"], "Ingrandisci un punto"],
    [["Minimappa"], "Tocca o trascina per saltare"],
  ]],
  ["Esplorare", [
    [["Tocca una città"], "Seleziona la città (di nuovo: vista città)"],
    [["Tocca la terra"], "Apri la regione"],
    [["Cerca"], "Cerca città e regioni dalla barra in alto"],
    [["Lenti"], "Scegline una dalla barra in basso"],
    [["Legenda"], "Trascina sulla scala per vedere solo quell'intervallo, tocca per tornare a tutto"],
  ]],
  ["Pannelli", [
    [["?"], "Questo aiuto"],
    [["Trascina in giù"], "Chiude il pannello in basso"],
  ]],
];

const isTouch = () => matchMedia("(pointer: coarse)").matches || matchMedia("(max-width: 700px)").matches;

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  let shown = null;
  // Rendered on open: a tablet and a phone turned sideways can switch between the two lists.
  const render = () => {
    const touch = isTouch();
    if (shown === touch) return;
    shown = touch;
    card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="Chiudi l'aiuto">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>Comandi</span></h2>
    <div class="help-cols">${(touch ? TOUCH_ROWS : ROWS).map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">Ogni numero viene da dati pubblici: le fonti sono nell'<b>Almanacco</b>.
      Il link nella barra degli indirizzi riapre sempre questa vista.
      Un progetto di <a href="https://www.linkedin.com/in/robertoruggeri/" target="_blank" rel="noopener">Roberto Ruggeri</a>. Nasce da <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a> di Andrej Karpathy (licenza MIT) e lo estende.
      Il codice è aperto: <a href="https://github.com/KaiserRRR/italiaciv/issues/new" target="_blank" rel="noopener">segnala un errore</a> o
      <a href="https://github.com/KaiserRRR/italiaciv" target="_blank" rel="noopener">contribuisci su GitHub</a>.${
        sostieniAttivo() ? ` Se ti è utile, puoi anche ${linkSostieni("sostenere il progetto", "aiuto")}.` : ""}</p>`;
  };
  render();

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href]")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      render();
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
