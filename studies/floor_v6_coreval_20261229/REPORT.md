# Floor v6 core-validated report (2026-12-29): EXECUTED, FAIL

Verdict: **FAIL preregistered gates.** No manuscript claim. Weak
result visible. Nothing submitted/sent. Thesis/Waqas untouched
(local VM, 3 workers nice-10).

Design: core-validated floor-level selection among hard /
eligible floor 0.25 / 0.50 / 0.75, chosen per condition by
trusted-core (w>=0.75) sufficient-statistic ridge loss, fallback
old floor if <3 core. Fresh 8 UCR datasets (Adiac, EthanolLevel,
FiftyWords, InlineSkate, MedicalImages, SwedishLeaf, Symbols,
UWaveGestureLibraryY), seeds 150-152, 96 tasks, 84 attempted,
12 partition failures (Symbols all 12) recorded not replaced.
CPU 1,672.1/4,000 incl smoke. Note: service restart killed
workers once at 14/96; 3 orphan claims cleared and same frozen
tasks resumed, partial CPU of interrupted attempts uncounted.

Pooled attack (moment_mimicry+labelflip+class_targeted, %):
hard 64.48, old floor 65.16, v6 64.60, oracle 64.82.
- v6-old = -0.56pp (gate >=+0.30 FAIL)
- v6-hard = +0.13pp (gate >=+0.30 FAIL)
Honest: hard 68.15, old 68.43, v6 68.17 (honest gates pass:
v6-hard +0.02, v6-old -0.26, both within 0.50).
Chosen candidate over 336 conditions: hard 289, f75 30, f25 12,
f50 5. v6-old negative on all 7 attempted datasets (worst
FiftyWords -2.15).

Meaning: core loss does not value the floor's rescue; selector
mostly picks hard removal and gives back the old floor's gain.
Old flat floor again best arm in this fresh panel (+0.68 vs hard
attack, +0.28 honest), as in remaining_full/v3/v4/v5 panels,
while Stage C joint_smart remains where it lost (72.61 vs
73.75). Floor remains panel-dependent; v6 does not solve it.
v2-v6 all failed. No tuning on these cells.
