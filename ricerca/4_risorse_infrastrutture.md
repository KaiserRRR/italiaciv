# Ambito 4: risorse e infrastrutture (resources.json, infrastructure.json)

Verifiche fatte il 27/11/2026 con curl dallo scratchpad. I conteggi sull'Italia sono calcolati sui file scaricati.

## 1. Centrali elettriche (coordinate, tipo, MW)
- Equivalente americano: EIA-860M (ottobre 2026): ogni generatore USA con potenza netta estiva, aggregato per impianto (nucleare, idro ≥250 MW, carbone ≥1.000, gas ≥1.500, pompaggio ≥1.000, eolico/solare/geotermico/batterie sommati per esagono).
- Fonte scelta: JRC Open Power Plants Database (JRC-PPDB-OPEN) v1.0, Joint Research Centre della Commissione europea (Zenodo 3574566).
- URL download: https://zenodo.org/api/records/3574566/files/JRC-PPDB-OPEN.ver1.0.zip/content          (stato: VERIFICATO http 200, 1,30 MB, application/octet-stream (zip). Attenzione: l'URL "https://zenodo.org/records/3574566/files/JRC-PPDB-OPEN.ver1.0.zip?download=1" ha risposto 403, filtro anti-traffico di Zenodo; l'endpoint /api/.../content funziona)
- Formato e struttura: zip con 4 CSV UTF-8, separatore virgola, più datapackage.json e il report PDF. JRC_OPEN_UNITS.csv: eic_p, eic_g, name_p, name_g, capacity_p, capacity_g, type_g, lat, lon, country, NUTS2, status_g, year_commissioned, year_decommissioned, water_type, cooling_type… JRC_OPEN_TEMPORAL.csv: produzione annua, fattore di carico e CO2 per unità. JRC_OPEN_LINKAGES.csv: collega a WRI_id ed E-PRTR.
- Granularità e copertura: punto (impianto/unità). Italia: 1.067 unità in 950 impianti; 974 unità in servizio per 84.788 MW. Per tipo, in servizio: gas 143 unità / 39.779 MW; eolico 298 / 8.617; idro ad acqua fluente 237 / 8.332; carbone 23 / 7.662; pompaggio 18 / 6.680; idro a serbatoio 71 / 4.517; olio 13 / 1.798; geotermico 31 / 825; solare 37 / 763; biomasse 31 / 722; rifiuti 10 / 1.101; altro 54 / 2.739. 358 unità in servizio sono senza lat/lon. Dati ENTSO-E al 2019 circa.
- Licenza: CC BY 4.0 (datapackage.json e metadati Zenodo).
- Come si usa nel gioco: resources.json → items di tipo hydro, pumped_storage, coal_plant, gas_plant, geothermal, wind, solar (value = MW; cell/x/y dalle coordinate). Il nucleare in Italia non c'è (tipo n/a).
- Alternative:
  - WRI Global Power Plant Database v1.3: https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip (VERIFICATO http 200, 4,18 MB, zip con CSV). Italia: 396 impianti, 73.095 MW; solare 223, idro 58, gas 57, geotermico 33, olio 11, carbone 9, eolico 1. Tutti con lat/lon. Ultimo aggiornamento 2021, CC BY 4.0. Utile per riempire le coordinate mancanti del JRC (JRC_OPEN_LINKAGES ha WRI_id).
  - Open Power System Data, conventional_power_plants_EU.csv: https://data.open-power-system-data.org/conventional_power_plants/latest/conventional_power_plants_EU.csv (VERIFICATO http 200, 1,26 MB, CSV). Italia: 144 righe (130 con coordinate), solo «Mixed fossil fuels» (101) e Hydro (43), 76.185 MW, fonte Terna 2018. Il tipo di combustibile non è distinto, quindi non basta.
  - OPSD renewable_power_plants_EU.csv: VERIFICATO http 200, 266 MB, ma senza righe italiane (solo DE, DK, FR, PL, UK, CH, CZ, SE). Scartato.
  - OpenStreetMap power=plant via Overpass (query `area["ISO3166-1"="IT"][admin_level=2]; nwr["power"="plant"]; out center;`): VERIFICATO http 200, 7.338 impianti (solare 5.951, idro 648, eolico 134, gas 134, biomasse 91, biogas 36, rifiuti 25, geotermico 24, batterie 11, olio 7, carbone 7). 6.314 hanno plant:output:electricity. ODbL. Le coordinate (::lat/::lon con out center) non sono state chieste in questa prova. Overpass pubblico va spesso in sovraccarico (502 durante la prova).
  - Global Energy Monitor, Global Integrated Power Tracker: NON VERIFICATO, il download passa da un modulo («Download the Global Integrated Power Tracker dataset») che chiede nome ed email.
  - GSE Atlaimpianti: NON VERIFICATO. È un webGIS; non ho trovato un CSV di massa aperto.
  - Terna: pubblica la capacità installata aggregata (per fonte, per regione), non un elenco di impianti con coordinate. NON VERIFICATO come file.
