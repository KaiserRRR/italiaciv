import { esc } from "../../format.js";
import { sostieniAttivo, linkSostieni, importiTesto } from "./sostieni.js";

export const SCUDO = (cls = "") => `<svg class="${cls}" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8 1.3 2.6 3.3v4c0 3.3 2.2 5.9 5.4 7.3 3.2-1.4 5.4-4 5.4-7.3v-4z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>`;

export const migliaia = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
const COMUNI_ITALIA = 7896;
const MAX_NOTA = 400;
const EMAIL = /^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]{2,}$/;
const FOCUSABILI = "a[href], button:not([disabled]), input:not([disabled]):not([tabindex='-1']), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex='-1'])";
const GRAZIE = "Grazie. La tua adesione è arrivata: comparirà tra i custodi dopo una verifica.";
const ERRORE_RETE = "Non è stato possibile inviare l'adesione. Controlla la connessione e riprova tra qualche minuto.";

const MODULO = `
<form class="cu-form" novalidate>
  <div class="cu-field">
    <label for="cu-nome">Nome e cognome o nome dell'ente</label>
    <input id="cu-nome" class="cu-input" type="text" autocomplete="name" maxlength="60" required>
    <p class="cu-err" id="cu-nome-err" hidden></p>
  </div>
  <fieldset class="cu-fieldset">
    <legend>Aderisco come</legend>
    <div class="cu-choices">
      <label class="cu-choice"><input type="radio" name="cu-tipo" value="persona" checked> Persona</label>
      <label class="cu-choice"><input type="radio" name="cu-tipo" value="ente"> Azienda o ente</label>
    </div>
  </fieldset>
  <div class="cu-field">
    <label for="cu-email">Email</label>
    <input id="cu-email" class="cu-input" type="email" inputmode="email" autocomplete="email" maxlength="120" required>
    <p class="cu-hint" id="cu-email-hint">Non viene pubblicata.</p>
    <p class="cu-err" id="cu-email-err" hidden></p>
  </div>
  <div class="cu-field">
    <label for="cu-comune">Comune</label>
    <div class="cu-combo">
      <input id="cu-comune" class="cu-input" type="text" role="combobox" aria-autocomplete="list" aria-expanded="false"
        aria-controls="cu-comuni-pop" autocomplete="off" spellcheck="false" required>
      <ul id="cu-comuni-pop" class="cu-list-pop" role="listbox" aria-label="Comuni che cominciano così" hidden></ul>
    </div>
    <p class="cu-hint" id="cu-comune-hint">Scrivi l'inizio del nome e scegli il comune dall'elenco.</p>
    <p class="cu-err" id="cu-comune-err" hidden></p>
  </div>
  <div class="cu-field">
    <label for="cu-nota">Che cosa conosci bene del tuo territorio? <span class="cu-opt">(facoltativo)</span></label>
    <textarea id="cu-nota" class="cu-input" maxlength="${MAX_NOTA}" rows="3"></textarea>
    <p class="cu-counter" id="cu-nota-count">0 su ${MAX_NOTA} caratteri</p>
    <p class="cu-err" id="cu-nota-err" hidden></p>
  </div>
  <div class="cu-field">
    <label class="cu-consent"><input type="checkbox" id="cu-consenso" required>
      <span>Ho letto l'<a href="/privacy.html" target="_blank" rel="noopener">informativa sulla privacy</a> e acconsento al trattamento dei miei dati per l'adesione.</span></label>
    <p class="cu-err" id="cu-consenso-err" hidden></p>
  </div>
  <div class="cu-trap" aria-hidden="true">
    <label for="cu-sito">Sito</label>
    <input id="cu-sito" type="text" tabindex="-1" autocomplete="off">
  </div>
  <p class="cu-alert" role="alert" hidden></p>
  <button type="submit" class="btn cu-submit">Diventa custode</button>
</form>`;

