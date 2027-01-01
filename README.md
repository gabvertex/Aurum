# Aurum · Oro, argento, Forex e Bitcoin

## Scarica Aurum Desktop

| Sistema | Ultima versione stabile |
|---|---|
| Windows 10/11 x64 con WebView2 | [Installer .exe](https://github.com/gabvertex/Aurum/releases/latest/download/Aurum-Windows-x64.exe) |
| macOS con Apple Silicon | [App .zip per M1 e successivi](https://github.com/gabvertex/Aurum/releases/latest/download/Aurum-macOS-arm64.zip) |
| macOS Intel | [App .zip per Intel](https://github.com/gabvertex/Aurum/releases/latest/download/Aurum-macOS-x86_64.zip) |
| Ubuntu 24.04 amd64 | [Pacchetto .deb](https://github.com/gabvertex/Aurum/releases/latest/download/Aurum-Linux-amd64.deb) |

Su Windows esegui l'installer. Su Mac estrai lo ZIP e sposta Aurum in Applicazioni.
Su Ubuntu apri il pacchetto con il gestore software. I pacchetti non hanno una firma
commerciale né notarizzazione Apple. Il sistema può mostrare un avviso o bloccare l'avvio.
Le [release](https://github.com/gabvertex/Aurum/releases) includono i valori SHA-256.

Al primo avvio, apri **Configura chiavi**. Su Windows puoi usare il terminale MetaTrader 5
già collegato al conto. Per Twelve Data inserisci `TWELVEDATA_API_KEY` e `CAPITALE_CONTO`
e su Windows anche `FONTE_DATI=online`. Salva e riavvia. Telegram è facoltativo.
Chiudere la finestra ferma le analisi.

**Cartella dati** apre il tuo profilo. Se passi dai sorgenti, chiudi entrambe le versioni e
copia nel nuovo profilo i tuoi `.env`, `config.local.yaml` e `trading.db` dopo aver conservato
una copia di sicurezza. Il programma non importa automaticamente i dati del repository.

* Windows · `%LOCALAPPDATA%\Aurum\Profilo`
* macOS · `~/Library/Application Support/Aurum`
* Ubuntu · `~/.local/share/aurum` o `$XDG_DATA_HOME/aurum`

Aurum Desktop verifica le release stabili all'avvio e ogni ora. Puoi usare **Cerca aggiornamenti**
anche se disattivi il controllo automatico con `auto_update: {enabled: false}` in `config.local.yaml`.
Quando compare **Aggiorna a v…**, conferma per scaricare il pacchetto per il tuo sistema.
Aurum controlla dimensione e SHA-256 forniti da GitHub. Su Windows si chiude e il programma di
installazione lo riapre. Su Mac sostituisci l'app in Applicazioni e su Ubuntu conferma
nel gestore pacchetti. I dati personali rimangono nel profilo.

> **Avvertenza.** Aurum produce analisi e segnali a scopo informativo e di studio. Non è consulenza
> finanziaria e non apre ordini. Il trading con leva comporta un rischio elevato di perdita:
> ogni decisione resta tua.

> **English.** Aurum analyses gold (XAUUSD), silver (XAGUSD), Bitcoin (BTCUSD) and forex pairs every five minutes. It reads prices
> from MetaTrader 5, combines technical, macro and news modules (with Claude classifying the
> headlines), and sends signals with entry, stop, targets and lot size to Telegram. It never
> places orders. It includes a local web dashboard, backtesting and walk-forward testing.
> Windows reads prices from MetaTrader 5; on macOS (where the MetaTrader5 Python package does not
> exist) prices come from Twelve Data. `pip install -r requirements.txt`, then `python gui.py`, or use
> the one-line installers in `installa/`: started from *Avvia Aurum*, it updates itself from GitHub
> (`main`, fast-forward only; personal settings go in `config.local.yaml`). It is for study only
> and is not financial advice.

## Stato dei segnali

La **1.0.2** aggiunge il contesto orario, i limiti di rischio aggregato e una stima
dei costi più prudente. Vedi [Segnali e rischio](RISCHIO.md). Il report mensile
mostra anche i [risultati delle nuove simulazioni](risultati/verifica_102.csv).
Nessuna delle 30 varianti provate per ciascun mercato ha superato la selezione.

Per impostazione predefinita Aurum mostra **solo analisi e simulazioni** finché il singolo
mercato non supera la verifica fuori campione. I risultati del metodo precedente, incluso
il modello sull'oro, restano consultabili ma non abilitano gli invii. I segnali già aperti
continuano a essere seguiti. Vedi [la ricerca su sei mercati](RICERCA.md) e
[la revisione iniziale](REVISIONE.md).

**Bitcoin in dollari** è nella lista dei mercati. Se hai definito `symbols` in
`config.local.yaml`, aggiungi `BTCUSD` anche lì. Con MT5 Aurum cerca BTCUSD e varianti
come XBTUSD e usa il contratto del broker. Con [Twelve Data](https://twelvedata.com/exchanges/digital_currency)
usa BTC/USD, anche nel fine settimana. Il grafico Bitstamp è indicativo e può differire dal feed.
La parte tecnica usa giorni UTC per i livelli e per il backtest BTC. Le candele D1 di MT5
seguono l'orario del broker. Rimane il blocco per eventi USD ad alto impatto. Il motore
esclude i punteggi macro, DXY, COT e notizie su oro e dollaro dal calcolo per Bitcoin.

Nel feed online 1 lotto BTC equivale per ipotesi a 1 BTC e lo spread fisso vale 20 USD.
Per entrambi i feed il modello di costo BTC assume una commissione totale dello 0,10%
(`backtest.bitcoin_fee_bps` pari a 10), in aggiunta a `commission_price`. Sono ipotesi
di simulazione, da confrontare con il contratto effettivo.

## Alternativa per sviluppatori · installazione dai sorgenti

Un comando scarica Aurum in Documenti con git, prepara Python e le
librerie, crea il file `.env` da compilare e il collegamento **Aurum** sul Desktop. Se mancano Git o
Python li installa (su Windows con winget, chiedendo conferma).

Windows: apri **PowerShell** e incolla

```powershell
irm https://raw.githubusercontent.com/gabvertex/Aurum/main/installa/windows.ps1 | iex
```

Mac: apri il **Terminale** e incolla

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/gabvertex/Aurum/main/installa/mac.sh)"
```

Poi compila il `.env` che si apre da solo: senza MetaTrader 5 servono `TWELVEDATA_API_KEY`,
`CAPITALE_CONTO` (il tuo capitale, per i lotti) e su Windows `FONTE_DATI=online`; per l'AI
`XKIRO_API_KEY`. Telegram è facoltativo: ognuno crea il proprio bot con @BotFather. Usare il bot di
un altro manderebbe ogni messaggio più volte e i comandi arriverebbero a uno solo.

Ognuno ha il suo Aurum: capitale e lotti propri, pausa propria, quote gratuite proprie (Twelve Data,
xkiro). I segnali arrivano solo mentre il proprio computer è acceso e Aurum è aperto.

**Aggiornamenti.** Aurum aperto da *Avvia Aurum* (o dal collegamento sul Desktop) scarica da GitHub
l'ultima versione di `main` prima di partire e poi ogni ora (`auto_update` in `config.yaml`). Se
trova una versione nuova mentre gira, si riavvia da solo tra un'analisi e l'altra e la pagina nel
browser si ricarica. In fondo alla pagina c'è la versione in uso. Nessuna modifica locale viene
sovrascritta: se tocchi i file di Aurum l'aggiornamento si ferma e la pagina dice quali file lo
bloccano. Per questo le impostazioni personali vanno in **`config.local.yaml`** (vedi
`config.local.example.yaml`): contiene solo le voci da cambiare, vale sopra `config.yaml` e git lo
ignora, come il `.env`. Chi modifica il codice può spegnere l'aggiornamento con
`auto_update: {enabled: false}` in `config.local.yaml`. Con `python gui.py` lanciato a mano Aurum non
si aggiorna mai.

## Interfaccia grafica

Doppio clic su **Avvia Aurum.bat** (oppure `python gui.py`): si apre il browser su
http://127.0.0.1:8765. Aurum gira solo su questo computer: il server ascolta su 127.0.0.1 e non è
raggiungibile da altri PC. Nella finestra nera resta acceso il ciclo di analisi (lo stesso di
`python main.py`): chiuderla ferma Aurum. *Avvia Aurum* prima scarica gli aggiornamenti (vedi sopra).
La finestra resta quasi vuota: dati, segnali e avvisi sono nella pagina, il registro completo è in
`sistema.log`.

Cosa mostra: punteggio e previsione per ogni simbolo, segnale attivo con entrata, stop, TP e lotti,
dettagli tecnici (bid/ask, spread, ATR M15, struttura per timeframe, livelli chiave e pivot),
grafico TradingView, risultati dei segnali chiusi in R e storico dei segnali. La verifica sullo storico sta nel report del mese.
**Ricalcola analisi** aggiorna i dati di mercato. **Cerca aggiornamenti** controlla la versione desktop.
Puoi mettere in pausa i segnali, consultare le notifiche, stampare il report del mese e scaricare lo
storico per Excel. Segnali e notifiche restano in `trading.db` nella cartella del profilo desktop
o, se esegui i sorgenti, nella cartella del progetto. Per il backup chiudi prima Aurum.

**Notifiche.** Gli stessi messaggi di Telegram (segnali con commento AI, TP e stop raggiunti, briefing)
e gli errori (prezzi non disponibili, chiavi sbagliate, notizie non lette) compaiono in basso a destra
e spariscono da soli dopo qualche secondo. Lo storico, con i testi completi, è nel pannello
**Notifiche** in alto, con il numero di quelle nuove. Lo stesso errore si notifica al massimo una volta
l'ora; nello storico si vede quante volte si è ripetuto. Senza Telegram configurato non si perde niente.

**Le notizie e la macro aiutano?** Per ogni analisi Aurum registra anche il segnale che avrebbe dato la
sola parte tecnica (tabella `ombra` in `trading.db`), con le stesse regole: calendario, spread, limiti di
perdita e un solo segnale tecnico per simbolo alla volta. Non viene mai inviato, ma viene seguito fino a TP o
stop. L'interfaccia e il report mensile confrontano i due tipi in R per operazione; il verdetto arriva
dopo almeno 30 operazioni chiuse per tipo.

### Collegare MetaTrader 5

1. Installa MetaTrader 5 dal sito del tuo broker su questo stesso PC e accedi al conto (prima un demo).
2. Lascia il terminale aperto e collegato: Aurum legge solo prezzi e conto, non serve abilitare il
   trading algoritmico.
3. Nel `.env` metti `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER` (gli stessi del login in MT5).
4. Controlla che i nomi dei simboli del broker coincidano con `symbols` in `config.yaml`
   (alcuni broker usano `XAUUSD.r` o `GOLD`: in quel caso scrivi il nome del broker).
5. Avvia Aurum: in alto il pallino diventa verde con "MetaTrader 5 collegato".

### TradingView

TradingView non offre un'API per collegare programmi esterni in locale. Aurum mostra il grafico
ufficiale di TradingView dentro la pagina (serve internet) e calcola gli indicatori in Python sugli
stessi prezzi del broker. Gli alert via webhook di TradingView non sono usati: richiedono un piano a
pagamento e un indirizzo pubblico su internet, contro la scelta di far girare tutto in locale.


Il motore analizza metalli, Bitcoin e coppie Forex
con MetaTrader 5, combina analisi tecnica, macro, COT e notizie lette da Claude, e invia **un solo
segnale** (il migliore) su Telegram quando tutte le condizioni sono rispettate. Non apre ordini da solo.

> Nessun sistema garantisce profitti. I segnali sono uno strumento di supporto, non consulenza
> finanziaria. Va provato su un conto **demo** prima di qualsiasi uso reale.

## Cosa fa a ogni ciclo (ogni 5 minuti)

1. Scarica da MT5 le candele chiuse D1, H4, H1, M15 di ogni simbolo (orari convertiti in UTC).
2. Calcola un punteggio da −100 a +100 per ogni modulo:
   - **structure**: struttura di mercato su D1/H4/H1 (swing, HH/HL, BOS/CHOCH), EMA, MACD, RSI
   - **trigger**: su M15 BOS/CHOCH recenti, liquidity sweep di PDH/PDL/PWH/PWL/Asian High-Low, FVG
   - **macro** (FRED): Treasury 2 anni, bilancio Fed (QE/QT)
   - **dollar_yields**: DXY calcolato dalle 6 coppie del broker + tasso reale 10 anni (FRED)
   - **cot** (solo oro e argento): Managed Money dalla CFTC
   - **news**: titoli Finnhub classificati da Claude (rialzista/ribassista, importanza, durata)
3. Media pesata (pesi in `config.yaml`) → previsione rialzista / ribassista / neutra.
4. Filtri: soglia, trigger nella stessa direzione, H4 non fortemente contrario, nessun evento
   ad alto impatto (calendario Forex Factory), spread, limiti di perdita giornaliera/settimanale,
   niente duplicati.
   Con `require_validation: true` anche il punteggio tecnico deve superare la soglia nella direzione
   proposta. I segnali deboli restano esclusi perché non validati. Senza modello ML servono almeno
   50 casi nella stessa fascia tecnica e una frequenza di successo almeno pari al pareggio storico.
   Il filtro ML, quando attivo, usa invece la soglia del modello. La sua stima non è calibrata.
   Il costo stimato di spread, commissioni e slittamento sui due lati non può superare
   `risk.max_cost_r` (0,20 R). Il controllo precede l'invio e vale anche in simulazione.
   Gli acquisti e le vendite devono superare la verifica separatamente per il singolo mercato.
   Gli scenari tecnici restano nella pagina come simulazioni. Il contesto H1 è sperimentale.
5. Lo stop è collocato oltre uno swing, tra 1 e 4 ATR. Il target predefinito vale 2 R
   al prezzo di riferimento. Al bordo sfavorevole della fascia di ingresso di 0,25 R il rapporto
   lordo può scendere a 1:1,40. I lotti tengono conto di quel bordo, dello slittamento e delle commissioni.
   Il budget di partenza dell'1% si riduce quando la volatilità sale o sono già aperti altri segnali.
   I limiti predefiniti sono il 2% totale e l'1,5% nello stesso verso sul dollaro.
   Vedi [formule, ipotesi e limiti](RISCHIO.md). I risultati sono teorici.
   La **fiducia** riporta, quando disponibile, la quota di operazioni simili (stesso simbolo, direzione e fascia di
   punteggio tecnico) chiuse in guadagno nello storico e quella che servirebbe per il pareggio. Viene da
   `backtest.py` (`parametri/*.json`, sola parte tecnica), non dall'AI né dal punteggio. L'AI aggiunge una
   **nota** con il suo parere (favorevole, prudente o contrario), salvata nel segnale; non decide i segnali.
6. Ogni minuto segue i segnali aperti sulle candele M1, aggiorna nella pagina prezzo e risultato, avvisa se lo
   scenario non è più valido (chiusura M15 oltre l'invalidazione) e registra take profit o SL, con
   risultato in R salvato nel database `trading.db`.

Un modulo senza dati (chiave mancante) esce dalla media e il report lo dice.

## Installazione (Windows)

Requisiti: **Windows 10/11**, **Python dalla 3.10 alla 3.14 a 64 bit** (consigliato 3.12: per Python 3.15 il
pacchetto `MetaTrader5` non esiste ancora e `pip` risponde "No matching distribution found") e Git.

```powershell
git clone https://github.com/gabvertex/Aurum.git
cd Aurum
```

1. Installa **MetaTrader 5** dal sito del tuo broker, apri il terminale e fai login al conto
   (meglio un conto demo). Il terminale deve restare aperto: il programma legge i prezzi da lì
   (non serve abilitare il trading algoritmico, perché non apre ordini).
2. Nel Market Watch rendi visibili i simboli di `config.yaml` e controlla che ci sia l'oro. Aurum lo trova
   da solo anche se il broker lo chiama `GOLD` o `XAUUSDm` (e l'argento `SILVER`); se non ci riesce scrivi il nome in `config.local.yaml`.
3. Installa le librerie:
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
   Nei comandi più sotto usa `.venv\Scripts\python` al posto di `python`.
4. Copia `.env.example` in `.env` e metti le chiavi (tutte gratuite tranne Claude, che costa
   pochi centesimi per ciclo di notizie). Per Claude puoi anche usare `ant auth login` invece della chiave.

## Installazione (Mac)

Su Mac la libreria Python di MetaTrader 5 non esiste: Aurum prende i prezzi da **Twelve Data**
(chiave gratuita) e tutto il resto funziona uguale: interfaccia, punteggio, segnali, Telegram, report,
backtest. Gli ordini li inserisci tu in MetaTrader 5 per Mac, come su Windows.

Requisiti: **macOS** con **Python 3.10+** (da python.org, oppure `brew install python`) e Git.

```bash
git clone https://github.com/gabvertex/Aurum.git
cd Aurum
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

1. Prendi una chiave gratuita su [twelvedata.com](https://twelvedata.com/pricing) e mettila in
   `TWELVEDATA_API_KEY` nel file `.env`.
2. Metti il tuo capitale in dollari in `CAPITALE_CONTO` (serve per calcolare i lotti: senza MT5 Aurum
   non può leggerlo dal conto).
3. Le altre chiavi (FRED, Finnhub, Claude, Telegram) come su Windows.
4. Avvio: doppio clic su **Avvia Aurum.command** nel Finder. La prima volta macOS può bloccarlo:
   clic destro → *Apri* → *Apri*. In alternativa, dal Terminale: `python gui.py` con `.venv` attivo.
   In alto nell'interfaccia compare "Prezzi collegati da Twelve Data".

Differenze rispetto a Windows con MetaTrader 5:

| | Windows con MT5 | Mac (Twelve Data) |
| --- | --- | --- |
| Prezzo | quello del tuo broker, dal vivo | chiusura dell'ultima candela M15 (fino a 15 minuti di ritardo); i segnali nascono comunque alla chiusura della M15 |
| Argento (XAGUSD) | sì | no: non è nel piano gratuito, Aurum lo salta |
| Spread | reale | fisso, 0,30 USD sull'oro, 20 USD su BTC, 1,2 pip sul Forex |
| Capitale per i lotti | letto dal conto | `CAPITALE_CONTO` nel `.env`, in dollari |
| Segnali aperti seguiti su | candele M1 | candele M15 |
| Indice del dollaro (DXY) | calcolato dalle 6 coppie del broker | non usato, per restare nel limite gratuito; resta il tasso reale |
| Candela giornaliera | come la chiude il broker | 00:00-24:00 UTC |

Il piano gratuito di Twelve Data permette 800 richieste al giorno e 8 al minuto: Aurum scarica un
timeframe solo quando si chiude una candela nuova, circa 127 richieste al giorno per simbolo, quindi
4 simboli stanno nel limite. Il prezzo di Twelve Data può differire di qualche decimo da quello del
tuo broker: prima di entrare controlla il prezzo in MT5.

Su Windows puoi usare la stessa modalità mettendo `FONTE_DATI=online` nel `.env`.

## Avvio

Prova senza inviare né salvare nulla (stampa il report di ogni simbolo):
```powershell
python main.py --dry
```
Ciclo continuo con Telegram:
```powershell
python main.py
```
Con il briefing di Claude a video: `python main.py --dry --briefing`.

Comandi del bot: `/stato`, `/ultimo`, `/analisi XAUUSD`, `/pausa`, `/riprendi`. Kill-switch: crea un file `PAUSA`
nella cartella. Log in `sistema.log`.

Test:
```powershell
python -m pytest
```

## Backtest e walk-forward

Prima di fidarti dei segnali, prova la strategia sullo storico del tuo broker (MT5 aperto):
```powershell
python backtest.py --symbol XAUUSD --years 3
python backtest.py --symbol BTCUSD --years 3
```
Senza MT5, con storico reale scaricato da Twelve Data (chiave gratuita `TWELVEDATA_API_KEY` nel `.env`;
lo storico resta in `dati/<simbolo>_M15.csv`):
```powershell
python backtest.py --symbol XAUUSD --online --years 3
python backtest.py --symbol BTCUSD --online --years 3
```
Con lo storico online lo spread è fisso (valore tipico in `data_online.py`), con MT5 è quello reale.
Con `--csv` l'eventuale colonna `spread` è in punti. Quando manca, si applica lo stesso
spread simulato del feed online. Per i CSV i risultati finiscono in `dati/verifica`,
separati dai parametri del sistema live. Puoi cambiare cartella con `--output-dir`.
Per CSV e Twelve Data si isolano le barre M15 fuori sessione prima del calcolo.
Il filtro segue gli orari di riferimento di New York descritti in [RICERCA.md](RICERCA.md).
Le barre MT5 mantengono gli orari del broker. Se contengono prezzi del sabato su mercati
diversi da Bitcoin, il backtest resta diagnostico. Per questi strumenti gli ingressi
del sabato UTC sono esclusi anche dal vivo.

La prima volta calcola i punteggi candela per candela (circa 2 minuti per anno di storico), poi li
tiene in `backtest_cache_<simbolo>.pkl` e le prove successive durano secondi. Se MT5 non dà abbastanza
storico, in *Strumenti → Opzioni → Grafici* alza "Max barre nel grafico".

Stampa due risultati:
1. **Parametri di `config.yaml` su tutto il periodo**: solo indicativo.
2. **Walk-forward**. Sceglie soglia e peso del trigger su 6 mesi, massimizzando la media
   in R meno l'errore standard campionario. Li prova sui 2 mesi successivi, poi scorre avanti.
   Ogni finestra si ferma all'ultima candela chiusa entro il confine e scarta le operazioni
   ancora aperte. Le finestre ripartono senza posizioni e con limiti di rischio azzerati.
   Stampa anche lo stesso walk-forward **con il filtro di machine learning** (`ml.py`, regressione
   logistica allenata solo sulle operazioni precedenti al periodo di prova).

Alla fine scrive `parametri/<simbolo>.json`: soglia e peso del trigger tarati sugli ultimi 6 mesi e,
solo se ha migliorato il risultato fuori campione, il modello ML. Il sistema live li usa **solo se i
criteri di successo sono superati** e se metodo, configurazione tecnica, parametri di rischio
e fonte (MT5 o Twelve Data) corrispondono. Un CSV è solo diagnostico. La verifica scade
90 giorni dopo l'ultima candela. Servono almeno 50 operazioni in 12 settimane distinte,
profit factor ≥ 1,30 e drawdown ≤ 15 R. Ricampionando le settimane con operazioni 4.000 volte
con reinserimento, anche il percentile 2,5 della media in R deve essere positivo.
La direzione proposta deve superare gli stessi controlli e conservare un saldo positivo
quando si addebita una seconda volta il costo stimato di spread, commissioni e slittamento.
I vecchi file di parametri senza statistiche per direzione richiedono un nuovo backtest.
Questo controllo non esclude sovraottimizzazione o cambi di regime.
Ripeti la taratura una volta al mese per ogni simbolo.

Statistiche: operazioni, win rate, profit factor, expectancy e drawdown in R (1R = la perdita di uno
stop pieno), Sharpe. Tutte le operazioni finiscono in `backtest_<simbolo>.csv`. I criteri minimi per
passare al demo sono in `config.yaml → backtest.success` (Appendice B: decidili tu).

Il backtest M15 riutilizza le funzioni tecniche del sistema live sui dati disponibili in ciascun istante,
con spread, slippage, commissioni e uscita dopo 96 barre M15. Dal vivo il monitoraggio
continua fino a stop o target. Online si saltano le barre iniziate prima del segnale, perciò
un movimento nella prima frazione di candela può sfuggire. Il backtest misura **solo la parte tecnica**:
macro, notizie, COT e calendario non hanno uno storico "come era allora" facile da ricostruire.
Le candele H1/H4/D1 sono ricostruite dalle M15 e lo SL/TP è controllato su candele M15 (se in una
candela si toccano entrambi, conta lo SL). Misura R per singola operazione, senza ricostruire i
lotti, l'equity o l'esposizione simultanea dell'intero portafoglio.

## TradingView

TradingView non ha un'API pubblica per leggere indicatori (lo dice anche la specifica, sezione 3):
gli indicatori (RSI, MACD, EMA, ATR, Bollinger, VWAP, pivot) sono calcolati in Python sugli stessi
prezzi del broker, con le formule standard di TradingView. Usa TradingView per guardare il grafico
e confrontare i livelli che il report stampa.

## Intelligenza artificiale (Claude o modelli gratuiti di xkiro.com)

**Notizie e geopolitica nel segnale.** Con `FINNHUB_API_KEY` e la chiave dell'AI nel `.env`, l'AI valuta
ogni titolo (guerre, sanzioni, Fed, inflazione...) e il modulo Notizie entra nella previsione
(`weights.news`). Regole prudenti:

- il punteggio è una media pesata per importanza, confidenza ed età: una notizia sola non supera mai 50
  e dieci titoli sullo stesso fatto non valgono dieci fatti;
- se le notizie spingono contro il segnale oltre `news.block_against` (50), il segnale non parte;
- le notizie da sole non creano mai un segnale: serve comunque il trigger tecnico;
- se manca una chiave, o l'AI non valuta nulla da più di 3 ore, le notizie escono dal punteggio e il
  segnale lo dice.

Il segnale (Telegram e pagina) elenca le notizie che hanno pesato, anche quelle contrarie: tema, impatto,
importanza, fonte, ora e motivo; la principale geopolitica c'è sempre. L'effetto delle notizie non è
verificato dal backtest (manca lo storico): lo misura il confronto "Le notizie e la macro aiutano?".


- `news_ai.py`: classifica i titoli Finnhub (impatto su oro e dollaro) e alimenta il modulo Notizie.
- `ai_brief.py`: commenta ogni segnale inviato, prepara il briefing giornaliero (dopo
  `ai.briefing_hour_utc`) e risponde a `/analisi`. Non cambia mai i segnali; se l'API non risponde il
  sistema continua senza commento.

Il fornitore si sceglie in `config.yaml` → `ai.provider`:

- `xkiro` (impostato): i modelli gratuiti di [xkiro.com](https://xkiro.com), con la chiave in
  `XKIRO_API_KEY` nel `.env` (account gratuito, chiave da *Dashboard → API keys*). I modelli di
  `ai.xkiro_models` si provano in ordine: se uno non risponde si passa al successivo. Il piano gratuito
  dà 500.000 token al giorno (1 milione con la verifica Telegram), condivisi tra i modelli gratuiti:
  finiti quelli, notizie e commenti si fermano fino alle 00:00 UTC e il resto di Aurum continua.
- `claude`: l'API di Anthropic (`ANTHROPIC_API_KEY` oppure `ant auth login`), modello in `ai.model`
  e `news.model`.

Con xkiro le risposte dei modelli vengono controllate prima di entrare nel punteggio: una valutazione
fuori schema (tema o impatto non previsti) viene scartata. xkiro è un rivenditore (ditta individuale in
Vietnam): titoli delle notizie e report di analisi passano da xkiro e dal fornitore del modello (Qwen,
Cohere). Non contengono dati personali né il saldo del conto. I modelli gratuiti possono
cambiare senza preavviso: se uno sparisce, sostituiscilo in `ai.xkiro_models` (elenco su xkiro.com/models).

## Non ancora fatto (fasi successive della specifica)

- Backtest dei moduli macro/notizie/COT (manca lo storico "come era allora")
- Dashboard web, PostgreSQL (ora SQLite), Volume Profile / CVD, Order/Breaker/Mitigation Block,
  surprise dei dati macro rispetto alle previsioni, altre banche centrali
- Esecuzione automatica degli ordini (volutamente esclusa: decisione di Appendice B)

## Pubblicare una versione desktop

Aggiorna `VERSION` nel formato `1.2.3` e `installa/RELEASE.md`, poi invia le modifiche a
`main`. Su GitHub apri **Actions → Aurum Desktop → Run workflow** e scegli `main`.
In alternativa invia il tag corrispondente, ad esempio `v1.2.3`. Usa un numero nuovo
per ogni release. Il workflow esegue i test, compila i quattro pacchetti e pubblica
la release solo se tutti i controlli riescono. Un semplice commit non aggiorna le app desktop.
Per collaudare un passaggio di versione, dopo la pubblicazione usa **Actions → Prova aggiornamento Windows**
e inserisci il numero precedente senza `v`. Il test su macchina temporanea controlla la visibilità del
pulsante nella finestra Windows, esegue annullamento e conferma tramite l'interfaccia locale in Edge e
verifica il nuovo processo, il file scaricato, la pausa, le chiavi fittizie e il database.

## Licenza

Rilasciato sotto licenza **MIT**. Vedi [LICENSE](LICENSE).
