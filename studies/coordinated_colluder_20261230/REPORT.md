# Coordinated colluder test — report (2026-12-30)

Preregistered in PREREGISTRATION.md before execution. 192/192 cells
completed, 0 partition failures, 0 fallback-class cells, CPU 569.8/4,000
CPU-s (4 local shards; thesis/lab untouched). 8 LOCO-strict UCR datasets
(all binary), fresh seeds 180-182, IID + beta=0.5, N=10. Colluders shared
one pooled label-flipped source with nested identical draws, exact
enrolled counts, feasible/jointly consistent statistics (0/432 colluder
instances hard-rejected). No manuscript edit, nothing submitted/sent/pushed.

## Accuracy (dataset-mean %, pooled IID+non-IID)

| Fault | Exact | Statistical (base+joint+LOCO) | Krum | PBSS remedy |
|---|---|---|---|---|
| Honest | 91.53 | 91.38 | 91.53 | 91.53 |
| 20% | 86.25 | 88.87 | 86.07 | 91.41 |
| 30% | 79.29 | 80.55 | 74.94 | 90.35 |
| 40% | 73.34 | 74.34 | 59.72 | 90.39 |

By distribution, statistical/remedy: 20% IID 89.60/91.91, non-IID
88.13/90.91; 30% IID 83.35/90.37, non-IID 77.75/90.32; 40% IID
76.16/91.15, non-IID 72.52/89.62.

## Detection and reference shift (statistical arm)

| Fault | Colluder mean weight | Rejected (w=0) | Downweighted (w<1) | Honest rejected | Median-profile shift |
|---|---|---|---|---|---|
| 20% | 0.49 | 46.9% | 61.5% | 1.6% | 0.022 |
| 30% | 0.78 | 17.4% | 31.9% | 3.6% | 0.034 |
| 40% | 0.91 | 7.8% | 13.0% | 1.0% | 0.052 |

Yes, references shifted: median class-profile distance from the honest
cell grows monotonically with colluder fraction (0.022 -> 0.034 -> 0.052
relative L2), and colluder mean weight rises 0.49 -> 0.78 -> 0.91 while
rejection falls 46.9% -> 17.4% -> 7.8%. The statistical check still beats
exact sum at every fraction (+2.62/+1.26/+1.00 points) but its margin
shrinks as coordination grows; at 40% it is close to breakdown. Krum is
worse than exact at every fraction and collapses at 40% (59.72%), because
near-identical colluders form the tightest cluster.

## Gates (assistant-owned, preregistered)
- Remedy >= statistical + 2 at 20%: 91.41 vs 88.87 = +2.54. PASS.
- Remedy >= statistical + 2 at 30%: 90.35 vs 80.55 = +9.80. PASS.
- Honest false rejection <= 5% (honest cells, statistical): 4.58%
  (11/240 client instances; honest downweighted 12.1%). PASS, close to
  the gate. Honest accuracy cost is small: 91.38 vs exact 91.53 (-0.15).
- 40% descriptive: remedy 90.39 vs statistical 74.34 (+16.05); no pass
  claim made, breakdown evidence only.

Remedy minus statistical per dataset: 20% range 0.00 to +6.49 (two
datasets tied at 0); 30% +6.06 to +15.61 (all 8 positive); 40% +7.36 to
+22.59 (all 8 positive).

## Caveats
Remedy arm is ground-truth simulated verification (honest weight 1,
colluder weight 0), as in the exact-panel remedy study; it shows the
value of provenance information against coordination, not a new
statistical detection result. Seen binary datasets, fresh seeds, 8
datasets, no significance claim. Coordinated feasible poison remains
inside the paper's stated scope boundary for the statistical layer alone.

## Paper-writable verdict
Yes: main-paper short paragraph or one table row (coordinated colluders,
20/30/40%, statistical margin shrinking, remedy recovering ~90-91%),
with construction and per-dataset detail in appendix. It directly answers
the reviewer coordinated-attack point and supports the breakdown
discussion. Manuscript not edited in this task.
