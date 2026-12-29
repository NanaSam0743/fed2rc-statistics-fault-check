# Traceability: manuscript PBSS/integration/SAC/non-UCR numbers -> source

Manuscript: `files/fed2rc-paper/fed2rc_paper_phase2_final.tex` (line numbers
below). Scope: every quantitative claim in the abstract PBSS sentence (l.54),
PBSS section (ll.582-598), conclusion PBSS sentence (l.619), theory appendix
scale note (l.643), plus Phase-2 P01 headline (ll.54/551/567/619).
Pre-PBSS staged panels (base/joint/LOCO/scope, Table tab:final) are out of
scope here; they belong to `./results/`.
Machine check: 86 of these values are asserted by `verify_package.py`
(manifest `headline_checks`); trusted-pilot aggregates are recomputed from
raw rows there. Rounding: manuscript 2-3 dp, tolerance half-unit of last digit.

## Abstract (l.54) + Conclusion (l.619) — repeats, same sources as below
948/948, 0/960 -> confirmatory (below). 1,348/1,348, +1.55 -> SAC integration.
Twelve non-UCR datasets -> non-UCR panel. P01 +2.06, Holm p=0.0004 -> P01 below.

## Pilot 1 (l.582) — pbss_pilot_20261228/pilot_result.json
- 424/468 (90.6%), below 99% gate: `pooled.material_detection` {424,468,0.90598};
  gate `gates.material_detection_ge99=false`, verdict FAIL.
- Cap-stopped 40/49 tasks: report PILOT_REPORT.md (40/49; 39 splits in
  `splits_attempted` + synthetic). 44 undetected = 468-424, all rel-diff 0:
  PILOT_REPORT forensic section (not a result.json field).

## Pilot 2 (l.582) — pbss_pilot2_20261228/pilot_result.json
- Six fresh datasets: PREREGISTRATION.md panel. 500/500 realised:
  `pooled.material_detection`. 0/480: `pooled.false_rejection`.
  480/480 hash: `pooled.root_ok`. +0.58 pp: `pooled.honest_cost_pp`=0.5827.
  Shifted 0% vs 100%: `pooled.shifted.{pbss,c0}_rej_rate` = 0.0/1.0.

## Provenance synthetic (l.584) — pbss_provenance_20261228/provenance_result.json
- 100 panels, 10 clients: `panels`, PREREGISTRATION. Honest 1,000/1,000:
  `honest`. Seven families 200/200, total 1,400/1,400: `detection.*`.
  Pre-commit boundary 200/200 (l.598): `precommit_boundary`.

## Confirmatory (l.586) — pbss_confirmatory_20261228/confirmatory_result.json
- 97/97 tasks, 96/96 splits: `tasks_total`, `splits_attempted`.
  2,956/3,500 CPU-s: `total_cpu_s`=2956.92, cap in PREREGISTRATION.
  948/948: `pooled.material_detection`. 0/960: `pooled.false_rejection`.
  +0.49/+1.06/+1.54 pp: `pooled.{honest,severe,minority}_contrast_pp.PBSS`
  = 0.4896/1.0606/1.5353. Shifted 0% vs 100%: `pooled.shifted` rates.
  Pre-commit accepted (l.598, no number): `pooled.precommit.mal_accept_rate`=1.0.
- Schema limitation sentence: code-checked, see THEOREM_MAP + provenance audit.

## Integration (l.588) — pbss_integration_20261228/integration_result.json
- Eight datasets, 65/65, 64/64, 1,732/3,500: `tasks_done`, `splits_attempted`,
  `cpu_total`=1732.17. Twelve gates: `gates` (12 keys, all true).
  688/688: `detection.overall`. 0/640: `honest_false_rejection`.
  0.00 / -0.009 pp, CI [-0.028,+0.010]: `honest_contrast.mean_pp`,
  `attack_contrast.{mean_pp,ci95_pp}` = -0.00898, [-0.02789,+0.00992].
  Zero influence: `rejected_weights.all_zero`, `synthetic.zero_influence`.
  576/576 replay: `replay`. 7/7 failure injection: `synthetic.failure_injection`
  (7 keys, all refused; asserted in verify_package.py).
  Shifted 0/16 PBSS, 16/16 final: `shifted.{pbss_stage_rejected,integrated_final_rejected}`.
  Pre-commit 128/128: `precommit.mal_pbss_accept/n`.

## Trusted-source pilots (l.592) — trusted_source_pilot_20261228/{pilot,pilot_v2}_result.json
Raw rows only (48 splits each); NO aggregate fields and NO analyze.py.
Aggregates recomputed from rows by verify_package.py, all exact:
- v1: 301/301 material forgeries rejected, 288/288 replay/duplicate,
  0/384 honest (8 non-designated clients x 48), damage SAC 4.147 pp vs
  PBSS-alone 0.433 pp (manuscript 4.15 / 0.43).
