"""Italy's national parks from OpenStreetMap (Overpass): boundaries for the park wonders.

The official list with boundaries (MASE, VI Elenco ufficiale delle aree protette, WFS SP.SITIPROTETTI.EUAP) was
tried first: its GetFeature answered "Database connection failed" every time, so the boundaries come from OSM.
A park is any OSM relation or closed way in Italy whose name starts with "Parco nazionale" (any case), or that is
tagged boundary=national_park; regional parks, marine areas and park zones are left out by name.
"""

from __future__ import annotations

import re

from ..core import overpass
from ..core.osm import element_rings, simplify
from ..core.source import Source, SourceInfo, it_date

FILE = "parchi_nazionali.json"
QUERY = """[out:json][timeout:300];
area["ISO3166-1"="IT"][admin_level=2]->.a;
(
  rel["name"~"^[Pp]arco [Nn]azionale"](area.a);
  way["name"~"^[Pp]arco [Nn]azionale"](area.a);
  rel["boundary"="national_park"](area.a);
  rel["name"~"Pollino|Sila|Circeo"]["boundary"](area.a);
);
out geom;"""
EUAP_WFS = ("http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/EUAP.map&service=WFS&version=1.1.0"
            "&request=GetFeature&typeName=SP.SITIPROTETTI.EUAP&srsName=EPSG:4326")
NOT_A_PARK = re.compile(r"regional|area marina|zona [abc]\b|aree contigue|riserva", re.I)
IS_NATIONAL = re.compile(r"\bnazionale\b|nationalpark|national park", re.I)
# The national parks on the Ministry of the Environment's list (MASE, "Parchi nazionali"), each matched in OSM by a
# key phrase of its name. Matese (law of 2017) has a provisional perimeter; Portofino (2021) and the parks only
# named by law (Costa Teatina, Iblei, Egadi) have no boundary yet. OSM objects with "nazionale" in the name but not
# on this list (the mining park of the Colline Metallifere, the Naquane rock-art park) are left out.
OFFICIAL = {
    "abruzzo": "abruzzo", "alta murgia": "alta murgia", "appennino lucano": "appennino lucano",
    "appennino tosco-emiliano": "tosco.emiliano", "arcipelago di la maddalena": "maddalena",
    "arcipelago toscano": "arcipelago toscano", "asinara": "asinara", "aspromonte": "aspromonte",
    "cilento": "cilento", "cinque terre": "cinque terre", "circeo": "circeo", "dolomiti bellunesi": "dolomiti bellunesi",
    "foreste casentinesi": "casentinesi", "gargano": "gargano", "golfo di orosei e gennargentu": "gennargentu",
    "gran paradiso": "gran paradiso", "gran sasso": "gran sasso", "isola di pantelleria": "pantelleria",
    "majella": "majella|maiella", "matese": "matese", "monti sibillini": "sibillini", "pollino": "pollino",
    "sila": r"\bsila\b", "stelvio": "stelvio", "val grande": "val grande", "vesuvio": "vesuvio",
}


class OsmParchi(Source):
    info = SourceInfo(
        id="osm_parchi",
        title="Parchi nazionali italiani (confini OpenStreetMap)",
        publisher="OpenStreetMap contributors, via the Overpass API",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0 (© OpenStreetMap contributors)",
        description="Boundaries of Italy's national parks as mapped in OpenStreetMap (relations and closed ways named "
        "'Parco nazionale …' or tagged boundary=national_park). Used because the official EUAP web feature service of "
        "the Ministry of the Environment (MASE) failed with a database error. OSM boundaries are not official and "
        "may include sea areas for island and coastal parks.",
        used_for=["Wonders: national parks and the hexes they protect"],
    )

    def fetch(self, force=False):
        overpass.query(self.id, QUERY, FILE, force=force)

    def process(self):
        import json

        doc = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        parks, seen = {}, set()
        for el in doc.get("elements", []):
            t = el.get("tags") or {}
            name = (t.get("name") or "").strip()
            if not name or not IS_NATIONAL.search(name) or NOT_A_PARK.search(name):
                continue
            rings = element_rings(el)
            if not rings:
                continue
            if el["type"] == "relation" and t.get("type") not in ("boundary", "multipolygon"):
                continue  # e.g. a type=site relation grouping the park's visitor centres
            key = next((k for k, rx in OFFICIAL.items() if re.search(rx, name.lower())), None)
            if key is None:
                continue
            n_pts = sum(len(r) for r in rings)
            if key in parks and parks[key]["_pts"] >= n_pts:  # the same park mapped twice: keep the fuller one
                continue
            parks[key] = {"key": key, "osm": f"{el['type'][0]}{el['id']}", "name": name, "wikidata": t.get("wikidata"),
                          "protect_class": t.get("protect_class"), "website": t.get("website"),
                          "rings": [simplify(r) for r in rings], "_pts": n_pts}
            seen.add(name)
        out = sorted(parks.values(), key=lambda p: p["name"])
        for p in out:
            p.pop("_pts")
        missing = sorted(set(OFFICIAL) - set(parks))
        print(f"    {len(out)} of {len(OFFICIAL)} listed national parks with an OSM boundary"
              + (f"; not found: {missing}" if missing else ""))
        return {"vintage": f"OpenStreetMap, {it_date(doc.get('osm3s', {}).get('timestamp_osm_base', ''))}",
                "_files": [FILE], "euap_wfs": EUAP_WFS,
                "listed": len(OFFICIAL), "missing": missing, "parks": out}
