# Aurum · Verifica del 26 dicembre 2026

> **Aggiornamento** · Questi numeri precedono la pulizia delle sessioni.
> I risultati su dati corretti, i confronti tra fonti e la ricerca su sei strumenti
> sono in [RICERCA.md](RICERCA.md). Con il codice aggiornato i comandi in fondo
> applicano automaticamente il filtro e producono risultati diversi per oro ed EUR/USD.

**Nessuna delle sei varianti provate supera i criteri di attivazione.** La configurazione
predefinita mantiene i sei mercati in sola analisi. Continuano a funzionare grafici, punteggi,
simulazioni tecniche e monitoraggio dei segnali già registrati. I file precedenti di oro,
argento e Forex restano disponibili, ma il nuovo motore non li usa per autorizzare ingressi.

## Risultati fuori campione

| Mercato | Filtro ML | Operazioni | Positive | Profit factor | Totale | Calo massimo | Media per operazione | P2,5 della media |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| BTC/USD | No | 651 | 35,5% | 0,81 | −82,2 R | 102,5 R | −0,126 R | −0,228 R |
| BTC/USD | Sì | 55 | 32,7% | 0,85 | −5,6 R | 9,6 R | −0,102 R | −0,442 R |
| Oro/USD | No | 931 | 36,2% | 1,00 | −2,2 R | 49,9 R | −0,002 R | −0,089 R |
| Oro/USD | Sì | 115 | 37,4% | 1,00 | +0,3 R | 19,2 R | +0,002 R | −0,242 R |
| EUR/USD | No | 569 | 31,3% | 0,75 | −95,1 R | 100,9 R | −0,167 R | −0,263 R |
| EUR/USD | Sì | 33 | 24,2% | 0,45 | −13,3 R | 15,7 R | −0,403 R | −0,760 R |

1 R è la distanza iniziale tra entrata e stop espressa come rischio per operazione.
Il risultato somma multipli di R senza capitalizzazione. Le commissioni e i gap possono
portare una perdita oltre 1 R. Il profit factor divide il totale dei guadagni per il valore
assoluto delle perdite. Le colonne sono arrotondate separatamente.

Su Bitcoin il modello ML ha selezionato solo 55 operazioni, l'ultima a marzo 2026.
Il calo massimo più contenuto coincide con una forte riduzione delle operazioni.
Sull'oro il risultato medio con ML è prossimo a zero e il calo supera il limite di 15 R.
Su EUR/USD il modello ML peggiora la media e non raggiunge le 50 operazioni richieste.

## Dati e limiti

- **BTC/USD** · 106.000 barre M15 consecutive dal 18/12/2023 al 26/12/2026, scaricate
  dall'[API pubblica di Bitstamp](https://www.bitstamp.net/api/). Prima finestra di prova
  dal 15/01/2025. Spread ipotizzato di 20 USD, commissione complessiva dello 0,10%.
  Il feed di esecuzione del broker può differire. Lo storico spot non replica un contratto CFD.
- **Oro ed EUR/USD** · 84.665 e 83.050 barre M15 dei CSV già presenti dal 10/12/2023 al
  09/12/2026. Finestre di prova dal 03/04/2025 e dal 23/03/2025. Spread ipotizzati di
  0,30 e 0,00012 USD, commissione aggiuntiva zero. Sono presenti rispettivamente 6.573 e
  4.600 barre di sabato UTC. I risultati riportati includono queste barre e sono solo
  diagnostici. La loro negoziabilità non è verificata. Per confronto, gli
  [orari pubblicati da OANDA](https://www.oanda.com/uk-en/trading/hours-of-operation/)
  distinguono la settimana operativa del Forex da quella delle criptovalute.
- **Argento, GBP/USD e USD/JPY** · Nessuna nuova valutazione. Mancavano i CSV delle
  candele M15 nel progetto. Le vecchie cache dei punteggi non bastano per rifare la prova.

## Come leggere la verifica

La taratura usa sei mesi e la prova i due mesi successivi. L'ultima finestra può essere
più corta. Le operazioni prive di esito alla fine di una finestra sono escluse. Il modello
ML usa solo operazioni concluse prima del periodo di prova. Per valutare l'incertezza si
estraggono con reinserimento settimane intere di operazioni 4.000 volte. P2,5 indica il
percentile 2,5 delle medie risultanti. Ogni variante deve superare zero anche in questa
colonna, oltre alle soglie di numerosità, profit factor e calo massimo del [file di configurazione](config.yaml).

L'ingresso avviene all'apertura successiva senza saltare intervalli mancanti. Lo slittamento
ipotizzato è 0,05 ATR in entrata e di nuovo allo stop o all'uscita a tempo. Dopo 96 barre
il backtest esce a mercato. Dal vivo il sistema segue i livelli fino a stop o target.
Sono esclusi finanziamento, calendario, notizie, COT, macro e concorrenza tra simboli.
Le prove non misurano il rendimento di un conto reale.

La soglia per i costi di 0,20 R e la penalizzazione dell'incertezza in taratura sono state
introdotte dopo una prima simulazione sullo stesso storico BTC. La verifica è esplorativa.
Servono nuovi dati indipendenti prima di concludere che le modifiche migliorino i rendimenti.
Anche i [risultati storici positivi non garantiscono profitti](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-47).

## Riproduzione locale

I CSV e gli esiti completi sono nella cartella locale `dati`, esclusa da Git.
Per ripetere le prove con questi stessi file e mantenere separati i parametri del broker
si possono usare i comandi seguenti nell'ambiente Python del progetto.

```powershell
python backtest.py --symbol BTCUSD --csv dati/Bitstamp_BTCUSD_M15.csv --output-dir dati/revisione
python backtest.py --symbol XAUUSD --csv dati/XAUUSD_M15.csv --output-dir dati/revisione
python backtest.py --symbol EURUSD --csv dati/EURUSD_M15.csv --output-dir dati/revisione
python -m pytest -q
```

In `dati/revisione/backtest_<simbolo>.csv`, le serie `walk_forward` e `walk_forward_ml`
corrispondono alla tabella. La serie `config` copre anche il periodo di taratura ed è esclusa.
