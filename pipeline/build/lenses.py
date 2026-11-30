"""Lenses = per-hex map overlays built from comune data (and land cover).

A comune's residents are spread over the hexes as in comuni.py. Density = residents ÷ the hex's land area (real
km²); every other comune lens is the mean of the comuni in the hex, weighted by those residents.
"""

from __future__ import annotations

import math

from ..core.store import load_interim, write_web

REQUIRES = ["_world", "_comuni", "_omi_hex", "istat_confini", "dpc_emergenze", "mef_pensioni_guerra"]
PRODUCES = ["lenses.json"]

# The lenses the picker shows first, in this order; every other lens sits under "Altre lenti".
PRIMARY = ["density", "income", "home", "growth", "age", "bachelors", "broadband", "seismic", "flood_risk", "land_take"]

GROUPS = [
    {"id": "people", "name": "Persone"},
    {"id": "prosperity", "name": "Ricchezza"},
    {"id": "knowledge", "name": "Conoscenza"},
    {"id": "life", "name": "Vita quotidiana"},
    {"id": "faith", "name": "Fede"},
    {"id": "hazards", "name": "Calamità"},
    {"id": "land", "name": "Territorio"},
]


def nice(v: float, up: bool) -> float:
    """v rounded outward (up or down) to 2 significant digits."""
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    """[2nd, 98th] percentile of the non-null hex values, rounded outward; positive values only on a log scale."""
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


DOMAIN_NOTE = " I colori coprono dal 2° al 98° percentile degli esagoni; i valori oltre prendono il colore dell'estremo."
WEIGHTING = " Ogni esagono mostra la media dei suoi comuni, pesata sui residenti di ciascun comune che vi abitano."

