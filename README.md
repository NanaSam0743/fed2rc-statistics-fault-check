# Checking the Statistics Before the Sum

Code for *Checking the Statistics Before the Sum: A Statistics-Aware Fault
Check for One-Shot Federated Ridge Classification* by Saqib Hussain Bangash,
FAST NUCES, Islamabad.

Clients in one-shot federated ridge classification (MiniFed2RC) send Gram
statistics `A = Z^T Z` and `B = Z^T Y`, and the server sums them exactly.
This code implements a statistics-aware fault check before that sum:
bounded-feature feasibility and PSD checks, a class-conditional `B`
consistency check, an off-diagonal Gram correlation check, and a later
joint `A+B` layer (standard Schur feasibility plus the authenticated
class-count bound), and a server-computed leave-one-client-out (LOCO)
excess-loss layer, together with the attacks, baseline adaptations
(clipping, normalisation, coordinate/trimmed/geometric medians, Krum,
divide-and-conquer spectral filtering), and analyses reported in the paper.

The claim is bounded fault tolerance, not safety against every informed
attacker. A joint-aware, count-preserving attacker still does substantial
damage against the base + joint defence. The LOCO layer, which scores
each client under a ridge model fitted without that client, improves
accuracy on eight untouched datasets from 88.34% to 90.22% against the
joint-aware attacker and from 89.86% to 90.21% against a bounded
LOCO-aware attacker search (oracle 91.05% in both cases). Its limit is
plain: under severe label skew with very small clients, honest clients
can be wrongly downweighted and accuracy can fall substantially, so no
severe-skew robustness claim is made; see the paper's Future Work.

## Data

