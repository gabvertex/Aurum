"""Ricerca isolata per Aurum 1.0.2. Non genera parametri operativi."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import archivio_102 as archive
import backtest
import data_online
import ricerca as lab
import storico
import technical as ta

ROOT = Path("risultati")
LOCK = ROOT / "selezione_102.json"
OUT = Path("dati/controllo_102/trades")
SYMBOLS = (*archive.SOURCES, "BTCUSD")
HOUR = pd.Timedelta(hours=1)
UTC = lambda day: pd.Timestamp(day, tz="UTC")
DEV = ((UTC("2015-01-01"), UTC("2018-01-01")), (UTC("2018-01-01"), UTC("2021-01-01")))
WINDOWS = {"storico": (UTC("2021-01-01"), UTC("2023-12-01")),
           "replica": (UTC("2024-01-01"), UTC("2026-11-30")),
           "precedente": (UTC("2007-01-01"), UTC("2010-01-01")),
           "recente": (UTC("2026-12-10"), UTC("2027-01-01"))}
COLUMNS = ["time", "exit_time", "side", "R", "stress", "reason"]


def period(label, symbol):
    if symbol == "BTCUSD":
        if label == "precedente":
            return UTC("2012-01-01"), UTC("2013-12-01")
        if label == "recente":
            return UTC("2026-12-27"), UTC("2027-01-01")
    return WINDOWS[label]


def fingerprint():
    names = [Path(m.__file__) for m in (archive, lab, storico, ta, data_online, backtest)]
    names += [Path(__file__), Path("config.yaml")]
    h = hashlib.sha256()
    for path in names:
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def check(h):
    if (h.empty or h.time.duplicated().any() or not h.time.is_monotonic_increasing
            or not h.time.eq(h.time.dt.floor("h")).all() or not ta.valid_prices(h)):
        raise ValueError("Griglia oraria non valida")
    return h.reset_index(drop=True)


def controls(symbol):
    files = [p for p, _ in archive.files(symbol)]
    if symbol == "BTCUSD":
        frames = []
        for path in files:
            frame = pd.DataFrame(json.loads(path.read_bytes())["data"]["ohlc"])
            if frame.empty:
                continue
            frame["time"] = pd.to_datetime(frame.timestamp.astype("int64"), unit="s", utc=True)
            frames.append(frame)
        df = pd.concat(frames, ignore_index=True)
    else:
        import duckdb
        df = duckdb.read_parquet([str(p) for p in files]).df()
        df["time"] = pd.to_datetime(df.time, unit="s", utc=True)
        df = df[storico.session(df.time, symbol) & storico.session(df.time + pd.Timedelta(minutes=45), symbol)]
    df = df[["time", *storico.OHLC]].sort_values("time").drop_duplicates()
    df[storico.OHLC] = df[storico.OHLC].astype(float)
    return check(df)


def expenses(symbol, price, atr, params):
    # BTC storico a prezzi molto inferiori a oggi: ipotesi proporzionale esplicita.
    btc = symbol == "BTCUSD"
    spread = .0004 * price if btc else data_online.specs(symbol)[2]
    fee = params["commission_price"] + (price * params["bitcoin_fee_bps"] / 10000 if btc else 0)
    return spread + fee + 2 * atr * params["slippage_atr"]


def ridge(features, target, time, expiry, days):
    """Ricalibrazione all'inizio di ciascun mese utilizzando solo esiti già disponibili."""
    forecast = np.full(len(time), np.nan)
    months = time.year * 12 + time.month
    for month in months.unique():
        test = np.flatnonzero(months == month)
        start = time[test[0]]
        train = (expiry < start) & (time >= start - pd.Timedelta(days=days)) & np.isfinite(target)
        if train.sum() < 150:
            continue
        x, y = features[train], np.clip(target[train], -1.5, 2)
        penalty = len(x) * .15 * np.eye(x.shape[1])
        weights = np.linalg.solve(x.T @ x + penalty, x.T @ y)
        forecast[test] = features[test] @ weights
    return forecast


