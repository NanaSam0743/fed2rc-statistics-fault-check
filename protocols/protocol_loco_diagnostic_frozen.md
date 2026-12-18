# Fed2RC LOCO diagnostic — frozen protocol (2026-12-17, before outcomes)

Approved by Saqib 2026-12-17 02:30 PKT ("LOCO diagnostic test karo").
Design source: files/fed2rc-loco-novelty-check-20261217.md, Stage 1 only.

## Scope (exactly)
- 24 development datasets (run4.DS2) only. N=10, seeds 0-4, IID / beta 0.5
  (noniid) / beta 0.1 (severe), lambda=1, K=924. Existing splits, features,
  RNGs, defence and thresholds unchanged (run8 splits; malicious-client RNG
  6000+seed*100+20+10, 20% = 2 clients; attack RNGs as run8/run9).
- Conditions per split: honest, labelflip, combined_smart (previous),
  joint_smart (run9 joint-aware 47-candidate attacker, chosen candidate,
  regenerated on development data; chosen family recorded). Labelflip is run
  in severe too (same attack/RNG formula) so every condition covers all
  three distributions, as the report's design lists all three.
- No LOCO-aware attacker, no untouched/confirmatory data, no scope upgrade,
  no threshold selection, no method/weight change, no paper/code/GitHub edit.

## Eligibility and reference
- Hard checks first, unchanged: existing feasibility + PSD (run5.feas_psd)
  plus joint flags (run8 flags, locked tolerances). Eligible = no hard flag.
  Only eligible clients are scored; eligibility counts reported (an attacker
  already hard-rejected needs no LOCO score).
- Current defended weights = run6.combined_w(clients, feas+joint) weights.
- Primary reference for eligible i: W_-i = (sum_{j eligible, j!=i} w_j A_j
  + I)^-1 (sum w_j B_j), unnormalised ridge W (report: freeze unnormalised).
  Sensitivity: same with w_j=1 for eligible j. If fewer than 2 eligible
  clients, no scores for that split (recorded).

## Two frozen scores (no others)
Ambiguity resolved before outcomes: submitted A_i is the total Gram matrix;
per-true-class Gram matrices are NOT submitted, so per-class loss can only be
the output-column decomposition, which is exactly server-computable:
L_ic = w_c^T A_i w_c - 2 w_c^T B_i[:,c] + n_ic  (w_c = column c of W_-i).
(a) deleted MSE per sample = (sum_c L_ic) / n_i.
(b) class-normalised excess loss: for classes present for i (n_ic>0),
    r_ic = L_ic / n_ic; federation per-class expectation E_c = count-weighted
    mean of r_jc over eligible clients j in the same split/condition with
    n_jc>0 (attackers included — server does not know who they are);
    score = sum_{c: n_ic>0} n_ic (r_ic - E_c) / n_i.
Authenticated counts = base counts. Scores computed for primary and
unweighted references; primary decides kill criteria.

## Endpoints
- Score distributions (median, IQR) for honest vs attacker eligible clients,
  by condition x distribution, both scores, primary reference.
- AUC: primary metric = mean of within-split AUCs (attacker score higher;
  splits with >=1 eligible honest and >=1 eligible attacker), by condition x
  distribution and IID+non-IID pooled over splits; pooled-client AUC also
  reported descriptively. Unweighted sensitivity AUCs reported.
- Honest overlap (severe, joint_smart, class-normalised, primary): pooled ROC
  honest false-positive rate at the lowest threshold achieving attacker
  true-positive rate >= 0.50. This is a diagnostic overlap measure only,
  NOT a selected method threshold.
- Eligibility rates, chosen joint_smart families, runtime.

## Kill criteria (stated before running; report's, quantified)
Diagnostic PASSES only if all hold for joint_smart, class-normalised score,
primary reference:
1. IID+non-IID mean within-split AUC >= 0.80.
2. Severe mean within-split AUC >= 0.70.
3. Severe honest FPR at attacker TPR>=0.50 (pooled) <= 0.20.
Otherwise it FAILS and we stop: no score shopping, no threshold, no redesign
in this run. Results to Saqib before any next step either way.
