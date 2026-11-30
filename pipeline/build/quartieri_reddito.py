"""Estimated income per OMI zone: the MEF income of each CAP carried to the zones with OpenStreetMap addresses.

Standard library only, so the point-in-polygon test is a ray cast against the zone's edges bucketed in horizontal bands.
"""

from __future__ import annotations

import bisect

MIN_POINTS = 15
ROUND_EUR = 100
BAND_EDGES = 8


class _Shape:
    def __init__(self, polys):
        edges = []
        self.polys = polys
        for poly in polys:
            for ring in poly:
                for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
                    if y0 != y1:
                        edges.append((x0, y0, x1, y1))
        ys = [p[1] for poly in polys for ring in poly for p in ring]
        xs = [p[0] for poly in polys for ring in poly for p in ring]
        self.x0, self.x1, self.y0, self.y1 = min(xs), max(xs), min(ys), max(ys)
        self.nb = max(1, min(256, len(edges) // BAND_EDGES))
        self.h = (self.y1 - self.y0) / self.nb or 1.0
        self.bands = [[] for _ in range(self.nb)]
        for e in edges:
            a = self._band(min(e[1], e[3]))
            b = self._band(max(e[1], e[3]))
            for k in range(a, b + 1):
                self.bands[k].append(e)

    def _band(self, y):
        return min(self.nb - 1, max(0, int((y - self.y0) / self.h)))

    def contains(self, x, y):
        inside = False
        for x0, y0, x1, y1 in self.bands[self._band(y)]:
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                inside = not inside
        return inside


def _round(v):
    return int(round(v / ROUND_EUR) * ROUND_EUR)


def comune_income(caps: dict) -> int | None:
    n = sum(v[0] for v in caps.values())
    return _round(sum(v[1] for v in caps.values()) / n) if n else None


def estimate(zones: list, caps: dict, pts: dict) -> list:
    """For each zone (dict with "rings": polygons of rings of (lon, lat)): [euro, cap (5 digits), share %, points] or None."""
    ok = [(la, lo, c) for la, lo, c in zip(pts["lat"], pts["lon"], pts["cap"]) if f"{c:05d}" in caps]
    ok.sort()
    lats = [p[0] for p in ok]
    income = {c: v[1] / v[0] for c, v in caps.items()}
    out = []
    for z in zones:
        polys = [[[tuple(p) for p in ring] for ring in poly] for poly in (z["rings"] or [])]
        if not polys:
            out.append(None)
            continue
        sh = _Shape(polys)
        count: dict[int, int] = {}
        for i in range(bisect.bisect_left(lats, sh.y0), bisect.bisect_right(lats, sh.y1)):
            la, lo, c = ok[i]
            if sh.x0 <= lo <= sh.x1 and sh.contains(lo, la):
                count[c] = count.get(c, 0) + 1
        n = sum(count.values())
        if n < MIN_POINTS:
            out.append(None)
            continue
        value = sum(income[f"{c:05d}"] * k for c, k in count.items()) / n
        top = max(count, key=lambda c: (count[c], -c))
        out.append([_round(value), f"{top:05d}", round(count[top] * 100 / n), n])
    return out
