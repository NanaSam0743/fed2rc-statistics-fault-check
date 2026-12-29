# Floor v5 bounded-influence report (2026-12-29): EXECUTED, FAIL

Verdict: **FAIL preregistered gates.** No manuscript claim. Weak
result visible. Nothing submitted/sent. Thesis/Waqas untouched
(local VM, 3 workers nice-10).

Design: bounded-influence floor, alpha =
min(1, 0.10*||W_hard||_F/||W_old-W_hard||_F),
w_v5 = w_hard + alpha*(w_old-w_hard). Fresh 8 UCR datasets,
seeds 140-142, 96 tasks, 85 attempted, 11 partition failures
recorded not replaced. CPU 2,310.2/4,000 incl smoke.

Pooled attack (moment_mimicry+labelflip+class_targeted, %):
hard 76.99, old floor 77.23, v5 77.12, oracle 76.39.
- v5-old = -0.11pp (gate >=+0.30 FAIL)
- v5-hard = +0.13pp (gate >=+0.30 FAIL)
Honest: hard 78.45, old 78.73, v5 78.64 (both honest gates pass).
Alpha mean 0.83, min 0.17, =1 in 57.6% of conditions.

Meaning: bounding floor influence only interpolates between hard
and old floor; it does not beat either. Old flat floor again best
arm in this fresh panel (as in remaining_full, v3, v4 panels),
while Stage C joint_smart remains the panel where it lost to hard
(72.61 vs 73.75). Floor remains panel-dependent; v5 does not
solve the old joint-smart gap. No tuning on these cells.
