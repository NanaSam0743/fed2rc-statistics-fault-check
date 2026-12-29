# Counts+privacy FRESH loose-gate run report (2026-12-28)

Saqib loose gates preregistered BEFORE execution on fresh cells:
material tamper detection >=90%, privacy aggregate rel error <1e-6
(+ honest accept >=99%, acc diff <=0.1pp, |share corr mean| <0.1,
share tamper >=90%). Previous remaining_full cells/gates untouched,
not retroactively loosened. Local VM only, 3 workers nice-10;
thesis/Waqas untouched. Nothing submitted/sent. No manuscript claim
added; parent must consult ChatGPT (8) before any manuscript claim
(browser unavailable to subagent).

## Verdict: BOTH PASS loose gates

### Panel 1 (seeds 90-92, 8 datasets, 96 tasks)
Only 24/96 attempted (Adiac, CricketY); 72 partition failures:
ArrowHead/Beef/CBF/Coffee/ECGFiveDays/FaceFour train sets too small
for N=10 min-5/client. Recorded, not replaced. CPU 202.3/2,000
incl. smoke.
Attempted cells: counts material detection 863/863 = 100%
(inflate/swap-material/replay/forged all 100%), honest accept
240/240; all-cells rate 863/960 = 89.9% (97 no-op swaps).
Privacy: max rel err 6.78e-9 (<1e-6), acc diff 0.00pp,
share corr mean -0.0012, tamper 480/480 = 100%.

### Panel 2 amendment (preregistered before execution; seeds 93-95)
6 fresh larger datasets (CricketZ, FiftyWords, InlineSkate, Crop,
SmallKitchenAppliances, UWaveGestureLibraryY), 72/72 attempted,
0 failures, CPU 136.4/2,000.
Counts: material detection 2,653/2,653 = 100% (every family 100%:
inflate 720/720, swap-material 493/493, replay 720/720,
forged 720/720), honest accept 720/720. Even all-cells rate
2,653/2,880 = 92.1% clears Saqib's 90 gate (227 no-op swaps).
Privacy: max rel err 7.90e-9 (<1e-6), mean 4.94e-9, acc diff
0.00pp, share corr mean +0.0012, tamper 1,440/1,440 = 100%.
Per-dataset material 100% on all 6.

## Boundaries (unchanged, stay visible)
Counts need trusted enrolment authority; compromised authority open.
Privacy is 3-party additive shares only, NOT full MPC/ZK; collusion
of all 3 share holders breaks privacy; no privacy-preserving claim
beyond this scope. Floor v2 not rerun (genuine UCR-negative).

Files: PREREGISTRATION.md (+panel-2 amendment), runner.py/runner2.py,
analyze.py/analyze2.py, result.json/result2.json, tasks/ tasks2/,
budget ledgers, smoke.json, worker logs.
