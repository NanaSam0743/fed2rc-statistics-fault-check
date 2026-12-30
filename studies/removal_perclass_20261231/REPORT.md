# Per-class weight removal-solve test — report (2026-12-31)

Preregistered in PREREGISTRATION.md before execution. 180/216 cells
attempted; 18 partition failures, all severe beta=0.1 binary datasets
(ECG200, FreezerRegularTrain, GunPointAgeSpan,
GunPointMaleVersusFemale, GunPointOldVersusYoung, Ham; 3 seeds each),
recorded not replaced. CPU 93.4/4,000 CPU-s. No manuscript edit,
nothing submitted/sent/pushed.

## Accuracy, dataset-mean %, pooled 12 datasets, attack condition

| Regime | Metric | Clean | Hard removal | Per-class oracle | Per-class detected | Detected + reweight |
|---|---|---:|---:|---:|---:|---:|
| IID | removed-client | 85.50 | 84.39 | 83.83 | 81.10 | 79.87 |
| IID | overall | 85.30 | 84.16 | 83.68 | 81.11 | 79.67 |
| beta=0.5 | removed-client | 85.49 | 82.53 | 81.15 | 74.43 | 75.92 |
| beta=0.5 | overall | 85.09 | 83.71 | 82.96 | 78.56 | 76.02 |
| beta=0.1 | removed-client | 79.14 | 67.24 | 63.51 | 46.96 | 50.55 |
| beta=0.1 | overall | 77.02 | 75.01 | 73.45 | 67.15 | 67.74 |

Severe panel split, removed-client: binary clean 86.76, hard 86.77,
oracle 84.00, detected 76.03, detected+reweight 86.79; many-class
clean 75.33, hard 57.47, oracle 53.26, detected 32.43,
detected+reweight 32.43. Hard-removal loss was material severe
pooled (-11.90 removed-client vs clean), driven by many-class.

## Gates (assistant-owned, preregistered): FAIL

- Detected severe removed-client vs hard: -20.28 (gate >= +2.0).
- Detected severe overall vs hard: -7.86 (gate >= -0.5).
- Detected honest cost pooled: -0.04 (gate within 0.5, pass).
- Detected+reweight: -16.69 / -7.27 / -0.03. Also fail.

## Oracle vs detected gap

Oracle severe removed-client 63.51 vs detected 46.96: gap 16.55
points. Even oracle is below hard removal (67.24): retaining full A
geometry with zeroed B columns dilutes the ridge solution rather than
helping, so the per-class idea fails at oracle level on this panel,
before detection quality matters. Detection additionally retained too
much flipped B under severe skew: mean detected designated B weight
0.828 severe attack (0.614 IID, 0.647 beta=0.5), because few eligible
clients per class and large MAD make robust z small; honest-control
mean weights 0.972-0.995, so honest cost stayed near zero.

## Verdict

Removal loss remains unsolved by per-class weighting. Paper-writable:
no as a solve claim; at most an appendix negative/design note
(full-A retention hurts even with oracle B weights; per-class
detection retains flipped columns under severe skew).
