# Floor v6 core-validated floor-level preregistration (2026-12-29, before execution)

Task from Saqib: solve floor. Old flat floor (eligible max(w,0.25))
best in fresh panels, worse in Stage C joint_smart (72.61 vs hard
73.75). v2 evidence-scaled, v3 rarity, v4 evidence-gate, v5 bounded
influence all failed fresh gates. No tuning on old cells.

## Design v6 (frozen)
Core-validated floor-level selection. Candidate weights:
hard (w), and eligible floor f in {0.25, 0.50, 0.75}:
w_f[i] = max(w[i], f) if i eligible else 0.
For each candidate solve ridge W_f from submitted statistics.
Score W_f on trusted core clients (w_i >= 0.75) using only their
sufficient statistics, per-sample ridge loss
L(W) = mean_{i in core} (tr(W^T A_i W) - 2 tr(W^T B_i)) / n_i.
Pick candidate with lowest L (ties: earlier in hard,0.25,0.50,0.75).
If fewer than 3 core clients, fall back to old floor 0.25.
Rationale: flat 0.25 is arbitrary; rescue strength should be chosen
per federation by high-confidence clients' own statistics, raising
the floor when floored clients help core loss and dropping it when
a floored attacker hurts core loss. No test data used in selection.

## Cells (fresh)
8 UCR datasets not in floor v2/v3/v4/v5 panels:
Adiac, EthanolLevel, FiftyWords, InlineSkate, MedicalImages,
SwedishLeaf, Symbols, UWaveGestureLibraryY.
Seeds 150-152, iid/noniid beta0.5/severe beta0.1/shifted, N=10,
2 malicious. 96 tasks. Conditions: honest, moment_mimicry_stats
(joint-smart proxy), labelflip_stats, class_targeted_stats.
Cap 4,000 CPU-s incl smoke, local VM 3 workers nice-10,
thesis/Waqas untouched. Partition failures recorded, not replaced.
Smoke cell ECG5000 seed99 (non-panel).

## Gates (same strictness as v3/v4/v5, not loosened)
1. v6 pooled attack >= old floor + 0.30pp
2. v6 pooled attack >= hard + 0.30pp
3. v6 honest >= hard honest - 0.50pp
4. v6 honest >= old honest - 0.50pp
All four must pass. No manuscript claim until verified pass.
Weak result stays visible either way.
