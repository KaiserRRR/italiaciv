// Elenco dei comuni per i suggerimenti: counties.json (tutti i 7.896, con la regione) e, se c'è, l'indice dei
// Quartieri per la sigla della provincia. Senza counties.json basta l'indice dei Quartieri.
export const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export function createComuni(app) {
  let elenco = null;
  const perIstat = new Map();
  let caricamento = null;

  function costruisci(contee, indice) {
    const regioni = new Map((app.data?.states || []).map((s) => [s.abbr, s.name]));
    const sigle = indice || {};
    const out = [];
    if (contee?.rows?.length && Array.isArray(contee.columns)) {
      const c = contee.columns;
      const iG = c.indexOf("geoid"), iN = c.indexOf("name"), iS = c.indexOf("state"), iP = c.indexOf("population");
      for (const r of contee.rows) {
        const istat = String(r[iG] || "");
        if (!/^\d{6}$/.test(istat) || !r[iN]) continue;
        const sigla = sigle[istat]?.[1];
        out.push({ istat, nome: String(r[iN]), dove: sigla || regioni.get(r[iS]) || "", pop: +r[iP] || 0 });
      }
    } else {
      for (const [istat, v] of Object.entries(sigle)) {
        if (/^\d{6}$/.test(istat) && v?.[0]) out.push({ istat, nome: String(v[0]), dove: v[1] || "", pop: 0 });
      }
    }
    if (!out.length) return null;
    for (const e of out) {
      e.n = norm(e.nome);
      perIstat.set(e.istat, e);
    }
    return out;
  }

  function carica() {
    caricamento ??= Promise.all([
      Promise.resolve(app.data?.counties || app.loadCounties?.()).catch(() => null),
      Promise.resolve(app.quartieri?.ensureIndex?.()).catch(() => null),
    ]).then(([contee, indice]) => {
      elenco = costruisci(contee, indice);
      if (!elenco) caricamento = null;
      return elenco;
    }, () => {
      caricamento = null;
      return null;
    });
    return caricamento;
  }

  function cerca(testo, max = 8) {
    const q = norm(testo);
    if (!q || !elenco) return [];
    const trovati = elenco.filter((e) => e.n.startsWith(q));
    trovati.sort((a, b) => (b.n === q) - (a.n === q) || b.pop - a.pop || a.nome.localeCompare(b.nome, "it"));
    return trovati.slice(0, max);
  }

  // Un nome scritto per intero vale come scelta solo se nessun altro comune si chiama così.
  function unicoConNome(testo) {
    const q = norm(testo);
    if (!q || !elenco) return null;
    const uguali = elenco.filter((e) => e.n === q);
    return uguali.length === 1 ? uguali[0] : null;
  }

  return {
    carica,
    cerca,
    unicoConNome,
    pronto: () => !!elenco,
    totale: () => elenco?.length || app.data?.counties?.rows?.length || null,
    voce: (istat) => perIstat.get(String(istat)) || null,
  };
}
