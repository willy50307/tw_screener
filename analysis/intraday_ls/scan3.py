import itertools
from scan2 import *
X = T[(T.side == 1) & T.exit.isin(["tp25", "tp30", "sl1_cl", "st_tp25", "tp18"]) & ~T.rule.isin(["L13_開低3%開盤買", "L0_開盤買", "L0_0930買"])]
out = []
for (r, e), g in X.groupby(["rule", "exit"]):
    B = {f: pd.cut(g[f], b) for f, b in FE.items()}
    for f1, f2 in itertools.combinations(FE, 2):
        for (k1, k2), h in g.groupby([B[f1], B[f2]], observed=True):
            if len(h) < 150: continue
            p = h.groupby("per").net.agg(["count", "mean"])
            if len(p) < 2 or p["count"].min() < 50 or p["mean"].min() <= 0: continue
            q = h.groupby("q").net.mean()
            out.append(dict(rule=r, exit=e, c1=f"{f1}{k1}", c2=f"{f2}{k2}", n=len(h), days=h.date.nunique(), avg=h.net.mean(), B=p["mean"]["B"], S=p["mean"]["S"], qneg=(q <= 0).sum(), **q.round(2).to_dict()))
o = pd.DataFrame(out); pd.set_option("display.width", 300); pd.set_option("display.max_rows", 500)
o = o[(o.days >= 60)]
print(o.sort_values(["qneg", "avg"], ascending=[True, False]).head(80).round(2).to_string())
