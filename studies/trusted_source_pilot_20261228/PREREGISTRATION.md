# Fed2RC trusted-source pre-commit pilot preregistration (2026-12-28)

Written BEFORE any pilot cell was run. Saqib 28 Dec: trusted-source
pre-commit design pilot, try until pass, no permission needed.
Thesis/Waqas untouched (read-only PID check only; PID 34131 is on the
lab, not visible locally, nothing local touched). No submission/send,
no manuscript/ledger edit, no deleting weak results, claims only for
verified pass. Hard cap 1,600 CPU-s including smoke, local nice-10,
single worker, 1 thread. If FAIL: diagnose, principled fix + fresh-seed
v2 allowed within a second 1,600 CPU-s cap, v1 preserved.

## Problem boundary (from PBSS confirmatory)
PBSS (server-assigned salted Merkle manifest + audit recompute,
tol 1e-8) detected post-commit material tampering 948/948, but
pre-commit poisoning was accepted 100% with 1.66pp damage: whoever
chooses the committed records chooses the truth PBSS checks against.
This pilot tests whether moving record provenance to a trusted source
closes that specific hole, and at what trust/privacy cost. It does NOT
test semantic authenticity for free: a signature attests who vouched
for these exact records, not that the labels are correct in the world.

## Design: Source-Attested Commitment (SAC) layer over PBSS
Roles: server (assigns, enrols, verifies), trusted collector/source
(observes records at collection, holds Ed25519 signing key; client
never holds it), client (computes statistics), auditor (PBSS recompute
access to committed records, as before).

1. Enrolment (before assignment): source generates Ed25519 keypair.
   Server enrolment key countersigns a certificate
   cert = Sign_server{source_id, source_pubkey, dataset_id,
   schema_hash, valid_round_range, expiry}. Server pins cert; a
   self-asserted source key without a valid cert is rejected.
2. Assignment: server issues per-client descriptor
   {dataset_id, round_id, client_id (pseudonymous), nonce (128-bit,
   fresh per assignment), schema_hash, expiry}, signed by server.
3. Collection/commitment: source observes the records, computes
   salted per-record leaves H(salt || record_id || label || canonical
   features), Merkle root, and signs manifest
   M = {dataset_id, round_id, client_id, source_id, nonce, n,
   class_counts, root, schema_hash, expiry} with its Ed25519 key.
   The PBSS commitment the client submits is this source-signed root,
   not a root the client chose. Client cannot alter any record/label
   after source signing without invalidating the signature, and cannot
   sign a new manifest without the source key.
4. Verification (server, all must hold, else weight 0):
   (i) enrolment cert valid and unexpired, source_pubkey pinned;
   (ii) manifest signature valid under pinned key;
   (iii) binding exact: dataset/round/client/nonce/schema match the
   server-issued assignment, not expired, (nonce,root) not seen before
   (replay registry);
   (iv) submitted n and class_counts exactly equal manifest;
   (v) PBSS audit recompute: root exact, stats rel diff <= 1e-8 vs
   Stats(committed records).
5. Fallback statistical screen (diagnostic only): class-distribution
   total-variation distance of each client vs pooled attested
   distribution, flag if > 0.5. A flag never overrides a valid
   attestation (known C0 shifted/minority cost) and never rescues an
   invalid one (unattested/forged => weight 0). Screen flag rates are
   reported for honest/shifted/poisoned to show its limits.

Implementation note: no `cryptography` package locally, so Ed25519 is
implemented in pure Python (RFC 8032) in the pilot code and checked
against the RFC 8032 test vector in smoke. Signing is per-manifest
(one signature per client batch), not per record. Production would use
a vetted library / HSM-backed source key; the pilot tests protocol
logic, not side-channel resistance.

## Trust added (explicit)
- Source is honest and its key is uncompromised at signing time, and
  the source actually observed the records it signed (collection-point
  integrity: sensor/labelling pipeline up to the source).
