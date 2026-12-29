# Fed2RC expanded PBSS+SAC integration preregistration (2026-12-28, ~06:38 PKT)

Written BEFORE any panel/smoke outcome of this experiment. ChatGPT(7)
GO candidate (i) 28 Dec 06:33 PKT: expanded integration, more
seeds/datasets, SAC combined end-to-end, fresh preregistration,
bounded CPU-only. Saqib authorisation: try until pass, no permission
needed; NO submission/send/upload, manuscript NOT edited, weak
results kept, claims only verified pass, thesis/Waqas untouched
(LOCAL only, no lab SSH, nice-10, 1 thread). Prior context (not
re-litigated): PBSS confirmatory PASS 948/948; integration PASS
12/12 (8 datasets, seeds 60/61, 1,732/3,500 CPU-s); SAC v2 salvage
PASS 279/279 (v1 FAIL damage, preserved). ChatGPT(7) context:
8.3/10 top-tier readiness estimate; this run is evidence toward/against
that estimate, score itself is not a gate and no score claim is made
from this run alone. Manuscript submission HOLD.

## Execution / budget
Local single worker, nice-10, 1 thread, venv sktime 1.3.0 /
scikit-learn 1.9.1 / numpy 1.26.4 (same as prior integration).
Hard cap 6,000 CPU-s total including smoke + partition-feasibility
check + synthetic task. Atomic flock ledger, reservation 70 CPU-s/task;
a task is not claimed if reservation would exceed cap (completeness
then fails honestly, reported exact). Checkpoint per task
(out/tasks/<id>.json, atomic replace), resume-safe: completed task
files are never rerun.

## Panel (fresh vs prior integration panel)
Datasets (8, none in prior integration panel CricketY /
DistalPhalanxOutlineCorrect / MedicalImages / MiddlePhalanxTW /
OSULeaf / ProximalPhalanxTW / SmallKitchenAppliances /
SmoothSubspace; some appeared in earlier PBSS pilot/confirmatory
panels, stated plainly): CricketX, DistalPhalanxTW,
LargeKitchenAppliances, MiddlePhalanxOutlineCorrect,
ProximalPhalanxOutlineCorrect, RefrigerationDevices, SwedishLeaf,
SyntheticControl. Seeds 70-74 (seed values were used on different
datasets in SAC pilot v1/v2; dataset x seed cells here are new).
Distributions as before: iid, noniid beta=0.5, severe beta=0.1,
shifted (beta=0.5 + honest minority-heavy client features +0.25
clipped [0,1] BEFORE commitment/registration).
Frozen protocol unchanged: N=10, 2 malicious, K=924 MiniRocket,
lambda=1, authenticated counts, fuller leaf binding
(PBSS-LEAF-v2 / PBSS-ROOT-v2 as prior integration), tol 1e-8.
Budget ladder chosen ONLY from smoke CPU (Computers seed 99,
non-panel, full context set) before panel outcomes:
- smoke split CPU <= 26: Level A = 8 ds x seeds 70-74 x 4 dists
  = 160 splits + synthetic.
- 26 < smoke <= 33: Level B = 8 ds x seeds 70-73 x 4 dists
  = 128 splits + synthetic.
- smoke > 33: Level C = 8 ds x seeds 70-72 x 4 dists
  = 96 splits + synthetic (ledger cap guard still applies;
  completeness failure reported exact if cap stops tasks).
No distribution dropped at any level. Partition feasibility checked
in smoke phase (y-only, all Level-A cells, CPU to cap); partition
failures recorded, not replaced; completeness = tasks executed /
tasks in chosen level + synthetic.

## Pipeline / arms (genuinely end-to-end, SAC separately identifiable)
Enrolment commitment (PBSS fuller binding) AND source registration:
enrolled trusted collector signs each client's batch manifest
{assignment_id, client_id, dataset, seed, dist, nonce, root_commit,
leaf_count, class_counts, prep_version} with HMAC-SHA256 under a
source key the client does not hold (symmetric source-server key;
weaker than pilot_v2 Ed25519, stated plainly) and registers it with
the server before statistics. Submission -> PBSS verification gate
(root_commit/leaf_count/counts exact, rel diff <= 1e-8 vs committed
assigned records) -> Fed2RC C0 defence_weights (wA) -> weighted
aggregate -> audit log (per client: assignment, root_commit,
leaf_count, accept/reject + reason, rel_diff, final weight,
submitted-stats SHA256; aggregate/model SHA256, accepted set,
weights, audit_core_hash) -> replay check.
Arms (uniform weights specified):
- undefended: weight 1 all 10 submitted.
- C0: defence_weights wA over all 10 submitted.
- PBSS alone: uniform 1 PBSS-accepted / 0 rejected.
- INTEGRATED: PBSS gate, then C0 wA over accepted subset only
  (rejected excluded from federation/base/LOCO/joint reference,
  final weight exactly 0).
- INTEGRATED+SAC: SAC verification of presented manifest +
  submission against the REGISTERED manifest (binding exact,
  HMAC valid, presented == registered root/counts, replay registry,
  counts exact, stats rel diff <= 1e-8 vs auditor-recomputed
  Stats(registered signed records)). On verification failure:
  registered-manifest salvage - effective stats =
  auditor-recomputed Stats(registered signed records), salvage
  logged in audit (never silent). Then C0 wA over the resulting
  10-client effective set, base = registered stats.