- Limiti onesti: il JRC copre solo le unità che ENTSO-E pubblica, cioè quelle grandi (solare 763 MW contro le decine di GW reali, quasi tutte su tetto o piccole) ed è fermo al 2019: carbone e olio comprendono centrali poi chiuse o convertite, e lo status va corretto a mano (Brindisi, Civitavecchia, La Spezia…). Le batterie non ci sono: il dato utilizzabile è solo regionale (vedi sotto). La potenza è quella nominale ENTSO-E, non la «net summer capacity» EIA.
  - Batterie, ripiego regionale: Osservatorio Sistemi di Accumulo ANIE Rinnovabili su dati Terna Gaudì, Q4 2025: https://anie.it/wp-content/uploads/2026/06/260423-Osservatorio-SdA_Q4_2025_dicembre-2025.pdf (VERIFICATO http 200, 1,18 MB, PDF, 33 pagine). Ha numero di sistemi, MW e MWh per regione, ma solo come tabelle e grafici in PDF e in gran parte residenziali. Non sono punti.

## 2. Miniere e cave attive (coordinate e produzione)
- Equivalente americano: MSHA Mines (ogni miniera con coordinate, stato, addetti) + EIA mine-level coal production.
- Fonte scelta: ISTAT, «Cave e miniere» (DCCV_CAVE_MIN), rilevazione sui siti estrattivi autorizzati.
- URL download: https://esploradati.istat.it/SDMXWS/rest/data/IT1,9_951_DF_DCCV_CAVE_MIN_1,1.0/all?startPeriod=2023 (siti) e https://esploradati.istat.it/SDMXWS/rest/data/IT1,9_951_DF_DCCV_CAVE_MIN_2,1.0/all?startPeriod=2023 (quantità in peso), entrambi con header `Accept: application/vnd.sdmx.data+csv;version=1.0.0`          (stato: VERIFICATO http 200, 0,03 MB e 0,08 MB, SDMX-CSV)
- Formato e struttura: SDMX-CSV, virgola. Colonne: REF_AREA, DATA_TYPE (SITE, EX_MIN…), TYPE_OF_SITE (MIN miniera, QUA cava), SITE_ACTIVITY_STATUS (ACT autorizzati, INPR in produzione, NOACT), MINERAL_RESOURCES (ALL, CERAM…), TIME_PERIOD, OBS_VALUE. Le quantità sono in migliaia di tonnellate (2023: cave 186.111 + miniere 14.651, circa 200,8 Mt, coerente coi 199,0 Mt del 2022 dichiarati da ISTAT).
- Granularità e copertura: regione e ripartizione (codici NUTS 2010: ITC1…ITG2, ITD/ITE vecchi). 2023: 135 miniere (118 autorizzate, 75 in produzione), 3.692 cave (3.183 autorizzate, 2.175 in produzione). Serie dal 2013 al 2023. Altri flussi: _3 volumi, _4 acque minerali, _5 intensità di estrazione.
- Licenza: ISTAT, CC BY 4.0.
- Come si usa nel gioco: resources.json → summary per regione e un tipo «cava/miniera» per regione. Non può generare punti come i tipi gold/copper/coal_mine.
- Alternative:
  - OpenStreetMap landuse=quarry via Overpass: VERIFICATO http 200, 6.587 elementi in Italia (125 nodi, 5.844 poligoni, 618 relazioni). Geometrie vere, ODbL, ma senza produzione, addetti o stato certo.
  - ISPRA GeMMA / CARG-MIN: banca dati geo-mineraria nazionale. NON VERIFICATO: non ho trovato un file scaricabile con siti attivi e coordinate; il catalogo INSPIRE la descrive come servizio.
  - Catasti cave regionali (Lombardia, Piemonte, Emilia-Romagna, Toscana, Veneto): NON VERIFICATO in questo giro. Esistono come webGIS o shapefile regione per regione, ognuno con uno schema diverso.
  - MIMIT/UNMIG: in Italia le miniere di minerali solidi sono di competenza regionale; UNMIG gestisce idrocarburi, stoccaggi e geotermia (voci 3 e 7).
