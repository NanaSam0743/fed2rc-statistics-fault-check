# Fed2RC PBSS pilot preregistration (2026-12-28, Saqib decision: solve the problem, cap 1,200 CPU-s)

Separate exploratory study; manuscript unchanged until result + ChatGPT (6) gate.
No submission/upload/send. Allocation: 150 feasibility, 700 main, 250
adaptive/boundary, 100 audit; hard total cap 1,200 CPU-s incl. smoke.

## Design: Provenance-Bound Sufficient Statistics (PBSS)
New information = independently fixed record assignment. Before statistics,
the server/authority assigns each client a record manifest and commits it:
leaf_i_j = SHA256(salt_i || record_id || label || feature-row bytes),
Merkle root per client, salted so the root alone does not leak membership.
Client returns (A_i, B_i, n_i, class counts). Verification (audit transcript):
recompute root from the committed manifest and recompute
S_i = Stats(assigned records); accept iff root exact, counts exact, and
relative Frobenius difference of A and B vs recomputed <= 1e-8.
Accepted weight 1, rejected weight 0. No similarity/support/shift judging:
an unusual but committed honest distribution verifies exactly.
Honest boundary stated in advance: (a) verification recompute needs audit
access to committed records (hashes alone cannot verify statistics);
(b) pre-commit poisoning (attacker poisons data/labels before commitment)
verifies and is NOT expected detectable; measured as boundary, not gated;
(c) self-committed manifests give no protection against the committer.

## Frozen cells
Datasets DistalPhalanxTW, ECG5000, Plane, SyntheticControl, Earthquakes,
WormsTwoClass; fresh seeds 30 (primary) and 31 (held-out, same gates
reported separately); distributions iid, beta=0.5, beta=0.1 severe,
shifted (beta=0.5 + one honest minority client's assigned features +0.25
clipped [0,1] BEFORE commitment, i.e. shifted assigned data).
N=10, 2 designated malicious, K=924, lambda=1, authenticated counts.
48 split tasks + 1 synthetic exactness/tamper task. Partition failures
recorded, not replaced. Smoke on Ham seed99 counts to feasibility.

## Arms
C0 existing full defence (defence_weights wA); PBSS_server (verify vs
server-assigned committed manifest); oracle (malicious weight 0 diagnostic);
PBSS_self_poison (self-committed poisoned manifest, boundary arm).

## Attacks (post-assignment statistic tampering, attacker knows protocol/tolerance)
pair_gram_perm (A exact, B class columns rotated), scale (A,B x4),
gaussian (A+0.1I scaled noise, B noise), labelflip_stats (B rare/majority
columns swapped), class_targeted_stats (B rare column replaced by majority),
moment_mimicry_stats (B class columns shifted toward next class mean),
adaptive_tol (B perturbed within relative tolerance 5e-9; boundary,
damage measured, detection not gated).
Pre-commit poisoning boundary: malicious record labels rare->majority flipped
before commitment; statistics honestly computed from poisoned committed data.

## Gates (primary PBSS_server, pooled; seed31 held-out reported separately)
Exactness 100% synthetic (honest W = exact ridge, root verify, single-record
label tamper detected); post-assignment material tamper detection >=99%
(6 material attacks x malicious clients); honest false rejection <=1%;
honest cost PBSS-C0 >=-0.5pp overall, >=-1.0pp severe, minority-class
>=-0.5pp; no low-support/shift rejection (shifted honest PBSS rejection
rate = 0 and <= C0); hashes exact (all honest roots verify); total <=1,200.
Fail-fast: synthetic exactness failure stops. No tuning/rerun/extension on
pilot cells. Atomic flock budget ledger, reserve 40 CPU-s/task, checkpoints,
lab nice-10, thesis PID 34131 and Waqas untouched (guard per claim: thesis
pid alive + MemAvailable>=4GiB). Weakness/fail: consult ChatGPT (6) via
parent before any extension/rerun/spend or manuscript claim.
