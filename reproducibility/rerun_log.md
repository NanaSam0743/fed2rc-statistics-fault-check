# Clean rerun log (2026-12-28)

Preregistered in README.md before execution: provenance synthetic study,
copy only `provenance.py` to a clean temp dir, exact equality on every
result field except `cpu_s` (must be <= 100), budget < 300 CPU-s.

- Temp dir: `/tmp/fed2rc_rerun.LrjmMg` (ephemeral; this log is the record)
- Copied file sha256: `24be726e04d3dd469e486210eb2ff88aa1af8402370d86f093aef4ef9f30afea`
  (matches manifest hash for `pbss_provenance_20261228/provenance.py`)
- Command: `a local venv (recreate from requirements.txt)/bin/python provenance.py` (Python 3.12.3, numpy 1.26.4)
- Exit 0, wall 4.2 s, user 4.7 s.
- Comparison vs frozen `pbss_provenance_20261228/provenance_result.json`:
  **exact match on all non-timing fields** (panels, seeds, honest 1000/1000,
  honest_by_dist, all 7 detection families 200/200, precommit 200/200, gates,
  verdict PASS). Only difference: `cpu_s` 5.73 (rerun) vs 3.40 (reference),
  both under the 100 CPU-s cap.
- Verdict: **PASS** under the preregistered tolerance.
