"""Analyze LOCO Stage 1. Frozen: protocol_loco_stage1_frozen.md"""
import json, numpy as np
from collections import defaultdict

rows=[]
for s in range(3): rows+=json.load(open(f'loco_stage1_shard{s}.json'))
print('rows',len(rows))
# completeness
keys=set((r['ds'],r['seed'],r['dist'],r['cond'],r['method']) for r in rows)
print('unique cells',len(keys),'expected',24*5*3*4*8)
assert len(keys)==len(rows)==24*5*3*4*8

# identity vs diagnostic (use loco_A rows, one per split-cond)
diag={}
for s in range(3):
    for r in json.load(open(f'loco_diag_shard{s}.json')):
        diag[(r['ds'],r['seed'],r['dist'],r['cond'],r['client'])]=r
maxdw=maxde=0.0; elig_mismatch=0; ncomp=0
for r in rows:
    if r['method']!='loco_A': continue
    for i in range(10):
        d=diag[(r['ds'],r['seed'],r['dist'],r['cond'],i)]; ncomp+=1
        maxdw=max(maxdw,abs(r['existing_weights'][i]-d['weight']))
        if r['eligible'][i]!=d['eligible']: elig_mismatch+=1
        if r['excess'][i] is not None and d['excess'] is not None:
            maxde=max(maxde,abs(r['excess'][i]-d['excess']))
print(f'identity vs diagnostic: cells={ncomp} max|dweight|={maxdw} max|dexcess|={maxde} elig_mismatch={elig_mismatch}')

DS=sorted(set(r['ds'] for r in rows))
def ds_mean(cond,dists,method,field='acc'):
    """per-dataset mean over seeds and dists -> array over DS (points)"""
    out=[]
    for ds in DS:
        vals=[r[field] for r in rows if r['ds']==ds and r['cond']==cond and r['dist'] in dists and r['method']==method]
        out.append(np.mean(vals)*100)
    return np.array(out)

def boot_ci(diff,n=5000):
    rng=np.random.default_rng(20261217); idx=rng.integers(0,len(diff),(n,len(diff)))
    means=diff[idx].mean(1); return float(np.percentile(means,2.5)),float(np.percentile(means,97.5))

methods=['exact','current_joint','loco_A','loco_soft_C','krum','dnc','dnc_full','oracle']
summary={}
for cond in ('honest','joint_smart','labelflip','combined_smart'):
    for dists,label in [(['iid'],'iid'),(['noniid'],'noniid'),(['severe'],'severe'),(['iid','noniid'],'iid+noniid')]:
        summary[(cond,label)]={m:(float(ds_mean(cond,dists,m).mean()),float(ds_mean(cond,dists,m,'f1').mean())) for m in methods}
        print(cond,label,' '.join(f"{m}={summary[(cond,label)][m][0]:.2f}/{summary[(cond,label)][m][1]:.2f}" for m in methods))

# kill criteria
print('\nKILL CRITERIA')
crit={}
for dist,lim in [('iid',0.30),('noniid',0.30),('severe',0.50)]:
    diff=ds_mean('honest',[dist],'current_joint')-ds_mean('honest',[dist],'loco_A')
    crit[f'honest_cost_{dist}']=(float(diff.mean()),lim,bool(diff.mean()<=lim),boot_ci(diff))
    print(f"1 honest cost {dist}: {diff.mean():.3f} <= {lim} ? {diff.mean()<=lim} CI{boot_ci(diff)}")
cur=ds_mean('joint_smart',['iid','noniid'],'current_joint'); A=ds_mean('joint_smart',['iid','noniid'],'loco_A'); orc=ds_mean('joint_smart',['iid','noniid'],'oracle')
gain=A-cur; closure=float(gain.mean()/(orc-cur).mean()) if (orc-cur).mean()!=0 else float('nan')
crit['joint_gain']=(float(gain.mean()),2.00,bool(gain.mean()>=2.00),boot_ci(gain),int((gain>0).sum()))
crit['oracle_closure']=(closure,0.50,bool(closure>=0.50))
print(f"2 joint iid+noniid gain {gain.mean():.3f} >=2 ? {gain.mean()>=2} CI{boot_ci(gain)} wins {(gain>0).sum()}/24; oracle gap {(orc-cur).mean():.3f} closure {closure:.3f} >=0.5 ? {closure>=0.5}")
curS=ds_mean('joint_smart',['severe'],'current_joint'); AS=ds_mean('joint_smart',['severe'],'loco_A'); dS=AS-curS
crit['severe_joint']=(float(dS.mean()),-0.30,bool(dS.mean()>=-0.30),boot_ci(dS))
print(f"3 joint severe A-current {dS.mean():.3f} >= -0.30 ? {dS.mean()>=-0.30} CI{boot_ci(dS)}")
# honest reject rates
rates={}
for cond in ('honest','joint_smart','labelflip','combined_smart'):
    for dist in ('iid','noniid','severe'):
        hon_rej=hon_down=hon_n=mal_rej=mal_down=mal_n=0; mal_w=[]
        seen=set()
        for r in rows:
            if r['method']!='loco_A' or r['cond']!=cond or r['dist']!=dist: continue
            for i in range(10):
                if i in r['mal']:
                    mal_n+=1; mal_w.append(r['weights'][i])
                    if r['loco_action'][i]=='loco_reject': mal_rej+=1
                    if r['loco_action'][i]=='loco_downweight': mal_down+=1
                else:
                    hon_n+=1
                    if r['loco_action'][i]=='loco_reject': hon_rej+=1
                    if r['loco_action'][i]=='loco_downweight': hon_down+=1
        rates[(cond,dist)]=dict(hon_rej=hon_rej,hon_down=hon_down,hon_n=hon_n,
            hon_rej_rate=hon_rej/hon_n if hon_n else None,hon_down_rate=hon_down/hon_n if hon_n else None,
            mal_rej=mal_rej,mal_down=mal_down,mal_n=mal_n,
            mal_rej_rate=mal_rej/mal_n if mal_n else None,mal_down_rate=mal_down/mal_n if mal_n else None,
            mean_mal_weight=float(np.mean(mal_w)) if mal_w else None)
        print(cond,dist,rates[(cond,dist)])
for dist,lim in [('iid',0.03),('noniid',0.03),('severe',0.05)]:
    rr=rates[('honest',dist)]['hon_rej_rate']; crit[f'honest_reject_{dist}']=(rr,lim,bool(rr<=lim))
    print(f"4 honest reject {dist}: {rr:.4f} <= {lim} ? {rr<=lim}")
allpass=all(v[2] for v in crit.values())
print('ALL PASS',allpass)
tl=[r['t_loco_split'] for r in rows if r['method']=='loco_A']
print(f"loco time/split mean {np.mean(tl):.3f}s median {np.median(tl):.3f} per-client {np.mean(tl)/10:.3f}s")
json.dump(dict(summary={f'{k[0]}|{k[1]}':v for k,v in summary.items()},
    crit={k:[str(x) for x in v] for k,v in crit.items()},allpass=allpass,
    rates={f'{k[0]}|{k[1]}':v for k,v in rates.items()},
    identity=dict(maxdw=maxdw,maxde=maxde,elig_mismatch=elig_mismatch,cells=ncomp),
    loco_time_mean=float(np.mean(tl))),open('loco_stage1_analysis.json','w'),indent=1)
