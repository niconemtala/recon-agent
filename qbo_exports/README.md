# qbo_exports: drop this month's exports here

Put two CSV files in this folder each month, with any file names:

1. **Bank feed:** the month's bank lines, with columns
   `line_id, date, account, currency, amount, description, memo, suggested_category, suggestion`
2. **Ledger:** the bills, credits and journals booked for the month, with columns
   `entry_id, date, type, account, currency, amount, counterparty, memo, ref`

Then open the project in Claude Code and say **"reconcile"**. Claude checks this
folder first, tells the two files apart by their columns, skips anything an
earlier run already used, and tells you what it found before running.

Nothing in this folder is moved, renamed or deleted by the agent.

To send downloads here automatically: in your browser's download settings,
turn on "Ask where to save each file" and pick this folder when you export,
or point the default download folder here during month end.

## Raw QuickBooks Online exports

You can also drop the raw QBO exports straight in:

- **Bank lines:** Banking → pick the account → *For review* → Export icon
  (next to the printer). One bank account per file, at most 1,000 rows.
- **Books:** Reports → *Transaction List by Date* → Export → CSV.

Claude spots them, asks which bank account and currency each is for, and
converts them with `convert_qbo.py` into `qbo_exports/converted/`. The
originals are never changed. If a file is ambiguous (day/month order,
Debit/Credit columns) it stops and asks rather than guessing.

The converter was built from Intuit's help pages, not from a real export, so
check the first file it converts against QBO.
