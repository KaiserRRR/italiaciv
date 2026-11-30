"""Quartieri: one file per comune with its OMI zones, for the full-screen "Quartieri" view (web/js/ext/quartieri).

The outlines stay in the original lon/lat of the Agenzia delle Entrate (WGS84), simplified to 8 m and written as
integers in 1e-5 degrees (about 1 m), the first point of a ring absolute and then deltas. Unlike omi.json (80 m, map
units, one 13 MB file for the layer on the hex map) these are meant to be laid over street tiles, so they must follow
the streets.

web/data/quartieri/{istat}.json  one comune: name, semester, comune-wide medians, zones with every home type; in the 41
                                 comuni with MEF income by CAP also "income" {avg, zones} and per zone "w" =
                                 [estimated income €/year, main CAP, its share of the zone's points %, points] or null
web/data/quartieri/index.json    istat -> [name, province sigla, zones, lon, lat], for search and the entry points
"""

from __future__ import annotations

import json
import math
import statistics

from ..core.geo import MapProjection
from ..core.store import WEB_DATA, load_interim, load_interim_payload, atomic_write_text
from . import quartieri_reddito

REQUIRES = ["_world", "_comuni", "omi_geopoi", "istat_confini", "mef_cap", "osm_cap"]
PRODUCES = ["quartieri/index.json"]

TOLERANCE_M = 8.0
M_PER_DEG = 111_320.0
URL = "https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/stampaomi.php?{cc}/{l}/{s}/R/{z}/0/0"


def _mid(r):
    return (r[0] + r[1]) / 2 if r and r[0] and r[1] else None


def _ring(ring, kx):
    pts = [(lon * kx * M_PER_DEG, lat * M_PER_DEG) for lon, lat in ring]
    keep_idx = _dp_idx(pts, TOLERANCE_M)
    q = []
    for i in keep_idx:
        p = (round(ring[i][0] * 1e5), round(ring[i][1] * 1e5))
        if not q or p != q[-1]:
            q.append(p)
    if len(q) > 1 and q[0] == q[-1]:
        q.pop()
    if len(q) < 3:
        return None
    out = [q[0][0], q[0][1]]
    for (x0, y0), (x1, y1) in zip(q, q[1:]):
        out += [x1 - x0, y1 - y0]
    return out


def _dp_idx(pts, tol):
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy)
        best, k = -1.0, -1
        for i in range(a + 1, b):
            if n:
                d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / n
            else:
                d = math.dist(pts[i], pts[a])
            if d > best:
                best, k = d, i
        if best > tol:
            keep[k] = True
            stack += [(a, k), (k, b)]
    return [i for i, f in enumerate(keep) if f]


def _med(vals):
    vals = [v for v in vals if v]
    return round(statistics.median(vals), 2) if vals else None


def build() -> None:
    payload = load_interim_payload("omi_geopoi")
    omi = payload["data"]
    sem = str(omi["semestre"])
    sem_label = f"{sem[-1]}° semestre {sem[:4]}"
    comuni = load_interim("_comuni")["comuni"]
    names = {c["geoid"]: c["name"] for c in comuni}
    proj = MapProjection(**load_interim("_world")["projection"])
    seat = {c["geoid"]: proj.inverse(c["x"], c["y"]) for c in comuni}
    conf = load_interim("istat_confini")
    for c in conf["counties"]:
        names.setdefault(c["geoid"], c["name"])
    prov_of = {c["geoid"]: c["province"] for c in conf["counties"]}
    sigla = {p["code"]: p["sigla"] for p in conf["provinces"]}

    by: dict[str, list] = {}
    for z in omi["zones"]:
        by.setdefault(z["comune"], []).append(z)

    caps_of = load_interim("mef_cap")["comuni"]
    points_of = load_interim("osm_cap")["comuni"]

    outdir = WEB_DATA / "quartieri"
    outdir.mkdir(parents=True, exist_ok=True)
    keep_files = {"index.json"}
    index = {}
    total = 0
    for istat, zs in sorted(by.items()):
        lat0 = next((ring[0][1] for z in zs for poly in (z["rings"] or []) for ring in poly if ring), 0.0)
        kx = math.cos(math.radians(lat0)) if lat0 else 1.0
        out_zones = []
        caps = caps_of.get(istat)
        income = quartieri_reddito.estimate(zs, caps, points_of[istat]) if caps and istat in points_of else None
        bx0 = by0 = 1e9
        bx1 = by1 = -1e9
        for zi, z in enumerate(zs):
            rings = [r for r in (_ring(ring, kx) for poly in (z["rings"] or []) for ring in poly) if r]
            for r in rings:
                x = y = 0
                for k in range(0, len(r), 2):
                    x += r[k]
                    y += r[k + 1]
                    bx0, bx1, by0, by1 = min(bx0, x), max(bx1, x), min(by0, y), max(by1, y)
            out_zones.append({
                "z": z["zona"], "f": z["fascia"], "d": z["dizione"], "l": z["link"], "t": z["tipo"],
                "b": z["buy"], "r": z["rent"], "rows": z["rows"], "p": rings,
                **({"w": income[zi]} if income else {}),
            })
        buys = [_mid(z["b"]) for z in out_zones]
        rents = [_mid(z["r"]) for z in out_zones]
        yields = [r * 12 / b * 100 if r and b else None for b, r in zip(buys, rents)]
        has_geo = bx0 < 1e9
        name = names.get(istat) or istat
        head = {
            "version": 1, "istat": istat, "name": name, "cc": zs[0]["codcom"], "semestre": sem, "vintage": sem_label,
            "source": "Agenzia delle Entrate, OMI", "url": URL,
            "encoding": "p: rings of [x0, y0, dx, dy, ...] in 1e-5 degrees (lon, lat), first point absolute, then deltas; not closed",
            "median": {"b": _med(buys), "r": _med(rents), "y": _med(yields)},
            "bbox": [bx0 / 1e5, by0 / 1e5, bx1 / 1e5, by1 / 1e5] if has_geo else None,
            "zones": out_zones,
        }
        if income:
            head["income"] = {"avg": quartieri_reddito.comune_income(caps), "zones": sum(1 for w in income if w)}
        atomic_write_text(outdir / f"{istat}.json", json.dumps(head, separators=(",", ":"), ensure_ascii=False))
        keep_files.add(f"{istat}.json")
        total += len(out_zones)
        index[istat] = [
            name, sigla.get(prov_of.get(istat), ""), len(out_zones),
            round((bx0 + bx1) / 2e5, 5) if has_geo else round(seat[istat][0], 5),
            round((by0 + by1) / 2e5, 5) if has_geo else round(seat[istat][1], 5),
        ]
    atomic_write_text(outdir / "index.json", json.dumps({"version": 1, "vintage": sem_label, "comuni": index}, separators=(",", ":"), ensure_ascii=False))
    for f in outdir.glob("*.json"):
        if f.name not in keep_files:
            f.unlink()
    size = sum(f.stat().st_size for f in outdir.glob("*.json")) / 1e6
    print(f"    {len(index)} comuni, {total} zones, {size:.1f} MB in web/data/quartieri/")
