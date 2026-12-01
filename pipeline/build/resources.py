"""Tile resources: Italy's real power plants, oil and gas concessions and large reservoirs, placed on the hex map.

As in the American original, only meaningful sites: each type has a size threshold, stated in its description and
scaled to Italy (5 km hexes, plants far smaller than American ones). Power plants come from the JRC Open Power
Plants Database (ENTSO-E units, about 2019): thermal, hydro and pumped-storage plants count one by one, wind, solar
and geothermal units are summed per hex first. The JRC gives Italian wind farms no position, so each one is placed
at the centre of the comune its name refers to, and left out when the name names no comune (or an ambiguous one).

Oil and gas are the UNMIG production concessions, one site per concession at the centre of its outline (offshore
ones on the nearest coast hex), valued by the year's production. Reservoirs are the MIT large dams by design volume.

Mines are the active mines of the ISPRA GeMMA register, one icon per mine, grouped by the first mineral of the
concession and valued by the area of the concession (hectares): no production is published per site.

Batteries are the grid-scale storage plants mapped in OpenStreetMap: a partial list, one icon per plant, valued by
the stated power in MW (no value where the mapper gave none), with no size threshold.

Each item carries its region (`state`) and the local labour system of its hex (`cbsa`); `summary` totals the mapped
sites per type, nationally and per region. `types` is in rank order, the frontend's tie-break when icons collide.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import defaultdict

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .luoghi import Locator
from .siti import comune_at

REQUIRES = ["_world", "_comuni", "istat_confini", "jrc_ppdb", "unmig_idrocarburi", "mit_dighe", "ispra_miniere", "osm_batterie"]
PRODUCES = ["resources.json"]

# --- thresholds (MW = JRC/ENTSO-E installed capacity) ------------------------------------------------------------
PLANT_MIN = {"hydro": 50, "coal": 300, "gas": 400, "pumped_storage": 100}  # single plants, by fuel
CLUSTER_MIN = {"wind": 50, "solar": 20, "geothermal": 40}  # summed per hex
GAS_MIN = 10  # million Sm³ a year, per concession
OIL_MIN = 10_000  # tonnes a year, per concession
RESERVOIR_MIN = 20  # million m³ of design volume
OFFSHORE_RINGS = 8  # offshore concessions snap to Italian land up to this many hexes away (about 70 km)

ENERGY_SRC = "jrc_ppdb"
JRC_NOTE = ("Capacity is the installed capacity ENTSO-E lists for each unit, as compiled by the JRC (data of about "
            "2019): plants opened since are missing, and plants closed or converted since (several coal plants) may "
            "still be shown.")
ONE_ICON = ("A plant that qualifies under several fuels is shown once, as its largest qualifying fuel; the tooltip "
            "lists its other fuels.")
CLUSTER = "Units are summed per hex (parks are often listed as several units)."
FUEL_OF = {"Fossil Gas": "gas", "Fossil gas": "gas", "Fossil Hard coal": "coal", "Hydro Water Reservoir": "hydro",
           "Hydro Run-of-river and poundage": "hydro", "Hydro Pumped Storage": "pumped_storage",
           "Geothermal": "geothermal", "Wind Onshore": "wind", "Wind Offshore": "wind", "Solar": "solar",
           "Fossil Oil": "oil", "Fossil Coal-derived gas": "coal-derived gas", "Biomass": "biomass", "Waste": "waste",
           "Other": "other"}
PLANT_TYPE = {"coal": "coal_plant", "gas": "gas_plant"}
# Coal plants in the JRC list (about 2019) that no longer run, by normalised JRC name. Sources: ANSA 20/04/2026 «In
# Italia 4 centrali a carbone, solo 2 in servizio in Sardegna»; Il Post 10/01/2026 (Brindisi and Civitavecchia off
# since 31/12/2025, kept in cold reserve); Fusina and La Spezia closed in 2020, Monfalcone in January 2025. Only
# Sulcis and Fiume Santo (Sardinia) still run.
COAL_CLOSED = {"BRINDISI SUD CE", "TORREVAL NORD", "FUSINA T", "SPEZIA", "SPEZIA CENTR", "MONFALCONE"}
NUTS2 = {"ITC1": "PIE", "ITC2": "VDA", "ITC3": "LIG", "ITC4": "LOM", "ITH1": "TAA", "ITH2": "TAA", "ITH3": "VEN",
         "ITH4": "FVG", "ITH5": "EMR", "ITI1": "TOS", "ITI2": "UMB", "ITI3": "MAR", "ITI4": "LAZ", "ITF1": "ABR",
         "ITF2": "MOL", "ITF3": "CAM", "ITF4": "PUG", "ITF5": "BAS", "ITF6": "CAL", "ITG1": "SIC", "ITG2": "SAR"}
# Comune names that are also ordinary words in plant names ("Rocca Rossa", "Ponte Albanito", "Lago Arancio"):
# never used to place a plant.
GENERIC_PLACES = {"ROSSA", "FOSSA", "CONTRADA", "LAGO", "PONTE", "COZZO", "TAVERNA", "SPINA", "GUARDIA"}
DAM_USE = {"Idroelettrico": "idroelettrico", "Irriguo": "irrigazione", "Potabile": "acqua potabile",
           "Industriale": "industriale", "Laminazione": "laminazione delle piene", "Nessun utilizzo attuale":
           "nessun utilizzo attuale", "Varie": "usi vari"}

# --- active mines (ISPRA GeMMA). Type texts and details are Italian here: the frontend has no translation for them.
MINERAL_IT = {"feldspar": "feldspato", "marl": "marna da cemento", "bentonite": "bentonite", "salt": "sale",
              "kaolin": "caolino", "talc": "talco", "fluorite": "fluorite", "olivine": "olivina", "clay": "argilla",
              "galena": "galena", "baryte": "barite"}
MINE_TYPE = ["feldspar", "marl", "bentonite", "salt", "kaolin", "talc", "fluorite", "olivine", "clay"]
MINE_COLOR = {"feldspar": "#d98a73", "marl": "#a39a86", "bentonite": "#8a6f4d", "salt": "#7fb6c8", "kaolin": "#c9bfa7",
              "talc": "#6fae8a", "fluorite": "#8a5fc2", "olivine": "#7a9a2e", "clay": "#b0643a"}
MINE_REGION = {"LOMBARDY": "LOMBARDIA", "PIEDMONT": "PIEMONTE", "SARDINIA": "SARDEGNA", "SICILY": "SICILIA",
               "TUSCANY": "TOSCANA"}
MINE_WORKING = {"surfaceMining": "a cielo aperto", "undergroundMining": "in sotterraneo"}
MINE_SRC = "ispra_miniere"
MINE_DESC = ("Miniere attive di {m} (ISPRA, banca dati GeMMA del Servizio Geologico d'Italia). Un'icona per "
             "miniera, a prescindere dalla taglia. Il valore è la superficie della concessione in ettari, non la "
             "produzione, che non è pubblicata per singolo sito; dove l'ISPRA non indica la superficie il valore manca. "
             "Se la concessione ha due minerali, la miniera sta sotto il primo.")

BATTERY_SRC = "osm_batterie"
BATTERY_DESC = ("Accumuli a batteria su scala di rete (storage) in Italia. Elenco PARZIALE: sono solo gli impianti "
                "mappati in OpenStreetMap dai volontari, perché Terna pubblica i totali nazionali dell'accumulo ma non "
                "l'elenco degli impianti con la posizione; gli impianti non mappati mancano. Un'icona per impianto, "
                "senza soglia minima. Il valore è la potenza in MW indicata su OpenStreetMap; dove nessuno l'ha "
                "indicata il valore manca. Dati © OpenStreetMap contributors (ODbL).")


def _t(id, name, category, emoji, color, unit, description, source):
    return {"id": id, "name": name, "category": category, "emoji": emoji, "icon": f"r-{id}", "color": color,
            "unit": unit, "description": description, "source": source}


def make_types(wind_note: str) -> list[dict]:
    return [
        _t("hydro", "Hydroelectric plant", "energy", "💧", "#3fa7d6", "MW",
           f"Conventional hydro plants (reservoir or run-of-river) of at least {PLANT_MIN['hydro']} MW. Value is the "
           f"plant's capacity. {JRC_NOTE}", ENERGY_SRC),
        _t("coal_plant", "Coal power plant", "energy", "🏭", "#5a5a5a", "MW",
           f"Plants with at least {PLANT_MIN['coal']} MW of hard-coal capacity. Value is the whole plant's capacity. "
           f"{ONE_ICON} {JRC_NOTE}", ENERGY_SRC),
        _t("gas_plant", "Gas power plant", "energy", "⚡", "#f08a24", "MW",
           f"Plants with at least {PLANT_MIN['gas']} MW of natural-gas capacity. Value is the whole plant's capacity. "
           f"{ONE_ICON} {JRC_NOTE}", ENERGY_SRC),
        _t("geothermal", "Geothermal field", "energy", "♨️", "#d9534f", "MW",
           f"Geothermal capacity, shown where a hex totals at least {CLUSTER_MIN['geothermal']} MW. {CLUSTER} "
           f"{JRC_NOTE}", ENERGY_SRC),
        _t("pumped_storage", "Pumped-storage hydro", "energy", "🔄", "#2f7fb8", "MW",
           f"Pumped-storage plants of at least {PLANT_MIN['pumped_storage']} MW: grid batteries made of two "
           f"reservoirs. {JRC_NOTE}", ENERGY_SRC),
        _t("wind", "Wind farms", "energy", "🌬️", "#9fd8cb", "MW",
           f"Wind capacity, shown where a hex totals at least {CLUSTER_MIN['wind']} MW. {CLUSTER} {wind_note} "
           f"{JRC_NOTE}", ENERGY_SRC),
        _t("solar", "Solar farms", "energy", "☀️", "#ffc93c", "MW",
           f"Utility-scale solar capacity, shown where a hex totals at least {CLUSTER_MIN['solar']} MW. {CLUSTER} "
           "Only the few large parks ENTSO-E lists are included: rooftop and small ground-mounted solar, which make up "
           f"almost all of Italy's solar power, are not. {JRC_NOTE}", ENERGY_SRC),
        _t("battery", "Accumulo a batteria", "energy", "🔋", "#7bc96f", "MW", BATTERY_DESC, BATTERY_SRC),
        _t("oil", "Oil (concession)", "energy", "🛢️", "#3a2f2a", "t/yr",
           f"Production concessions that yielded at least {OIL_MIN:,} tonnes of crude oil in the year (UNMIG). Value is "
           "the concession's production; the icon sits at the centre of the concession's outline, offshore ones on "
           f"the nearest coast hex (up to {OFFSHORE_RINGS} hexes away). A concession is an administrative area, not "
           "the outline of the field.", "unmig_idrocarburi"),
        _t("gas", "Natural gas (concession)", "energy", "🔥", "#8fb3c9", "million Sm³/yr",
           f"Production concessions that yielded at least {GAS_MIN} million standard cubic metres of natural gas in "
           "the year (UNMIG). Value is the concession's production; the icon sits at the centre of the concession's "
           f"outline, offshore ones on the nearest coast hex (up to {OFFSHORE_RINGS} hexes away). A concession is an "
           "administrative area, not the outline of the field.", "unmig_idrocarburi"),
        _t("reservoir", "Large reservoir", "agri", "🌊", "#4f8fbf", "million m³",
           f"Large dams under national supervision whose reservoir holds at least {RESERVOIR_MIN} million m³ (design "
           "volume under law 584/1994, MIT), placed with the AINOP register. Volume is the design volume, not today's "
           "storage; the regulating dams of natural lakes (Salionze for Garda, Miorina for Maggiore, Olginate for "
           "Como...) count the lake's regulated volume.",
           "mit_dighe"),
        *(_t(m, MINERAL_IT[m].capitalize(), "mineral", "⛏️", MINE_COLOR[m], "ettari",
             MINE_DESC.format(m=MINERAL_IT[m]), MINE_SRC) for m in MINE_TYPE),
    ]


def _fmt(n: float) -> str:
    return f"{n:,.0f}"


def _it(x: float, nd: int = 0) -> str:
    """Italian digit grouping and decimal comma: 2.056.483 / 115,5."""
    return f"{x:,.{nd}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


# Details of plants, concessions and dams are written in Italian: the site shows them as they are.
FUEL_IT = {"gas": "gas", "coal": "carbone", "hydro": "idroelettrico", "pumped_storage": "pompaggio",
           "geothermal": "geotermico", "wind": "eolico", "solar": "solare", "oil": "olio combustibile",
           "coal-derived gas": "gas da carbone", "biomass": "biomasse", "waste": "rifiuti",
           "other": "altri combustibili"}


def _units(n: int) -> str:
    return f"{n} gruppo" if n == 1 else f"{n} gruppi"


def _years(y) -> str:
    return "" if not y else (f", in servizio dal {y[0]}" if y[0] == y[1] else
                             f", entrati in servizio tra il {y[0]} e il {y[1]}")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s).split())


SMALL = {"di", "del", "della", "dei", "degli", "delle", "da", "dal", "e", "in", "la", "le", "lo", "il", "sul", "sulla",
         "al", "alla", "a"}


def _recase(name: str) -> str:
    """ALL CAPS → 'Title case' with Italian particles lower-case ('LA CASELLA C.LE' → 'La Casella')."""
    name = re.sub(r"\s+C\.\s?LE$|^C\.\s?LE\s+|\s+CENTR$|\s+CENTRALE$", "", " ".join(name.replace("_", " ").split()),
                  flags=re.I)
    if not name.isupper() or re.match(r"^[A-G]\.C\s*\d", name):  # offshore concession codes stay as they are
        return name
    words = name.title().split()
    out = " ".join(w.lower() if k and w.lower() in SMALL else w.upper() if re.fullmatch(r"[IVX]+", w.upper()) and
                   len(w) > 1 else w for k, w in enumerate(words))
    return re.sub(r"\b(D|Dell|Dall|Sull|All|Nell)'", lambda m: m.group(1).lower() + "'", out)


class Places:
    """Comune names → map position, for plants the JRC lists without coordinates."""

    def __init__(self, comuni: list[dict], vocabulary: set[str]):
        self.by = defaultdict(list)
        for c in comuni:
            self.by[_norm(c["name"])].append(c)
        self.names = sorted((n for n in self.by if len(n) >= 4 and n not in GENERIC_PLACES), key=len, reverse=True)
        self.vocab = vocabulary

    def repair(self, name: str) -> str:
        """Put back accented letters the JRC file lost ('Buddus�' → 'Buddusò') from the comuni's own words."""
        def fix(m):
            pat = re.compile(re.escape(m.group(0)).replace("�", "[àèéìòù]"), re.I)
            hits = {w for w in self.vocab if pat.fullmatch(w)}
            return hits.pop() if len(hits) == 1 else m.group(0).replace("�", "")
        return re.sub(r"\w*�\w*", fix, name)

    def find(self, name: str, region: str | None) -> dict | None:
        """The comune named in `name`: the earliest name in the text (longest first at the same place), unique in
        Italy or in `region`; None when none is named or the name is ambiguous."""
        text = f" {_norm(name)} "
        text = text.replace(" S ", " SAN ")
        best = None
        for cand in self.names:
            pos = text.find(f" {cand} ")
            if pos >= 0 and (best is None or pos < best[0]):
                best = (pos, cand)
        if not best:
            return None
        found = self.by[best[1]]
        if region:
            found = [c for c in found if c["state"] == region] or found
        return found[0] if len(found) == 1 else None


