# Fed2RC LOCO Stage 1 rule test — frozen protocol (2026-12-17, before outcomes)

Approved by Saqib 2026-12-17 17:07 PKT ("Stage 1 LOCO test start karo").
Design source: files/fed2rc-followup-plan-20261217.md, Stage 1 only.
Score definition copied verbatim from protocol_loco_diagnostic_frozen.md
(class-normalised excess loss, primary defended-weight reference,
run10_loco_diag.loco_scores unchanged). No threshold tuning, no score
shopping, deleted MSE not used for any decision.

## Scope (exactly)
- 24 development datasets (run4.DS2) only. N=10, K=924, lambda=1, seeds 0-4,
  IID / beta 0.5 (noniid) / beta 0.1 (severe). Identical splits to LOCO
  diagnostic (run8.splits; malicious RNG 6000+seed*100+20+10, 20% = 2
  clients; attack RNGs as run8/run9/run10).
- Conditions per split: honest, labelflip, combined_smart (previous),
  joint_smart (run9 47-candidate joint-aware attacker regenerated on
  development data, same candidate set/selection objective, chosen family
  recorded). All conditions x all three distributions.
- No LOCO-aware attacker (Stage 2), no untouched data, no paper/code-public/
  GitHub/contact/submission change. CPU only, checkpoint per dataset, resume.

## Defence (frozen)
- Existing base+joint unchanged: feasibility+PSD (run5.feas_psd) + joint
  flags (run8.flags, locked tolerances) = hard checks; statistical B/A
  checks via run6.combined_w(cl, feas+joint), thresholds frozen.
- Eligible = no hard flag. LOCO score = class-normalised excess (primary
  reference: other eligible clients at current defended weights), exactly
  as diagnostic.
- Candidate A (primary): robust z over eligible clients' scores in the split
  (attackers included; server does not know): m=median, mad=1.4826*median|s-m|.
  If eligible <5 or mad<=1e-12: no LOCO action (same family convention as
  run6.a_check / run4.ours_w). Else z=(s-m)/mad; z>5 -> LOCO weight 0
  (reason loco_reject); z>3 -> LOCO weight 3/z (loco_downweight); else 1.
  Final weight = min(existing weight, LOCO weight). Ineligible clients keep
  existing weight (0 from hard checks via combined_w).
- Candidate C (secondary arm, same scores): soft weight =
  min(existing, 1/(1+exp(z-3))) for eligible clients with a z; existing
  weight otherwise. Never 0 from LOCO alone. Reported only; no kill
  criterion uses C, no selection between A and C from outcomes.

## Methods on identical splits
exact, current_joint (base+joint), loco_A, loco_soft_C, krum, dnc, dnc_full,
oracle. Baselines via run4.get_methods(full=True, extra=False) unchanged:
under attack they receive true faulty count m=2; in honest condition the
existing code convention m=2 assumed faulty is kept unchanged and stated.
Ours never receives the faulty count. Oracle removes true malicious clients
(honest condition: all weights 1).

## Verification
Split/attacker identity vs LOCO diagnostic: recomputed eligible flags,
existing weights and excess scores compared cell-by-cell against
loco_diag_shard{0,1,2}.json; max abs diff reported (expected 0.0).

## Endpoints (dataset = unit)
Accuracy + Macro-F1 per method x condition x distribution (dataset-mean:
mean over seeds within dataset, then mean over 24 datasets; IID+non-IID =
mean of the two distribution dataset-means). 5,000-resample dataset
bootstrap percentile CIs (RNG 20261217) for A-vs-current_joint gains and
honest costs. Honest cost, honest LOCO reject/downweight rates (honest
condition, denominator all honest clients; also reported under attack),
faulty reject/downweight rates and mean faulty weight (joint_smart),
LOCO runtime per split and per client.

## Kill criteria (plan's, exact; all must pass to proceed to Stage 2)
1. Honest cost of A vs current_joint (honest condition, dataset-mean
   accuracy): <=0.30 points IID and non-IID, <=0.50 severe.
2. joint_smart IID+non-IID: A improves on current_joint by >=2.00 points
   AND closes at least half the oracle gap: (A-current)/(oracle-current)
   >=0.50 on the same dataset-means.
3. joint_smart severe: A not worse than current_joint by more than 0.30.
4. Honest LOCO reject rate (honest condition) <=3% IID/non-IID, <=5% severe.
Fail any one: stop, report to Saqib, no threshold retuning.
Candidate B trigger (plan): A passes 1/3/4 but fails 2 AND masking analysis
shows attacker score drops when colluder is in reference. Masking analysis
reported descriptively only if that pattern occurs; B not run in Stage 1.
