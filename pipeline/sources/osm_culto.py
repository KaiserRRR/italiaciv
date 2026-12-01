"""OpenStreetMap places of worship in Italy (one Overpass query), with religion and denomination tags.

Italy has no census of religious adherents by comune; the places of worship mapped in OpenStreetMap are the only
open, comune-level trace of religious life. They count buildings, not believers, and OSM completeness varies.
"""

import json
import urllib.parse

from ..core.source import Source, SourceInfo, it_date

ENDPOINT = "https://overpass-api.de/api/interpreter"
QUERY = """[out:json][timeout:900];
area["ISO3166-1"="IT"][admin_level=2]->.it;
nwr["amenity"="place_of_worship"](area.it);
out center tags;"""
FILE = "osm_place_of_worship_it.json"


def tradition(tags: dict) -> str:
    rel = (tags.get("religion") or "").lower()
    den = (tags.get("denomination") or "").lower()
    if rel == "christian":
        if den in ("", "catholic", "roman_catholic", "latin_catholic", "cattolica"):
            return "catholic"
        if "orthodox" in den or den in ("romanian_orthodox", "greek_orthodox", "russian_orthodox", "serbian_orthodox"):
            return "orthodox"
        if den in ("greek_catholic", "byzantine_catholic", "maronite", "armenian_catholic"):
            return "catholic"
        return "protestant"  # waldensian, evangelical, pentecostal, lutheran, baptist, adventist, jehovahs_witness...
    if rel in ("muslim", "islam"):
        return "muslim"
    if rel == "jewish":
        return "jewish"
    if not rel:
        return "unknown"
    return "other"  # buddhist, hindu, sikh, ...


class OsmCulto(Source):
    info = SourceInfo(
        id="osm_culto",
        title="OpenStreetMap: luoghi di culto in Italia",
        publisher="OpenStreetMap contributors (Overpass API)",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0, © OpenStreetMap contributors",
        description="Every church, mosque, synagogue, temple and other place of worship mapped in OpenStreetMap in "
        "Italy, with its religion and denomination tags. Italy publishes no count of religious adherents by "
        "comune, so the map shows places of worship per 10,000 residents and the largest tradition by number of "
        "places: buildings, not believers. OSM mapping is uneven between areas.",
        used_for=["Faith lens (places of worship per 10,000 residents)", "Largest tradition lens"],
    )

    def fetch(self, force=False):
        url = ENDPOINT + "?data=" + urllib.parse.quote(QUERY)
        self.download(url, FILE, force=force)

    def process(self):
        doc = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        places = []
        for el in doc.get("elements", []):
            lat = el.get("lat") or (el.get("center") or {}).get("lat")
            lon = el.get("lon") or (el.get("center") or {}).get("lon")
            if lat is None or lon is None:
                continue
            tags = el.get("tags", {})
            places.append([round(lon, 5), round(lat, 5), tradition(tags)])
        from collections import Counter
        print(f"    {len(places)} places of worship; {dict(Counter(p[2] for p in places).most_common())}")
        return {"vintage": f"OpenStreetMap, {it_date(doc.get('osm3s', {}).get('timestamp_osm_base', ''))}",
                "_files": [FILE], "places": places}
