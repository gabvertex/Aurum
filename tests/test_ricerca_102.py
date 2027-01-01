import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import gui
import ricerca_102 as lab


def test_forecast_does_not_use_unsettled_outcomes():
    times = pd.date_range("2020-01-01", periods=360, freq="6h", tz="UTC")
    expiry = times + pd.Timedelta(hours=6)
    x = np.ones((len(times), 1))
    first = times[times.month == 3][0]
    y = np.ones(len(times))
    before = lab.ridge(x, y, times, expiry, 180)
    assert np.isnan(before[times.month == 1]).all()
    assert np.isfinite(before[times.month == 3]).all()
    y[expiry >= first] = -1
    np.testing.assert_allclose(before, lab.ridge(x, y, times, expiry, 180))


def test_invalid_or_empty_period():
    assert lab.result(pd.DataFrame(columns=lab.COLUMNS)) == {"n": 0, "supera": False}
    t = lab.UTC("2020-01-01")
    trades = pd.DataFrame([(t, t + 2 * lab.HOUR, 1, .2, .1, "tempo"),
                           (t + lab.HOUR, t + 3 * lab.HOUR, -1, .2, .1, "tempo")],
                          columns=lab.COLUMNS)
    with pytest.raises(ValueError, match="sovrapposte"):
        lab.result(trades)
    trades.loc[0, "stress"] = .3
    with pytest.raises(ValueError, match="non validi"):
        lab.result(trades)


def test_published_snapshot():
    root = Path(__file__).resolve().parents[1] / "risultati"
    picks = json.loads((root / "selezione_102.json").read_text(encoding="utf-8"))["scelte"]
    with (root / "verifica_102.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 24
    table = gui.validation_table()
    assert "nessuna strategia convalidata" in table
    for symbol in lab.SYMBOLS:
        assert symbol in table
        assert picks[symbol]["varianti"] == 30
        assert not picks[symbol]["ammessa"]
        tests = [r for r in rows if r["simbolo"] == symbol]
        assert {r["periodo"] for r in tests} == set(lab.WINDOWS)
        for r in tests:
            assert r["regola"] == picks[symbol]["regola"]
            assert r["selezione"] == r["supera"] == "False"
            if r["periodo"] == "recente":
                assert r["n"] == "0" and not r["R"]
            else:
                assert float(r["stress"]) <= float(r["R"])


def test_report_missing_snapshot(monkeypatch, tmp_path):
    monkeypatch.setattr(gui, "HERE", tmp_path)
    assert "non disponibile" in gui.validation_table()
