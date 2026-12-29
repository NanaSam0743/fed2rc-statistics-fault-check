#!/usr/bin/env python3
"""Floor v3 preregistered run 2026-12-28. Cap 4000 CPU-s incl smoke, local only.
Design/gates/cells frozen in PREREGISTRATION.md before execution; Saqib approved run."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import fcntl, json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
P2=os.path.dirname(HERE)
sys.path.insert(0,os.path.join(P2,"pbss_confirmatory_20261228"))
import confirmatory as cf
DATASETS="Adiac CricketZ FiftyWords InlineSkate Crop SmallKitchenAppliances UWaveGestureLibraryY ElectricDevices".split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
CAP=2972.0; BOUND=60.0

def committed_of(Zs,ys,prep):
    out=[]
    for i in range(10):
        salt=(20261228+i).to_bytes(8,"little")
        root=cf.manifest(Zs[i],ys[i],prep["idx"][i],salt)
        out.append((Zs[i],ys[i],prep["idx"][i],salt,root))
    return out

def run_task(task,tol):
    cpu0=time.process_time()
    prep=cf.prepare(task["dataset"],task["seed"],task["dc"],
                    task["distribution"] if task["distribution"]!="shifted" else "noniid",task["beta"])
    if "failure" in prep:
        return dict(task=task,attempted=False,failure=prep["failure"],cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    if task["distribution"]=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=np.clip(Zs[shifted_client]+0.25,0,1)
    clients=[list(cf.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    committed=committed_of(Zs,ys,prep)
    out=dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client,conditions={})
    conds=[("honest",clients,committed,[] if shifted_client<0 else [shifted_client])]
    for ai,kind in enumerate(["moment_mimicry_stats","labelflip_stats","class_targeted_stats"]):
        sub,meta=cf.tamper(kind,clients,committed,prep,mal,
                           np.random.default_rng(20261228+task["seed"]*100+ai))
        conds.append((kind,sub,committed,mal))
    # pre-commit labelflip descriptive: mal labels flipped before commitment
    total=np.bincount(prep["y"],minlength=C); rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    ys2=[y.copy() for y in ys]
    for i in mal:
        y=ys2[i].copy(); y[ys2[i]==rare]=majority; y[ys2[i]==majority]=rare; ys2[i]=y
    clients2=[list(cf.stats_of(Zs[i],ys2[i],C)) for i in range(10)]
    conds.append(("precommit_labelflip",clients2,committed_of(Zs,ys2,prep),mal))
    for name,cl,comm,changed in conds:
        prep.pop("_cache",None)
        ev=cf.evaluate(cl,comm,prep,tol,mal,changed)
        out["conditions"][name]=dict(
            acc=dict(combined=ev["PBSS_C0"]["acc"],bypass=ev["PBSS"]["acc"],
                     statistical=ev["C0"]["acc"],oracle=ev["oracle"]["acc"]),
            weights=dict(combined=ev["PBSS_C0"]["weights"],bypass=ev["PBSS"]["weights"],
                         statistical=ev["C0"]["weights"]),
            verify=ev["PBSS"]["verify"])
    out["cpu_s"]=time.process_time()-cpu0
    return out

def build_tasks(smoke=False):
    if smoke:  # non-confirmatory cell: dataset outside v3 panel, seed outside 100-102
        return [dict(dataset="ECG5000",seed=99,dc=0,distribution="iid",beta=None,id="smoke")]
    tasks=[]
    for seed in [123,124,125]:
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(dataset=ds,seed=seed,dc=dc,distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(cap,smoke_cpu):
    path=os.path.join(HERE,"budget_ledger2.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={})
        tdir=os.path.join(HERE,"tasks2"); os.makedirs(tdir,exist_ok=True)
        for fn in os.listdir(tdir):
            if fn.endswith(".json") and fn[:-5] not in led["done"]:
                try: led["done"][fn[:-5]]=json.load(open(os.path.join(tdir,fn))).get("cpu_s",0)
                except Exception: pass
        led["smoke_cpu"]=smoke_cpu
        led["committed"]=float(sum(led["done"].values()))+smoke_cpu
        led["active"]={k:v for k,v in led["active"].items() if k not in led["done"]}
        claim=None
        for t in build_tasks():
            if t["id"] in led["done"] or t["id"] in led["active"]: continue
            if led["committed"]+sum(led["active"].values())+BOUND<=cap:
                led["active"][t["id"]]=BOUND; claim=t
            break
        tmp=path+".tmp"; json.dump(led,open(tmp,"w"),indent=1); os.replace(tmp,path)
        return claim,led

def ledger_release(tid,cpu,smoke_cpu):
    path=os.path.join(HERE,"budget_ledger2.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX); led=json.load(open(path))
        led["active"].pop(tid,None); led["done"][tid]=cpu
        led["committed"]=float(sum(led["done"].values()))+smoke_cpu
        tmp=path+".tmp"; json.dump(led,open(tmp,"w"),indent=1); os.replace(tmp,path)
        return led

def main():
    tol=json.load(open(os.path.join(cf.CODE,"joint_tolerances_locked.json")))
    if "--smoke" in sys.argv:
        t=build_tasks(smoke=True)[0]; r=run_task(t,tol)
        json.dump(r,open(os.path.join(HERE,"smoke.json"),"w"),indent=1)
        print("smoke attempted",r.get("attempted"),"cpu",round(r["cpu_s"],1),
              r.get("conditions",{}).get("honest",{}).get("acc"),flush=True)
        return
    smoke_cpu=json.load(open(os.path.join(HERE,"smoke.json")))["cpu_s"]
    os.makedirs(os.path.join(HERE,"tasks2"),exist_ok=True)
    while True:
        claim,led=ledger_claim(CAP,smoke_cpu)
        if claim is None:
            print("no claim; committed",round(led["committed"],1),"done",len(led["done"]),flush=True); return
        r=run_task(claim,tol)
        json.dump(r,open(os.path.join(HERE,"tasks2",claim["id"]+".json"),"w"),indent=1)
        led=ledger_release(claim["id"],r["cpu_s"],smoke_cpu)
        print(claim["id"],"attempted",r.get("attempted"),"cpu",round(r["cpu_s"],1),
              "committed",round(led["committed"],1),flush=True)

if __name__=="__main__":
    main()
