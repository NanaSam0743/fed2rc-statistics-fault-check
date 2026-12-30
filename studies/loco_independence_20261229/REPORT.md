# LOCO independence ablation — report (2026-12-29)

**Verdict: neutral on the preregistered pooled rule, with a real failure
mode. Current LOCO stands.** Fully independent LOCO does not materially
change pooled attack accuracy or honest accuracy on this panel
(Delta_attack -0.03pp, Delta_honest -0.09pp), but it rejects *every*
client (all-zero weights, aggregation refused) in 2/48 label-flip cells
where current LOCO keeps the honest clients at full weight, and it
downweights honest clients more throughout. It is better against the
joint-aware attacker (+0.35pp) and worse against label flip (-0.41pp).
No manuscript edit made. Nothing submitted/sent at run time.
Local CPU only; thesis GPU and other lab jobs untouched.

## Design (preregistered in PREREGISTRATION.md before panel execution)
Stored panels could not support recomputation (rows carry
weights/excess/z, not A/B matrices), so a fresh panel was run from the
local UCR archive with existing code: the paper's LOCO strict subset of
8 datasets (ECG200, FreezerRegularTrain, GunPointAgeSpan,
GunPointMaleVersusFemale, GunPointOldVersusYoung, Ham, PowerCons,
WormsTwoClass), fresh seeds 170/171/172, IID + non-IID beta=0.5, N=10,
20% faulty, K=924, lambda=1, locked tolerances. Conditions: honest,
label flip, joint-aware attacker (run9 joint_smart; optimises against
base+joint, common to both arms). LOCO-aware attacker excluded by
design (it optimises against the current rule only; stated limitation).
48 splits x 3 conditions = 144 cells, all attempted, 0 partition/load
failures. Dataset-mean aggregation as in prior pilots.

Arms, identical splits/statistics/attacks, thresholds unchanged:
`base_joint` (pre-LOCO weights), `current` (paper LOCO wA), `indep`
(fully independent: cap scored vs peers only with held-out peer
reference scores; peer weights recomputed on federation\{i};
E_c^{(-i)} from peers under W_{-(i,j)}; z_i vs median/MAD of peers'
excesses recomputed inside federation\{i}), `indep_med` (diagnostic:
current weights/models, only E + median/MAD exclude i), `oracle`.
Subset-weight mirror verified against real R6.combined_w (unit check
max diff 4.8e-7; per-cell mirror vs defence w max diff 5.8e-8;
current excess recomputation max diff 4.5e-14).

## Results (dataset-mean accuracy %)
| Condition | Base+joint | Current | Indep | Indep_med | Oracle | Delta indep-current |
|---|---|---|---|---|---|---|
| Honest (48) | 91.55 | 91.65 | 91.55 | 91.62 | 91.69 | -0.09pp |
| Label flip (48) | 90.48 | 90.96 | 90.55* | 90.99* | 91.49 | -0.41pp |
| Joint-aware (48) | 89.15 | 90.43 | 90.78 | 90.46* | 91.49 | +0.35pp |
| Attack pooled (96) | 89.81 | 90.70 | 90.67* | 90.72* | 91.49 | -0.03pp |

*Completed cells: indep failed (all-zero weights) in 2 label-flip
cells, indep_med in 2 label-flip + 2 joint-aware cells. Imputing
failed cells at base_joint accuracy changes no Delta at 2dp (failed
cells were saturated at 100%), but operationally indep produced no
model at all in those cells; current LOCO never did.

Honest cost vs base+joint: current +0.10pp (no cost on this panel),
indep 0.00pp. Honest IID Delta -0.41pp, honest non-IID +0.22pp.
Attack IID Delta -0.15pp, non-IID +0.09pp.
Per-dataset pooled-attack Delta: ECG200 +0.67, GunPointMaleVersusFemale
+0.71, WormsTwoClass +0.11, GunPointAgeSpan 0.00,
GunPointOldVersusYoung 0.00 (but 2 all-zero failures), Freezer -0.10,
PowerCons -0.28, Ham -1.35. Per-dataset honest Delta range -0.48..+0.33.

Preregistered decision rule: adopt-worthy needs Delta_attack >= +0.30
and Delta_honest >= -0.30; harmful if Delta_attack <= -0.30 or
Delta_honest <= -0.50. Observed -0.03 / -0.09 => **neutral** under both
completed-cell and fallback-imputed accounting.

## Weights and mechanism (110 cells with full weights saved)
Honest clients: mean weight current 0.940 vs indep 0.919; downweighted
12.2% vs 17.2%; zeroed 4.4% vs 6.4%.
Label flip: malicious mean weight 0.023 vs 0.039 (indep slightly worse);
honest mean weight 0.968 vs 0.852, honest zeroed 1.7% vs 13.2%.
Joint-aware: malicious mean weight 0.337 vs 0.212 (indep better);
honest mean weight 0.988 vs 0.951, honest zeroed 0.7% vs 3.3%.
Indep arm CPU 5.03s/cell vs current defence 1.38s/cell (~3.6x).

Failure mechanism, verified in the failed cells
(GunPointOldVersusYoung, IID label flip, seeds 170/172): honest indep
excesses are tightly clustered around -0.44, but the reference
excesses s_j^{(-i)} come from one-client-smaller federations where the
2 malicious clients inflate the mean-based E_c more (2 of 8 E-peers
vs 2 of 9), shifting references further negative with a tiny MAD;
honest z_i therefore reaches 5.7-13.8 and every honest client is
rejected. Current LOCO's common E_c cancels in the z-score, so honest
z stays near 0. The diagnostic indep_med arm fails in the same cells,
attributing the failure to the per-client E / reference-excess
construction, not to the independent weights or caps. Self-inclusion
in E and in the score median/MAD is thus load-bearing for score
comparability when peer losses are extreme; removing it makes excesses
non-comparable across clients. Against the joint-aware attacker, whose
losses are not extreme, independence instead sharpens detection
(malicious z>5 rate and weights above).

## Caveats and accounting
- Pilot scale: 8 seen datasets, fresh seeds only, 3 seeds; no
  significance claim. Severe beta=0.1 secondary honest cells were not
  run (budget condition not met). LOCO-aware attacker untested (by
  design, see preregistration). Reference excesses necessarily come
  from smaller federations; that asymmetry is part of the tested
  variant, and is exactly what drives the failure mode.
- A service restart killed workers 2/3 during their final joint-aware
  constructions. 108/144 cells were saved in shard files; 34 further
  cells were recovered from worker logs (accuracies at 2dp, no
  weights); the 2 lost cells were rerun with identical code/RNGs.
  Weight/action statistics cover the 110 cells with full rows.
- CPU: panel as designed projected ~3,940 CPU-s including ~230
  pre-panel smoke/unit/debug. The restart loss plus the 2-cell rerun
  (measured 312 CPU-s process time) pushed the total to ~4,045-4,154
  CPU-s on upper accounting, i.e. the 4,000 cap was exceeded by
  roughly 45-154 CPU-s. Recorded plainly; no further cells were run.

## Files
PREREGISTRATION.md, REPORT.md, result.json, rows_merged.json,
result_primary_shard{0..3}.json, result_rerun_missing.json,
runner.py / runner2.py (budget-guard variant, not needed),
indep.py, recover.py, analyze.py, smoke_timing.py, unit_check.py,
rerun_missing.py, worker{0..3}.log — all in
studies/loco_independence_20261229/.
