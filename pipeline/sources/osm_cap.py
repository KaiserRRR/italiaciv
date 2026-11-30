"""OpenStreetMap addresses with a postcode, for the 41 comuni whose income the MEF publishes by CAP."""

from ..core import fetch
from ..core.source import Source, SourceInfo

URL = "https://www.openstreetmap.org/"


class OsmCap(Source):
    info = SourceInfo(
        id="osm_cap",
        title="OpenStreetMap: indirizzi con CAP in 41 comuni",
        publisher="OpenStreetMap contributors",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0, © OpenStreetMap contributors",
        description="Every address point or building with an addr:postcode tag inside 41 large comuni (lat, lon, CAP). "
        "They tell which postcodes a part of the city belongs to, so the CAP income can be carried to OMI zones: "
        "points count addresses mapped, not residents, and OSM mapping is uneven. Some postcodes are wrong or generic "
        "and are dropped when the MEF does not list them for that comune.",
        used_for=["Quartieri view: estimated income per OMI zone"],
    )

    def _files(self):
        return sorted(p.name for p in self.raw_dir.glob("*.csv"))

    def fetch(self, force=False):
        for f in self._files():
            fetch.register_local(self.id, f, URL, "Overpass extraction of addr:postcode, saved by hand")

    def process(self):
        comuni = {}
        files = self._files()
        for f in files:
            lat, lon, cap = [], [], []
            for line in (self.raw_dir / f).read_text(encoding="utf-8").splitlines():
                p = line.split("\t")
                if len(p) == 3 and p[2].strip().isdigit():
                    lat.append(float(p[0]))
                    lon.append(float(p[1]))
                    cap.append(int(p[2]))
            comuni[f[:-4]] = {"lat": lat, "lon": lon, "cap": cap}
        print(f"    {len(comuni)} comuni, {sum(len(c['cap']) for c in comuni.values())} points")
        return {"vintage": "OpenStreetMap, indirizzi con addr:postcode", "_files": files, "comuni": comuni}