# id → metadata of the comune lenses (values come from _comuni records under the same key).
COMUNE_LENSES = {
    "income": {
        "group": "prosperity", "name": "Reddito", "icon": "l-income-eur", "emoji": "💶",
        "unit": "€ per contribuente, all'anno", "format": "eur", "scale": "linear", "higher_is": "good",
        "ramp": ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"], "source": "mef_irpef",
        "description": "Reddito complessivo dichiarato nelle dichiarazioni IRPEF ÷ numero di contribuenti del "
        "comune, anno d'imposta 2023 (MEF).",
        "note": "Solo reddito dichiarato: il sommerso e i redditi tassati fuori dall'IRPEF (forfettari, quasi tutti "
        "i redditi da capitale) non ci sono. Per contribuente, non per abitante né per famiglia.",
    },
    "home": {
        "group": "prosperity", "name": "Valore delle case", "icon": "l-home", "emoji": "🏠",
        "unit": "€/m²", "format": "int", "scale": "log", "higher_is": "neutral",
        "ramp": ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"], "source": "omi_quotazioni",
        "description": "Quotazione media delle abitazioni in €/m², 1° semestre 2026 (Agenzia delle Entrate, OMI): il "
        "centro di ogni intervallo minimo-massimo delle zone OMI del comune, per abitazioni civili, economiche, ville "
        "e villini in stato normale, mediato sulle zone.",
        "note": "Quotazioni indicative, non prezzi di vendita; ogni zona pesa uguale, qualunque sia il numero di "
        "case. Dal 2° semestre 2018 solo i 2 comuni (Lirio e San Teodoro) che il file 2026 non ha.",
    },
    "poverty": {
        "group": "prosperity", "name": "Povertà", "icon": "l-poverty", "emoji": "🥣",
        "unit": "quota di persone in famiglie a basso reddito", "format": "pct", "scale": "linear", "higher_is": "bad",
        "ramp": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"], "source": "istat_indicatori",
        "description": "Persone in famiglie a basso reddito equivalente sul totale delle persone in famiglia, 2023 "
        "(ISTAT, indicatori comunali di disagio, DIS3, dai registri statistici).",
        "note": "Non è la povertà assoluta ISTAT (che esiste solo per grandi aree): è il basso reddito familiare "
        "equivalente. Conta solo le sezioni di censimento abitate e residenziali; i comuni con meno di 250 persone "
        "considerate non hanno il dato.",
    },
    "bachelors": {
        "group": "knowledge", "name": "Laureati", "icon": "l-degrees", "emoji": "🎓",
        "unit": "quota di laureati tra i 25 e i 64 anni", "format": "pct", "scale": "linear", "higher_is": "good",
        "ramp": ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"], "source": "istat_indicatori",
        "description": "Residenti di 25-64 anni con una laurea (anche triennale) o un titolo superiore, 2023 (ISTAT, "
        "indicatori comunali, CON7).",
        "note": "Fascia 25-64 anni, non tutti gli adulti: gli anziani, meno laureati, restano fuori. I comuni con meno "
        "di 250 persone considerate non hanno il dato.",
    },
    "broadband": {
        "group": "knowledge", "name": "Fibra", "icon": "l-broadband", "emoji": "📡",
        "unit": "quota di famiglie raggiunte dalla fibra fino a casa", "format": "pct", "scale": "linear",
        "higher_is": "good", "ramp": ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"],
        "source": "agcom_bbmap",
        "description": "Famiglie raggiunte dalla fibra fino a casa (FTTH) sul totale delle famiglie residenti, "
        "3° trimestre 2026 (AGCOM Broadband Map, copertura calcolata come per l'indicatore europeo DESI).",
        "note": "È la copertura dichiarata dagli operatori, non gli abbonamenti: questi sono pubblicati solo per regione.",
    },
    "commute": {
        "group": "life", "name": "Pendolarismo", "icon": "l-commute", "emoji": "🚗",
        "unit": "minuti medi per andare al lavoro, solo andata", "format": "minutes", "scale": "linear",
        "higher_is": "bad", "ramp": ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"],
        "source": "istat_pendolarismo",
        "description": "Tempo medio per andare al lavoro dei residenti che escono ogni giorno, censimento 2011 (ISTAT, "
        "matrice del pendolarismo). ISTAT pubblica solo quattro classi di tempo: qui ogni classe vale il suo punto "
        "medio (7,5, 23, 45,5 minuti) e «oltre 60» vale 75 minuti.",
        "note": "Dato del 2011, prima del lavoro da casa, e stimato dalle classi di tempo: non è un tempo misurato.",
    },
    "homeownership": {
        "group": "life", "name": "Case di proprietà", "icon": "l-homeownership", "emoji": "🔑",
        "unit": "quota di famiglie che vivono in una casa di proprietà", "format": "pct", "scale": "linear",
        "higher_is": "neutral", "ramp": ["#1c1a05", "#45410f", "#76701d", "#a8a033", "#d4ce62", "#f8f6c4"],
        "source": "istat_cpa2011",
        "description": "Famiglie che vivono in un'abitazione di proprietà sul totale delle famiglie residenti, per "
        "comune, censimento 2011 (ISTAT, variabili per sezione di censimento A46-A48).",
        "note": "Il dato comunale più recente raggiungibile è del 2011 (quello del 2021 sta sul server ISTAT che non "
        "risponde); in Italia la quota è cambiata poco (72% nel 2011). I comuni senza dato prendono il valore 2021 della "
        "provincia (Eurostat).",
    },
    "amenities": {
        "group": "life", "name": "Salute", "icon": "l-amenities", "emoji": "🩺",
        "unit": "indice (100 = provincia media)", "format": "float", "scale": "linear", "higher_is": "good",
        "ramp": ["#2a0c0c", "#6b2a1a", "#a8572a", "#d99a4a", "#eed58a", "#fbf6d8"], "source": "istat_bes",
        "description": "Indice di salute della provincia (sta al posto del «Wellbeing» americano, fatto con quattro "
        "indicatori sanitari delle contee): 100 + 10 × la media degli scarti standardizzati, sulle 107 province, di "
        "speranza di vita alla nascita (2024), mortalità evitabile 0-74 anni e mortalità per tumore 20-64 anni (2022), "
        "le due mortalità con il segno rovesciato. ISTAT, Bes dei territori 2025.",
        "note": "Dato provinciale: tutti i comuni di una provincia hanno lo stesso valore. Misura esiti di salute, non "
        "la felicità.",
    },
    "uninsured": {
        "group": "life", "name": "Cure fuori regione", "icon": "l-uninsured", "emoji": "🏥",
        "unit": "quota di ricoveri in un ospedale di un'altra regione", "format": "pct", "scale": "linear",
        "higher_is": "bad", "ramp": ["#1a0505", "#4a0f0f", "#80201a", "#b8452b", "#e07b54", "#f9c9a8"],
        "source": "istat_bes",
        "description": "Ricoveri dei residenti in ospedali di un'altra regione sul totale dei loro ricoveri, 2023 "
        "(ISTAT, Bes dei territori 2025, emigrazione ospedaliera). Sta al posto dei «senza assicurazione sanitaria» "
        "americani: in Italia il Servizio sanitario copre tutti, e la misura dell'accesso alle cure è quanto bisogna "
        "spostarsi per averle.",
        "note": "Dato provinciale. Nelle province di confine e nelle piccole regioni parte delle cure fuori regione è "
        "solo il viaggio verso l'ospedale più vicino.",
    },
    "growth": {
        "group": "people", "name": "Variazione residenti", "icon": "l-growth", "emoji": "📈",
        "unit": "variazione dei residenti, 2020–2025", "format": "pct", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#67001f", "#d6604d", "#f4a582", "#f7f7f7", "#92c5de", "#2166ac"], "source": "istat_popolazione",
        "description": "Residenti al 1° gennaio 2025 ÷ residenti al 1° gennaio 2020 − 1 (ISTAT, POSAS).",
        "note": "I comuni nati da una fusione dopo il 2020 non hanno il dato 2020 col nuovo codice e restano fuori.",
    },
    "age": {
        "group": "people", "name": "Età mediana", "icon": "l-age", "emoji": "🎂",
        "unit": "anni", "format": "years", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"], "source": "istat_popolazione",
        "description": "Età mediana dei residenti al 1° gennaio 2025, dalle età singole (ISTAT, POSAS). Il "
        "valore di un esagono è la media delle mediane dei suoi comuni pesata sui residenti: un'approssimazione.",
    },
    "over65": {
        "group": "people", "name": "Over 65", "icon": "l-over65", "emoji": "🧓",
        "unit": "quota di residenti con 65 anni o più", "format": "pct", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#0b0f2a", "#2c2f6b", "#5a4f9a", "#9474b8", "#cba4d4", "#f4e4f1"], "source": "istat_popolazione",
        "description": "Residenti con 65 anni o più ÷ tutti i residenti, 1° gennaio 2025 (ISTAT, POSAS).",
    },
    "foreign_born": {
        "group": "people", "name": "Stranieri", "icon": "l-foreign-born", "emoji": "🌍",
        "unit": "quota di residenti con cittadinanza straniera", "format": "pct", "scale": "linear",
        "higher_is": "neutral", "ramp": ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"],
        "source": "istat_popolazione",
        "description": "Residenti con cittadinanza straniera ÷ tutti i residenti, 1° gennaio 2025 (ISTAT, STRASA ÷ POSAS).",
        "note": "Conta la cittadinanza, non il luogo di nascita: chi è diventato italiano non c'è, i figli di "
        "stranieri nati in Italia sì.",
    },
}

