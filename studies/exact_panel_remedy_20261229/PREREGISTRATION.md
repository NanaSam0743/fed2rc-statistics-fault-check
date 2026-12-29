# Exact-panel remedy check preregistration (2026-12-29)

Scope: only the four remaining weak results. No scope/future/dropout work.
Gate owner: assistant (not user-set). Cap 4,000 CPU-s total incl. smoke
(~28 CPU-s spent). Local VM, 3 workers, thesis/Waqas untouched, nothing
submitted/sent, no manuscript edit until results reported.

## Targets
1. Full adaptive (combined_smart) confirmatory panel: statistical 64.41%,
   detection 11.0% (21 datasets, seeds 0-4, IID+non-IID pooled).
2. Severe adaptive same panel: statistical 57.78% (severe only).
3. Severe LOCO full untouched panel incl. Pig trio: -6.04 vs base+joint,
   honest cost 5.72.
4. Downweight floor panel-dependent (v2-v6 failed; no rerun of those).

## Remedy arm
PBSS verification + verified-bypass + authenticated enrolment counts:
submitted A/B/counts recomputed from committed assigned records;
verified client weight 1, verification failure weight 0. Counts in the
combined_smart attack are unchanged from enrolment, so the count check
passes and A/B recomputation is the operative check. This is a
same-panel remedy check, not fresh confirmatory evidence, except the
fresh-panel arm below.

## Design
A. Exact panel (targets 1-2), all 315 cells from stored run6 rows
   (results6_shard*.json): exact sum, statistical combined, and
   honest-exclusion accuracy. Remedy accuracy equals honest-exclusion
   accuracy iff every malicious submission is materially different from
   its committed statistics and every honest submission verifies.
   Chosen attack candidates are recorded per cell; all chosen candidates
   fabricate A (pooled_corr/other_corr/amplified/diag_s), so materiality
   is expected but must be verified live (B).
B. Live verification subset: 21 confirmatory datasets, seed 0, IID and
   severe (42 tasks): rerun partition/features/combined_smart attack,
   PBSS-verify every client, arms exact/statistical/remedy, record
   material rejection, honest false rejection, accuracy. Partition
   failures recorded, not replaced.
C. Fresh panel (claim-grade): 8 larger datasets (Adiac, CricketZ,
   FiftyWords, InlineSkate, MedicalImages, SwedishLeaf,
   UWaveGestureLibraryY, Crop), fresh seed 160, IID and severe,
   combined_smart (16 tasks), same arms/gates.
D. Severe LOCO (target 3): Pig trio + GestureMidAirD1 (many-class),
   seeds 0-2, severe, honest and label-flip (24 tasks): arms exact
   honest, statistical base+joint+LOCO (defence_weights), remedy
   verified-bypass. Honest cost = exact honest minus arm honest.
E. Floor (target 4), new-information design only: partial verification.
   Fresh seeds 161-162, 8 datasets in C, IID+severe, label flip
   (32 tasks). A preregistered random half of clients is PBSS-verified
   (verified honest weight 1, verified tamper weight 0); unverified
   clients get statistical weights. Arms: hard (statistical weights for
   all, no verification), old floor (statistical weights for all,
   eligible min 0.25, no verification), verification-aware floor
   (verified clients bypass: honest 1, tamper 0; unverified eligible
   statistical weight floored at 0.25).

## Gates (assistant-set, realistic)
G1 remedy accuracy >= statistical +2.0 points, full adaptive (A and C).
G2 remedy accuracy >= statistical +2.0 points, severe adaptive (A and C).
G3 material tamper rejection >=90% (B and C).
G4 honest false rejection <=5% (B, C, D).
G5 severe honest cost <=1.0 point vs exact honest (D remedy arm).
G6 floor: verification-aware >= old floor +0.30 and >= hard +0.30
   pooled attack accuracy (E); otherwise floor stays panel-dependent.

Budget ledger stops launching new tasks at 4,000 CPU-s; unrun tasks
reported as cap-stopped, not replaced.

## Amendment (before rerun of failed tasks, 2026-12-29)
D/E tasks failed on a code bug (joint tolerance dict not loaded) and
Crop verification failed honest clients: submitted statistics are
float32-accumulated, honest recomputation rel. diff up to 7.3e-8,
above the 1e-8 PBSS tolerance, while malicious rel. diff min observed
0.0115. Remedy verification tolerance for this check is therefore
1e-6 (four orders below malicious separation). Only failed tasks
rerun; B/C completed tasks unchanged (their honest rel. diffs were
below 1e-8 except Crop severe, rerun too). Failed-task CPU was not
ledgered; 600 CPU-s added as a conservative estimate.
