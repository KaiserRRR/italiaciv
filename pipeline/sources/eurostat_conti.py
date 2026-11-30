"""Eurostat regional accounts by NUTS 3 (Italian provinces): GDP, gross value added and employment by industry."""

import json

from ..core.source import Source, SourceInfo
from .eurostat_censimento import jsonstat_rows

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
SINCE = 2019
TABLES = {
    "gdp": ("nama_10r_3gdp", "unit=MIO_EUR"),
    "gva": ("nama_10r_3gva", "unit=CP_MEUR"),
    "emp": ("nama_10r_3empers", "unit=THS&wstatus=EMP"),
}


class EurostatConti(Source):
    info = SourceInfo(
        id="eurostat_conti",
        title="Regional economic accounts by NUTS 3: GDP, gross value added and employment by industry",
        publisher="Eurostat, from ISTAT's territorial accounts",
        homepage="https://ec.europa.eu/eurostat/web/national-accounts/data/database",
        license="Eurostat: free re-use with acknowledgement of the source",
        description="For each Italian province: GDP at current market prices, gross value added at basic prices by "
        "industry (NACE groups) in million euro, and employed persons by industry counted where they work "
        "(thousands). The finest official level for these figures: cities and comuni get their province's value "
        "in proportion to their residents, an estimate the panels mark as such.",
        used_for=["Gold yield (GDP)", "Food, production, science and culture yields (workers by industry)",
                  "GDP by industry"],
    )

    def fetch(self, force=False):
        for ds, flt in TABLES.values():
            self.download(f"{API}/{ds}?{flt}&geoLevel=nuts3&sinceTimePeriod={SINCE}&lang=en", f"{ds}.json", force=force)

    def process(self):
        out = {"labels": {}}
        for key, (ds, _) in TABLES.items():
            doc = json.loads((self.raw_dir / f"{ds}.json").read_text(encoding="utf-8"))
            rows = [r for r in jsonstat_rows(doc) if r["geo"].startswith("IT") and r["value"] is not None]
            # the latest year that covers (almost) every province: single areas sometimes run a year ahead
            per_year: dict = {}
            for r in rows:
                if len(r["geo"]) == 5:
                    per_year.setdefault(int(r["time"]), set()).add(r["geo"])
            most = max(len(g) for g in per_year.values())
            latest = max(y for y, g in per_year.items() if len(g) >= 0.95 * most)
            vals: dict = {}
            for r in rows:
                if int(r["time"]) == latest:
                    vals.setdefault(r["geo"], {})[r.get("nace_r2", "TOTAL")] = r["value"]
            out[key] = {"year": latest, "values": vals}
            out["labels"][key] = doc["dimension"].get("nace_r2", {}).get("category", {}).get("label", {})
            if key == "gdp":
                out["geo_names"] = doc["dimension"]["geo"]["category"]["label"]
            print(f"    {ds}: {len(vals)} Italian areas, year {latest}")
        return {"vintage": f"Eurostat, conti regionali NUTS 3 (PIL {out['gdp']['year']}, occupati {out['emp']['year']})",
                "_files": [f"{ds}.json" for ds, _ in TABLES.values()], **out}
