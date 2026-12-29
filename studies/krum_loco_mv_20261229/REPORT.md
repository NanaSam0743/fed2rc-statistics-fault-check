# LOCO multivariate IID label flip vs Krum — pilot report (2026-12-29)

**Verdict: PASS all preregistered gates.** No manuscript claim added;
ChatGPT gate consult required before any claim (per preregistration).
Nothing submitted/sent. Thesis/Waqas untouched (local VM, nice-10).

## Cells
12 UEA datasets (IID-partitionable originals; Handwriting/Cricket excluded
by original frozen rule), fresh seeds 130/131/132, IID only, N=10, 20%
label flip + honest control. 36/36 splits attempted, 0 partition/load
failures, 72 rows. CPU 580.1/4,000 CPU-s (3 workers).
Dataset-mean aggregation as original multivariate check.

## Results (dataset-mean accuracy %)

| Condition | Exact | Base+joint | LOCO (full) | Krum | Oracle |
|---|---|---|---|---|---|
| IID label flip | 65.27 | 69.61 | **71.60** | 71.26 | 72.93 |
| Honest | 73.80 | 73.86 | 73.82 | 72.92 | 73.80 |

Original check (seeds 0-4): base+joint 69.86, Krum 71.81, oracle 72.69.
Fresh cells reproduce the base+joint/Krum gap (69.61 vs 71.26);
LOCO closes it and edges ahead.

## Gates
1. LOCO >= Krum: 71.60 >= 71.26 **PASS** (+0.35pp, narrow).
2. LOCO >= base+joint +0.30: 71.60 >= 69.91 **PASS** (+1.99pp).
3. Honest LOCO >= base+joint -0.50: 73.82 >= 73.36 **PASS** (-0.03pp).

## Per-dataset label flip (LOCO / Krum / base+joint / oracle)
ArticularyWordRecognition 98.78/98.78/94.33/98.78; Epilepsy 100/100/100/100;
EthanolConcentration 30.29/31.94/30.29/31.56; FingerMovements
56.00/52.00/56.00/54.67; HandMovementDirection 35.59/37.39/35.59/40.54;
LSST 58.02/58.14/58.02/58.14; Libras 89.44/90.37/79.07/90.37; NATOPS
87.78/87.78/87.78/87.78; RacketSports 84.65/81.36/84.65/84.87;
SelfRegulationSCP1 84.98/86.01/84.98/86.01; SelfRegulationSCP2
51.85/53.33/51.85/53.33; UWaveGestureLibrary 81.88/78.02/72.81/89.06.
LOCO beats Krum on 3 datasets, ties 3, loses 6 — pooled win is driven by
large gains where base+joint failed (UWave +9.07 over base+joint, Libras
+10.37, Articulary +4.45); on 6 datasets LOCO adds nothing over base+joint
and Krum remains ahead there. Weak/mixed detail kept visible.

Malicious LOCO weight mean 0.33 (65.3% zero, n=72); honest LOCO weight
mean 0.975 (6.4% downweighted, n=360).

## Boundary
Pilot only: 3 fresh seeds, IID label flip only, same 12 datasets as
original scope check (fresh cells, not fresh datasets). Margin over Krum
is +0.35pp — narrow, no significance claim. Non-IID multivariate LOCO,
other attacks, and larger seed count untested here.
