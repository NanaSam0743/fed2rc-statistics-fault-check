"""Fed2RC server runtime/memory benchmark. See PREREGISTRATION.md.

Driver mode:  python bench_runtime.py
Worker mode:  python bench_runtime.py --worker K N CONFIG REPEATS
Defence logic is imported unchanged from the code package; this file
only generates synthetic honest clients and times the calls.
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
import tracemalloc

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.normpath(os.path.join(HERE, "..", "..", "code"))
C = 10
N_PER_CLIENT = 100
CELLS = [(924, 10), (924, 50), (504, 10)]
CONFIGS = ["exact", "full", "full+joint", "full+joint+LOCO"]
REPEATS = 5


def gen_clients(K, N):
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
        A = Z.T @ Z
        B = Z.T @ np.eye(C)[y]
        counts = np.full(C, float(per_class))
        clients.append([A, B, N_PER_CLIENT, counts])
    return clients


def run_config(config, clients, K, tol):
    import numpy as np
    import run as R
    import run5 as R5
    import run6 as R6
    import run8_joint as R8
    import validate as VAL

    N = len(clients)
    if config == "exact":
        A, B = R.agg_undefended_baseline(clients, np.ones(N),
                                         baseline_name="exact")
        return dict(weights=[1.0] * N, agg_trace=float(np.trace(A)))
    feas = [R5.feas_psd(c, K_expected=K, C_expected=C) for c in clients]
    if config == "full":
        w, rs, _sc, _zs = R6.combined_w(clients, feas, K_expected=K,
                                        C_expected=C)
        A, B = R.agg(clients, w, C_expected=C, K_expected=K)
        return dict(weights=np.asarray(w, float).tolist(),
                    reasons=[list(r) for r in rs],
                    agg_trace=float(np.trace(A)))
    jst = [R8.joint_stats(c[0], c[1], c[3], K_expected=K, C_expected=C)
           for c in clients]
    if config == "full+joint":
        feas_j = [VAL.combine_bound_feas_joint(
            feas[i], jst[i], R8.flags(jst[i], tol), clients[i],
            clients[i][3], K, C) for i in range(N)]
        w, rs, _sc, _zs = R6.combined_w(clients, feas_j, K_expected=K,
                                        C_expected=C)
        A, B = R.agg(clients, w, C_expected=C, K_expected=K)
        return dict(weights=np.asarray(w, float).tolist(),
                    reasons=[list(r) for r in rs],
                    joint_flags=[R8.flags(s, tol) for s in jst],
                    agg_trace=float(np.trace(A)))
    if config == "full+joint+LOCO":
        import run14_loco_stage23 as R14
        dv = R14.defence_weights(clients, feas, jst, tol, clients,
                                 K_expected=K, C_expected=C)
        w = dv["wA"]
        A, B = R.agg(clients, w, C_expected=C, K_expected=K)
        return dict(weights=np.asarray(w, float).tolist(),
                    eligible=dv["eligible"], hard=dv["hard"],
                    joint_flags=dv["jfl"],
                    agg_trace=float(np.trace(A)))
    raise ValueError(config)


def vmrss_mib():
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0
    return None


def worker(K, N, config, repeats):
    sys.path.insert(0, CODE)
    import numpy as np
    # Import defence modules before baseline so import memory is excluded
    # from the incremental figure (it is in both baseline and peak).
    import run, run4, run5, run6, run8_joint, run14_loco_stage23, validate  # noqa
    tol = json.load(open(os.path.join(CODE, "joint_tolerances_locked.json")))
    clients = gen_clients(K, N)
    # Untimed BLAS warmup.
    rng = np.random.default_rng(0)
    M = rng.random((256, 256))
    np.linalg.eigvalsh(M + M.T)
    del M
    gc.collect()
    baseline = vmrss_mib()
    times, tm_peaks, sanity = [], [], None
    for _ in range(repeats):
        gc.collect()
        tracemalloc.start()
        t0 = time.perf_counter()
        out = run_config(config, clients, K, tol)
        dt = time.perf_counter() - t0
        _cur, tm_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        times.append(dt)
        tm_peaks.append(tm_peak / 2**20)
        sanity = out
        del out
    peak_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    w = sanity["weights"]
    result = dict(
        K=K, N=N, config=config, repeats=repeats,
        times_s=times,
        median_s=float(np.median(times)),
        min_s=float(np.min(times)), max_s=float(np.max(times)),
        baseline_rss_mib=baseline, peak_rss_mib=peak_mib,
        incremental_peak_mib=peak_mib - baseline,
        tracemalloc_peak_mib_median=float(np.median(tm_peaks)),
        sanity=dict(
            weight_min=float(np.min(w)), weight_max=float(np.max(w)),
            n_weight_positive=int(sum(1 for x in w if x > 0)),
            agg_trace=sanity["agg_trace"],
            reasons_nonempty=(sum(1 for r in sanity["reasons"] if r)
                              if "reasons" in sanity else None),
            joint_flags_nonempty=(sum(1 for r in sanity["joint_flags"] if r)
                                  if "joint_flags" in sanity else None),
            eligible=(len(sanity["eligible"])
                      if "eligible" in sanity else None),
        ),
    )
    print("RESULT_JSON " + json.dumps(result))


def hardware():
    model = None
    with open("/proc/cpuinfo") as f:
        for line in f:
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
    return dict(cpu_model=model, visible_cores=os.cpu_count())


def driver():
    import numpy
    import scipy
    rows = []
    t_start = time.time()
    for K, N in CELLS:
        for config in CONFIGS:
            print(f"[{time.time()-t_start:7.1f}s] K={K} N={N} {config} ...",
                  flush=True)
            proc = subprocess.run(
                [sys.executable, os.path.abspath(__file__), "--worker",
                 str(K), str(N), config, str(REPEATS)],
                capture_output=True, text=True, timeout=900)
            line = [ln for ln in proc.stdout.splitlines()
                    if ln.startswith("RESULT_JSON ")]
            if proc.returncode != 0 or not line:
                print(proc.stdout[-2000:], proc.stderr[-4000:])
                raise SystemExit(f"worker failed K={K} N={N} {config}")
            row = json.loads(line[-1][len("RESULT_JSON "):])
            rows.append(row)
            print(f"    median {row['median_s']:.3f}s "
                  f"[{row['min_s']:.3f}, {row['max_s']:.3f}]  "
                  f"incr. peak RSS {row['incremental_peak_mib']:.1f} MiB  "
                  f"weights [{row['sanity']['weight_min']:.3f},"
                  f"{row['sanity']['weight_max']:.3f}]", flush=True)
    # Ratios vs exact within each cell.
    exact = {(r["K"], r["N"]): r["median_s"] for r in rows
             if r["config"] == "exact"}
    for r in rows:
        r["ratio_vs_exact_median"] = r["median_s"] / exact[(r["K"], r["N"])]
    out = dict(
        benchmark="Fed2RC server runtime/memory, synthetic honest clients",
        date="2026-12-29",
        preregistration="PREREGISTRATION.md",
        hardware=hardware(),
        software=dict(python=sys.version.split()[0],
                      numpy=numpy.__version__, scipy=scipy.__version__,
                      blas_threads_env={v: os.environ.get(v) for v in
                                        ("OMP_NUM_THREADS",
                                         "OPENBLAS_NUM_THREADS",
                                         "MKL_NUM_THREADS",
                                         "NUMEXPR_NUM_THREADS")}),
        conditions=dict(C=C, n_per_client=N_PER_CLIENT, repeats=REPEATS,
                        cells=[list(c) for c in CELLS], configs=CONFIGS,
                        synthetic_clients=True),
        total_wall_s=time.time() - t_start,
        rows=rows,
    )
    with open(os.path.join(HERE, "result.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(f"DONE total {out['total_wall_s']:.1f}s -> result.json")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4],
               int(sys.argv[5]))
    else:
        driver()
