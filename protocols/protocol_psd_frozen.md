# Fed2RC PSD-check test — frozen amendment (before any PSD-variant test evaluation)
Frozen 2026-12-16 after Saqib 16:12 PKT approval ("PSD check add karke test karo"), before evaluating the PSD variant on any test condition. Local CPU only; no Kaggle/lab GPU/paid/private data; no drafting/contact/upload/submission. Nothing accepted/rejected/dropped; Saqib decides.

## The only method change
Previous ours unchanged (existing feasibility suite in run.py; conditional-outlier downweight z>3, reject z>5; lambda=1; K=924) plus one principled necessary condition: a real Gram matrix A=Z^T Z is positive semidefinite.
- Applied only to clients passing the existing feasibility suite (others are already rejected; PSD cannot un-reject).
- Symmetrise A_s=(A+A.T)/2; full eigendecomposition of eigenvalues only (numpy.linalg.eigvalsh, exact dense solver, no iterative/smallest-eigenvalue approximation); flag 'psd' and set weight 0 if min eigenvalue < -tol.
- Tolerance pre-stated from numerics, not outcomes: tol = 1e-6 * trace(A_s). Justification: float64 backward error of eigvalsh is O(K*eps*||A||2) <= ~2e-13*trace (K=924, eps=2.2e-16, ||A||2<=trace for PSD); even float32 transmission of A (relative entry error ~6e-8) perturbs eigenvalues by at most ~6e-8*||A||_F <= 6e-8*trace. 1e-6*trace is >10x above either, yet negligible against attack scale (A_anti min eigenvalue is order -trace). If honest clients are false-flagged at this tolerance, that is reported as-is; no retuning in this run.
- Experiment efficiency only: unchanged honest client matrices are cached across conditions within a split (deterministic identical matrix, identical result). Runtime is measured on actual uncached eigendecompositions and in a separate benchmark; no speed claim from cached runs.

## Conditions (identical splits/seeds/attack RNGs to must-do run4 AB pass)
24 phase-2 UCR datasets, N=10, K=924, seeds 0-4, deterministic offsets exactly as run4 (partition rng 5000+seed*10+dc, malicious rng 6000+seed*100+frac*100+N, attack rng 7000+...).
- IID + non-IID (beta=0.5): honest; 20% scale, gaussian, labelflip, partial50, stealth25, selfreported (main six); boundary_eff 20%; A_rank1 20%; A_anti 20%; psd_smart 20% (new, below).
- Severe (beta=0.1): honest, boundary_eff, A_rank1, A_anti, psd_smart (all 20%).
Methods recomputed here on identical clients: exact, previous ours, ours_psd, oracle (exact recomputation also verifies split identity against results4). Krum/DnC/DnC-full for pre-existing conditions are taken from results4_ab JSON (identical splits, true malicious count given to them); for psd_smart they are computed here with run4's get_methods (true m given; ours/ours_psd do not get m).

## Defence-aware PSD-feasible smart attacker (psd_smart, 20%, colluding)
Knows the full defence including the new PSD check and tolerance, all honest clients' A/B/counts, and its own data; no test data. It must remain PSD and pass the implemented feasibility checks; B is either honest or the run4 boundary_eff flipped B (alpha maximising alpha*mean defence weight by simulating the defence; B row sums s are unchanged by flipping).
Directions: W_h = ridge solve on honest clients only; u1,u2,... = left singular vectors of column-centred W_h (discriminative directions). Colluder j targets u_j unless stated.
Candidate joint attacks (A per malicious client, s = own B row sums, d = own honest diag(A), n = own count):
1. honest A + boundary B (= boundary_eff, included so selection can never do worse on its own objective)
2. signed rank-1 diag=s: A=v v^T, v=sign(u_j)*sqrt(s), + boundary B
3. signed rank-1 diag=s + honest B
4. all colluders signed rank-1 diag=s targeting u1 + boundary B
5. signed rank-1 diag=d + boundary B
6. diagonal A=diag(s) + boundary B
7. aligned rank-1: t=min_j(s_j/u_j^2) over u_j!=0, A=t u u^T+diag(max(s^2/n - t u^2,0)) + boundary B
8. sign-congruence of honest A: S A_honest S, S=diag(sign(u_j)), + boundary B
9. amplified honest A: diag(sqrt(s/d)) A_honest diag(sqrt(s/d)) (diag=s; 0 where d=0) + boundary B
All are PSD by construction and satisfy diag/Cauchy/B-consistency bounds (diag between s^2/n and s). Selection: attacker simulates the exact PSD defence for each candidate, aggregates, solves and column-normalises W exactly as the server does, and picks the candidate maximising honest-training one-hot MSE proxy tr(W^T A_honest_total W) - 2 tr(W^T B_honest_total) (computable from honest statistics alone; no test data). Chosen candidate and all candidate objectives recorded. This family is a strong adaptive search, not a proof of the optimal PSD attack; stated as such.

## Runtime / scale
Record per-client eigvalsh time for every actual PSD check in-run (1 BLAS thread). Separate benchmark (synthetic Gram matrices, stated thread setting): eigvalsh time at K=924/2000/5000, and arithmetic per-aggregation cost at N=10/20/50/100 from measured per-client time (labelled arithmetic, clients are independent/parallelisable). O(K^3) stated; no untested speed claims. Cholesky is not an option: honest A is singular when n<K.

## Metrics / interpretation pre-stated
Accuracy + Macro-F1; dataset-cluster bootstrap 95% CIs and wins for key paired comparisons (ours_psd vs previous ours, DnC, DnC-full, Krum, oracle); honest IID/non-IID/severe PSD false flags, total false rejects/downweights, honest cost vs exact; malicious detection/mean weight per attack; psd_smart chosen-candidate counts and damage vs oracle/exact/boundary_eff. Interpretation: PSD check is judged on (a) zero/near-zero honest false flags, (b) A_anti caught, (c) main-six results not degraded, (d) psd_smart damage reported plainly however large — a meaningful PSD-feasible hole, if found, is a finding, not hidden or redesigned away in this run. Remaining known limits carried into report: 40% small IID clients (DnC better), severe non-IID partial protection, no secure aggregation, UCR time-series only, baseline adaptations. No test tuning/cherry-picking/hidden failures.
