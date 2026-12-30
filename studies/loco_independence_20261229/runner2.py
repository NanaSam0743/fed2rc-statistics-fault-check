#!/usr/bin/env python3
"""LOCO independence ablation. Preregistered in PREREGISTRATION.md.
Usage: runner.py <shard> <nsh>   (datasets split by index)
Arms per cell, identical splits/statistics/attack:
  base_joint   pre-LOCO weights (run14 defence_weights w)
  current      current LOCO (defence_weights wA)
  indep        fully independent LOCO (indep.py)
  indep_med    diagnostic: current weights/models, E+median/MAD exclude i
  oracle       malicious weight 0 (attack cells; =exact on honest)
"""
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
import run9_joint as R9, run14_loco_stage23 as R14
import validate as VAL
from common import load
from sklearn.metrics import accuracy_score
from scipy.linalg import cho_factor, cho_solve
import indep as IND

DS = ("ECG200 FreezerRegularTrain GunPointAgeSpan GunPointMaleVersusFemale "
      "GunPointOldVersusYoung Ham PowerCons WormsTwoClass").split()
SEEDS = [170, 171, 172]
DISTS = [('iid', None, 0), ('noniid', 0.5, 1)]
CONDS = ['honest', 'labelflip', 'joint_smart']
# secondary severe honest-only mode, run only if CPU ledger allows
# (preregistered conditional; reported separately, never pooled)
if len(sys.argv) > 3 and sys.argv[3] == 'severe':
    DISTS = [('severe', 0.1, 2)]
    CONDS = ['honest']
N = 10

def acc_of(cl, w, Zt, yt, C):
    A, B = R.agg(cl, np.asarray(w, float), C_expected=C)
    return float(accuracy_score(yt, R4.solve_pred(A, B, Zt, C_expected=C)))

def current_L(cl, base, eligible, weights, C):
    """L vectors under current W_{-i}; mirrors loco_scores_fast."""
    L = {}
    A_stack = np.stack([np.asarray(cl[j][0], float) for j in eligible])
    B_stack = np.stack([np.asarray(cl[j][1], float) for j in eligible])
    for a, i in enumerate(eligible):
        wvec = np.array([float(weights[j]) for j in eligible])
        wvec[a] = 0.0
        A = np.tensordot(wvec, A_stack, axes=1)
        B = np.tensordot(wvec, B_stack, axes=1)
        A = (A + A.T) / 2 + np.eye(A.shape[0])
        try:
            W = cho_solve(cho_factor(A), B)
        except Exception:
            W = np.linalg.lstsq(A, B, rcond=None)[0]
        cnt = np.asarray(base[i][3], float)
        L[i] = IND._losses(cl, i, W, cnt)
    return L