# The home lens once the OMI zones are in (omi.py): priced by zone, not by comune.
HOME_ZONES = {
    "source": "omi_geopoi",
    "description": "Quotazione delle abitazioni in €/m², 1° semestre 2026 (Agenzia delle Entrate, OMI). Ogni esagono "
    "prende il prezzo delle zone OMI che lo coprono: il centro dell'intervallo minimo-massimo delle abitazioni civili in "
    "stato normale (o del tipo più comune nella zona), mediato sui punti dell'esagono. Le zone rurali contano solo dove "
    "non arriva una zona abitata, così un esagono con un paese ha il prezzo delle sue case, non dei suoi campi.",
    "note": "Quotazioni indicative dell'Agenzia, non prezzi di singole vendite. 7.868 comuni su 7.896 sono del 1° "
    "semestre 2026; 2 (Lirio e San Teodoro) restano al 2° semestre 2018 e 26 non hanno quotazione. Avvicinandosi, il layer «Prezzi delle "
    "case» mostra le zone una per una.",
}

FIELD = {"homeownership": "homeownership", "age": "median_age", "poverty": "low_income", "bachelors": "graduates_25_64", "home": "home_m2",
         "amenities": "wellbeing", "uninsured": "hospital_emigration", "veterans": "war_pensions"}  # lens id -> _comuni field, where they differ (ids are shared with the US frontend)

