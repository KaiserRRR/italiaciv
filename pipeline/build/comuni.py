"""Comuni: one record per comune (population, ages, foreign residents, income, local labour system, map cell) and
how each comune's residents spread over the hexes.

Each Italian hex is sampled on a lattice of about 30 points (every 1.4 km), denser than world.py's 7 points because
comuni are much smaller than US counties (37 km² on average, a hex is 65 km²). A comune's residents are spread over
the hexes in proportion to how many of all its lattice points fall in each hex, so everyone is counted exactly once.
Comuni too small for any point (about one in five, mostly under 10 km²) are added in full to the hex holding their
centre. Every comune lens is then the mean of the comuni in a hex weighted by those residents.

Also writes counties.json (the Explorer's table), one row per comune.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MAP_UNIT_KM, MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, save_interim, write_web
from .hexutil import nearest_land, polygon_anchor
from .world import hex_lattice

REQUIRES = ["_world", "istat_confini", "istat_popolazione", "mef_irpef", "istat_sll", "istat_variazioni",
            "istat_indicatori", "istat_pendolarismo", "agcom_bbmap", "omi_quotazioni", "istat_bes", "osm_culto",
            "eurostat_conti", "eurostat_censimento", "istat_cpa2011", "omi_geopoi", "cruscotto_istat", "cruscotto_territorio",
            "cruscotto_siope"]
PRODUCES = ["_comuni", "counties.json"]

LATTICE_STEP = 7.0  # map units (1.4 km)
GROWTH_CAP = 0.5  # |change| above this over five years is a data problem, not a trend
# Commute minutes from the 2011 travel-time classes: the middle of each class, 75 for "over 60" (an assumption,
# printed in the lens description). ISTAT publishes only the classes.
TIME_MID = {"le15": 7.5, "16_30": 23.0, "31_60": 45.5, "gt60": 75.0}
INDICATORS = ("low_income", "employment_25_64", "neet_15_29", "graduates_25_64", "low_education_25_64")


def make_final(moves: dict, today: set):
    """old comune code -> today's code it ended up in (mergers, renumbering), following chains of changes."""
    def final(code):
        seen = set()
        while code in moves and code not in seen and code not in today:  # a comune that exists today stays put
            seen.add(code)
            code = moves[code][0]
        return code
    return final


SMALL_NO_HEALTH = 3000
ROAD_YEARS = 5  # the cruscotto road accident series, 2020-2024


def territory_values(t: dict | None, pop) -> dict:
    """Rates from the cruscotto_territorio counts of one comune (None where the figure is missing)."""
    t = dict(t or {})
    # The health dataset answers only for comuni with a pharmacy or a hospital, on its own codes: a small comune that
    # it leaves out has none, while a larger one left out is a comune born after its codes (Fiumicino, Fonte Nuova).
    if t.get("pharmacies") is None and t.get("seismic_zone") is not None and pop and pop < SMALL_NO_HEALTH:
        t.update(pharmacies=0, hospital_beds=0)
    share =lambda n, d: None if n is None or not d else round(min(1.0, n / d), 4)  # noqa: E731
    return {
        "seismic_zone": t.get("seismic_zone"),
        "flood_risk": share(t.get("flood_pop"), pop),
        "landslide_risk": share(t.get("landslide_pop"), pop),
        "land_take": share(t.get("soil_ha"), t.get("soil_area_ha")),
        "tourist_beds": None if t.get("tourist_beds") is None or not pop else round(100 * t["tourist_beds"] / pop, 1),
        "empty_homes": share(t.get("dwellings_empty"), t.get("dwellings")),
        "cars": None if t.get("cars") is None or not pop else round(1000 * t["cars"] / pop),
        "pharmacies": None if t.get("pharmacies") is None or not pop else round(10000 * t["pharmacies"] / pop, 2),
        "hospital_beds": t.get("hospital_beds"),  # a count: the lens divides it over the local labour system
        "schools": t.get("schools"),
        "recycling": share(t.get("waste_sorted_t"), t.get("waste_t")),
        "waste": None if not t.get("waste_t") or not pop else round(1000 * t["waste_t"] / pop),
        "old_cars": share(t.get("cars_euro_0_3"), t.get("cars_euro")),
        "road_injuries": None if t.get("road_injured") is None or not pop
        else round(1000 * t["road_injured"] / ROAD_YEARS / pop, 2),
        "pnrr": None if t.get("pnrr_eur") is None or not pop else round(t["pnrr_eur"] / pop),
        "ev_points": None if t.get("ev_points") is None or not pop else round(10000 * t["ev_points"] / pop, 2),
        "third_sector": None if t.get("third_sector") is None or not pop else round(1000 * t["third_sector"] / pop, 2),
        "spend_current": None if t.get("spend_current") is None or not pop else round(t["spend_current"] / pop),
        "spend_capital": None if t.get("spend_capital") is None or not pop else round(t["spend_capital"] / pop),
    }


