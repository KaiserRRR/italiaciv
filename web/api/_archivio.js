// Accesso allo store privato «italiaciv-custodi» (Vercel Blob). Le prove sostituiscono questi quattro metodi.
const blob = () => import("@vercel/blob");

export const archivio = {
  async leggi(pathname) {
    const { get } = await blob();
    const r = await get(pathname, { access: "private", useCache: false });
    if (!r || r.statusCode !== 200 || !r.stream) return null;
    return JSON.parse(await new Response(r.stream).text());
  },
  async scrivi(pathname, dati) {
    const { put } = await blob();
    await put(pathname, JSON.stringify(dati), {
      access: "private",
      addRandomSuffix: false,
      allowOverwrite: true,
      contentType: "application/json",
    });
  },
  async elenca(prefix) {
    const { list } = await blob();
    const out = [];
    let cursor;
    do {
      const r = await list({ prefix, cursor, limit: 1000 });
      for (const b of r.blobs) out.push(b.pathname);
      cursor = r.hasMore ? r.cursor : undefined;
    } while (cursor);
    return out;
  },
  async cancella(pathname) {
    const { del } = await blob();
    await del(pathname);
  },
};

export const PUBBLICO = "pubblico/custodi.json";
export const ADESIONI = "adesioni/";
export const ID_VALIDO = /^\d{8}T\d{9}Z-[a-z0-9]{8}$/;
export const percorsoAdesione = (id) => `${ADESIONI}${id}.json`;
