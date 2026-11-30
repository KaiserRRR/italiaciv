# Ambito 3_cittadini — citizens.json (le file di omini della City View)

Verifiche fatte il 27/11/2026 con curl dallo scratchpad. Nota per chi lavora dopo: dopo circa 15 chiamate in mezz'ora
l'endpoint `esploradati.istat.it` ha smesso di rispondere (connessione in timeout su 443, è il blocco per IP che ISTAT
applica a chi fa troppe richieste). Le voci marcate NON VERIFICATO per «blocco IP» sono nel catalogo dei dataflow
scaricato (13,9 MB, `https://esploradati.istat.it/SDMXWS/rest/dataflow/IT1/all/latest`) ma i loro dati non sono stati
scaricati. Nella pipeline conviene usare i file «bulk» zip (una chiamata sola) invece di molte query SDMX.

## Occupati per professione (grandi gruppi CP2011/ISCO)
- Equivalente americano: ACS 1-year C24010 (occupati civili 16+ per occupazione, per CBSA), righe workforce di citizens.json
- Fonte scelta: Censimento della popolazione 2011, «Caratteristiche dell'attività lavorativa» (DICA_CARATT_ATTL), occupati per «Attività lavorativa svolta» (grandi gruppi CP2011) — ISTAT
- URL download: https://esploradati.istat.it/databrowser/DWL/censtatv5db/Popolazione/DICA_CARATT_ATTL-data.zip          (stato: VERIFICATO http 200, 45,7 MB, application/x-zip-compressed)
- Formato e struttura: zip con `CSV - DATI SOLO CODICI - DATA ONLY CODES/DICA_CARATT_ATTL-data.csv` (separatore `|`, senza intestazione; l'ordine dei campi è quello del file `-it.csv`: ITTER107, TIPO_DATO_CENS_POP, SEXISTAT1, ETA1, STATCIV2, ISO1, TITOLO_STUDIO, PROFILO_PROF, OCCUPAZIONE, REGIME_ORARIO, ATECO_2007, CARATT_OCC, DURATA, TIME, Value, Flags) più `METADATA/DimOCCUPAZIONE-data.csv` (UTF-16). Codici OCCUPAZIONE: MANAG (1 dirigenti), PIS (2 intellettuali e scientifiche), TAP (3 tecniche), CSW (4 impiegati), SSW (5 commercio e servizi), AGRFORW (6 agricoltori), TW (7 artigiani e operai specializzati), PMO (8 conduttori di impianti), EO (9 non qualificate), AFO (forze armate), ALL. Totali: SEXISTAT1=9, ETA1=Y_GE15, STATCIV2=99, ISO1=ALL, TITOLO_STUDIO=99, PROFILO_PROF=99, ATECO_2007=0010, DURATA=TOTAL. Controllo fatto: provincia di Milano (ITC45) e comune di Milano (015146) hanno righe per tutti i 10 gruppi.
- Granularità e copertura: le 110 province del 2011 (codici NUTS 2010, es. ITC45) e solo 25 comuni (i grandi: 001272 Torino, 015146 Milano, 058091 Roma, 063049 Napoli…), più regioni e ripartizioni; anno 2011 (9 ottobre)
- Licenza: CC BY 4.0 (dati ISTAT)
- Come si usa nel gioco: `citizens.json` riga `workforce` (figures 20 omini). Una città (SLL) prende la quota della provincia in cui sta il suo comune capoluogo, oppure la media delle province dei suoi comuni pesata con gli occupati 2021 di DF_DCSS_EMPLP_1_COM. Gruppi: executive=MANAG; un gruppo unico «professioni intellettuali» per PIS al posto di engineer, scholar e healer; tecnici=TAP; clerk=CSW; service=SSW; farmer=AGRFORW; builder=TW; maker=PMO; un gruppo nuovo «non qualificate»=EO; AFO va unito a «tecnici» o tolto e dichiarato nel campo `rule`.
- Alternative:
  - Censimento 2021 (Eurostat Census Hub) `cens_21empo_r2`, occupati per ISCO-08 a una cifra (OC0…OC9), per stato occupazionale, età e sesso, per NUTS 2 (21 regioni/province autonome italiane): `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/cens_21empo_r2?age=TOTAL&sex=T&wstatus=TOTAL&geoLevel=nuts2` (VERIFICATO http 200, 0,06 MB, JSON-stat; dimensioni freq, wstatus, isco08, age, sex, unit, geo, time; 22 codici IT). Il bulk SDMX-CSV di tutta Europa è 286 MB (VERIFICATO). Esempio Lombardia ITC4: OC2 610.851, OC9 675.355, totale occupati 4.459.235 (TOTAL 9.943.004 meno NAP 5.483.769). È più recente del 2011, ma solo per regione. Licenza Eurostat: riuso libero con citazione.
  - Rilevazione forze di lavoro ISTAT, `150_938_DF_DCCV_OCCUPATIT1_14` «Occupati (migliaia) - Professione (dettaglio)»: VERIFICATO http 200 (0,35 MB CSV), ma ha solo Italia, ripartizioni e qualche aggregato (IT, ITC, ITCD, ITD, ITE, ITFG) e dà i gruppi CP2011 in forma sintetica (10, 101-103, 20, 201-202, 30, 301-302, 40, 50). Non arriva alla provincia: scartata.
  - 8milaCensus (indicatori comunali 1951-2011, tra cui «occupazione in professioni ad alta-media specializzazione»): NON VERIFICATO, `ottomilacensus.istat.it/download/` risponde 403. Avrebbe ogni comune, ma solo 2-3 macro classi.
  - `DF_BULK_CEN2011_DICA_N05CCOM` «Categorie professionali - dati comunali» (124,8 MB, VERIFICATO http 200 solo con HEAD): viene dal censimento industria e servizi (addetti per dirigenti, impiegati e operai nelle imprese), non dalle professioni dei residenti. Scartata.
- Limiti onesti: nessun dato aperto ISTAT dà le professioni dei residenti per ogni comune o per SLL. Il Censimento permanente 2021-2023 pubblica per comune solo la condizione professionale (DF_DCSS_ISTR_LAV_PEN_2_TV_3), la posizione nella professione e il settore (DF_DCSS_EMPLP_1/2_COM), non la professione. Quindi si sceglie tra 2011 per provincia e 2021 per regione. A una cifra CP2011/ISCO non si separano ingegneri, docenti e sanitari (engineer, scholar e healer di usaciv): sono tutti nel gruppo 2, e in parte nel 3. I dati 2011 vanno passati dai codici provinciali 2011 ai 107 codici attuali: le province sarde sono cambiate nel 2016 e nel 2025 e Monza e Fermo hanno codici NUTS diversi.

## Popolazione per classi di età
- Equivalente americano: ACS B01001 (sesso per età, per CBSA), riga `age` (child 0-17, young 18-34, midlife 35-64, elder 65+)
- Fonte scelta: Popolazione residente al 1° gennaio 2025 per età singola, sesso e stato civile (POSAS) — ISTAT demo.istat.it. È la fonte già usata da `pipeline/sources/istat_popolazione.py`.
- URL download: https://demo.istat.it/data/posas/POSAS_2025_it_Comuni.zip          (stato: VERIFICATO http 200, 8,5 MB, application/zip)
- Formato e struttura: un CSV `POSAS_2025_it_Comuni.csv` (46,8 MB, UTF-8 con BOM, separatore `;`, una riga di titolo prima dell'intestazione): «Codice comune»; «Comune»; «Età» (da 0 a 100, dove 100 vuol dire 100 e oltre, più la riga 999 col totale); colonne per stato civile; «Totale maschi»; «Totale femmine»; «Totale»
- Granularità e copertura: comune, 7.896 comuni (7.898 valori distinti nella prima colonna, contando titolo e intestazione); 1/1/2025
- Licenza: CC BY 4.0
- Come si usa nel gioco: riga `age` (10 omini). Le età singole si sommano per comune nelle quattro classi di usaciv e poi per SLL. Basta questa fonte: non serve altro.
- Alternative: Censimento permanente `DF_DCSS_POP_DEMCITMIG_TV_1` (classi quinquennali per comune) e il bulk `DCSS_POP_DEMCITMIG - … intero ds.csv.zip` (307,7 MB, VERIFICATO http 200 solo con HEAD; supera i 300 MB, quindi non scaricato). Non serve.
- Limiti onesti: è popolazione anagrafica al 1° gennaio, non una stima campionaria come l'ACS: niente margini d'errore, quindi `reliable` può essere sempre true.

## Mezzo di trasporto per andare al lavoro o a scuola
- Equivalente americano: ACS C08301 (mezzo di trasporto per andare al lavoro, lavoratori 16+), riga `commute` (drove_alone, carpool, transit, walk, other, home)
- Fonte scelta: Matrice del pendolarismo 2011 (Censimento 2011), record di tipo L con il mezzo — ISTAT
- URL download: https://www.istat.it/storage/cartografia/matrici_pendolarismo/matrici_pendolarismo_2011.zip          (stato: VERIFICATO http 200, 36,0 MB, application/zip)
- Formato e struttura: `MATRICE PENDOLARISMO 2011/matrix_pendo2011_10112014.txt` (307 MB, tracciato fisso, campi separati da spazi), più il leggimi .doc con il tracciato. Campi: tipo record (S/L), tipo residenza, provincia e comune di residenza (codici 2011), sesso, motivo (1 studio, 2 lavoro), luogo (1 stesso comune, 2 altro comune, 3 estero), provincia, comune e stato di destinazione, mezzo (01 treno, 02 tram, 03 metropolitana, 04 autobus urbano/filobus, 05 corriera/autobus extraurbano, 06 autobus aziendale o scolastico, 07 auto da conducente, 08 auto da passeggero, 09 moto/scooter, 10 bicicletta, 11 altro, 12 a piedi), orario di uscita, tempo impiegato, stima del numero di individui (decimali), numero di individui. Righe L: 3.887.617.
- Granularità e copertura: ogni comune (8.092 comuni di residenza del 2011 con record L), coppie origine-destinazione; 9 ottobre 2011; 28,9 milioni di pendolari giornalieri. Controllo fatto: lavoratori residenti a Milano per mezzo, auto da conducente 148.222,55, totale 457.695; coincide con DICA_PEND (148.223 e 457.695).
- Licenza: CC BY 4.0
- Come si usa nel gioco: riga `commute` (10 omini). Si prende motivo=2 (lavoro), oppure entrambi i motivi se si vuole «lavoro o studio». drove_alone=07, carpool=08, transit=01+02+03+04+05+06, walk=12+10 (piedi e bici; oppure la bici in `other`), other=09+11. Si aggrega per comune di residenza e poi per SLL.
- Alternative:
  - Censimento 2011 «Spostamenti per studio o lavoro» DICA_PEND: `https://esploradati.istat.it/databrowser/DWL/censtatv5db/Popolazione/DICA_PEND-data.zip` (VERIFICATO http 200, 29,4 MB, zip con CSV `|`; dimensioni TIPO_MEZZOTRASP1 con 9 voci: TR_UN, CB_NCB, SOC_BUS, PR_CAR_DRIV, PR_CAR_PASS, MO_SCO, BICY, OTH_FE_CACA, ON_FOOT). Ha il mezzo solo per 25 grandi comuni, per le province e per le regioni: meno utile della matrice.
  - Matrice del pendolarismo per lavoro 2021: `https://esploradati.istat.it/databrowser/DWL/PERMPOP/MATPEN/matrix_pendoLAVORO_2021.zip` (VERIFICATO http 200, 1,6 MB; txt a tabulazioni Prov_res, Procom_res, Prov_lav, Procom_lav, Pendolari; 523.950 righe; 19.565.808 lavoratori). È più recente ma senza mezzo (il leggimi .doc, VERIFICATO, elenca solo quei 5 campi): utile per i flussi, non per questa riga. Anche Censimento permanente `DF_DCSS_ISTR_LAV_PEN_2_TV_5` (VERIFICATO, per comune) dà solo stesso comune o fuori, per studio o lavoro, anni 2018-2019, senza mezzo.
  - Lavoro da casa: Censimento permanente `DF_DCSS_LCAS_FRISC_1` «Occupati per utilizzo di lavoro da casa e sesso - province e grandi comuni»: NON VERIFICATO, blocco IP di esploradati (è nel catalogo).
  - Indagine Aspetti della vita quotidiana `83_63_DF_DCCV_AVQ_PERSONE_170` «Spostamenti per andare a lavoro - regioni e tipo di comune»: NON VERIFICATO, blocco IP. Sarebbe il mezzo recente, ma solo per regione.
- Limiti onesti: il dato con mezzo per comune è del 2011 (15 anni fa, prima dello smart working) e ha i comuni e i confini di allora. Va passato ai codici 2025 con le tabelle ISTAT delle variazioni amministrative (fusioni di comuni). Conta solo chi esce di casa e rientra ogni giorno: manca la classe `home` (chi lavora da casa), che va lasciata a 0 o presa da DF_DCSS_LCAS_FRISC_1 (provincia, anno diverso). Il mezzo è quello per la tratta più lunga, come nell'ACS. Nei comuni con 20.000 abitanti o più il mezzo è stimato su un campione (decimali).

## Titolo di studio della popolazione 25+
- Equivalente americano: ACS C15003 (titolo di studio 25+), riga `education` (less_than_hs, high_school, some_college, bachelors, graduate)
- Fonte scelta: Censimento permanente, «Popolazione residente di 9 anni e più per grado di istruzione ed età - comuni» (DF_DCSS_ISTR_LAV_PEN_2_TV_1) — ISTAT
- URL download: https://esploradati.istat.it/SDMXWS/rest/data/IT1,DF_DCSS_ISTR_LAV_PEN_2_TV_1/A..RESPOP_AV.T.Y25-49+Y50-64+Y_GE65.TOTAL..99.ALL.ALL/ALL/?startPeriod=2023&endPeriod=2023 con header `Accept: application/vnd.sdmx.data+csv;version=1.0.0`          (stato: VERIFICATO http 200, 39,9 MB, SDMX-CSV; risposta in circa 3 minuti)
- Formato e struttura: CSV `,` UTF-8: DATAFLOW, FREQ, REF_AREA (codice comune a 6 cifre), INDICATOR (RESPOP_AV), GENDER, AGE_NOCLASS (Y9-24, Y25-49, Y50-64, Y_GE65, Y_GE9), CITIZENSHIP, EDU_ATTAIN, CUR_ACT_STAT, LOC_DEST, REAS_COMMUTING, TIME_PERIOD, OBS_VALUE e colonne di note. EDU_ATTAIN: NED (nessun titolo, a sua volta IL analfabeti + LBNA alfabeti senza titolo), PSE (licenza elementare), LSE (licenza media), USE_IF (diploma di scuola superiore o qualifica professionale di 3-4 anni, compresi IFTS), BL (ITS o laurea di primo livello), ML_RDD (laurea di secondo livello e dottorato), ALL. Per l'età 9+ ci sono anche ML e RDD separati. Controllo fatto: Milano 25-49 anni, 9.335+8.251+61.378+153.162+62.705+168.197 = 463.028 = ALL.
- Granularità e copertura: comune, 7.904 comuni (confini del 2023), 328.548 righe con i filtri sopra; anni 2021, 2022, 2023, 2024 (verificati su Milano)
- Licenza: CC BY 4.0
- Come si usa nel gioco: riga `education` (senza omini; il campo `bachelors_plus` diventa «laureati» = BL + ML_RDD sul totale 25+). Le classi 25-49, 50-64 e 65+ si sommano per avere 25+. Corrispondenze: less_than_hs = NED+PSE+LSE, high_school = USE_IF, some_college non esiste in Italia (resta a 0, oppure la riga si ridisegna in 5 classi italiane: nessuno/elementare, media, diploma, laurea triennale o ITS, magistrale e dottorato), bachelors = BL, graduate = ML_RDD.
- Alternative: bulk dello stesso dataset `https://esploradati.istat.it/databrowser/DWL/PERMPOP/MUN/DCSS_ISTR_LAV_PEN_2%20-%20Istruzione,%20lavoro%20e%20spostamenti%20per%20studio%20o%20lavoro%20-%20intero%20ds.csv.zip` (VERIFICATO http 200, 189,1 MB zip, dentro un CSV da 4,6 GB con separatore `|` e campi tra virgolette: ITTER107, Territorio, TIPO_DATO_CENS_POP, SEXISTAT1, ETA1, CITTADINANZA, TITOLO_STUDIO, FORZE_LAV, PROV_DEST_Z, MOTIVOPS1, TIME, Value). Contiene istruzione, condizione professionale e pendolarismo in un file solo e chiede una chiamata sola: è il più sicuro con i blocchi IP. Censimento 2011 DICA_TITSTUDIO (12,9 MB, VERIFICATO http 200 solo con HEAD).
- Limiti onesti: i dottorati non si separano dalle lauree magistrali dentro le classi d'età (solo per tutti i 9+). Non c'è «some college». Il censimento permanente è un dato da registri corretti con un campione: nei comuni piccoli è stimato, ma ISTAT non pubblica margini d'errore.

## Luogo di nascita
- Equivalente americano: ACS B05002 (luogo di nascita), riga `nativity` (born_in_state, other_state, native_abroad, foreign_born)
- Fonte scelta (due pezzi):
  1. Censimento permanente, «Popolazione per paese di nascita - comuni» (DF_DCSS_HCUE_COM_3_COM) — ISTAT, per la quota di nati all'estero in ogni comune
  2. Censimento 2011, «Popolazione residente: luogo di nascita e dimora precedente» (DICA_POP_RS_DMP1) — ISTAT, per nati nella stessa regione o in un'altra
- URL download:
  1. https://esploradati.istat.it/SDMXWS/rest/data/IT1,DF_DCSS_HCUE_COM_3_COM/A.015146........./ALL/ con header SDMX-CSV          (stato: VERIFICATO http 200 per un comune, Milano, 3,7 kB, SDMX-CSV; la query per tutti i comuni, `A..RESPOP_AV.T.ALL.IT+WORLD+WRL_X_ITA+EU_FOR+NEU.HH.FNUCLEI.TOT.TOTAL`, è NON VERIFICATA per il blocco IP)
  2. https://esploradati.istat.it/databrowser/DWL/censtatv5db/Popolazione/DICA_POP_RS_DMP1-data.zip          (stato: VERIFICATO http 200, 31,9 MB, application/x-zip-compressed)
- Formato e struttura:
  1. dimensioni FREQ, REF_AREA, INDICATOR (RESPOP_AV), GENDER, MARITAL_STATUS, COUNTRY_BIRTH (IT, WORLD, WRL_X_ITA = estero, EU_FOR, NEU), HOUSEHOLD_TYPE, FAMILY_NUCLEI_TYPE, NUM_MEMB, TYPE_OF_BUILDING; anni 2021 e 2024 (visti su Milano)
  2. zip con CSV `|` solo codici (101 MB) e con descrizioni (373 MB). Campo PROV_DEST_Z_A «luogo di nascita rispetto alla dimora abituale»: SMR stesso comune, DM_SP altro comune della stessa provincia, DP_SR altra provincia della stessa regione, DRS altra regione, ITALIA, FREIGN estero. Esempio Milano 2011: 586.432 / 35.935 / 97.426 / 339.819 / estero 182.511. Incrocia con CITTADINANZA (italiani e stranieri).
- Granularità e copertura: 1) comune, 2021-2024; 2) 110 province del 2011 e solo 25 grandi comuni, anno 2011
- Licenza: CC BY 4.0
- Come si usa nel gioco: riga `nativity` (senza omini; campi `foreign_born` e `born_in_state`). born_in_state = SMR+DM_SP+DP_SR (nati nella stessa regione, dalla provincia 2011), other_state = DRS, nati all'estero = WRL_X_ITA del 2021 per comune. Per separare native_abroad (italiani dalla nascita nati all'estero) da foreign_born servono le tabelle MIGR_BACKG (sotto) o l'incrocio con la cittadinanza del 2011.
- Alternative:
  - `DF_DCSS_MIGR_BACKG_PAR_TV_3_COM` «Popolazione italiana nata all'estero (immigrata) per luogo di nascita dei genitori - comuni» e `DF_DCSS_MIGR_BACKG_PAR_TV_1_COM` (italiani dalla nascita, italiani per acquisizione e stranieri per luogo di nascita dei genitori - comuni): NON VERIFICATO, blocco IP (sono nel catalogo). Servono per native_abroad contro foreign_born per comune.
  - Eurostat Census 2021 `cens_21cob_r3` (paese di nascita per NUTS 3): `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/cens_21cob_r3?geo=ITC4C&age=TOTAL&sex=T&c_birth=TOTAL&c_birth=NAT&c_birth=FOR` (VERIFICATO http 200, 3 kB JSON-stat; Città metropolitana di Milano 2021: nati in Italia 2.714.877, all'estero 499.753, totale 3.214.630). È solo per provincia e non dà la regione di nascita.
  - STRASA (stranieri residenti per comune), già nella pipeline: è la cittadinanza, non il luogo di nascita.
- Limiti onesti: in Italia nessun dato recente e aperto dà, per ogni comune, i nati nella stessa regione contro quelli in un'altra: c'è solo il 2011, per provincia o per i 25 grandi comuni. Gli «stati» di usaciv diventano le regioni. «native_abroad» in usaciv sono i cittadini USA nati all'estero o nei territori. L'equivalente onesto sono gli italiani dalla nascita nati all'estero (figli di emigrati), distinti da chi è diventato italiano: si ricava solo con MIGR_BACKG, non verificato.

## Età mediana per SLL
- Equivalente americano: ACS B01002_001 (età mediana), campo `age.median`
- Fonte scelta: calcolata da POSAS 2025 (età singola per comune), sommando i comuni di ogni SLL 2021 e interpolando dentro l'anno mediano — ISTAT demo.istat.it. La funzione esiste già: `_median_age` in `E:\italiaciv\pipeline\sources\istat_popolazione.py`.
- URL download: https://demo.istat.it/data/posas/POSAS_2025_it_Comuni.zip          (stato: VERIFICATO http 200, 8,5 MB, application/zip)
- Formato e struttura: vedi la voce sulle classi di età (età 0-100, con 100 che raccoglie i 100 anni e oltre)
- Granularità e copertura: comune, poi SLL per somma (i 515 SLL 2021 sono già nella mappa); 1/1/2025
- Licenza: CC BY 4.0
- Come si usa nel gioco: `citizens.json` → `age.median` per ogni città, e per `national`
- Alternative: ISTAT non pubblica l'età mediana per SLL. Nel catalogo dei 4.996 dataflow non c'è nessun flusso «età mediana» per SLL o comune; i flussi territoriali per SLL sono solo quelli delle imprese (183_285_DF_DICA_ASIAULP_10). ISTAT pubblica l'età media (non la mediana) per comune negli indicatori demografici (DF_DCSS_POP_DEMCITMIG_TV_5, demo.istat.it): non scaricato, non serve. Eurostat ha l'età mediana solo per NUTS 2 e 3 (non verificato, non serve).
- Limiti onesti: l'età mediana per SLL è calcolata da noi, non pubblicata da ISTAT: va detto nell'Almanacco. L'età 100 raccoglie i centenari, ma non cambia la mediana.

## Riepilogo

| voce | fonte | granularità | stato |
|---|---|---|---|
| Occupati per professione | Censimento 2011 DICA_CARATT_ATTL (CP2011, 10 grandi gruppi); alternativa Eurostat cens_21empo_r2 (ISCO, 2021) | provincia 2011 (110) + 25 grandi comuni; regione per il 2021 | VERIFICATO (entrambe) |
| Classi di età | POSAS 2025 demo.istat.it | comune (7.896) | VERIFICATO, basta |
| Mezzo di trasporto | Matrice del pendolarismo 2011 (12 mezzi) | comune 2011 (8.092), origine-destinazione | VERIFICATO; manca «lavoro da casa» (LCAS_FRISC_1 NON VERIFICATO, blocco IP) |
| Titolo di studio 25+ | Censimento permanente DF_DCSS_ISTR_LAV_PEN_2_TV_1 (SDMX o bulk zip) | comune (7.904), 2021-2024 | VERIFICATO |
| Luogo di nascita | Censimento permanente HCUE_COM_3 (Italia o estero) + Censimento 2011 DICA_POP_RS_DMP1 (stessa regione o altra) | comune per l'estero; provincia 2011 per la regione | VERIFICATO (HCUE solo su un comune; MIGR_BACKG NON VERIFICATO, blocco IP) |
| Età mediana per SLL | calcolata da POSAS 2025 | SLL (somma dei comuni) | VERIFICATO; ISTAT non la pubblica |