def _item(type_id, name, at, value, detail, state=None):
    return {"type": type_id, "name": name, "x": at["x"], "y": at["y"], "cell": at["cell"], "value": value,
            "detail": detail, "_state": state}


def power_plants(loc: Locator, places: Places, region_name: dict) -> tuple[list[dict], str]:
    units = load_interim("jrc_ppdb")["units"]
    plants = defaultdict(list)
    for u in units:
        if u["mw"]:
            plants[u["plant"]].append(u)
    singles = defaultdict(list)  # (type, cell, name) → [(plant record)]
    clusters = defaultdict(list)  # (category, cell) → [plant records]
    unplaced = defaultdict(float)
    geocoded = defaultdict(float)
    unplaced_names = []
    moved_by_wri = []  # km between the JRC and WRI positions of plants both place
    for pid, us in plants.items():
        fuels = defaultdict(lambda: {"mw": 0.0, "units": 0, "years": []})
        for u in us:
            f = fuels[FUEL_OF.get(u["type"], "other")]
            f["mw"] += u["mw"]
            f["units"] += 1
            if u["year"]:
                f["years"].append(u["year"])
        fuels = dict(sorted(fuels.items(), key=lambda kv: -kv[1]["mw"]))
        name = places.repair(us[0]["plant_name"])
        region = NUTS2.get(us[0]["nuts2"] or "")
        main = next(iter(fuels))
        # The JRC's position, else WRI's for the same name (also when the JRC point is off the map). Geothermal is
        # the exception: the JRC puts most Tuscan units in other regions (Lombardy, Piedmont, the Marche...), WRI
        # at the fields, so WRI comes first there. Elsewhere neither source is better (each misplaces a few plants
        # the other has right).
        jrc = [(u["lon"], u["lat"], u["mw"]) for u in us if u["lat"] is not None]
        wri = [(u["wri_lon"], u["wri_lat"], u["mw"]) for u in us if u.get("wri_lat") is not None]
        at, how = None, None
        for pos in ([wri, jrc] if main == "geothermal" else [jrc, wri]):
            if pos:
                w = sum(p[2] for p in pos)
                at = loc.place(sum(p[0] * p[2] for p in pos) / w, sum(p[1] * p[2] for p in pos) / w)
                if at:
                    if pos is wri and jrc:
                        moved_by_wri.append(math.dist(loc.proj(*jrc[0][:2]), loc.proj(*wri[0][:2])) * 0.2)
                    break
        if at is None and not jrc and not wri:
            c = places.find(name, region)
            at = loc.at_cell(c["cell"], c["x"], c["y"]) if c and c.get("cell") is not None and c["cell"] >= 0 else None
            how = c["name"] if at else None
        if at is None:
            unplaced[main] += sum(u["mw"] for u in us)
            if sum(u["mw"] for u in us) >= 40:
                unplaced_names.append(f"{name} ({main} {_fmt(sum(u['mw'] for u in us))} MW)")
            continue
        if how:
            geocoded[main] += sum(u["mw"] for u in us)
        rec = {"name": name, "at": at, "fuels": fuels, "region": region, "comune": how}
        fuel = next((k for k, f in fuels.items() if k in PLANT_MIN and f["mw"] >= PLANT_MIN[k]), None)
        if fuel:
            singles[(PLANT_TYPE.get(fuel, fuel), at["cell"], _norm(name))].append((rec, fuel))
        for cat in CLUSTER_MIN.keys() & fuels.keys():
            clusters[(cat, at["cell"])].append(rec)

    items = []
    dropped_coal = []
    for (t, cell, _), group in singles.items():
        group.sort(key=lambda g: -g[0]["fuels"][g[1]]["mw"])
        lead, fuel = group[0]
        mw = sum(sum(f["mw"] for f in g[0]["fuels"].values()) for g in group)
        n_units = sum(g[0]["fuels"][fuel]["units"] for g in group)
        years = [y for g in group for y in g[0]["fuels"][fuel]["years"]]
        others = defaultdict(float)
        for g in group:
            for k, v in g[0]["fuels"].items():
                if k != fuel:
                    others[k] += v["mw"]
        also = [f"{FUEL_IT.get(k, k)} {_it(v)} MW" for k, v in sorted(others.items(), key=lambda kv: -kv[1]) if v >= 1]
        region = region_name.get(lead["at"]["state"], lead["at"]["state"])
        detail = (f"{_units(n_units)}{_years([min(years), max(years)] if years else None)}, {region}"
                  + (f"; anche {', '.join(also)}" if also else ""))
        if t == "coal_plant" and _norm(lead["name"]) in COAL_CLOSED:
            dropped_coal.append(lead["name"])
            continue
        items.append(_item(t, _recase(lead["name"]), lead["at"], round(mw), detail))
    if dropped_coal:
        print(f"    coal plants left out as closed or shut down (COAL_CLOSED): {', '.join(dropped_coal)}")

    for (cat, cell), group in clusters.items():
        mw = sum(r["fuels"][cat]["mw"] for r in group)
        if mw < CLUSTER_MIN[cat]:
            continue
        group.sort(key=lambda r: -r["fuels"][cat]["mw"])
        lead = group[0]
        region = region_name.get(lead["at"]["state"], lead["at"]["state"])
        if len(group) == 1:
            name = _recase(lead["name"])
            years = lead["fuels"][cat]["years"]
            detail = f"{_units(lead['fuels'][cat]['units'])}{_years([min(years), max(years)] if years else None)}, {region}"
        else:
            name = f"{_recase(lead['name'])} (+{len(group) - 1})"
            detail = (f"{len(group)} impianti, tra cui {_recase(lead['name'])} ({_it(lead['fuels'][cat]['mw'])} MW), "
                      + ", ".join(_recase(r["name"]) for r in group[1:4]) + (" e altri" if len(group) > 4 else "")
                      + f"; {region}")
        placed_by = sorted({r["comune"] for r in group if r["comune"]})
        if placed_by:
            detail += f"; collocato nel comune indicato nel nome dell'impianto ({', '.join(placed_by)})"
        x = sum(r["at"]["x"] * r["fuels"][cat]["mw"] for r in group) / mw
        y = sum(r["at"]["y"] * r["fuels"][cat]["mw"] for r in group) / mw
        items.append(_item(cat, name, {**lead["at"], "x": x, "y": y}, round(mw), detail))

    wind_total = sum(sum(u["mw"] for u in us if FUEL_OF.get(u["type"]) == "wind") for us in plants.values())
    wind_named = geocoded.get("wind", 0)
    wind_note = (f"The JRC lists Italian wind farms without coordinates: each is placed at the centre of the comune "
                 f"its name refers to ({_fmt(wind_named)} of the {_fmt(wind_total)} MW listed); farms whose name names "
                 "no comune, or a name shared by several comuni, are left out.")
    print(f"    plants: {len(plants)}; placed by comune name: "
          + ", ".join(f"{k} {_fmt(v)} MW" for k, v in geocoded.items())
          + "; not placed: " + ", ".join(f"{k} {_fmt(v)} MW" for k, v in sorted(unplaced.items(), key=lambda kv: -kv[1])))
    print(f"    not placed, 40 MW and more (wind not listed): "
          f"{[n for n in unplaced_names if '(wind' not in n]}")
    far = sorted(moved_by_wri, reverse=True)
    print(f"    WRI position used for plants the JRC also places: {len(far)}, of which "
          f"{sum(1 for d in far if d > 10)} more than 10 km from the JRC point (max {far[0] if far else 0:.0f} km)")
    return items, wind_note


