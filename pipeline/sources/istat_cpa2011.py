"""ISTAT census 2011 variables by census section (dati-cpa_2011.zip, www.istat.it): here the families by tenure of their
home (A46 rented, A47 owned, A48 other title), summed per comune on 2011 codes. build/comuni.py restates them on
today's comuni. It is the latest homeownership figure per comune that answers from outside: the 2021 one sits on the
ISTAT data server (esploradati), which refuses connections.
"""

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

URL = "https://www.istat.it/storage/cartografia/variabili-censuarie/dati-cpa_2011.zip"
FILE = "dati-cpa_2011.zip"
KEYS = {"A46": "rented", "A47": "owned", "A48": "other"}


class IstatCpa2011(Source):
    info = SourceInfo(
        id="istat_cpa2011",
        title="Censimento 2011, variabili per sezione di censimento: famiglie per titolo di godimento dell'abitazione",
        publisher="ISTAT",
        homepage="https://www.istat.it/notizia/dati-per-sezioni-di-censimento/",
        license="CC BY 3.0 IT",
        description="Families living in a rented home, an owned home or under another title, per census section of the "
        "2011 census, summed per comune.",
        used_for=["Homeownership lens (per comune)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        z = zipfile.ZipFile(self.raw_dir / FILE)
        comuni: dict[str, dict] = {}
        for name in z.namelist():
            if not (name.startswith("Sezioni") and name.endswith("_sezioni.csv")):
                continue
            text = z.read(name).decode("latin-1")
            for r in csv.DictReader(io.StringIO(text), delimiter=";"):
                code = (r.get("PROCOM") or "").strip()
                if not code.isdigit():
                    continue
                rec = comuni.setdefault(code.zfill(6), dict.fromkeys(KEYS.values(), 0))
                for k, v in KEYS.items():
                    try:
                        rec[v] += int(r.get(k) or 0)
                    except ValueError:
                        pass
        tot = {k: sum(r[k] for r in comuni.values()) for k in KEYS.values()}
        print(f"    {len(comuni)} comuni (2011 codes); Italy: {tot}, owned {tot['owned'] / sum(tot.values()):.1%}")
        return {"vintage": "ISTAT, censimento 2011 (variabili per sezione)", "comuni": comuni, "_files": [FILE]}
