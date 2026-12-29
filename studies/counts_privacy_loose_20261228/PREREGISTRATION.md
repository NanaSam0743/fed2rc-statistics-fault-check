# Counts+privacy FRESH loose-gate run preregistration (2026-12-28)

Saqib instruction: fresh run start karo loose gate se. Tamper gate 90
(Saqib), privacy numeric gate 1e-6. Gates frozen BEFORE execution on
fresh cells; previous remaining_full results (seeds 80-82) are NOT
reused and their gates are not retroactively loosened.
Local VM only; thesis/Waqas untouched; no submission/send.
Manuscript claim only if verified pass AND parent consults ChatGPT (8)
(browser unavailable to subagent). Fail reported exact.

## Frozen cells
8 UCR datasets not in PBSS confirmatory panel and not in
remaining_full panel: Adiac, ArrowHead, Beef, CBF, Coffee, CricketY,
ECGFiveDays, FaceFour. Fresh seeds 90, 91, 92.
Distributions iid, beta=0.5, beta=0.1 severe, shifted (beta=0.5 +
honest minority features +0.25 clipped [0,1]). N=10, K=924.
96 split tasks. Partition failures recorded, not replaced.
Smoke: Computers seed 98 (non-confirmatory), counts to cap.
Hard cap 2,000 CPU-s incl. smoke, atomic budget ledger, 3 workers nice-10.
Machinery reused from pbss_confirmatory (prepare/stats_of) and
remaining_full counts/privacy study code, unchanged except cells/gates.
Floor study NOT rerun (genuine UCR-negative, closed).

## Study 1: authenticated counts (HMAC enrolment manifest)
Manifest binds (dataset, seed, dist, client, n, class counts, nonce)
via HMAC-SHA256, authority key simulation. Tamper families per client:
count inflation (+50%), class-count swap (first<->last), replay from
another seed, forged key.
Material cell = presented manifest bytes differ from honest manifest
(e.g. swap where first==last class count is a no-op, excluded from
primary denominator, reported descriptively).
Gates (loose, Saqib): material tamper detection >=90% overall;
honest accept >=99%. Per-family material rates reported.
Boundary: trusted enrolment authority required; compromised
authority not solved.

## Study 2: privacy secure validation (3-party additive shares)
Each client's A,B split into 3 additive shares (random scale = std of
matrix entries); HMAC per share; tamper = +1% Frobenius perturbation
of one share without MAC update (material by construction).
Gates (loose): aggregate relative error max <1e-6; accuracy from
shared aggregate within 0.1pp of plaintext; pooled single-share
correlation |mean| <0.1; share tamper detection >=90%.
Boundary: NOT full MPC/ZK; collusion of all 3 share holders breaks
privacy; no privacy-preserving claim beyond additive-share scope.

## Amendment panel 2 (preregistered before panel-2 execution)
Panel 1 executed: 96 tasks, only 24 attempted (Adiac, CricketY);
72 partition failures because 6 chosen datasets have train sets too
small for N=10, min 5/client (recorded, not replaced in panel 1).
Panel 1 attempted-cell gates passed but 2-dataset coverage is too
thin for a paper claim. Panel 2 (fresh, same loose gates, same code):
CricketZ, FiftyWords, InlineSkate, Crop, SmallKitchenAppliances,
UWaveGestureLibraryY; fresh seeds 93, 94, 95; same 4 distributions;
72 tasks; cap +2,000 CPU-s. Panel 2 verdict reported separately;
panel 1 failures stay disclosed. No gate change.
