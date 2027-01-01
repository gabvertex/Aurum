import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

import backtest as bt
import data_mt5 as mt
import data_online as online
import engine
import macro
import settings
import storage
import technical as ta
from tests.test_backtest import m15
from tests.test_broker_name import broker
from tests.test_ombra import NOW, setup


def test_bitcoin_contract_and_news():
    assert "BTCUSD" in settings.load()["symbols"]
    assert online.td_symbol("BTCUSD") == "BTC/USD"
    assert online.td_symbol("XBTUSD.m") == "BTC/USD"
    assert not macro.is_bitcoin("BTCUSDT")
    info = online.live_symbol_info("BTCUSD")
    assert info.trade_tick_value / info.trade_tick_size == 1
    assert macro.usd_sign("BTCUSD") == 0
    assert macro.currencies("BTCUSD") == {"USD"}
    assert macro.cot_score("BTCUSD") == (None, [])


def test_bitcoin_no_stablecoin_substitution(monkeypatch):
    broker(monkeypatch, ("BTCUSDT", True), ("BTCUSDC", True))
    assert mt.broker_name("BTCUSD") is None
    broker(monkeypatch, ("BTCUSDT", True), ("XBTUSD.m", False))
    assert mt.broker_name("BTCUSD") == "XBTUSD.m"


@pytest.mark.parametrize("utc_day", [True, False])
def test_incremental_levels_match_live(utc_day):
    df = m15(25)
    if utc_day:
        assert bt.resample(df, "D1", True).close_time.iloc[0] == df.time.iloc[96]
    h1 = bt.resample(df, "H1")
    levels = bt.trigger_levels(h1, utc_day)
    for i in [370, 399, 411, 576, 599]:
        live = ta.key_levels(h1.iloc[max(0, i - 399):i + 1], utc_day)
        assert all(live[key] == value for key, value in levels[i].items())


def test_rsi_and_chronology():
    for values, expected in (([1, 2, 3], 100), ([3, 2, 1], 0), ([5, 5, 5], 50)):
        assert ta.rsi(pd.Series(values)).iloc[-1] == expected
    df = pd.DataFrame({"high": [99, 102, 102, 101], "low": [98, 99, 99, 98], "close": [99, 101, 101, 99]})
    assert ta.sweeps(df, [("x", 100, "high")]) == [(3, -1, "x", 100)]
    assert not ta.sweeps(df, [("x", 100, "high", 2)])


def scenario():
    df = m15(1)
    df[["open", "high", "low", "close", "spread"]] = [100., 100.5, 99.5, 100., 0]
    feat = pd.DataFrame([dict(structure=70, h4=70, trigger=70, has_trigger=True, reversal=0, atr=1.,
                              swing_lows=[(0, 99.)], swing_highs=[])], index=[1])
    return df, feat, settings.load()


def test_training_never_uses_an_exit_in_the_test_period():
    df, feat, cfg = scenario()
    df.loc[4, "high"] = 105.
    before = df.time.iloc[4]
    assert bt.simulate(df, feat, cfg, .01, 2, end=before).empty
    tr = bt.simulate(df, feat, cfg, .01, 2, end=before + bt.STEP)
    assert tr.status.tolist() == ["tp_hit"]
    assert tr.R.iloc[0] == pytest.approx(2 - .05 / 1.2)
    df.loc[4, "low"] = 90.
    assert bt.simulate(df, feat, cfg, .01, 2, end=before).empty


def test_weekly_stop_and_gap_cost():
    df, feat, cfg = scenario()
    feat = pd.concat([feat, feat.rename(index={1: 20})])
    df.loc[3, ["open", "low"]] = [98., 97.]
    df.loc[22, "high"] = 105.
    cfg["risk"]["max_weekly_loss_r"] = 1
    tr = bt.simulate(df, feat, cfg, .01, 2)
    assert len(tr) == 1 and tr.R.iloc[0] == pytest.approx(-2.1 / 1.2)
    cfg["risk"]["max_weekly_loss_r"] = 6
    assert len(bt.simulate(df, feat, cfg, .01, 2)) == 2
    cfg["backtest"]["fee_bps"] = 25
    assert bt.simulate(df, feat, cfg, .01, 2).empty


def test_estimated_cost_and_invalid_history():
    df, _, cfg = scenario()
    assert engine.trading_costs(cfg["backtest"], 50000, 100, 20, 400, 10) == pytest.approx((50, .20))
    bt.check_history(df)
    weekend = m15(7)
    assert "96 barre" in bt.check_history(weekend, "EURUSD")
    assert bt.check_history(weekend, "BTCUSD") is None
    df.loc[2, "time"] = df.loc[1, "time"]
    with pytest.raises(ValueError):
        bt.check_history(df)
    df, _, _ = scenario()
    df.loc[4, "low"] = 101.
    with pytest.raises(ValueError):
        bt.check_history(df)


