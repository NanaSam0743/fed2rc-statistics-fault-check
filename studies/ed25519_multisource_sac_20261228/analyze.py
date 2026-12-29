#!/usr/bin/env python3
"""Analyze Ed25519 multi-source SAC panel vs preregistered gates."""
import json, math, os, collections
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
SMOKE_CPU=1.923892582; CAP=3000.0
ATTACKS=["unauthorised_signer","wrong_source_impersonation","cross_source_replay",
 "cross_assignment_replay","batch_substitution","batch_omission","batch_duplication",
 "count_inflation","precommit_label_flip_forge","post_rotation_old_key","revoked_key",
 "server_forgery"]
REPLAY_ALL={"cross_assignment_replay"}  # denominator = all cells
def wilson(k,n):
    if n==0: return [None,None]
    p=k/n; z=1.96; den=1+z*z/n
    c=(p+z*z/(2*n))/den; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0.0,c-h),min(1.0,c+h)]
def paired(diffs):
    d=np.asarray(diffs,float); n=len(d)
    if n==0: return dict(n=0,mean_pp=None,ci95_pp=[None,None])
    se=float(d.std(ddof=1)/math.sqrt(n)) if n>1 else 0.0
    return dict(n=n,mean_pp=float(100*d.mean()),
                ci95_pp=[float(100*(d.mean()-1.96*se)),float(100*(d.mean()+1.96*se))])
def rate(k,n): return dict(k=int(k),n=int(n),rate=(k/n if n else None),wilson95=wilson(k,n))

tasks={}
for fn in os.listdir(os.path.join(HERE,"out","tasks")):
    if fn.endswith(".json"):
        d=json.load(open(os.path.join(HERE,"out","tasks",fn))); tasks[d["task"]["id"]]=d
syn=tasks["synthetic"]["synthetic"]
splits=[d for d in tasks.values() if d["task"]["kind"]=="split"]
cpu_tasks=sum(d["cpu_s"] for d in tasks.values()); cpu_total=cpu_tasks+SMOKE_CPU

# per-attack cells: material = rel>1e-8 or counts mismatch (vs registered honest;
# compromised registered=poison so materiality there uses honest-registered
# equivalent: rel vs honest is not stored; use sac rel=0 + report separately)
cells={a:[] for a in ATTACKS+["compromised_source"]}
honest_cells=[]; honest_under_attack=[0,0]
replay_ok={"INTEGRATED":[0,0],"INTEGRATED_ED25519_SAC":[0,0]}
salvage_hash=[0,0]; salvage_logged=[0,0]; sac_rejections=0
pbss_rejected_weight_zero=[0,0]
acc={}  # context -> list of (int,sac,undef,oracle)
dup=[0,0]; dup_first=[0,0]
precommit_pbss_accept=[0,0]; precommit_pbss_material_accept=[0,0]
comp_accept=[0,0]
for d in splits:
    mal=d["mal"]; ds=d["task"]["dataset"]; seed=d["task"]["seed"]; dist=d["task"]["distribution"]
    for name,ctx in d["contexts"].items():
        sv=ctx["INTEGRATED_ED25519_SAC"]["sac_verify"]
        audit=ctx["INTEGRATED_ED25519_SAC"]["audit"]["clients"]
        for arm in replay_ok:
            replay_ok[arm][1]+=1; replay_ok[arm][0]+=bool(ctx[arm]["replay_ok"])
        for i in range(10):
            if sv[i]["salvage"]:
                sac_rejections+=1
                salvage_hash[1]+=1
                salvage_hash[0]+=bool(audit[i]["effective_stats_sha256"]==audit[i]["registered_stats_sha256"])
                salvage_logged[1]+=1; salvage_logged[0]+=bool(audit[i]["salvage"])
            if not ctx["INTEGRATED"]["verify"][i]["accept"]:
                pbss_rejected_weight_zero[1]+=1
                pbss_rejected_weight_zero[0]+=bool(ctx["INTEGRATED"]["weights"][i]==0.0)
        acc.setdefault(name,[]).append((ctx["INTEGRATED"]["acc"],
            ctx["INTEGRATED_ED25519_SAC"]["acc"],ctx["undefended"]["acc"],ctx["oracle"]["acc"]))
        if name=="honest":
            for i in range(10): honest_cells.append(bool(sv[i]["accept"]))
        else:
            for i in range(10):
                if i not in mal:
                    honest_under_attack[1]+=1; honest_under_attack[0]+=bool(sv[i]["accept"])
        if name in cells:
            for i in mal:
                material=bool(sv[i]["rel"]>1e-8 or not sv[i]["counts_match"])
                cells[name].append(dict(dataset=ds,seed=seed,dist=dist,client=i,
                    source=d["sources"][str(i)],accept=bool(sv[i]["accept"]),
                    reason=sv[i]["reason"],rel=sv[i]["rel"],
                    counts_match=bool(sv[i]["counts_match"]),material=material,
                    pbss_accept=bool(ctx["INTEGRATED"]["verify"][i]["accept"])))
        if name=="precommit_label_flip_forge":
            for i in mal:
                precommit_pbss_accept[1]+=1
                precommit_pbss_accept[0]+=bool(ctx["INTEGRATED"]["verify"][i]["accept"])
                if sv[i]["rel"]>1e-8 or not sv[i]["counts_match"]:
                    precommit_pbss_material_accept[1]+=1
                    precommit_pbss_material_accept[0]+=bool(ctx["INTEGRATED"]["verify"][i]["accept"])
        if name=="compromised_source":
            for i in mal:
                comp_accept[1]+=1; comp_accept[0]+=bool(sv[i]["accept"])
    for i in mal:
        dd=d["duplicate"][str(i)]
        dup_first[1]+=1; dup_first[0]+=bool(dd["first_accept"])
        dup[1]+=1; dup[0]+=bool(not dd["second_accept"] and dd["second_reason"]=="replay_seen")

