"""Ministry of Economy and Finance: personal income tax (IRPEF) returns by comune."""

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

YEAR = 2023  # tax year (returns filed in 2024)
FILE = f"Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_{YEAR}.zip"
URL = f"https://www1.finanze.gov.it/finanze/analisi_stat/public/v_4_0_0/contenuti/{FILE}"


def _num(s: str) -> float | None:
    s = (s or "").strip()
    return float(s) if s else None


class MefIrpef(Source):
    info = SourceInfo(
        id="mef_irpef",
        title=f"Redditi e principali variabili IRPEF su base comunale, anno d'imposta {YEAR}",
        publisher="Ministero dell'Economia e delle Finanze, Dipartimento delle Finanze",
        homepage="https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?opendata=yes",
        license="CC BY 4.0",
        description=f"Income declared by the taxpayers resident in each comune for {YEAR}: number of taxpayers and "
        "total income (reddito complessivo). Income that is not declared, taxed at a flat rate outside IRPEF or "
        "below the filing threshold is not in these figures.",
        used_for=["Income lens", "City and region income"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            raw = z.read(name)
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        comuni = {}
        for r in csv.DictReader(io.StringIO(text), delimiter=";"):
            code = (r.get("Codice Istat Comune") or "").strip().zfill(6)
            n = _num(r.get("Numero contribuenti"))
            amount = _num(r.get("Reddito complessivo - Ammontare in euro"))
            if not code.strip("0") or n is None:
                continue
            comuni[code] = {"taxpayers": int(n), "income_total": amount}
        print(f"    {len(comuni)} comuni with IRPEF returns")
        return {"vintage": f"MEF, dichiarazioni IRPEF anno d'imposta {YEAR}", "_files": [FILE], "year": YEAR, "comuni": comuni}
