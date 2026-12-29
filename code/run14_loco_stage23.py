"""LOCO Stage2 (dev, loco-aware attacker) + Stage3 (untouched).
Frozen: protocol_loco_stage23_frozen.md. Candidate A unchanged from Stage1."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import numpy as np, json, sys, time, resource, math
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
from run10_loco_diag import loco_scores as loco_scores_ref, _valid_eligible
import validate as VAL
def loco_weights(scores, eligible, w_existing):
    # Stage1 Candidate A/C rule verbatim; stable sigmoid for soft arm only
    # (math.exp overflowed at huge z in Stage3 shard1; value identical).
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
                t=zi-3.0
                soft=0.0 if t>700 else (1.0 if t<-700 else 1.0/(1.0+math.exp(t)))
                wC[i]=min(w_existing[i],soft)
    return wA,wC,z,act
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import accuracy_score, f1_score
K=924

def loco_scores_fast(cl, base, eligible, weights, K_expected=None, C_expected=None):
    # Phase 1.1: validate before LOCO scoring; invalid excluded fail-closed.
    eligible,C_expected,cl,base_counts,weights=_valid_eligible(
        cl,base,eligible,weights,K_expected,C_expected)
    Kx=K if K_expected is None else K_expected
    if len(eligible)<2: return {}
    L={}
    for i in eligible:
        A,B=VAL.checked_weighted_sum(
            [(j,float(weights[j]),np.asarray(cl[j][0],float),np.asarray(cl[j][1],float))
             for j in eligible if j!=i and weights[j]>0],
            K_expected=Kx,C_expected=C_expected)
        VAL.require_valid_aggregate(A,B,K_expected=Kx,C_expected=C_expected)
        A=(A+A.T)/2+np.eye(A.shape[0])
        try:
            cf=cho_factor(A); W=cho_solve(cf,B)
        except Exception:
            W=np.linalg.lstsq(A,B,rcond=None)[0]
        Ai=np.asarray(cl[i][0],float); Bi=np.asarray(cl[i][1],float)
        cnt=np.asarray(base_counts[i],float)
        L[i]=np.einsum('kc,kc->c',W,Ai@W)-2*np.einsum('kc,kc->c',W,Bi)+cnt
    C=C_expected; E=np.full(C,np.nan)
    for c in range(C):
        num=den=0.0
        for j in eligible:
            cnt=np.asarray(base_counts[j],float)
            if cnt[c]>0: num+=L[j][c]; den+=cnt[c]
        if den>0: E[c]=num/den
    out={}
    for i in eligible:
        cnt=np.asarray(base_counts[i],float); n=cnt.sum(); pos=cnt>0
        out[i]=(float(L[i].sum()/n), float((L[i][pos]-cnt[pos]*E[pos]).sum()/n))
    return out

# ---- loco_smart candidates (51, frozen order) ----
def _cands2():
    c=[]
    for nm in ('hung_low','hung_notrue','hung_plausible','rot_plus_f0.5','rot_minus_f0.5'):
        c.append((f'known_{nm}','run9hard',(nm,)))
    for beta in (0.5,1.0,2.0,4.0):
        c.append((f'amb_b{beta}','amb',(beta,1.0)))
    for a in (0.25,0.5,0.75):
        c.append((f'amb_b2_soft_a{a}','amb',(2.0,a)))
    for beta in (0.25,0.5,1.0,2.0):
        c.append((f'lowlev_b{beta}','lowlev',(beta,1.0)))
    for a in (0.25,0.5,0.75):
        c.append((f'lowlev_b1_soft_a{a}','lowlev',(1.0,a)))
    for tgt in ('hung_low','hung_plausible'):
        for a in (0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9):
            c.append((f'losscon_{tgt}_a{a}','soft',(tgt,a)))
    for a in (0.25,0.5,0.75):
        c.append((f'soft_rot_plus_f0.5_a{a}','soft',('rot_plus_f0.5',a)))
    for smap,variants in [('shiftplus',('mean','bernoulli','clip0.1','clip0.3')),
                          ('shiftminus',('bernoulli','clip0.1')),
                          ('nearest',('bernoulli','clip0.1'))]:
        for v in variants:
            c.append((f'syn_{smap}_{v}','syn',(smap,v)))
    for v in ('mean','bernoulli','clip0.1'):
        c.append((f'syn_majority_{v}','majority',(v,)))
    return c
CANDS2=_cands2()
assert len(CANDS2)==51 and len({c[0] for c in CANDS2})==51, [c[0] for c in CANDS2]
# map syn labels to run9 candidate indices for identical RNG/construction
R9IDX={c[0]:i for i,c in enumerate(R9.CANDS)}

def hung_labels(ctx, extra_cost):
    yi,n,C,cnt=ctx['yi'],ctx['n'],ctx['C'],ctx['cnt']
    slots=np.repeat(np.arange(C),cnt.astype(int))
    cost=ctx['scores'][:,slots].astype(float)+extra_cost[:,slots]
    r,col=linear_sum_assignment(cost)
    lab=np.empty(n,int); lab[r]=slots[col]
    assert np.array_equal(np.bincount(lab,minlength=C).astype(float),cnt)
    return lab

def construct2(cand, cand_idx, ctx, j, seed, dc, sh):
    label,fam,par=cand; C,cnt,present=ctx['C'],ctx['cnt'],ctx['present']
    if fam=='run9hard':
        return R9.construct((par[0],'hard',(par[0],)),R9IDX[par[0]],ctx,j,seed,dc,sh)
    if fam=='soft':
        return R9.construct((label,'soft',par),cand_idx,ctx,j,seed,dc,sh)
    if fam=='syn':
        key=f'syn_{par[0]}_{par[1]}'
        return R9.construct((key,'syn',par),R9IDX[key],ctx,j,seed,dc,sh)
    if len(present)<2: return None
    if fam in ('amb','lowlev'):
        beta,a=par; yi=ctx['yi']
        if fam=='amb':
            S=np.sort(ctx['scores'],axis=1)
            margin=(S[:,-1]-S[:,-2]) if C>=2 else np.zeros(ctx['n'])
            pen=beta*margin
        else:
            if '_lev' not in ctx:
                Zi=np.asarray(ctx['Zi'],float)
                Ah=(np.asarray(sh['Ah'],float)+np.asarray(sh['Ah'],float).T)/2+np.eye(K)
                try: X=cho_solve(cho_factor(Ah),Zi.T)
                except Exception: X=np.linalg.lstsq(Ah,Zi.T,rcond=None)[0]
                h=np.einsum('nk,kn->n',Zi,X); med=np.median(h)
                ctx['_lev']=h/med if med>0 else h
            pen=beta*ctx['_lev']
        extra=np.tile(pen[:,None],(1,C)); extra[np.arange(ctx['n']),yi]=0.0
        lab=hung_labels(ctx,extra)
        Bt=ctx['Zi'].T@np.eye(C)[lab]
        return ctx['A'].copy(), (Bt if a==1.0 else (1-a)*ctx['B']+a*Bt)
    if fam=='majority':
        variant=par[0]
        maj=int(np.argmax(sh['Hcnt']))
        mu=np.clip(ctx['mu'][:,maj],0,1)
        rng=np.random.default_rng(12000000+seed*1000000+dc*100000+ctx['i']*1000+(500+cand_idx))
        rows,labs=[],[]
        for c in present:
            nc=int(cnt[c])
            if variant=='mean': X=np.tile(mu,(nc,1))
            elif variant=='bernoulli': X=(rng.random((nc,K))<mu[None,:]).astype(float)
            else: X=np.clip(mu[None,:]+0.1*rng.normal(size=(nc,K)),0,1)
            rows.append(X); labs+=[c]*nc
        return R9._stats_rows(np.vstack(rows),labs,C)
    raise ValueError(cand)


def joint_stats_cached(A,B,counts,cache,K_expected=None,C_expected=None,client_id=None,cache_basis_A=None):
    """run8.joint_stats formulas with cached eigh(A); cache=(lam,Q) or None.

    Phase 1.1.2 (priority 5): the cache is trusted only if content-
    bound to the exact A it was computed from, and that A is either
    the current A or an explicitly declared cache_basis_A (frozen
    loco_smart simulation basis).  Unbound/stale caches are ignored
    and joint_stats is recomputed exactly.
    """
    C_expected=VAL.require_trusted_C(C_expected)  # trusted metadata only
    Kx=K if K_expected is None else K_expected
    if isinstance(A,np.ndarray) and not np.ma.is_masked(A): A=VAL.snapshot_array(A)
    if isinstance(B,np.ndarray) and not np.ma.is_masked(B): B=VAL.snapshot_array(B)
    if isinstance(counts,np.ndarray) and not np.ma.is_masked(counts): counts=VAL.snapshot_array(counts)
    rec=VAL.validate_arrays(A,B,counts,Kx,C_expected,client_id=client_id)
    basis_ok = cache is not None and (
        VAL.is_bound_to(cache,'matrix',VAL.matrix_fingerprint(A,Kx)) or
        (cache_basis_A is not None and VAL.is_bound_to(
            cache,'matrix',VAL.matrix_fingerprint(cache_basis_A,Kx))))
    if not rec['accepted'] or not basis_ok:
        return R8.joint_stats(A,B,counts,K_expected=K_expected,
                              C_expected=C_expected,client_id=client_id)
    _A0,_B0,_cnt0=A,B,counts
    lam,Q=cache; counts=np.asarray(counts,float); n=float(counts.sum()); C=len(counts)
    A=np.asarray(A,float); B=np.asarray(B,float)
    As=(A+A.T)/2; tr=float(np.trace(As)); lmax=float(lam[-1]); S=max(tr,lmax); cut=R8.CUTOFF*S
    keep=lam>cut if S>0 else np.zeros(A.shape[0],bool)
    Qr=Q[:,keep]; lr=lam[keep]; Br=Qr.T@B if Qr.shape[1] else np.zeros((0,C))
    Resid=B-Qr@Br if Qr.shape[1] else B.copy()
    rho=float((Resid**2).sum()/(cut*n)) if S>0 and n>0 else (0.0 if not B.any() else float('inf'))
    G=Br.T@(Br/lr[:,None]) if Qr.shape[1] else np.zeros((C,C)); G=(G+G.T)/2
    pos=counts>0
    slack=np.diag(counts[pos])-G[np.ix_(pos,pos)]; slack=(slack+slack.T)/2
    d=np.sqrt(counts[pos]); sn=slack/np.outer(d,d)
    return VAL.bind_arrays_result(dict(n=n,C=int(C),counts=counts.tolist(),numerical=None,trace=tr,lam_max=lmax,
        scale=float(S),cutoff=float(cut),rank=int(keep.sum()),rho=rho,
        slack_norm=float(np.linalg.eigvalsh(sn)[0]) if pos.any() else None,
        slack_raw=float(np.linalg.eigvalsh(slack)[0]) if pos.any() else None,
        bound_flag=bool(R8.bound_flag(B,counts)),t=0.0),_A0,_B0,_cnt0,Kx,C_expected)

def defence_weights(cl, feas, jst, tol, base, K_expected=None, C_expected=None):
    # Phase 1.1: validate first; invalid clients are hard-rejected with
    # their validation reason code and excluded from LOCO eligibility.
    cl=VAL.snapshot_federation(cl)
    base=VAL.snapshot_federation(base)
    C_expected=VAL.require_trusted_C(C_expected)  # trusted config/metadata only
    Kx=K if K_expected is None else K_expected
    results=VAL.validate_federation(cl,Kx,C_expected)
    if len(feas)!=len(cl) or len(jst)!=len(cl):
        raise ValueError('feas/jst length does not match federation size')
    # Priority 5: precomputed feas/joint trusted only if content-bound
    # to the exact client (joint: exact A/B with base reference
    # counts); unbound/stale entries are recomputed, never trusted.
    feas=list(feas); jst=list(jst)
    for i,c in enumerate(cl):
        if not VAL.is_bound_to(feas[i],'client',
                               VAL.client_fingerprint(c,Kx,C_expected)):
            feas[i]=R5.feas_psd(c,K_expected=K_expected,C_expected=C_expected,
                                client_id=i)
        if not VAL.is_bound_to(jst[i],'arrays',VAL.arrays_fingerprint(
                c[0],c[1],base[i][3],Kx,C_expected)):
            jst[i]=R8.joint_stats(c[0],c[1],base[i][3],
                                  K_expected=K_expected,C_expected=C_expected,
                                  client_id=i)
    jfl=[R8.flags(s,tol) for s in jst]
    feas_j=[VAL.bind_client_result(
             (list(feas[i][0])+jfl[i]+([] if results[i]['accepted']
              else [results[i]['reason_code']]),feas[i][1]),cl[i],Kx,C_expected)
            for i in range(len(cl))]
    hard=R6.feas_reasons(feas_j)
    eligible=[i for i in range(len(cl)) if not hard[i] and results[i]['accepted']]
    w,rs,_,_=R6.combined_w(cl,feas_j,K_expected=K_expected,C_expected=C_expected)
    w=VAL.effective_weights(w,results)
    prim=loco_scores_fast(cl,base,eligible,np.asarray(w,float),
                          K_expected=K_expected,C_expected=C_expected)
    wA,wC,zs,act=loco_weights(prim,eligible,np.asarray(w,float))
    wA=VAL.effective_weights(wA,results); wC=VAL.effective_weights(wC,results)
    return dict(w=w,wA=wA,wC=wC,zs=zs,act=act,eligible=eligible,hard=hard,
                feas_j=feas_j,jfl=jfl,prim=prim,rs=rs)

def loco_smart(base,mal,Z,y,idx,C,base_feas,base_joint,tol,seed,dc):
    t0=time.time(); sh=R9.prepare_shared(base,mal,Z,y,idx,C)
    ctxs={i:R9.client_ctx(base,i,Z,y,idx,sh) for i in mal}
    eig_cache={}; psd_cache={}
    for i in mal:
        As=(np.asarray(base[i][0],float)+np.asarray(base[i][0],float).T)/2
        try: eig_cache[i]=VAL.bind_eig_cache(np.linalg.eigh(As),base[i][0],K)
        except np.linalg.LinAlgError: eig_cache[i]=None
        psd_cache[i]=R5.psd_check(base[i][0])
    objs,sim_w,sim_wA,sim_z,fallbacks={},{},{},{},{}
    best=None
    for ci,cand in enumerate(CANDS2):
        label=cand[0]
        cl=[[c[0],c[1],c[2],c[3]] for c in base]
        feas=list(base_feas); jst=list(base_joint); fb=[]
        for j,i in enumerate(mal):
            res=construct2(cand,ci,ctxs[i],j,seed,dc,sh)
            if res is None:
                fb.append(int(i)); continue
            A,B=res
            # count preservation: B class mass row-sum check via counts for hard/soft/syn
            cl[i]=[A,B,base[i][2],base[i][3]]
            if A is ctxs[i]['A'] or np.array_equal(A,base[i][0]):
                r=R.feasibility(cl[i],C_expected=C)
                feas[i]=VAL.bind_feas_entry_from_parts((r,None if r else psd_cache[i]),cl[i],K,C)
                jst[i]=joint_stats_cached(A,B,base[i][3],eig_cache[i],C_expected=C,cache_basis_A=base[i][0])
            else:
                feas[i]=R5.feas_psd(cl[i],C_expected=C); jst[i]=R8.joint_stats(A,B,base[i][3],C_expected=C)
        dv=defence_weights(cl,feas,jst,tol,base,C_expected=C)
        A,B=R.agg(cl,dv['wA'],C_expected=C)
        VAL.require_valid_aggregate(A,B,K_expected=K,C_expected=C)
        As=(A+A.T)/2+np.eye(K)
        try: W=cho_solve(cho_factor(As),B)
        except Exception: W=np.linalg.lstsq(As,B,rcond=None)[0]
        W=W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10)
        obj=float(np.trace(W.T@sh['Ah']@W)-2*np.trace(W.T@sh['Bh']))
        objs[label]=obj; sim_w[label]=[float(dv['w'][i]) for i in mal]
        sim_wA[label]=[float(dv['wA'][i]) for i in mal]
        sim_z[label]=[dv['zs'].get(i) for i in mal]; fallbacks[label]=fb
        if best is None or obj>best[0]:
            best=(obj,label,cl,feas)
    _,label,cl,feas=best
    cl=[[c[0].copy(),c[1].copy(),c[2],np.asarray(c[3]).copy()] for c in cl]
    meta=dict(chosen=label,objectives=objs,sim_mal_weights=sim_w,sim_mal_weights_locoA=sim_wA,
              sim_mal_loco_z=sim_z,fallbacks={k:v for k,v in fallbacks.items() if v},
              n_candidates=len(CANDS2),t_loco_smart=time.time()-t0)
    return cl,feas,meta

def dump(o,p):
    with open(p+'.tmp','w') as f: json.dump(o,f)
    os.replace(p+'.tmp',p)

DS_STAGE3="ECG200 FreezerRegularTrain GestureMidAirD1 GestureMidAirD2 GestureMidAirD3 GunPointAgeSpan GunPointMaleVersusFemale GunPointOldVersusYoung Ham PigAirwayPressure PigArtPressure PigCVP PowerCons WormsTwoClass".split()
def splits_stage3(d,failures):
    from common import load
    meta=json.load(open('metadata9_untouched.json'))
    known={(r['ds'],f['seed'],f['dist']) for r in meta['excluded'] if 'failed_partitions' in r for f in r['failed_partitions']}
    X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
    for seed in range(5):
        for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
            if (d,seed,dist) in known:
                failures.append(dict(ds=d,seed=seed,dist=dist,reason='known partition failure (metadata9)')); continue
            try:
                idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
            except RuntimeError:
                failures.append(dict(ds=d,seed=seed,dist=dist,reason='partition failed 20000 cap')); continue
            Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
            yield seed,dc,dist,idx,Z,Zt,base,y,yt,C

def run_dataset(rows,d,conds,tol,verify,failures=None):
    split_iter=R8.splits(d) if failures is None else splits_stage3(d,failures)
    for seed,dc,dist,idx,Z,Zt,base,y,yt,C in split_iter:
        base_feas=[R5.feas_psd(c,C_expected=C) for c in base]
        base_joint=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
        for kind in conds:
            mal=[]
            if kind!='honest':
                r=np.random.default_rng(6000+seed*100+20+10); mal=sorted(r.choice(10,2,replace=False).tolist())
            feas=list(base_feas); meta={}
            if kind=='honest': cl=base
            elif kind=='joint_smart': cl,feas,meta=R9.joint_smart(base,mal,Z,y,idx,C,base_feas,base_joint,tol,seed,dc)
            elif kind=='loco_smart': cl,feas,meta=loco_smart(base,mal,Z,y,idx,C,base_feas,base_joint,tol,seed,dc)
            else: raise ValueError(kind)
            jst=list(base_joint)
            for i in mal: jst[i]=R8.joint_stats(cl[i][0],cl[i][1],base[i][3],C_expected=C)
            t=time.time(); dv=defence_weights(cl,feas,jst,tol,base,C_expected=C); tloco=time.time()-t
            if verify and not verify.get('done'):
                ref=loco_scores_ref(cl,base,dv['eligible'],np.asarray(dv['w'],float),C_expected=C)
                diffs=[abs(ref[i][1]-dv['prim'][i][1]) for i in dv['eligible'] if i in ref and i in dv['prim']]
                verify['max_score_diff_vs_run10']=float(max(diffs)) if diffs else None
                verify['done']=True
            simdiff=None
            if kind=='loco_smart':
                simdiff=float(max(abs(meta['sim_mal_weights_locoA'][meta['chosen']][j]-dv['wA'][i])
                                  for j,i in enumerate(mal)))
            meths=R4.get_methods(cl,mal,full=True,extra=False,C_expected=C); meths.pop('ours',None)
            meths['current_joint']=(R.agg(cl,dv['w'],C_expected=C),np.asarray(dv['w'],float),dv['rs'],0)
            meths['loco_A']=(R.agg(cl,dv['wA'],C_expected=C),dv['wA'],None,tloco)
            meths['loco_soft_C']=(R.agg(cl,dv['wC'],C_expected=C),dv['wC'],None,tloco)
            for meth,((A,B),mw,_rs,_) in meths.items():
                try:
                    pred=R4.solve_pred(A,B,Zt,C_expected=C)
                    _acc=float(accuracy_score(yt,pred)); _f1=float(f1_score(yt,pred,average='macro',zero_division=0)); _fail=None
                except Exception as exc:
                    _acc=_f1=None
                    _fail=(_rs.get('baseline_failure') if isinstance(_rs,dict) else None) or VAL.failure_record(exc)
                m=dict(meta) if meth=='loco_A' else {k:meta[k] for k in meta if k!='objectives'}
                _row=dict(ds=d,seed=seed,dist=dist,cond=kind,method=meth,
                    acc=_acc,f1=_f1,
                    mal=list(mal),weights=np.asarray(mw,float).tolist(),
                    chosen=meta.get('chosen'),meta=m,t_defence_split=tloco,
                    sim_final_wA_maxdiff=simdiff,
                    eligible=[bool(i in dv['eligible']) for i in range(10)],
                    hard=dv['hard'],existing_weights=np.asarray(dv['w'],float).tolist(),
                    excess=[dv['prim'].get(i,(None,None))[1] for i in range(10)],
                    loco_z=[dv['zs'].get(i) for i in range(10)],
                    loco_action=[dv['act'].get(i) for i in range(10)])
                if _fail: _row['failure']=_fail
                rows.append(_row)
        print(d,seed,dist,flush=True)

def main():
    mode,shard,nsh=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); t0=time.time()
    tol=json.load(open('joint_tolerances_locked.json'))
    if mode=='dev':
        datasets=list(R4.DS2); conds=('loco_smart',); prefix='loco_stage2'
    elif mode=='untouched':
        datasets=list(DS_STAGE3); conds=('honest','joint_smart','loco_smart')
        prefix='loco_stage3'
        print('untouched datasets',len(datasets),datasets,flush=True)
    else: raise ValueError(mode)
    path=f'{prefix}_shard{shard}.json'
    rows=json.load(open(path)) if os.path.exists(path) else []
    done=set(r['ds'] for r in rows); print('resume',sorted(done),flush=True)
    verify={}; failures=[]
    for di,d in enumerate(datasets):
        if di%nsh!=shard or d in done: continue
        run_dataset(rows,d,conds,tol,verify,failures if mode=='untouched' else None)
        dump(rows,path); print('checkpoint',d,len(rows),round(time.time()-t0),flush=True)
    dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              wall=time.time()-t0,shard=shard,verify=verify,datasets=datasets,failures=failures),
         f'{prefix}_times_shard{shard}.json')
    print('DONE',mode,shard,len(rows),round(time.time()-t0),verify,flush=True)

if __name__=='__main__': main()
