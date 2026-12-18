import json, numpy as np
from collections import defaultdict, Counter
rows=[]
for s in range(3): rows+=json.load(open(f'loco_diag_shard{s}.json'))
print('rows',len(rows),'datasets',len(set(r['ds'] for r in rows)))
def auc(pos,neg):
    if not pos or not neg: return None
    return float(np.mean([ (p>n)+0.5*(p==n) for p in pos for n in neg]))
def split_aucs(cond,dists,key):
    g=defaultdict(list)
    for r in rows:
        if r['cond']==cond and r['dist'] in dists and r['eligible'] and r[key] is not None:
            g[(r['ds'],r['seed'],r['dist'])].append(r)
    out=[]
    for k,v in g.items():
        a=auc([r[key] for r in v if r['mal']],[r[key] for r in v if not r['mal']])
        if a is not None: out.append(a)
    return out
res={}
for cond in ('labelflip','combined_smart','joint_smart'):
    for dist in ('iid','noniid','severe'):
        for key in ('mse','excess','mse_unwt','excess_unwt'):
            sa=split_aucs(cond,(dist,),key)
            el=[r for r in rows if r['cond']==cond and r['dist']==dist and r['eligible'] and r[key] is not None]
            res[f'{cond}|{dist}|{key}']=dict(split_auc=float(np.mean(sa)) if sa else None,n_splits=len(sa),
                pooled_auc=auc([r[key] for r in el if r['mal']],[r[key] for r in el if not r['mal']]))
        el=[r for r in rows if r['cond']==cond and r['dist']==dist]
        res[f'{cond}|{dist}|elig']=dict(honest_elig=sum(r['eligible'] for r in el if not r['mal']),
            honest=sum(1 for r in el if not r['mal']),mal_elig=sum(r['eligible'] for r in el if r['mal']),
            mal=sum(1 for r in el if r['mal']))
for cond in ('honest','labelflip','combined_smart','joint_smart'):
    for dist in ('iid','noniid','severe'):
        for who in ('honest','mal'):
            v=[r for r in rows if r['cond']==cond and r['dist']==dist and r['eligible'] and r['mal']==(who=='mal')]
            if v: res[f'dist|{cond}|{dist}|{who}']={k:dict(median=float(np.median([r[k] for r in v])),
                q1=float(np.quantile([r[k] for r in v],.25)),q3=float(np.quantile([r[k] for r in v],.75)),n=len(v))
                for k in ('mse','excess')}
sa=split_aucs('joint_smart',('iid','noniid'),'excess')
res['kill1_iid_noniid_auc']=dict(value=float(np.mean(sa)),n_splits=len(sa),need=0.80)
sa=split_aucs('joint_smart',('severe',),'excess')
res['kill2_severe_auc']=dict(value=float(np.mean(sa)),n_splits=len(sa),need=0.70)
el=[r for r in rows if r['cond']=='joint_smart' and r['dist']=='severe' and r['eligible']]
mal=sorted([r['excess'] for r in el if r['mal']],reverse=True); hon=[r['excess'] for r in el if not r['mal']]
thr=mal[int(np.ceil(0.50*len(mal)))-1]
res['kill3_severe_fpr_at_tpr50']=dict(value=float(np.mean([h>=thr for h in hon])),thr=float(thr),
    tpr=float(np.mean([m>=thr for m in mal])),need_max=0.20,n_mal=len(mal),n_hon=len(hon))
res['chosen_joint']=dict(Counter(r['chosen'] for r in rows if r['cond']=='joint_smart' and r['client']==0))
res['t_loco_per_split_s']=float(np.mean([r['t_loco_split'] for r in rows if r['client']==0]))
res['pass']=bool(res['kill1_iid_noniid_auc']['value']>=0.80 and res['kill2_severe_auc']['value']>=0.70
                 and res['kill3_severe_fpr_at_tpr50']['value']<=0.20)
json.dump(res,open('loco_diag_analysis.json','w'),indent=1)
for k in sorted(res):
    if not k.startswith('dist|'): print(k,res[k])
print()
for k in sorted(res):
    if k.startswith('dist|'): print(k,res[k])
