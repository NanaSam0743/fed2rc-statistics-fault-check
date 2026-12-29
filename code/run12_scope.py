"""Joint scope test. Frozen: protocol_scope_joint_frozen.md"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np,json,sys,time,resource
import run as R,run4 as R4,run5 as R5,run6 as R6,run7 as R7,run8_joint as R8
import validate as VAL
from common import load,DS
from sklearn.metrics import accuracy_score,f1_score
def dump(o,p):
    with open(p+'.tmp','w') as f: json.dump(o,f)
    os.replace(p+'.tmp',p)
def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
    tol=json.load(open('joint_tolerances_locked.json'))
    path=f'results12_scope_shard{shard}.json'
    rows=json.load(open(path)) if os.path.exists(path) else []
    done=set(r['ds'] for r in rows); print('resume',sorted(done),flush=True)
    big=['Crop','ElectricDevices','FordA','FordB']
    for di,d in enumerate(DS):
        if di%nsh!=shard or d in done: continue
        X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
        for seed in range(3):
            for N in ([20,50,100] if d in big else [20,50]):
                for dc,(dist,beta,minn) in enumerate([('iid',None,5 if N>20 else 10),('noniid',.5 if N==20 else 2.0,10 if N==20 else 5)]):
                    idx=R4.partition(y,N,beta,np.random.default_rng(8000+seed*100+N+dc),minn)
                    Z,Zt,_=R7.features_model(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
                    base_feas=[R5.feas_psd(c,C_expected=C) for c in base]
                    base_joint=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
                    for kind,frac in [('honest',0),('labelflip',.2),('A_rank1',.2),('scale',.2)]:
                        mal=[]
                        if frac:
                            r=np.random.default_rng(6000+seed*100+int(frac*100)+N); mal=sorted(r.choice(N,round(frac*N),replace=False).tolist())
                        feas=list(base_feas); meta={}
                        if kind=='honest': cl=base
                        else:
                            r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                            cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                            for i in mal: feas[i]=R5.feas_psd(cl[i],C_expected=C)
                        jst=list(base_joint)
                        for i in mal: jst[i]=R8.joint_stats(cl[i][0],cl[i][1],base[i][3],C_expected=C)
                        jfl=[R8.flags(s,tol) for s in jst]
                        feas_j=[VAL.combine_bound_feas_joint(feas[i],jst[i],jfl[i],cl[i],base[i][3],924,C) for i in range(N)]
                        meths=R4.get_methods(cl,mal,full=False,extra=False,C_expected=C); meths.pop('ours',None)
                        for nm,fl in [('combined',feas),('combined_joint',feas_j)]:
                            t=time.time(); w,rs,_,_=R6.combined_w(cl,fl,C_expected=C); meths[nm]=(R.agg(cl,w,C_expected=C),w,rs,time.time()-t)
                        for meth in ['exact','combined','combined_joint','krum','dnc','oracle']:
                            (A,B),w,reasons,ta=meths[meth]
                            try:
                                pred=R4.solve_pred(A,B,Zt,C_expected=C)
                                _acc=float(accuracy_score(yt,pred)); _f1=float(f1_score(yt,pred,average='macro',zero_division=0)); _fail=None
                            except Exception as exc:
                                _acc=_f1=None
                                _fail=(reasons.get('baseline_failure') if isinstance(reasons,dict) else None) or VAL.failure_record(exc)
                            _row=dict(ds=d,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,
                                acc=_acc,f1=_f1,
                                mal=list(mal),weights=np.asarray(w,float).tolist(),t_agg=ta,
                                joint_flags=jfl if meth=='combined_joint' else None)
                            if _fail: _row['failure']=_fail
                            rows.append(_row)
                    print(d,seed,N,dist,round(time.time()-t0),flush=True)
        dump(rows,path); print('checkpoint',d,len(rows),round(time.time()-t0),flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0,shard=shard),f'scope_times_shard{shard}.json')
    print('DONE',shard,len(rows),round(time.time()-t0),flush=True)
if __name__=='__main__': main()
