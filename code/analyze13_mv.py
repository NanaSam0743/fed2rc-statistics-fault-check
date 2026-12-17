import json,numpy as np,glob
from collections import defaultdict
rows=[]
for f in sorted(glob.glob('results13_mv_shard*.json')): rows+=json.load(open(f))['rows']
print(len(rows),len(set(r['ds'] for r in rows)),sorted(set(r['ds'] for r in rows)))
out={}
for dist in ('iid','noniid'):
 for cond in ('honest','labelflip','A_rank1','scale'):
  line=[]
  for meth in ('exact','combined','combined_joint','krum','dnc','oracle'):
   g=defaultdict(list)
   for r in rows:
    if r['dist']==dist and r['cond']==cond and r['method']==meth:g[r['ds']].append(r['acc'])
   v=float(np.mean([np.mean(x) for x in g.values()]))*100; out[f'{dist}|{cond}|{meth}']=dict(acc=v,n_ds=len(g),n_splits=sum(len(x) for x in g.values()))
   line.append(f'{meth} {v:.2f}')
  print(dist,cond,'; '.join(line))
fl=[r.get('joint_flags') for r in rows if r['cond']=='honest' and r['method']=='combined_joint' and r.get('joint_flags') is not None]
print('honest joint flags',sum(1 for x in fl for y in x if y),'/',sum(len(x) for x in fl))
json.dump(out,open('mv_analysis.json','w'),indent=1)
