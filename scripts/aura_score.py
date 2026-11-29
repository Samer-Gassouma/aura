#!/usr/bin/env python3
"""CLI for the aura. gate.

Exit codes:
  0  gate passed (including first deploy and override)
  2  gate failed — aura this build is worse than last ship
  1  usage / input error
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running from a checkout without installing a package.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scorecard.compute import (  # noqa: E402
    ScoreInputs,
    ScoreResult,
    compute_score,
    decide_gate,
    load_baseline,
    load_config,
    parse_coverage,
    parse_image_size,
    parse_junit,
    parse_trivy,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compute the aura. score and apply the gate.")
    p.add_argument("--config", default="aura.config.yml")
    p.add_argument("--junit", help="JUnit XML from pytest")
    p.add_argument("--coverage", help="coverage.xml from pytest-cov")
    p.add_argument("--image-size", help="File with image size in bytes (docker inspect)")
    p.add_argument("--image-size-bytes", type=int, default=None)
    p.add_argument("--trivy", help="Trivy JSON report (optional)")
    p.add_argument("--baseline", default="scores/last_release.json")
    p.add_argument("--out", default="reports/aura_score.json")
    p.add_argument("--write-baseline", action="store_true",
                    help="Write this score to --baseline when the gate passes")
    p.add_argument("--override", action="store_true",
                    help="Ship even if the score is worse (also reads AURA_OVERRIDE)")
    p.add_argument("--tests-total", type=int, default=None, help="Override junit total (tests/fixtures)")
    p.add_argument("--tests-passed", type=int, default=None)
    p.add_argument("--coverage-pct", type=float, default=None)
    args = p.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except Exception as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    try:
        if args.tests_total is not None and args.tests_passed is not None:
            total, passed = args.tests_total, args.tests_passed
        elif args.junit:
            total, passed = parse_junit(args.junit)
        else:
            print("Provide --junit or --tests-total/--tests-passed.", file=sys.stderr)
            return 1

        if args.coverage_pct is not None:
            coverage = args.coverage_pct
        elif args.coverage:
            coverage = parse_coverage(args.coverage)
        else:
            print("Provide --coverage or --coverage-pct.", file=sys.stderr)
            return 1

        if args.image_size_bytes is not None:
            size = args.image_size_bytes
        elif args.image_size and Path(args.image_size).exists():
            size = parse_image_size(args.image_size)
        else:
            size = None

        vulns = parse_trivy(args.trivy)
    except Exception as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 1

    inputs = ScoreInputs(
        tests_total=total,
        tests_passed=passed,
        coverage=coverage,
        image_size_bytes=size,
        vulns=vulns,
    )
    score, parts = compute_score(inputs, cfg)
    baseline = load_baseline(args.baseline)
    import os
    override = args.override or os.environ.get("AURA_OVERRIDE", "") in {"1", "true", "yes"}
    gate, prev, delta, reasons = decide_gate(score, baseline, override, cfg, inputs)

    result = ScoreResult(
        score=score,
        parts=parts,
        inputs={
            "tests_total": total,
            "tests_passed": passed,
            "coverage": coverage,
            "image_size_bytes": size,
            "vulns": vulns,
        },
        weights=cfg["weights"],
        gate=gate,
        compared_to=prev,
        delta=delta,
        reasons=reasons,
    )
    payload = result.to_dict()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")

    print(f"aura. score  {score}")
    print(f"  tests      {parts['tests']}   ({passed}/{total})")
    print(f"  coverage   {parts['coverage']}")
    print(f"  image      {parts['image_size']}" + ("" if size is None else f"   ({size} bytes)"))
    print(f"  vulns      {parts['vulns']}   {vulns}")
    print(f"  gate       {gate}" + ("" if prev is None else f"   last ship {prev}  delta {delta:+.2f}"))
    for r in reasons:
        print(f"  · {r}")
    print(f"  wrote      {out}")

    if gate in {"pass", "first_deploy", "override"} and args.write_baseline:
        bpath = Path(args.baseline)
        bpath.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "score": score,
            "parts": parts,
            "inputs": payload["inputs"],
            "gate": gate,
        }
        bpath.write_text(json.dumps(record, indent=2) + "\n")
        print(f"  baseline   {bpath}")

    return 2 if gate == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
