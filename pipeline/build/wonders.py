"""Wonders: national parks, the most-visited state cultural sites, research universities and a few World Heritage
landmarks, each picked by a published rule (the Italian counterparts of the US rules; ids kept so the icons work).

* national_park: Italy's national parks with the largest land area inside their OSM boundary (no official visitor
  counts exist for Italian parks, so they are ranked by size).
* park_unit: the most-visited state museums, monuments and archaeological areas (MiC, Tavola 7), at most a few
  per local labour system.
* research_university: the universities with the most EU research grants (CORDIS, Horizon 2020 + Horizon Europe),
  at most two per local labour system, with USTAT enrolment.
* landmark: a short hand-picked list of UNESCO World Heritage sites, marked curated.

Writes web/data/wonders.json (loaded eagerly; a few tens of kB).
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from ..core.geo import Shape
from ..core.store import load_interim, load_interim_payload, write_web
from .hexutil import polygon_anchor
from .luoghi import Locator
from .siti import cell_checker, covered_cells, is_num, land_area_km2, plain, refine

REQUIRES = ["_world", "_comuni", "istat_confini", "osm_parchi", "mic_visitatori", "ustat_atenei", "cordis",
            "unesco_whc", "cities.json"]
PRODUCES = ["wonders.json"]

N_PARKS, N_UNITS, UNITS_PER_SLL, N_UNIVERSITIES, PER_SLL = 15, 8, 3, 20, 2
COASTAL_SEA_SHARE = 0.3
PARK_KINDS = ["natural", "recreation", "coastal", "monument"]

# Curated World Heritage landmarks (UNESCO id, display name): one per region, none in a region capital's labour
# system already holding a most-visited state site (Rome, Florence, Naples area), spread across themes.
LANDMARKS = [  # (UNESCO id, official Italian name, short name for map labels)
    ("394", "Venezia e la sua Laguna", "Venezia e la sua Laguna"),
    ("395", "Piazza del Duomo a Pisa", "Piazza dei Miracoli"),
    ("wd:Q18068", "Duomo di Milano", "Duomo di Milano"),
    ("670", "I Sassi e il parco delle chiese rupestri di Matera", "Sassi di Matera"),
    ("787", "I Trulli di Alberobello", "Trulli di Alberobello"),
    ("831", "Area archeologica di Agrigento", "Valle dei Templi"),
    ("833", "Su Nuraxi di Barumini", "Su Nuraxi di Barumini"),
    ("788", "Monumenti paleocristiani di Ravenna", "Ravenna paleocristiana"),
    ("830", "Costiera Amalfitana", "Costiera Amalfitana"),
    ("990", "Assisi, la Basilica di San Francesco e altri siti francescani", "Basilica di San Francesco"),
    ("828", "Centro storico di Urbino", "Centro storico di Urbino"),
    ("825", "Zona archeologica e Basilica patriarcale di Aquileia", "Aquileia"),
]
# Landmarks that are not World Heritage sites on their own: the symbol of a city people expect to see. Position from
# Wikidata (coordinate location, P625), read 27/11/2026; the year is when the building was consecrated or completed.
WIKIDATA_LANDMARKS = {
    "Q18068": {"lon": 9.190578, "lat": 45.463968, "year": 1965, "category": "Cultural",
               "note": "Cattedrale gotica, iniziata nel 1386 e completata nel 1965 (ultime porte della facciata)"},
}

# Table names that the name-and-comune join to the 'Luoghi della cultura' places gets wrong or misses, joined by
# hand (table name prefix → LOD place id, the last part of its URI).
LOD_BY_HAND = {
    "Anfiteatro Flavio (Colosseo)": "20734",
    "Vittoriano e Palazzo Venezia": "101538",
    "Uffizi (Galleria delle Statue": "20403",
    "Pompei": "20116",
    "Parco di Capodimonte": "20281",
    "Museo delle Antichità Egizie": "102757",
    "Giardino di Boboli": "20387",
    "Galleria dell'Accademia di Firenze": "20401",
    "Castel Sant'Angelo": "20246",
    "Parco del Castello di Miramare": "113638",
}

SHORT_SITE = {"Anfiteatro Flavio": "Colosseo", "Pantheon e Basilica di Santa Maria ad Martyres": "Pantheon",
              "Vittoriano e Palazzo Venezia": "Vittoriano", "Museo delle Antichità Egizie": "Museo Egizio",
              "Galleria dell'Accademia di Firenze": "Accademia", "Parco di Capodimonte": "Capodimonte"}
SHORT_UNI = {
    "01502": "Politecnico di Milano", "03701": "Bologna", "02801": "Padova", "00102": "Politecnico di Torino",
    "05801": "Sapienza", "01501": "Statale di Milano", "05001": "Pisa", "00101": "Torino", "02201": "Trento",
    "02701": "Ca' Foscari", "06301": "Federico II", "01503": "Bocconi", "04801": "Firenze", "05003": "Sant'Anna",
    "05802": "Tor Vergata", "01001": "Genova", "01801": "Pavia", "01509": "Milano-Bicocca", "02301": "Verona",
    "03601": "Modena e Reggio Emilia", "01504": "Cattolica", "04201": "Politecnica delle Marche", "03401": "Parma",
}
UNI_STOP = {"universita", "universitas", "degli", "studi", "di", "del", "della", "dell", "delle", "dei", "de", "e", "la",
            "il", "l", "lo", "of", "university", "studiorum", "alma", "mater", "s", "in", "libera", "statale",
            "telematica", "universitas"}


def _rules(mic_year: int, ustat_year: str, n_landmarks: int, parks_listed: int) -> list[dict]:
    return [
        {"id": "national_park", "kind": "natural", "kinds": PARK_KINDS, "year": None,
         "text": f"The {N_PARKS} largest of Italy's {parks_listed} national parks (the Ministry of the Environment's "
                 "list), by the land area inside their OpenStreetMap boundary, estimated on a 1 km grid against the "
                 "ISTAT comune outlines. Italian national parks publish no official visitor counts, so unlike the "
                 "US edition they are ranked by size, not visits. A park whose boundary is more than "
                 f"{COASTAL_SEA_SHARE:.0%} sea is drawn as coastal. OSM boundaries are not the official perimeters "
                 "(the ministry's EUAP map service was down)."},
        {"id": "park_unit", "kind": "natural", "kinds": PARK_KINDS, "year": mic_year,
         "text": f"The {N_UNITS} state museums, monuments and archaeological areas with the most visitors in "
                 f"{mic_year} (Ministry of Culture, Tavola 7: paying plus free visitors), at most {UNITS_PER_SLL} per "
                 "local labour system. Only state sites are counted: the Vatican Museums and civic or private "
                 "museums are not in the table. A site listed twice (free and ticketed entry, e.g. the Vittoriano) "
                 "is one wonder ranked by its larger count, never by their sum. Positions from the Ministry's "
                 "'Luoghi della cultura' linked data."},
        {"id": "research_university", "kind": "university", "year": None,
         "text": f"The {N_UNIVERSITIES} Italian universities with the most EU research grants: the EU contribution "
                 "to their Horizon 2020 (2014-2020) and Horizon Europe (2021 onwards) projects in CORDIS, at most "
                 f"{PER_SLL} per local labour system. Italy publishes no per-university research spending like NSF "
                 "HERD, so this counts EU grants only (not national funds or the university's own budget). "
                 "Telematic (online) universities are left out. Enrolment is USTAT's count of students enrolled in "
                 f"{ustat_year}; each university is placed in the comune where most of its students are enrolled."},
        {"id": "landmark", "kind": "landmark", "curated": True,
         "text": f"Hand-picked by this project, not ranked by any data: {n_landmarks} widely recognised monuments, "
                 "all UNESCO World Heritage sites except the Duomo di Milano (position from Wikidata), at most one per region, spread across themes (cities, art, faith, prehistory, "
                 "rural architecture, coast). Listed alphabetically; each is placed at its component point nearest "
                 "the middle of its Italian components. No landmark repeats a site that another rule already "
                 "picked (Rome, Florence and Pompeii are there as state sites)."},
    ]


# ------------------------------------------------------------------ helpers


def _place_xy(loc: Locator, x: float, y: float, rings: int = 2):
    cell = loc.land_cell(x, y, rings)
    if cell < 0:
        return None
    at = loc.at_cell(cell, x, y)
    if loc.grid.cell_at(x, y) != cell:  # snapped from the sea: sit on the cell centre
        cx, cy = loc.grid.center(*loc.grid.col_row(cell))
        at["x"], at["y"] = round(cx, 1), round(cy, 1)
    return refine(loc, at, x, y)


def _place_ll(loc: Locator, lon, lat):
    x, y = loc.proj(lon, lat)
    return _place_xy(loc, x, y)


def _short_park(name: str) -> str:
    n = name.split(" - ")[0]
    for pre in ("Parco Nazionale dell'", "Parco Nazionale della ", "Parco Nazionale delle ", "Parco Nazionale dello ",
                "Parco Nazionale del ", "Parco Nazionale dei ", "Parco Nazionale degli ", "Parco Nazionale di ",
                "Parco Nazionale d'", "Parco Nazionale ", "Parco nazionale del ", "Parco nazionale "):
        if n.lower().startswith(pre.lower()):
            return n[len(pre):]
    return n


# ------------------------------------------------------------------ rules


def parks(loc: Locator, osm: dict):
    cand = []
    for p in osm["parks"]:
        shape = Shape([[loc.proj(lon, lat) for lon, lat in r] for r in p["rings"]])
        land, total = land_area_km2(shape, loc.proj)
        cand.append((land, total, p, shape))
    cand.sort(key=lambda t: -t[0])
    out = []
    for land, total, p, shape in cand:
        cells = covered_cells(loc.grid, loc.owner, [shape]) or None
        if cells:
            mx = sum(loc.grid.center(*loc.grid.col_row(c))[0] for c in cells) / len(cells)
            my = sum(loc.grid.center(*loc.grid.col_row(c))[1] for c in cells) / len(cells)
            x, y = min((loc.grid.center(*loc.grid.col_row(c)) for c in cells), key=lambda q: math.dist(q, (mx, my)))
        else:
            x, y = polygon_anchor(shape.rings, shape)
        pos = _place_xy(loc, x, y)
        if not pos:
            continue
        sea = 1 - land / total if total else 0
        out.append({"id": f"parco-{plain(p['key']).replace(' ', '-')}", "name": p["name"].split(" - ")[0],
                    "short": _short_park(p["name"]), "kind": "coastal" if sea > COASTAL_SEA_SHARE else "natural",
                    "rule": "national_park", "rank": len(out) + 1,
                    "metrics": {"visits": None, "year": None, "area_km2": round(land, 1),
                                "area_total_km2": round(total, 1), "unit_type": "Parco nazionale",
                                "osm": p["osm"], "wikidata": p.get("wikidata")},
                    **pos, "cells": cells, "curated": False})
        if len(out) == N_PARKS:
            break
    return out


def _tokens(s: str) -> set:
    return {t for t in plain(s).split() if len(t) > 2 and t not in {"del", "della", "delle", "dei", "degli", "con", "nazionale"}}


def _lod_index(loc: Locator, places: list[dict]):
    names = {c["geoid"]: c["name"] for c in load_interim("_comuni")["comuni"]}
    by_comune = {}
    for p in places:
        at = loc.place(p["lon"], p["lat"], rings=1)
        if at and at["county"]:
            by_comune.setdefault(plain(names.get(at["county"], "")), []).append(p)
    return by_comune


def _match_site(site: dict, by_comune: dict, places_by_id: dict):
    for prefix, pid in LOD_BY_HAND.items():
        if site["name"].startswith(prefix):
            return places_by_id.get(pid), "by hand"
    cands = by_comune.get(plain(site["comune"]), [])
    tk = _tokens(site["name"].split("(")[0])
    best, score = None, 0.0
    for p in cands:
        pk = _tokens(p["name"])
        if not tk or not pk:
            continue
        s = len(tk & pk) / len(tk | pk)
        if s > score:
            best, score = p, s
    return (best, f"name {score:.2f}") if score >= 0.34 else (None, None)


def park_units(loc: Locator, mic: dict, year: int):
    # One site listed twice (free and ticketed entry) is one wonder, ranked by its larger row.
    merged = {}
    for s in mic["sites"]:
        if not s["visitors"]:
            continue
        key = (plain(s["comune"]), plain(s["name"].split(" - ingresso")[0]))
        if key not in merged or s["visitors"] > merged[key]["visitors"]:
            merged[key] = dict(s, _rows=(merged.get(key, {}).get("_rows", 0) + 1))
        else:
            merged[key]["_rows"] += 1
    sites = sorted(merged.values(), key=lambda s: -s["visitors"])
    by_comune = _lod_index(loc, mic["places"])
    by_id = {p["uri"].rsplit("/", 1)[-1]: p for p in mic["places"]}
    out, per_sll, skipped, unmatched = [], Counter(), [], []
    for s in sites:
        p, how = _match_site(s, by_comune, by_id)
        if p is None:
            unmatched.append(s["name"][:50])
            continue
        pos = _place_ll(loc, p["lon"], p["lat"])
        if not pos:
            unmatched.append(s["name"][:50])
            continue
        if pos["cbsa"] and per_sll[pos["cbsa"]] >= UNITS_PER_SLL:
            skipped.append(s["name"][:40])
            continue
        per_sll[pos["cbsa"]] += 1
        name = s["name"].split(" - ingresso")[0]
        short = name.split(" (")[0]
        n = plain(name)
        unit = ("State archaeological area" if any(w in n for w in ("archeolog", "scavi", "anfiteatro", "pompei"))
                else "State museum" if any(w in n for w in ("museo", "galleria", "gallerie", "pinacoteca", "antichita"))
                else "State monument")
        m = {"visits": int(s["visitors"]), "year": year, "area_km2": None, "unit_type": unit,
             "paying": int(s["paying"]) if s["paying"] is not None else None,
             "free": int(s["free"]) if s["free"] is not None else None, "entry": s["entry"],
             "listed_as": s["name"], "lod": p["uri"], "lod_match": how}
        if s["_rows"] > 1:
            m["note"] = "Listed twice in the table (free and ticketed entry): the larger count, never their sum."
        out.append({"id": f"mic-{plain(short).replace(' ', '-')[:40]}", "name": name, "short":
                    SHORT_SITE.get(short, short), "kind": "monument", "rule": "park_unit",
                    "rank": len(out) + 1, "metrics": m, **pos, "cells": None, "curated": False})
        if len(out) == N_UNITS:
            break
    return out, skipped, unmatched


def _uni_tokens(s: str) -> frozenset:
    return frozenset(t for t in plain(s).replace("'", " ").split() if t not in UNI_STOP and len(t) > 1)


def universities(loc: Locator, ustat: dict, cordis: dict):
    # CORDIS names are matched against the whole MUR register (schools for advanced studies and telematic
    # universities included), so that e.g. SISSA's grants are not credited to the University of Trieste; only
    # universities with enrolled students and not telematic can then be picked.
    unis = {c: u for c, u in ustat["universities"].items() if "telematic" not in plain(u.get("type"))}
    register = ustat.get("register") or ustat["universities"]
    toks = {c: _uni_tokens(u["name"] or "") for c, u in register.items()}
    grants, matched_as = Counter(), {}
    for o in cordis["organisations"]:
        ot = _uni_tokens(o["name"])
        exact = [c for c, t in toks.items() if t and t == ot]
        sub = [c for c, t in toks.items() if t and t < ot]
        sup = [c for c, t in toks.items() if len(ot) >= 2 and ot < t]  # register name adds a seat ("- Ancona")
        pick = exact or sorted(sub, key=lambda c: -len(toks[c]))[:1] or (sup if len(sup) == 1 else [])
        if len(exact) > 1 or not pick:
            continue
        c = pick[0]
        if c not in unis:
            continue
        grants[c] += o["eu_contribution_eur"]
        matched_as.setdefault(c, []).append(o["name"])
    comuni = {c["geoid"]: c for c in load_interim("_comuni")["comuni"]}
    out, per_sll, skipped = [], Counter(), []
    for code, eur in grants.most_common():
        u = unis[code]
        com = comuni.get(u.get("main_comune") or "")
        if not com:
            continue
        pos = _place_xy(loc, com["x"], com["y"])
        if not pos:
            continue
        pos.update(county=com["geoid"], cbsa=com["sll"], state=com["state"])
        if pos["cbsa"] and per_sll[pos["cbsa"]] >= PER_SLL:
            skipped.append(SHORT_UNI.get(code, u["name"]))
            continue
        per_sll[pos["cbsa"]] += 1
        out.append({"id": f"univ-{code}", "name": u["name"], "short": SHORT_UNI.get(code) or u["short"] or u["name"],
                    "kind": "university", "rule": "research_university", "rank": len(out) + 1,
                    "metrics": {"rd_usd": None, "federal_usd": None, "eu_grants_eur": int(eur),
                                "grants_scope": "EU contribution, Horizon 2020 + Horizon Europe (CORDIS)",
                                "year": None, "enrollment": u["enrollment"], "enrollment_year": ustat["enrollment_year"],
                                "r1": None, "med_school": None, "state_run": u.get("state_run"),
                                "cordis_names": sorted(set(matched_as[code]))},
                    **pos, "cells": None, "curated": False})
        if len(out) == N_UNIVERSITIES:
            break
    return out, skipped


def landmarks(loc: Locator, whc: dict, taken_cells: set):
    picked, missing = [], []
    for sid, name, short in LANDMARKS:
        if sid.startswith("wd:"):
            q = sid[3:]
            d = WIKIDATA_LANDMARKS[q]
            pos = _place_ll(loc, d["lon"], d["lat"])
            if not pos or pos["cell"] in taken_cells:
                missing.append(name)
                continue
            picked.append({"id": f"wd-{q}", "name": name, "short": short, "kind": "landmark", "rule": "landmark",
                           "rank": None, "metrics": {"designated": d["year"], "wikidata": q, "category": d["category"],
                                                     "note": d["note"]},
                           **pos, "cells": None, "curated": True, "listed_as": name})
            continue
        s = whc["sites"].get(sid)
        if not s or not s["points"]:
            missing.append(name)
            continue
        mx = sum(p[0] for p in s["points"]) / len(s["points"])
        my = sum(p[1] for p in s["points"]) / len(s["points"])
        lon, lat = min(s["points"], key=lambda p: math.dist(p, (mx, my)))
        pos = _place_ll(loc, lon, lat)
        if not pos or pos["cell"] in taken_cells:
            missing.append(name)
            continue
        picked.append({"id": f"whc-{sid}", "name": name, "short": short, "kind": "landmark",
                       "rule": "landmark", "rank": None,
                       "metrics": {"designated": s["inscribed"], "whc_ref": sid, "category": s["category"],
                                   "components_in_italy": len(s["points"]), "transnational": s["transnational"]},
                       **pos, "cells": None, "curated": True, "listed_as": s["name"]})
    picked.sort(key=lambda w: w["name"])
    for k, w in enumerate(picked, 1):
        w["rank"] = k
    return picked, missing


def build() -> None:
    loc = Locator()
    osm_p, mic_p, ustat_p, cordis_p, whc_p = (load_interim_payload(n) for n in
                                              ("osm_parchi", "mic_visitatori", "ustat_atenei", "cordis", "unesco_whc"))
    mic = mic_p["data"]
    w = parks(loc, osm_p["data"])
    units, skipped_units, unmatched = park_units(loc, mic, mic["year"])
    w += units
    unis, skipped_unis = universities(loc, ustat_p["data"], cordis_p["data"])
    w += unis
    lm, missing = landmarks(loc, whc_p["data"], {x["cell"] for x in units})
    w += lm
    doc = {
        "version": 1,
        "vintage": {"parks": None, "boundaries": osm_p.get("vintage"), "sites": mic_p.get("vintage"),
                    "universities": f"{cordis_p.get('vintage')}; {ustat_p.get('vintage')}",
                    "landmarks": whc_p.get("vintage")},
        "sources": ["osm_parchi", "mic_visitatori", "ustat_atenei", "cordis", "unesco_whc"],
        "rules": _rules(mic["year"], ustat_p["data"]["year"], len(lm), osm_p["data"].get("listed") or len(osm_p["data"]["parks"])),
        "national": {"park_visits": None, "park_visits_year": None, "r1_universities": None,
                     "national_parks": osm_p["data"].get("listed"),
                     "state_site_visitors": int(mic["total_visitors"]), "state_site_visitors_year": mic["year"],
                     "universities": sum(1 for u in ustat_p["data"]["universities"].values()
                                         if "telematic" not in plain(u.get("type"))),
                     "students": sum(u["enrollment"] for u in ustat_p["data"]["universities"].values()),
                     "students_year": ustat_p["data"]["year"]},
        "wonders": w,
    }
    write_web("wonders.json", doc)
    kinds = Counter(x["rule"] for x in w)
    print(f"    {len(w)} wonders: {dict(kinds)}")
    print(f"    state sites skipped by the per-SLL cap: {skipped_units}; not joined to a LOD place: {unmatched[:8]}")
    print(f"    universities skipped by the per-SLL cap: {skipped_unis}"
          + (f"; landmarks not placed: {missing}" if missing else ""))


# --- check --------------------------------------------------------------------------------

KINDS = {"natural", "recreation", "coastal", "monument", "university", "landmark"}


def check(web_dir) -> list[tuple[str, str]]:
    path = Path(web_dir) / "wonders.json"
    if not path.exists():
        return [("NOTE", "wonders.json not built (optional)")]
    d = json.loads(path.read_text(encoding="utf-8"))
    cell_ok, counties, city_ids = cell_checker(web_dir)
    bad = []
    if d.get("version") != 1:
        bad.append("version must be 1")
    if not isinstance(d.get("sources"), list) or not d.get("sources"):
        bad.append("sources must be a non-empty list")
    rules = {r.get("id"): r for r in d.get("rules") or []}
    if not rules or not all(isinstance(r.get("text"), str) and r.get("kind") in KINDS
                            and set(r.get("kinds") or [r.get("kind")]) <= KINDS for r in rules.values()):
        bad.append("rules must each have an id, a kind (and optional kinds) and text")
    ids, ranks = set(), Counter()
    for x in d.get("wonders") or []:
        tag = f"wonder {x.get('id')!r}"
        if not isinstance(x.get("id"), str) or x["id"] in ids:
            bad.append(f"{tag}: missing or duplicate id")
        ids.add(x.get("id"))
        r = rules.get(x.get("rule"))
        if r is None or x.get("kind") not in (r.get("kinds") or [r.get("kind")]):
            bad.append(f"{tag}: unknown rule or kind not allowed by its rule")
        if not isinstance(x.get("rank"), int) or x["rank"] < 1:
            bad.append(f"{tag}: rank must be an int >= 1")
        ranks[(x.get("rule"), x.get("rank"))] += 1
        if not isinstance(x.get("name"), str) or not isinstance(x.get("short"), str):
            bad.append(f"{tag}: name/short missing")
        if not cell_ok(x.get("cell")) or not is_num(x.get("x")) or not is_num(x.get("y")):
            bad.append(f"{tag}: bad cell/x/y")
        if x.get("cells") is not None and (not x["cells"] or not all(cell_ok(c) for c in x["cells"])):
            bad.append(f"{tag}: cells must be null or a non-empty list of land cells")
        if x.get("county") is not None and counties and x["county"] not in counties:
            bad.append(f"{tag}: county not in world.json")
        if x.get("cbsa") is not None and city_ids and x["cbsa"] not in city_ids:
            bad.append(f"{tag}: cbsa not in cities.json")
        if x.get("curated") != bool(rules.get(x.get("rule"), {}).get("curated")):
            bad.append(f"{tag}: curated must match its rule")
        m = x.get("metrics") or {}
        for k in ("visits", "rd_usd", "federal_usd", "enrollment", "eu_grants_eur", "area_km2"):
            if m.get(k) is not None and not (is_num(m[k]) and m[k] > 0):
                bad.append(f"{tag}: metrics.{k} must be > 0 or null")
    dup = [k for k, v in ranks.items() if v > 1]
    if dup:
        bad.append(f"duplicate ranks within a rule: {dup[:3]}")
    out = [("FAIL", f"wonders.json: {m}") for m in bad[:12]]
    size = path.stat().st_size
    out.append(("WARN" if size > 300_000 else "PASS", f"wonders.json {size / 1e3:.0f} kB (eager budget ~300 kB)"))
    n = len(d.get("wonders") or [])
    by_rule = Counter(x.get("rule") for x in d.get("wonders") or [])
    if not bad:
        out.append(("PASS", f"wonders.json: {n} wonders ({', '.join(f'{v} {k}' for k, v in by_rule.items())})"))
    if not 30 <= n <= 60:
        out.append(("WARN", f"wonders.json: {n} wonders (expected about 30-60)"))
    return out
