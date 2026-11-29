"""Unit tests for the ECTS-weighted average."""

import pytest

from app.grades import GradeError, Module, mention, weighted_average


def test_simple_average():
    result = weighted_average([
        Module("CI/CD", 16, 5),
        Module("Databases", 12, 5),
    ])
    assert result["average"] == 14.0
    assert result["credits"] == 10
    assert result["passed"] is True
    assert result["mention"] == "bien"


def test_weights_credits():
    result = weighted_average([
        Module("Project", 18, 8),
        Module("Seminar", 8, 2),
    ])
    # (18*8 + 8*2) / 10 = 16.0
    assert result["average"] == 16.0
    assert result["mention"] == "très bien"


def test_failing_average():
    result = weighted_average([
        Module("Maths", 8, 6),
        Module("Law", 9, 4),
    ])
    assert result["average"] == 8.4
    assert result["passed"] is False
    assert result["mention"] == "ajourné"


@pytest.mark.parametrize(
    "avg, expected",
    [
        (9.99, "ajourné"),
        (10.0, "passable"),
        (11.99, "passable"),
        (12.0, "assez bien"),
        (14.0, "bien"),
        (16.0, "très bien"),
        (20.0, "très bien"),
    ],
)
def test_mentions(avg, expected):
    assert mention(avg) == expected


def test_rejects_empty():
    with pytest.raises(GradeError, match="at least one"):
        weighted_average([])


def test_rejects_out_of_range_grade():
    with pytest.raises(GradeError, match="between"):
        weighted_average([Module("X", 21, 5)])


def test_rejects_zero_credits():
    with pytest.raises(GradeError, match="Credits"):
        weighted_average([Module("X", 12, 0)])
