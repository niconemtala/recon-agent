"""Load the input CSVs into typed, immutable records.

Everything downstream works on these records, never on raw CSV dicts, so a
typo in a column name fails here, once, instead of silently somewhere else.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

HERE = Path(__file__).parent


@dataclass(frozen=True)
class BankLine:
    line_id: str
    date: date
    account: str
    currency: str
    amount: Decimal          # negative = money out, positive = money in
    description: str
    memo: str
    suggested_category: str
    suggestion: str          # "green" or "blue": the accounting software's confidence in its own guess


@dataclass(frozen=True)
class LedgerEntry:
    entry_id: str
    date: date
    type: str                # bill, journal, credit
    account: str
    currency: str
    amount: Decimal
    counterparty: str
    memo: str
    ref: str


@dataclass(frozen=True)
class Reimbursement:
    request_id: str
    employee: str
    amount: Decimal
    currency: str
    approved: bool
    paid: bool
    date_paid: Optional[date]
    payment_ref: str
    nature: str


def _rows(path: Path) -> List[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _date(s: str) -> date:
    return date.fromisoformat(s)


def load_bank(path: Path) -> List[BankLine]:
    return [
        BankLine(
            line_id=r["line_id"],
            date=_date(r["date"]),
            account=r["account"],
            currency=r["currency"],
            amount=Decimal(r["amount"]),
            description=r["description"],
            memo=r["memo"],
            suggested_category=r["suggested_category"],
            suggestion=r["suggestion"],
        )
        for r in _rows(path)
    ]


def load_ledger(*paths: Path) -> List[LedgerEntry]:
    """Several paths so run 2 can load the run 1 ledger plus the additions."""
    out: List[LedgerEntry] = []
    for path in paths:
        for r in _rows(path):
            out.append(
                LedgerEntry(
                    entry_id=r["entry_id"],
                    date=_date(r["date"]),
                    type=r["type"],
                    account=r["account"],
                    currency=r["currency"],
                    amount=Decimal(r["amount"]),
                    counterparty=r["counterparty"],
                    memo=r["memo"],
                    ref=r["ref"],
                )
            )
    return out


def load_vendor_rules(path: Path) -> Dict[str, str]:
    """vendor name -> category. The only suggestions the agent may trust."""
    return {r["vendor"]: r["category"] for r in _rows(path)}


def load_reimbursements(path: Path) -> List[Reimbursement]:
    return [
        Reimbursement(
            request_id=r["request_id"],
            employee=r["employee"],
            amount=Decimal(r["amount"]),
            currency=r["currency"],
            approved=r["approved"] == "yes",
            paid=r["paid"] == "yes",
            date_paid=_date(r["date_paid"]) if r["date_paid"] else None,
            payment_ref=r["payment_ref"],
            nature=r["nature"],
        )
        for r in _rows(path)
    ]
