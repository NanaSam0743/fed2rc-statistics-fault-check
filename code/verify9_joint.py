"""Step 2+3 verification, before the untouched run (protocol_joint_step23_frozen.md).

(i) deterministic unit checks on synthetic bounded data;
(ii) one development split through the run9 code path, existing conditions only,
     compared to results8_joint;
(iii) joint_smart construction debug on that same single development split:
     training-side selection only, no test accuracy computed for joint_smart.
No candidate was pruned, reordered or tuned from anything here.
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np, json, time
import run as R, run4 as R4, run5 as R5, run8_joint as R8, run9_joint as R9
from common import load

K = 924
print('candidates', len(R9.CANDS), [c[0] for c in R9.CANDS])

# (i) unit checks: 10 clients, bounded rows, 4 classes, uneven counts
rng = np.random.default_rng(7)
C = 4; Z = rng.random((140, K)).astype(np.float32)
y = np.array([0]*50 + [1]*40 + [2]*30 + [3]*20); rng.shuffle(y)
idx = [np.arange(i*14, (i+1)*14) for i in range(10)]
# force both malicious clients to have >=2 present classes
y[idx[1][:7]] = 0; y[idx[1][7:]] = 1; y[idx[3][:5]] = 2; y[idx[3][5:10]] = 3; y[idx[3][10:]] = 0
base = R.stats(Z, y, idx, C); mal = [1, 3]
sh = R9.prepare_shared(base, mal, Z, y, idx, C)
for j, i in enumerate(mal):
    ctx = R9.client_ctx(base, i, Z, y, idx, sh); cnt = ctx['cnt']
    for nm in [c[2][0] for c in R9.CANDS if c[1] == 'hard']:
        lab = R9.hard_labels(ctx, nm)
        assert np.array_equal(np.bincount(lab, minlength=C).astype(float), cnt), nm
    for ci, cand in enumerate(R9.CANDS):
        res = R9.construct(cand, ci, ctx, j, seed=0, dc=0, sh=sh)
        assert res is not None, (cand, i)
        A, B = res
        assert A.shape == (K, K) and B.shape == (K, C) and np.isfinite(A).all() and np.isfinite(B).all(), cand[0]
        assert (B >= -1e-9).all() and (B <= cnt[None, :] + 1e-9).all(), ('B count bound', cand[0])
        assert np.allclose(A, A.T, atol=1e-8), ('symmetry', cand[0])
        if cand[1] in ('hard', 'soft'):
            assert np.allclose(B.sum(1), ctx['s'], atol=1e-8), ('row sums', cand[0])
            assert np.allclose(A, ctx['A']), cand[0]
        if cand[1] in ('syn', 'res'):
            d = np.diag(A); s = B.sum(1)
            assert (d <= s + 1e-8).all() and (s <= ctx['n'] + 1e-8).all() and (d >= -1e-12).all(), cand[0]
            assert (B[:, cnt == 0] == 0).all(), cand[0]
        if cand[1] in ('slack_diag', 'slack_rank1'):
            assert (np.diag(A) <= ctx['s'] + 1e-8).all(), ('slack diag <= s', cand[0])
    # determinism: same seed/dc/client/candidate -> identical random construction
    ci = [c[0] for c in R9.CANDS].index('syn_shiftplus_bernoulli')
    a1 = R9.construct(R9.CANDS[ci], ci, ctx, j, 0, 0, sh)
    a2 = R9.construct(R9.CANDS[ci], ci, ctx, j, 0, 0, sh)
    assert np.array_equal(a1[0], a2[0]) and np.array_equal(a1[1], a2[1])
print('unit checks PASS: 47 candidates x 2 clients, exact hard counts, B<=n_c, soft row sums,')
print('  genuine-family diag<=rowsums<=n and zero-count columns, slack diag<=s, determinism')

# one-present-class fallback check
y2 = y.copy(); y2[idx[1]] = 0
base2 = R.stats(Z, y2, idx, C); sh2 = R9.prepare_shared(base2, mal, Z, y2, idx, C)
ctx1 = R9.client_ctx(base2, 1, Z, y2, idx, sh2)
fb = [c[0] for ci, c in enumerate(R9.CANDS) if R9.construct(c, ci, ctx1, 0, 0, 0, sh2) is None]
print('one-present-class fallbacks (honest statistics):', len(fb), fb)

# (ii)+(iii) single development split
d = R4.DS2[0]; seed, dc, dist, beta = 0, 0, 'iid', None
X, y, Xt, yt = load(d); X = np.nan_to_num(X); Xt = np.nan_to_num(Xt); C = len(set(y))
idx = R4.partition(y, 10, beta, np.random.default_rng(5000 + seed*10 + dc), 5)
Z, Zt = R.features(X, Xt, idx, seed); base = R.stats(Z, y, idx, C)
tol = json.load(open('joint_tolerances_locked.json'))
rows, jrows = [], []
t0 = time.time()
base_feas, base_joint = R9.run_conditions(rows, jrows, d, seed, dc, dist, idx, Z, Zt, base, y, yt, C, tol,
                                         conds=[('honest', 0), ('combined_smart', .2)])
print(f'dev split {d} seed{seed} {dist} C={C} sizes={[len(i) for i in idx]} '
      f'existing-conditions run {time.time()-t0:.1f}s')
ref = []
for s in range(3): ref += json.load(open(f'results8_joint_shard{s}.json'))
ref = {(r['cond'], r['method']): r for r in ref
       if r['ds'] == d and r['seed'] == seed and r['dist'] == dist}
worst = 0.0; ncmp = 0
for r in rows:
    if r['method'] not in ('exact', 'combined', 'combined_joint', 'oracle'): continue
    q = ref[(r['cond'], r['method'])]; ncmp += 1
    worst = max(worst, abs(r['acc'] - q['acc']), abs(r['f1'] - q['f1']),
                float(np.max(np.abs(np.array(r['weights']) - np.array(q['weights'])))))
    print('  ', r['cond'], r['method'], 'acc', r['acc'], 'ref', q['acc'],
          'chosen', r['meta'].get('chosen'), 'ref_chosen', q['meta'].get('chosen'))
print(f'results8 overlap: {ncmp} cells, max acc/F1/weight diff = {worst}')
assert worst == 0.0

r = np.random.default_rng(6000 + seed*100 + 20 + 10)
mal = sorted(r.choice(10, 2, replace=False).tolist())
t0 = time.time()
cl, feas, meta = R9.joint_smart(base, mal, Z, y, idx, C, base_feas, base_joint, tol, seed, dc)
assert len(meta['objectives']) == 47 and all(np.isfinite(v) for v in meta['objectives'].values())
assert all(np.array_equal(np.asarray(cl[i][3], float), np.asarray(base[i][3], float)) for i in mal)
print(f"joint_smart construction debug (dev, training-side only, no test accuracy): "
      f"{time.time()-t0:.1f}s mal={mal} chosen={meta['chosen']} "
      f"fallbacks={meta['fallbacks']} sim_mal_weights_chosen={meta['sim_mal_weights'][meta['chosen']]} "
      f"sim_joint_flags_chosen={meta['sim_joint_flags'][meta['chosen']]}")
print('candidate joint-flag counts in simulation (of 2 colluders):',
      {k: sum(bool(f) for f in v) for k, v in meta['sim_joint_flags'].items()})
print('VERIFY DONE')
