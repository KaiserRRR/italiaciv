"""Eurostat tables used for trade routes and the military layer: rail freight between NUTS 2 regions, national
road freight loaded and unloaded by NUTS 3 province, and general-government defence spending (COFOG 02)."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict

from ..core.source import Source, SourceInfo

API = "https://ec.europa.eu/eurostat/api/dissemination"
RAIL_YEAR = 2020  # tran_r_rago is published every five years (2005, 2010, 2015, 2020)


def jsonstat_records(doc: dict):
    """(dimension dict, value, status) for every cell of a JSON-stat 2.0 answer that has a value or a status."""
    dims, sizes = doc["id"], doc["size"]
    rev = {d: {i: c for c, i in doc["dimension"][d]["category"]["index"].items()} for d in dims}
    vals, stat = doc.get("value") or {}, doc.get("status") or {}
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    for flat in set(vals) | set(stat):
        n, co = int(flat), []
        for s in reversed(sizes):
            co.append(n % s)
            n //= s
        co.reverse()
        yield {d: rev[d][co[j]] for j, d in enumerate(dims)}, vals.get(flat), stat.get(flat)


class EurostatRailOD(Source):
    info = SourceInfo(
        id="eurostat_rail_od",
        title=f"Railway transport: goods by NUTS 2 region of loading and unloading, {RAIL_YEAR} (tran_r_rago)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/tran_r_rago/default/table",
        license="Eurostat reuse policy (Commission Decision 2011/833/EU): reuse allowed with acknowledgement",
        description=f"Tonnes of goods carried by rail in {RAIL_YEAR} between each pair of NUTS 2 regions of loading and "
        "unloading, as reported by Italy. Eurostat publishes this table only every five years, and many pairs are "
        "confidential (flag C) and left blank.",
        used_for=["Trade routes between regions"],
    )
    FILE = f"tran_r_rago_IT_{RAIL_YEAR}.json"

    def fetch(self, force=False):
        self.download(f"{API}/statistics/1.0/data/TRAN_R_RAGO?geo=IT&time={RAIL_YEAR}", self.FILE, force=force)

    def process(self):
        doc = json.loads((self.raw_dir / self.FILE).read_text(encoding="utf-8"))
        pairs, confidential = [], 0
        for rec, v, st in jsonstat_records(doc):
            if v is None:
                confidential += st is not None and "c" in st.lower()
                continue
            pairs.append({"load": rec["c_load"], "unload": rec["c_unload"], "tonnes": v})
        print(f"    {len(pairs)} region pairs with tonnes in {RAIL_YEAR}; {confidential} confidential cells")
        return {"vintage": f"Eurostat tran_r_rago, {RAIL_YEAR} (updated {doc.get('updated', '')[:10]})",
                "_files": [self.FILE], "year": RAIL_YEAR, "unit": "tonnes", "pairs": pairs,
                "confidential": confidential}


class EurostatRoadRegions(Source):
    info = SourceInfo(
        id="eurostat_road_regions",
        title="National road freight transport by NUTS 3 region of loading and of unloading (road_go_na_rl3g, road_go_na_ru3g)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/road_go_na_rl3g/default/table",
        license="Eurostat reuse policy (Commission Decision 2011/833/EU): reuse allowed with acknowledgement",
        description="Thousand tonnes of goods loaded and unloaded in each Italian province by Italian-registered "
        "lorries on national journeys, in total and, for loading, by NST 2007 group of goods (food, chemicals, "
        "metals...). Eurostat publishes loading and unloading separately, not the matrix between provinces.",
        used_for=["Trade zones: road freight loaded and unloaded, main goods loaded by road"],
    )
    TABLES = {"loaded": "road_go_na_rl3g", "unloaded": "road_go_na_ru3g"}
    START = 2022

    def fetch(self, force=False):
        for t in self.TABLES.values():
            self.download(f"{API}/sdmx/2.1/data/{t}/?format=SDMX-CSV&compressed=false&startPeriod={self.START}",
                          f"{t}.csv", force=force)

    def process(self):
        out, years = defaultdict(lambda: defaultdict(dict)), set()
        goods = defaultdict(lambda: defaultdict(dict))
        for key, t in self.TABLES.items():
            text = (self.raw_dir / f"{t}.csv").read_text(encoding="utf-8-sig")
            for r in csv.DictReader(io.StringIO(text)):
                geo = r.get("geo") or ""
                if not geo.startswith("IT") or len(geo) != 5 or r.get("unit") != "THS_T":
                    continue
                try:
                    v = float(r["OBS_VALUE"])
                except (TypeError, ValueError):
                    continue
                y = int(r["TIME_PERIOD"])
                if r.get("nst07") != "TOTAL":
                    if key == "loaded" and r["nst07"].startswith("GT"):
                        goods[geo][r["nst07"]][y] = v
                    continue
                years.add(y)
                out[geo][key][y] = v
        year = max(y for y in years if sum(1 for g in out.values() if y in g.get("loaded", {})) > 50)
        prov = {g: {"loaded_kt": v["loaded"].get(year), "unloaded_kt": v["unloaded"].get(year),
                    "goods_kt": {c: ys[year] for c, ys in sorted(goods[g].items()) if year in ys}} for g, v in out.items()}
        print(f"    {len(prov)} Italian NUTS 3 provinces, year {year}")
        return {"vintage": f"Eurostat road_go_na_rl3g / road_go_na_ru3g, {year}", "_files": [f"{t}.csv" for t in self.TABLES.values()],
                "year": year, "unit": "thousand tonnes", "provinces": prov}


class EurostatDefence(Source):
    info = SourceInfo(
        id="eurostat_cofog_defence",
        title="General government expenditure by function: defence (COFOG 02), Italy (gov_10a_exp)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/gov_10a_exp/default/table",
        license="Eurostat reuse policy (Commission Decision 2011/833/EU): reuse allowed with acknowledgement",
        description="Total expenditure of Italy's general government on defence (COFOG division 02: military and "
        "civil defence, foreign military aid, defence R&D), in million euro and as a share of GDP. National only.",
        used_for=["Military: national defence spending"],
    )
    FILE = "gov_10a_exp_IT_GF02.json"

    def fetch(self, force=False):
        self.download(f"{API}/statistics/1.0/data/gov_10a_exp?geo=IT&cofog99=GF02&sector=S13&na_item=TE"
                      "&unit=MIO_EUR&unit=PC_GDP&sinceTimePeriod=2015", self.FILE, force=force)

    def process(self):
        doc = json.loads((self.raw_dir / self.FILE).read_text(encoding="utf-8"))
        by = defaultdict(dict)
        for rec, v, _ in jsonstat_records(doc):
            if v is not None:
                by[int(rec["time"])][rec["unit"]] = v
        year = max(y for y, u in by.items() if "MIO_EUR" in u)
        series = {str(y): {"eur": round(u["MIO_EUR"] * 1e6) if "MIO_EUR" in u else None,
                           "pct_gdp": round(u["PC_GDP"] / 100, 4) if "PC_GDP" in u else None} for y, u in sorted(by.items())}
        print(f"    defence spending {year}: {by[year]['MIO_EUR']:,.0f} million euro")
        return {"vintage": f"Eurostat gov_10a_exp, COFOG 02, {year}", "_files": [self.FILE], "year": year, "series": series}
