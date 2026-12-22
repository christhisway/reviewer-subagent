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

| Budget | A: success (20 tasks × 3) | Range across attempts | Median tokens / task | Hit the cap | Median wall time |
|---|---|---|---|---|---|
| 200k | 25% (15/60) | 20 to 30% | 166,351 | 33% | 1.3 min |
| 300k | 28% (17/60) | 25 to 35% | 155,574 | 12% | 1.3 min |

A's solves are concentrated: at each budget it solved only 7 of the 20 tasks at least once, and never solved the other 13. One of the misses is the cross-file kind the hypothesis is about. On astropy-14369 the fix changes the CDS unit grammar in `cds.py`, and astropy builds that parser from a generated table, `cds_parsetab.py`, which it loads without checking it against the grammar. In 4 of A's 6 attempts the agent changed the grammar but left the table alone, and all 4 failed; the one A attempt that passed regenerated it.

## 7. Results

All 360 held-out trials finished: 60 per version per budget, with no agent errors. Trials that failed before the agent ran (Docker build timeouts) or on a network failure talking to the model were left out and rerun; that affected 3 A trials at 200k (GitHub timeouts during Docker builds on Dec 18) and 14 B trials at 300k (during a VPN slowdown on Dec 19).

### Held-out comparison at 200k

| Version | Success | Range across attempts | Median tokens / task | Median wall time | Avg review rounds | Hit the cap | Stopped for reserve |
|---|---|---|---|---|---|---|---|
| A: no review | 25% (15/60) | 20 to 30% | 166,351 | 1.3 min | 0 | 33% | – |
| B: self-review | 27% (16/60) | 25 to 30% | 164,776 | 1.3 min | 0.97 | 33% | 52% |
| C: reviewer | 25% (15/60) | 20 to 30% | 164,087 | 1.5 min | 0.97 | 32% | 52% |

### Held-out comparison at 300k

| Version | Success | Range across attempts | Median tokens / task | Median wall time | Avg review rounds | Hit the cap | Stopped for reserve |
|---|---|---|---|---|---|---|---|
| A: no review | 28% (17/60) | 25 to 35% | 155,574 | 1.3 min | 0 | 12% | – |
| B: self-review | 35% (21/60) | 30 to 40% | 204,176 | 1.7 min | 1.00 | 18% | 18% |
| C: reviewer | 27% (16/60) | 20 to 35% | 230,168 | 1.7 min | 1.05 | 15% | 15% |

### Differences, paired by task

Each task's success rate across its 3 attempts, compared task by task, with a bootstrap 95% interval over the 20 tasks.

| Difference | 200k | 300k |
|---|---|---|
| C − A | +0 points (−5 to +5) | −2 points (−10 to +8) |
| C − B | −2 points (−10 to +5) | −8 points (−17 to −0) |
| B − A | +2 points (−7 to +10) | +7 points (+2 to +13) |

At 200k the three versions are indistinguishable. At 300k self-review is ahead of no review by 7 points, the only difference whose interval excludes zero, and the fresh reviewer is behind self-review. With six comparisons on 20 tasks, one interval just clearing zero could still be chance.

### Against the target

| Goal | Needed | Got at 200k | Got at 300k | Met? |
|---|---|---|---|---|
| C vs A | ≥ 45% at 200k, ≥ 48% at 300k (A + 20) | 25% | 27% | No |
| C vs B | ≥ [d] points ahead | 2 points behind | 8 points behind | No |
| Same budget | every trial under its cap | 176 of 180 (4 over by at most 1,204 tokens) | 180 of 180 | Nearly at 200k, yes at 300k |

### How good were the reviews?

Every DEFECT line raised on a held-out task (97 in all) was labelled by hand against the patch it was raised on and the task's reference fix. A defect counts as real only if it is a genuine problem in the patch for this issue (see section 4).

| | B at 200k | C at 200k | B at 300k | C at 300k |
|---|---|---|---|---|
| Diffs flagged with at least one defect | 38% | 33% | 40% | 33% |
| Flagged defects that were real (precision) | 92% | 57% | 92% | 70% |
| Real defects the author then fixed | 70% | 50% | 78% | 73% |
| Fixes broken by a revision | 0 | 0 | 1 | 1 |

The two reviewers fail in different ways. Self-review is almost always right (47 of its 51 lines were real), but nearly half of its real defects (22 of 47) were missing regression tests, which can't change the result because the hidden tests replace the agent's own. The fresh reviewer flagged more behaviour bugs (26 of its 29 real defects), but 17 of its 46 lines were not real: claims that contradict the reference fix, demands for limitations the reference shares, or improvements the issue didn't ask for. It was also short of budget: its reviewer ran out of its 35k allowance and had to give a verdict early in 81% of reviews at 200k and 86% at 300k, and it skipped its second round 18 and 14 times.

