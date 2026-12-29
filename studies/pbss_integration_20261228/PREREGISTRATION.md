# Fed2RC PBSS+Fed2RC integration preregistration (2026-12-28, ~05:39 PKT)

Written BEFORE any integration run/smoke outcome. Includes ChatGPT(7)
05:08 PKT ruling amendments and theory-workstream fuller-binding
amendment, both received before running; no integration outcomes seen.
Saqib 28Dec: try until pass, no permission needed. Thesis PID 34131 /
Waqas untouched. No submission/send, no manuscript edit, no deleting
weak results, claims only verified pass. ChatGPT(7) score context:
7.2/10 top-tier readiness now, ~8.2 conditional if all pass (not 9);
score is an estimate on that named scale, not a gate.

## Execution venue / budget
blocked by Tailscale SSH additional-auth check (cannot authenticate for
Saqib); thesis PID therefore NOT verified this run, and nothing on lab
was touched. Fallback per task: LOCAL run, single worker, nice-10,
1 thread. Hard cap 3,500 CPU-s including smoke + partition-feasibility
check + synthetic/injection task. Atomic flock ledger, reservation
55 CPU-s/task; a task is not claimed if reservation would exceed cap
(completeness then fails honestly, reported exact).

## Panel (fresh; not used in PBSS pilot1/pilot2/confirmatory)
Datasets: CricketY, DistalPhalanxOutlineCorrect, MedicalImages,
MiddlePhalanxTW, OSULeaf, ProximalPhalanxTW, SmallKitchenAppliances,
SmoothSubspace. Seeds 60/61. Distributions iid, beta=0.5, beta=0.1
(severe), shifted (beta=0.5 + honest minority-heavy client features
+0.25 clipped [0,1] BEFORE commitment), as confirmatory.
N=10, 2 malicious, K=924, lambda=1, authenticated counts.
Level A = 8x2x4 = 64 splits + 1 synthetic/injection task.
Predeclared budget ladder, chosen ONLY from smoke CPU (Computers
seed99, non-panel) before panel outcomes:
- smoke split CPU <= 50: Level A (64 splits).
- 50 < smoke <= 66: Level B = 8 ds x seeds60/61 x iid/severe/shifted
  (48 splits; beta=0.5 dropped for budget, documented).
- smoke > 66: Level C = 8 ds x seed60 x 4 dists (32 splits).
Partition feasibility checked in smoke (y-only, all Level-A cells,
counts to cap); partition failures recorded, not replaced;
completeness = tasks executed / tasks in chosen level + synthetic.

## Commitment / fuller leaf binding (amended)
Committed records are feature rows Z (MiniRocket features) + labels.
Leaf = SHA256(domain "PBSS-LEAF-v2" || length-prefixed salt ||
assignment_id || client_id || preprocessing_version || nonce ||
record_idx uint64 || label int32 || feature row float64 bytes).
assignment_id = server-assigned "ds|seed|dist|client" string;
preprocessing_version = "MiniRocket-K924-seed{seed}-v1"; per-client
salt and nonce (16B each) generated at enrolment, before statistics.
Authenticated leaf count: root_commit = SHA256(domain "PBSS-ROOT-v2"
|| assignment_id || client_id || leaf_count uint64 || Merkle root).
Merkle duplicate-last padding retained, but count is authenticated in
root_commit, so [a,b,c] vs [a,b,c,c] padding ambiguity is rejected by
count/root_commit mismatch (tested in synthetic task).
PBSS verification gate: root_commit exact, leaf_count exact, counts
exact, rel Frobenius diff of submitted A and B vs Stats(committed
assigned records) <= TOL 1e-8 (unchanged). Reject reason recorded:
root_commit_mismatch / leaf_count_mismatch / counts_mismatch /
stats_rel_diff_gt_tol / accept.

## Pipeline (genuinely end-to-end)
Enrolment/assignment commitment -> submission -> PBSS verification
gate -> Fed2RC statistical weights (C0 defence_weights, wA) computed
ONLY over PBSS-accepted clients (rejected clients excluded from the
federation passed to defence_weights, hence from LOCO/joint reference
sets and base committed stats) -> weighted aggregate
A=sum w_i A_i, B=sum w_i B_i over accepted in client order ->
W=solve((A+A.T)/2+lambda I, B) -> audit log record per client
(assignment_id, client_id, root_commit, leaf_count, accept/reject +
reason, rel_diff, final weight, submitted-stats SHA256) plus
aggregate/model SHA256, K, C, lambda, accepted set, weights.
Exact-equivalence caching only: if accepted set = all clients and
submitted stats are the identical values C0-alone received, integrated
weights reuse C0 weights (deterministic function, identical inputs;
logged cache_hit). Committed Stats/root computed once per split and
reused across arms/attacks (identical arithmetic values).
Failure semantics: client tamper -> that client rejected, proceed.
Verification/audit binding failure (missing/mismatched manifest,
nonce, assignment, root_commit, leaf_count in audit record, stats
hash mismatch on replay, tampered audit weight/accepted set) ->
aggregation REFUSES (raises), no fallback, no silent accepted-set
change (failure-injection tested).

