#!/usr/bin/env python3
import json, os, math, glob
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,"out")
def wilson(k,n):
    if n==0: return [None,None]
    p=k/n; z=1.96; d=1+z*z/n
    c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]
def paired(diffs):
    d=np.array(diffs,float); n=len(d)
    if n==0: return dict(n=0,mean_pp=None,ci95_pp=[None,None])
    m=d.mean()*100; se=(d.std(ddof=1)/math.sqrt(n)*100) if n>1 else 0.0
    return dict(n=n,mean_pp=float(m),ci95_pp=[float(m-1.96*se),float(m+1.96*se)])
def main():
    sched=json.load(open(os.path.join(OUT,"schedule.json")))
    led=json.load(open(os.path.join(OUT,"budget_ledger.json")))
    tasks={}
    for fn in glob.glob(os.path.join(OUT,"tasks","*.json")):
        o=json.load(open(fn)); tasks[o["task"]["id"]]=o
    splits=[o for o in tasks.values() if o["task"]["kind"]=="split" and o.get("attempted")]
    failed=[o["task"]["id"] for o in tasks.values() if o.get("failure")]
    syn=tasks.get("synthetic",{}).get("synthetic",{})
    res=dict(level=sched["level"],tasks_scheduled=len(sched["tasks"]),
             tasks_done=len(tasks),splits_attempted=len(splits),failed=failed,
             smoke_cpu=sched["smoke_cpu"],
             cpu_tasks=float(sum(o.get("cpu_s",0) for o in tasks.values())),
             synthetic=syn)
    res["cpu_total"]=res["cpu_tasks"]+res["smoke_cpu"]
    # detection realised
    det={}
    for fam in ["pair_gram_perm","scale","gaussian","labelflip_stats",
                "class_targeted_stats","moment_mimicry_stats"]:
        k=n=noop=0
        for o in splits:
            arms=o["attacks"][fam]["arms"]; ver=arms["INTEGRATED"]["verify"]
            for i in o["mal"]:
                rel=ver[i]["rel"]
                if rel is not None and rel>1e-8:
                    n+=1; k+= (not ver[i]["accept"])
                else: noop+=1
        det[fam]=dict(detected=k,realised=n,noop=noop,rate=(k/n if n else None),
                      wilson95=wilson(k,n))
    K=sum(v["detected"] for v in det.values()); N=sum(v["realised"] for v in det.values())
    res["detection"]=dict(per_family=det,overall=dict(detected=K,realised=N,
        rate=(K/N if N else None),wilson95=wilson(K,N),
        noop=sum(v["noop"] for v in det.values())))
    # per dataset / seed detection
    for key,fn in [("per_dataset",lambda o:o["task"]["dataset"]),
                   ("per_seed",lambda o:str(o["task"]["seed"])),
                   ("per_dist",lambda o:o["task"]["distribution"])]:
        agg={}
        for o in splits:
            g=fn(o); a=agg.setdefault(g,dict(detected=0,realised=0,honest_rej=0,honest_n=0,
                                             honest_contrast=[]))
            for fam,atk in o["attacks"].items():
                ver=atk["arms"]["INTEGRATED"]["verify"]
                for i in o["mal"]:
                    if ver[i]["rel"] is not None and ver[i]["rel"]>1e-8:
                        a["realised"]+=1; a["detected"]+=(not ver[i]["accept"])
            ver=o["honest"]["INTEGRATED"]["verify"]
            a["honest_rej"]+=sum(not v["accept"] for v in ver); a["honest_n"]+=10
            a["honest_contrast"].append(o["honest"]["INTEGRATED"]["acc"]-o["honest"]["C0"]["acc"])
        for g,a in agg.items():
            a["detection_rate"]=a["detected"]/a["realised"] if a["realised"] else None
            a["honest_contrast"]=paired(a.pop("honest_contrast"))
        res[key]=agg
    # honest false rejection
    hr=sum(sum(not v["accept"] for v in o["honest"]["INTEGRATED"]["verify"]) for o in splits)
    res["honest_false_rejection"]=dict(rejected=hr,n=10*len(splits),
        rate=hr/(10*len(splits)) if splits else None,wilson95=wilson(hr,10*len(splits)))
    hr_atk=sum(sum(not atk["arms"]["INTEGRATED"]["verify"][i]["accept"]
                   for i in range(10) if i not in o["mal"])
               for o in splits for atk in o["attacks"].values())
    res["honest_rejection_under_attacks"]=dict(rejected=hr_atk,n=8*6*len(splits),
        rate=hr_atk/(48*len(splits)) if splits else None)
    # contrasts
    res["honest_contrast"]=paired([o["honest"]["INTEGRATED"]["acc"]-o["honest"]["C0"]["acc"] for o in splits])
    sev=[o for o in splits if o["task"]["distribution"]=="severe"]
    res["severe_contrast"]=paired([o["honest"]["INTEGRATED"]["acc"]-o["honest"]["C0"]["acc"] for o in sev])
    res["attack_contrast"]=paired([atk["arms"]["INTEGRATED"]["acc"]-atk["arms"]["C0"]["acc"]
                                    for o in splits for atk in o["attacks"].values()])
    res["attack_contrast_per_family"]={fam:paired(
        [o["attacks"][fam]["arms"]["INTEGRATED"]["acc"]-o["attacks"][fam]["arms"]["C0"]["acc"]
         for o in splits]) for fam in det}
    res["mixed_contrast"]=paired([o["mixed"]["arms"]["INTEGRATED"]["acc"]-o["mixed"]["arms"]["C0"]["acc"] for o in splits])
    # arm accuracies honest / attack pooled
    for ctx,get in [("honest_acc",lambda o:o["honest"]),
                    ("attack_acc",None),("precommit_acc",lambda o:o["precommit_poison"]["arms"]),
                    ("mixed_acc",lambda o:o["mixed"]["arms"])]:
        arms={}
        for arm in ["undefended","C0","PBSS","INTEGRATED","oracle"]:
            if get: vals=[get(o)[arm]["acc"] for o in splits]
            else: vals=[atk["arms"][arm]["acc"] for o in splits for atk in o["attacks"].values()]
            arms[arm]=dict(n=len(vals),mean=float(np.mean(vals)) if vals else None)
        res[ctx]=arms
    # shifted
    sh=[o for o in splits if o["task"]["distribution"]=="shifted"]
    def shstat(o):
        i=o["shifted_client"]; ver=o["honest"]["INTEGRATED"]["verify"][i]
        w=o["honest"]["INTEGRATED"]["weights"][i]
        wp=o["honest"]["PBSS"]["weights"][i]
        return ver["accept"],w,wp
    res["shifted"]=dict(n=len(sh),
        pbss_stage_rejected=sum(not shstat(o)[0] for o in sh),
        pbss_alone_rejected=sum(shstat(o)[2]==0 for o in sh),
        integrated_final_rejected=sum(shstat(o)[1]==0 for o in sh),
        integrated_downweighted=sum(shstat(o)[1]<0.99 for o in sh),
        integrated_weight_mean=float(np.mean([shstat(o)[1] for o in sh])) if sh else None,
        c0_weight_mean=float(np.mean([o["honest"]["C0"]["weights"][o["shifted_client"]] for o in sh])) if sh else None)
    # precommit + mixed boundaries
    pc_acc=[o["precommit_poison"]["arms"]["INTEGRATED"]["verify"][i]["accept"]
            for o in splits for i in o["mal"]]
    res["precommit"]=dict(mal_pbss_accept=sum(pc_acc),n=len(pc_acc))
    mx=[o["mixed"] for o in splits]
    res["mixed"]=dict(
        scale_client_pbss_rejected=sum(not o["mixed"]["arms"]["INTEGRATED"]["verify"][o["mixed"]["scale_client"]]["accept"] for o in splits),
        n=len(splits),
        poison_client_pbss_accept=sum(o["mixed"]["arms"]["INTEGRATED"]["verify"][o["mixed"]["poison_client"]]["accept"] for o in splits),
        poison_integrated_weight_mean=float(np.mean([o["mixed"]["arms"]["INTEGRATED"]["weights"][o["mixed"]["poison_client"]] for o in splits])),
        poison_c0_weight_mean=float(np.mean([o["mixed"]["arms"]["C0"]["weights"][o["mixed"]["poison_client"]] for o in splits])),
        poison_downweighted_int=sum(o["mixed"]["arms"]["INTEGRATED"]["weights"][o["mixed"]["poison_client"]]<0.99 for o in splits))
    # replay + rejected weight zero across all evals
    evals=[]
    for o in splits:
        evals.append(o["honest"]); evals += [a["arms"] for a in o["attacks"].values()]
        evals.append(o["precommit_poison"]["arms"]); evals.append(o["mixed"]["arms"])
    res["replay"]=dict(ok=sum(e["INTEGRATED"]["replay_ok"] for e in evals),n=len(evals))
    rej_w=[e["INTEGRATED"]["weights"][i] for e in evals
           for i,v in enumerate(e["INTEGRATED"]["verify"]) if not v["accept"]]
    res["rejected_weights"]=dict(n=len(rej_w),all_zero=all(w==0.0 for w in rej_w),
                                 max_abs=max([abs(w) for w in rej_w],default=None))
    res["cache_hits"]=sum(e["INTEGRATED"]["cache_hit"] for e in evals)
    # gates
    g={}
    g["completeness_cap"]=bool(res["tasks_done"]==res["tasks_scheduled"] and res["cpu_total"]<=3500 and not failed)
    g["detection_ge99"]=bool(res["detection"]["overall"]["rate"] is not None and res["detection"]["overall"]["rate"]>=0.99)
    g["honest_false_rej_le1"]=bool(res["honest_false_rejection"]["rate"]<=0.01)
    g["honest_contrast_ge_-0.5"]=bool(res["honest_contrast"]["mean_pp"]>=-0.5)
    g["severe_contrast_ge_-1.0"]=bool(res["severe_contrast"]["mean_pp"]>=-1.0)
    g["attack_contrast_ge_-0.5"]=bool(res["attack_contrast"]["mean_pp"]>=-0.5)
    g["shifted_pbss_stage_0"]=bool(res["shifted"]["pbss_stage_rejected"]==0)
    zi=syn.get("zero_influence",{})
    g["zero_influence"]=bool(zi.get("integrated_identical") and zi.get("undefended_differs")
                             and res["rejected_weights"]["all_zero"])
    g["audit_replay_100"]=bool(res["replay"]["ok"]==res["replay"]["n"] and syn.get("audit_replay_synthetic"))
    inj=syn.get("failure_injection",{})
    g["failure_injection_100"]=bool(inj and all(v["refused"] for v in inj.values()))
    g["mixed"]=bool(res["mixed"]["scale_client_pbss_rejected"]>=0.99*res["mixed"]["n"]
                    and res["mixed_contrast"]["mean_pp"]>=-0.5)
    g["synthetic_exactness"]=bool(syn.get("ok"))
    res["gates"]=g; res["verdict"]="PASS" if all(g.values()) else "FAIL"
    with open(os.path.join(HERE,"integration_result.json"),"w") as f: json.dump(res,f,indent=1)
    print(json.dumps({k:res[k] for k in ("verdict","gates","cpu_total","tasks_done",
        "splits_attempted","detection","honest_false_rejection","honest_contrast",
        "severe_contrast","attack_contrast","mixed_contrast","shifted","mixed",
        "precommit","replay","rejected_weights","honest_acc","attack_acc")},indent=1))
if __name__=="__main__": main()
