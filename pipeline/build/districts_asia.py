"""Job-based districts from ISTAT ASIA (employees of local units by ATECO 2007 division, per comune), the Italian
counterpart of the US file's BLS QCEW measure, with the same rule (archivio_usa/build/districts.py):

* location quotient (LQ) = (city jobs in the district's divisions ÷ city jobs in all divisions) ÷ (the same for Italy);
* a district appears when its LQ is at least MIN_LQ with at least MIN_JOBS jobs or MIN_SHARE of the city's jobs, or
  when one of its specialities (a single division) has an LQ of at least SPECIALTY_LQ with SPECIALTY_JOBS jobs or
  SPECIALTY_SHARE of the city's jobs (never under MIN_JOBS);
* districts are ranked by jobs above the national norm (emp - emp / LQ); the city type is the strongest district's,
  unless a listed district is extreme (LQ >= BADGE_LQ and >= BADGE_SHARE of the jobs).

ASIA counts firms only: no public administration, armed forces, public schools and universities or farms. So the
Government plaza and the Encampment stay on published evidence (districts.py), and Campus measures research, software
and information services, not universities. City jobs are the sum of the comuni of its local labour system.
"""

from __future__ import annotations

MIN_LQ = 1.25
MIN_JOBS = 300
MIN_SHARE = 0.01
SPECIALTY_LQ = 3.0
SPECIALTY_JOBS = 1500
SPECIALTY_SHARE = 0.005
BADGE_LQ = 6.0
BADGE_SHARE = 0.03
TOP_INDUSTRIES = 8
WEAK_BADGE = {"aqueduct"}

MANUF = [f"{d:02d}" for d in range(10, 34)] + ["05", "06", "07", "08", "09"]

# district id → (divisions, {speciality division: label}, {speciality division: city-type label})
JOB_DISTRICTS = {
    "campus": (["72", "62", "63"], {"72": "Ricerca e sviluppo", "62": "Software e informatica", "63": "Servizi di informazione"},
               {"72": "Città della ricerca", "62": "Città del software", "63": "Città del digitale"}),
    "commercial_hub": (["64", "65", "66"], {"64": "Banche e finanza", "65": "Assicurazioni", "66": "Servizi finanziari"},
                       {"64": "Città della finanza", "65": "Città delle assicurazioni", "66": "Città della finanza"}),
    "industrial_zone": (MANUF, {
        "29": "Automobili", "30": "Navi, treni e aerei", "26": "Elettronica", "21": "Farmaceutica", "19": "Raffinerie",
        "24": "Metallurgia", "13": "Tessile", "14": "Abbigliamento", "15": "Pelli e calzature", "10": "Alimentare",
        "11": "Bevande e vino", "23": "Ceramica e vetro", "31": "Mobili", "28": "Macchinari", "20": "Chimica",
        "06": "Petrolio e gas", "08": "Cave e miniere", "32": "Gioielli, occhiali e altro"},
        {"29": "Città dei motori", "30": "Città dei cantieri", "26": "Città dell'elettronica", "21": "Città del farmaco",
         "19": "Città della raffineria", "24": "Città dell'acciaio", "13": "Città del tessile", "14": "Città della moda",
         "15": "Città della pelle e delle scarpe", "10": "Città dell'agroalimentare", "11": "Città del vino",
         "23": "Città della ceramica", "31": "Città del mobile", "28": "Città delle macchine", "20": "Città della chimica",
         "06": "Città del petrolio", "08": "Città delle cave", "32": "Città dell'oro e degli occhiali"}),
    "harbor": (["50"], {"50": "Trasporto marittimo"}, {"50": "Città portuale"}),
    "theater_square": (["90", "91", "59", "60"], {"90": "Arti e spettacolo", "91": "Musei e biblioteche",
                                                  "59": "Cinema e musica", "60": "Radio e televisione"},
                       {"90": "Città dell'arte", "91": "Città dei musei", "59": "Città del cinema", "60": "Città dei media"}),
    "entertainment_complex": (["55", "93", "92"], {"55": "Alberghi", "93": "Sport e divertimento", "92": "Giochi e scommesse"},
                              {"55": "Città turistica", "93": "Città del divertimento", "92": "Città del gioco"}),
    "aerodrome": (["51"], {"51": "Trasporto aereo"}, {"51": "Snodo aereo"}),
    "aqueduct": (["35", "36", "37", "38", "39"], {"35": "Energia", "36": "Acqua", "38": "Rifiuti e riciclo"},
                 {"35": "Città dell'energia", "36": "Città dell'acqua", "38": "Città del riciclo"}),
}

