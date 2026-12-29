#!/usr/bin/env python3
"""PBSS provenance-chain study, preregistered 2026-12-28. Standalone."""
import hashlib, json, os, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
K, C, TOL = 64, 4, 1e-8
FAMILIES = ["record_substitution", "label_substitution", "manifest_substitution",
            "preprocessing_substitution", "statistic_only", "replay",
            "aggregate_preserving_idx_swap"]

def leaf(salt, aid, cid, ver, idx, label, z):
    h = hashlib.sha256()
    h.update(salt); h.update(aid.encode()); h.update(str(cid).encode())
    h.update(ver.encode()); h.update(int(idx).to_bytes(8, "little"))
    h.update(int(label).to_bytes(4, "little"))
    h.update(np.ascontiguousarray(z, dtype=np.float64).tobytes())
    return h.hexdigest()

def merkle(leaves):
    cur = leaves[:]
    while len(cur) > 1:
        cur = [hashlib.sha256(bytes.fromhex(cur[i]) +
               bytes.fromhex(cur[i+1] if i+1 < len(cur) else cur[i])).hexdigest()
               for i in range(0, len(cur), 2)]
    return cur[0]

def root_of(salt, aid, cid, ver, idx, y, Z):
    return merkle([leaf(salt, aid, cid, ver, idx[j], y[j], Z[j]) for j in range(len(y))])

def stats(Z, y):
    return Z.T @ Z, Z.T @ np.eye(C)[y], len(y), np.bincount(y, minlength=C).astype(float)

def verify(sub, comm):
    if (sub["aid"], sub["nonce"], sub["ver"]) != (comm["aid"], comm["nonce"], comm["ver"]):
        return False
    if sub["root"] != comm["root"]:
        return False
    A, B, n, counts = stats(comm["Z"], comm["y"])
    if sub["n"] != n or not np.array_equal(sub["counts"], counts):
        return False
    rel = max(np.linalg.norm(sub["A"]-A)/(np.linalg.norm(A)+1e-12),
              np.linalg.norm(sub["B"]-B)/(np.linalg.norm(B)+1e-12))
    return bool(rel <= TOL)

def submission(comm, Z=None, y=None, **over):
    A, B, n, counts = stats(comm["Z"] if Z is None else Z, comm["y"] if y is None else y)
    sub = dict(aid=comm["aid"], nonce=comm["nonce"], ver=comm["ver"],
               root=comm["root"], A=A, B=B, n=n, counts=counts)
    sub.update(over)
    return sub

def panel(rng, dist):
    clients = []
    for cid in range(10):
        n = int(rng.integers(40, 121))
        if dist == "skewed":
            y = rng.choice(C, n, p=[0.7, 0.15, 0.1, 0.05])
        else:
            y = rng.integers(0, C, n)
        Z = rng.random((n, K)) * 0.5 + np.eye(C, K)[y] * 0.5
        if dist == "shifted" and cid % 3 == 0:
            Z = np.clip(Z + 0.25, 0, 1)
        idx = rng.permutation(100000)[:n]
        salt = rng.bytes(16)
        comm = dict(aid=f"assign-{rng.integers(10**9)}", nonce=f"nonce-{rng.integers(10**9)}",
                    ver="prep-v1", salt=salt, cid=cid, idx=idx, Z=Z, y=y)
        comm["root"] = root_of(salt, comm["aid"], cid, comm["ver"], idx, y, Z)
        clients.append(comm)
    return clients

def mutate(fam, comm, other, rng):
    Z, y = comm["Z"].copy(), comm["y"].copy()
    if fam == "record_substitution":
        Z[0] = np.clip(Z[0] + 0.5, 0, 1)
        return submission(comm, Z, y)
    if fam == "label_substitution":
        y[0] = (y[0] + 1) % C
        return submission(comm, Z, y)
    if fam == "manifest_substitution":
        return submission(comm, root=other["root"], aid=other["aid"])
    if fam == "preprocessing_substitution":
        return submission(comm, np.clip(Z * 1.1, 0, 1), y, ver="prep-v2")
    if fam == "statistic_only":
        s = submission(comm); s["A"] = s["A"] * 4.0; return s
    if fam == "replay":
        return submission(comm, other["Z"], other["y"],
                          aid=other["aid"], nonce=other["nonce"], root=other["root"])
    if fam == "aggregate_preserving_idx_swap":
        idx = comm["idx"].copy(); idx[0], idx[1] = idx[1], idx[0]
        r = root_of(comm["salt"], comm["aid"], comm["cid"], comm["ver"], idx, y, Z)
        return submission(comm, root=r)  # A/B exactly honest
    raise ValueError(fam)

def main():
    t0 = time.process_time()
    honest_ok = honest_n = 0
    det = {f: [0, 0] for f in FAMILIES}
    precommit_accept = precommit_n = 0
    by_dist = {}
    for seed in (50, 51):
        for p in range(50):
            rng = np.random.default_rng(seed * 10000 + p)
            dist = ["iid", "skewed", "shifted"][p % 3]
            clients = panel(rng, dist)
            mal = sorted(rng.choice(10, 2, replace=False).tolist())
            for comm in clients:
                ok = verify(submission(comm), comm)
                honest_ok += ok; honest_n += 1
                d = by_dist.setdefault(dist, [0, 0]); d[0] += ok; d[1] += 1
            for i in mal:
                comm, other = clients[i], clients[(i + 1) % 10]
                for fam in FAMILIES:
                    det[fam][1] += 1
                    det[fam][0] += (not verify(mutate(fam, comm, other, rng), comm))
                # boundary: poison labels BEFORE commitment
                yp = comm["y"].copy(); yp[yp == 0] = 1
                comm_p = dict(comm, y=yp)
                comm_p["root"] = root_of(comm["salt"], comm["aid"], comm["cid"],
                                         comm["ver"], comm["idx"], yp, comm["Z"])
                precommit_n += 1
                precommit_accept += verify(submission(comm_p), comm_p)
    cpu = time.process_time() - t0
    gates = dict(
        honest_100=honest_ok == honest_n,
        each_family_ge99=all(det[f][0] / det[f][1] >= 0.99 for f in FAMILIES),
        aggregate_preserving_ge99=det["aggregate_preserving_idx_swap"][0] /
            det["aggregate_preserving_idx_swap"][1] >= 0.99,
        cpu_le100=cpu <= 100)
    res = dict(panels=100, seeds=[50, 51], honest=dict(ok=honest_ok, n=honest_n),
               honest_by_dist={k: dict(ok=v[0], n=v[1]) for k, v in by_dist.items()},
               detection={f: dict(detected=det[f][0], n=det[f][1],
                                  rate=det[f][0] / det[f][1]) for f in FAMILIES},
               precommit_boundary=dict(accept=precommit_accept, n=precommit_n),
               cpu_s=cpu, gates=gates,
               verdict="PASS" if all(gates.values()) else "FAIL")
    with open(os.path.join(HERE, "provenance_result.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
