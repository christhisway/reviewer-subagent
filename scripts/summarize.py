"""Turn the Harbor runs in runs/ into the writeup's tables. Free: reads files only.

    python3 scripts/summarize.py [runs_dir] [out_dir]      # defaults: runs/ results/

Only job folders started by scripts/run_job.sh count (named <split>_<condition>__<time>,
or <split>_<condition>_300k__<time> for the second budget; Harbor masks TOKEN_CAP in the
saved config, so the budget comes from the name), so smoke tests and other ad hoc runs
are left out. Writes to out_dir:
  trials.csv            one row per trial
  summary.md            the section 5 and 7 tables, per split, plus paired differences
  per_task.md           success per task and condition (backup slide)
  defects_to_label.csv  every DEFECT line a review raised; fill in `real` and `fixed`
                        (y/n) by hand and rerun to get the review-quality table.
                        Rerunning keeps labels already filled in.
"""

from __future__ import annotations

import csv
import json
import random
import re
import statistics
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
JOB_DIR = re.compile(r"^(dev|held_out)_(A_no_review|B_self_review|C_reviewer)(?:_(300k))?__")
CONDITIONS = {"A_no_review": "A", "B_self_review": "B", "C_reviewer": "C"}
NAMES = {"A": "A: no review", "B": "B: self-review", "C": "C: reviewer"}
MODES = {"A": "none", "B": "self", "C": "reviewer"}
# Harbor redacts TOKEN_CAP's value in logs, so the number may read [REDACTED].
# A network failure talking to the model ends the agent's run without saying anything about it.
NETWORK_MESSAGE = re.compile(r"Stopped early: the model request failed \((APIConnectionError|APITimeoutError)")
CAP_MESSAGE = re.compile(r"Stopped early: the \S+-token cap was reached")
RESERVE_MESSAGE = re.compile(r"Stopped early: the author stopped to leave \d+ tokens for review")


@dataclass
class Trial:
    split: str
    budget: str
    condition: str
    job: str
    task: str
    trial: str
    attempt: int = 0
    reward: float | None = None
    exception: str = ""
    infra: bool = False  # failed before the agent ran, or on the network (not the agent's doing)
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    budget_used: int = 0
    reviewer_tokens: int = 0
    cap_hit: bool = False
    reserve_hit: bool = False
    wall_secs: float = 0.0
    review_rounds: int = 0
    skipped_rounds: int = 0
    flagged: bool = False
    defects: list[tuple[int, str]] = field(default_factory=list)
    started_at: str = ""

    @property
    def solved(self) -> bool:
        # Errors during or after the agent's run count as failures; infra failures are
        # left out of the tables entirely and listed for a rerun.
        return self.reward is not None and self.reward >= 1.0

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens


def _secs(start: str | None, end: str | None) -> float:
    if not start or not end:
        return 0.0
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def read_trial(path: Path, split: str, budget: str, condition: str, job: str) -> Trial:
    result = json.loads((path / "result.json").read_text())
    mode = (result.get("config", {}).get("agent", {}).get("env") or {}).get("REVIEW_MODE")
    if mode != MODES[condition]:
        raise SystemExit(f"{path}: REVIEW_MODE is {mode!r}, but the job name says {condition}")
    agent = result.get("agent_result") or {}
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    trial = Trial(
        split=split,
        budget=budget,
        condition=condition,
        job=job,
        task=result["task_name"],
        trial=result["trial_name"],
        reward=rewards.get("reward"),
        exception=((result.get("exception_info") or {}).get("exception_type") or ""),
        input_tokens=agent.get("n_input_tokens") or 0,
        cached_tokens=agent.get("n_cache_tokens") or 0,
        output_tokens=agent.get("n_output_tokens") or 0,
        wall_secs=_secs(result.get("started_at"), result.get("finished_at")),
        started_at=result.get("started_at") or "",
    )
    trial.infra = bool(trial.exception) and result.get("agent_execution") is None
    trajectory = path / "agent" / "trajectory.json"
    if trajectory.is_file():
        text = trajectory.read_text(errors="replace")
        trial.cap_hit = bool(CAP_MESSAGE.search(text))
        trial.reserve_hit = bool(RESERVE_MESSAGE.search(text))
        if NETWORK_MESSAGE.search(text):
            trial.infra = True
            trial.exception = trial.exception or "network: model request failed"
    log = path / "agent" / "review_log.jsonl"
    if log.is_file():
        for line in log.read_text().splitlines():
            record = json.loads(line)
            used = record.get("used") or {}
            trial.budget_used = max(trial.budget_used, sum(used.values()))
            trial.reviewer_tokens = max(trial.reviewer_tokens, used.get("reviewer", 0))
            if record["event"] == "review":
                trial.review_rounds += 1
                trial.defects += [(record["round"], d) for d in record["defects"]]
                if record["round"] == 1 and record["defects"]:
                    trial.flagged = True
            elif record["event"] == "skipped_round":
                trial.skipped_rounds += 1
    return trial