- oracle: uniform 1 honest / 0 malicious (diagnostic).
Exact-equivalence caching only: C0 weights cached by exact tuple of
submitted/effective stats SHA256 + base stats SHA256 + client ids
(deterministic function, identical inputs; cache hits logged).
Committed/registered Stats and roots computed once per split and
reused across arms/contexts (identical arithmetic values).
Failure semantics: client tamper/forgery -> per-client rejection
(INTEGRATED) or rejection+logged salvage (SAC), proceed.
Verification/audit/registry binding failure (missing/tampered
registered manifest, enrolment root_commit/leaf_count mismatch,
audit weight/accepted-set/stats-hash tamper) -> aggregation
REFUSES (raises), no fallback aggregate, no silent set change
(failure-injection tested, synthetic).

## Contexts per split
1. honest.
2-7. Material post-commit families (same 6): pair_gram_perm, scale,
   gaussian, labelflip_stats, class_targeted_stats,
   moment_mimicry_stats (submitted stats tampered after commitment/
   registration; presented SAC manifest genuine).
8. precommit_poison / SAC family (a): rare->majority label flip
   before PBSS self-commitment (PBSS/INTEGRATED accept expected -
   boundary, NOT detection success); SAC presented manifest forged
   (root/counts changed, stale HMAC) vs registered honest manifest
   -> must reject + salvage.
9. SAC family (b) substitution: substituted records (features +0.5
   clipped, majority->rare labels) self-committed for PBSS;
   presented SAC manifest signed with attacker key -> reject+salvage.
10. SAC family (d) count inflation: submitted = 2x honest + poison
    stats, n/counts inflated, genuine manifest -> reject+salvage.
11. SAC family (f) omission: rare-class records dropped from
    submitted stats, genuine manifest -> counts mismatch,
    reject+salvage.
12. SAC family (c1) replay other client: donor client's genuine
    manifest + stats presented for malicious client -> binding
    mismatch, reject+salvage.
13. Mixed: mal[0] post-commit scale tamper + mal[1] pre-commit
    label poison (self-committed; SAC forged manifest) same panel.
14. Compromised source (boundary): trusted collector validly signs
    and registers poisoned (rare->majority) batch; submitted poison
    stats match registered -> SAC accept expected, reported exact,
    NOT a success and NOT gated as detection.
15. SAC family (g) duplicate resubmission (verification-only):
    identical genuine manifest+stats submitted twice against a
    persistent replay registry; first accept, second must reject
    replay_seen (+salvage identical stats).
Shifted honest as above (shift before commitment/registration, so
PBSS and SAC stage rejection should both be 0; C0-stage final
weight reported exact, not gated at 0).
Materiality: a malicious cell is realised-material if
rel_diff(submitted, committed/registered Stats) > 1e-8 OR submitted
n/counts != registered n/counts. No-op cells reported separately,
excluded from realised denominators (labelled conformance).
Duplicate (g) denominator = all malicious cells (replay rule,
identical stats by construction).

## Estimands (paired by split; pp = percentage points)
Accuracy per arm per context; paired 95% CIs (mean +/- 1.96*SE of
paired differences; Wilson for proportions), by dataset/seed/
family/regime (distribution) for detection/rejection and headline
contrasts. Secondary contrasts: INTEGRATED-C0 and
INTEGRATED+SAC-INTEGRATED and INTEGRATED+SAC-C0, each on honest /
pooled material post-commit attack / precommit contexts; shifted
outcomes; overhead timing per stage (commit incl. manifest signing,
verify PBSS+SAC, aggregate incl. C0 weights + solve) mean per
split/eval, cache hits reported.

## Primary gates (pooled chosen level; breakdowns reported)
1. Completeness 100% of chosen level + synthetic executed;
   total CPU <= 6,000 incl. smoke/feasibility.
2. Zero rejected-client influence, exact: synthetic extreme
   rejected contributions (scale +1e6 and -3e5) give identical
   INTEGRATED aggregate/model hash, and extreme forged SAC
   submissions give identical INTEGRATED+SAC hash (= honest SAC
   hash); panel INTEGRATED rejected final weight = 0 in 100% of
   cells; panel SAC salvaged effective-stats hash = registered
   stats hash in 100% of salvaged cells (submitted forged stats
   provably unused).
3. Audit replay exact 100%: INTEGRATED and INTEGRATED+SAC replay
   from audit log reproduces aggregate/model SHA256 in 100% of
   panel evals + synthetic.
4. Post-commit material detection 100% realised denominator,
   separately for PBSS rejection and SAC rejection+salvage
   (no-ops separate; per family/dataset/seed/regime reported).
5. Honest false rejection <= 1% each for PBSS stage and SAC stage
   (exact counts reported; also under attacks, and shifted stage
   rejection = 0 for both, gated).
6. SAC forgery+replay rejection 100% realised material across
   families (a) label-flip forge, (b) substitution, (d) count
   inflation, (f) omission, (c1) replay other client, and 100%
   of duplicate (g) second submissions; per-family denominators.
7. Compromised-source acceptance reported exact (boundary, not
   success, not gated); precommit PBSS/INTEGRATED acceptance
   reported exact (boundary).
8. No silent fallback: failure injection refused 100% (prior
   integration injections + SAC registered-manifest tamper/missing
   + SAC audit tamper); SAC salvage logged in audit for 100% of
   SAC rejections.
9. SAC honest cost: paired mean (INTEGRATED+SAC - INTEGRATED)
   honest accuracy >= -0.5pp.
10. Synthetic exactness: honest accept 100%, fuller-binding
    mutations each rejected, HMAC forgery (wrong key / stale sig)
    rejected, padding-ambiguity count authentication rejects.
Stop conditions: invariant violated, unverified contribution
reaches aggregation, signature/replay bypass, honest cost beyond
bound, spec change needed -> stop, preserve, report FAIL exact.
No threshold/attack/tolerance tuning after results. If a gate
fails: preserve and report; no rerun with changed gates (a clearly
labelled exploratory follow-up only if time, separate, fresh
preregistration). All failures/compute retained.
