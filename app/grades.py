"""ECTS-weighted average for Horizon-style 0–20 grades.

Rules are documented in the API and in tests. They are a simple, explicit
model of a course average — not an official Horizon transcript algorithm.
"""

from __future__ import annotations

from dataclasses import dataclass

PASS_MARK = 10.0
MAX_GRADE = 20.0
MIN_GRADE = 0.0


class GradeError(ValueError):
    """Input that cannot be turned into an average."""


@dataclass(frozen=True)
class Module:
    name: str
    grade: float
    credits: float


def mention(average: float) -> str:
    """French university mention for a 0–20 average."""
    if average < PASS_MARK:
        return "ajourné"
    if average < 12:
        return "passable"
    if average < 14:
        return "assez bien"
    if average < 16:
        return "bien"
    return "très bien"


def validate_module(mod: Module) -> None:
    if not mod.name or not str(mod.name).strip():
        raise GradeError("Each module needs a name.")
    if mod.credits <= 0:
        raise GradeError(f"Credits must be > 0 for {mod.name!r}.")
    if mod.grade < MIN_GRADE or mod.grade > MAX_GRADE:
        raise GradeError(
            f"Grade for {mod.name!r} must be between {MIN_GRADE} and {MAX_GRADE}."
        )


def weighted_average(modules: list[Module]) -> dict:
    """Return average, total credits, pass flag and mention.

    average = sum(grade * credits) / sum(credits)
    A semester passes when the weighted average is >= 10.
    """
    if not modules:
        raise GradeError("Provide at least one module.")
    for m in modules:
        validate_module(m)
    total_credits = sum(m.credits for m in modules)
    points = sum(m.grade * m.credits for m in modules)
    average = points / total_credits
    # One decimal on the 0–20 scale, standard half-up via round()
    average = round(average + 1e-12, 2)
    return {
        "average": average,
        "credits": total_credits,
        "passed": average >= PASS_MARK,
        "mention": mention(average),
        "modules": len(modules),
    }