def read_runs(runs: Path) -> list[Trial]:
    split_tasks = {
        split: set((REPO / "tasks" / f"{split}.txt").read_text().split())
        for split in ("dev", "held_out")
    }
    trials: list[Trial] = []
    for job in sorted(p for p in runs.iterdir() if p.is_dir()):
        match = JOB_DIR.match(job.name)
        if not match:
            continue
        split, condition, budget = match[1], CONDITIONS[match[2]], match[3] or "200k"
        for path in sorted(p for p in job.iterdir() if (p / "result.json").is_file()):
            trial = read_trial(path, split, budget, condition, job.name)
            if trial.task not in split_tasks[split]:
                raise SystemExit(f"{path}: {trial.task} is not in tasks/{split}.txt")
            trials.append(trial)
    # Attempt n is the nth trial of a task in that split, budget and condition, by start time,
    # across however many job folders it took.
    groups: dict[tuple[str, str, str, str], list[Trial]] = defaultdict(list)
    for trial in trials:
        if not trial.infra:
            groups[(trial.split, trial.budget, trial.condition, trial.task)].append(trial)
    for group in groups.values():
        for n, trial in enumerate(sorted(group, key=lambda t: t.started_at), 1):
            trial.attempt = n
    return trials


def pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "n/a"


def median(values: list[float]) -> float:
    return statistics.median(values) if values else 0.0


