# Fed2RC PBSS provenance-chain report (2026-12-28)

**Verdict: PASS all preregistered gates.** Standalone synthetic protocol
study, seeds 50/51, 100 panels, 3.4 CPU-s local (cap 100; ChatGPT cap
1,600). Thesis/Waqas untouched. Nothing submitted/sent; manuscript
unchanged in this run.

Ground truth is the applied post-commit mutation, independent of the
verifier's rel>TOL rule (fixes pilot-2 tautology weakness).

- Honest verification 1000/1000 (iid 340/340, label-skewed 340/340,
  shifted 320/320); false rejection 0.
- Detection 200/200 each: record substitution, label substitution,
  manifest substitution, preprocessing substitution, statistic-only,
  replay (different assignment/nonce), aggregate-preserving idx swap
  (A/B exactly unchanged, rejected via idx-bound Merkle root).
  Total 1400/1400.
- Boundary (not gated): pre-commit label poisoning accept 200/200.
  PBSS verifies consistency with committed records; it does not
  establish semantic authenticity or privacy-preserving verification
  (audit recompute needs committed records).

Paper-writable scope (ChatGPT(7) 04:38-04:40): protocol-conformance /
preliminary integrity-verification subsection with exact limitations;
no independent 100% attack-detection, Byzantine-robustness, or privacy
claim; v1 424/468 FAIL and pilot-2 conditional 500/500 remain as
recorded. Submission HOLD.
