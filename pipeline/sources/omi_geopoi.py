"""Agenzia delle Entrate OMI house-price quotations and zone outlines, 1st half of 2026, from the public GEOPOI service.

Every comune is split into OMI zones (centre, semi-centre, periphery, suburbs, rural). For each zone the Agenzia gives
a min-max range of sale prices (€/m²) and rents (€/m² per month) by building type and condition. The outlines come as
one KML per comune. The download itself is pipeline/tools/scarica_omi.py (slow on purpose).

Comuni are named by their cadastral (Belfiore) code; they are joined to today's ISTAT codes by name within the
province, then by the code pairs of the 2018 OMI file (data/raw/omi_quotazioni) for names that changed.
"""

import csv
import io
import json
import re
import unicodedata

from ..core.paths import RAW
from ..core.source import Source, SourceInfo
from ..core.store import load_interim

SEMESTRE = "20261"
HOMES = {"Abitazioni civili", "Abitazioni di tipo economico", "Ville e Villini"}
ORDER = ["Abitazioni civili", "Abitazioni di tipo economico", "Ville e Villini", "Abitazioni signorili"]


def _norm(s: str) -> str:
    s = (s or "").split("/")[0]
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", s)


def _mid(lo, hi):
    return (lo + hi) / 2 if lo and hi else None


def _rings(block: str) -> list:
    out = []
    for tag in ("outerBoundaryIs", "innerBoundaryIs"):
        for b in re.findall(rf"<{tag}>(.*?)</{tag}>", block, re.S):
            c = re.search(r"<coordinates>(.*?)</coordinates>", b, re.S)
            if c:
                pts = [p.split(",") for p in c.group(1).split()]
                out.append([(round(float(p[0]), 5), round(float(p[1]), 5)) for p in pts if len(p) >= 2])
    return out


def _placemarks(kml: str):
    for p in re.findall(r"<Placemark>(.*?)</Placemark>", kml, re.S):
        d = dict(re.findall(r'<Data name="([^"]+)">\s*<displayName>[^<]*</displayName>\s*<value>(.*?)</value>', p, re.S))
        polys = [r for r in (_rings(b) for b in re.findall(r"<Polygon>(.*?)</Polygon>", p, re.S)) if r]
        if polys:
            yield d.get("CODCOM", "").strip(), d.get("CODZONA", "").strip(), polys


