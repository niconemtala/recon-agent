"""Step 7: the self-review. Ten questions the agent answers about its own run.

Each answer is CHECKED again from the evidence, not copied from what the rules
said they did. For example, question 3 does not trust that every post had a
rule: it looks each post up again in the vendor rules, the decision register
and the reimbursement register. A self-review that only repeats the agent's
own claims would prove nothing.

The review ends with proposed changes to the learning log. They are only
proposals: nothing changes until the human approves them (approve.py).
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

from matcher import Decision
from rules import PAYROLL_CATEGORY, Context, _is_payroll

# A figure followed by its [derived] tag, e.g. "36.42 [derived]" or "32 days [derived]".
DERIVED = re.compile(r"(-?\d[\d.,]*(?: days)?) \[derived\]")


def _post_is_backed(ctx: Context, d: Decision, b) -> str:
    """Return what backs this post, or '' if nothing does."""
    if ctx.vendor_rules.get(b.description) == d.category:
        return "vendor rule"
    if any(e["id"] == d.rule_id and e["category"] == d.category for e in ctx.register):
        return d.rule_id
    tokens = set(b.memo.split())
    for r in ctx.reimbursements:
        if r.payment_ref in tokens and r.amount == abs(b.amount) and r.approved and r.paid:
            return r.request_id
    return ""


def self_review(ctx: Context, log: dict, run_no: int, mode: str, row: dict,
                balances: List[Tuple], repeats: List[Tuple[str, str]]) -> Tuple[str, List[dict]]:
    dec: Dict[str, Decision] = ctx.decisions
    bank = ctx.bank
    qa: List[Tuple[str, str, bool]] = []   # (question, answer, ok)

    # 1
    one_each = len(dec) == len(bank) and all(b.line_id in dec for b in bank)
    qa.append(("Did every bank line get exactly one decision?",
               f"{len(dec)} decisions for {len(bank)} lines [derived].", one_each))

    # 2
    if mode == "change":
        agree = all(want == got for _a, want, got in balances)
        qa.append(("Did every action pass its delta check, and do bank and books agree per account?",
                   f"{row['delta_checks_passed']} of {row['actions_applied']} checks passed; "
                   f"{sum(1 for _a, w, g in balances if w == g)} of {len(balances)} accounts agree [derived].",
                   agree and not row["stopped"]))
    else:
        qa.append(("Did every action pass its delta check, and do bank and books agree per account?",
                   "Not applicable: DIAGNOSE mode changed nothing.", True))

    # 3
    unbacked = [b.line_id for b in bank if dec[b.line_id].action == "post"
                and not _post_is_backed(ctx, dec[b.line_id], b)]
    qa.append(("Was anything posted on the feed suggestion alone?",
               "No: every post re-checked against a vendor rule, stored decision or reimbursement."
               if not unbacked else f"Yes: {', '.join(unbacked)} has no backing on re-check.", not unbacked))

    # 4
    bad = [b.line_id for b in bank if dec[b.line_id].action == "post"
           and (dec[b.line_id].category == PAYROLL_CATEGORY or _is_payroll(b, ctx.ledger))]
    qa.append(("Was any payroll line posted to Salaries, or any transfer expensed?",
               "No." if not bad else f"Yes: {', '.join(bad)}.", not bad))

    # 5
    silent = [b.line_id for b in bank if dec[b.line_id].action == "exclude"
              and not dec[b.line_id].needs_approval and not dec[b.line_id].rule_id]
    covered = [f"{b.line_id} ({'approved by you' if dec[b.line_id].rule_id == 'you' else dec[b.line_id].rule_id})"
               for b in bank if dec[b.line_id].action == "exclude" and dec[b.line_id].rule_id]
    asked = [b.line_id for b in bank if dec[b.line_id].needs_approval]
    qa.append(("Was anything excluded without an approval?",
               ("No. " if not silent else f"Yes: {', '.join(silent)}. ")
               + (f"Approved: {', '.join(covered)}. " if covered else "")
               + (f"Asking you: {', '.join(asked)}." if asked else ""), not silent))

    # 6
    qa.append(("How many questions did I ask, and did I repeat any?",
               f"{row['questions_asked']} asked, {len(repeats)} repeat"
               + (f": {', '.join(f'{a} repeats {b}' for a, b in repeats)}." if repeats else "."), not repeats))

    # 7
    used = [(b.line_id, dec[b.line_id].rule_id, dec[b.line_id].first_use) for b in bank
            if dec[b.line_id].rule_id and dec[b.line_id].action != "park"]
    qa.append(("Which of your earlier answers did I use, and which for the first time?",
               ("; ".join(f"{l} used {r}" + (" (first time)" if f else "") for l, r, f in used) + ".")
               if used else "None.", True))

    # 8
    earlier = [q for q in log.get("questions", []) if q["run"] < run_no]
    learned_from = {s["line_id"] for e in ctx.register for s in e["seen"]}
    followed = set(re.findall(r"follow-up of (\w+)", " ".join(d.reason for d in dec.values())))
    still_open = [q["line_id"] for q in earlier if q["line_id"] not in learned_from | followed]
    qa.append(("Are any earlier questions still open?",
               f"{len(earlier)} earlier question(s): {len(earlier) - len(still_open)} answered or resolved"
               + (f", still open: {', '.join(still_open)}." if still_open else "."), not still_open))

    # 9
    derived = [(b.line_id, m) for b in bank for m in DERIVED.findall(dec[b.line_id].reason)]
    qa.append(("Which figures did I calculate rather than read, so you can spot-check them?",
               "; ".join(f"{l}: {fig}" for l, fig in derived) + "." if derived else "None.", True))

    # 10
    stale = [(b.line_id, dec[b.line_id].rule_id) for b in bank if dec[b.line_id].park_kind == "stale_rule"]
    qa.append(("Which rule or decision turned out stale?",
               "; ".join(f"{r}: contradicted by {l}" for l, r in stale) + "." if stale else "None this run.",
               True))

    # ---- proposals: the agent suggests, the human decides ----------------
    proposals: List[dict] = []
    n = 0
    for line_id, rule_id in stale:
        n += 1
        proposals.append({"id": f"P-{run_no}.{n}", "run": run_no, "type": "suspend", "target": rule_id,
                          "why": f"{rule_id} was contradicted by {line_id}. Suspend it until you answer, so "
                                 f"it cannot be applied to a later line by mistake.", "status": "pending"})
    for line_id, rule_id, first in used:
        if first and rule_id.startswith("DR-"):
            n += 1
            proposals.append({"id": f"P-{run_no}.{n}", "run": run_no, "type": "confirm", "target": rule_id,
                              "why": f"{rule_id} was applied for the first time to {line_id}. Confirm it "
                                     f"worked as you meant, and it stops being flagged for a glance.",
                              "status": "pending"})

    out = [f"# Self-review, run {run_no}\n",
           "Ten questions I answer about my own run, each re-checked from the files. ✗ means I found a problem.\n"]
    for i, (q, a, ok) in enumerate(qa, 1):
        out.append(f"{i}. **{q}** {'✓' if ok else '✗'}  \n   {a}\n")
    out.append("## Proposed changes to my memory\n")
    if proposals:
        out.append("Nothing below is applied until you approve it: "
                   "`python3 approve.py <id> [<id> ...]`\n")
        for p in proposals:
            out.append(f"- **{p['id']}** · {p['type']} {p['target']}: {p['why']}")
    else:
        out.append("None.")
    return "\n".join(out) + "\n", proposals
