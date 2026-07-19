#!/usr/bin/env python3
"""Read daily trading data for 7709 南方東英SK海力士每日槓桿(2x)產品 from CSOP xlsx reports."""

from __future__ import annotations

import argparse
import csv
import logging
import unicodedata
import warnings
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

import openpyxl

from market_data import connect_ibkr, fetch_closes

warnings.filterwarnings("ignore", message="Workbook contains no default style")

PRODUCT_CODE = "7709"
PRODUCT_NAME = "南方東英SK海力士每日槓桿(2x)產品"
DEFAULT_UNDERLYING_TICKER = "000660.KS"
DEFAULT_FX_TICKER = "USDKRW"
DEFAULT_CSV_DIR = Path(__file__).resolve().parent / "csv"
DEFAULT_LOG_DIR = Path(__file__).resolve().parent / "logs"
DEFAULT_OUTPUT_CSV = DEFAULT_LOG_DIR / "7709_nav_table.csv"
LEVERAGE_FACTOR = 2

# Row labels in the CSOP leverage/inverse product report (matched by substring).
ROW_LABELS = {
    "issuer": "槓桿及反向產品發行商名稱",
    "product_name": "槓桿及反向產品名稱",
    "stock_code": "股份代號",
    "date": "日期",
    "nav_per_unit": "每個單位之資產淨值",
    "nav_per_creation_unit": "每個新增設單位之資產淨值",
    "cash_per_creation_unit": "每個新增設單位之實際現",
    "issued_units_hk": "已發行之單位 (香港單位)",
    "issued_units_base": "已發行之基金單位",
    "aum_hk": "管理資產總額  (香港單位)",
    "aum_total": "管理資產總額  (槓桿及反向產品總值)",
    "premium_discount": "溢價/折讓",
}


@dataclass(frozen=True)
class ProductRecord:
    source_file: str
    issuer: str
    product_name: str
    stock_code: str
    trade_date: date
    nav_per_unit: float
    nav_per_unit_currency: str
    nav_per_creation_unit: float
    nav_per_creation_unit_currency: str
    cash_per_creation_unit: float
    cash_per_creation_unit_currency: str
    issued_units_hk: float
    issued_units_base: float
    aum_hk: float
    aum_hk_currency: str
    aum_total: float
    aum_total_currency: str
    premium_discount_pct: float


@dataclass(frozen=True)
class ComparisonRow:
    record: ProductRecord
    nav_roc_pct: float | None
    underlying_close_krw: float | None
    underlying_close_usd: float | None
    usdkrw_rate: float | None
    underlying_roc_pct: float | None
    underlying_krw_levered_roc_pct: float | None
    underlying_usd_roc_pct: float | None
    underlying_usd_levered_roc_pct: float | None
    tracking_diff_pct: float | None

    def table_row(self) -> list[str]:
        record = self.record
        return [
            record.trade_date.isoformat(),
            f"{record.nav_per_unit:,.4f}",
            format_roc(self.nav_roc_pct),
            f"{self.underlying_close_krw:,.0f}" if self.underlying_close_krw is not None else "n/a",
            f"{self.underlying_close_usd:,.2f}" if self.underlying_close_usd is not None else "n/a",
            f"{self.usdkrw_rate:,.2f}" if self.usdkrw_rate is not None else "n/a",
            format_roc(self.underlying_roc_pct),
            format_roc(self.underlying_krw_levered_roc_pct),
            format_roc(self.underlying_usd_roc_pct),
            format_roc(self.underlying_usd_levered_roc_pct),
            format_roc(self.tracking_diff_pct),
            f"{record.nav_per_creation_unit:,.2f}",
            f"{record.cash_per_creation_unit:,.2f}",
            f"{record.issued_units_hk:,.0f}",
            f"{record.aum_hk:,.2f}",
            f"{record.premium_discount_pct:.2f}",
        ]

def format_roc(value: float | None) -> str:
    return "—" if value is None else f"{value:+.2f}"


def to_usd_price(krw_price: float, usdkrw_rate: float) -> float:
    """Convert KRW price to USD using KRW-per-USD spot rate."""
    return krw_price / usdkrw_rate


