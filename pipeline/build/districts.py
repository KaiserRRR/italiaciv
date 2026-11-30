"""Districts: each city's strategy-game districts and city-type badge (districts.json, the US contract).

The US file measures districts with location quotients from county jobs by detailed industry (BLS QCEW). The Italian
counterpart, workers by detailed industry by comune or local labour system (ISTAT ASIA local units), sits on ISTAT's
data server, which could not be read for this build. So the districts here rest on published evidence, one rule per
district (CATALOG "rule"), and every jobs-based field (lq, emp, share, avg_pay) is null rather than invented:

* the city type (badge) is ISTAT's own classification of the 515 local labour systems by prevailing productive
  specialisation (2021, from workers in 64 branches): an official measure of what each city does;
* the districts come from what the other files of the map record: ports and their tonnage, airports and their
  passengers, universities and their students, state museums and their visitors, military sites, reservoirs and
  hydro plants, regional capitals, and the ISTAT specialisation group.

Districts are ranked by the size of their evidence converted to a common scale ("strength", described in RULE_TEXT).
"""

from __future__ import annotations

import json

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from . import districts_asia as A

REQUIRES = ["_comuni", "istat_specializzazione_sll", "ustat_atenei", "cities.json", "infrastructure.json",
            "wonders.json", "military.json", "resources.json"]
PRODUCES = ["districts.json"]

MAX_PER_CITY = 5
AIRPORT_MIN_PAX = 1_000_000
CAMPUS_MIN_SHARE = 0.05  # university students as a share of the city's residents
MUSEUM_MIN_VISITS = 500_000
HYDRO_MIN_MW = 200
RESERVOIR_MIN_MM3 = 50
REGIONAL_CAPITALS = {"Torino", "Aosta", "Milano", "Trento", "Bolzano", "Venezia", "Trieste", "Genova", "Bologna",
                     "Firenze", "Perugia", "Ancona", "Roma", "L'Aquila", "Campobasso", "Napoli", "Bari", "Potenza",
                     "Catanzaro", "Palermo", "Cagliari"}

RULE_TEXT = (
    "Districts rest on published evidence, not on job counts: ISTAT's data server, which holds workers by detailed "
    "industry for each local labour system, could not be read for this build, so no location quotient is shown. "
    f"Harbor: a port in the city (Eurostat tonnage). Aerodrome: an airport with at least {AIRPORT_MIN_PAX:,} passengers. "
    f"Campus: university students (MUR USTAT, main seat) equal to at least {CAMPUS_MIN_SHARE:.0%} of the residents, or one "
    "of the 20 universities with most EU research funding. Government plaza: a regional capital or Rome. Encampment: "
    "a city with an Encampment in the military layer. Theater square: state museums or sites with at least "
    f"{MUSEUM_MIN_VISITS:,} visitors (MiC). Aqueduct & dam: a hydro plant of at least {HYDRO_MIN_MW} MW or reservoirs "
    f"of at least {RESERVOIR_MIN_MM3} million m³ in the city. Industrial zone, Entertainment complex and Commercial hub: "
    "ISTAT's specialisation group of the local labour system (made-in-Italy or heavy-industry systems, tourist systems, "
    "highly specialised urban systems). Districts are ranked by strength, the evidence on one scale: tonnes ÷ 1,000, "
    "passengers ÷ 100, students, visitors ÷ 100, MW × 10 plus million m³ × 100, km² × 200, and for the ISTAT groups "
    f"a tenth of the residents; up to {MAX_PER_CITY} per city. The city type is ISTAT's specialisation group; Rome is "
    "the Capital."
)


def _d(id, name, color, sub, badge, labels, description, caveat=None):
    return {"id": id, "name": name, "icon": "d-" + id.replace("_", "-"), "color": color, "naics": [], "own": [],
            "sub": sub, "badge": {"id": badge[0], "label": badge[1], "labels": labels},
            "description": description, "caveat": caveat}


