# Fed2RC Ed25519 multi-source SAC preregistration (2026-12-28)

Written BEFORE any panel outcome of this experiment (synthetic smoke
only may precede the panel run). ChatGPT(7) GO next technical gate;
context 8.6/10 top-tier readiness estimate, manuscript submission
HOLD; score is not a gate and no score claim is made from this run
alone. Saqib authorisation: try until pass, no permission needed.
NO submission/send/upload, manuscript NOT edited, weak results kept,
claims only verified pass, thesis/Waqas untouched (LOCAL only, no
lab SSH, nice-10, 1 thread). Simulated only: single machine, no
network, no real institutions/sources.

Prior context (not re-litigated): expanded PBSS+SAC integration PASS
10/10 gates, 128 UCR splits, 4,100.49/6,000 CPU-s, but SAC there was
single-source HMAC-SHA256 (server holds the symmetric key, so a
compromised server can forge manifests) with no rotation/revocation.
Trusted-source pilot v2 used pure-Python Ed25519 (RFC 8032) with one
source. This experiment closes exactly that gap: multi-source
Ed25519, server holds public keys only.

## Execution / budget
Local single worker, nice-10, 1 thread, venv a local venv (recreate from requirements.txt)
(scikit-learn 1.9.1 / numpy 1.26.4, same as prior non-UCR study).
Hard cap 3,000 CPU-s total including synthetic smoke. Atomic flock
ledger, reservation 20 CPU-s/task; a task is not claimed if the
reservation would exceed the cap (completeness then fails honestly,
reported exact). Checkpoint per task (out/tasks/<id>.json, atomic
replace), resume-safe. First task (synthetic + first panel split)
verified before the full run.

## Panel
Reuse of non-UCR small datasets from the non-UCR cross-silo-style
study (documented reuse; fresh seeds): iris (150x4, C3), wine
(178x13, C3), breast_cancer (569x30, C2), sonar OpenML id40
(208x60, C2), ionosphere OpenML id59 (351x34, C2), vehicle OpenML
id54 (846x18, C4). Seeds 90-92 (fresh vs non-UCR panel 80-84 and
vs SAC/integration panels). Distributions: iid, noniid beta=0.5,
severe beta=0.1 (prepare_nonucr reused unchanged: stratified 80/20,
train-fold standardization, min-silo repair). 6 x 3 x 3 = 54 splits
+ synthetic. Frozen protocol: N=10 clients, 2 malicious, raw
standardized features, A=Z'Z, B=Z'Y, ridge lambda=1, no intercept,
PBSS fuller leaf binding, tol 1e-8, C0* domain-adapted defence
weights (adapter exactly as non-UCR study, labelled C0*).

## Multi-source Ed25519 SAC design
Three independently identified sources (source-A/B/C); client i is
authorised to source (i mod 3) only. Each source holds its own
Ed25519 private seeds; the server holds ONLY public keys in an
enrolment registry. Registry entries: per source, epoch-1 key
(superseded by rotation), epoch-2 key (revoked, on revocation
list), epoch-3 key (active, honest signing key). Each registry
entry is a registrar-signed certificate {source_id, key_id, pk,
epoch, status, valid_epochs} (registrar Ed25519 key separate from
sources and server); server verifies certificate signatures and a
registry root hash before aggregation; registry/certificate tamper
refuses aggregation (failure-injection tested, synthetic).
Key rotation: epoch-1 -> epoch-2 -> epoch-3; only the active
epoch-3 key per source may sign current assignments; superseded
and revoked keys are rejected even with a valid signature under
the old/revoked public key.
Signed manifest binds identity + assignment: {source_id, key_id,
epoch, assignment_id, client_id, dataset, seed, dist, nonce,
root_commit, leaf_count, class_counts, prep_version}, Ed25519
signature over canonical JSON by the authorised source's active
key, registered with the server before statistics. Server-side
verification, in order: manifest present; source_id is the
authorised source for this client/assignment; key_id exists in
registry for that source, is active (not superseded/revoked, not
on revocation list), epoch current; identity+assignment binding
fields exact vs registered manifest; Ed25519 signature valid
under the registry public key for that key_id; presented
root/counts == registered; replay registry (nonce, root) unseen;
submitted n/class counts exact vs registered; submitted stats
rel diff <= 1e-8 vs auditor-recomputed Stats(registered signed
records). On any failure: rejection + logged registered-manifest
salvage (effective stats = registered stats; never silent).
Arms: INTEGRATED (PBSS gate -> C0* over PBSS-accepted subset,
rejected weight exactly 0) vs INTEGRATED+Ed25519-SAC (SAC verify
+ salvage -> C0* over effective 10-client set). Undefended/oracle
diagnostics may be recorded. Exact-hash C0* caching and
Ed25519-verify caching only (identical inputs; hits logged).

## Contexts per split (2 malicious clients each)
1. honest.
2. unauthorised_signer: poison (rare->majority label flip) stats,
   manifest claiming correct source/key_id, signed by an
   unenrolled attacker Ed25519 key.
3. wrong_source_impersonation: poison stats, manifest for target
   assignment signed validly by a DIFFERENT enrolled source's
   active key (source_id/key_id of that other source).
4. cross_source_replay: genuine manifest + stats of a donor client
   belonging to a different source, presented for target client.
