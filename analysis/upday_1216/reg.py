import pandas as pd, numpy as np, sys
sys.stdout.reconfigure(encoding="utf-8")
X = pd.read_pickle("cache/feat.pkl")
def st(g, c="net3.0"):
    w = g[c]; return pd.Series(dict(n=len(g), 檔=g.key.nunique(), 天=g.d.nunique(), 勝率=(w > 0).mean() * 100, 平均=w.mean(),
        PF=w[w > 0].sum() / max(-w[w < 0].sum(), 1e-9), n25=g["net2.5"].mean(), n35=g["net3.5"].mean()))
X["txo"] = pd.cut(X.tx_vs_open, [-9, -1, -0.3, 0.3, 1.0, 2.0, 9])
X["tx30"] = np.where(X.tx_30 > 0.15, "30分漲", np.where(X.tx_30 < -0.15, "30分跌", "30分平"))
print(X.groupby("txo").apply(st).round(2).to_string())
print(X.groupby(["txo", "tx30"]).apply(st).round(2).to_string())
X["txd"] = pd.cut(X.tx_day, [-9, -2, -1, 0, 1, 2, 9])
print(X.groupby("txd").apply(st).round(2).to_string())
print(X.groupby(["d"]).apply(lambda g: pd.Series(dict(txo_mean=g.tx_vs_open.mean(), up=(g.tx_vs_open>0.3).mean()))).round(2).to_string())
