"""ISTAT generalised administrative boundaries (regions, provinces, municipalities) at 1 January 2025."""

import io
import zipfile

from ..core.shp import read_dbf, read_shp_polygons, utm_rings_to_lonlat
from ..core.source import Source, SourceInfo

YEAR = 2025
URL = f"https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/{YEAR}/Limiti0101{YEAR}_g.zip"
FILE = f"Limiti0101{YEAR}_g.zip"

# Short codes for the regions (ISTAT has none); used where the US map shows a state's postal abbreviation.
ABBR = {
    1: "PIE", 2: "VDA", 3: "LOM", 4: "TAA", 5: "VEN", 6: "FVG", 7: "LIG", 8: "EMR", 9: "TOS", 10: "UMB",
    11: "MAR", 12: "LAZ", 13: "ABR", 14: "MOL", 15: "CAM", 16: "PUG", 17: "BAS", 18: "CAL", 19: "SIC", 20: "SAR",
}
# Bilingual official names read long on a map: keep the Italian half.
SHORT = {"Valle d'Aosta/Vallée d'Aoste": "Valle d'Aosta", "Trentino-Alto Adige/Südtirol": "Trentino-Alto Adige"}


class IstatConfini(Source):
    info = SourceInfo(
        id="istat_confini",
        title=f"Confini delle unità amministrative a fini statistici al 1° gennaio {YEAR} (versione generalizzata)",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/notizia/confini-delle-unita-amministrative-a-fini-statistici-al-1-gennaio-2018-2/",
        license="CC BY 4.0",
        description="Outlines of the 20 regions, the 107 provinces and metropolitan cities and the 7,896 comuni "
        "(WGS84 / UTM 32N, generalised). They decide which region and comune each hex belongs to.",
        used_for=["Map: land vs. sea", "Region borders", "Comune lookup for lenses"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def _layer(self, z: zipfile.ZipFile, stem: str, thin_m: float):
        base = f"{stem}0101{YEAR}_g/{stem}0101{YEAR}_g_WGS84"
        rows = read_dbf(io.BytesIO(z.read(base + ".dbf")))
        shapes = list(read_shp_polygons(io.BytesIO(z.read(base + ".shp"))))
        if len(rows) != len(shapes):
            raise ValueError(f"{stem}: {len(rows)} dbf rows but {len(shapes)} shapes")
        return [(r, utm_rings_to_lonlat(s, thin_m)) for r, s in zip(rows, shapes)]

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            regions = [
                {"fips": f"{r['COD_REG']:02d}", "abbr": ABBR[r["COD_REG"]], "name": SHORT.get(r["DEN_REG"], r["DEN_REG"]),
                 "official": r["DEN_REG"], "rings": rings}
                for r, rings in self._layer(z, "Reg", 250)
            ]
            provinces = [
                {"code": f"{r['COD_UTS']:03d}", "sigla": r["SIGLA"], "name": r["DEN_UTS"], "type": r["TIPO_UTS"],
                 "region": f"{r['COD_REG']:02d}"}
                for r, _ in self._layer(z, "ProvCM", 1e9)
            ]
            comuni = [
                {"geoid": r["PRO_COM_T"], "name": r["COMUNE"], "state_fips": f"{r['COD_REG']:02d}",
                 "province": f"{r['COD_UTS']:03d}", "area_km2": round(r["Shape_Area"] / 1e6, 3), "rings": rings}
                for r, rings in self._layer(z, "Com", 120)
            ]
        print(f"    {len(regions)} regions, {len(provinces)} provinces, {len(comuni)} comuni")
        return {
            "vintage": f"ISTAT, confini al 1° gennaio {YEAR}",
            "_files": [FILE],
            "states": regions,
            "provinces": provinces,
            "counties": comuni,
        }
