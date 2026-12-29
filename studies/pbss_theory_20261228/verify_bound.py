#!/usr/bin/env python3
"""Numerical verification of the PBSS tolerance -> ridge perturbation bound.

Bound under test (THEORY.md, Theorem 1, part (iii)):
  Per accepted client i with weight w_i in [0,1]:
    ||E_Ai||_F <= tau*(||A_i*||_F + eps0),  ||E_Bi||_F <= tau*(||B_i*||_F + eps0)
  a1 = sum_i w_i*(||A_i*||_F+eps0),  b1 = sum_i w_i*(||B_i*||_F+eps0)
  If tau*a1 < lam:
    ||W_sub - W*||_F <= (tau*b1 + tau*a1*||W*||_F) / (lam - tau*a1)      [B1]
  and the looser closed form using ||W*||_F <= ||B*||_F/lam:
    ||W_sub - W*||_F <= tau*(b1 + a1*||B*||_F/lam) / (lam - tau*a1)      [B2]

Trials: synthetic PPV-like features Z in [0,1], one-hot Y, several
(K, n_i, clients, C, lam, tau). Perturbations at exactly the tolerance
boundary: (a) random Gaussian directions, (b) adversarial rank-1 E_A
aligned to maximise ||E_A W*|| (E_A = c * u v^T with v = top right
singular direction of W*... concretely v = W*[:,0]/||W*[:,0]|| and
u aligned with (A*+lam I)^{-1} direction proxy: u = normalised
(A*+lamI)^{-1} W*[:,0]), E_B aligned with top left singular vector of
(A*+lamI)^{-1} (= smallest-eigenvalue direction of A*).
Also checks the identity W-W* = (A*+E_A+lamI)^{-1}(E_B - E_A W*).
"""
import numpy as np

EPS0 = 1e-12
rng = np.random.default_rng(20261228)

def trial(K, n_per, ncl, C, lam, tau, mode, skew=False):
    A_list, B_list, w = [], [], []
    for i in range(ncl):
        # PPV-like: correlated binary-ish features in [0,1]
        base = rng.random((n_per, 8))
        mix = rng.random((8, K))
        Z = 1.0 / (1.0 + np.exp(-3.0 * (base @ mix / np.sqrt(8) - 0.5)))
        if skew:
            p = np.array([0.7] + [0.3 / (C - 1)] * (C - 1)) if i % 3 == 0 else None
            y = rng.choice(C, size=n_per, p=p)
        else:
            y = rng.integers(0, C, size=n_per)
        Y = np.eye(C)[y]
        A_list.append(Z.T @ Z); B_list.append(Z.T @ Y)
        w.append(rng.random())  # integration weights in [0,1]
    w = np.array(w)
    A_star = sum(wi * A for wi, A in zip(w, A_list))
    B_star = sum(wi * B for wi, B in zip(w, B_list))
    W_star = np.linalg.solve(A_star + lam * np.eye(K), B_star)
    a1 = sum(wi * (np.linalg.norm(A) + EPS0) for wi, A in zip(w, A_list))
    b1 = sum(wi * (np.linalg.norm(B) + EPS0) for wi, B in zip(w, B_list))

    E_A = np.zeros((K, K)); E_B = np.zeros((K, C))
    for wi, A, B in zip(w, A_list, B_list):
        budgetA = tau * (np.linalg.norm(A) + EPS0)
        budgetB = tau * (np.linalg.norm(B) + EPS0)
        if mode == "random":
            GA = rng.normal(size=(K, K)); GB = rng.normal(size=(K, C))
            E_A += wi * budgetA * GA / np.linalg.norm(GA)
            E_B += wi * budgetB * GB / np.linalg.norm(GB)
        elif mode == "adversarial":
            # rank-1, aligned against W* and the inverse's top direction
            v = W_star[:, 0] / np.linalg.norm(W_star[:, 0])
            u = np.linalg.solve(A_star + lam * np.eye(K), W_star[:, 0])
            u = u / np.linalg.norm(u)
            E_A += wi * (-budgetA) * np.outer(u, v)  # sign to add to E_B term
            evals, evecs = np.linalg.eigh(A_star)
            uB = evecs[:, 0]  # smallest eigenvalue -> largest inverse gain
            E_B += wi * budgetB * np.outer(uB, np.eye(C)[0])
    W_sub = np.linalg.solve(A_star + E_A + lam * np.eye(K), B_star + E_B)
    actual = np.linalg.norm(W_sub - W_star)
    # identity check
    ident = np.linalg.solve(A_star + E_A + lam * np.eye(K), E_B - E_A @ W_star)
    ident_err = np.linalg.norm(ident - (W_sub - W_star))
    if tau * a1 >= lam:
        return dict(ok=None, actual=actual, b1_bound=np.inf, b2_bound=np.inf,
                    a1=a1, tau_a1=tau * a1, ident_err=ident_err, vacuous=True)
    B1 = (tau * b1 + tau * a1 * np.linalg.norm(W_star)) / (lam - tau * a1)
    B2 = tau * (b1 + a1 * np.linalg.norm(B_star) / lam) / (lam - tau * a1)
    return dict(ok=bool(actual <= B1 * (1 + 1e-9) and actual <= B2 * (1 + 1e-9)),
                actual=actual, b1_bound=B1, b2_bound=B2, a1=a1,
                tau_a1=tau * a1, ident_err=ident_err, vacuous=False,
                slack_B1=B1 / actual if actual > 0 else np.inf)

