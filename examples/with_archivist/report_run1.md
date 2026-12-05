# Reconciliation report, run 1

Mode: **CHANGE** · 34 bank lines [read] across 4 accounts · run on 2026-12-03

## What I need from you

1. **Answer 6 questions** (parked lines, below).
2. **Approve or reject 3 excludes** (tier 3: I may not exclude without a yes).

Everything else is backed by a vendor rule, a ledger entry, the reimbursement register or one of your earlier answers.

### Questions

Under each question: what I found that may help you decide, and where. Ask me to *investigate* any line for a wider search.

1. **B018** · 2026-10-05 · GBP -1,620.00 [read] · Harbour Offices  
   **Q:** The memo says 'INV-HO-18262 deposit'. Is this 1620.00 GBP a refundable deposit (an asset) or an expense?  
   *Why parked:* feed suggestion is confident (Rent, green) but no vendor rule or decision agrees; a green flag alone is not evidence; memo says 'deposit': asset or expense?  
   - paperwork: invoice INV-HO-18262 from Harbour Offices, dated 2026-09-28 [read]: Harbour Offices demands a GBP 1,620.00 security deposit from Fernhill Analytics under clause 6.2 of the 28 September 2026 Desk Licence Agreement, net of the 355.00 already held, with no VAT charged. Filed at `Finance/Bills/2026/Rent/2026-09-28 Harbour Offices - Invoice INV-HO-18262.pdf` *(archivist)*
   - 2026-10-01 bill GBP 2370.00 Harbour Offices 'October licence, Office 4' ref INV-HO-18461 *(ledger L001)*
   - 2026-10-05 GBP -2370.00 'Harbour Offices' memo 'INV-HO-18461': match *(this run, B017)*

2. **B027** · 2026-10-15 · GBP -480.00 [read] · Relaywire  
   **Q:** INV-2207 looks paid twice (B026 and B027). Was it, and should we request a refund?  
   *Why parked:* possible duplicate payment: ref INV-2207 [read] was already paid by B026  
   - paperwork: invoice INV-2207 from Relaywire, dated 2026-10-01 [read]: Relaywire invoice INV-2207 dated 1 October 2026 to Fernhill Analytics Ltd for a Relaywire Pro annual licence (Oct 2026 to Sep 2027), GBP 400.00 plus GBP 80.00 VAT, total GBP 480.00, payable in 14 days by bank transfer. Filed at `Finance/Bills/2026/Software & apps/2026-10-01 Relaywire - Invoice INV-2207.pdf` *(archivist)*
   - paperwork: credit note CN-0118 from Relaywire, dated 2026-11-09 [read]: Relaywire credit note CN-0118 to Fernhill Analytics refunding GBP 480.00 (GBP 400.00 plus 20% VAT) for a duplicate payment against INV-2207, refunded to the bank account on 10 November 2026. Filed at `Finance/Bills/2026/Software & apps/2026-11-09 Relaywire - Credit note CN-0118.pdf` *(archivist)*
   - 2026-10-09 bill GBP 480.00 Relaywire 'Annual plan' ref INV-2207 *(ledger L006)*
   - Relaywire -> Software & apps *(vendor_rules.csv)*
   - 2026-10-12 GBP -480.00 'Relaywire' memo 'INV-2207': match *(this run, B026)*

3. **B030** · 2026-10-16 · GBP -126.00 [read] · Transaction  
   **Q:** Who was this 126.00 GBP 'Transaction' on 2026-10-16 paid to, and what was it for?  
   *Why parked:* unknown payee: description is only 'Transaction' and there is no ref  
   - paperwork: invoice NF-0412 from Namefold, dated 2026-10-14 [read]: Namefold invoice NF-0412 dated 14 October 2026 to Fernhill Analytics Ltd for a quarterly domains and DNS plan (October to December 2026), totalling GBP 126.00 including 20% VAT, marked as paid by card. Filed at `Finance/Bills/2026/Software & apps/2026-10-14 Namefold - Invoice NF-0412.pdf` *(archivist)*

4. **B031** · 2026-10-24 · GBP -124.50 [read] · Skyline Card Plan  
   **Q:** What category should Skyline Card Plan (124.50 GBP) go to? The feed suggests Software & apps, but no rule backs it.  
   *Why parked:* feed suggestion is confident (Software & apps, green) but no vendor rule or decision agrees; a green flag alone is not evidence  
   - paperwork: statement SKY-ST-2610 from Skyline Card, dated 2026-10-24 [read]: Skyline Card statement SKY-ST-2610 dated 24 October 2026 for Fernhill Analytics Ltd, charging a GBP 124.50 monthly Metal business plan fee on the card account. Filed at `Finance/Bank/2026/Card statements/2026-10-24 Skyline Card - Statement SKY-ST-2610.pdf` *(archivist)*