def _centroid(ring: list) -> tuple[float, float]:
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        f = x0 * y1 - x1 * y0
        a += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    if not a:
        return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    return cx / (3 * a), cy / (3 * a)


def _region_abbr(name: str | None, by_name: dict) -> str | None:
    return by_name.get(_norm((name or "").split("/")[0]).replace(" ", "")) if name else None


def _holders(hs: list[dict]) -> str:
    if not hs:
        return ""
    def name(h):  # '(r.u.)' marks the holder that represents the others
        return re.sub(r"\s*\(r\.u\.\)", "", h["name"]).strip()
    if len(hs) == 1:
        return name(hs[0])
    return ", ".join(f"{name(h)} {h['share']:g}%" if h["share"] is not None else name(h) for h in hs)


def _amount(v: float, kind: str) -> str:
    return f"{_it(v, 1)} mln Sm³" if kind == "gas" else f"{_it(v)} t"


def concessions(loc: Locator, by_name: dict) -> list[dict]:
    src = load_interim("unmig_idrocarburi")
    year = src["year"]
    items, off_map = [], []
    for t in src["titles"]:
        if not (t["kind"] and "Concessione" in t["kind"]) or not t["rings"]:
            continue
        prod = t.get("production") or {}
        gas = (prod.get("gas_sm3") or {}).get(str(year))
        oil = (prod.get("oil_kg") or {}).get(str(year))
        kinds = []
        if gas is not None and gas / 1e6 >= GAS_MIN:
            kinds.append(("gas", round(gas / 1e6, 1)))
        if oil is not None and oil / 1e3 >= OIL_MIN:
            kinds.append(("oil", round(oil / 1e3)))
        if not kinds:
            continue
        ring = max(t["rings"], key=len)
        lon, lat = _centroid(ring)
        at = loc.place(lon, lat)
        offshore = at is None or loc.owner[loc.grid.cell_at(*loc.proj(lon, lat))] < 0
        if at is None:
            at = loc.place(lon, lat, rings=OFFSHORE_RINGS)
        if at is None:
            off_map.append(t["name"])
            continue
        regions = sorted((r for r in t["regions"] if r["km2"]), key=lambda r: -r["km2"])
        filed = _region_abbr(regions[0]["name"], by_name) if regions else None
        for kind, value in kinds:
            other = [k for k in kinds if k[0] != kind]
            prev = (prod.get("gas_sm3" if kind == "gas" else "oil_kg") or {}).get(str(year - 1))
            prev_v = None if prev is None else (round(prev / 1e6, 1) if kind == "gas" else round(prev / 1e3))
            # the value shown is the year's production: the detail names that year, then the one before
            detail = (f"Concessione di coltivazione{' ' + t['code'] if t['code'] else ''}"
                      + (f", conferita nel {t['year']}" if t["year"] else "")
                      + (f"; {_holders(t['holders'])}" if t["holders"] else "")
                      + (f"; {_it(t['area_km2'])} km²" if t["area_km2"] else "")
                      + f"; produzione {year}: {_amount(value, kind)}"
                      + (f" ({year - 1}: {_amount(prev_v, kind)})" if prev_v is not None else "")
                      + (f"; anche {_amount(other[0][1], other[0][0])} di "
                         f"{'gas' if other[0][0] == 'gas' else 'petrolio'}" if other else "")
                      + (f"; in mare{' (' + t['zone'] + ')' if t.get('zone') and t['zone'].startswith('Zona') else ''}"
                         ", mostrata sull'esagono costiero più vicino" if offshore else ""))
            items.append(_item(kind, _recase(t["name"]), at, value, detail, filed))
    if off_map:
        print(f"    ! {len(off_map)} producing concessions too far offshore to place: {off_map}")
    return items


