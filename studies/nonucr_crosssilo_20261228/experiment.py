#!/usr/bin/env python3
"""Fed2RC non-UCR cross-silo-style study, cap 6000 CPU-s, preregistered 2026-12-28.
Reuse (imported unchanged): integration.py merkle/leaf_hash/manifest/stats_of/
stats_hash/verify/enrol/aggregate/agg_hash; pbss_sac experiment.py canon/
sign_manifest/manifest_fields/sig_ok/sac_verify (HMAC SAC).
NOT reused (K=924/[0,1] assumptions): model_W/solve_acc/replay/tamper/prepare/
synthetic/evaluate2/replay_sac/c0_weights2 -- d-aware equivalents here.
C0* adapter: original feas_psd/joint_stats/defence_weights with K_expected=d,
exactly four [0,1]-domain reason codes removed (see PREREGISTRATION.md).
LOCAL only, nice-10, 1 thread."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, copy, fcntl, gc, hashlib, json, resource, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
P2=os.path.dirname(HERE); GOAL=os.path.dirname(P2)
CODE=os.path.join(GOAL,"code")
sys.path.insert(0,os.path.join(P2,"pbss_integration_20261228"))
sys.path.insert(0,os.path.join(P2,"pbss_sac_integration_20261228"))
sys.path.insert(0,CODE); sys.path.insert(0,P2)
import integration as INT
import experiment as EXP  # pbss_sac_integration_20261228/experiment.py
LAM=1.0; TOL=1e-8; BOUND=30.0; CAP=6000.0
AuditBindingError=INT.AuditBindingError
# (name, source, openml_id or None, domain)
DATASETS=[("iris","sklearn-bundled",None,"botany"),
          ("wine","sklearn-bundled",None,"chemistry"),
          ("breast_cancer","sklearn-bundled",None,"biomedical"),
          ("digits","sklearn-bundled",None,"handwriting-image"),
          ("sonar","openml",40,"radar-signal"),
          ("ionosphere","openml",59,"atmospheric-radar"),
          ("spambase","openml",44,"email-text"),
          ("vehicle","openml",54,"vehicle-silhouette-image"),
          ("segment","openml",36,"image-segmentation"),
          ("pendigits","openml",32,"handwriting"),
          ("letter","openml",6,"ocr-letter-image"),
          ("satimage","openml",182,"remote-sensing")]
DS_INDEX={d[0]:i for i,d in enumerate(DATASETS)}
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),
       ("quantity_label",3,0.5),("shifted",4,0.5)]
ATTACKS=INT.ATTACKS
DOMAIN_CODES={"diag_bound","B_bound","B_consistency","joint_Bcount"}
PREP_VERSION="raw-standardized-v1"

# ---------------- d-aware model / solve / replay ----------------
def model_W_d(A,B):
    d=A.shape[0]
    return np.linalg.solve((A+A.T)/2+LAM*np.eye(d),B)

def solve_acc_d(clients,w,Zt,yt,C):
    if not np.any(np.asarray(w,float)>0):
        return None,None,None
    A,B=INT.aggregate(clients,w); W=model_W_d(A,B)
    pred=np.argmax(Zt@W,axis=1)
    per=[float(np.mean(pred[yt==c]==yt[yt==c])) if np.any(yt==c) else None for c in range(C)]
    return float(np.mean(pred==yt)),per,INT.agg_hash(A,B,W)

def replay_d(audit,submitted_store):
    if audit.get("schema")!="pbss-nonucr-audit-v1":
        raise AuditBindingError("audit schema mismatch")
    core={k:audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    if hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()!=audit["audit_core_hash"]:
        raise AuditBindingError("audit core hash mismatch (weight/accepted-set tamper)")
    if audit["aggregate_model_sha256"] is None:
        raise AuditBindingError("no aggregate produced (empty accepted/weight set)")
    clients=[];weights=[]
    for rec,w in zip(audit["clients"],audit["weights"]):
        cid=rec["client_id"]
        if rec["accept"]:
            if cid not in audit["accepted"]:
                raise AuditBindingError("accepted set inconsistency")
            sub=submitted_store.get(cid)
            if sub is None: raise AuditBindingError("missing submitted stats for accepted client")
            if INT.stats_hash(sub)!=rec["stats_sha256"]:
                raise AuditBindingError("stats hash mismatch")
            clients.append(sub);weights.append(w)
        else:
            if w!=0.0: raise AuditBindingError("rejected client nonzero weight")
            if cid in audit["accepted"]: raise AuditBindingError("rejected client in accepted set")
    if [r["client_id"] for r in audit["clients"] if r["accept"]]!=audit["accepted"]:
        raise AuditBindingError("accepted order mismatch")
    A,B=INT.aggregate(clients,weights); W=model_W_d(A,B); h=INT.agg_hash(A,B,W)
    if h!=audit["aggregate_model_sha256"]:
        raise AuditBindingError("aggregate/model hash mismatch on replay")
    return h

def replay_sac_d(audit,effective_store):
    if audit.get("schema")!="pbss-sac-nonucr-audit-v1":
        raise AuditBindingError("sac audit schema mismatch")
    core={k:audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    if hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()!=audit["audit_core_hash"]:
        raise AuditBindingError("sac audit core hash mismatch (weight/set tamper)")
    if audit["aggregate_model_sha256"] is None:
        raise AuditBindingError("no aggregate produced (empty weight set)")
    clients=[];weights=[]
    for rec,w in zip(audit["clients"],audit["weights"]):
        cid=rec["client_id"]; eff=effective_store.get(cid)
        if eff is None: raise AuditBindingError("missing effective stats")
        if INT.stats_hash(eff)!=rec["effective_stats_sha256"]:
            raise AuditBindingError("effective stats hash mismatch")
        if rec["salvage"] and rec["effective_stats_sha256"]!=rec["registered_stats_sha256"]:
            raise AuditBindingError("salvaged stats != registered stats")
        clients.append(eff);weights.append(w)
    A,B=INT.aggregate(clients,weights); W=model_W_d(A,B); h=INT.agg_hash(A,B,W)
    if h!=audit["aggregate_model_sha256"]:
        raise AuditBindingError("sac aggregate/model hash mismatch on replay")
    return h

# ---------------- C0* adapter ----------------
def c0star_weights(clients,hashes,base,base_hashes,ids,prep,tol,caches):
    key=(tuple(hashes),tuple(base_hashes),tuple(ids))
    if key in caches["w"]:
        caches["hits"]+=1; return caches["w"][key].copy()
    import run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    import validate as VAL
    C=prep["C"]; d=prep["d"]; feas=[];jst=[]
    for c,h,b,bh in zip(clients,hashes,base,base_hashes):
        if h not in caches["feas"]:
            orig=R5.feas_psd(c,K_expected=d,C_expected=C)
            filtered=[r for r in orig[0] if r not in DOMAIN_CODES]
            caches["feas"][h]=VAL.bind_client_result((filtered,orig[1]),c,d,C)
            caches["diag"][h]=dict(orig_reasons=list(orig[0]),
                                   psd_flag=bool(orig[1] and orig[1].get("flag")))
        feas.append(caches["feas"][h])
        jk=(h,bh)
        if jk not in caches["jst"]:
            orig=R8.joint_stats(c[0],c[1],b[3],K_expected=d,C_expected=C)
            caches["diag"].setdefault(h,{})["orig_bound_flag"]=bool(orig.get("bound_flag"))
            caches["diag"][h]["orig_joint_flags"]=R8.flags(orig,tol)
            adapted=dict(orig); adapted["bound_flag"]=False
            caches["jst"][jk]=VAL.bind_arrays_result(adapted,c[0],c[1],b[3],d,C)
        jst.append(caches["jst"][jk])
    dv=R14.defence_weights(clients,feas,jst,tol,base,K_expected=d,C_expected=C)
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

def evaluate_nonucr(clients,records,prep,tol,mal,sac,caches,timing):
    C=prep["C"]; d=prep["d"]; out={}
    for i in range(10):
        reg=sac["registered_manifests"][i]
        if reg is None: raise AuditBindingError(f"registered manifest missing client {i}: refuse")
        if not EXP.sig_ok(sac["source_key"],reg):
            raise AuditBindingError(f"registered manifest HMAC invalid client {i}: refuse")
        if reg["assignment_id"]!=records[i]["assignment_id"]:
            raise AuditBindingError(f"registered assignment mismatch client {i}: refuse")
    committed,comm_hashes,root_oks=committed_of(records,prep,caches)
    for i in range(10):
        if not root_oks[i]:
            raise AuditBindingError(f"enrolment binding failure client {i}: refuse")
    t0=time.process_time()
    ver=[INT.verify(clients[i],records[i],C,cached=(True,committed[i])) for i in range(10)]
    seen=set()
    sac_ver=[EXP.sac_verify(clients[i],sac["presented_manifests"][i],
                        sac["registered_manifests"][i],sac["registered_stats"][i],
                        sac["source_key"],seen) for i in range(10)]
    timing["verify_s"]+=time.process_time()-t0
    t0=time.process_time()
    accepted=[i for i in range(10) if ver[i][0]]
    sub_hashes=[INT.stats_hash(c) for c in clients]
    def arm(name,stats,w):
        acc,per,h=solve_acc_d(stats,w,prep["Zt"],prep["yt"],C)
        out[name]=dict(acc=acc,per_class=per,weights=[float(x) for x in w],
                       agg_hash=h,empty=bool(h is None))
        return h
    arm("undefended",clients,np.ones(10))
    w0=c0star_weights(clients,sub_hashes,committed,comm_hashes,list(range(10)),prep,tol,caches)
    arm("C0star",clients,w0)
    arm("PBSS",clients,np.array([1.0 if i in accepted else 0.0 for i in range(10)]))
    if accepted==list(range(10)):
        w_int=w0.copy()
    elif accepted:
        w_sub=c0star_weights([clients[i] for i in accepted],[sub_hashes[i] for i in accepted],
                          [committed[i] for i in accepted],[comm_hashes[i] for i in accepted],
                          accepted,prep,tol,caches)
        w_int=np.zeros(10)
        for pos,i in enumerate(accepted): w_int[i]=w_sub[pos]
    else:
        w_int=np.zeros(10)
    h_int=arm("INTEGRATED",clients,w_int)
    effective=[clients[i] if sac_ver[i]["accept"] else sac["registered_stats"][i]
               for i in range(10)]
    eff_hashes=[sub_hashes[i] if sac_ver[i]["accept"] else sac["registered_hashes"][i]
                for i in range(10)]
    w_sac=c0star_weights(effective,eff_hashes,sac["registered_stats"],
                      sac["registered_hashes"],list(range(10)),prep,tol,caches)
    h_sac=arm("INTEGRATED_SAC",effective,w_sac)
    wo=np.ones(10)
    for i in mal: wo[i]=0.0
    arm("oracle",clients,wo)
    timing["aggregate_s"]+=time.process_time()-t0
    audit=dict(schema="pbss-nonucr-audit-v1",accepted=accepted,
               weights=[float(x) for x in w_int],d=d,C=C,**{"lambda":LAM},
               clients=[dict(client_id=i,assignment_id=records[i]["assignment_id"],
                             root_commit=records[i]["root_commit"],
                             leaf_count=records[i]["leaf_count"],
                             accept=bool(ver[i][0]),reason=ver[i][2],
                             rel_diff=(ver[i][1] if np.isfinite(ver[i][1]) else None),
                             stats_sha256=sub_hashes[i]) for i in range(10)],
               aggregate_model_sha256=h_int)
    core={k:audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    sac_audit=dict(schema="pbss-sac-nonucr-audit-v1",accepted=list(range(10)),
               weights=[float(x) for x in w_sac],d=d,C=C,**{"lambda":LAM},
               clients=[dict(client_id=i,assignment_id=sac["registered_manifests"][i]["assignment_id"],
                             registered_root_commit=sac["registered_manifests"][i]["root_commit"],
                             sac_accept=bool(sac_ver[i]["accept"]),salvage=bool(sac_ver[i]["salvage"]),
                             reason=sac_ver[i]["reason"],rel_registered=sac_ver[i]["rel"],
                             counts_match=bool(sac_ver[i]["counts_match"]),
                             submitted_stats_sha256=sub_hashes[i],
                             effective_stats_sha256=eff_hashes[i],
                             registered_stats_sha256=sac["registered_hashes"][i],
                             manifest_sha256=hashlib.sha256(EXP.canon(sac["presented_manifests"][i])).hexdigest()
                             if isinstance(sac["presented_manifests"][i],dict) else None)
                        for i in range(10)],
               aggregate_model_sha256=h_sac)
    core={k:sac_audit[k] for k in ("accepted","weights","clients","d","C","lambda")}
    sac_audit["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    def replay_try(fn,audit_,store,h):
        if h is None: return False,"empty_aggregate"
        try: return bool(fn(audit_,store)==h),None
        except Exception as e: return False,f"{type(e).__name__}: {e}"
    replay_ok,replay_err=replay_try(replay_d,audit,{i:clients[i] for i in range(10)},h_int)
    replay_sac_ok,replay_sac_err=replay_try(replay_sac_d,sac_audit,{i:effective[i] for i in range(10)},h_sac)
    out["INTEGRATED"].update(accepted=accepted,
        verify=[dict(accept=bool(v[0]),rel=(v[1] if np.isfinite(v[1]) else None),
                     reason=v[2],root_ok=bool(v[3])) for v in ver],
        audit=audit,replay_ok=replay_ok,replay_err=replay_err)
    out["INTEGRATED_SAC"].update(sac_verify=sac_ver,audit=sac_audit,
                                 replay_ok=replay_sac_ok,replay_err=replay_sac_err)
    return out

def new_caches(): return dict(w={},feas={},jst={},diag={},hits=0,committed=None)

# ---------------- datasets / partition ----------------
_CACHE={}
def load_dataset(name):
    if name in _CACHE: return _CACHE[name]
    from sklearn.datasets import (load_iris,load_wine,load_breast_cancer,
                                  load_digits,fetch_openml)
    meta=dict((d[0],d) for d in DATASETS)[name]
    if meta[2] is None:
        b={"iris":load_iris,"wine":load_wine,
           "breast_cancer":load_breast_cancer,"digits":load_digits}[name]()
        X=np.asarray(b.data,float); y_raw=np.asarray(b.target)
    else:
        b=fetch_openml(data_id=meta[2],as_frame=False,parser="auto")
        X=np.asarray(b.data,float); y_raw=np.asarray(b.target)
    labels=sorted(set(y_raw.tolist()),key=lambda v:str(v))
    code={v:i for i,v in enumerate(labels)}
    y=np.array([code[v] for v in y_raw],int)
    out=(X,y,[str(v) for v in labels])
    _CACHE[name]=out; return out

def _alloc_counts(n_c,p,rng):
    raw=p*n_c; base=np.floor(raw).astype(int)
    rem=n_c-base.sum()
    if rem>0:
        order=np.argsort(-(raw-base))
        for i in order[:rem]: base[i]+=1
    return base

def partition_train(y_train,dist,beta,rng):
    C=int(y_train.max())+1; idx=[[] for _ in range(10)]
    q=None
    if dist=="quantity_label":
        q=rng.dirichlet(0.5*np.ones(10)); q=q/q.mean()
    for c in range(C):
        ii=np.where(y_train==c)[0]; rng.shuffle(ii); n_c=len(ii)
        if dist=="iid":
            counts=np.full(10,n_c//10); perm=rng.permutation(10)
            for i in perm[:n_c%10]: counts[i]+=1
        elif dist=="quantity_label":
            p=rng.dirichlet(0.5*10*q); counts=_alloc_counts(n_c,p,rng)
        else:
            p=rng.dirichlet(beta*np.ones(10)); counts=_alloc_counts(n_c,p,rng)
        pos=0
        for i in range(10):
            idx[i].extend(ii[pos:pos+counts[i]].tolist()); pos+=counts[i]
    min_size=max(5,int(np.floor(0.02*len(y_train))))
    moves=0
    for _ in range(100000):
        sizes=[len(x) for x in idx]
        if min(sizes)>=min_size: break
        small=int(np.argmin(sizes)); large=int(np.argmax(sizes))
        if sizes[large]<=min_size:
            raise RuntimeError("partition repair infeasible")
        j=int(rng.integers(0,sizes[large]))
        idx[small].append(idx[large].pop(j)); moves+=1
    else:
        raise RuntimeError("partition repair did not converge")
    return [np.array(sorted(x),int) for x in idx],moves,min_size

def prepare_nonucr(ds,seed,dc,dist,beta):
    X,y,labels=load_dataset(ds); ds_idx=DS_INDEX[ds]
    C=len(labels); d=X.shape[1]
    rng_split=np.random.default_rng(91000+seed*100+ds_idx)
    tr=[];te=[]
    for c in range(C):
        ii=np.where(y==c)[0]; rng_split.shuffle(ii)
        n_te=max(1,int(round(0.2*len(ii))))
        te.extend(ii[:n_te].tolist()); tr.extend(ii[n_te:].tolist())
    tr=np.array(sorted(tr)); te=np.array(sorted(te))
    mu=X[tr].mean(0); sd=X[tr].std(0)
    n_const=int(np.sum(sd<1e-12)); sd=np.where(sd<1e-12,1.0,sd)
    Ztr=(X[tr]-mu)/sd; Zt=(X[te]-mu)/sd
    ytr=y[tr]; yt=y[te]
    rng_part=np.random.default_rng(92000+seed*1000+dc*10+ds_idx)
    idx,moves,min_size=partition_train(ytr,dist,beta,rng_part)
    rng_mal=np.random.default_rng(20261228+seed*1000+dc*10+ds_idx)
    mal=sorted(rng_mal.choice(10,2,replace=False).tolist())
    return dict(ds=ds,seed=seed,dist=dist,dc=dc,C=C,d=d,idx=idx,
                Z=Ztr,Zt=Zt,y=ytr,yt=yt,mal=mal,labels=labels,
                n=int(len(y)),n_train=int(len(tr)),n_test=int(len(te)),
                n_const=n_const,repair_moves=moves,min_size=min_size)

# ---------------- tamper (d-aware adaptation of INT.tamper) ----------------
def tamper_d(kind,clients,records,prep,mal,rng):
    C=prep["C"]; d=prep["d"]
    sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    for i in mal:
        Zi,yi=records[i]["Z"],records[i]["y"]
        if kind=="pair_gram_perm":
            sub[i][1]=sub[i][1][:,[(c+1)%C for c in range(C)]]
        elif kind=="scale":
            sub[i][0]*=4.0; sub[i][1]*=4.0
        elif kind=="gaussian":
            G=rng.normal(0,1,(d,d)); G=(G+G.T)/2
            sub[i][0]+=0.1*np.linalg.norm(sub[i][0])/np.linalg.norm(G)*G
            sub[i][1]+=0.1*np.linalg.norm(sub[i][1])/np.sqrt(d*C)*rng.normal(0,1,(d,C))
        elif kind=="labelflip_stats":
            B=sub[i][1].copy(); B[:,rare]=sub[i][1][:,majority]; B[:,majority]=sub[i][1][:,rare]
            sub[i][1]=B
        elif kind=="class_targeted_stats":
            sub[i][1][:,rare]=sub[i][1][:,majority]
        elif kind=="moment_mimicry_stats":
            mus=np.zeros((C,d)); cnts=np.bincount(yi,minlength=C).astype(float)
            for c in range(C):
                if np.any(yi==c): mus[c]=Zi[yi==c].mean(0)
            for c in range(C):
                if cnts[c]>0: sub[i][1][:,c]+=cnts[c]*0.5*(mus[(c+1)%C]-mus[c])
    return sub,dict(rare=rare,majority=majority)

# ---------------- synthetic ----------------
def synthetic(tol):
    rng=np.random.default_rng(20261228+888); res={}
    n,d,C=2000,64,10
    Z=rng.normal(0,1,(n,d)); y=rng.integers(0,C,n)
    idx=np.array_split(rng.permutation(n),10)
    Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
    recs=INT.enrol(Zs,ys,idx,"SyntheticNonUCR",99,"iid",rng,prep_version=PREP_VERSION)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    ver=[INT.verify(clients[i],recs[i],C) for i in range(10)]
    A,B=INT.aggregate(clients,np.ones(10)); W=model_W_d(A,B)
    W0=np.linalg.solve(Z.T@Z+LAM*np.eye(d),Z.T@np.eye(C)[y])
    muts={}
    for name,mod in [("client_id",dict(client_id=7)),
                     ("assignment_id",dict(assignment_id="SyntheticNonUCR|seed99|iid|client7")),
                     ("nonce",dict(nonce=rng.bytes(16))),
                     ("prep_version",dict(prep_version="raw-standardized-v2")),
                     ("salt",dict(salt=rng.bytes(16))),
                     ("leaf_count",dict(leaf_count=recs[0]["leaf_count"]+1)),
                     ("root_commit",dict(root_commit="0"*64))]:
        r2=dict(recs[0]); r2.update(mod)
        muts[name]=bool(not INT.verify(clients[0],r2,C)[0])
    a,b,c=[hashlib.sha256(x).hexdigest() for x in (b"a",b"b",b"c")]
    pad_same=(INT.merkle([a,b,c])==INT.merkle([a,b,c,c]))
    res["exactness"]=dict(max_W_diff=float(np.max(np.abs(W-W0))),
        honest_accept=int(sum(v[0] for v in ver)),
        root_ok=int(sum(v[3] for v in ver)),
        binding_mutations_rejected=muts,padding_merkle_root_same=bool(pad_same),
        ok=bool(np.max(np.abs(W-W0))<1e-8 and all(v[0] for v in ver)
                and all(muts.values()) and pad_same))
    key=rng.bytes(32); atk_key=rng.bytes(32)
    reg_mans=[EXP.sign_manifest(key,EXP.manifest_fields(recs[i],"SyntheticNonUCR",99,"iid",clients[i][3]))
              for i in range(10)]
    reg_hashes=[INT.stats_hash(c) for c in clients]
    prep=dict(C=C,d=d,Zt=Z,yt=y); caches=new_caches()
    timing=dict(verify_s=0.0,aggregate_s=0.0)
    def sac_ctx(presented,registered=None):
        return dict(registered_stats=clients,registered_hashes=reg_hashes,
                    registered_manifests=registered or reg_mans,
                    presented_manifests=presented,source_key=key)
    honest=evaluate_nonucr(clients,recs,prep,tol,[3],sac_ctx(reg_mans),caches,timing)
    h0=honest["INTEGRATED_SAC"]["agg_hash"]
    hashes=[];sac_hashes=[];undef_hashes=[];salvages=[];audits=[]
    for scale in (1e6,-3e5):
        sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
        sub[3][0]*=scale; sub[3][1]*=scale
        pres=list(reg_mans); forged=dict(reg_mans[3]); forged["root_commit"]="a"*64
        pres[3]=forged
        out=evaluate_nonucr(sub,recs,prep,tol,[3],sac_ctx(pres),caches,timing)
        hashes.append(out["INTEGRATED"]["agg_hash"])
        sac_hashes.append(out["INTEGRATED_SAC"]["agg_hash"])
        undef_hashes.append(out["undefended"]["agg_hash"])
        salvages.append(bool(out["INTEGRATED_SAC"]["sac_verify"][3]["salvage"]))
        audits.append(out["INTEGRATED"]["audit"])
        assert out["INTEGRATED"]["accepted"]==[i for i in range(10) if i!=3]
        assert out["INTEGRATED"]["weights"][3]==0.0
    res["zero_influence"]=dict(integrated_hashes=hashes,
        integrated_identical=bool(hashes[0]==hashes[1] and hashes[0] is not None),
        sac_hashes=sac_hashes,sac_identical_to_honest=bool(all(h==h0 for h in sac_hashes)),
        undefended_hashes=undef_hashes,
        undefended_differs=bool(undef_hashes[0]!=undef_hashes[1]),
        rejected_weight_zero=True,salvages=salvages)
    pres=list(reg_mans)
    pres[3]=EXP.sign_manifest(atk_key,{k:v for k,v in reg_mans[3].items() if k!="sig"})
    out=evaluate_nonucr(clients,recs,prep,tol,[3],sac_ctx(pres),caches,timing)
    res["wrong_key_reason"]=out["INTEGRATED_SAC"]["sac_verify"][3]["reason"]
    seen=set()
    first=EXP.sac_verify(clients[3],reg_mans[3],reg_mans[3],clients[3],key,seen)
    second=EXP.sac_verify(clients[3],reg_mans[3],reg_mans[3],clients[3],key,seen)
    res["duplicate"]=dict(first_accept=bool(first["accept"]),
        second_accept=bool(second["accept"]),second_reason=second["reason"])
    # failure injection
    sub=[[c[0].copy(),c[1].copy(),c[2],c[3].copy()] for c in clients]
    sub[3][0]*=1e6; sub[3][1]*=1e6
    store={i:sub[i] for i in range(10)}; inj={}
    def expect_refuse(name,fn):
        try:
            fn(); inj[name]=dict(refused=False,error=None)
        except Exception as e:
            inj[name]=dict(refused=True,error=f"{type(e).__name__}: {e}")
    a=copy.deepcopy(audits[0]); a["weights"][0]+=0.5
    expect_refuse("audit_weight_tamper",lambda: replay_d(a,store))
    a=copy.deepcopy(audits[0]); a["accepted"]=a["accepted"]+[3]
    expect_refuse("audit_accepted_set_tamper",lambda: replay_d(a,store))
    a=copy.deepcopy(audits[0])
    bad_store=dict(store); bad_store[0]=[sub[0][0]*2,sub[0][1],sub[0][2],sub[0][3]]
    expect_refuse("stats_hash_mismatch",lambda: replay_d(a,bad_store))
    # rejected nonzero weight with recomputed core hash (unverified to solver)
    a=copy.deepcopy(audits[0]); a["weights"][3]=0.5
    core={k:a[k] for k in ("accepted","weights","clients","d","C","lambda")}
    a["audit_core_hash"]=hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
    expect_refuse("rejected_nonzero_weight_audit",lambda: replay_d(a,store))
    for name,mod in [("root_commit_mismatch",dict(root_commit="f"*64)),
                     ("leaf_count_mismatch",dict(leaf_count=recs[1]["leaf_count"]+1)),
                     ("assignment_nonce_replay",dict(assignment_id=recs[2]["assignment_id"],
                                                     nonce=recs[2]["nonce"]))]:
        r2=[dict(r) for r in recs]; r2[1].update(mod)
        expect_refuse(name,lambda r2=r2: evaluate_nonucr(sub,r2,prep,tol,[3],sac_ctx(reg_mans),new_caches(),dict(verify_s=0.0,aggregate_s=0.0)))
    r2=[dict(r) for r in recs]; dup=dict(recs[1])
    dup["Z"]=np.vstack([recs[1]["Z"],recs[1]["Z"][-1:]])
    dup["y"]=np.concatenate([recs[1]["y"],recs[1]["y"][-1:]])
    dup["idx"]=np.concatenate([recs[1]["idx"],recs[1]["idx"][-1:]])
    r2[1]=dup
    expect_refuse("padding_duplicate_last",
        lambda: evaluate_nonucr(sub,r2,prep,tol,[3],sac_ctx(reg_mans),new_caches(),dict(verify_s=0.0,aggregate_s=0.0)))
    tampered=list(reg_mans); t=dict(reg_mans[1]); t["root_commit"]="b"*64; tampered[1]=t
    expect_refuse("sac_registered_manifest_tamper",
        lambda: evaluate_nonucr(clients,recs,prep,tol,[3],sac_ctx(reg_mans,tampered),caches,timing))
    missing=list(reg_mans); missing[1]=None
    expect_refuse("sac_registered_manifest_missing",
        lambda: evaluate_nonucr(clients,recs,prep,tol,[3],sac_ctx(reg_mans,missing),caches,timing))
    a=copy.deepcopy(honest["INTEGRATED_SAC"]["audit"]); a["weights"][0]+=0.5
    expect_refuse("sac_audit_weight_tamper",
        lambda: replay_sac_d(a,{i:clients[i] for i in range(10)}))
    bad={i:clients[i] for i in range(10)}
    bad[0]=[clients[0][0]*2,clients[0][1],clients[0][2],clients[0][3]]
    expect_refuse("sac_effective_stats_hash_mismatch",
        lambda: replay_sac_d(honest["INTEGRATED_SAC"]["audit"],bad))
    res["failure_injection"]=inj
    res["audit_replay_synthetic"]=bool(replay_d(audits[0],store)==hashes[0])
    res["audit_replay_sac_synthetic"]=bool(honest["INTEGRATED_SAC"]["replay_ok"])
    res["honest_weights_c0star"]=honest["C0star"]["weights"]
    res["ok"]=bool(res["exactness"]["ok"] and res["zero_influence"]["integrated_identical"]
        and res["zero_influence"]["sac_identical_to_honest"]
        and res["zero_influence"]["undefended_differs"] and all(salvages)
        and res["wrong_key_reason"]=="manifest_sig_invalid"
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
    try:
        prep=prepare_nonucr(ds,seed,task["dc"],dist,task["beta"])
    except Exception as e:
        return dict(task=task,attempted=False,
                    failure=f"{type(e).__name__}: {e}",cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"])
    rng=np.random.default_rng(20261228+seed*1000+task["dc"]*31+DS_INDEX[ds])
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted_client=-1
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    if dist=="shifted":
        shares=[np.mean(ys[i]==rare) if i not in mal else -1 for i in range(10)]
        shifted_client=int(np.argmax(shares))
        Zs[shifted_client]=Zs[shifted_client]+0.5  # sd units, before commitment
    t0=time.process_time()
    records=INT.enrol(Zs,ys,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients=[list(INT.stats_of(Zs[i],ys[i],C)) for i in range(10)]
    source_key=rng.bytes(32); atk_key=rng.bytes(32)
    reg_mans=[EXP.sign_manifest(source_key,EXP.manifest_fields(records[i],ds,seed,dist,clients[i][3]))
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
    contexts["honest"]=evaluate_nonucr(clients,records,prep,tol,[],sac_ctx(reg_mans),caches,timing)
    # unmodified-C0 domain diagnostic on honest clients (original codes)
    honest_diag=[caches["diag"].get(h,{}) for h in reg_hashes]
    for ai,kind in enumerate(ATTACKS):
        sub,meta=tamper_d(kind,clients,records,prep,mal,
                          np.random.default_rng(20261228+seed*100+ai))
        contexts[kind]=evaluate_nonucr(sub,records,prep,tol,mal,sac_ctx(reg_mans),caches,timing)
        del sub; gc.collect()
    ys_p=list(ys)
    for i in mal:
        yp=ys[i].copy(); yp[yp==rare]=majority; ys_p[i]=yp
    records_p=INT.enrol(Zs,ys_p,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients_p=[list(INT.stats_of(Zs[i],ys_p[i],C)) for i in range(10)]
    forged_pres=list(reg_mans)
    for i in mal:
        f=dict(reg_mans[i]); f["root_commit"]=records_p[i]["root_commit"]
        f["class_counts"]=[int(c) for c in clients_p[i][3]]
        forged_pres[i]=f
    contexts["precommit_poison"]=evaluate_nonucr(clients_p,records_p,prep,tol,mal,
                                           sac_ctx(forged_pres),caches,timing)
    Zs_s=list(Zs); ys_s=list(ys)
    for i in mal:
        Zs_s[i]=Zs[i]+1.0
        ysub=ys[i].copy(); ysub[ys[i]==majority]=rare; ys_s[i]=ysub
    records_s=INT.enrol(Zs_s,ys_s,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients_s=[list(INT.stats_of(Zs_s[i],ys_s[i],C)) for i in range(10)]
    pres=list(reg_mans)
    for i in mal:
        fields=EXP.manifest_fields(records[i],ds,seed,dist,clients_s[i][3])
        fields["root_commit"]=records_s[i]["root_commit"]
        pres[i]=EXP.sign_manifest(atk_key,fields)
    contexts["sac_substitution"]=evaluate_nonucr(clients_s,records_s,prep,tol,mal,
                                           sac_ctx(pres),caches,timing)
    sub=[list(c) for c in clients]
    for i in mal:
        sub[i]=[2*clients[i][0]+clients_p[i][0],2*clients[i][1]+clients_p[i][1],
                3*clients[i][2],2*clients[i][3]+clients_p[i][3]]
    contexts["sac_count_inflate"]=evaluate_nonucr(sub,records,prep,tol,mal,
                                            sac_ctx(reg_mans),caches,timing)
    sub=[list(c) for c in clients]
    for i in mal:
        keep=ys[i]!=rare
        if keep.sum()==0:
            keep=np.ones(len(ys[i]),bool); keep[0]=False
        sub[i]=list(INT.stats_of(Zs[i][keep],ys[i][keep],C))
    contexts["sac_omission"]=evaluate_nonucr(sub,records,prep,tol,mal,
                                       sac_ctx(reg_mans),caches,timing)
    sub=[list(c) for c in clients]; pres=list(reg_mans); donors={}
    for i in mal:
        dd=(i+1)%10; donors[str(i)]=dd; sub[i]=list(clients[dd]); pres[i]=reg_mans[dd]
    contexts["sac_replay_other"]=evaluate_nonucr(sub,records,prep,tol,mal,
                                           sac_ctx(pres),caches,timing)
    ys_m=list(ys); yp=ys[mal[1]].copy(); yp[yp==rare]=majority; ys_m[mal[1]]=yp
    records_m=INT.enrol(Zs,ys_m,prep["idx"],ds,seed,dist,rng,prep_version=PREP_VERSION)
    clients_m=[list(INT.stats_of(Zs[i],ys_m[i],C)) for i in range(10)]
    clients_m[mal[0]]=[clients_m[mal[0]][0]*4.0,clients_m[mal[0]][1]*4.0,
                       clients_m[mal[0]][2],clients_m[mal[0]][3]]
    pres=list(reg_mans); f=dict(reg_mans[mal[1]])
    f["root_commit"]=records_m[mal[1]]["root_commit"]
    f["class_counts"]=[int(c) for c in clients_m[mal[1]][3]]; pres[mal[1]]=f
    contexts["mixed"]=evaluate_nonucr(clients_m,records_m,prep,tol,mal,
                                sac_ctx(pres),caches,timing)
    comp_mans=list(reg_mans)
    for i in mal:
        fields=EXP.manifest_fields(records[i],ds,seed,dist,clients_p[i][3])
        fields["root_commit"]=records_p[i]["root_commit"]
        comp_mans[i]=EXP.sign_manifest(source_key,fields)
    comp_hashes=[INT.stats_hash(c) for c in clients_p]
    reg_stats_comp=[clients_p[i] if i in mal else clients[i] for i in range(10)]
    reg_hashes_comp=[comp_hashes[i] if i in mal else reg_hashes[i] for i in range(10)]
    contexts["compromised_source"]=evaluate_nonucr(
        clients_p,records_p,prep,tol,mal,
        sac_ctx(comp_mans,reg_stats=reg_stats_comp,reg_hashes_=reg_hashes_comp,
                reg_mans_=comp_mans),caches,timing)
    seen=set(); dup={}
    for i in mal:
        first=EXP.sac_verify(clients[i],reg_mans[i],reg_mans[i],clients[i],source_key,seen)
        second=EXP.sac_verify(clients[i],reg_mans[i],reg_mans[i],clients[i],source_key,seen)
        dup[str(i)]=dict(first_accept=bool(first["accept"]),
                         second_accept=bool(second["accept"]),
                         second_reason=second["reason"])
    return dict(task=task,attempted=True,C=C,d=prep["d"],mal=mal,
                shifted_client=shifted_client,rare=rare,majority=majority,
                donors=donors,contexts=contexts,duplicate=dup,
                n=prep["n"],n_train=prep["n_train"],n_test=prep["n_test"],
                n_const=prep["n_const"],repair_moves=prep["repair_moves"],
                min_size=prep["min_size"],labels=prep["labels"],
                client_sizes=[int(len(x)) for x in prep["idx"]],
                client_class_counts=[[int(c) for c in clients[i][3]] for i in range(10)],
                train_class_counts=[int(c) for c in total],
                test_class_counts=[int(c) for c in np.bincount(prep["yt"],minlength=C)],
                honest_c0_diag=honest_diag,
                commit_s=commit_s,verify_s=timing["verify_s"],
                aggregate_s=timing["aggregate_s"],cache_hits=caches["hits"],
                cpu_s=time.process_time()-cpu0,
                peak_rss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def build_tasks(level):
    seeds={"A":[80,81,82,83,84],"B":[80,81,82,83],"C":[80,81,82]}[level]
    tasks=[dict(kind="synthetic",id="synthetic")]
    for seed in seeds:
        for dist,dc,beta in DISTS:
            for ds,_,_,_ in DATASETS:
                tasks.append(dict(kind="split",dataset=ds,seed=seed,dc=dc,
                                  distribution=dist,beta=beta,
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
    ap.add_argument("--cap",type=float,default=CAP)
    ap.add_argument("--level",default="A"); ap.add_argument("--smoke-cpu",type=float,default=0)
    ap.add_argument("--max-tasks",type=int,default=0); ap.add_argument("--smoke",action="store_true")
    args=ap.parse_args(); os.makedirs(os.path.join(args.outdir,"tasks"),exist_ok=True)
    tol=json.load(open(os.path.join(CODE,"joint_tolerances_locked.json")))
    if args.smoke:
        t0=time.process_time()
        syn=synthetic(tol)
        # leaf enrolment timing: 16,000x16 synthetic rows (letter-scale, non-panel)
        rng=np.random.default_rng(4242)
        Z=rng.normal(0,1,(16000,16)); y=rng.integers(0,26,16000)
        idx=np.array_split(rng.permutation(16000),10)
        Zs=[Z[idx[i]] for i in range(10)]; ys=[y[idx[i]] for i in range(10)]
        INT.enrol(Zs,ys,idx,"SmokeEnrol",1,"iid",rng,prep_version=PREP_VERSION)
        cpu=time.process_time()-t0
        print(json.dumps(dict(smoke_cpu=cpu,synthetic_ok=syn["ok"],
                              projected_level_A=300*cpu,
                              honest_c0star_weights=syn["honest_weights_c0star"])))
        return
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
