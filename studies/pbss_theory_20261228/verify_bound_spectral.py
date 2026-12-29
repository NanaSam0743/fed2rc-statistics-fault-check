#!/usr/bin/env python3
"""Verify spectral-norm ridge perturbation bounds (ChatGPT(7) form + general form).

ChatGPT(7) form, valid when submitted aggregate A~ is PSD and lam>0:
  ||W~ - W||_2 <= ||dB||_2/lam + ||dA||_2*||B||_2/lam^2          [S1]
General form (A~ arbitrary), valid when ||dA||_2 < lam + lam_min(A):
  ||W~ - W||_2 <= (||dB||_2 + ||dA||_2*||W||_2)/(lam + lam_min(A) - ||dA||_2)  [S2]
Translation of PBSS rel-Frobenius tol: ||dA||_2 <= tau*a1, ||dB||_2 <= tau*b1
(a1,b1 = weighted sums of per-client committed Frobenius norms + eps0).
Margin condition: prediction for feature z unchanged if
  margin(z) > 2*||z||_2*||W~-W||_2   (checked on synthetic z).     [M]
"""
import numpy as np
rng = np.random.default_rng(20261228)
EPS0 = 1e-12
fails = trials = margin_checks = margin_fails = 0
min_slack_s1 = min_slack_s2 = np.inf
for (K, n, ncl, C, lam, tau) in [(924,100,10,4,1.0,1e-8),(200,50,10,3,1.0,1e-8),
        (200,500,10,5,1.0,1e-6),(50,20,4,2,0.01,1e-8),(100,30,10,3,1.0,1e-4),
        (30,5,3,2,1e-3,1e-6)]:
    reps = 1 if K == 924 else 15
    for mode in ("random", "adversarial", "psd_preserving"):
        for _ in range(reps):
            A_list, B_list = [], []
            for i in range(ncl):
                base = rng.random((n, 8)); mix = rng.random((8, K))
                Z = 1/(1+np.exp(-3*(base@mix/np.sqrt(8)-0.5)))
                y = rng.integers(0, C, size=n)
                A_list.append(Z.T@Z); B_list.append(Z.T@np.eye(C)[y])
            w = rng.random(ncl)
            A = sum(wi*Ai for wi, Ai in zip(w, A_list))
            B = sum(wi*Bi for wi, Bi in zip(w, B_list))
            W = np.linalg.solve(A + lam*np.eye(K), B)
            a1 = sum(wi*(np.linalg.norm(Ai)+EPS0) for wi, Ai in zip(w, A_list))
            b1 = sum(wi*(np.linalg.norm(Bi)+EPS0) for wi, Bi in zip(w, B_list))
            dA = np.zeros((K, K)); dB = np.zeros((K, C))
            for wi, Ai, Bi in zip(w, A_list, B_list):
                bA = tau*(np.linalg.norm(Ai)+EPS0); bB = tau*(np.linalg.norm(Bi)+EPS0)
                if mode == "random":
                    G = rng.normal(size=(K, K)); dA += wi*bA*G/np.linalg.norm(G)
                    G = rng.normal(size=(K, C)); dB += wi*bB*G/np.linalg.norm(G)
                elif mode == "adversarial":
                    v = W[:, 0]/np.linalg.norm(W[:, 0])
                    u = np.linalg.solve(A+lam*np.eye(K), W[:, 0]); u /= np.linalg.norm(u)
                    dA += wi*(-bA)*np.outer(u, v)
                    ev, evec = np.linalg.eigh(A)
                    dB += wi*bB*np.outer(evec[:, 0], np.eye(C)[0])
                else:  # psd_preserving: dA symmetric, A+dA stays PSD (scale-up)
                    dA += wi*bA*Ai/np.linalg.norm(Ai)
                    G = rng.normal(size=(K, C)); dB += wi*bB*G/np.linalg.norm(G)
            Wt = np.linalg.solve(A+dA+lam*np.eye(K), B+dB)
            actual = np.linalg.norm(Wt-W, 2)
            trials += 1
            # tol translation
            assert np.linalg.norm(dA, 2) <= tau*a1*(1+1e-9)
            assert np.linalg.norm(dB, 2) <= tau*b1*(1+1e-9)
            lam_min_A = np.linalg.eigvalsh(A)[0]
            denom = lam + lam_min_A - np.linalg.norm(dA, 2)
            if denom > 0:
                S2 = (np.linalg.norm(dB,2)+np.linalg.norm(dA,2)*np.linalg.norm(W,2))/denom
                if actual > S2*(1+1e-9): fails += 1; print("S2 FAIL", K, lam, tau, mode)
                min_slack_s2 = min(min_slack_s2, S2/actual)
            if np.linalg.eigvalsh((A+dA+(A+dA).T)/2)[0] >= -1e-9 and np.allclose(dA, dA.T, atol=1e-12):
                S1 = np.linalg.norm(dB,2)/lam + np.linalg.norm(dA,2)*np.linalg.norm(B,2)/lam**2
                if actual > S1*(1+1e-9): fails += 1; print("S1 FAIL", K, lam, tau, mode)
                min_slack_s1 = min(min_slack_s1, S1/actual)
            # margin condition on synthetic test features
            Zt = rng.random((200, K))
            scores, scores_t = Zt@W, Zt@Wt
            srt = np.sort(scores, axis=1)
            margin = srt[:, -1] - srt[:, -2]
            bound_scores = 2*np.linalg.norm(Zt, axis=1)*actual
            ok = margin > bound_scores
            margin_checks += int(ok.sum())
            margin_fails += int((np.argmax(scores,1)[ok] != np.argmax(scores_t,1)[ok]).sum())
print(f"trials={trials} bound_fails={fails}")
print(f"min slack S1(PSD form)={min_slack_s1:.2f}x  S2(general)={min_slack_s2:.2f}x")
print(f"margin-condition points checked={margin_checks} prediction flips among them={margin_fails}")
print("VERDICT:", "PASS" if fails == 0 and margin_fails == 0 else "FAIL")
