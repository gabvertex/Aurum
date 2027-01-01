"""Secondo esperimento indipendente su più giorni. Nessuna modifica ai parametri operativi."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import data_online
import ricerca as lab
import settings
import technical as ta

OUT = lab.OUT / "swing"
DAY = pd.Timedelta(days=1)


def daily(symbol, local=False):
    if symbol == "BTCUSD":
        bars = lab.hourly(symbol)
        key = bars.time.dt.floor("D")
        step = lab.HOUR
    else:
        prefix = "" if local else "archivio_"
        bars = pd.read_csv(f"dati/puliti/{prefix}{symbol}_M15.csv", parse_dates=["time"])
        key = ta.trading_day(bars.time)
        step = pd.Timedelta(minutes=15)
    return bars.groupby(key).agg(time=("time", "first"), last=("time", "last"), open=("open", "first"),
                                 high=("high", "max"), low=("low", "min"), close=("close", "last"),
                                 bars=("close", "size")).reset_index(drop=True).assign(
                                     end=lambda df: df["last"] + step)


def signals(d, btc):
    c = d.close.shift()
    rsi = ta.rsi(c, 3)
    for period in (10, 30, 90, 180):
        slow, fast = ta.ema(c, period), ta.ema(c, max(3, period // 4))
        trend = np.sign(fast - slow)
        up = c > d.high.shift(2).rolling(period).max()
        down = c < d.low.shift(2).rolling(period).min()
        channel = up.astype(int) - down.astype(int)
        momentum = np.sign(c.diff(period))
        # Indici adimensionali, costruiti solo con le chiusure precedenti.
        directions = {"trend": trend, "momentum": momentum, "canale": channel,
                      "inversione": -channel, "ritracciamento": np.where(trend * c.diff(2) < 0, trend, 0),
                      "rsi_breve": np.where((trend > 0) & (rsi < 25), 1, np.where((trend < 0) & (rsi > 75), -1, 0)),
                      "consenso": np.where(trend == momentum, trend, 0)}
        for kind, direction in directions.items():
            side = np.nan_to_num(np.asarray(direction, float))
            if btc:
                side = np.maximum(0, side)
            for days in (3, 10):
                yield f"{kind}_{period}_{days}g", side, days


def inputs(d, symbol, cfg):
    btc = symbol == "BTCUSD"
    bt = cfg["backtest"]
    a = ta.atr(d, 14).shift().to_numpy()
    costs = (data_online.specs(symbol)[2] + bt["commission_price"] + .025 * a
             + (bt["bitcoin_fee_bps"] / 10000 if btc else 0) * d.open.to_numpy())
    return list(d.itertuples(index=False)), a, costs, btc, cfg["risk"]


def simulate(x, rule, start, end):
    bars, atr, costs, btc, risk = x
    name, direction, duration = rule
    weekly, out, free = {}, [], 200
    for i in np.flatnonzero(direction):
        if i < free:
            continue
        b = bars[i]
        if b.time < start or bars[i-1].bars < (24 if btc else 80):
            continue
        # Margine di calendario per non selezionare solo le chiusure rapide al confine.
        if b.time + DAY * (duration * 2 + 3) > end:
            break
        if weekly.get(b.time.date().isocalendar()[:2], 0) <= -risk["max_weekly_loss_r"]:
            continue
        entry, s, dist = b.open, int(direction[i]), atr[i] * 1.5
        if not np.isfinite(dist) or dist <= 0 or costs[i] > risk["max_cost_r"] * dist:
            continue
        stop, target = entry - s * dist, entry + s * 2 * dist
        status = None
        for j in range(i, min(i + duration, len(bars))):
            bar = bars[j]
            if bar.end > end:
                break
            gap = s * (bar.open - entry) / dist
            if gap >= 2:
                gross, status = 2., "target"
                break
            if bar.low <= stop if s > 0 else bar.high >= stop:
                gross, status = min(-1., gap), "stop"
                break
            if bar.high >= target if s > 0 else bar.low <= target:
                gross, status = 2., "target"
                break
            if j == i + duration - 1:
                gross, status = s * (bar.close - entry) / dist, "tempo"
        if status is None:
            break
        # Scenario prudenziale di finanziamento, 5% annuo su ambo i versi. BTC solo spot.
        carry = 0 if btc else entry * .05 * ((bar.end - b.time) / DAY) / 365
        cost = (costs[i] + carry) / dist
        net = gross - cost
        week = bar.end.date().isocalendar()[:2]
        weekly[week] = weekly.get(week, 0) + net
        out.append(dict(regola=name, time=b.time, exit_time=bar.end, direzione=s, entrata=entry, stop=stop,
                        target=target, esito=status, lordo=gross, costi=cost, R=net, stress=net-cost))
        free = j + 1
    return pd.DataFrame(out)


def select(d, symbol, cfg):
    d = d[d.end < lab.CUT].reset_index(drop=True)
    x = inputs(d, symbol, cfg)
    split = pd.Timestamp("2019-01-01" if x[3] else "2018-01-01", tz="UTC")
    rows = []
    for r in signals(d, x[3]):
        tr = simulate(x, r, d.time.iloc[0], split)
        val = simulate(x, r, split, lab.CUT)
        rows.append(dict(regola=r[0], sviluppo=len(tr), sviluppo_R=round(float(tr.R.sum()), 2) if len(tr) else 0.,
                         punteggio=min(lab.score(tr), lab.score(val)), **lab.summary(val)))
    return pd.DataFrame(rows).sort_values(["punteggio", "regola"], ascending=[False, True])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args()
    cfg = settings.load()
    OUT.mkdir(exist_ok=True, parents=True)
    lock = OUT / "selezione.json"
    digest = hashlib.sha256(Path(__file__).read_bytes() + Path(lab.__file__).read_bytes()
                            + json.dumps(cfg, sort_keys=True).encode()).hexdigest()
    if not args.verifica:
        if lock.exists():
            raise FileExistsError("Selezione già bloccata")
        chosen = {}
        for symbol in lab.SYMBOLS:
            table = select(daily(symbol), symbol, cfg)
            table.to_csv(OUT / f"{symbol}_sviluppo.csv", index=False)
            first = table.iloc[0]
            chosen[symbol] = {"regola": first.regola, "candidati": len(table), "ammesso": bool(first.punteggio > 0)}
            print(symbol, table.head(2).to_string(index=False), flush=True)
        with lock.open("x", encoding="utf-8") as f:
            json.dump(dict(impronta=digest, scelte=chosen), f, indent=2)
        return
    frozen = json.loads(lock.read_text(encoding="utf-8"))
    if frozen["impronta"] != digest:
        raise ValueError("Configurazione o codice modificati dopo la scelta")
    results = {}
    for symbol, choice in frozen["scelte"].items():
        results[symbol] = dict(choice)
        for stage, start, end in (("test", lab.CUT, lab.TEST_END), ("replica", lab.REPLAY, lab.END),
                                  ("locale", lab.REPLAY, lab.END)):
            if stage == "locale" and symbol == "BTCUSD":
                continue
            d = daily(symbol, local=stage == "locale")
            x = inputs(d, symbol, cfg)
            rule = next(r for r in signals(d, x[3]) if r[0] == choice["regola"])
            tr = simulate(x, rule, start, end)
            results[symbol][stage] = lab.verify(tr, cfg)
            tr.to_csv(OUT / f"{symbol}_{stage}.csv", index=False)
        results[symbol]["idonea"] = choice["ammesso"] and all(
            results[symbol][k]["superata"] for k in ("test", "replica", "locale") if k in results[symbol])
        print(symbol, results[symbol], flush=True)
    (OUT / "risultati.json").write_text(json.dumps(results, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