def restate_sum(table: dict, final) -> dict:
    """{old code: {key: number or nested dict}} -> today's codes, adding the numbers of merged comuni."""
    out: dict = {}
    for code, rec in table.items():
        dst = out.setdefault(final(code), {})
        for k, v in rec.items():
            if isinstance(v, dict):
                d = dst.setdefault(k, {})
                for kk, vv in v.items():
                    d[kk] = d.get(kk, 0) + (vv or 0)
            elif isinstance(v, (int, float)):
                dst[k] = dst.get(k, 0) + v
    return out


def restate_mean(table: dict, final) -> dict:
    """{old code: {key: rate}} -> today's codes; comuni merged since get the plain mean of their parts' rates."""
    acc: dict = {}
    for code, rec in table.items():
        acc.setdefault(final(code), []).append(rec)
    return {c: {k: (round(sum(v) / len(v), 4) if (v := [r[k] for r in recs if r.get(k) is not None]) else None)
                for k in recs[0]} for c, recs in acc.items()}


# ISTAT province names that NUTS (Eurostat) spells differently
NUTS_ALIAS = {"aosta": "valledaostavalleedaoste", "bolzano": "bolzanobozen", "reggiodicalabria": "reggiocalabria"}


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = "".join(ch for ch in s if ch.isalnum())
    return NUTS_ALIAS.get(s, s)


def recode_by_name(table: dict, names: dict, bounds: dict, final, today: set) -> dict:
    """{code: record} -> the same records on the map's codes, matching by region and name the codes neither the map
    nor the ISTAT changes table knows (Sardinia renumbered all its comuni with the provinces of 2025)."""
    region = {s["fips"]: _norm(s["name"].split("/")[0]) for s in bounds["states"]}
    by_name = {(region[c["state_fips"]], _norm(c["name"])): c["geoid"] for c in bounds["counties"]}
    out, matched = {}, 0
    for code, rec in table.items():
        if final(code) not in today and code in names:
            reg, name = names[code]
            g = by_name.get((_norm(reg.split("/")[0]), _norm(name)))
            if g:
                code, matched = g, matched + 1
        out[code] = rec
    if matched:
        print(f"    {matched} comuni matched by region and name (codes newer than the map's)")
    return out


WELLBEING = [("life_expectancy", 1), ("avoidable_mortality", -1), ("cancer_mortality", -1)]


def province_bes(bes: dict, provinces: list[dict]) -> dict:
    """province code -> BES figures, matched by name (BES lists provinces by name), plus the Wellbeing index:
    100 + 10 × the mean z-score over the provinces of life expectancy, avoidable mortality and cancer mortality
    20-64 (the mortality rates reversed, so higher is better). Provinces missing an indicator get no index."""
    by_name = {}
    for name, rec in bes["territories"].items():
        for part in [name] + name.split("/"):
            by_name.setdefault(_norm(part), rec)
    out = {}
    for p in provinces:
        rec = by_name.get(_norm(p["name"])) or by_name.get(_norm(p["name"].split("/")[0]))
        if rec:
            out[p["code"]] = dict(rec)
    stats = {}
    for key, _ in WELLBEING:
        vals = [r[key] for r in out.values() if r.get(key) is not None]
        m = sum(vals) / len(vals)
        sd = (sum((v - m) ** 2 for v in vals) / len(vals)) ** 0.5
        stats[key] = (m, sd)
    for r in out.values():
        if all(r.get(k) is not None for k, _ in WELLBEING):
            z = [sign * (r[k] - stats[k][0]) / stats[k][1] for k, sign in WELLBEING]
            r["wellbeing"] = round(100 + 10 * sum(z) / len(z), 1)
    return out