# Lenses the US original does not have, from cruscotto_territorio (build/comuni.py territory_values)
COMUNE_LENSES.update({
    "flood_risk": {
        "group": "hazards", "name": "Alluvioni", "icon": "l-flood", "emoji": "🌊",
        "unit": "quota di residenti in aree a pericolo di alluvione media", "format": "pct", "scale": "linear",
        "higher_is": "bad", "ramp": ["#06121f", "#0d2f4f", "#1a5a85", "#3a8cba", "#7cc0e0", "#d8f0fb"],
        "source": "cruscotto_territorio",
        "description": "Residenti in aree a pericolosità idraulica media (P2, tempo di ritorno 100-200 anni: lo scenario "
        "di riferimento della direttiva alluvioni) sul totale dei residenti (ISPRA, mosaicatura IdroGEO v5.0 2020, "
        "residenti del censimento 2021).",
        "note": "È il pericolo mappato dalle autorità di bacino, non i danni avvenuti; le mappe sono più dettagliate in "
        "alcune regioni che in altre.",
    },
    "landslide_risk": {
        "group": "hazards", "name": "Frane", "icon": "l-landslide", "emoji": "⛰️",
        "unit": "quota di residenti in aree a pericolo di frana elevato o molto elevato", "format": "pct",
        "scale": "linear", "higher_is": "bad", "ramp": ["#140c04", "#3a2510", "#6a4420", "#9a6a3a", "#cfa070", "#f5e0c4"],
        "source": "cruscotto_territorio",
        "description": "Residenti in aree a pericolosità da frana elevata o molto elevata (P3 e P4, piani di assetto "
        "idrogeologico) sul totale dei residenti (ISPRA, mosaicatura IdroGEO v5.0 2020, residenti del censimento 2021).",
        "note": "È il pericolo mappato, non le frane avvenute.",
    },
    "land_take": {
        "group": "land", "name": "Suolo consumato", "icon": "l-landtake", "emoji": "🏗️",
        "unit": "quota del territorio comunale coperta artificialmente", "format": "pct", "scale": "linear",
        "higher_is": "bad", "ramp": ["#0c1a0c", "#2a3a1f", "#55553a", "#8a7a5a", "#bcae90", "#efe8da"],
        "source": "cruscotto_territorio",
        "description": "Suolo consumato (edifici, strade, piazzali e altre coperture artificiali) sulla superficie del "
        "comune, 2024 (ISPRA, Rapporto sul consumo di suolo).",
    },
    "tourist_beds": {
        "group": "life", "name": "Letti turistici", "icon": "l-tourism", "emoji": "🏨",
        "unit": "posti letto ogni 100 residenti", "format": "float", "scale": "log", "higher_is": "neutral",
        "ramp": ["#061a1a", "#0f3d3d", "#1f6b66", "#3fa08f", "#86cfb4", "#e0f7ea"], "source": "cruscotto_territorio",
        "description": "Posti letto in alberghi, case in affitto breve, B&B, campeggi, agriturismi e altre strutture "
        "ricettive ogni 100 residenti, 2025 (ISTAT, capacità degli esercizi ricettivi).",
        "note": "Misura l'offerta, non le presenze dei turisti. I comuni senza strutture ricettive registrate contano zero.",
    },
    "empty_homes": {
        "group": "life", "name": "Case vuote", "icon": "l-empty-home", "emoji": "🏚️",
        "unit": "quota di abitazioni non occupate da residenti", "format": "pct", "scale": "linear",
        "higher_is": "neutral", "ramp": ["#160f08", "#3d2a14", "#6b4a22", "#9e7038", "#d0a462", "#f7e6c0"],
        "source": "cruscotto_territorio",
        "description": "Abitazioni non occupate da persone residenti sul totale delle abitazioni, 2023 (ISTAT, "
        "variabili censuarie): seconde case, case per vacanze o affitti brevi, case sfitte o abbandonate.",
        "note": "Una casa vuota per il censimento può essere abitata da chi non vi ha la residenza (studenti, turisti).",
    },
    "cars": {
        "group": "life", "name": "Auto", "icon": "l-car", "emoji": "🚙",
        "unit": "automobili ogni 1.000 residenti", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#0a0f1f", "#1f2a4f", "#3a4a85", "#6a78b8", "#a8b2e0", "#e8ecfb"], "source": "cruscotto_territorio",
        "description": "Automobili iscritte al PRA ogni 1.000 residenti, 2024 (ISTAT su dati ACI).",
        "note": "Le auto aziendali e a noleggio sono iscritte dove ha sede la società: alcuni comuni (Trento, Aosta, "
        "Bolzano e altri) hanno valori gonfiati.",
    },
    "old_cars": {
        "group": "life", "name": "Auto vecchie", "icon": "l-old-car", "emoji": "🚗",
        "unit": "quota di auto Euro 0-3", "format": "pct", "scale": "linear", "higher_is": "bad",
        "ramp": ["#0c140c", "#2a3a1a", "#5a5a22", "#8a6a2a", "#c07a3a", "#f0b080"], "source": "cruscotto_territorio",
        "description": "Auto di classe Euro 0, 1, 2 o 3 (immatricolate più o meno prima del 2006) sul totale delle auto "
        "iscritte al PRA, 2024 (ISTAT su dati ACI).",
        "note": "Dove il parco è più vecchio si cambia l'auto meno spesso: dice qualcosa del reddito e dell'aria.",
    },
    "road_injuries": {
        "group": "life", "name": "Feriti sulle strade", "icon": "l-crash", "emoji": "🚑",
        "unit": "feriti in incidenti stradali ogni 1.000 residenti, all'anno", "format": "float", "scale": "linear",
        "higher_is": "bad", "ramp": ["#140808", "#3a1212", "#6a2020", "#a03a2a", "#d87050", "#fbd0b0"],
        "source": "cruscotto_territorio",
        "description": "Feriti in incidenti stradali con lesioni avvenuti nel comune, media annua 2020-2024, ogni 1.000 "
        "residenti (ISTAT, incidenti stradali).",
        "note": "Gli incidenti si contano dove avvengono: i comuni attraversati da strade di grande traffico o con molti "
        "turisti hanno valori alti anche con pochi residenti.",
    },
    "recycling": {
        "group": "life", "name": "Raccolta differenziata", "icon": "l-recycle", "emoji": "♻️",
        "unit": "quota dei rifiuti urbani raccolti in modo differenziato", "format": "pct", "scale": "linear",
        "higher_is": "good", "ramp": ["#1a0a08", "#4a2010", "#7a5a1a", "#6a8a2a", "#5ab04a", "#c8f0b0"],
        "source": "cruscotto_territorio",
        "description": "Rifiuti urbani raccolti in modo differenziato sul totale dei rifiuti urbani, 2024 (ISPRA, catasto "
        "dei rifiuti, dai dati che i comuni e i gestori dichiarano ogni anno).",
        "note": "L'obiettivo di legge è il 65%.",
    },
    "waste": {
        "group": "life", "name": "Rifiuti", "icon": "l-waste", "emoji": "🗑️",
        "unit": "kg di rifiuti urbani per abitante all'anno", "format": "int", "scale": "linear", "higher_is": "bad",
        "ramp": ["#0c1210", "#1f2f2a", "#3a4a40", "#6a6a50", "#a08a60", "#e8d0a0"], "source": "cruscotto_territorio",
        "description": "Rifiuti urbani prodotti per abitante, 2024 (ISPRA, catasto dei rifiuti).",
        "note": "I comuni turistici producono molti rifiuti per residente perché li producono anche i turisti.",
    },
    "pnrr": {
        "group": "prosperity", "name": "Fondi PNRR", "icon": "l-pnrr", "emoji": "🇪🇺",
        "unit": "euro di fondi PNRR per abitante, progetti di cui il comune è attuatore", "format": "int", "scale": "log",
        "higher_is": "neutral", "ramp": ["#060c24", "#0f2050", "#1f3a85", "#3a62b8", "#7aa0e0", "#e0ecff"],
        "source": "cruscotto_territorio",
        "description": "Finanziamento PNRR dei progetti di cui il comune è soggetto attuatore, per abitante (Italia Domani, "
        "sistema ReGiS, estrazione giugno 2026).",
        "note": "Conta solo i progetti gestiti dal comune: scuole, strade o ospedali finanziati a Regione, Provincia, ASL "
        "o ministeri non ci sono. Nei comuni piccoli un solo progetto pesa molto per abitante.",
    },
    "spend_current": {
        "group": "prosperity", "name": "Spesa del comune", "icon": "l-coins", "emoji": "💶",
        "unit": "euro di spesa corrente del comune per abitante, in un anno", "format": "int", "scale": "log",
        "higher_is": "neutral", "ramp": ["#14100a", "#3a2a10", "#6a4a1a", "#a07a2a", "#d0b050", "#f8ecb0"],
        "source": "cruscotto_siope",
        "description": "Spesa corrente pagata dal comune nell'anno (personale, servizi, raccolta dei rifiuti, servizi "
        "sociali, trasporti, manutenzione), per abitante (MEF, Ragioneria Generale dello Stato, SIOPE, 2025).",
        "note": "Sono pagamenti di cassa, non il bilancio approvato. Dove un servizio lo gestisce un'unione di comuni o "
        "una società, la spesa compare lì e il comune sembra spendere poco. I comuni piccoli e di montagna spendono di "
        "più per abitante.",
    },
    "spend_capital": {
        "group": "prosperity", "name": "Investimenti", "icon": "l-crane", "emoji": "🏗️",
        "unit": "euro di spesa per investimenti del comune per abitante, in un anno", "format": "int", "scale": "log",
        "higher_is": "neutral", "ramp": ["#0a1014", "#10283a", "#1a466a", "#2a6aa0", "#5aa0d0", "#c8e8f8"],
        "source": "cruscotto_siope",
        "description": "Spesa in conto capitale pagata dal comune nell'anno (opere pubbliche, edifici, strade, mezzi, "
        "contributi agli investimenti), per abitante (MEF, Ragioneria Generale dello Stato, SIOPE, 2025).",
        "note": "Un'opera grande pagata in quell'anno (spesso coi fondi PNRR) fa salire molto il valore: è una fotografia "
        "di un anno, non una media.",
    },
    "ev_points": {
        "group": "life", "name": "Colonnine", "icon": "l-ev", "emoji": "🔌",
        "unit": "punti di ricarica attivi ogni 10.000 residenti", "format": "float", "scale": "log", "higher_is": "good",
        "ramp": ["#04141a", "#0a3040", "#14566a", "#2a8a9a", "#6ac4c8", "#d8f8f4"], "source": "cruscotto_territorio",
        "description": "Punti di ricarica per auto elettriche attivi, ogni 10.000 residenti (GSE, Piattaforma Unica "
        "Nazionale, aggiornata ogni giorno).",
        "note": "Lungo autostrade e nei comuni turistici le colonnine servono soprattutto chi passa.",
    },
    "third_sector": {
        "group": "life", "name": "Volontariato", "icon": "l-hands", "emoji": "🤝",
        "unit": "enti del terzo settore ogni 1.000 residenti", "format": "float", "scale": "linear", "higher_is": "good",
        "ramp": ["#180a14", "#3a1a30", "#6a2a52", "#9a4a7a", "#d08ab0", "#fbe0ef"], "source": "cruscotto_territorio",
        "description": "Associazioni di promozione sociale, organizzazioni di volontariato, imprese sociali e altri enti "
        "iscritti al Registro unico nazionale del terzo settore, per sede, ogni 1.000 residenti (Ministero del Lavoro, "
        "RUNTS, novembre 2026).",
        "note": "Conta gli enti iscritti al registro, non i volontari: molte associazioni piccole non sono iscritte.",
    },
})

