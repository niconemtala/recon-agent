"""The learning log: the agent's memory between runs, stored as learning_log.json.

Four sections, as in the spec:
  decision_register   things the human has already decided       (step 6)
  standing_approvals  things the agent may do without asking       (step 6)
  known_traps         mistakes to check for                        (step 6)
  scorecard           one row per session                          (step 5, now)

JSON, not a database: it is one small file a human can open and read, and
the agent reads all of it at the start of every run.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from loader import HERE

LOG_PATH = HERE / "learning_log.json"
EMPTY = {"decision_register": [], "standing_approvals": [], "known_traps": [], "scorecard": [],
         "questions": [], "proposals": []}


def load(path: Path = LOG_PATH) -> Dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(EMPTY))   # a fresh copy, never the shared constant
    with open(path, encoding="utf-8") as f:
        log = json.load(f)
    for key, default in EMPTY.items():
        log.setdefault(key, list(default))
    return log


def save(log: Dict[str, Any], path: Path = LOG_PATH) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)
        f.write("\n")


def upsert_scorecard(log: Dict[str, Any], row: Dict[str, Any]) -> None:
    """One row per (run, mode). Re-running the same run replaces its row
    instead of adding a duplicate, so the scorecard stays one line per session."""
    log["scorecard"] = [r for r in log["scorecard"]
                        if not (r["run"] == row["run"] and r["mode"] == row["mode"])]
    log["scorecard"].append(row)
    log["scorecard"].sort(key=lambda r: (r["run"], r["mode"]))


def store_proposals(log: Dict[str, Any], run_no: int, proposals: list) -> None:
    """Replace this run's PENDING proposals with fresh ones. Never propose
    something twice: not if the human already approved or rejected it, and not
    if an earlier run's proposal for the same thing is still waiting."""
    log["proposals"] = [p for p in log["proposals"] if not (p["run"] == run_no and p["status"] == "pending")]
    known = {(p["type"], p["target"]) for p in log["proposals"]}
    log["proposals"] += [p for p in proposals if (p["type"], p["target"]) not in known]
