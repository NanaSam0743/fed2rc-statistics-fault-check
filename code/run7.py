import numpy as np, json, sys, time, resource, os
import run as R, run4 as R4, run5 as R5, run6 as R6
from common import load, DS
from sktime.transformations.panel.rocket import MiniRocket
from sklearn.metrics import accuracy_score, f1_score
K=924

def features_model(X,Xt,idx,seed):
    # exact copy of run.features, also returns fitted model
    m=MiniRocket(num_kernels=K,random_state=seed); biases=[]
    for i in idx:
        m.fit(np.expand_dims(X[i],1)); biases.append(m.parameters[2].copy())
    m.parameters=(m.parameters[0],m.parameters[1],np.mean(biases,axis=0))
    return m.transform(np.expand_dims(X,1)).to_numpy(), m.transform(np.expand_dims(Xt,1)).to_numpy(), m

def extra_baselines(cl,mal):
    # UNDEFENDED baselines by design; each failure-isolated (priority 7)
    # so a baseline crash never aborts the defence evaluation.
    import validate as VAL
    cl=VAL.snapshot_federation(cl)
    N=len(cl); m=len(mal) if mal else max(1,round(.2*N)); out={}
    def baseline(name,fn):
        t=time.time()
        try:
            AB,w=fn(); out[name]=(AB,w,None,time.time()-t)
        except Exception as exc:
            out[name]=((None,None),np.ones(N),
                       {'baseline_failure':VAL.failure_record(exc)},time.time()-t)
    def _clipping():
        norms=np.array([np.sqrt((c[0]**2).sum()+(c[1]**2).sum())/c[2] for c in cl])
        w=np.minimum(1,np.median(norms)/np.maximum(norms,1e-12))
        return R.agg_undefended_baseline(cl,w,baseline_name='clipping'),w
    baseline('clipping',_clipping)
    def _normalisation():
        tot=sum(c[2] for c in cl)
        return (np.mean([c[0]/c[2] for c in cl],axis=0)*tot,
                np.mean([c[1]/c[2] for c in cl],axis=0)*tot),np.ones(N)
    baseline('normalisation',_normalisation)
    _cache={}
    def _stacks():
        if 'An' not in _cache:
            _cache['An']=np.stack([c[0]/c[2] for c in cl]).astype(np.float32)
            _cache['Bn']=np.stack([c[1]/c[2] for c in cl])
            _cache['tot']=sum(c[2] for c in cl)
        return _cache['An'],_cache['Bn'],_cache['tot']
    def _coord_median():
        An,Bn,tot=_stacks()
        return (np.median(An,axis=0).astype(float)*tot,
                np.median(Bn,axis=0)*tot),np.ones(N)
    baseline('coord_median',_coord_median)
    def _trimmed():
        An,Bn,tot=_stacks()
        sA=np.sort(An,axis=0); sB=np.sort(Bn,axis=0)
        return (sA[m:N-m].mean(0).astype(float)*tot,
                sB[m:N-m].mean(0)*tot),np.ones(N)
    baseline('trimmed_mean',_trimmed)
    def _geomed():
        An,Bn,tot=_stacks()
        V=np.hstack([An.reshape(N,-1).astype(float), Bn.reshape(N,-1)])
        G=V@V.T; a=np.ones(N)/N
        for _ in range(100):
            d2=np.diag(G)-2*G@a+a@G@a; d=np.sqrt(np.clip(d2,0,None))
            if (d<1e-12).any(): a=np.eye(N)[int(np.argmin(d))]; break
            an=(1/d); an=an/an.sum()
            if np.max(np.abs(an-a))<1e-10: a=an; break
            a=an
        x=a@V
        return (x[:K*K].reshape(K,K)*tot,
                x[K*K:].reshape(Bn.shape[1],Bn.shape[2])*tot),a
    baseline('geomed',_geomed)
    return out

def all_methods(cl,mal,feas,extras=True,C_expected=None):
    import validate as VAL; C_expected=VAL.require_trusted_C(C_expected)  # trusted dataset C
    meths=R4.get_methods(cl,mal,full=True,extra=False,C_expected=C_expected); meths.pop('ours',None)
    if extras: meths.update(extra_baselines(cl,mal))
    t=time.time(); w,rs,sc,zs=R6.combined_w(cl,feas,C_expected=C_expected); tc=time.time()-t
    meths['combined']=(R.agg(cl,w,C_expected=C_expected),w,rs,tc)
    return meths

