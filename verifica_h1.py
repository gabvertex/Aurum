"""Confronto esplorativo su sei serie già osservate. Non scrive parametri operativi."""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import backtest
import ricerca as lab
import settings
import technical as ta


def compare(h, symbol, cfg):
    context = ta.hourly_context(h).shift()
    btc = symbol == "BTCUSD"
    hour = h.time.dt.hour if btc else h.time.dt.tz_convert(ta.NY).dt.hour
    starts = hour.isin([0, 8, 16] if btc else [0, 8])
    threshold = settings.risk_limits(cfg)["volatility_threshold"]
    scale = context.ratio.map(lambda x: ta.volatility_scale(x, threshold))
    scale.index = h.time
    inputs = lab.features(h, symbol, cfg)
    for period, start, end in [("2021-23", lab.CUT, lab.TEST_END), ("2024-26", lab.REPLAY, lab.END)]:
        for col in ("trend", "direction"):
            d = context[col].where(starts, 0).fillna(0).to_numpy()
            if btc:
                d = np.maximum(0, d)
            trades = lab.simulate(inputs, (col, d, 8, 3), start, end, cfg["risk"])
            if trades.empty:
                raise ValueError(f"{symbol} {period} senza operazioni")
            factor = scale.loc[trades.time].to_numpy()
            scaled = trades.assign(R=trades.R * factor, stress=trades.stress * factor)
            raw = backtest.validation_stats(trades)
            stats = backtest.validation_stats(scaled)
            yield dict(simbolo=symbol, periodo=period, regola=col, n=len(trades),
                       ridotte=int((factor < 1).sum()), interruzioni=int((trades.esito == "interruzione").sum()),
                       R=raw["totale_R"], DD=raw["max_drawdown_R"], R_mod=stats["totale_R"],
                       DD_mod=stats["max_drawdown_R"], PF_mod=stats["profit_factor"],
                       doppio_mod=round(float(scaled.stress.sum()), 2), p025_mod=stats["expectancy_p025_R"])


if __name__ == "__main__":
    cfg = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8"))
    rows = []
    for symbol in cfg["symbols"]:
        rows.extend(compare(lab.hourly(symbol), symbol, cfg))
    out = pd.DataFrame(rows)
    print(out.to_string(index=False))
    out.to_csv("risultati/contesto_h1.csv", index=False)
