import numpy as np, pandas as pd
COST = 0.25
PER = lambda d: np.where(d <= "2026-08-28", "多頭2~8月", "空頭9~12月")
def S(x, col="r"):
    if len(x) == 0: return dict(n=0)
    net = x[col].values - COST; w = net[net > 0]; l = net[net <= 0]
    dd = pd.Series(net).groupby(x.date.values).mean().sort_index(); eq = dd.cumsum()
    mdd = (eq - eq.cummax().clip(lower=0)).min()
    seq = (x.sort_values(["date"] + (["et"] if "et" in x else [])).r.values - COST <= 0)
    mx = cur = 0
    for v in seq: cur = cur + 1 if v else 0; mx = max(mx, cur)
    return dict(n=len(net), win=(net > 0).mean() * 100, avg=net.mean(), med=float(np.median(net)), avgw=w.mean() if len(w) else 0, avgl=l.mean() if len(l) else 0,
                rr=w.mean() / -l.mean() if len(w) and len(l) and l.mean() < 0 else np.nan, pf=w.sum() / -l.sum() if len(l) and l.sum() < 0 else np.nan,
                days=len(dd), dwin=(dd > 0).mean() * 100, dmdd=mdd, maxlose=mx, worst=net.min(), wday=dd.min(), stop=(x.why == "stop").mean() * 100 if "why" in x else np.nan)
def L(name, x, col="r"):
    s = S(x, col)
    if not s["n"]: return f"{name:40s} n=0"
    p = x.date.map(lambda d: "B" if d <= "2026-08-28" else "S") if x.date.iloc[0] >= "2026" else None
    tail = ""
    if p is not None:
        a, b = S(x[p == "B"], col), S(x[p == "S"], col)
        f = lambda s: f"n{s['n']} {s['avg']:+.2f}%/{s['win']:.0f}%" if s["n"] else "n0"
        tail = f" || 多頭2~8月 {f(a)} | 空頭9~12月 {f(b)}"
    return (f"{name:40s} n={s['n']:5d} 勝{s['win']:5.1f}% 均{s['avg']:+.2f}% RR{s['rr']:.2f} PF{s['pf']:.2f} 日MDD{s['dmdd']:7.1f}% 連虧{s['maxlose']:3d} 停損率{s['stop']:3.0f}%" + tail)
