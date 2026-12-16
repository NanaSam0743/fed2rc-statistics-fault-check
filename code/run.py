import numpy as np, json, sys, time, os
from common import *
from sktime.transformations.panel.rocket import MiniRocket
from sklearn.metrics import accuracy_score, f1_score
K=924; N=20; LAM=1.0
def partition(y,nc,dist,rng):
 C=len(set(y))
 for attempt in range(20000):
  idx=[[] for _ in range(nc)]
  for c in range(C):
   ii=np.where(y==c)[0]; rng.shuffle(ii)
   if dist=='iid': parts=np.array_split(ii,nc)
   else:
    p=rng.dirichlet(0.5*np.ones(nc)); cuts=(np.cumsum(p)*len(ii)).astype(int)[:-1]; parts=np.split(ii,cuts)
   for i,pt in enumerate(parts): idx[i].extend(pt.tolist())
  if min(len(i) for i in idx)>=10: return [np.array(i) for i in idx]
 raise RuntimeError('partition')
def features(X,Xt,idx,seed):
 m=MiniRocket(num_kernels=K,random_state=seed); biases=[]
 for i in idx:
  m.fit(np.expand_dims(X[i],1)); biases.append(m.parameters[2].copy())
 m.parameters=(m.parameters[0],m.parameters[1],np.mean(biases,axis=0))
 return m.transform(np.expand_dims(X,1)).to_numpy(), m.transform(np.expand_dims(Xt,1)).to_numpy()
def stats(Z,y,idx,C):
 out=[]
 for i in idx:
  A=Z[i].T@Z[i]; B=Z[i].T@np.eye(C)[y[i]]; out.append([A,B,len(i),np.bincount(y[i],minlength=C).astype(float)])
 return out
def solve_pred(A,B,Zt):
 A=(A+A.T)/2; W=np.linalg.solve(A+LAM*np.eye(K),B); W=W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10)
 return np.argmax(Zt@W,axis=1)
def agg(clients,weights):
 A=sum(w*c[0] for w,c in zip(weights,clients) if w>0); B=sum(w*c[1] for w,c in zip(weights,clients) if w>0); return A,B
def feasibility(c):
 A,B,n,cnt=c; d=np.diag(A); reasons=[]
 if np.linalg.norm(A-A.T)>1e-4*(np.linalg.norm(A)+1e-9): reasons.append('asymmetry')
 if (d<-1e-6).any() or (d>n+1e-4*n).any(): reasons.append('diag_bound')
 if (B<-1e-6).any() or (B>n+1e-4*n).any(): reasons.append('B_bound')
 dc=np.clip(d,0,None); bound=np.sqrt(np.outer(dc,dc))
 if (np.abs(A)>bound*(1+1e-4)+1e-6).mean()>0.001: reasons.append('cauchy_A')
 s=B.sum(1)
 if (s<d-1e-4*n-1e-6).mean()>0.001 or (s**2>n*dc*(1+1e-4)+1e-6).mean()>0.001: reasons.append('B_consistency')
 return reasons
def ours(clients):
 w=np.ones(len(clients)); reasons=[[] for _ in clients]
 for i,c in enumerate(clients):
  r=feasibility(c); reasons[i]+=r
  if r: w[i]=0
 C=clients[0][1].shape[1]; scores=np.full(len(clients),np.nan)
 med={}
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
    if z>5: w[i]=0; reasons[i].append('conditional_outlier_reject')
    elif z>3: w[i]=3/z; reasons[i].append('conditional_outlier_downweight')
 return w,reasons
def methods(clients,mal):
 res={}; flags={}
 res['exact']=agg(clients,np.ones(len(clients)))
 norms=np.array([np.sqrt((c[0]**2).sum()+(c[1]**2).sum())/c[2] for c in clients]); med=np.median(norms)
 w=np.minimum(1,med/np.maximum(norms,1e-12)); res['clipping']=agg(clients,w); flags['clipping']=w.tolist()
 tot=sum(c[2] for c in clients)
 A=np.median(np.stack([c[0]/c[2] for c in clients]).astype(np.float32),axis=0).astype(float)*tot
 B=np.median(np.stack([c[1]/c[2] for c in clients]),axis=0)*tot; res['median']=(A,B)
 V=np.stack([np.r_[np.diag(c[0])/c[2],(c[1]/c[2]).ravel()] for c in clients])
 D=np.linalg.norm(V[:,None]-V[None],axis=2); np.fill_diagonal(D,np.inf)
 score=np.sort(D,axis=1)[:,:13].sum(1); keep=np.argsort(score)[:16]; w=np.zeros(len(clients)); w[keep]=1
 res['krum']=agg(clients,w); flags['krum']=w.tolist()
 w=np.ones(len(clients)); w[list(mal)]=0; res['oracle']=agg(clients,w)
 w,reasons=ours(clients); res['ours']=agg(clients,w); flags['ours']=w.tolist(); flags['reasons']=reasons
 return res,flags
