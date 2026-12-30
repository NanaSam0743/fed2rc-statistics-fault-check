# Feasibility-Bounded Compensation (FBC): design

Date: 2026-12-31. No manuscript edit, nothing submitted/sent/pushed.

## Why removal loses accuracy in sufficient-statistics ridge

The server solves W = (A + lambda I)^-1 B with A = sum Z^T Z,
B = sum Z^T Y over kept clients. Removing a client under label
skew damages four distinct things, and a compensation that fixes
only one can worsen the others (as the failed arms showed):

1. Class prior shift. B columns shrink unevenly: classes the
   removed client held mostly lose most of their mass, so the
   ridge scores for those classes are systematically depressed.
2. Lambda per-sample strengthening. A shrinks but lambda stays 1,
   so regularisation per remaining sample grows; directions
   supported mainly by the removed client are shrunk hardest.
3. A geometry loss. The removed client's feature covariance
   directions vanish from A; the inverse then rotates the
   solution away from the pooled geometry.
4. B column loss with A retained (per-class weighting failure):
   keeping A while zeroing B columns dilutes W, because A still
   claims those directions are explained.

Downweighting kept poison. Full-strength log-prior overshot
(ridge scores are not posterior logits). Mean-only imputation
added a rank-deficient synthetic Gram. Global-alpha covariance
imputation zeroed the covariance term in 68% of synthetic clients
because one feature with no diagonal headroom set alpha = 0 for
all features. Per-class B weighting failed even at oracle.

## Unique information in this setting

Generic federated averaging has none of the following; this
protocol has all of them, server-side, with no extra round:

- Enrolled class counts per client: the exact deficit m_c of
  every class after removal is known, not estimated.
- Bounded features z in [0,1]^K: any genuine statistic obeys
  0 <= B_jc <= n_c, diag(A)_j <= s_j := sum_c B_jc (since
  z^2 <= z), s_j^2 <= n * diag(A)_j (Cauchy-Schwarz), A PSD, and
  the Schur condition that B columns lie in the range geometry
  of A. These are the same bounds the fault check uses to
  reject fabricated statistics; here they are reused to
  *construct* a replacement statistic that the check itself
  would accept.
- Honest class means mu_c = B_remain,c / n_remain,c and pooled
  within-class scatter are derivable from remaining A, B:
  Sigma = A_remain/n_remain - sum_c p_c mu_c mu_c^T (PSD-clipped).
- Scarcity is measurable per class: deficit fraction
  q_c = m_c / (m_c + n_remain,c). q_c near 1 means the class
  almost vanished; q_c near 0 means removal barely touched it.

## Method: Feasibility-Bounded Compensation

For the pooled removed mass m_c (sum over removed clients),
build one synthetic statistic (A_syn, B_syn):

- B_syn[:,c] = gamma_c * m_c * mu_c, clipped to [0, gamma_c m_c]
  (mu_c in [0,1] already, so the clip is a guard).
- Prototype Gram P = sum_c gamma_c m_c mu_c mu_c^T.
- Covariance term with per-feature feasibility congruence:
  A_syn = P + D (M Sigma) D, M = sum_c gamma_c m_c, where
  D = diag(d_j),
  d_j = min(1, sqrt(max(s_j - P_jj, 0) / (M Sigma_jj)))
  with s_j = sum_c B_syn[j,c]. Congruence D Sigma D stays PSD
  for any diagonal D, and by construction diag(A_syn)_j <= s_j
  for every feature j: the bounded-feature diagonal bound holds
  exactly, feature by feature, instead of one global alpha
  collapsing to zero because of a single saturated feature.
- Scarcity scaling gamma_c = q_c = m_c/(m_c + n_remain,c):
  compensation mass is full only where the class truly
  vanished, and fades where honest data already covers the
  class, limiting double-counting of the honest distribution
  (the failure mode of full-mass imputation on many-class
  cells). Note gamma_c m_c <= m_c, so synthetic mass never
  exceeds the enrolled deficit.
- Solve W = (A_remain + A_syn + lambda I)^-1 (B_remain + B_syn),
  lambda = 1 unchanged; column-normalise W as in the base
  pipeline.

Ablations isolate the two new ingredients: FBC without bound
(D = I, covariance term may violate diag(A) <= s) and FBC
without scarcity scaling (gamma_c = 1, full deficit mass).
Comparator: previous covariance imputation (global alpha).

## What is novel, bounded wording

Nearest neighbours found in a bounded search (2026-12-31):
logit adjustment / FedLC prior correction (score-space, no
statistic construction) https://ar5iv.labs.arxiv.org/html/2007.07314 ;
class-balanced closed-form heads (reweight per-class Grams,
needs protocol change) and effective-number weights
https://arxiv.org/html/1901.05555v1 ; covariance-preserving
prototype condensation (synthetic samples, not bounded-feature
sufficient statistics) ; federated unlearning lower bounds
https://arxiv.org/pdf/2410.15045 . The bounded search found no
prior work constructing a replacement sufficient statistic for
a removed client that is projected onto the bounded-feature
feasibility set (per-feature diagonal bound via PSD-preserving
congruence) with scarcity-scaled mass from enrolled counts.
That is a bounded-search statement, not a first/nobody claim.
The reuse of the defence's own feasibility bounds as a
construction constraint, and scarcity scaling from enrolled
counts, are the candidate contribution; whether they help is
an empirical question the preregistered test decides.

## Risks stated in advance

- Sigma is pooled across classes; class-conditional covariance
  is not derivable from aggregate A, so synthetic geometry is
  an average, wrong for classes with distinct covariance.
- mu_c from few remaining rows is noisy exactly where q_c is
  large; scarcity scaling trusts the noisiest means most.
- Compensation cannot recreate lost information; even success
  is partial recovery, and honest-condition cost must stay
  small or the method is not deployable blindly.
