#!/usr/bin/env python3
"""Minute-bar premium chart for 7709 vs Synthetic NAV (660 KRW or Binance 2x)."""

from __future__ import annotations

import argparse
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from binance_data import (
    DEFAULT_SYMBOL as DEFAULT_BINANCE_SYMBOL,
    fetch_binance_anchor_closes,
    fetch_binance_minute_history,
)
from market_data import connect_ibkr, fetch_closes, fetch_minute_history

from read_7709_nav import (
    DEFAULT_CSV_DIR,
    DEFAULT_LOG_DIR,
    DEFAULT_UNDERLYING_TICKER,
    LEVERAGE_FACTOR,
    read_all_records,
)

DEFAULT_PRODUCT_TICKER = "7709.HK"
DEFAULT_OUTPUT = DEFAULT_LOG_DIR / "7709_minute_premium.html"
SIGNAL_KRW = "krw"
SIGNAL_BINANCE = "binance"

HKT = ZoneInfo("Asia/Hong_Kong")
KST = ZoneInfo("Asia/Seoul")

# Session clocks in local exchange time, then converted checks use HKT wall clock.
# KRX: 09:00–11:30 & 13:00–15:30 KST (= 08:00–10:30 & 12:00–14:30 HKT)
# HKEX: 09:30–12:00 & 13:00–16:00 HKT, plus closing auction ~16:00–16:10
KRX_MORNING = (time(8, 0), time(10, 30))  # HKT
KRX_AFTERNOON = (time(12, 0), time(14, 30))  # HKT
KRX_LUNCH = (time(10, 30), time(12, 0))  # HKT
HKEX_MORNING = (time(9, 30), time(12, 0))  # HKT
HKEX_AFTERNOON = (time(13, 0), time(16, 10))  # HKT incl. closing auction


def _in_window(t: time, start: time, end: time) -> bool:
    return start <= t < end


def is_krx_open(ts: datetime) -> bool:
    local = ts.astimezone(HKT)
    if local.weekday() >= 5:
        return False
    t = local.time()
    return _in_window(t, *KRX_MORNING) or _in_window(t, *KRX_AFTERNOON)


def is_hkex_open(ts: datetime) -> bool:
    local = ts.astimezone(HKT)
    if local.weekday() >= 5:
        return False
    t = local.time()
    return _in_window(t, *HKEX_MORNING) or _in_window(t, *HKEX_AFTERNOON)


def either_market_open(ts: datetime) -> bool:
    """Keep bar only when KRX and/or HKEX is in a continuous session."""
    return is_krx_open(ts) or is_hkex_open(ts)


def resolve_underlying_px(
    ts: datetime,
    asof_1m: float,
    anchor_closes: dict[date, float],
    *,
    signal: str,
) -> tuple[float, str]:
    """
    KRW signal: during KRX session/lunch use 1m; after close snap to daily close.
    Binance signal: always use 1m (24h); after KRX close still use live perp.
    """
    if signal == SIGNAL_BINANCE:
        return float(asof_1m), "1m"

    hkt = ts.astimezone(HKT)
    t = hkt.time()

    if is_krx_open(ts) or _in_window(t, *KRX_LUNCH):
        return float(asof_1m), "1m"

    kst_day = ts.astimezone(KST).date()
    candidates = [d for d in anchor_closes if d <= kst_day]
    if candidates:
        return float(anchor_closes[max(candidates)]), "daily"

    return float(asof_1m), "1m"


