import pandas as pd, numpy as np, sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "../sop13a_1216"); from tx_sop import load
D, B = load(); B = B.set_index("ts")
X = pd.read_pickle("cache/feat.pkl")
def px(d, t):
    b = B[B.d == d]; i = b.index.searchsorted(t, side="right") - 1
    if i < 0: return b.open.iloc[0]
    return b.close.iloc[i] if b.index[i] + 300 <= t else b.open.iloc[i]
r10, nh, nh20 = [], [], []
for _, r in X.iterrows():
    b = B[B.d == r.d]; done = b[b.index + 300 <= r.t]
    now = px(r.d, r.t); r10.append((now - px(r.d, r.t - 600)) / now * 100)
    if len(done) < 3: nh.append(np.nan); nh20.append(np.nan); continue
    hi = done.high.max(); last = done[done.index >= r.t - 900]
    nh.append(int(len(last) and last.high.max() >= hi))   # 近15分有創今日新高
    nh20.append((now - done[done.index >= r.t - 3600].low.min()) / now * 100)  # 離近60分低點
X["tx_10"] = r10; X["tx_nh15"] = nh; X["tx_up60"] = nh20
X.to_pickle("cache/feat.pkl")
STRONG = {"20261109", "20261110", "20261111", "20261124"}
X["up"] = ((X.tx_vs_open > 0.3) | (X.tx_30 > 0.15)); U = X[X.up & ~X.d.isin(STRONG)].copy(); U.to_pickle("cache/up.pkl")
def st(g, c="net3.0"):
    w = g[c]; return pd.Series(dict(n=len(g), 天=g.d.nunique(), 勝率=(w > 0).mean() * 100, 平均=w.mean()))
U["g"] = np.where(U.d == "20261216", "12/16", "其他")
for f, bins in [("tx_10", [-3, -0.1, 0.1, 0.3, 0.6, 5]), ("tx_nh15", [-1, 0.5, 2]), ("tx_up60", [-1, 0.3, 0.7, 1.2, 2, 9]), ("tx_from_lo", [-1, 0.5, 1, 2, 3, 9])]:
    U["q"] = pd.cut(U[f], bins); print("---", f); print(U.groupby(["q", "g"]).apply(st).round(2).unstack().to_string())