- Limiti onesti: non esiste un equivalente nazionale di MSHA con punto, stato e addetti per sito. Il carbone in Italia non ha produzione rilevante (Carbosulcis/Nuraxi Figus risulta chiusa: NON VERIFICATO qui). I tipi gold, copper, iron, silver, uranium, rare_earths non hanno equivalenti attivi. L'equivalente onesto è il materiale di cava (inerti, calcare, marmo, argille per ceramica), mostrato per regione, eventualmente con i poligoni OSM come segno sulla mappa ma senza numeri.

## 3. Giacimenti e concessioni di idrocarburi (geometrie e produzione)
- Equivalente americano: EIA Tight Oil and Shale Gas Plays (poligoni dei play, senza produzione).
- Fonte scelta: UNMIG (MASE, DG infrastrutture e sicurezza), titoli minerari in KML + produzione mensile per concessione in CSV.
- URL download: geometrie https://unmig.mase.gov.it/wp-content/uploads/dati/kml/titoli-idrocarburi.kml (VERIFICATO http 200, 3,99 MB, application/vnd.google-earth.kml+xml); produzione https://unmig.mase.gov.it/wp-content/uploads/dati/produzione/produzione-2026.csv (VERIFICATO http 200, 0,50 MB, text/csv). Anche produzione-2025.csv (0,49 MB, 200).
- Formato e struttura: KML «Titoli minerari al 31/10/2026», 235 Placemark con 239 poligoni: 187 concessioni di coltivazione e 48 permessi di ricerca. I dati sono nella description in HTML (codice, data di conferimento, periodo di vigenza, superficie km², titolari con quote, regioni e province). Codifica dichiarata UTF-8 ma con byte cp1252: leggere con errors='replace' o cp1252. CSV: UTF-8 con BOM, separatore «;», colonne Minerale (Gas, Olio, Gasolina, GPL); Anno; Ub (Terra/Mare); Titolo; Operatore; Regione (o Zona marina A, B, C…); Gennaio…Dicembre; Totale. Gas in Sm³ (2024: 2,88 miliardi Sm³), Olio in kg (2024: 4,37 Mt).
- Granularità e copertura: concessione. Serie dal 2004 al 2026 (2026 parziale, fino a settembre). 2025: 93 concessioni a gas e 14 a olio. Join CSV-KML sul nome del titolo togliendo gli spazi: 91 su 94 titoli 2025 trovati (mancano A.C25.EA e due stoccaggi).
- Licenza: NON VERIFICATO; il sito UNMIG non espone una licenza esplicita sui file. Da chiedere o da citare come «fonte MASE-UNMIG».
- Come si usa nel gioco: resources.json → tipi oil e gas. Invece dei play, i poligoni delle concessioni produttive, con value = produzione annua (Sm³ o tonnellate) al posto dei km².
- Alternative, dallo stesso WebGIS UNMIG (mappa ArcGIS 30c7bd2018ea4eac96a24df3e6097c56, tutti KML):
  - pozzi-idrocarburi.kml: VERIFICATO 200, 4,66 MB, 1.556 pozzi con stato, minerale, lat/lon, campo, centrale, titolo, operatore.
  - piattaforme.kml: VERIFICATO 200, 0,94 MB, 139 piattaforme marine.
  - centrali-idrocarburi.kml: VERIFICATO 200, 0,25 MB, 92 centrali di raccolta e trattamento.
  - Ci sono anche titoli-stoccaggio, pozzi-stoccaggio, centrali-stoccaggio, istanze-idrocarburi, zone-marine, limite-9-miglia (non scaricati).
  - PDF annuali produzione-AAAA.pdf dal 2008 (VERIFICATO 2025: 200, 0,05 MB).
