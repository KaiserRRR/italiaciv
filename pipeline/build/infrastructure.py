"""Tile improvements: motorways, major roads and railways rasterised onto hex links, plus ports and airports.

Lines are never shipped as polylines. Each Natural Earth 1:10m line is sampled every 800 m along its length and
snapped to hex-centre links exactly as in the US builder (see hexlinks.py). Natural Earth gives no country outside
the US, so lines come from the Italian window and a link is kept when at least one end is Italian land and neither
end is foreign land.

Class 0 ("Autostrada", the US Interstate slot): expressways that Natural Earth types as a major highway. Class 1:
other highways and roads at scale rank <= MAJOR_MAX_SCALERANK. Rail at scale rank <= RAIL_MAX_SCALERANK (tier 0
main line <= RAIL_MAIN_SCALERANK). Ports and airports come from their own sources when their interims exist.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.paths import INTERIM
from ..core.store import load_interim, load_interim_payload, write_web
from .hexlinks import links_of, sample_cells
from .luoghi import Locator

REQUIRES = ["_world", "_comuni", "natural_earth_roads", "natural_earth", "istat_confini"]
PRODUCES = ["infrastructure.json"]

MAJOR_MAX_SCALERANK = 6
MOTORWAY_TYPES = {"Major Highway", "Beltway"}
ROAD_TYPES = {"Major Highway", "Secondary Highway", "Road", "Beltway"}
RAIL_MAX_SCALERANK = 7
RAIL_MAIN_SCALERANK = 5
ROAD_CLASSES = [{"id": "interstate", "name": "Autostrada"}, {"id": "major", "name": "Strada principale"}]
RAIL_TIERS = [{"id": "main", "name": "Linea principale"}, {"id": "secondary", "name": "Linea secondaria"}]
HUBS = {"L": "Grande scalo (10 milioni di passeggeri e oltre)", "M": "Scalo medio (1-10 milioni)",
        "S": "Scalo piccolo (100.000-1 milione)", "N": "Scalo minore (meno di 100.000)"}

RULES = {
    "roads": "Natural Earth 1:10m roads in Italy, sampled every 800 m and snapped to hex-centre links. Class 0 "
             "(motorway): every expressway Natural Earth types as a major highway. Class 1: other highways and "
             f"roads at Natural Earth scale rank {MAJOR_MAX_SCALERANK} or less, where no motorway already joins the "
             "same two hexes.",
    "rail": f"Natural Earth 1:10m railways at scale rank {RAIL_MAX_SCALERANK} or less, sampled every 800 m and "
            f"snapped to hex-centre links; tier 0 (main line) is scale rank {RAIL_MAIN_SCALERANK} or less. Lines "
            "abroad are clipped. Natural Earth holds only part of the real network and carries no owner or traffic data.",
    "ports": "",
    "airports": "",
}


def _route_key(name: str) -> tuple:
    digits = "".join(ch for ch in name if ch.isdigit())
    return (len(digits) or 9, int(digits) if digits else 999, name)


def build_roads(grid, proj, owner, ne):
    cls_of = defaultdict(lambda: 9)
    names = defaultdict(Counter)
    for f in ne["roads"]:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        motorway = bool(f["expressway"]) and f["type"] in MOTORWAY_TYPES
        major = sr <= MAJOR_MAX_SCALERANK and f["type"] in ROAD_TYPES
        if not (motorway or major):
            continue
        cls = 0 if motorway else 1
        name = (f["name"] or "").strip() or None
        for line in f["lines"]:
            pts = [proj(lon, lat) for lon, lat in line]
            for run in sample_cells(grid, pts):
                for a, b in links_of(grid, run):
                    if (owner[a] < 0 and owner[b] < 0) or owner[a] == -2 or owner[b] == -2:
                        continue
                    if cls < cls_of[(a, b)]:
                        cls_of[(a, b)] = cls
                        names[(a, b)].clear()
                    if cls == cls_of[(a, b)] and name:
                        names[(a, b)][name] += 1
    return [[a, b, cls, min(names[(a, b)], key=_route_key) if names[(a, b)] else None]
            for (a, b), cls in sorted(cls_of.items())]


def build_rail(grid, proj, owner, ne, foreign_idx):
    tier_of = {}

    def keep(x, y):
        return foreign_idx.locate(x, y) < 0

    for f in ne["rail"]:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        if sr > RAIL_MAX_SCALERANK:
            continue
        tier = 0 if sr <= RAIL_MAIN_SCALERANK else 1
        for line in f["lines"]:
            pts = [proj(lon, lat) for lon, lat in line]
            for run in sample_cells(grid, pts, keep):
                for a, b in links_of(grid, run):
                    if owner[a] == -2 or owner[b] == -2 or (owner[a] < 0 and owner[b] < 0):
                        continue
                    tier_of[(a, b)] = min(tier, tier_of.get((a, b), 9))
    return [[a, b, t] for (a, b), t in sorted(tier_of.items())]


def optional(name):
    """The payload of an optional source's interim, or None when it was never processed."""
    return load_interim_payload(name) if (INTERIM / f"{name}.json").exists() else None


