"""Binance USDT-M futures helpers for SK hynix (SKHYNIXUSDT).

Public REST only (no API key). Used as an alternate *signal* for Synthetic NAV:
same 2× daily-reset formula, but returns come from the perp instead of KRX 660.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time as dtime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from market_data import DEFAULT_CACHE_DIR, to_hkt_index

KST = ZoneInfo("Asia/Seoul")
HKT = ZoneInfo("Asia/Hong_Kong")
UTC = timezone.utc

FAPI_BASE = "https://fapi.binance.com"
DEFAULT_SYMBOL = "SKHYNIXUSDT"
# KRX cash close — natural reset moment for the 2× product.
KRX_CLOSE_KST = dtime(15, 30)

CACHE_SOURCE = "binance"


def _get_json(path: str, params: dict | None = None) -> object:
    query = urllib.parse.urlencode(params or {})
    url = f"{FAPI_BASE}{path}"
    if query:
        url = f"{url}?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "7709-analysis/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Binance HTTP {exc.code} for {url}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Binance request failed for {url}: {exc}") from exc


def fetch_binance_last(symbol: str = DEFAULT_SYMBOL) -> tuple[float, datetime, str]:
    """Return (last_price, as_of_utc_aware, source_label)."""
    data = _get_json("/fapi/v1/ticker/price", {"symbol": symbol})
    if not isinstance(data, dict) or "price" not in data:
        raise RuntimeError(f"Unexpected Binance ticker payload: {data!r}")
    price = float(data["price"])
    # ticker/price has no timestamp; use server time.
    server = _get_json("/fapi/v1/time")
    assert isinstance(server, dict)
    as_of = datetime.fromtimestamp(int(server["serverTime"]) / 1000, tz=UTC)
    return price, as_of, f"binance:{symbol}"


def _klines(
    symbol: str,
    *,
    interval: str,
    start_ms: int | None = None,
    end_ms: int | None = None,
    limit: int = 1500,
) -> list[list]:
    params: dict = {"symbol": symbol, "interval": interval, "limit": limit}
    if start_ms is not None:
        params["startTime"] = start_ms
    if end_ms is not None:
        params["endTime"] = end_ms
    data = _get_json("/fapi/v1/klines", params)
    if not isinstance(data, list):
        raise RuntimeError(f"Unexpected Binance klines payload: {data!r}")
    return data


def _klines_to_frame(raw: list[list]) -> pd.DataFrame:
    if not raw:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    rows = []
    for item in raw:
        open_ms = int(item[0])
        rows.append(
            {
                "ts": datetime.fromtimestamp(open_ms / 1000, tz=UTC),
                "Open": float(item[1]),
                "High": float(item[2]),
                "Low": float(item[3]),
                "Close": float(item[4]),
                "Volume": float(item[5]),
            }
        )
    df = pd.DataFrame(rows).set_index("ts").sort_index()
    return to_hkt_index(df)


def fetch_binance_price_at_krx_close(
    day: date,
    symbol: str = DEFAULT_SYMBOL,
) -> float | None:
    """Perp price at/just before KRX close (15:30 KST) on ``day``."""
    close_kst = datetime.combine(day, KRX_CLOSE_KST, tzinfo=KST)
    end_ms = int(close_kst.astimezone(UTC).timestamp() * 1000)
    start_ms = end_ms - 60 * 60 * 1000  # 1h window
    raw = _klines(
        symbol,
        interval="1m",
        start_ms=start_ms,
        end_ms=end_ms,
        limit=60,
    )
    frame = _klines_to_frame(raw)
    if frame.empty:
        return None
    # Last bar whose open is <= KRX close.
    eligible = frame[frame.index <= close_kst.astimezone(HKT)]
    if eligible.empty:
        return float(frame["Close"].iloc[-1])
    return float(eligible["Close"].iloc[-1])


def fetch_binance_anchor_closes(
    days: list[date],
    symbol: str = DEFAULT_SYMBOL,
    *,
    sleep_s: float = 0.05,
) -> dict[date, float]:
    """Map trade dates → Binance price at that day's KRX close."""
    out: dict[date, float] = {}
    for day in sorted(set(days)):
        px = fetch_binance_price_at_krx_close(day, symbol=symbol)
        if px is not None:
            out[day] = px
        if sleep_s:
            time.sleep(sleep_s)
    return out


def fetch_binance_minute_history(
    period: str = "14d",
    symbol: str = DEFAULT_SYMBOL,
    *,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    refresh: bool = False,
) -> pd.DataFrame:
    """Fetch 1m klines for ``period`` ending now; optional CSV cache."""
    if not period.endswith("d") or not period[:-1].isdigit():
        raise ValueError(f"Unsupported period {period!r}; use e.g. 14d")
    days = int(period[:-1])
    cache_path = cache_dir / CACHE_SOURCE / f"{symbol}_1m_{period}.csv"
    if cache_path.is_file() and not refresh:
        cached = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        return to_hkt_index(cached)

    end = datetime.now(tz=UTC)
    start = end - timedelta(days=days)
    frames: list[pd.DataFrame] = []
    cursor_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    while cursor_ms < end_ms:
        raw = _klines(
            symbol,
            interval="1m",
            start_ms=cursor_ms,
            end_ms=end_ms,
            limit=1500,
        )
        if not raw:
            break
        chunk = _klines_to_frame(raw)
        frames.append(chunk)
        last_open_ms = int(raw[-1][0])
        next_ms = last_open_ms + 60_000
        if next_ms <= cursor_ms:
            break
        cursor_ms = next_ms
        time.sleep(0.05)

    if not frames:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

    out = pd.concat(frames).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    save = out.copy()
    save.index = save.index.tz_convert("UTC")
    save.to_csv(cache_path)
    return out
