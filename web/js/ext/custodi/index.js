// Custodi dei comuni: chi conosce un comune lo «adotta» e, dopo l'approvazione, il suo nome compare tra i custodi.
//
//   * Pulsante «Custodi» nella barra in alto, finestra con il modulo di adesione e l'elenco dei custodi.
//   * Dati: GET /api/custodi (elenco pubblico), POST /api/custodi (adesione in attesa). Senza /api resta in silenzio.
//   * URL: #custodi apre la finestra. Altre parti del sito: app.custodi.apri(istat?), app.custodi.dati().
import { createComuni } from "./comuni.js";
import { createFinestra, SCUDO, migliaia } from "./finestra.js";

const API = "/api/custodi";
const CSS_HREF = new URL("../../../css/custodi.css", import.meta.url).href;

function injectCss() {
  if (document.getElementById("custodi-css")) return;
  const l = document.createElement("link");
  l.id = "custodi-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

async function leggiElenco() {
  try {
    const r = await fetch(API, { headers: { Accept: "application/json" } });
    if (!r.ok) return null;
    const d = await r.json();
    return d && typeof d === "object" && d.comuni && typeof d.comuni === "object" ? d : null;
  } catch {
    return null;
  }
}

async function inviaAdesione(corpo) {
  try {
    const r = await fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(corpo),
    });
    let d = null;
    try {
      d = await r.json();
    } catch {
      d = null;
    }
    if (r.ok) return { ok: true };
    return { ok: false, errore: typeof d?.errore === "string" ? d.errore : null };
  } catch {
    return { ok: false, errore: null };
  }
}

export async function install(app) {
  injectCss();
  let pubblico = null;
  let daIndirizzo = false;
  const comuni = createComuni(app);

  const btn = document.createElement("button");
  btn.id = "btn-custodi";
  btn.type = "button";
  btn.className = "btn";
  btn.title = "Custodi dei comuni: adotta il tuo comune";
  btn.setAttribute("aria-haspopup", "dialog");
  btn.setAttribute("aria-expanded", "false");
  btn.setAttribute("aria-controls", "custodi");

  function contaComuni() {
    return Object.values(pubblico?.comuni || {}).filter((l) => Array.isArray(l) && l.length).length;
  }
  function disegnaPulsante() {
    const n = contaComuni();
    btn.innerHTML = `${SCUDO("cu-ic")}<span class="cu-lbl">Custodi</span>${n ? `<span class="cu-count" aria-hidden="true">${migliaia(n)}</span>` : ""}`;
    btn.setAttribute("aria-label", n ? `Custodi dei comuni: ${migliaia(n)} ${n === 1 ? "comune ha" : "comuni hanno"} un custode` : "Custodi dei comuni");
  }
  disegnaPulsante();

  const barra = document.querySelector("#topbar .tb-buttons") || document.getElementById("topbar");
  const condividi = document.getElementById("btn-share");
  // On a phone the top bar scrolls sideways and its buttons start off screen: the button sits beside the search box.
  const posiziona = () => {
    const cerca = document.querySelector("#topbar > .search");
    if (matchMedia("(max-width: 700px)").matches && cerca) cerca.after(btn);
    else if (condividi?.parentNode) condividi.parentNode.insertBefore(btn, condividi);
    else barra?.appendChild(btn);
  };
  posiziona();
  matchMedia("(max-width: 700px)").addEventListener("change", posiziona);

  const finestra = createFinestra({
    comuni,
    dati: () => pubblico,
    invia: inviaAdesione,
    onOpen() {
      btn.setAttribute("aria-expanded", "true");
      if (!pubblico) aggiornaDati();
    },
    onClose(ritorno) {
      btn.setAttribute("aria-expanded", "false");
      (ritorno && ritorno !== document.body && document.contains(ritorno) ? ritorno : btn).focus();
      if (daIndirizzo) {
        daIndirizzo = false;
        if (app.hash?.value?.("custodi") != null) app.hash.soon?.();
      }
    },
  });

  async function aggiornaDati() {
    const d = await leggiElenco();
    if (!d) return;
    pubblico = d;
    disegnaPulsante();
    finestra.aggiorna();
  }

  btn.addEventListener("click", () => (finestra.isOpen ? finestra.chiudi() : finestra.apri(null, { ritornoA: btn })));

  app.hash?.register?.("custodi", {
    get: () => null,
    set(v) {
      if (v != null) {
        if (!finestra.isOpen) {
          daIndirizzo = true;
          finestra.apri(null, { ritornoA: btn });
        }
      } else if (daIndirizzo && finestra.isOpen) {
        finestra.chiudi();
      }
    },
  });

  app.custodi = {
    apri: (istat) => finestra.apri(istat ?? null),
    chiudi: () => finestra.chiudi(),
    dati: () => pubblico,
    get isOpen() { return finestra.isOpen; },
  };

  aggiornaDati();
}
