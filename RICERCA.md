# Aurum · Ricerca su sei mercati

**Nessuna regola ha superato l'intero protocollo.** Le simulazioni restano separate dagli
avvisi operativi. I risultati si possono consultare nel report del mese o nel
[confronto in CSV](risultati/confronto.csv). Le somme in R esprimono multipli del rischio
iniziale di ciascuna operazione prima dei costi. Non misurano il rendimento percentuale di un conto.

## Correzione dello storico

Le copie in `dati/puliti` mantengono gli orari UTC originali. Per stabilire se una barra
M15 rientra nella sessione si usa l'ora civile di New York, con l'ora legale. Il riferimento
è l'[orario pubblicato da OANDA](https://www.oanda.com/uk-en/trading/hours-of-operation/).
Per il Forex la finestra va dalle 17:05 alle 16:59 del giorno seguente, per i metalli
dalle 18:05 alle 16:59. Si usano solo intervalli completi, dalla domenica sera al venerdì.
Per Bitcoin la sessione è continua. Gli orari del broker possono differire.

| Serie locale | Originali | Fuori sessione | Di cui sabato UTC | Utilizzabili | Intervalli assenti |
|---|---:|---:|---:|---:|---:|
| Oro | 84.665 | 15.206 | 6.573 | 69.459 | 1.009 |
| EUR/USD | 83.050 | 10.680 | 4.600 | 72.370 | 1.228 |
| Bitcoin | 106.000 | 0 | 0 | 106.000 | 0 |

Gli intervalli assenti includono festività, chiusure anticipate e possibili lacune.
Rimangono vuoti. Le copie esatte si riducono a un solo record. Se due versioni con lo
stesso orario sono discordanti si isolano entrambe. Ogni file ha un elenco degli scarti
e uno degli orari mancanti. [Il registro di controllo](risultati/controlli.json) include
le impronte dei CSV originali.

Tra agosto e ottobre 2025 la differenza mediana assoluta tra le chiusure dell'oro delle
due fonti è di 18,71 punti base. Sullo stesso trimestre EUR/USD ha uno scarto di 0,17.
Per l'oro uno spostamento di una o quattro barre in entrambe le direzioni non riduce lo
scarto mediano. Le fonti sono state tenute separate, senza sostituire i prezzi divergenti.

## Strategia M15 originale

Sui file locali ripuliti il walk-forward copre le finestre successive alla preparazione
degli indicatori e a sei mesi di taratura. I dati iniziano il 10 dicembre 2023.
I CSV locali terminano il 9 dicembre 2026, quelli dell'altro archivio il 30 novembre 2026.
Il diverso calendario delle barre sposta l'inizio delle finestre di taratura.

| Serie | Metodo | Operazioni | Totale | Profit factor | Calo massimo | P2,5 della media |
|---|---|---:|---:|---:|---:|---:|
| Oro locale | Tecnica | 744 | +19,3 R | 1,04 | 40,6 R | −0,083 R |
| Oro locale | Con ML | 50 | +2,5 R | 1,08 | 6,6 R | −0,280 R |
| Oro secondo archivio | Tecnica | 745 | −2,3 R | 1,00 | 78,3 R | −0,116 R |
| Oro secondo archivio | Con ML | 114 | −1,4 R | 0,98 | 18,8 R | −0,316 R |
| EUR/USD locale | Tecnica | 526 | −57,7 R | 0,84 | 66,9 R | −0,214 R |
| EUR/USD locale | Con ML | 28 | −6,1 R | 0,68 | 10,2 R | −0,679 R |
| EUR/USD secondo archivio | Tecnica | 687 | −66,2 R | 0,86 | 86,7 R | −0,199 R |
| EUR/USD secondo archivio | Con ML | 25 | +0,4 R | 1,03 | 8,4 R | −0,492 R |

Il P2,5 è il percentile 2,5 della media per operazione ottenuta ricampionando intere settimane.
Un valore sotto zero indica che questi dati sono compatibili anche con una perdita media.
Sull'oro il risultato cambia segno passando al secondo archivio. Anche parametri e
numero di ingressi cambiano perché la taratura si ripete su ciascuna fonte. Il vantaggio
non è stabile. I dettagli delle operazioni sono in `dati/verifica` e `dati/replica`.
Lo storico BTC M15 è invariato. Si veda [la prima verifica](REVISIONE.md).

## Nuove strategie

I due esperimenti coprono **646 combinazioni di mercato, regola e orizzonte**. Molte sono
correlate. Le 310 varianti su barre orarie includono direzione di sessione, trend,
momentum, ritracciamenti, ritorno alla media, RSI e rotture di canale. Le 336 varianti
su barre giornaliere comprendono anche inversioni, consenso fra trend e momentum,
durata massima di 3 o 10 giorni e periodi fra 10 e 180 giorni. Su Bitcoin si simula
solo l'acquisto spot. Una posizione alla volta per singola regola.

1. **Sviluppo** dal 2010 al 2017, su BTC da dicembre 2013 al 2018. Selezione dal 2018
   al 2020, su BTC dal 2019 al 2020. Ogni segmento richiede 50 operazioni. Il punteggio
   è il minore tra i due rendimenti medi settimanali, ciascuno penalizzato di un errore
   standard e calcolato con costi maggiorati del 50%. Un punteggio positivo è necessario.
2. **Blocco delle scelte** prima della prova. Una regola per mercato e frequenza.
   Solo due regole su Bitcoin hanno superato la selezione. Le altre dieci sono riportate
   come diagnostica anche se il risultato successivo è positivo.
