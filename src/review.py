"""Review step for the three COMP 590H final-project conditions.

Copy of 590_agents/src/agents590/webp_leonscottkennedy/review.py, which the agent imports.
Edit that file and copy it here, so the two stay identical.

REVIEW_MODE (env var, set in each job config):
  none     -> A: submit the author's diff as is
  self     -> B: the author rereads its own diff in the same conversation, then may revise
  reviewer -> C: a separate reviewer with a fresh context checks the diff, the author revises,
              at most 2 rounds

TOKEN_CAP (env var): one total budget per task for author plus reviewer, the same in all
three conditions. Whatever the reviewer spends comes out of what the author can spend.

The agent's run() calls review_and_revise() after the author's loop finishes, with:
  get_diff()                        -> the current git diff in context.cwd
  ask_author(prompt) -> (text, tokens)   continue the author's own conversation
  ask_reviewer(prompt) -> (text, tokens) a NEW conversation (fresh context) that cannot
                                         change the author's files
Both ask_* callables spend their tokens into the shared Budget as they go, so the cap holds
mid-call; the tokens they return are only logged.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

MAX_ROUNDS = 2
MODES = ("none", "self", "reviewer")

REVIEW_FORMAT = (
    "Reply with one line per real problem, each starting 'DEFECT:' and naming the file and "
    "what is wrong (for example a changed signature not updated at a call site, a missed "
    "test, a broken import). If you find nothing wrong, reply exactly 'NO DEFECT FOUND'. "
    "Do not list style nits."
)

SELF_REVIEW_PROMPT = (
    "Before submitting, review your own diff below against the issue. Look for cross-file "
    "problems: callers or tests that the change should have touched but didn't.\n\n"
    + REVIEW_FORMAT
    + "\n\nDiff:\n{diff}"
)

REVIEWER_PROMPT = (
    "You are reviewing another engineer's patch. You have not seen their work before. "
    "Read the issue and the diff, open any files you need, and run the tests if useful. "
    "You cannot edit files.\n\n" + REVIEW_FORMAT + "\n\nIssue:\n{issue}\n\nDiff:\n{diff}"
)

REVISE_PROMPT = (
    "A review of your patch found these problems:\n{defects}\n\n"
    "Fix the ones that are real, then stop. If one is wrong, say why in one line and leave it."
)


@dataclass
class Budget:
    cap: int
    used: dict[str, int] = field(default_factory=lambda: {"author": 0, "reviewer": 0})

    @classmethod
    def from_env(cls) -> Budget:
        return cls(int(os.environ.get("TOKEN_CAP", "0")) or 10**12)

    def spend(self, role: str, tokens: int) -> None:
        self.used[role] = self.used.get(role, 0) + tokens

    @property
    def total(self) -> int:
        return sum(self.used.values())

    @property
    def remaining(self) -> int:
        return self.cap - self.total


def review_mode() -> str:
    mode = os.environ.get("REVIEW_MODE", "none").strip() or "none"
    if mode not in MODES:
        raise ValueError(f"REVIEW_MODE must be one of {', '.join(MODES)}; got {mode!r}.")
    return mode


def parse_review(text: str) -> list[str]:
    if text.strip().upper().startswith("NO DEFECT FOUND"):
        return []
    return [
        line.split(":", 1)[1].strip()
        for line in text.splitlines()
        if line.strip().upper().startswith("DEFECT:")
    ]


def _log(record: dict[str, object]) -> None:
    # Set by the course Harbor adapter; outside Harbor, log nothing rather than write
    # review_log.jsonl into the repository the agent is changing.
    d = os.environ.get("AGENTS590_LOG_DIR")
    if not d:
        return
    with open(os.path.join(d, "review_log.jsonl"), "a") as f:
        f.write(json.dumps(record) + "\n")


async def review_and_revise(
    issue: str,
    budget: Budget,
    get_diff: Callable[[], Awaitable[str]],
    ask_author: Callable[[str], Awaitable[tuple[str, int]]],
    ask_reviewer: Callable[[str], Awaitable[tuple[str, int]]],
    min_tokens_for_round: int = 20_000,
) -> None:
    mode = review_mode()
    pre_review_diff = await get_diff()
    _log({"event": "pre_review", "mode": mode, "diff": pre_review_diff, "used": dict(budget.used)})
    if mode == "none":
        return
    rounds = 1 if mode == "self" else MAX_ROUNDS
    for r in range(1, rounds + 1):
        if budget.remaining < min_tokens_for_round:
            _log(
                {
                    "event": "skipped_round",
                    "round": r,
                    "reason": "budget",
                    "used": dict(budget.used),
                }
            )
            break
        t0 = time.time()
        diff = await get_diff()
        if mode == "self":
            text, tok = await ask_author(SELF_REVIEW_PROMPT.format(diff=diff))
        else:
            text, tok = await ask_reviewer(REVIEWER_PROMPT.format(issue=issue, diff=diff))
        defects = parse_review(text)
        _log(
            {
                "event": "review",
                "mode": mode,
                "round": r,
                "defects": defects,
                "review_tokens": tok,
                "secs": round(time.time() - t0, 1),
                "used": dict(budget.used),
            }
        )
        if not defects:
            break
        text, tok = await ask_author(
            REVISE_PROMPT.format(defects="\n".join(f"- {d}" for d in defects))
        )
        _log({"event": "revise", "round": r, "revise_tokens": tok, "used": dict(budget.used)})
    _log({"event": "final", "mode": mode, "diff": await get_diff(), "used": dict(budget.used)})
