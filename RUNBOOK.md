# Runbook: start the idea 2 runs (updated Nov 30)

Commands follow the course evals/ repo (Harbor 0.24.0, LocalCliAgent adapter).
Job configs were checked against Harbor 0.24.0's source, not run.

## 0. Layout
Put the three folders side by side:

    590_agents/   your agent, with .env holding your UNC key and deployment
    evals/        the course agent_evals repo
    j1-repo/      this folder

In every jobs/*.yaml, replace the three placeholders. One sed does all six files:

    cd j1-repo/jobs
    sed -i '' 's/YOUR_AGENT/your-agent-name/; s#openai/YOUR_DEPLOYMENT#openai/your-deployment#; s/YOUR_TOKEN_CAP/200000/' *.yaml

(On Linux drop the '' after -i. 200000 is only an example; pick a cap your agent
rarely hits on A, so B and C have room to spend on review.)

## 1. Before the first run
- Docker Desktop running, with at least 8 GB memory for 2 parallel tasks.
- SWE-bench images are x86_64. On an Apple silicon Mac, turn on
  Settings > General > "Use Rosetta for x86_64/amd64 emulation". Expect slower runs.
- The images are large and there are 30 of them; check free disk space.

    cd evals
    uv sync --locked
    uv sync --locked --project ../590_agents
    uv run --project ../590_agents agents590 --list

On Apple silicon, start every billable command below from a shell where
`VIRTUAL_ENV` is unset (an old 590_agents venv otherwise gets picked up) and with
the x86_64 platform forced, or Docker can't find the SWE-bench images:

    unset VIRTUAL_ENV
    export DOCKER_DEFAULT_PLATFORM=linux/amd64

## 2. Preview (no Docker, no model calls)

    uv run --locked harbor run -c ../j1-repo/jobs/dev_A_no_review.yaml --print-config

## 3. Smoke test: one task, one attempt (billable)

    uv run --locked harbor run -d swebench-verified@1.0 \
      -i django__django-11333 -k 1 --n-concurrent 1 --env docker \
      --agent eval_adapters.local:LocalCliAgent \
      --ak agent=YOUR_AGENT --ak package_path=../590_agents \
      --ak env_file=../590_agents/.env --model openai/YOUR_DEPLOYMENT \
      --ae REVIEW_MODE=none --jobs-dir ../j1-repo/runs

Check in `uv run --locked harbor view ../j1-repo/runs` that the trial has a
reward (0 or 1) and no exception, and that token totals show up.

## 4. Baseline: condition A
A needs the agent's own loop to stop at TOKEN_CAP (done Dec 18: the agent counts every
request into review.py's Budget), otherwise A gets more tokens than B and C.

scripts/run_job.sh applies the two Apple silicon fixes above, names the job folder after
the job file (summarize.py relies on that), and prints the wall time. From j1-repo/:

    bash scripts/run_job.sh dev_A_no_review               # 10 trials
    bash scripts/run_job.sh held_out_A_no_review          # 60 trials (20 x 3)

The held-out run can go overnight. Its pass rate is the [X] in the Research question draft.
If it's near 0% or near 100%, there's no room to show a difference: swap tasks from the
71-task pool before running B and C.

## 5. B and C

    bash scripts/run_job.sh dev_B_self_review
    bash scripts/run_job.sh dev_C_reviewer
    # check runs/<job>/<trial>/agent/review_log.jsonl in a few trials: is the reviewer
    # finding real defects, or approving everything?
    bash scripts/run_job.sh held_out_B_self_review
    bash scripts/run_job.sh held_out_C_reviewer

Short on time: pass 2 as the attempts argument (bash scripts/run_job.sh held_out_C_reviewer 2)
and say so in the writeup. Use the same count for all three held-out conditions.
To preview any job for free, add --print-config: bash scripts/run_job.sh dev_A_no_review "" --print-config

## 6. Results (free)

    python3 scripts/summarize.py

Writes results/summary.md (the writeup's tables, with paired differences), per_task.md,
trials.csv, and defects_to_label.csv. Fill in `real` and `fixed` (y/n) for each DEFECT line,
then rerun to get the review-quality table; labels already filled in are kept.

## 7. Second budget (Dec 19) and reruns
Held-out runs at two equal budgets, 200k and 300k, each with 3 attempts. The 300k jobs are
jobs/held_out_*_300k.yaml; summarize.py reads the budget from the job folder name.

    bash scripts/run_job.sh held_out_A_no_review_300k
    bash scripts/run_job.sh held_out_B_self_review_300k
    bash scripts/run_job.sh held_out_C_reviewer_300k

Trials that fail before the agent runs (Docker build timeouts on GitHub downloads) are left
out of the tables; summary.md lists the missing attempts. Rerun them with:

    python3 scripts/rerun_infra.py runs/<job folder>      # --dry-run prints the command

Every held-out run uses the agent frozen at the 590_agents tag `heldout-frozen` (0aa1d3b),
except the first 57 trials of A at 200k (held_out_A_no_review__2026-12-18__17-25-03), which
ran on 4ec0c7a; the only difference is the cap check counting the last request's output.
