"""aria.json – air quality monitoring stations (ISPRA/SNPA annual means, via cruscotto_territorio) placed on the map,
for the "Qualità dell'aria" layer: each station with its latest annual mean of PM2.5, PM10 and NO2 (µg/m³) and the
value ten years before, where measured. The WHO 2021 guidelines and the EU limits travel with the file for the legend.
"""

from __future__ import annotations

from ..core.geo import MapProjection
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["_world", "cruscotto_territorio"]
PRODUCES = ["aria.json"]

MIN_YEAR = 2022  # an older latest value is a station that has closed: not the air of today

LIMITS = {  # µg/m³, annual mean
    "pm25": {"who": 5, "eu": 25, "label": "PM2,5"},
    "pm10": {"who": 15, "eu": 40, "label": "PM10"},
    "no2": {"who": 10, "eu": 40, "label": "NO₂"},
}


def build() -> None:
    world = load_interim("_world")
    proj = MapProjection(**world["projection"])
    payload = load_interim_payload("cruscotto_territorio")
    rows = payload["data"].get("air_stations") or []
    out, closed = [], 0
    for r in rows:
        x, y = proj(r["lon"], r["lat"])
        st = {"c": r["code"], "n": r["name"], "x": round(x, 1), "y": round(y, 1), "z": r.get("zone"), "k": r.get("kind"),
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
