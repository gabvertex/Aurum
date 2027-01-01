"""Ricerca H1 riproducibile, separata dai segnali live. Prima selezione, poi verifica bloccata."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest
import data_online
import engine
import settings
import storico
import technical as ta

SYMBOLS = ("XAUUSD", "EURUSD", "BTCUSD")
CUT = pd.Timestamp("2021-01-01", tz="UTC")
TEST_END = pd.Timestamp("2023-12-01", tz="UTC")
REPLAY = pd.Timestamp("2024-01-01", tz="UTC")
END = pd.Timestamp("2026-11-30", tz="UTC")
HOUR = pd.Timedelta(hours=1)
OUT = Path("dati/ricerca")


def hourly(symbol, local=False):
    root = Path("dati/puliti")
    btc = symbol == "BTCUSD"
    prefix = "" if local or btc else "archivio_"
    bars = pd.read_csv(root / f"{prefix}{symbol}_M15.csv", parse_dates=["time"])
    h = storico.aggregate(bars, 60, 15)
    if btc:
        old = pd.read_csv("dati/Bitstamp_BTCUSD_H1_2014_2023.csv", parse_dates=["time"])
        h = pd.concat([old[old.time < h.time.min()], h], ignore_index=True)
    if h.time.duplicated().any() or not h.time.is_monotonic_increasing or not ta.valid_prices(h):
        raise ValueError(f"{symbol}: sequenza H1 non valida")
    return h


def rules(h, symbol):
    """Direzioni note prima dell'apertura di ciascuna ora. Nessun prezzo futuro negli indicatori."""
    btc = symbol == "BTCUSD"
    hour = h.time.dt.hour if btc else h.time.dt.tz_convert(ta.NY).dt.hour
    c = h.close.shift()
    trend = np.sign(ta.ema(c, 24) - ta.ema(c, 120))
    move = np.sign(c.diff(6))
    rsi = ta.rsi(c)
    z = (c - c.rolling(24).mean()) / c.rolling(24).std().replace(0, np.nan)
    reversion = np.where(z.abs() > 1, -np.sign(z), 0)
    pullback = np.where(trend * move < 0, trend, 0)
    breakout = np.where(c > h.high.shift(2).rolling(20).max(), 1,
                        np.where(c < h.low.shift(2).rolling(20).min(), -1, 0))
    oscillator = np.where(rsi < 35, 1, np.where(rsi > 65, -1, 0))
    signals = {"long": 1, "short": -1, "trend": trend, "momentum": move,
               "ritracciamento": pullback, "ritorno_media": reversion, "rsi": oscillator,
               "rottura": breakout, "trend_long": (trend > 0).astype(int)}
    windows = [(0, 8), (8, 8), (16, 8), (0, 24)] if btc else [
        (20, 7), (20, 12), (0, 8), (3, 5), (8, 8), (12, 4)]
    for start, duration in windows:
        for name, direction in signals.items():
            if btc and name in ("short", "trend_long"):
                continue
            d = np.where(hour == start, direction, 0)
            yield f"{name}_{start:02d}_{duration}h", np.maximum(d, 0) if btc else d, duration, 3
    if btc:
        # Posizione spot senza vendita allo scoperto, orizzonte di più giorni.
        for days in (5, 20, 60):
            high = h.high.shift(2).rolling(24 * days).max()
            avg = ta.ema(c, 24 * days)
            for name, signal in (("canale", c > high), ("ripresa", (c > avg) & (c.shift() <= avg.shift())),
                                 ("forza", (c > avg) & (hour == 0)), ("calo", (c > avg) & (rsi < 40))):
                yield f"{name}_{days}g", signal.to_numpy(dtype=int), 168, 8


def features(h, symbol, cfg):
    a = ta.atr(h, 24).shift().to_numpy()
    values = {k: h[k].to_numpy() for k in storico.OHLC}
    bt = cfg["backtest"]
    spread = data_online.specs(symbol)[2]
    fees = bt["commission_price"] + values["open"] * (bt["bitcoin_fee_bps"] / 10000 if symbol == "BTCUSD" else 0)
    # Stima dello slittamento su unità di tempo oraria, pagata su entrambi i lati.
    costs = spread + fees + 2 * a * bt["slippage_atr"]
    ts = h.time.to_list()
    contiguous = h.time.diff().eq(HOUR).to_numpy()
    return values, a, costs, ts, contiguous


def simulate(inputs, rule, start, end, risk):
    """OHLC di riferimento. Deduce un intero spread A/R, senza modificarlo a posteriori.
    Lo stress raddoppia i costi sugli stessi ingressi. I buchi sono conteggiati e penalizzati."""
    v, atr, costs, times, continuous = inputs
    name, directions, horizon, width = rule
    out, next_free = [], 0
    daily, weekly = {}, {}
    last = -1
    for i in np.flatnonzero(np.isfinite(directions) & (directions != 0)):
        if i < max(240, next_free) or not continuous[i]:
            continue
        t = times[i]
        if t < start:
            continue
        if t + horizon * HOUR > end:
            break
        dist = width * atr[i]
        if not np.isfinite(dist) or dist <= 0 or costs[i] > risk["max_cost_r"] * dist:
            continue
        date, week = t.date(), t.date().isocalendar()[:2]
        if daily.get(date, 0) <= -risk["max_daily_loss_r"] or weekly.get(week, 0) <= -risk["max_weekly_loss_r"]:
            continue
        if last >= 0 and directions[last] == directions[i] and (t - times[last]).total_seconds() < risk["min_minutes_between_same_direction"] * 60:
            continue
        s = int(directions[i])
        entry = v["open"][i]
        stop, target = entry - s * dist, entry + s * 2 * dist
        gross, status = None, None
        for j in range(i, min(i + horizon, len(times))):
            if times[j] + HOUR > end:
                break
            opening = s * (v["open"][j] - entry) / dist
            if j > i and not continuous[j]:
                gross, status = min(-1., opening), "interruzione"
                break
            if (v["low"][j] <= stop if s > 0 else v["high"][j] >= stop):
                gross, status = min(-1., opening), "stop"
                break
            if (v["high"][j] >= target if s > 0 else v["low"][j] <= target):
                gross, status = 2., "target"
                break
            if j == i + horizon - 1:
                gross, status = s * (v["close"][j] - entry) / dist, "tempo"
        if gross is None:
            break
        last, next_free = i, j + 1
        exit_time = times[j] + HOUR
        cost = costs[i] / dist
        net = gross - cost
        d = exit_time.date()
        w = d.isocalendar()[:2]
        daily[d] = daily.get(d, 0) + net
        weekly[w] = weekly.get(w, 0) + net
        out.append((name, t, exit_time, s, entry, stop, target, status, gross, cost, net, net - cost))
    return pd.DataFrame(out, columns="regola time exit_time direzione entrata stop target esito lordo costi R stress".split())


