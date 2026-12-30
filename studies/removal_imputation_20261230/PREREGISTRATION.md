# Imputation removal-solve test — preregistration (2026-12-30, frozen before execution)

## Question
Bruno's removal experiment loss (old panel: non-IID removed-client test
-4.91, severe -10.83 vs clean) was not solved by downweighting or class
reweighting (removal_solve_20261230, gates failed). Can replacing removed
clients' statistics with synthetic statistics imputed from honest clients'
class means, scaled to the removed clients' enrolled counts, recover the
loss without retaining flipped data? Single user-approved test. No
manuscript edit in this task.

## Panel (fresh seeds, no tuning)
- Binary panel matching removal_solve_20261230: ECG200,
  FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
  GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass.
- Harder many-class panel (so hard-removal loss can be material):
  Adiac, FiftyWords, SwedishLeaf, InlineSkate.
- Seeds 200/201/202 (fresh). Regimes IID, non-IID beta=0.5, severe
  beta=0.1. N=10, K=924 MiniRocket, lambda=1, authenticated enrolled
  counts. 20% malicious (2 clients), full label flip (y+1) mod C, A_i
  and enrolled counts unchanged.
- Conditions: attack (flipped statistics submitted; designated clients
  removed/imputed) and honest control (designated clients honest but
  still removed/imputed; measures false-positive cost).
- 12 datasets x 3 seeds x 3 regimes x 2 conditions = 216 cells.
  Partition failures recorded, not replaced. RNG conventions mirror
  prior panels: partition 5000+seed*10+dc (dc IID 0, beta0.5 1,
  beta0.1 2), minimum client size 5; malicious selection
  6000+seed*100+30.
- Aggregation: dataset-mean (mean over seeds per dataset, then mean over
  datasets), reported separately for binary panel, many-class panel, and
  pooled 12. Gates evaluated on pooled 12 and, secondarily, many-class.

## Test distributions
Identical to removal_solve_20261230: overall = official UCR test split
plain accuracy; removed-client = official test rows class-weighted by
designated clients' enrolled class distribution. Losses vs clean exact
on same split/distribution.

## Arms
Solve is upstream column-normalised ridge (lambda=1) unless stated.
- `clean`: honest statistics all clients, weights 1. Reference.
- `hard_removal`: designated weight 0, honest 1.
- `imputation`: hard removal plus one synthetic client per removed
  client r, weight 1, statistics (A_imp, B_imp) below, enrolled counts
  of r.
- `prototype`: as imputation but covariance term omitted (alpha=0).
- `imputation_prior`: imputation plus log-prior score adjustment
  log(T_c/E_c), T_c enrolled class total, E_c retained honest class
  total (hard-removal effective counts; E_c=0 capped as in
  removal_solve_20261230), coefficient 1, added after solve.

## Imputation formula (exact)
Honest set H (non-designated clients, honest statistics in both
conditions). For class c: mu_c = (sum_{i in H} B_i[:,c]) /
(sum_{i in H} n_i[c]) if denominator > 0, else global honest mean
(sum_H B_i 1)/(sum_H n_i). Pooled honest second moment
M = (sum_H A_i)/(sum_H n_i); class proportions p_c over honest counts;
Sigma = M - sum_c p_c mu_c mu_c^T, symmetrised, eigenvalues clipped at 0
(PSD). For removed client r with counts n_r[c], n_r = sum_c n_r[c]:
  B_imp[:,c] = n_r[c] * mu_c
  A_imp = alpha * n_r * Sigma + sum_c n_r[c] * mu_c mu_c^T
alpha in [0,1] is the largest value with diag(A_imp) <= B_imp 1
componentwise: alpha = min(1, min over j with Sigma_jj>0 of
(s_j - sum_c n_r[c] mu_cj^2) / (n_r Sigma_jj)), clipped below at 0,
s = B_imp 1. By construction A_imp is PSD (PSD Sigma term plus rank-1
PSD terms), 0 <= B_imp[j,c] <= n_r[c] (mu in [0,1]), diag(A_imp) <= s,
and s_j^2 <= n_r * sum_c n_r[c] mu_cj^2 <= n_r diag(A_imp)_j (weighted
Jensen), i.e. the Proposition-1 feasibility conditions hold. No
coefficient tuning; alpha rule fixed here. Record alpha and any
feasibility violation numerically per cell.

## Gates (assistant-owned, stated before running)
Candidate arms: imputation, prototype, imputation_prior. A candidate
passes only if the same arm meets all, dataset-mean, attack condition
unless stated, pooled 12-dataset panel:
- Severe (beta=0.1) removed-client accuracy >= hard_removal + 2.0.
- Severe overall accuracy >= hard_removal - 0.5.
- Honest cost within 0.5: honest-control overall accuracy >= clean
  overall - 0.5, pooled over regimes.
Report full table by panel/regime/arm/metric, losses vs clean, alpha
summary, feasibility violations, CPU, paper-writable verdict. No
significance claim (pilot). No tuning after seeing results; rerun only
crashed tasks, recorded.

## Budget / scope
Local CPU only, cap 4,000 CPU-s total including smoke. Other jobs
(including any runtime test) untouched. Nothing submitted, sent,
pushed, or edited in the manuscript.