NUTS2 = {"01": ["ITC1"], "02": ["ITC2"], "07": ["ITC3"], "03": ["ITC4"], "04": ["ITH1", "ITH2"], "05": ["ITH3"],
         "06": ["ITH4"], "08": ["ITH5"], "09": ["ITI1"], "10": ["ITI2"], "11": ["ITI3"], "12": ["ITI4"],
         "13": ["ITF1"], "14": ["ITF2"], "15": ["ITF3"], "16": ["ITF4"], "17": ["ITF5"], "18": ["ITF6"],
         "19": ["ITG1"], "20": ["ITG2"]}


def province_nuts(conti: dict, provinces: list[dict], comuni: list[dict]) -> dict:
    """province code -> ("nuts3", code) where the province matches a NUTS 3 area by name, in regions where every
    province does; elsewhere (Sardinia's 2025 provinces) nothing, and the region's total is shared out instead."""
    names = {_norm(n): g for g, n in conti["geo_names"].items() if len(g) == 5}
    match = {}
    for p in provinces:
        g = names.get(_norm(p["name"])) or names.get(_norm(p["name"].split("/")[0]))
        match[p["code"]] = g
    region_ok = {}
    for p in provinces:
        region_ok[p["region"]] = region_ok.get(p["region"], True) and match[p["code"]] is not None
    return {p["code"]: ("nuts3", match[p["code"]]) for p in provinces if region_ok[p["region"]]}


def area_values(values: dict, area) -> dict | None:
    kind, code = area
    if kind == "nuts3":
        return values.get(code)
    out: dict = {}
    for g, rec in values.items():
        if len(g) == 5 and any(g.startswith(n) for n in NUTS2[code]):
            for k, v in rec.items():
                out[k] = out.get(k, 0) + v
    return out or None


def commute_values(rec: dict | None) -> dict:
    if not rec or not rec.get("total"):
        return {"commute": None, "commute_modes": None, "commuters": None}
    t = rec["time"]
    n = sum(t.values())
    return {"commute": round(sum(TIME_MID[k] * v for k, v in t.items()) / n, 1) if n else None,
            "commute_modes": {k: round(v) for k, v in rec["modes"].items()}, "commuters": round(rec["total"])}


def comune_values(pop: dict | None, irpef: dict | None) -> dict:
    """The lens values of one comune (None where unknown)."""
    out = {"series": pop.get("series") if pop else None, "split_from": pop.get("split_from") if pop else None,
           "ages": pop.get("ages") if pop else None,
           "population": None, "median_age": None, "over65": None, "under15": None, "foreign_born": None,
           "growth": None, "growth_pop": None, "income": None, "taxpayers": None, "income_total": None}
    if pop:
        p = pop["population"]
        out["population"] = p
        out["median_age"] = pop["median_age"]
        if p:
            out["over65"] = round(pop["over65"] / p, 4)
            out["under15"] = round(pop["under15"] / p, 4)
            out["foreign_born"] = round(pop["foreign"] / p, 4)
        base = pop.get("population_base")
        if base and p:
            out["growth_pop"] = pop.get("growth_pop") or p  # residents now within the borders of the first year
            g = out["growth_pop"] / base - 1
            out["growth"] = round(g, 4) if abs(g) <= GROWTH_CAP else None
    if irpef and irpef.get("taxpayers") and irpef.get("income_total") is not None:
        out["income"] = round(irpef["income_total"] / irpef["taxpayers"])
        out["taxpayers"] = irpef["taxpayers"]
        out["income_total"] = irpef["income_total"]
    return out


