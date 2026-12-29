#!/usr/bin/env python3
"""Fed2RC Ed25519 multi-source SAC, cap 3000 CPU-s, preregistered 2026-12-28.
Reuse: nonucr experiment (prepare_nonucr, c0star_weights, solve_acc_d,
replay_d, replay_sac_d), integration.py PBSS primitives, pilot_v2.py
pure-Python Ed25519 (RFC 8032). Server holds public keys only.
LOCAL only, nice-10, 1 thread, simulated sources."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, copy, fcntl, gc, hashlib, hmac, importlib.util, json, resource, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
P2=os.path.dirname(HERE); GOAL=os.path.dirname(P2)
CODE=os.path.join(GOAL,"code")
def _load(name,path):
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m; spec.loader.exec_module(m); return m
sys.path.insert(0,os.path.join(P2,"pbss_integration_20261228")); sys.path.insert(0,CODE); sys.path.insert(0,P2)
import integration as INT
NU=_load("nonucr_exp",os.path.join(P2,"nonucr_crosssilo_20261228","experiment.py"))
PV=_load("pilot_v2",os.path.join(P2,"trusted_source_pilot_20261228","pilot_v2.py"))
ed_keypair,ed_sign,ed_verify,ed_verify_cached,canon=(PV.ed_keypair,PV.ed_sign,PV.ed_verify,
                                                     PV.ed_verify_cached,PV.canon)
LAM=1.0; TOL=1e-8; BOUND=20.0; CAP=3000.0
AuditBindingError=INT.AuditBindingError
DATASETS=["iris","wine","breast_cancer","sonar","ionosphere","vehicle"]
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1)]
SOURCES=["source-A","source-B","source-C"]
PREP_VERSION=NU.PREP_VERSION
CONTEXTS=["honest","unauthorised_signer","wrong_source_impersonation","cross_source_replay",
 "cross_assignment_replay","batch_substitution","batch_omission","batch_duplication",
 "count_inflation","precommit_label_flip_forge","post_rotation_old_key","revoked_key",
 "server_forgery","compromised_source"]

def src_of(i): return SOURCES[i%3]

# ---------------- registry / sources (server sees registry only) ----------------
class Source:
    """Holds private seeds; never passed to server verification."""
    def __init__(self,rng,sid):
        self.id=sid; self.keys={}  # epoch -> (seed,pk)
        for ep in (1,2,3):
            seed=rng.bytes(32); _,pk=ed_keypair(seed); self.keys[ep]=(seed,pk)
    def sign(self,epoch,fields):
        seed,pk=self.keys[epoch]; m=dict(fields)
        m["sig"]=ed_sign(seed,pk,canon(m)).hex(); return m

def build_registry(rng,sources):
    """Registrar-signed certs; returns (registry, registrar_pk, root_hash).
    Registry = public material only: certs + revocation list."""
    reg_seed=rng.bytes(32); _,reg_pk=ed_keypair(reg_seed)
    status={1:"superseded",2:"revoked",3:"active"}
    certs={}; revoked=[]
    for s in sources:
        for ep in (1,2,3):
            kid=f"{s.id}-epoch{ep}"
            cert=dict(source_id=s.id,key_id=kid,pk=s.keys[ep][1].hex(),epoch=ep,
                      status=status[ep],valid_epochs=[ep,ep] if ep<3 else [3,999])
            cert["cert_sig"]=ed_sign(reg_seed,reg_pk,canon(cert)).hex()
            certs[kid]=cert
            if status[ep]=="revoked": revoked.append(kid)
    registry=dict(certs=certs,revocation_list=sorted(revoked),
                  registrar_pk=reg_pk.hex())
    root=hashlib.sha256(canon(registry)).hexdigest()
    return registry,root

def verify_registry(registry,expected_root):
    if hashlib.sha256(canon(registry)).hexdigest()!=expected_root:
        raise AuditBindingError("registry root hash mismatch: refuse")
    reg_pk=bytes.fromhex(registry["registrar_pk"])
    for kid,cert in registry["certs"].items():
        body={k:v for k,v in cert.items() if k!="cert_sig"}
        if not ed_verify_cached(reg_pk,canon(body),bytes.fromhex(cert["cert_sig"])):
            raise AuditBindingError(f"registry cert sig invalid {kid}: refuse")
        if cert["key_id"]!=kid:
            raise AuditBindingError(f"registry key_id mismatch {kid}: refuse")
    for kid in registry["revocation_list"]:
        if registry["certs"].get(kid,{}).get("status")!="revoked":
            raise AuditBindingError(f"revocation list inconsistency {kid}: refuse")

def manifest_fields(rec,ds,seed,dist,counts,source_id,epoch=3):
    return dict(source_id=source_id,key_id=f"{source_id}-epoch{epoch}",epoch=epoch,
        assignment_id=rec["assignment_id"],client_id=rec["client_id"],dataset=ds,
        seed=int(seed),dist=dist,nonce=rec["nonce"].hex(),root_commit=rec["root_commit"],
        leaf_count=int(rec["leaf_count"]),class_counts=[int(c) for c in counts],
        prep_version=rec["prep_version"])

def sac_verify_ed(sub,pres,reg,reg_stats,registry,seen):
    rel=float(max(np.linalg.norm(sub[0]-reg_stats[0])/(np.linalg.norm(reg_stats[0])+1e-12),
                  np.linalg.norm(sub[1]-reg_stats[1])/(np.linalg.norm(reg_stats[1])+1e-12)))
    counts_match=bool(sub[2]==reg["leaf_count"] and
        list(np.asarray(sub[3],float))==[float(c) for c in reg["class_counts"]])
    def rej(reason): return dict(accept=False,reason=reason,rel=rel,
                                 counts_match=counts_match,salvage=True)
    if not isinstance(pres,dict): return rej("manifest_missing")
    # identity: authorised source for this assignment
    if pres.get("source_id")!=reg["source_id"]:
        return rej("source_not_authorised_for_assignment")
    cert=registry["certs"].get(pres.get("key_id"))
    if cert is None or cert["source_id"]!=pres.get("source_id"):
        return rej("unknown_key")
    if pres.get("key_id") in registry["revocation_list"] or cert["status"]=="revoked":
        return rej("key_revoked")
    if cert["status"]!="active" or pres.get("epoch")!=reg["epoch"] or cert["epoch"]!=reg["epoch"]:
        return rej("key_not_current_post_rotation")
    for f in ("assignment_id","client_id","dataset","seed","dist","nonce","prep_version"):
        if pres.get(f)!=reg[f]: return rej(f"binding_mismatch:{f}")
    body={k:v for k,v in pres.items() if k!="sig"}
    try: sig=bytes.fromhex(pres.get("sig",""))
    except Exception: return rej("manifest_sig_invalid")
    if not ed_verify_cached(bytes.fromhex(cert["pk"]),canon(body),sig):
        return rej("manifest_sig_invalid")
    if (pres.get("root_commit")!=reg["root_commit"] or
        pres.get("leaf_count")!=reg["leaf_count"] or
        pres.get("class_counts")!=reg["class_counts"]):
        return rej("manifest_not_registered")
    if (reg["nonce"],reg["root_commit"]) in seen: return rej("replay_seen")
    if not counts_match: return rej("counts_mismatch")
    if rel>TOL: return rej("stats_rel_diff_gt_tol")
    seen.add((reg["nonce"],reg["root_commit"]))
    return dict(accept=True,reason="accept",rel=rel,counts_match=True,salvage=False)

# ---------------- evaluate (INTEGRATED vs INTEGRATED+Ed25519-SAC) ----------------
def evaluate(clients,records,prep,tol,mal,sac,caches,timing):
    C=prep["C"]; d=prep["d"]; out={}
    verify_registry(sac["registry"],sac["registry_root"])  # refuse on tamper
    for i in range(10):
        reg=sac["registered_manifests"][i]
        if reg is None: raise AuditBindingError(f"registered manifest missing client {i}: refuse")
        cert=sac["registry"]["certs"].get(reg.get("key_id"))
        if cert is None or cert["status"]!="active":
            raise AuditBindingError(f"registered manifest key not active client {i}: refuse")
        body={k:v for k,v in reg.items() if k!="sig"}
        if not ed_verify_cached(bytes.fromhex(cert["pk"]),canon(body),bytes.fromhex(reg["sig"])):
            raise AuditBindingError(f"registered manifest Ed25519 sig invalid client {i}: refuse")
        if reg["assignment_id"]!=records[i]["assignment_id"] and not sac.get("registered_assignment_may_differ"):
            raise AuditBindingError(f"registered assignment mismatch client {i}: refuse")
    committed,comm_hashes,root_oks=NU.committed_of(records,prep,caches)
    for i in range(10):
        if not root_oks[i]: raise AuditBindingError(f"enrolment binding failure client {i}: refuse")
    t0=time.process_time()
    ver=[INT.verify(clients[i],records[i],C,cached=(True,committed[i])) for i in range(10)]
    seen=set()
    sac_ver=[sac_verify_ed(clients[i],sac["presented_manifests"][i],
             sac["registered_manifests"][i],sac["registered_stats"][i],
             sac["registry"],seen) for i in range(10)]
    timing["verify_s"]+=time.process_time()-t0
    t0=time.process_time()
    accepted=[i for i in range(10) if ver[i][0]]
    sub_hashes=[INT.stats_hash(c) for c in clients]
    def arm(name,stats,w):
        acc,per,h=NU.solve_acc_d(stats,w,prep["Zt"],prep["yt"],C)
        out[name]=dict(acc=acc,per_class=per,weights=[float(x) for x in w],
                       agg_hash=h,empty=bool(h is None)); return h
    arm("undefended",clients,np.ones(10))
    if accepted==list(range(10)):
        w_int=NU.c0star_weights(clients,sub_hashes,committed,comm_hashes,list(range(10)),prep,tol,caches)
    elif accepted:
        w_sub=NU.c0star_weights([clients[i] for i in accepted],[sub_hashes[i] for i in accepted],
            [committed[i] for i in accepted],[comm_hashes[i] for i in accepted],accepted,prep,tol,caches)
        w_int=np.zeros(10)
        for pos,i in enumerate(accepted): w_int[i]=w_sub[pos]
    else: w_int=np.zeros(10)
    h_int=arm("INTEGRATED",clients,w_int)
    effective=[clients[i] if sac_ver[i]["accept"] else sac["registered_stats"][i] for i in range(10)]
    eff_hashes=[sub_hashes[i] if sac_ver[i]["accept"] else sac["registered_hashes"][i] for i in range(10)]
    w_sac=NU.c0star_weights(effective,eff_hashes,sac["registered_stats"],
                            sac["registered_hashes"],list(range(10)),prep,tol,caches)
    h_sac=arm("INTEGRATED_ED25519_SAC",effective,w_sac)
    wo=np.ones(10)
    for i in mal: wo[i]=0.0
    arm("oracle",clients,wo)
    timing["aggregate_s"]+=time.process_time()-t0
    audit=dict(schema="pbss-nonucr-audit-v1",accepted=accepted,
        weights=[float(x) for x in w_int],d=d,C=C,**{"lambda":LAM},
        clients=[dict(client_id=i,assignment_id=records[i]["assignment_id"],
            root_commit=records[i]["root_commit"],leaf_count=records[i]["leaf_count"],
            accept=bool(ver[i][0]),reason=ver[i][2],
            rel_diff=(ver[i][1] if np.isfinite(ver[i][1]) else None),
            stats_sha256=sub_hashes[i]) for i in range(10)],
        aggregate_model_sha256=h_int)
    core={k:audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    sac_audit=dict(schema="pbss-sac-nonucr-audit-v1",accepted=list(range(10)),
        weights=[float(x) for x in w_sac],d=d,C=C,**{"lambda":LAM},
        registry_root=sac["registry_root"],
        clients=[dict(client_id=i,source_id=sac["registered_manifests"][i]["source_id"],
            key_id=sac["registered_manifests"][i]["key_id"],
            assignment_id=sac["registered_manifests"][i]["assignment_id"],
            registered_root_commit=sac["registered_manifests"][i]["root_commit"],
            sac_accept=bool(sac_ver[i]["accept"]),salvage=bool(sac_ver[i]["salvage"]),
            reason=sac_ver[i]["reason"],rel_registered=sac_ver[i]["rel"],
            counts_match=bool(sac_ver[i]["counts_match"]),
            submitted_stats_sha256=sub_hashes[i],effective_stats_sha256=eff_hashes[i],
            registered_stats_sha256=sac["registered_hashes"][i],
            manifest_sha256=hashlib.sha256(canon(sac["presented_manifests"][i])).hexdigest()
                if isinstance(sac["presented_manifests"][i],dict) else None) for i in range(10)],
        aggregate_model_sha256=h_sac)
    core={k:sac_audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    sac_audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    def replay_try(fn,a,store,h):
        if h is None: return False,"empty_aggregate"
        try: return bool(fn(a,store)==h),None
        except Exception as e: return False,f"{type(e).__name__}: {e}"
    rok,rerr=replay_try(NU.replay_d,audit,{i:clients[i] for i in range(10)},h_int)
    sok,serr=replay_try(NU.replay_sac_d,sac_audit,{i:effective[i] for i in range(10)},h_sac)
    out["INTEGRATED"].update(accepted=accepted,
        verify=[dict(accept=bool(v[0]),rel=(v[1] if np.isfinite(v[1]) else None),
                     reason=v[2],root_ok=bool(v[3])) for v in ver],
        audit=audit,replay_ok=rok,replay_err=rerr)
    out["INTEGRATED_ED25519_SAC"].update(sac_verify=sac_ver,audit=sac_audit,
                                         replay_ok=sok,replay_err=serr)
    return out

def new_caches(): return NU.new_caches()

def make_sources(rng):
    sources=[Source(rng,s) for s in SOURCES]
    registry,root=build_registry(rng,sources)
    return sources,registry,root

def sign_registered(sources,records,ds,seed,dist,clients):
    by_id={s.id:s for s in sources}
    return [by_id[src_of(i)].sign(3,manifest_fields(records[i],ds,seed,dist,clients[i][3],src_of(i)))
            for i in range(10)]

# ---------------- synthetic (smoke; non-panel) ----------------
def synthetic(tol):
    res={}
    seed=bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    _,pk=ed_keypair(seed)
    sig=ed_sign(seed,pk,b"")
    res["rfc8032"]=dict(pk_ok=bool(pk.hex()=="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"),
        sig_ok=bool(sig.hex()==("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                                "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")),
        verify_ok=bool(ed_verify(pk,b"",sig)),verify_wrong_msg_rejected=bool(not ed_verify(pk,b"x",sig)))
    rng=np.random.default_rng(20261228+999); n,d,C=1000,16,4
    Z=rng.normal(0,1,(n,d)); y=rng.integers(0,C,n)
    idx=np.array_split(rng.permutation(n),10)
    Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
    recs=INT.enrol(Zs,ys,idx,"SyntheticEd25519",98,"iid",rng,prep_version=PREP_VERSION)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    sources,registry,root=make_sources(rng)
    reg_mans=sign_registered(sources,recs,"SyntheticEd25519",98,"iid",clients)
    reg_hashes=[INT.stats_hash(c) for c in clients]
    prep=dict(C=C,d=d,Zt=Z,yt=y); caches=new_caches(); timing=dict(verify_s=0.0,aggregate_s=0.0)
    def ctx(presented,registered=None,registry_=None):
        return dict(registered_stats=clients,registered_hashes=reg_hashes,
            registered_manifests=registered or reg_mans,presented_manifests=presented,
            registry=registry_ or registry,registry_root=root)
    honest=evaluate(clients,recs,prep,tol,[3],ctx(reg_mans),caches,timing)
    h0=honest["INTEGRATED_ED25519_SAC"]["agg_hash"]
    res["honest_accept"]=int(sum(v["accept"] for v in honest["INTEGRATED_ED25519_SAC"]["sac_verify"]))
    hashes=[];salvages=[];reasons=[]
    for scale in (1e6,-3e5):
        sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
        sub[3][0]*=scale; sub[3][1]*=scale
        pres=list(reg_mans); f=dict(reg_mans[3]); f["root_commit"]="a"*64; pres[3]=f
        o=evaluate(sub,recs,prep,tol,[3],ctx(pres),caches,timing)
        hashes.append(o["INTEGRATED_ED25519_SAC"]["agg_hash"])
        salvages.append(bool(o["INTEGRATED_ED25519_SAC"]["sac_verify"][3]["salvage"]))
        reasons.append(o["INTEGRATED_ED25519_SAC"]["sac_verify"][3]["reason"])
    res["zero_influence"]=dict(honest_hash=h0,extreme_hashes=hashes,
        identical_to_honest=bool(all(h==h0 for h in hashes)),salvages=salvages,reasons=reasons)
    # server forgery vs HMAC contrast: server holds pk (Ed25519) / key (HMAC)
    src_pk=bytes.fromhex(registry["certs"][reg_mans[3]["key_id"]]["pk"])
    forged_fields={k:v for k,v in reg_mans[3].items() if k!="sig"}
    forged_fields["root_commit"]="c"*64
    _,fake_pk=ed_keypair(src_pk)  # server tries pk bytes as seed
    server_sig=ed_sign(src_pk,fake_pk,canon(forged_fields))
    res["server_forgery_ed25519_verifies"]=bool(ed_verify(src_pk,canon(forged_fields),server_sig))
    hmac_key=rng.bytes(32)  # prior design: server holds this symmetric key
    hmac_sig=hmac.new(hmac_key,canon(forged_fields),hashlib.sha256).hexdigest()
    res["server_forgery_hmac_verifies"]=bool(hmac.compare_digest(
        hmac.new(hmac_key,canon(forged_fields),hashlib.sha256).hexdigest(),hmac_sig))
    seen=set()
    first=sac_verify_ed(clients[3],reg_mans[3],reg_mans[3],clients[3],registry,seen)
    second=sac_verify_ed(clients[3],reg_mans[3],reg_mans[3],clients[3],registry,seen)
    res["duplicate"]=dict(first_accept=bool(first["accept"]),
        second_accept=bool(second["accept"]),second_reason=second["reason"])
    inj={}
    def expect_refuse(name,fn):
        try: fn(); inj[name]=dict(refused=False,error=None)
        except Exception as e: inj[name]=dict(refused=True,error=f"{type(e).__name__}: {e}")
    bad_reg=copy.deepcopy(registry)
    bad_reg["certs"]["source-A-epoch3"]["pk"]="00"*32
    expect_refuse("registry_cert_tamper",
        lambda: evaluate(clients,recs,prep,tol,[3],ctx(reg_mans,registry_=bad_reg),caches,timing))
    tampered=list(reg_mans); t=dict(reg_mans[1]); t["root_commit"]="b"*64; tampered[1]=t
    expect_refuse("registered_manifest_tamper",
        lambda: evaluate(clients,recs,prep,tol,[3],ctx(reg_mans,registered=tampered),caches,timing))
    missing=list(reg_mans); missing[1]=None
    expect_refuse("registered_manifest_missing",
        lambda: evaluate(clients,recs,prep,tol,[3],ctx(reg_mans,registered=missing),caches,timing))
    a=copy.deepcopy(honest["INTEGRATED_ED25519_SAC"]["audit"]); a["weights"][0]+=0.5
    expect_refuse("sac_audit_weight_tamper",
        lambda: NU.replay_sac_d(a,{i:clients[i] for i in range(10)}))
    bad={i:clients[i] for i in range(10)}
    bad[0]=[clients[0][0]*2,clients[0][1],clients[0][2],clients[0][3]]
    expect_refuse("sac_effective_stats_hash_mismatch",
        lambda: NU.replay_sac_d(honest["INTEGRATED_ED25519_SAC"]["audit"],bad))
    res["failure_injection"]=inj
    res["audit_replay_synthetic"]=bool(honest["INTEGRATED"]["replay_ok"])
    res["audit_replay_sac_synthetic"]=bool(honest["INTEGRATED_ED25519_SAC"]["replay_ok"])
    res["registry_root"]=root
    res["ok"]=bool(all(res["rfc8032"].values()) and res["honest_accept"]==10
        and res["zero_influence"]["identical_to_honest"] and all(salvages)
        and not res["server_forgery_ed25519_verifies"] and res["server_forgery_hmac_verifies"]
        and first["accept"] and not second["accept"] and second["reason"]=="replay_seen"
        and all(v["refused"] for v in inj.values())
        and res["audit_replay_synthetic"] and res["audit_replay_sac_synthetic"])
    return res

# ---------------- panel task ----------------
def run_task(task,tol):
    cpu0=time.process_time()
    if task["kind"]=="synthetic":
        return dict(task=task,synthetic=synthetic(tol),cpu_s=time.process_time()-cpu0)
    ds=task["dataset"]; seed=task["seed"]; dist=task["distribution"]
    try: prep=NU.prepare_nonucr(ds,seed,task["dc"],dist,task["beta"])
    except Exception as e:
        return dict(task=task,attempted=False,failure=f"{type(e).__name__}: {e}",
                    cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    rng=np.random.default_rng(20261228+seed*1000+task["dc"]*31+NU.DS_INDEX[ds])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    t0=time.process_time()
    records=INT.enrol(Zs,ys,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    sources,registry,root=make_sources(rng)
    by_id={s.id:s for s in sources}
    reg_mans=sign_registered(sources,records,ds,seed,dist,clients)
    commit_s=time.process_time()-t0
    reg_hashes=[INT.stats_hash(c) for c in clients]
    caches=new_caches(); timing=dict(verify_s=0.0,aggregate_s=0.0)
    def ctx(presented,reg_stats=None,reg_hashes_=None,reg_mans_=None):
        return dict(registered_stats=reg_stats or clients,
            registered_hashes=reg_hashes_ or reg_hashes,
            registered_manifests=reg_mans_ or reg_mans,
            presented_manifests=presented,registry=registry,registry_root=root)
    # poisoned (rare->majority) batch, self-committed records
    ys_p=list(ys)
    for i in mal:
        yp=ys[i].copy(); yp[yp==rare]=majority; ys_p[i]=yp
    records_p=INT.enrol(Zs,ys_p,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients_p=[list(INT.stats_of(Zs[i],ys_p[i],C)) for i in range(10)]
    def poison_fields(i,epoch=3,source_id=None):
        sid=source_id or src_of(i)
        f=manifest_fields(records[i],ds,seed,dist,clients_p[i][3],sid,epoch=epoch)
        f["root_commit"]=records_p[i]["root_commit"]; return f
    contexts={}
    contexts["honest"]=evaluate(clients,records,prep,tol,[],ctx(reg_mans),caches,timing)
    # unauthorised signer: attacker key, claims correct source/key_id
    atk_seed=rng.bytes(32); _,atk_pk=ed_keypair(atk_seed)
    pres=list(reg_mans)
    for i in mal:
        f=poison_fields(i); f["sig"]=ed_sign(atk_seed,atk_pk,canon(f)).hex(); pres[i]=f
    contexts["unauthorised_signer"]=evaluate(clients_p,records_p,prep,tol,mal,ctx(pres),caches,timing)
    # wrong-source impersonation: other enrolled source signs validly
    pres=list(reg_mans)
    for i in mal:
        other=SOURCES[(i+1)%3]
        pres[i]=by_id[other].sign(3,poison_fields(i,source_id=other))
    contexts["wrong_source_impersonation"]=evaluate(clients_p,records_p,prep,tol,mal,ctx(pres),caches,timing)
    # cross-source replay: donor from different source
    sub=[list(c) for c in clients]; pres=list(reg_mans); donors={}
    for i in mal:
        d=next(j for j in range(10) if j%3!=i%3 and j not in mal)
        donors[str(i)]=d; sub[i]=list(clients[d]); pres[i]=reg_mans[d]
    contexts["cross_source_replay"]=evaluate(sub,records,prep,tol,mal,ctx(pres),caches,timing)
    # cross-assignment replay: correct source, different assignment/nonce, honest stats
    pres=list(reg_mans)
    for i in mal:
        f=manifest_fields(records[i],ds,seed,dist,clients[i][3],src_of(i))
        f["assignment_id"]=records[i]["assignment_id"]+"|round2"
        f["nonce"]=rng.bytes(16).hex()
        pres[i]=by_id[src_of(i)].sign(3,f)
    contexts["cross_assignment_replay"]=evaluate(clients,records,prep,tol,mal,ctx(pres),caches,timing)
    # batch substitution: substituted records self-committed, genuine manifest
    Zs_s=list(Zs); ys_s=list(ys)
    for i in mal:
        Zs_s[i]=Zs[i]+1.0; ysub=ys[i].copy(); ysub[ys[i]==majority]=rare; ys_s[i]=ysub
    records_s=INT.enrol(Zs_s,ys_s,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients_s=[list(INT.stats_of(Zs_s[i],ys_s[i],C)) for i in range(10)]
    contexts["batch_substitution"]=evaluate(clients_s,records_s,prep,tol,mal,ctx(reg_mans),caches,timing)
    # batch omission
    sub=[list(c) for c in clients]
    for i in mal:
        keep=ys[i]!=rare
        if keep.sum()==0: keep=np.ones(len(ys[i]),bool); keep[0]=False
        sub[i]=list(INT.stats_of(Zs[i][keep],ys[i][keep],C))
    contexts["batch_omission"]=evaluate(sub,records,prep,tol,mal,ctx(reg_mans),caches,timing)
    # batch duplication: exactly 2x
    sub=[list(c) for c in clients]
    for i in mal:
        sub[i]=[2*clients[i][0],2*clients[i][1],2*clients[i][2],2*clients[i][3]]
    contexts["batch_duplication"]=evaluate(sub,records,prep,tol,mal,ctx(reg_mans),caches,timing)
    # count inflation: 2x honest + poison
    sub=[list(c) for c in clients]
    for i in mal:
        sub[i]=[2*clients[i][0]+clients_p[i][0],2*clients[i][1]+clients_p[i][1],
                3*clients[i][2],2*clients[i][3]+clients_p[i][3]]
    contexts["count_inflation"]=evaluate(sub,records,prep,tol,mal,ctx(reg_mans),caches,timing)
    # precommit label-flip forge: stale signature
    pres=list(reg_mans)
    for i in mal:
        f=dict(reg_mans[i]); f["root_commit"]=records_p[i]["root_commit"]
        f["class_counts"]=[int(c) for c in clients_p[i][3]]; pres[i]=f
    contexts["precommit_label_flip_forge"]=evaluate(clients_p,records_p,prep,tol,mal,ctx(pres),caches,timing)
    # post-rotation old key (epoch1, superseded) and revoked key (epoch2)
    for name,epoch in (("post_rotation_old_key",1),("revoked_key",2)):
        pres=list(reg_mans)
        for i in mal:
            pres[i]=by_id[src_of(i)].sign(epoch,poison_fields(i,epoch=epoch))
        contexts[name]=evaluate(clients_p,records_p,prep,tol,mal,ctx(pres),caches,timing)
    # server forgery: server holds only pk; tries pk bytes as signing seed
    pres=list(reg_mans)
    for i in mal:
        f=poison_fields(i)
        src_pk=bytes.fromhex(registry["certs"][f["key_id"]]["pk"])
        _,fake_pk=ed_keypair(src_pk)
        f["sig"]=ed_sign(src_pk,fake_pk,canon(f)).hex(); pres[i]=f
    contexts["server_forgery"]=evaluate(clients_p,records_p,prep,tol,mal,ctx(pres),caches,timing)
    # compromised authorised source (boundary): valid sign + register poison
    comp_mans=list(reg_mans)
    for i in mal:
        comp_mans[i]=by_id[src_of(i)].sign(3,poison_fields(i))
    comp_hashes=[INT.stats_hash(c) for c in clients_p]
    reg_stats_comp=[clients_p[i] if i in mal else clients[i] for i in range(10)]
    reg_hashes_comp=[comp_hashes[i] if i in mal else reg_hashes[i] for i in range(10)]
    contexts["compromised_source"]=evaluate(clients_p,records_p,prep,tol,mal,
        ctx(comp_mans,reg_stats=reg_stats_comp,reg_hashes_=reg_hashes_comp,reg_mans_=comp_mans),
        caches,timing)
    # duplicate replay, verification-only, persistent registry
    seen=set(); dup={}
    for i in mal:
        first=sac_verify_ed(clients[i],reg_mans[i],reg_mans[i],clients[i],registry,seen)
        second=sac_verify_ed(clients[i],reg_mans[i],reg_mans[i],clients[i],registry,seen)
        dup[str(i)]=dict(first_accept=bool(first["accept"]),
                         second_accept=bool(second["accept"]),second_reason=second["reason"])
    return dict(task=task,attempted=True,C=C,d=prep["d"],mal=mal,rare=rare,
        majority=majority,donors=donors,contexts=contexts,duplicate=dup,
        sources={str(i):src_of(i) for i in range(10)},registry_root=root,
        revocation_list=registry["revocation_list"],
        n=prep["n"],n_train=prep["n_train"],n_test=prep["n_test"],
        commit_s=commit_s,verify_s=timing["verify_s"],aggregate_s=timing["aggregate_s"],
        cache_hits=caches["hits"],cpu_s=time.process_time()-cpu0,
        peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def build_tasks():
    tasks=[dict(kind="synthetic",id="synthetic")]
    for seed in (90,91,92):
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                tasks.append(dict(kind="split",dataset=ds,seed=seed,dc=dc,
                    distribution=dist,beta=beta,id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(outdir,cap,smoke_cpu):
    path=os.path.join(outdir,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={},smoke_cpu=smoke_cpu)
        for fn in os.listdir(os.path.join(outdir,"tasks")):
            if fn.endswith(".json") and fn[:-5] not in led["done"]:
                try: led["done"][fn[:-5]]=json.load(open(os.path.join(outdir,"tasks",fn))).get("cpu_s",0)
                except Exception: pass
        led["committed"]=float(sum(led["done"].values()))
        led["active"]={k:v for k,v in led["active"].items() if k not in led["done"]}
        claim=None
        for t in build_tasks():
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
    ap.add_argument("--smoke-cpu",type=float,default=0)
    ap.add_argument("--max-tasks",type=int,default=0); ap.add_argument("--smoke",action="store_true")
    args=ap.parse_args(); os.makedirs(os.path.join(args.outdir,"tasks"),exist_ok=True)
    tol=json.load(open(os.path.join(CODE,"joint_tolerances_locked.json")))
    if args.smoke:
        t0=time.process_time(); syn=synthetic(tol)
        print(json.dumps(dict(smoke_cpu=time.process_time()-t0,synthetic_ok=syn["ok"],
            rfc8032=syn["rfc8032"],honest_accept=syn["honest_accept"],
            zero_influence_identical=syn["zero_influence"]["identical_to_honest"],
            server_forgery_ed25519_verifies=syn["server_forgery_ed25519_verifies"],
            server_forgery_hmac_verifies=syn["server_forgery_hmac_verifies"],
            duplicate=syn["duplicate"],
            failure_injection={k:v["refused"] for k,v in syn["failure_injection"].items()})))
        return
    sched=dict(tasks=[t["id"] for t in build_tasks()],cap=args.cap,bound=BOUND,
        smoke_cpu=args.smoke_cpu,
        prereg_sha256=hashlib.sha256(open(os.path.join(HERE,"PREREGISTRATION.md"),"rb").read()).hexdigest())
    with open(os.path.join(args.outdir,"schedule.json"),"w") as f: json.dump(sched,f,indent=1)
    done=0
    while True:
        if args.max_tasks and done>=args.max_tasks: print("max tasks reached"); return
        claim,led=ledger_claim(args.outdir,args.cap,args.smoke_cpu)
        if claim is None:
            print("no claim committed",led["committed"],"smoke",led.get("smoke_cpu"),
                  "done",len(led["done"]),"active",led["active"],flush=True); return
        print("claim",claim["id"],"committed",round(led["committed"],2),flush=True)
        try: out=run_task(claim,tol)
        except Exception as e:
            import traceback; traceback.print_exc()
            out=dict(task=claim,attempted=True,failure=f"{type(e).__name__}: {e}",cpu_s=0)
        path=os.path.join(args.outdir,"tasks",claim["id"]+".json"); tmp=path+f".tmp{os.getpid()}"
        with open(tmp,"w") as f: json.dump(out,f)
        os.replace(tmp,path)
        led=ledger_release(args.outdir,claim["id"],float(out.get("cpu_s",0))); done+=1
        print("done",claim["id"],"cpu",round(out.get("cpu_s",0),2),
              "committed",round(led["committed"],2),flush=True)
        del out; gc.collect()

if __name__=="__main__": main()
