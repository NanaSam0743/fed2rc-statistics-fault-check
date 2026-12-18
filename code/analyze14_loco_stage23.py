"""Analyze LOCO Stage2/3. Frozen: protocol_loco_stage23_frozen.md"""
import json, sys, numpy as np
from collections import Counter
mode=sys.argv[1]; prefix='loco_stage2' if mode=='dev' else 'loco_stage3'
rows=[]
for s in range(3): rows+=json.load(open(f'{prefix}_shard{s}.json'))
DS=sorted(set(r['ds'] for r in rows)); conds=sorted(set(r['cond'] for r in rows))
methods=['exact','current_joint','loco_A','loco_soft_C','krum','dnc','dnc_full','oracle']
keys=set((r['ds'],r['seed'],r['dist'],r['cond'],r['method']) for r in rows)
expected=len(set((r['ds'],r['seed'],r['dist'],r['cond']) for r in rows))*8
print(mode,'rows',len(rows),'unique',len(keys),'expected',expected,'datasets',len(DS),DS,'conds',conds)
assert len(keys)==len(rows)==expected
def ds_mean(cond,dists,method,field='acc',dslist=None):
    out=[]
    for ds in (dslist or DS):
        vals=[r[field] for r in rows if r['ds']==ds and r['cond']==cond and r['dist'] in dists and r['method']==method]
        out.append(np.mean(vals)*100 if vals else np.nan)
    return np.array(out)
def paired(*arrs):
    m=np.ones(len(arrs[0]),bool)
    for a in arrs: m&=~np.isnan(a)
    return [a[m] for a in arrs]
def boot(diff,n=5000):
    rng=np.random.default_rng(20261217); idx=rng.integers(0,len(diff),(n,len(diff)))
    m=diff[idx].mean(1); return [float(np.percentile(m,2.5)),float(np.percentile(m,97.5))]
summary={}
for cond in conds:
    for dists,label in [(['iid'],'iid'),(['noniid'],'noniid'),(['severe'],'severe'),(['iid','noniid'],'iid+noniid')]:
        summary[f'{cond}|{label}']={m:[float(np.nanmean(ds_mean(cond,dists,m))),float(np.nanmean(ds_mean(cond,dists,m,'f1')))] for m in methods}
        print(cond,label,' '.join(f"{m}={summary[f'{cond}|{label}'][m][0]:.2f}/{summary[f'{cond}|{label}'][m][1]:.2f}" for m in methods))
crit={}
# loco_smart gain/closure iid+noniid + per dist
for dists,label in [(['iid','noniid'],'iid+noniid'),(['iid'],'iid'),(['noniid'],'noniid'),(['severe'],'severe')]:
    cur,A,orc=paired(ds_mean('loco_smart',dists,'current_joint'),ds_mean('loco_smart',dists,'loco_A'),ds_mean('loco_smart',dists,'oracle'))
    gain=A-cur; gap_cur=(orc-cur).mean(); gap_A=(orc-A).mean()
    crit[f'loco_smart_gain_{label}']=dict(gain=float(gain.mean()),ci=boot(gain),wins=int((gain>0).sum()),n=len(gain),
        oracle_gap_current=float(gap_cur),oracle_gap_A=float(gap_A),
        closure=float(gain.mean()/gap_cur) if gap_cur!=0 else None)
    print('loco_smart',label,crit[f'loco_smart_gain_{label}'])
if 'joint_smart' in conds:
    for dists,label in [(['iid','noniid'],'iid+noniid'),(['severe'],'severe')]:
        cur,A,orc=paired(ds_mean('joint_smart',dists,'current_joint'),ds_mean('joint_smart',dists,'loco_A'),ds_mean('joint_smart',dists,'oracle'))
        gain=A-cur
        crit[f'joint_smart_gain_{label}']=dict(gain=float(gain.mean()),ci=boot(gain),wins=int((gain>0).sum()),n=len(gain),
            oracle_gap_current=float((orc-cur).mean()),oracle_gap_A=float((orc-A).mean()))
        print('joint_smart',label,crit[f'joint_smart_gain_{label}'])
if 'honest' in conds:
    for dist,lim in [('iid',0.30),('noniid',0.30),('severe',0.50)]:
        _c,_a=paired(ds_mean('honest',[dist],'current_joint'),ds_mean('honest',[dist],'loco_A')); diff=_c-_a
        crit[f'honest_cost_{dist}']=dict(cost=float(diff.mean()),lim=lim,pass_=bool(diff.mean()<=lim),ci=boot(diff))
        print('honest cost',dist,crit[f'honest_cost_{dist}'])
# rates + chosen
rates={}; chosen={}
for cond in conds:
    ch=Counter()
    for dist in ('iid','noniid','severe'):
        hon_rej=hon_down=hon_n=mal_rej=mal_down=mal_n=0; mal_w=[]; hon_w=[]
        for r in rows:
            if r['method']!='loco_A' or r['cond']!=cond or r['dist']!=dist: continue
            if r.get('chosen'): ch[r['chosen']]+=1
            for i in range(10):
                if i in r['mal']:
                    mal_n+=1; mal_w.append(r['weights'][i])
                    if r['loco_action'][i]=='loco_reject': mal_rej+=1
                    if r['loco_action'][i]=='loco_downweight': mal_down+=1
                else:
                    hon_n+=1; hon_w.append(r['weights'][i])
                    if r['loco_action'][i]=='loco_reject': hon_rej+=1
                    if r['loco_action'][i]=='loco_downweight': hon_down+=1
        rates[f'{cond}|{dist}']=dict(hon_rej_rate=hon_rej/hon_n if hon_n else None,
            hon_down_rate=hon_down/hon_n if hon_n else None,hon_n=hon_n,
            mal_rej_rate=mal_rej/mal_n if mal_n else None,
            mal_down_rate=mal_down/mal_n if mal_n else None,mal_n=mal_n,
            mean_mal_weight=float(np.mean(mal_w)) if mal_w else None,
            mean_hon_weight=float(np.mean(hon_w)) if hon_w else None)
        print(cond,dist,rates[f'{cond}|{dist}'])
    chosen[cond]=dict(ch.most_common()); print(cond,'chosen',chosen[cond])
simdiff=[r['sim_final_wA_maxdiff'] for r in rows if r['method']=='loco_A' and r.get('sim_final_wA_maxdiff') is not None]
print('sim-final wA maxdiff max',max(simdiff) if simdiff else None,'n',len(simdiff))
# per-dataset loco_smart iid+noniid table
per_ds={}
for ds in DS:
    per_ds[ds]={m:float(ds_mean('loco_smart',['iid','noniid'],m,dslist=[ds])[0]) for m in methods}
    print('per_ds',ds,{k:round(v,2) for k,v in per_ds[ds].items()})
json.dump(dict(datasets=DS,conds=conds,summary=summary,crit=crit,rates=rates,chosen=chosen,
    per_ds_loco_smart_iidnoniid=per_ds,sim_final_maxdiff=(max(simdiff) if simdiff else None)),
    open(f'{prefix}_analysis.json','w'),indent=1)
