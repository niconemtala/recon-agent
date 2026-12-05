# Reconciliation report, run 2

Mode: **CHANGE** · 16 bank lines [read] across 4 accounts · run on 2026-12-03

## What I need from you

1. **Answer 4 questions** (parked lines, below).

Everything else is backed by a vendor rule, a ledger entry, the reimbursement register or one of your earlier answers.

### ⚠️ A stored decision no longer fits

- **C012**: stored decision DR-1.2 says this is Namefold, billed quarterly [read], but the last charge was 2026-10-16 [read] and this one came 32 days [derived] later, against about 91 expected. The rule does not fit, so it was not applied.

### Questions

Under each question: what I found that may help you decide, and where. Ask me to *investigate* any line for a wider search.

1. **C011** · 2026-11-16 · GBP -89.00 [read] · Oakline Furniture  
   **Q:** What is Oakline Furniture (89.00 GBP, memo '') and which category should it go to?  
   *Why parked:* no vendor rule, ledger entry or decision covers Oakline Furniture  
   - paperwork: receipt OF-58840 from Oakline Furniture, dated 2026-11-16 [read]: Oakline Furniture order receipt OF-58840 dated 16 November 2026 for a single monitor arm billed to Fernhill Analytics Ltd at GBP 89.00 including 20% VAT, paid by card. Filed at `Finance/Bills/2026/Office supplies/2026-11-16 Oakline Furniture - Receipt OF-58840.pdf` *(archivist)*
   - 2026-10-22 GBP -312.00 'Oakline Furniture' memo '': exclude (Oakline Furniture -312.00 [read] refunded same day by B029 'Refund from employee re Oakline' [read]) *(run 1, B028)*

2. **C012** · 2026-11-17 · GBP -126.00 [read] · Transaction  
   **Q:** DR-1.2 says the 126.00 GBP 'Transaction' is Namefold, billed quarterly, but it is back after 32 days. Is it still Namefold, and has the billing changed?  
   *Why parked:* stored decision DR-1.2 says this is Namefold, billed quarterly [read], but the last charge was 2026-10-16 [read] and this one came 32 days [derived] later, against about 91 expected. The rule does not fit, so it was not applied.  
   - paperwork: invoice NF-0466 from Namefold, dated 2026-11-17 [read]: Namefold invoice NF-0466 to Fernhill Analytics Ltd for domains and DNS on a monthly plan for 17 November to 16 December 2026, totalling GBP 126.00 including 20% VAT, paid by card. Filed at `Finance/Bills/2026/Software & apps/2026-11-17 Namefold - Invoice NF-0466.pdf` *(archivist)*
   - 2026-10-16 GBP -126.00 'Transaction' memo '': park (unknown payee: description is only 'Transaction' and there is no ref) *(run 1, B030)*
   - you said 'It is Namefold, the domain registrar, billed quarterly' -> Software & apps, conditions {'amount': '126.00', 'account': 'GBP-OPS', 'description': 'Transaction'} *(learning log DR-1.2)*
   - B030: Who was this 126.00 GBP 'Transaction' on 2026-10-16 paid to, and what was it for? *(learning log, run 1 question)*

3. **C013** · 2026-11-18 · GBP -640.00 [read] · Transaction  
   **Q:** Who was this 640.00 GBP 'Transaction' on 2026-11-18 paid to, and what was it for?  
   *Why parked:* unknown payee: description is only 'Transaction' and there is no ref  
   - paperwork: invoice FW-2026-118 from Fairway Accountants, dated 2026-11-16 [read]: Invoice from Fairway Accountants LLP to Fernhill Analytics Ltd for Q3 2026 quarterly VAT return preparation, GBP 533.33 plus 20% VAT, total GBP 640.00, payable within 7 days. Filed at `Finance/Bills/2026/Legal & professional/2026-11-16 Fairway Accountants - Invoice FW-2026-118.pdf` *(archivist)*
   - 2026-10-16 GBP -126.00 'Transaction' memo '': park (unknown payee: description is only 'Transaction' and there is no ref) *(run 1, B030)*
   - you said 'It is Namefold, the domain registrar, billed quarterly' -> Software & apps, conditions {'amount': '126.00', 'account': 'GBP-OPS', 'description': 'Transaction'} *(learning log DR-1.2)*
   - B030: Who was this 126.00 GBP 'Transaction' on 2026-10-16 paid to, and what was it for? *(learning log, run 1 question)*

4. **C014** · 2026-11-19 · GBP -19.80 [read] · Sent money to L. Varga  
   **Q:** Is this the payment for REIMB-5? If so, the register needs updating with the date and ref before it can be posted.  
   *Why parked:* amount and name match REIMB-5 [read], but the register says paid=no, ref=''. Register and bank disagree.  
   - paperwork: expense claim REIMB-5 from L. Varga, dated 2026-11-11 [read]: Expense claim REIMB-5 from L. Varga for a £19.80 train fare from London Liverpool Street to Cambridge on 2026-11-10 for the Lumen Bio pilot kick-off, submitted 2026-11-11 and approved by A. Brandt with a receipt attached. Filed at `Finance/Expense claims/2026/2026-11-11 L. Varga - Expense claim REIMB-5.xlsx` *(archivist)*
   - L. Varga GBP 19.80, approved=yes, paid=no, ref '', Train ticket (Travel) *(reimbursements REIMB-5)*

