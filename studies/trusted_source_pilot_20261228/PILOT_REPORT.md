# Fed2RC trusted-source pre-commit pilot report (2026-12-28)

**Verdict: v1 FAIL (damage gate), v2 PASS all preregistered gates.**
Separate stronger trust tier 2 (ChatGPT (7) ruling), NOT a PBSS
guarantee. Origin authentication, not semantic truth. Nothing
submitted/sent; manuscript/ledger untouched. Thesis PID 34131 seen
alive 100% CPU on lab (read-only), untouched; Waqas untouched.

## Design: Source-Attested Commitment (SAC) over PBSS
Key separation: server enrolment key (countersigns source certs,
issues assignments/fresh 128-bit nonces), source signing key
(Ed25519, signs batch manifests only, client never holds it), client
holds no signing key. Enrolment: server pins cert
{source_id, source_pubkey, dataset_id, schema_hash, valid rounds,
expiry} after out-of-band identity check. Collection: source observes
records, salted Merkle root over (record_id,label,features), signs
manifest {dataset,round,client pseudonym,source_id,nonce,n,
class_counts,root,schema,expiry}; v2: source also registers manifest
with server before statistics. Verification (all required): pinned
cert + countersignature, exact binding to assignment
(dataset/round/client/nonce/schema/expiry), (nonce,root) replay
registry, source signature under pinned key, submitted n/counts
exactly manifest (completeness), PBSS audit recompute root exact +
stats rel diff <=1e-8. Fallback statistical screen (class-TV>0.5) is
diagnostic only, never overrides/rescues attestation.
Key lifecycle (design; rotation/revocation not simulated): rotation =
new cert, overlap window, old key only for pre-rotation batches;
revocation = remove pin/publish epoch, later manifests rejected,
accepted batches flagged re-audit; source-to-batch mapping via
(source_id,nonce,root) server log for audit/rate-limit/compromise
scoping.
v2 salvage: on verification failure, substitute auditor-recomputed
Stats(registered signed records), weight 1 (else weight 0 without
audit access). Forging client can neither poison nor exclude its
honest signed data; cost: client compute redundant where salvage
exists (tier-2 tradeoff, stated plainly).

## Trust added / remaining attacks / privacy
Added trust: source honest + key uncompromised + actually observed
signed records; enrolment identity binding; server nonce/registry;
auditor record access (already in PBSS). Remaining: compromised/
colluding source, poison before source signing, rubber-stamping
uploads (=self-commit collapse), selective collection/omission by
source itself, Sybil enrolment, key theft pre-revocation.
Privacy: manifest reveals n + exact class counts (needed for stats
checking), binding links batch-client-round (pseudonyms mitigate),
source sees raw records (trust shifted, not removed), salted leaves
only help while salt secret.

## Cells / execution
6 fresh UCR datasets Adiac, AllGestureWiimoteX, FiftyWords, ShapesAll,
Wafer, WordSynonyms; v1 seeds 70/71, v2 fresh seeds 72/73; iid/
beta0.5/beta0.1/shifted (source-observed +0.25); N=10, 2 malicious,
K=924. 48/48 splits each version. Local nice-10 (lab SSH auth check
blocked after one read-only check; local sktime absent, pip no space)
with MiniRocket-style PPV feature map deviation (accuracy levels not
comparable to PBSS confirmatory; protocol/gates unchanged).
Pure-Python Ed25519, RFC 8032 vector verified in smoke.
CPU: v1 454.86 + smokes/crash ~158 = ~613/1,600. v2 452.54/1,600
(second cap; plus one crashed v2 attempt ~10 CPU-s in smoke).

## Results (per-family denominators)
v1: forged detection 301/301 material (a label-flip forge 43/43
source_sig_invalid; b record-substitute+attacker key 96/96
cert_not_pinned; d count-inflate mix 96/96 count_mismatch;
f omission/subset 66/66 count_mismatch). Replay/duplicate 288/288
(c1 other-client 96/96 binding client_id; c2 other-dataset 96/96
cert_not_pinned; g duplicate resubmit 96/96 replay registry).
Honest false rejection 0/384, shifted 0/12. Honest acc 68.40%.
**Damage FAIL: SAC 4.147pp vs PBSS-alone 0.433pp** under forged
label-flip: exclusion of 2/10 clients costs more than the weak
rare->majority poison (material 43/96). PBSS-alone accepted poison
43/43 material (boundary reproduced).
v2 (salvage): forged detection 279/279 (a 34/34, b 96/96, d 96/96,
f 53/53); replay/duplicate 288/288; honest rejection 0/384
(reasons all ok 480/480), shifted 0/12; honest acc 68.59%.
**Damage PASS: SAC-v2 0.000pp vs PBSS-alone 0.971pp** (salvage
restores signed honest stats exactly).
Compromised source (e, boundary, not gated): v1 accepted 43/43
material, damage 0.433pp; v2 accepted 34/34, damage 0.971pp
(= PBSS-alone poison damage). Signed poison is accepted, always.
Screen diagnostic (v1): flags honest 164/384, shifted 7/12, poison
24/96 - confirms it must not gate.

## Allowed / forbidden claims
Allowed: "With an enrolled trusted collector signing assignment-bound
batch manifests (tier-2 trust), client-side pre-commit forgery,
substitution, omission, count inflation and replay were rejected
279/279-301/301 material cases across 6 fresh datasets, with zero
honest/shifted rejection; with registered-manifest salvage, forged-
attack accuracy damage was 0.000pp vs 0.971pp PBSS-alone on v2 cells."
Forbidden: PBSS prevents pre-commit poisoning; SAC proves labels
semantically true; protection vs compromised/colluding source or
pre-source poison; general Byzantine robustness; damage reduction
without audit-access salvage (v1 exclusion damage 4.147pp);
comparing these accuracy levels to PBSS confirmatory (feature map
differs).

## Weaknesses
Single simulated source, no rotation/revocation simulation, no
network adversary beyond replay/substitution, pure-Python crypto
(protocol logic only), poison family weak (rare->majority; material
~40% of malicious cells), c2 rejected at cert layer before binding
check, salvage assumes auditor records (privacy/compute cost),
feature-map deviation, 2 seeds/version, no source-omission attack
(source itself dropping records is undetectable by design).

## Theory note (see THEORY_NOTE.md)
Duplicate-last Merkle padding makes the root alone ambiguous about
leaf count (root([a,b,c]) = root([a,b,c,c])). The root is never used
as a count commitment: batch completeness rests on the source-signed
leaf count n and exact class counts in the manifest, checked exactly
against submitted statistics and auditor recomputation over the
committed records; this authenticated count is load-bearing.
Committed records are feature rows (K=924 float64), not raw series:
the feature transform must run inside the trust boundary or be
deterministically reapplied under the pinned schema_hash, else
pre-feature poisoning would be honestly signed.
