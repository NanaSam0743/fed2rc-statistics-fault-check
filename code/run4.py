import numpy as np,json,sys,time
import run as R
import validate as VAL
from common import load,DS
from sklearn.metrics import accuracy_score,f1_score
K=924
DS2="ChlorineConcentration DistalPhalanxOutlineAgeGroup DistalPhalanxOutlineCorrect DistalPhalanxTW ECG5000 EthanolLevel FaceAll FiftyWords MiddlePhalanxOutlineAgeGroup MiddlePhalanxOutlineCorrect MixedShapesRegularTrain PLAID ProximalPhalanxOutlineAgeGroup ProximalPhalanxOutlineCorrect ProximalPhalanxTW SemgHandMovementCh2 SemgHandSubjectCh2 ShapesAll Strawberry SwedishLeaf UWaveGestureLibraryAll UWaveGestureLibraryX UWaveGestureLibraryY UWaveGestureLibraryZ".split()
IU=np.triu_indices(K)
def partition(y,N,beta,rng,minn):
 C=len(set(y))
 for a in range(20000):
  idx=[[] for _ in range(N)]
  for c in range(C):
   ii=np.where(y==c)[0];rng.shuffle(ii)
   if beta is None: parts=np.array_split(ii,N)
   else:
    p=rng.dirichlet(beta*np.ones(N));parts=np.split(ii,(np.cumsum(p)*len(ii)).astype(int)[:-1])
   for i,pt in enumerate(parts):idx[i].extend(pt.tolist())
  if min(len(i) for i in idx)>=minn:return [np.array(i) for i in idx]
 raise RuntimeError('partition')
def ours_w(clients,down=3.0,rej=5.0,feas=None,K_expected=None,C_expected=None,client_ids=None,validation_out=None,simulation_feas_basis_clients=None):
 # simulation_feas_basis_clients: ATTACKER-SIMULATION ONLY explicit
 # declaration that precomputed feas reasons describe those basis
 # clients (frozen boundary_eff construction); defence callers must
 # not pass it.  By default feas must be content-bound to the exact
 # client or it is recomputed (Phase 1.1.2, priority 5).
 clients=VAL.snapshot_federation(clients)
 C_expected=VAL.require_trusted_C(C_expected)  # trusted config/metadata only
 # Phase 1.1: step-0 validation first, even if feas was precomputed;
 # invalid clients get weight 0 and never reach median/MAD scoring.
 Kx=K if K_expected is None else K_expected
 results=VAL.validate_federation(clients,Kx,C_expected,client_ids)
 if validation_out is not None: validation_out.extend(results)
 w=np.array([1.0 if r['accepted'] else 0.0 for r in results]); reasons=[[] for _ in clients]
 for i,c in enumerate(clients):
  if not results[i]['accepted']:
   reasons[i].append(results[i]['reason_code']); continue
  if feas is not None:
   if len(feas)!=len(clients): raise ValueError('feas length does not match federation size')
   basis=(simulation_feas_basis_clients[i]
          if simulation_feas_basis_clients is not None else c)
   r=(list(feas[i]) if VAL.is_bound_to(feas[i],'client',
        VAL.client_fingerprint(basis,Kx,C_expected))
      else R.feasibility(c,K_expected=K_expected,C_expected=C_expected,client_id=i))
  else:
   r=R.feasibility(c,K_expected=K_expected,C_expected=C_expected,client_id=i)
  reasons[i]+=list(r)
  if r: w[i]=0
 C=C_expected; scores=np.full(len(clients),np.nan); med={}
 for c in range(C):
  ms=[cl[1][:,c]/cl[3][c] for i,cl in enumerate(clients) if w[i]>0 and cl[3][c]>=3]
  if len(ms)>=5: med[c]=np.median(ms,axis=0)
 for i,cl in enumerate(clients):
  if w[i]==0: continue
  ds=[np.linalg.norm(cl[1][:,c]/cl[3][c]-med[c])/np.sqrt(K) for c in med if cl[3][c]>=3]
  if ds: scores[i]=np.mean(ds)
 ok=~np.isnan(scores)
 if ok.sum()>=5:
  m=np.median(scores[ok]); mad=np.median(np.abs(scores[ok]-m))*1.4826
  if mad>1e-12:
   for i in np.where(ok)[0]:
    z=(scores[i]-m)/mad
    if z>rej: w[i]=0; reasons[i].append('conditional_outlier_reject')
    elif z>down: w[i]=down/z; reasons[i].append('conditional_outlier_downweight')
 return VAL.effective_weights(w,results),reasons  # eligibility immutable
