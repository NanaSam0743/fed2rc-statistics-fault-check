#!/usr/bin/env python3
"""Coordinated colluder test. Preregistered in PREREGISTRATION.md.
Usage: runner.py <shard> <nsh>  (datasets split by index)
Arms: exact, statistical (base+joint+LOCO wA), krum, remedy (PBSS verified).
"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import json, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'files',
                                    'fed2rc-code-package', 'code'))
sys.path.insert(0, CODE); sys.path.insert(0, HERE); os.chdir(CODE)
import common
common.BASE = os.path.abspath(os.path.join(HERE, '..', '..', 'fed2rc'))
import run as R, run4 as R4, run5 as R5, run8_joint as R8
import run14_loco_stage23 as R14
from common import load
from sklearn.metrics import accuracy_score

DS = ("ECG200 FreezerRegularTrain GunPointAgeSpan GunPointMaleVersusFemale "
      "GunPointOldVersusYoung Ham PowerCons WormsTwoClass").split()
SEEDS = [180, 181, 182]
DISTS = [('iid', None, 0), ('noniid', 0.5, 1)]
FRACS = [0.2, 0.3, 0.4]
N = 10

def acc_of(cl, w, Zt, yt, C):
    A, B = R.agg(cl, np.asarray(w, float), C_expected=C)
    return float(accuracy_score(yt, R4.solve_pred(A, B, Zt, C_expected=C)))

def krum_w(cl, m):
    if m == 0:
        return np.ones(len(cl))
    V = R4.vec_summary(cl)
    D = np.linalg.norm(V[:, None] - V[None], axis=2)
    np.fill_diagonal(D, np.inf)
    nn = max(1, N - m - 2)
    keep = np.argsort(np.sort(D, axis=1)[:, :nn].sum(1))[:N - m]
    w = np.zeros(N); w[keep] = 1
    return w

def colluder_clients(base, mal, Z, y, idx, C, seed, dc, frac):
    """Shared pooled flipped source, nested identical draws, exact counts."""
    cl = [[c[0].copy(), c[1].copy(), c[2], c[3].copy()] for c in base]
    pool_idx = np.concatenate([idx[i] for i in mal])
    pool_y = y[pool_idx]
    rng = np.random.default_rng(91000 + seed * 100 + int(frac * 100) + dc)
    fallback_classes = []
    draws = {}  # class -> shared sequence of row indices into Z
    for c in range(C):
        src = pool_idx[pool_y == (c - 1) % C]
        if len(src) == 0:
            src = pool_idx; fallback_classes.append(c)
        need = int(max(base[i][3][c] for i in mal))
        draws[c] = rng.choice(src, size=need, replace=True) if need else \
            np.array([], dtype=int)
    for i in mal:
        rows = []; labels = []
        for c in range(C):
            k = int(base[i][3][c])
            if k:
                rows.append(draws[c][:k]); labels += [c] * k
        rows = np.concatenate(rows) if rows else np.array([], dtype=int)
        labels = np.array(labels, dtype=int)
        Zi = Z[rows]
        cl[i][0] = Zi.T @ Zi
        cl[i][1] = Zi.T @ np.eye(C)[labels]
        # cl[i][2], cl[i][3] stay enrolled n and counts
    return cl, fallback_classes

def ref_shift(cl, base, C):
    """Median class-profile distance, attack cell vs honest base."""
    dists = []
    for c in range(C):
        def med(cc):
            profs = [cc[j][1][:, c] / cc[j][3][c] for j in range(N)
                     if cc[j][3][c] > 0]
            return np.median(np.stack(profs), axis=0) if profs else None
        ma, mh = med(cl), med(base)
        if ma is None or mh is None:
            continue
        den = np.linalg.norm(mh)
        dists.append(float(np.linalg.norm(ma - mh) / den) if den > 0
                     else float(np.linalg.norm(ma - mh)))
    return float(np.mean(dists)) if dists else None

def main():
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    cpu0 = time.process_time(); t0 = time.time()
    tol = json.load(open(os.path.join(CODE, 'joint_tolerances_locked.json')))
    rows = []; failures = []
    for di, d in enumerate(DS):
        if di % nsh != shard:
            continue
        try:
            X, y, Xt, yt = load(d)
        except Exception as e:
            failures.append(dict(ds=d, type='load', reason=repr(e)))
            print('LOAD-FAIL', d, e, flush=True); continue
        X = np.nan_to_num(X); Xt = np.nan_to_num(Xt); C = len(set(y))
        print('loaded', d, len(y), len(yt), 'C', C, flush=True)
        for seed in SEEDS:
            for dist, beta, dc in DISTS:
                try:
                    idx = R4.partition(y, N, beta,
                                       np.random.default_rng(5000 + seed * 10 + dc), 5)
                except RuntimeError as e:
                    failures.append(dict(ds=d, seed=seed, dist=dist,
                                         type='partition', reason=str(e)))
                    print('PARTITION-FAIL', d, seed, dist, flush=True); continue
                Z, Zt = R.features(X, Xt, idx, seed)
                base = R.stats(Z, y, idx, C)
                base_feas = [R5.feas_psd(c, C_expected=C) for c in base]
                base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C)
                              for c in base]
                for frac in [0.0] + FRACS:
                    mal = []
                    if frac:
                        r = np.random.default_rng(6000 + seed * 100
                                                  + int(frac * 100) + 10)
                        mal = sorted(r.choice(N, round(frac * N),
                                              replace=False).tolist())
                    if frac:
                        cl, fb = colluder_clients(base, mal, Z, y, idx, C,
                                                  seed, dc, frac)
                    else:
                        cl, fb = base, []
                    feas = list(base_feas); jst = list(base_joint)
                    for i in mal:
                        feas[i] = R5.feas_psd(cl[i], C_expected=C)
                        jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3],
                                                C_expected=C)
                    dv = R14.defence_weights(cl, feas, jst, tol, base,
                                             C_expected=C)
                    w_stat = np.asarray(dv['wA'], float)
                    w_rem = np.array([0.0 if i in mal else 1.0
                                      for i in range(N)])
                    arms = dict(exact=np.ones(N), statistical=w_stat,
                                krum=krum_w(cl, len(mal)), remedy=w_rem)
                    accs = {}; arm_fail = {}
                    for name, w in arms.items():
                        try:
                            accs[name] = acc_of(cl, w, Zt, yt, C)
                        except Exception as e:
                            accs[name] = None; arm_fail[name] = repr(e)
                    hon = [i for i in range(N) if i not in mal]
                    rows.append(dict(
                        ds=d, seed=seed, dist=dist, frac=frac, C=C, mal=mal,
                        fallback_classes=fb, acc=accs, arm_failures=arm_fail,
                        weights={k: [float(x) for x in v]
                                 for k, v in arms.items()},
                        hard=dv['hard'],
                        eligible=[bool(i in dv['eligible'])
                                  for i in range(N)],
                        ref_shift=ref_shift(cl, base, C) if frac else 0.0,
                        colluder_mean_w=float(w_stat[mal].mean()) if mal else None,
                        honest_mean_w=float(w_stat[hon].mean())))
                    print(d, seed, dist, frac,
                          {k: (round(v * 100, 2) if v is not None else None)
                           for k, v in accs.items()},
                          'mal_w', (round(float(w_stat[mal].mean()), 3)
                                    if mal else None),
                          'cpu', round(time.process_time() - cpu0), flush=True)
        json.dump(dict(rows=rows, failures=failures,
                       cpu_s=time.process_time() - cpu0,
                       wall_s=time.time() - t0, shard=shard),
                  open(os.path.join(HERE, f'result_shard{shard}.json'), 'w'))
    print('DONE shard', shard, 'rows', len(rows), 'failures', len(failures),
          'cpu', round(time.process_time() - cpu0, 1), flush=True)

if __name__ == '__main__':
    main()
