# Slide outline: 6-minute talk (updated Dec 19 for the two-budget design)

Kris's split: 1 min question and baseline, 2 min change and trace, 2 min results and
trade-offs, 1 min lessons. The plan doc also says the six minutes include two for
questions, which doesn't add up with that split, so time yourself at about 4 to 5 and
check with Kris. Reuse the writeup's tables, chart and trace. [Brackets] wait on the
held-out runs (results/summary.md).

## Part 1: Question and baseline (1 min)
1. **Title.** "A second pair of eyes." Name, course, repo link.
2. **The question.** On multi-file fixes, does a fresh-context reviewer raise the pass rate
   at the same total token budget, and beat the agent rereading its own diff? The
   motivating finding: role-separated teams (MetaGPT, ChatDev, AgentCoder) catch errors a
   single agent misses. [Original study's key number.]
3. **Baseline.** One big number: the current agent solved [X]% of 20 held-out multi-file
   fixes at 200k tokens ([Y]% at 300k). One example of a cross-file miss from a trace.

## Part 2: Change and trace (2 min)
4. **Three versions.** The A/B/C table, with C highlighted. Same model, same total token
   cap for author plus reviewer.
5. **The review loop.** Diagram: author writes diff → reviewer (fresh context, scratch copy
   of the repo, own 35k-token allowance) → DEFECT lines or NO DEFECT FOUND → author
   revises → at most 2 rounds → submit. B is one self-review request in the author's own
   conversation, then one revision.
6. **Paying for review.** Every reviewer token comes out of the author's budget, so the
   author stops early to keep a reserve for one review and its revision (35k + 2 × the
   author's context for C, 3 × context for B, 15k to 75k). One line on the dev
   observation behind it: revisions cost 2 to 3.7 times the author's context.
7. **One trace.** The task from writeup section 8: the diff, the review lines, the
   revision, the reward.

## Part 3: Results (2 min)
8. **Why two budgets.** At 200k, A hit the cap in about a third of held-out trials and
   most of its solves used over 125k tokens, so a reserve competes with the author. Same
   comparison at 300k, decided before any held-out B or C run.
9. **Held-out table.** Success for A, B and C at 200k and 300k, with the paired C − A and
   C − B differences and their intervals. Highlight C. [numbers]
10. **Against the target.** C vs A, C vs B, same budget, at each budget, with checkmarks
    or not. [numbers]
11. **Review quality.** Share of diffs flagged and precision for B vs C, and how often a
    real defect got fixed. [numbers, from the hand-labelled defects]

## Part 4: Lessons (1 min)
12. **What I learned.** Target met or not at each budget, in one sentence, and the main
    reason. Whether the budget changed the answer. [fill in]
13. **Limits and next steps.** Small sample (one task = 5 points), django-heavy, one model,
    the author squeezed by the reserve, the second budget added after seeing A. [One or
    two next steps.]

Backup slides (for questions): per-task results at both budgets, run-to-run variation
across the 3 attempts, and how often the author stopped for the reserve.