## Arms (uniform weights specified)
- undefended: weight 1 for all 10.
- C0 alone: defence_weights wA over all 10 submitted.
- PBSS alone: uniform weight 1 for PBSS-accepted, 0 rejected
  (not renormalised).
- INTEGRATED: PBSS gate, then C0 defence_weights wA over accepted
  subset only; rejected final weight exactly 0.
- oracle: uniform weight 1 honest, 0 malicious (diagnostic).

## Attacks / boundaries
Material post-commit (same 6): pair_gram_perm, scale, gaussian,
labelflip_stats, class_targeted_stats, moment_mimicry_stats.
Boundary: pre-commit poisoning (rare->majority label flip before
commitment, both mal; PBSS accept expected, NOT detection success).
Mixed attack (ChatGPT7): mal[0] post-commit scale tamper (PBSS should
reject) + mal[1] validly-committed pre-commit label poison
(statistically suspicious; C0 stage may downweight) in same panel.
Shifted honest as above. Realised material denominator: malicious
cell counts only if rel_diff(submitted, committed Stats) > TOL;
no-op cells reported separately, excluded (labelled conformance).

## Signed estimands (paired by split; pp = percentage points)
- honest_contrast = acc_INTEGRATED - acc_C0 on honest eval.
- severe_contrast = same, beta=0.1 splits only.
- attack_contrast = acc_INTEGRATED - acc_C0 pooled over material
  attack cells (paired per split x family).
- mixed_contrast = acc_INTEGRATED - acc_C0 on mixed attack.
- detection = PBSS-rejected / realised material malicious cells.
- honest_false_rejection = PBSS-rejected honest / honest clients
  (honest eval); also reported under attacks.
- shifted_pbss_rejection = shifted client PBSS-rejected / shifted
  splits; shifted_final_rejection = integrated weight==0 rate;
  shifted_downweight = integrated weight<0.99 rate; PBSS-alone
  shifted rejection reported for comparison.
Per-dataset / per-seed / per-family denominators and paired 95% CIs
(mean +/- 1.96*SE of paired differences; Wilson for proportions)
reported for accuracy/rejection contrasts.

## Gates (pooled chosen level; per-seed/dataset/family reported)
1. Completeness: all tasks in chosen level + synthetic executed;
   total CPU <= 3,500 incl smoke/feasibility.
2. Material detection >= 99% (realised denominator, conformance).
3. Honest PBSS false rejection <= 1%.
4. honest_contrast >= -0.5pp; severe_contrast >= -1.0pp.
5. attack_contrast >= -0.5pp pooled.
6. Shifted: PBSS-stage rejection = 0% gated (guaranteed by design
   barring bug); integrated final rejection/downweight reported
   exact, NOT gated at 0 (C0 stage may reject); PBSS-alone 0% shown.
7. Zero rejected-client influence (synthetic): extreme rejected
   contribution (scale 1e6, and a second different extreme) gives
   EXACTLY identical integrated aggregate/model hash; undefended
   aggregate differs materially. Panel: rejected final weight = 0
   in 100% of cells.
8. Audit reproducibility: replay from audit log (accepted set,
   weights, per-client stats hashes verified against submitted
   stats store) reproduces aggregate/model SHA256 exactly in 100%
   of panel evals + synthetic.
9. Failure injection: root_commit mismatch, leaf_count mismatch
   (incl padding-ambiguity [a,b,c,c]), assignment/nonce replay from
   another client, audit weight tamper, audit accepted-set tamper,
   stats-hash mismatch: aggregation refuses in 100% of cases, no
   fallback aggregate produced, accepted set unchanged.
10. Mixed: mal[0] PBSS rejection >= 99% realised; mixed_contrast
    >= -0.5pp; mal[1] PBSS accept rate + integrated vs C0 weight
    reported exact (boundary, not detection success).
11. Synthetic exactness: honest accept 100%, roots 100%, fuller-
    binding mutations (client_id, assignment, nonce, preprocessing
    version, leaf_count) each rejected.
No tuning tolerance/attacks/gates on outcomes. If a gate fails:
report FAIL exact, diagnose; a principled (non-outcome-tuned) v2
with fresh seeds may be preregistered and rerun within a second
3,500 cap; v1 preserved. Weak results kept visible.
