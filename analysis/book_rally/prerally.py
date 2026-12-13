"""一波拉升（2% zigzag 的低點，之後漲 ≥2%）前後的五檔長相，跟一波下殺（高點，之後跌 ≥2%）、平常時候比。
每個轉折取前 300 秒到後 120 秒，每 5 秒一點；每個特徵先減掉那檔那天的平均（去掉個股差異）。"""
import os, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
F = pickle.load(open(os.path.join(HERE, "cache", "feat.pkl"), "rb"))
P = pickle.load(open(os.path.join(HERE, "cache", "piv.pkl"), "rb"))
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb"))
FE = ["imb5", "imb1", "asum", "bsum", "amax", "bmax", "astand", "bstand", "a1", "b1", "flow30", "vol30", "dA30", "dB30", "apull30", "bpull30", "spread"]
F = F[F.valid]
mu = F.groupby("key")[FE].mean()
sd = F.groupby("key")[FE].std()
prof = []
for kind in ("L", "H"):
    PP = P[(P.kind == kind) & (P.amp >= 2) & ((P.t % 86400) >= 9 * 3600 + 600)]
    for r in PP.itertuples():
        f = F[F.key == r.key]
        tt = f.t.values
        sel = (tt >= r.t - 300) & (tt <= r.t + 120)
        x = f[sel].copy(); x["rel"] = ((x.t - r.t) // 5 * 5).astype(int)
        z = (x[FE] - mu.loc[r.key]) / sd.loc[r.key].replace(0, np.nan)
        z["rel"] = x.rel.values; z["kind"] = kind; z["train"] = r.train; z["pid"] = r.Index
        prof.append(z)
Z = pd.concat(prof)
Z.to_pickle(os.path.join(HERE, "cache", "prof.pkl"))
win = pd.cut(Z.rel, [-301, -120, -30, 0, 60, 121], labels=["-5~-2分", "-2分~-30秒", "-30~0秒", "0~1分", "1~2分"])
out = Z.groupby(["kind", win], observed=True)[FE].mean().round(2)
print(out.T.to_string())
# 跟前後兩段一致嗎
print(Z[Z.rel.between(-120, 0)].groupby(["kind", "train"])[FE].mean().round(2).T.to_string())
