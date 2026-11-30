"""Ministry of Economy and Finance: personal income tax (IRPEF) returns by postcode (CAP), 41 large comuni."""

import csv
import io
import zipfile

from ..core import fetch
from ..core.source import Source, SourceInfo

YEAR = 2023
FILE = f"sub_{YEAR}.zip"
URL = "https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?opendata=yes"


def _num(s: str) -> float:
    s = (s or "").strip()
    return float(s) if s else 0.0


class MefCap(Source):
    info = SourceInfo(
        id="mef_cap",
        title=f"Redditi e principali variabili IRPEF su base subcomunale (CAP), anno d'imposta {YEAR}",
        publisher="Ministero dell'Economia e delle Finanze, Dipartimento delle Finanze",
        homepage=URL,
        license="Dati aperti MEF",
        description=f"Income declared by the taxpayers of each postcode (CAP) of the 41 comuni the Department publishes "
        f"below comune level, for {YEAR}: number of returns with a total income and its amount. The CAP average is "
        "amount ÷ number; the Quartieri view carries it to OMI zones with OpenStreetMap addresses.",
        used_for=["Quartieri view: estimated income per OMI zone"],
    )

    def fetch(self, force=False):
        fetch.register_local(self.id, FILE, URL, "downloaded by hand from the Department's open data page")

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            text = z.read(name).decode("latin-1")
        comuni: dict[str, dict] = {}
        for r in csv.DictReader(io.StringIO(text), delimiter=";"):
            code = (r.get("Codice Istat Comune") or "").strip().zfill(6)
            cap = (r.get("CAP") or "").strip()
            n = _num(r.get("Reddito complessivo - Frequenza"))
            amount = _num(r.get("Reddito complessivo - Ammontare in euro"))
            if not cap.isdigit() or n <= 0:
                continue
            comuni.setdefault(code, {})[cap] = [int(n), amount]
        print(f"    {len(comuni)} comuni, {sum(len(c) for c in comuni.values())} CAP")
        return {"vintage": f"MEF, dichiarazioni IRPEF anno d'imposta {YEAR}, per CAP", "_files": [FILE], "year": YEAR, "comuni": comuni}
