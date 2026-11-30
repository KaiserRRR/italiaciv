"""Citizens: each city's mix of people for the City View's person icons (citizens.json, same contract as the US file).

Five rows per city (local labour system), each from the most detailed open Italian figure:

* workforce: employed people by occupation (ISCO-08 major groups) from the 2021 census, published by Eurostat only by
  region: a city gets its regions' mix, in proportion to its residents in each region. Every city of one region
  therefore has the same mix; the rule text says so.
* age: residents by single year of age at 1 January (ISTAT POSAS), summed over the city's comuni; median interpolated.
* commute: workers by means of transport, 2011 census commuting matrix (comuni of residence, restated on today's).
* education: residents 25-64 with at most lower secondary school, an upper secondary diploma, or a degree (ISTAT comune
  indicators 2023 as shares, applied to the comune's residents 25-64 from POSAS).
* nativity: residents born in Italy or abroad, 2021 census by province (Eurostat), shared out by residents.

Icon counts (`figures`) use largest-remainder rounding so each row adds up exactly. Category keys are the US ones where
the meaning carries over (the frontend draws figures and colours by key); labels say what they hold in Italy.
"""

from __future__ import annotations

import json
import math
import unicodedata

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_comuni", "istat_confini", "eurostat_censimento", "cities.json"]
PRODUCES = ["citizens.json"]

FIGURES = {"workforce": 20, "age": 10, "commute": 10}
SPECIALIST_HIGH = 1.5
SPECIALIST_LOW = 0.67
MIN_SHARE = 0.01
MAX_HIGH, MAX_LOW = 4, 2

GROUPS = {
    "workforce": [
        ("executive", "Legislatori, imprenditori e alta dirigenza", "c-executive", "ISCO-08 1"),
        ("engineer", "Professioni intellettuali, scientifiche e di elevata specializzazione", "c-engineer", "ISCO-08 2"),
        ("scholar", "Professioni tecniche", "c-scholar", "ISCO-08 3"),
        ("clerk", "Impiegati", "c-clerk", "ISCO-08 4"),
        ("service", "Professioni nelle attività commerciali e nei servizi (e forze armate)", "c-service", "ISCO-08 5 + 0"),
        ("farmer", "Agricoltori e operai specializzati dell'agricoltura e della pesca", "c-farmer", "ISCO-08 6"),
        ("builder", "Artigiani e operai specializzati", "c-builder", "ISCO-08 7"),
        ("maker", "Conduttori di impianti, operai di macchinari e conducenti", "c-maker", "ISCO-08 8"),
        ("laborer", "Professioni non qualificate", "c-laborer", "ISCO-08 9"),
    ],
    "age": [
        ("child", "Bambini e ragazzi (sotto i 18 anni)", "c-child", "POSAS 0-17"),
        ("young", "Giovani adulti (18-34)", "c-young", "POSAS 18-34"),
        ("midlife", "Età di mezzo (35-64)", "c-midlife", "POSAS 35-64"),
        ("elder", "Anziani (65 e più)", "c-elder", "POSAS 65+"),
    ],
    "commute": [
        ("drove_alone", "In auto, alla guida", "c-car", "mezzo 07"),
        ("carpool", "In auto, come passeggero", "c-carpool", "mezzo 08"),
        ("transit", "Treno, tram, metropolitana, autobus e corriere", "c-transit", "mezzi 01-06"),
        ("walk", "A piedi", "c-walk", "mezzo 12"),
        ("other", "Bicicletta, moto, scooter e altro", "c-bike", "mezzi 09, 10, 11"),
    ],
    "education": [
        ("less_than_hs", "Al massimo la licenza media", "c-edu0", "censimento 2024: nessun titolo, elementare, media"),
        ("high_school", "Diploma di scuola superiore", "c-edu1", "censimento 2024: diploma"),
        ("bachelors", "Laurea triennale", "c-edu3", "censimento 2024: laurea di primo livello"),
        ("graduate", "Laurea magistrale o dottorato", "c-edu4", "censimento 2024: laurea magistrale, a ciclo unico o dottorato"),
    ],
    "nativity": [
        ("born_in_state", "Nati in Italia", "c-local", "c_birth NAT"),
        ("foreign_born", "Nati all'estero", "c-immigrant", "c_birth FOR"),
    ],
}
ROW_LABELS = {
    "workforce": "Occupati per professione (censimento 2021, quota della regione)",
    "age": "Residenti per età (1° gennaio 2025)",
    "commute": "Lavoratori pendolari per mezzo di trasporto (censimento 2011)",
    "education": "Residenti di 25-64 anni per titolo di studio (censimento 2024)",
    "nativity": "Residenti per luogo di nascita (censimento 2021, quota della provincia)",
}
ISCO = {"executive": ["OC1"], "engineer": ["OC2"], "scholar": ["OC3"], "clerk": ["OC4"], "service": ["OC5", "OC0"],
        "farmer": ["OC6"], "builder": ["OC7"], "maker": ["OC8"], "laborer": ["OC9"]}
