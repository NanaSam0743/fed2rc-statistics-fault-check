#!/usr/bin/env python3
"""Remaining weaknesses FULL UCR confirmatory. Cap 4000 CPU-s, local only."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import fcntl, hashlib, hmac, json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
P2=os.path.dirname(HERE); GOAL=os.path.dirname(P2)
sys.path.insert(0,os.path.join(P2,"pbss_confirmatory_20261228"))
import confirmatory as cf
DATASETS="CricketZ FiftyWords InlineSkate Crop SmallKitchenAppliances UWaveGestureLibraryY".split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
CAP=2000.0; BOUND=60.0
AUTH_KEY=b"enrolment-authority-simulation-key-20261228"
MAC_KEY=b"share-mac-simulation-key-20261228"

def defence(clients,base,prep,tol,changed):
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    C=prep["C"]
    feas=[R5.feas_psd(c,C_expected=C) for c in base]
    jst=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
    for i in changed:
        feas[i]=R5.feas_psd(clients[i],C_expected=C)
        jst[i]=R8.joint_stats(clients[i][0],clients[i][1],clients[i][3],C_expected=C)
    dv=R14.defence_weights(clients,feas,jst,tol,base,C_expected=C)
    return np.asarray(dv["wA"],float), set(dv["eligible"])

def floor_arms(w,eligible):
    hard=w.copy(); old=np.zeros(10); v2=np.zeros(10)
    for i in range(10):
        if i in eligible:
            old[i]=max(w[i],0.25)
            v2[i]=0.0 if w[i]<0.2 else (1.0 if w[i]>0.5 else 0.1+0.4*w[i])
    return dict(hard=hard,old_floor=old,floor_v2=v2)

def manifest_msg(ds,seed,dist,i,n,counts,nonce):
    return f"{ds}|{seed}|{dist}|{i}|{n}|{','.join(str(int(c)) for c in counts)}|{nonce}".encode()
def sign(msg,key=AUTH_KEY): return hmac.new(key,msg,hashlib.sha256).hexdigest()

def counts_study(task,clients,rng):
    ds,seed,dist=task["dataset"],task["seed"],task["distribution"]
    honest_ok=0; det={k:[0,0] for k in ["inflate","swap","replay","forged"]}; mat={k:[0,0] for k in det}
    for i,c in enumerate(clients):
        n=int(c[2]); counts=np.asarray(c[3],float); nonce=rng.bytes(8).hex()
        msg=manifest_msg(ds,seed,dist,i,n,counts,nonce); sig=sign(msg)
        honest_ok+= int(hmac.compare_digest(sign(msg),sig))
        # inflate
        m2=manifest_msg(ds,seed,dist,i,int(n*1.5)+1,counts,nonce)
        d=int(not hmac.compare_digest(sign(m2),sig)); det["inflate"][0]+=d; det["inflate"][1]+=1
        if m2!=msg: mat["inflate"][0]+=d; mat["inflate"][1]+=1
        # swap class counts (material only if counts differ; still a tamper cell)
        cs=counts.copy()
        if len(cs)>=2: cs[0],cs[-1]=counts[-1],counts[0]
        m3=manifest_msg(ds,seed,dist,i,n,cs,nonce)
        d=int(not hmac.compare_digest(sign(m3),sig)); det["swap"][0]+=d; det["swap"][1]+=1
        if m3!=msg: mat["swap"][0]+=d; mat["swap"][1]+=1
        # replay: manifest from another seed presented here
        m4=manifest_msg(ds,seed+1000,dist,i,n,counts,nonce)
        d=int(not hmac.compare_digest(sign(msg),sign(m4))); det["replay"][0]+=d; det["replay"][1]+=1
        if m4!=msg: mat["replay"][0]+=d; mat["replay"][1]+=1
        # forged key
        d=int(not hmac.compare_digest(sign(msg,b"attacker-key"),sig)); det["forged"][0]+=d; det["forged"][1]+=1
        mat["forged"][0]+=d; mat["forged"][1]+=1
    return dict(honest_ok=honest_ok,honest_tot=10,detect=det,material=mat)

def privacy_study(clients,prep,rng):
    # additive shares of A,B per client; aggregate exactness + accuracy
    C=prep["C"]; aggA=np.zeros_like(clients[0][0]); aggB=np.zeros_like(clients[0][1])
    plainA=sum(c[0] for c in clients); plainB=sum(c[1] for c in clients)
    corrs=[]; det=0; tot=0
    for c in clients:
        for M,isA in [(c[0],True),(c[1],False)]:
            scale=float(np.std(M))+1e-12
            s1=rng.normal(0,scale,M.shape); s2=rng.normal(0,scale,M.shape); s3=M-s1-s2
            if isA:
                aggA+=s1+s2+s3
                a=M.ravel()[::997]; s=s1.ravel()[::997]
                if np.std(a)>0 and np.std(s)>0: corrs.append(float(np.corrcoef(a,s)[0,1]))
            else:
                aggB+=s1+s2+s3
            mac=hmac.new(MAC_KEY,np.ascontiguousarray(s1).tobytes(),hashlib.sha256).hexdigest()
            s1t=s1.copy(); s1t.flat[0]+=0.01*np.linalg.norm(M)
            mact=hmac.new(MAC_KEY,np.ascontiguousarray(s1t).tobytes(),hashlib.sha256).hexdigest()
            det+=int(not hmac.compare_digest(mac,mact)); tot+=1
    relA=float(np.linalg.norm(aggA-plainA)/(np.linalg.norm(plainA)+1e-12))
    relB=float(np.linalg.norm(aggB-plainB)/(np.linalg.norm(plainB)+1e-12))
    def acc_of(A,B):
        W=np.linalg.solve((A+A.T)/2+np.eye(A.shape[0]),B)
        return float(np.mean(np.argmax(prep["Zt"]@W,axis=1)==prep["yt"]))
    return dict(rel_err=max(relA,relB),acc_shared=acc_of(aggA,aggB),
                acc_plain=acc_of(plainA,plainB),share_corr_mean=float(np.mean(corrs)) if corrs else None,
                share_corr_maxabs=float(np.max(np.abs(corrs))) if corrs else None,
                tamper_detect=det,tamper_tot=tot)

def run_task(task,tol):
    cpu0=time.process_time()
    prep=cf.prepare(task["dataset"],task["seed"],task["dc"],
                    task["distribution"] if task["distribution"]!="shifted" else "noniid",task["beta"])
    if "failure" in prep:
        return dict(task=task,attempted=False,failure=prep["failure"],cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    rng=np.random.default_rng(20261229+task["seed"]*1000+task["dc"])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    if task["distribution"]=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=np.clip(Zs[shifted_client]+0.25,0,1)
    clients=[list(cf.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    committed=[(Zs[i],ys[i],prep["idx"][i],b"", "") for i in range(10)]
    out=dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client)
    out["counts"]=counts_study(task,clients,rng)
    out["privacy"]=privacy_study(clients,prep,rng)
    out["cpu_s"]=time.process_time()-cpu0
    return out

def build_tasks(smoke=False):
    if smoke:
        return [dict(dataset="Computers",seed=98,dc=0,distribution="iid",beta=None,id="smoke")]
    tasks=[]
    for seed in [93,94,95]:
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(dataset=ds,seed=seed,dc=dc,distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(cap):
    path=os.path.join(HERE,"budget_ledger2.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={})
        tdir=os.path.join(HERE,"tasks2")
        for fn in os.listdir(tdir):
            if fn.endswith(".json") and fn[:-5] not in led["done"]:
                try: led["done"][fn[:-5]]=json.load(open(os.path.join(tdir,fn))).get("cpu_s",0)
                except Exception: pass
        led["committed"]=float(sum(led["done"].values()))
        led["active"]={k:v for k,v in led["active"].items() if k not in led["done"]}
        claim=None
        for t in build_tasks():
            if t["id"] in led["done"] or t["id"] in led["active"]: continue
            if led["committed"]+sum(led["active"].values())+BOUND<=cap:
                led["active"][t["id"]]=BOUND; claim=t
            break
        tmp=path+".tmp"; json.dump(led,open(tmp,"w"),indent=1); os.replace(tmp,path)
        return claim,led

def ledger_release(tid,cpu):
    path=os.path.join(HERE,"budget_ledger2.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX); led=json.load(open(path))
        led["active"].pop(tid,None); led["done"][tid]=cpu
        led["committed"]=float(sum(led["done"].values()))
        tmp=path+".tmp"; json.dump(led,open(tmp,"w"),indent=1); os.replace(tmp,path)
        return led

def main():
    tol=json.load(open(os.path.join(cf.CODE,"joint_tolerances_locked.json")))
    if "--smoke" in sys.argv:
        t=build_tasks(smoke=True)[0]; r=run_task(t,tol)
        json.dump(r,open(os.path.join(HERE,"smoke.json"),"w"),indent=1)
        print("smoke attempted",r.get("attempted"),"cpu",round(r["cpu_s"],1),
              r.get("counts"),r.get("privacy"))
        return
    while True:
        claim,led=ledger_claim(CAP)
        if claim is None:
            print("no claim; committed",round(led["committed"],1),"done",len(led["done"])); return
        r=run_task(claim,tol)
        json.dump(r,open(os.path.join(HERE,"tasks2",claim["id"]+".json"),"w"),indent=1)
        led=ledger_release(claim["id"],r["cpu_s"])
        print(claim["id"],"attempted",r.get("attempted"),"cpu",round(r["cpu_s"],1),
              "committed",round(led["committed"],1),flush=True)

if __name__=="__main__":
    main()