def filter_open_sessions(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    mask = [either_market_open(ts) for ts in df.index]
    return df.loc[mask]


def category_label(ts: datetime) -> str:
    return ts.astimezone(HKT).strftime("%m-%d %H:%M")


def previous_anchor_date(
    day: date,
    nav_dates: list[date],
    anchor_closes: dict[date, float],
) -> date | None:
    """Latest official NAV date strictly before `day` that has an underlying close."""
    candidates = [d for d in nav_dates if d < day and d in anchor_closes]
    return max(candidates) if candidates else None


def build_minute_premium(
    product_1m: pd.DataFrame,
    underlying_1m: pd.DataFrame,
    nav_by_date: dict[date, object],
    anchor_closes: dict[date, float],
    *,
    signal: str = SIGNAL_KRW,
) -> pd.DataFrame:
    nav_dates = sorted(nav_by_date)
    # Forward-fill underlying onto 7709 timeline (as-of merge in HKT).
    u = underlying_1m[["Close"]].rename(columns={"Close": "underlying_px"})
    p = product_1m[["Close"]].rename(columns={"Close": "product_hkd"})
    merged = pd.merge_asof(
        p.sort_index(),
        u.sort_index(),
        left_index=True,
        right_index=True,
        direction="backward",
    )

    rows: list[dict] = []
    for ts, row in merged.iterrows():
        day = ts.astimezone(HKT).date()
        anchor_date = previous_anchor_date(day, nav_dates, anchor_closes)
        if anchor_date is None:
            continue
        if pd.isna(row["product_hkd"]) or pd.isna(row["underlying_px"]):
            continue

        anchor_nav = float(nav_by_date[anchor_date].nav_per_unit)
        anchor_px = float(anchor_closes[anchor_date])
        underlying_px, underlying_source = resolve_underlying_px(
            ts, float(row["underlying_px"]), anchor_closes, signal=signal
        )
        levered_ret = (
            LEVERAGE_FACTOR * (underlying_px - anchor_px) / anchor_px
        )
        synthetic_nav = anchor_nav * (1 + levered_ret)
        product_px = float(row["product_hkd"])
        premium = (product_px - synthetic_nav) / synthetic_nav * 100

        rows.append(
            {
                "ts": ts,
                "product_hkd": product_px,
                "underlying_px": underlying_px,
                "underlying_source": underlying_source,
                "anchor_date": anchor_date,
                "anchor_nav": anchor_nav,
                "synthetic_nav": synthetic_nav,
                "premium_pct": premium,
            }
        )

    return pd.DataFrame(rows).set_index("ts")


def xlsx_premium_points(
    nav_by_date: dict[date, object],
    product_1m: pd.DataFrame,
) -> pd.DataFrame:
    """Official xlsx premium at last 7709 minute of that HKT day (≈ close)."""
    points: list[dict] = []
    for day, record in sorted(nav_by_date.items()):
        day_bars = product_1m[product_1m.index.map(lambda t: t.astimezone(HKT).date()) == day]
        if day_bars.empty:
            continue
        ts = day_bars.index[-1]
        points.append(
            {
                "ts": ts,
                "premium_pct": float(record.premium_discount_pct),
                "label": f"{day.isoformat()} xlsx {record.premium_discount_pct:+.2f}%",
            }
        )
    return pd.DataFrame(points)


def session_event_labels(days: list[date], categories: list[str]) -> dict[str, list[str]]:
    """Map session open/close times to nearest category labels (open-session axis)."""
    cat_set = set(categories)
    events: dict[str, list[str]] = {
        "KRX open (09:00 KST / 08:00 HKT)": [],
        "KRX close (15:30 KST / 14:30 HKT)": [],
        "HKEX open (09:30 HKT)": [],
        "HKEX close (16:00 HKT)": [],
    }
    specs = [
        ("KRX open (09:00 KST / 08:00 HKT)", time(8, 0)),
        ("KRX close (15:30 KST / 14:30 HKT)", time(14, 30)),
        ("HKEX open (09:30 HKT)", time(9, 30)),
        ("HKEX close (16:00 HKT)", time(16, 0)),
    ]
    for day in days:
        if day.weekday() >= 5:
            continue
        for name, t in specs:
            label = datetime.combine(day, t, tzinfo=HKT).strftime("%m-%d %H:%M")
            # HKEX close may land on last bar (e.g. 16:08) — snap to closest same-day label.
            if label in cat_set:
                events[name].append(label)
                continue
            same_day = [c for c in categories if c.startswith(day.strftime("%m-%d "))]
            if not same_day:
                continue
            target_minutes = t.hour * 60 + t.minute

            def dist(c: str) -> int:
                hh, mm = c.split(" ")[1].split(":")
                return abs(int(hh) * 60 + int(mm) - target_minutes)

            events[name].append(min(same_day, key=dist))
    return events


SESSION_COLORS = {
    "KRX open (09:00 KST / 08:00 HKT)": "#2ca02c",
    "KRX close (15:30 KST / 14:30 HKT)": "#1f7a1f",
    "HKEX open (09:30 HKT)": "#1f77b4",
    "HKEX close (16:00 HKT)": "#0b3d66",
}


def _series_with_day_breaks(
    minute_df: pd.DataFrame, column: str
) -> tuple[list[str], list[float | None]]:
    """Category x + y with None gaps between HKT days so lines don't bridge nights."""
    xs: list[str] = []
    ys: list[float | None] = []
    prev_day: date | None = None
    for ts, value in minute_df[column].items():
        day = ts.astimezone(HKT).date()
        label = category_label(ts)
        if prev_day is not None and day != prev_day:
            xs.append(f"gap-{prev_day.isoformat()}")
            ys.append(None)
        xs.append(label)
        ys.append(float(value))
        prev_day = day
    return xs, ys


def build_figure(
    minute_df: pd.DataFrame,
    xlsx_df: pd.DataFrame,
    session_events: dict[str, list[str]],
    nav_by_date: dict[date, object] | None = None,
    *,
    source_label: str = "ibkr",
) -> go.Figure:
    plot_df = minute_df.copy()
    plot_df["price_minus_nav"] = plot_df["product_hkd"] - plot_df["synthetic_nav"]

    cat_x = [category_label(ts) for ts in plot_df.index]
    prem_x, prem_y = _series_with_day_breaks(plot_df, "premium_pct")
    nav_x, nav_y = _series_with_day_breaks(plot_df, "synthetic_nav")
    px_x, px_y = _series_with_day_breaks(plot_df, "product_hkd")
    diff_x, diff_y = _series_with_day_breaks(plot_df, "price_minus_nav")
    # Bar colors: premium (price > NAV) green-ish, discount red-ish
    diff_colors = [
        "#4c78a8" if (v is not None and v >= 0) else "#c44e52" for v in diff_y
    ]

    def xlsx_category_labels() -> list[str]:
        labels: list[str] = []
        for ts in xlsx_df["ts"]:
            label = category_label(ts)
            if label in cat_x:
                labels.append(label)
                continue
            day = ts.astimezone(HKT).date()
            same = [c for c in cat_x if c.startswith(day.strftime("%m-%d "))]
            labels.append(same[-1] if same else label)
        return labels

    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.30, 0.28, 0.22, 0.20],
        vertical_spacing=0.06,
        subplot_titles=(
            "Premium vs Synthetic NAV (%)",
            "Synthetic NAV vs market price (HKD)",
            "Price − Synthetic NAV (HKD)",
            "7709 price (HKD)",
        ),
    )

    fig.add_trace(
        go.Scatter(
            x=prem_x,
            y=prem_y,
            mode="lines",
            name=f"Premium ({source_label})",
            line=dict(width=1.2, color="#c44e52"),
            connectgaps=False,
            hovertemplate="%{x}<br>premium=%{y:.2f}%<extra></extra>",
            legendgroup="premium",
        ),
        row=1,
        col=1,
    )

    xlsx_labels: list[str] = []
    if not xlsx_df.empty:
        xlsx_labels = xlsx_category_labels()
        fig.add_trace(
            go.Scatter(
                x=xlsx_labels,
                y=xlsx_df["premium_pct"],
                mode="markers+text",
                name="xlsx premium",
                marker=dict(size=11, color="#222222", symbol="circle"),
                text=[f"{v:+.1f}%" for v in xlsx_df["premium_pct"]],
                textposition="top center",
                textfont=dict(size=10),
                hovertemplate="%{x}<br>xlsx premium=%{y:.2f}%<extra></extra>",
                legendgroup="xlsx",
            ),
            row=1,
            col=1,
        )

    fig.add_hline(y=0, line_width=1, line_dash="dot", line_color="#888888", row=1, col=1)

    # Panel 2: Synthetic NAV + market price
    fig.add_trace(
        go.Scatter(
            x=nav_x,
            y=nav_y,
            mode="lines",
            name="Synthetic NAV",
            line=dict(width=1.4, color="#e45756"),
            connectgaps=False,
            hovertemplate="%{x}<br>synthetic NAV=%{y:.4f}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=px_x,
            y=px_y,
            mode="lines",
            name="7709 price",
            line=dict(width=1.1, color="#4c78a8"),
            connectgaps=False,
            hovertemplate="%{x}<br>price=%{y:.2f}<extra></extra>",
            legendgroup="levels",
        ),
        row=2,
        col=1,
    )

    # Official EOD NAV dots on the synthetic NAV panel
    if nav_by_date is not None and xlsx_labels:
        official_navs = []
        for ts in xlsx_df["ts"]:
            day = ts.astimezone(HKT).date()
            record = nav_by_date.get(day)
            official_navs.append(float(record.nav_per_unit) if record else None)
        fig.add_trace(
            go.Scatter(
                x=xlsx_labels,
                y=official_navs,
                mode="markers+text",
                name="xlsx NAV",
                marker=dict(size=10, color="#222222", symbol="diamond"),
                text=[f"{v:.1f}" if v is not None else "" for v in official_navs],
                textposition="bottom center",
                textfont=dict(size=9),
                hovertemplate="%{x}<br>xlsx NAV=%{y:.4f}<extra></extra>",
                legendgroup="xlsx",
            ),
            row=2,
            col=1,
        )

    # Panel 3: absolute gap as bars (price − Synthetic NAV)
    fig.add_trace(
        go.Bar(
            x=diff_x,
            y=diff_y,
            name="Price − Syn NAV",
            marker_color=diff_colors,
            marker_line_width=0,
            hovertemplate="%{x}<br>price−NAV=%{y:.2f} HKD<extra></extra>",
            legendgroup="diff",
        ),
        row=3,
        col=1,
    )
    fig.add_hline(y=0, line_width=1, line_dash="dot", line_color="#888888", row=3, col=1)

    # EOD absolute gap dots from xlsx (official close − official NAV)
    if nav_by_date is not None and not xlsx_df.empty and xlsx_labels:
        eod_gaps = []
        for ts, prem in zip(xlsx_df["ts"], xlsx_df["premium_pct"]):
            day = ts.astimezone(HKT).date()
            record = nav_by_date.get(day)
            if record is None:
                eod_gaps.append(None)
                continue
            # Recover approximate EOD price from official premium definition
            nav = float(record.nav_per_unit)
            eod_gaps.append(nav * float(prem) / 100.0)
        fig.add_trace(
            go.Scatter(
                x=xlsx_labels,
                y=eod_gaps,
                mode="markers",
                name="xlsx price−NAV",
                marker=dict(size=9, color="#222222", symbol="circle"),
                hovertemplate="%{x}<br>xlsx price−NAV≈%{y:.2f}<extra></extra>",
                legendgroup="xlsx",
            ),
            row=3,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=px_x,
            y=px_y,
            mode="lines",
            name="7709 price",
            line=dict(width=1.1, color="#4c78a8"),
            connectgaps=False,
            showlegend=False,
            hovertemplate="%{x}<br>price=%{y:.2f}<extra></extra>",
        ),
        row=4,
        col=1,
    )

    for label, cats in session_events.items():
        color = SESSION_COLORS[label]
        # Session guides only — keep out of legend to avoid header clutter.
        for cat in cats:
            fig.add_vline(
                x=cat,
                line_width=1,
                line_dash="dash",
                line_color=color,
                opacity=0.45,
                row="all",
                col=1,
            )

    t0 = plot_df.index.min()
    t1 = plot_df.index.max()
    signal_tag = "Binance" if "binance" in source_label.lower() else "660"
    subtitle = (
        f"source={source_label} · "
        f"{t0.strftime('%Y-%m-%d')} → {t1.strftime('%Y-%m-%d')} · "
        f"Syn NAV = prior NAV × (1+{LEVERAGE_FACTOR}×{signal_tag}) · "
        "open sessions only · green=KRX · blue=HKEX"
    )

    fig.update_layout(
        title=dict(
            text="7709 minute premium & Synthetic NAV",
            x=0.01,
            xanchor="left",
            y=0.995,
            yanchor="top",
            font=dict(size=18),
        ),
        template="plotly_white",
        height=1200,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.08,
            x=0,
            xanchor="left",
            font=dict(size=11),
            bgcolor="rgba(255,255,255,0.9)",
            borderwidth=0,
            tracegroupgap=8,
        ),
        hovermode="x unified",
        margin=dict(l=70, r=40, t=90, b=150),
        barmode="relative",
        bargap=0,
    )
    # Subtitle under the main title (do not replace subplot-title annotations).
    fig.add_annotation(
        text=subtitle,
        xref="paper",
        yref="paper",
        x=0,
        y=1.045,
        xanchor="left",
        yanchor="bottom",
        showarrow=False,
        font=dict(size=11, color="#555555"),
        align="left",
    )
    fig.update_yaxes(title_text="Premium (%)", row=1, col=1, zeroline=False)
    fig.update_yaxes(title_text="HKD", row=2, col=1)
    fig.update_yaxes(title_text="HKD", row=3, col=1, zeroline=False)
    fig.update_yaxes(title_text="HKD", row=4, col=1)
    fig.update_xaxes(
        title_text="Time (HKT) — closed periods skipped",
        type="category",
        categoryorder="array",
        categoryarray=prem_x,
        row=4,
        col=1,
    )
    tickvals = prem_x[::45]
    fig.update_xaxes(tickmode="array", tickvals=tickvals, tickangle=-45, row=4, col=1)
    return fig


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot minute-bar 7709 premium vs Synthetic NAV (IBKR / Binance)"
    )
    parser.add_argument("--csv-dir", type=Path, default=DEFAULT_CSV_DIR)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--period",
        default="14d",
        help="1m history period (e.g. 7d, 14d, 21d)",
    )
    parser.add_argument("--product-ticker", default=DEFAULT_PRODUCT_TICKER)
    parser.add_argument("--underlying-ticker", default=DEFAULT_UNDERLYING_TICKER)
    parser.add_argument(
        "--signal",
        choices=(SIGNAL_KRW, SIGNAL_BINANCE),
        default=SIGNAL_KRW,
        help=(
            "Underlying return signal for Synthetic NAV: "
            f"'{SIGNAL_KRW}' = KRX 660 (default), "
            f"'{SIGNAL_BINANCE}' = Binance {DEFAULT_BINANCE_SYMBOL}"
        ),
    )
    parser.add_argument(
        "--binance-symbol",
        default=DEFAULT_BINANCE_SYMBOL,
        help=f"Binance USDT-M symbol when --signal binance (default: {DEFAULT_BINANCE_SYMBOL})",
    )
    parser.add_argument(
        "--refresh-binance",
        action="store_true",
        help="Force refresh Binance 1m cache",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.output is None:
        suffix = "binance" if args.signal == SIGNAL_BINANCE else "krw"
        args.output = DEFAULT_LOG_DIR / f"7709_minute_premium_{suffix}.html"
        # Keep old default path for krw so existing docs still work.
        if args.signal == SIGNAL_KRW:
            args.output = DEFAULT_OUTPUT

    records = sorted(read_all_records(args.csv_dir), key=lambda r: r.trade_date)
    if not records:
        raise SystemExit("No xlsx records found")

    nav_by_date = {r.trade_date: r for r in records}
    trade_dates = [r.trade_date for r in records]

    print("Connecting to IBKR for 7709 1m bars...")
    ib = connect_ibkr()
    try:
        product_1m, _ = fetch_minute_history(
            args.product_ticker, period=args.period, ib=ib
        )
        if args.signal == SIGNAL_KRW:
            print(
                f"Fetching KRW closes + 1m for {args.underlying_ticker}..."
            )
            anchor_closes = fetch_closes(
                args.underlying_ticker, trade_dates, ib=ib
            )
            underlying_1m, _ = fetch_minute_history(
                args.underlying_ticker, period=args.period, ib=ib
            )
            source_label = "ibkr:660"
        else:
            print(
                f"Fetching Binance {args.binance_symbol} "
                f"anchor closes @ KRX close + 1m ({args.period})..."
            )
            # Product 1m still needs IBKR; disconnect before long Binance pull.
            underlying_1m = None
            anchor_closes = None
            source_label = f"binance:{args.binance_symbol}"
    finally:
        ib.disconnect()

    if args.signal == SIGNAL_BINANCE:
        anchor_closes = fetch_binance_anchor_closes(
            trade_dates, symbol=args.binance_symbol
        )
        underlying_1m = fetch_binance_minute_history(
            period=args.period,
            symbol=args.binance_symbol,
            refresh=args.refresh_binance,
        )
        if underlying_1m.empty:
            raise SystemExit("No Binance 1m bars returned")

    assert underlying_1m is not None and anchor_closes is not None

    minute_df = build_minute_premium(
        product_1m,
        underlying_1m,
        nav_by_date,
        anchor_closes,
        signal=args.signal,
    )
    before = len(minute_df)
    minute_df = filter_open_sessions(minute_df)
    if minute_df.empty:
        raise SystemExit("No minute premium rows in open sessions")

    xlsx_df = xlsx_premium_points(nav_by_date, filter_open_sessions(product_1m))
    days = sorted({ts.astimezone(HKT).date() for ts in minute_df.index})
    categories = [category_label(ts) for ts in minute_df.index]
    session_events = session_event_labels(days, categories)

    fig = build_figure(
        minute_df,
        xlsx_df,
        session_events,
        nav_by_date,
        source_label=source_label,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(args.output, include_plotlyjs="cdn")
    print(f"open {args.output}")
    print(
        f"signal={args.signal} | Minute points: {len(minute_df)} "
        f"(filtered from {before}; skipped {before - len(minute_df)} "
        f"closed-session bars) | xlsx dots: {len(xlsx_df)} | "
        f"range: {minute_df.index.min()} → {minute_df.index.max()}"
    )
    print(
        f"Premium range: {minute_df['premium_pct'].min():+.2f}% "
        f"→ {minute_df['premium_pct'].max():+.2f}%"
    )


if __name__ == "__main__":
    main()
