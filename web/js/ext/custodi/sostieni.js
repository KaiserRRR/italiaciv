import { esc } from "../../format.js";

// Donation page link (e.g. Ko-fi); leave it empty to turn every "Sostieni" link off.
export const SOSTIENI_URL = "https://ko-fi.com/italiaciv";

export const IMPORTI = [5, 20, 50];

const valido = (u) => {
  if (typeof u !== "string" || !/^https:\/\/[^\s"'<>]+$/.test(u.trim())) return "";
  try {
    return new URL(u.trim()).protocol === "https:" ? u.trim() : "";
  } catch {
    return "";
  }
};
const URL_OK = valido(SOSTIENI_URL);

export const sostieniAttivo = () => !!URL_OK;
export const sostieniUrl = () => URL_OK;

export const importiTesto = () => `Bastano ${IMPORTI.slice(0, -1).join(", ")} o ${IMPORTI[IMPORTI.length - 1]} euro, o quanto vuoi.`;

/** Link alla pagina delle donazioni, oppure "" se il link non c'è. da: grazie | custodi | almanacco | aiuto | citta | regione | zona | comune. */
export function linkSostieni(testo, da, cls = "") {
  if (!URL_OK) return "";
  return `<a href="${esc(URL_OK)}" target="_blank" rel="noopener" data-sostieni="${esc(da)}"${cls ? ` class="${esc(cls)}"` : ""}>${esc(testo)}</a>`;
}

/** Riquadro con la richiesta e il tasto, per le schede di città, regioni e quartieri. da: citta | regione | zona | comune. */
export function riquadroSostieni(da) {
  if (!URL_OK) return "";
  return `<div class="sostieni-box"><p><b>Ti è stato utile?</b> ItaliaCiv è gratuito e senza pubblicità: lo aggiorno nel tempo libero.</p>${linkSostieni("Offrimi un caffè", da, "btn sostieni-btn")}</div>`;
}

if (URL_OK) {
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.("a[data-sostieni]");
    if (!a) return;
    try {
      window.va?.("event", { name: "sostieni", data: { da: a.dataset.sostieni } });
    } catch {}
  }, true);
}