### Did the revisions change anything?

To see what a revision did on its own, every revised B and C patch (70 in all) was re-run through the task's tests twice: as it stood before the review and as submitted. All 70 submitted patches reproduced their original reward.

| | Revised patches | fail → pass | pass → fail | unchanged |
|---|---|---|---|---|
| B at 200k | 17 | 0 | 0 | 17 |
| C at 200k | 14 | 0 | 0 | 14 |
| B at 300k | 21 | 2 | 1 | 18 |
| C at 300k | 18 | 1 | 1 | 16 |

Only 5 of 70 revisions changed the outcome, all at 300k. The 3 that turned a failure into a pass each followed a defect labelled real (two on astropy-14369 and django-11885 for B, one on django-11885 for C); the 2 that broke a passing patch each followed a defect labelled not real, which the author obeyed. Most flagged patches were wrong in a way one revision couldn't repair: all 14 revised C patches at 200k failed both before and after.

![Held-out success rate and median tokens per task for A, B and C at 200k and 300k budgets. Success at 200k: A 25%, B 27%, C 25%; at 300k: A 28%, B 35%, C 27%. Median tokens at 200k: about 164K to 166K for all three; at 300k: A 156K, B 204K, C 230K.](assets/results.png)

*Left: success rate on the 20 held-out tasks, with the whisker showing the range across the 3 attempts. Right: median tokens per task, author plus reviewer, against each budget's cap. Generated by `scripts/make_chart.py` from `results/trials.csv`.*

Results varied by 5 to 15 points between attempts of the same version, about as much as the differences between versions, so a single attempt per task would not have been enough to compare them. Raising the budget from 200k to 300k helped B most (+8 points, interval +0 to +17), A slightly (+3) and C least (+2): with more room, fewer authors had to stop for the reserve (15 to 18% instead of 52%), but only self-review turned that room into solves.

## 8. One execution trace

**Task:** astropy-14369, self-review (B) at 300k, attempt `s8yyiJH`. **Reward:** 1.0. Trajectory: `runs/held_out_B_self_review_300k__2026-12-19__15-26-24/astropy__astropy-14369__s8yyiJH/agent/trajectory.json`.

1. **The author's patch.** After 207,589 tokens the author submitted a grammar change in `astropy/units/format/cds.py`, making division left-associative so `10+3J/m/s/kpc2` divides by each unit in turn, plus a test in `astropy/io/ascii/tests/test_cds.py`:

   ```
   division_of_units : DIVISION unit_expression
                     | unit_expression DIVISION unit_expression
                     | division_of_units DIVISION unit_expression
   ```

   It did not touch the generated parser table, `cds_parsetab.py`. Re-run through the task's tests, this patch fails: astropy loads the old table without checking it against the grammar, so the change never takes effect.

2. **The review.** With 92,411 tokens left (more than the 71,430 reserved for review), the author reread its own diff in one request without tools (25,212 tokens) and replied:

   > DEFECT: `astropy/units/format/cds_parsetab.py` was not regenerated after changing the CDS grammar, leaving the checked-in parser table inconsistent with `cds.py` and relying on runtime regeneration.

   The reference fix regenerates the same file, so this is a real defect, and the cross-file kind the hypothesis is about.

3. **The revision.** The author checked how astropy vendors its parser generator (`astropy/extern/ply`), wrote a short script that builds the table from the new grammar, and regenerated `cds_parsetab.py`. That revision used 52,289 tokens, more than twice the 23,810-token size of its conversation, and the agent hit the 300k cap right after regenerating the table, finishing at 285,090 tokens.

4. **The result.** The submitted patch (`cds.py`, the regenerated `cds_parsetab.py` and the test) passes. This is one of the 3 revisions in the study that turned a failure into a pass. The same defect was flagged in 7 other astropy trials across B and C; it was left unfixed in 4 of them, and all 4 failed.

## 9. What this shows

PLACEHOLDER: did C meet the target at either budget? What the evidence supports, and what remains uncertain. Missing the target is fine if you explain why from the results and traces.

### Trade-offs and limits
- **Equal budget squeezes the author.** In B and C the author stops early to leave a reserve; report how often that happened and whether it cost solves A got. [from the "Stopped for reserve" column]
- **The cap is checked before each request, not enforced exactly.** The check allows for the last request's input and output but not new tool output, so a trial can end slightly over its cap: 4 of 360 held-out trials did, all at 200k, by at most 1,204 tokens (0.6%).
- **A at 200k mostly ran one commit before the freeze** (see section 4); its cap check was slightly looser, which if anything favours A.
- **B at 300k ran partly during a VPN slowdown.** 14 of its trials failed on infrastructure or the network and were rerun the same night; the other 46 completed normally.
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
