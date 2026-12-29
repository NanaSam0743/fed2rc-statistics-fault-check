# Fed2RC expanded PBSS+SAC integration report (2026-12-28)

**Verdict: PASS all 10 preregistered gates** (PREREGISTRATION.md written
before any smoke/panel outcome; ChatGPT(7) GO candidate (i)).
Nothing submitted/sent/uploaded; manuscript not edited; thesis/Waqas
untouched (local only, nice-10, 1 thread). Weak/boundary results are
in their own section below, not buried.

## Execution
Smoke (Computers seed 99, non-panel, full context set) 32.76 CPU-s +
partition feasibility 160/160 cells, 0 failures, 2.18 CPU-s, so the
preregistered budget ladder chose **Level B**: 8 datasets fresh vs the
prior integration panel (CricketX, DistalPhalanxTW,
LargeKitchenAppliances, MiddlePhalanxOutlineCorrect,
ProximalPhalanxOutlineCorrect, RefrigerationDevices, SwedishLeaf,
SyntheticControl; some appeared in earlier PBSS pilot/confirmatory
panels) x seeds 70-73 x iid/noniid beta0.5/severe beta0.1/shifted =
128 splits + synthetic. First task (synthetic + CricketX seed70 iid)
verified before the full run. **129/129 tasks, 128/128 splits,
CPU 4,065.55 tasks + 34.94 smoke/feasibility = 4,100.49/6,000 CPU-s.**
Frozen protocol: N=10, 2 malicious, K=924, lambda=1, authenticated
counts, fuller leaf binding, tol 1e-8. Exact-hash C0 weight caching:
3,010 cache hits (identical inputs only, logged in result.json).

## Pipeline as implemented
PBSS enrolment commitment (fuller binding) + SAC registration:
trusted collector HMAC-SHA256-signs each batch manifest (key client
does not hold; symmetric source-server key, weaker than pilot_v2
Ed25519, stated plainly) and registers it before statistics.
Arms: undefended, C0, PBSS alone, INTEGRATED (PBSS gate -> C0 over
accepted subset only), INTEGRATED+SAC (SAC verification vs registered
manifest; on failure, logged registered-manifest salvage with
auditor-recomputed Stats(registered signed records), then C0 over the
effective 10-client set), oracle. 14 contexts/split: honest, 6
post-commit families, precommit poison (SAC a), substitution (b),
count inflation (d), omission (f), replay-other (c1), mixed,
compromised source, plus duplicate-resubmission (g) verification.

## Gates (pooled 128 splits; pp = percentage points)
1. Completeness/cap PASS 129/129, 4,100.49/6,000 CPU-s.
2. Zero rejected influence PASS exact: synthetic extreme rejected
   (+1e6 / -3e5) INTEGRATED hashes identical and undefended differ;
   extreme forged SAC submissions salvage to the honest SAC hash
   exactly; panel INTEGRATED rejected weights 2,160/2,160 exactly 0;
   SAC salvaged effective-stats hash = registered hash 2,800/2,800
   (forged submitted stats provably unused).
3. Audit replay PASS exact 1,792/1,792 INTEGRATED and 1,792/1,792
   INTEGRATED+SAC panel evals + synthetic.
4. Post-commit material detection PASS **1,320/1,320 = 100%** for
   both PBSS rejection and SAC rejection+salvage (Wilson95
   [99.71,100]; conformance-labelled, see weaknesses). Per family:
   pair_gram_perm/scale/gaussian/moment_mimicry 256/256,
   labelflip/class_targeted 148/148 (108+108 no-op excluded).
   Per dataset 128-192/128-192, per seed 328-332/328-332, per regime
   iid 336/336, noniid 334/334, severe 316/316, shifted 334/334,
   all 100% both stages.
5. Honest false rejection PASS PBSS **0/1,280**, SAC **0/1,280**
   (Wilson95 [0,0.30%]); under attacks 0/13,312 each; shifted stage
   rejection PBSS 0/32, SAC 0/32, PBSS-alone 0/32.
6. SAC forgery+replay rejection PASS **1,348/1,348 = 100%** realised
   material (Wilson95 [99.72,100]): (a) label-flip forge 124/124
   manifest_sig_invalid (132 no-op), (b) substitution 256/256
   sig_invalid, (d) count inflation 256/256 counts_mismatch,
   (f) omission 200/200 counts_mismatch (56 no-op), (c1) replay
   other client 256/256 binding_mismatch, (g) duplicate second
   submission 256/256 replay_seen.
7. Boundaries reported exact (not success): precommit poison PBSS
   accepts 256/256 (124/124 material); compromised source SAC
   accepts 256/256 (124/124 material), all reason=accept.
8. No silent fallback PASS: failure injection refused 7/7 prior
   integration injections + 4/4 SAC (registered-manifest tamper,
   registered-manifest missing, SAC audit weight tamper, effective
   stats hash mismatch); salvage logged 2,800/2,800 SAC rejections.
9. SAC honest cost PASS: INTEGRATED+SAC - INTEGRATED honest
   **0.00pp** CI [0,0] n=128 (exact by construction when SAC accepts
   all honest; tests wiring, not statistical cost).
10. Synthetic exactness PASS: base integration synthetic ok
    (honest 20/20, binding mutations all rejected, padding count
    authentication) + SAC HMAC wrong-key rejected
    (manifest_sig_invalid), duplicate replay_seen.

