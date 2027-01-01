"""Backtest e walk-forward (sezione 9).

Condivide con il motore live i punteggi tecnici e le regole per entrata, costi e livelli.
Ricostruisce le candele superiori dalle M15 e simula l'esecuzione all'apertura successiva.

  python backtest.py --symbol XAUUSD --years 3
  python backtest.py --csv storico_m15.csv --symbol XAUUSD     (colonne: time,open,high,low,close,tick_volume,spread)

Cosa NON entra nel backtest (non esiste uno storico "come era allora" facile da ottenere):
macro FRED, notizie, COT e filtro calendario. Il backtest misura quindi solo la parte tecnica
(struttura + trigger), che nel sistema live viene combinata con gli altri moduli.
"""
import argparse
import copy
import hashlib
import pickle
import sys
import time as clock
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import engine
import data_online
import macro
import ml
import settings
import storico
import technical as ta
from technical import NY

HTF = ("D1", "H4", "H1")
STEP = pd.Timedelta(minutes=15)


# ---------------------------------------------------------------- dati
def load_mt5(symbol, years, cfg):
    import data_mt5 as mt
    from dotenv import load_dotenv
    load_dotenv()
    mt.connect()
    info = mt.symbol_info(symbol)
    cfg["backtest"]["execution_tick"] = info.trade_tick_size
    off = mt.server_offset(cfg["broker_utc_offset_hours"], symbol)
    # a numero di candele, non a date: 3 anni di calendario superano il limite di 100.000 barre del terminale
    n = min(int(years * 365 * (1 if macro.is_bitcoin(symbol) else 5 / 7) * 96), mt.mt5.terminal_info().maxbars - 1)
    rates = mt.mt5.copy_rates_from_pos(mt.broker_name(symbol), mt.mt5.TIMEFRAME_M15, 1, n)  # 1 = solo candele chiuse
    if rates is None or len(rates) == 0:
        raise SystemExit(f"Nessuno storico M15 per {symbol}: {mt.mt5.last_error()}. In MT5 apri un grafico "
                         "M15 del simbolo e scorri indietro, oppure alza 'Max barre nel grafico' nelle opzioni.")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df.time - off, unit="s", utc=True)
    return df, info.point, info.digits


def load_csv(path, default_spread=None):
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df.time, utc=True)
    if "spread" not in df:
        if default_spread is None:
            raise ValueError("CSV senza spread: specifica lo spread in punti")
        df["spread"] = default_spread
    if "tick_volume" not in df:
        df["tick_volume"] = 0
    return df.sort_values("time").reset_index(drop=True)


def resample(m15, tf, utc_day=False):
    """Candele del timeframe superiore costruite dalle M15, con l'ora di CHIUSURA di ciascuna:
    una candela si usa solo dopo la sua chiusura (niente look-ahead)."""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum"}
    if tf == "D1" and not utc_day:  # giorno di trading 17:00-17:00 New York
        g = m15.assign(day=ta.trading_day(m15.time)).groupby("day")
        df = g.agg(time=("time", "first"), **{k: (k, v) for k, v in agg.items()}).reset_index()
        df["close_time"] = [pd.Timestamp(datetime(d.year, d.month, d.day, 17, tzinfo=NY)).tz_convert("UTC")
                            for d in df.day]
        return df.drop(columns="day")
    rule = {"D1": "1D", "H4": "4h", "H1": "1h"}[tf]
    df = m15.resample(rule, on="time", label="left", closed="left").agg(agg).dropna().reset_index()
    df["close_time"] = df.time + pd.Timedelta(rule)
    return df


