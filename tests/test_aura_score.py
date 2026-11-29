"""Tests for the aura. scorer and gate."""

import json
from pathlib import Path

import pytest

from scorecard.compute import (
    ScoreInputs,
    compute_score,
    decide_gate,
    load_config,
    parse_coverage,
    parse_image_size,
    parse_junit,
    parse_trivy,
)
from scripts.aura_score import main

FIX = Path(__file__).parent / "fixtures"
CFG = Path("aura.config.yml")


@pytest.fixture
def cfg():
    return load_config(CFG)


def test_weights_sum_to_one(cfg):
    assert abs(sum(cfg["weights"].values()) - 1.0) < 1e-9


def test_parse_junit_and_coverage():
    total, passed = parse_junit(FIX / "junit-ok.xml")
    assert total == 10
    assert passed == 9
    total, passed = parse_junit(FIX / "junit-fail.xml")
    assert total == 10
    assert passed == 8
    assert parse_coverage(FIX / "coverage-90.xml") == 90.0


def test_parse_image_size(tmp_path):
    f = tmp_path / "size.txt"
    f.write_text("188743680\n")  # 180 MiB
    assert parse_image_size(f) == 188743680
    assert parse_image_size(None, raw="200MB") == 200 * 1024 * 1024


def test_parse_trivy():
    clean = parse_trivy(FIX / "trivy-clean.json")
    assert clean["critical"] == 0
    dirty = parse_trivy(FIX / "trivy-critical.json")
    assert dirty["critical"] == 1
    assert dirty["high"] == 1


def test_perfect_signals_score_100(cfg):
    inputs = ScoreInputs(
        tests_total=10,
        tests_passed=10,
        coverage=100.0,
        image_size_bytes=100 * 1024 * 1024,
        vulns={"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0},
    )
    score, parts = compute_score(inputs, cfg)
    assert parts["tests"] == 100
    assert parts["coverage"] == 100
    assert parts["image_size"] == 100
    assert parts["vulns"] == 100
    assert score == 100


def test_known_weighted_score(cfg):
    # tests 90, coverage 80, image at target (100), one high vuln (85)
    # 0.35*90 + 0.25*80 + 0.20*100 + 0.20*85 = 31.5+20+20+17 = 88.5
    inputs = ScoreInputs(
        tests_total=10,
        tests_passed=9,
        coverage=80.0,
        image_size_bytes=180 * 1024 * 1024,
        vulns={"critical": 0, "high": 1, "medium": 0, "low": 0, "unknown": 0},
    )
    score, parts = compute_score(inputs, cfg)
    assert parts["tests"] == 90
    assert parts["image_size"] == 100
    assert parts["vulns"] == 85
    assert score == 88.5


def test_image_size_decays_across_grace(cfg):
    # target 180, grace 80 → 220 MB is halfway → 50
    mid = int((180 + 40) * 1024 * 1024)
    inputs = ScoreInputs(10, 10, 100.0, mid, {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0})
    _, parts = compute_score(inputs, cfg)
    assert parts["image_size"] == 50.0


def test_first_deploy_passes(cfg):
    inputs = ScoreInputs(10, 10, 90.0, 100 * 1024 * 1024, {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0})
    score, _ = compute_score(inputs, cfg)
    gate, prev, delta, reasons = decide_gate(score, None, False, cfg, inputs)
    assert gate == "first_deploy"
    assert prev is None and delta is None
    assert any("first deploy" in r.lower() or "No baseline" in r for r in reasons)


def test_worse_score_fails(cfg):
    inputs = ScoreInputs(10, 8, 70.0, 200 * 1024 * 1024, {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0})
    score, _ = compute_score(inputs, cfg)
    gate, prev, delta, _ = decide_gate(score, {"score": 90.0}, False, cfg, inputs)
    assert gate == "fail"
    assert prev == 90.0
    assert delta < 0


def test_equal_or_better_passes(cfg):
    inputs = ScoreInputs(10, 10, 100.0, 100 * 1024 * 1024, {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0})
    score, _ = compute_score(inputs, cfg)
    gate, _, delta, _ = decide_gate(score, {"score": 90.0}, False, cfg, inputs)
    assert gate == "pass"
    assert delta > 0
    gate2, _, delta2, _ = decide_gate(90.0, {"score": 90.0}, False, cfg, inputs)
    assert gate2 == "pass"
    assert delta2 == 0


def test_override_ships_a_worse_score(cfg):
    inputs = ScoreInputs(10, 5, 50.0, 250 * 1024 * 1024, {"critical": 1, "high": 0, "medium": 0, "low": 0, "unknown": 0})
    score, _ = compute_score(inputs, cfg)
    gate, _, _, reasons = decide_gate(score, {"score": 90.0}, True, cfg, inputs)
    assert gate == "override"
    assert any("OVERRIDE" in r for r in reasons)


def test_cli_first_deploy(tmp_path, monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    out = tmp_path / "score.json"
    baseline = tmp_path / "last.json"
    rc = main([
        "--junit", str(FIX / "junit-ok.xml"),
        "--coverage", str(FIX / "coverage-90.xml"),
        "--image-size-bytes", str(150 * 1024 * 1024),
        "--trivy", str(FIX / "trivy-clean.json"),
        "--baseline", str(baseline),
        "--out", str(out),
        "--write-baseline",
    ])
    assert rc == 0
    data = json.loads(out.read_text())
    assert data["gate"] == "first_deploy"
    assert baseline.exists()
    # Second run with a worse coverage should fail the gate
    rc2 = main([
        "--junit", str(FIX / "junit-fail.xml"),
        "--coverage-pct", "40",
        "--image-size-bytes", str(250 * 1024 * 1024),
        "--trivy", str(FIX / "trivy-critical.json"),
        "--baseline", str(baseline),
        "--out", str(tmp_path / "score2.json"),
    ])
    assert rc2 == 2