COMUNE_LENSES["pharmacies"] = {
    "group": "life", "name": "Farmacie", "icon": "l-pharmacy", "emoji": "💊",
    "unit": "farmacie ogni 10.000 residenti", "format": "float", "scale": "linear", "higher_is": "good",
    "ramp": ["#071a10", "#0f3d24", "#1f6b3d", "#3fa05f", "#86cf8f", "#e0f7e2"], "source": "cruscotto_territorio",
    "description": "Farmacie aperte ogni 10.000 residenti (Ministero della Salute, anagrafe delle farmacie, aggiornata "
    "ogni giorno).",
    "note": "La pianta organica prevede circa una farmacia ogni 3.300 abitanti; i piccoli comuni ne hanno spesso una "
    "anche con pochi residenti, quindi valori alti.",
}


COMUNE_LENSES["veterans"] = {
    "group": "people", "name": "Pensioni di guerra", "icon": "l-veterans", "emoji": "🎖️",
    "unit": "pensioni di guerra ogni 10.000 residenti", "format": "float", "scale": "linear", "higher_is": "neutral",
    "ramp": ["#0d1a12", "#1f3d2a", "#3b6340", "#6b8a4e", "#a9b46a", "#ece2a6"], "source": "mef_pensioni_guerra",
    "description": "Pensioni di guerra in pagamento a ottobre 2026 (MEF, Dipartimento dell'Amministrazione Generale) ogni "
    "10.000 residenti della provincia: pensioni dirette agli invalidi e di reversibilità a vedove, orfani e genitori, "
    "di militari e civili, comprese quelle per i perseguitati politici e per i reduci dei campi di concentramento. Sta al "
    "posto dei veterani americani: in Italia una statistica dei veterani non esiste, e questo non è il loro numero.",
    "note": "Dato provinciale: tutti i comuni di una provincia hanno lo stesso valore. Conta le partite, cioè le pensioni "
    "pagate, non le persone, e la provincia è quella dell'ufficio pagatore, non per forza quella di residenza. Le "
    "province nate dopo il 1992 hanno il valore dell'ufficio da cui derivano (Monza e Lodi con Milano, Lecco con Como, "
    "Prato con Firenze e così via), la Sardegna ha un solo valore regionale, Massa-Carrara ed Enna non hanno un ufficio "
    "proprio nel file e restano senza dato.",
}

