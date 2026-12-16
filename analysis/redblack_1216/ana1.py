import pandas as pd, numpy as np, sys
sys.stdout.reconfigure(encoding="utf-8")
T = pd.read_pickle("cache/trades.pkl")
def st(g, c="net3.0"):
    w = g[c]; dm = g.groupby("d")[c].mean()
    return pd.Series(dict(天=g.d.nunique(), 賺天=(dm > 0).sum(), 燈=len(g), 勝率=(w > 0).mean() * 100, 平均=w.mean(), PF=w[w > 0].sum() / max(-w[w < 0].sum(), 1e-9)))
T["red"] = np.where(T.oc > 0, "收紅", "收黑")
print(T.groupby("red").apply(st).round(2))
print(T[T.d != "20261216"].groupby("red").apply(st).round(2))
T["ocb"] = pd.cut(T.oc, [-9, -2, -1, -0.3, 0, 0.3, 1, 2, 9]); print(T.groupby("ocb").apply(st).round(2))
T["ccb"] = pd.cut(T.cc, [-9, -2, -1, 0, 1, 2, 9]); print(T.groupby("ccb").apply(st).round(2))
print(pd.crosstab(T.drop_duplicates("d").gap > 0, T.drop_duplicates("d").oc > 0))
T["kind"] = np.where(T.gap >= 0.3, "開高", np.where(T.gap <= -0.3, "開低", "平開")) + T.red
print(T.groupby("kind").apply(st).round(2))
dd = T.groupby("d").agg(oc=("oc", "first"), cc=("cc", "first"), gap=("gap", "first"), rng=("rng", "first"), up_o=("up_o", "first"), dn_o=("dn_o", "first"), n=("net3.0", "size"), m=("net3.0", "mean"), w=("net3.0", lambda x: (x > 0).mean() * 100))
print(dd.round(2).to_string())
