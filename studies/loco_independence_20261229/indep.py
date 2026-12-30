"""Fully independent LOCO variant (ablation arm).

For scored client i, every quantity entering i's score, cap and
z-reference excludes i:
- earlier (B/A) cap for i scored against peers only, z vs peers' scores;
- peer weights in W_{-i} recomputed on federation \\ {i};
- E_c^{(-i)} from peers j evaluated under W_{-(i,j)} (weights on
  federation \\ {i,j});
- z_i reference = peers' excesses s_j^{(-i)} recomputed inside
  federation \\ {i} (their E from k under W_{-(i,j,k)}).

Subset earlier-weights mirror run4.ours_w + run6.a_check formulas with
cached class means / A-profiles; verified against R6.combined_w in
unit_check.py and against defence_weights w per cell in runner.py.
Hard eligibility (feasibility/PSD/joint) is per-client and unchanged.
"""
import itertools
import numpy as np
from scipy.linalg import cho_factor, cho_solve
import run6 as R6

K = 924

def phi(z):
    if z is None or not np.isfinite(z):
        return 1.0
    if z > 5:
        return 0.0
    if z > 3:
        return 3.0 / z
    return 1.0

def _z_vs_ref(score, ref_scores):
    """z of score vs median/MAD of ref_scores; None if <5 refs or MAD~0.
    Mirrors current rule (>=5 scored, MAD>1e-12) with refs = peers only."""
    ref = np.array([s for s in ref_scores if s is not None and np.isfinite(s)], float)
    if score is None or not np.isfinite(score) or len(ref) < 5:
        return None
    m = np.median(ref)
    mad = np.median(np.abs(ref - m)) * 1.4826
    if mad <= 1e-12:
        return None
    return float((score - m) / mad)

