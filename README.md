# recon-agent

[![eval](https://github.com/niconemtala/recon-agent/actions/workflows/eval.yml/badge.svg)](https://github.com/niconemtala/recon-agent/actions/workflows/eval.yml)

A month-end bank reconciliation agent that posts only what it can prove, asks about the rest, and remembers the answers.

This is a rebuild, on synthetic data, of an agent I designed, built and ran in production as the first non-founder hire at a venture-backed startup in 2026. It was one of the AI-native workflows that took our month-end close from ten days to four, and the team still runs it. Every company, vendor, amount and reference in this repo is invented.

## The problem

Bank feeds suggest a category for every line, and they are confidently wrong often enough to matter. Payroll already booked by journal gets expensed twice, a deposit gets booked as rent, a personal purchase refunded the same day lands in the P&L. Checking every line by hand takes days. Letting a model post on its own judgement leaves books nobody can audit.

## How it works

Code makes every money decision. Claude only writes the reason and the question for lines the code will not decide. A person approves.

```mermaid
flowchart LR
    A[Bank feed + ledger] --> B[Matcher: already in the books?]
    B --> C[Rules: transfers, refunds, payroll, duplicates, reimbursements, vendor rules]
    C -->|clear| D[Books: apply, then check the balance after every action]
    C -->|not clear| E[Park: Claude writes the reason and the question]
    D --> F[Two-minute report + scorecard]
    E --> F
    F --> G[Human answers]
    G --> H[Learning log: decisions, traps, standing approvals]
    H -->|read first on the next run| B
```

Three layers, kept apart on purpose:

- **Harness** (`agent.py`): the procedure and the rules. No domain knowledge.
- **Playbook** (`vendor_rules.csv` and the rules in `rules.py`): what is true about these books.
- **Learning log** (`learning_log.json`): what the human has already decided, read first on every run.

## Results

Two runs, scored against answer keys the agent never reads.

| | Run 1 (October) | Run 2 (November) |
|---|---|---|
| Bank lines | 34 | 16 |
| Correct against the answer key | 34 / 34 | 16 / 16 |
| Posted / matched / transfer legs | 18 / 5 / 2 | 6 / 3 / 2 |
| Excluded (with approval) | 3 | 1 |
| Parked with a question | 6 | 4 |
| Repeat questions | 0 | 0 |
| Answered from memory | 0 | 4 |
| Stale decisions caught | 0 | 1 |
| Balance checks passed | 24 / 24 | 11 / 11 |

**Run 1** parks what it cannot prove: a deposit that looks like rent, a duplicate payment, an unknown payee, a green feed suggestion with no rule behind it. The human's answers are in `human_decisions_after_run1.csv` and become learning-log entries.

**Run 2** handles those patterns without asking again. It also catches its own stale memory: a charge it had learned was billed quarterly came back after 32 days, so it flagged the contradiction instead of applying the rule. And when a reimbursement matched on amount but the register said unpaid, it flagged the register rather than posting.

Full reports: [`report_run1.md`](report_run1.md), [`report_run2.md`](report_run2.md). Self-reviews: [`self_review_run1.md`](self_review_run1.md), [`self_review_run2.md`](self_review_run2.md).

## Asking the archivist for paperwork

When a line is parked, the useful answer is usually in a document: the invoice behind an anonymous card payment, the claim behind a transfer to a person. A separate agent, the archivist, files every bill, receipt, statement and claim that arrives by email and serves its index over MCP. If `ARCHIVIST_MCP` is set to the command that starts that server, this agent asks it `find_document(amount, currency, around=bank date)` for every parked line and puts what comes back under the question.

```
export ARCHIVIST_MCP="python3 ../archivist/archivist.py serve-mcp"
python3 agent.py 1 --mode change
```

It's evidence, not an answer. The action is fixed before the archivist is asked, and the run stops if anything changes it. A new classification is still the person's call, but they now answer with the invoice in front of them instead of going to look for it. On the mock data, it finds paperwork for 9 of the 10 lines parked across both months:

- **B030**, £126 "Transaction": Namefold invoice NF-0412, a quarterly domains plan, paid by card.
- **C012**, the same £126 back after 32 days, which made the stored decision look wrong: invoice NF-0466 shows Namefold moved to monthly billing.
- **B027**, INV-2207 paid twice: the invoice, and credit note CN-0118 refunding the second payment.
- **C014**, £19.80 to L. Varga with the register saying unpaid: expense claim REIMB-5, which is the payment.

Only the payroll run (B022) has no paperwork, and the report says so. Full reports: [run 1](examples/with_archivist/report_run1.md), [run 2](examples/with_archivist/report_run2.md). With `ARCHIVIST_MCP` unset, nothing changes, so the eval and CI run as before.

### And the archivist asks this agent

`recon_mcp.py` is this agent's own MCP server, so the conversation runs both ways. It has two tools:

- `find_payment(amount, currency, around, reference)`: the bank lines that could have paid a bill, each with this agent's decision about it. The archivist uses it to mark every filed bill paid, paid twice, refunded or unpaid. On the mock data, that flags INV-2207 as paid twice, from the invoice's side this time, and finds three invoices with no payment.
- `list_decisions()`: the decision register. When the person tells this agent "it is Namefold, the domain registrar", the archivist reads it and files Namefold's invoices without asking again.

Read-only: nothing the archivist asks changes the books or the learning log.

## What it will not do

- Post on a model's judgement
- Exclude a line without a human yes
- Re-expense payroll or transfers, whatever the feed suggests
- Delete a transaction or guess a figure
- Carry on after a balance check fails

## Run it

Needs Python 3, nothing to install. Check everything in one command:

```
python3 eval.py
```

It copies the repo to a temp folder, wipes the agent's memory, runs both months, loads the human's answers in between, and fails unless every line matches the answer key and every balance check holds. `python3 -m unittest discover -s tests` breaks the controls on purpose: a wrong fee, an entry out by 1p, an answer it can't read. Both run on every push.

To step through it yourself:

```
python3 agent.py                      # run 1, diagnose only (changes nothing)
python3 agent.py 1 --mode change      # run 1, apply what needs no human
python3 learn.py human_decisions_after_run1.csv --after-run 1
python3 agent.py 2 --mode change      # run 2, using what it learned
```

`ANTHROPIC_API_KEY` is optional: without it, parked lines keep a template reason and question, which is how the committed reports were produced. The eval always runs without it, so the result is the same every time.

The build spec, including every problem planted in the data, is in [`SPEC.md`](SPEC.md).
