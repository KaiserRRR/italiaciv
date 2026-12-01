"""CORDIS (European Commission): EU research grants of Horizon 2020 and Horizon Europe by participating
organisation. Kept: Italian higher-education participants (activityType HES), summed per organisation."""

from __future__ import annotations

import csv
import io
import zipfile
from collections import defaultdict

from ..core.source import Source, SourceInfo

FILES = {
    "cordis-h2020projects-csv.zip": "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip",
    "cordis-HORIZONprojects-csv.zip": "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip",
}
PROGRAMMES = {"cordis-h2020projects-csv.zip": "H2020", "cordis-HORIZONprojects-csv.zip": "HORIZON"}


def _eur(s) -> float:
    s = (s or "").strip()
    if not s:
        return 0.0
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


class Cordis(Source):
    info = SourceInfo(
        id="cordis",
        title="CORDIS: Horizon 2020 and Horizon Europe projects and participants",
        publisher="Commissione europea, Ufficio delle pubblicazioni (CORDIS)",
        homepage="https://cordis.europa.eu/",
        license="Commission reuse policy (Decision 2011/833/EU): reuse allowed with acknowledgement",
        description="EU contribution to every participant of every Horizon 2020 (2014-2020) and Horizon Europe "
        "(2021-2027, signed so far) project. Here: Italian universities and other higher-education participants, "
        "summed per organisation. It is EU grant money only: not a university's whole research spending.",
        used_for=["Wonders: universities ranked by EU research grants"],
    )

    def fetch(self, force=False):
        for name, url in FILES.items():
            self.download(url, name, force=force, expect_binary=True)

    def process(self):
        orgs = defaultdict(lambda: {"names": defaultdict(int), "eur": 0.0, "projects": set(), "by_programme": defaultdict(float),
                                    "city": None, "vat": None, "geo": None})
        for fname, prog in PROGRAMMES.items():
            with zipfile.ZipFile(self.raw_dir / fname) as z:
                member = next(n for n in z.namelist() if n.lower().endswith("organization.csv"))
                text = z.read(member).decode("utf-8-sig", errors="replace")
            n = 0
            for r in csv.DictReader(io.StringIO(text), delimiter=";"):
                if (r.get("country") or "").strip() != "IT" or (r.get("activityType") or "").strip() != "HES":
                    continue
                oid = (r.get("organisationID") or "").strip()
                o = orgs[oid]
                eur = _eur(r.get("ecContribution"))
                o["eur"] += eur
                o["by_programme"][prog] += eur
                o["projects"].add((prog, r.get("projectID")))
                o["names"][" ".join((r.get("name") or "").split())] += 1
                o["city"] = o["city"] or (r.get("city") or "").strip() or None
                o["vat"] = o["vat"] or (r.get("vatNumber") or "").strip() or None
                o["geo"] = o["geo"] or (r.get("geolocation") or "").strip() or None
                n += 1
            print(f"    {prog}: {n} participations of Italian higher-education organisations")
        out = []
        for oid, o in orgs.items():
            out.append({"id": oid, "name": max(o["names"], key=o["names"].get), "city": o["city"], "vat": o["vat"],
                        "geolocation": o["geo"], "eu_contribution_eur": round(o["eur"]),
                        "by_programme": {k: round(v) for k, v in o["by_programme"].items()},
                        "projects": len(o["projects"])})
        out.sort(key=lambda o: -o["eu_contribution_eur"])
        return {"vintage": "CORDIS Horizon 2020 and Horizon Europe project data (as downloaded)",
                "_files": list(FILES), "organisations": out}