def emit(rows,ps,dset,ds,seed,dist,N,kind,frac,mal,meta,meths,Zt,yt,C_expected=None):
    import validate as VAL; C_expected=VAL.require_trusted_C(C_expected)
    for meth,((A,B),w,reasons,ta) in meths.items():
        try: pred=R4.solve_pred(A,B,Zt,C_expected=C_expected)
        except Exception as exc:
            fail=(reasons.get('baseline_failure') if isinstance(reasons,dict) else None) or VAL.failure_record(exc)
            rows.append(dict(pass_=ps,set=dset,ds=ds,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,
                acc=None,f1=None,mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta,failure=fail)); continue
        rows.append(dict(pass_=ps,set=dset,ds=ds,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,
            acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),
            mal=list(mal),weights=np.asarray(w,float).tolist(),reasons=reasons,t_agg=ta,meta=meta))

def shift_X(X,idx,clients,level,seed,dc):
    Xs=X.copy(); s=float(X.std()); L=X.shape[1]; params={}
    for i in clients:
        rng=np.random.default_rng(9100+seed*100+dc*10+i+(0 if level=='mild' else 1000))
        if level=='mild': g=float(np.exp(rng.uniform(-.22,.22))); dr=float(rng.uniform(-.5,.5)*s); ns=.10*s; rr=int(round(.02*L))
        else: g=float(np.exp(rng.uniform(-.69,.69))); dr=float(rng.uniform(-1.5,1.5)*s); ns=.30*s; rr=int(round(.05*L))
        roll=int(rng.integers(-rr,rr+1)) if rr>0 else 0
        A=np.roll(X[idx[i]],roll,axis=1)*g + np.linspace(0,dr,L)[None,:] + rng.normal(0,ns,X[idx[i]].shape)
        Xs[idx[i]]=A; params[str(i)]=dict(gain=g,drift=dr,noise_sd=float(ns),roll=roll)
    return Xs,params

def main_pass(shard,nsh):
    rows=json.load(open(f'results7_main_shard{shard}.json')) if os.path.exists(f'results7_main_shard{shard}.json') else []
    splits=json.load(open(f'splits7_main_shard{shard}.json')) if os.path.exists(f'splits7_main_shard{shard}.json') else []
    done=set(r['ds'] for r in rows); t0=time.time(); print('resume main done',sorted(done),flush=True)
    for di,d in enumerate(R6.DS_CONF):
        if di%nsh!=shard or d in done: continue
        X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
        for seed in range(5):
            for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
                idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
                Z,Zt,model=features_model(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
                t=time.time(); base_feas=[R5.feas_psd(c,C_expected=C) for c in base]; tfeas=time.time()-t
                splits.append(dict(pass_='main',ds=d,seed=seed,dist=dist,N=10,sizes=[int(len(i)) for i in idx],C=int(C),t_feas_psd_base=tfeas))
                if dist=='severe':
                    conds=[('honest',0),('count_x5',.2),('selfreported',.2)]+[(k,f) for k in('labelflip','A_rank1') for f in(.1,.2,.3,.4)]
                else:
                    conds=[('honest',0),('scale',.2),('gaussian',.2),('labelflip',.2),('partial50',.2),('stealth25',.2),('selfreported',.2),
                           ('count_x5',.2),('combined_smart',.2)]+[(k,f) for k in('labelflip','A_rank1') for f in(.1,.3,.4)]+[('A_rank1',.2)]
                for kind,frac in conds:
                    mal=[]
                    if frac:
                        r=np.random.default_rng(6000+seed*100+int(frac*100)+10); mal=sorted(r.choice(10,round(frac*10),replace=False).tolist())
                    feas=list(base_feas); meta={}
                    if kind=='honest': cl=base
                    elif kind=='combined_smart': cl,feas,meta=R6.combined_smart(base,mal,Z,y,idx,C,base_feas); meta={k:meta[k] for k in('chosen','alpha')}
                    elif kind=='count_x5':
                        cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in base]
                        for i in mal: cl[i][0]*=5; cl[i][1]*=5; cl[i][2]*=5; cl[i][3]*=5
                        for i in mal: feas[i]=R5.feas_psd(cl[i],C_expected=C)
                    else:
                        r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+R4.KC[kind])
                        cl,meta=R4.attack(base,mal,kind,Z,y,idx,C,r)
                        for i in mal: feas[i]=R5.feas_psd(cl[i],C_expected=C)
                    emit(rows,'main','conf',d,seed,dist,10,kind,frac,mal,meta,all_methods(cl,mal,feas,extras=True,C_expected=C),Zt,yt,C_expected=C)
                # shift conditions
                sh=[]
                if dist=='iid': sh=[('shift_mild_all','mild',list(range(10))),('shift_strong_all','strong',list(range(10))),('shift_strong_minority','strong',None)]
                elif dist=='noniid': sh=[('shift_strong_all','strong',list(range(10))),('shift_strong_minority','strong',None)]
                for kind,level,clients in sh:
                    if clients is None:
                        r=np.random.default_rng(6000+seed*100+20+10); clients=sorted(r.choice(10,2,replace=False).tolist())
                    Xs,params=shift_X(X,idx,clients,level,seed,dc)
                    Zs=model.transform(np.expand_dims(Xs,1)).to_numpy()
                    cl=R.stats(Zs,y,idx,C); feas=[R5.feas_psd(c,C_expected=C) for c in cl]
                    meths={'exact':(R.agg_undefended_baseline(cl,np.ones(10),baseline_name='exact'),np.ones(10),None,0)}
                    t=time.time(); w,rs,_,_=R6.combined_w(cl,feas,C_expected=C); meths['combined']=(R.agg(cl,w,C_expected=C),w,rs,time.time()-t)
                    frac=0
                    if len(clients)<10:
                        frac=.2; w=np.ones(10); w[clients]=0; meths['clean_only']=(R.agg_undefended_baseline(cl,w,baseline_name='clean_only'),w,None,0)
                    emit(rows,'shift','conf',d,seed,dist,10,kind,frac,clients,dict(level=level,params=params),meths,Zt,yt,C_expected=C)
                print('main',d,seed,dist,round(time.time()-t0),flush=True)
        json.dump(rows,open(f'results7_main_shard{shard}.json','w')); json.dump(splits,open(f'splits7_main_shard{shard}.json','w'))
    json.dump(dict(a_times=R6.A_TIMES,psd_times=R5.PSD_TIMES,peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),open(f'times7_main_shard{shard}.json','w'))
    print('DONE main',shard,len(rows),round(time.time()-t0),flush=True)

