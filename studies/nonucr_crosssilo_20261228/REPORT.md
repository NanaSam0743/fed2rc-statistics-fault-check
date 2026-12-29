# Fed2RC non-UCR cross-silo-style study report (2026-12-28)

**Verdict: PASS all 10 preregistered gates** (PREREGISTRATION.md written
before any panel outcome; only dataset metadata inspected beforehand to
freeze eligibility). Nothing submitted/sent/uploaded; manuscript not
edited; thesis/Waqas untouched (local only, nice-10, 1 thread). Weak/
boundary results are in their own section below, not buried. This is a
simulated cross-silo-style partition study, NOT a real deployment: no
real institutions, network, or silo infrastructure.

## Execution
Synthetic smoke (standardized-normal d=64 C=10 full contexts + 16,000x16
leaf enrolment, non-panel) 2.06 CPU-s, projected Level A 619 <= 3,000,
so the preregistered ladder chose **Level A: 12 datasets x seeds 80-84
x 5 regimes (iid, label beta0.5, severe beta0.1, quantity+label skew,
shifted) = 300 splits + synthetic**. First tasks (synthetic + iris
seed80 iid) verified before the full run. One service restart killed
the runner at 300/301 tasks (SIGTERM, stale tmp + ledger reservation);
stale reservation cleared and the final task resumed checkpoint-safe,
no task rerun. **301/301 tasks, 300/300 splits, 0 failures, CPU
213.30 tasks + 2.06 smoke = 215.37/6,000 CPU-s.** (Pre-preregistration
metadata eligibility fetch of OpenML candidates took ~109 s wall,
mostly download; datasets then cached locally. Not counted in the cap,
stated plainly.) Exact-hash C0* weight caching: 7,028 hits.

## Datasets / stratum
12 public non-UCR datasets, none in any prior PBSS/integration panel,
>=8 domains: iris 150x4 C3 (botany), wine 178x13 C3 (chemistry),
breast_cancer 569x30 C2 (biomedical), digits 1797x64 C10 (handwriting
image) — sklearn bundled, no download; sonar OpenML id40 208x60 C2
(radar), ionosphere id59 351x34 C2 (atmospheric radar), spambase id44
4601x57 C2 (email text), vehicle id54 846x18 C4 (silhouette image),
segment id36 2310x19 C7 (image segmentation), pendigits id32
10992x16 C10 (handwriting), letter id6 20000x16 C26 (OCR), satimage
id182 6430x36 C6 (remote sensing) — OpenML v1, licence "Public".
Exclusions before outcomes, metadata only: glass (min class 9), magic
(no active OpenML dataset found), diabetes (zero-coded missing),
heart-statlog (categorical-coded), waveform-5000/optdigits (eligible,
not selected: synthetic / digits-domain duplicate). No selection on
defence performance. Per split: stratified 80/20 train/test,
train-fold standardization frozen, raw standardized features (NO
MiniRocket, NO K=924 pooling, features NOT in [0,1]), A=Z'Z (d x d),
B=Z'Y, ridge lambda=1, no intercept, N=10 silos, 2 malicious,
min-silo repair (13,164 moves total, max 1,159/split; realised client
sizes 5..7,980). Arms: undefended, C0*, PBSS, INTEGRATED,
INTEGRATED+SAC (HMAC registered-manifest salvage, labelled), oracle.
14 contexts/split as prior study, adapted to standardized stats
(substitution +1.0 sd, shifted honest +0.5 sd before commitment).

## C0 portability audit (key design finding, preregistered adapter)
defence_weights is dimension-agnostic only if K_expected=d is passed
(prior calls defaulted to 924); all calls here pass K_expected=d,
C_expected=C. But four components assume MiniRocket features in
[0,1]: feasibility diag_bound / B_bound / B_consistency and joint
bound_flag (joint_Bcount). On standardized raw features these are
invalid, and empirically **unmodified C0 would hard-reject
3,000/3,000 honest clients** (B_consistency 3,000, joint_Bcount
2,998, B_bound 2,996, diag_bound 2,903). Preregistered adapter C0*:
original feas_psd/joint_stats/defence_weights, exactly those four
domain codes removed, everything else (thresholds, joint tolerances
calibrated on MiniRocket, LOCO, profile over all pairs at d!=924)
unchanged. Claims must say C0* (domain-adapted), not unmodified C0.
All other pipeline primitives imported unchanged from prior
integration/SAC code; d-aware equivalents only where K=924/[0,1] was
hard-coded (documented in experiment.py header).

