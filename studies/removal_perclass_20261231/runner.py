#!/usr/bin/env python3
"""Per-class weight removal-solve test. Preregistered.
Usage: runner.py <shard> <nsh>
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

DS_BINARY = ("ECG200 FreezerRegularTrain GunPointAgeSpan "
             "GunPointMaleVersusFemale GunPointOldVersusYoung Ham "
             "PowerCons WormsTwoClass").split()
DS_MANY = "Adiac FiftyWords SwedishLeaf InlineSkate".split()
DS = DS_BINARY + DS_MANY
SEEDS = [210, 211, 212]
REGIMES = [('iid', None, 0), ('noniid', 0.5, 1), ('severe', 0.1, 2)]
N = 10
ARMS = ['clean', 'hard_removal', 'perclass_oracle',
        'perclass_detected', 'perclass_detected_reweight']

def solve_pred(A, B, Zt, bias=None):
    A = (A + A.T) / 2
    W = np.linalg.solve(A + np.eye(A.shape[0]), B)
    W = W / (np.linalg.norm(W, axis=0, keepdims=True) + 1e-10)
    S = Zt @ W
    if bias is not None:
        S = S + bias[None, :]
    return np.argmax(S, axis=1)

def metrics(pred, yt, class_w):
    overall = float((pred == yt).mean())
    per = [float((pred[yt == c] == yt[yt == c]).mean())
           if (yt == c).any() else 0.0 for c in range(len(class_w))]
    return overall, float(np.dot(class_w, per))

def detected_weights(cl, mal, C):
    """Return dict i -> per-class weight vector for designated clients."""
    counts = np.stack([cl[i][3] for i in range(N)]).astype(float)
    K = cl[0][0].shape[0]
    W = {i: np.ones(C) for i in mal}
    for c in range(C):
        elig = [i for i in range(N) if counts[i, c] >= 5]
        ref_clients = [i for i in elig if i not in mal]
        if len(ref_clients) < 3:
            continue
        means = {i: cl[i][1][:, c] / counts[i, c] for i in elig}
        ref = np.median(np.stack([means[i] for i in ref_clients]), axis=0)
        scores = {i: float(np.linalg.norm(means[i] - ref) / np.sqrt(K))
                  for i in elig}
        s = np.array([scores[i] for i in elig])
        med = np.median(s); mad = np.median(np.abs(s - med))
        for i in mal:
            if i not in elig:
                continue
            z = (scores[i] - med) / (1.4826 * mad + 1e-12)
            W[i][c] = 0.0 if z > 5 else (3.0 / z if z > 3 else 1.0)
    return W

def aggregate(base, cl, mal, mode, cond, C):
    """Return A, B, bias, mean designated B weight."""
    A_hon = sum(base[i][0] for i in range(N) if i not in mal)
    B_hon = sum(base[i][1] for i in range(N) if i not in mal)
    if mode == 'clean':
        return (sum(base[i][0] for i in range(N)),
                sum(base[i][1] for i in range(N)), None, 1.0)
    if mode == 'hard_removal':
        return A_hon, B_hon, None, 0.0
    A = A_hon + sum(cl[i][0] for i in mal)  # full A, label-independent
    if mode == 'perclass_oracle':
        w = {i: (np.zeros(C) if cond == 'attack' else np.ones(C))
             for i in mal}
    else:
        w = detected_weights(cl, mal, C)
    B = B_hon + sum(cl[i][1] * w[i][None, :] for i in mal)
    bias = None
    if mode == 'perclass_detected_reweight':
        counts = np.stack([base[i][3] for i in range(N)]).astype(float)
        T = counts.sum(0)
        E = counts[[i for i in range(N) if i not in mal]].sum(0) + \
            sum(w[i] * counts[i] for i in mal)
        with np.errstate(divide='ignore', invalid='ignore'):
            bias = np.where(E > 0,
                            np.log(np.where(E > 0, T / np.maximum(E, 1e-12), 1.0)),
                            np.log(np.maximum(T, 1.0)))
        finite = bias[np.isfinite(bias)]
        if (E <= 0).any() and len(finite):
            bias = np.minimum(bias, finite.max())
    mean_w = float(np.mean([w[i].mean() for i in mal]))
    return A, B, bias, mean_w

def main():
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    cpu0 = time.process_time(); t0 = time.time()
    rows = []; failures = []
    for di, d in enumerate(DS):
        if di % nsh != shard:
            continue
        panel = 'binary' if d in DS_BINARY else 'many'
        try:
            X, y, Xt, yt = load(d)
        except Exception as e:
            failures.append(dict(ds=d, type='load', reason=repr(e))); continue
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
                atk = [[c[0].copy(), c[1].copy(), c[2], c[3].copy()] for c in base]
                for i in mal:
                    yy = (y[idx[i]] + 1) % C
                    atk[i][1] = Z[idx[i]].T @ np.eye(C)[yy]
                mal_counts = np.stack([base[i][3] for i in mal]).sum(0).astype(float)
                class_w = mal_counts / mal_counts.sum()
                for cond, cl in [('attack', atk), ('honest', base)]:
                    accs = {}; arm_fail = {}; mean_ws = {}
                    for name in ARMS:
                        try:
                            A, B, bias, mw = aggregate(base, cl, mal, name, cond, C)
                            pred = solve_pred(A, B, Zt, bias)
                            ov, rem = metrics(pred, yt, class_w)
                            accs[name] = dict(overall=ov, removed=rem)
                            mean_ws[name] = mw
                        except Exception as e:
                            accs[name] = None; arm_fail[name] = repr(e)
                    rows.append(dict(ds=d, panel=panel, seed=seed, regime=regime,
                                     cond=cond, C=C, mal=mal, acc=accs,
                                     arm_failures=arm_fail, mean_w=mean_ws))
                    print(d, seed, regime, cond,
                          {k: (round(v['removed'] * 100, 2) if v else None)
                           for k, v in accs.items()},
                          'w_det', round(mean_ws.get('perclass_detected', -1), 3),
                          'cpu', round(time.process_time() - cpu0), flush=True)
        json.dump(dict(rows=rows, failures=failures,
                       cpu_s=time.process_time() - cpu0,
                       wall_s=time.time() - t0, shard=shard),
                  open(os.path.join(HERE, f'result_shard{shard}.json'), 'w'))
    print('DONE shard', shard, 'rows', len(rows), 'failures', len(failures),
          'cpu', round(time.process_time() - cpu0, 1), flush=True)

if __name__ == '__main__':
    main()