def build_ports(loc: Locator, src: dict | None) -> list[dict]:
    if not src:
        return []
    out = []
    for p in src["data"]["ports"]:
        at = loc.place(p["lon"], p["lat"])
        if at is None:
            continue
        out.append({k: p.get(k) for k in ("id", "name", "type", "tons", "domestic", "foreign", "imports", "exports",
                                          "passengers", "containers_teu")} | {"year": p.get("year") or src["data"].get("year"), **at})
    out.sort(key=lambda p: -(p["tons"] or 0))
    for r, p in enumerate(out, 1):
        p["rank"] = r
    return out


def build_airports(loc: Locator, src: dict | None) -> list[dict]:
    if not src:
        return []
    out = []
    for a in src["data"]["airports"]:
        at = loc.place(a["lon"], a["lat"])
        if at is None:
            continue
        pax = a.get("enplanements")
        hub = None if pax is None else "L" if pax >= 10e6 else "M" if pax >= 1e6 else "S" if pax >= 1e5 else "N"
        out.append({"id": a["id"], "name": a["name"], "city": a.get("city"), "hub": hub, "enplanements": pax,
                    "enplanements_prev": a.get("enplanements_prev"), "cargo_lbs": a.get("cargo_lbs"),
                    "cargo_tonnes": a.get("cargo_tonnes"), "year": a.get("year") or src["data"].get("year"), **at})
    out.sort(key=lambda a: -(a["enplanements"] or 0))
    return out


def build() -> None:
    world = load_interim("_world")
    grid, proj, owner = HexGrid(**world["grid"]), MapProjection(**world["projection"]), world["owner"]
    ne = load_interim("natural_earth_roads")
    foreign = load_interim("natural_earth")["countries"]
    foreign_idx = ShapeIndex([Shape([[proj(lon, lat) for lon, lat in r] for r in c["rings"]]) for c in foreign], cell_km=500)
    roads = build_roads(grid, proj, owner, ne)
    rail = build_rail(grid, proj, owner, ne, foreign_idx)
    loc = Locator()
    porti, aeroporti = optional("porti"), optional("aeroporti")
    ports, airports = build_ports(loc, porti), build_airports(loc, aeroporti)
    rules = dict(RULES)
    if porti:
        rules["ports"] = porti["data"].get("rule", "")
    if aeroporti:
        rules["airports"] = aeroporti["data"].get("rule", "")
    ne_vintage = load_interim_payload("natural_earth_roads")["vintage"]
    write_web("infrastructure.json", {
        "version": 1,
        "vintage": {"roads": ne_vintage, "rail": ne_vintage, "ports": porti["vintage"] if porti else None,
                    "airports": aeroporti["vintage"] if aeroporti else None},
        "sources": ["natural_earth_roads"] + (["porti"] if porti else []) + (["aeroporti"] if aeroporti else []),
        "rules": rules, "road_classes": ROAD_CLASSES, "rail_tiers": RAIL_TIERS, "hubs": HUBS,
        "roads": roads, "rail": rail, "ports": ports, "airports": airports,
    })
    road_cells = {c for a, b, *_ in roads for c in (a, b) if owner[c] >= 0}
    rail_cells = {c for a, b, _ in rail for c in (a, b) if owner[c] >= 0}
    land = sum(1 for o in owner if o >= 0)
    n0 = sum(1 for r in roads if r[2] == 0)
    print(f"    roads: {n0} motorway + {len(roads) - n0} major links on {len(road_cells)} of {land} land hexes; "
          f"rail: {len(rail)} links on {len(rail_cells)} hexes; {len(ports)} ports, {len(airports)} airports")
