"""Rule checks: the deterministic layer that runs after the matcher.

Each rule is a small function that looks only at lines nobody has decided yet,
and adds a Decision for the ones it recognises. The agent runs them in a fixed
order (see RULES at the bottom). Order matters: the cautious rules (payroll,
duplicates) run BEFORE the vendor-rules post, so a line that is both
"Relaywire" and a duplicate payment gets parked, not posted.

Every rule either has hard evidence in the files, or it parks. None of them guesses.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional

from learn import rule_matches
from loader import BankLine, LedgerEntry, Reimbursement
from matcher import Decision

# A payroll line this small is treated as a leftover fragment of a run, not a payment.
FRAGMENT_LIMIT = Decimal("1.00")
# A payroll payment may exceed its journal by up to 1%; the extra is a bank fee.
REMAINDER_TOLERANCE = Decimal("0.01")
PAYROLL_CATEGORY = "Salaries & wages"
# How many days a stored billing cadence implies between two charges.
CADENCE_DAYS = {"weekly": 7, "monthly": 30, "quarterly": 91, "annually": 365, "yearly": 365}
# A charge arriving sooner than this share of its cadence contradicts the rule.
STALE_SHARE = Decimal("0.75")


@dataclass
class Context:
    """Everything a rule may read, plus the decisions made so far."""
    bank: List[BankLine]
    ledger: List[LedgerEntry]
    vendor_rules: Dict[str, str]
    reimbursements: List[Reimbursement]
    decisions: Dict[str, Decision] = field(default_factory=dict)
    # From the learning log: only entries learned BEFORE this run (see agent.py).
    register: List[dict] = field(default_factory=list)
    approvals: List[dict] = field(default_factory=list)
    traps: List[dict] = field(default_factory=list)
    run_no: int = 0
    files: dict = field(default_factory=dict)   # which input files this run read

    def approval(self, check: str) -> Optional[dict]:
        return next((a for a in self.approvals if a["check"] == check), None)

    def undecided(self) -> List[BankLine]:
        return [b for b in self.bank if b.line_id not in self.decisions]

    def decide(self, d: Decision) -> None:
        self.decisions[d.line_id] = d

    def claimed_entries(self) -> set:
        return {d.ledger_entry_id for d in self.decisions.values() if d.ledger_entry_id}


# ---------------------------------------------------------------- transfers

def conversion_pairs(ctx: Context) -> None:
    """Two legs of a currency conversion: same day, same description, one out
    in currency A, one in on a different account in currency B. That is money
    moving between our own accounts, so it is a transfer, never an expense or
    income, whatever the feed suggests."""
    lines = ctx.undecided()
    for out in lines:
        if out.amount >= 0:
            continue
        for inn in lines:
            if (inn.amount > 0 and inn.date == out.date
                    and inn.description == out.description
                    and inn.account != out.account
                    and inn.currency != out.currency
                    and inn.line_id not in ctx.decisions
                    and out.line_id not in ctx.decisions):
                rate = (inn.amount / -out.amount).quantize(Decimal("0.000001"))
                why = (f"conversion {-out.amount} {out.currency} [read] -> {inn.amount} {inn.currency} [read] "
                       f"between own accounts, implied rate {rate} [derived]")
                ctx.decide(Decision(out.line_id, "transfer", pair_line_id=inn.line_id,
                                    reason=f"leg 1 of {out.line_id}/{inn.line_id}: {why}"))
                ctx.decide(Decision(inn.line_id, "transfer", pair_line_id=out.line_id,
                                    reason=f"leg 2 of {out.line_id}/{inn.line_id}: {why}"))
                break


# ------------------------------------------------------ personal, refunded

def same_day_out_and_back(ctx: Context) -> None:
    """A purchase and a refund of the exact same amount, same account, same
    day, where the refund's memo names the purchase. Net cash is zero and it
    was never a company expense, so both legs are excluded. Excluding is
    tier 3, so it is flagged for approval."""
    lines = ctx.undecided()
    for out in lines:
        if out.amount >= 0:
            continue
        words = [w.lower() for w in out.description.split() if len(w) >= 4]
        for back in lines:
            if (back.amount == -out.amount and back.date == out.date
                    and back.account == out.account
                    and any(w in back.memo.lower() for w in words)
                    and back.line_id not in ctx.decisions
                    and out.line_id not in ctx.decisions):
                why = (f"{out.description} {out.amount} [read] refunded same day by {back.line_id} "
                       f"'{back.memo}' [read]; net zero, not a company expense")
                sa = ctx.approval("same_day_out_and_back")
                if sa:
                    why += f"; standing approval {sa['id']} covers it"
                ctx.decide(Decision(out.line_id, "exclude", needs_approval=not sa,
                                    pair_line_id=back.line_id, reason=why, rule_id=sa["id"] if sa else ""))
                ctx.decide(Decision(back.line_id, "exclude", needs_approval=not sa,
                                    pair_line_id=out.line_id, rule_id=sa["id"] if sa else "",
                                    reason=f"refund leg of {out.line_id}; never income"))
                break


# ---------------------------------------------------------------- payroll

def _is_payroll(b: BankLine, ledger: List[LedgerEntry]) -> bool:
    # Either the feed suggests wages, or the counterparty has payroll
    # journals in the books. Being wrong here only makes the agent more
    # cautious, so a loose test is fine.
    return (b.suggested_category == PAYROLL_CATEGORY
            or any(e.type == "journal" and e.counterparty == b.description for e in ledger))


def _journals_for_run(b: BankLine, ledger: List[LedgerEntry]) -> List[LedgerEntry]:
    """Journals for the same payroll run: same counterparty, and the bank memo
    (e.g. 'US payroll 1-15 Oct') appears in the journal memo."""
    return [e for e in ledger
            if e.type == "journal" and e.counterparty == b.description
            and b.memo and b.memo in e.memo]


def payroll(ctx: Context) -> None:
    """Payroll is already booked by journal, so a payroll bank line is never
    posted to Salaries (that would double-count). It is one of:
      - a fragment of a run that has a journal -> exclude (approval)
      - a payment slightly above its relief journal -> match, remainder to Bank fees
      - a run with no journal yet -> park (timing), revisit next run
    """
    claimed = ctx.claimed_entries()
    for b in ctx.undecided():
        if not _is_payroll(b, ctx.ledger):
            continue
        journals = _journals_for_run(b, ctx.ledger)

        if not journals:
            ctx.decide(Decision(b.line_id, "park",
                reason=f"payroll payment '{b.memo}' [read] but no journal for that run in the books yet; "
                       f"timing: revisit next run. Never post payroll to Salaries.",
                question=f"The journal for '{b.memo}' is not booked yet. Leave this parked and "
                         f"match it once the journal is in?", park_kind="payroll_timing"))
            continue

        if abs(b.amount) < FRAGMENT_LIMIT:
            refs = ", ".join(e.ref for e in journals)
            why = (f"{abs(b.amount)} {b.currency} [read] is a fragment of a run already booked in {refs} [read]; "
                   f"not a separate payment")
            sa = ctx.approval("payroll_fragment")
            covered = bool(sa) and sa["vendor"] == b.description and abs(b.amount) < Decimal(sa["limit"])
            if covered:
                why += f"; standing approval {sa['id']} covers {sa['vendor']} fragments under {sa['limit']}"
            ctx.decide(Decision(b.line_id, "exclude", needs_approval=not covered, reason=why,
                                rule_id=sa["id"] if covered else ""))
            continue

        # Relief journal: same bank account, same currency, unclaimed.
        relief = [e for e in journals if e.account == b.account and e.currency == b.currency
                  and e.entry_id not in claimed]
        done = False
        for e in relief:
            extra = abs(b.amount) - abs(e.amount)
            if Decimal("0") < extra <= abs(e.amount) * REMAINDER_TOLERANCE:
                ctx.decide(Decision(b.line_id, "match_with_remainder", ledger_entry_id=e.entry_id,
                    remainder=extra, remainder_category="Bank fees",
                    reason=f"bank {abs(b.amount)} [read] vs journal {e.ref} {abs(e.amount)} [read]: "
                           f"{extra} [derived] over, booked to Bank fees so the match is exact"))
                done = True
                break
        if not done:
            ctx.decide(Decision(b.line_id, "park",
                reason=f"payroll run '{b.memo}' has journals but the amount {abs(b.amount)} does not fit "
                       f"any of them; needs a human (tier 3: touches payroll)",
                question=f"Which journal does this {abs(b.amount)} {b.currency} payroll payment belong to, "
                         f"and what explains the difference?", park_kind="payroll_unfit"))


# -------------------------------------------------------------- duplicates

def duplicate_ref(ctx: Context) -> None:
    """A payment whose memo carries a ref that another bank line already
    matched. The bill is paid once in the books; this is a second payment.
    Park and flag it rather than post it as a fresh expense."""
    matched_refs = {}
    by_id = {e.entry_id: e for e in ctx.ledger}
    for d in ctx.decisions.values():
        if d.action.startswith("match") and d.ledger_entry_id:
            matched_refs[by_id[d.ledger_entry_id].ref] = d.line_id
    for b in ctx.undecided():
        for token in b.memo.split():
            if token in matched_refs and b.amount < 0:
                ctx.decide(Decision(b.line_id, "park",
                    reason=f"possible duplicate payment: ref {token} [read] was already paid by "
                           f"{matched_refs[token]}",
                    question=f"{token} looks paid twice ({matched_refs[token]} and {b.line_id}). "
                             f"Was it, and should we request a refund?", park_kind="duplicate"))
                break


# ----------------------------------------------------------- reimbursements

def _category_from_nature(nature: str) -> str:
    # The register writes nature as "Visa appointment (Travel)": the category
    # is the word in brackets.
    return nature[nature.rfind("(") + 1: nature.rfind(")")] if "(" in nature else ""


def reimbursements(ctx: Context) -> None:
    """A payment to a person. Post it only if the reimbursement register has an
    approved, paid request with the same payment ref and amount. If the name
    and amount fit but the register disagrees (unpaid, no ref), park and flag
    the mismatch instead of trusting the amount alone."""
    for b in ctx.undecided():
        tokens = b.memo.split()
        for r in ctx.reimbursements:
            same_amount = r.currency == b.currency and r.amount == abs(b.amount)
            if r.payment_ref and r.payment_ref in tokens and same_amount and r.approved and r.paid:
                ctx.decide(Decision(b.line_id, "post", category=_category_from_nature(r.nature),
                    reason=f"payment ref {r.payment_ref} and amount {r.amount} [read] match {r.request_id} "
                           f"(approved, paid): {r.nature}"))
                break
            if r.employee in b.description and same_amount:
                ctx.decide(Decision(b.line_id, "park",
                    reason=f"amount and name match {r.request_id} [read], but the register says "
                           f"paid={'yes' if r.paid else 'no'}, ref='{r.payment_ref}'. Register and bank disagree.",
                    question=f"Is this the payment for {r.request_id}? If so, the register needs "
                             f"updating with the date and ref before it can be posted.",
                    park_kind="register_mismatch"))
                break


# --------------------------------------------------------- stored decisions

def stored_decisions(ctx: Context) -> None:
    """Apply the human's earlier answers from the decision register, so the
    same question is never asked twice. Two safeguards:
      - stale check: if the rule says how often the charge comes (e.g.
        quarterly) and this one arrives far too soon after the last one, the
        rule no longer fits the evidence. Park and say so; do not apply it.
      - tier 2: the first time a stored rule is applied it is done, but
        flagged in the report so the human can glance at it."""
    for b in ctx.undecided():
        entry = next((e for e in ctx.register if rule_matches(e["match"], b)), None)
        if entry is None:
            continue
        if entry.get("suspended") and entry["suspended"]["after_run"] < ctx.run_no:
            # The human approved suspending this rule after it went stale. It is
            # not applied, and the line waits for the human's new answer.
            ctx.decide(Decision(b.line_id, "park", rule_id=entry["id"], park_kind="suspended_rule",
                reason=(f"stored decision {entry['id']} is suspended ({entry['suspended']['by']}, "
                        f"{entry['suspended']['on']}) until you re-answer it"),
                question=f"{entry['id']} ({entry['about']}) is suspended. What should it say now?"))
            continue
        earlier = sorted(s["date"] for s in entry["seen"] if s["date"] < str(b.date))
        cadence = entry.get("cadence")
        if cadence and earlier:
            last = earlier[-1]
            gap = (b.date - date.fromisoformat(last)).days
            expected = CADENCE_DAYS[cadence]
            if gap < expected * STALE_SHARE:
                who = entry.get("alias") or "the same vendor"
                ctx.decide(Decision(b.line_id, "park", rule_id=entry["id"], park_kind="stale_rule",
                    reason=(f"stored decision {entry['id']} says this is {who}, billed {cadence} [read], "
                            f"but the last charge was {last} [read] and this one came {gap} days [derived] "
                            f"later, against about {expected} expected. The rule does not fit, so it "
                            f"was not applied."),
                    question=(f"{entry['id']} says the {abs(b.amount)} {b.currency} '{b.description}' is "
                              f"{who}, billed {cadence}, but it is back after {gap} days. Is it still "
                              f"{who}, and has the billing changed?")))
                continue
        # First use = never applied to any OTHER line before (so a re-run of the same
        # run still shows the flag).
        confirmed = entry.get("confirmed") and entry["confirmed"]["after_run"] < ctx.run_no
        first = not confirmed and not any(
            s.get("applied") and s["line_id"] != b.line_id for s in entry["seen"])
        ctx.decide(Decision(b.line_id, "post", category=entry["category"], rule_id=entry["id"],
                            first_use=first,
                            reason=(f"stored decision {entry['id']} ({entry['about']}): human said "
                                    f"'{entry['human_said']}' -> {entry['category']}"
                                    + (" [first use: tier 2]" if first else ""))))


# ------------------------------------------------------------ vendor rules

def vendor_rules(ctx: Context) -> None:
    """Post when the vendor is on the cheat-sheet. The rule supplies the
    category, not the feed suggestion: a green flag alone never counts."""
    for b in ctx.undecided():
        rule = ctx.vendor_rules.get(b.description)
        if rule is None:
            continue
        note = "agrees with" if rule == b.suggested_category else f"overrides feed suggestion '{b.suggested_category}' with"
        ctx.decide(Decision(b.line_id, "post", category=rule,
                            reason=f"vendor {b.description} [read] {note} vendor rule -> {rule}"))


# ------------------------------------------------------------- the default

def park_the_rest(ctx: Context) -> None:
    """Anything still undecided has no corroboration, so it is parked. The
    reason says what was missing, and the question is a plain template. Step 4
    (explainer.py) can rewrite both from the evidence when a model is available."""
    for b in ctx.undecided():
        amt = f"{abs(b.amount)} {b.currency}"
        if b.description.strip().lower() in {"transaction", ""}:
            why = "unknown payee: description is only 'Transaction' and there is no ref"
            ask = f"Who was this {amt} 'Transaction' on {b.date} paid to, and what was it for?"
            kind = "unknown_payee"
        elif b.suggestion == "green":
            why = (f"feed suggestion is confident ({b.suggested_category}, green) but no vendor rule or decision "
                   f"agrees; a green flag alone is not evidence")
            ask = (f"What category should {b.description} ({amt}) go to? The feed suggests "
                   f"{b.suggested_category}, but no rule backs it.")
            kind = "no_rule"
        else:
            why = f"no vendor rule, ledger entry or decision covers {b.description}"
            ask = f"What is {b.description} ({amt}, memo '{b.memo}') and which category should it go to?"
            kind = "no_rule"
        if "deposit" in b.memo.lower():
            why += "; memo says 'deposit': asset or expense?"
            ask = (f"The memo says '{b.memo}'. Is this {amt} a refundable deposit (an asset) "
                   f"or an expense?")
            kind = "deposit"
        ctx.decide(Decision(b.line_id, "park", reason=why, question=ask, park_kind=kind))


# The order the agent runs them in. Cautious before permissive.
RULES = [
    conversion_pairs,
    same_day_out_and_back,
    payroll,
    duplicate_ref,
    reimbursements,
    stored_decisions,
    vendor_rules,
    park_the_rest,
]
