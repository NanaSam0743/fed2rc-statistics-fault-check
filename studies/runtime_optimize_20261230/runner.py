"""Fed2RC runtime optimisation test. See PREREGISTRATION.md.

Driver:  python runner.py
Worker:  python runner.py --worker N ARM REPEATS
Exactness: python runner.py --exactness N
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import gc
import json
import resource
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.normpath(os.path.join(
    HERE, "..", "..", "..", "files", "fed2rc-code-package", "code"))
K, C, N_PER_CLIENT = 924, 10, 100
NS = [10, 20, 50]
ARMS = ["baseline_original", "opt_exact", "opt_float32"]
REPEATS = 5


def gen(K, N, with_test=False):
    import numpy as np
    rng = np.random.default_rng(20261229 + 1000 * K + N)
    p_global = rng.beta(2.0, 5.0, size=K)
    class_eff = rng.normal(0.0, 0.08, size=(C, K))
    per_class = N_PER_CLIENT // C
    clients = []
    for _ in range(N):
        client_eff = rng.normal(0.0, 0.03, size=K)
        y = np.repeat(np.arange(C), per_class)
        probs = np.clip(p_global[None, :] + class_eff[y] + client_eff[None, :],
                        0.01, 0.95)
        Z = (rng.random((N_PER_CLIENT, K)) < probs).astype(np.float64)
        clients.append([Z.T @ Z, Z.T @ np.eye(C)[y], N_PER_CLIENT,
                        np.full(C, float(per_class))])
    if not with_test:
        return clients
    yt = np.repeat(np.arange(C), 200)
    probs = np.clip(p_global[None, :] + class_eff[yt], 0.01, 0.95)
    Zt = (rng.random((2000, K)) < probs).astype(np.float64)
    return clients, Zt, yt


def baseline(clients, tol):
    import numpy as np
    import run as R, run5 as R5, run8_joint as R8, run14_loco_stage23 as R14
    feas = [R5.feas_psd(c, K_expected=K, C_expected=C) for c in clients]
    jst = [R8.joint_stats(c[0], c[1], c[3], K_expected=K, C_expected=C)
           for c in clients]
    dv = R14.defence_weights(clients, feas, jst, tol, clients,
                             K_expected=K, C_expected=C)
    A, B = R.agg(clients, dv["wA"], C_expected=C, K_expected=K)
    return dv["wA"], A, B


def feasibility_reasons(c):
    import numpy as np
    A, B, n, cnt = c
    d = np.diag(A); reasons = []
    if np.linalg.norm(A - A.T) > 1e-4 * (np.linalg.norm(A) + 1e-9):
        reasons.append('asymmetry')
    if (d < -1e-6).any() or (d > n + 1e-4 * n).any():
        reasons.append('diag_bound')
    if (B < -1e-6).any() or (B > n + 1e-4 * n).any():
        reasons.append('B_bound')
    dc = np.clip(d, 0, None); bound = np.sqrt(np.outer(dc, dc))
    if (np.abs(A) > bound * (1 + 1e-4) + 1e-6).mean() > 0.001:
        reasons.append('cauchy_A')
    s = B.sum(1)
    if (s < d - 1e-4 * n - 1e-6).mean() > 0.001 or \
       (s ** 2 > n * dc * (1 + 1e-4) + 1e-6).mean() > 0.001:
        reasons.append('B_consistency')
    return reasons


def joint_flags_from_eigh(lam, Q, B, counts, tol):
    import numpy as np
    counts = np.asarray(counts, float); n = float(counts.sum())
    tr = float(lam.sum()); lmax = float(lam[-1]); S = max(tr, lmax)
    cut = 1e-5 * S
    keep = lam > cut if S > 0 else np.zeros(len(lam), bool)
    Qr, lr = Q[:, keep], lam[keep]
    Br = Qr.T @ B if Qr.shape[1] else np.zeros((0, C))
    Resid = B - Qr @ Br if Qr.shape[1] else B.copy()
    rho = float((Resid ** 2).sum() / (cut * n)) if S > 0 and n > 0 else \
        (0.0 if not B.any() else float('inf'))
    G = Br.T @ (Br / lr[:, None]) if Qr.shape[1] else np.zeros((C, C))
    G = (G + G.T) / 2
    pos = counts > 0
    slack = np.diag(counts[pos]) - G[np.ix_(pos, pos)]
    slack = (slack + slack.T) / 2
    d = np.sqrt(counts[pos]); sn = slack / np.outer(d, d)
    slack_norm = float(np.linalg.eigvalsh(sn)[0]) if pos.any() else None
    bound = bool((B < -1e-6).any() or
                 (B > counts[None, :] * (1 + 1e-4) + 1e-6).any())
    f = []
    if rho > tol['tol_range']:
        f.append('joint_range')
    if slack_norm is not None and slack_norm < -tol['tol_slack']:
        f.append('joint_slack')
    if bound:
        f.append('joint_Bcount')
    return f


def mad_weights(scores, idx, w):
    import numpy as np
    out = w.copy()
    if len(idx) >= 5:
        s = scores[idx]; m = np.median(s)
        mad = np.median(np.abs(s - m)) * 1.4826
        if mad > 1e-12:
            for i in idx:
                z = (scores[i] - m) / mad
                if z > 5:
                    out[i] = 0.0
                elif z > 3:
                    out[i] = min(out[i], 3.0 / z) if out[i] < 1 else 3.0 / z
    return out


def opt_pipeline(clients, tol, float32=False):
    import numpy as np
    from scipy.linalg import cho_factor, cho_solve
    import run6 as R6
    import validate as VAL
    clients = VAL.snapshot_federation(clients)
    results = VAL.validate_federation(clients, K, C)
    N = len(clients)
    hard = []
    for i, c in enumerate(clients):
        if not results[i]['accepted']:
            hard.append([results[i]['reason_code']]); continue
        reasons = feasibility_reasons(c)
        A = np.asarray(c[0], float); As = (A + A.T) / 2
        if float32:
            lam, Q = np.linalg.eigh(As.astype(np.float32))
            lam, Q = lam.astype(float), Q.astype(float)
        else:
            lam, Q = np.linalg.eigh(As)
        if lam[0] < -1e-6 * float(np.trace(As)):
            reasons.append('psd')
        reasons += joint_flags_from_eigh(lam, Q, np.asarray(c[1], float),
                                         c[3], tol)
        hard.append(reasons)
    ok = [not hard[i] and results[i]['accepted'] for i in range(N)]
    # B check (vectorised medians; median includes self, as original)
    w = np.array([1.0 if o else 0.0 for o in ok])
    scores = np.full(N, np.nan)
    means = np.stack([clients[i][1] / np.maximum(clients[i][3], 1)[None, :]
                      for i in range(N)])  # N x K x C
    dist = np.zeros(N); cnt_cls = np.zeros(N)
    for cix in range(C):
        idx = [i for i in range(N) if w[i] > 0 and clients[i][3][cix] >= 3]
        if len(idx) < 5:
            continue
        med = np.median(means[idx, :, cix], axis=0)
        for i in idx:
            dist[i] += np.linalg.norm(means[i, :, cix] - med) / np.sqrt(K)
            cnt_cls[i] += 1
    has = cnt_cls > 0
    scores[has] = dist[has] / cnt_cls[has]
    idx = [i for i in range(N) if has[i] and w[i] > 0]
    if len(idx) >= 5:
        s = scores[idx]; m = np.median(s)
        mad = np.median(np.abs(s - m)) * 1.4826
        if mad > 1e-12:
            for i in idx:
                z = (scores[i] - m) / mad
                if z > 5:
                    w[i] = 0.0
                elif z > 3:
                    w[i] = 3.0 / z
    # A check (LOO median from one sort)
    wa = np.ones(N)
    idx = [i for i in range(N) if ok[i]]
    if len(idx) >= 5:
        P = np.stack([R6.profile(clients[i][0]) for i in idx])  # m x pairs
        m_ = len(idx)
        Srt = np.sort(P, axis=0)
        ranks = np.argsort(np.argsort(P, axis=0), axis=0)  # rank of each
        # LOO median: median of m-1 values. Positions in sorted order
        # excluding own rank r: element at position p is Srt[p] if p<r
        # else Srt[p+1].
        if (m_ - 1) % 2 == 1:
            p = (m_ - 2) // 2
            med = np.where(ranks <= p, Srt[p + 1][None, :], Srt[p][None, :])
            # ranks==p: excluded element is at p, median is Srt[p+1]? No:
            # remaining sorted list position p = Srt[p+1] when r<=p.
        else:
            p1, p2 = (m_ - 2) // 2, (m_ - 2) // 2 + 1
            lo = np.where(ranks <= p1, Srt[p1 + 1][None, :], Srt[p1][None, :])
            hi = np.where(ranks <= p2, Srt[p2 + 1][None, :], Srt[p2][None, :])
            med = (lo + hi) / 2
        ascores = np.sqrt(np.mean((P - med) ** 2, axis=1))
        s = ascores; mm = np.median(s)
        mad = np.median(np.abs(s - mm)) * 1.4826
        if mad > 1e-12:
            for a, i in enumerate(idx):
                z = (ascores[a] - mm) / mad
                if z > 5:
                    wa[i] = 0.0
                elif z > 3:
                    wa[i] = 3.0 / z
    w = np.minimum(w, np.where(ok, wa, 0.0))
    # LOCO (total minus i)
    eligible = [i for i in range(N) if ok[i]]
    wA = w.copy()
    for i in range(N):
        if i not in eligible:
            wA[i] = 0.0
    if len(eligible) >= 2:
        contrib = [j for j in eligible if w[j] > 0]
        Atot = sum(w[j] * np.asarray(clients[j][0], float) for j in contrib)
        Btot = sum(w[j] * np.asarray(clients[j][1], float) for j in contrib)
        L = {}
        for i in eligible:
            A = Atot - (w[i] * np.asarray(clients[i][0], float)
                        if w[i] > 0 else 0.0)
            B = Btot - (w[i] * np.asarray(clients[i][1], float)
                        if w[i] > 0 else 0.0)
            A = (A + A.T) / 2 + np.eye(K)
            if float32:
                A32, B32 = A.astype(np.float32), B.astype(np.float32)
                try:
                    W = cho_solve(cho_factor(A32), B32).astype(float)
                except Exception:
                    W = np.linalg.lstsq(A, B, rcond=None)[0]
            else:
                try:
                    W = cho_solve(cho_factor(A), B)
                except Exception:
                    W = np.linalg.lstsq(A, B, rcond=None)[0]
            Ai = np.asarray(clients[i][0], float)
            Bi = np.asarray(clients[i][1], float)
            cnt = np.asarray(clients[i][3], float)
            L[i] = np.einsum('kc,kc->c', W, Ai @ W) - \
                2 * np.einsum('kc,kc->c', W, Bi) + cnt
        E = np.full(C, np.nan)
        for cix in range(C):
            num = den = 0.0
            for j in eligible:
                cnt = np.asarray(clients[j][3], float)
                if cnt[cix] > 0:
                    num += L[j][cix]; den += cnt[cix]
            if den > 0:
                E[cix] = num / den
        prim = {}
        for i in eligible:
            cnt = np.asarray(clients[i][3], float); n = cnt.sum()
            pos = cnt > 0
            prim[i] = float((L[i][pos] - cnt[pos] * E[pos]).sum() / n)
        if len(eligible) >= 5:
            s = np.array([prim[i] for i in eligible])
            m = np.median(s); mad = np.median(np.abs(s - m)) * 1.4826
            if mad > 1e-12:
                for i in eligible:
                    z = (prim[i] - m) / mad
                    lw = 0.0 if z > 5 else (3.0 / z if z > 3 else 1.0)
                    wA[i] = min(w[i], lw)
    Aagg = sum(wA[j] * np.asarray(clients[j][0], float)
               for j in range(N) if wA[j] > 0)
    Bagg = sum(wA[j] * np.asarray(clients[j][1], float)
               for j in range(N) if wA[j] > 0)
    return wA, Aagg, Bagg


def run_arm(arm, clients, tol):
    if arm == "baseline_original":
        return baseline(clients, tol)
    return opt_pipeline(clients, tol, float32=(arm == "opt_float32"))


def vmrss_mib():
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0


def worker(N, arm, repeats):
    sys.path.insert(0, CODE)
    import numpy as np
    import run, run4, run5, run6, run8_joint, run14_loco_stage23, validate  # noqa
    tol = json.load(open(os.path.join(CODE, "joint_tolerances_locked.json")))
    clients = gen(K, N)
    rng = np.random.default_rng(0); M = rng.random((256, 256))
    np.linalg.eigvalsh(M + M.T); del M
    gc.collect(); base_rss = vmrss_mib()
    times, sanity = [], None
    for _ in range(repeats):
        gc.collect()
        t0 = time.perf_counter()
        w, A, B = run_arm(arm, clients, tol)
        times.append(time.perf_counter() - t0)
        sanity = (w, float(np.trace(A)))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print("RESULT_JSON " + json.dumps(dict(
        N=N, arm=arm, times_s=times, median_s=float(np.median(times)),
        min_s=float(np.min(times)), max_s=float(np.max(times)),
        baseline_rss_mib=base_rss, peak_rss_mib=peak,
        incremental_peak_mib=peak - base_rss,
        weights=[float(x) for x in sanity[0]], agg_trace=sanity[1],
        loadavg=os.getloadavg())))


def exactness(N):
    sys.path.insert(0, CODE)
    import numpy as np
    tol = json.load(open(os.path.join(CODE, "joint_tolerances_locked.json")))
    clients, Zt, yt = gen(K, N, with_test=True)
    mal = list(range(0, N, 5))  # 20%
    for i in mal:
        clients[i] = [clients[i][0], clients[i][1][:, ::-1].copy(),
                      clients[i][2], clients[i][3]]
    out = {}
    for arm in ARMS:
        w, A, B = run_arm(arm, clients, tol)
        As = (A + A.T) / 2
        W = np.linalg.solve(As + np.eye(K), B)
        W = W / (np.linalg.norm(W, axis=0, keepdims=True) + 1e-10)
        acc = float(np.mean(np.argmax(Zt @ W, axis=1) == yt) * 100)
        out[arm] = dict(weights=[float(x) for x in w], accuracy=acc)
    bw = np.array(out["baseline_original"]["weights"])
    for arm in ARMS:
        w = np.array(out[arm]["weights"])
        out[arm]["weight_agreement"] = float(np.mean(np.abs(w - bw) <= 0.01))
        out[arm]["max_abs_dw"] = float(np.max(np.abs(w - bw)))
        out[arm]["accuracy_diff"] = out[arm]["accuracy"] - \
            out["baseline_original"]["accuracy"]
    print("EXACT_JSON " + json.dumps(dict(N=N, mal=mal, arms=out)))


def driver():
    import numpy, scipy
    rows, exact = [], []
    t_start = time.time()
    for N in NS:
        for arm in ARMS:
            print(f"[{time.time()-t_start:7.1f}s] N={N} {arm} ...", flush=True)
            proc = subprocess.run(
                [sys.executable, os.path.abspath(__file__), "--worker",
                 str(N), arm, str(REPEATS)],
                capture_output=True, text=True, timeout=1800)
            line = [ln for ln in proc.stdout.splitlines()
                    if ln.startswith("RESULT_JSON ")]
            if proc.returncode != 0 or not line:
                print(proc.stdout[-2000:], proc.stderr[-4000:])
                raise SystemExit(f"worker failed N={N} {arm}")
            row = json.loads(line[-1][len("RESULT_JSON "):])
            rows.append(row)
            print(f"    median {row['median_s']:.3f}s "
                  f"[{row['min_s']:.3f}, {row['max_s']:.3f}] "
                  f"incrRSS {row['incremental_peak_mib']:.0f} MiB "
                  f"load {row['loadavg'][0]:.2f}", flush=True)
    for N in (10, 50):
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--exactness", str(N)],
            capture_output=True, text=True, timeout=1800)
        line = [ln for ln in proc.stdout.splitlines()
                if ln.startswith("EXACT_JSON ")]
        if proc.returncode != 0 or not line:
            print(proc.stdout[-2000:], proc.stderr[-4000:])
            raise SystemExit(f"exactness failed N={N}")
        exact.append(json.loads(line[-1][len("EXACT_JSON "):]))
        print(f"exactness N={N} done", flush=True)
    cpu = None
    with open("/proc/cpuinfo") as f:
        for line in f:
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip(); break
    out = dict(benchmark="Fed2RC runtime optimisation, synthetic honest",
               date="2026-12-30", preregistration="PREREGISTRATION.md",
               hardware=dict(cpu_model=cpu, visible_cores=os.cpu_count()),
               software=dict(python=sys.version.split()[0],
                             numpy=numpy.__version__, scipy=scipy.__version__,
                             blas_threads=1),
               conditions=dict(K=K, C=C, n_per_client=N_PER_CLIENT,
                               repeats=REPEATS, Ns=NS, arms=ARMS),
               total_wall_s=time.time() - t_start, rows=rows,
               exactness=exact)
    with open(os.path.join(HERE, "result.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(f"DONE {out['total_wall_s']:.1f}s -> result.json")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(int(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    elif len(sys.argv) > 1 and sys.argv[1] == "--exactness":
        exactness(int(sys.argv[2]))
    else:
        driver()
