import json,glob,numpy as np,collections
def load(p): return sum([json.load(open(f)) for f in sorted(glob.glob(p))],[])
def mean(rows,k='acc'): return 100*np.mean([r[k] for r in rows]) if rows else float('nan')
def sel(R,**kw): return [r for r in R if all(r.get(k)==v or (isinstance(v,(list,tuple,set)) and r.get(k) in v) for k,v in kw.items())]
def boot(R,a,b,conds,dists=('iid','noniid'),frac=None,N=None):
 ds=sorted(set(r['ds'] for r in R)); dif=[]
 for d in ds:
  x=[r for r in R if r['ds']==d and r['method']==a and r['cond'] in conds and r['dist'] in dists and (frac is None or r['frac']==frac) and (N is None or r['N']==N)]
  y=[r for r in R if r['ds']==d and r['method']==b and r['cond'] in conds and r['dist'] in dists and (frac is None or r['frac']==frac) and (N is None or r['N']==N)]
  if x and y: dif.append(mean(x)-mean(y))
 dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
 return f"{dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] wins {(dif>0).sum()}/{len(dif)}"
AB=[r for r in load('results4_ab_shard*.json')]
M=sel(AB,test='main'); meths=['exact','clipping','normalisation','krum','dnc','dnc_full','ours','oracle']
print('AB rows',len(AB),'main',len(M))
for dist in ['iid','noniid','severe']:
 print('\n',dist)
 conds=sorted(set((r['cond'],r['frac']) for r in M if r['dist']==dist))
 for c,f in conds:
  print(c,f,' '.join(f"{m}={mean(sel(M,dist=dist,cond=c,frac=f,method=m)):.2f}/{mean(sel(M,dist=dist,cond=c,frac=f,method=m),'f1'):.1f}" for m in meths))
att20=['scale','gaussian','labelflip','partial50','stealth25','selfreported']
# note labelflip frac filter handled below separately
for name,conds,frac in [('phase2-6attacks20',att20,.2),('smart-boundary_eff',['boundary_eff'],.2),('A_rank1',['A_rank1'],.2),('A_anti',['A_anti'],.2)]:
 print('\n',name)
 for m in meths: print(m,round(mean([r for r in M if r['method']==m and r['cond'] in conds and r['frac']==frac and r['dist'] in('iid','noniid')]),2),round(mean([r for r in M if r['method']==m and r['cond'] in conds and r['frac']==frac and r['dist'] in('iid','noniid')],'f1'),2))
 for b in ['krum','dnc','dnc_full','oracle']: print('ours-',b,boot(M,'ours',b,conds,frac=frac))
print('\nweights/detection (mal det%, mal meanw, honest false0%, honest down%)')
for c in ['honest','scale','gaussian','labelflip','selfreported','boundary_full','boundary_eff','A_rank1','A_anti']:
 for m in ['ours','dnc','dnc_full','krum']:
  rr=[r for r in M if r['cond']==c and r['method']==m and r['dist'] in('iid','noniid') and (c=='honest' or r['frac']==.2)]
  mw=[r['weights'][i] for r in rr for i in r['mal']]; hw=[r['weights'][i] for r in rr for i in range(r['N']) if i not in r['mal']]
  print(c,m, f"det={100*np.mean(np.array(mw)==0):.1f} mw={np.mean(mw):.2f}" if mw else '-',f"h0={100*np.mean(np.array(hw)==0):.1f} hdown={100*np.mean((np.array(hw)>0)&(np.array(hw)<1)):.1f}")
for c in ['boundary_full','boundary_eff']:
 rr=[r for r in M if r['cond']==c and r['method']=='ours']
 print(c,'alpha mean/med',round(np.mean([r['meta']['alpha'] for r in rr]),3),round(np.median([r['meta']['alpha'] for r in rr]),3),'by dist',{d:round(np.mean([r['meta']['alpha'] for r in rr if r['dist']==d]),3) for d in set(r['dist'] for r in rr)})
print('\nhonest cost')
for dist in ['iid','noniid','severe']:
 e=mean(sel(M,dist=dist,cond='honest',method='exact')); print(dist,'exact',round(e,2),{m:round(mean(sel(M,dist=dist,cond='honest',method=m))-e,2) for m in meths})
print('\nruntime t_agg sec mean',{m:round(float(np.mean([r['t_agg'] for r in M if r['method']==m])),3) for m in meths})
print('\nsens thresh')
S=sel(AB,test='sens_thresh')
for c in ['honest','labelflip']:
 print(c,{m:round(mean([r for r in S if r['cond']==c and r['method']==m]),2) for m in sorted(set(r['method'] for r in S))})
 for m in sorted(set(r['method'] for r in S)):
  rr=[r for r in S if r['cond']==c and r['method']==m]; hw=[r['weights'][i] for r in rr for i in range(10) if i not in r['mal']]
  print(' ',m,'honest0%',round(100*np.mean(np.array(hw)==0),1))
print('\nsens lambda')
L=sel(AB,test='sens_lambda')
for c in ['honest','labelflip']:
 for lam in [1e-3,1e-2,.1,1.,10.]:
  print(c,lam,{m:round(mean([r for r in L if r['cond']==c and r['method']==m and r['lam']==lam]),2) for m in ['exact','krum','dnc','ours','oracle']})
SC=load('results4_scale_shard*.json'); print('\nSCALE rows',len(SC))
for N in [20,50,100]:
 for dist in ['iid','noniid']:
  print(f'\nN={N} {dist} ds={len(set(r["ds"] for r in SC if r["N"]==N))}')
  for c,f in [('honest',0),('labelflip',.1),('labelflip',.2),('labelflip',.3),('labelflip',.4),('scale',.2),('boundary_eff',.2)]:
   print(c,f,' '.join(f"{m}={mean(sel(SC,N=N,dist=dist,cond=c,frac=f,method=m)):.2f}/{mean(sel(SC,N=N,dist=dist,cond=c,frac=f,method=m),'f1'):.1f}" for m in ['exact','krum','dnc','ours','oracle']))
  rr=[r for r in SC if r['N']==N and r['dist']==dist and r['cond']=='honest']
  for m in ['ours','krum','dnc']:
   hw=[w for r in rr if r['method']==m for w in r['weights']]; print(m,'honest0%',round(100*np.mean(np.array(hw)==0),1),'down%',round(100*np.mean((np.array(hw)>0)&(np.array(hw)<1)),1))
for N in [20,50,100]:
 print('scale ours-dnc lf20 N',N,boot(SC,'ours','dnc',['labelflip'],frac=.2,N=N),'ours-oracle',boot(SC,'ours','oracle',['labelflip'],frac=.2,N=N))
