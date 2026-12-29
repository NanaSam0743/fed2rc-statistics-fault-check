# Checking the Statistics Before the Sum

Code and study records for *Checking the Statistics Before the Sum: A
Statistics-Aware Fault Check for One-Shot Federated Ridge Classification*
by Saqib Hussain Bangash, FAST NUCES, Islamabad.
arXiv: https://arxiv.org/abs/2612.28445
Licence: MIT (see `LICENSE`).

Clients in one-shot federated ridge classification (MiniFed2RC) send Gram
statistics `A = Z^T Z` and `B = Z^T Y`, and the server sums them exactly.
This repository implements a statistics-aware fault check before that sum:
bounded-feature feasibility and PSD checks, a class-conditional `B`
consistency check, an off-diagonal Gram correlation check, a joint `A+B`
layer (Schur feasibility plus the authenticated class-count bound), a
server-computed leave-one-client-out (LOCO) excess-loss layer, and a
separate provenance-bound integrity layer (PBSS: committed manifests,
Merkle verification, verified bypass, authenticated enrolment counts,
trusted-source attestation).

## Scope, stated plainly

The claim is a statistics-aware fault check for evaluated fault classes
under stated scope: authenticated enrolment counts, an honest majority for
statistical references, bounded MiniRocket PPV features in [0, 1], full
participation, and a server that sees individual plaintext matrices. It is
not a claim of general Byzantine robustness against arbitrary adversaries.
Internally consistent poison committed before provenance checks is an
identifiability finding: without a trusted source it cannot be separated
from honest data. The downweight floor result is panel-dependent (best on
fresh panels, worse on the Stage C joint-smart panel) and no
floor-mitigation claim is made; see `studies/floor_v5_bounded_20261229/`
and `studies/floor_v6_coreval_20261229/`.

## Layout

- `code/` — statistical defence (base, joint, LOCO), attacks, baselines
  (clipping, normalisation, medians, Krum, DnC), analyses. `validate.py`
  is the fail-closed input validation layer; `test_validate.py` its tests.
- `protocols/` — frozen experiment protocols for the statistical studies.
- `results/` — per-dataset result tables for the statistical studies.
- `studies/` — later preregistered studies, each with `PREREGISTRATION.md`
  (frozen before outcomes), runner code, `REPORT.md`, and result JSON:
  PBSS pilot 1 (failed as registered, 424/468), pilot 2, provenance
  synthetic, PBSS confirmatory (948/948 material tampers detected,
  0/960 honest false rejection), PBSS integration, trusted-source SAC,
  SAC integration, non-UCR cross-silo-style, Ed25519 multi-source SAC,
  theory checks, severe/shifted verified bypass (severe 69.89% vs 67.69%),
  Krum-vs-LOCO multivariate (LOCO 71.60% vs Krum 71.26%, pilot),
  authenticated counts + additive-share privacy (2,653/2,653 material
  count tampers; 1,440/1,440 share tampers), exact-panel remedy
  (full adaptive 64.41% -> 67.30%, severe 57.78% -> 66.20%, severe
  many-class honest cost 0.00), and floor v5/v6 (both failed their gates;
  floor remains panel-dependent).
- `reproducibility/` — traceability map (manuscript number -> source
  field), theorem map, package report, and the manifest/verify script from
  the 2026-12-28 package. The verifier was run before this upload:
  99/99 headline checks pass, 7/7 failure injection refused; the one hash
  mismatch is the manuscript source, which changed after the manifest was
  hashed. Study scripts were path-adapted to this repository layout for
  upload, so manifest hashes refer to the pre-upload originals.
- Runtime benchmark and LOCO-independence ablation studies are in
  progress and will be added in a follow-up commit; they are not claimed
  here.

## Headline numbers and where they come from

- Base check 66.90% vs exact sum 57.45% and Krum 65.63% (21 untouched
  UCR datasets): `code/run6.py`, `results/fed2rc_per_dataset.csv`.
- Joint layer: existing adaptive attacker 62.15% -> 74.31% (15 untouched
  datasets); joint development severe 69.24% -> 72.88%:
  `code/run8_joint.py`, `code/run9_joint.py`, `results/joint15_rows.csv`.
- LOCO vs joint-aware attacker 88.34% -> 90.22%:
  `code/run14_loco_stage23.py`, `results/loco_stage3_analysis.json`.
- Full check vs joint-only +2.06 points, Holm p = 0.0004, 19 dataset
  families: Phase 2 protocol in `protocols/protocol_phase2_frozen.md`.
- PBSS confirmatory 948/948, honest false rejection 0/960:
  `studies/pbss_confirmatory_20261228/`.
- Exact-panel remedy 67.30% overall / 66.20% severe:
  `studies/exact_panel_remedy_20261229/`.

## Settings

MiniRocket PPV features, K = 924, ridge lambda = 1. Federations of
N = 10 clients in the main panels (scope checks at N = 20/50/100), faulty
fraction 0.2 in the main panels (fault-ratio checks up to 0.4), IID and
Dirichlet label skew beta = 0.5 / 0.1. Seeds are stated per study in each
`PREREGISTRATION.md` and protocol file (statistical panels seeds 0-4;
PBSS confirmatory seeds 50-52; exact-panel remedy reuses the exact
earlier panels, seeds 0-4).

## Environment

Python 3.12.3. Install pinned dependencies:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # numpy 1.26.4, scipy 1.17.1,
                                  # scikit-learn 1.9.1, sktime 1.3.0
```

pandas 3.0.6 and scikit-base 1.2.2 were present in the working venv but
are not pinned. The provenance synthetic study
(`studies/pbss_provenance_20261228/provenance.py`) is standalone and
numpy-only.

## Data (none bundled)

- UCR 2018 archive, Zenodo record 11198697 (CC BY 4.0), MD5
  `01330c39d2f2fbc18774ee4207520976`:
  `python data/download_ucr.py` writes `code/ucr.zip` and checks the MD5.
  Study scripts expect `ucr.zip` beside `code/common.py`.
- UEA multivariate archive via per-dataset Zenodo records (CC BY 4.0);
  URLs/DOIs/MD5s in `code/multivariate_urls.json`; `code/run13_mv.py`
  downloads only the needed TRAIN/TEST files when run.
- Non-UCR study: scikit-learn bundled datasets plus OpenML version-1 by
  data_id (see its preregistration); first use needs network or a
  populated sklearn cache.
- Synthetic studies generate data in-code from fixed seeds.

Re-running a full panel: use the study's entry point with a fresh output
directory (checkpoint/resume logic will not rerun completed task files),
then its analysis script. Full UCR panels cost roughly 1,700-4,100 CPU-s
each; do not rerun them casually.

## AI-use note

Consistent with the paper: the author designed and carried the work and
is responsible for it; an AI assistant helped with code debugging, data
analysis, and grammar/formatting.
