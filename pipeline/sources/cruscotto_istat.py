"""ISTAT data per comune as republished by AgID's Cruscotto Italia (cruscotto-italia.dati.gov.it, CC BY): the
permanent census profile (education and labour of residents aged 25-64, 2024) and the ASIA register of local units
(employees by ATECO division, 2023). The same tables sit on the ISTAT data server (esploradati: DCSS_ISTR_LAV_PEN_2,
DICA_ASIAULP), which refuses connections from outside; Cruscotto reads them from there and serves one file per comune.
The download is pipeline/tools/scarica_cruscotto.py (one request at a time).
"""

import json

from ..core.paths import RAW
from ..core.source import Source, SourceInfo

EDU = ["nessun_titolo", "elementare", "media", "diploma", "laurea_triennale", "laurea_magistrale_dottorato"]


class CruscottoIstat(Source):
    info = SourceInfo(
        id="cruscotto_istat",
        title="Censimento permanente 2024 (istruzione e lavoro) e ASIA unità locali 2023, per comune",
        publisher="ISTAT, republished by AgID (Cruscotto Italia)",
        homepage="https://cruscotto-italia.dati.gov.it/",
        license="CC BY 3.0 IT (ISTAT)",
        description="Per comune: residents aged 25-64 by highest qualification (six levels) and by labour status "
        "(employed, looking for work), from the 2024 permanent census; and employees of the local units of firms by "
        "ATECO 2007 division, 2023 (ASIA). ISTAT figures, read from AgID's republication because the ISTAT data "
        "server does not answer from outside.",
        used_for=["Unemployment", "Education of citizens", "Jobs by industry and districts"],
    )

    def fetch(self, force=False):
        from ..tools import scarica_cruscotto
        if not self.offline:
            scarica_cruscotto.main(["profilo", "asia"])

    def process(self):
        base = RAW / "cruscotto"
        comuni: dict[str, dict] = {}
        for f in sorted((base / "profilo").glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            ist, lav = d.get("istruzione") or {}, d.get("lavoro") or {}
            rec = comuni.setdefault(f.stem, {})
            det = ist.get("dettaglio") or {}
            if ist.get("pop_riferimento_25_64") and det:
                rec["edu_25_64"] = {k: det.get(k) for k in EDU}
                rec["edu_year"] = ist.get("anno")
            if lav.get("forze_lavoro_n"):
                rec["labour_force"] = lav["forze_lavoro_n"]
                rec["unemployed"] = lav.get("in_cerca_n")
                rec["employed_25_64"] = lav.get("occupati_n")
                rec["pop_25_64"] = lav.get("pop_riferimento_25_64")
                rec["labour_year"] = lav.get("anno")
        year = None
        for f in sorted((base / "asia").glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            y = d.get("_latest_year")
            det = (d.get("ateco_dettaglio") or {}).get(str(y)) or {}
            if not det:
                continue
            year = year or y
            emp = {}
            for div, sizes in det.items():
                tot = (sizes.get("TOTAL") or {})
                v = tot.get("addetti")
                if v is None:
                    v = sum((s or {}).get("addetti") or 0 for k, s in sizes.items() if k != "TOTAL")
                if v:
                    emp[div] = round(v, 1)
            rec = comuni.setdefault(f.stem, {})
            rec["asia_emp"] = emp
            rec["asia_year"] = y
        n_l = sum(1 for r in comuni.values() if "labour_force" in r)
        n_a = sum(1 for r in comuni.values() if "asia_emp" in r)
        print(f"    {len(comuni)} comuni: labour {n_l}, education {sum(1 for r in comuni.values() if 'edu_25_64' in r)}, "
              f"ASIA {n_a} (year {year}); Milano {comuni.get('015146', {}).get('unemployed')} unemployed")
        return {"vintage": f"ISTAT, censimento permanente 2024; ASIA unità locali {year}", "comuni": comuni,
                "_files": []}
