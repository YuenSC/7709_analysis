#!/usr/bin/env python3
"""Compare CSOP iNAV (Timescale) vs Synthetic NAV (official NAV + 660 KRW 2x).

Requires Doppler env ``DATABASE_URL_TSDB_MARKET``:

    doppler run -- uv run python compare_inav_synthetic.py --period 21d

IBKR is used for 1m / daily 660 unless ``--cache-only`` (uses ``data/cache/ibkr``
+ 660 closes from ``logs/7709_nav_table.csv``).
"""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from db import connect_tsdb
from market_data import connect_ibkr, fetch_closes, fetch_minute_history, load_cache, cache_path
from plot_minute_premium import build_minute_premium, filter_open_sessions
from read_7709_nav import (
    DEFAULT_CSV_DIR,
    DEFAULT_LOG_DIR,
    DEFAULT_UNDERLYING_TICKER,
    format_table,
    read_all_records,
)

DEFAULT_PRODUCT_TICKER = "7709.HK"
DEFAULT_INAV_SYMBOL = "HK.7709"
DEFAULT_OUTPUT = DEFAULT_LOG_DIR / "7709_inav_vs_synthetic.html"
DEFAULT_NAV_CSV = DEFAULT_LOG_DIR / "7709_nav_table.csv"
HKT = ZoneInfo("Asia/Hong_Kong")


