"""Harness: load inputs, run the layers in order, then report (and maybe change).

Layers, in order:
  1. matcher   - is this line already in the books? (matcher.py)
  2. rules     - transfers, refunds, payroll, duplicates, reimbursements,
                 vendor rules, then park whatever is left (rules.py)
  3. explainer - Claude rewrites the reason and question for parked lines
                 (explainer.py). It never changes an action.
  4. books     - CHANGE mode only: apply each action to the pretend books,
                 with a delta check after every one (books.py)
  5. report    - the two-minute report and the scorecard row (report.py)
  6. review    - ten questions about its own run, plus proposed memory
                 changes the human approves with approve.py (review.py)

Modes (spec rule 1):
  DIAGNOSE  decide and report, change nothing (the default: safe)
  CHANGE    also apply the actions that need no human, and stop on any delta mismatch

Memory: the learning log is read first. A run only uses entries learned
BEFORE it (learned_after_run < this run), so re-running run 1 today gives
the same answers it gave before the human taught it anything.

Usage (normally Claude runs these for you, see .claude/skills/reconcile):
  python3 agent.py                 run 1, diagnose
  python3 agent.py 1 --mode change run 1, change
  python3 agent.py 2 --mode change run 2 (after: python3 learn.py ... --after-run 1)
  python3 agent.py 3 --bank dec_bank.csv --ledger ledger_run1.csv dec_ledger.csv
                                   any later month: name its files
  python3 agent.py 1 --mode change --approve B021 B028
                                   apply excludes you approved for this run only
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from decimal import Decimal

import learning_log
from books import Books, DeltaError
from archivist_client import paperwork
from evidence import context_lines
from explainer import explain_parked
from loader import HERE, load_bank, load_ledger, load_reimbursements, load_vendor_rules
from matcher import match
from report import scorecard_row, write_report
from review import self_review
from rules import RULES, Context

OUTPUT_FIELDS = ["line_id", "action", "category", "ledger_entry_id", "remainder", "remainder_category",
                 "needs_approval", "pair_line_id", "rule_id", "first_use", "reason", "question", "written_by"]

# A reference looks like INV-2207 or TR-2255778: capitals, a dash, then digits.
# Ordinary memo words ("plan", "fee") must never link two lines.
REF = re.compile(r"^[A-Z]+(-[A-Z]+)*-\d+$")

# Which files each run reads. Run 2 sees the run 1 ledger plus the November additions.
INPUTS = {
    1: ("bank_feed_run1.csv", ["ledger_run1.csv"]),
    2: ("bank_feed_run2.csv", ["ledger_run1.csv", "ledger_run2_additions.csv"]),
}


def decide(run_no: int, log: dict, bank_file: str = None, ledger_files: list = None,
           approve: list = ()) -> Context:
    """Layers 1 to 3: every bank line gets exactly one decision."""
    if bank_file is None:
        if run_no not in INPUTS:
            sys.exit(f"Run {run_no} has no default files: name them with --bank and --ledger.")
        bank_file, ledger_files = INPUTS[run_no]
    active = lambda section: [e for e in log[section] if e["learned_after_run"] < run_no]
    ctx = Context(
        files={"bank": bank_file, "ledger": list(ledger_files)},
        bank=load_bank(HERE / bank_file),
        ledger=load_ledger(*[HERE / f for f in ledger_files]),
        vendor_rules=load_vendor_rules(HERE / "vendor_rules.csv"),
        reimbursements=load_reimbursements(HERE / "reimbursements.csv"),
        register=active("decision_register"),
        approvals=active("standing_approvals"),
        traps=active("known_traps"),
        run_no=run_no,
    )
    ctx.decisions = match(ctx.bank, ctx.ledger)
    for rule in RULES:
        rule(ctx)

    missing = [b.line_id for b in ctx.bank if b.line_id not in ctx.decisions]
    if missing:
        sys.exit(f"STOP: no decision for {missing}")

    # One-off approvals: the human said yes to these tier-3 items for THIS run
    # only. Approving one leg of a pair approves the pair (they are one decision).
    wrong = [lid for lid in approve if lid not in ctx.decisions or not ctx.decisions[lid].needs_approval]
    if wrong:
        sys.exit(f"STOP: nothing waiting for approval on {', '.join(wrong)}")
    for lid in approve:
        for x in filter(None, (lid, ctx.decisions[lid].pair_line_id)):
            d = ctx.decisions[x]
            if d.needs_approval:
                d.needs_approval = False
                d.rule_id = "you"
                d.reason += f"; approved by you for run {run_no}"
    return ctx


def follow_ups_and_repeats(ctx: Context, log: dict, run_no: int):
    """Look back at what was asked in earlier runs.
    Follow-up: a line parked before is now resolved (same payee, date and
    amount, or the memo carries the same ref). Its reason says so.
    Repeat: a line parked now for the same kind of gap, same payee and same
    amount as an earlier question. The target is zero: never ask twice."""
    earlier = [q for q in log.get("questions", []) if q["run"] < run_no]
    repeats = []
    for b in ctx.bank:
        d = ctx.decisions[b.line_id]
        refs = {t for t in b.memo.split() if REF.match(t)}
        for q in earlier:
            same_line = (q["description"] == b.description and q["date"] == str(b.date)
                         and q["amount"] == str(b.amount))
            same_ref = bool(refs & {t for t in q["memo"].split() if REF.match(t)}) and q["description"] == b.description
            if d.action != "park" and (same_line or same_ref):
                d.reason += f" (follow-up of {q['line_id']}, parked in run {q['run']}: now resolved)"
            if (d.action == "park" and q["description"] == b.description
                    and q["kind"] == d.park_kind and q["amount"] == str(b.amount)):
                repeats.append((b.line_id, q["line_id"]))
    return repeats


def remember(ctx: Context, log: dict, run_no: int, mode: str) -> None:
    """Write back to the learning log: the questions asked this run, and in
    CHANGE mode, which stored decisions were applied to which lines."""
    log.setdefault("questions", [])
    log["questions"] = [q for q in log["questions"] if q["run"] != run_no]
    for b in ctx.bank:
        d = ctx.decisions[b.line_id]
        if d.action == "park":
            log["questions"].append({"run": run_no, "line_id": b.line_id, "date": str(b.date),
                                     "description": b.description, "amount": str(b.amount),
                                     "memo": b.memo, "kind": d.park_kind, "question": d.question})
    if mode != "change":
        return
    by_id = {e["id"]: e for e in log["decision_register"]}
    for b in ctx.bank:
        d = ctx.decisions[b.line_id]
        if d.action == "post" and d.rule_id in by_id:
            seen = by_id[d.rule_id]["seen"]
            if not any(s["line_id"] == b.line_id for s in seen):
                seen.append({"line_id": b.line_id, "date": str(b.date), "run": run_no, "applied": True})


def change(ctx: Context):
    """Layer 4: apply what needs no human to the pretend books. Parked lines
    and anything needing approval are held. Stops at the first delta mismatch."""
    books = Books(ctx.ledger, ctx.bank)
    bank_by_id = {b.line_id: b for b in ctx.bank}
    change_log, held, stop = [], [], None
    for b in ctx.bank:
        d = ctx.decisions[b.line_id]
        if d.action == "park" or d.needs_approval:
            held.append(b.line_id)
            continue
        try:
            change_log.append((b.line_id, books.apply(d, b, bank_by_id)))
        except DeltaError as exc:
            stop = str(exc)
            change_log.append((b.line_id, "DELTA CHECK FAILED"))
            break

    # Closing check per account: what the bank says we applied vs what the books hold.
    balances = []
    for acct in sorted(books.bank_accounts):
        want = sum((b.amount for b in ctx.bank if b.account == acct and books.is_reconciled(b.line_id)
                    and b.line_id not in books.excluded), Decimal("0"))
        balances.append((acct, want, books.reconciled_balance(acct)))

    entry_note = (f"Every entry I wrote balances: {len(books.balanced)} single-currency "
                  f"entr{'y' if len(books.balanced) == 1 else 'ies'} checked, legs add up to zero.")
    for entry_id, rate in books.cross_currency:
        entry_note += (f" {entry_id} is a GBP to USD conversion: its legs only compare through a rate, "
                       f"and the rate they imply is {rate} [derived], used as is, not looked up.")
    return change_log, held, stop, balances, entry_note


def write_decisions(ctx: Context, run_no: int) -> None:
    with open(HERE / f"output_run{run_no}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUTPUT_FIELDS)
        w.writeheader()
        for b in ctx.bank:   # bank feed order, so the output reads like the statement
            d = ctx.decisions[b.line_id]
            w.writerow({
                "line_id": d.line_id, "action": d.action, "category": d.category or "",
                "ledger_entry_id": d.ledger_entry_id or "",
                "remainder": d.remainder if d.remainder is not None else "",
                "remainder_category": d.remainder_category or "",
                "needs_approval": "yes" if d.needs_approval else "",
                "pair_line_id": d.pair_line_id or "",
                "rule_id": d.rule_id, "first_use": "yes" if d.first_use else "",
                "reason": d.reason, "question": d.question, "written_by": d.written_by,
            })


def run(run_no: int = 1, mode: str = "diagnose", bank_file: str = None, ledger_files: list = None,
        approve: list = ()) -> int:
    log = learning_log.load()
    ctx = decide(run_no, log, bank_file, ledger_files, approve)

    # The model only writes words. Snapshot the actions first and check after,
    # so a bug in the explainer can never change what gets posted.
    actions_before = {k: d.action for k, d in ctx.decisions.items()}
    explainer_note = explain_parked(ctx)
    if {k: d.action for k, d in ctx.decisions.items()} != actions_before:
        sys.exit("STOP: the explainer changed an action")

    repeats = follow_ups_and_repeats(ctx, log, run_no)
    change_log, held, stop, balances, entry_note = (([], [], None, [], "") if mode == "diagnose"
                                                    else change(ctx))

    write_decisions(ctx, run_no)
    # Count real actions only: a transfer's second leg is applied together with the first.
    applied = sum(1 for _line, note in change_log if note != "already applied with its pair")
    row = scorecard_row(run_no, mode, ctx.bank, ctx.decisions, applied, stop is not None, len(repeats))
    row["inputs"] = ctx.files   # so later runs (and evidence.py) can look back at this month
    if not stop:
        remember(ctx, log, run_no, mode)
    learning_log.upsert_scorecard(log, row)
    learning_log.save(log)

    # Context for everything a human must decide: history, memory, related records.
    context = {b.line_id: context_lines(ctx, log, b.line_id) for b in ctx.bank
               if ctx.decisions[b.line_id].action == "park" or ctx.decisions[b.line_id].needs_approval}
    # Ask the archivist for the paperwork behind each parked line. Evidence only: actions are fixed above.
    parked = {k for k, d in ctx.decisions.items() if d.action == "park"}
    docs, archivist_note = paperwork(ctx, parked)
    for line_id, lines in docs.items():
        context[line_id] = lines + context.get(line_id, [])
    if {k: d.action for k, d in ctx.decisions.items()} != actions_before:
        sys.exit("STOP: asking the archivist changed an action")

    report_path = HERE / f"report_run{run_no}.md"
    write_report(report_path, run_no, mode, ctx.bank, ctx.decisions, change_log, held, stop,
                 balances, entry_note, explainer_note, row, repeats, context)

    # Layer 6: self-review. Proposals are stored as pending; nothing changes until approved.
    review_md, proposals = self_review(ctx, log, run_no, mode, row, balances, repeats)
    (HERE / f"self_review_run{run_no}.md").write_text(review_md, encoding="utf-8")
    learning_log.store_proposals(log, run_no, proposals)
    learning_log.save(log)

    print(f"mode: {mode.upper()}")
    print(f"explainer: {explainer_note}")
    print(archivist_note)
    if mode == "change":
        print(f"applied {applied} actions (each delta-checked), held {len(held)}")
    print(f"wrote output_run{run_no}.csv, report_run{run_no}.md, self_review_run{run_no}.md, learning_log.json")
    pending = [p["id"] for p in log["proposals"] if p["status"] == "pending"]
    if pending:
        print(f"proposals waiting for you: {', '.join(pending)} (see self_review_run{run_no}.md)")
    if stop:
        print(f"STOPPED: {stop}")
        return 1
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Reconciliation agent")
    p.add_argument("run", nargs="?", type=int, default=1)
    p.add_argument("--mode", choices=["diagnose", "change"], default="diagnose")
    p.add_argument("--bank", help="bank feed CSV for this run (default: the spec's file for runs 1-2)")
    p.add_argument("--ledger", nargs="+", help="ledger CSV(s) for this run")
    p.add_argument("--approve", nargs="+", default=[], metavar="LINE",
                   help="bank lines whose exclude you approve for this run only")
    args = p.parse_args()
    if bool(args.bank) != bool(args.ledger):
        sys.exit("Give both --bank and --ledger, or neither.")
    sys.exit(run(args.run, args.mode, args.bank, args.ledger, args.approve))
