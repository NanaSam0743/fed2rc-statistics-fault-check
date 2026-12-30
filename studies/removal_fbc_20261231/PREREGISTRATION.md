# Preregistration: FBC removal-compensation test

Date: 2026-12-31, written before execution. Local CPU cap
4,000 CPU-s. No manuscript edit, nothing submitted/sent/pushed.
Method definition: DESIGN.md in this folder.

Panel: same 12 datasets as removal_imputation_20261230
(8 binary + Adiac/FiftyWords/SwedishLeaf/InlineSkate), fresh
seeds 230-232, N=10, 2 malicious label-flip clients removed,
regimes IID / beta=0.5 / beta=0.1. Metrics: overall accuracy
and removed-client class-weighted accuracy, attack and honest
conditions. Partition failures recorded, not replaced.

Arms: clean, hard_removal, fbc (full), fbc_nobound (D=I),
fbc_noscarcity (gamma_c=1), cov_imputation (previous global
alpha covariance imputation comparator).

Gates (assistant-owned): fbc severe removed vs hard >= +1.5
points; fbc beta=0.5 removed vs hard >= +0.5; fbc overall not
worse than hard by > 0.5 in any regime (attack); honest cost
pooled within 0.5 of hard. All arms reported regardless.
No tuning after results.
