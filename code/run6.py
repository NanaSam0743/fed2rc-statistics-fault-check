import numpy as np,json,sys,time
import run as R, run4 as R4, run5 as R5
from common import load
from sklearn.metrics import accuracy_score,f1_score
K=924
DS_CONF="Adiac AllGestureWiimoteX AllGestureWiimoteY AllGestureWiimoteZ Computers CricketX CricketY CricketZ EOGHorizontalSignal EOGVerticalSignal Earthquakes LargeKitchenAppliances MedicalImages MiddlePhalanxTW RefrigerationDevices ScreenType SemgHandGenderCh2 SmallKitchenAppliances SyntheticControl WordSynonyms Yoga".split()
_i,_j=np.triu_indices(K,1); _sel=np.sort(np.random.default_rng(20261216).choice(len(_i),8192,replace=False))
PI,PJ=_i[_sel],_j[_sel]
A_TIMES=[]
def profile(A):
    d=np.diag(A); den=np.sqrt(np.clip(d[PI],0,None)*np.clip(d[PJ],0,None))
    r=np.zeros(len(PI)); m=den>0; r[m]=A[PI[m],PJ[m]]/den[m]; return r
def a_check(clients,ok):
    # ok: bool feasible+PSD pass. Returns weights (1 default), reasons, scores, zs
    t0=time.time(); N=len(clients); w=np.ones(N); reasons=[[] for _ in clients]
    scores=np.full(N,np.nan); zs=np.full(N,np.nan); idx=[i for i in range(N) if ok[i]]
    if len(idx)>=5:
        P=np.stack([profile(clients[i][0]) for i in idx])
        for a,i in enumerate(idx):
            med=np.median(np.delete(P,a,axis=0),axis=0)
            scores[i]=float(np.sqrt(np.mean((P[a]-med)**2)))
        s=scores[idx]; m=np.median(s); mad=np.median(np.abs(s-m))*1.4826
        if mad>1e-12:
            for i in idx:
                z=(scores[i]-m)/mad; zs[i]=z
                if z>5: w[i]=0; reasons[i].append('A_consistency_reject')
                elif z>3: w[i]=3/z; reasons[i].append('A_consistency_downweight')
    A_TIMES.append(time.time()-t0)
    return w,reasons,scores,zs
def feas_reasons(feas_list):
    return [list(r)+(['psd'] if (p and p['flag']) else []) for r,p in feas_list]
def combined_w(clients,feas_list,b=True):
    feas=feas_reasons(feas_list); ok=[not f for f in feas]
    if b: w,rs=R4.ours_w(clients,feas=feas)
    else:
        w=np.array([1.0 if o else 0.0 for o in ok]); rs=[list(f) for f in feas]
    wa,ra,sc,zs=a_check(clients,ok)
    w=np.minimum(w,np.where(ok,wa,0.0))
    rs=[rs[i]+ra[i] for i in range(len(clients))]
    return w,rs,sc,zs
def combined_smart(base,mal,Z,y,idx,C,base_feas):
    honest=[i for i in range(len(base)) if i not in mal]
    Ah=sum(base[i][0] for i in honest); Bh=sum(base[i][1] for i in honest)
    Wh=R5.normW(Ah,Bh); Wc=Wh-Wh.mean(1,keepdims=True)
    U,_,_=np.linalg.svd(Wc,full_matrices=False)
    clb,metab=R4.attack(base,mal,'boundary_eff',Z,y,idx,C,np.random.default_rng(0))
    def congruence(M,d):
        dm=np.diag(M).copy(); r=np.zeros(K); m=dm>0; r[m]=np.sqrt(np.clip(d[m]/dm[m],0,None))
        return M*np.outer(r,r)
    def fake(name,j,i):
        s=base[i][1].sum(1).copy(); d=np.diag(base[i][0]).copy()
        u=U[:,min(j,U.shape[1]-1)]; sgn=np.sign(u); sgn[sgn==0]=1
        if name=='diag_s': return np.diag(s)
        if name=='signed_s':
            v=sgn*np.sqrt(np.clip(s,0,None)); return np.outer(v,v)
        if name=='amplified': return congruence(base[i][0],s)
        if name=='sign_cong': return base[i][0]*np.outer(sgn,sgn)
        if name=='other_corr': return congruence(base[honest[j%len(honest)]][0],d)
        if name=='pooled_corr': return congruence(Ah,d)
        raise ValueError(name)
    cands=[('honestA',None,1.0,False)]
    for nm in ['diag_s','signed_s','amplified','sign_cong']:
        for t in [.25,.5,.75,1.0]: cands.append((f'{nm}_t{t}',nm,t,False))
    cands += [('other_corr','other_corr',1.0,False),('pooled_corr','pooled_corr',1.0,False),
              ('diag_s_honestB','diag_s',1.0,True),('signed_s_honestB','signed_s',1.0,True)]
    best=None; objs={}
    for label,nm,t,honestB in cands:
        cl=[[c[0],c[1],c[2],c[3]] for c in base]; feas=list(base_feas)
        for j,i in enumerate(mal):
            A=base[i][0].copy() if nm is None else (1-t)*base[i][0]+t*fake(nm,j,i)
            B=base[i][1] if honestB else clb[i][1]
            cl[i]=[A,B,base[i][2],base[i][3]]
            feas[i]=(R.feasibility(cl[i]),None)  # PSD by construction; actual check on chosen below
        w,_,_,_=combined_w(cl,feas); A,B=R.agg(cl,w); W=R5.normW(A,B)
        obj=float(np.trace(W.T@Ah@W)-2*np.trace(W.T@Bh)); objs[label]=obj
        if best is None or obj>best[0]: best=(obj,label,cl)
    _,label,cl=best
    cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in cl]
    feas=list(base_feas)
    for i in mal: feas[i]=R5.feas_psd(cl[i])
    return cl,feas,dict(chosen=label,objectives=objs,alpha=metab.get('alpha'))