def attack_summary(name):
    cs=cells[name]
    mat=[c for c in cs if c["material"]] if name not in REPLAY_ALL else cs
    rej=sum(not c["accept"] for c in mat); rej_all=sum(not c["accept"] for c in cs)
    out=dict(realised_material_rejection=rate(rej,len(mat)),
             all_cells_rejection=rate(rej_all,len(cs)),
             noop_cells=int(len(cs)-sum(c["material"] for c in cs)),
             reasons=dict(collections.Counter(c["reason"] for c in cs)),
             by_dataset={},by_seed={},by_dist={},by_source={})
    for key,field in (("by_dataset","dataset"),("by_seed","seed"),("by_dist","dist"),("by_source","source")):
        groups=collections.defaultdict(list)
        for c in mat: groups[str(c[field])].append(c)
        out[key]={g:rate(sum(not c["accept"] for c in v),len(v)) for g,v in sorted(groups.items())}
    return out
attacks={a:attack_summary(a) for a in ATTACKS}
honest_acc=rate(sum(honest_cells),len(honest_cells))
# accuracy
acc_summary={}
for name,rows in acc.items():
    arr=np.array(rows,float)
    acc_summary[name]=dict(n=len(rows),
        INTEGRATED=float(100*arr[:,0].mean()),SAC=float(100*arr[:,1].mean()),
        undefended=float(100*arr[:,2].mean()),oracle=float(100*arr[:,3].mean()),
        sac_minus_integrated=paired(arr[:,1]-arr[:,0]))
pooled_diffs=[]; pooled_rows=[]
for a in ATTACKS:
    # split-level pooled only where at least one mal cell material (or replay-all)
    for d in splits:
        ctx=d["contexts"][a]; sv=ctx["INTEGRATED_ED25519_SAC"]["sac_verify"]
        if a in REPLAY_ALL or any(sv[i]["rel"]>1e-8 or not sv[i]["counts_match"] for i in d["mal"]):
            pooled_diffs.append(ctx["INTEGRATED_ED25519_SAC"]["acc"]-ctx["INTEGRATED"]["acc"])
            pooled_rows.append((ctx["INTEGRATED"]["acc"],ctx["INTEGRATED_ED25519_SAC"]["acc"]))
honest_cost=acc_summary["honest"]["sac_minus_integrated"]
gates={}
gates["1_completeness_cap"]=dict(pass_=bool(len(tasks)==55 and len(splits)==54
    and all(d.get("attempted") for d in splits) and cpu_total<=CAP),
    tasks=f"{len(tasks)}/55",splits=f"{len(splits)}/54",cpu_total=cpu_total,cap=CAP)
g2=all(attacks[a]["realised_material_rejection"]["k"]==attacks[a]["realised_material_rejection"]["n"]
       and attacks[a]["realised_material_rejection"]["n"]>0 for a in ATTACKS) \
   and dup[0]==dup[1] and dup[1]>0
gates["2_attack_rejection_100pct"]=dict(pass_=bool(g2),
    per_attack={a:f"{attacks[a]['realised_material_rejection']['k']}/{attacks[a]['realised_material_rejection']['n']}" for a in ATTACKS},
    duplicate_replay=f"{dup[0]}/{dup[1]}")
gates["3_honest_acceptance_ge99"]=dict(pass_=bool(honest_acc["rate"]>=0.99),honest=honest_acc,
    honest_under_attacks=rate(*honest_under_attack))
