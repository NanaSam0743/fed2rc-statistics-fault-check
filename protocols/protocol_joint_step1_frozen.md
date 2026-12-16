# Fed2RC joint A+B check — Step 1 development protocol (frozen before evaluation)

Frozen 2026-12-16 evening PKT, after Saqib's explicit approval 2026-12-16 21:54 PKT for the
Step-1 development test only, and before computing any joint-check statistic on any client
(honest or attacked). The only prior inspection was code/paper/results audit plus one pipeline
dtype check (Z float32 in [0,1], A float32, B float64; no joint statistic computed). An external
review suggested the formula; it is treated as evidence to audit, not as instruction, and the
audit is below. Local CPU only. Out of scope, exactly: no paper edit, no confirmatory 21 / large
12 / untouched data, no new or re-optimised adaptive attacker (in particular no attacker against
the joint check), no method/threshold change to the current defence, no code packaging/release,
no contact, submission or upload. Nothing is accepted or rejected here; a recommendation only,
Saqib decides.

## Candidate audited

For one client with Z in [0,1]^(n x K), K=924, one-hot Y (n x C), A=Z^T Z, B=Z^T Y, and
authenticated class counts n_c (sum n), the following are necessary conditions:

1. Every column of B lies in range(A). (range(A)=range(Z^T); B=Z^T Y.)
2. diag(n_c) - B^T A^dagger B is PSD. (B^T A^dagger B = Y^T P Y for P the projection onto
   col(Z), and Y^T Y = diag(n_c), so the slack is Y^T(I-P)Y, PSD.)
3. 0 <= B_jc <= n_c for every feature j and class c. (A sum of n_c entries of Z, each in [0,1];
   in particular n_c=0 forces a zero column.)

Necessary, not sufficient, and stated as such in every report: statistics honestly computed
from any bounded features and one-hot labels with the authenticated class counts — synthetic,
shifted, or another dataset's, and label changes that preserve class counts — pass all three
by construction (up to numerics). This test therefore cannot and will not be claimed to stop a
data-generating or count-preserving attacker. No rank(A) <= n check is added: it was not in the
candidate, ranks are recorded descriptively only, and the truncation below must not smuggle it
in (the cutoff is by eigenvalue magnitude, never by n).

## Numerical implementation (fixed here)

The implemented pipeline computes A in float32 (MiniRocket Z is float32, A=Z^T Z) and B in
float64. Recorded evidence of the resulting noise scale: in the development PSD test the worst
honest min eigenvalue was -2.44e-7 of the trace, and the current PSD tolerance is 1e-6*trace.
A pseudoinverse over eigenvalues near that noise would be meaningless, so the implementation is
an explicitly truncated eigendecomposition, with each truncated test still a necessary
condition in exact arithmetic (below).

Per client, given reported A, B and counts n_c (authenticated, except the one diagnostic):

