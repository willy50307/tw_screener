import pandas as pd, numpy as np, sys
sys.stdout.reconfigure(encoding="utf-8")
T = pd.read_pickle("cache/trades.pkl"); T = T[T.tx_er.notna()].copy()
T["pool"] = np.where(T.d >= "20261025", "自選池11-12月", "強勢股池9-10月")
T["red"] = np.where(T.oc > 0, "收紅", "收黑")
def st(g, c="net3.0"):
    w = g[c]; return pd.Series(dict(天=g.d.nunique(), 燈=len(g), 勝率=(w > 0).mean() * 100, 平均=w.mean()))
for f, bins in [("tx_er", [0, .15, .3, .5, .7, 1.01]), ("tx_cross", [-1, 0, 1, 2, 4, 99]), ("tx_pos", [-.01, .2, .4, .6, .8, 1.01]),
                ("tx_vs_open", [-9, -1, -.3, .3, 1, 9]), ("tx_from_lo", [-1, .3, .7, 1.2, 2, 9]), ("tx_from_hi", [-9, -2, -1, -.5, -.2, .01]), ("tx_30", [-9, -.5, -.15, .15, .5, 9]), ("tx_rng", [0, .5, 1, 1.5, 2.5, 9])]:
    T["q"] = pd.cut(T[f], bins); print("---", f)
    print(T.groupby(["q", "pool"]).apply(st)[["燈", "天", "平均"]].unstack().round(2).to_string())
print(T.groupby(["sop_now", "pool"]).apply(st)[["燈", "天", "勝率", "平均"]].unstack().round(2).to_string())
T.to_pickle("cache/t2.pkl")
