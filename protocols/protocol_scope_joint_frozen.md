# Fed2RC joint scope test — frozen protocol (2026-12-17, before outcomes)
Frozen 2026-12-17 before outcomes were seen.
Same scale splits as run7 scale_pass: 12 large datasets (common.DS, seen/
development), seeds 0-2, N=20/50 all, N=100 Crop/ElectricDevices/FordA/FordB;
IID + non-IID (beta .5 N=20, 2.0 N=50/100, same minima/RNGs); conditions
honest, labelflip, A_rank1, scale at 20% faulty (same RNGs/attacks).
Method/thresholds/tolerances frozen: run5 feas+PSD, run8 joint locked
tolerances, run6 combined_w. Methods: exact, combined, combined_joint,
krum, dnc, oracle (Krum/DnC true faulty count as before; no dnc_full at
N=100 for RAM, stated). Accuracy/F1, honest cost and joint flags, dataset
unit. No tuning/cherry-picking. Multivariate work is covered by its own frozen protocol
(protocol_multivariate_frozen.md), with no method change.
Checkpoints per dataset.