configs = [
    # (K, n_per, clients, C, lam, tau, skew, reps)
    (924, 100, 10, 4, 1.0, 1e-8, False, 3),    # paper scale
    (924, 100, 10, 52, 1.0, 1e-8, True, 2),    # many-class severe skew
    (200, 50, 10, 3, 1.0, 1e-8, False, 20),
    (200, 500, 10, 5, 1.0, 1e-8, True, 10),
    (50, 20, 4, 2, 0.01, 1e-8, False, 20),     # small lambda
    (50, 20, 4, 2, 100.0, 1e-8, False, 10),    # large lambda
    (100, 30, 10, 3, 1.0, 1e-4, False, 20),    # inflated tau: stress algebra
    (100, 30, 10, 3, 1.0, 1e-2, False, 20),    # near-vacuous regime
    (30, 5, 3, 2, 1e-3, 1e-6, False, 20),      # tiny lam, rank-deficient A*
]
total = fails = vacuous = 0
worst_slack = np.inf; max_ident = 0.0; rows = []
for (K, n, ncl, C, lam, tau, skew, reps) in configs:
    for mode in ("random", "adversarial"):
        for r in range(reps):
            res = trial(K, n, ncl, C, lam, tau, mode, skew)
            total += 1
            max_ident = max(max_ident, res["ident_err"])
            if res["vacuous"]:
                vacuous += 1
            elif not res["ok"]:
                fails += 1
                rows.append(("FAIL", K, n, lam, tau, mode, res))
            else:
                worst_slack = min(worst_slack, res["slack_B1"])
        # one representative row per config/mode
        res = trial(K, n, ncl, C, lam, tau, mode, skew)
        rows.append((f"K={K} n={n} C={C} lam={lam} tau={tau:g} {mode}",
                     f"actual={res['actual']:.3e} B1={res['b1_bound']:.3e} "
                     f"B2={res['b2_bound']:.3e} tau*a1={res['tau_a1']:.3e} "
                     f"slackB1={res.get('slack_B1', float('nan')):.1f}x"))
for row in rows:
    print(row)
print(f"\ntrials={total} fails={fails} vacuous(tau*a1>=lam)={vacuous}")
print(f"max identity error={max_ident:.3e}")
print(f"min slack B1/actual over non-vacuous trials={worst_slack:.2f}x")
print("VERDICT:", "PASS bound holds in all non-vacuous trials" if fails == 0 else "FAIL")
