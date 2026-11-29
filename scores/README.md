# Last-ship baseline

`last_release.json` is written by `scripts/aura_score.py --write-baseline` after a
gate that passes (including the first deploy).

The file is not committed on purpose until a real pipeline run produces it.
The Jenkins "aura. score" stage archives the JSON as a build artifact and,
on a successful deploy, copies it to this path on the controller (and can
commit it back if you choose to).

If the file is missing, the gate treats the build as a **first deploy**: it
passes and becomes the baseline. See `docs/SCORECARD.md`.
