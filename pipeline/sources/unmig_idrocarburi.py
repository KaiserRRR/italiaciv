"""MASE-UNMIG: Italian oil and gas production titles (KML outlines) and yearly production per concession (CSV).

The KML holds every title in force (production concessions and exploration permits) with its outline and, in the
description, code, award date, area, holders and the regions it lies in. The CSV produzione-<year>.csv holds the
monthly production of every concession from 2004 to that year. The two are joined on the title name without spaces.
"""

import csv
import html
import io
import re
from collections import defaultdict

from ..core.source import Source, SourceInfo

KML_URL = "https://unmig.mase.gov.it/wp-content/uploads/dati/kml/titoli-idrocarburi.kml"
KML_FILE = "titoli-idrocarburi.kml"
YEAR = 2025  # last complete year; the file holds the whole series up to it
PROD_FILE = f"produzione-{YEAR}.csv"
PROD_URL = f"https://unmig.mase.gov.it/wp-content/uploads/dati/produzione/{PROD_FILE}"
# CSV minerals → interim keys (gas in Sm³, oil in kg as published). Natural gasoline (Gasolina) and LPG are left
# out: they are small and the files do not state their unit.
MINERALS = {"Gas": "gas_sm3", "Olio": "oil_kg"}


def key(name: str) -> str:
    return re.sub(r"\s+", "", name).upper()


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def _km2(s: str) -> float | None:
    m = re.search(r"([\d.]+(?:,\d+)?)\s*km", s)
    return float(m.group(1).replace(".", "").replace(",", ".")) if m else None


def _rings(placemark: str) -> list[list[list[float]]]:
    rings = []
    for outer in re.findall(r"<outerBoundaryIs>(.*?)</outerBoundaryIs>", placemark, re.S):
        coords = re.search(r"<coordinates>(.*?)</coordinates>", outer, re.S).group(1).split()
        ring = [[round(float(c.split(",")[0]), 6), round(float(c.split(",")[1]), 6)] for c in coords]
        if len(ring) >= 3:
            rings.append(ring)
    return rings


def _title(placemark: str) -> dict:
    name = " ".join(html.unescape(re.search(r"<name>(.*?)</name>", placemark, re.S).group(1)).split())
    desc = re.search(r"<description>(.*?)</description>", placemark, re.S)
    desc = desc.group(1) if desc else ""
    kind = _text(re.search(r"<h3>(.*?)</h3>", desc, re.S).group(1)) if "<h3>" in desc else None
    tables = re.findall(r"<table.*?</table>", desc, re.S)
    head = {}
    if tables:
        ths = [_text(t) for t in re.findall(r"<th[^>]*>(.*?)</th>", tables[0], re.S)]
        tds = [_text(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", tables[0], re.S)]
        head = dict(zip(ths, tds))
    holders = []
    m = re.search(r"TITOLARI.*?(<table.*?</table>)", desc, re.S)
    if m:
        cells = [_text(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]
        for op, share in zip(cells[::2], cells[1::2]):
            pct = re.match(r"([\d,.]+)\s*%", share)
            holders.append({"name": op, "share": float(pct.group(1).replace(",", ".")) if pct else None})
    regions = []
    m = re.search(r"REGIONI E PROVINCE.*?(<table.*?</table>)", desc, re.S)
    if m:
        for cell in re.findall(r"<td valign=top>(.*?)</td>", m.group(1), re.S):
            t = _text(cell)
            regions.append({"name": re.sub(r"\s*\(.*$", "", t).strip(), "km2": _km2(t)})
    conferred = head.get("Conferimento")
    return {
        "name": name, "kind": kind, "code": head.get("Codice"),
        "conferred": conferred, "year": int(conferred[-4:]) if conferred and conferred[-4:].isdigit() else None,
        "expires": head.get("Scadenza"), "area_km2": _km2(head.get("Superficie", "")),
        "holders": holders, "regions": regions, "rings": _rings(placemark),
    }


class UnmigIdrocarburi(Source):
    info = SourceInfo(
        id="unmig_idrocarburi",
        title="Titoli minerari per idrocarburi e produzione per concessione",
        publisher="Ministero dell'Ambiente e della Sicurezza Energetica (MASE), DG Infrastrutture e sicurezza, UNMIG",
        homepage="https://unmig.mase.gov.it/",
        license="No licence stated on the files; cited as «fonte MASE-UNMIG»",
        description=f"The oil and gas titles in force in Italy (production concessions and exploration permits) "
        f"with their outlines, holders and regions, and the yearly production of every concession up to {YEAR}: "
        "natural gas in standard cubic metres, crude oil in kilograms. Concessions are administrative areas, not the "
        "outline of the field underground.",
        used_for=["Oil and gas concessions on the map (resources)"],
    )

    def fetch(self, force=False):
        self.download(KML_URL, KML_FILE, force=force)
        self.download(PROD_URL, PROD_FILE, force=force)

    def process(self):
        kml = (self.raw_dir / KML_FILE).read_bytes().decode("cp1252", errors="replace")  # declared UTF-8, written cp1252
        doc_date = re.search(r"<Document>\s*<name>(.*?)</name>", kml, re.S)
        titles = [_title(p) for p in re.findall(r"<Placemark.*?</Placemark>", kml, re.S)]

        raw = (self.raw_dir / PROD_FILE).read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        prod = defaultdict(lambda: defaultdict(dict))  # title key -> mineral key -> {year: total}
        meta = {}
        for r in csv.DictReader(io.StringIO(text), delimiter=";"):
            mk = MINERALS.get(r["Minerale"].strip())
            total = (r.get("Totale") or "").strip()
            if not mk or not total:
                continue
            k = key(r["Titolo"])
            y = int(r["Anno"])
            prod[k][mk][y] = prod[k][mk].get(y, 0) + float(total)
            if y == YEAR or k not in meta:
                meta[k] = {"title": r["Titolo"].strip(), "operator": r["Operatore"].strip(), "where": r["Regione"].strip(),
                           "offshore": r["Ub"].strip() == "Mare"}

        by_key = {key(t["name"]): t for t in titles}
        for k, t in by_key.items():
            p = prod.get(k, {})
            t["production"] = {mk: {str(y): v for y, v in sorted(series.items()) if y >= YEAR - 1}
                               for mk, series in p.items()}
            t["operator"] = meta.get(k, {}).get("operator")
            t["zone"] = meta.get(k, {}).get("where")
            t["offshore"] = meta.get(k, {}).get("offshore")
        producing_now = {k for k, p in prod.items() if any(series.get(YEAR) for series in p.values())}
        unmatched = sorted(meta[k]["title"] for k in producing_now if k not in by_key)
        conc = [t for t in titles if t["kind"] and "Concessione" in t["kind"]]
        print(f"    {len(titles)} titles ({len(conc)} production concessions); "
              f"{len(producing_now)} titles produced in {YEAR}, {len(unmatched)} not in the KML: {unmatched}")
        for mk in ("gas_sm3", "oil_kg"):
            tot = sum(p.get(mk, {}).get(YEAR, 0) for p in prod.values())
            print(f"    {YEAR} {mk}: {tot:,.0f}")
        return {
            "vintage": f"MASE-UNMIG, {_text(doc_date.group(1)) if doc_date else 'titoli minerari'}; produzione {YEAR}",
            "_files": [KML_FILE, PROD_FILE], "year": YEAR,
            "units": {"gas_sm3": "Sm³", "oil_kg": "kg"},
            "titles": titles, "unmatched_production": unmatched,
        }
