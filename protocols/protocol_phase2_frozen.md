# Fed2RC phase 2 frozen amendment (before phase-2 test evaluation)
Saqib 16 Dec 2026 02:19 PKT approved continuing Fed2RC experiments toward conference-defensible evidence. Phase 1 reported exactly as frozen (gate +3 failed: +0.90 over Krum; ours near oracle, honest exactness preserved). No threshold/method tuning from phase-1 test: ours identical thresholds.

Confirmatory untouched datasets: all 24 UCR datasets with 400-999 train not in phase 1 (ChlorineConcentration, DistalPhalanxOutlineAgeGroup/Correct, DistalPhalanxTW, ECG5000, EthanolLevel, FaceAll, FiftyWords, MiddlePhalanxOutlineAgeGroup/Correct, MixedShapesRegularTrain, PLAID, ProximalPhalanxOutlineAgeGroup/Correct, ProximalPhalanxTW, SemgHandMovementCh2, SemgHandSubjectCh2, ShapesAll, Strawberry, SwedishLeaf, UWaveGestureLibraryAll/X/Y/Z). N=10 clients, K=924, seeds 0-4, IID + Dirichlet beta=0.5 (min client 5, redraw), plus beta=0.1 severe non-IID for honest+labelflip20 only. Lambda=1.

Conditions: honest; 20% scale x20, gaussian, labelflip, partial-flip 50% of malicious labels, stealth-flip 25%, self-reported-count attack (claims 5n and 5x class counts, sends 5x label-flipped A/B — feasible under claimed counts); 30% labelflip. Feasible attackers = labelflip/partial/stealth/self-reported (internally consistent statistics).

Methods: exact, clipping, normalisation (mean of A_i/n_i,B_i/n_i x total n — destroys sample weighting), multi-Krum-like keep 80%, ours (unchanged), feasibility-only ablation, outlier-only ablation, oracle. Median not repeated (phase 1: coordinate median breaks PSD/consistency, 35% acc).

Judged jointly: attack accuracy/Macro-F1, honest non-IID cost vs exact, honest false flags/reasons, detection, dataset-cluster CIs, runtime. No cherry-picking; all datasets/attacks reported. Claim strong only if ours near oracle under feasible attacks while honest cost/false flags clearly below Krum/normalisation; otherwise say plainly.

## Phase 3 frozen amendment (before phase-3 evaluation)
Adaptive attackers, same 24 datasets/N=10/seeds/distributions/method thresholds, 20%: mimic50 and mimic25 (B = honest + alpha*(label-flipped-honest), alpha .5/.25, A honest — attacker shrinks deviation to evade outlier check), closest-class-swap (swap labels of two classes with closest conditional means in malicious client). Same baselines. All results reported.
