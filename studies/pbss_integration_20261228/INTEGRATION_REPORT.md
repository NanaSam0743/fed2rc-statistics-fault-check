# Fed2RC PBSS+Fed2RC integration report (2026-12-28)

**Verdict: PASS all 12 preregistered gates** (PREREGISTRATION.md written
before any run, incl. ChatGPT(7) 05:08 amendments + fuller-binding
amendment; no outcomes seen before preregistration). Nothing
submitted/sent; manuscript and ledger untouched (parent's).

## Execution
additional-auth check; thesis PID 34131 could NOT be verified this run
and nothing on lab was touched (Waqas likewise untouched). Local
fallback per task: single worker nice-10, venv sktime 1.3.0 /
scikit-learn 1.9.1 / numba 0.68.1 / numpy 1.26.4 (lab versions unknown;
MiniRocket preprocessing version string bound in leaves).
Fresh panel Level A (smoke Computers seed99 29.56 CPU-s <= 50):
8 datasets CricketY, DistalPhalanxOutlineCorrect, MedicalImages,
MiddlePhalanxTW, OSULeaf, ProximalPhalanxTW, SmallKitchenAppliances,
SmoothSubspace; seeds 60/61; iid/beta0.5/beta0.1/shifted.
Partition feasibility 64/64 cells, 0 failures (1.96 CPU-s).
65/65 tasks (64 splits + synthetic), 64/64 splits attempted.
CPU 1,700.65 tasks + 31.52 smoke/feasibility = **1,732.17/3,500 CPU-s**.

## Pipeline as implemented (genuinely end-to-end)
Enrolment commitment with fuller leaf binding
(salt||assignment_id||client_id||preprocessing_version||nonce||idx||
label||feature-row Z, length-prefixed, domain-separated) and
authenticated leaf count in root_commit -> submission -> PBSS gate
(root_commit/leaf_count/counts exact, rel diff <= 1e-8) -> C0
defence_weights computed ONLY over PBSS-accepted clients (rejected
excluded from federation/base/LOCO/joint reference) -> weighted
aggregate -> per-client audit log + aggregate/model SHA256.
PBSS-alone arm = uniform weight 1 accepted / 0 rejected.
Exact-equivalence cache: 160/576 evals (accepted=all, identical C0
inputs) reused C0 weights, logged.

## Gates (pooled 64 splits; signed contrasts INTEGRATED-C0, pp)
- Completeness/cap PASS 65/65, 1,732.17/3,500.
- Material detection PASS **688/688 = 100%** realised denominator
  (conformance-labelled; Wilson95 [99.44,100]); per family all 100%:
  pair_gram_perm/scale/gaussian/moment_mimicry 128/128,
  labelflip/class_targeted 88/88 (40+40 no-op excluded).
  Per dataset 64-96/64-96 all 100%; per seed 344/344 each;
  per dist iid 176/176, beta0.5 174/174, severe 164/164, shifted 174/174.
- Honest PBSS false rejection PASS **0/640** (Wilson95 [0,0.60%]);
  honest rejection under attacks 0/3,072.
- Honest contrast PASS **0.00pp** CI [0,0] (n=64; trivially exact:
  PBSS accepts all honest, integrated = C0); severe 0.00pp (n=16).
  Honest acc: undefended/PBSS/oracle 78.91%, C0/INTEGRATED 78.65%.
- Attack contrast PASS **-0.009pp** CI [-0.028,+0.010] (n=384).
  Attack acc: undefended 68.96%, C0 76.29%, INTEGRATED 76.28%,
  PBSS-alone 76.91%, oracle 76.73%.
  Per family contrast: scale/gaussian/class_targeted 0.000pp,
  pair_gram_perm -0.004, labelflip -0.021, moment_mimicry -0.029pp.
- Shifted PASS PBSS-stage rejection **0/16**, PBSS-alone 0/16;
  reported exact (not gated): INTEGRATED final rejection **16/16**,
  downweight 16/16, mean weight 0.0 — C0 stage rejects every shifted
  honest client, integration reintroduces the shifted cost.
- Zero rejected-client influence PASS: synthetic extreme rejected
  scale +1e6 vs -3e5 give identical integrated aggregate/model hash
  2399a554...; undefended hashes differ; panel rejected weights
  752/752 exactly 0.
- Audit reproducibility PASS replay **576/576** panel evals +
  synthetic exact hash match.
- Failure injection PASS **7/7 refused**, no fallback: audit weight
  tamper, audit accepted-set tamper, stats-hash mismatch,
  root_commit mismatch, leaf_count mismatch, assignment/nonce
  replay, duplicate-last padding enrolment.
- Mixed PASS: scale client PBSS-rejected 64/64; mixed contrast
  **0.00pp** CI [0,0]; poison client PBSS-accepted 64/64 (boundary),
  integrated weight mean 0.914 = C0 mean 0.914, downweighted 11/64.
  Mixed acc: undefended 78.22%, C0/INTEGRATED 76.72%, PBSS 77.43%,
  oracle 76.73%.
- Synthetic exactness PASS: honest 20/20, max W diff ~1.5e-13,
  fuller-binding mutations (client_id, assignment, nonce,
  preprocessing version, salt, leaf_count, root_commit) all rejected
  2/2 trials; padding [a,b,c]=[a,b,c,c] Merkle root same, count
  authentication rejects it at enrolment.

## Boundaries / weaknesses (kept visible)
- Pre-commit poisoning: PBSS accepts **128/128** malicious; integrated
  acc 77.38% = C0, PBSS-alone 77.73%. No detection claim.
- Integration adds ~no accuracy over C0 here: C0 already hard-rejects
  or neutralises most material tampering (several family contrasts
  exactly 0), and integrated inherits C0's honest/shifted downweight
  cost (honest -0.25pp vs PBSS-alone; shifted 16/16 final rejection;
  attack acc below PBSS-alone by 0.63pp). Value shown is provenance/
  audit/zero-influence guarantees, not accuracy gain.
- Detection denominator is realised-tamper conformance (rel>TOL is
  the verifier rule), not independent detection evidence.
- Audit replay detects tampering only if audit_core_hash is anchored
  in authenticated storage; an attacker who rewrites log + hashes
  consistently is not detected (no signing key in design).
- Audit recompute needs committed feature rows Z (audit access /
  trusted assignment assumptions unchanged); committed records are
  features, not raw series.
- Local run, 2 seeds, sktime/sklearn versions may differ from lab;
  honest/severe contrasts are exact-zero by construction when PBSS
  accepts all, so they test wiring, not statistical cost.
- ChatGPT(7) context: 7.2/10 top-tier readiness now, ~8.2 conditional
  if all pass (estimate, named scale; not 9). This PASS is the
  conditional evidence; score decision is parent/ChatGPT(7)'s.

Files: PREREGISTRATION.md, integration.py, analyze.py,
integration_result.json, out/ (schedule, ledger, per-task json, log).