def build_comparison_rows(
    records: list[ProductRecord],
    krw_closes: dict[date, float],
    usdkrw_rates: dict[date, float],
) -> list[ComparisonRow]:
    sorted_records = sorted(records, key=lambda record: record.trade_date)
    rows: list[ComparisonRow] = []
    prev_record: ProductRecord | None = None
    prev_krw_close: float | None = None
    prev_usd_close: float | None = None

    for record in sorted_records:
        krw_close = krw_closes.get(record.trade_date)
        usdkrw_rate = usdkrw_rates.get(record.trade_date)
        usd_close = (
            to_usd_price(krw_close, usdkrw_rate)
            if krw_close is not None and usdkrw_rate is not None
            else None
        )

        nav_roc = None
        underlying_roc = None
        underlying_krw_levered_roc = None
        underlying_usd_roc = None
        underlying_usd_levered_roc = None
        tracking_diff = None

        if prev_record is not None:
            nav_roc = (
                (record.nav_per_unit - prev_record.nav_per_unit)
                / prev_record.nav_per_unit
                * 100
            )
            if prev_krw_close is not None and krw_close is not None:
                underlying_roc = (krw_close - prev_krw_close) / prev_krw_close * 100
                underlying_krw_levered_roc = underlying_roc * LEVERAGE_FACTOR
            if prev_usd_close is not None and usd_close is not None:
                underlying_usd_roc = (usd_close - prev_usd_close) / prev_usd_close * 100
                underlying_usd_levered_roc = underlying_usd_roc * LEVERAGE_FACTOR
                if nav_roc is not None:
                    tracking_diff = nav_roc - underlying_usd_levered_roc

        rows.append(
            ComparisonRow(
                record=record,
                nav_roc_pct=nav_roc,
                underlying_close_krw=krw_close,
                underlying_close_usd=usd_close,
                usdkrw_rate=usdkrw_rate,
                underlying_roc_pct=underlying_roc,
                underlying_krw_levered_roc_pct=underlying_krw_levered_roc,
                underlying_usd_roc_pct=underlying_usd_roc,
                underlying_usd_levered_roc_pct=underlying_usd_levered_roc,
                tracking_diff_pct=tracking_diff,
            )
        )
        prev_record = record
        if krw_close is not None:
            prev_krw_close = krw_close
        if usd_close is not None:
            prev_usd_close = usd_close

    return rows


TABLE_COLUMNS: list[tuple[str, Literal["left", "right"]]] = [
    ("日期", "left"),
    ("NAV/單位 (HKD)", "right"),
    ("NAV ROC (%)", "right"),
    ("660收(KRW)", "right"),
    ("660收(USD)", "right"),
    ("USD/KRW", "right"),
    ("660 ROC (%)", "right"),
    ("660 KRW 2x (%)", "right"),
    ("660 USD ROC (%)", "right"),
    ("660 USD 2x (%)", "right"),
    ("差異 (%)", "right"),
    ("設NAV (USD)", "right"),
    ("設現金 (USD)", "right"),
    ("已發行單位", "right"),
    ("AUM (USD)", "right"),
    ("溢/折 (%)", "right"),
]


def display_width(text: str) -> int:
    return sum(
        2 if unicodedata.east_asian_width(char) in ("F", "W") else 1
        for char in text
    )


def pad_cell(text: str, width: int, align: Literal["left", "right"]) -> str:
    gap = width - display_width(text)
    if gap <= 0:
        return text
    if align == "right":
        return " " * gap + text
    return text + " " * gap


def format_table(
    columns: list[tuple[str, Literal["left", "right"]]],
    rows: list[list[str]],
) -> str:
    headers = [header for header, _ in columns]
    aligns = [align for _, align in columns]

    widths = [display_width(header) for header in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], display_width(cell))

    col_sep = " │ "

    def fmt_row(cells: list[str]) -> str:
        return col_sep.join(
            pad_cell(cell, widths[i], aligns[i]) for i, cell in enumerate(cells)
        )

    separator = col_sep.join("─" * width for width in widths)
    lines = [fmt_row(headers), separator]
    lines.extend(fmt_row(row) for row in rows)
    return "\n".join(lines)


