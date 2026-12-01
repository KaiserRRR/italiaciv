# italiaciv: l'Italia come un gioco di strategia, da dati pubblici

Un progetto di [Roberto Ruggeri](https://www.linkedin.com/in/robertoruggeri/). Nasce da [usaciv](https://karpathy.ai/usaciv/) di Andrej Karpathy (licenza MIT, vedi `LICENSE`) e lo estende con 20 lenti in più, la vista «Quartieri» e la qualità dell'aria. La mappa
disegna l'Italia vera come una mappa 4X a esagoni, con le stesse parti dell'originale: terreno, regioni, città con le
rese, lenti, risorse, strade e ferrovie, porti e aeroporti, forti, meraviglie, rotte commerciali, la vista città con
cittadini e distretti, dieci consiglieri e l'Almanacco con le fonti. L'interfaccia è in italiano.

Online: <https://italiaciv.it>. Il progetto è gratuito e aperto: per segnalare un errore o proporre un dato vedi
`CONTRIBUTING.md`.

## Avvio

```bash
python -m pipeline serve --port 8799     # http://127.0.0.1:8799
```

I dati costruiti sono in `web/data/`; `web/` è un sito statico. Per rifarli dalle fonti:

```bash
python -m pipeline fetch      # scarica (con cache in data/raw/)
python -m pipeline process    # fonti → data/interim/
python -m pipeline build      # interim → web/data/
```

Le soglie di popolazione che decidono quali città si disegnano sono tarate sugli USA; `city_pop_scale` (0,2) in world.json le riporta alle dimensioni dei SLL per rango.

Su Windows serve `PYTHONIOENCODING=utf-8` davanti ai comandi. L'originale americano, per confronto, è in
`riferimento_usa/` (stesso sito con i dati USA).

## Scala

Un'unità della mappa vale 200 m (`MAP_UNIT_KM` in `pipeline/core/geo.py`, `map_unit_km` in world.json): gli esagoni
restano di 25 unità come nell'originale (5 km veri di raggio) e la grafica e lo zoom funzionano senza ritocchi. Aree e
densità sono sempre in km² veri. Il contratto dei file tiene i nomi americani dei campi (states = regioni, counties =
comuni, cbsa = sistema locale del lavoro) perché il frontend li legge così.

## Che cosa corrisponde a che cosa

| Originale (USA) | Edizione italiana |
|---|---|
| Stati, contee | 20 regioni, 7.896 comuni (ISTAT, confini 2025) |
| Aree metropolitane (CBSA) | 515 sistemi locali del lavoro ISTAT 2021 |
| Popolazione ACS, serie PEP | ISTAT POSAS 2020-2025, riportata sui comuni di oggi con le variazioni amministrative |
| Rese (occupati per settore, PIL BEA) | Eurostat conti regionali per provincia 2023, ripartiti ai comuni per residenti (stime) |
| Reddito mediano delle famiglie | reddito IRPEF per contribuente (MEF 2023) |
| (nuova) Reddito per zona, vista «Quartieri» | misura «Reddito medio (stima)» nei 41 comuni di cui il MEF pubblica i redditi IRPEF 2023 per CAP: il reddito medio del CAP è riportato sulle zone OMI con gli indirizzi OpenStreetMap (media dei CAP pesata per indirizzi, arrotondata a 100 €, solo con almeno 15 indirizzi nella zona). È una stima, non un dato ufficiale per zona (`pipeline/sources/mef_cap.py`, `osm_cap.py`, `pipeline/build/quartieri_reddito.py`) |
| Valore delle case, affitti | quotazioni OMI 1° semestre 2026 per zona (Agenzia delle Entrate, GEOPOI): 23.264 zone con confini, colorate sulla mappa e elencate nella vista città; la vista «Quartieri» (`#view=quartieri&comune=015146`) mostra un comune alla volta su strade OpenStreetMap, con contorni a 8 m (`web/data/quartieri/`, `pipeline/build/quartieri.py`) |
| Disoccupazione (BLS LAUS) | censimento permanente ISTAT 2024, residenti 25-64, via Cruscotto Italia di AgID |
| Lenti ACS (povertà, laureati, pendolarismo…) | indicatori comunali ISTAT 2023, matrice del pendolarismo 2011, AGCOM (fibra), censimento 2011 per comune (case di proprietà) |
| (nuove) | zona sismica, alluvioni, frane, suolo consumato, posti letto turistici, case vuote, auto per abitante, auto Euro 0-3, feriti sulle strade 2020-2024, raccolta differenziata e rifiuti per abitante 2024 (ISPRA, catasto rifiuti), fondi PNRR per abitante dei progetti del comune (Italia Domani), colonnine di ricarica (GSE), enti del terzo settore (RUNTS), spesa corrente e investimenti del comune per abitante (pagamenti SIOPE 2025, MEF Ragioneria Generale dello Stato), farmacie, posti letto in ospedale per sistema locale (Protezione civile, ISPRA, ISTAT, ACI, Ministero della Salute via Cruscotto Italia AgID); livello «Qualità dell'aria»: 676 stazioni ISPRA/SNPA con una media annuale dal 2022 (PM2,5, PM10, NO₂ contro i valori guida OMS 2021), le stazioni chiuse sono escluse |
| Benessere (CDC), non assicurati | indice di salute BES per provincia, emigrazione ospedaliera BES |
| Religione (Religion Census) | luoghi di culto OpenStreetMap |
| Disastri FEMA e NOAA | stati di emergenza della Protezione civile 2013-2026 |
| Veterani (ACS) | pensioni di guerra per provincia (MEF, ottobre 2026) |
| Cittadini (ACS) | professioni (censimento 2021, regione), età (POSAS), mezzi (2011), titoli di studio in 4 classi (censimento 2024), nascita (2021, provincia) |
| Distretti (BLS QCEW) | addetti ISTAT ASIA 2023 per divisione ATECO (via Cruscotto Italia), stessa regola del quoziente di localizzazione; governo, accampamento, atenei e musei statali su prove pubblicate; nella vista città i distretti con un luogo vero stanno sull'esagono libero più vicino a quel luogo |
| Risorse EIA/MSHA | centrali JRC (carbone aggiornato al 2026), concessioni UNMIG, grandi dighe MIT, 76 miniere attive ISPRA (banca dati GeMMA, Servizio Geologico d'Italia) di 9 minerali industriali: feldspato, marna da cemento, bentonite, sale, caolino, talco, fluorite, olivina, argilla; il valore è la superficie della concessione in ettari (la produzione per sito non è pubblicata, e 30 siti non hanno nemmeno la superficie); 11 accumuli a batteria da OpenStreetMap (elenco parziale: solo gli impianti mappati dai volontari, valore in MW; `pipeline/sources/osm_batterie.py`, ODbL); licenza ISPRA CC BY 4.0 |
| Porti USACE, aeroporti FAA | Eurostat (dati ISTAT) 2025, coordinate OurAirports/UN-LOCODE |
| Forti DoD MIRTA | installazioni OpenStreetMap, spesa Eurostat COFOG |
| Meraviglie NPS, NSF, IPEDS | parchi nazionali, luoghi statali più visitati MiC, atenei per fondi UE (CORDIS), monumenti simbolo (siti UNESCO e il Duomo di Milano, posizione Wikidata), con disegni propri (Duomo, Torre di Pisa, Colosseo, templi, trulli, Venezia) |
| Rotte FAF5 | flussi ferroviari tra regioni Eurostat 2020; per ogni regione la merce principale caricata su strada (gruppi NST 2007, Eurostat road_go_na_rl3g 2025, esclusi i gruppi residuali), mostrata come dato della regione e non della rotta |

L'elenco completo delle fonti, con file, date e licenze, è nell'Almanacco (pagina Fonti) e in `web/data/sources.json`.
La ricerca delle fonti, voce per voce, è in `ricerca/`.

## Che cosa manca, e perché

- **Titoli di studio in 5 classi e case di proprietà 2021 per comune** (oggi 2011): il server dati ISTAT (esploradati.istat.it)
  rifiuta le connessioni; disoccupazione, titoli di studio (4 classi) e addetti ASIA arrivano dal Cruscotto Italia di
  AgID, che ripubblica gli stessi dati ISTAT per comune. "Università frequentata senza laurea" in Italia non è rilevato.
- **Accumuli a batteria**: elenco parziale, solo gli impianti mappati in OpenStreetMap (11), perché non esiste un elenco
  aperto degli impianti con la posizione (Terna pubblica solo i totali).
- **Centrali nucleari e miniere di carbone**: in Italia non ce ne sono di attive, quindi quei tipi dell'originale non
  compaiono. Mancano anche i minerali metallici (oro, rame, ferro...): non ci sono miniere attive di questi nel dato ISPRA.
- **Merce per singola rotta**: non esiste. Eurostat e ISTAT non pubblicano i flussi tra regioni incrociati con la merce; le rotte ferroviarie non hanno merce e la merce su strada è solo per regione di carico.
- **Veterani**: in Italia non esiste una statistica dei veterani. La lente «Pensioni di guerra» mostra le pensioni di guerra pagate dal MEF per provincia (ottobre 2026), non i veterani; Massa-Carrara ed Enna non hanno un ufficio pagatore nel file e restano senza dato.
- **Fibra in Alto Adige**: nella Broadband Map AGCOM 93 dei 116 comuni della provincia di Bolzano hanno una copertura
  FTTH sotto il 5%, 71 dei quali zero (Vipiteno, Castelrotto, Brennero e Racines compresi): è il dato dichiarato dagli operatori alla fonte, non
  un errore di aggancio. I comuni della Sardegna, che AGCOM elenca con i codici ISTAT delle province del 2025, sono
  agganciati per regione e nome.
- **Variazione dei residenti di Misiliscemi**: il comune è nato nel 2021 da Trapani e non ha il dato 2020; la variazione
  di Trapani è calcolata sui confini del 2020, contando anche i residenti di Misiliscemi.
- **Anno di entrata in servizio di alcune centrali**: il JRC non lo indica per molti gruppi, e per due gruppi a gas
  (Enipower Ravenna, Pomigliano d'Arco) scrive 1899, un valore segnaposto che la mappa non mostra.
- **Siti militari**: OpenStreetMap non è un registro; fari, caserme abbandonate, ruderi e resti della Grande guerra sono
  esclusi, e le 40 aree militari senza nome portano il nome del comune che le contiene («Area militare di Grosseto»).
- **Personale e spesa militare per regione**: non pubblicati.
- **Visitatori dei parchi nazionali**: non esistono; i parchi sono ordinati per superficie.
- Le pagine dev (`web/dev/`) e i controlli `pipeline check` sono quelli americani, in `archivio_usa/`.
