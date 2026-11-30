"""OpenStreetMap geometry from Overpass `out geom` answers: closed rings (lon, lat) for ways and multipolygon
relations, and the area of a set of rings on the map projection."""

from __future__ import annotations

from typing import Callable


def _key(p) -> tuple[float, float]:
    return (round(p[0], 7), round(p[1], 7))


def join_rings(segments: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """Join way segments end to end into closed rings. Segments that cannot be closed are dropped."""
    segs = [list(s) for s in segments if len(s) >= 2]
    rings = []
    while segs:
        ring = segs.pop()
        changed = True
        while _key(ring[0]) != _key(ring[-1]) and changed:
            changed = False
            for k, s in enumerate(segs):
                if _key(s[0]) == _key(ring[-1]):
                    ring += s[1:]
                elif _key(s[-1]) == _key(ring[-1]):
                    ring += s[::-1][1:]
                elif _key(s[-1]) == _key(ring[0]):
                    ring = s[:-1] + ring
                elif _key(s[0]) == _key(ring[0]):
                    ring = s[::-1][:-1] + ring
                else:
                    continue
                segs.pop(k)
                changed = True
                break
        if _key(ring[0]) == _key(ring[-1]) and len(ring) >= 4:
            rings.append(ring)
    return rings


def element_rings(el: dict) -> list[list[tuple[float, float]]]:
    """Rings of an Overpass element with geometry (`out geom`): a closed way, or a relation's outer and inner
    members joined into rings (inner rings are returned too: an even-odd test makes them holes)."""
    if el.get("type") == "way":
        pts = [(g["lon"], g["lat"]) for g in el.get("geometry") or [] if g]
        return [pts] if len(pts) >= 4 and _key(pts[0]) == _key(pts[-1]) else []
    if el.get("type") == "relation":
        segs = []
        for m in el.get("members") or []:
            if m.get("type") != "way" or m.get("role") not in ("outer", "inner", ""):
                continue
            pts = [(g["lon"], g["lat"]) for g in m.get("geometry") or [] if g]
            if len(pts) >= 2:
                segs.append(pts)
        return join_rings(segs)
    return []


def ring_area(ring: list[tuple[float, float]]) -> float:
    s = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
        s += x0 * y1 - x1 * y0
    return abs(s) / 2


def rings_area_km2(rings_ll, proj: Callable, unit_km: float) -> float:
    """Area of a bag of rings (even-odd: inner rings subtract) in km², on an equal-area projection whose units
    are `unit_km` km. Inner rings are told apart by containment of their first point in a larger ring."""
    from .geo import ring_contains

    prj = [[proj(lon, lat) for lon, lat in r] for r in rings_ll]
    prj.sort(key=ring_area, reverse=True)
    total = 0.0
    for k, r in enumerate(prj):
        depth = sum(1 for big in prj[:k] if ring_contains(big, *r[0]))
        total += ring_area(r) * (-1 if depth % 2 else 1)
    return max(total, 0.0) * unit_km * unit_km


def simplify(ring, step_deg: float = 0.0005):
    """Drop points closer than `step_deg` to the last kept one (keeps the ring closed); ~50 m at Italian latitudes."""
    if len(ring) <= 8:
        return [(round(x, 5), round(y, 5)) for x, y in ring]
    out = [ring[0]]
    for p in ring[1:-1]:
        q = out[-1]
        if abs(p[0] - q[0]) >= step_deg or abs(p[1] - q[1]) >= step_deg:
            out.append(p)
    out.append(ring[-1])
    if len(out) < 4:
        out = [ring[0], ring[len(ring) // 3], ring[2 * len(ring) // 3], ring[-1]]
    return [(round(x, 5), round(y, 5)) for x, y in out]