## Gates (pooled 300 splits; pp = percentage points)
1. Completeness/cap PASS 301/301, 215.37/6,000 CPU-s.
2. Zero rejected influence PASS exact: synthetic extreme rejected
   (+1e6/-3e5) INTEGRATED hashes identical, undefended differ,
   extreme forged SAC salvages to honest SAC hash; panel INTEGRATED
   rejected weights 5,392/5,392 exactly 0; SAC salvaged
   effective-stats hash = registered hash 6,892/6,892.
3. Audit replay PASS exact 4,200/4,200 INTEGRATED and 4,200/4,200
   INTEGRATED+SAC panel evals + synthetic; 0 empty aggregates.
4. Post-commit material detection PASS **3,372/3,372 = 100%** both
   PBSS rejection and SAC rejection+salvage (Wilson95 [99.89,100];
   228 no-op excluded, conformance-labelled). Per family:
   pair_gram_perm/scale/gaussian/moment_mimicry 600/600,
   labelflip/class_targeted 486/486 (114+114 no-op). Per dataset,
   per seed (672-680/672-680), per regime (iid/noniid/quantity
   680/680, severe 654/654, shifted 678/678) all 100% both stages.
5. Honest false rejection PASS PBSS **0/3,000**, SAC **0/3,000**
   (Wilson95 [0,0.13%]); under attacks 0/31,200 each; shifted stage
   rejection 0/60 both.
6. SAC forgery+replay PASS **2,756/2,756 = 100%** realised material
   (Wilson95 [99.86,100]; 244 no-op): (a) precommit forge 436/436,
   (b) substitution 600/600, (d) count inflation 600/600,
   (f) omission 520/520 (80 no-op), (c1) replay-other 600/600;
   duplicate (g) second submission 600/600 replay_seen.
7. Boundaries exact (not success): precommit poison PBSS accepts
   600/600 (436/436 material vs honest registered); substitution
   PBSS accepts 600/600; compromised source SAC accepts 600/600
   (436/436 material).
8. No silent fallback PASS: failure injection refused 12/12 (audit
   weight/accepted-set/stats-hash/rejected-nonzero-weight, enrolment
   root/leaf/assignment-replay/padding, SAC registered-manifest
   tamper/missing, SAC audit tamper, effective-hash mismatch);
   salvage logged 6,892/6,892. No unverified contribution reaches
   the solver (rejected weight 0 + salvage hash + injection refusal).
9. Honest harm PASS: pooled honest INTEGRATED+SAC - PBSS-alone
   **-0.18pp** CI [-0.35,-0.01] (>= -2.0 bound); SAC honest cost
   0.00pp [0,0] (exact by construction, wiring test); 0 empty honest
   aggregates. Per-dataset worst: digits -1.21pp.
10. Synthetic exactness PASS (honest accept, binding mutations,
    HMAC wrong-key, padding, duplicate).

## Accuracy (mean %, paired contrasts 95% CI)
Honest: undefended/PBSS/oracle 83.24, C0*/INTEGRATED/INTEGRATED+SAC
83.06. Post-commit pooled (n=1,800): undefended 80.20, C0* 82.14,
PBSS 82.60, INTEGRATED 82.32, **INTEGRATED+SAC 83.06** (= honest C0*
level; salvage restores signed honest stats), oracle 82.53.
INTEGRATED-C0* +0.18pp [+0.05,+0.30]; SAC-INTEGRATED **+0.75pp
[+0.61,+0.88]**; SAC-C0* +0.93pp [+0.77,+1.08]. Precommit:
SAC-INTEGRATED **+0.79pp [+0.49,+1.09]** (INTEGRATED 82.27, SAC
83.06). Mixed SAC-INTEGRATED +0.72pp [+0.40,+1.04]. Compromised
source: SAC = INTEGRATED = 82.27, damage vs honest SAC level 0.79pp,
accepted always. Rare-class accuracy: honest SAC 76.25 vs PBSS
77.11; precommit SAC 76.25 vs INTEGRATED 71.98; compromised SAC
71.98. Per-dataset post-commit SAC-INTEGRATED: letter +2.68
[+2.11,+3.25], digits +2.21 [+1.54,+2.87], satimage +1.12, sonar
+0.88, iris +0.80, ionosphere +0.57, spambase +0.54, breast_cancer
+0.53, pendigits +0.38, wine +0.22, **segment -0.15 [-0.56,+0.26],
vehicle -0.84 [-1.09,-0.60]** (salvage restoration hurts there
because C0* reweighting over the restored set is worse than
excluding malicious silos; kept visible). Per-regime post-commit
SAC-INTEGRATED: severe +1.50, shifted +0.87, noniid +0.61, iid
+0.45, quantity_label +0.30pp. Overhead per split (14 evals):
commit+sign/register 0.019s, verify PBSS+SAC 0.008s, aggregate incl
C0* 0.248s, total 0.71 CPU-s/split; peak RSS max 195,812 KB.
Verification ~1% of split CPU at these dimensions.