# ---------------------------------------------------------------- calcolo dei punteggi
def trigger_levels(h1, utc_day):
    """Livelli H1 per tutte le chiusure, come key_levels. Solo periodi precedenti o massimi/minimi progressivi."""
    day = h1.time.dt.date if utc_day else ta.trading_day(h1.time)
    week = pd.to_datetime(day).dt.to_period("W-SUN")
    levels = pd.DataFrame(index=h1.index)
    for key, prefix in ((day, "PD"), (week, "PW")):
        prev = h1.groupby(key).agg(high=("high", "max"), low=("low", "min")).shift()
        levels[prefix + "H"] = key.map(prev.high)
        levels[prefix + "L"] = key.map(prev.low)
    local = h1.time.dt.tz_convert(ta.TOKYO)
    asia = h1[local.dt.hour.between(9, 16)].groupby(local.dt.date)
    levels["asian_high"] = asia.high.cummax()
    levels["asian_low"] = asia.low.cummin()
    levels[["asian_high", "asian_low"]] = levels[["asian_high", "asian_low"]].ffill()
    return levels.to_dict("records")


def cached_features(m15, cfg, sym, folder, rebuild=False):
    # Anche una correzione di una candela interna deve invalidare la cache.
    digest = hashlib.sha256(pd.util.hash_pandas_object(m15, index=False).values.tobytes()).hexdigest()
    key = (2, sym, digest, repr(cfg["technical"]))
    cache = Path(folder) / f"backtest_cache_{sym}.pkl"
    if cache.exists() and not rebuild:
        saved_key, saved = pickle.loads(cache.read_bytes())
        if saved_key == key:
            return saved
    feat = precompute(m15, cfg)
    cache.write_bytes(pickle.dumps((key, feat)))
    return feat


def precompute(m15, cfg, log=print, min_htf=210):
    """Per ogni candela M15 chiusa: punteggi di struttura e trigger come li vedrebbe il sistema live."""
    t = cfg["technical"]
    win = t["bars"]
    utc_day = t.get("utc_day", False)
    htf = {tf: resample(m15, tf, utc_day) for tf in HTF}
    scores = {}
    for tf in HTF:
        df, out = htf[tf], np.full(len(htf[tf]), np.nan)
        for j in range(min_htf, len(df)):  # 210 candele: serve storia per la EMA 200
            out[j] = ta.tf_score(df.iloc[max(0, j - win + 1):j + 1], t)[0]
        scores[tf] = out
        log(f"  {tf}: {np.isfinite(out).sum()} candele valutate")
    h1 = htf["H1"]
    levels_cache = trigger_levels(h1, utc_day)
    close_t = m15.time + STEP
    utc = lambda s: s.dt.tz_convert(None).to_numpy()
    avail = {tf: np.searchsorted(utc(htf[tf].close_time), utc(close_t), side="right") - 1 for tf in HTF}
    w = t["structure_tf_weights"]
    rows, t0 = [], clock.time()
    for i in range(win, len(m15)):
        js = {tf: avail[tf][i] for tf in HTF}
        if min(js.values()) < 0 or any(np.isnan(scores[tf][js[tf]]) for tf in HTF):
            continue
        jh = js["H1"]
        window = m15.iloc[i - win + 1:i + 1]
        trig, why, rev, st = ta.trigger_score(window, levels_cache[jh], t)
        atr_v = float(ta.atr(window, t["atr"]).iloc[-1])
        rows.append(dict(i=i, structure=sum(w[tf] * scores[tf][js[tf]] for tf in HTF) / sum(w.values()),
                         h4=scores["H4"][js["H4"]], trigger=trig, has_trigger=bool(why), reversal=rev, atr=atr_v,
                         swing_lows=st["swing_lows"][-5:], swing_highs=st["swing_highs"][-5:]))
        if len(rows) % 5000 == 0:
            done = (i - win) / (len(m15) - win)
            log(f"  M15: {done:.0%} ({clock.time() - t0:.0f} s)")
    return pd.DataFrame(rows).set_index("i") if rows else pd.DataFrame()


