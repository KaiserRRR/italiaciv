export const LIMITE_CORPO = 4096;

export function rispondi(res, stato, dati, intestazioni = {}) {
  res.statusCode = stato;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  for (const [k, v] of Object.entries(intestazioni)) res.setHeader(k, v);
  res.end(JSON.stringify(dati));
}

export class ErroreCorpo extends Error {
  constructor(stato, messaggio) {
    super(messaggio);
    this.stato = stato;
  }
}

const troppoGrande = () => new ErroreCorpo(413, "La richiesta è troppo grande.");
const nonValido = () => new ErroreCorpo(400, "La richiesta non è leggibile.");

// Vercel analizza il JSON da sé (req.body è un getter che può lanciare); fuori da Vercel si legge il flusso a mano.
export async function leggiCorpo(req) {
  const dichiarata = Number(req.headers?.["content-length"] || 0);
  if (dichiarata > LIMITE_CORPO) throw troppoGrande();
  let corpo;
  try {
    corpo = req.body;
  } catch {
    throw nonValido();
  }
  if (corpo === undefined) {
    const parti = [];
    let n = 0;
    for await (const c of req) {
      n += c.length;
      if (n > LIMITE_CORPO) throw troppoGrande();
      parti.push(Buffer.from(c));
    }
    corpo = Buffer.concat(parti).toString("utf8");
  }
  if (Buffer.isBuffer(corpo)) corpo = corpo.toString("utf8");
  if (typeof corpo === "string") {
    if (Buffer.byteLength(corpo) > LIMITE_CORPO) throw troppoGrande();
    if (!corpo.trim()) return {};
    try {
      corpo = JSON.parse(corpo);
    } catch {
      throw nonValido();
    }
  } else if (corpo && Buffer.byteLength(JSON.stringify(corpo)) > LIMITE_CORPO) {
    throw troppoGrande();
  }
  if (!corpo || typeof corpo !== "object" || Array.isArray(corpo)) throw nonValido();
  return corpo;
}
