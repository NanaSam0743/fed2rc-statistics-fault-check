# Exact-panel remedy check report (2026-12-29)
Preregistered in PREREGISTRATION.md (+1 amendment: verification tol
1e-6, joint-tolerance bug fix, failed tasks rerun). Gates assistant-set.
114/114 tasks attempted, 0 partition failures, CPU 2,491/4,000 incl.
smoke and 600 estimated failed-task CPU. Thesis/Waqas untouched,
nothing submitted/sent, no manuscript edit.

Remedy: PBSS verification + verified-bypass + authenticated counts
(verified weight 1, failure weight 0). Same-panel check, not fresh
confirmatory evidence, except arm C (fresh seed 160).

## Targets 1-2: full / severe adaptive (combined_smart)
Exact panel, all 315 stored cells (21 datasets, seeds 0-4):
- IID+non-IID: exact 64.06, statistical 64.41 (detection 46/420 =
  11.0%), remedy = honest-exclusion 67.30 (+2.89). G1 PASS.
- Severe: exact 56.67, statistical 57.78, remedy 66.20 (+8.42).
  G2 PASS.
Materiality verified live (arm B, 21 datasets seed 0 IID+severe):
malicious rejected 84/84, honest false rejection 0/336. G3/G4 PASS.
Live subset accuracy: IID exact 62.43 / stat 62.58 / remedy 67.26;
severe 60.87 / 61.78 / 67.00.
Fresh panel (arm C, 8 datasets, seed 160): IID exact 70.34 / stat
70.56 / remedy 71.59 (+1.03, G1 FAIL on fresh IID: attack damage was
small there); severe 59.88 / 59.80 / 68.50 (+8.70, G2 PASS).
Malicious rejected 32/32, honest false rejection 0/128.

## Target 3: severe LOCO incl. Pig trio
Many-class severe (Pig trio + GestureMidAirD1, seeds 0-2, 12 cells):
honest exact 60.06, statistical base+joint+LOCO 43.76 (cost 16.30,
Pig-driven: PigArtPressure 89.42 vs 59.62, PigCVP 64.74 vs 37.82,
PigAirwayPressure 20.19 vs 11.70, Gesture 65.90 vs 65.90),
remedy verified-bypass 60.06 (cost 0.00). G5 PASS, G4 PASS (0 honest
rejected). Label-flip severe: exact 45.42, statistical 33.65,
remedy 49.45 (+15.80 vs statistical).

## Target 4: floor
Partial-verification design (arm E, fresh seeds 161-162, 8 datasets,
IID+severe, label flip, 32 cells): hard 69.77, old floor 69.77,
verification-aware floor 69.88 (+0.11 vs both). G6 FAIL (gate +0.30).
Floor remains panel-dependent unsolved; full verification remedy on
same cells 70.20. No v2-v6 design rerun.

## Verdict
Solved under PBSS/trusted-assignment assumptions: full adaptive,
severe adaptive, severe LOCO honest cost. Not solved: floor.
Fresh IID adaptive gain +1.03 is below the +2 gate because statistical
damage there was already small; exact-panel and severe gains pass.