def test_weekly_resampling_does_not_promote_one_lucky_week():
    tr = pd.DataFrame({"time": pd.date_range("2025-01-01", periods=100, freq="D", tz="UTC"),
                       "R": [30.] + [-.1] * 99})
    s = bt.validation_stats(tr)
    assert s == bt.validation_stats(tr)
    assert s["expectancy_R"] > 0 and s["expectancy_p025_R"] < 0
    assert not bt.passes(s, settings.load()["backtest"]["success"])


def test_validation_requires_matching_method_config_source_age(tmp_path, monkeypatch):
    cfg = settings.load()
    monkeypatch.setattr(mt, "online", lambda: True)
    p = dict(attivo=True, simbolo="BTCUSD", metodo=engine.METHOD, configurazione=engine.strategy_settings(cfg),
             fonte_dati="Twelve Data", ultima_chiusura=datetime.now(timezone.utc).isoformat(),
             fuori_campione=dict(operazioni=100, profit_factor=1.5, max_drawdown_R=10,
                                 settimane=20, expectancy_p025_R=.05),
             signal_threshold=55, trigger_weight=3, ml=None)

    def check(**overrides):
        (tmp_path / "BTCUSD.json").write_text(json.dumps({**p, **overrides}))
        return engine.symbol_cfg(cfg, "BTCUSD", tmp_path)[0]

    assert check()["validated"]
    for change in (dict(metodo=1), dict(attivo=False), dict(fuori_campione={}), dict(configurazione={}), dict(fonte_dati="CSV"),
                   dict(ultima_chiusura=(datetime.now(timezone.utc) - timedelta(days=95)).isoformat())):
        assert check(**change)["validation_block"]


def test_stale_data_blocks_all_signals(monkeypatch):
    cfg = setup(monkeypatch, 60)
    old = NOW - timedelta(hours=12)
    monkeypatch.setattr(mt, "tick", lambda s: SimpleNamespace(bid=2319., ask=2319.2, time=old.timestamp()))
    rep = engine.analyze("BTCUSD", cfg, storage.conn(":memory:"), now=NOW)
    assert rep["stale"] and rep["signal"] is rep["weak"] is rep["shadow"] is None


def test_bitcoin_weekend_replay(monkeypatch):
    """Un sabato su BTC, con la stessa API del feed live ma senza rete o ordini."""
    df = m15(410)
    now = pd.Timestamp("2027-02-13 12:05", tz="UTC")
    assert now.weekday() == 5
    frames = {tf: bt.resample(df, tf, utc_day=True) for tf in bt.HTF}
    frames["M15"] = df.assign(close_time=df.time + bt.STEP)
    frames = {tf: frame[frame.close_time <= now].tail(400) for tf, frame in frames.items()}
    monkeypatch.setattr(mt, "online", lambda: True)
    monkeypatch.setattr(mt, "candles", lambda s, tf, n, off: frames[tf])
    monkeypatch.setattr(mt, "tick", lambda s: SimpleNamespace(bid=2000., ask=2020., time=now.timestamp()))
    monkeypatch.setattr(macro, "calendar_block", lambda *a: None)
    monkeypatch.setattr(macro, "upcoming_events", lambda *a: [])
    rep = engine.analyze("BTCUSD", settings.load(), storage.conn(":memory:"), now=now)
    assert not rep["stale"] and rep["last_close"] == now.floor("15min")
    assert rep["scores"]["macro"] is None and rep["scores"]["news"] is None
    assert rep["total"] == pytest.approx(engine.technical_total(
        rep["scores"]["structure"], rep["scores"]["trigger"], settings.load()), abs=0.5)
    frames["H4"] = frames["H4"].iloc[:-1]
    assert engine.analyze("BTCUSD", settings.load(), storage.conn(":memory:"), now=now)["stale"]


def test_unvalidated_bitcoin_remains_visible_without_alert(monkeypatch):
    real = engine.symbol_cfg
    cfg = setup(monkeypatch, 60)
    monkeypatch.setattr(engine, "symbol_cfg", real)
    rep = engine.analyze("BTCUSD", cfg, storage.conn(":memory:"), now=NOW)
    assert rep["total"] > 35 and rep["validation_block"]
    assert rep["signal"] is rep["weak"] is None and "solo analisi" in rep["no_signal"]
