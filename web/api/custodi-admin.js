import { createHash, timingSafeEqual } from "node:crypto";
import { archivio, PUBBLICO, ADESIONI, ID_VALIDO, percorsoAdesione } from "./_archivio.js";
import { rispondi, leggiCorpo, ErroreCorpo } from "./_http.js";

const NO_STORE = { "Cache-Control": "no-store" };
const impronta = (s) => createHash("sha256").update(String(s), "utf8").digest();

// Le impronte hanno sempre 32 byte: timingSafeEqual non lancia e la lunghezza del token non trapela.
function autorizzato(req, atteso) {
  const m = /^Bearer\s+(.+)$/i.exec(String(req.headers?.authorization || "").trim());
  if (!m) return false;
  return timingSafeEqual(impronta(m[1].trim()), impronta(atteso));
}

async function tutteLeAdesioni() {
  const percorsi = (await archivio.elenca(ADESIONI)).filter((p) => p.endsWith(".json"));
  const lette = await Promise.all(percorsi.map((p) => archivio.leggi(p).catch(() => null)));
  return lette.filter((a) => a && a.id);
}

const GIORNO_ROMA = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit" });
const giorno = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? String(iso || "").slice(0, 10) : GIORNO_ROMA.format(d);
};

/** Riscrive l'elenco pubblico dalle adesioni approvate: solo nome, tipo e data, mai email né nota. */
export async function rigenera(sostituzioni = {}) {
  const viste = new Map((await tutteLeAdesioni()).map((a) => [a.id, a]));
  for (const [id, a] of Object.entries(sostituzioni)) {
    if (a) viste.set(id, a);
    else viste.delete(id);
  }
  const comuni = {};
  for (const a of viste.values()) {
    if (a.stato !== "approvata" || !/^\d{6}$/.test(a.comune || "")) continue;
    (comuni[a.comune] ||= []).push({ nome: a.nome, tipo: a.tipo === "ente" ? "ente" : "persona", dal: giorno(a.approvata || a.ts) });
  }
  for (const lista of Object.values(comuni)) lista.sort((x, y) => x.dal.localeCompare(y.dal) || x.nome.localeCompare(y.nome, "it"));
  const pubblico = { aggiornato: new Date().toISOString(), comuni };
  await archivio.scrivi(PUBBLICO, pubblico);
  return pubblico;
}

export default async function handler(req, res) {
  const atteso = process.env.CUSTODI_ADMIN_TOKEN;
  if (!atteso) return rispondi(res, 503, { errore: "Amministrazione non configurata." }, NO_STORE);
  if (!autorizzato(req, atteso)) {
    res.setHeader("WWW-Authenticate", "Bearer");
    return rispondi(res, 401, { errore: "Token mancante o non valido." }, NO_STORE);
  }

  try {
    if (req.method === "GET") {
      const adesioni = (await tutteLeAdesioni()).sort((x, y) => String(y.ts).localeCompare(String(x.ts)));
      return rispondi(res, 200, { adesioni }, NO_STORE);
    }

    if (req.method !== "POST") {
      res.setHeader("Allow", "GET, POST");
      return rispondi(res, 405, { errore: "Metodo non ammesso." }, NO_STORE);
    }

    let corpo;
    try {
      corpo = await leggiCorpo(req);
    } catch (err) {
      if (err instanceof ErroreCorpo) return rispondi(res, err.stato, { errore: err.message }, NO_STORE);
      throw err;
    }
    const { id, azione } = corpo;
    if (typeof id !== "string" || !ID_VALIDO.test(id)) return rispondi(res, 400, { errore: "Identificativo non valido." }, NO_STORE);
    if (!["approva", "rifiuta", "rimuovi"].includes(azione)) return rispondi(res, 400, { errore: "Azione non valida." }, NO_STORE);

    const percorso = percorsoAdesione(id);
    const adesione = await archivio.leggi(percorso);
    if (!adesione) return rispondi(res, 404, { errore: "Adesione non trovata." }, NO_STORE);

    if (azione === "approva") {
      const aggiornata = adesione.stato === "approvata" ? adesione : { ...adesione, stato: "approvata", approvata: new Date().toISOString() };
      if (aggiornata !== adesione) await archivio.scrivi(percorso, aggiornata);
      await rigenera({ [id]: aggiornata });
      return rispondi(res, 200, { ok: true, adesione: aggiornata }, NO_STORE);
    }

    await archivio.cancella(percorso);
    await rigenera({ [id]: null });
    return rispondi(res, 200, { ok: true }, NO_STORE);
  } catch (err) {
    console.error("custodi-admin: operazione non riuscita", err);
    return rispondi(res, 500, { errore: "Operazione non riuscita. Riprova." }, NO_STORE);
  }
}
