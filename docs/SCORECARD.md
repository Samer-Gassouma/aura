# Scorecard — how the aura is computed

The formula and the weights in `aura.config.yml` are a **planning
assumption** (est.). They are here so the gate is explicit and testable,
not because they were fitted on a production history.

## Signals

| Signal | Source | Part-score (0–100) |
|--------|--------|--------------------|
| Tests | JUnit XML (`reports/junit.xml`) | `100 × passed / total`. Skips are neither a pass nor a fail. |
| Coverage | coverage.py XML (`coverage.xml`) | Line coverage percentage. |
| Image size | `docker image inspect --format '{{.Size}}'` | 100 at or under `image.target_mb` (180). Linear decay to 0 at target + `grace_mb` (80). |
| Vulns | Trivy JSON | Start at 100; subtract `critical×40 + high×15 + medium×5 + low×1`. Floor 0. |

A missing or crashed Trivy run must not be scored as zero findings (that would give a perfect 100 and become an unfair last-ship). The Jenkins Trivy stage fails the job if the report is empty or invalid.

## Formula

```
aura = w_tests    × tests_score
     + w_coverage × coverage_score
     + w_size     × size_score
     + w_vulns    × vuln_score
```

Default weights: tests 0.35, coverage 0.25, image size 0.20, vulns 0.20.
They sum to 1. Changing them is a config change, and it should be
reviewed: a weight change can move the score without the product
getting better or worse.

The result is rounded to two decimal places and written to
`reports/aura_score.json`.

## The gate

Compare **aura this build** to **aura of the last ship**
(`scores/last_release.json`).

| Situation | Gate | Baseline updated? |
|-----------|------|-------------------|
| No baseline file (or no `score` field) | `first_deploy` — **pass** | Yes, after a successful pipeline (and health check on `main`) |
| score ≥ last ship | `pass` | Yes, on pipeline success |
| score < last ship | `fail` (exit 2) — deploy does not run | **No** |
| `AURA_OVERRIDE=1` or `--override` | `override` — **pass**, even if worse | Yes, and the record is flagged |
| Health check fails, or `AURA_FREEZE=1` | Pipeline unsuccessful | **No** |

Equal scores pass. Only a drop fails.

## First deploy

The first green run has nothing to compare to. Failing it would mean
the product can never ship. The gate therefore **accepts** the first
score and stores it as the last ship. After that, the floor is real.

## Flaky tests

A flake that fails a test lowers the tests part-score, which can fail
the gate even when the product did not get worse. The rule for this
course is:

1. Do not "average away" flakes inside the scorer. A failed test is a
   failed test.
2. Fix or quarantine the test, then rerun. The baseline does not move
   on a red build.
3. If a flake is blocking a known-good ship, that is what
   `AURA_OVERRIDE` is for — a logged, exceptional decision, not a
   silent retry loop.

## Manual override

Set `AURA_OVERRIDE=1` on the Jenkins build (or pass `--override` to
`scripts/aura_score.py`) to ship a worse score. The JSON record stores
`gate: override` so the exception is visible. Who is allowed to set
that flag on the classroom controller is a professor / operator
decision; this repo does not invent an approval workflow.

## Freeze

A freeze means: **do not promote this build as the last ship**, and do
not keep sending traffic to a broken target if we can avoid it.

- `scripts/healthcheck.sh` fails if `/health` is not `ok` after a
  number of tries, or immediately if `AURA_FREEZE=1`.
- The Jenkins `post { unsuccessful }` block leaves
  `scores/last_release.json` unchanged.
- Rollback of compose is opt-in (`AURA_ROLLBACK=1`) and documented as
  an operator step, not a silent rewrite of production history.

A later hook can set `AURA_FREEZE` from a Prometheus alert. That hook
is not implemented in this first commit.

## Running the scorer locally

```bash
# After pytest has written reports:
python scripts/aura_score.py \
  --junit reports/junit.xml \
  --coverage coverage.xml \
  --image-size-bytes $((150*1024*1024)) \
  --baseline scores/last_release.json \
  --out reports/aura_score.json
```

Without a baseline file this exits 0 (`first_deploy`). Add
`--write-baseline` to store the score. A second, worse run exits 2.
