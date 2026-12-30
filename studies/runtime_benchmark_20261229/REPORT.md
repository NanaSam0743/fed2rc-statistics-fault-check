# Fed2RC server runtime/memory benchmark — report (2026-12-29)

Preregistered in `PREREGISTRATION.md` before measuring; harness
`bench_runtime.py`; raw numbers `result.json`; log `bench_run.log`.
Defence logic reused unchanged from `code/`.
Local CPU only; no manuscript edit; nothing submitted/sent at run time.

## Headline table (median of 5 repeats; each row includes final aggregation)

| K | N | Configuration | Median wall (s) | Range (s) | × exact | Incr. peak RSS (MiB) |
|---|---|---|---:|---|---:|---:|
| 924 | 10 | exact aggregation | 0.11 | 0.09–0.22 | 1.0 | 97 |
| 924 | 10 | full statistical check | 3.19 | 2.89–4.00 | 29 | 202 |
| 924 | 10 | full + joint | 5.08 | 5.01–5.11 | 47 | 204 |
| 924 | 10 | full + joint + LOCO | 4.80 | 4.79–6.43 | 44 | 338 |
| 924 | 50 | exact aggregation | 0.49 | 0.38–1.16 | 1.0 | 360 |
| 924 | 50 | full statistical check | 25.13 | 17.70–28.31 | 51 | 961 |
| 924 | 50 | full + joint | 25.39 | 21.43–41.50 | 51 | 991 |
| 924 | 50 | full + joint + LOCO | 65.95 | 63.70–67.63 | 133 | 1,620 |
| 504 | 10 | exact aggregation | 0.10 | 0.10–0.19 | 1.0 | 27 |
| 504 | 10 | full statistical check | 2.70 | 2.47–3.31 | 27 | 69 |
| 504 | 10 | full + joint | 4.00 | 3.40–5.42 | 40 | 71 |
| 504 | 10 | full + joint + LOCO | 4.50 | 4.09–5.10 | 45 | 111 |

LaTeX-ready version of the operating-point rows:

```latex
$K=924$, $N=10$ & exact & 0.11 & 97 \\
                & full statistical check & 3.19 & 202 \\
                & + joint & 5.08 & 204 \\
                & + joint + LOCO & 4.80 & 338 \\
$K=924$, $N=50$ & exact & 0.49 & 360 \\
                & full statistical check & 25.13 & 961 \\
                & + joint & 25.39 & 991 \\
                & + joint + LOCO & 65.95 & 1{,}620 \\
```

## What was timed (exactly)

Cumulative server pipeline per configuration, generation/imports/warmup/
classifier-solve excluded; snapshot copies, validation and
content-fingerprint hashing inside the called functions included:

- **exact**: `run.agg_undefended_baseline(clients, ones)` (snapshot +
  checked weighted sum; no validation/defence).
- **full**: per-client `run5.feas_psd` (feasibility suite + PSD
  `eigvalsh`) → `run6.combined_w` (B conditional-median check +
  A-correlation-profile check) → `run.agg` with resulting weights.
- **full + joint**: full, plus per-client `run8_joint.joint_stats`
  (dense `eigh`, range/slack) at locked tolerances, combined via
  `validate.combine_bound_feas_joint` before `combined_w`/`agg`.
- **full + joint + LOCO**: per-client `feas_psd` + `joint_stats` →
  `run14_loco_stage23.defence_weights` (re-verifies bound precomputed
  results, recomputes `combined_w`, then `loco_scores_fast` +
  `loco_weights`) → `agg` with LOCO weights `wA`.

## Conditions

- Hardware: AMD EPYC 9D25 (126-Core Processor), 4 vCPUs visible in the
  VM; BLAS threads capped at 1 (`OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`,
  matching `run14_loco_stage23.py`), so figures are single-threaded.
- Software: Python 3.12.3, numpy 1.26.4 (OpenBLAS 0.3.23.dev),
  scipy 1.17.1, from the project venv.
