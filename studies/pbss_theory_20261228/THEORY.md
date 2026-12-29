# PBSS + Fed2RC theory note (2026-12-28)

Scope per Saqib 28 Dec + ChatGPT(7) ruling 05:08 PKT: provenance soundness
vs the committed object only; completeness with exact/floating tolerance
distinguished; ridge perturbation bound + margin condition, **no universal
accuracy guarantee**; two scoped impossibilities. Forbidden claims:
universal poisoning resistance, universal accuracy from tolerance,
privacy-preserving. Manuscript NOT edited by this note. No submission/send.

Grounding: manuscript `sec:pbss` in
`files/fed2rc-paper/fed2rc_paper_phase2_final.tex`; confirmatory report +
preregistration in `../pbss_confirmatory_20261228/` (PASS: 948/948 material
tampers, 0/960 honest false rejection, tol 1e-8, K=924, lambda=1);
provenance synthetic study in `../pbss_provenance_20261228/`.

**Implementation-vs-description gaps found while grounding (must fix or
disclose before any theory claim is attached to the experiments):**

1. Confirmatory leaf = `SHA256(salt || idx(8B LE) || label(4B LE) ||
   float64 feature row)`. It does **not** explicitly bind assignment id,
   client id, preprocessing version, or nonce; binding there is only via
   the server-side association of (salt, root) with the client. The
   provenance study and the manuscript text describe the fuller binding.
   Theorems below are stated for the fuller protocol; the confirmatory
   instantiation satisfies them only under the extra assumption that the
   server's (client -> salt, root, committed records) association is
   itself authenticated and never attacker-controlled.
2. Committed "records" in the experiments are post-preprocessing feature
   rows Z (MiniRocket PPV, in [0,1]^K), not raw series bytes. So what is
   bound is the feature matrix actually used, which is exactly what the
   statistics need — but "record bytes"/"preprocessing substitution"
   wording must say features/preprocessing-version, not raw records,
   unless raw bytes are what gets hashed in a future instantiation.
3. Merkle implementation duplicates the last node on odd levels. With
   duplicate-last padding, leaf lists [a,b,c] and [a,b,c,c] have the same
   root. The exact-count check (presented/committed n_i and counts) is
   therefore load-bearing: leaf count must be authenticated and checked,
   or the tree must use a length-committed/domain-separated padding.
4. Leaf field widths are fixed (salt 16B, idx 8B, label 4B, row 8K B), so
   the confirmatory encoding is injective given fixed K. The fuller
   protocol (string ids, version, nonce) needs canonical length-prefixed
   encoding + domain separation; assumed explicitly below (A4), not
   present in code yet.

---

## 1. Protocol model, threat model, assumptions

**Objects.** Clients i=1..m. Client i is assigned records
D_i = {(x_ij, y_ij)}_{j=1}^{n_i} with record ids r_ij, preprocessing
version v (feature map phi_v, here MiniRocket PPV with agreed biases,
K=924, features z_ij = phi_v(x_ij) in [0,1]^K), one-hot Y_i.
Sufficient statistics: Stats(D_i) = (A_i, B_i, n_i, counts_i),
A_i = Z_i^T Z_i, B_i = Z_i^T Y_i. Aggregate over weights w_i in [0,1]:
A = sum w_i A_i, B = sum w_i B_i, W = (A + lambda I)^{-1} B, lambda > 0
(lambda=1 in experiments), columns of W normalised before prediction.

**PBSS protocol (as described; see gaps above for as-run).**
- *Commit (before statistics):* a trusted assigner fixes D_i, assignment
  id a_i, client id i, version v, nonce eta_i, salt s_i. Leaf
  L_ij = H(enc(s_i, a_i, i, r_ij, v, eta_i, y_ij, record/feature bytes));
  Merkle root R_i over (L_i1..L_i,n_i) in index order. The tuple
  (a_i, i, v, eta_i, n_i, counts_i, R_i) is fixed in trusted storage
  before any submission is accepted ("trusted fixed root").
