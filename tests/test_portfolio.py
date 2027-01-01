from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import backtest
import data_mt5 as mt
import data_online as online
import engine
import settings
import storage
import technical
from tests.test_ombra import NOW, rising, setup


@pytest.mark.parametrize("symbol,side", [
    ("XAUUSD", -1), ("SILVER", -1), ("EURUSD.m", -1), ("GBPUSD", -1),
    ("XBTUSD", -1), ("BTCUSD", -1), ("USDJPY", 1)])
def test_nominal_usd_exposure(symbol, side):
    assert engine.usd_side(symbol, "BUY") == side
    assert engine.usd_side(symbol, "SELL") == -side


def test_open_budget_counts_weak_and_never_nets(monkeypatch):
    cfg = setup(monkeypatch, 60)
    db = storage.conn(":memory:")
    def analyze():
        return engine.analyze("XAUUSD", cfg, db, now=NOW)
    initial = analyze()["signal"]
    assert initial["risk_pct"] == 1
    storage.save_signal(db, {**initial, "symbol": "EURUSD", "id": "a"})
    assert analyze()["signal"]["risk_pct"] == .5
    storage.save_signal(db, {**initial, "symbol": "USDJPY", "id": "b", "risk_pct": .75}, "deboli")
    assert analyze()["signal"]["risk_pct"] == .25
    storage.save_signal(db, {**initial, "symbol": "XAGUSD", "id": "c", "risk_pct": .25})
    assert "limite di rischio aperto" in analyze()["no_signal"]
    assert analyze()["shadow"] is not None
    storage.set_status(db, "a", "tp_hit", final=True)
    assert analyze()["signal"]["risk_pct"] == 1


@pytest.mark.parametrize("direction,stop", [("BUY", 95.), ("SELL", 105.)])
def test_worst_quote_costs_and_step_do_not_exceed_budget(direction, stop, monkeypatch):
    monkeypatch.setattr(mt, "online", lambda: True)
    info = online.live_symbol_info("GOLD.m")
    lots, pct = engine.position_size(info, "XAUUSD", direction, [99., 101.], stop, 10000., 1., .2, .1)
    assert lots == .15
    assert pct == pytest.approx(.975)
    assert lots * 650 <= 100 < (lots + info.volume_step) * 650
    assert engine.lot_size(5000, 1, 1, 1, .01, .01, .035) == .03


def test_mt5_uses_account_currency_and_blocks_missing_estimate(monkeypatch):
    info = SimpleNamespace(name="XAUUSD.r", volume_min=.01, volume_max=10, trade_tick_size=.01)
    calls = []
    monkeypatch.setattr(mt, "online", lambda: False)
    monkeypatch.setattr(mt, "mt5", SimpleNamespace(ORDER_TYPE_SELL=1,
                        order_calc_profit=lambda *args: calls.append(args) or -165.5))
    assert mt.stop_loss_per_lot(info, "SELL", 2000, 2002) == 165.5
    assert calls == [(1, "XAUUSD.r", 1., 2000, 2002)]
    monkeypatch.setattr(mt.mt5, "order_calc_profit", lambda *args: None)
    assert mt.stop_loss_per_lot(info, "SELL", 2000, 2002) == 0


def test_jpy_needs_price_and_uses_stop_conversion(monkeypatch):
    monkeypatch.setattr(mt, "online", lambda: True)
    monkeypatch.setattr(online, "_live", {})
    assert online.live_symbol_info("USDJPY").trade_tick_value == 0
    online._live[("USDJPY", "M15")] = pd.DataFrame({"close": [150.]})
    info = online.live_symbol_info("USDJPY")
    lots, pct = engine.position_size(info, "USDJPY", "BUY", [150, 150], 149, 10000., 1., 0, 0)
    assert lots == .14 and pct == pytest.approx(140 / 149)
    assert online.live_symbol_info("SILVER").trade_tick_value == 5


def test_no_equity_no_alert(monkeypatch):
    cfg = setup(monkeypatch, 60)
    monkeypatch.setattr(mt, "equity", lambda: None)
    rep = engine.analyze("EURUSD", cfg, storage.conn(":memory:"), now=NOW)
    assert rep["signal"] is None and "capitale" in rep["no_signal"]
    assert rep["shadow"]["lots"] is None


def test_context_is_causal_and_volatility_cannot_increase_size():
    h = rising("BTCUSD", "H1", 400, 0)
    initial = technical.hourly_context(h.iloc[:300])
    pd.testing.assert_frame_equal(initial, technical.hourly_context(h).iloc[:300])
    assert technical.volatility_scale(.5, 1.5) == 1
    assert technical.volatility_scale(3, 1.5) == .5
    assert technical.volatility_scale(np.nan, 1.5) == 0
    assert technical.hourly_context(h.iloc[:100]).direction.eq(0).all()