- v2: 279/279, 0/384, damage 0.000 vs 0.971 pp (recomputed 0.9705).
- Compromised source accepted "every tested case": rows
  `attacks.e_compromised_source.sac_accept` all true (43/43 v1, 34/34 v2 material).
- Single source / no rotation / MiniRocket-style map: PREREGISTRATION + PILOT_REPORT.

## SAC integration (l.594) — pbss_sac_integration_20261228/result.json
- 129/129, 128/128, 4,100/6,000: `tasks_done`, `splits_attempted`, `cpu_total`=4100.49.
  Ten gates: `gates` (10, all true). 1,320/1,320 both stages:
  `postcommit_detection.{pbss,sac}_overall`. 0/1,280 each stage:
  `honest_false_rejection.{pbss,sac}`. 1,348/1,348: `sac_forgery.overall`.
  2,160/2,160 zero weight: `rejected_weights`. 1,792/1,792 replay per arm:
  `replay.{integrated,sac}`. ~0.5% verify overhead: `overhead.verify_s_per_split`
  0.1745 / `overhead.cpu_s_per_split` 31.585 = 0.55%.
  +1.55 [1.34,1.76]: `contrasts.postcommit_attack.sac_minus_int` 1.5469 [1.337,1.757].
  +1.73 [1.09,2.38]: `contrasts.precommit.sac_minus_int` 1.7333 [1.085,2.381].
  Zero honest cost: `contrasts.honest.sac_minus_int.mean_pp`=0.0.
  Compromised 256/256: `compromised_boundary.sac_accept`.
  Shifted 0/32 provenance, 32/32 final: `shifted.*`.
  Statistical stage cost 0.52 pp: derived, `arm_acc.honest` PBSS 0.79899 -
  INTEGRATED 0.79377 = 0.5218 pp (no single field; REPORT.md states -0.52).
  Symmetric key/single source/no rotation: PREREGISTRATION + experiment.py HMAC.

## Non-UCR (l.596) — nonucr_crosssilo_20261228/result.json
- Twelve datasets, >=8 domains, five seeds, five regimes, 301/301, 300/300:
  `tasks_done`, `splits_attempted`, PREREGISTRATION panel.
  Ten gates: `gates`/`all_gates_pass`. 3,372/3,372 both stages, 228 no-op:
  `detection_postcommit_pooled.{PBSS,SAC}`. 0/3,000 each stage:
  `honest_false_rejection`. 2,756/2,756: `sac_forgery_pooled`.
  5,392 weight checks: `rejected_weight_zero`. 4,200/4,200 per arm: `replay`.
  +0.75 [0.61,0.88]: `contrasts.postcommit.SAC-INTEGRATED` 0.7454 [0.609,0.881].
  +0.79 pre-commit: `contrasts.precommit.SAC-INTEGRATED`=0.7905.
  Four [0,1] components, unmodified hard-reject 3,000/3,000:
  `unmodified_c0_honest_diag.any_domain_code`; code list in PREREGISTRATION.
  Shifted 36/60: `shifted.INTEGRATED_weight0`. Honest cost 0.18 pooled:
  `contrasts.honest.C0star-PBSS`=-0.1802. Digits 1.21:
  `per_dataset.digits.honest_SAC_minus_PBSS`=-1.2145.
  Vehicle -0.84 / segment -0.15 salvage:
  `per_dataset.{vehicle,segment}.postcommit_SAC_minus_INTEGRATED`.
  Compromised 600/600: `boundaries.compromised_SAC_accept`.

## Theory scale note (l.643)
tau*a1 ~ 2e-3 at paper scale: pbss_theory_20261228/verify_bound_output.txt
(K=924 rows: tau*a1 1.47e-3..1.92e-3). Tolerance 1e-8 (l.578): `TOL=1e-8`
in confirmatory/integration/SAC/non-UCR code.

## Phase-2 P01 headline (ll.54/551/567/619)
- +2.06, CI [0.98,3.48], 23 datasets/19 families, 21/23 positive:
  `stage_a_confirmatory_20261223/e6_stage_a_results.json:primaries.P01`
  (estimate 2.0636, family_ci95 [0.982,3.476], sign_counts.pos 21). PASS.
- Holm p=0.0004: `files/fed2rc-phase2-e6-final-20261227.md` table (final
  E6 Holm m=14). No machine-readable final-Holm JSON was found; the Stage-A
  JSON holds only `holm_provisional_within_stageA` + raw signflip_p 3.43e-05.
  Traceable to the frozen E6 report, not to a result.json field. GAP (minor).

## NOT traceable / gaps (do not invent)
1. Holm p=0.0004 (and Table tab:e6 P02-P14 Holm values): report-only, above.
2. Confirmatory `analyze_out.json`: invalid concatenated JSON (warning in
   verify); numbers duplicate confirmatory_result.json, which is canonical.
3. Trusted-pilot aggregates: no stored aggregate/analyze script; traceable
   only by recomputation from rows (done, exact) + PILOT_REPORT.md.
