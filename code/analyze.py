import json,numpy as np,csv,collections,sys
files=sys.argv[1:] or ['results_shard0.json','results_shard1.json','results_shard2.json']
R=[]
for f in files: R+=json.load(open(f))
def mean(rows,k='acc'): return np.mean([r[k] for r in rows])*100 if rows else float('nan')
M=['exact','clipping','median','krum','ours','oracle']
print('rows',len(R))
# repro
up={r['Dataset']:float(r['Accuracy Mean']) for r in csv.DictReader(open('upstream/results/DAMI/MiniFed2RC/IID/miniIID924.csv'))}
for d in sorted(set(r['ds'] for r in R)):
 rows=[r for r in R if r['dist']=='repro' and r['ds']==d]
 if rows: print(f"REPRO {d} ours {mean(rows):.2f} upstream {up.get(d,np.nan)*100:.2f} lam {np.mean([r['lam'] for r in rows]):.3f}")
print('repro mean',mean([r for r in R if r['dist']=='repro']),'upstream mean12',np.mean([up[d] for d in set(r['ds'] for r in R) if d in up])*100)
for dist in ['iid','noniid']:
 for cond,frac in [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('permuted',.2),('scale',.1),('labelflip',.1),('scale',.3),('labelflip',.3)]:
  s=' '.join(f"{m} {mean([r for r in R if r['dist']==dist and r['cond']==cond and r['frac']==frac and r['method']==m]):.2f}" for m in M)
  print(dist,cond,frac,s,'| oursF1',round(mean([r for r in R if r['dist']==dist and r['cond']==cond and r['frac']==frac and r['method']=='ours'],'f1'),2))
# gate
prim=[r for r in R if r['frac']==.2 and r['cond'] in('scale','gaussian','labelflip','permuted')]
means={m:mean([r for r in prim if r['method']==m]) for m in M}; print('PRIMARY20',{k:round(v,2) for k,v in means.items()})
best=max(['clipping','median','krum'],key=lambda m:means[m]); print('best simple',best,'ours-best',round(means['ours']-means[best],2))
# dataset bootstrap CI ours-best
ds=sorted(set(r['ds'] for r in R)); per={}
for d in ds: per[d]=mean([r for r in prim if r['ds']==d and r['method']=='ours'])-mean([r for r in prim if r['ds']==d and r['method']==best])
print('per-ds diff',{k:round(v,2) for k,v in per.items()})
rng=np.random.default_rng(0); vals=np.array(list(per.values())); bs=[np.mean(rng.choice(vals,len(vals))) for _ in range(10000)]
print('CI diff',np.percentile(bs,[2.5,97.5]).round(2))
for dist in ['iid','noniid']:
 print('honest',dist,{m:round(mean([r for r in R if r['dist']==dist and r['cond']=='honest' and r['method']==m]),2) for m in M})
# trust flags
for dist in ['iid','noniid']:
 rows=[r for r in R if r['dist']==dist and r['cond']=='honest' and r['method']=='ours']
 ow=np.array([r['flags']['ours'] for r in rows]); cw=np.array([r['flags']['clipping'] for r in rows]); kw=np.array([r['flags']['krum'] for r in rows])
 reasons=collections.Counter(x for r in rows for rr in r['flags']['reasons'] for x in rr)
 print(f"TRUST honest {dist} ours rejected {(ow==0).mean()*100:.1f}% downweighted {((ow>0)&(ow<1)).mean()*100:.1f}% reasons {dict(reasons)} clipping any {(cw<1).mean()*100:.1f}% <0.9 {(cw<0.9).mean()*100:.1f}% krum excluded {(kw==0).mean()*100:.1f}%")
for cond in ['scale','gaussian','labelflip','permuted']:
 rows=[r for r in R if r['frac']==.2 and r['cond']==cond and r['method']=='ours']
 det=[]; false=[]; reasons=collections.Counter()
 for r in rows:
  for i,w in enumerate(r['flags']['ours']):
   (det if i in r['mal'] else false).append(w)
   if i in r['mal']: reasons.update(r['flags']['reasons'][i])
 det=np.array(det); false=np.array(false)
 print(f"DETECT {cond} mal rejected {(det==0).mean()*100:.1f}% down {((det>0)&(det<1)).mean()*100:.1f}% honest rej {(false==0).mean()*100:.1f}% reasons {dict(reasons)}")
