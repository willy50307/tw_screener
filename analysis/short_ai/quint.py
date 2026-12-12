"""單一特徵五分位：隔天開盤空到收盤的超額（扣同天全池平均），前後段分開"""
import numpy as np, pandas as pd
from common import *
T = pd.read_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))
x = T[T.rule == "O_close"].copy()
x["ex"] = x.r - x.rday
x["upsh_rel"] = x.upsh / x.rng.replace(0, np.nan)
x["close_pos"] = (x.close - x.low) / (x.high - x.low).replace(0, np.nan)
x["dist_hh60"] = (x.close / x.hh60p - 1) * 100
x["inst_sum_pct"] = x.fi_pct.fillna(0) + x.it_pct.fillna(0) + x.dp_pct.fillna(0) + x.dh_pct.fillna(0)
feats = ["ret", "ret5", "ret10", "bias20", "gap_s", "oc", "upsh", "losh", "rng", "vr5", "val_e", "hshrink", "nred", "nup",
         "fi_pct", "it_pct", "dp_pct", "dh_pct", "inst_sum_pct", "close_pos", "dist_hh60", "upsh_rel", "gap", "grp_ret"]
out = []
for f in feats:
    v = x[[f, "ex", "r", "date_t"]].dropna()
    try: v["q"] = pd.qcut(v[f], 5, labels=False, duplicates="drop")
    except Exception: continue
    for p, m in [("全", v.index == v.index), ("前", v.date_t <= SPLIT), ("後", v.date_t > SPLIT)]:
        g = v[m].groupby("q")
        row = {"feat": f, "per": p}
        for q, s in g: row[f"Q{q+1}"] = round(s.ex.mean(), 2)
        row["Q5edge"] = round(v[m][v[m].q == v.q.max()][f].min(), 2)
        out.append(row)
O = pd.DataFrame(out)
pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
print(O.to_string())
