"""LOCO Stage 1 rule test. Frozen: protocol_loco_stage1_frozen.md"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np, json, sys, time, resource, math
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
from run10_loco_diag import loco_scores
import validate as VAL
from sklearn.metrics import accuracy_score, f1_score

def loco_weights(scores, eligible, w_existing):
    """Returns (wA, wC, z dict, loco_action dict). Frozen rule."""
    # Strict weight parsing (priority 3): no string/bool/complex
    # coercion; masked/non-finite/negative entries fail closed to 0.
    _w,_mask=VAL.parse_weights(w_existing,len(w_existing))
    _w=np.where(np.isfinite(_w)&(_w>0),_w,0.0)
    if _mask is not None: _w=np.where(_mask,0.0,_w)
    w_existing=_w; wA=_w.copy(); wC=_w.copy()
    z={}; act={}
    # Phase 1.1.1: eligibility is immutable -- non-eligible and
    # unscored (e.g. validation-rejected) clients stay at exactly 0;
    # LOCO scoring can only downweight eligible clients, never restore.
    _elig={i for i in eligible if i in scores and 0<=i<len(wA)}
    for i in range(len(wA)):
        if i not in _elig: wA[i]=0.0; wC[i]=0.0
    eligible=[i for i in eligible if i in _elig]
    if len(eligible)>=5:
        s=np.array([scores[i][1] for i in eligible],float)
        m=np.median(s); mad=np.median(np.abs(s-m))*1.4826
        if mad>1e-12:
            for i in eligible:
                zi=float((scores[i][1]-m)/mad); z[i]=zi
                if zi>5: lw=0.0; act[i]='loco_reject'
                elif zi>3: lw=3.0/zi; act[i]='loco_downweight'
                else: lw=1.0; act[i]='loco_keep'
                wA[i]=min(w_existing[i],lw)
                wC[i]=min(w_existing[i],1.0/(1.0+math.exp(zi-3.0)))
    return wA,wC,z,act

def dump(o,p):
    with open(p+'.tmp','w') as f: json.dump(o,f)
    os.replace(p+'.tmp',p)

def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
    tol=json.load(open('joint_tolerances_locked.json'))
    path=f'loco_stage1_shard{shard}.json'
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
                feas_j=[VAL.combine_bound_feas_joint(feas[i],jst[i],jfl[i],cl[i],base[i][3],924,C) for i in range(10)]
                hard=R6.feas_reasons(feas_j)
                eligible=[i for i in range(10) if not hard[i]]
                w,rs,_,_=R6.combined_w(cl,feas_j,C_expected=C)
                t=time.time()
                prim=loco_scores(cl,base,eligible,np.asarray(w,float),C_expected=C)
                wA,wC,zs,act=loco_weights(prim,eligible,np.asarray(w,float))
                tloco=time.time()-t
                meths=R4.get_methods(cl,mal,full=True,extra=False,C_expected=C); meths.pop('ours',None)
                meths['current_joint']=(R.agg(cl,w,C_expected=C),np.asarray(w,float),rs,0)
                meths['loco_A']=(R.agg(cl,wA,C_expected=C),wA,None,tloco)
                meths['loco_soft_C']=(R.agg(cl,wC,C_expected=C),wC,None,tloco)
                for meth,((A,B),mw,_rs,_) in meths.items():
                    try:
                        pred=R4.solve_pred(A,B,Zt,C_expected=C)
                        _acc=float(accuracy_score(yt,pred)); _f1=float(f1_score(yt,pred,average='macro',zero_division=0)); _fail=None
                    except Exception as exc:
                        _acc=_f1=None
                        _fail=(_rs.get('baseline_failure') if isinstance(_rs,dict) else None) or VAL.failure_record(exc)
                    _row=dict(ds=d,seed=seed,dist=dist,cond=kind,method=meth,
                        acc=_acc,f1=_f1,
                        mal=list(mal),weights=np.asarray(mw,float).tolist(),
                        chosen=meta.get('chosen'),t_loco_split=tloco,
                        eligible=[bool(i in eligible) for i in range(10)],
                        hard=hard,existing_weights=np.asarray(w,float).tolist(),
                        excess=[prim.get(i,(None,None))[1] for i in range(10)],
                        loco_z=[zs.get(i) for i in range(10)],
                        loco_action=[act.get(i) for i in range(10)])
                    if _fail: _row['failure']=_fail
                    rows.append(_row)
            print(d,seed,dist,round(time.time()-t0),flush=True)
        dump(rows,path); print('checkpoint',d,len(rows),round(time.time()-t0),flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0,shard=shard),
         f'loco_stage1_times_shard{shard}.json')
    print('DONE',shard,len(rows),round(time.time()-t0),flush=True)

if __name__=='__main__': main()
