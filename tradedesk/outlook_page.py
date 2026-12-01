"""Outlook page: rise needed to get back to even, and a likely price range for the next few days."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import demo, theme
from .outlook import outlook, portfolio_recovery, recovery_table, synthetic_candles


def _money(v: float, sign: bool = False) -> str:
    s = f"₹{abs(v):,.0f}"
    return (("+" if v > 0 else "−" if v < 0 else "") if sign else ("−" if v < 0 else "")) + s


def recovery_summary(table: pd.DataFrame) -> None:
    """Short block for the Portfolio page."""
    rec = recovery_table(table)
    p = portfolio_recovery(rec)
    if rec.empty:
        return
    st.subheader("Getting back to even")
    if p["all_pct"] > 0:
        head = (f"Your portfolio needs to rise about <b>{p['all_pct']:.1f}%</b> to break even after charges "
                f"(₹{p['breakeven_value'] - p['value']:,.0f} to recover).")
    else:
        head = "Your portfolio as a whole is above break-even after charges."
    if p["losers"]:
        n = p["losers"]
        head += (f" {'The one stock' if n == 1 else f'The {n} stocks'} in loss need{'s' if n == 1 else ''} about "
                 f"<b>{p['losers_pct']:.1f}%</b> on average.")
    st.markdown(f"<div class='td-panel'>{head}</div>", unsafe_allow_html=True)
    st.caption("A fall needs a bigger rise to recover: down 20% needs +25%, down 50% needs +100%. "
               "See the Outlook page for each stock.")


def render(table: pd.DataFrame, get_candles: Callable[[str], list], demo_mode: bool) -> None:
    if table.empty:
        st.info("Nothing open to look at.")
        return
    days = st.segmented_control("Look ahead", [3, 5, 10], default=5, format_func=lambda d: f"{d} trading days",
                                key="ol_days") or 5

    rec = recovery_table(table)
    p = portfolio_recovery(rec)
    rows, outlooks = [], {}
    for (_, r), (_, rr) in zip(table.iterrows(), rec.iterrows()):
        if demo_mode:
            cs = synthetic_candles(demo.candles(r["ltp"], 0.08 if r["pnl"] >= 0 else -0.06))
        else:
            cs = get_candles(r["instrument_key"]) if r["instrument_key"] else []
        o = outlook(cs, days, r["ltp"])
        outlooks[(r["symbol"], r["type"])] = o
        value = r["qty"] * r["ltp"]
        rows.append({
            "Stock": r["symbol"], "Type": r["type"], "P&L %": r["pnl_pct"],
            "Rise to break even": rr["rise_needed_net_pct"], "Break-even price": rr["breakeven"],
            "Price now": r["ltp"],
            "Lean": o.lean if o else "–",
            "Likely low": o.low if o else None, "Likely high": o.high if o else None,
            "Expected ₹": value * o.centre_pct / 100 if o else None,
            "Range ₹ low": value * o.low_pct / 100 if o else None,
            "Range ₹ high": value * o.high_pct / 100 if o else None,
            "Chance to break even": o.chance_above(rr["breakeven"]) * 100 if o and rr["rise_needed_net_pct"] > 0 else None,
        })
    df = pd.DataFrame(rows)

    exp = df["Expected ₹"].sum(skipna=True)
    lo, hi = df["Range ₹ low"].sum(skipna=True), df["Range ₹ high"].sum(skipna=True)
    theme.bar([("Rise to break even", f"{p['all_pct']:.1f}%" if p["all_pct"] > 0 else "In profit",
                "dn" if p["all_pct"] > 0 else "up"),
               ("To recover", _money(p["breakeven_value"] - p["value"]) if p["all_pct"] > 0 else "₹0", ""),
               (f"Middle estimate, {days} days", _money(exp, True), theme.updown(exp)),
               ("Likely range", f"{_money(lo, True)} to {_money(hi, True)}", "")])
    st.markdown(
        "<div class='td-panel'><b>This is an estimate, not advice.</b> The range is how far each stock has "
        "typically moved over this many days lately (about 2 times in 3 the price ends inside it). The lean "
        "comes from trend, MACD, RSI and momentum, and is kept small because these indicators are weak "
        "predictors over a few days. Results, news and the overall market can move a stock well outside it.</div>",
        unsafe_allow_html=True)

    st.subheader("Each stock")
    st.dataframe(
        df.drop(columns=["Range ₹ low", "Range ₹ high"]).style.format({
            "P&L %": "{:+.2f}%", "Rise to break even": lambda v: f"{v:.1f}%" if v > 0 else "In profit",
            "Break-even price": "₹{:,.2f}", "Price now": "₹{:,.2f}", "Likely low": "₹{:,.2f}",
            "Likely high": "₹{:,.2f}", "Expected ₹": lambda v: _money(v, True),
            "Chance to break even": "{:.0f}%"}, na_rep="–")
        .map(theme.color, subset=["P&L %", "Expected ₹"]),
        use_container_width=True, hide_index=True, column_config={"Stock": st.column_config.TextColumn(pinned=True)})
    st.caption("Break-even price includes the buy and sell charges (and pledge charges for MTF, but not MTF "
               "interest already paid). Chance to break even is the rough chance the price is at or above it "
               f"after {days} trading days.")

    chart = df.dropna(subset=["Likely low"])
    if not chart.empty:
        fig = go.Figure()
        for _, c in chart.iterrows():
            lo_pct = (c["Likely low"] / c["Price now"] - 1) * 100
            hi_pct = (c["Likely high"] / c["Price now"] - 1) * 100
            fig.add_trace(go.Scatter(x=[lo_pct, hi_pct], y=[c["Stock"]] * 2, mode="lines",
                                     line=dict(width=10, color="rgba(10,132,255,0.35)"), showlegend=False,
                                     hovertemplate=f"{c['Stock']}: %{{x:+.1f}}%<extra></extra>"))
            mid = (lo_pct + hi_pct) / 2
            fig.add_trace(go.Scatter(x=[mid], y=[c["Stock"]], mode="markers", showlegend=False,
                                     marker=dict(size=10, color=theme.GREEN if mid >= 0 else theme.RED),
                                     hovertemplate=f"Middle: {mid:+.1f}%<extra></extra>"))
            if c["Rise to break even"] > 0:
                fig.add_trace(go.Scatter(x=[c["Rise to break even"]], y=[c["Stock"]], mode="markers",
                                         showlegend=False, marker=dict(symbol="line-ns", size=16,
                                                                       line=dict(width=3, color=theme.RED)),
                                         hovertemplate=f"Break even: +{c['Rise to break even']:.1f}%<extra></extra>"))
        fig.add_vline(x=0, line_width=1, line_dash="dot")
        fig.update_layout(height=80 + 44 * len(chart), xaxis_title=f"Change from today's price over {days} days (%)",
                          yaxis_title="")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption("Blue bar: likely range. Dot: middle estimate. Red tick: the rise needed to break even.")

    st.subheader("Why each stock leans the way it does")
    for _, r in table.iterrows():
        o = outlooks.get((r["symbol"], r["type"]))
        with st.expander(f"{r['symbol']} · {o.lean if o else 'not enough history'}"):
            if not o:
                st.write("Needs at least 35 days of prices.")
                continue
            st.write(f"Likely in {days} trading days: ₹{o.low:,.2f} to ₹{o.high:,.2f} "
                     f"({o.low_pct:+.1f}% to {o.high_pct:+.1f}%), middle {o.centre_pct:+.1f}%.")
            for s in o.signals:
                st.markdown(f"- {s}")