5. **B033** · 2026-10-26 · GBP -3,200.00 [read] · BrightHire  
   **Q:** What is BrightHire (3200.00 GBP, memo 'Placement fee') and which category should it go to?  
   *Why parked:* no vendor rule, ledger entry or decision covers BrightHire  
   - paperwork: invoice BH-3310 from BrightHire, dated 2026-10-20 [read]: Invoice BH-3310 from recruitment firm BrightHire Talent to Fernhill Analytics for a GBP 3,200 placement fee (16% of first-year salary) for a permanent Data Analyst hire, due on receipt; BrightHire is not VAT registered. Filed at `Finance/Bills/2026/Recruitment/2026-10-20 BrightHire - Invoice BH-3310.pdf` *(archivist)*

6. **B022** · 2026-10-29 · GBP -7,657.48 [read] · PayrollCo  
   **Q:** The journal for 'US payroll 16-31 Oct' is not booked yet. Leave this parked and match it once the journal is in?  
   *Why parked:* payroll payment 'US payroll 16-31 Oct' [read] but no journal for that run in the books yet; timing: revisit next run. Never post payroll to Salaries.  
   - paperwork: nothing filed at 7657.48 GBP within 30 days *(archivist)*
   - 2026-10-15 journal USD -10241.67 PayrollCo 'US payroll 1-15 Oct expense split, credit clearing' ref JE-US-19 *(ledger L003)*
   - 2026-10-13 journal GBP -7760.27 PayrollCo 'Relief of clearing for US payroll 1-15 Oct (USD 10,241.67)' ref JE-US-19R *(ledger L004)*
   - 2026-10-13 GBP -7796.69 'PayrollCo' memo 'US payroll 1-15 Oct': match_with_remainder *(this run, B020)*

### Approvals

- **B021** · 2026-10-14 · USD -0.51 [read] · PayrollCo: exclude. 0.51 USD [read] is a fragment of a run already booked in JE-US-19, JE-US-19R [read]; not a separate payment
  - 2026-10-15 journal USD -10241.67 PayrollCo 'US payroll 1-15 Oct expense split, credit clearing' ref JE-US-19 *(ledger L003)*
  - 2026-10-13 journal GBP -7760.27 PayrollCo 'Relief of clearing for US payroll 1-15 Oct (USD 10,241.67)' ref JE-US-19R *(ledger L004)*
  - 2026-10-13 GBP -7796.69 'PayrollCo' memo 'US payroll 1-15 Oct': match_with_remainder *(this run, B020)*
- **B028** · 2026-10-22 · GBP -312.00 [read] · Oakline Furniture: exclude. Oakline Furniture -312.00 [read] refunded same day by B029 'Refund from employee re Oakline' [read]; net zero, not a company expense
  - 2026-10-22 GBP 312.00 'Card top-up' memo 'Refund from employee re Oakline': exclude *(this run, B029)*
- **B029** · 2026-10-22 · GBP 312.00 [read] · Card top-up: exclude. refund leg of B028; never income
  - 2026-10-22 GBP -312.00 'Oakline Furniture' memo '': exclude *(this run, B028)*

## What was changed

24 actions applied to the books, each followed by a delta check. All passed.

Held, not applied: B018, B021, B027, B030, B028, B029, B031, B033, B022 (waiting for your approval or answer).

| Account | Bank lines applied [derived] | Reconciled in books [derived] | Agree |
|---|---:|---:|:---:|
| GBP-CARD | -168.15 | -168.15 | ✓ |
| GBP-OPS | -34,646.33 | -34,646.33 | ✓ |
| USD-CARD | -176.49 | -176.49 | ✓ |
| USD-PASS | 0.00 | 0.00 | ✓ |

Every entry I wrote balances: 22 single-currency entries checked, legs add up to zero. A018 is a GBP to USD conversion: its legs only compare through a rate, and the rate they imply is 1.334850 [derived], used as is, not looked up.

## What was analysed

| Action | Lines | Net amount [derived] |
|---|---:|---|
| post | 18 | GBP -3,658.57, USD -176.49 |
| match | 4 | GBP -19,359.22, USD -5,339.40 |
| match_with_remainder | 1 | GBP -7,796.69 |
| transfer | 2 | GBP -4,000.00, USD 5,339.40 |
| exclude | 3 | GBP 0.00, USD -0.51 |
| park | 6 | GBP -13,207.98 |

<details><summary>Every line</summary>

