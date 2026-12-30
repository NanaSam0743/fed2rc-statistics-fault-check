# Fed2RC server runtime/memory benchmark — preregistration (2026-12-29)

Local CPU only. No manuscript edit, nothing submitted/sent at run time/pushed.
Defence logic is reused as-is from
`code/` (`run.py`, `run4.py`, `run5.py`,
`run6.py`, `run8_joint.py`, `run14_loco_stage23.py`, `validate.py`);
no defence code is rewritten in the benchmark harness.

## Question

Server-side wall time and peak memory of cumulative defence layers,
relative to exact (undefended) aggregation, at the paper's operating
point and at one smaller `K` and one larger `N`.

## Cells (fixed before measuring)

- `(K=924, N=10)` — paper operating point.
- `(K=924, N=50)` — larger federation.
- `(K=504, N=10)` — smaller `K` (a value in the paper's K sensitivity grid).

`C=10` classes, `n_i=100` samples/client (exactly 10 per class) in all cells.

## Configurations (cumulative; each includes final aggregation)

1. `exact`: `run.agg_undefended_baseline(clients, ones)` — snapshot +
   checked weighted sum only; no validation or defence checks.
2. `full`: per-client `run5.feas_psd` (feasibility suite + PSD
   `eigvalsh`), then `run6.combined_w` (B conditional-median check +
   A-correlation-profile check), then `run.agg` with the resulting weights.
3. `full+joint`: as `full`, plus per-client `run8_joint.joint_stats`
   (dense `eigh`, range/slack statistics) with locked tolerances from
   `joint_tolerances_locked.json`, combined via
   `validate.combine_bound_feas_joint` before `combined_w` and `agg`.
4. `full+joint+LOCO`: per-client `feas_psd` + `joint_stats`, then
   `run14_loco_stage23.defence_weights` (which re-verifies the
   content-bound precomputed results, recomputes `combined_w`, then
   `loco_scores_fast` + `loco_weights`), then `agg` with LOCO weights `wA`.

Excluded from timing: imports, synthetic-client generation, warmup,
classifier solve/prediction, I/O. Included: all snapshot copies,
validation, content-fingerprint hashing, and aggregation inside the
called functions.

## Synthetic clients (labelled synthetic; generation excluded from timing)

Honest, exactly realisable statistics, same seed across configurations
within a cell (seed depends only on `K,N`): global feature probabilities
`p_k ~ Beta(2,5)`, class effects `~ N(0,0.08)`, client effects
`~ N(0,0.03)`, probabilities clipped to `[0.01,0.95]`, binary feature
rows `Z` (Bernoulli), `A = Z^T Z`, `B = Z^T onehot(y)`, counts = 10/class.
Binary `Z` makes the statistics exactly feasible/PSD/joint-consistent,
so no layer short-circuits on a rejection; all clients are expected to
stay eligible (weights/flags recorded as a sanity check). This measures
compute cost on honest inputs, not detection behaviour.

## Measurement protocol

- One subprocess per (cell, configuration) for clean peak-RSS accounting;
  clients regenerated identically inside each subprocess.
- BLAS threads capped at 1 (`OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`,
  set before numpy import, matching `run14_loco_stage23.py`).
- One small untimed BLAS warmup (`eigvalsh` on a 256x256 matrix) per
  subprocess; `gc.collect()` before each repeat.
- 5 timed repeats per (cell, configuration); report median and
  min–max of wall time (`time.perf_counter`).
- Memory: baseline `VmRSS` after generation+warmup+gc; peak
  `ru_maxrss` after all repeats; report incremental peak
  (peak − baseline, MiB) and absolute peak. `tracemalloc` peak per
  repeat also recorded (Python allocations only; large numpy buffers
  are largely untraced, so RSS is the headline memory number).
- Record CPU model, visible cores, Python/numpy/scipy versions, BLAS
  configuration, thread env.
- Total budget: target < ~10 minutes wall for the whole benchmark.
  If a cell cannot finish in budget, report what finished and say so;
  do not reduce repeats below 5 or invent numbers.

## Known code-as-is caveat (declared in advance)

`run6.profile` uses 8,192 sampled off-diagonal pairs only at `K=924`;
at any other `K` it profiles **all** off-diagonal pairs
(`K=504`: 126,756 pairs). The `K=504` A-check cost therefore reflects
the code as written, not a like-for-like sampled profile, and must not
be read as pure `K`-scaling of the production configuration.