CATALOG = [
    _d("campus", "Campus", "#4a7bd0", {"univ": "Università", "eu": "Ricerca finanziata dall'UE"},
       ("scientific", "Città della conoscenza"), {"univ": "Città universitaria", "eu": "Città della ricerca"},
       "Universities: students enrolled at the main seat (MUR USTAT) and EU research funding (CORDIS)."),
    _d("commercial_hub", "Commercial hub", "#d0a23a", {"C1": "Servizi avanzati", "C2": "Servizi"},
       ("commercial", "Città dei servizi"), {"C1": "Città dei servizi avanzati", "C2": "Città dei servizi"},
       "Business, finance and advanced services: ISTAT's highly specialised and multi-specialised urban systems."),
    _d("industrial_zone", "Industrial zone", "#c2643a",
       {"A1": "Agroalimentare", "A2": "Tessile e abbigliamento", "A3": "Pelli e calzature", "A4": "Legno e mobili",
        "A5": "Gioielli, occhiali e strumenti musicali", "A6": "Macchine e apparecchiature elettriche",
        "B1": "Mezzi di trasporto", "B2": "Metalli", "B3": "Materiali da costruzione e ceramica",
        "B4": "Chimica, plastica e farmaceutica", "B5": "Carta ed editoria"},
       ("industrial", "Città industriale"),
       {"A1": "Città dell'agroalimentare", "A2": "Città del tessile", "A3": "Città della pelle e delle scarpe",
        "A4": "Città del mobile", "A5": "Città dell'oro e degli occhiali", "A6": "Città delle macchine",
        "B1": "Città dei motori", "B2": "Città dell'acciaio", "B3": "Città della ceramica",
        "B4": "Città della chimica", "B5": "Città della carta"},
       "Manufacturing: ISTAT's made-in-Italy and heavy-industry local labour systems, by their prevailing industry."),
    _d("harbor", "Harbor", "#2f8fb0", {"port": "Porto merci", "B6": "Porti e cantieri navali"},
       ("maritime", "Città portuale"), {"port": "Città portuale", "B6": "Città portuale"},
       "Ports: goods handled (Eurostat, ISTAT maritime transport) and ISTAT's port and shipbuilding systems."),
    _d("theater_square", "Theater square", "#a15bc4", {"museum": "Musei e siti statali"},
       ("cultural", "Città dell'arte"), {"museum": "Città dell'arte"},
       "Culture: state museums, monuments and archaeological sites and their visitors (MiC)."),
    _d("entertainment_complex", "Entertainment complex", "#d0508a", {"C4": "Turismo"},
       ("entertainment", "Città turistica"), {"C4": "Città turistica"},
       "Tourism: ISTAT's tourist local labour systems."),
    _d("aerodrome", "Aerodrome", "#6a8fb8", {"airport": "Aeroporto"},
       ("aviation", "Snodo aereo"), {"airport": "Snodo aereo"},
       "Aviation: airports and their passengers (Eurostat, arrivals plus departures)."),
    _d("government_plaza", "Government plaza", "#8a9a5b", {"region": "Capoluogo di regione", "capital": "Capitale"},
       ("governmental", "Città di governo"), {"region": "Città di governo", "capital": "Capitale"},
       "Government: the seat of a regional government, or of the national one in Rome."),
    _d("encampment", "Encampment", "#8a4a3a", {"military": "Installazioni militari"},
       ("militaristic", "Città militare"), {"military": "Città militare"},
       "Defence: military installations and ranges in the city (OpenStreetMap, see the military layer)."),
    _d("aqueduct", "Aqueduct & dam", "#3aa0a0", {"hydro": "Idroelettrico", "reservoir": "Grandi invasi"},
       ("utility", "Città dell'energia"), {"hydro": "Città dell'energia", "reservoir": "Città delle dighe"},
       "Water and power: large hydro plants and reservoirs (JRC, MIT large dams)."),
]
BY_ID = {d["id"]: d for d in CATALOG}
GROUP_DISTRICT = {**{g: "industrial_zone" for g in ("A1", "A2", "A3", "A4", "A5", "A6", "B1", "B2", "B3", "B4", "B5")},
                  "B6": "harbor", "C1": "commercial_hub", "C2": "commercial_hub", "C4": "entertainment_complex"}