def reservoirs(loc: Locator, by_name: dict) -> list[dict]:
    items, missing = [], []
    for d in load_interim("mit_dighe")["dams"]:
        if d["volume_mm3"] is None or d["volume_mm3"] < RESERVOIR_MIN:
            continue
        filed = _region_abbr(d["region"], by_name)
        spots = [(p, loc.place(*p)) for p in d["points"]]
        spots = [s for s in spots if s[1]]
        if not spots:
            missing.append(d["name"])
            continue
        at = next((a for _, a in spots if a["state"] == filed), spots[0][1])
        built = (f", costruita nel {d['year_start']}-{d['year_end']}" if d["year_start"] and d["year_end"] and
                 d["year_start"] != d["year_end"] else f", completata nel {d['year_end']}" if d["year_end"] else "")
        use = DAM_USE.get(d["use"] or "", (d["use"] or "").lower() or "uso non indicato")
        detail = (f"{use.capitalize()}; diga alta {d['height_m']:g} m{built}".replace(".", ",")
                  + (f"; {d['province']}" if d["province"] else ""))
        items.append(_item("reservoir", _recase(d["name"]), at, round(d["volume_mm3"], 1), detail, filed))
    if missing:
        print(f"    ! {len(missing)} large reservoirs without a position: {missing}")
    return items


