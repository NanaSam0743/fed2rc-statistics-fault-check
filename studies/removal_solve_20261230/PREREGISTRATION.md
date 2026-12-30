# Non-IID removal solve test — preregistration (2026-12-30, frozen before execution)

## Question
Bruno's removal experiment: remove malicious clients, exact-sum the
remainder, test on all data including the removed clients' distribution.
Old numbers (removed minus clean): IID +0.31; non-IID beta=0.5 overall
-1.26, removed-client test -4.91; severe beta=0.1 overall -3.13,
removed-client test -10.83. Can graded weighting and/or class reweighting
reduce that loss on fresh cells? Single user-approved test. No manuscript
edit in this task.

## Cells (fresh seeds, no tuning)
Datasets: the paper's LOCO strict subset of 8 binary UCR datasets (ECG200,
FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass) — seen datasets,
fresh cells. Seeds 190/191/192. Regimes: IID, non-IID beta=0.5, severe
beta=0.1. N=10, K=924 MiniRocket, lambda=1, authenticated enrolled
counts. 20% malicious (2 clients), full label flip: malicious B_i is the
exact statistic of its own rows with labels (y+1) mod C; A_i and enrolled
counts unchanged. Conditions per split: attack (flipped statistics
submitted) and honest control (same designated clients submit honest
statistics; arms applied to the designated set, measuring false-positive
cost). 8 x 3 seeds x 3 regimes x 2 conditions = 144 cells.
Partition failures recorded, not replaced. RNG conventions mirror prior
panels: partition 5000+seed*10+dc (dc: IID 0, beta0.5 1, beta0.1 2),
minimum client size 5; malicious selection 6000+seed*100+30.
Aggregation: dataset-mean (mean over seeds per dataset, then mean over
datasets), per regime/condition/arm/metric.

## Test distributions (exact construction)
- Overall: official UCR test split, plain accuracy.
- Removed-client test: official test split scored as class-weighted
  accuracy with class weights proportional to the designated malicious
  clients' enrolled class counts, w_c = (sum over malicious i of
  n_i[c]) / (sum over malicious i of n_i). Classes the removed clients
  did not hold get weight 0. This is the removed clients' class
  distribution applied deterministically to the official test rows, no
  resampling. Losses are arm accuracy minus clean-exact accuracy on the
  same split and same test distribution.

## Arms (identical splits/statistics per cell)
Weights w_i over submitted statistics; solve is the upstream
column-normalised ridge solve (run4 solve_pred, lambda=1) unless the arm
states a score adjustment.
- `clean`: honest statistics for every client, all weights 1. Reference.
- `hard_removal`: submitted statistics, malicious weight 0, honest 1
  (Bruno's exact removal of the remainder).
- `downweight_floor`: submitted statistics, malicious weight 0.25,
  honest 1 (graded weighting instead of removal).
- `class_reweight`: hard removal, plus class-prior score adjustment
  (below) restoring enrolled class totals.
- `verified`: verified honest weight 1, malicious weight 0. By
  construction this is identical to `hard_removal` in this design
  (honest statistics are unchanged and malicious clients fail
  verification); it is run and reported as an identity check, not as an
  independent remedy. Restoring removed clients' true statistics would
  reproduce `clean` exactly and is not claimed.
- `combined`: downweight floor 0.25 plus class-prior score adjustment
  with effective counts under those weights.

## Class-reweighting formula (exact, and why this form)
Let T_c = sum over all clients of enrolled count n_i[c] (enrolled class
total) and E_c = sum_i w_i * n_i[c] (effective retained class total
under the arm's weights; for `class_reweight` w is hard removal, for
`combined` w is the 0.25 floor). The adjustment adds log(T_c / E_c) to
the class-c score after the column-normalised solve, before argmax;
classes with E_c = 0 get adjustment log(T_c / 1) capped at the largest
finite adjustment in that cell, recorded if it occurs.
Note on form: scaling the retained B columns by T_c/E_c alone would be
exactly cancelled by the upstream column normalisation of W (each
solution column scales by the same positive factor), so B-column scaling
is a no-op under this solver. The log-prior score adjustment is the
operative form of restoring enrolled class totals and is what is tested.
No coefficient tuning: the log ratio enters with coefficient 1.

## Gates (assistant-owned, stated before running)
Candidate arms: downweight_floor, class_reweight, combined. A candidate
passes only if the same arm meets all three, dataset-mean:
- Severe (beta=0.1) removed-client-test accuracy >= hard_removal + 3.0
  points (attack condition).
- Non-IID (beta=0.5) removed-client-test accuracy >= hard_removal + 1.5
  points (attack condition).
- Honest cost within 0.5 points: honest-control overall accuracy >=
  clean overall accuracy - 0.5, pooled over the three regimes
  (dataset-mean per regime, then mean over regimes).
Report the full table by regime/arm for overall and removed-client test,
losses vs clean, identity check verified vs hard_removal, CPU used, and
a paper-writable verdict. No significance claim (8 datasets, pilot).
No tuning after seeing results; any rerun only for crashed tasks,
recorded.

## Budget / scope
Local CPU only, cap 4,000 CPU-s total across shards including any smoke.
Thesis GPU and other lab jobs untouched. Nothing submitted, sent, pushed,
or edited in the manuscript.