class SubsetWeights:
    """Earlier-check weights/scores for any subset S of clients, plus
    held-out scoring of a client against S. cl: list of [A,B,n,cnt];
    hard_ok: bool per client (feas+PSD+joint pass and validation ok)."""
    def __init__(self, cl, hard_ok, C):
        self.cl = cl
        self.ok = list(hard_ok)
        self.C = C
        self.N = len(cl)
        # class means where cnt>=3 (ours_w reference/scoring rule)
        self.mu = []      # per client dict c -> mean vector
        for c in cl:
            cnt = np.asarray(c[3], float)
            self.mu.append({cc: np.asarray(c[1], float)[:, cc] / cnt[cc]
                            for cc in range(C) if cnt[cc] >= 3})
        self.prof = [R6.profile(np.asarray(c[0], float)) for c in cl]
        self._cache = {}
        self._prof_med = {}
        self._b_med = {}

    def _b_medians(self, okS):
        if okS not in self._b_med:
            med = {}
            for cc in range(self.C):
                ms = [self.mu[j][cc] for j in okS if cc in self.mu[j]]
                if len(ms) >= 5:
                    med[cc] = np.median(np.stack(ms), axis=0)
            self._b_med[okS] = med
        return self._b_med[okS]

    def _prof_median(self, okS):
        if okS not in self._prof_med:
            self._prof_med[okS] = np.median(
                np.stack([self.prof[j] for j in okS]), axis=0)
        return self._prof_med[okS]

    def _b_scores(self, S):
        """B scores for ok members of S (ours_w formula on sub-federation S),
        and class medians used. Returns (scores dict, med dict)."""
        med = self._b_medians(tuple(j for j in S if self.ok[j]))
        scores = {}
        for j in S:
            if not self.ok[j]:
                continue
            ds = [np.linalg.norm(self.mu[j][cc] - med[cc]) / np.sqrt(K)
                  for cc in med if cc in self.mu[j]]
            if ds:
                scores[j] = float(np.mean(ds))
        return scores, med

    def _a_scores(self, S):
        """A-profile scores for ok members of S (a_check formula; profile
        median excludes the scored member). {} if <5 ok members."""
        idx = tuple(j for j in S if self.ok[j])
        if len(idx) < 5:
            return {}
        scores = {}
        for j in idx:
            med = self._prof_median(tuple(x for x in idx if x != j))
            scores[j] = float(np.sqrt(np.mean((self.prof[j] - med) ** 2)))
        return scores

    def weights(self, S):
        """combined_w-equivalent weights for members of S (dict j->w),
        plus B/A score dicts. S: tuple of client ids."""
        S = tuple(sorted(S))
        if S in self._cache:
            return self._cache[S]
        bsc, med = self._b_scores(S)
        asc = self._a_scores(S)
        w = {}
        for j in S:
            if not self.ok[j]:
                w[j] = 0.0
                continue
            # B z within S (current rule: >=5 scored incl. self)
            zb = None
            if j in bsc and len(bsc) >= 5:
                vals = np.array(list(bsc.values()))
                m = np.median(vals); mad = np.median(np.abs(vals - m)) * 1.4826
                if mad > 1e-12:
                    zb = float((bsc[j] - m) / mad)
            za = None
            if j in asc and len(asc) >= 5:
                vals = np.array(list(asc.values()))
                m = np.median(vals); mad = np.median(np.abs(vals - m)) * 1.4826
                if mad > 1e-12:
                    za = float((asc[j] - m) / mad)
            w[j] = min(phi(zb), phi(za))
        out = (w, bsc, asc, med)
        self._cache[S] = out
        return out

    def heldout_cap(self, i, S):
        """Earlier weight cap for i scored against peers S only
        (S excludes i). Returns (cap, zB, zA)."""
        if not self.ok[i]:
            return 0.0, None, None
        _, bsc, asc, med = self.weights(S)
        ds = [np.linalg.norm(self.mu[i][cc] - med[cc]) / np.sqrt(K)
              for cc in med if cc in self.mu[i]]
        bscore = float(np.mean(ds)) if ds else None
        # Reference B scores held-out style: peer j scored against class
        # medians of S\\{j} (excludes j and i), so peers do not get the
        # self-in-median shrinkage that i cannot get.
        okS_all = tuple(j for j in S if self.ok[j])
        ref_b = []
        for j in okS_all:
            med_j = self._b_medians(tuple(x for x in okS_all if x != j))
            dsj = [np.linalg.norm(self.mu[j][cc] - med_j[cc]) / np.sqrt(K)
                   for cc in med_j if cc in self.mu[j]]
            if dsj:
                ref_b.append(float(np.mean(dsj)))
        zb = _z_vs_ref(bscore, ref_b)
        okS = tuple(j for j in S if self.ok[j])
        ascore = None
        if len(okS) >= 5:
            medp = self._prof_median(okS)
            ascore = float(np.sqrt(np.mean((self.prof[i] - medp) ** 2)))
        za = _z_vs_ref(ascore, list(asc.values()))
        return min(phi(zb), phi(za)), zb, za

def _solve_W(A_stack, B_stack, wvec):
    if not np.any(wvec > 0):
        return None
    A = np.tensordot(wvec, A_stack, axes=1)
    B = np.tensordot(wvec, B_stack, axes=1)
    A = (A + A.T) / 2 + np.eye(A.shape[0])
    try:
        return cho_solve(cho_factor(A), B)
    except Exception:
        return np.linalg.lstsq(A, B, rcond=None)[0]

def _losses(cl, i, W, cnt_i):
    Ai = np.asarray(cl[i][0], float); Bi = np.asarray(cl[i][1], float)
    return np.einsum('kc,kc->c', W, Ai @ W) - 2 * np.einsum('kc,kc->c', W, Bi) + cnt_i

