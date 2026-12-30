# Fed2RC runtime optimisation test — preregistration (2026-12-30)

Written before measuring. Local CPU only, cap 4,000 CPU-s, no manuscript
edit, nothing submitted/sent/pushed. Defence mathematics unchanged;
only implementation route changes.

## Background (2026-12-29 benchmark, same synthetic generator)

K=924, BLAS 1 thread, median of 5: N=10 exact 0.11 s, full 3.19,
+joint 5.08, +joint+LOCO 4.80; N=50 exact 0.49, full 25.13,
+joint 25.39, +joint+LOCO 65.95 s, incremental peak RSS up to
1,620 MiB. Bottlenecks: two dense eigendecompositions per client
(PSD `eigvalsh` + joint `eigh`), repeated snapshot/validation/
fingerprint passes at every layer boundary, A-check leave-one-out
median rebuilt per client, LOCO checked weighted sum rebuilt per
eligible client (O(N^2 K^2) copied/checked entries) plus one K×K
Cholesky per client.

## Arms (all full + joint + LOCO, final aggregation included)

1. `baseline_original`: original code-package pipeline exactly as the
   2026-12-29 benchmark ran it (`feas_psd` + `joint_stats` +
   `defence_weights` + `agg`).
2. `opt_exact`: exact-equivalence optimisations only:
   - validate the federation once; feasibility formulas evaluated
     directly on the validated snapshot (same thresholds);
   - one dense `eigh` per client shared by the PSD check (minimum
     eigenvalue) and the joint layer (range/Schur statistics), instead
     of `eigvalsh` + `eigh`;
   - B-check class-mean medians vectorised over stacked means;
   - A-check leave-one-out median from one sort of the profile matrix
     (order-statistic identity, same median definition);
   - LOCO leave-one-out sums as total weighted sum minus the client's
     weighted contribution (exact algebra), one Cholesky per eligible
     client as before;
   - final aggregation as a direct weighted sum over validated clients.
3. `opt_float32`: `opt_exact` with A/B cast to float32 for the
   eigendecomposition and LOCO Cholesky/solves. Labelled approximate
   regardless of outcome.

## Cells and protocol

- K=924, N in {10, 20, 50}, C=10, n_i=100, synthetic honest clients
  from the 2026-12-29 generator (same seeds per N), labelled synthetic.
- One subprocess per (N, arm); BLAS threads = 1; one untimed warmup;
  5 timed repeats, median and range reported; incremental peak RSS as
  in the 2026-12-29 benchmark.
- Arms for a given N run back-to-back in the same session so machine
  contention affects them comparably; load average recorded.

## Exactness panel (untimed, once per N)

Same synthetic clients plus 20% label-flipped clients (B columns
permuted), N in {10, 50}: final weights per arm vs `baseline_original`
(weight agreement = fraction with |Δw| <= 0.01, plus max |Δw|), and
accuracy of the aggregated model on a fixed synthetic test set
(2,000 rows, same generator family) per arm.

## Gates (assistant-owned, preregistered)

- Primary: `opt_exact` at N=50 median < 20 s AND weight agreement
  >= 99% AND accuracy difference vs baseline <= 0.1 points.
- `opt_float32` reported separately as approximate with its own
  agreement/accuracy; no exactness claim.
- If the primary gate fails, report the measured bottleneck split;
  no post-hoc arm is promoted to a pass.

## Reporting

Table N × arm (median s, range, incremental RSS), speedup vs baseline,
exactness table, remaining bottleneck, paper-writable verdict.
