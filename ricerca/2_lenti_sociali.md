# Ambito 2: lenti sociali (colonne di counties.json)

Ricerca del 27/11/2026. File di prova scaricati in /tmp/ic, nessuno nel progetto.

Avvertenza tecnica valida per tutti gli ambiti: dopo circa 8 richieste in pochi minuti l'endpoint SDMX di ISTAT
(esploradati.istat.it) ha smesso di rispondere al nostro IP (timeout di connessione, anche sul databrowser). È il blocco
noto di ISTAT per chi supera circa 5 richieste al minuto. Nella pipeline vanno messe pause di almeno 15 secondi tra le
chiamate e una cache locale. Le voci che dipendono da flussi SDMX che non ho fatto in tempo a scaricare sono
segnate NON VERIFICATO con questo motivo.

## Valore delle case per comune (home_value)
- Equivalente americano: ACS B25077, valore mediano dichiarato delle abitazioni occupate dal proprietario (dollari).
- Fonte scelta: Banca dati delle quotazioni immobiliari OMI, servizio GEOPOI — Agenzia delle Entrate, Osservatorio del Mercato Immobiliare.
- URL download: https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/stampaomi.php?B519/CB00000016/20261/R/B1/14.66/41.56          (stato: VERIFICATO http 200, 0,013 MB, text/html; una pagina per zona OMI e semestre)
  Endpoint JSON di supporto, tutti VERIFICATI http 200 senza login: `zoneomi.php?richiesta=1` (province), `richiesta=5` (semestri, l'ultimo è 20261), `richiesta=2&prov=CB` (comuni con codice catastale), `richiesta=3&codcom=B519` (zone del comune con LINK_ZONA, FASCIA, ZONA), `richiesta=8&codcom=B519&semestre=20261&zo=B1` (destinazioni d'uso), `richiesta=6&codcom=B519&semestre=20261` (poligoni GeoJSON delle zone). Base: https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/
- Formato e struttura: JSON (UTF-8) per gli elenchi; la pagina dei valori è HTML con, per ogni tipologia (Abitazioni civili, Abitazioni di tipo economico, Ville e villini, Box…) e stato conservativo: Valori compravendita €/m² Min e Max, Superficie L/N, Valori locazione €/m² al mese Min e Max. Esempio verificato: Campobasso B1, 2026/1, abitazioni civili normali 800–1200 €/m², locazione 4–6 €/m² al mese.
- Granularità e copertura: zona OMI (sotto il comune); tutti i comuni tranne le province con catasto tavolare (Trento, Bolzano e parte del Friuli: da verificare al momento dello scarico); semestri dal 2016/1 al 2026/1 sulla mappa. Per avere tutti i comuni servono circa 7.900 chiamate per le zone e circa 30.000 pagine di valori (stima, da misurare), da fare con pause.
- Licenza: CC BY 4.0, citare «Agenzia delle Entrate – OMI» (pagina Forniture dati OMI).
- Come si usa nel gioco: colonna `home_value` di counties.json (€/m² invece di dollari per abitazione) e lente omonima; si può moltiplicare per una superficie tipo, ma va detto nella descrizione.
- Alternative: (1) Forniture dati OMI in blocco (CSV per semestre, dal 2004), gratis ma solo nell'area riservata, quindi con SPID, CIE o CNS: NON VERIFICATO perché serve il login di Rob; è la via più pulita, una volta per semestre. (2) Ricerca testuale https://www1.agenziaentrate.gov.it/servizi/Consultazione/ricerca.htm: risponde 200 ma la pagina carica un captcha, non adatta allo scarico. (3) Mirror GitHub ondata/quotazioni-immobiliari-agenzia-entrate: fermo al 2018, senza licenza aperta dichiarata. (4) Comune di Milano ripubblica le quotazioni OMI in CSV (CC BY 4.0), solo per Milano.
- Limiti onesti: non è un valore mediano dichiarato dalle famiglie ma un intervallo di prezzo al metro quadro stimato dall'OMI per zona; non c'è il numero di abitazioni per zona, quindi il valore comunale va costruito (per esempio media dei punti medi delle zone residenziali, o la zona centrale B); scaricare pagina per pagina è un uso pesante del servizio.

