# Fed2RC PBSS confirmatory preregistration (2026-12-28)

Per ChatGPT (7) gate + Saqib instruction (no permission needed, try until
pass with paper-writable results). Hard cap 3,500 CPU-s including smoke.
No manuscript/submission/send until result. Thesis PID 34131 and Waqas
untouched; lab 3 workers nice-10, atomic flock budget reservation
45 CPU-s/task, guard per claim: thesis pid alive + MemAvailable>=4GiB.

## Design (unchanged PBSS, tol 1e-8)
Server-assigned salted Merkle record manifests committed before statistics;
verify root exact, counts exact, rel Frobenius diff of A and B vs
Stats(assigned) <= 1e-8 (TOL unchanged). Accept weight 1, reject weight 0.
Exact-equivalence caching only: committed Stats/root computed once per
split and reused across arms/attacks (identical arithmetic values);
no threshold/attack/metric change vs pilot-2.
Boundary: audit recompute needs committed records; pre-commit poisoning
verifies (measured, NOT a detection success, not gated); self-commit
gives no protection.

## Frozen cells
8 NEW UCR datasets (not used in PBSS pilot-1 or pilot-2):
CricketX, FaceAll, HandOutlines, LargeKitchenAppliances,
RefrigerationDevices, ScreenType, Strawberry, UWaveGestureLibraryX.
Seeds 50, 51, 52. Distributions iid, beta=0.5, beta=0.1 severe,
shifted (beta=0.5 + honest minority assigned features +0.25 clipped
[0,1] BEFORE commitment). N=10, 2 malicious, K=924, lambda=1,
authenticated counts. 96 split tasks + 1 synthetic = 97 tasks,
interleaved seed/distribution/dataset order. Partition failures recorded,
not replaced; completeness = 97/97 tasks executed, attempted splits
reported. Smoke on Computers seed99 (non-confirmatory cell) counts to cap.

## Arms
C0 existing full defence; PBSS (tol 1e-8); PBSS+C0 secondary
(elementwise product of PBSS accept weight and C0 weight; reported,
not gated); oracle diagnostic.

## Attacks
Material post-assignment: pair_gram_perm, scale, gaussian,
labelflip_stats, class_targeted_stats, moment_mimicry_stats.
Boundary: adaptive_tol (within-tolerance, damage measured, not gated)
and pre-commit poisoning (accept rate + damage reported, not gated,
never counted as detection success).

## Realised material tamper denominator (frozen, as pilot-2)
A malicious attack cell counts in detection denominator ONLY if
rel_diff(submitted, committed Stats) > TOL (1e-8). No-op/within-tolerance
cells reported separately, excluded from denominator.

## Gates (pooled 96 splits; per-seed reported)
- Exactness 100% synthetic; roots 100% honest; honest recompute
  rel diff <= 1e-8 all honest clients.
- Material detection >=99% overall AND no attack family <95%.
- Honest false rejection <=1%.
- Accuracy contrast defined PBSS minus C0 (negative = cost):
  honest overall >= -0.5pp, severe >= -1.0pp, minority-class >= -0.5pp.
- Shifted honest PBSS rejection = 0 (no rejection solely due to shift).
- Completeness 97/97 tasks; total <=3,500 CPU-s incl. smoke.
No tuning tolerance/attacks/gates on confirmatory outcomes. All
outputs/failures preserved. Weakness/fail reported exact.
