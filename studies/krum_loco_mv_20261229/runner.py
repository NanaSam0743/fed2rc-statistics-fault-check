#!/usr/bin/env python3
"""LOCO multivariate IID labelflip vs Krum pilot. Preregistered 2026-12-29.
Usage: runner.py <shard> <nsh>  (datasets split by index)"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
CODE=os.path.abspath(os.path.join(HERE,'..','..','..','files','fed2rc-code-package','code'))
sys.path.insert(0,CODE)
os.chdir(CODE)
import run as R, run4 as R4, run5 as R5, run8_joint as R8
import run13_mv as R13, run14_loco_stage23 as R14
import validate as VAL
from sklearn.metrics import accuracy_score

R13.DATA_DIR=os.path.join(HERE,'mv_data')
DS=[d for d in R13.DS if d not in ('Handwriting','Cricket')]
SEEDS=[130,131,132]; N=10; K=924

def acc_of(cl,w,Zt,yt,C):
    A,B=R.agg(cl,np.asarray(w,float),C_expected=C)
    return float(accuracy_score(yt,R4.solve_pred(A,B,Zt,C_expected=C)))

def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2])
    cpu0=time.process_time(); t0=time.time()
    urls={d['dataset']:d for d in json.load(open(R13.URLS_PATH))['datasets']}
    tol=json.load(open(R13.TOL_PATH))
    rows=[]; failures=[]
    for di,d in enumerate(DS):
        if di%nsh!=shard: continue
        try:
            X,y,Xt,yt,C,meta=R13.load_dataset(d,urls)
        except Exception as e:
            failures.append(dict(ds=d,type='load',reason=repr(e))); print('LOAD-FAIL',d,e,flush=True); continue
        print('loaded',d,meta['n_train'],meta['n_test'],'C',C,flush=True)
        for seed in SEEDS:
            try:
                idx=R4.partition(y,N,None,np.random.default_rng(5000+seed*10+0),5)
            except RuntimeError as e:
                failures.append(dict(ds=d,seed=seed,type='partition',reason=str(e)))
                print('PARTITION-FAIL',d,seed,flush=True); continue
            Z,Zt,_=R13.features_mv(X,Xt,idx,seed)
            base=R.stats(Z,y,idx,C)
            base_feas=[R5.feas_psd(c,C_expected=C) for c in base]
            base_joint=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
            for kind,frac in [('honest',0.0),('labelflip',0.2)]:
                mal=[]
                if frac:
                    r=np.random.default_rng(6000+seed*100+int(frac*100)+N)
                    mal=sorted(r.choice(N,round(frac*N),replace=False).tolist())
                    r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                    cl,_meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                else:
                    cl=base
                feas=list(base_feas); jst=list(base_joint)
                for i in mal:
                    feas[i]=R5.feas_psd(cl[i],C_expected=C)
                    jst[i]=R8.joint_stats(cl[i][0],cl[i][1],base[i][3],C_expected=C)
                dv=R14.defence_weights(cl,feas,jst,tol,base,C_expected=C)
                meths=R4.get_methods(cl,mal,full=False,extra=False,C_expected=C)
                w_or=np.array([0.0 if i in mal else 1.0 for i in range(N)])
                accs={}
                accs['exact']=acc_of(cl,np.ones(N),Zt,yt,C)
                accs['base_joint']=acc_of(cl,dv['w'],Zt,yt,C)
                accs['loco']=acc_of(cl,dv['wA'],Zt,yt,C)
                accs['oracle']=acc_of(cl,w_or,Zt,yt,C)
                (A,B),wk,_,_=meths['krum']
                accs['krum']=float(accuracy_score(yt,R4.solve_pred(A,B,Zt,C_expected=C)))
                rows.append(dict(ds=d,seed=seed,cond=kind,C=C,mal=mal,acc=accs,
                                 w_joint=np.asarray(dv['w'],float).tolist(),
                                 w_loco=np.asarray(dv['wA'],float).tolist(),
                                 w_krum=np.asarray(wk,float).tolist(),
                                 loco_act={str(k):v for k,v in dv['act'].items()}))
                print(d,seed,kind,{k:round(v*100,2) for k,v in accs.items()},
                      'cpu',round(time.process_time()-cpu0),flush=True)
        json.dump(dict(rows=rows,failures=failures,cpu_s=time.process_time()-cpu0,
                       wall_s=time.time()-t0,shard=shard),
                  open(os.path.join(HERE,f'result_shard{shard}.json'),'w'),indent=1)
    print('DONE shard',shard,'rows',len(rows),'failures',len(failures),
          'cpu',round(time.process_time()-cpu0,1),'wall',round(time.time()-t0,1),flush=True)

if __name__=='__main__':
    main()
