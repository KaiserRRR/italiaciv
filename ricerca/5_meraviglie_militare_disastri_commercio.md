# Ambito 5 — meraviglie, militare, disastri, commercio

Ricerca del 27/11/2026. Ogni URL indicato come VERIFICATO è stato scaricato con curl in questa sessione (file di prova nello scratchpad, non nel progetto).
Durante la ricerca due servizi erano irraggiungibili o guasti: esploradati.istat.it (connessione rifiutata su 443 per tutta la sessione) e il WFS MASE (risponde, ma il database dietro dà errore). Le voci che dipendono da loro sono segnate.

## 1. Parchi nazionali con confini (e visitatori)
- Equivalente americano: NPS boundaries + NPS visits (parks.json / wonders.json)
- Fonte scelta: VI Elenco Ufficiale Aree Protette (EUAP), servizio WFS "SP.SITIPROTETTI.EUAP" — MASE, Geoportale Nazionale
- URL download: http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/EUAP.map&service=WFS&version=1.1.0&request=GetFeature&typeName=SP.SITIPROTETTI.EUAP&srsName=EPSG:4326          (stato: NON VERIFICATO: GetCapabilities risponde http 200, 9,7 KB, e descrive il layer, ma GetFeature restituisce sempre un'eccezione mapserver "Database connection failed" (sei tentativi tra le 10:30 e le 11:15). Il servizio esiste, il backend PostGIS era giù.)
- Formato e struttura: GML (WFS 1.1.0). Campi dichiarati nel GetCapabilities: area_mq, perimeter, hectares, codiceap, tipo (tipo di area protetta, quindi i parchi nazionali si filtrano da qui), nome_gazz, sup_ha_g_u (ettari a terra da GU), sup_sea_g (ettari a mare), id
- Granularità e copertura: poligoni delle singole aree protette, tutta Italia, VI elenco (2010). Numero di feature non verificato
- Licenza: NON VERIFICATO (non esposta nel GetCapabilities)
- Come si usa nel gioco: poligoni dei parchi sulla mappa (le "meraviglie naturali"), tooltip con nome e superficie
- Alternative:
  - OpenStreetMap via Overpass, relation boundary=national_park — VERIFICATO http 200 (overpass-api.de, bbox Italia, `out tags`): 47 relazioni nel riquadro, tra cui i parchi nazionali italiani (Gran Paradiso, Stelvio, Abruzzo Lazio e Molise, Cilento, Gargano, Vesuvio, Majella, Cinque Terre, Aspromonte, ecc.) più alcune di paesi confinanti da scartare con un filtro sul confine ISTAT. Geometria completa con `out geom`. Licenza ODbL. È la strada più affidabile oggi.
  - EEA CDDA (Nationally designated areas, contiene la EUAP) v23 2024-2025: https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natda-poly_p_2024-2025_v23_r00 — NON VERIFICATO: sdi.eea.europa.eu non raggiungibile da qui (timeout di connessione)
  - WDPA / Protected Planet: download per paese con token API o dal sito, uso commerciale vietato. Non provato
- Limiti onesti: la EUAP è ferma al 2010 per le aree regionali. Visitatori dei parchi nazionali: non esiste una serie ufficiale aperta paragonabile a NPS visits. Gli enti parco pubblicano numeri sparsi in relazioni. Nel gioco i parchi vanno mostrati senza visitatori, oppure si usano solo le aree archeologiche MiC (voce 2) per la lente "visitatori".

## 2. Musei, monumenti e aree archeologiche statali con visitatori e coordinate
- Equivalente americano: parchi NPS più visitati e landmark (wonders.json)
- Fonte scelta: Tavola 7 "Visitatori e introiti di musei, monumenti e aree archeologiche statali, anno 2025" — MiC, Ufficio di Statistica (DG Bilancio), unita alle coordinate del dataset LOD "Luoghi della cultura" — MiC, dati.cultura.gov.it
- URL download:
  - visitatori: https://statistica.cultura.gov.it/wp-content/uploads/2026/11/MUSEI_TAVOLA7_2025.xlsx          (stato: VERIFICATO http 200, 0,09 MB, xlsx)
  - coordinate: endpoint SPARQL https://dati.cultura.gov.it/sparql con la query qui sotto, `format=text/csv`          (stato: VERIFICATO http 200, 0,91 MB, text/csv, 6.125 righe)
    ```
    PREFIX geo:<http://www.w3.org/2003/01/geo/wgs84_pos#>
    SELECT ?s ?name ?lat ?long WHERE {
      ?s a <http://dati.beniculturali.it/cis/CulturalInstituteOrSite> ;
         <http://dati.beniculturali.it/cis/institutionalCISName> ?name ;
         geo:lat ?lat ; geo:long ?long .
      FILTER(STRSTARTS(STR(?s),"http://dati.beniculturali.it/mibact/luoghi/")) } LIMIT 10000
    ```
- Formato e struttura:
  - Tavola 7: xlsx con intestazioni su più righe; colonne Regione, Sovrastruttura, Denominazione Istituto, Ingresso (Gratuito / A pagamento), Provincia, Comune, Paganti, Non paganti, Totale visitatori, Rientri, Totale ingressi, Introiti. Testo con caratteri cp1252 rovinati in qualche cella. La regione è indicata solo sulla prima riga del gruppo (va propagata in giù).
  - SPARQL: CSV con s (URI), name, lat, long (WGS84). Il grafo mibact/luoghi conta 6.721 luoghi, 6.125 con coordinate.
- Granularità e copertura: singolo istituto con comune, circa 610 righe (istituti statali, anno 2025; quelli a zero sono chiusi o non rilevati). Le altre tavole: T1 serie 1996-2025, T2-T3 per provincia, T6 per regione, T8 top 30, T9 istituti autonomi
- Licenza: NON VERIFICATO per le tavole (nessuna licenza indicata sul sito). Per i LOD MiC il portale rimanda alla IODL 2.0 (link in cultura.gov.it/open-data-e-linked-data), da confermare
- Come si usa nel gioco: punti "meraviglia" con dimensione proporzionale ai visitatori, top-N per regione nella lente cultura, somma visitatori per comune/SLL
- Alternative: Tavole 2025 in PDF stesso sito. Indici file elencabili via WordPress REST: https://statistica.cultura.gov.it/index.php?rest_route=/wp/v2/media&search=TAVOLA (VERIFICATO). Copia comunale CSV a Milano (ds513, non provata)
- Limiti onesti: le tavole non hanno codici né coordinate, quindi l'unione con i LOD va fatta per nome e comune (fuzzy, con controllo manuale sui grandi). Coprono solo i luoghi statali: Vaticani, musei civici e privati restano fuori (Musei Vaticani, Egizio di Torino ecc. non ci sono).

## 3. Siti UNESCO in Italia con coordinate
- Equivalente americano: landmark / World Heritage in wonders.json
- Fonte scelta: World Heritage List, syndication XML — UNESCO World Heritage Centre
- URL download: https://whc.unesco.org/en/list/xml/          (stato: VERIFICATO http 200, 2,5 MB, application/xml. Attenzione: Cloudflare rifiuta lo User-Agent "Mozilla/5.0" nudo (403 "Just a moment"); passa con uno User-Agent da browser completo e `Accept: application/xml`)
- Formato e struttura: `<query><row>` con id_number, name_en, category (Cultural/Natural/Mixed), date_inscribed, iso_code (lista separata da virgole), states, regions, danger, criteria_txt, short_description, http_url, image_url, geolocations/poi (latitude, longitude, iso2, un punto per ogni componente del sito)
- Granularità e copertura: 1.273 siti nel mondo; 62 con "it" in iso_code (56 culturali, 6 naturali), compresi i transnazionali; un punto per ogni componente
- Licenza: NON VERIFICATO (condizioni d'uso del WHC non lette)
- Come si usa nel gioco: icone "meraviglia" sulla mappa, con anno d'iscrizione e tipo
- Alternative: https://whc.unesco.org/en/list/json/ (stessa protezione Cloudflare, non riprovato con UA completo)
- Limiti onesti: per i siti seriali e transnazionali bisogna tenere solo i poi con iso2=it. Nessun perimetro (solo punti).

## 4. Università con iscritti e fondi di ricerca
- Equivalente americano: NSF HERD (spesa in R&S) + IPEDS (iscritti)
- Fonte scelta: Portale open data USTAT — MUR (iscritti per ateneo e per corso, anagrafica atenei) + CORDIS — Commissione europea (fondi Horizon 2020 e Horizon Europe per organizzazione)
- URL download:
  - iscritti per ateneo: https://dati-ustat.mur.gov.it/dataset/3dd9ca7f-9cc9-4a1a-915c-e569b181dbd5/resource/32d26e28-a0b5-45f3-9152-6072164f3e63/download/02_iscrittixateneo.csv          (stato: VERIFICATO http 200, 0,16 MB, text/csv)
  - iscritti per corso con comune della sede: https://dati-ustat.mur.gov.it/dataset/3dd9ca7f-9cc9-4a1a-915c-e569b181dbd5/resource/ad5a1516-ccd3-4eb8-a889-f584f04de578/download/13_iscrittixcorso.csv          (stato: VERIFICATO http 200, 8,2 MB, text/csv)
  - anagrafica atenei: https://dati-ustat.mur.gov.it/dataset/bed0c71e-9f86-4a0f-a266-963b6f7bbbd2/resource/820aefe6-0662-4656-84ec-d8859a2a3b7e/download/01_atenei.csv          (stato: VERIFICATO http 200, 0,015 MB, text/csv)
  - fondi H2020: https://cordis.europa.eu/data/cordis-h2020projects-csv.zip          (stato: VERIFICATO http 200, 55 MB, zip)
  - fondi Horizon Europe: https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip          (stato: VERIFICATO con HEAD http 200, 38 MB, zip; non scaricato per intero)
- Formato e struttura:
  - 02_iscrittixateneo.csv: separatore `;`, codifica cp1252 (non UTF-8), colonne AnnoA; AteneoNOME; AteneoCOD; SESSO; Iscritti
  - 13_iscrittixcorso.csv: `;`, cp1252, colonne AnnoA; AteneoCOD; AteneoNOME; ClasseNUMERO; CorsoNOME; SedeP (provincia ISTAT); SedeC (codice comune ISTAT della sede del corso); GruppoCODICE; Sesso; Iscritti
  - 01_atenei.csv: `;`, UTF-8 con BOM, colonne COD_Ateneo; NomeEsteso; NomeOperativo; Status; Descrizione; StataleLibera; Indirizzo; CITTA; PROVINCIA; REGIONE; NOME_REGIONE_MACRO
  - CORDIS organization.csv (nello zip): `;` con virgolette, colonne projectID, organisationID, vatNumber, name, activityType (HES = università), city, country, nutsCode, geolocation ("lat,lon"), role, ecContribution, netEcContribution, totalCost
- Granularità e copertura: per ateneo, 92 atenei nel 2024/25 (2.040.618 iscritti), serie dal 2000/01 al 2025/26 (4.363 righe). Per comune della sede, 227 comuni nel 2024/25 (93.042 righe dal 2019/20). Anagrafica: 112 atenei. CORDIS H2020: 17.262 partecipazioni italiane, con coordinate e NUTS3
- Licenza: USTAT Italian Open Data License v2.0 (dichiarata nelle risorse CKAN). CORDIS: dati aperti della Commissione (riuso consentito con citazione, non riletto)
- Come si usa nel gioco: punti università (sede legale dall'anagrafica, geocodificata, oppure il comune SedeC), dimensione = iscritti; "spesa in ricerca" = somma ecContribution CORDIS per ateneo (match su vatNumber/nome) più FFO
- Alternative: FFO 2026 per ateneo, Tabelle 1-4 DM 982/2026: https://www.mur.gov.it/sites/default/files/2026-08/Decreto%20Ministeriale%20n.%20982%20-%20TABELLE%201-2-3-4%20FFO%202026.pdf (VERIFICATO http 200, 0,2 MB, PDF di 12 pagine, tabella per ateneo estraibile con pypdf; solo PDF, niente xlsx trovato). PRIN per ateneo: non cercato. Spesa R&S delle università per regione: ISTAT (rilevazione R&S), NON VERIFICATO perché esploradati.istat.it non era raggiungibile
- Limiti onesti: non esiste un equivalente di HERD (spesa totale in R&S per ateneo). L'FFO è finanziamento ordinario (didattica e ricerca insieme), CORDIS copre solo i fondi europei. L'anagrafica non ha coordinate: vanno ricavate dall'indirizzo o dal comune.

## 5. Installazioni militari con coordinate e confini, personale, spesa
- Equivalente americano: DoD MIRTA (confini delle basi), DMDC (personale per stato), OLDCC (spesa per luogo)
- Fonte scelta: OpenStreetMap via Overpass API (landuse=military, military=*) — comunità OSM
- URL download: POST a https://overpass.kumi.systems/api/interpreter (oppure https://overpass-api.de/api/interpreter) con query `[out:json][timeout:180];area["ISO3166-1"="IT"][admin_level=2]->.a;nwr["landuse"="military"](area.a);out geom;`          (stato: VERIFICATO http 200: conteggio su tutta Italia con `out count`, 3.321 oggetti landuse=military (109 nodi, 3.037 way, 175 relazioni) e 6.820 oggetti con chiave military; prova piccola su Roma con `out center` restituisce caserme con nome, es. "Caserma Piave". overpass-api.de ha risposto 502 "at capacity" alla query nazionale e 406 al GET senza User-Agent: usare POST e uno User-Agent esplicito)
- Formato e struttura: JSON Overpass (elements con type, id, lat/lon o geometry, tags: military=barracks/airfield/naval_base/training_area/range…, name, operator)
- Granularità e copertura: singolo sito con poligono, tutta Italia, snapshot OSM corrente (il mirror kumi aveva dati al 01/06/2026)
- Licenza: ODbL (attribuzione "© OpenStreetMap contributors", share-alike sul database derivato)
- Come si usa nel gioco: poligoni/punti delle installazioni (lente militare), conteggio e superficie per comune/regione
- Alternative:
  - Spesa: Eurostat COFOG gov_10a_exp, GF02 Difesa, totale PA — VERIFICATO http 200 (API statistics 1.0): 22.726 (2020), 24.994 (2021), 24.037 (2022), 25.513 (2023), 28.301 (2024) milioni di euro. Solo nazionale
  - Personale per regione: nessun dataset aperto trovato. La Difesa pubblica solo PDF (tassi di assenza, conto annuale per Forza armata). Pista da verificare: RGS Conto annuale (personale per comparto "Forze armate" e regione di servizio), NON VERIFICATO. Censimento ISTAT per professione "Forze armate" per comune, NON VERIFICATO (ISTAT irraggiungibile)
  - Basi USA/NATO in Italia: nessuna fonte ufficiale aperta; in OSM sono taggate come le altre
- Limiti onesti: OSM non è ufficiale. La copertura è buona per caserme, aeroporti e poligoni, ma i nomi e i tipi sono disomogenei e i siti riservati possono mancare. Non c'è personale per sito né spesa per luogo: la lente "militare" in Italia sarà fatta di presenza e superficie, non di dipendenti e dollari come in usaciv.

## 6. Dichiarazioni di stato di emergenza (luogo, data, tipo di evento)
- Equivalente americano: OpenFEMA Disaster Declarations
- Fonte scelta: Tabelle degli stati di emergenza (amministrazione trasparente, art. 42 d.lgs. 33/2013) — Dipartimento della Protezione Civile
- URL download:
  - meteo-idro e deficit idrico: https://www.protezionecivile.gov.it/static/c0fdfb1cbb2ba0f52c8a8e204b37d5db/stati-di-emergenza-meteo-idro-deficit-idrico-marzo-2026.xlsx          (stato: VERIFICATO http 200, 0,12 MB, xlsx)
  - sismico e vulcanico: https://www.protezionecivile.gov.it/static/e72ae6b83e3a20085a544514d31e1a2a/stati-di-emergenza-rischio-sismico-e-vulcanico-marzo-2026.xlsx          (stato: VERIFICATO http 200, 0,03 MB, xlsx)
  - ambientale, sanitario, tecnologico, incendi: https://www.protezionecivile.gov.it/static/151b23fed04ccc641fdafcc05ef703f4/stati-emergenza-ambientale-sanitario-tecnologico-incendi-ospedaliero-marzo-2026.xlsx          (stato: VERIFICATO http 200, 0,03 MB, xlsx)
  - non gestiti dal Dipartimento: https://www.protezionecivile.gov.it/static/0d255ecbe5d177d32e0776bb716f31ff/stati-di-emergenza-non-gestiti-dal-dipartimento-13-giugno-2025.xlsx          (stato: VERIFICATO http 200, 0,02 MB, xlsx)
- Formato e struttura: xlsx, un foglio, intestazione su due righe. Colonne: Regione, Provincia (testo, es. "Teramo, Pescara e Chieti" o "Tutte le province"), Evento (descrizione libera con date dell'evento), Delibera dichiarazione (data, a volte testo con più date), Delibera proroga, Scadenza, Ordinanze OCDPC, Commissario delegato, Contabilità speciale, Importo segnalato dalla Regione (soccorso, ripristino servizi, riduzione rischio, ripristino strutture, totale), Importo assegnato in delibera, Importo trasferito, Ricognizione fabbisogni (patrimonio pubblico, privato, attività produttive, totale), Risorse per danni privati/attività produttive. Alcuni totali sono formule (`=SUM(...)`), da ricalcolare
- Granularità e copertura: regione più elenco di province in testo, niente comuni. Meteo-idro: circa 190 righe, delibere dal 09/05/2013 al 10/03/2026. Sismico: 17 righe, ambientale: 16, non gestiti: 7. I nomi dei file cambiano a ogni aggiornamento: rileggere i link dalle pagine HTML (sezione "Interventi straordinari e di emergenza")
- Licenza: NON VERIFICATO (non indicata sul file né nella pagina)
- Come si usa nel gioco: evento "disastro" sulla mappa per regione/provincia con data e tipo (alluvione, frana, sisma, siccità…), conteggio dichiarazioni per regione dal 2013 (come i conteggi FEMA per stato)
- Alternative: Gazzetta Ufficiale (delibere del Consiglio dei ministri, testo, non provato). dati.gov.it: nessun dataset nazionale (cercato con l'API CKAN, VERIFICATO: 0 risultati utili). Repo GitHub pcm-dpc: esistono COVID-19, bollettini, DPC-Mappe, ma nessuno sugli stati di emergenza (il repo Eventi contiene solo eventi di comunicazione)
- Limiti onesti: copre dal maggio 2013 in poi (prima non c'è in tabella). Il tipo di evento va classificato dal testo libero (regex: alluvion|esondaz|frana|sism|terremot|siccit|deficit idrico|mareggiat|neve|incend|vulcan|eruz). Non c'è il comune: per la mappa si colora la provincia o la regione.

## 7. Pericolosità e danni (frane, alluvioni, terremoti, eventi più costosi)
- Equivalente americano: NOAA billion-dollar disasters (più le mappe di rischio)
- Fonte scelta: IdroGEO, indicatori di rischio frane e alluvioni per comune — ISPRA; catalogo terremoti INGV (FDSN) e catalogo storico CPTI15 — INGV; per i danni, le colonne "fabbisogni" delle tabelle DPC (voce 6)
- URL download:
  - elenco comuni IdroGEO: https://idrogeo.isprambiente.it/api/pir/comuni          (stato: VERIFICATO http 200, 2,2 MB, JSON, 7.899 comuni con uid = codice ISTAT)
  - indicatori per comune: https://idrogeo.isprambiente.it/api/pir/comuni/{codice_istat} (es. /015146 Milano)          (stato: VERIFICATO http 200, circa 3 KB, JSON, 134 campi). Esistono anche /api/pir/regioni/{id}, /api/pir/province/{id}, /api/pir/italia (VERIFICATI http 200)
  - terremoti strumentali: https://webservices.ingv.it/fdsnws/event/1/query?starttime=1985-01-01&endtime=2026-11-26&minlat=35.5&maxlat=47.2&minlon=6.5&maxlon=18.6&minmag=4&format=text&limit=20000          (stato: VERIFICATO http 200, 0,1 MB, text/plain, 824 eventi M≥4)
  - terremoti storici: https://emidius.mi.ingv.it/CPTI15-DBMI15/data/CPTI15_v4.0.xlsx          (stato: VERIFICATO http 200, 1,4 MB, xlsx)
- Formato e struttura:
  - IdroGEO comune: JSON con uid, nome, breadcrumb (regione, provincia), extent, ar_kmq, aree a pericolosità idraulica (ar_id_p3/p2/p1 in km² e %), aree a pericolosità frana (ar_fr_p4/p3/p2/p1/aa), popolazione, famiglie, edifici, imprese e beni culturali esposti per classe (pop_idr_p3…, pop_fr_p4…, ed_*, im_*, bbcc_*), n_vir (inventario frane)
  - INGV text: `|` separatore, EventID|Time|Latitude|Longitude|Depth/Km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName|EventType
  - CPTI15: fogli about, format, catalogue (4.894 terremoti, anni 1005-2020), colonne N, Sect, Year, Mo, Da, Ho, Mi, Se, EpicentralArea, LatDef, LonDef, DepDef, IoDef, MwDef, ErMwDef, Imax…
- Granularità e copertura: IdroGEO per comune (7.899, mosaicatura PAI più recente); INGV evento puntuale; CPTI15 evento puntuale dal 1000 al 2020; danni per stato di emergenza (regione/province)
- Licenza: IdroGEO NON VERIFICATO (ISPRA lo presenta come open data, licenza non letta); CPTI15 CC BY 4.0 secondo la nota descrittiva v4.0 (fonte secondaria, non riletta); INGV FDSN NON VERIFICATO (di norma CC BY 4.0)
- Come si usa nel gioco: lente "rischio" per comune (percentuale di popolazione in aree P3 alluvione e P3+P4 frana), terremoti come eventi storici (i più forti come "catastrofi" con data e Mw), "eventi più costosi" ordinando gli stati di emergenza per ricognizione fabbisogni totale
- Alternative: download massivi IdroGEO di frane ed eventi (shapefile/GeoJSON), es. https://idrogeo.isprambiente.it/opendata/eventi/eventi_ispra_opendata.zip (VERIFICATO con HEAD http 200, 0,13 MB, zip); il link è nel bundle JS della pagina open data. EM-DAT (danni per evento) richiede registrazione
- Limiti onesti: per gli indicatori IdroGEO non c'è un file unico, servono 7.899 chiamate (script, pochi KB l'una: va fatto con calma e una pausa tra le richieste). Non esiste un elenco ufficiale italiano "eventi da oltre un miliardo" con danni stimati in modo omogeneo: le cifre DPC sono fabbisogni segnalati dalle Regioni e ricognizioni dei commissari, non danni assicurati o economici totali, e partono dal 2013. Per i grandi sismi (L'Aquila 2009, Emilia 2012, Centro Italia 2016) il danno va preso da atti specifici, NON VERIFICATO qui.

## 8. Flussi di merci tra regioni/province (origine-destinazione, tonnellate, per modo)
- Equivalente americano: FAF5 (Freight Analysis Framework)
- Fonte scelta: Eurostat, trasporto merci su strada nazionale per regione di carico e di scarico NUTS3 (road_go_na_rl3g, road_go_na_ru3g) + trasporto ferroviario per coppia di regioni NUTS2 di carico/scarico (tran_r_rago)
- URL download:
  - strada, carico: https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/road_go_na_rl3g/?format=SDMX-CSV&compressed=false&startPeriod=2022          (stato: VERIFICATO http 200, 8,6 MB, SDMX-CSV)
  - strada, scarico: https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/road_go_na_ru3g/?format=SDMX-CSV&compressed=false&startPeriod=2022          (stato: VERIFICATO http 200, 8,8 MB, SDMX-CSV)
  - ferrovia O/D: https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/TRAN_R_RAGO?geo=IT&time=2020          (stato: VERIFICATO http 200, 0,05 MB, JSON-stat; filtrare per c_load/c_unload, es. ITC4→ITF3)
- Formato e struttura: SDMX-CSV con DATAFLOW, LAST UPDATE, freq, nst07 (gruppo merceologico NST2007), unit (THS_T), geo (NUTS3), TIME_PERIOD, OBS_VALUE. JSON-stat per tran_r_rago con dimensioni freq, unit (T), c_unload, c_load (446 regioni NUTS2), geo (paese dichiarante), time. Il filtro `geo=IT` in coda all'URL SDMX non funziona: il file contiene tutta l'UE e va filtrato sulle righe `IT…`
- Granularità e copertura: strada, provincia NUTS3 (circa 2.600 righe italiane per anno con il dettaglio merceologico), anni 2022-2025 nella prova (serie dal 2008); ferrovia, coppie di regioni NUTS2, solo anni 2005, 2010, 2015, 2020 (50 coppie con valore nel 2020)
- Licenza: Eurostat, riuso consentito con citazione (politica di riuso della Commissione, decisione 2011/833/UE)
- Come si usa nel gioco: lente "commercio": tonnellate caricate e scaricate per provincia (saldo = provincia che "produce" o "consuma" merci); archi tra regioni solo per la ferrovia
- Alternative:
  - Matrice O/D regionale su strada ISTAT (indagine sul trasporto merci su strada, tavole "per regione di origine e destinazione", esistenti almeno nelle edizioni fino al 2011): NON VERIFICATO, esploradati.istat.it irraggiungibile per tutta la sessione; l'Annuario statistico 2025 cap. 20 (PDF) non contiene la matrice. Da riprovare: è il vero equivalente di FAF5 per la strada
  - Osservatorio MIT sulla mobilità, report trimestrale con matrici O/D regionali 2025: solo PDF, non provato
  - Porti e aerei per NUTS2: Eurostat tran_r_mago_nm, tran_r_avgo_nm (esistono nel catalogo, non scaricati)
- Limiti onesti: Eurostat non pubblica la matrice O/D regionale su strada, solo carico e scarico separati: non si possono disegnare archi provincia-provincia come in FAF5 senza un modello gravitazionale (che andrebbe dichiarato come stima). La ferrovia ha gli archi, ma solo ogni cinque anni e con molte celle riservate.

## Tabella riassuntiva

| voce | fonte | granularità | stato |
|---|---|---|---|
| 1. Parchi nazionali, confini | EUAP WFS MASE; alternativa OSM boundary=national_park | poligono singola area | EUAP NON VERIFICATO (DB del WFS giù); OSM VERIFICATO |
| 1b. Visitatori parchi | nessuna fonte aperta | — | non esiste |
| 2. Musei e aree archeologiche statali | MiC Tavola 7 2025 + LOD Luoghi della cultura (SPARQL) | istituto con comune; coordinate puntuali | VERIFICATO (unione per nome da fare) |
| 3. Siti UNESCO | WHC syndication XML | sito con punti dei componenti | VERIFICATO (serve UA da browser) |
| 4. Università, iscritti | USTAT MUR (02, 13, 01_atenei) | ateneo; comune della sede del corso | VERIFICATO |
| 4b. Fondi ricerca | CORDIS H2020/Horizon Europe; FFO MUR (PDF) | organizzazione con coordinate; ateneo | VERIFICATO (FFO solo PDF) |
| 5. Installazioni militari | OSM Overpass landuse=military | sito con poligono | VERIFICATO (non ufficiale) |
| 5b. Personale militare per regione | nessuna fonte aperta trovata (pista RGS Conto annuale) | — | NON VERIFICATO |
| 5c. Spesa difesa | Eurostat COFOG GF02 | nazionale | VERIFICATO |
| 6. Stati di emergenza | DPC, 4 xlsx art. 42 | regione + province in testo | VERIFICATO (dal 2013) |
| 7a. Rischio frane/alluvioni | ISPRA IdroGEO API pir | comune | VERIFICATO (7.899 chiamate) |
| 7b. Terremoti | INGV FDSN + CPTI15 v4.0 | evento puntuale | VERIFICATO |
| 7c. Danni per evento | colonne fabbisogni xlsx DPC | stato di emergenza | VERIFICATO (non sono danni economici totali) |
| 8. Merci su strada | Eurostat road_go_na_rl3g / ru3g | provincia NUTS3, carico e scarico separati | VERIFICATO |
| 8b. Merci su ferrovia O/D | Eurostat tran_r_rago | coppie NUTS2, ogni 5 anni | VERIFICATO |
| 8c. Matrice O/D strada | ISTAT trasporto merci su strada | regione×regione | NON VERIFICATO (ISTAT irraggiungibile) |
