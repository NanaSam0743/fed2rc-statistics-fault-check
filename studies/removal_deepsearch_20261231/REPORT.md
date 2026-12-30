# Deep search: can non-IID client-removal loss be solved?

Date: 2026-12-31. No manuscript edit, nothing submitted/sent.

## Context

Fed2RC exact sum of A/B sufficient statistics. Malicious client removed.
IID +0.31, beta=0.5 -1.26 clean / -4.91 malicious-client test,
severe beta=0.1 -3.13 / -10.83.
Already failed: downweight floor 0.25, full-strength log-prior class
reweight, class-mean imputation (rank-deficient synthetic Gram),
per-class B weighting (oracle below hard removal; full A retained
dilutes ridge solution).

## Verdict

**Partially solvable. Not fully.** The lost class data carries
information no server-side transform can recreate. Federated
unlearning literature proves heterogeneity-scaled lower bounds:
removing a distinct non-IID client fundamentally trades off
verification, stability and fairness, with bounds collapsing only
under IID [1][2]. Exact unlearning gold standard is retraining on
remaining data, which is exactly hard removal here; its accuracy
gap versus clean is the information price, not an algorithm defect
[3]. What remains recoverable is the *avoidable* part: prior shift,
regularisation rescaling, and geometry distortion from crude
compensation. Realistic target: recover roughly one third to one
half of the beta=0.5 loss and a smaller share of severe loss.
Full recovery of -10.83 without new data is not credible.

## Why previous arms failed, in literature terms

- Full-strength log-prior (tau=1) is Bayes-optimal only for
  balanced error with true posterior logits [4]. Ridge scores are
  not posterior logits, and the target metric is ordinary accuracy
  on a skewed test, so tau=1 overshoots. Menon et al. tune tau;
  FedLC uses a softer n^(-1/4) margin derived from generalisation
  bounds [5]. Partial strength was never tested.
- Mean-only imputation creates rank-1 synthetic Gram blocks
  (alpha=0 in 68% of synthetic clients in the local test).
  Covariance-preserving synthesis literature shows centroid-only
  schemes destroy within-class covariance and that preserving it
  is decisive [6].
- Per-class B weighting without matching A reweighting is
  inconsistent: class-balanced closed-form heads reweight per-class
  second moments G_c and means together,
  W(pi) = (sum_c pi_c G_c + lambda I)^-1 sum_c pi_c m_c y_c^T [7].
  Current protocol sends only aggregate A, so G_c is unavailable;
  that is why oracle per-class B weighting still lost.

## Ranked testable designs

### 1. Lambda rescale + partial logit adjustment (no protocol change)
Removal shrinks A, so fixed lambda=1 becomes stronger per sample.
Rescale lambda' = lambda * n_remain / n_enrolled, equivalently
scale remaining A,B by n_enrolled/n_remain before solve.
Then score offset: s_c(x) + tau * log(pi_enrolled_c / pi_remain_c),
tau in {0.25, 0.5} preregistered, or FedLC form
tau * (n_remain_c^(-1/4) - mean) [4][5].
Different from failed arm: tau partial, plus lambda correction
never tried. Expected gain: +0.3 to +1.0 on beta=0.5 malicious
test, +0.5 to +2 severe. Risk: honest cost if tau too large;
gate honest within 0.5. Compute: negligible, same solve.

### 2. Covariance-preserving synthetic compensation
Pooled within-class scatter is derivable from remaining A,B:
S_w = A_remain - sum_c n_c mu_c mu_c^T, mu_c = B_c/n_c.
For missing mass m_c = enrolled_c - remain_c (floor at 0):
A_syn += m_c * (S_w/n_remain + mu_c mu_c^T), B_syn_c = m_c mu_c.
Shrinkage factor gamma in {0.5, 1.0} on synthetic mass.
Different from failed imputation: full-rank covariance term
instead of rank-1 mean outer product [6]. Expected gain:
+1 to +3 severe removed-client if geometry was the failure;
many-class risk remains. Compute: one extra solve.

### 3. Per-class Gram protocol + exact class-balanced ridge
Clients send A_c per class (C matrices; communication C times,
still one round). Server solves exact balanced ridge with
effective-number weights alpha_c proportional to
(1-beta)/(1-beta^{n_c}), beta in {0.99, 0.999} [7][8], or
balanced label projection normalising class mass [9].
Different: A and B reweighted consistently, exact minimiser of
balanced squared risk. Expected gain: largest principled gain,
+1 to +4 severe, but changes protocol and communication cost;
reviewer may ask why base protocol changed. Compute: C solves
or one weighted solve; storage C*K^2 server side.

### 4. Second-round targeted re-query (breaks one-shot)
After removal, ask honest clients holding deficit classes for
fresh statistics on those classes only, or pseudo-label
refinement round [9]. Only route to near-full recovery because
it adds real information. Evidence caution: analytic FL
pseudo-label second round underperformed single round under
severe scarcity [9]. Cost: one-shot claim lost; frame as
optional recovery round / future work. Expected gain: up to
most of loss with real re-query, uncertain with pseudo-labels.

### 5. Server calibration / distillation with auxiliary data
FEDIC-style server fine-tuning and class-wise logit calibration
on small balanced auxiliary set [10]. Breaks no-server-data
assumption of the paper; not recommended for this manuscript.
Expected gain unknown, assumption cost high.

## Recommendation

Test design 1 first (cheapest, no protocol change, directly
addresses overshoot of failed log-prior arm), design 2 second.
If both fail preregistered gates, removal loss is fundamental
for this protocol and should stay as honest cost with
second-round recovery as future work. Do not test design 3
unless willing to change protocol story; do not use design 5.

## Sources

[1] Shao et al., Beyond Right to be Forgotten, arXiv:2410.15045.
https://arxiv.org/pdf/2410.15045
[2] Federated Unlearning: Stability and Fairness perspective.
https://lacuna.tiptreesystems.com/work/federated-unlearning-a-perspective-of-stability-and-fairness
[3] Machine Unlearning under Overparameterization, exact retraining
gold standard. https://arxiv.org/html/2505.22601
[4] Menon et al., Long-Tail Learning via Logit Adjustment, ICLR 2021.
https://ar5iv.labs.arxiv.org/html/2007.07314
[5] Zhang et al., FedLC, logits calibration n^(-1/4) margin.
https://lacuna.tiptreesystems.com/work/federated-learning-with-label-distribution-skew-via-logits
[6] CEDF-CS prototype condensation, covariance-preserving synthesis.
https://assets-eu.researchsquare.com/files/rs-9913600/v1_covered_fa994051-3466-4b55-8426-3708aaea038d.pdf
[7] Class-Balanced Closed-Form Heads, per-class G_c recombination.
https://lacuna.tiptreesystems.com/hypothesis/class-balanced-closed-form-heads-for-imbalanced-medical-imaging-b0bd52523610a200
[8] Cui et al., Class-Balanced Loss Based on Effective Number of
Samples, CVPR 2019. https://arxiv.org/html/1901.05555v1
[9] Mahanipour & Khamfroush, One Round Is All You Need, analytic FL,
balanced label projection, pseudo-label round.
https://arxiv.org/abs/2607.20641
[10] FEDIC, calibrated distillation for non-IID long-tailed FL.
https://lacuna.tiptreesystems.com/work/fedic-federated-learning-on-non-iid-and-long
Also: Ren et al., Balanced Meta-Softmax, NeurIPS 2020.
https://ar5iv.labs.arxiv.org/html/2007.10740
