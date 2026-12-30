#!/usr/bin/env python3
"""Non-IID removal solve test. Preregistered in PREREGISTRATION.md.
Usage: runner.py <shard> <nsh>
Arms: clean, hard_removal, downweight_floor, class_reweight, verified,
combined. Metrics: overall + removed-client class-weighted accuracy.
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
import run as R, run4 as R4
from common import load

DS = ("ECG200 FreezerRegularTrain GunPointAgeSpan GunPointMaleVersusFemale "
      "GunPointOldVersusYoung Ham PowerCons WormsTwoClass").split()
SEEDS = [190, 191, 192]
REGIMES = [('iid', None, 0), ('noniid', 0.5, 1), ('severe', 0.1, 2)]
N = 10
ARMS = ['clean', 'hard_removal', 'downweight_floor', 'class_reweight',
        'verified', 'combined']

def predict(cl, w, Zt, C, bias=None):
    A, B = R.agg(cl, np.asarray(w, float), C_expected=C)
    A = (A + A.T) / 2
    W = np.linalg.solve(A + np.eye(A.shape[0]), B)
    W = W / (np.linalg.norm(W, axis=0, keepdims=True) + 1e-10)
    S = Zt @ W
    if bias is not None:
        S = S + bias[None, :]
    return np.argmax(S, axis=1)

def metrics(pred, yt, class_w):
    overall = float((pred == yt).mean())
    per = []
    for c in range(len(class_w)):
        m = yt == c
        per.append(float((pred[m] == yt[m]).mean()) if m.any() else 0.0)
    removed = float(np.dot(class_w, per))
    return overall, removed

def class_bias(base, w, C):
    counts = np.stack([base[i][3] for i in range(N)]).astype(float)
    T = counts.sum(0)
    E = (np.asarray(w, float)[:, None] * counts).sum(0)
    capped = bool((E <= 0).any())
    with np.errstate(divide='ignore', invalid='ignore'):
        bias = np.where(E > 0, np.log(np.where(E > 0, T / np.maximum(E, 1e-12), 1.0)),
                        np.log(np.maximum(T, 1.0)))
    finite = bias[np.isfinite(bias)]
    if capped and len(finite):
        bias = np.minimum(bias, finite.max())
    return bias, capped

def main():
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    cpu0 = time.process_time(); t0 = time.time()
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
            for regime, beta, dc in REGIMES:
                try:
                    idx = R4.partition(y, N, beta,
                                       np.random.default_rng(5000 + seed * 10 + dc), 5)
                except RuntimeError as e:
                    failures.append(dict(ds=d, seed=seed, regime=regime,
                                         type='partition', reason=str(e)))
                    print('PARTITION-FAIL', d, seed, regime, flush=True); continue
                Z, Zt = R.features(X, Xt, idx, seed)
                base = R.stats(Z, y, idx, C)
                r = np.random.default_rng(6000 + seed * 100 + 30)
                mal = sorted(r.choice(N, 2, replace=False).tolist())
                # attack statistics: full label flip for malicious
                atk = [[c[0].copy(), c[1].copy(), c[2], c[3].copy()] for c in base]
                for i in mal:
                    yy = (y[idx[i]] + 1) % C
                    atk[i][1] = Z[idx[i]].T @ np.eye(C)[yy]
                mal_counts = np.stack([base[i][3] for i in mal]).sum(0).astype(float)
                class_w = mal_counts / mal_counts.sum()
                w_hard = np.array([0.0 if i in mal else 1.0 for i in range(N)])
                w_floor = np.array([0.25 if i in mal else 1.0 for i in range(N)])
                bias_hard, cap_hard = class_bias(base, w_hard, C)
                bias_floor, cap_floor = class_bias(base, w_floor, C)
                for cond, cl in [('attack', atk), ('honest', base)]:
                    specs = {
                        'clean': (base, np.ones(N), None),
                        'hard_removal': (cl, w_hard, None),
                        'downweight_floor': (cl, w_floor, None),
                        'class_reweight': (cl, w_hard, bias_hard),
                        'verified': (cl, w_hard.copy(), None),
                        'combined': (cl, w_floor, bias_floor),
                    }
                    accs = {}; arm_fail = {}
                    for name in ARMS:
                        cc, w, bias = specs[name]
                        try:
                            pred = predict(cc, w, Zt, C, bias)
                            ov, rem = metrics(pred, yt, class_w)
                            accs[name] = dict(overall=ov, removed=rem)
                        except Exception as e:
                            accs[name] = None; arm_fail[name] = repr(e)
                    rows.append(dict(ds=d, seed=seed, regime=regime, cond=cond,
                                     C=C, mal=mal, acc=accs,
                                     arm_failures=arm_fail,
                                     bias_capped=dict(hard=cap_hard, floor=cap_floor),
                                     class_w=[float(x) for x in class_w]))
                    print(d, seed, regime, cond,
                          {k: (round(v['removed'] * 100, 2) if v else None)
                           for k, v in accs.items()},
                          'cpu', round(time.process_time() - cpu0), flush=True)
        json.dump(dict(rows=rows, failures=failures,
                       cpu_s=time.process_time() - cpu0,
                       wall_s=time.time() - t0, shard=shard),
                  open(os.path.join(HERE, f'result_shard{shard}.json'), 'w'))
    print('DONE shard', shard, 'rows', len(rows), 'failures', len(failures),
          'cpu', round(time.process_time() - cpu0, 1), flush=True)

if __name__ == '__main__':
    main()
