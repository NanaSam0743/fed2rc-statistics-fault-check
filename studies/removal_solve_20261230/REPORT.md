# Non-IID removal solve test — report (2026-12-30)

Preregistered in PREREGISTRATION.md before execution. Fresh seeds
190-192, 8 binary UCR datasets, N=10, 20% full label flip, IID /
beta=0.5 / beta=0.1, attack + honest-control conditions.
**114/144 cells run; 15 partition failures, all severe beta=0.1**
(recorded, not replaced), so severe dataset-mean covers 6 of 8 datasets.
CPU **93.3/4,000 CPU-s** across 4 shards, local only. No manuscript edit,
nothing submitted/sent/pushed.

## Accuracy, dataset-mean % (attack condition)

| Regime | Metric | Clean | Hard removal | Downweight 0.25 | Class reweight | Verified | Combined |
|---|---|---|---|---|---|---|---|
| IID | overall | 91.46 | 91.04 | 89.74 | 90.94 | 91.04 | 89.76 |
| IID | removed-client | 91.55 | 91.16 | 89.92 | 91.08 | 91.16 | 89.93 |
| beta=0.5 | overall | 91.43 | 91.27 | 88.53 | 90.30 | 91.27 | 88.40 |
| beta=0.5 | removed-client | 91.43 | 90.73 | 87.21 | **91.87** | 90.73 | 89.45 |
| beta=0.1 | overall | 95.27 | 95.04 | 94.18 | 91.67 | 95.04 | 92.68 |
| beta=0.1 | removed-client | 95.54 | 94.57 | 92.73 | **95.20** | 94.57 | 94.77 |

Removed-client test is official test rows class-weighted by the removed
clients' enrolled class distribution (exact construction in
preregistration). Verified equals hard removal in every cell, as
preregistered identity check.

## Losses vs clean, removed-client test (points)
- IID: hard -0.39, downweight -1.63, class reweight -0.48, combined -1.62.
- beta=0.5: hard -0.70, downweight -4.22, class reweight **+0.44**,
  combined -1.98.
- beta=0.1: hard -0.97, downweight -2.80, class reweight -0.34,
  combined -0.77.

Note: hard-removal loss on these fresh binary cells (-0.39/-0.70/-0.97
removed-client) is far smaller than the old Bruno panel numbers
(-4.91/-10.83). Different datasets (8 easy binary, severe only 6
partitionable) and the class-weighted removed-client construction here;
the old loss was not reproduced on this panel, so there was little loss
left to recover. This does not overturn the old panel result.

## Gates (assistant-owned, preregistered): FAIL, no candidate passes
Improvement vs hard removal, removed-client test, attack:
- Downweight floor: severe **-1.84** (gate +3), beta=0.5 **-3.52**
  (gate +1.5). Retaining flipped statistics at 0.25 poisons more than
  the retained data helps. Honest cost pooled -0.05 (pass, alone).
- Class reweight: severe **+0.63** (gate +3), beta=0.5 **+1.14**
  (gate +1.5). Direction right on removed-client distribution, but
  overall accuracy pays: severe overall 91.67 vs hard 95.04, honest
  cost pooled **-1.75** (gate within 0.5). Fail.
- Combined: severe +0.20, beta=0.5 -1.28, honest cost -0.89. Fail.

## Verdict
Removal loss is **not solved** by these arms on this panel. Class-prior
reweighting recovers most of the (small) removed-client loss at
beta=0.5/severe but trades away overall accuracy, worst under severe
skew. Downweighting flipped clients is harmful. Paper-writable: **no**
as a solve claim; at most an appendix negative/design note that graded
weighting of flipped statistics and full-strength class-prior adjustment
do not recover removal loss without overall cost. No significance claim.
