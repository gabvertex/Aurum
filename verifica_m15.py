"""Verifica separata degli acquisti e delle vendite M15, senza toccare i parametri live."""
from pathlib import Path

import pandas as pd
import yaml

import backtest
import data_online
import engine
import storico

FIELDS = ("operazioni", "profit_factor", "totale_R", "max_drawdown_R", "expectancy_p025_R", "stress_R")
SERIES = [
    ("puliti", "verifica", ("XAUUSD", "EURUSD")),
    ("replica", "replica", ("XAUUSD", "EURUSD")),
    ("puliti", "revisione", ("BTCUSD",)),
]


def evaluate(symbol, source, cache):
    cfg = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8"))
    btc = symbol == "BTCUSD"
    cfg["technical"]["utc_day"] = btc
    bt = cfg["backtest"]
    bt["fee_bps"] = bt["bitcoin_fee_bps"] if btc else 0
    point, digits, spread = data_online.specs(symbol)
    raw = backtest.load_csv(Path("dati") / source / f"{symbol}_M15.csv", round(spread / point))
    frame, _, _ = storico.clean(raw, symbol)
    folder = Path("dati") / cache
    folder.mkdir(parents=True, exist_ok=True)
    features = backtest.cached_features(frame, cfg, symbol, folder)
    tech, ml = backtest.walk_forward(frame, features, cfg, point, digits, log=lambda *_: None)
    for model, sample in [("tecnica", tech), ("ML", ml)]:
        for side, stats in backtest.directional_stats(sample).items():
            yield dict(simbolo=symbol, fonte=source, modello=model, direzione=side,
                       **{k: stats.get(k) for k in FIELDS},
                       superata=engine.side_passes(stats, bt["success"]))


if __name__ == "__main__":
    rows = []
    for source, cache, symbols in SERIES:
        for symbol in symbols:
            print(symbol, source, flush=True)
            rows.extend(evaluate(symbol, source, cache))
    pd.DataFrame(rows).to_csv("risultati/direzioni_m15.csv", index=False)
