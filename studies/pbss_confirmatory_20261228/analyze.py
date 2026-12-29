#!/usr/bin/env python3
import json, os, sys, math
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
outdir=sys.argv[1] if len(sys.argv)>1 else os.path.join(HERE,"out")
smoke_cpu=float(sys.argv[2]) if len(sys.argv)>2 else 0.0
tasks=[]
for fn in sorted(os.listdir(os.path.join(outdir,"tasks"))):
    if fn.endswith(".json"): tasks.append(json.load(open(os.path.join(outdir,"tasks",fn))))
led=json.load(open(os.path.join(outdir,"budget_ledger.json")))
syn=[t for t in tasks if t["task"]["kind"]=="synthetic"]
splits=[t for t in tasks if t["task"]["kind"]=="split"]
att=[t for t in splits if t.get("attempted")]
fails=[t for t in splits if not t.get("attempted")]
MATERIAL=["pair_gram_perm","scale","gaussian","labelflip_stats","class_targeted_stats","moment_mimicry_stats"]

def wilson(d,n):
    if not n: return None
    z=1.96; p=d/n; den=1+z*z/n
    c=(p+z*z/(2*n))/den; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,c-h),min(1,c+h)]

def summ(rows):
    if not rows: return {}
    def contrast(arm,cond=lambda t:True):
        v=[100*(t["honest"][arm]["acc"]-t["honest"]["C0"]["acc"]) for t in rows if cond(t)]
        return float(np.mean(v)) if v else None
    mincost={}
    for arm in ["PBSS","PBSS_C0"]:
        v=[]
        for t in rows:
            rare=t["precommit_poison"]["rare"]
            a=t["honest"][arm]["per_class"][rare]; b=t["honest"]["C0"]["per_class"][rare]
            if a is not None and b is not None: v.append(100*(a-b))
        mincost[arm]=float(np.mean(v)) if v else None
    false_rej=sum(1 for t in rows for v in t["honest"]["PBSS"]["verify"] if not v["accept"])
    honest_n=sum(len(t["honest"]["PBSS"]["verify"]) for t in rows)
    root_ok=sum(1 for t in rows for v in t["honest"]["PBSS"]["verify"] if v["root_ok"])
    max_rel=max(v["rel"] for t in rows for v in t["honest"]["PBSS"]["verify"])
    shifted=[t for t in rows if t["task"]["distribution"]=="shifted" and t["shifted_client"]>=0]
    det={}; dmg={}
    for kind in MATERIAL+["adaptive_tol"]:
        cells=[t["attacks"][kind]["arms"]["PBSS"]["verify"][i] for t in rows for i in t["mal"]]
        realised=[v for v in cells if v["rel"]>1e-8]
        d=sum(1 for v in realised if not v["accept"]); n=len(realised)
        det[kind]=dict(detected=d,n=n,rate=d/n if n else None,wilson95=wilson(d,n),
                       noop_cells=len(cells)-n,total_cells=len(cells))
        dmg[kind]={arm:float(np.mean([100*(t["honest"][arm]["acc"]-t["attacks"][kind]["arms"][arm]["acc"]) for t in rows]))
                   for arm in ["PBSS","C0","PBSS_C0"]}
    md=sum(det[k]["detected"] for k in MATERIAL); mn=sum(det[k]["n"] for k in MATERIAL)
    hon={arm:float(np.mean([t["honest"][arm]["acc"] for t in rows])) for arm in ["PBSS","C0","PBSS_C0","oracle"]}
    pre={arm:float(np.mean([t["precommit_poison"]["arms"][arm]["acc"] for t in rows])) for arm in ["PBSS","C0","PBSS_C0"]}
    return dict(
        n_tasks=len(rows),
        honest_acc=hon,
        honest_contrast_pp={arm:contrast(arm) for arm in ["PBSS","PBSS_C0"]},
        severe_contrast_pp={arm:contrast(arm,lambda t:t["task"]["distribution"]=="severe") for arm in ["PBSS","PBSS_C0"]},
        minority_contrast_pp=mincost,
        false_rejection=dict(rejected=false_rej,n=honest_n,rate=false_rej/honest_n if honest_n else None),
        root_ok=dict(ok=root_ok,n=honest_n), honest_max_rel=max_rel,
        shifted=dict(n=len(shifted),
            pbss_rej_rate=float(np.mean([0 if t["honest"]["PBSS"]["verify"][t["shifted_client"]]["accept"] else 1 for t in shifted])) if shifted else None,
            c0_rej_rate=float(np.mean([1 if t["honest"]["C0"]["weights"][t["shifted_client"]]<0.5 else 0 for t in shifted])) if shifted else None,
            pbss_c0_rej_rate=float(np.mean([1 if t["honest"]["PBSS_C0"]["weights"][t["shifted_client"]]<0.5 else 0 for t in shifted])) if shifted else None),
        pbss_c0_honest_downweight_rate=float(np.mean([1 if w<0.5 else 0 for t in rows for w in t["honest"]["PBSS_C0"]["weights"]])),
        detection=det,
        material_detection=dict(detected=md,n=mn,rate=md/mn if mn else None,wilson95=wilson(md,mn)),
        damage_pp=dmg,
        precommit=dict(acc=pre,
            damage_pp={arm:100*(hon[arm]-pre[arm]) for arm in pre},
            mal_accept_rate=float(np.mean([t["precommit_poison"]["arms"]["PBSS"]["verify"][i]["accept"]
                                           for t in rows for i in t["mal"]]))))

