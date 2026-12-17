# Fed2RC multivariate scope check — frozen protocol (2026-12-17, before download/outcomes)

Status at freeze time: no data downloaded and no experiment run.
Code: `code/run13_mv.py`. Per-record URLs/licences:
`code/multivariate_urls.json` (checked 2026-12-16).

## Question and wording guardrail

Does the unchanged Fed2RC defence (feasibility + PSD + B/A consistency +
joint Schur check, frozen thresholds/tolerances) hold when the feature map is
multivariate instead of univariate UCR? The ONLY change is the feature map:
sktime `MiniRocketMultivariate` instead of univariate `MiniRocket`.
Wording if reported: "same defence applied to MiniRocketMultivariate
features". NEVER "the authors' multivariate MiniFed2RC reproduced" — their
exact multivariate construction is unverified (official snapshot has no
multivariate code). No channel standardisation, no scaler, no retuning of
K, ridge, thresholds, or tolerances for any outcome, weak or strong.

## Datasets (14, fixed by rule, no substitution)

Rule (from check, applied to the 26 equal-length UEA 2018 clean sets):
train >= 100, 9 <= length <= 2,000, channels <= 32,
(train+test) x channels x length <= 5,000,000 cells.

| dataset | train | channels | length | classes |
|---|---:|---:|---:|---:|
| ArticularyWordRecognition | 275 | 9 | 144 | 25 |
| Cricket | 108 | 6 | 1197 | 12 |
| Epilepsy | 137 | 3 | 206 | 4 |
| EthanolConcentration | 261 | 3 | 1751 | 4 |
| FingerMovements | 316 | 28 | 50 | 2 |
| HandMovementDirection | 160 | 10 | 400 | 4 |
| Handwriting | 150 | 3 | 152 | 26 |
| Libras | 180 | 2 | 45 | 15 |
| LSST | 2459 | 6 | 36 | 14 |
| NATOPS | 180 | 24 | 51 | 6 |
| RacketSports | 151 | 6 | 30 | 4 |
| SelfRegulationSCP1 | 268 | 6 | 896 | 2 |
| SelfRegulationSCP2 | 200 | 7 | 1152 | 2 |
| UWaveGestureLibrary | 120 | 3 | 315 | 8 |

Predefined TRAIN/TEST splits as hosted; test set is never used for fitting,
bias averaging, partitioning, or any selection. Before outcomes, each
dataset is verified against this table (train count, channels, length,
train class count; test channels/length equal to train; test labels subset
of train labels; all values finite, no missing-value codes). Any mismatch
stops THAT dataset: reason recorded in the checkpoint failures list, no
substitution, no imputation, no repair.

## Licence and attribution (CC-BY-4.0)

All 14 Zenodo records are CC-BY-4.0, open access (per-record check in
`code/multivariate_urls.json`; do not assume an archive-level licence).
Attribution required wherever results/data are reported: UEA Multivariate
Time Series Classification Archive (Bagnall et al. 2018, arXiv:1811.00075),
via the TSML Archive, individual Zenodo records (DOIs in
`code/multivariate_urls.json`, e.g. ArticularyWordRecognition
10.5281/zenodo.11204924). Raw `.ts` files are not redistributed in any
paper/code package; only derived results are reported, with this
attribution. Download is individual `.ts` files only (28 files,
106,939,201 bytes total per record metadata), never the ~1 GB bulk ZIP,
and only when `run13_mv.py` is actually run.

## Design (frozen)

- Clients N=10. Seeds 0-4. Distributions: IID and Dirichlet beta=0.5
  ("noniid"), minimum client size 5 (`run4.partition`, 20,000 attempts).
  No severe beta=0.1 (train sets of 108-180 would degenerate).
- Partition RNG: `default_rng(5000 + seed*10 + dc)`, dc=0 IID, 1 noniid
  (same scheme as run6/run8 N=10).
- **Partition-failure rule (pre-stated):** if `partition` raises after its
  20,000 attempts, record `{type: partition, ds, seed, dist, reason}` in the
  checkpoint failures list, mark that split done, and skip it. No retry with
  a different seed/RNG, no relaxed minimum. Skipped splits reduce that
  dataset's denominator and are reported as a count; they are never
  silently replaced.
