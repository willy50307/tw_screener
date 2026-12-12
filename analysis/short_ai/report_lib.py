import numpy as np, pandas as pd
from common import *

def full_stats(x, cost=COST):
    """每筆統計 + 日資金曲線（當天資金平均分給當天訊號）"""
    s = split_stats(x)
    if not s.get("n"): return s
    x = x.assign(net=x.r - cost)
    dd = x.groupby("date_t").net.mean().sort_index()
    eq = dd.cumsum(); mdd = (eq - eq.cummax().clip(lower=0)).min()
    # 連續虧損筆數
    seq = (x.sort_values(["date_t", "et"]).net <= 0).astype(int).values
    mx = cur = 0
    for v in seq:
        cur = cur + 1 if v else 0; mx = max(mx, cur)
    s.update(days=len(dd), dwin=(dd > 0).mean() * 100, davg=dd.mean(), dmdd=mdd, dtot=dd.sum(),
             maxlose=mx, ex=(x.r - x.rday).mean() if "rday" in x else np.nan,
             sharpe=dd.mean() / dd.std() * np.sqrt(250) if dd.std() > 0 else np.nan,
             per_month=len(x) / (x.date_t.nunique() / 21) if len(x) else 0)
    return s

def line(name, s):
    if not s.get("n"): return f"{name}: n=0"
    return (f"{name:34s} n={s['n']:4d} 勝率{s['win']:5.1f}% 均{s['avg']:+.2f}% RR{s['rr']:.2f} PF{s['pf']:.2f} 超額{s['ex']:+.2f} "
            f"| 日:{s['days']}天 日勝{s['dwin']:.0f}% 日均{s['davg']:+.2f}% 日MDD{s['dmdd']:.1f}% 連虧{s['maxlose']} "
            f"| 前{s['n1']} {s['avg1']:+.2f}/{s['win1']:.0f}% 後{s['n2']} {s['avg2']:+.2f}/{s['win2']:.0f}%")
