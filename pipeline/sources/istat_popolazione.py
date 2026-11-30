"""ISTAT resident population at 1 January by comune, single year of age and sex (POSAS), and foreign residents
(STRASA). Both from demo.istat.it."""

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

YEAR = 2025
BASE_YEAR = 2020  # for population change over five years
FILES = {
    "posas": f"POSAS_{YEAR}_it_Comuni.zip",
    "posas_base": f"POSAS_{BASE_YEAR}_it_Comuni.zip",
    "strasa": f"STRASA_{YEAR}_it_Comuni.zip",
}
URLS = {
    "posas": f"https://demo.istat.it/data/posas/{FILES['posas']}",
    "posas_base": f"https://demo.istat.it/data/posas/{FILES['posas_base']}",
    "strasa": f"https://demo.istat.it/data/strasa/{FILES['strasa']}",
}
SERIES_YEARS = list(range(BASE_YEAR, YEAR + 1))  # pop_series: residents at 1 January of each year
for _y in SERIES_YEARS[1:-1]:
    FILES[f"posas_{_y}"] = f"POSAS_{_y}_it_Comuni.zip"
    URLS[f"posas_{_y}"] = f"https://demo.istat.it/data/posas/{FILES[f'posas_{_y}']}"
TOTAL_AGE = 999  # the row ISTAT adds with the comune's total


def _rows(path):
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        text = z.read(name).decode("utf-8-sig")
    lines = text.splitlines()
    start = next(k for k, l in enumerate(lines) if l.startswith('"Codice comune"') or l.startswith("Codice comune"))
    return csv.DictReader(io.StringIO("\n".join(lines[start:])), delimiter=";")


def _median_age(ages: list[int]) -> float | None:
    """Median from single-year counts, interpolated inside the median year (age a covers a..a+1)."""
    total = sum(ages)
    if not total:
        return None
    half, run = total / 2, 0
    for a, n in enumerate(ages):
        if n and run + n >= half:
            return round(a + (half - run) / n, 1)
        run += n
    return None


class IstatPopolazione(Source):
    info = SourceInfo(
        id="istat_popolazione",
        title=f"Popolazione residente e popolazione straniera residente al 1° gennaio {YEAR}, per comune",
        publisher="ISTAT, Istituto nazionale di statistica (demo.istat.it)",
        homepage="https://demo.istat.it/",
        license="CC BY 4.0",
        description=f"Residents of every comune by single year of age and sex at 1 January {YEAR} (POSAS) and at "
        f"1 January {BASE_YEAR} for the five-year change, and residents with a foreign citizenship (STRASA). "
        "Foreign citizenship is not the same as being born abroad: naturalised Italians are not counted, children "
        "born in Italy to foreign parents are.",
        used_for=["Population and density lenses", "Median age, over-65s, under-15s", "Foreign residents",
                  "City and region population", "Population change"],
    )

    def fetch(self, force=False):
        for k in FILES:
            self.download(URLS[k], FILES[k], force=force, expect_binary=True)

    def _posas(self, key):
        ages: dict[str, list[int]] = {}
        names, totals = {}, {}
        for r in _rows(self.raw_dir / FILES[key]):
            code, age, tot = r["Codice comune"], int(r["Età"]), int(r["Totale"])
            names[code] = r["Comune"]
            if age == TOTAL_AGE:
                totals[code] = tot
                continue
            a = ages.setdefault(code, [0] * 101)
            a[min(age, 100)] += tot
        return ages, names, totals

    def _totals(self, key):
        return {r["Codice comune"]: int(r["Totale"]) for r in _rows(self.raw_dir / FILES[key]) if int(r["Età"]) == TOTAL_AGE}

    def process(self):
        ages, names, totals = self._posas("posas")
        _, _, base_totals = self._posas("posas_base")
        by_year = {BASE_YEAR: base_totals, YEAR: totals}
        for y in SERIES_YEARS[1:-1]:
            by_year[y] = self._totals(f"posas_{y}")
        foreign: dict[str, int] = {}
        for r in _rows(self.raw_dir / FILES["strasa"]):
            if int(r["Età"]) == TOTAL_AGE:
                foreign[r["Codice comune"]] = int(r["Maschi"]) + int(r["Femmine"])
        comuni = {}
        for code, a in ages.items():
            pop = totals.get(code, sum(a))
            comuni[code] = {
                "name": names[code],
                "population": pop,
                "population_base": base_totals.get(code),
                "median_age": _median_age(a),
                "under15": sum(a[:15]),
                "over65": sum(a[65:]),
                "foreign": foreign.get(code, 0),
                "ages": a,
                "series": [by_year[y].get(code) for y in SERIES_YEARS],
            }
        missing_base = sum(1 for c in comuni.values() if c["population_base"] is None)
        print(f"    {len(comuni)} comuni, {sum(c['population'] for c in comuni.values()):,} residents; "
              f"{missing_base} without a {BASE_YEAR} figure (comuni created by mergers since)")
        return {
            "vintage": f"ISTAT, popolazione residente al 1° gennaio {YEAR}",
            "_files": list(FILES.values()),
            "year": YEAR,
            "base_year": BASE_YEAR,
            "series_years": SERIES_YEARS,
            # every code of every year, old codes included, for restating on today's comuni (istat_variazioni)
            "totals_by_year": {str(y): by_year[y] for y in SERIES_YEARS},
            "comuni": comuni,
        }