EVIDENCE_ONLY = {"government_plaza", "encampment", "campus", "theater_square"}
NAME_IT = {"campus": "Ricerca e informatica", "commercial_hub": "Finanza e assicurazioni", "industrial_zone": "Manifattura",
           "harbor": "Trasporto marittimo", "theater_square": "Cultura e media", "entertainment_complex": "Turismo e svago",
           "aerodrome": "Trasporto aereo", "aqueduct": "Energia, acqua e rifiuti"}
_SPEC_JOBS = f"{A.SPECIALTY_JOBS:,}".replace(",", ".")
RULE_TEXT_ASIA = (  # in Italian: the City view shows it as is
    "I distretti si misurano sui posti di lavoro, come nell'originale: gli addetti delle unità locali delle imprese "
    "per divisione ATECO (ISTAT, ASIA), sommati sui comuni di ogni sistema locale del lavoro. Un distretto compare "
    "quando i suoi settori hanno un quoziente di localizzazione (la quota di addetti della città in quei settori "
    f"divisa per quella italiana) di almeno {str(A.MIN_LQ).replace('.', ',')} con almeno {A.MIN_JOBS} addetti o l'{A.MIN_SHARE:.0%} "
    f"della città, oppure quando una sua specialità ha un quoziente di almeno {A.SPECIALTY_LQ:g} con almeno "
    f"{_SPEC_JOBS} addetti. I distretti sono ordinati per addetti sopra la norma italiana; il porto vuole "
    "un esagono sull'acqua. ASIA conta solo le imprese: la piazza del governo (capoluoghi di regione e Roma), "
    "l'accampamento (il livello militare), il campus delle università (iscritti almeno il 5% dei residenti, o tra le "
    "prime 20 per fondi UE) e la piazza dei teatri dei musei statali (almeno 500.000 visitatori) restano sulle prove "
    "pubblicate. Il tipo di città prende il nome dal distretto più forte, o da uno estremo (quoziente di almeno "
    f"{A.BADGE_LQ:g} e il {A.BADGE_SHARE:.0%} degli addetti), con il nome della specialità quando questa supera la soglia."
)

ASIA_DESC = {  # in Italian: the City view shows a catalog description as is when it is not English
    "campus": "Ricerca e informatica: addetti di ricerca e sviluppo, software e servizi d'informazione (ISTAT ASIA); "
              "le università pubbliche entrano dalla prova (MUR USTAT, CORDIS).",
    "commercial_hub": "Finanza: addetti di banche, assicurazioni e servizi finanziari (ISTAT ASIA).",
    "industrial_zone": "Manifattura: addetti dell'industria manifatturiera e delle miniere e cave (ISTAT ASIA).",
    "harbor": "Porti: addetti del trasporto marittimo (ISTAT ASIA), solo per le città sull'acqua.",
    "theater_square": "Cultura: addetti di arti e spettacolo, musei, cinema, radio e televisione (ISTAT ASIA); "
                      "i musei statali entrano dalla prova (MiC).",
    "entertainment_complex": "Turismo e svago: addetti di alberghi, sport, divertimento e giochi (ISTAT ASIA).",
    "aerodrome": "Aviazione: addetti del trasporto aereo (ISTAT ASIA).",
    "aqueduct": "Energia, acqua e rifiuti: addetti di elettricità e gas, acquedotti, fognature e rifiuti (ISTAT ASIA).",
}

asia_year = None


def asia_measure(comuni: list):
    """ASIA jobs per comune (cruscotto_istat), when the download covers nearly every comune."""
    global asia_year
    try:
        rows = load_interim("cruscotto_istat")["comuni"]
    except (FileNotFoundError, KeyError):
        return None
    by = {g: r["asia_emp"] for g, r in rows.items() if r.get("asia_emp")}
    if len(by) < 0.95 * len(comuni):
        print(f"    ASIA covers {len(by)} of {len(comuni)} comuni: districts stay on evidence")
        return None
    asia_year = next((r.get("asia_year") for r in rows.values() if r.get("asia_year")), None)
    return A.Asia(by)


