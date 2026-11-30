"""Trade routes: the largest rail freight flows between Italian regions (Eurostat tran_r_rago, NUTS 2), as caravan
routes between their biggest cities.

Italy publishes no open origin-destination matrix of freight like the US FAF: ISTAT's road freight survey tables by
region of origin and destination sit on esploradati.istat.it, which did not answer, and Eurostat gives road freight
only as tonnes loaded and unloaded per province, not between them. The one open matrix between regions is rail
freight, every five years, with many pairs confidential. So here:

* Zones are the 21 NUTS 2 regions (Trentino-Alto Adige is two: the autonomous provinces of Bolzano and Trento).
* A route is a pair of zones in different regions whose anchors are at least MIN_KM apart; both directions are
  summed; the TOP_N largest by tonnes are kept (fewer exist: confidential pairs are blank, never zero).
* Each zone also carries the tonnes loaded and unloaded by road on national journeys (Eurostat road_go_na_rl3g/
  ru3g, NUTS 3 summed), which is most of Italian freight, so the rail routes can be read against it.

Each zone is anchored on its biggest city's banner cell (cities.json); each route has a `path` of neighbouring
cells along the rail and road links in infrastructure.json (rail preferred): a drawing aid, not data.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from ..core.geo import MAP_UNIT_KM
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .siti import cell_checker

REQUIRES = ["_world", "_comuni", "istat_confini", "eurostat_rail_od", "eurostat_road_regions", "cities.json",
            "infrastructure.json"]
PRODUCES = ["trade.json"]

TOP_N = 40
MIN_KM = 100
PARTNERS = 5
MODES = [("truck", "Road"), ("rail", "Rail"), ("water", "Sea and inland waterways"), ("air", "Air"),
         ("multiple", "Multiple modes and mail"), ("pipeline", "Pipeline"), ("other", "Other and unknown")]
# Path costs per hex step: rail first (the flows are rail freight), then motorway, major road, land, water.
STEP_COST = {"rail": 1.0, "interstate": 1.3, "major": 1.6, "land": 4.0, "water": 10.0}

# NUTS 2 (2021) → (ISTAT region code, ISTAT province codes when the zone is only part of a region, name)
NUTS2 = {
    "ITC1": ("01", None, "Piemonte"), "ITC2": ("02", None, "Valle d'Aosta"), "ITC3": ("07", None, "Liguria"),
    "ITC4": ("03", None, "Lombardia"), "ITH1": ("04", ["021"], "Provincia autonoma di Bolzano"),
    "ITH2": ("04", ["022"], "Provincia autonoma di Trento"), "ITH3": ("05", None, "Veneto"),
    "ITH4": ("06", None, "Friuli-Venezia Giulia"), "ITH5": ("08", None, "Emilia-Romagna"),
    "ITI1": ("09", None, "Toscana"), "ITI2": ("10", None, "Umbria"), "ITI3": ("11", None, "Marche"),
    "ITI4": ("12", None, "Lazio"), "ITF1": ("13", None, "Abruzzo"), "ITF2": ("14", None, "Molise"),
    "ITF3": ("15", None, "Campania"), "ITF4": ("16", None, "Puglia"), "ITF5": ("17", None, "Basilicata"),
    "ITF6": ("18", None, "Calabria"), "ITG1": ("19", None, "Sicilia"), "ITG2": ("20", None, "Sardegna"),
}

# NST 2007 groups (Eurostat road_go_na_rl3g) with a short Italian name. GT15-GT20 (mail and parcels, transport
# equipment and materials, removals, grouped, unidentifiable and other goods) say nothing about what is carried, so
# they never count as a zone's main goods, nor in its share.
GOODS = {
    "GT01": "Prodotti agricoli e della pesca", "GT02": "Carbone, petrolio greggio e gas", "GT03": "Minerali e prodotti di cava",
    "GT04": "Prodotti alimentari e bevande", "GT05": "Tessili e pelletteria", "GT06": "Legno, carta e stampati",
    "GT07": "Prodotti petroliferi raffinati", "GT08": "Chimica, gomma e plastica", "GT09": "Materiali da costruzione non metallici",
    "GT10": "Metalli e prodotti in metallo", "GT11": "Macchinari e apparecchiature", "GT12": "Mezzi di trasporto",
    "GT13": "Mobili e altri manufatti", "GT14": "Materie prime secondarie e rifiuti",
}
GOODS_NOTE = (" Each zone also names the main goods loaded by road in its provinces: the NST 2007 group with the most "
              "tonnes, and its share of the tonnes in the identified groups. The groups of mail and parcels, transport "
              "equipment, removals, grouped goods, unidentifiable goods and other goods n.e.c. (GT15 to GT20) are "
              "left out of the choice and of the share. It describes road loading in the region, not the goods of "
              "the rail routes: Eurostat publishes no goods by region pair, so routes carry no commodity.")
RULE = (f"The largest rail freight flows between Italian NUTS 2 regions in {{year}} (Eurostat tran_r_rago, tonnes "
        "loaded in one region and unloaded in the other, as reported by Italy), between zones in different regions "
        f"whose anchors are at least {MIN_KM} km apart, both directions summed, at most {TOP_N}. Eurostat publishes "
        "this table every five years and leaves confidential pairs blank, so only {pairs} region pairs have a figure "
        "and the routes are a lower bound of rail traffic, not a complete map. Values are tonnes (no money value is "
        "published). Rail carries a small share of Italian freight: each zone also lists the tonnes loaded and "
        "unloaded by road on national journeys ({road_year}, Eurostat), for which no region-to-region matrix is "
        "published (ISTAT's origin-destination tables could not be reached).") + GOODS_NOTE
PATH_NOTE = ("Eurostat gives where rail freight is loaded and unloaded, not its route: the line drawn between the two "
             "anchor cities follows the railway links of the map where it can, as a drawing aid, not the way the "
             "goods travel.")


def build_zones(world: dict, cities: list[dict], comuni: list[dict], grid: HexGrid, abbr_of: dict) -> dict:
    zone_of_comune = {}
    for c in comuni:
        for zid, (reg, provs, _) in NUTS2.items():
            if c["region"] == reg and (provs is None or c["province"] in provs):
                zone_of_comune[c["geoid"]] = zid
    zones = {zid: {"id": zid, "faf": [zid], "name": name, "short": name.replace("Provincia autonoma di ", ""),
                   "kind": "region", "states": [abbr_of[reg]], "cities": [], "_n": 0}
             for zid, (reg, provs, name) in NUTS2.items()}
    for g, zid in zone_of_comune.items():
        zones[zid]["_n"] += 1
    for c in sorted(cities, key=lambda c: -(c.get("population") or 0)):
        zid = zone_of_comune.get(c.get("principal"))
        if zid:
            zones[zid]["cities"].append(c["id"])
    by_id = {c["id"]: c for c in cities}
    for z in zones.values():
        if z["cities"]:
            c = by_id[z["cities"][0]]
            z["anchor"] = {"cell": c["cell"], "x": c["x"], "y": c["y"], "city": c["id"]}
        else:
            z["anchor"] = None
        z["counties"] = z.pop("_n")
    return zones


def road_graph(infra: dict | None) -> dict:
    cost = {}
    if not infra:
        return cost
    classes = [c["id"] for c in infra.get("road_classes", [])]
    for a, b, cls, *_ in infra.get("roads", []):
        cost[(a, b)] = min(cost.get((a, b), 99), STEP_COST.get(classes[cls] if cls < len(classes) else "major", 1.6))
    for a, b, *_ in infra.get("rail", []):
        cost[(a, b)] = STEP_COST["rail"]
    return cost


def shortest_path(grid: HexGrid, owner: list, links: dict, src: int, dst: int) -> list[int]:
    """Cheapest chain of neighbouring cells from src to dst (Dijkstra with an A* bound)."""
    import heapq

    def h(c):
        x0, y0 = grid.center(*grid.col_row(c))
        x1, y1 = grid.center(*grid.col_row(dst))
        return math.hypot(x1 - x0, y1 - y0) / (math.sqrt(3) * grid.radius) * min(STEP_COST.values())

    best, prev, heap = {src: 0.0}, {}, [(h(src), 0.0, src)]
    while heap:
        _, d, c = heapq.heappop(heap)
        if c == dst:
            break
        if d > best.get(c, math.inf):
            continue
        for n in grid.neighbours(c):
            step = links.get((c, n) if c < n else (n, c))
            if step is None:
                step = STEP_COST["land"] if owner[n] >= 0 else STEP_COST["water"]
            nd = d + step
            if nd < best.get(n, math.inf):
                best[n], prev[n] = nd, c
                heapq.heappush(heap, (nd + h(n), nd, n))
    if dst not in best:
        return [src] if src == dst else []
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    return path[::-1]


def build() -> None:
    world = load_interim("_world")
    grid, owner = HexGrid(**world["grid"]), world["owner"]
    bounds = load_interim("istat_confini")
    abbr_of = {s["fips"]: s["abbr"] for s in bounds["states"]}
    comuni = load_interim("_comuni")["comuni"]
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    ipath = WEB_DATA / "infrastructure.json"
    infra = json.loads(ipath.read_text(encoding="utf-8")) if ipath.exists() else None
    rail_p, road_p = load_interim_payload("eurostat_rail_od"), load_interim_payload("eurostat_road_regions")
    rail, road = rail_p["data"], road_p["data"]

    zones = build_zones(world, cities, comuni, grid, abbr_of)
    region_of = {z: NUTS2[z][0] for z in NUTS2}
    pair_t = defaultdict(float)
    within, imp, exp, partner = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(lambda: defaultdict(float))
    for p in rail["pairs"]:
        a, b, t = p["load"], p["unload"], p["tonnes"]
        ia, ib = a in NUTS2, b in NUTS2
        if ia and ib:
            if a == b:
                within[a] += t
                continue
            pair_t[(a, b) if a < b else (b, a)] += t
            partner[a][b] += t
            partner[b][a] += t
        elif ia and len(b) >= 2 and not b.startswith("IT"):
            exp[a] += t
        elif ib and len(a) >= 2 and not a.startswith("IT"):
            imp[b] += t

    cands = []
    for (a, b), t in pair_t.items():
        za, zb = zones[a], zones[b]
        if region_of[a] == region_of[b] or not za["anchor"] or not zb["anchor"] or t <= 0:
            continue
        dist = math.dist((za["anchor"]["x"], za["anchor"]["y"]), (zb["anchor"]["x"], zb["anchor"]["y"])) * MAP_UNIT_KM
        if dist < MIN_KM:
            continue
        cands.append((t, dist, a, b))
    cands.sort(key=lambda c: (-c[0], c[2], c[3]))
    links = road_graph(infra)
    mode_ids = [m for m, _ in MODES]
    routes = []
    for rank, (t, dist, a, b) in enumerate(cands[:TOP_N], 1):
        routes.append({"a": a, "b": b, "rank": rank, "value_musd": None, "tons_k": round(t / 1000, 1),
                       "tmiles_m": None, "modes": {m: (1.0 if m == "rail" else 0.0) for m in mode_ids},
                       "top_mode": "rail", "top_commodity": None, "dist_km": round(dist),
                       "path": shortest_path(grid, owner, links, zones[a]["anchor"]["cell"], zones[b]["anchor"]["cell"])})

    prov = road["provinces"]
    used = set()
    for zid, z in zones.items():
        ps = sorted(([o, round(v / 1000, 1), "rail"] for o, v in partner[zid].items() if v > 0), key=lambda p: (-p[1], p[0]))
        z["partners"] = ps[:PARTNERS]
        z["totals_musd"] = None
        z["totals_kt"] = {"within": round(within[zid] / 1000, 1) if zid in within else None,
                          "other_zones": round(sum(partner[zid].values()) / 1000, 1) if partner[zid] else None,
                          "import": round(imp[zid] / 1000, 1) if zid in imp else None,
                          "export": round(exp[zid] / 1000, 1) if zid in exp else None,
                          "mode": "rail", "year": rail["year"]}
        parts = [v for g, v in prov.items() if g[:4] == zid]
        lo = [v["loaded_kt"] for v in parts if v["loaded_kt"] is not None]
        un = [v["unloaded_kt"] for v in parts if v["unloaded_kt"] is not None]
        tot = defaultdict(float)
        for v in parts:
            for c, t in (v.get("goods_kt") or {}).items():
                if c in GOODS:
                    tot[c] += t
        ident = sum(tot.values())
        if ident > 0:
            top = max(sorted(tot), key=lambda c: tot[c])
            z["road_goods"] = {"top": top, "share": round(tot[top] / ident, 3), "kt": round(tot[top], 1),
                               "identified_kt": round(ident, 1), "year": road["year"]}
            used.add(top)
        else:
            z["road_goods"] = None
        z["road_kt"] = {"loaded": round(sum(lo), 1) if lo else None, "unloaded": round(sum(un), 1) if un else None,
                        "provinces": len(parts), "year": road["year"]}

    doc = {
        "version": 1,
        "vintage": f"{rail_p['vintage']}; {road_p['vintage']}",
        "year": rail["year"],
        "sources": ["eurostat_rail_od", "eurostat_road_regions"],
        "rule": RULE.format(year=rail["year"], pairs=len(pair_t), road_year=road["year"]),
        "path_note": PATH_NOTE,
        "units": {"value_musd": "not published (null)", "tons_k": "thousand tonnes (metric)",
                  "tmiles_m": "not published (null)", "partners": "[zone, thousand tonnes by rail, mode]",
                  "totals_kt": "thousand tonnes by rail", "road_kt": "thousand tonnes by road, national journeys",
                  "road_goods": "main NST 2007 group loaded by road in the zone: top = code in commodities, share = of "
                                "identified tonnes (0-1), kt and identified_kt = thousand tonnes"},
        "modes": [{"id": m, "name": n} for m, n in MODES],
        "commodities": {c: GOODS[c] for c in sorted(used)},
        "national_musd": None,
        "national_kt": {"rail_domestic": round((sum(pair_t.values()) + sum(within.values())) / 1000, 1),
                        "rail_import": round(sum(imp.values()) / 1000, 1), "rail_export": round(sum(exp.values()) / 1000, 1),
                        "rail_year": rail["year"], "rail_confidential_cells": rail.get("confidential"),
                        "road_loaded": round(sum(v["loaded_kt"] or 0 for v in prov.values()), 1), "road_year": road["year"]},
        "zones": sorted(zones.values(), key=lambda z: z["id"]),
        "routes": routes,
    }
    write_web("trade.json", doc)
    names = {z: zones[z]["short"] for z in zones}
    print(f"    {len(zones)} zones; {len(pair_t)} inter-zone rail pairs with tonnes, {len(cands)} ≥ {MIN_KM} km in "
          f"different regions; {len(routes)} routes" + (f"; top: {names[routes[0]['a']]} – {names[routes[0]['b']]} "
                                                      f"{routes[0]['tons_k']:,.0f} kt" if routes else ""))


# ------------------------------------------------------------------ check


def check(web_dir: Path) -> list[tuple[str, str]]:
    path = Path(web_dir) / "trade.json"
    if not path.exists():
        return [("NOTE", "trade.json not built (optional; run: build trade --deps)")]
    out = []
    doc = json.loads(path.read_text(encoding="utf-8"))
    for k in ("version", "vintage", "year", "sources", "rule", "modes", "commodities", "zones", "routes"):
        if k not in doc:
            out.append(("FAIL", f"trade.json lacks '{k}'"))
    if out:
        return out
    cell_ok, _, city_ids = cell_checker(web_dir)
    w = json.loads((Path(web_dir) / "world.json").read_text(encoding="utf-8")) if (Path(web_dir) / "world.json").exists() else None
    grid = HexGrid(w["grid"]["radius"], w["grid"]["cols"], w["grid"]["rows"]) if w else None
    zones, probs = {}, []
    for z in doc["zones"]:
        for k in ("id", "faf", "name", "short", "kind", "states", "cities", "anchor"):
            if k not in z:
                probs.append(f"zone {z.get('id')} lacks {k}")
        zones[z.get("id")] = z
        if z.get("anchor") is not None and not cell_ok(z["anchor"].get("cell")):
            probs.append(f"zone {z.get('id')} anchor is not land")
        if city_ids and any(c not in city_ids for c in z.get("cities") or []):
            probs.append(f"zone {z.get('id')} lists unknown cities")
    out.append(("FAIL", f"trade.json zones: {probs[:3]}") if probs else ("PASS", f"trade.json zones: {len(zones)} zones"))
    probs, ranks = [], []
    for r in doc["routes"]:
        a, b = zones.get(r.get("a")), zones.get(r.get("b"))
        if a is None or b is None:
            probs.append(f"route {r.get('rank')}: unknown zone")
            continue
        ranks.append(r.get("rank"))
        if not isinstance(r.get("tons_k"), (int, float)) or r["tons_k"] <= 0:
            probs.append(f"route {r['rank']}: tons_k must be positive")
        if r.get("value_musd") is not None and r["value_musd"] <= 0:
            probs.append(f"route {r['rank']}: value_musd must be positive or null")
        p = r.get("path")
        if p and grid is not None:
            if p[0] != a["anchor"]["cell"] or p[-1] != b["anchor"]["cell"]:
                probs.append(f"route {r['rank']}: path does not join the anchors")
            elif any(v not in grid.neighbours(u) for u, v in zip(p, p[1:])):
                probs.append(f"route {r['rank']}: path steps are not neighbours")
    if ranks != list(range(1, len(ranks) + 1)):
        probs.append("ranks are not 1..N in order")
    t = [r["tons_k"] for r in doc["routes"]]
    if t != sorted(t, reverse=True):
        probs.append("routes are not sorted by tonnes")
    out.append(("FAIL", f"trade.json routes: {probs[:3]}") if probs else
               ("PASS", f"trade.json routes: {len(doc['routes'])} rail routes, {sum(t):,.0f} kt"))
    size = path.stat().st_size
    if size > 300_000:
        out.append(("WARN", f"trade.json is {size / 1e3:.0f} kB (eager files should stay under ~300 kB)"))
    return out