def intraday(h, symbol, cfg):
    """Tre sessioni UTC non sovrapposte, fino a sei ore, stop 3 ATR, target 2 R."""
    c = h.close
    a = ta.atr(h, 24)
    signals = [c.diff(n) / (a * np.sqrt(n)) for n in (1, 6, 24, 120)]
    signals += [(c - h.low.rolling(n).min()) / (h.high.rolling(n).max() - h.low.rolling(n).min()).replace(0, np.nan) * 2 - 1
                for n in (6, 24, 120)]
    signals += [a / a.rolling(120).mean() - 1, (ta.rsi(c, 6) - 50) / 25]
    design = pd.concat(signals, axis=1).shift().clip(-3, 3).to_numpy()
    idx = np.flatnonzero(h.time.dt.hour.isin([1, 7, 13]) & h.time.diff().eq(HOUR)
                         & np.isfinite(design).all(axis=1) & (h.index >= 200))
    times = pd.DatetimeIndex(h.time.iloc[idx])
    session = np.column_stack([times.hour == t for t in (1, 7, 13)]).astype(float)
    weekday = np.column_stack([times.dayofweek == t for t in range(7)]).astype(float)
    x = design[idx]
    styles = {"sessione": np.column_stack([session, weekday, x[:, :3]]),
              "regime": np.column_stack([session, x, x[:, :4] * x[:, 7:8],
                          *(x[:, :3] * session[:, j:j+1] for j in range(3))])}
    width = a.shift().to_numpy()[idx] * 3
    costs = expenses(symbol, h.open.to_numpy()[idx], width / 3, cfg["backtest"]) / width
    data = h[storico.OHLC].to_numpy()
    continuous = h.time.diff().eq(HOUR).to_numpy()
    clock = h.time.tolist()
    outcomes = {}
    expiry = times + 6 * HOUR
    for side in ([1] if symbol == "BTCUSD" else [1, -1]):
        gross = np.full(len(idx), np.nan)
        reasons = np.full(len(idx), "", dtype=object)
        exits = list(expiry)
        for k, i in enumerate(idx):
            if width[k] <= 0 or costs[k] > cfg["risk"]["max_cost_r"]:
                continue
            entry = data[i, 0]
            for j in range(i, min(i + 6, len(h))):
                o, high, low, close = data[j]
                gap = side * (o - entry) / width[k]
                if j > i and not continuous[j]:
                    gross[k], reasons[k] = min(-1., gap), "interruzione"
                elif (low <= entry - width[k] if side > 0 else high >= entry + width[k]):
                    gross[k], reasons[k] = min(-1., gap), "stop"
                elif (high >= entry + 2 * width[k] if side > 0 else low <= entry - 2 * width[k]):
                    gross[k], reasons[k] = 2., "target"
                elif j == i + 5:
                    gross[k], reasons[k] = side * (close - entry) / width[k], "tempo"
                else:
                    continue
                exits[k] = clock[j] + HOUR
                break
        outcomes[side] = (gross - costs, pd.DatetimeIndex(exits), reasons)

    # Nessun esito, neppure uno stop precoce, entra nel training prima della fine della finestra.
    for style, matrix in styles.items():
        for days in (180, 730):
            expected = {}
            for side, (net, exits, _) in outcomes.items():
                known = pd.DatetimeIndex([max(t, e) for t, e in zip(expiry, exits)])
                expected[side] = ridge(matrix, net, times, known, days)
            best = np.where(expected[1] >= expected.get(-1, -np.inf), 1, -1)
            for hurdle in (.025, .10, .20):
                records = []
                for side, (net, exits, reasons) in outcomes.items():
                    mask = (best == side) & (expected[side] >= hurdle) & np.isfinite(net)
                    for k in np.flatnonzero(mask):
                        records.append((times[k], exits[k], side, net[k], net[k] - costs[k], reasons[k]))
                tr = pd.DataFrame(records, columns=COLUMNS).sort_values("time").reset_index(drop=True)
                yield f"{style}_{days}_{int(1000*hurdle)}", tr


def daily(h, symbol):
    key = h.time.dt.floor("D") if symbol == "BTCUSD" else ta.trading_day(h.time)
    d = h.groupby(key).agg(time=("time","first"), last=("time","last"), open=("open","first"),
                           high=("high","max"), low=("low","min"), close=("close","last"),
                           bars=("close","size")).reset_index(drop=True)
    d["end"] = d["last"] + HOUR
    return d


