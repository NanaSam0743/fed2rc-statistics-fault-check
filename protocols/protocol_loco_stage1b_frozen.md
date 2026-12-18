# Fed2RC LOCO Stage 1b redesign test — frozen protocol (2026-12-17, before outcomes)

Approved by Saqib 2026-12-17 20:44 PKT ("Stage 1b start karo").
Design source exactly: files/fed2rc-loco-redesign-deep-search-20261217.md,
"Exact frozen protocol for Stage 1b". Development-24 outcomes are seen, so
this is a redesign development test, NOT confirmation. No tuning, no
redesign loop. Fail any kill criterion: stop and report.

## Scope (identical to Stage 1)
24 development datasets (run4.DS2), N=10, K=924, lambda=1, seeds 0-4,
IID/beta0.5/beta0.1, identical splits/attacker RNGs to Stage 1/diagnostic.
Conditions: honest, labelflip, combined_smart, joint_smart (same regenerated
47-candidate attacker). No LOCO-aware attacker, no untouched data, no
paper/edit/submit/contact/GitHub change. CPU only, checkpoint per dataset.

## Existing defence (unchanged)
Feasibility+PSD + joint hard flags; eligible = no hard flag; existing
base+joint weights w from run6.combined_w, thresholds frozen. LOCO final
weight = min(existing, LOCO weight); ineligible keep existing.

## New score (Option 1, arms D and E)
For eligible i: W_-i = ridge solve (lambda=1) on other eligible clients at
existing defended weights, exactly as diagnostic loco_scores. For every
eligible j compute per-class total squared loss under W_-i from A_j,B_j and
authenticated counts n_jc (base counts):
  L_jc(W_-i) = [W^T A_j W]_cc - 2[W^T B_j]_c + n_jc,  r_jc = L_jc/n_jc (n_jc>0).
Expected loss E_c,-i = median over eligible j != i with n_jc>0 of r_jc.
If no such peer exists, class c contributes 0 deviation (no reference).
Shrunk deviation d_ic = (n_ic/(n_ic+m)) * (r_ic - E_c,-i), m=5 frozen.
Score_i = sum_c n_ic d_ic / n_i over classes with n_ic>0.
m=0 sensitivity: same score with m=0, arm loco_D_m0 reported only, never
selected on, no kill criterion uses it.

## Arm D (PRIMARY): Option 1 score + Stage 1 action
Robust z over eligible scores: med=median, mad=1.4826*median|s-med|.
If eligible<5 or mad<=1e-12: no LOCO action. Else z=(s-med)/mad;
z>5 reject (LOCO weight 0); z>3 downweight 3/z; else 1.

## Arm E (SECONDARY): Option 1 score + Option 2 bounded-harm action
Same scores. If eligible<5: no action. Scale = max(mad, 0.02) (MAD floor,
score units; mad as in D). z=(s-med)/scale.
- score <= 0: LOCO weight 1 (dead zone, regardless of z).
- z > 6 AND score > 0.25: reject (weight 0).
- z > 3 (including z>6 with score<=0.25): weight max(0.5, 3/z).
- else weight 1.
E is secondary: no selection between arms; if D fails but E passes all
five criteria, report as secondary signal needing Saqib decision + fresh
protocol, not automatic promotion.

## Continuity arm
loco_A (Stage 1 score+rule) recomputed for continuity/identity.

## Methods on identical splits
exact, current_joint, loco_A, loco_D, loco_E, loco_D_m0 (sensitivity),
krum, dnc, dnc_full, oracle. Baselines via run4.get_methods unchanged
(true faulty count m=2 under attack; honest-condition m=2 convention kept
and stated). Ours never receives faulty count.

## Verification
Identity vs Stage 1 rows (loco_A): eligible, hard, existing weights, old
excess, chosen attacker family, mal, and loco_A acc/f1 compared cell-by-cell;
max abs diffs reported (expected 0.0).

## Endpoints (dataset = unit)
Accuracy + Macro-F1 per method x condition x distribution (dataset-mean as
Stage 1; IID+non-IID = mean of distribution dataset-means). 5,000-resample
dataset bootstrap CIs (RNG 20261217) for D/E-vs-current gains, honest costs,
continuity deltas. Honest/faulty reject+downweight rates and mean faulty
weight per arm; runtime per split/client for new scoring.

## Kill criteria (primary arm D; all five must pass to proceed to Stage 2)
1. Honest cost D vs current_joint <=0.30 IID, <=0.30 non-IID, <=0.50 severe.
2. joint_smart IID+non-IID: D closes >=50% of oracle gap AND gains >=1.00 pt.
3. joint_smart severe: D not worse than current_joint by >0.30.
4. Honest D reject rate <=3% IID/non-IID, <=5% severe.
5. Continuity severe labelflip AND combined_smart: D not worse than
   current_joint by >0.50 (each condition).
Same five computed for E descriptively. Fail: stop, report, no further
redesign loop on development data.
