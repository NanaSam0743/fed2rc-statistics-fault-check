# Fed2RC PBSS pilot-2 report (2026-12-28)

**Verdict: PASS all preregistered gates.** Nothing submitted/uploaded/sent.
Manuscript unchanged (no claim until parent/Saqib decision).

## Execution
Fresh datasets TwoPatterns, StarLightCurves, EthanolLevel,
ChlorineConcentration, MixedShapesRegularTrain, SwedishLeaf; seeds 40/41;
iid/beta0.5/beta0.1/shifted. 49/49 tasks, 48/48 splits attempted, 0 partition
failures. Committed 1,456.0 CPU-s tasks + ~29.5 smoke (incl. 2 failed
small-dataset feasibility smokes) = ~1,485.5/3,000 cap. Lab 3 workers
nice-10, atomic flock reservation 60/task. Thesis PID 34131 alive 100% CPU
before/during/after, untouched; Waqas untouched.

## Gates (pooled 48; seed41 held-out same pattern)
- Exactness synthetic PASS (max W diff ~1e-13, honest 20/20, roots 20/20,
  label tamper 2/2).
- Realised material tamper detection PASS 500/500 = 100% (gate >=99%).
  Denominator pre-registered rel_diff>TOL; 76 no-op cells excluded
  (labelflip 38, class_targeted 38 of 96 each; realised 58/58 each).
  Seed40 250/250, seed41 250/250.
- Honest false rejection PASS 0/480. Hashes PASS 480/480.
- Honest cost PBSS-C0 PASS +0.58pp overall (81.48 vs 80.90), severe
  +0.58pp, minority +0.85pp.
- Shifted honest rejection PASS PBSS 0% vs C0 100% (n=12).
- Adaptive within-tolerance boundary: 96/96 no-op by construction,
  damage 0.00pp.
- Residual attack damage PBSS 1.85pp vs C0 1.54pp on fully-detected
  attacks (loss of rejected clients' honest data, oracle-type cost);
  labelflip/class-targeted PBSS 0.77 vs C0 0.73pp.
- Pre-commit poisoning boundary (not gated): accept 100%, PBSS damage
  1.89pp vs C0 2.26pp. PBSS does not detect pre-commit poisoning.

## Interpretation
With server-assigned committed manifests + audit recompute, post-assignment
statistic tampering is detected exactly (500/500 realised) with zero
honest/minority/shifted cost. Boundary remains: pre-commit data/label
poisoning and self-commit are not solved; verification needs audit access
to committed records.