def emit(rows,dset,ds,seed,dist,kind,frac,mal,meta,meths,Zt,yt,extra=None):
    for meth,((A,B),w,reasons,ta) in meths.items():
        pred=R4.solve_pred(A,B,Zt)
        rows.append(dict(set=dset,ds=ds,seed=seed,dist=dist,N=10,cond=kind,frac=frac,method=meth,
            acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),
            mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta,
            a_scores=(extra[0] if meth=='combined' else None),a_zs=(extra[1] if meth=='combined' else None)))
def main():
    shard,nsh=int(sys.argv[1]),int(sys.argv[2]); rows=[]; t0=time.time()
    allds=[('dev',d) for d in R4.DS2]+[('conf',d) for d in DS_CONF]
    for di,(dset,d) in enumerate(allds):
        if di%nsh!=shard: continue
        X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
        for seed in range(5):
            for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
                idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
                Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
                base_feas=[R5.feas_psd(c) for c in base]
                conds=[('honest',0),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2),('combined_smart',.2)] if dist=='severe' else \
                      [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('partial50',.2),('stealth25',.2),('selfreported',.2),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2),('combined_smart',.2)]
                for kind,frac in conds:
                    mal=[]
                    if frac:
                        r=np.random.default_rng(6000+seed*100+int(frac*100)+10); mal=sorted(r.choice(10,round(frac*10),replace=False).tolist())
                    feas=list(base_feas); meta={}
                    if kind=='honest': cl=base
                    elif kind=='psd_smart': cl,feas,meta=R5.psd_smart(base,mal,Z,y,idx,C,base_feas)
                    elif kind=='combined_smart': cl,feas,meta=combined_smart(base,mal,Z,y,idx,C,base_feas)
                    else:
                        r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                        cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                        for i in mal: feas[i]=R5.feas_psd(cl[i])
                    meths=R4.get_methods(cl,mal,full=True,extra=False); meths.pop('ours',None)
                    w,rs=R5.ours_psd_w(cl,feas); meths['ours_psd']=(R.agg(cl,w),w,rs,0)
                    w,rs,_,_=combined_w(cl,feas,b=False); meths['aside_only']=(R.agg(cl,w),w,rs,0)
                    t=time.time(); w,rs,sc,zs=combined_w(cl,feas); meths['combined']=(R.agg(cl,w),w,rs,time.time()-t)
                    emit(rows,dset,d,seed,dist,kind,frac,mal,meta,meths,Zt,yt,
                         extra=([None if np.isnan(v) else float(v) for v in sc],[None if np.isnan(v) else float(v) for v in zs]))
                print(dset,d,seed,dist,round(time.time()-t0),flush=True)
    json.dump(rows,open(f'results6_shard{shard}.json','w'))
    json.dump(dict(a_times=A_TIMES,psd_times=R5.PSD_TIMES),open(f'aside_times_shard{shard}.json','w'))
    print('DONE',shard,len(rows),round(time.time()-t0))
if __name__=='__main__': main()