gates["4_zero_rejected_influence"]=dict(pass_=bool(
    salvage_hash[0]==salvage_hash[1] and pbss_rejected_weight_zero[0]==pbss_rejected_weight_zero[1]
    and syn["zero_influence"]["identical_to_honest"]),
    salvage_hash_eq_registered=f"{salvage_hash[0]}/{salvage_hash[1]}",
    pbss_rejected_weight_zero=f"{pbss_rejected_weight_zero[0]}/{pbss_rejected_weight_zero[1]}",
    synthetic_extreme_identical=syn["zero_influence"]["identical_to_honest"])
gates["5_audit_replay_100pct"]=dict(pass_=bool(
    all(v[0]==v[1] for v in replay_ok.values())
    and syn["audit_replay_synthetic"] and syn["audit_replay_sac_synthetic"]),
    panel={k:f"{v[0]}/{v[1]}" for k,v in replay_ok.items()})
gates["6_boundaries_reported"]=dict(pass_=True,  # reporting gate
    compromised_source_acceptance=rate(*comp_accept),
    precommit_pbss_acceptance=rate(*precommit_pbss_accept),
    precommit_pbss_material_acceptance=rate(*precommit_pbss_material_accept))
gates["7_no_silent_fallback"]=dict(pass_=bool(
    all(v["refused"] for v in syn["failure_injection"].values())
    and salvage_logged[0]==salvage_logged[1]==sac_rejections),
    failure_injection={k:v["refused"] for k,v in syn["failure_injection"].items()},
    salvage_logged=f"{salvage_logged[0]}/{salvage_logged[1]}")
gates["8_honest_cost"]=dict(pass_=bool(honest_cost["mean_pp"]>=-0.5),contrast=honest_cost)
gates["9_synthetic_exactness"]=dict(pass_=bool(syn["ok"]),
    rfc8032=syn["rfc8032"],honest_accept=syn["honest_accept"],
    server_forgery_ed25519_verifies=syn["server_forgery_ed25519_verifies"],
    server_forgery_hmac_verifies=syn["server_forgery_hmac_verifies"],
    duplicate=syn["duplicate"])
# fix key name pass_ -> pass in output
gates={k:{("pass" if kk=="pass_" else kk):vv for kk,vv in v.items()} for k,v in gates.items()}
result=dict(
    tasks_scheduled=55,tasks_done=len(tasks),splits=len(splits),
    smoke_cpu=SMOKE_CPU,cpu_tasks=cpu_tasks,cpu_total=cpu_total,cap=CAP,
    datasets=sorted(set(d["task"]["dataset"] for d in splits)),
    seeds=sorted(set(d["task"]["seed"] for d in splits)),
    dists=sorted(set(d["task"]["distribution"] for d in splits)),
    synthetic=syn,attacks=attacks,duplicate_replay=rate(*dup),
    duplicate_first_accept=rate(*dup_first),
    honest_acceptance=honest_acc,honest_under_attacks=rate(*honest_under_attack),
    compromised_source_acceptance=rate(*comp_accept),
    accuracy=acc_summary,
    pooled_material_attack_sac_minus_integrated=paired(pooled_diffs),
    overhead=dict(mean_commit_sign_register_s=float(np.mean([d["commit_s"] for d in splits])),
        mean_verify_s_per_split_14ctx=float(np.mean([d["verify_s"] for d in splits])),
        mean_aggregate_s_per_split=float(np.mean([d["aggregate_s"] for d in splits])),
        mean_cpu_s_per_split=float(np.mean([d["cpu_s"] for d in splits])),
        cache_hits=int(sum(d["cache_hits"] for d in splits)),
        peak_rss_kb_max=int(max(d["peak_rss_kb"] for d in splits))),
    gates=gates,all_gates_pass=bool(all(g["pass"] for g in gates.values())),
    prereg_sha256=__import__("hashlib").sha256(open(os.path.join(HERE,"PREREGISTRATION.md"),"rb").read()).hexdigest())
with open(os.path.join(HERE,"result.json"),"w") as f: json.dump(result,f,indent=1)
print(json.dumps(dict(all_gates_pass=result["all_gates_pass"],cpu_total=round(cpu_total,2),
  gates={k:v["pass"] for k,v in gates.items()},
  honest=honest_acc,compromised=rate(*comp_accept),
  attacks={a:(attacks[a]["realised_material_rejection"],attacks[a]["noop_cells"],attacks[a]["reasons"]) for a in ATTACKS},
  duplicate=rate(*dup),honest_cost=honest_cost,
  pooled=result["pooled_material_attack_sac_minus_integrated"],
  acc={k:(round(v["INTEGRATED"],2),round(v["SAC"],2),round(v["sac_minus_integrated"]["mean_pp"],3)) for k,v in acc_summary.items()},
  overhead=result["overhead"]),indent=1))
