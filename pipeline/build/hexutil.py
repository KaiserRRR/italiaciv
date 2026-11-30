"""Hex helpers shared by the builders (from the US cities builder): ring search, nearest land, free cell."""

from __future__ import annotations

import math

from ..core.hexgrid import HexGrid


def ring_search(grid: HexGrid, start: int, max_rings: int):
    """Yield (ring, cell) for every cell within `max_rings` steps of `start`, nearest rings first."""
    seen = {start}
    frontier = [start]
    yield 0, start
    for ring in range(1, max_rings + 1):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield ring, n
        frontier = nxt


def nearest_land(grid: HexGrid, owner: list[int], cell: int, x: float, y: float, state: int, max_rings=8):
    """Nearest Italian land cell to (x, y), preferring region `state`: the first ring with land, plus one more."""
    found_ring = None
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if found_ring is not None and ring > found_ring + 1:
            break
        if owner[c] < 0:
            continue
        found_ring = ring if found_ring is None else found_ring
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else -1


def free_cell(grid: HexGrid, owner, taken: set, cell: int, x: float, y: float, state: int, max_rings=2):
    """Nearest land cell not in `taken` (same region first), or None."""
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if ring == 0 or owner[c] < 0 or c in taken:
            continue
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, ring, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else None


def polygon_anchor(rings: list[list[tuple[float, float]]], shape) -> tuple[float, float]:
    """A point inside a (projected) polygon: the area centroid of its largest ring when that lies inside,
    else the vertex mean, else the middle of the longest horizontal run through the ring's middle row."""
    best, best_a = None, -1.0
    for r in rings:
        a = 0.0
        cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
            f = x0 * y1 - x1 * y0
            a += f
            cx += (x0 + x1) * f
            cy += (y0 + y1) * f
        if abs(a) > best_a and a:
            best_a, best = abs(a), (cx / (3 * a), cy / (3 * a), r)
    if best is None:
        return rings[0][0]
    x, y, ring = best
    if shape.contains(x, y):
        return x, y
    mx = sum(p[0] for p in ring) / len(ring)
    my = sum(p[1] for p in ring) / len(ring)
    if shape.contains(mx, my):
        return mx, my
    ys = sorted(p[1] for p in ring)
    yline = ys[len(ys) // 2] + 1e-6
    xs = sorted(
        x0 + (yline - y0) * (x1 - x0) / (y1 - y0)
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1])
        if (y0 > yline) != (y1 > yline)
    )
    runs = [(xs[k + 1] - xs[k], (xs[k] + xs[k + 1]) / 2) for k in range(0, len(xs) - 1, 2)]
    return (max(runs)[1], yline) if runs else ring[0]
