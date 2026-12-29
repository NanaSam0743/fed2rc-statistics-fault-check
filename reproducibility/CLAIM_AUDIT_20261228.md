# Fed2RC manuscript claim audit (2026-12-28)

Manuscript: `files/fed2rc-paper/fed2rc_paper_phase2_final.tex` (773 lines),
read-only audit; no tex edits applied. Every quantitative claim checked
against result files/reports in the goal workspace (code-package results,
Stage-A E6 JSON, E6 final report, Gram tranche report, PBSS/SAC/non-UCR/
Ed25519 study result JSONs and code). Repeated claims grouped in one row.

**Totals: 93 grouped claim rows — 59 OK, 31 MISMATCH, 3 UNTRACEABLE.**
No quantitative value in the tex was found numerically wrong. All
mismatches are scope, attribution, comparator, freshness, prominence, or
staleness. The one major omission is the Gram tranche-1 incomplete study.

## Part A — statistical defence + Phase-2/E6 (43 rows: 32 OK, 9 MISMATCH, 2 UNTRACEABLE)

| Tex line(s) | Claim | Verdict | Source / discrepancy |
|---|---|---|---|
| 54,293,364,383,515-526,619 | Base 66.90 vs oracle 67.30; joint 72.84->74.00 oracle 74.46 0/2,250; LOCO 88.34->90.22 oracle 91.05; P01 +2.06 Holm 0.0004 | OK | fed2rc_per_dataset.csv recomputed; analyze9_joint.json; loco-stage3 report; e6 final md; Holm now exact in e6_holm_recomputed.json |
| 54,619 | Honest loss 0.12-0.30 / at most 0.30; 15/8 further untouched | MISMATCH | Base-only confirmatory-21; full-system severe cost P13 +2.67/P06 +11.73 (l.568), LOCO severe 5.72 absent; 15-of-29, 8-of-14 selection omitted in abstract |
| 65,73,77-80 | K=924; 24 dev/21 conf/15 joint/14 LOCO/N=20/50/100/14 UEA | OK | metadata9_untouched.json + panel reports |
| 102-106,133,141-185,202 | lambda=1; 8,192 pairs; z thresholds; PSD -1e-6tr; joint rho/sigma; 20% budget | OK | method/algorithm/appendix consistent; run6.py seed; joint_tolerances_locked.json |
| 133,167 | No correct client PSD-flagged; every reference correct-majority | UNTRACEABLE | No primary result field records these; only audit files quote tex |
| 209 | Reproduction 89.30 vs upstream 89.23, 12 UCR | OK | fed2rc-results-20261216.md (report-only trace) |
| 213-219,230-235 | Dataset bands/panels; simulated partitions stated | OK | metadata/selection CSV/joint/LOCO/mv/scope reports |
| 217 | Joint median client 13; excl. +1.09; grouped +0.89 | OK | analyze9_joint.json sensitivity 1.0948/0.8947 |
| 240 | N=10, 5 seeds, 20% faulty, beta, min client, bootstrap | OK | protocol consistent with result designs |
| 245-253 | Five attacks + diagnostics + Gram/adaptive candidates; shift simulated | OK | CSV conditions + reports |
| 259-261 | Krum/DnC/baselines design, true faulty count disclosed | OK | design spec |
| 264,272-284 | Main table 13 methods x conditions | OK | every cell recomputed from CSV to 0.01 |
| 293-299 | Exact 57.45; gaps; inflated 62.01; detection 68.3%; A-check +7.32 [5.10,9.62] 5.5->99.3% | OK | CSV + aside-test report |
| 301 | Ten Wilcoxon Holm, not preregistered; p<=0.0045; oracle p=0.11 12/21 ties; 15-group descriptive | OK | stats7.json (0.004450, 0.1097, ties 12) |
| 305-309 | Honest loss/false-reject/downweight; countx5; inflated+flip | OK | CSV + aside/revision reports |
| 313-315,320,333-338 | Fault-ratio table 10-40% | OK | 24 cells recomputed exactly; base-only scope stated |
| 345-347 | Strong-shift exact 45.82; shifted minority 96.7% rejected, 67.21 vs 67.30 | OK | CSV + revision report; limitation plain |
| 351-355,517 | Adaptive copy/amplify, 64.41, detection 11.0%, severe 57.78 vs 66.20 | OK | aside report + CSV/stats7 |
| 362-368,373,520-522 | Joint 0/2,250; +1.16 [0.44,2.04]; joint-aware 67.71 no gain/flags; attribution | OK | analyze9_joint.json + joint report |
| 381-383,390,525-526 | LOCO strict-8 +1.88 [0.80,3.00]; LOCO-aware +0.35; honest cost 0.01/0.15 | OK | loco-stage3 report (strict-8 report-traced) |
| 396-398,401,409-414,529 | Larger N flags/costs/accuracies; Krum/DnC ahead IID N=50/100 | OK | scope_analysis.json; seen-data scope stated |
| 424-428,433,441-448 | Multivariate 14 UEA, 0/1,300, costs, flip 66.38->71.08, Krum ahead IID | OK | mv_analysis.json + mv report; denominators disclosed |
| 462-464 | Upload bytes; O(K^3) cost | OK | revision report arithmetic |
| 469-473,476,485-495 | Sensitivity lambda/K grids; removal costs | OK | bruno-experiments tables A-C; seen-data labelled |
| 515-526 | Staged panels A-C | OK | base/joint/LOCO sources; non-comparability stated |
| 530 | Panel D multivariate values | MISMATCH | Main values non-IID (14 ds) unlabelled vs IID parentheticals (12 ds) |
| 505,613 | Severe-LOCO weak "(see Future Work)" | MISMATCH | Future Work has no numbers; severe cost 5.72/gain -6.04 nowhere in tex; stale pointer |
| 543,550-563 | E6 table P01-P14 estimates/DS/Fam/CI/Holm/exploratory | OK | matches e6 final md exactly; Stage-A JSON for P01/P05-P11/P13 |
| 568 | P01/P05/cyclic/honest costs/P13/P06 Pig 96.7% leave-Pig-out +0.77; no severe claim | OK | e6 final md; stage-A JSON; Pig share recomputed |
| 568 | Honest-cost sign -0.01/+0.18 | MISMATCH | Sign convention (exact-full) never defined in tex |
| 570 | Gram P02 195/210, -1.01, -1.07 conditional, MedicalImages -4.50, weight 1.0; P03/P04; E4 1,110, 63.12 vs 63.17 | OK | e2a audit; e6 final md; lab-resume E4 audit. Gram weakness prominent here |
| 54,570,607-613,619-621 | Gram tranche-1 expansion study | MISMATCH (major omission) | Absent entirely: no 514/1,155 incomplete cap-stop (39,120.94/40,000, +15,000 refused, 641 not run), G1 -3.97 vs deployed -0.99, paired -3.12 [-4.15,-2.10], weight 1.000. E6 md required honest incomplete disclosure. L.570 E4 neutral result risks implying aware-attacker neutrality |
| 572 | Stage C 525/525; P12 -2.60 Holm 0.005; floor mostly worse, no claim; P14 +57.5 Holm <0.0001 | OK | e6 final md; registry P12 estimand; floor numbers in reports. Weaknesses prominent |
| 605-609 | Discussion | MISMATCH | No Phase-2 negative numbers; l.609 content-free. Prominence failure vs ll.568-572 |
| 613 | Future work | MISMATCH | Omits Gram-tranche completion/redesign, floor failure, severe-LOCO numbers |
| 619-621 | Conclusion statistical numbers | OK | match body/sources; abstract-body-conclusion consistent |
| 621 | Conclusion scope exclusions | MISMATCH | No magnitudes (Gram/severe/shifted/floor/tranche); abstract likewise |
| 640 | Tolerances appendix arithmetic | OK | 854 entries, 0.108% verified |
| 640 | Worst correct PSD -2.44e-7 of trace | UNTRACEABLE | Only audit files quoting tex; ratio arithmetic correct |
| 757-765 | Dataset lists | OK | CSV/analyze9/stage-3/mv sources |
| 54,106,213,253,343-347 | Simulated partitions/shift | OK | never real deployment |
| 301,539,543 | Registration wording | MISMATCH | Wilcoxon exemplary; Phase-2 only "registered", frozen-registry-before-Stage-B/C not stated |
| 355,368,383,428,568-572 | Severe/shifted/aware weaknesses in body | OK | prominent, numeric; no smart/severe claim anywhere |

