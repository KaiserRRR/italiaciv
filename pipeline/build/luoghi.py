"""Placing sites (ports, airports, power plants, wonders, bases…) on the map: lon/lat → the Italian land cell at the
point (or the nearest within a few rings), the comune and local labour system of that cell, the region."""

from __future__ import annotations

import math

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim

SITE_RINGS = 2


class Locator:
    def __init__(self, rings: int = SITE_RINGS):
        world = load_interim("_world")
        com = load_interim("_comuni")["comuni"]
        bounds = load_interim("istat_confini")
        self.world = world
        self.grid = HexGrid(**world["grid"])
        self.proj = MapProjection(**world["projection"])
        self.owner, self.county, self.geoids = world["owner"], world["county"], world["counties"]
        abbr_of = {s["fips"]: s["abbr"] for s in bounds["states"]}
        self.abbrs = [abbr_of.get(f) for f in world["states"]]
        self.sll_of = {c["geoid"]: c["sll"] for c in com}
        self.rings = rings

    def land_cell(self, x: float, y: float, rings: int | None = None) -> int:
        grid, owner = self.grid, self.owner
        cell = grid.cell_at(x, y)
        if cell < 0:
            return -1
        if owner[cell] >= 0:
            return cell
        seen, frontier = {cell}, [cell]
        for _ in range(self.rings if rings is None else rings):
            ring = list(dict.fromkeys(n for c in frontier for n in grid.neighbours(c) if n not in seen))
            seen.update(ring)
            land = [n for n in ring if owner[n] >= 0]
            if land:
                return min(land, key=lambda n: math.dist(grid.center(*grid.col_row(n)), (x, y)))
            frontier = ring
        return -1

    def at_cell(self, cell: int, x: float, y: float) -> dict:
        ci = self.county[cell]
        geoid = self.geoids[ci] if ci >= 0 else None
        return {"x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid,
                "cbsa": self.sll_of.get(geoid) if geoid else None, "state": self.abbrs[self.owner[cell]]}

    def place(self, lon, lat, rings: int | None = None) -> dict | None:
        """Where a lon/lat point sits on the map, or None (off the map / no Italian land within reach)."""
        if lon is None or lat is None:
            return None
        x, y = self.proj(lon, lat)
        cell = self.land_cell(x, y, rings)
        return None if cell < 0 else self.at_cell(cell, x, y)