## Answered from memory (no question asked)

- **C004** · GBP -180.00 [read] · Harbour Offices: post to Rent deposit (asset) using DR-1.1 · **first use (tier 2): please glance**
- **C005** · GBP -124.50 [read] · Skyline Card Plan: post to Memberships & subscriptions using DR-1.3 · **first use (tier 2): please glance**
- **C006** · GBP -2,900.00 [read] · BrightHire: post to Recruiting: agency commissions using DR-1.4 · **first use (tier 2): please glance**
- **C008** · USD -0.44 [read] · PayrollCo: exclude using SA-1.1

## What was changed

11 actions applied to the books, each followed by a delta check. All passed.

Held, not applied: C011, C012, C013, C014 (waiting for your approval or answer).

| Account | Bank lines applied [derived] | Reconciled in books [derived] | Agree |
|---|---:|---:|:---:|
| GBP-CARD | -142.50 | -142.50 | ✓ |
| GBP-OPS | -19,827.48 | -19,827.48 | ✓ |
| USD-CARD | -20.00 | -20.00 | ✓ |
| USD-PASS | 5,073.76 | 5,073.76 | ✓ |

Every entry I wrote balances: 9 single-currency entries checked, legs add up to zero. A008 is a GBP to USD conversion: its legs only compare through a rate, and the rate they imply is 1.335200 [derived], used as is, not looked up.

## What was analysed

| Action | Lines | Net amount [derived] |
|---|---:|---|
| post | 6 | GBP -6,622.50, USD -20.00 |
| match | 2 | GBP -1,890.00 |
| match_with_remainder | 1 | GBP -7,657.48 |
| transfer | 2 | GBP -3,800.00, USD 5,073.76 |
| exclude | 1 | USD -0.44 |
| park | 4 | GBP -874.80 |

<details><summary>Every line</summary>

| Line | Date | Amount [read] | Description | Action | Detail |
|---|---|---:|---|---|---|
| C001 | 2026-10-29 | GBP -7,657.48 | PayrollCo | match_with_remainder | L102 + 36.42 to Bank fees (matched to L102, remainder 36.42 to Bank fees as A001) |
| C002 | 2026-11-03 | GBP -18.00 | Cloudnote | post | Software & apps (posted as A002 to Software & apps) |
| C003 | 2026-11-04 | GBP -2,370.00 | Harbour Offices | match | L103 (matched to L103 via payment A003) |
| C004 | 2026-11-04 | GBP -180.00 | Harbour Offices | post | Rent deposit (asset) (posted as A004 to Rent deposit (asset)) |
| C005 | 2026-11-06 | GBP -124.50 | Skyline Card Plan | post | Memberships & subscriptions (posted as A005 to Memberships & subscriptions) |
| C006 | 2026-11-09 | GBP -2,900.00 | BrightHire | post | Recruiting: agency commissions (posted as A006 to Recruiting: agency commissions) |
| C007 | 2026-11-10 | GBP 480.00 | Relaywire | match | L104 (matched to L104 via payment A007) |
| C008 | 2026-11-12 | USD -0.44 | PayrollCo | exclude |  (excluded) |
| C009 | 2026-11-13 | GBP -3,800.00 | Converted GBP USD | transfer |  (transfer A008 with C010) |
| C010 | 2026-11-13 | USD 5,073.76 | Converted GBP USD | transfer |  (already applied with its pair) |
| C011 | 2026-11-16 | GBP -89.00 | Oakline Furniture | park |  |
| C012 | 2026-11-17 | GBP -126.00 | Transaction | park |  |
| C013 | 2026-11-18 | GBP -640.00 | Transaction | park |  |
| C014 | 2026-11-19 | GBP -19.80 | Sent money to L. Varga | park |  |
| C015 | 2026-11-20 | USD -20.00 | ModelForge | post | AI tools: subscriptions (posted as A009 to AI tools: subscriptions) |
| C016 | 2026-11-24 | GBP -3,400.00 | PensionTrust | post | Employee benefits: pension (posted as A010 to Employee benefits: pension) |

</details>

## Scorecard row

| run | mode | date | lines | posted | matched | transfer_legs | excluded | parked | questions_asked | repeat_questions | answered_from_memory | stale_flags | approvals_requested | actions_applied | delta_checks_passed | stopped | accuracy | inputs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | change | 2026-12-03 | 16 | 6 | 3 | 2 | 1 | 4 | 4 | 0 | 4 | 1 | 0 | 11 | 11 | False | pending: run score.py | {'bank': 'bank_feed_run2.csv', 'ledger': ['ledger_run1.csv', 'ledger_run2_additions.csv']} |

*Question wording:* no ANTHROPIC_API_KEY: 4 parked lines keep the template reason and question
