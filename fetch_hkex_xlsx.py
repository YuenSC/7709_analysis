#!/usr/bin/env python3
"""Fetch CSOP daily trading-data xlsx for 7709 from HKEXnews title search.

Uses the same undocumented endpoints as titlesearch.xhtml:
  1. prefix.do          → stockId
  2. titleSearchServlet → FILE_LINK list
  3. GET FILE_LINK      → save under csv/
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

HKEX_BASE = "https://www1.hkexnews.hk"
PREFIX_PATH = "/search/prefix.do"
SEARCH_PATH = "/search/titleSearchServlet.do"
DEFAULT_STOCK_CODE = "07709"
DEFAULT_CSV_DIR = Path(__file__).resolve().parent / "csv"
USER_AGENT = "7709-analysis/0.1 (HKEX title search; personal research)"
# Prefer Chinese workbooks (matches existing csv/*_c.xlsx).
XLSX_SUFFIX = "_c.xlsx"


@dataclass(frozen=True)
class Filing:
    news_id: str
    title: str
    file_type: str
    date_time: str
    file_link: str

    @property
    def filename(self) -> str:
        return Path(urllib.parse.urlparse(self.file_link).path).name

    @property
    def url(self) -> str:
        if self.file_link.startswith("http"):
            return self.file_link
        return f"{HKEX_BASE}{self.file_link}"


def _request(
    url: str,
    *,
    params: dict[str, str | int] | None = None,
    timeout: float = 60,
) -> bytes:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Referer": f"{HKEX_BASE}/search/titlesearch.xhtml",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HKEX HTTP {exc.code} for {url}: {body[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"HKEX request failed for {url}: {exc}") from exc


def resolve_stock_id(stock_code: str, *, lang: str = "ZH") -> tuple[str, str, str]:
    """Return (stockId, code, name) for a SEHK stock code like 7709 / 07709."""
    digits = re.sub(r"\D", "", stock_code)
    if not digits:
        raise ValueError(f"Invalid stock code: {stock_code!r}")
    raw = _request(
        f"{HKEX_BASE}{PREFIX_PATH}",
        params={"lang": lang, "callback": "callback", "type": "A", "name": digits},
    ).decode("utf-8")
    match = re.search(r"callback\((.*)\)\s*;?\s*$", raw, re.DOTALL)
    if not match:
        raise RuntimeError(f"Unexpected prefix.do payload: {raw[:300]!r}")
    payload = json.loads(match.group(1))
    infos = payload.get("stockInfo") or []
    if not infos:
        raise RuntimeError(f"No HKEX stock match for {stock_code!r}")

    want = digits.zfill(5)
    for info in infos:
        code = str(info.get("code", "")).zfill(5)
        if code == want or code.endswith(digits) or digits.endswith(code.lstrip("0") or "0"):
            return str(info["stockId"]), str(info["code"]), str(info["name"])

    info = infos[0]
    return str(info["stockId"]), str(info["code"]), str(info["name"])


def search_filings(
    stock_id: str,
    *,
    from_date: date,
    to_date: date,
    lang: str = "zh",
    row_range: int = 200,
) -> list[Filing]:
    """Query titleSearchServlet; raise rowRange until hasNextRow is false."""
    filings: list[Filing] = []
    current_range = row_range
    while True:
        raw = _request(
            f"{HKEX_BASE}{SEARCH_PATH}",
            params={
                "sortDir": "0",
                "sortByOptions": "DateTime",
                "category": "0",
                "market": "SEHK",
                "stockId": stock_id,
                "documentType": "-1",
                "fromDate": from_date.strftime("%Y%m%d"),
                "toDate": to_date.strftime("%Y%m%d"),
                "title": "",
                "searchType": "0",
                "t1code": "-2",
                "t2Gcode": "-2",
                "t2code": "-2",
                "rowRange": str(current_range),
                "lang": lang,
            },
        ).decode("utf-8")
        outer = json.loads(raw)
        rows = json.loads(outer.get("result") or "[]")
        filings = [
            Filing(
                news_id=str(row.get("NEWS_ID", "")),
                title=str(row.get("TITLE", "")),
                file_type=str(row.get("FILE_TYPE", "")),
                date_time=str(row.get("DATE_TIME", "")),
                file_link=str(row.get("FILE_LINK", "")),
            )
            for row in rows
            if row.get("FILE_LINK")
        ]
        has_next = str(outer.get("hasNextRow", "")).lower() in {"true", "1", "y"}
        record_cnt = int(outer.get("recordCnt") or len(filings))
        logging.info(
            "Search returned %d row(s) (recordCnt=%s, hasNext=%s, rowRange=%d)",
            len(filings),
            record_cnt,
            has_next,
            current_range,
        )
        if not has_next or current_range >= max(record_cnt, current_range):
            break
        current_range = min(max(record_cnt, current_range * 2), 2000)
    return filings


def filter_trading_xlsx(filings: list[Filing]) -> list[Filing]:
    """Keep Chinese daily trading-data workbooks."""
    out: list[Filing] = []
    seen: set[str] = set()
    for filing in filings:
        link = filing.file_link.lower()
        if not link.endswith(XLSX_SUFFIX):
            continue
        if filing.filename in seen:
            continue
        seen.add(filing.filename)
        out.append(filing)
    return out


def download_file(url: str, dest: Path, *, force: bool = False) -> str:
    """Download url to dest. Returns status: downloaded|skipped|replaced."""
    existed = dest.exists()
    if existed and not force:
        return "skipped"
    data = _request(url, timeout=120)
    if not data.startswith(b"PK"):
        raise RuntimeError(
            f"Download does not look like xlsx (got {data[:40]!r}) from {url}"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return "replaced" if existed else "downloaded"


def parse_ymd(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def default_from_date(to_date: date) -> date:
    # Product listed ~2026-06; keep a short default window for daily refresh.
    return to_date - timedelta(days=45)


def parse_args() -> argparse.Namespace:
    today = date.today()
    parser = argparse.ArgumentParser(
        description="Download 7709 CSOP daily trading-data xlsx from HKEXnews"
    )
    parser.add_argument(
        "--stock-code",
        default=DEFAULT_STOCK_CODE,
        help=f"SEHK stock code (default: {DEFAULT_STOCK_CODE})",
    )
    parser.add_argument(
        "--csv-dir",
        type=Path,
        default=DEFAULT_CSV_DIR,
        help=f"Output directory (default: {DEFAULT_CSV_DIR})",
    )
    parser.add_argument(
        "--from",
        dest="from_date",
        type=parse_ymd,
        default=None,
        help="Search from date YYYY-MM-DD (default: today−45d)",
    )
    parser.add_argument(
        "--to",
        dest="to_date",
        type=parse_ymd,
        default=today,
        help="Search to date YYYY-MM-DD (default: today)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if the file already exists",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List matching FILE_LINKs without downloading",
    )
    parser.add_argument(
        "--row-range",
        type=int,
        default=200,
        help="Initial titleSearchServlet rowRange (default: 200)",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    args = parse_args()
    to_date: date = args.to_date
    from_date: date = args.from_date or default_from_date(to_date)
    if from_date > to_date:
        raise SystemExit("--from must be on or before --to")

    stock_id, code, name = resolve_stock_id(args.stock_code)
    logging.info("Resolved %s → stockId=%s (%s %s)", args.stock_code, stock_id, code, name)

    filings = search_filings(
        stock_id,
        from_date=from_date,
        to_date=to_date,
        row_range=args.row_range,
    )
    xlsx_filings = filter_trading_xlsx(filings)
    logging.info(
        "Matched %d Chinese xlsx filing(s) between %s and %s",
        len(xlsx_filings),
        from_date.isoformat(),
        to_date.isoformat(),
    )

    if not xlsx_filings:
        logging.warning("No *_c.xlsx filings found")
        return

    downloaded = skipped = failed = 0
    for filing in xlsx_filings:
        dest = args.csv_dir / filing.filename
        if args.dry_run:
            logging.info(
                "[dry-run] %s  %s  %s",
                filing.date_time,
                filing.filename,
                filing.url,
            )
            continue
        try:
            status = download_file(filing.url, dest, force=args.force)
        except RuntimeError as exc:
            failed += 1
            logging.error("%s: %s", filing.filename, exc)
            continue
        if status == "skipped":
            skipped += 1
            logging.info("skip existing %s", filing.filename)
        else:
            downloaded += 1
            logging.info("%s %s ← %s", status, filing.filename, filing.url)

    if not args.dry_run:
        logging.info(
            "Done. downloaded=%d skipped=%d failed=%d → %s",
            downloaded,
            skipped,
            failed,
            args.csv_dir,
        )
        if failed:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