- Limiti onesti: nell'originale i play sono formazioni geologiche; qui ci sono titoli amministrativi, quindi aree di concessione, non estensione del giacimento. I titoli in mare non hanno una regione (Zona A, B…). La produzione italiana è piccola, quindi il segno va calibrato su soglie molto più basse di quelle USA.

## 4. Porti (tonnellate per porto, coordinate)
- Equivalente americano: USACE Principal Ports, tonnellaggio 2023 (short tons, domestic/foreign/import/export).
- Fonte scelta: ISTAT, Trasporto marittimo, «Merci per porto di imbarco e sbarco, tipo di carico e merce NST 2007» (121_393_DF_DCSC_TRAMAR_3).
- URL download: https://esploradati.istat.it/SDMXWS/rest/data/IT1,121_393_DF_DCSC_TRAMAR_3,1.0/all?startPeriod=2024 con header `Accept: application/vnd.sdmx.data+csv;version=1.0.0`          (stato: VERIFICATO http 200, 0,34 MB, SDMX-CSV)
- Formato e struttura: SDMX-CSV, virgola. Colonne: DATA_TYPE (3 tipi), NAVIGATION_TRTYPE, PORT_EMB_DISEMB (codice UN/LOCODE senza paese, es. ITGOA; anche IT004, IT88P, IT888_T aggregati), TYPE_OF_CARGO (6), GOODS_TRANSPORT_NST_2007 (9), TIME_PERIOD, OBS_VALUE in migliaia di tonnellate. 3.335 righe.
- Granularità e copertura: porto. 41 porti più il totale ALL; anni 2024 e 2025. Totale Italia: 488.556 migliaia di t (2024), 502.401 (2025).
- Licenza: ISTAT, CC BY 4.0.
- Come si usa nel gioco: infrastructure.json → ports (tons, rank, year; imbarchi e sbarchi al posto di exports e imports).
- Alternative:
  - Eurostat mar_go_qm_it, porti principali italiani, trimestrale: https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/mar_go_qm_it/Q.TOTAL.TOTAL.THS_T.TOTAL./?format=SDMX-CSV&startPeriod=2024-Q1&endPeriod=2024-Q4&compressed=false (VERIFICATO http 200, 0,01 MB). 38 porti, migliaia di t. Senza filtro risponde 413 (estrazione troppo grande). Totale 2024: 387.970 migliaia di t. È più basso dell'ISTAT per una diversa definizione (da capire prima di scegliere: probabilmente il cabotaggio contato una volta sola).
  - Eurostat mar_mg_aa_pwhd: VERIFICATO 200, ma contiene solo i 20 porti UE maggiori (5 italiani: Trieste, Genova, Gioia Tauro, Augusta, Taranto). Scartato.
  - Coordinate: UN/LOCODE code-list.csv https://raw.githubusercontent.com/datasets/un-locode/main/data/code-list.csv (VERIFICATO 200, 7,3 MB, CSV con colonna Coordinates nel formato «4425N 00857E»). Join diretto sul codice ISTAT, ma alcuni porti non hanno coordinate (Trieste è vuoto). Per riempire i buchi: AINOP infrastruttura-porto.csv del MIT https://dati.mit.gov.it/catalog/dataset/cc7737e6-94e6-400b-a5f9-56ea5a92b3a5/resource/444a4c82-768b-4b79-808c-96e3a3628389/download/infrastruttura-porto.csv (VERIFICATO 200, 0,08 MB, «;», 206 opere portuali con POINT WGS84, CC BY 4.0).
  - Assoporti: statistiche per AdSP in PDF/Excel. NON VERIFICATO come file diretto.