class OmiGeopoi(Source):
    info = SourceInfo(
        id="omi_geopoi",
        title="Quotazioni immobiliari e zone OMI, 1° semestre 2026",
        publisher="Agenzia delle Entrate, Osservatorio del Mercato Immobiliare",
        homepage="https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/",
        license="CC BY 4.0, «Agenzia delle Entrate - OMI»",
        description="For every OMI zone of every comune: its name, band (centre, semi-centre, periphery, suburb, rural), "
        "outline, and the min-max sale price (€/m²) and rent (€/m² per month) of homes by type and condition. Read "
        "from the public GEOPOI map service one zone at a time, as AgID's Cruscotto Italia does; the outlines are the "
        "service's free provincial download. Quotations are indicative ranges from the Agenzia's surveys, not prices of "
        "single sales.",
        used_for=["Home value lens (€/m²)", "OMI zones map layer", "City and region home values and rents"],
    )

    def fetch(self, force=False):
        from ..tools import scarica_omi
        if not self.offline:
            scarica_omi.perimetri()
            scarica_omi.quotazioni()

    def _lookup(self) -> dict:
        """Belfiore code → today's ISTAT code."""
        comuni = load_interim("_comuni")
        rows = comuni.get("comuni") if isinstance(comuni, dict) else comuni
        conf = load_interim("istat_confini")
        sig_of = {p["code"]: p["sigla"] for p in conf["provinces"]}
        by_name: dict[str, list] = {}
        for c in rows:
            by_name.setdefault(_norm(c["name"]), []).append((c["geoid"], sig_of.get(c["province"])))
        current = {c["geoid"] for c in rows}
        old = {}
        f = RAW / "omi_quotazioni" / "QI_294577_1_20182_VALORI_utf8.csv"
        if f.exists():
            for r in csv.DictReader(io.StringIO(f.read_text(encoding="utf-8", errors="replace"))):
                code = (r.get("Comune_ISTAT") or "").strip()
                if code.isdigit():
                    old[(r.get("Comune_amm") or "").strip()] = code[-6:].zfill(6)
        alias = {"CASTEGNERONANTO": "024027"}  # 2025 merger the 2025 boundaries predate: under Castegnero
        out, miss = {}, []
        for fc in sorted((self.raw_dir / "comuni").glob("*.json")):
            sig = fc.stem
            for c in json.loads(fc.read_text(encoding="utf-8")):
                bel, name = c["CODCOM"], c["DIZIONE"]
                cand = by_name.get(_norm(name), [])
                pick = [g for g, s in cand if s == sig]
                if not pick and len(cand) == 1:  # a comune now in a newer province (Monza, Fermo, Barletta…)
                    pick = [cand[0][0]]
                if not pick and old.get(bel) in current:
                    pick = [old[bel]]
                if not pick and len(cand) > 1:
                    pick = [cand[0][0]]
                if not pick and _norm(name) in alias:
                    pick = [alias[_norm(name)]]
                if pick:
                    out[bel] = pick[0]
                else:
                    miss.append(f"{name} ({sig})")
        print(f"    Belfiore → ISTAT: {len(out)} joined, {len(miss)} not: {miss[:12]}")
        return out

    def process(self):
        lookup = self._lookup()
        shapes: dict[tuple, list] = {}
        files = []
        for k in sorted((self.raw_dir / "perimetri" / SEMESTRE).glob("*.kml")):
            for bel, zona, polys in _placemarks(k.read_text(encoding="utf-8", errors="replace")):
                shapes[(bel or k.stem, zona)] = polys
        zones, comuni = [], {}
        qdir = self.raw_dir / "quotazioni" / SEMESTRE
        for f in sorted(qdir.glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            istat = lookup.get(d["codcom"])
            if not istat:
                continue
            sale, rent = [], []
            for z in d["zone"]:
                rows = [r for r in z.get("residenziale") or [] if r["tipologia"] in ORDER]
                if not rows:
                    continue
                norm = [r for r in rows if r["stato"] == "NORMALE"] or rows
                norm.sort(key=lambda r: ORDER.index(r["tipologia"]))
                ref = norm[0]
                for r in norm:
                    if r["tipologia"] in HOMES:
                        if _mid(r["cv_min"], r["cv_max"]):
                            sale.append(_mid(r["cv_min"], r["cv_max"]))
                        if _mid(r["loc_min"], r["loc_max"]):
                            rent.append(_mid(r["loc_min"], r["loc_max"]))
                zones.append({
                    "comune": istat, "codcom": d["codcom"], "zona": z["zona"], "fascia": z["fascia"],
                    "dizione": z["dizione"], "link": z["link_zona"], "tipo": ref["tipologia"],
                    "buy": [ref["cv_min"], ref["cv_max"]], "rent": [ref["loc_min"], ref["loc_max"]],
                    "rows": [[r["tipologia"], r["stato"], r["cv_min"], r["cv_max"], r["loc_min"], r["loc_max"]] for r in rows],
                    "rings": shapes.get((d["codcom"], z["zona"])),
                })
            comuni[istat] = {"home_m2": round(sum(sale) / len(sale)) if sale else None,
                             "rent_m2": round(sum(rent) / len(rent), 2) if rent else None, "zones": len(d["zone"])}
        with_shape = sum(1 for z in zones if z["rings"])
        print(f"    {len(zones)} residential zones in {len(comuni)} comuni, {with_shape} with an outline; "
              f"Milano {comuni.get('015146')}, Roma {comuni.get('058091')}")
        return {"vintage": "OMI, 1° semestre 2026", "semestre": SEMESTRE, "_files": files,
                "comuni": comuni, "zones": zones}
