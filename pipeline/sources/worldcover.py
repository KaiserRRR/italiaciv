"""ESA WorldCover 2021 (10 m land cover), read from the reduced-resolution overviews of its Cloud Optimized GeoTIFFs.

Each 3°×3° tile is a COG whose smallest overviews sit at the start of the file, so only the first few hundred kB are
downloaded (an HTTP Range request) instead of ~100 MB. Overview 5 is 1,125 px per 3° (≈300 m). The tiles are pasted
into one lat/lon mosaic over the map window, stored one character per pixel.
"""

from __future__ import annotations

import struct
import zlib

from ..core.source import Source, SourceInfo

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
LAT_TILES = [33, 36, 39, 42, 45]  # south-west corners; Lampedusa is at 35.5° N
LON_TILES = [3, 6, 9, 12, 15, 18]
OVERVIEW = 5  # IFD index: 0 = 10 m, 5 = 1/32 (1,125 px per tile)
PREFIX_BYTES = 450_000
WINDOW = {"lat": (35.0, 47.6), "lon": (5.4, 19.6)}  # the map rectangle with its margin

# WorldCover class → one character
LEGEND = {0: ".", 10: "t", 20: "s", 30: "g", 40: "c", 50: "u", 60: "b", 70: "i", 80: "w", 90: "v", 95: "m", 100: "l"}
CLASSES = {
    10: "Tree cover", 20: "Shrubland", 30: "Grassland", 40: "Cropland", 50: "Built-up", 60: "Bare / sparse vegetation",
    70: "Snow and ice", 80: "Permanent water bodies", 90: "Herbaceous wetland", 95: "Mangroves", 100: "Moss and lichen",
}


def tile_name(lat: int, lon: int) -> str:
    return f"ESA_WorldCover_10m_2021_v200_N{lat:02d}E{lon:03d}_Map.tif"


def read_overview(buf: bytes, level: int) -> tuple[int, int, list[bytes]]:
    """(width, height, rows) of IFD `level`; raises if its tiles are beyond the downloaded prefix."""
    bo = "<" if buf[:2] == b"II" else ">"
    off = struct.unpack(bo + "I", buf[4:8])[0]
    sizes = {3: 2, 4: 4, 16: 8}
    fmt = {3: "H", 4: "I", 16: "Q"}
    for k in range(level + 1):
        n = struct.unpack(bo + "H", buf[off:off + 2])[0]
        tags = {}
        for e in range(n):
            p = off + 2 + 12 * e
            tag, typ, cnt = struct.unpack(bo + "HHI", buf[p:p + 8])
            if typ not in sizes:
                continue
            sz = sizes[typ] * cnt
            raw = buf[p + 8:p + 8 + sz] if sz <= 4 else buf[(vo := struct.unpack(bo + "I", buf[p + 8:p + 12])[0]):vo + sz]
            tags[tag] = struct.unpack(bo + fmt[typ] * cnt, raw)
        nxt = struct.unpack(bo + "I", buf[off + 2 + 12 * n:off + 6 + 12 * n])[0]
        if k < level:
            off = nxt
    w, h = tags[256][0], tags[257][0]
    tw, th = tags[322][0], tags[323][0]
    if tags[259][0] != 8:
        raise ValueError(f"unexpected compression {tags[259][0]}")
    offsets, counts = tags[324], tags[325]
    across = -(-w // tw)
    rows = [bytearray(w) for _ in range(h)]
    for t, (o, c) in enumerate(zip(offsets, counts)):
        if o + c > len(buf):
            raise ValueError(f"overview tile ends at byte {o + c}, beyond the {len(buf)}-byte prefix")
        data = zlib.decompress(buf[o:o + c])
        tx, ty = (t % across) * tw, (t // across) * th
        for r in range(th):
            y = ty + r
            if y >= h:
                break
            n = min(tw, w - tx)
            rows[y][tx:tx + n] = data[r * tw:r * tw + n]
    return w, h, [bytes(r) for r in rows]


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 10 m 2021 v200",
        publisher="Agenzia spaziale europea (consorzio ESA WorldCover)",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) "
        "processed by ESA WorldCover consortium. Zanaga, D. et al., 2022, doi:10.5281/zenodo.7254221",
        description="Land cover from Sentinel-1 and Sentinel-2 imagery (2021), 11 classes. Read here from the "
        "files' own reduced overview (~300 m pixels, as stored by ESA), which is enough for 5 km hexes: each "
        "hex's biome and its forest, farmland and built-up shares come from about 400 points sampled inside it. "
        "WorldCover does not tell pasture from grassland, nor broadleaf from conifer forest.",
        used_for=["Hex land cover (biomes)", "Forest / cropland / built-up shares"],
    )

    def fetch(self, force=False):
        import urllib.error

        for la in LAT_TILES:
            for lo in LON_TILES:
                name = tile_name(la, lo)
                try:
                    self.download(f"{BASE}/{name}", f"{name}.head", force=force, expect_binary=True,
                                  headers={"Range": f"bytes=0-{PREFIX_BYTES - 1}"})
                except urllib.error.HTTPError as e:  # all-sea tiles do not exist
                    if e.code not in (403, 404):
                        raise
                except Exception as e:  # core.fetch may wrap the HTTP error
                    if "404" not in str(e) and "403" not in str(e):
                        raise

    def process(self):
        step = 3 / 1125
        lat0, lat1 = WINDOW["lat"]
        lon0, lon1 = WINDOW["lon"]
        cols = round((lon1 - lon0) / step)
        nrows = round((lat1 - lat0) / step)
        mosaic = [bytearray(b"." * cols) for _ in range(nrows)]
        used, bad = [], set()
        code_to_ch = {k: ord(v) for k, v in LEGEND.items()}
        for la in LAT_TILES:
            for lo in LON_TILES:
                path = self.raw_dir / f"{tile_name(la, lo)}.head"
                if not path.exists():
                    continue
                w, h, rows = read_overview(path.read_bytes(), OVERVIEW)
                used.append(path.name)
                px = 3 / w
                for r in range(h):
                    lat = la + 3 - (r + 0.5) * px
                    mr = int((lat1 - lat) / step)
                    if not 0 <= mr < nrows:
                        continue
                    row = rows[r]
                    out = mosaic[mr]
                    for c in range(w):
                        lon = lo + (c + 0.5) * px
                        mc = int((lon - lon0) / step)
                        if 0 <= mc < cols:
                            v = row[c]
                            ch = code_to_ch.get(v)
                            if ch is None:
                                bad.add(v)
                                ch = 46
                            out[mc] = ch
        if bad:
            print(f"    warning: unexpected WorldCover values treated as no data: {sorted(bad)[:20]}")
        print(f"    {len(used)} tiles; mosaic {cols}×{nrows} px of {step * 3600:.1f}″")
        return {
            "vintage": "ESA WorldCover 2021 v200, overview at ~300 m",
            "_files": used,
            "crs": "EPSG:4326",
            "lat0": lat1, "lon0": lon0, "step": step,  # top-left corner of the mosaic and pixel size (degrees)
            "cols": cols, "rows_n": nrows,
            "legend": {v: k for k, v in LEGEND.items()},
            "classes": CLASSES,
            "rows": [bytes(r).decode("ascii") for r in mosaic],
        }
