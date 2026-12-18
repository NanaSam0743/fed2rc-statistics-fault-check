"""Analyze LOCO Stage 1b. Frozen: protocol_loco_stage1b_frozen.md"""
import json, numpy as np
rows=[]
for s in range(3): rows+=json.load(open(f'loco_stage1b_shard{s}.json'))
print('rows',len(rows))
keys=set((r['ds'],r['seed'],r['dist'],r['cond'],r['method']) for r in rows)
print('unique',len(keys),'expected',24*5*3*4*10)
assert len(keys)==len(rows)==24*5*3*4*10
# identity vs stage1
s1={}
for s in range(3):
    for r in json.load(open(f'loco_stage1_shard{s}.json')):
        if r['method']=='loco_A': s1[(r['ds'],r['seed'],r['dist'],r['cond'])]=r
maxdw=maxde=maxdacc=0.0; mism=0; n=0
for r in rows:
    if r['method']!='loco_A': continue
    o=s1[(r['ds'],r['seed'],r['dist'],r['cond'])]; n+=1
    maxdacc=max(maxdacc,abs(r['acc']-o['acc']),abs(r['f1']-o['f1']))
    if r['eligible']!=o['eligible'] or r['hard']!=o['hard'] or r['mal']!=o['mal'] or r['chosen']!=o['chosen']: mism+=1
    for i in range(10):
        maxdw=max(maxdw,abs(r['existing_weights'][i]-o['existing_weights'][i]))
        if r['excess'][i] is not None and o['excess'][i] is not None:
            maxde=max(maxde,abs(r['excess'][i]-o['excess'][i]))
print(f'identity vs stage1 splits={n} max|dacc/f1|={maxdacc} max|dw|={maxdw} max|dexcess|={maxde} mismatches={mism}')
DS=sorted(set(r['ds'] for r in rows))
def ds_mean(cond,dists,method,field='acc'):
    return np.array([np.mean([r[field] for r in rows if r['ds']==ds and r['cond']==cond and r['dist'] in dists and r['method']==method])*100 for ds in DS])
def boot(diff):
    rng=np.random.default_rng(20261217); idx=rng.integers(0,len(diff),(5000,len(diff)))
    m=diff[idx].mean(1); return [float(np.percentile(m,2.5)),float(np.percentile(m,97.5))]
methods=['exact','current_joint','loco_A','loco_D','loco_E','loco_D_m0','krum','dnc','dnc_full','oracle']
summary={}
for cond in ('honest','joint_smart','labelflip','combined_smart'):
    for dists,label in [(['iid'],'iid'),(['noniid'],'noniid'),(['severe'],'severe'),(['iid','noniid'],'iid+noniid')]:
        summary[f'{cond}|{label}']={m:[float(ds_mean(cond,dists,m).mean()),float(ds_mean(cond,dists,m,'f1').mean())] for m in methods}
        print(cond,label,' '.join(f"{m}={summary[f'{cond}|{label}'][m][0]:.2f}/{summary[f'{cond}|{label}'][m][1]:.2f}" for m in methods))
def rates(arm):
    out={}
    for cond in ('honest','joint_smart','labelflip','combined_smart'):
        for dist in ('iid','noniid','severe'):
            hr=hd=hn=mr=md=mn=0; mw=[]
            for r in rows:
                if r['method']!=f'loco_{arm}' or r['cond']!=cond or r['dist']!=dist: continue
                acts=r[f'act_{arm}']
                for i in range(10):
                    if i in r['mal']:
                        mn+=1; mw.append(r['weights'][i])
                        mr+=acts[i]=='reject'; md+=acts[i]=='downweight'
                    else:
                        hn+=1; hr+=acts[i]=='reject'; hd+=acts[i]=='downweight'
            out[f'{cond}|{dist}']=dict(hon_rej=hr,hon_down=hd,hon_n=hn,hon_rej_rate=hr/hn,hon_down_rate=hd/hn,
                mal_rej=mr,mal_down=md,mal_n=mn,mal_rej_rate=mr/mn if mn else None,
                mal_down_rate=md/mn if mn else None,mean_mal_weight=float(np.mean(mw)) if mw else None)
            print(arm,cond,dist,out[f'{cond}|{dist}'])
    return out
ratesD,ratesE=rates('D'),rates('E')
def criteria(arm,rt):
    meth=f'loco_{arm}'; crit={}
    for dist,lim in [('iid',.30),('noniid',.30),('severe',.50)]:
        diff=ds_mean('honest',[dist],'current_joint')-ds_mean('honest',[dist],meth)
        crit[f'1_honest_cost_{dist}']=dict(value=float(diff.mean()),limit=lim,pass_=bool(diff.mean()<=lim),ci=boot(diff))
    cur=ds_mean('joint_smart',['iid','noniid'],'current_joint'); a=ds_mean('joint_smart',['iid','noniid'],meth); orc=ds_mean('joint_smart',['iid','noniid'],'oracle')
    gain=a-cur; closure=float(gain.mean()/(orc-cur).mean())
    crit['2_joint_gain']=dict(value=float(gain.mean()),limit=1.0,pass_=bool(gain.mean()>=1.0),ci=boot(gain),wins=int((gain>0).sum()))
    crit['2_oracle_closure']=dict(value=closure,limit=.5,pass_=bool(closure>=.5),oracle_gap=float((orc-cur).mean()))
    d=ds_mean('joint_smart',['severe'],meth)-ds_mean('joint_smart',['severe'],'current_joint')
    crit['3_severe_joint']=dict(value=float(d.mean()),limit=-.30,pass_=bool(d.mean()>=-.30),ci=boot(d))
    for dist,lim in [('iid',.03),('noniid',.03),('severe',.05)]:
        v=rt[f'honest|{dist}']['hon_rej_rate']
        crit[f'4_honest_reject_{dist}']=dict(value=v,limit=lim,pass_=bool(v<=lim))
    for cond in ('labelflip','combined_smart'):
        d=ds_mean(cond,['severe'],meth)-ds_mean(cond,['severe'],'current_joint')
        crit[f'5_continuity_severe_{cond}']=dict(value=float(d.mean()),limit=-.50,pass_=bool(d.mean()>=-.50),ci=boot(d))
    crit['ALL_PASS']=all(v['pass_'] for v in crit.values() if isinstance(v,dict))
    print(arm,json.dumps(crit,indent=1))
    return crit
critD=criteria('D',ratesD); critE=criteria('E',ratesE)
tl=[r['t_loco_split'] for r in rows if r['method']=='loco_D']
print(f"time/split mean {np.mean(tl):.3f} per-client {np.mean(tl)/10:.3f}")
json.dump(dict(summary=summary,critD=critD,critE=critE,ratesD=ratesD,ratesE=ratesE,
  identity=dict(splits=n,maxdacc=maxdacc,maxdw=maxdw,maxde=maxde,mismatches=mism),
  time_mean=float(np.mean(tl))),open('loco_stage1b_analysis.json','w'),indent=1)
