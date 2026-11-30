"""ISTAT local labour systems (Sistemi locali del lavoro) 2021: the Italian counterpart of US metro areas."""

import io
import zipfile

from ..core.shp import read_dbf, read_shp_polygons, utm_rings_to_lonlat
from ..core.source import Source, SourceInfo

URL = "https://www.istat.it/wp-content/uploads/2025/09/SLL_2021.zip"
FILE = "SLL_2021.zip"


class IstatSll(Source):
    info = SourceInfo(
        id="istat_sll",
        title="Sistemi locali del lavoro 2021",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/it/informazioni-territoriali-e-cartografiche/sistemi-locali-del-lavoro",
        license="CC BY 4.0",
        description="The 515 local labour systems of 2021: groups of comuni drawn from daily commuting flows in the "
        "2021 census, each named after its main comune. They play the part of US metro areas: every system is a "
        "city on the map, and its comuni are the city's footprint.",
        used_for=["Cities and their footprint", "City population"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            rows = read_dbf(io.BytesIO(z.read("SLL_2021.dbf")))
            shapes = list(read_shp_polygons(io.BytesIO(z.read("SLL_2021.shp"))))
        out = []
        for r, s in zip(rows, shapes):
            out.append({
                "code": r["COD_SLL"], "name": r["SLL_2021"], "region": r["CREG_SLL"], "pop_2021": r["POP_2021"],
                "n_comuni": r["N_COM"], "area_km2": r["SUP_Kmq"], "rings": utm_rings_to_lonlat(s, 200),
            })
        print(f"    {len(out)} local labour systems")
        return {"vintage": "SLL 2021 (geografia comunale al 31/12/2021)", "_files": [FILE], "sll": out}
