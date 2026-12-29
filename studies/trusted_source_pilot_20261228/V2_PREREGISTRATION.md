# SAC pilot v2 preregistration (2026-12-28, after v1 FAIL, before v2 run)

## v1 verdict (preserved, pilot_result.json)
48/48 splits, total 454.86 CPU-s (+ prior smokes 69.58+23.47+10.18
and crashed attempt ~55 = ~613/1,600 cap).
- Forged detection PASS 301/301 material (a 43/43, b 96/96, d 96/96,
  f omission 66/66); replay+duplicate PASS 288/288 (c1/c2/g 96 each);
  honest false rejection PASS 0/384, shifted 0/12.
- Damage gate FAIL: SAC damage under forged label-flip 4.147pp vs
  PBSS-alone 0.433pp. Diagnosis: detection worked, but rejecting
  2/10 clients discards their honest signed data; the rare->majority
  poison itself is weak on these cells (material only 43/96), so
  exclusion costs more accuracy than the poison. Detection is not
  damage reduction. This is reported, not hidden.
- Compromised source (e): accepted 43/43 material, damage 0.433pp
  (= PBSS-alone poison damage). Boundary as designed.
- Fallback screen (TV>0.5) flags honest 164/384, shifted 7/12,
  poisoned 24/96: useless as gate, confirms diagnostic-only choice.

## v2 principled fix: registered manifest + verified fallback
Source registers the signed manifest with the server at collection
time (client is courier/compute, not provenance authority). Server
stores expected (source_id, nonce, root, n, counts) per assignment
before statistics are submitted. Verification unchanged. On
verification failure of submitted stats, instead of weight 0 the
server substitutes auditor-recomputed Stats(registered signed
records) with weight 1 (salvage), when audit access to the registered
batch exists; otherwise weight 0. Rationale: PBSS already assumes
auditor record access; SAC registration makes the signed batch, not
the client's submission, the object of record, so a forging client
can neither poison nor DoS-exclude its own honest signed data.
Cost stated plainly: client compute becomes redundant where salvage
is available (tier-2 trust/compute tradeoff); without audit access
salvage is impossible and v1 exclusion damage applies.
Detection metric unchanged: forged submission rejected (then
salvaged), counted exactly as v1. Compromised source unchanged:
validly signed poison is registered and accepted (boundary).

## Frozen v2 cells/gates (fresh seeds, second 1,600 CPU-s cap)
Same 6 datasets, distributions, attacks (a-g), materiality, feature
map deviation as v1. Seeds 72, 73 (fresh). 48 splits.
Gates identical: forged (a+b+d+f material) detection >=99% with
per-family denominators; replay+duplicate (c1+c2+g) =100%; honest
false rejection <=1%, shifted reported; damage SAC-v2 < PBSS-alone
on same cells, exact pp; completeness 48/48; CPU <=1,600 incl smoke.
Salvage rate reported. (e) reported, not gated.