## Boundaries / weaknesses (kept visible, prominent)
- **Unmodified C0 does not port**: 3,000/3,000 honest clients carry a
  [0,1]-domain hard-reject code on standardized features. The
  integrity pipeline (PBSS/SAC/audit) ports unchanged; the C0 stage
  needs the declared C0* domain adaptation. Any manuscript claim of
  "same defence, new domain" would be false without this qualifier.
- **Compromised/colluding source: SAC accepts validly signed poison
  600/600** (436 material). Origin authentication, not semantic
  truth. PBSS alone accepts precommit poison and substitution
  600/600; only tier-2 SAC closes client-side pre-commit forgery.
- **Shifted honest clients finally rejected 36/60 (60%)** by the C0*
  stage in INTEGRATED and INTEGRATED+SAC (mean final weight 0.37),
  though PBSS/SAC stage rejection is 0/60. Better than UCR (32/32)
  but still the majority; SAC does not fix it.
- **C0* honest cost -0.18pp pooled, -1.21pp digits, -0.86pp under
  severe regime** (83.23 -> 82.37); under post-commit attack
  INTEGRATED (82.32) trails PBSS-alone (82.60) and oracle (82.53):
  excluding rejected silos loses honest data, which SAC salvage
  recovers (+0.75pp) — but on vehicle/segment salvage restoration
  itself loses (-0.84/-0.15pp vs INTEGRATED).
- Detection denominators are realised-tamper conformance (rel>tol /
  counts mismatch is the verifier rule), not independent detection
  evidence. No-ops: labelflip/class_targeted 114/600 each, SAC (a)
  164/600, omission 80/600.
- Simulated cross-silo-style partitions on one machine, not real
  deployment/institutions/network/Sybil enrolment. Four small
  bundled datasets (iris/wine/breast_cancer n<=569); digits/
  pendigits/letter related handwriting/OCR; min-silo repair moves
  (13,164) soften realised severe skew, especially small datasets.
  No intercept in ridge (class prior unmodelled; letter honest
  55.6%). HMAC symmetric (server can forge; weaker than Ed25519).
  Salvage needs auditor access to registered records
  (trust/compute/privacy tradeoff); manifest reveals n + class
  counts; source sees raw records. Joint tolerances were calibrated
  on MiniRocket and transferred unretuned — they held here, but that
  is one panel, not a calibration guarantee.

## Score-relevant implication (estimate context only)
ChatGPT(7) context was 8.5/10 top-tier readiness estimate, submission
HOLD. This PASS adds the requested non-UCR cross-silo-style evidence:
12 datasets / >=8 domains, 300 splits, 5 regimes incl quantity+label
skew, integrity gates exact at larger scale than the UCR integration,
SAC gains +0.75pp post-commit / +0.79pp precommit with CIs excluding
0, zero honest stage rejection. It also surfaces a reviewer-visible
portability boundary (unmodified C0 rejects 100% honest off-[0,1];
C0* variant required) plus shifted 60% final rejection and
vehicle/segment negative salvage gain. Whether that nets toward 9/10
is parent/ChatGPT(7)'s call; no score claim made here, manuscript
submission remains HOLD.

Files: PREREGISTRATION.md, experiment.py, analyze.py, result.json,
out/ (schedule, ledger, per-task json, run.log).
