# Does a reviewer sub-agent help on multi-file fixes?

COMP 590H final project, Fall 2026, by Jayden Webb. The full writeup is in
[docs/index.md](docs/index.md).

## Question
On SWE-bench fixes that touch several files, does a separate reviewer with a fresh
context raise the pass rate at the same total token budget, and does it beat the same
agent rereading its own diff?

## Result
No. The reviewer (C) solved no more held-out tasks than no review (A) at either budget.
Self-review (B) was ahead at 300k, but most of that lead is probably run-to-run variation.

| Version | 200k tokens | 300k tokens |
|---|---|---|
| A: no review | 25% (15/60) | 28% (17/60) |
| B: self-review | 27% (16/60) | 35% (21/60) |
| C: reviewer sub-agent | 25% (15/60) | 27% (16/60) |

## Three versions (same model, same settings, same total token cap)
- A, no review: the current agent, which submits its diff as is.
- B, self-review: the same agent rereads its own diff in the same context, then may revise once.
- C, reviewer sub-agent: a separate agent with a fresh context reviews the diff in a scratch
  copy of the repo, and the author revises, at most 2 rounds.

C minus A is the headline. C minus B shows whether a separate role helps beyond a second look.

## Settings
- Model: gpt-5.6-luna (UNC Azure deployment)
- Harness: Harbor 0.24.0 through the course evals adapter
- Agent: `webp_leonscottkennedy` in
  [590_agents](https://github.com/christhisway/590_agents/tree/0aa1d3b), frozen at commit
  0aa1d3b for the held-out runs. The first 57 trials of A at 200k ran on 4ec0c7a, one commit
  earlier; the writeup explains the difference.
- Token cap: one budget per task for author plus reviewer, 200,000 or 300,000 tokens. The
  agent's own loop stops at the cap too, so A doesn't get more tokens than B and C.
- Scoring: a task counts as solved when its hidden tests pass (Harbor reward 1.0).

## Task set
30 SWE-bench Verified tasks whose gold patch touches 2 to 6 files, out of the
71 multi-file tasks in Harbor's swebench-verified 1.0 (500 tasks). Tasks rated
">4 hours" were left out. Picked with seed 590, spread across 10 repos
(12 django, 3 each sphinx, sympy, pylint, 2 each xarray, matplotlib, astropy,
1 each pytest, scikit-learn, seaborn). The dev set has one task from each of
the six smaller repos plus 4 django.

- Dev: 10 tasks, used to build and tune the review step.
- Held out: 20 tasks x 3 versions x 2 budgets x 3 attempts = 360 trials.

## Layout
- docs/: the writeup (index.md, served by GitHub Pages) and the talk slides (slides.pdf)
- tasks/: the dev and held-out task lists
- jobs/: Harbor job configs, one per version, split and budget
- src/review.py: a copy of the review step the agent imports
- scripts/: start jobs, rerun infrastructure failures, build the tables and chart, and
  re-test patches from before and after a revision
- results/: the generated tables, per-trial data and labelled defects
- runs/: Harbor's output for every run, with agent trajectories and review logs

## Running the comparison
You need Docker, uv, and a `.env` in 590_agents with a model key. Clone this repo into
a folder named `j1-repo` (the job configs write there), next to `590_agents/` (checked out
at 0aa1d3b) and the course evals repo, named `evals/` or `agent_evals/`. Then, from
`j1-repo/`:

    bash scripts/run_job.sh held_out_C_reviewer "" --print-config   # free preview
    bash scripts/run_job.sh held_out_C_reviewer                     # 60 trials, billable
    python3 scripts/summarize.py                                    # rebuild results/, free

The other jobs are named the same way: see jobs/. The configs are already filled in for my
agent and model. RUNBOOK.md has the full setup, including Apple silicon and reruns.
