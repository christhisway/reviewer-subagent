# Does a reviewer sub-agent help on multi-file fixes?

COMP 590H final project (idea 2). Draft skeleton; nothing here has been run yet.
(The folder is still called j1-repo from an earlier idea; rename it when you make the GitHub repo.)

## Question
On SWE-bench fixes that touch several files, does a separate reviewer with a fresh
context raise the pass rate at the same total token budget, and does it beat the same
agent rereading its own diff?

## Three conditions (same model, same settings, same total token cap)
- A, no review: the current agent, unchanged.
- B, self-review: the same agent rereads its own diff in the same context, then may revise once.
- C, reviewer sub-agent: a separate agent with a fresh context and read-only tools reviews
  the diff, the author revises, at most 2 rounds.

C minus A is the headline. C minus B shows whether a separate role helps beyond a second look.

## Layout
- tasks/dev.txt: 10 dev tasks (build and tune B and C here)
- tasks/held_out.txt: 20 held-out tasks (run once at the end, 3 attempts each)
- jobs/: Harbor job configs for A, B and C on each split
- src/review.py: the review step (none / self / reviewer), shared token budget, logging
- RUNBOOK.md: exact commands to start the runs
- docs/: GitHub Pages writeup skeleton (index.md) and the slide outline

## Task set
30 SWE-bench Verified tasks whose gold patch touches 2 to 6 files, out of the
71 multi-file tasks in Harbor's swebench-verified 1.0 (500 tasks). Tasks rated
">4 hours" were left out. Picked with seed 590, spread across 10 repos
(12 django, 3 each sphinx, sympy, pylint, 2 each xarray, matplotlib, astropy,
1 each pytest, scikit-learn, seaborn). The dev set has one task from each of
the six smaller repos plus 4 django.

## Token cap
TOKEN_CAP is one budget per task for author plus reviewer. Your agent's own loop has to
stop at the cap too (count its tokens into the same Budget), otherwise A gets more
tokens than C and the comparison isn't equal-budget.

## Run count
Dev: 10 tasks x 3 conditions x 1 = 30 trials. Held out: 20 x 3 x 3 = 180 trials.
If time runs short, drop the held-out attempts to 2 and say so in the writeup.