/**
 * La finestra dei Custodi. opts: { comuni (comuni.js), dati() → elenco pubblico o null, invia(corpo) → {ok, errore},
 * onOpen(), onClose() }. Restituisce { apri(istat?), chiudi(), aggiorna(), isOpen }.
 */
export function createFinestra({ comuni, dati, invia, onOpen, onClose }) {
  const overlay = document.createElement("div");
  overlay.id = "custodi";
  overlay.className = "modal cu-modal";
  overlay.hidden = true;
  overlay.innerHTML = `
    <div class="cu-card panel" role="dialog" aria-modal="true" aria-labelledby="cu-title" aria-describedby="cu-intro">
      <div class="cu-head">
        <h2 id="cu-title">${SCUDO()}<span>Custodi dei comuni</span></h2>
        <button type="button" class="cu-close icon-btn" aria-label="Chiudi la finestra dei custodi">✕</button>
      </div>
      <div class="cu-body">
        <p class="cu-intro" id="cu-intro">Ogni comune ha bisogno di qualcuno che lo conosce. Adotta il tuo: il tuo nome compare tra i custodi e ti scriviamo solo quando serve una verifica sul tuo territorio.</p>
        <p class="cu-total"></p>
        <div class="cu-slot"></div>
        <section class="cu-section" aria-labelledby="cu-elenco-t">
          <h3 id="cu-elenco-t">Comuni con un custode</h3>
          <div class="cu-elenco"></div>
        </section>
        ${sostieniAttivo() ? `<p class="cu-sostieni-riga">Vuoi sostenere il progetto? ${linkSostieni("Fai una donazione", "custodi")}</p>` : ""}
      </div>
    </div>`;
  document.body.appendChild(overlay);

  const card = overlay.querySelector(".cu-card");
  const slot = overlay.querySelector(".cu-slot");
  const totaleEl = overlay.querySelector(".cu-total");
  const elencoEl = overlay.querySelector(".cu-elenco");
  let ritorno = null;
  let giuSfondo = false;
  let inviato = false;
  let f = null;

  // --- conteggio ed elenco ---------------------------------------------------------------------------------------
  function comuniConCustode() {
    const c = dati()?.comuni;
    if (!c || typeof c !== "object") return [];
    return Object.entries(c).filter(([istat, l]) => /^\d{6}$/.test(istat) && Array.isArray(l) && l.length);
  }

  function aggiorna() {
    const voci = comuniConCustode();
    const n = voci.length;
    const tot = comuni.totale() || COMUNI_ITALIA;
    totaleEl.innerHTML = `<b>${migliaia(n)}</b> ${n === 1 ? "comune" : "comuni"} su ${migliaia(tot)} ${n === 1 ? "ha" : "hanno"} un custode`;
    if (!n) {
      elencoEl.innerHTML = `<p class="cu-empty">Ancora nessun custode. Puoi essere il primo.</p>`;
      return;
    }
    const righe = voci.map(([istat, l]) => {
      const v = comuni.voce(istat);
      return { nome: v?.nome || l[0]?.comuneNome || istat, dove: v?.dove || "", custodi: l };
    }).sort((a, b) => a.nome.localeCompare(b.nome, "it"));
    elencoEl.innerHTML = `<ul class="cu-comuni">${righe.map((r) => `<li><b>${esc(r.nome)}</b>${r.dove ? ` <span class="cu-where">${esc(r.dove)}</span>` : ""}: ${
      r.custodi.map((c) => esc(c.nome) + (c.tipo === "ente" ? " <span class=\"cu-where\">(azienda o ente)</span>" : "")).join(", ")}</li>`).join("")}</ul>`;
  }

  // --- modulo ----------------------------------------------------------------------------------------------------
  function montaModulo() {
    slot.innerHTML = MODULO;
    const $ = (s) => slot.querySelector(s);
    f = {
      form: $(".cu-form"),
      nome: $("#cu-nome"),
      email: $("#cu-email"),
      comune: $("#cu-comune"),
      pop: $("#cu-comuni-pop"),
      nota: $("#cu-nota"),
      conta: $("#cu-nota-count"),
      consenso: $("#cu-consenso"),
      sito: $("#cu-sito"),
      alert: $(".cu-alert"),
      invio: $(".cu-submit"),
      scelto: null,
      trovati: [],
      sel: -1,
      inCorso: false,
    };
    const base = { nome: "", email: "cu-email-hint", comune: "cu-comune-hint", nota: "cu-nota-count", consenso: "" };
    f.base = base;
    for (const k of Object.keys(base)) descrivi(k, base[k]);

    for (const k of ["nome", "email", "consenso"]) f[k].addEventListener(k === "consenso" ? "change" : "input", () => pulisci(k));
    f.nota.addEventListener("input", () => {
      f.conta.textContent = `${f.nota.value.length} su ${MAX_NOTA} caratteri`;
      pulisci("nota");
    });

    f.comune.addEventListener("input", () => {
      f.scelto = null;
      pulisci("comune");
      suggerisci();
    });
    f.comune.addEventListener("focus", () => comuni.carica());
    f.comune.addEventListener("keydown", tastiComune);
    f.comune.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== f?.comune) chiudiLista(); }, 150));
    f.pop.addEventListener("pointerdown", (e) => e.preventDefault());
    f.pop.addEventListener("click", (e) => {
      const li = e.target.closest("li[data-i]");
      if (li) scegli(+li.dataset.i);
    });
    f.form.addEventListener("submit", (e) => {
      e.preventDefault();
      invioModulo();
    });
  }

  function descrivi(k, ids) {
    if (ids) f[k].setAttribute("aria-describedby", ids);
    else f[k].removeAttribute("aria-describedby");
  }
  function mostraErrore(k, msg) {
    const el = slot.querySelector(`#cu-${k}-err`);
    el.textContent = msg;
    el.hidden = false;
    f[k].setAttribute("aria-invalid", "true");
    descrivi(k, [f.base[k], `cu-${k}-err`].filter(Boolean).join(" "));
  }
  function pulisci(k) {
    const el = slot.querySelector(`#cu-${k}-err`);
    if (!el || el.hidden) return;
    el.hidden = true;
    el.textContent = "";
    f[k].removeAttribute("aria-invalid");
    descrivi(k, f.base[k]);
  }

  // --- suggerimenti dei comuni -----------------------------------------------------------------------------------
  function chiudiLista() {
    if (!f) return;
    f.pop.hidden = true;
    f.pop.innerHTML = "";
    f.comune.setAttribute("aria-expanded", "false");
    f.comune.removeAttribute("aria-activedescendant");
    f.trovati = [];
    f.sel = -1;
  }
  function apriLista(html) {
    f.pop.innerHTML = html;
    f.pop.hidden = false;
    f.comune.setAttribute("aria-expanded", "true");
  }
  function suggerisci() {
    const q = f.comune.value;
    if (!q.trim()) return chiudiLista();
    if (!comuni.pronto()) {
      f.trovati = [];
      f.sel = -1;
      apriLista(`<li class="cu-none" role="option" aria-disabled="true">Carico l'elenco dei comuni…</li>`);
      comuni.carica().then((ok) => {
        if (!f || document.activeElement !== f.comune) return;
        if (ok) suggerisci();
        else apriLista(`<li class="cu-none" role="option" aria-disabled="true">L'elenco dei comuni non è disponibile adesso.</li>`);
      });
      return;
    }
    f.trovati = comuni.cerca(q, 8);
    f.sel = f.trovati.length ? 0 : -1;
    if (!f.trovati.length) {
      apriLista(`<li class="cu-none" role="option" aria-disabled="true">Nessun comune comincia con «${esc(q.trim())}».</li>`);
      f.comune.removeAttribute("aria-activedescendant");
      return;
    }
    apriLista(f.trovati.map((c, i) => `<li role="option" id="cu-opt-${i}" data-i="${i}" aria-selected="${i === f.sel}">${esc(c.nome)}${c.dove ? `<span>${esc(c.dove)}</span>` : ""}</li>`).join(""));
    segna();
  }
  function segna() {
    f.pop.querySelectorAll("li[data-i]").forEach((li, i) => li.setAttribute("aria-selected", String(i === f.sel)));
    if (f.sel >= 0) {
      f.comune.setAttribute("aria-activedescendant", `cu-opt-${f.sel}`);
      f.pop.querySelector(`#cu-opt-${f.sel}`)?.scrollIntoView({ block: "nearest" });
    }
  }
  function scegli(i) {
    const c = f.trovati[i];
    if (!c) return;
    f.scelto = { istat: c.istat, nome: c.nome };
    f.comune.value = c.nome;
    chiudiLista();
    pulisci("comune");
  }
  function tastiComune(e) {
    const aperta = !f.pop.hidden;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!aperta) return suggerisci();
      if (!f.trovati.length) return;
      f.sel = (f.sel + (e.key === "ArrowDown" ? 1 : -1) + f.trovati.length) % f.trovati.length;
      segna();
    } else if (e.key === "Enter" && aperta) {
      e.preventDefault();
      if (f.trovati.length) scegli(Math.max(0, f.sel));
    } else if (e.key === "Escape" && aperta) {
      e.preventDefault();
      e.stopPropagation();
      chiudiLista();
    } else if (e.key === "Tab") {
      chiudiLista();
    }
  }

  function preimposta(istat) {
    const metti = () => {
      const v = comuni.voce(istat);
      if (!v || !f || f.comune.value.trim()) return;
      f.scelto = { istat: v.istat, nome: v.nome };
      f.comune.value = v.nome;
    };
    if (comuni.pronto()) metti();
    else comuni.carica().then(metti);
  }

  // --- invio -----------------------------------------------------------------------------------------------------
  function controlla() {
    const errori = [];
    const nome = f.nome.value.trim();
    if (nome.length < 2) errori.push(["nome", "Scrivi il tuo nome o quello dell'ente, almeno due lettere."]);
    else if (/[<>\u0000-\u001f\u007f]/.test(nome)) errori.push(["nome", "Il nome contiene caratteri non ammessi."]);
    else if (/http|www\./i.test(nome)) errori.push(["nome", "Il nome non può contenere indirizzi web."]);

    const email = f.email.value.trim();
    if (!email) errori.push(["email", "Scrivi la tua email."]);
    else if (email.length > 120 || !EMAIL.test(email)) errori.push(["email", "L'email non sembra valida: controlla che ci siano la chiocciola e il dominio."]);

    if (!f.scelto) {
      const unico = comuni.unicoConNome(f.comune.value);
      if (unico) f.scelto = { istat: unico.istat, nome: unico.nome };
    }
    if (!f.scelto || f.scelto.nome !== f.comune.value.trim()) {
      errori.push(["comune", f.comune.value.trim() ? "Scegli il comune dall'elenco dei suggerimenti." : "Scrivi il tuo comune e sceglilo dall'elenco."]);
    }

    const nota = f.nota.value.trim();
    if (nota.length > MAX_NOTA) errori.push(["nota", `La nota può avere al massimo ${MAX_NOTA} caratteri.`]);
    else if (/[<>]/.test(nota)) errori.push(["nota", "La nota non può contenere i segni < e >."]);

    if (!f.consenso.checked) errori.push(["consenso", "Per aderire serve il tuo consenso."]);
    return errori;
  }

  async function invioModulo() {
    if (!f || f.inCorso) return;
    f.alert.hidden = true;
    chiudiLista();
    const errori = controlla();
    for (const k of ["nome", "email", "comune", "nota", "consenso"]) pulisci(k);
    if (errori.length) {
      for (const [k, m] of errori) mostraErrore(k, m);
      f[errori[0][0]].focus();
      return;
    }
    const corpo = {
      nome: f.nome.value.trim(),
      email: f.email.value.trim(),
      tipo: slot.querySelector("input[name='cu-tipo']:checked")?.value === "ente" ? "ente" : "persona",
      comune: f.scelto.istat,
      comuneNome: f.scelto.nome,
      nota: f.nota.value.trim(),
      consenso: true,
      sito: f.sito.value,
    };
    f.inCorso = true;
    f.invio.disabled = true;
    f.invio.textContent = "Invio…";
    f.form.setAttribute("aria-busy", "true");
    const esito = await invia(corpo);
    if (!f) return;
    f.inCorso = false;
    f.form.removeAttribute("aria-busy");
    if (esito.ok) {
      inviato = true;
      slot.innerHTML = `<p class="cu-done" role="status" tabindex="-1">${esc(GRAZIE)}</p>${sostieniAttivo() ? `
        <div class="cu-sostieni">
          <p>La mappa è gratuita e la tengo aggiornata nel tempo libero. Se ti è utile, puoi sostenerla.</p>
          <p class="cu-hint">${esc(importiTesto())}</p>
          ${linkSostieni("Sostieni il progetto", "grazie", "btn cu-sostieni-btn")}
        </div>` : ""}`;
      f = null;
      slot.querySelector(".cu-done").focus();
      return;
    }
    f.invio.disabled = false;
    f.invio.textContent = "Diventa custode";
    f.alert.textContent = esito.errore || ERRORE_RETE;
    f.alert.hidden = false;
  }

  // --- apertura, chiusura, tastiera ------------------------------------------------------------------------------
  overlay.addEventListener("pointerdown", (e) => { giuSfondo = e.target === overlay; });
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay && giuSfondo) chiudi();
    giuSfondo = false;
  });
  overlay.querySelector(".cu-close").addEventListener("click", () => chiudi());
  overlay.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      chiudi();
      return;
    }
    if (e.key === "Tab") {
      const fuoco = [...card.querySelectorAll(FOCUSABILI)].filter((x) => x.offsetParent !== null && !x.closest("[aria-hidden='true']"));
      if (fuoco.length) {
        const primo = fuoco[0], ultimo = fuoco[fuoco.length - 1];
        if (e.shiftKey && (document.activeElement === primo || !card.contains(document.activeElement))) {
          e.preventDefault();
          ultimo.focus();
        } else if (!e.shiftKey && (document.activeElement === ultimo || !card.contains(document.activeElement))) {
          e.preventDefault();
          primo.focus();
        }
      }
    }
    // I tasti della mappa (frecce, L, /, ?) non devono agire sotto la finestra.
    e.stopPropagation();
  });

  function apri(istat = null, { ritornoA = null } = {}) {
    if (overlay.hidden) {
      ritorno = ritornoA || document.activeElement;
      if (inviato || !f) {
        inviato = false;
        montaModulo();
      }
      aggiorna();
      overlay.hidden = false;
      onOpen?.();
      comuni.carica().then(() => { if (!overlay.hidden) aggiorna(); });
    }
    if (istat && /^\d{6}$/.test(String(istat)) && f) preimposta(String(istat));
    requestAnimationFrame(() => (f?.nome || overlay.querySelector(".cu-close")).focus());
    return true;
  }

  function chiudi() {
    if (overlay.hidden) return false;
    chiudiLista();
    overlay.hidden = true;
    onClose?.(ritorno);
    ritorno = null;
    return true;
  }

  return {
    apri,
    chiudi,
    aggiorna: () => { if (!overlay.hidden) aggiorna(); },
    get isOpen() { return !overlay.hidden; },
  };
}
