# Aurum · Ricerca su sei mercati

## Prova 1.0.2 · sessioni orarie e stop mobili

**Zero mercati convalidati su sei.** Ho confrontato 30 varianti per mercato.
Nessuna ha superato la selezione sul 2015–2020. Per trasparenza la tabella mostra
la variante prima in classifica per ciascun mercato, mantenuta identica in tutte le
prove. Ogni cella indica il totale netto in unità di rischio iniziale (R) e tra
parentesi il numero di operazioni. Le cifre non sono percentuali di rendimento.

| Mercato | 2021–nov. 2023 | 2024–nov. 2026 | Stessa replica a costi doppi | Archivio precedente |
|---|---:|---:|---:|---:|
| Oro | −2,41 (58) | +29,20 (47) | +23,96 | +1,32 (54) |
| Argento | −7,42 (12) | +16,97 (10) | +16,06 | +0,14 (15) |
| EUR/USD | −0,50 (65) | −3,44 (23) | −4,97 | −7,09 (173) |
| GBP/USD | −16,97 (166) | −9,73 (88) | −14,90 | −20,47 (233) |
| USD/JPY | −20,46 (172) | −13,76 (205) | −24,43 | +0,86 (327) |
| BTC/USD | −4,02 (43) | −4,79 (31) | −8,61 | −4,61 (431) |

Oro e argento cambiano segno tra le due prove. Anche nella replica positiva entrambi
restano sotto il minimo di 50 operazioni. Raddoppiando i costi nell'archivio precedente,
tutti e sei i risultati sono negativi. Il [CSV completo](risultati/verifica_102.csv)
riporta anche il drawdown e le date effettive.

### Come leggere il test

* **Sviluppo.** Le [180 combinazioni](risultati/sviluppo_102.csv) sono valutate separatamente
  nel 2015–17 e nel 2018–20. Il punteggio è la media settimanale a costi moltiplicati
  per 1,5 meno un errore standard. Il valore −1000000 indica campione insufficiente.
  Vince il punteggio peggiore più alto fra i due periodi. Entrambi devono essere positivi.
  Le [scelte e le impronte dei file](risultati/selezione_102.json) sono state fissate prima del controllo.
* **Controlli.** Il 2021–23 e il 2024–26 erano già stati esaminati in altre ricerche.
  I nuovi archivi orari del 2007–09 e, per Bitcoin, del 2012–novembre 2013 verificano
  la tenuta in regimi precedenti allo sviluppo. Non costituiscono una prova prospettica.
  Restano solo il 10–11 dicembre 2026 per metalli e valute e il 27–31 dicembre per BTC.
  Nessuna operazione valutabile in questi giorni. Le regole giornaliere richiedono
  almeno 46 giorni di calendario residui. La finestra è troppo breve anche per il criterio
  dei due anni positivi. Nessun parametro è stato ritoccato sui risultati di controllo.
* **Soglie per periodo.** Almeno 50 operazioni su almeno 12 settimane attive, due anni
  positivi, profit factor almeno 1,30, drawdown massimo di 15 R, saldo positivo anche a
  costi doppi e limite inferiore della media per operazione sopra zero. Il limite usa
  50.000 ricampionamenti di blocchi di quattro settimane al quantile 0,025/6.
  La correzione per i sei mercati non elimina il [rischio di sovraottimizzazione](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf)
  dovuto alle ricerche ripetute.

### Modelli e ipotesi

Le 12 varianti intraday stimano il risultato netto con regressione ridge per sessione
o regime di mercato. Il modello si aggiorna ogni mese su 180 o 730 giorni e richiede
almeno 150 esiti già disponibili. Si valutano le 01, 07 e 13 UTC, tre soglie di ingresso,
uno stop a 3 ATR orari, un obiettivo di 2 R e una durata massima di sei ore.
Le 18 varianti giornaliere seguono forza, rottura di canale o ripresa su 20, 60 o 120
sedute. Lo stop mobile a 1,5 o 3 ATR cambia dalla barra successiva. Si esce entro
30 barre. Bitcoin ammette solo acquisti.

La simulazione applica lo spread fisso del feed online, salvo BTC con spread proporzionale
dello 0,04% e commissione totale dello 0,10%. Lo slittamento per lato è il 5% dell'ATR
orario o il 5% di un quarto dell'ATR giornaliero. Le strategie giornaliere sui mercati
diversi da BTC includono un costo di finanziamento ipotetico del 5% annuo.
Sono stime storiche. I costi effettivi dipendono dal broker.

Per ripetere la verifica sul tag v1.0.2 servono gli archivi di sviluppo descritti più
avanti e DuckDB. La prova ha usato pandas 3.1.2, NumPy 2.5.5 e DuckDB 2.0.1.
Eseguire `python archivio_102.py` per scaricare i controlli H1 dalle revisioni
elencate sotto e da [Bitstamp](https://www.bitstamp.net/api/), poi
`python ricerca_102.py --verifica`. Se i dati o il codice differiscono,
la verifica si interrompe. Le singole operazioni restano in `dati/controllo_102/trades`.

## Esperimenti precedenti

Per la prova H1 e la verifica M15 separata per acquisti e vendite vedi
[Segnali e rischio](RISCHIO.md).
La strategia M15 originale arrotondava lo stop ai decimali del prezzo. Il nuovo metodo
lo arrotonda verso l'esterno sul passo negoziabile.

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