- Server enrolment process correctly binds source_id to the real
  collector (out-of-band identity check); server assignment/nonce
  issuance and replay registry are correct.
- Auditor record access for PBSS recompute, as in PBSS already.
Nothing else is trusted: client is fully malicious, network attacker
can replay/reorder/substitute messages.

## Attacks that remain (not claimed solved)
- Compromised/colluding source, or poison injected BEFORE source
  signing (upstream of collector): validly signed poison is accepted.
  Measured as boundary (attack e), reported, never gated as pass.
- Source signing records it did not observe (rubber-stamping client
  uploads) collapses SAC to self-commit: deployment must prevent it.
- Omission/selective collection by source; Sybil sources if enrolment
  is weak; key theft before revocation; expiry/clock attacks.
- Privacy: manifest reveals n and exact class counts; binding fields
  link batch to client/round (mitigate: pseudonymous ids, but counts
  must stay exact for stats checking - a real tradeoff); source sees
  raw records (trust shift, not removal); salted leaves limit
  dictionary attacks on roots only if salt stays secret.

## Frozen cells
6 NEW UCR datasets not in PBSS pilot/confirmatory cells: Adiac,
AllGestureWiimoteX, FiftyWords, ShapesAll, Wafer, WordSynonyms
(verified present in local ucr.zip). Seeds 70, 71. Distributions iid,
beta=0.5, beta=0.1 severe, shifted (beta=0.5 + honest minority client
features +0.25 clipped [0,1] BEFORE source signing, i.e. source-
observed shift). N=10 clients, 2 malicious, K=924, lambda=1, same
partition/feature pipeline as PBSS confirmatory. 48 splits.
Smoke: Computers seed 99 (non-cell) + Ed25519 RFC vector, counts to cap.
Partition failures recorded, not replaced.

## Attacks (malicious clients, pre-commit; ground truth = applied forgery)
(a) label_flip_forge: flip rare-class labels to majority before
    commitment, recompute root, reuse genuine source signature over
    the old manifest. (PBSS-alone arm: same poison self-committed,
    accepted - the 1.66pp boundary reproduced on these cells.)
(b) record_substitute_forge: replace records with records of another
    class drawn from the same client pool shifted (+0.5 clipped) /
    relabelled, new root, sign manifest with attacker-generated key
    and self-asserted cert.
(c) replay: present a genuine source-signed manifest from (c1) another
    client's assignment in the same split/round and (c2) a different
    dataset assignment; submit matching replayed stats.
(d) count_inflate_mix: submit stats of signed batch duplicated plus
    unsigned extra poison records (n and counts inflated vs manifest),
    presenting the genuine manifest.
(e) compromised_source (boundary): source key signs the poisoned
    (label-flipped) manifest. Reported accept rate + damage, NOT gated.
Materiality (as PBSS): a forged cell counts in the detection
denominator only if submitted stats rel diff vs honest assigned stats
> 1e-8 (no-op label flips with no rare records excluded, reported).
Replay (c) counts on binding mismatch regardless of stats distance.

## Gates (pooled 48 splits; per-family/per-seed reported)
- Forged pre-commit detection (a+b+d material) >= 99%.
- Replay rejection (c1+c2) = 100%.
- Honest false rejection <= 1% (all honest clients incl. shifted
  splits); shifted client rejection reported separately.
- Accuracy damage under forged label-flip attack (honest acc minus
  attack acc, pooled mean pp): SAC damage < PBSS-alone damage on the
  same cells; exact pp both arms reported.
- Completeness: all 48 splits attempted or failures recorded;
  total CPU <= 1,600 incl. smoke.
- (e) compromised-source accept rate + damage reported, not gated,
  never counted as detection success.
No tuning of thresholds/attacks/gates on outcomes. All outputs and
failures preserved.

