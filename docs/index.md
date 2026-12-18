---
layout: default
title: A second pair of eyes
---

<!-- DRAFT SKELETON (Nov 30, idea 2). Everything in [brackets] waits on your runs or your own wording.
     GitHub Pages: in the repo's Settings > Pages, set the source to the docs/ folder on main. -->

# A second pair of eyes: does a reviewer sub-agent help on multi-file fixes?

Jayden Webb · COMP 590H, Fall 2026 · [Code: link to the repo]

**In one line:** [Fill in last: e.g. "A fresh-context reviewer raised the pass rate from X% to Y% at the same token budget; self-review didn't."]

## 1. Question

On bug fixes that touch several files, does a reviewer sub-agent with its own fresh context raise how often the fix is correct, at the same total token budget? And does it help more than asking the same agent to reread its own diff?

## 2. Why this might work

- **Survey:** Wei et al. (2026), *Agentic Reasoning for Large Language Models*. Section 5.1 describes role-separated software teams (MetaGPT, ChatDev). Section 5.2.1 notes that cascading pipelines pass outputs downstream "with limited revision", and section 6.1 lists coding systems that split writing from testing or critique (AgentCoder, MapCoder).
- **Original study:** [AgentCoder, or ChatDev's code-review phase: full citation]. [Two or three sentences on its finding, in your words, with its numbers once you've read it.]
- **The counterpoint:** Self-Repair ("Is self-repair a silver bullet for code generation?", also in 6.1) [found that repair gains are limited mainly by the quality of the feedback; confirm when you read it]. That's the reason for condition B: if a second look from the same context isn't enough, a fresh context might give better feedback.
- **The gap in the current agent:** [from your baseline traces: e.g. a changed signature not updated at its call sites, or a test file left untouched.]

## 3. Hypothesis

A reviewer with a fresh context (C) raises the pass rate over the current agent (A) on multi-file tasks, because cross-file mistakes are easier to spot from outside the author's long working context. It also beats same-budget self-review (B), because self-review shares the author's context and tends to repeat the author's assumptions. Because all three versions share one token cap, any gain has to survive the reviewer's tokens coming out of the author's.

## 4. Setup

### Harness
[Why the course agent and Harbor: e.g. same agent as the baseline, Harbor 0.24.0 through the course evals adapter, reward 1.0 when the hidden tests pass.]

- **Model:** gpt-5.6-luna (UNC Azure deployment), the same in all three versions
- **Agent:** webp_leonscottkennedy (590_agents), with the review step in `src/review.py`
- **Budget per task:** 200,000 tokens total, author plus reviewer (input, cached included, plus output); [timeout]

### Tasks
30 SWE-bench Verified tasks whose reference patch changes 2 to 6 files, picked from the 71 multi-file tasks in Harbor's swebench-verified 1.0 (tasks rated over 4 hours left out). They span 10 repos, with 12 from django. 10 are development tasks, used to build and tune the review step. The other 20 are held out for the final comparison and were run [3] times each. The lists are in `tasks/`.

### Three versions

| Version | After the author finishes |
|---|---|
| A: no review | submit as is (the current agent) |
| B: self-review | the same agent rereads its diff in the same context and may revise once |
| C: reviewer sub-agent | a separate agent with a fresh context and read-only tools reviews the diff; the author revises; at most 2 rounds |

### What I measured
Task success (Harbor reward), wall time, total tokens (author plus reviewer), cost, and review rounds. From the logs and traces: the reviewer's precision (share of flagged defects that were real) and how often a correct review was ignored by the author.

### Target
C reaches at least [X + 20]% on the held-out tasks within the same token cap, and beats B by at least [d] points.

## 5. Baseline

<!-- Numbers: results/summary.md, held-out table, row A (python3 scripts/summarize.py). -->

| Version | Success (20 held-out × [3]) | Range across attempts | Median tokens / task | Median wall time |
|---|---|---|---|---|
| A: no review | [X]% | [a] to [b]% | [T] | [ ] |

[One or two sentences: where A falls short on multi-file fixes, with one example from a trace.]