# Paying offices of the MEF file (provinces as before the 1992-2009 splits; Forlì and Pesaro under their old sigla) →
# the provinces of today that they pay for. EE (abroad) is left out; MS and EN have no office of their own in the file.
SARDINIA = ["CA", "NU", "OR", "SS", "SU"]
WAR_AREAS = {"FO": ["FC", "RN"], "PS": ["PU"], "VC": ["VC", "BI"], "NO": ["NO", "VB"], "CO": ["CO", "LC"],
             "MI": ["MI", "MB", "LO"], "FI": ["FI", "PO"], "CZ": ["CZ", "KR", "VV"], "AP": ["AP", "FM"],
             "BA": ["BA", "BT"], "CA": SARDINIA, "NU": SARDINIA, "OR": SARDINIA, "SS": SARDINIA}


def war_pension_rates(comuni: list[dict], provinces: list[dict], by_sigla: dict) -> dict:
    """province code -> war pensions per 10,000 residents: the partite of the office (or offices) paying for an area,
    over the residents of all the provinces of that area."""
    sigla_of = {p["code"]: p["sigla"] for p in provinces}
    pop = {}
    for c in comuni:
        s = sigla_of.get(c["province"])
        if s and c.get("population"):
            pop[s] = pop.get(s, 0) + c["population"]
    area_of = {office: tuple(WAR_AREAS.get(office, [office])) for office in by_sigla if office != "EE"}
    partite = {}
    for office, area in area_of.items():
        partite[area] = partite.get(area, 0) + by_sigla[office]
    rate = {}
    for area, n in partite.items():
        people = sum(pop.get(s, 0) for s in area)
        for s in area:
            if people:
                rate[s] = n / people * 10000
    return {code: rate[s] for code, s in sigla_of.items() if s in rate}


def hospital_lens(comuni: list[dict], parts: list) -> dict:
    """Hospital beds per 1,000 residents of each local labour system: hospitals serve an area, not one comune."""
    beds, pop = {}, {}
    for c in comuni:
        if c.get("sll") and c.get("hospital_beds") is not None:
            beds[c["sll"]] = beds.get(c["sll"], 0) + c["hospital_beds"]
        if c.get("sll"):
            pop[c["sll"]] = pop.get(c["sll"], 0) + (c["population"] or 0)
    rate = {k: round(1000 * beds[k] / pop[k], 2) for k in beds if pop.get(k)}
    values = [None] * len(parts)
    for i, ps in enumerate(parts):
        vals = [(rate[comuni[k]["sll"]], p) for k, p in ps if comuni[k].get("sll") in rate]
        w = sum(p for _, p in vals)
        if w:
            values[i] = round(sum(v * p for v, p in vals) / w, 2)
    return {
        "id": "hospital_beds", "group": "life", "name": "Letti in ospedale", "icon": "l-hospital", "emoji": "🏥",
        "unit": "posti letto ogni 1.000 residenti del sistema locale", "format": "float", "scale": "linear",
        "higher_is": "good", "ramp": ["#1f0710", "#4f0f24", "#85203d", "#b8455f", "#e08a9a", "#fbe0e5"],
        "source": "cruscotto_territorio",
        "description": "Posti letto degli ospedali pubblici e privati accreditati (ordinari, day hospital, day surgery e "
        "a pagamento), 2023, ogni 1.000 residenti del sistema locale del lavoro (Ministero della Salute): gli ospedali "
        "servono un'area, non solo il comune dove stanno.",
        "note": "Chi vive in un sistema locale senza ospedale va in quello vicino: zero non vuol dire lontano dalle cure.",
        "values": values,
    }


SEISMIC = [
    {"id": "z1", "name": "Zona 1", "color": "#d8423b", "description": "Pericolosità più alta: possono verificarsi forti terremoti."},
    {"id": "z2", "name": "Zona 2", "color": "#f2953f", "description": "Possono verificarsi terremoti abbastanza forti."},
    {"id": "z3", "name": "Zona 3", "color": "#e3d55e", "description": "Possono verificarsi forti terremoti, ma rari."},
    {"id": "z4", "name": "Zona 4", "color": "#6fc38c", "description": "Pericolosità più bassa: i terremoti sono rari."},
]


def seismic_lens(comuni: list[dict], parts: list) -> dict:
    """The seismic zone of the comune with most residents on each hex."""
    values = [None] * len(parts)
    for i, ps in enumerate(parts):
        best = max(((comuni[k].get("seismic_zone"), p) for k, p in ps if comuni[k].get("seismic_zone")),
                   key=lambda t: t[1], default=None)
        if best:
            values[i] = best[0] - 1
    return {
        "id": "seismic", "group": "hazards", "name": "Zona sismica", "icon": "l-quake", "emoji": "🫨",
        "unit": "classificazione sismica del comune", "format": "category", "scale": "linear", "higher_is": "neutral",
        "categories": SEISMIC, "ramp": [c["color"] for c in SEISMIC], "domain": [0, len(SEISMIC) - 1],
        "source": "cruscotto_territorio",
        "description": "Zona sismica del comune secondo la classificazione delle regioni (OPCM 3274/2003 e "
        "aggiornamenti, Dipartimento della Protezione civile): da 1, la pericolosità più alta, a 4, la più bassa. "
        "Ogni esagono mostra la zona del comune con più residenti al suo interno.",
        "note": "Alcune regioni dividono le zone in sottozone (2A, 2B…): qui conta la zona principale.",
        "values": values,
    }


