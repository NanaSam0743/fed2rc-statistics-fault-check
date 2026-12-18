"""LOCO diagnostic Stage 1. Frozen: protocol_loco_diagnostic_frozen.md"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np, json, sys, time, resource
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
K=924

def loco_scores(cl, base, eligible, weights):
    # returns {i: (mse, excess)} for eligible i
    if len(eligible)<2: return {}
    L={}
    for i in eligible:
        A=sum(weights[j]*np.asarray(cl[j][0],float) for j in eligible if j!=i)
        B=sum(weights[j]*np.asarray(cl[j][1],float) for j in eligible if j!=i)
        A=(A+A.T)/2
        try: W=np.linalg.solve(A+np.eye(K),B)
        except np.linalg.LinAlgError: W=np.linalg.lstsq(A+np.eye(K),B,rcond=None)[0]
        Ai=np.asarray(cl[i][0],float); Bi=np.asarray(cl[i][1],float)
        cnt=np.asarray(base[i][3],float)
        L[i]=np.einsum('kc,kc->c',W,Ai@W)-2*np.einsum('kc,kc->c',W,Bi)+cnt
    C=len(np.asarray(base[0][3],float)); E=np.full(C,np.nan)
    for c in range(C):
        num=den=0.0
        for j in eligible:
            cnt=np.asarray(base[j][3],float)
            if cnt[c]>0: num+=L[j][c]; den+=cnt[c]   # count-weighted mean of L_jc/n_jc
        if den>0: E[c]=num/den
    out={}
    for i in eligible:
        cnt=np.asarray(base[i][3],float); n=cnt.sum(); pos=cnt>0
        out[i]=(float(L[i].sum()/n), float((L[i][pos]-cnt[pos]*E[pos]).sum()/n))
    return out

def dump(o,p):
    with open(p+'.tmp','w') as f: json.dump(o,f)
    os.replace(p+'.tmp',p)

def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
    tol=json.load(open('joint_tolerances_locked.json'))
    path=f'loco_diag_shard{shard}.json'
    rows=json.load(open(path)) if os.path.exists(path) else []
    done=set(r['ds'] for r in rows); print('resume',sorted(done),flush=True)
    for di,d in enumerate(R4.DS2):
        if di%nsh!=shard or d in done: continue
        for seed,dc,dist,idx,Z,Zt,base,y,yt,C in R8.splits(d):
            base_feas=[R5.feas_psd(c) for c in base]
            base_joint=[R8.joint_stats(c[0],c[1],c[3]) for c in base]
            for kind in ('honest','labelflip','combined_smart','joint_smart'):
                mal=[]
                if kind!='honest':
                    r=np.random.default_rng(6000+seed*100+20+10); mal=sorted(r.choice(10,2,replace=False).tolist())
                feas=list(base_feas); meta={}
                if kind=='honest': cl=base
                elif kind=='combined_smart': cl,feas,meta=R6.combined_smart(base,mal,Z,y,idx,C,base_feas)
                elif kind=='joint_smart': cl,feas,meta=R9.joint_smart(base,mal,Z,y,idx,C,base_feas,base_joint,tol,seed,dc)
                else:
                    r=np.random.default_rng(7000+seed*1000+20*10+R4.KC[kind])
                    cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                    for i in mal: feas[i]=R5.feas_psd(cl[i])
                jst=list(base_joint)
                for i in mal: jst[i]=R8.joint_stats(cl[i][0],cl[i][1],base[i][3])
                jfl=[R8.flags(s,tol) for s in jst]
                feas_j=[(list(feas[i][0])+jfl[i],feas[i][1]) for i in range(10)]
                hard=R6.feas_reasons(feas_j)
                eligible=[i for i in range(10) if not hard[i]]
                w,rs,_,_=R6.combined_w(cl,feas_j)
                t=time.time()
                prim=loco_scores(cl,base,eligible,np.asarray(w,float))
                unwt=loco_scores(cl,base,eligible,np.ones(10))
                tloco=time.time()-t
                for i in range(10):
                    rows.append(dict(ds=d,seed=seed,dist=dist,cond=kind,client=i,mal=bool(i in mal),
                        eligible=bool(i in eligible),hard=hard[i],weight=float(w[i]),
                        chosen=meta.get('chosen'),n=float(np.asarray(base[i][3],float).sum()),
                        mse=prim.get(i,(None,None))[0],excess=prim.get(i,(None,None))[1],
                        mse_unwt=unwt.get(i,(None,None))[0],excess_unwt=unwt.get(i,(None,None))[1],
                        t_loco_split=tloco))
            print(d,seed,dist,round(time.time()-t0),flush=True)
        dump(rows,path); print('checkpoint',d,len(rows),round(time.time()-t0),flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0,shard=shard),
         f'loco_diag_times_shard{shard}.json')
    print('DONE',shard,len(rows),round(time.time()-t0),flush=True)

if __name__=='__main__': main()
