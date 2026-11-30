"""ISTAT BES dei territori (Benessere equo e sostenibile), 2025 edition: indicators by province."""

import io
import zipfile

from ..core.source import Source, SourceInfo
from .istat_indicatori import read_xlsx

URL = "https://www.istat.it/wp-content/uploads/2025/06/Bes_dei_territori_edizione_2025.zip"
FILE = "Bes_dei_territori_edizione_2025.zip"
MEMBER = "Indicatori_per_provincia_sesso_ed.2025.xlsx"
# Indicators kept: id -> (code, higher is better)
KEEP = {
    "life_expectancy": "01SAL001",      # years at birth
    "avoidable_mortality": "01SAL020",  # per 10,000, 0-74, standardised
    "cancer_mortality": "01SAL006",     # per 10,000, 20-64, standardised
    "hospital_emigration": "12SER025",  # % of hospital stays in another region
    "available_income": "04BEC001P",    # € per head
}


def _num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(".", "").replace(",", ".") if "," in str(v) else str(v).strip()
    try:
        return float(s)
    except ValueError:
        return None  # "....", "-", ".."


class IstatBes(Source):
    info = SourceInfo(
        id="istat_bes",
        title="Bes dei territori, edizione 2025 (indicatori per provincia)",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/statistiche-per-temi/focus/benessere-e-sostenibilita/la-misurazione-del-benessere-bes/il-bes-dei-territori/",
        license="CC BY 4.0",
        description="ISTAT's measures of equitable and sustainable well-being for the 107 provinces: here life "
        "expectancy at birth, avoidable mortality (0-74) and cancer mortality (20-64), standardised rates for the "
        "Wellbeing index, and hospital emigration (stays in a hospital of another region) for access to care. Each "
        "indicator's latest year, both sexes.",
        used_for=["Wellbeing lens (health outcomes)", "Access to care lens (hospital emigration)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            data = z.read(MEMBER)
        rows = read_xlsx(io.BytesIO(data), 0)
        head = rows[0]
        years = [(k, int(h[1:])) for k, h in enumerate(head) if isinstance(h, str) and h.startswith("V") and h[1:].isdigit()]
        col = {h: k for k, h in enumerate(head)}
        codes = {v: k for k, v in KEEP.items()}
        out: dict[str, dict] = {}
        used_year: dict[str, int] = {}
        for r in rows[1:]:
            if not r or r[col["CODICE"]] not in codes or (r[col["SESSO"]] or "").strip().lower() != "totale":
                continue
            key = codes[r[col["CODICE"]]]
            terr = (r[col["TERRITORIO"]] or "").strip()
            best = None
            for k, y in years:
                v = _num(r[k] if k < len(r) else None)
                if v is not None:
                    best = (y, v)
            if best:
                out.setdefault(terr, {})[key] = best[1]
                used_year[key] = max(used_year.get(key, 0), best[0])
        print(f"    {len(out)} territories; latest years {used_year}")
        return {"vintage": "ISTAT, Bes dei territori 2025", "_files": [FILE], "years": used_year, "territories": out}