## Part B — PBSS provenance (50 rows: 27 OK, 22 MISMATCH, 1 UNTRACEABLE)

| Tex line | Claim | Verdict | Source / discrepancy |
|---|---|---|---|
| 54 | Confirmatory 948/948, 0/960 | OK | confirmatory_result.json pooled fields |
| 54 | Integration zero influence, exact audit reproducibility | OK | integration_result.json |
| 54 | Combined 1,348/1,348, +1.55 salvage | MISMATCH | Numbers exact; comparator (vs PBSS-integrated) and server-held HMAC omitted |
| 54 | Non-UCR 12, simulated, adaptation, boundaries | OK | nonucr result.json; stated in abstract |
| 80 | Contribution list | MISMATCH | Omits combined/non-UCR/Ed25519 studies |
| 578 | Leaf binding attribution | MISMATCH | Provenance leaf has no nonce (provenance.py:11-16); SAC/non-UCR/Ed fuller binding uncredited; trusted pilot leaf early form |
| 578 | Submission carries ids/nonce/version/root | MISMATCH | True only provenance synthetic; integration submission (A,B,n,counts), server-held records |
| 578 | Tol 1e-8, audit access, not privacy, consistency!=authenticity | OK | TOL=1e-8 in code |
| 580 | FedCom contrast | UNTRACEABLE | No FedCom source in supplied dirs; citation unverified |
| 582 | Pilot1 FAIL 424/468<99%, 40/49, 44 rel=0, not rewritten | OK | pilot_result.json + PILOT_REPORT + pilot1_undetected44.json; FAIL prominent |
| 582 | Pilot1 "fresh datasets" | MISMATCH | Paper-panel datasets; seeds fresh only |
| 582 | Pilot2 500/500 conformance labelled, 0/480, 480/480, +0.58, shifted 0 vs 100 | OK | pilot2 result.json; circularity labelled |
| 582 | Pilot2 "six further fresh" | MISMATCH | Fresh vs pilot1 only; 4 development datasets |
| 584 | Provenance 100 panels, 1,000/1,000, 7x200/200, swap via root, not guarantee | OK | provenance_result.json |
| 586 | Confirmatory 97/97, 96/96, 2,956/3,500, 948/948, 0/960, +0.49/+1.06/+1.54, shifted | OK | confirmatory_result.json |
| 586 | Confirmatory "fresh datasets" | MISMATCH | New vs PBSS pilots only |
| 586 | Schema limitation leaf/submission/recomputation | OK | confirmatory.py:30-61; prominent |
| 586 | PBSS+C0 shift cost | OK | pbss_c0_rej_rate=1.0 |
| 588 | Integration design/counts/contrasts 0.00/-0.009 CI | OK | integration_result.json |
| 588 | Integration "eight further fresh" | MISMATCH | Joint/confirmatory/development overlap |
| 588 | Zero influence, replay 576/576, injection 7/7, shifted 0/16->16/16, precommit 128/128 | OK | integration_result.json; costs prominent |
| 590 | Theory summary scoped | OK | appendix + THEORY.md |
| 592 | Trusted v1 FAIL 4.15 vs 0.43, v2 279/279 0.000 vs 0.971 | MISMATCH | Numbers exact (recomputed rows) but damage scoped to label-flip family only in report; tex unscoped. FAIL prominent |
| 592 | Compromised accepted, audit access, single source, no rotation, MiniRocket-style | OK | PILOT_REPORT; Ed25519 never named here |
| 592 | Trusted "six fresh" | MISMATCH | New vs PBSS cells only |
| 594 | Combined design/counts/gates, freshness qualified | OK | sac result.json (model wording) |
| 594 | 1,320/1,320, 0/1,280, 1,348/1,348, 2,160, 1,792/arm, ~0.5% overhead | OK | sac result.json fields |
| 594 | +1.55 CI, +1.73 CI, honest level, zero honest cost | OK | contrasts fields |
| 594 | Compromised 256/256, shifted, 0.52 cost, HMAC single source no rotation | OK | result.json + experiment.py HMAC; prominent |
| 596 | Non-UCR design/domains/simulated/distinct stratum | OK | preregistration + result.json |
| 596 | 3,372/228 noop, 0/3,000, 2,756, 5,392, 4,200/arm, +0.75 CI, +0.79, gates | OK | nonucr result.json |
| 596 | C0* four [0,1] components, unmodified 3,000/3,000 | MISMATCH | Three feasibility codes + joint bound flag; K_expected/all-pairs further declared changes |
| 596 | Shifted 36/60, costs, vehicle/segment, compromised 600/600 | MISMATCH | Numbers exact; vehicle/segment are net contrasts not salvage itself; HMAC unstated |
| 598 | Ed25519 design/gates/540/540/756/756/server forgery vs HMAC | OK | ed25519 result.json |
| 598 | Ed25519 context | MISMATCH | Omits reused non-UCR panel, C0*, no shifted regime, omission noop 18/108, iris zero material cells |
| 598 | "Replaced symmetric key with Ed25519" | MISMATCH | Trusted pilots already Ed25519; HMAC was SAC-integration/non-UCR only |
| 598 | Compromised 108/108, registry assumed, no network/Sybil simulated | OK | result.json + REPORT; prominent |
| 598 | Reproducibility package sentence | MISMATCH | Package lacks Ed25519 study, manuscript hash stale, "two claims report-only" stale (pilot44 now file-backed; Holm non-PBSS), "accompanies" overstates local package |
| 600 | Precommit 200/200 + dataset studies, boundaries | OK | provenance/confirmatory fields |
| 600 | Integrated adds no accuracy | MISMATCH | True l.588 only; stale after +1.55/+0.75 combined gains |
| 600,613 | Future multi-source/rotation/revocation simulation | MISMATCH | Done at l.598; remaining is deployment/network/Sybil |
| 621 | Conclusion PBSS | MISMATCH | Comparator omitted; omits non-UCR/Ed25519 + both failures |
| 645 | tau*a1 ~2e-3, no W-accurate claim | OK | verify_bound_output.txt 1.47-1.92e-3 |
| 645 | Substitution theorem binding attribution | MISMATCH | Same l.578 error |
| 649-663 | Assumptions A1,A2,A4-A6 | MISMATCH | A3 hash resistance dropped, needed ll.723-726; provenance encoding not injective |
| 665-696 | Soundness + bound | OK | algebra + bound outputs PASS |
| 698-706 | Completeness non-negativity | MISMATCH | Requires features>=0; false standardised non-UCR/Ed |
| 709-751 | Impossibilities/corollary | OK | scoped; root-only needs A3 |
| - | TRACEABILITY.md currency | MISMATCH | Stale line refs, no Ed25519, 62-claim count predates ll.596-598; THEOREM_MAP pre-Ed25519 |

