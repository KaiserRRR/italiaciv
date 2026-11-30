"""disasters.json – Italy's national states of emergency (Civil Protection Department tables) by comune and region,
and the costliest emergencies by the money the declarations assigned. Lazy-loaded by the Disasters advisor and
the City View; see docs/DATA_CONTRACTS.md.

The file keeps the contract's two blocks, `fema` (declarations) and `noaa` (costliest events), so the frontend reads
it unchanged; their rules and vintages say what the Italian numbers are.

Also the shared helper `county_declarations(dpc, geoids)`, for the Disasters lens and the counties.json `disasters`
column, so all three count declarations the same way.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["_world", "_comuni", "istat_confini", "dpc_emergenze"]
PRODUCES = ["disasters.json"]

WINDOW_START = "2013-01-01"
RECENT_DAYS = 365
TOP_COSTLIEST = 10

TYPES = [
    {"id": "flood", "name": "Floods & landslides", "incident_types": ["meteo-hydro: flood, landslide, river overflow"]},
    {"id": "severe_storm", "name": "Severe weather (rain, wind, storm surges)", "incident_types": ["meteo-hydro: weather events not described further"]},
    {"id": "winter", "name": "Snow, ice & avalanches", "incident_types": ["meteo-hydro: snowfall, frost, avalanches"]},
    {"id": "drought", "name": "Drought & water-supply crises", "incident_types": ["water shortage"]},
    {"id": "earthquake", "name": "Earthquakes & volcanoes", "incident_types": ["seismic and volcanic"]},
    {"id": "fire", "name": "Wildfires", "incident_types": ["fires"]},
    {"id": "other", "name": "Other (environmental, technological, …)", "incident_types": []},
]
TYPE_IDS = [t["id"] for t in TYPES]

# Text patterns on the event description (lower case, accents removed), checked in this order.
RX = {
    "drought": re.compile(r"idric|idropotabil|siccit|deficit"),
    "winter": re.compile(r"nevos|nevicat|\bneve\b|gelo|gelat|valang"),
    "flood": re.compile(r"alluvion|esondaz|fran[aeo]|idrogeolog|dissesto|piena|allagament"),
    "fire": re.compile(r"incend"),
}
NATIONWIDE = re.compile(r"territorio nazionale")

FEMA_RULE = (
    "Distinct national states of emergency declared by the Council of Ministers since {start} (Civil Protection "
    "Department tables published under art. 42 d.lgs. 33/2013), one per declaration row; extensions and further "
    "allocations of the same emergency are not counted again. The tables name regions and provinces, never comuni: "
    "every comune of a named province counts the declaration, and when a declaration names no province (\"all "
    "provinces\", \"the whole region\" or a list of comuni only) every comune of the region counts it, so a comune "
    "is counted even when the emergency covered only part of its province or region. A declaration that names "
    "several regions counts once in each. Emergencies declared for the whole national territory (COVID-19, "
    "Ukrainian refugees, migrant arrivals) are left out, as are the older ones the tables still list (before "
    "{start}). Types come from the table (seismic and volcanic; environmental, technological and fires) and, for "
    "weather emergencies, from words in the event description (drought or water supply; snow; flood or "
    "landslide); weather events the description does not qualify are 'severe weather'. A declaration is an "
    "administrative act, not a measure of damage."
)
NOAA_RULE = (
    "The same states of emergency ranked by the money assigned to them by the Council of Ministers (the funds "
    "in the declarations and later top-ups, in current euro): emergency-phase money for relief, services and "
    "urgent works, not the damage. For comparison each event also carries the needs the Region reported and the "
    "delegated commissioner's later survey of needs (public assets, private homes, businesses) where the table "
    "gives them; these too are administrative estimates, not insured or total economic losses, and they are "
    "missing for most earthquakes, whose reconstruction is funded by special laws. Region figures leave out "
    "emergencies declared for several regions at once (the money is not split by region); the national "
    "figures include them, so never add regions up."
)


def _plain(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", s).split()) + " "


REGION_ALIASES = {
    "01": ["piemonte"], "02": ["valle d aosta", "val d aosta"], "03": ["lombardia"],
    "04": ["trentino", "alto adige", "provincia autonoma di trento", "provincia autonoma di bolzano",
           "province autonome di trento e bolzano"],
    "05": ["veneto"], "06": ["friuli"], "07": ["liguria"], "08": ["emilia"], "09": ["toscana"], "10": ["umbria"],
    "11": ["marche"], "12": ["lazio"], "13": ["abruzzo"], "14": ["molise"], "15": ["campania"], "16": ["puglia"],
    "17": ["basilicata"], "18": ["calabria"], "19": ["sicilia", "siciliana"], "20": ["sardegna"],
}
PROVINCE_ALIASES = {  # province code → extra spellings found in the tables (old names, typos)
    "035": ["reggio emilia"], "280": ["reggio calabria", "reggioe clabria"], "040": ["forli"],
    "041": ["pesaro"], "021": ["bolzano", "bozen"], "007": ["aosta"], "108": ["monza"],
    "110": ["barletta", "bat"], "103": ["verbano"], "201": ["toino"], "032": ["ttrieste"],
    "090": ["olbia", "tempio", "gallura"], "091": ["ogliastra"],
    "111": ["carbonia", "iglesias", "medio campidano", "sulcis"],
}


@lru_cache(maxsize=1)
def _geography():
    bounds = load_interim("istat_confini")
    comuni = load_interim("_comuni")["comuni"]
    abbr = {s["fips"]: s["abbr"] for s in bounds["states"]}
    prov_names = {}
    for p in bounds["provinces"]:
        names = [_plain(p["name"].split("/")[0]).strip()] + PROVINCE_ALIASES.get(p["code"], [])
        prov_names[p["code"]] = (p["region"], names)
    by_prov, by_region = {}, {}
    for c in comuni:
        by_prov.setdefault(c["province"], []).append(c["geoid"])
        by_region.setdefault(c["region"], []).append(c["geoid"])
    return abbr, prov_names, by_prov, by_region


def _find(text: str, names: list[str]) -> bool:
    return any(f" {n} " in text or (len(n) >= 7 and n in text) for n in names)


def areas_of(e: dict) -> dict:
    """Where a declaration applies: {"regions": [fips], "provinces": [code], "statewide": [fips], "comuni": [geoid]}."""
    abbr, prov_names, by_prov, by_region = _geography()
    rt = _plain(e["region_text"])
    regions = [f for f, al in REGION_ALIASES.items() if _find(rt, al)]
    pt = _plain(e.get("province_text"))
    provs = [code for code, (reg, names) in prov_names.items() if reg in regions and _find(pt, names)]
    if "04" in regions:  # the autonomous provinces are named in the region column
        provs += [c for c, (reg, names) in prov_names.items() if reg == "04" and _find(rt, names) and c not in provs]
    whole = [f for f in regions if not any(prov_names[p][0] == f for p in provs)]
    com = sorted({g for p in provs for g in by_prov.get(p, [])} | {g for f in whole for g in by_region.get(f, [])})
    return {"regions": regions, "provinces": sorted(provs), "statewide": whole, "comuni": com}


def incident_type(e: dict) -> str:
    fam = e.get("file", "")
    text = _plain(e.get("event"))
    if fam.startswith("sismico"):
        return "earthquake"
    if fam.startswith("ambientale"):
        return "fire" if RX["fire"].search(text) else "other"
    if fam.startswith("non_gestiti"):
        return "other"
    for t in ("drought", "winter", "flood", "fire"):
        if RX[t].search(text):
            return t
    return "severe_storm"


def in_scope(e: dict) -> bool:
    return bool(e.get("declared")) and e["declared"] >= WINDOW_START and not NATIONWIDE.search(_plain(e["region_text"]))


def county_declarations(dpc: dict, counties: list[str]) -> dict[str, dict]:
    """geoid → {"total", <type id>: n, "last_date"} for every comune on the map (0 = none declared, a real zero).

    `dpc` is the dpc_emergenze interim (load_interim("dpc_emergenze")); needs the _comuni and istat_confini interims."""
    out = {g: {"total": 0, **{t: 0 for t in TYPE_IDS}, "last_date": None} for g in counties}
    for e in dpc["emergencies"]:
        if not in_scope(e):
            continue
        t = incident_type(e)
        for g in areas_of(e)["comuni"]:
            rec = out.get(g)
            if rec is None:
                continue
            rec["total"] += 1
            rec[t] += 1
            if rec["last_date"] is None or e["declared"] > rec["last_date"]:
                rec["last_date"] = e["declared"]
    return out


def _title(text: str, n: int = 140) -> str:
    text = re.sub(r"\s*\*?\(\d+\)", "", text).strip()
    text = re.sub(r"^dichiarazione dello stato di emergenza (in conseguenza (degli|dei|del|della|delle) |a seguito (degli|dei|del|della) |in relazione (alla|al) )?", "", text, flags=re.I)
    text = text[:1].upper() + text[1:]
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def build() -> None:
    world = load_interim("_world")
    payload = load_interim_payload("dpc_emergenze")
    dpc = payload["data"]
    abbr, _, _, _ = _geography()
    counties = world["counties"]

    per = county_declarations(dpc, counties)
    cols = ["geoid", "total", *TYPE_IDS, "last_date"]
    rows = [[g, *(per[g][c] for c in cols[1:])] for g in counties]

    events, skipped = [], Counter()
    for k, e in enumerate(dpc["emergencies"], 1):
        if not e.get("declared"):
            skipped["no readable date"] += 1
            continue
        if e["declared"] < WINDOW_START:
            skipped[f"declared before {WINDOW_START}"] += 1
            continue
        if NATIONWIDE.search(_plain(e["region_text"])):
            skipped["whole national territory"] += 1
            continue
        a = areas_of(e)
        if not a["regions"]:
            skipped["region not recognised"] += 1
            continue
        events.append((k, e, a, incident_type(e)))

    states = {abbr[f]: {"total": 0, "statewide": 0, "by_type": {t: 0 for t in TYPE_IDS}} for f in sorted(abbr)}
    noaa_states = {abbr[f]: {"count": {t: 0 for t in TYPE_IDS}, "cost_eur": {t: 0 for t in TYPE_IDS}} for f in sorted(abbr)}
    for k, e, a, t in events:
        for f in a["regions"]:
            s = states[abbr[f]]
            s["total"] += 1
            s["by_type"][t] += 1
            s["statewide"] += f in a["statewide"]
            noaa_states[abbr[f]]["count"][t] += 1
            if len(a["regions"]) == 1 and e.get("assigned_eur"):
                noaa_states[abbr[f]]["cost_eur"][t] += round(e["assigned_eur"])

    as_of = dpc["as_of"]
    cutoff = (date.fromisoformat(as_of) - timedelta(days=RECENT_DAYS)).isoformat()
    recent = []
    for k, e, a, t in events:
        if e["declared"] < cutoff:
            continue
        statewide = bool(a["statewide"]) and not a["provinces"]
        recent.append({"disaster": k, "type": t, "incident_type": e["family"], "title": _title(e["event"]),
                       "date": e["declared"], "state": abbr[a["regions"][0]], "states": [abbr[f] for f in a["regions"]],
                       "counties": [] if statewide else a["comuni"], "statewide": statewide, "areas": len(a["comuni"])})
    recent.sort(key=lambda r: (r["date"], r["disaster"]), reverse=True)

    y0, y1 = int(WINDOW_START[:4]), max(int(e["declared"][:4]) for _, e, _, _ in events)
    by_year = {y: [0, 0] for y in range(y0, y1 + 1)}
    for _, e, _, _ in events:
        b = by_year[int(e["declared"][:4])]
        b[0] += 1
        b[1] += round(e["assigned_eur"] or 0)

    def ev_row(k, e, a, t):
        return {"name": _title(e["event"], 110), "type": t, "begin": e["declared"],
                "regions": [abbr[f] for f in a["regions"]],
                "cost_eur": round(e["assigned_eur"]) if e.get("assigned_eur") else None,
                "reported_eur": round(e["reported_eur"]) if e.get("reported_eur") else None,
                "needs_eur": round(e["needs_eur"]) if e.get("needs_eur") else None,
                "deaths": None, "disaster": k}

    costliest = sorted((x for x in events if x[1].get("assigned_eur")), key=lambda x: -x[1]["assigned_eur"])[:TOP_COSTLIEST]
    noaa = {
        "years": [y0, y1], "final": False, "unit": "EUR, current (funds assigned by the declarations)",
        "rule": NOAA_RULE, "types": [{"id": t["id"], "name": t["name"]} for t in TYPES],
        "states": noaa_states,
        "national": {
            "events": len(events),
            "cost_eur": sum(round(e["assigned_eur"] or 0) for _, e, _, _ in events),
            "events_with_cost": sum(1 for _, e, _, _ in events if e.get("assigned_eur")),
            "reported_eur": sum(round(e["reported_eur"] or 0) for _, e, _, _ in events),
            "needs_eur": sum(round(e["needs_eur"] or 0) for _, e, _, _ in events),
            "deaths": None,
            "by_year": [{"year": y, "events": v[0], "cost_eur": v[1]} for y, v in by_year.items()],
            "costliest": [ev_row(*x) for x in costliest],
        },
    }

    write_web("disasters.json", {
        "version": 1,
        "vintage": {"fema": payload["vintage"], "noaa": f"{payload['vintage']}: importi assegnati in delibera"},
        "sources": ["dpc_emergenze"],
        "fema": {
            "window": [WINDOW_START, as_of], "as_of": as_of, "table_date": dpc.get("table_date"),
            "rule": FEMA_RULE.format(start=WINDOW_START),
            "types": TYPES,
            "counties": {"columns": cols, "rows": rows},
            "states": states,
            "recent_days": RECENT_DAYS,
            "recent": recent,
        },
        "noaa": noaa,
    })
    hit = sum(1 for r in rows if r[1])
    top = max(rows, key=lambda r: r[1])
    print(f"    {len(events)} states of emergency since {WINDOW_START} ({dict(Counter(t for *_, t in events))}); "
          f"left out: {dict(skipped)}")
    print(f"    {hit} of {len(rows)} comuni declared at least once (most: {top[0]} with {top[1]}); "
          f"{len(recent)} in the last {RECENT_DAYS} days; costliest: {costliest[0][1]['event'][:60]!r}")


# ---------------------------------------------------------------- check


def check(web_dir) -> list[tuple[str, str]]:
    web_dir = Path(web_dir)
    path = web_dir / "disasters.json"
    if not path.exists():
        return [("NOTE", "disasters.json not built (optional; run: python -m pipeline build disasters --deps)")]
    out = []
    fail = lambda m: out.append(("FAIL", f"disasters.json: {m}"))
    doc = json.loads(path.read_text(encoding="utf-8"))
    for k in ("version", "vintage", "sources", "fema", "noaa"):
        if k not in doc:
            fail(f"missing key {k!r}")
    if any(lv == "FAIL" for lv, _ in out):
        return out
    fema, noaa = doc["fema"], doc["noaa"]
    try:
        world = json.loads((web_dir / "world.json").read_text(encoding="utf-8"))
        geoids = [c.get("geoid") if isinstance(c, dict) else c for c in world.get("counties") or []] or None
    except (OSError, ValueError):
        geoids = None
    cols = fema.get("counties", {}).get("columns")
    rows = fema.get("counties", {}).get("rows")
    type_ids = [t.get("id") for t in fema.get("types", [])]
    if cols != ["geoid", "total", *type_ids, "last_date"]:
        fail(f"fema.counties.columns {cols} do not match the types")
    elif not isinstance(rows, list):
        fail("fema.counties.rows missing")
    else:
        if isinstance(geoids, list) and [r[0] for r in rows] != geoids:
            fail("fema.counties rows are not in world.json counties order")
        bad = [r[0] for r in rows if len(r) != len(cols) or not all(isinstance(v, int) and v >= 0 for v in r[1:-1])
               or sum(r[2:-1]) != r[1] or (r[-1] is not None and not isinstance(r[-1], str))]
        if bad:
            fail(f"{len(bad)} comune rows malformed or with types not summing to total (e.g. {bad[:3]})")
        else:
            hit = sum(1 for r in rows if r[1])
            out.append(("PASS", f"fema (DPC): {len(rows)} comuni, {hit} with at least one declaration, window "
                                f"{fema.get('window')}, {len(fema.get('recent', []))} recent declarations"))
    for st, v in (fema.get("states") or {}).items():
        if sum(v.get("by_type", {}).values()) != v.get("total"):
            fail(f"fema.states.{st}: by_type does not sum to total")
            break
    recent = fema.get("recent", [])
    if [r.get("date") for r in recent] != sorted((r.get("date") for r in recent), reverse=True):
        fail("fema.recent is not newest first")
    nat = noaa.get("national", {})
    if not noaa.get("states") or not nat.get("by_year"):
        fail("noaa.states or noaa.national.by_year missing")
    elif sum(y["events"] for y in nat["by_year"]) != nat.get("events"):
        fail("noaa.national.by_year events do not sum to national.events")
    else:
        out.append(("PASS", f"noaa (DPC funds): {len(noaa['states'])} regions, {nat['events']} emergencies "
                            f"{noaa.get('years')}, €{nat['cost_eur'] / 1e9:.2f}bn assigned"))
    size = path.stat().st_size
    out.append(("PASS" if size < 600_000 else "NOTE", f"disasters.json is {size / 1e3:.0f} kB (lazy-loaded)"))
    return out
