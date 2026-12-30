#!/usr/bin/env python3
"""Rerun the 2 joint_smart cells lost when workers 2/3 were killed by a
service restart during construction (PowerCons/WormsTwoClass seed172
noniid). Same code path/RNGs as runner.py. Sequential, CPU measured."""
import os, sys, json, time
sys.argv = [sys.argv[0], '0', '1']
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import runner as RN
import run as R, run4 as R4, run5 as R5, run8_joint as R8
import run9_joint as R9, run14_loco_stage23 as R14
from common import load
import indep as IND

tol = json.load(open(os.path.join(RN.CODE, 'joint_tolerances_locked.json')))
rows = []
for d, seed, dist, beta, dc in [('PowerCons', 172, 'noniid', 0.5, 1),
                                ('WormsTwoClass', 172, 'noniid', 0.5, 1)]:
    cpu0 = time.process_time()
    X, y, Xt, yt = load(d)
    X = np.nan_to_num(X); Xt = np.nan_to_num(Xt); C = len(set(y))
    idx = R4.partition(y, RN.N, beta, np.random.default_rng(5000 + seed * 10 + dc), 5)
    Z, Zt = R.features(X, Xt, idx, seed)
    base = R.stats(Z, y, idx, C)
    base_feas = [R5.feas_psd(c, C_expected=C) for c in base]
    base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C) for c in base]
    r = np.random.default_rng(6000 + seed * 100 + 20 + 10)
    mal = sorted(r.choice(RN.N, 2, replace=False).tolist())
    tj = time.process_time()
    cl, feas, meta = R9.joint_smart(base, mal, Z, y, idx, C, base_feas,
                                    base_joint, tol, seed, dc)
    t_construct = time.process_time() - tj
    jst = list(base_joint)
    for i in mal:
        jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3], C_expected=C)
    tc = time.process_time()
    dv = R14.defence_weights(cl, feas, jst, tol, base, C_expected=C)
    t_current = time.process_time() - tc
    eligible = dv['eligible']
    hard_ok = [i in eligible for i in range(RN.N)]
    ti = time.process_time()
    iv = IND.indep_loco_weights(cl, base, eligible, hard_ok, C)
    t_indep = time.process_time() - ti
    Lcur = RN.current_L(cl, base, eligible, np.asarray(dv['w'], float), C)
    w_med, exc_med, z_med = IND.medonly_loco_weights(
        cl, base, eligible, np.asarray(dv['w'], float), Lcur, C)
    mirror_diff = float(np.max(np.abs(np.array(iv['mirror_full_w'])
                                      - np.asarray(dv['w'], float))))
    w_or = np.array([0.0 if i in mal else 1.0 for i in range(RN.N)])
    arms = dict(base_joint=np.asarray(dv['w'], float),
                current=np.asarray(dv['wA'], float),
                indep=np.asarray(iv['weights'], float),
                indep_med=np.asarray(w_med, float), oracle=w_or)
    accs = {}; arm_fail = {}
    for name, w in arms.items():
        try:
            accs[name] = RN.acc_of(cl, w, Zt, yt, C)
        except Exception as e:
            accs[name] = None; arm_fail[name] = repr(e)
    rows.append(dict(ds=d, seed=seed, dist=dist, cond='joint_smart', C=C,
                     mal=mal, chosen=meta.get('chosen'),
                     t_construct_cpu=t_construct, acc=accs,
                     arm_failures=arm_fail,
                     weights={k: [float(x) for x in v] for k, v in arms.items()},
                     eligible=[bool(i in eligible) for i in range(RN.N)],
                     hard=dv['hard'],
                     current_excess=[dv['prim'].get(i, (None, None))[1] for i in range(RN.N)],
                     current_z=[dv['zs'].get(i) for i in range(RN.N)],
                     current_act=[dv['act'].get(i) for i in range(RN.N)],
                     indep_excess=[iv['excess'].get(i) for i in range(RN.N)],
                     indep_z=[iv['z'].get(i) for i in range(RN.N)],
                     indep_act=[iv['act'].get(i) for i in range(RN.N)],
                     indep_caps=[iv['caps'].get(i) for i in range(RN.N)],
                     med_excess=[exc_med.get(i) for i in range(RN.N)],
                     med_z=[z_med.get(i) for i in range(RN.N)],
                     mirror_full_w_maxdiff=mirror_diff,
                     current_excess_recompute_maxdiff=None,
                     t_current_cpu=t_current, t_indep_cpu=t_indep,
                     n_indep_models=iv['n_models'],
                     cpu_s=time.process_time() - cpu0,
                     source='rerun_after_restart'))
    print(d, seed, dist, 'joint_smart',
          {k: (round(v * 100, 2) if v is not None else None) for k, v in accs.items()},
          'cpu', round(time.process_time() - cpu0, 1), flush=True)
json.dump(dict(rows=rows, failures=[],
               cpu_s=sum(r['cpu_s'] for r in rows)),
          open(os.path.join(HERE, 'result_rerun_missing.json'), 'w'))
print('DONE rerun cpu', round(sum(r['cpu_s'] for r in rows), 1))
