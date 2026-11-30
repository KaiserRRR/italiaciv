"""Cities = the 515 local labour systems (SLL 2021), the Italian counterpart of US metro areas; plus nation.json.

A city's comuni are those whose centre lies in the SLL outline (SLL 2021 uses the comuni of 2021; comuni merged
since then fall wholly inside one system). The banner sits on the principal comune (the one the system is named
after, else its most populous) and its footprint is every hex where more than half of the lattice points fall in
the city's comuni.
"""

from __future__ import annotations

import math
import unicodedata

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web
from .hexutil import free_cell, nearest_land
from .yields import INDUSTRIES, YIELDS, economy, pop_series

REQUIRES = ["_world", "_comuni", "istat_sll", "eurostat_conti"]
PRODUCES = ["cities.json", "nation.json"]

CAPITAL = "Roma"
METRO_MIN_POP = 100_000  # "metro" (big banner) vs smaller systems, like the US metro/micro split
PEERS = 5
RANK_KEYS = ["population", "growth", "income"] + [y["key"] for y in YIELDS]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def display_name(sll_name: str, p: dict) -> str:
    """ISTAT writes system names in capitals; use the principal comune's spelling when it is the namesake."""
    if norm(sll_name) == norm(p["name"]) or any(norm(part) == norm(sll_name) for part in p["name"].split("/")):
        return p["name"].split("/")[0]
    small = {"di", "del", "della", "dei", "delle", "d'", "in", "nel", "nell'", "sul", "sulla", "al", "e"}
    words = sll_name.lower().split(" ")
    out = [w if (k and w in small) else w[:1].upper() + w[1:] for k, w in enumerate(words)]
    return " ".join(out).replace("'", "'")


def principal(name: str, members: list[dict]) -> dict:
    """The comune a system is named after ("Reggio nell'Emilia", "Bolzano/Bozen"…), else its most populous."""
    keys = {norm(p) for p in name.replace("-", "/").split("/")}
    named = [c for c in members if norm(c["name"]) in keys or any(norm(p) in keys for p in c["name"].split("/"))]
    pool = named or members
    return max(pool, key=lambda c: c["population"] or 0)


def add_ranks(cities: list[dict]) -> None:
    def value(c, key):
        if key == "income":
            return c.get("median_income")
        if key in ("population", "growth"):
            return c.get(key)
        return c["yields"].get(key)

    for c in cities:
        c["ranks"] = {}
    for key in RANK_KEYS:
        have = sorted((c for c in cities if value(c, key) is not None), key=lambda c: -value(c, key))
        for r, c in enumerate(have, 1):
            c["ranks"][key] = r
        for c in cities:
            c["ranks"].setdefault(key, None)
    for i, c in enumerate(cities):
        lp = math.log(c["population"])
        near = sorted((abs(math.log(o["population"]) - lp), j) for j, o in enumerate(cities) if j != i)
        c["peers"] = [cities[j]["id"] for _, j in near[:PEERS]]


def provincial_capitals(comuni: list) -> set:
    """Geoids of the comuni a province is named after ("Barletta-Andria-Trani" → three, "Monza e della Brianza" →
    Monza), each inside its own province."""
    import re
    by: dict[str, list] = {}
    for c in comuni:
        by.setdefault(c["name"].lower(), []).append(c)
    out = set()
    for p in load_interim("istat_confini")["provinces"]:
        for part in re.split(r"\s*-\s*|\s+e\s+(?:della\s+)?", p["name"]):
            for c in by.get(part.strip().lower(), []):
                if c["province"] == p["code"]:
                    out.add(c["geoid"])
    return out


