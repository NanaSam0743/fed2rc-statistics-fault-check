# Fed2RC PBSS confirmatory report (2026-12-28)

**Verdict: PASS all preregistered gates.** Nothing submitted/uploaded/sent.
Manuscript unchanged until parent/Saqib/ChatGPT gate.

## Execution
8 new UCR datasets CricketX, FaceAll, HandOutlines,
LargeKitchenAppliances, RefrigerationDevices, ScreenType, Strawberry,
UWaveGestureLibraryX; seeds 50/51/52; iid/beta0.5/beta0.1/shifted.
97/97 tasks, 96/96 splits attempted, 0 partition failures.
CPU 2,927.66 tasks + 29.26 smoke (Computers seed99) =
**2,956.92/3,500 CPU-s**. Lab 3 workers nice-10, atomic flock
reservation 45/task (ledger cap 3,470 + smoke within 3,500).
Thesis PID 34131 alive 100% CPU before/during/after, untouched;
Waqas untouched.
Infrastructure incident: lab ucr.zip subset lacked HandOutlines;
12 tasks initially failed KeyError (recorded cpu 0.0, preserved in
lab out/failed_archive_missing/). Archive repaired with the intended
HandOutlines TRAIN/TEST from local UCR archive, only those 12 frozen
tasks rerun within remaining cap. No dataset/cell/gate change.

## Gates (pooled 96 splits)
- Exactness synthetic PASS (max W diff ~1e-13, honest/roots 20/20,
  label tamper 2/2). Roots PASS 960/960. Honest recompute max rel 0.0.
- Material tamper detection PASS **948/948 = 100%** (gate >=99%;
  Wilson95 [99.60%,100%]). Per family all 100% (gate >=95%):
  pair_gram_perm 192/192, scale 192/192, gaussian 192/192,
  labelflip_stats 90/90 (102 no-op excluded), class_targeted_stats
  90/90 (102 no-op excluded), moment_mimicry_stats 192/192.
  Per seed: 316/316, 314/314, 318/318.
- Honest false rejection PASS **0/960** (gate <=1%).
- Accuracy contrast PBSS-C0 (negative=cost) PASS: honest **+0.49pp**
  (75.46% vs 74.97%, gate >=-0.5), severe **+1.06pp** (gate >=-1.0),
  minority **+1.54pp** (gate >=-0.5).
- Shifted honest rejection PASS **PBSS 0% vs C0 100%** (n=24).
- Completeness 97/97; cap PASS.

## Secondary / boundaries (not gated)
- PBSS+C0 honest = C0 exactly (PBSS accepts all honest; contrast 0.00pp);
  shifted PBSS+C0 rejection 100% (C0 layer rejects), honest downweight
  rate 5.10%. Defence-in-depth reintroduces minority/shift cost.
- Residual detected-attack damage PBSS 1.69pp (pair/scale/gaussian/
  moment) and 0.97pp (labelflip/class-targeted) vs C0 1.93-2.00 /
  1.30pp: detection removes tampered clients, losing their honest data.
- Adaptive within-tolerance: 192/192 no-op, PBSS damage 0.00pp.
- Pre-commit poisoning boundary: malicious accept **100%**, damage
  PBSS 1.66pp vs C0 1.67pp. PBSS does not detect pre-commit poisoning;
  not counted as detection success.

## Interpretation
Confirmatory evidence: with server-assigned committed manifests +
audit recompute (tol 1e-8), post-assignment material statistic
tampering was detected 948/948 across 8 fresh datasets/3 seeds with
zero honest/shifted/minority cost. Boundary remains pre-commit
data/label poisoning, self-commit, and audit access to committed
records. No general Byzantine-robustness claim.
