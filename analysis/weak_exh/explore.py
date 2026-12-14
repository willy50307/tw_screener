from base import part
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
R = pd.read_pickle("cache/push.pkl")
for m in ("bal", "strict"):
    G = R[(R["mode"] == m) & (R.leg >= 1.5)]
    print(f"===== {m} leg≥1.5: n={len(G)} 在頂 {G.rtop.mean():.2f}")
    for f, bins in [("k", [0, 1, 2, 3, 5, 99]), ("leg", [1.5, 2, 3, 4, 6, 99]), ("mv", [0, .3, .6, 1, 1.5, 99]), ("mv_r", [0, .3, .5, .7, 1, 1.5, 99]),
                    ("vol_r", [0, .5, .8, 1.2, 2, 99]), ("eff_r", [0, .3, .5, .8, 1.2, 99]), ("mv_last", [0, .5, .8, 1.2, 2, 99]), ("vol_last", [0, .5, 1, 1.5, 2.5, 99]),
                    ("newhi", [-9, 0.05, .3, .6, 1, 99]), ("vp", [0, .5, 1, 2, 4, 99]), ("str", [0, .5, 1, 2, 99]), ("minute", [0, 15, 60, 120, 200, 999]), ("chg", [-99, 0, 3, 6, 9, 99])]:
        g = G.groupby(pd.cut(G[f], bins), observed=True).agg(n=("t", "size"), 頂=("rtop", "mean"), 大頂=("top", "mean"), 漲不動=("stall", "mean"), 再創高=("cont", "mean"), 勝=("win", lambda x: (x == 1).mean()), r15=("r15", "mean"))
        print("--", f); print(g.round(2).to_string())
