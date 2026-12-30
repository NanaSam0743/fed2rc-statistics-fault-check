# Lambda-rescale + partial logit removal test — report (2026-12-31)

Preregistered in PREREGISTRATION.md before execution. Fresh seeds
220-222, harder 12-dataset panel matching removal_imputation_20261230,
IID/beta=0.5/severe beta=0.1, attack + honest control.
**184/216 cells, 16 partition failures (all severe, recorded not
replaced), 135.3/4,000 CPU-s**, local CPU. No manuscript edit, nothing
submitted/sent/pushed.

## Accuracy, dataset-mean %, pooled 12, attack

| Regime | Metric | Clean | Hard | Lambda only | tau0.25 | tau0.5 | Lambda+tau0.25 | Lambda+tau0.5 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| IID | removed | 85.82 | 84.94 | 84.89 | 85.04 | 84.85 | 85.01 | 84.76 |
| IID | overall | 85.11 | 84.21 | 84.17 | 84.22 | 83.97 | 84.18 | 83.85 |
| beta=0.5 | removed | 85.91 | 83.38 | 83.48 | 83.63 | 78.49 | 83.33 | 77.57 |
| beta=0.5 | overall | 85.10 | 84.13 | 84.23 | 81.80 | 73.70 | 81.20 | 72.69 |
| severe | removed | 83.60 | 76.59 | **76.83** | 76.32 | 69.09 | 75.28 | 68.55 |
| severe | overall | 82.71 | 80.56 | **80.82** | 67.78 | 57.60 | 66.37 | 56.84 |

Severe pooled covers 8/12 datasets partitionable (binary 4/8).

Panel split, severe removed/overall: binary hard 91.51/93.01,
tau0.25 93.36/92.75, lambda+tau0.25 93.09/92.15 (offset helps binary);
many-class hard 61.67/68.11, tau0.25 59.27/42.82, lambda only
62.04/68.62 (offset catastrophic many-class). Beta=0.5 many-class
overall hard 69.28 vs tau0.25 62.64.

## Gates (assistant-owned, preregistered): FAIL
Best combined arm lambda+tau0.25: severe removed -1.31 vs hard
(gate +1.0), beta=0.5 removed -0.05 (gate +0.5), severe overall
-14.19, beta=0.5 overall -2.94 (gate >= -0.5), honest cost pooled
-5.27 vs clean (gate within 0.5). Lambda+tau0.5 worse everywhere.
No candidate passes.

## Reading
Lambda rescale alone is directionally right and harmless: severe
removed +0.24, overall +0.26; beta=0.5 +0.10/+0.10; honest pooled
84.06 vs hard 84.00 (cost vs clean -1.06, mostly removal itself).
Far below gate size. Partial logit offset fails because
column-normalised ridge scores are small in scale, so even
tau=0.25 log-ratio offsets dominate many-class scores; binary
cells improve but many-class overall collapses. Score-scale
normalisation of the offset would be a new design, not tested here
(no post-hoc tuning).

## Verdict
Removal loss not solved by lambda rescale + partial logit as
preregistered. Paper-writable: no as a solve claim; lambda-only
+0.24 severe is at most an implementation footnote. Next ranked
design from deep search is covariance-preserving synthetic
compensation (design 2), untested.

Files: PREREGISTRATION.md, runner.py, result.json, result_shard*.json,
worker*.log in this directory.
