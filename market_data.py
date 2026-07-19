"""IBKR market-data helpers + local cache for 1m bars (7709 / 000660).

All quotes (1m, daily, FX, live snapshot) come from Interactive Brokers
TWS / IB Gateway via ``ib_insync``.

Cache files live under ``data/cache/ibkr/`` (gitignored).

IBKR connection (env or defaults):
  IBKR_HOST=127.0.0.1
  IBKR_PORT=7496          # TWS live (default); paper TWS=7497; Gateway live=4001; paper=4002
  IBKR_CLIENT_ID=77
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

HKT = ZoneInfo("Asia/Hong_Kong")
ROOT = Path(__file__).resolve().parent
DEFAULT_CACHE_DIR = ROOT / "data" / "cache"
ENV_PATH = ROOT / ".env"
CACHE_SOURCE = "ibkr"

# Logical ticker → IB contract candidates (tried in order via qualify).
IBKR_STOCK_CANDIDATES: dict[str, list[dict[str, str]]] = {
    "7709.HK": [
        {"symbol": "7709", "exchange": "SEHK", "currency": "HKD"},
    ],
    "000660.KS": [
        {"symbol": "000660", "exchange": "KRX", "currency": "KRW"},
        {"symbol": "000660", "exchange": "KSE", "currency": "KRW"},
        {"symbol": "0660", "exchange": "KSE", "currency": "KRW"},
    ],
}

# Logical FX ticker → IB Forex pair (IDEALPRO).
IBKR_FOREX_PAIRS: dict[str, str] = {
    "USDKRW": "USDKRW",
    "USD.KRW": "USDKRW",
    "USDKRW=X": "USDKRW",
}


def load_dotenv(path: Path = ENV_PATH) -> None:
    """Load KEY=VALUE from .env into os.environ (no overwrite)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def to_hkt_index(history: pd.DataFrame) -> pd.DataFrame:
    out = history.copy()
    if out.empty:
        return out
    if out.index.tz is None:
        out.index = out.index.tz_localize(HKT)
    else:
        out.index = out.index.tz_convert(HKT)
    return out


def period_to_days(period: str) -> int:
    if period.endswith("d") and period[:-1].isdigit():
        return int(period[:-1])
    raise ValueError(f"Unsupported period {period!r}; use e.g. 7d")


