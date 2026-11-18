---
name: reconcile
description: Run the month-end bank reconciliation with the user in chat. Runs the reconciliation agent, asks the user its open questions and approvals one by one, saves their answers to the agent's memory, applies what is clear, and walks them through the self-review. Use when the user says "reconcile", "run the reconciliation", "do month end", "run October / November / run 3", "what does the agent need from me", or wants to answer or approve the agent's questions.
---

# Month-end reconciliation, done in chat

The person you are helping may have never seen this project. They should not need a terminal or any file: you run every command, read every output, and ask them only what a human must decide. Keep your messages short and plain. Explain a step in one line the first time it comes up.

## Your role, and its limits

- **The program decides every line. You never do.** Do not change, overrule or add a decision, and never edit `output_run*.csv`, `report_run*.md`, `self_review_run*.md` or `learning_log.json` by hand. Everything goes through the scripts.
- **You ask, record and run.** The human answers the questions and gives the approvals.
- **Never invent a figure, vendor or category.** Quote amounts exactly as the report gives them. If an answer is unclear, ask again rather than guess.
- **Never open `answer_key_run*.csv`.** They are the test set; only `score.py` reads them.
- This program does not post into the real QuickBooks. Say so if the user asks.

## Step 0: get oriented

1. Read the `scorecard` in `learning_log.json` (it may not exist yet: then this is run 1). The next run number is the highest run there plus 1.
2. Runs 1 and 2 have built-in files (October and November demo data). For any later run, the month's exports live in **`qbo_exports/`**. Run `python3 inbox.py`: it finds the new bank feed and ledger files by their columns, skips files earlier runs used, and prints the exact command for this run. Tell the user which files you found and confirm before running.
   - **Raw QuickBooks exports** are listed as "needs converting", with the command. Before converting a bank export, ask the user which bank account it is for (one account per file) and its currency. Use the account's name exactly as QBO shows it in the ledger's Account column, or already-booked items for that bank won't match; for a ledger export, ask the currency. Run the command `inbox.py` printed with those filled in. If the converter says `STOP` (ambiguous dates, Debit/Credit columns, a missing column), ask the user the one thing it needs and rerun with that flag. Show the user how many rows were converted and any rows skipped, then run `python3 inbox.py` again. The converter was built from Intuit's documentation, not a real export: on its first real file, show the user two or three converted lines next to the originals and ask them to confirm amounts, signs and dates look right.
   - If it says "Not ready" or lists files it doesn't recognise, tell the user plainly what is missing (it names the missing columns) and ask them to drop the right export into `qbo_exports/`. Never guess which file is which.
   - Never move, rename or delete files in `qbo_exports/`.
3. If `learning_log.json` has proposals with status `pending` from an earlier run, handle them first (as in step 6), because they affect this run.
4. Tell the user in one line what you are about to do: "I'll look at October first without changing anything, then bring you the questions."

## Step 1: look first (DIAGNOSE)

Run `python3 agent.py N` (for runs after 2, use the exact `--bank` / `--ledger` command `inbox.py` printed). If it prints `STOP`, show the user the message in plain words and stop. Otherwise read `report_runN.md`.

Give the user a 3-line summary: how many lines, how many are clear, how many questions and approvals you need from them, and any "⚠️ A stored decision no longer fits".

## Give context, and offer to investigate

Nobody should have to decide blind. Before every approval or question:

