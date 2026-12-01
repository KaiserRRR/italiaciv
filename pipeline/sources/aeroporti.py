"""Eurostat: passengers and freight per Italian airport (avia_paoa, avia_gooa); positions from OurAirports.

Both tables split each airport by schedule (scheduled, non-scheduled) and coverage (national, international, EU,
extra-EU); only the TOTAL/TOTAL row is read, so nothing is counted twice.
"""

import csv
import io
import re
from collections import defaultdict

from ..core.source import Source, SourceInfo

START = 2023
PAX_URL = ("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/A.PAS.PAS_CRD...?"
           f"format=SDMX-CSV&startPeriod={START}&compressed=false")
PAX_FILE = "avia_paoa.csv"
FRT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_gooa/A.T.FRM_LD_NLD.TOTAL.TOTAL.?"
           f"format=SDMX-CSV&startPeriod={START}&compressed=false")
FRT_FILE = "avia_gooa.csv"
OA_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
OA_FILE = "ourairports-airports.csv"

# Italian names of the cities OurAirports gives in English.
CITY_IT = {"Rome": "Roma", "Milan": "Milano", "Venice": "Venezia", "Naples": "Napoli", "Turin": "Torino",
           "Florence": "Firenze", "Genoa": "Genova", "Sicily": "Sicilia", "Sardinia": "Sardegna"}


# Italian names where OurAirports' English name gives no usable form (no city, or a region): ICAO → name.
NAME_IT = {"LIME": "Aeroporto di Bergamo-Orio al Serio Il Caravaggio", "LICJ": "Aeroporto di Palermo Falcone-Borsellino",
           "LIBP": "Aeroporto d'Abruzzo", "LIPY": "Aeroporto delle Marche", "LIPR": "Aeroporto di Rimini Federico Fellini",
           "LICT": "Aeroporto di Trapani-Birgi Vincenzo Florio", "LIRQ": "Aeroporto di Firenze-Peretola",
           "LIMF": "Aeroporto di Torino-Caselle", "LIRA": "Aeroporto di Roma-Ciampino G. B. Pastine"}

# The name each airport goes by (city and place), IATA → name: OurAirports' municipality is the comune of the airfield
# (Ferno for Malpensa, Segrate for Linate), or a hamlet (Caselle for Verona).
KNOWN_AS = {
    "FCO": "Roma Fiumicino", "MXP": "Milano Malpensa", "BGY": "Bergamo Orio al Serio", "NAP": "Napoli Capodichino",
    "CTA": "Catania Fontanarossa", "VCE": "Venezia Tessera", "BLQ": "Bologna Marconi", "LIN": "Milano Linate",
    "PMO": "Palermo Punta Raisi", "BRI": "Bari Palese", "PSA": "Pisa San Giusto", "CAG": "Cagliari Elmas",
    "TRN": "Torino Caselle", "OLB": "Olbia Costa Smeralda", "VRN": "Verona Villafranca", "CIA": "Roma Ciampino",
    "FLR": "Firenze Peretola", "BDS": "Brindisi Casale", "TSF": "Treviso Canova", "SUF": "Lamezia Terme",
    "AHO": "Alghero Fertilia", "TRS": "Trieste Ronchi dei Legionari", "GOA": "Genova Sestri", "PSR": "Pescara",
    "TPS": "Trapani Birgi", "REG": "Reggio Calabria", "PEG": "Perugia Sant'Egidio", "AOI": "Ancona Falconara",
    "RMI": "Rimini Miramare", "CRV": "Crotone", "PMF": "Parma", "CIY": "Comiso", "FRL": "Forlì",
    "VBS": "Brescia Montichiari", "QSR": "Salerno Pontecagnano", "CUF": "Cuneo Levaldigi", "BZO": "Bolzano",
    "TTB": "Tortolì Arbatax", "PNL": "Pantelleria", "LMP": "Lampedusa", "FOG": "Foggia", "EBA": "Isola d'Elba",
}


def _city(s: str) -> str | None:
    s = re.sub(r"\s*\([A-Z]{2}\)\s*$", "", (s or "").strip())  # 'Isola di Capo Rizzuto (KR)'
    return " ".join(CITY_IT.get(w, w) for w in s.split()) or None