def _readable(text: str) -> str:
    """ISPRA writes many names in capitals and uses a backtick for the apostrophe: 'CASTELL`AZZARA' → "Castell'Azzara"."""
    def word(w: str, first: bool) -> str:
        if not w.isupper():
            return w
        if w.lower() in SMALL and not first:
            return w.lower()
        out = w.title()
        return out if first else re.sub(r"^(D|Dell|Dall|Sull|All|Nell|L)'", lambda m: m.group(1).lower() + "'", out)
    return " ".join(word(w, k == 0) for k, w in enumerate(text.replace("`", "'").split()))


def mines(loc: Locator, by_name: dict, official: dict, comune_name: dict) -> list[dict]:
    items, off_map = [], []
    for m in load_interim("ispra_miniere")["mines"]:
        minerals = [x.strip() for x in m["commodity"].split(",") if x.strip()]
        if not minerals or minerals[0] not in MINE_TYPE:
            raise ValueError(f"mineral not mapped for {m['name']}: {m['commodity']!r}")
        at = loc.place(m["lon"], m["lat"])
        if at is None:
            off_map.append(m["name"])
            continue
        region = _norm(m["region"]).replace(" ", "")
        filed = by_name.get(MINE_REGION.get(region, region).replace(" ", "")) or by_name.get(region)
        area = round(m["area_ha"], 1) if m["area_ha"] else None
        area = int(area) if area is not None and area == int(area) else area
        names = " e ".join(MINERAL_IT.get(x, x) for x in minerals) if len(minerals) < 3 else ", ".join(
            MINERAL_IT.get(x, x) for x in minerals)
        # ISPRA's comune field holds hamlets too ('Valbrutta', 'Podere Bechi'): the comune is the one holding the
        # point, unless ISPRA lists real comuni that include it (a concession across several comuni).
        listed = [official.get(_norm(c)) for c in m["comune"].split(",")]
        here = comune_name.get(comune_at(loc, *loc.proj(m["lon"], m["lat"])))
        if all(listed) and (here is None or here in listed):
            comune = ", ".join(listed)
        else:
            comune = here or ", ".join(official.get(_norm(c), _readable(c)) for c in m["comune"].split(","))
        prov = _readable(m["province"]) if m["province"] else ""
        detail = (f"{names.capitalize()}; comune di {comune}" + (f" ({prov})" if prov and prov.lower() != comune.lower() else "")
                  + f"; {MINE_WORKING.get(m['working'], 'tipo di coltivazione non indicato')}; "
                  + (f"concessione di {str(area).replace('.', ',')} ettari" if area else
                     "superficie della concessione non indicata"))
        items.append(_item(minerals[0], _readable(m["name"]), at, area, detail, filed))
    if off_map:
        print(f"    ! {len(off_map)} mines too far from Italian land to place: {off_map}")
    return items