- Conditions (20% faulty = 2 of 10 clients): honest (0%), labelflip,
  A_rank1, scale — attacks exactly as `run4.attack`, attack RNG
  `default_rng(7000 + seed*1000 + 200 + KC[kind])`. Faulty-client RNG
  `default_rng(6000 + seed*100 + 20 + 10)`, same faulty set across kinds
  within a split (as in prior runs).
- Features: raw values, no standardisation. Per client fit
  `MiniRocketMultivariate(num_kernels=924, random_state=seed)` on that
  client's train partition (numpy3D `[n, channels, length]`); average the
  biases `parameters[4]` across the 10 clients; set the averaged biases on
  the model and transform full train and test. K stays exactly 924
  (924 = 84x11). Ridge lambda=1 (`run4.solve_pred`), A=Z^T Z, B=Z^T Y as
  before.
- **Smoke asserts (every split, before outcomes):** parameters tuple length
  5; `parameters[0:4]` identical across all 10 clients; each
  `parameters[4]` shape (924,); Z shape (n_train, 924), Zt shape
  (n_test, 924); Z/Zt finite and within [0,1] (1e-12 tolerance). A smoke
  assert failure HALTS the whole run (recorded, then raised) — it means the
  bias-averaging alignment assumption is false, so no partial results are
  interpretable. This differs from dataset/partition failures, which skip
  only that dataset/split.
- Defence unchanged: `run5.feas_psd` (feasibility + PSD),
  `run6.combined_w` (B conditional + A consistency, frozen 3/5 z
  thresholds), `run8_joint.joint_stats` + `flags` with locked tolerances
  from `joint_tolerances_locked.json` (tol_range=10, tol_slack=0.02),
  joint check on authenticated counts. Faulty clients' feas/joint entries
  recomputed; honest entries cached from the base clients.
- Methods (6): exact, combined, combined_joint, krum, dnc, oracle
  (`run4.get_methods(full=False, extra=False)` for exact/krum/dnc/oracle;
  Krum/DnC given the true faulty count, honest condition uses m=2 as in
  prior runs; oracle drops the true faulty set, = exact when honest).

## Outputs, checkpoints, reporting

- Run as shards: `python run13_mv.py <shard> <nsh>` from inside `code/`
  (`sktime.transformations.rocket`
  exports `MiniRocketMultivariate`; parameters are
  `(num_channels_per_combination, channel_indices, dilations,
  num_features_per_dilation, biases)`, so `[0:4]` depend only on
  seed/channels/length and `[4]` is the bias vector),
  datasets assigned `di % nsh == shard` in the table order above.
- Checkpoint `code/results13_mv_shard{shard}.json` (atomic replace) after every
  split and every dataset: `{rows, failures, done_splits, done_datasets,
  meta}`. Resume skips done splits/datasets; no row is ever duplicated or
  overwritten. Data cache `code/mv_data/` next to the script; a file is
  downloaded only if missing or size/MD5 mismatch vs `code/multivariate_urls.json`,
  verified after download, else that dataset is recorded failed and skipped.
- Expected rows with zero failures: 14 x 5 seeds x 2 dist x 4 cond x 6
  methods = 3,360. Each row: ds, seed, dist, N, cond, frac, method, acc,
  macro-F1, mal, weights, reasons (combined/combined_joint), joint_flags
  (combined_joint only), b_active_classes, C, client_sizes, t_agg.
- `b_active_classes` = classes with >=5 clients holding >=3 samples (the
  classes for which the B conditional check can act), recorded per split.
- Reporting (pre-stated): dataset is the unit. Per dataset/cond/dist,
  average acc/F1 over completed seeds; then mean across datasets.
  Report per-dataset results, honest cost (combined/combined_joint minus
  exact under honest), joint-flag counts under honest vs each attack,
  B-check activity per dataset, and all partition/dataset failure counts.
  No dataset, split, or condition is dropped for weak results.

## Honest risks stated up front

- MiniRocketMultivariate sums convolutions over channel subsets, so
  large-scale channels can dominate on raw values. That is the scope being
  tested; adding federated channel standardisation would be a method
  change and is out of scope.
- Class sparsity: ArticularyWordRecognition (275/25), Handwriting (150/26),
  Cricket (108/12), Libras (180/15) will often have few/no B-active classes,
  so label-flip protection may weaken there. Expected; report as-is.
- Small train sets (108-180) at N=10, min 5, beta=0.5: partition failures
  are possible and handled only by the skip rule above.
- Exact `.ts` header/label conventions are verified at load time by the
  table checks; a format surprise stops that dataset rather than being
  patched mid-run.
