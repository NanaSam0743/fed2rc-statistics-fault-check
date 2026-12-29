# Fed2RC PBSS provenance-chain study preregistration (2026-12-28)

Per ChatGPT(7) weakness consult 04:38-04:40 PKT + Saqib instruction
(try variants until paper-writable pass, no permission needed).
Purpose: test provenance chain with INDEPENDENT ground truth (mutation
applied post-commit), not the tautological rel>TOL denominator of
pilot-2. No manuscript claim beyond protocol conformance until result;
no submission/send. Thesis/Waqas untouched (local synthetic, <100 CPU-s
hard cap, well under ChatGPT 1,600 cap).

## Protocol (standalone implementation, tol 1e-8 unchanged)
Leaf = SHA256(salt, assignment_id, client_id, preprocessing_version,
record_idx, label, record float64 bytes). Merkle root over ordered
leaves. Submission = assignment_id, nonce, preprocessing_version,
presented root, A, B, n, counts. Verifier accepts iff assignment/nonce/
version match committed values, presented root == committed root,
counts exact, recomputed A/B from committed records rel diff <=1e-8.

## Frozen panels
Seeds 50 and 51, 50 panels each = 100 panels. Per panel N=10 clients,
2 malicious, C=4 classes, K=64 features, client sizes 40-120.
Distributions rotate iid / label-skewed (minority-heavy) / shifted
(features +0.25 clipped before commitment). Synthetic records are the
correct substrate: provenance is a protocol property, ground truth is
the applied mutation, independent of verifier discrepancy.

## Mutation families (ground truth = mutation applied; 200 trials each)
1. record_substitution: one record changed post-commit, stats recomputed
   from mutated records, original root presented.
2. label_substitution: one label changed post-commit, stats recomputed.
3. manifest_substitution: another client's root/assignment presented.
4. preprocessing_substitution: version tag changed + stats from
   re-transformed features.
5. statistic_only: submitted A scaled x4, root honest.
6. replay: submission replayed from a different assignment/nonce.
7. aggregate_preserving_idx_swap: record indices of two records swapped
   in presented leaves; A/B exactly unchanged, root changes (idx binding).
Boundary (reported, not gated): pre-commit label poisoning (committed
after poisoning) expected accept; adaptive within-tolerance stat change.

## Gates
- Honest verification 100% (all clients, all distributions incl.
  skewed/shifted; false rejection 0).
- Each mutation family detection >=99% (ground-truth denominator).
- Aggregate-preserving family detection >=99% despite A/B exact.
- Total CPU-s <=100. No tuning on outcomes; failures preserved exact.