def batteries(loc: Locator, comune_name: dict) -> list[dict]:
    items, off_map = [], []
    for b in load_interim("osm_batterie")["plants"]:
        at = loc.place(b["lon"], b["lat"])
        if at is None:
            off_map.append(b["osm"])
            continue
        name = b["name"] or (f"Accumulo di {b['operator']}" if b["operator"] else "Accumulo a batteria")
        mw = b["mw"]
        mw = int(mw) if mw is not None and mw == int(mw) else mw
        parts = [f"Gestore: {b['operator']}" if b["operator"] else "Gestore non indicato",
                 f"potenza {str(mw).replace('.', ',')} MW" if mw is not None else "potenza non indicata"]
        here = comune_at(loc, *loc.proj(b["lon"], b["lat"])) or at["county"]  # at["county"] rules the whole hex
        if comune_name.get(here):
            parts.append(f"comune di {comune_name[here]}")
        items.append(_item("battery", name, at, mw, "; ".join(parts)))
    if off_map:
        print(f"    ! {len(off_map)} batteries too far from Italian land to place: {off_map}")
    return items


def _settle(items: list[dict], grid) -> int:
    """Round x/y, and move any point whose rounded position is not in its cell (offshore or snapped sites,
    a cluster's mean point) to that cell's centre, so x/y and cell always agree. Returns how many moved."""
    moved = 0
    for it in items:
        x, y = round(it["x"], 1), round(it["y"], 1)
        if grid.cell_at(x, y) != it["cell"]:
            x, y = (round(v, 1) for v in grid.center(*grid.col_row(it["cell"])))
            moved += 1
        it["x"], it["y"] = x, y
    return moved