- Limiti onesti: l'ISTAT dà i porti con traffico rilevante (41), contro i 136 USACE. Le unità sono tonnellate metriche, non short tons. Il porto è un punto, non un'area statistica.

## 5. Aeroporti (passeggeri e merci annui)
- Equivalente americano: FAA enplanements CY2025 + all-cargo landed weight, posizioni NASR.
- Fonte scelta: Eurostat avia_paoa (passeggeri per aeroporto) + avia_gooa (merci e posta per aeroporto); coordinate da OurAirports.
- URL download: passeggeri https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/A.PAS.PAS_CRD...?format=SDMX-CSV&startPeriod=2024&compressed=false (VERIFICATO http 200, 1,32 MB, SDMX-CSV); merci https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_gooa/A.T....?format=SDMX-CSV&startPeriod=2024&compressed=false (VERIFICATO http 200, 7,75 MB); coordinate https://davidmegginson.github.io/ourairports-data/airports.csv (VERIFICATO http 200, 12,8 MB, CSV)
- Formato e struttura: avia_paoa: freq, unit, tra_meas (PAS_CRD = passeggeri trasportati), rep_airp (IT_LIRF…), schedule (SCHED/NSCHED/TOTAL/UNK), tra_cov (TOTAL/NAT/INTL…), TIME_PERIOD, OBS_VALUE. Va filtrato schedule=TOTAL e tra_cov=TOTAL, altrimenti si conta due volte. avia_gooa ha le stesse dimensioni in un altro ordine; tra_meas=FRM_LD_NLD (caricate + scaricate) in tonnellate. OurAirports: ident/icao_code, iata_code, latitude_deg, longitude_deg, type, scheduled_service.
- Granularità e copertura: aeroporto (codice ICAO). 36 aeroporti italiani nel 2024, 2025 disponibile. Esempi 2024: Fiumicino 48.680.785 passeggeri; Malpensa merci 731.611 t. OurAirports: 1.158 righe italiane (25 large, 48 medium, 45 con voli di linea).
- Licenza: Eurostat, riuso libero con citazione (CC BY 4.0). OurAirports: pubblico dominio.
- Come si usa nel gioco: infrastructure.json → airports (enplanements = passeggeri totali, cargo in tonnellate al posto delle libbre, hub class ricalcolata a soglie italiane).
- Alternative:
  - Assaeroporti, https://assaeroporti.com/statistiche/: VERIFICATO http 200, ma è una pagina HTML con tabelle (circa 40 aeroporti, anche mensili), non un file. Si può fare scraping, licenza non chiara.
  - ENAC, Dati di traffico 2024: https://www.enac.gov.it/app/uploads/2025/07/Dati-di-traffico-2024-v.0.7_cover_c.pdf (link trovato, PDF NON scaricato).
  - MIT AINOP infrastruttura-aeroporto.csv (stesso dataset dei porti): non scaricato.
- Limiti onesti: Eurostat include solo gli aeroporti sopra 150.000 passeggeri l'anno (36 contro 368 USA). PAS_CRD conta arrivi più partenze, non i soli imbarchi come FAA, quindi per confrontarlo con «enplanements» va diviso circa per 2.

