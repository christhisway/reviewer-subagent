# Slide outline: 6-minute talk (draft, updated Nov 30 for idea 2)

Kris's split: 1 min question and baseline, 2 min change and trace, 2 min results and
trade-offs, 1 min lessons. The plan doc also says the six minutes include two for
questions, which doesn't add up with that split, so time yourself at about 4 to 5 and
check with Kris. Reuse the writeup's tables, chart and trace.

## Part 1: Question and baseline (1 min)
1. **Title.** "A second pair of eyes." Name, course, repo link.
2. **The question.** One sentence. The finding that motivated it: role-separated teams
   (MetaGPT, ChatDev, AgentCoder) catch errors a single agent misses. [Original study's key number.]
3. **Baseline.** One big number: the current agent solved [X]% of 20 multi-file fixes.
   One example of a cross-file miss from a trace.

## Part 2: Change and trace (2 min)
4. **Three versions.** The A/B/C table, with C highlighted. Same model, same token cap.
5. **The review loop.** Diagram: author writes diff → reviewer (fresh context, read-only
   tools) → DEFECT lines or NO DEFECT FOUND → author revises → at most 2 rounds → submit.
   B is the same loop with the author reviewing itself.
6. **One trace.** The task from writeup section 8: the diff, the review lines, the
   revision, the reward.

## Part 3: Results (2 min)
7. **Held-out table.** Success, tokens, time and rounds for A, B and C. Highlight C.
8. **Against the target.** C vs A, C vs B, same budget, with checkmarks or not.
9. **Review quality.** Precision of B vs C, and how often a real defect got fixed.

## Part 4: Lessons (1 min)
10. **What I learned.** Target met or not, in one sentence, and the main reason.
11. **Limits and next steps.** Small sample, django-heavy, one model, equal budget
    squeezes the author. [One or two next steps.]

Backup slide (for questions): per-repo breakdown and run-to-run variation.
