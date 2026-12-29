"""LOCO Stage 1b. Frozen: protocol_loco_stage1b_frozen.md"""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np, json, sys, time, resource, math
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
from run10_loco_diag import loco_scores, _valid_eligible
from run11_loco_stage1 import loco_weights
import validate as VAL
from sklearn.metrics import accuracy_score, f1_score
K=924

def new_scores(cl, base, eligible, weights, m_shrink=5.0, K_expected=None, C_expected=None):
    """Option 1 robust LOO class-expected excess. Returns {i: score}.

    Phase 1.1: step-0 validation first; only validated eligible clients
    are stacked/scored (previously all 10 clients were stacked, so one
    malformed client crashed the path).  Clean-data scores are unchanged:
    peer sets were already restricted to eligible clients.
    """
    eligible,C_expected,cl,base_counts,weights=_valid_eligible(
        cl,base,eligible,weights,K_expected,C_expected)
    Kx=K if K_expected is None else K_expected
    if len(eligible)<2: return {}
    pos={j:a for a,j in enumerate(eligible)}
    counts={j:np.asarray(base_counts[j],float) for j in eligible}
    C=C_expected; out={}
    Aall=np.stack([np.asarray(cl[j][0],float) for j in eligible])
    Ball=np.stack([np.asarray(cl[j][1],float) for j in eligible])
    for i in eligible:
        A,B=VAL.checked_weighted_sum(
            [(j,float(weights[j]),Aall[pos[j]],Ball[pos[j]])
             for j in eligible if j!=i and weights[j]>0],
            K_expected=Kx,C_expected=C_expected)
        VAL.require_valid_aggregate(A,B,K_expected=Kx,C_expected=C_expected)
        A=(A+A.T)/2
        try: W=np.linalg.solve(A+np.eye(A.shape[0]),B)
        except np.linalg.LinAlgError: W=np.linalg.lstsq(A+np.eye(A.shape[0]),B,rcond=None)[0]
        AW=np.matmul(Aall,W)                       # (n_eligible,K,C)
        quad=np.einsum('kc,jkc->jc',W,AW)
        lin=np.einsum('kc,jkc->jc',W,Ball)
        cnt=np.stack([counts[j] for j in eligible])
        L=quad-2*lin+cnt                           # per-class total loss
        with np.errstate(divide='ignore',invalid='ignore'):
            r=np.where(cnt>0,L/np.where(cnt>0,cnt,1),np.nan)
        ci=counts[i]; n=ci.sum(); score=0.0
        for c in range(C):
            if ci[c]<=0: continue
            peers=[r[pos[j],c] for j in eligible if j!=i and counts[j][c]>0]
            if not peers: continue
            E=float(np.median(peers))
            d=(ci[c]/(ci[c]+m_shrink))*(r[pos[i],c]-E)
            score+=ci[c]*d
        out[i]=float(score/n)
    return out

def arm_D(scores, eligible, w_existing):
    _w,_mask=VAL.parse_weights(w_existing,len(w_existing))
    _w=np.where(np.isfinite(_w)&(_w>0),_w,0.0)
    if _mask is not None: _w=np.where(_mask,0.0,_w)
    w_existing=_w; w=_w.copy(); z={}; act={}
    _elig={i for i in eligible if i in scores and 0<=i<len(w)}  # eligibility immutable
    for i in range(len(w)):
        if i not in _elig: w[i]=0.0
    eligible=[i for i in eligible if i in _elig]
    if len(eligible)>=5:
        s=np.array([scores[i] for i in eligible],float)
        med=np.median(s); mad=np.median(np.abs(s-med))*1.4826
        if mad>1e-12:
            for i in eligible:
                zi=float((scores[i]-med)/mad); z[i]=zi
                if zi>5: lw=0.0; act[i]='reject'
                elif zi>3: lw=3.0/zi; act[i]='downweight'
                else: lw=1.0; act[i]='keep'
                w[i]=min(w_existing[i],lw)
    return w,z,act

def arm_E(scores, eligible, w_existing):
    _w,_mask=VAL.parse_weights(w_existing,len(w_existing))
    _w=np.where(np.isfinite(_w)&(_w>0),_w,0.0)
    if _mask is not None: _w=np.where(_mask,0.0,_w)
    w_existing=_w; w=_w.copy(); z={}; act={}
    _elig={i for i in eligible if i in scores and 0<=i<len(w)}  # eligibility immutable
    for i in range(len(w)):
        if i not in _elig: w[i]=0.0
    eligible=[i for i in eligible if i in _elig]
    if len(eligible)>=5:
        s=np.array([scores[i] for i in eligible],float)
        med=np.median(s); mad=np.median(np.abs(s-med))*1.4826
        scale=max(mad,0.02)
        for i in eligible:
            zi=float((scores[i]-med)/scale); z[i]=zi
            if scores[i]<=0: lw=1.0; act[i]='keep'
            elif zi>6 and scores[i]>0.25: lw=0.0; act[i]='reject'
            elif zi>3: lw=max(0.5,3.0/zi); act[i]='downweight'
            else: lw=1.0; act[i]='keep'
            w[i]=min(w_existing[i],lw)
    return w,z,act

def dump(o,p):
    with open(p+'.tmp','w') as f: json.dump(o,f)
    os.replace(p+'.tmp',p)

def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
    tol=json.load(open('joint_tolerances_locked.json'))
    path=f'loco_stage1b_shard{shard}.json'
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
                w,rs,_,_=R6.combined_w(cl,feas_j,C_expected=C); w=np.asarray(w,float)
                t=time.time()
                prim=loco_scores(cl,base,eligible,w,C_expected=C)
                wA,wC,zsA,actA=loco_weights(prim,eligible,w)
                sc=new_scores(cl,base,eligible,w,5.0,C_expected=C)
                sc0=new_scores(cl,base,eligible,w,0.0,C_expected=C)
                wD,zD,actD=arm_D(sc,eligible,w)
                wE,zE,actE=arm_E(sc,eligible,w)
                wD0,_,_=arm_D(sc0,eligible,w)
                tloco=time.time()-t
                meths=R4.get_methods(cl,mal,full=True,extra=False,C_expected=C); meths.pop('ours',None)
                meths['current_joint']=(R.agg(cl,w,C_expected=C),w,rs,0)
                meths['loco_A']=(R.agg(cl,wA,C_expected=C),wA,None,tloco)
                meths['loco_D']=(R.agg(cl,wD,C_expected=C),wD,None,tloco)
                meths['loco_E']=(R.agg(cl,wE,C_expected=C),wE,None,tloco)
                meths['loco_D_m0']=(R.agg(cl,wD0,C_expected=C),wD0,None,tloco)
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
                        hard=hard,existing_weights=w.tolist(),
                        excess=[prim.get(i,(None,None))[1] for i in range(10)],
                        score_D=[sc.get(i) for i in range(10)],
                        score_D_m0=[sc0.get(i) for i in range(10)],
                        z_D=[zD.get(i) for i in range(10)],act_D=[actD.get(i) for i in range(10)],
                        z_E=[zE.get(i) for i in range(10)],act_E=[actE.get(i) for i in range(10)],
                        loco_action=[actA.get(i) for i in range(10)])
                    if _fail: _row['failure']=_fail
                    rows.append(_row)
            print(d,seed,dist,round(time.time()-t0),flush=True)
        dump(rows,path); print('checkpoint',d,len(rows),round(time.time()-t0),flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0,shard=shard),
         f'loco_stage1b_times_shard{shard}.json')
    print('DONE',shard,len(rows),round(time.time()-t0),flush=True)

if __name__=='__main__': main()
