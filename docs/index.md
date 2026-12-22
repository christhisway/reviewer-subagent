---
layout: default
title: A second pair of eyes
---

<!-- DRAFT (Dec 19). Sections 1-6 describe the method and are ready for your edits.
     Everything marked PLACEHOLDER waits on the held-out runs (results/summary.md).
     GitHub Pages: in the repo's Settings > Pages, set the source to the docs/ folder on main. -->

# A second pair of eyes: does a reviewer sub-agent help on multi-file fixes?

Jayden Webb · COMP 590H, Fall 2026 · [Code: link to the repo]

**In one line:** PLACEHOLDER (write last, from section 7).

## 1. Question

On bug fixes that touch several files, does a reviewer sub-agent with its own fresh context raise how often the fix is correct, at the same total token budget? And does it help more than asking the same agent to reread its own diff?

Because every reviewer token comes out of the same budget as the author's, the answer can depend on how tight that budget is. So the comparison runs at two equal budgets, 200k and 300k tokens per task: does review pay for itself when the budget is tight, and does that change when it isn't?

## 2. Background

- **Survey:** Wei et al. (2026), *Agentic Reasoning for Large Language Models*. Section 5.1 describes role-separated software teams (MetaGPT, ChatDev). Section 5.2.1 notes that cascading pipelines pass outputs downstream "with limited revision", and section 6.1 lists coding systems that split writing from testing or critique (AgentCoder, MapCoder).
- **Original study:** [AgentCoder, or ChatDev's code-review phase: full citation]. [Two or three sentences on its finding, in your words, with its numbers once you've read it.]
- **The counterpoint:** Self-Repair ("Is self-repair a silver bullet for code generation?", also in 6.1) [found that repair gains are limited mainly by the quality of the feedback; confirm when you read it]. That's the reason for condition B: if a second look from the same context isn't enough, a fresh context might give better feedback.
- **The gap in the current agent:** PLACEHOLDER [from the held-out A traces: e.g. a changed signature not updated at its call sites, or a test file left untouched.]

## 3. Hypothesis

A reviewer with a fresh context (C) raises the pass rate over the current agent (A) on multi-file tasks, because cross-file mistakes are easier to spot from outside the author's long working context. It also beats same-budget self-review (B), because self-review shares the author's context and tends to repeat the author's assumptions. Because all three versions share one token cap, any gain has to survive the reviewer's tokens coming out of the author's; that is harder at 200k than at 300k.

## 4. Setup

### Harness
The agent is the one I built for the course (webp_leonscottkennedy in 590_agents), so A is the agent exactly as it was before this project, apart from now stopping at the token cap. Each task runs in its own SWE-bench Docker container through Harbor 0.24.0 and the course evals adapter. The reward is 1.0 when the task's hidden tests pass and 0.0 otherwise.

- **Model:** gpt-5.6-luna (UNC Azure deployment), the same in all three versions and both budgets
- **Agent:** a tool loop over the Responses API with a `shell` tool, at most 50 model steps. The review step is in `review.py` (590_agents/src/agents590/webp_leonscottkennedy/, copied to `src/review.py` here). Every held-out run uses the agent frozen at git tag `heldout-frozen` (commit 0aa1d3b), except the first 57 trials of A at 200k, which ran just before it on commit 4ec0c7a. The two differ only in the check before each request: the earlier one allowed for the last request's input but not its output, so near the cap it could make one more request. The review step is identical, and A doesn't use it.
- **Budget per task:** 200,000 or 300,000 tokens in total, author plus reviewer. A token here is an input token (cached ones included) or an output token of any model request, which is also what Harbor reports. Time limit: 3,000 seconds for the agent and 3,000 for the tests.

### Tasks
30 SWE-bench Verified tasks whose reference patch changes 2 to 6 files, picked with seed 590 from the 71 multi-file tasks in Harbor's swebench-verified 1.0 (tasks rated over 4 hours left out). They span 10 repos, with 12 from django.

- **Dev (10 tasks):** used to build and tune the review step and the token reserve. Nothing in sections 7 to 9 comes from them.
- **Held out (20 tasks):** run only once the review step was frozen, 3 attempts per task in each version and budget. The lists are in `tasks/`.

### Three versions

| Version | After the author finishes |
|---|---|
| A: no review | submit as is (the current agent) |
| B: self-review | the same agent rereads its diff in the same conversation, in one request without tools, then may revise once |
| C: reviewer sub-agent | a separate agent with a fresh context reviews the diff; the author revises; at most 2 rounds |

### Two budgets

