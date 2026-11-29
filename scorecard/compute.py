"""Pure scorecard math. The CLI is scripts/aura_score.py."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG = Path("aura.config.yml")


@dataclass
class ScoreInputs:
    tests_total: int
    tests_passed: int
    coverage: float          # 0–100
    image_size_bytes: int | None
    vulns: dict[str, int]    # critical/high/medium/low/unknown


@dataclass
class ScoreResult:
    score: float
    parts: dict[str, float]
    inputs: dict[str, Any]
    weights: dict[str, float]
    gate: str                # pass | fail | first_deploy | override
    compared_to: float | None
    delta: float | None
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    data = yaml.safe_load(Path(path).read_text())
    if not data or "weights" not in data:
        raise ValueError(f"Invalid aura config: {path}")
    weights = data["weights"]
    total = sum(float(weights[k]) for k in ("tests", "coverage", "image_size", "vulns"))
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Weights must sum to 1.0, got {total}")
    return data


def parse_junit(path: str | Path) -> tuple[int, int]:
    """Return (total, passed) from a JUnit XML file."""
    root = ET.parse(path).getroot()
    # pytest may write <testsuite> or <testsuites>
    suites = root.findall("testsuite")
    if root.tag == "testsuite":
        suites = [root]
    total = failed = skipped = 0
    if suites:
        for s in suites:
            total += int(float(s.attrib.get("tests", 0)))
            failed += int(float(s.attrib.get("failures", 0))) + int(float(s.attrib.get("errors", 0)))
            skipped += int(float(s.attrib.get("skipped", 0)))
    else:
        total = int(float(root.attrib.get("tests", 0)))
        failed = int(float(root.attrib.get("failures", 0))) + int(float(root.attrib.get("errors", 0)))
        skipped = int(float(root.attrib.get("skipped", 0)))
    # Skipped tests are not failures, but they also are not "passed".
    passed = max(0, total - failed - skipped)
    return total, passed


def parse_coverage(path: str | Path) -> float:
    """Line-rate from a coverage.py XML report, as a 0–100 percentage."""
    root = ET.parse(path).getroot()
    rate = root.attrib.get("line-rate")
    if rate is None:
        raise ValueError(f"No line-rate in {path}")
    return round(float(rate) * 100.0, 2)


def parse_image_size(path: str | Path | None, raw: str | None = None) -> int | None:
    """Accept a file or string containing a byte count, or '<n>MB'."""
    if raw is None and path is not None:
        raw = Path(path).read_text().strip()
    if not raw:
        return None
    text = raw.strip().split()[0].upper().replace(",", "")
    if text.endswith("MB"):
        return int(float(text[:-2]) * 1024 * 1024)
    if text.endswith("MIB"):
        return int(float(text[:-3]) * 1024 * 1024)
    if text.endswith("KB"):
        return int(float(text[:-2]) * 1024)
    if text.endswith("B") and not text[-2].isalpha():
        text = text[:-1]
    return int(float(text))


def parse_trivy(path: str | Path | None) -> dict[str, int]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0}
    if path is None or not Path(path).exists():
        return counts
    data = json.loads(Path(path).read_text() or "{}")
    results = data.get("Results") or []
    for result in results:
        for vuln in result.get("Vulnerabilities") or []:
            sev = str(vuln.get("Severity") or "unknown").lower()
            if sev not in counts:
                sev = "unknown"
            counts[sev] += 1
    return counts


def _tests_score(total: int, passed: int) -> float:
    if total <= 0:
        return 0.0
    return 100.0 * passed / total


def _size_score(size_bytes: int | None, cfg: dict) -> float:
    if size_bytes is None:
        # No image yet (e.g. unit-testing the scorer). Neutral 100 so the
        # other signals can be reasoned about in isolation.
        return 100.0
    target = float(cfg["image"]["target_mb"]) * 1024 * 1024
    grace = float(cfg["image"]["grace_mb"]) * 1024 * 1024
    if size_bytes <= target:
        return 100.0
    if size_bytes >= target + grace:
        return 0.0
    return 100.0 * (1.0 - (size_bytes - target) / grace)


def _vuln_score(vulns: dict[str, int], cfg: dict) -> float:
    penalties = cfg["vulns"]["penalty"]
    score = 100.0
    for sev, n in vulns.items():
        score -= n * float(penalties.get(sev, 0))
    return max(0.0, score)


def compute_score(inputs: ScoreInputs, cfg: dict) -> tuple[float, dict[str, float]]:
    parts = {
        "tests": _tests_score(inputs.tests_total, inputs.tests_passed),
        "coverage": float(inputs.coverage),
        "image_size": _size_score(inputs.image_size_bytes, cfg),
        "vulns": _vuln_score(inputs.vulns, cfg),
    }
    weights = cfg["weights"]
    score = sum(parts[k] * float(weights[k]) for k in parts)
    return round(score, 2), {k: round(v, 2) for k, v in parts.items()}


def decide_gate(
    score: float,
    baseline: dict | None,
    override: bool,
    cfg: dict,
    inputs: ScoreInputs,
) -> tuple[str, float | None, float | None, list[str]]:
    reasons: list[str] = []
    if cfg.get("vulns", {}).get("fail_on_critical") and inputs.vulns.get("critical", 0) > 0:
        reasons.append("fail_on_critical is set and Trivy reported a critical CVE.")
        if not override:
            prev = baseline["score"] if baseline else None
            delta = None if prev is None else round(score - prev, 2)
            return "fail", prev, delta, reasons

    if baseline is None:
        reasons.append("No baseline (first deploy). Score becomes the last ship.")
        return "first_deploy", None, None, reasons

    prev = float(baseline["score"])
    delta = round(score - prev, 2)
    if override:
        reasons.append("AURA_OVERRIDE is set. Gate skipped, score still recorded.")
        return "override", prev, delta, reasons
    if score < prev:
        reasons.append(f"Aura this build ({score}) is worse than last ship ({prev}).")
        return "fail", prev, delta, reasons
    reasons.append("Aura holds or improved versus last ship.")
    return "pass", prev, delta, reasons


def load_baseline(path: str | Path | None) -> dict | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    data = json.loads(p.read_text() or "null")
    if not data or "score" not in data:
        return None
    return data
