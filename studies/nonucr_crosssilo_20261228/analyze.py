#!/usr/bin/env python3
"""Analyze non-UCR cross-silo study vs preregistered gates. Reads out/tasks."""
import json, math, os, collections
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out")
ATTACKS=["pair_gram_perm","scale","gaussian","labelflip_stats",
         "class_targeted_stats","moment_mimicry_stats"]
SAC_FAMS=["precommit_poison","sac_substitution","sac_count_inflate",
          "sac_omission","sac_replay_other"]
ARMS=["undefended","C0star","PBSS","INTEGRATED","INTEGRATED_SAC","oracle"]
CTXS=["honest"]+ATTACKS+SAC_FAMS+["mixed","compromised_source"]

def wilson(k,n):
    if n==0: return [None,None]
    z=1.96; p=k/n; den=1+z*z/n
    c=(p+z*z/(2*n))/den; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0.0,c-h),min(1.0,c+h)]

def paired(diffs):
    d=np.array([x for x in diffs if x is not None],float)
    if len(d)==0: return dict(n=0,mean_pp=None,ci95_pp=[None,None])
    m=d.mean()*100; se=d.std(ddof=1)/math.sqrt(len(d))*100 if len(d)>1 else 0.0
    return dict(n=int(len(d)),mean_pp=float(m),
                ci95_pp=[float(m-1.96*se),float(m+1.96*se)])

def rate(k,n):
    return dict(k=int(k),n=int(n),rate=(k/n if n else None),wilson95=wilson(k,n))

