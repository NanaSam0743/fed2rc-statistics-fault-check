# Fed2RC non-UCR cross-silo-style study preregistration (2026-12-28, ~08:05 PKT)

Written BEFORE any panel outcome of this experiment. Only metadata
(n, d, class counts, missingness, licence) of candidate datasets was
inspected to freeze eligibility; no model/defence accuracy was looked
at. ChatGPT(7) GO 28 Dec 07:58 PKT (score context 8.5/10 top-tier
readiness estimate; submission HOLD; score is not a gate and no score
claim is made from this run alone). Saqib authorisation: try until
pass, no permission needed; NO submission/send/upload, manuscript NOT
edited, weak results kept, claims only verified pass, thesis/Waqas
untouched (LOCAL only, no lab SSH, nice-10, 1 thread).
Prior context (not re-litigated): PBSS confirmatory PASS 948/948;
PBSS+Fed2RC integration PASS 12/12; expanded PBSS+SAC integration
PASS 10/10 gates, 128 UCR splits, 4,100.49/6,000 CPU-s, SAC
+1.547pp post-commit / +1.733pp precommit vs INTEGRATED. All prior
panels were UCR time series with MiniRocket K=924 features in [0,1].
This study asks whether the same pipeline (PBSS commitment gate ->
Fed2RC C0 -> audit; INTEGRATED+SAC registered-manifest salvage)
holds on non-UCR tabular/image/signal data in a simulated
cross-silo-style partition. It is NOT a real deployment: single
machine simulation, simulated silos, no network, no real institutions.

## Execution / budget
Local single worker, nice-10, 1 thread, venv a local venv (recreate from requirements.txt)
(scikit-learn 1.9.1 / numpy 1.26.4 / scipy 1.17.1, same as prior
integration). Hard cap 6,000 CPU-s total including synthetic smoke.
Atomic flock ledger, reservation 30 CPU-s/task; a task is not claimed
if reservation would exceed cap (completeness then fails honestly,
reported exact). Checkpoint per task (out/tasks/<id>.json, atomic
replace), resume-safe: completed task files are never rerun. First
task (synthetic + first panel split) verified before the full run.
Budget ladder chosen ONLY from synthetic smoke CPU (non-panel:
standardized-normal synthetic d=64, C=10, full context set, plus
leaf enrolment of 16,000x16 synthetic rows) before panel outcomes.
Smoke estimates one worst-case split-equivalent s_smoke; projected
Level-A total = 300 * s_smoke.
- projected <= 3,000: Level A = 12 datasets x seeds 80-84 x 5 dists
  = 300 splits + synthetic.
- 3,000 < projected <= 4,500: Level B = 12 x seeds 80-83 x 5 = 240
  splits + synthetic.
- projected > 4,500: Level C = 12 x seeds 80-82 x 5 = 180 splits +
  synthetic (ledger cap guard still applies; completeness failure
  reported exact if cap stops tasks).
No distribution or dataset dropped at any level; only seed count
changes. Partition failures (if any) recorded, not replaced;
completeness = tasks executed / tasks in chosen level + synthetic.

## Datasets (frozen; none used in any prior PBSS/integration panel)
Eligibility frozen before outcomes: public dataset, all-numeric
features, 150 <= n, 4 <= d <= 64, 2 <= classes <= 26, min class
count >= 40, no NaN, no known missing-value encoding, no
categorical-coded attributes. Candidates checked by metadata only:
sklearn bundled iris/wine/breast_cancer/digits (local, no download)
and OpenML sonar/ionosphere/spambase/vehicle/segment/magic/
pendigits/letter/glass/heart-statlog/satimage/waveform-5000/
optdigits/diabetes. Exclusions (metadata reasons only, before
outcomes): glass (min class 9 < 40), magic (no active OpenML
dataset of that name found), diabetes/Pima (zero-coded missing
values), heart-statlog (categorical-coded attributes),
waveform-5000 and optdigits (eligible but not selected: waveform is
synthetic-generated and optdigits duplicates the digits domain;
selection was by domain/source diversity, not performance).
Panel (12; n, d, classes, min/max class from metadata check):
bundled (scikit-learn, BSD; UCI origins): iris 150x4 C3 (botany),
wine 178x13 C3 (chemistry), breast_cancer 569x30 C2 (biomedical),
digits 1797x64 C10 (handwriting image). OpenML version 1, licence
"Public", fetched by data_id (cached locally after metadata check):
sonar id40 208x60 C2 (radar signal), ionosphere id59 351x34 C2
(atmospheric radar), spambase id44 4601x57 C2 (email text features),
vehicle id54 846x18 C4 (vehicle silhouette image), segment id36
2310x19 C7 (image segmentation), pendigits id32 10992x16 C10
(handwriting), letter id6 20000x16 C26 (OCR letter image),
satimage id182 6430x36 C6 (remote sensing). Domains >= 8 distinct.
Limitation stated plainly: four datasets are small bundled sets
(n<=569 for three of them); digits/pendigits/letter are related
handwriting/OCR domains; vehicle/segment/satimage are image-derived.
No dataset was selected or excluded based on defence performance.

