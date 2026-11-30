"""MUR, USTAT open data: Italian universities, students enrolled per university and per course (with the comune
where each course is taught)."""

from __future__ import annotations

import csv
import io
from collections import defaultdict

from ..core.source import Source, SourceInfo

BASE = "https://dati-ustat.mur.gov.it/dataset"
FILES = {
    "01_atenei.csv": f"{BASE}/bed0c71e-9f86-4a0f-a266-963b6f7bbbd2/resource/820aefe6-0662-4656-84ec-d8859a2a3b7e/download/01_atenei.csv",
    "02_iscrittixateneo.csv": f"{BASE}/3dd9ca7f-9cc9-4a1a-915c-e569b181dbd5/resource/32d26e28-a0b5-45f3-9152-6072164f3e63/download/02_iscrittixateneo.csv",
    "13_iscrittixcorso.csv": f"{BASE}/3dd9ca7f-9cc9-4a1a-915c-e569b181dbd5/resource/ad5a1516-ccd3-4eb8-a889-f584f04de578/download/13_iscrittixcorso.csv",
}
YEAR = "2024/2025"  # the latest academic year with final enrolment counts (USTAT also lists 2025/2026, provisional)


def _read(raw: bytes) -> list[dict]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def _int(s) -> int:
    try:
        return int(float(str(s).replace(",", ".")))
    except (TypeError, ValueError):
        return 0


class UstatAtenei(Source):
    info = SourceInfo(
        id="ustat_atenei",
        title=f"Iscritti alle università italiane per ateneo e per corso, a.a. {YEAR}",
        publisher="Ministero dell'Università e della Ricerca, Ufficio di Statistica (USTAT)",
        homepage="https://ustat.mur.gov.it/",
        license="Italian Open Data License v2.0",
        description=f"Students enrolled in each university in the academic year {YEAR} (both sexes summed), the "
        "university register (state or private, telematic or not) and the comune where each degree course is "
        "taught, used to place each university where most of its students are enrolled.",
        used_for=["Wonders: universities (enrolment and position)"],
    )

    def fetch(self, force=False):
        for name, url in FILES.items():
            self.download(url, name, force=force)

    def process(self):
        reg = _read((self.raw_dir / "01_atenei.csv").read_bytes())
        atenei = {}
        for r in reg:
            cod = (r.get("COD_Ateneo") or "").strip()
            if cod:
                atenei[cod] = {"code": cod, "name": " ".join((r.get("NomeEsteso") or "").split()),
                               "short": (r.get("NomeOperativo") or "").strip(), "status": (r.get("Status") or "").strip(),
                               "type": (r.get("Descrizione") or "").strip(), "state_run": (r.get("StataleLibera") or "").strip() == "S",
                               "city": (r.get("CITTA") or "").strip(), "province": (r.get("PROVINCIA") or "").strip(),
                               "region": (r.get("REGIONE") or "").strip()}
        enrol = defaultdict(int)
        years = set()
        for r in _read((self.raw_dir / "02_iscrittixateneo.csv").read_bytes()):
            years.add(r["AnnoA"])
            if r["AnnoA"] == YEAR:
                enrol[r["AteneoCOD"].strip().zfill(5)] += _int(r["Iscritti"])
        by_comune = defaultdict(lambda: defaultdict(int))
        for r in _read((self.raw_dir / "13_iscrittixcorso.csv").read_bytes()):
            if r.get("AnnoA") != YEAR:
                continue
            sede = (r.get("SedeC") or "").strip()
            if sede:
                by_comune[r["AteneoCOD"].strip().zfill(5)][sede.zfill(6)] += _int(r.get("Iscritti"))
        out = {}
        for cod, n in enrol.items():
            a = atenei.get(cod) or {"code": cod, "name": None}
            com = by_comune.get(cod) or {}
            main = max(com, key=com.get) if com else None
            out[cod] = {**a, "enrollment": n, "main_comune": main,
                        "main_comune_share": round(com[main] / sum(com.values()), 3) if main else None}
        print(f"    {len(out)} universities with students in {YEAR} ({sum(enrol.values()):,} enrolled); "
              f"{sum(1 for v in out.values() if v['main_comune'])} placed by course comune; years {min(years)}–{max(years)}")
        return {"vintage": f"MUR USTAT, iscritti a.a. {YEAR}", "_files": list(FILES), "year": YEAR,
                "enrollment_year": int(YEAR[:4]), "universities": out,
                "register": atenei}  # every university and school in the MUR register, with or without students
