"""What each comune paid in a year, from SIOPE (the treasury records of every payment and receipt of public bodies, MEF
Ragioneria Generale dello Stato) as republished per comune by AgID's Cruscotto Italia, one file per comune downloaded
by pipeline/tools/scarica_cruscotto.py.

Kept apart from cruscotto_territorio because the files are large (about 2 GB in all). Of the payments it keeps the two
headings that budget analysis uses: current spending (title 1: staff, services, waste collection, social care) and
capital spending (title 2: works and investment). The totals also hold money that only passes through the comune (third
party items, cash advances, debt repayments), which says nothing of the services it gives. Only full years are used.

Euros, not rates, so comuni merged since add up; the rates per resident are made in build/comuni.py.
"""

import json

from ..core.paths import RAW
from ..core.source import Source, SourceInfo

DATASET = "siope"
TITLES = {"U1000000000": "spend_current", "U2000000000": "spend_capital"}


class CruscottoSiope(Source):
    info = SourceInfo(
        id="cruscotto_siope",
        title="Pagamenti dei comuni per titolo di spesa (SIOPE), per comune",
        publisher="MEF, Ragioneria Generale dello Stato (SIOPE); ripubblicati da AgID (Cruscotto Italia)",
        homepage="https://cruscotto-italia.dati.gov.it/",
        license="CC BY 4.0",
        description="Per comune: payments of the latest full year, current spending (title 1) and capital spending "
        "(title 2), from the SIOPE treasury records.",
        used_for=["Lenses: current spending and investment of the comune per resident"],
    )

    def fetch(self, force=False):
        from ..tools import scarica_cruscotto
        if not self.offline:
            scarica_cruscotto.main([DATASET])

    def process(self):
        comuni: dict[str, dict] = {}
        years: dict[int, int] = {}
        for f in sorted((RAW / "cruscotto" / DATASET).glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            full = [y for y in (d.get("per_anno") or {}).values() if y and not y.get("parziale") and y.get("voci")]
            if not full:
                continue
            y = max(full, key=lambda y: y["anno"])
            rec = dict.fromkeys(TITLES.values(), 0.0)
            for v in y["voci"]:
                key = TITLES.get(v.get("codice_titolo"))
                if key:
                    rec[key] += v.get("importo_cumulato") or 0
            comuni[f.stem] = {k: round(v) for k, v in rec.items()}
            years[y["anno"]] = years.get(y["anno"], 0) + 1
        print(f"    {len(comuni)} comuni; latest full year: {dict(sorted(years.items()))}")
        latest = max(years, default=None)
        return {"vintage": f"SIOPE, pagamenti {latest}" if latest else "SIOPE", "comuni": comuni, "_files": []}
