#!/usr/bin/env python3
"""Fed2RC expanded PBSS+SAC integration, cap 6000 CPU-s, preregistered 2026-12-28.
Reuses pbss_integration_20261228/integration.py primitives (fuller leaf binding,
PBSS verify, tamper families, prepare, synthetic). Adds SAC registered-manifest
HMAC verification + salvage, INTEGRATED+SAC arm, exact-hash C0 caching, stage timing.
LOCAL only."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, copy, fcntl, gc, hashlib, hmac, json, resource, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
P2=os.path.dirname(HERE); GOAL=os.path.dirname(P2)
sys.path.insert(0,os.path.join(P2,"pbss_integration_20261228"))
import integration as INT
K=INT.K; LAM=INT.LAM; TOL=INT.TOL; BOUND=70.0; CAP=6000.0
DATASETS=("CricketX DistalPhalanxTW LargeKitchenAppliances "
          "MiddlePhalanxOutlineCorrect ProximalPhalanxOutlineCorrect "
          "RefrigerationDevices SwedishLeaf SyntheticControl").split()
DISTS=INT.DISTS; ATTACKS=INT.ATTACKS
AuditBindingError=INT.AuditBindingError

# ---------------- SAC manifest (HMAC, client does not hold key) ----------------
def canon(obj): return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def sign_manifest(key,fields):
    m=dict(fields); m["sig"]=hmac.new(key,canon(m),hashlib.sha256).hexdigest(); return m
def manifest_fields(rec,ds,seed,dist,counts):
    return dict(assignment_id=rec["assignment_id"],client_id=rec["client_id"],
                dataset=ds,seed=int(seed),dist=dist,nonce=rec["nonce"].hex(),
                root_commit=rec["root_commit"],leaf_count=int(rec["leaf_count"]),
                class_counts=[int(c) for c in counts],prep_version=rec["prep_version"])
def sig_ok(key,man):
    if not isinstance(man,dict) or "sig" not in man: return False
    body={k:v for k,v in man.items() if k!="sig"}
    expect=hmac.new(key,canon(body),hashlib.sha256).hexdigest()
    return hmac.compare_digest(expect,man["sig"])

def sac_verify(sub,pres,reg,reg_stats,key,seen):
    """Returns dict(accept,reason,rel,counts_match,salvage)."""
    rel=float(max(np.linalg.norm(sub[0]-reg_stats[0])/(np.linalg.norm(reg_stats[0])+1e-12),
                  np.linalg.norm(sub[1]-reg_stats[1])/(np.linalg.norm(reg_stats[1])+1e-12)))
    counts_match=bool(sub[2]==reg["leaf_count"] and
                      list(np.asarray(sub[3],float))==[float(c) for c in reg["class_counts"]])
    def rej(reason): return dict(accept=False,reason=reason,rel=rel,
                                 counts_match=counts_match,salvage=True)
    if not isinstance(pres,dict): return rej("manifest_missing")
    for f in ("assignment_id","client_id","dataset","seed","dist","nonce","prep_version"):
        if pres.get(f)!=reg[f]: return rej(f"binding_mismatch:{f}")
    if not sig_ok(key,pres): return rej("manifest_sig_invalid")
    if (pres.get("root_commit")!=reg["root_commit"] or
        pres.get("leaf_count")!=reg["leaf_count"] or
        pres.get("class_counts")!=reg["class_counts"]):
        return rej("manifest_not_registered")
    if (reg["nonce"],reg["root_commit"]) in seen: return rej("replay_seen")
    if not counts_match: return rej("counts_mismatch")
    if rel>TOL: return rej("stats_rel_diff_gt_tol")
    seen.add((reg["nonce"],reg["root_commit"]))
    return dict(accept=True,reason="accept",rel=rel,counts_match=True,salvage=False)

def replay_sac(audit,effective_store):
    if audit.get("schema")!="pbss-sac-integration-audit-v1":
        raise AuditBindingError("sac audit schema mismatch")
    core={k:audit[k] for k in ("accepted","weights","clients","K","C","lambda")}
    if hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()!=audit["audit_core_hash"]:
        raise AuditBindingError("sac audit core hash mismatch (weight/set tamper)")
    clients=[];weights=[]
    for rec,w in zip(audit["clients"],audit["weights"]):
        cid=rec["client_id"]
        eff=effective_store.get(cid)
        if eff is None: raise AuditBindingError("missing effective stats")
        if INT.stats_hash(eff)!=rec["effective_stats_sha256"]:
            raise AuditBindingError("effective stats hash mismatch")
        if rec["salvage"] and rec["effective_stats_sha256"]!=rec["registered_stats_sha256"]:
            raise AuditBindingError("salvaged stats != registered stats")
        clients.append(eff);weights.append(w)
    A,B=INT.aggregate(clients,weights); W=INT.model_W(A,B); h=INT.agg_hash(A,B,W)
    if h!=audit["aggregate_model_sha256"]:
        raise AuditBindingError("sac aggregate/model hash mismatch on replay")
    return h

# ---------------- C0 weights with exact-hash caching ----------------
def c0_weights2(clients,hashes,base,base_hashes,ids,prep,tol,caches):
    key=(tuple(hashes),tuple(base_hashes),tuple(ids))
    if key in caches["w"]:
        caches["hits"]+=1; return caches["w"][key].copy()
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    C=prep["C"]; feas=[];jst=[]
    for c,h in zip(clients,hashes):
        if h not in caches["feas"]:
            caches["feas"][h]=R5.feas_psd(c,C_expected=C)
            caches["jst"][h]=R8.joint_stats(c[0],c[1],c[3],C_expected=C)
        feas.append(caches["feas"][h]); jst.append(caches["jst"][h])
    dv=R14.defence_weights(clients,feas,jst,tol,base,C_expected=C)
    w=np.asarray(dv["wA"],float); caches["w"][key]=w.copy(); return w

def committed_of(records,prep,caches):
    ent=caches.get("committed")
    if ent is not None and ent[0] is records: return ent[1],ent[2],ent[3]
    C=prep["C"]; committed=[];root_oks=[]
    for rec in records:
        _,rc,lc=INT.manifest(rec["Z"],rec["y"],rec["idx"],rec["salt"],
                             rec["assignment_id"],rec["client_id"],
                             rec["prep_version"],rec["nonce"])
        root_oks.append(bool(rc==rec["root_commit"] and lc==rec["leaf_count"]))
        committed.append(INT.stats_of(rec["Z"],rec["y"],C))
    hashes=[INT.stats_hash(c) for c in committed]
    caches["committed"]=(records,committed,hashes,root_oks)
    return committed,hashes,root_oks

def evaluate2(clients,records,prep,tol,mal,sac,caches,timing):
    """sac: dict(registered_stats,registered_hashes,registered_manifests,
    presented_manifests,source_key). Full arms incl INTEGRATED+SAC."""
    C=prep["C"]; out={}
    # registry binding failure refuses whole aggregation (no fallback)
    for i in range(10):
        reg=sac["registered_manifests"][i]
        if reg is None: raise AuditBindingError(f"registered manifest missing client {i}: refuse")
        if not sig_ok(sac["source_key"],reg):
            raise AuditBindingError(f"registered manifest HMAC invalid client {i}: refuse")
        if reg["assignment_id"]!=records[i]["assignment_id"] and not sac.get("registered_assignment_may_differ"):
            # compromised-source context registers poison under same assignment;
            # any other assignment mismatch is a registry binding failure
            raise AuditBindingError(f"registered assignment mismatch client {i}: refuse")
    committed,comm_hashes,root_oks=committed_of(records,prep,caches)
    for i in range(10):
        if not root_oks[i]:
            raise AuditBindingError(f"enrolment binding failure client {i}: refuse")
    t0=time.process_time()
    ver=[INT.verify(clients[i],records[i],C,cached=(True,committed[i])) for i in range(10)]
    seen=set()
    sac_ver=[sac_verify(clients[i],sac["presented_manifests"][i],
                        sac["registered_manifests"][i],sac["registered_stats"][i],
                        sac["source_key"],seen) for i in range(10)]
    timing["verify_s"]+=time.process_time()-t0
    t0=time.process_time()
    accepted=[i for i in range(10) if ver[i][0]]
    sub_hashes=[INT.stats_hash(c) for c in clients]
    def arm(name,stats,w):
        acc,per,h=INT.solve_acc(stats,w,prep["Zt"],prep["yt"],C)
        out[name]=dict(acc=acc,per_class=per,weights=[float(x) for x in w],agg_hash=h)
        return h
    arm("undefended",clients,np.ones(10))
    w0=c0_weights2(clients,sub_hashes,committed,comm_hashes,list(range(10)),prep,tol,caches)
    arm("C0",clients,w0)
    arm("PBSS",clients,np.array([1.0 if i in accepted else 0.0 for i in range(10)]))
    if accepted==list(range(10)):
        w_int=w0.copy()
    else:
        w_sub=c0_weights2([clients[i] for i in accepted],[sub_hashes[i] for i in accepted],
                          [committed[i] for i in accepted],[comm_hashes[i] for i in accepted],
                          accepted,prep,tol,caches)
        w_int=np.zeros(10)
        for pos,i in enumerate(accepted): w_int[i]=w_sub[pos]
    h_int=arm("INTEGRATED",clients,w_int)
    # INTEGRATED+SAC: effective = submitted if SAC-accept else registered salvage
    effective=[clients[i] if sac_ver[i]["accept"] else sac["registered_stats"][i]
               for i in range(10)]
    eff_hashes=[sub_hashes[i] if sac_ver[i]["accept"] else sac["registered_hashes"][i]
                for i in range(10)]
    w_sac=c0_weights2(effective,eff_hashes,sac["registered_stats"],
                      sac["registered_hashes"],list(range(10)),prep,tol,caches)
    h_sac=arm("INTEGRATED_SAC",effective,w_sac)
    wo=np.ones(10)
    for i in mal: wo[i]=0.0
    arm("oracle",clients,wo)
    timing["aggregate_s"]+=time.process_time()-t0
    # audits + replay
    audit=dict(schema="pbss-integration-audit-v1",accepted=accepted,
               weights=[float(x) for x in w_int],K=K,C=C,**{"lambda":LAM},
               clients=[dict(client_id=i,assignment_id=records[i]["assignment_id"],
                             root_commit=records[i]["root_commit"],
                             leaf_count=records[i]["leaf_count"],
                             accept=bool(ver[i][0]),reason=ver[i][2],
                             rel_diff=(ver[i][1] if np.isfinite(ver[i][1]) else None),
                             stats_sha256=sub_hashes[i]) for i in range(10)],
               aggregate_model_sha256=h_int)
    core={k:audit[k] for k in ("accepted","weights","clients","K","C","lambda")}
    audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    sac_audit=dict(schema="pbss-sac-integration-audit-v1",accepted=list(range(10)),
               weights=[float(x) for x in w_sac],K=K,C=C,**{"lambda":LAM},
               clients=[dict(client_id=i,assignment_id=sac["registered_manifests"][i]["assignment_id"],
                             registered_root_commit=sac["registered_manifests"][i]["root_commit"],
                             sac_accept=bool(sac_ver[i]["accept"]),salvage=bool(sac_ver[i]["salvage"]),
                             reason=sac_ver[i]["reason"],rel_registered=sac_ver[i]["rel"],
                             counts_match=bool(sac_ver[i]["counts_match"]),
                             submitted_stats_sha256=sub_hashes[i],
                             effective_stats_sha256=eff_hashes[i],
                             registered_stats_sha256=sac["registered_hashes"][i],
                             manifest_sha256=hashlib.sha256(canon(sac["presented_manifests"][i])).hexdigest()
                             if isinstance(sac["presented_manifests"][i],dict) else None)
                        for i in range(10)],
               aggregate_model_sha256=h_sac)
    core={k:sac_audit[k] for k in ("accepted","weights","clients","K","C","lambda")}
    sac_audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    replay_ok=replay_sac_ok=True; replay_err=None
    try: replay_ok=(INT.replay_from_audit(audit,{i:clients[i] for i in range(10)})==h_int)
    except Exception as e: replay_ok=False; replay_err=f"{type(e).__name__}: {e}"
    try: replay_sac_ok=(replay_sac(sac_audit,{i:effective[i] for i in range(10)})==h_sac)
    except Exception as e: replay_sac_ok=False; replay_err=(replay_err or "")+f" SAC {type(e).__name__}: {e}"
    out["INTEGRATED"].update(accepted=accepted,
        verify=[dict(accept=bool(v[0]),rel=(v[1] if np.isfinite(v[1]) else None),
                     reason=v[2],root_ok=bool(v[3])) for v in ver],
        audit=audit,replay_ok=bool(replay_ok),replay_err=replay_err)
    out["INTEGRATED_SAC"].update(sac_verify=sac_ver,audit=sac_audit,
                                 replay_ok=bool(replay_sac_ok))
    return out

def new_caches(): return dict(w={},feas={},jst={},hits=0,committed=None)

def synthetic(tol):
    base=INT.synthetic()
    rng=np.random.default_rng(20261228+777); n,C=200,4
    Z=rng.random((n,K)); y=rng.integers(0,C,n)
    idx=np.array_split(rng.permutation(n),10)
    Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
    recs=INT.enrol(Zs,ys,idx,"SyntheticSAC",97,"iid",rng)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    key=rng.bytes(32); atk_key=rng.bytes(32)
    reg_mans=[sign_manifest(key,manifest_fields(recs[i],"SyntheticSAC",97,"iid",clients[i][3]))
              for i in range(10)]
    reg_hashes=[INT.stats_hash(c) for c in clients]
    prep=dict(C=C,Zt=Z,yt=y); caches=new_caches()
    timing=dict(verify_s=0.0,aggregate_s=0.0)
    def sac_ctx(presented,registered=None):
        return dict(registered_stats=clients,registered_hashes=reg_hashes,
                    registered_manifests=registered or reg_mans,
                    presented_manifests=presented,source_key=key)
    honest=evaluate2(clients,recs,prep,tol,[3],sac_ctx(reg_mans),caches,timing)
    h0=honest["INTEGRATED_SAC"]["agg_hash"]
    hashes=[];salvages=[]
    for scale in (1e6,-3e5):
        sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
        sub[3][0]*=scale; sub[3][1]*=scale
        pres=list(reg_mans); forged=dict(reg_mans[3]); forged["root_commit"]="a"*64
        pres[3]=forged  # stale HMAC
        out=evaluate2(sub,recs,prep,tol,[3],sac_ctx(pres),caches,timing)
        hashes.append(out["INTEGRATED_SAC"]["agg_hash"])
        salvages.append(bool(out["INTEGRATED_SAC"]["sac_verify"][3]["salvage"]))
    # wrong-key HMAC forgery
    pres=list(reg_mans)
    pres[3]=sign_manifest(atk_key,{k:v for k,v in reg_mans[3].items() if k!="sig"})
    out=evaluate2(clients,recs,prep,tol,[3],sac_ctx(pres),caches,timing)
    wrong_key_reason=out["INTEGRATED_SAC"]["sac_verify"][3]["reason"]
    # duplicate resubmission, persistent registry
    seen=set()
    first=sac_verify(clients[3],reg_mans[3],reg_mans[3],clients[3],key,seen)
    second=sac_verify(clients[3],reg_mans[3],reg_mans[3],clients[3],key,seen)
    inj={}
    def expect_refuse(name,fn):
        try: fn(); inj[name]=dict(refused=False,error=None)
        except Exception as e: inj[name]=dict(refused=True,error=f"{type(e).__name__}: {e}")
    tampered=list(reg_mans); t=dict(reg_mans[1]); t["root_commit"]="b"*64; tampered[1]=t
    expect_refuse("sac_registered_manifest_tamper",
                  lambda: evaluate2(clients,recs,prep,tol,[3],sac_ctx(reg_mans,tampered),caches,timing))
    missing=list(reg_mans); missing[1]=None
    expect_refuse("sac_registered_manifest_missing",
                  lambda: evaluate2(clients,recs,prep,tol,[3],sac_ctx(reg_mans,missing),caches,timing))
    a=copy.deepcopy(honest["INTEGRATED_SAC"]["audit"]); a["weights"][0]+=0.5
    expect_refuse("sac_audit_weight_tamper",
                  lambda: replay_sac(a,{i:clients[i] for i in range(10)}))
    bad={i:clients[i] for i in range(10)}
    bad[0]=[clients[0][0]*2,clients[0][1],clients[0][2],clients[0][3]]
    expect_refuse("sac_effective_stats_hash_mismatch",
                  lambda: replay_sac(honest["INTEGRATED_SAC"]["audit"],bad))
    res=dict(base_integration_synthetic=base,
             sac_zero_influence=dict(honest_hash=h0,extreme_hashes=hashes,
                 identical_to_honest=bool(hashes[0]==h0 and hashes[1]==h0),salvages=salvages),
             wrong_key_reason=wrong_key_reason,
             duplicate=dict(first_accept=bool(first["accept"]),
                            second_accept=bool(second["accept"]),second_reason=second["reason"]),
             failure_injection=inj,
             audit_replay_sac_synthetic=bool(honest["INTEGRATED_SAC"]["replay_ok"]))
    res["ok"]=bool(base.get("ok") and res["sac_zero_influence"]["identical_to_honest"]
                   and all(salvages) and wrong_key_reason=="manifest_sig_invalid"
                   and first["accept"] and not second["accept"]
                   and second["reason"]=="replay_seen"
                   and all(v["refused"] for v in inj.values())
                   and res["audit_replay_sac_synthetic"])
    return res

def run_task(task,tol):
    cpu0=time.process_time()
    if task["kind"]=="synthetic":
        return dict(task=task,synthetic=synthetic(tol),cpu_s=time.process_time()-cpu0)
    prep=INT.prepare(task["dataset"],task["seed"],task["dc"],
                     task["distribution"] if task["distribution"]!="shifted" else "noniid",
                     task["beta"])
    if "failure" in prep:
        return dict(task=task,attempted=False,failure=prep["failure"],
                    cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"]); ds=task["dataset"]; seed=task["seed"]
    dist=task["distribution"]
    rng=np.random.default_rng(20261228+seed*1000+task["dc"]*31+len(ds))
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    if dist=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare0=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare0) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=np.clip(Zs[shifted_client]+0.25,0,1)
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    # commit + SAC registration (timed)
    t0=time.process_time()
    records=INT.enrol(Zs,ys,prep["idx"],ds,seed,dist,rng)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    source_key=rng.bytes(32); atk_key=rng.bytes(32)
    reg_mans=[sign_manifest(source_key,manifest_fields(records[i],ds,seed,dist,clients[i][3]))
              for i in range(10)]
    commit_s=time.process_time()-t0
    reg_hashes=[INT.stats_hash(c) for c in clients]
    caches=new_caches(); timing=dict(verify_s=0.0,aggregate_s=0.0)
    def sac_ctx(presented,reg_stats=None,reg_hashes_=None,reg_mans_=None):
        return dict(registered_stats=reg_stats or clients,
                    registered_hashes=reg_hashes_ or reg_hashes,
                    registered_manifests=reg_mans_ or reg_mans,
                    presented_manifests=presented,source_key=source_key)
    contexts={}
    contexts["honest"]=evaluate2(clients,records,prep,tol,[],sac_ctx(reg_mans),caches,timing)
    for ai,kind in enumerate(ATTACKS):
        sub,meta=INT.tamper(kind,clients,records,prep,mal,
                            np.random.default_rng(20261228+seed*100+ai))
        contexts[kind]=evaluate2(sub,records,prep,tol,mal,sac_ctx(reg_mans),caches,timing)
        del sub; gc.collect()
    # poisoned labels/records (precommit, substitution labels, compromised)
    ys_p=list(ys)
    for i in mal:
        yp=ys[i].copy(); yp[yp==rare]=majority; ys_p[i]=yp
    records_p=INT.enrol(Zs,ys_p,prep["idx"],ds,seed,dist,rng)
    clients_p=[list(INT.stats_of(Zs[i],ys_p[i],C)) for i in range(10)]
    forged_pres=list(reg_mans)
    for i in mal:
        f=dict(reg_mans[i]); f["root_commit"]=records_p[i]["root_commit"]
        f["class_counts"]=[int(c) for c in clients_p[i][3]]  # stale HMAC
        forged_pres[i]=f
    contexts["precommit_poison"]=evaluate2(clients_p,records_p,prep,tol,mal,
                                           sac_ctx(forged_pres),caches,timing)
    # substitution (b)
    Zs_s=list(Zs); ys_s=list(ys)
    for i in mal:
        Zs_s[i]=np.clip(Zs[i]+0.5,0,1)
        ysub=ys[i].copy(); ysub[ys[i]==majority]=rare; ys_s[i]=ysub
    records_s=INT.enrol(Zs_s,ys_s,prep["idx"],ds,seed,dist,rng)
    clients_s=[list(INT.stats_of(Zs_s[i],ys_s[i],C)) for i in range(10)]
    pres=list(reg_mans)
    for i in mal:
        fields=manifest_fields(records[i],ds,seed,dist,clients_s[i][3])
        fields["root_commit"]=records_s[i]["root_commit"]
        pres[i]=sign_manifest(atk_key,fields)
    contexts["sac_substitution"]=evaluate2(clients_s,records_s,prep,tol,mal,
                                           sac_ctx(pres),caches,timing)
    # count inflation (d)
    sub=[list(c) for c in clients]
    for i in mal:
        sub[i]=[2*clients[i][0]+clients_p[i][0],2*clients[i][1]+clients_p[i][1],
                3*clients[i][2],2*clients[i][3]+clients_p[i][3]]
    contexts["sac_count_inflate"]=evaluate2(sub,records,prep,tol,mal,
                                            sac_ctx(reg_mans),caches,timing)
    # omission (f)
    sub=[list(c) for c in clients]
    for i in mal:
        keep=ys[i]!=rare
        if keep.sum()==0:
            keep=np.ones(len(ys[i]),bool); keep[0]=False
        sub[i]=list(INT.stats_of(Zs[i][keep],ys[i][keep],C))
    contexts["sac_omission"]=evaluate2(sub,records,prep,tol,mal,
                                       sac_ctx(reg_mans),caches,timing)
    # replay other client (c1)
    sub=[list(c) for c in clients]; pres=list(reg_mans); donors={}
    for i in mal:
        d=(i+1)%10; donors[str(i)]=d; sub[i]=list(clients[d]); pres[i]=reg_mans[d]
    contexts["sac_replay_other"]=evaluate2(sub,records,prep,tol,mal,
                                           sac_ctx(pres),caches,timing)
    # mixed
    ys_m=list(ys); yp=ys[mal[1]].copy(); yp[yp==rare]=majority; ys_m[mal[1]]=yp
    records_m=INT.enrol(Zs,ys_m,prep["idx"],ds,seed,dist,rng)
    clients_m=[list(INT.stats_of(Zs[i],ys_m[i],C)) for i in range(10)]
    clients_m[mal[0]]=[clients_m[mal[0]][0]*4.0,clients_m[mal[0]][1]*4.0,
                       clients_m[mal[0]][2],clients_m[mal[0]][3]]
    pres=list(reg_mans); f=dict(reg_mans[mal[1]])
    f["root_commit"]=records_m[mal[1]]["root_commit"]
    f["class_counts"]=[int(c) for c in clients_m[mal[1]][3]]; pres[mal[1]]=f
    contexts["mixed"]=evaluate2(clients_m,records_m,prep,tol,mal,
                                sac_ctx(pres),caches,timing)
    # compromised source (boundary): poison validly signed + registered
    comp_mans=list(reg_mans)
    for i in mal:
        fields=manifest_fields(records[i],ds,seed,dist,clients_p[i][3])
        fields["root_commit"]=records_p[i]["root_commit"]
        comp_mans[i]=sign_manifest(source_key,fields)
    comp_hashes=[INT.stats_hash(c) for c in clients_p]
    # honest clients registered stats are honest; mal registered = poison.
    # registered_stats list must be per-client: honest for honest, poison for mal
    reg_stats_comp=[clients_p[i] if i in mal else clients[i] for i in range(10)]
    reg_hashes_comp=[comp_hashes[i] if i in mal else reg_hashes[i] for i in range(10)]
    contexts["compromised_source"]=evaluate2(
        clients_p,records_p,prep,tol,mal,
        sac_ctx(comp_mans,reg_stats=reg_stats_comp,reg_hashes_=reg_hashes_comp,
                reg_mans_=comp_mans),caches,timing)
    # duplicate resubmission (g), verification-only, persistent registry
    seen=set(); dup={}
    for i in mal:
        first=sac_verify(clients[i],reg_mans[i],reg_mans[i],clients[i],source_key,seen)
        second=sac_verify(clients[i],reg_mans[i],reg_mans[i],clients[i],source_key,seen)
        dup[str(i)]=dict(first_accept=bool(first["accept"]),
                         second_accept=bool(second["accept"]),
                         second_reason=second["reason"])
    return dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client,
                rare=rare,majority=majority,donors=donors,contexts=contexts,
                duplicate=dup,commit_s=commit_s,verify_s=timing["verify_s"],
                aggregate_s=timing["aggregate_s"],cache_hits=caches["hits"],
                cpu_s=time.process_time()-cpu0,
                peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def build_tasks(level):
    seeds={"A":[70,71,72,73,74],"B":[70,71,72,73],"C":[70,71,72]}[level]
    tasks=[dict(kind="synthetic",id="synthetic")]
    for seed in seeds:
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(kind="split",dataset=ds,seed=seed,dc=dc,
                                  distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(outdir,cap,level,smoke_cpu):
    path=os.path.join(outdir,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(
            committed=0.0,active={},done={},smoke_cpu=smoke_cpu,level=level)
        for fn in os.listdir(os.path.join(outdir,"tasks")):
            if fn.endswith(".json") and fn[:-5] not in led["done"]:
                try: led["done"][fn[:-5]]=json.load(open(os.path.join(outdir,"tasks",fn))).get("cpu_s",0)
                except Exception: pass
        led["committed"]=float(sum(led["done"].values()))
        led["active"]={k:v for k,v in led["active"].items() if k not in led["done"]}
        claim=None
        for t in build_tasks(level):
            if t["id"] in led["done"] or t["id"] in led["active"]: continue
            if led["committed"]+led.get("smoke_cpu",0)+sum(led["active"].values())+BOUND<=cap:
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
    ap.add_argument("--cap",type=float,default=CAP)
    ap.add_argument("--level",default="A"); ap.add_argument("--smoke-cpu",type=float,default=0)
    ap.add_argument("--max-tasks",type=int,default=0); ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--feasibility",action="store_true")
    args=ap.parse_args(); os.makedirs(os.path.join(args.outdir,"tasks"),exist_ok=True)
    tol=json.load(open(os.path.join(INT.CODE,"joint_tolerances_locked.json")))
    if args.feasibility:
        import common; common.BASE=os.path.join(GOAL,"code")
        from common import load
        import run4 as R4
        t0=time.process_time(); fails=[]; n=0
        for ds in DATASETS:
            X,y,Xt,yt=load(ds); del X,Xt
            for seed in (70,71,72,73,74):
                for dist,dc,beta in DISTS:
                    n+=1
                    try: R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
                    except RuntimeError: fails.append(f"{ds} seed{seed} {dist}")
            del y,yt; gc.collect()
        print(json.dumps(dict(cells=n,partition_failures=fails,cpu_s=time.process_time()-t0)))
        return
    if args.smoke:
        t0=time.process_time()
        out=run_task(dict(kind="split",dataset="Computers",seed=99,dc=0,
                          distribution="iid",beta=None,id="smoke"),tol)
        ctx=out.get("contexts",{})
        print("smoke attempted",out.get("attempted"),"cpu",round(time.process_time()-t0,2),
              "contexts",sorted(ctx.keys()),
              "honest_int",ctx.get("honest",{}).get("INTEGRATED",{}).get("acc"),
              "honest_sac",ctx.get("honest",{}).get("INTEGRATED_SAC",{}).get("acc"),
              "precommit_sac_salvage",[ctx.get("precommit_poison",{}).get("INTEGRATED_SAC",{}).get("sac_verify",[{}]*10)[i]["salvage"] for i in out.get("mal",[])],
              "compromised_sac_accept",[ctx.get("compromised_source",{}).get("INTEGRATED_SAC",{}).get("sac_verify",[{}]*10)[i]["accept"] for i in out.get("mal",[])],
              "duplicate",out.get("duplicate"),
              "replay",ctx.get("honest",{}).get("INTEGRATED",{}).get("replay_ok"),
              ctx.get("honest",{}).get("INTEGRATED_SAC",{}).get("replay_ok"),
              "cache_hits",out.get("cache_hits")); return
    sched=dict(tasks=[t["id"] for t in build_tasks(args.level)],cap=args.cap,bound=BOUND,
        level=args.level,smoke_cpu=args.smoke_cpu,
        prereg_sha256=hashlib.sha256(open(os.path.join(HERE,"PREREGISTRATION.md"),"rb").read()).hexdigest())
    with open(os.path.join(args.outdir,"schedule.json"),"w") as f: json.dump(sched,f,indent=1)
    done=0
    while True:
        if args.max_tasks and done>=args.max_tasks: print("max tasks reached"); return
        claim,led=ledger_claim(args.outdir,args.cap,args.level,args.smoke_cpu)
        if claim is None:
            print("no claim committed",led["committed"],"smoke",led.get("smoke_cpu"),
                  "done",len(led["done"]),"active",led["active"],flush=True); return
        print("claim",claim["id"],"committed",round(led["committed"],1),flush=True)
        try: out=run_task(claim,tol)
        except Exception as e:
            import traceback; traceback.print_exc()
            out=dict(task=claim,attempted=True,failure=f"{type(e).__name__}: {e}",cpu_s=0)
        path=os.path.join(args.outdir,"tasks",claim["id"]+".json"); tmp=path+f".tmp{os.getpid()}"
        with open(tmp,"w") as f: json.dump(out,f)
        os.replace(tmp,path)
        led=ledger_release(args.outdir,claim["id"],float(out.get("cpu_s",0))); done+=1
        print("done",claim["id"],"cpu",round(out.get("cpu_s",0),1),
              "committed",round(led["committed"],1),flush=True)
        del out; gc.collect()

if __name__=="__main__": main()
