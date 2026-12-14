"""用 JS 算的特徵訓練 logistic（前段 ≤11/13、波段 ≥1.5% 的燈），輸出給 daytrade.js 用的權重＋門檻分位"""
import json, numpy as np, pandas as pd
from base import DAYS, part
from logit import fit, auc
RL = pd.read_pickle("cache/rallies.pkl"); RLr = RL[RL.real]
F = ["leg", "k", "effR", "volR", "newhi", "lastR", "mv", "vp", "str", "minute", "chg", "pb", "gapHi", "dayHi", "vwap", "speed", "tleg", "volX", "runR", "n"]
LG = ["k", "effR", "volR", "lastR", "vp", "str", "speed", "volX", "n"]
out = {}
for base in ("balpw", "strictp"):
    D = pd.DataFrame(json.load(open(f"cache/feat_{base}.json", encoding="utf-8")))
    D["part"] = D.key.map(part)
    D["y"] = [bool(((RLr.key == r.key) & (abs(RLr.t1 - r.t) <= 300) & (abs(RLr.p1 - r.p) <= 0.6 * DAYS[r.key].ref / 100)).any()) for r in D.itertuples()]
    D = D[D.leg >= 1.5]
    M = []
    fill = []
    for f in F:
        v = D[f].astype(float).copy()
        if f in ("effR", "volR", "lastR"): v[D.k == 1] = np.nan; fl = 1.0
        else: fl = float(v.median())
        v = v.fillna(fl); fill.append(fl)
        if f in LG: v = np.log(np.clip(v, 1e-3, None))
        M.append(np.clip(v.values, -50, 50))
    M = np.column_stack(M); y = D.y.values.astype(float); tr = (D.part == "前段").values
    lam = 10
    mu, sd, w = fit(M[tr], y[tr], lam)
    s = np.column_stack([np.ones(len(M)), (M - mu) / sd]) @ w; pr = 1 / (1 + np.exp(-s))
    print(base, "n", len(D), "AUC 前段", round(auc(s[tr], y[tr]), 3), "其他", round(auc(s[~tr], y[~tr]), 3))
    qs = {q: float(np.quantile(pr[tr], q)) for q in (0.6, 0.7, 0.8, 0.85, 0.9)}
    print(" 門檻", {q: round(v, 3) for q, v in qs.items()})
    out[base] = dict(F=F, L=LG, fill=fill, mu=mu.tolist(), sd=sd.tolist(), w=w[1:].tolist(), b=float(w[0]), q=qs)
    print(" 權重", dict(zip(F, np.round(w[1:], 2))))
json.dump(out, open("cache/score_js.json", "w"), indent=0)
