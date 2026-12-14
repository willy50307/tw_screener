"""多特徵評分（logistic，numpy 自己寫）：前段訓練、後段＋12/14 測。看「分數最高的燈」在頂的比例 vs 抓到幾成"""
import numpy as np, pandas as pd
from evalc import table, dedupe, RLr
X = pd.read_pickle("cache/push2.pkl")
F = ["leg", "k", "eff_r", "vol_r", "newhi", "mv_last", "mv", "vp", "str", "minute", "chg", "pb", "gap_hi", "dayhi", "vwap", "speed", "tleg", "vol_x", "run_ratio", "n"]
LOG = {"k", "eff_r", "vol_r", "mv_last", "vp", "str", "speed", "vol_x", "n"}
def design(D):
    M = []
    for f in F:
        v = D[f].astype(float)
        if f in ("eff_r", "vol_r", "mv_last"): v = v.fillna(1.0)
        v = np.log(np.clip(v, 1e-3, None)) if f in LOG else v
        M.append(np.clip(v.values, -50, 50))
    M = np.column_stack(M); return M
def fit(M, y, lam=1.0, it=3000, lr=0.1):
    mu, sd = M.mean(0), M.std(0) + 1e-9; Z = (M - mu) / sd; Z = np.column_stack([np.ones(len(Z)), Z]); w = np.zeros(Z.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) / len(y) + lam * np.r_[0, w[1:]] / len(y); w -= lr * g
    return mu, sd, w
def score(M, mod):
    mu, sd, w = mod; Z = np.column_stack([np.ones(len(M)), (M - mu) / sd]); return Z @ w
def auc(s, y):
    o = np.argsort(s); r = np.empty(len(s)); r[o] = np.arange(len(s)); n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 - 1) / 2) / (n1 * n0)
if __name__ == "__main__":
    for m in ("bal", "strict"):
        D = X[(X["mode"] == m) & (X.leg >= 1.5)].copy(); M = design(D); y = D.rtop.values.astype(float)
        tr = (D.part == "前段").values
        for lam in (1, 10, 50):
            mod = fit(M[tr], y[tr], lam); s = score(M, mod)
            print(m, "lam", lam, "AUC 前段", round(auc(s[tr], y[tr]), 3), "後段+12/14", round(auc(s[~tr], y[~tr]), 3))
        mod = fit(M[tr], y[tr], 10); D["score"] = score(M, mod)
        print("權重:", dict(zip(F, np.round(mod[2][1:], 2))))
        # 用前段的分數分位數當門檻
        for q in (0.5, 0.7, 0.8, 0.9):
            th = np.quantile(D.score[tr], q)
            T = table({f"{m} 分數前{int((1-q)*100)}%": D[D.score >= th]})
            print(T[["組", "段", "n", "每檔每天", "頂", "再創高", "勝", "r15", "抓到"]].round(2).to_string(index=False, header=(q == 0.5)))
        D.to_pickle(f"cache/score_{m}.pkl")
