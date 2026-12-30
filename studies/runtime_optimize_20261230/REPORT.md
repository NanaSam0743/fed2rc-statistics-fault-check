# Fed2RC runtime optimisation test — report (2026-12-30)

Preregistered in `PREREGISTRATION.md` before measuring; harness
`runner.py`; raw numbers `result.json`; log `bench_run.log`.
Local CPU only; no manuscript edit; nothing submitted/sent/pushed.
Total driver wall 552 s, within the 4,000 CPU-s cap.

## Verdict: primary gate PASS

`opt_exact` at N=50: median **11.13 s** (< 20 s gate), weight
agreement **100%**, accuracy difference **0.0 points**. The optimised
pipeline is an exact-equivalence implementation route: same defence
mathematics, same weights (max |Δw| = 0.0 on honest and attack panels
at N=10 and N=50).

## Table (K=924, full + joint + LOCO, median of 5, BLAS 1 thread)

| N | Arm | Median (s) | Range (s) | Speedup vs baseline | Incr. peak RSS (MiB) |
|---|---|---:|---|---:|---:|
| 10 | baseline_original | 4.56 | 4.14–4.91 | 1.0× | 348 |
| 10 | opt_exact | **1.49** | 1.44–1.84 | 3.1× | 149 |
| 10 | opt_float32 | 1.52 | 1.40–1.84 | 3.0× | 152 |
| 20 | baseline_original | 8.24 | 7.91–9.44 | 1.0× | 675 |
| 20 | opt_exact | **3.04** | 2.92–3.30 | 2.7× | 285 |
| 20 | opt_float32 | 2.95 | 2.82–3.46 | 2.8× | 284 |
| 50 | baseline_original | 24.33 | 23.49–53.94 | 1.0× | 1,625 |
| 50 | opt_exact | **11.13** | 8.55–18.88 | 2.2× | 679 |
| 50 | opt_float32 | 16.71 | 10.79–19.28 | 1.5× | 679 |

## Exactness (20% label-flipped clients, fixed synthetic test set)

| N | Arm | Weight agreement | Max \|Δw\| | Accuracy (%) | Δ vs baseline |
|---|---|---:|---:|---:|---:|
| 10 | opt_exact | 100% | 0.0 | 72.9 | 0.0 |
| 10 | opt_float32 | 100% | 0.0 | 72.9 | 0.0 |
| 50 | opt_exact | 100% | 0.0 | 99.6 | 0.0 |
| 50 | opt_float32 | 100% | 0.0 | 99.6 | 0.0 |

Honest benchmark weights also matched baseline exactly (max |Δw| = 0.0)
at every N and arm. `opt_float32` is still labelled approximate: it
matched on these panels, but float32 eigendecomposition gave no speed
gain (slower at N=50), so there is no reason to adopt it.

## What changed (exact-equivalence only)

1. One dense `eigh` per client shared by PSD and joint layers
   (was `eigvalsh` + `eigh`).
2. Federation validated once; feasibility formulas on the validated
   snapshot (was snapshot/validate/fingerprint at every layer).
3. B-check medians vectorised; A-check leave-one-out median from one
   sort of the profile matrix.
4. LOCO leave-one-out sums as total minus client contribution
   (was rebuilt checked sum per client, O(N^2 K^2)).
5. Direct weighted-sum aggregation over validated clients.

## Remaining bottleneck

Profile at N=20 (imports excluded): the shared per-client `eigh` is
about two-thirds of `opt_exact` time (~0.17 s/client). Everything else
(validation, feasibility, B/A checks, LOCO Cholesky solves,
aggregation) is the remaining third. Further speedup needs a
rank-aware joint computation (A has rank at most n_i), which changes
the numerical route and would need its own exactness study; not
claimed here. Multithreaded BLAS would also cut the `eigh` share;
all figures here are single-threaded.

## Caveats

- Shared-VM contention: load average rose to 5.36 during the N=50
  baseline cell and 2.99 during `opt_exact`; ranges are wide at N=50
  and the first baseline repeat (53.94 s) is a contention outlier.
  Medians are reported as preregistered. Baseline N=50 median today
  (24.33 s) is well below the 2026-12-29 figure (65.95 s) for the same
  pipeline, so absolute seconds are machine-state dependent; the
  within-session speedup (2.2–3.1×) and RSS reduction (1,625 → 679 MiB
  at N=50) are the transferable results.
- Synthetic honest clients for timing (labelled synthetic), same
  generator/seeds as 2026-12-29; attack panel only for exactness.
- Hardware AMD EPYC 9D25, 4 vCPUs visible; Python 3.12.3,
  numpy 1.26.4, scipy 1.17.1, BLAS threads = 1.

## Paper-writable

Yes, as an implementation note: exact-equivalence optimisation cuts
server time 2.2–3.1× and peak memory about 2.4× at N=50 with identical
weights, bringing the N=50 full pipeline to about 11 s single-threaded
on this machine. Quote the within-session speedup and the N=50 median
with the contention caveat, not a comparison against the 2026-12-29
absolute seconds.
