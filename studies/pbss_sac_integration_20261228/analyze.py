#!/usr/bin/env python3
import json, os, math, glob
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out")
ATTACKS=["pair_gram_perm","scale","gaussian","labelflip_stats",
         "class_targeted_stats","moment_mimicry_stats"]
SAC_FAMS={"a_label_flip_forge":"precommit_poison","b_substitution":"sac_substitution",
          "d_count_inflate":"sac_count_inflate","f_omission":"sac_omission",
          "c1_replay_other":"sac_replay_other"}
ARMS=["undefended","C0","PBSS","INTEGRATED","INTEGRATED_SAC","oracle"]
def wilson(k,n):
    if n==0: return [None,None]
    p=k/n; z=1.96; d=1+z*z/n
    c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]
def paired(diffs):
    d=np.array(diffs,float); n=len(d)
    if n==0: return dict(n=0,mean_pp=None,ci95_pp=[None,None])
    m=d.mean()*100; se=(d.std(ddof=1)/math.sqrt(n)*100) if n>1 else 0.0
    return dict(n=int(n),mean_pp=float(m),ci95_pp=[float(m-1.96*se),float(m+1.96*se)])
def rate(k,n): return dict(k=int(k),n=int(n),rate=(k/n if n else None),wilson95=wilson(k,n))
def material(sac_rec): return bool(sac_rec["rel"]>1e-8 or not sac_rec["counts_match"])
def main():
    sched=json.load(open(os.path.join(OUT,"schedule.json")))
    tasks={}
    for fn in glob.glob(os.path.join(OUT,"tasks","*.json")):
        o=json.load(open(fn)); tasks[o["task"]["id"]]=o
    splits=[o for o in tasks.values() if o["task"]["kind"]=="split" and o.get("attempted")]
    failed=[o["task"]["id"] for o in tasks.values() if o.get("failure")]
    syn=tasks.get("synthetic",{}).get("synthetic",{})
    res=dict(level=sched["level"],tasks_scheduled=len(sched["tasks"]),
             tasks_done=len(tasks),splits_attempted=len(splits),failed=failed,
             smoke_cpu=sched["smoke_cpu"],cap=sched["cap"],synthetic=syn,
             datasets=sorted(set(o["task"]["dataset"] for o in splits)),
             seeds=sorted(set(o["task"]["seed"] for o in splits)))
    res["cpu_tasks"]=float(sum(o.get("cpu_s",0) for o in tasks.values()))
    res["cpu_total"]=res["cpu_tasks"]+res["smoke_cpu"]
    # post-commit detection PBSS + SAC, per family
    det={}
    for fam in ATTACKS:
        kp=ks=n=noop=0
        for o in splits:
            arms=o["contexts"][fam]
            for i in o["mal"]:
                sr=arms["INTEGRATED_SAC"]["sac_verify"][i]
                if material(sr):
                    n+=1; kp+=not arms["INTEGRATED"]["verify"][i]["accept"]
                    ks+=not sr["accept"]
                else: noop+=1
        det[fam]=dict(pbss=rate(kp,n),sac=rate(ks,n),noop=noop)
    res["postcommit_detection"]=dict(per_family=det,
        pbss_overall=rate(sum(v["pbss"]["k"] for v in det.values()),
                          sum(v["pbss"]["n"] for v in det.values())),
        sac_overall=rate(sum(v["sac"]["k"] for v in det.values()),
                         sum(v["sac"]["n"] for v in det.values())),
        noop=sum(v["noop"] for v in det.values()))
    # SAC forgery families + duplicate
    sacf={}
    for fam,ctx in SAC_FAMS.items():
        k=n=noop=0; reasons={}
        for o in splits:
            for i in o["mal"]:
                sr=o["contexts"][ctx]["INTEGRATED_SAC"]["sac_verify"][i]
                if material(sr):
                    n+=1; k+=not sr["accept"]; reasons[sr["reason"]]=reasons.get(sr["reason"],0)+1
                else: noop+=1
        sacf[fam]=dict(rejected=rate(k,n),noop=noop,reasons=reasons)
    dk=dn=0
    for o in splits:
        for i in o["mal"]:
            d=o["duplicate"][str(i)]; dn+=1
            dk+=bool(d["first_accept"] and not d["second_accept"] and d["second_reason"]=="replay_seen")
    sacf["g_duplicate"]=dict(rejected=rate(dk,dn),noop=0)
    res["sac_forgery"]=dict(per_family=sacf,
        overall=rate(sum(v["rejected"]["k"] for v in sacf.values()),
                     sum(v["rejected"]["n"] for v in sacf.values())),
        noop=sum(v["noop"] for v in sacf.values()))
    # breakdowns detection (postcommit PBSS) + honest rejection + contrasts
    for key,fn in [("per_dataset",lambda o:o["task"]["dataset"]),
                   ("per_seed",lambda o:str(o["task"]["seed"])),
                   ("per_regime",lambda o:o["task"]["distribution"])]:
        agg={}
        for o in splits:
            a=agg.setdefault(fn(o),dict(det_k=0,det_n=0,sac_k=0,hon_rej=0,hon_n=0,
                                        sac_hon_rej=0,int_c0=[],sac_int_honest=[]))
            for fam in ATTACKS:
                for i in o["mal"]:
                    sr=o["contexts"][fam]["INTEGRATED_SAC"]["sac_verify"][i]
                    if material(sr):
                        a["det_n"]+=1
                        a["det_k"]+=not o["contexts"][fam]["INTEGRATED"]["verify"][i]["accept"]
                        a["sac_k"]+=not sr["accept"]
            a["hon_rej"]+=sum(not v["accept"] for v in o["contexts"]["honest"]["INTEGRATED"]["verify"])
            a["sac_hon_rej"]+=sum(not v["accept"] for v in o["contexts"]["honest"]["INTEGRATED_SAC"]["sac_verify"])
            a["hon_n"]+=10
            a["int_c0"].append(o["contexts"]["honest"]["INTEGRATED"]["acc"]-o["contexts"]["honest"]["C0"]["acc"])
            a["sac_int_honest"].append(o["contexts"]["honest"]["INTEGRATED_SAC"]["acc"]-o["contexts"]["honest"]["INTEGRATED"]["acc"])
        for g,a in agg.items():
            a["postcommit_pbss_detection"]=rate(a.pop("det_k"),a["det_n"])
            a["postcommit_sac_detection"]=rate(a.pop("sac_k"),a.pop("det_n"))
            a["honest_pbss_rejection"]=rate(a.pop("hon_rej"),a["hon_n"])
            a["honest_sac_rejection"]=rate(a.pop("sac_hon_rej"),a.pop("hon_n"))
            a["honest_int_minus_c0"]=paired(a.pop("int_c0"))
            a["honest_sac_minus_int"]=paired(a.pop("sac_int_honest"))
        res[key]=agg
    # honest false rejection
    hr=sum(sum(not v["accept"] for v in o["contexts"]["honest"]["INTEGRATED"]["verify"]) for o in splits)
    hs=sum(sum(not v["accept"] for v in o["contexts"]["honest"]["INTEGRATED_SAC"]["sac_verify"]) for o in splits)
    res["honest_false_rejection"]=dict(pbss=rate(hr,10*len(splits)),sac=rate(hs,10*len(splits)))
    other_ctx=[c for c in splits[0]["contexts"] if c!="honest"] if splits else []
    hr_atk=sum(sum(not o["contexts"][c]["INTEGRATED"]["verify"][i]["accept"]
                   for i in range(10) if i not in o["mal"])
               for o in splits for c in other_ctx)
    hs_atk=sum(sum(not o["contexts"][c]["INTEGRATED_SAC"]["sac_verify"][i]["accept"]
                   for i in range(10) if i not in o["mal"])
               for o in splits for c in other_ctx)
    res["honest_rejection_under_attacks"]=dict(
        pbss=rate(hr_atk,8*len(other_ctx)*len(splits)),
        sac=rate(hs_atk,8*len(other_ctx)*len(splits)),contexts=other_ctx)
    # contrasts
    def contrast(ctxs,a,b):
        return paired([o["contexts"][c][a]["acc"]-o["contexts"][c][b]["acc"]
                       for o in splits for c in ctxs])
    res["contrasts"]={}
    for label,ctxs in [("honest",["honest"]),("postcommit_attack",ATTACKS),
                       ("precommit",["precommit_poison"]),("mixed",["mixed"]),
                       ("compromised",["compromised_source"])]:
        res["contrasts"][label]=dict(
            int_minus_c0=contrast(ctxs,"INTEGRATED","C0"),
            sac_minus_int=contrast(ctxs,"INTEGRATED_SAC","INTEGRATED"),
            sac_minus_c0=contrast(ctxs,"INTEGRATED_SAC","C0"))
    res["contrasts"]["postcommit_per_family"]={fam:dict(
        int_minus_c0=contrast([fam],"INTEGRATED","C0"),
        sac_minus_int=contrast([fam],"INTEGRATED_SAC","INTEGRATED")) for fam in ATTACKS}
    sev=[o for o in splits if o["task"]["distribution"]=="severe"]
    res["severe_honest_sac_minus_int"]=paired(
        [o["contexts"]["honest"]["INTEGRATED_SAC"]["acc"]-o["contexts"]["honest"]["INTEGRATED"]["acc"] for o in sev])
    # arm accuracies per context
    res["arm_acc"]={}
    for ctx in (["honest"]+ATTACKS+["precommit_poison","sac_substitution","sac_count_inflate",
                "sac_omission","sac_replay_other","mixed","compromised_source"]):
        res["arm_acc"][ctx]={arm:dict(n=len(splits),
            mean=float(np.mean([o["contexts"][ctx][arm]["acc"] for o in splits])) if splits else None)
            for arm in ARMS}
    res["arm_acc"]["postcommit_pooled"]={arm:dict(n=len(splits)*6,
        mean=float(np.mean([o["contexts"][f][arm]["acc"] for o in splits for f in ATTACKS])) if splits else None)
        for arm in ARMS}
    # shifted
    sh=[o for o in splits if o["task"]["distribution"]=="shifted"]
    res["shifted"]=dict(n=len(sh),
        pbss_stage_rejected=sum(not o["contexts"]["honest"]["INTEGRATED"]["verify"][o["shifted_client"]]["accept"] for o in sh),
        sac_stage_rejected=sum(not o["contexts"]["honest"]["INTEGRATED_SAC"]["sac_verify"][o["shifted_client"]]["accept"] for o in sh),
        pbss_alone_rejected=sum(o["contexts"]["honest"]["PBSS"]["weights"][o["shifted_client"]]==0 for o in sh),
        integrated_final_rejected=sum(o["contexts"]["honest"]["INTEGRATED"]["weights"][o["shifted_client"]]==0 for o in sh),
        sac_final_rejected=sum(o["contexts"]["honest"]["INTEGRATED_SAC"]["weights"][o["shifted_client"]]==0 for o in sh),
        integrated_weight_mean=float(np.mean([o["contexts"]["honest"]["INTEGRATED"]["weights"][o["shifted_client"]] for o in sh])) if sh else None,
        sac_weight_mean=float(np.mean([o["contexts"]["honest"]["INTEGRATED_SAC"]["weights"][o["shifted_client"]] for o in sh])) if sh else None)
    # boundaries
    pc=[o["contexts"]["precommit_poison"]["INTEGRATED"]["verify"][i]["accept"] for o in splits for i in o["mal"]]
    pc_mat=[material(o["contexts"]["precommit_poison"]["INTEGRATED_SAC"]["sac_verify"][i]) for o in splits for i in o["mal"]]
    res["precommit_boundary"]=dict(pbss_accept=rate(sum(pc),len(pc)),
        material_cells=sum(pc_mat),
        pbss_accept_material=rate(sum(a for a,m in zip(pc,pc_mat) if m),sum(pc_mat)))
    comp=[o["contexts"]["compromised_source"]["INTEGRATED_SAC"]["sac_verify"][i] for o in splits for i in o["mal"]]
    # compromised materiality vs honest registered is not in sac_verify (registered=poison);
    # use precommit material flags (same poison stats)
    res["compromised_boundary"]=dict(sac_accept=rate(sum(v["accept"] for v in comp),len(comp)),
        sac_accept_material=rate(sum(v["accept"] for v,m in zip(comp,pc_mat) if m),sum(pc_mat)),
        reasons={r:sum(v["reason"]==r for v in comp) for r in set(v["reason"] for v in comp)})
    mx_scale=[o["contexts"]["mixed"]["INTEGRATED"]["verify"][o["mal"][0]] for o in splits]
    mx_pois=[o["contexts"]["mixed"]["INTEGRATED"]["verify"][o["mal"][1]]["accept"] for o in splits]
    mx_sac=[o["contexts"]["mixed"]["INTEGRATED_SAC"]["sac_verify"][i] for o in splits for i in o["mal"]]
    res["mixed"]=dict(n=len(splits),
        scale_pbss_rejected=rate(sum(not v["accept"] for v in mx_scale),len(mx_scale)),
        poison_pbss_accept=rate(sum(mx_pois),len(mx_pois)),
        sac_rejected_both=rate(sum(not v["accept"] for v in mx_sac),len(mx_sac)))
    # replay, rejected weights, salvage exactness, salvage logged
    evals=[o["contexts"][c] for o in splits for c in o["contexts"]]
    res["replay"]=dict(integrated=rate(sum(e["INTEGRATED"]["replay_ok"] for e in evals),len(evals)),
                       sac=rate(sum(e["INTEGRATED_SAC"]["replay_ok"] for e in evals),len(evals)))
    rej_w=[e["INTEGRATED"]["weights"][i] for e in evals
           for i,v in enumerate(e["INTEGRATED"]["verify"]) if not v["accept"]]
    res["rejected_weights"]=dict(n=len(rej_w),all_zero=all(w==0.0 for w in rej_w),
                                 max_abs=max([abs(w) for w in rej_w],default=None))
    salv=[c for e in evals for c in e["INTEGRATED_SAC"]["audit"]["clients"] if c["salvage"]]
    res["salvage"]=dict(n=len(salv),
        effective_eq_registered=rate(sum(c["effective_stats_sha256"]==c["registered_stats_sha256"] for c in salv),len(salv)),
        logged=rate(len(salv),sum(1 for e in evals for v in e["INTEGRATED_SAC"]["sac_verify"] if not v["accept"])))
    res["cache_hits"]=int(sum(o.get("cache_hits",0) for o in splits))
    res["overhead"]=dict(
        commit_s_per_split=float(np.mean([o["commit_s"] for o in splits])) if splits else None,
        verify_s_per_split=float(np.mean([o["verify_s"] for o in splits])) if splits else None,
        aggregate_s_per_split=float(np.mean([o["aggregate_s"] for o in splits])) if splits else None,
        verify_s_per_eval=float(np.mean([o["verify_s"] for o in splits])/14) if splits else None,
        cpu_s_per_split=float(np.mean([o["cpu_s"] for o in splits])) if splits else None,
        peak_rss_kb_max=max([o.get("peak_rss_kb",0) for o in splits],default=None))
    # gates
    g={}
    g["1_completeness_cap"]=bool(res["tasks_done"]==res["tasks_scheduled"]
                                 and res["cpu_total"]<=res["cap"] and not failed)
    zi=syn.get("base_integration_synthetic",{}).get("zero_influence",{})
    g["2_zero_rejected_influence"]=bool(zi.get("integrated_identical") and zi.get("undefended_differs")
        and syn.get("sac_zero_influence",{}).get("identical_to_honest")
        and res["rejected_weights"]["all_zero"]
        and res["salvage"]["effective_eq_registered"]["rate"]==1.0)
    g["3_audit_replay_100"]=bool(res["replay"]["integrated"]["rate"]==1.0
        and res["replay"]["sac"]["rate"]==1.0 and syn.get("audit_replay_sac_synthetic")
        and syn.get("base_integration_synthetic",{}).get("audit_replay_synthetic"))
    g["4_postcommit_detection_100"]=bool(
        res["postcommit_detection"]["pbss_overall"]["rate"]==1.0
        and res["postcommit_detection"]["sac_overall"]["rate"]==1.0)
    g["5_honest_false_rej_le1_shifted0"]=bool(
        res["honest_false_rejection"]["pbss"]["rate"]<=0.01
        and res["honest_false_rejection"]["sac"]["rate"]<=0.01
        and res["shifted"]["pbss_stage_rejected"]==0
        and res["shifted"]["sac_stage_rejected"]==0)
    g["6_sac_forgery_replay_100"]=bool(res["sac_forgery"]["overall"]["rate"]==1.0)
    g["7_boundaries_reported"]=True  # reported exact, not gated (see report)
    inj_base=syn.get("base_integration_synthetic",{}).get("failure_injection",{})
    inj_sac=syn.get("failure_injection",{})
    g["8_no_silent_fallback"]=bool(inj_base and inj_sac
        and all(v["refused"] for v in inj_base.values())
        and all(v["refused"] for v in inj_sac.values())
        and res["salvage"]["logged"]["rate"]==1.0)
    g["9_sac_honest_cost_ge_-0.5pp"]=bool(
        res["contrasts"]["honest"]["sac_minus_int"]["mean_pp"]>=-0.5)
    g["10_synthetic_exactness"]=bool(syn.get("ok"))
    res["gates"]=g; res["verdict"]="PASS" if all(g.values()) else "FAIL"
    with open(os.path.join(HERE,"result.json"),"w") as f: json.dump(res,f,indent=1)
    print(json.dumps({k:res[k] for k in ("verdict","gates","level","cpu_total","cap",
        "tasks_done","tasks_scheduled","splits_attempted","postcommit_detection",
        "sac_forgery","honest_false_rejection","contrasts","shifted",
        "precommit_boundary","compromised_boundary","mixed","replay",
        "rejected_weights","salvage","overhead")},indent=1))
    print("arm_acc honest",res["arm_acc"]["honest"])
    print("arm_acc postcommit_pooled",res["arm_acc"]["postcommit_pooled"])
    print("arm_acc precommit",res["arm_acc"]["precommit_poison"])
    print("arm_acc compromised",res["arm_acc"]["compromised_source"])
if __name__=="__main__": main()