| Budget | Versions | Attempts per task | Trials |
|---|---|---|---|
| 200k tokens | A, B, C | 3 | 180 |
| 300k tokens | A, B, C | 3 | 180 |

### What I measured
Task success (Harbor reward), wall time, total tokens (author plus reviewer), review rounds, how often the author hit the cap, and how often it stopped early to leave tokens for review. From the review logs and traces: the share of diffs a review flagged, the reviewer's precision (share of flagged defects that were real, labelled by hand), and how often a real defect was then fixed. A flagged defect counts as real only if it is a genuine problem in the patch for this issue; true statements about limitations the reference fix shares, or about improvements the issue didn't ask for, count as not real. Trials that failed before the agent started (Docker builds timing out on downloads from GitHub) say nothing about the agent; they are left out and rerun.

### Target
C reaches at least [X + 20]% on the held-out tasks at the same token cap, where X is A's held-out success at that budget, and beats B by at least [d] points.

## 5. What I changed

### The review step
When the author finishes, its diff (everything changed against the original commit, new files included) goes to a review:

- **B, self-review:** the author is asked, in its own conversation, to check its diff against the issue for cross-file problems: callers or tests the change should have touched but didn't. It answers in one request without tools.
- **C, reviewer:** a new conversation sees only the issue and the diff. It gets the `shell` tool in a scratch copy of the repository, so it can read files, search and run tests, but nothing it does reaches the author's files.

Both answer in the same format: one line per real problem starting `DEFECT:` and naming the file, or exactly `NO DEFECT FOUND`, with no style nits. Any DEFECT lines go back to the author, who fixes the real ones (with its tools) and says in one line why it leaves any it thinks are wrong. C can do a second review and revision; B stops after one. A diff with no changes skips review.

### The shared token cap
Every model request's tokens, author or reviewer, count toward one budget per task. Before each request the agent checks that the request (at least as large as the last one, since each request resends the whole conversation) still fits; if not, it stops. Before this project the agent had no token limit at all, so A would otherwise have had more tokens than B and C.

### The review reserve
If the author used the whole budget, B and C would have nothing left to review with. So in B and C, the author stops early once its next request would eat into a reserve kept back for one review round and its revision. The reserve is recomputed before every request from the size of the author's conversation, because that is what a revision costs: each revision request resends the author's whole conversation.

| | Reserve | Bounds |
|---|---|---|
| B | 3 × author context (one self-review request, then the revision) | 15k to 75k |
| C | 35k for the reviewer + 2 × author context for the revision | 15k to 75k |

While the diff is still empty, nothing is reserved. C's reviewer gets a 35k-token allowance (and at most 12 steps): once it's nearly spent, the reviewer must give its verdict in one last request without tools, so every review ends with a verdict. A second C round runs only if a fresh reserve still fits. A keeps the whole budget.

### Development observations (dev tasks, not results)
These came from single attempts on the 10 dev tasks while the review step was being built, and the settings changed between runs. They explain the design; they are not evidence for or against the hypothesis.

- With a fixed 20k-token minimum for review, the first C reviews explored for 40k to 68k tokens, and the revisions after them cost another 20k to 45k, about 2 to 3.7 times the author's context. The diff size (250 to 1,100 tokens on every dev task) predicted none of this, so the reserve is based on the author's context, not the diff.
- Self-review flagged a problem on 1 of 9 diffs; the fresh reviewer on 3 of 9. The same matplotlib defect (`set_xlim` still broken for reversed log limits) was flagged in two separate C runs.
- In one trial the author was stopped to keep tokens for reviewing a diff that was still empty; the reserve is now zero until there is a diff.
- With the 35k allowance, C reviews cost 30k to 37k and always ended with a verdict. Revisions still sometimes ran into the cap.

### Why two budgets
The plan was one budget, 200k, chosen so that A rarely hits it. On the held-out tasks A hit the 200k cap in about a third of trials, and 11 of its 15 solved trials used more than 125k tokens (dev showed the same: 4 of 6 dev solves used more than 110k). With a reserve of up to 75k, B and C's authors would stop around where A usually solved these tasks, so at 200k a gap between A and C could come from the budget alone rather than from what the review found. Instead of changing the budget, I kept 200k for all three versions and added a second, looser budget of 300k, also for all three, so both questions can be answered: does review pay for itself at a tight budget, and does it help when it isn't starved?

The 300k budget was chosen after seeing held-out A's token use at 200k, but before any held-out B or C run, and the review settings were frozen before either. Everything else about the two budgets is identical.

## 6. Baseline

PLACEHOLDER: A's held-out row at each budget, from results/summary.md.

