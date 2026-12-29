# Fed2RC PBSS pilot report (2026-12-28)

Preregistered cap 1,200 CPU-s. Lab nice-10, 3 workers, thesis PID 34131
alive/untouched, Waqas untouched. Manuscript unchanged, nothing submitted/sent.

## Result: FAIL (preregistered gates) + cap-stopped incomplete panel
- 1,183.0/1,200 CPU-s (incl. smoke 28.55), 40/49 tasks: synthetic + 39/48
  splits attempted, 0 partition failures. Missing: Earthquakes seed31
  shifted + all 8 WormsTwoClass cells. Per-task ~29 CPU-s underestimated.
- Exactness PASS: max W diff 9.9e-14, label tamper detected, roots 390/390.
- Material tamper detection 424/468 = 90.6% FAIL (gate >=99%).
  pair_gram_perm/scale/gaussian/moment_mimicry 78/78 each;
  labelflip_stats 56/78, class_targeted_stats 56/78.
  adaptive_tol (boundary, not gated) 0/78, damage 0.00pp.
- False rejection 0/390 PASS. Honest cost +0.031pp, severe -0.126pp,
  minority +0.919pp PASS. Shifted honest PBSS rejection 0/9 vs C0 9/9 PASS.
- Seed30 (20 tasks) material 218/240=90.8%; seed31 held-out (19 tasks,
  incomplete) 206/228=90.4%; other gates pass both seeds.
- Pre-commit poisoning boundary (not gated): mal accept 100%,
  PBSS damage 1.156pp vs C0 0.259pp (seed30 2.135 vs 0.179; seed31
  0.125 vs 0.343).

## Forensic on the detection FAIL
All 44 undetected material cases have relative diff exactly 0.0:
submitted statistics identical to committed statistics. labelflip /
class_targeted swap rare<->majority B columns; when rare==majority
(balanced SyntheticControl) or the malicious client has neither column
nonzero, the tamper is an exact no-op. No undetected case changed any
statistic. Conditional on a materially changed submission, detection is
424/424 = 100%; the preregistered denominator result 424/468 FAIL stands
as recorded and is not rewritten.

## Next step
ChatGPT (6) gate consultation sent 2026-12-28 (this run) before any
variant/extension/spend or manuscript claim, per Saqib instruction.
Proposed: fresh seeds/cells, attack construction fixed to always
materially change B, tol unchanged 1e-8, possibly PBSS+C0 combination
for the pre-commit boundary. No tuning on pilot cells.
