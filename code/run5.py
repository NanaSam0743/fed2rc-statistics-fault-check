import numpy as np,json,sys,time
import run as R, run4 as R4
import validate as VAL
from common import load
from sklearn.metrics import accuracy_score,f1_score
K=924
PSD_TIMES=[]
def psd_check(A,K_expected=None,client_id=None):
    # Phase 1.1: validate before any eigendecomposition; malformed A is
    # flagged (fail-closed), never crashes eigvalsh.
    Kx=K if K_expected is None else K_expected
    rec=VAL.validate_matrix(A,Kx,client_id=client_id)
    if not rec['accepted']:
        return VAL.bind_matrix_result(
            dict(min_eig=None,trace=None,tol=None,flag=True,t=0.0,
                 numerical='invalid_input',validation=rec),A,Kx)
    A=VAL.snapshot_array(A)  # exact validated data (TOCTOU)
    As=(A+A.T)/2; tr=float(np.trace(As)); tol=1e-6*tr
    t=time.time(); ev=np.linalg.eigvalsh(As); dt=time.time()-t; PSD_TIMES.append(dt)
    return VAL.bind_matrix_result(
        dict(min_eig=float(ev[0]),trace=tr,tol=tol,flag=bool(ev[0] < -tol),t=dt),A,Kx)
def feas_psd(c,cached=None,K_expected=None,C_expected=None,client_id=None,validation_out=None):
    # returns (reasons_old, psd_info_or_None); PSD only if validation and
    # old suite pass.  Phase 1.1.2 (priority 5): a cached result is
    # trusted only if content-bound to this exact validated client;
    # unbound/stale cache entries are ignored and recomputed, so a
    # cache can never resurrect or misdescribe a client.
    C_expected=VAL.require_trusted_C(C_expected)
    Kx=K if K_expected is None else K_expected
    c=VAL.snapshot_client(c)
    rec=VAL.validate_client(c,Kx,C_expected,client_id=client_id)
    if validation_out is not None: validation_out.append(rec)
    if not rec['accepted']:
        return VAL.bind_client_result(([rec['reason_code']], None),c,Kx,C_expected)
    if cached is not None and VAL.is_bound_to(
            cached,'client',VAL.client_fingerprint(c,Kx,C_expected)):
        return cached
    r=R.feasibility(c,K_expected=K_expected,C_expected=C_expected,client_id=client_id)
    return VAL.bind_client_result(
        (r, None if r else psd_check(c[0],K_expected=K_expected,client_id=client_id)),
        c,Kx,C_expected)
def ours_psd_w(clients,feas_list,C_expected=None,K_expected=None):
    # feas_list: list of (old_reasons, psd_info); C_expected trusted only.
    # Each entry must be content-bound to the exact client or it is
    # recomputed via feas_psd (priority 5); bound reasons are threaded
    # to ours_w so it does not need to trust them blindly either.
    C_expected=VAL.require_trusted_C(C_expected)
    Kx=K if K_expected is None else K_expected
    clients=VAL.snapshot_federation(clients)
    if len(feas_list)!=len(clients):
        raise ValueError('feas_list length does not match federation size')
    feas=[]
    for i,c in enumerate(clients):
        entry=feas_list[i]
        if not VAL.is_bound_to(entry,'client',
                               VAL.client_fingerprint(c,Kx,C_expected)):
            entry=feas_psd(c,K_expected=K_expected,C_expected=C_expected,
                           client_id=i)
        r,p=entry[0],entry[1]
        reasons=list(r)+(['psd'] if (p and p['flag']) else [])
        feas.append(VAL.bind_client_result(reasons,c,Kx,C_expected))
    return R4.ours_w(clients,feas=feas,K_expected=K_expected,C_expected=C_expected)
def emit(rows,ds,seed,dist,kind,frac,mal,meta,meths,Zt,yt,psd_info=None,C_expected=None):
    C_expected=VAL.require_trusted_C(C_expected)
    for meth,((A,B),w,reasons,ta) in meths.items():
        try:
            pred=R4.solve_pred(A,B,Zt,C_expected=C_expected)
            rows.append(dict(ds=ds,seed=seed,dist=dist,N=10,cond=kind,frac=frac,method=meth,
                acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),
                mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta,
                psd=psd_info if meth=='ours_psd' else None))
        except Exception as exc:
            fail=(reasons.get('baseline_failure') if isinstance(reasons,dict) else None) or VAL.failure_record(exc)
            rows.append(dict(ds=ds,seed=seed,dist=dist,N=10,cond=kind,frac=frac,method=meth,
                acc=None,f1=None,mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta,
                psd=psd_info if meth=='ours_psd' else None,failure=fail))
def normW(A,B,lam=1.0,K_expected=None,C_expected=None):
    # Final solve guard (priority 8): expected K/C mandatory.
    if isinstance(A,np.ndarray) and not np.ma.is_masked(A): A=VAL.snapshot_array(A)
    if isinstance(B,np.ndarray) and not np.ma.is_masked(B): B=VAL.snapshot_array(B)
    VAL.require_valid_aggregate(A,B,K_expected=K if K_expected is None else K_expected,
                                C_expected=C_expected)
    A=(A+A.T)/2
    try: W=np.linalg.solve(A+lam*np.eye(A.shape[0]),B)
    except np.linalg.LinAlgError: W=np.linalg.lstsq(A+lam*np.eye(A.shape[0]),B,rcond=None)[0]
    return W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10)