1. Run `python3 evidence.py N <line>` and show the user the 2 to 4 facts that matter most, each with where it came from, e.g. "Last month an Oakline purchase (£312) was personal and refunded the same day *(run 1, B028)*". Lead with history and their own earlier answers; skip facts that add nothing.
2. Every approval and question gets an **"Investigate"** option. If the user picks it:
   - run `python3 evidence.py N <line> --deep` (every month on file: same amount under another payee, same ref, the payee's name in other memos, the gap since the last charge);
   - you may also read, never change, other files in this project folder;
   - only if the user asks, and with the tools this session has, look further (for example their email or Drive for a receipt or invoice). Search for the specific line (payee, amount, date), read only, and say where each finding came from;
   - report what you found in a few bullets, each with its source, and say plainly if nothing turned up and who might know (whoever made the payment, the card holder, the vendor's invoice).
   - Then ask the same question again. A finding is evidence for the user, never the answer: the user still decides.

## Step 2: approvals (tier 3)

For each line under "Approvals" in the report, ask with the AskUserQuestion tool: options "Approve", "Reject (keep it parked)" and "Investigate". Give the line, date, amount, description, the reason and its context. A pair (purchase and its refund) is one question. Ask up to 4 at once. Remember which lines were approved.

## Step 3: the questions

For each parked line, ask its question with its context (you may make the wording friendlier, but keep every figure exactly). Use AskUserQuestion with options where the answer is a choice, and always offer "Investigate" and "Don't know yet, leave it parked". AskUserQuestion takes at most 4 options and adds a free-text "Other" itself, so keep to two real choices plus those two:

- Which category: offer the feed's suggestion and the closest categories already used in `vendor_rules.csv`; the user can type another.
- Deposit: "Asset (refundable deposit)" or "Expense".
- Possible duplicate: "Yes, paid twice (refund requested)" or "No, two separate charges".
- Payroll timing: nothing to decide; tell them it resolves once the journal is booked.
- Unknown payee, register mismatch, stale rule: free text.

## Step 4: save the answers to memory

Turn each answer that should apply in future months into one row of `answers_after_runN.csv` with columns `about,decision,becomes`. `becomes` must use one of these shapes exactly:

- `rule: <Vendor> -> <Category>`
- `rule: <Vendor> + memo contains <word> -> <Category>` (when only some of that vendor's lines qualify)
- `rule: amount <0.00> + description <text> on <ACCOUNT> -> <Category>` (for vague descriptions like "Transaction"); add `; note vendor alias <Name>` when the user names the real vendor
- `standing approval: ...` only if the user says to always do it without asking, and only for payroll fragments under a limit or same-day out-and-back refunds
- `known trap: check invoice ref against already-matched lines before posting` for confirmed duplicates

Put what the user said in `decision`, in their words. If they mention a billing rhythm (monthly, quarterly), keep that word in `decision`: the agent uses it to spot stale rules later.

Answers that are not a rule ("wait for the journal", "refund requested", "the register needs updating") do not go in the file. Keep them as to-dos for the closing summary.

**Before saving, show the user the rows in plain English** ("From next month: Oakline Furniture goes to Office supplies") and get a yes. Then run `python3 learn.py answers_after_runN.csv --after-run N`. If it prints `STOP`, fix the row it names (ask the user if the meaning is unclear) and run it again.

## Step 5: apply (CHANGE)

Ask "Shall I apply everything that's clear now?". On yes, run
`python3 agent.py N --mode change --approve <lines approved in step 2>` (plus `--bank/--ledger` as in step 1; leave out `--approve` if none).
If it prints `STOPPED`, a balance check failed: tell the user exactly what the message says and stop. Do not retry with changes.

Answers saved in step 4 count from the next run. If the user wants this month's answered lines applied now, offer to run this month's files again as run N+1 (diagnose, then change), and explain that in one line.

## Step 6: self-review

Read `self_review_runN.md`. Tell the user any line marked ✗ plainly. For each pending proposal, ask "Approve" or "Reject" with AskUserQuestion, giving the proposal's reason. Then run `python3 approve.py <approved ids>` and `python3 approve.py --reject <rejected ids>`.

## Step 7: close

A short summary:
- applied: posted, matched, transfers, excludes (numbers from the report)
- still open: parked lines and the to-dos from step 4
- memory: rules saved, proposals approved or rejected
- the scorecard row (for runs 1 and 2 you may also run `python3 score.py N` and quote the accuracy)

Finish with what happens next month: "Next time I'll use today's answers and only ask about new things."