def wet_cities(cities: list) -> set:
    """Ids of cities with a footprint hex on or next to water."""
    from ..core.hexgrid import HexGrid
    w = load_interim("_world")
    grid, water = HexGrid(**w["grid"]), w["water"]
    out = set()
    for c in cities:
        for cell in c.get("footprint") or [c["cell"]]:
            if any(water[n] > 0 for n in [cell, *grid.neighbours(cell)]):
                out.add(c["id"])
                break
    return out


def al_num(num: str) -> str:
    """"all'8", "all'11", "al 7": the preposition before a number written in digits."""
    whole = num.split(",")[0].replace(".", "")
    return f"all'{num}" if whole.startswith("8") or whole == "11" else f"al {num}"


def it_num(x: float, nd: int = 0) -> str:
    """Italian digit grouping and decimal comma: 359.258 / 50,9."""
    s = f"{x:,.{nd}f}"
    return s.replace(",", " ").replace(".", ",").replace(" ", ".")


def district(id_, sub, strength, evidence, at=None):
    """`at`: map position of the real site (x, y), so the city view puts the district on the hex nearest it."""
    return {"at": [round(at[0], 1), round(at[1], 1)] if at else None, "id": id_, "lq": None, "emp": None, "share": None, "avg_pay": None, "sub": sub, "sub_lq": None,
            "sub_emp": None, "sub_lower_bound": False, "via": "evidence", "strength": round(strength),
            "suppressed": 0, "lower_bound": False, "evidence": evidence}