def restate(pops: dict, irpef: dict, pop: dict, moves: dict, splits: dict) -> tuple[dict, dict]:
    """Older figures on today's comuni: a comune dissolved by a merger (or renumbered) adds its residents of earlier
    years, and its income of the tax year, to the comune it became (following chains of changes)."""
    today = set(pops)
    final = make_final(moves, today)
    years = pop["series_years"]
    agg = {y: {} for y in years}
    for y in years:
        for code, n in pop["totals_by_year"][str(y)].items():
            f = final(code)
            agg[y][f] = agg[y].get(f, 0) + n
    out = {}
    for g, rec in pops.items():
        series = [agg[y].get(g) for y in years]
        parent = splits.get(g)
        out[g] = {**rec, "series": series, "population_base": series[0], "growth_pop": rec["population"],
                  "split_from": parent[0] if parent and final(parent[0]) in today else None}
    # A comune carved out after the first year (Misiliscemi from Trapani, 2021) was inside its parent then: the
    # parent's change is measured on its old borders, adding the new comune's residents back.
    for g, rec in out.items():
        p = rec["split_from"]
        if p and rec["population_base"] is None and out[final(p)]["growth_pop"] is not None:
            out[final(p)]["growth_pop"] += rec["population"] or 0
            print(f"    {rec.get('name', g)} added back to {out[final(p)].get('name', p)} for the change since {years[0]}")
    inc: dict = {}
    for code, rec in irpef.items():
        f = final(code)
        a = inc.setdefault(f, {"taxpayers": 0, "income_total": 0.0})
        a["taxpayers"] += rec["taxpayers"] or 0
        a["income_total"] += rec["income_total"] or 0
    return out, inc


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("istat_confini")
    pop_payload = load_interim_payload("istat_popolazione")
    pops = pop_payload["data"]["comuni"]
    irpef = load_interim("mef_irpef")["comuni"]
    variazioni = load_interim("istat_variazioni")
    pops, irpef = restate(pops, irpef, pop_payload["data"], variazioni["moves"], variazioni["splits"])
    final = make_final(variazioni["moves"], set(pops))
    indic = restate_mean(load_interim("istat_indicatori")["comuni"], final)
    pend = restate_sum(load_interim("istat_pendolarismo")["comuni"], final)
    agcom = load_interim("agcom_bbmap")
    fibre = restate_mean(recode_by_name(agcom["comuni"], agcom.get("names", {}), bounds, final, set(pops)), final)
    omi = restate_mean(load_interim("omi_quotazioni")["comuni"], final)
    try:  # OMI 2026 from the GEOPOI service (omi_geopoi, today's codes); the 2018 file fills comuni it lacks
        omi_new = load_interim("omi_geopoi")["comuni"]
        omi = {g: (omi_new[g] if (omi_new.get(g) or {}).get("home_m2") else v) for g, v in {**omi, **omi_new}.items()}
    except FileNotFoundError:
        pass
    bes = province_bes(load_interim("istat_bes"), bounds["provinces"])
    try:  # ISTAT census 2024 (labour, education) and ASIA, via AgID's Cruscotto Italia (cruscotto_istat)
        cens = restate_sum({g: {k: r[k] for k in ("labour_force", "unemployed", "edu_25_64") if r.get(k) is not None}
                            for g, r in load_interim("cruscotto_istat")["comuni"].items()}, final)
    except FileNotFoundError:
        cens = {}
    try:  # hazards, land take, tourism, homes and cars (cruscotto_territorio): counts, so merged comuni add up
        terr_raw = load_interim("cruscotto_territorio")["comuni"]
        try:  # the comune's payments (SIOPE): euros, added to the same counts
            for g, r in load_interim("cruscotto_siope")["comuni"].items():
                terr_raw.setdefault(g, {}).update(r)
        except FileNotFoundError:
            pass
        terr = restate_sum({g: {k: v for k, v in r.items() if k != "seismic_zone"} for g, r in terr_raw.items()}, final)
        for g, r in terr_raw.items():  # a merged comune takes the most hazardous zone of its parts
            if r.get("seismic_zone"):
                t = terr.setdefault(final(g), {})
                t["seismic_zone"] = min(t.get("seismic_zone") or 9, r["seismic_zone"])
    except FileNotFoundError:
        terr = {}
    sll = load_interim("istat_sll")["sll"]
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    pct = world["pct"]
    region_abbr = {s["fips"]: s["abbr"] for s in bounds["states"]}
    region_index = {fips: i for i, fips in enumerate(world["states"])}

    by_geoid = {c["geoid"]: c for c in bounds["counties"]}
    geoids = world["counties"]
    shapes = [Shape([[proj(lon, lat) for lon, lat in r] for r in by_geoid[g]["rings"]]) for g in geoids]
    index = ShapeIndex(shapes, cell_km=40)
    sll_shapes = [Shape([[proj(lon, lat) for lon, lat in r] for r in s["rings"]]) for s in sll]
    sll_index = ShapeIndex(sll_shapes, cell_km=100)

    # --- per comune: anchor point, cell, local labour system ----------------------------------------
    comuni = []
    no_sll, no_pop, no_income = [], [], []
    for k, g in enumerate(geoids):
        c = by_geoid[g]
        x, y = polygon_anchor(shapes[k].rings, shapes[k])
        cell = grid.cell_at(x, y)
        region = region_index[c["state_fips"]]
        if cell < 0 or owner[cell] < 0:
            cell = nearest_land(grid, owner, max(cell, 0), x, y, region)
        s = sll_index.locate(x, y)
        if s < 0:
            no_sll.append(c["name"])
        vals = comune_values(pops.get(g), irpef.get(g))
        if vals["population"] is None:
            no_pop.append(c["name"])
        if vals["income"] is None:
            no_income.append(c["name"])
        comuni.append({
            "geoid": g, "name": c["name"], "region": c["state_fips"], "state": region_abbr[c["state_fips"]],
            "province": c["province"], "area_km2": c["area_km2"], "x": round(x, 1), "y": round(y, 1),
            "cell": cell, "sll": sll[s]["code"] if s >= 0 else None, **vals,
            **{k: (indic.get(g) or {}).get(k) for k in INDICATORS},
            **commute_values(pend.get(g)),
            "broadband": (fibre.get(g) or {}).get("ftth"),
            "home_m2": (omi.get(g) or {}).get("home_m2"),
            "rent_m2": (omi.get(g) or {}).get("rent_m2"),
            "wellbeing": (bes.get(c["province"]) or {}).get("wellbeing"),
            "hospital_emigration": (lambda v: None if v is None else round(v / 100, 4))(
                (bes.get(c["province"]) or {}).get("hospital_emigration")),
            "life_expectancy": (bes.get(c["province"]) or {}).get("life_expectancy"),
            "labour_force": (cens.get(g) or {}).get("labour_force"),
            "unemployed": (cens.get(g) or {}).get("unemployed"),
            "edu_25_64": (cens.get(g) or {}).get("edu_25_64") or None,
            **territory_values(terr.get(g), vals["population"]),
        })

    # --- provincial accounts (Eurostat NUTS 3) shared out by residents -------------------------------------
    conti = load_interim("eurostat_conti")
    nuts_of = province_nuts(conti, bounds["provinces"], comuni)
    pop_of_area: dict = {}
    for c in comuni:
        area = nuts_of.get(c["province"]) or ("region", c["region"])
        c["_area"] = area
        pop_of_area[area] = pop_of_area.get(area, 0) + (c["population"] or 0)
    for c in comuni:
        area, p = c.pop("_area"), c["population"] or 0
        share = p / pop_of_area[area] if pop_of_area[area] else 0
        for key in ("gdp", "gva", "emp"):
            vals = area_values(conti[key]["values"], area)
            c[key] = {k: round(v * share, 4) for k, v in vals.items()} if vals else None
    tenure = {}
    for r in load_interim("eurostat_censimento")["tenure"]["rows"]:
        tenure.setdefault(r["geo"], {})[r["tenure"]] = r["value"]
    for c in comuni:
        area = nuts_of.get(c["province"])
        t = tenure.get(area[1]) if area else None
        known = (t["TOTAL"] - t.get("UNK", 0)) if t and t.get("TOTAL") else 0
        c["homeownership"] = round(t["OWN"] / known, 4) if known else None
    try:  # per comune, census 2011 (istat_cpa2011), restated on today's comuni: finer than the 2021 province figure
        own = restate_sum(load_interim("istat_cpa2011")["comuni"], final)
        n_own = 0
        for c in comuni:
            o = own.get(c["geoid"])
            tot = sum(o.values()) if o else 0
            if tot >= 20:
                c["homeownership_province_2021"] = c["homeownership"]
                c["homeownership"] = round(o["owned"] / tot, 4)
                n_own += 1
        print(f"    homeownership per comune (census 2011): {n_own} of {len(comuni)}")
    except FileNotFoundError:
        pass
    print(f"    accounts: {len(nuts_of)} provinces matched to NUTS 3; regions shared out as a whole: "
          f"{sorted({c['region'] for c in comuni if not nuts_of.get(c['province'])})}")

    # --- places of worship (OSM) by comune ------------------------------------------------------------
    worship = [dict() for _ in comuni]
    unplaced = 0
    for lon, lat, trad in load_interim("osm_culto")["places"]:
        k = index.locate(*proj(lon, lat))
        if k < 0:
            unplaced += 1
            continue
        worship[k][trad] = worship[k].get(trad, 0) + 1
    for k, c in enumerate(comuni):
        n = sum(worship[k].values())
        c["worship"] = worship[k]
        c["faith"] = round(n / c["population"] * 10000, 1) if c["population"] else None
    print(f"    places of worship: {sum(sum(w.values()) for w in worship):,} in comuni, {unplaced:,} outside "
          "(abroad or offshore)")

    # --- dense sampling of the Italian hexes ----------------------------------------------------------
    lattice = hex_lattice(grid.radius, LATTICE_STEP)
    hits: list[dict[int, int]] = [{} for _ in range(grid.size)]
    points = [0] * grid.size
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        h = Counter()
        for ox, oy in lattice:
            k = index.locate(cx + ox, cy + oy)
            if k >= 0:
                h[k] += 1
        hits[i] = dict(h)
        points[i] = len(lattice)
    total_hits = Counter()
    for h in hits:
        total_hits.update(h)

    parts: list[list[list]] = [[] for _ in range(grid.size)]  # [comune index, residents] per hex
    small = 0
    for k, c in enumerate(comuni):
        if c["population"] is None:
            continue
        if not total_hits[k]:
            small += 1
            if c["cell"] >= 0:
                parts[c["cell"]].append([k, c["population"]])
    for i, h in enumerate(hits):
        for k, n in h.items():
            p = comuni[k]["population"]
            if p is not None:
                parts[i].append([k, round(p * n / total_hits[k], 2)])

    hex_area_km2 = 1.5 * math.sqrt(3) * (grid.radius * MAP_UNIT_KM) ** 2
    on_hexes = sum(p for ps in parts for _, p in ps)
    total = sum(c["population"] or 0 for c in comuni)
    print(f"    {len(comuni)} comuni; {len(lattice)} lattice points per hex; {small} comuni too small for a point "
          f"(placed at their centre); residents on hexes {on_hexes:,.0f} of {total:,.0f}")
    for label, items in (("without a local labour system", no_sll), ("without population", no_pop),
                         ("without IRPEF income (merged after the tax year)", no_income)):
        if items:
            print(f"    {len(items)} comuni {label}: {', '.join(items[:8])}{' …' if len(items) > 8 else ''}")

    # --- land shares of each comune: mean of its hexes' shares, weighted by its lattice points -----------
    land = {key: [None] * len(comuni) for key in ("forest", "crop", "developed")}
    acc = [[0.0, 0.0, 0.0, 0] for _ in comuni]
    for i, h in enumerate(hits):
        for k, n in h.items():
            a = acc[k]
            a[0] += pct["forest"][i] * n
            a[1] += pct["crop"][i] * n
            a[2] += pct["developed"][i] * n
            a[3] += n
    for k, a in enumerate(acc):
        if a[3]:
            land["forest"][k] = round(a[0] / a[3] / 100, 3)
            land["crop"][k] = round(a[1] / a[3] / 100, 3)
            land["developed"][k] = round(a[2] / a[3] / 100, 3)

    save_interim("_comuni", {
        "year": pop_payload["data"]["year"], "base_year": pop_payload["data"]["base_year"],
        "series_years": pop_payload["data"]["series_years"],
        "vintage": pop_payload["vintage"], "comuni": comuni, "parts": parts, "hits": [list(h.items()) for h in hits],
        "points": points, "hex_area_km2": hex_area_km2,
    })

    fields = [
        ("geoid", "ISTAT code", "text", None, "neutral", "istat_confini", "Six-digit ISTAT code of the comune (PRO_COM_T)."),
        ("name", "Comune", "text", None, "neutral", "istat_confini", "Name of the comune."),
        ("state", "Region", "text", None, "neutral", "istat_confini", "Region (short code)."),
        ("population", "Population", "int", "people", "neutral", "istat_popolazione", "Residents at 1 January (ISTAT)."),
        ("land_km2", "Area", "km2", "km²", "neutral", "istat_confini", "Area of the comune from the ISTAT outline."),
        ("density", "Density", "float", "people / km²", "neutral", "istat_popolazione", "Residents ÷ area."),
        ("income", "Income", "eur", "€ per taxpayer", "good", "mef_irpef", "Total income declared (reddito complessivo) ÷ number of taxpayers."),
        ("median_age", "Median age", "years", "years", "neutral", "istat_popolazione", "Median age of the residents."),
        ("over65", "Over 65", "pct", "share of residents", "neutral", "istat_popolazione", "Residents aged 65 or more."),
        ("foreign_born", "Foreign residents", "pct", "share of residents", "neutral", "istat_popolazione", "Residents with a foreign citizenship."),
        ("growth", "Population change", "pct", "change over five years", "neutral", "istat_popolazione", "Residents now ÷ residents five years earlier − 1, on the borders of five years earlier (null for a comune carved out since)."),
        ("forest", "Forest", "pct", "share of land", "neutral", "worldcover", "Tree cover share, mean over the comune's hex samples."),
        ("crop", "Cropland", "pct", "share of land", "neutral", "worldcover", "Cropland share, mean over the comune's hex samples."),
        ("developed", "Built-up", "pct", "share of land", "neutral", "worldcover", "Built-up share, mean over the comune's hex samples."),
        ("cbsa", "Local labour system", "text", None, "neutral", "istat_sll", "Code of the local labour system (SLL 2021) the comune belongs to."),
        ("cell", "Map cell", "int", None, "neutral", "istat_confini", "A representative land hex: the one holding the comune's centre."),
        ("poverty", "Low income", "pct", "share of people", "bad", "istat_indicatori", "People in households with a low equivalised income (ISTAT comune indicators 2023, DIS3)."),
        ("bachelors", "Graduates 25-64", "pct", "share of residents 25-64", "good", "istat_indicatori", "Residents 25-64 with a degree (ISTAT comune indicators 2023, CON7)."),
        ("employment_rate", "Employment rate 25-64", "pct", "share of residents 25-64", "good", "istat_indicatori", "Employed among residents 25-64 (ISTAT comune indicators 2023, DIS4)."),
        ("broadband", "Fibre coverage", "pct", "share of households", "good", "agcom_bbmap", "Households reached by fibre to the home (AGCOM, 3rd quarter 2026)."),
        ("commute", "Commute", "minutes", "minutes, one way", "bad", "istat_pendolarismo", "Mean minutes to work, estimated from the 2011 census time classes."),
        ("home_value", "Home value", "eur", "€/m²", "neutral", "omi_quotazioni", "Mean OMI quotation for homes, €/m², 1st half of 2026 (2nd half of 2018 for the 2 comuni missing from the 2026 file)."),
        ("rent", "Rent", "eur", "€/m² per month", "neutral", "omi_quotazioni", "Mean OMI rent quotation for homes, €/m² per month, 1st half of 2026 (2nd half of 2018 for 1 comune)."),
        ("uninsured", "Care in another region", "pct", "share of hospital stays", "bad", "istat_bes", "Hospital stays in another region (province, BES 2025)."),
        ("amenities", "Health index", "float", "index (100 = average province)", "good", "istat_bes", "Health index of the province (BES 2025), see the Health lens."),
        ("faith", "Places of worship", "float", "per 10,000 residents", "neutral", "osm_culto", "Places of worship mapped in OpenStreetMap per 10,000 residents."),
        ("homeownership", "Homeowners", "pct", "share of households", "neutral", "istat_cpa2011", "Households living in a home they own (comune, 2011 census; province 2021 where missing)."),
        ("gdp", "GDP (estimate)", "eur", "euro", "neutral", "eurostat_conti", "Province GDP shared out by residents (Eurostat NUTS 3): an estimate."),
    ]
    rows = []
    for k, c in enumerate(comuni):
        dens = round(c["population"] / c["area_km2"], 1) if c["population"] is not None and c["area_km2"] else None
        rows.append([c["geoid"], c["name"], c["state"], c["population"], c["area_km2"], dens, c["income"],
                     c["median_age"], c["over65"], c["foreign_born"], c["growth"], land["forest"][k],
                     land["crop"][k], land["developed"][k], c["sll"], c["cell"],
                     c["low_income"], c["graduates_25_64"], c["employment_25_64"], c["broadband"], c["commute"],
                     c["home_m2"], c["rent_m2"], c["hospital_emigration"], c["wellbeing"], c["faith"],
                     c["homeownership"],
                     round((c.get("gdp") or {}).get("TOTAL", 0) * 1e6) if c.get("gdp") else None])
    write_web("counties.json", {
        "vintage": pop_payload["vintage"],
        "fields": [{"key": k, "label": lab, "format": fmt, "unit": unit, "higher_is": hi, "source": src, "description": d}
                   for k, lab, fmt, unit, hi, src, d in fields],
        "columns": [f[0] for f in fields],
        "rows": rows,
    })