- Cast A, B to float64; symmetrise A_s=(A+A^T)/2 (asymmetry stays the existing check's job).
  Non-finite entries or an eigendecomposition failure are recorded as a numerical failure and
  flagged `joint_numerical` (fail-closed, counted and reported, never silently dropped).
- Full dense `numpy.linalg.eigh` of A_s (all eigenpairs; no iterative approximation).
  Scale S = max(trace(A_s), lambda_max). Rank cutoff, fixed here and not revisited:
  retain eigenvalues lambda > 1e-5 * S. Justification: 1e-5*S is 10x the current PSD tolerance
  (1e-6*trace) and about 40x the worst recorded honest float32 eigenvalue noise
  (2.44e-7*trace), while S=max(trace,lambda_max) keeps the rule defined for indefinite or
  near-zero-trace fabrications (e.g. Gaussian) without a special case. If lambda_max <= 0 the
  retained rank is 0. No n-dependent truncation.
- Range statistic. Q_r = retained eigenvectors, R = B - Q_r(Q_r^T B),
  rho = ||R||_F^2 / (1e-5 * S * n), with n=sum(n_c). Exact-arithmetic honest bound rho <= 1:
  each discarded eigendirection j contributes lambda_j * ||u_j^T Y||^2 (u_j orthonormal in
  sample space) with lambda_j <= 1e-5*S, and the discarded contributions of ||u_j^T Y||^2 sum
  to at most ||Y||_F^2 = n. If S <= 0: rho=0 when B=0, else infinity.
- Slack statistic. G = (Q_r^T B)^T diag(1/lambda_retained) (Q_r^T B), symmetrised; over classes
  with n_c > 0 only, slack = diag(n_c) - G, and the statistic is the minimum eigenvalue of the
  count-normalised slack D^(-1/2) slack D^(-1/2), D=diag(n_c) — dimensionless, so a class with
  2 samples and a class with 60 are judged on the same scale. Exact honest value >= 0 even
  after truncation: the retained sum is a PSD partial sum of B^T A^dagger B, hence
  <= B^T A^dagger B <= diag(n_c) in PSD order. Zero-count columns are excluded here because
  component 3 already forces them to zero; their B norm is recorded. Unnormalised minimum
  slack eigenvalue also recorded.
- Class-count bound. Flag if any B_jc < -1e-6 or B_jc > n_c*(1+1e-4) + 1e-6: the same allowance
  style as the existing feasibility bounds, fixed here with no calibration (B is float64; an
  honest entry is a sum of n_c float32 values in [0,1], so no honest margin is needed or used).
- Recorded per client: retained rank, n, C, trace, lambda_max, smallest retained and largest
  discarded eigenvalue (relative to S), rho, normalised and unnormalised slack minima, bound
  excesses, zero-count B norm, wall time of the joint check.

## Tolerance rule (pre-stated; honest first, lock, then attacks)

Only rho and the slack need allowances for float32-A versus float64-B mismatch, and they are
set by this rule and no other information:

- tol_range = max(10.0, 4 * max honest rho over all development honest clients).
  Floor 10 = 10x the exact bound rho<=1 in squared residual (about 3.2x in residual norm).
- tol_slack = max(0.02, 4 * max honest max(0, -slack_statistic)).
  Floor 0.02 = 2% of a class count on the normalised scale.
- The factor 4 is a pre-chosen safety factor over the worst honest development margin, the
  same order as the margin the paper already reports for the PSD tolerance.

Sequence, enforced by separate program phases and files: (i) run the honest phase on all 24
development datasets and write honest margins; (ii) compute the two tolerances by the rule
above, write them to a lock file, and do not change them afterwards for any reason;
(iii) only then run attacks. No tolerance, cutoff or statistic is iterated, compared across
variants, or adjusted after seeing any attack number, however the results look. Stated plainly
in advance: because the rule contains the worst honest development margin, zero honest
development joint flags are guaranteed by construction if the margin term dominates, and are
not evidence by themselves — the evidence is the size of the honest margins against the floors
and against attack statistics, and honest behaviour on untouched data remains untested in
Step 1. If the floors dominate, that is reported too.

Flags: `joint_range` if rho > tol_range; `joint_slack` if slack statistic < -tol_slack;
`joint_Bcount` for the bound; `joint_numerical` as above. In current+joint, joint flags are
added to the existing feasibility/PSD reasons before the statistical A/B checks (algebra first,
as in the current method), so a joint-flagged client gets weight 0 and does not enter the
median references. The joint check is computed for every client for component reporting,
including clients the existing checks already reject (that changes no weight); runtime is
reported as measured, with the note that a deployment could skip already-rejected clients and
reuse one eigendecomposition for PSD+joint, neither of which is claimed as implemented here.

## Data, splits, conditions — development only, identical to run6

24 development datasets exactly as `run4.DS2`; N=10, K=924, lambda=1, seeds 0-4; IID,
non-IID beta=0.5, severe beta=0.1; partition rng 5000+seed*10+dc, min client 5, MiniRocket
features and client statistics by the unchanged run.py functions; malicious rng
6000+seed*100+frac*100+10 (2 of 10); attack rngs and attack code unchanged
(run4.attack, run5.psd_smart, run6.combined_smart). Current method unchanged:
run6.combined_w over run5 feas_psd reasons, thresholds z>3 downweight 3/z, z>5 reject.

- Honest: all three distributions.
- Primary, in-assumption (authenticated pre-attack counts supplied to the joint check; asserted
  in code to equal the reported counts for every primary attack, since none of them changes
  counts): IID+non-IID scale x20, gaussian, labelflip, partial50, stealth25, boundary_eff,
  A_rank1, A_anti (indefinite), psd_smart (fabricated Gram chosen against the no-A-check
  version), combined_smart (full adaptive candidate chosen against the current method);
  severe boundary_eff, A_rank1, A_anti, psd_smart, combined_smart. All 20%.
  Label attacks keep enrolled counts, so the joint check sees authenticated pre-flip n_c —
  that is the threat model, and any detection that comes from flipped class totals no longer
  matching enrolled counts is named as exactly that mechanism, not as generic label detection.
- Diagnostic only, outside the assumption: selfreported (flipped labels, matrices and counts
  x5) with the joint check given the reported inflated counts, as the current method is.
  Count inflation is not solved by this or any statistics-only check and will not be described
  as solved; the authenticated-counts version of that condition is not run, because under
  authentication the server already knows the counts and the condition is a count mismatch,
  not a joint-check discovery.
- No new attacker, no re-selection of psd_smart/combined_smart candidates against the joint
  check, no boundary re-optimisation. The adaptive candidates are chosen exactly as in run6,
  against the defences they were designed for. A joint-aware attacker is a later step only if
  Saqib approves it, and Step-1 attack numbers are therefore an upper bound on protection,
  not a safety claim.

Methods on identical clients: exact, current (`combined`, run6 name), current+joint, oracle
(remove the faulty clients). No baselines re-run; run6 development baselines stand on identical
splits. Split identity is verified by comparing every overlapping exact/current/oracle cell
against results6 development rows and reporting the maximum accuracy/F1 difference.

## Metrics and reporting (pre-stated)

- Honest first: joint margin distributions (worst/median rho and slack, by distribution),
  locked tolerances and which term dominated, retained ranks versus n, numerical failures,
  honest joint flags, and current vs current+joint honest accuracy/Macro-F1 and false
  rejects/downweights (expected identical if no honest joint flag; verified, not assumed).
- Per attack and distribution: which joint component flags the faulty clients (rates for
  range/slack/Bcount/numerical, and any-joint), joint flags on honest clients in attacked
  splits, current vs current+joint detection (weight 0), mean faulty weight, accuracy and
  Macro-F1, paired current+joint minus current with dataset-bootstrap 95% CI (5,000 resamples,
  rng 0, as run6) and wins, and distance to oracle. Component statistics for faulty clients
  (median rho/slack) beside the honest margins, so a flag that only just crosses a tolerance
  is visible as such.
- combined_smart/psd_smart: chosen-candidate counts, and joint flags broken down by chosen
  candidate, because an interpolation that keeps part of the honest Gram matrix is expected to
  behave differently from a pure fabrication and the aggregate would hide it.
- Runtime/memory: measured joint-check time per client (mean/median/max, 1 BLAS thread),
  per-aggregation arithmetic at N=10 labelled as arithmetic, peak RSS per shard, O(K^3) stated.
  Unchanged honest matrices are cached within a split for experiment efficiency only.
- Every failure reported: attacks the joint check does not flag, accuracy that does not move or
  moves the wrong way (removing a client also removes its correct B in A-only attacks, and
  cleaner median references can in principle change statistical flags either way), fragile
  margins, numerical failures, and the count-preserving/data-generating limit above. If the
  joint check adds nothing, rejects honest clients, or is numerically fragile, the report says
  so plainly in the verdict. No adoption decision; recommendation only.