## Affitti per comune (median_rent)
- Equivalente americano: ACS B25064, affitto lordo mediano mensile (dollari).
- Fonte scelta: stessa banca dati OMI del punto precedente, colonne «Valori locazione (€/mq per mese)» — Agenzia delle Entrate, OMI.
- URL download: https://www1.agenziaentrate.gov.it/servizi/geopoi_omi/stampaomi.php?B519/CB00000016/20261/R/B1/14.66/41.56          (stato: VERIFICATO http 200, 0,013 MB, text/html)
- Formato e struttura: come sopra; Loc Min e Loc Max in €/m² al mese, con superficie L (lorda) o N (netta).
- Granularità e copertura: zona OMI, 2016/1–2026/1; alcune tipologie non hanno valori di locazione (celle vuote, verificato su Campobasso «Abitazioni civili Ottimo»).
- Licenza: CC BY 4.0, «Agenzia delle Entrate – OMI».
- Come si usa nel gioco: colonna `median_rent` e, insieme al reddito IRPEF, il `rent_burden` (affitto di 70 m² ÷ reddito medio): da dichiarare come stima.
- Alternative: Forniture dati OMI con SPID (NON VERIFICATO, come sopra); il censimento ISTAT non rileva il canone pagato; non ho trovato canoni contrattuali per comune aperti.
- Limiti onesti: è un canone di mercato stimato al m², non quanto pagano davvero le famiglie (affitti vecchi, case popolari e affitti in nero restano fuori).

## Abitazioni occupate in proprietà (homeownership)
- Equivalente americano: ACS B25003, quota di abitazioni occupate dal proprietario.
- Fonte scelta: Censimento permanente 2021, «Famiglie per titolo di godimento - comuni» (DF_DCSS_HUDW_1_COM) — ISTAT.
- URL download: https://esploradati.istat.it/SDMXWS/rest/data/IT1,DF_DCSS_HUDW_1_COM,1.0/all  con header `Accept: application/vnd.sdmx.data+csv;version=1.0.0`          (stato: VERIFICATO http 200, 4,1 MB, application/vnd.sdmx.data+csv)
- Formato e struttura: CSV UTF-8 con virgola; colonne DATAFLOW, FREQ, REF_AREA (codice comune a 6 cifre), INDICATOR (NPHH_AV = famiglie), TENURE_STATUS_HOU (ALL, OWN, RENT, OTH_OR), PERIOD_CONSTRUCT, OCC_STATUS_CDW, USE_FLOOR_SPACEGROUP, NUMBER_OCCUPANTS, DENSITY_STANDARD, HEATING_SYSTEM_TYPE, TIME_PERIOD, OBS_VALUE. Filtrare tutte le altre dimensioni su ALL/TOT. Valori stimati, con decimali.
- Granularità e copertura: comune, 7.904 comuni (più province, regioni, IT), 32.156 righe, anno 2021. Controllo: Milano 62,8% in proprietà, Roma 70,5%, Napoli 58,2%, Italia 73,4%.
- Licenza: CC BY 4.0 (dati ISTAT).
- Come si usa nel gioco: colonna `homeownership` = OWN ÷ ALL.
- Alternative: DF_DCSS_ABITAZIONI_TV_2 «Abitazioni occupate a titolo di proprietà, affitto, altro titolo - comuni», VERIFICATO http 200, 5,6 MB: la divisione per titolo c'è solo per il 2019 (per 2021 e 2023 solo il totale). IDISE 2023 (vedi Povertà) ha un indicatore vicino (DIS1, anziani soli senza casa di proprietà), non la quota.
- Limiti onesti: conta le famiglie per titolo di godimento, non le abitazioni; dato del 2021, censimento campionario per i comuni medi e grandi.

