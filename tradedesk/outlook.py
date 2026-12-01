"""Loss recovery maths and a short-term outlook built from price indicators.

Two questions, answered per stock and for the whole portfolio:

1. How much does the price have to rise to get back to even?  A fall of x% needs a
   rise of x / (1 - x) to recover (down 20% needs +25%, down 50% needs +100%).
   The "net" figure also covers the charges already paid on the buy and the charges
   you'd pay on the sell, so selling at that price leaves you at zero, not slightly
   below.

2. Where could the price be in the next few days?  The *width* of the range comes from
   how much the stock has actually moved lately (ATR, the average true range). The
   *lean* inside that range comes from four common indicators (trend vs 20/50-day
   averages, MACD, RSI, 10-day momentum), and is capped at half a typical move, because
   indicators are weak predictors over a few days. Treat it as "how far could this
   reasonably move", not as a forecast.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from .charges import round_trip

PRODUCT_FOR_TYPE = {"Delivery": "Delivery", "MTF": "MTF", "Intraday": "Intraday", "Position": "Delivery"}
LEAN_CAP = 0.5   # the indicator lean moves the middle of the range by at most half a typical move


# ---------------------------------------------------------------- getting back to even
def rise_needed_pct(current: float, target: float) -> float:
    """% rise from `current` to reach `target` (0 if already there)."""
    if current <= 0:
        return float("nan")
    return max(0.0, (target / current - 1) * 100)


def breakeven_price(row: dict, exchange: str = "NSE") -> float:
    """Sell price at which selling the whole holding leaves zero profit after buy and sell charges.

    MTF interest already paid is not known here, so for MTF this is a floor.
    """
    qty, avg = int(row["qty"]), float(row["avg_price"])
    if qty <= 0 or avg <= 0:
        return avg
    product = PRODUCT_FOR_TYPE.get(row.get("type"), "Delivery")
    price = avg
    for _ in range(4):  # sell charges depend on the sell price; this settles in 2–3 steps
        price = round_trip(product, avg, price, qty, exchange or "NSE")["breakeven_sell_price"]
    return price


def recovery_table(table: pd.DataFrame) -> pd.DataFrame:
    """Per holding: rise needed before and after charges."""
    rows = []
    for _, r in table.iterrows():
        be = breakeven_price(r.to_dict(), r.get("exchange") or "NSE")
        rows.append({"symbol": r["symbol"], "type": r["type"], "qty": r["qty"], "avg_price": r["avg_price"],
                     "ltp": r["ltp"], "pnl": r["pnl"], "pnl_pct": r["pnl_pct"], "breakeven": be,
                     "rise_needed_pct": rise_needed_pct(r["ltp"], r["avg_price"]),
                     "rise_needed_net_pct": rise_needed_pct(r["ltp"], be)})
    return pd.DataFrame(rows)


def portfolio_recovery(rec: pd.DataFrame) -> dict:
    """Whole-portfolio figures.

    all_pct: how much every stock would have to rise (by the same %) for the total to break even
             after charges. 0 if the portfolio is already in profit overall.
    losers_pct: the same, counting only the stocks that are in loss.
    """
    if rec.empty:
        return {"value": 0.0, "breakeven_value": 0.0, "all_pct": 0.0, "losers_pct": 0.0, "losers": 0,
                "loss_amount": 0.0}
    value = float((rec["qty"] * rec["ltp"]).sum())
    be_value = float((rec["qty"] * rec["breakeven"]).sum())
    los = rec[rec["ltp"] < rec["breakeven"]]
    lv = float((los["qty"] * los["ltp"]).sum())
    lbe = float((los["qty"] * los["breakeven"]).sum())
    return {"value": value, "breakeven_value": be_value,
            "all_pct": rise_needed_pct(value, be_value) if value else 0.0,
            "losers_pct": rise_needed_pct(lv, lbe) if lv else 0.0,
            "losers": int(len(los)), "loss_amount": lbe - lv}


# ---------------------------------------------------------------- indicators
def candles_frame(candles: list[list]) -> pd.DataFrame:
    """Upstox candles ([time, open, high, low, close, volume, ...], oldest first) to a DataFrame."""
    if not candles:
        return pd.DataFrame(columns=["open", "high", "low", "close"])
    df = pd.DataFrame([c[1:5] for c in candles], columns=["open", "high", "low", "close"]).astype(float)
    return df


def rsi(close: pd.Series, n: int = 14) -> float | None:
    if len(close) <= n:
        return None
    d = close.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    loss = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    if loss == 0:
        return 100.0
    return 100 - 100 / (1 + gain / loss)


def macd(close: pd.Series) -> tuple[float, float] | None:
    """(MACD line, signal line) with the usual 12/26/9 settings."""
    if len(close) < 35:
        return None
    line = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    sig = line.ewm(span=9, adjust=False).mean()
    return float(line.iloc[-1]), float(sig.iloc[-1])


def atr(df: pd.DataFrame, n: int = 14) -> float | None:
    if len(df) <= n:
        return None
    prev = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1).max(axis=1)
    return float(tr.ewm(alpha=1 / n, adjust=False).mean().iloc[-1])


@dataclass
class Outlook:
    days: int
    ltp: float
    move_pct: float        # typical move over `days` (one standard deviation, %)
    centre_pct: float      # middle of the likely range (%), after the indicator lean
    low: float
    high: float
    score: int             # -4 (all bearish) … +4 (all bullish)
    lean: str              # "Up", "Down" or "Flat"
    signals: list[str] = field(default_factory=list)

    @property
    def low_pct(self) -> float:
        return (self.low / self.ltp - 1) * 100

    @property
    def high_pct(self) -> float:
        return (self.high / self.ltp - 1) * 100

    def chance_above(self, price: float) -> float:
        """Rough chance (0–1) the price is at or above `price` after `days`, assuming normal moves."""
        if self.move_pct <= 0:
            return 1.0 if price <= self.ltp else 0.0
        z = ((price / self.ltp - 1) * 100 - self.centre_pct) / self.move_pct
        return 0.5 * math.erfc(z / math.sqrt(2))


def outlook(candles: list[list], days: int = 5, ltp: float | None = None) -> Outlook | None:
    """Likely price range after `days` trading days, or None with too little history (< 35 days)."""
    df = candles_frame(candles)
    if len(df) < 35:
        return None
    close = df["close"]
    last = float(ltp or close.iloc[-1])
    signals, score = [], 0

    s20, s50 = close.tail(20).mean(), close.tail(50).mean() if len(close) >= 50 else None
    if s50 is not None and last > s20 > s50:
        score += 1
        signals.append(f"Uptrend: price above its 20-day (₹{s20:,.0f}) and 50-day (₹{s50:,.0f}) averages.")
    elif s50 is not None and last < s20 < s50:
        score -= 1
        signals.append(f"Downtrend: price below its 20-day (₹{s20:,.0f}) and 50-day (₹{s50:,.0f}) averages.")
    else:
        signals.append(f"No clear trend: price is between or around its 20-day (₹{s20:,.0f}) and 50-day averages.")

    m = macd(close)
    if m:
        line, sig = m
        if line > sig:
            score += 1
            signals.append("MACD is above its signal line: momentum is turning up.")
        else:
            score -= 1
            signals.append("MACD is below its signal line: momentum is turning down.")

    r = rsi(close)
    if r is not None:
        if r < 30:
            score += 1
            signals.append(f"RSI {r:.0f}: oversold, bounces are common from here.")
        elif r > 70:
            score -= 1
            signals.append(f"RSI {r:.0f}: overbought, pullbacks are common from here.")
        else:
            signals.append(f"RSI {r:.0f}: neutral.")

    mom = (close.iloc[-1] / close.iloc[-11] - 1) * 100 if len(close) > 11 else 0.0
    if mom > 3:
        score += 1
        signals.append(f"Up {mom:.1f}% over the last 10 days.")
    elif mom < -3:
        score -= 1
        signals.append(f"Down {abs(mom):.1f}% over the last 10 days.")

    a = atr(df) or 0.0
    # ATR is roughly 1.25x the daily standard deviation for normal moves; it grows with the square root of time.
    daily_sd_pct = a / last * 100 / 1.25 if last else 0.0
    move = daily_sd_pct * math.sqrt(days)
    centre = LEAN_CAP * move * score / 4
    lean = "Up" if score >= 2 else "Down" if score <= -2 else "Flat"
    low = last * (1 + (centre - move) / 100)
    high = last * (1 + (centre + move) / 100)
    signals.append(f"Typical daily move lately: about {daily_sd_pct:.1f}% (from the 14-day average true range).")
    return Outlook(days, last, move, centre, low, high, score, lean, signals)


def synthetic_candles(closes: list[float]) -> list[list]:
    """Turn a list of closes into candles (for sample data with no highs and lows)."""
    out, prev = [], None
    for i, c in enumerate(closes):
        o = prev if prev is not None else c
        out.append([i, o, max(o, c) * 1.006, min(o, c) * 0.994, c, 0])
        prev = c
    return out
