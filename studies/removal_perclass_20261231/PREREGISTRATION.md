# Per-class weight removal-solve test — preregistration (2026-12-31, frozen before execution)

## Question
Hard removal of designated malicious clients loses their data
distribution (Bruno panel severe removed-client -10.83 vs clean;
downweight/class-reweight/imputation arms failed their gates in
removal_solve_20261230 and removal_imputation_20261230). Can weighting
per class column of B, instead of removing the whole client, recover
the loss?

## A-weighting rule (exact, justified)
A_i = Z_i^T Z_i is label-independent: a label flip does not change
A_i, so designated clients keep A weight 1 in every per-class arm,
retaining feature geometry. Only B columns are weighted:
B_agg = sum_honest B_i + sum_designated B_i diag(w_i), w_ic in [0,1].
A_agg = sum_all A_i. Solve W = (A_agg + I)^-1 B_agg, upstream column
normalisation. This is a weighting scheme, not a claim that the
weighted pair is genuine statistics of any dataset; aggregation is
computed directly in the runner for this experimental arm.
Note the attack is a full cyclic flip (y+1) mod C, so every submitted
B column of a designated client is contaminated; the oracle arm
therefore zeroes all designated B columns while keeping full A. The
oracle-vs-hard contrast isolates the value of retaining A geometry.

## Panel (fresh seeds, no tuning)
Matching removal_imputation_20261230 harder panel: binary ECG200,
FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass; many-class
Adiac, FiftyWords, SwedishLeaf, InlineSkate. Fresh seeds 210/211/212.
Regimes IID, beta=0.5, beta=0.1. N=10, K=924, lambda=1, 20%
designated (2 clients), full label flip in attack condition, honest
control condition with designated clients honest. 12 x 3 x 3 x 2 =
216 cells. Partition failures recorded, not replaced. RNG conventions
mirror prior panels. Aggregation dataset-mean, pooled 12 primary,
binary/many-class secondary.

## Test distributions
Overall = official UCR test plain accuracy; removed-client = test
rows class-weighted by designated clients' enrolled class
distribution. Losses vs clean on same distribution.

## Arms
- `clean`: honest statistics, all weights 1.
- `hard_removal`: designated weight 0 (A and B), honest 1.
- `perclass_oracle`: designated A weight 1; B weights 0 for truly
  flipped classes (attack: all classes; honest control: none, i.e.
  full B), honest clients full.
- `perclass_detected`: designated A weight 1; per-class B weights from
  detection below; honest clients full.
- `perclass_detected_reweight`: detected plus log-prior score
  adjustment log(T_c/E_c), T_c enrolled class total, E_c = honest
  class total + sum_designated w_ic n_ic (enrolled), E_c=0 capped as
  in prior panels, coefficient 1.

## Detection rule (exact, no tuning)
For each class c, eligible clients are those with enrolled
n_ic >= 5. Class mean m_ic = B_i[:,c] / n_ic using submitted B and
enrolled counts. Reference = coordinate-wise median of m_ic over
non-designated eligible clients. Score s_ic = ||m_ic - ref_c||_2 /
sqrt(K). Robust z over eligible clients' scores for class c:
z = (s - median(s)) / (1.4826 * MAD(s) + 1e-12). Weight phi(z):
0 if z > 5, 3/z if 3 < z <= 5, else 1. Classes with fewer than 3
eligible non-designated clients or designated n_ic < 5 get weight 1
(no evidence). Weights applied only to designated clients; the test
isolates the removal-solve question given designated clients are
identified, as in prior removal panels.

## Gates (assistant-owned, stated before running)
Candidate: perclass_detected (reweight arm secondary, same gates).
Pooled 12-dataset dataset-mean, attack unless stated:
- Severe removed-client >= hard_removal + 2.0.
- Severe overall >= hard_removal - 0.5.
- Honest cost within 0.5: honest-control overall >= clean - 0.5,
  pooled over regimes.
Report table by regime/arm/metric, oracle-vs-detected gap, mean
detected weights by regime/condition, CPU, paper-writable verdict.
No significance claim. No tuning after results.

## Budget / scope
Local CPU only, cap 4,000 CPU-s including smoke. Nothing submitted,
sent, pushed, or edited in the manuscript.
