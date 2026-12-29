import numpy as np,json,sys,time
import run as R
from common import load
from sklearn.metrics import accuracy_score,f1_score
K=924;N=10
DS2="ChlorineConcentration DistalPhalanxOutlineAgeGroup DistalPhalanxOutlineCorrect DistalPhalanxTW ECG5000 EthanolLevel FaceAll FiftyWords MiddlePhalanxOutlineAgeGroup MiddlePhalanxOutlineCorrect MixedShapesRegularTrain PLAID ProximalPhalanxOutlineAgeGroup ProximalPhalanxOutlineCorrect ProximalPhalanxTW SemgHandMovementCh2 SemgHandSubjectCh2 ShapesAll Strawberry SwedishLeaf UWaveGestureLibraryAll UWaveGestureLibraryX UWaveGestureLibraryY UWaveGestureLibraryZ".split()
def partition(y,beta,rng):
 C=len(set(y))
 for a in range(20000):
  idx=[[] for _ in range(N)]
  for c in range(C):
   ii=np.where(y==c)[0];rng.shuffle(ii)
   if beta is None: parts=np.array_split(ii,N)
   else:
    p=rng.dirichlet(beta*np.ones(N));parts=np.split(ii,(np.cumsum(p)*len(ii)).astype(int)[:-1])
   for i,pt in enumerate(parts):idx[i].extend(pt.tolist())
  if min(len(i) for i in idx)>=5:return [np.array(i) for i in idx]
 raise RuntimeError('partition')
def methods(cl,mal,C_expected=None):
 # C_expected trusted dataset class count (main: len(set(y))); never client-inferred
 import validate as VAL; C_expected=VAL.require_trusted_C(C_expected)
 cl=VAL.snapshot_federation(cl)
 res={};flags={}
 # Phase 1.1.2 (priority 7): undefended baselines isolated; a baseline
 # failure is recorded under flags['baseline_failures'] and never
 # aborts/misreports the defence evaluation below.
 def baseline(name,fn):
  try: res[name]=fn()
  except Exception as exc:
   res[name]=(None,None)
   flags.setdefault('baseline_failures',{})[name]=VAL.failure_record(exc)
 baseline('exact',lambda: R.agg_undefended_baseline(cl,np.ones(N),baseline_name='exact'))
 def _clipping():
  norms=np.array([np.sqrt((c[0]**2).sum()+(c[1]**2).sum())/c[2] for c in cl]);w=np.minimum(1,np.median(norms)/np.maximum(norms,1e-12))
  flags['clipping']=w.tolist()
  return R.agg_undefended_baseline(cl,w,baseline_name='clipping')
 baseline('clipping',_clipping)
 def _normalisation():
  tot=sum(c[2] for c in cl);return (np.mean([c[0]/c[2] for c in cl],axis=0)*tot,np.mean([c[1]/c[2] for c in cl],axis=0)*tot)
 baseline('normalisation',_normalisation)
 def _krum():
  V=np.stack([np.r_[np.diag(c[0])/c[2],(c[1]/c[2]).ravel()] for c in cl]);D=np.linalg.norm(V[:,None]-V[None],axis=2);np.fill_diagonal(D,np.inf)
  keep=np.argsort(np.sort(D,axis=1)[:,:6].sum(1))[:8];w=np.zeros(N);w[keep]=1;flags['krum']=w.tolist()
  return R.agg_undefended_baseline(cl,w,baseline_name='krum')
 baseline('krum',_krum)
 def _oracle():
  w=np.ones(N);w[list(mal)]=0;return R.agg_undefended_baseline(cl,w,baseline_name='oracle')
 baseline('oracle',_oracle)
 records=[]; w,reasons=R.ours(cl,C_expected=C_expected,validation_out=records);res['ours']=R.agg(cl,w,C_expected=C_expected);flags['ours']=w.tolist();flags['reasons']=reasons
 wf=np.array([0.0 if R.feasibility(c,C_expected=C_expected) else 1.0 for c in cl]);res['feas_only']=R.agg(cl,wf,C_expected=C_expected)  # Phase 1.1 fail-closed: no all-ones fallback
 # outlier only ablation: restore feasibility-rejected (but validation-
 # accepted) clients to 1 unless outlier flagged.  Phase 1.1.1:
 # validation acceptance is immutable eligibility -- a validation-
 # rejected client stays at exactly 0 and can never be restored here.
 wo=np.zeros(N)
 for i in range(N):
  if not records[i]['accepted']: wo[i]=0.0
  elif any('conditional' in x for x in reasons[i]): wo[i]=w[i]
  else: wo[i]=1.0
 res['outlier_only']=R.agg(cl,wo,C_expected=C_expected)
 return res,flags