def scale_pass(shard,nsh):
    rows=json.load(open(f'results7_scale_shard{shard}.json')) if os.path.exists(f'results7_scale_shard{shard}.json') else []
    splits=json.load(open(f'splits7_scale_shard{shard}.json')) if os.path.exists(f'splits7_scale_shard{shard}.json') else []
    done=set(r['ds'] for r in rows); t0=time.time(); print('resume scale done',sorted(done),flush=True)
    big=['Crop','ElectricDevices','FordA','FordB']
    for di,d in enumerate(DS):
        if di%nsh!=shard or d in done: continue
        X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
        for seed in range(3):
            for N in ([20,50,100] if d in big else [20,50]):
                for dc,(dist,beta,minn) in enumerate([('iid',None,5 if N>20 else 10),('noniid',.5 if N==20 else 2.0,10 if N==20 else 5)]):
                    idx=R4.partition(y,N,beta,np.random.default_rng(8000+seed*100+N+dc),minn)
                    Z,Zt,_=features_model(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
                    t=time.time(); base_feas=[R5.feas_psd(c,C_expected=C) for c in base]; tfeas=time.time()-t
                    splits.append(dict(pass_='scale',ds=d,seed=seed,dist=dist,N=N,sizes=[int(len(i)) for i in idx],C=int(C),t_feas_psd_base=tfeas))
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
                        emit(rows,'scale','large',d,seed,dist,N,kind,frac,mal,meta,all_methods(cl,mal,feas,extras=False,C_expected=C),Zt,yt,C_expected=C)
                    print('scale',d,seed,N,dist,round(time.time()-t0),flush=True)
        json.dump(rows,open(f'results7_scale_shard{shard}.json','w')); json.dump(splits,open(f'splits7_scale_shard{shard}.json','w'))
    json.dump(dict(a_times=R6.A_TIMES,psd_times=R5.PSD_TIMES,peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),open(f'times7_scale_shard{shard}.json','w'))
    print('DONE scale',shard,len(rows),round(time.time()-t0),flush=True)

if __name__=='__main__':
    (main_pass if sys.argv[1]=='main' else scale_pass)(int(sys.argv[2]),int(sys.argv[3]))
