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
class-count bound), together with the attacks, baseline adaptations
(clipping, normalisation, coordinate/trimmed/geometric medians, Krum,
divide-and-conquer spectral filtering), and analyses reported in the paper.

The claim is bounded fault tolerance, not safety against every informed
attacker. A joint-aware, count-preserving attacker still does substantial
damage; see the paper's limitations.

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
name first. Frozen protocols for every stage are in `protocols/`.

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

Large per-client intermediate JSON files, logs, caches, the dataset
archive, and the virtual environment are not included.

## Reproducibility notes and limits

- Nothing was rerun while packaging this code. Packaging checks were
  syntax compilation and a tiny synthetic smoke test of the joint check
  only; no experiment, attack, or sensitivity run was repeated.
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