# NUTS 2021 region codes by ISTAT region code (Trentino-Alto Adige is two NUTS 2 provinces)
NUTS2 = {"01": ["ITC1"], "02": ["ITC2"], "07": ["ITC3"], "03": ["ITC4"], "04": ["ITH1", "ITH2"], "05": ["ITH3"],
         "06": ["ITH4"], "08": ["ITH5"], "09": ["ITI1"], "10": ["ITI2"], "11": ["ITI3"], "12": ["ITI4"],
         "13": ["ITF1"], "14": ["ITF2"], "15": ["ITF3"], "16": ["ITF4"], "17": ["ITF5"], "18": ["ITF6"],
         "19": ["ITG1"], "20": ["ITG2"]}
MODES = {"drove_alone": ["car_driver"], "carpool": ["car_passenger"],
         "transit": ["train", "tram", "metro", "urban_bus", "coach", "company_bus"], "walk": ["walk"],
         "other": ["bicycle", "motorbike", "other"]}


def largest_remainder(values: dict[str, float], n: int) -> dict[str, int]:
    """Integer counts summing exactly to n, proportional to `values` (Hamilton's method), as in the US builder."""
    keys = list(values)
    vals = [max(0.0, float(values[k] or 0)) for k in keys]
    total = sum(vals)
    if total <= 0 or n <= 0:
        return {k: 0 for k in keys}
    quotas = [v * n / total for v in vals]
    base = [math.floor(q) for q in quotas]
    left = n - sum(base)
    order = sorted(range(len(keys)), key=lambda i: (-(quotas[i] - base[i]), -vals[i], i))
    for i in order[:left]:
        base[i] += 1
    return dict(zip(keys, base))


def median_age(ages: list[float]) -> float | None:
    total = sum(ages)
    if not total:
        return None
    half, run = total / 2, 0.0
    for a, n in enumerate(ages):
        if n and run + n >= half:
            return round(a + (half - run) / n, 1)
        run += n
    return None


def make_row(name: str, counts: dict[str, float]) -> dict | None:
    total = sum(counts.values())
    if total <= 0:
        return None
    counts = {k: round(v) for k, v in counts.items()}
    out = {"total": round(total), "counts": counts, "shares": {k: round(v / total, 3) for k, v in counts.items()}}
    if name in FIGURES:
        out["figures"] = largest_remainder(counts, FIGURES[name])
    if name == "education":
        out["bachelors_plus"] = round((counts["bachelors"] + counts.get("graduate", 0)) / total, 4)
    if name == "nativity":
        out["foreign_born"] = out["shares"]["foreign_born"]
        out["born_in_state"] = None  # region of birth is not published after 2011
    return out


