#!/usr/bin/env python3
"""Fed2RC PBSS confirmatory, cap 3500 CPU-s, preregistered 2026-12-28."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, fcntl, hashlib, json, resource, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
GOAL=os.environ.get("FED2RC_GOAL",os.path.dirname(os.path.dirname(HERE)))
P2=os.path.join(GOAL,"studies"); CODE=os.path.join(GOAL,"code")
sys.path.insert(0,CODE); sys.path.insert(0,P2)
K=924; LAM=1.0; BOUND=45.0; TOL=1e-8
DATASETS="CricketX FaceAll HandOutlines LargeKitchenAppliances RefrigerationDevices ScreenType Strawberry UWaveGestureLibraryX".split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
ATTACKS=["pair_gram_perm","scale","gaussian","labelflip_stats",
         "class_targeted_stats","moment_mimicry_stats","adaptive_tol"]
MATERIAL=ATTACKS[:-1]

def merkle(leaves):
    if not leaves: return hashlib.sha256(b"empty").hexdigest()
    cur=leaves[:]
    while len(cur)>1:
        nxt=[]
        for i in range(0,len(cur),2):
            a=cur[i]; b=cur[i+1] if i+1<len(cur) else a
            nxt.append(hashlib.sha256(bytes.fromhex(a)+bytes.fromhex(b)).hexdigest())
        cur=nxt
    return cur[0]

def manifest(Zi, yi, idx_i, salt):
    leaves=[]
    for j in range(len(yi)):
        h=hashlib.sha256()
        h.update(salt); h.update(int(idx_i[j]).to_bytes(8,'little'))
        h.update(int(yi[j]).to_bytes(4,'little'))
        h.update(np.ascontiguousarray(Zi[j],dtype=np.float64).tobytes())
        leaves.append(h.hexdigest())
    return merkle(leaves)

def stats_of(Zi, yi, C):
    A=Zi.T@Zi; B=Zi.T@np.eye(C)[yi]
    return A,B,len(yi),np.bincount(yi,minlength=C).astype(float)

def verify(sub, Zi, yi, idx_i, salt, root, C, cached=None):
    """sub=(A,B,n,counts). Returns (accept, rel_diff, root_ok).
    cached=(root_ok,(A,B,n,counts)) exact-equivalence cache, same values."""
    if cached is not None:
        root_ok,(A,B,n,counts)=cached
    else:
        root_ok = (manifest(Zi, yi, idx_i, salt)==root)
        A,B,n,counts=stats_of(Zi, yi, C)
    if sub[2]!=n or not np.array_equal(np.asarray(sub[3],float),counts):
        return False, float('inf'), root_ok
    ra=np.linalg.norm(sub[0]-A)/(np.linalg.norm(A)+1e-12)
    rb=np.linalg.norm(sub[1]-B)/(np.linalg.norm(B)+1e-12)
    rel=float(max(ra,rb))
    return bool(root_ok and rel<=TOL), rel, root_ok

def prepare(ds,seed,dc,dist,beta):
    import common; common.BASE=os.path.join(GOAL,"code")
    from common import load
    import run as R, run4 as R4, run5 as R5, run8_joint as R8
    X,y,Xt,yt=load(ds); np.nan_to_num(X,copy=False); np.nan_to_num(Xt,copy=False)
    C=int(len(set(y)))
    try:
        idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
    except RuntimeError:
        return {"failure":dict(ds=ds,seed=seed,dist=dist,reason="partition failed 20000 cap")}
    Z,Zt=R.features(X,Xt,idx,seed)
    r=np.random.default_rng(6000+seed*100+20+10)
    mal=sorted(r.choice(10,2,replace=False).tolist())
    return dict(ds=ds,seed=seed,dist=dist,dc=dc,beta=beta,idx=idx,Z=Z,Zt=Zt,y=y,yt=yt,
                C=C,mal=mal)

def solve_w(clients,w,Zt,yt,C):
    A=sum(wi*c[0] for wi,c in zip(w,clients) if wi>0)
    B=sum(wi*c[1] for wi,c in zip(w,clients) if wi>0)
    W=np.linalg.solve((A+A.T)/2+LAM*np.eye(K),B)
    pred=np.argmax(Zt@W,axis=1)
    per=[float(np.mean(pred[yt==c]==yt[yt==c])) if np.any(yt==c) else None for c in range(C)]
    return float(np.mean(pred==yt)),per,W

def c0_weights(clients,base_clients,prep,tol,changed):
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    C=prep["C"]
    feas=[R5.feas_psd(c,C_expected=C) for c in base_clients]
    jst=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base_clients]
    for i in changed:
        feas[i]=R5.feas_psd(clients[i],C_expected=C)
        jst[i]=R8.joint_stats(clients[i][0],clients[i][1],clients[i][3],C_expected=C)
    dv=R14.defence_weights(clients,feas,jst,tol,base_clients,C_expected=C)
    return np.asarray(dv["wA"],float)

def evaluate(clients,committed,prep,tol,mal,changed):
    """committed: list of (Zi,yi,idx_i,salt,root) audit records."""
    C=prep["C"]; out={}
    cache=prep.get("_cache")
    if cache is None or cache[0] is not committed:
        cache=(committed,[(manifest(c[0],c[1],c[2],c[3])==c[4],stats_of(c[0],c[1],C)) for c in committed])
        prep["_cache"]=cache
    ver=[verify(clients[i],*committed[i],C,cached=cache[1][i]) for i in range(10)]
    w_pbss=np.array([1.0 if v[0] else 0.0 for v in ver])
    acc,per,_=solve_w(clients,w_pbss,prep["Zt"],prep["yt"],C)
    out["PBSS"]=dict(acc=acc,per_class=per,weights=w_pbss.tolist(),
                     verify=[dict(accept=bool(v[0]),rel=v[1],root_ok=bool(v[2])) for v in ver])
    w0=c0_weights(clients,[cache[1][i][1] for i in range(10)],prep,tol,changed)
    acc,per,_=solve_w(clients,w0,prep["Zt"],prep["yt"],C)
    out["C0"]=dict(acc=acc,per_class=per,weights=w0.tolist())
    wpc=w_pbss*w0
    acc,per,_=solve_w(clients,wpc,prep["Zt"],prep["yt"],C)
    out["PBSS_C0"]=dict(acc=acc,per_class=per,weights=wpc.tolist())
    wo=np.ones(10)
    for i in mal: wo[i]=0.0
    acc,per,_=solve_w(clients,wo,prep["Zt"],prep["yt"],C)
    out["oracle"]=dict(acc=acc,per_class=per,weights=wo.tolist())
    return out

def tamper(kind,clients,committed,prep,mal,rng):
    C=prep["C"]; sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    for i in mal:
        Zi,yi=committed[i][0],committed[i][1]
        if kind=="pair_gram_perm":
            sub[i][1]=sub[i][1][:,[(c+1)%C for c in range(C)]]
        elif kind=="scale":
            sub[i][0]*=4.0; sub[i][1]*=4.0
        elif kind=="gaussian":
            G=rng.normal(0,1,(K,K)); G=(G+G.T)/2
            sub[i][0]+=0.1*np.linalg.norm(sub[i][0])/np.linalg.norm(G)*G
            sub[i][1]+=0.1*np.linalg.norm(sub[i][1])/np.sqrt(K*C)*rng.normal(0,1,(K,C))
        elif kind=="labelflip_stats":
            B=sub[i][1].copy(); B[:,rare]=sub[i][1][:,majority]; B[:,majority]=sub[i][1][:,rare]
            sub[i][1]=B
        elif kind=="class_targeted_stats":
            sub[i][1][:,rare]=sub[i][1][:,majority]
        elif kind=="moment_mimicry_stats":
            mus=np.zeros((C,K)); cnts=np.bincount(yi,minlength=C).astype(float)
            for c in range(C):
                if np.any(yi==c): mus[c]=Zi[yi==c].mean(0)
            for c in range(C):
                if cnts[c]>0: sub[i][1][:,c]+=cnts[c]*0.5*(mus[(c+1)%C]-mus[c])
        elif kind=="adaptive_tol":
            d=rng.normal(0,1,(K,C)); d*= (5e-9*np.linalg.norm(sub[i][1]))/np.linalg.norm(d)
            sub[i][1]+=d
    return sub,dict(rare=rare,majority=majority)

def synthetic():
    rng=np.random.default_rng(11); res=[]
    for trial,(n,C) in enumerate([(120,3),(200,5)]):
        Z=rng.random((n,K)); y=rng.integers(0,C,n)
        idx=np.array_split(rng.permutation(n),10)
        clients=[]; committed=[]
        for i in range(10):
            Zi,yi=Z[idx[i]],y[idx[i]]; salt=rng.bytes(16)
            root=manifest(Zi,yi,idx[i],salt)
            clients.append(list(stats_of(Zi,yi,C)))
            committed.append((Zi,yi,idx[i],salt,root))
        ver=[verify(clients[i],*committed[i],C) for i in range(10)]
        acc,per,W=solve_w(clients,np.ones(10),Z,y,C)
        W0=np.linalg.solve(Z.T@Z+LAM*np.eye(K),Z.T@np.eye(C)[y])
        # single-record label tamper in submitted stats
        sub=[list(c) for c in clients]
        Zi,yi=committed[0][0],committed[0][1].copy(); yi[0]=(yi[0]+1)%C
        sub[0]=list(stats_of(Zi,yi,C))
        det=not verify(sub[0],*committed[0],C)[0]
        res.append(dict(trial=trial,max_W_diff=float(np.max(np.abs(W-W0))),
                        honest_accept=int(sum(v[0] for v in ver)),
                        root_ok=int(sum(v[2] for v in ver)),
                        label_tamper_detected=bool(det),
                        ok=bool(np.max(np.abs(W-W0))<1e-8 and all(v[0] for v in ver) and det)))
    return res

def run_task(task,tol):
    cpu0=time.process_time()
    if task["kind"]=="synthetic":
        return dict(task=task,synthetic=synthetic(),cpu_s=time.process_time()-cpu0)
    prep=prepare(task["dataset"],task["seed"],task["dc"],
                 task["distribution"] if task["distribution"]!="shifted" else "noniid",task["beta"])
    if "failure" in prep:
        return dict(task=task,attempted=False,failure=prep["failure"],cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    rng=np.random.default_rng(20261228+task["seed"]*1000+task["dc"])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    if task["distribution"]=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=np.clip(Zs[shifted_client]+0.25,0,1)  # before commitment
    committed=[]; clients=[]
    for i in range(10):
        salt=rng.bytes(16)
        root=manifest(Zs[i],ys[i],prep["idx"][i],salt)
        committed.append((Zs[i],ys[i],prep["idx"][i],salt,root))
        clients.append(list(stats_of(Zs[i],ys[i],C)))
    out=dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client,
             honest=evaluate(clients,committed,prep,tol,[],[shifted_client] if shifted_client>=0 else []),
             attacks={})
    for ai,kind in enumerate(ATTACKS):
        sub,meta=tamper(kind,clients,committed,prep,mal,
                        np.random.default_rng(20261228+task["seed"]*100+ai))
        out["attacks"][kind]=dict(meta=meta,arms=evaluate(sub,committed,prep,tol,mal,mal))
    # pre-commit poisoning boundary: labels flipped before commitment
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    committed_p=list(committed); clients_p=[list(c) for c in clients]
    for i in mal:
        yp=ys[i].copy(); yp[yp==rare]=majority
        salt=rng.bytes(16)
        root=manifest(Zs[i],yp,prep["idx"][i],salt)
        committed_p[i]=(Zs[i],yp,prep["idx"][i],salt,root)
        clients_p[i]=list(stats_of(Zs[i],yp,C))
    out["precommit_poison"]=dict(rare=rare,majority=majority,
        arms=evaluate(clients_p,committed_p,prep,tol,mal,mal))
    out["cpu_s"]=time.process_time()-cpu0
    out["peak_rss_kb"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return out

def build_tasks():
    tasks=[dict(kind="synthetic",id="synthetic")]
    for seed in [50,51,52]:
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(kind="split",dataset=ds,seed=seed,dc=dc,distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(outdir,cap,thesis_pid):
    path=os.path.join(outdir,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={})
        for fn in os.listdir(os.path.join(outdir,"tasks")):
            if fn.endswith(".json") and fn[:-5] not in led["done"]:
                try: led["done"][fn[:-5]]=json.load(open(os.path.join(outdir,"tasks",fn))).get("cpu_s",0)
                except Exception: pass
        led["committed"]=float(sum(led["done"].values()))
        led["active"]={k:v for k,v in led["active"].items() if k not in led["done"]}
        claim=None
        for t in build_tasks():
            if t["id"] in led["done"] or t["id"] in led["active"]: continue
            if led["committed"]+sum(led["active"].values())+BOUND<=cap:
                if thesis_pid and not os.path.exists(f"/proc/{thesis_pid}"):
                    raise SystemExit("thesis pid missing, stop")
                mem=[l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0]
                if int(mem.split()[1])<4*1024*1024: raise SystemExit("low memory, stop")
                led["active"][t["id"]]=BOUND; claim=t
            break
        tmp=path+".tmp"
        with open(tmp,"w") as f: json.dump(led,f,indent=1)
        os.replace(tmp,path); return claim,led

def ledger_release(outdir,tid,cpu):
    path=os.path.join(outdir,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX); led=json.load(open(path))
        led["active"].pop(tid,None); led["done"][tid]=cpu
        led["committed"]=float(sum(led["done"].values()))
        tmp=path+".tmp"
        with open(tmp,"w") as f: json.dump(led,f,indent=1)
        os.replace(tmp,path); return led

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--outdir",required=True)
    ap.add_argument("--cap",type=float,default=3500); ap.add_argument("--thesis-pid",type=int,default=34131)
    ap.add_argument("--max-tasks",type=int,default=0); ap.add_argument("--smoke",action="store_true")
    args=ap.parse_args(); os.makedirs(os.path.join(args.outdir,"tasks"),exist_ok=True)
    tol=json.load(open(os.path.join(CODE,"joint_tolerances_locked.json")))
    if args.smoke:
        t0=time.process_time()
        out=run_task(dict(kind="split",dataset="Computers",seed=99,dc=0,distribution="iid",beta=None,id="smoke"),tol)
        print("smoke attempted",out.get("attempted"),"cpu",round(time.process_time()-t0,2),
              "attacks",sorted(out.get("attacks",{}).keys()),
              "honest_pbss",out.get("honest",{}).get("PBSS",{}).get("acc")); return
    sched=dict(tasks=[t["id"] for t in build_tasks()],cap=args.cap,bound=BOUND,
        prereg_sha256=hashlib.sha256(open(os.path.join(HERE,"PREREGISTRATION.md"),"rb").read()).hexdigest())
    with open(os.path.join(args.outdir,"schedule.json"),"w") as f: json.dump(sched,f,indent=1)
    done=0
    while True:
        if args.max_tasks and done>=args.max_tasks: print("max tasks reached"); return
        claim,led=ledger_claim(args.outdir,args.cap,args.thesis_pid)
        if claim is None:
            print("no claim committed",led["committed"],"done",len(led["done"]),"active",led["active"],flush=True); return
        print("claim",claim["id"],"committed",round(led["committed"],1),flush=True)
        try: out=run_task(claim,tol)
        except Exception as e: out=dict(task=claim,attempted=True,failure=f"{type(e).__name__}: {e}",cpu_s=0)
        path=os.path.join(args.outdir,"tasks",claim["id"]+".json"); tmp=path+f".tmp{os.getpid()}"
        with open(tmp,"w") as f: json.dump(out,f)
        os.replace(tmp,path)
        led=ledger_release(args.outdir,claim["id"],float(out.get("cpu_s",0))); done+=1
        print("done",claim["id"],"cpu",round(out.get("cpu_s",0),1),"committed",round(led["committed"],1),flush=True)

if __name__=="__main__": main()