def build() -> None:
    comuni = load_interim("_comuni")["comuni"]
    sll_of = {c["geoid"]: c["sll"] for c in comuni}
    spec = load_interim("istat_specializzazione_sll")["sll"]
    univ = load_interim("ustat_atenei")["universities"]
    read = lambda n: json.loads((WEB_DATA / n).read_text(encoding="utf-8"))  # noqa: E731
    cities = read("cities.json")
    infra, wonders, military, resources = read("infrastructure.json"), read("wonders.json"), read("military.json"), read("resources.json")

    xy_of = {c["geoid"]: (c["x"], c["y"]) for c in comuni}
    inst_by_id = {i["id"]: i for i in military.get("installations", [])}
    ev: dict[str, list] = {c["id"]: [] for c in cities}
    pop = {c["id"]: c["population"] for c in cities}

    for p in infra.get("ports", []):
        if p.get("cbsa") in ev and p.get("tons"):
            ev[p["cbsa"]].append(district("harbor", "port", p["tons"] / 1000,
                                          f"{p['name']}: {it_num(p['tons'] / 1e6, 1)} milioni di tonnellate di merci ({p.get('year')})",
                                          (p["x"], p["y"])))
    for a in infra.get("airports", []):
        if a.get("cbsa") in ev and (a.get("enplanements") or 0) >= AIRPORT_MIN_PAX:
            ev[a["cbsa"]].append(district("aerodrome", "airport", a["enplanements"] / 100,
                                          f"{a['name']}: {it_num(a['enplanements'] / 1e6, 1)} milioni di passeggeri ({a.get('year')})",
                                          (a["x"], a["y"])))
    students: dict[str, list] = {}
    for u in univ.values():
        sll = sll_of.get(u.get("main_comune"))
        if sll and u.get("enrollment"):
            students.setdefault(sll, []).append((u["enrollment"], u["name"], u.get("main_comune")))
    top_research = {w["cbsa"]: w for w in wonders.get("wonders", []) if w["rule"] == "research_university"}
    for sll, us in students.items():
        n = sum(u[0] for u in us)
        if sll in ev and (n >= CAMPUS_MIN_SHARE * (pop.get(sll) or 1) or sll in top_research):
            sub = "eu" if sll in top_research and n < CAMPUS_MIN_SHARE * pop[sll] else "univ"
            top = sorted(us, key=lambda u: -u[0])
            names = ", ".join(u[1] for u in top[:2])
            home = xy_of.get(top[0][2])
            ev[sll].append(district("campus", sub, n, f"{names}: {it_num(n)} iscritti, pari {al_num(it_num(100 * n / pop[sll]))}% dei residenti", home))
    visits: dict[str, list] = {}
    for w in wonders.get("wonders", []):
        v = (w.get("metrics") or {}).get("visits")
        if w["rule"] == "park_unit" and w.get("cbsa") and v:
            visits.setdefault(w["cbsa"], []).append((v, w.get("short") or w["name"], (w["x"], w["y"])))
    for sll, vs in visits.items():
        vs.sort(key=lambda v: -v[0])
        n = sum(v[0] for v in vs)
        if sll in ev and n >= MUSEUM_MIN_VISITS:
            ev[sll].append(district("theater_square", "museum", n / 100,
                                    f"{vs[0][1]}{' e altri' if len(vs) > 1 else ''}: {it_num(n / 1e6, 1)} milioni di visitatori", vs[0][2]))
    for sll, m in (military.get("cities") or {}).items():
        if sll in ev:
            km2 = m.get("land_km2") or 0
            sites = [inst_by_id[i] for i in m.get("installations") or [] if i in inst_by_id]
            big = max(sites, key=lambda i: i.get("area_km2") or 0, default=None)
            ev[sll].append(district("encampment", "military", km2 * 200,
                                    f"{m.get('installation_count', 0)} installazioni, {it_num(km2)} km²",
                                    (big["x"], big["y"]) if big else None))
    water: dict[str, list] = {}
    for it in resources.get("items", []):
        if it.get("cbsa") in ev and it["type"] in ("hydro", "pumped_storage") and (it.get("value") or 0) >= HYDRO_MIN_MW:
            water.setdefault(it["cbsa"], []).append(("hydro", it["value"] * 10, f"{it['name']}: {it_num(it['value'])} MW", (it["x"], it["y"])))
        if it.get("cbsa") in ev and it["type"] == "reservoir" and (it.get("value") or 0) >= RESERVOIR_MIN_MM3:
            water.setdefault(it["cbsa"], []).append(("reservoir", it["value"] * 100, f"{it['name']}: {it_num(it['value'])} milioni di m³", (it["x"], it["y"])))
    for sll, ws in water.items():
        ws.sort(key=lambda w: -w[1])
        ev[sll].append(district("aqueduct", ws[0][0], sum(w[1] for w in ws), ws[0][2], ws[0][3]))
    for c in cities:
        if c["name"] in REGIONAL_CAPITALS:
            capital = c.get("capital")
            ev[c["id"]].append(district("government_plaza", "capital" if capital else "region",
                                        100000 if capital else 20000,
                                        "Capitale e sede del governo" if capital else "Capoluogo di regione"))
        g = (spec.get(c["id"]) or {}).get("group")
        if g in GROUP_DISTRICT and not any(d["id"] == GROUP_DISTRICT[g] for d in ev[c["id"]]):
            ev[c["id"]].append(district(GROUP_DISTRICT[g], g, (c["population"] or 0) / 10,
                                        f"ISTAT: {spec[c['id']]['group_name']}"))

    asia = asia_measure(comuni)
    wet = wet_cities(cities) if asia else set()
    members: dict[str, list] = {}
    for c in comuni:
        members.setdefault(c["sll"], []).append(c["geoid"])

    out = {}
    for c in cities:
        s = spec.get(c["id"])
        badge = None
        emp_total, top = None, []
        if asia:
            emp = asia.sums(members.get(c["id"], []))
            jobs, emp_total = A.evaluate(asia, emp, c["id"] in wet)
            top = A.top_industries(asia, emp, emp_total)
            by_id = {d["id"]: d for d in ev[c["id"]]}
            for d in jobs:  # a job district keeps the real place and the published fact of the same kind
                e = by_id.get(d["id"])
                if e:
                    d["at"], d["evidence"] = e["at"], e["evidence"]
            have = {d["id"] for d in jobs}
            # what ASIA cannot see (public bodies, armed forces, universities, state museums) stays on evidence
            extra = [d for d in ev[c["id"]] if d["id"] in EVIDENCE_ONLY and d["id"] not in have]
            ds = sorted(jobs + extra, key=lambda d: -d["strength"])[:MAX_PER_CITY]
            best = A.badge_district(ds)
            if best and not c.get("capital"):
                cat = BY_ID[best["id"]]
                label = A.badge_label(best, cat["badge"]["label"])
                use_sub = label != cat["badge"]["label"]
                what = A.JOB_DISTRICTS[best["id"]][1].get(best["sub"]) if use_sub else NAME_IT[best["id"]]
                q = best["sub_lq"] if use_sub else best["lq"]
                badge = {"id": cat["badge"]["id"], "label": label, "district": best["id"], "basis": "asia",
                         "text": f"{what}: {it_num(q, 1)} volte la quota italiana di addetti (ISTAT, ASIA {asia_year})"}
        else:
            ds = sorted(ev[c["id"]], key=lambda d: -d["strength"])[:MAX_PER_CITY]
        if c.get("capital"):
            badge = {"id": "governmental", "label": "Capitale", "district": "government_plaza", "basis": "capital",
                     "text": "Roma: capitale d'Italia e sede del governo"}
        elif badge:
            pass
        elif s and s["group"] in GROUP_DISTRICT:
            dist = GROUP_DISTRICT[s["group"]]
            d = BY_ID[dist]
            badge = {"id": d["badge"]["id"], "label": d["badge"]["labels"].get(s["group"], d["badge"]["label"]),
                     "district": dist, "basis": "istat_sll",
                     "text": f"ISTAT, specializzazione produttiva prevalente 2021: {s['group_name']}"}
        out[c["id"]] = {"emp": round(emp_total) if emp_total else None, "avg_pay": None,
                        "counties": [len(members.get(c["id"], [])), len(members.get(c["id"], []))], "top": top,
                        "districts": ds, "badge": badge, "group": s["group"] if s else None,
                        "group_name": s["group_name"] if s else None}
    if asia:
        rule = {"min_lq": A.MIN_LQ, "min_jobs": A.MIN_JOBS, "min_share": A.MIN_SHARE, "specialty_lq": A.SPECIALTY_LQ,
                "specialty_jobs": A.SPECIALTY_JOBS, "specialty_share": A.SPECIALTY_SHARE, "max_per_city": MAX_PER_CITY,
                "harbor_needs_water": True, "badge_lq": A.BADGE_LQ, "badge_share": A.BADGE_SHARE, "text": RULE_TEXT_ASIA,
                "county_note": "Measured on the local labour system as a whole (the sum of its comuni)."}
        industries = {k: {"title": A.ATECO.get(k, k), "us_emp": round(v)} for k, v in sorted(asia.nat.items())}
        national = {"emp": round(asia.nat_total), "avg_pay": None}
        catalog = [{**d, "naics": list(A.JOB_DISTRICTS.get(d["id"], ([],))[0]),
                    **({"description": ASIA_DESC[d["id"]]} if d["id"] in ASIA_DESC else {})} for d in CATALOG]
    else:
        rule = {"min_lq": None, "min_jobs": None, "max_per_city": MAX_PER_CITY, "text": RULE_TEXT,
                "county_note": "Measured on the local labour system as a whole; no comune-level districts."}
        industries, national, catalog = {}, {"emp": None, "avg_pay": None}, CATALOG
    write_web("districts.json", {
        "version": 1, "vintage": (f"ISTAT, ASIA unità locali {asia_year}; " if asia else "")
                                + "ISTAT specializzazione dei SLL 2021; porti, aeroporti, atenei, musei, siti militari e "
                                "risorse dei file della mappa", "year": asia_year or 2021,
        "sources": (["cruscotto_istat"] if asia else []) + ["istat_specializzazione_sll", "ustat_atenei", "porti",
                    "aeroporti", "mic_visitatori", "osm_militare", "jrc_ppdb", "mit_dighe", "cordis"],
        "rule": rule,
        "catalog": catalog, "industries": industries, "national": national,
        "cities": out, "counties": {},
    })
    n = sum(1 for v in out.values() if v["districts"])
    from collections import Counter
    print(f"    {n} of {len(cities)} cities with districts; "
          f"{dict(Counter(d['id'] for v in out.values() for d in v['districts']).most_common())}; "
          f"badges {sum(1 for v in out.values() if v['badge'])}")