def _name(s: str) -> str:
    """'Rome–Fiumicino Leonardo da Vinci International Airport' → 'Aeroporto di Roma-Fiumicino Leonardo da Vinci'."""
    s = re.sub(r"\s+(International\s+)?Air(port|base|field)$", "", s.strip(), flags=re.I)
    s = s.replace("–", "-").replace("—", "-")
    s = re.sub(r"\b(" + "|".join(CITY_IT) + r")\b", lambda m: CITY_IT[m.group(1)], s)
    return f"Aeroporto di {s}"


class Aeroporti(Source):
    info = SourceInfo(
        id="aeroporti",
        title="Air passenger and freight transport by reporting airport (avia_paoa, avia_gooa); OurAirports",
        publisher="Eurostat, from ENAC data; OurAirports",
        homepage="https://ec.europa.eu/eurostat/web/transport/database",
        license="Eurostat: reuse with attribution (CC BY 4.0); OurAirports: public domain",
        description="Passengers carried (arrivals plus departures) and freight and mail loaded and unloaded at every "
        "Italian airport in Eurostat's air transport statistics, which cover airports with more than 150,000 "
        "passengers a year. Positions from OurAirports by ICAO code.",
        used_for=["Airports on the map (infrastructure)"],
    )

    def fetch(self, force=False):
        self.download(PAX_URL, PAX_FILE, force=force)
        self.download(FRT_URL, FRT_FILE, force=force)
        self.download(OA_URL, OA_FILE, force=force)

    def _table(self, file: str) -> dict:
        out = defaultdict(dict)  # icao -> {year: value}
        for r in csv.DictReader(io.StringIO((self.raw_dir / file).read_text(encoding="utf-8-sig"))):
            if (r["rep_airp"].startswith("IT_") and r["schedule"] == "TOTAL" and r["tra_cov"] == "TOTAL"
                    and r["OBS_VALUE"].strip()):
                out[r["rep_airp"][3:]][int(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
        return out

    def process(self):
        pax, frt = self._table(PAX_FILE), self._table(FRT_FILE)
        oa = {r["ident"]: r for r in csv.DictReader(io.StringIO((self.raw_dir / OA_FILE).read_text(encoding="utf-8")))}
        year = max(y for s in pax.values() for y in s)
        airports, missing, older = [], [], []
        for icao in sorted(set(pax) | set(frt)):
            p, f = pax.get(icao, {}), frt.get(icao, {})
            y = year if year in p or year in f else max([*p, *f])
            if y != year:
                older.append(icao)
            a = oa.get(icao)
            if not a:
                missing.append(icao)
                continue
            cargo = f.get(y)
            airports.append({
                "id": a.get("iata_code") or icao, "icao": icao, "name": NAME_IT.get(icao) or _name(a["name"]),
                "city": KNOWN_AS.get(a.get("iata_code")) or _city(a["municipality"]),
                "lon": float(a["longitude_deg"]), "lat": float(a["latitude_deg"]),
                "enplanements": round(p[y]) if y in p else None,
                "enplanements_prev": round(p[y - 1]) if y - 1 in p else None,
                "cargo_tonnes": round(cargo) if cargo is not None else None,
                "cargo_lbs": None,  # the US field is all-cargo landed weight: no Italian equivalent, see cargo_tonnes
                "year": y,
            })
        airports.sort(key=lambda a: -(a["enplanements"] or 0))
        print(f"    {len(airports)} airports, {year}: {sum(a['enplanements'] or 0 for a in airports if a['year'] == year):,} "
              f"passengers; latest year older than {year}: {older}; not in OurAirports: {missing}")
        rule = (f"Every Italian airport in Eurostat's air transport statistics ({len(airports)} airports with more "
                f"than 150,000 passengers a year), {year} (or the latest year it reported). The passenger figure is "
                "passengers carried, arrivals plus departures, not boardings only as in the American original; "
                "freight is freight and mail loaded and unloaded, in tonnes. Placed by ICAO code with OurAirports.")
        return {"vintage": f"Eurostat avia_paoa and avia_gooa, {year}", "_files": [PAX_FILE, FRT_FILE, OA_FILE],
                "year": year, "rule": rule, "airports": airports}
