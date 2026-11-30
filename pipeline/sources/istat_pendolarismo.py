"""ISTAT commuting matrix of the 2011 census: daily trips to work or study, by comune of residence, means of
transport and travel time.

The only open Italian data with the means of transport for every comune. It counts people who leave home and come
back every day (no "works from home" class), with the comuni of 2011: the builders restate the codes on today's
comuni with istat_variazioni.
"""

import zipfile

from ..core.source import Source, SourceInfo

URL = "https://www.istat.it/storage/cartografia/matrici_pendolarismo/matrici_pendolarismo_2011.zip"
FILE = "matrici_pendolarismo_2011.zip"
MEMBER = "MATRICE PENDOLARISMO 2011/matrix_pendo2011_10112014.txt"

# mezzo (means of transport) codes of the matrix
MODES = {
    "01": "train", "02": "tram", "03": "metro", "04": "urban_bus", "05": "coach", "06": "company_bus",
    "07": "car_driver", "08": "car_passenger", "09": "motorbike", "10": "bicycle", "11": "other", "12": "walk",
}
# tempo impiegato classes: up to 15 minutes, 16-30, 31-60, over 60
TIME_CLASSES = {"1": "le15", "2": "16_30", "3": "31_60", "4": "gt60"}


class IstatPendolarismo(Source):
    info = SourceInfo(
        id="istat_pendolarismo",
        title="Matrice del pendolarismo 2011 (15° Censimento della popolazione)",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/notizia/matrici-di-contiguita-distanza-e-pendolarismo/",
        license="CC BY 4.0",
        description="Daily trips to work or study at the 2011 census, by comune of residence and destination, "
        "means of transport (12 modes) and travel time class (up to 15, 16-30, 31-60, over 60 minutes). Counts "
        "people who leave home and come back every day: there is no class for working from home, and the data "
        "predate remote work. Codes are those of 2011, restated on today's comuni.",
        used_for=["City View: how workers get to work", "Commute lens (minutes, from the time classes)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        comuni: dict[str, dict] = {}
        n = 0
        with zipfile.ZipFile(self.raw_dir / FILE) as z, z.open(MEMBER) as f:
            for raw in f:
                t = raw.split()
                if len(t) < 14 or t[0] != b"L":
                    continue
                # L, residence type, prov, comune, sex, reason (1 study, 2 work), place, prov/com/state of
                # destination, mode, departure time, travel time, estimated individuals, individuals
                reason = t[5]
                if reason != b"2":
                    continue
                code = (t[2] + t[3]).decode()
                mode = MODES.get(t[10].decode())
                tclass = TIME_CLASSES.get(t[12].decode())
                w = float(t[13])
                rec = comuni.setdefault(code, {"modes": {}, "time": {}, "same_comune": 0.0, "total": 0.0})
                rec["total"] += w
                if mode:
                    rec["modes"][mode] = rec["modes"].get(mode, 0.0) + w
                if tclass:
                    rec["time"][tclass] = rec["time"].get(tclass, 0.0) + w
                if t[6] == b"1":
                    rec["same_comune"] += w
                n += 1
        for rec in comuni.values():
            for k in ("modes", "time"):
                rec[k] = {m: round(v, 1) for m, v in rec[k].items()}
            rec["total"] = round(rec["total"], 1)
            rec["same_comune"] = round(rec["same_comune"], 1)
        total = sum(r["total"] for r in comuni.values())
        print(f"    {n:,} work-trip records, {len(comuni)} comuni of residence (2011 codes), {total:,.0f} workers")
        return {"vintage": "ISTAT, matrice del pendolarismo, censimento 2011", "_files": [FILE], "year": 2011,
                "reason": "work", "comuni": comuni}