def cache_path(
    ticker: str,
    *,
    resolution: str,
    period: str,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Path:
    safe = ticker.replace("/", "_").replace("\\", "_")
    return cache_dir / CACHE_SOURCE / f"{safe}_{resolution}_{period}.csv"


def save_cache(frame: pd.DataFrame, path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = frame.copy()
    out.index = out.index.tz_convert("UTC")
    out.to_csv(path)
    meta_path = path.with_suffix(".meta.json")
    meta_path.write_text(
        json.dumps(
            {**meta, "cached_at": datetime.now(timezone.utc).isoformat()}, indent=2
        ),
        encoding="utf-8",
    )


def load_cache(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    frame = pd.read_csv(path, index_col=0, parse_dates=True)
    if frame.empty:
        return None
    if frame.index.tz is None:
        frame.index = frame.index.tz_localize("UTC")
    return to_hkt_index(frame)


def ibkr_connection_settings() -> tuple[str, int, int]:
    load_dotenv()
    host = os.environ.get("IBKR_HOST", "127.0.0.1").strip()
    port = int(os.environ.get("IBKR_PORT", "7496"))
    client_id = int(os.environ.get("IBKR_CLIENT_ID", "77"))
    return host, port, client_id


def _ensure_asyncio_loop() -> None:
    """Python 3.10+ / 3.14 no longer auto-creates a loop; ib_insync needs one."""
    import asyncio

    try:
        asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)


def connect_ibkr(readonly: bool = True) -> Any:
    """Connect to a running TWS / IB Gateway. Caller must disconnect()."""
    _ensure_asyncio_loop()
    try:
        from ib_insync import IB
    except ImportError as exc:
        raise ImportError(
            "ib_insync is required; run: uv add ib_insync"
        ) from exc

    host, port, client_id = ibkr_connection_settings()
    ib = IB()
    try:
        ib.connect(host, port, clientId=client_id, readonly=readonly, timeout=15)
    except Exception as exc:
        raise ConnectionError(
            f"Cannot connect to IBKR at {host}:{port} (clientId={client_id}). "
            "Start TWS/Gateway, enable API socket, allow 127.0.0.1, "
            "and set IBKR_PORT (live TWS=7496, paper TWS=7497)."
        ) from exc
    return ib


def resolve_forex_pair(ticker: str) -> str | None:
    """Return IB Forex pair (e.g. USDKRW) or None if ``ticker`` is not FX."""
    if ticker in IBKR_FOREX_PAIRS:
        return IBKR_FOREX_PAIRS[ticker]
    normalized = ticker.replace(".", "").replace("=X", "").upper()
    if normalized in IBKR_FOREX_PAIRS.values():
        return normalized
    return None


def qualify_ibkr_contract(ib: Any, ticker: str) -> Any:
    pair = resolve_forex_pair(ticker)
    if pair is not None:
        from ib_insync import Forex

        contract = Forex(pair)
        qualified = ib.qualifyContracts(contract)
        if qualified and getattr(qualified[0], "conId", 0):
            return qualified[0]
        raise ValueError(f"IBKR could not qualify Forex {ticker} ({pair})")

    from ib_insync import Stock

    candidates = IBKR_STOCK_CANDIDATES.get(
        ticker,
        [{"symbol": ticker.split(".")[0], "exchange": "SMART", "currency": "USD"}],
    )
    errors: list[str] = []
    for spec in candidates:
        contract = Stock(spec["symbol"], spec["exchange"], spec["currency"])
        qualified = ib.qualifyContracts(contract)
        if qualified and getattr(qualified[0], "conId", 0):
            return qualified[0]
        errors.append(f"{spec}")
    raise ValueError(
        f"IBKR could not qualify {ticker}. Tried {errors}. "
        "Check market data subscription and symbol/exchange."
    )


def _bar_what_to_show(ticker: str) -> str:
    return "MIDPOINT" if resolve_forex_pair(ticker) is not None else "TRADES"


def _ib_bars_to_frame(bars: list, *, as_daily: bool = False) -> pd.DataFrame:
    from ib_insync import util

    if not bars:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    frame = util.df(bars)
    frame = frame.rename(
        columns={
            "date": "Datetime",
            "open": "Open",
            "high": "High",
            "low": "Low",
            "close": "Close",
            "volume": "Volume",
        }
    )
    frame = frame.set_index("Datetime")[["Open", "High", "Low", "Close", "Volume"]]
    if as_daily:
        # Daily bars: normalize to date-only index in HKT calendar.
        idx = pd.to_datetime(frame.index)
        if getattr(idx, "tz", None) is not None:
            idx = idx.tz_convert(HKT)
        frame.index = pd.DatetimeIndex([pd.Timestamp(ts).tz_localize(None) for ts in idx])
        frame.index = frame.index.normalize()
    else:
        if frame.index.tz is None:
            frame.index = frame.index.tz_localize(HKT)
        else:
            frame.index = frame.index.tz_convert(HKT)
    frame.index.name = "Datetime"
    return frame.sort_index()


def fetch_ibkr_minute(
    ticker: str,
    period: str = "14d",
    *,
    ib: Any | None = None,
    chunk_days: int = 1,
    pace_seconds: float = 11.0,
) -> tuple[pd.DataFrame, dict]:
    """
    Pull 1-minute TRADES bars from IBKR, chunked to avoid pacing limits.

    Returns ``(frame, info)`` where info includes qualified contract summary.
    """
    own_connection = ib is None
    if own_connection:
        ib = connect_ibkr()

    try:
        contract = qualify_ibkr_contract(ib, ticker)
        days = period_to_days(period)
        end = datetime.now(tz=HKT)
        start = end - timedelta(days=days)
        what = _bar_what_to_show(ticker)

        pieces: list[pd.DataFrame] = []
        cursor_end = end
        while cursor_end > start:
            cursor_start = max(start, cursor_end - timedelta(days=chunk_days))
            duration = f"{max(1, (cursor_end.date() - cursor_start.date()).days + 1)} D"
            end_str = cursor_end.strftime("%Y%m%d %H:%M:%S Asia/Hong_Kong")

            bars = ib.reqHistoricalData(
                contract,
                endDateTime=end_str,
                durationStr=duration,
                barSizeSetting="1 min",
                whatToShow=what,
                useRTH=False,
                formatDate=1,
                keepUpToDate=False,
            )
            piece = _ib_bars_to_frame(bars)
            if not piece.empty:
                pieces.append(piece)

            cursor_end = cursor_start
            if cursor_end > start:
                time.sleep(pace_seconds)

        if not pieces:
            raise ValueError(
                f"IBKR returned no 1m bars for {ticker} "
                f"({contract.localSymbol or contract.symbol} "
                f"{contract.exchange} {contract.currency}). "
                "Check market data subscription and trading hours."
            )

        frame = pd.concat(pieces).sort_index()
        frame = frame[~frame.index.duplicated(keep="last")]
        frame = frame.loc[(frame.index >= start) & (frame.index <= end)]
        info = {
            "conId": contract.conId,
            "localSymbol": getattr(contract, "localSymbol", None),
            "symbol": contract.symbol,
            "exchange": contract.exchange,
            "currency": contract.currency,
            "primaryExchange": getattr(contract, "primaryExchange", None),
        }
        return to_hkt_index(frame), info
    finally:
        if own_connection and ib is not None:
            ib.disconnect()


def fetch_ibkr_daily(
    ticker: str,
    *,
    start: date,
    end: date,
    ib: Any | None = None,
) -> pd.DataFrame:
    """Pull daily bars covering ``[start, end]`` (inclusive calendar span)."""
    own_connection = ib is None
    if own_connection:
        ib = connect_ibkr()

    try:
        contract = qualify_ibkr_contract(ib, ticker)
        # IB duration is inclusive of weekends; pad so we cover trade_dates.
        span_days = max(1, (end - start).days + 7)
        # Prefer week/month duration strings IB accepts cleanly.
        if span_days <= 7:
            duration = f"{span_days} D"
        elif span_days <= 365:
            duration = f"{max(1, (span_days + 6) // 7)} W"
        else:
            duration = f"{max(1, (span_days + 30) // 30)} M"

        end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=HKT)
        end_str = end_dt.strftime("%Y%m%d %H:%M:%S Asia/Hong_Kong")
        bars = ib.reqHistoricalData(
            contract,
            endDateTime=end_str,
            durationStr=duration,
            barSizeSetting="1 day",
            whatToShow=_bar_what_to_show(ticker),
            useRTH=True,
            formatDate=1,
            keepUpToDate=False,
        )
        frame = _ib_bars_to_frame(bars, as_daily=True)
        if frame.empty:
            raise ValueError(f"IBKR returned no daily bars for {ticker}")
        return frame
    finally:
        if own_connection and ib is not None:
            ib.disconnect()


def fetch_closes(
    ticker: str,
    trade_dates: list[date],
    *,
    ib: Any | None = None,
) -> dict[date, float]:
    """Map calendar dates → daily close from IBKR."""
    if not trade_dates:
        return {}

    start = min(trade_dates) - timedelta(days=14)
    end = max(trade_dates)
    own_connection = ib is None
    if own_connection:
        ib = connect_ibkr()

    try:
        history = fetch_ibkr_daily(ticker, start=start, end=end, ib=ib)
        closes: dict[date, float] = {}
        for index, row in history.iterrows():
            closes[pd.Timestamp(index).date()] = float(row["Close"])
        return closes
    finally:
        if own_connection and ib is not None:
            ib.disconnect()


def fetch_ibkr_last_bar(
    ticker: str,
    *,
    prefer_intraday: bool = True,
    session_tz: ZoneInfo | None = None,
    ib: Any | None = None,
) -> tuple[float, datetime, str]:
    """
    Snapshot last price via short historical request.

    Returns ``(price, as_of, source_label)``.
    """
    own_connection = ib is None
    if own_connection:
        ib = connect_ibkr()

    try:
        contract = qualify_ibkr_contract(ib, ticker)
        what = _bar_what_to_show(ticker)

        def _req(duration: str, bar_size: str) -> list:
            return ib.reqHistoricalData(
                contract,
                endDateTime="",
                durationStr=duration,
                barSizeSetting=bar_size,
                whatToShow=what,
                useRTH=False,
                formatDate=1,
                keepUpToDate=False,
            )

        if prefer_intraday:
            bars = _req("1 D", "1 min")
            frame = _ib_bars_to_frame(bars)
            if not frame.empty:
                selected = frame
                if session_tz is not None:
                    today = datetime.now(session_tz).date()
                    same_day = frame[
                        frame.index.map(
                            lambda idx: idx.astimezone(session_tz).date()
                        )
                        == today
                    ]
                    if not same_day.empty:
                        selected = same_day
                last_index = selected.index[-1]
                return (
                    float(selected["Close"].iloc[-1]),
                    last_index.to_pydatetime(),
                    "ibkr intraday (1m)",
                )

        bars = _req("5 D", "1 day")
        frame = _ib_bars_to_frame(bars, as_daily=True)
        if frame.empty:
            raise ValueError(f"No IBKR quote available for {ticker}")
        last_index = frame.index[-1]
        as_of = datetime.combine(
            pd.Timestamp(last_index).date(), datetime.min.time(), tzinfo=HKT
        )
        return float(frame["Close"].iloc[-1]), as_of, "ibkr daily close"
    finally:
        if own_connection and ib is not None:
            ib.disconnect()


def fetch_minute_history(
    ticker: str,
    *,
    period: str = "14d",
    cache_dir: Path = DEFAULT_CACHE_DIR,
    use_cache: bool = True,
    refresh: bool = False,
    ib: Any | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Fetch 1m OHLCV for ``ticker`` from IBKR.

    Returns ``(dataframe, meta)``. When ``use_cache`` is True, reads/writes
    ``data/cache/ibkr/``.
    """
    meta: dict = {
        "source": CACHE_SOURCE,
        "ticker": ticker,
        "from_cache": False,
        "ibkr": None,
    }

    path = cache_path(ticker, resolution="1m", period=period, cache_dir=cache_dir)

    if use_cache and not refresh:
        cached = load_cache(path)
        if cached is not None:
            meta["from_cache"] = True
            meta["cache_path"] = str(path)
            return cached, meta

    history, info = fetch_ibkr_minute(ticker, period, ib=ib)
    meta["ibkr"] = info
    if use_cache:
        save_cache(
            history,
            path,
            {
                "source": CACHE_SOURCE,
                "ticker": ticker,
                "period": period,
                "resolution": "1m",
                "ibkr": info,
            },
        )
        meta["cache_path"] = str(path)
    return history, meta


def cache_tickers(
    tickers: list[str],
    *,
    period: str = "14d",
    refresh: bool = True,
) -> None:
    ib = None
    try:
        host, port, _ = ibkr_connection_settings()
        print(f"Connecting to IBKR TWS/Gateway at {host}:{port} ...")
        ib = connect_ibkr()
        print("Connected.")

        for ticker in tickers:
            print(f"Fetching {ticker} via ibkr...")
            frame, meta = fetch_minute_history(
                ticker,
                period=period,
                refresh=refresh,
                use_cache=True,
                ib=ib,
            )
            print(
                f"  rows={len(frame)}  "
                f"range={frame.index.min()} → {frame.index.max()}  "
                f"cache={meta.get('cache_path')}"
            )
            if meta.get("ibkr"):
                print(f"  contract={meta['ibkr']}")
            if meta.get("from_cache"):
                print("  (from cache)")
            time.sleep(1.0)
    finally:
        if ib is not None and ib.isConnected():
            ib.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch & cache 1m market data via IBKR")
    parser.add_argument("--period", default="14d")
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=["7709.HK", "000660.KS"],
        help="Logical tickers to fetch (mapped to IBKR contracts)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        default=True,
        help="Re-download even if cache exists (default: true for this CLI)",
    )
    parser.add_argument(
        "--no-refresh",
        action="store_false",
        dest="refresh",
        help="Use existing cache if present",
    )
    parser.add_argument(
        "--ping-ibkr",
        action="store_true",
        help="Only test TWS/Gateway connection and qualify contracts",
    )
    args = parser.parse_args()

    if args.ping_ibkr:
        ib = connect_ibkr()
        try:
            print(f"Connected. serverVersion={ib.client.serverVersion()}")
            for ticker in args.tickers:
                contract = qualify_ibkr_contract(ib, ticker)
                print(
                    f"  OK {ticker} → conId={contract.conId} "
                    f"{contract.localSymbol} {contract.exchange} {contract.currency}"
                )
        finally:
            ib.disconnect()
        return

    cache_tickers(
        args.tickers,
        period=args.period,
        refresh=args.refresh,
    )


if __name__ == "__main__":
    main()