| Line | Date | Amount [read] | Description | Action | Detail |
|---|---|---:|---|---|---|
| B001 | 2026-10-01 | GBP -18.00 | Cloudnote | post | Software & apps (posted as A001 to Software & apps) |
| B002 | 2026-10-02 | USD -32.00 | Pixelboard | post | Software & apps (posted as A002 to Software & apps) |
| B003 | 2026-10-02 | GBP -14.60 | Ridewell | post | Travel: taxis (posted as A003 to Travel: taxis) |
| B004 | 2026-10-03 | USD -20.00 | ModelForge | post | AI tools: subscriptions (posted as A004 to AI tools: subscriptions) |
| B005 | 2026-10-05 | USD -61.37 | ModelForge API | post | AI tools: usage (posted as A005 to AI tools: usage) |
| B017 | 2026-10-05 | GBP -2,370.00 | Harbour Offices | match | L001 (matched to L001 via payment A006) |
| B018 | 2026-10-05 | GBP -1,620.00 | Harbour Offices | park |  |
| B006 | 2026-10-06 | GBP -9.75 | Lunchbox | post | Meals (posted as A007 to Meals) |
| B007 | 2026-10-07 | GBP -45.00 | Meetscribe | post | Software & apps (posted as A008 to Software & apps) |
| B008 | 2026-10-08 | GBP -3,400.00 | PensionTrust | post | Employee benefits: pension (posted as A009 to Employee benefits: pension) |
| B009 | 2026-10-09 | USD -19.00 | Codeharbor | post | Software & apps (posted as A010 to Software & apps) |
| B010 | 2026-10-12 | GBP -22.30 | Ridewell | post | Travel: taxis (posted as A011 to Travel: taxis) |
| B026 | 2026-10-12 | GBP -480.00 | Relaywire | match | L006 (matched to L006 via payment A012) |
| B011 | 2026-10-13 | GBP -38.00 | Telcoline | post | Utilities: phone (posted as A013 to Utilities: phone) |
| B020 | 2026-10-13 | GBP -7,796.69 | PayrollCo | match_with_remainder | L004 + 36.42 to Bank fees (matched to L004, remainder 36.42 to Bank fees as A014) |
| B012 | 2026-10-14 | GBP -12.40 | Lunchbox | post | Meals (posted as A015 to Meals) |
| B021 | 2026-10-14 | USD -0.51 | PayrollCo | exclude |  |
| B027 | 2026-10-15 | GBP -480.00 | Relaywire | park |  |
| B030 | 2026-10-16 | GBP -126.00 | Transaction | park |  |
| B032 | 2026-10-16 | GBP -48.32 | Sent money to M. Okafor | post | Travel (posted as A016 to Travel) |
| B013 | 2026-10-19 | USD -44.12 | ModelForge API | post | AI tools: usage (posted as A017 to AI tools: usage) |
| B023 | 2026-10-20 | GBP -4,000.00 | Converted GBP USD | transfer |  (transfer A018 with B024) |
| B024 | 2026-10-20 | USD 5,339.40 | Converted GBP USD | transfer |  (already applied with its pair) |
| B025 | 2026-10-20 | USD -5,339.40 | ContractorPay | match | L005 (matched to L005 via payment A019) |
| B034 | 2026-10-20 | GBP -4.10 | Bank transfer fee | post | Bank fees (posted as A020 to Bank fees) |
| B014 | 2026-10-21 | GBP -16.90 | Ridewell | post | Travel: taxis (posted as A021 to Travel: taxis) |
| B028 | 2026-10-22 | GBP -312.00 | Oakline Furniture | exclude |  |
| B029 | 2026-10-22 | GBP 312.00 | Card top-up | exclude |  |
| B015 | 2026-10-23 | GBP -18.00 | Cloudnote | post | Software & apps (posted as A022 to Software & apps) |
| B031 | 2026-10-24 | GBP -124.50 | Skyline Card Plan | park |  |
| B033 | 2026-10-26 | GBP -3,200.00 | BrightHire | park |  |
| B016 | 2026-10-27 | GBP -11.20 | Lunchbox | post | Meals (posted as A023 to Meals) |
| B019 | 2026-10-28 | GBP -16,509.22 | UK Payroll Bureau | match | L002 (matched to L002) |
| B022 | 2026-10-29 | GBP -7,657.48 | PayrollCo | park |  |

</details>

## Scorecard row

| run | mode | date | lines | posted | matched | transfer_legs | excluded | parked | questions_asked | repeat_questions | answered_from_memory | stale_flags | approvals_requested | actions_applied | delta_checks_passed | stopped | accuracy | inputs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | change | 2026-12-03 | 34 | 18 | 5 | 2 | 3 | 6 | 6 | 0 | 0 | 0 | 3 | 24 | 24 | False | pending: run score.py | {'bank': 'bank_feed_run1.csv', 'ledger': ['ledger_run1.csv']} |

*Question wording:* no ANTHROPIC_API_KEY: 6 parked lines keep the template reason and question
