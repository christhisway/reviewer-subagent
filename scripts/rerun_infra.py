"""Rerun the trials of one job that failed for reasons outside the agent (billable: one each).

    python3 scripts/rerun_infra.py runs/<job folder>            # runs them
    python3 scripts/rerun_infra.py runs/<job folder> --dry-run  # prints the command only

Infrastructure failures (a Docker build timing out on a GitHub download, say) never reach
the agent, and a model request failing on the network ends the agent's run without saying
anything about the agent; summarize.py leaves both out.
This starts a new job with the same split, condition and budget, named
<original job prefix>__<time>__rerun so summarize.py counts it with the original.
Harbor can't combine a job file with task filters, so the settings are passed directly,
taken from the job's config.json (TOKEN_CAP from the folder name, since Harbor masks it).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUDGETS = {"": "200000", "_300k": "300000"}


NETWORK = re.compile(r"Stopped early: the model request failed \((APIConnectionError|APITimeoutError)")


def infra_failures(job: Path) -> Counter[str]:
    """Trials that failed before the agent ran, or whose model requests failed on the network."""
    failed: Counter[str] = Counter()
    for result in job.glob("*/result.json"):
        trial = json.loads(result.read_text())
        trajectory = result.parent / "agent" / "trajectory.json"
        network = trajectory.is_file() and NETWORK.search(trajectory.read_text(errors="replace"))
        if (trial.get("exception_info") and trial.get("agent_execution") is None) or network:
            failed[trial["task_name"]] += 1
    return failed


def main() -> None:
    job = Path(sys.argv[1]).resolve()
    dry_run = "--dry-run" in sys.argv[2:]
    prefix = job.name.split("__", 1)[0]
    cap = BUDGETS["_300k" if prefix.endswith("_300k") else ""]
    config = json.loads((job / "config.json").read_text())
    agent = config["agents"][0]
    dataset = config["datasets"][0]
    failed = infra_failures(job)
    if not failed:
        print(f"No infrastructure failures in {job.name}.")
        return
    evals = REPO.parent / ("evals" if (REPO.parent / "evals").is_dir() else "agent_evals")
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["DOCKER_DEFAULT_PLATFORM"] = "linux/amd64"
    # One job per attempt count keeps -k exact when a task failed more than once.
    for count in sorted(set(failed.values())):
        tasks = [task for task, n in failed.items() if n == count]
        command = [
            "uv", "run", "--locked", "harbor", "run",
            "-d", f"{dataset['name']}@{dataset['version']}",
            *[arg for task in tasks for arg in ("-i", task)],
            "-k", str(count), "--n-concurrent", "2", "--env", "docker",
            "--agent", agent.get("import_path") or agent["name"],  # job file vs CLI runs
            *[arg for k, v in agent["kwargs"].items() for arg in ("--ak", f"{k}={v}")],
            "--model", agent["model_name"],
            "--ae", f"REVIEW_MODE={agent['env']['REVIEW_MODE']}",
            "--ae", f"TOKEN_CAP={cap}",
            "--jobs-dir", "../j1-repo/runs",
            "--job-name", f"{prefix}__{time.strftime('%Y-%m-%d__%H-%M-%S')}__rerun",
        ]  # fmt: skip
        print(f"Rerunning {len(tasks)} task(s) x {count}: {', '.join(tasks)}")
        print(" ".join(command))
        if not dry_run:
            subprocess.run(command, cwd=evals, env=env, check=True)


if __name__ == "__main__":
    main()