def fetch_inav_snapshots(
    symbol: str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> pd.DataFrame:
    """Load iNAV ticks; return HKT-indexed frame with inav / market_price."""
    clauses = ["symbol = %s"]
    params: list[object] = [symbol]
    if start is not None:
        clauses.append("ts >= %s")
        params.append(start)
    if end is not None:
        clauses.append("ts <= %s")
        params.append(end)

    sql = f"""
        SELECT ts, emit_ts, inav, market_price, currency, source,
               inav_date, inav_time, market_price_time
        FROM etf_inav_snapshots
        WHERE {" AND ".join(clauses)}
        ORDER BY ts, emit_ts
    """
    with connect_tsdb() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [d.name for d in cur.description]
            rows = cur.fetchall()
    df = pd.DataFrame(rows, columns=cols)

    if df.empty:
        return df

    df["ts"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(HKT)
    df = df.set_index("ts").sort_index()
    # Collapse multi-emit same-second rows: keep last emit.
    df = df[~df.index.duplicated(keep="last")]
    return df


def resample_inav_1m(inav: pd.DataFrame) -> pd.DataFrame:
    """Last iNAV / market_price in each minute (HKT)."""
    if inav.empty:
        return inav
    out = (
        inav[["inav", "market_price"]]
        .resample("1min")
        .last()
        .dropna(subset=["inav"])
    )
    out = out.rename(columns={"inav": "csop_inav", "market_price": "inav_feed_px"})
    return out


def load_krw_closes_from_nav_csv(path: Path) -> dict[date, float]:
    """Offline fallback: 660 KRW closes from ``read_7709_nav`` CSV export."""
    if not path.is_file():
        raise SystemExit(f"Missing {path}; run read_7709_nav.py or drop --cache-only")
    closes: dict[date, float] = {}
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            raw = (row.get("660收(KRW)") or "").strip()
            if raw in ("", "n/a", "—"):
                continue
            d = date.fromisoformat(row["日期"])
            closes[d] = float(raw.replace(",", ""))
    return closes


def load_1m_cache(ticker: str, period: str) -> pd.DataFrame:
    path = cache_path(ticker, resolution="1m", period=period)
    cached = load_cache(path)
    if cached is None or cached.empty:
        raise SystemExit(
            f"No cache for {ticker} period={period} at {path}. "
            "Run with IBKR up, or change --period."
        )
    return cached


def align_compare(
    synthetic_1m: pd.DataFrame,
    inav_1m: pd.DataFrame,
) -> pd.DataFrame:
    """Inner-join on minute timestamps (both HKT)."""
    syn = synthetic_1m.copy()
    if syn.index.tz is None:
        syn.index = syn.index.tz_localize(HKT)
    else:
        syn.index = syn.index.tz_convert(HKT)

    inv = inav_1m.copy()
    if inv.index.tz is None:
        inv.index = inv.index.tz_localize(HKT)
    else:
        inv.index = inv.index.tz_convert(HKT)

    # Floor both to minute for join stability.
    syn.index = syn.index.floor("min")
    inv.index = inv.index.floor("min")
    syn = syn[~syn.index.duplicated(keep="last")]
    inv = inv[~inv.index.duplicated(keep="last")]

    joined = syn.join(inv, how="inner")
    joined["diff_hkd"] = joined["synthetic_nav"] - joined["csop_inav"]
    joined["diff_pct"] = joined["diff_hkd"] / joined["csop_inav"] * 100
    joined["prem_vs_syn"] = (
        (joined["product_hkd"] - joined["synthetic_nav"]) / joined["synthetic_nav"] * 100
    )
    joined["prem_vs_inav"] = (
        (joined["product_hkd"] - joined["csop_inav"]) / joined["csop_inav"] * 100
    )
    return joined


def build_daily_vs_official(
    joined: pd.DataFrame,
    nav_by_date: dict[date, object],
) -> pd.DataFrame:
    """EOD Syn / iNAV vs same-day official xlsx NAV.

    Syn at day T close uses prior official NAV + T's 660 move — the same
    estimator as ``live_premium.py --validate``. iNAV is the last open-session
    CSOP snapshot that day.
    """
    if joined.empty:
        return pd.DataFrame()

    rows: list[dict] = []
    days = sorted({ts.astimezone(HKT).date() for ts in joined.index})
    for day in days:
        if day not in nav_by_date:
            continue
        day_bars = joined[
            joined.index.map(lambda t: t.astimezone(HKT).date()) == day
        ]
        if day_bars.empty:
            continue
        last = day_bars.iloc[-1]
        official = float(nav_by_date[day].nav_per_unit)
        syn = float(last["synthetic_nav"])
        inav = float(last["csop_inav"])
        px = float(last["product_hkd"])
        err_syn = (syn - official) / official * 100
        err_inav = (inav - official) / official * 100
        closer = (
            "syn"
            if abs(err_syn) < abs(err_inav)
            else ("inav" if abs(err_inav) < abs(err_syn) else "tie")
        )
        rows.append(
            {
                "date": day,
                "asof": last.name.astimezone(HKT),
                "official_nav": official,
                "synthetic_nav": syn,
                "csop_inav": inav,
                "product_hkd": px,
                "err_syn_pct": err_syn,
                "err_inav_pct": err_inav,
                "abs_err_syn_pct": abs(err_syn),
                "abs_err_inav_pct": abs(err_inav),
                "closer": closer,
            }
        )
    return pd.DataFrame(rows)


def summarize_daily_vs_official(daily: pd.DataFrame) -> str:
    if daily.empty:
        return "No days with official NAV + EOD Syn/iNAV overlap."

    mae_syn = daily["abs_err_syn_pct"].mean()
    mae_inav = daily["abs_err_inav_pct"].mean()
    med_syn = daily["abs_err_syn_pct"].median()
    med_inav = daily["abs_err_inav_pct"].median()
    n_syn = int((daily["closer"] == "syn").sum())
    n_inav = int((daily["closer"] == "inav").sum())
    n_tie = int((daily["closer"] == "tie").sum())
    winner = (
        "Synthetic"
        if mae_syn < mae_inav
        else ("iNAV" if mae_inav < mae_syn else "tie")
    )

    columns = [
        ("Date", "left"),
        ("Official", "right"),
        ("Syn EOD", "right"),
        ("iNAV EOD", "right"),
        ("Syn err%", "right"),
        ("iNAV err%", "right"),
        ("Closer", "left"),
    ]
    table_rows: list[list[str]] = []
    for _, r in daily.iterrows():
        table_rows.append(
            [
                r["date"].isoformat(),
                f"{r['official_nav']:.4f}",
                f"{r['synthetic_nav']:.4f}",
                f"{r['csop_inav']:.4f}",
                f"{r['err_syn_pct']:+.2f}",
                f"{r['err_inav_pct']:+.2f}",
                r["closer"],
            ]
        )

    lines = [
        "EOD vs official NAV (xlsx) — lower |error| is better",
        f"Days: {len(daily)}",
        f"MAE |Syn−Official|/Official:  {mae_syn:.3f}%  (median {med_syn:.3f}%)",
        f"MAE |iNAV−Official|/Official: {mae_inav:.3f}%  (median {med_inav:.3f}%)",
        f"Closer days: Syn={n_syn}  iNAV={n_inav}  tie={n_tie}",
        f"Lower overall MAE: {winner}",
        "",
        format_table(columns, table_rows),
    ]
    return "\n".join(lines)


def summarize(df: pd.DataFrame) -> str:
    if df.empty:
        return "No overlapping minute bars."

    abs_err = df["diff_pct"].abs()
    lines = [
        "iNAV vs Synthetic NAV (aligned 1m, open sessions)",
        f"Points: {len(df):,}  |  {df.index.min()} → {df.index.max()}",
        f"MAE |Syn−iNAV|/iNAV: {abs_err.mean():.3f}%",
        f"Median abs: {abs_err.median():.3f}%",
        f"Mean bias (Syn−iNAV)/iNAV: {df['diff_pct'].mean():+.3f}%",
        f"Corr(Syn, iNAV): {df['synthetic_nav'].corr(df['csop_inav']):.6f}",
        f"|diff| < 0.5%: {(abs_err < 0.5).mean() * 100:.1f}% of minutes",
        f"|diff| < 1.0%: {(abs_err < 1.0).mean() * 100:.1f}% of minutes",
        f"|diff| < 2.0%: {(abs_err < 2.0).mean() * 100:.1f}% of minutes",
        f"Max |diff|: {abs_err.max():.2f}% at {abs_err.idxmax()}",
        "",
        "By HKT day (MAE %):",
    ]
    daily = (
        df.assign(day=df.index.map(lambda t: t.astimezone(HKT).date()))
        .groupby("day")["diff_pct"]
        .agg(lambda s: s.abs().mean())
        .sort_index()
    )
    for d, mae in daily.items():
        mark = "  ***" if mae >= 2.0 else ""
        lines.append(f"  {d}: {mae:.3f}%{mark}")
    return "\n".join(lines)


def build_figure(df: pd.DataFrame, daily: pd.DataFrame) -> go.Figure:
    labels = [ts.astimezone(HKT).strftime("%m-%d %H:%M") for ts in df.index]
    chart1_custom = list(
        zip(
            df["synthetic_nav"].to_numpy(),
            df["csop_inav"].to_numpy(),
            df["product_hkd"].to_numpy(),
            df["diff_pct"].to_numpy(),
        )
    )
    mae_syn = daily["abs_err_syn_pct"].mean() if not daily.empty else float("nan")
    mae_inav = daily["abs_err_inav_pct"].mean() if not daily.empty else float("nan")

    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=False,
        vertical_spacing=0.055,
        subplot_titles=(
            "Minute: Synthetic NAV vs CSOP iNAV vs official EOD NAV (HKD)",
            "(Syn − iNAV) / iNAV (%)",
            "Premium vs Syn vs premium vs iNAV (%)",
            "EOD |error| vs official NAV (%) — lower is better",
        ),
        row_heights=[0.34, 0.2, 0.2, 0.26],
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["synthetic_nav"],
            name="Synthetic NAV",
            line=dict(width=1.4, color="#4c72b0"),
            customdata=chart1_custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Synthetic NAV: <b>%{customdata[0]:.4f}</b> HKD<br>"
                "CSOP iNAV:     <b>%{customdata[1]:.4f}</b> HKD<br>"
                "7709 last:     %{customdata[2]:.4f} HKD<br>"
                "Syn − iNAV:    %{customdata[3]:+.3f}%<extra></extra>"
            ),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["csop_inav"],
            name="CSOP iNAV",
            line=dict(width=1.2, color="#dd8452"),
            customdata=chart1_custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Synthetic NAV: <b>%{customdata[0]:.4f}</b> HKD<br>"
                "CSOP iNAV:     <b>%{customdata[1]:.4f}</b> HKD<br>"
                "7709 last:     %{customdata[2]:.4f} HKD<br>"
                "Syn − iNAV:    %{customdata[3]:+.3f}%<extra></extra>"
            ),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["product_hkd"],
            name="7709 last",
            line=dict(width=1.0, color="#55a868", dash="dot"),
            opacity=0.7,
            customdata=chart1_custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Synthetic NAV: <b>%{customdata[0]:.4f}</b> HKD<br>"
                "CSOP iNAV:     <b>%{customdata[1]:.4f}</b> HKD<br>"
                "7709 last:     %{customdata[2]:.4f} HKD<br>"
                "Syn − iNAV:    %{customdata[3]:+.3f}%<extra></extra>"
            ),
        ),
        row=1,
        col=1,
    )
    if not daily.empty:
        off_x = [
            r["asof"].astimezone(HKT).strftime("%m-%d %H:%M") for _, r in daily.iterrows()
        ]
        off_custom = list(
            zip(
                daily["official_nav"],
                daily["synthetic_nav"],
                daily["csop_inav"],
                daily["err_syn_pct"],
                daily["err_inav_pct"],
            )
        )
        fig.add_trace(
            go.Scatter(
                x=off_x,
                y=daily["official_nav"],
                name="Official NAV (EOD)",
                mode="markers",
                marker=dict(size=10, symbol="diamond", color="#222"),
                customdata=off_custom,
                hovertemplate=(
                    "<b>%{x}</b> official EOD<br>"
                    "Official: <b>%{customdata[0]:.4f}</b><br>"
                    "Syn EOD:  %{customdata[1]:.4f}  (%{customdata[3]:+.2f}%)<br>"
                    "iNAV EOD: %{customdata[2]:.4f}  (%{customdata[4]:+.2f}%)"
                    "<extra></extra>"
                ),
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["diff_pct"],
            name="(Syn−iNAV)%",
            line=dict(width=1.0, color="#c44e52"),
            hovertemplate="<b>%{x}</b><br>(Syn − iNAV): <b>%{y:+.3f}%</b><extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_hline(y=0, line_width=1, line_dash="dot", row=2, col=1)
    prem_custom = list(
        zip(df["prem_vs_syn"].to_numpy(), df["prem_vs_inav"].to_numpy())
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["prem_vs_syn"],
            name="Prem vs Syn",
            line=dict(width=1.0, color="#4c72b0"),
            customdata=prem_custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Prem vs Syn:  <b>%{customdata[0]:+.3f}%</b><br>"
                "Prem vs iNAV: <b>%{customdata[1]:+.3f}%</b><extra></extra>"
            ),
        ),
        row=3,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=df["prem_vs_inav"],
            name="Prem vs iNAV",
            line=dict(width=1.0, color="#dd8452"),
            customdata=prem_custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Prem vs Syn:  <b>%{customdata[0]:+.3f}%</b><br>"
                "Prem vs iNAV: <b>%{customdata[1]:+.3f}%</b><extra></extra>"
            ),
        ),
        row=3,
        col=1,
    )
    fig.add_hline(y=0, line_width=1, line_dash="dot", row=3, col=1)

    if not daily.empty:
        day_labels = [d.isoformat() for d in daily["date"]]
        fig.add_trace(
            go.Bar(
                x=day_labels,
                y=daily["abs_err_syn_pct"],
                name="|Syn−Official| %",
                marker_color="#4c72b0",
                hovertemplate="%{x}<br>|Syn−Official|: <b>%{y:.3f}%</b><extra></extra>",
            ),
            row=4,
            col=1,
        )
        fig.add_trace(
            go.Bar(
                x=day_labels,
                y=daily["abs_err_inav_pct"],
                name="|iNAV−Official| %",
                marker_color="#dd8452",
                hovertemplate="%{x}<br>|iNAV−Official|: <b>%{y:.3f}%</b><extra></extra>",
            ),
            row=4,
            col=1,
        )
        fig.update_layout(barmode="group")

    title_bits = [
        "7709: Synthetic vs CSOP iNAV vs official NAV",
        f"1m Syn↔iNAV MAE {df['diff_pct'].abs().mean():.2f}%",
    ]
    if not daily.empty:
        title_bits.append(
            f"EOD MAE vs official  Syn {mae_syn:.2f}% / iNAV {mae_inav:.2f}%"
        )
    fig.update_layout(
        title=" · ".join(title_bits),
        height=1100,
        legend=dict(orientation="h", yanchor="bottom", y=1.01),
        margin=dict(t=90),
        hovermode="closest",
        hoverlabel=dict(
            bgcolor="rgba(255,255,255,0.96)",
            bordercolor="#888",
            font=dict(size=13, family="ui-monospace, SFMono-Regular, Menlo, monospace"),
            align="left",
            namelength=-1,
        ),
    )
    fig.update_xaxes(
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikedash="dot",
        spikethickness=1,
        spikecolor="#999",
        row=1,
        col=1,
    )
    tickvals = labels[:: max(1, len(labels) // 20)]
    fig.update_xaxes(tickmode="array", tickvals=tickvals, tickangle=-45, row=3, col=1)
    fig.update_xaxes(tickangle=-45, row=4, col=1)
    fig.update_yaxes(title_text="HKD", row=1, col=1)
    fig.update_yaxes(title_text="%", row=4, col=1)
    return fig


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compare CSOP iNAV (DB) vs Synthetic NAV (660 KRW 2x)"
    )
    p.add_argument("--csv-dir", type=Path, default=DEFAULT_CSV_DIR)
    p.add_argument("--symbol", default=DEFAULT_INAV_SYMBOL, help="etf_inav_snapshots.symbol")
    p.add_argument("--product-ticker", default=DEFAULT_PRODUCT_TICKER)
    p.add_argument("--underlying-ticker", default=DEFAULT_UNDERLYING_TICKER)
    p.add_argument("--period", default="21d", help="IBKR/cache 1m period")
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument(
        "--cache-only",
        action="store_true",
        help="Use data/cache/ibkr 1m + logs/7709_nav_table.csv (no TWS)",
    )
    p.add_argument(
        "--nav-csv",
        type=Path,
        default=DEFAULT_NAV_CSV,
        help="NAV table CSV for --cache-only 660 closes",
    )
    p.add_argument(
        "--csv-out",
        type=Path,
        default=DEFAULT_LOG_DIR / "7709_inav_vs_synthetic.csv",
    )
    p.add_argument(
        "--daily-csv-out",
        type=Path,
        default=DEFAULT_LOG_DIR / "7709_inav_vs_official_daily.csv",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    records = sorted(read_all_records(args.csv_dir), key=lambda r: r.trade_date)
    if not records:
        raise SystemExit("No xlsx records found")
    nav_by_date = {r.trade_date: r for r in records}

    print(f"Fetching iNAV for {args.symbol} from Timescale…")
    inav_raw = fetch_inav_snapshots(args.symbol)
    if inav_raw.empty:
        raise SystemExit(f"No iNAV rows for symbol={args.symbol}")
    print(
        f"  ticks: {len(inav_raw):,}  |  "
        f"{inav_raw.index.min()} → {inav_raw.index.max()}"
    )
    inav_1m = resample_inav_1m(inav_raw)
    print(f"  1m bars: {len(inav_1m):,}")

    if args.cache_only:
        print(f"Loading 1m from cache (period={args.period})…")
        product_1m = load_1m_cache(args.product_ticker, args.period)
        underlying_1m = load_1m_cache(args.underlying_ticker, args.period)
        krw_closes = load_krw_closes_from_nav_csv(args.nav_csv)
        print(f"  660 daily closes from CSV: {len(krw_closes)} days")
    else:
        print("Connecting to IBKR…")
        ib = connect_ibkr()
        try:
            krw_closes = fetch_closes(
                args.underlying_ticker,
                [r.trade_date for r in records],
                ib=ib,
            )
            product_1m, pmeta = fetch_minute_history(
                args.product_ticker, period=args.period, ib=ib
            )
            underlying_1m, umeta = fetch_minute_history(
                args.underlying_ticker, period=args.period, ib=ib
            )
            print(
                f"  product cache={pmeta.get('from_cache')}  "
                f"underlying cache={umeta.get('from_cache')}"
            )
        finally:
            ib.disconnect()

    syn = build_minute_premium(product_1m, underlying_1m, nav_by_date, krw_closes)
    syn = filter_open_sessions(syn)
    if syn.empty:
        raise SystemExit("No synthetic minute rows")

    # Restrict iNAV to open sessions too (same filter on its index).
    inav_open = inav_1m.loc[[ts for ts in inav_1m.index if _is_open_ts(ts)]]
    joined = align_compare(syn, inav_open)
    if joined.empty:
        raise SystemExit("No overlapping Syn / iNAV minutes")

    report = summarize(joined)
    print(report)
    print()
    daily = build_daily_vs_official(joined, nav_by_date)
    print(summarize_daily_vs_official(daily))

    args.csv_out.parent.mkdir(parents=True, exist_ok=True)
    out_df = joined.reset_index(names="ts")
    out_df["ts"] = out_df["ts"].dt.tz_convert(HKT).dt.strftime("%Y-%m-%d %H:%M:%S")
    if "anchor_date" in out_df.columns:
        out_df["anchor_date"] = out_df["anchor_date"].astype(str)
    round_map = {
        "product_hkd": 4,
        "underlying_krw": 0,
        "anchor_nav": 4,
        "synthetic_nav": 4,
        "csop_inav": 4,
        "diff_hkd": 4,
        "diff_pct": 3,
        "prem_vs_syn": 3,
        "prem_vs_inav": 3,
    }
    for col, ndigits in round_map.items():
        if col in out_df.columns:
            out_df[col] = out_df[col].round(ndigits)
            if ndigits == 0:
                out_df[col] = out_df[col].astype("Int64")
    cols = [
        "ts",
        "product_hkd",
        "underlying_krw",
        "anchor_date",
        "anchor_nav",
        "synthetic_nav",
        "csop_inav",
        "diff_hkd",
        "diff_pct",
        "prem_vs_syn",
        "prem_vs_inav",
    ]
    out_df[[c for c in cols if c in out_df.columns]].to_csv(args.csv_out, index=False)

    if not daily.empty:
        daily_out = daily.copy()
        daily_out["date"] = daily_out["date"].astype(str)
        daily_out["asof"] = pd.to_datetime(daily_out["asof"]).dt.tz_convert(HKT).dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        for col, nd in {
            "official_nav": 4,
            "synthetic_nav": 4,
            "csop_inav": 4,
            "product_hkd": 4,
            "err_syn_pct": 3,
            "err_inav_pct": 3,
            "abs_err_syn_pct": 3,
            "abs_err_inav_pct": 3,
        }.items():
            daily_out[col] = daily_out[col].round(nd)
        daily_cols = [
            "date",
            "asof",
            "official_nav",
            "synthetic_nav",
            "csop_inav",
            "product_hkd",
            "err_syn_pct",
            "err_inav_pct",
            "abs_err_syn_pct",
            "abs_err_inav_pct",
            "closer",
        ]
        daily_out[daily_cols].to_csv(args.daily_csv_out, index=False)

    fig = build_figure(joined, daily)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(args.output, include_plotlyjs="cdn")
    print(f"open {args.csv_out.resolve()}")
    if not daily.empty:
        print(f"open {args.daily_csv_out.resolve()}")
    print(f"open {args.output.resolve()}")


def _is_open_ts(ts: datetime) -> bool:
    # Reuse plot filter via one-row frame.
    idx = pd.DatetimeIndex([ts])
    probe = pd.DataFrame({"x": [1.0]}, index=idx)
    return not filter_open_sessions(probe).empty


if __name__ == "__main__":
    main()