def indep_loco_weights(cl, base, eligible, hard_ok, C):
    """Returns dict with final weights (len N), caps, excess s_i, z_i,
    actions, reference excesses. eligible: hard-pass client ids."""
    N = len(cl)
    F = sorted(eligible)
    sw = SubsetWeights(cl, hard_ok, C)
    cnts = [np.asarray(base[i][3], float) for i in range(N)]
    out = dict(weights=np.zeros(N), caps={}, excess={}, z={}, act={},
               ref_excess={}, mirror_full_w=None, n_models=0)
    # mirror check material: full-federation earlier weights
    wfull, _, _, _ = sw.weights(tuple(range(N)))
    out['mirror_full_w'] = [float(wfull.get(i, 0.0)) for i in range(N)]
    if len(F) < 5:
        for i in F:
            cap, _, _ = sw.heldout_cap(i, tuple(j for j in F if j != i)) \
                if len(F) >= 2 else (1.0, None, None)
            out['caps'][i] = cap
            out['weights'][i] = cap
            out['act'][i] = 'loco_noaction_lt5'
        return out
    # models for subsets F\excl, |excl| = 1,2,3 ; losses of excluded
    # clients under each model (needed for E terms)
    A_stack = np.stack([np.asarray(cl[j][0], float) for j in F])
    B_stack = np.stack([np.asarray(cl[j][1], float) for j in F])
    pos = {j: a for a, j in enumerate(F)}
    L = {}   # (excl_tuple, client) -> L vector
    for r in (1, 2, 3):
        for excl in itertools.combinations(F, r):
            S = tuple(j for j in F if j not in excl)
            wdict, _, _, _ = sw.weights(S)
            wvec = np.zeros(len(F))
            for j in S:
                wvec[pos[j]] = wdict.get(j, 0.0)
            W = _solve_W(A_stack, B_stack, wvec)
            out['n_models'] += 1
            if W is None:
                continue
            for i in excl:
                L[(excl, i)] = _losses(cl, i, W, cnts[i])
    def excess(i, excl_extra):
        """Excess of i where federation is F minus excl_extra (i not in
        excl_extra): model W over F\\(excl_extra+{i}), E from peers
        j in that federation under W over F\\(excl_extra+{i,j})."""
        excl_i = tuple(sorted(excl_extra + (i,)))
        if (excl_i, i) not in L:
            return None
        Li = L[(excl_i, i)]
        peers = [j for j in F if j != i and j not in excl_extra]
        E = np.full(C, np.nan)
        for cc in range(C):
            num = den = 0.0
            for j in peers:
                if cnts[j][cc] > 0:
                    key = (tuple(sorted(excl_extra + (i, j))), j)
                    if key in L:
                        num += L[key][cc]; den += cnts[j][cc]
            if den > 0:
                E[cc] = num / den
        pos = (cnts[i] > 0) & np.isfinite(E)
        if not pos.any():
            return None
        return float((Li[pos] - cnts[i][pos] * E[pos]).sum() / cnts[i][pos].sum())
    for i in F:
        cap, zb, za = sw.heldout_cap(i, tuple(j for j in F if j != i))
        out['caps'][i] = cap
        s_i = excess(i, ())
        out['excess'][i] = s_i
        refs = {j: excess(j, (i,)) for j in F if j != i}
        out['ref_excess'][i] = refs
        z = _z_vs_ref(s_i, list(refs.values()))
        out['z'][i] = z
        lw = phi(z)
        out['act'][i] = ('loco_reject' if z is not None and z > 5 else
                         'loco_downweight' if z is not None and z > 3 else
                         'loco_keep' if z is not None else 'loco_noaction_ref')
        out['weights'][i] = min(cap, lw)
    return out

def medonly_loco_weights(cl, base, eligible, w_existing, prim_L, C):
    """Diagnostic arm: current earlier weights and current W_{-i} models,
    but E and score median/MAD exclude the scored client.
    prim_L: dict i -> L vector under current W_{-i}."""
    N = len(cl)
    F = sorted(eligible)
    cnts = [np.asarray(base[i][3], float) for i in range(N)]
    w = np.zeros(N)
    for i in range(N):
        if i not in F:
            w[i] = 0.0
    if len(F) < 5:
        for i in F:
            w[i] = w_existing[i]
        return w, {}, {}
    def excess(i, excl_extra):
        peers = [j for j in F if j != i and j not in excl_extra and j in prim_L]
        if i not in prim_L:
            return None
        E = np.full(C, np.nan)
        for cc in range(C):
            num = den = 0.0
            for j in peers:
                if cnts[j][cc] > 0:
                    num += prim_L[j][cc]; den += cnts[j][cc]
            if den > 0:
                E[cc] = num / den
        pos = (cnts[i] > 0) & np.isfinite(E)
        if not pos.any():
            return None
        return float((prim_L[i][pos] - cnts[i][pos] * E[pos]).sum()
                     / cnts[i][pos].sum())
    excesses, zs = {}, {}
    for i in F:
        s_i = excess(i, ())
        excesses[i] = s_i
        refs = [excess(j, (i,)) for j in F if j != i]
        z = _z_vs_ref(s_i, refs)
        zs[i] = z
        w[i] = min(float(w_existing[i]), phi(z))
    return w, excesses, zs
