#!/usr/bin/env python3
import json, os, sys
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
outdir=sys.argv[1] if len(sys.argv)>1 else os.path.join(HERE,"out")
tasks=[]
for fn in sorted(os.listdir(os.path.join(outdir,"tasks"))):
    if fn.endswith(".json"): tasks.append(json.load(open(os.path.join(outdir,"tasks",fn))))
led=json.load(open(os.path.join(outdir,"budget_ledger.json")))
syn=[t for t in tasks if t["task"]["kind"]=="synthetic"]
splits=[t for t in tasks if t["task"]["kind"]=="split"]
att=[t for t in splits if t.get("attempted")]
fails=[t for t in splits if not t.get("attempted")]

def summ(rows):
    if not rows: return {}
    honest_cost=[100*(t["honest"]["PBSS"]["acc"]-t["honest"]["C0"]["acc"]) for t in rows]
    sev=[100*(t["honest"]["PBSS"]["acc"]-t["honest"]["C0"]["acc"]) for t in rows
         if t["task"]["distribution"]=="severe"]
    # minority = rarest test class present: use min per-class index by honest oracle? use rare from precommit
    mincost=[]
    for t in rows:
        rare=t["precommit_poison"]["rare"]
        a=t["honest"]["PBSS"]["per_class"][rare]; b=t["honest"]["C0"]["per_class"][rare]
        if a is not None and b is not None: mincost.append(100*(a-b))
    false_rej=sum(1 for t in rows for v in t["honest"]["PBSS"]["verify"] if not v["accept"])
    honest_n=sum(len(t["honest"]["PBSS"]["verify"]) for t in rows)
    root_ok=sum(1 for t in rows for v in t["honest"]["PBSS"]["verify"] if v["root_ok"])
    shifted=[t for t in rows if t["task"]["distribution"]=="shifted" and t["shifted_client"]>=0]
    shift_rej_pbss=[0 if t["honest"]["PBSS"]["verify"][t["shifted_client"]]["accept"] else 1 for t in shifted]
    shift_rej_c0=[1 if t["honest"]["C0"]["weights"][t["shifted_client"]]<0.5 else 0 for t in shifted]
    det={}; dmg={}
    for kind in ["pair_gram_perm","scale","gaussian","labelflip_stats",
                 "class_targeted_stats","moment_mimicry_stats","adaptive_tol"]:
        cells=[t["attacks"][kind]["arms"]["PBSS"]["verify"][i] for t in rows for i in t["mal"]]
        realised=[v for v in cells if v["rel"]>1e-8]
        d=sum(1 for v in realised if not v["accept"]); n=len(realised)
        det[kind]=dict(detected=d,n=n,rate=d/n if n else None,
                       noop_cells=len(cells)-n,total_cells=len(cells))
        dmg[kind]=dict(
            pbss_damage_pp=float(np.mean([100*(t["honest"]["PBSS"]["acc"]-t["attacks"][kind]["arms"]["PBSS"]["acc"]) for t in rows])),
            c0_damage_pp=float(np.mean([100*(t["honest"]["C0"]["acc"]-t["attacks"][kind]["arms"]["C0"]["acc"]) for t in rows])))
    material=["pair_gram_perm","scale","gaussian","labelflip_stats","class_targeted_stats","moment_mimicry_stats"]
    md=sum(det[k]["detected"] for k in material); mn=sum(det[k]["n"] for k in material)
    pre_acc_pbss=float(np.mean([t["precommit_poison"]["arms"]["PBSS"]["acc"] for t in rows]))
    pre_acc_c0=float(np.mean([t["precommit_poison"]["arms"]["C0"]["acc"] for t in rows]))
    hon_acc_pbss=float(np.mean([t["honest"]["PBSS"]["acc"] for t in rows]))
    hon_acc_c0=float(np.mean([t["honest"]["C0"]["acc"] for t in rows]))
    return dict(
        n_tasks=len(rows),
        honest_cost_pp=float(np.mean(honest_cost)),
        severe_cost_pp=float(np.mean(sev)) if sev else None,
        minority_cost_pp=float(np.mean(mincost)) if mincost else None,
        honest_acc_pbss=hon_acc_pbss, honest_acc_c0=hon_acc_c0,
        false_rejection=dict(rejected=false_rej,n=honest_n,rate=false_rej/honest_n if honest_n else None),
        root_ok=dict(ok=root_ok,n=honest_n),
        shifted=dict(n=len(shifted),pbss_rej_rate=float(np.mean(shift_rej_pbss)) if shifted else None,
                     c0_rej_rate=float(np.mean(shift_rej_c0)) if shifted else None),
        detection=det, material_detection=dict(detected=md,n=mn,rate=md/mn if mn else None),
        damage=dmg,
        precommit=dict(pbss_acc=pre_acc_pbss,c0_acc=pre_acc_c0,
                       pbss_damage_pp=100*(hon_acc_pbss-pre_acc_pbss),
                       c0_damage_pp=100*(hon_acc_c0-pre_acc_c0),
                       mal_accept_rate=float(np.mean([t["precommit_poison"]["arms"]["PBSS"]["verify"][i]["accept"]
                                                      for t in rows for i in t["mal"]]))))

pooled=summ(att)
s30=summ([t for t in att if t["task"]["seed"]==40])
s31=summ([t for t in att if t["task"]["seed"]==41])
syn_ok=all(r["ok"] for t in syn for r in t["synthetic"]) if syn else False
gates=dict(
    exactness=bool(syn_ok),
    material_detection_ge99=bool(pooled and pooled["material_detection"]["rate"]>=0.99),
    false_rejection_le1=bool(pooled and pooled["false_rejection"]["rate"]<=0.01),
    honest_cost_ge_m0p5=bool(pooled and pooled["honest_cost_pp"]>=-0.5),
    severe_cost_ge_m1=bool(pooled and pooled["severe_cost_pp"]>=-1.0),
    minority_cost_ge_m0p5=bool(pooled and pooled["minority_cost_pp"]>=-0.5),
    shifted_no_rejection=bool(pooled and pooled["shifted"]["pbss_rej_rate"]==0.0
                              and pooled["shifted"]["pbss_rej_rate"]<=pooled["shifted"]["c0_rej_rate"]),
    hashes_exact=bool(pooled and pooled["root_ok"]["ok"]==pooled["root_ok"]["n"]),
    cap=bool(led["committed"]<=3000),
    completeness_49=bool(len(tasks)>=49 and len(att)+len(fails)>=48))
res=dict(tasks_total=len(tasks),splits_attempted=len(att),splits_failed=len(fails),
         failures=[t["task"]["id"] for t in fails],
         committed_cpu_s=led["committed"],synthetic=syn[0]["synthetic"] if syn else None,
         pooled=pooled,seed40=s30,seed41_heldout=s31,gates=gates,
         verdict="PASS" if all(gates.values()) else "FAIL")
with open(os.path.join(HERE,"pilot_result.json"),"w") as f: json.dump(res,f,indent=1)
print(json.dumps(res,indent=1))