3. **Prova temporale** dal 1° gennaio 2021 al 30 novembre 2023. **Replica** dal 1° gennaio
   2024 al 29 novembre 2026. La replica si sovrappone alle date della prima revisione.
   Le due fonti rappresentano lo stesso mercato e non sono osservazioni indipendenti.
4. **Criteri** in ogni periodo si richiedono 50 operazioni, 12 settimane attive,
   profit factor almeno 1,30, calo massimo entro 15 R, due anni positivi e saldo positivo
   a costi doppi. Si richiede un limite inferiore positivo sulla media, ricampionando
   50.000 volte blocchi di quattro settimane al livello 0,025 / 12 per i dodici finalisti.
   I limiti congiunti sono nel CSV. Anche la replica sui CSV locali deve passare quando disponibile.

| Mercato | Regola selezionata | Test | Replica | Replica a costi doppi |
|---|---|---:|---:|---:|
| Oro | Rottura H1 alle 08, 8 ore | −4,8 R | +13,8 R | +10,77 R |
| Oro | Canale 10 giorni, uscita entro 3 | −7,4 R | +7,1 R | +3,19 R |
| EUR/USD | Rottura H1 alle 12, 4 ore | −11,1 R | −2,8 R | −9,30 R |
| EUR/USD | Inversione 10 giorni, uscita entro 3 | +1,4 R | −3,4 R | −11,05 R |
| BTC/USD | Rottura del massimo a 5 giorni | +12,8 R | +1,5 R | −2,04 R |
| BTC/USD | Consenso a 90 giorni, uscita entro 10 | −0,8 R | +4,5 R | +0,76 R |
| Argento | RSI H1 a mezzanotte, 8 ore | −19,2 R | −17,8 R | −29,97 R |
| Argento | Canale 10 giorni, uscita entro 3 | +2,1 R | +0,8 R | −3,60 R |
| GBP/USD | Rottura H1 alle 12, 4 ore | −5,9 R | −4,9 R | −11,82 R |
| GBP/USD | Inversione 30 giorni, uscita entro 10 | −3,7 R | +4,4 R | −3,26 R |
| USD/JPY | Rottura H1 alle 08, 8 ore | +6,5 R | +1,2 R | −2,34 R |
| USD/JPY | RSI breve, trend a 30 giorni | +0,6 R | +2,1 R | −0,78 R |

**Costi e limiti.** Spread costante in unità di prezzo secondo `data_online.specs`,
commissioni da configurazione, inclusi 10 punti base andata e ritorno per BTC.
Per H1 lo slittamento è 0,05 ATR per lato, per D1 0,025 ATR complessivi.
Per D1 su metalli e valute si assume un finanziamento del 5% annuo su entrambi i versi.
La prova a costi doppi mantiene gli stessi ingressi. I livelli sono teorici e su una
barra ambigua si assume lo stop. Le interruzioni a posizione aperta in H1 ricevono almeno
1 R di perdita. Il test giornaliero usa le barre disponibili e non ricostruisce i movimenti
mancanti. Su argento ci sono 22.608 intervalli M15 assenti nel lungo archivio.
Non sono simulati ordini reali né l'effetto congiunto di più posizioni sul conto.

## Fonti e riproduzione

Per BTC si usano le [candele Bitstamp](https://www.bitstamp.net/api/) H1, poi le M15 aggregate
in H1 da dicembre 2023. Per gli altri strumenti si usano file M5 pubblicati da **bunqi**
su Hugging Face con etichetta OANDA. Sono archivi di terzi e non certificano la disponibilità
del prezzo presso il broker. I 203 file mensili per mercato vanno da gennaio 2010 a novembre
2026. Si aggregano tre intervalli M5 completi per barra M15.

| Archivio | Revisione scaricata |
|---|---|
| [Oro](https://huggingface.co/datasets/bunqi/OANDA_XAUUSD_Gold) | `3b2c751e94a0bb45dd527554014d522bf3ebd7fd` |
| [EUR/USD](https://huggingface.co/datasets/bunqi/OANDA_EURUSD_EURUSD) | `dfe276cc646748bc959aea1eece17f5eaafc69dc` |
| [Argento](https://huggingface.co/datasets/bunqi/OANDA_XAGUSD_Silver) | `a4228cf84dc277d0d0fa2cb3926036f26a597643` |
| [GBP/USD](https://huggingface.co/datasets/bunqi/OANDA_GBPUSD_GBPUSD) | `0ee331e0c0c268c49c720e2eb4a69f2bb81a419b` |
| [USD/JPY](https://huggingface.co/datasets/bunqi/OANDA_USDJPY_USDJPY) | `d2082fac650f3cf5e05c2d9224f26dee0be3bf65` |

I dati e le singole operazioni restano nella cartella locale `dati`, esclusa da Git.
Per ripetere le verifiche dalle scelte già bloccate si usano questi comandi nell'ambiente del progetto.

```powershell
python ricerca.py --verifica
python swing.py --verifica
python confronto.py --verifica
python -m pytest -q
```

In una nuova cartella con gli stessi originali, si usa prima `python storico.py --archivi`,
poi i tre script senza `--verifica` per fissare le scelte. L'importazione Parquet richiede
DuckDB, installato separatamente in `dati/strumenti` durante questa prova.
La preparazione delle copie M15 locali con `python storico.py` non richiede DuckDB.
I file di selezione non vengono sovrascritti. Sono disponibili le copie delle scelte
[orarie](risultati/selezione_H1.json), [giornaliere](risultati/selezione_D1.json) e
[sugli altri tre mercati](risultati/selezione_estesi.json). Nuove modifiche richiedono una verifica
su dati non utilizzati per scegliere le strategie.