def locate(items: list[dict], loc: Locator) -> None:
    """`state`: the region the source files the site under when known (a concession's main region, a dam's region),
    else the region owning its cell. `cbsa`: the local labour system of the comune at the cell's centre."""
    for it in items:
        at = loc.at_cell(it["cell"], it["x"], it["y"])
        it["state"] = it.pop("_state", None) or at["state"]
        it["cbsa"] = at["cbsa"]


SUMMARY_NOTE = ("Totals of the mapped sites only: each type has a size threshold (see its description), so these are "
                "not a region's or Italy's full capacity or output. Oil and gas values are the year's production of "
                "the mapped concessions; reservoir values are design volumes.")


def summarize(items: list[dict], types: list[dict]) -> dict:
    """National and per-region {type: {count, value, unit}} over the mapped items."""
    def blank(t):
        return {"count": 0, "value": 0, "unit": t["unit"]}

    by_id = {t["id"]: t for t in types}
    national = {t["id"]: blank(t) for t in types}
    states: dict[str, dict] = {}
    for it in items:
        t = by_id[it["type"]]
        rows = [national[t["id"]]]
        if it["state"]:
            rows.append(states.setdefault(it["state"], {}).setdefault(t["id"], blank(t)))
        for row in rows:
            row["count"] += 1
            if it["value"] is not None:
                row["value"] += it["value"]
    for row in [*national.values(), *(r for st in states.values() for r in st.values())]:
        row["value"] = round(row["value"], 1) if row["unit"].startswith("million") else round(row["value"])
    return {"note": SUMMARY_NOTE, "national": national, "states": dict(sorted(states.items()))}