def trailing(h, symbol, cfg, start, end):
    d = daily(h, symbol)
    a = ta.atr(d, 14).shift()
    prior = d.close.shift()
    btc = symbol == "BTCUSD"
    bars = list(d.itertuples(index=False))
    costs = expenses(symbol, d.open, a * .25, cfg["backtest"]).to_numpy()
    for look in (20, 60, 120):
        move = prior.diff(look)
        efficiency = move / prior.diff().abs().rolling(look).sum().replace(0, np.nan)
        high = d.high.shift(2).rolling(look).max()
        low = d.low.shift(2).rolling(look).min()
        variants = {"forza": efficiency.where(efficiency.abs() > .25, 0),
                    "canale": (prior > high).astype(int) - (prior < low).astype(int),
                    "ripresa": np.sign(move).where((move * prior.diff(3) < 0) & (move * prior.diff() > 0), 0)}
        for style, direction in variants.items():
            for width in (1.5, 3.):
                side = np.sign(np.nan_to_num(direction)).astype(int)
                out, free = [], look + 2
                for i in np.flatnonzero(side):
                    b, s = bars[i], side[i]
                    if i < free or b.time < start or (s < 0 and btc) or bars[i-1].bars < 18:
                        continue
                    if b.time + pd.Timedelta(days=46) > end:
                        break
                    risk = width * a.iat[i]
                    if not np.isfinite(risk) or risk <= 0 or costs[i] > cfg["risk"]["max_cost_r"] * risk:
                        continue
                    level, why = -risk, None
                    for j in range(i, min(i+30, len(d))):
                        bar = bars[j]
                        if bar.end > end:
                            break
                        opening = s * (bar.open - b.open)
                        worst = s * ((bar.low if s > 0 else bar.high) - b.open)
                        if worst <= level:
                            gross, why = min(level, opening), "stop"
                        elif j == i+29 or bar.bars < 12:
                            gross, why = s * (bar.close - b.open), "tempo"
                        else:
                            # Lo stop si aggiorna solo dalla barra seguente.
                            level = max(level, s * (bar.close - b.open) - width * a.iat[j+1]) if j+1 < len(d) else level
                            continue
                        break
                    if why is None:
                        break
                    funding = 0 if btc else .05 * b.open * (bar.end - b.time).total_seconds() / (365 * 86400)
                    fee = (costs[i] + funding) / risk
                    out.append((b.time, bar.end, s, gross / risk - fee, gross / risk - 2 * fee, why))
                    free = j + 1
                yield f"mobile_{style}_{look}_{width:g}", pd.DataFrame(out, columns=COLUMNS)


def experiments(h, symbol, cfg, windows):
    # Le finestre lunghe partono senza posizioni e non oltrepassano i confini.
    short = dict(intraday(h, symbol, cfg))
    for start, end in windows:
        subset = h[h.time < end].reset_index(drop=True)
        table = dict(trailing(subset, symbol, cfg, start, end))
        for name, tr in short.items():
            table[name] = (tr[(tr.time >= start) & (tr.time <= end - 6 * HOUR)
                              & (tr.exit_time <= end)].copy() if len(tr) else tr)
        yield table


def rank(tr):
    if len(tr) < 50:
        return -1e6
    weekly = tr.assign(net=(tr.R + tr.stress) / 2).resample("W-SUN", on="time").net.sum()
    if len(weekly) < 12:
        return -1e6
    return float(weekly.mean() - weekly.std() / np.sqrt(len(weekly)))


def bound(tr):
    if not len(tr):
        return None
    blocks = tr.groupby(pd.Grouper(key="time", freq="4W-SUN")).R.agg(["sum", "count"])
    ids = np.random.default_rng(102).integers(len(blocks), size=(50000, len(blocks)))
    n = blocks["count"].to_numpy()[ids].sum(1)
    totals = blocks["sum"].to_numpy()[ids].sum(1)
    return float(np.quantile(totals[n > 0] / n[n > 0], .025 / len(SYMBOLS)))


def result(tr):
    if tr.empty:
        return dict(n=0, supera=False)
    if not np.isfinite(tr[["R","stress"]]).all().all() or (tr.stress > tr.R).any():
        raise ValueError("Risultati non validi")
    if (tr.time.iloc[1:].to_numpy() < tr.exit_time.iloc[:-1].to_numpy()).any():
        raise ValueError("Operazioni sovrapposte")
    r = tr.R.to_numpy()
    loss = -r[r < 0].sum()
    pf = float(r[r > 0].sum() / loss) if loss else 0.
    eq = np.r_[0, r.cumsum()]
    dd = float((np.maximum.accumulate(eq) - eq).max())
    lower = bound(tr)
    years = int((tr.groupby(tr.time.dt.year).R.sum() > 0).sum())
    weeks = tr.time.dt.strftime("%G-%V").nunique()
    ok = len(tr) >= 50 and weeks >= 12 and lower > 0 and pf >= 1.30 and dd <= 15 and years >= 2 and tr.stress.sum() > 0
    return dict(n=len(tr), R=round(float(r.sum()), 3), stress=round(float(tr.stress.sum()), 3),
                pf=round(pf, 3) if loss else None, dd=round(dd, 3), limite=round(lower, 5),
                settimane=int(weeks), anni_positivi=years, lacune=int((tr.reason == "interruzione").sum()),
                supera=bool(ok))


