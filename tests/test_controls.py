"""The controls, tested by breaking them on purpose.

Each test plants one failure and checks the agent refuses it:
  - a fee booked at the wrong amount stops the run (delta check)
  - an entry that is out by 1p is refused (double entry)
  - an answer it can't read saves nothing to memory

Run: python3 -m unittest
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from books import Books, DeltaError          # noqa: E402
from loader import BankLine, LedgerEntry      # noqa: E402
from matcher import Decision                  # noqa: E402


def bank_line(amount: str, line_id: str = "B001") -> BankLine:
    return BankLine(line_id, date(2026, 10, 1), "Bank GBP", "GBP", Decimal(amount),
                    "Test Supplier", "INV-1001", "Software & apps", "green")


def journal(amount: str) -> LedgerEntry:
    """A transfer already booked on the bank account, like the payroll relief journals."""
    return LedgerEntry("L001", date(2026, 9, 30), "journal", "Bank GBP", "GBP",
                       Decimal(amount), "PayrollCo", "Payroll relief", "JE-1001")


class DeltaCheck(unittest.TestCase):
    def test_right_fee_passes(self):
        b = bank_line("-105.00")
        books = Books([journal("-100.00")], [b])
        d = Decision("B001", "match_with_remainder", ledger_entry_id="L001",
                     remainder=Decimal("5.00"), remainder_category="Bank fees")
        books.apply(d, b, {b.line_id: b})
        self.assertTrue(books.is_reconciled("B001"))

    def test_wrong_fee_stops_the_run(self):
        b = bank_line("-105.00")
        books = Books([journal("-100.00")], [b])
        d = Decision("B001", "match_with_remainder", ledger_entry_id="L001",
                     remainder=Decimal("4.00"), remainder_category="Bank fees")   # should be 5.00
        with self.assertRaises(DeltaError):
            books.apply(d, b, {b.line_id: b})

    def test_entry_out_by_one_penny_is_refused(self):
        b = bank_line("-50.00")
        books = Books([], [b])
        with self.assertRaisesRegex(DeltaError, "does not balance"):
            books._new(b, "out by 1p", [("Bank GBP", "GBP", Decimal("-50.00")),
                                        ("Software & apps", "GBP", Decimal("49.99"))], ["B001"])


class Memory(unittest.TestCase):
    def test_unreadable_answer_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "repo"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (work / "learning_log.json").unlink(missing_ok=True)
            (work / "bad_answers.csv").write_text(
                "about,decision,becomes\n"
                "Skyline Card Plan,It's software,rule: payee Skyline Card Plan Software & apps\n",  # no '->'
                encoding="utf-8")
            done = subprocess.run([sys.executable, "learn.py", "bad_answers.csv", "--after-run", "1"],
                                  cwd=work, capture_output=True, text=True)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("nothing was saved", done.stderr)
            self.assertFalse((work / "learning_log.json").exists())


if __name__ == "__main__":
    unittest.main()