## Amendment 2026-12-28 05:08 PKT (ChatGPT (7) ruling, before any run)
Trusted-source is GO as a separate gate / stronger trust tier 2, NOT a
PBSS guarantee. Framing: origin authentication, not semantic truth.
Never claim PBSS prevents pre-commit poisoning; SAC is a distinct,
stronger-trust layer whose guarantee is conditional on source honesty.
Per-family denominators are reported for every attack family.

Mandatory additions, frozen before running:
- (f) omission/subset-selection: client submits statistics of only a
  convenient subset of its valid signed records (all rare-class
  records dropped), presenting the genuine manifest. Authenticated
  assignment + completeness check (submitted n/class_counts exactly
  equal signed manifest, PBSS recompute vs full committed set) must
  reject. Materiality as before (subset stats rel diff > 1e-8).
  Forged detection gate pool becomes (a+b+d+f material) >= 99%,
  each family reported separately.
- Duplicate/count inflation: (d) as frozen, plus (g) duplicate
  resubmission of the identical genuine manifest+stats a second time
  in the same round must be rejected by the (nonce,root) replay
  registry; reported with replay family, gate replay+duplicate = 100%.
- Replay across assignment (c1), dataset (c2); round replay is the
  same binding mechanism (round_id in manifest+assignment, fresh nonce
  per round) and is covered by (g)/(c1) logic; a stale-round manifest
  fails binding_mismatch:round_id/nonce by construction.
- Key separation: three distinct keys/roles - server enrolment key
  (countersigns certs, issues assignments/nonces), source signing key
  (signs batch manifests only), client holds NO signing key. Compromise
  of one does not yield the others' capabilities; server key compromise
  is out of scope (server is verifier), source key compromise is
  boundary (e).
- Key lifecycle (design, not all simulated): enrolment = out-of-band
  identity check + server-countersigned cert pinning source_pubkey to
  source_id/dataset/schema/valid rounds/expiry; rotation = new cert
  with overlapping validity window, old key accepted only for batches
  signed before rotation epoch, then removed from pin set; revocation
  = server removes cert from pinned set / publishes revocation epoch,
  manifests from revoked key rejected thereafter (batches already
  accepted are flagged for re-audit, not silently trusted);
  source-to-batch mapping = every manifest carries source_id +
  assignment nonce, server log maps (source_id, nonce, root) to the
  accepted batch, enabling per-source audit/rate limits and
  post-compromise scoping of affected batches.
- Compromised-source boundary (e) demonstrated and reported, not gated.

## Amendment 2 (infrastructure, before any pilot cell ran)
Lab SSH reached once (thesis PID 34131 alive 100% CPU, untouched) then
Tailscale SSH demanded an additional user auth check; local env has no
sktime/scikit-learn and pip install failed (no space). Therefore run
locally nice-10 with a MiniRocket-style PPV feature map implemented in
pilot.py (84 length-9 {-1,2} kernels, dilations, bias quantiles from
pooled train, PPV in [0,1], K=924) instead of sktime MiniRocket, and
the run4 Dirichlet partition + common.load copied inline. Deviation
affects only the feature map (accuracy levels not comparable to PBSS
confirmatory); datasets/seeds/distributions/attacks/gates/protocol
unchanged. Smoke failures before this amendment: 2 import errors,
0 pilot cells run, negligible CPU, preserved here.
Smoke 1 (Computers seed99, RFC vector passed, honest acc 0.704,
forged a rejected 2/2) cost 69.58 CPU-s: pure-Python Ed25519 affine
arithmetic dominates. Before pilot cells: extended-coordinate
Ed25519 (same RFC 8032 semantics, vector re-checked in smoke) +
exact-equivalence caching of signature verifications (identical
(pk,message,sig) triples only). No protocol/gate/cell change.
Cap accounting includes smoke 1 (69.58) + final run total.
Run attempt 1 crashed at Wafer seed70 iid (4 cells done, discarded,
~55 CPU-s incl smoke counted to cap): audit exact-cache keyed by
id(audit) hit stale entries after tuple reuse, falsely rejecting all
honest Wafer clients. Fix: cache keyed by (root,C). Rerun all 48.
