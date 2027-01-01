# Aurum 1.0.2 · Segnali e rischio

**Nessuno dei sei mercati ha dimostrato un vantaggio affidabile in questa prova.**
Aurum mantiene la modalità di analisi per i mercati senza convalida. La nuova lettura
oraria aiuta a distinguere una tendenza da un movimento irregolare. Non autorizza ordini
o invii su Telegram. Le simulazioni descrivono prezzi ipotetici, senza accesso alle
esecuzioni di un conto reale.

## Che cosa cambia per ciascun mercato

| Mercato | Dettaglio del calcolo | Verifica disponibile |
|---|---|---|
| BTC/USD | Giornata UTC, commissione ipotizzata di 10 punti base andata e ritorno, 1 BTC per lotto online. Le notizie sui metalli restano escluse. | H1 solo acquisti, M15 acquisti e vendite teoriche |
| Oro XAU/USD | Contratto online di 100 once. Su MT5 si usa il simbolo del broker, anche GOLD. | H1 e due archivi M15 |
| Argento XAG/USD | Contratto online di 5.000 once. Il nome SILVER è riconosciuto. Servono un feed che lo includa o MT5. | H1 |
| EUR/USD | Il calcolo online ipotizza 100.000 EUR per lotto e controvalore in USD. | H1 e due archivi M15 |
| GBP/USD | Stesso metodo, con 100.000 GBP e una serie propria per la volatilità. | H1 |
| USD/JPY | La perdita in yen viene convertita in dollari al prezzo di stop simulato inclusivo di slittamento. Se manca il cambio, il calcolo si ferma. | H1 |

Sono ipotesi del simulatore per un conto online in USD. Su MT5 Aurum ottiene una stima
nella valuta del conto con [order_calc_profit](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py).
Confronta la stima con il [valore del tick in perdita](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants)
e usa la maggiore. Se il terminale non restituisce una perdita valida, il segnale operativo
resta bloccato. I test automatizzati sostituiscono il terminale con risposte simulate.

## Quanto rischio resta disponibile

Il budget per un nuovo segnale è il minimo fra tre quantità, espresse in percentuale
del capitale al momento dell'analisi.

1. Il limite per operazione, normalmente 1%, moltiplicato per il fattore di volatilità.
2. Il 2% meno i budget prenotati dai segnali aperti.
3. L'1,5% meno i budget già impegnati nella stessa direzione sul dollaro.

Per esempio, un acquisto di oro con un budget dell'1% lascia al massimo lo 0,5% per
un acquisto EUR/USD o una vendita USD/JPY. Tutti e tre hanno la stessa esposizione
nominale al dollaro. Anche BTC/USD conta per questa somma, senza ipotizzare una
correlazione stabile con l'oro. Le posizioni opposte consumano il limite totale.

I limiti riguardano **i segnali di Aurum**. Sommano le percentuali prenotate all'origine
fino alla chiusura, anche dopo un primo target. Non vengono ricalcolati gli importi dei
vecchi segnali se cambia il capitale. Aurum non conosce le operazioni manuali, i cambi
di volume dell'utente o il margine residuo. I segnali pieni e deboli condividono il
budget e i limiti di perdita. Le simulazioni tecniche hanno un conteggio separato.
Se più mercati offrono un ingresso nello stesso ciclo, il programma salva al massimo
un nuovo segnale operativo. Le altre proposte non prenotano capitale.

### Volatilità e lotti

A ogni chiusura oraria si calcola il true range diviso per la chiusura precedente.
La media delle ultime 24 osservazioni viene divisa per la mediana delle 120 medie
precedenti sullo stesso mercato. Con rapporto `q`, il moltiplicatore del budget è
`min(1, 1.5 / q)`. Una volatilità tripla dimezza il limite individuale. Una volatilità
bassa non lo aumenta. Il rapporto richiede almeno 145 barre H1 valide.
È un vincolo prudenziale scelto per il progetto. Nei test ha anche peggiorato
alcuni risultati, in particolare su Bitcoin.

Lo stop viene arrotondato verso l'esterno sul passo di prezzo negoziabile. Per i lotti
si parte dal bordo sfavorevole della fascia di ingresso, aggiungendo lo slittamento in
entrata e allo stop e la commissione stimata. Lo spread è già incluso nel prezzo di
ingresso bid/ask. La quantità viene arrotondata per difetto al passo del contratto.
Se il minimo è troppo grande, manca il capitale o il budget è esaurito, non parte
alcun nuovo segnale operativo. Le simulazioni possono restare visibili senza lotti.

Esempio puramente numerico su oro con capitale 10.000 USD e limite di 100 USD. Se
l'ingresso peggiore dista 6 USD dallo stop e slittamenti e commissioni aggiungono
0,50 USD per oncia, un lotto da 100 once rischia 650 USD. Con passo di 0,01 lotti,
0,15 lotti corrispondono a 97,50 USD. Con 0,16 si supererebbe il limite.

Con target a 2 R e deriva di 0,25 R il rapporto lordo al bordo sfavorevole è
`(2 − 0,25) / (1 + 0,25) = 1,40`. La dashboard mostra questo rapporto e la perdita
stimata. Un salto di prezzo oltre lo stop può aumentare la perdita. Quando la barra
di uscita apre oltre lo stop iniziale, il monitoraggio considera anche quello scarto.
Il saldo in R resta riferito all'entrata centrale teorica. Le notifiche di esito non
sono una contabilità del conto.

