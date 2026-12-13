import numpy as np, pandas as pd, os, sys
from lib import *
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl"))
T["net"] = T.r - COST; T["per"] = np.where(T.date <= BULL_END, "B", "S")
# 空方基準：同日同池、最近的定時空（收盤補）平均
S0 = T[T.rule.str.startswith("S0_") & (T.exit == "close")]
S0 = S0.assign(t=S0.rule.str[3:].map(lambda s: (int(s[:2]) - 9) * 60 + int(s[3:])))
B0 = S0.groupby(["pool", "date", "t"]).r.mean()
def base_for(df):
    ts = np.array([60, 120, 150, 180, 210, 240])
    t = ts[np.clip(np.searchsorted(ts, df.et.values, "right") - 1, 0, 5)]
    t = np.where(df.et.values < 60, 60, t)
    return B0.reindex(pd.MultiIndex.from_arrays([df.pool.values, df.date.values, t])).values
def st(x):
    if len(x) == 0: return dict(n=0)
    n = x.net.values; w = n[n > 0]; l = n[n <= 0]
    dm = x.groupby("date").net.mean()
    return dict(n=len(n), win=(n > 0).mean() * 100, avg=n.mean(), pf=w.sum() / -l.sum() if l.sum() < 0 else np.nan,
                rr=w.mean() / -l.mean() if len(w) and len(l) else np.nan, days=len(dm), dwin=(dm > 0).mean() * 100)
def table(pool, rules=None, exits=None):
    X = T[(T.pool == pool)]
    if rules is not None: X = X[X.rule.str.match(rules)]
    if exits is not None: X = X[X.exit.isin(exits)]
    out = []
    for (r, e), g in X.groupby(["rule", "exit"]):
        a = st(g); b = st(g[g.per == "B"]); s = st(g[g.per == "S"])
        row = dict(rule=r, exit=e, n=a["n"], win=a["win"], avg=a["avg"], pf=a["pf"], rr=a["rr"],
                   B_n=b.get("n", 0), B_avg=b.get("avg", np.nan), B_win=b.get("win", np.nan), S_n=s.get("n", 0), S_avg=s.get("avg", np.nan), S_win=s.get("win", np.nan))
        if g.side.iloc[0] < 0 and e == "close":
            ex = g.r.values - base_for(g); row["exc"] = np.nanmean(ex)
            row["B_exc"] = np.nanmean(ex[(g.per == "B").values]); row["S_exc"] = np.nanmean(ex[(g.per == "S").values])
        out.append(row)
    return pd.DataFrame(out)
if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 30)
    for pool in ("HOT", "AI"):
        print("=====", pool, "放空")
        print(table(pool, r"S").round(2).to_string())
        print("=====", pool, "做多")
        print(table(pool, r"L").round(2).to_string())
