# Imputation removal-solve test — report (2026-12-30)

Preregistered in PREREGISTRATION.md before execution. Fresh seeds
200-202, 8 binary + 4 many-class (Adiac, FiftyWords, SwedishLeaf,
InlineSkate) UCR datasets, N=10, 20% full label flip, IID / beta=0.5 /
beta=0.1, attack + honest-control conditions.
**182/216 cells run; 17 partition failures, all severe beta=0.1**
(recorded, not replaced; severe binary dataset-mean covers 3 of 8
datasets, many-class 4 of 4). CPU **185.8/4,000 CPU-s** across 4
shards, local only. No manuscript edit, nothing submitted/sent/pushed.
Synthetic statistics were feasible as constructed (max numerical
feasibility violation 2e-11); alpha mean 0.25, alpha=0 in 68% of
synthetic clients, so imputation usually coincided with prototype.

## Accuracy, dataset-mean % (attack condition, pooled 12 datasets)

| Regime | Metric | Clean | Hard removal | Imputation | Prototype | Imputation+prior |
|---|---|---|---|---|---|---|
| IID | overall | 85.12 | 83.94 | 83.97 | 83.92 | 81.29 |
| IID | removed-client | 85.46 | 84.30 | 84.33 | 84.29 | 82.03 |
| beta=0.5 | overall | 85.04 | 83.76 | 82.62 | 82.72 | 65.17 |
| beta=0.5 | removed-client | 85.20 | 82.45 | 82.20 | 82.31 | 73.64 |
| beta=0.1 | overall | 79.74 | 77.58 | 71.81 | 71.78 | 40.13 |
| beta=0.1 | removed-client | 80.46 | 70.95 | 68.99 | 68.95 | 62.05 |

Severe pooled covers 7 datasets (3 binary partitionable + 4 many-class).
Hard-removal loss was material here, unlike the earlier binary panel:
severe removed-client 70.95 vs clean 80.46 (-9.51).

## Panel split, severe attack (removed-client / overall)
- Binary (3 ds): clean 90.30/90.04, hard 87.49/89.34,
  imputation **88.23/89.73** (+0.75 removed, +0.40 overall vs hard).
- Many-class (4 ds): clean 73.08/72.02, hard 58.55/68.77,
  imputation 54.57/58.37 (-3.98 removed, -10.39 overall vs hard).
  Per dataset severe overall, imputation vs hard: Adiac 53.96 vs
  73.15, FiftyWords 51.36 vs 74.87, SwedishLeaf 92.96 vs 91.84,
  InlineSkate 35.21 vs 35.21. On Adiac/FiftyWords the synthetic
  statistics (alpha mostly 0, rank-deficient prototype Gram built from
  honest class means estimated from few honest rows per class) badly
  distort the ridge geometry.

## Gates (assistant-owned, preregistered): FAIL, no candidate passes
- Imputation: severe removed -1.95 vs hard (gate +2.0), severe overall
  -5.77 (gate >= -0.5), honest cost pooled -3.83 (gate within 0.5).
- Prototype: severe removed -2.00, severe overall -5.81, honest cost
  -3.83. Fail.
- Imputation+prior: severe removed -8.90, severe overall -37.45,
  honest cost -21.11. The full-strength log-prior adjustment is
  catastrophic on many-class cells (rare-class log ratios dominate
  column-normalised scores). Fail.

## Verdict
Removal loss is **not solved** by class-mean imputation on this panel.
Direction is positive only on the binary severe cells (+0.75
removed-client, small n=3 datasets); on many-class severe cells, where
the loss is material, imputation makes accuracy substantially worse.
Paper-writable: **no** as a solve claim; at most an appendix
negative/design note. No significance claim.
