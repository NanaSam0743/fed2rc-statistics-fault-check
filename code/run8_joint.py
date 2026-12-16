import numpy as np, json, sys, time, resource, os
import run as R, run4 as R4, run5 as R5, run6 as R6
from common import load
from sklearn.metrics import accuracy_score, f1_score
K=924
CUTOFF=1e-5

def joint_stats(A,B,counts):
    t0=time.time(); counts=np.asarray(counts,float); n=float(counts.sum()); C=len(counts)
    out=dict(n=n,C=int(C),counts=counts.tolist(),numerical=None)
    A=np.asarray(A,float); B=np.asarray(B,float)
    if not (np.isfinite(A).all() and np.isfinite(B).all()):
        out.update(numerical='nonfinite',rank=0,rho=None,slack_norm=None,slack_raw=None,
                   bound_flag=True,t=time.time()-t0); return out
    As=(A+A.T)/2; tr=float(np.trace(As))
    try: lam,Q=np.linalg.eigh(As)
    except np.linalg.LinAlgError as e:
        out.update(numerical=f'eigh:{e}',rank=0,rho=None,slack_norm=None,slack_raw=None,
                   bound_flag=bool(bound_flag(B,counts)),trace=tr,t=time.time()-t0); return out
    lmax=float(lam[-1]); S=max(tr,lmax); cut=CUTOFF*S
    keep=lam>cut if S>0 else np.zeros(K,bool)
    Qr=Q[:,keep]; lr=lam[keep]; Br=Qr.T@B if Qr.shape[1] else np.zeros((0,C))
    Resid=B-Qr@Br if Qr.shape[1] else B.copy()
    if S>0 and n>0: rho=float((Resid**2).sum()/(cut*n))
    else: rho=0.0 if not B.any() else float('inf')
    G=Br.T@(Br/lr[:,None]) if Qr.shape[1] else np.zeros((C,C)); G=(G+G.T)/2
    pos=counts>0
    slack=np.diag(counts[pos])-G[np.ix_(pos,pos)]; slack=(slack+slack.T)/2
    d=np.sqrt(counts[pos]); sn=slack/np.outer(d,d)
    out.update(trace=tr,lam_max=lmax,scale=float(S),cutoff=float(cut),rank=int(keep.sum()),
        min_kept_rel=(float(lr.min()/S) if len(lr) and S>0 else None),
        max_disc_rel=(float(lam[~keep].max()/S) if (~keep).any() and S>0 else None),
        min_eig_rel=(float(lam[0]/S) if S>0 else None),
        rho=rho,resid_fro=float(np.linalg.norm(Resid)),B_fro=float(np.linalg.norm(B)),
        slack_norm=float(np.linalg.eigvalsh(sn)[0]) if pos.any() else None,
        slack_raw=float(np.linalg.eigvalsh(slack)[0]) if pos.any() else None,
        bound_flag=bool(bound_flag(B,counts)),
        bound_excess=float(np.max(B-counts[None,:])) if B.size else None,
        B_min=float(B.min()), zero_count_Bnorm=float(np.linalg.norm(B[:,~pos])) if (~pos).any() else 0.0,
        t=time.time()-t0)
    return out

def bound_flag(B,counts):
    return bool((B < -1e-6).any() or (B > counts[None,:]*(1+1e-4)+1e-6).any())

def flags(st,tol):
    f=[]
    if st.get('numerical'): f.append('joint_numerical')
    if st.get('rho') is not None and st['rho'] > tol['tol_range']: f.append('joint_range')
    if st.get('slack_norm') is not None and st['slack_norm'] < -tol['tol_slack']: f.append('joint_slack')
    if st.get('bound_flag'): f.append('joint_Bcount')
    return f

def splits(d):
    X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
    for seed in range(5):
        for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
            idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
            Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
            yield seed,dc,dist,idx,Z,Zt,base,y,yt,C

def honest(shard,nsh):
    rows=[]; t0=time.time()
    for di,d in enumerate(R4.DS2):
        if di%nsh!=shard: continue
        for seed,dc,dist,idx,Z,Zt,base,y,yt,C in splits(d):
            for i,c in enumerate(base):
                st=joint_stats(c[0],c[1],c[3])
                rows.append(dict(ds=d,seed=seed,dist=dist,client=i,**st))
            print('honest',d,seed,dist,round(time.time()-t0),flush=True)
        json.dump(rows,open(f'joint_honest_shard{shard}.json','w'))
    json.dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0),
              open(f'joint_honest_times_shard{shard}.json','w'))
    print('DONE honest',shard,len(rows),round(time.time()-t0),flush=True)