# ---------------------------------------------------------------- simulazione
def simulate(m15, feat, cfg, point, digits, start=None, end=None, model=None):
    """Simula i segnali tra due istanti (UTC). Una posizione alla volta, costi inclusi.
    model: filtro ML (ml.fit); scarta i segnali con probabilita' di guadagno sotto backtest.ml.min_prob."""
    r, bt = cfg["risk"], cfg["backtest"]
    w = cfg["weights"]
    times = m15.time
    close, spread = m15.close.to_numpy(), m15.spread.to_numpy() * point
    opens, high, low = m15.open.to_numpy(), m15.high.to_numpy(), m15.low.to_numpy()
    ask_high, ask_low = high + spread, low + spread
    single = len(r["tp_rr"]) == 1
    if not single:
        path_df = m15[["high", "low"]].assign(spread_price=spread)
    # La candela di indice j è osservabile solo alle time[j] + STEP.
    stop = len(times) if end is None else times.searchsorted(end - STEP, side="right")
    daily, weekly, last_entry = {}, {}, {}
    trades, busy_until, per_day = [], -1, {}
    totals = (w["structure"] * feat.structure + w["trigger"] * feat.trigger) / (w["structure"] + w["trigger"])
    sig_t = times[feat.index] + STEP  # il segnale nasce alla chiusura della candela i
    # prefiltro veloce: candele che possono superare soglia e trigger (poi entry_gate decide davvero)
    cand = ((totals.abs() >= cfg["signal_threshold"]) & feat.has_trigger
            & (np.sign(feat.trigger) == np.sign(totals)) & (feat.atr > 0))
    if start is not None:
        cand &= sig_t >= start
    if end is not None:
        cand &= sig_t < end
    for f in feat[cand].itertuples():
        i = f.Index
        if i + 1 >= stop:
            break
        if i < busy_until:
            continue
        ti = times.iat[i] + STEP
        if times.iat[i + 1] != ti:
            continue
        total = totals[i]
        direction, _ = engine.entry_gate(total, f.trigger, f.has_trigger, f.h4, f.reversal, cfg)
        if not direction or spread[i + 1] > r["max_spread_atr"] * f.atr:
            continue
        if direction in last_entry and (ti - last_entry[direction]).total_seconds() < 60 * r["min_minutes_between_same_direction"]:
            continue
        day = ti.date()
        if r.get("max_signals_per_day") and per_day.get(day, 0) >= r["max_signals_per_day"]:
            continue
        if daily.get(day, 0) <= -r["max_daily_loss_r"] or weekly.get(day.isocalendar()[:2], 0) <= -r["max_weekly_loss_r"]:
            continue
        slip = bt["slippage_atr"] * f.atr
        bid = opens[i + 1]
        ask = bid + spread[i + 1]
        st = {"swing_lows": f.swing_lows, "swing_highs": f.swing_highs}
        trade, _ = engine.build_trade(direction, bid, ask, f.atr, st, r, bt.get("execution_tick", point), digits)
        if not trade:
            continue
        e, sl, tps = trade["entry"], trade["stop_loss"], trade["take_profits"]
        if engine.validate(direction, e, sl, tps, r["min_rr"], 0, spread[i + 1]):
            continue
        fee, cost_r = engine.trading_costs(bt, e, f.atr, spread[i + 1], abs(e - sl), bt.get("fee_bps", 0))
        if cost_r > r["max_cost_r"]:
            continue
        path = slice(i + 1, min(stop, i + 1 + bt["max_hold_bars"]))
        dsign = 1 if direction == "BUY" else -1
        fx = ml.features(total, f.structure, f.trigger, f.h4, f.reversal, f.atr, e, abs(e - sl), ti.hour, dsign)
        if model and ml.predict(model, fx) < bt["ml"]["min_prob"]:
            continue
        if single:
            hi, lo = (high, low) if dsign > 0 else (ask_high, ask_low)
            status, res, k = engine.single_target(dsign > 0, sl, tps[0], r["tp_rr"][0], hi[path], lo[path])
        else:
            sig = {"direction": direction, "entry": e, "stop_loss": sl, "tp1": tps[0], "tp2": tps[-1]}
            status, res, k = engine.evaluate_path(sig, path_df.iloc[path], r["tp_rr"])
        risk = abs(e - sl)
        sign = 1 if direction == "BUY" else -1
        if status in ("active", "tp1_hit"):  # non chiuso entro il tempo massimo: uscita a mercato
            if k < bt["max_hold_bars"]:
                break  # esito ancora ignoto al confine, non imputare una chiusura fittizia
            px = close[i + k] + (0 if sign > 0 else spread[i + k])
            move = sign * (px - e) / risk
            res = move if status == "active" else 0.5 * r["tp_rr"][0] + 0.5 * move
            status = "time_exit"
        # Livelli invariati rispetto al segnale. Slippage d'ingresso sempre pagato.
        cost = fee + slip
        if status in ("stopped", "time_exit"):
            cost += slip
        extra_cost = cost + spread[i + 1]  # stress sui medesimi ingressi, non raddoppiare i gap
        if status == "stopped" and res < 0:
            opening = opens[i + k] + (spread[i + k] if sign < 0 else 0)
            cost += max(0, sign * (sl - opening))  # gap oltre lo stop
        exit_day = (times[i + k] + STEP).date()
        week = exit_day.isocalendar()[:2]
        daily[exit_day] = daily.get(exit_day, 0) + res - cost / risk
        weekly[week] = weekly.get(week, 0) + res - cost / risk
        last_entry[direction] = ti
        trades.append(dict(time=ti, direction=direction, entry=e, stop_loss=sl, tp1=tps[0], tp2=tps[-1],
                           status=status, R=res - cost / risk, stress_R=res - (cost + extra_cost) / risk,
                           exit_time=times[i + k] + STEP, score=total, feat=fx))
        busy_until = i + k
        per_day[day] = per_day.get(day, 0) + 1
    return pd.DataFrame(trades)