def attack(clients,mal,kind,Z,y,idx,C,rng):
 import copy; cl=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
 for i in mal:
  if kind=='scale': cl[i][0]*=20; cl[i][1]*=20
  elif kind=='gaussian':
   s=np.trace(cl[i][0])/K; cl[i][0]=rng.normal(0,s,cl[i][0].shape); cl[i][1]=rng.normal(0,s,cl[i][1].shape)
  elif kind=='labelflip': cl[i][1]=Z[idx[i]].T@np.eye(C)[(y[idx[i]]+1)%C]
  elif kind=='permuted':
   p=rng.permutation(K); cl[i][0]=cl[i][0][np.ix_(p,p)]; cl[i][1]=cl[i][1][p]
 return cl
def main():
 shard=int(sys.argv[1]); nsh=int(sys.argv[2]); rows=[]; t0=time.time()
 for di,d in enumerate(DS):
  if di%nsh!=shard: continue
  X,y,Xt,yt=load(d); X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
  for seed in range(5):
   # reproduction N=4 iid
   rng=np.random.default_rng(1000+seed); idx=partition(y,4,'iid',rng); Z,Zt=features(X,Xt,idx,seed); cl=stats(Z,y,idx,C)
   Ag=sum(c[0] for c in cl); Bg=sum(c[1] for c in cl); lams=[]; accs=[]
   for i in range(4):
    A=Ag-cl[i][0]; B=Bg-cl[i][1]; ev,Q=np.linalg.eigh((A+A.T)/2); QB=Q.T@B; best=(-1,1.0)
    for lam in np.logspace(-3,0,100):
     W=Q@(QB/(ev[:,None]+lam)); W=W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10)
     a=accuracy_score(y[idx[i]],np.argmax(Z[idx[i]]@W,axis=1))
     if a>best[0] or (a==best[0] and lam>best[1]): best=(a,lam)
    lams.append(best[1]*best[0]); accs.append(best[0])
   lam=sum(lams)/sum(accs); W=np.linalg.solve(Ag+lam*np.eye(K),Bg); W=W/(np.linalg.norm(W,axis=0,keepdims=True)+1e-10)
   pred=np.argmax(Zt@W,axis=1)
   rows.append(dict(ds=d,seed=seed,dist='repro',cond='honest',frac=0,method='upstream_lambda',acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),lam=float(lam)))
   for dist in ['iid','noniid']:
    rng=np.random.default_rng(2000+seed*10+(dist=='noniid')); idx=partition(y,N,dist,rng); Z,Zt=features(X,Xt,idx,seed); base=stats(Z,y,idx,C)
    conds=[('honest',0,[])]
    for frac,nm in [(0.2,4),(0.1,2),(0.3,6)]:
     kinds=['scale','gaussian','labelflip','permuted'] if frac==0.2 else ['scale','labelflip']
     for kind in kinds:
      r=np.random.default_rng(3000+seed*100+int(frac*10)); mal=sorted(r.choice(N,nm,replace=False).tolist()); conds.append((kind,frac,mal))
    for kind,frac,mal in conds:
     r=np.random.default_rng(4000+seed*100+int(frac*10)+hash(kind)%50)
     cl=base if kind=='honest' else attack(base,mal,kind,Z,y,idx,C,r)
     res,flags=methods(cl,mal)
     for meth,(A,B) in res.items():
      pred=solve_pred(A,B,Zt)
      rows.append(dict(ds=d,seed=seed,dist=dist,cond=kind,frac=frac,method=meth,acc=float(accuracy_score(yt,pred)),f1=float(f1_score(yt,pred,average='macro',zero_division=0)),mal=mal,flags=flags if meth=='ours' else None))
    print(d,seed,dist,round(time.time()-t0),flush=True)
 json.dump(rows,open(f'results_shard{shard}.json','w'))
 print('DONE',shard,len(rows),round(time.time()-t0))
if __name__=='__main__': main()
