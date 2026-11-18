"""Look in the exports folder and say what is ready to reconcile.

Drop this month's exports into qbo_exports/ (any file names). This script:
  - tells bank feed files from ledger files by their COLUMN HEADERS, not
    their names, so a renamed download still works
  - skips files an earlier run already used (recorded in the scorecard)
  - spots raw QuickBooks exports and prints the command to convert them
    (convert_qbo.py writes the converted copy to qbo_exports/converted/)
  - suggests the next run number and the exact command to run

It only reads. It never moves, renames or deletes a file.

Usage (Claude runs this for you during "reconcile"):
  python3 inbox.py
"""
from __future__ import annotations

import csv
import shlex
import sys
from pathlib import Path

import learning_log
from convert_qbo import detect
from loader import HERE

INBOX = HERE / "qbo_exports"
BANK_COLS = {"line_id", "date", "account", "currency", "amount", "description", "memo",
             "suggested_category", "suggestion"}
LEDGER_COLS = {"entry_id", "date", "type", "account", "currency", "amount", "counterparty", "memo", "ref"}


def _kind(path: Path) -> tuple:
    with open(path, newline="", encoding="utf-8-sig") as f:
        header = set(next(csv.reader(f), []))
    if BANK_COLS <= header:
        return "bank", header
    if LEDGER_COLS <= header:
        return "ledger", header
    return "unknown", header


def scan() -> dict:
    log = learning_log.load()
    used = set()
    ledgers_before = []
    for row in sorted(log["scorecard"], key=lambda r: r["run"]):
        inputs = row.get("inputs")
        if inputs:
            used.add(inputs["bank"])
            for led in inputs["ledger"]:
                used.add(led)
                if led not in ledgers_before:
                    ledgers_before.append(led)

    found = {"bank": [], "ledger": [], "unknown": [], "qbo_bank": [], "qbo_ledger": []}
    converted = INBOX / "converted"
    if INBOX.exists():
        files = sorted(INBOX.glob("*.csv")) + sorted(converted.glob("*.csv") if converted.exists() else [])
        for p in files:
            rel = str(p.relative_to(HERE))
            if rel in used:
                continue
            kind, header = _kind(p)
            if kind == "unknown" and p.parent == INBOX:
                # Not our format: is it a raw QuickBooks export?
                qbo = detect(p)
                if qbo and (converted / (p.stem + ".csv")).exists():
                    continue          # already converted: its converted copy is listed instead
                if qbo:
                    kind = f"qbo_{qbo}"
            found[kind].append((rel, header))

    next_run = max((r["run"] for r in log["scorecard"]), default=0) + 1
    return {"found": found, "next_run": next_run, "ledgers_before": ledgers_before}


if __name__ == "__main__":
    s = scan()
    f = s["found"]
    if not INBOX.exists():
        sys.exit("No qbo_exports/ folder yet. Create it and drop this month's exports in it.")
    print(f"Next run: {s['next_run']}")
    print(f"New bank feed files: {', '.join(p for p, _ in f['bank']) or 'none'}")
    print(f"New ledger files:    {', '.join(p for p, _ in f['ledger']) or 'none'}")
    for p, _ in f["qbo_bank"]:
        print(f"QuickBooks bank export, needs converting: {p}\n"
              f"  python3 convert_qbo.py bank {shlex.quote(p)} --account <BANK ACCOUNT> --currency <CUR>")
    for p, _ in f["qbo_ledger"]:
        print(f"QuickBooks ledger export, needs converting: {p}\n"
              f"  python3 convert_qbo.py ledger {shlex.quote(p)} --currency <CUR>")
    for p, header in f["unknown"]:
        missing_bank = sorted(BANK_COLS - header)
        missing_ledger = sorted(LEDGER_COLS - header)
        print(f"Not recognised: {p}. As a bank feed it lacks {missing_bank}; "
              f"as a ledger it lacks {missing_ledger}.")
    if len(f["bank"]) == 1 and f["ledger"]:
        # The books are cumulative: earlier ledger files stay in, plus the new ones.
        ledgers = s["ledgers_before"] + [p for p, _ in f["ledger"]]
        print("\nReady. Command:")
        # Quote each path: downloads often have spaces in their names.
        print(f"  python3 agent.py {s['next_run']} --bank {shlex.quote(f['bank'][0][0])} "
              f"--ledger {' '.join(shlex.quote(p) for p in ledgers)}")
    elif len(f["bank"]) > 1:
        print("\nMore than one new bank feed: ask which month to run first.")
    elif f["qbo_bank"] or f["qbo_ledger"]:
        print("\nNot ready yet: convert the QuickBooks exports above first, then run this again.")
    else:
        print("\nNot ready: need exactly one new bank feed and at least one new ledger file.")