def specialists(r: dict, nat: dict) -> list[dict]:
    hi, lo = [], []
    for name in GROUPS:
        a, b = r.get(name), nat.get(name)
        if not a or not b:
            continue
        for k, n in a["counts"].items():
            if not b["counts"].get(k):
                continue
            s, ns = n / a["total"], b["counts"][k] / b["total"]
            if not ns or (s < MIN_SHARE and ns < MIN_SHARE):
                continue
            ratio = s / ns
            item = {"row": name, "key": k, "share": round(s, 3), "national": round(ns, 3), "ratio": round(ratio, 2)}
            if ratio >= SPECIALIST_HIGH:
                hi.append(item)
            elif ratio <= SPECIALIST_LOW:
                lo.append(item)
    hi.sort(key=lambda x: -x["ratio"])
    lo.sort(key=lambda x: x["ratio"])
    return hi[:MAX_HIGH] + lo[:MAX_LOW]


NUTS_ALIAS = {"aosta": "valledaostavalleedaoste", "bolzano": "bolzanobozen", "reggiodicalabria": "reggiocalabria"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = "".join(ch for ch in s if ch.isalnum())
    return NUTS_ALIAS.get(s, s)


def build() -> None:
    comuni = load_interim("_comuni")["comuni"]
    bounds = load_interim("istat_confini")
    euro = load_interim("eurostat_censimento")
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))

    # --- region occupation mixes (per resident) -------------------------------------------------------------
    occ = {}
    for r in euro["occupation"]["rows"]:
        occ.setdefault(r["geo"], {})[r["isco08"]] = r["value"]
    region_pop: dict[str, float] = {}
    for c in comuni:
        region_pop[c["region"]] = region_pop.get(c["region"], 0) + (c["population"] or 0)
    per_resident = {}  # region -> {key: workers per resident}
    for reg, codes in NUTS2.items():
        tot = {k: sum(occ.get(g, {}).get(code, 0) for g in codes for code in ISCO[k]) for k in ISCO}
        per_resident[reg] = {k: v / region_pop[reg] for k, v in tot.items()} if region_pop.get(reg) else None

    # --- province birth shares ----------------------------------------------------------------------------
    birth = {}
    for r in euro["birth"]["rows"]:
        if r["c_birth"] in ("NAT", "FOR", "TOTAL"):
            birth.setdefault(r["geo"], {})[r["c_birth"]] = r["value"]
    geo_names = euro["birth"]["labels"]["geo"]
    by_name = {_norm(n): g for g, n in geo_names.items() if len(g) == 5 and g in birth}
    prov_geo = {}
    for p in bounds["provinces"]:
        g = by_name.get(_norm(p["name"])) or by_name.get(_norm(p["name"].split("/")[0]))
        if g:
            prov_geo[p["code"]] = g
    region_birth = {}  # fallback for provinces renamed since the 2021 NUTS (Sardinia 2025)
    for c in comuni:
        g = prov_geo.get(c["province"])
        if g:
            b = region_birth.setdefault(c["region"], [0.0, 0.0])
            share = birth[g]["FOR"] / birth[g]["TOTAL"]
            b[0] += (c["population"] or 0) * share
            b[1] += c["population"] or 0

    def row_for(members: list[dict]) -> dict | None:
        rows = {}
        work = {k: 0.0 for k in ISCO}
        for c in members:
            pr = per_resident.get(c["region"])
            if pr and c["population"]:
                for k in ISCO:
                    work[k] += pr[k] * c["population"]
        rows["workforce"] = make_row("workforce", work)
        ages = [0.0] * 101
        for c in members:
            for a, n in enumerate(c.get("ages") or []):
                ages[a] += n
        age = {"child": sum(ages[:18]), "young": sum(ages[18:35]), "midlife": sum(ages[35:65]), "elder": sum(ages[65:])}
        rows["age"] = make_row("age", age)
        if rows["age"]:
            rows["age"]["median"] = median_age(ages)
        modes = {k: 0.0 for k in MODES}
        for c in members:
            for k, ms in MODES.items():
                modes[k] += sum((c.get("commute_modes") or {}).get(m, 0) for m in ms)
        rows["commute"] = make_row("commute", modes)
        pop_all = sum(c.get("population") or 0 for c in members)
        census = pop_all > 0 and sum(c.get("population") or 0 for c in members if c.get("edu_25_64")) >= 0.95 * pop_all
        edu = ({"less_than_hs": 0.0, "high_school": 0.0, "bachelors": 0.0, "graduate": 0.0} if census
               else {"less_than_hs": 0.0, "high_school": 0.0, "bachelors": 0.0})
        for c in ([m for m in members if m.get("edu_25_64")] if census else []):
            e = c["edu_25_64"]
            edu["less_than_hs"] += sum(e.get(k) or 0 for k in ("nessun_titolo", "elementare", "media"))
            edu["high_school"] += e.get("diploma") or 0
            edu["bachelors"] += e.get("laurea_triennale") or 0
            edu["graduate"] += e.get("laurea_magistrale_dottorato") or 0
        for c in ([] if census else members):
            low, grad = c.get("low_education_25_64"), c.get("graduates_25_64")
            n = sum((c.get("ages") or [])[25:65])
            if low is None or grad is None or not n:
                continue
            edu["less_than_hs"] += low * n
            edu["bachelors"] += grad * n
            edu["high_school"] += max(0.0, 1 - low - grad) * n
        rows["education"] = make_row("education", edu)
        nat = {"born_in_state": 0.0, "foreign_born": 0.0}
        for c in members:
            g = prov_geo.get(c["province"])
            if g:
                share = birth[g]["FOR"] / birth[g]["TOTAL"]
            elif region_birth.get(c["region"]) and region_birth[c["region"]][1]:
                share = region_birth[c["region"]][0] / region_birth[c["region"]][1]
            else:
                continue
            nat["foreign_born"] += (c["population"] or 0) * share
            nat["born_in_state"] += (c["population"] or 0) * (1 - share)
        rows["nativity"] = make_row("nativity", nat)
        return None if all(v is None for v in rows.values()) else rows

    national = row_for(comuni)
    national["specialists"] = []
    by_geoid = {c["geoid"]: c for c in comuni}
    out = {}
    for city in cities:
        r = row_for([by_geoid[g] for g in city["counties"] if g in by_geoid])
        if r is not None:
            r["specialists"] = specialists(r, national)
            r["reliable"] = True  # registers and census counts, not a small sample survey
        out[city["id"]] = r
    groups = {name: [{"key": k, "label": lab, "icon": ic, "lines": ln} for k, lab, ic, ln in gs]
              for name, gs in GROUPS.items()}
    write_web("citizens.json", {
        "version": 1,
        "vintage": "ISTAT POSAS 2025; censimento 2021 (Eurostat); matrice del pendolarismo 2011; indicatori comunali 2023",
        "year": 2025,
        "sources": ["istat_popolazione", "eurostat_censimento", "istat_pendolarismo", "istat_indicatori"],
        "figures": dict(FIGURES),
        "rows": dict(ROW_LABELS),
        "groups": groups,
        "rule": {
            "specialist_high": SPECIALIST_HIGH, "specialist_low": SPECIALIST_LOW, "min_share": MIN_SHARE,
            "max_high": MAX_HIGH, "max_low": MAX_LOW,
            "text": f"Le figure sono arrotondate col metodo dei resti più grandi, così ogni riga torna esatta. Una "
                    f"categoria «spicca» quando la sua quota è almeno {f'{SPECIALIST_HIGH:g}'.replace('.', ',')} volte o al massimo "
                    f"{f'{SPECIALIST_LOW:g}'.replace('.', ',')} volte quella nazionale (le categorie sotto l'{MIN_SHARE:.0%} sia qui sia in "
                    f"Italia non contano). Le professioni sono quelle della regione (il censimento 2021 non le pubblica "
                    f"per comune), i luoghi di nascita quelli della provincia; età, mezzi di trasporto e titoli di "
                    f"studio sono dei comuni del sistema locale. Il pendolarismo è del 2011 e conta chi esce ogni giorno.",
        },
        "national": national,
        "cities": out,
    })
    print(f"    {sum(1 for v in out.values() if v)} of {len(cities)} cities with a citizen mix; "
          f"provinces matched for births: {len(prov_geo)} of {len(bounds['provinces'])}")
