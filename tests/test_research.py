import numpy as np
import pandas as pd
import pytest

import confronto
import gui
import ricerca
import settings
import storico
import swing
from tests.test_backtest import m15


def test_report_keeps_simulations_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(gui, "HERE", tmp_path)
    assert not gui.research_table()
    root = tmp_path / "dati" / "ricerca"
    root.mkdir(parents=True)
    (root / "confronto.csv").write_text(
        "simbolo,scala,regola,test_totale_R,replica_totale_R,replica_stress_R,idonea\n"
        "BTCUSD,H1,<test>,12.8,1.5,-2.04,False\n")
    table = gui.research_table()
    assert "&lt;test&gt;" in table and "-2,04 R" in table and "esclusa" in table


def test_sessions_use_new_york_clock_and_complete_bars():
    utc = pd.Series(pd.to_datetime([
        "2026-01-09 21:30", "2026-01-09 21:45", "2026-01-10 15:00",
        "2026-01-11 22:15", "2026-01-11 23:15", "2026-07-12 21:15", "2026-07-12 22:15",
        "2026-07-13 21:30"], utc=True))
    assert storico.session(utc, "BTCUSD").all()
    assert storico.session(utc, "EURUSD").tolist() == [True, False, False, True, True, True, True, True]
    assert storico.session(utc, "XAUUSD").tolist() == [True, False, False, False, True, False, True, False]


def test_clean_is_idempotent_and_does_not_invent_prices():
    original = m15(7)
    sample = pd.concat([original, original.iloc[:2]], ignore_index=True)
    sample.loc[1, "tick_volume"] += 1
    sample.loc[3, "high"] = 0
    before = sample.copy()
    good, removed, absent = storico.clean(sample, "EURUSD")
    pd.testing.assert_frame_equal(sample, before)
    assert len(good) + len(removed) == len(before)
    assert removed.motivo.value_counts()["conflitto"] == 2
    assert removed.motivo.value_counts()["doppione"] == 1
    assert set(absent) == set(original.time.iloc[[1, 3]])
    assert not (good.time.dt.day_of_week == 5).any()
    again, rejected, _ = storico.clean(good, "EURUSD")
    pd.testing.assert_frame_equal(good, again)
    assert rejected.empty


def test_partial_hours_remain_missing():
    df = m15(1)
    out = storico.aggregate(df.drop(index=2), 60, 15)
    assert len(out) == 23 and out.time.iloc[0] == df.time.iloc[4]
    with pytest.raises(ValueError):
        storico.aggregate(pd.concat([df, df.iloc[:1]]), 60, 15)


@pytest.mark.parametrize("btc", [True, False])
def test_strategy_signals_ignore_current_and_future_prices(btc):
    h = storico.aggregate(m15(70), 60, 15)
    changed = h.copy()
    i = 1500
    changed.loc[i:, storico.OHLC] *= 2
    symbol = "BTCUSD" if btc else "XAUUSD"
    for fn in (lambda x: ricerca.rules(x, symbol), lambda x: swing.signals(x, btc)):
        for a, b in zip(fn(h), fn(changed), strict=True):
            assert a[0] == b[0]
            np.testing.assert_array_equal(a[1][:i+1], b[1][:i+1])


def test_intraday_fills_stop_first_stress_and_no_overlap():
    h = storico.aggregate(m15(30), 60, 15)
    cfg = settings.load()
    h.loc[250, ["high", "low"]] = [4000, 5]
    x = ricerca.features(h, "XAUUSD", cfg)
    direction = np.zeros(len(h))
    direction[250:320] = 1
    tr = ricerca.simulate(x, ("test", direction, 8, 3), h.time.iloc[0], h.time.iloc[310], cfg["risk"])
    assert tr.esito.iloc[0] == "stop" and tr.R.iloc[0] < -1
    assert (tr.stress < tr.R).all() and (tr.exit_time <= h.time.iloc[310]).all()
    assert (tr.time.iloc[1:].to_numpy() >= tr.exit_time.iloc[:-1].to_numpy()).all()


def test_weekly_blocks_penalize_returns_concentrated_in_one_week():
    trades = pd.DataFrame({"time": pd.date_range("2020-01-01", periods=200, tz="UTC"),
                           "R": [50.] + [-.1] * 199})
    assert trades.R.mean() > 0
    assert confronto.lower_bound(trades) < 0
    assert confronto.N_TESTS == 12


def test_multiday_does_not_cross_test_end():
    d = m15(4).iloc[:300].copy()
    d["time"] = pd.date_range("2019-01-01", periods=len(d), tz="UTC")
    d["end"] = d.time + pd.Timedelta(days=1)
    d["bars"] = 90
    cfg = settings.load()
    tr = swing.simulate(swing.inputs(d, "XAUUSD", cfg), ("test", np.ones(len(d)), 3),
                        d.time.iloc[210], d.time.iloc[280])
    assert len(tr) and (tr.time >= d.time.iloc[210]).all()
    assert (tr.exit_time <= d.time.iloc[280]).all() and (tr.stress < tr.R).all()
