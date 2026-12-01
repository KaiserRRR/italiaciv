"""Yields (the strategy-game outputs on city banners) and the economic profile shared by cities, regions and the
nation.

Workers by industry (counted where they work) and GDP come from Eurostat's regional accounts by province (NUTS 3,
latest complete year); each comune gets its province's figures in proportion to its residents (comuni.py), and a city
or region adds up its comuni. Provinces are the finest official level for these figures in Italy, so a city's yields
and GDP are estimates: `gdp_estimated` lists every industry.
"""

from __future__ import annotations

# NACE groups of the Eurostat regional accounts -> the industry keys of the US contract (icons, labels)
INDUSTRIES = {
    "agriculture": (["A"], "Agricoltura, silvicoltura e pesca"),
    "manufacturing": (["C"], "Attività manifatturiere"),
    "utilities": (["B-E", "-C"], "Estrazione, energia, acqua e rifiuti"),
    "construction": (["F"], "Costruzioni"),
    "retail": (["G-I"], "Commercio, trasporti, alloggio e ristorazione"),
    "information": (["J"], "Informazione e comunicazione"),
    "finance": (["K"], "Attività finanziarie e assicurative"),
    "real_estate": (["L"], "Attività immobiliari"),
    "professional": (["M_N"], "Attività professionali, scientifiche e tecniche; servizi di supporto"),
    "public_admin": (["O-Q"], "Pubblica amministrazione, istruzione e sanità"),
    "arts": (["R-U"], "Arte, intrattenimento e altri servizi"),
}

SOURCE_NOTE = (" Eurostat regional accounts by province (employed persons where they work, latest complete year), "
               "shared out to comuni by residents: an estimate below the province.")
YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "workers",
     "industries": ["agriculture"], "description": "Workers in agriculture, forestry and fishing (NACE A)." + SOURCE_NOTE},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Production", "color": "#d9823b",
     "unit": "workers", "industries": ["manufacturing", "utilities", "construction"],
     "description": "Workers in industry (mining, manufacturing, energy, water: NACE B-E) and construction (F)." + SOURCE_NOTE},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Gold", "color": "#f2c94c", "unit": "eur",
     "industries": [], "description": "Gross domestic product at current market prices, euro per year (Eurostat, by "
     "province), shared out to comuni by residents: an estimate below the province."},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Science", "color": "#4fa3e0", "unit": "workers",
     "industries": ["information", "professional"],
     "description": "Workers in information and communication (NACE J) and in professional, scientific, technical and "
     "support services (M-N; the accounts do not separate research from support services)." + SOURCE_NOTE},
    {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Culture", "color": "#b07ce0", "unit": "workers",
     "industries": ["arts"], "description": "Workers in arts, entertainment, recreation and other services (NACE R-U; "
     "broader than the US arts sector)." + SOURCE_NOTE},
]


def _sum_codes(rec: dict | None, codes: list[str]) -> float | None:
    if not rec:
        return None
    total, seen = 0.0, False
    for c in codes:
        sign = -1 if c.startswith("-") else 1
        v = rec.get(c.lstrip("-"))
        if v is not None:
            total += sign * v
            seen = True
    return total if seen else None


def industries_of(members: list[dict], field: str, scale: float) -> dict[str, float | None]:
    out = {}
    for key, (codes, _) in INDUSTRIES.items():
        vals = [_sum_codes(c.get(field), codes) for c in members]
        vals = [v for v in vals if v is not None]
        out[key] = round(sum(vals) * scale) if vals else None
    return out


def pop_series(members: list[dict], years: list[int]) -> dict | None:
    """{year: residents at 1 January} summed over the comuni (older years restated on today's comuni, see
    comuni.restate); a year is null when a member comune has no figure for it. None when no year is complete."""
    out = {}
    geoids = {c["geoid"] for c in members}
    for k, y in enumerate(years):
        # a comune carved out of another member counted inside it before it existed: zero, not unknown
        vals = [(c.get("series") or [None] * len(years))[k] if not (c.get("split_from") in geoids and
                (c.get("series") or [None] * len(years))[k] is None) else 0 for c in members]
        out[str(y)] = None if any(v is None for v in vals) else sum(vals)
    return out if any(v is not None for v in out.values()) else None