| Budget | A: success (20 tasks × 3) | Range across attempts | Median tokens / task | Hit the cap | Median wall time |
|---|---|---|---|---|---|
| 200k | [ ]% | [ ] | [ ] | [ ]% | [ ] |
| 300k | [ ]% | [ ] | [ ] | [ ]% | [ ] |

[One or two sentences: where A falls short on multi-file fixes, with one example from a trace.]

## 7. Results

PLACEHOLDER: everything in this section waits on the held-out runs (results/summary.md).

### Held-out comparison at 200k

| Version | Success | Range across attempts | Median tokens / task | Median wall time | Avg review rounds | Hit the cap | Stopped for reserve |
|---|---|---|---|---|---|---|---|
| A: no review | [ ]% | [ ] | [ ] | [ ] | 0 | [ ]% | – |
| B: self-review | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ]% | [ ]% |
| C: reviewer | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ]% | [ ]% |

### Held-out comparison at 300k

| Version | Success | Range across attempts | Median tokens / task | Median wall time | Avg review rounds | Hit the cap | Stopped for reserve |
|---|---|---|---|---|---|---|---|
| A: no review | [ ]% | [ ] | [ ] | [ ] | 0 | [ ]% | – |
| B: self-review | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ]% | [ ]% |
| C: reviewer | [ ]% | [ ] | [ ] | [ ] | [ ] | [ ]% | [ ]% |

### Differences, paired by task

| Difference | 200k | 300k |
|---|---|---|
| C − A | [ ] points ([ ] to [ ]) | [ ] points ([ ] to [ ]) |
| C − B | [ ] | [ ] |
| B − A | [ ] | [ ] |

### Against the target

| Goal | Needed | Got at 200k | Got at 300k | Met? |
|---|---|---|---|---|
| C vs A | ≥ [X + 20]% | [ ] | [ ] | [ ] |
| C vs B | ≥ [d] points ahead | [ ] | [ ] | [ ] |
| Same budget | every trial under its cap | [ ] | [ ] | [ ] |

### How good were the reviews?

<!-- Label results/defects_to_label.csv by hand (real, fixed), rerun summarize.py, copy its Review quality tables. -->

| | B at 200k | C at 200k | B at 300k | C at 300k |
|---|---|---|---|---|
| Diffs flagged with at least one defect | [ ]% | [ ]% | [ ]% | [ ]% |
| Flagged defects that were real (precision) | [ ]% | [ ]% | [ ]% | [ ]% |
| Real defects the author then fixed | [ ]% | [ ]% | [ ]% | [ ]% |
| Fixes broken by a revision | [ ] | [ ] | [ ] | [ ] |

![Pass rate and tokens per task for A, B and C at both budgets](assets/results.png)

[Two or three sentences on the size of the differences, how much results varied across the 3 attempts, and whether the gap between versions changed between budgets.]

## 8. One execution trace

PLACEHOLDER: pick one held-out task where review mattered: the reviewer caught a cross-file miss that the author then fixed, the self-review approved a broken diff, or a revision broke a correct fix. Show the diff summary, the review lines, the revision, and the final reward, and link the Harbor trajectory.

## 9. What this shows

PLACEHOLDER: did C meet the target at either budget? What the evidence supports, and what remains uncertain. Missing the target is fine if you explain why from the results and traces.

### Trade-offs and limits
- **Equal budget squeezes the author.** In B and C the author stops early to leave a reserve; report how often that happened and whether it cost solves A got. [from the "Stopped for reserve" column]
- **The cap is checked before each request, not enforced exactly.** The check allows for the last request's input and output but not new tool output, so a trial can end slightly over its cap: [n] of 360 held-out trials did, by at most [x] tokens. [From results/trials.csv.]
- **A at 200k mostly ran one commit before the freeze** (see section 4); its cap check was slightly looser, which if anything favours A.
- **The second budget was added after seeing held-out A.** It was set before any held-out B or C run and applied to all three versions, but it wasn't in the original plan.
- **Small sample:** 20 held-out tasks, so one task moves a version's success rate by 5 points; the paired intervals in section 7 show how uncertain each difference is.
- **12 of 30 tasks are django;** results may not carry over to other repos or models.
- **One model only.**
- **Defect labels are my own judgment,** checked against the code and each task's reference fix.

## 10. Next steps
- PLACEHOLDER
- PLACEHOLDER

## References
- Wei et al. (2026). *Agentic Reasoning for Large Language Models.* arXiv:2601.12538.
- [Original study: AgentCoder / ChatDev / MetaGPT]
- [Self-Repair]
- [Harbor; SWE-bench Verified]
