"""MIT: the large dams of Italy (attributes) with their positions from the AINOP infrastructure register.

The dam list has no coordinates; AINOP lists every large dam as an IDRICA_DIGA work with a WGS84 point. They are
joined on the dam name (letters and digits only). A name AINOP holds more than once keeps all its points; the
builder picks the one in the dam's region.
"""

import csv
import io
import re
from collections import defaultdict

from ..core.source import Source, SourceInfo

DIGHE_URL = ("https://dati.mit.gov.it/catalog/dataset/c6856ab7-7f9c-4801-9f25-8f4dd6885ab3/resource/"
             "47809210-3302-4c7a-9d48-35fff2f896b3/download/grandi-dighe-italiane.csv")
DIGHE_FILE = "grandi-dighe-italiane.csv"
AINOP_URL = ("https://dati.mit.gov.it/catalog/dataset/cc7737e6-94e6-400b-a5f9-56ea5a92b3a5/resource/"
             "1665eafb-030e-4da0-bdeb-3119ab522c84/download/infrastruttura-dighe-risorse-idriche.csv")
AINOP_FILE = "infrastruttura-dighe-risorse-idriche.csv"


def _key(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def _num(s: str) -> float | None:
    s = (s or "").strip().replace(".", "").replace(",", ".") if "," in (s or "") else (s or "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _year(s: str) -> int | None:
    s = (s or "").strip()
    return int(s) if s.isdigit() else None


def _read(path, delimiter=","):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return list(csv.DictReader(io.StringIO(text), delimiter=delimiter))


class MitDighe(Source):
    info = SourceInfo(
        id="mit_dighe",
        title="Grandi dighe italiane; AINOP, infrastrutture dighe e risorse idriche",
        publisher="Ministero delle Infrastrutture e dei Trasporti, DG Dighe e infrastrutture idriche ed elettriche; "
                  "Archivio informatico nazionale delle opere pubbliche (AINOP)",
        homepage="https://dati.mit.gov.it/catalog/dataset/grandi-dighe-italiane",
        license="CC BY 4.0",
        description="The 532 large dams under national supervision (over 15 m high or holding over 1 million m³): "
        "main use, height and reservoir volume under law 584/1994, construction years; positioned with the AINOP "
        "register of public works. The volume is the design volume, not what the reservoir holds today.",
        used_for=["Large reservoirs on the map (resources)"],
    )

    def fetch(self, force=False):
        self.download(DIGHE_URL, DIGHE_FILE, force=force)
        self.download(AINOP_URL, AINOP_FILE, force=force)

    def process(self):
        points = defaultdict(list)
        for r in _read(self.raw_dir / AINOP_FILE, ";"):
            if r["tipologia_infrastruttura"].strip() != "IDRICA_DIGA":
                continue
            m = re.match(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)", r["coordinate_geografiche"].strip())
            if m:
                points[_key(r["nome_opera"])].append([float(m.group(1)), float(m.group(2))])
        dams, missing = [], []
        for r in _read(self.raw_dir / DIGHE_FILE):
            name = " ".join(r["Diga"].split())
            pts = points.get(_key(name), [])
            if not pts:
                missing.append(name)
            vol_col = next(k for k in r if k.startswith("Volume"))
            h_col = next(k for k in r if k.startswith("Altezza"))
            dams.append({
                "name": name, "use": r["Utilizzazione prevalente"].strip().capitalize() or None,
                "province": r["Prov."].strip() or None, "region": r["Regione"].strip() or None,
                "height_m": _num(r[h_col]), "volume_mm3": _num(r[vol_col]),
                "kind": r["Classifica diga"].strip().capitalize() or None,
                "year_start": _year(r["Anno inizio lavori"]), "year_end": _year(r["Anno fine lavori"]),
                "points": pts,
            })
        vol = sum(d["volume_mm3"] or 0 for d in dams)
        print(f"    {len(dams)} large dams, {vol:,.0f} million m³ of design volume; "
              f"{len(dams) - len(missing)} with an AINOP position, "
              f"{sum(1 for d in dams if len(d['points']) > 1)} with more than one; missing: {missing}")
        return {"vintage": "MIT, grandi dighe (aggiornamento 4 marzo 2022); AINOP", "_files": [DIGHE_FILE, AINOP_FILE],
                "dams": dams}
