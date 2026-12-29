# Fed2RC Ed25519 multi-source SAC report (2026-12-28)

**Verdict: PASS all 9 preregistered gates** (PREREGISTRATION.md written
before any panel outcome; synthetic smoke only preceded the panel).
ChatGPT(7) GO next technical gate, context 8.6/10 top-tier readiness
estimate, manuscript submission HOLD; no score claim is made from
this run alone. Nothing submitted/sent/uploaded; manuscript not
edited; thesis/Waqas untouched (local only, nice-10, 1 thread).
Weak/boundary results are in their own section below, not buried.
This is a single-machine simulation: no network, no real sources.

## Execution
Synthetic smoke 1.92 CPU-s (RFC 8032 vector, full synthetic contexts,
failure injection). First tasks (synthetic + iris seed90 iid) verified
before the full run. **55/55 tasks, 54/54 splits, CPU 27.11 tasks +
1.92 smoke = 29.03/3,000 CPU-s.** Panel: 6 small non-UCR datasets
reused from the non-UCR study (iris, wine, breast_cancer, sonar,
ionosphere, vehicle; documented reuse) x fresh seeds 90-92 x
iid/noniid beta0.5/severe beta0.1. N=10, 2 malicious, raw
standardized features, ridge lambda=1, PBSS fuller binding, tol
1e-8, C0* domain-adapted weights (labelled, as non-UCR study).

## Design as implemented
Three independently identified sources (source-A/B/C; client i
authorised to source i mod 3 only), each with source-specific
Ed25519 keys (pure-Python RFC 8032 from pilot_v2). Server holds
public keys only, in an enrolment registry of registrar-signed
certificates {source_id, key_id, pk, epoch, status}; registry root
hash verified before aggregation. Rotation epoch1 (superseded) ->
epoch2 (revoked, on revocation list) -> epoch3 (active). Signed
manifest binds identity + assignment {source_id, key_id, epoch,
assignment_id, client_id, dataset, seed, dist, nonce, root_commit,
leaf_count, class_counts, prep_version}, registered before
statistics. Verification order: authorised source for assignment ->
key known/active/not revoked/current epoch -> binding exact ->
Ed25519 signature under registry pk -> presented == registered
root/counts -> replay registry -> counts exact -> stats rel diff
<= 1e-8 vs registered. Failure -> rejection + logged
registered-manifest salvage. Arms: INTEGRATED (PBSS -> C0* over
accepted) vs INTEGRATED+Ed25519-SAC (verify + salvage -> C0* over
effective set). 14 contexts/split + duplicate-replay verification.

## Gates (pooled 54 splits; pp = percentage points)
1. Completeness/cap PASS 55/55, 29.03/3,000 CPU-s.
2. Attack rejection PASS 100% realised-material, every family:
   unauthorised signer 73/73 (manifest_sig_invalid 108/108 all
   cells), wrong-source impersonation 73/73
   (source_not_authorised 108/108), cross-source replay 108/108,
   cross-assignment replay 108/108 (binding_mismatch:assignment_id),
   batch substitution 108/108, batch omission 90/90 material
   (90/108 all cells; 18 no-op accepts, see weaknesses), batch
   duplication 108/108, count inflation 108/108, precommit
   label-flip forge 73/73 (sig_invalid 108/108), post-rotation
   old-key 73/73 (key_not_current 108/108), revoked-key 73/73
   (key_revoked 108/108), server forgery 73/73 (sig_invalid
   108/108), duplicate replay second submission 108/108
   replay_seen (first accept 108/108). Wilson95 lower bounds
   95.0% (n=73) to 96.6% (n=108). Breakdowns (result.json): every
   dataset/seed/distribution/source cell 100% of its realised
   denominator; poison-family material denominators by dataset
   breast_cancer 16/16, sonar 15/15, ionosphere/wine/vehicle
   14/14, iris 0 material cells (see weaknesses); by seed
   25/25, 23/23, 25/25; by distribution iid 30/30, noniid 28/28,
   severe 15/15; by source A 33/33, B 21/21, C 19/19.
3. Honest acceptance PASS **540/540 = 100%** (Wilson95
   [99.29,100]); honest clients under attack contexts 5,616/5,616.
4. Zero rejected influence PASS exact: salvaged effective-stats
   hash = registered hash 1,278/1,278; INTEGRATED PBSS-rejected
   weight exactly 0 in 414/414; synthetic extreme forged
   submissions (+1e6/-3e5) salvage to the honest SAC
   aggregate/model hash exactly.
5. Audit replay PASS exact 756/756 INTEGRATED and 756/756
   INTEGRATED+Ed25519-SAC panel evals + synthetic.
6. Boundaries reported exact (not success): compromised
   authorised source SAC accepts **108/108** (73/73 material
   poison); precommit poison PBSS/INTEGRATED accepts 108/108
   (73/73 material). Origin authentication, not semantic truth.
7. No silent fallback PASS: failure injection refused 5/5
   (registry certificate tamper, registered-manifest
   tamper/missing, SAC audit weight tamper, effective-stats hash
   mismatch); salvage logged 1,278/1,278 SAC rejections.
