"""ISPRA (Servizio Geologico d'Italia), banca dati GeMMA: the active mines of Italy, one point per mining site.

The raw file is the ArcGIS JSON answer of the layer «miniere_attive» (WGS84). Each site names its commodity (one or
two minerals in English), the kind of working (surface or underground), the comune and, for most sites, the area of
the concession in hectares.
"""

import json

from ..core.source import Source, SourceInfo

URL = ("https://sinacloud.isprambiente.it/arcgisina/rest/services/db_minerario_inspire/miniere_attive/MapServer/0/"
       "query?where=1=1&outFields=*&outSR=4326&f=json")
FILE = "miniere_attive.json"


class IspraMiniere(Source):
    info = SourceInfo(
        id="ispra_miniere",
        title="Miniere attive, banca dati GeMMA (db minerario INSPIRE)",
        publisher="ISPRA, Servizio Geologico d'Italia",
        homepage="https://sinacloud.isprambiente.it/arcgisina/rest/services/db_minerario_inspire/miniere_attive/MapServer",
        license="Condizioni d'uso da verificare (ISPRA, Servizio Geologico d'Italia)",
        description="Le 76 miniere attive del livello «miniere_attive» con la posizione, il minerale o i minerali della "
        "concessione, il comune, il tipo di coltivazione (a cielo aperto o in sotterraneo) e, dove è indicata, la "
        "superficie della concessione in ettari. La produzione dei singoli siti non è pubblicata: la mappa usa la "
        "superficie concessa.",
        used_for=["Miniere attive sulla mappa (risorse)"],
    )

    def fetch(self, force=False):
        if force or not (self.raw_dir / FILE).exists():
            self.download(URL, FILE, force=force)
        else:
            from ..core.fetch import register_local

            register_local(self.id, FILE, URL, note="copia dell'ArcGIS JSON del servizio, salvata a mano")

    def process(self):
        raw = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        mines = []
        for f in raw["features"]:
            a, g = f["attributes"], f.get("geometry") or {}
            lon, lat = g.get("x", a.get("long")), g.get("y", a.get("lat"))
            if lon is None or lat is None:
                continue
            mines.append({
                "name": " ".join((a["site_name"] or "").split()), "commodity": (a["commoditytype"] or "").strip(),
                "comune": " ".join((a["municip_"] or "").split()), "province": " ".join((a["province"] or "").split()),
                "region": " ".join((a["region"] or "").split()), "working": a["miningactivitytype"],
                "area_ha": a["concession_area__ha_"], "lon": lon, "lat": lat,
            })
        print(f"    {len(mines)} active mines, {sum(1 for m in mines if m['area_ha'])} with a concession area")
        return {"vintage": "ISPRA, GeMMA, livello «miniere_attive», copia del 30 novembre 2026",
                "_files": [FILE], "mines": mines}
