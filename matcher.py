"""Deterministic matcher: pair bank lines with ledger entries already in the books.

Two passes, strictest first:
  1. exact amount + the ledger ref appears in the bank memo
  2. exact amount + same counterparty, dates within 3 days

Each ledger entry can be claimed by at most one bank line. That one-to-one
rule is what makes a duplicate payment stand out: the second payment finds
its bill already taken and stays unmatched.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional

from loader import BankLine, LedgerEntry

DATE_WINDOW_DAYS = 3


@dataclass
class Decision:
    line_id: str
    action: str                       # post, match, match_with_remainder, transfer, exclude, park
    ledger_entry_id: Optional[str] = None
    category: Optional[str] = None
    reason: str = ""
    needs_approval: bool = False      # tier 3: a human must say yes before this happens
    remainder: Optional[Decimal] = None           # only for match_with_remainder
    remainder_category: Optional[str] = None
    pair_line_id: Optional[str] = None  # the other leg, for transfers and out-and-back refunds
    question: str = ""                # only for park: what the human is asked
    park_kind: str = ""               # only for park: what kind of gap, e.g. unknown_payee, stale_rule
    rule_id: str = ""                 # the learning-log entry this decision relied on, if any
    first_use: bool = False           # tier 2: first time that stored decision was applied
    written_by: str = "rules"         # "rules" or "model": who wrote reason + question


def _same_money(b: BankLine, e: LedgerEntry, bank_accounts: set) -> bool:
    # Direction matters, not just size. A journal booked on the bank account
    # has the same sign as the bank line. A bill (owed, positive in Accounts
    # payable) is paid by money going OUT; a supplier credit (negative) comes
    # back as money IN. So a 480 refund can match the credit note, never the
    # original 480 bill.
    if b.currency != e.currency:
        return False
    if e.account in bank_accounts:
        return b.amount == e.amount
    return b.amount == -e.amount


def _ref_in_memo(b: BankLine, e: LedgerEntry) -> bool:
    # Whole-token comparison, not substring, so ref "INV-22" could never
    # match a memo saying "INV-2207".
    return bool(e.ref) and e.ref in b.memo.split()


def _same_counterparty(b: BankLine, e: LedgerEntry) -> bool:
    return b.description.strip().lower() == e.counterparty.strip().lower()


def match(bank: List[BankLine], ledger: List[LedgerEntry]) -> Dict[str, Decision]:
    """Return a Decision for every bank line it can match. Lines it cannot
    match are simply absent: deciding what to do with them is not this
    module's job."""
    claimed: set = set()
    decisions: Dict[str, Decision] = {}
    bank_accounts = {b.account for b in bank}

    # Date order, so when two payments compete for one bill the earlier
    # payment wins and the later one is the one left over as the suspect.
    ordered = sorted(bank, key=lambda b: (b.date, b.line_id))

    # Pass 1: amount + ref. A shared ref is the strongest evidence there is.
    for b in ordered:
        for e in ledger:
            if e.entry_id in claimed:
                continue
            if _same_money(b, e, bank_accounts) and _ref_in_memo(b, e):
                claimed.add(e.entry_id)
                decisions[b.line_id] = Decision(
                    b.line_id, "match", ledger_entry_id=e.entry_id,
                    reason=f"amount {abs(b.amount)} {b.currency} and ref {e.ref} both agree [read]",
                )
                break

    # Pass 2: amount + counterparty within the date window, for lines pass 1
    # left alone. If two entries tie, we refuse to pick: that is a guess.
    for b in ordered:
        if b.line_id in decisions:
            continue
        candidates = [
            e for e in ledger
            if e.entry_id not in claimed
            and _same_money(b, e, bank_accounts)
            and _same_counterparty(b, e)
            and abs((b.date - e.date).days) <= DATE_WINDOW_DAYS
        ]
        if len(candidates) != 1:
            continue
        e = candidates[0]
        claimed.add(e.entry_id)
        decisions[b.line_id] = Decision(
            b.line_id, "match", ledger_entry_id=e.entry_id,
            reason=(f"amount {abs(b.amount)} {b.currency} and counterparty "
                    f"{e.counterparty} agree, {abs((b.date - e.date).days)} day(s) apart [read]"),
        )

    return decisions
