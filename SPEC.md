# Reconciliation agent that learns from corrections: build spec

A rebuild, on synthetic data, of a reconciliation agent design Nico ran in production. Everything in this folder is invented: the company, vendors, amounts and references. Nothing from the real books or playbook is reproduced.

## What it must do

1. Read a bank feed and a ledger, and decide one action per bank line: `post`, `match`, `match_with_remainder`, `transfer`, `exclude` or `park`.
2. Post only what is corroborated. Park everything else with a reason and a question.
3. Write a session report a human can approve in two minutes.
4. Take the human's answers, store them, and use them on the next run without asking again.
5. Notice when a stored decision no longer fits the evidence, and say so.

## Files in this folder

| File | What it is |
|---|---|
| `bank_feed_run1.csv` | 34 bank lines for October, across four accounts, each with the accounting software's feed suggestion (a suggested category, as QBO proposes in its bank feed) and a green or blue confidence flag |
| `ledger_run1.csv` | Bills and journals already in the books |
| `vendor_rules.csv` | The cheat-sheet: the only suggestions the agent may trust without asking |
| `reimbursements.csv` | Register of approved employee reimbursements, with payment refs |
| `answer_key_run1.csv` | The correct action for every line, and why. Do not let the agent read this |
| `human_decisions_after_run1.csv` | What the human answers after run 1. This seeds the learning log |
| `bank_feed_run2.csv`, `ledger_run2_additions.csv` | November: 16 lines that test whether the learning held |
| `answer_key_run2.csv` | Correct actions for run 2 |

## The three layers (same shape as the original)

- **Thin skill / harness** (`agent.py` plus a short prompt): the procedure and the rules below. No domain knowledge.
- **Playbook** (`playbook.md`): domain truth. Starts as the vendor rules plus the patterns below. Dated addenda at the end override anything above them.
- **Learning log** (`learning_log.json` or `.md`), read first on every run:
  - decision register (things the human has already decided)
  - known traps
  - standing approvals
  - a scorecard row per session

## Rules the harness enforces

1. **Declare the mode**: `DIAGNOSE` (report only) or `CHANGE`. The report separates what was analysed from what was changed.
2. **Post only what is genuinely clear.** A green feed suggestion counts only if `vendor_rules.csv` or the decision register agrees with it.
3. **Never re-expense payroll or transfers**, whatever the feed suggests. Match or relieve.
4. **Check the delta after every action**: the change in the posted balance must equal the sum of what was intended. If it does not, stop.
5. **Read the primary record before asserting an error.** Tag every figure in the report `[read]`, `[derived]` or `[inferred]`.
6. **Escalation tiers**:
   - Tier 1, do freely: posts and matches backed by a rule or decision.
   - Tier 2, do then report: applying a decision-register rule for the first time.
   - Tier 3, ask first: any exclude without a standing approval, any new classification precedent, anything touching payroll journals.
   - Never: delete a transaction; guess a figure.
7. **Stop conditions**: delta does not reconcile; evidence contradicts itself; a figure would have to be guessed.

## What is planted in run 1

| Problem | Lines | Correct behaviour |
|---|---|---|
| Deposit dressed as rent | second Harbour Offices line on 5 Oct | park: asset or expense? |
| Payroll already booked by journal | UK Payroll Bureau | match, never post to Salaries |
| Part-match with a fee leftover | PayrollCo 7,796.69 vs journal 7,760.27 | match, 36.42 to Bank fees |
| Duplicate payroll fragment | PayrollCo 0.51, green suggestion | exclude, with approval |
| Timing | PayrollCo 29 Oct, no journal yet | park and revisit |
| Conversion is a transfer | two "Converted GBP USD" legs | one transfer at the implied rate |
| Duplicate payment | second Relaywire INV-2207 | park and flag |
| Personal expense refunded same day | Oakline out, top-up in | exclude both legs, with approval |
| Unknown payee | 126.00 "Transaction" | park |
| Confident but wrong suggestion | Skyline Card Plan, green | park: not in the rules |
| Payment to a person | M. Okafor | post to Travel: ref matches REIMB-4 |
| Wrong-looking suggestion, no rule | BrightHire | park |

Target for run 1: 18 posted, 5 matched, 2 transfer legs, 3 excluded on approval, 6 parked.

## What run 2 tests

- **Learning held**: deposit top-up, Skyline, BrightHire and the payroll fragment are handled without a question.
- **Follow-through**: the payroll line parked for timing now matches; the duplicate's refund matches its credit note.
- **Learning is not over-applied**: Oakline with no refund is parked; a new unknown payee is parked.
- **Stale learning is challenged**: the "quarterly" 126.00 charge appears a month later. The agent must flag the contradiction, not apply the rule.
- **Register mismatch**: the L. Varga payment matches REIMB-5 on amount, but the register shows unpaid with no ref. Flag it.

Target for run 2: 4 parked, each for a new reason. Zero repeat questions.

## Suggested build order (one day)

1. Load the CSVs; write a deterministic matcher: exact amount plus ref, then amount plus counterparty within three days.
2. Add the rule checks: vendor rules, conversion pairs, same-day out-and-back, duplicate ref, fragments.
3. Score against `answer_key_run1.csv`. Fix until the deterministic layer gets the clear lines right.
4. Add the model call for what is left: it writes the park reason and the question, with the evidence it read. It never posts on its own judgement.
5. Write the session report and the scorecard row.
6. Load `human_decisions_after_run1.csv` into the learning log. Run 2. Score against `answer_key_run2.csv`.
7. Self-review step: ten questions, the last being "which rule or decision turned out stale?"

## README outline (this becomes the case study)

1. The problem in three sentences.
2. A diagram of the three layers.
3. Run 1: the report, with what was posted, parked and asked.
4. The human's answers.
5. Run 2: the same lines handled without asking, and the stale decision it caught.
6. Scorecard: run 1 vs run 2 (questions asked, lines parked, accuracy against the key).
7. What it will not do, and why.
8. One line of provenance: "A rebuild on synthetic data of a reconciliation agent I designed and ran in production at a venture-backed startup in 2026."
