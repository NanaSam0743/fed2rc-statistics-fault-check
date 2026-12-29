# Fed2RC PBSS pilot-2 preregistration (2026-12-28, Saqib: try until pass, cap 3,000 CPU-s)

Separate exploratory study; manuscript unchanged until pass. No submission/upload/send.
Previous PBSS pilot FAIL as written (90.6%, all misses rel=0 no-op tampers,
realised 424/424, incomplete 39/48 cap-stopped). This rerun uses FRESH
datasets/seeds/splits and fixes the denominator definition BEFORE execution.

## Design (unchanged PBSS)
Server-assigned salted Merkle record manifests committed before statistics;
verify root exact, counts exact, rel Frobenius diff of A and B vs
Stats(assigned) <= 1e-8 (TOL). Accept weight 1, reject weight 0.
Boundary: audit recompute needs committed records; pre-commit poisoning
verifies (measured, not gated); self-commit gives no protection.

## Realised material tamper denominator (pre-registered fix)
A malicious-client attack cell counts in the detection denominator ONLY if
the tamper actually changed the submitted statistics materially:
rel_diff(submitted, committed Stats) > TOL (1e-8), where rel_diff is the
same max relative Frobenius difference used by verify(). Cells with
rel_diff <= TOL are no-op/within-tolerance tampers: reported separately
(count + damage), excluded from denominator. Detection = rejected /
realised-material cells. This definition is frozen before any pilot-2 run.

## Frozen cells
Datasets (fresh vs pilot-1, train>=467 so 10-client min-5 partitions are
feasible; initial small-dataset smoke attempts Coffee/CBF partition-failed
in feasibility smoke only, ~2 CPU-s, no pilot cell run, datasets replaced
before execution): TwoPatterns, StarLightCurves, EthanolLevel,
ChlorineConcentration, MixedShapesRegularTrain, SwedishLeaf. Seeds 40 (primary) and 41 (held-out, same gates
reported separately). Distributions iid, beta=0.5, beta=0.1 severe,
shifted (beta=0.5 + honest minority assigned features +0.25 clipped [0,1]
BEFORE commitment). N=10, 2 malicious, K=924, lambda=1, authenticated
counts. 48 split tasks + 1 synthetic. ALL splits must complete (partition
failures recorded, not replaced; a partition failure is not a pass cell and
is reported; completeness gate = 49/49 tasks executed).
Smoke counts toward cap. Hard cap 3,000 CPU-s incl smoke, atomic flock
reservation 60 CPU-s/task, lab 3 workers nice-10, thesis PID 34131 +
MemAvailable>=4GiB guard per claim, Waqas untouched.

## Arms / attacks
C0 existing full defence; PBSS_server; oracle diagnostic.
Material attacks: pair_gram_perm, scale, gaussian, labelflip_stats,
class_targeted_stats, moment_mimicry_stats. Boundary: adaptive_tol
(within-tolerance 5e-9, damage measured, detection not gated) and
pre-commit poisoning (labels rare->majority before commitment, accept rate
+ damage reported, not gated).

## Gates (pooled; seed41 held-out reported separately)
Exactness 100% synthetic; realised material tamper detection >=99%;
honest false rejection <=1%; honest cost PBSS-C0 >=-0.5pp overall,
>=-1.0pp severe, minority-class >=-0.5pp; shifted honest PBSS rejection
rate low (=0 and <=C0); hashes exact all honest; completeness 49/49;
total <=3,000 CPU-s. Fail-fast synthetic exactness. No tuning on pilot-2
cells. Weakness/fail reported exact; no manuscript claim until pass.