## 6. Strade e ferrovie
- Equivalente americano: Natural Earth 1:10m roads (Interstate + highway con scalerank ≤6) e railroads (scalerank ≤7), campionati ogni 4 km sugli esagoni.
- Fonte scelta: Natural Earth 10m v5.1.2 (strade e ferrovie) per coerenza con l'originale, con l'avvertenza sul filtro (vedi sotto). Per le autostrade, meglio OSM highway=motorway.
- URL download: https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_roads.geojson (VERIFICATO http 200, 50,5 MB, GeoJSON) e .../ne_10m_railroads.geojson (VERIFICATO http 200, 39,6 MB, GeoJSON)
- Formato e struttura: roads: scalerank, featurecla, type (Major Highway, Secondary Highway, Road, Ferry Route), sov_a3, name, length_km, toll, expressway… railroads: rwdb_rr_id, mult_track, electric, category, scalerank, continent.
- Granularità e copertura: linee. Misurate ritagliando sul poligono Italia di ne_10m_admin_0_countries v5.1.2:
  - Strade: 442 feature dentro l'Italia, 17.328 km (Major Highway 95 feature, circa 6.350 km; Secondary 158; Road 184; Ferry 5). 99 feature con expressway=1.
  - Ferrovie: 277 feature, 11.790 km, tutte category=2, electric=0 (campo vuoto).
  - IMPORTANTE: il filtro sov_a3 = "ITA" restituisce 0 feature, perché in v5.1.2 le strade italiane hanno sov_a3 nullo. Bisogna ritagliare per poligono (o bbox 6.6–18.6 E, 35.4–47.1 N, che però prende anche Svizzera, Slovenia, Corsica, Tunisia: 829 strade e 571 ferrovie).
