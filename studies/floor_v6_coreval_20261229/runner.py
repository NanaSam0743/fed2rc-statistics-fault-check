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
DATASETS=("Adiac EthanolLevel FiftyWords InlineSkate MedicalImages "
          "SwedishLeaf Symbols UWaveGestureLibraryY").split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
CAP=4000.0; BOUND=60.0

def defence(clients,base,prep,tol,changed):
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    C=prep["C"]
    feas=[R5.feas_psd(c,C_expected=C) for c in base]
    jst=[R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base]
    for i in changed:
        feas[i]=R5.feas_psd(clients[i],C_expected=C)
        jst[i]=R8.joint_stats(clients[i][0],clients[i][1],clients[i][3],C_expected=C)
    dv=R14.defence_weights(clients,feas,jst,tol,base,C_expected=C)
    return np.asarray(dv["wA"],float), set(dv["eligible"]), dv

def floor_arms(w,eligible,clients,mal,dv,prep):
    hard=w.copy(); old=np.zeros(10)
    for i in range(10):
        if i in eligible: old[i]=max(w[i],0.25)
    C=prep["C"]
    cands=[("hard",hard),("f25",old)]
    for f in (0.50,0.75):
        v=np.zeros(10)
        for i in range(10):
            if i in eligible: v[i]=max(w[i],f)
        cands.append((f"f{int(f*100)}",v))
    core=[i for i in range(10) if w[i]>=0.75]
    chosen="f25"; losses={}
    if len(core)>=3:
        best=None
        for name,v in cands:
            W=cf.solve_w(clients,v,prep["Zt"],prep["yt"],C)[2]
            L=float(np.mean([(np.trace(W.T@clients[i][0]@W)-2*np.trace(W.T@clients[i][1]))/clients[i][2] for i in core]))
            losses[name]=L
            if best is None or L<best-1e-12:
                best=L; chosen=name
    v6=dict(cands)[chosen]
    oracle=np.ones(10)
    for i in mal: oracle[i]=0.0
    return dict(hard=hard,old_floor=old,floor_v6=v6,oracle=oracle), dict(chosen=chosen,core=core,losses=losses)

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
    committed=[(Zs[i],ys[i],prep["idx"][i],b"", "") for i in range(10)]
    out=dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client,conditions={})
    conds=[("honest",clients,[] if shifted_client<0 else [shifted_client])]
    for ai,kind in enumerate(["moment_mimicry_stats","labelflip_stats","class_targeted_stats"]):
        sub,meta=cf.tamper(kind,clients,committed,prep,mal,
                           np.random.default_rng(20261228+task["seed"]*100+ai))
        conds.append((kind,sub,mal))
    for name,cl,changed in conds:
        w,eligible,dv=defence(cl,clients,prep,tol,changed)
        arms,alpha=floor_arms(w,eligible,cl,mal,dv,prep)
        out["conditions"][name]=dict(
            weights=w.tolist(),eligible=sorted(eligible),alpha=alpha,
            arm_weights={k:v.tolist() for k,v in arms.items()},
            acc={k:cf.solve_w(cl,v,prep["Zt"],prep["yt"],C)[0] for k,v in arms.items()})
    out["cpu_s"]=time.process_time()-cpu0
    return out

def build_tasks(smoke=False):
    if smoke:  # non-confirmatory cell: dataset outside v3 panel, seed outside 100-102
        return [dict(dataset="ECG5000",seed=99,dc=0,distribution="iid",beta=None,id="smoke")]
    tasks=[]
    for seed in [150,151,152]:
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(dataset=ds,seed=seed,dc=dc,distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(cap,smoke_cpu):
    path=os.path.join(HERE,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={})
        tdir=os.path.join(HERE,"tasks"); os.makedirs(tdir,exist_ok=True)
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
    path=os.path.join(HERE,"budget_ledger.json")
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
    os.makedirs(os.path.join(HERE,"tasks"),exist_ok=True)
    while True:
        claim,led=ledger_claim(CAP,smoke_cpu)
        if claim is None:
            print("no claim; committed",round(led["committed"],1),"done",len(led["done"]),flush=True); return
        r=run_task(claim,tol)
        json.dump(r,open(os.path.join(HERE,"tasks",claim["id"]+".json"),"w"),indent=1)
        led=ledger_release(claim["id"],r["cpu_s"],smoke_cpu)
        print(claim["id"],"attempted",r.get("attempted"),"cpu",round(r["cpu_s"],1),
              "committed",round(led["committed"],1),flush=True)

if __name__=="__main__":
    main()
