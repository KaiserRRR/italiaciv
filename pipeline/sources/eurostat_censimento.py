"""Eurostat Census 2021 (Census Hub) tables for Italy: occupations by region, country of birth and housing tenure by
province (NUTS 3). JSON-stat from the Eurostat dissemination API."""

import json

from ..core.source import Source, SourceInfo

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
TABLES = {
    # file key: (dataset, filters)
    "occupation": ("cens_21empo_r2", "age=TOTAL&sex=T&wstatus=TOTAL&geoLevel=nuts2"),
    "birth": ("cens_21cob_r3", "age=TOTAL&sex=T&geoLevel=nuts3"),
    "tenure": ("cens_21hhct_r3", "hhcomp=TOTAL&geoLevel=nuts3"),
}


def jsonstat_rows(doc: dict) -> list[dict]:
    """JSON-stat 2.0 → [{dim: category id, ..., "value": v}] for the non-empty cells."""
    ids, size = doc["id"], doc["size"]
    cats = []
    for d in ids:
        index = doc["dimension"][d]["category"]["index"]
        order = sorted(index, key=index.get) if isinstance(index, dict) else index
        cats.append(order)
    out = []
    for flat, v in doc["value"].items():
        flat = int(flat)
        coord = {}
        for k in range(len(ids) - 1, -1, -1):
            coord[ids[k]] = cats[k][flat % size[k]]
            flat //= size[k]
        coord["value"] = v
        out.append(coord)
    return out


class EurostatCensimento(Source):
    info = SourceInfo(
        id="eurostat_censimento",
        title="Census 2021 (Census Hub): occupations, country of birth, housing tenure",
        publisher="Eurostat, from ISTAT's permanent census",
        homepage="https://ec.europa.eu/eurostat/web/population-demography/population-housing-censuses",
        license="Eurostat: free re-use with acknowledgement of the source",
        description="Italy's 2021 census as published by Eurostat: employed persons by occupation (ISCO-08 major "
        "groups) by region, residents by country of birth (Italy or abroad) by province, and private households by "
        "tenure (owner, tenant, other) by province.",
        used_for=["City View: workforce by occupation (region)", "City View: origins (province)",
                  "Homeownership (province)"],
    )

    def fetch(self, force=False):
        for key, (ds, flt) in TABLES.items():
            self.download(f"{API}/{ds}?{flt}&lang=en", f"{ds}.json", force=force)

    def process(self):
        out = {}
        for key, (ds, _) in TABLES.items():
            doc = json.loads((self.raw_dir / f"{ds}.json").read_text(encoding="utf-8"))
            rows = [r for r in jsonstat_rows(doc) if r["geo"].startswith("IT")]
            labels = {d: doc["dimension"][d]["category"].get("label", {}) for d in doc["id"]}
            out[key] = {"dataset": ds, "rows": rows, "labels": labels}
            print(f"    {ds}: {len(rows)} Italian cells")
        return {"vintage": "Eurostat, censimento 2021", "_files": [f"{ds}.json" for ds, _ in TABLES.values()], **out}
