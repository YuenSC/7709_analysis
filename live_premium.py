#!/usr/bin/env python3
"""Live premium for 7709 using synthetic NAV from official NAV + 2x underlying.

Underlying *signal* can be KRX 660 (KRW) or Binance SKHYNIXUSDT perp.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from binance_data import (
    DEFAULT_SYMBOL as DEFAULT_BINANCE_SYMBOL,
    fetch_binance_anchor_closes,
    fetch_binance_last,
)
from market_data import connect_ibkr, fetch_closes, fetch_ibkr_last_bar
from read_7709_nav import (
    DEFAULT_CSV_DIR,
    DEFAULT_LOG_DIR,
    DEFAULT_UNDERLYING_TICKER,
    LEVERAGE_FACTOR,
    PRODUCT_CODE,
    PRODUCT_NAME,
    format_table,
    read_all_records,
    setup_logging,
)

DEFAULT_PRODUCT_TICKER = "7709.HK"
SIGNAL_KRW = "krw"
SIGNAL_BINANCE = "binance"
KST = ZoneInfo("Asia/Seoul")
HKT = ZoneInfo("Asia/Hong_Kong")
KRX_OPEN = time(9, 0)
KRX_CLOSE = time(15, 30)
HKEX_OPEN = time(9, 30)
HKEX_CLOSE = time(16, 0)


@dataclass(frozen=True)
class LiveQuote:
    price: float
    as_of: datetime
    source: str


@dataclass(frozen=True)
class SessionStatus:
    krx_open: bool
    hkex_open: bool
    now_kst: datetime
    now_hkt: datetime


@dataclass(frozen=True)
class SyntheticNavResult:
    anchor_date: date
    anchor_nav_hkd: float
    anchor_underlying_krw: float
    underlying_krw: float
    underlying_as_of: datetime
    underlying_source: str
    levered_return_pct: float
    synthetic_nav_hkd: float


def is_weekday(d: date) -> bool:
    return d.weekday() < 5


def is_krx_open(now_kst: datetime) -> bool:
    if not is_weekday(now_kst.date()):
        return False
    t = now_kst.time()
    return KRX_OPEN <= t < KRX_CLOSE


def is_hkex_open(now_hkt: datetime) -> bool:
    if not is_weekday(now_hkt.date()):
        return False
    t = now_hkt.time()
    return HKEX_OPEN <= t < HKEX_CLOSE


def session_status(now: datetime | None = None) -> SessionStatus:
    if now is None:
        now = datetime.now(tz=HKT)
    now_kst = now.astimezone(KST)
    now_hkt = now.astimezone(HKT)
    return SessionStatus(
        krx_open=is_krx_open(now_kst),
        hkex_open=is_hkex_open(now_hkt),
        now_kst=now_kst,
        now_hkt=now_hkt,
    )


def fetch_live_quote(
    ticker: str,
    *,
    session_tz: ZoneInfo,
    prefer_intraday: bool,
    ib=None,
) -> LiveQuote:
    price, as_of, source = fetch_ibkr_last_bar(
        ticker,
        prefer_intraday=prefer_intraday,
        session_tz=session_tz,
        ib=ib,
    )
    return LiveQuote(price=price, as_of=as_of, source=source)


def compute_synthetic_nav(
    anchor_nav_hkd: float,
    anchor_underlying_krw: float,
    current_underlying_krw: float,
) -> SyntheticNavResult:
    levered_return_pct = (
        LEVERAGE_FACTOR
        * (current_underlying_krw - anchor_underlying_krw)
        / anchor_underlying_krw
        * 100
    )
    synthetic_nav_hkd = anchor_nav_hkd * (1 + levered_return_pct / 100)
    return SyntheticNavResult(
        anchor_date=date.min,  # filled by caller
        anchor_nav_hkd=anchor_nav_hkd,
        anchor_underlying_krw=anchor_underlying_krw,
        underlying_krw=current_underlying_krw,
        underlying_as_of=datetime.min.replace(tzinfo=KST),
        underlying_source="",
        levered_return_pct=levered_return_pct,
        synthetic_nav_hkd=synthetic_nav_hkd,
    )


def underlying_is_stale(anchor_date: date, underlying_quote: LiveQuote, session: SessionStatus) -> bool:
    quote_date = underlying_quote.as_of.astimezone(KST).date()
    return quote_date < session.now_kst.date() and anchor_date < session.now_kst.date()


def premium_pct(market_price: float, reference_nav: float) -> float:
    return (market_price - reference_nav) / reference_nav * 100


def format_pct(value: float) -> str:
    return f"{value:+.2f}%"


def signal_labels(signal: str) -> tuple[str, str]:
    """Return (short_name, unit_hint) for report rows."""
    if signal == SIGNAL_BINANCE:
        return "Binance SKHYNIXUSDT", "USDT"
    return "660", "KRW"


def format_underlying_price(price: float, signal: str) -> str:
    if signal == SIGNAL_BINANCE:
        return f"{price:,.4f}"
    return f"{price:,.0f}"


def resolve_anchor_record(
    records: list,
    closes: dict[date, float],
    *,
    label: str,
):
    """Newest official NAV day that also has an underlying close (skip holidays)."""
    ordered = sorted(records, key=lambda r: r.trade_date, reverse=True)
    skipped: list[date] = []
    for record in ordered:
        px = closes.get(record.trade_date)
        if px is not None:
            if skipped:
                logging.warning(
                    "Anchor skipped %s (no %s close): %s → using %s",
                    label,
                    label,
                    ", ".join(d.isoformat() for d in skipped),
                    record.trade_date.isoformat(),
                )
            return record, float(px)
        skipped.append(record.trade_date)

    logging.error(
        "No %s close found for any official NAV date (tried %s)",
        label,
        ", ".join(d.isoformat() for d in skipped) or "(none)",
    )
    raise SystemExit(1)


def build_live_report(
    *,
    signal: str,
    anchor_date: date,
    anchor_nav_hkd: float,
    anchor_underlying: float,
    product_quote: LiveQuote,
    underlying_quote: LiveQuote,
    official_premium_pct: float | None,
) -> str:
    session = session_status()
    name, unit = signal_labels(signal)
    synthetic = compute_synthetic_nav(
        anchor_nav_hkd, anchor_underlying, underlying_quote.price
    )
    synthetic = SyntheticNavResult(
        anchor_date=anchor_date,
        anchor_nav_hkd=synthetic.anchor_nav_hkd,
        anchor_underlying_krw=synthetic.anchor_underlying_krw,
        underlying_krw=synthetic.underlying_krw,
        underlying_as_of=underlying_quote.as_of,
        underlying_source=underlying_quote.source,
        levered_return_pct=synthetic.levered_return_pct,
        synthetic_nav_hkd=synthetic.synthetic_nav_hkd,
    )

    live_premium = premium_pct(product_quote.price, synthetic.synthetic_nav_hkd)
    vs_official = (
        premium_pct(product_quote.price, anchor_nav_hkd)
        if anchor_nav_hkd
        else None
    )

    rows = [
        ["產品", f"{PRODUCT_CODE} {PRODUCT_NAME}"],
        ["Syn 信號", f"{signal} ({name})"],
        ["官方 NAV 日期", anchor_date.isoformat()],
        ["官方 NAV/單位 (HKD)", f"{anchor_nav_hkd:,.4f}"],
        [
            f"{name} 錨點 ({unit}, {anchor_date} KRX close)",
            format_underlying_price(anchor_underlying, signal),
        ],
        [
            f"{name} 現價 ({unit})",
            f"{format_underlying_price(underlying_quote.price, signal)}"
            f"  ({underlying_quote.source})",
        ],
        [f"{name} as-of", underlying_quote.as_of.isoformat()],
        [f"{name} 2x 累積 (%)", format_pct(synthetic.levered_return_pct)],
        ["Synthetic NAV (HKD)", f"{synthetic.synthetic_nav_hkd:,.4f}"],
        [
            "7709 市價 (HKD)",
            f"{product_quote.price:,.4f}  ({product_quote.source})",
        ],
        ["7709 as-of", product_quote.as_of.isoformat()],
        ["Live premium vs synthetic (%)", format_pct(live_premium)],
    ]
    if vs_official is not None:
        rows.append(["Premium vs last official NAV (%)", format_pct(vs_official)])
    if official_premium_pct is not None:
        rows.append(
            ["xlsx 官方溢/折 (EOD, %)", f"{official_premium_pct:+.2f}"]
        )

    lines = [
        f"Live premium for {PRODUCT_CODE}",
        (
            f"模型: Synthetic NAV = 官方 NAV × (1 + {LEVERAGE_FACTOR} × "
            f"{name} 變動，相對錨點日 KRX close)"
        ),
        f"Session: KRX={'open' if session.krx_open else 'closed'}  "
        f"HKEX={'open' if session.hkex_open else 'closed'}",
        "",
        format_table(
            [("欄位", "left"), ("值", "left")],
            [[k, v] for k, v in rows],
        ),
    ]

    if anchor_date < session.now_hkt.date():
        lines.append(
            f"- 警告: 官方 NAV 日期 ({anchor_date}) 早於今日，"
            "Synthetic 係用上一個已公布 NAV 作錨點。"
        )
    if signal == SIGNAL_KRW and underlying_is_stale(
        anchor_date, underlying_quote, session
    ):
        lines.append(
            "- 警告: 660 報價日期早於今日（可能休市／未更新）。"
        )
    if signal == SIGNAL_BINANCE:
        lines.append(
            "- 注意: Binance 信號含 perp basis／funding；官方產品跟蹤係 KRX 660 KRW。"
        )
    return "\n".join(lines)


def run_validate(
    csv_dir: Path,
    product_ticker: str,
    underlying_ticker: str,
) -> str:
    records = sorted(read_all_records(csv_dir), key=lambda record: record.trade_date)
    if len(records) < 2:
        return "(need at least 2 xlsx records for validation)"

    trade_dates = [record.trade_date for record in records]
    ib = connect_ibkr()
    try:
        krw_closes = fetch_closes(underlying_ticker, trade_dates, ib=ib)
        product_closes = fetch_closes(product_ticker, trade_dates, ib=ib)
    finally:
        ib.disconnect()

    rows: list[list[str]] = []
    nav_errors: list[float] = []
    premium_errors: list[float] = []

    prev_record = records[0]
    prev_krw = krw_closes.get(prev_record.trade_date)

    for record in records[1:]:
        krw_close = krw_closes.get(record.trade_date)
        product_close = product_closes.get(record.trade_date)
        if prev_krw is None or krw_close is None:
            prev_record = record
            if krw_close is not None:
                prev_krw = krw_close
            continue

        synthetic_nav = compute_synthetic_nav(
            prev_record.nav_per_unit, prev_krw, krw_close
        ).synthetic_nav_hkd
        nav_error = (
            (synthetic_nav - record.nav_per_unit) / record.nav_per_unit * 100
        )
        nav_errors.append(abs(nav_error))

        model_premium = None
        premium_error = None
        if product_close is not None:
            model_premium = premium_pct(product_close, synthetic_nav)
            premium_error = model_premium - record.premium_discount_pct
            premium_errors.append(abs(premium_error))

        rows.append(
            [
                record.trade_date.isoformat(),
                f"{record.nav_per_unit:,.4f}",
                f"{synthetic_nav:,.4f}",
                format_pct(nav_error),
                f"{record.premium_discount_pct:+.2f}",
                format_pct(model_premium) if model_premium is not None else "n/a",
                format_pct(premium_error) if premium_error is not None else "n/a",
            ]
        )

        prev_record = record
        prev_krw = krw_close

    columns = [
        ("日期", "left"),
        ("官方 NAV", "right"),
        ("Synthetic NAV", "right"),
        ("NAV 誤差 (%)", "right"),
        ("xlsx 溢/折 (%)", "right"),
        ("模型溢/折 (%)", "right"),
        ("溢/折 誤差 (%)", "right"),
    ]
    summary = [
        "Synthetic NAV 歷史驗證（EOD）",
        f"NAV MAE: {sum(nav_errors) / len(nav_errors):.2f}%"
        if nav_errors
        else "NAV MAE: n/a",
        f"Premium MAE: {sum(premium_errors) / len(premium_errors):.2f}%"
        if premium_errors
        else "Premium MAE: n/a",
        "",
    ]
    return "\n".join(summary + [format_table(columns, rows)])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            f"Live premium for {PRODUCT_CODE} using synthetic NAV "
            f"(official NAV + {LEVERAGE_FACTOR}x underlying signal)"
        )
    )
    parser.add_argument(
        "--csv-dir",
        type=Path,
        default=DEFAULT_CSV_DIR,
        help="Directory containing CSOP xlsx reports (default: ./csv)",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=DEFAULT_LOG_DIR,
        help="Directory for log output (default: ./logs)",
    )
    parser.add_argument(
        "--product-ticker",
        default=DEFAULT_PRODUCT_TICKER,
        help=f"IBKR logical ticker for 7709 (default: {DEFAULT_PRODUCT_TICKER})",
    )
    parser.add_argument(
        "--underlying-ticker",
        default=DEFAULT_UNDERLYING_TICKER,
        help=f"IBKR logical ticker for KRX 660 (default: {DEFAULT_UNDERLYING_TICKER})",
    )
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
        "--validate",
        action="store_true",
        help="Backtest synthetic NAV / premium vs historical xlsx and EOD prices (KRW only)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    setup_logging(args.log_dir)

    if args.validate:
        if args.signal != SIGNAL_KRW:
            raise SystemExit("--validate only supports --signal krw (official product tracks KRX)")
        report = run_validate(args.csv_dir, args.product_ticker, args.underlying_ticker)
        print(report)
        return

    if not args.csv_dir.is_dir():
        logging.error("CSV directory not found: %s", args.csv_dir)
        raise SystemExit(1)

    records = read_all_records(args.csv_dir)
    if not records:
        logging.error("No xlsx records found in %s", args.csv_dir)
        raise SystemExit(1)

    # Walk newest → older until NAV date has an underlying close (e.g. skip KRX holidays).
    candidate_dates = sorted({r.trade_date for r in records}, reverse=True)

    if args.signal == SIGNAL_BINANCE:
        logging.info(
            "Resolving Binance anchor @ KRX close (candidates %s…%s) for %s",
            candidate_dates[0],
            candidate_dates[min(4, len(candidate_dates) - 1)],
            args.binance_symbol,
        )
        # Fetch a short recent window first; expand only if needed.
        lookback = candidate_dates[:10]
        anchor_closes = fetch_binance_anchor_closes(
            lookback, symbol=args.binance_symbol
        )
        if not any(d in anchor_closes for d in lookback):
            anchor_closes = fetch_binance_anchor_closes(
                candidate_dates, symbol=args.binance_symbol
            )
        anchor, anchor_px = resolve_anchor_record(
            records, anchor_closes, label="Binance"
        )
        bn_price, bn_asof, bn_source = fetch_binance_last(args.binance_symbol)
        underlying_quote = LiveQuote(price=bn_price, as_of=bn_asof, source=bn_source)

        ib = connect_ibkr()
        try:
            product_quote = fetch_live_quote(
                args.product_ticker,
                session_tz=HKT,
                prefer_intraday=True,
                ib=ib,
            )
        finally:
            ib.disconnect()

        report = build_live_report(
            signal=SIGNAL_BINANCE,
            anchor_date=anchor.trade_date,
            anchor_nav_hkd=anchor.nav_per_unit,
            anchor_underlying=anchor_px,
            product_quote=product_quote,
            underlying_quote=underlying_quote,
            official_premium_pct=anchor.premium_discount_pct,
        )
        print(report)
        return

    ib = connect_ibkr()
    try:
        krw_closes = fetch_closes(args.underlying_ticker, candidate_dates, ib=ib)
        anchor, anchor_krw = resolve_anchor_record(
            records, krw_closes, label=args.underlying_ticker
        )

        logging.info(
            "Fetching IBKR live quotes for %s and %s (anchor %s)",
            args.product_ticker,
            args.underlying_ticker,
            anchor.trade_date,
        )
        product_quote = fetch_live_quote(
            args.product_ticker,
            session_tz=HKT,
            prefer_intraday=True,
            ib=ib,
        )
        underlying_quote = fetch_live_quote(
            args.underlying_ticker,
            session_tz=KST,
            prefer_intraday=True,
            ib=ib,
        )
    finally:
        ib.disconnect()

    report = build_live_report(
        signal=SIGNAL_KRW,
        anchor_date=anchor.trade_date,
        anchor_nav_hkd=anchor.nav_per_unit,
        anchor_underlying=anchor_krw,
        product_quote=product_quote,
        underlying_quote=underlying_quote,
        official_premium_pct=anchor.premium_discount_pct,
    )
    print(report)


if __name__ == "__main__":
    main()