- *Submit:* client sends (a_i', eta_i', v', R_i', A_i', B_i', n_i',
  counts_i').
- *Verify (audit-access version, the one evaluated):* verifier holds /
  can access the committed records D_i. Accept iff a_i'=a_i, eta_i'=eta_i,
  v'=v, R_i'=R_i, n_i'=n_i, counts_i'=counts_i exactly, and
  max( ||A_i'-A_i*||_F/(||A_i*||_F+eps0),
       ||B_i'-B_i*||_F/(||B_i*||_F+eps0) ) <= tau,
  where (A_i*,B_i*) = Stats(D_i) recomputed by the verifier,
  tau = 1e-8, eps0 = 1e-12. Accept => weight 1 (PBSS alone) else 0.
- *Root-only variant (NOT evaluated; theory only):* verifier holds only
  the trusted tuple incl. R_i; client opens records; verifier checks the
  opening hashes to R_i and recomputes Stats from the opening.

**Threat model.** Adversary controls any subset of clients after
commitment: arbitrary computation, arbitrary submitted matrices/counts/
roots/ids, collusion, knowledge of protocol, tau, other clients'
submissions, and its own committed records and salt. Adversary does not
control the assigner, trusted storage, verifier, or honest clients'
records. Pre-commit control of D_i is modelled separately (Prop. 2): it
is outside PBSS protection by design.

**Assumptions.**
- A1 Trusted assignment: D_i, counts_i, a_i, v are fixed by a party the
  verifier trusts, before submission; enrolment counts are authenticated
  (same assumption as base Fed2RC).
- A2 Audit access (evaluated version): verifier can recompute Stats(D_i)
  and R_i from the committed records. This is an integrity/accountability
  assumption, **not** privacy: whoever audits sees the records/features.
- A3 Hash: H is collision-resistant (needed only for the root-only
  variant and third-party/non-repudiation use; see Thm 3 remark — the
  audit-access version's detection is deterministic and needs no hash
  assumption for soundness vs D_i).
- A4 Canonical injective encoding enc(.) with domain separation and
  authenticated leaf count n_i (closes duplicate-last padding ambiguity).
- A5 Authenticated binding of (client, a_i, eta_i, v, R_i, counts_i):
  nonce/assignment/version checks are equality against trusted values;
  a fresh nonce per assignment prevents cross-assignment replay.
- A6 Preprocessing binding: v identifies phi_v exactly, including shared
  MiniRocket biases; committed feature rows are those phi_v produces
  (bias-averaging phase honest, as in base Fed2RC). PBSS binds the
  version tag and the committed features; it does not prove phi_v was
  applied to raw records unless raw bytes are committed and phi_v is
  recomputed by the auditor.
- A7 lambda > 0; committed A_i* PSD (true by construction Z^T Z).

What is **not** assumed/proved: semantic authenticity of D_i (labels
correct, records genuine, distribution representative), privacy,
availability (a client can always refuse / be rejected, losing its data),
Sybil resistance beyond A1/A5, secure aggregation compatibility.

---

## 2. Theorem 1 (provenance soundness, vs committed object only)

**Statement.** Under A1, A2, A4, A5, A6 (A3 not needed), if the verifier
accepts client i's submission, then:
(i) counts_i' = counts_i and n_i' = n_i exactly;
(ii) ||A_i' - A_i*||_F <= tau (||A_i*||_F + eps0) and
     ||B_i' - B_i*||_F <= tau (||B_i*||_F + eps0),
     where (A_i*, B_i*) = Stats(D_i) for the committed D_i;
(iii) [aggregate perturbation] Let S be the accepted set with final
     weights w_i in [0,1] (PBSS gate times any downstream Fed2RC
     weight), A* = sum_{i in S} w_i A_i*, B* likewise,
     W* = (A* + lambda I)^{-1} B*, and W~ the same aggregate built from
     submitted matrices. Write dA = A~ - A*, dB = B~ - B*,
     a1 = sum w_i (||A_i*||_F + eps0), b1 = sum w_i (||B_i*||_F + eps0).
     Then ||dA||_2 <= ||dA||_F <= tau a1 and ||dB||_2 <= tau b1, and:
     (a) if the submitted aggregate A~ is PSD (e.g. downstream PSD check
         enforced per client, hence for the weighted sum) and lambda>0,
             ||W~ - W*||_2 <= ||dB||_2/lambda + ||dA||_2 ||B*||_2/lambda^2
                            <= tau b1/lambda + tau a1 ||B*||_2/lambda^2;
     (b) in general, if ||dA||_2 < lambda + lambda_min(A*) (sufficient:
         tau a1 < lambda, since A* PSD),
             ||W~ - W*||_F <= (||dB||_F + ||dA||_2 ||W*||_F)
                              / (lambda + lambda_min(A*) - ||dA||_2)
                            <= (tau b1 + tau a1 ||W*||_F)/(lambda - tau a1).
     If tau a1 >= lambda + lambda_min(A*) and A~ is not known PSD, no
     bound is claimed: A~ + lambda I could in principle be near-singular
     (within-tolerance indefinite perturbation), and the tolerance alone
     does not exclude it.
(iv) [margin condition] For a test feature z, each class score moves by
     at most ||z||_2 ||W~ - W*||_2 (pre-column-normalisation). Hence if
     the top-two score margin of W* at z exceeds
     2 ||z||_2 ||W~ - W*||_2, the predicted class at z is unchanged.
     With z in [0,1]^K, ||z||_2 <= sqrt(K). This is a per-point margin
     statement, **not** an accuracy guarantee: points with smaller
     margin may flip, and no bound on their fraction follows from tau.

**Proof.** (i),(ii) are the acceptance conditions verbatim; the verifier
recomputes (A_i*,B_i*) from committed D_i (A2), so acceptance is
deterministic equality/tolerance against ground truth, not a
probabilistic test. (iii) Triangle inequality over i in S with w_i<=1
gives the dA/dB bounds; ||.||_2 <= ||.||_F. Identity:
W~ - W* = (A~ + lambda I)^{-1} (B~ ) - (A*+lambda I)^{-1} B*
        = (A~ + lambda I)^{-1} (dB - dA W*),
since (A~ + lambda I) W* = B* + dA W*. For (a): A~ PSD and lambda>0 give
||(A~+lambda I)^{-1}||_2 <= 1/lambda; also ||W*||_2 <= ||B*||_2/lambda
(A* PSD). Submultiplicativity gives (a). For (b):
lambda_min(A~) >= lambda_min(A*) - ||dA||_2 (Weyl), so
||(A~+lambda I)^{-1}||_2 <= 1/(lambda + lambda_min(A*) - ||dA||_2) when
the denominator is positive; lambda_min(A*)>=0 and ||dA||_2<=tau a1 give
the sufficient condition and the second inequality. (iv) Cauchy-Schwarz
per score; top score falls by at most delta=||z||_2||W~-W*||_2 and every
other rises by at most delta, so margin > 2 delta preserves argmax. QED.

**Tolerance semantics, honestly.** tau is *relative Frobenius per
client*, so the absolute budget scales with ||A_i*||_F, which at paper
scale is large: in synthetic K=924, n_i=100 trials a1 ~ 1.5-1.9e5 over
10 clients, i.e. tau a1 ~ 1.5-1.9e-3, and an adversarially aligned
within-tolerance perturbation moved W by ~1.6e-3 in Frobenius norm
(bound (b) ~3-5e-3; bound (a)'s closed form via ||B*||_2/lambda^2 is
far looser, ~5, because ||W*|| << ||B*||/lambda in practice). So
"tau=1e-8" must never be paraphrased as "W accurate to 1e-8": the
guarantee is exact consistency up to a norm-scaled tolerance, with the
perturbation bound above. Empirically the within-tolerance adaptive
attack caused 0.00pp damage in the confirmatory study; that is a
measured result, not a theorem. Column normalisation of W (manuscript
Sec. setting) is outside (iv): normalised-column deviation is bounded
by 2||w_c - w_c*||/||w_c*|| per column c, which blows up if a class
column is near zero (e.g. absent class); no uniform normalised-score
bound is claimed.

**Numerical verification.** `verify_bound.py` (+ output): 250 synthetic
trials, K in {30..924}, C in {2..52}, lambda in {1e-3..100},
tau in {1e-8..1e-2}, random and adversarially aligned perturbations at
exactly the tolerance boundary, weights in [0,1]. Bound (b) held in all
210 non-vacuous trials (40 trials at tau=1e-2 were vacuous,
tau a1 >= lambda, as the theorem states); min slack 1.23x; identity
error <= 3e-11. `verify_bound_spectral.py`: 228 trials, bounds (a)/(b)
spectral forms held whenever their hypotheses held (min slack S2 1.21x;
S1 slack huge, confirming looseness); margin condition checked on
34,259 synthetic points satisfying it, 0 prediction flips. PASS.

---

## 3. Theorem 2 (completeness)

**Statement.** An honest client submitting Stats(D_i) computed from the
committed records, with correct (a_i, eta_i, v, R_i, counts_i), is
accepted: in exact arithmetic the relative differences are 0 <= tau and
all equality checks pass. In floating point, acceptance holds provided
the client's and verifier's computations of (A_i, B_i) differ by relative
Frobenius error <= tau.

**Proof.** Substitution into the acceptance predicate. QED.

**Floating-point quantification (the part a reviewer will probe).**
If both sides sum identical float64 feature rows, the only difference is
summation order/rounding: each A entry is a sum of n_i products in [0,1];
naive summation relative error O(n_i u), pairwise O(u log n_i),
u = 2^-53 ~ 1.1e-16. Even n_i = 1e5 naive gives ~1e-11 << tau=1e-8,
with Frobenius-relative error of the same order (entries non-negative,
no cancellation: A_i, B_i entries are sums of non-negative terms — this
non-negativity is what makes the bound clean). Observed: honest
recompute max relative difference 0.0 in the confirmatory study
(identical arithmetic path), 0/960 false rejections; 0/1000 in the
synthetic provenance study. **Caveat:** if the client recomputes features
from raw records with a different MiniRocket implementation, bias
rounding, or float32 pipeline, feature differences are *not* bounded by
rounding analysis and completeness can fail; completeness therefore
requires either committed feature bytes as the input to Stats on both
sides, or a bit-exact specified phi_v. Version tag v alone does not
guarantee bit-exactness.

---

## 4. Theorem 3 (aggregate-preserving substitution) + Prop. 1 (statistic-only impossibility)

**Proposition 1 (statistic-only verifier cannot see aggregate-preserving
substitution).** Stats is non-injective: distinct record multisets /
index assignments / label assignments can give identical (A, B, counts)
(e.g. permuting record indices; swapping two records with equal feature
rows but different ids; the confirmatory no-op column swaps). Any
verifier whose input is only (A', B', counts') — including every
plausibility/feasibility/statistical check on the matrices alone —
returns the same verdict on the substituted and original submissions.
Hence no such verifier can detect aggregate-preserving substitution,
even in principle. Proof: identical inputs => identical outputs
(deterministic) / identical output distributions (randomised). QED.

**Theorem 3 (PBSS detects it, scoped).** Under A1, A2, A4, A5: if a
submission's presented root R_i' != R_i, or its (a_i', eta_i', v',
counts_i') differ from the trusted tuple, it is rejected regardless of
(A_i', B_i') — including when (A_i', B_i', counts_i') are exactly the
committed statistics. In particular an index swap / manifest substitution
that leaves (A,B,counts) unchanged but changes the ordered leaf list is
rejected whenever the presented root is honestly computed from the
substituted manifest (root differs, by A4 injectivity of the leaf
encoding and Merkle structure with authenticated leaf count) — and if
the attacker instead presents the original R_i with substituted
statistics, Thm 1(ii) bounds the statistics to Stats(D_i) anyway.
*Root-only variant:* under A3 additionally, a client opening records
D' != D_i (as ordered, id-bound leaf list) that verify against the
trusted root R_i yields a hash collision: at the highest tree node
where the two computations differ, two distinct inputs hash to the same
output (standard Merkle binding argument, fixed tree shape/leaf count
by A4). So root-only soundness is computational (reduction to collision
resistance), while audit-access soundness is deterministic: the verifier
holds D_i and needs no hash assumption to detect deviation from D_i;
the root there provides binding for third parties / later audit /
non-repudiation, not detection power for the auditor itself.

**Honest limits.** Thm 3 says substitution *relative to the committed
manifest* is detected. It does not say the committed manifest was the
"right" data (Prop. 2), and a substitution that changes neither the leaf
list nor the statistics (e.g. swapping byte-identical records with
identical ids — i.e. no change at all) is vacuous. Replay across
assignments is excluded by (a_i, eta_i) equality (A5) only if nonces are
fresh per assignment and the trusted tuple is per-assignment.

---

## 5. Proposition 2 (pre-commit poisoning is undetectable by committed-record verification)

**Statement.** Let V be any verifier (deterministic or randomised) whose
view consists of the committed records D_i, the trusted tuple derived
from them, and the submission. Consider two worlds: (H) an honest client
whose genuine assigned records are D'; (P) an attacker assigned D who
poisons/relabels/replaces records *before* commitment so the committed
records are the same D', then submits Stats(D') honestly. V's view has
identical distribution in both worlds. Therefore
Pr[V accepts in P] = Pr[V accepts in H]; any V with completeness
(accepts honest) accepts pre-commit poisoning with the same probability.
No verifier of this form — PBSS included — can distinguish poisoned
commitment from genuine data, detect incorrect-but-committed labels, or
separate distribution shift from poisoning, without an additional
trusted signal about D_i's origin/semantics (trusted source/enrolment,
server root set, label audit, etc.).

**Proof.** Indistinguishability: the views are equal as random variables
by construction; acceptance is a function (possibly randomised with
independent coins) of the view. QED.

This matches measurement: pre-commit poisoning accepted 200/200
(synthetic) and 100% in confirmatory, damage ~ undefended (1.66pp vs
C0 1.67pp). It is the formal justification for the trusted-source /
trusted-assignment requirement: that assumption is not an implementation
shortcut, it is necessary for *any* provenance scheme of this form.
Corollary: PBSS + any statistic-only layer still cannot detect
pre-commit poisoning beyond what the statistic layer detects on its own
(the composed view adds only functions of (A',B',counts')).

---

## 6. Corollary (integration: PBSS gate, then Fed2RC weights)

**Statement.** Run PBSS verification first; compute Fed2RC weights
(base/joint/LOCO, w_i^F in [0,1]) on the PBSS-accepted set only; final
weight w_i = w_i^PBSS * w_i^F; aggregate submitted matrices with w_i.
Then every client contributing with w_i > 0 satisfies Thm 1(i)-(ii), and
the aggregate perturbation vs the committed-statistics aggregate *with
the same weights* satisfies Thm 1(iii)-(iv) (weights in [0,1] already
allowed there). Post-commit material tampering (relative difference
> tau, or root/id/count mismatch) contributes exactly zero.

**What does not compose.** (1) Honest preservation: the statistical
layer can still downweight/reject shifted or severe-skew honest clients
that PBSS accepts — measured: PBSS+C0 shifted rejection 100% vs PBSS 0%
(confirmatory); PBSS's shifted-honest preservation does **not** transfer
to the composition. (2) Byzantine robustness: pre-commit poisoned
clients pass PBSS (Prop. 2) and are then only as detectable as Fed2RC
alone makes them; no robustness guarantee is created. (3) Accuracy: no
accuracy bound vs oracle/undefended follows; rejecting a detected
tamperer also removes its honest data (measured residual damage
1.69pp/0.97pp in confirmatory), and downweighting changes effective
regularisation. (4) Privacy: unchanged, none claimed; audit access
(A2) is strictly more exposure than plaintext statistics. Ordering
matters: computing Fed2RC reference medians/MADs before PBSS gating
would let tampered submissions contaminate references; the corollary
requires PBSS first. *Repair variant (not evaluated):* with audit access
the server could substitute Stats(D_i) for a rejected submission instead
of weight 0, making the aggregate exactly the committed aggregate; that
strengthens (iii) to equality but changes the accountability semantics
and was not what was measured — do not claim it.

---

## 7. Complexity / communication

Per client: statistics O(n_i K^2) time (unchanged from Fed2RC), hashing
O(n_i K) feature bytes + O(n_i) hashes, submission O(K^2 + K C) numbers
(unchanged) + O(1) root/ids/nonce. Server/auditor: recompute
O(n_i K^2) per client, O(N K^2) total (N = total records) — this
dominates the base server cost O(m K^2 + K^3) and is the real price of
audit access; storage O(N K) committed features at the auditor/escrow.
Root-only variant: same client cost; opening communication O(n_i K) for
full opening (then verifier recompute as above), or O(s log n_i) hashes
for s spot-checked leaves — spot-checking gives only probabilistic
detection and was **not** studied; do not claim it. No extra rounds:
commit is pre-training, submission/verification is the existing one-shot
step plus O(1) metadata.

---

## 8. Hostile self-check

**Assumptions a top-tier reviewer will attack, in order of severity:**
1. *Audit access makes it degenerate:* "If the verifier has D_i, why
   does the client submit statistics at all? The server can compute
   Stats itself." — Correct as far as computation goes. PBSS's value is
   accountability/attribution (detect + identify deviation, binding
   commitment for later/third-party audit, escrowed records opened only
   on dispute, trusted assigner separate from aggregator). The paper
   must state this deployment story explicitly or reviewers will read
   PBSS as circular. It is an integrity layer under a changed trust
   model, not a defence improvement in the original model — manuscript
   already says standalone/not part of base defence; keep that.
2. *Trusted assignment is doing the heavy lifting* (Prop. 2 proves it
   must). Enrolment/count authenticity, assigner honesty, and
   record-to-client binding in a real federation are unsolved here.
3. *No privacy:* audit access + plaintext statistics; salt does not fix
   this (salt protects root against dictionary guessing only if secret
   and records low-entropy; it is not a privacy mechanism). Never
   "privacy-preserving".
4. *Tolerance is norm-scaled:* tau=1e-8 sounds absolute; actual W
   perturbation budget ~1e-3 at paper scale (Sec. 2). Within-tolerance
   adaptive attack measured 0.00pp damage, but the theorem permits
   ~1e-3 W movement; margin condition is the honest statement.
5. *Bound (a) is loose* (||B*||_2/lambda^2); bound (b) needs
   tau a1 < lambda (holds with ~500x headroom at paper scale,
   tau a1 ~ 2e-3, but a1 grows with N and ||A_i||_F; for very large
   federations the sufficient condition can fail — then PSD enforcement
   on submitted A_i, already in Fed2RC feasibility, is what saves (a)).
   State which form is used where; do not quote (a)'s closed form as if
   tight.
6. *Completeness bit-exactness:* different feature pipelines break it
   (Sec. 3 caveat); version tag != bit-exact spec.
7. *Encoding/tree details:* duplicate-last padding ambiguity (gap 3),
   missing id/version binding in confirmatory code (gap 1), feature
   rows vs raw records (gap 2), no domain separation yet (gap 4).
   Theory claims must match the instantiation actually run, or the
   code must be brought up to the described protocol and re-run.
8. *Column normalisation* breaks the clean margin statement for
   near-zero class columns.
9. *Detection != recovery:* rejection loses the tamperer's honest data;
   residual damage measured. Repair variant unmeasured.
10. *Composition honesty:* PBSS+C0 loses shifted-honest preservation
    (measured 100% rejection); any "best of both" wording is false.
11. *Counts:* PBSS authenticates counts only via trusted assignment
    (A1); it does not solve enrolment-count verification (manuscript
    already states this; keep).
12. *Availability/DoS, Sybil, dropout, partial participation:* unmodelled,
    same as base paper.

**Gaps in proofs:** none known in Thm 1-3/Prop 1-2 as scoped; they are
deliberately elementary (acceptance predicate + perturbation identity +
indistinguishability + Merkle binding). The risk is not proof error, it
is scope inflation in prose. Merkle binding reduction assumes fixed tree
shape/leaf count (A4); with duplicate-last padding and unauthenticated
length it fails — hence A4 is explicit.

**Allowed manuscript wording (examples):**
- "Under a trusted assignment with audit access to the committed
  records, an accepted submission's statistics equal the committed
  records' statistics up to relative Frobenius tolerance 1e-8, counts
  exact (Thm 1); post-commit substitution, including aggregate-preserving
  substitution, is rejected (Thm 3), which no check on (A,B,counts)
  alone can achieve (Prop. 1)."
- "Pre-commit poisoning is undetectable by any verifier seeing only the
  committed records (Prop. 2); a trusted source/assignment is therefore
  necessary, not incidental."
- "Within-tolerance deviation perturbs W by at most [bound (b)]; test
  points whose margin exceeds 2||z||_2 times that bound keep their
  prediction. No accuracy guarantee follows."
- Empirical claims exactly as measured, with denominators and the
  failed first study retained.

**Forbidden wording:**
- "PBSS guarantees Byzantine robustness / poisoning resistance /
  detection of poisoning" (pre-commit: Prop. 2; measured accepted).
- "Universal/exact detection guarantee" without "post-commit, under
  trusted assignment + audit access, vs committed records".
- "Accuracy preserved/guaranteed by the tolerance" (margin condition
  only; composition loses shifted-honest preservation).
- "Privacy-preserving / secure aggregation compatible" (untested,
  audit access is anti-privacy).
- "W accurate to 1e-8" (norm-scaled; ~1e-3 budget at paper scale).
- "Root proves the data are genuine/authentic" (root binds to committed
  object only).
- Attaching Thm 1/3 to the confirmatory numbers without disclosing
  gaps 1-3, or fixing the code to match.

---

## 9. Literature-positioning table (skeleton — citations TODO, none invented)

| Approach | What is authenticated | Who/what is trusted | What is recomputed / checked | Raw data seen by verifier? | Adversaries covered |
|---|---|---|---|---|---|
| PBSS (this work, audit version) | Statistics = Stats(committed records), counts, manifest identity | Trusted assigner + fixed root; auditor holds records | Full Stats recompute + root equality | Yes (features/records) | Post-commit substitution/tamper/replay; NOT pre-commit poisoning |
| PBSS root-only variant (theory only) | Same, via Merkle opening | Trusted assigner/root; collision-resistant H | Opening hash + Stats recompute | Yes, on opening | Same, computationally; NOT pre-commit |
| Merkle-tree provenance / authenticated data structures | Membership/integrity of records vs committed root | Root holder / log operator | Inclusion proofs | Opened records only | Post-commit record substitution; not computation correctness unless recomputed. TODO cite: Merkle 1987/89; authenticated dictionaries — verify before use |
| Authenticated datasets / data provenance (e.g. signed datasets) | Origin/integrity of dataset as released | Dataset signer | Signature/hash verification | Dataset itself | Tampering after signing; not label correctness. TODO cite specific systems — verify |
| Verifiable computation (SNARKs / verifiable FL) | Correctness of a computation on committed inputs, succinctly | Setup / cryptographic assumptions; input commitment still needed | Proof verification (no recompute) | No (zero-knowledge variants) | Cheating prover on committed inputs; NOT input authenticity (same Prop. 2 boundary). TODO cite: e.g. verifiable FL papers — verify |
| Byzantine-robust FL aggregation (Krum/median/Bulyan/FLTrust etc., already cited in manuscript) | Nothing cryptographically; statistical outlier resistance | Bounded Byzantine fraction / server root set (FLTrust) | Aggregation rule on updates | Updates/statistics in plaintext (or secure-agg variants) | Bounded-fraction Byzantine updates incl. poisoned data, statistically; degrades under heterogeneity; cannot see aggregate-preserving substitution (Prop. 1) |
| Secure aggregation + input validation (RoFL/ACORN, already cited in manuscript) | Norm bounds on hidden updates | Cryptographic assumptions, honest-majority variants | ZK norm proofs | No | Oversized hidden updates; not PSD/Gram/label consistency, not provenance |

Positioning sentence (honest): PBSS occupies the provenance corner —
exact, deterministic consistency with a committed manifest under a
trusted assignment and audit access — complementary to statistical
Byzantine robustness (which tolerates poisoned-but-plausible data
statistically) and to verifiable computation (which could remove audit
access but not the trusted-input requirement of Prop. 2). All TODO
citations must be verified against primary sources before manuscript
use; none are asserted here.

---

## Files
- `verify_bound.py`, `verify_bound_output.txt` — Frobenius bound (b).
- `verify_bound_spectral.py`, `verify_bound_spectral_output.txt` —
  spectral bounds (a)/(b) + margin condition.
- `theory_fragment.tex` — LaTeX-ready fragment (theorems/proofs/corollary).
