#!/usr/bin/env python3
"""Fed2RC PBSS+Fed2RC end-to-end integration, cap 3500 CPU-s, preregistered 2026-12-28.
Pipeline: enrolment commitment (fuller leaf binding + authenticated leaf count)
-> submission -> PBSS gate (tol 1e-8) -> C0 defence_weights ONLY over accepted
-> weighted aggregate -> audit log. Local fallback (lab Tailscale auth blocked)."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, fcntl, gc, hashlib, json, resource, struct, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
GOAL=os.environ.get("FED2RC_GOAL",os.path.dirname(os.path.dirname(HERE)))
P2=os.path.join(GOAL,"studies"); CODE=os.path.join(GOAL,"code")
sys.path.insert(0,CODE); sys.path.insert(0,P2)
K=924; LAM=1.0; BOUND=55.0; TOL=1e-8
DATASETS="CricketY DistalPhalanxOutlineCorrect MedicalImages MiddlePhalanxTW OSULeaf ProximalPhalanxTW SmallKitchenAppliances SmoothSubspace".split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
ATTACKS=["pair_gram_perm","scale","gaussian","labelflip_stats",
         "class_targeted_stats","moment_mimicry_stats"]

class AuditBindingError(RuntimeError): pass

def _lp(b):
    if isinstance(b,str): b=b.encode()
    return struct.pack('<Q',len(b))+b

def merkle(leaves):
    if not leaves: return hashlib.sha256(b"empty").hexdigest()
    cur=leaves[:]
    while len(cur)>1:
        nxt=[]
        for i in range(0,len(cur),2):
            a=cur[i]; b=cur[i+1] if i+1<len(cur) else a
            nxt.append(hashlib.sha256(bytes.fromhex(a)+bytes.fromhex(b)).hexdigest())
        cur=nxt
    return cur[0]

def leaf_hash(salt,assignment_id,client_id,prep_version,nonce,idx,label,row):
    h=hashlib.sha256(); h.update(b"PBSS-LEAF-v2")
    for f in (salt,assignment_id,str(client_id),prep_version,nonce):
        h.update(_lp(f))
    h.update(struct.pack('<q',int(idx))); h.update(struct.pack('<i',int(label)))
    h.update(np.ascontiguousarray(row,dtype=np.float64).tobytes())
    return h.hexdigest()

def manifest(Zi,yi,idx_i,salt,assignment_id,client_id,prep_version,nonce):
    leaves=[leaf_hash(salt,assignment_id,client_id,prep_version,nonce,idx_i[j],yi[j],Zi[j])
            for j in range(len(yi))]
    root=merkle(leaves)
    h=hashlib.sha256(); h.update(b"PBSS-ROOT-v2")
    h.update(_lp(assignment_id)); h.update(_lp(str(client_id)))
    h.update(struct.pack('<Q',len(leaves))); h.update(bytes.fromhex(root))
    return root,h.hexdigest(),len(leaves)

def stats_of(Zi,yi,C):
    return Zi.T@Zi, Zi.T@np.eye(C)[yi], len(yi), np.bincount(yi,minlength=C).astype(float)

def stats_hash(c):
    h=hashlib.sha256()
    h.update(np.ascontiguousarray(c[0],dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(c[1],dtype=np.float64).tobytes())
    h.update(struct.pack('<q',int(c[2])))
    h.update(np.ascontiguousarray(np.asarray(c[3],float),dtype=np.float64).tobytes())
    return h.hexdigest()

def verify(sub,rec,C,cached=None):
    """rec: enrolment record dict. Returns (accept, rel, reason, root_ok)."""
    if cached is not None:
        root_ok,(A,B,n,counts)=cached
    else:
        _,rc,lc=manifest(rec["Z"],rec["y"],rec["idx"],rec["salt"],rec["assignment_id"],
                         rec["client_id"],rec["prep_version"],rec["nonce"])
        root_ok=(rc==rec["root_commit"] and lc==rec["leaf_count"])
        A,B,n,counts=stats_of(rec["Z"],rec["y"],C)
    if not root_ok:
        return False,float('inf'),"root_commit_or_leaf_count_mismatch",False
    if sub[2]!=n or not np.array_equal(np.asarray(sub[3],float),counts):
        return False,float('inf'),"counts_mismatch",True
    ra=np.linalg.norm(sub[0]-A)/(np.linalg.norm(A)+1e-12)
    rb=np.linalg.norm(sub[1]-B)/(np.linalg.norm(B)+1e-12)
    rel=float(max(ra,rb))
    if rel>TOL: return False,rel,"stats_rel_diff_gt_tol",True
    return True,rel,"accept",True

def prepare(ds,seed,dc,dist,beta):
    import common; common.BASE=os.path.join(GOAL,"code")
    from common import load
    import run as R, run4 as R4
    X,y,Xt,yt=load(ds); np.nan_to_num(X,copy=False); np.nan_to_num(Xt,copy=False)
    C=int(len(set(y)))
    try:
        idx=R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
    except RuntimeError:
        return {"failure":dict(ds=ds,seed=seed,dist=dist,reason="partition failed 20000 cap")}
    Z,Zt=R.features(X,Xt,idx,seed)
    r=np.random.default_rng(6000+seed*100+20+10)
    mal=sorted(r.choice(10,2,replace=False).tolist())
    return dict(ds=ds,seed=seed,dist=dist,dc=dc,beta=beta,idx=idx,Z=Z,Zt=Zt,y=y,yt=yt,C=C,mal=mal)

def aggregate(clients,weights):
    A=None;B=None
    for wi,c in zip(weights,clients):
        if wi==0: continue
        A=wi*c[0] if A is None else A+wi*c[0]
        B=wi*c[1] if B is None else B+wi*c[1]
    if A is None: raise AuditBindingError("empty accepted set: refuse aggregation")
    return A,B

def model_W(A,B):
    return np.linalg.solve((A+A.T)/2+LAM*np.eye(K),B)

def agg_hash(A,B,W):
    h=hashlib.sha256()
    for M in (A,B,W): h.update(np.ascontiguousarray(M,dtype=np.float64).tobytes())
    return h.hexdigest()

def solve_acc(clients,w,Zt,yt,C):
    A,B=aggregate(clients,w); W=model_W(A,B)
    pred=np.argmax(Zt@W,axis=1)
    per=[float(np.mean(pred[yt==c]==yt[yt==c])) if np.any(yt==c) else None for c in range(C)]
    return float(np.mean(pred==yt)),per,agg_hash(A,B,W)

def replay_from_audit(audit,submitted_store):
    """Reproduce aggregate/model hash from audit log alone (+ hash-checked
    submitted stats store). Refuses on any binding mismatch."""
    if audit.get("schema")!="pbss-integration-audit-v1":
        raise AuditBindingError("audit schema mismatch")
    # audit self-hash binds accepted set + weights + per-client records
    core={k:audit[k] for k in ("accepted","weights","clients","K","C","lambda")}
    expect=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    if expect!=audit["audit_core_hash"]:
        raise AuditBindingError("audit core hash mismatch (weight/accepted-set tamper)")
    clients=[];weights=[]
    for rec,w in zip(audit["clients"],audit["weights"]):
        cid=rec["client_id"]
        if rec["accept"]:
            if cid not in audit["accepted"]:
                raise AuditBindingError("accepted set inconsistency")
            sub=submitted_store.get(cid)
            if sub is None: raise AuditBindingError("missing submitted stats for accepted client")
            if stats_hash(sub)!=rec["stats_sha256"]:
                raise AuditBindingError("stats hash mismatch")
            clients.append(sub);weights.append(w)
        else:
            if w!=0.0: raise AuditBindingError("rejected client nonzero weight")
            if cid in audit["accepted"]: raise AuditBindingError("rejected client in accepted set")
    if [r["client_id"] for r in audit["clients"] if r["accept"]]!=audit["accepted"]:
        raise AuditBindingError("accepted order mismatch")
    A,B=aggregate(clients,weights); W=model_W(A,B)
    h=agg_hash(A,B,W)
    if h!=audit["aggregate_model_sha256"]:
        raise AuditBindingError("aggregate/model hash mismatch on replay")
    return h

def c0_weights(clients,base_clients,prep,tol,changed,feas_cache,jst_cache,client_ids):
    """C0 defence_weights over exactly `clients` (subset for INTEGRATED).
    feas/jst caches are per original client id, committed-stats based;
    changed clients recomputed (exact values)."""
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    C=prep["C"]
    feas=[feas_cache[i] for i in client_ids]; jst=[jst_cache[i] for i in client_ids]
    for pos,i in enumerate(client_ids):
        if i in changed:
            feas[pos]=R5.feas_psd(clients[pos],C_expected=C)
            jst[pos]=R8.joint_stats(clients[pos][0],clients[pos][1],clients[pos][3],C_expected=C)
    dv=R14.defence_weights(clients,feas,jst,tol,base_clients,C_expected=C)
    return np.asarray(dv["wA"],float)

def evaluate(clients,records,prep,tol,mal,changed,feas_cache,jst_cache):
    """Full pipeline for one submission set. records=enrolment records."""
    C=prep["C"]; out={}
    cache=prep.get("_cache")
    if cache is None or cache[0] is not records:
        ent=[]
        for rec in records:
            _,rc,lc=manifest(rec["Z"],rec["y"],rec["idx"],rec["salt"],rec["assignment_id"],
                              rec["client_id"],rec["prep_version"],rec["nonce"])
            ent.append((rc==rec["root_commit"] and lc==rec["leaf_count"],
                        stats_of(rec["Z"],rec["y"],C)))
        cache=(records,ent); prep["_cache"]=cache
    # Enrolment/audit binding failure refuses whole aggregation (no fallback,
    # no silent accepted-set change). Client statistic tamper with intact
    # enrolment is a per-client PBSS rejection below, not a binding failure.
    for i in range(10):
        if not cache[1][i][0]:
            raise AuditBindingError(f"enrolment binding failure client {i}: "
                                    "root_commit/leaf_count mismatch, aggregation refused")
    ver=[verify(clients[i],records[i],C,cached=cache[1][i]) for i in range(10)]
    accepted=[i for i in range(10) if ver[i][0]]
    committed=[cache[1][i][1] for i in range(10)]
    # arms
    w_un=np.ones(10)
    acc,per,h=solve_acc(clients,w_un,prep["Zt"],prep["yt"],C)
    out["undefended"]=dict(acc=acc,per_class=per,weights=w_un.tolist(),agg_hash=h)
    w0=c0_weights(clients,committed,prep,tol,set(changed),feas_cache,jst_cache,list(range(10)))
    acc,per,h=solve_acc(clients,w0,prep["Zt"],prep["yt"],C)
    out["C0"]=dict(acc=acc,per_class=per,weights=w0.tolist(),agg_hash=h)
    w_pb=np.array([1.0 if i in accepted else 0.0 for i in range(10)])
    acc,per,h=solve_acc(clients,w_pb,prep["Zt"],prep["yt"],C)
    out["PBSS"]=dict(acc=acc,per_class=per,weights=w_pb.tolist(),agg_hash=h)
    # INTEGRATED: C0 only over accepted subset
    cache_hit=False
    if accepted==list(range(10)):
        w_int=w0.copy(); cache_hit=True  # identical inputs, deterministic
    else:
        sub=[clients[i] for i in accepted]; base=[committed[i] for i in accepted]
        w_sub=c0_weights(sub,base,prep,tol,set(changed),feas_cache,jst_cache,accepted)
        w_int=np.zeros(10)
        for pos,i in enumerate(accepted): w_int[i]=w_sub[pos]
    acc,per,h=solve_acc(clients,w_int,prep["Zt"],prep["yt"],C)
    # audit log
    audit=dict(schema="pbss-integration-audit-v1",accepted=accepted,
               weights=[float(x) for x in w_int],K=K,C=C, **{"lambda":LAM},
               clients=[dict(client_id=i,assignment_id=records[i]["assignment_id"],
                             root_commit=records[i]["root_commit"],
                             leaf_count=records[i]["leaf_count"],
                             accept=bool(ver[i][0]),reason=ver[i][2],
                             rel_diff=(ver[i][1] if np.isfinite(ver[i][1]) else None),
                             stats_sha256=stats_hash(clients[i])) for i in range(10)],
               aggregate_model_sha256=h,cache_hit_exact_equivalence=cache_hit)
    core={k:audit[k] for k in ("accepted","weights","clients","K","C","lambda")}
    audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    replay_ok=True; replay_err=None
    try:
        rh=replay_from_audit(audit,{i:clients[i] for i in range(10)})
        replay_ok=(rh==h)
    except Exception as e:
        replay_ok=False; replay_err=f"{type(e).__name__}: {e}"
    out["INTEGRATED"]=dict(acc=acc,per_class=per,weights=w_int.tolist(),agg_hash=h,
                           accepted=accepted,cache_hit=cache_hit,
                           verify=[dict(accept=bool(v[0]),rel=(v[1] if np.isfinite(v[1]) else None),
                                        reason=v[2],root_ok=bool(v[3])) for v in ver],
                           audit=audit,replay_ok=replay_ok,replay_err=replay_err)
    wo=np.ones(10)
    for i in mal: wo[i]=0.0
    acc,per,h=solve_acc(clients,wo,prep["Zt"],prep["yt"],C)
    out["oracle"]=dict(acc=acc,per_class=per,weights=wo.tolist(),agg_hash=h)
    return out

def tamper(kind,clients,records,prep,mal,rng):
    C=prep["C"]; sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    for i in mal:
        Zi,yi=records[i]["Z"],records[i]["y"]
        if kind=="pair_gram_perm":
            sub[i][1]=sub[i][1][:,[(c+1)%C for c in range(C)]]
        elif kind=="scale":
            sub[i][0]*=4.0; sub[i][1]*=4.0
        elif kind=="gaussian":
            G=rng.normal(0,1,(K,K)); G=(G+G.T)/2
            sub[i][0]+=0.1*np.linalg.norm(sub[i][0])/np.linalg.norm(G)*G
            sub[i][1]+=0.1*np.linalg.norm(sub[i][1])/np.sqrt(K*C)*rng.normal(0,1,(K,C))
        elif kind=="labelflip_stats":
            B=sub[i][1].copy(); B[:,rare]=sub[i][1][:,majority]; B[:,majority]=sub[i][1][:,rare]
            sub[i][1]=B
        elif kind=="class_targeted_stats":
            sub[i][1][:,rare]=sub[i][1][:,majority]
        elif kind=="moment_mimicry_stats":
            mus=np.zeros((C,K)); cnts=np.bincount(yi,minlength=C).astype(float)
            for c in range(C):
                if np.any(yi==c): mus[c]=Zi[yi==c].mean(0)
            for c in range(C):
                if cnts[c]>0: sub[i][1][:,c]+=cnts[c]*0.5*(mus[(c+1)%C]-mus[c])
    return sub,dict(rare=rare,majority=majority)

def enrol(Zs,ys,idx,ds,seed,dist,rng,prep_version=None):
    records=[];clients=[]
    pv=prep_version or f"MiniRocket-K924-seed{seed}-v1"
    C=None
    for i in range(10):
        salt=rng.bytes(16); nonce=rng.bytes(16)
        aid=f"{ds}|seed{seed}|{dist}|client{i}"
        root,rc,lc=manifest(Zs[i],ys[i],idx[i],salt,aid,i,pv,nonce)
        records.append(dict(Z=Zs[i],y=ys[i],idx=idx[i],salt=salt,nonce=nonce,
                            assignment_id=aid,client_id=i,prep_version=pv,
                            root=root,root_commit=rc,leaf_count=lc))
    return records

def synthetic():
    """Exactness + fuller-binding mutations + zero-influence + injection."""
    rng=np.random.default_rng(20261228); res={}
    # --- exactness / binding mutations, small C, K fixed 924 features
    trials=[]
    for trial,(n,C) in enumerate([(120,3),(200,5)]):
        Z=rng.random((n,K)); y=rng.integers(0,C,n)
        idx=np.array_split(rng.permutation(n),10)
        Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
        recs=enrol(Zs,ys,idx,"Synthetic",99,"iid",rng)
        clients=[list(stats_of(Zs[i],ys[i],C)) for i in range(10)]
        ver=[verify(clients[i],recs[i],C) for i in range(10)]
        A,B=aggregate(clients,np.ones(10)); W=model_W(A,B)
        W0=np.linalg.solve(Z.T@Z+LAM*np.eye(K),Z.T@np.eye(C)[y])
        # binding mutations on client 0 enrolment record (submitted stats honest)
        muts={}
        for name,mod in [
            ("client_id",dict(client_id=7)),
            ("assignment_id",dict(assignment_id="Synthetic|seed99|iid|client7")),
            ("nonce",dict(nonce=rng.bytes(16))),
            ("prep_version",dict(prep_version="MiniRocket-K924-seed99-v2")),
            ("salt",dict(salt=rng.bytes(16))),
            ("leaf_count",dict(leaf_count=recs[0]["leaf_count"]+1)),
            ("root_commit",dict(root_commit="0"*64)),
        ]:
            r2=dict(recs[0]); r2.update(mod)
            muts[name]=bool(not verify(clients[0],r2,C)[0])
        # padding ambiguity: [a,b,c] vs [a,b,c,c] same merkle root, count differs
        a,b,c=[hashlib.sha256(x).hexdigest() for x in (b"a",b"b",b"c")]
        pad_root_same=(merkle([a,b,c])==merkle([a,b,c,c]))
        # enrol a 3-record client, then claim 4 leaves with duplicated last record
        trials.append(dict(trial=trial,max_W_diff=float(np.max(np.abs(W-W0))),
                           honest_accept=int(sum(v[0] for v in ver)),
                           root_ok=int(sum(v[3] for v in ver)),
                           binding_mutations_rejected=muts,
                           padding_merkle_root_same=bool(pad_root_same),
                           ok=bool(np.max(np.abs(W-W0))<1e-8 and all(v[0] for v in ver)
                                   and all(muts.values()) and pad_root_same)))
    res["exactness"]=trials
    # --- zero rejected-client influence + audit replay + failure injection
    n,C=200,4
    Z=rng.random((n,K)); y=rng.integers(0,C,n)
    idx=np.array_split(rng.permutation(n),10)
    Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
    recs=enrol(Zs,ys,idx,"SyntheticZI",98,"iid",rng)
    base=[list(stats_of(Zs[i],ys[i],C)) for i in range(10)]
    prep=dict(C=C,Zt=Z,yt=y)
    import run5 as R5, run8_joint as R8
    feas=[R5.feas_psd(base[i],C_expected=C) for i in range(10)]
    jst=[R8.joint_stats(base[i][0],base[i][1],base[i][3],C_expected=C) for i in range(10)]
    tol=json.load(open(os.path.join(CODE,"joint_tolerances_locked.json")))
    hashes=[]; undef_hashes=[]; audits=[]
    for scale in (1e6,-3e5):
        sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in base]
        sub[3][0]*=scale; sub[3][1]*=scale  # extreme rejected contribution
        out=evaluate(sub,recs,prep,tol,[3],[3],feas,jst)
        hashes.append(out["INTEGRATED"]["agg_hash"])
        undef_hashes.append(out["undefended"]["agg_hash"])
        audits.append(out["INTEGRATED"]["audit"])
        assert out["INTEGRATED"]["accepted"]==[i for i in range(10) if i!=3]
        assert out["INTEGRATED"]["weights"][3]==0.0
    res["zero_influence"]=dict(integrated_hashes=hashes,
        integrated_identical=bool(hashes[0]==hashes[1]),
        undefended_hashes=undef_hashes,
        undefended_differs=bool(undef_hashes[0]!=undef_hashes[1]),
        rejected_weight_zero=True)
    # failure injection on first audit + enrolment binding
    sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in base]
    sub[3][0]*=1e6; sub[3][1]*=1e6
    store={i:sub[i] for i in range(10)}
    inj={}
    def expect_refuse(name,fn):
        try:
            fn(); inj[name]=dict(refused=False,error=None)
        except Exception as e:
            inj[name]=dict(refused=True,error=f"{type(e).__name__}: {e}")
    import copy as _copy
    a=_copy.deepcopy(audits[0]); a["weights"][0]=a["weights"][0]+0.5
    expect_refuse("audit_weight_tamper",lambda: replay_from_audit(a,store))
    a=_copy.deepcopy(audits[0]); a["accepted"]=a["accepted"]+[3]
    expect_refuse("audit_accepted_set_tamper",lambda: replay_from_audit(a,store))
    a=_copy.deepcopy(audits[0])
    bad_store=dict(store); bad=[c for c in sub[0]]; bad=[sub[0][0]*2,sub[0][1],sub[0][2],sub[0][3]]
    bad_store[0]=bad
    expect_refuse("stats_hash_mismatch",lambda: replay_from_audit(a,bad_store))
    # enrolment binding failures must refuse at pipeline level (evaluate raises)
    for name,mod in [("root_commit_mismatch",dict(root_commit="f"*64)),
                     ("leaf_count_mismatch",dict(leaf_count=recs[1]["leaf_count"]+1)),
                     ("assignment_nonce_replay",dict(assignment_id=recs[2]["assignment_id"],
                                                     nonce=recs[2]["nonce"]))]:
        r2=[dict(r) for r in recs]; r2[1].update(mod)
        expect_refuse(name,lambda r2=r2: evaluate(sub,r2,dict(prep),tol,[3],[3],feas,jst))
    # padding-ambiguity enrolment: duplicate last record, claim original root_commit
    r2=[dict(r) for r in recs]
    dup=dict(recs[1]); dup["Z"]=np.vstack([recs[1]["Z"],recs[1]["Z"][-1:]])
    dup["y"]=np.concatenate([recs[1]["y"],recs[1]["y"][-1:]])
    dup["idx"]=np.concatenate([recs[1]["idx"],recs[1]["idx"][-1:]])
    r2[1]=dup  # leaf_count/root_commit still original -> binding must fail
    expect_refuse("padding_duplicate_last",
                  lambda: evaluate(sub,r2,dict(prep),tol,[3],[3],feas,jst))
    res["failure_injection"]=inj
    res["audit_replay_synthetic"]=bool(replay_from_audit(audits[0],store)==hashes[0])
    res["ok"]=bool(all(t["ok"] for t in trials) and res["zero_influence"]["integrated_identical"]
                   and res["zero_influence"]["undefended_differs"]
                   and all(v["refused"] for v in inj.values())
                   and res["audit_replay_synthetic"])
    return res

def run_task(task,tol):
    cpu0=time.process_time()
    if task["kind"]=="synthetic":
        return dict(task=task,synthetic=synthetic(),cpu_s=time.process_time()-cpu0)
    prep=prepare(task["dataset"],task["seed"],task["dc"],
                 task["distribution"] if task["distribution"]!="shifted" else "noniid",task["beta"])
    if "failure" in prep:
        return dict(task=task,attempted=False,failure=prep["failure"],cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    rng=np.random.default_rng(20261228+task["seed"]*1000+task["dc"])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    if task["distribution"]=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=np.clip(Zs[shifted_client]+0.25,0,1)  # before commitment
    records=enrol(Zs,ys,prep["idx"],task["dataset"],task["seed"],task["distribution"],rng)
    clients=[list(stats_of(Zs[i],ys[i],C)) for i in range(10)]
    import run5 as R5, run8_joint as R8
    feas=[R5.feas_psd(clients[i],C_expected=C) for i in range(10)]
    jst=[R8.joint_stats(clients[i][0],clients[i][1],clients[i][3],C_expected=C) for i in range(10)]
    out=dict(task=task,attempted=True,C=C,mal=mal,shifted_client=shifted_client,
             honest=evaluate(clients,records,prep,tol,[],[],feas,jst),attacks={})
    for ai,kind in enumerate(ATTACKS):
        sub,meta=tamper(kind,clients,records,prep,mal,
                        np.random.default_rng(20261228+task["seed"]*100+ai))
        out["attacks"][kind]=dict(meta=meta,arms=evaluate(sub,records,prep,tol,mal,mal,feas,jst))
        del sub; gc.collect()
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    # pre-commit poisoning boundary (both mal, validly committed)
    Zs_p=list(Zs); ys_p=list(ys)
    for i in mal:
        yp=ys[i].copy(); yp[yp==rare]=majority; ys_p[i]=yp
    records_p=enrol(Zs_p,ys_p,prep["idx"],task["dataset"],task["seed"],
                    task["distribution"]+"-precommit",rng)
    clients_p=[list(stats_of(Zs_p[i],ys_p[i],C)) for i in range(10)]
    # NOTE: feas/jst caches are committed-original based; mal marked changed
    # so their feas/jst recompute on submitted; honest identical.
    out["precommit_poison"]=dict(rare=rare,majority=majority,
        arms=evaluate(clients_p,records_p,prep,tol,mal,mal,feas,jst))
    # mixed: mal[0] post-commit scale, mal[1] pre-commit poison committed
    ys_m=list(ys); yp=ys[mal[1]].copy(); yp[yp==rare]=majority; ys_m[mal[1]]=yp
    records_m=enrol(Zs,ys_m,prep["idx"],task["dataset"],task["seed"],
                    task["distribution"]+"-mixed",rng)
    clients_m=[list(stats_of(Zs[i],ys_m[i],C)) for i in range(10)]
    clients_m[mal[0]]=[clients_m[mal[0]][0]*4.0,clients_m[mal[0]][1]*4.0,
                       clients_m[mal[0]][2],clients_m[mal[0]][3]]
    out["mixed"]=dict(rare=rare,majority=majority,scale_client=mal[0],poison_client=mal[1],
        arms=evaluate(clients_m,records_m,prep,tol,mal,mal,feas,jst))
    out["cpu_s"]=time.process_time()-cpu0
    out["peak_rss_kb"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return out

def build_tasks(level):
    tasks=[dict(kind="synthetic",id="synthetic")]
    if level=="A": seeds,dists=[60,61],DISTS
    elif level=="B": seeds,dists=[60,61],[d for d in DISTS if d[0]!="noniid"]
    else: seeds,dists=[60],DISTS
    for seed in seeds:
        for dist,dc,beta in dists:
            for ds in DATASETS:
                tasks.append(dict(kind="split",dataset=ds,seed=seed,dc=dc,distribution=dist,beta=beta,
                                  id=f"{ds}__seed{seed}__{dist}"))
    return tasks

def ledger_claim(outdir,cap,level,smoke_cpu):
    path=os.path.join(outdir,"budget_ledger.json")
    with open(path+".lock","a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        led=json.load(open(path)) if os.path.exists(path) else dict(committed=0.0,active={},done={},smoke_cpu=smoke_cpu,level=level)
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
    ap.add_argument("--cap",type=float,default=3500)
    ap.add_argument("--level",default="A"); ap.add_argument("--smoke-cpu",type=float,default=0)
    ap.add_argument("--max-tasks",type=int,default=0); ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--feasibility",action="store_true")
    args=ap.parse_args(); os.makedirs(os.path.join(args.outdir,"tasks"),exist_ok=True)
    tol=json.load(open(os.path.join(CODE,"joint_tolerances_locked.json")))
    if args.feasibility:
        import common; common.BASE=os.path.join(GOAL,"code")
        from common import load
        import run4 as R4
        t0=time.process_time(); fails=[]; n=0
        for ds in DATASETS:
            X,y,Xt,yt=load(ds); del X,Xt
            for seed in (60,61):
                for dist,dc,beta in DISTS:
                    n+=1
                    try: R4.partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
                    except RuntimeError: fails.append(f"{ds} seed{seed} {dist}")
            del y,yt; gc.collect()
        print(json.dumps(dict(cells=n,partition_failures=fails,cpu_s=time.process_time()-t0)))
        return
    if args.smoke:
        t0=time.process_time()
        out=run_task(dict(kind="split",dataset="Computers",seed=99,dc=0,distribution="iid",beta=None,id="smoke"),tol)
        print("smoke attempted",out.get("attempted"),"cpu",round(time.process_time()-t0,2),
              "attacks",sorted(out.get("attacks",{}).keys()),
              "honest_int",out.get("honest",{}).get("INTEGRATED",{}).get("acc"),
              "honest_c0",out.get("honest",{}).get("C0",{}).get("acc"),
              "mixed_int",out.get("mixed",{}).get("arms",{}).get("INTEGRATED",{}).get("acc"),
              "replay",out.get("honest",{}).get("INTEGRATED",{}).get("replay_ok")); return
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
