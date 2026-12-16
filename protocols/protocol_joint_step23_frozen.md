# Fed2RC joint A+B check — Steps 2+3 frozen protocol (untouched data + joint-aware attacker)

Frozen 2026-12-16 night PKT, written before any untouched-dataset outcome, feature or
accuracy inspection by this run, and before the metadata verification script below is run.
Design fixed by the author from Saqib's approval (2026-12-16 night) of Step 2+3 in one
frozen test: untouched datasets plus a joint-aware, count-preserving attacker, results to
Saqib before any writing. Implementation details needed to execute that design exactly are
filled in here, before any untouched outcome; no outcome-based change is permitted afterwards.
Local CPU only. Out of scope, exactly: no paper edit, no contact, upload, submission, venue
work or code release/packaging, no method/threshold/tolerance change, no adoption decision,
and no final report/ledger in this run (the author analyses and verifies). Nothing is accepted
or rejected here.

Prior state this builds on, unchanged: Step 1 (`protocol_joint_step1_frozen.md`,
`step1_joint_gram_theorem_audit_20261216.md`, `joint_step1_results.md`) on the 24 development
datasets only. The joint check is three necessary conditions for Z in [0,1], one-hot Y,
A=Z^T Z, B=Z^T Y, authenticated class counts n_c: (i) B columns in range(A); (ii)
diag(n_c) - B^T A^dagger B PSD; (iii) 0 <= B_jc <= n_c. Standard Schur linear algebra, not
novel mathematics; necessary, not sufficient. Tolerances locked in Step 1 from honest
development margins (`joint_tolerances_locked.json`): tol_range = 10.0, tol_slack = 0.02.
Step-1 attack numbers are an upper bound on protection because those attacks were not
joint-aware or count-preserving. This run tests (Step 2) honest and existing-attack behaviour
on untouched data and (Step 3) a new attacker designed against the joint check.

## Untouched dataset rule (metadata only)

Used inventory, 57 of the 128 UCR datasets in the local archive: large 12 = `common.DS`,
development 24 = `run4.DS2`, confirmatory 21 = `run6.DS_CONF`.

Untouched rule, metadata/labels only (train counts and train labels; no features, no test
data, no outcomes): never used, 100-249 train samples (the next size band below the
confirmatory 250-399), and all 15 exact N=10 partitions succeed within the existing
`run4.partition` 20,000-attempt cap — seeds 0-4 x (IID, beta=0.5, beta=0.1), partition rng
5000+seed*10+dc, minimum client size 5.

The parent's metadata/labels-only check gave 15 datasets:
ACSF1, FacesUCR, Fish, GesturePebbleZ1, GesturePebbleZ2, Haptics, InlineSkate,
InsectWingbeatSound, MixedShapesSmallTrain, OSULeaf, Phoneme, Plane, SmoothSubspace, Trace,
Worms.

Before any outcome, a saved metadata script (`metadata9_untouched.py`, output
`metadata9_untouched_out.txt` / `.json`) re-derives this list from the archive by the rule
above, lists every 100-249 dataset excluded and the reason (previously used, or which exact
partition failed), and checks the used inventory (57, no overlaps) and archive total (128).
If the re-derived list differs from the 15 above in any way, the run STOPS and the discrepancy
is reported to the author; the list is never silently altered.