- Licenza: Natural Earth, pubblico dominio.
- Come si usa nel gioco: infrastructure.json → roads (classe 0 = autostrade, classe 1 = altre), rail (tier 0/1).
- Alternative:
  - OSM highway=motorway via Overpass (`way["highway"="motorway"](area.a); out geom qt;`): VERIFICATO http 200, 27,2 MB JSON, 25.818 way, 14.861 km di carreggiate. Le due direzioni sono separate, quindi circa 7.400 km di rete, in linea con la rete autostradale italiana. ODbL. Ha ref (A1, A14…) per la classe 0.
  - OSM railway=rail senza service (`way["railway"="rail"][!"service"](area.a); out tags geom qt;`): VERIFICATO http 200, 53,6 MB, 49.879 way, 26.706 km di binari (main 15.766, branch 10.152; elettrificati 22.102). Le linee a doppio binario a volte sono mappate due volte, quindi i km di linea sono meno. Ha usage per il tier.
  - RFI Open Data (https://www.rfi.it/rfi/LINEE-STAZIONI-E-TERRITORIO/Open-Data): pagina raggiunta (200), nessun file di rete scaricabile trovato. NON VERIFICATO.
  - MASE Geoportale nazionale, «rete ferroviaria» (scheda INSPIRE con shapefile/WMS/WFS): NON VERIFICATO, nessun URL diretto ricavato.
  - MIT AINOP infrastrutture-ferroviarie-tratte.csv: VERIFICATO 200, 0,8 MB, ma sono 3.655 opere puntuali (POINT), non la rete. Inutile per le linee.
  - AISCAT: traffico per tratta autostradale in PDF mensili. NON VERIFICATO.
- Limiti onesti: Natural Earth copre l'Italia in modo grossolano ma usabile. Le «Major Highway» (circa 6.350 km) sono vicine alla rete autostradale, mentre le ferrovie (11.790 km) sono circa il 70% della rete RFI, che è di circa 16.800 km per RFI (cifra non verificata qui). Mancano elettrificazione e alta velocità come attributo. Se serve distinguere AV e autostrade per numero, conviene OSM (ODbL, da citare).

## 7. Siti geotermici, dighe e grandi invasi
- Equivalente americano: tipo geothermal da EIA-860M (MW per esagono ≥100 MW). Per dighe e Aqueduct l'originale non ha un tipo dedicato in resources.json; i 21 tipi non includono dighe.
- Fonte scelta (dighe): MIT, Direzione generale dighe, «Grandi dighe italiane» (attributi) + MIT AINOP, «Infrastrutture dighe e risorse idriche» (coordinate).
- URL download: https://dati.mit.gov.it/catalog/dataset/c6856ab7-7f9c-4801-9f25-8f4dd6885ab3/resource/47809210-3302-4c7a-9d48-35fff2f896b3/download/grandi-dighe-italiane.csv (VERIFICATO http 200, 0,05 MB, text/csv) e https://dati.mit.gov.it/catalog/dataset/cc7737e6-94e6-400b-a5f9-56ea5a92b3a5/resource/1665eafb-030e-4da0-bdeb-3119ab522c84/download/infrastruttura-dighe-risorse-idriche.csv (VERIFICATO http 200, 0,34 MB, text/csv)
- Formato e struttura: Grandi dighe: cp1252, virgola, decimali con la virgola tra virgolette. Colonne: Diga, Utilizzazione prevalente, Prov., Regione, Altezza (m) L.584/94, Volume (milioni di m³) L.584/94, Classifica diga, Anno inizio lavori, Anno fine lavori. Nessuna coordinata. AINOP: cp1252, «;». Colonne: codice_iop, conferente, tipologia_infrastruttura (IDRICA_DIGA 537), nome_opera, coordinate_geografiche (POINT lon lat, EPSG:4326), regione, provincia, comune, concessionario…
- Granularità e copertura: punto. 532 grandi dighe (aggiornamento 04/03/2022), volume totale 13.754 milioni di m³ (23 senza volume numerico, es. «I.A.»). Utilizzo: idroelettrico 310, irriguo 138, potabile 40, industriale 15, laminazione 11, nessuno 9, varie 8. Il join per nome con AINOP (aggiornamento 25/11/2025) trova la coordinata per 532 dighe su 532.
- Licenza: CC BY 4.0 (catalogo dati.mit.gov.it).
- Come si usa nel gioco: un nuovo tipo «diga / invaso» in resources.json (value = milioni di m³, detail = uso prevalente e anno), oppure un supporto al tipo hydro.
- Fonte scelta (geotermia): UNMIG, titoli geotermici + Inventario nazionale delle risorse geotermiche; le centrali vengono dalla voce 1 (JRC: 31 unità geotermiche, 825 MW; WRI: 33 impianti).
  - https://unmig.mase.gov.it/wp-content/uploads/dati/kml/titoli-geotermia.kml: VERIFICATO http 200, 0,24 MB, KML «al 31/10/2026». 29 titoli: 12 concessioni di coltivazione, 14 permessi di ricerca, 3 altri.
  - https://unmig.mase.gov.it/wp-content/uploads/2020/04/potenziale-geotermico.zip: VERIFICATO http 200, 14,1 MB, zip con shapefile Comune_potenziale_geotermico (8.101 poligoni comunali, campo ISTAT, temperatura media/min/max a 1.000, 2.000 e 3.000 m, flusso di calore, tetto dei carbonati; proiezione WGS84 UTM 32N; dati del 2017).
  - https://unmig.mase.gov.it/wp-content/uploads/2019/04/pozzi.xlsx: VERIFICATO http 200, 0,08 MB, circa 950 pozzi geotermici, dati al 31/12/1994. La longitudine è riferita a Monte Mario (es. «01°27'48" W»), va convertita aggiungendo 12°27'08,4" E.
  - Anche flusso-calore.zip (VERIFICATO 200, 1,16 MB, GeoTIFF), t-1000/2000/3000.zip, sorgenti.xlsx, zonazione.xlsx (non scaricati).
  - Licenza: NON VERIFICATO, come per la voce 3.
- Alternative:
  - WRI Aqueduct 4.0: https://files.wri.org/aqueduct/aqueduct-4-0-water-risk-data.zip (VERIFICATO http 206 con Range sui primi 100 KB, 261,5 MB totali, zip; contiene Aqueduct40_README.xlsx e CVS/Aqueduct40_baseline_annual_y2023m07d05.csv). È rischio idrico per bacino, non un elenco di dighe. CC BY 4.0.
  - OSM waterway=dam / man_made=adit: VERIFICATO, 2.919 elementi (conteggio misto, ODbL).
  - GRanD / Global Dam Watch: NON VERIFICATO in questo giro.
- Limiti onesti: le dighe MIT hanno l'altezza secondo la L.584/94 e il volume di progetto, non l'invaso reale. Il join per nome funziona oggi (532/532), ma va ricontrollato a ogni aggiornamento. Per la geotermia i MW stanno solo nei dataset di centrali (JRC/WRI). I titoli UNMIG danno l'area, il potenziale comunale dà una «lente» continua, che l'originale non ha.

## Tabella riassuntiva

| voce | fonte | granularità | stato |
|---|---|---|---|
| Centrali elettriche | JRC-PPDB-OPEN v1.0 (Zenodo API) + WRI GPPD v1.3 per le coordinate | punto (unità/impianto) | VERIFICATO |
| Centrali, alternativa OSM | Overpass power=plant | punto | VERIFICATO (ODbL) |
| Global Energy Monitor GIPT | GEM | punto | NON VERIFICATO (modulo con email) |
| Batterie | ANIE/Terna Osservatorio SdA Q4 2025 | regione (PDF) | VERIFICATO (solo PDF) |
| Miniere e cave | ISTAT DCCV_CAVE_MIN (SDMX) | regione | VERIFICATO |
| Cave, geometrie | OSM landuse=quarry | poligono | VERIFICATO (conteggio) |
| Concessioni idrocarburi | UNMIG titoli-idrocarburi.kml | poligono (titolo) | VERIFICATO |
| Produzione idrocarburi | UNMIG produzione-2026.csv | concessione, mensile 2004–2026 | VERIFICATO |
| Pozzi, piattaforme, centrali O&G | UNMIG KML | punto | VERIFICATO |
| Porti | ISTAT TRAMAR_3 (SDMX) | porto (41), 2024–2025 | VERIFICATO |
| Porti, alternativa | Eurostat mar_go_qm_it | porto (38), trimestrale | VERIFICATO |
| Coordinate porti | UN/LOCODE + MIT AINOP porto | punto | VERIFICATO (alcuni buchi) |
| Aeroporti passeggeri e merci | Eurostat avia_paoa / avia_gooa | aeroporto (36) | VERIFICATO |
| Coordinate aeroporti | OurAirports | punto | VERIFICATO |
| Strade | Natural Earth 10m roads v5.1.2 (ritaglio per poligono) | linea, 17.328 km | VERIFICATO (sov_a3 ITA = 0) |
| Ferrovie | Natural Earth 10m railroads v5.1.2 | linea, 11.790 km | VERIFICATO |
| Autostrade e ferrovie, alternativa | OSM motorway / railway=rail | linea | VERIFICATO (ODbL) |
| Rete RFI ufficiale | RFI Open Data / MASE Geoportale | linea | NON VERIFICATO (nessun file trovato) |
| Grandi dighe | MIT Grandi dighe + AINOP dighe | punto (join 532/532) | VERIFICATO |
| Geotermia | UNMIG titoli-geotermia.kml, potenziale geotermico per comune, pozzi.xlsx | poligono / comune / punto | VERIFICATO |
| Rischio idrico | WRI Aqueduct 4.0 | bacino | VERIFICATO (Range 206) |
