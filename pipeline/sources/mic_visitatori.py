"""Ministry of Culture: visitors to the state museums, monuments and archaeological areas (Tavola 7), with the
coordinates of the 'Luoghi della cultura' linked open data (SPARQL endpoint of dati.cultura.gov.it).

The table has no codes or coordinates: the builder joins a table row to a LOD place by name inside the same comune.
"""

from __future__ import annotations

import csv
import io

from ..core.source import Source, SourceInfo
from ..core.xlsx import read_rows

YEAR = 2025
TABLE = f"MUSEI_TAVOLA7_{YEAR}.xlsx"
TABLE_URL = f"https://statistica.cultura.gov.it/wp-content/uploads/2026/11/{TABLE}"
LOD = "luoghi_della_cultura.csv"
SPARQL = """PREFIX geo:<http://www.w3.org/2003/01/geo/wgs84_pos#>
SELECT ?s ?name ?lat ?long WHERE {
  ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ;
     <http://dati.beniculturali.it/cis/institutionalCISName> ?name ;
     geo:lat ?lat ; geo:long ?long .
  FILTER(STRSTARTS(STR(?s),"http://dati.beniculturali.it/mibact/luoghi/")) } LIMIT 10000"""


def _num(v):
    return float(v) if isinstance(v, (int, float)) else None


class MicVisitatori(Source):
    info = SourceInfo(
        id="mic_visitatori",
        title=f"Visitatori e introiti di musei, monumenti e aree archeologiche statali, anno {YEAR} (Tavola 7)",
        publisher="Ministero della Cultura, Ufficio di Statistica; dati.cultura.gov.it (Luoghi della cultura)",
        homepage="https://statistica.cultura.gov.it/",
        license="Table: no licence stated; Luoghi della cultura LOD: IODL 2.0 (as stated by the MiC open-data page)",
        description=f"Visitors in {YEAR} to every state museum, monument and archaeological area (paying and free "
        "visitors; 'rientri', re-entries on combined tickets, are not visitors). Only state sites: the Vatican "
        "Museums and civic or private museums are not in the table. Coordinates from the Ministry's 'Luoghi della "
        "cultura' linked data, joined by name and comune.",
        used_for=["Wonders: the most-visited state cultural sites"],
    )

    def fetch(self, force=False):
        import urllib.parse

        self.download(TABLE_URL, TABLE, force=force, expect_binary=True)
        url = "https://dati.cultura.gov.it/sparql?" + urllib.parse.urlencode({"query": SPARQL, "format": "text/csv"})
        self.download(url, LOD, force=force)

    def process(self):
        rows = read_rows(self.raw_dir / TABLE)
        head = next(i for i, r in enumerate(rows) if r and r[0] == "Regione")
        sites, region, sovra = [], None, None
        for r in rows[head + 1:]:
            r = list(r) + [None] * (13 - len(r))
            if isinstance(r[0], str) and r[0].strip():
                if r[0].strip().lower().endswith("totale") or r[0].strip().lower() == "totale":
                    continue
                region = r[0].strip()
            if isinstance(r[1], str) and r[1].strip():
                sovra = r[1].strip()
            name = r[2].strip() if isinstance(r[2], str) else None
            if not name or not isinstance(r[5], str):
                continue
            sites.append({"name": " ".join(name.split()), "region": region, "group": sovra if r[1] else None,
                          "entry": (r[3] or "").strip() or None, "province": r[4], "comune": r[5].strip(),
                          "paying": _num(r[6]), "free": _num(r[7]), "visitors": _num(r[8]), "reentries": _num(r[9])})
        text = (self.raw_dir / LOD).read_text(encoding="utf-8-sig")
        places = []
        for p in csv.DictReader(io.StringIO(text)):
            try:
                lat, lon = float(p["lat"]), float(p["long"])
            except (TypeError, ValueError):
                continue
            if 35 < lat < 48 and 6 < lon < 19:
                places.append({"uri": p["s"], "name": " ".join(p["name"].split()), "lat": lat, "lon": lon})
        total = sum(s["visitors"] or 0 for s in sites)
        print(f"    {len(sites)} state sites ({sum(1 for s in sites if s['visitors'])} with visitors, {total:,.0f} in all); "
              f"{len(places)} LOD places with coordinates")
        return {"vintage": f"MiC, Tavola 7, visitatori {YEAR}; Luoghi della cultura (LOD)", "_files": [TABLE, LOD],
                "year": YEAR, "total_visitors": total, "sites": sites, "places": places}
