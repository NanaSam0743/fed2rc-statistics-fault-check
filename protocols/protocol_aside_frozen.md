# Fed2RC A-side consistency test — frozen amendment (before evaluating combined defence)
Frozen 2026-12-16 after Saqib 16:42 PKT approval ("A-side check add karke test karo"), before evaluating the combined defence on any condition. Local CPU only; no Kaggle/lab GPU/paid/private data; no drafting/contact/upload/submission. Nothing accepted/rejected/dropped; Saqib decides.

Explicit provenance: this redesign follows seeing the psd_smart failure (71.25 vs oracle 74.94; severe 66.62 vs 73.29) on the 24 phase-2 datasets. Those 24 are therefore DEVELOPMENT/REGRESSION evidence only in this run. Confirmatory evidence = all untouched UCR datasets with 250-399 train (size rule fixed here, counts from archive metadata only; never used in phase 1/2/must-do/PSD): Adiac, AllGestureWiimoteX/Y/Z, Computers, CricketX/Y/Z, EOGHorizontalSignal, EOGVerticalSignal, Earthquakes, LargeKitchenAppliances, MedicalImages, MiddlePhalanxTW, RefrigerationDevices, ScreenType, SemgHandGenderCh2, SmallKitchenAppliances, SyntheticControl, WordSynonyms, Yoga (21). No threshold/method change after seeing either set; no further redesign in this run whatever the new attacker does.

## The only method change: A-side correlation-profile consistency
Feasibility suite + PSD check (min eig < -1e-6*trace) + existing B conditional-outlier check/thresholds (z>3 downweight 3/z, z>5 reject, lambda=1, K=924) unchanged. Ours never gets true malicious count m (Krum/DnC/DnC-full do, as before).
- Applied only to clients passing feasibility+PSD, if >=5 such clients.
- Profile: off-diagonal Gram correlations r_ij = A_ij/sqrt(A_ii A_jj) (0 if either diagonal 0) on a fixed deterministic set of 8,192 off-diagonal pairs (rng 20261216, i<j, same for every client/dataset/condition; subsampling is for cost, stated). Correlation normalisation removes client size n and per-feature scale; diagonal/B are deliberately not re-used (already covered by feasibility/B check).
- Score_i = RMS distance of profile_i to the coordinatewise median profile of the OTHER feasible clients (leave-one-out robust centre, so a client cannot pull its own reference; median resists <50% colluders).
- Robust z exactly as the existing B check: z=(score-median scores)/(1.4826*MAD scores); z>5 reject (reason 'A_consistency_reject'), z>3 weight 3/z ('A_consistency_downweight'). Same a-priori thresholds as B, chosen before this run, not tuned. If MAD<=1e-12, no A flags.
- Combined weight = min(B-check weight, A-check weight); feasibility/PSD rejects stay 0. Reasons recorded.
- Difference from DnC-full: DnC is spectral filtering on centred flattened per-sample A+B coordinates, needs true m, always removes exactly m clients, gives no reason and no downweighting. This is a named, count-free consistency test on scale-free off-diagonal correlation structure only, with soft downweighting, layered after exact feasibility/PSD and beside the class-conditional B check; it removes nobody when all clients are consistent.
- Known risk stated pre-run: honest non-IID/severe clients have different class mixes and small n, so correlation profiles genuinely differ; honest false flags/cost are the key judgement, reported however bad.

## Conditions (both dataset sets, identical protocol)
N=10, K=924, seeds 0-4, deterministic offsets exactly as run4/run5 (partition 5000+seed*10+dc, malicious 6000+seed*100+frac*100+10, attack 7000+...), min client 5.
- IID + non-IID (beta=0.5): honest; 20% scale, gaussian, labelflip, partial50, stealth25, selfreported (main six); boundary_eff; A_rank1; A_anti; psd_smart (run5 attacker vs PSD defence, unchanged); combined_smart (new, below).
- Severe (beta=0.1): honest, boundary_eff, A_rank1, A_anti, psd_smart, combined_smart (20%).
Methods on identical clients: exact, Krum, DnC, DnC-full (run4 implementations, true m; honest m=max(1,round(.2N)) as run4), ours_psd (previous), aside_only ablation (feasibility+PSD+A check, no B check), combined, oracle.

## New defence-aware attacker (combined_smart, 20%, colluding)
Knows A check incl. pair set/thresholds, PSD, B check, all honest A/B/counts, own data; no test data. B = run4 boundary_eff flipped B (or honest where stated). Candidates (all PSD + feasibility-passing by construction; final chosen gets the actual PSD/feasibility checks):
1. honest A + boundary B (selection floor)
2. Interpolations A(t)=(1-t)*A_honest + t*A_fake, t in {.25,.5,.75,1}, for A_fake in {diag(s), signed rank-1 diag=s targeting discriminative direction, amplified honest A (diag=s), sign-congruence of honest A} (run5 constructions), + boundary B
3. In-hull correlation copies: another honest client's correlation structure with own diagonal (congruence rescale), and pooled-honest (sum of honest A) correlation with own diagonal, + boundary B
4. diag(s) + honest B; signed rank-1 diag=s + honest B
Selection: simulates the exact combined defence (PSD skipped in simulation only because candidates are PSD by construction; A/B/feasibility logic exact), aggregates, solves, column-normalises W as server, picks candidate maximising honest-training one-hot MSE proxy from honest statistics alone. Chosen candidate + objectives recorded. Strong adaptive family, not a proof of optimal attack.

## Runtime / metrics / interpretation
Record A-check time per aggregation and PSD eigvalsh times (actual uncached checks; unchanged honest matrices cached within split for experiment efficiency only). Accuracy + Macro-F1; dataset-cluster bootstrap 95% CIs/wins (combined vs ours_psd, DnC, DnC-full, Krum, oracle), separately for development 24 and confirmatory 21; honest false rejects/downweights by reason and cost vs exact (IID/non-IID/severe); detection/mean malicious weight; combined_smart chosen counts and damage. Judged jointly: (a) honest different clients not materially punished, (b) psd_smart hole closed or not, (c) main-six retention, (d) combined_smart damage plainly, (e) confirmatory set is the headline for the redesigned method. Remaining limits carried: 40% small IID clients, severe boundary partial, no secure aggregation, UCR only, baseline adaptations, PSD O(K^3), subsampled pairs. No test tuning/cherry-picking/hidden failures.
