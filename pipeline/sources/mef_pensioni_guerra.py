"""MEF, Dipartimento dell'Amministrazione Generale: pensioni pagate a ottobre 2026, per tipo di pensione e ufficio.

The raw file is the portal's «Tipo pensione» download: comma-separated, every field quoted except the first
(«Anno»), 18 fields per row. Each row is a pension type × paying office × qualification × title, with the number of
«partite» (one per pension in payment). Only the war pensions are kept: the pension description starts with
«GUERRA» or «Pensione di guerra». The other rows (tabular, terrorism victims, vaccine damage, medal allowances, ...)
are totalled and left out.
"""

import csv
from collections import Counter

from ..core import fetch
from ..core.source import Source, SourceInfo

FILE = "Dati_Tipo_Pensione_202610.csv"
URL = "https://datipensioni.mef.gov.it/datipensioni/download"
FIELDS = 18
NOT_PENSIONS = ("ASSEGNI DI MEDAGLIA", "PRIVILEGIATE IN FUNZIONE")


def is_war(description: str) -> bool:
    d = " ".join(description.upper().split())
    return (d.startswith("GUERRA") or d.startswith("PENSIONE DI GUERRA")) and not d.startswith(NOT_PENSIONS)


class MefPensioniGuerra(Source):
    info = SourceInfo(
        id="mef_pensioni_guerra",
        title="Dati pensioni: tipo pensione, ottobre 2026",
        publisher="Ministero dell'Economia e delle Finanze, Dipartimento dell'Amministrazione Generale",
        homepage=URL,
        license="CC BY 4.0",
        description="Le pensioni in pagamento a ottobre 2026 per tipo di pensione, qualifica, titolo e ufficio pagatore "
        "(provincia), con il numero di partite. Le pensioni di guerra (dirette, di reversibilità, per perseguitati "
        "politici e per reduci dei campi di concentramento) sono pagate a invalidi, vedove, orfani e genitori, militari "
        "e civili. Non sono i veterani: in Italia una statistica dei veterani non esiste.",
        used_for=["Lente «Pensioni di guerra» (per provincia dell'ufficio pagatore)"],
    )

    def fetch(self, force=False):
        fetch.register_local(self.id, FILE, URL, "scaricato a mano dal portale, sezione «Tipo pensione», ottobre 2026")

    def process(self):
        with open(self.raw_dir / FILE, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=",", quotechar='"'))
        head, rows = rows[0], rows[1:]
        bad = [i for i, r in enumerate(rows) if len(r) != FIELDS]
        if len(head) != FIELDS or bad:
            raise ValueError(f"{FILE}: expected {FIELDS} fields per row, rows {bad[:5]} differ")
        i_desc, i_sig, i_n = head.index("Descrizione pensione"), head.index("Sigla"), head.index("Numero Partite")
        i_type = head.index("Tipo Pensione")
        by_sigla: Counter = Counter()
        kept: Counter = Counter()
        kept_type: Counter = Counter()
        left_out: Counter = Counter()
        offices = {}
        for r in rows:
            n = int(r[i_n])
            desc = " ".join(r[i_desc].split())
            if is_war(desc):
                kept[desc] += n
                kept_type[r[i_type]] += n
                by_sigla[r[i_sig]] += n
                offices[r[i_sig]] = r[head.index("Ufficio")]
            else:
                left_out[desc] += n
        print(f"    {sum(kept.values())} war partite kept in {len(by_sigla)} offices; {sum(left_out.values())} left out")
        return {"vintage": "MEF, pensioni in pagamento a ottobre 2026 (tipo pensione)", "_files": [FILE],
                "by_sigla": dict(by_sigla), "offices": offices, "kept": dict(kept), "kept_by_type": dict(kept_type),
                "left_out": dict(left_out)}