def psd_smart(base,mal,Z,y,idx,C,base_feas):
    honest=[i for i in range(len(base)) if i not in mal]
    Ah=sum(base[i][0] for i in honest); Bh=sum(base[i][1] for i in honest)
    Wh=normW(Ah,Bh,C_expected=C); Wc=Wh-Wh.mean(1,keepdims=True)
    U,sv,_=np.linalg.svd(Wc,full_matrices=False)
    # boundary_eff B via run4 attack (simulates defence; A honest there)
    clb,metab=R4.attack(base,mal,'boundary_eff',Z,y,idx,C,np.random.default_rng(0))
    def make_A(name,j,i):
        s=base[i][1].sum(1).copy(); d=np.diag(base[i][0]).copy(); n=base[i][2]
        u=U[:,0] if name=='signed_s_u1' else U[:,min(j,U.shape[1]-1)]
        sgn=np.sign(u); sgn[sgn==0]=1
        if name in('signed_s','signed_s_honestB','signed_s_u1'):
            v=sgn*np.sqrt(np.clip(s,0,None)); return np.outer(v,v)
        if name=='signed_d':
            v=sgn*np.sqrt(np.clip(d,0,None)); return np.outer(v,v)
        if name=='diag_s': return np.diag(s)
        if name=='aligned':
            m=u!=0; t=np.min(s[m]/u[m]**2)
            return t*np.outer(u,u)+np.diag(np.clip(s**2/n-t*u**2,0,None))
        if name=='sign_cong': return base[i][0]*np.outer(sgn,sgn)
        if name=='amplified':
            r=np.zeros(K); m=d>0; r[m]=np.sqrt(np.clip(s[m]/d[m],0,None))
            return base[i][0]*np.outer(r,r)
        if name=='honestA': return base[i][0].copy()
        raise ValueError(name)
    cands=['honestA','signed_s','signed_s_honestB','signed_s_u1','signed_d','diag_s','aligned','sign_cong','amplified']
    best=None; objs={}
    for name in cands:
        cl=[[c[0],c[1],c[2],c[3]] for c in base]; feas=list(base_feas)
        for j,i in enumerate(mal):
            A=make_A(name,j,i); B=base[i][1] if name=='signed_s_honestB' else clb[i][1]
            cl[i]=[A,B,base[i][2],base[i][3]]; feas[i]=feas_psd(cl[i],C_expected=C)
        w,_=ours_psd_w(cl,feas,C_expected=C); A,B=R.agg(cl,w,C_expected=C); W=normW(A,B,C_expected=C)
        obj=float(np.trace(W.T@Ah@W)-2*np.trace(W.T@Bh)); objs[name]=obj
        if best is None or obj>best[0]: best=(obj,name,cl,feas)
    _,name,cl,feas=best
    cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in cl]
    return cl,feas,dict(chosen=name,objectives=objs,alpha=metab.get('alpha'))
def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); rows=[]; t0=time.time()
    for di,d in enumerate(R4.DS2):
        if di%nsh!=shard: continue
        X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
        for seed in range(5):
            for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
                idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
                Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
                base_feas=[feas_psd(c,C_expected=C) for c in base]
                conds=[('honest',0),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2)] if dist=='severe' else \
                      [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('partial50',.2),('stealth25',.2),('selfreported',.2),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2)]
                for kind,frac in conds:
                    mal=[]
                    if frac:
                        r=np.random.default_rng(6000+seed*100+int(frac*100)+10); mal=sorted(r.choice(10,round(frac*10),replace=False).tolist())
                    feas=list(base_feas); meta={}
                    if kind=='honest': cl=base
                    elif kind=='psd_smart': cl,feas,meta=psd_smart(base,mal,Z,y,idx,C,base_feas)
                    else:
                        r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                        cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                        for i in mal: feas[i]=feas_psd(cl[i],C_expected=C)
                    if kind=='psd_smart':
                        meths=R4.get_methods(cl,mal,full=True,extra=False,C_expected=C)  # exact,krum,dnc,dnc_full,ours,oracle
                    else:
                        meths={}
                        meths['exact']=(R.agg_undefended_baseline(cl,np.ones(10),baseline_name='exact'),np.ones(10),None,0)
                        w,rs=R4.ours_w(cl,feas=[VAL.bind_client_result(list(f[0]),cl[i],K,C) if VAL.is_bound_to(f,'client',VAL.client_fingerprint(cl[i],K,C)) else list(f[0]) for i,f in enumerate(feas)],C_expected=C); meths['ours']=(R.agg(cl,w,C_expected=C),w,rs,0)
                        w=np.ones(10); w[list(mal)]=0; meths['oracle']=(R.agg_undefended_baseline(cl,w,baseline_name='oracle'),w,None,0)
                    t=time.time(); w,rs=ours_psd_w(cl,feas,C_expected=C); meths['ours_psd']=(R.agg(cl,w,C_expected=C),w,rs,time.time()-t)
                    psd_info=[(None if p is None else {k:p[k] for k in('min_eig','trace','tol','flag','t')}) for _,p in feas]
                    emit(rows,d,seed,dist,kind,frac,mal,meta,meths,Zt,yt,psd_info=psd_info,C_expected=C)
                print(d,seed,dist,round(time.time()-t0),flush=True)
    json.dump(rows,open(f'results5_shard{shard}.json','w'))
    json.dump(PSD_TIMES,open(f'psd_times_shard{shard}.json','w'))
    print('DONE',shard,len(rows),round(time.time()-t0),'psd_checks',len(PSD_TIMES))
if __name__=='__main__': main()
