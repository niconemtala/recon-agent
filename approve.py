"""The human's side of the self-review: approve or reject proposed memory changes.

Usage:
  python3 approve.py P-2.1 P-2.2          approve these
  python3 approve.py --reject P-2.3       reject this one

Only two kinds of change exist, and both only touch the decision register:
  suspend  the rule is not applied again until the human re-answers
  confirm  the rule worked as meant; stop flagging it as a first use
Like every memory, an approval only counts for LATER runs: approving after
run 2 changes run 3 onwards, never a re-run of run 2.
Nothing is ever deleted (spec: never delete). A suspended rule stays in the
log with its history, marked suspended, and who/when.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

import learning_log


def decide(ids, approve: bool) -> None:
    log = learning_log.load()
    proposals = {p["id"]: p for p in log.get("proposals", [])}
    register = {e["id"]: e for e in log["decision_register"]}
    unknown = [i for i in ids if i not in proposals]
    if unknown:
        sys.exit(f"No such proposal: {', '.join(unknown)}")

    for pid in ids:
        p = proposals[pid]
        if p["status"] != "pending":
            print(f"{pid}: already {p['status']}, left as is")
            continue
        p["status"] = "approved" if approve else "rejected"
        p["decided_on"] = str(date.today())
        if approve:
            entry = register[p["target"]]
            if p["type"] == "suspend":
                entry["suspended"] = {"by": pid, "on": str(date.today()), "after_run": p["run"], "why": p["why"]}
            elif p["type"] == "confirm":
                entry["confirmed"] = {"by": pid, "on": str(date.today()), "after_run": p["run"]}
        print(f"{pid}: {p['status']} ({p['type']} {p['target']})")
    learning_log.save(log)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Approve or reject proposed memory changes")
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--reject", action="store_true")
    args = ap.parse_args()
    decide(args.ids, approve=not args.reject)
