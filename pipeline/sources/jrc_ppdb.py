"""JRC Open Power Plants Database (JRC-PPDB-OPEN): the generating units ENTSO-E publishes, with capacity and position;
second positions from the WRI Global Power Plant Database.

The JRC links units to WRI ids (JRC_OPEN_LINKAGES.csv), but none of the Italian ones. WRI takes many Italian plants
from the same ENTSO-E list under the same names, with positions checked against other geolocation sources, and the
JRC's own positions are visibly wrong for some (most Tuscan geothermal units sit in Lombardy, Piedmont or the
Marche). So each plant whose name matches exactly one WRI plant of the same fuel also gets WRI's position
(wri_lat/wri_lon); the builder prefers it. Units with no position at all (all wind farms, a few others) keep null
here; the resources builder places them by the comune their name refers to.
"""

import csv
import io
import re
import unicodedata
import zipfile
from collections import defaultdict

from ..core.source import Source, SourceInfo

URL = "https://zenodo.org/api/records/3574566/files/JRC-PPDB-OPEN.ver1.0.zip/content"
FILE = "JRC-PPDB-OPEN.ver1.0.zip"
WRI_URL = "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip"
WRI_FILE = "global_power_plant_database_v_1_3.zip"
IN_SERVICE = {"COMMISSIONED"}
WRI_FUEL = {"Fossil Gas": "Gas", "Fossil gas": "Gas", "Fossil Hard coal": "Coal", "Fossil Oil": "Oil",
            "Hydro Water Reservoir": "Hydro", "Hydro Run-of-river and poundage": "Hydro",
            "Hydro Pumped Storage": "Hydro", "Geothermal": "Geothermal", "Solar": "Solar", "Wind Onshore": "Wind"}


def _key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", s)


def _num(s: str) -> float | None:
    s = (s or "").strip()
    try:
        return float(s)
    except ValueError:
        return None


class JrcPpdb(Source):
    info = SourceInfo(
        id="jrc_ppdb",
        title="JRC Open Power Plants Database (JRC-PPDB-OPEN) v1.0",
        publisher="European Commission, Joint Research Centre; positions also from World Resources Institute, "
                  "Global Power Plant Database v1.3",
        homepage="https://zenodo.org/records/3574566",
        license="CC BY 4.0 (both)",
        description="Every generating unit the ENTSO-E transparency platform lists for Italy (mostly units of 10 MW "
        "and more), with its type, capacity, status and position, as of about 2019. Where WRI's database holds the "
        "same plant under the same name, its position is used. Wind farms carry no position. Small plants and "
        "rooftop solar are not in the database, and plants closed or converted after 2019 may still be listed as "
        "in service.",
        used_for=["Power plants on the map (resources)", "Mapped power by region"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)
        self.download(WRI_URL, WRI_FILE, force=force, expect_binary=True)

    def _wri(self) -> dict:
        """(name key, WRI fuel) → [(lat, lon)] for the Italian WRI plants."""
        with zipfile.ZipFile(self.raw_dir / WRI_FILE) as z:
            rows = csv.DictReader(io.StringIO(z.read("global_power_plant_database.csv").decode("utf-8")))
            out = defaultdict(list)
            for r in rows:
                if r["country"] == "ITA" and r["latitude"] and r["longitude"]:
                    out[(_key(r["name"]), r["primary_fuel"])].append((float(r["latitude"]), float(r["longitude"])))
        return out

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            name = next(n for n in z.namelist() if n.endswith("JRC_OPEN_UNITS.csv"))
            rows = list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig"))))
        wri = self._wri()
        units, out = [], 0
        for r in rows:
            if r["country"] != "Italy":
                continue
            if r["status_g"] not in IN_SERVICE:
                out += 1
                continue
            lat, lon = _num(r["lat"]), _num(r["lon"])
            year = _num(r["year_commissioned"])
            if year and year <= 1899:  # a placeholder (two gas units, the next year in the file is 1963), not a date
                year = None
            hits = wri.get((_key(r["name_p"]), WRI_FUEL.get(r["type_g"].strip())), [])
            w = hits[0] if len(hits) == 1 else None
            units.append({
                "plant": r["eic_p"], "plant_name": " ".join(r["name_p"].split()), "unit": r["name_g"].strip(),
                "type": r["type_g"].strip(), "mw": _num(r["capacity_g"]),
                "lat": lat, "lon": lon, "wri_lat": w[0] if w else None, "wri_lon": w[1] if w else None,
                "nuts2": r["NUTS2"].strip() or None, "year": int(year) if year else None,
            })
        placed = sum(1 for u in units if u["lat"] is not None)
        mw = sum(u["mw"] or 0 for u in units)
        n_wri = sum(1 for u in units if u["wri_lat"] is not None)
        print(f"    {len(units)} Italian units in service ({mw:,.0f} MW), {placed} with a JRC position, "
              f"{n_wri} with a WRI position by name; {out} decommissioned or mothballed left out")
        return {"vintage": "JRC-PPDB-OPEN v1.0 (ENTSO-E, about 2019); WRI GPPD v1.3", "_files": [FILE, WRI_FILE],
                "units": units}
