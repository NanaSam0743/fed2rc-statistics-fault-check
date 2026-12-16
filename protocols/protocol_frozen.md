# Fed2RC robustness — frozen protocol (before any test evaluation)
Frozen 2026-12-16 ~01:58 PKT, before modelling/test evaluation. Trust check (Saqib 01:53 PKT) included pre-test, not post-hoc.

Preconditions verified: Casella et al. DMKD 40(6):122, 27 Nov 2026, OA full text; official code github.com/CasellaJr/Fed2RC MIT, commit a305cec, inspected before running (MiniRocket, client biases averaged, A=XtX, B=XtY one-hot, exact sum, column-normalised W). UCR 2018 Zenodo 11198697 API licence cc-by-4.0, open, MD5 01330c39d2f2fbc18774ee4207520976 matched; no redistribution, cite Dau et al. 2019. 12 datasets >=1000 train, counts verified from archive (Crop 7200/16800 ... Wafer 1000/6164; MelbournePedestrian 1194/2439, 2 short test rows zero-padded, NaNs->0).

Setup: MiniFed2RC K=924, N=20 clients, seeds 0-4, IID stratified shuffle and non-IID Dirichlet beta=0.5 per class (redraw partition from same seed stream if any client <10 samples). Client MiniRocket biases averaged (upstream); threat scope = A/B statistics only, bias phase honest. Authenticated enrolled n_i and class counts assumed (stated threat model); server sees individual matrices (no secure aggregation). Ridge lambda=1.0 fixed for all main methods (top of paper grid 1e-3..1; deviation from federated lambda selection, same for every method). W column-normalised as upstream.

Reproduction: honest IID N=4, upstream federated leave-one-client-out lambda selection (100 log lambdas, accuracy-weighted), seeds 0-4, vs upstream results/DAMI/MiniFed2RC/IID/miniIID924.csv.

Attacks (malicious clients chosen by seed; primary 20%=4/20; secondary 10/30% for scale+labelflip):
1 scale: A,B x20. 2 gaussian: A,B iid normal(0, trace(A)/K). 3 labelflip: cyclic label +1 before B (all malicious same strategy). 4 permuted: feature order permuted in A/B (faulty misaligned kernels, internally consistent).

Methods: exact; clipping (per-sample joint Frobenius norm capped at client median); median (coordinate median of A_i/n_i,B_i/n_i x total n, symmetrised); multi-Krum-like (distance on [diag(A)/n, B/n flattened], score=sum distance to 13 nearest, keep 16); oracle honest-only; ours.
Ours: (a) feasibility reject with recorded reason: asymmetry, diag outside [0,n], B outside [0,n], Cauchy |A_jk|>sqrt(d_j d_k), B-consistency s=sum_c B_:c violating diag<=s and s^2<=n*diag (tol 1e-4 relative+1e-6). PPV features in [0,1] make these necessary. (b) class-conditional mean outlier: classes with count>=3 and >=5 clients, score=mean ||m_ic-median_c||/sqrt(K); robust z=(score-median)/(1.4826 MAD); z>5 reject, 3<z<=5 weight 3/z, else 1. Reasons recorded per client.

Trust check: honest-client false-flag/downweight rates IID vs non-IID for ours (by reason), clipping (clipped at all / factor<0.9), Krum (excluded); honest accuracy harm. Median has no per-client flag.

Gate (report): at 20% malicious, mean over 12 datasets x 5 seeds x 2 distributions x 4 attacks, ours beats best simple (clipping/median/Krum, best by same mean) by >=3 accuracy points AND loses <=1 point vs exact honest non-IID. Report accuracy/Macro-F1 per attack, detection, CIs (dataset-cluster bootstrap), runtime. No test tuning; thresholds above fixed now.
Implementation fix before any results inspected: partition redraw attempts 200->20000 (Wafer non-IID min-client rule); rule unchanged.