ATECO = {
    "01": "Agricoltura", "02": "Silvicoltura", "03": "Pesca", "05": "Carbone", "06": "Petrolio e gas", "07": "Minerali metalliferi",
    "08": "Cave e miniere", "09": "Servizi per le estrazioni", "10": "Industrie alimentari", "11": "Bevande", "12": "Tabacco",
    "13": "Tessile", "14": "Abbigliamento", "15": "Pelli e calzature", "16": "Legno", "17": "Carta", "18": "Stampa",
    "19": "Raffinerie e coke", "20": "Chimica", "21": "Farmaceutica", "22": "Gomma e plastica", "23": "Ceramica, vetro e cemento",
    "24": "Metallurgia", "25": "Prodotti in metallo", "26": "Elettronica e ottica", "27": "Apparecchiature elettriche",
    "28": "Macchinari", "29": "Autoveicoli", "30": "Navi, treni e aerei", "31": "Mobili", "32": "Altre manifatture (gioielli, occhiali…)",
    "33": "Riparazione e installazione di macchine", "35": "Energia elettrica e gas", "36": "Acqua", "37": "Fognature",
    "38": "Rifiuti e riciclo", "39": "Bonifiche", "41": "Costruzione di edifici", "42": "Ingegneria civile",
    "43": "Lavori di costruzione specializzati", "45": "Commercio e riparazione di auto", "46": "Commercio all'ingrosso",
    "47": "Commercio al dettaglio", "49": "Trasporto terrestre", "50": "Trasporto marittimo", "51": "Trasporto aereo",
    "52": "Magazzini e logistica", "53": "Poste e corrieri", "55": "Alberghi", "56": "Ristorazione", "58": "Editoria",
    "59": "Cinema, video e musica", "60": "Radio e televisione", "61": "Telecomunicazioni", "62": "Software e informatica",
    "63": "Servizi di informazione", "64": "Banche e finanza", "65": "Assicurazioni", "66": "Servizi finanziari",
    "68": "Attività immobiliari", "69": "Attività legali e contabili", "70": "Direzione aziendale e consulenza",
    "71": "Studi di architettura e ingegneria", "72": "Ricerca e sviluppo", "73": "Pubblicità e ricerche di mercato",
    "74": "Altre attività professionali", "75": "Veterinari", "77": "Noleggio e leasing", "78": "Agenzie per il lavoro",
    "79": "Agenzie di viaggio", "80": "Vigilanza e investigazione", "81": "Servizi per edifici e paesaggio",
    "82": "Servizi alle imprese", "85": "Istruzione (privata)", "86": "Sanità (privata)", "87": "Assistenza residenziale",
    "88": "Assistenza sociale", "90": "Arti e spettacolo", "91": "Musei e biblioteche", "92": "Giochi e scommesse",
    "93": "Sport e divertimento", "94": "Associazioni", "95": "Riparazione di beni", "96": "Altri servizi alla persona",
}


def _r(x, nd=3):
    return None if x is None else round(x, nd)


def lq(emp, total, nat_emp, nat_total):
    if emp is None or not total or not nat_emp or not nat_total:
        return None
    return (emp / total) / (nat_emp / nat_total)


def excess(emp, q) -> float:
    return emp * (1 - 1 / q) if emp and q and q > 1 else 0.0


