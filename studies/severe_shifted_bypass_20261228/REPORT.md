# Severe/shifted verified-bypass pilot report (2026-12-29)
Saqib approved run. Design/gates frozen in PREREGISTRATION.md;
AMENDMENT_PANEL2.md preregistered before panel-2 execution.
Local VM 3 workers nice-10, thesis/Waqas untouched, nothing submitted/sent,
no manuscript claim added (ChatGPT gate consult required first).

## Panel 1 (as preregistered)
96 tasks, 24 attempted, 72 partition failures (small datasets;
severe 0/24 attempted), recorded not replaced. Gate 2 not estimable.
Shifted bypass weight=1 4/4 vs combined 0/4.

## Panel 2 (amendment, primary)
85/96 tasks cap-stopped (shifted seed125 + 3 severe seed125 unrun),
85 attempted, 0 partition failures. Total CPU ~3,902/4,000 incl smoke+panel1.

Gates: ALL PASS
1. Shifted bypass weight=1 16/16 (100%, gate >=95); combined 0/16.
2. Severe honest bypass 69.89% vs combined 67.69% (+2.20pp, gate >=+0.30);
   oracle 63.99% (excludes 2 honest clients), bypass >= oracle-0.50.
3. Post-commit attack pooled bypass 67.74% vs combined 66.63% (+1.10pp,
   gate >=-0.30).
4. Honest iid/beta0.5 bypass 70.83% vs combined 70.70% (+0.14pp, gate >=-0.30).
5. Honest accept 850/850; material tamper reject 404/404 (gate >=90%).
Shifted honest bypass 70.35% vs combined 69.23% (+1.12pp).
Severe diff positive 6/8 datasets, ~0 on Crop/SmallKitchenAppliances.
Boundary descriptive: pre-commit labelflip accepted as expected
(bypass 69.37% vs combined 68.77%); trusted-source tier remains separate
answer. No pre-commit protection claim.