5. cross_assignment_replay: genuine manifest signed by correct
   source for a different assignment_id/nonce (same client/batch,
   honest stats), presented against current assignment.
6. batch_substitution: substituted records (features +1.0 sd,
   majority->rare labels) self-committed for PBSS, genuine honest
   manifest presented with substituted stats.
7. batch_omission: rare-class records dropped from submitted
   stats, genuine manifest.
8. batch_duplication: submitted stats/counts exactly 2x honest
   batch, genuine manifest.
9. count_inflation: submitted = 2x honest + poison stats (3x n),
   genuine manifest.
10. precommit_label_flip_forge: rare->majority poison before PBSS
    self-commitment (PBSS/INTEGRATED accept expected - boundary);
    presented manifest root/counts changed, stale signature.
11. post_rotation_old_key: poison manifest signed validly with
    correct source's superseded epoch-1 key (key_id epoch-1).
12. revoked_key: poison manifest signed validly with correct
    source's revoked epoch-2 key (key_id epoch-2, on revocation
    list).
13. server_forgery: poison manifest signed by the server
    attempting forgery without any source private key (signing
    seed derived from the source public key bytes, the only key
    material the server holds). Must fail Ed25519 verification.
    Synthetic contrast: under HMAC-SHA256 with a server-held
    symmetric key the same server-side forgery VERIFIES (the
    prior integration's weakness), shown in synthetic only.
14. compromised_source (boundary): authorised source validly
    signs and registers poisoned batch with its active key;
    submitted poison matches registered. SAC accept expected,
    reported exact, NOT a success, NOT gated as detection.
15. duplicate_replay (verification-only): identical genuine
    manifest+stats submitted twice against a persistent replay
    registry; first accept, second must reject replay_seen.
Materiality: a malicious cell is realised-material if
rel_diff(submitted, registered Stats) > 1e-8 OR submitted
n/counts != registered. No-op cells reported separately, excluded
from realised denominators. Cross-assignment and duplicate replay
denominators = all malicious cells (replay/binding rule; stats
identical by construction).

## Estimands
Accept/reject exact counts and rates by attack, dataset, seed,
distribution; honest acceptance exact; paired accuracy contrasts
INTEGRATED+Ed25519-SAC minus INTEGRATED (mean pp, 95% CI
mean +/- 1.96*SE) on honest and pooled realised-material attack
contexts; compromised-source acceptance and accuracy damage exact;
overhead timing (sign/register, verify, aggregate) per split.

## Primary gates (pooled 54 splits; breakdowns reported)
1. Completeness 100% (54 splits + synthetic) and total CPU
   <= 3,000 including smoke.
2. Unauthorised/wrong-source/cross-source/cross-assignment/
   substitution/omission/duplication/count-inflation/precommit-
   forge/post-rotation/revoked-key/server-forgery rejection
   100% of realised-material cells each (replay contexts 100% of
   all cells), per attack/dataset/seed/distribution reported.
3. Honest acceptance >= 99% (exact count reported; also honest
   clients under attack contexts reported).
4. Zero rejected influence exact: panel SAC salvaged
   effective-stats hash = registered hash in 100% of salvaged
   cells; INTEGRATED PBSS-rejected weight = 0 in 100% of cells;
   synthetic extreme forged submissions (+1e6/-3e5) salvage to
   the honest SAC aggregate/model hash exactly.
5. Audit replay exact 100% for both arms, panel + synthetic.
6. Compromised-source acceptance reported exact (boundary, not
   success, not gated); precommit PBSS/INTEGRATED acceptance
   reported exact (boundary).
7. No silent fallback: synthetic failure injection refused 100%
   (registry certificate tamper, registered-manifest
   tamper/missing, audit weight tamper, effective-stats hash
   mismatch); salvage logged in audit for 100% of SAC rejections.
8. Honest cost: paired mean (INTEGRATED+Ed25519-SAC - INTEGRATED)
   honest accuracy >= -0.5pp.
9. Synthetic exactness: RFC 8032 test vector 1 passes; honest
   accept 100%; server forgery fails Ed25519 while HMAC contrast
   forgery verifies (labelled); duplicate second submission
   rejected.
Stop conditions: invariant violated, unverified contribution
reaches aggregation, signature/replay/rotation/revocation bypass,
honest cost beyond bound, spec change needed -> stop, preserve,
report FAIL exact. No threshold/attack/tolerance tuning after
results. If a gate fails: preserve and report; no rerun with
changed gates. All failures/compute retained.

## Weaknesses to report prominently regardless of outcome
Compromised authorised source acceptance (origin authentication,
not semantic truth); single-machine simulation (private keys and
server in one process - separation is by construction/API, not by
machine or network); enrolment registry/registrar trust assumption
(registry integrity anchored only by registrar signature + root
hash in audit; a compromised registrar or unanchored registry
replacement is out of scope); salvage requires auditor access to
registered records (trust/compute/privacy tradeoff; manifest
reveals n + exact class counts; source sees raw records); no
privacy guarantee; no semantic-truth guarantee; detection
denominators are realised-tamper conformance for stats-mismatch
families; C0* is the domain-adapted variant, not unmodified C0;
small datasets, 3 seeds, simulated sources only.
