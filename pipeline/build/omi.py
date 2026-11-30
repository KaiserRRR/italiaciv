"""OMI zones on the map: every residential OMI zone with its outline (map units), band, and price ranges, for the
"Prezzi delle case" layer; and, per hex, the mean sale price of the zones under its lattice points, for the home lens.

Hex value: the hex is sampled on the same lattice as the comuni (comuni.py, every 1.4 km); each point takes the price of
the OMI zone it falls in (middle of the min-max range of the zone's reference home type). Rural zones (band R) count
only when no built-up zone (B centre, C semi-centre, D periphery, E suburb) reaches the hex, so a hex with a town is
priced where its homes are, not by its fields.
"""

from __future__ import annotations

import math

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, save_interim, write_web
from .comuni import LATTICE_STEP
from .world import hex_lattice

REQUIRES = ["_world", "_comuni", "omi_geopoi"]
PRODUCES = ["omi.json", "_omi_hex"]

FASCE = {"B": "Centrale", "C": "Semicentrale", "D": "Periferica", "E": "Suburbana", "R": "Extraurbana"}
TOLERANCE = 0.4  # map units (80 m): Douglas-Peucker tolerance for the outlines


def _dp(pts: list, tol: float) -> list:
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1e-9
        best, k = -1.0, -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / n if (dx or dy) else math.dist(pts[i], pts[a])
            if d > best:
                best, k = d, i
        if best > tol:
            keep[k] = True
            stack += [(a, k), (k, b)]
    return [p for p, f in zip(pts, keep) if f]


def thin(ring: list[tuple[float, float]]) -> list[int] | None:
    """Simplified ring as integers in tenths of a map unit (20 m), the first point absolute and then deltas."""
    pts = _dp(ring, TOLERANCE)
    if len(pts) < 4:
        return None
    q = [(round(x * 10), round(y * 10)) for x, y in pts]
    out = [q[0][0], q[0][1]]
    for (x0, y0), (x1, y1) in zip(q, q[1:]):
        out += [x1 - x0, y1 - y0]
    return out


def mid(r):
    return (r[0] + r[1]) / 2 if r and r[0] and r[1] else None


def build() -> None:
    world = load_interim("_world")
    payload = load_interim_payload("omi_geopoi")
    omi = payload["data"]
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])

    zones, shapes, shape_zone = [], [], []
    for z in omi["zones"]:
        rings_m = [[proj(lon, lat) for lon, lat in ring] for poly in (z["rings"] or []) for ring in poly]
        rings_m = [r for r in rings_m if len(r) >= 4]
        k = len(zones)
        zones.append({
            "c": z["comune"], "z": z["zona"], "f": z["fascia"], "d": z["dizione"], "l": z["link"], "cc": z["codcom"],
            "t": z["tipo"], "b": z["buy"], "r": z["rent"], "rows": z["rows"],
            "p": [t for t in (thin(r) for r in rings_m) if t],
        })
        if rings_m and mid(z["buy"]):
            shapes.append(Shape(rings_m))
            shape_zone.append(k)
    index = ShapeIndex(shapes, cell_km=25.0)

    lattice = hex_lattice(grid.radius, LATTICE_STEP)
    owner = world["owner"]
    home = [None] * len(owner)
    for i in range(len(owner)):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        built, rural = [], []
        for ox, oy in lattice:
            s = index.locate(cx + ox, cy + oy)
            if s < 0:
                continue
            z = zones[shape_zone[s]]
            (rural if z["f"] == "R" else built).append(mid(z["b"]))
        vals = built or rural
        if vals:
            home[i] = round(sum(vals) / len(vals))

    with_zones = {z["c"] for z in zones}
    write_web("omi.json", {
        "version": 1, "encoding": "rings: integers in tenths of a map unit, first point absolute, then deltas", "vintage": payload.get("vintage") or omi.get("vintage"), "semestre": omi["semestre"],
        "source": "omi_geopoi", "fasce": FASCE,
        "url": "https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/stampaomi.php?{cc}/{l}/{s}/R/{z}/0/0",
        "names": {c["geoid"]: c["name"] for c in load_interim("_comuni")["comuni"] if c["geoid"] in with_zones},
        "zones": zones,
    })
    save_interim("_omi_hex", {"home": home, "vintage": omi.get("vintage")}, vintage=omi.get("vintage"))
    n = sum(1 for v in home if v is not None)
    print(f"    {len(zones)} zones ({len(shapes)} with outline and price); {n} hexes priced")