def build() -> None:
    loc = Locator()
    comuni = load_interim("_comuni")["comuni"]
    regions = load_interim("istat_confini")["states"]
    region_name = {s["abbr"]: s["name"] for s in regions}
    by_name = {_norm(s["name"]).replace(" ", ""): s["abbr"] for s in regions}
    vocab = {w for c in comuni for w in re.findall(r"\w+", c["name"])} | {"località", "Società"}
    places = Places(comuni, vocab)

    plants, wind_note = power_plants(loc, places, region_name)
    comune_name = {c["geoid"]: c["name"] for c in comuni}
    items = plants + concessions(loc, by_name) + reservoirs(loc, by_name) + mines(
        loc, by_name, {_norm(c["name"]): c["name"] for c in comuni}, comune_name)
    items += batteries(loc, comune_name)
    all_types = make_types(wind_note)
    rank = {t["id"]: i for i, t in enumerate(all_types)}
    items.sort(key=lambda it: (rank[it["type"]], -(it["value"] or 0)))
    moved = _settle(items, loc.grid)
    locate(items, loc)
    present = {it["type"] for it in items}
    types = [t for t in all_types if t["id"] in present]
    write_web("resources.json", {"types": types, "items": items, "summary": summarize(items, types)})
    counts = defaultdict(int)
    values = defaultdict(float)
    for it in items:
        counts[it["type"]] += 1
        values[it["type"]] += it["value"] or 0
    print("    " + ", ".join(f"{t['id']} {counts[t['id']]} ({_fmt(values[t['id']])} {t['unit']})" for t in all_types))
    mw = sum(v for k, v in values.items() if all_types[rank[k]]["unit"] == "MW")
    print(f"    {len(items)} items, {_fmt(mw)} MW mapped; {moved} sat off their land hex and were moved to its centre")


ENERGY_NOTE = ("Only the power plants and the wind, solar and geothermal clusters mapped as resources, each above its "
               "type's size threshold (e.g. gas plants of 400 MW or more), are counted, from ENTSO-E data of about "
               "2019: this is not the region's total generating capacity (rooftop and small solar, small hydro and most "
               "wind are missing). Battery storage counts only the plants mapped in OpenStreetMap (a partial list).")


def energy_by_state() -> dict[str, dict] | None:
    """abbr → {unit, total, by_type, sites, note} summed from resources.json items of every MW type
    (regions without a mapped site get zeros under "", the default row); None if resources.json is not built."""
    path = WEB_DATA / "resources.json"
    if not path.exists():
        return None
    res = json.loads(path.read_text(encoding="utf-8"))
    mw_types = [t["id"] for t in res["types"] if t["unit"] == "MW"]
    mw: dict[str, dict] = {}
    sites: dict[str, dict] = {}
    for it in res["items"]:
        if it["type"] in mw_types and it.get("state"):
            mw.setdefault(it["state"], dict.fromkeys(mw_types, 0))[it["type"]] += it["value"] or 0
            sites.setdefault(it["state"], dict.fromkeys(mw_types, 0))[it["type"]] += 1
    out = {}
    for abbr in ["", *mw]:
        by_type = {k: round(v) for k, v in mw.get(abbr, dict.fromkeys(mw_types, 0)).items()}
        out[abbr] = {"unit": "MW", "total": sum(by_type.values()), "by_type": by_type,
                     "sites": sites.get(abbr, dict.fromkeys(mw_types, 0)), "note": ENERGY_NOTE}
    return out


def check(web_dir) -> list[tuple[str, str]]:
    path = web_dir / "resources.json"
    if not path.exists():
        return [("NOTE", "resources.json not built")]
    res = json.loads(path.read_text(encoding="utf-8"))
    out = []
    ids = {t["id"] for t in res.get("types", [])}
    keys = {"type", "name", "x", "y", "cell", "value", "detail", "state", "cbsa"}
    bad = [i for i, it in enumerate(res.get("items", [])) if set(it) != keys or it["type"] not in ids]
    out.append(("FAIL" if bad else "PASS", f"resources: {len(res.get('items', []))} items, "
                f"{len(bad)} with wrong keys or unknown type"))
    world = web_dir / "world.json"
    if world.exists():
        g = json.loads(world.read_text(encoding="utf-8")).get("grid", {})
        n = g.get("cols", 0) * g.get("rows", 0)
        off = [it for it in res["items"] if not (0 <= it["cell"] < n)] if n else []
        out.append(("FAIL" if off else "PASS", f"resources: {len(off)} items outside the grid"))
    missing = ids - set(res.get("summary", {}).get("national", {}))
    out.append(("FAIL" if missing else "PASS", f"resources: summary.national lacks {sorted(missing) or 'no type'}"))
    return out
