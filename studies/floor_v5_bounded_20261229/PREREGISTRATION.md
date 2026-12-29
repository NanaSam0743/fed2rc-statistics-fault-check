# Floor v5 bounded-influence preregistration (2026-12-29, before execution)

Task from Saqib: solve old floor joint-smart gap if possible.
Old gap: Stage C joint_smart floor 72.61 vs hard removal 73.75
(-1.14pp). Floor v2/v3/v4 all failed fresh gates; old flat floor
best in fresh panels, worse in Stage C. No tuning on old cells.

## Design v5 (frozen)
Bounded-influence floor. Compute W_hard (C0 weights w) and W_old
(eligible ? max(w,0.25) : 0). Interpolation alpha =
min(1, 0.10 * ||W_hard||_F / ||W_old - W_hard||_F).
w_v5 = w_hard + alpha * (w_old - w_hard).
Rationale: joint-smart attacker floored back in moves the solution
a lot, so alpha shrinks toward hard; small honest rescue moves
pass nearly whole. Tau=0.10 fixed before seeing outcomes.

## Cells (fresh)
8 UCR datasets not in floor v2/v3/v4 or severe/shifted panels:
AllGestureWiimoteY, DistalPhalanxTW, FreezerRegularTrain,
GestureMidAirD2, InsectEPGRegularTrain, MiddlePhalanxOutlineCorrect,
SemgHandSubjectCh2, UWaveGestureLibraryZ.
Seeds 140-142, iid/noniid beta0.5/severe beta0.1/shifted, N=10,
2 malicious. 96 tasks. Conditions: honest, moment_mimicry_stats
(joint-smart proxy), labelflip_stats, class_targeted_stats.
Cap 4,000 CPU-s incl smoke, local VM 3 workers nice-10,
thesis/Waqas untouched. Partition failures recorded, not replaced.

## Gates (same strictness as v3/v4, not loosened)
1. v5 pooled attack >= old floor + 0.30pp
2. v5 pooled attack >= hard + 0.30pp
3. v5 honest >= hard honest - 0.50pp
4. v5 honest >= old honest - 0.50pp
All four must pass. No manuscript claim until verified pass.
Weak result stays visible either way.