LAND_LENSES = {
    "forest": (["forest"], {"name": "Bosco", "icon": "l-forest", "emoji": "🌲",
                            "ramp": ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
                            "description": "Quota della terra dell'esagono coperta da alberi (ESA WorldCover 2021, classe 10)."}),
    "farmland": (["crop", "pasture"], {"name": "Coltivi", "icon": "l-farmland", "emoji": "🚜",
                                       "ramp": ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
                                       "description": "Quota della terra dell'esagono coltivata (ESA WorldCover 2021, "
                                       "classe 40). I pascoli WorldCover li conta come prati, quindi qui non ci sono; "
                                       "vigneti e frutteti possono finire tra i coltivi o tra gli alberi."}),
    "developed": (["developed"], {"name": "Costruito", "icon": "l-developed", "emoji": "🏙️",
                                  "ramp": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
                                  "description": "Quota della terra dell'esagono costruita: edifici, strade e "
                                  "superfici asfaltate (ESA WorldCover 2021, classe 50)."}),
}


TRADITIONS = [
    {"id": "catholic", "name": "Cattolica", "color": "#c9a45c", "description": "Chiese cattoliche (anche di rito orientale)."},
    {"id": "orthodox", "name": "Ortodossa", "color": "#4a7bd0", "description": "Chiese ortodosse."},
    {"id": "protestant", "name": "Protestante ed evangelica", "color": "#6aae5a", "description": "Valdesi, evangelici, pentecostali, luterani, testimoni di Geova e altre confessioni cristiane non cattoliche."},
    {"id": "muslim", "name": "Musulmana", "color": "#2f9a8a", "description": "Moschee e sale di preghiera."},
    {"id": "jewish", "name": "Ebraica", "color": "#8a6ac4", "description": "Sinagoghe."},
    {"id": "other", "name": "Altre", "color": "#c46a8a", "description": "Templi buddisti, induisti, sikh e altri."},
]


def faith_lenses(comuni: list[dict], parts: list) -> list[dict]:
    faith = [None] * len(parts)
    trad = [None] * len(parts)
    ids = [t["id"] for t in TRADITIONS]
    for i, ps in enumerate(parts):
        vals = [(comuni[k]["faith"], p) for k, p in ps if comuni[k].get("faith") is not None]
        w = sum(p for _, p in vals)
        if w:
            faith[i] = round(sum(v * p for v, p in vals) / w, 1)
        # places of each tradition, each comune's places shared by the share of its residents in this hex
        acc = {}
        for k, p in ps:
            pop = comuni[k]["population"]
            for t, n in (comuni[k].get("worship") or {}).items():
                if t in ids and pop:
                    acc[t] = acc.get(t, 0) + n * p / pop
        if acc:
            trad[i] = ids.index(max(acc, key=acc.get))
    note = ("Conta gli edifici mappati da OpenStreetMap, non i fedeli: in Italia non esiste un conteggio dei credenti "
            "per comune. La mappatura è più completa in alcune zone che in altre.")
    return [
        {"id": "faith", "group": "faith", "name": "Luoghi di culto", "icon": "l-faith", "emoji": "⛪",
         "unit": "luoghi di culto ogni 10.000 abitanti", "format": "float", "scale": "log", "higher_is": "neutral",
         "ramp": ["#1a1405", "#4a3a10", "#7a6020", "#b08a3a", "#dcc070", "#fbf3cf"], "source": "osm_culto",
         "description": "Chiese, moschee, sinagoghe e templi mappati in OpenStreetMap ogni 10.000 residenti del "
         "comune, mediati sui comuni dell'esagono e pesati sui residenti.", "note": note, "values": faith},
        {"id": "faith_tradition", "group": "faith", "name": "Tradizione prevalente", "icon": "l-faith-tradition",
         "emoji": "🕌", "unit": "tradizione con più luoghi di culto", "format": "category", "scale": "linear",
         "higher_is": "neutral", "categories": TRADITIONS, "ramp": [t["color"] for t in TRADITIONS],
         "domain": [0, len(TRADITIONS) - 1], "source": "osm_culto",
         "description": "La tradizione religiosa con più luoghi di culto nell'esagono (OpenStreetMap); i luoghi senza "
         "religione indicata non contano.", "note": note, "values": trad},
    ]


