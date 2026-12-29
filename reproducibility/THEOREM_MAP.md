# Theorem -> implementation / trust-assumption map

Sources: manuscript appendix ll.640-750; `pbss_theory_20261228/THEORY.md`;
`pbss_provenance_audit_20261228.md` (schema audit). Three commitment schemas
exist and must not be conflated:

| Schema | Where | Leaf binds | Submission presents | Detection mechanism |
|---|---|---|---|---|
| A. Early/confirmatory leaf | pilot1, pilot2, confirmatory (`confirmatory.py:manifest/verify`) | salt16, idx, label, float64 row | (A,B,n,counts) only; no root/ids/nonce/version | auditor recompute of root+stats from committed records; exact counts; rel diff <= 1e-8 |
| B. Fuller binding PBSS-LEAF-v2 | integration, SAC-integration, non-UCR (`integration.py:leaf_hash/enrol/verify`) | salt, assignment_id, client_id, prep_version, nonce, idx, label, row; length-prefixed, domain-separated; authenticated leaf count in root_commit | ids, nonce, version, presented root_commit, A, B, counts | presented-value exact match + auditor recompute |
| B'. Provenance synthetic | provenance.py | salt, assignment, client, version, idx, label, row concatenated (NO length-prefix/domain tag, no leaf-count in root) | aid, nonce, ver, root, A, B, n, counts | exact match + recompute |
| C1. SAC Ed25519 | trusted-source pilot (`pilot.py`, pure-Python RFC 8032) | source-signed manifest {dataset,round,client pseudonym,source_id,nonce,n,class_counts,root,schema,expiry}, pinned cert, replay registry | manifest + stats | signature/binding/count checks; v2 salvage from registered records |
| C2. SAC HMAC | SAC-integration, non-UCR (`experiment.py:sign_manifest/sac_verify`) | HMAC-SHA256 manifest, symmetric key held server-side (client holds no key; NOT a public-key source signature) | manifest + stats | HMAC/binding/count checks + salvage |

Manuscript l.578 describes schema B; its confirmatory limitation sentence
correctly restricts schema-A evidence. Any claim of manifest/id/nonce/version
substitution detection rests on B/B' (+C), never on the confirmatory 948/948.

## Theorems (manuscript appendix) -> checks / assumptions
1. **Provenance soundness vs committed object** (accepted => counts exact,
   stats within rel tol of committed rows; norm-scaled perturbation bound,
   tau*a1 ~2e-3 at K=924, no W-accuracy-1e-8 claim).
   Applies: A, B, B', C (statistics-vs-committed-records part).
   Implementation: `verify` recompute + tol 1e-8 in each study;
   numeric bound: `pbss_theory_20261228/verify_bound.py` +
   `verify_bound_spectral.py` (saved outputs PASS; margin-condition flips 0).
   Trust: trusted fixed commitment, canonical encoding, authenticated leaf
   count (B/C; in A the count is server-held), audit access to committed
   feature rows, SHA-256 collision resistance. NOT semantic authenticity.
2. **Completeness** (honest submission accepted, up to float error << tol).
   Applies: all schemas. Evidence: honest false rejection 0/480, 0/960,
   0/640, 0/1,280, 0/3,000; honest max rel diff 0.0 (confirmatory).
   Trust: same as (1); deterministic preprocessing inside trust boundary.
3. **Statistic-only impossibility** (A,B alone cannot distinguish identical-
   statistics record collections). Applies: motivates B; evidence:
   provenance aggregate-preserving idx-swap 200/200 detected only via root.
   No implementation check possible for the impossibility itself (proof).
4. **PBSS detects post-commit substitution** (presented root/id/nonce/version
   mismatch or material stat tamper => reject, above tolerance).
   Applies: substitution part ONLY to B/B'/C; material-tamper part also to A.
   Evidence: provenance 1,400/1,400; integration 688/688 + 7/7 failure
   injection; confirmatory 948/948 for stat tamper only.
   Within-tolerance tampers undetectable by construction (192/192 no-op
   adaptive_tol cells in confirmatory; reported, not hidden).
5. **Pre-commit poisoning undetectable** from committed records without
   independent origin information. Evidence: provenance 200/200 accepted;
   integration 128/128; SAC compromised-source 256/256 (UCR), 600/600
   (non-UCR) accepted. Trust boundary, not a defect claim.
6. **Integration corollary** (PBSS gate then Fed2RC weights on accepted set;
   rejected weight exactly 0; no inheritance of shifted-honest preservation,
   no Byzantine/accuracy/privacy guarantee). Evidence: integration +
   SAC-integration + non-UCR zero-weight and audit-replay counts
   (TRACEABILITY.md); shifted final rejection 16/16, 32/32, 36/60.

## Trust assumptions that remain load-bearing (all schemas)
Trusted assignment/enrolment (incl. authenticated counts), auditor access to
committed feature rows (no privacy), feature transform inside trust boundary
or deterministically reapplied under pinned version, salt secrecy for leaf
privacy, single simulated source + no rotation/revocation in C1/C2, HMAC key
custody in C2 (server-held symmetric key is weaker than C1 pinned Ed25519:
any key holder can forge; manuscript states this).
