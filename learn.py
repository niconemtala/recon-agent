"""Step 6: turn the human's answers into learning-log entries the agent can use.

Usage: python3 learn.py human_decisions_after_run1.csv --after-run 1

Each row of the answers file has a 'becomes' column written in one of three
shapes, and each shape becomes one kind of entry:

  rule: <conditions> -> <category> ...    -> decision_register
  standing approval: ...                  -> standing_approvals
  known trap: ...                         -> known_traps

Conditions are joined with '+': a vendor name, 'memo contains X',
'amount X', 'description X on ACCOUNT'.

Two principles:
  - If a row cannot be read with certainty, STOP and say which one. A
    half-understood rule is worse than no rule.
  - Every rule records the bank line(s) it was learned from ('seen'), found by
    re-reading that run's bank feed. That gives each rule a history, which is
    what lets the agent notice later when the rule no longer fits.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

import learning_log
from loader import HERE, BankLine, load_bank

CADENCES = ("weekly", "monthly", "quarterly", "annually", "yearly")
NOTE_WORDS = ("override", "never", "note")


class CannotParse(Exception):
    pass


def _parse_rule(about: str, decision: str, becomes: str) -> dict:
    body = becomes[len("rule:"):].strip()
    main, *extras = [p.strip() for p in body.split(";")]
    if "->" not in main:
        raise CannotParse("no '->' between conditions and category")
    cond_text, target = [p.strip() for p in main.split("->", 1)]

    # A bracket at the end is either part of the category, like "(asset)", or a
    # note to the reader, like "(never Contract labour)". Notes start with a known word.
    note = ""
    m = re.match(r"^(.*?)\s*\(([^)]*)\)$", target)
    if m and m.group(2).split()[0].lower() in NOTE_WORDS:
        target, note = m.group(1).strip(), m.group(2)

    match = {}
    for c in [c.strip() for c in cond_text.split("+")]:
        if c.lower().startswith("memo contains "):
            match["memo_contains"] = c[len("memo contains "):].strip()
        elif c.lower().startswith("amount "):
            match["amount"] = str(Decimal(c[len("amount "):].strip()))
        elif c.lower().startswith("description "):
            rest = c[len("description "):].strip()
            if " on " in rest:
                rest, account = rest.split(" on ", 1)
                match["account"] = account.strip()
            match["description"] = rest.strip()
        elif c:
            match["description"] = c
        else:
            raise CannotParse(f"empty condition in '{cond_text}'")
    if "description" not in match:
        raise CannotParse("a rule needs a vendor or description to match on")

    alias = ""
    for x in extras:
        am = re.match(r"note vendor alias (.+)", x)
        if am:
            alias = am.group(1).strip()
        elif x:
            raise CannotParse(f"unknown extra '{x}'")

    cadence = next((c for c in CADENCES if c in decision.lower()), "")
    return {"match": match, "category": target, "note": note, "alias": alias, "cadence": cadence}


def _parse_approval(about: str, becomes: str) -> dict:
    text = (about + " " + becomes).lower()
    if "payrollco" in text and "under" in text:
        lm = re.search(r"under\s+(\d+(?:\.\d+)?)", text)
        if not lm:
            raise CannotParse("payroll fragment approval without a limit")
        return {"check": "payroll_fragment", "vendor": "PayrollCo", "limit": lm.group(1)}
    if "out-and-back" in text:
        return {"check": "same_day_out_and_back"}
    raise CannotParse("approval does not map to any check the agent has")


def _parse_trap(becomes: str) -> dict:
    if "invoice ref" in becomes.lower():
        return {"check": "duplicate_ref"}
    raise CannotParse("trap does not map to any check the agent has")


def rule_matches(match: dict, b: BankLine) -> bool:
    """Shared with rules.py: does this bank line fit a stored rule's conditions?"""
    if b.description != match["description"]:
        return False
    if "memo_contains" in match and match["memo_contains"].lower() not in b.memo.lower():
        return False
    if "amount" in match and abs(b.amount) != Decimal(match["amount"]):
        return False
    if "account" in match and b.account != match["account"]:
        return False
    return True


def learn(answers: Path, after_run: int, bank_feed: Path) -> dict:
    bank = load_bank(bank_feed)
    log = learning_log.load()
    # Re-learning the same run replaces its entries instead of duplicating them.
    for section in ("decision_register", "standing_approvals", "known_traps"):
        log[section] = [e for e in log[section] if e["learned_after_run"] != after_run]

    with open(answers, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    problems: List[str] = []
    counters = {"DR": 0, "SA": 0, "KT": 0}
    for row in rows:
        about, decision, becomes = row["about"], row["decision"], row["becomes"].strip()
        base = {"about": about, "human_said": decision, "becomes": becomes,
                "learned_after_run": after_run, "learned_on": str(date.today())}
        try:
            if becomes.lower().startswith("rule:"):
                parsed = _parse_rule(about, decision, becomes)
                seen = [{"line_id": b.line_id, "date": str(b.date), "run": after_run, "applied": False}
                        for b in bank if rule_matches(parsed["match"], b)]
                counters["DR"] += 1
                log["decision_register"].append({"id": f"DR-{after_run}.{counters['DR']}", **base, **parsed,
                                                 "seen": seen})
            elif becomes.lower().startswith("standing approval"):
                counters["SA"] += 1
                log["standing_approvals"].append({"id": f"SA-{after_run}.{counters['SA']}", **base,
                                                  **_parse_approval(about, becomes)})
            elif becomes.lower().startswith("known trap"):
                counters["KT"] += 1
                log["known_traps"].append({"id": f"KT-{after_run}.{counters['KT']}", **base,
                                           **_parse_trap(becomes)})
            else:
                raise CannotParse("'becomes' must start with rule:, standing approval or known trap")
        except (CannotParse, ArithmeticError) as exc:
            problems.append(f"'{about}': {exc}")

    if problems:
        sys.exit("STOP: could not read these answers with certainty, nothing was saved:\n  "
                 + "\n  ".join(problems))
    learning_log.save(log)
    return log


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Load the human's answers into the learning log")
    p.add_argument("answers", type=Path)
    p.add_argument("--after-run", type=int, required=True)
    args = p.parse_args()
    log = learn(HERE / args.answers, args.after_run, HERE / f"bank_feed_run{args.after_run}.csv")
    for section in ("decision_register", "standing_approvals", "known_traps"):
        for e in [e for e in log[section] if e["learned_after_run"] == args.after_run]:
            extra = f" -> {e['category']}" if "category" in e else f" ({e['check']})"
            seen = f", learned from {', '.join(s['line_id'] for s in e['seen'])}" if e.get("seen") else ""
            print(f"{e['id']}: {e['about']}{extra}{seen}")