def validation_stats(tr):
    """Ricampiona settimane intere per mantenere insieme operazioni vicine nel tempo."""
    s = stats(tr)
    if not s["operazioni"]:
        return s
    weeks = tr.groupby(pd.Grouper(key="time", freq="W-SUN")).R.agg(["sum", "count"])
    weeks = weeks[weeks["count"] > 0]
    s["settimane"] = len(weeks)
    rng = np.random.default_rng(42)
    samples = rng.integers(len(weeks), size=(4000, len(weeks)))
    means = weeks["sum"].to_numpy()[samples].sum(1) / weeks["count"].to_numpy()[samples].sum(1)
    s["expectancy_p025_R"] = round(float(np.quantile(means, .025)), 4)
    return s


def directional_stats(tr):
    results = {}
    for direction in ("BUY", "SELL"):
        sample = tr[tr.direction == direction] if len(tr) else tr
        stats_side = validation_stats(sample)
        if len(sample):
            stats_side["stress_R"] = round(float(sample.stress_R.sum(skipna=False)), 4)
            if "score" in sample:
                stats_side["fiducia"] = bounded_bands(sample)
        results[direction] = stats_side
    return results


def stats(tr, years=None):
    if tr is None or len(tr) == 0:
        return {"operazioni": 0}
    R = tr.R.to_numpy()
    eq = np.cumsum(R)
    years = years or max((tr.time.iloc[-1] - tr.time.iloc[0]).days / 365.25, 1 / 12)
    loss = -R[R < 0].sum()
    return {"operazioni": len(R), "win_rate_%": round((R > 0).mean() * 100, 1),
            "profit_factor": round(R[R > 0].sum() / loss, 2) if loss else float("inf"),
            "expectancy_R": round(R.mean(), 3), "totale_R": round(R.sum(), 1),
            "max_drawdown_R": round((np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max(), 1),
            "sharpe": round(R.mean() / R.std() * np.sqrt(len(R) / years), 2) if R.std() else 0.0}


BANDS = (10, 35, 50)  # |punteggio| minimo di ogni fascia


def confidence(sim):
    """Fiducia mostrata nei segnali: per fascia di punteggio, % di operazioni chiuse in guadagno (vinte) e
    % che servirebbe per andare in pari con le vincite e le perdite medie osservate (pari).
    sim(soglia) restituisce il campione da suddividere. Per i parametri live si usano
    esclusivamente le operazioni fuori campione della variante selezionata."""
    out = []
    for lo, hi in zip(BANDS, (*BANDS[1:], 101)):
        tr = sim(lo)
        R = tr.R[tr.score.abs().between(lo, hi, inclusive="left")] if len(tr) else tr
        if len(R) >= 50:  # con meno operazioni la percentuale e' quasi solo caso
            win, loss = R[R > 0].mean(), -R[R <= 0].mean()
            if not np.isfinite(win + loss) or win + loss <= 0:
                continue
            out.append({"da": lo, "n": len(R), "vinte": round(100 * (R > 0).mean()), "pari": round(100 * loss / (win + loss))})
    return out


def bounded_bands(sample):
    bands = confidence(lambda _: sample)
    for band in bands:
        band["fino_a"] = next((b for b in BANDS if b > band["da"]), 101)
    return bands


def with_params(cfg, p):
    c = copy.deepcopy(cfg)
    c["signal_threshold"] = p["signal_threshold"]
    c["weights"]["trigger"] = p["trigger_weight"]
    return c


def train_model(tr, cfg):
    """Filtro ML allenato sulle operazioni di taratura; None se sono troppo poche per fidarsi."""
    if (not cfg["backtest"]["ml"]["enabled"] or len(tr) < cfg["backtest"]["ml"]["min_trades"]
            or (tr.R > 0).nunique() < 2):
        return None
    return ml.fit(list(tr.feat), (tr.R > 0).astype(int).tolist())


def best_params(m15, feat, cfg, point, digits, start, end):
    bt, best, best_val = cfg["backtest"], None, -np.inf
    for th in bt["grid"]["signal_threshold"]:
        for tw in bt["grid"]["trigger_weight"]:
            p = {"signal_threshold": th, "trigger_weight": tw}
            tr = simulate(m15, feat, with_params(cfg, p), point, digits, start, end)
            if len(tr) >= max(2, bt["min_train_trades"]):
                # Penalizza stime instabili e campioni piccoli. Criterio di ordinamento, non test statistico.
                value = tr.R.mean() - tr.R.std() / np.sqrt(len(tr))
                if value > best_val:
                    best, best_val = p, value
    return best, best_val


def walk_forward(m15, feat, cfg, point, digits, log=print):
    """Taratura su train_months, prova sui test_months successivi, poi si scorre avanti.
    Solo i risultati dei periodi di test (mai visti in taratura) contano come stima realistica.
    Ritorna (operazioni senza filtro ML, operazioni con filtro ML), entrambe fuori campione."""
    bt = cfg["backtest"]
    first = m15.time[feat.index[0]]
    last = m15.time[feat.index[-1]]
    t, out, out_ml = first, [], []
    while True:
        train_end = t + pd.DateOffset(months=bt["train_months"])
        test_end = train_end + pd.DateOffset(months=bt["test_months"])
        if train_end >= last:
            break
        best, best_val = best_params(m15, feat, cfg, point, digits, t, train_end)
        if best is None:
            log(f"  {train_end:%Y-%m-%d}: troppe poche operazioni in taratura, periodo saltato")
        else:
            c = with_params(cfg, best)
            # il modello impara da TUTTO lo storico precedente al test (mai dal test stesso)
            model = train_model(simulate(m15, feat, c, point, digits, None, train_end), cfg)
            tr = simulate(m15, feat, c, point, digits, train_end, test_end)
            tr_ml = simulate(m15, feat, c, point, digits, train_end, test_end, model) if model else pd.DataFrame()
            s, s_ml = stats(tr), stats(tr_ml)
            log(f"  test {train_end:%Y-%m-%d} -> {min(test_end, last):%Y-%m-%d}: soglia {best['signal_threshold']}, "
                f"peso trigger {best['trigger_weight']} | {s['operazioni']} op., {s.get('totale_R', 0):+} R | "
                f"con ML {s_ml['operazioni']} op., {s_ml.get('totale_R', 0):+} R (media penalizzata in taratura {best_val:+.3f} R/op.)")
            out.append(tr)
            out_ml.append(tr_ml)
        t += pd.DateOffset(months=bt["test_months"])
    cat = lambda x: pd.concat(x, ignore_index=True) if x else pd.DataFrame()
    return cat(out), cat(out_ml)


def passes(s, crit):
    return engine.passes_validation(s, crit)


def fmt(s):
    return "  " + "  |  ".join(f"{k} {v}" for k, v in s.items())


def check_history(df, symbol=None):
    if df.empty or df.time.isna().any() or not df.time.is_monotonic_increasing or df.time.duplicated().any():
        raise ValueError("Storico vuoto o con date mancanti, duplicate o fuori ordine")
    if not (df.time == df.time.dt.floor("15min")).all():
        raise ValueError("Date non allineate a M15")
    if (not ta.valid_prices(df) or not np.isfinite(df.spread).all() or (df.spread < 0).any()):
        raise ValueError("Storico con prezzi o spread non validi")
    if symbol and not macro.is_bitcoin(symbol):
        saturdays = int((df.time.dt.day_of_week == 5).sum())
        if saturdays:
            return f"{saturdays} barre di sabato UTC, verifica gli orari di negoziazione del broker"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="XAUUSD")
    ap.add_argument("--years", type=float, default=3)
    ap.add_argument("--csv")
    ap.add_argument("--online", action="store_true", help="storico reale da Twelve Data (serve TWELVEDATA_API_KEY)")
    ap.add_argument("--point", type=float, help="solo con --csv: passo di prezzo del simbolo")
    ap.add_argument("--digits", type=int, help="solo con --csv: decimali del prezzo")
    ap.add_argument("--output-dir", type=Path, help="cartella dei risultati (CSV di default in dati/verifica)")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--rebuild", action="store_true", help="ricalcola i punteggi anche se in cache")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = settings.load(args.config)
    sym = args.symbol.upper()
    if not sym or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for c in sym):
        ap.error("Usa il nome del simbolo senza barre, per esempio BTCUSD")
    bitcoin = macro.is_bitcoin(sym)
    cfg["technical"]["utc_day"] = bitcoin
    bt = cfg["backtest"]
    bt["fee_bps"] = bt["bitcoin_fee_bps"] if bitcoin else 0
    root = args.output_dir or (Path("dati/verifica") if args.csv else Path("."))
    root.mkdir(exist_ok=True, parents=True)
    spread_fixed = None

    print(f"Carico lo storico M15 di {sym}...")
    import data_mt5
    from dotenv import load_dotenv
    load_dotenv()  # FONTE_DATI e le chiavi stanno nel .env
    if args.online and args.csv:
        ap.error("Scegli una sola fonte tra --online e --csv")
    if cfg["technical"]["trigger_tf"] != "M15":
        ap.error("Il backtest richiede trigger_tf M15")
    online = args.online or (not args.csv and data_mt5.online())
    if online:  # senza MT5 (Mac) lo storico arriva online
        m15 = data_online.fetch(sym, args.years)
        point, digits, spread_price = data_online.specs(sym)
        m15["spread"] = round(spread_price / point)  # spread tipico fisso: la fonte non lo fornisce
        source = "Twelve Data (M15, UTC)"
        spread_fixed = spread_price
    elif args.csv:
        point, digits, spread_price = data_online.specs(sym)
        point = args.point if args.point is not None else point
        digits = args.digits if args.digits is not None else digits
        if not np.isfinite(point) or point <= 0 or digits < 0:
            ap.error("Passo o decimali non validi")
        if "spread" not in pd.read_csv(args.csv, nrows=0):
            spread_fixed = spread_price
        m15 = load_csv(args.csv, round(spread_price / point))
        source = f"CSV {args.csv}"
    else:
        m15, point, digits = load_mt5(sym, args.years, cfg)
        source = "MetaTrader 5 (storico del broker)"
    # Il filtro orario è applicato ai dati esterni. MT5 conserva gli orari nativi del broker.
    bad_rows = False
    if args.csv or online:
        m15, removed, missing = storico.clean(m15, sym)
        print(f"  Filtro sessioni: {len(removed)} barre isolate, {len(missing)} intervalli assenti (anche festività)")
        if len(removed):
            removed.to_csv(root / f"backtest_{sym}_scarti.csv", index=False)
            bad_rows = not removed.motivo.isin(["fuori_sessione", "doppione"]).all()
    warning = check_history(m15, sym)
    if bad_rows:
        warning = "barre con prezzi o orari incoerenti, controllare gli scarti"
    if warning:
        print(f"  Solo diagnostica. {warning}")
    if spread_fixed is not None:
        print(f"  Spread simulato fisso in prezzo: {spread_fixed}")
    print(f"  Commissione A/R: {bt['commission_price']} in prezzo + {bt['fee_bps']} punti base")
    print(f"  {len(m15)} candele dal {m15.time.iloc[0]:%Y-%m-%d} al {m15.time.iloc[-1]:%Y-%m-%d}")

    # i punteggi dipendono solo da prezzi e parametri tecnici: si calcolano una volta e si salvano
    feat = cached_features(m15, cfg, sym, root, args.rebuild)
    if feat.empty:
        raise SystemExit("Storico troppo corto: servono almeno ~210 giorni di trading per la EMA 200 su D1.")

    print("\n1) Parametri attuali di config.yaml su tutto il periodo:")
    full = simulate(m15, feat, cfg, point, digits)
    print(fmt(stats(full)))
    print("\n2) Walk-forward (taratura su un periodo, prova sul successivo):")
    oos, oos_ml = walk_forward(m15, feat, cfg, point, digits)
    s, s_ml = validation_stats(oos), validation_stats(oos_ml)
    print("\nRisultato fuori campione (la stima da guardare):")
    print(fmt(s))
    print("Con il filtro di machine learning:")
    print(fmt(s_ml))
    crit = cfg["backtest"]["success"]
    ml_better = (passes(s_ml, crit) and s["operazioni"] > 0
                 and s_ml["expectancy_R"] > s["expectancy_R"] and s_ml["profit_factor"] > s["profit_factor"])
    final = s_ml if ml_better else s
    ok = passes(final, crit)
    print(f"\nCriteri di successo (config.yaml -> backtest.success): {'SUPERATI' if ok else 'NON superati'}"
          f" (servono >= {crit['min_trades']} operazioni, profit factor >= {crit['min_profit_factor']}, "
          f"drawdown <= {crit['max_drawdown_r']} R, almeno {crit['min_weeks']} settimane e percentile 2,5 positivo)")

    # parametri per il sistema live: taratura sul periodo piu' recente, filtro ML solo se ha migliorato il test
    end = m15.time.iloc[-1] + STEP
    best, _ = best_params(m15, feat, cfg, point, digits, end - pd.DateOffset(months=cfg["backtest"]["train_months"]), end)
    model = train_model(simulate(m15, feat, with_params(cfg, best), point, digits), cfg) if best and ml_better else None
    ok = bool(ok and best and (not ml_better or model) and not warning and not args.csv)
    bands = bounded_bands(oos_ml if ml_better else oos)
    sides = directional_stats(oos_ml if ml_better else oos)
    for direction, side in sides.items():
        print(f"  {direction} fuori campione: {fmt(side)}")
    ok = ok and any(engine.side_passes(side, crit) for side in sides.values())
    out_params = {"simbolo": sym, "creato_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "metodo": engine.METHOD, "ultima_chiusura": end.isoformat(), "spread_fisso": spread_fixed,
                  "configurazione": engine.strategy_settings(cfg),
                  "fonte_dati": source, "periodo": f"{m15.time.iloc[0]:%Y-%m-%d} - {m15.time.iloc[-1]:%Y-%m-%d}",
                  "fuori_campione": s, "fuori_campione_con_ml": s_ml, "avviso_storico": warning,
                  "criteri_superati": bool(passes(final, crit)), "attivo": ok,
                  "direzioni": sides, "fiducia": bands, **(best or {}), "ml": model}
    ppath = root / "parametri" / f"{sym}.json"
    ml.save(ppath, out_params)
    print(f"Risultati salvati in {ppath} "
          f"({'validati' if ok else 'NON attivi, solo analisi'})")
    out = root / f"backtest_{sym}.csv"
    pd.concat([full.assign(serie="config"), oos.assign(serie="walk_forward"), oos_ml.assign(serie="walk_forward_ml")]
              ).drop(columns="feat", errors="ignore").to_csv(out, index=False)
    print(f"Operazioni salvate in {out}")
    print("Nota: solo analisi tecnica (macro, notizie, COT e calendario non hanno storico). "
          "Slippage e commissioni da config.yaml.")


if __name__ == "__main__":
    main()