def main():
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    cpu0 = time.process_time(); t0 = time.time()
    tol = json.load(open(os.path.join(CODE, 'joint_tolerances_locked.json')))
    rows = []; failures = []; cpu_offset = 0.0
    _ckpt = os.path.join(HERE, f'result_primary_shard{shard}.json')
    done_ds = set()
    if os.path.exists(_ckpt):
        _prev = json.load(open(_ckpt))
        rows = _prev['rows']; failures = _prev['failures']
        cpu_offset = _prev['cpu_s']
        done_ds = set(r['ds'] for r in rows)
        print('resume, done datasets', sorted(done_ds),
              'cpu_offset', round(cpu_offset), flush=True)
    for di, d in enumerate(DS):
        if di % nsh != shard or d in done_ds:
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
                for kind in CONDS:
                    if kind == 'joint_smart' and seed == 172:
                        # preregistered budget guard: projection over cap
                        failures.append(dict(ds=d, seed=seed, dist=dist,
                                             type='budget_dropped_joint'))
                        print('BUDGET-DROP joint', d, seed, dist, flush=True)
                        continue
                    mal = []
                    meta = {}
                    if kind != 'honest':
                        r = np.random.default_rng(6000 + seed * 100 + 20 + 10)
                        mal = sorted(r.choice(N, 2, replace=False).tolist())
                    feas = list(base_feas)
                    if kind == 'honest':
                        cl = base
                    elif kind == 'labelflip':
                        r = np.random.default_rng(7000 + seed * 1000 + 20 * 10
                                                  + R4.KC[kind])
                        cl, meta = R4.attack(base, mal, kind, Z, y, idx, C, r)
                        for i in mal:
                            feas[i] = R5.feas_psd(cl[i], C_expected=C)
                    elif kind == 'joint_smart':
                        tj = time.process_time()
                        cl, feas, meta = R9.joint_smart(
                            base, mal, Z, y, idx, C, base_feas, base_joint,
                            tol, seed, dc)
                        meta = dict(chosen=meta.get('chosen'),
                                    t_construct_cpu=time.process_time() - tj)
                    jst = list(base_joint)
                    for i in mal:
                        jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3],
                                                C_expected=C)
                    tc = time.process_time()
                    dv = R14.defence_weights(cl, feas, jst, tol, base,
                                             C_expected=C)
                    t_current = time.process_time() - tc
                    eligible = dv['eligible']
                    hard_ok = [i in eligible for i in range(N)]
                    ti = time.process_time()
                    iv = IND.indep_loco_weights(cl, base, eligible, hard_ok, C)
                    t_indep = time.process_time() - ti
                    # diagnostic medonly arm from current L vectors
                    Lcur = current_L(cl, base, eligible,
                                     np.asarray(dv['w'], float), C)
                    w_med, exc_med, z_med = IND.medonly_loco_weights(
                        cl, base, eligible, np.asarray(dv['w'], float), Lcur, C)
                    # verification: mirror full weights vs defence w;
                    # current excess recomputed from Lcur vs dv prim
                    mirror_diff = float(np.max(np.abs(
                        np.array(iv['mirror_full_w']) - np.asarray(dv['w'], float))))
                    exc_diff = None
                    diffs = []
                    for i in eligible:
                        cnt = np.asarray(base[i][3], float)
                        E = np.full(C, np.nan)
                        for cc in range(C):
                            num = den = 0.0
                            for j in eligible:
                                cj = np.asarray(base[j][3], float)
                                if cj[cc] > 0:
                                    num += Lcur[j][cc]; den += cj[cc]
                            if den > 0:
                                E[cc] = num / den
                        pos = cnt > 0
                        exc = float((Lcur[i][pos] - cnt[pos] * E[pos]).sum()
                                    / cnt.sum())
                        if i in dv['prim'] and np.isfinite(exc) \
                                and np.isfinite(dv['prim'][i][1]):
                            diffs.append(abs(exc - dv['prim'][i][1]))
                    if diffs:
                        exc_diff = float(max(diffs))
                    w_or = np.array([0.0 if i in mal else 1.0 for i in range(N)])
                    arms = dict(base_joint=np.asarray(dv['w'], float),
                                current=np.asarray(dv['wA'], float),
                                indep=np.asarray(iv['weights'], float),
                                indep_med=np.asarray(w_med, float),
                                oracle=w_or)
                    accs = {}; arm_fail = {}
                    for name, w in arms.items():
                        try:
                            accs[name] = acc_of(cl, w, Zt, yt, C)
                        except Exception as e:
                            accs[name] = None; arm_fail[name] = repr(e)
                    rows.append(dict(
                        ds=d, seed=seed, dist=dist, cond=kind, C=C, mal=mal,
                        chosen=meta.get('chosen'),
                        t_construct_cpu=meta.get('t_construct_cpu'),
                        acc=accs, arm_failures=arm_fail,
                        weights={k: [float(x) for x in v]
                                 for k, v in arms.items()},
                        eligible=[bool(i in eligible) for i in range(N)],
                        hard=dv['hard'],
                        current_excess=[dv['prim'].get(i, (None, None))[1]
                                        for i in range(N)],
                        current_z=[dv['zs'].get(i) for i in range(N)],
                        current_act=[dv['act'].get(i) for i in range(N)],
                        indep_excess=[iv['excess'].get(i) for i in range(N)],
                        indep_z=[iv['z'].get(i) for i in range(N)],
                        indep_act=[iv['act'].get(i) for i in range(N)],
                        indep_caps=[iv['caps'].get(i) for i in range(N)],
                        med_excess=[exc_med.get(i) for i in range(N)],
                        med_z=[z_med.get(i) for i in range(N)],
                        mirror_full_w_maxdiff=mirror_diff,
                        current_excess_recompute_maxdiff=exc_diff,
                        t_current_cpu=t_current, t_indep_cpu=t_indep,
                        n_indep_models=iv['n_models']))
                    print(d, seed, dist, kind,
                          {k: (round(v * 100, 2) if v is not None else None)
                           for k, v in accs.items()},
                          'cpu', round(time.process_time() - cpu0), flush=True)
        json.dump(dict(rows=rows, failures=failures,
                       cpu_s=cpu_offset + time.process_time() - cpu0,
                       wall_s=time.time() - t0, shard=shard),
                  open(os.path.join(HERE, f'result_{sys.argv[3] if len(sys.argv)>3 else "primary"}_shard{shard}.json'), 'w'))
    print('DONE shard', shard, 'rows', len(rows), 'failures', len(failures),
          'cpu', round(cpu_offset + time.process_time() - cpu0, 1), flush=True)

if __name__ == '__main__':
    main()
