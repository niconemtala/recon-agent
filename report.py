"""The session report: what a human reads to approve the run in two minutes.

Order matters. The first section is the only one the human MUST read: what
they need to answer and approve. Everything after it is there to check or to
audit, for when they want to see why.

Figures carry a tag (spec rule 5): [read] = copied from a file,
[derived] = calculated by the agent.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from loader import BankLine
from matcher import Decision


ACCURACY_PENDING = "pending: run score.py"


def _money(b: BankLine) -> str:
    return f"{b.currency} {b.amount:,.2f}"


def scorecard_row(run_no: int, mode: str, bank: List[BankLine], decisions: Dict[str, Decision],
                  applied: int, stopped: bool, repeat_questions: int = 0) -> dict:
    counts = Counter(d.action for d in decisions.values())
    return {
        "run": run_no,
        "mode": mode,
        "date": str(date.today()),
        "lines": len(bank),
        "posted": counts["post"],
        "matched": counts["match"] + counts["match_with_remainder"],
        "transfer_legs": counts["transfer"],
        "excluded": counts["exclude"],
        "parked": counts["park"],
        "questions_asked": counts["park"],
        "repeat_questions": repeat_questions,
        "answered_from_memory": sum(1 for d in decisions.values() if d.rule_id and d.action != "park"),
        "stale_flags": sum(1 for d in decisions.values() if d.park_kind == "stale_rule"),
        "approvals_requested": sum(1 for d in decisions.values() if d.needs_approval),
        "actions_applied": applied,
        "delta_checks_passed": applied if not stopped else applied - 1,
        "stopped": stopped,
        "accuracy": None,   # filled in by score.py, the only file allowed to see the answer key
    }


def write_report(path, run_no: int, mode: str, bank: List[BankLine], decisions: Dict[str, Decision],
                 change_log: List[Tuple[str, str]], held: List[str], stop: Optional[str],
                 balances: List[Tuple[str, Decimal, Decimal]], entry_note: str, explainer_note: str,
                 row: dict, repeats: Optional[List[Tuple[str, str]]] = None,
                 context: Optional[Dict[str, List[str]]] = None) -> None:
    parked =[b for b in bank if decisions[b.line_id].action == "park"]
    approvals = [b for b in bank if decisions[b.line_id].needs_approval]
    out: List[str] = []
    w = out.append

    w(f"# Reconciliation report, run {run_no}\n")
    w(f"Mode: **{mode.upper()}** · {len(bank)} bank lines [read] across "
      f"{len({b.account for b in bank})} accounts · run on {date.today()}\n")
    if stop:
        w("## ⛔ STOPPED\n")
        w(f"The delta check failed, so the run stopped before doing anything else: {stop}\n")
        w("Nothing after this action was applied. Fix the cause before re-running.\n")

    # ---- 1. what the human must do -------------------------------------
    w("## What I need from you\n")
    w(f"1. **Answer {len(parked)} question{'s' if len(parked) != 1 else ''}** (parked lines, below).")
    if approvals:
        w(f"2. **Approve or reject {len(approvals)} exclude{'s' if len(approvals) != 1 else ''}** "
          f"(tier 3: I may not exclude without a yes).")
    w("")
    w("Everything else is backed by a vendor rule, a ledger entry, the reimbursement register "
      "or one of your earlier answers.\n")

    stale = [b for b in bank if decisions[b.line_id].park_kind == "stale_rule"]
    if stale:
        w("### ⚠️ A stored decision no longer fits\n")
        for b in stale:
            w(f"- **{b.line_id}**: {decisions[b.line_id].reason}")
        w("")
    if repeats:
        w("### Repeat questions (should be zero)\n")
        for now, before in repeats:
            w(f"- {now} asks again what {before} asked in an earlier run.")
        w("")

    w("### Questions\n")
    w("Under each question: what I found that may help you decide, and where. "
      "Ask me to *investigate* any line for a wider search.\n")
    for i, b in enumerate(parked, 1):
        d = decisions[b.line_id]
        w(f"{i}. **{b.line_id}** · {b.date} · {_money(b)} [read] · {b.description}  ")
        w(f"   **Q:** {d.question}  ")
        w(f"   *Why parked:* {d.reason}  ")
        for c in (context or {}).get(b.line_id, []):
            w(f"   - {c}")
        w("")

    if approvals:
        w("### Approvals\n")
    for b in approvals:
        d = decisions[b.line_id]
        w(f"- **{b.line_id}** · {b.date} · {_money(b)} [read] · {b.description}: {d.action}. {d.reason}")
        for c in (context or {}).get(b.line_id, []):
            w(f"  - {c}")
    if approvals:
        w("")

    # ---- 1b. answered from memory ----------------------------------------
    memory = [b for b in bank if decisions[b.line_id].rule_id not in ("", "you")
              and decisions[b.line_id].action != "park"]
    if memory:
        w("## Answered from memory (no question asked)\n")
        for b in memory:
            d = decisions[b.line_id]
            tag = " · **first use (tier 2): please glance**" if d.first_use else ""
            w(f"- **{b.line_id}** · {_money(b)} [read] · {b.description}: {d.action}"
              f"{' to ' + d.category if d.category else ''} using {d.rule_id}{tag}")
        w("")

    # ---- 2. what was changed --------------------------------------------
    w("## What was changed\n")
    if mode == "diagnose":
        w("Nothing. DIAGNOSE mode only analyses; run with `--mode change` to apply.\n")
    else:
        n = row["actions_applied"]
        w(f"{n} action{'s' if n != 1 else ''} applied to the books, "
          f"each followed by a delta check. "
          + ("All passed.\n" if not stop else "The last one failed (see STOPPED above).\n"))
        if held:
            w(f"Held, not applied: {', '.join(held)} (waiting for your approval or answer).\n")
        w("| Account | Bank lines applied [derived] | Reconciled in books [derived] | Agree |")
        w("|---|---:|---:|:---:|")
        for acct, want, got in balances:
            w(f"| {acct} | {want:,.2f} | {got:,.2f} | {'✓' if want == got else '✗'} |")
        w("")
        if entry_note:
            w(entry_note + "\n")

    # ---- 3. what was analysed -------------------------------------------
    w("## What was analysed\n")
    counts = Counter(d.action for d in decisions.values())
    net: Dict[str, Dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for b in bank:
        net[decisions[b.line_id].action][b.currency] += b.amount
    w("| Action | Lines | Net amount [derived] |")
    w("|---|---:|---|")
    for action in ("post", "match", "match_with_remainder", "transfer", "exclude", "park"):
        if counts[action]:
            amounts = ", ".join(f"{cur} {amt:,.2f}" for cur, amt in sorted(net[action].items()))
            w(f"| {action} | {counts[action]} | {amounts} |")
    w("")

    w("<details><summary>Every line</summary>\n")
    w("| Line | Date | Amount [read] | Description | Action | Detail |")
    w("|---|---|---:|---|---|---|")
    notes = dict(change_log)
    for b in bank:
        d = decisions[b.line_id]
        detail = d.category or d.ledger_entry_id or ""
        if d.remainder is not None:
            detail += f" + {d.remainder} to {d.remainder_category}"
        if b.line_id in notes:
            detail += f" ({notes[b.line_id]})"
        w(f"| {b.line_id} | {b.date} | {_money(b)} | {b.description} | {d.action} | {detail} |")
    w("\n</details>\n")

    # ---- 4. scorecard ---------------------------------------------------
    w("## Scorecard row\n")
    w("| " + " | ".join(row) + " |")
    w("|" + "---|" * len(row))
    # The agent cannot know its own accuracy (only score.py may read the key),
    # so it leaves a marker that score.py replaces with the real figure.
    w("| " + " | ".join(ACCURACY_PENDING if v is None else str(v) for v in row.values()) + " |\n")
    w(f"*Question wording:* {explainer_note.splitlines()[0]}\n")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
