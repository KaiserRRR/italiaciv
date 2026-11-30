"""Eurostat maritime transport: goods handled in the main Italian ports (mar_go_am_it); positions from UN/LOCODE,
MIT AINOP and, as a last resort, the ISTAT outline of the port's comune.

ISTAT's own table (TRAMAR_3 on esploradati.istat.it) has the same ports, but the server refuses connections after a
few requests, so the Eurostat table, which ISTAT supplies under the EU maritime statistics directive, is used.
"""

import csv
import io
import re
from collections import defaultdict

from ..core.source import Source, SourceInfo
from ..core.store import load_interim

START = 2024
EUROSTAT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/mar_go_am_it/"
                f"A..TOTAL.TOTAL.THS_T.TOTAL+IT.?format=SDMX-CSV&startPeriod={START}&compressed=false")
EUROSTAT_FILE = "mar_go_am_it.csv"
LOCODE_URL = "https://raw.githubusercontent.com/datasets/un-locode/main/data/code-list.csv"
LOCODE_FILE = "un-locode-code-list.csv"
AINOP_URL = ("https://dati.mit.gov.it/catalog/dataset/cc7737e6-94e6-400b-a5f9-56ea5a92b3a5/resource/"
             "444a4c82-768b-4b79-808c-96e3a3628389/download/infrastruttura-porto.csv")
AINOP_FILE = "infrastruttura-porto.csv"
AGGREGATES = {"IT004", "IT88P"}  # Eurostat groupings of minor ports, not one place
NAMES = {"ITFAL": "Falconara Marittima", "ITFCO": "Fiumicino", "ITPFX": "Porto Foxi (Sarroch)", "ITREG": "Reggio Calabria"}


def _key(s: str) -> str:
    return re.sub(r"[^A-Z]", "", s.upper())


def _locode_ll(s: str) -> tuple[float, float] | None:
    """'4425N 00857E' â†’ (lon, lat)."""
    m = re.match(r"(\d{2})(\d{2})([NS])\s+(\d{3})(\d{2})([EW])", (s or "").strip())
    if not m:
        return None
    lat = int(m.group(1)) + int(m.group(2)) / 60
    lon = int(m.group(4)) + int(m.group(5)) / 60
    return (-lon if m.group(6) == "W" else lon, -lat if m.group(3) == "S" else lat)