def summary(tr):
    if tr.empty:
        return {"operazioni": 0}
    s = backtest.stats(tr)
    s.update(stress_R=round(float(tr.stress.sum()), 2), interruzioni=int((tr.esito == "interruzione").sum()),
             anni_positivi=int((tr.groupby(tr.time.dt.year).R.sum() > 0).sum()))
    return s


def score(tr):
    if len(tr) < 50:
        return -np.inf
    # Un errore standard settimanale di penalità, con costi maggiorati del 50%.
    w = tr.assign(net=(tr.R + tr.stress) / 2).resample("W-SUN", on="time").net.sum()
    return float(w.mean() - w.std() / np.sqrt(len(w)))


def select(h, symbol, cfg):
    h = h[h.time < CUT].reset_index(drop=True)
    x = features(h, symbol, cfg)
    rows = []
    split = pd.Timestamp("2019-01-01" if symbol == "BTCUSD" else "2018-01-01", tz="UTC")
    for rule in rules(h, symbol):
        train = simulate(x, rule, h.time.iloc[0], split, cfg["risk"])
        val = simulate(x, rule, split, CUT, cfg["risk"])
        rows.append(dict(regola=rule[0], sviluppo=len(train), sviluppo_R=round(float(train.R.sum()), 2),
                         punteggio=min(score(train), score(val)), **summary(val)))
    return pd.DataFrame(rows).sort_values(["punteggio", "regola"], ascending=[False, True])


def verify(tr, cfg):
    s = summary(tr)
    if not len(tr):
        return {**s, "superata": False}
    s.update(backtest.validation_stats(tr))
    # Limite inferiore con correzione per i tre finalisti. Blocchi consecutivi di quattro settimane.
    block = tr.groupby(pd.Grouper(key="time", freq="4W-SUN")).R.agg(["sum", "count"])
    draws = np.random.default_rng(2026).integers(len(block), size=(20000, len(block)))
    total = block["sum"].to_numpy()[draws].sum(1)
    count = block["count"].to_numpy()[draws].sum(1)
    lower = np.quantile(total[count > 0] / count[count > 0], .025 / len(SYMBOLS))
    s["limite_corretto_R"] = round(float(lower), 4)
    s["superata"] = bool(engine.passes_validation(s, cfg["backtest"]["success"])
                         and lower > 0 and s["stress_R"] > 0 and s["anni_positivi"] >= 2)
    return s


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args()
    cfg = settings.load()
    OUT.mkdir(parents=True, exist_ok=True)
    lock = OUT / "selezione.json"
    digest = hashlib.sha256(Path(__file__).read_bytes() + json.dumps(cfg, sort_keys=True).encode()).hexdigest()
    if not args.verifica:
        if lock.exists():
            raise FileExistsError("Selezione già bloccata. Usa --verifica per ripetere il test.")
        chosen = {}
        for symbol in SYMBOLS:
            table = select(hourly(symbol), symbol, cfg)
            table.to_csv(OUT / f"{symbol}_sviluppo.csv", index=False)
            first = table.iloc[0]
            chosen[symbol] = {"regola": first.regola, "candidati": len(table),
                              "ammesso": bool(first.punteggio > 0)}
            print(symbol, table.head(4).to_string(index=False), flush=True)
        with lock.open("x", encoding="utf-8") as f:
            json.dump(dict(impronta=digest, scelte=chosen), f, indent=2)
        return
    frozen = json.loads(lock.read_text(encoding="utf-8"))
    if digest != frozen["impronta"]:
        raise ValueError("Configurazione o codice modificati dopo la scelta")
    results = {}
    for symbol, choice in frozen["scelte"].items():
        results[symbol] = dict(choice)
        for stage, start, end in (("test", CUT, TEST_END), ("replica", REPLAY, END), ("locale", REPLAY, END)):
            if stage == "locale" and symbol == "BTCUSD":
                continue
            h = hourly(symbol, local=stage == "locale")
            rule = next(r for r in rules(h, symbol) if r[0] == choice["regola"])
            tr = simulate(features(h, symbol, cfg), rule, start, end, cfg["risk"])
            results[symbol][stage] = verify(tr, cfg)
            tr.to_csv(OUT / f"{symbol}_{stage}.csv", index=False)
        results[symbol]["idonea"] = choice["ammesso"] and all(
            results[symbol][k]["superata"] for k in ("test", "replica", "locale") if k in results[symbol])
        print(symbol, results[symbol], flush=True)
    (OUT / "risultati.json").write_text(json.dumps(results, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
