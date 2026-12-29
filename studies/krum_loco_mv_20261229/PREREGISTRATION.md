# LOCO on multivariate IID label flip vs Krum — pilot preregistration (2026-12-29, frozen before execution)

## Problem
Multivariate scope check (14 UEA, seeds 0-4): IID label flip Krum 71.81%
ahead of base+joint 69.86% (oracle 72.69%, 12 IID-partitionable datasets).
LOCO was not tested on multivariate features. Question: does adding the
frozen LOCO layer (full defence, run14 defence_weights wA) close/beat
the Krum gap on fresh cells?

## Design (no tuning)
- Arms, identical splits/statistics: exact, base+joint (pre-LOCO w),
  full LOCO (wA), Krum (adapted, true faulty count, as original),
  oracle. Defence thresholds/tolerances unchanged (joint_tolerances_locked).
- Features MiniRocketMultivariate K=924, lambda=1, N=10, 20% faulty,
  authenticated counts, label flip (y+1 mod C) exactly as run13_mv/run4.
- Honest condition as control for LOCO honest cost.

## Cells (fresh)
12 UEA datasets that partitioned IID in original check (Handwriting and
Cricket excluded by original frozen partition-failure rule, recorded not
replaced): ArticularyWordRecognition, Epilepsy, EthanolConcentration,
FingerMovements, HandMovementDirection, Libras, LSST, NATOPS,
RacketSports, SelfRegulationSCP1, SelfRegulationSCP2, UWaveGestureLibrary.
Fresh seeds 130/131/132 (original 0-4), IID only.
36 splits x {honest, labelflip}. Partition failures recorded, not replaced.
Dataset-mean aggregation (mean over seeds per dataset, then mean over
datasets), matching original analyze13_mv.
Cap 4000 CPU-s incl. smoke/download parse, local VM only, thesis/Waqas
untouched. Data: same CC-BY-4.0 Zenodo .ts files, MD5-verified by run13 code.

## Gates (all must pass for PASS claim; loose, realistic)
1. Primary: LOCO dataset-mean IID labelflip accuracy >= Krum.
2. LOCO >= base+joint + 0.30pp (LOCO actually helps here).
3. Honest cost: LOCO honest >= base+joint honest - 0.50pp.
No tuning on these cells. Weak result visible either way.
No manuscript claim until verified pass + ChatGPT gate consult.