## Feature map / stratum (distinct from prior; stated plainly)
Raw standardized features, NO MiniRocket, NO K=924 pooling, features
NOT in [0,1]. Per split: stratified 80/20 train/test (seed stream
below); standardization mean/std from train fold only, frozen,
applied to test; std floor 1e-12 (constant train feature -> std 1,
feature 0 after centering; count recorded per split). Labels encoded
0..C-1 by sorted unique label. Client sufficient statistics
A = Z'Z (d x d), B = Z'Y (d x C), n, class counts, exactly as prior
stats_of. Ridge lambda=1, W = solve((A+A')/2 + lambda I_d, B),
prediction argmax Z_test W, no intercept (same as prior protocol;
class prior not modelled, stated as limitation). PBSS tol 1e-8,
fuller leaf binding PBSS-LEAF-v2 / PBSS-ROOT-v2, authenticated
counts, N=10 clients, 2 malicious.

## C0 dimension/domain audit (checked in code before preregistration)
defence_weights (run14_loco_stage23) and components accept
K_expected; prior calls omitted it, defaulting Kx=924. Here every
call passes K_expected=d, C_expected=C (feas_psd, joint_stats,
defence_weights). Dimension-agnostic parts used unchanged:
input validation (validate.py, given K=d), asymmetry, cauchy_A, PSD
check, joint_range (rho), joint_slack, A-consistency profile
(run6.profile uses all off-diagonal pairs when d != 924 instead of
the 8,192 sampled pairs at 924; deterministic, stated), conditional
outlier (ours_w score scale 1/sqrt(924) is a uniform constant, z
scores invariant), LOCO scores/weights, joint tolerances
tol_range=10 / tol_slack=0.02 unchanged (calibrated on MiniRocket
honest data; transfer is part of what is tested, not retuned).
Parts that assume MiniRocket features in [0,1] and are therefore
INVALID for standardized raw features (honest Z has negative entries;
B=Z'Y entries are negative and can exceed counts; diag(A)~n):
feasibility diag_bound, B_bound, B_consistency (run.py feasibility)
and joint bound_flag -> joint_Bcount (run8_joint.bound_flag).
Preregistered adapter C0*: feas_psd and joint_stats are computed by
the original functions, then exactly those four [0,1]-domain reason
codes are removed (feas reasons filtered; joint bound_flag set False
in the bound copy passed to defence_weights), with original codes
recorded per client for reporting. No other change: thresholds,
weights rule, LOCO, tolerances identical. This is a declared method
variant for a different feature domain, not a silent change; claims
must say C0* (domain-adapted), not unmodified C0. Diagnostic: the
unmodified-C0 hard-rejection rate on honest clients (any of the four
domain codes, and each code separately) is reported prominently as
the portability boundary. If C0* produces an empty aggregate (all
weights 0) in any eval, that eval is recorded as arm failure with
acc=None (no fallback aggregate invented); empty-aggregate count is
reported and any empty honest-context aggregate fails gate 9.

## Partitioning (simulated cross-silo style; y/sizes only)
Fresh seeds 80-84. Train fold partitioned into N=10 silos:
- iid: per-class equal stratified split, shuffled.
- noniid: per-class Dirichlet(beta=0.5) allocation, exact counts by
  largest remainder.
- severe: per-class Dirichlet(beta=0.1).
- quantity_label: quantity weights q ~ Dirichlet(0.5) over clients
  (normalised mean 1); per-class allocation probabilities from
  Dirichlet(0.5 * 10 * q) (label skew beta=0.5 modulated by silo
  size), exact counts by largest remainder.
- shifted: noniid beta=0.5 partition, then the honest
  minority-heaviest client (max rare-class share, malicious excluded)
  has all features +0.5 (standard-deviation units, no clipping)
  BEFORE commitment/registration.
Min-silo repair (outcome-independent, y/sizes only): while any silo
has < max(5, floor(0.02*n_train)) records, move one uniformly chosen
record from the largest silo to the smallest (rng stream below).
Realised client sizes and class-count matrix recorded per split;
repair moves counted. Malicious: 2 of 10 by rng stream. RNG streams
deterministic from (dataset index, seed, dist code); exact formulas
in experiment.py and frozen by this preregistration's code version.

## Pipeline / arms (reuse documented; no copy-paste divergence)
Imported unchanged from pbss_integration_20261228/integration.py:
merkle, leaf_hash, manifest, stats_of, stats_hash, verify, enrol,
aggregate, agg_hash, AuditBindingError. Imported unchanged from
pbss_sac_integration_20261228/experiment.py: canon, sign_manifest,
manifest_fields, sig_ok, sac_verify (HMAC-SHA256 source manifest,
key client does not hold; symmetric source-server key, weaker than
Ed25519, labelled as prior). NOT reused (K=924/[0,1] assumptions):
INT.model_W, INT.solve_acc, INT.replay_from_audit, INT.tamper,
INT.prepare, INT.synthetic, EXP.evaluate2, EXP.replay_sac,
EXP.c0_weights2; d-aware equivalents written here (model_W_d,
solve_acc_d, replay_d, replay_sac_d, tamper_d, prepare_nonucr,
synthetic_nonucr, evaluate_nonucr, c0star_weights) with identical
semantics otherwise. Enrolment commitment + SAC registration before
statistics; submission -> PBSS gate -> C0* -> weighted aggregate ->
audit log -> replay, as prior. Arms: undefended (uniform 1),
C0* (defence_weights wA over all 10 submitted), PBSS alone (uniform
accepted), INTEGRATED (PBSS gate, then C0* over accepted subset
only, rejected weight exactly 0), INTEGRATED+SAC (SAC verification
vs registered manifest; on failure logged registered-manifest
salvage with auditor-recomputed Stats(registered signed records),
then C0* over effective 10), oracle (uniform honest). Exact-hash
C0* weight caching only (identical stats/base/id tuples; hits
logged). Failure semantics as prior: client tamper/forgery ->
per-client rejection (INTEGRATED) or rejection+logged salvage
(SAC); verification/audit/registry binding failure -> aggregation
REFUSES (raises), no fallback, no silent set change.

## Contexts per split (same families, adapted to standardized stats)
1 honest. 2-7 post-commit material families: pair_gram_perm (B
columns permuted), scale (A,B x4), gaussian (symmetric Gaussian
perturbation, relative norm 0.1, d-aware), labelflip_stats (rare/
majority B columns swapped), class_targeted_stats (rare B column =
majority), moment_mimicry_stats (B shifted toward next-class means,
no [0,1] clipping). 8 precommit_poison / SAC (a): rare->majority
label flip before PBSS self-commitment (PBSS accept expected,
boundary); SAC presented manifest forged (root/counts changed,
stale HMAC) -> reject+salvage. 9 SAC (b) substitution: features
+1.0 sd, majority->rare labels, self-committed; manifest signed with
attacker key -> reject+salvage. 10 SAC (d) count inflation:
submitted = 2x honest + poison stats, counts inflated, genuine
manifest -> reject+salvage. 11 SAC (f) omission: rare-class records
dropped, genuine manifest -> reject+salvage. 12 SAC (c1) replay
other client: donor manifest+stats -> reject+salvage. 13 mixed:
mal[0] post-commit scale + mal[1] precommit poison (SAC forged).
14 compromised source (boundary): collector validly signs/registers
poisoned batch; SAC accept expected, reported exact, NOT success,
NOT gated. 15 SAC (g) duplicate resubmission (verification-only):
first accept, second replay_seen. Rare/majority from train class
counts (rare = smallest class with >=5 train records). Materiality:
rel_diff(submitted, committed/registered Stats) > 1e-8 OR n/counts
differ; no-op cells separate, excluded from realised denominators
(conformance-labelled). Duplicate denominator = all malicious cells.

## Estimands
Accuracy per arm per context; paired 95% CIs (mean +/- 1.96*SE paired
differences; Wilson for proportions), breakdowns by dataset/seed/
family/regime (distribution) for detection/rejection and headline
contrasts. Secondary: INTEGRATED-C0*, INTEGRATED+SAC-INTEGRATED,
INTEGRATED+SAC-C0* on honest / pooled post-commit / precommit;
honest cost C0* vs PBSS-alone; shifted client final weight and
rejection; minority (rare) class accuracy per arm; overhead timing
per stage (commit+sign, verify, aggregate incl C0*), cache hits;
unmodified-C0 domain-code diagnostic; client size/class-count
summaries per regime.

## Primary gates (pooled chosen level; breakdowns reported)
1 Completeness 100% of chosen level + synthetic; CPU <= 6,000 incl
  smoke.
2 Zero rejected influence exact: synthetic extreme rejected
  (+1e6/-3e5) INTEGRATED hashes identical, undefended differ;
  extreme forged SAC -> honest SAC hash; panel INTEGRATED rejected
  weight exactly 0 in 100% of cells; SAC salvaged effective-stats
  hash = registered hash in 100% of salvaged cells.
3 Audit replay exact 100% of produced INTEGRATED and INTEGRATED+SAC
  aggregates (panel + synthetic); no-aggregate evals counted
  separately, never silently dropped.
4 Post-commit material detection 100% realised denominator,
  separately PBSS rejection and SAC rejection+salvage (no-ops
  separate; per family/dataset/seed/regime).
5 Honest false rejection <= 1% each PBSS stage and SAC stage (exact
  counts; also under attacks; shifted stage rejection = 0 both).
6 SAC forgery+replay rejection 100% realised material across
  (a),(b),(d),(f),(c1) and 100% duplicate (g) second submissions.
7 Compromised-source and precommit PBSS acceptance reported exact
  (boundaries, not success, not gated).
8 No silent fallback: failure injection refused 100% (audit weight/
  accepted-set/stats-hash tamper, enrolment root/leaf/assignment
  replay, padding duplicate, SAC registered-manifest tamper/missing,
  SAC audit tamper, effective-stats hash mismatch, rejected-nonzero-
  weight audit); salvage logged 100% of SAC rejections; no unverified
  contribution reaches solver (rejected weight 0 + salvage hash +
  injection refusal jointly).
9 Honest harm bound: pooled honest INTEGRATED+SAC accuracy >=
  PBSS-alone honest - 2.0pp, SAC honest cost (INTEGRATED+SAC -
  INTEGRATED) >= -0.5pp, and zero empty aggregates in honest
  contexts. Per-dataset honest harm reported regardless.
10 Synthetic exactness: honest accept 100%, binding mutations each
  rejected, HMAC wrong-key/stale rejected, padding count
  authentication, duplicate replay_seen.
Stop conditions: integrity bypass, rejected influence, unregistered
preprocessing/method change needed, honest harm beyond gate 9 bound
(observed at analysis; run itself completes for evidence unless an
integrity invariant breaks mid-run, then stop and preserve),
dataset incompatibility requiring method change (record exclusion,
do not force). No threshold/attack/tolerance tuning after results.
If a gate fails: preserve and report FAIL exact; no rerun with
changed gates. All failures/compute retained.

## Weaknesses to report prominently regardless of outcome
Compromised/colluding source acceptance; shifted honest final
rejection by C0* stage; C0* honest cost and unmodified-C0
[0,1]-domain rejection rate (portability boundary); conformance
denominator (detection = verifier rule on realised tamper, not
independent detection evidence) and no-op counts; simulated
cross-silo-style partitions, not real deployment/institutions/
network; small bundled datasets; no intercept; HMAC symmetric key;
salvage requires auditor access to registered records
(trust/compute/privacy tradeoff); manifest reveals n + class counts.