## Laureati, 25 anni e più (bachelors)
- Equivalente americano: ACS C15003, quota di adulti 25+ con laurea triennale o più.
- Fonte scelta: Indicatori comunali IDISE 2023, campo CON7 «Incidenza percentuale dei laureati di età compresa tra 25 e 64 anni» — ISTAT.
- URL download: https://www.istat.it/wp-content/uploads/2025/12/Indicatori_per_comune_2023.xlsx          (stato: VERIFICATO http 200, 3,3 MB, xlsx)
- Formato e struttura: foglio «Indicatori per comune», titolo in riga 1, intestazioni in riga 2: REGIONE, PROVINCIA, PRO_COM (testo a 6 cifre), COMUNE, DIS1…DIS9, POP_TOT, POP_FAM, FAM, SUP, POP_FAM_DIS, FAM_DIS, CON1…CON15; riga 3 = Italia. Secondo foglio «Tracciato dati 2023» con le definizioni.
- Granularità e copertura: comune, 7.900 comuni (quelli con almeno 250 residenti in famiglia nelle sezioni considerate), anno 2023. Controllo: Milano 43,2%, Roma 36,1%, Napoli 22,4%.
- Licenza: CC BY 4.0 (dati ISTAT).
- Come si usa nel gioco: colonna `bachelors` e riga «education» della City View (solo la quota, non le cinque classi).
- Alternative: (1) Censimento permanente 2021 «Popolazione residente di 9 anni e più per grado di istruzione ed età - comuni» (DF_DCSS_ISTR_LAV_PEN_2_TV_1): esiste nell'elenco dei dataflow (verificato), ma lo scarico è andato in timeout e poi l'IP è stato bloccato: NON VERIFICATO. È la fonte giusta per 25+ e per le classi (licenza media, diploma, laurea, dottorato); da riprovare filtrando per anno e con pause. (2) 8milaCensus 2011, indicatori I1–I9 (istruzione), vedi Vulnerabilità. (3) BesT provinciale 02IST003P «Laureati 25-39 anni».
- Limiti onesti: la fascia è 25–64, non 25+; «laureati» in ISTAT comprende i titoli terziari (AFAM, ITS); i comuni sotto 250 residenti mancano.

## Banda larga (broadband)
- Equivalente americano: ACS B28002, quota di famiglie con un abbonamento a banda larga.
- Fonte scelta: Broadband Map AGCOM, «Reportistica Comuni 2026 - 3 Quarter» — AGCOM.
- URL download: https://geo.agcom.it/arcgis/sharing/rest/content/items/e78bb4e1d6c64123a241d522d845daab/data          (stato: VERIFICATO http 200, 0,86 MB, CSV servito come application/octet-stream)
- Formato e struttura: CSV UTF-8 con BOM, separatore «;», intestazioni con a capo dentro le virgolette. Colonne: Regione, Provincia, Comune, pro_com (intero senza zeri iniziali), Celle 20m x 20m raggiunte, Punti dichiarati, Punti geograficamente distinti, Indirizzi postali distinti, gli stessi per FTTH, Celle raggiunte FTTC, Famiglie Residenti (calcolato), Famiglie raggiunte FTTH (calcolato), Famiglie raggiunte FTTH 20 m, Copertura FTTH DESI («99,5%», virgola decimale), Confidenza DESI, Copertura FTTH 20m. Pagina dei metadati: https://geo.agcom.it/reportistica/ai/ai_2026_14_10_comuni.html
- Granularità e copertura: comune, 7.896 righe, aggiornamento 2026 (terzo trimestre).
- Licenza: rimanda a https://www.agcom.it/note-legali (non è una licenza standard dichiarata nel file: da leggere prima di pubblicare).
- Come si usa nel gioco: colonna `broadband` = Copertura FTTH DESI (quota di famiglie raggiunte dalla fibra fino a casa).
- Alternative: (1) ISTAT «Famiglie e tipo di connessione - reg. e tipo di comune» (60_130_DF_DCCV_ICT_3), VERIFICATO http 200: è il dato sugli abbonamenti (FAM_CONN_BROAD, per esempio 88,4% in una regione nel 2024) ma solo per regione e tipo di comune. (2) BesT 12SER020 «Copertura della rete fissa di accesso ultra veloce» per provincia. (3) Mappe Infratel BUL: copertura, non abbonamenti.
- Limiti onesti: AGCOM misura la copertura (la fibra arriva), non l'abbonamento attivo. Gli abbonamenti per comune non sono pubblicati; per regione sì (ISTAT).