4. Pilot-1 "44 undetected, rel-diff exactly zero": report forensic claim,
   no per-case field in pilot_result.json.
5. SAC-integration 0.52 pp honest cost: derived from two arm means, no field.
6. Everything else above traces to a named result field. Count: 62 distinct
   quantitative claims checked (abstract/conclusion repeats excluded),
   57 direct-field, 3 recomputed/derived, 2 report-only (items 1,4).

## Addendum 2026-12-28 (remediation; history above unchanged)

- Pilot-1 forensic 44: now file-backed. `pilot1_undetected44.json`
  (script `remediate_holm_pilot44.py`, from per-task
  `pbss_pilot_20261228/out/tasks/*.json`): 468 material, 424 detected,
  44 undetected (labelflip_stats 22, class_targeted_stats 22;
  SyntheticControl 32, Plane 6, DistalPhalanxTW 4, ECG5000 2), every
  rel_diff exactly 0.0. Claim CONFIRMED as exact no-op.
- E6 Holm P01: now exact. Raw signflip p=3.4332275390625e-05
  (Stage-A JSON); rank 2 of 14 proved in `e6_holm_recomputed.json`
  (only P14 raw below P01, given reported Holm table); adjusted
  p=13*raw=0.000446319580078125, rounds to manuscript 0.0004. CONFIRMED.
  Raw p recovered locally for P01,P05,P06,P07,P08,P09,P10,P11,P13;
  P02,P03,P04,P12,P14 raw p remain unrecovered locally (Stage B/C rows
  lab-only), traceable only to the E6 final report / tex tab:e6.
  P13 consistency: 11*0.013671875=0.15039 rounds to reported 0.15.
- New traceability count (same 62-claim scope as above): 58 direct
  result-field (pilot-44 moved from report-only), 3 recomputed/derived,
  1 partially resolved (Holm: P01 exact, P02-P04/P12/P14 report-only).
  Ed25519-study claims (tex l.598) are outside this count and not yet
  in manifest/traceability; see CLAIM_AUDIT_20261228.md.
- Manuscript changed after manifest hashing (Ed25519 paragraph etc.):
  line refs above are stale by ~2 lines in places (conclusion 619->621,
  boundary 598->600, theory 643->645) and verify_package.py now reports
  the manuscript hash mismatch (see PACKAGE_REPORT addendum).

## Addendum 2026-12-28 (claim-audit extension; history above unchanged)

- Ed25519 study now in manifest (`ed25519_multisource_sac`,
  `ed25519_multisource_sac_20261228/{PREREGISTRATION,REPORT}.md`,
  `experiment.py`, `analyze.py`, `result.json`, hashed; `out/` 55 task
  files referenced). Manuscript claims (tex l.598): 55/55 tasks
  (`tasks_done`), 54 splits (`splits`), 29.03/3,000 CPU-s (`cpu_total`,
  `cap`), honest 540/540 (`honest_acceptance`), compromised 108/108
  (`compromised_source_acceptance`), omission material 90/90 with
  18/108 no-op accepts (`attacks.batch_omission`), iris zero material
  poison cells (REPORT.md; no iris entry in material by-dataset
  breakdown), audit replay 756/756 per arm
  (`gates.5_audit_replay_100pct.panel`, string fields), server forgery
  Ed25519 fails / HMAC verifies (`gates.9_synthetic_exactness`
  booleans), pooled +0.58 [0.29,0.87]
  (`pooled_material_attack_sac_minus_integrated`). 13 numeric headline
  checks added; total 99. `verify_package.py` needed no code change:
  it iterates manifest studies/headline_checks generically.
- Claim-audit edits applied to manuscript (backup
  `fed2rc_paper_phase2_final_before_claimaudit_20261228.tex/.pdf`):
  Gram tranche-1 incomplete disclosure (514/1,155, cap-stop
  39,120.94/40,000, G1 -3.97 vs deployed -0.99, paired -3.12
  [-4.15,-2.10], weight 1.000; source
  `gram_tranche1_interim_gate_report_chatgpt6.md`), magnitudes in
  abstract/discussion/conclusion, fresh-dataset qualifiers,
  leaf/submission attribution, Ed25519/HMAC signing history,
  comparators, Ed25519 context, stale future work/contribution,
  Panel D labels, sign convention, frozen registry, theory A3 /
  encoding / completeness scope, untraceable PSD claims softened to
  design tolerance. FedCom citation exists in `references.bib`
  (`zhao2021fedcom`) and was kept. No new numbers beyond
  audit-verified values. Manuscript hash in manifest updated to the
  post-edit tex; PDF recompiled 21 pages, no errors/overfull.
- Remaining report-only items: E6 Holm raw p for P02-P04/P12/P14
  (P01 exact, above). Confirmatory `analyze_out.json` invalid-JSON
  warning remains (canonical result file parses). THEOREM_MAP.md
  predates Ed25519 study (theory statements unchanged by it).
