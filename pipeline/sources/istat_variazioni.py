"""ISTAT administrative changes of the comuni since 1991: which comuni were dissolved into which (mergers).

Used to restate older figures (population before a merger, income of a tax year before it) on today's comuni:
an old comune's figure is added to the comune it ended up in.
"""

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

URL = "https://www.istat.it/storage/codici-unita-amministrative/Variazioni-amministrative-e-territoriali-dal-1991.zip"
FILE = "Variazioni-amministrative-e-territoriali-dal-1991.zip"
COL_NEW = "Codice del Comune associato alla variazione o nuovo codice Istat del Comune "


class IstatVariazioni(Source):
    info = SourceInfo(
        id="istat_variazioni",
        title="Variazioni amministrative e territoriali dei comuni dal 1991",
        publisher="ISTAT, Istituto nazionale di statistica",
        homepage="https://www.istat.it/classificazione/codici-dei-comuni-delle-province-e-delle-regioni/",
        license="CC BY 4.0",
        description="Every change to the comuni since 1991: renames, code changes, mergers (a comune dissolved into "
        "another, type ES) and transfers of territory. Mergers and code changes restate older population and income "
        "figures on today's comuni.",
        used_for=["Population series and change on today's comuni", "Income of comuni merged after the tax year"],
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
            text = raw.decode("cp1252")
        rows = list(csv.DictReader(io.StringIO(text), delimiter=";"))
        # old code -> code it continued as. The rows point in different directions by type:
        #   ES   the comune is dissolved into the associated one (merger)         comune -> associated
        #   AQES the comune absorbs the associated, dissolved one               associated -> comune
        #   AP   the comune moves to another province and takes the new code  comune -> associated
        #   CECS part of the comune became the new associated comune          kept apart as a split
        # CS rows restate a merger from the new comune's side (new -> each old one) and are not needed; CE/AQ move
        # part of a territory between existing comuni, which population files cannot split, so they are left out.
        moves, splits = {}, {}
        for r in rows:
            kind = r["Tipo variazione"].strip()
            code = r["Codice Comune formato alfanumerico"].strip()
            assoc = (r.get(COL_NEW) or "").strip()
            if not assoc or assoc == code:
                continue
            if kind in ("ES", "AP"):
                moves[code] = (assoc, int(r["Anno"]))
            elif kind == "AQES":
                moves[assoc] = (code, int(r["Anno"]))
            elif kind == "CECS":  # part of the comune became the new associated comune
                splits[assoc] = (code, int(r["Anno"]))
        print(f"    {len(rows)} changes; {len(moves)} comuni dissolved or renumbered")
        return {"vintage": "ISTAT, variazioni dei comuni dal 1° gennaio 1991", "_files": [FILE],
                "moves": {k: list(v) for k, v in moves.items()},
                "splits": {k: list(v) for k, v in splits.items()}}  # new comune -> [comune it was carved out of, year]