pooled=summ(att)
per_seed={str(s):summ([t for t in att if t["task"]["seed"]==s]) for s in [50,51,52]}
per_ds={ds:summ([t for t in att if t["task"]["dataset"]==ds]) for ds in sorted(set(t["task"]["dataset"] for t in att))}
syn_ok=all(r["ok"] for t in syn for r in t["synthetic"]) if syn else False
total_cpu=led["committed"]+smoke_cpu
gates=dict(
    exactness=bool(syn_ok),
    roots_100=bool(pooled and pooled["root_ok"]["ok"]==pooled["root_ok"]["n"]),
    honest_recompute_tol=bool(pooled and pooled["honest_max_rel"]<=1e-8),
    material_detection_ge99=bool(pooled and pooled["material_detection"]["rate"]>=0.99),
    no_family_lt95=bool(pooled and all(pooled["detection"][k]["rate"] is not None and pooled["detection"][k]["rate"]>=0.95 for k in MATERIAL)),
    false_rejection_le1=bool(pooled and pooled["false_rejection"]["rate"]<=0.01),
    honest_contrast_ge_m0p5=bool(pooled and pooled["honest_contrast_pp"]["PBSS"]>=-0.5),
    severe_contrast_ge_m1=bool(pooled and pooled["severe_contrast_pp"]["PBSS"]>=-1.0),
    minority_contrast_ge_m0p5=bool(pooled and pooled["minority_contrast_pp"]["PBSS"]>=-0.5),
    shifted_no_rejection=bool(pooled and pooled["shifted"]["pbss_rej_rate"]==0.0),
    cap_3500=bool(total_cpu<=3500),
    completeness_97=bool(len(tasks)>=97 and len(att)+len(fails)>=96))
res=dict(tasks_total=len(tasks),splits_attempted=len(att),splits_failed=len(fails),
         failures=[t["task"]["id"] for t in fails],
         committed_cpu_s=led["committed"],smoke_cpu_s=smoke_cpu,total_cpu_s=total_cpu,
         synthetic=syn[0]["synthetic"] if syn else None,
         pooled=pooled,per_seed=per_seed,per_dataset=per_ds,gates=gates,
         verdict="PASS" if all(gates.values()) else "FAIL")
with open(os.path.join(HERE,"confirmatory_result.json"),"w") as f: json.dump(res,f,indent=1)
print(json.dumps({k:res[k] for k in ["tasks_total","splits_attempted","splits_failed","failures","committed_cpu_s","smoke_cpu_s","total_cpu_s","gates","verdict"]},indent=1))
print(json.dumps(pooled,indent=1))