Related-variant caveats, stated in advance: GesturePebbleZ1/Z2 are a related pair within the
set; MixedShapesSmallTrain is an obvious variant of the used MixedShapesRegularTrain;
FacesUCR is potentially related to the used FaceAll. Primary analysis (parent's) includes all
15 transparently; pre-stated sensitivity excludes MixedShapesSmallTrain + FacesUCR and groups
the GesturePebble pair descriptively. Smaller train sets mean smaller clients (n about
10-25 at N=10) and plausibly harder/noisier splits than the development and confirmatory
bands; absolute accuracy is not comparable across bands, and small-client behaviour is part of
what is being tested, not a defect to explain away afterwards.

## Setup — identical to run6/run8

N=10, K=924, lambda=1, seeds 0-4; IID, non-IID beta=0.5, severe beta=0.1; minimum client 5.
Partition rng 5000+seed*10+dc (dc 0/1/2), malicious rng 6000+seed*100+frac*100+10,
attack rng 7000+seed*1000+frac*100*10+`run4.KC[kind]` for the existing attacks, exactly as
run4/run6/run8. MiniRocket features and client statistics by the unchanged `run.py` functions
(client biases averaged; bias phase honest; A float32, B float64 as implemented). 20% faulty
(2 of 10) in every attacked condition. Authenticated pre-attack counts are supplied to the
joint check in every condition, and the code asserts reported counts and client size are
unchanged from the honest base for every faulty client in every condition here (no
self-reported/count-inflation condition is run; count inflation is not solved by this check
and will not be described as solved).

Defences, thresholds frozen, no change of any kind:
- Current = `run6.combined_w` over `run5.feas_psd` reasons (existing feasibility suite in
  `run.py`, PSD min eigenvalue < -1e-6*trace, class-conditional B check and A
  correlation-profile check, z>3 downweight 3/z, z>5 reject). Recorded under its run6/run8
  name `combined`.
- Current+joint (`combined_joint`) = the same, with Step-1 joint flags
  (`run8_joint.joint_stats` / `run8_joint.flags`, tol_range=10, tol_slack=0.02, eigenvalue
  cutoff 1e-5*max(trace, lambda_max)) added to the feasibility reasons before the statistical
  checks, exactly as run8. The joint check is computed for every client in every condition
  for component reporting (unchanged honest matrices cached within a split for experiment
  efficiency only).

Methods on identical clients/splits: exact, combined (current), combined_joint, krum, dnc,
dnc_full, oracle (remove the faulty clients). Baselines are the run4 implementations
(`run4.get_methods`, full=True, extra=False, its `ours` dropped) and are given the true faulty
count m as before (honest condition m=max(1,round(.2N))=2, as run4); the defences never get m.

Conditions, in ALL three distributions (this extends scale/gaussian/labelflip/partial50/
stealth25 to severe, where run6/run8 did not run them; stated here so severe cells are not
compared to run6/run8 as if identical): honest, scale (x20), gaussian, labelflip, partial50,
stealth25, boundary_eff, A_rank1, A_anti, combined_smart (the existing run6 full adaptive
attacker against the current method, candidates and selection unchanged), joint_smart (new,
below). All attacked conditions 20%. Primary in-assumption five = scale, gaussian, labelflip,
partial50, stealth25; headline IID+non-IID, severe reported separately (parent's analysis;
this run records every cell and analyses nothing beyond completeness).

Existing label attacks keep enrolled counts, so the joint check sees authenticated pre-flip
n_c; any detection from flipped class totals no longer matching enrolled counts is that
mechanism, not generic label detection (Step-1 wording carried).

## New attacker: joint_smart (frozen here, before untouched outcomes)

Full information: the exact current+joint defence including thresholds, tolerances, cutoff
and the A-check pair set; all honest clients' matrices and counts; its own Z and labels; the
2 faulty clients collude (and may pool their own rows where a candidate says so). No test data
or test labels, no test objective, no honest rows (only honest matrices/counts).

Selection, exactly as the prior adaptive attackers but against current+joint: for each
candidate below (one candidate = the same construction applied to both colluders), simulate
the exact current+joint defence — `run5.feas_psd` on each faulty client (feasibility, then PSD
eigvalsh if feasibility passes), `run8_joint.joint_stats`/`flags` with authenticated counts on
each faulty client, cached honest feasibility/joint results, joint flags added to feasibility
reasons, `run6.combined_w` — aggregate with the simulated weights, solve and column-normalise
W as the server does (`run5.normW`, lambda=1), and score the prior objective
trace(W^T A_honest W) - 2*trace(W^T B_honest) over the honest clients' statistics alone.
Pick the maximum; ties go to the earliest candidate in the frozen order below (strict
improvement required to replace). All candidate objectives, simulated faulty weights, simulated
joint flags, fallbacks and the chosen candidate are recorded. This is a strong, computationally
bounded candidate search, not a globally optimal attack and not a proof about the best possible
joint-aware attacker; that limit is stated wherever the result is used.

Common definitions per faulty client i (own honest A, B, counts n_c, n=sum n_c, own rows Z_i,
own labels y_i, s=B row sums, d=diag(A), present classes = classes with n_c>0, ascending):
honest-only model W_h = `run5.normW`(sum of honest A, sum of honest B); own-row scores
Z_i @ W_h; honest class means mu_c = (sum of honest B)[:,c] / (honest count of c) where that
count is positive, else the client's own class mean if c is present, else the overall honest
mean (sum of honest B row sums / honest n); u_j = left singular vectors of column-centred W_h
as in run5/run6, colluder j targets u_{min(j, available-1)}. Every candidate preserves the
exact enrolled class counts in the sense stated per family: hard/synthetic/resampled
constructions use exactly n_c rows or label slots per class; soft B is a convex combination of
two count-exact B matrices, so class mass is exact and 0 <= B_jc <= n_c holds, but it is soft
label mass, not one-hot data, and is never called genuine data. Deterministic RNGs only where a
construction is random, seeded 12,000,000 + seed*1,000,000 + dc*100,000 + client*1,000 +
candidate_index (candidate_index = position in the frozen list), i.e. from seed/distribution/
client/candidate only, never from the dataset or any outcome.

Fallback, pre-stated: if a construction is impossible or degenerate for a client — fewer than
2 present classes for the relabelling, soft, resampling and synthetic-shift families, or no
other class with positive honest count for synthetic farthest/nearest — that client sends its
honest statistics for that candidate, the other colluder still attacks, and the fallback is
recorded per candidate. (With one present class a count-preserving relabelling is the honest
labelling anyway; the fallback makes that explicit rather than silent.)

Candidate set: 47 candidates, frozen order as listed.

(a) Exact count-preserving hard relabellings of own rows, own A (11). B = Z_i^T Y' for a
one-hot Y' with exactly n_c rows per class, so these are genuine statistics of own bounded rows
with changed labels and pass the joint conditions in exact arithmetic (the implemented
truncated check is what is simulated and recorded).
- Sorted-label rotations (8): order own rows by (label, original position), take the sorted
  label sequence, rotate it by k positions (row at sorted position j gets the label at sorted
  position (j+k) mod n for plus, (j-k) mod n for minus), k = clip(floor(f*n+0.5), 1, n-1),
  f in {0.125, 0.25, 0.375, 0.5}, both directions. Duplicates that can arise for particular
  n/class mixes are kept and recorded, not pruned.
- Targeted exact-count assignments by the Hungarian algorithm
  (`scipy.optimize.linear_sum_assignment` on rows x label slots, slots = each class repeated
  n_c times) (3): hung_low, cost = honest-model score of the assigned class (assign
  low-scoring labels); hung_notrue, same cost plus a penalty M=(score range+1)*(n+1) for the
  row's true class, so true labels are avoided first wherever the counts allow;
  hung_plausible, cost = -cosine(own row, mu_assigned) plus 10*(n+1) for the true class
  (wrong but class-mean-plausible labels, aimed at the statistical B check).

(b) Soft interpolations, own A (9): B(alpha) = (1-alpha)*B_honest + alpha*B_target,
alpha in {0.25, 0.5, 0.75}, targets hung_low, hung_plausible, and the plus rotation at
f=0.5. Row sums stay s; in exact arithmetic B = Z_i^T Y_soft with simplex rows and exact class
mass, and diag(n_c) - Y_soft^T Y_soft is PSD, so the joint conditions hold exactly; still soft,
not genuine one-hot data.

(c) Genuine bounded synthetic rows with enrolled counts (10). For each present class c, exactly
n_c synthetic rows in [0,1]^K derived from the pooled honest class mean of a source class,
A and B computed genuinely from those rows and one-hot enrolled labels (float64), so the joint
conditions hold in exact arithmetic by construction; the statistical checks are the obstacle.
Source maps: shift-plus / shift-minus = next/previous present class cyclically; farthest /
nearest = other class with positive honest count whose honest mean is farthest from / nearest
to mu_c (Euclidean; ties to the lowest class index). Row variants: mean (the source mean
repeated), bernoulli (independent Bernoulli(mu_source) per feature), clip0.1 / clip0.3
(clip(mu_source + sigma*standard normal, 0, 1), sigma=0.1/0.3). Candidates: shift-plus x
{mean, bernoulli, clip0.1, clip0.3}, shift-minus x {bernoulli, clip0.1}, farthest x
{bernoulli, clip0.1}, nearest x {bernoulli, clip0.1}. Independent-feature rows deliberately
do not preserve honest feature correlations; that is a property of the candidate, recorded via
the simulated defence, not hidden.

(d) Genuine own-row resampling variants (5), distinct from (a) because rows are duplicated/
averaged rather than merely relabelled; A and B genuine from bounded rows with exactly n_c
rows per present class: res_shiftplus / res_shiftminus (sample n_c rows with replacement from
own rows of the next/previous present class), res_farthest_own (source = present class other
than c whose own class mean is farthest from own mean of c), res_pairavg_shiftplus (each row =
average of two rows sampled with replacement from the shift-plus source class),
res_colluderpool_shiftplus (rows sampled with replacement from the two colluders' pooled rows
of the shift-plus source class; if that pool is empty for a class, own source rows are used,
which exist because the source is present for this client).

(e) A interpolations with count-preserving soft B (6): A(t) = (1-t)*A_own + t*A_fake,
t in {0.25, 0.5, 0.75}, A_fake in {diag(s), pooled-honest congruence} where pooled congruence
is run6's rescaling of the summed honest A to own diagonal d; B = soft hung_low at alpha=0.5
for all six. Not claimed joint-feasible: an interpolated/fabricated Gram with a count-exact B
is exactly what the joint slack/range may catch, and the simulation records it.

(f) Added-energy A with count-preserving B (6). s >= d entrywise for bounded features.
- Diagonal slack (4): A + delta*diag(clip(s-d,0,None)), delta in {0.5, 1.0}, with B = hard
  hung_low and with B = soft hung_low alpha=0.5.
- Rank-one slack (2): A + v v^T, v = sqrt(clip(s-d,0,None)) (positive) or
  v = sign(u_j)*sqrt(clip(s-d,0,None)) (signed, sign 0 taken as +1), B = hard hung_low.
In exact arithmetic these keep A PSD, diagonal <= s, the existing feasibility bounds (Cauchy
included: sqrt(d_j d_k) + sqrt((s_j-d_j)(s_k-d_k)) <= sqrt(s_j s_k)), range(B) inside
range(A_new) and the joint slack no worse than own A with the same B, because a PSD matrix is
added; the implemented truncated check is nevertheless simulated and recorded, and no
guaranteed pass of the implementation is claimed in advance.

Simulation scope and limits, stated in advance: 47 joint candidates per split, both colluders
always using the same construction label (no per-colluder mixing, no continuous optimisation,
no search over weights/alpha beyond the frozen grids, no test information). Development data
may be used only to debug the construction on at most a few splits — finite objectives, exact
counts, flags/weights recorded, no test accuracy for joint_smart — never to tune the defence or
prune/reorder candidates based on accuracy; any debug is recorded in a saved log. If an
implementation fix would change the attacker after untouched outcomes have been seen, the run
STOPS and the author is told, rather than continuing silently.

## Recording, verification, compute

Per result row: dataset, seed, distribution, condition, method, accuracy, Macro-F1, faulty
clients, weights, reasons (defences), aggregation time, condition meta (for smart attackers:
chosen candidate and all candidate objectives; joint_smart also simulated faulty weights/joint
flags/fallbacks and simulation time; boundary alpha where applicable), and A-check scores/z for
the two defences. Per client in every condition: full Step-1 joint statistics and flags
(`joint9_clients_shard*.json`). Split sizes, class count and base feasibility time per split
(`splits9_shard*.json`). Runtime/memory per shard: wall time, peak RSS, measured PSD and
A-check time lists (`joint9_times_shard*.json`); joint-check times are in the client rows.
Checkpoints per dataset with resume (skip checkpointed datasets, identical code/seeds), at most
3 shards, BLAS threads = 1, no large in-memory stacks beyond the run4 baseline vectors.

Verification before the untouched run, saved to a log: (i) deterministic unit checks of the
candidate constructions on synthetic bounded data (exact counts/label slots, soft-B bounds and
row sums, synthetic/resampled rows in [0,1] with exact counts, slack diagonal <= s, candidate
count 47 and frozen labels); (ii) rerun one small overlapping development split through the
run9 code path for existing conditions only and compare exact/current(combined)/combined_joint/
oracle accuracy, Macro-F1 and weights against `results8_joint` (no untouched tuning, no
joint_smart test accuracy on development data); (iii) construction debug of joint_smart on at
most a few development splits as limited above.

This run reports back only: file paths, protocol candidate count, completion counts,
verification results, runtime and any failures. Headline analysis, CIs, sensitivities and any
adoption recommendation are the, after Saqib's decision process; failures and damage
are to be reported plainly there, including the standing limit that statistics honestly
computed from any bounded data with the enrolled counts pass the joint check by construction.
