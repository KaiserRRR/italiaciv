# Contribuire a italiaciv

Grazie dell'interesse. La mappa è fatta solo di dati pubblici: ogni numero deve avere una fonte che chiunque può
riaprire.

## Segnalare un errore

Apri una segnalazione (Issues) dicendo dove l'hai visto (comune, lente o vista, meglio con il link copiato da
«Condividi»), che cosa ti aspettavi e, se la conosci, la fonte che lo dimostra.

## Proporre un dato nuovo

Serve una fonte pubblica, con licenza che ne permetta il riuso, e che copra tutta l'Italia o dica chiaramente dove
non arriva. Indica l'indirizzo del file, l'anno e la licenza. Le stime vanno chiamate stime anche nell'interfaccia.

## Modificare il codice

1. Fai una copia (fork) e un ramo per la modifica.
2. `python -m pipeline serve --port 8799` avvia il sito con i dati già costruiti in `web/data/`.
3. Se tocchi la pipeline: `python -m pipeline process <fonte>` e `python -m pipeline build`. I file grezzi
   (`data/raw/`) non stanno nel repository: si riscaricano con `python -m pipeline fetch`.
4. Apri una richiesta di modifica (pull request) piccola, che fa una cosa sola, con una schermata se cambia ciò
   che si vede. Le modifiche entrano dopo la revisione di chi mantiene il progetto.

## Regole

- Testi dell'interfaccia in italiano, con gli accenti.
- Nessuna chiave, nessun servizio a pagamento, nessun dato personale.
- Ogni fonte nuova va registrata in modo che compaia nella pagina Fonti dell'Almanacco, con la licenza vera; se la
  licenza non è verificata si scrive «da verificare».
- Con i server pubblici si scarica piano: una richiesta alla volta e pause.

## Licenza

Il codice è MIT (vedi `LICENSE`), come usaciv di Andrej Karpathy da cui deriva. I dati restano dei rispettivi enti,
alle loro condizioni: l'elenco è nell'Almanacco e in `web/data/sources.json`.