class Asia:
    """ASIA employees by division, summed over sets of comuni."""

    def __init__(self, by_comune: dict[str, dict[str, float]]):
        self.c = by_comune
        self.nat: dict[str, float] = {}
        for emp in by_comune.values():
            for d, v in emp.items():
                self.nat[d] = self.nat.get(d, 0) + v
        self.nat_total = sum(self.nat.values())

    def sums(self, comuni: list[str]) -> dict[str, float]:
        out: dict[str, float] = {}
        for g in comuni:
            for d, v in (self.c.get(g) or {}).items():
                out[d] = out.get(d, 0) + v
        return out

    def nat_of(self, divs) -> float:
        return sum(self.nat.get(d, 0) for d in divs)


def evaluate(a: Asia, emp: dict[str, float], wet: bool) -> tuple[list[dict], float]:
    total = sum(emp.values())
    out = []
    if not total:
        return out, 0
    for did, (divs, subs, _) in JOB_DISTRICTS.items():
        if did == "harbor" and not wet:
            continue
        e = sum(emp.get(d, 0) for d in divs)
        if not e:
            continue
        dlq = lq(e, total, a.nat_of(divs), a.nat_total)
        share = e / total
        broad = dlq is not None and dlq >= MIN_LQ and (e >= MIN_JOBS or share >= MIN_SHARE)
        cand = []
        for code in subs:
            se = emp.get(code, 0)
            if se < MIN_JOBS:
                continue
            slq = lq(se, total, a.nat_of([code]), a.nat_total)
            if slq and slq > 1:
                cand.append((code, slq, se, excess(se, slq)))
        special = [x for x in cand if x[1] >= SPECIALTY_LQ and (x[2] >= SPECIALTY_JOBS or x[2] >= SPECIALTY_SHARE * total)]
        best = max(special or cand, key=lambda x: x[3], default=None)
        if not (broad or special):
            continue
        strength = max(excess(e, dlq) if broad else 0, best[3] if special else 0)
        out.append({"at": None, "id": did, "lq": _r(dlq, 2), "emp": round(e), "share": _r(share, 4), "avg_pay": None,
                    "sub": best[0] if best else None, "sub_lq": _r(best[1], 2) if best else None,
                    "sub_emp": round(best[2]) if best else None, "sub_lower_bound": False,
                    "via": "broad" if broad else "specialty", "strength": round(strength), "suppressed": 0,
                    "lower_bound": False, "evidence": None})
    out.sort(key=lambda r: -r["strength"])
    return out, total


def top_industries(a: Asia, emp: dict[str, float], total: float) -> list[dict]:
    top = []
    for code, e in emp.items():
        if e < MIN_JOBS:
            continue
        q = lq(e, total, a.nat.get(code), a.nat_total)
        if q:
            top.append({"naics": code, "emp": round(e), "lq": _r(q, 2), "avg_pay": None, "oty_pct": None,
                        "suppressed": 0, "lower_bound": False})
    top.sort(key=lambda r: -r["lq"])
    return top[:TOP_INDUSTRIES]


def badge_district(dists: list[dict]) -> dict | None:
    # utilities name a city only through a real speciality (a power plant, a waterworks): broad utility jobs are mostly
    # municipal waste collection, high wherever other firms are few
    jobs = [d for d in dists if d.get("lq") is not None
            and (d["id"] not in WEAK_BADGE or (d.get("sub_lq") or 0) >= SPECIALTY_LQ)]
    if not jobs:
        return None
    extreme = [d for d in jobs if d["lq"] >= BADGE_LQ and (d["share"] or 0) >= BADGE_SHARE]
    return max(extreme, key=lambda d: d["strength"]) if extreme else max(jobs, key=lambda d: d["strength"])


def badge_label(d: dict, generic: str) -> str:
    sub = d.get("sub")
    if sub and (d.get("sub_lq") or 0) >= SPECIALTY_LQ:
        return JOB_DISTRICTS[d["id"]][2].get(sub, generic)
    return generic
