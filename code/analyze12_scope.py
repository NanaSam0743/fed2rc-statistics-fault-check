import json,numpy as np
from collections import defaultdict
rows=[]
for s in range(3): rows+=json.load(open(f'results12_scope_shard{s}.json'))
print(len(rows),len(set(r['ds'] for r in rows)))
out={}
for N in (20,50,100):
 for dist in ('iid','noniid'):
  for cond in ('honest','labelflip','A_rank1','scale'):
   line=[]
   for meth in ('exact','combined','combined_joint','krum','dnc','oracle'):
    g=defaultdict(list)
    for r in rows:
     if r['N']==N and r['dist']==dist and r['cond']==cond and r['method']==meth:g[r['ds']].append(r['acc'])
    if g:
     v=float(np.mean([np.mean(x) for x in g.values()]))*100; out[f'{N}|{dist}|{cond}|{meth}']=v; line.append(f'{meth} {v:.2f} (n={len(g)})')
   print(N,dist,cond,'; '.join(line))
# joint flags honest
for N in (20,50,100):
 fl=[r['joint_flags'] for r in rows if r['N']==N and r['cond']=='honest' and r['method']=='combined_joint']
 tot=sum(len(x) for x in fl); bad=sum(1 for x in fl for y in x if y)
 print('honest joint flags N',N,bad,'/',tot)
json.dump(out,open('scope_analysis.json','w'),indent=1)