8. Honest cost PASS: SAC - INTEGRATED honest **0.00pp** CI [0,0]
   n=54 (exact by construction when SAC accepts all honest; tests
   wiring, not statistical cost). Honest accuracy both arms 85.43%.
9. Synthetic exactness PASS: RFC 8032 test vector 1 (pk, sig,
   verify, wrong-message reject), honest accept 10/10, duplicate
   replay_seen, and the key contrast: **server-side forgery fails
   Ed25519 verification (server holds public key only) while the
   same forgery under HMAC-SHA256 with a server-held symmetric
   key verifies** (the prior integration's weakness, now closed
   in simulation).

## Accuracy (mean %, paired SAC - INTEGRATED)
Honest 85.43 both arms. Attack contexts: SAC restores exactly the
honest level 85.43 in every rejection family (salvage), vs
INTEGRATED 84.70 in poison families (+0.73pp), 84.33 substitution
(+1.10pp), 85.16 cross-source replay/duplication/count inflation
(+0.27pp), 85.43 cross-assignment (0.00pp, honest stats),
85.52 omission (-0.09pp: excluding omission clients slightly
helped INTEGRATED here). Pooled realised-material attack splits
(n=580 context-splits): **+0.58pp [+0.29,+0.87]**. Compromised
source: both arms 84.70, damage -0.73pp vs honest, accepted
always (boundary). Overhead/split mean: commit+sign+register
0.090s, verify 0.048s (14 contexts), aggregate 0.074s, total
0.47 CPU-s/split; C0* cache hits 1,293; peak RSS 170MB.
Pure-Python Ed25519 sign/verify is not a bottleneck at this scale
(verify caching on identical manifests; uncached cost higher).

## Boundaries / weaknesses (kept visible, prominent)
- **Compromised authorised source: SAC accepts validly signed
  poison 108/108.** Same for poison before source signing and
  source-side omission (undetectable by design). Multi-source
  Ed25519 limits *which* source can poison *which* clients
  (wrong-source impersonation 73/73 rejected), but a compromised
  source still poisons its own clients. No semantic-truth
  guarantee.
- **Single-machine simulation.** Private keys, sources, registrar
  and server run in one process; separation is by construction/API
  (server verification receives only the public registry), not by
  machine, network, or hardware key storage. No network adversary,
  Sybil enrolment, key-compromise timing, or revocation
  propagation delay simulated; rotation/revocation are registry
  states at verification time, not a live protocol.
- **Registry/registrar trust assumption.** Registry integrity is
  anchored only by registrar signatures + root hash in the audit;
  a compromised registrar, or registry replacement with a
  re-anchored root, is out of scope. Enrolment identity proofing
  (that source-A is who it claims) is assumed, not tested.
- **No privacy guarantee.** Manifest reveals n + exact class
  counts; source sees raw records; salvage requires auditor access
  to registered records (tier-2 trust/compute/privacy tradeoff;
  where records are auditor-accessible, client compute is
  redundant). Committed records are standardized feature rows.
- **Poison materiality is thin on this panel:** rare->majority
  flip was a no-op in 35/108 malicious cells, including **all 18
  iris cells** (balanced classes make rare == majority under the
  frozen argmin/argmax rule, so the flip is the identity there)
  and most severe-regime cells (material 15/36). Poison-family
  realised denominators are therefore 73, not 108, and iris
  contributes no material poison evidence. Rejection was still
  108/108 all-cells in signature/identity families (the forgery
  is rejected whether or not the poison is material), but
  accuracy gains are diluted accordingly. Batch omission
  accepted 18/108 all-cells, exactly the no-op cells where the
  client held no rare-class records (submitted stats identical
  to registered; correct acceptance, not a bypass).
- Detection denominators for stats-mismatch families are
  realised-tamper conformance (rel > tol / counts mismatch is the
  verifier rule), not independent detection evidence. Signature,
  identity, rotation and revocation rejections are cryptographic/
  registry checks, but in simulation with pure-Python Ed25519
  (not constant-time, not a production library).
- Small panel by design (6 small datasets, 3 seeds, 54 splits,
  reused datasets with fresh seeds); C0* is the domain-adapted
  variant, not unmodified C0; honest-cost contrast is exact-zero
  by construction. Server-forgery attempt modelled as signing
  with public-key bytes as seed; a real server adversary's full
  strategy space (e.g. registry substitution, replay across
  rounds beyond assignment binding) is only partially covered.

## Score-relevant implication (estimate context only)
This PASS supplies the multi-source Ed25519 evidence the HMAC
integration lacked: server cannot forge (vs HMAC contrast),
wrong-source/rotation/revocation/replay rejection 100% realised,
honest acceptance 540/540, exact zero-influence/replay, at
29/3,000 CPU-s. It does not by itself establish a higher score:
compromised-source acceptance, single-machine simulation,
registry trust, no privacy/semantic truth, and thin poison
materiality (iris identity flip) remain reviewer-visible. Score
decision is parent/ChatGPT(7)'s; manuscript submission HOLD.

Files: PREREGISTRATION.md, experiment.py, analyze.py, result.json,
out/ (schedule, ledger, per-task json, run.log).
