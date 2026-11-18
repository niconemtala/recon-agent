"""Evidence for one bank line: the context a human needs to answer its question.

Two depths:
  context      the few facts that matter most, shown under each question
  investigate  (--deep) everything the files hold that could relate: the same
               amount under any payee, the same ref anywhere, the payee's name
               inside other lines' memos, in this month and every earlier one

Every fact says where it came from (file and line), so the human can check
it. This module only READS. It never changes a decision or the memory: an
investigation helps the human answer, it does not answer for them.

Usage (Claude runs this for you during "reconcile"):
  python3 evidence.py 2 C011            context for line C011 in run 2
  python3 evidence.py 2 C011 --deep     investigate
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from typing import List, Tuple

from loader import HERE, BankLine, load_bank
from rules import Context

Fact = Tuple[str, str]   # (where it came from, what it says)
REF = re.compile(r"^[A-Z]+(-[A-Z]+)*-\d+$")


def _history(log: dict, run_no: int) -> List[Tuple[int, BankLine, dict]]:
    """Every bank line from earlier runs, with what the agent decided for it."""
    from agent import INPUTS   # imported here: agent imports this module's callers
    out = []
    runs = sorted({r["run"] for r in log.get("scorecard", []) if r["run"] < run_no})
    for r in runs:
        row = next((x for x in log["scorecard"] if x["run"] == r and "inputs" in x), None)
        bank_file = row["inputs"]["bank"] if row else INPUTS.get(r, (None,))[0]
        decisions_file = HERE / f"output_run{r}.csv"
        if not bank_file or not (HERE / bank_file).exists() or not decisions_file.exists():
            continue
        with open(decisions_file, newline="", encoding="utf-8") as f:
            decided = {d["line_id"]: d for d in csv.DictReader(f)}
        for b in load_bank(HERE / bank_file):
            if b.line_id in decided:
                out.append((r, b, decided[b.line_id]))
    return out


def _describe(r: int, b: BankLine, d: dict) -> str:
    what = d["action"] + (f" to {d['category']}" if d.get("category") else "")
    why = d["reason"].split(";")[0][:110]
    return f"{b.date} {b.currency} {b.amount} '{b.description}' memo '{b.memo}': {what} ({why})"


def evidence_for(ctx: Context, log: dict, line_id: str, deep: bool = False) -> List[Fact]:
    b = next(x for x in ctx.bank if x.line_id == line_id)
    d = ctx.decisions[line_id]
    facts: List[Fact] = []
    add = lambda src, txt: facts.append((src, txt))

    # 1. Earlier months: has this payee been seen before, and what happened?
    history = _history(log, ctx.run_no)
    for r, hb, hd in history:
        if hb.description == b.description:
            add(f"run {r}, {hb.line_id}", _describe(r, hb, hd))

    # 2. Memory: stored decisions and earlier questions about this payee.
    for e in log.get("decision_register", []):
        if e["match"]["description"] == b.description:
            state = " (suspended)" if e.get("suspended") else ""
            add(f"learning log {e['id']}", f"you said '{e['human_said']}' -> {e['category']}{state}, "
                                           f"conditions {e['match']}")
    for q in log.get("questions", []):
        if q["run"] < ctx.run_no and q["description"] == b.description:
            add(f"learning log, run {q['run']} question", f"{q['line_id']}: {q['question']}")

    # 3. The books and registers this run.
    tokens = set(b.memo.split())
    for e in ctx.ledger:
        if e.counterparty == b.description or (e.ref and e.ref in tokens):
            add(f"ledger {e.entry_id}", f"{e.date} {e.type} {e.currency} {e.amount} {e.counterparty} "
                                        f"'{e.memo}' ref {e.ref}")
    for r in ctx.reimbursements:
        if r.employee in b.description or (r.payment_ref and r.payment_ref in tokens):
            add(f"reimbursements {r.request_id}", f"{r.employee} {r.currency} {r.amount}, approved="
                f"{'yes' if r.approved else 'no'}, paid={'yes' if r.paid else 'no'}, "
                f"ref '{r.payment_ref}', {r.nature}")
    rule = ctx.vendor_rules.get(b.description)
    add("vendor_rules.csv", f"{b.description} -> {rule}" if rule else f"no rule for '{b.description}'")

    # 4. Same month: other lines from this payee or for this amount.
    for o in ctx.bank:
        if o.line_id != line_id and (o.description == b.description or abs(o.amount) == abs(b.amount)):
            od = ctx.decisions[o.line_id]
            add(f"this run, {o.line_id}", f"{o.date} {o.currency} {o.amount} '{o.description}' "
                                          f"memo '{o.memo}': {od.action}")

    if not deep:
        return facts

    # 5. Investigate: wider nets across every month the agent has seen.
    everything = [(f"run {r}", hb, hd) for r, hb, hd in history] + \
                 [("this run", o, None) for o in ctx.bank if o.line_id != line_id]
    name_words = [w.lower() for w in b.description.split() if len(w) >= 4 and w.lower() != "transaction"]
    refs = {t for t in tokens if REF.match(t)}
    already = {src.split(", ")[-1] for src, _ in facts}   # line ids the context already showed
    for where, o, od in everything:
        if o.line_id in already:
            continue
        hits = []
        if abs(o.amount) == abs(b.amount) and o.description != b.description:
            hits.append("same amount, different payee")
        if refs & {t for t in o.memo.split() if REF.match(t)}:
            hits.append("same ref")
        if name_words and any(w in o.memo.lower() for w in name_words):
            hits.append(f"memo mentions '{b.description.split()[0]}'")
        if o.description == b.description and o.date != b.date:
            gap = (b.date - o.date).days
            hits.append(f"same payee, {abs(gap)} days {'before' if gap > 0 else 'after'}")
        if hits:
            what = (_describe(0, o, od) if od else
                    f"{o.date} {o.currency} {o.amount} '{o.description}' memo '{o.memo}'")
            facts.append((f"{where}, {o.line_id} [investigate]", f"{'; '.join(hits)}: {what}"))
    if not any("[investigate]" in src for src, _ in facts):
        facts.append(("investigate", "nothing else in the files relates to this line. The answer has to "
                                     "come from outside: a receipt, an invoice, or whoever made the payment."))
    return facts


def context_lines(ctx: Context, log: dict, line_id: str, limit: int = 3) -> List[str]:
    """The few facts worth showing under a question in the report: history
    and memory first, then related records. Skips the line's own rule lookup
    when it adds nothing ("no rule for X" is already the reason)."""
    out = []
    for src, txt in evidence_for(ctx, log, line_id):
        if src == "vendor_rules.csv" and txt.startswith("no rule"):
            continue
        out.append(f"{txt} *({src})*")
    return out[:limit]


if __name__ == "__main__":
    import agent, learning_log
    ap = argparse.ArgumentParser(description="Show the evidence for one bank line")
    ap.add_argument("run", type=int)
    ap.add_argument("line_id")
    ap.add_argument("--deep", action="store_true", help="investigate: search every month for anything related")
    args = ap.parse_args()
    log = learning_log.load()
    row = next((r for r in log["scorecard"] if r["run"] == args.run and "inputs" in r), None)
    files = (row["inputs"]["bank"], row["inputs"]["ledger"]) if row else (None, None)
    ctx = agent.decide(args.run, log, *files)
    if args.line_id not in ctx.decisions:
        sys.exit(f"No line {args.line_id} in run {args.run}.")
    d = ctx.decisions[args.line_id]
    print(f"{args.line_id}: {d.action}. {d.reason}")
    if d.question:
        print(f"Question: {d.question}")
    print()
    for src, txt in evidence_for(ctx, log, args.line_id, args.deep):
        print(f"- [{src}] {txt}")
