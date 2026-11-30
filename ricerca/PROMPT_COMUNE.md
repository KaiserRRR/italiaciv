# Ricerca fonti italiane per italiaciv — prompt identico per tutti gli agenti

Contesto: stiamo rifacendo per l'Italia il sito https://karpathy.ai/usaciv/ (gli USA come mappa di un gioco di strategia,
ogni numero da dati pubblici). Il progetto è in E:\italiaciv. Il contratto dei dati americani è in
E:\italiaciv\docs\DATA_CONTRACTS.md; le fonti americane usate sono descritte in E:\italiaciv\archivio_usa\web_data\sources.json.
La mappa italiana usa già: confini ISTAT 2025 (comuni = "counties", regioni = "states"), i 515 Sistemi Locali del
Lavoro 2021 come "città", popolazione ISTAT POSAS/STRASA 2025, redditi IRPEF MEF 2023, ESA WorldCover, ETOPO1, Natural Earth.

Il tuo compito: per OGNI voce dell'elenco del tuo AMBITO (in fondo), trova la migliore fonte pubblica italiana (o europea
che copre l'Italia) che la sostituisca, e VERIFICALA davvero.

## Regole (obbligatorie, uguali per tutti)

1. Cerca sul web (WebSearch, modalità "standard"; "extended" solo se la standard non trova). Leggi le pagine ufficiali
   (ISTAT, esploradati.istat.it, demo.istat.it, MEF, Agenzia Entrate OMI, MASE, MIMIT/UNMIG, Terna, GSE, ISPRA, MUR/USTAT,
   MiC, Protezione Civile, ENAC/Assaeroporti, Assoporti, Eurostat, JRC, OpenStreetMap, dati.gov.it, GitHub ufficiali).
2. Per ogni candidato trova l'URL di DOWNLOAD DIRETTO (file o endpoint API, non la pagina) e provalo con Bash:
   `curl -sL -A "Mozilla/5.0" --max-time 120 -o /tmp/x "<url>" -w "%{http_code} %{size_download} %{content_type}\n"`
   poi guarda l'inizio del file (intestazione CSV, prime righe, struttura zip con `unzip -l`, chiavi JSON). Per SDMX ISTAT
   usa https://esploradati.istat.it/SDMXWS/rest/ (dataflow, poi data con formato csv: header
   `Accept: application/vnd.sdmx.data+csv;version=1.0.0`). Non dichiarare MAI "verificato" un URL che non hai scaricato.
3. Se un URL richiede login, registrazione, SPID o captcha, scrivilo e cerca un'alternativa aperta.
4. Granularità preferita, in ordine: comune > SLL > provincia > regione. Indica sempre quella reale del file.
5. Se per una voce in Italia non esiste un dato equivalente (es. assicurazione sanitaria, veterani, religione), dillo
   chiaramente e proponi l'equivalente italiano più sensato e onesto (stesso ruolo nel gioco), verificato con le stesse regole.
6. Non inventare numeri, anni o URL. Dove un dato non è verificato scrivi "NON VERIFICATO" e perché.
7. Non scaricare file più grandi di 300 MB; per quelli grandi basta l'intestazione (Range: bytes=0-100000).
8. Salva i file scaricati di prova solo in /tmp o nello scratchpad, non nel progetto.
9. Scrivi il risultato in E:\italiaciv\ricerca\<AMBITO_ID>.md con ESATTAMENTE questo formato per ogni voce:

```
## <voce>
- Equivalente americano: <cosa usava usaciv>
- Fonte scelta: <titolo> — <ente>
- URL download: <url diretto>          (stato: VERIFICATO http 200, <MB>, <tipo>) | NON VERIFICATO: <motivo>
- Formato e struttura: <colonne/chiavi principali, codifica, separatore>
- Granularità e copertura: <comune/SLL/...>, <n. righe>, <anno/i>
- Licenza: <...>
- Come si usa nel gioco: <campo/lente/file del contratto che alimenta>
- Alternative: <altre fonti trovate, con stato>
- Limiti onesti: <cosa non è uguale all'originale>
```

In fondo al file: una tabella riassuntiva `voce | fonte | granularità | stato`.

Alla fine rispondi con un riassunto di massimo 15 righe: voci coperte, voci senza equivalente, URL che richiedono login.
