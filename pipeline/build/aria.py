"""aria.json – air quality monitoring stations (ISPRA/SNPA annual means, via cruscotto_territorio) placed on the map,
for the "Qualità dell'aria" layer: each station with its latest annual mean of PM2.5, PM10 and NO2 (µg/m³) and the
value ten years before, where measured. The WHO 2021 guidelines and the EU limits travel with the file for the legend.
"""

from __future__ import annotations

import json
import re

from ..core.geo import MapProjection
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["_world", "cruscotto_territorio"]
PRODUCES = ["aria.json"]

MIN_YEAR = 2022  # an older latest value is a station that has closed: not the air of today

LIMITS = {  # µg/m³, annual mean
    "pm25": {"who": 5, "eu": 25, "label": "PM2,5"},
    "pm10": {"who": 15, "eu": 40, "label": "PM10"},
    "no2": {"who": 10, "eu": 40, "label": "NO₂"},
}



def clean_name(name: str, comune: str | None = None) -> str:
    """Station names as the source gives them: some are UTF-8 read as Latin-1 ("LeinÃ¬"), some write the accent as
    an apostrophe ("SAN DONA'"), one is the placeholder "NA"."""
    n = (name or "").strip().replace("Ãƒ", "à")
    if "Ã" in n:
        try:
            n = n.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            n = n.replace("Ã ", "à").replace("Ã¬", "ì").replace("Ã¨", "è").replace("Ã²", "ò").replace("Ã¹", "ù")
    accent = dict(zip("AEIOUaeiou", "ÀÈÌÒÙàèìòù"))
    n = re.sub(r"(?<=\w{3})([AEIOUaeiou])'(?=$|[\s,;:)\-])", lambda m: accent[m.group(1)], n)
    n = re.sub(r"\s+", " ", n).strip()
    if n.lower() in ("", "na", "n/a", "nd"):
        n = f"Stazione di {comune}" if comune else "Stazione senza nome"
    return n


def comune_names() -> dict[str, str]:
    """ISTAT code → name, from the comuni table already built for the site (empty before its first build)."""
    path = WEB_DATA / "counties.json"
    if not path.exists():
        return {}
    table = json.loads(path.read_text(encoding="utf-8"))
    keys = [f["key"] for f in table["fields"]]
    code, name = keys.index("geoid"), keys.index("name")
    return {row[code]: row[name] for row in table["rows"]}


def build() -> None:
    world = load_interim("_world")
    proj = MapProjection(**world["projection"])
    payload = load_interim_payload("cruscotto_territorio")
    rows = payload["data"].get("air_stations") or []
    comuni = comune_names()
    out, closed = [], 0
    for r in rows:
        x, y = proj(r["lon"], r["lat"])
        st = {"c": r["code"], "n": clean_name(r["name"], comuni.get(r["comune"])), "x": round(x, 1), "y": round(y, 1), "z": r.get("zone"), "k": r.get("kind"),
              "g": r["comune"]}
        for pol in LIMITS:
            if r.get(pol) is not None and (r.get(f"{pol}_year") or 0) >= MIN_YEAR:
                st[pol] = [r[pol], r[f"{pol}_year"], r.get(f"{pol}_10y")]
        if any(pol in st for pol in LIMITS):
            out.append(st)
        else:
            closed += 1
    write_web("aria.json", {"version": 1, "vintage": "ISPRA e SNPA, medie annuali per stazione", "limits": LIMITS,
                            "stations": out})
    n = {p: sum(1 for s in out if p in s) for p in LIMITS}
    print(f"    {len(out)} stations; with {n}; {closed} left out (no measure since {MIN_YEAR})")
