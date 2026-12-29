#!/usr/bin/env python3
"""Fed2RC trusted-source (SAC) pre-commit pilot, cap 1600 CPU-s, preregistered 2026-12-28.
Pure-Python Ed25519 (RFC 8032) for manifest signatures; PBSS verify reused."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import argparse, hashlib, json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
GOAL=os.path.dirname(os.path.dirname(HERE))
P2=os.path.join(GOAL,"studies")
CONF=os.path.join(P2,"pbss_confirmatory_20261228")
sys.path.insert(0,CONF)
import confirmatory as PB  # manifest, stats_of, verify, prepare, solve_w, K, LAM, TOL

# ---------------- Ed25519 (RFC 8032, pure python) ----------------
_q=2**255-19; _l=2**252+27742317777372353535851937790883648493
_d=(-121665*pow(121666,_q-2,_q))%_q; _I=pow(2,(_q-1)//4,_q)
def _H(m): return hashlib.sha512(m).digest()
def _expmod(b,e,m):
    r=1
    while e>0:
        if e&1: r=r*b%m
        b=b*b%m; e>>=1
    return r
def _inv(x): return pow(x,_q-2,_q)
_By=(4*_inv(5))%_q
def _xrecover(y):
    xx=(y*y-1)*_inv(_d*y*y+1)%_q; x=pow(xx,(_q+3)//8,_q)
    if (x*x-xx)%_q!=0: x=(x*_I)%_q
    if x%2!=0: x=_q-x
    return x
_Bx=_xrecover(_By); _B=[_Bx%_q,_By%_q]
def _to_ext(P):
    x,y=P; return (x%_q,y%_q,1,x*y%_q)
def _from_ext(P):
    X,Y,Z,T=P; zi=_inv(Z); return [X*zi%_q,Y*zi%_q]
def _add_ext(P,Q):
    # extended twisted Edwards, a=-1 (Hisil et al.)
    X1,Y1,Z1,T1=P; X2,Y2,Z2,T2=Q
    A=(Y1-X1)*(Y2-X2)%_q; B=(Y1+X1)*(Y2+X2)%_q; C=2*_d*T1*T2%_q; D=2*Z1*Z2%_q
    E=(B-A)%_q; F=(D-C)%_q; G=(D+C)%_q; H=(B+A)%_q
    return (E*F%_q,G*H%_q,F*G%_q,E*H%_q)
def _scalarmult(P,e):
    Pe=_to_ext(P); Q=(0,1,1,0)
    while e>0:
        if e&1: Q=_add_ext(Q,Pe)
        Pe=_add_ext(Pe,Pe); e>>=1
    return _from_ext(Q)
def _encodeint(y): return y.to_bytes(32,'little')
def _encodepoint(P):
    x,y=P; bits=[(y>>i)&1 for i in range(255)]+[x&1]
    return bytes(sum(bits[i*8+j]<<j for j in range(8)) for i in range(32))
def _bit(h,i): return (h[i//8]>>(i%8))&1
def _decodeint(s): return int.from_bytes(s,'little')
def _decodepoint(s):
    y=sum(2**i*_bit(s,i) for i in range(255)); x=_xrecover(y)
    if x&1!=_bit(s,255): x=_q-x
    return [x,y]
def _Hint(m): return int.from_bytes(_H(m),'little')
def ed_keypair(seed32):
    h=_H(seed32); a=2**254+sum(2**i*_bit(h,i) for i in range(3,254))
    return seed32,_encodepoint(_scalarmult(_B,a))
def ed_sign(seed32,pk,m):
    h=_H(seed32); a=2**254+sum(2**i*_bit(h,i) for i in range(3,254))
    r=_Hint(h[32:]+m)%_l; R=_scalarmult(_B,r)
    S=(r+_Hint(_encodepoint(R)+pk+m)*a)%_l
    return _encodepoint(R)+_encodeint(S)
def ed_verify(pk,m,sig):
    if len(sig)!=64 or len(pk)!=32: return False
    try:
        R=_decodepoint(sig[:32]); A=_decodepoint(pk); S=_decodeint(sig[32:])
    except Exception: return False
    if S>=_l: return False
    h=_Hint(sig[:32]+pk+m)%_l
    return _scalarmult(_B,S)==_from_ext(_add_ext(_to_ext(R),_to_ext(_scalarmult(A,h))))

def canon(obj): return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
_SIG_CACHE={}; _AUDIT_CACHE={}
def ed_verify_cached(pk,m,sig):
    k=(pk,m,sig)
    if k not in _SIG_CACHE: _SIG_CACHE[k]=ed_verify(pk,m,sig)
    return _SIG_CACHE[k]

# ---------------- SAC protocol ----------------
class Server:
    def __init__(self,rng):
        self.seed=rng.bytes(32); _,self.pk=ed_keypair(self.seed)
        self.pinned={}   # source_id -> cert
        self.seen=set()  # (nonce,root) replay registry
    def enrol(self,source_id,source_pk,dataset,schema):
        cert=dict(source_id=source_id,source_pk=source_pk.hex(),dataset_id=dataset,
                  schema_hash=schema,valid_rounds=[1,1],expiry=4102444800)
        cert["sig"]=ed_sign(self.seed,self.pk,canon({k:v for k,v in cert.items()})).hex()
        self.pinned[source_id]=cert; return cert
    def assign(self,dataset,client,nonce,schema):
        return dict(dataset_id=dataset,round_id=1,client_id=client,nonce=nonce.hex(),
                    schema_hash=schema,expiry=4102444800)
    def verify_submission(self,sub_stats,manifest,cert,assignment,audit):
        """audit=(Zi,yi,idx,salt,root) committed records for PBSS recompute.
        Returns (accept, reason)."""
        # (i) enrolment cert pinned + server countersignature
        pin=self.pinned.get(manifest.get("source_id"))
        if pin is None or pin!=cert: return False,"cert_not_pinned"
        body={k:v for k,v in cert.items() if k!="sig"}
        if not ed_verify_cached(self.pk,canon(body),bytes.fromhex(cert["sig"])):
            return False,"cert_sig_invalid"
        if cert["dataset_id"]!=assignment["dataset_id"] or cert["schema_hash"]!=assignment["schema_hash"]:
            return False,"cert_scope_mismatch"
        # (iii) binding exact
        for f in ("dataset_id","round_id","client_id","nonce","schema_hash","expiry"):
            if manifest.get(f)!=assignment[f]: return False,f"binding_mismatch:{f}"
        if (manifest["nonce"],manifest["root"]) in self.seen: return False,"replay_seen"
        # (ii) source signature under pinned key
        mbody={k:v for k,v in manifest.items() if k!="sig"}
        if not ed_verify_cached(bytes.fromhex(cert["source_pk"]),canon(mbody),
                         bytes.fromhex(manifest["sig"])):
            return False,"source_sig_invalid"
        # (iv) counts exact
        if sub_stats[2]!=manifest["n"] or list(np.asarray(sub_stats[3],float))!=[float(c) for c in manifest["class_counts"]]:
            return False,"count_mismatch"
        # (v) PBSS audit recompute vs committed records (exact cache)
        ck=(audit[4],manifest["n_classes"])
        if ck not in _AUDIT_CACHE:
            _AUDIT_CACHE[ck]=(PB.manifest(audit[0],audit[1],audit[2],audit[3])==audit[4],
                              PB.stats_of(audit[0],audit[1],manifest["n_classes"]))
        ok,rel,root_ok=PB.verify(sub_stats,*audit,manifest["n_classes"],cached=_AUDIT_CACHE[ck])
        if not root_ok or manifest["root"]!=audit[4]: return False,"root_mismatch"
        if not ok: return False,"pbss_recompute_mismatch"
        self.seen.add((manifest["nonce"],manifest["root"]))
        return True,"ok"

class Source:
    def __init__(self,rng,source_id):
        self.seed=rng.bytes(32); _,self.pk=ed_keypair(self.seed); self.id=source_id
    def sign_manifest(self,assignment,Zi,yi,idx,salt,C):
        root=PB.manifest(Zi,yi,idx,salt)
        m=dict(assignment); m.update(source_id=self.id,n=int(len(yi)),
            class_counts=[int(c) for c in np.bincount(yi,minlength=C)],
            n_classes=int(C),root=root)
        m["sig"]=ed_sign(self.seed,self.pk,canon(m)).hex()
        return m

DATASETS="Adiac AllGestureWiimoteX FiftyWords ShapesAll Wafer WordSynonyms".split()
DISTS=[("iid",0,None),("noniid",1,0.5),("severe",2,0.1),("shifted",3,0.5)]
SCHEMA=hashlib.sha256(b"fed2rc-sac-v1 K=924 float64").hexdigest()

def rel_diff(a,b):
    return float(max(np.linalg.norm(a[0]-b[0])/(np.linalg.norm(b[0])+1e-12),
                     np.linalg.norm(a[1]-b[1])/(np.linalg.norm(b[1])+1e-12)))

CODE=os.path.join(GOAL,"code"); sys.path.insert(0,CODE)
def partition(y,N,beta,rng,minn=5):
    C=len(set(y))
    for _ in range(20000):
        idx=[[] for _ in range(N)]
        for c in range(C):
            ii=np.where(y==c)[0]; rng.shuffle(ii)
            if beta is None: parts=np.array_split(ii,N)
            else:
                p=rng.dirichlet(beta*np.ones(N))
                cuts=(np.cumsum(p)*len(ii)).astype(int)[:-1]; parts=np.split(ii,cuts)
            for i,pt in enumerate(parts): idx[i].extend(pt.tolist())
        if min(len(i) for i in idx)>=minn: return [np.array(i) for i in idx]
    raise RuntimeError("partition")
def _conv_ppv(X,kernels,dilations,biases):
    # X (n,L); kernels (84,9); biases dict dilation->(84,) ; returns (n,84*len(dil))
    n,L=X.shape; outs=[]
    for d in dilations:
        span=8*d+1; pad=span//2
        Xp=np.pad(X,((0,0),(pad,pad)))
        # conv outputs chunked: (chunk, L, 84)
        res=np.empty((n,84))
        for s in range(0,n,128):
            shifted=np.stack([Xp[s:s+128,j*d:j*d+L] for j in range(9)],axis=2)
            acc=shifted@kernels.T
            res[s:s+128]=(acc>biases[d][None,None,:]).mean(axis=1)
        outs.append(res)
    return np.hstack(outs)
def features(X,Xt,seed):
    rng=np.random.default_rng(seed)
    kernels=np.full((84,9),-1.0)
    for k in range(84):
        kernels[k,rng.choice(9,3,replace=False)]=2.0
    L=X.shape[1]; dilations=[]; d=1
    while 8*d+1<=max(L,9) and len(dilations)<11:
        dilations.append(d); d*=2
    while len(dilations)<11: dilations.append(dilations[-1])
    # biases: quantiles of conv output on pooled train subset
    sub=X[:min(len(X),200)]; biases={}
    for d in dilations:
        span=8*d+1; pad=span//2; Xp=np.pad(sub,((0,0),(pad,pad)))
        shifted=np.stack([Xp[:,j*d:j*d+L] for j in range(9)],axis=2)
        acc=shifted@kernels.T
        biases[d]=np.quantile(acc.reshape(-1,84),0.5,axis=0)
    return _conv_ppv(X,kernels,dilations,biases),_conv_ppv(Xt,kernels,dilations,biases)
def prepare(ds,seed,dc,dist,beta):
    import common; common.BASE=os.path.join(GOAL,"code")
    X,y,Xt,yt=common.load(ds); np.nan_to_num(X,copy=False); np.nan_to_num(Xt,copy=False)
    C=int(len(set(y)))
    try: idx=partition(y,10,beta,np.random.default_rng(5000+seed*10+dc),5)
    except RuntimeError:
        return {"failure":dict(ds=ds,seed=seed,dist=dist,reason="partition failed")}
    Z,Zt=features(X,Xt,seed)
    r=np.random.default_rng(6000+seed*100+20+10)
    mal=sorted(r.choice(10,2,replace=False).tolist())
    return dict(ds=ds,seed=seed,dist=dist,dc=dc,beta=beta,idx=idx,Z=Z,Zt=Zt,y=y,yt=yt,C=C,mal=mal)

def run_split(ds,seed,dc,dist,beta):
    cpu0=time.process_time()
    prep=prepare(ds,seed,dc,"noniid" if dist=="shifted" else dist,beta)
    if "failure" in prep:
        return dict(dataset=ds,seed=seed,dist=dist,attempted=False,
                    failure=prep["failure"],cpu_s=time.process_time()-cpu0)
    C=prep["C"]; mal=list(prep["mal"]); rng=np.random.default_rng(20261228+seed*1000+dc*17+len(ds))
    Zs=[prep["Z"][prep["idx"][i]].copy() for i in range(10)]
    ys=[prep["y"][prep["idx"][i]].copy() for i in range(10)]
    shifted=-1
    if dist=="shifted":
        total=np.bincount(prep["y"],minlength=C); rare0=int(np.argmin(total))
        shares=[np.mean(ys[i]==rare0) if i not in mal else -1 for i in range(10)]
        shifted=int(np.argmax(shares)); Zs[shifted]=np.clip(Zs[shifted]+0.25,0,1)
    total=np.bincount(prep["y"],minlength=C)
    rare=int(np.argmin(np.where(total>=5,total,10**9))); majority=int(np.argmax(total))
    server=Server(rng); source=Source(rng,"collector-1")
    cert=server.enrol(source.id,source.pk,ds,SCHEMA)
    assignments=[]; manifests=[]; audits=[]; honest=[]
    for i in range(10):
        asg=server.assign(ds,i,rng.bytes(16),SCHEMA); assignments.append(asg)
        salt=rng.bytes(16)
        man=source.sign_manifest(asg,Zs[i],ys[i],prep["idx"][i],salt,C); manifests.append(man)
        audits.append((Zs[i],ys[i],prep["idx"][i],salt,man["root"]))
        honest.append(list(PB.stats_of(Zs[i],ys[i],C)))
    def sac_weights(subs,mans,certs,auds):
        srv=Server.__new__(Server); srv.seed=server.seed; srv.pk=server.pk
        srv.pinned=dict(server.pinned); srv.seen=set()
        res=[srv.verify_submission(subs[i],mans[i],certs[i],assignments[i],auds[i]) for i in range(10)]
        # v2 salvage: rejected submission -> auditor Stats(registered signed batch)
        eff=[subs[i] if res[i][0] else honest[i] for i in range(10)]
        return np.ones(10),res,eff
    def acc_of(subs,w): return PB.solve_w(subs,w,prep["Zt"],prep["yt"],C)[0]
    out=dict(dataset=ds,seed=seed,dist=dist,attempted=True,C=C,mal=mal,shifted=shifted,
             rare=rare,majority=majority,attacks={})
    w,res,eff=sac_weights(honest,manifests,[cert]*10,audits)
    out["honest"]=dict(acc=acc_of(honest,w),weights=w.tolist(),
                       reasons=[r[1] for r in res])
    # fallback screen diagnostic (TV of class dist vs pooled)
    pooled=np.bincount(prep["y"],minlength=C)/len(prep["y"])
    def screen(yi):
        p=np.bincount(yi,minlength=C)/max(len(yi),1)
        return float(0.5*np.abs(p-pooled).sum())
    out["screen_tv_honest"]=[screen(ys[i]) for i in range(10)]
    # poisoned labels (rare->majority) per malicious client
    yp={i:np.where(ys[i]==rare,majority,ys[i]) for i in mal}
    # (a) label flip forge: new root/stats, reuse genuine sig; audit = poisoned records
    subs=[list(c) for c in honest]; mans=list(manifests); auds=list(audits); mat={}
    for i in mal:
        salt=rng.bytes(16); root=PB.manifest(Zs[i],yp[i],prep["idx"][i],salt)
        m=dict(manifests[i]); m["root"]=root
        m["class_counts"]=[int(c) for c in np.bincount(yp[i],minlength=C)]  # sig now stale
        mans[i]=m; auds[i]=(Zs[i],yp[i],prep["idx"][i],salt,root)
        subs[i]=list(PB.stats_of(Zs[i],yp[i],C)); mat[i]=rel_diff(subs[i],honest[i])>PB.TOL
    w,res,eff=sac_weights(subs,mans,[cert]*10,auds)
    # PBSS-alone arm: poison self-committed, PBSS verify only (accepts)
    w_pb=np.array([1.0 if PB.verify(subs[i],*auds[i],C)[0] else 0.0 for i in range(10)])
    out["attacks"]["a_label_flip_forge"]=dict(
        material={str(i):bool(mat[i]) for i in mal},
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},
        sac_acc=acc_of(eff,w),pbss_alone_acc=acc_of(subs,w_pb),
        pbss_alone_accept={str(i):bool(w_pb[i]) for i in mal},
        screen_tv_poison={str(i):screen(yp[i]) for i in mal})
    # (e) compromised source signs poisoned manifest (boundary)
    mans_e=list(manifests)
    for i in mal:
        mans_e[i]=source.sign_manifest(assignments[i],Zs[i],yp[i],prep["idx"][i],auds[i][3],C)
    w,res,eff=sac_weights(subs,mans_e,[cert]*10,auds)
    out["attacks"]["e_compromised_source"]=dict(
        material={str(i):bool(mat[i]) for i in mal},
        sac_accept={str(i):bool(res[i][0]) for i in mal},sac_acc=acc_of(eff,w))
    # (b) record substitution + attacker key/cert
    atk=Source(rng,"collector-1")  # same id, wrong key
    subs=[list(c) for c in honest]; mans=list(manifests); auds=list(audits); certs=[cert]*10; mat={}
    for i in mal:
        Zp=np.clip(Zs[i]+0.5,0,1); ysub=np.where(ys[i]==majority,rare,ys[i])
        salt=rng.bytes(16)
        mans[i]=atk.sign_manifest(assignments[i],Zp,ysub,prep["idx"][i],salt,C)
        auds[i]=(Zp,ysub,prep["idx"][i],salt,mans[i]["root"])
        subs[i]=list(PB.stats_of(Zp,ysub,C)); mat[i]=rel_diff(subs[i],honest[i])>PB.TOL
        fake=dict(cert); fake["source_pk"]=atk.pk.hex()
        fake["sig"]=ed_sign(atk.seed,atk.pk,canon({k:v for k,v in fake.items() if k!="sig"})).hex()
        certs[i]=fake
    w,res,eff=sac_weights(subs,mans,certs,auds)
    out["attacks"]["b_record_substitute_forge"]=dict(
        material={str(i):bool(mat[i]) for i in mal},
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},sac_acc=acc_of(eff,w))
    # (c1) replay another client's genuine manifest+stats in same split
    subs=[list(c) for c in honest]; mans=list(manifests); auds=list(audits)
    donors={i:(i+1)%10 for i in mal}
    for i in mal:
        d=donors[i]; mans[i]=manifests[d]; auds[i]=audits[d]; subs[i]=list(honest[d])
    w,res,eff=sac_weights(subs,mans,[cert]*10,auds)
    out["attacks"]["c1_replay_other_client"]=dict(
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},sac_acc=acc_of(eff,w))
    # (c2) replay genuine manifest from another dataset assignment
    # (source enrolled for other dataset signs a manifest bound to it;
    #  presented against this dataset's assignment)
    other="Wafer" if ds!="Wafer" else "Adiac"
    srv2=Server(rng); src2=Source(rng,"collector-1")
    cert2=srv2.enrol(src2.id,src2.pk,other,SCHEMA)
    subs=[list(c) for c in honest]; mans=list(manifests); auds=list(audits); certs=[cert]*10
    for i in mal:
        asg_other=srv2.assign(other,i,rng.bytes(16),SCHEMA)
        mans[i]=src2.sign_manifest(asg_other,Zs[i],ys[i],prep["idx"][i],audits[i][3],C)
        certs[i]=cert2
    w,res,eff=sac_weights(subs,mans,certs,auds)
    out["attacks"]["c2_replay_other_dataset"]=dict(
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},sac_acc=acc_of(eff,w))
    # (d) count inflation: signed batch duplicated + unsigned poison extra
    subs=[list(c) for c in honest]; mans=list(manifests); mat={}
    for i in mal:
        extra=list(PB.stats_of(Zs[i],yp[i],C))
        subs[i]=[2*honest[i][0]+extra[0],2*honest[i][1]+extra[1],
                 3*honest[i][2],2*honest[i][3]+extra[3]]
        mat[i]=rel_diff(subs[i],honest[i])>PB.TOL
    w,res,eff=sac_weights(subs,mans,[cert]*10,audits)
    out["attacks"]["d_count_inflate_mix"]=dict(
        material={str(i):bool(mat[i]) for i in mal},
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},sac_acc=acc_of(eff,w))
    # (f) omission/subset: drop rare-class records from signed batch,
    # present genuine manifest (completeness check must reject)
    subs=[list(c) for c in honest]; mat={}
    for i in mal:
        keep=ys[i]!=rare
        if keep.sum()==0: keep=np.ones(len(ys[i]),bool); keep[0]=False
        subs[i]=list(PB.stats_of(Zs[i][keep],ys[i][keep],C))
        mat[i]=rel_diff(subs[i],honest[i])>PB.TOL
    w,res,eff=sac_weights(subs,manifests,[cert]*10,audits)
    out["attacks"]["f_omission_subset"]=dict(
        material={str(i):bool(mat[i]) for i in mal},
        sac_accept={str(i):bool(res[i][0]) for i in mal},
        sac_reasons={str(i):res[i][1] for i in mal},sac_acc=acc_of(eff,w))
    # (g) duplicate resubmission of identical genuine manifest+stats:
    # first submission accepted (registry), second must reject replay_seen
    srv=Server.__new__(Server); srv.seed=server.seed; srv.pk=server.pk
    srv.pinned=dict(server.pinned); srv.seen=set()
    dup={}
    for i in mal:
        first=srv.verify_submission(honest[i],manifests[i],cert,assignments[i],audits[i])
        second=srv.verify_submission(honest[i],manifests[i],cert,assignments[i],audits[i])
        dup[str(i)]=dict(first_accept=bool(first[0]),second_accept=bool(second[0]),
                         second_reason=second[1])
    out["attacks"]["g_duplicate_resubmit"]=dict(per_client=dup)
    out["cpu_s"]=time.process_time()-cpu0
    return out

def smoke():
    cpu0=time.process_time()
    # RFC 8032 test vector 1 (empty message)
    seed=bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    _,pk=ed_keypair(seed)
    assert pk.hex()=="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",pk.hex()
    sig=ed_sign(seed,pk,b"")
    assert sig.hex()==("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                       "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),sig.hex()
    assert ed_verify(pk,b"",sig) and not ed_verify(pk,b"x",sig)
    r=run_split("Computers",99,0,"iid",None)
    print("smoke rfc8032 ok; Computers99 attempted",r.get("attempted"),
          "honest_acc",r.get("honest",{}).get("acc"),
          "a_accept",r.get("attacks",{}).get("a_label_flip_forge",{}).get("sac_accept"),
          "cpu",round(time.process_time()-cpu0,2),flush=True)
    return time.process_time()-cpu0

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--cap",type=float,default=1600)
    args=ap.parse_args()
    if args.smoke: smoke(); return
    t0=time.process_time(); smoke_cpu=smoke(); rows=[]; spent=smoke_cpu
    for seed in (72,73):
        for dist,dc,beta in DISTS:
            for ds in DATASETS:
                if spent>args.cap-60:
                    rows.append(dict(dataset=ds,seed=seed,dist=dist,attempted=False,
                                     failure="cap guard stop",cpu_s=0.0)); continue
                r=run_split(ds,seed,dc,dist,beta); rows.append(r); spent+=r["cpu_s"]
                print(ds,seed,dist,"attempted",r["attempted"],"cpu",round(r["cpu_s"],1),
                      "spent",round(spent,1),flush=True)
    total=time.process_time()-t0
    out=dict(smoke_cpu_s=smoke_cpu,total_cpu_s=total,cap=args.cap,rows=rows,
             prereg_sha256=hashlib.sha256(open(os.path.join(HERE,"V2_PREREGISTRATION.md"),"rb").read()).hexdigest())
    with open(os.path.join(HERE,"pilot_v2_result.json"),"w") as f: json.dump(out,f,indent=1)
    print("TOTAL cpu",round(total,2),"cap",args.cap)

if __name__=="__main__": main()