## Required edits (reported, NOT applied)

1. Restore Gram tranche-1 incomplete disclosure (514/1,155, cap-stop,
   G1 -3.97 vs -0.99, paired -3.12 CI, weight 1.000) in Phase-2 body +
   clause in abstract/discussion/conclusion; distinguish from E4 result.
2. Abstract/conclusion/discussion magnitudes: severe P06/P13, shifted
   P14, Gram weight-1.0, floor failure; qualify honest-loss scope and
   panel selection; name pilot1/trusted-v1 failures or scope conclusion.
3. Qualify every PBSS "fresh datasets" as fresh vs prior PBSS panels.
4. Fix leaf-binding/submission attribution (ll.578,586,645); credit
   integration/SAC/non-UCR/Ed fuller binding; provenance leaf no nonce.
5. Signing history: name Ed25519 l.592, HMAC l.596, scope l.598.
6. Comparators: +1.55 vs PBSS-integrated (ll.54,621); trusted damage
   label-flip-scoped (l.592); vehicle/segment net contrasts (l.596).
7. Ed25519 context: reused panel, C0*, no shifted regime, noop accepts.
8. Stale future work ll.600,613 + contribution l.80 + l.600 accuracy scope;
   severe-LOCO pointer ll.505,613; Panel D labels l.530; sign convention
   l.568; frozen-registry wording ll.539,543.
9. Reproducibility sentence l.598: extend package to Ed25519 + current
   manuscript or scope sentence; correct report-only claim count.
10. Theory: restore A3 or drop root-only claim; encoding injectivity;
    completeness scope to non-negative features.
11. Traceability: primary sources or soften ll.133,167,640; FedCom cite.
