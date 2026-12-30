# LOCO independence ablation — preregistration (2026-12-29, frozen before panel execution)

## Question
Current LOCO (run14 `defence_weights`, wA): the ridge model W_{-i} excludes
client i, but (a) earlier B/A weights w_j were computed at federation level
including i (B class medians, B/A score median/MAD include i), (b) the
federation expectation E_c includes i, (c) LOCO score median/MAD include i.
Does removing i from every reference (medians, MAD scales, weights) change
honest cost or attack accuracy? Stored panels cannot answer this: stored
rows carry weights/excess/z only, not the A/B matrices needed to recompute
both variants. Fresh small UCR panel from the local archive
(local UCR archive, 128 datasets), existing runners/code.

## Arms (identical splits, statistics, attacks; thresholds unchanged)
- `base_joint`: pre-LOCO weights (defence_weights w). Honest-cost reference.
- `current`: current LOCO wA, exactly as in the paper.
- `indep`: fully independent LOCO. For scored eligible client i, every
  quantity entering i's score, cap and z-reference excludes i:
  * earlier cap: B score vs class medians of peers only, z vs peers'
    held-out B scores (peer j vs medians of peers\{j}); A-profile score vs
    peer profile median, z vs peers' A scores; phi thresholds 3/5,
    >=5 reference scores and MAD>1e-12 required else phi=1;
  * peer weights in W_{-i} recomputed on federation\{i} (combined_w
    formulas; subset-weight mirror verified exact vs R6.combined_w,
    max diff 4.8e-7 on unit check, seed 999);
  * E_c^{(-i)} from peers j evaluated under W_{-(i,j)} (weights on
    federation\{i,j}); classes with no peer reference excluded from the
    excess sum with renormalised denominator (recorded if it occurs);
  * z_i vs median/MAD of peers' excesses s_j^{(-i)} recomputed inside
    federation\{i} (their E from k under W_{-(i,j,k)}); phi 3/5;
  * final weight min(cap_i, phi(z_i)); hard rejects (feasibility/PSD/
    joint, per-client, unchanged) stay 0; <5 eligible => LOCO no action
    (cap only), mirroring current rule.
  Known asymmetry, stated: reference excesses come from one-client-smaller
  federations than s_i; strict independence forces this.
- `indep_med`: diagnostic only. Current weights/models, but E and score
  median/MAD exclude i. Attributes effect to median/MAD/E vs weights.
- `oracle`: malicious weight 0 (ceiling; = exact on honest).

## Cells (fresh seeds, no tuning)
Datasets: the paper's LOCO strict subset of 8 (ECG200,
FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass) — seen datasets,
fresh cells. Seeds 170/171/172 (prior LOCO 0-4; MV pilot 130-132).
Distributions IID and non-IID beta=0.5. N=10, 20% faulty (2 clients),
authenticated counts, K=924 MiniRocket, lambda=1, locked joint tolerances.
Conditions: honest, label flip (y+1 mod C), joint-aware attacker
(run9 joint_smart, 47 frozen candidates, optimises against base+joint,
which is common to both LOCO arms). LOCO-aware attacker excluded by
design: it optimises against the current rule only, so it would confound
the ablation; stated as a limitation.
48 splits x 3 conditions = 144 cells. Partition failures recorded, not
replaced. RNG conventions mirror run14/run8 (partition 5000+seed*10+dc,
malicious 6000+seed*100+30, labelflip 7000+seed*1000+200+KC).
Aggregation: dataset-mean (mean over seeds/distributions/conditions in
the pooled set per dataset, then mean over datasets), as in prior pilots.

## Decision rule (stated before running)
Primary: pooled attack accuracy (labelflip + joint_smart, IID+non-IID),
Delta_attack = indep - current (dataset-mean, pp).
Honest: Delta_honest = indep - current on honest cells; also each arm vs
base_joint honest (honest cost).
- Adopt-worthy: Delta_attack >= +0.30pp and Delta_honest >= -0.30pp.
- Harmful: Delta_attack <= -0.30pp, or Delta_honest <= -0.50pp.
- Otherwise neutral: self-inclusion not material on this panel; current
  (cheaper) rule stands.
Report per-condition and per-dataset Deltas, malicious/honest mean
weights and downweight rates per arm, action flips, CPU per arm.
No significance claim (8 datasets, pilot). Whichever variant wins is
reported; weak/mixed detail kept visible. No manuscript edit.

## Budget / scope
Local CPU only, cap 4,000 CPU-s total including smoke/unit checks
(~230 CPU-s spent before panel: timing smoke on seed 999, mirror unit
check, one debug cell; no panel accuracies inspected). Thesis GPU and
other lab jobs untouched. Nothing submitted/sent at run time.
Budget guard: if completed-split CPU rate projects total over cap,
remaining seed-172 joint_smart constructions are dropped and recorded
as budget-dropped (honest/labelflip still complete); projection checked
from worker logs. Secondary severe (beta=0.1) honest-only cells
(8 ds x 3 seeds) run only if >=400 CPU-s remain after the primary panel;
reported separately, never pooled into the primary verdict.
