"""AGCOM Broadband Map: fibre-to-the-home coverage by comune (quarterly report)."""

import csv
import io

from ..core.source import Source, SourceInfo

URL = "https://geo.agcom.it/arcgis/sharing/rest/content/items/e78bb4e1d6c64123a241d522d845daab/data"
FILE = "agcom_reportistica_comuni_2026Q3.csv"


def _pct(s):
    s = (s or "").strip().replace("%", "").replace(",", ".")
    return round(float(s) / 100, 4) if s else None


def _int(s):
    s = (s or "").strip().replace(".", "")
    return int(s) if s.isdigit() else None


class AgcomBbmap(Source):
    info = SourceInfo(
        id="agcom_bbmap",
        title="Broadband Map, reportistica comunale (3° trimestre 2026)",
        publisher="AGCOM, Autorità per le garanzie nelle comunicazioni",
        homepage="https://maps.agcom.it/",
        license="AGCOM open data (Determina 1/16/DSD: Creative Commons CC BY 4.0); cite «AGCOM Broadband Map»",
        description="Households of each comune reached by fibre to the home (FTTH), as declared by the operators to "
        "AGCOM, with the coverage share AGCOM computes for the EU Digital Decade (DESI). It measures where the fibre "
        "arrives, not who subscribes: subscriptions are published only by region (ISTAT).",
        used_for=["Broadband lens (FTTH coverage)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        text = (self.raw_dir / FILE).read_bytes().decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text), delimiter=";")
        head = [" ".join(h.split()) for h in next(reader)]
        idx = {h: k for k, h in enumerate(head)}
        cov = idx["Copertura FTTH DESI"]
        fam = idx["Famiglie Residenti (calcolato)"]
        reached = idx["Famiglie raggiunte FTTH (calcolato)"]
        comuni, names = {}, {}
        for r in reader:
            if len(r) <= cov or not r[idx["pro_com"]].strip():
                continue
            code = r[idx["pro_com"]].strip().zfill(6)
            comuni[code] = {"ftth": _pct(r[cov]), "households": _int(r[fam]), "reached": _int(r[reached])}
            names[code] = [r[idx["Regione"]].strip(), r[idx["Comune"]].strip()]
        hh = sum(c["households"] or 0 for c in comuni.values())
        rc = sum(c["reached"] or 0 for c in comuni.values())
        print(f"    {len(comuni)} comuni; households reached by FTTH {rc:,} of {hh:,} ({rc / hh:.1%})")
        # AGCOM codes the comuni as ISTAT does today: Sardinia's on the provinces of 2025, which the build matches by
        # region and name, so the names travel with the figures.
        return {"vintage": "AGCOM Broadband Map, 3° trimestre 2026", "_files": [FILE], "comuni": comuni,
                "names": names, "italy": {"ftth": round(rc / hh, 4) if hh else None}}
