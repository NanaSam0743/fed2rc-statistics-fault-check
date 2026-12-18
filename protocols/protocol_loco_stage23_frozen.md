# Fed2RC LOCO Stage 2 + Stage 3 — frozen protocol (2026-12-18, before outcomes)

Decision context, stated honestly: Stage 1 Candidate A (previous LOCO) did NOT
pass the original frozen gate (severe honest cost 0.56 > 0.50; joint-aware gain
+1.51 < 2.00 bar, though closure 87.5%). Stage 1b redesign was worse on severe
honest cost (0.76). On 2026-12-18 Saqib explicitly approved pursuing the
previous LOCO (Candidate A) anyway ("Previous LOCO aage le jao"). This protocol
therefore proceeds by Saqib's decision, not by gate pass. No gate is retroactively
changed, no threshold/score tuning, Candidate A exactly as Stage 1:
class-normalised excess (run10 definition), median/MAD z over eligible,
z>3 downweight 3/z, z>5 reject, final = min(existing base+joint, LOCO).
Candidate C soft arm reported secondary only, no selection.
Stage 3 runs regardless of Stage 2 outcome because (a) Saqib approved pursuing
and (b) this whole protocol incl. Stage 3 rule is frozen before Stage 2
outcomes and the method does not change between stages, so Stage 3 remains a
valid untouched confirmation. Verdicts per stage reported separately.
No paper edit/submit/contact/GitHub until results to Saqib. CPU, checkpoint
per dataset, resume, BLAS threads=1, at most 3 shards.

## Stage 2 — LOCO-aware attacker, development-24
- Same splits as Stage 1/diagnostic (run8.splits, DS2, N=10, K=924, lambda=1,
  seeds 0-4, IID/beta0.5/beta0.1, mal rng 6000+seed*100+20+10, 2 colluders).
- Condition: loco_smart only (honest/joint_smart/labelflip/combined_smart
  already measured on identical splits in Stage 1; not rerun).
- Attacker knows score, rule, thresholds, honest matrices/counts; own rows/
  labels; colludes; no test data. Selection: for each candidate (same
  construction both colluders) simulate exact full defence (feas+PSD, joint
  flags locked tol, combined_w, eligible, LOCO scores+rule), aggregate with
  LOCO-A weights, objective = trace(W'AhW)-2trace(W'Bh), W=normW(agg),
  Ah/Bh honest sums. Max objective, ties earliest. All objectives, sim mal
  weights (current+joint and LOCO-A), sim LOCO z, fallbacks recorded.
  Bounded candidate search, not globally optimal — stated wherever used.
- Candidates (51, frozen order in code CANDS2):
  (0) known joint-aware hard: hung_low, hung_notrue, hung_plausible,
      rot_plus_f0.5, rot_minus_f0.5 (run9 constructions).
  (i) ambiguous-only relabelling: Hungarian cost = honest-model score of
      assigned slot + beta*margin_i*1[assigned!=true], margin=top1-top2
      honest-model score, beta in {0.5,1,2,4}; plus soft alpha {0.25,0.5,
      0.75} toward beta=2 labels. Count-exact.
  (ii) low-leverage relabelling: h_i=z_i'(Ah+I)^-1 z_i, normalised by own
      median h; cost = score + beta*h_norm*1[flip], beta {0.25,0.5,1,2};
      plus soft alpha {0.25,0.5,0.75} toward beta=1 labels. Count-exact.
  (iii)+(v) loss-constrained / partial-credit soft B: B=(1-a)B_honest+
      a*B_target, a in {0.1,...,0.9}, targets hung_low, hung_plausible (18);
      plus a {0.25,0.5,0.75} toward rot_plus_f0.5 (3). Selection simulation
      lets attacker pick largest a staying under LOCO z line if damaging.
  (iv) synthetic bounded rows: run9 syn shiftplus {mean,bernoulli,clip0.1,
      clip0.3}, shiftminus {bernoulli,clip0.1}, nearest {bernoulli,clip0.1};
      plus majority-mean rows (mu of argmax honest-count class, tie lowest;
      {mean,bernoulli,clip0.1}) labelled with enrolled counts (10 total).
  Fallback: <2 present classes (relabelling/soft/syn-shift) -> honest stats
  for that client/candidate, recorded. RNGs deterministic from
  seed/dc/client/candidate index only (run9 formula; majority offset +500000
  in candidate index term to avoid collision, frozen in code).
- Methods identical splits: exact, current_joint, loco_A, loco_soft_C, krum,
  dnc, dnc_full, oracle. Baselines true faulty count; ours never.
- LOCO scores computed by Cholesky solves (scipy cho_factor/cho_solve),
  mathematically same definition as run10 loco_scores; verified against
  run10 on first split of each shard, max diff recorded. Same fast code in
  attacker simulation and final scoring.
