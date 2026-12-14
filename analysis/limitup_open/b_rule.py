import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(HERE, "cache", "b_feat.pkl")); X = X[X.gap < 9.4]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
for w in (3, 5):
    Y = X[(X.gap >= 1) & ~(X.t_touch < w)].copy()
    print(f"===== {w} 分  N={len(Y)} 碰={Y.touch.sum()}")
    for nm, c in ((f"r{w}>=1", Y[f"r{w}"] >= 1), (f"of{w}>=.55", Y[f"of{w}"] >= .55), (f"vwap{w}>0", Y[f"vwap{w}"] > 0), (f"imb{w}<=.1", Y[f"imb{w}"] <= .1),
                  ("r&of", (Y[f"r{w}"] >= 1) & (Y[f"of{w}"] >= .55)), ("r&of&imb", (Y[f"r{w}"] >= 1) & (Y[f"of{w}"] >= .55) & (Y[f"imb{w}"] <= .1)),
                  ("r&of&imb>.1", (Y[f"r{w}"] >= 1) & (Y[f"of{w}"] >= .55) & (Y[f"imb{w}"] > .1)),
                  ("r>=1&imb>.1", (Y[f"r{w}"] >= 1) & (Y[f"imb{w}"] > .1)), ("r>=1&imb<=.1", (Y[f"r{w}"] >= 1) & (Y[f"imb{w}"] <= .1)),
                  ("r<1&imb<=.1", (Y[f"r{w}"] < 1) & (Y[f"imb{w}"] <= .1)), ("r<1", Y[f"r{w}"] < 1)):
        s = Y[c]; print(f"{nm:16s} {len(s):3d} 檔日 碰 {s.touch.sum():2d} = {s.touch.mean()*100:4.0f}%   不成立 {(~c).sum():3d} 碰 {Y[~c].touch.mean()*100:4.0f}%")
    Y["tt"] = Y.t_touch.round(0)
    print(Y.sort_values(["touch", f"r{w}"], ascending=False)[["day", "code", "name", "gap", f"r{w}", f"of{w}", f"vwap{w}", f"imb{w}", f"sb{w}", f"sa{w}", f"sa_tr{w}", "prev_r", "tt", "close"]].round(2).to_string())