def _centroid(ring: list) -> tuple[float, float]:
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        f = x0 * y1 - x1 * y0
        a += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    return (cx / (3 * a), cy / (3 * a)) if a else (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


def _median(v: list[float]) -> float:
    v = sorted(v)
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


class Porti(Source):
    info = SourceInfo(
        id="porti",
        title="Gross weight of goods handled in main ports, Italy (mar_go_am_it)",
        publisher="Eurostat, from ISTAT data; positions UN/LOCODE (UNECE), MIT AINOP, ISTAT",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/mar_go_am_it/default/table",
        license="Eurostat: reuse with attribution (CC BY 4.0); AINOP CC BY 4.0; UN/LOCODE free reuse",
        description="Goods loaded and unloaded in each main Italian port in a year, in thousands of tonnes, and the "
        "part of it coming from or going to another Italian port. A port is the whole port area, placed at one point.",
        used_for=["Ports on the map (infrastructure)"],
    )

    def fetch(self, force=False):
        self.download(EUROSTAT_URL, EUROSTAT_FILE, force=force)
        self.download(LOCODE_URL, LOCODE_FILE, force=force)
        self.download(AINOP_URL, AINOP_FILE, force=force)

    def process(self):
        obs = defaultdict(dict)  # (port, year) -> {(direct, partner): thousand t}
        for r in csv.DictReader(io.StringIO((self.raw_dir / EUROSTAT_FILE).read_text(encoding="utf-8-sig"))):
            if r["OBS_VALUE"].strip():
                obs[(r["rep_mar"], int(r["TIME_PERIOD"]))][(r["direct"], r["par_mar"])] = float(r["OBS_VALUE"])
        year = max(y for p, y in obs if p == "IT")

        locode = {}
        for r in csv.DictReader(io.StringIO((self.raw_dir / LOCODE_FILE).read_text(encoding="utf-8"))):
            if r["Country"] == "IT":
                locode["IT" + r["Location"]] = r
        raw = (self.raw_dir / AINOP_FILE).read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        ainop = defaultdict(list)  # port name key -> [(lon, lat)]
        for r in csv.DictReader(io.StringIO(text), delimiter=";"):
            m = re.match(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)", r["coordinate_geografiche"].strip())
            name = re.match(r"\s*porto\s+(?:commerciale\s+)?di\s+(.+)", r["nome_infrastruttura"], re.I)
            if m and name:
                ainop[_key(name.group(1))].append((float(m.group(1)), float(m.group(2))))
        comuni = {_key(c["name"]): c for c in load_interim("istat_confini")["counties"]}  # needs istat_confini processed

        def scale(v):
            return None if v is None else round(v * 1000)

        ports, how = [], defaultdict(list)
        for (rep, y), v in sorted(obs.items()):
            if y != year or rep == "IT":
                continue
            code = rep.split("_0", 1)[-1]
            if code in AGGREGATES:
                continue
            lo = locode.get(code, {})
            name = NAMES.get(code) or (lo.get("Name") or code).strip()
            ll, src = _locode_ll(lo.get("Coordinates")), "UN/LOCODE"
            if ll is None and ainop.get(_key(name)):
                pts = ainop[_key(name)]
                ll, src = (_median([p[0] for p in pts]), _median([p[1] for p in pts])), "AINOP"
            if ll is None:  # the comune of that name ('Falconara' â†’ Falconara Marittima, if only one starts so)
                same = [c for k, c in comuni.items() if k == _key(name)] or \
                       [c for k, c in comuni.items() if k.startswith(_key(name))]
                if len(same) == 1:
                    ll, src = _centroid(max(same[0]["rings"], key=len)), f"centre of the comune of {same[0]['name']}"
            how[src if ll else "no position (left off the map)"].append(name)
            total, nat = v.get(("TOTAL", "TOTAL")), v.get(("TOTAL", "IT"))
            ports.append({
                "id": code, "name": f"Porto di {name}" if not name.startswith("Porto") else name, "type": "coastal",
                "lon": round(ll[0], 5) if ll else None, "lat": round(ll[1], 5) if ll else None,
                "tons": scale(total), "domestic": scale(nat),
                "foreign": scale(total - nat) if total is not None and nat is not None else None,
                "imports": scale(v.get(("IN", "TOTAL"))), "exports": scale(v.get(("OUT", "TOTAL"))),
                "passengers": None, "containers_teu": None, "year": year,
            })
        ports.sort(key=lambda p: -(p["tons"] or 0))
        country = obs[("IT", year)].get(("TOTAL", "TOTAL"))
        print(f"    {len(ports)} ports in {year}, {sum(p['tons'] or 0 for p in ports) / 1e6:,.1f} Mt handled "
              f"(country total, national traffic counted once: {country / 1e3:,.1f} Mt); positions: "
              + "; ".join(f"{k} {len(v)}" + (f" ({', '.join(v)})" if k != "UN/LOCODE" else "") for k, v in how.items()))
        rule = (f"The main Italian ports in Eurostat's maritime statistics ({len(ports)} ports, {year}), by goods "
                "loaded plus unloaded, in tonnes. Exports and imports stand for goods loaded and unloaded; domestic is "
                "the traffic with other Italian ports. Each port is placed at its UN/LOCODE point (else the AINOP works "
                "of that port, else the centre of its comune); two Eurostat groupings of minor ports are left out.")
        return {"vintage": f"Eurostat mar_go_am_it, {year}", "_files": [EUROSTAT_FILE, LOCODE_FILE, AINOP_FILE],
                "year": year, "rule": rule, "ports": ports}
