# EM estimation of the multivariate Hawkes process (two exponential kernels plus an exogenous meeting node).
# Original file: хоукс_оценка.py
"""Оценщик многомерного процесса Хоукса с двумя шкалами возбуждения и внешним ядром заседаний (EM по ветвящейся структуре).

Перенос оценщика курсовой (1_что_сделано_раньше/2_анализ_июнь_2026/3_анализ_код/1_хоукс/hawkes_em2.py) в функцию.
Отличие: импульсы заседаний ставятся на время пресс-релиза (13:30 по Москве; внеочередное — 10:30), а не на полночь.

lambda_a(t) = mu_a + sum_b af_ab R^f_b(t) + sum_b as_ab R^s_b(t) + gamma_a C(t)
R^c_b(t) = sum_{j in b, t_j<t} beta_c exp(-beta_c (t - t_j)), интеграл ядра равен единице, поэтому af_ab — ожидаемое
число постов канала a, порождённых одним постом канала b.
"""
import numpy as np
from scipy.stats import kstest


def fit(t, c, D, meet_t, hl_f=2 / 24, hl_s=5.0, hl_cb=1.5, iters=150, tol=1e-5, verbose=False):
    N = len(t); T = t.max() + 1e-6
    Nb = np.bincount(c, minlength=D).astype(float)
    bf, bs, bcb = np.log(2) / hl_f, np.log(2) / hl_s, np.log(2) / hl_cb
    md = np.asarray(meet_t)

    def cbk(x):
        d = x - md; d = d[d > 0]
        return float((bcb * np.exp(-bcb * d)).sum()) if len(d) else 0.0

    def cbc(x):
        d = x - md; d = d[d > 0]
        return float((1 - np.exp(-bcb * d)).sum()) if len(d) else 0.0

    CB = np.array([cbk(x) for x in t]); CBT = cbc(T)
    mu = 0.6 * Nb / T
    af = 0.02 * np.ones((D, D)) + 0.05 * np.eye(D)
    as_ = 0.02 * np.ones((D, D)) + 0.05 * np.eye(D)
    g = np.full(D, 0.5)

    def em(mu, af, as_, g, collect=False):
        Rf = np.zeros(D); Rs = np.zeros(D); Nc = np.zeros(D)
        numf = np.zeros((D, D)); nums = np.zeros((D, D)); mun = np.zeros(D); gn = np.zeros(D)
        prev = 0.0
        if collect:
            P = np.zeros((N, 4)); comp = [[] for _ in range(D)]
        for k in range(N):
            dt = t[k] - prev
            if dt > 0:
                Rf *= np.exp(-bf * dt); Rs *= np.exp(-bs * dt); prev = t[k]
            ci = c[k]
            cf = af[ci] * Rf; cs = as_[ci] * Rs; cb = g[ci] * CB[k]
            lam = mu[ci] + cf.sum() + cs.sum() + cb
            if lam <= 0:
                lam = 1e-12
            mun[ci] += mu[ci] / lam; gn[ci] += cb / lam
            numf[ci] += cf / lam; nums[ci] += cs / lam
            if collect:
                P[k] = (mu[ci] / lam, cb / lam, cf.sum() / lam, cs.sum() / lam)
                comp[ci].append(mu[ci] * t[k] + (af[ci] * (Nc - Rf / bf)).sum() + (as_[ci] * (Nc - Rs / bs)).sum() + g[ci] * cbc(t[k]))
            Rf[ci] += bf; Rs[ci] += bs; Nc[ci] += 1.0
        return (mun, numf, nums, gn, P, comp) if collect else (mun, numf, nums, gn)

    for it in range(iters):
        mun, numf, nums, gn = em(mu, af, as_, g)
        den = Nb.copy(); den[den == 0] = 1
        mu_n = mun / T; af_n = numf / den[None, :]; as_n = nums / den[None, :]; g_n = gn / max(CBT, 1e-9)
        d = max(abs(mu_n - mu).max(), abs(af_n - af).max(), abs(as_n - as_).max(), abs(g_n - g).max())
        mu, af, as_, g = np.maximum(mu_n, 1e-9), np.maximum(af_n, 0), np.maximum(as_n, 0), np.maximum(g_n, 0)
        if verbose and it % 10 == 0:
            print(it, d)
        if d < tol:
            break
    _, _, _, _, P, comp = em(mu, af, as_, g, collect=True)
    ks = []
    for i in range(D):
        ce = np.array(comp[i])
        if len(ce) >= 30:
            dd = np.diff(np.sort(ce)); dd = dd[dd > 0]
            if len(dd) >= 20:
                ks.append(kstest(dd, "expon").pvalue)
    rho = lambda m: float(np.abs(np.linalg.eigvals(m)).max())  # noqa
    return {"mu": mu, "af": af, "as": as_, "gamma": g, "P": P, "eta_total": rho(af + as_), "eta_fast": rho(af), "eta_slow": rho(as_),
            "ks_tested": len(ks), "ks_pass": int(sum(p > 0.05 for p in ks)), "iters": it + 1}
