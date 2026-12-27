---
layout: default
title: A second pair of eyes
---

# A second pair of eyes: does a reviewer sub-agent help on multi-file fixes?

Jayden Webb · COMP 590H, Fall 2026 · [Code](https://github.com/christhisway/reviewer-subagent) · [Agent](https://github.com/christhisway/590_agents/tree/0aa1d3b) · [Slides](slides.pdf)

**In one line:** No. At the same token budget, a reviewer with a fresh context solved no more held-out tasks than no review at all (25% against 25% at 200k tokens, 27% against 28% at 300k), and it did no better than the agent rereading its own diff.

## 1. Question

On bug fixes that touch several files, does a reviewer sub-agent with its own fresh context raise how often the fix is correct, at the same total token budget? And does it help more than asking the same agent to reread its own diff?

Because every reviewer token comes out of the same budget as the author's, the answer can depend on how tight that budget is. So the comparison runs at two equal budgets, 200k and 300k tokens per task: does review pay for itself when the budget is tight, and does that change when it isn't?

## 2. Background

- **Original survey:** Wei et al. (2026), *Agentic Reasoning for Large Language Models*, describes software agents organized like a development team. Section 5.1 covers role-based systems such as MetaGPT and ChatDev, where separate agents take on jobs like architect, engineer or tester. Section 6.1 covers multi-agent coding: AgentCoder splits the work into sequential roles, and MapCoder has agents repeatedly generate, test, analyze and repair code. Section 5.2.1 adds a warning, that cascading pipelines pass outputs downstream "with limited revision". The idea I took from it is a separate reviewer whose feedback goes back to the author for revision.
- **Original study:** ChatDev (Qian et al., 2024) builds small programs from a text description using a chain of agents with different roles. In its code-review step, a reviewer agent reads the programmer's code and the two go back and forth until it settles. The reviewer gets the code but not the conversation that produced it, which is close to the fresh context I give C's reviewer. ChatDev scored 0.395 on the authors' quality measure (completeness × executability × consistency), against 0.142 for a single-agent baseline, and taking away the agents' roles dropped it to 0.221. The review step on its own did less: programs that ran went from 74% to 81%, but quality only moved from 0.369 to 0.372. ChatDev also used about three times the single agent's tokens, and its quality measure doesn't check whether the code passes tests. So this project scores fixes with hidden tests and holds the token budget equal.
- **The counterpoint:** Self-Repair (Olausson et al., 2024, also in section 6.1) asks whether a model fixing its own code beats spending the same budget on fresh attempts. The gains were often modest and sometimes absent, especially at small budgets. Feedback quality mattered most: GPT-4's repairs passed 33% of the time with its own feedback and 53% with feedback from human programmers. That's the reason for condition B. If a model is held back by its feedback on its own work, a reviewer with a fresh context might do better than the author rereading its diff. The paper improved feedback with a stronger model or a person, not with a fresh context, so that part is my guess to test.
- **The gap in the current agent:** The baseline often fixes one file and misses the other. In 77 of A's 88 failed held-out attempts, the patch left out at least one file the reference fix changes (5 more were empty). That alone doesn't make a patch wrong, since 24 of A's 32 successful patches did the same and passed with a different fix. But sometimes the missing file is the whole problem. On django-14376, all 6 attempts renamed the deprecated MySQL settings `db` and `passwd` in `base.py` and never touched `client.py`, which still only read the old `db` option. All 3 hidden tests they failed cover `client.py`.

## 3. Hypothesis

A reviewer with a fresh context (referred to as approach C) raises the pass rate over the current agent (approach A) on multi-file tasks, because cross-file mistakes are easier to spot from outside the author's long working context. It also beats same-budget self-review (approach B), because self-review shares the author's context and tends to repeat the author's assumptions. Because all three versions share one token cap, any gain has to survive the reviewer's tokens coming out of the author's; that is harder at 200k than at 300k.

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
Task success (Harbor reward), wall time, total tokens (author plus reviewer), review rounds, how often the author hit the cap, and how often it stopped early to leave tokens for review. From the review logs and traces: the share of diffs a review flagged, the reviewer's precision (share of flagged defects that were real; Claude suggested the labels, and I reviewed and confirmed them), and how often a real defect was then fixed. A flagged defect counts as real only if it is a genuine problem in the patch for this issue; true statements about limitations the reference fix shares, or about improvements the issue didn't ask for, count as not real. Trials that failed before the agent started (Docker builds timing out on downloads from GitHub) say nothing about the agent; they are left out and rerun.

### Target
C beats A's held-out success by at least 20 points at the same token cap (so at least 45% at 200k and 48% at 300k), and beats B by at least 5 points.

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

A's solves are concentrated: at each budget it solved only 7 of the 20 tasks at least once, and never solved the other 13. Like django-14376 in section 2, astropy-14369 is the cross-file kind of miss the hypothesis is about. There the fix changes the CDS unit grammar in `cds.py`, and astropy builds that parser from a generated table, `cds_parsetab.py`, which it loads without checking it against the grammar. In 4 of A's 6 attempts the agent changed the grammar but left the table alone, and all 4 failed; the one A attempt that passed regenerated it.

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
| C vs B | ≥ 5 points ahead | 2 points behind | 8 points behind | No |
| Same budget | every trial under its cap | 176 of 180 (4 over by at most 1,204 tokens) | 180 of 180 | Nearly at 200k, yes at 300k |

### How good were the reviews?

Every DEFECT line raised on a held-out task (97 in all) was checked against the patch it was raised on and the task's reference fix. Claude suggested a label for each, and I then reviewed them, deciding 3 unclear ones myself and confirming the other 94. A defect counts as real only if it is a genuine problem in the patch for this issue (see section 4).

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

Results varied by 5 to 15 points between attempts of the same version, about as much as the differences between versions, so a single attempt per task would not have been enough to compare them. Raising the budget from 200k to 300k helped B most (+8 points, interval +0 to +17), A slightly (+3) and C least (+2): with more room, fewer authors had to stop for the reserve (15 to 18% instead of 52%), but only self-review's success rate rose noticeably.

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

**The reviewer missed its target at both budgets.** C needed to beat A by 20 points. It tied A at 200k and finished 2 points behind at 300k. The 95% intervals for C − A top out at +5 and +8 points, so a 20-point gain is very unlikely on tasks like these. It also needed to beat B by 5 points and finished behind B at both budgets, so the results don't support the hypothesis.

**Why the reviewer didn't help.** The logs and re-tests point to three reasons:

- **It rarely finished reviewing.** The reviewer starts without knowing the codebase, and in 81% of reviews at 200k and 86% at 300k it used up its 35k allowance and had to give a verdict early.
- **Its advice was mixed.** 17 of its 46 defects weren't real, and the author couldn't always tell. On django-14631, the author followed one of them and broke a passing patch.
- **Revisions rarely rescued a patch.** Of C's 32 revised patches, 1 went from fail to pass, 1 went from pass to fail, and 26 failed both before and after.

**Self-review's lead is weaker than it looks.** At 300k B solved 21 trials to A's 17, the only gain over A whose interval excludes zero. But its revisions fixed 2 patches and broke 1, a net gain of one solve. Until the review, B's author runs exactly like A's except for the token reserve, so the other 3 solves are most likely run-to-run variation. B is promising, not proven.

**What this supports.** On these tasks, a fresh-context reviewer with a 35k allowance cost more and solved no more: at 300k, C used about 781k tokens per solved trial, against 568k for A and 554k for B. That fits the background studies, where ChatDev's review step barely moved quality and Self-Repair was held back by weak feedback. It doesn't show that fresh-context review can't work. A reviewer with room to finish wasn't tested, and 20 tasks are too few to rule out a gain of a few points.

### Trade-offs and limits
- **Equal budget squeezes the author.** In B and C the author stops early to leave a reserve; that happened in 52% of trials at 200k and 15 to 18% at 300k. At 200k it doesn't seem to have cost many solves: C solved 16% of the trials where it stopped early, and A solved 18% on the same tasks (for B, 26% against 25%). At 300k too few trials stopped early (9 to 11 per version) to tell.
- **The cap is checked before each request, not enforced exactly.** The check allows for the last request's input and output but not new tool output, so a trial can end slightly over its cap: 4 of 360 held-out trials did, all at 200k, by at most 1,204 tokens (0.6%).
- **A at 200k mostly ran one commit before the freeze** (see section 4); its cap check was slightly looser, which if anything favours A.
- **B at 300k ran partly during a VPN slowdown.** 14 of its trials failed on infrastructure or the network and were rerun the same night; the other 46 completed normally.
- **The second budget was added after seeing held-out A.** It was set before any held-out B or C run and applied to all three versions, but it wasn't in the original plan.
- **Small sample:** 20 held-out tasks, so one task moves a version's success rate by 5 points; the paired intervals in section 7 show how uncertain each difference is.
- **12 of 30 tasks are django;** results may not carry over to other repos or models.
- **One model only.**
- **Defect labels are a judgment call.** They were suggested by Claude from the code and each task's reference fix, then reviewed and confirmed by me. No second person labelled them independently.

## 10. Next steps
- **Give the reviewer room to finish.** Most of C's reviews were cut off at 35k tokens, and on dev they ran to 40k to 68k when left to explore. The next test is a larger reviewer allowance, with the total budget raised equally for all three versions, on new held-out tasks because I've now studied these 20 closely. If C still doesn't beat A, the short allowance wasn't the main problem.
- **Start every version from the same author patch.** Here each version ran its own author, so run-to-run variation was mixed in with the effect of review. Running the author once per attempt, then branching into no review, self-review and reviewer, would remove most of that noise. With more tasks, it would also show whether self-review's 7-point lead at 300k is real.

## References
- **Survey:** Wei, T., Li, T.-W., Liu, Z., et al. (2026). *Agentic Reasoning for Large Language Models.* [arXiv:2601.12538](https://arxiv.org/abs/2601.12538).
- **Original study (ChatDev):** Qian, C., Liu, W., Liu, H., Chen, N., Dang, Y., Li, J., Yang, C., Chen, W., Su, Y., Cong, X., Xu, J., Li, D., Liu, Z., & Sun, M. (2024). ChatDev: Communicative Agents for Software Development. *Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 15174–15186. [doi:10.18653/v1/2024.acl-long.810](https://doi.org/10.18653/v1/2024.acl-long.810).
- **Self-Repair:** Olausson, T. X., Inala, J. P., Wang, C., Gao, J., & Solar-Lezama, A. (2024). Is Self-Repair a Silver Bullet for Code Generation? *International Conference on Learning Representations (ICLR 2024)*. [arXiv:2306.09896](https://arxiv.org/abs/2306.09896).
- **SWE-bench:** Jimenez, C. E., Yang, J., Wettig, A., Yao, S., Pei, K., Press, O., & Narasimhan, K. (2024). SWE-bench: Can Language Models Resolve Real-World GitHub Issues? *International Conference on Learning Representations (ICLR 2024)*. [arXiv:2310.06770](https://arxiv.org/abs/2310.06770).
- **SWE-bench Verified:** Chowdhury, N., Aung, J., Chan, J. S., et al. (2024, August 13). *Introducing SWE-bench Verified.* OpenAI. [openai.com/index/introducing-swe-bench-verified](https://openai.com/index/introducing-swe-bench-verified/).
- **Harbor:** Harbor Framework Team (2026). *Harbor: A framework for evaluating and optimizing agents and models in container environments* (version 0.24.0) [Computer software]. [doi:10.5281/zenodo.20953922](https://doi.org/10.5281/zenodo.20953922).
