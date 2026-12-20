"""Re-test B and C patches before and after their review. No model calls; Docker time only.

    python3 scripts/retest_patches.py build <out_dir>   # writes one local task per patch
    python3 scripts/retest_patches.py report <job_dir>  # after the Harbor run below

For every held-out B or C trial whose revision changed the patch, this writes two copies
of the task: <trial>__pre applies the patch logged just before review, <trial>__final the
patch logged at the end. Each copy's solution/solve.sh applies that patch instead of the
reference fix, so Harbor's oracle agent plus the task's own tests score it:

    cd ../agent_evals && DOCKER_DEFAULT_PLATFORM=linux/amd64 uv run --locked harbor run \\
      -p <out_dir> -a oracle --env docker --n-concurrent 2 -k 1 \\
      --jobs-dir ../j1-repo/runs --job-name retest_patches__<time>

The __final runs should reproduce each trial's original reward; if they don't, the tests
are flaky and the pre/post comparison can't be trusted.
"""

from __future__ import annotations

import base64
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from summarize import read_runs  # noqa: E402

CACHE = Path.home() / ".cache" / "harbor" / "tasks"
SOLVE = """#!/bin/bash
set -euo pipefail
# Applies a logged agent patch instead of the reference fix (scripts/retest_patches.py).
cd /testbed
echo '{patch}' | base64 -d > /tmp/agent_patch.diff
if [ -s /tmp/agent_patch.diff ]; then
  git apply --whitespace=nowarn /tmp/agent_patch.diff || patch --fuzz=5 -p1 -i /tmp/agent_patch.diff
fi
"""


def logged_diffs(trial_dir: Path) -> tuple[str, str] | None:
    log = trial_dir / "agent" / "review_log.jsonl"
    if not log.is_file():
        return None
    records = [json.loads(line) for line in log.read_text().splitlines()]
    if not any(r["event"] == "revise" for r in records):
        return None
    pre = next(r["diff"] for r in records if r["event"] == "pre_review")
    final = next((r["diff"] for r in records if r["event"] == "final"), pre)
    return (pre, final) if pre != final else None


def task_source(task: str) -> Path:
    found = sorted(CACHE.glob(f"*/{task}"), key=lambda p: p.stat().st_mtime)
    if not found:
        raise SystemExit(f"{task} is not in {CACHE}; run any job with it first")
    return found[-1]


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    trials = [t for t in read_runs(REPO / "runs") if t.split == "held_out" and not t.infra]
    dirs = {p.name: p for p in (REPO / "runs").glob("*/*") if p.is_dir()}
    index = []
    for t in trials:
        if t.condition not in "BC" or t.trial not in dirs:
            continue
        diffs = logged_diffs(dirs[t.trial])
        if diffs is None:
            continue
        for which, diff in zip(("pre", "final"), diffs, strict=True):
            target = out / f"{t.trial}__{which}"
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(task_source(t.task), target)
            encoded = base64.b64encode(diff.encode()).decode()
            (target / "solution" / "solve.sh").write_text(SOLVE.format(patch=encoded))
        index.append(
            {"trial": t.trial, "task": t.task, "condition": t.condition, "budget": t.budget,
             "reward": t.reward}
        )
    (out / "index.json").write_text(json.dumps(index, indent=1))
    print(f"{len(index)} trials, {2 * len(index)} task copies in {out}")


def report(job: Path) -> None:
    rewards: dict[str, float | None] = {}
    errors: dict[str, str] = {}
    for result in job.glob("*/result.json"):
        r = json.loads(result.read_text())
        name = r["task_name"]
        rewards[name] = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward")
        if r.get("exception_info"):
            errors[name] = r["exception_info"]["exception_type"]
    source = Path(json.loads((job / "config.json").read_text())["datasets"][0]["path"])
    # The generated tasks are temporary; a copy of their index is kept in results/.
    index_file = source / "index.json"
    if not index_file.is_file():
        index_file = REPO / "results" / "retest_index.json"
    index = json.loads(index_file.read_text())
    rows, mismatches, missing = [], [], []
    for item in index:
        pre = rewards.get(f"{item['trial']}__pre")
        final = rewards.get(f"{item['trial']}__final")
        if pre is None or final is None:
            missing.append(item["trial"])
            continue
        if final != item["reward"]:
            mismatches.append(f"{item['trial']}: original {item['reward']}, re-test {final}")
        rows.append((item, pre, final))
    lines = ["# Did revisions change the outcome? (scripts/retest_patches.py)", ""]
    for budget in ("200k", "300k"):
        lines += [f"## {budget}", "", "| Version | Revised patches | pass→pass | fail→pass | pass→fail | fail→fail |",
                  "|---|---|---|---|---|---|"]
        for c in "BC":
            mine = [(p, f) for i, p, f in rows if i["condition"] == c and i["budget"] == budget]
            count = {k: sum(1 for p, f in mine if (p, f) == k) for k in ((1, 1), (0, 1), (1, 0), (0, 0))}
            lines.append(f"| {c} | {len(mine)} | {count[(1, 1)]} | {count[(0, 1)]} | {count[(1, 0)]} | {count[(0, 0)]} |")
        lines.append("")
    lines += ["## Checks", "",
              f"- Final patches that didn't reproduce the original reward: {len(mismatches)} of {len(rows)}",
              *[f"  - {m}" for m in mismatches],
              f"- Trials missing a re-test result: {len(missing)} {missing if missing else ''}",
              f"- Re-test runs with an exception: {len(errors)} {sorted(errors.items()) if errors else ''}", ""]
    out = REPO / "results" / "retest.md"
    out.write_text("\n".join(lines))
    print(out.read_text())


if __name__ == "__main__":
    {"build": build, "report": report}[sys.argv[1]](Path(sys.argv[2]).resolve())