def development(symbol):
    return check(lab.hourly(symbol))


def data_hash(h):
    rows = pd.util.hash_pandas_object(h[["time", *storico.OHLC]], index=False)
    return hashlib.sha256(rows.to_numpy().tobytes()).hexdigest()


def select(cfg):
    if LOCK.exists():
        raise FileExistsError("Scelte già fissate. Usare --verifica.")
    record = dict(codice=fingerprint(), scelte={})
    grid = []
    for symbol in SYMBOLS:
        h = development(symbol)
        h = h[h.time < DEV[-1][1]].reset_index(drop=True)
        a, b = experiments(h, symbol, cfg, DEV)
        scores = {}
        for name in sorted(a):
            first, second = rank(a[name]), rank(b[name])
            scores[name] = min(first, second)
            grid.append(dict(simbolo=symbol, regola=name, n1=len(a[name]), n2=len(b[name]),
                             score1=round(first, 7), score2=round(second, 7)))
        best = max(scores, key=scores.get)
        record["scelte"][symbol] = dict(regola=best, varianti=len(scores), ammessa=scores[best] > 0,
                                         sviluppo=data_hash(h), controllo=archive.checksum(symbol))
        print(symbol, best, scores[best], flush=True)
    ROOT.mkdir(exist_ok=True)
    with LOCK.open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    pd.DataFrame(grid).to_csv(ROOT / "sviluppo_102.csv", index=False)


def one(h, symbol, cfg, label, name):
    start, end = period(label, symbol)
    h = h[h.time < end].reset_index(drop=True)
    if name.startswith("mobile_"):
        tr = next(tr for key, tr in trailing(h, symbol, cfg, start, end) if key == name)
    else:
        tr = next(tr for key, tr in intraday(h, symbol, cfg) if key == name)
        if len(tr):
            tr = tr[(tr.time >= start) & (tr.time <= end - 6 * HOUR) & (tr.exit_time <= end)]
    tr.to_csv(OUT / f"{symbol}_{label}.csv", index=False)
    return result(tr)


def verify(cfg):
    record = json.loads(LOCK.read_text(encoding="utf-8"))
    if record["codice"] != fingerprint():
        raise ValueError("Codice o configurazione cambiati dopo la selezione")
    rows = []
    OUT.mkdir(exist_ok=True, parents=True)
    for symbol in SYMBOLS:
        pick = record["scelte"][symbol]
        h = development(symbol)
        if data_hash(h[h.time < DEV[-1][1]]) != pick["sviluppo"] or archive.checksum(symbol) != pick["controllo"]:
            raise ValueError(f"{symbol} dati diversi dalla selezione")
        extra = controls(symbol)
        past = check(extra[extra.time < period("precedente", symbol)[1]])
        fresh = extra[extra.time >= UTC("2026-12-01")]
        if fresh.empty:
            raise ValueError(f"{symbol} manca il periodo recente")
        blend = check(pd.concat([h[h.time < fresh.time.min()], fresh], ignore_index=True))
        print(symbol, past.time.min(), past.time.max(), fresh.time.min(), fresh.time.max(), flush=True)
        for label, series in [("storico", h), ("replica", h), ("precedente", past), ("recente", blend)]:
            first, last = period(label, symbol)
            sample = series[(series.time >= first) & (series.time < last)]
            res = one(series, symbol, cfg, label, pick["regola"])
            rows.append(dict(simbolo=symbol, regola=pick["regola"], selezione=pick["ammessa"],
                             periodo=label, barre=len(sample), inizio=sample.time.min(), fine=sample.time.max(), **res))
            print(label, res, flush=True)
    pd.DataFrame(rows).to_csv(ROOT / "verifica_102.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8"))
    (verify if args.verifica else select)(cfg)
