"""Replica su altri tre mercati, controllo congiunto dei 12 finalisti, nessun invio."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import ricerca as lab
import settings
import storico
import swing

EXTRA = {"XAGUSD": "OANDA_XAGUSD_Silver", "GBPUSD": "OANDA_GBPUSD_GBPUSD",
         "USDJPY": "OANDA_USDJPY_USDJPY"}
ROOT = lab.OUT / "estesi"
PROTOCOLS = {"H1": lab, "D1": swing}
N_TESTS = len(PROTOCOLS) * (len(lab.SYMBOLS) + len(EXTRA))


def digest(cfg):
    files = [Path(m.__file__) for m in (lab, swing, storico)] + [Path(__file__)]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files) + json.dumps(cfg, sort_keys=True).encode()).hexdigest()


def prepare(symbol):
    folder = Path("dati") / EXTRA[symbol]
    if len(list(folder.glob("*.parquet"))) != 203:
        raise ValueError(f"{symbol}: archivio mensile incompleto")
    _, stats = storico.save_clean(storico.parquet(folder), symbol, Path("dati/puliti"), "archivio_" + symbol)
    return stats


def select(cfg):
    record = dict(impronta=digest(cfg), dati={}, scelte={})
    for symbol in EXTRA:
        record["dati"][symbol] = prepare(symbol)
        for label, module in PROTOCOLS.items():
            data = lab.hourly(symbol) if module is lab else swing.daily(symbol)
            table = module.select(data, symbol, cfg)
            name = f"{symbol}_{label}"
            table.to_csv(ROOT / f"{name}_sviluppo.csv", index=False)
            best = table.iloc[0]
            record["scelte"][name] = dict(regola=best.regola, candidati=len(table),
                                           ammesso=bool(best.punteggio > 0))
            print(name, record["scelte"][name], flush=True)
    return record


def verify_extra(record, cfg):
    if digest(cfg) != record["impronta"]:
        raise ValueError("Configurazione o codice modificati dopo la scelta")
    for name, item in record["scelte"].items():
        symbol, label = name.split("_")
        if label == "H1":
            data = lab.hourly(symbol)
            inputs = lab.features(data, symbol, cfg)
            rules = lab.rules(data, symbol)
        else:
            data = swing.daily(symbol)
            inputs = swing.inputs(data, symbol, cfg)
            rules = swing.signals(data, False)
        rule = next(rule for rule in rules if rule[0] == item["regola"])
        for stage, start, end in (("test", lab.CUT, lab.TEST_END), ("replica", lab.REPLAY, lab.END)):
            tr = (lab.simulate(inputs, rule, start, end, cfg["risk"]) if label == "H1"
                  else swing.simulate(inputs, rule, start, end))
            tr.to_csv(ROOT / f"{name}_{stage}.csv", index=False)
            item[stage] = lab.verify(tr, cfg)
    return record["scelte"]


def lower_bound(tr):
    """Ricampiona blocchi di quattro settimane e corregge il livello per tutti i finalisti."""
    if tr.empty:
        return None
    agg = tr.groupby(pd.Grouper(key="time", freq="4W-SUN")).R.agg(["sum", "count"])
    sample = np.random.default_rng(2026).integers(len(agg), size=(50000, len(agg)))
    count = agg["count"].to_numpy()[sample].sum(1)
    totals = agg["sum"].to_numpy()[sample].sum(1)
    return float(np.quantile(totals[count > 0] / count[count > 0], .025 / N_TESTS))


def compare(extra):
    rows = []
    for label, module in PROTOCOLS.items():
        original = json.loads((module.OUT / "risultati.json").read_text(encoding="utf-8"))
        for symbol in (*lab.SYMBOLS, *EXTRA):
            name = f"{symbol}_{label}"
            item = original[symbol] if symbol in original else extra[name]
            base = module.OUT / symbol if symbol in original else ROOT / name
            result = dict(simbolo=symbol, scala=label, regola=item["regola"], varianti=item["candidati"],
                          selezione=item["ammesso"], idonea=item["ammesso"])
            for stage in ("test", "replica", "locale"):
                if stage not in item:
                    continue
                s = item[stage]
                path = Path(f"{base}_{stage}.csv")
                tr = pd.read_csv(path, parse_dates=["time"]) if s["operazioni"] else pd.DataFrame()
                lower = lower_bound(tr)
                ok = bool(s["superata"] and lower is not None and lower > 0)
                result["idonea"] &= ok
                for key in ("operazioni", "profit_factor", "totale_R", "max_drawdown_R", "stress_R"):
                    result[f"{stage}_{key}"] = s.get(key)
                result[f"{stage}_limite"] = round(lower, 4) if lower is not None else None
            rows.append(result)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args()
    cfg = settings.load()
    ROOT.mkdir(exist_ok=True, parents=True)
    lock = ROOT / "selezione.json"
    if args.verifica:
        extra = verify_extra(json.loads(lock.read_text(encoding="utf-8")), cfg)
        (ROOT / "risultati.json").write_text(json.dumps(extra, indent=2, allow_nan=False), encoding="utf-8")
        result = compare(extra)
        result.to_csv(lab.OUT / "confronto.csv", index=False)
        print(result[["simbolo", "regola", "selezione", "test_totale_R", "replica_totale_R", "idonea"]])
    else:
        if lock.exists():
            raise FileExistsError("Selezione già bloccata")
        record = select(cfg)
        with lock.open("x", encoding="utf-8") as f:
            json.dump(record, f, indent=2)


if __name__ == "__main__":
    main()