def attacks(shard,nsh):
    tol=json.load(open('joint_tolerances_locked.json')); rows=[]; jrows=[]; t0=time.time()
    if os.path.exists(f'results8_joint_shard{shard}.json'):
        rows=json.load(open(f'results8_joint_shard{shard}.json'))
        jrows=json.load(open(f'joint_clients_shard{shard}.json'))
    done=set(r['ds'] for r in rows); print('resume done',sorted(done),flush=True)
    for di,d in enumerate(R4.DS2):
        if di%nsh!=shard or d in done: continue
        for seed,dc,dist,idx,Z,Zt,base,y,yt,C in splits(d):
            base_feas=[R5.feas_psd(c) for c in base]
            base_joint=[joint_stats(c[0],c[1],c[3]) for c in base]
            conds=[('honest',0),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2),('combined_smart',.2)] if dist=='severe' else \
                  [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('partial50',.2),('stealth25',.2),('selfreported',.2),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2),('psd_smart',.2),('combined_smart',.2)]
            for kind,frac in conds:
                mal=[]
                if frac:
                    r=np.random.default_rng(6000+seed*100+int(frac*100)+10); mal=sorted(r.choice(10,round(frac*10),replace=False).tolist())
                feas=list(base_feas); meta={}
                if kind=='honest': cl=base
                elif kind=='psd_smart': cl,feas,meta=R5.psd_smart(base,mal,Z,y,idx,C,base_feas)
                elif kind=='combined_smart': cl,feas,meta=R6.combined_smart(base,mal,Z,y,idx,C,base_feas)
                else:
                    r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                    cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                    for i in mal: feas[i]=R5.feas_psd(cl[i])
                if kind in ('psd_smart','combined_smart'):
                    meta={k:meta[k] for k in meta if k!='objectives'}
                # joint: honest clients cached; faulty recomputed. Authenticated counts except diagnostic.
                jst=list(base_joint)
                for i in mal:
                    counts=cl[i][3] if kind=='selfreported' else base[i][3]
                    if kind!='selfreported':
                        assert np.array_equal(np.asarray(cl[i][3],float),np.asarray(base[i][3],float)) and cl[i][2]==base[i][2], (kind,d,seed,dist,i)
                    jst[i]=joint_stats(cl[i][0],cl[i][1],counts)
                jfl=[flags(s,tol) for s in jst]
                for i in range(10):
                    jrows.append(dict(ds=d,seed=seed,dist=dist,cond=kind,client=i,mal=bool(i in mal),
                                      chosen=meta.get('chosen'),flags=jfl[i],**{k:v for k,v in jst[i].items() if k!='counts'}))
                feas_j=[(list(feas[i][0])+jfl[i],feas[i][1]) for i in range(10)]
                meths={}
                meths['exact']=(R.agg(cl,np.ones(10)),np.ones(10),None,0)
                t=time.time(); w,rs,_,_=R6.combined_w(cl,feas); meths['combined']=(R.agg(cl,w),w,rs,time.time()-t)
                t=time.time(); w,rs,_,_=R6.combined_w(cl,feas_j); meths['combined_joint']=(R.agg(cl,w),w,rs,time.time()-t)
                w=np.ones(10); w[list(mal)]=0; meths['oracle']=(R.agg(cl,w),w,None,0)
                for meth,((A,B),w,reasons,ta) in meths.items():
                    pred=R4.solve_pred(A,B,Zt)
                    rows.append(dict(set='dev',ds=d,seed=seed,dist=dist,N=10,cond=kind,frac=frac,method=meth,
                        acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),
                        mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta))
            print('attacks',d,seed,dist,round(time.time()-t0),flush=True)
        json.dump(rows,open(f'results8_joint_shard{shard}.json','w'))
        json.dump(jrows,open(f'joint_clients_shard{shard}.json','w'))
    json.dump(dict(peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,wall=time.time()-t0),
              open(f'joint_attacks_times_shard{shard}.json','w'))
    print('DONE attacks',shard,len(rows),len(jrows),round(time.time()-t0),flush=True)

if __name__=='__main__':
    (honest if sys.argv[1]=='honest' else attacks)(int(sys.argv[2]),int(sys.argv[3]))