I valori si modificano nel gruppo `risk` di [config.local.yaml](config.local.example.yaml).
Il file personale è escluso da Git. Una modifica alle impostazioni di rischio richiede
una nuova convalida dei parametri del simbolo.

## Prova H1 sui sei mercati

Il riferimento è il segno della differenza fra medie semplici a 24 e 120 barre.
Il filtro richiede anche un movimento netto sulle ultime 24 barre nella stessa direzione,
almeno pari al 25% della somma degli spostamenti assoluti fra chiusure consecutive.
La dashboard indica un contesto incerto quando manca la conferma. La direzione H1 non
modifica il punteggio M15. Il fattore di volatilità interviene solo sulla dimensione.

Gli ingressi seguono la chiusura che genera il segnale. Per Forex e metalli si provano
le ore 00 e 08 di New York. Per BTC si usano le 00, 08 e 16 UTC. Si simula una posizione
alla volta per mercato e regola, stop a 3 ATR orari, target a 2 R e durata massima di
8 barre. Si addebitano spread, slittamento e commissioni del modello. Le interruzioni
durante la posizione valgono una perdita di almeno 1 R lordo. Le chiusure di mercato
possono quindi penalizzare i risultati. Il confronto non usa i segnali M15 di Aurum.

**Periodo dal 1° gennaio 2024 al 29 novembre 2026.** Tutti i saldi sono espressi
in unità di rischio a dimensione piena. Le ultime due colonne includono la riduzione
del budget per volatilità. La colonna con costi doppi mantiene gli stessi ingressi.

| Mercato | Riferimento | Con filtro | Operazioni filtrate | Filtro e dimensionamento | Costi doppi |
|---|---:|---:|---:|---:|---:|
| Oro | −59,7 | +3,4 | 453 | +4,1 | −15,75 |
| Argento | −125,0 | −31,1 | 432 | −30,6 | −64,81 |
| EUR/USD | −85,9 | −13,5 | 423 | −12,2 | −40,41 |
| GBP/USD | −84,6 | −12,6 | 419 | −12,7 | −37,92 |
| USD/JPY | −50,7 | +0,1 | 430 | −1,0 | −23,13 |
| BTC/USD | −152,3 | −36,4 | 451 | −38,6 | −86,11 |

Il filtro riduce anche il numero di operazioni. Un saldo meno negativo non dimostra
che il segnale preveda bene i prezzi. In tutti e sei i casi il percentile 2,5 della media
ricampionata per settimane resta negativo. Il [CSV completo](risultati/contesto_h1.csv)
include anche il periodo dal 1° gennaio 2021 al 30 novembre 2023, i cali massimi e
il numero di ingressi ridimensionati. Gli archivi erano già stati esaminati. I risultati
sono esplorativi e non costituiscono una nuova prova indipendente.

## Convalida M15 per direzione

Nel walk-forward il motore seleziona i parametri su sei mesi e li prova sui due
successivi. Il metodo selezionato deve superare la convalida complessiva, poi la
direzione candidata deve superarla separatamente. Occorrono almeno 50 operazioni,
12 settimane attive, profit factor almeno 1,30, calo massimo fino a 15 R e percentile
2,5 positivo della media, ottenuto con 4.000 ricampionamenti settimanali.
Serve anche un saldo positivo addebitando una seconda volta spread di ingresso,
commissione e slittamenti sui medesimi ingressi. I gap non vengono duplicati.
Per il filtro senza ML occorrono inoltre almeno 50 casi nella fascia di punteggio
della stessa direzione e una quota di vincite almeno pari al pareggio calcolato.
Il risultato di un acquisto non alimenta la fiducia per una vendita.

Nelle [20 verifiche direzionali](risultati/direzioni_m15.csv) nessuna combinazione
supera il controllo. Sull'oro, gli acquisti tecnici producono +28,1 R sul primo
archivio e +7,3 R sul secondo. Lo stress porta questi saldi a −1,63 e −25,15 R.
Su Bitcoin le 32 vendite con filtro ML sommano +2,1 R, che diventano −2,51 R
sotto stress. Il campione è insufficiente anche prima della prova sui costi.

Le verifiche coprono BTC/USD su Bitstamp e oro ed EUR/USD su due archivi per
ciascuno. Per argento, GBP/USD e USD/JPY è stata eseguita la prova H1. I CSV
locali restano diagnostici. Le statistiche M15 sono per operazione con rischio
unitario, senza simulare i lotti o le esposizioni simultanee del portafoglio.

## Riproduzione

Dopo la [preparazione degli archivi locali](RICERCA.md), dalla cartella del progetto
con le dipendenze installate esegui i comandi seguenti. I due script leggono
`config.yaml` senza le impostazioni personali e producono solo risultati di ricerca
e cache. Le serie originali restano locali.

```powershell
python verifica_h1.py
python verifica_m15.py
python -m pytest -q
```

Per replicare i vecchi esperimenti usa i file di configurazione e gli script della
loro revisione. Conserva separati gli esiti di prove diverse. Una verifica su nuove
date deve partire da regole già fissate.
