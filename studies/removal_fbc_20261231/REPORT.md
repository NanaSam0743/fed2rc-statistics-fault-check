# FBC removal-compensation test: report

Date: 2026-12-31. Preregistered (PREREGISTRATION.md), design in
DESIGN.md. 182/216 cells, 17 partition failures (severe),
205.9/4,000 CPU-s, local CPU. No manuscript edit, nothing
submitted/sent/pushed. Attack and honest conditions coincide
numerically because the same two clients are removed either
way; honest cost is therefore the same comparison.

## Accuracy, dataset-mean %, attack

| Regime | Metric | Clean | Hard | FBC | FBC no-bound | FBC no-scarcity | Cov imputation |
|---|---|---:|---:|---:|---:|---:|---:|
| IID | removed | 85.83 | 85.36 | 85.37 | 85.37 | 83.25 | 83.26 |
| beta=0.5 | removed | 85.77 | 84.32 | 84.32 | 84.32 | 82.83 | 82.81 |
| beta=0.1 | removed | 83.47 | 74.97 | 74.97 | 74.97 | 73.79 | 74.01 |
| beta=0.1 | overall | 83.04 | 80.89 | 80.89 | 80.89 | 76.21 | 76.38 |

## Gates (assistant-owned, preregistered): FAIL

- Severe removed FBC-hard = 0.00 (gate >= +1.5). Fail.
- Beta=0.5 removed FBC-hard = 0.00 (gate >= +0.5). Fail.
- Overall not worse than hard: pass (equal). Honest cost 0.00:
  pass. Both pass only because FBC barely changes the model.

## Diagnosis

Scarcity scaling gamma_c = m_c/(m_c+n_remain,c) averaged 0.20,
so synthetic mass was about 4% of enrolled data: too small to
move accuracy, which is why FBC equals hard removal to two
decimals and the bound ablation is identical (bound itself
worked: max diag violation 1.4e-14 vs 3.97 unbounded).
Removing scarcity scaling (full deficit mass) reproduced the
imputation failure: -1.18 severe removed, -4.68 severe
overall vs hard. So the design space is bracketed: full mass
hurts through geometry distortion, scarcity mass is inert.
There may be an intermediate gamma exponent, but searching it
on these cells would be tuning; it would need a fresh
preregistered panel and a principled exponent, and expected
gain between 0.00 and negative is not promising.

## Verdict

Not a paper-writable contribution as tested. The feasibility
congruence construction is sound (exact bound, PSD preserved)
but scarcity scaling as defined makes compensation inert, and
full mass repeats the known imputation failure. Removal loss
remains unsolved by this method; keep honest cost in paper,
second-round recovery as future work. Do not add to manuscript.
