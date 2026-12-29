# Severe/shifted verified-bypass pilot preregistration (2026-12-28, frozen before execution)

## Problem
Statistical layer alone: severe-skew honest cost and shifted honest
minority rejection (Table VIII P06/P13/P14). PBSS alone accepts shifted
honest clients, but current combined PBSS+statistical system re-rejects
them (16/16 in integration), because statistical weights multiply
verified weights.

## Design (new-information, not threshold tuning)
Verified-bypass aggregation:
- Client whose submitted A/B exactly verify against committed assigned
  records (PBSS accept): weight 1, statistical downweight bypassed.
- Client failing verification: weight 0 (post-commit tamper), or, in
  secondary arm, statistical defence weight.
Rationale: verification is independent evidence the statistics are the
assigned data; unusual-but-verified (severe/shifted/minority) clients
are honest by construction under trusted assignment. No statistical
test on same statistics can distinguish them from attackers
(identifiability limit already in paper).

Arms: (1) current combined PBSS x statistical, (2) verified-bypass,
(3) statistical only, (4) oracle descriptive.
Boundary (descriptive, not gate): pre-commit poisoning verifies and is
accepted by bypass; trusted-source tier is the separate answer.
Compromised source likewise boundary.

## Cells (fresh)
8 UCR datasets outside PBSS confirmatory / floor v2-v4 / counts-privacy
panels: CBF, Herring, ItalyPowerDemand, Lightning2, Meat, OliveOil,
SonyAIBORobotSurface1, Wine. Seeds 120/121/122.
Distributions: iid, beta0.5, severe beta0.1, shifted (rare-class client
feature shift +0.25 clipped, as prior shifted protocol).
N=10, 2 malicious, K=924, lambda=1, authenticated counts. 96 tasks.
Conditions: honest; post-commit attacks moment_mimicry_stats,
labelflip_stats, class_targeted_stats; pre-commit labelflip descriptive.
Partition failures recorded, not replaced.
Cap 4000 CPU-s incl smoke, local VM only, thesis/Waqas untouched.

## Gates (all primary must pass for any claim; loose, realistic)
1. Shifted honest rejection/downweight: bypass shifted-client weight=1
   in >=95% attempted shifted cells (current combined expected ~0%).
2. Severe honest: bypass accuracy >= combined +0.30pp pooled severe,
   and >= oracle -0.50pp.
3. Post-commit attack: bypass pooled attack accuracy >= combined
   -0.30pp (no material loss from bypassing verified honest clients).
4. Honest iid/beta0.5: bypass >= combined -0.30pp.
5. Verification: honest accept >=99%, material post-commit tamper
   reject >=90% (Saqib loose tamper gate).
No tuning on these cells. Weak result visible either way.
No manuscript claim until verified pass + ChatGPT gate consult.
