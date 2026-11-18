"""Score the agent's output against an answer key. The only file allowed to read the key.

Scores on the action per bank line, because the action is the decision that
matters: a right category on a wrong action is still a wrong posting.

Usage: python3 score.py [run_no]      (default 1)
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

import learning_log
from report import ACCURACY_PENDING

HERE = Path(__file__).parent

# The key's column names are not known to the agent's author, so look for
# the likely ones instead of hard-coding one guess.
ID_COLS = ["line_id", "id", "bank_line"]
ACTION_COLS = ["action", "correct_action", "expected_action"]
WHY_COLS = ["why", "reason", "rationale", "explanation", "notes"]


def _pick(cols, candidates, required=True):
    for c in candidates:
        if c in cols:
            return c
    if required:
        sys.exit(f"answer key has no column among {candidates}; its columns are {cols}")
    return None


def _read(path: Path):
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames or [], list(r)


def score(run_no: int = 1) -> None:
    out_cols, out_rows = _read(HERE / f"output_run{run_no}.csv")
    key_cols, key_rows = _read(HERE / f"answer_key_run{run_no}.csv")

    kid, kact, kwhy = _pick(key_cols, ID_COLS), _pick(key_cols, ACTION_COLS), _pick(key_cols, WHY_COLS, False)
    got = {r["line_id"]: r for r in out_rows}

    wrong, missing = [], []
    for k in key_rows:
        lid = k[kid]
        if lid not in got:
            missing.append(lid)
            continue
        if got[lid]["action"].strip() != k[kact].strip():
            wrong.append((lid, k[kact], got[lid]["action"], k.get(kwhy, "") if kwhy else "", got[lid]["reason"]))

    total = len(key_rows)
    right = total - len(wrong) - len(missing)
    print(f"Run {run_no}: {right}/{total} correct ({100 * right / total:.0f}%)\n")

    # Write only the headline number into the scorecard. The agent reads the
    # learning log on its next run, so per-line answers must never go there.
    log = learning_log.load()
    for row in log["scorecard"]:
        if row["run"] == run_no:
            row["accuracy"] = f"{right}/{total}"
    learning_log.save(log)

    # Same headline number into the report's scorecard row, replacing the marker.
    report = HERE / f"report_run{run_no}.md"
    if report.exists():
        text = report.read_text(encoding="utf-8")
        report.write_text(text.replace(ACCURACY_PENDING, f"{right}/{total}"), encoding="utf-8")

    exp_counts = Counter(k[kact] for k in key_rows)
    got_counts = Counter(r["action"] for r in out_rows)
    print(f"{'action':<22}{'expected':>9}{'agent':>7}")
    for a in sorted(set(exp_counts) | set(got_counts)):
        print(f"{a:<22}{exp_counts[a]:>9}{got_counts[a]:>7}")

    if missing:
        print(f"\nMissing from output: {', '.join(missing)}")
    extra = set(got) - {k[kid] for k in key_rows}
    if extra:
        print(f"In output but not in key: {', '.join(sorted(extra))}")

    if wrong:
        print(f"\nWrong lines ({len(wrong)}):")
        for lid, exp, act, why, agent_reason in wrong:
            print(f"  {lid}: expected {exp:<21} got {act}")
            if why:
                print(f"        key says:   {why}")
            print(f"        agent said: {agent_reason}")


if __name__ == "__main__":
    score(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