- Synthetic honest clients (labelled synthetic): `C=10`, `n_i=100`
  (10/class), binary feature rows from global `Beta(2,5)` feature
  probabilities + class effects `N(0,0.08)` + client effects
  `N(0,0.03)`, clipped to `[0.01,0.95]`; `A=Z^T Z`, `B=Z^T onehot(y)`.
  Exactly realisable, so no layer short-circuits on rejection. Same seed
  across configurations within a cell. Sanity: no feasibility/joint
  flags in any cell; all clients eligible; weights all 1.0 at `N=10`,
  and one client downweighted to 0.861 by the B/A check at `N=50`
  (all weights positive; aggregate trace identical across defence
  configurations within each cell).
- Protocol: one subprocess per (cell, configuration); one untimed BLAS
  warmup; `gc.collect()` before each of 5 timed repeats
  (`time.perf_counter`); median reported with min–max range.
- Memory: incremental peak RSS = `ru_maxrss` after repeats minus
  `VmRSS` baseline after generation+warmup (imports and client storage
  in the baseline; e.g. baseline 225 MiB at `K=924,N=10`, 488 MiB at
  `N=50`). Absolute peaks and `tracemalloc` peaks (close to the RSS
  increments) are in `result.json`. For scale, one federation copy is
  `N·K²·8` bytes = 65 MiB at `K=924,N=10` and 326 MiB at `N=50`, so the
  increments correspond to roughly 1.5–5 federation copies held by
  snapshot/validation layers.
- Total benchmark wall time 804 s (13.4 min), above the ~10 min target
  because of repeat-to-repeat CPU contention on the shared VM (below);
  the preregistered grid and 5 repeats were completed as specified.

## Reading the numbers / caveats

- **Operating point**: at `K=924, N=10` the full defence costs about
  5 s of single-threaded server time per round vs 0.11 s for exact
  aggregation (~44–47×), i.e. ~0.5 s/client, dominated by the two dense
  eigendecompositions per client (PSD `eigvalsh` + joint `eigh`).
- **LOCO increment is N-dependent**: at `N=10` it is not resolved
  (median 4.80 s vs 5.08 s for full+joint; ranges overlap — the LOCO
  add-on there is small next to the eigendecompositions and run-to-run
  noise). At `N=50` LOCO adds a clear ~40.6 s (65.95 vs 25.39 s),
  consistent with `loco_scores_fast` rebuilding a checked
  leave-one-out sum per eligible client (`O(N²K²)` copied/checked
  entries) plus one `K×K` Cholesky per client; the A-check's
  leave-one-out median profile is also `O(N² · pairs)`.
- **Joint increment**: cleanly +1.89 s at `K=924,N=10` (tight ranges);
  at `N=50` the medians differ by only +0.26 s but ranges are wide and
  overlapping (17.7–28.3 s vs 21.4–41.5 s), so the joint add-on at
  `N=50` is **not resolved** by this run — do not quote +0.26 s as the
  joint cost. Repeat times drifted within subprocesses (shared-CPU
  contention), which is the main precision limit; medians of 5 are
  reported as preregistered, with ranges so the noise is visible.
- **`K=504` is not like-for-like scaling**: `run6.profile` samples
  8,192 off-diagonal pairs only at `K=924`; at `K=504` it profiles all
  126,756 pairs (code as written). That is why full-check time at
  `K=504` (2.70 s) is close to `K=924` (3.19 s) despite much cheaper
  eigendecompositions. Quote the `K=504` row only with that caveat, or
  omit it from the paper.
- **Synthetic honest inputs**: timings measure compute cost when every
  client passes and stays eligible (worst case for LOCO eligibility).
  Attack inputs that get rejected early would skip some downstream
  work; real MiniRocket statistics have the same shapes/dtypes, so
  per-layer dense-linear-algebra cost should transfer, but exact
  seconds will differ on other hardware/thread settings. Multithreaded
  BLAS would speed the eigendecompositions; the elementwise
  copy/check/hash work would not speed up proportionally.
- Classifier solve/prediction after aggregation is excluded (one
  `K×K` solve); client-side cost and communication are unchanged by
  construction and not measured here.
