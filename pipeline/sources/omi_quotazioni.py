"""Agenzia delle Entrate OMI property quotations (2nd half of 2018), as republished in CSV by onData.

The Agenzia gives the national file only to registered Fisconline/Entratel users; onData downloaded it and published it
for everyone with the required credit "Agenzia Entrate - OMI". Each OMI zone of each comune has a min-max range in
euros per square metre for sale and per month for rent, by building type and condition.
"""

import csv
import io

from ..core.source import Source, SourceInfo

BASE = "https://raw.githubusercontent.com/ondata/quotazioni-immobiliari-agenzia-entrate/master/data"
FILE = "QI_294577_1_20182_VALORI_utf8.csv"
HOMES = {"1", "20", "21"}  # Ville e villini, Abitazioni civili, Abitazioni di tipo economico (residential)


def _num(s):
    s = (s or "").strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


class OmiQuotazioni(Source):
    info = SourceInfo(
        id="omi_quotazioni",
        title="Quotazioni immobiliari OMI, 2° semestre 2018 (copia aperta onData)",
        publisher="Agenzia delle Entrate, Osservatorio del Mercato Immobiliare (republished by onData)",
        homepage="https://github.com/ondata/quotazioni-immobiliari-agenzia-entrate",
        license="Credit «Agenzia Entrate - OMI» (the Agenzia's terms; onData's copy of the registered-user download)",
        description="Sale and rent quotations for every OMI zone of every comune, second half of 2018: a min-max "
        "range in €/m² (sale) and €/m² per month (rent) by building type and condition. Here: homes only (civil, "
        "economy and detached), normal condition, the middle of each zone's range, averaged over the comune's "
        "zones. Quotations are indicative ranges, not sale prices; 2018 is the latest national file openly available.",
        used_for=["Home value and rent of the 2 comuni missing from the 2026 file (omi_geopoi has the other 7,868)"],
    )

    def fetch(self, force=False):
        self.download(f"{BASE}/{FILE}", FILE, force=force)

    def process(self):
        text = (self.raw_dir / FILE).read_text(encoding="utf-8", errors="replace")
        acc: dict[str, dict] = {}
        for r in csv.DictReader(io.StringIO(text)):
            if (r.get("Cod_Tip") or "").strip() not in HOMES or (r.get("Stato") or "").strip().upper() != "NORMALE":
                continue
            code = (r.get("Comune_ISTAT") or "").strip()
            if not code.isdigit():
                continue
            code = code[-6:]
            a = acc.setdefault(code, {"sale": [], "rent": []})
            lo, hi = _num(r.get("Compr_min")), _num(r.get("Compr_max"))
            if lo and hi:
                a["sale"].append((lo + hi) / 2)
            lo, hi = _num(r.get("Loc_min")), _num(r.get("Loc_max"))
            if lo and hi:
                a["rent"].append((lo + hi) / 2)
        comuni = {c: {"home_m2": round(sum(a["sale"]) / len(a["sale"])) if a["sale"] else None,
                      "rent_m2": round(sum(a["rent"]) / len(a["rent"]), 2) if a["rent"] else None}
                  for c, a in acc.items()}
        print(f"    {len(comuni)} comuni with residential quotations; "
              f"Milano {comuni.get('015146')}, Roma {comuni.get('058091')}")
        return {"vintage": "OMI, 2° semestre 2018", "_files": [FILE], "comuni": comuni}
