# Self-review, run 2

Ten questions I answer about my own run, each re-checked from the files. ✗ means I found a problem.

1. **Did every bank line get exactly one decision?** ✓  
   16 decisions for 16 lines [derived].

2. **Did every action pass its delta check, and do bank and books agree per account?** ✓  
   11 of 11 checks passed; 4 of 4 accounts agree [derived].

3. **Was anything posted on the feed suggestion alone?** ✓  
   No: every post re-checked against a vendor rule, stored decision or reimbursement.

4. **Was any payroll line posted to Salaries, or any transfer expensed?** ✓  
   No.

5. **Was anything excluded without an approval?** ✓  
   No. Approved: C008 (SA-1.1). 

6. **How many questions did I ask, and did I repeat any?** ✓  
   4 asked, 0 repeat.

7. **Which of your earlier answers did I use, and which for the first time?** ✓  
   C004 used DR-1.1 (first time); C005 used DR-1.3 (first time); C006 used DR-1.4 (first time); C008 used SA-1.1.

8. **Are any earlier questions still open?** ✓  
   6 earlier question(s): 6 answered or resolved.

9. **Which figures did I calculate rather than read, so you can spot-check them?** ✓  
   C001: 36.42; C009: 1.335200; C010: 1.335200; C012: 32 days.

10. **Which rule or decision turned out stale?** ✓  
   DR-1.2: contradicted by C012.

## Proposed changes to my memory

Nothing below is applied until you approve it: `python3 approve.py <id> [<id> ...]`

- **P-2.1** · suspend DR-1.2: DR-1.2 was contradicted by C012. Suspend it until you answer, so it cannot be applied to a later line by mistake.
- **P-2.2** · confirm DR-1.1: DR-1.1 was applied for the first time to C004. Confirm it worked as you meant, and it stops being flagged for a glance.
- **P-2.3** · confirm DR-1.3: DR-1.3 was applied for the first time to C005. Confirm it worked as you meant, and it stops being flagged for a glance.
- **P-2.4** · confirm DR-1.4: DR-1.4 was applied for the first time to C006. Confirm it worked as you meant, and it stops being flagged for a glance.