def dnc_w(V,m):
 # Shejwalkar & Houmansadr NDSS21 Alg2: niters=1,c=1; centre, top right singular vector, remove m highest squared projections
 Vc=V-V.mean(0)
 # top right singular vector via eig of Vc Vc^T (N x N), equivalent
 ev,Q=np.linalg.eigh(Vc@Vc.T); u=Q[:,-1]
 s=(u*np.sqrt(max(ev[-1],0)))**2  # squared projections (U*sigma)
 w=np.ones(len(V)); w[np.argsort(s)[-m:]]=0 if m>0 else w
 return w
def vec_summary(cl):
 V=np.stack([np.r_[np.diag(c[0])/c[2],(c[1]/c[2]).ravel()] for c in cl])
 if V.shape[1]>10000:
  r=np.random.default_rng(12345); V=V[:,np.sort(r.choice(V.shape[1],10000,replace=False))]
 return V
def vec_full(cl):
 C=cl[0][1].shape[1]; d=len(IU[0])+K*C
 r=np.random.default_rng(12345); sel=np.sort(r.choice(d,10000,replace=False))
 sa=sel[sel<len(IU[0])]; sb=sel[sel>=len(IU[0])]-len(IU[0])
 return np.stack([np.r_[c[0][IU[0][sa],IU[1][sa]]/c[2],(c[1]/c[2]).ravel()[sb]] for c in cl])
def get_methods(cl,mal,full=True,extra=True,C_expected=None):
 C_expected=VAL.require_trusted_C(C_expected)  # trusted: caller dataset C
 cl=VAL.snapshot_federation(cl)
 N=len(cl); m=len(mal) if mal else max(1,round(.2*N)); out={}
 # Phase 1.1.2 (priorities 1+7): undefended baselines use the
 # explicitly named agg_undefended_baseline and are failure-isolated
 # (out[name]=((None,None),w,{'baseline_failure':record},t)); a
 # baseline crash never aborts or is misreported as defence ('ours',
 # computed through the defence agg boundary with trusted C).
 def add(name,w,reasons=None,defence=False):
  t=time.time()
  if defence:
   AB=R.agg(cl,w,C_expected=C_expected); out[name]=(AB,np.asarray(w,float),reasons,time.time()-t); return
  try:
   AB=R.agg_undefended_baseline(cl,w,baseline_name=name)
   out[name]=(AB,np.asarray(w,float),reasons,time.time()-t)
  except Exception as exc:
   out[name]=((None,None),np.asarray(w,float),
              {'baseline_failure':VAL.failure_record(exc)},time.time()-t)
 def baseline(name,fn):
  t=time.time()
  try: fn()
  except Exception as exc:
   out[name]=((None,None),np.ones(N),
              {'baseline_failure':VAL.failure_record(exc)},time.time()-t)
 t0=time.time(); add('exact',np.ones(N))
 if extra:
  def _clipping():
   t=time.time(); norms=np.array([np.sqrt((c[0]**2).sum()+(c[1]**2).sum())/c[2] for c in cl]); w=np.minimum(1,np.median(norms)/np.maximum(norms,1e-12)); add('clipping',w); out['clipping']=(out['clipping'][0],out['clipping'][1],out['clipping'][2],time.time()-t)
  baseline('clipping',_clipping)
  def _normalisation():
   t=time.time(); tot=sum(c[2] for c in cl); AB=(np.mean([c[0]/c[2] for c in cl],axis=0)*tot,np.mean([c[1]/c[2] for c in cl],axis=0)*tot); out['normalisation']=(AB,np.ones(N),None,time.time()-t)
  baseline('normalisation',_normalisation)
 def _krum():
  t=time.time(); V=vec_summary(cl); D=np.linalg.norm(V[:,None]-V[None],axis=2); np.fill_diagonal(D,np.inf)
  nn=max(1,N-m-2); keep=np.argsort(np.sort(D,axis=1)[:,:nn].sum(1))[:N-m]; w=np.zeros(N); w[keep]=1; add('krum',w); out['krum']=(out['krum'][0],w,out['krum'][2],time.time()-t)
 baseline('krum',_krum)
 def _dnc():
  t=time.time(); V=vec_summary(cl); w=dnc_w(V,m); add('dnc',w); out['dnc']=(out['dnc'][0],w,out['dnc'][2],time.time()-t)
 baseline('dnc',_dnc)
 if full:
  def _dnc_full():
   t=time.time(); w=dnc_w(vec_full(cl),m); add('dnc_full',w); out['dnc_full']=(out['dnc_full'][0],w,out['dnc_full'][2],time.time()-t)
  baseline('dnc_full',_dnc_full)
 t=time.time(); w,reasons=ours_w(cl,C_expected=C_expected); add('ours',w,reasons,defence=True); out['ours']=(out['ours'][0],w,reasons,time.time()-t)
 w=np.ones(N); w[list(mal)]=0; add('oracle',w)
 return out