No dataset is bundled. Experiments use the official train/test splits of
the UCR 2018 archive (Dau et al. 2019), Zenodo record 11198697
(https://zenodo.org/records/11198697, CC BY 4.0). The archive used had
MD5 `01330c39d2f2fbc18774ee4207520976`.

```bash
python data/download_ucr.py   # writes code/ucr.zip and checks the MD5
```

`code/common.py` expects `ucr.zip` beside itself, with members named
`<Dataset>/<Dataset>_TRAIN.ts` and `<Dataset>/<Dataset>_TEST.ts`.

The multivariate scope check uses 14 datasets from the UEA Multivariate
Time Series Classification Archive (Bagnall et al. 2018,
arXiv:1811.00075), via the TSML Archive's individual Zenodo records.
Each record is CC BY 4.0; the per-dataset record URLs, DOIs, file sizes,
and MD5 checksums are in `code/multivariate_urls.json` (for example
ArticularyWordRecognition, DOI 10.5281/zenodo.11204924). No `.ts` files
are bundled: `code/run13_mv.py` downloads only the 28 individual
TRAIN/TEST `.ts` files from those official Zenodo records, only when
missing or failing size/MD5 verification, into `code/mv_data/`.

The base-reproduction comparison in `code/analyze.py` also reads an
upstream MiniFed2RC results CSV from the official Fed2RC repository
(https://github.com/CasellaJr/Fed2RC, MIT, commit `a305cec` inspected);
that repository is not bundled either.

## Environment

Python 3.12.3. See `requirements.txt` for the exact package versions used
(numpy, scipy, scikit-learn, sktime). Runs were CPU-only, typically three
shards with one BLAS thread each.

## Layout and script map

Scripts are flat in `code/` because later stages import earlier ones
unchanged; run them from inside `code/`. Each run script takes a shard
index and shard count (for example `python run6.py 0 3`); some take a pass
name first. Frozen protocols for every stage are in `protocols/`;
they are reproduced with internal working notes removed, with the
method and design content unchanged.

| Stage | Scripts | Paper evidence |
|---|---|---|
| Base implementation, feasibility, first attacks | `common.py`, `run.py`, `analyze.py` | Upstream reproduction on 12 large datasets |
| Development 24, early adaptive attacks | `run2.py`, `run3.py`, `analyze2.py` | Development provenance (see reproducibility note) |
| Spectral baseline, smart attackers, scale | `run4.py` (`ab`/`scale`), `analyze4.py` | DnC comparison; indefinite-`A` hole |
| PSD check | `run5.py`, `analyze5.py`, `bench_psd.py` | PSD layer; fabricated-Gram hole |
| Correlation check, confirmatory 21 | `run6.py`, `analyze6.py` | Confirmatory headline results |
| Fault ratios, scale, extra baselines, counts, shift | `run7.py` (`main`/`scale`), `analyze7.py`, `stats7.py` | Revision tests, statistics, per-dataset CSV |
| Joint `A+B`, development | `run8_joint.py` (`honest`/`attacks`), `lock_joint_tolerances.py`, `analyze8_joint.py` | Joint check and locked tolerances |
| Joint `A+B`, untouched 15 + joint-aware attacker | `metadata9_untouched.py`, `run9_joint.py`, `analyze9_joint.py`, `check9_completeness.py`, `verify9_joint.py` | Joint untouched results and limitation |
| Joint scope, larger federations | `run12_scope.py`, `analyze12_scope.py` | Same frozen base + joint defence at N=20/50 (12 large seen datasets) and N=100 (Crop, ElectricDevices, FordA, FordB), IID and non-IID, 20% faulty; scope evidence on seen data, not confirmatory |
| Multivariate scope | `run13_mv.py`, `analyze13_mv.py`, `multivariate_urls.json` | Same frozen defence on MiniRocketMultivariate features (K=924), 14 UEA datasets, N=10, five seeds, IID and non-IID, 20% faulty; not a reproduction of the upstream authors' multivariate construction |
| LOCO diagnostic and Stage 1/1b | `run10_loco_diag.py`, `analyze10_loco.py`, `run11_loco_stage1.py`, `analyze11_loco_stage1.py`, `run12_loco_stage1b.py`, `analyze12_loco_stage1b.py` | Server-computed LOCO excess-loss score on the 24 development datasets; Stage 1 candidate A is the adopted rule, Stage 1b redesign was tested and not adopted |
| LOCO Stage 2/3 | `metadata_loco_stage3.py`, `run14_loco_stage23.py`, `analyze14_loco_stage23.py` | LOCO-aware attacker on development data, then untouched confirmation on 14 never-used datasets (strict IID + non-IID subset: eight datasets) |

Joint tolerances actually used are in `code/joint_tolerances_locked.json`;
the exact numerical joint test is `joint_stats` and `flags` in `code/run8_joint.py`.

## Results included

- `results/fed2rc_per_dataset.csv` — per-dataset means for the base-method
  confirmatory and revision conditions.
- `results/joint15_per_dataset.csv`, `results/joint15_rows.csv` — the 15
  untouched joint datasets, reformatted from the existing run rows.
- `results/analyze9_joint.json`, `results/stats7.json` — analysis outputs.
- `results/dataset_selection_100_249.csv` — all 29 datasets in the
  100–249 training-series band: 15 included, 14 excluded only for exact
  partition failure, with the failed partitions listed.
- `results/metadata9_untouched.json` — full selection metadata.
- `results/scope_analysis.json` — dataset-mean accuracy (%) for every
  N (20/50/100) x distribution x condition x method cell of the joint
  scope check, from `analyze12_scope.py`.
- `results/loco_diag_analysis.json`, `results/loco_stage1_analysis.json`,
  `results/loco_stage1b_analysis.json`, `results/loco_stage2_analysis.json`,
  `results/loco_stage3_analysis.json` — LOCO diagnostic, development,
  LOCO-aware attacker, and untouched-confirmation analysis outputs.
- `results/mv_analysis.json` — dataset-mean accuracy (%) with dataset
  and split counts for every distribution x condition x method cell of
  the multivariate check, from `analyze13_mv.py`. IID cells cover 12
  datasets and non-IID cells 14: Handwriting and Cricket IID splits
  failed the frozen partition rule at every seed and were skipped, as
  pre-stated in `protocols/protocol_multivariate_frozen.md`.

Large per-client intermediate JSON files, logs, caches, the dataset
archive, and the virtual environment are not included.

## Reproducibility notes and limits

- Nothing was rerun while packaging this code. Packaging checks were
  syntax compilation of every Python file and a tiny synthetic smoke
  test of the joint check only; no experiment, attack, or sensitivity
  run was repeated. The scope and multivariate stages were added to
  this package after their runs, with their frozen protocols and
  summary analyses; their large per-shard row files are not included,
  as with the earlier stages.
- Legacy `run.py`/`run2.py`/`run3.py` used Python's salted `hash()` in some
  RNG offsets, so those early partitions/attack streams are not exactly
  recoverable. From `run4.py` onward, offsets are deterministic, and the
  paper's headline confirmatory, revision, and joint evidence comes from
  those deterministic stages, with split identity verified between stages
  where they overlap.
- Krum, spectral filtering, medians, and clipping are stated adaptations
  to sufficient statistics, not the original gradient versions.
- Authenticated class counts are an essential assumption for the joint
  layer and the count results. The server sees individual matrices, so
  this is not secure aggregation.
- Full reruns are long CPU jobs and write shard JSON files in `code/`.

## Licence

No licence has been chosen yet.
