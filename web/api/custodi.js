import { randomBytes } from "node:crypto";
import { archivio, PUBBLICO, percorsoAdesione } from "./_archivio.js";
import { rispondi, leggiCorpo, ErroreCorpo } from "./_http.js";

export const VERSIONE_INFORMATIVA = "2026-12-01";

const ORIGINI = new Set(["https://italiaciv.it", "https://www.italiaciv.it"]);
const LOCALE = /^http:\/\/(localhost|127\.0\.0\.1)(:\d{1,5})?$/;
export const origineAmmessa = (o) => !o || ORIGINI.has(o) || LOCALE.test(o);

const CONTROLLO = /[\u0000-\u001f\u007f-\u009f]/;
const CONTROLLO_NOTA = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/;
const ANGOLARI = /[<>]/;
const URL_NEL_NOME = /http|www\./i;
const EMAIL = /^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]{2,}$/;

const testo = (v) => (typeof v === "string" ? v.trim() : "");

/** Restituisce { dati } se l'adesione è valida, altrimenti { errore } con un messaggio da mostrare. */
export function valida(b) {
  const nome = testo(b.nome);
  if (nome.length < 2) return { errore: "Scrivi il tuo nome, almeno due lettere." };
  if (nome.length > 60) return { errore: "Il nome può avere al massimo 60 caratteri." };
  if (CONTROLLO.test(nome) || ANGOLARI.test(nome)) return { errore: "Il nome contiene caratteri non ammessi." };
  if (URL_NEL_NOME.test(nome)) return { errore: "Il nome non può contenere indirizzi web." };

  const email = testo(b.email);
  if (!email) return { errore: "Scrivi la tua email." };
  if (email.length > 120 || !EMAIL.test(email)) return { errore: "L'email non sembra valida." };

  const tipo = b.tipo;
  if (tipo !== "persona" && tipo !== "ente") return { errore: "Scegli se aderisci come persona o come azienda o ente." };

  const comune = testo(b.comune);
  const comuneNome = testo(b.comuneNome);
  if (!/^\d{6}$/.test(comune) || !comuneNome) return { errore: "Scegli il comune dall'elenco." };
  if (comuneNome.length > 80 || CONTROLLO.test(comuneNome) || ANGOLARI.test(comuneNome)) return { errore: "Il nome del comune non è valido." };

  const nota = b.nota == null ? "" : typeof b.nota === "string" ? b.nota.trim() : null;
  if (nota === null) return { errore: "La nota non è valida." };
  if (nota.length > 400) return { errore: "La nota può avere al massimo 400 caratteri." };
  if (ANGOLARI.test(nota) || CONTROLLO_NOTA.test(nota)) return { errore: "La nota contiene caratteri non ammessi." };

  if (b.consenso !== true) return { errore: "Per aderire serve il consenso al trattamento dei dati." };

  return { dati: { nome, email, tipo, comune, comuneNome, nota } };
}

export function nuovoId(ora = new Date()) {
  const ts = ora.toISOString().replace(/[-:.]/g, "");
  const caratteri = "abcdefghijklmnopqrstuvwxyz0123456789";
  const caso = [...randomBytes(8)].map((x) => caratteri[x % caratteri.length]).join("");
  return `${ts}-${caso}`;
}

export default async function handler(req, res) {
  if (req.method === "GET") {
    let pubblico = null;
    try {
      pubblico = await archivio.leggi(PUBBLICO);
    } catch (err) {
      console.error("custodi: lettura dell'elenco pubblico non riuscita", err);
      return rispondi(res, 503, { errore: "L'elenco dei custodi non è disponibile adesso." }, { "Cache-Control": "no-store" });
    }
    return rispondi(res, 200, pubblico || { comuni: {} }, {
      "Cache-Control": "public, s-maxage=120, stale-while-revalidate=600",
    });
  }

  if (req.method !== "POST") {
    res.setHeader("Allow", "GET, POST");
    return rispondi(res, 405, { errore: "Metodo non ammesso." });
  }

  const noStore = { "Cache-Control": "no-store" };
  if (!origineAmmessa(req.headers?.origin)) return rispondi(res, 403, { errore: "Richiesta non ammessa da questa origine." }, noStore);

  let corpo;
  try {
    corpo = await leggiCorpo(req);
  } catch (err) {
    if (err instanceof ErroreCorpo) return rispondi(res, err.stato, { errore: err.message }, noStore);
    throw err;
  }

  if (typeof corpo.sito === "string" ? corpo.sito.trim() !== "" : corpo.sito != null) return rispondi(res, 200, { ok: true }, noStore);

  const { dati, errore } = valida(corpo);
  if (errore) return rispondi(res, 400, { errore }, noStore);

  const ora = new Date();
  const id = nuovoId(ora);
  const adesione = {
    id,
    ...dati,
    ts: ora.toISOString(),
    stato: "attesa",
    consenso: true,
    versioneInformativa: VERSIONE_INFORMATIVA,
  };
  try {
    await archivio.scrivi(percorsoAdesione(id), adesione);
  } catch (err) {
    console.error("custodi: salvataggio non riuscito", err);
    return rispondi(res, 503, { errore: "Non siamo riusciti a salvare l'adesione. Riprova tra qualche minuto." }, noStore);
  }
  return rispondi(res, 201, { ok: true }, noStore);
}
