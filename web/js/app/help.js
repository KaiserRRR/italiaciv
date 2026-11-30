// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["Muoversi", [
    [["Trascina", "←↑→↓", "WASD"], "Sposta la mappa"],
    [["Rotella", "+", "–"], "Ingrandisci e rimpicciolisci"],
    [["Doppio clic"], "Ingrandisci un punto"],
    [["Due dita"], "Pizzica per lo zoom, trascina per spostare"],
    [["Minimap"], "Clicca o trascina per saltare"],
  ]],
  ["Esplorare", [
    [["Clic su città"], "Apri la città"],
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

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="Chiudi l'aiuto">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>Comandi</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">Ogni numero viene da dati pubblici: le fonti sono nell'<b>Almanacco</b>.
      Il link nella barra degli indirizzi riapre sempre questa vista.
      Un progetto di <a href="https://www.linkedin.com/in/robertoruggeri/" target="_blank" rel="noopener">Roberto Ruggeri</a>, adattamento all'Italia di <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a> di Andrej Karpathy (licenza MIT).
      Il codice è aperto: <a href="https://github.com/KaiserRRR/italiaciv/issues/new" target="_blank" rel="noopener">segnala un errore</a> o
      <a href="https://github.com/KaiserRRR/italiaciv" target="_blank" rel="noopener">contribuisci su GitHub</a>.</p>`;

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
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