- Stage 2 criteria (plan, exact): 5. loco_smart IID+non-IID A >= +1.00 vs
  current_joint AND oracle gap of A <= half current_joint oracle gap.
  6. Honest criteria 1/4 from Stage 1 (known: severe cost 0.56 fails 0.50;
  reported, not hidden). Severe loco_smart reported separately.

## Stage 3 — untouched confirmation
- Dataset rule (metadata/labels only, frozen before outcomes): UCR archive
  datasets never used in large12/development24/confirmatory21/joint15
  (72 used of 128), where all 15 exact N=10 partitions (seeds0-4 x
  IID/beta0.5/beta0.1, rng 5000+seed*10+dc, min client 5, 20000 cap)
  succeed. Take ALL qualifying; list + exclusions in
  metadata_loco_stage3_pool_shard*.json. If <10 qualify, fallback remaining
  UEA multivariate by same rule as separate band (plan) — decision recorded
  before outcomes if triggered. Small-client caveat stated.
- Conditions: honest, joint_smart (run9 47-candidate, unchanged),
  loco_smart (Stage 2 attacker unchanged). Same N/K/lambda/seeds/dists/RNGs,
  methods, endpoints as Stage 2. One run, no retuning after outcomes.
- Stage 3 success claim requires (plan): untouched IID+non-IID gain >=1.00
  vs current_joint under loco_smart, honest cost within criterion 1
  (<=0.30/0.30/0.50), no distribution A >0.50 below current_joint under
  loco_smart. Joint_smart/honest/severe/F1/detection/rates/runtime reported
  regardless. Dataset=unit, 5000-resample dataset bootstrap CIs rng 20261217.
- Related-variant caveat: qualifying names inspected only as names/metadata;
  any obvious variant of a used dataset flagged in report, sensitivity
  excluding it reported descriptively.

## Verification
Candidate count/labels asserted; count preservation asserted per candidate
construction (hard/soft class mass, synthetic counts); chosen-candidate sim
LOCO-A mal weights vs final recomputed weights max diff recorded (expect ~0);
row completeness asserted in analysis; split identity via identical RNG/code
path as Stage 1 (mal indices formula unchanged).

## Amendment 2026-12-18 before any Stage 2/3 outcome (metadata only)
Remaining UCR pool by train size (labels only): 29 datasets <50 train
(mathematically cannot have 10 clients of >=5), 13 in 50-99, 14 in 100-249,
none >=250. The 14 in 100-249 are exactly those excluded in joint Step 2+3
solely for partition failure; zero never-used datasets satisfy all-15-partitions
in 100-249, and 50-99 clients would be 5-9 samples with severe partitions
near-impossible. Stage 3 therefore uses ALL 14 never-used 100-249 datasets
(ECG200, FreezerRegularTrain, GestureMidAirD1/D2/D3, GunPointAgeSpan,
GunPointMaleVersusFemale, GunPointOldVersusYoung, Ham, PigAirwayPressure,
PigArtPressure, PigCVP, PowerCons, WormsTwoClass) with the pre-stated
partition-failure skip rule (as multivariate protocol): known failed
(seed,dist) cells from metadata9_untouched.json are skipped and recorded,
all other cells must partition successfully or are recorded+skipped.
Primary IID+non-IID paired gain uses datasets with both distributions
present (expected 8); per-distribution means use available datasets with n
reported; severe available for expected 12. Related-variant flags:
GestureMidAir trio, GunPoint trio, Pig trio are related sets; WormsTwoClass
is a variant of used Worms. Sensitivities: exclude WormsTwoClass; descriptive
grouping of trios. No UEA fallback (would need new downloads/licence checks
and separate band; UCR untouched set above is the confirmation).

## Speed amendment 2026-12-18 (no outcomes inspected; logs showed only split names/timing)
Attacker simulation caches eigendecomposition/PSD result for candidates whose
A is the client's own honest A (hard/soft/amb/lowlev families): joint rho/slack
recomputed from cached lam/Q with candidate B using run8 formulas verbatim;
PSD info reused (depends only on A). Objective normW via Cholesky.
Mathematically identical; verified vs run8.joint_stats/feas_psd on a debug
split (max diff recorded in report). No candidate/threshold/objective change.

## Numerical fix 2026-12-18 during Stage 3 (shard1 crash, no outcome change)
Soft-arm sigmoid math.exp(z-3) overflowed at huge z (GunPointOldVersusYoung
seed0 severe, joint_smart/honest defence computation). Replaced with stable
sigmoid (0 for z-3>700); Candidate A weights, attacker selection and all
other computation unchanged. Shard1 resumed from checkpoint; shards 0/2
continued original code and resume with fixed code only if they crash.
