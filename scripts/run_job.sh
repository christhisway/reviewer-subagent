#!/usr/bin/env bash
# Start one job from jobs/ with the Apple silicon fixes applied. Billable: every trial
# makes model calls. Run from anywhere; evals/ (or agent_evals/) and 590_agents/ must sit
# next to this repo.
#   bash scripts/run_job.sh <job> [attempts]
#   bash scripts/run_job.sh dev_A_no_review
#   bash scripts/run_job.sh held_out_C_reviewer 2     # held-out cut to 2 attempts
#   bash scripts/run_job.sh dev_A_no_review "" --print-config   # free preview
# Results land in runs/<job>__<timestamp>/; scripts/summarize.py reads the job name from
# that folder name, so don't rename it.
set -euo pipefail

JOB="${1:?usage: bash scripts/run_job.sh <job> [attempts] [extra harbor args]}"
ATTEMPTS="${2:-}"
shift $(( $# >= 2 ? 2 : 1 ))
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG="$REPO/jobs/$JOB.yaml"
[ -f "$CONFIG" ] || { echo "No job file $CONFIG"; exit 1; }
if [ -d "$REPO/../evals" ]; then EVALS="$REPO/../evals"; else EVALS="$REPO/../agent_evals"; fi

# An old 590_agents venv in the shell otherwise gets picked up instead of the project's.
unset VIRTUAL_ENV
# SWE-bench images are x86_64 only; without this Docker finds no arm64 manifest.
export DOCKER_DEFAULT_PLATFORM=linux/amd64

args=(-c "$CONFIG" --job-name "${JOB}__$(date +%Y-%m-%d__%H-%M-%S)")
[ -n "$ATTEMPTS" ] && args+=(-k "$ATTEMPTS")

cd "$EVALS"
start=$(date +%s)
uv run --locked harbor run "${args[@]}" "$@"
echo "Wall time: $(( ($(date +%s) - start) / 60 )) min"