def format_records_table(
    records: list[ProductRecord],
    comparison_rows: list[ComparisonRow],
    underlying_ticker: str,
) -> str:
    if not records:
        return "(no records)"

    meta = records[0]
    header_lines = [
        f"發行商: {meta.issuer}",
        f"產品:   {meta.stock_code} {meta.product_name}",
        f"對標:   {underlying_ticker} (IBKR, SK hynix)",
        f"匯率:   {DEFAULT_FX_TICKER} — 660 USD = 660 KRW / USD/KRW",
        f"比較:   NAV ROC vs 660 USD ROC / 660 USD 2x / 差異(NAV ROC - 660 USD 2x)",
        "",
    ]
    table = format_table(TABLE_COLUMNS, [row.table_row() for row in comparison_rows])
    return "\n".join(header_lines + [table])


def emit_table(text: str, log_file: Path) -> None:
    print(text)
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(f"\n--- table {datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
        handle.write(text)
        handle.write("\n")


def save_table_csv(comparison_rows: list[ComparisonRow], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    headers = [header for header, _ in TABLE_COLUMNS]
    with output_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in comparison_rows:
            writer.writerow(row.table_row())


def setup_logging(log_dir: Path) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "7709_nav.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
        force=True,
    )
    logging.info("Logging to %s", log_file)
    return log_file


def find_row_by_label(sheet, label_key: str) -> int | None:
    needle = ROW_LABELS[label_key]
    for row_idx, row in enumerate(
        sheet.iter_rows(min_row=1, max_row=sheet.max_row, values_only=True),
        start=1,
    ):
        first_cell = row[0]
        if first_cell and needle in str(first_cell):
            return row_idx
    return None


def find_product_column(sheet) -> int:
    for row in sheet.iter_rows(min_row=1, max_row=20, values_only=True):
        for col_idx, value in enumerate(row):
            if str(value).strip() == PRODUCT_CODE:
                return col_idx

        for col_idx, value in enumerate(row):
            if value and PRODUCT_NAME in str(value):
                # Product name sits one column left of the value column.
                return col_idx + 1

    raise ValueError(f"Product {PRODUCT_CODE} ({PRODUCT_NAME}) not found in sheet")


def to_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise TypeError(f"Expected date/datetime, got {value!r}")


def read_cell(row: tuple, col: int) -> Any:
    return row[col]


def read_currency_value(row: tuple, value_col: int) -> tuple[str, float]:
    return str(read_cell(row, value_col - 1)), float(read_cell(row, value_col))


def read_value(row: tuple, value_col: int) -> float:
    return float(read_cell(row, value_col))


def read_text(row: tuple, value_col: int) -> str:
    return str(read_cell(row, value_col))


def get_row(sheet, row_num: int) -> tuple:
    return next(sheet.iter_rows(min_row=row_num, max_row=row_num, values_only=True))


def read_record(xlsx_path: Path) -> ProductRecord:
    workbook = openpyxl.load_workbook(xlsx_path, data_only=True)
    sheet = workbook["Report"]
    value_col = find_product_column(sheet)

    row_nums = {key: find_row_by_label(sheet, key) for key in ROW_LABELS}
    missing = [key for key, row in row_nums.items() if row is None]
    if missing:
        raise ValueError(f"Missing expected rows: {', '.join(missing)}")

    issuer_row = get_row(sheet, row_nums["issuer"])
    product_row = get_row(sheet, row_nums["product_name"])
    code_row = get_row(sheet, row_nums["stock_code"])
    date_row = get_row(sheet, row_nums["date"])
    nav_row = get_row(sheet, row_nums["nav_per_unit"])
    nav_creation_row = get_row(sheet, row_nums["nav_per_creation_unit"])
    cash_creation_row = get_row(sheet, row_nums["cash_per_creation_unit"])
    issued_hk_row = get_row(sheet, row_nums["issued_units_hk"])
    issued_base_row = get_row(sheet, row_nums["issued_units_base"])
    aum_hk_row = get_row(sheet, row_nums["aum_hk"])
    aum_total_row = get_row(sheet, row_nums["aum_total"])
    premium_row = get_row(sheet, row_nums["premium_discount"])

    nav_currency, nav_value = read_currency_value(nav_row, value_col)
    nav_creation_currency, nav_creation_value = read_currency_value(
        nav_creation_row, value_col
    )
    cash_creation_currency, cash_creation_value = read_currency_value(
        cash_creation_row, value_col
    )
    aum_hk_currency, aum_hk_value = read_currency_value(aum_hk_row, value_col)
    aum_total_currency, aum_total_value = read_currency_value(aum_total_row, value_col)

    return ProductRecord(
        source_file=xlsx_path.name,
        issuer=str(read_cell(issuer_row, 1)),
        product_name=str(read_cell(product_row, value_col - 1)),
        stock_code=read_text(code_row, value_col),
        trade_date=to_date(read_cell(date_row, value_col)),
        nav_per_unit=nav_value,
        nav_per_unit_currency=nav_currency,
        nav_per_creation_unit=nav_creation_value,
        nav_per_creation_unit_currency=nav_creation_currency,
        cash_per_creation_unit=cash_creation_value,
        cash_per_creation_unit_currency=cash_creation_currency,
        issued_units_hk=read_value(issued_hk_row, value_col),
        issued_units_base=read_value(issued_base_row, value_col),
        aum_hk=aum_hk_value,
        aum_hk_currency=aum_hk_currency,
        aum_total=aum_total_value,
        aum_total_currency=aum_total_currency,
        premium_discount_pct=read_value(premium_row, value_col),
    )


def read_all_records(csv_dir: Path) -> list[ProductRecord]:
    records: list[ProductRecord] = []
    for xlsx_path in sorted(csv_dir.glob("*.xlsx")):
        records.append(read_record(xlsx_path))
    return records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=f"Read daily data for {PRODUCT_CODE} {PRODUCT_NAME}"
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
        "--underlying-ticker",
        default=DEFAULT_UNDERLYING_TICKER,
        help=f"IBKR logical ticker for underlying (default: {DEFAULT_UNDERLYING_TICKER})",
    )
    parser.add_argument(
        "--fx-ticker",
        default=DEFAULT_FX_TICKER,
        help=f"IBKR Forex pair for USD/KRW (default: {DEFAULT_FX_TICKER})",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=DEFAULT_OUTPUT_CSV,
        help=f"Path to save table CSV (default: {DEFAULT_OUTPUT_CSV})",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    log_file = setup_logging(args.log_dir)

    if not args.csv_dir.is_dir():
        logging.error("CSV directory not found: %s", args.csv_dir)
        raise SystemExit(1)

    xlsx_files = list(args.csv_dir.glob("*.xlsx"))
    if not xlsx_files:
        logging.warning("No xlsx files found in %s", args.csv_dir)
        return

    logging.info(
        "Reading %d file(s) for %s %s from %s",
        len(xlsx_files),
        PRODUCT_CODE,
        PRODUCT_NAME,
        args.csv_dir,
    )

    records = read_all_records(args.csv_dir)
    trade_dates = [record.trade_date for record in records]

    logging.info("Connecting to IBKR for daily closes...")
    ib = connect_ibkr()
    try:
        logging.info("Fetching IBKR daily closes for %s", args.underlying_ticker)
        krw_closes = fetch_closes(args.underlying_ticker, trade_dates, ib=ib)
        logging.info("Fetching IBKR FX for %s", args.fx_ticker)
        usdkrw_rates = fetch_closes(args.fx_ticker, trade_dates, ib=ib)
    finally:
        ib.disconnect()

    missing_stock = [d.isoformat() for d in trade_dates if d not in krw_closes]
    missing_fx = [d.isoformat() for d in trade_dates if d not in usdkrw_rates]
    if missing_stock:
        logging.warning(
            "Missing %s close on NAV date(s): %s",
            args.underlying_ticker,
            ", ".join(missing_stock),
        )
    if missing_fx:
        logging.warning(
            "Missing %s rate on NAV date(s): %s",
            args.fx_ticker,
            ", ".join(missing_fx),
        )

    comparison_rows = build_comparison_rows(records, krw_closes, usdkrw_rates)
    emit_table(
        format_records_table(records, comparison_rows, args.underlying_ticker),
        log_file,
    )
    save_table_csv(comparison_rows, args.output_csv)
    logging.info("Saved table CSV to %s", args.output_csv)
    logging.info("Done. Loaded %d daily record(s).", len(records))


if __name__ == "__main__":
    main()