def build() -> None:
    world = load_interim("_world")
    data = load_interim("_comuni")
    comuni, hits, points = data["comuni"], data["hits"], data["points"]
    sll = {s["code"]: s for s in load_interim("istat_sll")["sll"]}
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    region_index = {fips: i for i, fips in enumerate(world["states"])}
    years = [data["base_year"], data["year"]]
    conti = load_interim_payload("eurostat_conti")
    gdp_year, conti_vintage = conti["data"]["gdp"]["year"], conti["vintage"]

    members: dict[str, list[int]] = {}
    for k, c in enumerate(comuni):
        if c["sll"]:
            members.setdefault(c["sll"], []).append(k)

    # footprint: hexes where more than half of the lattice points are in one system's comuni
    feet: dict[str, set[int]] = {}
    for i, h in enumerate(hits):
        if not h or owner[i] < 0:
            continue
        votes: dict[str, int] = {}
        for k, n in h:
            code = comuni[k]["sll"]
            if code:
                votes[code] = votes.get(code, 0) + n
        for code, n in votes.items():
            if 2 * n > points[i]:
                feet.setdefault(code, set()).add(i)

    capitals = provincial_capitals(comuni)
    cities = []
    for code, ks in members.items():
        ms = [comuni[k] for k in ks]
        if not any(c["population"] for c in ms):
            continue
        s = sll[code]
        p = principal(s["name"], ms)
        regions = sorted({c["state"] for c in ms}, key=lambda r: -sum(c["population"] or 0 for c in ms if c["state"] == r))
        econ = economy(ms, gdp_year=gdp_year)
        name = display_name(s["name"], p)
        # like the US metro titles (New York-Newark-Jersey City): the provincial capitals inside a system named after
        # another comune join its title, so Monza is found in Milano-Monza
        others = [c["name"] for c in sorted(ms, key=lambda c: -(c["population"] or 0))
                  if c["geoid"] in capitals and c["name"] != name]
        cities.append({
            "id": code, "name": name,
            "full": f"{'-'.join([name, *others])}, sistema locale del lavoro" if others else f"Sistema locale del lavoro di {name}",
            "principal_cities": [name, *others],
            "states": regions, "metro": econ["population"] >= METRO_MIN_POP, "capital": name == CAPITAL,
            "x": p["x"], "y": p["y"], "cell": p["cell"], "principal": p["geoid"],
            **econ, "growth_years": years,
            "counties": sorted(c["geoid"] for c in ms),
            "pop_series": pop_series(ms, data["series_years"]),
        })
    cities.sort(key=lambda c: -c["population"])

    # One banner per cell where possible: the bigger city keeps it, the smaller moves to a free neighbour.
    taken: set[int] = set()
    moved, shared = [], []
    for c in cities:
        region = region_index.get(next(cc["region"] for cc in comuni if cc["geoid"] == c["principal"]), -1)
        cell = c["cell"]
        if cell < 0 or owner[cell] < 0:
            cell = nearest_land(grid, owner, max(cell, 0), c["x"], c["y"], region)
        if cell in taken:
            alt = free_cell(grid, owner, taken, cell, c["x"], c["y"], region)
            if alt is None:  # dense coasts (Capri next to Sorrento): look a little further out
                alt = free_cell(grid, owner, taken, cell, c["x"], c["y"], region, max_rings=4)
            if alt is None:
                shared.append(c["name"])
            else:
                cell = alt
                moved.append(c["name"])
        taken.add(cell)
        c["cell"] = cell
        c["footprint"] = sorted(feet.get(c["id"], set()) | {cell})
    add_ranks(cities)
    print(f"    {len(cities)} cities ({sum(c['metro'] for c in cities)} over {METRO_MIN_POP:,} residents); "
          f"{len(moved)} banners moved to a free neighbouring hex, {len(shared)} still sharing a hex")
    print("    largest: " + ", ".join(f"{c['name']} {c['population']:,}" for c in cities[:8]))

    nation = economy(comuni, gdp_year=gdp_year)
    nation["growth_years"] = years
    nation["pop_series"] = pop_series(comuni, data["series_years"])
    write_web("cities.json", cities)
    write_web("nation.json", {
        "vintage": data["vintage"],
        "year": data["year"],
        "gdp_vintage": conti_vintage,
        "nation": nation,
        "yields": YIELDS,
        "industries": {k: label for k, (_, label) in INDUSTRIES.items()},
        "gdp_industries": {k: label for k, (_, label) in INDUSTRIES.items()},
    })