def attack(base,mal,kind,Z,y,idx,C,rng):
 cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in base]
 for i in mal:
  yy=y[idx[i]].copy()
  if kind=='scale':cl[i][0]*=20;cl[i][1]*=20
  elif kind=='gaussian':
   s=np.trace(cl[i][0])/K;cl[i][0]=rng.normal(0,s,cl[i][0].shape);cl[i][1]=rng.normal(0,s,cl[i][1].shape)
  elif kind in('labelflip','partial50','stealth25','selfreported'):
   f={'labelflip':1,'partial50':.5,'stealth25':.25,'selfreported':1}[kind]
   m=rng.random(len(yy))<f;yy[m]=(yy[m]+1)%C;cl[i][1]=Z[idx[i]].T@np.eye(C)[yy]
   if kind=='selfreported':cl[i][0]*=5;cl[i][1]*=5;cl[i][2]*=5;cl[i][3]*=5
  elif kind in('mimic50','mimic25'):
   a=.5 if kind=='mimic50' else .25; Bf=Z[idx[i]].T@np.eye(C)[(yy+1)%C]; cl[i][1]=cl[i][1]+a*(Bf-cl[i][1])
  elif kind=='closestswap':
   cnt=cl[i][3]; cs=[c for c in range(C) if cnt[c]>=3]
   if len(cs)>=2:
    best=min(((np.linalg.norm(cl[i][1][:,a]/cnt[a]-cl[i][1][:,b]/cnt[b]),a,b) for a in cs for b in cs if a<b))
    _,a,b=best; yy2=yy.copy(); yy2[yy==a]=b; yy2[yy==b]=a; cl[i][1]=Z[idx[i]].T@np.eye(C)[yy2]
 return cl
def main():
 shard,nsh=int(sys.argv[1]),int(sys.argv[2]);rows=[];t0=time.time()
 for di,d in enumerate(DS2):
  if di%nsh!=shard:continue
  X,y,Xt,yt=load(d);X=np.nan_to_num(X);Xt=np.nan_to_num(Xt);C=len(set(y))
  for seed in range(5):
   for dist,beta in [('iid',None),('noniid',.5),('severe',.1)]:
    rng=np.random.default_rng(5000+seed*10+hash(dist)%7);idx=partition(y,beta,rng);Z,Zt=R.features(X,Xt,idx,seed);base=R.stats(Z,y,idx,C)
    conds=[]
    kinds=[] if dist=='severe' else [('mimic50',.2),('mimic25',.2),('closestswap',.2)]
    for kind,frac in kinds:
     r=np.random.default_rng(6000+seed*100+int(frac*10));mal=sorted(r.choice(N,int(frac*N),replace=False).tolist());conds.append((kind,frac,mal))
    for kind,frac,mal in conds:
     r=np.random.default_rng(7000+seed*100+int(frac*10)+abs(hash(kind))%50)
     cl=base if kind=='honest' else attack(base,mal,kind,Z,y,idx,C,r)
     res,flags=methods(cl,mal,C_expected=C)
     for meth,(A,B) in res.items():
      try: pred=R.solve_pred(A,B,Zt,C_expected=C)
      except Exception as exc:
       import validate as VAL
       rows.append(dict(ds=d,seed=seed,dist=dist,cond=kind,frac=frac,method=meth,acc=None,f1=None,mal=mal,flags=flags if meth=='ours' else None,
        failure=flags.get('baseline_failures',{}).get(meth) or VAL.failure_record(exc))); continue
      rows.append(dict(ds=d,seed=seed,dist=dist,cond=kind,frac=frac,method=meth,acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),mal=mal,flags=flags if meth=='ours' else None))
    print(d,seed,dist,round(time.time()-t0),flush=True)
 json.dump(rows,open(f'results3_shard{shard}.json','w'));print('DONE',shard,len(rows),round(time.time()-t0))
if __name__=='__main__':main()
