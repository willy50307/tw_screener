import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = "2026-09-01"     # 前段 2026/2~8 多頭；後段 9~12 空頭
BIG, SMALL = 4.0, 2.5    # 高點後跌 ≥4% = 大段；<2.5% = 只小跌

def universe():
    A = pd.read_pickle(os.path.join(HERE, "cache", "a.pkl"))
    U = A[(A.hi >= 3) & (A.hi <= 10.6) & (A.gap.abs() <= 10.6) & (A.mH <= 240)].copy()
    U = U[U.ret_1.abs().fillna(0) <= 10.6]
    U["P2"] = U.date >= SPLIT
    U["big"] = U.DD >= BIG; U["small"] = U.DD < SMALL
    U["atrd"] = U.groupby("P2").atr20_1.transform(lambda s: pd.qcut(s, 5, labels=False, duplicates="drop"))
    md = U.groupby("date").DD.transform("mean"); ma = U.groupby(["P2", "atrd"]).DD.transform("mean"); mp = U.groupby("P2").DD.transform("mean")
    U["exc"] = U.DD - md - (ma - mp)                  # 扣「同一天」盤勢 和「同波動度」的平均
    bd = U.groupby("date").big.transform("mean"); ba = U.groupby(["P2", "atrd"]).big.transform("mean"); bp = U.groupby("P2").big.transform("mean")
    U["xbig"] = U.big - bd - (ba - bp)
    U["t1"] = U.s1 == 1
    return U

def stat(x):
    a, b = x[~x.P2], x[x.P2]; t = x[x.t1]
    o = dict(n=len(x), DD=x.DD.mean(), 大=x.big.mean() * 100, 小=x.small.mean() * 100, 扣基準=x.exc.mean(), 大扣基準=x.xbig.mean() * 100,
             前n=len(a), 前DD=a.DD.mean(), 前扣=a.exc.mean(), 後n=len(b), 後DD=b.DD.mean(), 後扣=b.exc.mean(),
             空n=len(t), 空收盤=t.s1r.mean(), 空最深=t.s1mfe.mean(), 前空=t[~t.P2].s1r.mean(), 後空=t[t.P2].s1r.mean())
    d = x.groupby("date").size(); o["天數"] = len(d)
    return o

def table(U, conds):
    rows = []
    for cat, name, m in conds:
        m = pd.Series(m, index=U.index).fillna(False).astype(bool)
        x = U[m]
        o = stat(x) if len(x) >= 20 else dict(n=len(x))
        o.update(類=cat, 條件=name); rows.append(o)
    T = pd.DataFrame(rows)
    cols = ["類", "條件"] + [c for c in T.columns if c not in ("類", "條件")]
    return T[cols]

def stable(r, k="扣"):
    """前後兩段扣基準同號且都 >0.3 → 穩定變大；都 <-0.3 → 穩定變小"""
    a, b = r.get("前" + k), r.get("後" + k)
    if a is None or a != a or b != b: return ""
    if a > 0.3 and b > 0.3: return "★大"
    if a < -0.3 and b < -0.3: return "▽小"
    if a > 0.15 and b > 0.15: return "☆大"
    if a < -0.15 and b < -0.15: return "△小"
    return ""