AVERAGED = [  # (output key, _comuni field, decimals)
    ("home_value", "home_m2", 0), ("median_rent", "rent_m2", 2), ("low_income", "low_income", 4),
    ("graduates", "graduates_25_64", 4), ("employment_rate", "employment_25_64", 4),
    ("broadband", "broadband", 4), ("commute", "commute", 1),
]


def wmean(members: list[dict], key: str, nd: int):
    have = [(c[key], c["population"]) for c in members if c.get(key) is not None and c.get("population")]
    w = sum(p for _, p in have)
    if not w:
        return None
    v = sum(x * p for x, p in have) / w
    return round(v) if nd == 0 else round(v, nd)


def unemployment(members: list[dict], pop) -> float | None:
    """Looking for work ÷ labour force, residents 25-64 (ISTAT census 2024), when the comuni with the figure hold at
    least 95% of the group's residents."""
    have = [c for c in members if c.get("labour_force") and c.get("unemployed") is not None]
    if not have or not pop or sum(c["population"] or 0 for c in have) < 0.95 * pop:
        return None
    return round(sum(c["unemployed"] for c in have) / sum(c["labour_force"] for c in have), 4)


def economy(members: list[dict], base_year_ok: bool = True, gdp_year: int | None = None) -> dict:
    """Economic profile of a group of comuni (records from _comuni): same keys as the US contract, null where
    Italy has no figure yet. `median_income` holds the declared income per taxpayer (IRPEF), see the lens."""
    pop = sum(c["population"] or 0 for c in members) or None
    tax = sum(c["taxpayers"] or 0 for c in members if c["income_total"] is not None)
    inc = sum(c["income_total"] for c in members if c["income_total"] is not None and c["taxpayers"])
    jobs = industries_of(members, "emp", 1000)
    gdp_vals = [(c.get("gdp") or {}).get("TOTAL") for c in members]
    gdp = round(sum(v for v in gdp_vals if v is not None) * 1e6) if any(v is not None for v in gdp_vals) else None
    yields = {}
    for y in YIELDS:
        if y["key"] == "gold":
            yields["gold"] = gdp
        else:
            vals = [jobs[k] for k in y["industries"]]
            yields[y["key"]] = None if any(v is None for v in vals) else sum(vals)
    with_base = [c for c in members if c["growth"] is not None and c["population"]]
    # growth_pop: residents now within the comune's borders of the first year (a comune carved out since included)
    now = sum(c.get("growth_pop") or c["population"] for c in with_base)
    then = sum((c.get("growth_pop") or c["population"]) / (1 + c["growth"]) for c in with_base)
    return {
        "population": pop,
        "yields": yields,
        "jobs": jobs,
        "employed": round(sum((c.get("emp") or {}).get("TOTAL", 0) for c in members) * 1000) or None,
        "median_income": round(inc / tax) if tax else None,

        "unemployment": unemployment(members, pop),
        "rent_burden": None,
        "gdp": gdp,
        "gdp_year": gdp_year,
        "gdp_by_industry": industries_of(members, "gva", 1e6),
        "gdp_undisclosed": None,
        "gdp_estimated": list(INDUSTRIES),
        "growth": round(now / then - 1, 4) if then and base_year_ok else None,
        # resident-weighted means of the comuni that have the figure (None when none has it)
        **{k: wmean(members, src, nd) for k, src, nd in AVERAGED},
        "over65": round(sum(c["over65"] * c["population"] for c in members if c["over65"] is not None) / pop, 4) if pop else None,
        "foreign_born": round(sum(c["foreign_born"] * c["population"] for c in members if c["foreign_born"] is not None) / pop, 4) if pop else None,
    }
