import json,numpy as np,collections
R=[]
for s in range(3):R+=json.load(open(f'results2_shard{s}.json'))
M=['exact','clipping','normalisation','krum','feas_only','outlier_only','ours','oracle']
def mean(rows,k='acc'):return np.mean([r[k] for r in rows])*100 if rows else float('nan')
print('rows',len(R),'datasets',len(set(r['ds'] for r in R)))
for dist in ['iid','noniid','severe']:
 for cond,frac in [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('partial50',.2),('stealth25',.2),('selfreported',.2),('labelflip',.3)]:
  rows=[r for r in R if r['dist']==dist and r['cond']==cond and r['frac']==frac]
  if rows:print(dist,cond,frac,' '.join(f"{m} {mean([r for r in rows if r['method']==m]):.2f}" for m in M),'oursF1',round(mean([r for r in rows if r['method']=='ours'],'f1'),2))
for label,conds in [('ALL20',['scale','gaussian','labelflip','partial50','stealth25','selfreported']),('FEASIBLE20',['labelflip','partial50','stealth25','selfreported'])]:
 prim=[r for r in R if r['frac']==.2 and r['cond'] in conds and r['dist'] in('iid','noniid')]
 means={m:mean([r for r in prim if r['method']==m]) for m in M};print(label,{k:round(v,2) for k,v in means.items()})
 for b in ['krum','clipping','normalisation']:
  vals=np.array([mean([r for r in prim if r['ds']==d and r['method']=='ours'])-mean([r for r in prim if r['ds']==d and r['method']==b]) for d in sorted(set(r['ds'] for r in R))])
  rng=np.random.default_rng(0);bs=[np.mean(rng.choice(vals,len(vals))) for _ in range(10000)]
  print(' ours-',b,round(vals.mean(),2),'CI',np.percentile(bs,[2.5,97.5]).round(2),'wins',int((vals>0).sum()),'/',len(vals))
for dist in ['iid','noniid','severe']:
 rows=[r for r in R if r['dist']==dist and r['cond']=='honest' and r['method']=='ours']
 ow=np.array([r['flags']['ours'] for r in rows]);cw=np.array([r['flags']['clipping'] for r in rows]);kw=np.array([r['flags']['krum'] for r in rows])
 reasons=collections.Counter(x for r in rows for rr in r['flags']['reasons'] for x in rr)
 print(f"TRUST {dist} ours rej {(ow==0).mean()*100:.1f}% down {((ow>0)&(ow<1)).mean()*100:.1f}% {dict(reasons)} clip<0.9 {(cw<.9).mean()*100:.1f}% krum excl {(kw==0).mean()*100:.0f}%")
for cond in ['scale','gaussian','labelflip','partial50','stealth25','selfreported']:
 rows=[r for r in R if r['frac']==.2 and r['cond']==cond and r['method']=='ours' and r['dist']!='severe']
 det=np.array([r['flags']['ours'][i] for r in rows for i in r['mal']]);fal=np.array([w for r in rows for i,w in enumerate(r['flags']['ours']) if i not in r['mal']])
 print(f"DETECT {cond} rej {(det==0).mean()*100:.1f}% down {((det>0)&(det<1)).mean()*100:.1f}% honest rej {(fal==0).mean()*100:.1f}%")