def disaster_lens(world: dict, comuni: list[dict], parts: list) -> dict:
    from .disasters import county_declarations
    decl = county_declarations(load_interim("dpc_emergenze"), world["counties"])
    values = [None] * len(parts)
    for i, ps in enumerate(parts):
        vals = [(decl[comuni[k]["geoid"]]["total"], p) for k, p in ps if comuni[k]["geoid"] in decl]
        w = sum(p for _, p in vals)
        if w:
            values[i] = round(sum(v * p for v, p in vals) / w)
    return {
        "id": "disasters", "group": "hazards", "name": "Stati di emergenza", "icon": "l-disasters", "emoji": "🌪️",
        "unit": "stati di emergenza dal 2013", "format": "int", "scale": "linear", "higher_is": "bad",
        "ramp": ["#0d0a1f", "#33204f", "#6b2a6b", "#a8335f", "#dd5a3a", "#f9c45a"], "source": "dpc_emergenze",
        "description": "Stati di emergenza deliberati dal Consiglio dei ministri dal 2013 (Dipartimento della Protezione "
        "civile) che riguardano il comune: un comune eredita le dichiarazioni della sua provincia o della sua regione "
        "quando la delibera indica solo quelle. Esclusi gli stati di emergenza nazionali (COVID, Ucraina, migranti). "
        "Ogni esagono mostra la media dei suoi comuni pesata sui residenti, arrotondata.",
        "note": "Una dichiarazione è un atto amministrativo, non una misura dei danni; molte delibere valgono per "
        "un'intera regione.",
        "values": values,
    }


def build() -> None:
    world = load_interim("_world")
    data = load_interim("_comuni")
    comuni, parts, hits, points = data["comuni"], data["parts"], data["hits"], data["points"]
    owner = world["owner"]
    rates = war_pension_rates(comuni, load_interim("istat_confini")["provinces"], load_interim("mef_pensioni_guerra")["by_sigla"])
    for c in comuni:
        c["war_pensions"] = rates.get(c["province"])
    hex_area = data["hex_area_km2"]
    try:
        omi_hex = load_interim("_omi_hex")
    except (FileNotFoundError, KeyError):
        omi_hex = None

    density = [None] * len(owner)
    for i, ps in enumerate(parts):
        if not ps:
            continue
        on_land = sum(n for _, n in hits[i]) or points[i] or 1  # lattice points inside some comune
        share = on_land / points[i] if points[i] else 1
        density[i] = round(sum(p for _, p in ps) / (hex_area * max(share, 0.05)), 1)

    lenses = [{
        "id": "density", "group": "people", "name": "Popolazione", "icon": "l-people", "emoji": "👥",
        "unit": "abitanti / km²", "format": "int", "scale": "log",
        "ramp": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"], "higher_is": "neutral",
        "source": "istat_popolazione",
        "description": "Residenti per km² di terra, 1° gennaio 2025. I residenti di ogni comune sono distribuiti "
        "sui suoi esagoni in proporzione a quanta parte del comune copre ciascuno; la terra è la parte dell'esagono "
        "dentro un comune.",
        "values": density,
    }]
    for lid, meta in COMUNE_LENSES.items():
        values = [None] * len(owner)
        key = FIELD.get(lid, lid)
        if sum(c.get(key) is not None for c in comuni) < 0.9 * len(comuni):
            continue  # its source is not (fully) downloaded yet
        for i, ps in enumerate(parts):
            vals = [(comuni[k].get(key), p) for k, p in ps if comuni[k].get(key) is not None]
            wsum = sum(p for _, p in vals)
            if wsum:
                v = sum(v * p for v, p in vals) / wsum
                values[i] = round(v, 4) if meta["format"] == "pct" else round(v, 1 if v < 1000 else 0)
        desc = meta["description"] + WEIGHTING
        if lid == "home" and omi_hex:
            # OMI zones under each hex (omi.py): the centre of Milan apart from its periphery, not one comune mean
            values = [h if h is not None else v for h, v in zip(omi_hex["home"], values)]
            meta = {**meta, **HOME_ZONES}
            desc = meta["description"]
        lenses.append({"id": lid, **meta, "description": desc, "values": values})

    pct, cover = world["pct"], world["cover"]
    for lid, (keys, meta) in LAND_LENSES.items():
        values = [round(sum(pct[k][i] for k in keys) / 100, 2) if owner[i] >= 0 and cover[i] else None
                  for i in range(len(owner))]
        lenses.append({"id": lid, "group": "land", **meta, "unit": "quota della terra", "format": "pct",
                       "scale": "linear", "higher_is": "neutral", "source": "worldcover", "values": values})

    lenses += faith_lenses(comuni, parts)
    if sum(c.get("hospital_beds") is not None for c in comuni) >= 0.9 * len(comuni):
        lenses.append(hospital_lens(comuni, parts))
    lenses.append(disaster_lens(world, comuni, parts))
    if sum(bool(c.get("seismic_zone")) for c in comuni) >= 0.9 * len(comuni):
        lenses.insert(len(lenses) - 1, seismic_lens(comuni, parts))

    for lens in lenses:
        if lens.get("format") == "category":
            continue
        lens["domain"] = percentile_domain(lens["values"], lens["scale"] == "log")
        if lens["id"] == "growth" and lens["domain"]:  # diverging ramp: keep 0 in the middle
            m = max(abs(lens["domain"][0]), abs(lens["domain"][1]))
            lens["domain"] = [-m, m]
        lens["description"] += DOMAIN_NOTE
    for lens in lenses:
        if lens["id"] in PRIMARY:
            lens["primary"] = PRIMARY.index(lens["id"]) + 1
    missing = [i for i in PRIMARY if not any(l["id"] == i for l in lenses)]
    if missing:
        raise SystemExit(f"primary lenses not built: {', '.join(missing)}")
    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    write_web("lenses.json", {"vintage": data["vintage"], "groups": groups, "lenses": lenses})
    print(f"    {len(lenses)} lenses: {', '.join(l['id'] for l in lenses)}")
