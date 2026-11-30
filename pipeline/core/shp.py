"""Esri shapefiles (polygons) and their .dbf tables, read with the standard library only.

ISTAT publishes its boundaries in WGS84 / UTM zone 32N (EPSG:32632); `utm_to_lonlat` turns those metres back into
degrees so the rest of the pipeline can project them like every other source.
"""

from __future__ import annotations

import math
import struct
from typing import IO, Iterator

# --- UTM (WGS84) inverse, Snyder 1987 eqs. 8-12..8-25 ------------------------------------------------------

_A = 6378137.0
_F = 1 / 298.257223563
_E2 = _F * (2 - _F)
_EP2 = _E2 / (1 - _E2)
_K0 = 0.9996
_E1 = (1 - math.sqrt(1 - _E2)) / (1 + math.sqrt(1 - _E2))


def utm_to_lonlat(e: float, n: float, zone: int = 32) -> tuple[float, float]:
    """UTM easting/northing (metres, northern hemisphere) → (lon, lat) in degrees."""
    lon0 = math.radians(zone * 6 - 183)
    x = e - 500000.0
    m = n / _K0
    mu = m / (_A * (1 - _E2 / 4 - 3 * _E2 ** 2 / 64 - 5 * _E2 ** 3 / 256))
    p1 = (mu + (3 * _E1 / 2 - 27 * _E1 ** 3 / 32) * math.sin(2 * mu)
          + (21 * _E1 ** 2 / 16 - 55 * _E1 ** 4 / 32) * math.sin(4 * mu)
          + (151 * _E1 ** 3 / 96) * math.sin(6 * mu) + (1097 * _E1 ** 4 / 512) * math.sin(8 * mu))
    s, c = math.sin(p1), math.cos(p1)
    t = math.tan(p1)
    c1 = _EP2 * c * c
    t1 = t * t
    n1 = _A / math.sqrt(1 - _E2 * s * s)
    r1 = _A * (1 - _E2) / (1 - _E2 * s * s) ** 1.5
    d = x / (n1 * _K0)
    lat = p1 - (n1 * t / r1) * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * _EP2) * d ** 4 / 24
                                + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * _EP2 - 3 * c1 * c1) * d ** 6 / 720)
    lon = lon0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6
                  + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * _EP2 + 24 * t1 * t1) * d ** 5 / 120) / c
    return math.degrees(lon), math.degrees(lat)


# --- .dbf ----------------------------------------------------------------------------------------------------

def read_dbf(f: IO[bytes], encoding: str = "utf-8") -> list[dict]:
    head = f.read(32)
    n, hlen, rlen = struct.unpack("<IHH", head[4:12])
    desc = f.read(hlen - 32)  # field descriptors, then the 0x0D terminator
    fields = []
    for off in range(0, len(desc) - 1, 32):
        d = desc[off:off + 32]
        if d[0] == 0x0D or len(d) < 32:
            break
        name = d[:11].split(b"\0")[0].decode("ascii")
        fields.append((name, chr(d[11]), d[16]))
    rows = []
    for _ in range(n):
        rec = f.read(rlen)
        if rec[:1] == b"*":
            continue  # deleted
        pos, row = 1, {}
        for name, typ, size in fields:
            raw = rec[pos:pos + size]
            pos += size
            try:
                txt = raw.decode(encoding).strip()
            except UnicodeDecodeError:
                txt = raw.decode("latin-1").strip()
            if typ in "NF":
                row[name] = None if not txt else (float(txt) if "." in txt or "e" in txt.lower() else int(txt))
            else:
                row[name] = txt
        rows.append(row)
    return rows


# --- .shp (polygons) -----------------------------------------------------------------------------------------

def read_shp_polygons(f: IO[bytes]) -> Iterator[list[list[tuple[float, float]]]]:
    """Yield the rings of each record, in the file's coordinates. Null shapes yield []."""
    f.read(100)
    while True:
        h = f.read(8)
        if len(h) < 8:
            return
        _, length = struct.unpack(">ii", h)
        body = f.read(length * 2)
        shape_type = struct.unpack("<i", body[:4])[0]
        if shape_type == 0:
            yield []
            continue
        if shape_type not in (5, 15, 25):
            raise ValueError(f"not a polygon shapefile (shape type {shape_type})")
        n_parts, n_points = struct.unpack("<ii", body[36:44])
        parts = list(struct.unpack(f"<{n_parts}i", body[44:44 + 4 * n_parts]))
        off = 44 + 4 * n_parts
        coords = struct.unpack(f"<{2 * n_points}d", body[off:off + 16 * n_points])
        parts.append(n_points)
        yield [[(coords[2 * k], coords[2 * k + 1]) for k in range(parts[p], parts[p + 1])] for p in range(n_parts)]


def thin_ring(ring: list[tuple[float, float]], min_m: float) -> list[tuple[float, float]]:
    """Drop vertices closer than `min_m` to the last kept one (the ring stays closed)."""
    if len(ring) <= 4:
        return ring
    out = [ring[0]]
    for p in ring[1:-1]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= min_m:
            out.append(p)
    out.append(ring[-1])
    return out if len(out) >= 4 else ring


def utm_rings_to_lonlat(rings, min_m: float = 0.0, zone: int = 32) -> list[list[tuple[float, float]]]:
    out = []
    for r in rings:
        r = thin_ring(r, min_m) if min_m else r
        out.append([tuple(round(v, 5) for v in utm_to_lonlat(e, n, zone)) for e, n in r])
    return out
