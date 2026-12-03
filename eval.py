"""Run the whole eval from a clean start and fail if anything is off.

Copies the repo into a temporary folder, wipes the learning log, then runs
both months the way a person would:

  run 1 (change mode) -> score -> load the human's answers -> run 2 -> score

It passes only if every line matches the answer key and every balance check
holds. Nothing in the repo itself is changed.

Usage: python3 eval.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
STEPS = [
    ["agent.py", "1", "--mode", "change"],
    ["score.py", "1"],
    ["learn.py", "human_decisions_after_run1.csv", "--after-run", "1"],
    ["agent.py", "2", "--mode", "change"],
    ["score.py", "2"],
]


def main() -> int:
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # same result every time
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "recon-agent"
        shutil.copytree(HERE, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        (work / "learning_log.json").unlink(missing_ok=True)

        for step in STEPS:
            print(f"$ python3 {' '.join(step)}")
            done = subprocess.run([sys.executable, *step], cwd=work, env=env, text=True,
                                  capture_output=True)
            out = done.stdout + done.stderr
            if done.returncode != 0:
                print(out)
                failures.append(f"{step[0]} exited with {done.returncode}")
                break
            if step[0] == "score.py":
                m = re.search(r"Run (\d+): (\d+)/(\d+) correct", out)
                print(f"  {m.group(0) if m else 'no score line'}")
                if not m or m.group(2) != m.group(3):
                    failures.append(f"run {step[1]}: {m.group(0) if m else 'no score'}")

        for run in (1, 2):
            report = (work / f"report_run{run}.md").read_text(encoding="utf-8")
            if "delta check failed" in report:
                failures.append(f"run {run}: a balance check failed")
            m = re.search(r"(\d+) actions applied to the books, each followed by a delta check\. All passed", report)
            print(f"Run {run}: " + (f"{m.group(1)}/{m.group(1)} balance checks passed" if m else "balance checks not reported"))
            if not m:
                failures.append(f"run {run}: balance checks not all passed")

    if failures:
        print("\nFAILED: " + "; ".join(failures))
        return 1
    print("\nPASSED: every line matches the answer key and every balance check holds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
