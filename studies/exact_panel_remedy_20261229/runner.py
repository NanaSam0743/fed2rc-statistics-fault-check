#!/usr/bin/env python3
import os
for v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(v,'1')
import fcntl, hashlib, json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); P2=os.path.dirname(HERE)
GOAL=os.path.dirname(P2)
sys.path.insert(0,os.path.join(P2,'pbss_confirmatory_20261228'))
sys.path.insert(0,os.path.join(GOAL,'code'))
import confirmatory as cf
cf.TOL=1e-6  # amendment: float32 submitted stats, honest rel up to 7.3e-8
import run as R, run4 as R4, run5 as R5, run6 as R6
CAP=4000.0; SPENT0=28.0
DS_CONF="Adiac AllGestureWiimoteX AllGestureWiimoteY AllGestureWiimoteZ Computers CricketX CricketY CricketZ EOGHorizontalSignal EOGVerticalSignal Earthquakes LargeKitchenAppliances MedicalImages MiddlePhalanxTW RefrigerationDevices ScreenType SemgHandGenderCh2 SmallKitchenAppliances SyntheticControl WordSynonyms Yoga".split()
FRESH="Adiac CricketZ FiftyWords InlineSkate MedicalImages SwedishLeaf UWaveGestureLibraryY Crop".split()
MANY="PigAirwayPressure PigArtPressure PigCVP GestureMidAirD1".split()
DISTS={'iid':(0,None),'noniid':(1,0.5),'severe':(2,0.1)}

def tasks():
    t=[]
    for ds in DS_CONF:
        for dist in ('iid','severe'): t.append(dict(arm='B_live_exact',ds=ds,seed=0,dist=dist,cond='combined_smart'))
    for ds in FRESH:
        for dist in ('iid','severe'): t.append(dict(arm='C_fresh',ds=ds,seed=160,dist=dist,cond='combined_smart'))
    for ds in MANY:
        for seed in range(3):
            for cond in ('honest','labelflip'): t.append(dict(arm='D_severe_loco',ds=ds,seed=seed,dist='severe',cond=cond))
    for ds in FRESH:
        for seed in (161,162):
            for dist in ('iid','severe'): t.append(dict(arm='E_floor',ds=ds,seed=seed,dist=dist,cond='labelflip'))
    return t

def ledger_add(cpu):
    path=os.path.join(HERE,'budget_ledger.json')
    with open(path+'.lock','a+') as lk:
        fcntl.flock(lk,fcntl.LOCK_EX)
        cur=json.load(open(path)) if os.path.exists(path) else dict(spent=SPENT0,tasks=0)
        cur['spent']+=cpu; cur['tasks']+=1
        json.dump(cur,open(path,'w')); return cur['spent']

def ledger_spent():
    path=os.path.join(HERE,'budget_ledger.json')
    return json.load(open(path))['spent'] if os.path.exists(path) else SPENT0

def acc(cl,w,prep):
    A,B=R.agg_undefended_baseline(cl,np.asarray(w,float),baseline_name='arm')
    pred=R4.solve_pred(A,B,prep['Zt'],C_expected=prep['C'])
    return float(np.mean(pred==prep['yt']))

def run_task(task):
    cpu0=time.process_time(); dc,beta=DISTS[task['dist']]
    prep=cf.prepare(task['ds'],task['seed'],dc,task['dist'],beta)
    if 'failure' in prep:
        return dict(task=task,attempted=False,failure=prep['failure'],cpu_s=time.process_time()-cpu0)
    C=prep['C']; mal=prep['mal'] if task['cond']!='honest' else []
    base=R.stats(prep['Z'],prep['y'],prep['idx'],C)
    base_feas=[R5.feas_psd(c,C_expected=C) for c in base]
    meta={}
    if task['cond']=='combined_smart':
        cl,feas,meta=R6.combined_smart(base,mal,prep['Z'],prep['y'],prep['idx'],C,base_feas)
    elif task['cond']=='labelflip':
        rng=np.random.default_rng(7000+task['seed']*1000+200+R4.KC['labelflip'])
        cl,meta=R4.attack(base,mal,'labelflip',prep['Z'],prep['y'],prep['idx'],C,rng)
        feas=list(base_feas)
        for i in mal: feas[i]=R5.feas_psd(cl[i],C_expected=C)
    else:
        cl,feas=base,base_feas
    # PBSS committed records + verification
    committed=[]; ver=[]
    for i in range(10):
        Zi=prep['Z'][prep['idx'][i]]; yi=prep['y'][prep['idx'][i]]
        salt=hashlib.sha256(f"{task['ds']}|{task['seed']}|{task['dist']}|{i}".encode()).digest()
        root=cf.manifest(Zi,yi,prep['idx'][i],salt)
        committed.append((Zi,yi,prep['idx'][i],salt,root))
        ver.append(cf.verify(cl[i],Zi,yi,prep['idx'][i],salt,root,C))
    w_rem=np.array([1.0 if v[0] else 0.0 for v in ver])
    out=dict(task=task,attempted=True,mal=mal,chosen=meta.get('chosen'),
             verify=[dict(accept=bool(v[0]),rel=float(v[1])) for v in ver],
             acc_exact=acc(cl,np.ones(10),prep),acc_remedy=acc(cl,w_rem,prep),
             w_remedy=w_rem.tolist())
    if task['arm'] in ('B_live_exact','C_fresh'):
        w,rs,sc,zs=R6.combined_w(cl,feas,C_expected=C)
        out['acc_stat']=acc(cl,w,prep); out['w_stat']=np.asarray(w,float).tolist()
    else:
        tol=json.load(open(os.path.join(GOAL,'code/joint_tolerances_locked.json')))
        w=cf.c0_weights(cl,base,prep,tol,mal)
        out['acc_stat']=acc(cl,w,prep); out['w_stat']=np.asarray(w,float).tolist()
        if task['arm']=='E_floor':
            elig=np.array([i not in mal or True for i in range(10)])
            # eligible = statistical weight >0 or honest; use w>0 as eligible proxy frozen here
            old=np.where(w>0,np.maximum(w,0.25),0.0)
            rng=np.random.default_rng(99000+task['seed']*10+dc)
            verified=sorted(rng.choice(10,5,replace=False).tolist())
            va=old.copy()
            for i in verified: va[i]=w_rem[i]
            out['verified']=verified
            out['acc_hard']=out['acc_stat']; out['acc_old_floor']=acc(cl,old,prep)
            out['acc_verif_floor']=acc(cl,va,prep)
    out['cpu_s']=time.process_time()-cpu0
    return out

def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2])
    os.makedirs(os.path.join(HERE,'tasks'),exist_ok=True)
    for n,task in enumerate(tasks()):
        if n%nsh!=shard: continue
        name=f"{task['arm']}__{task['ds']}__{task['seed']}__{task['dist']}__{task['cond']}.json"
        path=os.path.join(HERE,'tasks',name)
        if os.path.exists(path): continue
        if ledger_spent()>CAP-60:
            json.dump(dict(task=task,attempted=False,failure='cap-stop',cpu_s=0),open(path,'w')); continue
        try: res=run_task(task)
        except Exception as e: res=dict(task=task,attempted=False,failure=f"{type(e).__name__}: {e}",cpu_s=0)
        json.dump(res,open(path,'w'))
        print(name,res.get('attempted'),round(res.get('cpu_s',0),1),'ledger',round(ledger_add(res.get('cpu_s',0)),1),flush=True)
if __name__=='__main__': main()
