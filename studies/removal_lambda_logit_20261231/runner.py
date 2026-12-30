#!/usr/bin/env python3
"""Imputation removal-solve test. Preregistered in PREREGISTRATION.md.
Usage: runner.py <shard> <nsh>
Arms: clean, hard_removal, lambda_only, tau025, tau05, lambda_tau025, lambda_tau05.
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
SEEDS = [220, 221, 222]
REGIMES = [('iid', None, 0), ('noniid', 0.5, 1), ('severe', 0.1, 2)]
N = 10
ARMS = ['clean','hard_removal','lambda_only','tau025','tau05','lambda_tau025','lambda_tau05']

def predict(cl, w, Zt, C, bias=None, lam=1.0):
    A, B = R.agg(cl, np.asarray(w, float), C_expected=C)
    A = (A + A.T) / 2
    W = np.linalg.solve(A + lam*np.eye(A.shape[0]), B)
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
    return overall, float(np.dot(class_w, per))

def synthetic_clients(base, mal, C, alpha_mode):
    """Return (synthetic client list, alphas, max feasibility violation)."""
    H = [i for i in range(N) if i not in mal]
    counts_H = np.stack([base[i][3] for i in H]).astype(float)
    B_H = sum(base[i][1] for i in H)
    n_H_c = counts_H.sum(0); n_H = n_H_c.sum()
    mu_global = B_H.sum(1) / n_H
    mu = np.stack([B_H[:, c] / n_H_c[c] if n_H_c[c] > 0 else mu_global
                   for c in range(C)], axis=1)  # K x C
    M = sum(base[i][0] for i in H) / n_H
    p = n_H_c / n_H
    Sigma = M - (mu * p[None, :]) @ mu.T
    Sigma = (Sigma + Sigma.T) / 2
    evals, evecs = np.linalg.eigh(Sigma)
    Sigma = (evecs * np.clip(evals, 0, None)[None, :]) @ evecs.T
    Sigma = (Sigma + Sigma.T) / 2
    out, alphas, viol = [], [], 0.0
    for r in mal:
        n_rc = base[r][3].astype(float); n_r = n_rc.sum()
        B_imp = mu * n_rc[None, :]
        proto = (mu * n_rc[None, :]) @ mu.T
        s = B_imp.sum(1); d_proto = np.diag(proto).copy()
        if alpha_mode == 'full':
            sd = np.diag(Sigma)
            mask = sd > 1e-15
            alpha = 1.0
            if mask.any():
                alpha = float(np.min((s[mask] - d_proto[mask]) /
                                     (n_r * sd[mask])))
            alpha = float(np.clip(alpha, 0.0, 1.0))
        else:
            alpha = 0.0
        A_imp = alpha * n_r * Sigma + proto
        A_imp = (A_imp + A_imp.T) / 2
        d = np.diag(A_imp)
        viol = max(viol, float(np.max(d - s)),
                   float(np.max(s ** 2 - n_r * d)) / max(n_r, 1.0),
                   float(-np.linalg.eigvalsh(A_imp).min()),
                   float(np.max(B_imp - n_rc[None, :])),
                   float(-B_imp.min()))
        alphas.append(alpha)
        out.append([A_imp, B_imp, int(n_r), n_rc.copy()])
    return out, alphas, viol

def prior_bias(base, mal, C):
    counts = np.stack([base[i][3] for i in range(N)]).astype(float)
    T = counts.sum(0)
    w = np.array([0.0 if i in mal else 1.0 for i in range(N)])
    E = (w[:, None] * counts).sum(0)
    with np.errstate(divide='ignore', invalid='ignore'):
        bias = np.where(E > 0,
                        np.log(np.where(E > 0, T / np.maximum(E, 1e-12), 1.0)),
                        np.log(np.maximum(T, 1.0)))
    finite = bias[np.isfinite(bias)]
    if (E <= 0).any() and len(finite):
        bias = np.minimum(bias, finite.max())
    return bias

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
                atk = [[c[0].copy(), c[1].copy(), c[2], c[3].copy()] for c in base]
                for i in mal:
                    yy = (y[idx[i]] + 1) % C
                    atk[i][1] = Z[idx[i]].T @ np.eye(C)[yy]
                mal_counts = np.stack([base[i][3] for i in mal]).sum(0).astype(float)
                class_w = mal_counts / mal_counts.sum()
                w_hard = np.array([0.0 if i in mal else 1.0 for i in range(N)])
                counts = np.stack([base[i][3] for i in range(N)]).astype(float)
                T = counts.sum(0); E = (w_hard[:,None]*counts).sum(0)
                lam = float(E.sum()/T.sum())
                with np.errstate(divide='ignore', invalid='ignore'):
                    lr = np.where(E>0, np.log((T/T.sum())/np.maximum(E/E.sum(),1e-12)), np.nan)
                finite = lr[np.isfinite(lr)]
                if len(finite):
                    lr = np.where(np.isfinite(lr), lr, finite.max())
                else:
                    lr = np.zeros(C)
                for cond, cl in [('attack', atk), ('honest', base)]:
                    specs = {
                        'clean': (base, np.ones(N), None, 1.0),
                        'hard_removal': (cl, w_hard, None, 1.0),
                        'lambda_only': (cl, w_hard, None, lam),
                        'tau025': (cl, w_hard, 0.25*lr, 1.0),
                        'tau05': (cl, w_hard, 0.5*lr, 1.0),
                        'lambda_tau025': (cl, w_hard, 0.25*lr, lam),
                        'lambda_tau05': (cl, w_hard, 0.5*lr, lam),
                    }
                    accs = {}; arm_fail = {}
                    for name in ARMS:
                        cc, w, b, lm = specs[name]
                        try:
                            pred = predict(cc, w, Zt, C, b, lm)
                            ov, rem = metrics(pred, yt, class_w)
                            accs[name] = dict(overall=ov, removed=rem)
                        except Exception as e:
                            accs[name] = None; arm_fail[name] = repr(e)
                    rows.append(dict(ds=d, panel=panel, seed=seed, regime=regime,
                                     cond=cond, C=C, mal=mal, acc=accs,
                                     arm_failures=arm_fail, lam=lam, log_ratio=[float(x) for x in lr],
                                     class_w=[float(x) for x in class_w]))
                    print(d, seed, regime, cond,
                          {k: (round(v['removed'] * 100, 2) if v else None)
                           for k, v in accs.items()},
                          'lam', round(lam,3),
                          'cpu', round(time.process_time() - cpu0), flush=True)
        json.dump(dict(rows=rows, failures=failures,
                       cpu_s=time.process_time() - cpu0,
                       wall_s=time.time() - t0, shard=shard),
                  open(os.path.join(HERE, f'result_shard{shard}.json'), 'w'))
    print('DONE shard', shard, 'rows', len(rows), 'failures', len(failures),
          'cpu', round(time.process_time() - cpu0, 1), flush=True)

if __name__ == '__main__':
    main()
