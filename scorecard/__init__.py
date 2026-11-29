"""Compute the aura. score from pipeline signals."""

from scorecard.compute import (  # noqa: F401
    ScoreInputs,
    ScoreResult,
    compute_score,
    decide_gate,
    load_config,
    parse_image_size,
    parse_junit,
    parse_coverage,
    parse_trivy,
)