def solve_pred(A,B,Zt,lam=1.0,K_expected=None,C_expected=None):
 # Phase 1.1.2 final solve guard: expected K (trusted Zt features
 # unless explicit) and trusted C_expected mandatory; snapshot so the
 # exact guarded data is solved.
 if K_expected is None:
  K_expected=Zt.shape[1] if isinstance(Zt,np.ndarray) and Zt.ndim==2 else K
 if isinstance(A,np.ndarray) and not np.ma.is_masked(A): A=VAL.snapshot_array(A)
 if isinstance(B,np.ndarray) and not np.ma.is_masked(B): B=VAL.snapshot_array(B)
 VAL.require_valid_aggregate(A,B,K_expected=K_expected,C_expected=C_expected)
 A=(A+A.T)/2
 try: W=np.linalg.solve(A+lam*np.eye(A.shape[0]),B)
 except np.linalg.LinAlgError: W=np.linalg.lstsq(A+lam*np.eye(A.shape[0]),B,rcond=None)[0]
 W=W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10); return np.argmax(Zt@W,axis=1)
def attack(base,mal,kind,Z,y,idx,C,rng):
 cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in base]; meta={}
 if kind in('boundary_full','boundary_eff'):
  feas=[R.feasibility(c,C_expected=C) for c in base]
  Bf={i:Z[idx[i]].T@np.eye(C)[(y[idx[i]]+1)%C] for i in mal}
  best=None
  for a in np.arange(0,1.001,.01):
   trial=[[c[0],c[1],c[2],c[3]] for c in base]
   for i in mal: trial[i][1]=(1-a)*base[i][1]+a*Bf[i]
   w,_=ours_w(trial,feas=feas,C_expected=C,simulation_feas_basis_clients=base); mw=w[list(mal)]  # attacker simulation, frozen basis declared
   if kind=='boundary_full':
    if (mw==1).all(): best=(a,mw.copy())
   else:
    v=a*mw.mean()
    if best is None or v>best[0]*best[1].mean(): best=(a,mw.copy())
  if best is None: best=(0.0,np.zeros(len(mal)))
  a=float(best[0]); meta={'alpha':a,'sim_mal_weights':best[1].tolist()}
  for i in mal: cl[i][1]=(1-a)*base[i][1]+a*Bf[i]
  return cl,meta
 for i in mal:
  yy=y[idx[i]].copy()
  if kind=='scale': cl[i][0]*=20; cl[i][1]*=20
  elif kind=='gaussian':
   s=np.trace(cl[i][0])/K; cl[i][0]=rng.normal(0,s,cl[i][0].shape); cl[i][1]=rng.normal(0,s,cl[i][1].shape)
  elif kind in('labelflip','partial50','stealth25','selfreported'):
   f={'labelflip':1,'partial50':.5,'stealth25':.25,'selfreported':1}[kind]
   mm=rng.random(len(yy))<f; yy[mm]=(yy[mm]+1)%C; cl[i][1]=Z[idx[i]].T@np.eye(C)[yy]
   if kind=='selfreported': cl[i][0]*=5; cl[i][1]*=5; cl[i][2]*=5; cl[i][3]*=5
  elif kind in('A_rank1','A_anti'):
   d=np.diag(cl[i][0]).copy(); v=np.sqrt(np.clip(d,0,None)); M=np.outer(v,v)
   cl[i][0]=M if kind=='A_rank1' else -M+2*np.diag(d)
 return cl,meta
