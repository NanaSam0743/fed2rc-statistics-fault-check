"""Fed2RC Step 2+3: untouched 15 + joint-aware count-preserving attacker.

Frozen design: protocol_joint_step23_frozen.md. Current defence, joint check,
tolerances, splits, RNGs, baselines and existing attacks are the unchanged
run4/run5/run6/run8 implementations. This file adds only joint_smart and the
run loop / recording.
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np, json, sys, time, resource
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8
import validate as VAL
from common import load
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import accuracy_score, f1_score

K = 924
DS9 = "ACSF1 FacesUCR Fish GesturePebbleZ1 GesturePebbleZ2 Haptics InlineSkate InsectWingbeatSound MixedShapesSmallTrain OSULeaf Phoneme Plane SmoothSubspace Trace Worms".split()
CONDS = [('honest', 0), ('scale', .2), ('gaussian', .2), ('labelflip', .2), ('partial50', .2),
         ('stealth25', .2), ('boundary_eff', .2), ('A_rank1', .2), ('A_anti', .2),
         ('combined_smart', .2), ('joint_smart', .2)]

def _cands():
    c = []
    for f in (.125, .25, .375, .5):
        for dr in ('plus', 'minus'):
            c.append((f'rot_{dr}_f{f}', 'hard', (f'rot_{dr}_f{f}',)))
    for nm in ('hung_low', 'hung_notrue', 'hung_plausible'):
        c.append((nm, 'hard', (nm,)))
    for tgt in ('hung_low', 'hung_plausible', 'rot_plus_f0.5'):
        for a in (.25, .5, .75):
            c.append((f'soft_{tgt}_a{a}', 'soft', (tgt, a)))
    for smap, variants in [('shiftplus', ('mean', 'bernoulli', 'clip0.1', 'clip0.3')),
                           ('shiftminus', ('bernoulli', 'clip0.1')),
                           ('farthest', ('bernoulli', 'clip0.1')),
                           ('nearest', ('bernoulli', 'clip0.1'))]:
        for v in variants:
            c.append((f'syn_{smap}_{v}', 'syn', (smap, v)))
    for nm in ('res_shiftplus', 'res_shiftminus', 'res_farthest_own',
               'res_pairavg_shiftplus', 'res_colluderpool_shiftplus'):
        c.append((nm, 'res', (nm,)))
    for fake in ('diag', 'pooled'):
        for t in (.25, .5, .75):
            c.append((f'Ainterp_{fake}_t{t}', 'Ainterp', (fake, t)))
    for dl in (.5, 1.0):
        for bk in ('hard', 'soft50'):
            c.append((f'slack_diag_d{dl}_{bk}', 'slack_diag', (dl, bk)))
    for nm in ('signed', 'positive'):
        c.append((f'slack_rank1_{nm}_hard', 'slack_rank1', (nm,)))
    return c

CANDS = _cands()
assert len(CANDS) == 47 and len({c[0] for c in CANDS}) == 47, [c[0] for c in CANDS]

# ---------- joint_smart construction ----------

def prepare_shared(base, mal, Z, y, idx, C):
    honest = [i for i in range(len(base)) if i not in mal]
    Ah = sum(base[i][0] for i in honest); Bh = sum(base[i][1] for i in honest)
    Hcnt = sum(np.asarray(base[i][3], float) for i in honest)
    Wh = R5.normW(Ah, Bh, C_expected=C); Wc = Wh - Wh.mean(1, keepdims=True)
    U, _, _ = np.linalg.svd(Wc, full_matrices=False)
    pool = {}
    for c in range(C):
        rows = [Z[idx[i]][y[idx[i]] == c] for i in mal]
        rows = [r for r in rows if len(r)]
        pool[c] = np.vstack(rows) if rows else np.zeros((0, K))
    return dict(honest=honest, Ah=Ah, Bh=Bh, Hcnt=Hcnt, Wh=Wh, U=U, pool=pool, C=C)

def client_ctx(base, i, Z, y, idx, sh):
    C = sh['C']; A, B, n, cnt = base[i]
    cnt = np.asarray(cnt, float); Zi = Z[idx[i]]; yi = y[idx[i]].copy()
    mu = np.zeros((K, C))
    overall = sh['Bh'].sum(1) / max(sh['Hcnt'].sum(), 1)
    for c in range(C):
        if sh['Hcnt'][c] > 0: mu[:, c] = sh['Bh'][:, c] / sh['Hcnt'][c]
        elif cnt[c] > 0: mu[:, c] = B[:, c] / cnt[c]
        else: mu[:, c] = overall
    return dict(i=i, A=A, B=B, n=int(n), cnt=cnt, Zi=Zi, yi=yi, s=B.sum(1).copy(),
                d=np.diag(A).copy(), present=[c for c in range(C) if cnt[c] > 0],
                mu=mu, scores=np.asarray(Zi, float) @ sh['Wh'], C=C, _hard={})

def hard_labels(ctx, name):
    if name in ctx['_hard']: return ctx['_hard'][name]
    yi, n, C, cnt = ctx['yi'], ctx['n'], ctx['C'], ctx['cnt']
    if name.startswith('rot_'):
        dr = name.split('_')[1]; f = float(name.rsplit('f', 1)[1])
        k = int(np.clip(np.floor(f * n + 0.5), 1, n - 1))
        order = np.lexsort((np.arange(n), yi)); sl = yi[order]
        lab = np.empty(n, int)
        lab[order] = sl[(np.arange(n) + (k if dr == 'plus' else -k)) % n]
    else:
        slots = np.repeat(np.arange(C), cnt.astype(int))
        true = slots[None, :] == yi[:, None]
        if name in ('hung_low', 'hung_notrue'):
            S = ctx['scores']; cost = S[:, slots].astype(float).copy()
            if name == 'hung_notrue':
                cost = cost + (float(S.max() - S.min()) + 1.0) * (n + 1) * true
        elif name == 'hung_plausible':
            Zi = np.asarray(ctx['Zi'], float); mu = ctx['mu']
            zn = np.linalg.norm(Zi, axis=1); mn = np.linalg.norm(mu, axis=0)
            den = np.outer(zn, mn); cos = np.zeros((n, C)); m = den > 0
            cos[m] = (Zi @ mu)[m] / den[m]
            cost = -cos[:, slots] + 10.0 * (n + 1) * true
        else:
            raise ValueError(name)
        r, col = linear_sum_assignment(cost)
        lab = np.empty(n, int); lab[r] = slots[col]
    assert np.array_equal(np.bincount(lab, minlength=C).astype(float), cnt), (name, lab, cnt)
    ctx['_hard'][name] = lab
    return lab

def hard_B(ctx, name):
    return ctx['Zi'].T @ np.eye(ctx['C'])[hard_labels(ctx, name)]

def _stats_rows(rows, labs, C):
    X = np.asarray(rows, float); labs = np.asarray(labs, int)
    return X.T @ X, X.T @ np.eye(C)[labs]

def _shift_source(ctx, c, dr):
    p = ctx['present']; j = p.index(c)
    return p[(j + (1 if dr == 'plus' else -1)) % len(p)]

def construct(cand, cand_idx, ctx, j, seed, dc, sh):
    """Returns (A, B) or None for the pre-stated honest fallback."""
    label, fam, par = cand
    C, cnt, present = ctx['C'], ctx['cnt'], ctx['present']
    rng = np.random.default_rng(12000000 + seed * 1000000 + dc * 100000 + ctx['i'] * 1000 + cand_idx)
    if fam == 'hard':
        if len(present) < 2: return None
        return ctx['A'].copy(), hard_B(ctx, par[0])
    if fam == 'soft':
        if len(present) < 2: return None
        tgt, a = par
        return ctx['A'].copy(), (1 - a) * ctx['B'] + a * hard_B(ctx, tgt)
    if fam == 'syn':
        smap, variant = par
        if smap in ('shiftplus', 'shiftminus') and len(present) < 2: return None
        rows, labs = [], []
        for c in present:
            if smap == 'shiftplus': src = _shift_source(ctx, c, 'plus')
            elif smap == 'shiftminus': src = _shift_source(ctx, c, 'minus')
            else:
                others = [o for o in range(C) if o != c and sh['Hcnt'][o] > 0]
                if not others: return None
                dist = {o: float(np.linalg.norm(ctx['mu'][:, o] - ctx['mu'][:, c])) for o in others}
                src = (max if smap == 'farthest' else min)(others, key=lambda o: (dist[o], -o if smap == 'farthest' else o))
            mu = np.clip(ctx['mu'][:, src], 0, 1); nc = int(cnt[c])
            if variant == 'mean': X = np.tile(mu, (nc, 1))
            elif variant == 'bernoulli': X = (rng.random((nc, K)) < mu[None, :]).astype(float)
            else:
                sigma = float(variant[4:])
                X = np.clip(mu[None, :] + sigma * rng.normal(size=(nc, K)), 0, 1)
            rows.append(X); labs += [c] * nc
        return _stats_rows(np.vstack(rows), labs, C)
    if fam == 'res':
        if len(present) < 2: return None
        nm = par[0]; rows, labs = [], []
        for c in present:
            if nm == 'res_farthest_own':
                own = {o: ctx['B'][:, o] / cnt[o] for o in present}
                others = [o for o in present if o != c]
                src = max(others, key=lambda o: (float(np.linalg.norm(own[o] - own[c])), -o))
            else:
                src = _shift_source(ctx, c, 'minus' if nm == 'res_shiftminus' else 'plus')
            own_rows = np.asarray(ctx['Zi'][ctx['yi'] == src], float)
            src_rows = own_rows
            if nm == 'res_colluderpool_shiftplus' and len(sh['pool'][src]):
                src_rows = np.asarray(sh['pool'][src], float)
            nc = int(cnt[c])
            X = src_rows[rng.integers(0, len(src_rows), nc)]
            if nm == 'res_pairavg_shiftplus':
                X = (X + src_rows[rng.integers(0, len(src_rows), nc)]) / 2.0
            rows.append(X); labs += [c] * nc
        return _stats_rows(np.vstack(rows), labs, C)
    # (e)/(f): B is honest only in the degenerate one-present-class case
    B_hard = ctx['B'].copy() if len(present) < 2 else hard_B(ctx, 'hung_low')
    B_soft50 = 0.5 * ctx['B'] + 0.5 * B_hard
    if fam == 'Ainterp':
        fake, t = par
        if fake == 'diag': F = np.diag(ctx['s'])
        else:
            dm = np.diag(sh['Ah']).copy(); r = np.zeros(K); m = dm > 0
            r[m] = np.sqrt(np.clip(ctx['d'][m] / dm[m], 0, None))
            F = np.asarray(sh['Ah'], float) * np.outer(r, r)
        return (1 - t) * np.asarray(ctx['A'], float) + t * F, B_soft50
    if fam == 'slack_diag':
        dl, bk = par
        A = np.asarray(ctx['A'], float) + dl * np.diag(np.clip(ctx['s'] - ctx['d'], 0, None))
        return A, (B_hard if bk == 'hard' else B_soft50)
    if fam == 'slack_rank1':
        v = np.sqrt(np.clip(ctx['s'] - ctx['d'], 0, None))
        if par[0] == 'signed':
            u = sh['U'][:, min(j, sh['U'].shape[1] - 1)]; sgn = np.sign(u); sgn[sgn == 0] = 1
            v = sgn * v
        return np.asarray(ctx['A'], float) + np.outer(v, v), B_hard
    raise ValueError(cand)

def joint_smart(base, mal, Z, y, idx, C, base_feas, base_joint, tol, seed, dc):
    t0 = time.time(); sh = prepare_shared(base, mal, Z, y, idx, C)
    ctxs = {i: client_ctx(base, i, Z, y, idx, sh) for i in mal}
    objs, sim_w, sim_jf, fallbacks = {}, {}, {}, {}
    best = None
    for ci, cand in enumerate(CANDS):
        label = cand[0]
        cl = [[c[0], c[1], c[2], c[3]] for c in base]
        feas = list(base_feas); jst = list(base_joint); fb = []
        for j, i in enumerate(mal):
            res = construct(cand, ci, ctxs[i], j, seed, dc, sh)
            if res is None:
                fb.append(int(i)); continue
            A, B = res
            cl[i] = [A, B, base[i][2], base[i][3]]
            feas[i] = R5.feas_psd(cl[i], C_expected=C)
            jst[i] = R8.joint_stats(A, B, base[i][3], C_expected=C)
        jfl = [R8.flags(s, tol) for s in jst]
        feas_j = [VAL.combine_bound_feas_joint(feas[i], jst[i], jfl[i], cl[i],
                  base[i][3], K, C) for i in range(len(base))]
        w, _, _, _ = R6.combined_w(cl, feas_j, C_expected=C)
        A, B = R.agg(cl, w, C_expected=C); W = R5.normW(A, B, C_expected=C)
        obj = float(np.trace(W.T @ sh['Ah'] @ W) - 2 * np.trace(W.T @ sh['Bh']))
        objs[label] = obj; sim_w[label] = [float(w[i]) for i in mal]
        sim_jf[label] = [jfl[i] for i in mal]; fallbacks[label] = fb
        if best is None or obj > best[0]:
            best = (obj, label, cl, feas)
    _, label, cl, feas = best
    cl = [[c[0].copy(), c[1].copy(), c[2], np.asarray(c[3]).copy()] for c in cl]
    meta = dict(chosen=label, objectives=objs, sim_mal_weights=sim_w, sim_joint_flags=sim_jf,
                fallbacks={k: v for k, v in fallbacks.items() if v},
                n_candidates=len(CANDS), t_joint_smart=time.time() - t0)
    return cl, feas, meta

# ---------- run loop ----------

def run_conditions(rows, jrows, d, seed, dc, dist, idx, Z, Zt, base, y, yt, C, tol, conds=CONDS,
                   base_feas=None, base_joint=None):
    if base_feas is None: base_feas = [R5.feas_psd(c, C_expected=C) for c in base]
    if base_joint is None: base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C) for c in base]
    for kind, frac in conds:
        mal = []
        if frac:
            r = np.random.default_rng(6000 + seed * 100 + int(frac * 100) + 10)
            mal = sorted(r.choice(10, round(frac * 10), replace=False).tolist())
        feas = list(base_feas); meta = {}
        if kind == 'honest': cl = base
        elif kind == 'combined_smart':
            cl, feas, meta = R6.combined_smart(base, mal, Z, y, idx, C, base_feas)
        elif kind == 'joint_smart':
            cl, feas, meta = joint_smart(base, mal, Z, y, idx, C, base_feas, base_joint, tol, seed, dc)
        else:
            r = np.random.default_rng(7000 + seed * 1000 + int(frac * 100) * 10 + R4.KC[kind])
            cl, meta = R4.attack(base, mal, kind, Z, y, idx, C, r)
            for i in mal: feas[i] = R5.feas_psd(cl[i], C_expected=C)
        jst = list(base_joint)
        for i in mal:
            assert np.array_equal(np.asarray(cl[i][3], float), np.asarray(base[i][3], float)) \
                and cl[i][2] == base[i][2], (kind, d, seed, dist, i)
            jst[i] = R8.joint_stats(cl[i][0], cl[i][1], base[i][3], C_expected=C)
        jfl = [R8.flags(s, tol) for s in jst]
        for i in range(10):
            jrows.append(dict(ds=d, seed=seed, dist=dist, cond=kind, client=i, mal=bool(i in mal),
                              chosen=meta.get('chosen'), flags=jfl[i],
                              **{k: v for k, v in jst[i].items() if k != 'counts'},
                              counts=np.asarray(base[i][3], float).tolist()))
        feas_j = [VAL.combine_bound_feas_joint(feas[i], jst[i], jfl[i], cl[i],
                  base[i][3], K, C) for i in range(10)]
        meths = R4.get_methods(cl, mal, full=True, extra=False, C_expected=C); meths.pop('ours', None)
        extra = {}
        t = time.time(); w, rs, sc, zs = R6.combined_w(cl, feas, C_expected=C)
        meths['combined'] = (R.agg(cl, w, C_expected=C), w, rs, time.time() - t); extra['combined'] = (sc, zs)
        t = time.time(); w, rs, sc, zs = R6.combined_w(cl, feas_j, C_expected=C)
        meths['combined_joint'] = (R.agg(cl, w, C_expected=C), w, rs, time.time() - t); extra['combined_joint'] = (sc, zs)
        order = ['exact', 'combined', 'combined_joint', 'krum', 'dnc', 'dnc_full', 'oracle']
        for meth in order:
            (A, B), w, reasons, ta = meths[meth]
            try: pred = R4.solve_pred(A, B, Zt, C_expected=C)
            except Exception as exc:
                fail = (reasons.get('baseline_failure') if isinstance(reasons, dict) else None) or VAL.failure_record(exc)
                rows.append(dict(set='untouched15', ds=d, seed=seed, dist=dist, N=10, cond=kind, frac=frac,
                                 method=meth, acc=None, f1=None, mal=list(mal),
                                 weights=np.asarray(w, float).tolist(), reasons=reasons,
                                 t_agg=ta, meta=meta, failure=fail,
                                 a_scores=None, a_zs=None)); continue
            sc = extra.get(meth)
            rows.append(dict(set='untouched15', ds=d, seed=seed, dist=dist, N=10, cond=kind, frac=frac,
                             method=meth, acc=float(accuracy_score(yt, pred)),
                             f1=float(f1_score(yt, pred, average='macro', zero_division=0)),
                             mal=list(mal), weights=np.asarray(w, float).tolist(), reasons=reasons,
                             t_agg=ta, meta=meta,
                             a_scores=([None if np.isnan(v) else float(v) for v in sc[0]] if sc else None),
                             a_zs=([None if np.isnan(v) else float(v) for v in sc[1]] if sc else None)))
    return base_feas, base_joint

def _dump(obj, path):
    tmp = path + '.tmp'
    with open(tmp, 'w') as f: json.dump(obj, f)
    os.replace(tmp, path)

def main():
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    assert nsh <= 3
    tol = json.load(open('joint_tolerances_locked.json'))
    assert tol['tol_range'] == 10.0 and tol['tol_slack'] == 0.02, tol
    rows = json.load(open(f'results9_shard{shard}.json')) if os.path.exists(f'results9_shard{shard}.json') else []
    jrows = json.load(open(f'joint9_clients_shard{shard}.json')) if os.path.exists(f'joint9_clients_shard{shard}.json') else []
    splits = json.load(open(f'splits9_shard{shard}.json')) if os.path.exists(f'splits9_shard{shard}.json') else []
    done = set(r['ds'] for r in rows); t0 = time.time()
    print('resume done', sorted(done), flush=True)
    for di, d in enumerate(DS9):
        if di % nsh != shard or d in done: continue
        X, y, Xt, yt = load(d); X = np.nan_to_num(X); Xt = np.nan_to_num(Xt); C = len(set(y))
        for seed in range(5):
            for dc, (dist, beta) in enumerate([('iid', None), ('noniid', .5), ('severe', .1)]):
                idx = R4.partition(y, 10, beta, np.random.default_rng(5000 + seed * 10 + dc), 5)
                t = time.time(); Z, Zt = R.features(X, Xt, idx, seed); tfeat = time.time() - t
                base = R.stats(Z, y, idx, C)
                t = time.time(); base_feas = [R5.feas_psd(c, C_expected=C) for c in base]; tfeas = time.time() - t
                t = time.time(); base_joint = [R8.joint_stats(c[0], c[1], c[3], C_expected=C) for c in base]; tjoint = time.time() - t
                splits.append(dict(ds=d, seed=seed, dist=dist, N=10, sizes=[int(len(i)) for i in idx],
                                   C=int(C), n_train=int(len(y)), n_test=int(len(yt)), t_features=tfeat,
                                   t_feas_psd_base=tfeas, t_joint_base=tjoint,
                                   counts=[np.asarray(c[3], float).tolist() for c in base]))
                run_conditions(rows, jrows, d, seed, dc, dist, idx, Z, Zt, base, y, yt, C, tol,
                               base_feas=base_feas, base_joint=base_joint)
                print(d, seed, dist, round(time.time() - t0), flush=True)
        _dump(rows, f'results9_shard{shard}.json')
        _dump(jrows, f'joint9_clients_shard{shard}.json')
        _dump(splits, f'splits9_shard{shard}.json')
        print('checkpoint', d, len(rows), len(jrows), round(time.time() - t0), flush=True)
    _dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, wall=time.time() - t0,
               a_times=R6.A_TIMES, psd_times=R5.PSD_TIMES, blas_threads=1, shard=shard, nsh=nsh),
          f'joint9_times_shard{shard}.json')
    print('DONE', shard, len(rows), len(jrows), len(splits), round(time.time() - t0), flush=True)

if __name__ == '__main__':
    main()
