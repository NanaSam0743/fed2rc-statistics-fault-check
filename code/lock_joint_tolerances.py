import json, glob, numpy as np, collections
H=sum([json.load(open(f)) for f in sorted(glob.glob('joint_honest_shard*.json'))],[])
assert len(H)==24*5*3*10, len(H)
assert not [r for r in H if r.get('numerical')], [r for r in H if r.get('numerical')][:3]
rho=np.array([r['rho'] for r in H]); sl=np.array([r['slack_norm'] for r in H])
tol=dict(tol_range=float(max(10.0,4*rho.max())),
         tol_slack=float(max(0.02,4*max(0.0,-sl.min()))),
         honest_max_rho=float(rho.max()), honest_min_slack=float(sl.min()),
         n_honest=len(H), rule='protocol_joint_step1_frozen.md: max(floor,4*worst honest dev margin)')
json.dump(tol,open('joint_tolerances_locked.json','w'),indent=1)
print(json.dumps(tol,indent=1))
for dist in ['iid','noniid','severe']:
    R=[r for r in H if r['dist']==dist]
    rho=np.array([r['rho'] for r in R]); sl=np.array([r['slack_norm'] for r in R])
    rk=np.array([r['rank'] for r in R]); n=np.array([r['n'] for r in R])
    print(dist,'clients',len(R),
      f"rho med={np.median(rho):.4g} p95={np.percentile(rho,95):.4g} max={rho.max():.4g}",
      f"slack med={np.median(sl):.4g} p5={np.percentile(sl,5):.4g} min={sl.min():.4g}",
      f"bound_flags={sum(r['bound_flag'] for r in R)} rank med={np.median(rk)} range={rk.min()}-{rk.max()}",
      f"n med={np.median(n)} range={n.min():.0f}-{n.max():.0f} rank>n={int((rk>n).sum())} rank<n={int((rk<n).sum())} rank==n={int((rk==n).sum())}",
      f"min_kept_rel min={min(r['min_kept_rel'] for r in R if r['min_kept_rel']):.3g}",
      f"max_disc_rel max={max(r['max_disc_rel'] for r in R if r['max_disc_rel'] is not None):.3g}",
      f"t mean={np.mean([r['t'] for r in R]):.3f}s")
w=max(H,key=lambda r:r['rho']); print('worst rho client',{k:w[k] for k in ('ds','seed','dist','client','n','C','rank','rho','slack_norm')})
w=min(H,key=lambda r:r['slack_norm']); print('worst slack client',{k:w[k] for k in ('ds','seed','dist','client','n','C','rank','rho','slack_norm','slack_raw')})
print('datasets',len(set(r['ds'] for r in H)),'bound flags total',sum(r['bound_flag'] for r in H),
      'zero-count Bnorm max',max(r['zero_count_Bnorm'] for r in H))
