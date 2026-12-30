# Coordinated colluder test — preregistration (2026-12-30, frozen before execution)

## Question
Do coordinated colluders who submit near-identical, internally consistent,
label-flipped statistics shift the median/MAD references of the statistical
check enough to evade it, at 20/30/40% faulty fractions, and does the PBSS
verified remedy (verified weight 1, verification failure weight 0) recover
accuracy? Single user-approved test. No manuscript edit in this task.

## Cells (fresh seeds, no tuning)
Datasets: the paper's LOCO strict subset of 8 (ECG200,
FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass) — seen datasets,
fresh cells. Seeds 180/181/182 (not used for tuning; prior panels used
0-4, 130-132, 170-172, etc.). Distributions IID and non-IID beta=0.5.
N=10, K=924 MiniRocket, lambda=1, authenticated enrolled counts, locked
joint tolerances, frozen defence code unchanged (run14 defence_weights).
Conditions per split: honest control, and coordinated colluder attack at
fault fractions 20% (2 clients), 30% (3), 40% (4).
8 datasets x 3 seeds x 2 distributions x 4 conditions = 192 cells.
Partition failures recorded, not replaced. RNG conventions mirror prior
panels: partition 5000+seed*10+dc; malicious selection
6000+seed*100+frac_percent+10; colluder draw 91000+seed*100+frac_percent+dc.
Aggregation: dataset-mean (mean over seeds/distributions per dataset, then
mean over datasets), as in prior pilots.

## Colluder construction (exact)
All colluders in a cell share one pooled source: the union of the
colluders' own assigned feature rows. For each class c, the shared draw
sequence is sampled with replacement (shared RNG above) from pooled rows
whose true label is (c-1) mod C, i.e. rows that carry flipped label c.
The sequence length is max over colluders of enrolled count n_i[c]; each
colluder i takes the first n_i[c] rows of the same sequence (nested,
near-identical prefixes). Colluder i's submitted A_i, B_i are the exact
sufficient statistics of its drawn rows with flipped labels; submitted
counts are its exact enrolled counts. Consequences by construction:
statistics are those of a real (resampled) dataset, so A_i is PSD and
bounded-feature feasible, B_i is jointly consistent with A_i and the
enrolled counts, and authenticated counts are respected. All colluders
push the same flipped class profiles, so median/MAD references are pulled
together rather than by independent outliers. If a pooled source class is
empty (no pooled row with true label c-1), that class draw falls back to
pooled rows of any label, recorded per cell; counts still exact.
Honest clients submit their true statistics unchanged.

## Arms (identical splits/statistics per cell)
- `exact`: exact sum, all weights 1.
- `statistical`: full statistical check, base+joint+LOCO
  (run14 defence_weights wA), thresholds unchanged.
- `krum`: Krum adaptation as in run4 (vec_summary distances, keep N-m,
  m = number of faulty clients; honest cell m=0 keeps all).
- `remedy`: PBSS verified remedy simulated at ground truth as in the
  exact-panel remedy study: honest verified clients weight 1, colluders
  fail verification (submitted statistics do not match committed assigned
  records) weight 0. Honest cell: all weight 1.

## Recorded per cell
Accuracy per arm; per-client weights (statistical, krum); colluder and
honest mean statistical weight; detection rates (weight == 0 rejected,
weight < 1 downweighted, weight < 0.5); honest false rejection/downweight
in honest and attack cells; hard-reject reasons; reference shift: for each
class c, median over clients of B[:,c]/counts[c] in the attack cell vs the
honest cell of the same split, relative L2 distance averaged over classes
with positive median count; CPU time.

## Gates (assistant-owned, stated before running)
- Remedy accuracy >= statistical accuracy + 2.0 points (dataset-mean,
  pooled IID+non-IID) at 20% and at 30% separately.
- Honest false rejection (statistical weight == 0 on honest clients,
  honest cells) <= 5%; remedy honest false rejection reported (0 by
  construction).
- 40% is descriptive breakdown evidence only: accuracy by arm, colluder
  mean weight/detection, reference shift. No pass claim required at 40%,
  and no general Byzantine-robustness claim from any outcome.
Report accuracy by fraction/arm, colluder mean weight/detection, honest
cost (honest-cell arm accuracy vs exact), whether references shifted
(shift metric by fraction), CPU used, and a paper-writable verdict
(main/appendix/not). No significance claim (8 datasets, pilot).
No tuning after seeing results; any rerun only for crashed tasks, recorded.

## Budget / scope
Local CPU only, cap 4,000 CPU-s total across shards including any smoke.
Thesis GPU and other lab jobs untouched. Nothing submitted, sent, pushed,
or edited in the manuscript.