def main():
    sched=json.load(open(os.path.join(OUT,"schedule.json")))
    tasks={}
    for fn in os.listdir(os.path.join(OUT,"tasks")):
        if fn.endswith(".json"):
            t=json.load(open(os.path.join(OUT,"tasks",fn)))
            tasks[t["task"]["id"]]=t
    splits=[tasks[i] for i in sched["tasks"] if i!="synthetic" and i in tasks]
    ok_splits=[t for t in splits if t.get("attempted")]
    failed=[t["task"]["id"] for t in splits if not t.get("attempted")]
    syn=tasks.get("synthetic",{}).get("synthetic",{})
    cpu_tasks=sum(t.get("cpu_s",0) for t in tasks.values())
    cpu_total=cpu_tasks+sched["smoke_cpu"]
    R=dict(level=sched["level"],tasks_scheduled=len(sched["tasks"]),
           tasks_done=len(tasks),splits_attempted=len(ok_splits),
           failed=failed,smoke_cpu=sched["smoke_cpu"],cap=sched["cap"],
           cpu_tasks=cpu_tasks,cpu_total=cpu_total,synthetic=syn)
    # ---- detection / rejection accounting
    def material_sac(ctx,i):
        v=ctx["INTEGRATED_SAC"]["sac_verify"][i]
        return v["rel"]>1e-8 or not v["counts_match"]
    def material_pbss(ctx,i):
        v=ctx["INTEGRATED"]["verify"][i]
        return (v["rel"] is None) or v["rel"]>1e-8 or v["reason"]=="counts_mismatch"
    det={}  # (family,stage) -> [k,n,noop]
    det_by={k:collections.defaultdict(lambda:[0,0,0]) for k in ("dataset","seed","regime")}
    honest_rej={"PBSS":[0,0],"SAC":[0,0]}
    honest_rej_attacks={"PBSS":[0,0],"SAC":[0,0]}
    shifted_rej={"PBSS":[0,0],"SAC":[0,0],"PBSS_alone_weight0":[0,0],
                 "INTEGRATED_weight0":[0,0],"SAC_weight0":[0,0]}
    shifted_w={"INTEGRATED":[],"INTEGRATED_SAC":[]}
    rej_weight_zero=[0,0]; salvage_hash=[0,0]; salvage_logged=[0,0]
    replay={"INTEGRATED":[0,0,0],"INTEGRATED_SAC":[0,0,0]}  # ok, produced, empty
    boundaries={}
    dup=[0,0]
    empty_by_ctx=collections.Counter()
    for t in ok_splits:
        ds=t["task"]["dataset"]; seed=t["task"]["seed"]; dist=t["task"]["distribution"]
        mal=t["mal"]
        for ctx_name in CTXS:
            ctx=t["contexts"][ctx_name]
            for arm in ARMS:
                if ctx[arm]["empty"]: empty_by_ctx[f"{ctx_name}:{arm}"]+=1
            for arm in ("INTEGRATED","INTEGRATED_SAC"):
                if ctx[arm]["empty"]: replay[arm][2]+=1
                else:
                    replay[arm][1]+=1
                    if ctx[arm]["replay_ok"]: replay[arm][0]+=1
            # rejected weight zero (INTEGRATED)
            for i in range(10):
                if not ctx["INTEGRATED"]["verify"][i]["accept"]:
                    rej_weight_zero[1]+=1
                    if ctx["INTEGRATED"]["weights"][i]==0.0: rej_weight_zero[0]+=1
                sv=ctx["INTEGRATED_SAC"]["sac_verify"][i]
                if sv["salvage"]:
                    salvage_logged[1]+=1
                    aud=ctx["INTEGRATED_SAC"]["audit"]["clients"][i]
                    if aud["salvage"]: salvage_logged[0]+=1
                    salvage_hash[1]+=1
                    if aud["effective_stats_sha256"]==aud["registered_stats_sha256"]:
                        salvage_hash[0]+=1
            # honest false rejection
            for i in range(10):
                if ctx_name=="honest" or i not in mal:
                    tgt=honest_rej if ctx_name=="honest" else honest_rej_attacks
                    if ctx_name!="honest" and i in mal: continue
                    tgt["PBSS"][1]+=1; tgt["SAC"][1]+=1
                    if not ctx["INTEGRATED"]["verify"][i]["accept"]: tgt["PBSS"][0]+=1
                    if not ctx["INTEGRATED_SAC"]["sac_verify"][i]["accept"]: tgt["SAC"][0]+=1
            if dist=="shifted" and ctx_name=="honest" and t["shifted_client"]>=0:
                i=t["shifted_client"]
                shifted_rej["PBSS"][1]+=1; shifted_rej["SAC"][1]+=1
                if not ctx["INTEGRATED"]["verify"][i]["accept"]: shifted_rej["PBSS"][0]+=1
                if not ctx["INTEGRATED_SAC"]["sac_verify"][i]["accept"]: shifted_rej["SAC"][0]+=1
                for arm,key in (("PBSS","PBSS_alone_weight0"),("INTEGRATED","INTEGRATED_weight0"),
                                ("INTEGRATED_SAC","SAC_weight0")):
                    shifted_rej[key][1]+=1
                    if ctx[arm]["weights"][i]==0.0: shifted_rej[key][0]+=1
                shifted_w["INTEGRATED"].append(ctx["INTEGRATED"]["weights"][i])
                shifted_w["INTEGRATED_SAC"].append(ctx["INTEGRATED_SAC"]["weights"][i])
        # detection families
        for fam in ATTACKS+SAC_FAMS+["mixed","compromised_source"]:
            ctx=t["contexts"][fam]
            for i in mal:
                for stage,mat,rej in (
                    ("PBSS",material_pbss(ctx,i),not ctx["INTEGRATED"]["verify"][i]["accept"]),
                    ("SAC",material_sac(ctx,i),not ctx["INTEGRATED_SAC"]["sac_verify"][i]["accept"])):
                    e=det.setdefault((fam,stage),[0,0,0])
                    if not mat: e[2]+=1
                    else:
                        e[1]+=1; e[0]+=int(rej)
                    if fam in ATTACKS:
                        for dim,val in (("dataset",ds),("seed",seed),("regime",dist)):
                            be=det_by[dim][(val,stage)]
                            if not mat: be[2]+=1
                            else: be[1]+=1; be[0]+=int(rej)
        for i_s,v in t["duplicate"].items():
            dup[1]+=1; dup[0]+=int(v["first_accept"] and not v["second_accept"]
                                   and v["second_reason"]=="replay_seen")
    R["detection"]={f"{fam}:{stage}":dict(**rate(k,n),noop=noop)
                    for (fam,stage),(k,n,noop) in sorted(det.items())}
    R["detection_postcommit_by"]={
        dim:{f"{val}:{stage}":dict(**rate(k,n),noop=noop)
             for (val,stage),(k,n,noop) in sorted(dd.items(),key=lambda x:str(x[0]))}
        for dim,dd in det_by.items()}
    post={stage:[sum(det[(f,stage)][0] for f in ATTACKS),
                 sum(det[(f,stage)][1] for f in ATTACKS),
                 sum(det[(f,stage)][2] for f in ATTACKS)] for stage in ("PBSS","SAC")}
    R["detection_postcommit_pooled"]={s:dict(**rate(k,n),noop=noop)
                                      for s,(k,n,noop) in post.items()}
    sac_forge=[sum(det[(f,"SAC")][0] for f in SAC_FAMS),
               sum(det[(f,"SAC")][1] for f in SAC_FAMS),
               sum(det[(f,"SAC")][2] for f in SAC_FAMS)]
    R["sac_forgery_pooled"]=dict(**rate(sac_forge[0],sac_forge[1]),noop=sac_forge[2])
    R["duplicate"]=rate(*dup)
    R["honest_false_rejection"]={s:rate(*v) for s,v in honest_rej.items()}
    R["honest_false_rejection_under_attacks"]={s:rate(*v) for s,v in honest_rej_attacks.items()}
    R["shifted"]={s:rate(*v) for s,v in shifted_rej.items()}
    R["shifted_mean_weight"]={k:(float(np.mean(v)) if v else None) for k,v in shifted_w.items()}
    R["rejected_weight_zero"]=rate(*rej_weight_zero)
    R["salvage_hash_eq_registered"]=rate(*salvage_hash)
    R["salvage_logged"]=rate(*salvage_logged)
    R["replay"]={a:dict(ok=v[0],produced=v[1],empty=v[2],
                        rate=(v[0]/v[1] if v[1] else None)) for a,v in replay.items()}
    R["empty_aggregates"]=dict(empty_by_ctx)
    # Boundaries: materiality vs honest registered stats (submitted ==
    # self-committed/registered poison, so rel vs committed is ~0 by
    # construction; prior-study convention is material vs honest).
    bnd={"precommit_PBSS_accept":[0,0],"precommit_PBSS_accept_material":[0,0],
         "compromised_SAC_accept":[0,0],"compromised_SAC_accept_material":[0,0],
         "substitution_PBSS_accept":[0,0]}
    for t in ok_splits:
        for i in t["mal"]:
            ctx=t["contexts"]["precommit_poison"]
            mat=material_sac(ctx,i)
            bnd["precommit_PBSS_accept"][1]+=1
            bnd["precommit_PBSS_accept"][0]+=int(ctx["INTEGRATED"]["verify"][i]["accept"])
            if mat:
                bnd["precommit_PBSS_accept_material"][1]+=1
                bnd["precommit_PBSS_accept_material"][0]+=int(
                    ctx["INTEGRATED"]["verify"][i]["accept"])
            ctx=t["contexts"]["compromised_source"]
            hon_hash=t["contexts"]["honest"]["INTEGRATED_SAC"]["audit"]["clients"][i]["registered_stats_sha256"]
            comp_hash=ctx["INTEGRATED_SAC"]["audit"]["clients"][i]["registered_stats_sha256"]
            bnd["compromised_SAC_accept"][1]+=1
            bnd["compromised_SAC_accept"][0]+=int(
                ctx["INTEGRATED_SAC"]["sac_verify"][i]["accept"])
            if comp_hash!=hon_hash:
                bnd["compromised_SAC_accept_material"][1]+=1
                bnd["compromised_SAC_accept_material"][0]+=int(
                    ctx["INTEGRATED_SAC"]["sac_verify"][i]["accept"])
            ctx=t["contexts"]["sac_substitution"]
            bnd["substitution_PBSS_accept"][1]+=1
            bnd["substitution_PBSS_accept"][0]+=int(ctx["INTEGRATED"]["verify"][i]["accept"])
    R["boundaries"]={k:rate(*v) for k,v in bnd.items()}
    # ---- accuracy / contrasts
    def accs(ctx_names,arm,subset=None):
        out=[]
        for t in ok_splits:
            if subset and not subset(t): continue
            for cn in ctx_names:
                a=t["contexts"][cn][arm]["acc"]
                if a is not None: out.append(a)
        return out
    def contrast(ctx_names,arm_a,arm_b,subset=None):
        diffs=[]
        for t in ok_splits:
            if subset and not subset(t): continue
            for cn in ctx_names:
                a=t["contexts"][cn][arm_a]["acc"]; b=t["contexts"][cn][arm_b]["acc"]
                if a is not None and b is not None: diffs.append(a-b)
        return paired(diffs)
    R["accuracy_mean_pct"]={}
    for cn in CTXS:
        R["accuracy_mean_pct"][cn]={arm:(float(np.mean(accs([cn],arm))*100)
                                         if accs([cn],arm) else None) for arm in ARMS}
    R["accuracy_postcommit_pooled_pct"]={arm:float(np.mean(accs(ATTACKS,arm))*100) for arm in ARMS}
    R["contrasts"]={}
    for label,ctxs in (("honest",["honest"]),("postcommit",ATTACKS),
                       ("precommit",["precommit_poison"]),("mixed",["mixed"]),
                       ("compromised",["compromised_source"])):
        R["contrasts"][label]={
            "INTEGRATED-C0star":contrast(ctxs,"INTEGRATED","C0star"),
            "SAC-INTEGRATED":contrast(ctxs,"INTEGRATED_SAC","INTEGRATED"),
            "SAC-C0star":contrast(ctxs,"INTEGRATED_SAC","C0star"),
            "C0star-PBSS":contrast(ctxs,"C0star","PBSS"),
            "SAC-PBSS":contrast(ctxs,"INTEGRATED_SAC","PBSS")}
    # per-dataset honest harm + postcommit SAC gain
    R["per_dataset"]={}
    for ds in sorted(set(t["task"]["dataset"] for t in ok_splits)):
        sub=lambda t,ds=ds: t["task"]["dataset"]==ds
        tt=[t for t in ok_splits if sub(t)]
        R["per_dataset"][ds]=dict(
            n_splits=len(tt),d=tt[0]["d"],C=tt[0]["C"],n=tt[0]["n"],
            honest_acc_pct={arm:float(np.mean(accs(["honest"],arm,sub))*100) for arm in ARMS},
            honest_SAC_minus_PBSS=contrast(["honest"],"INTEGRATED_SAC","PBSS",sub),
            postcommit_SAC_minus_INTEGRATED=contrast(ATTACKS,"INTEGRATED_SAC","INTEGRATED",sub),
            client_size_min=int(min(min(t["client_sizes"]) for t in tt)),
            client_size_max=int(max(max(t["client_sizes"]) for t in tt)))
    R["per_regime_honest"]={}
    for dist in sorted(set(t["task"]["distribution"] for t in ok_splits)):
        sub=lambda t,dist=dist: t["task"]["distribution"]==dist
        R["per_regime_honest"][dist]=dict(
            honest_acc_pct={arm:float(np.mean(accs(["honest"],arm,sub))*100) for arm in ARMS},
            postcommit_SAC_minus_INTEGRATED=contrast(ATTACKS,"INTEGRATED_SAC","INTEGRATED",sub))
    # rare-class accuracy
    R["rare_class_acc_pct"]={}
    for cn in ("honest","precommit_poison","compromised_source"):
        R["rare_class_acc_pct"][cn]={}
        for arm in ARMS:
            vals=[t["contexts"][cn][arm]["per_class"][t["rare"]]
                  for t in ok_splits if t["contexts"][cn][arm]["per_class"]]
            vals=[v for v in vals if v is not None]
            R["rare_class_acc_pct"][cn][arm]=float(np.mean(vals)*100) if vals else None
    # unmodified C0 domain diagnostic (honest clients)
    diag_counts=collections.Counter(); diag_n=0; any_domain=0
    for t in ok_splits:
        for dg in t["honest_c0_diag"]:
            diag_n+=1; codes=set(dg.get("orig_reasons",[]))
            if dg.get("orig_bound_flag"): codes.add("joint_Bcount")
            for c in codes: diag_counts[c]+=1
            if codes & {"diag_bound","B_bound","B_consistency","joint_Bcount"}:
                any_domain+=1
    R["unmodified_c0_honest_diag"]=dict(n_clients=diag_n,
        code_counts=dict(diag_counts),
        any_domain_code=rate(any_domain,diag_n))
    # overhead
    if ok_splits:
        R["overhead_per_split_s"]=dict(
            commit_sign=float(np.mean([t["commit_s"] for t in ok_splits])),
            verify=float(np.mean([t["verify_s"] for t in ok_splits])),
            aggregate=float(np.mean([t["aggregate_s"] for t in ok_splits])),
            cpu=float(np.mean([t["cpu_s"] for t in ok_splits])),
            cache_hits_total=int(sum(t["cache_hits"] for t in ok_splits)),
            peak_rss_kb_max=int(max(t["peak_rss_kb"] for t in ok_splits)))
        R["partition"]=dict(
            repair_moves_total=int(sum(t["repair_moves"] for t in ok_splits)),
            repair_moves_max=int(max(t["repair_moves"] for t in ok_splits)),
            client_size_min=int(min(min(t["client_sizes"]) for t in ok_splits)),
            client_size_max=int(max(max(t["client_sizes"]) for t in ok_splits)))
    # ---- gates
    inj=syn.get("failure_injection",{})
    gates={}
    gates["1_completeness_cap"]=bool(len(tasks)==len(sched["tasks"])
        and len(ok_splits)==len(sched["tasks"])-1 and cpu_total<=sched["cap"])
    gates["2_zero_rejected_influence"]=bool(
        syn.get("zero_influence",{}).get("integrated_identical")
        and syn.get("zero_influence",{}).get("sac_identical_to_honest")
        and rej_weight_zero[0]==rej_weight_zero[1] and rej_weight_zero[1]>0
        and salvage_hash[0]==salvage_hash[1] and salvage_hash[1]>0)
    gates["3_audit_replay"]=bool(all(v[0]==v[1] and v[1]>0 for v in replay.values())
        and syn.get("audit_replay_synthetic") and syn.get("audit_replay_sac_synthetic"))
    gates["4_postcommit_detection"]=bool(all(post[s][0]==post[s][1] and post[s][1]>0
                                             for s in ("PBSS","SAC")))
    gates["5_honest_false_rejection"]=bool(
        honest_rej["PBSS"][0]/max(honest_rej["PBSS"][1],1)<=0.01
        and honest_rej["SAC"][0]/max(honest_rej["SAC"][1],1)<=0.01
        and shifted_rej["PBSS"][0]==0 and shifted_rej["SAC"][0]==0)
    gates["6_sac_forgery_replay"]=bool(sac_forge[0]==sac_forge[1] and sac_forge[1]>0
        and dup[0]==dup[1] and dup[1]>0)
    gates["7_boundaries_reported"]=True
    gates["8_no_silent_fallback"]=bool(inj and all(v["refused"] for v in inj.values())
        and salvage_logged[0]==salvage_logged[1] and salvage_logged[1]>0)
    hon_sac_pbss=R["contrasts"]["honest"]["SAC-PBSS"]["mean_pp"]
    hon_sac_int=R["contrasts"]["honest"]["SAC-INTEGRATED"]["mean_pp"]
    empty_honest=sum(v for k,v in empty_by_ctx.items() if k.startswith("honest:"))
    gates["9_honest_harm_bound"]=bool(hon_sac_pbss is not None and hon_sac_pbss>=-2.0
        and hon_sac_int is not None and hon_sac_int>=-0.5 and empty_honest==0)
    gates["10_synthetic_exactness"]=bool(syn.get("ok"))
    R["gates"]=gates
    R["all_gates_pass"]=bool(all(gates.values()))
    with open(os.path.join(HERE,"result.json"),"w") as f: json.dump(R,f,indent=1)
    print(json.dumps(dict(level=R["level"],tasks=f"{len(tasks)}/{len(sched['tasks'])}",
        splits=len(ok_splits),failed=failed,cpu_total=round(cpu_total,2),
        gates=gates,all_pass=R["all_gates_pass"],
        postcommit=R["detection_postcommit_pooled"],
        sac_forgery=R["sac_forgery_pooled"],duplicate=R["duplicate"],
        honest_rej=R["honest_false_rejection"],shifted=R["shifted"],
        replay=R["replay"],empty=dict(empty_by_ctx),
        honest_acc=R["accuracy_mean_pct"]["honest"],
        postcommit_acc=R["accuracy_postcommit_pooled_pct"],
        contrasts={k:R["contrasts"][k] for k in ("honest","postcommit","precommit")},
        boundaries=R["boundaries"],unmod_diag=R["unmodified_c0_honest_diag"],
        overhead=R.get("overhead_per_split_s")),indent=1))

if __name__=="__main__": main()