def test_side_stats_and_stress_gate(monkeypatch):
    cfg = setup(monkeypatch, 60)
    tr = pd.DataFrame(dict(time=pd.date_range("2022-01-01", periods=180, freq="7D", tz="UTC"),
                           direction=["BUY", "SELL"] * 90, R=[2., 2., 2., 2., -1., -1.] * 30))
    tr["stress_R"] = tr.R - np.where(tr.direction == "BUY", 1.1, .1)
    sides = backtest.directional_stats(tr)
    assert not engine.side_passes(sides["BUY"], cfg["backtest"]["success"])
    assert engine.side_passes(sides["SELL"], cfg["backtest"]["success"])
    cfg.update(validated=True, validated_sides=sides)
    rep = engine.analyze("XAUUSD", cfg, storage.conn(":memory:"), now=NOW)
    assert rep["signal"] is None and "BUY" in rep["no_signal"]
    assert rep["shadow"]
    assert not engine.side_passes({}, cfg["backtest"]["success"])


def test_quote_tick_grid():
    r = settings.load()["risk"]
    trade, why = engine.build_trade("BUY", 100, 100.05, 1., {"swing_lows": [(2, 98.43)]}, r, .05, 2)
    assert not why and trade["stop_loss"] == 98.2
    assert trade["take_profits"] == [103.75]


def test_weak_losses_count_towards_full_daily_stop(monkeypatch):
    cfg = setup(monkeypatch, 60)
    db = storage.conn(":memory:")
    sig = engine.analyze("XAUUSD", cfg, db, now=NOW)["signal"]
    storage.save_signal(db, {**sig, "symbol": "EURUSD"}, "deboli")
    monkeypatch.setattr(storage, "now_iso", lambda: NOW.isoformat())
    storage.set_status(db, sig["id"], "stopped", result_r=-3, final=True, table="deboli")
    assert "giornaliero" in engine.analyze("XAUUSD", cfg, db, now=NOW)["no_signal"]


def test_directional_bands_cannot_borrow_samples_from_opposite_side():
    tr = pd.DataFrame(dict(time=pd.date_range("2022-01-01", periods=100, freq="7D", tz="UTC"),
                           direction=["BUY"] * 60 + ["SELL"] * 40, R=[2., -1.] * 50,
                           score=[45.] * 60 + [-45.] * 40))
    tr["stress_R"] = tr.R - .05
    sides = backtest.directional_stats(tr)
    assert engine.band_confidence(sides["BUY"]["fiducia"], 45)["n"] == 60
    assert engine.band_confidence(sides["SELL"]["fiducia"], -45) is None
    assert engine.band_confidence(sides["BUY"]["fiducia"], 55) is None


def test_stale_hourly_frame_blocks_forex(monkeypatch):
    cfg = setup(monkeypatch, 60)
    monkeypatch.setattr(mt, "candles", lambda s, tf, n, off: rising(s, tf, n, off).iloc[:-1]
                        if tf == "H1" else rising(s, tf, n, off))
    rep = engine.analyze("EURUSD", cfg, storage.conn(":memory:"), now=NOW)
    assert rep["stale"] and rep["signal"] is rep["shadow"] is None


@pytest.mark.parametrize("direction,opening", [("BUY", 96.), ("SELL", 103.8)])
def test_tracking_charges_gap_beyond_stop(monkeypatch, direction, opening):
    cfg = setup(monkeypatch, 60)
    db = storage.conn(":memory:")
    sign = 1 if direction == "BUY" else -1
    sig = engine.analyze("XAUUSD", cfg, db, now=NOW)["signal"]
    sig.update(direction=direction, entry=100., stop_loss=100 - 2*sign, take_profits=[100 + 4*sign])
    storage.save_signal(db, sig)
    bars = pd.DataFrame([dict(time=NOW, open=opening, high=opening+.1, low=opening-.1, spread=20)])
    monkeypatch.setattr(mt, "candles_since", lambda *args: bars)
    engine.track(db, cfg, lambda message: None)
    assert storage.last_signal(db)["result_r"] == pytest.approx(-2)


def test_broker_spread_stress_ignores_gap_component():
    from tests.test_reliability import scenario
    bars, features, cfg = scenario()
    bars.loc[3, ["open", "low"]] = [98., 97.]
    trade = backtest.simulate(bars, features, cfg, .01, 2).iloc[0]
    assert trade.R == pytest.approx(-2.1 / 1.2)
    assert trade.stress_R == pytest.approx(-2.2 / 1.2)


def test_validated_buy_requires_own_band_and_valid_probability(monkeypatch):
    cfg = setup(monkeypatch, 60)
    stats = dict(operazioni=130, profit_factor=1.6, max_drawdown_R=6, settimane=30,
                 expectancy_p025_R=.1, stress_R=1)
    cfg.update(validated=True, validated_sides={"BUY": stats})
    db = storage.conn(":memory:")
    stats["fiducia"] = [dict(da=10, n=49, vinte=65, pari=40)]
    assert "campione insufficiente" in engine.analyze("XAUUSD", cfg, db, now=NOW)["no_signal"]
    stats["fiducia"][0]["n"] = 50
    result = engine.analyze("XAUUSD", cfg, db, now=NOW)
    assert result["signal"]["confidence"]["pct"] == 65
    monkeypatch.setattr(engine, "symbol_cfg", lambda c, s: (c, {"model": True}))
    monkeypatch.setattr(engine.ml, "predict", lambda *a: np.nan)
    assert "modello non valida" in engine.analyze("XAUUSD", cfg, db, now=NOW)["no_signal"]
