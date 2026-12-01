"""Helpers for the site layers (wonders, military): hexes a boundary covers, land area inside a boundary,
name normalisation and small checks. No build() here: this is not a builder."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ..core.geo import MAP_UNIT_KM, Shape, ShapeIndex
from ..core.store import load_interim

LAND_STEP_KM = 1.0


def plain(s) -> str:
    """lower case, no accents, words separated by single spaces."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def covered_cells(grid, owner, shapes: list[Shape]) -> list[int]:
    """Italian land cells whose centre lies inside any of the (projected) shapes."""
    out, dy = set(), 1.5 * grid.radius
    for s in shapes:
        x0, y0, x1, y1 = s.bbox
        for row in range(max(0, int(y0 / dy) - 1), min(grid.rows, int(y1 / dy) + 2)):
            for col in range(grid.cols):
                cx, cy = grid.center(col, row)
                if x0 <= cx <= x1 and y0 <= cy <= y1 and s.contains(cx, cy):
                    idx = grid.index(col, row)
                    if owner[idx] >= 0:
                        out.add(idx)
    return sorted(out)


@lru_cache(maxsize=1)
def land_index(proj_key: tuple) -> ShapeIndex:
    """Point-in-land test on the ISTAT comune outlines (projected)."""
    from ..core.geo import MapProjection

    proj = MapProjection(*proj_key)
    shapes = [Shape([[proj(lon, lat) for lon, lat in r] for r in c["rings"]]) for c in load_interim("istat_confini")["counties"]]
    return ShapeIndex(shapes, 100.0)


@lru_cache(maxsize=1)
def _comune_meta():
    b = load_interim("istat_confini")
    abbr = {s["fips"]: s["abbr"] for s in b["states"]}
    return [c["geoid"] for c in b["counties"]], {c["geoid"]: abbr.get(c["state_fips"]) for c in b["counties"]}


def comune_at(loc, x: float, y: float) -> str | None:
    """ISTAT code of the comune whose outline holds the projected point, or None (at sea, abroad)."""
    k = land_index((loc.proj.min_x, loc.proj.max_y, loc.proj.margin)).locate(x, y)
    return _comune_meta()[0][k] if k >= 0 else None


def refine(loc, at: dict | None, x: float, y: float) -> dict | None:
    """The Locator answers with the comune that dominates the site's hex (hexes are 5 km wide); when the point
    itself lies inside a comune outline, use that comune (and its labour system and region) instead."""
    if at is None:
        return None
    g = comune_at(loc, x, y)
    if g:
        region = _comune_meta()[1]
        at = dict(at, county=g, cbsa=loc.sll_of.get(g), state=region.get(g) or at["state"])
    return at


def land_area_km2(shape: Shape, proj) -> tuple[float, float]:
    """(land km², whole-boundary km²) of a projected shape, sampled on a LAND_STEP_KM grid: land is any point inside
    an ISTAT comune outline. Small shapes (fewer than ~20 samples) are measured exactly and counted as land."""
    from ..core.osm import ring_area

    # even-odd area of the rings
    rings = sorted(shape.rings, key=ring_area, reverse=True)
    from ..core.geo import ring_contains

    total = 0.0
    for k, r in enumerate(rings):
        depth = sum(1 for big in rings[:k] if ring_contains(big, *r[0]))
        total += ring_area(r) * (-1 if depth % 2 else 1)
    total_km2 = max(total, 0.0) * MAP_UNIT_KM ** 2
    if total_km2 < 20 * LAND_STEP_KM ** 2:
        return total_km2, total_km2
    idx = land_index((proj.min_x, proj.max_y, proj.margin))
    step = LAND_STEP_KM / MAP_UNIT_KM
    x0, y0, x1, y1 = shape.bbox
    inside = land = 0
    y = y0 + step / 2
    while y < y1:
        x = x0 + step / 2
        while x < x1:
            if shape.contains(x, y):
                inside += 1
                land += idx.locate(x, y) >= 0
            x += step
        y += step
    if not inside:
        return total_km2, total_km2
    return total_km2 * land / inside, total_km2


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v))


def load_web(web_dir, name):
    p = Path(web_dir) / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cell_checker(web_dir):
    """A function telling whether a value is an Italian land cell of web_dir/world.json, plus the comune and
    city id sets (empty when the files are missing)."""
    world = load_web(web_dir, "world.json") or {}
    cities = load_web(web_dir, "cities.json") or []
    g = world.get("grid") or {}
    n = (g.get("cols") or 0) * (g.get("rows") or 0)
    owner = world.get("owner") or []

    def ok(c):
        return isinstance(c, int) and not isinstance(c, bool) and (not n or 0 <= c < n) and \
            (not owner or (c < len(owner) and owner[c] >= 0))

    return ok, {c["geoid"] for c in world.get("counties") or []}, {c["id"] for c in cities}
