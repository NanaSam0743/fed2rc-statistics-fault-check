#!/usr/bin/env python3
"""Verify indep.py subset-weight mirror against real R6.combined_w on
full + all leave-one-out subsets, honest and labelflip, non-panel seed
999, ECG200. Also time indep arm. Prints no accuracies."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import json, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.abspath(os.path.join(HERE, '..', '..', 'code'))
sys.path.insert(0, CODE); sys.path.insert(0, HERE); os.chdir(CODE)
import common
common.BASE = os.path.abspath(os.path.join(HERE, '..', '..', 'data'))  # UCR archive root; see data/download_ucr.py
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8
import run14_loco_stage23 as R14
from common import load
import indep as IND

tol = json.load(open(os.path.join(CODE, 'joint_tolerances_locked.json')))
X, y, Xt, yt = load('ECG200')
X = np.nan_to_num(X); Xt = np.nan_to_num(Xt); C = len(set(y)); seed = 999
idx = R4.partition(y, 10, None, np.random.default_rng(5000 + seed * 10), 5)
Z, Zt = R.features(X, Xt, idx, seed)
base = R.stats(Z, y, idx, C)
base_feas = [R5.feas_psd(c, C_expected=C) for c in base]
base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C) for c in base]

for kind in ('honest', 'labelflip'):
    mal = [] if kind == 'honest' else [1, 4]
    feas = list(base_feas)
    if kind == 'honest':
        cl = base
    else:
        r = np.random.default_rng(7000 + seed * 1000 + 200 + R4.KC[kind])
        cl, _ = R4.attack(base, mal, kind, Z, y, idx, C, r)
        for i in mal:
            feas[i] = R5.feas_psd(cl[i], C_expected=C)
    jst = list(base_joint)
    for i in mal:
        jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3], C_expected=C)
    dv = R14.defence_weights(cl, feas, jst, tol, base, C_expected=C)
    eligible = dv['eligible']
    hard_ok = [i in eligible for i in range(10)]
    sw = IND.SubsetWeights(cl, hard_ok, C)
    feas_j = dv['feas_j']
    worst = 0.0
    for drop in [None] + list(range(10)):
        S = [j for j in range(10) if j != drop]
        w_real, _, _, _ = R6.combined_w([cl[j] for j in S],
                                        [feas_j[j] for j in S], C_expected=C)
        w_mirror, _, _, _ = sw.weights(tuple(S))
        diff = max(abs(w_real[a] - w_mirror[j]) for a, j in enumerate(S))
        worst = max(worst, diff)
        print(kind, 'drop', drop, 'maxdiff', diff)
    print(kind, 'eligible', eligible, 'worst mirror diff', worst)
    t = time.process_time()
    iv = IND.indep_loco_weights(cl, base, eligible, hard_ok, C)
    print(kind, 'indep cpu', round(time.process_time() - t, 2),
          'models', iv['n_models'])
    print(kind, 'current wA', np.round(dv['wA'], 4).tolist())
    print(kind, 'indep   w ', np.round(iv['weights'], 4).tolist())
    print(kind, 'current z', {i: (round(v, 3) if v is not None else None)
                               for i, v in dv['zs'].items()})
    print(kind, 'indep   z', {i: (round(v, 3) if v is not None else None)
                               for i, v in iv['z'].items()})
    print(kind, 'indep caps', {i: round(v, 4) for i, v in iv['caps'].items()})
print('UNIT CHECK DONE')
