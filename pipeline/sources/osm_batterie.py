"""OpenStreetMap: grid-scale battery storage plants mapped in Italy (partial: only what volunteers have drawn).

The raw file is the Overpass JSON answer to a query for power=plant with plant:source, plant:storage or plant:method
= battery, power=generator with generator:source=battery, power=storage and power=battery_storage, inside the area
ISO3166-1=IT. Terna publishes the national totals of storage but no list of plants with a position, so this is the
only open source of locations, and it is incomplete.
"""

import json
import re

from ..core.source import Source, SourceInfo

URL = "https://overpass-api.de/api/interpreter"
FILE = "batterie.json"


def _megawatts(text):
    """'10,8 MW' → 10.8, '12 MW' → 12.0, anything else (kW, ranges, missing) → None."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*MW\s*", text or "", re.I)
    return float(m.group(1).replace(",", ".")) if m else None


class OsmBatterie(Source):
    info = SourceInfo(
        id="osm_batterie",
        title="Accumuli a batteria mappati in OpenStreetMap",
        publisher="OpenStreetMap contributors (via Overpass API)",
        homepage="https://www.openstreetmap.org/",
        license="ODbL (© OpenStreetMap contributors)",
        description="Elenco PARZIALE degli impianti di accumulo a batteria in Italia: solo quelli che i volontari hanno "
        "mappato in OpenStreetMap (elementi power=plant con plant:source, plant:storage o plant:method = battery, "
        "power=generator con generator:source=battery, power=storage, power=battery_storage), con nome, gestore, "
        "potenza dichiarata e posizione. Terna pubblica i totali nazionali dell'accumulo ma non l'elenco degli "
        "impianti con la posizione, quindi non esiste un elenco completo e aperto: gli impianti non mappati mancano.",
        used_for=["Accumuli a batteria sulla mappa (risorse, elenco parziale)"],
    )

    def fetch(self, force=False):
        from ..core.fetch import register_local

        register_local(self.id, FILE, URL, note="risposta Overpass salvata a mano (query sull'area ISO3166-1=IT)")

    def process(self):
        raw = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        plants = []
        for e in raw["elements"]:
            at = e.get("center") or e
            if at.get("lon") is None or at.get("lat") is None:
                continue
            tags = e.get("tags", {})
            plants.append({
                "osm": f"{e['type']}/{e['id']}", "name": " ".join((tags.get("name") or "").split()),
                "operator": " ".join((tags.get("operator") or "").split()),
                "mw": _megawatts(tags.get("plant:output:electricity") or tags.get("generator:output:electricity")),
                "lon": at["lon"], "lat": at["lat"],
            })
        print(f"    {len(plants)} battery plants, {sum(1 for p in plants if p['mw'] is not None)} with a power rating")
        return {"vintage": "OpenStreetMap, interrogazione Overpass del 30 novembre 2026", "_files": [FILE],
                "plants": plants}
