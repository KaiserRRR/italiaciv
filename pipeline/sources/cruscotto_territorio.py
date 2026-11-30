"""Hazards, land, tourism, homes and cars per comune, from AgID's Cruscotto Italia (cruscotto-italia.dati.gov.it), one
file per comune downloaded by pipeline/tools/scarica_cruscotto.py:

* classificazione_sismica: the seismic zone of the comune (1 = highest hazard … 4), Protezione civile;
* territorio: ISPRA IdroGEO residents in flood hazard areas (P2, medium probability: the reference scenario) and in
  landslide hazard areas (P3+P4, high and very high), ISTAT census 2021 residents; ISPRA land take 2024;
* turismo: beds in hotels and other accommodation (ISTAT capacity, 2025);
* censimento: dwellings, of which not occupied by residents (ISTAT census 2023 variables);
* veicoli: cars registered (ISTAT on PRA data, 2024).

Counts, not rates, so comuni merged since add up; the rates are made in build/comuni.py.
"""

import json

from ..core.paths import RAW
from ..core.source import Source, SourceInfo

DATASETS = ["classificazione_sismica", "territorio", "turismo", "censimento", "veicoli", "sanita_mds", "scuole", "aria", "pnrr", "pun", "runts"]
POLLUTANTS = ("pm25", "pm10", "no2")


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class CruscottoTerritorio(Source):
    info = SourceInfo(
        id="cruscotto_territorio",
        title="Rischio sismico e idrogeologico, consumo di suolo, posti letto, case vuote, auto, farmacie, ospedali e aria, per comune",
        publisher="Protezione civile, ISPRA, ISTAT, ACI, Ministero della Salute, Italia Domani, GSE, Ministero del Lavoro; ripubblicati da AgID (Cruscotto Italia)",
        homepage="https://cruscotto-italia.dati.gov.it/",
        license="CC BY 4.0 (ISPRA), CC BY 3.0 IT (ISTAT), the publishers' terms",
        description="Per comune: seismic zone (Protezione civile classification); residents in flood hazard areas "
        "(medium probability) and in high or very high landslide hazard areas (ISPRA IdroGEO mosaic v5.0, ISTAT census "
        "2021 residents); land take 2024 (ISPRA); beds in tourist accommodation 2025 (ISTAT); dwellings and dwellings "
        "not occupied by residents (ISTAT census 2023); cars registered 2024 (ISTAT, PRA).",
        used_for=["Lenses: seismic zone, flood and landslide risk, land take, tourism, empty homes, cars, pharmacies, hospital beds", "Air quality layer"],
    )

    def fetch(self, force=False):
        from ..tools import scarica_cruscotto
        if not self.offline:
            scarica_cruscotto.main(DATASETS)

    def process(self):
        base = RAW / "cruscotto"
        comuni: dict[str, dict] = {}
        n = dict.fromkeys(DATASETS, 0)

        def rec(code):
            return comuni.setdefault(code, {})

        waste, pops = {}, {}
        for f in sorted((base / "classificazione_sismica").glob("*.json")):
            d = _load(f)
            z = (d or {}).get("zona_principale")
            if z in (1, 2, 3, 4, "1", "2", "3", "4"):
                rec(f.stem)["seismic_zone"] = int(z)
                n["classificazione_sismica"] += 1
        for f in sorted((base / "territorio").glob("*.json")):
            d = _load(f) or {}
            rischio, kpi = d.get("rischio_idrogeologico") or {}, d.get("kpi") or {}
            al, fr = rischio.get("alluvioni") or {}, rischio.get("frane") or {}
            r = {}
            if al.get("pop_p2") is not None:
                r["flood_pop"] = al["pop_p2"]
            if fr.get("pop_p3p4") is not None:
                r["landslide_pop"] = fr["pop_p3p4"]
            stock = ((d.get("suolo") or {}).get("stock_ultimo") or {})
            if stock.get("ha") is not None and kpi.get("ar_kmq"):
                r["soil_ha"], r["soil_area_ha"] = stock["ha"], kpi["ar_kmq"] * 100
            if kpi.get("rd_pct_ultimo_anno") is not None and kpi.get("kg_per_abitante_ultimo_anno"):
                waste[f.stem] = (kpi["kg_per_abitante_ultimo_anno"], kpi["rd_pct_ultimo_anno"])
            if r:
                rec(f.stem).update(r)
                n["territorio"] += 1
        for f in sorted((base / "turismo").glob("*.json")):
            cap = (_load(f) or {}).get("capacita_comune")
            if cap is not None:  # a comune with no accommodation has every count null: zero beds
                rec(f.stem)["tourist_beds"] = cap.get("totale_letti") or 0
                n["turismo"] += 1
        for f in sorted((base / "censimento").glob("*.json")):
            k = ((_load(f) or {}).get("kpi_comune") or {})
            if k.get("abitazioni_totali"):
                rec(f.stem).update({"dwellings": k["abitazioni_totali"], "dwellings_empty": k.get("abitazioni_vuote") or 0})
                n["censimento"] += 1
        for f in sorted((base / "veicoli").glob("*.json")):
            d = _load(f) or {}
            p = d.get("parco_veicoli") or {}
            if d.get("popolazione"):
                pops[f.stem] = d["popolazione"]
            if p.get("autovetture") is not None:
                rec(f.stem)["cars"] = p["autovetture"]
                n["veicoli"] += 1
            eu = p.get("euro") or {}
            if eu and sum(v or 0 for v in eu.values() if not isinstance(v, float)):
                rec(f.stem).update({"cars_euro": sum(eu.get(f"euro_{i}") or 0 for i in range(7)),
                                    "cars_euro_0_3": sum(eu.get(f"euro_{i}") or 0 for i in range(4))})
            serie = ((d.get("incidenti") or {}).get("serie_storica") or {})
            if serie.get("feriti") and serie.get("morti"):  # five years summed: one comune's single year is too thin
                rec(f.stem).update({"road_injured": sum(v or 0 for v in serie["feriti"]),
                                    "road_dead": sum(v or 0 for v in serie["morti"])})
        for f in sorted((base / "pnrr").glob("*.json")):  # PNRR projects where the comune is the implementing body
            k = (_load(f) or {}).get("kpi") or {}
            if k.get("n_progetti") is not None:
                rec(f.stem).update({"pnrr_eur": k.get("totale_finanziamento_pnrr") or 0, "pnrr_projects": k["n_progetti"]})
                n["pnrr"] += 1
        pun = base / "pun"
        if pun.is_dir():  # the charging points registry answers only for comuni that have some
            have = {f.stem for f in pun.glob("*.json")}
            for f in sorted(pun.glob("*.json")):
                k = (_load(f) or {}).get("kpi") or {}
                rec(f.stem).update({"ev_points": k.get("n_attivi") or 0, "ev_fast": k.get("n_ricarica_rapida") or 0})
                n["pun"] += 1
            for code in list(comuni):
                if code not in have and comuni[code].get("seismic_zone"):
                    comuni[code].update({"ev_points": 0, "ev_fast": 0})
        for f in sorted((base / "runts").glob("*.json")):  # third-sector bodies (associations, volunteering)
            k = (_load(f) or {}).get("kpi") or {}
            if k.get("n_totale") is not None:
                rec(f.stem)["third_sector"] = k["n_totale"]
                n["runts"] += 1
        for code, (kg_ab, rd) in waste.items():  # counts, so merged comuni add up: tonnes and tonnes sorted
            if pops.get(code):
                t = kg_ab * pops[code] / 1000
                rec(code).update({"waste_t": round(t, 1), "waste_sorted_t": round(t * rd / 100, 1)})
        for f in sorted((base / "sanita_mds").glob("*.json")):
            d = _load(f)
            if not d:
                continue
            fk = ((d.get("farmacie") or {}).get("kpi") or {})
            ok = ((d.get("ospedali") or {}).get("kpi") or {})
            rec(f.stem).update({"pharmacies": fk.get("n_totale") or 0, "hospital_beds": ok.get("posti_letto_totali") or 0,
                                "hospitals": ok.get("n_stabilimenti") or 0})
            n["sanita_mds"] += 1
        for f in sorted((base / "scuole").glob("*.json")):
            k = ((_load(f) or {}).get("kpi") or {})
            if k:
                rec(f.stem)["schools"] = k.get("n_scuole") or 0
                n["scuole"] += 1
        # air quality: one row per monitoring station, its latest annual means (a station sits in one comune's file)
        stations = {}
        for f in sorted((base / "aria").glob("*.json")):
            d = _load(f) or {}
            meta = {s.get("station_eu_code"): s for s in d.get("stazioni") or []}
            for st in d.get("stazioni_dettaglio") or []:
                code = st.get("station_eu_code")
                m = meta.get(code) or {}
                if not code or m.get("lat") is None:
                    continue
                row = {"code": code, "name": m.get("nome"), "lat": m["lat"], "lon": m["lon"], "comune": f.stem,
                       "zone": m.get("tipo_zona"), "kind": m.get("tipo_stazione")}
                for pol in POLLUTANTS:
                    years = [(a["anno"], a[pol]["media"]) for a in st.get("anni") or []
                             if (a.get(pol) or {}).get("media") is not None]
                    if years:
                        y, v = max(years)
                        row[pol], row[f"{pol}_year"] = v, y
                        old = [v0 for y0, v0 in years if y0 == y - 10]
                        if old:
                            row[f"{pol}_10y"] = old[0]
                if any(pol in row for pol in POLLUTANTS):
                    stations[code] = row
            if d:
                n["aria"] += 1
        print(f"    {len(comuni)} comuni; per dataset: {n}; {len(stations)} air stations")
        return {"vintage": "Protezione civile (zone sismiche); ISPRA IdroGEO 2020 e consumo di suolo 2024; ISTAT posti "
                           "letto 2025, censimento 2023, parco auto 2024; Ministero della Salute farmacie e posti letto 2023; ISPRA rifiuti urbani 2024; ISTAT incidenti stradali 2020-2024; Italia Domani PNRR giugno 2026; GSE colonnine e RUNTS terzo settore novembre 2026", "comuni": comuni, "counts": n,
                "air_stations": sorted(stations.values(), key=lambda r: r["code"]), "_files": []}
