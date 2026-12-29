# Package report (2026-12-28)

Scope honoured: local only, no lab, thesis/Waqas untouched, nothing
submitted/sent/uploaded, manuscript not edited (its sha256 is in manifest
and verify_package.py confirms it unchanged), weak results retained.

## Gates
| Gate | Verdict | Evidence |
|---|---|---|
| Provenance complete (prereg+code+config+result+report+cap per study) | PASS with gaps | 9 studies in manifest.json, 55 study files + 16 shared deps hashed; gaps below |
| Traceability 100% | FAIL (near) | 62 distinct claims: 57 direct result-field, 3 recomputed/derived exact, 2 report-only (final Holm p values; pilot-1 forensic 44). See TRACEABILITY.md |
| verify_package.py | PASS | 71/71 files exist+hash, 86/86 headline checks, trusted recompute exact, 7/7 failure injection, exit 0; 1 JSON-parse warning (analyze_out.json) |
| Clean rerun | PASS | provenance study, clean temp dir, exact match except cpu_s 5.73 vs 3.40 (cap 100); rerun_log.md |
| Theorem map, schemas not conflated | PASS | THEOREM_MAP.md: A confirmatory leaf / B fuller binding / B' provenance / C1 Ed25519 / C2 HMAC separated |
| No missing/manual steps for a fresh reproducer | FAIL | manual steps below |

## Weaknesses / manual steps (honest)
1. PBSS/SAC/non-UCR code is NOT in `./` (that package
   is pre-PBSS only, no licence chosen); it lives in hidden study dirs with
   sibling-import + goal-layout path coupling. Only provenance/theory are
   standalone. A public release needs code consolidation + licence choice
   (Saqib decision; not done here).
2. Fresh machine needs: venv recreation (pins in requirements.txt; pandas/
   scikit-base present in venv but unpinned), UCR download (290 MB, script
   provided), OpenML network/cache for 8 non-UCR datasets (cache not packaged).
3. `ucr.zip` location differs between standalone code package (beside
   common.py) and study code (code/ via BASE override).
4. Lab package versions for pilot1/pilot2/confirmatory not recorded in
   reports; local venv versions recorded for later studies.
5. Trusted-source pilot has no analyze.py / stored aggregates (recompute
   now encoded in verify_package.py); its result.json cap field (1400)
   differs from preregistered cap (1600 incl. smoke) — explained in report,
   still a confusion risk.
6. Confirmatory analyze_out.json is invalid concatenated JSON.
7. Final E6 Holm values exist only in a markdown report, no JSON.
8. Clean rerun covered only the standalone synthetic panel; no UCR/non-UCR
   panel was clean-rerun (cost + layout coupling). Full-panel reproduction
   remains untested end-to-end from a fresh tree.
9. Per-task `out/` checkpoints referenced, not hashed individually; a
   corrupted checkpoint would not be caught by verify_package.py (aggregate
   result.json hashes would).

## Score note
No score change claimed by this package. Manuscript remains submission HOLD;
any top-tier-readiness estimate (named scale) is the parent/Saqib/ChatGPT
gate's call, not this package's.

## Addendum 2026-12-28 (remediation; gates above unchanged)

- E6 Holm: P01 adjusted p regenerated exactly 0.000446319580078125
  (13 x raw 3.4332275390625e-05, rank-2 proof; unit-tested Holm script
  `remediate_holm_pilot44.py`, artifact `e6_holm_recomputed.json`).
  Manuscript 0.0004 CONFIRMED. P02-P04/P12/P14 raw p unrecovered locally.
- Pilot-1 44: extracted to `pilot1_undetected44.json`; count 44 and
  rel_diff exactly 0.0 for all CONFIRMED from per-task files.
- Traceability now (62-claim scope): 58 direct, 3 recomputed/derived,
  1 partially resolved (Holm). See TRACEABILITY addendum.
- Claim audit: `CLAIM_AUDIT_20261228.md` — 93 grouped rows, 59 OK,
  31 MISMATCH, 3 UNTRACEABLE; no numeric value wrong; major omission =
  Gram tranche-1 incomplete 514/1,155 disclosure absent from tex.
  Required edits listed there, NOT applied (manuscript untouched here).
- verify_package.py rerun 2026-12-28: 86/86 headline checks pass,
  trusted recompute PASS, 7/7 failure injection, 1 JSON warning
  (analyze_out.json), but 1 hash FAIL: manuscript tex changed after
  manifest was hashed (Ed25519 study added to tex; that study is not
  in manifest.json). Exit 1. Package is therefore stale wrt current
  manuscript until manifest/traceability/theorem map are extended —
  reported, not hidden. No score change claimed; submission HOLD.

## Addendum 2026-12-28 (claim-audit extension; supersedes stale exit-1 note)

Claim-audit required edits 1-11 applied to manuscript (backup
`*_before_claimaudit_20261228.tex/.pdf`); no claim strengthened, weak
results prominent, simulated provenance not deployment. Ed25519
study added to manifest + TRACEABILITY addendum; manuscript hash
updated; verify_package.py unchanged (generic) and exits 0
(76 files, 99/99 headline checks, 1 known JSON warning). PDF
recompiled x2: 21 pages, no errors, no overfull/undefined.
Submission HOLD; nothing submitted/sent. Remaining gaps: E6 Holm
raw p P02-P04/P12/P14 report-only; THEOREM_MAP pre-Ed25519;
analyze_out.json warning; clean rerun still one synthetic family.
