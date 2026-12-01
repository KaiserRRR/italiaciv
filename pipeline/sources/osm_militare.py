"""Military land in Italy from OpenStreetMap (Overpass): barracks, air bases, naval bases, training areas and
ranges, with their boundaries and the tags that say which force uses them.

There is no official open register of Italian military sites with boundaries (the US equivalent is DoD MIRTA).
OSM is community-mapped: names and tags are uneven and some sites may be missing.
"""

from __future__ import annotations

import json

from ..core import overpass
from ..core.osm import element_rings, simplify
from ..core.source import Source, SourceInfo, it_date

FILE = "militare.json"
KINDS = "airfield|naval_base|barracks|base|training_area|range|danger_area"
QUERY = f"""[out:json][timeout:900];
area["ISO3166-1"="IT"][admin_level=2]->.a;
(
  way["landuse"="military"](area.a);
  rel["landuse"="military"](area.a);
  way["military"~"^({KINDS})$"](area.a);
  rel["military"~"^({KINDS})$"](area.a);
  node["military"~"^(airfield|naval_base|barracks|base)$"](area.a);
);
out geom;"""
TAGS = ("name", "official_name", "alt_name", "short_name", "operator", "military", "landuse", "military_service",
        "military:branch", "aeroway", "access", "disused", "abandoned", "historic", "ref:mil", "wikidata", "description",
        "ruins", "man_made", "amenity", "memorial", "tourism")
LIFECYCLE = ("disused:", "abandoned:", "historic:", "was:")  # e.g. abandoned:military=barracks


class OsmMilitare(Source):
    info = SourceInfo(
        id="osm_militare",
        title="Aree e installazioni militari in Italia (OpenStreetMap)",
        publisher="OpenStreetMap contributors, via the Overpass API",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0 (© OpenStreetMap contributors)",
        description="Every OSM object in Italy tagged landuse=military or military=airfield, naval_base, barracks, "
        "base, training_area, range or danger_area, with its boundary and its name/operator tags. Not an official "
        "register: OSM has no headcounts, and its names and tags are uneven.",
        used_for=["Military: installations, ranges and the Encampment rule"],
    )

    def fetch(self, force=False):
        overpass.query(self.id, QUERY, FILE, force=force)

    def process(self):
        doc = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        out = []
        for el in doc.get("elements", []):
            t = el.get("tags") or {}
            if el["type"] == "node":
                rings, lon, lat = [], el.get("lon"), el.get("lat")
            else:
                rings = element_rings(el)
                if not rings:
                    continue
                big = max(rings, key=len)
                lon = sum(p[0] for p in big[:-1]) / (len(big) - 1)
                lat = sum(p[1] for p in big[:-1]) / (len(big) - 1)
            out.append({"osm": f"{el['type'][0]}{el['id']}",
                        "tags": {k: v for k, v in t.items() if k in TAGS or k.startswith(LIFECYCLE)},
                        "lon": round(lon, 6), "lat": round(lat, 6), "rings": [simplify(r, 0.0002) for r in rings]})
        print(f"    {len(out)} military objects ({sum(1 for o in out if o['tags'].get('name'))} named)")
        return {"vintage": f"OpenStreetMap, {it_date(doc.get('osm3s', {}).get('timestamp_osm_base', ''))}",
                "_files": [FILE], "objects": out}
