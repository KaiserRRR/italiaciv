"""Lista del Patrimonio mondiale UNESCO: the Italian sites (including transnational ones) with their component points."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

from ..core.source import Source, SourceInfo

URL = "https://whc.unesco.org/en/list/xml/"
FILE = "whc_list.xml"
# The WHC site sits behind Cloudflare, which turns away a bare client name: a full browser User-Agent passes.
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/124.0 Safari/537.36", "Accept": "application/xml"}


def _clean(s: str | None) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s or "")).split())


class UnescoWhc(Source):
    info = SourceInfo(
        id="unesco_whc",
        title="Lista del Patrimonio mondiale (elenco in XML)",
        publisher="Centro del Patrimonio mondiale UNESCO",
        homepage="https://whc.unesco.org/en/list/",
        license="Not stated in the feed (UNESCO WHC terms of use)",
        description="Every World Heritage property with its year of inscription, category and the coordinates of "
        "each component. Italy's properties (including transnational ones) are kept, with their Italian components.",
        used_for=["Wonders: landmarks (World Heritage sites)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, headers=HEADERS)

    def process(self):
        root = ET.parse(self.raw_dir / FILE).getroot()
        sites = {}
        for row in root.findall("row"):
            isos = [s.strip() for s in (row.findtext("iso_code") or "").split(",")]
            if "it" not in isos:
                continue
            pois = []
            geo = row.find("geolocations")
            for p in geo.findall("poi") if geo is not None else []:
                try:
                    lat, lon = float(p.findtext("latitude")), float(p.findtext("longitude"))
                except (TypeError, ValueError):
                    continue
                if (p.findtext("iso2") or "").strip().lower() == "it":
                    pois.append([lon, lat])
            sid = (row.findtext("id_number") or "").strip()
            sites[sid] = {"id": sid, "name": _clean(row.findtext("site")), "category": row.findtext("category"),
                          "inscribed": int(row.findtext("date_inscribed")) if (row.findtext("date_inscribed") or "").isdigit() else None,
                          "states": isos, "transnational": len(isos) > 1, "points": pois,
                          "url": row.findtext("http_url")}
        print(f"    {len(sites)} World Heritage properties in Italy "
              f"({sum(1 for s in sites.values() if s['transnational'])} transnational)")
        return {"vintage": "Lista del Patrimonio mondiale UNESCO (flusso dati del WHC)", "_files": [FILE], "sites": sites}