def condition_table(trials: list[Trial]) -> list[str]:
    rows = [
        "| Version | Success | Range across attempts | Trials (agent errors) | Median tokens / task "
        "| Median wall time | Avg review rounds | Hit the cap | Author stopped for reserve |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in "ABC":
        mine = [t for t in trials if t.condition == c]
        if not mine:
            continue
        by_attempt: dict[int, list[Trial]] = defaultdict(list)
        for t in mine:
            by_attempt[t.attempt].append(t)
        rates = [sum(t.solved for t in g) / len(g) for g in by_attempt.values()]
        spread = (
            f"{100 * min(rates):.0f} to {100 * max(rates):.0f}%" if len(rates) > 1 else "one attempt"
        )
        errors = sum(bool(t.exception) for t in mine)
        rows.append(
            f"| {NAMES[c]} | {pct(sum(t.solved for t in mine), len(mine))} | {spread} "
            f"| {len(mine)} ({errors}) | {median([t.tokens for t in mine]):,.0f} "
            f"| {median([t.wall_secs for t in mine]) / 60:.1f} min "
            f"| {statistics.mean(t.review_rounds for t in mine):.2f} "
            f"| {pct(sum(t.cap_hit for t in mine), len(mine))} "
            f"| {pct(sum(t.reserve_hit for t in mine), len(mine))} |"
        )
    return rows


def paired_difference(
    trials: list[Trial], a: str, b: str, key: str = "condition", seed: int = 590
) -> str | None:
    """Mean per-task success of b minus a, with a bootstrap 95% interval over tasks.

    a and b are values of the Trial field named by key (a condition, or a budget).
    """
    rate: dict[str, dict[str, float]] = defaultdict(dict)
    for c in (a, b):
        per_task: dict[str, list[bool]] = defaultdict(list)
        for t in trials:
            if getattr(t, key) == c:
                per_task[t.task].append(t.solved)
        for task, solved in per_task.items():
            rate[task][c] = sum(solved) / len(solved)
    diffs = [r[b] - r[a] for r in rate.values() if a in r and b in r]
    if not diffs:
        return None
    rng = random.Random(seed)
    means = sorted(
        statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(10_000)
    )
    low, high = means[249], means[9_749]
    return (
        f"| {b} − {a} | {100 * statistics.mean(diffs):+.0f} points | "
        f"{100 * low:+.0f} to {100 * high:+.0f} | {len(diffs)} |"
    )


def review_quality(trials: list[Trial], labels: dict[tuple[str, int, str], dict[str, str]]) -> list[str]:
    rows = ["| | B: self-review | C: reviewer |", "|---|---|---|"]
    cells: dict[str, list[str]] = defaultdict(list)
    for c in "BC":
        mine = [t for t in trials if t.condition == c and t.review_rounds]
        found = [(t, r, d) for t in mine for r, d in t.defects]
        labelled = [labels.get((t.trial, r, d), {}) for t, r, d in found]
        real = [x for x in labelled if x.get("real", "").lower() in ("y", "n")]
        real_yes = [x for x in real if x["real"].lower() == "y"]
        fixed = [x for x in real_yes if x.get("fixed", "").lower() in ("y", "n")]
        cells["Diffs flagged with at least one defect (round 1)"].append(
            pct(sum(t.flagged for t in mine), len(mine))
        )
        cells["DEFECT lines raised (labelled)"].append(f"{len(found)} ({len(real)})")
        cells["Flagged defects that were real (precision)"].append(pct(len(real_yes), len(real)))
        cells["Real defects the author then fixed"].append(
            pct(sum(x["fixed"].lower() == "y" for x in fixed), len(fixed))
        )
        cells["Rounds skipped for lack of budget"].append(str(sum(t.skipped_rounds for t in mine)))
    rows += [f"| {name} | {' | '.join(v)} |" for name, v in cells.items()]
    return rows


def per_task_table(trials: list[Trial]) -> list[str]:
    rows = ["| Task | A | B | C |", "|---|---|---|---|"]
    cell: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for t in trials:
        cell[(t.task, t.condition)].append(t.solved)
    for task in sorted({t.task for t in trials}):
        marks = [
            f"{sum(cell[(task, c)])}/{len(cell[(task, c)])}" if cell[(task, c)] else "–"
            for c in "ABC"
        ]
        rows.append(f"| {task} | {' | '.join(marks)} |")
    return rows


def budget_table(trials: list[Trial]) -> list[str]:
    rows = ["| Version | 200k | 300k | Change, paired by task (95% interval) |", "|---|---|---|---|"]
    for c in "ABC":
        cells = []
        for budget in ("200k", "300k"):
            mine = [t for t in trials if t.condition == c and t.budget == budget]
            cells.append(pct(sum(t.solved for t in mine), len(mine)) if mine else "–")
        diff = paired_difference([t for t in trials if t.condition == c], "200k", "300k", "budget")
        change = diff.split("|")[2].strip() + " (" + diff.split("|")[3].strip() + ")" if diff else "–"
        rows.append(f"| {NAMES[c]} | {cells[0]} | {cells[1]} | {change} |")
    return rows


EXPECTED_ATTEMPTS = {"held_out": 3, "dev": 1}


def missing_attempts(trials: list[Trial], infra: list[Trial]) -> list[str]:
    """Tasks with fewer valid trials than planned, in a split, budget and condition run so far."""
    have: dict[tuple[str, str, str, str], int] = defaultdict(int)
    for t in trials:
        have[(t.split, t.budget, t.condition, t.task)] += 1
    out: list[str] = []
    for t in infra:
        key = (t.split, t.budget, t.condition, t.task)
        if have[key] < EXPECTED_ATTEMPTS[t.split]:
            out.append(f"- {t.split} {t.budget} {t.condition}: {t.task} has {have[key]} "
                       f"of {EXPECTED_ATTEMPTS[t.split]} (failed in {t.job})")
            have[key] = EXPECTED_ATTEMPTS[t.split]  # list each task once
    return out


LABEL_FIELDS = ["trial", "condition", "task", "round", "defect", "real", "fixed", "note"]


def update_labels(path: Path, trials: list[Trial]) -> dict[tuple[str, int, str], dict[str, str]]:
    old: dict[tuple[str, int, str], dict[str, str]] = {}
    if path.is_file():
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                old[(row["trial"], int(row["round"]), row["defect"])] = row
    rows: list[dict[str, str]] = []
    for t in trials:
        for r, d in t.defects:
            prior = old.get((t.trial, r, d), {})
            rows.append(
                {
                    "trial": t.trial,
                    "condition": t.condition,
                    "task": t.task,
                    "round": str(r),
                    "defect": d,
                    "real": prior.get("real", ""),
                    "fixed": prior.get("fixed", ""),
                    "note": prior.get("note", ""),
                }
            )
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, LABEL_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {(row["trial"], int(row["round"]), row["defect"]): row for row in rows}


def main() -> None:
    runs = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "runs"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "results"
    out.mkdir(parents=True, exist_ok=True)
    trials = read_runs(runs)
    if not trials:
        print(f"No job folders from scripts/run_job.sh in {runs} yet.")
        return

    with (out / "trials.csv").open("w", newline="") as f:
        names = [n for n in asdict(trials[0]) if n != "defects"] + ["solved", "tokens"]
        writer = csv.DictWriter(f, names, lineterminator="\n")
        writer.writeheader()
        for t in trials:
            row = {k: v for k, v in asdict(t).items() if k != "defects"}
            writer.writerow({**row, "solved": t.solved, "tokens": t.tokens})

    labels = update_labels(out / "defects_to_label.csv", trials)
    lines = [
        "# Results summary",
        "",
        "Generated by scripts/summarize.py; don't edit by hand. Trials that errored while "
        "or after the agent ran count as failures; trials that failed before the agent ran "
        "(infrastructure) are left out and listed at the end. Tokens are input (cached "
        "included) plus output, as Harbor reports them.",
    ]
    infra = [t for t in trials if t.infra]
    trials = [t for t in trials if not t.infra]
    per_task = ["# Success per task (solved / attempts)"]
    for split in ("held_out", "dev"):
        for budget in ("200k", "300k"):
            mine = [t for t in trials if t.split == split and t.budget == budget]
            if not mine:
                continue
            title = f"{split.replace('_', '-')} tasks, {budget} budget"
            lines += ["", f"## {title}", "", *condition_table(mine)]
            pairs = [p for p in (paired_difference(mine, *ab) for ab in ("AC", "BC", "AB")) if p]
            if pairs:
                lines += [
                    "",
                    "Paired by task (each task's success rate across its attempts), with a "
                    "bootstrap 95% interval over tasks:",
                    "",
                    "| Difference | Mean | 95% interval | Tasks |",
                    "|---|---|---|---|",
                    *pairs,
                ]
            if any(t.condition in "BC" for t in mine):
                lines += ["", "### Review quality", "", *review_quality(mine, labels)]
            per_task += ["", f"## {title}", "", *per_task_table(mine)]
        budgets = {t.budget for t in trials if t.split == split}
        if len(budgets) > 1:
            lines += ["", f"## {split.replace('_', '-')} tasks: 200k vs 300k", "", *budget_table(
                [t for t in trials if t.split == split]
            )]
    if infra:
        lines += [
            "",
            "## Infrastructure failures (left out)",
            "",
            *[f"- {t.job}: {t.trial} ({t.exception})" for t in infra],
        ]
    missing = missing_attempts(trials, infra)
    if missing:
        lines += ["", "## Missing attempts (scripts/rerun_infra.py runs/<job>)", "", *missing]
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    (out / "per_task.md").write_text("\n".join(per_task) + "\n")
    print((out / "summary.md").read_text())


if __name__ == "__main__":
    main()