KC={k:i for i,k in enumerate(['honest','scale','gaussian','labelflip','partial50','stealth25','selfreported','boundary_full','boundary_eff','A_rank1','A_anti'])}
def emit(rows,ds,seed,dist,N,kind,frac,mal,meta,meths,Zt,yt,test='main',C_expected=None):
 C_expected=VAL.require_trusted_C(C_expected)
 for meth,((A,B),w,reasons,ta) in meths.items():
  try:
   pred=solve_pred(A,B,Zt,C_expected=C_expected)
   rows.append(dict(test=test,ds=ds,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),mal=list(mal),weights=np.asarray(w).tolist(),reasons=reasons,t_agg=ta,meta=meta))
  except Exception as exc:  # per-method failure accurately attributed
   fail=(reasons.get('baseline_failure') if isinstance(reasons,dict) else None) or VAL.failure_record(exc)
   rows.append(dict(test=test,ds=ds,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,acc=None,f1=None,mal=list(mal),weights=np.asarray(w).tolist(),reasons=reasons,t_agg=ta,meta=meta,failure=fail))
def run_conds(rows,d,seed,dist,N,base,Z,Zt,y,yt,idx,C,conds,full=True,extra=True,sens=False):
 cache={}
 for kind,frac in conds:
  mal=[]
  if frac: 
   r=np.random.default_rng(6000+seed*100+int(frac*100)+N); mal=sorted(r.choice(N,round(frac*N),replace=False).tolist())
  r=np.random.default_rng(7000+seed*1000+int(frac*100)*10+KC[kind])
  cl,meta=(base,{}) if kind=='honest' else attack(base,mal,kind,Z,y,idx,C,r)
  meths=get_methods(cl,mal,full=full,extra=extra,C_expected=C); emit(rows,d,seed,dist,N,kind,frac,mal,meta,meths,Zt,yt,C_expected=C)
  if sens and (kind=='honest' or (kind=='labelflip' and frac==.2)):
   for dn,rj in [(2,4),(3,5),(4,6),(5,8)]:
    w,reasons=ours_w(cl,dn,rj,C_expected=C); emit(rows,d,seed,dist,N,kind,frac,mal,{'down':dn,'rej':rj},{f'ours_t{dn}_{rj}':(R.agg(cl,w,C_expected=C),w,reasons,0)},Zt,yt,test='sens_thresh',C_expected=C)
   for lam in [1e-3,1e-2,.1,1.,10.]:
    for meth in ['exact','ours','oracle','krum','dnc']:
     (A,B),w,_,_=meths[meth]; pred=solve_pred(A,B,Zt,lam,C_expected=C)
     rows.append(dict(test='sens_lambda',ds=d,seed=seed,dist=dist,N=N,cond=kind,frac=frac,method=meth,lam=lam,acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),mal=list(mal),weights=np.asarray(w).tolist()))
def main():
 part,shard,nsh=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); rows=[]; t0=time.time()
 if part=='ab':
  for di,d in enumerate(DS2):
   if di%nsh!=shard: continue
   X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
   for seed in range(5):
    for dc,(dist,beta) in enumerate([('iid',None),('noniid',.5),('severe',.1)]):
     idx=partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5); Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
     conds=[('honest',0),('labelflip',.2),('boundary_eff',.2),('A_rank1',.2)] if dist=='severe' else [('honest',0),('scale',.2),('gaussian',.2),('labelflip',.1),('labelflip',.2),('labelflip',.3),('labelflip',.4),('partial50',.2),('stealth25',.2),('selfreported',.2),('boundary_full',.2),('boundary_eff',.2),('A_rank1',.2),('A_anti',.2)]
     run_conds(rows,d,seed,dist,10,base,Z,Zt,y,yt,idx,C,conds,sens=(dist!='severe'))
     print(d,seed,dist,round(time.time()-t0),flush=True)
 else:
  big=['Crop','ElectricDevices','FordA','FordB']
  for di,d in enumerate(DS):
   if di%nsh!=shard: continue
   X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
   for seed in range(3):
    for N in ([20,50,100] if d in big else [20,50]):
     for dc,(dist,beta,minn) in enumerate([('iid',None,5 if N>20 else 10),('noniid',.5 if N==20 else 2.0,10 if N==20 else 5)]):
      idx=partition(y,N,beta,np.random.default_rng(8000+seed*100+N+dc),minn); Z,Zt=R.features(X,Xt,idx,seed); base=R.stats(Z,y,idx,C)
      conds=[('honest',0),('labelflip',.1),('labelflip',.2),('labelflip',.3),('labelflip',.4),('scale',.2),('boundary_eff',.2)]
      run_conds(rows,d,seed,dist,N,base,Z,Zt,y,yt,idx,C,conds,full=False,extra=False)
      print(d,seed,N,dist,round(time.time()-t0),flush=True)
 json.dump(rows,open(f'results4_{part}_shard{shard}.json','w')); print('DONE',part,shard,len(rows),round(time.time()-t0))
if __name__=='__main__': main()
