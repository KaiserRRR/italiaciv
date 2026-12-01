"""Military layer: military land from OpenStreetMap as forts, the largest boundaries as restricted ground, defence
spending for the nation, and an Encampment rule for cities. Writes web/data/military.json (loaded eagerly).

* Installations: OSM objects tagged landuse=military or military=barracks/base/airfield/naval_base/range/
  training_area/danger_area, without disused or historic sites and without police, fire-brigade or other civil
  sites that OSM files as military. The force (component) comes from the OSM tags and name (rules.components).
  Italy publishes no register of military sites and no headcount per site, so the tier comes from land area.
* Ranges: the largest boundaries, drawn as restricted ground.
* States (regions): no open data on military personnel or defence spending by region: null.
* Cities: an Encampment where the local labour system holds sizeable military land (rules.encampment).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..core.geo import Shape
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .hexutil import polygon_anchor
from .luoghi import Locator
from .siti import cell_checker, covered_cells, is_num, land_area_km2, plain, refine

REQUIRES = ["_world", "_comuni", "istat_confini", "osm_militare", "eurostat_cofog_defence", "cities.json"]
PRODUCES = ["military.json"]

COMPONENTS = [
    {"id": "army", "name": "Esercito", "codes": ["esercito", "reggimento", "brigata", "alpini", "bersaglieri",
                                                               "artiglieria", "genio", "cavalleria", "military_service=army"]},
    {"id": "navy", "name": "Marina militare e Guardia costiera", "codes": ["marina", "navale", "arsenale", "capitaneria",
                                                                                 "guardia costiera", "military=naval_base"]},
    {"id": "air_force", "name": "Aeronautica militare", "codes": ["aeronautica", "aeroporto", "stormo", "base aerea",
                                                                            "military=airfield", "aeroway"]},
    {"id": "carabinieri", "name": "Arma dei Carabinieri", "codes": ["carabinieri", "military_service=gendarmerie"]},
    {"id": "allied", "name": "Forze USA e NATO", "codes": ["united states", "us army", "us navy", "usaf", "nato", "camp darby",
                                                              "caserma ederle", "caserma del din"]},
    {"id": "other", "name": "Altro o non indicato", "codes": []},
]
COMPONENT_IDS = [c["id"] for c in COMPONENTS]
SHORT = {"army": "ei", "navy": "mm", "air_force": "am", "carabinieri": "cc", "allied": "nato", "other": "mil"}
ARMED = {"army", "navy", "air_force", "allied"}  # the forces whose sites can be 'major' and make an Encampment
NAVAL = {"navy"}
TIERS = ["major", "base", "site"]
STATUSES = ["act"]

MAJOR_KM2 = 10.0
BASE_KM2 = 0.25
CELLS_KM2 = 10.0
LAND_SHARE_MIN = 0.1  # boundaries that are mostly sea (offshore firing areas) are left out
RANGES_N, RANGE_MIN_KM2 = 30, 5.0

RX = {
    "allied": re.compile(r"united states|\bu\.? ?s\.? (army|navy|air force)|\busaf\b|\busn\b|\bnato\b|camp darby|"
                         r"caserma ederle|caserma del din|naval (support|air|radio)|air base|sigonella nas"),
    "carabinieri": re.compile(r"carabinier|gendarmerie"),
    "other_gdf": re.compile(r"guardia di finanza|finanza"),
    "navy": re.compile(r"marina|navale|naval|arsenale|capitaneria|guardia costiera|coast_guard|\bmari[a-z]{3,}|navy"),
    "air_force": re.compile(r"aeronautica|aeroporto|\bstormo\b|aerobase|base aerea|air_force|airfield|aerodrome|radar"),
    "army": re.compile(r"esercito|reggiment|brigata|alpin[io]|bersaglier|artiglier|cavalleria|paracadutist|\bgenio\b|"
                       r"lancieri|fanteria|granatieri|lagunari|\barmy\b|\bcarri\b|trasmissioni"),
}
NOT_MILITARY = re.compile(r"polizia|vigili del fuoco|protezione civile|dogana|questura|penitenziari|carcer|museo|musei|"
                          r"aeroclub|enav|telespazio|food programme|corpo forestale|forestale dello stato|tribunale|bunker")
NOT_MILITARY_NAME = re.compile(r"^vv f\b|^vvf\b")  # fire brigade
DISUSED = re.compile(r"^ex\b|\bex[ -]|in disuso|dismess|abbandonat|^14-18$|\b1[45] 18$|\b191[4-8]\b|\btrince[ae]\b|"
                     r"linea cadorna|grande guerra")  # remains of the First World War
EXCLUDED_KINDS = {"bunker", "obstacle_course", "checkpoint", "exclusion_zone", "police", "trench"}
EXCLUDED_TAGS = {"man_made": {"lighthouse"}, "amenity": {"fire_station", "prison"}, "tourism": {"museum", "attraction"}}
LIFECYCLE = ("disused:", "abandoned:", "historic:", "was:")

# Flagship installations on small land, widely known as among the main bases (fleet bases, the main US bases):
# editorial, like the wonder landmarks, because no headcount per base is published. (exact OSM name, component)
FLAGSHIPS = [  # (exact OSM name, component, region)
    ("Arsenale Militare Marittimo", "navy", "LIG"),  # La Spezia
    ("Arsenale Militare Marittimo", "navy", "PUG"),  # Taranto
    ("Base Navale Mar Grande", "navy", "PUG"),
    ("Marina Militare - Arsenale Militare Marittimo di Augusta", "navy", "SIC"),
    ("Base aerea di Sigonella", "air_force", "SIC"),
    ("Aeroporto Militare Mario De Bernardi", "air_force", "LAZ"),  # Pratica di Mare
    ("Aviano Air Base - Area F", "allied", "FVG"),
    ("Caserma Ederle", "allied", "VEN"),
    ("Naval Support Activity Naples", "allied", "CAM"),
]

COMPONENT_RULE = (
    "The force using a site is read from its OpenStreetMap tags (name, operator, military_service, military) in this "
    "order: US and NATO forces (operator or name naming the United States, US forces or NATO, plus the US bases "
    "known by name: Camp Darby, Caserma Ederle, Caserma Del Din, Sigonella NAS; firing ranges labelled NATO in OSM, "
    "such as Teulada and Capo Frasca, are Italian ranges NATO trains on and are not counted as allied); Carabinieri (name or operator, or "
    "military_service=gendarmerie); Guardia di Finanza (filed as 'other'); Navy (Marina, naval base, arsenale, "
    "Capitaneria di porto / Guardia costiera, Mari- commands); Air Force (Aeronautica, aeroporto, stormo, "
    "military=airfield, radar); Army (Esercito, reggimento, brigata, alpini, bersaglieri, artiglieria, genio, …). "
    "Anything else, including barracks whose force OSM does not state and joint ('interforze') ranges, is 'other'. "
    "A site whose name says it is joint ('interforze') is flagged joint.")
TIER_RULE = (
    f"No per-site headcount is published in Italy, so size comes from land area: 'major' = an Army, Navy, Air Force "
    f"or US/NATO site with at least {MAJOR_KM2:.0f} km² of military land inside its OSM boundary, or one of "
    f"{len(FLAGSHIPS)} flagship bases on small land picked by this project (fleet arsenals, the main US bases; "
    f"flagged curated); 'base' = any other site of at least {BASE_KM2:g} km² (Carabinieri and other sites are never "
    f"'major'); 'site' = everything else, including points with no boundary. Land area is the boundary's area "
    f"(boundaries of 20 km² or more are measured on a 1 km grid against the ISTAT comune outlines, so firing areas "
    f"at sea do not count; a boundary less than {LAND_SHARE_MIN:.0%} land is left out). An OSM object whose point "
    f"lies inside a larger site's boundary, a parcel under {BASE_KM2:g} km² sharing a hex and force with a larger "
    "site, and a second object with the same name within 20 km are folded into it and listed as its parts (areas "
    "are added only for parcels outside the larger boundary).")


def range_rule(n: int) -> str:
    """In Italian (the count changes with the data, so it cannot go through the translation table)."""
    return (f"I {n} perimetri militari più estesi (per superficie a terra, almeno {RANGE_MIN_KM2:.0f} km²), disegnati "
            "come terreno vincolato. Le loro celle sono gli esagoni il cui centro cade dentro il perimetro; un perimetro "
            "che non copre alcun centro di esagono è mostrato sull'unico esagono che contiene il suo punto. Un esagono "
            "misura circa 65 km², quindi i perimetri piccoli sono disegnati più grandi di quanto siano.")


INSTALLATION_RULE = (
    "OpenStreetMap objects in Italy tagged landuse=military or military=barracks, base, airfield, naval_base, range, "
    "training_area or danger_area (and military points tagged barracks, base, airfield or naval_base). Left out: "
    "objects tagged disused, abandoned, ruins, historic or memorial, or named 'ex …' or 'in disuso'; remains of the "
    "First World War (trenches, the Linea Cadorna, names dated 1914-1918); bunkers and obstacle courses; lighthouses; "
    "and civil sites that OSM files as military (police, fire brigade, civil protection, customs, prisons, museums, "
    "flying clubs). Unnamed objects are kept only from the 'base' size up. Carabinieri local stations are police "
    "posts: below the 'base' size only Carabinieri regiments, battalions, schools, commands, groups and units are "
    "kept. Each site is placed at its point, on "
    "the nearest Italian land hex, in the comune whose outline holds the point.")
CITY_RULE = (
    "Italy publishes no count of armed-forces members by place of residence or of work, so the US test on resident "
    "troops cannot be applied. A local labour system gets an Encampment when an Army, Navy, Air Force or US/NATO "
    "site of tier 'major' or 'base' lies in one of its comuni, or one of the restricted ranges covers one of its "
    "hexes, and those sites hold at least 1 km² of military land in all. Tier: 'fortress' when that land is at "
    "least 1% of the labour system's area, otherwise 'garrison'. 'naval' when its Navy sites outweigh its Army, "
    "Air Force and US/NATO ones, counting a 'major' site as 4 and a 'base' as 1.")
CAVEATS = (
    "Sites, boundaries and forces come from OpenStreetMap, which is community-mapped, not an official register: "
    "some sites are missing, many barracks do not say which force uses them, and boundaries can be rough. No "
    "per-site personnel figure is published, so sites are sized by land area, not troops. There are no open data "
    "on military personnel or defence spending by region (personnel and spending are null); national defence "
    "spending is general-government COFOG 02 (Eurostat), in euro. Carabinieri sites include local stations, which "
    "OSM often tags as military land.")
TIER_WEIGHT = {"major": 4, "base": 1, "site": 0}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", plain(text)).strip("-")[:40].rstrip("-") or "site"


def _text(t: dict) -> str:
    return plain(" ".join(str(t.get(k, "")) for k in ("name", "official_name", "operator", "military_service",
                                                       "military:branch", "description")))


def component_of(t: dict) -> str:
    s = _text(t)
    mil = t.get("military") or ""
    if RX["allied"].search(s) and "poligono" not in s:  # NATO-labelled ranges are Italian ranges NATO uses
        return "allied"
    if RX["carabinieri"].search(s):
        return "carabinieri"
    if RX["other_gdf"].search(s):
        return "other"
    if mil == "naval_base" or RX["navy"].search(s):
        return "navy"
    if mil == "airfield" or t.get("aeroway") or RX["air_force"].search(s):
        return "air_force"
    if RX["army"].search(s):
        return "army"
    return "other"


def _keep(t: dict) -> bool:
    if (t.get("military") or "") in EXCLUDED_KINDS:
        return False
    if any((t.get(k) or "no") != "no" for k in ("disused", "abandoned", "ruins")) or t.get("historic") or t.get("memorial"):
        return False
    if any(k.startswith(LIFECYCLE) for k in t) or any(t.get(k) in v for k, v in EXCLUDED_TAGS.items()):
        return False
    name = plain(t.get("name"))
    if DISUSED.search(name) or NOT_MILITARY_NAME.search(name):
        return False
    s = _text(t)
    if NOT_MILITARY.search(s) and not RX["carabinieri"].search(s):
        return False
    return True


CC_KEEP = re.compile(r"reggiment|battaglion|scuola|legione|provincial|regional|generale|interregional|reparto|centro|"
                     r"gruppo|nucleo|elicotter|accademia|istitut|brigata|divisione")


LOWER_WORDS = {"di", "del", "della", "dei", "degli", "delle", "da", "e", "in", "a", "al", "alla", "per", "con", "sul"}


def _tidy(name: str) -> str:
    """Single spaces; a name written all in capitals in sentence form, keeping short acronyms ('POL')."""
    name = " ".join(name.split())
    words = name.split()
    if len(words) < 3 or name != name.upper() or not any(len(w) > 3 for w in words):
        return name
    out = []
    for k, w in enumerate(words):
        lw = w.lower()
        out.append(lw if k and lw in LOWER_WORDS else w if len(w) <= 3 and w.isalpha() else w.capitalize())
    return " ".join(out)


def _tier(area, comp, curated):
    if comp in ARMED and (curated or (area is not None and area >= MAJOR_KM2)):
        return "major"
    return "base" if area is not None and area >= BASE_KM2 else "site"


def installations(loc: Locator, osm: dict):
    flag = {(plain(n), c, r) for n, c, r in FLAGSHIPS}
    out, dropped, shapes = [], Counter(), {}
    for o in osm["objects"]:
        t = o["tags"]
        if not _keep(t):
            dropped["disused, historic or not military"] += 1
            continue
        shape = Shape([[loc.proj(lon, lat) for lon, lat in r] for r in o["rings"]]) if o["rings"] else None
        if shape:
            land, total = land_area_km2(shape, loc.proj)
            if total and land / total < LAND_SHARE_MIN:
                dropped["mostly at sea"] += 1
                continue
            area = float(f"{land:.3g}") if land > 0 else None
        else:
            area = None
        name = _tidy(t.get("name") or t.get("official_name") or "")
        if not name and (area or 0) < BASE_KM2:
            dropped["unnamed and small"] += 1
            continue
        x, y = loc.proj(o["lon"], o["lat"])
        if shape and not shape.contains(x, y):
            x, y = polygon_anchor(shape.rings, shape)
        cell = loc.land_cell(x, y)
        if cell < 0:
            dropped["off the map"] += 1
            continue
        pos = refine(loc, loc.at_cell(cell, x, y), x, y)
        if loc.grid.cell_at(x, y) != cell:
            pos["x"], pos["y"] = (round(v, 1) for v in loc.grid.center(*loc.grid.col_row(cell)))
        comp = component_of(t)
        curated = (plain(name), comp, pos["state"]) in flag
        if comp == "carabinieri" and (area or 0) < BASE_KM2 and not CC_KEEP.search(plain(name)):
            dropped["Carabinieri local stations"] += 1
            continue
        joint = "interforze" in plain(name) or ";" in (t.get("military_service") or "")
        rec = {"id": None, "name": name or "Area militare", "component": comp, "joint": joint, "status": "act",
               "tier": None, "curated": curated, "area_km2": area, "cells": None, **pos,
               "state_filed": None, "osm": o["osm"], "_shape": shape}
        out.append(rec)
    return out, dropped


def _fold(out: list[dict]) -> tuple[list[dict], int]:
    parent, overlap = {}, set()
    big = sorted([i for i in out if i["_shape"] is not None], key=lambda i: -(i["area_km2"] or 0))
    # (1) a point inside a larger boundary
    for i in out:
        for h in big:
            if h is i or (h["area_km2"] or 0) <= (i["area_km2"] or 0):
                continue
            if h["_shape"].contains(i["x"], i["y"]):
                parent[id(i)] = h
                overlap.add(id(i))
                break
    # (2) same name within 20 km (100 map units)
    by_name = defaultdict(list)
    for i in out:
        if id(i) not in parent and i["name"] != "Area militare":
            by_name[plain(i["name"])].append(i)
    for group in by_name.values():
        group.sort(key=lambda i: -(i["area_km2"] or 0))
        for i in group[1:]:
            h = group[0]
            if ((h["x"] - i["x"]) ** 2 + (h["y"] - i["y"]) ** 2) ** 0.5 <= 100 and h["name"] != "Arsenale Militare Marittimo":
                parent[id(i)] = h
    # (3) small parcels sharing a hex and force with a larger site
    by_cell = defaultdict(list)
    for i in out:
        if id(i) not in parent:
            by_cell[(i["cell"], i["component"])].append(i)
    for group in by_cell.values():
        heads = [i for i in group if (i["area_km2"] or 0) >= BASE_KM2 or i["curated"]]
        if not heads:
            continue
        for i in group:
            if i not in heads and not i["curated"]:
                parent[id(i)] = min(heads, key=lambda h: (h["x"] - i["x"]) ** 2 + (h["y"] - i["y"]) ** 2)

    def root(i):
        seen = set()
        while id(i) in parent and id(i) not in seen:
            seen.add(id(i))
            i = parent[id(i)]
        return i

    for i in out:
        if id(i) not in parent:
            continue
        h = root(i)
        h.setdefault("parts", []).append(i["name"])
        if i["area_km2"] and id(i) not in overlap:
            h["area_km2"] = float(f"{(h['area_km2'] or 0) + i['area_km2']:.3g}")
        if i["component"] != h["component"]:
            if h["component"] == "other" and i["component"] != "other":
                h["component"] = i["component"]  # the head's force was unstated: its parts say it
            comps = h.setdefault("components", [h["component"]])
            if i["component"] not in comps:
                comps.append(i["component"])
        h["joint"] = h["joint"] or i["joint"]
        h["curated"] = h["curated"] or i["curated"]
    kept = [i for i in out if id(i) not in parent]
    for i in kept:
        if "parts" in i:
            i["parts"] = sorted(set(i["parts"]))[:6]
        if "components" in i:
            i["components"] = [c for c in i["components"] if c != "other" or c == i["component"]]
            if len(i["components"]) <= 1:
                i.pop("components")
            elif i["component"] not in i["components"]:
                i["components"].insert(0, i["component"])
    return kept, len(parent)


def finish(loc: Locator, inst: list[dict]):
    ids = Counter()
    for i in inst:
        i["tier"] = _tier(i["area_km2"], i["component"], i["curated"])
        if i["area_km2"] and i["area_km2"] >= CELLS_KM2 and i["_shape"] is not None:
            i["cells"] = covered_cells(loc.grid, loc.owner, [i["_shape"]]) or None
        base = (_slug(i["name"]) if i["name"] != "Area militare" else f"area-{i['osm']}") + "-" + SHORT[i["component"]]
        ids[base] += 1
        i["id"] = base if ids[base] == 1 else f"{base}-{ids[base]}"
    inst.sort(key=lambda i: (TIERS.index(i["tier"]), -(i["area_km2"] or 0), i["name"]))


def ranges(loc: Locator, inst: list[dict]) -> list[dict]:
    out = []
    for i in sorted((i for i in inst if (i["area_km2"] or 0) >= RANGE_MIN_KM2 and i["_shape"] is not None),
                    key=lambda i: -i["area_km2"])[:RANGES_N]:
        cells = covered_cells(loc.grid, loc.owner, [i["_shape"]]) or [i["cell"]]
        states = Counter(loc.abbrs[loc.owner[c]] for c in cells)
        r = {"id": i["id"], "name": i["name"], "component": i["component"], "area_km2": i["area_km2"], "cells": cells,
             "state": i["state"], "hex_state": states.most_common(1)[0][0], "installation": i["id"]}
        if i.get("components"):
            r["components"] = i["components"]
        out.append(r)
    return out


def cities_block(loc: Locator, inst: list[dict], rngs: list[dict]) -> dict:
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    comuni = {c["geoid"]: c for c in load_interim("_comuni")["comuni"]}
    by_county = defaultdict(list)
    for i in inst:
        if i["component"] in ARMED and i["tier"] != "site" and i["county"]:
            by_county[i["county"]].append(i)
    range_cells = defaultdict(list)
    for r in rngs:
        for c in r["cells"]:
            range_cells[c].append(r["installation"])
    by_id = {i["id"]: i for i in inst}
    out = {}
    for city in cities:
        members = city.get("counties") or []
        sites = [i for g in members for i in by_county.get(g, [])]
        for c in city.get("footprint") or []:
            for iid in range_cells.get(c, []):
                if by_id[iid] not in sites and by_id[iid]["component"] in ARMED:
                    sites.append(by_id[iid])
        if not sites:
            continue
        land = sum(i["area_km2"] or 0 for i in sites)
        if land < 1.0:
            continue
        area = sum(comuni[g]["area_km2"] for g in members if g in comuni)
        share = land / area if area else None
        sites.sort(key=lambda i: (TIERS.index(i["tier"]), -(i["area_km2"] or 0)))
        naval = sum(TIER_WEIGHT[i["tier"]] for i in sites if i["component"] in NAVAL)
        other = sum(TIER_WEIGHT[i["tier"]] for i in sites if i["component"] not in NAVAL)
        out[city["id"]] = {"tier": "fortress" if share is not None and share >= 0.01 else "garrison",
                           "armed_forces": None, "share": None,
                           "land_km2": round(land, 2), "land_share": round(share, 4) if share is not None else None,
                           "naval": naval > other, "installations": [i["id"] for i in sites[:8]],
                           "installation_count": len(sites)}
    return dict(sorted(out.items(), key=lambda kv: -(kv[1]["land_share"] or 0)))


def build() -> None:
    loc = Locator()
    osm_p = load_interim_payload("osm_militare")
    cofog_p = load_interim_payload("eurostat_cofog_defence")
    inst, dropped = installations(loc, osm_p["data"])
    inst, folded = _fold(inst)
    dropped["folded into a larger site"] = folded
    finish(loc, inst)
    names = {c["geoid"]: c["name"].split("/")[0] for c in load_interim("_comuni")["comuni"]}
    unnamed = 0
    for i in inst:  # after the folding and the ids, which treat every unnamed site alike
        if i["name"] == "Area militare" and names.get(i["county"]):
            i["name"] = f"Area militare di {names[i['county']]}"
            unnamed += 1
    rngs = ranges(loc, inst)
    cities = cities_block(loc, inst, rngs)
    for i in inst:
        i.pop("_shape", None)  # state_filed stays null: OSM files no site under a region
    by_state = defaultdict(lambda: {"installations": 0, "major": 0, "land_km2": 0.0})
    for i in inst:
        s = by_state[i["state"]]
        s["installations"] += 1
        s["major"] += i["tier"] == "major"
        s["land_km2"] += i["area_km2"] or 0
    states = {a: {"personnel": None, "spending": None, "installations": by_state[a]["installations"],
                  "major": by_state[a]["major"], "land_km2": round(by_state[a]["land_km2"], 1)}
              for a in sorted(x for x in loc.abbrs if x)}
    cof = cofog_p["data"]
    y = str(cof["year"])
    doc = {
        "version": 1,
        "vintage": {"installations": osm_p.get("vintage"), "personnel": None, "spending": cofog_p.get("vintage"),
                    "acs": None},
        "sources": ["osm_militare", "eurostat_cofog_defence"],
        "rule": CITY_RULE,
        "rules": {"tier": TIER_RULE, "ranges": range_rule(len(rngs)), "encampment": CITY_RULE,
                  "installations": INSTALLATION_RULE, "components": COMPONENT_RULE,
                  "names": "Names are the OSM 'name' tags as mapped (spaces tidied, names written all in capitals put "
                  "in lower case); unnamed sites (kept only from the 'base' size up) are called 'Area militare' "
                  "followed by the comune that holds their point."},
        "flagships": sorted({n for n, _, _ in FLAGSHIPS}),
        "caveats": CAVEATS,
        "components": COMPONENTS,
        "installations": inst,
        "ranges": rngs,
        "states": states,
        "national": {
            "personnel": None,
            "personnel_scope": "No open data on Italian military personnel by region or service were found; the "
                               "Ministry of Defence publishes only PDF reports.",
            "spending": {"total": None, "total_eur": cof["series"][y]["eur"], "pct_gdp": cof["series"][y]["pct_gdp"],
                         "year": cof["year"], "contracts": None, "grants": None, "payroll": None, "per_resident": None,
                         "scope": "Italy, general government expenditure on defence (COFOG 02), Eurostat gov_10a_exp",
                         "series_eur": {k: v["eur"] for k, v in cof["series"].items()}},
            "veterans": None, "armed_forces_resident": None,
            "acs_scope": "No Italian equivalent of the ACS armed-forces and veteran counts by place of residence.",
        },
        "cities": cities,
    }
    write_web("military.json", doc)
    tiers = Counter(i["tier"] for i in inst)
    comps = Counter(i["component"] for i in inst)
    print(f"    {len(inst)} installations ({', '.join(f'{v} {k}' for k, v in tiers.items())}); by force {dict(comps)}")
    print(f"    left out: {dict(dropped)}; {unnamed} unnamed sites named after their comune")
    found = {(plain(i["name"]), i["component"], i["state"]) for i in inst if i["curated"]}
    miss = [n for n, c, r in FLAGSHIPS if (plain(n), c, r) not in found]
    print(f"    {len(rngs)} ranges ({sum(len(r['cells']) for r in rngs)} hexes); {len(cities)} Encampment cities "
          f"({sum(c['tier'] == 'fortress' for c in cities.values())} fortress)" + (f"; flagships not found: {miss}" if miss else ""))


# --- check --------------------------------------------------------------------------------


def check(web_dir) -> list[tuple[str, str]]:
    path = Path(web_dir) / "military.json"
    if not path.exists():
        return [("NOTE", "military.json not built (optional)")]
    out, bad = [], []
    d = json.loads(path.read_text(encoding="utf-8"))
    cell_ok, counties, city_ids = cell_checker(web_dir)
    if d.get("version") != 1:
        bad.append("version must be 1")
    if not isinstance(d.get("sources"), list) or not d.get("sources"):
        bad.append("sources must be a non-empty list")
    if not isinstance(d.get("rule"), str):
        bad.append("rule (Encampment rule text) missing")
    comp_ids = [c.get("id") for c in d.get("components") or []]
    ids = set()
    for i in d.get("installations") or []:
        tag = f"installation {i.get('id')!r}"
        if not isinstance(i.get("id"), str) or i["id"] in ids:
            bad.append(f"{tag}: missing or duplicate id")
        ids.add(i.get("id"))
        if i.get("component") not in comp_ids:
            bad.append(f"{tag}: unknown component {i.get('component')!r}")
        if i.get("status") not in STATUSES or i.get("tier") not in TIERS or not isinstance(i.get("joint"), bool):
            bad.append(f"{tag}: bad status/tier/joint")
        if i.get("area_km2") is not None and not (is_num(i["area_km2"]) and i["area_km2"] > 0):
            bad.append(f"{tag}: area_km2 must be > 0 or null")
        if i.get("cells") is not None and (not i["cells"] or not all(cell_ok(c) for c in i["cells"])):
            bad.append(f"{tag}: cells must be null or a non-empty list of land cells")
        if not cell_ok(i.get("cell")) or not is_num(i.get("x")) or not is_num(i.get("y")):
            bad.append(f"{tag}: bad cell/x/y")
        if i.get("county") is not None and counties and i["county"] not in counties:
            bad.append(f"{tag}: county {i['county']} not in world.json")
        if i.get("cbsa") is not None and city_ids and i["cbsa"] not in city_ids:
            bad.append(f"{tag}: cbsa {i['cbsa']} not in cities.json")
    for r in d.get("ranges") or []:
        if not r.get("cells") or not all(cell_ok(c) for c in r["cells"]) or not is_num(r.get("area_km2")):
            bad.append(f"range {r.get('id')!r}: needs area_km2 and non-empty land cells")
        if r.get("installation") is not None and r["installation"] not in ids:
            bad.append(f"range {r.get('id')!r}: unknown installation")
    for cid, c in (d.get("cities") or {}).items():
        if city_ids and cid not in city_ids:
            bad.append(f"city {cid}: not in cities.json")
        if c.get("tier") not in ("garrison", "fortress"):
            bad.append(f"city {cid}: bad tier")
        if not all(x in ids for x in c.get("installations") or []):
            bad.append(f"city {cid}: unknown installation id")
    for m in bad[:12]:
        out.append(("FAIL", f"military.json: {m}"))
    size = path.stat().st_size
    out.append(("WARN" if size > 300_000 else "PASS", f"military.json {size / 1e3:.0f} kB (eager budget ~300 kB)"))
    if not bad:
        inst = d.get("installations") or []
        tiers = Counter(i["tier"] for i in inst)
        cs = d.get("cities") or {}
        out.append(("PASS", f"military.json: {len(inst)} installations ({tiers.get('major', 0)} major, "
                            f"{tiers.get('base', 0)} base, {tiers.get('site', 0)} site), {len(d.get('ranges') or [])} "
                            f"ranges, {len(cs)} Encampment cities ({sum(c['tier'] == 'fortress' for c in cs.values())} fortress)"))
        out.append(("NOTE", "military.json: personnel and spending by region are null (no open Italian data)"))
    return out
