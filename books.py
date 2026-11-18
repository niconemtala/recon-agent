"""A pretend set of books the agent can post into, with the delta check.

This stands in for QBO. It is deliberately small:
  - an Entry is a dated record with "legs": (account, currency, amount)
  - a bank account's RECONCILED BALANCE is the sum of its legs on entries
    that have been tied to a bank line

The delta check (spec rule 4): before each action we write down what the
reconciled balance of each bank account SHOULD move by (the bank line's own
amount). After the action we measure what it ACTUALLY moved by, from the
entries themselves. If the two differ, something went wrong (a wrong
remainder, a double post, a match to the wrong entry), and the run stops.

The check is only worth something because "intended" and "actual" are
worked out separately: intended comes from the bank feed, actual comes from
adding up the legs in the books.

A second check: every entry the agent writes must balance (its legs add up
to zero), or it is refused. Entries already in the ledger extract are not
checked, because the extract only shows one side of them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Tuple

from loader import BankLine, LedgerEntry
from matcher import Decision

Leg = Tuple[str, str, Decimal]   # (account, currency, amount)


class DeltaError(Exception):
    """The books moved by a different amount than intended. Stop the run."""


@dataclass
class Entry:
    entry_id: str
    date: str
    memo: str
    legs: List[Leg]
    bank_lines: List[str] = field(default_factory=list)   # bank lines it is reconciled to
    source: str = "ledger"                                # "ledger" (already in books) or "agent"


class Books:
    def __init__(self, ledger: List[LedgerEntry], bank: List[BankLine]):
        self.bank_accounts = {b.account for b in bank}
        self.entries: Dict[str, Entry] = {}
        self.excluded: List[str] = []
        self.balanced: List[str] = []                           # entries checked: legs add up to zero
        self.cross_currency: List[Tuple[str, Decimal]] = []     # (entry, implied rate) for conversions
        self._next = 1
        for e in ledger:
            # Journals booked straight to a bank account have a bank leg already
            # (the payroll relief journals). Bills sit in Accounts payable until paid.
            self.entries[e.entry_id] = Entry(
                e.entry_id, str(e.date), e.memo,
                legs=[(e.account, e.currency, e.amount)],
            )

    # ------------------------------------------------------------ measuring

    def reconciled_balance(self, account: str) -> Decimal:
        return sum(
            (amt for en in self.entries.values() if en.bank_lines
             for acct, _cur, amt in en.legs if acct == account),
            Decimal("0"),
        )

    def is_reconciled(self, line_id: str) -> bool:
        return line_id in self.excluded or any(line_id in en.bank_lines for en in self.entries.values())

    # ------------------------------------------------------------ changing

    def _new(self, b: BankLine, memo: str, legs: List[Leg], lines: List[str]) -> Entry:
        """Write an entry, but only if it balances (double entry: what goes out
        of one account goes into another, so the legs add up to zero)."""
        en = Entry(f"A{self._next:03d}", str(b.date), memo, legs, list(lines), source="agent")
        currencies = {cur for _acct, cur, _amt in legs}
        if len(currencies) == 1:
            total = sum((amt for _a, _c, amt in legs), Decimal("0"))
            if total != 0:
                raise DeltaError(f"{b.line_id}: entry {en.entry_id} does not balance, legs add up to "
                                 f"{total} [derived] instead of 0")
            self.balanced.append(en.entry_id)
        else:
            # A conversion has one leg in GBP and one in USD. They can only be
            # compared through an exchange rate, and the only honest rate is the
            # one the two legs imply. We record it rather than invent one.
            out = next(-amt for _a, _c, amt in legs if amt < 0)
            inn = next(amt for _a, _c, amt in legs if amt > 0)
            self.cross_currency.append((en.entry_id, (inn / out).quantize(Decimal("0.000001"))))
        self._next += 1
        self.entries[en.entry_id] = en
        return en

    def apply(self, d: Decision, b: BankLine, bank_by_id: Dict[str, BankLine]) -> str:
        """Apply one decision and run the delta check. Returns a short note of
        what was done. Raises DeltaError if the books moved by the wrong amount."""
        if self.is_reconciled(b.line_id):
            return "already applied with its pair"

        intended: Dict[str, Decimal] = {b.account: b.amount}
        if d.pair_line_id:
            pair = bank_by_id[d.pair_line_id]
            intended[pair.account] = intended.get(pair.account, Decimal("0")) + pair.amount
        if d.action == "exclude":
            intended = {acct: Decimal("0") for acct in intended}   # excluded lines never touch the books
        before = {acct: self.reconciled_balance(acct) for acct in intended}

        note = self._do(d, b, bank_by_id)

        for acct, want in intended.items():
            got = self.reconciled_balance(acct) - before[acct]
            if got != want:
                raise DeltaError(f"{b.line_id} ({d.action}): {acct} should move by {want} [read] "
                                 f"but moved by {got} [derived]")
        return note

    def _do(self, d: Decision, b: BankLine, bank_by_id: Dict[str, BankLine]) -> str:
        if d.action == "post":
            en = self._new(b, f"{b.description} -> {d.category}",
                           [(b.account, b.currency, b.amount), (d.category, b.currency, -b.amount)], [b.line_id])
            return f"posted as {en.entry_id} to {d.category}"

        if d.action in ("match", "match_with_remainder"):
            le = self.entries[d.ledger_entry_id]
            if any(acct == b.account for acct, _c, _a in le.legs):
                # A journal already on this bank account: tie the bank line to it.
                le.bank_lines.append(b.line_id)
                note = f"matched to {le.entry_id}"
            else:
                # A bill in Accounts payable: record the payment that clears it.
                pay = self._new(b, f"payment of {le.entry_id}",
                                [(b.account, b.currency, b.amount), ("Accounts payable", b.currency, -b.amount)],
                                [b.line_id])
                note = f"matched to {le.entry_id} via payment {pay.entry_id}"
            if d.action == "match_with_remainder":
                fee = self._new(b, f"remainder of {b.line_id}",
                                [(b.account, b.currency, -d.remainder), (d.remainder_category, b.currency, d.remainder)],
                                [b.line_id])
                note += f", remainder {d.remainder} to {d.remainder_category} as {fee.entry_id}"
            return note

        if d.action == "transfer":
            pair = bank_by_id[d.pair_line_id]
            en = self._new(b, f"transfer {b.account} -> {pair.account}",
                           [(b.account, b.currency, b.amount), (pair.account, pair.currency, pair.amount)],
                           [b.line_id, pair.line_id])
            return f"transfer {en.entry_id} with {pair.line_id}"

        if d.action == "exclude":
            self.excluded.append(b.line_id)
            if d.pair_line_id:
                self.excluded.append(d.pair_line_id)
            return "excluded" + (f" with {d.pair_line_id}" if d.pair_line_id else "")

        raise ValueError(f"books cannot apply action {d.action}")
