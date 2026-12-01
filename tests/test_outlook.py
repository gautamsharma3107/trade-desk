import math

import pandas as pd

from tradedesk.charges import round_trip
from tradedesk.outlook import (breakeven_price, outlook, portfolio_recovery, recovery_table, rise_needed_pct, rsi,
                               synthetic_candles)
from tradedesk.portfolio import build_table


def test_rise_needed_classic_cases():
    assert math.isclose(rise_needed_pct(80, 100), 25.0)
    assert math.isclose(rise_needed_pct(50, 100), 100.0)
    assert rise_needed_pct(110, 100) == 0.0


def test_breakeven_covers_charges():
    row = {"qty": 10, "avg_price": 1000.0, "type": "Delivery"}
    be = breakeven_price(row)
    assert be > 1000
    assert abs(round_trip("Delivery", 1000, be, 10)["net_pnl"]) < 1.0  # selling there leaves ~zero


def test_portfolio_recovery():
    t = build_table([{"tradingsymbol": "A", "exchange": "NSE", "quantity": 1000, "average_price": 100.0,
                      "last_price": 80.0, "close_price": 80.0, "instrument_token": "k1"},
                     {"tradingsymbol": "B", "exchange": "NSE", "quantity": 1000, "average_price": 100.0,
                      "last_price": 110.0, "close_price": 110.0, "instrument_token": "k2"}], [], [])
    rec = recovery_table(t)
    a = rec.set_index("symbol").loc["A"]
    assert math.isclose(a["rise_needed_pct"], 25.0) and a["rise_needed_net_pct"] > 25.0
    p = portfolio_recovery(rec)
    assert p["losers"] == 1 and p["losers_pct"] > 25.0
    assert 5.26 < p["all_pct"] < 6  # 190k value vs 200k cost, plus charges


def test_rsi_extremes():
    assert rsi(pd.Series(range(1, 40), dtype=float)) == 100.0
    assert rsi(pd.Series(range(40, 1, -1), dtype=float)) < 5


def test_outlook_needs_history():
    assert outlook(synthetic_candles([100.0] * 20)) is None


def test_outlook_range_and_lean():
    up = [100 * (1.01 ** i) for i in range(80)]
    o = outlook(synthetic_candles(up), days=5)
    assert o.low < o.ltp < o.high
    assert o.lean == "Up" and o.centre_pct > 0
    # The lean never moves the middle by more than half a typical move.
    assert o.centre_pct <= 0.5 * o.move_pct + 1e-9
    assert 0.5 < o.chance_above(o.ltp) < 1
    o10 = outlook(synthetic_candles(up), days=10)
    assert o10.move_pct > o.move_pct
    down = [100 * (1.004 ** i) for i in range(50)]
    for i in range(35):  # choppy fall: down two days, up one
        down.append(down[-1] * (0.99 if i % 3 else 1.01))
    o = outlook(synthetic_candles(down), days=5)
    assert o.lean == "Down" and o.centre_pct < 0


def test_oversold_fall_is_not_called_down():
    # A straight-line crash is oversold (RSI near 0), which offsets the downtrend.
    o = outlook(synthetic_candles([100 * (0.99 ** i) for i in range(80)]))
    assert o.lean == "Flat"
