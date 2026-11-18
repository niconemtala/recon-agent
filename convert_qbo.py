"""Convert QuickBooks Online exports into this project's two file formats.

Two QBO exports are expected (column names from Intuit's help pages and
community threads; see the README in qbo_exports/):

  bank    Banking -> For review -> Export. One bank account per file.
          Typical columns: Date, Description, Payee, Category or match,
          Spent, Received (or one Amount column).
  ledger  Reports -> Transaction List by Date -> Export to CSV.
          Typical columns: Date, Transaction Type, Num, Name,
          Memo/Description, Account, Split, Amount (+ Currency if multicurrency).

Tolerant where it is safe, strict where it is not:
  - column names are matched case-insensitively against known aliases
  - report title rows above the header and TOTAL / footer rows are skipped
  - amounts may carry currency signs, thousands commas or (brackets)
  - it STOPS and asks instead of guessing when:
      * dates could be day/month or month/day (pass --dates dmy or mdy)
      * a bank file only has Debit/Credit columns (their sign depends on whose
        point of view, so it asks for --debit-is out|in)
      * a required column is missing (it names it)
  - every skipped row is listed with its reason

The original export is never changed. The converted file is written to
qbo_exports/converted/<same name>.csv.

Already-booked bank items (Expense, Cheque, Bill Payment, Deposit, Sales
Receipt, Receive Payment) are kept, so their bank lines match instead of being
posted twice. The bank account name given with --account must be the same
name QBO uses in the ledger's Account column, or they cannot meet.

Built from documentation, not from a real export: check the first real file
it converts against QBO before trusting it.

Usage:
  python3 convert_qbo.py bank   "qbo_exports/For review.csv" --account GBP-OPS --currency GBP [--dates dmy]
  python3 convert_qbo.py ledger "qbo_exports/Transaction List by Date.csv" --currency GBP [--dates dmy]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from loader import HERE

OUT_DIR = HERE / "qbo_exports" / "converted"

ALIASES = {
    "date": ["date", "transaction date", "txn date"],
    "description": ["description", "bank detail", "bank description", "memo/description"],
    "payee": ["payee", "name", "vendor", "customer/vendor"],
    "category": ["category or match", "category", "account", "category/match"],
    "spent": ["spent", "payment", "withdrawal", "money out"],
    "received": ["received", "deposit", "money in"],
    "amount": ["amount", "net amount"],
    "debit": ["debit"],
    "credit": ["credit"],
    "type": ["transaction type", "type", "txn type"],
    "num": ["num", "no.", "number", "ref #", "ref no.", "reference"],
    "memo": ["memo/description", "memo", "description"],
    "account": ["account", "posting account"],
    "currency": ["currency"],
}

TYPE_MAP = {"bill": "bill", "journal entry": "journal", "journal": "journal",
            "vendor credit": "credit", "supplier credit": "credit", "credit card credit": "credit"}
# Money already booked straight against a bank account. Kept (not skipped) so a
# bank line for it MATCHES instead of being posted a second time. Stored with the
# bank's sign: money out negative, money in positive.
BANK_BOOKED = {"expense": ("expense", -1), "check": ("expense", -1), "cheque": ("expense", -1),
               "credit card expense": ("expense", -1), "bill payment": ("payment", -1),
               "bill payment (check)": ("payment", -1), "bill payment (cheque)": ("payment", -1),
               "deposit": ("deposit", 1), "sales receipt": ("deposit", 1),
               "receive payment": ("deposit", 1), "payment": ("deposit", 1)}


class Stop(Exception):
    pass


def _norm(s: str) -> str:
    return s.strip().lower()


def find_header(rows: List[List[str]], must: List[str]) -> Tuple[int, Dict[str, int]]:
    """QBO reports put a company name, report title and date range above the
    real header. Look in the first 15 rows for one that has every required field."""
    for i, row in enumerate(rows[:15]):
        cols = {_norm(c): j for j, c in enumerate(row) if c.strip()}
        found = {}
        for field, names in ALIASES.items():
            for n in names:
                if n in cols:
                    found[field] = cols[n]
                    break
        if all(any(f in found for f in alt.split("|")) for alt in must):
            return i, found
    raise Stop("could not find a header row with the columns needed: " +
               ", ".join(m.replace("|", " or ") for m in must))


def detect(path: Path) -> Optional[str]:
    """'bank', 'ledger' or None, judged from the columns."""
    rows = _read(path)
    try:
        find_header(rows, ["type", "date", "amount", "payee"])
        return "ledger"
    except Stop:
        pass
    try:
        find_header(rows, ["date", "description|payee", "amount|spent|received|debit"])
        return "bank"
    except Stop:
        return None


def _read(path: Path) -> List[List[str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def parse_amount(s: str) -> Optional[Decimal]:
    s = s.strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = re.sub(r"[£$€,\s()]", "", s)
    try:
        v = Decimal(s)
    except InvalidOperation:
        raise Stop(f"cannot read '{s}' as an amount")
    return -v if neg else v


def parse_date(s: str, order: Optional[str]) -> date:
    s = s.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return date.fromisoformat(s)
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", s)
    if not m:
        raise Stop(f"cannot read '{s}' as a date")
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    y += 2000 if y < 100 else 0
    if order == "dmy":
        return date(y, b, a)
    if order == "mdy":
        return date(y, a, b)
    raise Stop("dates could be day/month or month/day: rerun with --dates dmy or --dates mdy")


def _check_dates(values: List[str], order: Optional[str]) -> Optional[str]:
    """If any date has a first part above 12 it must be day-first (and vice
    versa). Only when every date is ambiguous do we need the human."""
    if order:
        return order
    firsts, seconds = [], []
    for v in values:
        m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-]\d{2,4}", v.strip())
        if m:
            firsts.append(int(m.group(1)))
            seconds.append(int(m.group(2)))
    if any(f > 12 for f in firsts):
        return "dmy"
    if any(s > 12 for s in seconds):
        return "mdy"
    return None


def _data_rows(rows, start):
    """Rows after the header that look like transactions: skip blanks, TOTAL lines and footers."""
    skipped = []
    out = []
    for n, row in enumerate(rows[start + 1:], start=start + 2):
        text = " ".join(row).strip()
        if not text:
            continue
        if re.match(r"^(total|grand total)\b", row[0].strip().lower()) or \
                re.search(r"(accrual|cash) basis", text.lower()):
            skipped.append((n, "total or footer row"))
            continue
        out.append((n, row))
    return out, skipped


def convert_bank(path: Path, account: str, currency: str, dates: Optional[str], debit_is: Optional[str]):
    rows = _read(path)
    h, col = find_header(rows, ["date", "description|payee", "amount|spent|received|debit"])
    data, skipped = _data_rows(rows, h)
    get = lambda row, f: row[col[f]].strip() if f in col and col[f] < len(row) else ""
    order = _check_dates([get(r, "date") for _, r in data], dates)
    if "amount" not in col and "spent" not in col and "received" not in col:
        if not debit_is:
            raise Stop("this file has Debit/Credit columns: rerun with --debit-is out (bank statement view) "
                       "or --debit-is in (books view)")
    out = []
    stem = re.sub(r"\W+", "", path.stem)[:6].upper() or "Q"
    for n, row in data:
        raw_date = get(row, "date")
        if not raw_date:
            skipped.append((n, "no date"))
            continue
        d = parse_date(raw_date, order)
        if "amount" in col:
            amt = parse_amount(get(row, "amount"))
        elif "spent" in col or "received" in col:
            spent, recd = parse_amount(get(row, "spent")), parse_amount(get(row, "received"))
            amt = (recd or Decimal("0")) - (spent or Decimal("0"))
            if spent is None and recd is None:
                amt = None
        else:
            deb, cre = parse_amount(get(row, "debit")), parse_amount(get(row, "credit"))
            sign = -1 if debit_is == "out" else 1
            amt = sign * (deb or 0) - sign * (cre or 0) if (deb is not None or cre is not None) else None
        if amt is None:
            skipped.append((n, "no amount"))
            continue
        payee, desc = get(row, "payee"), get(row, "description")
        # QBO's Payee is the cleaned-up vendor name (what the vendor rules match on);
        # the raw bank text goes in the memo so nothing is lost.
        out.append({
            "line_id": f"{stem}{len(out) + 1:03d}", "date": d.isoformat(), "account": account,
            "currency": currency, "amount": f"{amt:.2f}", "description": payee or desc,
            "memo": desc if payee else "", "suggested_category": get(row, "category"),
            "suggestion": "blue",   # the export has no confidence flag: treat every suggestion as unconfirmed
        })
    return out, skipped


def convert_ledger(path: Path, currency: str, dates: Optional[str]):
    rows = _read(path)
    h, col = find_header(rows, ["type", "date", "amount", "payee"])
    data, skipped = _data_rows(rows, h)
    get = lambda row, f: row[col[f]].strip() if f in col and col[f] < len(row) else ""
    order = _check_dates([get(r, "date") for _, r in data], dates)
    out = []
    for n, row in data:
        raw_date, raw_type = get(row, "date"), get(row, "type")
        if not raw_date or not raw_type:
            skipped.append((n, "no date or no transaction type"))
            continue
        kind, sign = TYPE_MAP.get(_norm(raw_type)), None
        if kind is None and _norm(raw_type) in BANK_BOOKED:
            kind, sign = BANK_BOOKED[_norm(raw_type)]
        if kind is None:
            # e.g. Transfer: its sign depends on which side you read it from.
            skipped.append((n, f"type '{raw_type}' not handled: check this one by hand"))
            continue
        amt = parse_amount(get(row, "amount"))
        if amt is None:
            skipped.append((n, "no amount"))
            continue
        if sign is not None:
            if not get(row, "account"):
                skipped.append((n, f"{raw_type} with no Account column value: cannot tell which bank it hit"))
                continue
            amt = sign * abs(amt)
        num = get(row, "num")
        out.append({
            "entry_id": f"Q{len(out) + 1:03d}", "date": parse_date(raw_date, order).isoformat(), "type": kind,
            "account": get(row, "account") or ("Accounts payable" if kind in ("bill", "credit") else ""),
            "currency": get(row, "currency") or currency, "amount": f"{amt:.2f}",
            "counterparty": get(row, "payee"), "memo": get(row, "memo"), "ref": num,
        })
    return out, skipped


BANK_FIELDS = ["line_id", "date", "account", "currency", "amount", "description", "memo",
               "suggested_category", "suggestion"]
LEDGER_FIELDS = ["entry_id", "date", "type", "account", "currency", "amount", "counterparty", "memo", "ref"]


def write(rows: List[dict], fields: List[str], source: Path) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / (source.stem + ".csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Convert a QBO export into this project's format")
    ap.add_argument("kind", choices=["bank", "ledger"])
    ap.add_argument("file", type=Path)
    ap.add_argument("--account", help="bank account name, e.g. GBP-OPS (bank files only)")
    ap.add_argument("--currency", required=True, help="currency of the file, e.g. GBP")
    ap.add_argument("--dates", choices=["dmy", "mdy"], help="day/month order, if the file is ambiguous")
    ap.add_argument("--debit-is", choices=["out", "in"], help="only for bank files with Debit/Credit columns")
    a = ap.parse_args()
    src = a.file if a.file.is_absolute() else HERE / a.file
    try:
        if a.kind == "bank":
            if not a.account:
                raise Stop("a For review export covers one bank account: say which with --account")
            rows, skipped = convert_bank(src, a.account, a.currency, a.dates, a.debit_is)
            out = write(rows, BANK_FIELDS, src)
        else:
            rows, skipped = convert_ledger(src, a.currency, a.dates)
            out = write(rows, LEDGER_FIELDS, src)
    except Stop as exc:
        sys.exit(f"STOP: {exc}. Nothing was written.")
    print(f"wrote {out.relative_to(HERE)}: {len(rows)} rows")
    for n, why in skipped:
        print(f"  skipped row {n}: {why}")
