"""LOCO diagnostic Stage 1. Frozen: protocol_loco_diagnostic_frozen.md"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np, json, sys, time, resource
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
import validate as VAL
K=924

def _valid_eligible(cl, base, eligible, weights, K_expected=None, C_expected=None):
    # Phase 1.1: step-0 validation before LOCO scoring/aggregation.
    # Invalid clients are excluded from eligibility (fail-closed).
    # Phase 1.1.2: clients and base reference counts are snapshotted
    # (exact validated data is scored, priority 6), weights are parsed
    # strictly (priority 3; negative/non-finite/masked eligible
    # clients are excluded), and duplicate eligible IDs are
    # de-duplicated deterministically (priority 4).  Returns
    # (eligible, C_expected, cl_snapshot, base_counts_snapshot, weights).
    cl=VAL.snapshot_federation(cl)
    base=VAL.snapshot_federation(base)
    C_expected=VAL.require_trusted_C(C_expected)  # trusted config/metadata only
    Kx=K if K_expected is None else K_expected
    results=VAL.validate_federation(cl,Kx,C_expected)
    w,mask=VAL.parse_weights(weights,len(cl))
    out=[]; seen=set()
    for i in eligible:
        if i in seen: continue
        seen.add(i)
        if not (0<=i<len(cl)) or i>=len(base) or not results[i]['accepted']: continue
        if mask is not None and mask[i]: continue
        if not np.isfinite(w[i]) or w[i]<0: continue
        try: bcnt=base[i][3]
        except Exception: continue
        if not VAL.validate_arrays(cl[i][0],cl[i][1],bcnt,Kx,C_expected,
                client_id=i)['accepted']: continue
        out.append(i)
    base_counts=[base[i][3] if isinstance(base[i],list) and len(base[i])==4 else None
                 for i in range(len(base))]
    return out, C_expected, cl, base_counts, w

def loco_scores(cl, base, eligible, weights, K_expected=None, C_expected=None):
    # returns {i: (mse, excess)} for eligible i
    eligible,C_expected,cl,base_counts,weights=_valid_eligible(
        cl,base,eligible,weights,K_expected,C_expected)
    Kx=K if K_expected is None else K_expected
    if len(eligible)<2: return {}
    L={}
    for i in eligible:
        # Phase 1.1.1/1.1.2: overflow- and dimension-checked weighted
        # sum over snapshotted validated peers only.
        A,B=VAL.checked_weighted_sum(
            [(j,float(weights[j]),np.asarray(cl[j][0],float),np.asarray(cl[j][1],float))
             for j in eligible if j!=i and weights[j]>0],
            K_expected=Kx,C_expected=C_expected)
        VAL.require_valid_aggregate(A,B,K_expected=Kx,C_expected=C_expected)
        A=(A+A.T)/2
        try: W=np.linalg.solve(A+np.eye(A.shape[0]),B)
        except np.linalg.LinAlgError: W=np.linalg.lstsq(A+np.eye(A.shape[0]),B,rcond=None)[0]
        Ai=np.asarray(cl[i][0],float); Bi=np.asarray(cl[i][1],float)
        cnt=np.asarray(base_counts[i],float)
        L[i]=np.einsum('kc,kc->c',W,Ai@W)-2*np.einsum('kc,kc->c',W,Bi)+cnt
    C=C_expected; E=np.full(C,np.nan)
    for c in range(C):
        num=den=0.0
        for j in eligible:
            cnt=np.asarray(base_counts[j],float)
            if cnt[c]>0: num+=L[j][c]; den+=cnt[c]   # count-weighted mean of L_jc/n_jc
        if den>0: E[c]=num/den
    out={}
    for i in eligible:
        cnt=np.asarray(base_counts[i],float); n=cnt.sum(); pos=cnt>0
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
            base_feas=[R5.feas_psd(c,C_expected=C) for c in base]
            base_joint=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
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
                    for i in mal: feas[i]=R5.feas_psd(cl[i],C_expected=C)
                jst=list(base_joint)
                for i in mal: jst[i]=R8.joint_stats(cl[i][0],cl[i][1],base[i][3],C_expected=C)
                jfl=[R8.flags(s,tol) for s in jst]
                feas_j=[VAL.combine_bound_feas_joint(feas[i],jst[i],jfl[i],cl[i],base[i][3],K,C) for i in range(10)]
                hard=R6.feas_reasons(feas_j)
                eligible=[i for i in range(10) if not hard[i]]
                w,rs,_,_=R6.combined_w(cl,feas_j,C_expected=C)
                t=time.time()
                prim=loco_scores(cl,base,eligible,np.asarray(w,float),C_expected=C)
                unwt=loco_scores(cl,base,eligible,np.ones(10),C_expected=C)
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
