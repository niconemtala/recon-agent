"""Step 4: for every parked line, have Claude write the reason and the question.

What the model is allowed to do, and what it is not:
  - It sees one parked line plus the evidence the code gathered for it.
  - It returns two strings: a reason and a question. Nothing else.
  - It never changes the action. The action was decided by the rules, and
    this module only ever touches decision.reason and decision.question.
  - If its text contains a money figure that is not in the evidence, its
    answer is thrown away (rule: never guess a figure).

If there is no ANTHROPIC_API_KEY, or the call fails for any reason, the line
keeps the template reason and question the rules wrote. The run never stops
because the model is unavailable: the model improves wording, it is not
needed for correctness.

Standard library only: the call is a plain HTTPS POST with urllib.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import List, Optional, Tuple

from loader import BankLine
from matcher import Decision
from rules import Context

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-opus-5-5"
TIMEOUT_SECONDS = 120

SYSTEM_PROMPT = """You help a bookkeeper reconcile a bank feed against the books in QuickBooks Online.

You are given ONE bank line that the reconciliation rules have already decided to PARK, plus every piece of evidence the code found for it. The decision to park is final. Your job is only to write two things for the human reviewer:

1. reason: one or two sentences on why this line cannot be posted yet. Tag every figure with where it came from: [read] if it appears in the evidence, [derived] if you calculated it from figures in the evidence. Do not state anything as fact that the evidence does not show; if you are inferring, tag it [inferred].
2. question: ONE question the human can answer in a single line, that would let the line be resolved next time. Ask about the specific gap (which category, asset or expense, who the payee is, whether something was paid twice). Do not ask several things at once.

Rules:
- Use only amounts, dates, refs and names that appear in the evidence. Never invent a vendor, a ref or a figure.
- Never recommend posting, matching or excluding. The human decides.
- Plain, short English. No preamble."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "question": {"type": "string"},
    },
    "required": ["reason", "question"],
    "additionalProperties": False,
}


# ------------------------------------------------------------- evidence

def gather_evidence(b: BankLine, d: Decision, ctx: Context) -> List[str]:
    """Everything the code can find about this line, as plain lines of text,
    each starting with the file it came from. This is all the model sees."""
    ev = [
        f"bank_feed {b.line_id}: date {b.date}, account {b.account}, {b.currency} {b.amount}, "
        f"description '{b.description}', memo '{b.memo}', feed suggestion '{b.suggested_category}' ({b.suggestion})",
        f"rules: parked because: {d.reason}",
    ]

    rule = ctx.vendor_rules.get(b.description)
    ev.append(f"vendor_rules: {b.description} -> {rule}" if rule
              else f"vendor_rules: no rule for '{b.description}'")

    memo_tokens = set(b.memo.split())
    for e in ctx.ledger:
        if e.counterparty == b.description or (e.ref and e.ref in memo_tokens):
            ev.append(f"ledger {e.entry_id}: {e.date} {e.type} on {e.account}, {e.currency} {e.amount}, "
                      f"{e.counterparty}, '{e.memo}', ref {e.ref}")

    for r in ctx.reimbursements:
        if r.employee in b.description or (r.payment_ref and r.payment_ref in memo_tokens):
            ev.append(f"reimbursements {r.request_id}: {r.employee}, {r.currency} {r.amount}, "
                      f"approved={r.approved}, paid={r.paid}, date_paid={r.date_paid}, "
                      f"payment_ref='{r.payment_ref}', nature '{r.nature}'")

    for other in ctx.bank:
        if other.line_id != b.line_id and (other.description == b.description or other.amount == b.amount):
            od = ctx.decisions.get(other.line_id)
            ev.append(f"bank_feed {other.line_id} (same payee or amount): {other.date}, {other.currency} "
                      f"{other.amount}, '{other.description}', memo '{other.memo}'"
                      + (f", decided: {od.action}" if od else ""))
    return ev


# --------------------------------------------------------- the model call

def _call_claude(api_key: str, evidence: List[str]) -> Optional[dict]:
    """One request, one answer. Returns {"reason", "question"} or None."""
    body = {
        "model": MODEL,
        "max_tokens": 16000,
        "system": SYSTEM_PROMPT,
        "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        # If Claude's safety filter declines, the API retries on a fallback model for us.
        "fallbacks": "default",
        "messages": [{"role": "user", "content": "Evidence:\n" + "\n".join(evidence)}],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2026-10-21",
            "anthropic-beta": "server-side-fallback-2026-07-01",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    # Only a normal finish counts. A refusal or a cut-off answer may not
    # match the schema, so we fall back to the template instead.
    if data.get("stop_reason") != "end_turn":
        return None
    text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    return json.loads(text)


# ------------------------------------------------------------- the guard

_MONEY = re.compile(r"\d[\d,]*\.\d+")


def _figures_ok(answer: dict, evidence: List[str]) -> Tuple[bool, List[str]]:
    """Every money figure the model wrote must appear in the evidence (commas
    ignored). Figures tagged [derived] are exempt, because the model is allowed
    to do arithmetic on what it read; everything else must be found verbatim."""
    ev_text = " ".join(evidence).replace(",", "")
    bad = []
    for field in ("reason", "question"):
        text = answer[field]
        for m in _MONEY.finditer(text):
            fig = m.group().replace(",", "")
            derived = "[derived]" in text[m.end(): m.end() + 12]
            if not derived and fig not in ev_text:
                bad.append(fig)
    return (not bad, bad)


# ---------------------------------------------------------- the entry point

def explain_parked(ctx: Context) -> str:
    """Rewrite reason + question for every parked line. Returns a one-line
    summary for the console, e.g. 'model wrote 6, template kept 0'."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    parked = [b for b in ctx.bank if ctx.decisions[b.line_id].action == "park"]
    if not api_key:
        return f"no ANTHROPIC_API_KEY: {len(parked)} parked lines keep the template reason and question"

    by_model, kept, notes = 0, 0, []
    for b in parked:
        d = ctx.decisions[b.line_id]
        evidence = gather_evidence(b, d, ctx)
        try:
            answer = _call_claude(api_key, evidence)
        # OSError covers network errors, HTTP errors and timeouts on Python 3.9;
        # ValueError covers a reply that is not valid JSON.
        except (OSError, ValueError, KeyError) as exc:
            kept += 1
            notes.append(f"{b.line_id}: call failed ({type(exc).__name__}), template kept")
            continue
        if not answer or not answer.get("reason") or not answer.get("question"):
            kept += 1
            notes.append(f"{b.line_id}: no usable answer, template kept")
            continue
        ok, bad = _figures_ok(answer, evidence)
        if not ok:
            kept += 1
            notes.append(f"{b.line_id}: model used figures not in evidence {bad}, template kept")
            continue
        d.reason, d.question, d.written_by = answer["reason"], answer["question"], "model"
        by_model += 1

    summary = f"model wrote {by_model}, template kept {kept}"
    return summary + ("".join(f"\n  {n}" for n in notes) if notes else "")
