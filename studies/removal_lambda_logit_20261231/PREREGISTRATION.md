# Lambda-rescale + partial logit removal test — preregistration (2026-12-31, frozen before execution)

## Question
Design 1 from removal_deepsearch_20261231/REPORT.md. Removal shrinks A,
so fixed lambda=1 is stronger per remaining sample; full-strength
log-prior (tau=1) previously overshot. Can lambda rescaling and/or
partial-strength logit adjustment recover part of the non-IID removal
loss, with no protocol change? User-approved single test. No manuscript
edit.

## Panel (fresh seeds, no tuning)
Matching removal_imputation_20261230 harder panel: binary ECG200,
FreezerRegularTrain, GunPointAgeSpan, GunPointMaleVersusFemale,
GunPointOldVersusYoung, Ham, PowerCons, WormsTwoClass; many-class
Adiac, FiftyWords, SwedishLeaf, InlineSkate. Fresh seeds 220/221/222.
Regimes IID, beta=0.5, severe beta=0.1. N=10, K=924, lambda=1 baseline,
20% malicious (2 clients), full label flip (y+1) mod C, A_i and enrolled
counts unchanged. Conditions attack and honest control (designated
clients honest but still removed; measures false-positive cost).
12 x 3 x 3 x 2 = 216 cells. Partition failures recorded, not replaced.
RNG mirror prior panels: partition 5000+seed*10+dc, min client size 5;
malicious selection 6000+seed*100+30. Dataset-mean aggregation
(mean seeds per dataset, then datasets), binary/many/pooled reported;
gates on pooled 12.

## Metrics
Overall = official UCR test plain accuracy. Removed-client = test rows
class-weighted by designated clients' enrolled class distribution.

## Arms (exact formulas)
Solve: column-normalised ridge W=(A+lambda I)^-1 B, columns normalised,
scores Zt W plus offset where stated. A,B = weighted sum, designated
weight 0 in all removal arms.
- clean: all honest, lambda=1, no offset. Reference.
- hard_removal: lambda=1, no offset.
- lambda_only: lambda' = n_remain/n_enrolled (lambda=1 scaled), no offset.
- tau025 / tau05: lambda=1, offset tau*log(pi_enrolled/pi_remain),
  tau in {0.25, 0.5}, pi_enrolled_c = T_c/T, pi_remain_c = E_c/E with
  T_c enrolled class total, E_c retained honest class total. If E_c=0,
  log ratio capped at max finite log ratio over classes with E_c>0
  (same cap convention as prior prior_bias); if none finite, offset 0.
- lambda_tau025 / lambda_tau05: lambda' plus respective offset.
No tau values beyond {0.25,0.5}; all arms reported.

## Gates (assistant-owned, before running)
Candidate = best combined arm (lambda_tau025 or lambda_tau05); pass
requires same arm, pooled 12, attack unless stated:
- severe removed-client >= hard_removal + 1.0
- beta=0.5 removed-client >= hard_removal + 0.5
- overall not worse than hard by >0.5 in severe and in beta=0.5
- honest cost within 0.5: honest-control overall >= clean overall - 0.5
  pooled over regimes
Report full table, deltas vs hard, CPU, paper-writable verdict. Pilot,
no significance claim. No tuning after results.

## Budget/scope
Local CPU cap 4,000 CPU-s incl smoke. Nothing submitted/sent/pushed,
no manuscript edit.