## 6. What I changed

<!-- Facts to cover in your own words (from the Dec 18 change in 590_agents):
     - Every model request's input + output tokens go into one Budget (review.py). The loop stops
       before a request once the remaining budget is below the last request's input size, since the
       transcript only grows. Before, A had no cap at all.
     - B: the self-review prompt goes into the author's own conversation; with DEFECT lines, the
       author gets one revise turn.
     - C: a new conversation with only the shell tool, working in a scratch copy of the repo, so
       nothing it runs can change the author's files. Up to 2 review/revise rounds.
     - Review reserve (B and C only): while working, the author stops before it would eat into
       a reserve recomputed every step from its context size (each request resends the whole
       conversation): C keeps 35k + 2 x author context, B keeps 3 x author context, both
       clamped to 15k-75k, and nothing while the diff is empty. It covers one review round and
       its revision; a second C round runs only if a fresh reserve still fits.
     - B's self-review is one request without tools. C's reviewer has a 35k-token allowance (and
       12 steps); when it's nearly spent, it must give its verdict without tools.
     - Refit on dev (Dec 18): first-guess C reviews explored for 40-68k, revisions cost 2-3x the
       author's context, and diff size (250-1,100 tokens) predicted nothing. Frozen before held-out.
       [Report how often the author stopped for the reserve.]
     - Every review, revision and the final diff go to review_log.jsonl in each trial's agent/ folder. -->

[The review step: what the reviewer sees (the issue and the diff), what tools it has (read files, grep, run tests, no editing), the feedback format (one DEFECT line per problem, or NO DEFECT FOUND), and how the author responds.]

[How the shared token cap works, and what happens when too little budget is left for a review round.]

## 7. Results

### Held-out comparison

<!-- From results/summary.md. Cost: the UNC endpoint reports no dollar cost, so either price the tokens or drop the column. -->

| Version | Success | Range across attempts | Median tokens / task | Cost / task | Median wall time | Avg review rounds |
|---|---|---|---|---|---|---|
| A: no review | [ ]% | [ ] | [ ] | [ ] | [ ] | 0 |
| B: self-review | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ] |
| C: reviewer | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ] |

### Against the target

| Goal | Needed | Got | Met? |
|---|---|---|---|
| C vs A | ≥ [X + 20]% | [ ] | [ ] |
| C vs B | ≥ [d] points ahead | [ ] | [ ] |
| Same budget | all three under [TOKEN_CAP] | [ ] | [ ] |

### How good were the reviews?

<!-- Label results/defects_to_label.csv by hand (real, fixed), rerun summarize.py, copy its Review quality table. -->

| | B: self-review | C: reviewer |
|---|---|---|
| Diffs flagged with at least one defect | [ ]% | [ ]% |
| Flagged defects that were real (precision) | [ ]% | [ ]% |
| Real defects the author then fixed | [ ]% | [ ]% |
| Fixes broken by a revision | [ ] | [ ] |

![Pass rate and tokens per task for A, B and C](assets/results.png)

[Two or three sentences on the size of the differences, and how much results varied across the 3 attempts.]

## 8. One execution trace

[Pick one held-out task where review mattered: the reviewer caught a cross-file miss that the author then fixed, or the self-review approved a broken diff, or a revision broke a correct fix. Show the diff summary, the review lines, the revision, and the final reward. Link the Harbor trajectory.]

## 9. What this shows

[Did C meet the target? What the evidence supports, and what remains uncertain. Missing the target is fine if you explain why from the results and traces.]

### Trade-offs and limits
- [Equal budget means the author gets fewer tokens in C; did that cost A-level solves?]
- [Small sample: 20 held-out tasks, so each task moves the success rate by 5 points.]
- [12 of 30 tasks are django; results may not carry over to other repos or models.]
- [One model only.]

## 10. Next steps
- [ ]
- [ ]

## References
- Wei et al. (2026). *Agentic Reasoning for Large Language Models.* arXiv:2601.12538.
- [Original study: AgentCoder / ChatDev / MetaGPT]
- [Self-Repair]
- [Harbor; SWE-bench Verified]