## Tempo medio di pendolarismo (commute)
- Equivalente americano: ACS, minuti medi di viaggio casa-lavoro e modi di trasporto (C08301).
- Fonte scelta: Matrice del pendolarismo 2011 (Censimento 2011) — ISTAT.
- URL download: https://www.istat.it/storage/cartografia/matrici_pendolarismo/matrici_pendolarismo_2011.zip          (stato: VERIFICATO http 200, 36,0 MB, application/zip)
- Formato e struttura: zip con matrix_pendo2011_10112014.txt (307 MB, larghezza fissa, 4.876.242 record) e leggimi .doc. Record L: col.1 tipo record, col.3 tipo residenza, col.5 provincia (3), col.9 comune (3), col.14 sesso, col.16 motivo (1 studio, 2 lavoro), col.18 luogo (1 stesso comune, 2 altro comune, 3 estero), col.20/24 provincia e comune di destinazione, col.28 stato estero, col.32 mezzo (01 treno … 07 auto conducente, 08 passeggero, 10 bici, 12 a piedi), col.35 orario di uscita, col.37 tempo impiegato (1 fino a 15 min, 2 16–30, 3 31–60, 4 oltre 60), col.39 stima individui (12), col.51 numero individui (10).
- Granularità e copertura: comune di residenza (confini 2011), 28,9 milioni di pendolari giornalieri, anno 2011.
- Licenza: CC BY 4.0 (dati ISTAT).
- Come si usa nel gioco: colonna `commute` = media pesata dei punti centrali delle classi (7,5; 23; 45,5; 75 minuti: l'ultimo è una scelta da dichiarare) sui record L con motivo 2; la riga «commute» della City View con i mezzi (auto conducente, passeggero, mezzi pubblici, a piedi, bici, altro).
- Alternative: (1) Censimento 2021 «Popolazione residente che si sposta giornalmente per studio o lavoro - comuni» (DF_DCSS_ISTR_LAV_PEN_2_TV_5): esiste nell'elenco dei dataflow, ma il download è andato in timeout: NON VERIFICATO; dal titolo sembra contenere solo il conteggio, non il tempo. (2) Matrice di pendolarismo per lavoro 2021 (pubblicata il 2/10/2025, solo nel databrowser IT1,Z1200CPA,1.0/MATRICE_PEND): NON VERIFICATO per il blocco SDMX; unita alle matrici dei tempi di percorrenza 2021 (https://www.istat.it/storage/cartografia/matrici_distanze/Molise.zip VERIFICATO http 200, 12,5 MB, CSV «;» con OR_PROCOM, DEST_PROCOM, KM_TOT, TTP_TOT in minuti, venti zip regionali) dà un tempo stimato in auto per il 2021. (3) 8milaCensus 2011, M8 «Mobilità breve» e M9 «Mobilità lunga» per comune.
- Limiti onesti: il tempo dichiarato è del 2011 e a classi, quindi la media è approssimata; i confini comunali vanno riportati al 2025 (fusioni). L'alternativa 2021 misura il tempo di guida tra municipi, non il tempo reale di chi viaggia.

## Povertà (poverty)
- Equivalente americano: ACS, quota di persone sotto la soglia federale di povertà.
- Fonte scelta: Indicatori comunali IDISE 2023, campo DIS3 «Incidenza percentuale di individui in famiglie a basso reddito equivalente» — ISTAT.
- URL download: https://www.istat.it/wp-content/uploads/2025/12/Indicatori_per_comune_2023.xlsx          (stato: VERIFICATO http 200, 3,3 MB, xlsx)
- Formato e struttura: come in Laureati. Altri campi utili: DIS2 (famiglie senza occupati né pensioni da lavoro), DIS5 (bassa intensità lavorativa), CON15 (individui in famiglie che ricevono trasferimenti contro l'esclusione sociale).
- Granularità e copertura: comune, 7.900 comuni, anno 2023. Controllo: Milano 18,3%, Roma 20,0%, Reggio Calabria 30,4%, Napoli 40,4%; Italia 21,3%.
- Licenza: CC BY 4.0 (dati ISTAT).
- Come si usa nel gioco: colonna `poverty` (pct).
- Alternative: (1) MEF, quota di contribuenti con reddito complessivo da 0 a 10.000 € sul totale (colonne «Reddito complessivo da 0 a 10000 euro - Frequenza» e «Numero contribuenti»): file 2023 già nel progetto; il file 2024 esiste, https://www1.finanze.gov.it/finanze/analisi_stat/public/v_4_0_0/contenuti/Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2024.zip VERIFICATO http 200, 1,0 MB, zip con un CSV «;» di 7.897 comuni. È per contribuente, non per famiglia, e include chi ha altri redditi in famiglia. (2) IVSM 8milaCensus 2011, V6 «famiglie con potenziale disagio economico» (vedi Vulnerabilità). (3) IDISE sub-comunale per 161 grandi comuni (zip regionali R01…R20 del 2023 sulla pagina ISTAT IDISE).
- Limiti onesti: non è una povertà ufficiale (ISTAT la pubblica solo per ripartizione e regione); «basso reddito equivalente» è una soglia relativa nazionale; l'indice considera solo le sezioni di centro abitato residenziali.

## Assicurazione sanitaria (uninsured)
- Equivalente americano: ACS, quota di persone senza assicurazione sanitaria.
- Fonte scelta: in Italia non esiste: il Servizio sanitario nazionale copre tutti i residenti. Equivalente proposto con lo stesso ruolo (chi è lontano dalle cure): residenti per medico di medicina generale per ASL, dal dataset «Strutture e attività ASL» — Ministero della Salute.
- URL download: https://www.dati.salute.gov.it/sites/default/files/2024-05/Strutture_e_attivit%C3%A0_ASL.csv          (stato: VERIFICATO http 200, 0,02 MB, text/csv)
- Formato e struttura: CSV «;», codifica latin-1, una riga per ASL: Anno di Riferimento, Codice Regione, Codice Azienda Sanitaria Locale, Regione, Denominazione ASL, residenti per fascia d'età, Totale Residenti, servizi presenti, Totale medici (MMG), Totale scelte, Totale pediatri, e altre. Per portarlo ai comuni: «Corrispondenze ASL comuni e popolazione residente anno 2024», https://www.dati.salute.gov.it/sites/default/files/2026-05/ASL_comuni_popolazione_2024.csv VERIFICATO http 200, 0,9 MB (ANNO, CODICE REGIONE, CODICE AZIENDA, DENOMINAZIONE AZIENDA, CODICE COMUNE, COMUNE, MASCHI, FEMMINE, TOTALE; 7.898 righe; migliaia con il punto).
- Granularità e copertura: ASL (circa 106 righe), anno 2022; i comuni ereditano il valore della loro ASL.
- Licenza: IODL 2.0 (portale dati.salute.gov.it).
- Come si usa nel gioco: colonna `uninsured` rinominata, per esempio «Accesso alle cure» = residenti adulti per MMG; più alto = peggio.
- Alternative: (1) «Posti letto per stabilimento ospedaliero e disciplina 2023», https://www.dati.salute.gov.it/sites/default/files/2025-07/Posti%20letto%20per%20stabilimento%20ospedaliero%20e%20disciplina_2023_0.csv VERIFICATO http 200, 2,9 MB, CSV «;» con Codice Comune e Comune dello stabilimento, disciplina, posti letto ordinari, DH, DS (11.653 righe): permette la distanza dal più vicino ospedale per acuti. (2) BesT provinciale: 12SER025 emigrazione ospedaliera, 12SER002P medici specialisti, 12SER003P posti letto. (3) BES «rinuncia a prestazioni sanitarie»: solo regionale, non verificato qui.
- Limiti onesti: misura l'offerta di medici, non la mancanza di copertura; il dato è per ASL e del 2022; un medico può avere scelte in più comuni.

## Benessere (amenities, chiamata «Wellbeing»)
- Equivalente americano: CDC PLACES per contea (disagio mentale, depressione, salute discreta o cattiva, inattività fisica), combinati in un indice.
- Fonte scelta: Il Bes dei territori, edizione 2025 — ISTAT.
- URL download: https://www.istat.it/wp-content/uploads/2025/06/Bes_dei_territori_edizione_2025.zip          (stato: VERIFICATO http 200, 1,5 MB, application/zip)
- Formato e struttura: zip con Indicatori_per_provincia_sesso_ed.2025.xlsx (14.254 righe × 33 colonne: DOMINIO, CODICE, INDICATORE, SESSO, TERRITORIO, UNITA_MISURA, FONTE, V2004…V2024 con virgola decimale, W_GEO) e Metadati_IT_ed.2025.xlsx. 67 indicatori in 11 domini, 139 territori (107 province e città metropolitane, regioni, ripartizioni, Italia).
- Granularità e copertura: provincia, serie 2004–2024 (l'ultimo anno varia per indicatore).
- Licenza: CC BY 4.0 (dati ISTAT).
- Come si usa nel gioco: lente `amenities`, ricetta suggerita da scrivere nella descrizione: 100 − 10 × media degli z-score di 01SAL020 mortalità evitabile, 01SAL001 speranza di vita (segno invertito), 02IST006 NEET, 03LAV002 mancata partecipazione al lavoro; il comune prende il valore della sua provincia.
- Alternative: (1) DF_DCSS_BEST_PPC_2_GC «Persone di 14 anni e più per livello di soddisfazione della vita - province e grandi comuni» (censimento permanente): esiste nell'elenco dei dataflow, NON VERIFICATO per il blocco SDMX; è il più vicino a un «benessere» percepito e copre anche i grandi comuni. (2) ISTAT AVQ «Grado di soddisfazione per la vita» (83_63_DF_DCCV_AVQ_PERSONE_141), solo regioni. (3) Edizione 2026 del BesT: non trovata (la pagina e il percorso 2026 rispondono 404).
- Limiti onesti: dato provinciale, quindi una provincia ha un solo colore; non sono stime sanitarie per persona come PLACES ma indicatori amministrativi e di mortalità.

## Religione (faith, faith_tradition)
- Equivalente americano: U.S. Religion Census 2020, aderenti per 100 residenti e tradizione principale per contea.
- Fonte scelta: in Italia non esiste un conteggio di fedeli per comune (né censimento né dato CEI aperto). Equivalente proposto: luoghi di culto per comune da OpenStreetMap (`amenity=place_of_worship` con `religion` e `denomination`) — comunità OpenStreetMap.
- URL download: https://overpass-api.de/api/interpreter con la query `[out:json];area["ref:ISTAT"="001001"]["admin_level"="8"]->.c;nwr["amenity"="place_of_worship"](area.c);out tags;`          (stato: VERIFICATO http 200, 0,003 MB, application/json; Agliè: 8 chiese, tutte christian/catholic)
- Formato e struttura: JSON Overpass, elements[] con tags (religion, denomination, name). Per tutta Italia: estratto Geofabrik https://download.geofabrik.de/europe/italy-latest.osm.pbf (intestazione VERIFICATA http 200, 2.256 MB, oltre il limite di 300 MB, quindi non scaricato) oppure query Overpass per regione.
- Granularità e copertura: punto, aggregabile a comune; aggiornamento continuo; completezza disomogenea.
- Licenza: ODbL 1.0.
- Come si usa nel gioco: `faith` = luoghi di culto per 10.000 residenti; `faith_tradition` = denominazione più frequente (cattolica quasi ovunque; ortodossa, evangelica, musulmana, ebraica dove presenti), con categorie italiane al posto di quelle americane.
- Alternative: ISTAT AVQ «Pratica religiosa - regioni e tipo di comune» (83_63_DF_DCCV_AVQ_PERSONE_136), quota che va a messa almeno una volta a settimana, solo per regione: NON VERIFICATO per il blocco SDMX.
- Limiti onesti: conta edifici, non persone; nei centri storici le chiese sono tante per ragioni storiche, non per fede attuale; la lente va dichiarata come «luoghi di culto», non «fedeli». Si può anche dichiarare assente.

## Veterani (veterans)
- Equivalente americano: ACS B21001, veterani tra i civili di 18 anni e più; B23025, residenti nelle forze armate.
- Fonte scelta: nessuna. In Italia la leva è sospesa dal 2005 e non esiste uno status di «veterano» rilevato per comune; nessun dataset pubblico conta per comune né gli ex militari né i militari residenti.
- URL download: NON VERIFICATO: non esiste un dato equivalente.
- Formato e struttura: —
- Granularità e copertura: —
- Licenza: —
- Come si usa nel gioco: proposta onesta: togliere la lente `veterans` e lasciare `veterans`, `veterans_pct`, `armed_forces` a null in counties.json, con una nota. Le basi militari, se servono, sono un'altra lente (OSM `landuse=military`, `military=barracks`).
- Alternative: censimento 2011 e 2021 con la professione «forze armate» (grande gruppo 9 della classificazione CP2011): non ho trovato un flusso comunale nell'elenco dei dataflow (solo posizione nella professione e settore per comune): NON VERIFICATO. Una prova Overpass sulle aree militari di Roma è fallita (http 502, server occupato): NON VERIFICATO.
- Limiti onesti: la lente americana non ha senso in Italia; un sostituto inventato sarebbe peggio di un'assenza dichiarata.

## Indice di vulnerabilità sociale e materiale (lente nuova)
- Equivalente americano: nessuna colonna diretta; nel gioco fa il lavoro di un indice di svantaggio (come l'SVI del CDC).
- Fonte scelta: 8milaCensus, indicatori in serie 1991–2011 ai confini 2011, V1 «Indice di vulnerabilità sociale e materiale» (IVSM) — ISTAT.
- URL download: http://web.archive.org/web/2024id_/https://ottomilacensus.istat.it/fileadmin/download/01/confini/confini_01.xlsx          (stato: VERIFICATO http 200, 4,8 MB, xlsx; copia Wayback del 24/10/2022, perché il sito originale ottomilacensus.istat.it risponde 403 «momentaneamente sospesa per manutenzione»). Gli altri diciannove file seguono lo schema `/NN/confini/confini_NN.xlsx` con NN da 01 a 20; tutti presenti in Wayback con stato 200 (verificato con l'indice CDX, solo il 01 scaricato).
- Formato e struttura: foglio «Legenda» con 99 indicatori (P popolazione, S stranieri, F famiglie, A abitazioni, I istruzione, L lavoro, M mobilità, V vulnerabilità) e foglio «<Regione>_dati 1991_2011 conf11»: AnnoCP, Livello territoriale, Codice Regione/Provincia/comune 2011, Denominazione, P1…V9. Simboli: «-» non applicabile, «..» non disponibile. V1 IVSM (media Italia 100 nel 1991), V2 posizione in graduatoria, V3–V9 componenti (alloggi impropri, famiglie numerose, potenziale disagio economico, affollamento, giovani fuori da lavoro e formazione, disagio di assistenza).
- Granularità e copertura: comune ai confini 2011 (circa 8.092 comuni), anni di censimento 1991, 2001, 2011 (Piemonte: 12.286 righe con i tre anni e gli aggregati).
- Licenza: CC BY (dati ISTAT; la copia Wayback non cambia la licenza).
- Come si usa nel gioco: nuova lente `vulnerability` (gruppo people), `higher_is: bad`; e fonte di riserva per istruzione (I), pendolarismo (M8, M9) e disagio economico (V6) al 2011.
- Alternative: IDISE 2023 (vedi Povertà) è l'erede recente: nove indicatori DIS1–DIS9 per 7.900 comuni; ISTAT calcola l'indice composito solo dentro i grandi comuni, ma con gli stessi nove campi si può rifare un indice comunale (metodo AMPI, dichiarandolo nostro). L'aggiornamento IVSM col censimento permanente è descritto in «Le misure della vulnerabilità» (ISTAT 2020, PDF), senza un file comunale trovato.
- Limiti onesti: IVSM è fermo al 2011 e ai confini 2011 (fusioni da riportare al 2025); il sito ufficiale è offline e la copia viene dall'archivio.

## Tabella riassuntiva

| voce | fonte | granularità | stato |
|---|---|---|---|
| home_value | OMI GEOPOI, quotazioni compravendita €/m² (2026/1) | zona OMI → comune | VERIFICATO (scarico pagina per pagina, senza login); il blocco CSV richiede SPID |
| median_rent | OMI GEOPOI, quotazioni locazione €/m² al mese | zona OMI → comune | VERIFICATO (come sopra) |
| homeownership | ISTAT Censimento 2021, DF_DCSS_HUDW_1_COM | comune (7.904) | VERIFICATO |
| bachelors | ISTAT IDISE 2023, CON7 laureati 25–64 | comune (7.900) | VERIFICATO; censimento 2021 TV_1 NON VERIFICATO (blocco SDMX) |
| broadband | AGCOM Broadband Map, copertura FTTH 2026 | comune (7.896) | VERIFICATO (copertura, non abbonamenti) |
| commute | ISTAT matrice pendolarismo 2011, tempo a classi | comune (confini 2011) | VERIFICATO; 2021 NON VERIFICATO |
| poverty | ISTAT IDISE 2023, DIS3 basso reddito equivalente | comune (7.900) | VERIFICATO; alternativa MEF 2024 VERIFICATA |
| uninsured | Min. Salute, residenti per MMG (proxy) | ASL → comune | VERIFICATO (equivalente, non lo stesso dato) |
| amenities | ISTAT BesT 2025 | provincia (107) | VERIFICATO |
| faith, faith_tradition | OpenStreetMap luoghi di culto (proxy) | punto → comune | VERIFICATO su un comune; nessun dato ufficiale di fedeli |
| veterans | nessuna | — | assente, da dichiarare |
| vulnerability (nuova) | ISTAT 8milaCensus IVSM 2011 (copia Wayback) | comune (confini 2011) | VERIFICATO (sito ufficiale offline) |
