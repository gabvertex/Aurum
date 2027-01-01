"""Controlli e preparazione di copie M15. Gli originali restano immutati."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import macro
from technical import NY

STEP = pd.Timedelta(minutes=15)
OHLC = ["open", "high", "low", "close"]


def session(times, symbol):
    """Solo intervalli interi nella finestra di riferimento, ora civile di New York."""
    if macro.is_bitcoin(symbol):
        return times.notna()
    local = times.dt.tz_convert(NY)
    minute = local.dt.hour * 60 + local.dt.minute
    day = local.dt.day_of_week
    opening = (18 if macro.is_gold(symbol) or macro.is_silver(symbol) else 17) * 60 + 5
    return (((day < 5) & (minute + 15 <= 16 * 60 + 59))
            | (((day < 4) | (day == 6)) & (minute >= opening)))


def clean(df, symbol):
    """Nessuna interpolazione. Per timestamp discordanti si isolano tutte le versioni."""
    d = df.copy().reset_index(drop=True)
    d["time"] = pd.to_datetime(d.time, utc=True, errors="raise")
    cols = OHLC + [k for k in ("spread", "tick_volume") if k in d]
    d[cols] = d[cols].apply(pd.to_numeric, errors="coerce")
    valid = (np.isfinite(d[cols]).all(axis=1) & (d[OHLC] > 0).all(axis=1)
             & (d.low <= d[["open", "close"]].min(axis=1))
             & (d.high >= d[["open", "close"]].max(axis=1))
             & (d[cols] >= 0).all(axis=1))
    copies = d.duplicated(["time", *cols])
    distinct = d.loc[~copies, "time"]
    conflict = d.time.isin(distinct[distinct.duplicated(False)])
    reason = np.select([d.time.isna() | (d.time != d.time.dt.floor("15min")), conflict, copies, ~valid,
                        ~session(d.time, symbol)],
                       ["orario", "conflitto", "doppione", "valori", "fuori_sessione"], default="")
    removed = d.loc[reason != ""].assign(motivo=reason[reason != ""])
    kept = d.loc[reason == ""].sort_values("time").reset_index(drop=True)
    if kept.empty:
        raise ValueError(f"{symbol}: nessuna barra utilizzabile")
    grid = pd.Series(pd.date_range(kept.time.iloc[0], kept.time.iloc[-1], freq=STEP))
    missing = grid[session(grid, symbol) & ~grid.isin(kept.time)]
    return kept, removed, missing


def aggregate(df, minutes, step):
    """Costruisce barre solo con tutte le sottobarre, ordinate e senza duplicati."""
    if minutes % step or df.time.duplicated().any() or not (df.time == df.time.dt.floor(f"{step}min")).all():
        raise ValueError("Griglia temporale errata o duplicata")
    by = df.sort_values("time").groupby(df.time.dt.floor(f"{minutes}min"))
    out = by.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                 close=("close", "last"), tick_volume=("tick_volume", "sum"))
    return out[by.size() == minutes // step].reset_index()


def parquet(folder):
    # Dipendenza facoltativa riservata all'importazione dei file di ricerca.
    import duckdb
    files = sorted(str(f) for f in folder.glob("*.parquet"))
    if not files:
        raise ValueError(f"Archivio mancante in {folder}")
    raw = duckdb.read_parquet(files).df().rename(columns={"volume": "tick_volume"})
    raw["time"] = pd.to_datetime(raw.time, unit="s", utc=True)
    return aggregate(raw, 15, 5)


def save_clean(df, symbol, root, name):
    root.mkdir(exist_ok=True, parents=True)
    kept, removed, missing = clean(df, symbol)
    kept.to_csv(root / f"{name}_M15.csv", index=False)
    removed.to_csv(root / f"{name}_scarti.csv", index=False)
    missing.to_csv(root / f"{name}_assenze.csv", index=False, header=["time"])
    return kept, dict(originali=len(df), utilizzabili=len(kept), assenze=len(missing),
                      scarti=removed.motivo.value_counts().to_dict(),
                      sabato_utc=int((removed.time.dt.day_of_week == 5).sum()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archivi", action="store_true", help="importa anche gli archivi M5 Parquet con DuckDB")
    parser.add_argument("--dati", type=Path, default=Path("dati"))
    args = parser.parse_args()
    root = args.dati / "puliti"
    audit = {}
    for symbol, source in (("XAUUSD", "OANDA_XAUUSD_Gold"), ("EURUSD", "OANDA_EURUSD_EURUSD"),
                           ("BTCUSD", "Bitstamp_BTCUSD")):
        path = args.dati / f"{source if symbol == 'BTCUSD' else symbol}_M15.csv"
        local, audit[symbol] = save_clean(pd.read_csv(path), symbol, root, symbol)
        audit[symbol]["sha256_originale"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if args.archivi and symbol != "BTCUSD":
            name = "archivio_" + symbol
            ref, audit[name] = save_clean(parquet(args.dati / source), symbol, root, name)
            overlap = local.merge(ref, on="time", suffixes=("", "_ref"))
            error = (overlap.close / overlap.close_ref - 1).abs() * 10000
            audit[symbol].update(confrontabili=len(error), mediana_bps=round(error.median(), 3),
                                 p99_bps=round(error.quantile(.99), 3))
    report = json.dumps(audit, indent=2, allow_nan=False)
    (root / "controlli.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
