import pandas as pd, numpy as np, sys
sys.stdout.reconfigure(encoding="utf-8")
X = pd.read_pickle("cache/feat.pkl")
STRONG = {"20261109", "20261110", "20261111", "20261124"}
X["up"] = ((X.tx_vs_open > 0.3) | (X.tx_30 > 0.15))
U = X[X.up & ~X.d.isin(STRONG)].copy()
print("偏多燈", len(U), U.groupby("d").size().to_dict())
def st(g, c="net3.0"):
    w = g[c]; return pd.Series(dict(n=len(g), 檔=g.key.nunique(), 勝率=(w > 0).mean() * 100, 平均=w.mean(), 停利率=(g["how3.0"]=="停利").mean()*100))
U["grp16"] = np.where(U.d == "20261216", "12/16", "其他天")
FE = ["chg", "rs", "rs30", "rgrp", "rmkt", "gapO", "pos_open", "from_hi", "vwap_dev", "amp", "volr", "turnover", "obr", "mom30", "cap", "r1", "r5", "r20", "hi20", "ma20", "att10", "fi5", "it5", "nth", "tx_vs_open", "tx_30", "tx_day", "gchg", "mchg"]
U["min"] = (U.t % 86400 - 9 * 3600) / 60
FE.append("min")
for f in FE:
    try: U["q"] = pd.qcut(U[f], 4, duplicates="drop")
    except Exception as e: print(f, e); continue
    t = U.groupby(["q", "grp16"]).apply(st)["平均"].unstack().round(2)
    t2 = U.groupby("q").apply(st)[["n", "勝率", "平均"]].round(2)
    print(f"--- {f}"); print(pd.concat([t2, t], axis=1).to_string())
U.to_pickle("cache/up.pkl")