## Accuracy (mean %, paired contrasts with 95% CI)
Honest: undefended/PBSS/oracle 79.90, C0/INTEGRATED/INTEGRATED+SAC
79.38. INTEGRATED-C0 0.00pp [0,0]; SAC-INTEGRATED 0.00pp [0,0].
Post-commit pooled (n=768): undefended 70.60, C0 77.83, PBSS 78.21,
INTEGRATED 77.83, **INTEGRATED+SAC 79.38** (= honest C0 level;
salvage restores signed honest stats), oracle 78.07.
INTEGRATED-C0 -0.0004pp [-0.016,+0.015]; SAC-INTEGRATED
**+1.547pp [+1.337,+1.757]**; SAC-C0 +1.547pp [+1.337,+1.756].
Per family SAC-INTEGRATED: pair_gram_perm/scale/gaussian/
moment_mimicry +1.637pp [+1.119,+2.155], labelflip/class_targeted
+1.366pp [+0.856,+1.876].
Precommit: undefended/PBSS 78.23, C0/INTEGRATED 77.64,
INTEGRATED+SAC 79.38, oracle 78.07; SAC-INTEGRATED
**+1.733pp [+1.085,+2.381]**, INTEGRATED-C0 0.00pp.
Mixed: C0/INTEGRATED 77.64, PBSS 77.96, INTEGRATED+SAC 79.38;
SAC-INTEGRATED +1.738pp [+1.114,+2.363]; scale client PBSS-rejected
128/128, poison client PBSS-accepted 128/128, SAC rejected both
256/256. SAC contexts: substitution/count-inflate/omission/
replay-other INTEGRATED+SAC all 79.38 (full salvage restoration)
vs INTEGRATED 78.03/77.74/77.83/77.74.
Compromised source: INTEGRATED+SAC 77.64 = INTEGRATED = C0,
SAC-INTEGRATED 0.00pp; damage vs honest SAC level 1.73pp, accepted
always (boundary).
Overhead per split (mean, 14 evals): commit+sign/register 0.020s,
verify PBSS+SAC 0.174s (0.012s/eval), aggregate incl. C0 26.42s,
total 31.58 CPU-s/split; peak RSS max 747,476 KB. Verification is
~0.5% of split CPU; C0 defence_weights dominates. Cache hits mean
aggregate time understates uncached C0 cost.

## Boundaries / weaknesses (kept visible, prominent)
- **Compromised/colluding source: SAC accepts validly signed poison
  256/256.** Origin authentication, not semantic truth. Same for
  poison before source signing and source-side omission (undetectable
  by design, not simulated). PBSS alone accepts precommit poison
  256/256; only the tier-2 SAC trust assumption closes client-side
  pre-commit forgery.
- **Shifted honest clients are still finally rejected 32/32** by the
  C0 stage in both INTEGRATED and INTEGRATED+SAC (mean weight 0.0),
  even though PBSS/SAC stage rejection is 0/32. Integration inherits
  C0's shifted cost; SAC does not fix it.
- **Honest cost of C0 stage: -0.52pp** (79.38 vs PBSS-alone/
  undefended 79.90 honest), and under post-commit attack INTEGRATED
  (77.83) is below PBSS-alone (78.21) and oracle (78.07): excluding
  rejected clients loses their honest data, which is exactly what
  SAC salvage recovers (+1.55pp). Without auditor record access,
  salvage is impossible and SAC v1 exclusion damage applies.
- Salvage cost stated plainly: where registered records are
  auditor-accessible, client compute is redundant (tier-2
  trust/compute/privacy tradeoff); manifest reveals n + exact class
  counts; source sees raw records; committed records are MiniRocket
  feature rows, so the transform must run inside the trust boundary.
- Detection denominators are realised-tamper conformance (rel>tol /
  counts mismatch is the verifier rule), not independent detection
  evidence. No-op cells are large for label families (labelflip/
  class_targeted 108/256 each, SAC (a) 132/256, omission 56/256):
  rare->majority poison is often immaterial on these cells.
- HMAC is symmetric: server holds the source key, so a compromised
  server can forge manifests (pilot_v2 Ed25519 did not have this).
  Audit replay detects tampering only if audit_core_hash is anchored
  in authenticated storage. Single simulated source; no
  rotation/revocation, network adversary beyond replay/substitution,
  or Sybil enrolment simulated. Level B (4 seeds), not Level A,
  per the preregistered smoke ladder; local versions may differ
  from lab. Honest contrasts are exact-zero by construction.

## Score-relevant implication (estimate context only)
ChatGPT(7) context was 8.3/10 top-tier readiness estimate with this
expanded integration+SAC run as candidate (i) evidence. This PASS
supplies that evidence at larger scale than the prior integration
(128 vs 64 splits, 8 fresh-vs-integration datasets, 4 seeds, SAC
combined end-to-end with separately identifiable arm, +1.55pp
post-commit / +1.73pp precommit paired gains over INTEGRATED with
CIs excluding 0, zero honest rejection, exact zero-influence/replay).
It does not by itself establish 9/10: compromised-source boundary,
shifted 32/32 final rejection, C0 honest cost, salvage trust/compute
tradeoff, and conformance-labelled detection remain reviewer-visible
weaknesses. Score decision is parent/ChatGPT(7)'s; manuscript
submission remains HOLD.

Files: PREREGISTRATION.md, experiment.py, analyze.py, result.json,
out/ (schedule, ledger, per-task json, run.log).
